# Chuẩn bị kiến thức nền về HTTP, container và truy vết phân tán

Để triển khai và vận hành Jaeger v2, trước hết cần hiểu request đi qua các dịch vụ như thế nào, ứng dụng chạy bên trong container ra sao và thông tin truy vết được truyền qua ranh giới dịch vụ bằng cách nào. Ba nhóm kiến thức này liên kết trực tiếp với nhau: HTTP tạo ra các lời gọi giữa dịch vụ, container cung cấp môi trường chạy cho ứng dụng và các thành phần quan sát, còn distributed tracing nối những lời gọi đó thành một hành trình có thể phân tích.

Jaeger v2 là backend truy vết dựa trên OpenTelemetry Collector. Nó có thể tiếp nhận trace qua OTLP, xử lý dữ liệu theo pipeline và cung cấp khả năng lưu trữ, truy vấn, trực quan hóa thông qua các thành phần tương ứng trong triển khai. Jaeger không tự tạo ra đầy đủ trace cho một ứng dụng chưa được instrument. Ứng dụng cần OpenTelemetry SDK hoặc thư viện instrumentation phù hợp để tạo span và truyền context; Collector và Jaeger tiếp nhận, xử lý và lưu dữ liệu đó.

## 1. Bức tranh tổng thể

Hãy xét một yêu cầu xem đơn hàng. Trình duyệt gửi HTTP request đến `frontend`; `frontend` gọi `orders-api`; API truy vấn cơ sở dữ liệu và gọi `payment-api`. Mỗi dịch vụ có thể chạy trong một container hoặc Pod Kubernetes khác nhau. Nếu chỉ xem log riêng của từng container, người vận hành phải tự ghép thời gian, request ID và thông điệp để hiểu toàn bộ quá trình. Distributed tracing tạo một trace có nhiều span liên kết với nhau, cho biết request đã đi qua đâu và thời gian được tiêu thụ ở mỗi bước.

```mermaid
flowchart LR
    U[Client hoặc trình duyệt] -->|HTTP| F[frontend container]
    F -->|HTTP + trace context| O[orders-api container]
    O -->|HTTP + trace context| P[payment-api container]
    O --> D[(Database)]
    F -. telemetry .-> C[OpenTelemetry Collector / Jaeger v2]
    O -. telemetry .-> C
    P -. telemetry .-> C
    C --> S[(Trace storage)]
    S --> Q[Jaeger Query và UI]
```

Các mũi tên HTTP biểu diễn luồng nghiệp vụ. Các mũi tên telemetry biểu diễn luồng dữ liệu quan sát gửi về backend. Hai luồng này có liên quan nhưng không đồng nhất: request nghiệp vụ có thể thành công trong khi việc gửi trace thất bại, hoặc trace được gửi thành công dù request nghiệp vụ trả lỗi.

Sau bài học này, người học cần có thể đọc một HTTP request/response, hiểu cách container giao tiếp qua mạng, giải thích trace/span và context propagation, xác định vai trò của OpenTelemetry Collector và tìm các điểm cần kiểm tra khi trace không xuất hiện trong Jaeger.

## 2. Kiến thức HTTP cần nắm

HTTP là giao thức ứng dụng phổ biến cho giao tiếp giữa client và server. Một HTTP request thường có method, URL/path, headers và có thể có body. Server xử lý request rồi trả về status code, response headers và có thể có response body.

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| Method | Mô tả thao tác client yêu cầu | `GET`, `POST`, `PUT`, `PATCH`, `DELETE` |
| Path | Xác định tài nguyên hoặc endpoint | `/api/orders/42` |
| Request headers | Truyền metadata và thông tin điều khiển | `Content-Type`, `Accept`, `traceparent` |
| Request body | Dữ liệu gửi lên server, thường dùng với thao tác ghi | JSON chứa thông tin đơn hàng |
| Status code | Cho biết kết quả xử lý ở tầng HTTP | `200`, `201`, `404`, `503` |
| Response headers | Metadata về phản hồi | `Content-Type`, `Cache-Control` |
| Response body | Nội dung trả về cho client | JSON của đơn hàng hoặc thông tin lỗi |

