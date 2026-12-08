# Mẫu liên kết dựa trên trace ID, thuộc tính và khoảng thời gian

Trong module **OBSERVABILITY_TRACING_TOOLING_JAEGER**, bài học này hướng dẫn thiết kế liên kết từ trace và span sang logs, metrics, deployment, runbook hoặc hệ thống nghiệp vụ. Một trace cho biết các thao tác phân tán diễn ra như thế nào; liên kết phù hợp giúp người vận hành chuyển từ dấu hiệu trong trace sang bằng chứng ở hệ thống khác mà không phải tìm kiếm thủ công. Ba dữ liệu thường dùng để tạo liên kết là Trace ID, thuộc tính của span/resource và khoảng thời gian thực thi.

Jaeger v2 tiếp nhận trace qua OpenTelemetry/OTLP, xử lý chúng trong pipeline Collector, lưu trữ và cung cấp khả năng truy vấn. Việc tạo deep link trong giao diện Jaeger, plugin hoặc cổng quan sát có thể phụ thuộc phiên bản và cấu hình. Vì vậy, cần phân biệt dữ liệu tương quan được instrument trong telemetry với tính năng dựng liên kết của từng UI. Các mẫu trong bài là quy ước tích hợp có thể áp dụng; cú pháp placeholder và vị trí cấu hình phải được xác minh theo extension hoặc giao diện thực tế.

## 1. Ba nguồn dữ liệu để tạo liên kết

Một liên kết hữu ích thường kết hợp một hoặc nhiều nhóm dữ liệu:

| Nguồn | Ví dụ | Dùng để mở |
|---|---|---|
| Trace ID | trace_id | Chính xác một trace trong Jaeger hoặc công cụ hỗ trợ trace correlation |
| Span attributes/resource attributes | service.name, http.route, k8s.namespace.name, db.system | Logs, service dashboard, database monitoring, Kubernetes hoặc runbook |
| Khoảng thời gian | Span start/end, trace start/end | Logs và metrics trong cùng cửa sổ sự cố |

Mỗi nguồn giải quyết một vấn đề khác nhau:

- Trace ID xác định một lần thực thi phân tán.
- Span ID xác định một thao tác cụ thể trong trace.
- Thuộc tính cho biết service, operation, môi trường, dependency hoặc loại lỗi.
- Khoảng thời gian giới hạn dữ liệu cần tìm và giúp tránh kết quả không liên quan.

Không nên chỉ tạo một URL chung cho mọi span. Một span HTTP server, một span database client và một span consumer có ngữ cảnh khác nhau. Liên kết tốt cần dùng những thuộc tính có ý nghĩa ở đúng loại span và có fallback khi thuộc tính không tồn tại.

## 2. Liên kết trực tiếp bằng Trace ID

Trace ID là khóa tương quan tốt nhất để mở lại toàn bộ trace. Khi log, event hoặc alert có Trace ID, người vận hành có thể chuyển thẳng sang trace thay vì tìm theo service và thời gian.

Một đường dẫn API Query thường dùng để lấy trace theo ID có dạng:

~~~text
GET /api/traces/{traceID}
~~~

Đây là route API đọc; URL giao diện Jaeger để mở trang trace có thể khác theo phiên bản, base path hoặc reverse proxy. Không giả định đường dẫn UI luôn giống nhau. Hãy lấy URL thực tế từ trình duyệt hoặc tài liệu của đúng Jaeger deployment.

Ví dụ một bản ghi log có cấu trúc:

~~~json
{
  "timestamp": "2026-12-08T10:15:30.120Z",
  "severity": "ERROR",
  "service.name": "checkout-api",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "message": "payment provider timeout"
}
~~~

Khi người trực nhận alert hoặc mở log này, liên kết theo Trace ID giúp xem cây span, quan hệ cha-con, thời gian và các dependency liên quan. Span ID bổ sung khả năng tập trung vào đúng thao tác lỗi nếu giao diện hoặc công cụ đích hỗ trợ deep link tới span cụ thể.

Cần kiểm tra định dạng Trace ID trước khi dựng URL. W3C Trace Context dùng Trace ID 16 byte, thường biểu diễn thành 32 ký tự hexadecimal; Span ID có 8 byte, thường biểu diễn thành 16 ký tự hexadecimal. Không nối chuỗi không được kiểm tra vào URL hoặc SQL query.

## 3. Dùng span attributes để mở đúng hệ thống đích

Trace ID chỉ xác định trace. Để tạo liên kết tới dashboard hoặc runbook phù hợp, cần thuộc tính mô tả service và thao tác.

