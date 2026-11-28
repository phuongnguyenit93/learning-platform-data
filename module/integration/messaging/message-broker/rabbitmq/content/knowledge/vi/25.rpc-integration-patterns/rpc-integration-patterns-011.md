# Lựa chọn tích hợp bất đồng bộ hay gọi đồng bộ theo trải nghiệm người dùng

## 1. Mục tiêu và vấn đề thiết kế

Trong chương **RPC và mẫu tích hợp** của module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**, ta đã học cách gửi/nhận thông điệp qua exchange, queue, binding và routing; triển khai Java hoặc Spring AMQP; xử lý publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm. Giờ đây, câu hỏi quan trọng hơn việc “gửi message như thế nào” là: **người dùng cần thấy điều gì trước khi yêu cầu được coi là hoàn tất?**

Một người mua hàng bấm **Thanh toán** thường cần biết ngay giao dịch có được chấp nhận hay không. Nhưng người dùng bấm **Xuất báo cáo 10 triệu dòng** không nhất thiết phải giữ kết nối HTTP vài phút: họ cần biết yêu cầu đã được nhận bền vững, có thể đóng tab, quay lại xem tiến độ và tải file sau.

Sau bài học này, bạn có thể:

1. Phân biệt **đồng bộ ở ranh giới trải nghiệm người dùng** với **đồng bộ/bất đồng bộ của transport**.
2. Lựa chọn giữa **HTTP/gRPC request–response**, **RabbitMQ RPC (request–reply)** và **RabbitMQ command/event bất đồng bộ** theo thời gian chờ, độ tin cậy và mức độ tương tác cần thiết.
3. Thiết kế API `200/201` khi đã hoàn tất, `202 Accepted` khi mới chấp nhận, cùng tài nguyên trạng thái công việc (`job/status resource`).
4. Đưa ra ngân sách độ trễ (`latency budget`), deadline, timeout, retry và chính sách khi bên gọi không biết kết quả.
5. Đề xuất mô hình `transactional outbox`, `idempotency key`, correlation ID, consumer ack và publisher confirms cho luồng async.
6. Nhận diện khi **RPC qua RabbitMQ vẫn là chờ đồng bộ** và tại sao `reply-to`/`correlationId` không bảo đảm “exactly once”.
7. Xây trải nghiệm có tiến độ, polling, SSE/WebSocket/push notification, retry/cancel và thông báo lỗi rõ ràng.
8. Đo tác động của quyết định tích hợp bằng UX metrics, queue lag, p95/p99 latency và tỉ lệ hoàn tất nghiệp vụ.

**Thông điệp trung tâm:** Không chọn “async” chỉ vì đang sử dụng RabbitMQ. Hãy chọn **hợp đồng trạng thái với người dùng** trước, rồi chọn phương thức tích hợp đáp ứng hợp đồng đó.

## 2. Hai trục phải tách riêng: trải nghiệm người dùng và transport

Một hệ thống có thể dùng RabbitMQ nhưng HTTP vẫn **đợi đồng bộ** để trả kết quả. Ngược lại, API HTTP trả `202` ngay và xử lý backend qua queue là **bất đồng bộ với người dùng**.

| Trục | Câu hỏi | Các phương án |
| --- | --- | --- |
| **Trải nghiệm (user-facing)** | HTTP/client có phải chờ **kết quả nghiệp vụ cuối** trong lần gọi này không? | Đồng bộ: trả kết quả; bất đồng bộ: trả mã theo dõi rồi hoàn tất sau |
| **Giao tiếp nội bộ** | Dịch vụ trao đổi thế nào? | HTTP/gRPC trực tiếp; RabbitMQ RPC; RabbitMQ commands/events; DB/outbox |
| **Thời điểm xác nhận** | “Thành công” đang được xác nhận đến mức nào? | Đã tiếp nhận; đã lưu bền vững; broker đã nhận; worker hoàn thành; DB commit |
| **Cập nhật giao diện** | Người dùng biết trạng thái cuối ở đâu? | Trả trực tiếp; polling; SSE/WebSocket; push/email; status page |
| **Độ tin cậy** | Khi timeout/crash, ai tiếp tục và có thể trùng việc không? | Retry/idempotency/outbox/DLQ/deadline/compensation |

### 2.1. Ba mẫu quen thuộc

```text
A. Đồng bộ trực tiếp
Browser --HTTP--> API --HTTP/gRPC--> Downstream
Browser <-- 200/201 + kết quả ----------|

B. Đồng bộ qua RabbitMQ RPC
Browser --HTTP--> API --AMQP request--> Queue --> RPC worker
Browser <-- HTTP 200 <-- AMQP reply -----------|
                    (HTTP vẫn đang chờ)

C. Bất đồng bộ với người dùng
Browser --POST--> API --commit job + outbox--> DB
Browser <--202 + jobId + statusUrl-----------|
                        |
                  Outbox dispatcher
                        |
                   RabbitMQ Queue --> Worker --> DB/job status
Browser --GET status / SSE / WebSocket-------------------> thấy kết quả
```

**A** thường đơn giản và dễ suy luận khi backend trả kết quả nhanh, tin cậy. **B** có thể phù hợp khi hệ thống đã dùng AMQP và cần request–reply, nhưng việc đặt broker ở giữa **không làm người dùng chờ ít hơn**; đôi khi còn tăng độ trễ. **C** yêu cầu thiết kế trạng thái/cập nhật kết quả nhưng phù hợp tác vụ dài, biến động hoặc có khả năng chạy tiếp sau khi người dùng rời trang.

### 2.2. “Đã nhận” khác “đã thành công”

Nếu HTTP trả:

```http
HTTP/1.1 202 Accepted
Location: /api/jobs/job-123
Retry-After: 3
Content-Type: application/json

{
  "jobId": "job-123",
  "status": "QUEUED",
  "statusUrl": "/api/jobs/job-123",
  "message": "Yêu cầu đã được ghi nhận và đang chờ xử lý"
}
```

thì ý nghĩa là **yêu cầu đã được chấp nhận để xử lý sau**, không phải kết quả cuối chắc chắn thành công. HTTP `202 Accepted` mang ngữ nghĩa **non-committal**: bước xử lý cuối có thể thất bại hoặc bị từ chối về sau. API nên cung cấp **status monitor** để client lấy kết quả.

Ngược lại, nếu API đã thật sự hoàn tất tạo một tài nguyên, `201 Created` (kèm `Location` phù hợp) có thể chính xác hơn. Đừng luôn trả `202` ngay cả khi nghiệp vụ đã hoàn tất; điều đó khiến frontend phải polling vô ích.

## 3. Bắt đầu bằng câu hỏi: người dùng cần quyết định gì ngay bây giờ?

Thay vì hỏi “RabbitMQ nhanh hay chậm?”, hãy hỏi:

1. **Thao tác nào người dùng đang thực hiện?** Mở màn hình, xem giá, gửi form, đặt hàng, yêu cầu tính toán, upload dữ liệu, cập nhật tài khoản?
2. **Thông tin nào phải có ngay để tiếp tục hành trình?** Ví dụ kết quả xác thực để đăng nhập khác với email xác nhận đăng ký gửi sau.
3. **Người dùng có thể rời trang an toàn không?** Nếu có, job async là một lựa chọn tốt.
4. **Độ trễ chấp nhận được là bao lâu?** Xác định SLO dựa trên số liệu người dùng thực và nghiệp vụ thay vì lấy ngưỡng chung cho mọi API.
5. **Kết quả cuối có quan trọng về tiền, tồn kho hoặc quyền truy cập không?** Nếu có, phân biệt rõ `accepted` với `confirmed`/`settled`.
6. **Tác vụ có phụ thuộc downstream chậm/không ổn định?** Không nên kéo dài HTTP request vô hạn để đợi nó.
7. **Có cần xử lý được khi người dùng mất mạng hoặc app đóng không?** Job ID và trạng thái bền vững giúp tiếp tục.

### 3.1. Ví dụ sản phẩm

