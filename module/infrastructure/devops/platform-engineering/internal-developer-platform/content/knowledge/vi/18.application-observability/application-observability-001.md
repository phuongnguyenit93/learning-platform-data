# Cung cấp cấu hình log, chỉ số và dấu vết phân tán theo mặc định

Một lập trình viên chọn template **“Tạo HTTP service”** trong Internal Developer Platform (IDP). Sau vài phút, họ đã có repository, pipeline, môi trường triển khai và endpoint thử nghiệm. Tuy nhiên, khi API bắt đầu chậm, họ phải tự tìm cách cấu hình logger, thêm thư viện metrics, gắn tracing SDK, tạo dashboard và xin quyền xem dữ liệu. Một golden path tạo ứng dụng nhanh nhưng buộc từng đội tự xây hệ thống quan sát từ đầu vẫn để lại gánh nặng vận hành rất lớn.

Một **Internal Developer Platform như một sản phẩm nội bộ** cần mang đến trải nghiệm khác: **ứng dụng được tạo từ template đã có khả năng quan sát tối thiểu ngay khi triển khai**, theo cấu hình an toàn, có thể kiểm chứng và có đường dẫn sử dụng rõ ràng trong service catalog. Lập trình viên tập trung vào logic sản phẩm; Platform Team quản lý những chuẩn chung như thu thập telemetry, định danh dịch vụ, phân quyền, retention, chi phí và chất lượng dữ liệu.

