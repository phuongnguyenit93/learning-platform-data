# Theo dõi request qua nhiều dịch vụ bằng định danh tương quan

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt **request ID**, **correlation ID**, **trace ID**, **span ID**, **event/message ID** và **business operation ID**; chọn đúng loại định danh cho câu hỏi chẩn đoán.
- Giải thích cách truyền **trace context** và định danh tương quan qua HTTP/gRPC, lời gọi đồng bộ, hàng đợi bất đồng bộ, tác vụ nền và callback/webhook từ bên thứ ba.
- Thiết kế log có cấu trúc, spans và metadata message để truy vết một **hành trình người dùng** qua nhiều dịch vụ mà không lẫn request kỹ thuật với giao dịch nghiệp vụ.
- Điều tra các tình huống **đứt trace, retry, fan-out, message xử lý lại, thời gian lệch và sampling**, đồng thời đánh giá chất lượng bằng chứng và an toàn dữ liệu.
- Áp dụng kết quả truy vết trong Incident Command: nhận diện phạm vi và bước lỗi, đề xuất giảm thiểu an toàn, truyền thông đúng mức chắc chắn, xác nhận khôi phục và cải tiến runbook/postmortem không đổ lỗi.

## 1. Vì sao một request không còn nằm trong một log?

Trong kiến trúc nhiều dịch vụ, thao tác “thanh toán đơn hàng” có thể đi qua API gateway, checkout API, inventory, payment adapter, cơ sở dữ liệu, message broker, worker và webhook của nhà cung cấp thanh toán. Mỗi thành phần có log riêng, nhiều nơi chạy song song, có retry, và có bước chỉ hoàn thành **sau** khi HTTP ban đầu đã phản hồi.

Ví dụ, người dùng nhận HTTP `202 Accepted` từ `POST /checkout`, nhưng đơn hàng vẫn ở trạng thái `PENDING`. Chỉ xem log của gateway và checkout API có thể dẫn đến kết luận sai rằng hành trình đã thành công. Cần có cách nối dấu vết giữa các sự kiện không cùng process, thậm chí **không cùng distributed trace**.

Trong phạm vi **DEVOPS_INCIDENT_MANAGEMENT**, định danh tương quan giúp trả lời:

1. **Ai/nhóm nào đang chịu tác động?** Xác định hành trình lỗi và mức độ nghiêm trọng bằng chỉ số nghiệp vụ, không chỉ 5xx.
2. **Yêu cầu đã đi qua đâu?** Service/hop nào nhận, trả lời, phát message, xử lý lại hay chuyển lỗi sang DLQ?
3. **Bước nào chậm hoặc thất bại?** Nhận diện khoảng chờ tại downstream, hàng đợi, kết nối, timeout, retry và trạng thái cuối.
4. **Điều gì đã xảy ra trước/sau thay đổi?** Đối chiếu version, timestamp, cấu hình và một request khỏe tương đương.
5. **Đã phục hồi thật chưa?** Theo dõi đến kết quả nghiệp vụ và giao dịch tồn, không dừng tại HTTP response.

> **Nguyên tắc:** Một ID không tự tạo ra quan hệ nhân quả. Nó chỉ là *khóa nối dữ liệu*; để kết luận vẫn phải đọc timestamp, trạng thái, các cạnh phụ thuộc và bằng chứng đo được.

## 2. Các loại định danh thường bị nhầm lẫn

| Định danh | Phạm vi thường dùng | Câu hỏi trả lời tốt | Lưu ý |
| --- | --- | --- | --- |
| **Request ID** | Một yêu cầu HTTP/gRPC tới một ranh giới | “Yêu cầu này được gateway/API xử lý thế nào?” | Có thể đổi theo từng hop hoặc retry; phải quy định ai sinh, ai giữ và ai ghi log. |
| **Correlation ID** | Một *logical operation* hoặc hành trình cần liên kết | “Những log/event/trace nào cùng thuộc một lần checkout?” | Được mang qua ranh giới bất đồng bộ; không mặc nhiên là trace ID hay khóa duy nhất cho nghiệp vụ. |
| **Trace ID** | Một distributed trace gồm nhiều span | “Một lần thực thi phân tán diễn ra qua các dịch vụ ra sao?” | Webhook, job nền hoặc tác vụ lâu có thể tạo trace mới; một hành trình có thể có nhiều trace ID. |
| **Span ID** | Một thao tác trong trace | “Đây là đoạn nào của đường thực thi?” | Cần trace ID để phân biệt đầy đủ; không dùng span ID như định danh giao dịch. |
| **Event ID / Message ID** | Một sự kiện hoặc bản tin trong broker | “Thông điệp nào được publish/consume/retry/DLQ?” | Message ID do broker cấp có thể đổi khi republish; nên có event ID ứng dụng ổn định nếu cần dedup. |
| **Business operation ID** | Đơn hàng, checkout attempt, payment intent hoặc workflow đã lưu | “Giao dịch nào cần đối soát trạng thái cuối?” | Có quy tắc nghiệp vụ, quyền truy cập và vòng đời riêng; phải bảo vệ dữ liệu. |
| **Idempotency key** | Một yêu cầu nghiệp vụ cần chống thực hiện lặp | “Retry thao tác này có được coi là cùng một hành động không?” | **Không đồng nghĩa** correlation ID; cần ngữ nghĩa, scope, TTL và nơi lưu kết quả riêng. |
| **Incident ID** | Một ca ứng cứu vận hành | “Sự cố nào liên quan các bằng chứng này?” | Dùng cho timeline, quyết định và postmortem; không thay định danh của request. |

Có hệ thống chọn cùng một giá trị làm request ID và correlation ID ở điểm vào. Điều này có thể hợp lý cho request đơn giản nhưng phải **ghi rõ quy ước**, vì khi một workflow kéo dài qua nhiều request, callback và message thì phạm vi của hai loại ID không còn giống nhau.

### 2.1. Trace ID và correlation ID có quan hệ như thế nào?

Một trace ID xác định một **cây hoặc đồ thị spans** theo mô hình tracing; spans có liên kết cha–con và có thể có **span links** đến ngữ cảnh khác. Trace context thích hợp với một đường thực thi được instrument. Correlation ID ổn định qua nhiều sự kiện của **một thao tác logic**, kể cả khi chúng bắt đầu bằng các trace độc lập.