| Hành động người dùng | Kỳ vọng trên giao diện | Tích hợp khởi đầu phù hợp | Phản hồi |
| --- | --- | --- | --- |
| Kiểm tra mật khẩu/OTP | Biết ngay thành công hay thất bại để đi tiếp | Đồng bộ tới hệ thống xác thực có deadline ngắn | `200`/`401`/`429` theo kết quả |
| Đọc số dư hiện tại | Dữ liệu đủ mới cho quyết định tiếp theo | HTTP/gRPC đồng bộ tới hệ thống sở hữu dữ liệu hoặc cache có contract rõ | `200` kèm số dư/thời điểm cập nhật |
| Tạo đơn hàng đơn giản | Có mã đơn/biết đã được hệ thống nhận | Hybrid: commit đơn + outbox đồng bộ, fulfillment async | `201` kèm `orderId` và trạng thái `PENDING` |
| Thanh toán trực tiếp | Trạng thái giao dịch cần rõ ràng, không báo thành công giả | Đồng bộ có deadline tới PSP hoặc async với trạng thái `PROCESSING` nếu PSP chưa trả kết quả cuối | `200` chỉ khi xác nhận xong; `202` khi còn chờ |
| Gửi email xác nhận | Không cần chờ SMTP để hoàn tất đăng ký | Event async qua RabbitMQ | Response cho đăng ký sau khi ghi nghiệp vụ bền vững |
| Xuất PDF/báo cáo lớn | Có thể làm việc khác, quay lại tải file | Job async + status URL + thông báo hoàn tất | `202` + `jobId` |
| Đồng bộ CRM bên thứ ba | Không nên để UI chờ API đối tác chậm | Outbox + queue + retry/backoff | `202` hoặc trạng thái `SYNC_PENDING` |
| Tính giá giao hàng trên checkout | Cần mức giá trước khi xác nhận đơn | Đồng bộ với deadline; cache/fallback có chính sách | Giá hoặc trạng thái “chưa có giá” |
| Batch import CSV 100.000 bản ghi | Có tiến độ, lỗi từng dòng, có thể cancel | Job async + progress/error report | `202` + status monitor |
| Tìm kiếm nội dung | Muốn thấy kết quả để thao tác ngay | Query sync; cập nhật index async | `200` query, eventual consistency có thể hiển thị |

Đây là **gợi ý theo yêu cầu UX**, không phải quy tắc cứng. Một nút “Thanh toán” có thể cần async nếu bên PSP hoạt động qua callback/webhook; khi đó giao diện phải nói **“Đang xử lý”**, không được hiển thị **“Đã thanh toán”** trước bằng chứng cuối.

## 4. Ma trận quyết định đồng bộ / bất đồng bộ / hybrid

| Tiêu chí | HTTP/gRPC đồng bộ | RabbitMQ RPC có chờ reply | RabbitMQ async job/event | Hybrid: commit sync + xử lý async |
| --- | --- | --- | --- | --- |
| Người dùng cần kết quả ngay | Rất phù hợp khi latency ổn định | Có thể, nhưng vẫn chờ | Không có kết quả cuối trong lần POST | Trả tài nguyên ban đầu ngay, kết quả phụ hoàn tất sau |
| Công việc kéo dài nhiều giây/phút | Dễ timeout hoặc chiếm kết nối | Vẫn giữ pending request, reply có thể trễ | Phù hợp | Phù hợp |
| Cần queue/backpressure | Phải tự thiết kế hoặc dùng upstream | Có queue nhưng caller vẫn đợi | Tích hợp tự nhiên | Tốt, có điều kiện lưu bền vững |
| Cần kết quả cuối trong HTTP response | Có | Có khi reply tới đúng hạn | Không | Chỉ với phần đã commit |
| Client rời trang | Request có thể bị cancel; công việc downstream có thể vẫn chạy | RPC vẫn có thể chạy, reply có thể mất | Job tiếp tục nếu lưu bền vững | Phần async tiếp tục |
| Retry sau mất mạng | Cần idempotency | Cần idempotency, correlation và timeout | Cần idempotency/ack/DLQ | Cần idempotency/outbox |
| Quan sát và vận hành | Request traces, SLO | Request + reply correlation, queue lag | Job state, DLQ, retries, polling | Trạng thái tài nguyên + outbox |
| Độ phức tạp API/UI | Thấp | Vừa; tăng do RPC lifecycle | Cao hơn: job status, notification, retention | Vừa/cao |
| Khi downstream không sẵn sàng | Có thể fail fast/circuit breaker | Có thể queue request nhưng reply timeout | Tạm giữ backlog nếu broker/consumer phù hợp | Tiếp nhận nếu DB còn hoạt động |
| Mối quan hệ thời gian | Client chịu latency downstream | Client vẫn chịu tổng thời gian queue+process+reply | Người dùng tách khỏi thời gian xử lý | Chỉ đợi bước chấp nhận bền vững |

### 4.1. Cây quyết định

```mermaid
flowchart TD
    A["Người dùng cần kết quả nghiệp vụ cuối ngay trong response?"] --> B{"Có thể đáp ứng deadline/SLO dưới tải thực?"}
    B -- "Có" --> C{"Đã có API đồng bộ trực tiếp phù hợp?"}
    C -- "Có" --> D["HTTP/gRPC đồng bộ + timeout + circuit breaker"]
    C -- "Không, AMQP RPC sẵn có" --> E["RabbitMQ request/reply có timeout, idempotency"]
    B -- "Không" --> F["Đừng cố giữ request; chọn async hoặc thiết kế lại UX"]
    A -->|Không| G{"Cần xác nhận bước tạo tài nguyên/ghi nhận yêu cầu ngay?"}
    G -- "Có" --> H["Hybrid: commit DB + outbox, trả 201/202 phù hợp"]
    G -- "Không" --> I["Async command/event; có job status nếu user-facing"]
    F --> H
```

Đôi khi giải pháp tốt nhất không phải một mẫu duy nhất. Ví dụ **tạo đơn hàng** đồng bộ để có `orderId`, **đặt lịch giao hàng** bất đồng bộ, nhưng **kiểm tra tình trạng đơn** đồng bộ bằng read model.

## 5. Chọn theo latency budget, không theo cảm giác

### 5.1. Vạch deadline từ phía người dùng

Giả sử một thao tác tra cứu giá cần phản hồi trong 800 ms ở mức p95 (chỉ là ví dụ giả định). Ngân sách phải bao gồm:

```text
Trình duyệt/mạng              80 ms
Gateway + authentication     100 ms
Ứng dụng API                  70 ms
Downstream + kết nối         350 ms
Serialization/network       100 ms
Dự phòng                     100 ms
-----------------------------------
Tổng giả định                800 ms
```

Nếu downstream thường mất hơn ngân sách trên ở p95/p99, thêm queue vào giữa mà vẫn đợi reply **không làm phép màu biến nó thành nhanh hơn**. Queue còn có **thời gian chờ tới lượt** phụ thuộc backlog và worker throughput.

Giải pháp có thể là caching/fallback minh bạch, giới hạn tải, giảm số chặng synchronous, hoặc chuyển hành trình sang **async job** nếu sản phẩm cho phép người dùng nhận kết quả muộn.

### 5.2. Deadline xuyên suốt các lớp

Một lỗi thường gặp:

```text
Browser timeout = 2 s
API -> RPC timeout = 10 s
Worker -> DB timeout = 30 s
```

Trình duyệt đã bỏ cuộc sau 2 giây, nhưng API và worker vẫn có thể giữ tài nguyên nhiều giây tiếp theo. Với luồng sync, nên truyền một **deadline tổng** (hoặc remaining budget) qua các chặng khi có khả năng, cộng timeout cho connection, request và database. Không xếp nhiều retry nối tiếp khiến tổng thời gian vượt SLO.

| Loại timeout | Hợp đồng |
| --- | --- |
| HTTP client timeout | Client không còn đợi response; **không chắc** server đã dừng xử lý |
| Gateway timeout | Không nhận được response downstream đúng hạn; trạng thái side effect có thể chưa rõ |
| `RabbitTemplate.replyTimeout` | RPC chưa có reply đúng hạn; **không** chứng minh worker chưa thực hiện |
| Publisher confirm timeout | Không biết broker đã chấp nhận publish hay chưa |
| DB timeout | DB operation hết hạn, kết quả transaction cần kiểm tra theo cơ chế DB |
| Job execution deadline | Job có thể chuyển `TIMED_OUT`/`FAILED` hoặc yêu cầu huỷ tùy chính sách |
| TTL message | Hạn tồn tại message trong queue phù hợp, **không** đồng nghĩa hủy xử lý đang chạy |