Một số thuộc tính thường hữu ích:

| Thuộc tính | Ý nghĩa | Ví dụ đích liên kết |
|---|---|---|
| service.name | Tên service | Dashboard service |
| deployment.environment.name | Môi trường triển khai | Dashboard production/staging |
| service.namespace | Nhóm hoặc miền service | Trang danh mục hệ thống |
| k8s.namespace.name | Kubernetes namespace | Cluster/namespace dashboard |
| k8s.cluster.name | Tên cluster nếu được instrument | Trang vận hành cluster |
| http.route | Route HTTP đã chuẩn hóa | Dashboard endpoint |
| rpc.service, rpc.method | Dịch vụ và method RPC | RPC service dashboard |
| db.system, db.namespace | Loại database và namespace | Database monitoring |
| messaging.destination.name | Topic hoặc queue | Kafka/queue dashboard |
| error.type | Nhóm lỗi | Runbook xử lý lỗi |

Tên thuộc tính cần theo semantic conventions của OpenTelemetry và phiên bản instrumentation đang dùng. Một số thuộc tính có thể thay đổi tên hoặc trạng thái ổn định qua các phiên bản; hãy kiểm tra dữ liệu thực tế trong span trước khi viết template.

Ưu tiên thuộc tính ổn định, có tập giá trị hữu hạn và có ý nghĩa vận hành. Ví dụ http.route thường phù hợp hơn URL đầy đủ có query string động. Không dùng user ID, email, token, session ID hoặc nội dung request làm thành phần URL.

## 4. Mẫu liên kết từ Trace ID sang logs

Log correlation thường là liên kết có giá trị cao nhất trong điều tra sự cố. Để tìm log của cùng một thao tác, cần ghi Trace ID và Span ID vào log dưới dạng trường có cấu trúc.

Mẫu truy vấn khái niệm:

~~~text
trace_id = "<TRACE_ID>"
AND service.name = "<SERVICE_NAME>"
AND time >= <FROM>
AND time <= <TO>
~~~

Tên trường thực tế tùy logging backend. Một số hệ thống chuẩn hóa thành trace_id và span_id; OpenTelemetry Logs Data Model có trường TraceId, SpanId và TraceFlags. Hãy cấu hình collector/agent hoặc log pipeline để giữ và ánh xạ các trường này nhất quán.

Ví dụ URL mẫu cho một log explorer:

~~~text
https://logs.example/search?query=trace_id%3D%22{trace_id}%22&from={from}&to={to}
~~~

Đây là URL minh họa, không phải URL mặc định của Jaeger hoặc của một log backend cụ thể. Các placeholder {trace_id}, {from} và {to} chỉ biểu diễn dữ liệu cần thay thế; cú pháp template thật phải theo tính năng link của UI/plugin đang sử dụng.

Nếu log backend không hỗ trợ tìm theo Trace ID, có thể dùng tổ hợp service, environment và time range để thu hẹp kết quả. Tuy nhiên, kết quả này kém chính xác hơn và có thể trả về log của nhiều request cùng thời điểm.

Không đưa Trace ID thành label có cardinality cao trong mọi metrics/log indexing system nếu backend tính phí hoặc tạo index theo từng giá trị. Nên giữ Trace ID trong structured field hoặc metadata phù hợp với khả năng truy vấn của backend.

## 5. Mẫu liên kết từ thuộc tính sang dashboard service

Khi span có service.name và môi trường, có thể mở dashboard service đã chọn sẵn bộ lọc.

Mẫu logic:

~~~text
dashboard = base_url
  + "?var-service=" + encode(service.name)
  + "&var-environment=" + encode(deployment.environment.name)
~~~

Một liên kết dashboard tốt nên:

- Chọn đúng service và môi trường.
- Mở đúng dashboard hoặc folder đã được chuẩn hóa.
- Tránh tạo dashboard mới cho mỗi operation.
- Dùng biến lọc có tên ổn định.
- Có giá trị mặc định nếu thiếu một thuộc tính.
- Không đưa thông tin nhạy cảm vào URL.

Nếu dashboard hỗ trợ biến operation, có thể thêm http.route hoặc rpc.method. Hãy ưu tiên route/method đã chuẩn hóa thay vì raw URL để tránh query string chứa dữ liệu cá nhân hoặc làm tăng số lượng biến không kiểm soát.

Ví dụ, span có service.name=checkout-api, deployment.environment.name=production và http.route=/orders/{orderId} có thể mở dashboard checkout ở production với bộ lọc endpoint orders. Giá trị {orderId} trong route là placeholder route đã chuẩn hóa, không phải ID đơn hàng thật.

