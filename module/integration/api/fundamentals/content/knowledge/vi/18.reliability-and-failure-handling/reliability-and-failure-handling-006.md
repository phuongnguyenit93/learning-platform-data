# Tránh khuếch đại lưu lượng do retry ở nhiều tầng

Trong hệ thống tích hợp, retry giúp khắc phục một số lỗi tạm thời: kết nối chập chờn, một instance vừa khởi động lại, hoặc dịch vụ phụ thuộc nhất thời không sẵn sàng. Tuy nhiên, retry cũng có thể biến một sự cố nhỏ thành sự cố lớn. Một request từ người dùng có thể đi qua ứng dụng, SDK, API gateway, service, HTTP client nội bộ, message broker và database. **Nếu mỗi tầng đều tự retry mà không biết những tầng khác đang làm gì, số lượt gọi vào thành phần đang lỗi có thể tăng theo cấp số nhân.**

Ví dụ một ứng dụng gọi API đơn hàng. Mobile app retry tối đa ba lần, gateway cũng retry ba lần, order service gọi inventory service ba lần, và inventory service retry database ba lần. Trong trường hợp xấu nhất, **một yêu cầu của người dùng có thể dẫn tới 81 lần thử tới database** nếu mọi vòng lặp đều đi đến lớp sâu nhất. Khi database chậm vì quá tải, 81 lần thử không giúp nó hồi phục; chúng có thể khiến hàng đợi và thời gian chờ tăng nhanh hơn.

Bài học này thuộc chương **Độ tin cậy và hành vi khi có sự cố** của module `INTEGRATION_API_FUNDAMENTALS`. Module xây dựng nền tảng thiết kế API như hợp đồng giao tiếp giữa các hệ thống, từ HTTP request-response, lỗi và dữ liệu trao đổi đến bảo mật, độ tin cậy, hiệu năng và khả năng tương thích. Chúng ta sẽ thiết kế **retry như một chính sách có ngân sách và chủ sở hữu**, thay vì một vòng lặp tự phát, để tăng khả năng phục hồi mà không khuếch đại sự cố.

**Các ngưỡng retry, timeout, số điểm ngân sách và code trong bài là ví dụ minh họa**. Không có một cấu hình cố định đúng cho mọi API: cần hiệu chỉnh từ SLO, tải thực tế, độ trễ, đặc tính thao tác, năng lực hạ tầng và hợp đồng với các bên tích hợp.

Sau bài học, bạn có thể:

- Tính và giải thích **retry amplification** khi nhiều tầng cùng lặp request.
- Phân biệt lỗi nên retry với lỗi cần sửa request, và hiểu vì sao **timeout không chứng minh thao tác chưa được thực hiện**.
- Chọn **tầng sở hữu retry**, giới hạn số lần thử bằng ngân sách và deadline truyền xuyên chuỗi gọi.
- Dùng **exponential backoff với jitter**, `Retry-After` và điều kiện idempotency phù hợp.
- Kết hợp retry với **load shedding, circuit breaker, bulkhead, admission control** và giới hạn đồng thời.
- Kiểm thử, quan sát và xử lý sự cố mà không làm quá tải hệ thống đang suy giảm.

## 1. Một tình huống quen thuộc: dịch vụ chậm, mọi tầng đều “tốt bụng”

Giả sử hệ thống có luồng:

```mermaid
flowchart LR
    U["Người dùng"] --> C["Mobile/Web client"]
    C --> G["API gateway"]
    G --> O["Order service"]
    O --> I["Inventory service"]
    I --> D[("Database")]
```

Mỗi tầng được triển khai riêng và đều có một chính sách retry được xem là hợp lý:

| Tầng | Số lần thử tối đa cho một lời gọi | Lý do cấu hình |
|---|---:|---|
| Client gọi gateway | 3 | Chịu lỗi mạng di động |
| Gateway gọi order service | 3 | Chịu lỗi instance |
| Order service gọi inventory | 3 | Chịu lỗi kết nối/service |
| Inventory service gọi DB | 3 | Chịu lỗi kết nối DB tạm thời |

**Số lần thử = lần đầu + các lần retry.** Nếu cấu hình nói “tối đa 2 lần retry”, thì tổng attempts là 3.

Khi DB suy giảm, mỗi attempt của tầng trên có thể kích hoạt đủ attempts của các tầng dưới. Vì thế:

```text
Số attempts cực đại tới DB cho một user operation
= 3 (client)
  × 3 (gateway)
  × 3 (order service)
  × 3 (inventory service)
= 81
```

Đây là **cận trên minh họa** khi các lần thử đều đi đến tầng sâu nhất trước khi trả lỗi; hệ thống thực còn có deadline, circuit breaker, cache, connection limits và các đường xử lý khác. Tuy nhiên nó cho thấy **vấn đề kiến trúc**: từng thành phần chỉ nhìn thấy “tôi retry ít thôi”, trong khi thành phần cuối nhận tổng số lần thử rất lớn.

### Hệ quả tải

Nếu ban đầu có 100 yêu cầu người dùng trong một khoảng thời gian, cận trên số attempts tới DB có thể là:

```text
100 × 81 = 8.100 database attempts
```

Đây không phải khẳng định mỗi request đều sinh đúng 81 truy vấn SQL: một attempt có thể tạo nhiều hoặc không tạo query; phép nhân phản ánh **số lần thử ở tầng sâu nhất** nếu các tầng đều retry. Quan trọng là **tải phát sinh không còn tỉ lệ tuyến tính với số người dùng** như người thiết kế từng tưởng.

## 2. Retry amplification là gì?

**Retry amplification (khuếch đại do thử lại)** là hiện tượng các lần thử bổ sung từ nhiều client hoặc nhiều tầng làm tăng số operation được gửi xuống thành phần phụ thuộc, thường nghiêm trọng khi thành phần đó đang chậm hoặc trả lỗi.

Trong chuỗi gọi có `k` tầng retry, nếu mỗi tầng cho tối đa `a_i` attempts cho một lời gọi, cận trên attempts tới downstream cuối có thể là:

\[
A_{\max}=\prod_{i=1}^{k}a_i
\]

Nếu tất cả tầng có cùng `a` attempts thì:

\[
A_{\max}=a^k
\]

Ví dụ:

| Số tầng retry | 2 attempts/tầng | 3 attempts/tầng | 4 attempts/tầng |
|---|---:|---:|---:|
| 1 | 2 | 3 | 4 |
| 2 | 4 | 9 | 16 |
| 3 | 8 | 27 | 64 |
| 4 | 16 | 81 | 256 |
| 5 | 32 | 243 | 1.024 |

Bảng là **giới hạn trong mô hình lồng nhau**, không phải dự báo mọi request thực tế. Nhưng nó làm rõ vì sao “thêm một retry nhỏ ở mỗi tầng” có thể tạo ra bước tăng lớn về tải.

### Retry khác fan-out nhưng có thể kết hợp

Một service gọi **ba downstream khác nhau** song song là fan-out, không nhất thiết retry. Nếu mỗi nhánh lại retry, cả số request và sức ép lên các downstream có thể tăng.

```text
1 user operation
  -> 3 downstream calls
  -> mỗi call 3 attempts
  => tối đa 9 downstream attempts
```

Nếu một downstream có nhiều tài nguyên con hoặc recursive fan-out, tổng chi phí có thể lớn hơn nhiều. Vì vậy cần đo **số lần gọi downstream trên một yêu cầu gốc**, không chỉ số lần retry của từng HTTP client.

## 3. Vì sao retry tạo vòng xoáy làm sự cố nặng hơn?

Giả sử một service bình thường xử lý 1.000 request/s. Khi phụ thuộc chậm, khả năng xử lý còn 400 request/s. Nếu 800 yêu cầu gốc vẫn tới mỗi giây, hệ thống đã quá tải **ngay cả trước retry**. Retry làm lượng attempts vào service tăng, khiến:

1. Hàng đợi dài hơn, latency cao hơn.
2. Nhiều request vượt timeout.
3. Client coi timeout là lỗi tạm và retry.
4. Các attempts mới chiếm connection, CPU, memory và worker.
5. Hàng đợi lại dài hơn; thêm request timeout.
6. Hệ thống mất khả năng xử lý cả lưu lượng có thể cứu được.

```mermaid
flowchart TD
    A["Downstream chậm hoặc giảm capacity"] --> B["Hàng đợi và latency tăng"]
    B --> C["Timeout / lỗi tạm tăng"]
    C --> D["Nhiều tầng retry thêm request"]
    D --> E["Tải vào downstream tăng"]
    E --> B
    E --> F["Connection pool/CPU bị chiếm"]
    F --> B
```

Đây là **positive feedback loop** nguy hiểm. Retry hữu ích khi lỗi có xác suất độc lập, ít tốn tài nguyên và dịch vụ còn capacity để phục hồi; retry có thể gây hại khi lỗi thực chất là **saturation**, capacity shortage hoặc dependency outage kéo dài.

### Lỗi “transient” không phải lúc nào cũng nên retry