### 5.3. Các thước đo UX cần thống nhất

- **Time to acknowledgement:** từ khi bấm nút tới lúc người dùng thấy yêu cầu **đã được lưu/chấp nhận**.
- **Time to useful result:** thời gian tới khi có kết quả đủ dùng để tiếp tục.
- **Time to final completion:** tổng thời gian job hoàn tất.
- **p50/p95/p99 latency:** phần đuôi phân phối có thể quyết định trải nghiệm khi tải cao.
- **Completion success rate:** phần trăm yêu cầu đi đến trạng thái terminal thành công trong SLA.
- **Pending age/queue lag:** công việc đã được chấp nhận nhưng chưa chạy hoặc chưa hoàn tất.
- **Abandonment/retry rate:** người dùng bỏ trang hoặc nhấn lại nhiều lần vì không thấy trạng thái rõ ràng.

Đừng chỉ tối ưu `POST` xuống 50 ms rồi để 30% job kẹt 30 phút mà không có cách theo dõi. UX end-to-end cần cả thời gian **chấp nhận** lẫn thời gian **hoàn thành**.

## 6. Đồng bộ trực tiếp: khi nào HTTP/gRPC hợp lý hơn RabbitMQ?

### 6.1. Ưu thế

- Request/response trực quan: HTTP status, error code và payload trả về trong cùng lần gọi.
- Dễ truyền deadline, auth context, tracing và circuit breaker theo request.
- Phù hợp truy vấn dữ liệu ngắn, xác thực, kiểm tra điều kiện trước khi người dùng xác nhận thao tác.
- Thường ít hop hơn RabbitMQ RPC nếu hai dịch vụ có thể gọi trực tiếp và downstream nhanh.

### 6.2. Các giới hạn

- Availability của API phụ thuộc downstream ở phần đường đi đồng bộ.
- Khi downstream chậm, request threads/connections có thể bị chiếm; load có thể lan truyền sang các dịch vụ khác.
- Timeout không đồng nghĩa **hành động bên dưới chưa xảy ra**. Một request chuyển tiền timeout khi bên nhận đã commit có thể dẫn đến trùng chuyển khoản nếu người dùng bấm “thử lại” không có idempotency.
- Một chuỗi API sync A→B→C→D khiến latency và tỉ lệ lỗi tích lũy.

### 6.3. Ví dụ hợp đồng JSON đồng bộ

```http
POST /api/v1/shipping/quote HTTP/1.1
Content-Type: application/json

{"orderId":"O-100","postalCode":"700000"}

HTTP/1.1 200 OK
Content-Type: application/json

{"orderId":"O-100","amount":35000,"currency":"VND"}
```

**Hợp đồng:** response cung cấp **giá vận chuyển đã tính**. Nếu downstream không trả lời trong deadline, API cần lỗi có ý nghĩa (có thể `503`/`504` tùy tầng chịu lỗi) hoặc fallback được mô tả rõ. Không lặng lẽ trả một giá “thành công” không được xác minh.

## 7. RabbitMQ RPC: request–reply là một tương tác đồng bộ nếu caller chờ

### 7.1. Cơ chế RabbitMQ RPC

RabbitMQ RPC sử dụng request message gửi vào một queue, và reply qua `reply-to` để client ghép theo `correlationId`. Sơ đồ:

```mermaid
sequenceDiagram
    participant U as UI/HTTP client
    participant A as API (RabbitTemplate)
    participant Q as RabbitMQ rpc queue
    participant W as RPC worker
    U->>A: GET /quote (deadline)
    A->>Q: request + reply-to + correlation ID
    Q->>W: deliver request
    W->>W: tính giá
    W-->>A: reply tới reply-to (correlation ID)
    A-->>U: HTTP 200 + kết quả
```

RabbitMQ là transport bất đồng bộ, nhưng **API A vẫn đang đợi reply**. Vì thế luồng này là **đồng bộ đối với người dùng** và phải có deadline như HTTP/gRPC.

### 7.2. Các trường AMQP quan trọng

| Trường | Vai trò | Rủi ro nếu thiếu |
| --- | --- | --- |
| `replyTo` | Cho responder biết nơi gửi reply | Client không nhận được response |
| `correlationId` | Ghép đúng reply với request | Nhầm kết quả giữa request đồng thời |
| `messageId` / `requestId` | ID ổn định cho nghiệp vụ/idempotency | Retry có thể thực hiện side effect hai lần |
| `expiration` / request deadline | Giới hạn thời gian request hữu dụng | Request có thể nằm backlog quá lâu rồi mới xử lý |
| `contentType`/schema version | Hỗ trợ deserialize payload | Payload không tương thích, lỗi không rõ |
| `traceId`/`userContext` tối thiểu | Truy vết và xác thực theo policy | Khó debug; có nguy cơ truyền dữ liệu nhạy cảm không cần thiết |

`correlationId` không thay `idempotencyKey`: request thứ hai do người dùng bấm retry có thể có correlation ID khác nhưng **cùng một hành động nghiệp vụ**, cần dedupe theo khóa nghiệp vụ ổn định.

### 7.3. Direct Reply-To: tiện, nhưng không phải reply bền vững

RabbitMQ có cơ chế `amq.rabbitmq.reply-to` (Direct Reply-To) để tránh tạo reply queue mới cho mỗi request. Spring `RabbitTemplate` mặc định ưu tiên sử dụng direct reply-to nếu broker hỗ trợ.

**Điểm giới hạn:** Direct Reply-To là cơ chế **at-most-once** cho reply, không lưu phản hồi bền vững khi requester ngắt kết nối; message reply có thể bị mất. Client phải xử lý timeout, retry và response trễ. Với yêu cầu cần kết quả bền vững, cân nhắc lưu kết quả theo `jobId` hoặc một reply queue rõ ràng theo nhu cầu, không mong direct reply-to thay thế database trạng thái.

### 7.4. Ví dụ Spring Boot RPC (mẫu ngắn để hiểu contract)

Mã minh họa dùng `spring-boot-starter-amqp` và một queue `pricing.rpc` có sẵn, với responder trả chuỗi JSON. `RabbitTemplate` tự quản lý reply-to và correlation trong cơ chế `convertSendAndReceive(...)`.

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class PricingRpcConfiguration {

    @Bean("pricingRpcTemplate")
    RabbitTemplate pricingRpcTemplate(
            org.springframework.amqp.rabbit.connection.ConnectionFactory cf) {
        RabbitTemplate template = new RabbitTemplate(cf);
        template.setReplyTimeout(900); // ms: ví dụ minh họa, phải đo theo SLO
        return template;
    }
}
```

Client:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class PricingRpcClient {
    private final RabbitTemplate rpcTemplate;

    public PricingRpcClient(
            @Qualifier("pricingRpcTemplate") RabbitTemplate rpcTemplate) {
        this.rpcTemplate = rpcTemplate;
    }

    public String quoteJson(String requestJson) {
        Object result = rpcTemplate.convertSendAndReceive(
            "", "pricing.rpc", requestJson);

        if (result == null) {
            // Reply timeout: KHÔNG kết luận chắc worker chưa xử lý.
            throw new PricingUnavailableException("RPC reply timed out");
        }
        return (String) result;
    }

    static final class PricingUnavailableException
            extends RuntimeException {
        PricingUnavailableException(String message) { super(message); }
    }
}
```

