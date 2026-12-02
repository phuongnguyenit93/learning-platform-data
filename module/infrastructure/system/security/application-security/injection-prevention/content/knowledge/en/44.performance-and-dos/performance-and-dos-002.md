# Query timeout (bổ sung 2)

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích **query timeout** là cơ chế áp giới hạn thời gian cho thao tác truy vấn và lý do nó hỗ trợ giảm rủi ro **Performance/Denial of Service (DoS)** khi dữ liệu không tin cậy ảnh hưởng đến cấu trúc hoặc chi phí thực thi.
- Phân biệt **deadline end-to-end**, thời gian chờ lấy connection, thời gian gửi/nhận trên network, thời gian chờ lock, thời gian thực thi statement, thời gian sống của transaction và thời gian phản hồi toàn API.
- Nhận diện tình huống **client timeout nhưng backend query vẫn chạy**, gây tiêu hao CPU/IO, giữ locks, giữ pool connection hoặc tiếp tục side effects sau khi caller đã từ bỏ request.
- Thiết kế ngân sách thời gian theo từng lớp và chiến lược **cancellation propagation** từ HTTP/gRPC → service → ORM/driver → DB/query engine → background worker, có xử lý race và outcome không chắc chắn.
- Dùng đúng khả năng timeout theo **PostgreSQL**, **MySQL**, **MongoDB** và các query services/ORM khác; hiểu phạm vi cấu hình, đơn vị, khác biệt về cancellation và những giới hạn không được bảo đảm.
- Phân biệt bảo vệ **SQL/NoSQL injection** bằng binding và query-structure allowlist với cơ chế **timeout**: query timeout giới hạn tác động, **không làm một câu query ghép chuỗi thành an toàn**.
- Tạo contract timeout cho search, report/export, GraphQL, API tool và LLM agent; phối hợp query limits, rate limits, pool limits, transaction boundaries, pagination và resource quotas.
- Viết unit/integration tests dùng dữ liệu giả trên môi trường cô lập để kiểm lỗi thời hạn, huỷ truy vấn, rollback, không retry gây bão và không lộ SQL/stack/secrets trong lỗi trả về.
- Xây observability/runbook cho query timeout anomalies: metrics, tracing, phân loại error, ảnh hưởng người dùng, phát hiện long-running queries và quy trình ứng phó sự cố an toàn.

Bài thuộc chương **Performance và DoS** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module tập trung vào nguy cơ injection khi dữ liệu không tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi, bao gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS, prompt injection và phòng vệ bằng tham số hóa, output encoding, kiểm thử theo ngữ cảnh. Tên đề bài được giữ nguyên **“Query timeout (bổ sung 2)”**; phần bổ sung này đi sâu vào thiết kế, thực thi và kiểm chứng timeout như một lớp giới hạn rủi ro tài nguyên. `SPECIAL_NOTE` được cung cấp rỗng.

## 1. Vấn đề: một truy vấn vẫn có thể nguy hiểm dù không trả dữ liệu sai

Một API tìm kiếm có thể nhận `filter`, `sort`, `pageSize` và xây truy vấn. Nếu ứng dụng cho phép user điều khiển raw SQL/NoSQL query grammar, rủi ro không chỉ là đọc dữ liệu ngoài quyền. Một biểu thức thiếu giới hạn có thể khiến backend:

- Quét nhiều rows hoặc collections.
- Tạo join/aggregation có chi phí lớn.
- Chờ lock trong một transaction.
- Giữ connection pool khi nhiều requests đồng thời.
- Dùng nhiều CPU, memory, disk/sort temporary files.
- Tạo backlog ở worker/reporting service.
- Thực hiện lâu hơn HTTP timeout rồi vẫn chạy trong database.

Ngay cả **truy vấn được parameterize đúng** vẫn có thể tốn nhiều tài nguyên với input hợp lệ hoặc plan không phù hợp. Do đó query timeout là **một lớp kiểm soát mức tiêu thụ**, hoạt động song song với query structure, authorization và bounded input.

**Lưu ý quan trọng:** timeout không thay parameter binding, allowlists, access control hay database privileges. Nó chỉ thiết lập giới hạn thời gian hoặc cơ chế huỷ trong phạm vi hệ thống hỗ trợ.

## 2. Mục tiêu an ninh: giới hạn công việc theo ngân sách có kiểm chứng

Một yêu cầu cần một ngân sách, không phải tập hợp timeout đặt ngẫu nhiên:

~~~mermaid
flowchart TD
  U["Untrusted request / scheduled job"] --> V["Schema + authz + query-shape policy"]
  V --> D["End-to-end deadline + resource budget"]
  D --> P["Connection acquisition"]
  P --> Q["Parameterized / bounded DB query"]
  Q --> R["Structured result + safe error"]
  D --> C["Cancellation and cleanup"]
  Q -. "Exceeded budget" .-> C
  C --> O["Rollback or reconcile outcome"]
  R --> A["Audit / metric by bounded labels"]
  O --> A
~~~

Một thiết kế được đánh giá tốt nếu:

1. Không đưa raw user data thành query source.
2. Áp giới hạn thời gian tại **server/query engine**, không chỉ ở client.
3. Hủy/cancel/release resources theo semantics thực tế.
4. Không tiếp tục thực thi sau khi request không còn cần kết quả, trừ khi operation là job có lifecycle riêng.
5. Không tự retry vô hạn hay nhân số queries khi deadline đã hết.
6. Không trả raw query, internal host, connection strings, parameters hoặc stack khi timeout.
7. Có test trên DB/driver thực chứng minh timeout được enforce.

## 3. Timeout, cancellation, deadline và quota khác nhau

| Khái niệm | Câu hỏi mà nó trả lời | Ví dụ |
| --- | --- | --- |
| **Timeout** | Một bước được phép chờ/chạy tối đa bao lâu? | Statement execution giới hạn 2 giây |
| **Deadline** | Toàn bộ request phải hoàn tất trước thời điểm nào? | Request cần kết thúc trước T |
| **Cancellation** | Khi ngừng quan tâm, làm thế nào yêu cầu backend dừng? | Gửi cancel tới driver/DB |
| **Resource quota** | Được dùng bao nhiêu kết nối, CPU, memory, rows, tokens? | Max concurrent reports là N |
| **Rate limit** | Có bao nhiêu yêu cầu theo actor/thời gian? | Max requests/tenant/window |
| **Circuit breaker** | Dependency đang lỗi có được gọi thêm không? | Tạm chặn khi quá tải |
| **Backpressure** | Khi đầy tải có nhận thêm việc không? | Bounded worker queue |
| **Query complexity limit** | Query AST có thể phức tạp tới mức nào? | GraphQL depth/cost cap |

Các lớp này **không tương đương**. HTTP 504 nói gateway đã hết thời gian chờ, nhưng **không chứng minh DB statement dừng**. Giới hạn `LIMIT 100` làm giảm số rows trả về nhưng không chắc giảm toàn bộ chi phí scan/join/aggregation phía server.

## 4. Mô hình các loại timeout theo đường request

~~~text
Client request
  ├─ Client-side deadline / abort
  ├─ Gateway request timeout
  ├─ App request deadline
  ├─ Pool acquisition timeout
  ├─ Driver socket/read timeout
  ├─ Database lock wait timeout
  ├─ Database statement/query execution timeout
  ├─ Transaction idle / overall lifetime limits
  └─ Response serialization / stream timeout
~~~

Phân biệt:

- **Pool acquisition:** chờ một connection rảnh. Hết hạn có thể xảy ra trước khi query được gửi.
- **Connection/network timeout:** không kết nối được hoặc không nhận response; kết quả truy vấn có thể **không xác định** nếu request đã tới DB.
- **Lock wait timeout:** query bị chờ lock của transaction khác.
- **Statement timeout:** server dừng statement theo cơ chế engine cung cấp.
- **Transaction timeout:** giới hạn vòng đời/idle transaction; có thể khác statement timeout.
- **Application timeout:** handler ngừng chờ kết quả; driver có thể vẫn đang thực thi.
- **Client timeout:** client ngừng chờ; không mặc định hủy downstream work.

Reviewer phải kiểm **thư viện và version cụ thể** để biết giá trị timeout áp lên phase nào. Không dùng một thuộc tính tên `timeout` mà không đọc semantics rồi tuyên bố đã bảo vệ toàn bộ pipeline.

## 5. Threat model của injection-induced query DoS

Các yếu tố trong một finding:

~~~text
Source:
  request filter, sort, search term, GraphQL AST,
  stored report configuration, queued job, tool proposal

Boundary:
  untrusted data → query grammar / query planner

Sink:
  SQL statement, NoSQL aggregation, search DSL,
  LDAP/XPath filter, reporting engine

Execution identity:
  DB role / search service account / directory bind user

Possible effect:
  long-running query, CPU/memory exhaustion, lock contention,
  connection starvation, high cost, information disclosure

Defenses:
  typed query construction, authz, bounded grammar,
  query timeout, pool/concurrency limits, cancellation,
  safe errors, resource isolation and observability
~~~