Một `503` có thể do instance mới đang khởi động và có khả năng phục hồi nhanh, nhưng cũng có thể do toàn cụm hết kết nối DB. Một timeout có thể do gói tin thất lạc, nhưng cũng có thể vì service đang xử lý lâu hơn bình thường. Cần phân biệt **nguyên nhân, tình trạng tải, loại operation và thời gian còn lại** trước khi quyết định.

## 4. Phân biệt attempt, retry, operation và request gốc

Một hệ thống nên dùng thuật ngữ nhất quán:

| Thuật ngữ | Ý nghĩa | Ví dụ |
|---|---|---|
| **Logical operation** | Một ý định của người dùng/nghiệp vụ | Tạo đơn từ giỏ `cart_71` |
| **Root request** | Request đầu tiên đại diện cho operation tại ranh giới hệ thống | `POST /orders` từ app |
| **Attempt** | Một lần thử gửi một lời gọi | Gateway gửi một HTTP request tới order service |
| **Retry** | Attempt sau lần đầu cho cùng logical call | Gửi lại sau timeout |
| **Hedge** | Gửi một attempt dự phòng khi attempt đầu vẫn chạy | Gửi request thứ hai để giảm tail latency |
| **Redelivery** | Cùng message/event được broker giao lại | Worker nhận `evt_771` lần thứ hai |
| **Business effect** | Tác động nghiệp vụ cuối cùng đã commit | Một đơn được tạo, một khoản thu được ghi |

Các khái niệm không được đánh đồng. **Năm HTTP attempts vẫn có thể chỉ tạo một đơn** nếu idempotency đúng. Ngược lại **một HTTP attempt** có thể gửi nhiều lệnh downstream hoặc phát nhiều event nếu handler được thiết kế sai.

### Vì sao phải tách?

Nếu dashboard chỉ đo tổng HTTP requests, một đợt tăng attempts do retry có thể bị nhầm là tăng người dùng. Nếu chỉ đo business effects, có thể bỏ qua chuyện mỗi hiệu ứng đang tốn gấp 20 lần resource. Cần đo **cả lưu lượng gốc, attempts và effects**.

## 5. Nguyên tắc số một: một chủ sở hữu retry rõ ràng

Cách giảm multiplication hiệu quả là **quy định tầng nào chịu trách nhiệm retry** cho mỗi loại lời gọi. Không nhất thiết cấm retry ở mọi tầng khác trong mọi tình huống, nhưng **không để các tầng tự động lồng nhiều vòng retry độc lập**.

Ví dụ chính sách:

| Đường gọi | Chủ sở hữu retry được chọn | Những tầng còn lại |
|---|---|---|
| App → public Order API | App chịu network retry có giới hạn, với idempotency | Gateway không tự retry POST có side effect |
| Gateway → Order service | Gateway có thể retry **kết nối chưa gửi request** hoặc GET an toàn theo budget | Order service không có vòng lặp retry lồng không kiểm soát |
| Order → Inventory | Order service chịu retry cho idempotent read, tối đa ít attempts | HTTP SDK bên dưới không retry độc lập |
| Inventory → DB | DB client chỉ retry những lỗi transaction xác định có chiến lược | Tầng trên biết deadline và lỗi đã được retry |
| Broker → worker | Broker/consumer điều phối redelivery, inbox idempotent | Handler không tự enqueue vô hạn |

Một lựa chọn thực tế là **retry tại tầng có đủ ngữ cảnh để biết operation an toàn**, vì tầng đó hiểu method, state, idempotency key, business deadline và khả năng đối soát.

### Sở hữu retry theo loại thao tác, không theo tên đội

- **GET read-only** và query có thể được retry có giới hạn ở gateway hoặc client, nếu không gây quá tải.
- **POST tạo thanh toán** chỉ retry khi có cơ chế idempotency/business identity và hợp đồng provider phù hợp.
- **Webhook** thường được provider/broker retry; consumer phải xử lý redelivery an toàn.
- **Database transaction** có thể cần retry nguyên transaction trong một số lỗi serialization, không phải từng câu lệnh tùy tiện.

**Nếu chọn retry ở hai tầng**, phải có **shared budget hoặc ranh giới cụ thể** để chúng không tạo phép nhân vô ý. “Mỗi tầng 3 lần” không phải một hợp đồng end-to-end.

## 6. Retry budget: giới hạn tổng số nỗ lực

**Retry budget** là ràng buộc số attempts hoặc số chi phí retry mà một logical operation được phép sử dụng. Có hai chiều khác nhau:

1. **Per-operation budget:** một yêu cầu gốc có bao nhiêu attempts, bao nhiêu thời gian chờ và tổng deadline?
2. **Fleet/service budget:** toàn bộ hệ thống có thể phát bao nhiêu **lưu lượng retry bổ sung** so với lưu lượng gốc trong một cửa sổ?

Ví dụ chính sách minh họa:

```text
Root operation deadline: 2.5 giây
Tổng downstream attempts được phép: 3
Tổng retry bổ sung được phép: 2
Không retry khi chỉ còn dưới 150 ms
Retry traffic toàn service: tối đa 10% original traffic
```

Từng số cần được đo và điều chỉnh theo SLO. “10%” ở đây chỉ minh họa ý tưởng **đặt trần tỷ lệ retry**, không phải ngưỡng chung cho mọi hệ thống.

### Budget không chỉ là biến đếm trong một process

Một request qua nhiều service không được tự reset budget về 3 attempts ở mỗi hop. Nếu dùng **retry budget propagation**, các tầng cần thống nhất thông tin và quyền tin cậy:

```text
requestId: req_871
deadline: thời điểm tuyệt đối do caller/server tin cậy xác định
remainingRetryBudget: 2
```

Đây là **mô hình nội bộ**, không phải HTTP header tiêu chuẩn. Không được tin một header `X-Retry-Budget: 999999` do client ngoài Internet tự đặt để tăng quyền retry. Gateway phải chuẩn hóa/giới hạn ngân sách; service nội bộ chỉ tin metadata từ nguồn đã xác thực.

### Budget theo số attempt hay theo chi phí?

Một GET trả dữ liệu cache có thể rẻ hơn một POST gọi PSP hoặc một SQL aggregate lớn. Với hệ thống phức tạp, có thể **tính cost units** thay cho số attempts thuần, nhưng đây là bước nâng cao. Trước tiên, một trần attempts rõ ràng và deadline chung thường đã giảm mạnh amplification.

## 7. End-to-end deadline: không cho mỗi tầng bắt đầu lại đồng hồ

Một lỗi khác là từng service đặt timeout 2 giây **từ lúc nhận request**, bất kể upstream chỉ còn 200 ms trước khi trả timeout cho người dùng.

Ví dụ:

```text
Client deadline: 2 giây
Gateway timeout riêng: 2 giây
Order service timeout riêng: 2 giây
Inventory service timeout riêng: 2 giây
DB timeout riêng: 2 giây
```

Nếu mỗi hop bắt đầu đồng hồ mới mà không phối hợp, tổng thời gian và công việc có thể vượt xa mức client còn chờ. Khi client đã bỏ cuộc, downstream vẫn tiếp tục chạy, giữ tài nguyên rồi bị các retry mới đè lên.

### Truyền deadline chung

Một thiết kế tốt hơn:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Order service
    participant I as Inventory service
    C->>G: Request với tổng deadline 2.5s
    G->>O: Gửi remaining deadline đã giảm
    O->>I: Gửi remaining deadline đã giảm
    I->>I: Chỉ thử nếu đủ thời gian
    alt Phụ thuộc trả kịp
      I-->>O: Kết quả
      O-->>G: Kết quả
      G-->>C: Kết quả
    else Hết deadline/cancel
      I-->>O: Deadline exceeded
      O-->>G: Không tự retry vô hạn
      G-->>C: Timeout/lỗi theo hợp đồng
    end