Responder:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class PricingRpcResponder {

    @RabbitListener(queues = "pricing.rpc")
    public String calculate(String requestJson) {
        // Demo: thay bằng parse JSON, validate, tính toán, timeout backend.
        return "{\"amount\":35000,\"currency\":\"VND\"}";
    }
}
```

**Điều cần biết về ví dụ:**

1. `convertSendAndReceive(...)` **chặn thread gọi** tới khi có reply hoặc hết `replyTimeout`. Nếu gọi từ HTTP controller đồng bộ, HTTP client vẫn chờ.
2. `@RabbitListener` có giá trị trả về sẽ được listener adapter gửi như reply theo metadata mà template đặt trên request; ứng dụng thực tế cần converter/schema phù hợp.
3. `replyTimeout=900` chỉ là giá trị giả định, không áp dụng máy móc cho mọi workload.
4. Nếu queue `pricing.rpc` không tồn tại, request có thể không route; phải cấu hình/trông coi publisher returns/mandatory hoặc topology và phản hồi lỗi đúng, không gộp mọi lỗi vào “timeout”.
5. Khi dùng `RabbitTemplate` cho RPC, **không tùy tiện đăng ký một `ReturnsCallback` riêng trên chính template**: Spring AMQP dùng returns để xử lý request không route và có ràng buộc callback riêng. Theo tài liệu, để `mandatory` phát hiện request không route, cần publisher returns ở connection factory và để template quản lý callback đó.
6. Reply có thể đến trễ sau deadline; code gọi đã không chờ nữa. Hãy có chính sách idempotent và log correlation; đừng coi reply timeout là rollback.
7. Với dữ liệu nhạy cảm, kiểm tra content type, auth, hạn chế kích thước payload và không truyền token người dùng thô qua message.

### 7.5. Khi nào nên tránh RabbitMQ RPC?

- Yêu cầu cần kết quả **rất nhanh**, hai dịch vụ có thể giao tiếp trực tiếp và không cần hàng đợi.
- Worker có thể chạy quá timeout của HTTP; request queue có thể tăng backlog mà caller vẫn hết hạn chờ.
- Nghiệp vụ tạo side effect không idempotent, khiến retry sau reply timeout rủi ro.
- Muốn tiếp tục theo dõi tiến độ lâu dài sau khi người dùng đóng tab: nên dùng **durable job status** thay vì chỉ trông vào reply-to.
- Dịch vụ chỉ dùng RPC để “giấu đi” một chuỗi gọi đồng bộ dài; thực tế vẫn giữ coupling về thời gian và availability.

## 8. Bất đồng bộ theo trải nghiệm: trả công việc đã được nhận, không trả kết quả giả

### 8.1. Thiết kế tài nguyên trạng thái

Với tác vụ `export report` kéo dài:

```http
POST /api/v1/exports HTTP/1.1
Idempotency-Key: export-user-42-20261128-01
Content-Type: application/json

{"from":"2026-11-01","to":"2026-11-28","format":"CSV"}

HTTP/1.1 202 Accepted
Location: /api/v1/exports/job-1001
Retry-After: 3
Content-Type: application/json

{
  "jobId":"job-1001",
  "status":"QUEUED",
  "statusUrl":"/api/v1/exports/job-1001"
}
```

Frontend tiếp tục:

```http
GET /api/v1/exports/job-1001 HTTP/1.1

HTTP/1.1 200 OK
Content-Type: application/json

{
  "jobId":"job-1001",
  "status":"RUNNING",
  "progressPercent":65,
  "startedAt":"2026-11-28T10:00:00+07:00",
  "message":"Đang xuất dữ liệu"
}
```

Khi hoàn tất:

```json
{
  "jobId": "job-1001",
  "status": "SUCCEEDED",
  "progressPercent": 100,
  "downloadUrl": "/api/v1/exports/job-1001/file",
  "completedAt": "2026-11-28T10:02:30+07:00"
}
```

Nếu thất bại:

```json
{
  "jobId": "job-1001",
  "status": "FAILED",
  "errorCode": "SOURCE_UNAVAILABLE",
  "message": "Không thể hoàn thành do nguồn dữ liệu tạm thời không sẵn sàng",
  "canRetry": true
}
```

**Không trả `SUCCEEDED` trong `POST` chỉ vì message đã vào RabbitMQ.** Đó là nhầm lẫn giữa **đã chấp nhận** và **đã hoàn tất**. `GET status` thường có thể trả `200 OK` kèm trạng thái công việc, kể cả `FAILED`; HTTP status của truy vấn tài nguyên và business state của job là hai tầng khác nhau.

### 8.2. Mô hình trạng thái nên minh bạch

```mermaid
stateDiagram-v2
    [*] --> QUEUED: POST hợp lệ, commit DB + outbox
    QUEUED --> RUNNING: Worker nhận lease / bắt đầu
    RUNNING --> SUCCEEDED: Kết quả đã commit và file sẵn sàng
    RUNNING --> RETRYING: Lỗi tạm thời
    RETRYING --> QUEUED: Hẹn retry
    RUNNING --> FAILED: Lỗi vĩnh viễn / hết retry
    QUEUED --> CANCELLED: Hủy trước khi chạy
    RUNNING --> CANCELLING: Yêu cầu huỷ best-effort
    CANCELLING --> CANCELLED: Worker dừng an toàn
    CANCELLING --> SUCCEEDED: Đã xong trước khi huỷ có hiệu lực
    SUCCEEDED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
```

Các trạng thái **không phải tính năng RabbitMQ mặc định**. Chúng thuộc database/job service của ứng dụng. Queue chỉ chuyển message; quản lý job state cần lưu bền vững và có quy tắc chuyển trạng thái nhất quán.

### 8.3. Giao diện nên làm gì?

- Sau khi `202`, hiển thị “Đã nhận yêu cầu” và cung cấp ID/đường dẫn để người dùng quay lại.
- Khi `QUEUED`, có thể hiển thị “Đang chờ xử lý”; không giả vờ đã có 5% tiến độ nếu chỉ mới enqueue.
- Khi `RUNNING`, dùng tiến độ có thật nếu ước lượng được; nếu không, dùng thông báo “Đang xử lý” và thời gian cập nhật gần nhất, tránh thanh progress tự chạy vô nghĩa.
- Khi `SUCCEEDED`, hiển thị nút xem/tải kết quả, có thời hạn sử dụng nếu cần.
- Khi `FAILED`, nêu vấn đề người dùng có thể hiểu, cho phép retry/nhận hỗ trợ, không chỉ hiện stack trace.
- Khi `TIMED_OUT` hoặc `UNKNOWN`, giải thích rằng hệ thống đang xác minh trạng thái, tránh yêu cầu người dùng nhấn lại dẫn đến thao tác trùng.
- Khi người dùng tải lại trang/đổi thiết bị, vẫn truy cập được job theo quyền, không phụ thuộc state của một tab.

## 9. Đảm bảo `202 Accepted` thực sự có ý nghĩa: lưu bền vững trước khi trả

Một lỗi nguy hiểm:

```java
@PostMapping("/exports")
public ResponseEntity<?> submit(@RequestBody ExportRequest request) {
    rabbitTemplate.convertAndSend("exports.x", "export.create", request);
    return ResponseEntity.accepted().build(); // Chưa có đảm bảo bền vững
}
```

Nếu publish chưa confirm, exchange/routing key sai hoặc app chết ngay sau khi trả HTTP, user có thể nhận “đã chấp nhận” nhưng không có job để kiểm tra. Thiết kế tối thiểu cho tác vụ quan trọng là:

1. Validate request, xác thực quyền, giới hạn quota/tải.
2. Trong **một transaction DB**, ghi `job` trạng thái `QUEUED` và **outbox event**.
3. Commit transaction thành công rồi mới trả `202` với `jobId/statusUrl`.
4. Worker outbox publish command qua RabbitMQ với publisher confirm + returns nếu cần.
5. Sau khi broker confirm route phù hợp, đánh dấu outbox đã phát. Nếu unknown/timeout, giữ bản ghi để retry an toàn.
6. Consumer nhận, xử lý idempotently, cập nhật job state; ack sau khi commit thành công.
7. Nếu lỗi nhiều lần, đưa vào retry/DLQ và cập nhật job `FAILED` theo chính sách để người dùng không chờ vô hạn.

### 9.1. Sơ đồ transactional outbox

```mermaid
sequenceDiagram
    participant UI as Browser
    participant API as API + Database
    participant OB as Outbox worker
    participant MQ as RabbitMQ
    participant W as Export worker
    UI->>API: POST /exports + Idempotency-Key
    API->>API: Transaction: insert job QUEUED + outbox
    API-->>UI: 202 + jobId + statusUrl (sau commit)
    OB->>MQ: Publish export command + eventId
    MQ-->>OB: Publisher confirm (check return)
    MQ->>W: Deliver export job
    W->>W: Generate file + commit job result
    W->>MQ: Consumer ack sau commit
    UI->>API: GET /exports/{jobId}
    API-->>UI: 200 + SUCCEEDED + downloadUrl
