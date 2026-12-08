# Xác minh dữ liệu đi từ ứng dụng đến kết quả tìm kiếm trong Jaeger

Một lần gửi OTLP thành công chưa chứng minh trace đã có thể tìm thấy trong Jaeger. Dữ liệu phải đi qua toàn bộ chuỗi: ứng dụng tạo span, SDK export span, receiver tiếp nhận OTLP, Collector pipeline xử lý dữ liệu, storage exporter ghi vào backend và Jaeger Query đọc đúng backend để trả kết quả. Bài thực hành này hướng dẫn kiểm chứng từng chặng trong môi trường cục bộ, từ một request nghiệp vụ có thể lặp lại đến trace hiển thị trong giao diện Jaeger v2.

Mục tiêu là xác nhận được service, trace ID, các span dự kiến, thời gian và thuộc tính. Khi không tìm thấy trace, người học sẽ khoanh vùng được dữ liệu đang mất ở ứng dụng, mạng OTLP, pipeline, storage hay read path.

## 1. Chuẩn bị môi trường kiểm thử

Một môi trường cục bộ tối thiểu cần có:

- Một ứng dụng HTTP đã được instrument bằng OpenTelemetry SDK hoặc auto-instrumentation phù hợp.
- Jaeger v2 đang chạy với OTLP receiver được bật và kết nối tới storage backend hợp lệ.
- Jaeger Query và giao diện người dùng đang đọc cùng backend mà storage exporter ghi vào.
- Một cách gọi lặp lại được endpoint của ứng dụng, ví dụ `curl` hoặc một bộ kiểm thử API.
- Quyền xem log và trạng thái của ứng dụng, Collector/Jaeger và storage.

Jaeger v2 dựa trên OpenTelemetry Collector. Cấu hình cụ thể phụ thuộc phiên bản image và các component được đóng gói. Vì vậy, hãy dùng một phiên bản Jaeger v2 đã pin rõ ràng cùng cấu hình tương thích với phiên bản đó; xác nhận receiver OTLP, storage extension, exporter và query extension đều được khai báo và khởi động thành công. Bài này dùng tên `jaeger` làm ví dụ cho service cục bộ, không yêu cầu một cấu hình backend cố định.

Sơ đồ luồng dữ liệu cần kiểm chứng:

```mermaid
flowchart LR
    A[HTTP client] --> B[Ứng dụng được instrument]
    B -->|Tạo span| C[OTel SDK]
    C -->|OTLP gRPC hoặc HTTP| D[Jaeger v2 receiver]
    D --> E[Traces pipeline]
    E --> F[Storage exporter]
    F --> G[(Trace storage)]
    G --> H[Jaeger Query]
    H --> I[Jaeger UI / Search]
```

Đây là luồng telemetry. Request HTTP từ client tới ứng dụng là luồng nghiệp vụ; việc request trả `200` không chứng minh trace đã được export, cũng như trace xuất hiện không có nghĩa request nghiệp vụ thành công.

## 2. Xác nhận Jaeger v2 sẵn sàng

Trước khi gửi trace, kiểm tra các thành phần của môi trường:

1. Container hoặc Pod Jaeger đang ở trạng thái chạy và không liên tục restart.
2. Log khởi động không có lỗi phân tích cấu hình, thiếu component, kết nối storage hoặc khởi tạo schema.
3. OTLP receiver đang lắng nghe đúng giao thức và port mà ứng dụng sẽ dùng.
4. Storage backend có thể truy cập từ Jaeger và query component dùng đúng backend đó.
5. Jaeger UI hoặc Query API có thể truy cập qua port được publish hoặc Service được cấu hình.

Với Docker Compose, có thể bắt đầu bằng các lệnh kiểm tra sau (thay tên service theo file Compose của môi trường):

```bash
# Xem trạng thái các service
docker compose ps

# Đọc log của Jaeger v2
docker compose logs --tail=100 jaeger

# Xem các port được publish cho container
docker compose port jaeger 16686
docker compose port jaeger 4317
docker compose port jaeger 4318
```

Port 4317 thường được dùng cho OTLP/gRPC, 4318 cho OTLP/HTTP và 16686 thường được dùng cho Jaeger UI trong cấu hình cục bộ phổ biến. Các port này có thể thay đổi hoặc không được publish trong cấu hình thực tế; kết quả `docker compose port` và cấu hình Service mới là căn cứ để kết nối. Nếu dùng Kubernetes, kiểm tra Pod, Service, EndpointSlice và port trong namespace triển khai thay cho các lệnh Docker Compose.