```

Deadline không phải lời hứa rằng mọi side effect **tự rollback** khi hết thời gian. Đặc biệt với thao tác thanh toán, request có thể đã commit dù caller timeout; cần idempotency và đối soát.

### Công thức ngân sách thời gian

Nếu một operation còn `T` mili giây và đang cân nhắc retry:

\[
T_{\mathrm{remaining}}
\ge T_{\mathrm{backoff}}+
T_{\mathrm{attempt}}+
T_{\mathrm{response\ overhead}}
\]

Nếu điều kiện không còn thỏa, **đừng retry chỉ vì chưa đủ số lần cấu hình**. Trong thực tế nên dành một khoảng dự phòng cho gateway, serialization và network.

## 8. Timeout của mỗi attempt và tổng deadline là hai giới hạn khác nhau

- **Per-attempt timeout:** không để một lời gọi treo vô hạn.
- **Total operation deadline:** không để toàn bộ chuỗi retry kéo dài quá mục tiêu trải nghiệm/SLO.
- **Queue wait timeout:** không để request ngồi trong hàng đợi đến lúc đã vô nghĩa.
- **Connection timeout:** bảo vệ bước thiết lập kết nối, khác response timeout.

Ví dụ một request GET có total deadline 1.5 giây:

```text
Attempt 1: 500 ms timeout
Backoff:    120 ms
Attempt 2: 500 ms timeout
Backoff:    200 ms
Attempt 3: tối đa 180 ms còn lại, thường nên bỏ vì không đủ budget
```

Phép tính ví dụ cho thấy **số attempts tối đa về mặt cấu hình** không có nghĩa được dùng hết. Nếu attempt trước sử dụng nhiều thời gian hơn hoặc jitter lớn hơn, attempts sau có thể bị bỏ.

### Cancellation phải đi cùng deadline

Khi caller hủy request, cần truyền signal xuống HTTP client, RPC và truy vấn DB trong phạm vi thư viện hỗ trợ. Nếu phía sau vẫn chạy sau khi client bỏ cuộc, tải tài nguyên không giảm.

Lưu ý: cancellation là **best effort** và không đảo ngược thao tác đã commit. Một API phải phân biệt “caller không nhận được phản hồi” với “nghiệp vụ chưa xảy ra”.

## 9. Lỗi nào nên retry, lỗi nào không?

Không nên viết quy tắc “mọi 5xx retry, mọi 4xx không retry” rồi áp máy móc. Xét **status, method, nguồn lỗi, tác động đã xảy ra và chính sách endpoint**.

| Tình huống | Có nên retry? | Điều kiện |
|---|---|---|
| `GET` bị reset kết nối tạm | Có thể | Chưa hết deadline/budget, downstream còn capacity |
| `503 Service Unavailable` có `Retry-After` | Có thể | Tuân chỉ dẫn, backoff, giới hạn attempts |
| `429 Too Many Requests` | Thường **không retry ngay** | Chờ `Retry-After`/quota reset, tránh khuếch đại |
| `502 Bad Gateway` trong một số trường hợp | Có thể | Lỗi thực sự tạm, request an toàn/idempotent |
| `504 Gateway Timeout` | Cẩn trọng | Upstream có thể đã xử lý, cần idempotency/đối soát |
| `408 Request Timeout` | Có thể theo hợp đồng | Request không chắc đã chưa thực hiện; xét operation |
| `500 Internal Server Error` | Không mặc định retry vô điều kiện | Có thể là bug ổn định, side effect không rõ |
| `400 Bad Request` | Không | Phải sửa cú pháp/input |
| `401 Unauthorized` | Không retry nguyên request | Xử lý authentication; tránh refresh token vô hạn |
| `403 Forbidden` | Không | Thiếu quyền; retry không cấp thêm quyền |
| `404 Not Found` | Thường không | Trừ eventual consistency đã công bố như poll job mới |
| `409 Conflict` | Tùy mã lỗi | Conflict state khác “operation in progress” |
| `412 Precondition Failed` | Không replay mù quáng | GET/đối soát rồi tạo request mới nếu thích hợp |
| `422 Unprocessable Content` | Không | Sửa dữ liệu hoặc điều kiện nghiệp vụ |
| DNS/TLS/chứng chỉ sai | Thường không retry vòng nhanh | Có thể là cấu hình lỗi bền vững |
| Kết nối bị ngắt sau khi gửi POST | **Outcome unknown** | Chỉ retry nếu có idempotency bảo đảm |

Đây là bảng gợi ý, **không phải luật bắt buộc của status code**. Nhiều API dùng Problem Details/mã lỗi ứng dụng để phân biệt lỗi tạm và lỗi nghiệp vụ. Client phải xem hợp đồng cụ thể, không parse câu thông báo tiếng Việt/Anh để quyết định.

## 10. Idempotency: điều kiện tiên quyết cho retry thao tác có side effect

Retry một GET read-only và retry một POST tạo thanh toán **không giống nhau**.

Giả sử request:

```http
POST /v1/payments HTTP/1.1
Content-Type: application/json
Idempotency-Key: pay-order-2048-attempt-1

{
  "orderId": "ord_2048",
  "amount": 250000,
  "currency": "VND"
}
```

Nếu server đã thu tiền nhưng response thất lạc, retry **với khóa mới** có thể tạo thanh toán mới nếu business rules và provider integration yếu. Một hợp đồng idempotency tốt yêu cầu:

- Client **giữ cùng `Idempotency-Key`** cho cùng logical operation khi retry.
- Server scope key theo client/tenant/operation và so sánh fingerprint request.
- Có cơ chế atomic claim để hai requests đồng thời không xử lý trùng.
- Business invariant vẫn chống trùng khi request đến bằng hai key khác nhau.
- Với provider ngoài, dùng operation ID ổn định, idempotency của provider và reconciliation.
- Không xem timeout là bằng chứng “chưa commit”.
- Không replay response nhạy cảm cho user đã mất quyền.

**Idempotency ở API không thay thế chống xử lý trùng trong nghiệp vụ.** Retry budget giúp giảm tải; idempotency/unique constraints giúp hạn chế tác động trùng. Hai nhóm biện pháp giải các rủi ro khác nhau.

### Nhận diện kết quả không chắc chắn

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant D as Database
    C->>A: POST payment + key K
    A->>D: Commit payment result
    D-->>A: Success
    A--xC: 201 Created (response mất)
    Note over C: Timeout không đồng nghĩa payment thất bại
    C->>A: GET operation status / retry cùng K
    A-->>C: Kết quả đã có; không thu lần hai
```

Nếu không có cách nhận diện operation và đối soát, việc retry POST có thể biến outage mạng thành **giao dịch lặp**.

## 11. Exponential backoff: giãn khoảng cách giữa các lần thử

Retry ngay lập tức thường gây thêm tải đúng lúc downstream đang quá tải. **Exponential backoff** tăng thời gian chờ theo số lần thất bại.

Một công thức quen thuộc:

\[
d_n=\min(d_{\max},d_{\mathrm{base}}\times 2^{n-1})
\]

Trong đó `n` là thứ tự **lần retry** (1 cho retry đầu), `d_base` là khoảng chờ gốc và `d_max` là trần.

Ví dụ `d_base = 100ms`, `d_max = 1.000ms`:

| Retry thứ | Backoff chưa jitter |
|---|---:|
| 1 | 100 ms |
| 2 | 200 ms |
| 3 | 400 ms |
| 4 | 800 ms |
| 5 | 1.000 ms (capped) |
| 6 | 1.000 ms (capped) |

Backoff giúp tránh vòng lặp retry dồn dập, nhưng **backoff cố định/deterministic vẫn có thể đồng bộ nhiều client**.

## 12. Jitter: tránh cả nghìn client tỉnh dậy cùng lúc

Giả sử gateway có hàng nghìn request thất bại cùng lúc. Nếu tất cả retry đúng sau 100 ms, 200 ms, 400 ms, các đợt traffic sẽ tạo thành “sóng” đồng bộ — thường gọi là **thundering herd**.

**Jitter** thêm yếu tố ngẫu nhiên vào thời gian chờ. Một cách phổ biến là **full jitter**:

\[
d_n^{\mathrm{full\ jitter}}
=
\operatorname{Uniform}(0,\min(d_{\max},d_{\mathrm{base}}\times 2^{n-1}))
\]

Ví dụ retry thứ ba với trần tạm 400 ms sẽ chờ **ngẫu nhiên từ 0 tới 400 ms**, thay vì mọi request cùng chờ đúng 400 ms.

### Các lựa chọn

| Chiến lược | Cách chờ | Đánh đổi |
|---|---|---|
| Không backoff | Retry ngay | Rủi ro retry storm lớn |
| Backoff cố định | Luôn 200 ms | Đơn giản nhưng dễ đồng bộ |
| Exponential không jitter | 100, 200, 400, 800 ms | Giãn tải nhưng vẫn đồng bộ |
| Full jitter | Ngẫu nhiên `[0, cap]` | Phân tán thời điểm retry; có thể chờ rất ngắn |
| Equal/decorrelated jitter | Biến thể ngẫu nhiên có độ phân tán khác | Hữu ích tùy workload; cần đo đạc |

Không có một biến thể tối ưu tuyệt đối cho mọi ứng dụng. Với lỗi tải, **exponential backoff có jitter** là điểm khởi đầu tốt hơn retry ngay lập tức.

### Jitter không thay retry budget

Ngay cả nếu 81 attempts được phân tán ngẫu nhiên, **tổng attempts vẫn có thể là 81**. Jitter giảm đồng bộ đỉnh tải, còn retry budget/ownership giảm **tổng tải bổ sung**.

## 13. Retry-After: tôn trọng tín hiệu từ server

Server có thể dùng `Retry-After` để thông báo khoảng thời gian nên đợi trước khi thử lại trong một số response, thường gặp `429` và `503`.

