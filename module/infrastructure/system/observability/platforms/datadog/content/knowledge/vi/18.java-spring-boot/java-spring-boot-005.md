# Quan sát JDBC, connection pool, Redis và Kafka

Một request Spring Boot có thể đọc Redis, lấy kết nối JDBC, chạy truy vấn rồi gửi sự kiện Kafka. Nếu chỉ xem duration của handler, bạn biết request chậm nhưng chưa biết nó chờ pool, chờ database, chờ cache hay chờ producer hoàn tất gửi.

Datadog Java tracer có thể tạo spans cho những thư viện được hỗ trợ, còn integrations và metrics ứng dụng bổ sung trạng thái pool, database, Redis hoặc Kafka. Hai nguồn này cần được kết hợp: **span client mô tả thao tác từ ứng dụng; nó không tự cung cấp toàn bộ sức khỏe của hệ phụ thuộc**.

Bài học xây dựng cách quan sát bốn nhóm thành phần và một quy trình điều tra xuyên suốt. Tên operation, số lượng span và ranh giới đo phụ thuộc driver, client, framework cùng phiên bản tracer; phải xác nhận trên tổ hợp thực tế.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Tách JDBC API, driver, data access framework và connection pool.
- Phân biệt thời gian acquire connection với thời gian query.
- Đọc Redis spans cùng trạng thái client và Redis server.
- Phân biệt Kafka send, broker acknowledgement, poll, xử lý và commit offset.
- Giải thích lag khác thời gian chờ hoặc thời gian xử lý.
- Kiểm tra context qua đồng bộ, async và messaging.
- Kết hợp traces, metrics cùng logs để kiểm chứng giả thuyết.
- Giữ dữ liệu truy vấn, key và message trong phạm vi được phép.

Chuẩn bị ứng dụng Java/Spring Boot lab có tracer tương thích cùng các nguồn phụ thuộc riêng. Bài không yêu cầu kết nối dữ liệu production hoặc bật mọi tính năng database/messaging bổ sung.

## 2. Một workflow mẫu và các ranh giới

```mermaid
flowchart LR
    H[HTTP handler tạo đơn] --> R[Đọc Redis]
    R --> P[Lấy connection từ pool]
    P --> Q[Thao tác JDBC]
    Q --> K[Kafka producer gửi sự kiện]
    K --> B[Broker]
    B --> C[Consumer nhận và xử lý]
    C --> D[Thao tác phụ thuộc của worker]
```

Sơ đồ là luồng logic giả định. Ứng dụng thật có thể dùng cache miss, transaction, batch, xử lý song song hoặc outbox thay vì thứ tự này.

Cần ghi mốc hoàn tất của handler. Nếu handler kết thúc khi Kafka chấp nhận yêu cầu gửi bất đồng bộ, duration đó không tự bao gồm broker acknowledgement hoặc consumer xử lý xong.

### Ba lớp dữ liệu bổ sung nhau

| Lớp | Ví dụ | Câu hỏi |
| --- | --- | --- |
| Tracing client | JDBC, Redis, Kafka spans được hỗ trợ | Ứng dụng đã làm thao tác gì, mất bao lâu, có lỗi nào được ghi? |
| Metrics ứng dụng/client | Pool active/pending, producer buffer, consumer processing | Tài nguyên hoặc năng lực phía ứng dụng có bị giới hạn không? |
| Telemetry phía hệ phụ thuộc | Database, Redis server, Kafka broker/consumer group | Hệ phía sau đang ở trạng thái nào? |

Có một span không bảo đảm hai lớp còn lại đã được thu thập. Có metrics server cũng chưa chứng minh trace của request đang điều tra đã nối đúng.

## 3. Kiểm tra hỗ trợ theo thư viện thực chạy

Lập inventory:

```text
JDK, Spring Boot và Java tracer.
Spring JDBC/JPA hoặc framework truy cập dữ liệu.
JDBC driver cùng phiên bản.
Connection pool, chẳng hạn HikariCP nếu thực tế dùng.
Redis client, ví dụ Lettuce hoặc Jedis, cùng cách dùng sync/async/reactive.
Kafka client và Spring Kafka nếu có.
Executor, reactive framework và những Java agents/SDK khác.
```

Đối chiếu những integration cùng giới hạn chính thức cho đúng phiên bản. Một thư viện có trong ứng dụng không đồng nghĩa tracer đã instrument mọi cách gọi của nó.

Một wrapper, driver đặc thù, batch API hoặc kiểu reactive có thể có ranh giới khác. Tạo kịch bản lab đi qua đúng đường production cần quan sát, dùng dữ liệu giả và những tài nguyên riêng.

### Cấu hình nền trước khi thử

Xác nhận tracer đã nạp vào đúng JVM, bộ `env`, `service`, `version` đúng và đường Java→Agent→Datadog hoạt động.

Không đổi driver hoặc tăng pool chỉ vì query tìm trace đang lọc sai môi trường. Phân biệt lỗi dữ liệu quan sát với vấn đề thực thi ứng dụng.

## 4. JDBC: biết lớp nào đang được đo

Một đường gọi có thể là:

```text
Repository hoặc service method.
→ ORM/Spring JDBC.
→ lấy connection từ pool.
→ JDBC statement hoặc prepared statement.
→ driver truyền tới database.
→ nhận và xử lý kết quả.
→ trả connection theo lifecycle.
```

Instrumentation JDBC thường tập trung vào những thao tác được hỗ trợ trên đường đó. Ranh giới thực tế cần xác nhận theo driver cùng tracer.

Một span có thể giúp thấy:

- Loại thao tác dữ liệu.
- Tài nguyên hoặc mẫu truy vấn theo cơ chế chuẩn hóa.
- Duration cùng lỗi được ghi nhận.
- Thông tin nhận diện dependency được phép.

Không mặc định nó có thời gian CPU database, execution plan hoặc toàn bộ server wait events. Những nhu cầu đó cần telemetry phía database hoặc khả năng quan sát sâu hơn được cấu hình riêng.

### Query time nhìn từ client không tự là server execution time

Nó có thể bao gồm những phần kết nối, mạng hoặc đọc kết quả theo ranh giới integration. Kết quả trả chậm cũng có thể liên quan kích thước dữ liệu hay cách ứng dụng tiêu thụ.

Không lấy một duration client span rồi khẳng định truy vấn chạy trên database đúng bằng con số đó nếu chưa có bằng chứng server tương ứng.

## 5. Connection pool: acquire wait có thể ở ngoài query span

Pool giữ số connection hữu hạn để tái sử dụng. Khi mọi connection đang bận, một request có thể chờ acquire trước khi statement được thực thi.

Ví dụ:

```text
0–600 ms: chờ lấy connection.
600–680 ms: thao tác JDBC được span đo.
680–700 ms: xử lý và trả kết quả.
```

Nếu JDBC span chỉ bao quanh phần 600–680 ms, bạn thấy query khoảng 80 ms trong handler 700 ms. Khoảng 600 ms chờ không tự biến thành thời gian CPU của handler.

### Những metrics cần xem theo khả năng pool

| Nhóm chỉ số | Câu hỏi |
| --- | --- |
| Active/in-use | Có bao nhiêu connection đang được sử dụng? |
| Idle/available | Còn connection sẵn để cấp không? |
| Pending/waiting | Có bao nhiêu yêu cầu đang chờ acquire? |
| Max/configured limit | Giới hạn pool là gì trong tiến trình đó? |
| Acquire duration | Mất bao lâu để lấy connection? |
| Acquire timeout | Có lần chờ vượt ngân sách không? |
| Usage/hold duration nếu có | Connection bị giữ bao lâu? |

Tên metric, đơn vị và cách xuất phụ thuộc pool cùng pipeline. Một pool có metric trong Micrometer hoặc một registry chưa tự có nghĩa chúng đã được đưa tới Datadog.

