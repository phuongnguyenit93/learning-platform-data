# Kiến trúc collector–Kafka–ingester và các đánh đổi

Jaeger v2 có thể được triển khai theo mô hình tách riêng tầng tiếp nhận trace và tầng ghi dữ liệu vào storage, với Kafka làm lớp đệm truyền dữ liệu ở giữa. Trong mô hình này, collector nhận trace từ ứng dụng qua OTLP, xử lý các bước ingest cần thiết rồi publish dữ liệu lên Kafka. Ingester đọc message từ topic, chuyển đổi thành dữ liệu trace và ghi vào storage mà Jaeger Query sử dụng.

Kiến trúc này giúp tách tốc độ tiếp nhận khỏi tốc độ ghi storage. Kafka giữ dữ liệu trong một khoảng thời gian cấu hình được, hấp thụ tải tăng đột biến và cho phép ingester khởi động lại hoặc mở rộng mà collector không cần gửi trực tiếp tới storage. Đổi lại, hệ thống có thêm độ trễ, hạ tầng stateful, cơ chế quản lý offset, yêu cầu theo dõi consumer lag và các tình huống dữ liệu lặp hoặc đến muộn.

Trong Jaeger v2, collector và ingester nên được hiểu là **hai vai trò triển khai**. Cả hai có thể dùng runtime dựa trên OpenTelemetry Collector và các component tương ứng, với cấu hình riêng cho từng vai trò. Không nên mặc định mọi bản Jaeger v2 đều đóng gói sẵn Kafka receiver/exporter hoặc có một binary ingester giống hệt Jaeger v1. Cần xác nhận component có trong image/build đang dùng và đối chiếu schema theo release cụ thể.

## 1. Luồng dữ liệu tổng thể

Một kiến trúc tách tầng thường có luồng như sau:

~~~text
Ứng dụng và OpenTelemetry SDK
          |
          | OTLP/gRPC hoặc OTLP/HTTP
          v
Collector tier (Jaeger v2)
  OTLP receiver
      -> processor
      -> Kafka exporter
          |
          v
Kafka cluster
  topic chứa trace
  partitions + replication + retention
          |
          v
Ingester tier (Jaeger v2)
  Kafka receiver
      -> processor
      -> Jaeger storage exporter
          |
          v
Trace storage
          |
          v
Jaeger Query / UI
~~~

Mỗi tầng có một trách nhiệm riêng:

| Tầng | Trách nhiệm | Điều cần quan sát |
|---|---|---|
| Ứng dụng | Tạo span, truyền trace context và export OTLP | Span được tạo, sampling, lỗi export và endpoint |
| Collector | Nhận OTLP, kiểm tra/biến đổi dữ liệu và publish Kafka | Request được nhận, exporter lỗi, retry và hàng đợi gửi |
| Kafka | Lưu message theo topic và partition trong thời hạn retention | Tình trạng broker, replication, dung lượng, produce rate và consumer lag |
| Ingester | Đọc message, giải mã, xử lý và ghi span vào storage | Consume rate, rebalance, lỗi ghi storage, retry và offset |
| Storage và Query | Lưu trace, lập chỉ mục và phục vụ truy vấn | Write latency, dung lượng, lỗi index, query latency và retention |

Kafka là tầng vận chuyển và đệm. Kafka không thay thế storage truy vấn trace của Jaeger, cũng không cung cấp span tree hoặc giao diện tìm trace. Dữ liệu chỉ xuất hiện trong Jaeger Query sau khi ingester đã đọc và ghi thành công vào backend lưu trữ.

## 2. Vì sao tách collector và ingester?

Nếu collector ghi thẳng vào storage, đường xử lý đơn giản hơn:

~~~text
Ứng dụng -> OTLP receiver -> Collector processor -> Storage -> Jaeger Query
~~~

