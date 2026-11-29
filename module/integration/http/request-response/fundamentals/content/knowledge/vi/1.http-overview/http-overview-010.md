# Khi phù hợp với yêu cầu–phản hồi và khi cần mô hình giao tiếp khác

## 1. Bức tranh tổng thể: không phải mọi tác vụ đều nên chờ một HTTP response

Giả sử một ứng dụng bán hàng có bốn chức năng:

1. Khi mở trang sản phẩm, ứng dụng cần biết **giá và tồn kho hiện tại**.
2. Khi nhấn “Đặt hàng”, khách cần biết **đơn đã tạo hay bị từ chối**.
3. Khi yêu cầu xuất báo cáo tháng, công việc có thể chạy **vài phút**.
4. Khi trạng thái thanh toán hoặc giao hàng đổi, nhiều hệ thống cần được **thông báo** và ứng dụng có thể cần cập nhật liên tục.

Ở hai tình huống đầu, **HTTP request–response** thường phù hợp: client gửi request đến server và sử dụng response để quyết định bước tiếp theo. Nhưng với báo cáo chạy lâu, không nhất thiết bắt một request mở cho đến khi xuất xong file; với nhiều hệ thống cùng quan tâm một sự kiện, không nhất thiết yêu cầu bên phát sự kiện lần lượt gọi từng bên bằng một chuỗi HTTP request đồng bộ.

**Câu hỏi quan trọng không phải “HTTP có làm được không?” mà là “mô hình nào diễn tả đúng phụ thuộc, thời gian và độ tin cậy của nghiệp vụ?”** HTTP vẫn có thể được dùng để khởi tạo tác vụ nền, polling, webhook, SSE và một số cơ chế streaming. Còn message queue hoặc publish–subscribe có thể dùng giao thức và hạ tầng khác.

Trong module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`, mục tiêu là hiểu hành trình HTTP qua URL, method, header, body, status, cache, redirect, phiên bản giao thức và kết nối, rồi biết **khi nào hành trình hỏi–đáp thông thường là đủ và khi nào cần bổ sung mô hình khác**.

### Thuật ngữ phải phân biệt

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Request–response** | Một lời yêu cầu được ghép với kết quả phản hồi thuộc lời yêu cầu ấy | `GET /v1/products/P-42` → `200 OK` |
| **Phụ thuộc đồng bộ trong nghiệp vụ** | Bước tiếp theo cần biết kết quả bước trước | Chỉ xác nhận giỏ hàng sau khi server kiểm tra được giá |
| **API bất đồng bộ trong chương trình** | Thread/event loop không cần bị chặn khi chờ I/O | Java `sendAsync()`, JavaScript `fetch()` |
| **Xử lý nghiệp vụ nền** | Server nhận công việc rồi hoàn tất sau một hoặc nhiều lần tương tác | `POST /reports` → `202 Accepted` |
| **Thông báo theo sự kiện** | Khi điều gì xảy ra, bên phát thông báo cho một hoặc nhiều bên quan tâm | `OrderPaid` đến dịch vụ hóa đơn và vận chuyển |
| **Streaming** | Dữ liệu đến dần trong một luồng thay vì đợi toàn bộ nội dung mới dùng | SSE, video, response chia phần |

> **HTTP không bắt buộc mã client phải blocking.** Một request–response có thể được thực hiện bằng future/promise non-blocking; điều đó không tự biến nghiệp vụ thành một job nền. Ngược lại, client blocking vẫn có thể nhận `202` khi server mới chấp nhận một công việc dài.

## 2. Trước khi chọn công nghệ, xác định loại quan hệ giữa hai bên

Hãy trả lời sáu câu hỏi:

1. **Client có cần kết quả ngay để tiếp tục không?** Nếu thiếu kết quả thì không thể hoàn thành thao tác trên màn hình, hay có thể hiển thị “Đang xử lý”?
2. **Thao tác dài bao lâu và biến động thế nào?** Vài chục mili giây, vài giây hay nhiều phút? Có nguy cơ vượt timeout của browser/gateway không?
3. **Có bao nhiêu bên cần nhận kết quả?** Một client yêu cầu một server, hay nhiều dịch vụ độc lập cần cùng một sự kiện?
4. **Bên nhận có phải online cùng thời điểm không?** Nếu bên nhận tạm dừng, thông điệp có cần được giữ để xử lý sau?
5. **Cần loại bảo đảm nào?** Chỉ cần phản hồi nhanh, hay cần lưu bền, chống trùng, giữ thứ tự, theo dõi tiến độ và khả năng khôi phục?
6. **Luồng dữ liệu theo hướng nào?** Client hỏi server, server đẩy cập nhật, hay hai bên trao đổi liên tục?

Mỗi câu hỏi ảnh hưởng thiết kế. Ví dụ “xử lý rất nhanh” **không tự chứng minh** nên dùng request–response: nếu một sự kiện cần phát cho hàng chục dịch vụ độc lập, publish–subscribe vẫn có thể phù hợp. Tương tự, “công việc chạy lâu” không nhất thiết phải dùng một broker: một API `202` kết hợp job store và polling có thể đã đủ.

### Ma trận lựa chọn ban đầu

| Nhu cầu nổi bật | Mô hình nên cân nhắc | Điểm phải kiểm tra |
|---|---|---|
| Hỏi một thông tin cần ngay, xử lý nhanh | HTTP request–response `GET` | Timeout, cache, phân quyền, schema |
| Gửi lệnh ngắn và cần kết quả xác nhận ngay | HTTP request–response `POST/PUT/PATCH` | Idempotency, nhất quán, lỗi nghiệp vụ |
| Xử lý mất nhiều giây/phút, không thể giữ request lâu | HTTP `202` + job ID + polling/callback | Lưu trạng thái job, hết hạn, thất bại |
| Gửi công việc cho worker có thể tạm offline | Durable queue + worker | Persist, ack, retry, dead-letter, khử trùng |
| Một sự kiện cho nhiều hệ thống tiêu thụ | Publish–subscribe/event bus | Subscriber độc lập, version schema, ordering |
| Bên thứ ba muốn được báo khi kết quả thay đổi | Webhook | Xác thực chữ ký, retry, duplicate, endpoint public |
| Browser cần nhận cập nhật một chiều gần thời gian thực | SSE hoặc long polling | Kết nối lâu, reconnect, proxy/cache |
| Hai phía trao đổi thường xuyên hai chiều | WebSocket | Session, heartbeat, authorization, delivery |
| Tải dữ liệu liên tục, dung lượng lớn | HTTP streaming | Backpressure, memory, kết thúc giữa chừng |

Ma trận không thay thế thiết kế hợp đồng. Một sản phẩm có thể **kết hợp nhiều cơ chế**: HTTP để tạo đơn, queue để xử lý công việc nội bộ, webhook để nhận kết quả thanh toán và SSE để cập nhật màn hình.

## 3. Cây quyết định nhanh

```mermaid
flowchart TD
    A["Một thành phần cần tương tác với thành phần khác"] --> B{"Cần kết quả để tiếp tục ngay?"}
    B -- "Có" --> C{"Thời gian xử lý phù hợp deadline HTTP?"}
    C -- "Có" --> D["HTTP request–response"]
    C -- "Không" --> E["202 + job resource + theo dõi kết quả"]
    B -- "Không" --> F{"Cần giao công việc bền vững khi bên nhận offline?"}
    F -- "Có" --> G["Durable queue / worker"]
    F -- "Không" --> H{"Một sự kiện cho nhiều bên tiêu thụ?"}
    H -- "Có" --> I["Publish–subscribe / event bus"]
    H -- "Không" --> J{"Cần cập nhật đến client theo thời gian thực?"}
    J -- "Một chiều" --> K["SSE / long polling / webhook tùy loại client"]
    J -- "Hai chiều" --> L["WebSocket"]
    J -- "Không" --> M["HTTP request–response hoặc xử lý nội bộ đơn giản"]