Ví dụ:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 30
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/rate-limited",
  "title": "Too many requests",
  "status": 429,
  "code": "RATE_LIMITED"
}
```

`Retry-After: 30` có nghĩa **đợi khoảng 30 giây** theo HTTP. Header cũng có thể chứa một **HTTP-date**, không chỉ số giây.

### Chính sách client

1. Đọc `Retry-After` và parse đúng hai kiểu hợp lệ (delta-seconds hoặc HTTP-date).
2. Giới hạn thời gian chờ theo **deadline của logical operation** và chính sách ứng dụng.
3. Nếu server yêu cầu chờ vượt deadline, **dừng/schedule công việc về sau**, không retry ngay để “cố kịp”.
4. Áp dụng jitter phù hợp **không làm vi phạm thời gian tối thiểu server yêu cầu**.
5. Nếu header thiếu hoặc sai, dùng backoff mặc định đã tài liệu hóa, không retry nóng.
6. Tôn trọng quota per-tenant/client và giới hạn concurrent retries.

**Không được coi `Retry-After` là bảo đảm request tiếp theo sẽ thành công**. Nó chỉ là tín hiệu thời gian; server có thể tiếp tục quá tải khi client thử lại.

### Retry-After và retry ở nhiều tầng

Nếu gateway nhận `503 Retry-After: 10` từ downstream, không nên tự retry ba lần trong 50 ms rồi mới chuyển `503` cho client; việc đó đi ngược tín hiệu đang quá tải. Có thể truyền thông tin phù hợp lên tầng sở hữu retry, hoặc quyết định fail fast theo budget.

## 14. Chính sách retry end-to-end cho một GET

Giả sử public API dùng:

```http
GET /v1/orders/ord_2048 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
```

Một hợp đồng retry minh họa:

| Thuộc tính | Giá trị ví dụ | Ý nghĩa |
|---|---|---|
| Method/action | GET đọc đơn | Safe theo ngữ nghĩa HTTP |
| Chủ sở hữu retry | API client | Gateway/downstream SDK không lồng retry mặc định |
| Tổng attempts | 3 | Một lần đầu, tối đa hai retries |
| Total deadline | 2 giây | Không dùng hết attempts nếu deadline không đủ |
| Per-attempt timeout | Tối đa 600 ms | Còn phải xét deadline còn lại |
| Backoff | Exponential + full jitter | Giãn attempts |
| Lỗi retry | Lỗi kết nối tạm, `502/503/504` theo policy | Không retry các lỗi nghiệp vụ cố định |
| `429` | Theo `Retry-After` và quota | Không gửi lại ngay |
| Khi hết ngân sách | Trả lỗi theo hợp đồng/UI | Không tạo vòng retry mới tại tầng khác |

**GET có thể idempotent nhưng vẫn rất đắt** nếu truy vấn count, join hoặc search phức tạp. Vì vậy “GET là safe” không có nghĩa cứ retry vô hạn.

## 15. Ví dụ TypeScript: backoff, jitter, deadline và attempt cap

Đoạn mã dưới là **mẫu minh họa client-side**, không phải một retry SDK production đầy đủ. Nó thể hiện bốn ràng buộc: tối đa attempts, deadline chung, lựa chọn status có thể retry và delay có jitter.

```typescript
type RetryPolicy = {
  maxAttempts: number;       // Bao gồm attempt đầu.
  totalDeadlineMs: number;
  perAttemptTimeoutMs: number;
  baseDelayMs: number;
  maxDelayMs: number;
};

function fullJitterDelay(
  retryNumber: number,
  baseMs: number,
  capMs: number
): number {
  const exponentialCap = Math.min(
    capMs,
    baseMs * Math.pow(2, retryNumber - 1)
  );
  return Math.floor(Math.random() * exponentialCap);
}

// Dùng chỉ cho các logical operations mà retry an toàn.
// Không tự áp dụng cho POST thanh toán thiếu idempotency.
async function fetchReadOnlyWithRetry(
  url: string,
  headers: HeadersInit,
  policy: RetryPolicy
): Promise<Response> {
  const deadline = performance.now() + policy.totalDeadlineMs;
  let lastError: unknown;

  for (let attempt = 1; attempt <= policy.maxAttempts; attempt++) {
    const remaining = deadline - performance.now();
    if (remaining <= 0) break;

    const attemptTimeout = Math.min(
      policy.perAttemptTimeoutMs, remaining
    );
    const controller = new AbortController();
    const timer = setTimeout(
      () => controller.abort(), attemptTimeout
    );

    try {
      const response = await fetch(url, {
        method: "GET",
        headers,
        signal: controller.signal
      });

      clearTimeout(timer);
      if (response.ok) return response;

      // Trả những lỗi không retry về caller để xử lý riêng.
      if (![502, 503, 504].includes(response.status)) {
        return response;
      }

      lastError = new Error("Transient upstream HTTP error");
      // Đọc/consume body nếu cần theo runtime để giải phóng connection.
      await response.body?.cancel();
    } catch (error) {
      clearTimeout(timer);
      lastError = error;
      // Cần phân loại network error/abort ở production.
    }

    if (attempt === policy.maxAttempts) break;

    const retryNumber = attempt;
    const delay = fullJitterDelay(
      retryNumber, policy.baseDelayMs, policy.maxDelayMs
    );
    const remainingAfterAttempt = deadline - performance.now();

    // Bỏ retry khi không còn thời gian hữu ích.
    if (remainingAfterAttempt <= delay + 50) break;

    await new Promise<void>(resolve => setTimeout(resolve, delay));
  }

  throw lastError ?? new Error("Operation deadline exceeded");
}
```

**Giới hạn của ví dụ:** chưa phân biệt đầy đủ lỗi DNS/TLS/certificate với lỗi tạm; chưa xử lý `Retry-After`, per-service retry token budget, external cancellation từ caller, circuit breaker và tracing. Nó cũng không nên dùng nguyên xi cho response streaming, các request có body không replayable, hoặc method có side effect.

Trong triển khai thật cần thêm:

- Hủy delay/attempt khi caller cancel; nếu `fetch` bị abort do user chủ động, **không tự retry**.
- Dùng clock monotonic cho deadline nội bộ; cân nhắc clock/timezone khi parse `Retry-After` dạng HTTP-date.
- Không retry lỗi auth/permission, validation hoặc business conflict.
- Hạn chế memory/size khi clone request/response.
- Ghi attempts và retry reasons vào telemetry.
- Với `429`, chờ đúng thời gian/thực thi quota, không đẩy vòng retry như `503`.
- Cấm SDK khác tự lồng retry bên dưới hàm này, hoặc cấp shared budget thật.

## 16. Retry-After, deadline và ứng dụng nền

Có trường hợp server trả:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 120
```

nhưng frontend chỉ còn 800 ms để hiển thị kết quả. Retry sau 120 giây **không thể nằm trong request đang mở**. Hai lựa chọn:

- **Trả trạng thái lỗi tạm** và cho người dùng thử lại sau, không giữ hàng trăm kết nối đang chờ.
- **Chuyển thành job/background workflow** nếu nghiệp vụ cho phép, lưu operation ID và lịch thực hiện lại phù hợp. Đây là **hợp đồng async mới**, cần quyền, retention, idempotency và trạng thái theo dõi.

Đừng biến timer trong browser không còn mở hoặc HTTP connection kéo dài thành cơ chế bảo đảm công việc quan trọng được hoàn tất. Nếu cần retry sau nhiều phút/giờ, dùng scheduler/queue bền vững với deadline và business deduplication.

## 17. Gateway và service mesh: retry có thể xảy ra ngoài code ứng dụng

Một nhóm phát triển có thể viết order service “không retry”, nhưng hệ thống vẫn nhân requests bởi:

- API gateway cấu hình retry `5xx`.
- Reverse proxy retry kết nối tới upstream instance.
- Service mesh có policy retry theo route.
- HTTP client/SDK tự bật retry mặc định.
- Database driver tự retry một số lỗi.
- Client app cũng retry theo UI.

**Lỗi là không nhìn thấy các tầng này như một chuỗi duy nhất.**

### Bản kiểm kê trước khi bật policy

| Thành phần | Câu hỏi cần kiểm tra |
|---|---|
| Mobile/web | Có retry ẩn trong SDK/interceptor không? |
| CDN/edge | Có retry request origin khi 502/503 không? |
| Gateway | Retry cho method nào, status nào, số attempts bao nhiêu? |
| Service mesh | Có retry route và retry budget riêng không? |
| Application HTTP client | Có auto retry connection reset/timeout không? |
| Database driver | Có retry statement/transaction và khi nào? |
| Queue | Redelivery sau lease/ACK timeout ra sao? |
| Webhook provider | Provider có retry với lịch nào và đến bao giờ? |

Không nên cho gateway retry **mọi POST** chỉ vì upstream trả `503`: một POST có thể đã đến service và thực hiện side effect trước khi response thất bại. Nếu chỉ cho retry lỗi **trước khi request được gửi tới upstream**, vẫn cần hiểu chính xác bảo đảm của proxy và giao thức truyền tải. Đừng suy ra bảo đảm đó từ tên một tùy chọn cấu hình.

### Chỉ có một nguồn cấu hình policy?

Một tổ chức có thể quản lý retry policy tập trung ở thư viện/service mesh và cung cấp ngoại lệ cho từng endpoint. Quan trọng là **chủ sở hữu retry và ngân sách tổng được document/test**, không phải mọi service bắt buộc dùng cùng một công cụ.