### 2.1. Method và status code

Một số method thường gặp:

- `GET` đọc tài nguyên; thông thường không dùng để yêu cầu server tạo thay đổi nghiệp vụ.
- `POST` gửi dữ liệu để xử lý hoặc tạo tài nguyên theo quy ước của API.
- `PUT` thay thế trạng thái tài nguyên tại một URI; `PATCH` cập nhật một phần.
- `DELETE` yêu cầu xóa tài nguyên.

Status code được chia thành các nhóm:

| Nhóm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| 2xx | Request được xử lý thành công | `200 OK`, `201 Created`, `204 No Content` |
| 3xx | Cần chuyển hướng hoặc dùng phản hồi đã lưu | `301`, `302`, `304` |
| 4xx | Request có vấn đề hoặc không được phép theo ngữ cảnh server | `400`, `401`, `403`, `404`, `429` |
| 5xx | Server hoặc thành phần trung gian không thể hoàn tất request | `500`, `502`, `503`, `504` |

Status code là tín hiệu hữu ích khi phân tích span, nhưng không nên suy luận toàn bộ kết quả nghiệp vụ chỉ từ mã HTTP. Ví dụ, một API có thể trả `404` cho một truy vấn kiểm tra sự tồn tại được xem là luồng bình thường; ngược lại, response `200` vẫn có thể chứa kết quả nghiệp vụ thất bại theo hợp đồng của ứng dụng. Hãy kết hợp status, span status, thuộc tính và log ứng dụng khi điều tra.

### 2.2. Headers và context propagation

Headers truyền metadata mà không cần đưa vào body. Trong tracing, header quan trọng nhất thường là `traceparent` theo chuẩn W3C Trace Context. Header này mang thông tin để dịch vụ nhận request tiếp tục đúng trace thay vì tạo một trace rời rạc.

Một giá trị `traceparent` có dạng:

```text
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Các phần lần lượt là version, trace ID 16 byte ở dạng 32 ký tự hex, parent span ID 8 byte ở dạng 16 ký tự hex và trace flags. Cờ `01` trong ví dụ cho biết trace được đánh dấu sampled theo quy ước W3C. ID phải đúng độ dài và không được là toàn số 0. Đây là ví dụ minh họa; ứng dụng instrumentation sẽ tạo giá trị phù hợp cho từng request.

`tracestate` có thể mang thông tin bổ sung theo hệ sinh thái vendor. `baggage` có thể truyền các cặp key/value nghiệp vụ xuyên dịch vụ. Chỉ đưa dữ liệu thật sự cần thiết vào baggage; tránh truyền thông tin cá nhân, token, bí mật hoặc dữ liệu nhạy cảm vì baggage có thể được chuyển tiếp qua nhiều dịch vụ và xuất hiện trong telemetry.

Ví dụ gửi request có trace context bằng `curl`:

```bash
curl -i \
  -H 'traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01' \
  http://localhost:8080/api/orders/42
