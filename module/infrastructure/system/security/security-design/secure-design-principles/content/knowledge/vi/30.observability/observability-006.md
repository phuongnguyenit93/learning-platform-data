# Trace qua trust boundary

## Mục tiêu học tập

Sau bài này, người học có thể:

- Nhận diện **trust boundary** (ranh giới tin cậy) trong một luồng yêu cầu và phân biệt việc nối trace với việc xác thực danh tính.
- Quyết định khi nào nên **tiếp tục trace**, **khởi tạo trace nội bộ mới**, hoặc dùng **span link/correlation ID** khi dữ liệu đi qua một ranh giới tin cậy.
- Thiết kế cách tiếp nhận và truyền tiếp các header `traceparent`, `tracestate` và `baggage` để tránh giả mạo ngữ cảnh, lộ dữ liệu, lạm dụng tài nguyên và truy cập chéo tenant.
- Xây dựng quy tắc thu thập, lưu trữ, truy vấn và xử lý lỗi của hệ thống tracing phù hợp với nguyên tắc đặc quyền tối thiểu, mặc định an toàn và phòng vệ chiều sâu.
- Đánh giá một thiết kế distributed tracing bằng kịch bản tấn công, kiểm thử và bằng chứng vận hành có thể quan sát được.

**Bối cảnh của module:** Thiết kế an toàn đòi hỏi xác định rõ ranh giới tin cậy, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước khi triển khai. Trace là công cụ quan sát luồng xử lý; chính dữ liệu dùng để quan sát cũng đi qua các ranh giới và trở thành một phần của bề mặt tấn công. Bài này tập trung vào cách thiết kế observability an toàn khi trace đi từ client, gateway, service, queue đến nhà cung cấp bên ngoài.

## 1. Trace và trust boundary là hai khái niệm khác nhau

**Distributed trace** là tập hợp các span mô tả một yêu cầu hoặc tác vụ đi qua nhiều thành phần. Mỗi span thường có thời điểm bắt đầu/kết thúc, tên thao tác, trạng thái, thuộc tính và quan hệ cha–con hoặc liên kết với span khác. `trace_id` giúp nối các span thuộc cùng một trace; `span_id` nhận diện một span.

**Trust boundary** là nơi giả định tin cậy thay đổi: ví dụ từ Internet vào API Gateway, từ một tenant sang hạ tầng dùng chung, từ service nội bộ sang đối tác, hoặc từ producer sang consumer của hàng đợi. Qua ranh giới này, độ tin cậy của **nguồn gửi, danh tính, quyền hạn, tính toàn vẹn và mức độ nhạy cảm của dữ liệu** phải được đánh giá lại.

Thông tin trace chỉ trả lời câu hỏi: **“Tác vụ nào có liên hệ về mặt kỹ thuật?”** Nó không chứng minh được **“Ai được quyền thực hiện tác vụ này?”**. Một client có thể tự tạo `trace_id` hợp lệ; việc hai request có cùng `trace_id` không chứng minh cùng người dùng, cùng tenant hoặc cùng mức quyền.

| Thành phần | Mục đích hợp lệ | Không được suy ra |
| --- | --- | --- |
| `trace_id` | Liên kết sự kiện và span phục vụ chẩn đoán | Danh tính, quyền truy cập, sự sở hữu dữ liệu |
| `span_id` và parent | Biểu diễn quan hệ nhân quả trong luồng xử lý | Quan hệ tin cậy hoặc ủy quyền |
| `trace-flags` (ví dụ sampled) | Gợi ý trạng thái thu thập trace | Quyền buộc hệ thống lưu toàn bộ trace |
| `tracestate` | Ngữ cảnh tracing riêng của vendor/hệ thống | Cấu hình an toàn, quyền hoặc thông tin đáng tin cậy |
| `baggage` | Ngữ cảnh tùy chọn truyền giữa dịch vụ | Nguồn xác thực cho `tenant_id`, `role`, `user_id` |
| `request_id` nội bộ | Tra cứu yêu cầu trong vận hành và hỗ trợ | Bằng chứng xác thực danh tính nếu đứng một mình |

Nguyên tắc thiết kế: **khả năng liên kết để quan sát không làm tăng độ tin cậy của dữ liệu**. Nếu hệ thống dùng `baggage: role=admin` hoặc `trace_id` để cấp quyền, đó là lỗi thiết kế bảo mật, kể cả khi telemetry hoạt động chính xác.