Ví dụ:

```text
correlation_id = "c_6d92a4..."     [một lần checkout logic]
  ├─ trace_id = T1                  [HTTP POST /checkout và lời gọi đồng bộ]
  │    ├─ span: gateway ingress
  │    ├─ span: checkout handler
  │    └─ span: payment-adapter call
  ├─ trace_id = T2                  [webhook thanh toán đến từ bên ngoài]
  │    ├─ span: webhook ingress
  │    └─ span: publish payment.authorized
  └─ trace_id = T3                  [worker xử lý message bất đồng bộ]
       ├─ span: consume payment.authorized
       └─ span: update order state
```

Đây là **một mô hình khả dĩ**, không phải yêu cầu mọi hệ thống phải tạo ba trace. Nếu tracing context được truyền qua broker và thư viện instrument dùng parent phù hợp, consumer có thể thuộc cùng trace; nếu xử lý trễ hoặc batch nhiều message, hệ thống có thể tạo trace mới với **span link**. Điều quan trọng là giữ được liên hệ nghiệp vụ mà không ép mọi công việc nền thành một trace dài vô hạn.

### 2.2. Định danh không phải bằng chứng quyền truy cập

Được biết `correlation_id` hoặc `order_id` **không trao quyền** xem thông tin đơn hàng, nhận lại kết quả thanh toán hay thay đổi trạng thái. Mọi endpoint và công cụ truy vấn phải dùng xác thực, phân quyền và kiểm soát truy cập riêng.

Không đặt email, số điện thoại, token, số thẻ thanh toán hoặc định danh cá nhân trực tiếp trong correlation ID. Dùng giá trị opaque, khó đoán, không tiết lộ dữ liệu; có quy định độ dài, ký tự, thời hạn lưu và mức độ hiển thị. Nếu định danh được nhận từ client/bên thứ ba, phải kiểm tra hoặc thay thế tại ranh giới tin cậy, tránh log injection, spoofing và giá trị quá dài. **Các request/correlation/event ID trong ví dụ được rút gọn cho dễ đọc**, không đại diện mức entropy cần dùng ở production; khi triển khai thực tế phải chọn cơ chế sinh ID đủ ngẫu nhiên và tránh tái sử dụng trong phạm vi đã quy định.

## 3. Quan sát một hành trình nhiều dịch vụ

### 3.1. Luồng đồng bộ và bất đồng bộ

Sơ đồ giả định dưới đây minh họa checkout có cả lời gọi HTTP và xử lý sau phản hồi. Các service/payment provider chỉ là ví dụ đào tạo.

```mermaid
sequenceDiagram
    participant U as Client
    participant G as API Gateway
    participant C as Checkout API
    participant P as Payment Adapter
    participant DB as Order DB
    participant X as Payment Provider
    participant W as Webhook Service
    participant Q as Message Broker
    participant O as Order Worker
    U->>G: POST /checkout
    G->>C: traceparent + correlation ID
    C->>P: Tạo payment intent
    P->>X: Request tạo intent
    X-->>P: Provider reference
    P-->>C: Payment intent created
    C->>DB: Lưu order PENDING và tham chiếu payment
    C-->>U: HTTP 202 + mã tra cứu an toàn
    Note over X,W: Sau đó: callback độc lập với HTTP ban đầu
    X->>W: Payment webhook
    W->>DB: Tra provider reference -> operation ID
    W->>Q: Publish payment.authorized + correlation ID
    Q->>O: Deliver message + metadata
    O->>DB: Đổi order sang CONFIRMED
```

Ở đây **không giả định provider gửi lại correlation ID nội bộ**. Webhook phải được xác thực và kiểm tra tính toàn vẹn theo hợp đồng tích hợp; từ provider reference hợp lệ, dịch vụ truy được mapping đã lưu trước đó sang business operation và correlation ID. Mỗi callback có trace riêng, nhưng một correlation ID cho phép ghép hành trình.

Trong triển khai thực tế, thay đổi DB và publish event có thể cần **transactional outbox** hoặc cách đảm bảo nhất quán tương đương. Việc một HTTP handler đã log “publish thành công” không đủ để đảm bảo worker đã xử lý và DB đã commit trạng thái cuối.

### 3.2. Cần gắn metadata tại những điểm nào?

| Điểm trong luồng | Metadata nên có | Mục đích chẩn đoán |
| --- | --- | --- |
| Gateway ingress | Request ID, trace context, correlation ID, route, timestamp, request outcome | Điểm vào ban đầu, cohort và mã phản hồi |
| Checkout handler | Trace/span ID, correlation ID, operation reference, deployment version, kết quả từng bước | Nối tác vụ nghiệp vụ với các lời gọi phụ thuộc |
| HTTP client tới payment adapter | Trace context truyền đi, method/route logic, timeout, retry attempt | Biết hop nào chờ, lỗi nào là client timeout |
| Lưu trạng thái order | Operation reference và trạng thái trước/sau, lỗi giao dịch DB | Truy đến kết quả nghiệp vụ; không ghi thông tin thanh toán nhạy cảm |
| Broker publish | Correlation ID, event ID, event type, producer span/trace reference | Ghép một lần publish với những lần delivery |
| Broker consume | Correlation ID, event ID, delivery attempt, consumer group, lỗi và trạng thái ack/DLQ | Truy retry, message trùng hoặc không được xử lý |
| Webhook ingress | Trace riêng, provider reference đã chuẩn hóa, kết quả kiểm tra chữ ký, operation mapping | Nối callback độc lập tới checkout, tránh tin dữ liệu không xác thực |
| Order completion | Correlation ID, operation reference, kết quả cuối và completion latency | Xác nhận người dùng đạt trạng thái cần thiết |

**Khóa nối cần có ở cả hai đầu cạnh.** Nếu producer ghi `event_id` nhưng consumer chỉ ghi HTTP request ID riêng, người điều tra khó chứng minh consumer đã nhận đúng message đó. Một **metadata contract** nhỏ, ổn định và được kiểm tra bằng integration test thường hữu ích hơn việc ghi log thật nhiều nhưng thiếu khóa chung.

## 4. Truyền trace context đúng cách qua HTTP và gRPC

### 4.1. Trace context chuẩn và log correlation

Trong hệ thống dùng W3C Trace Context, header `traceparent` mang version, trace ID, parent ID và flags. Ví dụ hợp lệ về hình thức:

```http
POST /checkout HTTP/1.1
Host: api.example.test
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
x-correlation-id: c_6d92a4c7e3
```

- `4bf92f3577b34da6a3ce929d0e0e4736` là trace ID 16 byte theo dạng hex.
- `00f067aa0ba902b7` là parent ID 8 byte theo dạng hex.
- Flags `01` thường biểu thị cờ sampled trong phiên bản này; nó **không bảo đảm** mọi span của mọi dịch vụ sẽ được lưu hoặc xuất ra.
- `x-correlation-id` là **quy ước ứng dụng minh họa**, không phải header bắt buộc trong W3C Trace Context.

W3C cũng có `tracestate` cho trạng thái theo nhà cung cấp. `baggage` là một cơ chế truyền ngữ cảnh khác, nhưng **không được tự ý nhét thông tin cá nhân, token hoặc dữ liệu mật** vào baggage hay sao chép toàn bộ header không giới hạn. Các chính sách propagation phải xét ranh giới tin cậy, giới hạn kích thước và trường được phép.

Thư viện instrumentation (ví dụ OpenTelemetry) nên đảm nhiệm **extract/inject context** thay vì tự cắt chuỗi header. Ở gateway hoặc biên nhận traffic không đáng tin, cần chính sách rõ về việc **chấp nhận remote parent hay tạo trace mới**, đồng thời chuẩn hóa hoặc tự sinh correlation ID theo quy tắc nội bộ. Không lấy trace flags, correlation ID hoặc dữ liệu baggage do client gửi làm lệnh điều khiển bảo mật hay phân quyền.

### 4.2. Ghi trace ID và correlation ID cùng nhau

Log có cấu trúc minh họa:

```json
{
  "timestamp": "2026-12-01T07:02:13.410Z",
  "service": "checkout-api",
  "env": "production",
  "version": "v2.8",
  "route": "POST /checkout",
  "correlation_id": "c_6d92a4c7e3",
  "request_id": "req_81f3d2",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "02aa8437d01afab7",
  "operation": "create_checkout",
  "outcome": "accepted",
  "duration_ms": 182
}
```

Log này chứng minh handler đã phản hồi chấp nhận trong 182 ms theo instrumentation giả định; nó **không** chứng minh thanh toán hay đơn hàng hoàn tất. Đơn vị, timezone và các trường kết quả phải nhất quán giữa service. Chỉ nên ghi tham chiếu nghiệp vụ đã được kiểm soát, không ghi nội dung thanh toán nhạy cảm hoặc toàn bộ request body.

Một điểm dễ bỏ sót: khi handler tạo goroutine, thread, future, callback hoặc job mới, **context có thể mất** nếu không được truyền rõ ràng. Instrumentation cần giữ trace context và correlation ID trong execution context của tác vụ; đừng phụ thuộc vào biến global hoặc thread-local không được truyền qua boundary.

### 4.3. Pseudocode propagation qua một hop

Đoạn sau chỉ là **pseudocode** để mô tả hợp đồng; tên hàm không đại diện API cụ thể của bất kỳ thư viện nào.

```text
handle_incoming(request):
    trace_context = tracer.extract_or_start(request.headers)
    correlation_id = validate_or_generate_opaque_id(
        request.headers["x-correlation-id"]
    )
    request_id = new_request_id()

    with tracer.span("checkout.create", trace_context) as span:
        logger = structured_logger.with_fields({
            correlation_id, request_id,
            trace_id: span.trace_id,
            span_id: span.span_id
        })

        outbound_headers = {}
        tracer.inject_current_context(outbound_headers)
        outbound_headers["x-correlation-id"] = correlation_id

        response = payment_adapter.call(outbound_headers)
        logger.info("payment_intent_response", response_class=response.class)

        persist_order_and_mapping(correlation_id, response.safe_reference)
        return accepted_response(safe_public_reference)
```

Trong thực tế, thiết kế phải xử lý lỗi, timeout, atomicity của lưu dữ liệu và side effect. Không để một response/log làm lộ **idempotency key, provider token hoặc các tham chiếu bí mật**. Nếu client gửi correlation ID không đạt chính sách, thay thế bằng ID do service sinh; để truy tra nguồn có thể ghi một dấu hiệu đã chuẩn hóa, không ghi nguyên văn dữ liệu đáng ngờ.

## 5. Truyền liên kết qua message broker, job nền và callback

### 5.1. Qua queue: lưu metadata và xử lý at-least-once

Với xử lý bất đồng bộ, producer cần đặt metadata trong **message headers** hoặc event envelope có hợp đồng rõ, còn consumer cần đọc và đưa vào log/tracing context trước khi thực thi. Ví dụ event envelope minh họa:

```json
{
  "event_id": "evt_a91d82",
  "event_type": "payment.authorized",
  "schema_version": 1,
  "correlation_id": "c_6d92a4c7e3",
  "operation_ref": "op_74b2",
  "occurred_at": "2026-12-01T07:02:21.000Z",
  "payload": {
    "status": "AUTHORIZED"
  }
}
```

Tách **business payload** với **telemetry/transport metadata** khi có thể; ví dụ đưa trace context, causation ID và delivery headers vào phần header thay vì bắt domain payload phụ thuộc vào vendor tracing. Nếu hệ thống dùng CloudEvents hoặc hợp đồng event sẵn có, bám theo chuẩn của hệ thống thay vì tự thêm tùy tiện các trường.

Trong hệ thống **at-least-once delivery**, một event có thể được giao nhiều lần. Cần phân biệt:

- `event_id`: cùng một sự kiện logic qua các lần delivery.
- `message_id`: ID do broker gán, có thể thay đổi sau republish.
- `delivery_attempt`: số lần giao/xử lý, nếu broker hoặc ứng dụng cung cấp.
- `correlation_id`: hành trình gốc mà event thuộc về.
- `idempotency/dedup key`: khóa và logic bảo vệ side effect không bị thực hiện lặp.

**Correlation không tạo idempotency.** Một consumer có thể log đúng correlation ID nhưng vẫn thu tiền hoặc xác nhận đơn hai lần nếu không kiểm soát side effect. Đây là hai yêu cầu độc lập.

### 5.2. Parent-child span hay span link?