## 18. Retry budget theo lưu lượng toàn service

Giới hạn ba attempts mỗi request vẫn không đủ khi hàng nghìn người dùng cùng gặp lỗi. Một cách bổ sung là **rate budget cho retry attempts**.

Ví dụ trong một cửa sổ:

```text
Original requests: 1.000
Allowed extra retries: tối đa 100
Total admitted attempts: tối đa 1.100
```

Bộ kiểm soát có thể dùng token bucket riêng cho retry. Khi hết token, request mới **không tạo thêm retries**, dù per-operation budget còn. Lúc đó fail fast hoặc trả kết quả/định hướng theo hợp đồng.

### Token bucket cho retry — mô hình

- **Original attempts** chịu rate/concurrency budget gốc.
- **Retry attempts** phải lấy thêm token từ retry budget.
- Nếu retry token không còn, **bỏ retry**; không lấy vô hạn từ pool request mới.
- Token refill dựa vào chính sách đã chọn và tình trạng service, tránh tạo tỷ lệ retry vô hạn lúc lưu lượng gốc giảm.
- Có thể phân vùng theo tenant, caller hoặc downstream để tránh noisy neighbor.

Đây là policy nâng cao; không phải mọi hệ thống đều cần một dịch vụ điều phối token tập trung. Nhưng khi hệ thống đa tầng và nhiều nhóm độc lập, ngân sách chung giúp ngăn việc mỗi SDK tự coi “3 lần là ít”.

## 19. Circuit breaker: ngừng gọi thành phần đang lỗi nặng

**Circuit breaker** là cơ chế chuyển từ gọi bình thường sang **fail fast** khi downstream có dấu hiệu lỗi cao, để hạn chế số lời gọi vô ích vào thành phần đang suy giảm.

Một state machine minh họa:

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Lỗi/timeout vượt ngưỡng theo policy
    OPEN --> HALF_OPEN: Hết khoảng chờ
    HALF_OPEN --> CLOSED: Probe thành công đủ điều kiện
    HALF_OPEN --> OPEN: Probe lỗi
```

- **CLOSED:** cho phép request và đo lỗi/latency.
- **OPEN:** từ chối nhanh hoặc fallback phù hợp; không liên tục gửi attempts mới.
- **HALF_OPEN:** cho **một số probe có kiểm soát** để thử phục hồi.

### Những giới hạn cần nhớ

- Circuit breaker **không thay thế authentication, authorization hay idempotency**.
- Nó không tự bảo vệ DB khi traffic trực tiếp vẫn quá lớn ở những đường khác.
- Nếu tất cả client cùng mở lại đúng một thời điểm, các probe vẫn có thể gây spike; cần jitter/admission control.
- Không coi mọi lỗi `4xx` do caller gửi sai là tín hiệu downstream hỏng.
- Dùng fallback chỉ khi **đúng ngữ nghĩa**: trả dữ liệu cache cũ khi API có hợp đồng chấp nhận stale, không trả “đã thanh toán” giả khi PSP không xác nhận.

**Circuit breaker và retry kết hợp đúng thứ tự:** trước khi retry, kiểm tra circuit còn cho phép gọi và còn ngân sách. Nếu circuit OPEN, retry ngay là vô nghĩa.

## 20. Load shedding, backpressure và bulkhead

Khi downstream hết capacity, chỉ chờ lâu hơn và retry không giải quyết được. **Load shedding** chủ động từ chối một phần request để bảo vệ khả năng xử lý phần còn lại.

### Ba cơ chế

| Cơ chế | Mục đích | Ví dụ |
|---|---|---|
| **Load shedding** | Từ chối nhanh khi quá tải | `503` trước khi chiếm DB connection |
| **Backpressure** | Cho upstream biết không gửi nhanh hơn mức downstream chịu được | Giới hạn queue/concurrency, phản hồi `429/503` hoặc protocol flow control |
| **Bulkhead** | Cô lập tài nguyên để một nhóm công việc không làm nghẽn toàn hệ thống | Pool riêng cho read/report so với checkout |

Ví dụ, endpoint tạo đơn có SLO cao có thể sử dụng resource pool riêng với báo cáo thống kê đắt. Khi báo cáo quá tải, service từ chối hoặc đưa vào job thay vì làm nghẽn luồng checkout.

### Admission control trước khi thực thi

```mermaid
flowchart TD
  A["Request tới API"] --> B{"Quota / concurrent slot còn?"}
  B -->|Không| C["429 hoặc 503 theo nguyên nhân"]
  B -->|Có| D{"Deadline đủ và circuit cho phép?"}
  D -->|Không| E["Fail fast / fallback đúng contract"]
  D -->|Có| F["Gửi downstream trong budget"]
  F --> G{"Thành công?"}
  G -->|Có| H["Trả kết quả"]
  G -->|Không| I{"Lỗi retryable, idempotent,<br/>còn retry token và thời gian?"}
  I -->|Có| J["Backoff + jitter rồi thử lại"]
  J --> D
  I -->|Không| K["Trả lỗi / đối soát theo contract"]
