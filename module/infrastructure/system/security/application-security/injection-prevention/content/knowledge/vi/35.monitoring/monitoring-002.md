# SQL syntax anomaly: giám sát bất thường cú pháp truy vấn để phát hiện sớm rủi ro injection

## 1. SQL syntax anomaly là gì?

**SQL syntax anomaly** là tín hiệu cho thấy câu lệnh SQL được tạo, phân tích hoặc thực thi theo một hình dạng **không như ứng dụng dự kiến**. Trong hệ thống có nguy cơ **SQL injection**, những bất thường này có thể là một trong các dấu hiệu khi dữ liệu không tin cậy lọt vào **cú pháp SQL** thay vì được truyền như một giá trị độc lập. Tuy nhiên, **bất thường cú pháp không đồng nghĩa đã xảy ra tấn công**, và một SQL injection thành công cũng **không bắt buộc gây lỗi cú pháp**.

Giả sử chức năng tìm đơn hàng được thiết kế để chạy:

```sql
SELECT id, status
FROM orders
WHERE tenant_id = $1 AND order_id = $2;
```

Nếu backend dùng **prepared statement với bound parameters**, một giá trị đầu vào chứa dấu nháy, dấu chấm phẩy hoặc từ khóa SQL vẫn là **giá trị của `$2`**. Ngược lại, nếu code **nối raw input vào SQL source**, parser có thể báo syntax error, câu query có thể đổi cấu trúc hoặc tác động ngoài ý định. Tín hiệu monitoring quan trọng không chỉ là “có lỗi”, mà còn là **bên nào tạo SQL structure, statement shape có hợp đồng nào, quyền DB nào được sử dụng, và hoạt động đó tương ứng request nào**.

Trong module **Injection Prevention**, giám sát là một lớp **phát hiện và phản ứng** bổ trợ cho parameterization, allowlist cấu trúc động, least privilege, authorization và kiểm thử. Monitoring **không sửa lỗ hổng injection** và không được dùng làm lý do để chấp nhận dynamic SQL ghép chuỗi.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân loại **syntax errors, semantic resolution errors, query-shape drift, privilege anomalies và tải bất thường**.
2. Xây telemetry theo **query template ID, route/service, error group, principal context và trace** mà không ghi raw SQL parameters hoặc secrets.
3. Nhận biết khác biệt giữa **PostgreSQL SQLSTATE**, MySQL/MariaDB error codes và SQL Server error numbers.
4. Hiểu giới hạn của `pg_stat_statements`, DB logs, driver errors, query fingerprints và distributed tracing.
5. Thiết kế alert theo baseline, error rate, minimum counts, rollout context và nhiều tín hiệu độc lập.
6. Điều tra một chuỗi bất thường từ request → application → query builder/DB → response mà không suy diễn tấn công khi thiếu bằng chứng.
7. Viết unit tests và integration tests an toàn cho cách phân loại, correlation và detection rules.
8. Chuyển kết quả giám sát thành **sửa nguyên nhân**, regression tests và kiểm soát truy cập phù hợp.

## 2. Phân loại bất thường: không chỉ có lỗi “syntax error”

| Nhóm | Hiện tượng | Có thể do đâu? | Mức kết luận an ninh |
| --- | --- | --- | --- |
| **Parser syntax error** | DB không parse được câu lệnh | Bug tạo SQL, rollout không tương thích, raw input ghép vào SQL | Tín hiệu nghi vấn; **chưa chứng minh SQLi** |
| **Name/type resolution error** | Bảng/cột/function hoặc kiểu dữ liệu không khớp | Schema drift, search path, migration, query construction | Có thể hỗ trợ điều tra, không phải syntax error thuần |
| **Query-shape drift** | Query mới/hiếm ngoài tập templates dự kiến | Tính năng mới, dynamic identifier, lạm dụng raw query, SQLi | Giá trị khi đối chiếu với contract |
| **Privilege anomaly** | Account runtime cố thực hiện operation không được cấp | Bug service account, thay đổi quyền, SQLi/logic abuse | Mạnh hơn nếu operation bất thường có nguồn cụ thể |
| **Volume/latency anomaly** | Nhiều queries, parse errors hoặc runtime tăng đột biến | Retry storm, bot traffic, lỗi app, khai thác, DB incident | Cần đối chiếu tải và thay đổi hệ thống |
| **Cross-tenant/object anomaly** | Query/side effect liên quan resource ngoài quyền | Missing authorization/RLS context, lỗi multi-tenant | Rất quan trọng, **có thể không có syntax error** |

### Ba câu hỏi cần tách biệt

- **Câu lệnh có hợp lệ về cú pháp không?** DB parser trả lời.
- **Câu lệnh có đúng ý định ứng dụng không?** Query contract, tracing và code review trả lời.
- **Câu lệnh có được phép tác động dữ liệu ấy không?** Authentication, authorization, DB roles và domain invariants trả lời.

Một câu SQL có thể **hợp lệ, thuộc một template đã biết nhưng vẫn truy cập sai tenant** nếu parameter lấy từ client không được ủy quyền. Ngược lại, một lỗi `42601` có thể chỉ là bug trong bản deploy mới.

## 3. Đường đi từ input tới tín hiệu SQL anomaly

```mermaid
flowchart TD
    A["HTTP / queue / webhook: untrusted input"] --> B["Parser + schema + principal context"]
    B --> C["Service/query builder"]
    C --> D{"SQL source được tạo ra sao?"}
    D -->|"Fixed SQL + bind values"| E["Expected query template ID"]
    D -->|"Raw dynamic SQL"| F["Uncontrolled SQL structure"]
    E --> G["DB parse / execute"]
    F --> G
    G --> H["DB error codes + query observations"]
    B --> I["Request/trace metadata"]
    E --> J["App instrumentation: template ID"]
    F --> J
    H --> K["Correlate + baseline + detection"]
    I --> K
    J --> K
    K --> L["Triage: bug, abuse, injection, unknown"]
    L --> M["Fix root cause + regression tests"]
```

Một điểm khó: DB có thể từ chối câu SQL **ngay trong parse stage**, trước khi nó xuất hiện trong bảng thống kê execution của một extension. Vì thế **chỉ theo dõi truy vấn đã thực thi thành công sẽ bỏ sót một phần tín hiệu**. App-side driver error instrumentation thường là nguồn quan trọng cho syntax errors.

### Nhiều nguồn dữ liệu, nhiều ý nghĩa

| Nguồn | Có thể biết | Không tự biết |
| --- | --- | --- |
| Controller/API logs | Route, request ID, principal đã xác minh, validation result | DB đã parse SQL thế nào |
| Repository instrumentation | Query template ID, thời điểm, rows affected, driver code | Intent thật của caller nếu không truyền context |
| DB error log | Error code, đôi khi statement, user/database/session | HTTP principal đằng sau shared DB account |
| DB query statistics | Truy vấn thường gặp, thời gian, calls, query identifiers | Tất cả parse failures hay authorization đúng |
| WAF/reverse proxy | Mẫu request bất thường và volume ingress | Những SQL statements server thực sự tạo |
| Distributed trace | Quan hệ giữa các services/spans | Trustworthiness của field bất kỳ nếu chỉ copy header |

## 4. SQL injection có thể thành công mà không có lỗi cú pháp

Một sự hiểu nhầm nguy hiểm là **“không có SQL syntax error thì không có SQL injection.”**

Nếu một câu query được ghép chuỗi sai nhưng input làm thay **điều kiện lọc hoặc cấu trúc hợp lệ**, DB parser vẫn chấp nhận. Ứng dụng có thể trả thêm rows, thay dữ liệu hoặc gọi một function ngoài ý định mà **không phát ra mã `syntax_error`**.

### Những tín hiệu cần kết hợp

1. Query template lẽ ra **cố định**, nhưng observed SQL shape hoặc command category thay đổi bất thường.
2. Thao tác DB như `UPDATE`/`DELETE`/DDL xuất hiện ở endpoint chỉ nên đọc.
3. Số rows returned/affected vượt giới hạn nghiệp vụ được kỳ vọng.
4. Runtime DB role gặp **permission denied** khi cố đụng schema/object không thuộc chức năng.
5. Request có validation rejects, auth failures hoặc patterns lặp nhiều lần sát thời điểm query anomalies.
6. Truy cập vượt tenant/owner boundary, sự kiện audit hoặc báo cáo dữ liệu ngoài quyền.

**Không xem bất kỳ dấu hiệu nào là bằng chứng duy nhất.** Quan sát SQL shape phải đối chiếu với deploy, migration, feature flags, admin/batch jobs, BI queries và chính sách logging.

### Vì sao không chặn chỉ dựa vào các ký tự đặc biệt?

Dấu nháy, dấu gạch chéo, dấu phần trăm, dấu ngoặc hoặc từ khóa `SELECT` có thể là dữ liệu hợp lệ trong văn bản, search queries hoặc tài liệu kỹ thuật. SQL injection được phòng bằng **tách SQL source khỏi data** qua parameter binding và allowlist identifiers, không bằng cách cấm toàn bộ ký tự gây nghi ngờ.

## 5. SQLSTATE và error codes: đọc đúng tín hiệu

Trong PostgreSQL, lỗi được phân loại bằng **SQLSTATE** gồm năm ký tự, ngoài thông điệp dạng human-readable. Nên dùng **structured code** cho detection thay vì regex lên câu báo lỗi có thể đổi ngôn ngữ hoặc phiên bản.

| PostgreSQL SQLSTATE | Tên/nhóm điển hình | Cách hiểu khi giám sát |
| --- | --- | --- |
| `42601` | `syntax_error` | Parser từ chối cú pháp; tăng bất thường đáng điều tra |
| `42P01` | `undefined_table` | Sai bảng/search path/schema; không phải cú pháp sai theo nghĩa hẹp |
| `42703` | `undefined_column` | Query builder/schema mismatch hoặc field selection bất thường |
| `42883` | `undefined_function` | Function/operator resolution; có thể do type/schema drift |
| `22P02` | `invalid_text_representation` | Chuyển kiểu dữ liệu lỗi, thường là invalid input/contract |
| `42501` | `insufficient_privilege` | Role không đủ quyền; xem query/operation context |
| `57014` | `query_canceled` | Timeout/cancel; có thể do traffic, locks, resource use |
| `23505` | `unique_violation` | Business conflict, không phải SQL syntax anomaly mặc định |
| `40P01` | `deadlock_detected` | Concurrency/locking issue; không tự là SQLi |
| `08xxx` | Connection exception class | Hạ tầng/kết nối, cần phân biệt với parser lỗi |

### Ý nghĩa của mã lỗi phụ thuộc ngữ cảnh

- Một `42601` từ **query template cố định** ngay sau deploy thường gợi ý bug mới.
- Nhiều `42601` ở **một endpoint nhận text từ user** có thể là dấu hiệu raw input đi vào SQL source, nhưng vẫn phải kiểm tra source-to-sink.
- Một `42501` ở API runtime cần xem thao tác DB có thuộc use case không. Least privilege có thể **ngăn tác động** từ một query vượt quyền.
- `22P02` có thể chỉ là user gửi UUID sai format dù SQL parameterized hoàn toàn đúng; tránh gán mọi invalid representation thành SQL injection.

**Chọn lỗi có tính cấu trúc theo driver**: PostgreSQL drivers thường cung cấp `code`/`sqlState` hoặc thuộc tính tương đương. Đừng parse `error.message` chỉ để suy ra tên mã lỗi.