Một consumer xử lý ngay một message có thể tiếp tục trace context mà producer đã inject (nếu thư viện và quy ước hỗ trợ). Với job chờ lâu, batch nhiều message hoặc workflow có thời gian sống dài, việc mở **trace mới** và thêm **span links** tới một hay nhiều producer contexts có thể phù hợp hơn.

Không bắt buộc tất cả các dịch vụ nhìn thấy **cùng một trace ID** khi trace đã kết thúc hoặc có callback độc lập. Mục tiêu của tracing là biểu diễn quan hệ thực thi, còn correlation ID và operation ID giúp ghép **hành trình nghiệp vụ xuyên nhiều trace**.

Nếu một batch xử lý nhiều order, không chọn ngẫu nhiên một order làm parent rồi gán mọi span cho order đó; mỗi event cần context/metadata riêng, còn span xử lý batch có thể link tới nhiều message. Cần giới hạn kích thước metadata và số span links theo chính sách instrumentation.

### 5.3. Webhook: một trace mới nhưng vẫn thuộc cùng giao dịch

Nhà cung cấp thanh toán có thể gọi webhook không mang trace context của request ban đầu. Hệ thống phải:

1. Xác minh chữ ký/xác thực callback theo tài liệu tích hợp và phòng ngừa replay.
2. Lấy provider reference đã được xác minh, tra bảng mapping sang business operation nội bộ.
3. Từ operation đó, lấy correlation ID đã lưu tại thời điểm checkout.
4. Tạo span/tracing context cho webhook và gắn correlation ID vào log, sự kiện tiếp theo.
5. Dùng event ID và cơ chế idempotency để xử lý webhook có thể được gửi lại.

Không chấp nhận tùy ý correlation ID gửi trong payload không tin cậy như bằng chứng callback thuộc một giao dịch. Một kẻ xấu có thể đoán hoặc gửi giả mạo giá trị để gây **false correlation** nếu không có xác thực và mapping đáng tin.

### 5.4. Truy vết khi event bị đưa vào dead-letter queue

Một runbook chẩn đoán DLQ nên có khả năng nối:

```text
correlation_id
    -> operation reference
    -> event_id
    -> publish timestamp / producer trace
    -> delivery attempts / consumer traces
    -> error class
    -> DLQ entry
    -> trạng thái nghiệp vụ cuối
```

**Không replay toàn bộ DLQ chỉ để xem chuyện gì xảy ra.** Replay có thể gây side effect trùng, quá tải downstream và làm tình hình tệ hơn. Khi cần phục hồi, phải có phương án phân loại message, giới hạn tốc độ, kiểm tra schema, idempotency, quyền hạn, guardrails và kế hoạch dừng.

## 6. Một quy trình chẩn đoán theo định danh tương quan

Quy trình dưới đây sử dụng định danh để liên kết bằng chứng, chứ không xem ID là chứng cứ đủ để khẳng định nguyên nhân.

### Bước 1. Bắt đầu từ sự cố của người dùng và SLI

Ghi hành trình lỗi: “Từ 14:01, một phần checkout được chấp nhận nhưng không chuyển sang `CONFIRMED` trong thời hạn nghiệp vụ”. Thu thập số giao dịch bị ảnh hưởng, tỷ lệ hoàn thành, khu vực, phương thức thanh toán và mức severity theo chính sách của tổ chức. Không cần có ngay root cause để kích hoạt Incident Command.

### Bước 2. Lấy một mẫu đại diện an toàn

Chọn một vài **logical operations** bị lỗi và một nhóm thành công tương đồng về thời gian, version, region và phương thức. Không cần truy xuất toàn bộ dữ liệu cá nhân để điều tra. Nếu người dùng không có mã tra cứu an toàn, từ telemetry đã kiểm soát tìm correlation ID bằng **quy trình tra cứu có quyền hạn**, không yêu cầu chia sẻ token hoặc thông tin thanh toán vào kênh incident.

Ghi độ phủ mẫu: traces được sample bao nhiêu, những request thất bại trước gateway có bị bỏ qua không, có sự kiện nào không gắn ID không.

### Bước 3. Tìm HTTP trace đầu vào

Từ correlation ID, tìm gateway/checkout log, request ID, trace ID và timestamp. Đọc cây spans: gateway, checkout, payment adapter, DB, timeout và các lời gọi song song. Đừng cộng thời gian mọi span con vì chúng có thể chồng lấp; xem **critical path** để xác định bước chi phối latency của request.

HTTP kết thúc với `202` có thể là kết quả hợp lệ của giai đoạn **tiếp nhận**, không phải trạng thái cuối. Đặt câu hỏi tiếp: “Operation này được cập nhật ở đâu sau response?”.

### Bước 4. Đi qua ranh giới bất đồng bộ

Tra event/publish log bằng correlation ID, sau đó dùng event ID tìm delivery/consumer logs. Nếu có webhook, tra provider reference đã xác minh qua mapping nội bộ và lấy trace riêng của webhook. Ghép theo:

- Timestamps và thứ tự sự kiện.
- Event ID, operation reference, correlation ID.
- Producer/consumer span context hoặc span links khi có.
- Trạng thái retry, ack/nack, DLQ và kết quả cập nhật DB.

Không mặc định producer đã publish là consumer đã nhận; cũng không mặc định consumer nhận là đã commit. Mỗi cạnh cần một dấu hiệu xác nhận phù hợp.

### Bước 5. Tách lỗi telemetry khỏi lỗi nghiệp vụ

Nếu thiếu trace của consumer, ít nhất có ba khả năng: consumer không chạy, trace context mất khi qua broker, hoặc sampling/ingest khiến trace không được ghi nhận. Phải đối chiếu broker metrics, logs và business state trước khi kết luận.

Nếu hai trace khác nhau nhưng cùng correlation ID và operation mapping đáng tin, **đó có thể là hành vi đúng** của một workflow bất đồng bộ. Đừng tự gắn nhãn “broken tracing” chỉ vì trace ID đổi sau webhook.

### Bước 6. Tìm dấu hiệu phân biệt và cập nhật giả thuyết

Ghi một giả thuyết có cơ chế, dấu hiệu dự đoán và phản chứng. Ví dụ:

> “Các event `payment.authorized` đã đến consumer, nhưng bản worker mới không giải mã được trường trạng thái của event, nên không cập nhật order. Nếu đúng, các `event_id` của giao dịch pending sẽ có delivery log và lỗi schema tại worker mới, không có DB commit sang `CONFIRMED`; trong nhóm worker cũ sự kiện tương đương được xử lý thành công.”

Nếu bằng chứng còn thiếu, ghi “đang kiểm tra”. Cập nhật kết quả và lý do thay đổi độ tin cậy của giả thuyết; không biến “có một log lỗi” thành “đã chứng minh lỗi của toàn bộ người dùng”.

### Mẫu truy vấn logs theo ID, thời gian và sự kiện

Một truy vấn ở kho **logs đã được lập chỉ mục, có phân quyền** có thể mô tả bằng SQL minh họa như sau (không phải schema hay câu lệnh sẵn chạy trên mọi hệ thống):

```sql
SELECT event_time_utc, service, version,
       request_id, trace_id, span_id, event_id,
       operation, outcome
FROM observability_logs
WHERE correlation_id = :correlation_id
  AND event_time_utc >= :start_utc
  AND event_time_utc < :end_utc
ORDER BY event_time_utc, service;
```

Sau đó, đối chiếu các bản ghi có `event_id` cụ thể giữa producer, broker và consumer; dùng `trace_id` lấy spans tại từng phân đoạn. Biến `:correlation_id` và mốc thời gian cần được **truyền tham số**, không nối chuỗi truy vấn từ đầu vào chưa tin cậy. Giới hạn cửa sổ, kết quả, quyền đọc và dữ liệu nhạy cảm. Nếu các log cùng mốc thời gian hoặc đồng hồ lệch, thứ tự sắp xếp **chưa đủ chứng minh quan hệ trước–sau**: kiểm tra event causation, message ID và thời điểm commit.

### Bước 7. Giảm thiểu và xác nhận khôi phục

Incident Commander có thể quyết định rollback theo runbook, cô lập nhóm lỗi hoặc chuyển traffic khi đã xem tính tương thích schema, năng lực downstream và side effect. Sau đó theo dõi **tỷ lệ hoàn thành nghiệp vụ**, pending orders, queue lag, DLQ, retry và trạng thái thanh toán chưa chắc chắn.

Với giao dịch đã bị kẹt, cần quy trình đối soát có kiểm soát, tránh phát lại event/gửi lại thanh toán vô điều kiện. Không đóng incident chỉ vì tracing dashboard đã hiển thị đầy đủ spans hoặc API 5xx trở về 0.

## 7. Case study giả định: thanh toán được chấp nhận nhưng đơn hàng vẫn PENDING

> **Mọi tên, timestamp, ID và số liệu trong phần này đều là dữ liệu minh họa**, không phản ánh hệ thống thực tế.

### 7.1. Tác động người dùng và dấu hiệu ban đầu

Một nền tảng dùng `checkout-api` và `payment-adapter`. Phần HTTP chỉ tạo payment intent, lưu đơn `PENDING` rồi trả `202`. Sau khi provider gửi webhook xác nhận, `payment-webhook` publish event `payment.authorized`, `order-worker` cập nhật DB sang `CONFIRMED`.

Lúc **14:07**, support báo có khách thấy thanh toán đã được provider xác nhận nhưng ứng dụng vẫn hiển thị đơn đang xử lý. SLI **đơn hoàn tất trong thời hạn** của nhóm dùng payment method M giảm từ khoảng **99,2% xuống 84%** kể từ khoảng **14:01**. Trong khi đó, HTTP `202` của checkout gần như bình thường. Trước T0 có rollout `order-worker v2.4` lúc **14:00**.

Ở thời điểm này, rollout là một **ứng viên cần kiểm tra**, không phải root cause mặc định.

### 7.2. Ba trace và một correlation ID

Nhóm điều tra lấy một operation bị ảnh hưởng (mã giả định `op_74b2`) qua hệ thống có quyền truy cập. Các log được liên kết như sau:

| Event time (UTC giả định) | Service/khâu | Trace ID rút gọn | ID chung | Sự kiện và kết quả |
| --- | --- | --- | --- | --- |
| 07:02:13.410 | Gateway/checkout | T1 | `c_6d92a4c7e3` | `POST /checkout` nhận; checkout trả `202` |
| 07:02:13.530 | Payment adapter | T1 | `c_6d92a4c7e3` | Payment intent được tạo; provider reference lưu an toàn |
| 07:02:21.000 | Payment webhook | T2 | `c_6d92a4c7e3` | Chữ ký hợp lệ; ánh xạ provider reference sang operation |
| 07:02:21.180 | Broker publish | T2 | `c_6d92a4c7e3` | Phát event `evt_a91d82`, field `status=AUTHORIZED` |
| 07:02:22.100 | Order worker v2.4 | T3 | `c_6d92a4c7e3` | Consumer báo thiếu trường `payment_state` |
| 07:02:25.400 | Order worker retry | T3/T4 | `c_6d92a4c7e3` | Retry vẫn lỗi; có thể sang trace mới |
| 07:02:35.000 | DLQ | T4 hoặc không có trace | `c_6d92a4c7e3` | Event vào DLQ sau giới hạn retry; order còn `PENDING` |

Bảng hiển thị **UTC** trong log tương ứng 14:02 giờ Việt Nam (UTC+7), còn mốc support ở 14:07 là giờ địa phương. Nếu không chuẩn hóa múi giờ, đội có thể nhầm webhook xảy ra trước checkout hoặc sau T0 nhiều giờ.

Tại đây, **T1, T2 và T3** khác nhau là hợp lý: webhook từ provider bắt đầu độc lập, worker được xử lý bất đồng bộ. Correlation ID nối các hoạt động; event ID giúp chứng minh worker nhận đúng event đã publish; operation reference cho phép đối chiếu trạng thái cuối của đơn.

### 7.3. Log quan trọng nhất và ba giả thuyết

Một log worker minh họa:

```json
{
  "timestamp": "2026-12-01T07:02:22.100Z",
  "service": "order-worker",
  "version": "v2.4",
  "trace_id": "65a3d29ea2bc4350bd3c18e6c2fc19a3",
  "span_id": "fa33a79bce72ea91",
  "correlation_id": "c_6d92a4c7e3",
  "event_id": "evt_a91d82",
  "event_type": "payment.authorized",
  "delivery_attempt": 1,
  "outcome": "rejected",
  "error_code": "MISSING_FIELD_PAYMENT_STATE"
}
```