```

Lệnh này minh họa cách một client truyền context. Để trace được tiếp tục, server phải có instrumentation đọc header, tạo server span phù hợp và truyền context sang các lời gọi downstream. Chỉ gửi header bằng `curl` không tự tạo telemetry nếu ứng dụng không được instrument.

### 2.3. Timeout, retry và lời gọi lồng nhau

Một HTTP request có thể đi qua DNS lookup, thiết lập kết nối, TLS handshake, gửi request, chờ server và nhận response. Timeout giới hạn thời gian chờ ở một hoặc nhiều giai đoạn. Retry tạo thêm lần thử khi lỗi được xem là tạm thời.

Trong trace, mỗi lần gọi downstream hoặc mỗi lần thử lại có thể tạo span riêng tùy instrumentation. Điều này giúp phân biệt một dịch vụ xử lý chậm với một client đã thử nhiều lần. Retry cần được thiết kế có kiểm soát: retry không phù hợp với thao tác không idempotent có thể tạo giao dịch trùng lặp. Khi phân tích trace, hãy xem số lần gọi, thời lượng từng lần, status code và khoảng chờ giữa các lần thử.

## 3. Kiến thức container cần nắm

Container đóng gói ứng dụng cùng runtime và các dependency cần thiết để chạy trong một môi trường cô lập. Container image là mẫu bất biến được tạo từ các layer; container là một tiến trình đang chạy từ image đó, có lớp ghi và cấu hình runtime riêng.

| Khái niệm | Ý nghĩa khi vận hành |
| --- | --- |
| Image | Gói triển khai chứa filesystem và metadata để khởi chạy ứng dụng |
| Container | Instance đang chạy từ image, có vòng đời và trạng thái riêng |
| Port mapping | Công bố cổng trong container ra host, ví dụ `8080:80` |
| Environment variable | Cấu hình ứng dụng lúc chạy, ví dụ endpoint OTLP hoặc tên service |
| Volume | Lưu dữ liệu ngoài vòng đời container hoặc chia sẻ dữ liệu |
| Container network | Cho phép container liên lạc với nhau qua địa chỉ và tên trong mạng |
| stdout/stderr | Luồng đầu ra thường được runtime thu thập thành container logs |

Một container có thể bị tạo lại khi triển khai phiên bản mới, bị lỗi hoặc được scheduler thay thế. Dữ liệu ghi vào lớp filesystem tạm của container có thể mất khi container bị xóa. Vì vậy, dữ liệu cần tồn tại lâu dài phải dùng storage phù hợp. Trace storage của Jaeger cũng cần được cấu hình theo kiến trúc triển khai; không nên coi filesystem tạm trong container là nơi lưu trữ bền vững.

### 3.1. Mạng và địa chỉ trong container

Một lỗi cấu hình phổ biến là dùng `localhost` để kết nối giữa hai container. Bên trong container, `localhost` trỏ về chính container đó. Nếu ứng dụng `orders-api` cần gửi OTLP đến Collector ở container khác, endpoint phải dùng tên host có thể phân giải trên mạng container, chẳng hạn `otel-collector:4317` hoặc `otel-collector:4318`, theo giao thức và cấu hình đang dùng.

Port mapping như `4318:4318` cho phép tiến trình trên host truy cập cổng 4318 trong container. Nó không tự tạo kết nối giữa các container nếu chúng không cùng mạng hoặc không có định tuyến phù hợp. Trong môi trường Kubernetes, Pod thường liên lạc qua Service DNS; tên service và namespace quyết định địa chỉ nội bộ.

### 3.2. Cấu hình ứng dụng quan sát

Các biến môi trường OpenTelemetry thường gặp gồm:

```bash
OTEL_SERVICE_NAME=orders-api
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
```

Đây là ví dụ cho một ứng dụng dùng OTLP/HTTP và có thể truy cập Collector qua hostname `otel-collector`. Tên biến, khả năng hỗ trợ và cách diễn giải endpoint có thể khác theo SDK hoặc exporter. Với OTLP/gRPC, cổng mặc định thường dùng là `4317`; OTLP/HTTP thường dùng `4318`. Hãy xác nhận receiver thực tế đang bật giao thức nào và endpoint có thể truy cập từ network namespace của ứng dụng.

`OTEL_SERVICE_NAME` xác định tên dịch vụ trong Resource. Nên dùng tên ổn định, dễ nhận diện như `orders-api`, `payment-api`; không dùng ID Pod làm tên service vì Pod có thể thay đổi liên tục. Nếu cần nhận diện từng instance, dùng thuộc tính instance phù hợp bên cạnh tên service.

### 3.3. Kubernetes ở mức nền tảng

Khi chạy trên Kubernetes, các khái niệm sau thường xuất hiện trong triển khai Jaeger và ứng dụng:

- **Pod** là đơn vị triển khai nhỏ nhất, chứa một hoặc nhiều container cùng chia sẻ network namespace và một số tài nguyên.
- **Deployment** quản lý số bản sao Pod và quá trình rollout/rollback cho ứng dụng dạng stateless.
- **Service** cung cấp địa chỉ mạng ổn định để các Pod khác gọi tới một tập Pod backend.
- **ConfigMap** cung cấp cấu hình không bí mật; **Secret** dành cho dữ liệu nhạy cảm cần được quản lý theo chính sách bảo mật của cluster.
- **Readiness probe** cho biết Pod đã sẵn sàng nhận traffic; **liveness probe** giúp phát hiện tiến trình cần khởi động lại.
- **Resource requests/limits** ảnh hưởng đến lập lịch và giới hạn CPU/bộ nhớ của container.

Ứng dụng và Collector trong cluster thường dùng Service DNS để giao tiếp. Nếu Collector được triển khai ở namespace khác, cần dùng đúng tên DNS hoặc FQDN theo cluster. Không giả định `localhost` của Pod ứng dụng trỏ tới Pod Collector khác. Khi Pod bị restart, địa chỉ IP có thể thay đổi; Service giúp giữ endpoint ổn định.

## 4. Nền tảng distributed tracing

Distributed tracing theo dõi một request hoặc một hoạt động xuyên qua nhiều thành phần. Trace là tập hợp các span liên quan. Span mô tả một đơn vị công việc có thời điểm bắt đầu, thời lượng, tên, thuộc tính và quan hệ với các span khác.

| Thành phần | Ý nghĩa |
| --- | --- |
| Trace ID | Định danh chung của một trace |
| Span ID | Định danh một span trong trace |
| Parent span ID | Định danh span cha trực tiếp nếu có |
| Span name | Tên thao tác, ví dụ `GET /orders/{id}` |
| Span kind | Vai trò như `SERVER`, `CLIENT`, `INTERNAL`, `PRODUCER`, `CONSUMER` |
| Attributes | Các cặp key/value mô tả request hoặc tài nguyên |
| Events | Sự kiện xảy ra tại một thời điểm trong span |
| Status | Trạng thái kết thúc của span, gồm `Unset`, `Ok`, `Error` trong OTel |
| Resource | Thông tin về thực thể tạo telemetry, ví dụ `service.name` |

Một trace thường có root span được tạo ở điểm bắt đầu. Khi dịch vụ gọi dịch vụ khác, client span và server span được tạo tùy cách instrumentation; context được truyền đi để span downstream nối vào cùng trace. Một trace có thể có nhiều nhánh song song, nên không phải mọi span đều nằm trên một chuỗi tuần tự duy nhất.

### 4.1. Context propagation

Trace context chứa thông tin cần thiết để nối các span qua ranh giới tiến trình. Với HTTP, instrumentation thường inject context vào request headers và extract context ở server. Với message queue hoặc công việc bất đồng bộ, producer phải inject context vào metadata của message và consumer phải extract nó khi xử lý.

Nếu một dịch vụ không inject hoặc không extract context, trace có thể bị tách thành nhiều trace riêng. Nếu ứng dụng tạo span thủ công nhưng quên đặt span hiện tại làm context active, các span con cũng có thể trở thành root span ngoài ý muốn. Khi điều tra cây trace bị đứt, hãy kiểm tra cả hai phía của ranh giới giao tiếp.

Span link biểu diễn quan hệ giữa các span mà không bắt buộc biến một span thành con trực tiếp của span kia. Link hữu ích cho xử lý batch, fan-in/fan-out hoặc công việc bất đồng bộ nhận nhiều message. Hãy phân biệt link với quan hệ parent-child khi đọc sơ đồ trace.

### 4.2. Sampling

Sampling quyết định trace nào được ghi nhận và gửi đi. Head sampling đưa ra quyết định sớm, thường khi span gốc được tạo. Nó tiết kiệm tài nguyên nhưng có thể bỏ qua một trace trước khi biết request cuối cùng có lỗi hay chậm không. Tail sampling quyết định sau khi Collector đã nhận đủ dữ liệu cần thiết để đánh giá trace, ví dụ giữ trace lỗi hoặc có thời lượng dài. Tail sampling cần bộ nhớ, thời gian chờ và cách định tuyến phù hợp để các span của cùng trace được xét cùng nhau.

Sampling có thể khiến trace không xuất hiện hoặc chỉ có một phần span nếu các thành phần áp dụng chính sách không đồng nhất. Khi kiểm tra dữ liệu thiếu, cần biết quyết định sampling diễn ra ở SDK hay Collector, chính sách nào được cấu hình và liệu các span của cùng trace có đến được nơi đánh giá hay không.

## 5. OpenTelemetry và vị trí của Jaeger v2

OpenTelemetry cung cấp API, SDK, instrumentation và định dạng truyền telemetry. Các ứng dụng dùng SDK hoặc instrumentation để tạo span. Dữ liệu có thể được gửi trực tiếp tới backend hoặc qua OpenTelemetry Collector để tập trung xử lý.

Một Collector pipeline cho traces thường gồm ba nhóm thành phần:

1. **Receiver** tiếp nhận telemetry, ví dụ receiver OTLP cho gRPC hoặc HTTP.
2. **Processor** xử lý dữ liệu, ví dụ batch, memory limiter, filter hoặc tail sampling khi cấu hình hỗ trợ.
3. **Exporter** gửi dữ liệu tới storage hoặc backend đích.

```mermaid
flowchart LR
    A[Ứng dụng + OTel SDK] -->|OTLP gRPC hoặc HTTP| R[Receiver]
    R --> P[Processors]
    P --> E[Exporter]
    E --> S[(Trace storage)]
    S --> J[Jaeger Query / UI]
