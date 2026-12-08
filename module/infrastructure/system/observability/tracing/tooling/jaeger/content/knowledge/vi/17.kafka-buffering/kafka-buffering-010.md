# Phát lại dữ liệu, span trùng và tính lặp lại an toàn của backend

Kafka thường được đặt giữa Collector nhận telemetry và dịch vụ ghi trace vào Jaeger. Tầng đệm này hấp thụ burst, tách tốc độ gửi của ứng dụng khỏi tốc độ ghi storage và giữ message trong thời gian backend tạm thời gián đoạn. Tuy nhiên, khi consumer khởi động lại, offset được tua về trước hoặc batch được gửi lại sau timeout, cùng một span có thể được xử lý nhiều lần. Nếu backend không ghi lặp lại an toàn, replay có thể tạo dữ liệu trùng, làm sai kết quả truy vấn hoặc tăng chi phí lưu trữ.

Trong Jaeger v2, trace đi qua OpenTelemetry Collector pipeline và được ghi vào storage thông qua exporter hoặc storage component phù hợp. Kafka là tầng đệm vận chuyển; nó không tự bảo đảm thao tác ghi vào OpenSearch, Elasticsearch hay backend khác chỉ xảy ra đúng một lần. Cần thiết kế rõ semantics của offset, retry, xác nhận ghi bền vững và định danh span. Bài viết giải thích cách phát lại dữ liệu Kafka, nhận diện span trùng và xây dựng quy trình idempotent để replay không làm hỏng dữ liệu trace.

## 1. Luồng Kafka buffering và vị trí phát sinh bản ghi trùng

Một kiến trúc tham khảo dùng Collector upstream ghi OTLP spans vào Kafka, sau đó một consumer đọc topic và chuyển dữ liệu sang Jaeger v2:

```mermaid
flowchart LR
    A["Ứng dụng / OTLP"] --> B["Collector nhận telemetry"]
    B --> C["Kafka exporter"]
    C --> D["Kafka topic"]
    D --> E["Kafka receiver / consumer"]
    E --> F["Jaeger v2 pipeline"]
    F --> G["Storage exporter"]
    G --> H["Jaeger storage"]
    H --> I["Jaeger Query / UI"]
```

Kafka giữ message theo partition và offset. Consumer group theo dõi offset đã commit cho từng partition. Bản ghi trùng có thể xuất hiện khi producer gửi lại message sau timeout, consumer ghi storage thành công nhưng dừng trước khi commit offset, consumer commit trước khi storage ghi bền vững, người vận hành tua offset, consumer group replay riêng đọc lại topic, hoặc tầng upstream retry batch sau partial success.

Phải phân biệt message Kafka trùng với span trùng. Một message có thể chứa nhiều span; hai message khác offset có thể chứa cùng trace ID và span ID. Ngược lại, một trace có nhiều span hợp lệ, cùng service và operation nhưng có span ID khác nhau. Không thể phát hiện trùng chỉ bằng tên operation, timestamp gần nhau hoặc trace ID.

## 2. Định danh một span và phân biệt với message Kafka

Một span thuộc về một trace. Định danh thường dùng để nhận biết cùng một span là cặp:

```text
(trace_id, span_id)
```

Trong hệ thống nhiều tenant hoặc nhiều namespace lưu trữ chung, cần thêm phạm vi tenant nếu backend phân vùng dữ liệu theo tenant:

```text
(tenant_id, trace_id, span_id)
```

Các thuộc tính sau không phải khóa nhận diện span đáng tin cậy khi đứng riêng:
- `service.name`: một service tạo ra rất nhiều span.
- `span.name` hoặc operation: nhiều request có cùng tên thao tác.
- `start_time`: nhiều span có thể bắt đầu cùng thời điểm hoặc timestamp có độ phân giải giới hạn.
- `parent_span_id`: nhiều span con có thể cùng parent.
- Kafka offset: xác định vị trí message trong một partition, không xác định danh tính span.

Một trace có nhiều span cùng service và cùng operation là bình thường. Hai span có cùng trace ID nhưng span ID khác nhau cũng là bình thường. Chỉ khi cặp trace ID và span ID trùng nhau trong cùng phạm vi dữ liệu mới có cơ sở xem đó là cùng một span được gửi lại.

Nếu cùng định danh nhưng payload khác nhau, không nên tự động ghi đè mà không điều tra. Có thể ứng dụng đã tạo lại span sai cách, instrumentation sửa dữ liệu sau lần export đầu, hoặc một tầng chuyển đổi đã thay đổi attributes. Hãy so sánh start/end time, parent span ID, kind, status, attributes và events để xác định đây là bản gửi lại của cùng payload hay xung đột dữ liệu.

## 3. Kafka bảo đảm điều gì và không bảo đảm điều gì?

Kafka lưu message theo partition và đánh số offset tăng dần. Consumer group theo dõi offset đã commit cho từng partition. Ba semantics thường được nhắc tới:

| Semantics | Thứ tự thao tác | Rủi ro chính |
|---|---|---|
| At-most-once | Commit offset trước khi xử lý hoặc ghi storage | Message có thể mất nếu tiến trình dừng trước khi ghi |
| At-least-once | Ghi storage trước rồi mới commit offset | Message có thể được đọc lại và tạo duplicate |
| Exactly-once trong Kafka | Transaction phối hợp đọc/ghi giữa các topic Kafka theo khả năng hỗ trợ | Không tự bao phủ thao tác ghi vào storage bên ngoài Kafka |

Với trace, at-least-once thường dễ kiểm soát hơn khi mất dữ liệu không thể chấp nhận. Đổi lại, storage sink phải xử lý được việc một span được gửi lại. Nếu commit offset trước khi xác nhận storage, có thể mất span. Nếu xác nhận storage rồi mới commit, có thể replay span sau sự cố. Idempotency ở sink giúp biến lần ghi lại thành thao tác an toàn.

Producer idempotence cũng có phạm vi riêng. Cấu hình producer idempotent giúp xử lý một số lần retry do producer gửi lại trong cùng session/sequence mà không tạo duplicate ở Kafka log theo semantics của broker. Nó không loại bỏ duplicate do ứng dụng tạo message mới, consumer replay offset cũ hoặc thao tác ghi storage được thực hiện lại.

Kafka transactions có thể bảo đảm một nhóm thao tác đọc và ghi Kafka theo semantics giao dịch. Nhưng khi consumer ghi OpenSearch, Elasticsearch hoặc Jaeger storage, thao tác bên ngoài đó không tự tham gia transaction của Kafka. Muốn có exactly-once xuyên hai hệ thống cần một giao thức phối hợp mà cả hai phía hỗ trợ; trong thực tế, sink idempotent thường đơn giản và đáng tin cậy hơn.

## 4. Offset, partition và consumer group khi replay

Offset là vị trí message trong một partition. Một topic có nhiều partition nên không có một offset duy nhất đại diện cho toàn topic. Khi replay, phải xác định partition và khoảng offset cần đọc.

Consumer group có offset riêng cho từng partition. Khi tua offset về trước, group sẽ đọc lại message từ vị trí đó. Nếu consumer live đang hoạt động, cần pause hoặc dừng nhóm đúng cách trước khi thay đổi offset để tránh consumer khác tiếp tục commit vị trí mới và ghi đè mục tiêu replay.

Một consumer group replay riêng có thể đọc lại dữ liệu mà không thay đổi offset của nhóm live. Tuy nhiên, nhóm replay và nhóm live có thể cùng ghi vào một storage. Khi đó, cùng một span có thể được ghi hai lần. Tách consumer group chỉ cô lập tiến độ đọc; nó không tự chống duplicate ở backend.

Trước khi replay, xác định topic, partition, offset bắt đầu và kết thúc, consumer group, trạng thái consumer live, backend đích, chính sách idempotency, cách xác minh số message/span và cách dừng replay. Ghi lại committed offset trước khi thao tác.