Trong module `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, chương **Quan sát ứng dụng** mở đầu bằng cách thiết kế **observability by default**: cấu hình **log**, **chỉ số (metrics)** và **dấu vết phân tán (distributed traces)** được cung cấp qua template, thư viện/SDK và hạ tầng nền tảng. Mục đích không chỉ là “có dữ liệu trong hệ thống monitoring”, mà là giúp đội phát triển trả lời: **hệ thống đang có vấn đề gì, người dùng bị ảnh hưởng ra sao, yêu cầu nào chậm và cần điều tra ở đâu?**

> Nguyên tắc xuyên suốt: **mặc định đủ dùng, bảo mật theo thiết kế, thống nhất giữa các dịch vụ và có thể mở rộng theo nhu cầu**. Ví dụ API, YAML, tên dashboard và đường dẫn trong bài là minh họa; khi triển khai cần đối chiếu phiên bản SDK, Collector và chính sách nội bộ thực tế.

## 1. Quan sát được không đồng nghĩa có thật nhiều dữ liệu

**Monitoring** thường kiểm tra những tín hiệu đã biết: mức sử dụng CPU, tỷ lệ lỗi, độ trễ, tình trạng sẵn sàng. **Observability** rộng hơn: từ telemetry, đội vận hành có thể đặt những câu hỏi mới về hành vi bên trong hệ thống mà không cần đăng nhập từng máy hoặc triển khai lại ứng dụng chỉ để thêm log.

Ba dạng dữ liệu phổ biến bổ sung cho nhau:

| Tín hiệu | Câu hỏi mạnh nhất | Ví dụ của dịch vụ `billing-api` |
|---|---|---|
| **Logs** | Đã xảy ra sự kiện gì, trong ngữ cảnh nào? | Request bị từ chối vì `INVALID_INVOICE_STATE`, kèm request ID và mã lỗi |
| **Metrics** | Vấn đề lớn đến đâu, diễn biến theo thời gian thế nào? | Tỷ lệ HTTP 5xx trong 5 phút; p95 request duration |
| **Distributed traces** | Một request đi qua những thành phần nào, chậm/lỗi tại bước nào? | API → auth → database → queue → worker, với span và thời lượng từng đoạn |

Ví dụ một khách hàng báo thanh toán bị chậm. Metrics cho thấy p95 latency tăng từ ngưỡng bình thường; traces cho thấy phần lớn thời gian nằm ở lời gọi tới database; logs cho biết một số request phải thử lại vì timeout. **Không loại dữ liệu nào thay thế được hai loại còn lại.**

Tuy nhiên, “thu tất cả mọi thứ” không phải mục tiêu đúng. Nếu đưa dữ liệu khách hàng vào logs, tạo một metric label cho mỗi user ID, hoặc ghi tất cả trace ở tải lớn, IDP có thể gây rò rỉ, tăng chi phí, ảnh hưởng hiệu năng ứng dụng và khó tìm tín hiệu quan trọng.

### 1.1. Kết quả tối thiểu của một template tốt

Khi lập trình viên tạo một service mới và deploy thành công, họ nên có thể:

1. Mở **dashboard chuẩn** từ service catalog để xem traffic, lỗi, độ trễ và saturation phù hợp.
2. Lọc **logs có cấu trúc** theo service, môi trường, phiên bản và khoảng thời gian.
3. Mở **distributed trace** của một request lỗi/chậm từ trace ID hoặc liên kết tương ứng.
4. Biết telemetry đã được cấu hình với endpoint, danh tính, retention và quyền đọc thích hợp.
5. Có alert/rule mẫu hoặc hướng dẫn chọn SLO theo mức quan trọng của dịch vụ.
6. Không cần sao chép token, URL chứa credential hoặc cấu hình bí mật vào repository.
7. Có smoke test chứng minh tín hiệu **đã thực sự đến backend**, không chỉ ứng dụng khởi động thành công.

Đó là **trải nghiệm mặc định có thể sử dụng**, không chỉ là việc thêm một dependency vào dự án.

## 2. Định nghĩa “mặc định” như một hợp đồng sản phẩm

Observability by default có nghĩa nền tảng cung cấp một **hợp đồng telemetry** mà các template và runtime tuân theo.

| Phạm vi | Nền tảng nên cung cấp mặc định | Phần đội ứng dụng có thể bổ sung |
|---|---|---|
| **Định danh** | `service.name`, namespace/team, môi trường, phiên bản, deployment ID | Các thuộc tính nghiệp vụ được chuẩn hóa và cho phép |
| **Logs** | JSON có cấu trúc, thời gian, severity, correlation/trace ID nếu có, stdout/stderr | Domain event, error code, thông tin debug đã loại dữ liệu nhạy cảm |
| **Metrics** | HTTP server duration, request count, error rate, runtime/process nếu phù hợp | Metrics về hàng đợi, thanh toán, batch, nghiệp vụ |
| **Traces** | Server spans và propagation qua HTTP/gRPC/message; exporter/collector | Spans cho bước nghiệp vụ hoặc thư viện chưa được instrument |
| **Transport** | OTLP hoặc cơ chế telemetry chuẩn, Collector/gateway được quản lý | Không phải tự tạo pipeline riêng |
| **Bảo mật** | TLS, workload identity, lọc secrets, RBAC đọc/ghi, quota telemetry | Quy tắc dữ liệu đặc thù của ứng dụng |
| **Trải nghiệm** | Link dashboard/log/trace trong catalog, runbook, tài liệu | SLO, alert nghiệp vụ và dashboard bổ sung |
| **Vận hành** | Health của pipeline, drop/error metrics, sampling/cardinality budget | Theo dõi chất lượng tín hiệu của service |

Nên ghi rõ tiêu chí của hợp đồng trong registry/template version, không chỉ ghi “đã bật monitoring”. Ví dụ:

- Log phải có `timestamp`, `severity`, `service.name`, `deployment.environment.name`, `message`, và `trace_id`/`span_id` nếu đang trong ngữ cảnh trace.
- Metrics HTTP phải phân biệt method, route pattern, status class hoặc status code theo cách không tạo cardinality vô hạn.
- Trace phải nối được qua ít nhất các lời gọi HTTP nội bộ và có cách giữ trace chậm/lỗi phù hợp khả năng hệ thống.
- Mỗi service trong catalog có owner, dashboard URL và tài liệu tra cứu telemetry; quyền xem kiểm tra theo tenant/team.

**Mặc định không phải không thể thay đổi.** Đội ứng dụng có thể nâng độ chi tiết, thêm SLO hoặc tắt một tín hiệu có lý do chính đáng, nhưng thay đổi phải đi qua cơ chế có kiểm soát và không phá guardrail về bảo mật hoặc chi phí.

## 3. Bắt đầu từ developer journey, không bắt đầu từ công cụ

Một platform có thể dùng OpenTelemetry, Prometheus-compatible backend, log storage và tracing backend khác nhau. Công nghệ phía sau quan trọng, nhưng **trải nghiệm người dùng là nơi xác nhận cấu hình có ích hay không**.

~~~mermaid
flowchart LR
    A["Developer chọn template trong catalog"] --> B["Scaffold service + telemetry defaults"]
    B --> C["Build / deploy qua golden path"]
    C --> D["Application phát logs, metrics, traces"]
    D --> E["Collector / agents được nền tảng quản lý"]
    E --> F["Backends: logs / metrics / traces"]
    F --> G["Catalog links + dashboards + triage"]
    G --> H["Developer / on-call phân tích sự cố"]
    H --> I["Feedback cải tiến template & platform"]
~~~

Cấu hình sẽ trải qua các giai đoạn:

1. **Scaffolding:** tạo repository với logger, instrumentation/bootstrap, manifest và cấu hình kiểm thử.
2. **Build:** version hóa thư viện, kiểm tra không nhúng secret, kiểm tra metadata cần thiết.
3. **Deploy:** gắn resource attributes từ hệ thống đáng tin như deployment metadata và catalog.
4. **Runtime:** application phát tín hiệu; collector/agent xử lý và chuyển telemetry có kiểm soát.
5. **Discover:** dashboard/log search/trace search được gắn vào trang service.
6. **Operate:** khi xảy ra lỗi, người dùng có trace/log theo ID và liên kết runbook, không phải hỏi Platform Team để tìm URL.
7. **Evolve:** telemetry contract có version, được kiểm thử khi nâng template, Collector hoặc backend.

### 3.1. Trách nhiệm của Platform Team và service team

| Công việc | Platform Team | Service team |
|---|---|---|
| Thiết kế naming convention và resource attributes | Sở hữu chuẩn chung | Tuân thủ và phản hồi |
| Cung cấp SDK/bootstrap, Collector, backend/exporter | Cung cấp, duy trì tương thích và chi phí | Sử dụng qua template |
| Mã hóa, secret, phân quyền, retention | Đặt guardrail và vận hành nền tảng | Không đưa dữ liệu nhạy cảm vào telemetry |
| Instrumentation business flow | Cung cấp ví dụ/SDK | Sở hữu các bước đặc thù |
| Dashboard tối thiểu, triage links | Tạo và liên kết mặc định | Bổ sung dashboard hữu ích |
| SLO cho service quan trọng | Cung cấp framework | Chọn objective dựa vào tác động người dùng |
| Khắc phục pipeline thiếu dữ liệu | Sở hữu ingest/collector/backend | Hỗ trợ debug emitter phía ứng dụng |

**Platform Team không nên phải trực tiếp sửa từng repository** để bật logs, metrics hoặc tracing. Đây chính là lý do đưa chúng vào golden path.

## 4. Định danh thống nhất để nối ba tín hiệu

Một request chậm chỉ dễ điều tra nếu logs, metrics, traces và service catalog mô tả **cùng một service** bằng metadata nhất quán.

### 4.1. Các trường định danh nên có

| Trường logic | Ví dụ | Nguồn đáng tin gợi ý |
|---|---|---|
| `service.name` | `billing-api` | Action/template registry hoặc service catalog |
| `service.namespace` | `payments` | Không gian tên/team được quản lý |
| `service.version` | `2.4.1` | Build artifact hoặc deployment metadata |
| `deployment.environment.name` | `staging` | Cấu hình deployment của nền tảng |
| `k8s.namespace.name` | `payments-staging` | Kubernetes metadata từ agent/processor |
| `k8s.pod.name` hoặc workload ID | ID pod/instance | Cluster metadata có kiểm soát |
| `telemetry.sdk.*` | Tên, ngôn ngữ, phiên bản SDK | SDK điền tự động |
| `trace_id` / `span_id` | Hex IDs tương ứng | Tracing context được xác minh/chuẩn hóa |
| `service.id` (thuộc tính nội bộ) | `svc_billing_01` | Catalog entity ID không đổi theo tên hiển thị |

Một số tên trên đến từ hệ quy ước của **OpenTelemetry**; tên và yêu cầu chi tiết có thể đổi theo phiên bản semantic conventions, nên phải pin version và kiểm thử migration. `service.id` ở đây là **thuộc tính tùy chỉnh nội bộ minh họa**, không được tự nhận là semantic convention chuẩn.

### 4.2. Định danh không phải metric label cho mọi mục đích

`service.name`, môi trường và phiên bản có giá trị để phân nhóm. Nhưng `trace_id`, `request_id`, `user_id`, `order_id`, pod UID hay message ID thường có cardinality rất cao.

- **Logs:** có thể chứa request/trace ID đã được cho phép để tra cứu sự kiện cụ thể.
- **Traces:** dùng trace/span ID để liên kết các bước của một yêu cầu.
- **Metrics:** **không** dùng request/trace/user ID làm nhãn (label/attribute) của time series mặc định.
- **Catalog:** dùng ID bền vững cho ownership, không dùng hostname tạm làm danh tính của dịch vụ.

Một lỗi phổ biến là thêm `http.target` nguyên bản hoặc URL có path parameter vào nhãn metrics. Ví dụ `/customers/12345/orders/678` sẽ tạo nhiều chuỗi khác nhau. Thay vào đó dùng **route template** như `/customers/{customerId}/orders/{orderId}`; nếu không biết route, cần chọn fallback có giới hạn và không phát URL đầy đủ làm nhãn.

## 5. Log mặc định: có cấu trúc, dễ lọc và không lộ bí mật

### 5.1. Vì sao log JSON có cấu trúc?

Log dạng tự do như:

~~~text
Payment failed for user 38172 while processing request ABC123
~~~

khó chuẩn hóa trường, dễ lộ thông tin cá nhân và khó liên kết trace. Một bản ghi có cấu trúc tốt hơn:

~~~json
{
  "timestamp": "2026-12-01T09:20:30.125Z",
  "severity": "ERROR",
  "service": {
    "name": "billing-api",
    "version": "2.4.1"
  },
  "environment": "staging",
  "message": "invoice_processing_failed",
  "error": {
    "code": "INVALID_INVOICE_STATE",
    "type": "ValidationError"
  },
  "http": {
    "method": "POST",
    "route": "/invoices/{invoiceId}/pay",
    "status_code": 409
  },
  "trace_id": "4c7a1d94a71b4b3097157ca6d946aa31",
  "span_id": "e44f1dc403a1b2d3"
}
~~~

Đây là **schema log ứng dụng minh họa**, không phải khẳng định mọi key đều là tên semantic convention của OpenTelemetry. Nền tảng cần một schema chung hoặc mapping sang chuẩn backend được chọn. Những trường service/environment có thể được chèn ở collector thay vì lặp trong mọi dòng log, miễn là truy vấn cuối cùng có đủ ngữ cảnh.

### 5.2. Mức độ log mặc định

| Mức | Dùng khi | Nguyên tắc |
|---|---|---|
| `DEBUG` | Điều tra một luồng cụ thể ở môi trường có kiểm soát | Tắt hoặc giới hạn mặc định tại production, không chứa secret |
| `INFO` | Sự kiện vòng đời quan trọng, không quá thường xuyên | Không log mọi request thành nhiều bản ghi trùng |
| `WARN` | Có vấn đề chưa làm hỏng hoàn toàn thao tác | Có reason code và mức tác động |
| `ERROR` | Thao tác thất bại hoặc cần người xử lý | Một lỗi nên có điểm log chủ đạo, gắn trace/correlation |
| `FATAL` hoặc `CRITICAL` | Dịch vụ không thể tiếp tục vận hành theo mô hình ứng dụng | Hạn chế dùng, có alert và hành động rõ |

Không có yêu cầu mọi request thành công phải tạo một log `INFO` riêng nếu access log đã được cung cấp hoặc metrics/traces đã đủ. Dữ liệu quá nhiều làm tăng chi phí và che khuất lỗi.

### 5.3. Cách thu thập phù hợp trong container

Một mặc định thường dễ vận hành là ứng dụng ghi **structured logs ra stdout/stderr** và hạ tầng thu gom bằng agent/collector do nền tảng quản lý. Ứng dụng không cần tự ghi file cố định trong container, vì filesystem có thể mất khi pod bị thay thế.

Nếu dùng OpenTelemetry logs SDK hoặc OTLP logs trực tiếp, template phải chỉ rõ cách export và quyền; đừng **vừa ship stdout bằng node agent vừa export cùng log qua OTLP** mà không có dedup, vì dễ nhân đôi dữ liệu.

### 5.4. Những trường tuyệt đối cần kiểm soát

- **Không log:** access/refresh token, cookie xác thực, mật khẩu, private key, chuỗi kết nối chứa credential, request body chứa dữ liệu nhạy cảm.
- **Không log nguyên bản** header, query string hay exception context nếu chưa qua allowlist.
- **Hạn chế PII:** email, địa chỉ, số tài khoản, dữ liệu khách hàng; chỉ ghi khi có mục đích hợp lệ và retention thích hợp.
- **Không dựa hoàn toàn vào regex redaction:** nhiều secret không có mẫu dễ nhận diện.
- **Không cho debug override** tắt guardrail ở môi trường production một cách tùy tiện.

Một event lỗi tốt thường có **error code ổn định** và **trace ID**, không cần toàn bộ payload.

## 6. Metrics mặc định: traffic, lỗi, độ trễ, độ bão hòa

Metrics là dữ liệu tổng hợp theo thời gian. Đối với service HTTP, một bộ nền tảng có thể giúp đội ứng dụng quan sát **RED** (Rate, Errors, Duration); với tài nguyên/worker có thể dùng **USE** (Utilization, Saturation, Errors).

### 6.1. Hợp đồng metrics tối thiểu

| Nhóm | Metric/tín hiệu | Cách dùng |
|---|---|---|
| **Traffic** | Số request hoặc rate theo route/method hợp lệ | Biết lưu lượng và endpoint nổi bật |
| **Errors** | Tỷ lệ 5xx hoặc lỗi theo loại đã chuẩn hóa | Biết người dùng bị ảnh hưởng |
| **Duration** | Histogram request duration và p50/p95/p99 khi có đủ dữ liệu | Phát hiện latency và tail latency |
| **Availability** | Kết quả probe và error budget theo SLI được định nghĩa | Theo dõi chất lượng người dùng thấy |
| **Saturation** | CPU, memory, queue depth, worker concurrency hoặc connection pool | Chẩn đoán khi giới hạn năng lực |
| **Dependency** | Duration/error của database/HTTP client/queue | Tìm thành phần phụ thuộc gây chậm |
| **Telemetry health** | Export success/failure, queue backlog, dropped records | Phân biệt ứng dụng khỏe với pipeline quan sát lỗi |

Chọn **histogram** cho latency để tổng hợp theo service/instance phù hợp; không tính p95 toàn hệ thống bằng cách lấy trung bình p95 của từng pod. Histogram boundaries, unit và aggregation phải tương thích backend.

Không nên tự định nghĩa ba tên metric cho cùng một HTTP duration nếu instrumentation framework đã phát chuẩn. Template nên **kiểm tra trùng metric** giữa auto-instrumentation và code thủ công.

### 6.2. Bẫy cardinality

Một metric có các dimensions:

~~~text
service= billing-api
environment= staging
http.method= POST
http.route= /invoices/{invoiceId}/pay
http.response.status_code= 409
~~~

được kiểm soát tương đối tốt. Nhưng nếu thêm `customerId`, `traceId` và `fullUrl`, số chuỗi thời gian tăng rất nhanh và có nguy cơ chứa dữ liệu nhạy cảm.

Quy ước mặc định nên có:

1. **Allowlist dimensions** theo action/service và môi trường.
2. **Route templating** thay URL động; chuẩn hóa các lỗi business thành mã hữu hạn.
3. **Cardinality budget** và ngưỡng cảnh báo cho metrics có quá nhiều nhãn.
4. **Unit chuẩn** như giây cho duration, byte cho memory khi phù hợp; không trộn ms và s trong cùng metric.
5. **Version hóa semantic conventions** và phép đổi tên metric, tránh dashboard bị hỏng sau upgrade.
6. **Aggregation/retention** phù hợp mức độ chi tiết, không giữ mọi time series độ phân giải cao vô hạn.

Không đưa `userId`, `requestId`, `traceId` vào nhãn metrics như một mặc định; muốn liên kết một datapoint với trace, có thể dùng **exemplar** khi hệ thống hỗ trợ và chính sách quyền cho phép.

### 6.3. Application-specific metrics cần ý nghĩa nghiệp vụ

Ngoài HTTP metrics, một hệ thống thanh toán có thể có:

- Số yêu cầu lập hóa đơn được chấp nhận hoặc bị từ chối theo **reason code chuẩn hóa**.
- Độ dài queue xử lý hóa đơn; tuổi message lâu nhất.
- Tỷ lệ task thành công sau retry, số lần retry có giới hạn.
- Thời gian từ gửi lệnh đến kết quả hoàn tất.

Không metric nào nên dùng mã hóa đơn hoặc khách hàng làm label. Đối với những ID cụ thể, người vận hành chuyển sang logs/traces có phân quyền.

## 7. Distributed traces mặc định: theo một yêu cầu qua nhiều dịch vụ

Một ứng dụng có thể nhận HTTP request, gọi Auth service, đọc PostgreSQL và đưa sự kiện vào queue. Nếu chỉ đo thời gian đầu-cuối, khó biết bước nào tạo ra độ trễ.

~~~mermaid
flowchart LR
    A["HTTP incoming request"] --> B["billing-api server span"]
    B --> C["auth-service client/server spans"]
    B --> D["PostgreSQL client span"]
    B --> E["Queue publish span"]
    E --> F["invoice-worker consumer span"]
    F --> G["Downstream API span"]
~~~

Một **trace** gồm các **spans** biểu diễn các thao tác liên quan; mỗi span thường có start/end time, tên, status, attributes và parent/link phù hợp.

### 7.1. Những điểm instrumentation mặc định

| Vị trí | Tín hiệu nên có | Cần kiểm soát |
|---|---|---|
| HTTP/gRPC inbound | Server span, route template, status, duration | Không đưa URL nguyên chứa secret vào attributes |
| HTTP/gRPC outbound | Client span, peer/service metadata, status | Propagate context và tách tenant phù hợp |
| Database driver | Client span, operation/type và duration | Không ghi nguyên câu SQL có giá trị nhạy cảm |
| Producer/consumer queue | Messaging spans và context propagation/link | Event trùng, async delay, trust boundary |
| Background job | Root/linked span, job type, attempt | Không tạo span kéo dài vô hạn qua hàng giờ chờ |
| Business operation | Custom span cho bước quan trọng | Không tạo span cho từng phép tính nhỏ vô ích |

Traces giúp biết **yêu cầu nào chậm**; metrics giúp biết **bao nhiêu yêu cầu chậm**. Nền tảng nên cung cấp link từ biểu đồ latency tới trace exemplar hoặc truy vấn trace phù hợp, tùy backend.

### 7.2. Truyền trace context qua HTTP

Một ví dụ header chuẩn W3C Trace Context:

~~~http
GET /v1/invoices/123
traceparent: 00-4c7a1d94a71b4b3097157ca6d946aa31-e44f1dc403a1b2d3-01
~~~

Header `traceparent` chứa trace ID, parent span ID và flags. Server có thể dùng context hợp lệ để nối spans. **Không dùng trace ID làm bằng chứng xác thực hoặc phân quyền**: client bên ngoài có thể tự đặt trace header. Ở ranh giới tin cậy, cần xác thực context, kiểm soát baggage và các chính sách propagation/sampling phù hợp.

Không gửi access token hoặc PII qua `baggage`. Baggage là thông tin có thể lan truyền sang dịch vụ khác và làm tăng chi phí/header size.

### 7.3. Với workflow bất đồng bộ

Không bắt buộc một trace root span phải sống suốt thời gian job chờ phê duyệt hoặc queue nhiều giờ. Một thiết kế tốt hơn là:

- API tiếp nhận request ghi `requestId` và trace của HTTP call.
- Outbox/message chứa event ID, job ID và context được cho phép.
- Worker bắt đầu trace mới hoặc span liên kết (span link) tới producer context theo mô hình instrumentation.
- Logs và audit giữ `requestId`/`jobId` để truy ngược dù trace ban đầu đã hết retention.

**Trace sampling có thể khiến thiếu một số span**, nên audit về approval, quyền và tài nguyên **không được phụ thuộc vào tracing** để làm bằng chứng duy nhất.

## 8. OpenTelemetry là lớp tiêu chuẩn hóa phù hợp cho golden paths

**OpenTelemetry (OTel)** cung cấp các API, SDK, instrumentation và Collector để tạo, xử lý và chuyển logs/metrics/traces theo cách tương đối độc lập với nhà cung cấp backend. IDP có thể dùng chuẩn mở để giảm số lượng integration mà từng đội tự quản.

Điều này không có nghĩa bật SDK là sẽ có đầy đủ ba loại telemetry. Cần phân biệt:

- **API/SDK trong ứng dụng:** tạo spans/metrics và, khi phù hợp, logs với resource/context.
- **Auto-instrumentation:** thêm telemetry cho framework/thư viện được hỗ trợ.
- **Collector/agent:** tiếp nhận, xử lý, giới hạn, chuyển tiếp và quan sát pipeline.
- **Backend:** lưu trữ, truy vấn, dashboard, alert và retention.
- **Service catalog:** giúp tìm nơi xem dữ liệu cho đúng dịch vụ.

### 8.1. Hai mô hình thu gom thường gặp

**Phương án A — Application → local collector/sidecar → gateway/backend.**

~~~text
Application
    └── OTLP -> Collector local trong cùng pod/node
                   └── TLS + auth -> Telemetry Gateway
                                       └── Logs/Metrics/Traces backends
~~~

Ưu điểm: application không biết credential backend; có thể kiểm soát retry, batching và routing ở nền tảng. Nhược điểm: cần vận hành local agent/sidecar, tính tài nguyên và bảo vệ endpoint.

**Phương án B — Application OTLP → cluster collector service → backend.**

~~~text
Application
    └── OTLP -> Collector service được bảo vệ trong cluster
                   └── TLS + auth -> Backends
~~~

Ưu điểm: ít sidecar, vận hành tập trung. Nhược điểm: collector service cần đủ HA, policy mạng, định tuyến tenant và giới hạn tải. **Không cho endpoint OTLP mở công khai không xác thực**, đặc biệt khi Collector chia sẻ nhiều tenant.

Đối với **container stdout logs**, có thể dùng agent trên node/DaemonSet để đọc log container và gắn Kubernetes metadata. Cấu hình OTLP `logs` trong Collector **không tự thu thập stdout** nếu application không gửi OTLP logs hoặc không có receiver chuyên dụng.

## 9. Ví dụ cấu hình mặc định trong golden-path template

Cấu hình cần được **tham số hóa bởi hệ thống deployment** chứ không hard-code host, tenant, token hoặc secret vào source.

### 9.1. Manifest cấu hình ứng dụng

Một template có thể sinh các biến môi trường theo contract telemetry. Ví dụ cho ứng dụng chạy trong pod có Collector sidecar lắng nghe trên loopback:

~~~yaml
# Trích đoạn minh họa của container trong Kubernetes Deployment.
# Values service/version/environment phải lấy từ metadata tin cậy.
containers:
  - name: billing-api
    image: registry.example.internal/billing-api:2.4.1
    env:
      - name: OTEL_SERVICE_NAME
        value: "billing-api"
      - name: OTEL_RESOURCE_ATTRIBUTES
        value: "service.namespace=payments,service.version=2.4.1,deployment.environment.name=staging"
      - name: OTEL_EXPORTER_OTLP_ENDPOINT
        value: "http://127.0.0.1:4318"
      - name: OTEL_EXPORTER_OTLP_PROTOCOL
        value: "http/protobuf"
      - name: OTEL_TRACES_EXPORTER
        value: "otlp"
      - name: OTEL_METRICS_EXPORTER
        value: "otlp"
      - name: OTEL_LOGS_EXPORTER
        value: "none"
      - name: OTEL_PROPAGATORS
        value: "tracecontext,baggage"
    resources:
      requests:
        cpu: "100m"
        memory: "128Mi"
      limits:
        memory: "512Mi"
~~~

**Chú ý:** đây là **trích đoạn**, chưa phải toàn bộ Kubernetes Deployment. Giá trị và tên biến liên quan OpenTelemetry có thể phụ thuộc ngôn ngữ/SDK/auto-instrumentation đang dùng; phải kiểm thử với phiên bản được pin. `OTEL_LOGS_EXPORTER=none` ở ví dụ thể hiện **logs đi qua stdout/node agent**, tránh nhân đôi nếu app đồng thời gửi log qua OTLP; nếu chọn OTLP logs, cần thay đổi cả pipeline một cách nhất quán.

`http://127.0.0.1:4318` chỉ phù hợp khi Collector sidecar thực sự chạy **trong cùng pod/network namespace**, không phải endpoint Collector của cluster. Trong cluster dùng collector service, cần URL nội bộ được bảo vệ, mTLS hoặc identity/routing theo chính sách.