```

Cây trên nhằm **định hướng hỏi tiếp**, không phải thuật toán bắt buộc. Chẳng hạn công việc nền được kích hoạt bằng HTTP rồi đưa vào queue; kết quả của queue lại được đẩy ra SSE. Ngược lại, hệ thống nhỏ có thể triển khai ổn định bằng HTTP + database mà chưa cần broker.

## 4. Khi request–response là lựa chọn phù hợp

Request–response đặc biệt hiệu quả khi:

- Có **một bên chủ động yêu cầu** và một bên chịu trách nhiệm trả lời rõ ràng.
- Thao tác có thể hoàn thành trong một **thời hạn chờ hợp lý**, đủ để người dùng hoặc dịch vụ gọi sử dụng kết quả.
- Client cần status và representation **ngay trong cùng một lượt tương tác**.
- Có hợp đồng URL, method, headers, body, schema và status code dễ mô tả, kiểm thử, ghi log.
- Bên nhận có thể được gọi trực tiếp và hệ thống chấp nhận mức **phụ thuộc về khả dụng tại thời điểm gọi**.

Ví dụ đọc sản phẩm:

```http
GET /v1/products/P-42?currency=VND HTTP/1.1
Host: api.shop.example
Accept: application/json

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=30
ETag: "p42-v4"

{"id":"P-42","price":120000,"currency":"VND","available":3}
```

Ở lượt gọi này, client cần dữ liệu để vẽ trang. `200 OK` là **kết quả HTTP**; `Content-Type` hướng dẫn cách đọc body; `Cache-Control` và `ETag` giúp quyết định tái sử dụng hay xác thực lại representation.

Một request tới URL có scheme `https` có thể đi qua DNS, kết nối/TLS, proxy hoặc gateway trước khi tới server. **Không phải mỗi request cần mở một kết nối mới**: HTTP/1.1 có thể tái sử dụng TCP, HTTP/2 multiplex nhiều stream qua TCP, còn HTTP/3 dùng QUIC/TLS 1.3 trên UDP. Khác biệt truyền tải không thay đổi ý định đọc dữ liệu của `GET`.

### Request–response không đồng nghĩa kết quả luôn thành công

Một API đọc sản phẩm có thể trả `404 Not Found` nếu ID không tồn tại, `401 Unauthorized` khi cần xác thực, `403 Forbidden` khi không được phép, `429 Too Many Requests` nếu vượt giới hạn, hoặc `503 Service Unavailable` nếu tạm không sẵn sàng. Đó vẫn là **response HTTP hợp lệ ở cấp giao thức** và client nên xử lý theo status cùng schema lỗi.

Lỗi DNS, TLS handshake hoặc mất kết nối có thể xảy ra **trước khi có HTTP response**; khi đó client chỉ có exception/lỗi truyền tải, không có mã HTTP để đọc.

## 5. Khi thao tác ghi cần một câu trả lời xác nhận

Ví dụ khách đặt mua hai cuốn. Client gửi:

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Content-Type: application/json
Accept: application/json
Idempotency-Key: checkout-P42-501

{"sku":"P-42","quantity":2}
```

Server thực hiện kiểm tra quyền, xác thực payload, lấy giá và tồn kho **hiện tại**, rồi tạo đơn nếu hợp lệ. Khi tạo thành công:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/O-501
Cache-Control: no-store

{"id":"O-501","status":"pending_payment","total":240000,"currency":"VND"}
```

Ở đây request–response phù hợp nếu nghiệp vụ tạo một đơn cơ bản **có thể hoàn tất nhanh trong deadline**. Client có thể lập tức xác nhận “Đơn `O-501` đã được tạo”. Tuy nhiên **`201 Created` không có nghĩa đã thanh toán hay đã giao hàng**; trường `pending_payment` diễn đạt trạng thái nghiệp vụ.

Nếu không đủ hàng, API giả định có thể trả `409 Conflict` cùng thông tin lỗi. Nếu payload sai cấu trúc, `400 Bad Request` có thể phù hợp; `422 Unprocessable Content` thường dùng cho nội dung đúng cú pháp nhưng không xử lý được theo quy tắc đã công bố. Cách chọn cụ thể cần nhất quán trong hợp đồng.

**Header `Idempotency-Key` trong ví dụ không tự chống trùng.** Nó chỉ có tác dụng nếu API hỗ trợ cách lưu khóa, đối chiếu nội dung, phạm vi và thời hạn hiệu lực. Lý do cần cơ chế này không biến mất khi dùng giao tiếp bất đồng bộ.

## 6. Những dấu hiệu request–response trực tiếp bắt đầu trở nên kém phù hợp

| Dấu hiệu | Rủi ro nếu cứ giữ một request chờ | Hướng cân nhắc |
|---|---|---|
| Công việc kéo dài hơn timeout client/gateway | Client timeout dù server có thể vẫn xử lý | `202` + job ID, polling/webhook |
| Bên nhận thường offline theo đợt | Lời gọi trực tiếp thất bại, phải gọi lại thủ công | Queue bền vững |
| Nhiều dịch vụ phải nhận cùng sự kiện | Producer phụ thuộc vào thời gian phản hồi của từng subscriber | Pub-sub/event bus |
| Mỗi thay đổi cần đẩy ngay lên trình duyệt | Polling ngắn tạo request lặp lại và overhead | SSE/WebSocket tùy chiều dữ liệu |
| Luồng dữ liệu dài hoặc sinh ra liên tục | Chờ nhận toàn bộ body mới xử lý gây chậm và tốn bộ nhớ | Streaming/backpressure |
| Chuỗi A → B → C → D kéo dài | Độ trễ cộng dồn, lỗi một dịch vụ lan sang toàn chuỗi | Tách bước, cache, queue, điều phối hoặc fallback |
| Cần bảo đảm kết quả về sau dù caller rời đi | Kết nối HTTP ngắt làm client mất ngữ cảnh | Tài nguyên job, durable store, correlation ID |

Đừng mặc định dùng queue chỉ vì request chậm. Nếu lỗi do truy vấn chưa được tối ưu, thiếu index hoặc connection pool bị nghẽn, **đổi mô hình giao tiếp không làm tài nguyên server tự nhanh hơn**. Phải phân tích độ trễ và hợp đồng trước khi thay đổi kiến trúc.

## 7. Mô hình `202 Accepted` + job resource: tách việc chờ và việc xử lý

Khi tác vụ tạo báo cáo mất vài phút, một lượt request–response có thể **chỉ xác nhận server đã tiếp nhận**:

```http
POST /v1/reports HTTP/1.1
Host: api.shop.example
Content-Type: application/json
Accept: application/json
Idempotency-Key: report-2026-11-user7