Không dùng `latest` nếu mục tiêu là phục hồi dữ liệu cũ; `latest` bắt đầu từ vị trí mới nhất theo semantics của consumer. Không dùng `earliest` tùy tiện vì có thể đọc lại toàn bộ dữ liệu còn retention, tạo lượng lớn duplicate và tải backend.

## 5. Khi nào cần phát lại dữ liệu?

Replay thường cần thiết khi backend storage ngừng hoạt động lâu hơn thời gian retry của exporter; mapping hoặc quyền truy cập đã được sửa; consumer bị lỗi xử lý; cần xác minh dữ liệu sau thay đổi pipeline; dữ liệu được chuyển từ topic cũ sang topic mới; hoặc một khoảng trace cần được nạp lại sau sự cố mất index.

Trước khi replay, xác nhận message còn trong retention của Kafka. Nếu dữ liệu đã hết retention hoặc topic compacted đã loại bỏ message cũ, tua offset không thể khôi phục các span không còn trong log. Nếu storage đã nhận một phần batch trước sự cố, replay toàn bộ batch có thể gửi lại cả span đã thành công.

Không replay trực tiếp toàn bộ topic chỉ vì một trace không tìm thấy trong Jaeger. Trước tiên xác minh lỗi nằm ở consumer, exporter hay storage; trace có thể đã bị sampling, filter, sai time range hoặc propagation. Replay dữ liệu đã lưu không thể tạo lại span chưa từng được export.

## 6. Vì sao replay tạo span trùng?

Một tình huống phổ biến:

1. Consumer đọc message ở partition 2, offset 850.
2. Consumer gửi span tới Jaeger storage.
3. Backend ghi thành công document.
4. Consumer dừng trước khi commit offset 851.
5. Consumer group khởi động lại và đọc lại offset 850.
6. Cùng span được gửi tới storage lần thứ hai.

Đây là cửa sổ lỗi giữa thao tác ghi storage và commit offset. Không thể loại bỏ cửa sổ này chỉ bằng cách đổi thứ tự commit. Commit trước storage có thể gây mất dữ liệu; commit sau storage tạo khả năng ghi lặp. Cách xử lý thông dụng là chấp nhận at-least-once và làm thao tác ghi sink idempotent.

Một tình huống khác là operator chạy consumer group replay độc lập. Nhóm live đã ghi offset 850, nhưng nhóm replay cũng đọc offset 850 và gửi cùng span vào backend. Cả hai consumer đều hoạt động đúng theo offset riêng của chúng; duplicate xuất hiện vì cùng dữ liệu được xử lý hai lần.

Ngoài ra, producer có thể gửi cùng payload hai lần với hai Kafka offset khác nhau. Do đó, offset không thể thay thế trace ID/span ID khi nhận diện duplicate ở storage.

## 7. Thiết kế idempotency ở storage sink

Một thao tác ghi idempotent có kết quả tương đương khi thực hiện một lần hoặc nhiều lần với cùng dữ liệu. Với span bất biến, một thiết kế thường dùng là định danh document ổn định từ trace ID và span ID, sau đó ghi theo semantics upsert hoặc overwrite có kiểm soát.

Khái niệm khóa:

```text
document_key = tenant_id + ":" + trace_id + ":" + span_id
```

Nếu cùng span được gửi lại với cùng payload, backend có thể cập nhật đúng document hiện hữu thay vì tạo document mới, miễn là storage integration hỗ trợ deterministic document ID. Nếu không có tenant, phạm vi key cần khớp cách Jaeger tổ chức index và phân vùng dữ liệu.

Không tự thay đổi document ID của index do Jaeger quản lý. Jaeger storage plugin quyết định schema, index, ID và cách Query tải trace. Nếu ghi trực tiếp vào OpenSearch/Elasticsearch với ID tự chọn, có nguy cơ tạo document không tương thích khiến Jaeger Query không đọc được. Hãy dùng storage plugin/API được hỗ trợ hoặc một sink trung gian có hợp đồng rõ ràng.

Cần xác minh với đúng phiên bản backend và Jaeger: storage plugin có dùng ID ổn định cho span hay tạo ID ngẫu nhiên; thao tác ghi là create, index, update hay bulk; gửi lại cùng span có overwrite, conflict hay tạo document mới; partial bulk failure được báo cáo và retry như thế nào; Query có thể nhìn thấy duplicate không; và có API được hỗ trợ để kiểm tra hoặc sửa dữ liệu trùng không.

Không giả định OpenSearch/Elasticsearch tự loại duplicate theo trace ID. Hai document có cùng trace ID vẫn có thể là hai document hợp lệ vì một trace chứa nhiều span. Deduplication phải dựa trên danh tính span và semantics ghi cụ thể.

## 8. Xử lý khi cùng span ID có payload khác nhau

Nếu cùng cặp `(trace_id, span_id)` xuất hiện với payload khác nhau, cần có chính sách xung đột. Có thể so sánh fingerprint được tính từ các trường bất biến như start time, end time, parent span ID, span kind và nội dung attributes/events sau chuẩn hóa.

Các hướng xử lý:
- **Payload giống nhau:** có thể coi là retry/replay của cùng span và ghi idempotent.
- **Payload khác ở trường không quan trọng:** xác định tầng nào chuẩn hóa hoặc bổ sung metadata; không tự động chọn bản mới nhất nếu không có quy tắc.
- **Payload khác ở thời gian hoặc parent:** xem như xung đột dữ liệu cần điều tra; cùng ID nhưng cấu trúc khác có thể làm trace sai.
- **Tenant khác nhau:** không gộp hai bản ghi nếu tenant là một phần của phạm vi định danh.
- **Schema khác phiên bản:** cần migration/normalization rõ ràng trước khi replay.

Không dùng timestamp nhận tại Kafka hoặc thời điểm replay để quyết định bản nào đúng. Replay có thể xảy ra nhiều giờ sau khi span được tạo. Dùng timestamp gốc của span và metadata phiên bản schema để điều tra. Nếu cần giữ cả hai bản để phân tích, lưu bản lỗi vào DLQ hoặc kho cách ly, không ghi đè dữ liệu chính một cách âm thầm.

## 9. Thứ tự ghi storage và commit offset

Consumer phải phối hợp giữa thao tác ghi sink và commit offset. Với at-least-once, thứ tự điển hình là:

```mermaid
sequenceDiagram
    participant K as Kafka
    participant C as Consumer
    participant S as Jaeger storage
    K->>C: Đọc message tại offset N
    C->>S: Ghi span / batch
    S-->>C: Xác nhận ghi bền vững
    C->>K: Commit offset N+1
    Note over C,S: Nếu crash trước commit, message có thể được đọc lại
```

Nếu crash sau khi storage xác nhận nhưng trước commit, message được replay. Sink idempotent giúp lần ghi lại không tạo bản ghi mới. Nếu commit offset trước khi storage xác nhận, crash hoặc lỗi ghi có thể làm mất dữ liệu vì Kafka nghĩ message đã được xử lý.

“Storage xác nhận” cần được hiểu theo semantics của backend. HTTP response nhận được không nhất thiết có nghĩa mọi item trong bulk đã ghi thành công. Consumer chỉ nên commit khi exporter xác định batch thành công theo hợp đồng của component, bao gồm xử lý partial failure. Nếu exporter chỉ trả lỗi tổng hợp, cần hiểu nó phản ánh cả batch hay chỉ một phần.

Không phải mọi Kafka receiver/Collector exporter cho phép điều khiển commit offset ở mức từng span. Một số component quản lý offset nội bộ sau khi xử lý batch. Hãy kiểm tra semantics của phiên bản receiver và sink đang dùng; không áp dụng pseudo-code trên như cấu hình trực tiếp nếu component không cung cấp hook tương ứng.