### 9.2. Collector pipeline minh họa

Một **OpenTelemetry Collector** có thể tiếp nhận OTLP từ ứng dụng, giới hạn bộ nhớ và batch trước khi gửi lên telemetry gateway. Ví dụ bên dưới chỉ nhằm mô tả pipeline; phần TLS, danh tính, secret, backend endpoint và HA phải được thiết kế đầy đủ khi triển khai production.

~~~yaml
# OTel Collector YAML minh họa cho Collector nội bộ.
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: "127.0.0.1:4317"
      http:
        endpoint: "127.0.0.1:4318"

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 256
    spike_limit_mib: 64
  batch:
    timeout: 5s
    send_batch_size: 1024

exporters:
  otlp/telemetry_gateway:
    endpoint: "telemetry-gateway.platform.svc.cluster.local:4317"
    tls:
      insecure: false

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/telemetry_gateway]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/telemetry_gateway]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/telemetry_gateway]
~~~

Ví dụ chỉ mô tả route OTLP. **Cấu hình `logs` không tự đọc container stdout**; nếu ứng dụng ghi JSON ra stdout, cần node agent/receiver riêng có metadata parsing và policy bảo vệ. Nếu không dùng OTLP logs thì có thể bỏ pipeline `logs` khỏi Collector sidecar để giảm cấu hình dư thừa.