```

Jaeger v2 sử dụng kiến trúc dựa trên OpenTelemetry Collector. Vì vậy, khi đọc cấu hình hoặc vận hành Jaeger v2, hãy nhận diện receiver, processor, exporter và storage đang được khai báo trong cấu hình triển khai. Khả năng cụ thể phụ thuộc các component được đóng gói và cấu hình đang sử dụng. Không nên mặc định mọi receiver hoặc exporter có trong một bản phân phối Collector bất kỳ đều có sẵn trong bản Jaeger đang chạy.

Jaeger đảm nhiệm vai trò backend truy vết và trải nghiệm truy vấn/quan sát trace. Ứng dụng vẫn cần instrumentation để tạo dữ liệu. Collector hoặc pipeline của Jaeger cần được nối đúng để nhận OTLP, xử lý và ghi trace vào storage. Nếu ứng dụng gửi tới sai endpoint, dùng giao thức không được bật hoặc không thể phân giải hostname Collector, Jaeger sẽ không nhận được trace dù request nghiệp vụ vẫn hoạt động.

## 6. Ghép HTTP, container và trace trong một request

Xét request `GET /api/orders/42` đi qua `frontend` và `orders-api`. `frontend` nhận request từ người dùng, tạo server span. Khi gọi `orders-api`, nó tạo client span và inject `traceparent` vào HTTP headers. `orders-api` extract context, tạo server span con, rồi tạo thêm span nội bộ khi truy vấn database.

```mermaid
sequenceDiagram
    participant C as Client
    participant F as frontend
    participant O as orders-api
    participant DB as Database
    participant OT as Collector / Jaeger v2
    C->>F: GET /orders/42
    Note over C,F: trace context được khởi tạo hoặc tiếp tục
    F->>O: HTTP GET + traceparent
    O->>DB: Query order
    DB-->>O: Kết quả
    O-->>F: HTTP 200
    F-->>C: HTTP 200
    F-->>OT: Export span qua OTLP
    O-->>OT: Export span qua OTLP