{"month":"2026-11","format":"csv"}
```

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/jobs/J-42
Cache-Control: no-store

{"jobId":"J-42","status":"queued"}
```

**`202 Accepted` không xác nhận báo cáo đã tạo xong.** API ví dụ chọn cách trả ID job và URI theo dõi, nhưng HTTP không bắt buộc mọi response `202` phải chứa cùng schema hoặc `Location`. Những quy tắc ấy phải nằm trong hợp đồng API.

Client tiếp tục hỏi:

```http
GET /v1/jobs/J-42 HTTP/1.1
Host: api.shop.example
Accept: application/json

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"jobId":"J-42","status":"running","progress":60}
```

Khi hoàn thành, body có thể trở thành:

```json
{
  "jobId": "J-42",
  "status": "completed",
  "resultUrl": "/v1/reports/R-42/download"
}
```

### Chuỗi tương tác

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as API
    participant Q as Job store / queue
    participant W as Worker
    C->>A: POST /reports
    A->>Q: Ghi nhận job J-42 bền vững
    A-->>C: 202 Accepted + J-42
    W->>Q: Lấy job
    W->>W: Tạo báo cáo
    C->>A: GET /jobs/J-42
    A-->>C: 200 + running
    W->>Q: Cập nhật completed và kết quả
    C->>A: GET /jobs/J-42
    A-->>C: 200 + completed + resultUrl
```

Phần quyết định của thiết kế là **lưu công việc đủ bền trước khi cam kết đã nhận**. Nếu API trả `202` khi chỉ đặt job trong RAM rồi process chết, người dùng có thể có ID nhưng công việc mất. Cần quy định trạng thái `queued`, `running`, `completed`, `failed`, `cancelled` (nếu có), thời hạn lưu kết quả, quyền truy cập và xử lý job bị kẹt.

### Khi polling là lựa chọn hợp lý

Polling phù hợp khi client chủ động cần kiểm tra trạng thái, số tác vụ không quá lớn và chấp nhận phát hiện hoàn tất sau một khoảng trễ. Client nên:

1. Đọc trạng thái và ngừng ngay khi đạt trạng thái cuối.
2. Chờ một khoảng đủ lớn giữa các lần hỏi; có thể tăng dần khi chưa xong.
3. Đặt deadline tổng và giới hạn số lần hỏi.
4. Tôn trọng `Retry-After` nếu API trả gợi ý thích hợp.
5. Phân quyền truy cập tài nguyên job và không tiết lộ kết quả của người khác.

## 8. Durable queue: khi cần nhận việc ngay cả lúc worker chưa sẵn sàng

Một hệ thống xuất hóa đơn không nhất thiết bắt Order service gọi Billing service trực tiếp trong lúc tạo đơn. Order service có thể **ghi yêu cầu vào queue**, rồi worker xử lý khi đủ tài nguyên:

```mermaid
flowchart LR
    C["Client"] -->|HTTP POST /orders| O["Order API"]
    O -->|"Ghi đơn + sự kiện/giao việc an toàn"| Q[("Durable queue")]
    Q --> W["Billing worker"]
    W --> B[("Billing DB")]
    O -->|"201 Created hoặc 202 theo hợp đồng"| C
```

Với queue bền vững, một worker tạm dừng không nhất thiết khiến producer phải đợi nó xử lý xong. **Nhưng việc API trả cho client phải diễn đạt đúng mức đã cam kết**:

- `201 Created` có thể phù hợp nếu tài nguyên đơn đã thực sự được tạo, còn hóa đơn là bước sau.
- `202 Accepted` phù hợp nếu API chỉ tiếp nhận một công việc tạo đơn mà kết quả tạo đơn còn chưa chắc hoàn tất.
- Việc publisher được broker **ack đã nhận message** không đồng nghĩa **consumer đã hoàn thành nghiệp vụ**.

### Queue giải quyết gì và không giải quyết gì?

| Điểm mạnh | Chi phí/rủi ro phải quản lý |
|---|---|
| Tách producer khỏi việc worker đang online | Cần vận hành broker và theo dõi backlog |
| Có thể lưu công việc khi worker tạm ngừng | Cần chính sách lưu giữ, dung lượng và thông điệp lỗi |
| Điều tiết tốc độ xử lý ở consumer | Có thể tạo độ trễ và dữ liệu chưa nhất quán giữa dịch vụ |
| Retry khi xử lý tạm thời lỗi | Consumer có thể nhận lại message → cần **idempotent handler** |
| Mở rộng nhiều worker | Thứ tự xử lý và tranh chấp tài nguyên không tự bảo đảm |

Nhiều broker/kiểu subscription thường cung cấp **at-least-once delivery** theo cấu hình: một message có thể được gửi lại nếu ack bị mất hoặc consumer chết sau khi ghi dữ liệu nhưng trước khi ack. Consumer phải chấp nhận **duplicate**. “Exactly once” ở mức giao hàng hoặc xử lý toàn nghiệp vụ là bảo đảm phức tạp, không được tự suy ra chỉ từ việc dùng queue.

### Transactional outbox

Nếu Order API ghi đơn vào database rồi phát message sang broker bằng hai thao tác riêng, có cửa sổ lỗi: **đơn đã ghi nhưng sự kiện chưa phát**, hoặc sự kiện đã phát nhưng transaction đơn bị rollback. Mẫu **transactional outbox** giải quyết bằng cách ghi cả dữ liệu nghiệp vụ và bản ghi sự kiện vào **cùng một transaction database**, sau đó một relay chuyển sự kiện sang broker và có thể thử lại.

Relay vẫn có thể phát sự kiện trùng, nên consumer tiếp tục cần khử trùng lặp. Outbox tăng độ tin cậy việc phát sự kiện, nhưng không tạo một transaction nguyên tử xuyên mọi dịch vụ tiêu thụ.

## 9. Publish–subscribe: một sự kiện cho nhiều bên quan tâm

Khi đơn được thanh toán, nhiều dịch vụ có thể cần biết: giao hàng, hóa đơn, gửi email, analytics. Nếu Payment service gọi từng dịch vụ bằng HTTP theo thứ tự, nó trở thành nơi phụ thuộc trực tiếp vào từng bên.

Với publish–subscribe, Payment service phát sự kiện `OrderPaid`:

```mermaid
flowchart LR
    P["Payment service"] -->|"OrderPaid event"| E[("Event bus / topic")]
    E --> S["Shipping consumer"]
    E --> B["Billing consumer"]
    E --> N["Notification consumer"]
    E --> A["Analytics consumer"]