**Điểm kiểm tra production:** phiên bản Collector phù hợp, CA/certificate của gateway đáng tin, chính sách mạng, workload authentication/mTLS, exporter queue/retry, memory/CPU limits, routing multi-tenant, quota và quan sát chính Collector. Bật `tls.insecure=false` **chưa đủ** để giải quyết tất cả yêu cầu nhận diện/ủy quyền giữa các workload.

### 9.3. Cấu hình log JSON

Template nên cung cấp logger/formatter dùng chung, không để từng service tự nghĩ ra key names. Ví dụ pseudo-configuration:

~~~yaml
logging:
  output: stdout
  format: json
  minLevel:
    local: DEBUG
    staging: INFO
    production: INFO
  fields:
    include:
      - timestamp
      - severity
      - message
      - service.name
      - deployment.environment.name
      - service.version
      - trace_id
      - span_id
      - error.code
    exclude:
      - authorization
      - cookie
      - password
      - access_token
      - refresh_token
  messagePolicy:
    avoidRawRequestBody: true
    avoidRawQueryString: true
    structuredErrorCodes: true
~~~

Đây là **hợp đồng ứng dụng**, không phải cấu hình cú pháp của mọi logger. Field exclusion dựa trên **cơ chế allowlist/SDK thực tế**, không đảm bảo xóa được mọi secret nếu ứng dụng tự log chúng trong `message`. Nên kiểm thử rò rỉ dữ liệu bằng fixture giả.

