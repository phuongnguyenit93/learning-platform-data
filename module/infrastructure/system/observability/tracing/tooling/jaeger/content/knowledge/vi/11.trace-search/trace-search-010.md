# Phân biệt không có trace với dữ liệu chưa được ghi, chưa tìm thấy hoặc đã hết hạn

Khi tìm một request trong Jaeger mà không thấy trace, kết quả tìm kiếm rỗng chưa đủ để kết luận ứng dụng không tạo trace. Dữ liệu có thể chưa được tạo, bị sampling loại, còn nằm trong hàng đợi export, bị từ chối ở Collector, chưa ghi thành công vào storage, đã ghi nhưng truy vấn sai điều kiện, chưa được index hoặc đã hết thời hạn lưu trữ.

Trong Jaeger v2, đường đi của dữ liệu có nhiều chặng: OpenTelemetry SDK/agent tạo span, OTLP receiver tiếp nhận, processor xử lý, exporter ghi vào trace storage, rồi Jaeger Query Extension đọc storage để phục vụ UI và API. Mỗi chặng có thể tạo ra một trạng thái khác nhau. Chẩn đoán đúng cần xác định **span dừng ở chặng nào** và phân biệt bốn tình huống:

1. **Không được tạo hoặc không được gửi**: ứng dụng chưa instrument thao tác, sampler loại trace, exporter chưa flush hoặc không thể gửi.
2. **Đã gửi nhưng chưa được ghi**: Collector đã nhận request OTLP nhưng pipeline/exporter hoặc storage chưa hoàn tất việc lưu.
3. **Đã ghi nhưng chưa tìm thấy**: trace tồn tại trong storage nhưng truy vấn sai trace ID, service, operation, tag, khoảng thời gian hoặc query đang đọc backend khác.
4. **Đã hết hạn hoặc bị xóa**: trace từng được lưu nhưng retention, TTL hoặc thao tác quản trị đã xóa dữ liệu.

Một trường hợp thứ năm cần tách riêng là **query service hoặc storage đang lỗi**. Khi API trả lỗi, timeout hoặc không kết nối được backend, đó không phải bằng chứng trace không tồn tại.

## Trace đi qua những chặng nào trước khi xuất hiện trong Jaeger?

Jaeger v2 sử dụng kiến trúc dựa trên OpenTelemetry Collector. Một triển khai all-in-one hoặc collector/query tách riêng có thể có đường đi tổng quát như sau:

~~~mermaid
flowchart LR
    A["Ứng dụng / OpenTelemetry SDK"] --> B["OTLP receiver"]
    B --> C["Processors"]
    C --> D["Jaeger storage exporter"]
    D --> E[("Trace storage")]
    E --> F["Jaeger Query Extension"]
    F --> G["Jaeger UI / Query API"]
~~~

Ở từng chặng, cần phân biệt bằng chứng:

| Chặng | Bằng chứng cần tìm | Nếu không có bằng chứng |
| --- | --- | --- |
| SDK/instrumentation | Span được tạo, trace ID và span ID hợp lệ | Kiểm tra instrumentation, context và code tạo span |
| Sampling | Sampler quyết định giữ trace | Kiểm tra head sampler, parent-based sampler hoặc remote policy |
| Export từ SDK | OTLP export thành công, không có lỗi retry kéo dài | Kiểm tra endpoint, protocol, TLS, timeout và shutdown/flush |
| Collector receiver | Receiver đã nhận dữ liệu | Kiểm tra network, receiver config, request rejection và log |
| Processor | Span đi qua các processor cần thiết | Kiểm tra filter, tail sampling, memory limiter và thứ tự pipeline |
| Storage exporter | Exporter ghi thành công, queue không bị kẹt | Kiểm tra queue, retry, quyền ghi, backend và log exporter |
| Storage/query | Backend có trace và Query Extension đọc đúng backend | Kiểm tra cấu hình storage, index, retention và query health |

OTLP receiver trả phản hồi thành công chỉ xác nhận một chặng tiếp nhận theo ngữ nghĩa của receiver. Điều đó không tự động chứng minh mọi span đã được ghi bền vững vào storage. Với pipeline có queue hoặc processor bất đồng bộ, phải theo dõi kết quả exporter và backend ở chặng sau.