## 6. Vendor-specific codes: không mang nguyên PostgreSQL logic sang mọi DB

MySQL/MariaDB và SQL Server có error metadata khác. Các mapping dưới đây để **giám sát theo nhóm**, không phải một chuẩn chung giữa vendors.

| Hệ DB | Tín hiệu | Ví dụ | Lưu ý |
| --- | --- | --- | --- |
| PostgreSQL | SQLSTATE `42601` | Syntax error | Có cấu trúc mã chuẩn |
| MySQL/MariaDB | Error number `1064` / `ER_PARSE_ERROR` | SQL syntax error | SQLSTATE `42000` có thể bao nhiều lỗi syntax/access rule |
| MySQL/MariaDB | `1054` / `ER_BAD_FIELD_ERROR` | Unknown column | Không đồng nhất với parser syntax failure |
| MySQL/MariaDB | `1142` | Command denied | Kiểm tra privileges/operation |
| SQL Server | Error number `102` | Incorrect syntax | Không dùng message text làm classifier |
| SQL Server | Error number `207` | Invalid column name | Object/schema mismatch |
| SQL Server | Error number `208` | Invalid object name | Object resolution |
| SQL Server | Error number `229` | Permission denied | Role/permission anomaly |

### Cần xác nhận thư viện và phiên bản

Driver JDBC có thể bọc mã trong `SQLException.getSQLState()` và vendor code qua `getErrorCode()`; các thư viện Python/Node có thể expose `errno`, `number`, `code`, `sqlState` khác nhau. Framework có thể chuyển chúng thành **exception class chung**, khiến metadata gốc không còn nếu không lấy ở đúng tầng.

**Không tự suy rằng SQLSTATE `42000` luôn là “injection”**: ở một số vendors, nó là nhóm rộng gồm syntax/access-rule errors. Cần error number cụ thể và operation context.

## 7. Query templates, normalized SQL và fingerprints

Một application codebase thường có các **query templates** được định nghĩa có chủ đích. Ví dụ:

```sql
SELECT id, status FROM orders WHERE tenant_id = $1 AND order_id = $2;
```

Nhiều executions với giá trị `order_id` khác nhau vẫn có **cùng cấu trúc SQL**. Quan sát template ID hoặc normalized query shape giúp phân biệt **query logic** với những parameters có thể chứa PII.

### Ba loại identifier không nên đánh đồng

| Identifier | Do ai tạo | Độ ổn định / giới hạn |
| --- | --- | --- |
| **App query template ID** | Developer đặt tên cố định, ví dụ `orders.get_by_id.v1` | Thường ổn định qua deploy nếu quản lý rõ |
| **DB query identifier/fingerprint** | DB/driver/monitoring tool chuẩn hóa query | Phụ thuộc thuật toán, DB version, cấu hình và loại query |
| **Raw SQL text hash** | Công cụ tự hash statement bytes | Có thể đổi khi whitespace/literals thay; không tự loại PII |

Với telemetry chính của ứng dụng, **ưu tiên app-owned template IDs** cùng service/operation đã đăng ký. DB fingerprints hữu ích để khám phá cấu trúc mới ở runtime, nhưng **không nên coi hash là chữ ký chống giả mạo hoặc ID bất biến qua mọi nâng cấp**.

### Query shape drift là gì?

Một service chỉ định dùng `orders.get_by_id.v1` và `orders.list_by_status.v2`, nhưng đột nhiên một connection chạy nhiều statement categories hoặc normalized shapes khác. Đây có thể là:

- Feature flag, deploy hoặc migration hợp lệ.
- ORM đổi SQL generation khi cập nhật phiên bản.
- Báo cáo với filters động nhưng được phép.
- Đường raw SQL hoặc dynamic identifiers bị lạm dụng.
- SQL source bị dữ liệu không tin cậy điều khiển.

**Không tự chặn mọi “query fingerprint mới”**: trong production, thay đổi hợp lệ rất phổ biến. Thiết lập baseline/ownership và tương quan với deployment trước khi nâng cảnh báo.

## 8. Parameterized query giúp cả phòng vệ lẫn monitoring

Thay vì:

```js
// Anti-pattern chỉ để minh họa:
const sql = "SELECT id FROM orders WHERE order_id = '" + req.query.id + "'";
```

Dùng một query template cố định:

```js
const QUERY_ID = "orders.get_by_id.v1";
const SQL =
  "SELECT id, status FROM orders " +
  "WHERE tenant_id = $1 AND order_id = $2";

const result = await db.query(SQL, [principal.tenantId, validatedOrderId]);
```

Nhờ parameter binding, dấu nháy hoặc ký tự SQL trong `validatedOrderId` (nếu contract cho phép) không trở thành SQL grammar. **Query template ID** phản ánh code path, không phải raw user value.

### Những điểm cần nhớ

- Prepared statement bảo vệ **values**, không bind table/schema/column names như values.
- Dynamic sort/column selection cần **allowlist mapping** từ business keys sang SQL identifiers/clauses do code sở hữu.
- Parameter binding không thay **object-level authorization**: `principal.tenantId` phải đến từ context đã xác thực.
- Monitoring không nên đưa bound parameters vào metrics labels hoặc logs mặc định.
- SQL query **không gây syntax error** vẫn cần giới hạn DB privileges, RLS khi phù hợp và tests.

## 9. Thiết kế telemetry schema để điều tra được và không rò dữ liệu

Một sự kiện **query failed** nên ghi những metadata đã được **định danh hóa theo contract**, không lấy nguyên SQL source hoặc giá trị user làm event label.

```json
{
  "eventType": "db.query.failed",
  "timestamp": "2026-11-30T08:00:00Z",
  "service": "order-api",
  "environment": "production",
  "operation": "orders.read",
  "queryTemplateId": "orders.get_by_id.v1",
  "dbSystem": "postgresql",
  "dbRoleGroup": "api_read",
  "errorCode": "42601",
  "errorGroup": "sql_syntax",
  "deploymentVersion": "order-api-42",
  "requestId": "req_6d2a",
  "traceId": "tr_820b",
  "durationMs": 13
}
```

Đây là **sự kiện minh họa**; một template cố định như `orders.get_by_id.v1` không nên thường xuyên gây `42601`, nên cần xem source code/deploy nếu xuất hiện. `requestId`/`traceId` để **correlate trong logs/traces**, không dùng làm labels cho metrics có cardinality giới hạn.

### Phân chia trường theo mục đích

| Trường | Ý nghĩa | Có nên làm metric label? |
| --- | --- | --- |
| `service`, `environment` | Workload/cluster | Có, trong danh sách bounded |
| `operation` / route group | Chức năng nghiệp vụ | Có, nếu là route template được chuẩn hóa |
| `queryTemplateId` | Template code sở hữu | Có điều kiện; cần giới hạn registry/cardinality |
| `errorGroup` | `sql_syntax`, `resolution`, `privilege`, `data`, `other` | Có, bounded |
| `errorCode` | Structured DB code | Có điều kiện; mã lỗi phải bounded |
| `deploymentVersion` | Liên hệ rollout | Dùng trong logs/traces; metric labels tùy cardinality budget |
| `requestId`, `traceId` | Correlation | Không dùng làm metric labels |
| `actorId`, `tenantId` | Identity/tenant context | Thường tránh metric labels; log có redaction/access control |
| `sql`, `parameters` | Có thể chứa PII, secrets, user text | **Không ghi mặc định** |

### Độ tin cậy của metadata

Route group phải lấy từ **router definition** (ví dụ `GET /orders/:id`), không dùng raw path như `/orders/user-supplied-value`. `dbRoleGroup` cần đến từ cấu hình datasource/DB đã xác minh, không lấy từ raw client header. `queryTemplateId` nên là **enum/literal của code**, không dùng attacker-controlled string làm metric dimension.

### Một error event không đủ để gán ý định

Không gắn `isAttack=true` chỉ vì `errorCode=42601`. Nếu hệ thống có risk scoring, phải tách **observed facts** (error code, template, frequency) khỏi **assessment** (suspected injection) và có quy trình xác minh để giảm sai lệch.

## 10. Bảo vệ log SQL: điều gì không nên ghi?

Một số DB/ORM/drivers cho phép log toàn bộ SQL statement và bound parameters. Trong môi trường security monitoring, điều này rất hấp dẫn nhưng có rủi ro nghiêm trọng:

- SQL literals có thể chứa **email, địa chỉ, token, tài khoản, nội dung tin nhắn hoặc dữ liệu y tế**.
- Bound values có thể chứa những secret dùng cho authentication hoặc payments.
- Raw user input có newline/control characters gây **log forging** nếu không serialize có cấu trúc.
- Exception message hoặc query text có thể chứa chuỗi gây **HTML injection** trong log viewer.
- Logs có retention dài hơn hệ thống nghiệp vụ và quyền đọc rộng hơn.

### Nguyên tắc telemetry tối thiểu

```text
Ưu tiên: eventType + queryTemplateId + DB error code + service + trace
Thêm khi cần: route group + role group + deployment + response status
Không mặc định: raw SQL + bound parameters + full request body + credentials
```

Trong điều tra có phê duyệt, có thể thu thập thêm **statement shape đã sanitize** hoặc evidence có hạn chế truy cập, TTL và access audit. **Không coi việc hash nguyên raw SQL là cơ chế ẩn PII chắc chắn**: chuỗi đầu vào có thể ngắn/dự đoán được, và hash có thể làm lộ việc một value xuất hiện.

### Log viewers là một output sink

Nếu dashboard render error message, SQL statement hoặc client-supplied text, hãy dùng **HTML text binding/output encoding**. Không đưa `error.message` vào `innerHTML`. Monitoring pipeline không được trở thành một nơi mới cho stored XSS.

## 11. PostgreSQL: nguồn tín hiệu thực và giới hạn

Một triển khai PostgreSQL thường có các nhóm nguồn:

1. **Application driver errors** cung cấp SQLSTATE được correlation với operation/request.
2. **PostgreSQL server logs** cung cấp server-side error metadata tùy cấu hình logging.
3. **`pg_stat_statements`** giúp phân tích thống kê statement/query shape được tracking.
4. **`pg_stat_activity`**, DB health metrics, lock/latency statistics hỗ trợ phân biệt lỗi app với hạ tầng.
5. **Audit extension/tooling** nếu được phê duyệt, cung cấp hoạt động có cấu trúc nhưng cần kiểm soát chi phí và dữ liệu.

### Các lựa chọn logging phổ biến

PostgreSQL có các tham số như `logging_collector`, `log_destination`, `log_line_prefix`, `log_min_error_statement`, `log_min_duration_statement` và `log_statement`. Chi tiết format/hỗ trợ phụ thuộc phiên bản và hạ tầng.

```conf
# Minh họa định dạng metadata cho PostgreSQL logs,
# KHÔNG phải cấu hình áp dụng nguyên xi cho mọi production cluster.
log_line_prefix = '%m [%p] user=%u,db=%d,app=%a,session=%c,tx=%x '
```

Một prefix như vậy có thể giúp liên kết **database login, application_name, session/process và transaction** với sự kiện. Nhưng `application_name` thường do client đặt, nên **chỉ hỗ trợ correlation**, không tự chứng minh HTTP principal hoặc authentication của end user.

### Cảnh báo riêng về statement logging

`log_min_error_statement` có thể ghi **câu SQL gây lỗi**; `log_statement` hoặc duration logs có thể ghi statements. Nếu ứng dụng dùng raw input trong SQL hoặc tool interpolate parameters, **logs có thể chứa dữ liệu nhạy cảm**. Trước khi bật:

- Đánh giá phân loại dữ liệu, địa chỉ logs, retention và quyền truy cập.
- Xem xét server-side `log_parameter_max_length` và `log_parameter_max_length_on_error` nếu phiên bản hỗ trợ, cùng behavior thực tế.
- Đảm bảo forwarding/redaction không làm mất error codes/traces cần điều tra.
- Test volume/chi phí khi lỗi tăng đột biến và tránh log storms.
- Không tự bật mức logging toàn statement vô thời hạn chỉ để “bắt SQLi”.

### Không dựa duy nhất vào chuỗi “ERROR: syntax error”

Thông điệp human-readable có thể chứa vị trí cú pháp, SQL statement và input fragments. Một collector nên parse **structured fields/error codes** nếu logging format hỗ trợ. Nếu hạ tầng chỉ có text logs, quy tắc regex là lớp tạm thời, cần kiểm tra parser version và không được đưa raw log text thành dashboard HTML không escape.

## 12. `pg_stat_statements`: query fingerprint hữu ích nhưng không toàn năng

Extension `pg_stat_statements` của PostgreSQL tổng hợp thống kê những statements được theo dõi, có thể gồm **normalized query**, calls, execution time và query identifier tùy version/config.

### Một truy vấn quan sát điển hình

```sql
-- Chạy từ tài khoản có quyền quan sát phù hợp.
SELECT
    queryid,
    calls,
    total_exec_time,
    mean_exec_time
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 20;
```

Ví dụ này giả định extension có sẵn và version hỗ trợ các cột `total_exec_time`/`mean_exec_time`. Việc cài extension, preload, reset statistics và quyền xem query text là các quyết định vận hành riêng; **không cấp superuser cho API runtime** chỉ để lấy thống kê.

### Những giới hạn cần ghi rõ

- `pg_stat_statements` không phải công cụ ghi đầy đủ **mọi parse failure**; câu SQL sai có thể bị từ chối trước đường được thống kê.
- Query normalization **không tương đương** loại mọi PII hoặc che mọi literal trong tất cả trường hợp.
- `queryid`/fingerprint có thể thay đổi theo phiên bản, configuration, catalog/object metadata hoặc thuật toán; không dùng như business ID vĩnh viễn.
- Dynamic SQL trong functions, prepared statements, nested queries hoặc ORM có tracking behavior phụ thuộc cấu hình/phiên bản.
- Statistics có thể reset, evict các entries hoặc chịu giới hạn số tracked statements; không coi absence là bằng chứng không có truy vấn.
- Những queries mới có thể là deploy/migration hợp lệ, không phải mặc định là injection.

### Phối hợp ba luồng quan sát

```text
Driver SQLSTATE errors  ─┐
App query template IDs  ─┼──> correlation và triage
DB normalized statistics ─┘
```

Nếu ứng dụng ghi nhận `42601` nhưng `pg_stat_statements` không có entry tương ứng, điều đó **không mâu thuẫn**: câu SQL có thể không vượt qua parsing hoặc statistics có policy giới hạn. Điều tra ở app/db error logs theo trace và thời điểm.

## 13. MySQL/MariaDB và SQL Server: chọn đúng nguồn quan sát

### MySQL/MariaDB

Với MySQL, các nguồn có thể gồm **driver error number**, Performance Schema statement events/digests, application traces và database error logs tùy phiên bản. Một câu lỗi `ER_PARSE_ERROR` (thường error number `1064`) nên được phân nhóm riêng với errors do missing column hoặc denied permission.

```text
db.system = mysql
vendorErrorNumber = 1064
errorGroup = sql_syntax
operation = orders.search
queryTemplateId = orders.search.v2
```

Performance Schema digests hữu ích để xem query shapes, nhưng **không bảo đảm toàn bộ parser failures ở mọi phiên bản/cấu hình**. Trước khi triển khai alert, xác minh event consumer/summary tables được bật và retention/ring buffer behavior.

### SQL Server

Với SQL Server, có thể kết hợp **application driver error number**, Extended Events sessions (được thiết kế và giới hạn phù hợp), Query Store và monitoring của SQL Server. Error number `102` thường liên quan cú pháp; `207`/`208` phản ánh object resolution; `229` liên quan quyền.

Query Store giúp phân tích query performance/plans nhưng **không phải stream đầy đủ mọi SQL parser failures**. Extended Events có khả năng quan sát server errors nếu được cấu hình; việc ghi SQL text hoặc input parameters phải xem xét dữ liệu nhạy cảm và chi phí.

### Đồng nhất schema, không đồng nhất mã lỗi

Một lớp telemetry chung có thể chuẩn hóa:

```text
errorGroup = sql_syntax | resolution | privilege | data_validation | transient | other
dbSystem   = postgresql | mysql | mssql | ...
vendorCode = SQLSTATE hoặc vendor number
```

Nhưng mapping phải **cụ thể theo database và driver**. Đừng coi `SQLSTATE 42000` trên MySQL tương đương chính xác `42601` PostgreSQL.

## 14. Node.js/pg: instrument query bằng ID cố định, không log parameters

Ví dụ dưới đây mô tả một wrapper ghi **attempts, outcome và structured SQLSTATE**. `metrics` và `logger` là interfaces do ứng dụng cung cấp; chúng không được serialise raw parameters.

```js
const PG_CODE_GROUP = Object.freeze({
  "42601": "sql_syntax",
  "42P01": "resolution",
  "42703": "resolution",
  "42883": "resolution",
  "42501": "privilege",
  "22P02": "data_validation",
  "57014": "canceled",
  "40P01": "concurrency",
  "23505": "constraint",
});

function classifyPgCode(code) {
  if (typeof code !== "string") return "other";
  return PG_CODE_GROUP[code] ?? "other";
}

async function executeObservedQuery({
  client, sql, params, queryId, operation, metrics, logger, traceId
}) {
  // queryId/operation là literal do code caller sở hữu,
  // không được lấy từ request JSON.
  metrics.inc("db_query_attempts_total", {
    operation,
    query_id: queryId,
  });

  try {
    const result = await client.query(sql, params);
    metrics.inc("db_query_results_total", {
      operation, query_id: queryId, outcome: "success",
    });
    return result;
  } catch (err) {
    const code = typeof err?.code === "string" ? err.code : "unknown";
    const group = classifyPgCode(code);

    metrics.inc("db_query_errors_total", {
      operation, query_id: queryId, error_group: group,
    });

    logger.warn({
      event: "db.query.failed",
      operation,
      queryTemplateId: queryId,
      dbSystem: "postgresql",
      errorCode: code,
      errorGroup: group,
      traceId,
      // Không log err.message, sql, params theo mặc định.
    });
    throw err;
  }
}
```

### Tại sao wrapper này cần review thêm?

`queryId` và `operation` có thể trở thành **high-cardinality labels** nếu caller cho input tùy ý. Trong production, hãy kiểm tra chúng thuộc **registry/enum bounded**; nếu không, map thành `unknown` và log một event giới hạn. `traceId` cần nằm trong log/tracing, **không** thành metric label.

### Một call site đúng

```js
const result = await executeObservedQuery({
  client: pool,
  sql: "SELECT id, status FROM orders " +
       "WHERE tenant_id = $1 AND order_id = $2",
  params: [principal.tenantId, validatedOrderId],
  queryId: "orders.get_by_id.v1",
  operation: "orders.read",
  metrics,
  logger,
  traceId,
});
```

`principal.tenantId` phải đã qua authorization. Wrapper chỉ quan sát; **nó không tự ngăn SQL injection** nếu ai đó truyền raw dynamic SQL trong `sql`. Phòng vệ nằm ở code tạo SQL, DB privileges và policies.

### Lưu ý transaction/retry

Nếu function được gọi trong transaction, phải dùng **đúng transaction client** thay vì pool không cùng connection. Khi một statement làm transaction bị lỗi, caller xử lý rollback. Tránh tự retry mọi database error trong wrapper, vì `42601` thường là **permanent error** và retry làm tăng noise/DoS.

## 15. Java/Spring: log lỗi bằng metadata, không ép message thành query evidence

Trong Java/JDBC, `SQLException` có `getSQLState()` và `getErrorCode()`. Spring có thể chuyển đổi một số lỗi thành `DataAccessException`; có thể cần duyệt **cause chain** để lấy JDBC metadata.

```java
import java.sql.SQLException;

public final class SqlErrorClassifier {
    public record SqlFailure(
        String sqlState,
        int vendorCode,
        String group
    ) {}

    public static SqlFailure classify(Throwable error) {
        Throwable current = error;
        while (current != null) {
            if (current instanceof SQLException sql) {
                String state = sql.getSQLState();
                String group = "other";
                if ("42601".equals(state)) {
                    group = "sql_syntax";
                } else if ("42501".equals(state)) {
                    group = "privilege";
                } else if ("42P01".equals(state) ||
                           "42703".equals(state)) {
                    group = "resolution";
                }
                return new SqlFailure(
                    state == null ? "unknown" : state,
                    sql.getErrorCode(),
                    group
                );
            }
            current = current.getCause();
        }
        return new SqlFailure("unknown", 0, "other");
    }
}
```

Đoạn code chỉ minh họa phân nhóm cho PostgreSQL. JDBC `vendorCode` khác giữa databases; với MySQL/SQL Server nên có classifier riêng theo `database product/driver`. Chú ý `SQLException.getNextException()` có thể mang thông tin bổ sung ngoài `getCause()` trong một số tình huống; nếu cần coverage đầy đủ, thiết kế có giới hạn vòng lặp và không log nội dung raw của chain.

### Instrument ở tầng nào?

- Repository/service operation có **query template ID** và principal/tenant context.
- JDBC/ORM diagnostics cung cấp **duration, error code, rows affected** theo khả năng.
- Spring AOP/filter có thể thêm request/trace metadata đã xác minh.
- ORM SQL debug logs **không nên bật kèm bind values** trên production mà chưa review PII.

Không dùng `DataAccessException.getMessage()` để làm metric label. Ngay cả thông điệp về query lỗi cũng có thể chứa SQL text, parameters hoặc tên bảng nhạy cảm.

## 16. Python/SQLAlchemy: phân loại lỗi mà không in statement/params

SQLAlchemy thường bọc DBAPI errors trong `DBAPIError` và giữ exception gốc ở `orig`. Ví dụ xử lý tại một repository wrapper:

```python
import logging
from sqlalchemy.exc import DBAPIError

logger = logging.getLogger("db_observability")

def query_order(session, principal, order_id):
    template_id = "orders.get_by_id.v1"
    try:
        # Statement được build từ SQLAlchemy expressions cố định;
        # order_id/tenant_id là bound values.
        return session.execute(
            order_query_statement,
            {"order_id": order_id, "tenant_id": principal.tenant_id},
        ).all()
    except DBAPIError as exc:
        # psycopg3 thường cung cấp .sqlstate; driver khác có API khác.
        code = getattr(exc.orig, "sqlstate", None) or "unknown"
        group = {
            "42601": "sql_syntax",
            "42P01": "resolution",
            "42501": "privilege",
        }.get(code, "other")

        logger.warning(
            "db_query_failed",
            extra={
                "query_template_id": template_id,
                "error_code": code,
                "error_group": group,
            },
        )
        raise
```

