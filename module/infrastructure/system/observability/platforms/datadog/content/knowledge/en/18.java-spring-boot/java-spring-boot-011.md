# Phân tích một yêu cầu chậm từ HTTP đến truy vấn SQL

Khi một endpoint Spring Boot trả lời chậm, việc thấy một database span dài là điểm bắt đầu điều tra, chưa phải kết luận nguyên nhân. Request có thể chờ connection, chạy một SQL tốn thời gian, phát sinh nhiều SQL nhỏ, chờ khóa, xử lý một result set lớn hoặc serialize dữ liệu sau khi truy vấn đã xong.

Bài học này hướng dẫn đi từ triệu chứng HTTP trong Datadog APM đến bằng chứng ở JDBC và database, rồi kiểm chứng một thay đổi. Ví dụ xuyên suốt là endpoint đọc danh sách đơn hàng `GET /orders` của `orders-api`. Mọi thời gian, bảng dữ liệu và query trong bài là minh họa, cần đối chiếu với instrumentation cùng database thực tế.

## 1. Viết lại triệu chứng thành phạm vi điều tra

Trước khi mở một trace bất kỳ, xác định:

| Thông tin | Ví dụ câu hỏi |
| --- | --- |
| Service và môi trường | Có đúng `orders-api` production không? |
| Resource/route | Chậm ở `GET /orders` hay mọi endpoint? |
| Khoảng thời gian | Bắt đầu lúc nào, có trùng release hoặc thay cấu hình không? |
| Phân bố latency | Trung vị thay đổi hay chỉ phần đuôi p95/p99? |
| Lưu lượng và lỗi | Traffic, timeout, retry hoặc error rate có tăng không? |
| Nhóm bị ảnh hưởng | Một version, instance, vùng hoặc nhóm kích thước kết quả? |

Ví dụ phát biểu có thể kiểm chứng:

> Từ 10:00 đến 10:20, p95 của GET /orders tăng trong khi request rate gần baseline; các request trả nhiều dòng bị ảnh hưởng rõ hơn, tập trung ở phiên bản mới.

Phát biểu này giúp chọn trace và đối chứng. “Database chậm” đã là một giả thuyết về nguyên nhân, không nên dùng thay cho mô tả triệu chứng ban đầu.

Không suy phân bố toàn traffic chỉ từ danh sách trace được giữ, vì retention có thể ưu tiên lỗi và chậm. Dùng nguồn APM/traffic metrics có phạm vi và mẫu số rõ để xác nhận tác động, dùng trace để điều tra từng lần thực thi.

## 2. Xác nhận đủ dữ liệu để đi từ HTTP tới SQL

Một đường đi mong muốn trong Spring Boot có thể là:

```text
HTTP entry span
└─ Controller / Service hoặc custom business span
   └─ Repository / ORM
      ├─ JDBC query
      ├─ JDBC query
      └─ Transaction commit hoặc thao tác liên quan khi có instrumentation
```

Tên và số tầng span không cố định. Agent Java tự instrument các integration được hỗ trợ; không phải mọi lớp controller/service/repository đều tự có một span riêng. Nếu thiếu ranh giới nghiệp vụ, có thể bổ sung custom span có mục tiêu thay vì giả định trace đã ghi mọi phương thức.

Các điều cần kiểm tra:

- JVM đã nạp tracer và HTTP/JDBC integration tương thích với thư viện đang dùng.
- Request có trace context liên tục qua các bước cần phân tích.
- Các span cần thiết đã được ingest và có thể mở trong ngữ cảnh điều tra.
- Có thời gian, service, môi trường và định danh version/instance đủ để đối chiếu.
- Nếu dùng DBM, database và chức năng correlation đã được cấu hình riêng phù hợp.

Không thấy SQL span có thể do request dùng cache hoặc nhánh khác, nhưng cũng có thể do driver/integration chưa được instrument hoặc dữ liệu chưa đầy đủ. Phải phân biệt các khả năng này trước khi kết luận request không truy vấn database.

## 3. Tìm trace chậm và trace đối chứng

Query khởi đầu trong Trace Explorer có thể là:

```text
service:orders-api env:prod resource_name:"GET /orders"
```

Điều chỉnh resource theo giá trị route thực tế trong dữ liệu. Dùng thêm bộ lọc thời gian, duration và version/instance phù hợp trên giao diện. Đừng dùng URL chứa ID động làm resource chuẩn nếu ứng dụng đã có route được chuẩn hóa.