## Phân loại trạng thái trước khi điều tra

Không nên bắt đầu bằng cách thay đổi sampling hoặc tăng thời gian lưu trữ ngay. Trước hết, xác định loại triệu chứng đang gặp:

| Triệu chứng | Cách hiểu ban đầu | Kiểm tra tiếp theo |
| --- | --- | --- |
| Không biết trace ID và tìm kiếm theo service không có kết quả | Có thể ứng dụng chưa tạo/gửi trace, hoặc điều kiện tìm kiếm chưa đúng | Kiểm tra SDK, sampling, collector và time range |
| Có trace ID từ log nhưng Jaeger không mở được trace | Có thể trace chưa được ghi, đã hết hạn hoặc query đang đọc sai storage | Truy vấn trực tiếp theo trace ID, xem log exporter và backend |
| Search không trả kết quả nhưng truy vấn trace ID trực tiếp có dữ liệu | Trace đã được lưu; điều kiện search hoặc index không khớp | Bỏ tag filter, mở rộng time range và kiểm tra index/search |
| Trace xuất hiện sau vài giây | Dữ liệu đến muộn do batch, retry, queue, tail sampling hoặc index refresh | Đo độ trễ từ event time đến ingest/query visibility |
| Trace có nhưng thiếu một số span | Một phần dữ liệu đã đến; các span còn lại có thể bị sampling/filter hoặc mất ở pipeline | So sánh parent ID, span ID và log theo từng service |
| Trace từng có nhưng giờ không còn | Có thể retention/TTL hoặc thao tác xóa đã loại dữ liệu | Kiểm tra chính sách retention và lịch sử vận hành backend |
| Query trả 5xx, timeout hoặc lỗi storage | Query path đang lỗi | Kiểm tra Query Extension, kết nối và sức khỏe backend |

**Không có kết quả tìm kiếm** và **không có dữ liệu trong storage** là hai kết luận khác nhau. Cần có bằng chứng từ truy vấn theo trace ID hoặc backend trước khi xác định trace chưa từng được ghi.

## Bước 1: xác minh truy vấn và trace ID

### Kiểm tra trace ID

Trace ID thường được ghi trong log ứng dụng hoặc log gateway. Hãy sao chép chính xác giá trị 32 ký tự hex, giữ nguyên toàn bộ ký tự và không nhầm với span ID hoặc request ID của ứng dụng.

Một số hệ thống log ghi trace ID dạng chữ thường, một số công cụ hiển thị chữ hoa; hãy chuẩn hóa về định dạng hex mà client Jaeger chấp nhận. Nếu log chỉ chứa request ID riêng của ứng dụng, cần tìm cách ánh xạ request ID đó sang trace ID từ log correlation hoặc response metadata.

Với Jaeger v2, có thể truy vấn trace theo ID qua HTTP Query API v3:

~~~bash
curl -i "http://localhost:16686/api/v3/traces/4bf92f3577b34da6a3ce929d0e0e4736"
~~~

Endpoint trên là ví dụ cho Jaeger Query HTTP listener tại cổng 16686. Nếu hệ thống bật TLS, authentication hoặc reverse proxy prefix, hãy dùng URL và thông tin xác thực tương ứng. HTTP API v3 trả dữ liệu trace theo định dạng JSON dựa trên mô hình OTLP. Khi response có dữ liệu, trace đã được query service đọc từ storage; khi response rỗng hoặc not found, vẫn cần kiểm tra time range, retention và backend trước khi kết luận trace chưa từng được ghi.

### Mở rộng điều kiện tìm kiếm

Khi tìm trong Jaeger UI, hãy thử theo thứ tự:

1. Tìm bằng trace ID nếu đã biết ID.
2. Bỏ tag filter và các điều kiện tùy chọn.
3. Chọn đúng service name, kể cả dấu gạch nối hoặc hậu tố môi trường.
4. Chọn operation phù hợp với span name mà instrumentation thực tế tạo ra.
5. Mở rộng khoảng thời gian tìm kiếm.
6. Kiểm tra lại query sau khi chờ pipeline xử lý xong.

