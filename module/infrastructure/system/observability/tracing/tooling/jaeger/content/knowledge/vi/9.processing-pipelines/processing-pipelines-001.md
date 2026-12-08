# Thiết kế đường đi từ receiver đến kho dữ liệu

Trong Jaeger v2, dữ liệu trace đi qua một pipeline dựa trên OpenTelemetry Collector trước khi được ghi vào kho lưu trữ. Pipeline xác định receiver nào tiếp nhận dữ liệu, processor nào kiểm tra hoặc biến đổi span, exporter nào chuyển dữ liệu tới đích và extension nào cung cấp dịch vụ bổ trợ như storage hoặc query. Thiết kế đúng đường đi giúp kiểm soát dữ liệu trước khi lưu, tách điểm ingest khỏi backend, mở rộng theo tải và xác định nơi trace bị từ chối hoặc thất lạc.

Một pipeline trace cơ bản có dạng:

~~~text
Ứng dụng OpenTelemetry
        |
        | OTLP/gRPC hoặc OTLP/HTTP
        v
Receiver
        |
        v
Processors theo thứ tự cấu hình
        |
        v
Exporter
        |
        v
Jaeger storage backend
        |
        v
Jaeger Query / UI
~~~

Receiver, processor và exporter tạo thành đường xử lý dữ liệu. Storage extension khai báo backend mà exporter sử dụng; query extension cung cấp khả năng truy vấn dữ liệu đã lưu. Query không phải một bước trong traces pipeline: nó đọc kho dữ liệu sau khi ingest hoàn tất.

## 1. Các thành phần cấu thành pipeline

### Receiver: điểm tiếp nhận dữ liệu

Receiver nhận telemetry từ ứng dụng hoặc một hệ thống upstream, giải mã giao thức và chuyển dữ liệu vào pipeline tương ứng. Với Jaeger v2, OTLP thường là giao thức ingest chính:

- OTLP/gRPC thường lắng nghe cổng 4317.
- OTLP/HTTP thường lắng nghe cổng 4318.

Các cổng này là mặc định phổ biến, có thể thay đổi theo cấu hình. Receiver cần được khai báo trong cấu hình và được tham chiếu trong pipeline của tín hiệu tương ứng. Việc khai báo receiver mà không đưa nó vào service pipeline không tạo ra một đường ingest hoạt động.

Receiver cũng là ranh giới đầu tiên cần theo dõi khi điều tra lỗi. Một request có thể không tới được Jaeger do DNS, Service, TLS hoặc mạng; có thể tới receiver nhưng bị từ chối vì payload sai hoặc vượt giới hạn. Vì vậy, cần phân biệt số request đến endpoint với số span thực sự được receiver chấp nhận.

### Processor: xử lý dữ liệu trước khi xuất

Processor nhận telemetry từ receiver hoặc processor đứng trước, sau đó chuyển tiếp dữ liệu đã xử lý. Các processor thường dùng cho trace:

| Processor | Mục đích | Lưu ý |
|---|---|---|
| memory_limiter | Giới hạn áp lực bộ nhớ của Collector | Đặt sớm trong pipeline; không phải công cụ cắt nhỏ span |
| batch | Gom span thành batch để giảm overhead export | Thường đặt gần cuối pipeline |
| attributes | Thêm, sửa hoặc xóa span attribute | Tránh ghi đè dữ liệu định danh ngoài ý muốn |
| resource | Thêm hoặc sửa resource attribute | service.name cần ổn định theo dịch vụ logic |
| filter | Loại telemetry theo điều kiện | Có thể làm span biến mất có chủ đích |
| transform | Biến đổi dữ liệu theo quy tắc | Kiểm tra biểu thức và kiểu dữ liệu trước khi áp dụng |
| tail_sampling | Quyết định giữ trace sau khi quan sát các span | Cần gom span của cùng trace vào cùng nơi xử lý |