Rủi ro có thể xuất hiện mà **không cần injection thành công**: một truy vấn hợp lệ nhưng quá rộng cũng có thể tốn chi phí. Ngược lại, với SQL injection thật, query timeout **không đủ ngăn** một câu lệnh trái phép hoàn tất rất nhanh. Luôn sửa root cause data/syntax trước, dùng timeout để giới hạn tài nguyên và hỗ trợ resilience.

## 6. Đặt mục tiêu theo SLO và workload thay vì số cố định cho mọi query

Các workload có đặc điểm khác nhau:

| Loại thao tác | Đặc điểm | Chiến lược |
| --- | --- | --- |
| Lookup ID cho API tương tác | Truy vấn nhỏ, cần latency thấp | Budget ngắn, index và tenant predicate |
| Search phân trang | Filter/sort trong schema | Budget vừa, page size + complexity limits |
| Dashboard aggregation | Có thể quét nhiều rows | Bounded aggregation, cache/materialized views |
| Export báo cáo nền | Công việc dài, không chờ HTTP | Dedicated worker/DB role, query timeout riêng |
| Migration/batch maintenance | Tác vụ quản trị được duyệt | Runbook riêng, quyền cao và monitoring |
| Authentication/ACL lookup | Critical path, độ trễ thấp | Budget bảo thủ, fail-closed theo policy |
| Tool-driven/LLM query | Model đề xuất params | Fixed operation registry + per-tool budget |

Không có một mức **2 giây** hay **30 giây** luôn đúng. Chọn theo lịch sử latency, SLO, kích thước dữ liệu, transaction semantics và khả năng cancel của backend. Ví dụ trong bài dùng con số minh họa, **không phải cấu hình khuyến nghị chung cho production**.

## 7. Ngân sách end-to-end: deadline phải truyền xuống dưới

Giả sử **ngân sách minh họa** của endpoint là 4.000 ms. Một cách phân bổ có thể:

~~~text
End-to-end budget                 4000 ms
  Authn / authz / validation       300 ms (budget)
  Connection acquisition           400 ms (budget)
  Query execution                 2200 ms (budget)
  Transform / serialization        500 ms (budget)
  Network / reserve                600 ms (budget)
~~~

Tổng trên là **cách minh họa phân bổ ngân sách**, không yêu cầu các bước luôn tiêu hết; tại thời điểm gọi dependency, cần lấy **thời gian còn lại**, không reset một timeout 4.000 ms ở mỗi hop.

Nếu đi qua 3 services và mỗi service đặt timeout 4 giây độc lập, request có thể tiếp tục quá lâu vì latency tích lũy và retries. Ưu tiên dùng **absolute deadline** hoặc remaining-time propagation, cộng một mức dự phòng đủ cho cleanup/response.

Đối với jobs không bị ràng buộc bởi HTTP, quy định deadline trên **job lifecycle** và có cancellation/expiry, thay vì giữ request mở quá lâu.

## 8. Đơn vị và đồng hồ: milliseconds không phải seconds

Một lỗi cấu hình đơn giản nhưng nguy hiểm:

~~~text
HTTP timeout config:       milliseconds
DB parameter:              milliseconds hoặc engine-specific
Socket timeout:            seconds ở một số libraries
Queue visibility timeout:  seconds ở một số brokers
Feature config:            string "2s" hoặc integer 2000
~~~

Không giả định một tên thuộc tính giống nhau có cùng đơn vị. Review:

- API nhận `ms`, `s`, duration string hay absolute timestamp?
- `0` nghĩa là **disable timeout** hay timeout tức thì? Tuỳ library.
- `null/undefined` nghĩa gì? Có default không?
- Cấu hình âm/overflow có được reject không?
- Client và DB engine có giới hạn tối đa không?
- Deadline dùng **monotonic elapsed clock** khi đo thời lượng; wall-clock có thể thay đổi.
- Trace/correlation ghi unit thống nhất, không mix milliseconds và seconds.

Một bug chuyển `2000 ms` thành `2000 s` có thể biến bảo vệ thành vô nghĩa. Thêm test cấu hình qua môi trường thực thay vì chỉ test helper tính số.

## 9. Client timeout không đồng nghĩa database cancellation

~~~mermaid
sequenceDiagram
  participant C as Client
  participant A as API
  participant P as Pool/Driver
  participant DB as Database
  C->>A: Request
  A->>P: Query with deadline
  P->>DB: Execute
  Note over C,A: Client stops waiting
  C--xA: Abort / timeout
  A-->>P: Attempt cancel
  P-->>DB: Driver-specific cancel, if supported
  DB-->>P: Cancel acknowledged or result/race
  P-->>A: Known outcome / unknown outcome
  A->>A: Release/cleanup safely
~~~

Có nhiều race:

- Query đã xong trước khi gửi cancel.
- Driver cancel không hỗ trợ hoặc bị mất connection.
- DB nhận cancel khi statement đang commit.
- TCP connection bị đóng nhưng server vẫn đang giải quyết request trong một khoảng thời gian.
- Query bị abort nhưng transaction còn ở trạng thái lỗi/chưa rollback.
- Client mất mạng nhưng job được backend cố ý tiếp tục theo contract.

Do đó phải **phân biệt cancellation requested, acknowledged và work actually stopped**. Đừng nói “đã dừng truy vấn” chỉ vì HTTP request bị abort.

## 10. Query timeout không phải rollback transaction tự động cho mọi hệ thống

SQL transaction có lifecycle:

~~~text
BEGIN
  statement A
  statement B (timeout/error)
  statement C?
COMMIT / ROLLBACK
~~~

Nếu B bị timeout, outcome tùy database/driver:

- Trong PostgreSQL, một lỗi statement trong transaction thông thường đặt transaction vào trạng thái aborted; cần `ROLLBACK` trước khi connection được dùng lại, trừ trường hợp quản lý bằng savepoint/transaction semantics phù hợp.
- Với MySQL/InnoDB, **statement rollback và toàn transaction rollback không phải lúc nào là một**; cần hiểu error type, engine và transaction isolation.
- Với distributed services, commit outcome có thể **không chắc chắn** nếu client timeout trong lúc server commit.
- Với background workflow, remote email/storage side effects không rollback theo database transaction.

Code phải quy định **cleanup, rollback, retry/idempotency và reconcile**. Query timeout giúp ngăn công việc kéo dài nhưng không tạo tính nguyên tử trên nhiều hệ thống.

## 11. Khóa và deadlock: các timeout liên quan nhưng khác nhau

Một statement có thể bị treo vì:

- Chờ row/table lock trong transaction khác.
- Deadlock được database phát hiện.
- I/O contention hoặc CPU scheduler.
- Schema migration đang giữ lock.
- Pool connection bị thiếu, chưa tới DB.
- Transaction giữ idle lock sau khi query trước đã xong.

Tách:

- **Lock wait timeout:** giới hạn thời gian chờ lock.
- **Statement execution timeout:** giới hạn tổng thời gian statement theo engine.
- **Deadlock detector:** có thể chủ động chọn victim; đây không chỉ là “timeout”.
- **Idle-in-transaction timeout:** bảo vệ khi connection giữ transaction mở mà không tiến hành hoạt động.
- **Pool wait timeout:** giới hạn chờ resource ở ứng dụng.

Không giải quyết mọi loại bằng cách tăng `statement_timeout`. Nếu nguyên nhân là connection leak hoặc migration giữ lock, tăng timeout có thể **tăng** resource retention.

## 12. PostgreSQL: `statement_timeout` ở server

Trong PostgreSQL, `statement_timeout` đặt thời gian tối đa cho một statement; khi quá thời hạn, server hủy statement. Cấu hình ví dụ:

~~~sql
-- Minh họa: con số chỉ là budget của service cụ thể.
SET statement_timeout = '2500ms';

SELECT id, status
FROM orders
WHERE tenant_id = $1 AND id = $2;
~~~

Trong driver có bound parameters, giữ nguyên cấu trúc truy vấn, không ghép tenant/order IDs vào source. `statement_timeout` **không thay parameterization**.

Trong môi trường ứng dụng:

- Thiết lập mặc định phù hợp theo DB role hoặc session **được quản lý**.
- Tránh `SET` trên connection dùng chung nếu sau đó quên reset; timeout có thể rò sang request khác.
- Ưu tiên transaction-local `SET LOCAL` hoặc cách thiết lập tương đương trong driver/ORM khi đúng scope.
- Xác minh server role, pooler (session/transaction pooling) và prepared statements ảnh hưởng thế nào.
- Quan sát SQLSTATE `57014` (*query_canceled*) theo driver/error source; không suy mọi `57014` đều do cùng loại timeout.
- Không biến public timeout response thành nơi lộ SQL/params/DB topology.
- Tránh đặt timeout rộng toàn DB trong file config khi chưa đánh giá jobs/migrations cần thời gian dài.

## 13. PostgreSQL: `SET LOCAL` và transaction-scoped timeout

Ví dụ Node.js dùng driver `pg`, **trên một connection dành riêng cho transaction**:

~~~js
async function loadReportWithTimeout(pool, principal, reportId) {
  const client = await pool.connect();
  try {
    await client.query("BEGIN");
    await client.query("SET LOCAL statement_timeout = '2500ms'");
    await client.query("SET LOCAL lock_timeout = '400ms'");

    const result = await client.query(
      `SELECT id, title
         FROM reports
        WHERE id = $1 AND tenant_id = $2`,
      [reportId, principal.tenantId]
    );

    await client.query("COMMIT");
    return result.rows[0] ?? null;
  } catch (error) {
    try {
      await client.query("ROLLBACK");
    } catch {
      // ROLLBACK failure: mark connection unhealthy in real code.
    }
    throw error;
  } finally {
    client.release();
  }
}
~~~

Trong production cần **không trả connection lỗi về pool như healthy** nếu rollback/connection state không còn tin cậy; dùng API release/destroy tương ứng driver. Đoạn code chỉ minh họa transaction-local config và bound parameters, không thay timeout cho **pool acquisition** hay HTTP deadline.

`SET LOCAL` có hiệu lực trong transaction hiện tại; đó là lý do không nên gọi nó trước `BEGIN` với kỳ vọng tồn tại cho query sau. `lock_timeout` nên nhỏ hơn `statement_timeout` nếu mục tiêu là phát hiện lock wait riêng; nếu đặt lớn hơn hoặc bằng thường không bổ sung ích lợi cho cùng statement.

## 14. PostgreSQL: tránh leak cấu hình ở connection pool

Một kết nối có thể được tái sử dụng qua nhiều request. Nếu request A thực hiện:

~~~sql
SET statement_timeout = '0';
~~~

trong một session và không reset, request B có thể kế thừa cấu hình khác mặc định. Trong PostgreSQL, `0` biểu thị không giới hạn statement timeout, không phải “hết hạn ngay”.

Một chiến lược:

1. Có role/database-level default timeout phù hợp với service.
2. Đối với operation có ngân sách riêng, dùng **transaction-scoped settings** nếu có thể.
3. Tất cả statements trong transaction dùng **cùng connection**, không lẫn `pool.query()` với `client.query()` khi cần session state.
4. Dùng `try/catch/finally` quản lý transaction và pool resource.
5. Nếu timeout hoặc I/O error làm connection state không còn bảo đảm, **destroy connection** thay vì trả lại pool như healthy.
6. Test request A timeout rồi request B bình thường trên cùng pool; xác minh không rò `SET`, không giữ transaction và không leak tenant context.
7. Với pooler như PgBouncer, xét session/transaction pooling semantics khi chọn cách đặt config.

**Không lấy cờ `clientTimeout` trong SDK làm bằng chứng PostgreSQL server đã nhận `statement_timeout`.** Đọc cấu hình hiệu lực và dùng integration test.

## 15. PostgreSQL: lock timeout, idle transaction và transaction lifetime

Một số khả năng PostgreSQL có thể hữu ích tùy version/config:

| Cơ chế | Mục tiêu | Giới hạn |
| --- | --- | --- |
| `statement_timeout` | Giới hạn một statement | Không giới hạn toàn workflow nhiều statements |
| `lock_timeout` | Dừng statement khi chờ lock quá lâu | Không ngăn query tiêu CPU sau khi lấy được lock |
| `idle_in_transaction_session_timeout` | Chấm dứt session idle trong transaction | Không thay statement deadline |
| `transaction_timeout` ở phiên bản PostgreSQL hỗ trợ | Giới hạn tổng tuổi transaction | Không mặc định có ở mọi version |
| `deadlock_timeout` | Điều chỉnh thời gian trước deadlock check | Không phải giới hạn thực thi query |

`transaction_timeout` **không có ở tất cả bản PostgreSQL cũ**; nếu dùng phải xác minh version và tài liệu tương ứng. Một số tên cấu hình chỉ áp dụng ở cluster hoặc service-managed offering theo policy.

Đặt timeout sai phạm vi có thể làm migration hoặc maintenance jobs bị hủy. **Runtime API role** và **migration/admin role** nên có cấu hình ngân sách riêng; không mở quyền vô hạn cho API chỉ để tiện vận hành.

## 16. PostgreSQL: khi timeout xảy ra, xử lý lỗi theo nghĩa của nó

Trong PostgreSQL, SQLSTATE `57014` báo query bị canceled, có thể do `statement_timeout` hoặc hủy bởi caller/administrator. Không suy rằng mọi `57014` chứng minh có người cố DoS.

Ứng dụng nên:

- Map driver error thành một **domain error category** ổn định như `QUERY_TIMEOUT` khi evidence cho thấy đó là timeout.
- Phân biệt `POOL_WAIT_TIMEOUT`, `LOCK_WAIT`, `QUERY_CANCELLED`, `REQUEST_DEADLINE_EXCEEDED` ở telemetry nội bộ khi có thông tin.
- Không gửi SQL text, bind params, stack hoặc tenant identifiers trong public error.
- Rollback/cleanup transaction và connection đúng state.
- Không tự retry write operation nếu outcome chưa chắc chắn.
- Kiểm request đã abort thì response streaming có còn hợp lệ không.
- Dùng tracing để điều tra query class và duration, tránh ghi raw query từ user.

**Tên SQLSTATE không phải chính sách xử lý lỗi.** Thứ tự và cách cleanup quan trọng hơn việc render một chuỗi thông báo đẹp.

## 17. MySQL: execution timeout không bao phủ mọi loại statement

MySQL có `max_execution_time` và optimizer hint `MAX_EXECUTION_TIME` trong những phiên bản/cấu hình hỗ trợ. Điểm cần hiểu là khả năng này **không phải timeout phổ quát cho mọi câu lệnh**; MySQL mô tả nó chủ yếu cho **read-only `SELECT` phù hợp điều kiện hỗ trợ**.

Ví dụ minh họa:

~~~sql
-- Đặt giới hạn tính bằng milliseconds cho session theo chính sách service.
SET SESSION max_execution_time = 2500;

SELECT id, status
FROM orders
WHERE tenant_id = ? AND id = ?;
~~~

Với update/delete hoặc stored routines, phải **xác minh semantics riêng và cơ chế ngân sách khác**. Không viết:

~~~text
Đã bật max_execution_time
→ Mọi INSERT/UPDATE/DELETE và mọi lock wait đều sẽ bị hủy
~~~

Đây là suy diễn sai. Cần quan tâm thêm `innodb_lock_wait_timeout`, transaction timeout/connection timeout theo engine và phiên bản, cùng giới hạn đồng thời.

Tính đúng của prepared parameters/tenant scope vẫn là bắt buộc. Một query `SELECT` bị timeout **có thể đã tiêu tốn tài nguyên đáng kể trước khi dừng**.

## 18. MySQL: phân biệt lock wait và connection/session behavior

`innodb_lock_wait_timeout` trong InnoDB liên quan chờ row locks trong những trường hợp được hỗ trợ; **không mặc định là deadline của toàn transaction hoặc mọi loại lock**.

Hệ quả:

- Statement có thể bị rollback khi lock wait timeout, nhưng toàn transaction không nhất thiết rollback theo mọi cấu hình.
- Application phải quyết định rollback transaction hoặc retry một unit of work với **idempotency** và backoff.
- `Lock wait timeout exceeded` không đồng nghĩa SQL injection hoặc DoS có chủ ý.
- Dùng **session-scoped settings** trong pool phải quản lý reset để không rò giữa requests.
- Server-side execution timeout và driver socket/read timeout độc lập.
- Với DDL/migrations, policy và impact khác read-only queries; không dùng một cấu hình blanket cho mọi workload.

Các error codes/SQLSTATE cụ thể phải kiểm trên driver và MySQL/MariaDB/engine version thực; đừng viết handler dựa duy nhất vào substring của `error.message`.

## 19. MongoDB: `maxTimeMS` cho operation phù hợp

MongoDB hỗ trợ các cơ chế đặt giới hạn thời gian cho nhiều query operations, điển hình **`maxTimeMS`** (milliseconds). Ví dụ dùng Node.js MongoDB driver với điều kiện schema đã được validate:

~~~js
async function findOwnOrders(collection, principal, status) {
  if (status !== "PAID" && status !== "DRAFT") {
    throw new Error("Invalid status");
  }

  return collection.find(
    {
      tenantId: principal.tenantId,
      status
    },
    {
      projection: { _id: 1, status: 1, totalCents: 1 },
      limit: 50,
      maxTimeMS: 2500
    }
  ).toArray();
}
~~~

Kiểm document của **driver/version thực** để biết vị trí cấu hình và operation hỗ trợ. Một số operations có semantics timeout khác; `maxTimeMS` không bảo đảm cap tuyệt đối về wall-clock hay dừng tức thì ở mọi tình huống.

Điều quan trọng hơn:

- Không đưa raw `req.body.filter` vào `find`, bởi operator injection vẫn có thể xảy ra **trước deadline**.
- `tenantId` đến từ verified principal.
- Giới hạn projection, sort, page size và aggregation complexity.
- Xem cursor/getMore behavior, không nghĩ một timeout ở `find` bao phủ toàn bộ stream.
- Có per-query/per-service concurrency và resource caps.
- Phân biệt lỗi deadline với invalid filter, authz failure và backend outage.