## 10. Partition key và thứ tự span

Producer có thể chọn partition dựa trên key. Với trace, dùng trace ID làm key có thể đưa các message thuộc cùng trace vào cùng partition, giúp giữ thứ tự message theo partition và hỗ trợ định tuyến một trace tới cùng consumer trong một consumer group.

Tuy nhiên, thứ tự đến không đồng nghĩa thứ tự thời gian span. Span con có thể được export trước span cha; batch, retry và tác vụ bất đồng bộ làm thứ tự message khác thứ tự start/end. Jaeger dựa vào trace ID, span ID, parent relationship và timestamp để dựng trace; không nên phụ thuộc vào thứ tự message để xác định cây span.

Cần lưu ý:
- Nếu mỗi message chứa nhiều trace, key phải được chọn theo cấu trúc payload hoặc chiến lược partitioning thực tế.
- Tăng số partition có thể làm thay đổi kết quả băm key cho message mới; các span của một trace đang hoạt động có nguy cơ đi tới partition khác nếu topology thay đổi giữa chừng.
- Một partition chỉ được một consumer trong cùng group xử lý tại một thời điểm, nhưng consumer group khác vẫn có thể đọc lại cùng message.
- Kafka đảm bảo thứ tự trong một partition, không đảm bảo thứ tự toàn topic.
- Không dùng compacted topic với key chỉ là trace ID nếu cần giữ mọi span; compaction có thể loại các message cũ cùng key.

Đối với topic span bất biến, retention theo thời gian với `cleanup.policy=delete` thường phù hợp hơn compaction theo trace ID. Nếu cần compact một topic trạng thái riêng, phải xác định rõ key biểu diễn bản ghi trạng thái nào, không áp dụng trực tiếp cho luồng span cần giữ từng message.

## 11. Cấu hình producer và consumer minh họa

Producer nên dùng xác nhận ghi phù hợp với độ bền của Kafka và idempotence để giảm duplicate do retry ở tầng producer. Ví dụ cấu hình khái niệm:

```properties
acks=all
enable.idempotence=true
retries=2147483647
max.in.flight.requests.per.connection=5
compression.type=zstd
```

Các giá trị cụ thể cần phù hợp phiên bản Kafka, client và yêu cầu latency. `acks=all` chỉ có ý nghĩa cùng cấu hình replication và `min.insync.replicas` của topic/broker; nếu ISR không đủ, producer có thể nhận lỗi thay vì ghi với độ bền mong muốn. Idempotent producer không xử lý duplicate do replay ở consumer.

Consumer cần commit offset sau khi sink xác nhận batch thành công nếu muốn at-least-once. Cách commit, auto-commit và xử lý rebalance phụ thuộc receiver/client. Không bật auto-commit một cách mù quáng khi việc ghi Jaeger storage có thể kéo dài hơn chu kỳ commit.

Ví dụ một số thuộc tính consumer cần đánh giá:

```properties
enable.auto.commit=false
isolation.level=read_committed
max.poll.records=500
```

`read_committed` chỉ cần khi producer dùng Kafka transactions và consumer cần bỏ qua các transaction chưa commit hoặc đã abort. Nó không làm thao tác ghi OpenSearch/Elasticsearch trở thành exactly-once. `max.poll.records` và thời gian xử lý phải phù hợp `max.poll.interval.ms`; nếu xử lý storage quá lâu, consumer có thể bị coi là không hoạt động, partition được rebalance và message có thể được xử lý lại.

Các đoạn trên là ví dụ thuộc tính Kafka client, không phải cấu hình Jaeger v2 đầy đủ. Tên trường và cách truyền cấu hình phụ thuộc Kafka receiver/exporter đang được đóng gói trong Collector distribution.

## 12. Quy trình replay an toàn trong production

Trước khi replay, xác định phạm vi và ngăn hai consumer cùng xử lý dữ liệu theo cách ngoài dự kiến.

1. **Xác nhận nguyên nhân:** biết rõ vì sao dữ liệu cần phát lại và backend đã sẵn sàng chưa.
2. **Chụp trạng thái offset:** ghi lại committed offset theo từng partition và consumer group.
3. **Xác định khoảng replay:** chọn partition, start offset và end offset; tránh tua toàn topic nếu chỉ một khoảng lỗi.
4. **Kiểm tra retention:** xác nhận các message còn tồn tại và topic chưa compact mất dữ liệu.
5. **Kiểm tra consumer live:** pause hoặc cô lập nhóm phù hợp để tránh race khi thay đổi offset.
6. **Chọn cách replay:** dùng nhóm replay riêng hoặc topic replay tách biệt; hiểu rằng nhóm riêng vẫn có thể tạo duplicate ở sink.
7. **Kiểm tra idempotency:** xác minh storage xử lý cùng trace ID/span ID như thế nào.
8. **Chạy thử nhỏ:** replay một partition hoặc một khoảng offset ngắn, kiểm tra số span và trace ID.
9. **Theo dõi backend:** quan sát bulk rejection, indexing latency, disk, queue và search latency.
10. **Mở rộng có kiểm soát:** tăng tốc replay nếu backend ổn định và duplicate được kiểm soát.
11. **Đối chiếu kết quả:** tìm trace ID mẫu trong Jaeger và kiểm tra span không bị nhân đôi.
12. **Khôi phục live:** trả consumer group và offset về trạng thái vận hành đã xác định; lưu lại log thao tác.

Không reset offset trực tiếp trên consumer group live khi chưa xác định consumer nào đang sở hữu partition. Việc reset có thể bị ghi đè bởi commit mới hoặc khiến cùng message được xử lý đồng thời. Nếu cần replay một vùng dữ liệu trong khi live traffic tiếp tục, ưu tiên một luồng replay có kiểm soát với sink idempotent và giới hạn tốc độ.

## 13. Giới hạn tốc độ replay và bảo vệ live traffic

Replay có thể tạo burst lớn vì dữ liệu cũ được đọc nhanh hơn tốc độ ingestion ban đầu. Nếu đẩy toàn bộ dữ liệu trở lại Jaeger cùng lúc, backend có thể tăng indexing pressure, bulk rejection, heap và disk I/O. Live spans khi đó bị chậm hoặc mất dù replay nhằm phục hồi dữ liệu.

Các biện pháp bảo vệ:
- Giới hạn consumer concurrency và số record mỗi lần poll.
- Điều tiết tốc độ export hoặc batch size.
- Dùng quota hoặc pipeline riêng cho replay nếu kiến trúc hỗ trợ.
- Ưu tiên live traffic khi storage gần ngưỡng quá tải.
- Theo dõi consumer lag, queue age, bulk rejection và Query latency.
- Tăng tốc replay theo từng bước sau khi backend ổn định.
- Dừng replay khi error rate hoặc queue tăng vượt ngưỡng đã định.

Không tăng đồng thời số consumer, batch size và bulk concurrency mà không đo tác động. Replay có thể làm nóng cache hoặc tạo nhiều segment nhỏ; backend cần thời gian merge và ổn định sau khi ghi. Lập kế hoạch replay ngoài giờ cao điểm nếu workload không thể tách riêng.

Nếu Kafka retention sắp hết hạn, cần cân bằng giữa nguy cơ mất message khỏi topic và nguy cơ quá tải storage. Có thể chuyển một khoảng dữ liệu sang topic replay riêng hoặc archive bền vững trước khi hết retention, nhưng phải giữ trace ID/span ID, timestamp, headers và schema version.

## 14. Kiểm tra duplicate trong Jaeger và backend

Khi nghi có span trùng, không chỉ đếm trace ID. Một trace có nhiều span nên cùng trace ID xuất hiện nhiều lần là bình thường. Hãy kiểm tra cặp `(trace_id, span_id)` trong phạm vi tenant/index và so sánh payload.