Không cần log payload thanh toán đầy đủ để phát hiện sai hợp đồng schema. Đội đặt giả thuyết:

| Giả thuyết | Nếu đúng sẽ thấy | Bằng chứng làm yếu |
| --- | --- | --- |
| **H1 – Webhook chưa tới** | Không có ingress hợp lệ, mapping hay publish event cùng operation | Có verified webhook và event ID đã publish |
| **H2 – Broker làm mất event** | Có producer publish nhưng thiếu delivery sau khoảng thời gian tương ứng | Có consumer delivery và lỗi decode, có retry/DLQ |
| **H3 – Worker mới đọc sai schema event** | Worker v2.4 yêu cầu `payment_state` trong khi producer gửi `status`; lỗi tập trung ở v2.4 | Event tương thích với schema của v2.4, không có lỗi decode |

Khi kiểm tra cấu hình và contract, đội phát hiện worker v2.4 **đổi tên trường bắt buộc thành `payment_state`** trong khi producer vẫn phát `status`. Các event bị từ chối bởi worker mới và chuyển sang DLQ sau retry. Sự liên kết xuyên ba trace giúp bác bỏ suy đoán “provider không callback” hoặc “broker nuốt message” đối với các operation được kiểm tra.

### 7.4. Không nhầm mất trace context với mất event

Giả sử dashboard tracing **không hiển thị** consumer span T3 vì middleware mới bỏ qua trace context. Điều đó không tự chứng minh worker không chạy: broker delivery metrics, worker log theo event ID và trạng thái DLQ vẫn cho thấy event đã được xử lý thất bại.

Ngược lại, sự tồn tại của trace T3 không đảm bảo trạng thái order đã được commit. Phải kiểm tra audit/state transition có chủ đích. **Tracing và trạng thái nghiệp vụ bổ sung cho nhau, không thay thế nhau.**

Nếu worker log thiếu correlation ID nhưng còn `event_id`, có thể nối từ producer event metadata, rồi xác định operation từ mapping đã lưu. Tuy vậy, phải đánh dấu đây là **đường truy vết dự phòng**, tránh quy trình phụ thuộc vào thao tác thủ công khó mở rộng.

### 7.5. Giảm thiểu và xác nhận phục hồi

Incident Commander phối hợp tạm dừng rollout và rollback worker về phiên bản đã xác minh tương thích với schema event đang lưu, đồng thời theo dõi capacity và tính tương thích của dữ liệu. Việc xử lý DLQ được thực hiện **sau khi** đánh giá idempotency, trạng thái payment thực và khả năng gây cập nhật trùng; không replay toàn bộ theo cảm tính.

Giả định **14:12** consumer xử lý thành công trở lại, **14:20** backlog giảm, **14:25** business completion SLI hồi phục và các giao dịch tồn được đối soát theo tiêu chí incident. Trong lúc đó, nhóm điều tra giữ danh sách operation còn `PENDING` có owner để theo dõi.

Bằng chứng phù hợp với kết luận: **mismatch hợp đồng event giữa producer và worker mới là cơ chế trực tiếp khiến nhiều order không chuyển trạng thái** trong ca giả định. Postmortem còn phải xem vì sao compatibility test, rollout guardrails và alert theo trạng thái cuối không ngăn hoặc phát hiện sớm; không đổ lỗi cho cá nhân viết thay đổi.

## 8. Các lỗi thường gặp khi truy vết và cách phân biệt

| Hiện tượng | Những nguyên nhân khả dĩ | Bước kiểm tra an toàn |
| --- | --- | --- |
| Có gateway trace nhưng không có downstream span | Chưa instrument, propagation mất, sampling, downstream không nhận request | So client metrics, downstream access logs, error/timeout và header handling |
| Trace ID thay đổi sau webhook | Webhook là request độc lập; hành vi có thể đúng | Xác thực callback, mapping provider reference và correlation ID |
| Có producer publish log nhưng consumer không thấy | Publish chưa commit, sai topic/partition, backlog, lỗi delivery hoặc thiếu log | Xem broker ack, consumer lag, event ID, DLQ và telemetry |
| Consumer log thành công nhưng order vẫn PENDING | Không commit DB, nhầm operation, eventual consistency, state machine từ chối, idempotency logic | Xem DB state transition, transaction outcome và operation mapping |
| Truy vấn correlation ID trả quá nhiều bản ghi | ID bị tái sử dụng, thiếu scope, logging lặp hoặc workflow kéo dài | Xem ID generation, timestamps, service/tenant scope, operation reference |
| Không tìm thấy log theo correlation ID | Log bị sampling/ingest lag, ID bị mất khi async, truy cập sai index | So trace ID, event ID, business reference, log coverage và thời gian |
| Log cùng ID nhưng thứ tự timestamp “ngược” | Đồng hồ lệch, event time/ingest time khác, xử lý song song | Kiểm tra đồng bộ clock, nguồn timestamp và quan hệ nhân quả thực |
| Một event xuất hiện nhiều lần ở worker | At-least-once delivery, retry, republish, DLQ redrive | Ghép event ID, attempt, ack và trạng thái idempotency |
| Metrics tổng ổn nhưng giao dịch lỗi | HTTP 202 và technical health không phản ánh hoàn tất nghiệp vụ | Theo dõi completion SLI, pending/timeout, cohort và trạng thái cuối |

## 9. Thiết kế observability để truy vết mà không gây tác động phụ

### 9.1. Quy ước tên, phạm vi và vòng đời

Một hợp đồng ngắn nên quy định:

1. **Ai sinh correlation ID?** Tại trusted ingress hoặc lúc tạo logical operation, bằng giá trị opaque khó đoán.
2. **ID tồn tại bao lâu?** Theo vòng đời operation; có thể gắn nhiều trace, message và webhook.
3. **Ai truyền ID?** Mọi service/producer/consumer tham gia flow, kể cả khi lỗi.
4. **Ghi vào đâu?** Structured logs, trace attributes được cho phép, message metadata và bảng mapping nghiệp vụ.
5. **Khi nào tạo ID mới?** Khi tạo operation mới, không tái sử dụng vô thời hạn cho mọi hành động của một người dùng.
6. **Cách kiểm tra hợp đồng?** Integration test bao gồm retry, queue, dead-letter, webhook và những đường lỗi không trả thành công.