## 20. MongoDB: cursor, aggregation và timeout của toàn thao tác

Một API có thể thực hiện:

~~~text
find/aggregate
  → tạo cursor
  → fetch batch 1
  → fetch batch 2
  → transform từng document
  → stream output tới client
~~~

Giới hạn của một command không tự là **end-to-end deadline** cho toàn bộ cursor consumption và response serialization. Cần kiểm:

- `maxTimeMS`/`maxTimeMS` trên các commands phù hợp và phạm vi của driver.
- Cursor batch size và giới hạn tổng documents/bytes ứng dụng tiêu thụ.
- `getMore` có timeout/cancellation behavior gì.
- Client abort có đóng cursor và release pool resources không.
- Aggregation có stages như sort/group/lookup với chi phí lớn không.
- Timeouts có áp trên remote shards/search pipelines theo version không.
- Nếu export lớn, chuyển sang job có deadline/quota riêng thay HTTP stream vô hạn.

Một pattern an toàn: **bounded query plan + backend timeout + app iteration deadline + cursor cleanup**. Không chỉ gọi `.limit(100)` rồi giả định toàn query chỉ đọc đúng 100 documents.

## 21. ORM/query builders: timeout ở API nào?

ORM và query builders không có một tên chung cho timeout. Có thể gặp:

- Timeout chỉ cho **pool acquisition**.
- Timeout tại ORM promise/client.
- Config gửi tới database session.
- Driver-level socket/read timeout.
- Query-cancellation token hoặc `AbortSignal`.
- Transaction timeout do ORM thực thi.
- Long-running raw query API không nhận cùng options với builder.

Ví dụ khái niệm:

~~~ts
type QueryBudget = {
  deadlineEpochMs: number;
  maxRows: number;
};

async function listOrders(
  principal: Principal,
  filters: AllowedFilters,
  budget: QueryBudget
) {
  const remainingMs = budget.deadlineEpochMs - Date.now();
  if (remainingMs <= 0) throw new DeadlineExceededError();

  return orderRepository.listVisible({
    principal,
    filters,
    limit: Math.min(budget.maxRows, 100),
    timeoutMs: remainingMs
  });
}
~~~

`timeoutMs` ở đây là **hợp đồng của repository adapter do ứng dụng sở hữu**, không khẳng định ORM bất kỳ hiểu property này. Adapter phải **dịch sang cơ chế thực** của driver/DB, có integration tests.

Dùng `Date.now()` để trao **absolute expiry** giữa services có clock sync phù hợp; đối với đo elapsed time trong một process, ưu tiên monotonic clock để tránh thay đổi wall clock. Validate deadline từ caller, không tin `timeoutMs` lớn tùy ý do client gửi.

## 22. Java/JDBC và timeout của query/transaction

Với Java JDBC, `Statement.setQueryTimeout(int seconds)` được định nghĩa ở API; **đơn vị là giây** và driver có quyền cách thực hiện cancellation trong giới hạn spec. Ví dụ minh họa:

~~~java
try (PreparedStatement stmt = connection.prepareStatement(
    "SELECT id FROM orders WHERE tenant_id = ? AND id = ?"
)) {
    stmt.setQueryTimeout(3);
    stmt.setString(1, principal.tenantId());
    stmt.setString(2, orderId);
    try (ResultSet rs = stmt.executeQuery()) {
        if (rs.next()) {
            return rs.getString("id");
        }
    }
}
return null;
~~~

Nếu `setQueryTimeout(3)` được đưa vào code, phải test trên **driver + DB** đang chạy để biết có cancel server statement không, nhất là khi có proxy/network. `Connection.setNetworkTimeout` là cơ chế khác, **không đồng nhất** với execution timeout.

Khi dùng transaction managers/framework như Spring, kiểm propagation và semantics của transaction timeout; một annotation ở service không tự chắc chắn áp lên stored procedure hoặc mọi asynchronous query.

## 23. GraphQL: query depth/cost và resolver deadlines

GraphQL query có thể hợp lệ về schema nhưng rất đắt:

~~~graphql
query($id: ID!) {
  order(id: $id) {
    id
    customer { id }
    lines {
      id
      product { name }
    }
  }
}
~~~

Đây là ví dụ vô hại; độ phức tạp thực phụ thuộc resolver/data sources. Với GraphQL:

- Áp giới hạn depth/alias/field complexity và pagination/page size.
- Resolver có budget dựa trên **overall request deadline**, không mỗi field reset một timeout.
- DataLoader batching và DB scopes phải theo tenant/user.
- Phân biệt query-cost estimator với **actual runtime cost**.
- Có cancellation propagation khi client abort hoặc tổng budget hết.
- Không dùng raw GraphQL `args.filter` làm SQL/NoSQL structure.
- Return safe errors/extensions, không lộ DB query.
- Test cùng schema/resolver/authz để tránh quy tắc mới phá data access.

**Query timeout không thay query complexity validation.** Một request có rất nhiều field nhỏ vẫn có thể vượt ngân sách nếu mỗi resolver được phép chạy tối đa một timeout riêng.

## 24. Search/analytics DSL: giới hạn query structure trước thời gian thực thi

Các search engines như Elasticsearch/OpenSearch và analytics stores có cấu hình query timeout hoặc request timeout theo API/version khác nhau. Nhưng một DSL cho phép arbitrary operators/scripts/wildcard/expression vẫn có thể gây tải đáng kể.

Một hợp đồng nên giới hạn:

~~~json
{
  "operation": "SEARCH_ORDERS",
  "filters": {
    "status": "PAID"
  },
  "sort": "NEWEST",
  "pageSize": 30
}
~~~

Không cho raw JSON query DSL nếu caller chỉ cần business filters. Dùng server-owned AST/allowlist để:

- Giới hạn trường và phép toán.
- Từ chối scripted queries/wildcards không hỗ trợ.
- Kiểm query complexity, indexes, maximum hits/aggregations.
- Gắn tenant/ACL filter server-side.
- Áp backend query timeout và per-tenant concurrency.
- Có circuit breaker/resource budget cho expensive aggregations.
- Không hiển thị internal query errors hay index metadata ra client.

Một timeout có thể khiến backend bỏ dở truy vấn nhưng **không khôi phục tài nguyên đã dùng**; kết hợp pre-execution cost limits là quan trọng.

## 25. Timeouts trong dịch vụ nội bộ: gRPC/HTTP propagation

Một request có thể đi qua:

~~~mermaid
sequenceDiagram
  participant U as Client
  participant G as API gateway
  participant S as Service A
  participant R as Report service
  participant DB as Database
  U->>G: Search request
  G->>S: Verified principal + deadline
  S->>R: Scoped operation + remaining budget
  R->>DB: Bounded query + server timeout
  DB-->>R: Rows / cancel / timeout
  R-->>S: Result or safe error
  S-->>G: Domain response
  G-->>U: API result
~~~

Nguyên tắc:

1. Incoming deadline từ client **không được cho phép tăng vượt server policy**.
2. Downstream nhận **remaining budget**, không nhận thời hạn mới dài hơn.
3. Có dự phòng cho response serialization và cleanup.
4. User/tenant authorization được thực thi tại service của resource.
5. Cancellation được propagate trong SDK/transport hỗ trợ nhưng cần DB-side enforcement.
6. Tracing correlation ID có thể đi qua các hops, không đưa raw SQL/PII vào span names.
7. Với retries, không **nhân lại toàn bộ ngân sách**.
8. Timeouts ở mesh/proxy/gateway phải nhất quán với app/DB, tránh timeout phía trước trong khi backend tiếp tục chạy lâu.

## 26. Không dùng client-provided timeout như một quyền mở rộng tài nguyên

Một API nhận:

~~~json
{
  "filter": {"status": "PAID"},
  "timeoutMs": 3600000
}
~~~

Nếu server mặc định dùng `timeoutMs` từ request làm statement timeout, caller có thể tự tăng giới hạn. Một thiết kế tốt:

~~~ts
const QUERY_BUDGETS_MS = Object.freeze({
  LOOKUP_ORDER: 1000,
  LIST_ORDERS: 2500,
  PREVIEW_REPORT: 5000
});

function effectiveTimeoutMs(
  operation: keyof typeof QUERY_BUDGETS_MS,
  requestRemainingMs: number
) {
  const policyMs = QUERY_BUDGETS_MS[operation];
  if (!Number.isFinite(requestRemainingMs) ||
      requestRemainingMs <= 0) {
    throw new Error("Deadline exceeded");
  }

  return Math.max(
    1,
    Math.floor(Math.min(policyMs, requestRemainingMs))
  );
}
~~~

Các giá trị chỉ **minh họa**. Trong code thật, kiểm `operation` thuộc enum và `requestRemainingMs` được tính từ trusted server-side deadline. Nếu client yêu cầu timeout ngắn hơn vì UX, server có thể chấp nhận **giảm** budget; không cho tăng quá mức policy.

## 27. Pool starvation: timeout khi chờ connection chưa phải query timeout

Khi một pool có số kết nối hữu hạn:

~~~text
Many incoming requests
  → Pool wait queue
  → Limited active connections
  → Database statements
~~~

Nếu các truy vấn giữ connection lâu, pool queue tăng, request mới bị timeout **trước khi query bắt đầu**. Tăng pool size vô điều kiện có thể chuyển nghẽn từ application sang DB, làm tình hình xấu hơn.

Kiểm soát:

- Max pool size dựa trên DB capacity, số app instances và workload.
- Bounded acquisition wait và bounded queue.
- Per-principal/tenant concurrency/rate caps, không để một tenant chiếm toàn pool.
- Query timeouts trên server cùng cancellation để release connection nhanh.
- Cursor/stream cleanup trong `finally`.
- Không giữ DB connection khi đợi LLM, email, HTTP hoặc user interaction nếu không cần.
- Tách pool/DB role cho interactive queries và background reports nếu có lý do.
- Metrics `pool_active`, `pool_idle`, `pool_waiting`, `pool_acquire_duration` và `query_duration`.

**Pool wait timeout** không chứng minh backend có expensive SQL injection; có thể do leak, lock, network outage hoặc nhiều background jobs. Chẩn đoán đúng trước khi điều chỉnh timeout.

## 28. Little's Law: vì sao truy vấn chậm làm tăng số công việc đang chờ

Một mô hình định lượng sơ bộ dùng quan hệ:

\[
L = \lambda W
\]

Trong đó:

- \(L\) là số công việc trung bình trong hệ thống ở trạng thái ổn định.
- \(\lambda\) là tốc độ yêu cầu hoàn thành/đến trung bình (cùng đơn vị thời gian).
- \(W\) là thời gian một yêu cầu ở trong hệ thống trung bình.

Ví dụ minh họa, nếu hệ thống ổn định có 20 request/s và mỗi request mất trung bình 0,1 s, số requests đang ở trong hệ thống cỡ 2. Nếu một path bị chậm thành 2 s với cùng arrival rate, số công việc trung bình tăng lên khoảng 40. Đây **không phải công thức định cỡ connection pool trực tiếp**, vì một request có thể chỉ giữ connection trong một phần thời gian và traffic không ổn định.

Bài học thực tế: **tăng thời gian chờ tối đa không giải quyết gốc khi arrival rate vượt capacity**. Cần kết hợp timeouts, concurrency limits, backpressure, tối ưu query và giảm cấu trúc query đắt.

## 29. Retry storm: request timeout có thể nhân số truy vấn

Một chuỗi không kiểm soát:

~~~text
Client timeout after 2 s
  → retry 1
  → retry 2
  → retry 3
  → each backend query runs 10 s
  → DB concurrency multiplies
~~~

Cơ chế quan trọng:

1. Hạn chế số retries và tổng ngân sách retry.
2. Không retry khi **deadline đã hết**.
3. Retry chỉ với lỗi có tính transient và operation tương thích.
4. Có exponential backoff + jitter theo policy.
5. Giới hạn retries ở **một tầng** khi có nhiều gateway/SDK layers, tránh retry multiplication.
6. Có idempotency key và reconciliation cho writes/side effects.
7. Circuit breaker/backpressure giảm công việc khi dependency quá tải.
8. Quan sát `retry_attempts` và **backend query invocations**, không chỉ HTTP request count.

Khi database query còn chạy sau client timeout, retry có thể tạo thêm work ngay cả khi caller nghĩ lệnh đầu đã thất bại. Đây là nguyên nhân query cancellation và DB-side timeout đều cần thiết.

## 30. Với write queries, timeout có thể khiến outcome không chắc chắn

Xem một API chuyển trạng thái đơn hàng:

~~~text
API sends UPDATE
  → DB applies data change
  → network times out before API receives response
~~~

Application không thể tự kết luận `UPDATE` đã rollback hay chưa nếu chưa xác minh transaction outcome. Retry mù có thể:

- Tăng số lượng hàng tồn/chi phí sai.
- Gửi notification hoặc email hai lần.
- Thực hiện lại business transition không còn hợp lệ.
- Giữ locks hoặc gây deadlocks mới.
- Tạo dữ liệu mâu thuẫn giữa DB và external service.

Các biện pháp:

- Dùng **transaction** bao quanh một unit of work phù hợp, rollback khi lỗi đã xác định.
- Có **idempotency key** gắn user/operation/resource/request body khi API phải retry.
- Dùng **unique constraints và version/precondition checks** để chống duplicate.
- Nếu timeout trong commit, **reconcile state** qua một truy vấn an toàn hoặc operation status, không tự gọi lại blind.
- Với external side effect, cân nhắc outbox pattern và idempotent consumer.
- Kiểm row count, tenant/owner scope và authorization cho cả original/retry.
- Test lỗi ở nhiều điểm (trước gửi, trong query, sau commit) trong môi trường cô lập.

**Query timeout không cung cấp exactly-once semantics**. Nó giảm thời gian chờ nhưng không giải quyết distributed transaction uncertainty.

## 31. Cancellation propagation từ HTTP `AbortSignal`

Trong Node.js, `AbortController`/`AbortSignal` có thể mang deadline/cancellation tới APIs **nếu API hỗ trợ**. Ví dụ dưới đây minh họa lớp orchestration, không xác nhận một DB driver cụ thể tự cancel:

~~~js
async function runBoundedLookup(repository, principal, id, signal) {
  if (signal.aborted) {
    throw new Error("Request cancelled");
  }

  // Repository adapter PHẢI được triển khai để hỗ trợ signal,
  // hoặc cấu hình statement timeout tại DB.
  return repository.findVisibleById({
    principal,
    id,
    signal
  });
}

async function handleRequest(repository, principal, id) {
  const controller = new AbortController();
  const timer = setTimeout(
    () => controller.abort(new Error("Deadline exceeded")),
    2500
  );

  try {
    return await runBoundedLookup(
      repository, principal, id, controller.signal
    );
  } finally {
    clearTimeout(timer);
  }
}
~~~

**Không dùng `Promise.race` với một timer rồi kết luận truy vấn bị hủy.** `Promise.race` có thể chỉ ngừng chờ mà không dừng underlying DB work. Cần kiểm repository/driver supports signal, server-side timeout và connection/transaction cleanup.

Khi HTTP client disconnect, ứng dụng có thể chủ động abort downstream **nếu request không cần tiếp tục**; nhưng với accepted job có contract thực thi bất đồng bộ, disconnect không tự có nghĩa hủy job. Phân biệt user-facing request và durable work.

## 32. Cancellation đúng không được làm rò connection hoặc transaction

Những bước cần theo dõi:

~~~mermaid
flowchart TD
  D["Deadline/abort fired"] --> S["Signal cancellation to driver"]
  S --> A{"Cancellation confirmed?"}
  A -->|"Yes"| R["Rollback/reset connection state"]
  A -->|"No / unknown"| X["Mark connection unusable if needed"]
  R --> P["Release healthy connection"]
  X --> P2["Destroy connection, reconcile state"]
  P --> M["Safe error + metric"]
  P2 --> M
~~~

Thực tế phụ thuộc DB/driver:

- Client cancellation có thể dùng **một control connection riêng** hoặc protocol cancel.
- Driver có thể không hỗ trợ hoặc không phân biệt server completed vs cancelled.
- Sau network error, connection state có thể **không còn tin cậy**.
- Transaction aborted cần `ROLLBACK` trước khi reuse.
- Cursor phải close; stream phải được dispose.
- Kết quả query hoàn thành sau abort có thể cần bỏ theo request state, nhưng side effects phải reconcile.
- Phải tránh double release và race khi cancel/response/cleanup xảy ra gần nhau.

Integration test nên giám sát pool active/waiters sau nhiều cancellation để phát hiện resource leaks.

## 33. Truy vấn nền và export: không dùng HTTP timeout làm vòng đời job

Một export dài không nên giữ client HTTP request mở nhiều phút rồi hy vọng timeout bảo vệ nó. Mô hình:

~~~mermaid
flowchart LR
  U["User requests export"] --> API["Validate + authorize + enqueue"]
  API --> A["202 Accepted + jobId"]
  API --> Q["Queue"]
  Q --> W["Worker: job TTL + query timeout"]
  W --> DB["Scoped DB read / export"]
  W --> ST["Private storage + result"]
  ST --> POLL["Authorized status/download endpoint"]
~~~

Cần:

- Chặn hoặc giới hạn số jobs đồng thời per tenant.
- Job deadline và **các query sub-deadlines** theo operation.
- Worker resource limits và retry budget.
- DB read role/tenant/owner scope, không raw query source.
- Queue visibility/lease phải tương thích với processing time và heartbeat.
- Idempotency cho export và object storage writes.
- Giới hạn rows/bytes/format và download authorization.
- Cancel jobs khi policy yêu cầu, kiểm pending vs running.
- Nếu job timeout, state phải rõ: `TIMED_OUT`, `CANCELLED`, `FAILED`, `RETRYING`, không nói đã hoàn tất.
- Không leak query text, raw report parameters hoặc private paths.

**Chia một HTTP request thành job không tự giải quyết DoS** nếu worker xử lý không giới hạn và queue có thể bị lấp đầy.