Mô hình trực tiếp thường phù hợp khi lưu lượng vừa phải, storage có đủ năng lực ghi và đội vận hành muốn giảm số thành phần. Collector chịu ảnh hưởng trực tiếp khi storage chậm hoặc ngừng hoạt động; retry và sending queue ở collector chỉ có thể hấp thụ gián đoạn trong giới hạn tài nguyên và cấu hình.

Khi thêm Kafka, collector chỉ cần hoàn tất việc publish message vào Kafka. Ingester chịu trách nhiệm chuyển message từ Kafka sang storage. Hai tầng có thể mở rộng và bảo trì độc lập:

- Collector tăng replica để nhận nhiều kết nối OTLP và phân phối tải ingest.
- Kafka hấp thụ chênh lệch tạm thời giữa tốc độ ingest và tốc độ ghi storage.
- Ingester tăng replica để xử lý backlog, trong giới hạn số partition và năng lực storage.
- Có thể triển khai lại ingester hoặc storage trong khi collector vẫn tiếp nhận dữ liệu, miễn Kafka còn đủ dung lượng và retention.
- Consumer group có thể đọc lại dữ liệu trong thời gian Kafka còn giữ message, hỗ trợ phục hồi hoặc một số kịch bản xử lý lại.

Kafka hữu ích khi hệ thống có lưu lượng lớn, burst rõ rệt, storage cần cửa sổ bảo trì, hoặc nhiều nhóm cần tách vòng đời ingest và persistence. Với hệ thống nhỏ, Kafka có thể tạo thêm chi phí vận hành lớn hơn lợi ích nhận được.

## 3. Vai trò của collector trong Jaeger v2

Collector tier thường là một hoặc nhiều tiến trình Jaeger v2 được cấu hình với pipeline traces nhận OTLP và xuất dữ liệu sang Kafka. Các component điển hình gồm:

- **OTLP receiver:** lắng nghe OTLP/gRPC hoặc OTLP/HTTP theo endpoint đã cấu hình.
- **Processor:** áp dụng memory limiter, batch, filter hoặc các bước cần thiết khác.
- **Kafka exporter:** mã hóa dữ liệu trace theo encoding đã thống nhất và publish vào topic.

Collector nên giữ đường ingest ngắn và có giới hạn tài nguyên rõ ràng. Batch có thể giảm overhead khi gửi nhiều span; memory limiter giúp hạn chế áp lực bộ nhớ; retry và sending queue có thể giúp vượt qua lỗi tạm thời. Tuy nhiên, retry không tạo ra độ bền vô hạn. Khi Kafka không khả dụng lâu, hàng đợi trong collector có thể đầy, bộ nhớ tăng hoặc exporter bắt đầu từ chối dữ liệu.

Một pipeline minh họa theo cấu trúc OpenTelemetry Collector:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc: {}
      http: {}

processors:
  memory_limiter:
    check_interval: 1s
    limit_percentage: 75
  batch:
    send_batch_size: 2048

exporters:
  kafka:
    brokers:
      - kafka-0.kafka:9092
      - kafka-1.kafka:9092
      - kafka-2.kafka:9092
    topic: jaeger-spans
    encoding: otlp_proto

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [kafka]
~~~

Đây là ví dụ minh họa các component và luồng cấu hình. Tên component, trường cấu hình, authentication, TLS, producer tuning và khả năng hỗ trợ phải được xác minh với Jaeger v2 image/build cụ thể. Kafka exporter của OpenTelemetry Collector có thể không nằm trong mọi bản phân phối; nếu thiếu, cần chọn image có component tương thích hoặc build bản phân phối phù hợp. Không coi YAML minh họa là cấu hình production hoàn chỉnh.

Collector có thể chạy nhiều replica sau một Kubernetes Service hoặc load balancer. Mỗi replica nhận một phần request từ ứng dụng. Cần bảo đảm endpoint OTLP, TLS, xác thực và resource attribute được cấu hình nhất quán. Thuộc tính service.name nên biểu diễn tên logic của dịch vụ tạo span; pod name và instance ID có thể được ghi riêng để phân biệt replica.