Correlation ID không nên được đặt làm label trên metrics có cardinality cao: gần mỗi request một giá trị sẽ làm số chuỗi metric tăng đột biến. Dùng nhãn **ổn định, ít biến thể** như route, service, outcome, region hoặc version; khi cần đi từ biểu đồ tới trace, dùng **exemplar** hoặc liên kết có kiểm soát của hệ thống observability.

### 9.2. Sampling và độ phủ

Distributed tracing có thể sử dụng head sampling, tail sampling hoặc quy tắc riêng từng service. Một request lỗi không được sample ở đầu có thể không tạo trace hoàn chỉnh; ingest/sampling khác nhau cũng khiến một phần spans không xuất hiện. Khi phân tích:

- Dùng **business SLI và metrics tổng** để đo tỷ lệ ảnh hưởng, không dùng tần suất trace sample làm tỷ lệ lỗi.
- Ghi tỉ lệ lấy mẫu và chính sách áp dụng; không so raw trace counts giữa cohort có sampling khác nhau.
- Có thể tăng sampling có giới hạn và được phê duyệt trên luồng cần điều tra, nhưng phải xét chi phí, dữ liệu nhạy cảm và tải collector.
- Bảo đảm log lỗi cốt lõi và trạng thái nghiệp vụ vẫn tra được qua khóa đã kiểm soát khi trace bị khuyết.

**Một trace trống không chứng minh không có request.** Ngược lại, một trace có đầy đủ spans không chứng minh user journey kết thúc thành công.

### 9.3. Bảo mật và bảo vệ dữ liệu

| Nguy cơ | Quy tắc thiết kế |
| --- | --- |
| Client tự gửi correlation ID độc hại | Kiểm tra cú pháp/độ dài, chuẩn hóa hoặc tạo mới; không tin là bằng chứng xác thực |
| Đưa PII, bí mật vào baggage/log | Chỉ dùng field cho phép, tối thiểu hóa, che hoặc băm có kiểm soát, áp dụng retention |
| Log injection và header quá dài | Không ghép raw header vào văn bản không escape; dùng structured logging và giới hạn đầu vào |
| Dùng ID thay authorization | Mọi truy vấn chi tiết và endpoint trạng thái cần xác thực/phân quyền độc lập |
| Truy cập dữ liệu liên tenant | Kiểm soát scope tenant/account ở tầng truy vấn, không chỉ lọc bằng correlation ID |
| Lộ provider reference/payment data | Lưu mapping tại nơi có quyền hạn, log chỉ mã tham chiếu an toàn hoặc dấu định danh nội bộ |
| Debug logging toàn bộ khi đang incident | Ưu tiên sampling có kiểm soát, giới hạn thời gian/dung lượng và giám sát tác dụng phụ |

Không tự động trả về correlation ID nội bộ kèm mọi response cho public client nếu có rủi ro lộ topology hoặc dữ liệu. Nếu cần hỗ trợ tra cứu, dùng **support reference** có chính sách công bố riêng; hệ thống có thể map mã đó sang ID nội bộ dưới quyền truy cập thích hợp.

## 10. Gắn truy vết vào Incident Command, truyền thông và postmortem

### 10.1. Vai trò và bằng chứng cần cập nhật

| Vai trò | Ứng dụng định danh tương quan |
| --- | --- |
| **Incident Commander** | Chọn ưu tiên theo user impact; yêu cầu một timeline nguồn sự thật, điều phối các nhánh điều tra và biện pháp giảm thiểu |
| **Investigator / SME** | Chọn mẫu đại diện, nối request → trace → event → worker → business state; ghi bằng chứng ủng hộ/phản chứng |
| **Operations/Remediation lead** | Dùng event/version/log cụ thể để xác định thay đổi được phép, guardrails, rollback và xử lý giao dịch tồn |
| **Communications lead** | Mô tả phạm vi, hành trình lỗi, điều đã biết/chưa biết; không chia sẻ ID/dữ liệu khách hàng |
| **Scribe** | Ghi trace/event references đã phân quyền, thời điểm, độ phủ telemetry, quyết định và kết quả trước/sau |

Ví dụ cập nhật giả định khi điều tra:

> **14:09 – Đang chẩn đoán:** Một phần checkout theo phương thức M đã được API chấp nhận nhưng chưa đạt trạng thái hoàn tất đúng hạn. Nhóm đã xác minh có webhook thanh toán đến và event được giao tới order worker cho các giao dịch mẫu. Lỗi xử lý event ở phiên bản worker mới đang được kiểm tra; chưa kết luận mọi giao dịch chịu cùng cơ chế. Incident Commander đang điều phối phương án giảm thiểu và kiểm tra giao dịch tồn.

Ví dụ sau giảm thiểu:

> **14:21 – Đang xác nhận phục hồi:** Sau rollback worker, tỷ lệ xử lý event thành công tăng và số message chờ giảm. Một số đơn vẫn cần đối soát trạng thái cuối, nên chúng tôi chưa xác nhận khôi phục hoàn toàn. Nhóm tiếp tục theo dõi completion SLI, retry, DLQ và nguy cơ cập nhật trùng trước khi đóng incident.

Truyền thông công khai nói về **tác động và tiến độ**, không cần đăng trace ID, order reference hoặc dữ liệu thanh toán. Những ID này thuộc chứng cứ nội bộ có kiểm soát.

### 10.2. Postmortem không đổ lỗi

Sau incident, ghi lại: đường đi của operation và các đoạn context bị mất, sự kiện/kết quả giữa các service, thời điểm bắt đầu ảnh hưởng, nguyên nhân kỹ thuật đã xác minh và các yếu tố góp phần như schema contract không được thử tương thích, thiếu integration tests, thiếu log correlation ở queue hoặc thiếu cảnh báo trạng thái cuối.

Một mẫu phần bằng chứng:

```text
Hành trình và định nghĩa thành công nghiệp vụ:
T0 / T_detect / T_mitigate / T_recover:
Phạm vi cohort và mức ảnh hưởng:
Correlation ID mẫu (tham chiếu được bảo vệ):
HTTP trace(s) và request IDs liên quan:
Event IDs, publish/delivery/retry/DLQ:
Webhook mapping (đã xác minh, không lộ dữ liệu mật):
Trạng thái business operation trước/trong/sau:
Giả thuyết và dấu hiệu bác bỏ:
Điểm đứt telemetry và độ phủ sampling:
Hành động giảm thiểu, guardrails và kết quả:
Cải tiến contract, instrumentation, runbook; owner:
```