## 34. Query timeout trong đường SQL/NoSQL injection: phòng thủ nhiều lớp

Ví dụ một route tìm kiếm thiếu an toàn:

~~~js
// Nguy hiểm: client input tự trở thành query structure.
const filter = req.body.filter;
const result = await collection.find(filter).toArray();
~~~

Thêm:

~~~js
collection.find(filter, {maxTimeMS: 2500});
~~~

có thể giới hạn một số công việc nhưng **không sửa NoSQL operator injection**.

Hướng đúng:

1. Parse JSON theo schema có `additionalProperties: false` hoặc tương đương phù hợp.
2. Áp typed domain enums/limits.
3. Không cho raw keys/operators/SQL fragments vào query.
4. Gắn tenant/resource authorization từ verified principal.
5. Tạo server-owned query structure với bound parameters/typed APIs.
6. Áp backend query timeout theo policy.
7. Áp pool/concurrency/rate limits, paging/row/size budgets.
8. Có cancellation/rollback/error handling.
9. Kiểm regression với synthetic data và integration DB thật.

**Một query trái phép có thể hoàn tất dưới timeout**, vì thế giới hạn thời gian không thay authorization và việc ngăn injection.

## 35. OS command, template, XPath/LDAP và parser time budgets

Chủ đề là query timeout nhưng **những interpreter khác** cũng có time/resource semantics tương tự:

| Interpreter | Nguy cơ | Giới hạn cần xem |
| --- | --- | --- |
| OS command | Process giữ CPU/file/FDs | Spawn timeout, kill grace, OS cgroups/UID |
| Template engine | Loop/recursion/helper tốn resources | Render time, depth, output bytes, helper quotas |
| LDAP directory | Filter quá rộng, network timeout | Search time/result size limits, bind role |
| XPath/XML | Expression đắt, entity expansion | Parser limits, execution budget, external entity disabled |
| CSV/PDF renderer | Input lớn, memory/IO | File/row/output max, timeouts |
| GraphQL/resolver | Nested queries, N+1 | Complexity budgets, per-operation timeout |
| LLM tool executor | Repeated searches/calls | Tool-call quota, call deadline, action allowlist |

Không đồng nhất timeout của một **wrapper bên ngoài** với việc interpreter thật ngừng xử lý. Nếu renderer được gọi từ subprocess, cần timeout process và xử lý child processes, temp files, non-privileged identity và output caps theo OS/engine.

## 36. LLM agent và tool-driven queries: deadline không cấp quyền

Một agent có thể đề xuất thao tác:

~~~json
{
  "tool": "search_reports",
  "arguments": {
    "reportType": "MONTHLY",
    "limit": 30
  }
}
~~~

Backend cần:

- Model output chỉ là **proposal**, không là authority.
- Validate schema, operation registry, `reportType`/`limit` enums/ranges.
- Verify principal/tenant/resource/action trong tool executor.
- Server chọn timeout/concurrency budget theo tool code, không theo model text.
- Giới hạn số tool calls và retries/LLM token budgets.
- Query adapter dùng typed/parameterized backend query, không raw model-generated SQL.
- Cancellation khi user dừng tác vụ theo workflow, nhưng xử lý accepted side effects riêng.
- Structured audit theo toolCode, decision, duration; không log full prompts hoặc private documents.

**Prompt injection có thể thúc đẩy model đề xuất công việc tốn kém**, nhưng chặn lạm dụng phải xảy ra ở policy/tool gateway. Prompt “đừng gọi quá lâu” không thay timeout ở backend.

## 37. Phân bổ query budgets theo user, tenant và hệ thống

Một policy có thể phân biệt:

~~~text
Principal type:
  end user / background service / privileged maintenance

Operation:
  ORDER_LOOKUP / ORDER_SEARCH / REPORT_EXPORT

Budgets:
  max query duration
  max concurrent operations
  max pages/rows/bytes
  max retries and job TTL

Context:
  authenticated tenant + resource scopes
  feature flag / incident mode
~~~

Các giới hạn thường cần **chặt hơn với input do khách hàng điều khiển**, nhưng không nên suy `admin` đồng nghĩa unlimited. Service account có quyền rộng có thể bị **confused deputy** bởi input không đáng tin nếu không kiểm business authorization.

Nếu multi-tenant, một tenant có traffic đột biến không được chiếm tất cả pool connections. Có thể dùng queue isolation, token buckets, per-tenant semaphores hoặc workload-specific DB pools theo nhu cầu.

**Least privilege** vẫn là lớp phòng vệ riêng: DB role chỉ có quyền truy cập bảng/fields/operations cần thiết; timeout chỉ hạn chế thời gian, không biến quyền đọc/ghi quá rộng thành an toàn.

## 38. Rate limiting, load shedding và circuit breaker phối hợp ra sao?

Một bảng vai trò:

| Kiểm soát | Chặn điều gì? | Vẫn có thể bỏ sót |
| --- | --- | --- |
| Request rate limit | Quá nhiều requests từ caller | Một query đơn lẻ rất đắt |
| Concurrency limit | Quá nhiều queries chạy đồng thời | Query kéo dài khi chỉ một slot |
| Query timeout | Query chạy/chờ quá thời hạn | Nhiều queries ngắn và side effects nhanh |
| Complexity/AST limit | Query shape nguy hiểm trước thực thi | Bad indexes/data skew hợp lệ |
| Circuit breaker | Tiếp tục gọi DB khi dependency lỗi | Query đã vào DB |
| Load shedding | Nhận bớt công việc khi quá tải | Stored/background jobs |
| Read replica/isolation | Giảm ảnh hưởng tới critical traffic | Replica vẫn có thể quá tải |
| Authorization | Chặn queries ngoài quyền | Một query được phép nhưng đắt |
| Data/syntax separation | Ngăn injection query source | Valid query vẫn có thể tốn nhiều |

Phòng vệ hiệu quả là **compositional**: giảm input space trước, giới hạn đồng thời và chi phí, timeout/cancel ở backend, rồi quản lý lỗi/retries để không tạo thêm tải.

## 39. Error handling: phân biệt timeout với lỗi khác và trả response an toàn

Lỗi có thể xuất hiện ở nhiều tầng:

| Nguồn | Tên loại lỗi ứng dụng | Cách hiểu |
| --- | --- | --- |
| Pool không có connection kịp | `POOL_ACQUIRE_TIMEOUT` | Chưa chắc query đã gửi |
| DB statement vượt budget | `QUERY_TIMEOUT` | Backend có thể đã cancel statement |
| Lock wait quá lâu | `LOCK_WAIT_EXCEEDED` | Có transaction khác đang cản |
| Request/client deadline hết | `REQUEST_DEADLINE_EXCEEDED` | Backend có thể vẫn chạy |
| App gửi cancel vì user abort | `QUERY_CANCELLED` | Cần biết acknowledged state |
| Network/read timeout | `BACKEND_OUTCOME_UNKNOWN` | Không kết luận query đã rollback |
| Rate/concurrency exhausted | `RESOURCE_LIMIT_EXCEEDED` | Có thể reject trước sink |
| DB authz/permissions | `RESOURCE_NOT_AUTHORIZED` | Không phải time budget |

Không copy `error.message`, SQL text, bind values, connection string, stack hoặc raw driver error ra HTTP. Một response công khai có thể là:

~~~json
{
  "code": "QUERY_TEMPORARILY_UNAVAILABLE",
  "message": "Không thể hoàn thành yêu cầu lúc này.",
  "requestId": "req_test_7c9d"
}
~~~

Status HTTP tùy contract: `504 Gateway Timeout` thường thuộc gateway/downstream semantics; `503 Service Unavailable` có thể biểu thị backend tạm không sẵn sàng; `429 Too Many Requests` dùng cho quota/rate limiting phù hợp. Không máy móc gán mọi query timeout thành `504`, và không lộ dữ liệu về DB/lock để user đoán nội bộ.

## 40. Observability: cần biết timeout xảy ra ở tầng nào

Một event ít dữ liệu:

~~~json
{
  "event": "db.query.budget_exceeded",
  "operationCode": "ORDER_SEARCH",
  "queryShapeId": "orders-search-v3",
  "reasonCode": "STATEMENT_TIMEOUT",
  "durationBucketMs": "2000-3000",
  "poolWaitBucketMs": "0-50",
  "requestId": "req_test_7c9d",
  "backendRole": "read_api"
}
~~~

Điểm cần giữ:

- `queryShapeId` lấy từ **registry của server**, không raw query text do caller tự đặt.
- `operationCode`, error category và duration buckets là các giá trị có allowlist.
- Có thể dùng metrics histogram/counters cho queue time, pool acquisition, statement time, cancellation attempts, completed/unknown outcomes.
- Metrics theo tenant cần quyền truy cập/hạn chế cardinality và dữ liệu nhạy cảm; tránh raw tenant IDs trong public metrics labels.
- Logs/traces **không lưu full SQL, parameters, JWT, prompt, secret, email** theo mặc định.
- Tracing correlation từ request đến DB/worker hữu ích, nhưng correlation không phải nguồn cấp quyền.
- Theo dõi `pool_waiters`, active connections, idle-in-transaction, lock waits và retry count.
- Bằng chứng server cancellation cần dựa vào DB/driver events/metrics, không chỉ browser timeout logs.