Search theo service/operation thường phụ thuộc các trường mà storage hỗ trợ index. Nếu operation name thay đổi theo instrumentation version hoặc service name không được đặt đúng, trace vẫn có thể tồn tại nhưng không xuất hiện trong bộ lọc mong đợi.

### Phân biệt trace ID và thời gian tìm kiếm

Trace ID xác định một trace; khoảng thời gian tìm kiếm thường dựa trên timestamp của span, đặc biệt là thời gian bắt đầu. Đây là **event time**, không phải thời điểm Collector nhận span hoặc thời điểm storage index xong.

Ví dụ:

~~~text
10:00:00.000  Request bắt đầu, span được tạo
10:00:00.250  Request kết thúc, SDK giữ span trong batch
10:00:05.000  Exporter retry sau lỗi mạng
10:00:08.000  Collector nhận span
10:00:09.000  Storage/query có thể tìm thấy trace
~~~

Nếu tìm theo khoảng thời gian 10:00:07–10:00:10, trace có thể không xuất hiện vì timestamp của span nằm ở 10:00:00. Hãy tìm theo thời gian sự kiện và mở rộng time range đủ rộng để bao phủ thao tác thực tế. Không dùng thời điểm ingest thay cho timestamp của span.

## Bước 2: xác minh ứng dụng có tạo span hay không

Nếu không có trace ID, cần xác minh ở nguồn phát trước. Một ứng dụng có thể xử lý request bình thường nhưng không tạo span cho thao tác đó vì:

- Chưa cài hoặc chưa bật instrumentation cho framework, HTTP client, database hoặc messaging library.
- SDK chưa được khởi tạo, exporter chưa được đăng ký hoặc resource chưa có `service.name`.
- Mã nghiệp vụ không tạo custom span ở thao tác cần quan sát.
- Span không được kết thúc đúng lifecycle hoặc tiến trình thoát trước khi batch được flush.
- Context không được extract nên downstream tạo trace ID mới, khiến trace không nằm trong trace gốc.

Với Java agent, kiểm tra JVM có nạp đúng `-javaagent`, phiên bản agent có hỗ trợ framework đang dùng và log khởi động agent. Với SDK, kiểm tra `TracerProvider`, exporter, `BatchSpanProcessor`, sampler và shutdown hook. Với Spring Boot hoặc framework integration, kiểm tra starter/bridge có được kích hoạt và không có SDK thứ hai xung đột.

Trong môi trường thử nghiệm, có thể dùng debug exporter hoặc log exporter để xác nhận span đã được SDK tạo. Không bật log telemetry chi tiết trên toàn production nếu chưa đánh giá chi phí và dữ liệu nhạy cảm.

### Kiểm tra service name và resource

Jaeger UI nhóm dữ liệu theo service. Nếu `service.name` thiếu hoặc không đúng, service có thể xuất hiện dưới tên mặc định hoặc không khớp với tên mà người vận hành tìm. Kiểm tra resource attributes:

~~~text
service.name = "checkout-api"
service.version = "1.4.2"
deployment.environment.name = "production"
~~~

`service.name` nên ổn định và phân biệt các service. Không đưa request ID, user ID hoặc trace ID vào service name vì điều đó làm danh sách service không thể quản lý.

## Bước 3: kiểm tra sampling tại ứng dụng

Head-based sampling quyết định giữ trace ngay khi bắt đầu. Nếu sampler loại trace, span thường không được export đến Collector. Do đó, Jaeger không thể tìm thấy trace dù request đã chạy thành công.

Kiểm tra các biến môi trường hoặc cấu hình SDK:

~~~bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
~~~

Ví dụ này giữ xấp xỉ 10% trace mới; trace có parent sẽ tuân theo quyết định của parent. Nếu tỷ lệ sampling thấp, một request cụ thể có thể không được ghi dù các request khác cùng service vẫn xuất hiện.

Với remote sampling, kiểm tra SDK có lấy được policy từ Jaeger hay không, policy mặc định, service/operation name và log lỗi khi truy cập sampling endpoint. Với tail sampling, kiểm tra Collector có nhận span trước khi quyết định hay không; tail sampler không thể khôi phục trace đã bị head sampler loại ở ứng dụng.