Processor chạy theo thứ tự được khai báo trong pipeline. Thứ tự ảnh hưởng tới kết quả: nếu filter chạy trước transform, điều kiện filter nhìn thấy dữ liệu ban đầu; nếu transform chạy trước, điều kiện có thể dựa trên giá trị đã thay đổi. Memory limiter thường đặt đầu pipeline để bảo vệ Collector trước các bước có thể tiêu thụ thêm bộ nhớ; batch thường đặt cuối để gom dữ liệu sau khi đã xử lý.

### Exporter: chuyển dữ liệu tới đích

Exporter gửi dữ liệu đã qua processor tới backend hoặc hệ thống tiếp theo. Trong Jaeger v2, Jaeger storage exporter ghi trace vào backend đã được khai báo trong storage extension. Tùy bản phân phối, Collector có thể có thêm exporter để chuyển trace sang Kafka hoặc một Collector khác.

Exporter là một ranh giới vận hành quan trọng. Receiver có thể nhận thành công nhưng exporter vẫn thất bại vì backend không sẵn sàng, lỗi xác thực, timeout, giới hạn ghi hoặc sai cấu hình storage. Khi đánh giá ingest, phải theo dõi cả accepted spans ở receiver và sent/failed spans ở exporter.

### Extension: dịch vụ và chức năng ngoài pipeline

Extension cung cấp chức năng dùng chung hoặc dịch vụ bổ trợ cho tiến trình. Với Jaeger v2, các extension thường gặp là:

- jaeger_storage: khai báo một hoặc nhiều backend lưu trace.
- jaeger_query: cấu hình truy cập storage và cung cấp API/UI truy vấn.
- Các extension khác nếu bản phân phối và kiến trúc cần chúng.

Extension được khai báo trong khối extensions và cần được bật trong service.extensions. Chỉ khai báo extension mà không kích hoạt nó chưa đủ để dịch vụ đó chạy. Extension không nằm trong danh sách receivers/processors/exporters của traces pipeline vì nó không phải một bước truyền span.

## 2. Từ khai báo component đến pipeline đang hoạt động

Cấu hình OpenTelemetry Collector có hai phần cần đọc cùng nhau:

1. Các khối receivers, processors, exporters và extensions định nghĩa component cùng tham số của chúng.
2. Khối service kết nối các component thành pipeline và bật extension.

Một component có thể được khai báo nhưng không được sử dụng. Ví dụ, khai báo OTLP receiver mà không tham chiếu nó trong service.pipelines.traces sẽ không tạo đường nhận trace. Tương tự, exporter đã khai báo nhưng không nằm trong pipeline sẽ không nhận dữ liệu. Nếu query extension không được bật trong service.extensions, API/UI truy vấn có thể không khởi động như mong đợi.

Tên component thường có dạng loại và tên instance. Khi component chỉ có một instance, tên thường đơn giản như otlp hoặc batch. Nếu có nhiều instance cùng loại, tên định danh cần phân biệt chúng; pipeline tham chiếu đúng instance đó. Tên component phải có trong binary/image đang chạy và đúng schema của release.

## 3. Ví dụ pipeline trace tối thiểu của Jaeger v2

Ví dụ sau minh họa một đường ingest local từ OTLP tới memory storage. Memory storage phù hợp để kiểm tra pipeline và truy vấn trong môi trường thử nghiệm; dữ liệu không bền vững khi tiến trình dừng hoặc khởi động lại.

~~~yaml
extensions:
  jaeger_storage:
    backends:
      local:
        memory:
          max_traces: 100000
  jaeger_query:
    storage:
      traces: local
      traces_archive: local

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
    spike_limit_mib: 256
  batch:
    send_batch_size: 1024
    timeout: 1s

exporters:
  jaeger_storage_exporter:
    trace_storage: local

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage_exporter]
~~~

Đường đi trong ví dụ:

1. OTLP receiver nhận trace qua gRPC hoặc HTTP.
2. memory_limiter kiểm soát mức sử dụng bộ nhớ của Collector.
3. batch gom span trước khi export.
4. jaeger_storage_exporter ghi trace vào backend local đã khai báo trong jaeger_storage.
5. jaeger_query sử dụng cùng backend để phục vụ tìm kiếm và xem trace.

Tên component và trường cấu hình phải được xác nhận với Jaeger v2 image/build cụ thể. Một số bản phân phối có thể không đóng gói mọi receiver, processor hoặc exporter của OpenTelemetry Collector. Cấu hình backend production cũng cần thay memory storage bằng loại storage được hỗ trợ và khai báo các thông tin kết nối, xác thực, TLS, retention và tài nguyên cần thiết.

Không coi việc tiến trình khởi động thành công là bằng chứng toàn bộ đường đi hoạt động. Hãy gửi một trace mẫu, xác nhận receiver nhận dữ liệu, exporter ghi thành công và Query API tìm thấy trace.

## 4. Chọn thứ tự processor

Thứ tự processor cần phản ánh mục tiêu xử lý và tác động của từng bước.

Một trình tự thường dùng:

~~~text
OTLP receiver
    |
    v
memory_limiter
    |
    v
resource / attributes / transform
    |
    v
filter hoặc sampling
    |
    v
batch
    |
    v
storage exporter
~~~

Đây là thứ tự tham khảo; pipeline thực tế phụ thuộc chính sách dữ liệu:

- **memory_limiter trước:** hạn chế áp lực bộ nhớ khi dữ liệu bắt đầu đi vào pipeline.
- **Chuẩn hóa resource/attributes:** bổ sung hoặc sửa metadata trước khi dùng nó trong điều kiện filter hoặc sampling.
- **Filter:** loại dữ liệu không cần lưu, chẳng hạn span từ health check nếu chính sách yêu cầu.
- **Sampling:** quyết định trace nào được giữ theo chính sách head hoặc tail sampling phù hợp với kiến trúc.
- **Batch cuối:** gom những span còn lại sau các bước xử lý.

Không xóa hoặc ghi đè service.name một cách tùy tiện. Nếu resource thiếu service.name, có thể bổ sung theo quy tắc rõ ràng; nếu đã có giá trị, cần xác định chính sách ưu tiên. Gán mọi span về cùng một service sẽ làm sai service graph và gây khó điều tra.

### Batch không phải giới hạn kích thước span

Batch processor gom nhiều span để export hiệu quả. send_batch_size thường là ngưỡng kích hoạt gửi batch; nếu cần giới hạn kích thước batch tối đa, hãy xem trường tương ứng như send_batch_max_size trong phiên bản component đang dùng. Giảm batch có thể xử lý request chứa quá nhiều span, nhưng không làm một span đơn lẻ với attribute quá lớn trở nên nhỏ hơn.

Batch cũng không bảo đảm exporter đã ghi bền vững. Nó chỉ điều chỉnh cách gom và chuyển dữ liệu trong pipeline. Khi exporter hoặc storage gặp lỗi, cần xem retry, sending queue và hành vi backpressure của component cụ thể.

## 5. Filter và biến đổi dữ liệu trước khi lưu

Filter hữu ích khi tổ chức có chính sách loại một số span không phục vụ điều tra. Ví dụ, có thể loại health check có tần suất cao hoặc span từ endpoint nội bộ không có giá trị quan sát. Tuy nhiên, điều kiện filter sai có thể làm mất trace quan trọng.

Trước khi bật filter:

1. Xác định chính xác attribute và kiểu dữ liệu dùng trong điều kiện.
2. Kiểm tra tỷ lệ span sẽ bị loại trên dữ liệu thử nghiệm.
3. Bảo đảm filter không loại span lỗi hoặc trace cần giữ cho điều tra.
4. Theo dõi metric dropped spans sau khi triển khai.
5. Lưu lại phiên bản cấu hình và khả năng rollback.