### 9.4. Dashboard và catalog link do template tạo

Trang service trong catalog nên chứa các liên kết có phân quyền:

~~~yaml
# Fragment metadata nội bộ minh họa.
service:
  id: svc_billing_01
  name: billing-api
  owner: payments-team
  environment: staging
  observability:
    dashboardRef: dashboard://service/svc_billing_01/staging
    logsRef: logs://service/svc_billing_01/staging
    tracesRef: traces://service/svc_billing_01/staging
    runbookRef: docs://services/billing-api/operations
    telemetryProfile: http-service-v2
~~~

Các `Ref` là định danh logic minh họa, không phải URL tải trực tiếp đã xác minh. Nếu backend dùng URL, Portal có thể mở đúng view với scope service/environment, nhưng quyền xem vẫn do hệ thống quan sát kiểm tra. **Không nhúng credential hoặc API key vào dashboard URL**.

## 10. Đoạn mã trong template: instrument mà không trói vào backend

Một starter project có thể gồm một thư viện/bootstrap nội bộ điều khiển instrumentation và context propagation. Pseudocode:

~~~text
main():
    config = loadValidatedTelemetryConfig()
    resource = buildResourceFromTrustedDeploymentMetadata(config)

    tracerProvider = initializeTracerProvider(
        resource = resource,
        exporter = configuredOtlpExporter(),
        sampler = configuredSampler()
    )

    meterProvider = initializeMeterProvider(
        resource = resource,
        exporter = configuredOtlpMetricsExporter()
    )

    logger = initializeStructuredLogger(
        output = stdout,
        level = config.logLevel,
        fields = allowlistedFields(),
        injectTraceContext = true
    )

    instrumentHttpServer(tracerProvider, meterProvider)
    instrumentHttpClient(tracerProvider)
    instrumentDatabaseClient(tracerProvider)
    instrumentMessagingWhenSupported(tracerProvider)

    application = startBusinessApplication()
    onShutdown():
        flushTelemetryWithinBoundedDeadline()
        closeExporters()
~~~

Pseudocode dùng tên hàm khái niệm; mỗi ngôn ngữ có SDK/instrumentation khác nhau và cách cấu hình cụ thể phải được kiểm tra. Đặc biệt **không tự tạo nhiều tracer/meter providers** nếu framework/agent đã làm công việc này, vì có thể tạo spans và metrics trùng hoặc mất context.

### 10.1. Instrumentation vừa đủ

- Gắn middleware ở request boundary để đo HTTP server duration và tạo server spans.
- Propagate context qua HTTP client và queue theo chuẩn, đồng thời xác minh trust boundary.
- Dùng custom spans cho một vài bước nghiệp vụ quan trọng, không cho mọi function.
- Dùng structured error codes trong logs, không nhét cả exception payload nhạy cảm vào spans.
- Đảm bảo graceful shutdown có flush có giới hạn; **không để exporter lỗi làm request nghiệp vụ mắc kẹt vô hạn**.

Nếu backend telemetry không sẵn sàng, policy của service có thể cho ứng dụng tiếp tục xử lý với buffering/retry có giới hạn, đồng thời **nền tảng phải cảnh báo mất quan sát**. Với luồng kiểm soát đặc biệt có yêu cầu audit bắt buộc, không được đồng nhất mất telemetry với được phép bỏ audit.

## 11. Sampling: giữ trace hữu ích mà kiểm soát chi phí

Không phải hệ thống nào cũng có thể lưu 100% traces ở production. Template nên đưa ra sampling policy phù hợp, nhưng không chọn một tỷ lệ cố định cho mọi môi trường mà không có dữ liệu.