`order_query_statement` là SQLAlchemy statement đã được định nghĩa ở code; `principal` phải chứa tenant context đã xác thực. Đây là minh họa, không phải module chạy độc lập. Đặc biệt, **không log `str(exc)`/`exc.statement`/`exc.params`** theo mặc định: tùy engine và cấu hình, chúng có thể chứa SQL và dữ liệu.

### Chú ý trạng thái transaction

Sau DBAPI error, `Session`/transaction có thể cần rollback trước khi tiếp tục. Monitoring wrapper không nên nuốt exception và tiếp tục query trong một session đã thất bại. Dùng transaction lifecycle phù hợp với SQLAlchemy version và framework đang chạy.

## 17. Distributed tracing: liên kết lỗi DB với request và service path

Một hệ thống có thể có luồng:

```text
Browser → API Gateway → Orders API → Report Service → Database
                          └────────→ Queue Worker → Database
```

Một syntax error tại Report Service chỉ có ý nghĩa khi biết nó phát sinh từ **loại thao tác, version và upstream request** nào. Distributed tracing giúp kết nối spans qua HTTP/gRPC/messaging, nhưng **trace context không phải authentication context**.

### Các thuộc tính cần có và cần tránh

| Thuộc tính span/event | Tác dụng | Lưu ý |
| --- | --- | --- |
| `service.name` | Service đang thực thi | Giá trị cấu hình đáng tin |
| `db.system.name` / tương đương theo semantic convention | DB vendor | Kiểm tra OpenTelemetry version |
| `db.operation.name` / operation group | `SELECT`, `UPDATE`, v.v. | Không suy quyền chỉ từ tên |
| `db.query.summary` / application query ID | Tóm tắt shape | Nên bounded, không raw parameters |
| `error.type` / DB code | Loại lỗi | Kiểm tra semantic conventions đang dùng |
| `http.route` | Route template | Không dùng raw URL path có user ID |
| `trace_id` / `span_id` | Correlation | Không đặt làm metric labels |
| `db.query.text` / SQL statement | Có thể chẩn đoán SQL | **Rủi ro PII**, không ghi mặc định |

OpenTelemetry semantic conventions **có thể thay đổi tên hoặc stability status theo version**; ví dụ ở đây là các khái niệm chứ không phải yêu cầu tất cả SDK phải emit đúng từng key. Trước khi bật auto-instrumentation, kiểm tra **phiên bản package/collector, sanitizer settings và suppression options**.

### Trace propagation qua queue

Một worker có thể xử lý event hàng phút sau HTTP request. Có thể liên kết trace bằng messaging headers hoặc trace links theo thiết kế, nhưng không nên coi `traceparent` do client gửi là bằng chứng event được publisher có quyền phát. **Peer identity, message schema và business authorization là lớp riêng**.

### Sampling không được xóa sạch errors

Nếu chỉ sample 1% traces, một anomaly hiếm có thể không có distributed trace chi tiết. Có thể giữ **counter errors đầy đủ**, logs bounded và chọn error-triggered sampling/tail sampling nếu hạ tầng hỗ trợ. Phải cân bằng chi phí và PII policy; không quyết định bằng việc thu toàn bộ SQL text.

## 18. Thiết kế metrics có cardinality hữu hạn

Metrics kiểu counter/histogram giúp phát hiện rate changes, nhưng một thiết kế nhãn sai có thể gây **cardinality explosion** khi attacker kiểm soát path, SQL text hoặc input value.

### Bộ metrics tham khảo

```text
db_query_attempts_total{service,operation,query_id}
db_query_errors_total{service,operation,query_id,error_group}
db_query_duration_seconds_bucket{service,operation,query_id,le}
request_validation_rejects_total{service,route_group,reason}
db_privilege_denials_total{service,db_role_group,operation}
```

Đây là tên **minh họa** cho một hệ thống custom instrumentation; nếu dùng OpenTelemetry metrics đã chuẩn hóa, ưu tiên naming và labels theo conventions hiện hành để tránh nhân đôi. `query_id` phải thuộc **tập đăng ký có giới hạn**, không là raw hash của mọi câu SQL được tạo động.

### Labels nên loại bỏ

```text
Không gắn vào metrics:
  raw_sql, sql_parameters, request_body, email, token,
  actor_id, arbitrary_tenant_id, request_id, trace_id,
  raw_url_path, raw_db_error_message
```

Khi cần phân tích một tenant cụ thể do sự cố, dùng **traces/logs được phân quyền và đã giảm nhạy cảm**, không tạo metric series riêng cho hàng triệu tenants.

### Chỉ số cần so sánh cùng denominator

Ví dụ:

```text
syntax_error_rate =
    syntax_errors_in_window / all_query_attempts_in_same_window
```

Nếu traffic tăng 100 lần, số syntax errors tuyệt đối có thể tăng dù **tỷ lệ không thay đổi**. Ngược lại, một endpoint ít traffic có một lỗi duy nhất cho tỷ lệ 100%; vì vậy alert cần xét **minimum volume** và baseline.

### Tránh chia sai tập mẫu

Nếu numerator đếm lỗi ở PostgreSQL runtime pool nhưng denominator đếm queries toàn ứng dụng (gồm Redis, search index hoặc DB khác), tỷ lệ không còn ý nghĩa. Cùng một aggregation phải dùng **DB/service/operation và time window tương thích**. Missing metrics do sampler hoặc instrumentation gaps cần được đánh dấu, không âm thầm coi là zero error.

## 19. Xây baseline: thời điểm, workload, deploy và chu kỳ vận hành

Một hệ thống không có baseline dễ mắc hai lỗi: **cảnh báo mọi thứ** hoặc **bỏ qua tín hiệu nghiêm trọng**. Baseline nên chia theo workload/operation:

| Nhóm workload | Điều có thể là bình thường |
| --- | --- |
| Public search API | Nhiều requests, một số invalid values thường xuyên |
| Internal scheduled report | Ít requests nhưng SQL rất phức tạp; có thay đổi theo phiên bản |
| Migration/deployment | Một số query shapes/DDL mới theo change window |
| ETL/import worker | Batch writes, data type/constraint errors từ records lỗi |
| Interactive admin tool | Query shapes rộng hơn API thông thường nhưng có RBAC/audit |
| Multi-tenant runtime | Cùng templates, nhưng nhiều tenants/authorized principals |

### Thiết lập baseline thực tế

1. Ghi **service, operation, query ID và DB role group** từ code/registry.
2. Xác định số lượng lỗi parser thực tế theo **cửa sổ thời gian** và traffic.
3. Phân biệt **production steady state** với canary, migration, test/staging và incident windows.
4. Ghi lịch sử deploy, ORM version, schema migrations và feature flags.
5. Cần đủ data để đo biến động ngày/tuần, tránh suy từ một ngày đặc biệt.
6. Tạo **known expected SQL shapes** và exceptions được phê duyệt có owner/expiry.
7. Quy định policy review khi threshold thay đổi; không tự “học” baseline mới trong khi đang có sự cố.

### Nếu baseline lịch sử chưa có

Ban đầu chạy **observe-only**, định nghĩa rule dựa trên minimum counts, new template IDs và privilege denials. Sau đó hiệu chỉnh alert bằng dữ liệu thực, review false positives và scope tác động. Không tuyên bố một threshold như “5 errors mỗi phút = attack” là chuẩn chung cho mọi công ty.

## 20. Detection rules: bắt đầu đơn giản, đừng biến SQL lỗi thành chữ ký tấn công

Một rule cơ bản có thể tìm **sự tăng bất thường của nhóm `sql_syntax`** theo service/route group hoặc query template ID.

### Ví dụ điều kiện bằng lời

```text
Window = 5 phút
AND query attempts >= 100
AND syntax errors >= 10
AND syntax error ratio >= 5%
AND error rate cao hơn baseline của operation
THEN tạo tín hiệu cần triage
```

Những con số là **fixture minh họa để test detection logic**, không phải ngưỡng khuyến nghị áp trực tiếp vào production. Một hệ thống ít traffic hoặc có query migration hợp lệ cần policy khác. Cảnh báo mạnh hơn khi đồng thời xuất hiện **query-shape drift, privilege denials hoặc authz anomalies**.

### PromQL minh họa nếu có counter tương thích

```promql
sum by (service, operation) (
  increase(db_query_errors_total{error_group="sql_syntax"}[5m])
)
/
clamp_min(
  sum by (service, operation) (
    increase(db_query_attempts_total[5m])
  ),
  1
)
```

Biểu thức này chỉ tính **error ratio** (không gồm minimum volume, baseline hoặc multi-signal correlation). Một alert thật cần thêm điều kiện attempts/error counts, thời gian `for` phù hợp, môi trường, noise suppression khi có deploy, và test quy tắc metric naming/labels. `clamp_min(...,1)` giúp tránh chia zero nhưng **không làm kết quả đáng tin khi traffic quá thấp**.

### Rule mới với query template ID lạ

Nếu một operation chỉ được phép gọi `orders.get_by_id.v1` và `orders.list_by_status.v2`, một **query ID không đăng ký** cần tạo event và review. Nhưng một attacker không thể được trao quyền “đăng ký query ID mới” chỉ bằng cách tự đặt field trong request; registry phải do code/config đã review kiểm soát.

### Rule permission anomaly

Một API runtime read-only nhận lỗi permission khi cố chạy DDL hoặc ghi vào schema admin có thể đáng ưu tiên, **dù tổng số errors rất nhỏ**. Kiểm tra DB grants, caller, code path, deployment và audit events. Không cần chờ tỷ lệ syntax error cao mới điều tra một quyền vượt scope rõ ràng.

## 21. Correlation: ghép những tín hiệu độc lập

**Tín hiệu mạnh thường xuất hiện khi nhiều quan sát độc lập cùng trỏ về một đường nguồn→sink.** Một cách nhìn:

```mermaid
flowchart LR
    A["WAF / HTTP validation rejects"] --> C["Correlation: service + route + time + trace"]
    B["DB SQLSTATE 42601 hoặc query-shape drift"] --> C
    D["AuthZ failures / tenant mismatch"] --> C
    E["DB privilege denied / rows anomaly"] --> C
    F["Deployment & schema change timeline"] --> C
    C --> G{"Triage có bằng chứng"}
    G -->|"Bug / rollout"| H["Fix query construction, migration, tests"]
    G -->|"Injection suspected"| I["Contain + review source-to-sink"]
    G -->|"Chưa đủ dữ liệu"| J["Collect bounded evidence, review"]
```

### Ví dụ chuỗi đáng điều tra

```text
15:02  New deployment: none
15:04  Route /orders/:id shows abnormal validation rejects
15:04  Same service has 42601 errors in one query template
15:05  DB runtime role gets a new privilege-denied event
15:05  Request IDs correlate to one source group, volume rises
```

**Kết luận đúng ở bước này:** có một **cụm hoạt động bất thường** đủ cơ sở mở điều tra. Chưa thể tuyên bố dữ liệu đã bị lộ, đã xảy ra SQLi thành công hoặc chỉ một IP là attacker. Phải kiểm tra code path, DB behavior và dữ liệu thực.

### Dữ liệu có thể bị mất trên đường correlation

Một HTTP request có thể chạy nhiều DB queries, một queue job có thể không thuộc request hiện hành, và shared DB account không tự mang HTTP principal. Tracing headers có thể do upstream client tự đặt. Hãy dùng **trusted tracing context, application logs và DB session metadata** theo từng tầng; không giả định mọi log line tự tương ứng một người dùng.

## 22. Giảm false positives: biết khi nào lỗi không phải SQL injection

