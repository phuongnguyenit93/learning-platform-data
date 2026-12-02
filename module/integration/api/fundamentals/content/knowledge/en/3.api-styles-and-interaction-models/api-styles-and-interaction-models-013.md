# Tiêu chí chọn kiểu tương tác theo môi trường, độ trễ và mức độ liên kết

Trong một hệ thống tích hợp, không phải mọi trao đổi đều cần cùng một cách gọi API. Khi người dùng mở trang chi tiết đơn hàng, họ cần phản hồi nhanh; khi hệ thống xuất báo cáo lớn, người dùng có thể nhận mã theo dõi rồi tải kết quả sau; khi đơn hàng thay đổi trạng thái, nhiều hệ thống khác có thể cần được thông báo. Dùng duy nhất một mô hình cho tất cả thường khiến hệ thống quá phụ thuộc vào nhau hoặc trở nên phức tạp không cần thiết.

Bài học thuộc chương **Các kiểu API và mô hình tương tác**, trong module `INTEGRATION_API_FUNDAMENTALS` về thiết kế API như hợp đồng giao tiếp giữa các hệ thống. Mục tiêu là biết cách **chọn mô hình tương tác theo môi trường triển khai, độ trễ mà nghiệp vụ chấp nhận và mức độ liên kết giữa các hệ thống**, đồng thời cân nhắc bảo mật, độ tin cậy, hiệu năng và tính tương thích của hợp đồng.

## 1. Phân biệt mô hình tương tác với công nghệ API

Trước khi lựa chọn, cần phân biệt ba quyết định:

| Quyết định | Câu hỏi | Ví dụ |
|---|---|---|
| **Mô hình tương tác** | Ai chủ động giao tiếp, có chờ kết quả không, dữ liệu được trả một lần hay liên tục? | Request–response, async job, event pub/sub, streaming |
| **Phong cách giao diện** | Khả năng công bố tổ chức theo tài nguyên, hàm hoặc truy vấn? | REST theo tài nguyên, RPC, GraphQL |
| **Giao thức và định dạng** | Thông điệp được truyền và mã hóa bằng gì? | HTTP, WebSocket, message broker, JSON, Protobuf |

REST thường gắn với các thao tác HTTP trên tài nguyên, nhưng một HTTP API cũng có thể **nhận một công việc bất đồng bộ** và trả `202 Accepted`. gRPC hỗ trợ cả unary RPC lẫn streaming; GraphQL query/mutation thường theo request–response nhưng subscription có thể truyền cập nhật theo những cơ chế khác nhau. **Tên công nghệ không quyết định hoàn toàn kiểu tương tác.**

Một hệ thống bán hàng có thể đồng thời dùng HTTP GET để hiển thị tồn kho, async job để xuất báo cáo, broker để phát sự kiện xác nhận đơn và SSE để cập nhật bảng điều khiển. Sự nhất quán cần nằm ở **ý nghĩa và hợp đồng của từng tương tác**, không nhất thiết ở việc tất cả đều dùng cùng giao thức.

## 2. Các lựa chọn thường gặp

| Kiểu tương tác | Cách hoạt động | Phù hợp khi | Điều cần lưu ý |
|---|---|---|---|
| **Đồng bộ request–response** | Client yêu cầu và chờ phản hồi trong lần gọi | Tra cứu nhanh, quyết định cần ngay | Timeout, phụ thuộc khả dụng, lỗi dây chuyền |
| **Async job** | Client yêu cầu; server tiếp nhận và xử lý sau; client theo dõi kết quả | Xử lý lâu, xuất báo cáo, nhập dữ liệu lớn | Trạng thái, hủy, lỗi cuối, idempotency |
| **Polling** | Client chủ động hỏi định kỳ | Cập nhật không quá gấp, client không nhận được callback | Request dư, nhịp polling, rate limit |
| **Webhook** | Server chủ động POST sự kiện đến URL đăng ký của đối tác | Thông báo cho đối tác có endpoint nhận | Xác minh nguồn, retry, chống replay, duplicate |
| **Publish–subscribe** | Producer phát sự kiện đến broker; nhiều consumer nhận | Phân phối thay đổi đến nhiều dịch vụ | Broker, lag, ordering, schema, delivery |
| **Server streaming / SSE** | Server gửi nhiều bản tin trên kết nối do client mở | Dashboard, cập nhật một chiều liên tục | Mất kết nối, resume, proxy, giới hạn tài nguyên |
| **WebSocket / hai chiều** | Client và server trao đổi thông điệp liên tục | Chat, cộng tác, điều khiển tương tác | Session, auth, heartbeat, đồng bộ lại |
| **Batch / file exchange** | Trao đổi dữ liệu theo đợt hoặc theo lịch | Đối soát, dữ liệu lớn, hệ thống legacy | Cutoff, schema, đối soát, chậm theo lô |

Hai khái niệm thường bị nhầm:

- **Đồng bộ** mô tả việc người gọi chờ phản hồi. Bên trong server vẫn có thể dùng code bất đồng bộ.
- **Bất đồng bộ** không đồng nghĩa “không cần trả response”. Server có thể phản hồi ngay rằng công việc **đã được tiếp nhận**, còn kết quả nghiệp vụ sẽ có sau.

Các mô hình còn có thể kết hợp: HTTP tạo tác vụ, polling theo dõi trạng thái, webhook báo hoàn tất; GET lấy dữ liệu ban đầu, SSE cập nhật phần thay đổi.

## 3. Trục thứ nhất: môi trường triển khai và đặc tính mạng

Kiến trúc cần bắt đầu từ điều kiện thực tế của hai bên giao tiếp.

| Môi trường | Ràng buộc thường gặp | Hướng tiếp cận |
|---|---|---|
| **Trình duyệt web** | CORS, vòng đời tab, giới hạn kết nối từ proxy, công cụ sẵn có | HTTP thông thường; SSE cho push một chiều, WebSocket cho hai chiều nếu cần |
| **Ứng dụng di động** | Mạng gián đoạn, chuyển Wi‑Fi/4G, ứng dụng chạy nền bị hạn chế, pin | Yêu cầu ngắn, retry có kiểm soát, đồng bộ lại sau khi online |
| **Microservice nội bộ** | Kiểm soát SDK/hạ tầng nhưng vẫn có timeout và lỗi phân tán | HTTP/gRPC cho truy vấn ngắn; broker/queue cho nền hoặc phân phối event |
| **Đối tác B2B bên ngoài** | Firewall/NAT, chính sách chứng thực, endpoint hoạt động giờ giới hạn | HTTP API, webhook khi nhận được inbound, hoặc batch |
| **Thiết bị edge/IoT** | Băng thông ít, offline dài, bộ nhớ hạn chế | Buffer, gửi theo lô, publisher phù hợp thiết bị |
| **Hệ thống legacy** | Chỉ hỗ trợ file/SFTP hoặc lịch cố định | Batch với hợp đồng cột, định dạng, đối soát và xử lý lỗi |

**Điều kiện kết nối chiều ngược** thường quyết định phương án. Nếu đối tác nằm sau firewall và không thể mở endpoint nhận, webhook trực tiếp không khả thi nếu không có hạ tầng trung gian phù hợp. Đối tác có thể polling trạng thái hoặc lấy file theo lịch.

**Kết nối dài** cũng phải kiểm tra thực tế: proxy hoặc load balancer có thể đóng kết nối rảnh; điện thoại có thể bị hệ điều hành ngừng chạy nền; consumer phải hỗ trợ reconnect và lấy lại trạng thái khi quay lại.

Cần hỏi trước khi chọn:

1. Ai có quyền mở kết nối tới ai? Có NAT, firewall hoặc CORS không?
2. Client có thể giữ kết nối hàng phút/giờ không?
3. Đường truyền có giới hạn dung lượng, chi phí, độ trễ hoặc thời gian offline không?
4. Hạ tầng có hỗ trợ broker, gRPC, SSE/WebSocket và cơ chế quan sát chúng không?
5. Ai vận hành và nâng cấp SDK, gateway, certificate và hệ thống thông điệp?

Không có quy tắc “mạng nội bộ bắt buộc gRPC” hoặc “mobile phải WebSocket”. Nhu cầu nghiệp vụ và khả năng vận hành quyết định lựa chọn.

## 4. Trục thứ hai: loại độ trễ mà nghiệp vụ quan tâm

Từ “nhanh” thường che giấu ba yêu cầu khác nhau:

1. **Độ trễ phản hồi (response latency):** từ lúc client bắt đầu yêu cầu tới lúc nhận phản hồi, thường theo p50/p95/p99.
2. **Độ trễ hoàn tất (completion latency):** từ lúc yêu cầu được tiếp nhận tới lúc công việc nghiệp vụ thực sự xong.
3. **Độ trễ lan truyền / độ mới (propagation latency, freshness):** từ lúc dữ liệu nguồn thay đổi tới lúc consumer nhìn thấy thay đổi.

Ví dụ API xuất báo cáo trả `202 Accepted` sau 100 ms có **response latency thấp** nhưng báo cáo có thể chưa hoàn tất sau 5 phút. Nếu service phát sự kiện ngay lập tức mà consumer tồn đọng 20.000 message, **độ trễ lan truyền** vẫn cao.

### Ngân sách của yêu cầu đồng bộ

Một request đi qua các thành phần:

```text
Client → Network → Gateway/Auth → Service → Dependencies → Response
```

Độ trễ đầu cuối chịu ảnh hưởng của từng thành phần, các lời gọi tuần tự, thời gian serialize và hàng đợi. Nếu một service chờ nhiều dependency, độ trễ đuôi của cả chuỗi có thể vượt thời gian cho phép, ngay cả khi mỗi dependency thường khá nhanh.