```

`202` không cần đợi worker hoàn tất, nhưng **đợi DB commit** để có lời hứa “yêu cầu đã được ghi nhận” đáng tin. Nếu **mất DB** thì API không nên trả accepted khi chưa có cơ chế đảm bảo khác.

### 9.2. Ví dụ controller Spring Boot (minh họa contract)

```java
import java.net.URI;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/v1/exports")
public class ExportController {

    private final ExportJobService jobs;

    public ExportController(ExportJobService jobs) {
        this.jobs = jobs;
    }

    public record ExportRequest(String from, String to, String format) {}
    public record Accepted(String jobId, String status, String statusUrl) {}
    public record Status(String jobId, String state,
                         Integer progressPercent, String downloadUrl) {}

    @PostMapping
    public ResponseEntity<Accepted> create(
            @RequestHeader("Idempotency-Key") String idempotencyKey,
            @RequestBody ExportRequest request) {

        // Transactional service: INSERT job + outbox, commit trước khi return.
        String jobId = jobs.acceptAndCommit(idempotencyKey, request);
        String statusUrl = "/api/v1/exports/" + jobId;

        return ResponseEntity.accepted()
            .location(URI.create(statusUrl))
            .header("Retry-After", "3")
            .body(new Accepted(jobId, "QUEUED", statusUrl));
    }

    @GetMapping("/{jobId}")
    public Status status(@PathVariable String jobId) {
        // Service phải kiểm tra quyền truy cập job của người gọi.
        return jobs.findStatusForCurrentUser(jobId);
    }
}
```

Service contract sử dụng trong ví dụ:

```java
public interface ExportJobService {

    // Triển khai với @Transactional trên Spring-managed service:
    // - validate quyền/quota và payload;
    // - uniqueness (userId, idempotencyKey);
    // - nếu key đã tồn tại với cùng payload, trả cùng jobId;
    // - nếu key đã tồn tại nhưng payload khác, báo 409 Conflict;
    // - insert job + outbox trong MỘT transaction;
    // - chỉ return sau commit thành công.
    String acceptAndCommit(String idempotencyKey,
                           ExportController.ExportRequest request);

    // Bảo vệ authorization; trả 404/403 theo policy khi job không thuộc user.
    ExportController.Status findStatusForCurrentUser(String jobId);
}
```

**Đây là ví dụ contract, không phải triển khai JPA đầy đủ.** Hệ thống thật phải cài đặt service/repository, validation, exception mapping, transaction và security. Không tạo side effect trong controller rồi mới quyết định idempotency sau.

### 9.3. Bảo vệ khỏi người dùng nhấn nút nhiều lần

Đưa `Idempotency-Key` vào request:

| Lần gọi | Key | Nội dung | Hành vi API |
| --- | --- | --- | --- |
| Lần 1 | `K-100` | Xuất báo cáo tháng 11 | Tạo `job-123`, trả `202` |
| Lần 2 do mạng timeout | `K-100` | Cùng request | Trả lại `job-123`, không tạo job mới |
| Lần 3 | `K-100` | Đổi khoảng ngày | Trả lỗi `409 Conflict` hoặc policy tương đương |
| Yêu cầu mới thật sự | `K-101` | Xuất báo cáo tháng 11 | Tạo job mới nếu business cho phép |

Key phải **scoped theo user/tenant/operation**, có unique constraint, chính sách giữ dữ liệu và xác minh payload fingerprint; không tin raw key từ client như khóa phân quyền. Nếu request có side effect lớn, idempotency phải được kiểm tra transactionally để hai request đồng thời không vượt qua check rồi cùng tạo việc.

## 10. Worker async, retry và thông tin hiển thị cho người dùng

### 10.1. Consumer xử lý command

Một listener cơ bản:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ExportWorker {

    private final ExportProcessingService service;

    public ExportWorker(ExportProcessingService service) {
        this.service = service;
    }

    @RabbitListener(queues = "exports.jobs")
    public void handle(String jobId) {
        // Transaction-safe, idempotent theo jobId:
        // lấy lease nếu chưa có worker khác;
        // chuyển QUEUED -> RUNNING; thực hiện tạo file;
        // commit kết quả -> SUCCEEDED rồi mới return/ack.
        service.executeIdempotently(jobId);
    }
}

interface ExportProcessingService {
    void executeIdempotently(String jobId);
}
```

Với `AcknowledgeMode.AUTO`, Spring container thường ack sau khi listener hoàn tất thành công. Nếu listener lỗi, cơ chế reject/requeue/retry phụ thuộc cấu hình container và advice. Một queue nhận lại message sau crash có thể chạy tác vụ **hai lần**; worker phải kiểm tra job state/lease và tránh tạo file/side effect trùng không kiểm soát.

### 10.2. Tách lỗi tạm thời và lỗi vĩnh viễn

| Lỗi | Xử lý backend | Trạng thái/UX |
| --- | --- | --- |
| DB mất kết nối tạm thời | Retry giới hạn với backoff/jitter | `RETRYING` + thông báo “Đang thử lại” |
| Bản ghi không tồn tại do người dùng xóa | Thất bại có chủ đích, không retry vô hạn | `FAILED` + mã lỗi có thể hiểu |
| Timeout dịch vụ xuất file | Retry hoặc chia nhỏ job, theo deadline | `RETRYING`/`FAILED` theo chính sách |
| Poison message/schema sai | Nack/reject theo policy → DLQ; alert | `FAILED`, hỗ trợ hoặc hướng dẫn sửa |
| Broker không sẵn sàng khi outbox publish | Giữ outbox, retry khi phục hồi | `QUEUED` lâu hơn dự kiến; hiển thị thông tin chậm trễ |
| Worker crash sau commit nhưng trước ack | Redelivery, consumer dedupe theo job/event ID | Không tạo kết quả trùng; có thể giữ `SUCCEEDED` |
| Hết hạn job (quá deadline) | Chuyển terminal state có điều kiện transaction | `TIMED_OUT` hoặc `FAILED`, hướng dẫn thử lại |
| Người dùng yêu cầu cancel | Đánh dấu cancel request; worker kiểm tra trước side effect | `CANCELLING`; chỉ `CANCELLED` khi được xác nhận |

Không gộp tất cả lỗi vào “Network error, please retry”. Trên giao diện, người dùng cần phân biệt **có thể thử lại**, **đang tự xử lý lại**, **đã hoàn tất** và **cần liên hệ hỗ trợ**.

### 10.3. DLQ không tự cập nhật job `FAILED`

Nếu một command bị chuyển tới dead-letter queue mà không có consumer hoặc cơ chế đối soát, job trong DB có thể mãi ở `RUNNING`. Phải có:

- Consumer giám sát DLQ và mapping message tới `jobId` để cập nhật terminal state theo chính sách.
- Job watchdog phát hiện `RUNNING` quá lâu, lease hết hạn, retry trễ, không có heartbeat.
- Quản trị viên có thể điều tra `eventId`/`correlationId`, replay có kiểm soát hoặc đánh dấu thất bại sau khi xác minh.
- Retention job state đủ dài để khách hàng kiểm tra lịch sử; đừng xóa status cùng lúc xóa message RabbitMQ.

**RabbitMQ queue là phương tiện truyền tải công việc, không thay thế cơ sở dữ liệu trạng thái trải nghiệm người dùng.**

## 11. Cập nhật kết quả về UI: polling, SSE, WebSocket, webhook

Khi HTTP `POST` trả `202`, người dùng cần biết tiến độ. Có nhiều phương án:

| Phương án | Cách hoạt động | Phù hợp | Điều cần lưu ý |
| --- | --- | --- | --- |
| **Polling** | Client `GET /jobs/{id}` theo chu kỳ | Hầu hết web/mobile, dễ triển khai | Có tải truy vấn; dùng backoff/jitter, dừng khi terminal |
| **SSE** | Server đẩy cập nhật một chiều qua HTTP stream | Dashboard web cần trạng thái live | Kết nối có thể mất; reconnect và lấy snapshot |
| **WebSocket** | Hai chiều, subscribe job updates | UI phức tạp, tương tác liên tục | Quản lý room/auth/reconnect/sticky state |
| **Push notification** | Thông báo mobile khi kết quả có | Job dài, người dùng đóng app | Permission, token hết hạn, không dùng push làm nguồn dữ liệu chuẩn |
| **Email** | Gửi thông báo hoàn tất | Xuất báo cáo dài hoặc giao dịch nền | Có thể trễ/đưa vào spam, liên kết download có expiry |
| **Webhook** | Callback server-to-server | Đối tác B2B | Ký payload, retry, idempotent receiver và chống replay |

