# Che câu lệnh SQL, tham số và giới hạn dữ liệu truy vấn

Đội vận hành cần biết query nào gây tải, service nào gọi nó và thời gian xử lý thay đổi ra sao. Phần lớn câu hỏi đó có thể được trả lời bằng cấu trúc SQL và số liệu hiệu năng, không cần giữ nguyên giá trị khách hàng gửi vào. Thiết kế thu thập tốt bắt đầu từ câu hỏi cần giải quyết rồi chọn dữ liệu đủ để trả lời.

Bài này hướng dẫn kiểm soát SQL trong Datadog Database Monitoring (DBM), đồng thời kiểm tra các đường dữ liệu liên quan như APM và logs. Ví dụ cấu hình tập trung vào PostgreSQL; các ví dụ SQL và marker đều là dữ liệu tổng hợp. Kết quả mong muốn là một phạm vi thu thập rõ ràng, có bằng chứng về dữ liệu đã che và những dữ liệu còn được giữ lại.

## 1. Viết hợp đồng dữ liệu trước khi đổi cấu hình

Giả sử `orders-api` có nhiều request chậm. Bạn muốn xác định nhóm query gây phần lớn thời gian database và xem có bất thường ở một phiên thực thi hay không. Hợp đồng ban đầu có thể là:

```text
Mục đích: tìm nhóm SQL gây tải và điều tra wait/latency.
Nguồn: một PostgreSQL instance lab được xác định trước.
Giữ: cấu trúc query đã che, counters, duration, wait và tên service ổn định.
Không thu thêm: bản raw có literal values; không log input của người dùng.
Ngữ cảnh tùy chọn: APM correlation từ tracer được hỗ trợ.
Phải kiểm chứng riêng: SQL comments, tên đối tượng, logs và error details.
```

“Không thu thêm bản raw” khác với “không có SQL text”. SQL đã che vẫn thể hiện loại thao tác, bảng, cột hoặc cấu trúc join. Nếu ngay cả cấu trúc này cũng nằm ngoài phạm vi được gửi, cần giới hạn nguồn hoặc tính năng thu thập tương ứng.

Đừng chọn chính sách chỉ bằng câu “mask tất cả”. Hãy ghi cụ thể từng lớp:

| Lớp dữ liệu | Ví dụ | Quyết định cần có |
|---|---|---|
| Giá trị trong query | Số ID, chuỗi tìm kiếm, nội dung JSON | Có được giữ giá trị thật không? |
| Cấu trúc SQL | `SELECT`, phép join, điều kiện và placeholder | Cần đến mức nào để điều tra? |
| Danh tính đối tượng | Database, schema, bảng, cột, alias | Tên có chứa thông tin cần giữ kín không? |
| Metadata ứng dụng | Service, environment và SQL comments | Trường nào thực sự cần truyền? |
| Dữ liệu thực thi | Duration, wait, plan và lỗi | Collector nào tạo và giữ dữ liệu này? |
| Kết quả nghiệp vụ | Dữ liệu trả về từ bảng ứng dụng | Có custom collector nào đang chuyển nó thành telemetry? |

Quyết định này cũng giúp giới hạn chi phí: không mở hàng nghìn relation metrics hoặc thêm tag theo từng khách hàng nếu câu hỏi chỉ cần xu hướng của một nhóm query.

## 2. Theo dõi từng đường dữ liệu độc lập

Cùng một lần chạy SQL có thể tạo nhiều dấu vết:

```mermaid
flowchart LR
    A[Ứng dụng và driver] --> D[(Database)]
    A --> T[APM spans và lỗi]
    A --> L[Logs ứng dụng]
    D --> S[Statistics và query activity]
    D --> G[Database logs]
    S --> B[Agent DBM]
    B --> DD[Datadog]
    T --> DD
    L --> DD
    G --> DD
```

DBM đọc thống kê và hoạt động database. APM quan sát phía ứng dụng. Logs có chính sách ghi và tuyến gửi riêng. Custom queries có thể đưa kết quả SQL thành giá trị metric hoặc tag. Mỗi đường cần được đánh giá đúng nơi phát sinh và nơi xử lý.