Cần cấu hình bridge, exporter, integration hoặc đường metrics được hỗ trợ rồi kiểm tra dữ liệu thực tế. Không mặc định Java tracer tự tạo mọi metric pool.

## 6. Pool đầy chưa chứng minh pool cần tăng

Các giả thuyết có thể gồm:

- Query hoặc transaction giữ connection lâu.
- Lưu lượng tăng vượt khả năng hiện tại.
- Mã giữ connection trong lúc chờ HTTP/Redis hoặc công việc không cần thiết.
- Connection không được trả theo lifecycle đúng.
- Database chỉ xử lý được một mức song song giới hạn.
- Nhiều instance ứng dụng cùng tạo tổng connection quá lớn.

Tăng max pool có thể giảm chờ trong một số điều kiện, nhưng cũng có thể tăng áp lực database và làm mọi query chậm hơn.

### Cần nhìn tổng qua instance

Giả sử có 10 instance và max pool mỗi instance là 20. Năng lực cấu hình có thể cho phép tới khoảng 200 connection theo mô hình đơn giản, chưa kể những nguồn khác.

Nếu tăng lên 40 và scale thành 20 instance:

```text
20 × 40 = 800 connection tiềm năng.
```

Đây là giới hạn cấu hình giả định, không phải số connection chắc chắn được mở hoặc sử dụng. Vẫn cho thấy một thay đổi cục bộ có thể ảnh hưởng tổng hệ phụ thuộc.

Đối chiếu nhu cầu, mức concurrency cùng khả năng nguồn trước khi chọn hành động.

## 7. Đọc SQL và số lần gọi theo công việc

Một request có nhiều JDBC spans có thể phản ánh:

- Nhiều truy vấn được thiết kế.
- N+1 calls hoặc vòng lặp.
- Retry.
- Batch được instrument theo cách riêng.
- Spans trùng do nhiều lớp instrumentation.

Đừng chỉ cộng duration mọi query để suy request time nếu có lồng hoặc song song. Đọc timeline cùng quan hệ.

### Resource truy vấn cần chuẩn hóa

Mẫu SQL ổn định có ích để nhóm các lần thực hiện. Literal theo từng người dùng hoặc đơn hàng có thể tăng cardinality và mang dữ liệu nhạy cảm.

Cơ chế obfuscation hoặc chuẩn hóa phụ thuộc integration. Không mặc định mọi password, comment SQL, giá trị tham số hoặc JDBC URL đã được loại khỏi tất cả bản sao.

Dùng query cùng dữ liệu giả để kiểm tra output trước khi mở rộng. Không bật thu toàn bộ bind values chỉ vì muốn một trace dễ đọc hơn.

## 8. Redis: client, command và kết quả có ý nghĩa khác nhau

Redis có thể được dùng làm cache, kho trạng thái hoặc một cấu trúc khác. Client Java như Lettuce và Jedis có mô hình kết nối cùng API khác nhau.

Một command span có thể cho biết thao tác cùng duration từ phía client theo integration. Nó không tự nói:

- Cache hit hay miss theo ngữ nghĩa nghiệp vụ đã được xác định.
- Redis server có thiếu CPU hay memory không.
- Mọi command trong pipeline có span riêng không.
- Thời gian chờ pool hoặc async được bao quanh theo cách nào.

Cần đọc đúng client version và cách sử dụng sync, async, reactive, pipeline hoặc transaction.

### Cache miss không tự là lỗi Redis

Một lệnh GET trả không có giá trị có thể là miss hợp lệ. Ứng dụng đọc database sau miss là một nhánh nghiệp vụ, không phải mặc định exception hệ thống.

Nếu muốn theo dõi hit/miss, cần một tín hiệu có định nghĩa rõ. Không dùng error count APM thay cho cache miss rate.

### Số command không tự bằng số request

Một HTTP request có thể đọc nhiều key, dùng multi-get hoặc pipeline. Count command theo tracer không tự là count khách hàng hay tác vụ logic.