Các bước kiểm tra:
1. Chọn một trace ID có dấu hiệu bất thường.
2. Tải trace detail và ghi lại span ID, parent span ID, start/end time.
3. Xác định span ID nào lặp lại trong dữ liệu hoặc kết quả truy vấn.
4. So sánh payload của các bản cùng định danh.
5. Kiểm tra Kafka topic có message trùng offset khác nhau hoặc replay range chồng lấp không.
6. Kiểm tra consumer group, committed offset, retry và thời điểm rebalance.
7. Kiểm tra storage document ID và thao tác ghi của plugin.
8. Xác minh duplicate có làm sai số span hoặc chỉ là log/metric đếm lần gửi.

Nếu Jaeger UI không hiển thị duplicate, điều đó không đủ chứng minh backend không có document trùng; Query hoặc storage plugin có thể nhóm dữ liệu theo cách riêng. Ngược lại, số span tăng không nhất thiết là duplicate vì instrumentation có thể đã thêm span mới. Dùng storage API và công cụ được hỗ trợ cho đúng backend để kiểm tra, không sửa trực tiếp index Jaeger nếu chưa hiểu schema và tính nhất quán.

## 15. Ví dụ sự cố: consumer crash sau khi ghi storage

Một Kafka consumer đọc batch gồm 100 message, chuyển đổi thành span và gửi tới Jaeger storage. Backend ghi thành công 100 span. Ngay sau đó tiến trình bị restart trước khi commit offset. Khi consumer group tiếp tục, batch được đọc lại và gửi lại.

Nếu storage tạo document ID ngẫu nhiên, có thể xuất hiện thêm document cho cùng span. Nếu storage dùng ID ổn định và thao tác index/upsert phù hợp, lần ghi lại có thể ghi đè cùng document. Nếu backend dùng thao tác create, lần thứ hai có thể trả conflict. Kết quả cụ thể phụ thuộc storage plugin và backend; phải kiểm tra thay vì giả định.

Quy trình xử lý:
1. Xác định partition/offset của batch và committed offset trước/sau restart.
2. Kiểm tra log exporter để biết backend đã xác nhận toàn bộ hay partial success.
3. Lấy một số trace ID/span ID trong batch và so sánh storage.
4. Xác định thao tác ghi có idempotent không.
5. Nếu duplicate tồn tại, đánh giá khả năng xử lý qua API hoặc quy trình migration được hỗ trợ.
6. Chỉ cho consumer tiếp tục khi storage ổn định và retry policy rõ ràng.
7. Thêm kiểm tra crash window trong thử nghiệm để xác nhận hành vi sau này.

Bài học là không thể loại bỏ hoàn toàn tình huống “đã ghi nhưng chưa commit” chỉ bằng thao tác offset. Cần sink idempotent hoặc một giao thức phối hợp giao dịch được hỗ trợ ở cả hai hệ thống. Với backend ngoài Kafka, idempotent write thường là biện pháp thực tế hơn.

## 16. Theo dõi và cảnh báo trong quá trình replay

Một quy trình replay cần quan sát cả Kafka, Collector và Jaeger storage:

| Tầng | Chỉ số | Dấu hiệu cần chú ý |
|---|---|---|
| Kafka producer | Send errors, retry, record error | Producer liên tục gửi lại hoặc broker không xác nhận |
| Kafka topic | Bytes/messages in, partition skew, retention | Một partition tăng nhanh hoặc dữ liệu gần hết retention |
| Consumer | Lag, committed offset, rebalance, processing time | Lag không giảm hoặc partition đổi owner liên tục |
| Collector | Accepted/refused spans, queue size, export failures | Span bị từ chối hoặc queue tăng |
| Storage exporter | Bulk success/failure, retry, timeout | Ghi thất bại hoặc partial success |
| OpenSearch/Elasticsearch | Indexing rejection, heap, disk, shard health | Backend không theo kịp replay |
| Jaeger Query | Trace lookup success, query latency | Trace chưa thể truy vấn sau khi ghi |

Metric cụ thể phụ thuộc phiên bản và component. Dùng telemetry thực tế của Kafka client, Collector và backend; không giả định tên metric từ một bản phân phối khác. Cần có dashboard cho replay riêng để phân biệt tải phục hồi với live ingestion.

Đặt ngưỡng dừng replay trước khi chạy, chẳng hạn queue storage vượt giới hạn, bulk rejection tăng liên tục, consumer lag tăng không kiểm soát hoặc live ingestion bắt đầu từ chối span. Khi dừng, ghi lại offset cuối đã xử lý và trạng thái batch đang chạy để có thể tiếp tục chính xác.

## 17. Dead-letter và phát lại message lỗi

Khi một message không thể xử lý sau số lần retry đã định, có thể chuyển message sang dead-letter topic để tách nó khỏi luồng chính. DLQ cần giữ payload gốc, topic/partition/offset nguồn, trace ID, span ID, thời điểm lỗi, loại lỗi và số lần retry. Những metadata này giúp xác định message đã bị từ chối ở receiver, processor hay storage exporter và cho phép đối chiếu với log của backend.

Không tự động phát lại DLQ liên tục vào cùng pipeline khi nguyên nhân chưa được sửa. Nếu lỗi là mapping conflict, credential hoặc schema không tương thích, replay sẽ lặp lại cùng lỗi và làm DLQ tăng mãi. Trước tiên phân loại lỗi, sửa cấu hình hoặc chuẩn hóa payload, thử một message trên môi trường kiểm tra rồi mới replay theo batch nhỏ.

Khi replay từ DLQ, giữ nguyên trace ID, span ID, timestamp và Resource attributes. Dùng consumer group riêng hoặc topic replay để kiểm soát tiến độ, nhưng nhớ rằng tách group không ngăn duplicate ở storage. Sink vẫn cần idempotency; đồng thời DLQ phải có retention, quyền truy cập và mã hóa phù hợp vì payload trace có thể chứa dữ liệu nhạy cảm.

## 18. Checklist phát lại an toàn

- Biết chính xác topic, partition và offset cần replay.
- Đã lưu committed offset ban đầu của từng partition.
- Đã xác nhận dữ liệu còn trong retention và không bị compaction loại bỏ.
- Đã xác định consumer live và cách tránh xử lý chồng lấp ngoài dự kiến.
- Hiểu semantics at-least-once, commit offset và retry.
- Không nhầm producer idempotence hoặc Kafka transactions với exactly-once vào storage ngoài Kafka.
- Dùng `(trace_id, span_id)` và tenant scope phù hợp để nhận diện span.
- Xác minh Jaeger storage plugin có ghi idempotent hay không.
- Không ghi trực tiếp vào index Jaeger bằng schema tự tạo.
- Thử replay một phạm vi nhỏ và kiểm tra partial success.
- Giới hạn tốc độ replay để bảo vệ live traffic và storage.
- Theo dõi consumer lag, retry, duplicate, bulk rejection và query latency.
- Có cách dừng, tiếp tục và rollback thao tác offset.
- Kiểm tra trace ID mẫu sau replay và xác nhận dữ liệu không bị nhân đôi ngoài ý muốn.

Kafka giúp lưu đệm và phát lại telemetry, nhưng replay có thể gửi cùng một span tới Jaeger nhiều lần. Với mô hình at-least-once, cửa sổ crash giữa ghi storage và commit offset là điều cần dự liệu. Dùng định danh span ổn định, xác minh semantics ghi của Jaeger storage plugin, kiểm soát offset và giới hạn tốc độ replay giúp biến việc gửi lại thành thao tác an toàn. Khi không thể bảo đảm idempotency, hãy cách ly dữ liệu, đo duplicate và replay theo phạm vi nhỏ để tránh làm sai trace hoặc gây quá tải backend.
# Phát lại dữ liệu, span trùng và tính lặp lại an toàn của backend