## 4. Kafka topic, partition và consumer group

### Topic và encoding

Topic là nơi lưu message trace mà collector publish và ingester consume. Nên xác định rõ:

- Tên topic dành cho trace, môi trường và cụm Kafka.
- Encoding mà producer và consumer cùng hiểu, ví dụ OTLP protobuf nếu cả hai component hỗ trợ.
- Số partition và replication factor.
- Retention theo thời gian hoặc dung lượng.
- Chính sách ACL, TLS và xác thực cho collector/ingester.

Producer và consumer phải thống nhất encoding. Nếu collector publish OTLP protobuf nhưng Kafka receiver được cấu hình giải mã một định dạng khác, message có thể tồn tại trên broker nhưng ingester không giải mã được. Lỗi schema/encoding thường thể hiện ở receiver hoặc log consumer, vì vậy cần theo dõi tỷ lệ message giải mã thất bại.

### Partition và thứ tự

Kafka chỉ bảo đảm thứ tự trong một partition, không bảo đảm thứ tự tổng thể giữa nhiều partition. Span của cùng một trace có thể được publish ở các thời điểm khác nhau hoặc đến từ nhiều collector replica. Nếu hệ thống cần xử lý theo trace, hãy xem xét partition key dựa trên trace ID khi exporter hỗ trợ tùy chọn tương ứng. Cách phân vùng phải được kiểm chứng trên component thực tế; không giả định exporter tự động gom mọi span của một trace vào cùng partition.

Partition theo trace ID có thể giúp các message của một trace được đọc bởi cùng một consumer trong một consumer group, nhưng không tự giải quyết mọi vấn đề về trace completeness. Span có thể đến muộn, retry có thể làm thay đổi thời điểm xuất hiện, và trace có thể vượt qua nhiều cửa sổ xử lý. Nếu sử dụng tail sampling hoặc xử lý cần đủ span của một trace, cần thiết kế routing, buffer và thời gian chờ có chủ đích.

Tăng số partition có thể tăng song song hóa nhưng cũng tăng chi phí metadata, file và kết nối. Số partition cần dựa trên thông lượng dự kiến, kích thước message, số consumer mong muốn và năng lực broker. Việc tăng partition sau này có thể làm thay đổi cách phân vùng key; cần đánh giá ảnh hưởng tới thứ tự và trace affinity.

### Consumer group

Các replica ingester thường dùng chung một group_id. Kafka chia partition của topic giữa các thành viên trong cùng group, vì vậy mỗi partition được một consumer trong group xử lý tại một thời điểm. Thêm ingester chỉ tăng song song khi còn partition chưa được phân công và storage có thể nhận thêm tải.

Hai consumer group khác nhau đọc cùng topic sẽ nhận dữ liệu độc lập. Cách này hữu ích khi cần một luồng chính ghi Jaeger storage và một luồng phụ phục vụ mục đích khác. Tuy nhiên, mỗi group tạo thêm tải đọc và cần chính sách retention đủ dài. Không tạo group ID mới tùy tiện trong quá trình restart nếu không muốn consumer bắt đầu theo offset mặc định của group mới.

## 5. Vai trò của ingester và ghi storage

Ingester tier đọc message từ Kafka, giải mã trace, áp dụng processor nếu cần rồi ghi dữ liệu vào backend mà Jaeger Query sử dụng. Trong mô hình Jaeger v2, vai trò này có thể được triển khai bằng một tiến trình Jaeger v2/Collector với Kafka receiver và Jaeger storage exporter, nếu các component đó có trong build.

Pipeline minh họa:

~~~yaml
receivers:
  kafka:
    brokers:
      - kafka-0.kafka:9092
      - kafka-1.kafka:9092
      - kafka-2.kafka:9092
    topic: jaeger-spans
    group_id: jaeger-ingesters
    encoding: otlp_proto

processors:
  memory_limiter:
    check_interval: 1s
    limit_percentage: 75
  batch:
    send_batch_size: 1024