Chọn một nhóm nhỏ có thể so sánh:

| Mẫu | Mục đích |
| --- | --- |
| Trace chậm điển hình trong thời gian sự cố | Hiểu đường gọi bất thường phổ biến |
| Trace chậm nhất có đủ ngữ cảnh | Phát hiện một dạng cực đoan cần phân loại riêng |
| Trace bình thường cùng endpoint và version | So sánh cấu trúc và vị trí thời gian |
| Trace trước release hoặc từ version cũ | Kiểm tra thay đổi hành vi khi các yếu tố khác tương đương |

Đối chứng cần tương đồng về nghiệp vụ: cùng loại truy vấn, kích thước trang, số kết quả hoặc cache state khi những yếu tố đó ảnh hưởng đáng kể. Một request lấy 5 dòng không phải đối chứng tốt cho request xử lý 5.000 dòng chỉ vì cùng route.

Lưu permalink hoặc trace ID theo quy trình điều tra. Ghi thời gian và điều kiện tìm kiếm để người khác có thể kiểm tra cùng bằng chứng.

## 4. Đọc timeline trước khi đọc tên phương thức

Datadog Trace View có các cách xem như flame graph, span list và waterfall để đọc span cùng metadata theo thời gian. Chọn cách xem phù hợp để xác định span bắt đầu, kết thúc, lồng nhau hay chạy song song. [Tài liệu Trace View](https://docs.datadoghq.com/tracing/trace_explorer/trace_view/).

Ví dụ một request 1.200 ms:

| Span quan sát được | Bắt đầu tương đối | Kết thúc | Duration |
| --- | --- | --- | --- |
| HTTP GET /orders | 0 ms | 1.200 ms | 1.200 ms |
| Custom `orders.list` | 90 ms | 1.050 ms | 960 ms |
| Cache lookup | 100 ms | 120 ms | 20 ms |
| JDBC query | 300 ms | 900 ms | 600 ms |

Các span custom và cache trong bảng giả định đã có instrumentation phù hợp. Chỉ từ bảng này có thể nói:

- JDBC call chiếm một khoảng dài nằm trong bước `orders.list`.
- Có khoảng chưa được giải thích rõ trước JDBC call từ sau cache lookup đến 300 ms.
- Có thời gian sau JDBC call trước khi bước nghiệp vụ và HTTP request kết thúc.

Chưa thể nói khoảng trước JDBC là chờ connection, hoặc khoảng sau JDBC là serialize JSON. Những nhãn đó cần bằng chứng bổ sung.

Không cộng 1.200 + 960 + 600 ms rồi gọi đó là thời gian request. Span cha bao gồm thời gian của span con, nên phép cộng sẽ đếm lặp.

## 5. Phân biệt duration, thời gian ngoài child spans và CPU

Trong một đoạn thực thi đồng bộ có các child spans được ghi đầy đủ, có thể hình dung thời gian ngoài child spans bằng:

```text
Thời gian của parent
trừ phần timeline nằm trong hợp các child spans phù hợp
```

Đây là mô hình đọc timeline, không phải lời khẳng định thuật toán của mọi chỉ số trên giao diện. Khi child spans chạy chồng lấn, cần xét phần thời gian được bao phủ, không cộng duration một cách trực tiếp.

Ví dụ hai dependency chạy song song:

```text
Dependency A: 100–500 ms → 400 ms
Dependency B: 100–600 ms → 500 ms
```

Khoảng thời gian từ 100 đến 600 ms là 500 ms, không phải 900 ms. Đường nào giữ request chưa hoàn tất mới là phần cần xác định trên critical path, cùng các bước nối tiếp trước và sau nó.

Thời gian không nằm trong child span có thể bao gồm:

- CPU của logic ứng dụng.
- Chờ connection, lock hoặc scheduler chưa có span riêng.
- Mapping/hydration dữ liệu.
- Serialization và ghi response theo ranh giới instrument thực tế.
- Một integration chưa được quan sát.
- Ảnh hưởng runtime hoặc tài nguyên.

Vì vậy, “self/exclusive time cao” không đồng nghĩa CPU cao. Dùng profiling, thread stack, pool metrics hoặc JFR để xác nhận phần chưa giải thích khi cần.

## 6. Xác định database call nào đang đáng chú ý

Mở database span và ghi những metadata thật sự có sẵn:

| Nhóm thông tin | Cách sử dụng |
| --- | --- |
| Loại database và thao tác | Phân biệt PostgreSQL/MySQL/SQL Server và SELECT/UPDATE/... |
| Resource hoặc normalized SQL | Nhận diện mẫu truy vấn |
| Duration và thời điểm | Đặt query vào đường chờ của request |
| Peer/database instance | Xác định database thực tế, tránh nhầm primary/replica |
| Lỗi | Timeout, lỗi connection hoặc lỗi SQL theo dữ liệu ghi nhận |
| Số lần xuất hiện | Nhận diện retry, vòng lặp hoặc N+1 |

Không cố định rằng database span luôn có `service:postgres` hay một tên nhất định. Cách đặt tên phụ thuộc integration và cấu hình; đọc span thực tế.

SQL được chuẩn hóa có thể như:

```sql
SELECT id, customer_id, status, created_at
FROM orders
WHERE tenant_id = ?
  AND status = ?
ORDER BY created_at DESC
LIMIT ?;
```

Đây là hình dạng query JDBC minh họa, không phải câu lệnh chạy trực tiếp với giá trị bind trên mọi database. Mục tiêu là nhận diện predicate, sắp xếp, giới hạn và cột cần lấy.

Không cần hiện dữ liệu khách hàng hoặc raw bind values để bắt đầu điều tra. Nếu một hệ thống có yêu cầu xem giá trị cụ thể, phải dùng cơ chế và chính sách thu dữ liệu được thiết kế cho việc đó, không bật in toàn bộ SQL có tham số lên log trên mọi instance.

## 7. Một JDBC span dài chưa tách được mọi thành phần database time

Thời gian quan sát ở phía JDBC là thời gian thao tác theo ranh giới integration ghi nhận. Nó không tự là phép đo thuần CPU của database.

Các thành phần có thể liên quan trong đường từ ứng dụng đến dữ liệu:

```text
Xin connection từ pool
    ↓
Chuẩn bị / gửi thao tác JDBC
    ↓
Mạng và xử lý phía database
    ↓
Database chờ lock, I/O hoặc thực thi
    ↓
Truyền / đọc kết quả theo cơ chế driver
    ↓
ORM mapping / xử lý dữ liệu trong ứng dụng
```

Ranh giới một span có bao phần nào cần được kiểm tra theo driver, phương thức và instrumentation. Đừng mặc định connection acquisition nằm trong query span; cũng đừng mặc định mọi dòng result set và toàn bộ hydration đều đã kết thúc khi span đó kết thúc.

Ba giả thuyết khác nhau:

| Quan sát | Giả thuyết | Dữ liệu cần thêm |
| --- | --- | --- |
| App chờ lâu trước query đầu tiên, query vẫn ngắn | Chờ connection hoặc công việc chưa được instrument | Pool pending/acquisition time, stack, custom span hẹp |
| JDBC call dài, database cũng có query dài tương ứng | Query execution hoặc wait ở database | Query sample, wait events, plan và host metrics |
| JDBC call dài nhưng mẫu server tương ứng ngắn | Mạng/driver/đọc kết quả hoặc correlation chưa đúng | Cùng lần thực thi, kích thước kết quả, network và profiling |

Không so một query sample nhanh ở thời điểm khác với một JDBC span chậm rồi kết luận database vô can. Hai nguồn phải được ghép đúng phạm vi và lần thực thi khi có thể.

## 8. Kiểm tra connection pool trước khi tăng pool size

Với HikariCP, các lời gọi lấy connection có thể phải chờ khi pool đã đạt giới hạn và không còn connection nhàn rỗi, tới khi có connection hoặc hết timeout. [Tài liệu HikariCP](https://github.com/brettwooldridge/HikariCP).

Các tín hiệu cần đối chiếu trong cùng thời gian và instance:

- Số connection active, idle và giới hạn pool.
- Số tác vụ đang chờ connection, nếu nguồn metrics cung cấp.
- Thời gian acquire và timeout.
- Thời gian giữ connection và độ dài transaction.
- Lưu lượng tới ứng dụng, số instance và tổng connection tới database.

Không phải runtime metrics JVM tự cung cấp tất cả số liệu pool. Có thể cần nguồn Micrometer, JMX hoặc integration đã được cấu hình; xác nhận tên và đơn vị theo nguồn thực tế.

Pool bão hòa có nhiều nguyên nhân: query dài, transaction giữ connection trong lúc gọi HTTP ngoài, connection không trả đúng vòng đời hoặc concurrency vượt khả năng database. Tăng pool có thể chuyển hàng chờ sang database và làm cạnh tranh nặng hơn.

Tổng khả năng mở connection của ứng dụng còn phụ thuộc số instance:

```text
20 instance × tối đa 30 connection/instance
→ khả năng có tới khoảng 600 connection từ nhóm này
```

Đây là giới hạn cấu hình minh họa, không phải số connection đang thực sự mở. Khi scale service hoặc đổi pool, đánh giá cả ngân sách connection của database cùng các ứng dụng khác.

## 9. Nối sang Database Monitoring khi có correlation

APM trả lời “request này đã gọi database như thế nào”. Database Monitoring bổ sung query metrics, samples, waits hoặc explain plan tùy engine và cấu hình.

Để correlation hoạt động, cần kiểm tra yêu cầu của database, driver, tracer, Agent và chế độ propagation. Cơ chế gắn thông tin gọi có thể khác giữa các engine; một số chế độ thay đổi SQL metadata hoặc session state. Không bật một chế độ từ ví dụ cho mọi database mà chưa kiểm tra khả năng tương thích. [Tài liệu Correlate Database Monitoring and Traces](https://docs.datadoghq.com/database_monitoring/connect_dbm_and_apm/).

Khi tính năng đã được xác nhận:

1. Chọn database span của request đang điều tra.
2. Dùng liên kết tới DBM nếu giao diện có cung cấp.
3. Đối chiếu query sample, database instance và thời gian.
4. Xem query metrics, wait/lock hoặc plan liên quan.
5. Quay lại trace để kiểm tra tác động lên toàn request.

Không có liên kết DBM chưa chứng minh query không chạy. Có thể thiếu cấu hình, không đáp ứng support, không có sample phù hợp hoặc APM/DBM không giữ cùng dữ liệu. Vẫn có thể điều tra bằng normalized query, thời gian và database metrics, nhưng phải ghi mức chắc chắn thấp hơn so với correlation trực tiếp.

## 10. Đọc plan và wait để phân biệt nguyên nhân SQL chậm

Một query dài có thể do:

| Nhóm nguyên nhân | Bằng chứng điển hình cần tìm |
| --- | --- |
| Đọc quá nhiều dữ liệu | Rows scanned/returned và scan strategy phù hợp engine |
| Join hoặc sort tốn kém | Plan nodes, độ lớn trung gian, spill hoặc I/O |
| Ước lượng sai | Estimated rows lệch actual rows trong nguồn có actual statistics |
| Chờ lock | Wait/lock chain và transaction giữ khóa |
| Tài nguyên database bão hòa | CPU, I/O, memory, connection cùng thời gian |
| Kế hoạch khác theo tham số/dữ liệu | So sánh plan và hình dạng workload tương đương |

Không thấy index scan không tự là lỗi: với một số query, dữ liệu hoặc tỷ lệ dòng cần đọc, scan khác có thể hợp lý. Ngược lại, có dùng index cũng chưa chứng minh query tốt nếu nó vẫn đọc nhiều dòng hoặc phải làm công việc tốn kém sau đó.

Datadog DBM có các cách xem query metrics, query samples và explain plans khi được hỗ trợ. Dùng chúng để chọn giả thuyết, rồi xác nhận với kiến thức schema và workload của database. [Hướng dẫn bắt đầu với Database Monitoring](https://docs.datadoghq.com/getting_started/database_monitoring/).

Với PostgreSQL, cần phân biệt estimated cost trong plan với milliseconds thực tế. `EXPLAIN ANALYZE` thực sự chạy câu lệnh và bổ sung thống kê thực thi; nó không chỉ xem metadata. Chỉ thực hiện trong môi trường và phạm vi được phép với tải phù hợp, đặc biệt khi câu lệnh có thể đổi dữ liệu hoặc gọi hàm có side effect. [Tài liệu PostgreSQL về EXPLAIN](https://www.postgresql.org/docs/current/using-explain.html).

Bài học không yêu cầu chạy lại query nặng trên production. Ưu tiên bằng chứng đã thu, môi trường tái hiện hoặc quy trình database đã được nhóm vận hành phê duyệt.

## 11. Nhận diện N+1 từ hình dạng trace

Không phải request chậm do một query riêng lẻ. Một trace có thể chứa một query lấy danh sách, sau đó lặp nhiều query gần giống nhau để lấy quan hệ cho từng phần tử.

Ví dụ:

```text
orders.list
├─ SELECT ... FROM orders ...               30 ms
├─ SELECT ... FROM order_items WHERE ...    12 ms
├─ SELECT ... FROM order_items WHERE ...    11 ms
├─ SELECT ... FROM order_items WHERE ...    13 ms
└─ ... lặp theo số đơn hàng
```

Nếu 50 query quan hệ chạy nối tiếp, mỗi query khoảng 12 ms, riêng nhóm đó đã có thể chiếm khoảng 600 ms. Con số này chỉ cộng được như vậy khi các query thực sự nối tiếp và không đếm trùng span bọc ngoài.

Kiểm tra:

- Cùng normalized query lặp bao nhiêu lần trong request.
- Số lần có tăng theo số phần tử trả về không.
- Query phát sinh ở service, mapping hay serialization.
- Fetch strategy, entity graph, projection hoặc batch fetching đang được dùng.

Hibernate có các chiến lược fetching để kiểm soát cách lấy association; chọn fetch plan phù hợp có thể tránh các secondary selects ngoài ý định. Không đổi mọi association sang eager như một cách sửa chung, vì có thể kéo theo dữ liệu không cần thiết và query khác. [Hướng dẫn HQL về association fetching](https://docs.hibernate.org/orm/6.6/querylanguage/pdf/Hibernate_Query_Language.pdf).

Một phương án tốt cần giữ đúng kết quả, giới hạn kích thước và cách phân trang. Giảm số query bằng một join rất lớn có thể tăng số dòng trung gian, bộ nhớ và dữ liệu truyền; đo cả hai phía.

## 12. Theo SQL phát sinh muộn do transaction và serialization

Trong JPA, thời điểm gọi repository không luôn trùng với mọi SQL được thực thi. Flush có thể xảy ra theo lifecycle transaction/provider; lazy loading có thể phát sinh khi truy cập thuộc tính ở bước sau.

Ví dụ cây trace:

```text
HTTP GET /orders
├─ orders.list
│  └─ SELECT orders
└─ bước tạo response
   ├─ SELECT customer
   └─ SELECT order_items
```

Nếu thấy SQL sau khi custom service span đã kết thúc, trước hết kiểm tra nó có phải lazy load trong mapping/serialization hoặc một bước thật sự khác hay không. Đừng chỉ mở rộng custom span để che vị trí phát sinh.

Các câu hỏi cần trả lời:

| Câu hỏi | Ý nghĩa |
| --- | --- |
| Response trả entity hay DTO/projection? | Có truy cập quan hệ ngoài ý định khi tạo JSON không? |
| Transaction bắt đầu và kết thúc ở đâu? | Connection/lock được giữ trong khoảng nào? |
| Có gọi mạng ngoài khi đang giữ transaction không? | Thời gian chờ ngoài có kéo dài tài nguyên database không? |
| Flush/commit nằm ở thời điểm nào? | SQL ghi hoặc lỗi có xảy ra sau đoạn code được chú ý không? |
| Cấu hình persistence context theo request là gì? | Điều kiện lazy load muộn có tồn tại trong môi trường đó không? |

Không thay transaction boundary hoặc tắt một cơ chế của Spring chỉ dựa trên hình ảnh trace. Cần kiểm tra tính nhất quán, hành vi lazy access và hợp đồng nghiệp vụ sau thay đổi.

## 13. Khi phần còn lại nằm ở JVM hoặc tạo response

Nếu query đã ngắn nhưng HTTP request vẫn dài, quay lại phần timeline chưa giải thích. Một result set lớn có thể kéo dài mapping, tạo DTO, serialize hoặc làm tăng allocation.

Đối chiếu cùng instance và thời gian:

- CPU và throttling của container.
- Heap, GC và sự kiện pause nếu có nguồn phù hợp.
- Thread/worker state, queue và giới hạn pool.
- Số dòng/kích thước response được đo bằng cách không chứa payload thật.
- Profiling/JFR cho code hot path hoặc allocation khi có thể thu phù hợp.

Một khoảng không có child span không mặc định là GC. Một JDBC span dài cũng không loại trừ CPU hoặc throttling ảnh hưởng phía client. Dùng các nguồn bổ sung để phân biệt thay vì gán nhãn phần chưa biết theo cảm giác.

Nếu response quá lớn, giới hạn page size, projection hoặc thay mô hình API có thể phù hợp hơn tối ưu thêm một query đã nhanh. Nhưng cần giữ đúng thứ tự dữ liệu, phân trang và hợp đồng client.

## 14. Đi qua một ca minh họa từ giả thuyết đến kết luận

Quay lại request 1.200 ms ở đầu bài. Nhóm ghi nhận:

| Bằng chứng ban đầu | Điều có thể nói |
| --- | --- |
| HTTP 1.200 ms, `orders.list` 960 ms | Bước nghiệp vụ chứa phần lớn latency request |
| JDBC query 600 ms | Có một database call đáng kiểm tra |
| Khoảng từ cache lookup kết thúc đến JDBC bắt đầu chưa có span rõ | Còn một đoạn chưa được giải thích |
| HTTP còn thời gian sau `orders.list` | Chưa đo hết công việc ở ranh giới service |

Tiếp tục thu bằng chứng, giả sử nhóm xác nhận được:

1. Query sample tương ứng có thời gian server dài và plan phải đọc nhiều dữ liệu cho một truy vấn sắp xếp/lọc.
2. Pool metrics cùng thời gian có pending; một phép đo acquisition có kiểm soát xác nhận request còn chờ connection trước query.
3. Profiling hoặc ranh giới đo bổ sung cho thấy một phần sau query là mapping, phần cuối request là tạo response.

Khi đó kết luận có nhiều thành phần: query chậm giữ connection lâu, đồng thời tạo áp lực lên pool; sau query còn chi phí xử lý kết quả. Cần tránh tuyên bố toàn bộ 1.200 ms là “SQL execution”.

Giả sử phương án query/fetch plan được nhóm database và ứng dụng kiểm thử, số đo request mẫu mới là:

| Thời gian | Trước | Sau |
| --- | --- | --- |
| HTTP request mẫu | 1.200 ms | 570 ms |
| JDBC call mục tiêu | 600 ms | 120 ms |
| Đo chờ acquire trong ca kiểm thử | 180 ms | 30 ms |

Mức giảm HTTP mẫu là 630 ms, có thể phù hợp với giảm 480 ms ở JDBC và 150 ms ở acquire trong kịch bản đã đo. Đây là kết quả một ca kiểm thử, chưa phải mức giảm p95 toàn hệ thống. Cần kiểm tra traffic đại diện và phân bố kết quả trước khi mở rộng kết luận.

## 15. Kiểm chứng thay đổi bằng cả correctness và performance

Một query nhanh hơn nhưng trả sai dữ liệu không phải kết quả đạt yêu cầu. Với mọi thay đổi, xác minh:

| Nhóm | Điều cần so sánh |
| --- | --- |
| Kết quả nghiệp vụ | Dòng dữ liệu, điều kiện lọc, tenant isolation và xử lý lỗi |
| Phân trang | Thứ tự ổn định, kích thước trang và hành vi ở biên |
| Transaction | Tính nhất quán, lock, thời điểm ghi và rollback |
| Request performance | p50/p95/p99, error/timeout và throughput theo nguồn phù hợp |
| Database | Thời gian query, số query/request, tải và waits |
| Ứng dụng | Pool wait, CPU, memory, GC và response size |
| Observability | Trace còn nối đúng, metadata và query điều tra vẫn dùng được |

So sánh cùng cơ cấu traffic và điều kiện dữ liệu. Warm cache, dataset nhỏ hơn hoặc giảm concurrency có thể làm query nhanh hơn dù code không đổi.

Nếu rollout theo nhóm instance, kiểm tra nhóm thử và nhóm đối chứng có nhận loại request tương đương hay không. Ghi deployment và thời gian hiệu lực để tránh trộn request trước/sau trong cùng phân tích.

Sau khi metric và bộ ca đạt yêu cầu, tiếp tục quan sát qua giai đoạn tải quan trọng. Giữ phương án khôi phục phù hợp với loại thay đổi; một thay đổi schema/index có vòng đời và chi phí khác với đổi code mapping.

## 16. Lưu báo cáo điều tra đủ để người khác kiểm tra

Một bản ghi ngắn nên chứa:

```text
Triệu chứng:
  Endpoint, service/env/version, khoảng thời gian, latency/error/traffic

Bằng chứng:
  Trace chậm và đối chứng
  Span SQL/normalized query và database instance
  Dữ liệu pool, DBM hoặc runtime liên quan

Kết luận:
  Phần đã xác nhận
  Phần chỉ là giả thuyết và dữ liệu còn thiếu

Thay đổi:
  Query/fetch plan/pool/code nào đã đổi và vì sao

Kiểm chứng:
  Correctness, performance, volume và phạm vi rollout
```

Phân biệt ba mức câu nói:

- Quan sát: “JDBC call của trace này kéo dài 600 ms.”
- Giả thuyết: “Có thể đang chờ lock hoặc đọc quá nhiều dữ liệu.”
- Xác nhận: “Query sample cùng lần thực thi cho thấy wait/plan cụ thể, phù hợp với tác động đã đo.”

Nếu chưa có dữ liệu server, báo đúng rằng đã khoanh vùng database call ở phía ứng dụng. Không cần biến một giả thuyết hợp lý thành kết luận chắc chắn để đóng điều tra sớm.

## 17. Các sai lầm cần tránh

| Sai lầm | Cách sửa |
| --- | --- |
| Chọn trace chậm nhất rồi quy ra mọi request | Dùng nhiều mẫu và metrics toàn phạm vi |
| Cộng duration của parent và child | Đọc timeline, quan hệ lồng nhau và chồng lấn |
| Đồng nhất JDBC duration với CPU database | Ghép dữ liệu server và kiểm tra ranh giới integration |
| Không có span ở khoảng nào thì gọi đó là CPU | Dùng profiling, stack hoặc phép đo có mục tiêu |
| Query ngắn nên database không liên quan | Kiểm tra số lần query, pool wait và transaction |
| Nhiều SQL nhỏ không đáng kể | Tính tác động của nhóm nối tiếp và hình dạng N+1 |
| Tăng pool ngay khi thấy pending | Tìm nguyên nhân giữ connection và khả năng database |
| Có index scan là hết vấn đề | Xem rows, join, sort, waits và workload |
| Chạy EXPLAIN ANALYZE như lệnh chỉ xem metadata | Nhớ rằng nó thực thi câu lệnh và có chi phí |
| Bật raw SQL parameters để dễ tìm mọi vấn đề | Dùng normalized query và dữ liệu an toàn trước |
| SQL nhanh hơn nghĩa HTTP chắc chắn nhanh hơn cùng mức | Đo toàn request và các phần còn lại |
| Một request mẫu nhanh hơn là p95 đã giảm | Xác nhận phân bố qua traffic đại diện |

## 18. Bài thực hành

Dùng một Spring Boot service thử nghiệm có HTTP endpoint, ORM/JDBC và database được quan sát phù hợp. Tạo dữ liệu giả, không tái hiện bằng tải không kiểm soát trên production.

Thực hiện:

1. Chọn một endpoint và mô tả triệu chứng cùng baseline.
2. Thu một trace bình thường và một trace chậm có đủ ngữ cảnh.
3. Vẽ timeline các span chính, đánh dấu phần lồng nhau, song song và phần chưa giải thích.
4. Nhận diện query đơn dài hoặc nhóm query lặp; ghi normalized SQL và số lần gọi.
5. Đối chiếu pool metrics để xem có thời gian chờ trước JDBC không.
6. Nếu có DBM, ghép query sample và đọc bằng chứng database; nếu chưa có, ghi rõ giới hạn.
7. Kiểm tra phần sau query: mapping, lazy loading và tạo response.
8. Chọn một giả thuyết có bằng chứng, thay đổi trong phạm vi thử và đo lại.
9. Xác nhận đúng dữ liệu cùng performance, không chỉ duration của SQL span.
10. Viết báo cáo chỉ rõ điều đã xác nhận, điều còn thiếu và lý do của quyết định tiếp theo.

Bài thực hành đạt mục tiêu khi có thể đi từ “HTTP chậm” đến một lời giải thích theo từng đoạn thời gian, biết đâu là phép đo phía ứng dụng, đâu là bằng chứng phía database và kiểm chứng được tác động của thay đổi lên request thực tế.