Không nên chọn một ngưỡng cứng như “trên hai giây phải bất đồng bộ”. Hãy đặt SLO thực tế từ hành trình người dùng và giới hạn mạng, rồi đo bằng p95/p99 thay vì trung bình đơn lẻ.

| Nhu cầu | Chỉ tiêu quan trọng | Mô hình cần đánh giá |
|---|---|---|
| Người dùng mở trang giá sản phẩm | Độ trễ phản hồi của trang | Đồng bộ GET, cache phù hợp |
| Xác nhận yêu cầu tạo đơn | Thời gian biết server đã ghi nhận; điều kiện nhất quán | Đồng bộ phần bắt buộc, phần còn lại có thể nền |
| Xuất báo cáo quý | Thời gian hoàn tất và có file để tải | Async job với trạng thái |
| Theo dõi vận chuyển | Độ mới của vị trí/trạng thái | Polling, SSE hoặc streaming |
| Đối soát cuối ngày | Hoàn tất trước mốc cam kết | Batch có đối soát |

**Timeout không có nghĩa server chưa xử lý.** Client `POST` tạo đơn có thể timeout sau khi server đã commit nhưng trước khi nhận được phản hồi. Retry không có cơ chế idempotency có thể tạo trùng; cần định nghĩa khóa idempotency hoặc tra cứu kết quả bằng định danh yêu cầu.

## 5. Trục thứ ba: mức độ liên kết (coupling)

“Liên kết lỏng” cần phân tích cụ thể, vì không có công nghệ nào loại bỏ mọi dạng phụ thuộc.

| Dạng liên kết | Câu hỏi | Đồng bộ gọi trực tiếp | Event/pub-sub |
|---|---|---|---|
| **Thời gian** | Hai bên có phải sẵn sàng cùng lúc không? | Thường có, trong thời gian gọi | Consumer có thể xử lý sau nếu broker giữ dữ liệu |
| **Địa chỉ** | Producer cần biết endpoint của từng consumer không? | Client phải biết đích | Producer thường chỉ biết topic/broker |
| **Hợp đồng dữ liệu** | Hai bên phụ thuộc cấu trúc và ý nghĩa nào? | Request/response schema | Event schema, event type, version |
| **Ngữ nghĩa nghiệp vụ** | Một bên cần bên kia hoàn thành để giữ bất biến không? | Dễ thể hiện quyết định tức thời | Vẫn tồn tại, cần thiết kế trạng thái trung gian |
| **Vận hành** | Thành phần trung gian nào là điểm phụ thuộc? | Gateway, service đích, DNS, mạng | Broker, publisher, consumer, registry |

Ví dụ dịch vụ đơn hàng có thể không cần chờ **email xác nhận** gửi xong. Phát sự kiện `OrderConfirmed` để dịch vụ email xử lý sau là hợp lý. Nhưng nếu việc **giữ tiền thanh toán** là điều kiện bắt buộc trước khi xác nhận đơn, chuyển hết sang sự kiện mà không định nghĩa trạng thái chờ có thể tạo đơn được đánh dấu xác nhận dù thanh toán thất bại.

Broker giảm một số liên kết nhưng tạo phụ thuộc vào **độ bền lưu trữ, retention, khả năng phát lại, lag, schema và vận hành broker**. Không nên gọi kiến trúc event là “không coupling”.

### Khi nào liên kết đồng bộ là chấp nhận được?

Nếu quyết định nghiệp vụ đòi kết quả ngay và hệ thống cung cấp đủ nhanh, việc gọi trực tiếp có thể hợp lý. Nếu dependency đó mất khả dụng, phải biết hành vi hệ thống: từ chối thao tác, cho phép trạng thái chờ hay dùng dữ liệu gần nhất trong những trường hợp được phép.

**Nguyên tắc:** giảm liên kết thời gian cho việc có thể hoàn tất sau; giữ ràng buộc nghiệp vụ thiết yếu dù chọn kỹ thuật truyền thông nào.

## 6. Một ma trận lựa chọn thực dụng

| Điều kiện đã xác nhận | Lựa chọn khởi đầu | Điều kiện kèm theo |
|---|---|---|
| Cần kết quả ngay trong lần gọi và đáp ứng ngân sách | Request–response HTTP/gRPC unary | Timeout, phân quyền, bounded retries |
| Xử lý lâu nhưng không cần chờ để dùng kết quả | Async job | Trạng thái cuối, idempotency, thời hạn giữ kết quả |
| Một thay đổi cần nhiều hệ thống xử lý độc lập | Pub/sub qua broker | Phát bền vững, event schema, dedup, lag |
| Đối tác muốn nhận thông báo và có endpoint HTTPS | Webhook | Chữ ký, retry, chống replay, đối soát |
| Client cần cập nhật thưa | Polling | Nhịp hỏi, cache, rate limit |
| Browser cần nhận cập nhật một chiều liên tục | SSE | Proxy hỗ trợ, reconnect, khôi phục lịch sử |
| Client và server cần trao đổi hai chiều liên tục | WebSocket/streaming hai chiều | Session, backpressure, heartbeat |
| Nguồn/đích offline hoặc chỉ trao đổi dữ liệu theo lịch | Batch hoặc buffer/queue | Cutoff, checksum, reconciliation, retry |