Kafka thường được đặt giữa Collector nhận telemetry và dịch vụ ghi trace vào Jaeger. Tầng đệm này hấp thụ burst, tách tốc độ gửi của ứng dụng khỏi tốc độ ghi storage và giữ message trong thời gian backend tạm thời gián đoạn. Tuy nhiên, khi consumer khởi động lại, offset được tua về trước hoặc batch được gửi lại sau timeout, cùng một span có thể được xử lý nhiều lần. Nếu backend không ghi lặp lại an toàn, replay có thể tạo dữ liệu trùng, làm sai kết quả truy vấn hoặc tăng chi phí lưu trữ.

Trong Jaeger v2, trace đi qua OpenTelemetry Collector pipeline và được ghi vào storage thông qua exporter hoặc storage component phù hợp. Kafka là tầng đệm vận chuyển; nó không tự bảo đảm thao tác ghi vào OpenSearch, Elasticsearch hay backend khác chỉ xảy ra đúng một lần. Cần thiết kế rõ semantics của offset, retry, xác nhận ghi bền vững và định danh span. Bài viết giải thích cách phát lại dữ liệu Kafka, nhận diện span trùng và xây dựng quy trình idempotent để replay không làm hỏng dữ liệu trace.

## 1. Luồng Kafka buffering và vị trí phát sinh bản ghi trùng

Một kiến trúc tham khảo dùng Collector upstream ghi OTLP spans vào Kafka, sau đó một consumer đọc topic và chuyển dữ liệu sang Jaeger v2:

```mermaid
flowchart LR
    A["Ứng dụng / OTLP"] --> B["Collector nhận telemetry"]
    B --> C["Kafka exporter"]
    C --> D["Kafka topic"]
    D --> E["Kafka receiver / consumer"]
    E --> F["Jaeger v2 pipeline"]
    F --> G["Storage exporter"]
    G --> H["Jaeger storage"]
    H --> I["Jaeger Query / UI"]
```

Kafka giữ message theo partition và offset. Consumer group theo dõi offset đã commit cho từng partition. Bản ghi trùng có thể xuất hiện khi producer gửi lại message sau timeout, consumer ghi storage thành công nhưng dừng trước khi commit offset, consumer commit trước khi storage ghi bền vững, người vận hành tua offset, consumer group replay riêng đọc lại topic, hoặc tầng upstream retry batch sau partial success.

Phải phân biệt message Kafka trùng với span trùng. Một message có thể chứa nhiều span; hai message khác offset có thể chứa cùng trace ID và span ID. Ngược lại, một trace có nhiều span hợp lệ, cùng service và operation nhưng có span ID khác nhau. Không thể phát hiện trùng chỉ bằng tên operation, timestamp gần nhau hoặc trace ID.

## 2. Định danh một span và phân biệt với message Kafka

Một span thuộc về một trace. Định danh thường dùng để nhận biết cùng một span là cặp:

```text
(trace_id, span_id)
```

Trong hệ thống nhiều tenant hoặc nhiều namespace lưu trữ chung, cần thêm phạm vi tenant nếu backend phân vùng dữ liệu theo tenant:

```text
(tenant_id, trace_id, span_id)
```

Các thuộc tính sau không phải khóa nhận diện span đáng tin cậy khi đứng riêng:

- `service.name`: một service tạo ra rất nhiều span.
- `span.name` hoặc operation: nhiều request có cùng tên thao tác.
- `start_time`: nhiều span có thể bắt đầu cùng thời điểm hoặc timestamp có độ phân giải giới hạn.
- `parent_span_id`: nhiều span con có thể cùng parent.
- Kafka offset: xác định vị trí message trong một partition, không xác định danh tính span.

Một trace có nhiều span cùng service và cùng operation là bình thường. Hai span có cùng trace ID nhưng span ID khác nhau cũng là bình thường. Chỉ khi cặp trace ID và span ID trùng nhau trong cùng phạm vi dữ liệu mới có cơ sở xem đó là cùng một span được gửi lại.

Nếu cùng định danh nhưng payload khác nhau, không nên tự động ghi đè mà không điều tra. Có thể ứng dụng đã tạo lại span sai cách, instrumentation sửa dữ liệu sau lần export đầu, hoặc một tầng chuyển đổi đã thay đổi attributes. Hãy so sánh start/end time, parent span ID, kind, status, attributes và events để xác định đây là bản gửi lại của cùng payload hay xung đột dữ liệu.

## 3. Kafka bảo đảm điều gì và không bảo đảm điều gì?

Kafka lưu message theo partition và đánh số offset tăng dần. Consumer group theo dõi offset đã commit cho từng partition. Ba semantics thường được nhắc tới:

| Semantics | Thứ tự thao tác | Rủi ro chính |
|---|---|---|
| At-most-once | Commit offset trước khi xử lý hoặc ghi storage | Message có thể mất nếu tiến trình dừng trước khi ghi |
| At-least-once | Ghi storage trước rồi mới commit offset | Message có thể được đọc lại và tạo duplicate |
| Exactly-once trong Kafka | Transaction phối hợp đọc/ghi giữa các topic Kafka theo khả năng hỗ trợ | Không tự bao phủ thao tác ghi vào storage bên ngoài Kafka |

Với trace, at-least-once thường dễ kiểm soát hơn khi mất dữ liệu không thể chấp nhận. Đổi lại, storage sink phải xử lý được việc một span được gửi lại. Nếu commit offset trước khi xác nhận storage, có thể mất span. Nếu xác nhận storage rồi mới commit, có thể replay span sau sự cố. Idempotency ở sink giúp biến lần ghi lại thành thao tác an toàn.

Producer idempotence cũng có phạm vi riêng. Cấu hình producer idempotent giúp xử lý một số lần retry do producer gửi lại trong cùng session/sequence mà không tạo duplicate ở Kafka log theo semantics của broker. Nó không loại bỏ duplicate do ứng dụng tạo message mới, consumer replay offset cũ hoặc thao tác ghi storage được thực hiện lại.

Kafka transactions có thể bảo đảm một nhóm thao tác đọc và ghi Kafka theo semantics giao dịch. Nhưng khi consumer ghi OpenSearch, Elasticsearch hoặc Jaeger storage, thao tác bên ngoài đó không tự tham gia transaction của Kafka. Muốn có exactly-once xuyên hai hệ thống cần một giao thức phối hợp mà cả hai phía hỗ trợ; trong thực tế, sink idempotent thường đơn giản và đáng tin cậy hơn.

## 4. Offset, partition và consumer group khi replay

Offset là vị trí message trong một partition. Một topic có nhiều partition nên không có một offset duy nhất đại diện cho toàn topic. Khi replay, phải xác định partition và khoảng offset cần đọc.

Consumer group có offset riêng cho từng partition. Khi tua offset về trước, group sẽ đọc lại message từ vị trí đó. Nếu consumer live đang hoạt động, cần pause hoặc dừng nhóm đúng cách trước khi thay đổi offset để tránh consumer khác tiếp tục commit vị trí mới và ghi đè mục tiêu replay.

Một consumer group replay riêng có thể đọc lại dữ liệu mà không thay đổi offset của nhóm live. Tuy nhiên, nhóm replay và nhóm live có thể cùng ghi vào một storage. Khi đó, cùng một span có thể được ghi hai lần. Tách consumer group chỉ cô lập tiến độ đọc; nó không tự chống duplicate ở backend.

Trước khi replay, xác định:

1. Topic và partition chứa dữ liệu cần phát lại.
2. Offset bắt đầu và offset kết thúc cho từng partition.
3. Consumer group dùng để replay.
4. Consumer live có tiếp tục xử lý cùng khoảng dữ liệu hay không.
5. Backend đích và chính sách idempotency.
6. Cách xác minh số message đọc, số span ghi và số lỗi.
7. Cách dừng replay và khôi phục hoạt động live.