```

Những bên nhận có thể triển khai và mở rộng độc lập hơn, tùy loại broker. Nhưng một sự kiện có thể được nhận nhiều lần hoặc lệch thứ tự; producer và consumer phải có hợp đồng rõ:

```json
{
  "eventId": "evt_501_paid",
  "type": "OrderPaid",
  "version": 1,
  "occurredAt": "2026-11-29T08:00:00Z",
  "orderId": "O-501",
  "paymentId": "pay-71"
}
```

Đây là schema minh họa. Consumer cần phân biệt `eventId` (để tránh xử lý trùng) với `orderId` (định danh tài nguyên nghiệp vụ), xác thực nguồn, kiểm tra phiên bản schema và xử lý sự kiện đến trễ.

**Queue và pub-sub có thể cùng xuất hiện:** một topic phát cho nhiều nhóm consumer; trong mỗi nhóm, một queue hoặc cơ chế consumer group phân phối tải. Cụ thể phụ thuộc broker. Không được coi mọi broker đều có cùng bảo đảm thứ tự, lưu giữ hoặc replay.

### Event hay command?

Đây là khác biệt cần biết khi thiết kế:

- **Command:** “Hãy tạo hóa đơn cho đơn `O-501`”, thường có một bên chịu trách nhiệm thực hiện.
- **Event:** “Đơn `O-501` đã được thanh toán”, mô tả **điều đã xảy ra** và có thể được nhiều bên tiêu thụ.

Đặt tên message theo sự kiện đã xảy ra giúp giảm phụ thuộc vào ý định nội bộ của subscriber. Một event không nên có nghĩa “bên nhận phải làm X ngay lập tức” trừ khi hợp đồng quy định rõ trách nhiệm đó.

## 10. Webhook: nhận thông báo từ hệ thống khác qua HTTP

Webhook phù hợp với tích hợp **backend-to-backend** khi bên cung cấp dịch vụ chủ động gọi endpoint mà bên nhận đã đăng ký. Ví dụ cổng thanh toán gửi sự kiện kết quả về API của cửa hàng:

```mermaid
sequenceDiagram
    autonumber
    participant S as Cổng thanh toán
    participant W as Webhook endpoint cửa hàng
    participant D as Database / queue
    S->>W: POST /webhooks/payments + sự kiện
    W->>W: Kiểm tra chữ ký, thời gian, eventId
    W->>D: Ghi nhận sự kiện bền vững
    W-->>S: 204 No Content
    Note over D: Xử lý cập nhật đơn độc lập
```

Webhook **vẫn là HTTP request–response**, chỉ khác bên nào đóng vai client trong lời gọi callback. Hệ thống thanh toán (sender) là client đối với URL webhook của cửa hàng (receiver); receiver trả status để sender biết **việc giao sự kiện** thành công theo hợp đồng.

Một request mẫu:

```http
POST /webhooks/payments HTTP/1.1
Host: shop.example
Content-Type: application/json
X-Event-Id: evt_501_paid
X-Event-Timestamp: 1795939200
X-Signature: <signature>

{"eventId":"evt_501_paid","type":"OrderPaid","orderId":"O-501"}
```

Những header `X-*` chỉ là **quy ước ví dụ**, không phải header HTTP chuẩn chung cho mọi nhà cung cấp. Mỗi dịch vụ thanh toán có cơ chế chữ ký và định dạng event riêng.

### Nguyên tắc webhook an toàn

1. **Xác thực nguồn gửi:** kiểm tra chữ ký HMAC/chữ ký số theo tài liệu provider trên **raw body** và dữ liệu đã quy định; không tin header do bên ngoài tự khai.
2. **Chống replay:** kiểm tra timestamp, cửa sổ hợp lệ và `eventId` duy nhất.
3. **Chống xử lý trùng:** lưu sự kiện đã xử lý; provider có thể thử gửi lại cùng event khi không nhận ack.
4. **Ack nhanh sau khi nhận bền vững:** trả mã `2xx` theo hợp đồng sau khi đã đủ tin cậy để không làm mất sự kiện; đẩy xử lý dài vào job/queue.
5. **Dùng HTTPS và giới hạn dữ liệu:** không ghi secret vào log; kiểm tra kích thước và schema payload.
6. **Đừng tin thứ tự:** cùng một đơn có thể có nhiều event đến không theo thứ tự phát; cần kiểm tra trạng thái và quy tắc chuyển trạng thái hợp lệ.

**Một response `204` từ webhook có thể chỉ xác nhận receiver đã ghi nhận sự kiện**, chứ không phải đã hoàn tất toàn bộ xử lý hóa đơn hoặc giao hàng. Sender và receiver phải thống nhất ý nghĩa mã `2xx` và retry khi nhận `5xx`/timeout.

## 11. Polling và long polling: hai cách client hỏi cập nhật

**Polling thông thường:** client cứ một khoảng thời gian gửi `GET` hỏi trạng thái:

```text
GET /v1/jobs/J-42 → 200 {"status":"running"}
chờ
GET /v1/jobs/J-42 → 200 {"status":"running"}
chờ
GET /v1/jobs/J-42 → 200 {"status":"completed"}
```

Ưu điểm là đơn giản, dùng hạ tầng HTTP thông thường. Nhược điểm là nhiều request trả cùng một kết quả, đặc biệt khi polling rất ngắn hoặc có hàng nghìn client.

**Long polling:** client gửi request, server có thể giữ request mở trong một thời hạn để chờ thay đổi. Khi có thay đổi hoặc đến ngưỡng chờ, server trả response; client gửi request tiếp nếu vẫn muốn theo dõi. Nó vẫn dùng **các lượt request–response riêng**, nhưng giảm số lần gọi vô ích khi ít thay đổi.

| Tiêu chí | Polling ngắn | Long polling |
|---|---|---|
| Số request khi ít cập nhật | Có thể nhiều | Thường ít hơn |
| Độ trễ nhận thay đổi | Phụ thuộc chu kỳ | Có thể thấp hơn khi server trả ngay lúc đổi |
| Server giữ request lâu | Không cần | Có, cần quản lý timeout và tài nguyên |
| Triển khai client | Dễ | Cần điều khiển vòng request và reconnect |
| Hạ tầng proxy | Thường đơn giản | Phải kiểm tra timeout và buffer ở proxy |

Trong cả hai cách, client cần giới hạn số request đồng thời, không để hai vòng polling cùng chạy sau một lần reconnect, và dừng khi người dùng rời màn hình hoặc công việc đạt trạng thái cuối.

## 12. SSE: server gửi nhiều cập nhật trên một HTTP response

Với tiến độ báo cáo cần cập nhật lên browser, **Server-Sent Events (SSE)** cho phép server gửi các sự kiện theo luồng một chiều đến client:

```http
GET /v1/jobs/J-42/events HTTP/1.1
Host: api.shop.example
Accept: text/event-stream