### 11.1. Polling có giới hạn tải

Một client có thể:

1. Bắt đầu polling sau khi nhận `202` và `statusUrl`.
2. Dùng `Retry-After` nếu server cung cấp; nếu không, chọn cadence thích hợp với UX.
3. Tăng khoảng polling theo backoff khi job kéo dài, thêm jitter để tránh đồng loạt truy vấn.
4. Dừng polling khi có `SUCCEEDED`/`FAILED`/`CANCELLED`/`TIMED_OUT`.
5. Khi mạng mất và quay lại, lấy **snapshot hiện tại** thay vì đoán số update đã bỏ lỡ.

Trong hệ thống có hàng chục nghìn job đồng thời, polling mỗi 100 ms có thể quá tốn; cân nhắc SSE/WebSocket, cache status và lập ngân sách tải.

### 11.2. Sự kiện realtime không được thay thế trạng thái bền vững

`SSE`/`WebSocket` thường là kênh **notification best-effort**. Người dùng có thể mất kết nối và bỏ lỡ một event `job.completed`. Do đó:

- **DB job state** là nguồn sự thật.
- Reconnect phải fetch status hiện tại.
- Push payload chỉ chứa ID/trạng thái tổng quát; dữ liệu nhạy cảm cần kiểm tra authorization và lấy qua API bảo vệ.
- Nếu cần replay thông báo đầy đủ, xây event log/sequence riêng; không giả định WebSocket tự lưu lịch sử.

## 12. Hủy công việc và “làm lại” không đơn giản như hủy HTTP

### 12.1. Client đóng tab không có nghĩa job bị huỷ

Đối với async, nhiệm vụ là để job có thể tiếp tục khi client mất mạng. Vì vậy **người dùng đóng tab không nên tự hủy job** nếu hợp đồng sản phẩm không yêu cầu. Hãy cung cấp một endpoint:

```http
POST /api/v1/exports/job-1001/cancel HTTP/1.1

HTTP/1.1 202 Accepted
Location: /api/v1/exports/job-1001

{"jobId":"job-1001","status":"CANCELLING"}
```

Điều này là **yêu cầu hủy**, không phải lời hứa job đã dừng. Worker phải kiểm tra trạng thái trước các side effect, xử lý transaction và cập nhật `CANCELLED` hoặc `SUCCEEDED` tùy race.

### 12.2. Nếu muốn huỷ xử lý đang chạy?

RabbitMQ không có API “xóa ngay một message đang xử lý và rollback mọi side effect của worker” ở tầng messaging. Giải pháp thuộc nghiệp vụ:

- Đánh dấu `cancellationRequested` trong DB.
- Worker kiểm tra giữa các bước hoặc dùng cancellation token có lưu trạng thái.
- Định nghĩa phần việc nào đã commit không thể rollback.
- Với side effect đã hoàn tất, có thể cần **compensating action** (ví dụ hoàn tiền) thay vì cố rollback.
- Chỉ phản hồi `CANCELLED` sau khi có bằng chứng phù hợp với chính sách.

### 12.3. Retry job đã thất bại

Endpoint retry nên tạo **attempt mới** hoặc chuyển job qua state transition có kiểm soát, giữ audit trail. Không publish lại bừa message cũ với key mới rồi xóa `FAILED`; có thể làm lẫn lịch sử, tạo side effect trùng và khiến support không xác định được attempt nào chạy.

## 13. Đồng bộ và bất đồng bộ về tính nhất quán dữ liệu

### 13.1. Đồng bộ không tự bảo đảm exactly-once

Một cuộc gọi HTTP/gRPC hoặc RabbitMQ RPC có thể thực hiện side effect ở downstream rồi **mất response**. Phía gọi timeout, retry; downstream nhận lần thứ hai. Vì thế với write operation, dù đồng bộ hay bất đồng bộ vẫn cần:

- Idempotency key hoặc business operation ID ổn định.
- Transaction và unique constraints ở nguồn dữ liệu sở hữu nghiệp vụ.
- Cơ chế kiểm tra “lệnh đã được áp dụng chưa?”.
- Chính sách retry có giới hạn với backoff, đặc biệt cho thao tác thanh toán/tồn kho.

### 13.2. Bất đồng bộ thường là eventual consistency

Một lệnh đã được nhận vào job/outbox chưa chắc read model lập tức cập nhật. Giao diện nên thể hiện:

```json
{
  "orderId":"O-100",
  "paymentStatus":"PROCESSING",
  "shipmentStatus":"NOT_STARTED",
  "lastUpdatedAt":"2026-11-28T10:01:00+07:00"
}
```

Không hiển thị `paymentStatus=PAID` nếu chỉ mới gửi request thanh toán mà chưa có xác nhận cuối. Nếu người dùng cần đọc lại ngay giá trị vừa ghi (read-your-writes), cân nhắc trả dữ liệu vừa commit trên response hoặc đọc từ nguồn authoritative thay vì read model async chưa bắt kịp.

### 13.3. Thứ tự sự kiện

Nếu một người dùng liên tiếp bấm “Tăng số lượng” và “Hủy đơn”, nhiều consumer async có thể xử lý khác thứ tự gửi nếu message đi vào nhiều queue/partition hoặc được thực thi song song. Thiết kế cần:

- Partition/routing key theo thực thể cần giữ thứ tự (ví dụ `orderId`).
- Version/sequence của entity, optimistic locking và kiểm tra state transition.
- Idempotency cho retry/redelivery.
- Thông báo conflict hợp lý thay vì lặng lẽ cập nhật sai trạng thái.

**Queue không thể tự hiểu rằng `CancelOrder` phải đến sau `IncreaseQuantity`** nếu producer, routing và domain logic không thể hiện quan hệ đó.

## 14. SLO, backpressure và điều kiện từ chối tiếp nhận

### 14.1. `202` không được là lời hứa vô hạn

Một hệ thống async có thể nhận 10.000 jobs/phút nhưng chỉ xử lý 100 jobs/phút. Nếu tiếp tục trả `202` không giới hạn, queue backlog tăng và người dùng đợi hàng giờ. Cần admission control:

- Quota theo user/tenant để tránh một khách hàng chiếm toàn bộ worker.
- Giới hạn số jobs ở trạng thái `QUEUED`/`RUNNING`.
- Ưu tiên có quy tắc theo loại job, tránh starvation.
- Khi quá tải, trả `429 Too Many Requests` hoặc `503 Service Unavailable` cùng `Retry-After` phù hợp, **nếu chưa chấp nhận/lưu job**.
- Nếu đã commit và trả `202`, hệ thống có trách nhiệm giữ job và trạng thái theo hợp đồng; không âm thầm xóa vì queue đầy.

### 14.2. Tính thời gian chờ queue bằng số liệu

Một cách ước lượng thô (không thay mô hình queueing chính xác):

```text
jobs đang chờ = 4.000
throughput worker ổn định = 100 jobs/phút
thời gian đợi xấp xỉ của job cuối ~= 40 phút
```

Con số trên chỉ có ý nghĩa nếu mỗi job có chi phí tương đương, throughput ổn định, không có ưu tiên/phân luồng và không có thêm job mới. Trên thực tế cần đo queue age, p95 job duration, hiệu suất của worker, số message redelivered và số job vào/ra mỗi phút.

Dùng dữ liệu này để quyết định **ước lượng thời gian chờ** có đủ đáng tin để hiển thị hay nên chỉ nói “Đang chờ xử lý”.

### 14.3. Những trường hợp nên quay lại đồng bộ

Không phải mọi task dài đều phù hợp async:

- Người dùng cần một kết quả để ra quyết định tức thời; trả `202` chỉ làm gián đoạn trải nghiệm.
- Nghiệp vụ không có cách lưu state/job hoặc cập nhật người dùng, và kết quả muộn không còn giá trị.
- Client không thể polling/nhận notification và không có kênh giao nhận kết quả khác.
- Số lượng request ít, xử lý nhanh/ổn định, chi phí trạng thái job cao hơn lợi ích.