Một dashboard timeout giảm sau khi tăng limit có thể là **dấu hiệu xấu** nếu resource consumption tăng; xem đồng thời throughput, latency tail, CPU/IO và pool saturation.

## 41. Runbook khi query timeout tăng đột biến

Một quy trình an toàn:

~~~text
1. Detect:
   Rate timeout, p95/p99 latency, pool wait, DB CPU/IO,
   lock waits, active statements, retry counts.

2. Scope:
   Which queryShapeId, operation, service, version,
   tenant/workload class, region and recent changes?

3. Classify:
   Pool exhaustion / blocking lock / slow plan /
   workload spike / network issue / unsafe query shape.

4. Contain:
   Reduce concurrency, shed load, disable custom queries
   or high-risk feature if injection/DoS suspected;
   do not indiscriminately terminate transactions.

5. Investigate:
   Use safe query stats/plans and authorized DB tooling;
   preserve minimal telemetry; avoid sensitive raw payload logs.

6. Remediate:
   Fix data-to-syntax path, query shape, indexes, resource
   limits, transaction scope, pool leaks and retry loops.

7. Verify:
   Regression + integration tests on isolated fixtures,
   check cancellation/rollback/pool health.

8. Recover:
   Staged rollout, observability, rollback/forward-fix plan.
~~~

Không chạy “thử truy vấn thật nặng” trên production để chứng minh timeout. Nếu cần huỷ một query/transaction cụ thể, dùng **authorized runbook**, nhận diện PID/session/workload chính xác và đánh giá side effects trước khi thực hiện.

## 42. Unit test: server policy giới hạn thời gian theo operation

Một test với `node:test` và plain JS:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

const BUDGETS_MS = Object.freeze({
  ORDER_LOOKUP: 1000,
  ORDER_SEARCH: 2500,
  REPORT_PREVIEW: 5000
});

function queryTimeoutMs(operation, remainingMs) {
  if (!Object.hasOwn(BUDGETS_MS, operation)) {
    throw new Error("Unknown operation");
  }
  if (!Number.isFinite(remainingMs) || remainingMs <= 0) {
    throw new Error("Deadline exceeded");
  }

  return Math.max(
    1,
    Math.floor(Math.min(BUDGETS_MS[operation], remainingMs))
  );
}

test("caller không thể tăng ngân sách của operation", () => {
  assert.equal(queryTimeoutMs("ORDER_LOOKUP", 999999), 1000);
  assert.equal(queryTimeoutMs("ORDER_LOOKUP", 150), 150);
});

test("unknown operation và expired deadline bị từ chối", () => {
  assert.throws(() => queryTimeoutMs("RAW_SQL", 1000));
  assert.throws(() => queryTimeoutMs("ORDER_SEARCH", 0));
  assert.throws(() => queryTimeoutMs("ORDER_SEARCH", NaN));
});
~~~

Test này kiểm **policy budget**, không kiểm driver hoặc DB có tuân thủ. Cần thêm test trên repository adapter và DB thật, để giá trị được đặt ở **backend execution** thay vì chỉ ứng dụng ngừng chờ.

## 43. Unit test: data binding vẫn đúng khi có timeout

Một repository adapter có thể nhận budget qua config riêng:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

async function lookupOrder(db, principal, id, budgetMs) {
  return db.query(
    `SELECT id FROM orders
       WHERE tenant_id = $1 AND id = $2`,
    [principal.tenantId, id],
    {timeoutMs: budgetMs}
  );
}

test("đường query không đổi syntax vì value", async () => {
  const captured = [];
  const fakeDb = {
    async query(sql, values, options) {
      captured.push({sql, values, options});
      return {rows: []};
    }
  };

  const principal = {tenantId: "tenant_A"};
  const id = "O'Reilly {{ 7 * 7 }}";
  await lookupOrder(fakeDb, principal, id, 2500);

  assert.equal(captured.length, 1);
  assert.ok(!captured[0].sql.includes(id));
  assert.deepEqual(captured[0].values, ["tenant_A", id]);
  assert.equal(captured[0].options.timeoutMs, 2500);
});
~~~

**Đây là một mock repository API do ứng dụng định nghĩa**, không phải lời khẳng định Node `pg` cho phép `db.query(sql, values, {timeoutMs})` với semantics giống ví dụ. Production adapter phải dịch `timeoutMs` sang driver/DB feature được hỗ trợ, bảo đảm SQL parameter binding và có integration tests.

Test đồng thời hai invariant: **thời gian được giới hạn bằng policy** và **untrusted values không đổi SQL structure**.

## 44. Integration test PostgreSQL: timeout có thực sự xảy ra tại server?

Trong **database thử nghiệm cô lập** với role được phép, có thể dùng một truy vấn tổng hợp có thời gian dễ đo mà không truy cập dữ liệu thật:

~~~sql
BEGIN;
SET LOCAL statement_timeout = '100ms';
SELECT pg_sleep(0.3);
ROLLBACK;
~~~

Đây là **fixture minh họa cho môi trường test có quyền**, không chạy trên production. Với thiết lập trên, statement dự kiến bị hủy trước khi `pg_sleep` hoàn tất khi server thực thi và hiệu lực timeout đúng. Sau lỗi trong transaction, cần `ROLLBACK` từ test harness để connection dùng lại an toàn.

Test đúng nên:

1. Kết nối bằng DB role của ứng dụng hoặc role test phù hợp.
2. Đặt timeout server-side trong transaction theo cơ chế triển khai.
3. Gọi một synthetic query có thời gian dự kiến vượt ngưỡng.
4. Assert **server error category/SQLSTATE và elapsed bound** trong khoảng có dung sai CI.
5. Rollback, xác nhận connection state/reset.
6. Gọi một bound query đơn giản sau đó, xác nhận pool vẫn hoạt động.
7. Kiểm không có active statement/resource leak sau khi cancel.

Không dùng một giới hạn thời gian tuyệt đối quá chặt trong CI vì scheduling và DB load có jitter. Chọn fixtures có khoảng chênh đủ lớn; không cố làm DoS/load test lên database chia sẻ.

## 45. Integration test: timeout trong write transaction và rollback

Một thử nghiệm cần chứng minh **không có partial unauthorized state**:

~~~text
Given:
  synthetic account A with balance/state x
  transaction using app role and scoped authorization
  one statement within transaction reaches timeout

When:
  repository reports timeout

Then:
  code performs ROLLBACK/marks transaction aborted
  state remains consistent with transaction semantics
  connection is usable or destroyed safely
  no external notification/email is sent from failed path
  retry policy does not duplicate the business operation
~~~

Cách thiết kế:

- Dùng DB fixture và deterministic lock/test synchronization thay vì cạnh tranh ngẫu nhiên.
- Chạy trong environment cách ly, không dùng production rows hoặc `UPDATE` trên dữ liệu thật.
- Assert cả **state trước/sau** và **outbound action spy**.
- Kiểm retry sau timeout/commit uncertainty bằng idempotency key.
- Nếu dùng outbox, assert record publish/commit đúng semantics.
- Truy vấn kiểm chứng state phải nằm ngoài connection đã bị abort.

Bài test chỉ nhìn exception text mà không kiểm database state **không chứng minh rollback an toàn**.

## 46. Test khi client bỏ cuộc: backend có thật sự dừng?

Một test end-to-end có thể:

~~~text
Given:
  test request with a known slow DB operation
  app/driver supports cancellation and server timeout
  tracing captures queryShapeId and operation duration

When:
  client aborts request before DB operation finishes

Then:
  application propagates cancellation where appropriate
  database stops statement by cancellation or timeout budget
  worker does not start unnecessary dependent tasks
  pool connection/transaction released or invalidated safely
  no unauthorized side effects occur
~~~

Nếu driver không hỗ trợ cancellation, **server-side query timeout là bảo vệ tối thiểu** để giới hạn thời gian tiếp tục chạy; cần kiểm bằng DB telemetry. Một HTTP `AbortController` có thể chỉ hủy fetch ở client, **không hủy server query** nếu backend không được kết nối với tín hiệu đó.

Không hiểu **error response** là đồng nghĩa **cancel thành công**. Đo tiếp active DB queries/pool resources và các side effects sau khi request kết thúc.

## 47. Test chống retry storm và pool starvation

Một bộ test tải **có giới hạn và được phép** nên kiểm:

- Concurrency cap áp trước khi mở DB connection.
- Khi pool đầy, request mới được reject hoặc queue **có giới hạn**, không tích lũy vô hạn.
- Pool acquisition timeout trả safe error, không leak query/stack/connection string.
- Sau query timeout, connection/transaction được cleanup.
- Request deadline hết thì không tiếp tục retries.
- Retry attempts per operation không vượt budget.
- Giao diện không tự retry ngay lập tức vô hạn khi gặp `429/503/504`.
- Một tenant không chiếm toàn bộ capacity nếu kiến trúc áp per-tenant isolation.
- P95/p99 và error rate có monitoring; không chỉ aggregate average.
- Việc thay đổi timeout không tạo ra **thundering herd** khi nhiều requests đồng thời hết hạn.