## 2. Vẽ ranh giới trước khi quyết định nối trace

Xét kiến trúc minh họa:

```mermaid
flowchart LR
    C["Client không tin cậy"] -->|HTTP + trace headers| G["API Gateway"]
    subgraph S1["Miền dịch vụ do tổ chức kiểm soát"]
      G -->|Danh tính đã kiểm chứng| A["Order Service"]
      A -->|mTLS + trace nội bộ| P["Payment Adapter"]
      A -->|Message có context được chọn lọc| Q["Broker"]
      Q --> W["Fulfillment Worker"]
    end
    P -->|Yêu cầu ra ngoài| X["Payment Provider"]
    W -->|Telemetry an toàn| O["Collector"]
    A -->|Telemetry an toàn| O
    P -->|Telemetry an toàn| O
    G -->|Telemetry an toàn| O
```

Trong ví dụ này có ít nhất bốn quyết định về tin cậy:

1. **Client → Gateway:** mọi trace header do client gửi phải được xem là dữ liệu do phía ngoài kiểm soát; gateway xác thực client bằng cơ chế chuyên dụng, độc lập với tracing.
2. **Gateway → service nội bộ:** chỉ truyền metadata trace từ ngữ cảnh đã được gateway tạo/chuẩn hóa; danh tính nghiệp vụ được xác minh và phân quyền tại các thành phần có trách nhiệm.
3. **Producer → broker → consumer:** producer của thông điệp và người tiêu thụ có thể khác thời điểm, quyền và miền tin cậy; trace context trong message metadata vẫn là đầu vào cần kiểm tra.
4. **Payment Adapter → provider bên ngoài:** việc mang toàn bộ ngữ cảnh nội bộ ra ngoài có thể làm lộ tên service, định danh tenant, mã lỗi hoặc dấu vết nghiệp vụ; phải có chính sách xuất dữ liệu riêng.

**Một kết nối mạng “nội bộ” không tự động tạo thành một miền tin cậy.** Ví dụ service do nhóm khác vận hành, tác vụ do tenant kiểm soát, môi trường staging và cluster production có thể cần những ranh giới khác nhau. Hãy mô tả cụ thể tác nhân nào có thể đặt header, chỉnh message, đọc trace và điều khiển sampling.

## 3. Dữ liệu nào đi qua ranh giới?

### 3.1. Trace Context có định dạng hợp lệ nhưng chưa chắc đáng tin