Một lỗi parser xuất hiện đột ngột thường có những nguyên nhân hợp lệ:

- **Migration out of order:** code chạy query dùng column chưa được deploy.
- **ORM/driver upgrade:** SQL dialect hoặc quoted identifiers thay đổi.
- **Feature rollout:** một template SQL mới chưa được kiểm thử trên production DB version.
- **Dynamic reporting:** báo cáo hợp lệ tạo nhiều SQL shapes khác nhau.
- **Search data:** một query builder xử lý một loại filter/enum sai.
- **Tenant schema drift:** một tenant DB/schema chưa migration.
- **Concurrency/load:** timeouts và retries làm triệu chứng bị trộn với lỗi thực.
- **Permission rollout:** DB grant chưa được triển khai khi service đổi chức năng.

### Kỹ thuật chống noise

1. Tag deploy/feature flag/migration windows nhưng **không tắt toàn bộ cảnh báo bảo mật**.
2. Có owner cho query template và service operation.
3. Chia classifier cho `syntax`, `resolution`, `data_validation`, `privilege`, `transient`.
4. Dùng minimum count, rate, baseline và mức độ tác động tới dữ liệu.
5. Giới hạn alerts trùng lặp, dùng incident grouping theo operation/service.
6. Cho phép suppression **có reason/expiry/reviewer**; không mở “ignore forever”.
7. Điều tra một mẫu sự kiện có đại diện, tránh truy xuất raw payload của toàn bộ người dùng.

### Đừng loại bỏ hoàn toàn 42601 vì “hay gặp khi deploy”

Một bug SQL syntax xảy ra sau deploy cũng cần sửa, vì nó làm giảm availability hoặc che tín hiệu khác. Chỉ **phân loại và điều chỉnh ưu tiên phản ứng**, không làm mờ mọi errors.

## 23. Sampling, alert fatigue và xử lý lưu lượng lớn

Một attacker hoặc bug có thể kích hoạt hàng nghìn SQL parser errors mỗi giây. Nếu collector ghi raw errors không giới hạn, monitoring có thể trở thành **điểm tắc nghẽn** hoặc phát tán dữ liệu nhạy cảm.

### Tách ba tầng

| Tầng | Khuyến nghị |
| --- | --- |
| **Counters/histograms** | Ghi tổng hợp bounded labels; ưu tiên duy trì độ phủ |
| **Structured logs** | Rate-limit/deduplicate ở mức phù hợp, lưu đại diện có correlation ID |
| **Detailed traces** | Tail/error sampling hoặc theo điều tra có kiểm soát, tránh ghi raw params |

Khi sampling, log rõ **sampling rate và reason** để nhà phân tích không nhầm một tập events được chọn làm toàn bộ lưu lượng. Đừng bỏ counters chỉ vì logs đã sampled.

### Phòng DoS tại nguồn

Monitoring không thay rate limiting/quotas, query timeout, statement resource limits, connection pool bounds và input size limits. Những lỗi parser do request không hợp lệ nên được **reject sớm qua schema/type validation** khi thích hợp, nhưng không chặn các ký tự hợp lệ chỉ để giảm error count.

### Cẩn trọng với tự động ban IP

Một IP có thể là NAT, proxy, corporate gateway hoặc shared network. Không tự ban/khóa tài khoản chỉ dựa vào vài syntax errors nếu chưa có confidence/threat model. Nếu tự động containment được cho phép, cần scope, cooldown, audit, khả năng rollback và đánh giá ảnh hưởng tới người dùng hợp lệ.

## 24. Triage playbook: từ alert đến nguyên nhân

Khi có alert `sql_syntax` hoặc query-shape anomaly, áp một quy trình có thể lặp lại.

### Bước 1 — Xác minh chất lượng tín hiệu

Kiểm tra: error code có được map đúng vendor không? Denominator attempts có đầy đủ không? Collector có vừa thay version? Traffic có biến động? Query ID có phải literal của code không?

### Bước 2 — Xác định scope và ảnh hưởng

Phân nhóm theo service, operation, query template ID, deployment, DB role group và thời điểm. Xem response error rate, latency, rows affected và user-facing incident indicators. Không nêu tên “bị khai thác” nếu mới có parser errors.

### Bước 3 — Đối chiếu thay đổi hợp lệ

Kiểm tra deployment, DB migration, feature flags, schema permissions, driver/ORM upgrades, scheduled reporting. Nếu khớp một thay đổi có owner, phân loại tạm thời theo bằng chứng nhưng vẫn xác minh behavior.

### Bước 4 — Truy nguồn SQL source

Review code path xây query: có `execute(rawString)`, string concatenation, dynamic identifiers không được allowlist, generic ORM `literal` hoặc raw filters từ client không? Có parameter binding đầy đủ ở mọi value? Có prepared statements thực sự hoạt động ở driver đang dùng?

### Bước 5 — Kiểm tra quyền và side effects

DB account có least privilege không? Có query nào đã thành công nhưng vượt tenant/owner scope? Có dữ liệu read/modified không đúng quyền? **Một lỗi SQL parser không tự chứng minh dữ liệu an toàn hoặc đã bị ảnh hưởng**.

### Bước 6 — Quyết định response và khắc phục

Nếu là lỗi deploy, hotfix/rollback theo thay đổi; nếu có dấu hiệu injection thật, khoanh vùng endpoint, giảm quyền, chặn đường raw SQL theo policy và kích hoạt incident response phù hợp. Viết regression tests cho input→query boundary và update monitoring signals.

### Những bằng chứng nên lưu

```text
Alert window + metric formula/version
Service / operation / query template ID
DB system + structured error code
Deploy/migration/feature flag timeline
Correlated request/trace IDs
Code path / query builder source review
Actual DB role/grants + data scope assessment
Observed impact vs suspected impact
Containment / fix / regression test links
```

Không cần lưu **nguyên raw query chứa dữ liệu khách hàng** trong ticket hoặc chat công khai để điều tra. Dùng evidence có redaction và quyền truy cập phù hợp.

## 25. Incident response: nếu nghi có SQL injection thật

Khi bằng chứng vượt ngưỡng “query lỗi” và chỉ ra khả năng **user-controlled SQL structure** hoặc **truy cập ngoài quyền**, quy trình cần chuyển từ monitoring sang ứng phó sự cố theo chính sách tổ chức.

### Những hành động có thể phù hợp theo mức độ rủi ro

1. **Khoanh vùng đường thực thi**: endpoint/worker/query builder nào đang nối untrusted data vào SQL source?
2. **Giảm phơi nhiễm**: tắt feature rủi ro, áp routing/permission policy, hoặc triển khai hotfix/rollback đã review.
3. **Giữ bằng chứng tối thiểu cần thiết**: error codes, trace IDs, timestamps, DB audit metadata và thay đổi hệ thống liên quan.
4. **Đánh giá quyền DB**: role có `SELECT`/`UPDATE`/`DELETE`/DDL/`EXECUTE` gì? Có owner/`BYPASSRLS` không?
5. **Xác minh tác động thực**: có hàng dữ liệu nào bị xem, sửa, xóa hoặc export trái phép? Có side effects sang hệ khác không?
6. **Xử lý secrets/credentials** nếu có dấu hiệu lộ, theo kế hoạch rotation và thu hồi phiên thực tế.
7. **Sửa nguyên nhân tại source-to-sink**: parameter binding, allowlist identifiers, hạn chế DB grants, object authorization.
8. **Chạy regression/security tests** trong môi trường cô lập, không phát tán payload nhạy cảm vào production.
9. **Theo dõi sau remediation**: syntax errors, query-shape drift, privilege anomalies và data integrity.
10. **Theo quy trình thông báo** nếu có tác động dữ liệu người dùng; không tự suy kết luận pháp lý từ một log entry.

### Không “sửa” bằng cách giấu lỗi

Không đổi catch block thành “nếu SQL syntax error thì trả `200` và bỏ qua”, tắt DB error logs hoàn toàn, hoặc cho application dùng admin credentials để vượt `permission denied`. Các cách đó chỉ **che tín hiệu hoặc tăng quyền**, không xử lý SQL injection.

### Sự cố vận hành chưa chắc là security incident

Một migration lỗi làm toàn bộ service nhận `42703` là sự cố availability, không tự chứng minh tấn công. Tuy nhiên nếu lỗi này gây fallback sang một query path ít kiểm soát, mức rủi ro bảo mật có thể tăng. Phân loại theo **tác động và bằng chứng**, không chỉ tên error.

## 26. Logging retention, quyền truy cập và dữ liệu nhạy cảm

DB monitoring là **hệ thống xử lý dữ liệu**. Nếu quan sát không cẩn thận, logs có thể trở thành một bản sao của dữ liệu khách hàng với quyền truy cập rộng, retention dài và đường xuất ra ngoài.

### Kiểm soát tối thiểu

| Mục tiêu | Thực hành |
| --- | --- |
| Giảm thu thập | Query template IDs + structured codes thay raw SQL/params |
| Truy cập | RBAC cho logs/traces, tách môi trường và tenant theo nhu cầu |
| Retention | TTL theo chính sách; raw evidence chỉ giữ khi điều tra có phê duyệt |
| Redaction | Token, secrets, PII, SQL literal values, DSN, cookies |
| Integrity | Phân biệt event do application phát với user-supplied fields; audit thay đổi rules |
| Export | Hạn chế tải hàng loạt logs, kiểm soát incident ticket attachments |
| Viewer safety | Render log/message như **text**, không raw HTML |
| Availability | Bounded ingestion, sampling, rate limits và backpressure |

### Redaction phải xảy ra sớm

Nếu hệ thống gửi raw SQL/parameters từ ứng dụng đến collector rồi mới redaction, dữ liệu nhạy cảm đã đi qua **thêm một thành phần và network hop**. Khi có thể, instrument ngay tại application bằng **template ID và error metadata không chứa values**. Nếu cần enrichment ở collector, kiểm tra forwarding/backup/failed-message queue không lưu bản gốc không redacted.

### Hash hay fingerprint không tự ẩn danh

Một fingerprint của **normalized query structure** khác với hash của raw SQL text có parameters. Hash raw text không bảo đảm an toàn, đặc biệt khi candidate values có thể đoán được. Nếu cần query identifiers, dùng app-owned ID hoặc DB normalization đã đánh giá riêng tính riêng tư.

## 27. Multi-tenant monitoring: scope, principal và DB identity

Trong hệ multi-tenant, connection pool thường dùng một DB login chung như `app_runtime`. DB logs vì thế **không tự biết user hoặc tenant HTTP nào** đã gây lỗi SQL.

### Ba lớp identity cần tách

```text
HTTP principal:       user-42 @ tenant-blue
Application operation: orders.search
DB login/current role: app_runtime
Transaction context:  tenant-blue (nếu được thiết lập tin cậy)
```

Không lấy `tenant_id` từ raw request body rồi ghi vào event như “authorized tenant”. Request may claim tenant B, nhưng principal chỉ thuộc tenant A. Logs phải phân biệt **claimed tenant** (nếu được thu thập có kiểm soát) với **authorized tenant from policy**.

### Correlation phải hạn chế nguồn giả mạo

- `requestId`/`traceId` là metadata correlation, không phải chứng thực caller.
- `tenantId` trong DB custom session variables có thể do application đặt; nó không tự là identity chống giả nếu service còn SQL injection cho phép đổi biến phiên.
- RLS chỉ có tác dụng khi app DB role không có quyền bypass và tenant context được đặt đúng.
- Cùng một SQL syntax anomaly trong một tenant có thể là rollout/schema drift của tenant ấy.
- Một request đọc dữ liệu tenant khác có thể hoàn toàn **không gây syntax error**.