Khi đó có thể tối ưu API sync, đặt deadline/circuit breaker, và quy định rõ tình huống khi kết quả không kịp.

## 15. Bảo mật, phân quyền và hợp đồng với người dùng

Một API async đưa thêm tài nguyên trạng thái mới vào hệ thống. Đừng coi `jobId` là bí mật duy nhất dùng để truy cập job.

- `POST` và `GET /jobs/{id}` phải kiểm tra auth/authorization, tenant isolation và quyền xem nội dung/kết quả.
- `Idempotency-Key` phải có scope; không cho người dùng dùng key của người khác để đọc `jobId`.
- Link tải file có thể cần signed URL thời hạn ngắn, kiểm tra quyền và chính sách retention.
- Correlation ID dùng truy vết, không nên nhét credential/token nguyên bản vào message headers.
- Với dữ liệu cá nhân, giới hạn retention message, status payload, log và DLQ; mã hóa transit (TLS) và at-rest theo yêu cầu.
- SSE/WebSocket/subscription status phải xác thực cả ở thời điểm kết nối và khi subscribe từng job.
- Webhook phải ký request, có chống replay và retry an toàn cho receiver.
- Trạng thái lỗi trả về client không được lộ internal stack trace, tên queue/hostname/SQL có thể gây rủi ro.

## 16. Giám sát và xử lý sự cố cho cả hai kiểu tích hợp

### 16.1. Theo dõi chung

| Metric/log | Đồng bộ | Bất đồng bộ | Ý nghĩa |
| --- | --- | --- | --- |
| API p50/p95/p99 | Rất quan trọng | Quan trọng cho **thời gian chấp nhận** | UX latency |
| Downstream timeout rate | Quan trọng | Theo dõi publisher/worker timeout riêng | Phát hiện cascade |
| Queue ready/unacked/lag | Khi RPC qua RabbitMQ | Rất quan trọng | Backpressure, lỗi consumer |
| Job accepted/completed/failed | Có thể là action state | Bắt buộc khi có job | End-to-end business outcome |
| Oldest pending age | Không điển hình với API sync thuần | Quan trọng | Job kẹt |
| Publisher confirm/returns | Nếu dùng broker | Quan trọng | Broker xác nhận và định tuyến |
| DLQ depth/retry attempts | Nếu dùng broker | Quan trọng | Poison messages |
| Duplicate requests skipped | Với write operations | Rất quan trọng | Chống người dùng nhấn lại/redelivery |
| Callback/push delivery failures | Không áp dụng | Với SSE/WebSocket/webhook | UI update reliability |
| Cancellation success rate | Tùy API | Hữu ích cho job dài | UX và chi phí |

### 16.2. Bảng chẩn đoán tình huống thường gặp

| Triệu chứng | Giải thích khả dĩ | Hành động |
| --- | --- | --- |
| Người dùng thấy spinner rồi 504 nhưng backend vẫn thay đổi dữ liệu | Caller timeout nhưng downstream vẫn commit | Dedupe theo operation ID; cho phép tra cứu trạng thái cuối |
| RPC timeout dù queue có message | Worker chậm, backlog hoặc reply bị mất | Đo queue age, reply-to/correlation; đặt deadline, retry an toàn |
| Nhiều lần gửi cùng form tạo nhiều job | Không có idempotency | Enforce unique key + payload fingerprint trong transaction |
| API trả `202` nhưng không có status URL | UX thiếu cơ chế theo dõi | Tạo job resource và `Location` |
| Job hiển thị `RUNNING` mãi | Worker crash, thiếu heartbeat/lease hoặc DLQ không cập nhật state | Watchdog, lease expiry, đối soát |
| UI hiện “Thành công” dù worker chưa chạy | Nhầm broker confirm với business completion | Tách `ACCEPTED/QUEUED` và `SUCCEEDED` |
| Email hoàn tất đến trước khi status API đổi | Thứ tự các kênh push và DB update không nhất quán | Commit state trước notification, client fetch authoritative state |
| Người dùng nhấn Cancel rồi vẫn nhận kết quả | Race giữa cancellation và completion | Định nghĩa hủy best-effort, hiển thị trạng thái cuối thật |
| Queue xử lý chậm dần theo giờ | Nhận nhiều hơn khả năng phục vụ | Admission limit, capacity planning, worker scale |
| Job async “mất” khi app crash | Chỉ publish trực tiếp rồi trả `202`, không có durable accept | Commit DB + outbox trước khi xác nhận |
| Push notification mất khi offline | Push không phải storage | Reconnect + GET status |
| Một sự kiện bị xử lý hai lần | Redelivery hoặc retry after unknown publish | Idempotent consumer và DB unique constraints |

## 17. Các ca thiết kế cần tự thực hành

### 17.1. Bài lab A: xây request–reply có deadline

**Mục tiêu:** hiểu đồng bộ với người dùng dù transport là AMQP.

1. Tạo queue `pricing.rpc` và responder `@RabbitListener` trả giá.
2. Dùng `RabbitTemplate.convertSendAndReceive` với reply timeout ngắn.
3. Gửi 100 request, đo p50/p95 end-to-end từ HTTP client.
4. Thêm `Thread.sleep` vào responder để mô phỏng xử lý chậm hơn deadline.
5. Quan sát caller timeout; worker vẫn có thể tiếp tục, reply có thể đến muộn.
6. Nếu RPC có side effect, bổ sung `requestId` ổn định và idempotency khi caller retry.

**Tiêu chí đạt:** giải thích được tại sao request–reply qua RabbitMQ vẫn **đồng bộ đối với người dùng**.

### 17.2. Bài lab B: export async với HTTP `202`

**Mục tiêu:** trả kết quả chấp nhận đáng tin và theo dõi tiến độ.

1. Tạo DB table `export_jobs` và `outbox_events`.
2. `POST /api/v1/exports` kiểm tra `Idempotency-Key`, commit job + outbox trong một transaction.
3. Chỉ sau commit, trả `202` và `Location: /api/v1/exports/{id}`.
4. Outbox worker publish `jobId` tới RabbitMQ, theo dõi publisher confirm/returns.
5. Consumer tạo file, cập nhật `RUNNING` và `SUCCEEDED`; ack sau commit.
6. Client polling trạng thái tới terminal; thêm SSE/WebSocket là phần mở rộng.
7. Giả lập crash giữa DB commit và publish; đảm bảo job vẫn nằm trong outbox để gửi sau.
8. Giả lập crash giữa worker commit và consumer ack; đảm bảo không tạo file trùng vô nghĩa.

**Tiêu chí đạt:** một job đã được `202` không biến mất chỉ vì tiến trình restart, và người dùng luôn có thể truy vấn trạng thái bằng ID phù hợp.

### 17.3. Bài lab C: quyết định UI cho luồng thanh toán

Thiết kế hai phương án:

- **Phương án 1 (sync):** HTTP đợi PSP trả trạng thái cuối trong deadline. Nếu có xác nhận chắc chắn, trả `PAID`; nếu timeout, hiển thị `UNKNOWN/PROCESSING` và dùng idempotency key để tra cứu.
- **Phương án 2 (async/hybrid):** Tạo payment intent bền vững, trả `202 PROCESSING`, worker/webhook PSP cập nhật trạng thái cuối, UI polling/push, không phát hàng trước `PAID`.

Đánh giá theo p95 latency, rủi ro duplicate charge, khả năng PSP callback muộn, số người dùng rời trang và SLA giao hàng. **Không** đánh dấu thanh toán thành công chỉ vì command đã vào RabbitMQ.

### 17.4. Ma trận kiểm thử tổng hợp