Theo mô hình W3C Trace Context, HTTP có thể mang:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate: vendor=opaque-value
```

Với `traceparent` phiên bản `00`, các trường là **version–trace-id–parent-id–trace-flags**. `trace-id` gồm 32 ký tự hexadecimal, `parent-id` gồm 16 ký tự hexadecimal; ID toàn số 0 là không hợp lệ. Bit `sampled` nằm trong `trace-flags` và không phải một yêu cầu bắt buộc đối với hệ thống nhận.

Ứng dụng có thể nhận một header **đúng cú pháp** nhưng vẫn **không đáng tin về nguồn gốc**. Chẳng hạn, kẻ tấn công gửi 10.000 request có chung `trace_id` để làm nhiễu quan hệ trong trace UI, hoặc gửi `sampled=1` liên tục để tăng lượng telemetry. Vì thế, kiểm tra định dạng chỉ là lớp đầu tiên.

### 3.2. Phân loại dữ liệu và chính sách

| Dữ liệu | Nguồn có thể đến từ bên ngoài | Chính sách khuyến nghị tại ingress công khai |
| --- | --- | --- |
| `traceparent` | Client, SDK trình duyệt, proxy bên ngoài | Giới hạn kích thước, kiểm tra cú pháp; tiếp tục hoặc tạo root mới theo chính sách đã định |
| `tracestate` | SDK/vendor khác, client | Chỉ nhận khóa được phép; bỏ các mục không rõ nguồn, giới hạn tổng kích thước |
| `baggage` | Client và mọi hop trước đó | Mặc định bỏ tại ranh giới công khai; chỉ cho phép trường cụ thể sau khi đánh giá riêng |
| `x-request-id` do client cung cấp | Client, proxy trung gian | Không dùng làm ID nội bộ có thẩm quyền; có thể lưu bản đã kiểm tra như external correlation |
| `Authorization`, cookie | Client | Chuyển cho cơ chế auth; tuyệt đối không ghi nguyên văn vào span/log |
| `tenant_id`, `role` trong header tùy biến | Client hoặc proxy | Không dùng để phân quyền; tái tạo từ thông tin định danh đã xác minh và chính sách của server |

**Dữ liệu nhạy cảm thường bị đưa vào span một cách vô tình.** Ví dụ: URL có query token, HTTP body chứa số thẻ, mã phiên trong cookie, email trong tên span, khóa API trong exception message, tên bảng hoặc câu truy vấn chứa dữ liệu khách hàng. Bề mặt lộ dữ liệu xuất hiện ở cả SDK, agent, collector, storage, dashboard, export và công cụ hỗ trợ.

### 3.3. Ba lựa chọn hợp lệ khi đi qua một boundary

| Chiến lược | Khi phù hợp | Điều phải kiểm soát |
| --- | --- | --- |
| **Continue trace**: nhận remote parent | Hai hệ thống có quan hệ tracing được thỏa thuận, mức tin cậy và chính sách dữ liệu tương thích | Validate context, hạn chế `tracestate`/`baggage`, không tin sampled flag hoặc identity, chống lạm dụng |
| **Start new root**: tạo trace nội bộ mới | Ingress Internet, qua tenant/đơn vị không tin cậy, luồng cần tách biệt dữ liệu | Sinh ID ngẫu nhiên đủ mạnh; giữ correlation tối thiểu để hỗ trợ sự cố |
| **Start new root + span link**: trace mới có liên kết | Event bất đồng bộ, fan-out hoặc cần lưu quan hệ với trace từ miền khác mà không kế thừa parent | Link chỉ dùng để quan sát; đối tượng linked context phải được kiểm tra và không chứa dữ liệu vượt quyền |

Không có quy tắc tuyệt đối rằng mọi ranh giới đều phải cắt trace hoặc mọi dịch vụ đều phải tiếp tục trace. **Quyết định nằm ở trust model và chính sách chia sẻ dữ liệu.** Ví dụ, gateway có thể dùng trace nội bộ mới nhưng vẫn lưu một external correlation ID đã giới hạn kích thước để nhân viên hỗ trợ tìm đúng yêu cầu, mà không cho ID từ client chi phối cấu trúc trace nội bộ.

## 4. Threat modeling cho trace qua trust boundary

Đặt câu hỏi theo ba nhóm: **ai kiểm soát context được gửi vào**, **context gây ảnh hưởng gì khi được xử lý**, và **ai có thể xem kết quả telemetry**.

| Nguy cơ | Kịch bản cụ thể | Hậu quả | Kiểm soát thiết kế |
| --- | --- | --- | --- |
| Giả mạo quan hệ trace | Attacker tự đặt `traceparent` trùng với request của người khác | Trace bị nối nhầm, điều tra sự cố sai, có thể làm lộ quan hệ nghiệp vụ nếu dashboard yếu | Tách root tại ingress công khai; bảo vệ quyền tìm kiếm trace; provenance rõ ràng |
| Nâng quyền bằng baggage | Service lấy `tenant_id` hoặc `role` từ `baggage` để xử lý giao dịch | Truy cập chéo tenant, bỏ qua xác thực | Tenant/role chỉ lấy từ nguồn đã xác minh, bỏ baggage không cho phép |
| Tăng tải telemetry | Attacker ép `sampled=1`, gửi header lặp hoặc thuộc tính dài | Tăng CPU, bộ nhớ, phí lưu trữ, nghẽn collector | Sampling do server quyết định, giới hạn kích thước, rate limit và quota |
| Lộ dữ liệu qua attributes | Auto-instrumentation thu query string, token hoặc body | Bí mật xuất hiện tại collector/dashboard/vendor | Allowlist thuộc tính, chuẩn hóa route, masking tại SDK/collector, hạn chế exporter |
| Log/trace injection | Kẻ tấn công chèn ký tự điều khiển hoặc payload vào field được ghi lại | Dashboard gây hiểu nhầm; phá cấu trúc log; truy vấn bị nhiễu | Structured logging, encoding, không đưa chuỗi không tin cậy vào span name |
| Nhiễm bẩn tenant | Tracing backend cho tìm trace chỉ bằng ID đoán/biết được | Người dùng tenant A truy cập span tenant B | Kiểm soát quyền theo tổ chức/tenant tại backend, filter phía server và audit truy cập |
| Rò rỉ sang đối tác | Adapter truyền `tracestate`, `baggage` và tên service nội bộ ra Internet | Lộ topology và dữ liệu nghiệp vụ | Egress policy, chỉ truyền trường đã duyệt hoặc tạo context riêng |
| Đứt hoặc sai correlation | Gateway bỏ context mà không tạo internal ID ổn định | Khó điều tra incident và truy vết yêu cầu | Sinh request ID nội bộ, liên kết log–metric–trace an toàn, kiểm thử luồng lỗi |

**Ranh giới an ninh ở storage cũng quan trọng như ở ingress.** Một trace có thể chứa dữ liệu từ nhiều tenant trong hệ thống đa thuê; `trace_id` không phải căn cứ đủ để cấp quyền truy xuất. Dashboard cần hạn chế quyền theo tenant hoặc phạm vi dữ liệu được phép xem, kể cả khi người dùng biết chính xác trace ID.

## 5. Quy trình xử lý tại ingress: mặc định an toàn

Thiết kế gateway/API service theo trình tự sau:

1. **Phân loại caller và ranh giới.** Xác định request đến từ Internet, đối tác có hợp đồng, mesh nội bộ đã chứng thực, hay queue/event. Chính sách phải được cấu hình theo nguồn và endpoint, không suy từ sự tồn tại của header trace.
2. **Giới hạn tài nguyên trước khi parse.** Đặt giới hạn header chung, số lượng/độ dài trường và cách xử lý header bị lặp. Với `traceparent` phiên bản `00`, chỉ chấp nhận định dạng hợp lệ và hai ID khác 0; header lạ/không hỗ trợ thì bỏ context, không cố đoán lại.
3. **Áp dụng chính sách propagation.** Với ingress công khai, một baseline an toàn là bắt đầu root span nội bộ mới, xóa `baggage` bên ngoài và không kế thừa `tracestate` không được phép. Với peer đáng tin cậy, tiếp tục remote parent chỉ khi được thỏa thuận.
4. **Tạo correlation ID nội bộ.** Sinh ID ngẫu nhiên khó đoán; nếu cần giữ external ID phục vụ hỗ trợ, lưu thành trường riêng có nhãn nguồn gốc, giới hạn độ dài và không dùng để cấp quyền.
5. **Xác thực và phân quyền độc lập.** JWT, phiên, mTLS, API key hoặc cơ chế tương ứng phải được kiểm tra theo policy; gắn `tenant_id`/`actor_type` vào context nội bộ sau bước xác minh. Không dùng trace headers để quyết định này.
6. **Ghi telemetry có chọn lọc.** Dùng template route (ví dụ `/orders/{orderId}`), trạng thái HTTP, mã lỗi dạng phân loại, thời gian xử lý và định danh nội bộ được cho phép. Không log raw headers, body, thông tin bí mật hoặc định danh nhạy cảm theo mặc định.
7. **Quyết định sampling và giới hạn chi phí từ phía server.** Hệ thống có thể dùng head-based/tail-based sampling, quota theo tuyến/tenant đã xác minh và cơ chế ưu tiên trace sự cố; hint từ caller chỉ là dữ liệu đầu vào chưa tin cậy.

Nếu header trace không hợp lệ, hành vi thường phù hợp là **bỏ context đó, tạo trace nội bộ mới và tiếp tục xử lý request theo luật nghiệp vụ**. Có thể phát một security metric hoặc log tổng hợp đã giới hạn tần suất. Không biến header observability thành điều kiện khiến một API vốn hợp lệ bị lỗi hàng loạt, trừ khi đây là yêu cầu giao thức đã xác định rõ.

### 5.1. Pseudocode triển khai chính sách

Đây là pseudocode mô tả thứ tự bảo mật, **không phải API thực thi của một SDK cụ thể**:

```text
function handlePublicRequest(request):
    # Giới hạn tổng kích thước header ở reverse proxy trước bước này.
    requestId = newCryptographicallyRandomId()
    imported = parseTraceparentV00Strictly(request.header["traceparent"])

    # Internet là một trust boundary: tách trace nội bộ.
    span = tracer.startNewRootSpan("HTTP " + routeTemplate(request.path))
    span.set("request.id", requestId)
    span.set("http.route", routeTemplate(request.path))
    span.set("request.source_class", "public")
    # Không chép raw traceparent/tracestate/baggage vào span.

    if imported.isMalformed:
        metrics.incrementBounded("trace_context_rejected", reason="invalid")

    auth = authenticateUsingVerifiedCredentials(request)
    if not auth.success:
        span.set("auth.outcome", "denied")
        return httpResponse(auth.status)  # 401 hoặc 403 theo đúng auth policy

    authorize(auth.principal, request.action, request.resource)
    businessContext = {
        requestId: requestId,
        principal: auth.principal,
        tenant: verifiedTenantFor(auth.principal, request),
        internalTraceContext: span.context
    }

    result = invokeBusinessLogic(businessContext)
    # Chỉ inject trace context nội bộ qua hop được phép.
    # Không đưa principal/token/tenant vào baggage tùy tiện.
    return httpResponse(result)