Đây là **điểm bắt đầu**, không phải danh sách thắng–thua. Một giải pháp có thể sử dụng hai mô hình: công việc nhập liệu tạo bằng HTTP, hoàn tất báo qua webhook, trong khi dữ liệu xử lý được phân phối bằng event trong nội bộ.

## 7. Ví dụ đầy đủ: xuất báo cáo bằng async job

Đối tác yêu cầu xuất đối soát nhiều triệu giao dịch, mất vài phút. Thay vì giữ một HTTP connection mở đến khi hoàn tất, API nhận yêu cầu rồi cung cấp resource theo dõi công việc.

```http
POST /v1/exports HTTP/1.1
Content-Type: application/json
Accept: application/json
Idempotency-Key: export-20261120-partner-a-01

{
  "from": "2026-11-01",
  "to": "2026-11-20",
  "format": "csv"
}
```

Phản hồi khi đã kiểm tra và tiếp nhận:

```http
HTTP/1.1 202 Accepted
Location: /v1/exports/exp_782
Content-Type: application/json

{
  "id": "exp_782",
  "status": "queued",
  "statusUrl": "/v1/exports/exp_782"
}
```

**`202 Accepted` không bảo đảm công việc đã thành công.** Server cần lưu trạng thái đủ bền vững theo hợp đồng trước khi xác nhận tiếp nhận.

Client theo dõi:

```http
GET /v1/exports/exp_782 HTTP/1.1
Accept: application/json
```

Khi đang chạy:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "exp_782",
  "status": "running",
  "progressPercent": 60,
  "pollAfterSeconds": 10
}
```

Khi xong:

```json
{
  "id": "exp_782",
  "status": "completed",
  "downloadUrl": "/v1/exports/exp_782/file",
  "completedAt": "2026-11-20T10:25:00Z"
}
```

Trường `pollAfterSeconds` ở ví dụ là quy ước riêng của API; không phải trường chuẩn chung của HTTP. Nó cho client biết nên đợi bao lâu trước lần hỏi tiếp theo.

### Trạng thái của một công việc

```mermaid
stateDiagram-v2
  [*] --> queued: Chấp nhận yêu cầu
  queued --> running: Worker nhận việc
  running --> completed: Xuất xong
  running --> failed: Xử lý lỗi
  queued --> cancelled: Hủy trước khi chạy
  running --> cancelled: Chấp nhận hủy
  completed --> [*]
  failed --> [*]
  cancelled --> [*]
```

Đây là sơ đồ tham khảo. Một hệ thống có thể thêm `cancelling` hoặc không hỗ trợ hủy khi đang chạy. Trước khi công bố, phải chốt:

- **Idempotency:** cùng key và payload có trả cùng một job không; key được giữ bao lâu; key trùng với payload khác xử lý thế nào?
- **Vòng đời:** trạng thái `queued`, `running`, `completed`, `failed`, `cancelled` có ý nghĩa gì?
- **Lỗi cuối:** mã lỗi và chi tiết đủ để client phân biệt input sai, giới hạn và lỗi nguồn.
- **Quyền:** ai được xem, hủy, tải kết quả; đường dẫn download có hết hạn không?
- **Nhịp polling:** giới hạn gọi, xử lý khi job mất tích/đã hết hạn.
- **Tính nhất quán:** báo cáo là snapshot ở thời điểm nào hay phản ánh dữ liệu thay đổi trong quá trình chạy?

Kiểu này giảm thời gian chờ response; **không rút ngắn bản thân công việc**. SLO cho thời gian hoàn tất cần được đo riêng.

## 8. Ví dụ: phát sự kiện cho nhiều consumer

Đơn hàng được xác nhận; báo cáo, email và hệ thống kho cần phản ứng nhưng có thể thực hiện sau. Để tránh thời gian chờ của các tác vụ phụ chặn hành trình tạo đơn, có thể phát sự kiện:

```mermaid
flowchart LR
  ORDER["Order Service"] --> TX["Ghi đơn hàng và<br/>outbox cùng giao dịch"]
  TX --> PUB["Publisher"]
  PUB --> BROKER[("Broker / topic<br/>OrderConfirmed")]
  BROKER --> MAIL["Email consumer"]
  BROKER --> BI["Reporting consumer"]
  BROKER --> WMS["Warehouse consumer"]
