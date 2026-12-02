# Phát hiện và điều tra API chậm do truy vấn SQL

Bài thực hành này đi từ một API có latency cao tới bằng chứng về truy vấn SQL, rồi kiểm tra một biện pháp cải thiện trên PostgreSQL lab. Bạn dùng Datadog để phát hiện phạm vi ảnh hưởng, chọn trace đại diện, nối logs và đối chiếu dữ liệu database nếu có Database Monitoring.

Kết luận cần là một chuỗi nguyên nhân có thể kiểm chứng: request chậm ở thao tác nào, SQL nào liên quan, database làm công việc gì và thay đổi nào làm giảm công việc ấy mà giữ nguyên kết quả. Không kết luận “database chậm” chỉ vì thấy một span có tên SQL.

Phần SQL chỉ áp dụng cho database thử có dữ liệu tổng hợp. Các lệnh tạo bảng và index là thao tác của bài lab; triển khai schema hoặc index vào hệ thống thật cần kế hoạch thay đổi riêng theo quy trình của đội.

## 1. Kết quả cần đạt

Bạn cần hoàn thành:

- Một API đọc danh sách đơn hàng với danh tính telemetry rõ.
- Bộ dữ liệu PostgreSQL lab và một query có thể đo.
- Biểu đồ hoặc monitor phát hiện latency theo scope.
- Trace chậm cùng phân tích đường xử lý.
- Log liên quan và bằng chứng ở database.
- Execution plan trước/sau.
- Một thay đổi có giả thuyết rõ.
- Kết quả so sánh cùng tải, cùng query semantics.
- Báo cáo có nguyên nhân, bằng chứng và giới hạn.

Nếu có DBM, thêm bằng chứng query metrics/samples và correlation với APM. Nếu chưa có DBM, dùng SQL span và execution plan trực tiếp trên lab; ghi rõ phạm vi kết luận tương ứng.

## 2. Kiến trúc tham chiếu

```text
Load generator
    → orders-api
        → connection pool
        → JDBC/driver
        → PostgreSQL lab

orders-api → SDK/Agent → APM, logs, metrics
PostgreSQL → Agent DBM nếu đã thiết lập → query metrics/samples
```

Danh tính minh họa:

```text
env:lab
service:orders-api
version:0.9.0
team:commerce
Database lab: nguồn riêng có thể nhận diện trong quan sát
Route: GET /customers/{id}/orders
```

Route phải được chuẩn hóa theo framework, không tạo một resource riêng cho mỗi customer ID. Không đưa customer ID thành metric tag hoặc service name.

Giữ version của ứng dụng theo code thực tế. Nếu chỉ thêm index và không đổi code, không tự đổi app version để biểu đồ trông như một deploy mới; ghi mốc schema/index change riêng.

## 3. Điều kiện chuẩn bị

Cần có PostgreSQL lab, ứng dụng được instrument cho HTTP và driver SQL, logs có correlation IDs và quyền đọc các góc nhìn Datadog liên quan.

Ghi phiên bản database, SDK, Agent, driver và connection pool. Xác minh một request nhỏ đã tạo HTTP span và SQL span trước khi bắt đầu điều tra hiệu năng.