Để thử nghiệm có kiểm soát, có thể tạm dùng `always_on` trong môi trường local hoặc test để xác minh đường đi. Không thay đổi sampling production diện rộng chỉ để tìm một trace; hãy thay đổi có phạm vi và thời hạn rõ ràng.

## Bước 4: kiểm tra SDK exporter và OTLP transport

Ngay cả khi SDK tạo span và sampler giữ trace, exporter vẫn có thể không gửi được dữ liệu. Kiểm tra:

- Endpoint OTLP có đúng host, port và protocol không: gRPC thường dùng 4317, HTTP/protobuf thường dùng 4318.
- Ứng dụng có thể phân giải DNS và kết nối tới Collector/Jaeger không.
- TLS certificate, CA, authentication header và network policy có đúng không.
- Log exporter có báo timeout, connection refused, unauthenticated, unavailable hoặc payload bị từ chối không.
- Retry có tiếp tục tăng, queue có đầy và batch processor có được flush khi shutdown không.

Với container hoặc Kubernetes, `localhost` bên trong ứng dụng thường trỏ đến chính container/Pod đó. Nếu Jaeger nằm ở workload khác, hãy dùng DNS/service name có thể phân giải từ namespace và network của ứng dụng.

`BatchSpanProcessor` gửi span bất đồng bộ theo batch. Khi một tiến trình kết thúc đột ngột, span còn trong queue có thể không được gửi. Ứng dụng cần gọi shutdown/flush theo lifecycle phù hợp và dành đủ thời gian kết thúc trước khi container bị kill.

## Bước 5: kiểm tra Collector đã nhận và xử lý dữ liệu chưa

Collector có thể nhận OTLP nhưng dữ liệu chưa tới storage. Kiểm tra log và telemetry nội bộ của Collector theo từng pipeline:

### Receiver

Xác nhận OTLP receiver đang lắng nghe đúng địa chỉ, cổng và protocol. Nếu request không đến receiver, kiểm tra DNS, Service/Ingress, firewall, TLS, authentication và network policy. Nếu receiver từ chối payload, đọc lỗi cụ thể thay vì chỉ nhìn số request gửi từ ứng dụng.

### Processors

Kiểm tra thứ tự và cấu hình các processor:

- **memory_limiter** có thể tạo back-pressure hoặc từ chối dữ liệu khi Collector gần cạn bộ nhớ.
- **filter** có thể loại span theo thuộc tính, tên service hoặc điều kiện.
- **tail_sampling** có thể loại toàn bộ trace theo policy hoặc không giữ được span đến muộn.
- Processor tùy biến có thể đổi tên, xóa hoặc biến đổi thuộc tính dùng trong truy vấn.

Nếu chỉ một số span bị thiếu, hãy tìm policy lọc áp dụng cho từng span. Nếu toàn bộ trace bị thiếu, kiểm tra sampling decision, queue và lỗi pipeline.

### Exporter và queue

Kiểm tra exporter ghi Jaeger storage hoặc chuyển tiếp OTLP có kết nối được backend không. Theo dõi queue utilization, retry, send failure, số liệu dropped data và log exporter. Tên metric nội bộ có thể thay đổi theo Collector distribution và phiên bản; dùng telemetry thực tế được bật trong deployment.

Queue trong bộ nhớ có thể mất dữ liệu khi tiến trình restart hoặc OOM. Persistent queue có thể giảm rủi ro này nếu exporter và cấu hình hỗ trợ, nhưng cần kiểm tra filesystem, dung lượng, quyền ghi và cơ chế xác nhận dữ liệu.

Một phản hồi thành công từ receiver không thay thế bằng chứng exporter đã ghi xong. Hãy đối chiếu log exporter và trạng thái backend để xác định span đã qua khỏi Collector hay chưa.

## Bước 6: xác minh storage và Query Extension

Khi Collector báo ghi thành công nhưng Jaeger UI không tìm thấy trace, chuyển sang kiểm tra storage/query.

### Collector và query có dùng cùng backend không?