```

Cần chọn status dựa vào nguyên nhân: `429` thường gắn **quota/rate limit của caller**, `503` thường nói **service tạm không sẵn sàng**. Không dùng một mã duy nhất để khiến client hiểu sai và retry mãi.

## 21. Hedged requests: không coi gửi dự phòng là retry miễn phí

**Hedging** gửi một attempt dự phòng khi attempt đầu chậm, có thể giảm tail latency đối với một số **read-only** workload, nhưng nó làm **tăng tải ngay khi attempt đầu chưa thất bại**.

Ví dụ:

```text
GET request A bắt đầu lúc t=0
Sau 150 ms chưa phản hồi -> gửi GET request B
Nhận response B ở 200 ms -> hủy attempt A khi có thể
```

Nếu backend đang quá tải, hàng nghìn hedges có thể làm tình trạng **tệ hơn**, tương tự retry amplification.

### Chỉ dùng khi đáp ứng điều kiện

- Operation **an toàn/idempotent** và replay không gây side effect ngoài.
- Có **hedge budget** và tỷ lệ hedge rất thấp, có kiểm soát.
- Chỉ hedge với latency bất thường và downstream còn capacity.
- Hủy attempt thua khi có thể; theo dõi công việc không hủy được.
- Không hedge POST payment hoặc transaction có side effect trừ khi có thiết kế đặc biệt chứng minh an toàn.
- Hedged attempts phải tính vào **tổng ngân sách nỗ lực**, không tính là lưu lượng miễn phí.

Kỹ thuật tối ưu tail latency không thay thế capacity planning và SLO.

## 22. Retry trong queue, scheduler và webhook: nhân tải theo thời gian

Trong kiến trúc bất đồng bộ, retry amplification không chỉ ở HTTP mà còn ở **message redelivery**.

Giả sử:

```text
Order service -> broker -> worker -> email provider
```

Khi email provider tạm lỗi:

- Worker tự retry 5 lần trong vòng một giây.
- Broker không nhận ACK nên redeliver message.
- Scheduler quét job failed và enqueue lần nữa.
- Nhà cung cấp webhook đồng thời gửi callback trùng.

Nếu ba cơ chế độc lập, số calls tới provider có thể tăng rất nhanh dù chỉ có **một event nghiệp vụ**.

### Chính sách queue nên trả lời

1. **Ai sở hữu retry?** Worker nội bộ, broker redelivery hay scheduler?
2. **Một message có bao nhiêu attempts tối đa?** Có truyền attempt count khi redelivery không?
3. **Backoff delay** nằm ở broker/scheduler hay worker? Tránh cả hai cùng lặp.
4. **Dead-letter queue (DLQ)** khi nào? Có triage/replay thủ công không?
5. **Message có hết hạn nghiệp vụ không?** Không gửi email nhắc thanh toán sau khi đơn đã hủy.
6. **Consumer có idempotent không?** Event ID/inbox/business operation ID để chống side effect lặp.
7. **Poison message** có bị retry mãi dù schema sai không?
8. **Tải xử lý lại** có quota riêng để không cướp worker của message mới không?

### Ví dụ chính sách bất đồng bộ

```text
Message: send-order-confirmation / eventId evt_2048
Retry owner: scheduler/queue
Max deliveries: 5
Delays: 30s, 2m, 10m, 30m (jitter theo policy)
On permanent validation error: DLQ ngay
On success: ACK sau khi durable effect/outcome được ghi nhận
Consumer dedupe: (provider, eventId) + business email operation ID
```

Chính sách này chỉ để học. Với email, không phải lúc nào external provider cung cấp idempotency đầy đủ; nếu API timeout sau khi provider đã nhận email, hệ thống cần chấp nhận/giảm khả năng gửi trùng bằng operation tracking và đối soát thích hợp.

### Khi nào DLQ có ích?

Một message gây lỗi không thể sửa bằng retry, ví dụ thiếu trường bắt buộc, không nên được gửi lại hàng nghìn lần. Đưa vào DLQ để điều tra, alert và xử lý dữ liệu, thay vì đẩy nó qua một chu trình backoff vô hạn.

## 23. Retry nhiều tầng và các trạng thái không chắc chắn

Một trong những sai lầm nguy hiểm nhất là xem **“không nhận được 2xx” = “server chưa làm gì”**.

Một POST có thể:

1. Chưa tới server.
2. Tới server nhưng bị từ chối trước side effect.
3. Tới server và đang xử lý.
4. Đã commit nhưng response mất.
5. Đã gửi lệnh tới PSP, chưa rõ PSP có commit không.

Những trường hợp này **trông giống nhau từ timeout phía client**, nhưng chính sách retry an toàn hoàn toàn khác.

### Bảng quyết định

| Quan sát | Có biết business effect chưa xảy ra? | Hướng xử lý |
|---|---|---|
| Lỗi parse input trước handler, API trả 400 | Thường biết request bị từ chối | Sửa request |
| Precondition `If-Match` không khớp, trả 412 | Có bằng chứng không chấp nhận thay đổi đó | GET/đối soát |
| Client timeout sau khi đã gửi body | **Không biết** | Idempotency key + status lookup |
| Gateway 504 vì upstream chậm | **Không biết chắc** | Tránh POST retry mù quáng |
| PSP callback cho biết success | Có bằng chứng side effect ngoài đã xảy ra | Ghi nhận/đối soát một lần |
| Broker redelivery sau worker crash | Có thể worker đã commit | Inbox/unique business ID |

**Nguyên tắc:** khi outcome chưa xác định, cần một trạng thái `UNKNOWN/IN_PROGRESS` và đường đối soát; retry không phải cách thay thế trạng thái chắc chắn.

## 24. Retry theo tầng và quyền riêng tư/bảo mật

Tự động retry không được bypass các chính sách khác:

- **Authentication:** token có thể hết hạn sau lần đầu; refresh theo policy, không gửi credential cũ vô hạn.
- **Authorization:** quyền trên resource có thể bị thu hồi; retry/replay phải kiểm tra lại quyền phù hợp.
- **Tenant isolation:** idempotency key và operation status phải scope theo tenant/client.
- **Dữ liệu cá nhân:** không log raw body, token, user ID hoặc transaction ID thành metric label.
- **Rate limiting:** retries vẫn tiêu thụ quota/tài nguyên; không tạo lỗ hổng bằng `X-Retry-Attempt` do client tự đặt.
- **Anti-abuse:** kẻ tấn công có thể cố tạo hàng triệu request buộc server retry downstream.
- **Circuit/health metadata:** không tiết lộ chi tiết nội bộ cluster/DB plan nếu không cần.
- **Audit:** cần truy vết attempts và effect nghiệp vụ, nhưng không nhân bản ledger hay audit business event như thể giao dịch mới.

Một client phi trình duyệt có thể tự gửi `Retry-After` giả trong request hoặc sửa metadata retry nội bộ; server phải quyết định policy từ **nguồn tin cậy**. `Retry-After` thông thường là **response header** từ server, không phải bằng chứng quyền của caller.

## 25. Quan sát amplification: đo ở đâu?

Nếu chỉ đo p95 latency của API gốc, có thể không thấy toàn bộ lượng work đã tạo xuống DB hoặc broker. Một bộ chỉ số quan sát hữu ích:

| Metric / field | Ý nghĩa |
|---|---|
| `root_requests_total` | Số logical entry requests, phân biệt attempts khi có thể |
| `downstream_attempts_total` | Tổng số attempts tới dependency |
| `retry_attempts_total` | Attempts bổ sung do retry |
| `retry_budget_exhausted_total` | Số operation bị cắt retry vì hết budget |
| `retry_reason_total` | Lý do retry (status class, connection reset, timeout...) |
| `retry_delay_ms` | Phân phối backoff thực tế |
| `retry_after_observed_total` | Số lần nhận Retry-After |
| `deadline_exceeded_total` | Số operation vượt deadline |
| `cancelled_downstream_total` | Công việc downstream được hủy |
| `circuit_open_total` | Lần circuit mở/fail-fast |
| `load_shed_total` | Request bị từ chối có chủ đích vì capacity |
| `queue_retry_age_seconds` | Tuổi message đang retry |
| `dlq_messages_total` | Message đi vào dead-letter |
| `business_effects_committed_total` | Số hiệu ứng nghiệp vụ thực |
| `ambiguous_outcomes_total` | Số operation chưa xác định kết quả |
| `dependency_pool_wait_ms` | Thời gian chờ connection/worker |
| `downstream_p95_p99_ms` | Độ trễ dependency ở đuôi phân phối |

Đây là **tên metric đề xuất**, không phải tiêu chuẩn bắt buộc. Với trace, nên thể hiện **root request ID, attempt number, hop, deadline còn lại và lý do retry** qua metadata được tin cậy.

### Tính hệ số amplification

Nếu trong một cửa sổ có 1.000 root operations và 2.600 attempts tới một dependency, có thể mô tả:

\[
\text{Amplification factor}
=\frac{2600}{1000}=2.6
\]

Phép đo này chỉ có ý nghĩa khi ta định nghĩa **mẫu số là loại request gốc nào** và **tử số là attempts tới dependency nào**. Một operation bình thường có fan-out 3 calls dù không retry thì hệ số cũng trên 1; khi đó cần baseline riêng hoặc đếm `retry_attempts` để tránh nhầm fan-out tự nhiên với amplification do retry.

**Không dùng raw URL, requestId, orderId, Idempotency-Key hay nội dung lỗi làm metric labels** vì cardinality và nguy cơ lộ dữ liệu. Log/trace có truy cập hạn chế mới chứa correlation IDs cần thiết.

## 26. Alert và SLO: phát hiện retry storm trước khi downstream sụp

Các dấu hiệu sớm:

- Retry attempts tăng mạnh dù root traffic không tăng.
- p99 latency và timeout tăng đồng thời ở nhiều hop.
- Connection pool chờ dài, queue depth tăng.
- Nhiều `429/503` được trả nhưng caller vẫn gửi lại tức thì.
- Circuit breaker của nhiều instance OPEN cùng lúc.
- In-progress operations tăng, reconciliation backlog không giảm.
- Tỷ lệ traffic của cùng một caller/tenant vượt xa mức bình thường.
- Số business effects đứng yên trong khi HTTP requests tăng.

### Một bộ cảnh báo kết hợp

Thay vì alert mỗi `503`, có thể điều kiện hóa:

```text
Nếu:
  downstream_attempts / root_operations tăng mạnh
  VÀ downstream p99 latency xấu
  VÀ resource utilization/pool wait cao
thì:
  cảnh báo nguy cơ retry amplification
  và kích hoạt/runbook giảm retry, giảm concurrency, load shedding
```

Đây là khung phân tích, không phải câu query có thể copy vào Prometheus. Cần phân biệt do fan-out bình thường, traffic hợp lệ tăng và do retry.

### Mục tiêu của reliability

**Tối ưu tỷ lệ thao tác nghiệp vụ hoàn thành đúng trong SLO, không tối đa số attempts.** Một retry có thể tăng success rate khi lỗi ngẫu nhiên; retry không có kiểm soát có thể làm giảm success rate của toàn hệ thống.

## 27. Kịch bản vận hành khi đã xảy ra retry storm

Giả sử inventory DB quá tải; order service timeout hàng loạt, gateway và client đồng thời retry.

### Ưu tiên xử lý

1. **Xác định dependency đang nghẽn**: DB connections, CPU, lock contention, network, queue.
2. **Chặn khuếch đại ngay**: giảm/tắt retry ở tầng dư, cắt retry không idempotent, giảm max attempts hoặc retry token budget.
3. **Load shed/fail fast**: trả `503`/`429` phù hợp thay vì giữ request đến timeout.
4. **Giới hạn concurrency**: bảo vệ DB khỏi hàng nghìn attempts song song.
5. **Tôn trọng Retry-After** và truyền tín hiệu lên caller thực sự sở hữu retry.
6. **Giám sát effects không chắc chắn**: đừng replay payments/orders mù quáng khi response bị mất.
7. **Phục hồi có kiểm soát**: half-open probes, jitter, tăng capacity/load dần.
8. **Đối soát nghiệp vụ** sau khi hệ thống ổn định: thanh toán, đơn, message trùng, DLQ.
9. **Postmortem**: liệt kê retry loops ẩn ở client/gateway/SDK/worker và cập nhật contract/chaos tests.

Trong tình huống thực tế, một số hành động thay đổi cấu hình có thể cần quy trình phê duyệt vận hành riêng. Mục tiêu ở đây là nguyên tắc: **giảm áp lực lên bottleneck trước**, không chỉ tiếp tục tăng số lần thử để “cố cứu” từng request.

## 28. Cấu hình minh họa: so sánh trước và sau

### Trước: các tầng retry độc lập

```yaml
# Pseudoconfig minh họa; không phải format của một gateway cụ thể.
client:
  maxAttempts: 3
  delay: 0ms