exporters:
  jaeger_storage_exporter:
    trace_storage: primary

service:
  pipelines:
    traces:
      receivers: [kafka]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage_exporter]
~~~

Ví dụ chỉ thể hiện đường đi dữ liệu. Backend tên primary phải được khai báo trong storage extension phù hợp của Jaeger v2; cấu hình backend, query extension, TLS, credentials và schema component được lược bỏ. Cần kiểm tra đúng tên và trường cấu hình của Kafka receiver, Jaeger storage exporter cũng như component được đóng gói trong image. Nếu dùng một image Collector tùy biến, phải bảo đảm component Jaeger storage tương thích với release.

Ingester thường cần tài nguyên CPU, bộ nhớ và kết nối storage ổn định. Nếu storage chậm, consumer xử lý chậm, lag tăng và message tiếp tục tích tụ trong Kafka. Tăng số ingester chỉ có ích khi storage có thể hấp thụ thêm write throughput. Nếu storage đã bão hòa, mở rộng consumer có thể làm tình trạng tệ hơn do tăng cạnh tranh kết nối và write load.

## 6. Đánh đổi chính của kiến trúc collector–Kafka–ingester

| Khía cạnh | Lợi ích | Chi phí hoặc rủi ro |
|---|---|---|
| Tách ingest khỏi storage | Collector tiếp nhận trace ngay cả khi storage tạm thời chậm | Thêm Kafka, consumer và cấu hình vận hành |
| Buffer và burst absorption | Kafka giữ backlog trong thời gian retention | Cần dung lượng đĩa, replication và theo dõi lag |
| Mở rộng độc lập | Scale collector và ingester theo nút thắt riêng | Partition giới hạn số consumer hữu ích; storage có thể trở thành nút thắt |
| Phục hồi và replay | Có thể đọc lại message còn trong retention | Replay tạo tải lớn và có thể ghi trùng dữ liệu |
| Cô lập lỗi | Sự cố storage không lập tức làm dừng đường ingest nếu Kafka còn hoạt động | Kafka trở thành dependency quan trọng; lỗi Kafka làm collector không thể publish lâu dài |
| Độ trễ | Hấp thụ tải giúp tránh timeout đồng bộ với storage | Thêm một lần ghi/đọc message và thời gian chờ consumer |
| Vận hành | Có thể bảo trì ingester riêng | Cần quản lý broker, partition, offset, ACL, TLS và capacity |
| Tính đầy đủ của trace | Có thể giữ span trước khi storage phục hồi | Span có thể đến muộn, phân tán hoặc hết retention trước khi được ingest |

Không có cấu hình Kafka nào loại bỏ hoàn toàn khả năng mất dữ liệu. Độ bền phụ thuộc đồng thời vào exporter queue, producer acknowledgement, replication của Kafka, retention, consumer offset và khả năng ghi storage. Thiết kế phải xác định rõ mức mất dữ liệu chấp nhận được khi một tầng gặp sự cố.

## 7. Delivery semantics, retry và dữ liệu trùng

### Tại phía producer

Collector publish message vào Kafka. Cần xem xét acknowledgement, retry, idempotent producer nếu được hỗ trợ, compression và giới hạn request. Replication factor, acks, min.insync.replicas và trạng thái ISR ảnh hưởng tới khả năng chịu lỗi của Kafka. Cấu hình xác nhận ghi quá yếu có thể trả thành công dù dữ liệu chưa được sao chép đủ; cấu hình chặt hơn tăng độ bền nhưng có thể tăng latency hoặc làm publish thất bại khi broker thiếu replica đồng bộ.

### Tại phía consumer

Ingester đọc message và ghi span vào storage. Offset chỉ nên được xác nhận theo cơ chế đảm bảo message đã được xử lý theo semantics của receiver. Nếu tiến trình ghi storage thành công rồi dừng trước khi commit offset, message có thể được đọc lại sau khi restart. Nếu offset được commit trước khi storage ghi bền vững, sự cố có thể làm message không được xử lý lại. Hành vi chính xác phụ thuộc Kafka receiver và cơ chế offset của phiên bản đang dùng; cần kiểm tra tài liệu component và thử nghiệm phục hồi.