Trong Jaeger v2, storage được khai báo qua Jaeger Storage Extension. Exporter ghi vào một backend có tên; Query Extension phải tham chiếu đúng backend trace đó. Ví dụ:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      traces_main:
        elasticsearch:
          server_urls:
            - http://elasticsearch:9200

  jaeger_query:
    storage:
      traces: traces_main

service:
  extensions: [jaeger_storage, jaeger_query]
~~~

Đây là đoạn minh họa tên backend và cách query tham chiếu storage; các tùy chọn kết nối, xác thực, index và schema cần hoàn thiện theo backend thực tế. Nếu exporter ghi vào `traces_main` nhưng query đọc một backend khác, trace đã được ghi ở nơi này nhưng không xuất hiện trên UI đang mở.

Với kiến trúc tách collector và query, so sánh cấu hình storage thực tế của hai tiến trình. Đảm bảo chúng dùng cùng cluster, index/keyspace, namespace và quyền truy cập. Với memory storage, các tiến trình riêng không chia sẻ bộ nhớ; một query process không thể đọc span chỉ tồn tại trong memory của collector process khác.

### Kiểm tra backend có dữ liệu không

Nếu có quyền truy cập backend, truy vấn hoặc kiểm tra index theo trace ID bằng công cụ quản trị phù hợp với storage. Không sửa hoặc xóa index trong quá trình chẩn đoán. Mục tiêu là xác nhận:

- Trace ID có record/span trong backend hay không.
- Các index, shard, partition hoặc keyspace liên quan có hoạt động không.
- Backend có từ chối ghi, hết dung lượng hoặc đang phục hồi không.
- Query service có quyền đọc dữ liệu và dùng đúng cấu hình không.
- Index refresh hoặc consistency delay có làm dữ liệu mới chưa thể tìm kiếm ngay không.

Một số backend tìm kiếm phân tán có độ trễ giữa lúc nhận document và lúc document có thể được search. Trong khoảng đó, query theo ID hoặc search có thể chưa thấy dữ liệu dù thao tác ghi đã được chấp nhận. Hãy đo độ trễ ingest-to-search và đọc log backend trước khi kết luận mất dữ liệu.

### Query service có hoạt động không?

Nếu UI trả lỗi hoặc API timeout, kiểm tra log Jaeger Query Extension, endpoint HTTP/gRPC, health của backend, DNS và quyền truy cập. Nếu query service không kết nối được storage, kết quả rỗng hoặc lỗi có thể phản ánh sự cố đọc chứ không phải trace không tồn tại.

Phân biệt:

- **200 với trace payload**: query đã tìm được trace.
- **404 hoặc kết quả rỗng**: ID có thể không tồn tại trong backend đang truy vấn, đã hết hạn hoặc query path không đúng; cần đối chiếu backend.
- **401/403**: lỗi xác thực hoặc quyền truy cập.
- **5xx/timeout**: lỗi query service, storage hoặc mạng; không kết luận trace bị mất.

Mã trạng thái cụ thể có thể khác theo reverse proxy, API version và cách backend xử lý not-found. Luôn đọc response body và log server để xác định nguồn trả lỗi.

## Bước 7: xác định trace đã hết hạn hay bị xóa

Nếu trace từng xuất hiện nhưng hiện không còn, hãy kiểm tra retention của storage. Retention thường được thực thi bởi backend hoặc cơ chế quản lý index, chẳng hạn:

- Elasticsearch/OpenSearch: index lifecycle hoặc policy xóa index theo tuổi dữ liệu.
- Cassandra: TTL trên dữ liệu trace hoặc cơ chế compaction/expiry tương ứng.
- Backend khác: retention policy, object lifecycle hoặc tác vụ dọn dẹp do hệ thống vận hành cấu hình.

Jaeger Query chỉ có thể trả dữ liệu còn tồn tại trong storage. Nếu TTL đã xóa record, việc mở rộng time range hoặc tìm theo trace ID không thể khôi phục trace. Muốn điều tra cần bản backup/snapshot hoặc nguồn telemetry khác nếu đã được lưu.