```

Response rút gọn:

```http
HTTP/1.1 200 OK
Content-Type: text/event-stream
Cache-Control: no-cache

id: 101
event: progress
data: {"jobId":"J-42","progress":35}

id: 102
event: progress
data: {"jobId":"J-42","progress":80}

id: 103
event: completed
data: {"jobId":"J-42","resultUrl":"/v1/reports/R-42/download"}

```

Trong SSE, body **không phải một JSON duy nhất**; nó là chuỗi record theo định dạng `text/event-stream`, mỗi record tách bằng dòng trống. Kết nối có thể tồn tại lâu, và client xử lý sự kiện theo thời gian mà không cần chờ response kết thúc.

Browser có API `EventSource`:

```javascript
const source = new EventSource("/v1/jobs/J-42/events");

source.addEventListener("progress", event => {
  const data = JSON.parse(event.data);
  console.log("Tiến độ:", data.progress);
});

source.addEventListener("completed", event => {
  const data = JSON.parse(event.data);
  console.log("Tải báo cáo tại:", data.resultUrl);
  source.close();
});

source.onerror = () => {
  console.log("Kết nối SSE gián đoạn; kiểm tra chính sách reconnect");
};
```

**SSE phù hợp với luồng server → client** như tiến độ, giá thời gian thực hoặc thông báo. Với browser, `EventSource` có cơ chế reconnect theo quy định; server có thể dùng event ID và xử lý `Last-Event-ID` để hỗ trợ tiếp tục, nhưng **replay sự kiện cũ không tự tồn tại** nếu backend không lưu chúng. Cần xem xét xác thực/cookie, giới hạn kết nối, buffering ở proxy, heartbeat và chính sách hủy khi client rời trang.

SSE là ví dụ rõ nhất cho thấy **HTTP không chỉ dùng cho một response JSON ngắn**.

## 13. WebSocket: khi hai chiều cần trao đổi thường xuyên

Khi ứng dụng có chat, bảng điều khiển cộng tác hoặc trò chơi thời gian thực, cả client lẫn server có thể cần chủ động gửi thông điệp mà không tạo một HTTP request mới cho từng thay đổi. **WebSocket** cung cấp kênh truyền thông hai chiều sau khi kết nối được thiết lập bằng cơ chế thích hợp.

```mermaid
sequenceDiagram
    autonumber
    participant C as Browser
    participant S as WebSocket server
    C->>S: Thiết lập WebSocket qua HTTP handshake
    S-->>C: Kết nối WebSocket được chấp nhận
    C->>S: Message: subscribe order O-501
    S-->>C: Message: payment_pending
    S-->>C: Message: payment_completed
    C->>S: Message: acknowledge update
```

| Tiêu chí | HTTP request–response thông thường | SSE | WebSocket |
|---|---|---|---|
| Hướng giao tiếp chính | Client yêu cầu, server phản hồi | Server → client trên response streaming | Hai chiều |
| Vòng đời | Thông thường từng exchange; có thể tái sử dụng kết nối | HTTP response mở lâu | Kênh hai chiều duy trì lâu |
| Browser API thường gặp | `fetch` | `EventSource` | `WebSocket` |
| Trường hợp phù hợp | Tra cứu, tạo tài nguyên, lệnh ngắn | Tiến độ, feed, thông báo | Chat, cộng tác, tương tác hai chiều tần suất cao |
| Bảo đảm nhận đủ khi mất kết nối | Không tự có cho nghiệp vụ | Cần thiết kế replay nếu yêu cầu | Cần thiết kế ack/replay nếu yêu cầu |

WebSocket **không mặc nhiên giải quyết lưu bền, thứ tự nghiệp vụ xuyên reconnect, bảo mật hay exactly-once**. Cần xác thực handshake, phân quyền từng loại thông điệp, quản lý kết nối, heartbeat, reconnect, giới hạn tốc độ và cách đồng bộ lại trạng thái khi client online trở lại.

## 14. HTTP streaming và các nội dung lớn

Không phải mọi luồng dữ liệu cần SSE hay WebSocket. Khi server xuất một tệp lớn, client có thể nhận **các phần body của một HTTP response** dần dần. Ví dụ tải báo cáo:

```http
GET /v1/reports/R-42/download HTTP/1.1
Host: api.shop.example
Accept: text/csv

```

```http
HTTP/1.1 200 OK
Content-Type: text/csv; charset=utf-8
Content-Disposition: attachment; filename="report.csv"

orderId,total
O-501,240000
O-502,120000
```

Đoạn trên biểu diễn nội dung minh họa, **không mô tả nguyên văn cơ chế truyền các chunk**. Với HTTP/1.1, đóng khung body có thể dùng content length hoặc chunked transfer encoding theo quy tắc; với HTTP/2 và HTTP/3 là các frame của stream. Một ứng dụng có thể đọc và xử lý dữ liệu tăng dần thay vì giữ toàn bộ tệp trong bộ nhớ.

Streaming cần chú ý **backpressure**, bộ nhớ, timeout, hủy, lỗi giữa chừng, xác minh tính toàn vẹn và cách tiếp tục tải nếu giao thức/hợp đồng hỗ trợ. **Đọc dần body** không đồng nghĩa server đã tách xử lý thành job nền: một HTTP response có thể được stream ngay khi server đang tạo dữ liệu.

## 15. Thiết kế deadline, timeout và retry theo từng mắt xích

Chọn mô hình giao tiếp phải tính cả **thời gian chờ có thể chấp nhận**:

```mermaid
flowchart LR
    C["Client deadline"] --> G["Gateway timeout"]
    G --> A["Application budget"]
    A --> D["Database / downstream budget"]