## 6. Liên kết theo khoảng thời gian của span hoặc trace

Logs và metrics thường được truy vấn theo time range. Trace cung cấp timestamp bắt đầu và duration; từ đó có thể tạo cửa sổ tìm kiếm xung quanh thao tác.

Công thức đơn giản:

\[
t_{\text{from}} = t_{\text{start}} - \Delta_{\text{before}}
\]

\[
t_{\text{to}} = t_{\text{end}} + \Delta_{\text{after}}
\]

Ví dụ một span bắt đầu lúc 10:15:30.120 UTC và kéo dài 800 ms. Nếu thêm 2 phút trước và 3 phút sau, cửa sổ logs/metrics là khoảng 10:13:30.120 đến 10:18:31.920 UTC.

Khoảng đệm trước giúp thấy nguyên nhân dẫn tới request, chẳng hạn queue buildup hoặc lỗi dependency bắt đầu trước span. Khoảng đệm sau giúp thấy retry, cleanup, event hoặc hậu quả sau khi request kết thúc.

Không dùng cùng một cửa sổ cố định cho mọi loại điều tra. Với span database ngắn, cửa sổ vài phút có thể đủ; với workflow bất đồng bộ, cần mở rộng tới lúc consumer xử lý message. Nếu trace có nhiều service ở các múi giờ hoặc host khác nhau, hãy dùng timestamp chuẩn UTC và kiểm tra đồng bộ đồng hồ.

Một số hệ thống nhận thời gian Unix milliseconds, số khác nhận Unix seconds hoặc ISO 8601. Phải xác minh đơn vị và định dạng; nhầm giây với millisecond có thể tạo truy vấn lệch hàng chục năm.

## 7. Liên kết từ trace sang metrics và exemplars

Trace cho thấy một lần thực thi; metrics cho thấy xu hướng của nhiều lần thực thi. Một liên kết từ span sang dashboard metrics nên chuyển service, operation và time range để xem request đó nằm trong bối cảnh tải như thế nào.

Các chiều lọc hữu ích:

- Service và environment.
- Operation hoặc route đã chuẩn hóa.
- Dependency hoặc database system.
- Khoảng thời gian quanh trace.
- Error type hoặc status class nếu metric có chiều này.

Một số hệ thống metrics hỗ trợ exemplars: một điểm dữ liệu histogram hoặc counter có thể giữ tham chiếu Trace ID. Khi UI hỗ trợ exemplar, người vận hành có thể đi từ một điểm latency bất thường sang trace mẫu. Chiều ngược lại, link từ trace sang metrics thường dùng service/operation/time range.

Không đưa Trace ID làm label thông thường cho mọi time series. Điều đó có thể tạo cardinality rất lớn. Exemplar hoặc cơ chế trace correlation chuyên biệt phù hợp hơn khi backend hỗ trợ.

## 8. Liên kết theo dependency và loại span

Thuộc tính cần dùng phụ thuộc span kind và loại thao tác:

| Loại span | Thuộc tính có thể hữu ích | Đích liên kết |
|---|---|---|
| HTTP SERVER | http.route, http.request.method, service.name | Endpoint dashboard, logs của service |
| HTTP CLIENT | server.address, server.port, http.route nếu có | Dashboard dependency hoặc upstream |
| RPC | rpc.service, rpc.method, peer attributes | RPC service dashboard |
| Database CLIENT | db.system, db.namespace, server address | Database dashboard và runbook |
| Messaging PRODUCER/CONSUMER | messaging.system, messaging.destination.name, operation type | Topic/queue dashboard |
| Kubernetes workload | k8s.cluster.name, k8s.namespace.name, k8s.deployment.name | Workload dashboard hoặc deployment history |

Không phải span nào cũng có đầy đủ các thuộc tính này. Instrumentation có thể chỉ ghi một phần; semantic convention thay đổi theo phiên bản; một số thuộc tính có thể bị processor xóa vì chính sách dữ liệu. Template cần xử lý trường hợp thiếu giá trị thay vì tạo URL lỗi.

Đối với database, tránh tạo link chứa raw SQL hoặc query parameter có dữ liệu nhạy cảm. Dùng database system, namespace, operation name hoặc fingerprint đã được chuẩn hóa nếu hệ thống hỗ trợ. Đối với messaging, liên kết tới topic/queue dashboard thường hữu ích hơn link chỉ dựa trên tên operation.

## 9. Liên kết tới deployment và thay đổi cấu hình

Một trace chậm có thể trùng thời điểm release, rollout, thay đổi cấu hình hoặc restart pod. Nếu span/resource có thông tin môi trường và workload, có thể tạo link tới lịch sử deployment.