Đặt tên metric theo đơn vị thật khi sinh metrics từ spans.

## 9. Kết hợp Redis spans với metrics phía client và server

| Lớp | Ví dụ cần xem xét |
| --- | --- |
| Client | Queue lệnh, pool nếu có, timeout, reconnect và event-loop theo khả năng hỗ trợ |
| Redis server | Command rate, kết nối, bộ nhớ, eviction và độ trễ theo cơ chế nguồn |
| Ứng dụng | Hit/miss nghiệp vụ, fallback, số lần gọi Redis mỗi request |
| Tracing | Resource, duration, lỗi cùng quan hệ với database hoặc HTTP handler |

Không mặc định Lettuce và Jedis có cùng pool hoặc cùng ý nghĩa metric. Chỉ chọn những tín hiệu đúng mô hình đang dùng.

### Một vòng tác động có thể xảy ra

```text
Cache hit giảm
→ nhiều request đọc database hơn
→ pool JDBC chịu áp lực
→ handler chờ connection
→ duration toàn request tăng.
```

Đây là một giả thuyết để kiểm tra. Cần bằng chứng hit/miss, lưu lượng database, pool wait cùng timeline; việc Redis xuất hiện cạnh database trên trace chưa đủ chứng minh vòng đó.

Redis memory cao cũng cần bối cảnh cấu hình, eviction cùng workload. Không kết luận có leak chỉ từ một giá trị cao.

## 10. Kafka có nhiều mốc thành công

Một luồng sự kiện có thể có:

```text
t0: ứng dụng gọi producer send.
t1: client chấp nhận vào buffer theo cơ chế của nó.
t2: broker xác nhận theo cấu hình producer.
t3: consumer nhận hoặc poll được record.
t4: xử lý nghiệp vụ hoàn tất.
t5: offset được commit theo chiến lược.
```

Những mốc có thể có thứ tự cùng tương tác khác tùy thiết kế; ví dụ commit trước xử lý là một lựa chọn khác với commit sau xử lý.

Một producer span có thể đo tới một mốc theo integration. Không đọc duration mà chưa biết nó kết thúc khi enqueue, callback hay trạng thái gửi nào.

### Broker acknowledgement chưa là nghiệp vụ hoàn tất

Producer nhận kết quả phù hợp không chứng minh email đã gửi, đơn hàng đã xử lý hoặc consumer đã commit.

Ngược lại, HTTP handler có thể đã trả thành công trước `t2`. Nếu mục tiêu người dùng cần `t4`, cần dữ liệu kết quả cùng thời gian toàn hành trình riêng.

### Kafka guarantee khác telemetry guarantee

Một chế độ idempotence hoặc transaction của Kafka không tự làm mọi span, log và metric của đường quan sát có exactly-once delivery. Mỗi hệ có phạm vi đảm bảo riêng cần được xác nhận.

## 11. Producer: phân biệt buffer, gửi và phản hồi

Khi producer chậm hoặc lỗi, xem những dữ liệu được client hỗ trợ:

- Thời gian chờ đưa dữ liệu vào buffer hoặc lấy metadata.
- Mức sử dụng buffer.
- Tốc độ record/request gửi.
- Retry, lỗi và request latency.
- Trạng thái kết nối hoặc giới hạn phía broker.
- Callback/future hoàn tất cùng lỗi mà ứng dụng đã xử lý.

Tên cùng đơn vị metrics cần theo client và phiên bản. Không dựng một tên metric Datadog bằng cách đoán từ bảng khái niệm.

### Không block handler chỉ để span nhìn đồng bộ

Gọi chờ future có thể đổi latency cùng hành vi của ứng dụng. Nếu sản phẩm thiết kế gửi bất đồng bộ, instrumentation phải phản ánh mốc đó đúng, không ép `get()` hoặc `join()` để có một cây trace dễ đọc.