Ghi lại committed offset trước khi thao tác. Không dùng `latest` nếu mục tiêu là phục hồi dữ liệu cũ; `latest` bắt đầu từ vị trí mới nhất theo semantics của consumer. Không dùng `earliest` tùy tiện vì có thể đọc lại toàn bộ dữ liệu còn retention, tạo lượng lớn duplicate và tải backend.

## 5. Khi nào cần phát lại dữ liệu?

Replay thường cần thiết khi backend storage ngừng hoạt động lâu hơn thời gian retry của exporter; mapping hoặc quyền truy cập đã được sửa; consumer bị lỗi xử lý; cần xác minh dữ liệu sau thay đổi pipeline; dữ liệu được chuyển từ topic cũ sang topic mới; hoặc một khoảng trace cần được nạp lại sau sự cố mất index.

Trước khi replay, xác nhận message còn trong retention của Kafka. Nếu dữ liệu đã hết retention hoặc topic compacted đã loại bỏ message cũ, tua offset không thể khôi phục các span không còn trong log. Nếu storage đã nhận một phần batch trước sự cố, replay toàn bộ batch có thể gửi lại cả span đã thành công.

Không replay trực tiếp toàn bộ topic chỉ vì một trace không tìm thấy trong Jaeger. Trước tiên xác minh lỗi nằm ở consumer, exporter hay storage; trace có thể đã bị sampling, filter, sai time range hoặc propagation. Replay dữ liệu đã lưu không thể tạo lại span chưa từng được export.

## 6. Vì sao replay tạo span trùng?

Một tình huống phổ biến:

1. Consumer đọc message ở partition 2, offset 850.
2. Consumer gửi span tới Jaeger storage.
3. Backend ghi thành công document.
4. Consumer dừng trước khi commit offset 851.
5. Consumer group khởi động lại và đọc lại offset 850.
6. Cùng span được gửi tới storage lần thứ hai.

Đây là cửa sổ lỗi giữa thao tác ghi storage và commit offset. Không thể loại bỏ cửa sổ này chỉ bằng cách đổi thứ tự commit. Commit trước storage có thể gây mất dữ liệu; commit sau storage tạo khả năng ghi lặp. Cách xử lý thông dụng là chấp nhận at-least-once và làm thao tác ghi sink idempotent.

Một tình huống khác là operator chạy consumer group replay độc lập. Nhóm live đã ghi offset 850, nhưng nhóm replay cũng đọc offset 850 và gửi cùng span vào backend. Cả hai consumer đều hoạt động đúng theo offset riêng của chúng; duplicate xuất hiện vì cùng dữ liệu được xử lý hai lần.

Ngoài ra, producer có thể gửi cùng payload hai lần với hai Kafka offset khác nhau. Do đó, offset không thể thay thế trace ID/span ID khi nhận diện duplicate ở storage.

## 7. Thiết kế idempotency ở storage sink

Một thao tác ghi idempotent có kết quả tương đương khi thực hiện một lần hoặc nhiều lần với cùng dữ liệu. Với span bất biến, một thiết kế thường dùng là định danh document ổn định từ trace ID và span ID, sau đó ghi theo semantics upsert hoặc overwrite có kiểm soát.

Khái niệm khóa:

```text
document_key = tenant_id + ":" + trace_id + ":" + span_id
```

Nếu cùng span được gửi lại với cùng payload, backend có thể cập nhật đúng document hiện hữu thay vì tạo document mới, miễn là storage integration hỗ trợ deterministic document ID. Nếu không có tenant, phạm vi key cần khớp cách Jaeger tổ chức index và phân vùng dữ liệu.

Không tự thay đổi document ID của index do Jaeger quản lý. Jaeger storage plugin quyết định schema, index, ID và cách Query tải trace. Nếu ghi trực tiếp vào OpenSearch/Elasticsearch với ID tự chọn, có nguy cơ tạo document không tương thích khiến Jaeger Query không đọc được. Hãy dùng storage plugin/API được hỗ trợ hoặc một sink trung gian có hợp đồng rõ ràng.

Cần xác minh với đúng phiên bản backend và Jaeger: storage plugin có dùng ID ổn định cho span hay tạo ID ngẫu nhiên; thao tác ghi là create, index, update hay bulk; gửi lại cùng span có overwrite, conflict hay tạo document mới; partial bulk failure được báo cáo và retry như thế nào; Query có thể nhìn thấy duplicate không; và có API được hỗ trợ để kiểm tra hoặc sửa dữ liệu trùng không.

Không giả định OpenSearch/Elasticsearch tự loại duplicate theo trace ID. Hai document có cùng trace ID vẫn có thể là hai document hợp lệ vì một trace chứa nhiều span. Deduplication phải dựa trên danh tính span và semantics ghi cụ thể.

## 8. Xử lý khi cùng span ID có payload khác nhau

Nếu cùng cặp `(trace_id, span_id)` xuất hiện với payload khác nhau, cần có chính sách xung đột. Có thể so sánh fingerprint được tính từ các trường bất biến như start time, end time, parent span ID, span kind và nội dung attributes/events sau chuẩn hóa.

Các hướng xử lý:

- **Payload giống nhau:** có thể coi là retry/replay của cùng span và ghi idempotent.
- **Payload khác ở trường không quan trọng:** xác định tầng nào chuẩn hóa hoặc bổ sung metadata; không tự động chọn bản mới nhất nếu không có quy tắc.
- **Payload khác ở thời gian hoặc parent:** xem như xung đột dữ liệu cần điều tra; cùng ID nhưng cấu trúc khác có thể làm trace sai.
- **Tenant khác nhau:** không gộp hai bản ghi nếu tenant là một phần của phạm vi định danh.
- **Schema khác phiên bản:** cần migration/normalization rõ ràng trước khi replay.

Không dùng timestamp nhận tại Kafka hoặc thời điểm replay để quyết định bản nào đúng. Replay có thể xảy ra nhiều giờ sau khi span được tạo. Dùng timestamp gốc của span và metadata phiên bản schema để điều tra. Nếu cần giữ cả hai bản để phân tích, lưu bản lỗi vào DLQ hoặc kho cách ly, không ghi đè dữ liệu chính một cách âm thầm.

## 9. Thứ tự ghi storage và commit offset

Consumer phải phối hợp giữa thao tác ghi sink và commit offset. Với at-least-once, thứ tự điển hình là:

```mermaid
sequenceDiagram
    participant K as Kafka
    participant C as Consumer
    participant S as Jaeger storage
    K->>C: Đọc message tại offset N
    C->>S: Ghi span / batch
    S-->>C: Xác nhận ghi bền vững
    C->>K: Commit offset N+1
    Note over C,S: Nếu crash trước commit, message có thể được đọc lại
```

Nếu crash sau khi storage xác nhận nhưng trước commit, message được replay. Sink idempotent giúp lần ghi lại không tạo bản ghi mới. Nếu commit offset trước khi storage xác nhận, crash hoặc lỗi ghi có thể làm mất dữ liệu vì Kafka nghĩ message đã được xử lý.

“Storage xác nhận” cần được hiểu theo semantics của backend. HTTP response nhận được không nhất thiết có nghĩa mọi item trong bulk đã ghi thành công. Consumer chỉ nên commit khi exporter xác định batch thành công theo hợp đồng của component, bao gồm xử lý partial failure. Nếu exporter chỉ trả lỗi tổng hợp, cần hiểu nó phản ánh cả batch hay chỉ một phần.

Không phải mọi Kafka receiver/Collector exporter cho phép điều khiển commit offset ở mức từng span. Một số component quản lý offset nội bộ sau khi xử lý batch. Hãy kiểm tra semantics của phiên bản receiver và sink đang dùng; không áp dụng pseudo-code trên như cấu hình trực tiếp nếu component không cung cấp hook tương ứng.