Attributes và transform processor có thể chuẩn hóa dữ liệu, loại trường nhạy cảm hoặc thêm nhãn môi trường. Không đưa token, cookie, authorization header, request body hay thông tin cá nhân vào trace. Khi cần tham chiếu một bản ghi nghiệp vụ, chỉ ghi identifier đã được chính sách dữ liệu phê duyệt.

Nếu thay đổi thuộc tính dùng để truy vấn, hãy kiểm tra lại dashboard, alert và query đã phụ thuộc vào tên cũ. Biến đổi dữ liệu ở pipeline có thể ảnh hưởng tới khả năng tương thích của công cụ phân tích downstream.

## 6. Đặt sampling ở đúng vị trí

Sampling có thể diễn ra ở nhiều tầng:

- **Head sampling trong SDK:** quyết định khi trace bắt đầu. Trace bị loại sẽ không được gửi tới receiver.
- **Sampling trong Collector:** quyết định sau khi receiver đã nhận dữ liệu. Có thể giảm dữ liệu trước khi ghi storage.
- **Tail sampling:** quyết định dựa trên các span của trace, ví dụ giữ trace lỗi hoặc trace có latency cao.

Tail sampling cần có đủ span để đưa ra quyết định. Nếu các span của cùng trace được phân phối tới nhiều Collector instance, mỗi instance có thể chỉ nhìn thấy một phần trace và đưa ra quyết định sai. Cần cấu hình định tuyến theo trace ID để các span của cùng trace đến cùng tail-sampling processor, hoặc dùng kiến trúc gateway/collector chuyên dụng có khả năng duy trì trace affinity.

Một kiến trúc minh họa:

~~~text
Ứng dụng
   |
   v
Gateway collector nhận OTLP
   |
   v
Định tuyến theo trace ID
   |
   v
Collector tail-sampling
   |
   v
Batch
   |
   v
Jaeger storage
~~~

Tail sampling thường cần bộ nhớ để giữ các trace chưa đủ dữ liệu, cùng decision wait time để chờ span đến muộn. Nếu thời gian chờ quá ngắn, trace có thể bị quyết định khi chưa đủ span; nếu quá dài, bộ nhớ tăng. Cần thử nghiệm với độ trễ và thứ tự đến của span trong workload thực tế.

Không đặt tail sampling vào một pipeline phân tán tùy tiện rồi giả định trace luôn đầy đủ. Kiểm tra load balancing, routing key, số replica, rebalance và các span đến muộn trước khi đưa chính sách vào production.

## 7. Một receiver có thể cấp dữ liệu cho nhiều đích

Collector hỗ trợ cấu hình nhiều exporter trong cùng pipeline để fan-out dữ liệu. Ví dụ, một luồng trace có thể vừa ghi vào Jaeger storage vừa chuyển bản sao tới một hệ thống downstream nếu kiến trúc và component hỗ trợ.

~~~yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage_exporter, otlp/secondary]
~~~

Đoạn trên chỉ minh họa cách khai báo nhiều exporter. Component otlp/secondary phải được khai báo ở khối exporters, endpoint đích phải có thể truy cập và component phải có trong image. Hai đích có thể có latency, lỗi và chính sách retry khác nhau.

Fan-out làm tăng lưu lượng mạng và chi phí xử lý. Nếu một exporter chậm hoặc lỗi, hành vi tiếp tục hay backpressure phụ thuộc cơ chế fan-out và cấu hình của Collector version. Cần theo dõi lỗi từng exporter, không chỉ tổng số span nhận vào. Tránh gửi cùng trace tới nhiều backend nếu không có mục đích rõ ràng vì điều đó làm tăng chi phí và tạo nhiều bản dữ liệu cần quản lý.

## 8. Tách ingest, xử lý và storage theo quy mô

Ở môi trường nhỏ, Jaeger v2 all-in-one có thể chạy receiver, processor, storage và query trong một tiến trình. Mô hình này giảm số thành phần và thuận tiện cho phát triển.