Khi cần đo thời gian đến broker acknowledgement, dùng cơ chế hỗ trợ cùng lifecycle callback/future phù hợp và thử lỗi.

### Payload và key không nên được ghi mặc định

Message value hoặc key có thể chứa dữ liệu nghiệp vụ, token hoặc định danh nhạy cảm. Header cũng cần chính sách riêng.

Context tracing nên dùng cơ chế propagation được hỗ trợ, không cần đưa toàn payload vào span. Kiểm tra cấu hình thực tế trước khi cho phép thu field chi tiết.

## 12. Consumer: poll không đồng nghĩa xử lý xong

Một client có thể poll một batch, xử lý từng record, chuyển sang executor rồi commit theo nhiều chiến lược.

Cần biết spans đang biểu diễn:

```text
Hoạt động poll.
Một batch được nhận.
Một message được xử lý.
Một listener invocation.
Công việc nền sau khi listener đã trả về.
```

Không mặc định mỗi span luôn tương đương một message hoàn tất.

### Ranh giới commit cần được ghi

Một offset commit giúp consumer group quản lý tiến độ theo cơ chế Kafka. Nó không tự chứng minh mọi side effect nghiệp vụ đã hoàn tất đúng trong mọi chiến lược.

Nếu listener trả trước khi công việc async xong, span kết thúc lúc trả có thể không bao phủ phần xử lý thực. Nếu exception bị xử lý bởi retry hoặc error handler, trạng thái cuối cũng cần được đọc theo framework.

### Rebalance và redelivery

Một công việc có thể được xử lý lại sau lỗi hoặc thay đổi group theo thiết kế. Hai span tương tự chưa tự là duplicate instrumentation.

Dùng metadata topic/partition/offset phù hợp khi có quyền, cùng hợp đồng xử lý để phân biệt. Không đặt offset từng record thành tag của mọi metric.

## 13. Consumer lag không phải thời gian chờ tính bằng giây

Lag thường liên quan chênh lệch offset theo cách công cụ đo cho một consumer group và partition. Nó là một đại lượng tiến độ, không tự là elapsed duration của một message.

Phải xác định:

- Group nào?
- Topic và partition nào?
- Offset nguồn nào được dùng làm mốc?
- Offset committed hay vị trí khác của consumer?
- Dữ liệu được thu lúc nào?

Một aggregate sum nói về tổng đơn vị tồn theo mô hình. Max giúp tìm partition chậm. Avg có thể che một partition bị kẹt.

### Cùng lag, thời gian có thể khác

Lag 10.000 với tốc độ xử lý cao có ý nghĩa khác lag 10.000 ở partition gần như không tiến.

Mô hình xả backlog đơn giản:

```text
Backlog: 10.000 đơn vị theo định nghĩa đã chọn.
Dữ liệu mới đến: 400 đơn vị/giây.
Hoàn thành: 500 đơn vị/giây.

Thời gian xả gần đúng = 10.000 / (500 - 400) = 100 giây.
```

Mô hình cần cùng đơn vị, năng lực ổn định và phạm vi phù hợp. Partition skew, batch, retry cùng những điều kiện khác có thể làm thực tế khác.

Không lấy lag chia throughput một cách tùy ý rồi gọi đó là thời gian chờ chính xác của từng message.

### Có thể cần tuổi message hoặc kết quả nghiệp vụ

Nếu cần thời gian từ phát sinh tới hoàn tất, dùng những timestamp cùng ranh giới đã được thiết kế, hiểu đồng hồ và cơ chế Kafka timestamp liên quan.

Consumer lag thấp không đủ chứng minh side effect ngoài Kafka đã hoàn tất hoặc người dùng đã thấy kết quả.

## 14. Context qua Kafka cần được kiểm chứng riêng

Instrumentation producer/consumer được hỗ trợ có thể truyền và nhận context qua metadata message theo cơ chế của tracer.

Cần xác nhận:

- Producer thực sự inject context ở đường gửi đang dùng.
- Những lớp serialize, middleware hoặc forwarding có giữ metadata cần thiết không.
- Consumer extract theo format tương thích.
- Batch, retry và async có quan hệ đúng.
- Các service vẫn giữ riêng `env`, `service`, `version` của chúng.

Một mô hình producer→consumer có thể dùng parent hoặc những liên kết được hỗ trợ theo integration. Không ép một cách biểu diễn duy nhất lên mọi consumer batch và workflow.

Nếu producer trace hết trước khi consumer bắt đầu, điều đó không tự là lỗi: xử lý nền có thời gian cùng vòng đời khác request đồng bộ.

Không tự sửa trace ID để nối hai cây. Kiểm context cùng API propagation được hỗ trợ.

## 15. Cùng một dấu hiệu chậm có thể đến từ những chặng khác nhau

| Quan sát | Giả thuyết cần kiểm tra |
| --- | --- |
| Handler dài, query span ngắn | Pool wait, xử lý chưa instrument, async hoặc tài nguyên khác |
| Query client span dài | Database, mạng, đọc kết quả hoặc ranh giới driver |
| Redis span dài nhưng server load bình thường | Client queue/pool, đường mạng, event-loop hoặc thiếu telemetry nguồn |
| Producer send chậm | Buffer, metadata, broker, kết nối hoặc cách chờ future |
| Consumer lag tăng, processing spans chậm | Năng lực xử lý, phụ thuộc downstream hoặc retry |
| Lag tăng nhưng spans xử lý nhanh | Chưa đủ consumer, partition skew, poll/commit hoặc gaps coverage |
| Mọi client latency tăng cùng lúc | Tài nguyên JVM, mạng chung, runtime pause hoặc yếu tố chung |

Bảng không ánh xạ chắc chắn hình dạng thành một nguyên nhân. Chọn dữ liệu có thể phân biệt giữa những giả thuyết đang cạnh tranh.

Đừng chỉ mở bản đồ dependency rồi dừng ở node đầu tiên có màu lỗi. Node đó có thể là nơi chịu tác động từ phía sau.

## 16. Một tình huống điều tra xuyên suốt

Giả sử sau rollout, checkout P95 tăng. Redis calls nhiều hơn, database spans trong những trace mẫu vẫn tương đối ngắn, pool pending tăng và Kafka consumer phía sau tích lag.

Một trình tự có căn cứ:

1. Xác nhận cùng production, service, resource và cửa sổ.
2. Kiểm tra version mới có traffic cùng loại với bản cũ không.
3. Đối chiếu hit/miss cùng số calls Redis trên mỗi loại request.
4. Kiểm tra pool acquire và thời gian giữ connection, không chỉ query duration.
5. Xem transaction có giữ connection trong lúc chờ một thao tác khác không.
6. Đọc producer result để biết sự kiện được gửi ở mốc nào.
7. Phân tích consumer lag theo group/partition cùng tốc độ xử lý và commit.
8. Mở traces/logs mẫu để nối những nhận định có context thật.

Có thể tồn tại nhiều vấn đề cùng lúc hoặc một yếu tố chung. Kafka lag không tự là hậu quả trực tiếp của pool nếu chưa có bằng chứng workflow cùng thời gian.

### Sau hành động

Xác nhận:

- Request, error và duration của checkout phù hợp.
- Pool pending và acquire wait giảm theo điều kiện đã xác định.
- Redis hoặc database không nhận tải bất thường mới.
- Producer cùng consumer tiếp tục xử lý đúng.
- Backlog được xả và kết quả nghiệp vụ hoàn tất.

Một handler nhanh trở lại nhưng consumer vẫn tồn việc cũ chưa đủ để kết luận toàn hành trình đã phục hồi.

## 17. Thiết kế lab có câu trả lời biết trước

Dùng dependency riêng, dữ liệu giả và tập thao tác nhỏ:

| Kịch bản | Điều muốn quan sát |
| --- | --- |
| Cache hit | Redis thao tác cùng nhánh không cần database theo thiết kế |
| Cache miss | Redis cùng bước đọc database tương ứng |
| Query thành công | Span và thuộc tính phù hợp, không lộ dữ liệu |
| Pool chờ trong lab | Acquire wait khác query time, trạng thái pool rõ |
| Redis lỗi được kiểm soát | Client error cùng fallback theo ứng dụng |
| Kafka gửi và broker phản hồi | Mốc hoàn tất theo callback/future và producer spans |
| Consumer xử lý chậm | Processing time, lag cùng thời gian hoàn tất khác nhau |
| Consumer retry | Attempt, exception và kết quả cuối có thể phân biệt |
| Async song song | Context không rò giữa những request độc lập |

Không làm đầy database hay dừng broker dùng chung để thử. Chọn lỗi có kiểm soát trên tài nguyên lab, giới hạn số record cùng điều kiện kết thúc.

Nếu cần gây chờ pool, thiết kế một tình huống nhỏ có thể giải thích. Không giữ connection vô hạn hoặc tạo tải không giới hạn chỉ để làm biểu đồ nổi bật.

## 18. Kiểm chứng từ code tới Datadog

Với mỗi kịch bản:

1. Ghi request/message lab cùng mốc UTC.
2. Xác nhận code thật đi qua nhánh dự kiến.
3. Kiểm tracer và integration trên đúng JVM.
4. Xem lỗi export, Agent cùng đường ingestion nếu dữ liệu chưa tới.
5. Tìm trace đúng env/service/version/time.
6. Đọc operation, resource, parent cùng duration từng span liên quan.
7. Đối chiếu metrics client/pool/server trong cùng scope.
8. Kiểm log có context phù hợp nếu đã cấu hình.
9. Ghi những phần chưa được instrument hoặc không còn do sampling/retention.

Một span mẫu có ích cho cơ chế cụ thể, không tự đại diện tỷ lệ toàn lưu lượng. Metrics tổng hợp cũng cần được xác nhận nguồn cùng độ bao phủ, không suy từ số trace được tìm.

Nếu integration không hỗ trợ ranh giới cần thiết, cân nhắc bổ sung instrumentation hoặc metric theo mục tiêu và đo overhead. Tránh span trùng cùng những tự động đã có.

## 19. Quản lý tags, tên và dữ liệu nhạy cảm

Giữ ổn định:

```text
Service, env và version theo từng ứng dụng.
Resource HTTP theo route template.
Danh tính dependency theo cơ chế hỗ trợ.
Tên operation hoặc loại công việc hữu hạn.
Nhóm kết quả có định nghĩa rõ.
```

Cần chọn lọc:

- SQL literal, parameter và JDBC URL.
- Redis key/value và command arguments.
- Kafka message value, key và headers.
- Request hoặc user IDs trong các thuộc tính.

Một field chi tiết được phép trong trace không tự phù hợp làm tag custom metrics. Topic, group, partition cũng cần đánh giá cardinality và phạm vi khi dùng để nhóm số liệu.

Không tự xóa mọi danh tính đích để giảm số node, vì có thể mất khả năng phân biệt database, cache hoặc cluster đang lỗi. Chọn mapping có hợp đồng và kiểm chứng những đối tượng cần khác vẫn khác.

## 20. Mức sử dụng và overhead của nhiều integration

Một request có nhiều thao tác tạo nhiều spans. Số calls có thể tăng theo vòng lặp, retry, batch hoặc thay đổi cache hit.

Đánh giá:

```text
Span mỗi loại công việc.
Kích thước thuộc tính và lỗi.
CPU/RAM ứng dụng cùng Agent.
Queue/export và dữ liệu bị bỏ ngoài dự kiến.
Ingestion, index cùng custom metrics bổ sung.
Các integrations server hoặc tính năng sâu hơn được bật.
```

Bật tracing JDBC không tự bật mọi sản phẩm quan sát database. Thu Kafka client spans không tự có mọi broker metrics. Mỗi phần cần phạm vi sử dụng cùng trách nhiệm rõ.