```

Trong một lời gọi đồng bộ, nếu gateway chỉ đợi một khoảng ngắn nhưng worker cần vài phút thì client có thể nhận `504 Gateway Timeout` trước khi server hoàn tất. Khi đó `202` + job resource thường rõ ràng hơn việc kéo dài timeout vô hạn.

Một vài quy tắc thực hành:

- **Timeout kết nối** và **timeout toàn request** không nhất thiết là một. Đặt deadline tổng và phân bổ budget cho downstream.
- **Retry có điều kiện:** `GET` thường có tính idempotent; `POST` tạo đơn cần chống trùng hoặc tra cứu kết quả trước khi thử lại.
- **Exponential backoff + jitter:** tránh nhiều client retry đồng loạt làm server quá tải.
- **Circuit breaker/bulkhead** có thể giảm lan truyền lỗi trong chuỗi phụ thuộc trực tiếp; cấu hình phải dựa trên hành vi thực tế.
- **Queue backlog và age** cũng là dạng độ trễ; tách xử lý không làm biến mất trách nhiệm đáp ứng SLA.
- **Giới hạn concurrency** ở client, broker và worker để tránh đẩy quá nhiều yêu cầu vào downstream.

### Phân biệt có response và không có response

| Quan sát | Điều biết chắc | Rủi ro |
|---|---|---|
| `200 OK` cho `GET` | Server/cache trả representation theo HTTP | Body vẫn cần kiểm tra schema và độ mới |
| `201 Created` cho `POST` | Server báo tài nguyên đã được tạo | Bước nghiệp vụ sau có thể còn chờ |
| `202 Accepted` | Server đã tiếp nhận yêu cầu xử lý | Công việc cuối cùng có thể thất bại |
| `409 Conflict` | Server từ chối do xung đột trạng thái theo API | Cần làm mới dữ liệu/giải quyết xung đột |
| `429 Too Many Requests` | Bị giới hạn tốc độ | Cần giảm tốc và cân nhắc `Retry-After` |
| `503 Service Unavailable` | Có HTTP response báo dịch vụ tạm không sẵn sàng | Retry quá dồn có thể làm trầm trọng sự cố |
| `504 Gateway Timeout` | Gateway đã gửi HTTP response vì chờ upstream quá lâu | Upstream có thể đã thực hiện một phần hoặc toàn bộ |
| Client timeout, DNS/TLS lỗi | Có thể **không có HTTP status** | Không thể kết luận request đã đến server hoặc đã xử lý chưa |
| Broker ack message | Broker đã chấp nhận message theo semantics của broker | Consumer chưa chắc hoàn tất |

**HTTP không tự bảo đảm exactly-once** dù dùng request–response hay webhook. Broker cũng không tự làm nghiệp vụ exactly-once. Với lệnh quan trọng, cần thiết kế transaction, idempotency, khả năng tra cứu trạng thái và cơ chế đối soát phù hợp.

## 16. Cache, content negotiation và redirect vẫn ảnh hưởng việc lựa chọn

Ba cơ chế HTTP thường khiến việc đo và hiểu một lời gọi bị sai:

### Cache có thể trả lời mà không gọi origin

Response `GET` có:

```http
Cache-Control: private, max-age=30
ETag: "p42-v4"
```

Nếu bản cache đủ fresh, client có thể nhận representation từ cache. Khi cần xác thực lại:

```http
GET /v1/products/P-42?currency=VND HTTP/1.1
Host: api.shop.example
Accept: application/json
If-None-Match: "p42-v4"

```

Nếu bản tương ứng chưa đổi, server trả `304 Not Modified` **không có body** và cache dùng lại bản đã lưu. `no-cache` cho phép lưu nhưng phải xác thực trước khi dùng, khác `no-store` là không lưu. Cache thường phù hợp với các yêu cầu đọc, nhưng không được dùng thay thế kiểm tra tồn kho khi tạo đơn.

### Content negotiation thay đổi representation được nhận

Request `Accept: application/json` và `Accept-Language: vi` có thể nhận JSON tiếng Việt; một client khác chọn `text/html` nếu server hỗ trợ. Server khai báo `Content-Type` của nội dung thực trả và có thể dùng `Vary` để cache phân biệt biến thể. `406 Not Acceptable` và `415 Unsupported Media Type` giải quyết những vấn đề khác nhau: định dạng **response client muốn nhận** so với định dạng **request body server chấp nhận**.

### Redirect có thể tạo thêm request

Response `307 Temporary Redirect` cùng `Location` yêu cầu client giữ method/body nếu theo chuyển hướng; `308` tương tự nhưng là chuyển lâu dài. `303 See Other` thường dẫn tới một `GET`. Khi tự theo redirect, thư viện có thể phát nhiều request trước khi ứng dụng nhận kết quả cuối. Với `POST` hoặc credential, phải kiểm soát redirect và không chuyển token sang origin không đáng tin cậy.

**Không nên đổi sang queue chỉ vì nhìn thấy hai request trên Network tab:** một lượt gọi ở cấp ứng dụng có thể kèm redirect, CORS preflight hoặc cache revalidation. Cần phân tích bản chất các request đó trước.

## 17. Một kiến trúc phối hợp: HTTP, queue, webhook và SSE

Hãy tổng hợp thành quy trình đặt hàng, thanh toán và cập nhật trạng thái:

```mermaid
sequenceDiagram
    autonumber
    actor U as Khách hàng
    participant C as Browser
    participant O as Order API
    participant Q as Event queue
    participant P as Payment provider
    participant W as Webhook receiver
    U->>C: Nhấn đặt hàng
    C->>O: POST /v1/orders
    O-->>C: 201 + O-501 pending_payment
    O->>Q: OrderCreated
    Note over Q: Worker xử lý bước tiếp theo
    P->>W: POST webhook OrderPaid
    W->>Q: Ghi sự kiện thanh toán
    W-->>P: 204 sau khi nhận bền vững
    Q->>O: Consumer cập nhật trạng thái đơn
    C->>O: GET /v1/orders/O-501 hoặc subscribe SSE
    O-->>C: Trạng thái paid
    C-->>U: Hiển thị thanh toán thành công