Khi tải tăng hoặc cần tách vòng đời, có thể triển khai các vai trò riêng:

~~~text
Ứng dụng
   |
   v
Collector gateway
   |
   | OTLP hoặc Kafka
   v
Collector / ingester tier
   |
   v
Storage backend
   |
   v
Query service và UI
~~~

Tách tầng giúp scale collector theo số request ingest và scale ingester theo tốc độ ghi storage. Kafka có thể làm buffer giữa các tầng nếu cần hấp thụ burst, duy trì backlog và phục hồi consumer. Đổi lại, hệ thống có thêm broker, topic, partition, consumer group, retention, ACL và yêu cầu theo dõi lag.

Không cần thêm Kafka chỉ vì Jaeger v2 hỗ trợ pipeline. Nếu storage ghi trực tiếp đáp ứng tải và thời gian sẵn sàng, pipeline đơn giản thường dễ vận hành hơn. Chỉ thêm tầng trung gian khi có yêu cầu đo được về burst, cách ly lỗi, replay hoặc mở rộng độc lập.

## 9. Backpressure, retry và hàng đợi exporter

Pipeline phải xử lý trường hợp tốc độ ingest cao hơn tốc độ export. Nếu receiver nhận nhanh hơn storage ghi, dữ liệu có thể tích tụ trong processor hoặc queue của exporter. Khi queue đầy, Collector có thể từ chối hoặc làm rơi dữ liệu tùy component và cấu hình.

Các cơ chế cần hiểu:

| Cơ chế | Vai trò | Rủi ro nếu cấu hình sai |
|---|---|---|
| Batch | Gom dữ liệu để giảm overhead | Batch quá lớn tăng bộ nhớ và kích thước request |
| Sending queue | Giữ dữ liệu chờ exporter gửi | Queue đầy làm từ chối/drop; queue memory lớn có thể gây OOM |
| Retry | Thử gửi lại khi lỗi tạm thời | Retry vô hạn hoặc quá lâu làm backlog tăng |
| Memory limiter | Giữ bộ nhớ tiến trình trong ngưỡng | Ngưỡng không phù hợp làm từ chối dữ liệu hoặc không bảo vệ được tiến trình |
| Persistent queue | Giữ dữ liệu qua restart nếu exporter/component hỗ trợ và được cấu hình | Cần volume bền vững, quản lý dung lượng và kiểm tra semantics |

Retry phù hợp với lỗi tạm thời như backend unavailable hoặc timeout. Lỗi payload không hợp lệ, schema sai hoặc request vượt giới hạn thường không được khắc phục bằng retry lặp lại. Cần phân loại lỗi để tránh tạo vòng lặp gửi lại vô ích.

Không giả định mọi exporter của Jaeger v2 có cùng tính năng queue, retry hoặc persistent storage. Kiểm tra component cụ thể trong bản phân phối, tài liệu release và metric của exporter. Nếu dùng Kafka, retention của topic và offset consumer là một lớp buffer riêng, không thay thế việc quản lý queue trong collector.

## 10. Cấu hình pipeline và triển khai trên Kubernetes

Trong Kubernetes, receiver thường được công bố qua Service nội bộ. Ứng dụng cấu hình OTLP endpoint theo DNS của Service, protocol, TLS và cổng. Không dùng localhost khi Jaeger chạy ở pod khác.

Các thành phần cần đồng bộ:

- ConfigMap chứa YAML pipeline.
- Deployment hoặc StatefulSet dùng đúng Jaeger v2 image tag/digest.
- Service công bố đúng receiver ports và query endpoint.
- Secret chứa credentials và chứng thư nếu backend hoặc client yêu cầu.
- Readiness/liveness probe phản ánh trạng thái tiến trình và component thiết yếu.
- Resource requests/limits phù hợp với tốc độ ingest và processor.
- NetworkPolicy cho phép đúng luồng từ ứng dụng tới receiver và từ Jaeger tới storage.