```

Một event contract minh họa:

```json
{
  "eventId": "evt_9321",
  "eventType": "OrderConfirmed",
  "schemaVersion": 1,
  "orderId": "ord_2048",
  "occurredAt": "2026-11-20T09:15:00Z",
  "data": {
    "totalAmount": 250000,
    "currency": "VND"
  }
}
```

Sự kiện **mô tả điều đã xảy ra**, không phải một lệnh bí mật buộc mọi consumer làm cùng việc. Các consumer áp dụng theo trách nhiệm riêng.

**Transactional outbox** (khi dùng đúng cơ chế giao dịch cục bộ) giúp tránh trạng thái “đơn đã commit nhưng event mất vì ứng dụng sập trước publish”. Tuy nhiên, publisher có thể gửi lại, vì vậy consumer vẫn cần **idempotency/dedup**.

Các điều khoản vận hành quan trọng:

1. **Delivery:** at-most-once, at-least-once hay một bảo đảm hạn chế cụ thể? Không mặc định “exactly once” xuyên mọi hệ thống.
2. **Ordering:** có giữ thứ tự theo `orderId`/partition không, hay consumer cần tự kiểm tra version?
3. **Schema:** trường nào bắt buộc, xử lý phiên bản mới và event chưa biết thế nào?
4. **Phục hồi:** retry, exponential backoff, dead-letter queue và xử lý message lỗi kéo dài.
5. **Lag:** thời gian từ `occurredAt` đến khi từng consumer cập nhật thành công.
6. **Bảo mật:** topic ACL, thời hạn lưu, dữ liệu cá nhân và phân quyền các consumer.

**Không nên phát `OrderConfirmed` khi nghiệp vụ chưa thật sự xác nhận.** Nếu thanh toán còn chờ, trạng thái đơn nên phản ánh điều đó và event phải trung thực với trạng thái nghiệp vụ.

## 9. Polling, webhook, SSE và WebSocket: cùng nhu cầu cập nhật, khác cơ chế

| Tiêu chí | Polling | Webhook | SSE | WebSocket |
|---|---|---|---|---|
| Ai khởi phát kết nối? | Client hỏi | Provider gọi endpoint đối tác | Client mở HTTP stream | Client mở kết nối hai chiều |
| Chiều dữ liệu | Trả lời từng request | Provider → consumer | Server → client trên stream | Hai chiều |
| Thích hợp | Cập nhật thưa, job status | Thông báo đối tác B2B | Browser cần push một chiều | Chat/cộng tác thời gian thực |
| Rủi ro chính | Nhiều request trống, polling thưa | URL inbound, chữ ký, retry, duplicate | Proxy buffer/cắt stream, reconnect | Session, auth, backpressure, replay |

### Polling đơn giản khi tần suất thấp

Một trang chỉ cần cập nhật mỗi vài chục giây có thể gọi GET định kỳ. Client cần dừng sau khi hoàn tất job, áp dụng backoff/jitter khi nhiều client cùng hỏi, tôn trọng giới hạn gọi. `ETag`/`If-None-Match` và `304 Not Modified` có thể giảm tải khi phản hồi không thay đổi.

### Webhook phù hợp khi đối tác nhận được callback

Ví dụ provider gửi:

```http
POST /partner/webhooks/orders HTTP/1.1
Content-Type: application/json
X-Event-Id: evt_9321
X-Webhook-Signature: [chữ ký theo hợp đồng riêng]

{
  "eventType": "OrderConfirmed",
  "orderId": "ord_2048"
}
```

`X-Webhook-Signature` ở đây là **tên header minh họa**, không phải chuẩn chung. Hợp đồng phải chỉ rõ cách ký và kiểm tra chữ ký trên bytes, timestamp/chống replay, xoay khóa, retry, độ dài chuỗi body và chính sách endpoint không sẵn sàng.

Receiver nên xác nhận 2xx **sau khi đã ghi nhận sự kiện đủ tin cậy** theo thiết kế; nếu trả 2xx rồi mới cố ghi nhưng bị sập, provider có thể ngừng retry khiến sự kiện bị mất. Bên nhận cần chịu được duplicate/out-of-order và có cách đối soát các thông báo thất lạc.

### SSE cho luồng một chiều từ server

Client mở kết nối:

```http
GET /v1/orders/ord_2048/stream HTTP/1.1
Accept: text/event-stream
```

Server trả body SSE với `Content-Type: text/event-stream`:

```text
id: evt_9321
event: status
data: {"orderId":"ord_2048","status":"confirmed"}

id: evt_9340
event: status
data: {"orderId":"ord_2048","status":"shipped"}

```

Khi kết nối lại, client có thể gửi `Last-Event-ID` trong trường hợp thích hợp. **SSE không tự cung cấp khả năng phát lại bền vững**: nếu server muốn khôi phục event bị lỡ, phải giữ lịch sử và thực thi cơ chế resume. Proxy buffering, heartbeat và thời gian kết nối rảnh cần được kiểm tra.

### WebSocket khi thật sự cần trao đổi hai chiều

WebSocket phù hợp với chat, cùng chỉnh sửa tài liệu hoặc thiết bị gửi lệnh và nhận trạng thái liên tục. Ứng dụng vẫn phải tự định nghĩa schema thông điệp, quyền gửi/nhận, sequence/version, flow control, heartbeat, thời hạn session và quy tắc đồng bộ sau khi offline. Giữ socket không đảm bảo mọi message sẽ tới khi client mất mạng.

## 10. gRPC unary và streaming cần xét theo môi trường

Một môi trường nội bộ quản lý được server, client và proxy có thể chọn gRPC cho API typed với Protobuf. Ví dụ:

```protobuf
syntax = "proto3";
package inventory.v1;