## 10. Partition key và thứ tự span

Producer có thể chọn partition dựa trên key. Với trace, dùng trace ID làm key có thể đưa các message thuộc cùng trace vào cùng partition, giúp giữ thứ tự message theo partition và hỗ trợ định tuyến một trace tới cùng consumer trong một consumer group.

Tuy nhiên, thứ tự đến không đồng nghĩa thứ tự thời gian span. Span con có thể được export trước span cha; batch, retry và tác vụ bất đồng bộ làm thứ tự message khác thứ tự start/end. Jaeger dựa vào trace ID, span ID, parent relationship và timestamp để dựng trace; không nên phụ thuộc vào thứ tự message để xác định cây span.

Cần lưu ý:

- Nếu mỗi message chứa nhiều trace, key phải được chọn theo cấu trúc payload hoặc chiến lược partitioning thực tế.
- Tăng số partition có thể làm thay đổi kết quả băm key cho message mới; các span của một trace đang hoạt động có nguy cơ đi tới partition khác nếu topology thay đổi giữa chừng.
- Một partition chỉ được một consumer trong cùng group xử lý tại một thời điểm, nhưng consumer group khác vẫn có thể đọc lại cùng message.
- Kafka đảm bảo thứ tự trong một partition, không đảm bảo thứ tự toàn topic.
- Không dùng compacted topic với key chỉ là trace ID nếu cần giữ mọi span; compaction có thể loại các message cũ cùng key.

Đối với topic span bất biến, retention theo thời gian với `cleanup.policy=delete` thường phù hợp hơn compaction theo trace ID. Nếu cần compact một topic trạng thái riêng, phải xác định rõ key biểu diễn bản ghi trạng thái nào, không áp dụng trực tiếp cho luồng span cần giữ từng message.

## 11. Cấu hình producer và consumer minh họa

Producer nên dùng xác nhận ghi phù hợp với độ bền của Kafka và idempotence để giảm duplicate do retry ở tầng producer. Ví dụ cấu hình khái niệm:

```properties
acks=all
enable.idempotence=true
retries=2147483647
max.in.flight.requests.per.connection=5
compression.type=zstd
```

Các giá trị cụ thể cần phù hợp phiên bản Kafka, client và yêu cầu latency. `acks=all` chỉ có ý nghĩa cùng cấu hình replication và `min.insync.replicas` của topic/broker; nếu ISR không đủ, producer có thể nhận lỗi thay vì ghi với độ bền mong muốn. Idempotent producer không xử lý duplicate do replay ở consumer.

Consumer cần commit offset sau khi sink xác nhận batch thành công nếu muốn at-least-once. Cách commit, auto-commit và xử lý rebalance phụ thuộc receiver/client. Không bật auto-commit một cách mù quáng khi việc ghi Jaeger storage có thể kéo dài hơn chu kỳ commit.

Ví dụ một số thuộc tính consumer cần đánh giá:

```properties
enable.auto.commit=false
isolation.level=read_committed
max.poll.records=500
```

`read_committed` chỉ cần khi producer dùng Kafka transactions và consumer cần bỏ qua các transaction chưa commit hoặc đã abort. Nó không làm thao tác ghi OpenSearch/Elasticsearch trở thành exactly-once. `max.poll.records` và thời gian xử lý phải phù hợp `max.poll.interval.ms`; nếu xử lý storage quá lâu, consumer có thể bị coi là không hoạt động, partition được rebalance và message có thể được xử lý lại.

Các đoạn trên là ví dụ thuộc tính Kafka client, không phải cấu hình Jaeger v2 đầy đủ. Tên trường và cách truyền cấu hình phụ thuộc Kafka receiver/exporter đang được đóng gói trong Collector distribution.

## 12. Quy trình replay an toàn trong production

Trước khi replay, xác định phạm vi và ngăn hai consumer cùng xử lý dữ liệu theo cách ngoài dự kiến.

1. **Xác nhận nguyên nhân:** biết rõ vì sao dữ liệu cần phát lại và backend đã sẵn sàng chưa.
2. **Chụp trạng thái offset:** ghi lại committed offset theo từng partition và consumer group.
3. **Xác định khoảng replay:** chọn partition, start offset và end offset; tránh tua toàn topic nếu chỉ một khoảng lỗi.
4. **Kiểm tra retention:** xác nhận các message còn tồn tại và topic chưa compact mất dữ liệu.
5. **Kiểm tra consumer live:** pause hoặc cô lập nhóm phù hợp để tránh race khi thay đổi offset.
6. **Chọn cách replay:** dùng nhóm replay riêng hoặc topic replay tách biệt; hiểu rằng nhóm riêng vẫn có thể tạo duplicate ở sink.
7. **Kiểm tra idempotency:** xác minh storage xử lý cùng trace ID/span ID như thế nào.
8. **Chạy thử nhỏ:** replay một partition hoặc một khoảng offset ngắn, kiểm tra số span và trace ID.
9. **Theo dõi backend:** quan sát bulk rejection, indexing latency, disk, queue và search latency.
10. **Mở rộng có kiểm soát:** tăng tốc replay nếu backend ổn định và duplicate được kiểm soát.
11. **Đối chiếu kết quả:** tìm trace ID mẫu trong Jaeger và kiểm tra span không bị nhân đôi.
12. **Khôi phục live:** trả consumer group và offset về trạng thái vận hành đã xác định; lưu lại log thao tác.

Không reset offset trực tiếp trên consumer group live khi chưa xác định consumer nào đang sở hữu partition. Việc reset có thể bị ghi đè bởi commit mới hoặc khiến cùng message được xử lý đồng thời. Nếu cần replay một vùng dữ liệu trong khi live traffic tiếp tục, ưu tiên một luồng replay có kiểm soát với sink idempotent và giới hạn tốc độ.

## 13. Giới hạn tốc độ replay và bảo vệ live traffic

Replay có thể tạo burst lớn vì dữ liệu cũ được đọc nhanh hơn tốc độ ingestion ban đầu. Nếu đẩy toàn bộ dữ liệu trở lại Jaeger cùng lúc, backend có thể tăng indexing pressure, bulk rejection, heap và disk I/O. Live spans khi đó bị chậm hoặc mất dù replay nhằm phục hồi dữ liệu.

Các biện pháp bảo vệ:

- Giới hạn consumer concurrency và số record mỗi lần poll.
- Điều tiết tốc độ export hoặc batch size.
- Dùng quota hoặc pipeline riêng cho replay nếu kiến trúc hỗ trợ.
- Ưu tiên live traffic khi storage gần ngưỡng quá tải.
- Theo dõi consumer lag, queue age, bulk rejection và Query latency.
- Tăng tốc replay theo từng bước sau khi backend ổn định.
- Dừng replay khi error rate hoặc queue tăng vượt ngưỡng đã định.

Không tăng đồng thời số consumer, batch size và bulk concurrency mà không đo tác động. Replay có thể làm nóng cache hoặc tạo nhiều segment nhỏ; backend cần thời gian merge và ổn định sau khi ghi. Lập kế hoạch replay ngoài giờ cao điểm nếu workload không thể tách riêng.

Nếu Kafka retention sắp hết hạn, cần cân bằng giữa nguy cơ mất message khỏi topic và nguy cơ quá tải storage. Có thể chuyển một khoảng dữ liệu sang topic replay riêng hoặc archive bền vững trước khi hết retention, nhưng phải giữ trace ID/span ID, timestamp, headers và schema version.

## 14. Kiểm tra duplicate trong Jaeger và backend

Khi nghi có span trùng, không chỉ đếm trace ID. Một trace có nhiều span nên cùng trace ID xuất hiện nhiều lần là bình thường. Hãy kiểm tra cặp `(trace_id, span_id)` trong phạm vi tenant/index và so sánh payload.