```

Các span có thể được export theo batch sau khi request kết thúc, nên việc gửi telemetry không nhất thiết xảy ra đúng thời điểm response được trả về. Nếu ứng dụng chạy trong container, endpoint OTLP phải trỏ tới hostname và port có thể truy cập từ container đó. Nếu chạy trên Kubernetes, hostname thường là Service DNS của Collector hoặc endpoint Jaeger v2.

Khi trace xuất hiện trong Jaeger, hãy kiểm tra:

- Service name có đúng với `OTEL_SERVICE_NAME` hoặc Resource `service.name` không.
- Operation name có đủ rõ ràng và tránh chứa ID động không.
- Span client/server có cùng Trace ID và có quan hệ cha-con hợp lý không.
- Attributes có cung cấp thông tin cần thiết mà không chứa bí mật hoặc dữ liệu cá nhân không.
- Span status, thời lượng và event có phản ánh kết quả xử lý thực tế không.

## 7. Các bước kiểm tra môi trường chạy

Khi làm việc với container, có thể dùng một số lệnh Docker cơ bản để quan sát trạng thái. Các lệnh dưới đây chỉ phục vụ kiểm tra:

```bash
# Liệt kê container đang chạy
docker ps

# Xem log stdout/stderr của container
docker logs <container-name>