### 11.1. Head sampling và tail sampling

| Cách | Quyết định khi nào? | Điểm mạnh | Hạn chế |
|---|---|---|---|
| **Head sampling** | Sớm, khi tạo trace/root | Giảm dữ liệu trước khi truyền; đơn giản hơn | Có thể bỏ lỡ request hiếm nhưng lỗi/chậm |
| **Tail sampling** | Sau khi quan sát các spans đủ thông tin trong một khoảng | Có thể ưu tiên lỗi/chậm/route quan trọng | Tốn memory, cần gom spans của một trace và có giới hạn độ trễ |
| **Kết hợp** | Tùy quy mô và yêu cầu | Cân đối chi phí và khả năng điều tra | Cần quản lý tính nhất quán và hiệu quả thực tế |

Không thể “khôi phục” trace đã bị head-sample loại bỏ nếu span chưa từng được gửi tới nơi tail sampler; thiết kế phải nêu rõ điểm quyết định. Nếu có nhiều Collector replica, tail sampling có thể cần định tuyến các spans của cùng trace về một nơi thích hợp.

### 11.2. Default sampling profile theo môi trường

Ví dụ chính sách về **nguyên tắc**, không phải con số cấu hình production:

- **Local/dev:** ưu tiên có đủ spans để học/debug, với giới hạn lưu lượng.
- **Staging:** sampling tương đối cao để kiểm thử flow và regression.
- **Production:** sampling theo budget; ưu tiên trace lỗi/chậm và traffic quan trọng khi hạ tầng hỗ trợ.
- **Critical business flow:** quyết định dựa trên SLO và khả năng quan sát, đồng thời tôn trọng quy tắc bảo vệ dữ liệu.

**Không dùng sampling để bảo vệ secrets.** Nếu dữ liệu nhạy cảm được đưa vào spans thì một tỷ lệ sampling thấp vẫn có thể lưu dữ liệu đó. Phải ngăn ở nguồn và processor theo chính sách.

## 12. Bảo mật, phân quyền, tenant isolation và retention

Một platform thu telemetry từ nhiều service có thể trở thành kho dữ liệu nhạy cảm tập trung. Observability by default phải kèm guardrail trước khi cho mọi service tự gửi dữ liệu.

### 12.1. Các điểm kiểm soát

| Ranh giới | Kiểm soát tối thiểu |
|---|---|
| **Application → Collector** | Endpoint nội bộ, workload identity/network policy, giới hạn payload/tốc độ |
| **Collector → Gateway/backend** | TLS, xác thực, chỉ định tenant đúng và quyền ghi tối thiểu |
| **Ingest pipeline** | Allowlist/resource mapping, giới hạn nhãn, xử lý dữ liệu nhạy cảm, quota |
| **Storage** | Tenant/namespace isolation, encryption, retention và khả năng xóa theo chính sách |
| **Query/API** | RBAC/ABAC theo service, môi trường, team; phân quyền tra cứu log/trace riêng |
| **Portal/catalog** | Link chỉ dẫn, không phải URL mang credential; kiểm tra quyền khi mở |
| **Export/support** | Audit quyền truy cập/export và lọc thông tin theo mục đích |
| **Telemetry configuration** | GitOps/Policy-as-Code hoặc source có quản lý thay đổi và review |

### 12.2. Retention cần khác nhau theo dữ liệu

Ví dụ **khung chính sách**:

- **Metrics tổng hợp:** có thể giữ dài hơn ở độ phân giải giảm dần vì chi phí tương đối kiểm soát được.
- **Logs chi tiết:** retention theo môi trường, sensitivity và chi phí.
- **Traces:** retention phụ thuộc sampling, lưu lượng và nhu cầu điều tra.
- **Audit của approval/authorization:** được quản lý **riêng** theo nghĩa vụ quản trị, không phụ thuộc thời hạn lưu trace.
- **Resource/catalog ownership:** theo vòng đời resource, không xóa khi telemetry hết hạn.

Không đưa ra mốc retention “30 ngày cho tất cả” nếu chưa có yêu cầu bảo mật, pháp lý và ngân sách. Mỗi profile nên công bố thời hạn và khả năng tra cứu cho nhóm dùng.

### 12.3. Dữ liệu nào không nên có trong telemetry?

- Secrets: token, password, private key, cookie xác thực, connection string có credential.
- PII hoặc dữ liệu khách hàng không cần thiết.
- SQL raw với bind values nhạy cảm, request/response body đầy đủ.
- Baggage chứa thông tin nhạy cảm lan sang service khác.
- Metrics labels nhận giá trị tự do từ user hoặc dữ liệu nghiệp vụ có cardinality cao.

**Bảo vệ dữ liệu ở nguồn** là quan trọng nhất; processor có thể lọc/biến đổi thêm, nhưng không nên kỳ vọng một Collector đơn lẻ sửa được mọi ứng dụng log sai.

## 13. Đảm bảo khả năng vận hành khi telemetry pipeline bị lỗi

Observability cần quan sát được **chính nó**. Nếu Collector lỗi hoặc backend đầy, dashboard có thể trống trong khi application vẫn phục vụ request.

### 13.1. Luồng lỗi cần suy nghĩ trước

~~~text
Application đang phục vụ bình thường
    |
    +--> Collector local không còn nhận OTLP
    |       -> SDK queue đầy, tăng dropped spans/metrics
    |
    +--> Gateway không truy cập backend
    |       -> Collector retry/buffer có giới hạn
    |
    +--> Log agent mất quyền đọc stdout
            -> Logs không đến dù app vẫn in JSON
~~~

Không nên thiết kế SDK exporter giữ request nghiệp vụ chờ vô hạn. Cần bounded queue, timeout, backpressure và cảnh báo nếu telemetry bị mất. Với audit/bảo mật có yêu cầu bắt buộc phải lưu bằng chứng, phải có kiến trúc audit riêng đủ độ tin cậy; logs/traces best effort không đáp ứng thay thế.

### 13.2. Mặc định cần monitoring cho Collector/agent

| Chỉ số/sự kiện | Ý nghĩa |
|---|---|
| Dữ liệu nhận vào và dữ liệu gửi đi theo signal/tenant | Phát hiện khoảng cách ingest/export |
| Dropped records do memory limiter/queue/quota | Biết telemetry đã mất |
| Export errors/retries/thời gian gửi | Phát hiện backend/transport lỗi |
| CPU, memory, queue utilization của Collector | Tránh collector trở thành nút thắt |
| Thời gian từ event ứng dụng đến khi truy vấn được | Biết dữ liệu có bị trễ |
| Số service thiếu telemetry sau deploy | Phát hiện regression ở golden path |
| Cardinality và ingest volume theo service/team | Kiểm soát chi phí và nhãn nguy hiểm |
| Collector/gateway availability theo zone/cluster | Đảm bảo chịu lỗi |

Một **smoke test sau deploy** nên kiểm tra không chỉ endpoint `/healthz` của application mà còn xem sample log, metric và trace của service đã tới backend **trong một cửa sổ chờ được công bố**. Cần phân biệt “service vừa chưa có traffic” với “pipeline hỏng” bằng synthetic request hoặc test event không chứa dữ liệu nhạy cảm.