Ví dụ Service nội bộ cho OTLP:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: jaeger-collector
spec:
  selector:
    app: jaeger
  ports:
    - name: otlp-grpc
      port: 4317
      targetPort: 4317
      protocol: TCP
    - name: otlp-http
      port: 4318
      targetPort: 4318
      protocol: TCP
~~~

Selector phải khớp label của pod collector thực tế. Nếu collector và query chạy ở Deployment riêng, không dùng chung selector hoặc Service port sai role. Chỉ công bố những endpoint cần thiết; giới hạn quyền truy cập UI/query và ingest theo mạng nội bộ, authentication và TLS phù hợp.

Khi thay ConfigMap, cần rollout các pod đang mount cấu hình theo cách ứng dụng triển khai yêu cầu. Kiểm tra tất cả replica dùng cùng image digest và config hash. Một số pod chạy cấu hình cũ trong khi pod khác đã cập nhật có thể tạo ra kết quả ingest không nhất quán.

## 11. Theo dõi từng chặng của pipeline

Không chỉ đo số trace trong Jaeger UI. Hãy quan sát dữ liệu tại từng ranh giới:

| Chặng | Metric/log cần quan sát | Câu hỏi |
|---|---|---|
| Receiver | Accepted/refused spans, request errors | Có bao nhiêu span đã được nhận và bao nhiêu bị từ chối? |
| Processor | Dropped spans, memory usage, processor errors | Có bước nào lọc hoặc từ chối span không? |
| Exporter | Sent/failed spans, retry, queue size/capacity | Dữ liệu có được gửi tới backend không? |
| Storage | Write latency, rejected writes, index health, disk/heap | Backend có ghi bền vững và lập chỉ mục được không? |
| Query | Query latency, errors, trace lookup | Trace đã lưu có thể truy vấn không? |

Tên metric cụ thể phụ thuộc phiên bản Collector và component; hãy xem telemetry nội bộ của bản phân phối đang chạy. Khi so sánh, dùng cùng khoảng thời gian và cùng đơn vị. Ví dụ, số request OTLP không tương đương số span vì một request có thể chứa nhiều span.

Một quy trình điều tra trace không xuất hiện:

1. Lấy trace ID và xác nhận SDK đã tạo/export span.
2. Kiểm tra receiver accepted/refused spans và lỗi OTLP.
3. Kiểm tra processor drop, sampling và memory limiter.
4. Kiểm tra exporter sent/failed spans, retry và queue.
5. Kiểm tra storage write, index và retention.
6. Truy vấn Jaeger theo trace ID, service và time range phù hợp.

Nếu receiver nhận span nhưng exporter không gửi, tập trung vào processor/exporter. Nếu exporter báo thành công nhưng UI không thấy trace, kiểm tra backend và query. Nếu chỉ một số replica gặp lỗi, so sánh image, config hash, resource và network path của từng pod.

## 12. Lỗi cấu hình thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Tiến trình báo component không tồn tại | Image không đóng gói receiver/processor/exporter được tham chiếu | Chọn image/build có component phù hợp hoặc bỏ tham chiếu |
| Receiver khởi động nhưng không nhận trace | Không được nối vào traces pipeline, sai port hoặc bind address | Kiểm tra service.pipelines.traces và Service |
| Exporter không hoạt động | Exporter khai báo nhưng không được tham chiếu trong pipeline | Kiểm tra danh sách exporters của pipeline |
| Query UI không sẵn sàng | Query extension chưa khai báo hoặc chưa bật | Kiểm tra extensions và service.extensions |
| Trace có nhưng thiếu span | Filter/sampling, processor drop hoặc lỗi export | Kiểm tra từng processor và exporter |
| Trace bị chia hoặc thiếu quan hệ | Context propagation hoặc routing theo trace ID sai | Kiểm tra traceparent, links và trace affinity |
| Collector OOM | Batch/queue lớn, ingest burst hoặc processor giữ nhiều trace | Kiểm tra memory limiter, queue, batch và tail sampling |
| Storage write lỗi | Backend, credentials, TLS, quota hoặc index không sẵn sàng | Kiểm tra exporter và backend log |
| Replica trả kết quả khác nhau | Image/config chưa đồng nhất | So sánh digest, ConfigMap version và rollout status |