**Không đổ lỗi** không có nghĩa bỏ qua quyết định hay thay đổi. Hãy mô tả tại sao hệ thống cho phép contract mismatch, tại sao quá trình rollout không cảnh báo, và liệu log/trace đã giúp rút ngắn phát hiện hay chưa. Action items cần chủ sở hữu và tiêu chí kiểm chứng.

## 11. Checklist dùng khi trực on-call

- [ ] Đã xác định hành trình lỗi, nhóm người dùng, mức severity và chỉ số nghiệp vụ cần phục hồi.
- [ ] Đã biết ID nào đại diện request, trace, span, event và logical operation; không dùng lẫn lộn.
- [ ] Đã tìm một correlation ID từ nguồn được phép và chọn cả giao dịch lỗi lẫn khỏe để đối chiếu.
- [ ] Đã đọc HTTP ingress trace, xác định điểm kết thúc thực sự của pha đồng bộ.
- [ ] Đã tìm được mapping từ operation đến webhook/event, hoặc ghi rõ mắt xích chưa kiểm chứng.
- [ ] Đã truy được event ID qua publish, delivery, retry, DLQ và trạng thái cuối.
- [ ] Đã kiểm tra sampling, ingestion lag, clock skew và lý do trace ID có thể đổi ở queue/webhook.
- [ ] Đã tách **thiếu dữ liệu tracing** khỏi **thiếu hoạt động xử lý** bằng metrics/logs/business state.
- [ ] Đã ghi một giả thuyết về cơ chế lỗi với dấu hiệu ủng hộ và dấu hiệu làm yếu.
- [ ] Các thao tác production có người phụ trách, quyền hạn, guardrails, điều kiện dừng và phối hợp Incident Command.
- [ ] Đã xác nhận thành công nghiệp vụ, DLQ/backlog, giao dịch pending và idempotency sau giảm thiểu.
- [ ] Đã tối thiểu hóa dữ liệu nhạy cảm và ghi các điểm cần cải tiến instrumentation, runbook, diễn tập.

## 12. Bài tập tự đánh giá

**Bài 1 – Trace ID đổi sau webhook.** Một giao dịch có trace ID `T1` tại checkout, `T2` tại webhook. Điều đó có chứng minh tracing bị hỏng không?

**Gợi ý:** Không. Callback có thể bắt đầu độc lập. Kiểm tra provider reference đã xác thực, operation mapping và correlation ID; ghi cả hai trace trong cùng hành trình. Chỉ kết luận propagation lỗi khi nó trái với hợp đồng instrumentation cụ thể.

**Bài 2 – Consumer không xuất hiện trong trace.** Producer có publish event `evt_42`, nhưng không có span consumer. Hãy nêu ba cách giải thích và phép kiểm tra tiếp theo.

**Gợi ý:** Consumer có thể chưa nhận/đang backlog; consumer nhận nhưng trace context mất; hoặc trace/span bị sampling/ingest trễ. Đối chiếu broker delivery/lag, worker logs theo event ID, DLQ và trạng thái DB.

**Bài 3 – Correlation ID có chống xử lý trùng không?** Hai bản message có cùng correlation ID. Có thể bỏ qua một bản một cách an toàn?

**Gợi ý:** Không tự động. Correlation ID nối hành trình, chưa định nghĩa hai message là cùng event. Cần event ID, business operation, hợp đồng idempotency, trạng thái transaction và quy tắc xử lý riêng.

**Bài 4 – Request kết thúc thành công nhưng nghiệp vụ thất bại.** Gateway log trả `202` trong 180 ms; sau đó webhook hợp lệ và worker đưa event vào DLQ. Kết luận đúng về request và hành trình là gì?

**Gợi ý:** Pha tiếp nhận HTTP thành công, nhưng hành trình thanh toán/đơn hàng chưa hoàn tất. Dựa vào business SLI, trạng thái cuối và event trace để đánh giá tác động. Không coi 202 là khôi phục.

**Bài 5 – ID trong metrics.** Đội đề xuất gắn `correlation_id` làm label Prometheus cho mọi request. Lợi và hại?

**Gợi ý:** Có thể giúp tra cứu một request nhưng tạo cardinality rất lớn, tăng tải và chi phí, thậm chí làm hệ quan sát thiếu ổn định. Dùng metrics theo route/outcome/cohort và logs/traces theo correlation ID; dùng exemplar khi phù hợp.

**Bài 6 – Chia sẻ dấu vết với người dùng.** Một support engineer muốn gửi toàn bộ JSON log và trace gồm provider reference, email và token để chứng minh đã xử lý.

**Gợi ý:** Không gửi log chứa thông tin nhạy cảm. Cung cấp trạng thái/giải thích phù hợp và **support reference** được phép công bố; các dữ liệu nội bộ chỉ được tra cứu qua quyền hạn, lọc/che và chính sách retention.

**Bài 7 – Diễn tập đứt context.** Trong game day, gateway và API có trace ID nhưng worker mất correlation ID sau một retry. Bạn sẽ kiểm tra hay cải tiến gì?

**Gợi ý:** Kiểm tra metadata contract ở producer/consumer/retry/DLQ, propagation qua async execution context, bảo toàn event ID, integration tests, log fields và phương án truy vết dự phòng. Diễn tập phải dùng dữ liệu an toàn và không tạo thanh toán thật hoặc message replay tràn lan.

---

**Ghi nhớ:** Truy vết một hành trình qua nhiều dịch vụ cần **định danh đúng phạm vi**, **truyền context qua từng ranh giới** và **kiểm tra kết quả nghiệp vụ cuối**. Trace ID giúp hiểu một đường thực thi; correlation ID liên kết các trace, webhook và event trong cùng operation; event/message ID giúp theo dõi delivery và retry. Những định danh này chỉ hỗ trợ tìm bằng chứng, không thay cho xác thực, idempotency hay kết luận nhân quả. Kết hợp tracing, logs, metrics và trạng thái nghiệp vụ để Incident Command giảm thiểu an toàn, xác nhận khôi phục và học từ sự cố qua postmortem không đổ lỗi.