### Giám sát quyền truy cập dữ liệu ngoài error codes

Nếu ứng dụng hỗ trợ, quan sát **authorization decisions, resource scope checks, unusual rows affected và audit events**. Khi phát hiện cross-tenant read/write, mức ưu tiên có thể cao hơn một parser error đơn lẻ. Nhưng đừng đưa raw tenant/user IDs vào metric labels vô hạn; lưu correlation trong logs/traces có quyền truy cập phù hợp.

## 28. Stored procedures, functions và dynamic SQL là vùng mù có thể gặp

Một service có thể luôn gọi một statement cố định:

```sql
CALL generate_report($1, $2);
```

Nhưng bên trong procedure/function có thể **tự xây dynamic SQL** từ input hoặc database fields. Từ góc nhìn application, query template ID vẫn là `reports.generate.v1`, song nội dung SQL thật nằm bên trong DB routine.

### Những dấu hiệu cần review

1. Function/procedure nào dùng **dynamic SQL** hoặc EXECUTE xây từ concatenation?
2. User input hoặc stored data có được đưa thành **table/column/function identifiers** không?
3. Routine chạy theo **invoker rights** hay **definer rights**?
4. `SECURITY DEFINER` functions có search path và `EXECUTE` privileges an toàn không?
5. Một DB error có được propagated nguyên structured code lên application không?
6. DB audit/logging có quan sát nested SQL phù hợp không, trong giới hạn privacy?
7. Query shape đổi theo tham số nhưng là **cho phép theo nghiệp vụ** hay mở rộng không kiểm soát?

### Ví dụ PostgreSQL dùng format cho identifier

```sql
-- Pseudocode trong PL/pgSQL:
-- sql_text := format('SELECT count(*) FROM %I', approved_table_name);
-- EXECUTE sql_text INTO result;
```

`%I` giúp quote **SQL identifier** theo grammar PostgreSQL, nhưng **không cấp quyền cho arbitrary table names**. `approved_table_name` vẫn cần lấy từ **allowlist thuộc code/config đáng tin**, và runtime role phải có permissions tối thiểu.

### Monitoring không nhìn hết nested execution

Một công cụ chỉ theo dõi outer `CALL` có thể không nhìn thấy những SQL shapes tạo bên trong. Tùy DB/extension/config, nested statements có thể được capture hoặc không. Hãy **kiểm chứng coverage của instrumentation** bằng fixtures, không suy từ tên công cụ.

## 29. Phân biệt SQL syntax anomaly với các ngôn ngữ injection khác

Module Injection Prevention bao gồm nhiều interpreter. Một dashboard chung có thể dùng các nhóm **injection-related anomaly**, nhưng không thể gom mọi lỗi parser thành SQLSTATE.

| Interpreter / sink | Tín hiệu | Phòng vệ gốc |
| --- | --- | --- |
| SQL | Syntax errors, query shape drift, privilege denials | Parameterization, fixed query structure, least privilege |
| NoSQL/document query | Invalid operator/filter, unexpected query shapes | Typed query builder, operator allowlist |
| LDAP filter / DN | Parser errors, unexpected filters | LDAP-specific escaping/structured APIs |
| XPath/XQuery | Syntax/selection anomalies | Parameterized/structured query API, fixed expressions |
| OS command | Process exit/argument errors, unusual tool options | Fixed executable + argv, option policy, sandbox |
| Template | Template compiler errors, unexpected template selection | Trusted template source, render data only |
| HTML/DOM | Unintended DOM nodes/attribute behavior | Contextual encoding, safe DOM APIs, sanitization |
| LLM/tool prompt | Untrusted text attempting tool instruction | Role separation, tool authorization, action policies |

**Bài này tập trung SQL syntax anomalies.** Một hệ thống có thể bổ sung telemetry riêng cho những sinks trên, nhưng **không chuyển HTML escape thành phòng vệ SQL**, không coi LDAP parser error là PostgreSQL `42601` và không gán cùng alert threshold cho tất cả.

### SQL errors cũng có thể do dữ liệu không hợp lệ thông thường

Một giá trị UUID sai format có thể gây `22P02` dù đã bind thành parameter. Đây là **data validation signal**, không phải SQL grammar injection. Ranh giới cần bảo vệ là **giá trị không được nhập vai thành cú pháp**, chứ không phải tất cả đầu vào phải làm SQL execute thành công.

## 30. Ma trận kiểm thử SQL syntax anomaly monitoring

Một bộ test tốt không chỉ xác nhận “DB có thể trả lỗi” mà phải xác nhận **error được phân loại đúng, có correlation, không lộ tham số, và không kích hoạt cảnh báo sai**.

| Nhóm | Fixture/thao tác | Điều kỳ vọng |
| --- | --- | --- |
| Query chuẩn | Bound values hợp lệ | Attempts tăng, success tăng, không có syntax error |
| Quote trong value | String data chứa dấu nháy | Query vẫn là một template, không biến thành SQL source |
| SQL-looking text | String chứa từ khóa SQL như nội dung | Không tạo syntax error nếu type/contract hợp lệ |
| Fixed syntax error | Static invalid SQL trong lab | SQLSTATE `42601`, group `sql_syntax` |
| Unknown table | Static query trỏ bảng không có | `42P01` → `resolution` |
| Unknown column | Static query trỏ cột không có | `42703` → `resolution` |
| Invalid UUID | Parameter sai kiểu UUID | `22P02` → `data_validation` |
| Permission denied | Runtime role thử operation không cấp quyền trong lab | `42501` → `privilege` |
| Unique constraint | Insert trùng khóa ở fixture | `23505` → `constraint`, không `sql_syntax` |
| Query cancel | Timeout/cancel có kiểm soát | `57014` → `canceled` |
| Wrong driver shape | Error object thiếu `code` | Group `other`, không throw từ monitor |
| Nested SQL error | Stored procedure tạo SQL sai trong lab | Quan sát coverage, DB/vendor code được giữ nếu available |
| Successful unplanned shape | Thêm query template ngoài registry | Shape drift event, không tự gắn “exploit thành công” |
| Legitimate new feature | Deploy một registered query ID mới | Baseline thay đổi có owner, không false alarm kéo dài |
| Batch migration | DDL theo change window | Đúng account/operation; không ép chung API baseline |
| High traffic | Requests tăng nhưng error ratio ổn định | Không alert chỉ vì absolute errors |
| Low traffic | Một lỗi trên một query | Không alert high severity chỉ vì ratio 100% |
| Sudden ratio spike | Lỗi tăng vượt min volume và baseline | Tạo tín hiệu investigation |
| Privilege anomaly | Runtime pool gặp `42501` ở action bất thường | Ưu tiên triage dù counts nhỏ |
| Correlated auth denies | Invalid requests + SQL errors cùng route | Tín hiệu mạnh hơn nhưng không tự chứng minh SQLi |
| Missing request trace | DB error không có HTTP ID | Event vẫn ghi error code + service, đánh dấu correlation gap |
| Forged trace ID | Client tự đặt ID lạ | Không biến thành principal hoặc metric label |
| Raw query disabled | Log config không ghi parameters | Không rò PII hoặc secrets |
| Raw SQL in exception | Driver message có query/values | Structured logger không ghi `message` |
| Metric label injection | Query ID lấy từ request body | Fallback bounded `unknown`, không tạo nhiều series |
| Duplicate errors | Một lỗi bị catch ở 2 lớp | Tránh đếm hai attempts nếu metric định nghĩa một execution |
| Sampled traces | Trace bị sample-out | Counter errors vẫn đủ coverage |
| Collector outage | Logs thiếu nhưng app chạy | Có health alert về telemetry loss, không hiểu missing là zero |
| Retry storm | Một invalid query bị retry vô hạn | Alert phân biệt retries, không làm tăng tải do monitoring |
| Tenant-specific drift | Chỉ schema của tenant A chưa migrate | Điều tra đúng scope, không tự nói SQLi |
| Cross-tenant read | Query thành công nhưng sai quyền | Authorization/data audit báo; syntax monitor có thể không phát hiện |
| pg_stat_statements gap | Parser error không có stats entry | Driver error/correlation vẫn được ghi |
| Vendor mismatch | MySQL `1064`/MSSQL `102` | Phân loại bằng vendor map tương ứng |
| Invalid error code | Unknown vendor code | Group `other`, không đoán SQLi |
| DB failover | Pool reconnect, error codes thay đổi | Phân biệt hạ tầng và cú pháp |
| Data contract drift | API nhận field mới/unknown | Validation signal độc lập với DB error |
| Data retention | Event log quá thời hạn | Purge theo policy, không giữ raw evidence vô hạn |
| Log viewer injection | Error text có markup | Render làm plain text, không chạy script |
| Alert suppression | Có maintenance window | Có reason, owner, expiry và audit |
| Regression after fix | Thay string concatenation bằng bind | No shape drift, error signal và side effects đúng |

### Phân loại kết quả kiểm thử

**Detector correctness:** map lỗi đúng, counter/ratio chính xác, không đếm thiếu hoặc đúp.

**Security relevance:** tìm được **source-to-sink path** và quyền liên quan, không suy tấn công từ một ký tự.

**Operational usefulness:** cảnh báo có owner, đủ context triage và giảm false positives.

**Data protection:** monitoring không ghi dữ liệu nhạy cảm hoặc đưa payload vào dashboard như HTML.

Một test phát hiện `42601` **chỉ chứng minh đường instrument đó hoạt động**, không chứng minh mọi SQL injection sẽ có `42601` hoặc mọi database path đều được quan sát.

## 31. Node.js unit tests: phân nhóm SQLSTATE và log không chứa parameters

Ví dụ sau dùng `node:test` và `node:assert/strict`. `classifyPgCode` và `executeObservedQuery` là những hàm ở phần 14; trong codebase thật, import **cùng implementation production** thay vì copy một bản khác cho test.

```js
import assert from "node:assert/strict";
import test from "node:test";

test("PostgreSQL SQLSTATE được phân nhóm có chủ đích", () => {
  assert.equal(classifyPgCode("42601"), "sql_syntax");
  assert.equal(classifyPgCode("42P01"), "resolution");
  assert.equal(classifyPgCode("42703"), "resolution");
  assert.equal(classifyPgCode("42501"), "privilege");
  assert.equal(classifyPgCode("22P02"), "data_validation");
  assert.equal(classifyPgCode("23505"), "constraint");
  assert.equal(classifyPgCode("99999"), "other");
  assert.equal(classifyPgCode(undefined), "other");
});

test("Database lỗi cú pháp không làm log raw SQL hoặc params", async () => {
  const logged = [];
  const counters = [];
  const privateValue = "private-customer-note";

  const client = {
    query: async () => {
      const error = new Error("contains " + privateValue);
      error.code = "42601";
      throw error;
    },
  };

  const metrics = {
    inc: (name, labels) => counters.push({ name, labels }),
  };
  const logger = {
    warn: (entry) => logged.push(entry),
  };

  await assert.rejects(
    () => executeObservedQuery({
      client,
      sql: "SELECT * FROM orders WHERE note = $1",
      params: [privateValue],
      queryId: "orders.by_note.v1",
      operation: "orders.read",
      metrics,
      logger,
      traceId: "tr-test-1",
    }),
    /contains/
  );

  assert.equal(logged.length, 1);
  assert.equal(logged[0].errorCode, "42601");
  assert.equal(logged[0].errorGroup, "sql_syntax");
  assert.ok(!JSON.stringify(logged).includes(privateValue));
  assert.ok(!JSON.stringify(logged).includes("SELECT *"));
  assert.ok(counters.some(
    (item) => item.name === "db_query_attempts_total"
  ));
  assert.ok(counters.some(
    (item) => item.name === "db_query_errors_total" &&
              item.labels.error_group === "sql_syntax"
  ));
});

test("Query thành công không phát event lỗi", async () => {
  const events = [];
  const metrics = { inc: () => {} };
  const logger = { warn: (e) => events.push(e) };
  const client = { query: async () => ({ rows: [{ id: 1 }] }) };

  const result = await executeObservedQuery({
    client,
    sql: "SELECT id FROM orders WHERE id = $1",
    params: ["order-1"],
    queryId: "orders.by_id.v1",
    operation: "orders.read",
    metrics,
    logger,
    traceId: "tr-test-2",
  });

  assert.deepEqual(result.rows, [{ id: 1 }]);
  assert.equal(events.length, 0);
});
```