## 14. SLO và dashboard mặc định: từ telemetry đến hành động

Có logs, metrics và traces chưa đủ nếu không có đường diễn giải thành **chất lượng dịch vụ**.

### 14.1. Dashboard chuẩn cho HTTP service

Một trang có thể gồm:

| Thành phần | Câu hỏi được trả lời |
|---|---|
| Request rate | Người dùng đang gửi bao nhiêu yêu cầu? |
| Error rate theo route/status class | Các luồng nào đang lỗi? |
| Request duration p50/p95/p99 | Người dùng đang bị chậm tới mức nào? |
| Top slow routes | Endpoint nào cần điều tra? |
| Pod restarts/OOM, CPU/memory | Runtime có vấn đề tài nguyên không? |
| Dependency latency/errors | Database, queue, API phụ thuộc có vấn đề không? |
| Recent deployments/version | Có tương quan với bản deploy mới không? |
| Log/trace deep links | Nhảy sang các bản ghi cụ thể |
| SLO/error budget (nếu có) | Tác động tới mục tiêu chất lượng ra sao? |

Đối với background worker, dashboard cần queue depth, age, processing time, retry và dead-letter metrics thay cho biểu đồ HTTP không phù hợp. Golden path nên phân loại **service profile**: HTTP API, batch worker, event consumer, scheduled job, data pipeline; không ép cùng một dashboard cho mọi loại.

### 14.2. Alert tối thiểu có hành động

Alert nên dựa vào những tín hiệu phản ánh **tác động người dùng** hoặc sự cố nền tảng cần xử lý, tránh thông báo ồn ào.

- Service quan trọng: tỷ lệ lỗi hoặc latency tăng vượt SLO trong cửa sổ phù hợp.
- Worker: queue age quá ngưỡng hoặc số job thất bại tăng.
- Collector/gateway: drop nhiều telemetry, exporter lỗi, hoặc một nhóm service mất dữ liệu bất thường.
- Catalog/links: dashboard không truy cập được cho người có quyền hoặc resource metadata thiếu owner.

Mỗi alert cần **owner, severity, runbook, đường dẫn dashboard/log/trace** và quy tắc chống báo trùng. Một threshold ví dụ không được công bố thành SLO bắt buộc cho mọi đội.

## 15. Kiểm thử observability mặc định trong pipeline

Golden path nên biến khả năng quan sát thành **tiêu chí chấp nhận có thể tự động kiểm tra**.

### 15.1. Ma trận kiểm thử

| Tình huống | Kết quả mong đợi | Cách xác minh |
|---|---|---|
| Tạo service mới từ template | Có telemetry bootstrap và metadata | Kiểm tra repository/manifest |
| Deploy staging thành công | `service.name`/environment/version đúng | Query telemetry backend |
| Gửi một HTTP 2xx synthetic | Có metric traffic và trace nếu sampling/profile cho phép | Query histogram/counter và trace |
| Gửi lỗi ứng dụng giả lập | Log có error code, trace context | Query log/trace cùng ID |
| Gọi qua hai service | Trace nối đúng client/server spans | Kiểm tra parent/link và thời lượng |
| Publish/consume message | Có context theo mô hình async | Kiểm tra consumer trace và job ID |
| Route có path parameter | Metric dùng route template | Không có nhãn URL ID riêng |
| Gửi request chứa secret giả | Secret không xuất hiện trong logs/traces/metric labels | Quét đầu ra/ingest được phân quyền |
| Bật debug ở môi trường nhạy cảm | Không vượt policy dữ liệu | Kiểm tra cấu hình và sample events |
| Collector/gateway tạm mất kết nối | App không kẹt vô hạn; có cảnh báo telemetry | Fault injection + kiểm tra drop/retry |
| Log đi qua stdout agent | Một bản ghi, metadata phù hợp | Không nhân đôi do OTLP logs |
| App và Collector restart | Dữ liệu trở lại, không mất context quá mức | Test reconnect, bounded buffers |
| Worker triển khai phiên bản mới | Dashboard không mất chuỗi do metric rename ngoài contract | Contract/migration test |
| Người ngoài team mở link telemetry | Bị từ chối hoặc lọc theo role | RBAC/tenant isolation |
| Service không có traffic | Synthetic probe phân biệt im lặng với pipeline lỗi | Telemetry health check |
| Backend không có trace do sampling | UI giải thích phù hợp, không suy “không có request” | Test sampling policy |
| Nâng template/SDK version | Không tạo telemetry nhân đôi hoặc sai tên | Regression test |

**Lưu ý:** nếu profile production sampling dưới 100%, một test chỉ phát một request **không bảo đảm** trace của nó được giữ. Trong môi trường test, có thể dùng sampling profile riêng có kiểm soát hoặc dùng tín hiệu xác nhận từ collector để đánh giá pipeline.

### 15.2. Kiểm thử hợp đồng metadata

Một bài kiểm tra đơn giản có thể xác nhận ít nhất:

~~~text
assert deployedService.serviceName == catalogEntity.name
assert deployedService.environment == deploymentTarget.environment
assert logs.haveRequiredFields()
assert logs.doNotContainKnownTestSecrets()
assert metrics.haveAllowedLabelsOnly()
assert metrics.useRouteTemplateInsteadOfRawIds()
assert traceServiceNameMatchesCatalog()
assert dashboardLinkExistsAndIsAuthorized()
assert telemetryPipelineHealthIsObservable()
~~~

Đây là pseudocode tiêu chí, không phải script có thể chạy trực tiếp. Platform Team nên cung cấp công cụ kiểm tra hoặc thư viện test chung, để từng đội không phải tự xây quy trình bằng tay.

## 16. Chống trùng instrumentation và các lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách tránh |
|---|---|---|
| Cấp template không có telemetry bootstrap | Mỗi đội tự ghép logger/SDK | Tạo profile và bộ khởi tạo mặc định |
| Cài SDK nhưng không kiểm tra backend nhận dữ liệu | Có code nhưng không có logs/traces hữu ích | Post-deploy smoke test |
| Tạo 3 loggers/exporters cho cùng sự kiện | Log trùng, chi phí tăng | Một đường thu gom cho mỗi log source |
| Dùng `userId`, `traceId` làm metric label | Cardinality bùng nổ | Allowlist, route templating và kiểm thử |
| In raw SQL/request body trong span | Lộ PII/credential | Semantic attributes tối thiểu, sanitization |
| Bật debug vô hạn ở production | Chi phí cao, rủi ro lộ dữ liệu | Profile log level và quyền thay đổi |
| Dùng cùng service.name cho nhiều hệ thống không liên quan | Dashboard/traces lẫn dữ liệu | Naming + namespace/env/version |
| Gắn `service.version` theo tên pod tạm | Không phân biệt release ổn định | Dùng build artifact/deployment version |
| Không propagate trace context qua queue | Trace bị đứt khi async | Messaging instrumentation/link phù hợp |
| Tin `traceparent` là danh tính | Có thể bị giả mạo | AuthN/AuthZ độc lập và trust boundary |
| Tail sampling không gom spans cùng trace | Trace bị thiếu | Thiết kế routing/scale tail sampler |
| Đặt exporter retry vô hạn trong request path | Ứng dụng chậm hoặc lỗi | Bounded queue/timeouts và monitoring |
| Một Collector nhận mọi tenant không auth/routing | Trộn hoặc lộ dữ liệu giữa nhóm | Workload identity, routing và RBAC |
| Tạo dashboard nhưng không gắn catalog | Người dùng không biết mở ở đâu | Link theo service và phân quyền |
| Alert CPU trên mọi service bất kể tác động | Alert fatigue | SLO/điều kiện có hành động, owner/runbook |
| Xem log/traces best effort là audit bất biến | Thiếu bằng chứng khi sampling/drop | Audit nghiệp vụ riêng có bảo đảm phù hợp |
| Không có owner cho telemetry profile | Khó nâng SDK/collector, drift | Version, ownership, review và migration |