Không tiếp tục kiểm thử ứng dụng khi Jaeger chưa khởi động xong hoặc chưa kết nối được storage. Nếu receiver nhận telemetry nhưng storage exporter chưa sẵn sàng, trace có thể bị retry, đệm tạm hoặc thất bại tùy cấu hình.

## 3. Cấu hình ứng dụng gửi OTLP

Ứng dụng cần có instrumentation tạo span và exporter gửi trace tới Jaeger v2. Với ứng dụng chạy trực tiếp trên máy host, endpoint thường trỏ tới cổng được publish trên `localhost`. Với ứng dụng chạy trong container khác, `localhost` trỏ về chính container ứng dụng; cần dùng tên service hoặc hostname mà container có thể phân giải.

Ví dụ cấu hình môi trường cho ứng dụng gửi OTLP/gRPC tới Jaeger được publish trên host:

```bash
OTEL_SERVICE_NAME=checkout-api
OTEL_TRACES_EXPORTER=otlp
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317
OTEL_PROPAGATORS=tracecontext,baggage
```

Nếu ứng dụng nằm trong cùng mạng Compose với Jaeger, endpoint có thể dùng DNS service, ví dụ `http://jaeger:4317`. Nếu dùng OTLP/HTTP, chọn protocol HTTP/protobuf và endpoint HTTP receiver tương ứng, thường ở port 4318. Cú pháp endpoint và biến môi trường được hỗ trợ có thể khác theo ngôn ngữ/SDK; kiểm tra tài liệu exporter của SDK đang dùng, nhất là quy tắc thêm path `/v1/traces` khi cấu hình endpoint OTLP/HTTP.

Đặt `OTEL_SERVICE_NAME` thành tên ổn định như `checkout-api`. Tên này được đưa vào Resource `service.name` và là cơ sở để tìm service trong Jaeger. Không dùng tên container ngẫu nhiên hoặc Pod UID làm service name vì chúng khiến kết quả tìm kiếm phân tán theo từng lần khởi chạy.

Kiểm tra thêm các điều kiện ở phía ứng dụng:

- SDK provider đã được khởi tạo trước khi request được xử lý.
- HTTP server và HTTP client instrumentation được bật nếu muốn thấy cả server span và client span.
- Exporter dùng đúng protocol, endpoint, TLS và xác thực.
- Batch span processor có cơ hội flush khi ứng dụng dừng; trong môi trường kiểm thử, chờ export hoàn tất hoặc gọi shutdown/flush theo API của SDK.
- Không có cấu hình sampling loại bỏ toàn bộ trace thử nghiệm.

## 4. Tạo một request có thể nhận diện

Chọn một endpoint đơn giản, ổn định và an toàn để gọi nhiều lần, ví dụ:

```bash
curl -i http://localhost:8080/api/orders/42
```

Thay host, port và path theo ứng dụng. Ghi lại thời điểm gửi, status code và response. Nếu endpoint gọi thêm một dịch vụ khác, có thể quan sát cả client span và server span ở dịch vụ downstream. Nếu endpoint chỉ thực hiện một thao tác trong một tiến trình, trace có thể chỉ có một span; điều đó không nhất thiết là lỗi.

`curl` tự nó không tạo span OpenTelemetry trong ứng dụng. Span được tạo bởi instrumentation ở server hoặc client. Có thể gửi W3C `traceparent` để kiểm tra việc tiếp nhận context nếu ứng dụng đã được instrument:

```bash
curl -i \
  -H 'traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01' \
  http://localhost:8080/api/orders/42
```

Header trên là ví dụ hợp lệ về hình dạng W3C Trace Context. Trong thử nghiệm thực tế, nên để SDK tạo context mới hoặc dùng trace ID riêng cho từng lần chạy. Nếu lặp lại cùng một Trace ID, các request có thể bị gộp vào cùng một trace và gây nhầm lẫn khi xác minh. Server phải extract context và tạo span từ context đó; chỉ gửi header không thể thay thế instrumentation.

Để việc tìm kiếm dễ dàng, thực hiện một request tại một thời điểm và ghi lại một dấu mốc kiểm thử như thời điểm, service name, endpoint, status và Trace ID nếu ứng dụng có log ID đó. Tránh đưa dữ liệu cá nhân hoặc bí mật vào header, span attributes hay log.