Trong thực tế, pipeline thường phải chấp nhận khả năng **at-least-once** ở một số chặng: message có thể được giao lại và tạo bản ghi trùng nếu lần ghi trước đã thành công nhưng offset chưa được commit. Idempotent producer giúp giảm một số duplicate do retry phía producer, nhưng không tự bảo đảm exactly-once xuyên suốt từ collector qua Kafka tới storage.

Do đó:

- Không giả định mỗi span chỉ được ghi đúng một lần.
- Kiểm tra cách storage exporter ghi span và xử lý ID trùng.
- Tránh reset offset hoặc tạo consumer group mới khi chưa hiểu hậu quả.
- Khi replay, theo dõi write load, số lượng bản ghi và duplicate.
- Ghi rõ quy trình phục hồi offset và điều kiện chấp nhận xử lý lại.

## 8. Sampling và tính đầy đủ của trace

Sampling có thể diễn ra ở SDK, collector hoặc tầng xử lý sau Kafka tùy thiết kế:

- **Head sampling ở SDK:** quyết định sớm khi trace bắt đầu. Trace bị loại ở đây sẽ không được gửi tới collector/Kafka; Kafka không thể phục hồi span chưa từng được export.
- **Sampling ở collector trước Kafka:** giảm dữ liệu cần lưu trên broker nhưng collector phải có đủ thông tin cần thiết cho quyết định. Với tail sampling, cần gom các span của cùng trace trước khi quyết định.
- **Tail sampling sau Kafka:** có thể quyết định dựa trên lỗi hoặc latency khi ingester nhận dữ liệu, nhưng phải bảo đảm các span cần thiết của trace được đưa tới cùng nơi xử lý và có đủ thời gian chờ span đến muộn.

Nếu dùng tail sampling, chỉ partition theo trace ID là chưa đủ trong mọi trường hợp. Cần kiểm tra routing từ nhiều collector, số consumer, rebalance, thời gian giữ trace trong memory và khả năng span đến trễ. Tail sampling tiêu thụ bộ nhớ theo số trace đang chờ; giới hạn memory và decision wait time ảnh hưởng trực tiếp tới tỷ lệ trace đầy đủ.

Khi mục tiêu là lưu trace đầy đủ rồi mới sampling ở nơi khác, hãy tránh vô tình đặt head sampler hoặc filter loại span trước Kafka. Cần phân biệt rõ “không được tạo”, “được tạo nhưng bị sampler loại”, “được publish nhưng chưa consume” và “đã consume nhưng chưa ghi storage”. Đây là bốn nguyên nhân khác nhau khi tìm trace không thấy trong Jaeger.

## 9. Thiết kế và vận hành trên Kubernetes

### Tách workload theo vai trò

Có thể triển khai collector và ingester thành các Deployment riêng:

- Collector Deployment nhận OTLP từ ứng dụng qua Service nội bộ.
- Kafka chạy thành StatefulSet hoặc dịch vụ Kafka được quản lý, với persistent volume và cấu hình replication.
- Ingester Deployment kết nối Kafka và storage.
- Jaeger Query/UI được triển khai với cấu hình truy cập cùng backend storage.

Tách deployment cho phép scale collector theo số request OTLP và scale ingester theo consumer lag. Hãy dùng resource requests/limits hợp lý, readiness/liveness probe, disruption budget và anti-affinity phù hợp. Với Kafka tự quản lý, cần thiết kế persistent volume, broker placement, rack awareness và quy trình nâng cấp; không dùng filesystem ephemeral cho dữ liệu broker cần giữ qua lần thay pod.

### Mạng và bảo mật