## 17. Mẫu cấu hình profile trong service catalog

Một cách giúp IDP mở rộng là thiết kế **telemetry profile** dùng chung. Profile không cần ôm mọi chi tiết của backend, nhưng đủ để scaffold và kiểm chứng.

~~~yaml
# Pseudoconfiguration của platform catalog, không phải schema cố định.
telemetryProfile:
  id: http-service-v2
  supportedActionTemplates:
    - service.http-api
    - service.grpc-api

  identity:
    from:
      - serviceCatalog
      - trustedDeploymentMetadata
    required:
      - service.name
      - service.namespace
      - service.version
      - deployment.environment.name

  logs:
    output: stdout
    format: json
    minLevelProduction: INFO
    traceCorrelation: enabled
    policy:
      rawRequestBody: forbidden
      secrets: forbidden

  metrics:
    httpServer: enabled
    requestDurationHistogram: enabled
    labels: [service, environment, routeTemplate, method, statusClass]
    forbiddenLabels: [userId, requestId, traceId, fullUrl]

  traces:
    httpServer: enabled
    httpClient: enabled
    databaseClient: enabled-if-supported
    messaging: enabled-if-supported
    propagation: [tracecontext]
    samplingProfile: environment-controlled

  transport:
    protocol: otlp
    collector: platform-managed
    credentials: workload-identity
    tls: required-where-remote

  discovery:
    dashboard: generated
    logsLink: generated
    tracesLink: generated
    runbookLink: required-for-production

  validation:
    telemetrySmokeTest: required
    cardinalityBudgetCheck: required
    secretLeakTest: required
    catalogOwnershipCheck: required
~~~

Các nhãn như `enabled-if-supported` và `tls: required-where-remote` là **ngôn ngữ policy minh họa**, không phải giá trị được OTel Collector hiểu trực tiếp. Khi xây engine thực tế, cần schema validation, mẫu lỗi rõ và cấu hình được sinh theo runtime.

### 17.1. Quản lý phiên bản profile

Nếu profile `http-service-v2` đổi metric names hoặc attributes, platform cần:

- Changelog và nguyên tắc tương thích với dashboard/alert.
- Khả năng pin profile version theo service/template.
- Hướng dẫn upgrade SDK/Collector và thời gian hỗ trợ phiên bản cũ.
- Contract test cho signals và cardinality.
- Dashboard/query migration nếu semantic convention thay đổi.
- Cơ chế đo tỷ lệ áp dụng và service còn lệch chuẩn.

Không âm thầm thay đổi `service.name` hoặc cấu trúc metric quan trọng chỉ vì nâng một thư viện instrumentation.

## 18. Kiểm tra thiết kế theo góc nhìn người dùng và đội nền tảng

Trước khi công bố golden path mới, hãy trả lời:

1. **Service mới có logs/metrics/traces sử dụng được ngay sau deploy không?** Có kiểm thử ingest thật?
2. **Metadata có thống nhất giữa tín hiệu và catalog?** Ai là nguồn thẩm quyền cho service/owner/env?
3. **Logs có cấu trúc và đủ trace correlation?** Có loại bỏ credential, PII không cần thiết?
4. **Metrics có nhãn ổn định/cardinality budget?** Có histogram latency, error, traffic phù hợp?
5. **Trace có nối qua các giao thức quan trọng?** Có cách điều tra request chậm/lỗi dù sampling?
6. **Collector được quản lý và bảo vệ ra sao?** Có TLS/auth, quota, retry, health và isolation?
7. **Có duplicate ingestion không?** Đặc biệt stdout logs và OTLP logs.
8. **Retention và quyền đọc có công bố cho từng profile/môi trường?** Người ngoài team bị chặn không?
9. **Dashboard, runbook và link log/trace đã có trong catalog?** Có quyền hợp lệ khi mở?
10. **Ứng dụng làm gì khi telemetry backend lỗi?** Có bounded overhead và alert mất quan sát?
11. **Ai sở hữu nâng cấp SDK/template/profile?** Có regression tests và kế hoạch migration?
12. **SLO và DX đã được đo?** Người dùng có tự chẩn đoán sự cố mà không cần hỏi Platform Team?

### Bài tập thực hành: observability cho môi trường preview

Đội nền tảng tạo một golden path **“Tạo preview environment cho pull request”**. Mỗi preview có HTTP API và background worker, dùng namespace riêng, TTL 48 giờ và dữ liệu thử nghiệm. Hãy thiết kế observability mặc định:

**Tình huống A — API trả 500:** một synthetic request làm API lỗi. Cần nhìn thấy error metric và structured log có error code/trace ID; trace mô tả đường đi sang database nếu được sample.

**Tình huống B — Worker bị kẹt:** message đã được nhận nhưng xử lý chậm. Dashboard cần queue age/depth, retries và processing duration; trace có thể dùng link tới producer context thay vì kéo dài một span suốt 20 phút.

**Tình huống C — Cardinality tăng mạnh:** người viết code gắn `pullRequestId` hoặc URL preview đầy đủ vào nhãn metric. Profile phải chặn/cảnh báo bằng allowlist và cardinality test, trong khi logs/traces có thể giữ ID theo quyền nếu thật sự cần điều tra.

**Tình huống D — Collector lỗi:** ứng dụng vẫn xử lý request nhưng backend chưa nhận traces. Nền tảng phải có chỉ số drop/retry và cảnh báo riêng cho pipeline, không khẳng định người dùng không gửi request chỉ vì dashboard trống.

**Tình huống E — Truy cập liên nhóm:** một developer không thuộc service team mở dashboard/logs của preview khác. API/observability backend phải thực hiện RBAC/ABAC hoặc tenant isolation, không dựa vào độ khó đoán của URL.

Hãy viết telemetry contract cho HTTP API và worker, đề xuất cấu hình Collector/agent, metric label allowlist, log fields, trace propagation, dashboard, retention và ít nhất tám test chứng minh observability hoạt động **sau khi deploy**, không chỉ “đã bật exporter”.

**Cung cấp log, metrics và distributed traces theo mặc định là một năng lực của nền tảng, không phải một việc lặp lại ở từng repository.** Khi IDP đóng gói instrumentation, transport, bảo mật, dashboard và kiểm thử trong golden paths, lập trình viên nhận được dịch vụ **có thể vận hành và chẩn đoán ngay từ ngày đầu**, còn Platform Team có một hợp đồng rõ ràng để kiểm soát chi phí, dữ liệu và chất lượng quan sát ở quy mô lớn.