Khi cấu hình không hợp lệ, đọc log khởi động trước khi thay nhiều trường cùng lúc. Collector thường cho biết component nào không parse được, thiếu component hoặc pipeline tham chiếu sai. Ghi lại image tag, digest và config hash cùng lỗi để có thể tái hiện.

## 13. Quy trình thiết kế pipeline từ yêu cầu

Trước khi viết YAML, xác định:

1. **Nguồn dữ liệu:** ứng dụng nào gửi trace, dùng OTLP/gRPC hay OTLP/HTTP, có proxy hoặc service mesh không?
2. **Metadata:** service.name, environment, namespace và instance attributes nào cần giữ?
3. **Chính sách xử lý:** có cần transform, filter, sampling hoặc bảo vệ dữ liệu nhạy cảm không?
4. **Tải:** span/s trung bình và peak, kích thước span, batch size và số replica dự kiến?
5. **Đích lưu:** backend nào được hỗ trợ, cần retention, index, TLS và authentication ra sao?
6. **Truy vấn:** query service/UI nào sử dụng backend, ai được phép truy cập?
7. **Độ bền:** retry, queue, Kafka hoặc persistent queue có cần thiết không?
8. **Quan sát pipeline:** metric, log và alert nào xác định receiver, processor, exporter hoặc storage đang lỗi?

Sau đó thiết kế pipeline tối thiểu và kiểm chứng từng bước. Bắt đầu với receiver OTLP, memory limiter, batch và storage exporter. Khi luồng cơ bản hoạt động, thêm từng processor hoặc exporter một lần, đo ảnh hưởng tới số span, latency, bộ nhớ và lỗi. Giữ lại cấu hình đã biết là hoạt động được để rollback khi một thay đổi gây lỗi.

## 14. Checklist trước khi đưa pipeline vào production

- Mọi receiver, processor, exporter và extension đều có trong image/build được pin phiên bản.
- Receiver được nối vào đúng traces pipeline và công bố endpoint đúng giao thức.
- Processor có thứ tự rõ ràng; memory limiter đặt sớm, batch đặt gần cuối.
- Filter và sampling đã được kiểm thử trên trace đại diện, bao gồm trace lỗi.
- Tail sampling có routing/trace affinity và decision wait phù hợp.
- service.name và resource attributes ổn định, không ghi đè metadata sai.
- Exporter trỏ tới storage backend đúng và có credentials/TLS cần thiết.
- Query extension được bật và đọc đúng backend.
- Queue, retry, timeout và memory limit phù hợp với tải, có giới hạn và có metric theo dõi.
- Kubernetes Service, selector, ConfigMap, Secret, NetworkPolicy và probes khớp với role triển khai.
- Dashboard bao phủ receiver, processor, exporter, storage và query.
- Có quy trình kiểm thử trace ID mẫu, rollout, phục hồi và rollback.

Thiết kế đường đi từ receiver đến kho dữ liệu là quyết định trung tâm của Jaeger v2. Receiver xác định nơi trace đi vào; processor quyết định dữ liệu được bảo vệ, biến đổi hoặc giữ lại ra sao; exporter chuyển span tới backend; storage và query extension đảm nhiệm lưu trữ và truy vấn. Khi cấu hình từng component đúng release, quan sát từng ranh giới và kiểm thử bằng trace ID cụ thể, người vận hành có thể mở rộng pipeline mà vẫn xác định được nơi phát sinh lỗi hoặc mất dữ liệu.