service InventoryService {
  rpc GetAvailability(AvailabilityRequest)
      returns (AvailabilityResponse);
  rpc WatchAvailability(WatchRequest)
      returns (stream AvailabilityUpdate);
}

message AvailabilityRequest {
  string sku = 1;
  string location_id = 2;
}
message AvailabilityResponse {
  string sku = 1;
  uint64 available_quantity = 2;
}
message WatchRequest {
  repeated string sku = 1;
}
message AvailabilityUpdate {
  string sku = 1;
  uint64 available_quantity = 2;
}
```

`GetAvailability` minh họa unary RPC; `WatchAvailability` minh họa server-streaming. Đây **chưa phải hợp đồng production hoàn chỉnh**: cần bổ sung đơn vị, mốc thời gian, địa điểm, quyền, lỗi, reconnect và chính sách nhận lại bản tin.

gRPC còn hỗ trợ client-streaming và bidirectional streaming. Nhưng phải kiểm tra khả năng của SDK, gateway, load balancer và môi trường đích. Browser thuần có giới hạn với gRPC truyền thống; các giải pháp như gRPC-Web có khả năng hỗ trợ và giới hạn streaming tùy phiên bản/công nghệ.

REST, GraphQL và gRPC không tạo thành bảng xếp hạng tốc độ cố định. Chọn theo độ phù hợp hợp đồng, khả năng vận hành, công cụ và số đo từ payload/tải thực tế.

## 11. Độ tin cậy: retry, trùng lặp và thứ tự

Mô hình nào cũng cần hợp đồng về lỗi. Sự khác biệt nằm ở **vị trí lỗi xuất hiện và cách phát hiện/khôi phục**.

| Sự cố | Gọi đồng bộ | Queue/event/async job |
|---|---|---|
| Mất response | Client không biết server đã xử lý chưa | Client không biết lệnh tạo job hoặc publish đã được ghi bền vững chưa |
| Dependency lỗi | Có thể trả lỗi trực tiếp/timeout | Worker lỗi sau khi tác vụ đã tiếp nhận |
| Consumer offline | Không gọi được cho đến khi phục hồi | Có thể nhận sau nếu broker giữ dữ liệu đủ lâu |
| Retry | Có nguy cơ gây tác động lặp | Có thể nhận lại cùng message nhiều lần |
| Thứ tự xử lý | Vẫn có race giữa các lời gọi song song | Cần phiên bản/sequence và giả định ordering rõ |
| Tải tăng đột biến | Có thể làm nghẽn request path | Có thể tạo backlog tăng cao và kéo dài completion latency |

**At-most-once** ưu tiên không lặp nhưng có thể mất; **at-least-once** có thể giao trùng nên consumer phải idempotent. Một số nền tảng có tính năng **exactly-once** trong phạm vi broker/giao dịch nhất định, nhưng không nên suy ra mọi hiệu ứng nghiệp vụ trải qua nhiều hệ thống đều đúng một lần.

Ví dụ consumer tạo lệnh giao hàng khi nhận `PaymentCaptured` nên ghi `eventId` đã xử lý hoặc ràng buộc khóa nghiệp vụ duy nhất **cùng giao dịch áp dụng thay đổi**, để không sinh hai lệnh giao hàng khi event được gửi lại.

Cần phân biệt các mốc:

- **Received:** endpoint nhận đủ thông điệp qua mạng.
- **Accepted:** yêu cầu đã được xác minh ở mức cần thiết và ghi nhận đủ bền vững.
- **Processing:** công việc đang xử lý.
- **Succeeded/Failed:** kết quả nghiệp vụ cuối cùng đã biết.

Trả `200 OK` cho một thao tác còn trong queue mà không làm rõ trạng thái có thể khiến consumer hiểu sai. Với job dài, `202 Accepted` và resource trạng thái thường mô tả chính xác hơn.

## 12. Bảo mật phù hợp từng cơ chế

- **Đồng bộ HTTP:** TLS, xác thực danh tính, phân quyền từng resource, kiểm tra dữ liệu vào, rate limit, giới hạn kích thước và chính sách cache cho phản hồi nhạy cảm.
- **Webhook:** ký thông điệp/xác minh nguồn, chống replay, kiểm soát việc đăng ký URL callback để giảm SSRF, retry có giới hạn và kiểm tra quyền của consumer.
- **Broker:** quyền publish/subscribe từng topic, bảo vệ schema, mã hóa khi lưu và truyền, retention phù hợp, tránh phát thông tin nhạy cảm không cần thiết.
- **Stream/WebSocket:** xác thực lúc mở kết nối, kiểm tra quyền theo subscription, giới hạn số kết nối/nhịp thông điệp, đóng hoặc cập nhật quyền khi chính sách thay đổi.
- **Batch:** kênh truyền an toàn, phân quyền tải tệp, checksum để phát hiện hỏng dữ liệu, chữ ký/xác thực khi cần chống sửa đổi ác ý, giới hạn thời gian lưu.

Một broker có retention dài có thể giữ bản sao dữ liệu lâu hơn API trực tiếp. Thiết kế cần tính đến chính sách bảo vệ/xóa dữ liệu. Chọn một kênh “nhanh” mà bỏ qua ranh giới quyền có thể gây rủi ro tích hợp lớn hơn khoản độ trễ tiết kiệm được.

## 13. Quan sát theo mô hình tương tác

| Mô hình | Chỉ số nên đo | Dấu hiệu cảnh báo |
|---|---|---|
| Đồng bộ | Request rate, p95/p99 latency, error/timeout, dependency health | Độ trễ đuôi tăng, timeout dây chuyền |
| Async job | Queue wait, processing time, completion time, failed/cancelled, backlog | HTTP nhận job nhanh nhưng hoàn tất quá trễ |
| Event pub/sub | Publish failure, consumer lag, re-delivery, DLQ, event age | Broker nhận bình thường nhưng consumer tụt phía sau |
| Webhook | Delivery delay, retry count, undelivered events, callback error | Đối tác bỏ lỡ thông báo quá lâu |
| Stream/WebSocket | Active connections, disconnect/reconnect, buffer, dropped messages | Kết nối chập chờn, bộ nhớ đệm tăng |
| Batch | Processing duration, cutoff time, record mismatch, file failure | Lô đúng lịch nhưng thiếu hoặc sai record |

Dùng request ID, correlation ID và event ID để nối hành trình qua nhiều thành phần. Với async job, mối liên hệ từ request tạo job đến worker và kết quả cần được lưu; không thể mặc định một span HTTP sẽ kéo dài tới lúc tác vụ nền hoàn tất.

SLO và giới hạn cần mô tả **đúng loại thời gian**: p95 phản hồi cho GET; p95 thời gian hoàn tất job; độ trễ nhận event; thời hạn retry webhook; độ mới tối đa dữ liệu stream.

## 14. Quy trình chọn kiểu tương tác

```mermaid
flowchart TD
  A["Nhu cầu nghiệp vụ và consumer"] --> B{"Cần kết quả cuối<br/>trong lần gọi hiện tại?"}
  B -->|Có| C{"Đủ ngân sách<br/>độ trễ?"}
  C -->|Có| D["Request–response<br/>với timeout"]
  C -->|Không| E["Xem lại UX hoặc<br/>trạng thái trung gian"]
  E --> F["Async job<br/>với status"]
  B -->|Không| G{"Xử lý việc riêng<br/>hay thông báo nhiều bên?"}
  G -->|Việc riêng| F
  G -->|Nhiều bên| H["Event pub/sub"]
  D --> I["Kiểm tra mạng, coupling,<br/>bảo mật và SLO"]
  F --> I
  H --> I
  I --> J{"Client cần cập nhật<br/>liên tục?"}
  J -->|Không| K["Hoàn thiện hợp đồng"]
  J -->|Một chiều| L["Xem xét SSE / polling"]
  J -->|Hai chiều| M["Xem xét WebSocket / streaming"]
  L --> K
  M --> K