Để phân biệt trace chưa từng được ghi với trace đã hết hạn, cần bằng chứng lịch sử: log ghi storage, audit log, backup, snapshot, dashboard ingestion hoặc kết quả truy vấn trước đó. Một trace không tìm thấy ở thời điểm hiện tại không cho biết nó đã từng tồn tại hay chưa.

### Đối chiếu retention với thời gian sự kiện

Retention thường tính từ timestamp dữ liệu hoặc tuổi index theo cơ chế backend. Nếu ứng dụng có clock skew lớn hoặc gửi span rất muộn, dữ liệu có thể được lưu trong index không như người vận hành dự đoán. Hãy kiểm tra timestamp span, thời điểm ingest và quy tắc rollover/TTL của backend.

Không tăng retention một cách tùy tiện để khắc phục lỗi tìm kiếm. Trước hết cần xác định trace bị xóa thật hay chỉ chưa được query đúng. Khi thay đổi retention, đánh giá dung lượng, chi phí, yêu cầu tuân thủ và thời gian cần giữ dữ liệu.

## Phân biệt các nguyên nhân bằng bằng chứng

| Trường hợp | Bằng chứng mạnh | Không nên kết luận chỉ từ |
| --- | --- | --- |
| Không tạo span | SDK debug/log không có span; instrumentation không chạy | UI search rỗng |
| Head sampler loại trace | Sampler decision là DROP hoặc cấu hình tỷ lệ loại trace | Không thấy trace trong storage |
| SDK chưa gửi | Exporter báo lỗi hoặc queue chưa flush | Ứng dụng trả HTTP 200 |
| Collector chưa nhận | Receiver không thấy request, network/endpoint lỗi | Chỉ nhìn log ứng dụng không có exception |
| Processor loại span/trace | Log/policy và telemetry cho thấy filter/tail sampler drop | Collector nhận OTLP thành công |
| Exporter chưa ghi | Queue/retry/send failure hoặc backend từ chối ghi | Receiver trả success |
| Đã ghi nhưng search sai | Query theo trace ID trả dữ liệu hoặc backend có record | Search theo service không có kết quả |
| Chưa index hoặc đến muộn | Backend nhận ghi nhưng search visibility xuất hiện sau đó | Truy vấn một lần ngay sau request |
| Đã hết hạn | TTL/index lifecycle/audit xác nhận đã xóa | Trace ID hiện không còn kết quả |
| Query/storage đang lỗi | 401/403/5xx/timeout, log backend hoặc query extension | Kết quả rỗng từ UI |

## Cây quyết định chẩn đoán

~~~mermaid
flowchart TD
    A["Không thấy trace trong Jaeger"] --> B{"Có trace ID từ log hoặc response?"}
    B -->|"Có"| C["Truy vấn trực tiếp theo trace ID"]
    B -->|"Không"| D["Kiểm tra SDK, instrumentation và sampling"]
    D --> E{"SDK tạo và export span?"}
    E -->|"Không"| F["Sửa instrumentation, sampler hoặc exporter"]
    E -->|"Có"| G["Kiểm tra OTLP receiver và Collector"]
    C --> H{"Query trả trace?"}
    H -->|"Có"| I["Search filter, service, operation hoặc time range sai"]
    H -->|"Không"| J["Kiểm tra storage, index và retention"]
    J --> K{"Backend có record?"}
    K -->|"Có"| L["Kiểm tra Query Extension, backend mapping và index"]
    K -->|"Không"| M["Kiểm tra exporter, processor, TTL và lịch sử ghi"]
    G --> N{"Collector export thành công?"}
    N -->|"Không"| O["Kiểm tra queue, retry, filter và backend"]
    N -->|"Có"| J
~~~

Sơ đồ là trình tự thu hẹp phạm vi. Trong thực tế, có thể cần kiểm tra song song log ứng dụng, Collector và storage theo cùng trace ID và khoảng thời gian.

## Ví dụ điều tra một trace không tìm thấy

Giả sử log của `checkout-api` ghi:

~~~text
timestamp=2026-12-08T10:00:00Z
level=INFO
trace_id=4bf92f3577b34da6a3ce929d0e0e4736
span_id=00f067aa0ba902b7
message="checkout completed"
~~~