| Đường kiểm tra | Dữ liệu có thể chứa SQL hoặc giá trị | Nơi thường cần điều chỉnh |
|---|---|---|
| Query metrics | Normalized statement và metadata | Database integration |
| Query activity, samples | Statement, ngữ cảnh phiên và thuộc tính event | Database integration |
| Explain plans | Biểu thức, định danh và statement liên quan | Engine và collector plan |
| Database span | Resource, tags và error details | SDK/Agent APM |
| Application log | SQL do ORM, logger hoặc code tự in | Ứng dụng và log collector |
| Database log | Statement, bind values hoặc lỗi theo cấu hình server | DBA/cloud logs và collector |
| Custom metric | Giá trị query và các cột được dùng làm tag | Định nghĩa custom query |

Một log processing rule không thay đổi dữ liệu trong DBM query event. Một cấu hình obfuscation của DBM cũng không sửa nội dung mà ORM đang ghi vào stdout. Khi phát hiện marker chưa được che, xác định đúng đường trước khi thay đổi.

Không giới hạn việc kiểm tra ở một màn hình. Một statement có thể đã được che ở Query Metrics nhưng vẫn có bản raw ở tính năng khác được bật có chủ đích. Một APM resource đã che cũng không chứng minh các custom span tags không chứa input.

## 3. Hiểu chính xác obfuscation, normalization và binding

### Obfuscation loại giá trị khỏi biểu diễn quan sát

Ví dụ minh họa:

```sql
SELECT state FROM lab_orders
WHERE account_id = 73129 AND note = 'LAB_VALUE_A17';
```

Có thể được biểu diễn theo hình dạng:

```sql
SELECT state FROM lab_orders
WHERE account_id = ? AND note = ?;
```