## 5. Xác minh trace trong Jaeger UI

Mở địa chỉ Jaeger UI được publish trong môi trường cục bộ, thường có dạng `http://localhost:16686`. Nếu triển khai dùng port khác, hãy sử dụng địa chỉ từ cấu hình port mapping hoặc Kubernetes Service.

Thực hiện tìm kiếm theo thứ tự:

1. Chọn service `checkout-api` (hoặc giá trị `service.name` mà ứng dụng đã cấu hình).
2. Chọn khoảng thời gian bao phủ thời điểm gửi request. Với trace vừa tạo, chọn lookback ngắn như vài phút hoặc khoảng thời gian tùy chọn.
3. Nếu cần, chọn operation tương ứng với endpoint đã gọi. Tên operation phụ thuộc instrumentation và route naming.
4. Chạy tìm kiếm và mở trace phù hợp với thời điểm kiểm thử.
5. Mở chi tiết span để kiểm tra operation, start time, duration, tags/attributes, events và status.

Tên bộ lọc và bố cục giao diện có thể khác giữa các phiên bản Jaeger. Hãy dựa vào service, khoảng thời gian, operation và dữ liệu span thực tế; đừng phụ thuộc tuyệt đối vào vị trí nút trong một ảnh chụp giao diện cũ.

Một kết quả đúng thường cho thấy:

- Service name đúng với Resource `service.name` của ứng dụng.
- Trace có thời gian phù hợp với request vừa gửi.
- Root/server span đại diện cho request đến ứng dụng.
- Nếu có lời gọi downstream được instrument, client span và server span ở dịch vụ kia cùng thuộc trace và có quan hệ hợp lý.
- Duration của span phản ánh thời gian xử lý; các span con nằm trong khoảng thời gian của span cha theo quan hệ và đồng hồ của hệ thống.
- Attributes có các trường mong đợi, ví dụ HTTP method, route template và status code; event chỉ xuất hiện nếu instrumentation tạo event.

Nếu biết Trace ID, dùng nó để đối chiếu trace với log ứng dụng hoặc kết quả từ một công cụ kiểm thử. Trace ID là định danh mạnh hơn tên operation khi nhiều request cùng gọi một endpoint.

## 6. Đọc cây span và kiểm tra context propagation

Ví dụ một request đi qua `frontend`, `orders-api` và `payment-api` có thể tạo ra các span như sau:

```mermaid
flowchart TD
    A[frontend: HTTP server span]
    A --> B[orders-api: HTTP client span]
    B --> C[orders-api: HTTP server span]
    C --> D[database: client span]
    C --> E[payment-api: HTTP client span]
    E --> F[payment-api: HTTP server span]
```

Đây là sơ đồ minh họa. Số span và tên operation thực tế phụ thuộc thư viện instrumentation, framework và cách ứng dụng gọi dependency. Một số thư viện có thể tạo thêm span cho DNS, kết nối hoặc truy vấn; một số chỉ tạo span ở ranh giới HTTP.

Khi mở trace, kiểm tra:

- Các span thuộc cùng một Trace ID khi chúng mô tả cùng một request xuyên dịch vụ.
- `parent_span_id` của span downstream trỏ tới span cha mong đợi; quan hệ parent-child không bị đứt.
- Client span và server span có thời gian và operation phù hợp với chiều gọi.
- Nếu trace bị tách, kiểm tra instrumentation có inject `traceparent` ở client và extract ở server không.
- Với message queue hoặc xử lý bất đồng bộ, kiểm tra context có được truyền trong metadata message; quan hệ link có thể phù hợp hơn quan hệ cha-con trực tiếp.

Không nên kết luận trace bị lỗi chỉ vì cây span không giống hoàn toàn sơ đồ minh họa. Hãy dựa vào những instrumentation đã bật và đường đi thực tế của request.

## 7. Kiểm tra từ OTLP tới storage khi UI không tìm thấy trace

Khi request HTTP thành công nhưng không có kết quả tìm kiếm, lần theo pipeline từ đầu tới cuối.