| Test | Thao tác | Kết quả mong muốn |
| --- | --- | --- |
| T1 | RPC responder trả nhanh | Caller nhận kết quả trong deadline |
| T2 | RPC responder chậm hơn reply timeout | Caller biết timeout, downstream state vẫn cần xác minh |
| T3 | RPC reply đến muộn sau retry | Không áp dụng side effect trùng |
| T4 | POST async thành công | `202` + jobId + statusUrl, DB đã commit |
| T5 | DB commit fail khi POST async | Không trả accepted giả; API báo lỗi phù hợp |
| T6 | User nhấn Submit hai lần với cùng key | Chỉ một job, cùng jobId |
| T7 | Dùng cùng key với payload khác | Conflict, không dùng lại job sai |
| T8 | Broker mất kết nối khi outbox gửi | Job vẫn pending; retry không làm side effect trùng |
| T9 | Worker crash sau DB commit trước ack | Message có thể redeliver; job vẫn đúng một kết quả |
| T10 | DLQ nhận poison message | Job có error state/watchdog, không kẹt mãi `RUNNING` |
| T11 | Client đóng tab, mở lại | Tra cứu job state vẫn được |
| T12 | SSE/WebSocket mất kết nối | Reconnect và fetch snapshot |
| T13 | User cancel job khi RUNNING | Có thể `CANCELLING` rồi `CANCELLED` hoặc `SUCCEEDED` theo race |
| T14 | Hệ thống quá tải | Từ chối tiếp nhận theo `429/503` hoặc đưa vào hàng đợi có SLA rõ |
| T15 | Một trong hai queue subscriber mất binding | Không nhầm confirm/mandatory với việc tất cả đích đã nhận |
| T16 | Tăng worker từ 2 lên 10 | Đo throughput/DB bottleneck, không giả định scale tuyến tính |

## 18. Câu hỏi tự kiểm tra

1. **Dùng RabbitMQ cho request–reply, HTTP controller vẫn chờ reply. Trải nghiệm là đồng bộ hay bất đồng bộ?** — Đồng bộ với người dùng.
2. **Vì sao `RabbitTemplate.replyTimeout` không bảo đảm worker đã rollback?** — Timeout chỉ nói client không có reply đúng hạn; worker có thể đã thực hiện side effect.
3. **`202 Accepted` có nghĩa job chắc chắn `SUCCEEDED` trong tương lai không?** — Không. Nó chỉ xác nhận đã nhận để xử lý, kết quả cuối còn có thể thất bại.
4. **Khi nào `201 Created` chính xác hơn `202`?** — Khi tài nguyên đã thực sự được tạo/commit và API có thể xác nhận thành công của phần việc đó.
5. **Tại sao không trả `202` trước khi DB commit job/outbox?** — Người dùng có thể nhận accepted nhưng job biến mất khi process/broker lỗi.
6. **Có cần `statusUrl` nếu dùng SSE/WebSocket không?** — Vẫn nên có vì push có thể bị mất và client cần fetch snapshot.
7. **`correlationId` và `Idempotency-Key` khác nhau thế nào?** — Correlation ghép request với reply; idempotency ngăn lặp side effect của cùng thao tác nghiệp vụ.
8. **Người dùng bấm Cancel khi worker vừa hoàn tất. Có chắc `CANCELLED` không?** — Không; cancel có thể là best-effort và race với completion.
9. **DLQ đã nhận message lỗi thì giao diện tự biết `FAILED` chưa?** — Chưa. Cần cập nhật job state/watchdog/consumer DLQ.
10. **Tại sao xác nhận publisher `ack=true` không phải bằng chứng người dùng đã được xử lý?** — Đó chỉ là tín hiệu broker xử lý publish; consumer/DB là giai đoạn sau.
11. **Điểm mạnh của hybrid create-sync + process-async?** — Có ID/tài nguyên bền vững ngay, không giữ HTTP chờ mọi công việc nền.
12. **Nếu downstream cần 20 giây nhưng UX deadline 1 giây, RPC qua broker có giải quyết được không?** — Không nếu vẫn chờ reply; cần đổi UX, caching, tối ưu hoặc async job.
13. **Vì sao vẫn cần idempotency trong REST sync?** — Timeout sau khi server commit có thể khiến client retry cùng side effect.
14. **Làm sao xử lý user rời trang khi export chạy?** — Job tiếp tục theo backend, người dùng truy cập lại bằng job ID và quyền hợp lệ.
15. **Khi nào nên trả `429` thay vì `202`?** — Khi hệ thống chưa chấp nhận job và cần từ chối do quota/rate limit; không trả accepted giả.
16. **Direct Reply-To có đảm bảo reply được lưu bền vững khi client disconnect không?** — Không; reply at-most-once và có thể mất, cần timeout/idempotent retry.
17. **Số liệu nào quyết định async có phục vụ UX tốt?** — Time to acknowledgement, time to result, completion rate, backlog age, tỉ lệ retry và phản hồi người dùng.

## 19. Checklist thiết kế trước khi đưa vào production

- [ ] Hợp đồng UI nêu rõ **đã nhận**, **đang xử lý**, **thành công cuối** và **thất bại**.
- [ ] Đồng bộ chỉ dùng khi deadline và SLO thực tế đủ đáp ứng; không chuỗi call vô hạn.
- [ ] Nếu dùng RabbitMQ RPC: có reply timeout, correlation, xử lý reply muộn và idempotency.
- [ ] Nếu dùng async job: `202` chỉ sau khi lưu bền vững, có `jobId/statusUrl` và endpoint authorization.
- [ ] Có state machine và terminal states; job kẹt được phát hiện bằng watchdog/lease.
- [ ] Có `Idempotency-Key`/event ID, unique constraint, retry/backoff có giới hạn.
- [ ] Có outbox hoặc phương án bền vững tương đương cho accepted-but-not-published.
- [ ] Có publisher confirms/returns, consumer acknowledgement, DLQ và quy trình replay có kiểm soát.
- [ ] Có cơ chế UI nhận progress (polling/push) và fetch snapshot khi reconnect.
- [ ] Có chính sách cancellation/compensation rõ ràng cho side effect đã commit.
- [ ] Có giới hạn tải/admission control, quota/tenant isolation và kế hoạch capacity.
- [ ] Có tracing từ HTTP request qua eventId/jobId tới consumer và kết quả DB.
- [ ] Có test crash giữa commit–publish, publish–confirm, process–ack và timeout.
- [ ] Có chính sách retention/bảo mật cho job state, file, payload và log.

## 20. Kết luận

**Đồng bộ** nên được chọn khi người dùng thực sự cần kết quả ngay và hệ thống có thể đáp ứng deadline một cách đáng tin cậy. **RabbitMQ RPC** là công cụ request–reply hữu ích trong hệ sinh thái AMQP nhưng **không loại bỏ tính chờ đồng bộ của caller**. **Bất đồng bộ** nên được chọn khi công việc dài, kết quả có thể nhận sau, hoặc hệ thống cần backlog, retry và khả năng tiếp tục sau khi client rời trang. **Hybrid** thường tạo trải nghiệm tốt: ghi nhận bước quan trọng bền vững ngay, rồi xử lý các tác vụ phụ bằng queue.

Điều quyết định UX không phải có dùng RabbitMQ hay không, mà là người dùng biết **đang ở trạng thái nào**, **khi nào có kết quả cuối**, **có thể làm gì khi lỗi xảy ra**, và hệ thống có thực sự giữ lời hứa đó dưới timeout, crash và redelivery hay không.

## Tài liệu tham khảo

- [RabbitMQ — RPC tutorial (Java)](https://www.rabbitmq.com/tutorials/tutorial-six-java): `replyTo`, `correlationId`, RPC reply, duplicate responses và idempotency.
- [RabbitMQ — Direct Reply-To](https://www.rabbitmq.com/docs/direct-reply-to): direct reply-to, giới hạn reply at-most-once và xử lý requester disconnect.
- [Spring AMQP — Request/Reply Messaging](https://docs.spring.io/spring-amqp/reference/amqp/request-reply.html): `convertSendAndReceive`, `replyTimeout`, Direct Reply-To, `AsyncRabbitTemplate`.
- [Spring AMQP — AmqpTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `RabbitTemplate`, confirms/returns và converter.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): mô hình ack/confirm và giới hạn bảo đảm.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): connection failure, retry, redelivery và idempotency.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replicated work queues, delivery limit, dead-lettering.
- [HTTP Semantics RFC 9110 — `202 Accepted`](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.3.3): ngữ nghĩa accepted và status monitor.
- [MDN — HTTP `202 Accepted`](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status/202): response bất đồng bộ và ví dụ status resource.