gateway:
  maxAttempts: 3
  retryStatuses: [500, 502, 503, 504]
orderServiceHttpClient:
  maxAttempts: 3
  retryOnTimeout: true
inventoryDbClient:
  maxAttempts: 3
  retryOnAnyDatabaseError: true
```

Các vấn đề:

- Cận trên tới DB là `3 × 3 × 3 × 3 = 81` attempts.
- Retry ngay, không jitter, dễ tạo thundering herd.
- `500` có thể là bug bền vững, không phải lỗi tạm.
- Retry bất kỳ DB error có thể lặp transaction đã commit nhưng response bị mất.
- Không có global deadline, quota, idempotency hay cơ chế nhìn thấy attempts bên dưới.

### Sau: policy có chủ sở hữu và ngân sách

```yaml
# Pseudoconfig thể hiện ý tưởng, không phải lệnh cấu hình production.
publicOrderRead:
  retryOwner: client
  maxTotalAttempts: 3
  totalDeadlineMs: 2000
  retryOn: [transientConnectionFailure, 502, 503, 504]
  backoff:
    strategy: exponentialFullJitter
    baseMs: 100
    capMs: 500
  honorRetryAfter: true

gatewayToOrderService:
  automaticRetries: disabled

orderToInventory:
  automaticRetries: disabled
  timeoutUsesRemainingDeadline: true

inventoryToDatabase:
  automaticStatementRetries: disabledByDefault
  transactionRetry:
    onlyKnownSafeSerializationFailures: true
    budgetDerivedFromRoot: true

dependencyProtection:
  maxInFlight: 100
  circuitBreaker: enabled
  rejectWhenOverloaded: true
  retryTokenBudget: enabled