Đặt **số lượng concurrent synthetic requests nhỏ**, có shutdown/cancel và isolated DB; đây là **resilience test**, không phải thử gây quá tải một hệ thống không thuộc quyền kiểm thử.

## 48. Case studies: chẩn đoán lỗi timeout theo tình huống

**A — HTTP trả 504 sau hai giây nhưng DB CPU tiếp tục tăng.**

*Phân tích:* Gateway/client hết hạn nhưng backend query có thể vẫn chạy. Xác minh DB-side statement timeout, cancellation propagation và retry behavior.

**B — Một MongoDB search endpoint có `maxTimeMS`, nhưng vẫn bị chậm khi nhiều users gọi cùng lúc.**

*Phân tích:* Per-query time limit không thay concurrency/rate limits, index/query-shape và pool capacity. Kiểm raw filter objects và tenant scope.

**C — PostgreSQL `statement_timeout` được SET trong session, sau đó request khác bị timeout quá sớm.**

*Phân tích:* Session state có thể rò qua pool. Dùng transaction-local config/role default đúng và cleanup/reset theo driver.

**D — Report export chỉ dùng HTTP timeout nhưng worker vẫn tạo file sau khi browser đóng.**

*Phân tích:* Đây có thể là đúng nếu export được nhận dưới dạng durable job; cần job deadline, cancellation contract, idempotency và status riêng.

**E — UPDATE trong transaction bị network timeout; client retry tạo hai events.**

*Phân tích:* Outcome không chắc chắn và thiếu idempotency. Kiểm commit state, outbox/external effect và retry policy.

**F — LLM tool đề xuất query tốn kém vì nội dung tài liệu.**

*Phân tích:* Prompt injection chỉ có thể thành công về mặt tác động nếu executor cho phép. Tool policy phải giới hạn action/resource/query shape và server-owned timeout/quota.

**G — Đội tăng query timeout từ 3 lên 30 giây, error rate giảm nhưng throughput giảm.**

*Phân tích:* Timeout dài làm giữ connection lâu hơn, tăng backlog. Xem capacity, query plans, CPU/locks, concurrency và user SLO, không chỉ error count.

**H — Ứng dụng loại mọi dấu nháy trong search term để chống query timeout do injection.**

*Phân tích:* Chặn dữ liệu hợp lệ không sửa query concatenation hay query complexity. Dùng bound values, typed query structure và resource limits.

## 49. Những anti-pattern trong thiết kế timeout

| Anti-pattern | Vì sao sai | Cách thay |
| --- | --- | --- |
| Chỉ đặt gateway timeout | DB vẫn có thể chạy | DB-side statement timeout + cancellation |
| `Promise.race` với timer | Ngừng đợi, không nhất thiết dừng work | Driver cancel + server budget |
| Cho client chọn timeout rất lớn | Caller tự mở rộng tài nguyên | Server-owned per-operation policy |
| Cùng timeout cho mọi workload | Interactive và batch có nhu cầu khác | Separate operation/job budgets |
| Retry mọi lỗi timeout | Multiplication, duplicate effects | Bounded retries + idempotency |
| `LIMIT 100` là đủ | Query vẫn có thể scan/sort rộng | Query complexity/index + timeout |
| `maxTimeMS` sửa operator injection | JSON vẫn chọn query grammar | Typed/allowlisted filters |
| Prepared SQL là đủ chống DoS | Valid queries vẫn có thể đắt | Quotas, plans, concurrency, budgets |
| Session `SET` không reset | Config rò giữa requests | Transaction-local/role defaults |
| Trả connection hỏng vào pool | Lỗi request sau, resource leak | Correct rollback/destroy lifecycle |
| Đóng TCP rồi cho rằng query đã rollback | Outcome có thể unknown | Reconcile + DB telemetry |
| Đặt timeout cao để hết cảnh báo | Tăng saturation và tail latency | Tìm root cause, capacity |
| Logs raw SQL/params khi timeout | Data/secret leakage | Safe query shape IDs |
| Hủy toàn bộ DB sessions khi lỗi | Có thể làm mất data/availability | Scoped approved incident response |
| Dùng production để fuzz timeout | Gây ảnh hưởng và phá dữ liệu | Synthetic isolated tests |

## 50. Checklist review và triển khai query timeout

- [ ] Đã nhận diện source, query grammar, interpreter và scope quyền liên quan.
- [ ] Không cho untrusted input làm SQL/NoSQL/search DSL source.
- [ ] SQL/NoSQL queries dùng bound values hoặc typed/allowlisted structures.
- [ ] Query có tenant/owner/ACL scope từ verified principal, không body raw.
- [ ] Có per-operation timeout policy do server quản lý.
- [ ] Đã xác minh đơn vị timeout, `0`/`null` semantics và giới hạn.
- [ ] Có deadline end-to-end và remaining budget propagation khi nhiều hops.
- [ ] Pool acquisition, statement, lock, network và transaction timeouts được phân biệt.
- [ ] Timeout được enforce **trên backend/query engine** khi khả năng hỗ trợ cho phép.
- [ ] Client abort được propagate tới driver/backend nếu API hỗ trợ.
- [ ] Không nhầm `Promise.race`/HTTP timeout với server query cancellation.
- [ ] Với PostgreSQL, `SET LOCAL`/role defaults và pooler semantics được kiểm.
- [ ] Với PostgreSQL, lỗi transaction sau timeout được rollback/destroy đúng.
- [ ] Với MySQL, xác định `max_execution_time` áp trên statement nào.
- [ ] Với MongoDB, xác định `maxTimeMS` ở operation/cursor/getMore nào.
- [ ] ORM adapter thực sự dịch timeout config sang driver/DB, không chỉ nhận option.
- [ ] GraphQL có depth/cost/pagination limits và resolver deadlines.
- [ ] Search/analytics có bounded DSL, index/aggregation limits và timeout.
- [ ] Background jobs có deadline/TTL, bounded worker pool và cancel semantics.
- [ ] Connection pools/queues/concurrency limits có budget hợp lý.
- [ ] Retry policies không reset tổng deadline, không retry writes mù.
- [ ] Write operations có transaction/idempotency/reconciliation khi outcome unknown.
- [ ] NoSQL/template/OS/LLM tools có server-owned capability/time/resource limits riêng.
- [ ] Public errors không lộ raw SQL/params/stack/secrets.
- [ ] Metrics theo allowlisted queryShapeId, operation, error category và durations.
- [ ] Đã test cancellation, lock wait, pool exhaustion trong môi trường cô lập.
- [ ] Unit tests chứng minh server không nhận timeout tăng từ client.
- [ ] Integration DB tests chứng minh thực sự cancel query và cleanup pool.
- [ ] Cross-tenant tests không trả dữ liệu ngoài quyền dù query timeout/partial results.
- [ ] Negative tests kiểm zero unauthorized side effects và safe rollback.
- [ ] Tracing/correlation phân biệt client timeout với backend cancellation.
- [ ] Incident runbook có hướng containment, query inspection và rollback/forward fix.
- [ ] Sau deploy, observability theo dõi p95/p99, pool waiters, active queries, lock waits và retries.

## 51. Ghi nhớ

- **Query timeout là giới hạn ngân sách thực thi, không phải biện pháp sửa SQL/NoSQL injection.** Sửa query shape/parameter binding/authz trước; dùng timeout để giảm DoS/resource exhaustion.
- **Phải biết timeout thuộc tầng nào.** Client, gateway, pool, network, lock, statement và transaction có semantics khác nhau.
- **Hết thời gian chờ không đồng nghĩa query đã dừng.** Cancellation requested, acknowledged và outcome confirmed là các trạng thái khác nhau.
- **Budget phải được truyền xuyên suốt.** Không reset toàn bộ thời gian ở mỗi hop và không cho caller/model tự chọn mức quá cao.
- **Database-specific behavior quan trọng:** PostgreSQL `statement_timeout`/`SET LOCAL`, MySQL `max_execution_time` hạn chế phạm vi, MongoDB `maxTimeMS` có semantics theo operation/driver.
- **Write timeouts có thể để lại outcome chưa chắc chắn.** Transaction rollback, idempotency, state reconciliation và outbox có thể cần thiết.
- **Queries hợp lệ vẫn có thể đắt.** Kết hợp timeouts với pagination, query complexity, indexes, concurrency, rate limiting, load shedding và pool health.
- **Quan sát đúng mới xử lý đúng:** pool wait, lock wait, active query, retries, DB CPU/IO và cancellation receipts bên cạnh HTTP status.
- **Kiểm thử trên backend thật trong môi trường cô lập** để chứng minh timeout được enforce và pool/transaction cleanup đúng, không chỉ unit test timer.
- Một kiến trúc bền vững kết hợp **typed query construction + verified authorization + backend-enforced deadlines + cancellation/cleanup + bounded concurrency + idempotent recovery + safe telemetry**.