```

Áp dụng theo thứ tự:

1. **Nêu rõ kết quả consumer cần:** nhận yêu cầu, hoàn tất nghiệp vụ hay chỉ biết có thay đổi.
2. **Đặt ngân sách thời gian:** phản hồi, hoàn tất, độ mới; cần chỉ tiêu kiểm tra được.
3. **Xác minh môi trường:** inbound callback, mạng chập chờn, proxy, khả năng stream/broker và vận hành.
4. **Kiểm tra coupling:** bên nào buộc phải cùng online, ai giữ trạng thái cuối, phụ thuộc schema/nguồn dữ liệu nào.
5. **Chọn phương án đủ đơn giản:** đồng bộ khi đáp ứng, async job khi xử lý lâu, pub/sub khi fan-out, stream khi tần suất cập nhật đủ lớn.
6. **Viết hợp đồng lỗi và phục hồi:** timeout, duplicate, thứ tự, replay, idempotency, quyền, versioning và chính sách theo dõi.
7. **Thử nghiệm dưới lỗi thực tế:** mất mạng, restart worker, broker chậm, client reconnect, tải cao và schema thay đổi.

Sơ đồ là công cụ rà soát, không thay thế việc đo và thỏa thuận với consumer.

## 15. Sai lầm thiết kế thường gặp

| Sai lầm | Vấn đề | Cách điều chỉnh |
|---|---|---|
| Mọi tác vụ đều chờ trong một request | Job dài dễ timeout và khó theo dõi tiến độ | Tách async job với trạng thái rõ |
| Dùng event nghĩa là hoàn toàn không phụ thuộc | Broker/schema/delivery vẫn là phụ thuộc | Liệt kê từng kiểu coupling và bảo đảm cần có |
| `202` nghĩa là tác vụ chắc chắn thành công | Công việc có thể thất bại sau tiếp nhận | Có trạng thái cuối và chính sách lỗi |
| Webhook trả 2xx trước khi ghi nhận bền vững | Provider có thể ngừng retry khi receiver mất dữ liệu | Chốt ý nghĩa ack và cách lưu/dedup |
| Luôn mở WebSocket để cập nhật vài phút một lần | Tốn kết nối và phức tạp reconnect | Cân nhắc polling |
| Có queue thì không cần retry | Worker vẫn có lỗi và message độc | Backoff, DLQ, idempotency, quan sát backlog |
| `Exactly once` được hiểu là bảo đảm nghiệp vụ toàn hệ thống | Hiệu ứng qua nhiều hệ thống có phạm vi bảo đảm khác nhau | Xác định transaction boundary và dedup |
| Timeout bị hiểu là tác vụ chưa xảy ra | Server có thể đã commit trước khi mất response | Idempotency key và tra cứu trạng thái |

## 16. Bài tập áp dụng

Chọn mô hình tương tác khởi đầu và giải thích dựa trên **môi trường, độ trễ, coupling và lỗi phục hồi**.

1. App mobile cần kiểm tra quyền xem đơn hàng trước khi hiển thị; yêu cầu cần kết quả trong trải nghiệm tương tác.
2. API nhận yêu cầu chuyển đổi 50 GB dữ liệu, có thể mất hàng chục phút; người dùng tải file sau khi hoàn tất.
3. Khi đơn đã thanh toán, email, BI và CRM cần phản ứng. Các consumer có thể offline tạm thời.
4. Trang quản trị chỉ cần trạng thái giao hàng vài lần mỗi phút; chưa có yêu cầu cập nhật dưới giây.
5. Đối tác B2B có endpoint HTTPS muốn được báo khi báo cáo đã xong.
6. Ứng dụng cộng tác cần trao đổi thao tác chỉnh sửa hai chiều liên tục và khôi phục sau mạng đứt.

### Đáp án gợi ý

1. **Request–response đồng bộ** với auth/authorization, timeout và thông báo lỗi tải. Mạng chập chờn không được bị hiểu là đơn không tồn tại.
2. **Async job** trả `202` với resource trạng thái, idempotency, quy tắc giữ/tải file và trạng thái cuối `failed/completed`.
3. **Pub/sub event** đáng cân nhắc vì fan-out và giảm liên kết thời gian; cần outbox hoặc cơ chế phát tin bền vững, dedup, retention, schema và consumer lag.
4. **Polling** theo nhịp phù hợp có thể đơn giản hơn stream dài; chỉ đánh giá SSE nếu số client hoặc yêu cầu độ mới khiến polling không phù hợp.
5. **Webhook** với xác thực/chữ ký, retry, chống replay, chống trùng và cách đối soát khi đối tác bỏ lỡ callback.
6. **WebSocket hoặc streaming hai chiều** với sequence/version, resume/snapshot, auth theo session, backpressure và xử lý xung đột. Socket mở không đảm bảo trạng thái tự đồng bộ đúng sau khi offline.

### Checklist chốt hợp đồng

- [ ] Phân biệt phản hồi tiếp nhận với kết quả nghiệp vụ cuối cùng.
- [ ] Có SLO cho độ trễ phản hồi, hoàn tất và độ mới dữ liệu khi phù hợp.
- [ ] Môi trường client, inbound firewall, proxy và khả năng giữ kết nối đã kiểm tra.
- [ ] Phân tích liên kết theo thời gian, địa chỉ, schema, ngữ nghĩa và vận hành.
- [ ] Quy định timeout, retry, idempotency, duplicate và ordering.
- [ ] Có cơ chế theo dõi trạng thái cuối, phục hồi và đối soát khi mất dữ liệu.
- [ ] Bảo mật phù hợp với request, webhook, broker, stream hoặc batch.
- [ ] Có hợp đồng schema/versioning và chỉ số quan sát thực tế.
- [ ] Đã thử mất mạng, restart và quá tải theo hành trình consumer.

Chọn kiểu tương tác là trả lời ba câu: **consumer cần biết điều gì và khi nào; hệ thống nào buộc phải sẵn sàng cùng lúc; mức độ trễ và phụ thuộc nào nghiệp vụ chấp nhận được**. Từ đó lựa chọn lời gọi đồng bộ, công việc bất đồng bộ, sự kiện, luồng dữ liệu hoặc batch với hợp đồng đủ rõ để vận hành ổn định và tiến hóa khi nhu cầu tích hợp thay đổi.