### Chú ý điểm yếu của test thuần mock

Mock `client.query` chỉ chứng minh **cách wrapper xử lý error object**, chưa chứng minh DB thực sự trả `42601`, prepared binding đúng hay PostgreSQL server logging có đủ thông tin. Cần integration tests bằng **driver/database thật trong môi trường cô lập**.

### Đừng log lỗi thô ở lớp khác

Test wrapper pass không chứng minh một global exception handler, ORM debug logger hoặc APM agent không ghi `err.message`/params ở nơi khác. Dùng **privacy regression test của toàn telemetry pipeline**, kể cả exporters/collectors và log viewers.

## 32. PostgreSQL integration test an toàn cho parser error và bound value

Trong **test database riêng**, có thể thực hiện một static malformed SQL để xác minh driver nhận `42601`. Không cần payload khai thác hay đọc dữ liệu production.

```js
import assert from "node:assert/strict";
import { after, test } from "node:test";
import { Pool } from "pg";

if (!process.env.TEST_DATABASE_URL) {
  throw new Error("TEST_DATABASE_URL_REQUIRED");
}

const pool = new Pool({
  connectionString: process.env.TEST_DATABASE_URL,
  max: 2,
});

after(async () => {
  await pool.end();
});

test("Static malformed SQL trả SQLSTATE 42601", async () => {
  await assert.rejects(
    () => pool.query("SELECT ("),
    (error) => error?.code === "42601"
  );
});

test("Một text có dấu SQL vẫn là bound parameter", async () => {
  const userText = "A&B ' SELECT -- là văn bản";
  const result = await pool.query(
    "SELECT $1::text AS echoed_value",
    [userText]
  );
  assert.equal(result.rows[0].echoed_value, userText);
});
```

**Điều được kiểm chứng:** parser lỗi có structured code trong **driver thật**, và bound string được DB trả về nguyên logic, không trở thành cú pháp. Nó **không mô phỏng** dữ liệu độc hại thực thi SQL hoặc chứng minh tất cả ORM/repository methods đều parameterize đúng.

### Các lưu ý thực hành

- Sử dụng **ephemeral/staging DB** với tài khoản riêng, không production credentials.
- Đảm bảo biến môi trường `TEST_DATABASE_URL` trỏ đúng môi trường test; test runner phải có guard không kết nối production.
- Static malformed SQL không cần ghi dữ liệu hoặc gọi routines đặc quyền.
- Cần unit/integration test riêng cho **route → repository wrapper → metrics exporter/log collector**.
- Một collector có thể mất metadata hoặc redaction fail; kiểm tra cả payload metrics/logs được emit cuối cùng.
- Nếu instrumentation theo từng query attempt, query trong test được đếm đúng một lần, không bị ghi đôi khi framework retry.

## 33. Kiểm thử detection rule như một hàm có đầu vào hữu hạn

Trước khi triển khai alert vào Prometheus, SIEM hoặc observability platform, có thể kiểm thử **logic quyết định** bằng dữ liệu giả. Ví dụ một rule minh họa:

```js
function needsSqlSyntaxReview({
  attempts,
  syntaxErrors,
  expectedBaselineRate,
  privilegeDenials,
  queryShapeDrift,
}) {
  if (!Number.isSafeInteger(attempts) || attempts < 0 ||
      !Number.isSafeInteger(syntaxErrors) || syntaxErrors < 0 ||
      syntaxErrors > attempts ||
      !Number.isFinite(expectedBaselineRate) ||
      expectedBaselineRate < 0 || expectedBaselineRate > 1) {
    throw new Error("INVALID_METRICS");
  }

  // Các ngưỡng sau chỉ để minh họa logic test.
  const syntaxSpike =
    attempts >= 100 &&
    syntaxErrors >= 10 &&
    syntaxErrors / attempts >= 0.05 &&
    syntaxErrors / attempts > expectedBaselineRate * 3;

  // Tín hiệu đặc quyền/shape drift vẫn cần triage độc lập.
  return syntaxSpike ||
    (privilegeDenials > 0 && queryShapeDrift === true);
}
```

Một vài test scenarios:

```js
import assert from "node:assert/strict";
import test from "node:test";

test("Một lỗi trên ít traffic chưa đủ trigger ratio alert", () => {
  assert.equal(needsSqlSyntaxReview({
    attempts: 1,
    syntaxErrors: 1,
    expectedBaselineRate: 0.01,
    privilegeDenials: 0,
    queryShapeDrift: false,
  }), false);
});

test("Error spike đủ volume và vượt baseline", () => {
  assert.equal(needsSqlSyntaxReview({
    attempts: 200,
    syntaxErrors: 20,
    expectedBaselineRate: 0.01,
    privilegeDenials: 0,
    queryShapeDrift: false,
  }), true);
});

test("Privilege anomaly kết hợp shape drift cần review", () => {
  assert.equal(needsSqlSyntaxReview({
    attempts: 20,
    syntaxErrors: 0,
    expectedBaselineRate: 0.01,
    privilegeDenials: 1,
    queryShapeDrift: true,
  }), true);
});

test("Không chấp nhận metrics vô nghĩa", () => {
  assert.throws(() => needsSqlSyntaxReview({
    attempts: 5,
    syntaxErrors: 10,
    expectedBaselineRate: 0.01,
    privilegeDenials: 0,
    queryShapeDrift: false,
  }));
});
```

### Giới hạn của rule minh họa

Hàm này không tính maintenance windows, seasonal baselines, missing metrics, sampling bias hoặc multiple-testing effects. Các flags `privilegeDenials`/`queryShapeDrift` phải đến từ **bằng chứng đã chuẩn hóa**, không raw user claims. Hệ thống production cần tuning, alert ownership, routing, acknowledgement và replay tests của detection pipeline.

### Không biến detector thành blocklist SQL keywords

Một rule dựa trên số lỗi và context hữu ích hơn việc tìm dấu chấm phẩy hay từ `UNION` trong raw HTTP body và tự kết luận. Người dùng có thể gửi câu SQL như một đoạn text học thuật; database parameterization phải bảo đảm văn bản đó vẫn là **data**.

## 34. Tình huống thực tế: diễn giải signal mà không suy đoán

### A — Tăng `42601` ngay sau deployment

Order API vừa deploy phiên bản mới, vài phút sau tất cả requests tới `orders.list.v4` đều thất bại với `42601`. Không có thay đổi đáng kể ở WAF/authentication.

**Phân tích:** Trước hết nghi **query construction bug hoặc SQL dialect mismatch**. Đối chiếu commit, migration và DB version. Nếu một raw input path vẫn còn, review nó theo source-to-sink, nhưng không tự kết luận có attacker chỉ vì lỗi cú pháp tăng. Rollback/hotfix theo quy trình vận hành.

### B — Nhiều syntax errors ở một endpoint public, không có deploy

Một API search nhận chuỗi tự do. Error ratio `42601` tăng đột ngột và cùng thời điểm xuất hiện nhiều input validation failures; codebase có một helper raw SQL lâu năm.

**Phân tích:** Đây là tín hiệu ưu tiên điều tra **SQL injection possibility**. Tìm query builder và cách bind values, so với queries được dự kiến. Xác minh DB role/side effects rồi sửa code; **không cần thử payload phá hoại lên production**.

### C — Không có parser errors nhưng số rows trả tăng

Một API chỉ nên trả 20 rows mỗi trang, DB log không có `42601` nhưng monitoring cho thấy số rows delivered và response size tăng bất thường.

**Phân tích:** Có thể là pagination bug, query logic abuse hoặc SQLi tạo SQL hợp lệ. Kiểm tra **query shape, authorization, tenant scope và limit enforcement**. Không kết luận “không có injection” chỉ vì parser không báo lỗi.

### D — `22P02` tăng ở endpoint tìm UUID

Khách hàng nhập những IDs không đúng định dạng UUID; query đã parameterized, DB trả `22P02`.

**Phân tích:** Đây thường là **data validation/schema issue**, không phải SQL syntax injection. Validate identifier trước DB cho UX và giảm noise, vẫn dùng bound parameters. Alert riêng theo nhóm `data_validation`.

### E — `42P01` chỉ xuất hiện ở một tenant

Ứng dụng multi-tenant theo schema mỗi tenant. Một tenant schema chưa được migrate; tất cả requests liên quan đều báo undefined table.

**Phân tích:** Scope là **schema drift**. Kiểm tra migration state và routing quyền/schema names. Đồng thời review dynamic schema resolution có dùng allowlist identifier không; không nâng database runtime role lên owner để “chạy được”.

### F — Role runtime gặp `42501` khi thao tác DDL

Một web API vốn chỉ làm `SELECT`/`UPDATE` nhận insufficient privilege trên câu DDL không thuộc chức năng.

**Phân tích:** Có thể là code path sai, migration chạy bằng pool runtime, lạm dụng raw query hoặc SQLi. Ưu tiên điều tra DB statement category và role grants. Least privilege có thể đã ngăn side effect; **không cấp quyền DDL** để dập lỗi.

### G — Chỉ có query fingerprint mới sau nâng ORM

Một ORM upgrade thay đổi SQL generation/aliasing làm xuất hiện nhiều database query IDs mới; app query template IDs vẫn không đổi.

**Phân tích:** Khả năng **ORM-induced shape drift**. So sánh version, performance và actual semantics, cập nhật expected baselines sau review. Không tự xóa anomaly detector hoặc gọi mọi fingerprint mới là attack.

### H — Monitoring tool ghi raw SQL và passwords

Một team bật statement logging rộng để “bắt SQL injection”. DB log nhận raw literals chứa thông tin riêng tư và được forward sang observability vendor.

**Phân tích:** Monitoring đang tạo **data exposure risk**. Đánh giá containment/retention/redaction, tắt capture không cần thiết, thay bằng template IDs/error codes và truy cập hạn chế. Việc phát hiện tốt không biện minh thu gom bí mật quá mức.

### I — Log viewer dùng innerHTML

SQL error message từ DB được lưu trong log store, dashboard admin lấy message rồi gán `innerHTML`.

**Phân tích:** Đây có thể là **stored XSS ở hệ thống monitoring** nếu message chứa data không tin cậy. Render bằng text binding, cấu hình output encoding, không coi error text là trusted HTML.

### J — Dashboard metrics bùng nổ series