Không đưa tỷ lệ overhead hoặc công thức hóa đơn chung cho mọi tổ hợp. Đo workload đại diện và xác nhận các lựa chọn sản phẩm trong organization.

## 21. Mẫu hồ sơ phụ thuộc Java

```text
Ứng dụng / env / version:
JDK, Spring Boot và Java tracer:
Workload hoặc resource cần bảo vệ:

JDBC:
- Framework, driver, database và phiên bản
- Pool, max, acquire wait cùng nguồn metrics
- Ranh giới query span đã xác nhận

Redis:
- Client, phiên bản, sync/async/reactive
- Pool/queue theo mô hình thật
- Cache hit/miss cùng telemetry server nếu có

Kafka:
- Client/framework, group, topic phạm vi lab
- Mốc producer hoàn tất
- Đơn vị consumer span và chiến lược xử lý/commit
- Lag cùng thời gian hoàn tất cần phân biệt
- Context propagation đã thử

Kịch bản thử cùng mốc UTC:
Trace / logs / metrics đã đối chiếu:
Dữ liệu nhạy cảm cần loại:
Tag và cardinality:
Giới hạn coverage hoặc sampling:
Tài nguyên cùng mức sử dụng:
Bước kiểm tra tiếp theo:
```

Mẫu là ghi chú vận hành, không phải schema cấu hình tracer. Không điền credential nguồn hoặc payload thật vào hồ sơ.

## 22. Bài tập thực hành tư duy

Một request có handler duration 900 ms nhưng JDBC span 80 ms. Pool pending tăng. Redis miss cao hơn và số query mỗi request tăng. Handler gửi Kafka bất đồng bộ rồi trả 200; phía consumer lag tiếp tục tăng. Người vận hành chỉ tăng max pool và nói rằng Kafka chắc chắn đã xử lý xong vì producer không ném exception.

Hãy trả lời:

1. Những thời gian nào có thể nằm ngoài JDBC span?
2. Vì sao Redis miss có thể liên quan tải database nhưng vẫn cần bằng chứng?
3. Cần kiểm tra gì trước khi tăng max pool?
4. Nếu tăng replica cùng max pool, tổng connection tiềm năng thay đổi ra sao?
5. Producer call không ném exception xác nhận mốc nào theo API và chưa xác nhận những mốc nào?
6. Consumer lag cần được đọc theo group/partition cùng offset nào?
7. Dữ liệu nào xác nhận công việc nghiệp vụ thực sự hoàn tất?
8. Sau hành động, những hệ quả nào cần được theo dõi ngoài latency HTTP?

Bài làm đạt yêu cầu khi tách pool, query, cache và các mốc Kafka; không dùng một span hoặc HTTP 200 để kết luận toàn hành trình khỏe.

## 23. Tự kiểm tra

1. JDBC framework, driver và connection pool có những trách nhiệm nào khác nhau?
2. Vì sao acquire wait có thể dài trong khi query span ngắn?
3. Client duration có tự là server execution time không?
4. Redis cache miss khác lỗi command như thế nào?
5. Lettuce, Jedis, pipeline và reactive usage cần được kiểm riêng ở những ranh giới nào?
6. Kafka enqueue, broker acknowledgement, processing và offset commit khác nhau về kết quả ra sao?
7. Vì sao lag không tự là số giây người dùng chờ?
8. Context qua messaging và async cần những bằng chứng nào để nối đúng?
9. Những dữ liệu nào cần kết hợp để xác nhận tác động cùng phục hồi mà vẫn kiểm soát dữ liệu nhạy cảm và mức sử dụng?

Hãy trả lời bằng một workflow cụ thể và mốc bắt đầu/kết thúc của từng phép đo. Quan sát phụ thuộc có giá trị khi traces chỉ rõ công việc, metrics giải thích trạng thái tài nguyên và kết quả nghiệp vụ xác nhận điều người dùng thực sự nhận được.