Người vận hành tìm service `checkout-api` trong Jaeger nhưng không có kết quả. Thực hiện:

1. Dùng trace ID từ log để truy vấn trực tiếp, bỏ qua service/operation/tag filter.
2. Nếu query trả trace, trace đã được lưu; kiểm tra time range, service name, operation và index của điều kiện search ban đầu.
3. Nếu query không trả trace, kiểm tra log exporter của Java agent/SDK quanh thời điểm 10:00:00.
4. Nếu exporter gửi thành công, tìm trace ID trong log Collector và xác nhận receiver đã nhận span.
5. Nếu Collector nhận nhưng exporter ghi lỗi, kiểm tra queue, retry, backend endpoint và quyền ghi.
6. Nếu Collector ghi thành công, kiểm tra query extension có đọc đúng cluster/index và backend có record không.
7. Nếu backend không còn record, kiểm tra retention/TTL và lịch sử index deletion.

Giả sử cuối cùng phát hiện ứng dụng gửi OTLP đến `jaeger-collector` nhưng Jaeger Query đang đọc một Elasticsearch cluster khác. Khi sửa cấu hình storage để collector và query dùng cùng backend, trace xuất hiện mà không cần thay đổi instrumentation hoặc sampling. Đây là ví dụ cho thấy một trace có thể đã được ghi nhưng không có trong giao diện đang mở vì đường đọc và đường ghi không trỏ cùng nơi.

## Checklist vận hành để giảm thời gian tìm nguyên nhân

- Ghi trace ID và span ID vào log ứng dụng ở các ranh giới quan trọng.
- Giữ `service.name`, service version và environment nhất quán.
- Theo dõi SDK export failures, queue và flush/shutdown.
- Theo dõi OTLP receiver, processor drop, memory limiter, exporter queue và retry của Collector.
- Theo dõi write success/error, index health, storage capacity và query latency.
- Kiểm tra query theo trace ID trước khi kết luận search theo service không có dữ liệu.
- Mở rộng time range vì search thường dựa trên event time của span, không phải ingest time.
- Ghi nhận retention/TTL, index lifecycle và lịch sử xóa dữ liệu.
- Đồng bộ đồng hồ giữa các service và node để tránh sai lệch timestamp.
- Phân biệt kết quả rỗng với lỗi 401/403/5xx hoặc timeout của Query Extension.
- Dùng metrics độc lập để đối chiếu request rate với số trace được lưu; không coi số trace đã sampling là tổng request.

## Thực hành tốt

1. Khi không tìm thấy trace, lấy trace ID từ log hoặc response metadata trước khi thay đổi cấu hình.
2. Truy vấn trực tiếp theo trace ID, sau đó mới thử search theo service, operation và tag.
3. Xác định event time và ingest time; mở rộng khoảng thời gian nếu dữ liệu đến muộn.
4. Kiểm tra tuần tự SDK → sampling → OTLP → Collector → exporter → storage → Query Extension.
5. Dùng log/metrics của từng chặng để chứng minh dữ liệu đã đi đến đâu.
6. Kiểm tra collector và query có cùng storage backend, index/keyspace và namespace.
7. Chỉ kết luận hết hạn khi có bằng chứng từ retention/TTL hoặc lịch sử xóa.
8. Giữ trace ID trong log để liên kết sự kiện ứng dụng với Jaeger.
9. Bảo vệ trace và log vì chúng có thể chứa thông tin nhạy cảm; không ghi token, mật khẩu hoặc payload cá nhân.
10. Ghi lại thời điểm, trace ID, service, query điều kiện và bằng chứng ở mỗi chặng để lần điều tra sau có thể tái hiện.

## Tài liệu tham khảo

- [Jaeger v2 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [Jaeger v2 – APIs](https://www.jaegertracing.io/docs/2.23/architecture/apis/)
- [OpenTelemetry – Collector configuration](https://opentelemetry.io/docs/collector/configuration/)
- [OpenTelemetry – Sampling](https://opentelemetry.io/docs/concepts/sampling/)
- [OpenTelemetry – Context propagation](https://opentelemetry.io/docs/concepts/context-propagation/)