Developer đặt raw SQL query text hoặc `req.path` vào metric labels. Khi traffic tăng, monitoring database bị đầy series.

**Phân tích:** Metrics cần bounded dimensions từ code/route templates. Query template IDs, service và error groups nên có registry/cardinality budget. Chuyển raw details sang logs có retention/redaction khi thật sự cần.

### K — Một lỗi bị đếm ba lần

Driver wrapper, repository và controller đều increment `db_query_errors_total` cho cùng một execution; detector báo error ratio vượt 100%.

**Phân tích:** Định nghĩa ownership metric “mỗi DB query attempt đếm một lần”; layers cao hơn có thể ghi error event riêng với tên khác hoặc link trace, không double count. Test numerator/denominator bằng fixtures.

### L — Người dùng gửi đoạn SQL để tìm trong bài học

Một học viên tìm tài liệu có text `SELECT ... FROM ...`. WAF coi đó là tấn công nhưng database query dùng bound parameters và trả đúng kết quả.

**Phân tích:** Text học thuật có thể chứa SQL syntax hợp lệ làm **dữ liệu**. Không chặn chỉ vì từ khóa; dựa vào source-to-sink semantics, parameterization và DB shape. Tune WAF signal để giảm false positives.

### M — Pg_stat_statements không ghi nhận lỗi parser

Application logs có `42601`, nhưng `pg_stat_statements` không hiển thị statement đó.

**Phân tích:** Không mâu thuẫn. Query có thể bị từ chối trước khi được thống kê. Dùng app driver error metadata và DB logs có kiểm soát; không kết luận logs sai khi extension thiếu entry.

### N — Shared DB login làm mất actor identity

DB log chỉ thấy `app_runtime` cho tất cả requests. Analyst gán mọi errors của login ấy cho một tài khoản người dùng bất kỳ.

**Phân tích:** DB login không tự là HTTP principal. Kết hợp trusted app traces, principal/tenant context và request IDs; đánh dấu mức bất định khi correlation thiếu. Không dùng client-controlled `X-User-Id` làm chứng cứ.

### O — Query sau queue job không còn HTTP trace

Một worker thực thi event hàng giờ sau khi producer nhận HTTP request. SQL syntax error ở worker không có request span ban đầu.

**Phân tích:** Message cần correlation ID, producer identity và event/version metadata. Dùng trace links theo hạ tầng hỗ trợ, nhưng không giả định HTTP auth còn hiệu lực; consumer phải xác thực và kiểm tra quyền của operation.

### P — Lỗi tăng khi DB failover

Sau failover, service gặp connection errors, timeouts và một số resolution errors, cùng với retry storm.

**Phân tích:** Phân loại hạ tầng vs syntax riêng, theo dõi DB health, pool reconnect và schema routing. Không sửa bằng cách bỏ transaction/auth checks hoặc cấp quyền rộng hơn.

### Q — SQL syntax log không chứa raw payload, analyst yêu cầu bật toàn bộ

Một syntax alert liên quan khách hàng. Analyst muốn bật toàn bộ bound parameter logging cho mọi production request.

**Phân tích:** Trước tiên dùng query template ID, SQLSTATE, trace, rollout metadata và code review. Nếu cần evidence chi tiết hơn, phải **thu thập tối thiểu có phê duyệt**, giới hạn thời gian/quyền, không gửi secrets vào logs công khai.

### R — Stored procedure dùng dynamic SQL

API chỉ gọi một fixed `CALL` nhưng DB routine tự nối filter hoặc table name từ dữ liệu đến từ upstream.

**Phân tích:** Query ID ở application có thể không phản ánh inner SQL. Review dynamic SQL trong routine, definer rights, search path và nested query coverage; giữ allowlist identifiers và bind values trong DB code.

### S — Error rate giảm sau khi tắt monitoring

Khi tắt DB query logs, dashboard không còn báo syntax errors. Team kết luận đã vá injection.

**Phân tích:** **Thiếu dữ liệu quan sát không chứng minh nguy cơ biến mất.** Kiểm tra alert pipeline health, test query/error counters và xác minh remediation code trực tiếp. Sửa lỗi không được đo bằng việc che detector.

### T — Sự cố chỉ xảy ra trong export của tenant khác

Một báo cáo trả dữ liệu tenant B cho user tenant A mà không có SQL parser error hoặc query-shape drift.

**Phân tích:** Đây là **authorization/cross-tenant security issue** có thể độc lập SQL injection. Điều tra data scope và DB grants, bảo vệ bằng object authorization/RLS khi phù hợp. SQL syntax monitoring chỉ là **một lớp** và không thay access-control observability.

## 35. Checklist triển khai và code review

### Coverage và taxonomy

1. Có liệt kê tất cả SQL sinks: HTTP services, GraphQL resolvers, queue workers, batch jobs, stored procedures và admin tools không?
2. Có tách `syntax`, `resolution`, `data_validation`, `privilege`, `constraint`, `canceled` và `transient` không?
3. Error classifier có dùng structured SQLSTATE/vendor number, không regex raw error message không?
4. Có phân biệt cú pháp sai với câu SQL hợp lệ nhưng **sai authorization/business meaning** không?
5. Có kiểm tra driver/DB version và exception wrapping trong ứng dụng thực không?
6. Có coverage cho **parse errors** ngoài các statistics của queries đã execute không?
7. Stored procedures/functions có dynamic SQL được review và có telemetry đủ để điều tra không?

### Query structure và quyền

8. SQL values có bound parameters, không raw string concatenation không?
9. Dynamic identifiers/order fields có allowlist mapping/identifier-safe APIs không?
10. Query template IDs có được code định nghĩa và review, không lấy từ raw request không?
11. Runtime database role có least privilege, không dùng owner/superuser/migration pool không?
12. DB routines/`SECURITY DEFINER`/views/search path có quyền gián tiếp được review không?
13. Object-level authorization và tenant context có được kiểm tra, không dựa riêng vào query success không?
14. Có giám sát permission denials/rows affected/cross-tenant anomalies ngoài syntax errors không?

### Telemetry schema và privacy

15. Có metrics attempt/success/error với unit và cardinality rõ không?
16. Numerator/denominator có dùng cùng DB/service/operation/time window không?
17. Có tránh double count khi lỗi bị wrap qua nhiều layers không?
18. Có registry/limit cho `operation`, route group và `queryTemplateId` không?
19. Có cấm raw SQL, params, tokens, full request bodies và arbitrary tenant IDs làm metric labels không?
20. Logs có giữ structured error code, template ID, deployment và trace correlation không?
21. Có tránh log `error.message`/`exc.params`/raw SQL ở production mặc định không?
22. DB server logging có được review theo privacy, performance và retention policy không?
23. APM/ORM auto-instrumentation có được cấu hình để không thu SQL parameters/secrets không?
24. Log viewers có HTML text encoding, không `innerHTML` cho untrusted error text không?
25. Logs/traces có RBAC, TTL, redaction, audit truy cập và quy trình export evidence không?

### Detection và phản ứng

26. Có baseline theo operation/workload, deployment version và thời gian không?
27. Alert có minimum count, error rate, baseline và impact dimension phù hợp không?
28. Có xác định mức ưu tiên cho privilege anomaly/forbidden operation ngay cả khi error count ít không?
29. Có correlate validation errors, query-shape drift, auth failures và DB role context không?
30. Có cảnh báo telemetry loss, collector outage và missing denominator không?
31. Có rate-limit/dedupe logs để tránh monitoring-induced DoS không?
32. Có suppression có owner/reason/expiry thay vì disable alert vô thời hạn không?
33. Alert có routing/owner/runbook và quy trình phân biệt bug vs suspected injection không?
34. Có tránh automatic IP/account ban chỉ dựa vào SQL syntax errors không?
35. Khi nghi SQLi, có review source-to-sink, quyền DB, dữ liệu bị ảnh hưởng và fix nguyên nhân không?
36. Có incident response và evidence handling riêng nếu phát hiện cross-tenant access/data leak không?

### Testing và bảo trì

37. Unit tests có test classifier cho `42601`, `42P01`, `42501`, `22P02` và unknown codes không?
38. Có test wrapper không ghi SQL/parameters/raw error message trong telemetry không?
39. Có dùng static malformed query trong isolated DB để xác nhận driver SQLSTATE không?
40. Có test bound values chứa dấu nháy/ký tự SQL vẫn là data, không đổi statement shape không?
41. Có test ratio/counts, low traffic, baseline shift và privilege/drift correlation không?
42. Có test metric cardinality guard, trace sampling và double-count prevention không?
43. Có test DB error log/pg_stat_statements gaps và crawler/parser phiên bản thật không?
44. Có test release mới/ORM upgrade và schema migration như nguồn false positives không?
45. Có kiểm tra producer/consumer đường queue và async trace correlation không?
46. Có kiểm tra user/tenant authorization trong test state cuối thay vì dựa vào syntax errors không?
47. Có kiểm tra **privacy của exporter/collector/log viewer** end-to-end không?
48. Khi DB/driver/ORM/APM nâng version, có chạy lại regression tests và review mappings không?
49. Có phân biệt rõ quan sát, nghi vấn, xác nhận và tác động trong incident report không?
50. Có ghi lại kết quả remediation và cập nhật detection rules không bỏ coverage không?

## 36. Tổng kết

**SQL syntax anomaly monitoring** là một công cụ phát hiện **câu SQL không khớp kỳ vọng** thông qua structured DB errors, query template IDs, normalized shapes, privilege/context anomalies và các tín hiệu ứng dụng liên quan. Nó đặc biệt hữu ích để phát hiện **sự thay đổi đột ngột, đường raw SQL bị bỏ sót hoặc lỗi sau deployment**, nhưng không phải detector hoàn chỉnh cho SQL injection.

Các nguyên tắc:

1. **Đọc đúng mã lỗi:** `42601` là PostgreSQL syntax error; các lỗi object resolution, privilege, data representation và DB connectivity cần phân loại riêng. Vendors có error codes khác nhau.
2. **Giữ SQL source/data tách biệt:** parameterize values, allowlist SQL identifiers, validate quyền và giảm DB privileges. Monitoring không thay biện pháp phòng vệ tại sink.
3. **Quan sát query shape có ngữ cảnh:** app-owned template ID, trace correlation, deploy/schema change timeline và DB query statistics là các nguồn bổ trợ, không phải bằng chứng tuyệt đối.
4. **Bảo vệ dữ liệu trong telemetry:** không log raw SQL/parameters và error messages chứa PII theo mặc định; sử dụng structured events và metric labels bounded.
5. **Alert theo rate, volume, baseline và đa tín hiệu:** tránh suy tấn công từ một lỗi parser, nhưng không bỏ qua privilege anomalies hay dữ liệu ngoài quyền chỉ vì syntax error rate thấp.
6. **Giải quyết vùng mù:** parse errors có thể không nằm trong query statistics, stored procedures có SQL nội bộ, shared DB login không tự biểu diễn user identity, sampling có thể bỏ traces.
7. **Triage và xác minh tác động:** dựa trên source-to-sink review, quyền DB, state thực và regression tests trong môi trường cô lập.

**Ghi nhớ:** *Câu SQL sai cú pháp là một tín hiệu, không phải bản án; câu SQL đúng cú pháp cũng không phải bằng chứng an toàn.* Phòng vệ injection bền vững kết hợp **query construction an toàn, authorization, least privilege, monitoring có ngữ cảnh và quy trình phản ứng dựa trên bằng chứng**.