| Chặng | Bằng chứng cần tìm | Câu hỏi chẩn đoán |
| --- | --- | --- |
| Ứng dụng/SDK | Log exporter, số span tạo, flush/shutdown | Có span được tạo không? SDK có export trace không? |
| Kết nối OTLP | DNS, port, TLS, lỗi kết nối | Ứng dụng có tới đúng receiver và đúng protocol không? |
| Receiver | Log và metric receiver | Receiver có nhận request và giải mã được OTLP không? |
| Processor | Số span vào/ra, filter, sampling, memory pressure | Có processor nào loại span hoặc từ chối dữ liệu không? |
| Storage exporter | Export success/failure, retry, queue và backend error | Exporter có ghi thành công vào storage không? |
| Storage backend | Kết nối, quyền ghi, dung lượng, index và lỗi backend | Dữ liệu đã được ghi và có thể đọc chưa? |
| Jaeger Query | Backend được cấu hình, thời gian truy vấn và lỗi API | Query có đọc đúng backend và đúng time range không? |

Các log và metric cụ thể tùy phiên bản Jaeger v2, Collector component và storage plugin. Hãy xem metric endpoint mà bản triển khai cung cấp thay vì giả định tên metric giống nhau ở mọi phiên bản. Với Jaeger v2, cần xác nhận cấu hình storage exporter và query extension tham chiếu cùng backend logic.

### 7.1. Receiver không nhận dữ liệu

Kiểm tra endpoint mà ứng dụng dùng, port mapping, Service DNS, network policy, TLS và protocol. OTLP/gRPC gửi tới receiver HTTP hoặc OTLP/HTTP gửi tới cổng gRPC sẽ không hoạt động đúng. Khi ứng dụng chạy trong container, `localhost` không trỏ tới Jaeger ở container khác.

### 7.2. Receiver nhận nhưng exporter không ghi

Kiểm tra traces pipeline đã nối receiver với processor và exporter chưa. Xem filter, sampling, memory limiter, batch và lỗi storage. Nếu storage yêu cầu xác thực hoặc TLS, kiểm tra credential và CA được nạp đúng cách. Phân biệt lỗi tạm thời có thể retry với lỗi cố định như sai schema hoặc thiếu quyền.

### 7.3. Exporter báo ghi thành công nhưng UI không có trace

Xác minh Query đang đọc đúng backend mà exporter ghi. Sau đó kiểm tra time range, service name, sampling, retention và độ trễ index của storage. Thử tìm bằng Trace ID nếu có. Một service name khác với dự kiến thường xuất phát từ Resource `service.name` hoặc cấu hình SDK bị ghi đè.

### 7.4. Trace chỉ có một phần span

Kiểm tra head sampling ở SDK, tail sampling ở Collector, filter processor và lỗi export của từng dịch vụ. Với tail sampling, cần đảm bảo các span cùng Trace ID được chuyển tới nơi ra quyết định theo cách mà processor yêu cầu. Kiểm tra ứng dụng có flush span trước khi thoát hay không, đặc biệt trong job ngắn hạn hoặc container bị dừng nhanh.

## 8. Phân biệt lỗi request và lỗi telemetry

Kết quả HTTP và kết quả tracing là hai tín hiệu riêng. Bảng sau giúp tránh chẩn đoán nhầm:

| Request nghiệp vụ | Trace trong Jaeger | Cách diễn giải ban đầu |
| --- | --- | --- |
| Thành công | Có và đầy đủ | Đường đi telemetry có vẻ hoạt động; tiếp tục kiểm tra nội dung span |
| Thành công | Không có | Tập trung vào instrumentation, sampling, export, receiver, storage và query |
| Thất bại | Có | Trace có thể giúp xác định span gây lỗi, dependency hoặc timeout |
| Thất bại | Không có | Có thể đồng thời có lỗi ứng dụng và lỗi telemetry; điều tra từng đường riêng |

Một span có thể kết thúc với status `Error` dù HTTP status không phải 5xx, tùy semantics của instrumentation và lỗi nghiệp vụ. Ngược lại, một request có response 5xx nhưng span status có thể chưa được đặt đúng nếu instrumentation tùy chỉnh không cập nhật trạng thái. Luôn xem cả HTTP attributes, span status, exception event và log ứng dụng.

## 9. Thực hành kiểm chứng end-to-end

Thực hiện bài lab theo từng bước, ghi lại bằng chứng sau mỗi bước:

1. **Khởi động Jaeger v2 và storage.** Xác nhận container/Pod sẵn sàng, cấu hình hợp lệ, OTLP receiver đang lắng nghe và Query UI truy cập được.
2. **Khởi động ứng dụng đã instrument.** Đặt Resource `service.name`, endpoint OTLP và protocol đúng với receiver. Xác nhận ứng dụng dùng được network route tới Jaeger.
3. **Gửi một request kiểm thử.** Ghi thời điểm, endpoint, status code và Trace ID nếu có. Chỉ gửi một request để tránh nhầm lẫn giữa nhiều trace gần nhau.
4. **Xác nhận SDK export.** Kiểm tra log lỗi export và đảm bảo batch processor được flush khi kết thúc nếu ứng dụng là tiến trình ngắn hạn.
5. **Xác nhận Collector nhận và chuyển tiếp.** Kiểm tra log/metric receiver, processor và exporter; xác nhận không có filter hoặc sampling loại trace ngoài ý muốn.
6. **Tìm trong Jaeger.** Chọn đúng service và khoảng thời gian; mở trace có thời điểm khớp với request.
7. **Đối chiếu nội dung.** Kiểm tra Trace ID, span ID, parent span, operation, duration, attributes, events và status.
8. **Lặp lại với lỗi có kiểm soát.** Gọi endpoint lab tạo lỗi hoặc timeout để kiểm tra trace có thể giúp xác định span chậm/lỗi.
9. **Kiểm thử một tình huống mất kết nối trong lab.** Tạm thời làm storage không sẵn sàng theo cách an toàn, quan sát retry, queue, backpressure và phục hồi; sau đó xác nhận trace mới có thể được tìm thấy.

Mẫu ghi nhận kết quả:

| Trường | Giá trị cần ghi |
| --- | --- |
| Thời điểm gửi request | Thời gian và múi giờ |
| Service name | Giá trị Resource `service.name` |
| Endpoint và status | Method, route, HTTP status |
| Trace ID | ID được SDK tạo hoặc log correlation |
| Span dự kiến | Root/server span và các downstream span |
| Export result | Thành công, retry hoặc lỗi |
| Search result | Tìm thấy/không tìm thấy, thời gian xuất hiện |
| Kết luận | Chặng cuối cùng đã xác nhận dữ liệu đi qua |

## 10. Lưu ý khi kiểm thử trong môi trường cục bộ

- Dùng phiên bản Jaeger v2 và cấu hình storage cố định trong suốt một lượt kiểm thử; thay đổi version/config giữa chừng làm khó đối chiếu kết quả.
- Dùng service name ổn định và Trace ID riêng cho mỗi lượt thử.
- Chọn time range đủ rộng và kiểm tra múi giờ máy chạy ứng dụng so với thời gian hiển thị trong UI.
- Chờ batch export và indexing hoàn tất trước khi kết luận dữ liệu bị mất.
- Nếu chạy nhiều container, xác minh DNS và port từ chính container ứng dụng, không chỉ từ máy host.
- Không gửi token, cookie, mật khẩu hoặc dữ liệu cá nhân vào trace thử nghiệm.
- Không mô phỏng storage failure hoặc tạo tải lớn trên môi trường production.

## 11. Tiêu chí hoàn thành

Một lượt kiểm chứng được xem là đạt khi có thể chứng minh được các điểm sau:

- Ứng dụng được instrument đã tạo span cho request thử nghiệm.
- SDK gửi OTLP tới đúng receiver của Jaeger v2 và không có lỗi export chưa xử lý.
- Trace đi qua traces pipeline; processor không loại dữ liệu ngoài dự kiến.
- Storage exporter ghi vào backend mà Jaeger Query đang đọc.
- Trace có thể được tìm thấy theo service và khoảng thời gian, hoặc theo Trace ID.
- Các span, quan hệ cha-con, duration và attributes khớp với đường đi request đã thực hiện.
- Khi có lỗi, có thể xác định chặng cuối cùng đã nhận dữ liệu và chặng đầu tiên phát sinh lỗi.

Khi đáp ứng các tiêu chí này, người vận hành đã xác minh được đường đi từ instrumentation của ứng dụng tới kết quả tìm kiếm trong Jaeger. Cùng quy trình đó có thể dùng để kiểm tra thay đổi endpoint OTLP, processor, sampling, storage hoặc cấu hình triển khai Kubernetes trong các bài thực hành tiếp theo.