```

Trong luồng này, mỗi mô hình có nhiệm vụ riêng:

| Bước | Mô hình | Vì sao |
|---|---|---|
| Đọc và tạo đơn | HTTP request–response | Client cần ID và kết quả khởi tạo tài nguyên nhanh |
| Xử lý công việc nội bộ sau tạo đơn | Queue/event | Tránh chờ tất cả dịch vụ phụ thuộc trong request tạo đơn |
| Nhận kết quả từ cổng thanh toán | Webhook qua HTTPS | Provider chủ động thông báo cho backend cửa hàng |
| Cập nhật ứng dụng đang mở | Polling hoặc SSE | Browser biết trạng thái cuối mà không tự đoán từ response tạo đơn |
| Kiểm tra sau khi browser mất kết nối | `GET /v1/orders/O-501` | Truy vấn resource hiện tại là nguồn để đồng bộ lại |

**Điểm then chốt:** muốn trả lời người dùng “đã thanh toán thành công”, ứng dụng cần một kết quả đáng tin cậy từ trạng thái thanh toán/đơn hàng. Không được suy diễn từ việc `POST /orders` đã trả `201` hay webhook gửi đi mà chưa được đối chiếu.

Với sơ đồ hệ thống, cũng cần chốt ranh giới transaction, ai sở hữu trạng thái, phương án event trùng, hủy đơn, bồi hoàn và đối soát khi hai dịch vụ không đồng bộ.

## 18. Thực hành Java: nhận HTTP response nhanh, rồi theo dõi job

Ví dụ sau dùng Java 11+ `HttpClient` và giả sử API `POST /v1/reports` trả `202` với `Location` trỏ tới URI job. Code chỉ minh họa **đọc status và header đúng ngữ nghĩa**, không thực sự gọi được miền `api.shop.example`.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class AsyncJobStarter {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        URI endpoint = URI.create("https://api.shop.example/v1/reports");
        HttpRequest request = HttpRequest.newBuilder(endpoint)
            .timeout(Duration.ofSeconds(10))
            .header("Accept", "application/json")
            .header("Content-Type", "application/json")
            .POST(HttpRequest.BodyPublishers.ofString(
                "{\"month\":\"2026-11\",\"format\":\"csv\"}"))
            .build();

        // Cách gọi blocking ở client vẫn có thể nhận job chạy nền ở server.
        HttpResponse<String> response =
            client.send(request, HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() == 202) {
            String location = response.headers()
                .firstValue("Location")
                .orElseThrow(() ->
                    new IllegalStateException("API không trả URI job"));

            URI jobUri = endpoint.resolve(location);
            System.out.println("Đã nhận job. URI theo dõi: " + jobUri);
            // Lưu URI và dùng GET theo chu kỳ hợp lý; không polling vô hạn.
        } else {
            System.out.println("HTTP status: " + response.statusCode());
            System.out.println("Body: " + response.body());
        }
    }
}
```

Trong Java:

- `client.send()` **chặn thread gọi** cho đến khi lời gọi kết thúc, nhưng một response `202` cho phép nghiệp vụ phía server **tiếp tục chạy nền**.
- `client.sendAsync()` trả `CompletableFuture` và cho phép chương trình tiếp tục làm việc trong lúc chờ response. Thay cách chờ không làm thay đổi ý nghĩa `202`.
- Nếu server trả `404/409/503`, Java thông thường vẫn trả `HttpResponse` chứa status; với DNS/TLS/timeout, lời gọi có thể ném exception.
- Khi resolve `Location` cho request theo dõi, ứng dụng thật phải kiểm tra đích, phân quyền và không gửi credential tới origin lạ.

Nếu request `POST` tạo job bị timeout **trước khi nhận `202`**, client cần cơ chế tra cứu bằng mã yêu cầu hoặc idempotency để tránh tạo hai job giống nhau. Không tự động gửi lại vô hạn.

## 19. Thực hành bằng curl và Developer Tools

Các endpoint dưới đây **chỉ là ví dụ**, không phải hệ thống thật. Khi thực hành, thay bằng môi trường được phép sử dụng.

**Tra cứu sản phẩm và xem status/header/body:**

```bash
curl -i 'https://api.shop.example/v1/products/P-42?currency=VND' \
  -H 'Accept: application/json'
```

**Bắt đầu một job:**

```bash
curl -i 'https://api.shop.example/v1/reports' \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  -H 'Idempotency-Key: report-demo-42' \
  --data '{"month":"2026-11","format":"csv"}'
```

**Hỏi trạng thái job theo URI đã nhận:**

```bash
curl -i 'https://api.shop.example/v1/jobs/J-42' \
  -H 'Accept: application/json'
```

`curl -i` hiển thị status và headers, bao gồm `Location`, `Retry-After` nếu có. `curl -v` hỗ trợ quan sát thêm việc kết nối, TLS, HTTP version và redirect; phải che token/cookie trước khi chia sẻ log.

Trong Network panel của browser, hãy xem một lượt thao tác thực sự tạo bao nhiêu request: khởi tạo công việc, polling, CORS preflight, redirect, tải representation hay kết nối SSE. Kiểm tra timing, status và Response/Preview để hiểu vì sao UI đang “Đang xử lý” dù request đầu đã trả `202`.

### Ba chỉ số nên đo

| Chỉ số | Cho biết | Tại sao quan trọng |
|---|---|---|
| **HTTP response latency** | Thời gian từ request đến response của một lượt | Giúp thấy API hỏi–đáp có đáp ứng deadline không |
| **End-to-end completion latency** | Thời gian từ lúc client yêu cầu tới khi nghiệp vụ thực sự hoàn thành | Với `202`/queue, có thể lớn hơn nhiều lần response latency |
| **Queue depth / oldest message age** | Số công việc chờ và độ tuổi message cũ nhất | Giúp phát hiện backlog ngay cả khi API trả `202` rất nhanh |

Đối với webhook/event, cũng nên theo dõi tỷ lệ xử lý trùng, retry, dead-letter và độ trễ từ khi sự kiện xảy ra đến khi consumer cập nhật trạng thái.

## 20. Lỗi kiến trúc thường gặp

| Cách hiểu hoặc lựa chọn sai | Vì sao gây vấn đề | Hướng sửa |
|---|---|---|
| “Mọi tương tác đều phải dùng REST API và chờ kết quả cuối.” | Tác vụ dài giữ kết nối, dễ timeout | Chỉ giữ request cho phần cần phản hồi ngay; tách job nếu cần |
| “Đã dùng `sendAsync()` thì server xử lý nền.” | Async ở client chỉ đổi cách chờ | Thiết kế `202`/queue/job ở server nếu thật sự cần |
| “Trả `202` có nghĩa xong việc.” | `202` chỉ xác nhận đã tiếp nhận | Cung cấp job ID và trạng thái cuối |
| “Queue bảo đảm chỉ xử lý một lần.” | Delivery/ack có thể gây duplicate | Idempotent consumer, transaction và đối soát |
| “Webhook trả `204` nghĩa mọi downstream đã xử lý xong.” | Thường chỉ ack sự kiện đã được nhận | Định nghĩa rõ hợp đồng ack và xử lý nền |
| “SSE/WebSocket luôn lưu lịch sử sự kiện.” | Kết nối sống không tự tạo log bền | Thiết kế event ID, replay/resync nếu cần |
| “Polling 100 ms càng tốt.” | Tăng tải và request dư | Điều tiết chu kỳ/backoff, đo nhu cầu thực |
| “Dùng streaming là khỏi cần timeout.” | Kết nối dài vẫn có thể ngắt | Heartbeat, reconnect, giới hạn tài nguyên |
| “Client timeout tức là server chưa ghi dữ liệu.” | Response có thể mất sau commit | Truy vấn trạng thái/chống lặp |
| “Đẩy qua queue là hệ thống chắc chắn nhanh hơn.” | Thời gian xử lý và backlog vẫn tồn tại | Đo latency end-to-end, công suất và SLA |