# Xem cấu hình mạng, port mapping và environment của container
docker inspect <container-name>

# Xem các network Docker
docker network ls
```

Khi làm việc với Kubernetes:

```bash
# Kiểm tra Pod và Service trong namespace
kubectl get pods,services -n observability

# Xem chi tiết Pod, gồm event và trạng thái probe
kubectl describe pod <pod-name> -n observability

# Đọc log của container trong Pod
kubectl logs <pod-name> -n observability

# Kiểm tra Service DNS và port được khai báo qua manifest/describe
kubectl describe service <service-name> -n observability
```

Thay namespace và tên tài nguyên theo cluster thực tế. Với Pod có nhiều container, chỉ rõ container bằng tùy chọn tương ứng của `kubectl logs`. Tránh in toàn bộ environment hoặc Secret ra nơi công khai vì chúng có thể chứa thông tin xác thực.

## 8. Thực hành nền tảng: theo dấu một request

Bài thực hành này giúp kiểm tra từng lớp trước khi chuyển sang cấu hình Jaeger chuyên sâu.

**Bước 1 — Xác nhận HTTP.** Gọi một endpoint thử nghiệm bằng `curl -i`. Ghi lại method, path, status code và thời gian phản hồi. Nếu có redirect hoặc retry, xác định request nào thực sự được xử lý.

**Bước 2 — Xác nhận ứng dụng trong container.** Dùng `docker ps` hoặc `kubectl get pods` để xác định đúng instance. Đọc log ứng dụng, kiểm tra trạng thái readiness và xác nhận port dịch vụ được công bố.

**Bước 3 — Xác nhận cấu hình OTel.** Kiểm tra service name, OTLP endpoint và protocol. Endpoint phải trỏ tới Collector/Jaeger có thể truy cập từ network namespace của ứng dụng. Không dùng địa chỉ `localhost` nếu Collector ở container hoặc Pod khác.

**Bước 4 — Gửi request qua đường đi có instrumentation.** Thực hiện một request tạo ra ít nhất một span server và một lời gọi downstream nếu có. Nếu dùng client thử nghiệm truyền `traceparent`, bảo đảm server đã được instrument để extract context.

**Bước 5 — Tìm trace trong Jaeger.** Tìm theo service, operation hoặc Trace ID. Kiểm tra thời gian, quan hệ cha-con, attributes và status. Nếu không có kết quả, đi ngược pipeline từ ứng dụng tới receiver, processor, exporter và storage.

**Bước 6 — Tạo tình huống lỗi có kiểm soát.** Gọi endpoint thử nghiệm trả lỗi hoặc làm chậm một dependency trong môi trường lab. So sánh trace thành công và trace lỗi để nhận diện span chậm, status và event. Không tạo tải hoặc gây lỗi trên hệ thống production khi chưa có kế hoạch được phê duyệt.

Kết quả mong đợi là có thể giải thích request đã đi qua những dịch vụ nào, mỗi bước mất bao lâu, trace context được truyền ở đâu và dữ liệu được export tới backend qua endpoint nào.

## 9. Chẩn đoán các lỗi nền tảng thường gặp

| Triệu chứng | Kiểm tra HTTP và ứng dụng | Kiểm tra container và telemetry |
| --- | --- | --- |
| Request không tới dịch vụ | URL, DNS, method, status, ingress hoặc proxy | Pod readiness, Service selector, port mapping và network policy |
| Request thành công nhưng không có trace | Ứng dụng có instrumentation và SDK provider chưa | OTLP endpoint, protocol, receiver, exporter và lỗi gửi |
| Trace bị tách thành nhiều phần | Client có inject và server có extract `traceparent` không | Có processor hoặc SDK nào tạo context mới hay loại span không |
| Thiếu span downstream | Dependency có được instrument không; timeout/retry có xảy ra không | Container có tới được endpoint dependency/Collector không |
| Service name sai hoặc không xác định | Resource có `service.name` đúng không | Environment variable có được nạp vào đúng container không |
| Trace chỉ có một phần span | Sampling hoặc lỗi ở một dịch vụ có thể loại span | Processor filter, queue, exporter retry, giới hạn bộ nhớ và lưu trữ |
| Trace xuất hiện trễ | SDK có batch export và flush khi shutdown không | Collector queue, backpressure, retry và tải storage |
| Thời lượng hoặc thứ tự có vẻ bất thường | Xác định đúng span và khoảng thời gian request | Kiểm tra đồng bộ đồng hồ giữa các node và hệ thống |

Khi điều tra, hãy phân biệt ba trạng thái: request nghiệp vụ thất bại, ứng dụng không tạo được span và backend không nhận/lưu được span. Chúng có thể xảy ra cùng lúc nhưng cần cách xử lý khác nhau. Log ứng dụng và metric của Collector giúp xác định dữ liệu bị mất ở đoạn nào.

## 10. An toàn dữ liệu khi instrument

Trace có thể chứa URL, query parameter, tên bảng, ID tài nguyên, thông tin lỗi và thuộc tính nghiệp vụ. Trước khi đưa dữ liệu vào attributes, events hoặc baggage, cần xác định dữ liệu nào được phép quan sát và dữ liệu nào phải loại bỏ hoặc che giấu.

- Không ghi access token, mật khẩu, cookie, API key hoặc header xác thực vào span attributes.
- Tránh ghi request/response body đầy đủ nếu có thể chứa dữ liệu cá nhân hoặc bí mật.
- Không đưa email, số điện thoại, địa chỉ hoặc định danh nhạy cảm vào baggage chỉ để tiện tìm kiếm.
- Dùng route template như `/orders/{orderId}` thay cho URL chứa ID động nếu ID không cần thiết cho phân tích.
- Giới hạn quyền truy cập Jaeger UI và storage theo vai trò; áp dụng thời hạn lưu trữ phù hợp.
- Kiểm tra processor/filter hoặc chính sách redaction trước khi telemetry rời khỏi ranh giới tin cậy.

## 11. Thuật ngữ nền tảng

| Thuật ngữ | Cách hiểu ngắn gọn |
| --- | --- |
| HTTP request/response | Trao đổi giữa client và server bằng method, headers, status và body |
| Header | Metadata đi kèm request hoặc response |
| `traceparent` | Header W3C mang trace ID, parent span ID và trace flags |
| Container image | Mẫu filesystem và metadata để tạo container |
| Container | Instance đang chạy từ image |
| Pod | Đơn vị triển khai của Kubernetes chứa một hoặc nhiều container |
| Service | Endpoint mạng ổn định cho một nhóm Pod |
| Trace | Tập hợp các span liên quan tới một hành trình xử lý |
| Span | Đơn vị công việc có thời gian, thuộc tính và quan hệ |
| Context propagation | Truyền trace context qua HTTP hoặc metadata của message |
| Sampling | Quyết định trace/span nào được giữ lại |
| OTLP | Giao thức OpenTelemetry Protocol để truyền telemetry |
| Collector pipeline | Chuỗi receiver, processor và exporter xử lý telemetry |
| Jaeger v2 | Backend truy vết dựa trên OpenTelemetry Collector, hỗ trợ tiếp nhận và truy vấn trace theo cấu hình triển khai |

Khi đã hiểu HTTP, container và trace context, người học có thể theo dõi request từ client qua các dịch vụ, xác định vị trí ứng dụng tạo span và tìm đường đi của OTLP tới Jaeger v2. Đây là nền tảng để học sâu hơn về sampling, storage, truy vấn, triển khai Kubernetes và chẩn đoán mất dữ liệu truy vết.