Placeholder trong ví dụ chỉ mô tả ý nghĩa; cách hiển thị cụ thể phụ thuộc engine và bộ chuẩn hóa. DBM mặc định xử lý SQL text và plans trong Agent trước khi gửi, đồng thời có lựa chọn riêng để thu bản với giá trị thật trên integration được hỗ trợ. [Query parameter capture](https://docs.datadoghq.com/database_monitoring/guide/parameterized_queries/).

### Normalization phục vụ việc nhóm query

Hai query khác giá trị có thể trở thành một nhóm để so sánh số lần thực thi và thời gian. Query signature nhận diện hình dạng đã chuẩn hóa; nó không phải ID của một lần chạy hay của một người dùng.

Nếu thay đổi quy tắc chuẩn hóa, hãy kiểm tra query groups, monitors hoặc bộ lọc đang dựa vào SQL text. Một thay đổi hình dạng không nhất thiết là workload thực tế đã đổi.

### Parameter binding phục vụ việc thực thi đúng qua driver

Ví dụ Psycopg:

```python
cursor.execute(
    "SELECT state FROM lab_orders WHERE account_id = %s",
    (73129,),
)
```

Giá trị được truyền riêng cho API driver; không nối input bằng f-string hoặc toán tử chuỗi. Driver vẫn phải gửi thông tin cần thiết để database thực thi. Binding không phải cơ chế che giá trị trên mọi log và telemetry. [Psycopg parameter binding](https://www.psycopg.org/docs/usage.html#passing-parameters-to-sql-queries).

Cần phân biệt ba hiện tượng: driver dùng bind, database view chỉ hiển thị placeholder của prepared statement, hoặc Agent đã nhận giá trị rồi che nó. Chỉ nhìn dấu placeholder trong giao diện chưa chứng minh hiện tượng nào đã xảy ra.

## 4. Tên đối tượng và comments là dữ liệu riêng

Phân tích câu SQL tổng hợp sau:

```sql
/*workload='orders_lab',phase='baseline'*/
SELECT note AS lab_note
FROM lab_customer_73129
WHERE account_id = 84261;
```

`84261` là numeric literal; `lab_customer_73129` là một identifier có chứa chữ số. Tên cột và alias cũng là identifiers. Comment là một phần khác với điều kiện lọc.

DBM không che tên database/schema/bảng/cột theo cùng cách với bind parameters. Query comments có thể được thu mà không đi qua cùng bước che giá trị; database logs cũng có thể chứa full statement. [DBM sensitive information](https://docs.datadoghq.com/database_monitoring/data_collected/#sensitive-information).

Do đó, tên bảng theo từng email hoặc comment chứa token vẫn cần xử lý ngay ở thiết kế ứng dụng. Đổi literal thành placeholder không bảo vệ những vị trí đó. Tên ổn định theo loại dữ liệu thường vừa dễ vận hành vừa giảm số hình dạng query.

Không coi hash của query là phương pháp ẩn danh mọi ý nghĩa. Hash phục vụ nhận diện hoặc nhóm theo thiết kế của công cụ; các trường khác trong event vẫn có thể giữ SQL hoặc metadata. Kiểm tra cả bản ghi thay vì chỉ một trường hash.

## 5. Một cấu hình PostgreSQL có chủ đích

Ví dụ dưới đây minh họa instance DBM không thu bản raw qua tùy chọn tương ứng. Cấu hình vẫn giữ dữ liệu đã che phục vụ điều tra và giữ comments để hỗ trợ APM correlation khi được dùng đúng.

```yaml
init_config:
instances:
  - host: "<DATABASE_INSTANCE_HOST>"
    port: 5432
    dbname: postgres
    username: datadog
    password: "ENC[lab_database_monitor_password]"
    dbm: true
    collect_raw_query_statement:
      enabled: false
    obfuscator_options:
      obfuscation_mode: obfuscate_and_normalize
      collect_metadata: true
      collect_comments: true
    tags:
      - env:lab
      - service:orders-db
```

Đây là phần minh họa chính sách dữ liệu, chưa gồm toàn bộ cấu hình TLS, quyền SQL, extension hoặc backend secrets. Dùng hướng dẫn phù hợp với phiên bản engine/check đang triển khai. `ENC[...]` chỉ hoạt động khi Agent đã có backend lấy secret tương ứng.

Các tùy chọn `obfuscator_options` điều khiển xử lý SQL. Chẳng hạn `replace_digits` nhắm tới chữ số trong identifiers và `collect_comments` điều khiển metadata comments; chúng không phải bộ phân loại mọi thông tin nhạy cảm. Cấu hình mẫu Postgres cũng ghi rõ collection comments cần thiết cho correlation DBM samples với APM traces. [Postgres integration configuration](https://github.com/DataDog/integrations-core/blob/master/postgres/datadog_checks/postgres/data/conf.yaml.example).

Nếu hợp đồng yêu cầu không thu metadata comments, đánh giá việc tắt chúng trong đúng phiên bản và chấp nhận mất khả năng liên kết dựa trên comments. Cần kiểm chứng cả phần statement lẫn metadata sau thay đổi; không diễn giải một công tắc metadata là cam kết xóa mọi comment khỏi mọi đường SQL.

## 6. Raw query capture và quyền xem là hai quyết định

Khi bật tính năng thu giá trị thật, một statement hoặc plan có thể được ingest bên cạnh dữ liệu phục vụ quan sát khác. Trước khi cân nhắc thay đổi này, ghi rõ:

1. Câu hỏi hiệu năng nào chưa trả lời được bằng query đã che?
2. Engine, driver, cách thực thi và phiên bản nào hỗ trợ dữ liệu cần lấy?
3. Phạm vi instance/workload và thời gian thu là gì?
4. Ai cần xem dữ liệu, bằng vai trò nào?
5. Sau khi kết thúc, cấu hình nào cần khôi phục và dữ liệu đã thu còn ở đâu?

Ví dụ, skew của một tham số có thể ảnh hưởng lựa chọn plan. Bạn có thể thử lại bằng dữ liệu lab có phân bố đại diện trước khi cân nhắc thu giá trị thật từ workload đang vận hành. Nếu không cần giá trị cụ thể, giữ cấu hình không thu raw.

Ở PostgreSQL và SQL Server, tùy chọn `collect_raw_query_statement.enabled` có ý nghĩa riêng theo integration. SQL Server còn có các nguồn Extended Events; không bật mọi session chỉ để tìm một parameter. Việc thu query completions/errors cần cấu hình engine và collector phù hợp. [SQL Server Extended Events collection](https://docs.datadoghq.com/database_monitoring/guide/sql_extended_events/).

### Quyền chỉ đọc vẫn có thể cho xem giá trị thật

Trong Datadog, quyền xem parameterized queries là `dbm_parameterized_queries_read`, tách khỏi quyền xem DBM nói chung. Kiểm tra roles hiệu lực thay vì suy ra từ tên vai trò “Read Only”. [Datadog DBM permissions](https://docs.datadoghq.com/account_management/rbac/permissions/#database-monitoring).

Một người không nhìn thấy raw values có thể là vì không có quyền xem, không phải vì Agent chưa thu chúng. Ngược lại, cấp thêm quyền xem không làm phát sinh dữ liệu mà collector chưa từng thu. Vì vậy kiểm tra thu thập và kiểm tra quyền hiển thị cần bằng chứng riêng.

Nếu chỉ cần xem latency, query group hoặc wait, không cấp quyền đọc raw để giải quyết tiện ích giao diện. Xác định quyền theo trách nhiệm và kiểm chứng bằng một tài khoản đại diện của nhóm người dùng dự kiến.

## 7. Giới hạn dữ liệu truy vấn có nhiều trục

Che nội dung là một trục; số nguồn và lượng dữ liệu thu là các trục khác.

| Trục giới hạn | Ví dụ quyết định | Tác động cần theo dõi |
|---|---|---|
| Nguồn | Instance/database nào thuộc phạm vi? | Có thu nhầm môi trường hoặc tenant không? |
| Loại dữ liệu | Query metrics, activity, explain plans, schema | Có còn đủ bằng chứng cho câu hỏi vận hành không? |
| Metadata | Comments, identifiers, service context | Có mất correlation hoặc dữ liệu phục vụ nhóm không? |
| Lượng event | Tần suất, sampling và row limits | Outlier hoặc query hiếm có còn cơ hội được thấy không? |
| Độ dài | SQL text được nguồn giữ tối đa bao nhiêu? | Query bị cắt có làm mất cấu trúc không? |
| Truy cập/lưu giữ | Vai trò xem và vòng đời dữ liệu | Có đúng phạm vi sử dụng đã chọn không? |

Không dùng filter tìm kiếm ở UI như một biện pháp ngăn thu thập. Việc thêm `env:lab` vào ô search chỉ chọn dữ liệu bạn đang xem; nó không dừng collector khác đang ingest production.

Nếu chọn chỉ giữ query metrics, kiểm tra khả năng tắt activity và plan collection riêng của integration. Với Postgres check, `query_samples` liên quan explain plans, còn `query_activity` liên quan in-flight samples. Tắt một nhánh không tự tắt nhánh còn lại. Hãy giữ danh sách tính năng thực tế, không suy luận từ tên chung “samples”.

Với nhiều logical databases, xem từng filter theo collector. `dbname` là database kết nối, không tự là một rào chắn che mọi workload khác của server. Autodiscovery, schema collection và statistics có scope riêng. Quyền SQL, bộ lọc thu thập và bộ lọc UI là ba lớp khác nhau.

### Sampling và top queries không phải chính sách che

Query Metrics tập trung vào nhóm normalized query theo workload; Query Samples là quan sát có chọn lọc. Một event được chọn vẫn có thể chứa trường ngoài phạm vi nếu cấu hình xử lý nội dung chưa đúng. Một marker không xuất hiện có thể đơn giản vì event chưa được thu. [DBM data collection and sampling](https://docs.datadoghq.com/database_monitoring/data_collected/#which-queries-are-tracked).

Dùng sampling để quản lý lượng và cơ hội quan sát, không để thay thế kiểm soát nội dung. Khi đánh giá khả năng phát hiện lỗi hiếm, ghi lại phần giới hạn mà sampling tạo ra.

### Cắt SQL không thay thế obfuscation

Trong PostgreSQL, `track_activity_query_size` giới hạn phần SQL được giữ trong activity; giá trị không kèm đơn vị được hiểu theo bytes và tham số được đặt khi server khởi động. Tăng nó cần đánh giá tài nguyên và triển khai phù hợp. [PostgreSQL runtime statistics](https://www.postgresql.org/docs/18/runtime-config-statistics.html).

Một secret nằm ở đầu câu query vẫn còn khi cắt phần cuối. Ngược lại, cắt mất phần `WHERE` có thể làm query khó phân loại. Chọn độ dài đủ cho mục tiêu quan sát, sau đó kiểm chứng obfuscation trên dữ liệu được nguồn giữ; đừng dùng SQL bị cắt làm bằng chứng dữ liệu đã an toàn.

## 8. Giữ APM correlation mà không đưa nghiệp vụ vào comments

APM–DBM correlation có thể truyền metadata từ tracer qua SQL comments hoặc cơ chế tương ứng của engine. Những trường này phục vụ liên kết service hoặc lần thực thi, không cần chứa payload nghiệp vụ. Cách truyền và mode hỗ trợ phụ thuộc runtime/driver. [Correlate DBM and traces](https://docs.datadoghq.com/database_monitoring/connect_dbm_and_apm/).

Dùng danh tính ổn định như `orders-api` và `lab`, không đặt email người dùng thành service name. Không tự thêm `password`, `customer_name` hoặc toàn bộ request JSON vào comment để tiện tìm kiếm.

Đối với custom comments, dùng tập giá trị có giới hạn, ví dụ loại tác vụ `batch_reconcile`. Phân biệt một tag workload được cho phép với một ID phát sinh cho mỗi request. Việc tự tạo một tag không đồng nghĩa hệ thống đã xác thực nguồn của tag đó.

Nếu cần tắt thu comments theo chính sách, kiểm tra lại liên kết sample–trace và báo rõ giới hạn đã chấp nhận. Nếu correlation là yêu cầu bắt buộc, xử lý nguồn tạo comment không phù hợp thay vì bật lại mọi comment mà không kiểm chứng.

APM còn có resource names, error details và custom tags. Cấu hình obfuscation của Agent APM có quy tắc riêng cho SQL resources; nó không tự che một trường do code tùy ý đặt tên và chứa raw query. [APM data security](https://docs.datadoghq.com/tracing/configure_data_security/).

## 9. Logs phải có chính sách riêng ở nguồn và collector

Trước hết xem ứng dụng/database có cần ghi statement hoặc parameters không. Với log phục vụ vận hành thông thường, có thể chỉ ghi operation ổn định, outcome, duration và mã lỗi phù hợp, rồi dùng trace ID để điều tra tiếp.

Ví dụ một log lab không cần giá trị truy vấn:

```json
{
  "stage": "database_operation_completed",
  "operation": "lookup_order",
  "outcome": "success",
  "duration_ms": 18
}
```

Tránh in DSN, query đã render, cursor debug output hoặc exception chứa input mà chưa xem nội dung. Một câu SQL được binding đúng vẫn có thể bị ORM ghi kèm parameters khi bật debug logging.

Nếu cần một lớp che ở Agent log collector, có thể dùng `mask_sequences` cho một mẫu đã hiểu. Ví dụ sau chỉ kiểm chứng một marker tổng hợp, không phải bộ quy tắc che mọi SQL:

```yaml
logs:
  - type: file
    path: "<LAB_LOG_FILE>"
    service: sql-privacy-lab
    source: postgresql
    log_processing_rules:
      - type: mask_sequences
        name: mask_lab_marker
        pattern: 'LAB_LOG_SECRET_[A-Z0-9]+'
        replace_placeholder: '[LAB_REDACTED]'
```

Rule này thay chuỗi khớp trong log do source đó thu. Quy tắc dùng cú pháp regex được Agent hỗ trợ, và encoding/escaping phải đúng với hình thức YAML, JSON label hoặc annotation đang dùng. [Agent log scrubbing](https://docs.datadoghq.com/agent/logs/advanced_log_collection/#scrub-sensitive-data-from-your-logs).

Nó không sửa file log đã tồn tại ở database, không tác động collector đi đường khác và không thay đổi DBM event. Nếu có nhiều processing rules, kiểm tra thứ tự và hiệu lực thực tế. Regex ghép nhanh cho toàn bộ SQL có thể bỏ sót chuỗi escape, multiline, JSON hoặc che mất thông tin lỗi quan trọng.

Một control tốt có cả trường hợp phải che và trường hợp phải giữ: marker `LAB_LOG_SECRET_A17` cần biến mất, trong khi `stage=probe_completed` vẫn còn để chứng minh collector không đơn giản bỏ cả log.

## 10. Lab: dùng marker tổng hợp để kiểm chứng

Chuẩn bị một PostgreSQL lab đã có DBM hoạt động. Nếu APM hoặc database logs nằm trong phạm vi thử, chúng cũng phải có positive control chứng minh đường thu đang chạy. Không cần bật raw capture để kiểm tra chính sách mặc định.

Đặt ba marker khác nhau:

| Marker tổng hợp | Vị trí | Câu hỏi kiểm chứng |
|---|---|---|
| `LAB_LITERAL_A17` | Giá trị của biểu thức SQL | Giá trị có bị loại khỏi biểu diễn đã che không? |
| `LAB_COMMENT_B17` | SQL comment được chủ động tạo trong lab | Comment hoặc propagated metadata còn được giữ ở đâu? |
| `lab_identifier_c17` | Alias của cột | Identifier có được xử lý như literal không? |

Tất cả đều là chuỗi vô hại phục vụ bài học. Không thay marker bằng secret hoặc dữ liệu thật để “thử cho chắc”.

### Tạo workload giới hạn

Ví dụ dưới đây dùng Psycopg 2, DSN được cấp từ cơ chế secret của lab. Query chỉ tạo thời gian chờ và một giá trị tổng hợp; không tạo hoặc thay đổi bảng.

```python
# lab_sql_data.py
import json
import os
import time

import psycopg2

SQL = """
/*workload='LAB_COMMENT_B17'*/
SELECT pg_sleep(%s), %s::text AS lab_identifier_c17
"""


def main():
    conn = psycopg2.connect(
        os.environ["LAB_PG_DSN"],
        application_name="sql-data-lab",
        connect_timeout=5,
        options="-c statement_timeout=2000",
    )
    conn.autocommit = True
    try:
        with conn.cursor() as cursor:
            for attempt in range(30):
                cursor.execute(SQL, (0.6, "LAB_LITERAL_A17"))
                cursor.fetchone()
                print(json.dumps({
                    "stage": "lab_query_completed",
                    "attempt": attempt,
                }))
                time.sleep(0.2)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
```

Đóng gói dependency theo môi trường lab, cấp `LAB_PG_DSN` mà không commit giá trị vào source, rồi chạy entry point theo cách của bạn. Nếu kiểm tra APM, khởi động qua đường instrumentation đã được hỗ trợ, chẳng hạn `ddtrace-run python lab_sql_data.py` với SDK phù hợp.

Không in `SQL`, DSN, kết quả query hoặc raw exception parameters vào log. Marker hoàn tất chỉ là positive control ở ứng dụng; DBM vẫn cần bằng chứng riêng về event đã được thu.

Thời gian chờ giúp query có cơ hội xuất hiện trong activity sampling, nhưng một vòng chạy không bảo đảm mọi lần thực thi có sample. Chỉ chạy trên lab, giữ số lần thử hữu hạn và xác nhận collector trước khi tăng thêm một đợt nhỏ.

### Xác nhận nguồn trước khi tìm marker

Ghi thời gian chạy, instance, logical database, user workload, application name và phiên bản Agent/check. Trong Query Samples, tìm event đúng nguồn và thời điểm bằng các trường hiện có. Sau đó mới kiểm tra nội dung và metadata của event đó.

Nếu database view hoặc protocol chỉ cung cấp placeholder từ đầu, ghi nhận giới hạn kiểm thử: chưa chứng minh Agent đã nhận rồi che literal. Để kiểm tra một lớp obfuscation cụ thể, cần biết đầu vào của lớp đó trong lab có giá trị cần thử, thay vì suy luận từ màn hình cuối cùng.

### Kiểm tra theo ma trận đường dữ liệu

| Nơi xem | Kết quả mong đợi theo hợp đồng mẫu | Bằng chứng cần lưu |
|---|---|---|
| Query Metrics | Cấu trúc query phù hợp, giá trị literal không được dùng làm nhóm riêng | Query signature/hình dạng và scope |
| DBM sample/activity | Biểu diễn đã che không chứa literal marker | Sample đúng nguồn, thời gian và trường đã kiểm tra |
| Raw view nếu tồn tại | Không có bản raw mới do tính năng capture đang tắt | Cấu hình hiệu lực và cách kiểm tra quyền xem |
| Comments/propagated tags | Chỉ metadata được cho phép xuất hiện | Trường thực tế giữ marker comment hoặc kết quả sau khi giới hạn |
| APM database span | Resource phù hợp chính sách; kiểm tra cả tags/errors | Trace/span và các trường được kiểm tra |
| Logs | Không có SQL/parameters ngoài kế hoạch | Log marker hoàn tất và kiểm tra nguồn liên quan |

Alias có thể còn hiện theo chính sách giữ identifiers. Kết quả đó không phải lỗi che literal; nó cho thấy vì sao bạn phải phân loại tên đối tượng riêng. Comment marker còn hiện cũng cần được so với quyết định metadata đã chọn, không tự gọi là rò rỉ hoặc tự xem là an toàn.

Không dùng kết quả query trả về ở console làm bằng chứng DBM đã thu row data. Phân biệt output ứng dụng, statement được quan sát và dữ liệu mà custom collector thực sự gửi.

## 11. Chứng minh dữ liệu vắng mặt đúng cách

“Search không ra marker” là một dấu hiệu cần giải thích, chưa phải kết luận hoàn chỉnh. Trước hết loại trừ các nguyên nhân sau:

- Event chưa được sample hoặc chưa tới backend.
- Bạn đang lọc nhầm instance, database, environment hoặc thời gian.
- Query text đã bị cắt trước vị trí marker.
- Tài khoản đang xem không có quyền đọc loại dữ liệu đó.
- Marker chỉ nằm trong trường chưa được tìm kiếm theo cách đã dùng.
- Driver hoặc nguồn database chưa từng hiển thị literal cho collector.

Dùng positive control trong cùng đường thu: xác nhận một event của workload lab có mặt và xem những trường được phép giữ. Sau đó kiểm tra marker ở đúng vị trí cần che. Nếu không có sample, báo “chưa đủ bằng chứng về sample” thay vì “đã che thành công”.

Một kết luận đủ cụ thể có thể là:

```text
Trong đợt thử T, sample S của instance I đã có mặt.
Statement đã che không chứa LAB_LITERAL_A17.
Alias lab_identifier_c17 còn hiện theo cấu hình identifiers.
Comment workload chỉ được giữ trong phạm vi metadata đã chọn.
Chưa kiểm chứng database logs vì tuyến thu logs chưa bật trong lab.
```

Kết luận này chỉ có hiệu lực với đường, phiên bản và cấu hình đã thử. Khi nâng Agent/check, đổi driver, bật Extended Events hoặc thêm collector mới, chạy lại probe tương ứng.

### So sánh trước và sau mà không bật dữ liệu thật

Nếu thử chính sách comments, thay đúng một cấu hình của lab, áp dụng/restart theo cơ chế triển khai rồi chạy workload ở cửa sổ thời gian mới. So sánh dữ liệu mới, không dùng sample đã thu trước thay đổi làm kết quả của chính sách sau.

Nếu cần minh họa raw capture, dùng instance lab riêng và marker vô hại. Ghi nhận rõ tính năng nào được bật tạm thời, giới hạn hỗ trợ và bước tắt lại. Không cần thay đổi database/driver sang cách thực thi kém phù hợp chỉ để buộc UI hiện đủ giá trị.

## 12. Giới hạn dữ liệu mà vẫn giữ khả năng điều tra

Khi literal đã được che, bạn vẫn có thể điều tra bằng:

- Query signature và cấu trúc SQL.
- Số lần thực thi, tổng thời gian, latency và wait.
- Instance, database và user workload phù hợp phạm vi.
- Service/version và trace context được hỗ trợ.
- Loại tác vụ hoặc outcome có tập giá trị hữu hạn.

Với skew theo tham số, có thể tạo các nhóm tổng hợp có ý nghĩa như kích thước batch hoặc loại đường xử lý ngay trong telemetry ứng dụng. Chỉ chọn nhóm khi nó thực sự cần cho câu hỏi vận hành; không biến ID của từng người dùng thành tag thay thế.

Một query signature nhận diện normalized query, không phải một lần thực thi. Số query samples không phải tổng số SQL đã chạy. Dùng Query Metrics để đọc xu hướng và scope nguồn phù hợp; nếu lọc một query group, ưu tiên signature thay cho SQL text dài hoặc bị rút gọn. [Exploring Query Metrics](https://docs.datadoghq.com/database_monitoring/query_metrics/).

Giảm lượng dữ liệu theo mục tiêu: chọn instance cần theo dõi, giới hạn relations/schema khi phù hợp và đánh giá collector bổ sung trước khi bật. Theo dõi số connections, thời gian thu và volume sau thay đổi. Không dùng khoảng trống do sampling để suy ra workload đã biến mất.

## 13. Khi phát hiện dữ liệu ngoài phạm vi

Trước tiên xác định trường, nguồn và cửa sổ thời gian đã bị ảnh hưởng. Không sao chép nguyên giá trị vào ticket, screenshot hoặc bản báo cáo để mô tả sự cố; dùng loại dữ liệu và một marker đại diện.

Tùy đường dữ liệu, hành động có thể là dừng ghi raw parameters ở ứng dụng, tắt raw capture của instance, sửa collector logs, bỏ custom tag chứa input hoặc ngừng thu nguồn chưa được phép. Chọn điểm kiểm soát gần nơi phát sinh nhất có thể và kiểm chứng đường còn lại.

Sau thay đổi, chạy lại một probe tổng hợp để xác nhận dữ liệu mới phù hợp. Cấu hình đã sửa không tự xóa dữ liệu đã ingest hoặc các bản xuất có sẵn; xử lý phần lịch sử qua cơ chế và quy trình dữ liệu thực tế của tổ chức. Nếu giá trị là credential thật, xem xét vòng đời credential theo phạm vi đã xác nhận thay vì chỉ che cách hiển thị.

Giữ khả năng chẩn đoán khi khắc phục. Ví dụ bỏ trường parameters nhưng giữ mã lỗi, duration và trace ID thường hữu ích hơn tắt mọi log mà không có nguồn thay thế. Nếu tắt collector làm mất một phần quan sát, ghi rõ khoảng thiếu để người trực không hiểu nhầm thành hệ thống không có lỗi.

## 14. Bàn giao chính sách thu thập SQL

Bản bàn giao cần cho người khác biết dữ liệu đang được thu ra sao, không chỉ chứa một đoạn YAML:

```text
Mục đích vận hành:
Engine / hosting / version:
Agent / database check / SDK / driver:
Instances và logical databases trong phạm vi:
Query metrics / activity / plans / schemas đang bật:
Raw capture: trạng thái và nơi cấu hình:
Obfuscation/normalization: cấu hình hiệu lực:
Comments và identifiers: phần giữ, phần giới hạn:
APM và logs: chủ thể cấu hình từng đường:
Quyền xem parameterized queries:
Probe dương tính đã có:
Marker cần che và kết quả từng đường:
Những đường chưa kiểm chứng:
Tác động tới correlation hoặc chẩn đoán:
Thay đổi tạm thời đã khôi phục:
Người sở hữu và điều kiện phải kiểm tra lại:
```

Kết thúc lab bằng cách dừng workload, khôi phục các tùy chọn thử tạm thời và giữ bằng chứng chỉ có dữ liệu tổng hợp. Bạn đạt mục tiêu khi có thể giải thích dữ liệu nào được che ở đâu, dữ liệu nào vẫn được giữ để điều tra và bằng chứng nào xác nhận phạm vi đó. Một placeholder trên giao diện lúc này là một phần của chuỗi kiểm chứng, thay vì toàn bộ cơ sở cho kết luận.