Các thuộc tính có thể dùng tùy instrumentation:

- service.name
- deployment.environment.name
- service.version
- k8s.cluster.name
- k8s.namespace.name
- k8s.deployment.name
- k8s.pod.name

Link deployment nên mở lịch sử rollout của đúng cluster, namespace và workload, với khoảng thời gian quanh trace. Nếu hệ thống CI/CD có release identifier hoặc commit SHA được ghi thành resource attribute, có thể dùng nó để mở đúng bản phát hành.

Cần tránh dùng pod name làm khóa dài hạn nếu pod thay đổi liên tục hoặc tên chứa dữ liệu triển khai không ổn định. Dùng deployment/workload và version để so sánh giữa nhiều pod. Với liên kết release, kiểm tra giá trị version có được ghi nhất quán ở mọi service và mọi môi trường hay không.

## 10. Thiết kế template an toàn và bền vững

Liên kết được tạo từ telemetry có thể chứa dữ liệu do ứng dụng hoặc người dùng tác động. Vì vậy, không nên nối trực tiếp giá trị thuộc tính vào URL.

Các nguyên tắc:

1. **Encode từng giá trị:** URL-encode query parameter; không encode cả URL theo cách làm hỏng cấu trúc.
2. **Allowlist host:** chỉ tạo link tới domain đã được phê duyệt.
3. **Validate định dạng ID:** kiểm tra Trace ID/Span ID theo độ dài và ký tự hợp lệ.
4. **Chuẩn hóa time:** dùng UTC và định dạng/đơn vị đúng với hệ thống đích.
5. **Không đưa secret vào URL:** token, password, cookie và API key không thuộc query string.
6. **Giảm dữ liệu nhạy cảm:** không đưa email, user ID, raw URL, SQL hoặc payload vào link nếu không có chính sách cho phép.
7. **Xử lý thiếu thuộc tính:** ẩn link hoặc dùng fallback an toàn thay vì tạo URL chứa undefined.
8. **Kiểm tra quyền:** link mở dashboard không thay thế authorization của hệ thống đích.

Nếu template engine hỗ trợ escape/encode, dùng chức năng chính thức của nó. Nếu tự tạo link trong ứng dụng, dùng thư viện URL builder thay vì nối chuỗi thủ công. Tránh cho phép span attribute quyết định hostname hoặc scheme; điều đó có thể tạo open redirect hoặc link tới domain không mong muốn.

## 11. Vị trí cấu hình liên kết trong Jaeger và giới hạn theo phiên bản

Khả năng hiển thị custom link phụ thuộc Jaeger UI, extension, bản phân phối hoặc portal tích hợp. Không nên giả định mọi bản Jaeger v2 đều có cùng cấu hình template cho span tag, Trace ID hoặc service attribute.

Trước khi cấu hình:

- Xác định Jaeger UI đang dùng là UI đi kèm Jaeger v2 hay một portal tùy biến.
- Kiểm tra tài liệu đúng phiên bản về custom links, span links, plugin hoặc UI extension.
- Xác minh cú pháp placeholder, tên trường và cách encode mà UI hỗ trợ.
- Kiểm tra link có áp dụng ở cấp trace, span hay service.
- Xác định link có được hiển thị khi thuộc tính thiếu hoặc không hợp lệ không.
- Kiểm tra reverse proxy/base path để tránh URL trỏ sai host hoặc path.
- Kiểm tra quyền truy cập của người dùng tới hệ thống đích.

Nếu UI không hỗ trợ template mong muốn, có thể xây dựng liên kết trong portal nội bộ hoặc công cụ tích hợp dùng Query API để lấy trace metadata rồi tạo URL tới logs/metrics. Khi làm vậy, cần giữ authorization, tenant context và kiểm tra đầu vào ở portal.

Không nhầm OpenTelemetry span links với hyperlink tùy chỉnh. Span link là quan hệ telemetry giữa các span/context; custom hyperlink là URL để người vận hành mở một hệ thống khác. Hai tính năng có mục đích và semantics khác nhau.

## 12. Ví dụ ghép Trace ID, thuộc tính và time range

Giả sử trace có các thông tin:

~~~yaml
trace_id: 4bf92f3577b34da6a3ce929d0e0e4736
span_id: 00f067aa0ba902b7
service.name: checkout-api
deployment.environment.name: production
http.route: /orders/{orderId}
k8s.namespace.name: commerce
start_time: 2026-12-08T10:15:30.120Z
duration: 800ms
~~~

Có thể tạo ba liên kết độc lập:

| Liên kết | Dữ liệu sử dụng | Mục tiêu |
|---|---|---|
| Mở trace | Trace ID | Xem cây span và dependency trong Jaeger |
| Mở logs | Trace ID + service + time range | Tìm log liên quan tới đúng request |
| Mở dashboard | Service + environment + operation + time range | So sánh latency/error với traffic cùng thời điểm |

Mẫu truy vấn logs:

~~~text
trace_id = "4bf92f3577b34da6a3ce929d0e0e4736"
AND service.name = "checkout-api"
time range = [10:13:30.120Z, 10:18:31.920Z]
~~~

Mẫu dashboard:

~~~text
service = checkout-api
environment = production
operation = /orders/{orderId}
from = 2026-12-08T10:13:30.120Z
to   = 2026-12-08T10:18:31.920Z
~~~

Các URL cụ thể phải được tạo theo query syntax và route của hệ thống logs/metrics thực tế. Ví dụ trên chỉ mô tả dữ liệu cần truyền. Không nên đưa raw orderId vào dashboard nếu route chuẩn hóa đã đủ để phân tích.

## 13. Kiểm thử liên kết trước khi triển khai rộng

Kiểm thử link với dữ liệu thật đã được làm sạch và một số trường hợp thiếu thuộc tính:

1. Trace có đủ Trace ID, Span ID và resource attributes.
2. Trace thiếu deployment.environment.name.
3. Span không có http.route hoặc rpc.method.
4. Trace có span database và messaging.
5. Trace có thời lượng rất ngắn và rất dài.
6. Trace có ID sai định dạng trong dữ liệu thử nghiệm.
7. Attribute chứa dấu cách, Unicode, dấu &, ? hoặc ký tự cần URL encoding.
8. Attribute chứa giá trị nhạy cảm cần bị loại.
9. Người dùng không có quyền vào dashboard đích.
10. Jaeger UI chạy sau reverse proxy có URL prefix.

Kiểm tra từng link:

- Host và scheme có nằm trong allowlist không?
- Query parameter có được encode đúng không?
- Time range có đúng đơn vị và timezone không?
- Service/environment có được chọn đúng không?
- Link có mở đúng tenant và cluster không?
- Hệ thống đích có trả kết quả tương ứng không?
- Khi thiếu thuộc tính, link có được ẩn hoặc fallback đúng không?

Nên có test cho template ở cấp ứng dụng/portal nếu link được sinh tự động. Nếu UI/plugin tự dựng link, kiểm tra trực tiếp trên phiên bản triển khai thay vì chỉ kiểm tra chuỗi cấu hình.

## 14. Checklist mẫu liên kết dựa trên trace

- [ ] Trace ID được dùng để mở đúng trace; Span ID được dùng khi hệ thống hỗ trợ link tới span.
- [ ] Query API route và UI deep link được phân biệt.
- [ ] Logs có Trace ID/Span ID dưới dạng structured fields.
- [ ] Link dashboard dùng service, environment và operation đã chuẩn hóa.
- [ ] Khoảng thời gian lấy từ span/trace và có padding phù hợp.
- [ ] Timestamp dùng UTC và đúng đơn vị của hệ thống đích.
- [ ] Thuộc tính được chọn theo span kind và semantic conventions.
- [ ] Không dùng raw URL, SQL, user ID hoặc dữ liệu nhạy cảm làm query parameter.
- [ ] Giá trị được URL-encode và hostname nằm trong allowlist.
- [ ] Trường thiếu có fallback hoặc ẩn link an toàn.
- [ ] Metrics link dùng exemplar khi backend hỗ trợ, không biến Trace ID thành label cardinality cao.
- [ ] Link deployment xác định đúng cluster, namespace, workload và version.
- [ ] Cú pháp custom link được xác minh theo Jaeger UI/plugin/version thực tế.
- [ ] OpenTelemetry span links không bị nhầm với custom hyperlink.
- [ ] Đã kiểm thử quyền truy cập, reverse proxy, tenant và các trường hợp đầu vào biên.

Liên kết dựa trên Trace ID giúp mở đúng lần thực thi; thuộc tính giúp chọn đúng service, dependency và môi trường; khoảng thời gian giúp đặt trace vào bối cảnh logs, metrics và thay đổi triển khai. Khi kết hợp ba nguồn này với URL encoding, allowlist, dữ liệu đã chuẩn hóa và cú pháp được xác minh theo UI/plugin, Jaeger v2 trở thành điểm điều hướng hữu ích giữa các công cụ quan sát mà vẫn giữ được tính chính xác và an toàn của dữ liệu tương quan.