## 21. Bài tập tình huống và gợi ý đáp án

### Tình huống A — tra cứu tồn kho

Trang sản phẩm cần hiển thị giá và số lượng, server thường trả trong một khoảng ngắn. Nên bắt đầu với mô hình nào?

**Gợi ý:** HTTP `GET` request–response. Có thể cache theo chính sách, nhưng phải kiểm tra lại điều kiện tồn kho ở bước đặt hàng. Chọn timeout, xử lý `404/5xx` và schema.

### Tình huống B — tạo báo cáo 10 phút

Người dùng yêu cầu báo cáo, đóng trình duyệt rồi hôm sau quay lại tải. Có nên giữ một HTTP request mở 10 phút?

**Gợi ý:** Thường nên dùng `202 Accepted` + job ID lưu bền + endpoint tra cứu kết quả; queue/worker nếu cần. Client đóng trình duyệt không làm mất job. Phải có trạng thái thất bại/hết hạn.

### Tình huống C — một sự kiện cho bốn dịch vụ

Sau thanh toán, hệ thống cần thông báo Shipping, Billing, Email và Analytics; các dịch vụ có thể offline khác thời điểm.

**Gợi ý:** Publish–subscribe/event bus có lưu giữ phù hợp hoặc cơ chế fan-out bền vững. Thiết kế version schema, idempotent consumer, retry và quan sát backlog.

### Tình huống D — đối tác thanh toán báo kết quả

Cổng thanh toán không biết khi nào khách còn mở browser; cửa hàng cần nhận kết quả thanh toán đáng tin cậy.

**Gợi ý:** Webhook HTTPS giữa hai backend có thể phù hợp. Xác minh chữ ký, chống replay/trùng, ghi nhận bền vững, ack nhanh rồi xử lý nền. Browser hỏi trạng thái đơn hoặc nhận SSE sau đó.

### Tình huống E — cập nhật tiến độ trên browser

Server chỉ cần đẩy thông báo tiến độ cho browser mỗi khi phần trăm thay đổi; browser không phải gửi dữ liệu hai chiều liên tục.

**Gợi ý:** SSE là một lựa chọn phù hợp. Polling vẫn có thể đủ nếu tần suất thấp; WebSocket không bắt buộc chỉ để nhận cập nhật một chiều.

### Tình huống F — chat hai chiều

Client cần gửi và nhận thông điệp liên tục với độ trễ thấp.

**Gợi ý:** WebSocket có thể thích hợp; nhưng cần thiết kế xác thực, ack, reconnect và đồng bộ lịch sử nếu nghiệp vụ đòi tin nhắn không mất.

### Tình huống G — timeout sau đặt hàng

Client gọi `POST /orders`, server tạo đơn rồi response bị mất. Chuyển từ blocking sang `sendAsync()` có loại bỏ trùng đơn không?

**Gợi ý:** Không. Cách chờ ở client không thay đổi việc request có thể đã commit. Cần idempotency key được server hỗ trợ hoặc tra cứu trạng thái trước khi gửi lại.

### Tình huống H — webhook nhận trùng

Receiver đã ghi sự kiện rồi crash trước khi trả `204`. Provider gửi lại cùng event.

**Gợi ý:** Đây là hành vi có thể xảy ra trong cơ chế retry. Receiver cần lưu/deduplicate theo `eventId`, trả ack đúng hợp đồng và không thực hiện nghiệp vụ trùng.

### Tình huống I — `202` rất nhanh nhưng khách vẫn chờ lâu

API khởi tạo job luôn trả trong 50 ms; báo cáo đôi lúc cần một giờ do backlog. API có đạt yêu cầu người dùng không?

**Gợi ý:** Không thể chỉ nhìn HTTP latency. Cần đo thời gian hoàn tất end-to-end, queue age, công suất worker và cam kết SLA.

### Tình huống J — một request cần hai dịch vụ

Để trả giá cuối, Order API phải hỏi khuyến mãi và kho. Khi một downstream gặp lỗi, có nên trả thành công giả?

**Gợi ý:** Chỉ dùng fallback nếu nghiệp vụ cho phép và hợp đồng công bố. Nếu kết quả bắt buộc mà không thể xác minh, trả lỗi hoặc chấp nhận xử lý nền với trạng thái rõ ràng; không suy diễn “đã đặt hàng thành công”.

## 22. Checklist chọn mô hình giao tiếp

1. **Kết quả tức thời:** client có cần biết thành công/thất bại ngay để đi tiếp không?
2. **Deadline:** thời gian xử lý có ổn định trong ngân sách timeout của client, gateway và downstream không?
3. **Khả dụng:** bên nhận có cần online khi request đến không, hay phải lưu việc để xử lý sau?
4. **Số bên nhận:** một consumer hay nhiều subscriber độc lập?
5. **Hướng dữ liệu:** hỏi–đáp, một chiều server → client, hai chiều liên tục hay thông báo backend-to-backend?
6. **Độ bền:** công việc/sự kiện có cần persist, replay, retry, dead-letter và đối soát không?
7. **Ngữ nghĩa kết quả:** `200/201/202`, job status, broker ack và webhook `2xx` đang xác nhận điều gì?
8. **An toàn khi lặp:** có idempotency, deduplication, version schema và điều kiện chuyển trạng thái đúng không?
9. **HTTP semantics:** URL, method, headers, body, content negotiation, cache, redirect và phân quyền đã đúng hợp đồng chưa?
10. **Lỗi truyền tải:** có phân biệt HTTP response với DNS/TLS/timeout không có response; có phương án tra cứu trạng thái khi kết quả mơ hồ không?
11. **Tải và vận hành:** có giới hạn concurrency, backlog, connection/stream, heartbeat, backpressure và log/trace không lộ bí mật không?
12. **Quan sát nghiệp vụ:** có đo thời gian hoàn tất **end-to-end**, không chỉ thời gian trả HTTP response không?

**Điểm cần ghi nhớ:** dùng **HTTP request–response** khi một client cần kết quả rõ ràng từ một server trong thời hạn chờ hợp lý. Khi công việc dài, có thể **trả `202` rồi theo dõi job**; khi phải nhận việc bền vững hoặc phát sự kiện tới nhiều bên, cân nhắc **queue và publish–subscribe**; khi cần đẩy kết quả, cân nhắc **webhook, SSE hoặc WebSocket** theo hướng và kiểu client. Những mô hình này không loại trừ nhau. Điều quyết định là hợp đồng về **thời điểm nào đã nhận, thời điểm nào thực sự hoàn tất, cách xử lý lặp, và cách khôi phục khi mạng hoặc một dịch vụ thất bại**.