Collector và ingester cần kết nối đúng bootstrap brokers và broker advertised listeners. Trong Kubernetes, bootstrap Service có thể trả về địa chỉ broker riêng; các địa chỉ được quảng bá phải phân giải và truy cập được từ namespace của workload. Cấu hình sai advertised listener có thể khiến client kết nối bootstrap thành công rồi thất bại khi trao đổi với broker cụ thể.

Dùng TLS và cơ chế xác thực phù hợp, chẳng hạn SASL nếu cụm Kafka yêu cầu. Cấp ACL tối thiểu: collector có quyền ghi topic; ingester có quyền đọc topic và dùng consumer group được cấp; thành phần quản trị có quyền riêng. Lưu secret trong Kubernetes Secret hoặc hệ thống quản lý secret phù hợp, tránh ghi mật khẩu hoặc token vào ConfigMap, YAML công khai hay log.

### Autoscaling

Collector có thể scale theo CPU, số request, số span được nhận hoặc exporter queue. Ingester nên được scale dựa trên consumer lag, consume throughput, storage write latency và số partition có thể phân công. CPU thấp không có nghĩa ingester đang khỏe: consumer có thể bị chặn bởi storage hoặc chờ I/O.

Không scale ingester vượt xa số partition rồi kỳ vọng tăng throughput. Nhiều consumer trong group sẽ ở trạng thái idle khi không có partition được gán. Việc tăng replica liên tục cũng có thể gây rebalance thường xuyên, làm giảm thông lượng trong lúc phân công lại.

## 10. Capacity planning

Kafka chỉ hữu ích nếu có đủ dung lượng để giữ backlog trong khoảng thời gian cần thiết. Có thể ước tính sơ bộ:

\[
\text{Dung lượng Kafka} \approx
\text{bytes ingest mỗi giây}
\times \text{retention (giây)}
\times \text{replication factor}
\]

Đây là ước tính dữ liệu thô; cần cộng overhead của record, index, segment, headroom vận hành, compression thực tế và dung lượng dự phòng khi broker mất. Nếu producer nén dữ liệu, hãy đo tỷ lệ nén từ workload thật thay vì giả định.

Ví dụ, nếu ingest trung bình 8 MB/s và muốn giữ backlog tối đa 6 giờ, dung lượng payload chưa tính replication là:

\[
8 \times 60 \times 60 \times 6 = 172{,}800\ \text{MB}
\]

Tương đương khoảng 173 GB theo đơn vị thập phân trước khi cộng replication, overhead và headroom. Với replication factor 3, dữ liệu được lưu trên các replica làm tổng dung lượng vật lý tăng xấp xỉ ba lần. Peak ingest có thể cao hơn trung bình nên phải dùng số đo theo giờ cao điểm.

Năng lực ingester cần được tính theo tốc độ ghi storage. Nếu collector ingest 100.000 span/s nhưng toàn bộ ingester chỉ ghi được 70.000 span/s, backlog tăng khoảng 30.000 span/s trong thời gian đó. Khi tải giảm, ingester phải có dư năng lực để xử lý backlog và trở lại trạng thái ổn định. Nếu throughput tiêu thụ luôn thấp hơn ingest, Kafka chỉ trì hoãn thời điểm đầy đĩa.

Các số liệu cần thu thập trước khi chọn partition và replica:

- Span/s trung bình và peak, kích thước span/message trung bình và phân bố.
- Tỷ lệ nén, replication factor, retention và dung lượng broker khả dụng.
- Write throughput, latency và giới hạn kết nối của storage.
- Thời gian phục hồi mong muốn sau khi ingester ngừng hoạt động.
- Số partition, số consumer, tốc độ rebalance và lag tối đa chấp nhận được.

## 11. Theo dõi sức khỏe và chẩn đoán mất dữ liệu

Hãy theo dõi từng ranh giới thay vì chỉ kiểm tra Jaeger UI:

| Tầng | Chỉ số hoặc log nên kiểm tra | Dấu hiệu sự cố |
|---|---|---|
| Ứng dụng | Export success/failure, SDK queue, dropped spans | Ứng dụng không gửi hoặc sampler loại dữ liệu |
| Collector | Accepted/refused spans, exporter send failures, retry, queue size, memory limiter | Collector nhận được nhưng không publish được |
| Kafka | Produce errors, request latency, under-replicated/offline partitions, disk, ISR, consumer lag | Broker không nhận message, mất replica hoặc backlog tăng |
| Ingester | Consume rate, decode errors, rebalance, offset progress, storage export errors | Message có trong Kafka nhưng không được ghi vào storage |
| Storage | Write latency, rejected writes, disk/heap, index errors, retention | Ingester gửi nhưng storage từ chối hoặc không lưu bền vững |
| Query | Query latency, lỗi truy vấn, trace search theo ID | Dữ liệu đã lưu nhưng không truy vấn được hoặc index chưa sẵn sàng |

Một quy trình điều tra trace không xuất hiện:

1. Lấy trace ID từ ứng dụng hoặc log tương quan; xác nhận SDK có tạo span và sampler có giữ trace.
2. Kiểm tra collector nhận OTLP và có exporter error hoặc queue tăng không.
3. Tìm message trong topic bằng công cụ Kafka phù hợp với encoding; xác minh đúng topic, partition và timestamp.
4. Kiểm tra consumer group của ingester, offset và lag của từng partition.
5. Kiểm tra log giải mã, processor drop và lỗi storage exporter ở ingester.
6. Nếu storage xác nhận đã ghi, kiểm tra index, retention, điều kiện truy vấn và thời gian dữ liệu sẵn sàng.

Không dùng việc “không tìm thấy trace trong UI” làm bằng chứng duy nhất rằng Kafka đã mất message. Trace có thể chưa được consume, đang chờ xử lý, đã bị sampling/filter, được ghi dưới service name khác hoặc chưa được index. Hãy đối chiếu trace ID và số liệu từng tầng.

### Các tình huống thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Collector exporter lỗi, Kafka không có message mới | Broker unavailable, sai listener, ACL, TLS hoặc topic | Kiểm tra kết nối từ pod collector, broker log, ACL và producer error |
| Kafka có message nhưng consumer lag tăng | Ingester dừng, thiếu partition consumer, storage chậm hoặc rebalance liên tục | Kiểm tra group state, lag, storage latency và số partition |
| Lag giảm nhưng Jaeger không thấy trace | Ingester decode lỗi, processor drop, storage exporter lỗi hoặc query/index chậm | Đối chiếu log ingester, storage write và query |
| Trace có span thiếu | Sampling, collector drop, span đến muộn, partitioning hoặc retention | Kiểm tra sampling và routing theo trace ID, exporter queue, timestamp |
| Sau restart xuất hiện span trùng | Message được giao lại do offset chưa commit sau khi storage write | Kiểm tra offset semantics, storage behavior và quy trình replay |
| Broker đầy đĩa | Retention quá dài, ingest cao hơn consume, replica/segment overhead | Giảm backlog bằng cách khôi phục consumer/storage, tăng dung lượng có kế hoạch và rà soát retention |
| Ingester tăng replica nhưng lag không giảm | Số partition ít, storage đã bão hòa hoặc consumer bị nghẽn I/O | Kiểm tra partition assignment và năng lực write storage trước khi scale tiếp |

## 12. Replay và phục hồi sau sự cố

Kafka cho phép consumer đọc lại message còn trong retention. Khả năng này hữu ích khi storage được khôi phục hoặc cần chạy lại một khoảng dữ liệu, nhưng replay có thể tạo tải ghi lớn và dữ liệu trùng. Trước khi replay:

1. Xác định khoảng thời gian và partition cần đọc lại.
2. Kiểm tra storage có đủ write capacity và dung lượng index.
3. Quyết định dùng consumer group hiện tại hay group riêng; ghi lại offset trước khi thay đổi.
4. Xác định cách xử lý duplicate và tác động tới truy vấn.
5. Giới hạn tốc độ replay nếu storage đang phục hồi.
6. Theo dõi lag, lỗi ghi và số trace có thể truy vấn sau khi hoàn tất.