```

Ở đây, nguồn `tenant` được tái kiểm tra bằng chính sách của server. Kể cả khi caller truyền `baggage: tenant=another-tenant`, xử lý nghiệp vụ không thay đổi. Nếu chọn chiến lược tiếp tục trace với đối tác tin cậy, thay bước tạo root bằng một hàm policy nhận **remote parent đã xác minh cú pháp** và chỉ giữ các trường trace được cho phép.

### 5.2. Hai luồng điển hình

**Luồng A — Browser → API Gateway → nội bộ:** browser gửi trace ID bất kỳ; gateway sinh trace nội bộ mới và `request_id` mới; `Order Service` và `Inventory Service` nhận context nội bộ từ gateway/service có xác thực kênh; log cùng request ID nhưng không ghi token. Khi browser cần liên hệ hỗ trợ, trả về `request_id` dạng opaque theo policy, không buộc lộ toàn bộ trace ID nội bộ.

**Luồng B — Service → đối tác thanh toán:** payment adapter tạo context cho cuộc gọi đi theo chính sách hợp đồng. Nếu đối tác không cần distributed tracing, không gửi `tracestate`, `baggage` hoặc trace ID của hệ thống nội bộ. Nếu cả hai bên cần correlation, dùng định danh tương quan riêng và giới hạn dữ liệu. Thông tin nhận lại từ đối tác không tự động được tin cho truy vấn trace hoặc phân quyền nội bộ.

## 6. Propagation an toàn bên trong và ra ngoài

### 6.1. Trong miền dịch vụ đã xác thực

Một vùng vận hành do tổ chức kiểm soát có thể tiếp tục trace qua HTTP/gRPC bằng propagator chuẩn, nhưng vẫn cần:

- **Chứng thực dịch vụ và đường truyền** như mTLS, workload identity và chính sách mạng; `traceparent` chỉ chuyên chở liên kết trace, không thay thế mTLS hay auth token.
- **Giới hạn tập dữ liệu**: chỉ propagate `traceparent` và `tracestate` cần thiết; dùng `baggage` theo allowlist nếu thật sự có use case, với giới hạn độ dài và thời gian tồn tại.
- **Phân biệt telemetry context với security context**: quyền của user/service được quyết định bằng token có xác thực, audience phù hợp, hạn sử dụng và chính sách tài nguyên, không bằng span attributes.
- **Xác định hop có chủ đích**: retry, proxy, service mesh và batch job có thể tạo span khác nhau; không để span name và labels lấy nguyên văn từ input gây cardinality cao.

Ví dụ, `tenant_id` nếu cần để phân tách telemetry nên được gắn ở nguồn đã xác minh và kiểm soát quyền truy vấn ở backend. **Không coi việc `tenant_id` có trên một span là bằng chứng để cho phép truy cập dữ liệu nghiệp vụ.**

### 6.2. Qua hàng đợi và công việc bất đồng bộ

Event có thể được xử lý sau vài phút, được retry, bị fan-out đến nhiều consumer, hoặc được replay bởi một tenant khác. Quan hệ **parent–child** không phải lúc nào diễn đạt chính xác tác vụ.

- Với công việc đơn giản có thỏa thuận cùng miền tin cậy, consumer có thể extract `traceparent` từ metadata đã kiểm tra và tiếp tục trace.
- Với batch/fan-out, span xử lý có thể tạo **span links** đến một hoặc nhiều producer spans, tránh biểu diễn sai thành một cây có một cha duy nhất.
- Với topic public/shared, consumer có thể tạo root trace mới và ghi correlation ID đã được kiểm tra; metadata từ producer không được gán thành identity.
- Khi message bị retry hoặc chuyển dead-letter queue, lưu `message_id` nội bộ, `attempt` hữu hạn và mã nguyên nhân; không lấy toàn bộ payload nhạy cảm làm event/attribute.

Lớp broker còn cần ACL theo producer/consumer, xác thực workload và bảo vệ message; context quan sát không thay thế bất kỳ kiểm soát nào trong số đó.

### 6.3. Qua API của đối tác và observability vendor

Mỗi outbound connector nên có **egress contract**: những trường nào được gửi, mục đích, thời gian giữ, và chủ thể nhận. Nếu không có nhu cầu truy vết xuyên tổ chức, mặc định bỏ trace context không cần thiết và dữ liệu nhạy cảm. Nếu có thỏa thuận nối trace, chỉ chia sẻ ID ngẫu nhiên và metadata đã duyệt, giữ quyền sampling tại mỗi bên.

Đối với exporter gửi telemetry đến vendor, kiểm tra phân vùng môi trường, TLS, thông tin xác thực exporter, quyền ghi, cấu hình retention và nơi dữ liệu được xử lý. Giảm dữ liệu **trước khi** rời tiến trình hoặc collector nội bộ; chỉ che trong giao diện dashboard là chưa đủ.

## 7. Thiết kế collector, storage và dashboard theo nguyên tắc đặc quyền tối thiểu

Hệ thống tracing bao gồm nhiều ranh giới riêng: ứng dụng → collector → pipeline → storage → người đọc/API. Một thiết kế an toàn cần kiểm soát tại từng điểm.

| Thành phần | Quy tắc kỹ thuật | Lý do |
| --- | --- | --- |
| SDK/instrumentation | Allowlist attribute, chuẩn hóa route, không thu body/header nhạy cảm; giới hạn số event và attribute mỗi span | Thu ít dữ liệu ngay tại nguồn, giảm chi phí và rủi ro rò rỉ |
| Gateway/collector | Receiver có xác thực; lọc trường, giới hạn payload, sampling/quotas, tách pipeline theo môi trường hoặc tenant nếu cần | Chặn lạm dụng và tránh chuyển dữ liệu vượt phạm vi |
| Exporter | TLS, credentials riêng, định tuyến tới endpoint cho phép; không dùng account đọc/ghi toàn quyền | Hạn chế đường đi của dữ liệu và ảnh hưởng khi khóa bị lộ |
| Trace storage | Mã hóa, thời hạn lưu hợp lý, xóa theo chính sách, cô lập dữ liệu nhạy cảm | Traces có thể tiết lộ luồng nghiệp vụ và định danh |
| Query API/dashboard | RBAC/ABAC, giới hạn truy vấn theo tenant/phạm vi; audit ai tra cứu/export; rate limit tìm kiếm | Biết trace ID không có nghĩa được xem trace |
| Alerting | Chỉ đưa dữ liệu tối thiểu vào thông báo; cắt bớt stack trace và thuộc tính nhạy cảm | Tránh rò rỉ qua chat, email và hệ thống thông báo |

**Defense in depth:** một bước masking có thể thất bại vì dữ liệu xuất hiện dưới tên field khác. Cần phối hợp giới hạn tại SDK, xử lý ở collector, giới hạn tại storage, phân quyền query và kiểm thử payload nhạy cảm. Tuy nhiên, collector không thể bảo đảm xóa bí mật đã ghi ra log hay exporter khác ở ứng dụng.

**Cardinality:** tên span như `GET /orders/123456` tạo vô số giá trị; hãy dùng `GET /orders/{orderId}`. Tránh đưa email, token, URL đầy đủ hoặc mã giao dịch vào metric labels. Với truy vết một sự cố cụ thể, lưu ID nội bộ theo policy trên span được bảo vệ quyền đọc; không biến ID có cardinality cao thành nhãn metric tổng hợp.

## 8. Resilience: tracing lỗi thì hệ thống xử lý ra sao?

Tracing là một dependency vận hành và có thể gặp lỗi. Phải quyết định trước hành vi khi collector mất kết nối, queue telemetry đầy, sampling quá mức hoặc exporter bị chặn.

**Với telemetry chẩn đoán thông thường**, một lựa chọn phổ biến là:

1. Giới hạn buffer, thời gian chờ và số lần retry; không để thread xử lý request bị khóa vô hạn vì exporter.
2. Khi vượt budget, giảm/bỏ telemetry theo chính sách và tăng counter cho số span bị drop; không tự động ghi hàng loạt thông tin nhạy cảm ra file tạm.
3. Duy trì xác thực, phân quyền và xử lý lỗi nghiệp vụ như bình thường. Việc tracing tắt không được khiến service bỏ qua kiểm soát truy cập.
4. Dùng metric/health signal độc lập để phát hiện collector lỗi, tỉ lệ drop cao hoặc thay đổi đột ngột trong sampling.

**Với audit bảo mật bắt buộc theo quy định nghiệp vụ**, cần thiết kế riêng yêu cầu về tính toàn vẹn, bền vững và chính sách khi audit không thể ghi. Có giao dịch nhạy cảm buộc phải từ chối khi không ghi được audit; đây phải là quyết định rủi ro và yêu cầu nghiệp vụ rõ ràng. **Trace chẩn đoán không tự động đáp ứng chuẩn audit** chỉ vì nó ghi lại nhiều span.

Nguyên tắc **fail securely** ở đây có hai mặt: hệ thống không mở quyền khi tracing lỗi, đồng thời không để một header telemetry độc hại tạo thành điểm nghẽn hoặc đường vòng vô tình làm suy yếu API.

## 9. Kiểm thử chính sách tại trust boundary

Một bộ test nhỏ nhưng đúng trọng tâm nên có các trường hợp sau:

| Kiểm thử | Input hoặc thao tác | Kết quả mong đợi |
| --- | --- | --- |
| Header sai | `traceparent` thiếu field, ID toàn số 0, chuỗi quá dài hoặc field trùng | Bỏ context không hợp lệ; trace nội bộ vẫn được tạo; auth vẫn áp dụng |
| Context do attacker điều khiển | Hai client gửi cùng `trace_id` và `sampled=1` | Không hợp nhất vô điều kiện hai trace nội bộ; budget sampling vẫn được tôn trọng |
| Giả mạo tenant | `baggage` chứa `tenant_id=tenant-B` trong request của tenant A | Identity/authorization vẫn theo nguồn đã xác minh; không đọc dữ liệu tenant B |
| Lộ bí mật | Token trong query, `Authorization`, cookie, body và exception | Trace, collector export và dashboard không chứa dữ liệu bí mật ở mọi đường thu thập được cấu hình |
| Truy vấn chéo tenant | Người dùng tenant A biết trace ID của tenant B | API/dashboard từ chối truy cập hoặc không trả dữ liệu tenant B |
| Egress | Gọi API đối tác với trace context nội bộ | Header ra ngoài chỉ có trường được hợp đồng cho phép; không gửi baggage nhạy cảm |
| Replay và fan-out | Replay event cũ, một event sinh nhiều job | Context được kiểm tra; quan hệ span/link đúng; không cấp quyền dựa trên message metadata |
| Telemetry quá tải | Collector tắt, exporter chậm, request tăng đột biến | Latency nghiệp vụ nằm trong ngưỡng thiết kế; có số đo span drop; không mở rộng đặc quyền |

### 9.1. Một tình huống đánh giá kiến trúc

Một nền tảng SaaS có các service `API Gateway → Account → Billing`. Nhóm triển khai muốn browser truyền `traceparent` và `baggage: tenant_id` đến gateway, sau đó tất cả service dùng lại dữ liệu này. Nhân viên hỗ trợ có thể tìm trace bằng một ID gửi từ trình duyệt.

**Câu hỏi phân tích:**

1. Browser có được chọn `tenant_id` cho bản ghi billing không? Tại sao?
2. Nên tiếp tục parent từ trình duyệt hay tạo root mới tại gateway? Trường hợp nào khiến lựa chọn khác đi?
3. Nếu nhân viên hỗ trợ biết ID trace do người dùng gửi, cần kiểm tra gì trước khi hiển thị span?
4. Để vẫn chẩn đoán được lỗi, hệ thống có thể liên kết những thông tin tối thiểu nào?

**Gợi ý đáp án:**

1. Không. `tenant_id` dùng cho dữ liệu nghiệp vụ phải được xác minh bằng danh tính được auth và chính sách truy cập tài nguyên; baggage chỉ là thông tin truyền tiếp không đáng tin cậy.
2. Baseline an toàn là tạo root nội bộ mới tại ingress công khai. Chỉ tiếp tục trace ngoài khi có trust model, thỏa thuận chia sẻ dữ liệu, chuẩn hóa header và kiểm soát sampling rõ ràng.
3. Kiểm soát RBAC/ABAC, phạm vi tenant được phép hỗ trợ, mục đích truy cập và audit truy vấn. Trace ID không phải credential.
4. `request_id` nội bộ và một external correlation ID có giới hạn nếu cần; cùng các thuộc tính an toàn như route template, status class, thời gian, tên dịch vụ và mã lỗi phân loại. Chỉ liên kết external context theo chính sách.

## 10. Checklist review thiết kế trước khi triển khai

Đối với mỗi ranh giới (`client→gateway`, `service→service`, `queue→consumer`, `service→third-party`, `collector→storage`), reviewer nên yêu cầu bằng chứng cụ thể cho các câu hỏi:

- **Nguồn và quyền:** ai đặt được context? hop nào có xác thực? có thành phần nào dùng trace headers hoặc baggage làm nguồn identity/authorization không?
- **Propagation:** chính sách continue/root/span link nằm ở đâu? có allowlist, giới hạn kích thước và cách xử lý field bị lặp/không hợp lệ không?
- **Bảo vệ dữ liệu:** span attributes, tên span, exception, header, URL và message payload đã được phân loại và lọc ở đâu? có test chống lộ token và PII không?
- **Phân tách truy cập:** tenant khác có thể nhìn cùng trace hay không? query API và exporter có quyền tối thiểu, audit và hạn lưu không?
- **Chi phí và độ bền:** điều gì xảy ra nếu attacker ép sampled flag, bắn trace ID trùng, hoặc collector ngừng hoạt động? budget/quota/drop metric được đo ra sao?
- **Egress và đối tác:** field nào rời tổ chức, theo hợp đồng nào, kiểm soát tại adapter và collector nào?

Tiêu chí chấp nhận thực tế là **bằng chứng kiểm thử**: request bị giả mạo không nâng quyền hoặc truy cập nhầm tenant; payload chứa token không xuất hiện trong trace export; collector mất kết nối không làm hỏng chính sách xác thực; telemetry vẫn đủ để nối chuỗi sự kiện được phép điều tra.

## 11. Những điều cần ghi nhớ

**Trace xuyên qua trust boundary là quyết định kiến trúc bảo mật, không chỉ là bật tính năng propagation của SDK.** Mỗi ranh giới cần chính sách rõ cho input, context được phép truyền, dữ liệu được thu, quyền được xem và hành vi khi telemetry hỏng.

Trong thiết kế an toàn:

- **Đặc quyền tối thiểu:** chỉ truyền và lưu metadata cần thiết; truy cập trace phải qua phân quyền.
- **Mặc định an toàn:** không tin trace/baggage do caller điều khiển; khởi tạo context nội bộ khi nguồn không đáng tin.
- **Phòng vệ chiều sâu:** kiểm soát tại gateway, instrumentation, collector, exporter, storage và query API.
- **Giảm bề mặt tấn công:** giới hạn header, thuộc tính, sampling và dữ liệu xuất khỏi tổ chức.
- **Xử lý lỗi theo hướng bảo vệ hệ thống:** tracing thất bại không làm auth yếu đi, không làm pipeline telemetry trở thành điểm nghẽn không giới hạn.

Khi các nguyên tắc này được giữ nhất quán, distributed tracing giúp điều tra luồng xử lý qua nhiều dịch vụ mà không làm mờ ranh giới danh tính, quyền và dữ liệu.