Các bước kiểm tra:

1. Chọn một trace ID có dấu hiệu bất thường.
2. Tải trace detail và ghi lại span ID, parent span ID, start/end time.
3. Xác định span ID nào lặp lại trong dữ liệu hoặc kết quả truy vấn.
4. So sánh payload của các bản cùng định danh.
5. Kiểm tra Kafka topic có message trùng offset khác nhau hoặc replay range chồng lấp không.
6. Kiểm tra consumer group, committed offset, retry và thời điểm rebalance.
7. Kiểm tra storage document ID và thao tác ghi của plugin.
8. Xác minh duplicate có làm sai số span hoặc chỉ là log/metric đếm lần gửi.

Nếu Jaeger UI không hiển thị duplicate, điều đó không đủ chứng minh backend không có document trùng; Query hoặc storage plugin có thể nhóm dữ liệu theo cách riêng. Ngược lại, số span tăng không nhất thiết là duplicate vì instrumentation có thể đã thêm span mới. Dùng storage API và công cụ được hỗ trợ cho đúng backend để kiểm tra, không sửa trực tiếp index Jaeger nếu chưa hiểu schema và tính nhất quán.

## 15. Ví dụ sự cố: consumer crash sau khi ghi storage

Một Kafka consumer đọc batch gồm 100 message, chuyển đổi thành span và gửi tới Jaeger storage. Backend ghi thành công 100 span. Ngay sau đó tiến trình bị restart trước khi commit offset. Khi consumer group tiếp tục, batch được đọc lại và gửi lại.

Nếu storage tạo document ID ngẫu nhiên, có thể xuất hiện thêm document cho cùng span. Nếu storage dùng ID ổn định và thao tác index/upsert phù hợp, lần ghi lại có thể ghi đè cùng document. Nếu backend dùng thao tác create, lần thứ hai có thể trả conflict. Kết quả cụ thể phụ thuộc storage plugin và backend; phải kiểm tra thay vì giả định.

Quy trình xử lý:

1. Xác định partition/offset của batch và committed offset trước/sau restart.
2. Kiểm tra log exporter để biết backend đã xác nhận toàn bộ hay partial success.
3. Lấy một số trace ID/span ID trong batch và so sánh storage.
4. Xác định thao tác ghi có idempotent không.
5. Nếu duplicate tồn tại, đánh giá khả năng xử lý qua API hoặc quy trình migration được hỗ trợ.
6. Chỉ cho consumer tiếp tục khi storage ổn định và retry policy rõ ràng.
7. Thêm kiểm tra crash window trong thử nghiệm để xác nhận hành vi sau này.

Bài học là không thể loại bỏ hoàn toàn tình huống “đã ghi nhưng chưa commit” chỉ bằng thao tác offset. Cần sink idempotent hoặc một giao thức phối hợp giao dịch được hỗ trợ ở cả hai hệ thống. Với backend ngoài Kafka, idempotent write thường là biện pháp thực tế hơn.

## 16. Theo dõi và cảnh báo trong quá trình replay

Một quy trình replay cần quan sát cả Kafka, Collector và Jaeger storage:

| Tầng | Chỉ số | Dấu hiệu cần chú ý |
|---|---|---|
| Kafka producer | Send errors, retry, record error | Producer liên tục gửi lại hoặc broker không xác nhận |
| Kafka topic | Bytes/messages in, partition skew, retention | Một partition tăng nhanh hoặc dữ liệu gần hết retention |
| Consumer | Lag, committed offset, rebalance, processing time | Lag không giảm hoặc partition đổi owner liên tục |
| Collector | Accepted/refused spans, queue size, export failures | Span bị từ chối hoặc queue tăng |
| Storage exporter | Bulk success/failure, retry, timeout | Ghi thất bại hoặc partial success |
| OpenSearch/Elasticsearch | Indexing rejection, heap, disk, shard health | Backend không theo kịp replay |
| Jaeger Query | Trace lookup success, query latency | Trace chưa thể truy vấn sau khi ghi |

Metric cụ thể phụ thuộc phiên bản và component. Dùng telemetry thực tế của Kafka client, Collector và backend; không giả định tên metric từ một bản phân phối khác. Cần có dashboard cho replay riêng để phân biệt tải phục hồi với live ingestion.

Đặt ngưỡng dừng replay trước khi chạy, chẳng hạn queue storage vượt giới hạn, bulk rejection tăng liên tục, consumer lag tăng không kiểm soát hoặc live ingestion bắt đầu từ chối span. Khi dừng, ghi lại offset cuối đã xử lý và trạng thái batch đang chạy để có thể tiếp tục chính xác.

## 17. Dead-letter và phát lại message lỗi

Khi một message không thể xử lý sau số lần retry đã định, có thể chuyển message sang dead-letter topic để tách nó khỏi luồng chính. DLQ cần giữ payload gốc, topic/partition/offset nguồn, trace ID, span ID, thời điểm lỗi, loại lỗi và số lần retry. Những metadata này giúp xác định message đã bị từ chối ở receiver, processor hay storage exporter và cho phép đối chiếu với log của backend.

Không tự động phát lại DLQ liên tục vào cùng pipeline khi nguyên nhân chưa được sửa. Nếu lỗi là mapping conflict, credential hoặc schema không tương thích, replay sẽ lặp lại cùng lỗi và làm DLQ tăng mãi. Trước tiên phân loại lỗi, sửa cấu hình hoặc chuẩn hóa payload, thử một message trên môi trường kiểm tra rồi mới replay theo batch nhỏ.

Khi replay từ DLQ, giữ nguyên trace ID, span ID, timestamp và Resource attributes. Dùng consumer group riêng hoặc topic replay để kiểm soát tiến độ, nhưng nhớ rằng tách group không ngăn duplicate ở storage. Sink vẫn cần idempotency; đồng thời DLQ phải có retention, quyền truy cập và mã hóa phù hợp vì payload trace có thể chứa dữ liệu nhạy cảm.

## 18. Checklist phát lại an toàn

- Biết chính xác topic, partition và offset cần replay.
- Đã lưu committed offset ban đầu của từng partition.
- Đã xác nhận dữ liệu còn trong retention và không bị compaction loại bỏ.
- Đã xác định consumer live và cách tránh xử lý chồng lấp ngoài dự kiến.
- Hiểu semantics at-least-once, commit offset và retry.
- Không nhầm producer idempotence hoặc Kafka transactions với exactly-once vào storage ngoài Kafka.
- Dùng `(trace_id, span_id)` và tenant scope phù hợp để nhận diện span.
- Xác minh Jaeger storage plugin có ghi idempotent hay không.
- Không ghi trực tiếp vào index Jaeger bằng schema tự tạo.
- Thử replay một phạm vi nhỏ và kiểm tra partial success.
- Giới hạn tốc độ replay để bảo vệ live traffic và storage.
- Theo dõi consumer lag, retry, duplicate, bulk rejection và query latency.
- Có cách dừng, tiếp tục và rollback thao tác offset.
- Kiểm tra trace ID mẫu sau replay và xác nhận dữ liệu không bị nhân đôi ngoài ý muốn.

Kafka giúp lưu đệm và phát lại telemetry, nhưng replay có thể gửi cùng một span tới Jaeger nhiều lần. Với mô hình at-least-once, cửa sổ crash giữa ghi storage và commit offset là điều cần dự liệu. Dùng định danh span ổn định, xác minh semantics ghi của Jaeger storage plugin, kiểm soát offset và giới hạn tốc độ replay giúp biến việc gửi lại thành thao tác an toàn. Khi không thể bảo đảm idempotency, hãy cách ly dữ liệu, đo duplicate và replay theo phạm vi nhỏ để tránh làm sai trace hoặc gây quá tải backend.