Không reset offset về earliest cho group production chỉ để “thử xem có dữ liệu không”. Hành động này có thể làm toàn bộ topic được xử lý lại, tạo tải đột biến và bản ghi trùng. Nếu cần kiểm tra nội dung, dùng một consumer group thử nghiệm riêng với quyền đọc giới hạn và kế hoạch xóa group sau khi hoàn thành.

Retention phải dài hơn khoảng gián đoạn tối đa mà hệ thống muốn chịu, cộng thời gian phát hiện và khắc phục. Nếu Kafka giữ dữ liệu 6 giờ nhưng storage ngừng 10 giờ, các message cũ có thể hết hạn trước khi ingester phục hồi. Kafka không thể replay message đã bị xóa theo retention hoặc bị mất do sự cố vượt quá cấu hình replication.

## 13. Khi nào nên chọn kiến trúc này?

Nên cân nhắc collector–Kafka–ingester khi:

- Lưu lượng trace lớn hoặc có burst vượt khả năng ghi storage tức thời.
- Cần bảo trì, nâng cấp hoặc mở rộng storage độc lập với ingest.
- Muốn giữ backlog trong một khoảng thời gian có thể cấu hình và phục hồi consumer.
- Có đội ngũ đủ khả năng vận hành Kafka, theo dõi lag, partition, replication và bảo mật.
- Có nhu cầu tách nhiều luồng consumer hoặc thực hiện replay có kiểm soát.

Đường collector ghi trực tiếp storage thường phù hợp hơn khi:

- Lưu lượng thấp hoặc ổn định và storage đáp ứng được tải.
- Yêu cầu latency thấp, kiến trúc ít thành phần và vận hành đơn giản.
- Không cần buffer dài hạn hoặc replay qua message broker.
- Đội vận hành chưa có Kafka hoặc không muốn nhận thêm một hệ thống stateful quan trọng.

Quyết định cuối cùng nên dựa trên phép đo ingest, write throughput, thời gian phục hồi, yêu cầu độ bền và năng lực vận hành. Kafka giải quyết vấn đề tách tải và lưu backlog; nó không sửa được storage có throughput thấp kéo dài, cấu hình sampling sai hoặc ứng dụng không truyền trace context.

## 14. Checklist thiết kế

Trước khi đưa kiến trúc collector–Kafka–ingester vào production, hãy xác nhận:

- Jaeger v2 image/build có các Kafka receiver/exporter và Jaeger storage component cần thiết.
- Collector và ingester dùng encoding tương thích, cùng topic và đúng broker listener.
- Topic có partition, replication, retention, ACL và dung lượng theo tải đo được.
- Producer acknowledgement, retry, queue và consumer offset phù hợp với mục tiêu độ bền.
- Consumer group ID ổn định; số ingester phù hợp số partition và năng lực storage.
- Nếu cần tail sampling hoặc trace affinity, đã kiểm chứng cách phân vùng theo trace ID và xử lý span đến muộn.
- Storage có đủ write throughput, dung lượng, index và retention.
- Dashboard/cảnh báo bao phủ collector errors, Kafka health, consumer lag, ingester errors và storage failures.
- Quy trình replay, reset offset, rollback và xử lý duplicate đã được thử nghiệm.
- TLS, authentication, ACL, secret và network policy được cấu hình theo quyền tối thiểu.

Mô hình collector–Kafka–ingester tạo ra một ranh giới rõ giữa tiếp nhận và lưu trữ trace. Khi cấu hình đúng, Kafka giúp hấp thụ burst, duy trì backlog và cho phép phục hồi độc lập. Để giữ trace đầy đủ và có thể truy vấn, cần vận hành đồng bộ cả producer, broker, consumer, storage và query; theo dõi lag cùng lỗi ở từng chặng; và xác định rõ trade-off giữa độ trễ, độ bền, chi phí và độ phức tạp.