```

Đây **không phải khẳng định mọi retry phải ở client**: một hệ thống khác có thể chọn gateway hoặc service. Điều quan trọng là **mọi loop và failure mode được thiết kế thành một chính sách chung**, có budget, deadline và khả năng chứng minh an toàn với side effects.

### Kiểm tra tác động dự kiến

Với ví dụ, khi gateway/order client không retry độc lập, số attempts cực đại theo một đường gọi đơn giản có thể giảm rõ rệt. Nhưng **chi phí thực vẫn cần đo**, bởi một attempt có thể tạo nhiều truy vấn, cache miss hoặc fan-out. Không đánh đồng “tổng attempts” với “số SQL queries” khi báo cáo.

## 29. Kiểm thử contract và fault injection

Một test “khi server trả 503 lần đầu thì client thành công ở lần thứ hai” là cần nhưng **chưa đủ**. Phải kiểm tra rằng retry không làm quá tải hoặc làm lặp nghiệp vụ.

### Ma trận kiểm thử

| Test | Kỳ vọng |
|---|---|
| `GET` lỗi kết nối một lần rồi thành công | Chỉ owner retry, hoàn thành trong budget |
| `GET` trả `400` | Không retry, trả lỗi validation |
| `GET` trả `401`/`403` | Không retry nguyên request |
| `GET` trả `503 Retry-After: 5`, deadline còn 1 giây | Không retry trong request hiện hành |
| `GET` trả `429 Retry-After: 30` | Không retry nóng; tuân thủ quota |
| Downstream luôn `503` | Tổng attempts không vượt trần |
| Bốn tầng đều được cấu hình retry test | Test phát hiện/cảnh báo amplification không mong muốn |
| 10.000 clients cùng lỗi | Jitter phân tán attempt time; retry budget giới hạn tổng |
| Gateway timeout nhưng upstream vẫn xử lý | Không tự suy ra operation thất bại |
| POST payment response mất sau commit | Retry cùng key/đối soát, không thu tiền lần hai |
| POST không có idempotency contract | Gateway không tự retry side-effecting request |
| Circuit OPEN | Không tiếp tục gửi attempts vô ích |
| Circuit HALF_OPEN | Số probe được giới hạn, không thundering herd |
| Connection pool đầy | Admission control từ chối nhanh, không chiếm thêm vô hạn |
| Client disconnect | Cancellation downstream best effort |
| Queue worker crash trước ACK | Redelivery idempotent, không tạo effect trùng |
| Webhook provider retry hàng loạt | Backoff/quotas; inbox dedupe |
| Poison message validation lỗi | DLQ/đánh dấu lỗi dứt điểm, không retry vô hạn |
| Tenant A phát retry storm | Tenant B vẫn có capacity theo isolation policy |
| `Retry-After` dạng HTTP-date | Parse hợp lệ, không retry trước thời điểm |
| Retry budget propagated từ caller không tin cậy | Server chuẩn hóa, không cho tăng attempts |
| Cache hit và field expansion | Đo attempts phân biệt cache/fan-out với retry |
| Lỗi lúc shutdown/restart instance | Không tạo công việc mồ côi quá deadline |

### Fault injection có chủ đích

Trong môi trường kiểm thử, chèn lỗi tại các vị trí:

1. Trước khi gateway chọn upstream.
2. Sau khi gateway gửi request nhưng trước khi nhận headers.
3. Sau khi order service ghi DB nhưng trước khi trả response.
4. Trong kết nối order → inventory.
5. Khi database đã commit nhưng client bị reset.
6. Khi circuit chuyển CLOSED → OPEN.
7. Khi queue đã commit effect nhưng ACK bị mất.
8. Khi 1.000 requests gốc tới cùng lúc và downstream giảm capacity.

Mỗi bài test phải đo **số attempts ở từng tầng**, **thời gian còn lại**, **số business effects** và **tải downstream**, không chỉ assertion status cuối.

## 30. Anti-patterns và cách sửa

| Anti-pattern | Vì sao nguy hiểm | Cách sửa |
|---|---|---|
| “Mỗi tầng retry ba lần cho chắc” | Attempts nhân theo cấp số nhân | Chủ sở hữu retry + shared budget |
| Retry ngay khi gặp lỗi | Tạo tải đồng bộ và retry storm | Exponential backoff + jitter |
| Retry mọi `5xx` | Có lỗi bug/side effect đã xảy ra | Phân loại lỗi và idempotency |
| Retry `429` ngay | Không tuân quota, càng tăng 429 | Retry-After và rate budget |
| Mỗi hop reset timeout | Công việc vẫn chạy sau khi caller bỏ cuộc | End-to-end deadline |
| Bỏ qua cancellation | Orphaned downstream work | Propagate cancellation best effort |
| Retry POST với key mới | Có thể tạo hai hiệu ứng nghiệp vụ | Giữ logical key + business dedupe |
| Cache response lỗi nhưng không rõ outcome | Sai trạng thái nghiệp vụ | In-progress/UNKNOWN + reconciliation |
| SDK có auto retry ẩn | Thêm một vòng không được tính | Inventory/disable/configure SDK |
| Circuit OPEN nhưng SDK vẫn retry | Đốt attempts khi không có capacity | Fail fast, budget, half-open probes |
| Hedging không tính ngân sách | Nhân tải trước cả khi lỗi | Hedge budget và điều kiện chặt |
| Queue và scheduler cùng retry | Redelivery nhân số lời gọi | Một retry owner cho background job |
| Poison message retry vô hạn | Lãng phí worker và tắc queue | Giới hạn attempts + DLQ |
| `503` không có định hướng | Client đoán và retry nóng | Status/code/Retry-After theo contract |
| Tăng timeout để “hết lỗi” | Hàng đợi/connection giữ lâu hơn | Đo bottleneck, giới hạn tải và deadline |
| Dùng body message “thử lại sau” | Client parse ngôn ngữ không ổn định | Status, Retry-After, error code |
| Đo request count thay vì effect | Nhầm retries với nghiệp vụ | Metric phân lớp request/attempt/effect |
| Không test concurrency | Race chỉ xuất hiện khi tải cao | Multi-instance/fault-injection tests |

## 31. Bài tập tình huống

Giả sử một hệ thống có client → gateway → order service → inventory service → database; các API sử dụng HTTP, một số action có side effect. Trong phần này, mọi con số cấu hình đều là ví dụ.

**Câu 1.** Bốn tầng đều cho tối đa 3 attempts. Cận trên attempts tới DB từ một root operation là bao nhiêu? Vì sao không đơn giản là `3 + 3 + 3 + 3`?

**Câu 2.** Có 200 user operations. Trong trường hợp xấu nhất giống câu 1, có bao nhiêu attempts vào tầng sâu nhất? Con số này có đồng nghĩa số transaction commit không?

**Câu 3.** Gateway và order service cùng retry `503` ba lần. Nếu chỉ được giữ một retry owner cho GET inventory, nên chọn dựa trên tiêu chí nào?

**Câu 4.** API trả `429 Retry-After: 30`, nhưng client chỉ có deadline 2 giây. Client nên làm gì?

**Câu 5.** Tại sao fixed backoff `100, 200, 400ms` vẫn có thể tạo thundering herd khi hàng nghìn client cùng lỗi?

**Câu 6.** POST thanh toán đã commit nhưng response bị mất. Client gửi lại POST với idempotency key mới. Rủi ro gì? Cách giảm rủi ro?

**Câu 7.** HTTP SDK tự retry 3 attempts bên trong, service wrapper cũng retry 3 attempts. Vì sao code wrapper nhìn “chỉ ba lần” nhưng downstream có thể nhận chín?

**Câu 8.** Gateway trả `504` sau timeout; có chắc order service chưa tạo đơn không?

**Câu 9.** Request gốc đã hết deadline, inventory service vẫn đang query DB. Ngoài tránh retry, hệ thống nên làm gì để giảm tải?

**Câu 10.** Một GET có filter search rất nặng nhưng vẫn idempotent. Có nên retry liên tục chỉ vì GET là safe?

**Câu 11.** Circuit breaker đang OPEN. Một SDK vẫn lập tức retry ba lần vì không nhận response thành công. Thiết kế sai ở đâu?

**Câu 12.** Broker giao lại một message sau worker crash. Worker đã gửi email trước khi crash nhưng chưa ACK. Cần những biện pháp nào?

**Câu 13.** Đội vận hành thấy HTTP requests tăng gấp ba, nhưng business effects không tăng. Có những giả thuyết nào cần kiểm tra?

**Câu 14.** Một request có 2 attempts từ client, 3 từ gateway và 2 từ service. Cận trên attempts tại service downstream là bao nhiêu?

**Câu 15.** Một client nhận `503 Retry-After` dạng HTTP-date. Có nên chỉ dùng `parseInt` của header để chọn thời gian chờ?

**Câu 16.** Client gửi header `X-Retry-Budget: 10000` nhằm yêu cầu service retry rất nhiều. Service có nên tin?

**Câu 17.** Tại sao tăng timeout từ 2 giây lên 30 giây có thể làm sự cố DB chậm nghiêm trọng hơn?

**Câu 18.** Hai tầng cùng retry một event thất bại: worker retry ngay năm lần, broker redeliver ba lần, scheduler lại enqueue hai lần. Nếu mỗi vòng lồng nhau đầy đủ, cận trên worker attempts có thể là bao nhiêu? Làm sao thiết kế lại?

**Câu 19.** Lỗi `400 INVALID_FILTER` xảy ra liên tục và client đang retry có backoff rất đẹp. Có nên giữ retry không?

**Câu 20.** Với 1.000 root operations và 2.500 downstream attempts, hệ số attempts/root là bao nhiêu? Vì sao cần cẩn thận khi gọi đây là retry amplification?

### Đáp án gợi ý

1. **`3^4 = 81` attempts** theo mô hình lồng nhau. Các attempts **nhân** vì mỗi attempt tầng trên có thể kích hoạt đủ attempts tầng dưới.
2. **`200 × 81 = 16.200` downstream attempts** là cận trên mô hình; **không** đồng nghĩa 16.200 transaction commit hoặc business effects.
3. Chọn tầng **hiểu ngữ nghĩa thao tác, deadline, idempotency, nguồn lỗi và capacity của downstream**. Tắt/giới hạn loop trùng ở tầng kia hoặc dùng shared budget.
4. **Không retry trong deadline hiện tại**. Trả lỗi/hiển thị hướng dẫn, hoặc đưa vào job nền nếu hợp đồng và nghiệp vụ cho phép.
5. Vì mọi client dùng lịch chờ giống nhau và bắt đầu cùng lúc, attempts lại dồn theo từng đợt. **Jitter** giúp phân tán thời điểm.
6. Có thể **thu tiền hai lần**. Retry cùng key, business uniqueness, provider key ổn định và đối soát outcome unknown.
7. Mỗi attempt wrapper tạo tối đa ba SDK attempts, nên `3 × 3 = 9`. Cần kiểm kê retry ẩn.
8. **Không chắc.** Timeout có thể xảy ra sau commit. Dùng operation ID/idempotency/GET status để đối soát.
9. **Propagate cancellation**, dùng DB statement timeout/connection budget và kiểm tra có công việc mồ côi không.
10. **Không.** GET safe không đồng nghĩa rẻ; cần cost, quota, budget, deadline và tình trạng dependency.
11. SDK đang **bỏ qua circuit breaker/không chia sẻ retry budget**; circuit OPEN nên fail fast, chỉ probe có kiểm soát ở HALF_OPEN.
12. Cần **idempotent consumer/business email operation ID**, state tracking, backoff và chính sách ACK; không giả định side effect ngoài có thể rollback.
13. Kiểm tra **retry storm, proxy/SDK auto retry, queue redelivery, fan-out, bot traffic**; đo attempts trên root/effect riêng.
14. **`2 × 3 × 2 = 12` attempts** tới tầng sâu nhất trong mô hình.
15. **Không.** `Retry-After` có thể là số giây hoặc HTTP-date; cần parse đúng, kiểm tra deadline và clock.
16. **Không.** Metadata retry từ nguồn không tin cậy phải được server/gateway giới hạn và chuẩn hóa; không là quyền tăng resource consumption.
17. Request giữ connection/worker/lock lâu hơn, queue kéo dài và retry từ caller khác vẫn đến. Cần **giảm tải, timeout/deadline phối hợp, cancellation**.
18. Nếu các loops thật sự lồng đầy đủ: `5 × 3 × 2 = 30` attempts. Chọn **một retry owner**, giới hạn attempts, backoff/DLQ và consumer idempotency.
19. **Không.** Request sai filter vĩnh viễn, retry chỉ lặp lỗi và tốn tài nguyên. Client phải sửa input.
20. **`2.5` attempts/root**. Nếu mỗi root tự nhiên gọi downstream nhiều lần (fan-out), hệ số này không hoàn toàn do retry; cần baseline và retry-attempt counter.

## 32. Checklist trước khi bật hoặc thay đổi retry policy

- [ ] Đã kiểm kê tất cả tầng có retry: client, SDK, CDN, gateway, service mesh, service, DB, queue, webhook.
- [ ] Mỗi logical operation có **retry owner** và tổng attempts tối đa rõ ràng.
- [ ] Không cho các vòng retry độc lập lồng nhau mà không có shared budget.
- [ ] Có **end-to-end deadline**, per-attempt timeout, queue timeout và cancellation best effort.
- [ ] Không dùng hết attempts chỉ vì cấu hình còn lượt khi **deadline không đủ**.
- [ ] Chỉ retry lỗi có khả năng tạm thời theo **status/code/method/contract**, không retry mù quáng mọi 5xx.
- [ ] `429/503` và `Retry-After` được xử lý đúng; không tạo retry storm.
- [ ] Dùng **exponential backoff có jitter** thay vì retry ngay/cùng lịch cố định.
- [ ] Rate/concurrency budget bảo vệ cả original và retry traffic, có fairness theo tenant/caller.
- [ ] POST/PATCH có side effect chỉ retry khi **idempotency/business dedupe** đủ an toàn.
- [ ] Timeout/504 được coi là **outcome unknown** khi có side effect; có operation status/reconciliation.
- [ ] Không tự tạo idempotency key mới cho mỗi retry của cùng một ý định.
- [ ] Circuit breaker, load shedding, bulkhead và backpressure có chính sách phối hợp với retry.
- [ ] Hedged requests nếu có được tính vào budget và chỉ áp dụng đúng workload.
- [ ] Queue/webhook có retry owner, attempts, backoff, DLQ, inbox/business dedupe.
- [ ] Gateway và error handler không che `401/403/409/412/429` thành “503 để retry”.
- [ ] Retry metadata nội bộ được giới hạn, không tin do public client tự đặt.
- [ ] Cache, tenant scope, authorization và quyền riêng tư không bị bypass khi retry/replay.
- [ ] Có metric tách **root requests, downstream attempts, retry attempts, business effects**.
- [ ] Đã kiểm thử concurrency, network reset, commit-before-response-loss, circuit half-open và load spikes.
- [ ] Runbook có hướng giảm retry khi sự cố, không chỉ tăng timeout/capacity.
- [ ] Các giới hạn retry và semantics thành công/lỗi được công bố trong API contract và kiểm thử compatibility.

**Kết luận:** Retry là công cụ phục hồi khi lỗi thật sự tạm thời, nhưng **retry ở nhiều tầng không phối hợp sẽ khuếch đại tải vào đúng thành phần đang cần được bảo vệ**. Thiết kế API đáng tin cậy nên xác định một chủ sở hữu retry phù hợp, giới hạn tổng attempts bằng **retry budget** và **end-to-end deadline**, giãn attempts bằng **backoff có jitter**, phân loại lỗi và chỉ retry những thao tác an toàn theo hợp đồng. Khi downstream quá tải, cần **fail fast, load shedding, circuit breaker và backpressure** hơn là cố gửi thêm. Với nghiệp vụ có side effect, **idempotency và đối soát** là điều kiện để sự cố mạng không biến thành giao dịch trùng. Kiểm thử và quan sát toàn chuỗi gọi — thay vì từng service riêng lẻ — giúp bảo vệ hiệu năng, khả năng tương thích và độ tin cậy của hệ thống tích hợp.