Nếu dùng DBM, chọn hướng thiết lập đúng hosting và phiên bản PostgreSQL được hỗ trợ. DBM cần cấu hình/quyền ở database và Agent phù hợp, không tự có chỉ vì đã bật APM. [Setting up Postgres](https://docs.datadoghq.com/database_monitoring/setup_postgres/)

Không thay cấu hình database production để hoàn thành lab. Dùng dữ liệu tổng hợp, credential lab và giới hạn thời gian/tải rõ.

Đồng bộ thời gian đủ cho việc đối chiếu. Ghi cửa sổ UTC cho mỗi lượt đo và nguồn đối chứng ở load generator.

## 4. Tạo dữ liệu tổng hợp có phạm vi

Dùng một database lab mới hoặc namespace riêng đã xác nhận chưa chứa dữ liệu cần giữ. Ví dụ tạo schema và bảng mới:

```sql
CREATE SCHEMA dd_sql_lab;

CREATE TABLE dd_sql_lab.orders (
    id bigint PRIMARY KEY,
    customer_id integer NOT NULL,
    status text NOT NULL,
    created_at timestamptz NOT NULL,
    total_cents integer NOT NULL,
    payload text NOT NULL
);

INSERT INTO dd_sql_lab.orders (
    id, customer_id, status, created_at, total_cents, payload
)
SELECT
    g::bigint,
    1 + (g % 10000),
    CASE WHEN g % 10 = 0 THEN 'pending' ELSE 'completed' END,
    TIMESTAMPTZ '2026-01-01 00:00:00+00' + g * INTERVAL '1 second',
    1000 + (g % 90000),
    repeat('x', 200)
FROM generate_series(1, 500000) AS s(g);

ANALYZE dd_sql_lab.orders;
```

Nếu schema đã tồn tại, dừng để xác định nội dung và chọn namespace thử khác; không xóa hoặc chạy lại INSERT một cách mù quáng.

500.000 dòng chỉ là quy mô minh họa. Điều chỉnh theo tài nguyên lab, ghi số dòng và kích thước thực tế. Tập dữ liệu có quy luật đơn giản, không đại diện phân bố khách hàng production.

Chỉ có primary key theo id trong trạng thái ban đầu. Nó không tự phục vụ hiệu quả mọi query lọc customer/status và lấy các dòng mới nhất.

## 5. Xây endpoint có query và kết quả rõ

Hợp đồng endpoint:

```text
GET /customers/42/orders

Trả tối đa 20 đơn completed mới nhất của customer 42,
sắp xếp created_at giảm dần, rồi id giảm dần để ổn định thứ tự.
```

Query ứng dụng dùng bind parameters:

```sql
SELECT id, customer_id, status, created_at, total_cents
FROM dd_sql_lab.orders
WHERE customer_id = ?
  AND status = ?
ORDER BY created_at DESC, id DESC
LIMIT 20;
```

Dấu ? minh họa JDBC PreparedStatement. Dùng cơ chế bind của driver, không ghép customer ID trực tiếp thành SQL string.

Mã giả:

```text
handle_orders(customer_id):
    validate_customer_id()
    start_or_use_request_span()

    connection = acquire_connection()
    rows = execute_prepared_query(
        customer_id,
        "completed"
    )
    result = map_rows_to_response(rows)

    log_structured(
        event="orders.list.completed",
        returned_rows=count(rows)
    )
    return result
```

Nếu cần đo thời gian chờ connection riêng, dùng instrumentation hoặc span có phạm vi phù hợp. Không đặt nhãn “SQL time” cho toàn bộ handler gồm pool wait, mapping và JSON serialization.

Giữ kết quả trước/sau để xác minh tối ưu không làm mất điều kiện lọc hoặc đổi thứ tự.

## 6. Thiết lập phép đo trước khi tối ưu

Giữ cố định:

- Query semantics và tập tham số thử.
- Kích thước dữ liệu.
- App/database version và tài nguyên.
- Pool size, timeout và cấu hình driver.
- Tốc độ/concurrency và số request.
- Warm-up và cửa sổ ghi kết quả.
- Sampling/indexing đủ để quan sát phạm vi lab.

Bảng đo:

| Lớp | Đại lượng |
| --- | --- |
| Client | Offered rate, throughput thực đạt, lỗi, timeout, latency |
| API | Request volume, latency distribution, error rate |
| Trace | SQL duration, số SQL calls, đoạn chờ hoặc xử lý khác |
| Pool | Active/idle/pending và thời gian acquire nếu có |
| Database | Query duration, executions, wait, CPU/I/O, rows/buffers |
| Telemetry | Freshness, sample coverage và lỗi gửi |

Không thay pool size trong khi thêm index nếu mục đích là đo tác động index. Nếu thay nhiều yếu tố, ghi đó là một biến thể khác, không quy hết kết quả cho SQL.

## 7. Phát traffic lab có giới hạn

Bắt đầu với concurrency thấp và số lượt hữu hạn. Sau warm-up, chạy cửa sổ có độ dài phù hợp để thấy hành vi lặp lại.

Ví dụ một request từ shell có curl:

```shell
curl --max-time 10 "http://localhost:8080/customers/42/orders"
```

Địa chỉ chỉ đúng khi API lab expose như vậy. Load generator thực tế cần ghi timestamp, HTTP status và latency; nó phải đủ năng lực phát tải để không trở thành bottleneck.

Mức tải minh họa có thể bắt đầu từ một request mỗi giây rồi tăng từng bước trong giới hạn tài nguyên. Không tạo hàng nghìn kết nối chỉ để ép database chậm.

Chọn thêm vài customer ID khác có dữ liệu phù hợp. Ghi tập tham số để so sau sửa. Một ID không có dòng có thể có hành vi khác một ID có nhiều dòng.

Nếu query đã nhanh hơn mục tiêu trên lab nhỏ, ghi đúng kết quả. Có thể phân tích plan và tài nguyên hoặc tăng quy mô thử có kiểm soát; không bịa một cảnh báo đã kích hoạt.

## 8. Phát hiện API chậm trong Datadog

Xác nhận scope env:lab, service:orders-api và route/resource thực tế được framework tạo. Xem volume, errors và latency cùng cửa sổ.

APM monitor có thể theo dõi latency như average hoặc p99 theo scope service/resource và cửa sổ cấu hình. Chọn loại metric và đơn vị từ dữ liệu thực nhận, không nhập một tên metric đoán trước. [APM Monitors](https://docs.datadoghq.com/monitors/types/apm/)

Cấu hình dự kiến bằng ngôn ngữ rõ:

```text
Scope: env lab, service orders-api, route danh sách orders
Chỉ báo: latency đã chọn và xác minh
Cửa sổ: phù hợp nhịp traffic thử
Ngưỡng: mục tiêu lab hoặc baseline đã thống nhất
Thiếu dữ liệu: xử lý rõ, không tự coi là latency bằng zero
Owner: commerce
Thông báo: tuyến thử hoặc ghi nhận trạng thái trong lab
Runbook: chọn trace chậm và kiểm tra SQL/queue/wait
```

Ngưỡng cụ thể phụ thuộc baseline và mục tiêu. Một con số ví dụ như 200 ms không phải khuyến nghị cho mọi API.

Với traffic nhỏ, p99 có ít dữ liệu và dễ biến động. Báo số request, average và phân bố phù hợp; không kết luận từ một percentile không đủ mẫu.

## 9. Chọn trace đại diện thay vì chỉ trace chậm nhất

Lấy một vài trace trong cùng đợt:

- Một trace gần mức thông thường.
- Một trace chậm điển hình.
- Một trace rất chậm hoặc timeout nếu thực sự xảy ra.

Giữ cùng route, version và tham số có đặc điểm tương đương khi so.

Trace Explorer phân biệt Live Search của dữ liệu ingested mới với tìm kiếm dữ liệu đã index. Khi không tìm được trace, kiểm tra chế độ, thời gian và sampling trước khi suy nguyên nhân ở SQL. [Trace Explorer](https://docs.datadoghq.com/tracing/trace_explorer/)

Trong trace, ghi:

```text
Trace ID:
Service/version và route:
Thời gian request:
HTTP status:
SQL spans liên quan:
Số lần SQL:
Thời gian từng span:
Các span song song hoặc nested:
Khoảng chưa được giải thích:
```

Một trace đại diện giúp đặt giả thuyết; nhiều trace và số liệu tổng hợp giúp biết vấn đề có lặp lại và tác động rộng hay không.

## 10. Đọc đường xử lý chậm đúng cách

Giả sử một trace có 800 ms tổng, trong đó SQL span kéo dài khoảng 720 ms và phần khác nằm ngoài SQL khoảng 80 ms trên đường đồng bộ.

Điều này cho thấy SQL nằm trên phần lớn đường xử lý của request mẫu. Nó chưa chứng minh 720 ms đều là CPU database: driver, network, chờ phía server hoặc thời gian liên quan khác có thể nằm trong phạm vi đo.

Không cộng mọi duration của spans lồng nhau. Nếu parent chứa child, cộng cả hai sẽ đếm lại thời gian. Với spans song song, tổng duration cũng có thể lớn hơn wall time request.

Hãy hỏi:

- Request chờ SQL hoàn tất hay có công việc khác song song?
- Có một query dài hay nhiều query ngắn?
- SQL span bắt đầu sau một khoảng chờ pool đáng kể không?
- Phần map rows hoặc serialize response có lớn không?
- Có retry hoặc timeout làm nhiều lần gọi không?

Bằng chứng quan trọng là mối quan hệ và thứ tự trên đường xử lý, không chỉ một phần trăm được tính từ duration chưa hiểu rõ.

## 11. Phân biệt các nguyên nhân gần giống nhau

| Dạng vấn đề | Dấu hiệu cần tìm | Hướng xác minh |
| --- | --- | --- |
| Query scan/sort nhiều | Một hoặc vài SQL spans dài | Plan, rows, buffers, workload |
| N+1 | Nhiều SQL spans cùng mẫu trong một request | Đếm query/request và logic ORM |
| Chờ connection pool | Khoảng acquire/pending tăng | Pool telemetry và span acquire phù hợp |
| Lock contention | Query chờ, database có wait/blocker | Session/wait tại DB |
| I/O hoặc CPU saturation | Nhiều query chịu ảnh hưởng, resource tăng | Database/node metrics cùng cửa sổ |
| Network/driver | Client span dài nhưng DB execution khác | Đối chiếu cùng query/instance, network |
| Mapping/serialization | SQL ngắn, app xử lý ngoài SQL dài | Spans/profiles và kích thước response |

Không tự gán khoảng trống trong trace cho pool nếu chưa có đo acquire. Không tự gán mọi wait cho thiếu index.

Bài chính kiểm tra một giả thuyết về đường truy cập/sort cho query cụ thể. Các nhánh khác là đối chứng để tránh sửa sai lớp.

## 12. Nối log với request và query mục tiêu

Từ trace chậm, mở log liên quan và xem:

- Timestamp, service, env, version.
- Correlation IDs.
- Event handler bắt đầu/kết thúc.
- Số dòng trả về.
- Timeout hoặc lỗi driver nếu có.
- Mốc schema/deploy liên quan.

Không log credential, toàn payload người dùng hoặc giá trị SQL nhạy cảm. Query chuẩn hóa và mã nhận diện operation thường đủ để đặt phạm vi điều tra.

Số dòng API trả về ít không có nghĩa database chỉ đọc từng ấy dòng. Query có thể scan hoặc sort nhiều dòng để trả 20 dòng cuối cùng. Đây là lý do cần execution plan.

Log “query finished” với duration đo bằng timer của ứng dụng cũng cần biết timer bao quanh phạm vi nào: acquire, execute, fetch hay map. Đặt tên trường rõ để so với SQL span và dữ liệu phía database.

## 13. Dùng DBM khi đã có

DBM Query Metrics cho biết xu hướng của normalized queries và các chỉ báo như requests, average latency, total time. Dùng database/host/scope và query signature để theo query, không chỉ một chuỗi SQL hiển thị có thể bị rút gọn. [Exploring Query Metrics](https://docs.datadoghq.com/database_monitoring/query_metrics/)

Kiểm tra:

1. Query mục tiêu có xuất hiện trong tập được theo dõi không.
2. Số lần chạy và average latency thay đổi ra sao.
3. Total time có lớn do chạy thường xuyên hay do từng lần chậm.
4. Instance/database có đúng đích API không.
5. Cùng thời điểm có wait hoặc tải DB khác không.

Query Samples là snapshot, không đại diện mọi execution. Một lần chạy không có sample không chứng minh nó chưa chạy; sample hữu ích để xem trường hợp cụ thể và so với xu hướng. [Exploring Query Samples](https://docs.datadoghq.com/database_monitoring/query_samples/)

Không so p99 API với average query latency rồi kỳ vọng bằng nhau. Hai đại lượng có scope, phân bố và nguồn dữ liệu khác nhau.

Nếu không có DBM, ghi bằng chứng còn thiếu và thực hiện kiểm tra trực tiếp trên database lab. Đừng tạo ảnh hoặc số liệu DBM giả để hoàn thành báo cáo.

## 14. Correlate APM với DBM nếu được hỗ trợ

DBM–APM correlation cần cả hai sản phẩm được thiết lập, cùng SDK/driver hỗ trợ. Propagation mode full phục vụ liên kết trace cụ thể; mode service chủ yếu phục vụ attribution theo service. Với Java prepared statements, cần đối chiếu phiên bản hỗ trợ hiện hành. [Correlate Database Monitoring and Traces](https://docs.datadoghq.com/database_monitoring/connect_dbm_and_apm/)

Trong lab phù hợp có thể cấu hình:

```text
DD_DBM_PROPAGATION_MODE=full
```

Đây là cấu hình cho integration hỗ trợ, không phải bảo đảm mọi query đều xuất hiện trong samples hoặc mọi runtime đều có cùng hành vi.

Xác minh bằng dữ liệu mới và liên kết/badge APM trên query sample khi có sample phù hợp. Đối chiếu service, database và query thay vì chỉ coi một icon là đủ.

SQL comment propagation truyền metadata tới database. Chỉ bật trong phạm vi đã thống nhất, không thêm nội dung người dùng hoặc bí mật vào comments để cố nhận diện request.

Nếu không có liên kết trực tiếp, vẫn có thể đối chiếu signature, instance và thời gian, nhưng phải ghi rằng đó là tương quan theo phạm vi thay vì khẳng định cùng một execution.

## 15. Lấy execution plan của query lab

Trên đúng database lab, dùng tham số đại diện:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, customer_id, status, created_at, total_cents
FROM dd_sql_lab.orders
WHERE customer_id = 42
  AND status = 'completed'
ORDER BY created_at DESC, id DESC
LIMIT 20;
```

EXPLAIN ANALYZE thực thi statement để thu số liệu actual; không chỉ tạo plan. Chỉ chạy SELECT lab đã biết ở đây và dùng timeout/phạm vi phù hợp, không chép cách này lên statement ghi dữ liệu thật. [PostgreSQL EXPLAIN](https://www.postgresql.org/docs/current/sql-explain.html)

Lưu output đầy đủ và thời điểm. Ghi số lần chạy, cache state có thể ảnh hưởng và tài nguyên liên quan.

Query literal ở trên giúp minh họa. Khi ứng dụng dùng prepared statement, plan thực tế còn phụ thuộc tham số và chế độ lập plan. Không khẳng định plan literal luôn giống plan của application; đối chiếu execution thực khi cần.

Không cần dựng một plan có con số cố định. Planner có thể chọn sequential/parallel scan và sort khác nhau tùy dữ liệu, thống kê, cấu hình và phiên bản.

## 16. Đọc plan theo câu hỏi

Tập trung:

| Mục | Câu hỏi |
| --- | --- |
| Scan | Đọc phần nào của bảng/index? |
| Filter | Loại bao nhiêu dữ liệu để tìm tập cần? |
| Sort | Có phải sắp xếp riêng để lấy 20 dòng không? |
| Rows | Ước lượng và thực tế lệch lớn không? |
| Loops | Node chạy lại bao nhiêu lần? |
| Buffers | Công việc đọc/hit thể hiện ở đâu? |
| Execution time | Thời gian đo trong phép chạy lab là bao nhiêu? |

PostgreSQL trình bày plan dạng cây; estimated cost không phải millisecond. Đọc cả cấu trúc, actual rows/loops và thời gian thay vì chỉ nhìn một số cost. [Using EXPLAIN](https://www.postgresql.org/docs/current/using-explain.html)

Không cộng các thời gian parent/child như các khoản độc lập. Không coi shared hit là disk read vật lý. Một query chạy nhanh hơn ở lần hai có thể hưởng cache dù chưa đổi plan.

Sequential scan không tự là lỗi. Nó có thể phù hợp bảng nhỏ hoặc tập kết quả lớn. Cần chứng minh nó làm công việc không cần thiết cho query chọn lọc và mục tiêu của lab.

## 17. Viết giả thuyết trước khi thêm index

Ví dụ giả thuyết:

```text
Query lọc customer_id/status rồi lấy 20 dòng mới nhất.
Trạng thái đầu chỉ có primary key id.
Plan và các phép đo cho thấy cần đọc/lọc/sort nhiều dữ liệu
so với tập kết quả trả về.

Một B-tree phù hợp điều kiện equality và thứ tự có thể
giảm phạm vi đọc và tránh hoặc giảm bước sort.
```

Index đề xuất cho bài:

```sql
CREATE INDEX orders_customer_status_created_id_idx
ON dd_sql_lab.orders (
    customer_id,
    status,
    created_at DESC,
    id DESC
);
```

B-tree nhiều cột có thể tận dụng điều kiện ở các cột đầu; lựa chọn cột cần dựa trên query và dữ liệu, không phải quy tắc “cột nào cũng index”. [Multicolumn Indexes](https://www.postgresql.org/docs/current/indexes-multicolumn.html)

Index phù hợp ORDER BY kết hợp LIMIT có thể lấy các dòng đầu mà không phải sort toàn tập phù hợp theo cách cũ. Planner vẫn quyết định theo chi phí dự kiến. [Indexes and ORDER BY](https://www.postgresql.org/docs/current/indexes-ordering.html)

Lệnh tạo index này chỉ dành cho bảng lab riêng. Trong production, xây index có tác động tới tài nguyên, khóa, ghi và storage; không coi snippet lab là kế hoạch triển khai hoàn chỉnh.

## 18. Xác minh plan và kết quả sau thay đổi

Chạy lại đúng EXPLAIN ANALYZE/BUFFERS và SELECT theo cùng phạm vi.

Kiểm tra:

- Plan có sử dụng đường truy cập dự kiến không.
- Phần đọc/lọc/sort thay đổi ra sao.
- Actual rows và thứ tự kết quả còn đúng không.
- Execution time có cải thiện qua các lượt tương đương không.
- Tác động có giữ được trên nhiều customer ID không.

Không ép planner bằng cách tắt sequential scan chỉ để có một dòng Index Scan trong báo cáo. Nếu planner không chọn index, điều tra selectivity, statistics, query khác với dự kiến hoặc kích thước bảng.

Index được dùng chưa tự chứng minh toàn API nhanh. Nó chỉ là một mảnh bằng chứng; quay lại request path và đo từ client.

Vì index build và query đầu có thể làm thay đổi cache, ghi rõ warm-up và so theo quy trình nhất quán. Không dùng một lượt cold trước với một lượt warm sau rồi quy toàn bộ mức giảm cho index.

## 19. Lặp lại workload API cùng điều kiện

Giữ app version và code nếu chỉ đổi index. Chạy cùng tập tham số, concurrency, nhịp và độ dài cửa sổ.

Bảng trước/sau:

| Đại lượng | Trước | Sau | Cửa sổ/phạm vi |
| --- | --- | --- | --- |
| Offered/achieved requests | Ghi thực tế | Ghi thực tế | Cùng mix |
| Lỗi/timeout | Ghi thực tế | Ghi thực tế | Cùng định nghĩa |
| Latency client | Phân bố | Phân bố | Số mẫu rõ |
| API latency | Chỉ báo đã chọn | Cùng chỉ báo | Cùng resource |
| SQL calls/request | Số lần | Số lần | Trace mẫu/đo phù hợp |
| SQL duration | Phân bố/mẫu | Tương ứng | Không trộn nguồn |
| DB execution/buffers | Output plan | Output plan | Cùng query |
| CPU/I/O/pool | Quan sát | Quan sát | Scope rõ |
| Kết quả API | IDs/order/count | So khớp | Cùng tham số |

Chạy lặp để xem độ biến thiên. Nếu thay đổi nhỏ hơn nhiễu, báo chưa đủ phân biệt thay vì chọn lượt đẹp nhất.

Quan sát monitor có phục hồi với dữ liệu mới và đúng điều kiện không. Một monitor xanh do không có traffic hoặc missing data chưa chứng minh latency đã giảm.

## 20. Ví dụ giải thích kết quả có điều kiện

Giả sử trace đồng bộ trước thay đổi:

```text
Request: 800 ms
SQL trên đường xử lý: khoảng 720 ms
Phần ngoài SQL: khoảng 80 ms
```

Sau thay đổi ở tải tương đương:

```text
Request: 110 ms
SQL trên đường xử lý: khoảng 30 ms
Phần ngoài SQL: khoảng 80 ms
```

Cùng lúc, plan cho thấy công việc đọc/sort giảm và kết quả API giữ nguyên. Đây là chuỗi bằng chứng hỗ trợ giả thuyết tối ưu query path có tác động tới latency.

Các số chỉ minh họa, không phải kết quả mặc định của fixture. Báo số thực của lab.

Nếu SQL giảm nhưng request vẫn 800 ms, tìm phần còn lại: pool wait, service khác, mapping, network hoặc khác biệt tải. Nếu plan đổi mà latency không khác, xem query vốn không phải phần chi phối hoặc phép đo chưa đủ phân biệt.

Không lấy mức giảm của một trace mẫu làm phần trăm cải thiện p99 toàn hệ thống. Chỉ báo tổng hợp cần đo lại trên tập request phù hợp.

## 21. Nhánh mở rộng: N+1, lock và pool

### N+1

Nếu một request có nhiều SQL spans ngắn cùng mẫu, đếm query/request và xem logic ORM. Biện pháp có thể là batch, join hoặc fetch strategy phù hợp, không nhất thiết thêm index.

Sau sửa phải kiểm tra kết quả và số query/request. Một query join rộng có thể làm nhiều dữ liệu hơn, nên vẫn cần đo.

### Lock

Nếu duration chủ yếu là wait/blocking, xem session và giao dịch gây chặn trong lab hoặc nguồn quan sát đã có. Không chấm dứt session thật chỉ vì nó nằm trong một ảnh chụp; cần xác định tác động và owner.

Index có thể không xử lý nguyên nhân khóa hoặc transaction kéo dài. Phải có bằng chứng chặng wait đã giảm sau thay đổi phù hợp.

### Pool

Nếu nhiều request chờ connection, kiểm tra active/idle/pending, thời gian acquire và database capacity. Tăng pool tùy ý có thể chuyển nghẽn xuống database.

Sửa query chậm có thể giảm thời gian giữ connection, nhưng cần đo để biết. Không gọi mọi timeout pool là “SQL execution timeout”.

## 22. Giữ đúng quyền riêng tư, scope và chi phí thu thập

Dùng dữ liệu tổng hợp. Không log bind values nhạy cảm hoặc payload chỉ để nhìn query dễ hơn. Giữ tên route/resource chuẩn hóa và tags hữu hạn.

Chọn sampling/retention đủ cho bài lab, có thời hạn. Không giữ 100% toàn bộ traffic production để bắt một request thử.

DBM samples và traces có tập dữ liệu khác nhau. Đừng thêm customer ID vào metric tags để cố nối chúng. Dùng correlation được hỗ trợ hoặc đối chiếu theo query signature, database và thời gian, với mức chắc chắn được nêu rõ.

Theo dõi lượng spans, logs và tài nguyên database trong thử nghiệm. Kết thúc load generator và cấu hình debug tạm khi xong.

Index có lợi cho query đọc cụ thể nhưng cần storage và công việc duy trì khi ghi. Trong báo cáo lab, nêu phần chưa đánh giá như write-heavy workload, không khẳng định giải pháp tối ưu mọi tình huống.

## 23. Báo cáo điều tra có thể kiểm tra lại

```text
Mục tiêu và scope:
API/route, env, service, version:
Database/driver/pool và phiên bản:
Dữ liệu lab: số dòng, phân bố, kích thước:
Tập tham số và workload:
Cửa sổ UTC, warm-up, số lượt:

Phát hiện:
  latency, volume, errors, monitor
Trace:
  ID, đường xử lý, SQL calls, các đoạn chưa giải thích
Logs:
  correlation và event liên quan
Database:
  query/signature, instance, metrics/samples nếu có
Plan trước:
  scan/filter/sort, rows/loops, buffers, time

Giả thuyết:
Thay đổi:
  index/schema change hoặc code change
Plan sau:
Kết quả API trước/sau:
Kết quả hiệu năng cùng tải:
Consumer/monitor sau sửa:
Chi phí và phần đánh đổi:
Giới hạn dữ liệu/sampling/DBM:
Việc cần tiếp tục:
```

Phân biệt quan sát, suy luận và điều đã xác minh. “SQL span dài” là quan sát; “thiếu đường truy cập phù hợp gây phần lớn độ trễ” cần plan, thử thay đổi và kết quả đối chứng.

Không lưu credential hoặc dữ liệu không liên quan trong artifact báo cáo. Query link cần ghi scope và thời gian để người khác mở lại đúng.

## 24. Tiêu chí nghiệm thu

| Tiêu chí | Đạt khi |
| --- | --- |
| Phát hiện | Có bằng chứng latency theo scope, không chỉ cảm nhận |
| Query identity | Biết SQL/operation và database thực sự liên quan |
| Phân rã | Tách một query dài, N+1, pool và wait theo bằng chứng |
| Plan | Có output thật trước/sau và giải thích đúng |
| Giả thuyết | Nêu việc index/query dự kiến giảm công việc nào |
| Tính đúng | Response lọc, thứ tự và số dòng giữ đúng |
| Đối chứng | Cùng workload, cấu hình chính và đơn vị |
| Hiệu quả | Đo lại client/API/SQL, không chỉ nhìn Index Scan |
| Giới hạn | Nêu cache, sampling, sample size và DBM availability |
| Vận hành | Kết thúc thử, ghi schema change và việc theo sau |

Nếu không có cảnh báo kích hoạt vì workload lab vốn nhanh hơn mục tiêu, báo điều đó và dùng số liệu đo được để đánh giá. Không đánh dấu một trạng thái giả.

Nếu query chưa chi phối latency, kết quả tốt là chứng minh được giả thuyết ban đầu chưa đúng và chọn nhánh điều tra tiếp có căn cứ.

## 25. Câu hỏi tự kiểm tra

1. Vì sao SQL span dài không tự chứng minh database dùng CPU lâu?
2. Vì sao trả 20 dòng không có nghĩa chỉ đọc 20 dòng?
3. Vì sao không cộng duration của mọi span trong trace?
4. Query chạy thường xuyên nhưng nhanh có thể chiếm total time lớn như thế nào?
5. Query Samples không có một execution có chứng minh query chưa chạy không?
6. Vì sao estimated plan cost không phải millisecond?
7. Khi prepared statement khác plan literal, cần ghi giới hạn gì?
8. Vì sao không đổi app version nếu chỉ thêm index?
9. Tăng pool có thể làm vấn đề database nặng hơn trong trường hợp nào?
10. Bằng chứng nào nối thay đổi SQL với cải thiện latency API?

Bài thực hành hoàn tất khi bạn giải thích được đường từ triệu chứng tới query, từ query tới công việc database và từ thay đổi tới kết quả. Datadog cung cấp các góc nhìn để chọn đúng nơi điều tra; execution plan và phép đo có đối chứng giúp xác minh nguyên nhân thay vì tối ưu theo phỏng đoán.
