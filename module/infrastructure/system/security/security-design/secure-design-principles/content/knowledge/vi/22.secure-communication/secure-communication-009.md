# Timeout và retry an toàn

Một khách hàng nhấn **Thanh toán** một lần trên ứng dụng thương mại điện tử. Backend gửi yêu cầu tạo giao dịch đến nhà cung cấp thanh toán. Sau 3 giây, kết nối hết thời gian chờ (*timeout*) và backend trả lỗi. Trình duyệt gửi lại, API Gateway cũng tự thử lại, còn SDK thanh toán có cơ chế retry của riêng nó. Kết quả có thể là nhiều yêu cầu tạo giao dịch, nhiều email thông báo hoặc nhiều thao tác trừ tiền, dù người dùng chỉ muốn thanh toán một lần.

Có một vấn đề tinh vi hơn: **timeout chỉ nói rằng bên chờ chưa quan sát được kết quả trong thời gian cho phép; nó không chứng minh thao tác phía bên kia chưa xảy ra**. Service thanh toán có thể đã nhận request, ghi trạng thái hoặc gọi ngân hàng trước khi đường mạng đứt. Nếu service tự động retry với một định danh giao dịch mới, tác động có thể bị nhân đôi.

Trong chương **Secure communication**, bài **“Timeout và retry an toàn”** tập trung vào thiết kế giao tiếp qua ranh giới mạng sao cho **đúng hạn, chịu lỗi, chống lặp và không mở rộng quyền**. Bài gắn với mục tiêu của học phần *Secure Design Principles*: vận dụng **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống**, xác định ranh giới tin cậy, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước triển khai.

> **Nguyên tắc trung tâm:** chỉ retry một thao tác khi hệ thống biết **điều kiện cho phép retry, phạm vi quyền, định danh nghiệp vụ và cách xử lý kết quả chưa rõ**. Timeout, retry và idempotency phải được thiết kế **cùng nhau**, không chỉ cấu hình một số lần thử trong HTTP client.

## 1. Mục tiêu học tập

Sau bài này, người học cần có khả năng:

1. Phân biệt **timeout, deadline, cancellation, retry, backoff, jitter, retry budget, idempotency** và **reconciliation**.
2. Xác định những điều **có thể đã xảy ra ở server** khi client nhận timeout.
3. Thiết kế timeout theo giai đoạn kết nối và **ngân sách thời gian đầu cuối** (*end-to-end deadline*) qua nhiều service.
4. Chọn thao tác nào có thể retry, lỗi nào nên retry, khi nào cần chờ, đối soát hoặc từ chối.
5. Duy trì authentication, authorization, tenant/resource scope và TLS qua mọi lần retry.
6. Giảm nguy cơ **retry storm**, làm cạn kết nối và gây từ chối dịch vụ dây chuyền.
7. Thiết kế API, queue, webhook và job có cơ chế idempotency và xử lý replay đúng.
8. Kiểm thử các trường hợp network failure, timeout sau side effect, race condition, token revoke và lỗi policy.

## 2. Vì sao timeout và retry thuộc thiết kế bảo mật?

Nhiều đội phát triển xem timeout/retry là một lựa chọn hiệu năng hoặc độ ổn định. Tuy nhiên, chúng có tác động trực tiếp đến các thuộc tính bảo mật:

| Thuộc tính | Lỗi timeout/retry có thể gây ra |
| --- | --- |
| **Tính toàn vẹn** | Hai lệnh hoàn tiền, tạo grant trùng, xử lý đơn hàng hai lần |
| **Tính sẵn sàng** | Retry storm làm tăng tải, chiếm connection pool và gây lỗi dây chuyền |
| **Tính bí mật** | Retry sang endpoint khác hoặc fallback không bảo vệ làm lộ token/dữ liệu |
| **Phân quyền** | Job retry sau khi quyền bị thu hồi; dùng admin credential để “thử lại” |
| **Cô lập tenant** | Một tenant gây tải retry làm ảnh hưởng tenant khác; context bị trộn |
| **Truy vết** | Mỗi attempt không gắn operation ID, khiến khó xác định side effect nào đã xảy ra |

Một chính sách retry an toàn phải giải quyết ít nhất ba vấn đề **độc lập**:

- **Communication correctness:** có kết nối được đúng đích, truyền thông điệp và nhận phản hồi theo hợp đồng không?
- **Business correctness:** nếu thực hiện một yêu cầu hai lần, có tạo hai tác động nghiệp vụ không?
- **Security correctness:** yêu cầu còn được phép ở mỗi thời điểm và mỗi đường thực thi không?

Retry thành công về mặt HTTP nhưng thực hiện tác vụ **sai quyền** vẫn là lỗi bảo mật. Một yêu cầu có quyền nhưng bị lặp thành **hai giao dịch tiền** cũng không đạt yêu cầu.

## 3. Các khái niệm nền tảng

### 3.1. Timeout – giới hạn thời gian chờ

**Timeout** là ngưỡng thời gian mà một thao tác được phép chờ trước khi bên gọi coi lần chờ đó không thành công. Tùy thư viện và giao thức, có thể có:

- **DNS resolution timeout:** chờ tìm địa chỉ.
- **Connection timeout:** chờ thiết lập kết nối TCP hoặc kênh vận chuyển tương đương.
- **TLS handshake timeout:** chờ hoàn thành bắt tay TLS, bao gồm xác minh certificate theo cấu hình.
- **Write/send timeout:** chờ ghi request lên kênh truyền.
- **Response/header timeout:** chờ server gửi phản hồi hoặc header đầu tiên.
- **Read/idle timeout:** giới hạn thời gian không nhận dữ liệu mới.
- **Overall/per-attempt timeout:** giới hạn tổng thời gian của một lần thực hiện.
- **Queue/worker execution timeout:** giới hạn job hoặc giai đoạn xử lý bất đồng bộ.

Không phải HTTP client nào cũng cung cấp đầy đủ các loại timeout hoặc cùng ngữ nghĩa. **Phải xác minh đặc tính của client, proxy, load balancer và service thực tế** thay vì giả định tên tham số có nghĩa giống nhau.

### 3.2. Deadline – thời điểm phải kết thúc

**Deadline** là mốc thời gian tuyệt đối hoặc ngân sách còn lại cho **toàn bộ thao tác**, gồm xử lý, chờ mạng, nhiều attempts và backoff.

Ví dụ một request có ngân sách 1.500 ms. Nếu đã tốn 900 ms để xác thực, đọc dữ liệu và gọi service A, chỉ còn 600 ms cho service B và việc tạo response. Một timeout riêng của B dài 2 giây **không có ý nghĩa** đối với deadline còn lại của request gốc.

### 3.3. Retry – thử lại có điều kiện

**Retry** là thực hiện lại request/message hoặc một phần thao tác sau khi lần trước lỗi hoặc kết quả chưa rõ. Retry không phải “chạy lại mọi dòng code từ đầu” nếu hành động có side effect.

Một chính sách retry cần trả lời:

1. **Retry điều gì** – một HTTP call, một transaction, một job hay toàn bộ use case?
2. **Vì sao retry** – lỗi tạm thời nào?
3. **Ai được retry** – client, gateway, SDK hay worker?
4. **Trong bao lâu và bao nhiêu lần** – overall deadline, attempt count, budget?
5. **Sau bao lâu** – backoff, jitter, `Retry-After`?
6. **Theo danh tính và scope nào** – có cần xác minh quyền lại?
7. **Làm sao tránh side effect trùng** – idempotency key, transaction, inbox/outbox?
8. **Khi nào dừng** – deny, lỗi không retryable, deadline, circuit breaker?

### 3.4. Backoff và jitter

**Backoff** là khoảng chờ tăng dần giữa các lần thử. **Exponential backoff** thường tăng theo cấp số nhân và được giới hạn bởi ngưỡng tối đa.

**Jitter** thêm ngẫu nhiên có kiểm soát vào khoảng chờ để nhiều client không đồng loạt gửi lại cùng thời điểm. Đây là một cách giảm *thundering herd* và retry storm.

### 3.5. Idempotency và reconciliation

**Idempotency:** thực hiện lại cùng một operation theo hợp đồng không tạo thêm tác dụng nghiệp vụ ngoài ý định. Có thể thực hiện bằng resource state, unique constraint, idempotency key và lưu kết quả.

**Reconciliation (đối soát):** khi không biết một side effect đã xảy ra hay chưa, hệ thống tra cứu và liên kết trạng thái với nguồn có thẩm quyền trước khi quyết định hành động tiếp.

**Đừng nhầm:** idempotency key **không phải bằng chứng authorization**; transaction database **không tự hoàn tác** một side effect đã xảy ra ở bên thứ ba; còn timeout **không phải rollback**.

## 4. Mô hình sự cố: “không thấy phản hồi” không đồng nghĩa “server không làm gì”

Xét sáu điểm có thể xảy ra lỗi:

```mermaid
sequenceDiagram
    participant C as Client / API
    participant N as Network
    participant P as Payment Provider
    participant D as Provider DB
    C->>N: Create payment intent, operationId=O
    N->>P: Chuyển request
    P->>D: Lưu payment intent
    D-->>P: Commit
    P--xN: Response bị mất
    N--xC: Timeout
    Note over C,P: Client không quan sát được kết quả
```

| Lỗi xảy ra ở đâu? | Điều có thể đúng ở server | Hành vi an toàn |
| --- | --- | --- |
| Trước khi kết nối được thiết lập | Server có thể chưa nhận request | Chỉ retry nếu thao tác/hợp đồng cho phép |
| Sau khi gửi một phần request | Server có thể từ chối hoặc đã nhận đủ, tùy giao thức | Không suy ra chắc chắn chưa có side effect |
| Server đã nhận, đang xử lý | Có thể chưa commit hoặc đã gọi dependency khác | Giữ operation ID, không tạo thao tác mới mù quáng |
| Sau khi DB/provider commit | Side effect có thể đã hoàn tất | Tra cứu trạng thái hoặc retry với idempotency key ổn định |
| Sau khi response được gửi nhưng mất trên mạng | Server đã hoàn tất, client không biết | Retry idempotent/đối soát |
| Sau khi gateway timeout nhưng worker tiếp tục | Side effect có thể xảy ra sau khi client nhận lỗi | Theo dõi operation state và chống trùng ở worker |

Khi không thể chắc chắn, hệ thống cần một trạng thái như `PENDING`, `UNKNOWN` hoặc `RECONCILE_REQUIRED` tùy domain. Không được tự dịch timeout thành `FAILED_NOT_EXECUTED` nếu giao thức không bảo đảm điều đó.

### Phân biệt lỗi kết nối với kết quả nghiệp vụ

```text
Transport result:
  TIMEOUT / CONNECTION_RESET / TLS_ERROR / HTTP_RESPONSE_RECEIVED

Business result:
  CREATED / DECLINED / PENDING / SUCCEEDED / FAILED / UNKNOWN

Authorization:
  ALLOW / DENY / INDETERMINATE
```

Ba trục này **không thay thế nhau**. HTTP `200` có thể chứa giao dịch đang `PENDING`; HTTP `504` có thể đi kèm giao dịch đã được xử lý; token hợp lệ không chứng minh user được phép tạo giao dịch.

## 5. Ví dụ xuyên suốt: thanh toán trong SaaS nhiều tenant

Giả sử hệ thống có:

- User A thuộc `tenant_A`; user B thuộc `tenant_B`.
- Đơn hàng O1 thuộc tenant A, có `amountMinor` và `currency` trong database có thẩm quyền.
- `checkout-api` xác thực user và kiểm tra quyền trên order.
- `payment-service` giao tiếp với provider qua TLS, service credential có scope.
- Provider hỗ trợ hoặc không hỗ trợ idempotency; cần xác định theo hợp đồng thực tế.
- Webhook xác nhận thanh toán được xử lý độc lập qua queue/worker.

### Bất biến cần bảo vệ

1. User A không thể tạo/hoàn tiền cho order của tenant B chỉ bằng cách thay `orderId`.
2. Một **ý định thanh toán duy nhất** không tạo nhiều lệnh thu tiền ngoài hợp đồng do timeout/retry.
3. Số tiền, tiền tệ và provider account do backend quyết định từ nguồn đáng tin.
4. Không có lỗi network/policy nào làm hệ thống tự đánh dấu `PAID` hoặc nâng quyền.
5. Webhook/event đến trùng hoặc sai thứ tự không gây fulfilment nhiều lần.
6. Không token hoặc dữ liệu nhạy cảm nào bị gửi sang host không được phê duyệt khi retry/redirect.
7. Mỗi attempt được liên kết với một **operationId** và có thể đối soát.

## 6. Phân biệt operation, request và attempt

Đây là phân biệt nền tảng để thiết kế đúng:

- **Business operation:** “khách hàng trả tiền cho order O1”. Có danh tính bền vững, phạm vi tenant và bất biến riêng.
- **HTTP request:** một lần gửi thông điệp tới một endpoint, có thể thất bại do mạng.
- **Network attempt:** một lần thử kết nối/thực hiện request; một request logic có thể gồm nhiều attempts.
- **External side effect:** provider tạo intent/capture/refund, có thể xảy ra ngay cả khi bên gửi không nhận response.
- **Webhook event:** thông báo trạng thái, có thể đến nhiều lần và không nhất thiết đúng thứ tự.

### Mô hình operation state

```text
PaymentOperation
  id: op_842
  tenantId: tenant_A
  actorId: user_A
  orderId: order_O1
  amountMinor: 149900
  currency: VND
  idempotencyKey: op_842
  requestFingerprint: hash(action, order, amount, currency, account)
  providerAccountRef: configured_account_A
  providerIntentId: optional
  status: RESERVED | SENDING | UNKNOWN | PENDING | SUCCEEDED | FAILED
  createdAt / updatedAt / version
```

Bản ghi phải được tạo và kiểm tra bằng logic có thẩm quyền, **không** sao chép nguyên giá trị `tenantId`, `amount` hoặc `isPaid` do client tự khai.

**Nếu request timeout, thử lại vẫn phải gắn với `op_842`**, không tự tạo operation mới chỉ vì lần trước không trả response.

## 7. Deadline đầu cuối qua nhiều service

Một request thường đi qua các hop:

```mermaid
flowchart LR
    C[Client] --> G[Gateway]
    G --> A[Checkout API]
    A --> P[Payment Service]
    P --> E[Provider API]
    E --> P
    P --> A
    A --> G
    G --> C
```

Nếu mỗi hop đều có timeout 3 giây và tự retry nhiều lần, **tổng thời gian thực tế** có thể vượt xa giới hạn mong đợi của client. Khi client đã bỏ cuộc, các service downstream có thể tiếp tục làm việc, tiêu tốn tài nguyên hoặc tạo side effect.

### Một thiết kế ngân sách thời gian

Giả sử mục tiêu toàn đường là **2.000 ms**:

| Giai đoạn | Ngân sách dự kiến minh họa |
| --- | --- |
| Gateway + xác thực đầu vào | 150 ms |
| Đọc order, authz và reserve operation | 250 ms |
| Provider call và thời gian retry nếu cho phép | 1.200 ms |
| Ghi kết quả, log, trả response | 250 ms |
| Dự phòng biến động | 150 ms |

Các giá trị chỉ là minh họa; **không có timeout chuẩn phù hợp mọi hệ thống**. Cần dựa trên phân phối độ trễ, SLO, chi phí retry, giới hạn downstream và hậu quả nghiệp vụ.

### Nguyên tắc

- Truyền **deadline hoặc remaining budget** qua RPC theo cơ chế đáng tin, không nhận một “deadline vô hạn” tự khai từ client như giấy phép giữ tài nguyên.
- Mỗi hop chọn timeout **không vượt ngân sách còn lại** và chừa thời gian để dọn dẹp/trả trạng thái.
- Nếu ngân sách quá nhỏ để thực hiện an toàn, **không khởi tạo một side effect dài** chỉ để rồi timeout.
- Với tác vụ dài, chuyển sang **operation bất đồng bộ có trạng thái bền vững**, thay vì giữ HTTP request vô hạn.
- Một client cancel/timeout **không bảo đảm** server hoặc provider đã ngừng xử lý. Phải có state machine và idempotency.

### Deadline khác per-attempt timeout

```text
End-to-end deadline:     2.0 s
Attempt 1:               0.6 s
Backoff:                 0.15 s
Attempt 2:               0.6 s
Backoff:                 0.20 s
Attempt 3:               chỉ dùng ngân sách còn lại
Response/commit reserve: phải có thời gian đủ
```

Không nên cấu hình “3 attempts, mỗi attempt 2 giây” khi toàn yêu cầu chỉ có 2 giây.

## 8. Timeout theo giai đoạn kết nối

Một HTTP client có thể bao gồm các bước: DNS → TCP/TLS → gửi request → chờ header → đọc body. Các timeout khác nhau bảo vệ các kiểu kẹt khác nhau.

| Giai đoạn | Rủi ro | Hướng kiểm soát |
| --- | --- | --- |
| DNS | Resolver chậm, phản hồi bất thường, DNS rebinding trong URL động | Deadline, destination policy, DNS/egress enforcement |
| TCP/connect | Host không phản hồi, hàng đợi kết nối bão hòa | Connect timeout, connection pool limit |
| TLS handshake | Thiết lập kênh chậm hoặc certificate sai | Handshake timeout **và xác minh certificate đầy đủ** |
| Write body | Upload lớn hoặc peer đọc chậm | Giới hạn body, write/overall timeout |
| Response headers | Server xử lý chậm, request có thể đã gây side effect | Response timeout; không coi là chưa xử lý |
| Streaming body | Kết nối dừng giữa stream | Idle timeout, size/stream limit, resume theo contract |
| Total operation | Nhiều giai đoạn/retries cộng dồn | End-to-end deadline và retry budget |

**Cảnh báo:** một **read idle timeout** chỉ được reset khi có dữ liệu; nó có thể cho phép stream kéo dài vô hạn nếu peer gửi từng byte. Khi cần giới hạn tổng thời gian, phải có **overall deadline** độc lập.

### Không tắt kiểm tra TLS vì timeout

TLS handshake chậm hoặc certificate không hợp lệ **không phải lý do** bật `rejectUnauthorized: false`, bỏ xác minh host/certificate hoặc fallback sang HTTP plaintext. Cần điều tra cấu hình proxy, certificate chain, DNS và thời gian hệ thống. Retry cùng một cấu hình không hợp lệ có thể chỉ tạo thêm tải và che lấp lỗi.

## 9. Chọn lỗi có thể retry: policy theo ngữ nghĩa

Không có bảng HTTP status áp dụng cho mọi API. Trước tiên, cần phân loại **request có an toàn để lặp không** và **lỗi có thể tạm thời không**.

| Kết quả | Retry tự động? | Ghi chú |
| --- | --- | --- |
| Timeout sau khi gửi request | **Có điều kiện** | Chỉ khi operation idempotent hoặc có cơ chế đối soát/chống lặp |
| Connection error trước khi gửi theo contract rõ | Có thể | Không nên suy diễn nếu client không chứng minh trạng thái gửi |
| HTTP `408` | Thường cân nhắc | Cần hợp đồng operation và budget |
| HTTP `429` | Thường cân nhắc | Tôn trọng `Retry-After` nếu hợp lệ, áp quota |
| HTTP `502`/`503`/`504` | Thường cân nhắc | Không bảo đảm request chưa có side effect |
| HTTP `500` | Phụ thuộc API | Có thể là lỗi vĩnh viễn hoặc side effect đã xảy ra |
| HTTP `400` schema sai | Không | Sửa request; retry y nguyên vô ích |
| HTTP `401` token thiếu/sai | Không retry mù | Có thể refresh đúng quy trình rồi thử lại khi đủ quyền |
| HTTP `403` không được phép | Không | Không nâng quyền/fallback credential |
| HTTP `404` resource không tồn tại | Thường không | Có ngoại lệ eventual consistency được định nghĩa rõ |
| HTTP `409` conflict | Theo business contract | Phải đọc lại state, không đơn giản lặp raw write |
| Lỗi TLS certificate/hostname | Không | Cần sửa trust/config, không hạ kiểm tra |
| Chính sách authz `DENY`/`INDETERMINATE` | Không thực thi action | `INDETERMINATE` có thể chờ để đánh giá lại, không thành ALLOW |
| Provider trả `DECLINED` nghiệp vụ | Không retry như lỗi mạng | Phải theo state machine, có thể cần hành động từ user |

### HTTP method chỉ là một phần

- **GET/HEAD** được thiết kế theo ngữ nghĩa safe; thường dễ retry nếu triển khai thật sự không biến đọc thành side effect nghiệp vụ không mong muốn.
- **PUT/DELETE** có ngữ nghĩa idempotent theo chuẩn HTTP, nhưng vẫn cần authorization, điều kiện version và xem xét side effect phụ như notification.
- **POST** không mặc nhiên idempotent. Nó **có thể** được thiết kế retry an toàn bằng idempotency key và lưu kết quả tại server.
- **PATCH** không mặc nhiên idempotent; payload “tăng số dư thêm 10” khác với “đặt số dư thành 10”.

Một endpoint dùng GET để capture tiền là lỗi thiết kế; không thể dựa vào tên method để tự động retry trong mọi trường hợp.

## 10. Retry với exponential backoff và jitter

Nếu mọi client gặp `503` rồi thử lại ngay, hệ thống đang quá tải sẽ phải xử lý **nhiều request hơn**. Retry không giới hạn có thể biến sự cố nhỏ thành outage lớn.

### Một công thức tham khảo

Với số lần retry thứ \(k\) bắt đầu từ 0:

\[
B_k = \min(B_{\max}, B_0 \cdot 2^k)
\]

Có thể chọn **full jitter**:

\[
D_k \sim \mathrm{Uniform}(0, B_k)
\]

Trong đó:

- \(B_0\): khoảng backoff cơ sở.
- \(B_{\max}\): trần backoff.
- \(D_k\): thời gian chờ thực tế trước lần thử kế tiếp.

Đây là một **chiến lược minh họa**, không phải duy nhất. Nhiều hệ thống có thể dùng equal/decorrelated jitter. Giá trị phải được đánh giá theo SLO, deadline và mức tải dự kiến.

### Ví dụ tính backoff

Nếu \(B_0 = 100\) ms và \(B_{\max} = 800\) ms:

| Retry k | Trần backoff \(B_k\) | Full jitter |
| --- | --- | --- |
| 0 | 100 ms | Ngẫu nhiên 0–100 ms |
| 1 | 200 ms | Ngẫu nhiên 0–200 ms |
| 2 | 400 ms | Ngẫu nhiên 0–400 ms |
| 3 | 800 ms | Ngẫu nhiên 0–800 ms |
| 4 | 800 ms | Ngẫu nhiên 0–800 ms |

Khi được trả `Retry-After` hợp lệ từ nhà cung cấp, policy cần cân nhắc thời gian này **cùng với overall deadline và giới hạn nội bộ**. Nếu thời gian chờ vượt budget, hãy **dừng/chuyển sang tác vụ bất đồng bộ** thay vì giữ connection vô hạn.

### Không dùng retry không giới hạn

Một policy tốt có ít nhất:

- **Max attempts** (tính cả lần đầu).
- **Overall deadline**.
- **Retry budget/quota** theo service/tenant/action.
- **Max backoff** và jitter.
- **Phân loại lỗi retryable**.
- **Khả năng hủy an toàn**.
- **Idempotency/reconciliation** cho side effect.
- **Metrics** để biết retry đang tạo thêm bao nhiêu tải.

**Số attempt là giới hạn trên, không phải chỉ tiêu phải chạy hết.** Khi đã thành công, deny, lỗi vĩnh viễn hoặc deadline không đủ, dừng ngay.

## 11. Retry amplification qua nhiều lớp

Giả sử mỗi hop gồm Gateway, BFF, Service A, Service B đều tự thực hiện tối đa **3 attempts** đối với downstream. Trong kịch bản downstream luôn lỗi, số attempts ở hop cuối có thể tăng theo phép nhân:

\[
3^4 = 81
\]

Một yêu cầu ban đầu có thể dẫn đến **81 lần thử** ở dependency sâu nhất. Đây là ví dụ minh họa cho *retry amplification*; kết quả cụ thể tùy cách các lớp retry, thời gian và cơ chế dừng.

```mermaid
flowchart TD
    C[1 request từ client] --> G[Gateway: 3 attempts]
    G --> A[BFF: 3 attempts mỗi attempt]
    A --> B[Service: 3 attempts mỗi attempt]
    B --> D[SDK: 3 attempts mỗi attempt]
    D --> P[(Provider quá tải)]
```

### Giảm retry amplification

1. Chỉ định **lớp nào có trách nhiệm retry** với từng loại operation.
2. Tắt hoặc giới hạn retry trùng giữa gateway, service và SDK.
3. Áp **end-to-end deadline** qua các hop.
4. Áp **retry budget** tổng và giới hạn theo tenant.
5. Dùng circuit breaker/overload signal để không gửi thêm tải vô ích.
6. Theo dõi **attempts per business operation**, không chỉ request rate.

**Điểm quyết định:** không nên để một gateway generic retry mọi POST nhạy cảm nếu backend chưa có idempotency contract.

## 12. Retry budget, circuit breaker và bulkhead

### Retry budget

Một **retry budget** giới hạn tổng lưu lượng bổ sung do retry, ví dụ chỉ cho phép một tỷ lệ nhỏ so với lưu lượng thành công hoặc một số token thử lại trong mỗi khoảng thời gian. Cách đặt ngân sách phải theo đặc tính hệ thống, và có thể giới hạn **per tenant, operation và dependency**.

Một tenant gây lỗi có thể làm cạn tài nguyên phục vụ tenant khác nếu dùng một budget chung không phân chia.

### Circuit breaker

**Circuit breaker** phát hiện dependency liên tiếp thất bại và tạm ngừng gửi yêu cầu có xác suất thất bại cao; sau một khoảng nó có thể cho một số yêu cầu thăm dò có kiểm soát.

Nó giúp giới hạn tải và latency, nhưng:

- Không biến lỗi thành success.
- Không tự cấp quyền khi policy/authn service đang bị ngắt.
- Không thay idempotency.
- Phải cân nhắc state dùng chung của breaker có làm ảnh hưởng tenant/operation khác không.

### Bulkhead và backpressure

**Bulkhead** tách nhóm kết nối, thread, queue hoặc concurrency để một dependency/tenant không làm cạn toàn bộ service. **Backpressure** thông báo hoặc hạn chế producer khi phía xử lý không theo kịp.

Một hệ thống có thể từ chối sớm `429`/`503`, enqueue có giới hạn hoặc giảm chức năng an toàn. **Không nên giữ vô hạn request và retry** khiến tài nguyên hạ tầng cạn kiệt.

## 13. Idempotency key phải gắn với nghiệp vụ, không phải mỗi network attempt

Ví dụ client có action “thanh toán order O1” và gửi:

```http
POST /payments HTTP/1.1
Idempotency-Key: op_842
Content-Type: application/json

{"orderId":"O1"}
```

Ở server:

1. Xác thực actor và kiểm tra `payment.create` trên order O1.
2. Lấy tenant, số tiền và tiền tệ từ nguồn nội bộ.
3. Gắn idempotency key với **principal/tenant, action, resource và fingerprint payload**.
4. Reserve/lưu operation trong database có unique constraint.
5. Các lần request cùng key và cùng ý định **dùng lại operation**.
6. Nếu cùng key nhưng payload hoặc scope khác, trả **conflict** phù hợp; không trả kết quả của operation khác.
7. Nếu operation đang chạy/không rõ trạng thái, trả trạng thái có thể tra hoặc xử lý đồng bộ theo contract; không tự tạo bản thứ hai.
8. Chỉ khi quyền hợp lệ mới tiếp tục side effect; idempotency key không cho phép bỏ authz.

### Bản ghi minh họa

```sql
-- Ví dụ PostgreSQL: unique key theo tenant và loại operation.
CREATE TABLE payment_operations (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL,
  actor_id uuid NOT NULL,
  order_id uuid NOT NULL,
  operation_key text NOT NULL,
  request_fingerprint text NOT NULL,
  status text NOT NULL,
  provider_intent_id text,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, operation_key)
);
```

Unique constraint giúp tránh tạo hai bản ghi operation cùng key, nhưng **chưa đủ** để đảm bảo provider không nhận hai lệnh. Cần trạng thái, quy trình atomically claim, idempotency khi gọi provider và đối soát khi crash.

### Phạm vi và vòng đời key

- Key phải ổn định qua retry của **một operation**, không tái sử dụng cho hai ý định khác nhau.
- Có namespace theo tenant/actor/action khi cần, không cho trùng key tạo lộ thông tin chéo tenant.
- Lưu fingerprint để nhận ra request sai payload.
- Retention của key/result phải đủ cho cửa sổ retry/replay hợp lệ.
- Nếu record đã hết retention, cần biết rủi ro retry event cũ và chính sách đối soát.
- Không dùng idempotency key như credential hoặc public secret.
- Nếu provider có cơ chế idempotency, dùng **một key ổn định** phù hợp contract của họ; kiểm tra thời hạn lưu và ý nghĩa key ở provider.

**Một key ngẫu nhiên mới cho mỗi attempt sẽ phá mục đích idempotency.**

## 14. State machine cho kết quả chưa rõ

Một service không nên chỉ dùng hai trạng thái `SUCCESS/ERROR` cho giao dịch ngoài. Một mô hình tham khảo:

```mermaid
stateDiagram-v2
    [*] --> RESERVED
    RESERVED --> SENDING: Đã reserve operation
    SENDING --> PENDING: Provider xác nhận đang xử lý
    SENDING --> UNKNOWN: Timeout / mất response
    SENDING --> FAILED: Lỗi vĩnh viễn đã xác minh
    UNKNOWN --> RECONCILING: Tra cứu theo operation/ref
    RECONCILING --> PENDING: Provider đang xử lý
    RECONCILING --> SUCCEEDED: Kết quả đã xác minh
    RECONCILING --> FAILED: Kết quả thất bại đã xác minh
    PENDING --> SUCCEEDED: Webhook/status được xác minh
    PENDING --> FAILED: Provider xác nhận thất bại
```

Đây là sơ đồ minh họa. Một provider có thể có trạng thái `AUTHORIZED`, `CAPTURED`, `REFUNDED`, `DISPUTED`, hoặc nhiều attempt trong một order. **Không áp dụng nguyên sơ đồ này cho mọi quy trình thanh toán.**

### Khi nào nên dùng `UNKNOWN`?

Ví dụ client đã gửi lệnh tới provider nhưng chưa biết provider có commit hay không. Ở trạng thái này:

- Không tự tuyên bố giao dịch thành công.
- Không tự tuyên bố chưa có side effect.
- Không gửi lệnh mới với key khác chỉ để “chắc chắn”.
- Có thể tra trạng thái bằng provider reference/operation ID nếu contract hỗ trợ.
- Có thể retry **cùng operation** với key ổn định khi provider cam kết idempotency.
- Cần giám sát và cơ chế xử lý thủ công có kiểm soát khi đối soát lâu dài không thành công.

### Hành động bất đồng bộ thay vì giữ HTTP vô hạn

Với operation tốn nhiều thời gian, API có thể trả `202 Accepted` kèm `operationId` để client tra trạng thái.

```json
{
  "operationId": "op_842",
  "state": "PENDING",
  "statusUrl": "/payment-operations/op_842"
}
```

**`202` chỉ xác nhận yêu cầu được tiếp nhận theo contract**, không chứng minh payment thành công. Endpoint tra trạng thái cũng phải kiểm tra actor/tenant/quyền trên operation, tránh lộ trạng thái giao dịch của người khác.

## 15. TypeScript pseudocode: HTTP client với timeout và bounded retry

Ví dụ dưới đây minh họa **lớp vận chuyển** khi gọi một operation mà phía nhận **đã cam kết xử lý idempotent theo key**, không phải lời khuyên retry mọi POST.

```ts
type RetryPolicy = {
  maxAttempts: number;            // Tính cả attempt đầu tiên
  perAttemptTimeoutMs: number;
  overallDeadlineAtMs: number;    // Mốc monotonic trong process
  baseBackoffMs: number;
  maxBackoffMs: number;
};

function isRetryableStatus(status: number): boolean {
  return [408, 429, 502, 503, 504].includes(status);
}

function fullJitter(baseMs: number, capMs: number, retryIndex: number) {
  const ceiling = Math.min(capMs, baseMs * (2 ** retryIndex));
  return Math.floor(Math.random() * ceiling);
}

// Pseudocode: monotonicNow, sleepWithCancellation, fetchWithTlsPolicy,
// parseProviderResponse, authorizeOutgoingDestination được triển khai riêng.
async function callIdempotentProviderOperation(
  operation: VerifiedPaymentOperation,
  policy: RetryPolicy,
  signal: AbortSignal
) {
  for (let attempt = 1; attempt <= policy.maxAttempts; attempt++) {
    if (signal.aborted) throw new OperationCancelled();
    const remaining = policy.overallDeadlineAtMs - monotonicNow();
    if (remaining <= 0) throw new DeadlineExceeded();

    const timeout = Math.min(policy.perAttemptTimeoutMs, remaining);
    try {
      const response = await fetchWithTlsPolicy({
        method: "POST",
        url: configuredProviderUrl(),   // Không lấy từ client
        headers: {
          "Idempotency-Key": operation.key,
          "Authorization": await scopedProviderAuthorization(operation)
        },
        body: buildAuthorizedPaymentPayload(operation),
        timeoutMs: timeout,
        signal
      });

      if (response.ok) return parseProviderResponse(response, operation);

      if (!isRetryableStatus(response.status)) {
        throw new NonRetryableProviderError(response.status);
      }
      // Có thể dùng Retry-After khi hợp lệ và còn deadline.
    } catch (err) {
      if (isNonRetryable(err)) throw err;
      if (!isTransportTransient(err) && !isRetryableResponseError(err)) {
        throw err;
      }
      // Không suy ra request trước chưa được provider thực hiện.
    }

    if (attempt === policy.maxAttempts) break;
    const delay = fullJitter(
      policy.baseBackoffMs, policy.maxBackoffMs, attempt - 1
    );
    if (monotonicNow() + delay >= policy.overallDeadlineAtMs) {
      break;
    }
    await sleepWithCancellation(delay, signal);
  }

  // Kết quả có thể chưa rõ; không trả "not executed".
  throw new ProviderOutcomeUnknown(operation.id);
}
```

### Giới hạn của ví dụ

- `monotonicNow()` tượng trưng cho đồng hồ monotonic dùng đo deadline **trong process**, không phải mốc epoch có thể tự truyền qua mạng.
- `fetchWithTlsPolicy` phải bảo vệ certificate, hostname, redirect, đích kết nối và giới hạn response theo contract thực tế.
- `operation` đã phải có scope và quyền được kiểm tra; không deserialize JSON tùy ý thành `VerifiedPaymentOperation`.
- Network timeout/cancellation ở client **không thu hồi side effect ở provider**.
- HTTP client thực tế có thể auto retry/redirect. Cần đọc cấu hình để tránh nhân attempts.
- `Retry-After`, token refresh, circuit breaker và metrics chưa được triển khai trong snippet.
- `ProviderOutcomeUnknown` là tín hiệu để use case chuyển operation sang trạng thái đối soát; không có nghĩa một HTTP error là đủ để biết server chưa làm gì.
- Không dùng đoạn mã minh họa này làm thư viện production nếu chưa xác minh hành vi thực tế của SDK/provider và test fault injection.

## 16. Phân quyền phải được giữ qua từng retry

Một request được phép lúc `t0` không tự được phép vô thời hạn tại `t1`:

- User bị thu hồi vai trò.
- Resource đổi owner/tenant.
- Token hết hạn hoặc bị revoke.
- Approval đã hết hạn.
- Hạn mức/available balance thay đổi.
- Policy hoặc classification của dữ liệu được cập nhật.
- Provider credential bị thu hồi.

### Nguyên tắc

- **Retry truyền thông** của một operation đang tồn tại có thể dùng lại định danh và grant theo hợp đồng, nhưng không tự nâng quyền hoặc mở rộng scope.
- **Operation mới** phải có authorization mới phù hợp.
- Với delayed job, chọn mô hình **recheck at execution** hoặc **durable scoped grant** đã được thiết kế, có TTL/revoke và ranh giới sử dụng.
- Nếu policy service lỗi, không chuyển `INDETERMINATE` thành `ALLOW` để retry thành công.
- Nếu access token hết hạn, chỉ refresh bằng **credential đúng principal/audience/scope** và khi còn được cấp quyền; không fallback sang token admin.
- Nếu action hoặc resource đã đổi, phải đánh giá lại điều kiện thay vì dùng cached `authorized=true` không có scope.

### Một tình huống cần cân nhắc

User có quyền export lúc 10:00, tạo job lúc 10:01 và mất quyền lúc 10:03. Worker retry lúc 10:10. Có thể có hai chính sách hợp lệ tùy nghiệp vụ:

1. **Recheck:** worker chỉ xuất nếu quyền hiện tại còn hợp lệ.
2. **Durable grant:** việc tạo job phát hành grant có scope và expiry; worker kiểm tra grant đó thay vì role hiện tại.

Cả hai phải được ghi trong ADR và có test. **Không được chọn ngầm “lúc nào worker cũng chạy bằng admin”**.

## 17. Timeout/retry không làm yếu secure communication

Mục tiêu là giao tiếp an toàn chứ không chỉ giao tiếp thành công.

### Các invariant kết nối

- **Đúng đích:** host/port và endpoint đến từ cấu hình được phê duyệt, không do client tự chọn.
- **Đúng danh tính:** xác minh certificate/hostname, mTLS workload hoặc OAuth token theo contract.
- **Đúng audience/scope:** token dành cho endpoint và action thích hợp, không dùng credential rộng hơn để vượt lỗi.
- **Đúng dữ liệu:** request/response được validate, kích thước giới hạn, không gửi nhiều PII hơn cần.
- **Đúng quyền:** service/actor được phép thực hiện operation trên resource.
- **Đúng thời gian và số lần:** bounded retry, deadline, idempotency, phát hiện replay.
- **Đúng trạng thái lỗi:** không chuyển timeout thành authorization hoặc thành công giả.

### Redirect và failover cũng là ranh giới

Nếu HTTP client nhận `301`/`302`/`307`/`308` rồi tự đi theo redirect:

- Không tự gửi `Authorization` hoặc API key tới origin chưa được phê duyệt.
- Kiểm tra host, scheme, đích DNS và URL sau redirect.
- Không downgrade từ HTTPS sang HTTP.
- Cẩn trọng các redirect giữ method/body, vì một `POST` có thể được gửi lại tới đích khác.
- Tắt redirect tự động nếu contract không cần hoặc client không bảo vệ credential như mong muốn.

**Retry sang mirror/region khác** chỉ hợp lệ khi đích được phê duyệt, credential/tenant routing đúng và idempotency có phạm vi phù hợp. Không tự chuyển payment operation sang tài khoản provider khác vì endpoint đầu tiên timeout.

## 18. Authentication error khác network transient error

Một anti-pattern thường thấy:

```ts
// CỐ TÌNH SAI: mọi lỗi đều retry bằng token quyền cao.
try {
  return await provider.call(userScopedToken, request);
} catch {
  return provider.call(adminToken, request);
}
```

Đoạn này biến lỗi kết nối, lỗi chính sách hoặc token thiếu quyền thành **privilege escalation**.

### Khi gặp `401`/`403`

- Xác minh token có hết hạn, audience/issuer sai, scope thiếu hoặc cấu hình khóa lỗi không.
- Nếu token có thể refresh, làm theo luồng chuẩn với credential đúng principal và scope.
- Không tăng scope hoặc đổi sang service admin chỉ vì retry.
- Khi authorization đã là `DENY`, dừng hành động.
- Phân biệt lỗi **xác thực** và lỗi **quyền trên object**.
- Audit và giám sát lỗi permission đột biến thay vì tạo vòng lặp retry.

### Khi gặp lỗi TLS

Không tắt xác minh certificate, không chấp nhận host sai và không fallback plaintext. Một số lỗi cấu hình TLS cần xử lý bởi đội vận hành; retry lặp cùng lỗi chỉ làm tốn tài nguyên và có thể che dấu một sự cố MITM/certificate.

## 19. Bảo vệ chống SSRF trong retry và callback

Một service có HTTP client và credential mạnh có thể bị lợi dụng qua URL do caller điều khiển. Timeout/retry vô tình làm nguy cơ lớn hơn:

- Một URL trỏ vào metadata endpoint hoặc mạng private.
- DNS ban đầu trả IP công khai, lần retry sau đổi sang IP nội bộ.
- Redirect đưa request tới host do attacker kiểm soát.
- Credential được gắn vào mọi attempt, kể cả khi đích thay đổi.
- Một callback chậm tạo lượng retry lớn gây DoS tới hệ thống khác.

### Hướng phòng vệ

1. Với đối tác cố định, **host/origin lấy từ server config**; không cho client truyền raw URL.
2. Với webhook callback động, dùng worker/HTTP client ít quyền riêng, không giữ secret thanh toán.
3. Kiểm tra scheme, domain, port, redirect và đích kết nối; hạn chế loopback/link-local/private/metadata theo chính sách.
4. Áp egress network policy/proxy để có lớp bảo vệ ngoài validation ứng dụng.
5. Không gắn credential ngoài đúng origin/audience.
6. Giới hạn attempts, concurrency, body/response size và thời gian.
7. Quan sát rate/timeout theo destination và tenant.

**Một regex URL đơn giản không đủ phòng vệ SSRF** trước DNS rebinding, IPv6 và redirect. Cần kiểm soát ở cả application và tầng mạng phù hợp.

## 20. Queue, broker, webhook: retry theo delivery không phải quyền thực thi

Trong hệ thống bất đồng bộ, message có thể được giao lại vì worker crash hoặc chưa ack. Webhook từ đối tác cũng thường được gửi lại sau timeout.

### Phân biệt ba loại retry

| Loại | Ai retry | Rủi ro |
| --- | --- | --- |
| HTTP client retry | Client/gateway/SDK | Lặp request hoặc side effect trước khi nhận response |
| Broker redelivery | Queue khi message chưa ack | Worker thực thi side effect hai lần |
| Partner webhook retry | Đối tác do không nhận ack | Cập nhật state/fulfillment trùng hoặc sai thứ tự |

**Message đến lần hai không có nghĩa có một hành động mới được cấp quyền.** Worker và webhook handler cần xác minh nguồn, scope, trạng thái và idempotency.

### Mẫu xử lý queue an toàn

```mermaid
sequenceDiagram
    participant API as API
    participant DB as Job Store
    participant Q as Queue
    participant W as Worker
    participant EXT as External Provider
    API->>DB: Authorize + ghi scoped job J
    API->>Q: Publish jobId J
    Q->>W: Deliver J
    W->>DB: Atomic claim + kiểm tra scope/quyền
    DB-->>W: J hợp lệ
    W->>EXT: Operation với key ổn định
    EXT--xW: Timeout
    W->>DB: Mark UNKNOWN / cần reconcile
    Q->>W: Redeliver J
    W->>DB: Check state / idempotency
    Note over W: Không nhân đôi thao tác trước đó
```

### Quy tắc cho worker

- Broker ACL giới hạn ai được publish/consume.
- Message chứa **jobId**, không tin `runAsAdmin`, `tenantId` hoặc `isAuthorized` tự khai.
- Worker đọc **trusted job record**, xác minh job type, trạng thái, scope/expiry và quyền execution theo contract.
- Atomic claim, version/lease và fencing nếu cần để ngăn worker cũ tiếp tục ghi.
- Side effect bên ngoài dùng operation ID/idempotency có phạm vi.
- Sau timeout không ack thành công giả, cũng không blind retry vô hạn.
- DLQ/replay là **đường đặc quyền riêng**, không được bypass authorization hoặc chuyển sang admin fallback.
- Worker phải có IAM/DB role giới hạn.

## 21. Inbox/outbox và giới hạn giao dịch phân tán

Một lỗi phổ biến:

```ts
await db.transaction(async tx => {
  await tx.orders.markPaid(orderId);
  await emailProvider.send(receipt);
});
```

Nếu email gửi thành công nhưng transaction rollback, email **không được “rollback” theo**. Nếu commit trước và process crash trước khi gửi, email có thể bị mất.

### Transactional outbox

Ghi **mutation nghiệp vụ + event cần phát** cùng một transaction DB. Publisher riêng chuyển outbox sang broker. Consumer xử lý có kiểm soát.

```text
DB transaction:
  update business state nếu authorized
  append audit/event/outbox với operationId
  commit

Outbox publisher:
  publish event, có thể publish lại nếu crash

Consumer:
  verify nguồn/job/scope
  dedup theo eventId và resource/action
  thực hiện side effect theo hợp đồng
  ghi trạng thái
```

**Outbox không tự tạo exactly-once side effects** ở email provider, payment provider hay object storage. Vẫn cần idempotency ở đích, inbox/dedup, truy xuất trạng thái và đối soát.

### SQL inbox minh họa

```sql
CREATE TABLE consumed_events (
  consumer_name text NOT NULL,
  producer_scope text NOT NULL,
  event_id text NOT NULL,
  first_seen_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (consumer_name, producer_scope, event_id)
);
```

Một bản ghi `consumed_events` chỉ hữu ích khi cách đánh dấu đã xử lý gắn với transaction hoặc trạng thái effect phù hợp. **Đánh dấu processed trước side effect rồi crash** có thể gây mất công việc; **đánh dấu sau side effect rồi crash** có thể gây lặp. Cần thiết kế tình huống đó theo từng loại side effect.

## 22. Webhook: xác minh nguồn, replay và thứ tự sự kiện

Khi provider gửi `payment.succeeded`, handler phải:

1. Đọc payload theo cách cơ chế chữ ký yêu cầu; giới hạn kích thước.
2. **Xác minh chữ ký hoặc cơ chế chứng thực** theo contract provider. Nếu ký trên raw body, không thay đổi bytes trước khi verify.
3. Kiểm tra timestamp/nonce hoặc freshness khi cơ chế hỗ trợ.
4. Dùng event ID hoặc khóa tương đương để chống xử lý trùng.
5. Map provider account + intent ID → local attempt/order/tenant đáng tin.
6. Kiểm tra amount/currency, event type và state transition.
7. Ghi thay đổi trạng thái, audit và outbox theo transaction/hợp đồng phù hợp.
8. Ack/retry theo quy định provider mà không tạo side effect trái quyền.

### Anti-pattern

```ts
// CỐ TÌNH KHÔNG AN TOÀN.
app.post("/payment-webhook", async (req, res) => {
  if (req.body.status === "paid") {
    await orders.markPaid(req.body.orderId);
  }
  res.sendStatus(200);
});
```

Một event giả có thể đánh dấu đơn hàng bất kỳ đã thanh toán. Retry càng làm tác động khó kiểm soát.

### Chữ ký đúng vẫn chưa đủ

Chữ ký xác minh nguồn/tính toàn vẹn theo contract, **không tự xác nhận event thuộc đúng order, tenant, merchant hoặc số tiền**. Một event đúng chữ ký cũng có thể:

- Được gửi hai lần.
- Đến sau một event mới hơn.
- Thuộc một provider account khác.
- Mô tả một payment intent không tồn tại ở hệ thống mình.
- Bị xử lý lại sau khi permission/job state thay đổi.

Do đó **chống replay và domain state machine** phải cùng tồn tại với cryptographic verification.

## 23. Retry có thể phá thứ tự và bất biến trạng thái

Ví dụ một payment có sự kiện:

```text
t0: payment.created
t1: payment.authorized
t2: payment.captured
t3: payment.failed (một event cũ đến muộn theo retry)
```

Nếu handler dùng “event đến sau thắng”, payment `CAPTURED` có thể bị ghi đè thành `FAILED` dù sai ngữ nghĩa.

### Ví dụ bảng transition

| State hiện tại | Event | Cách xử lý minh họa |
| --- | --- | --- |
| `PENDING` | `AUTHORIZED` đúng attempt | Chuyển trạng thái nếu hợp lệ |
| `AUTHORIZED` | `CAPTURED` đúng amount | Chuyển `CAPTURED`, ghi audit |
| `CAPTURED` | `CAPTURED` trùng | Giữ nguyên; không fulfill hai lần |
| `CAPTURED` | `AUTHORIZED` cũ | Không lùi state một cách máy móc |
| `FAILED` | `CAPTURED` đến muộn | Đối soát theo contract, không ghi đè tùy tiện |
| Bất kỳ | Sai tenant/account/amount | Không áp dụng, báo sự kiện bất thường |

Đây là ví dụ khái niệm; state machine thật phải căn cứ provider và nghiệp vụ, đặc biệt refund/chargeback/dispute.

### Concurrency ở điểm commit

Nếu hai webhook giống nhau chạy đồng thời, dedup chỉ kiểm tra trong memory có thể không đủ. Dùng unique constraint, transaction/conditional update hoặc operation state có tính nguyên tử để chỉ một lần tạo side effect nghiệp vụ.

## 24. Reconciliation sau timeout của side effect tài chính

Một quy trình đối soát nên ưu tiên **nguồn trạng thái có thẩm quyền**:

1. Truy vấn local payment operation và provider reference nếu có.
2. Tra provider bằng merchant reference/idempotency key hoặc API hỗ trợ theo contract.
3. Đối chiếu **provider account, tenant/order mapping, amount, currency, trạng thái và thời gian**.
4. Nếu thành công được xác minh, áp state transition bền vững có chống lặp.
5. Nếu provider xác nhận thất bại, cập nhật trạng thái theo policy.
6. Nếu vẫn không rõ, tiếp tục trạng thái chờ với retry budget/schedule giám sát; có thể đưa vào manual review có kiểm soát.
7. Ghi audit người/worker quyết định, evidence ID và các side effect đã xảy ra.

**Không nên “bù trừ” một giao dịch chưa rõ bằng lệnh refund tự động** nếu chưa xác minh đã thu tiền và đối tượng cần refund. Hành động bù trừ cũng là side effect mới, cần quyền, idempotency và state machine riêng.

## 25. Cancellation: dừng chờ không đồng nghĩa hủy side effect

Client đóng trình duyệt hoặc hủy HTTP request; gateway có thể truyền cancellation xuống service qua RPC. Nhưng server hoặc provider có thể:

- Đã commit DB.
- Đã tạo job ở queue.
- Đã gửi email hoặc thanh toán.
- Đang ở giai đoạn không thể hủy ngay.
- Không hỗ trợ cancel hoặc chỉ hỗ trợ best-effort.

### Hai kiểu hủy cần phân biệt

| Hành động | Ý nghĩa | Bằng chứng cần kiểm tra |
| --- | --- | --- |
| Hủy chờ phản hồi | Client ngừng đợi/network call bị abort | Không chứng minh provider ngừng xử lý |
| Hủy operation nghiệp vụ | Yêu cầu chuyển sang CANCELLED theo contract | Server xác nhận trạng thái và side effect có thể đảo ngược hay không |

Nếu một job đã bắt đầu export dữ liệu, việc đặt `CANCELLED` trong DB không tự làm mất các file đã tạo hoặc link đã cấp. Cần cleanup, hạn dùng capability và kiểm soát side effect.

### Tránh “cleanup” bằng quyền rộng

Khi timeout, không tự xóa tất cả object theo prefix không được xác minh hoặc hoàn tác mọi giao dịch của một tenant. Cleanup cũng phải có authorization, resource scope và idempotency.

## 26. Timeout/retry trong streaming và upload lớn

Streaming khác với request JSON ngắn. Một client tải file có thể bị ngắt sau khi nhận 80% dữ liệu; retry toàn bộ có thể lãng phí bandwidth, còn resume sai có thể ghép dữ liệu từ phiên bản khác.

### Các yếu tố thiết kế

- Đặt **idle timeout** và **overall deadline** riêng nếu cần.
- Giới hạn kích thước, số byte, tốc độ, concurrency và thời gian.
- Nếu hỗ trợ resume/range request, ràng buộc **resource version/ETag** để không ghép các phiên bản khác nhau.
- Kiểm tra authorization ở mỗi lượt tải/resume theo mô hình capability được chọn.
- Không cho một token upload/resume của tenant A dùng cho object B.
- Upload multipart phải có operation ID, ownership, cleanup và expiry.
- Không tiếp tục ghi file tạm sau khi principal đã mất quyền nếu policy yêu cầu kiểm lại.
- Không log hoặc cache bản đầy đủ của stream nhạy cảm ngoài phạm vi cho phép.

**Một retry tải dữ liệu không nên vô tình tạo quyền mới**, signed URL lâu hạn hoặc public object để “tăng tỷ lệ thành công”.

## 27. Retry và cache kết quả authorization

Một hệ thống có thể cache `ALLOW` để giảm latency. Tuy nhiên, dùng chung `allowed[userId] = true` là không đủ, nhất là khi retry vào **resource khác** hoặc khi role đã bị thu hồi.

### Cache key và thời hạn

Các thuộc tính có thể ảnh hưởng quyết định:

- Principal/workload identity.
- Tenant và role/membership đáng tin.
- Action và resource ID.
- Resource owner, classification, version.
- Policy version, grant/approval ID.
- Thời điểm/expiry của token hoặc capability.
- Thuộc tính ngữ cảnh (môi trường, rủi ro) theo policy.

Không nhất thiết mọi hệ thống cần đưa hết vào một key; lựa chọn phụ thuộc mô hình authorization. Nhưng **không cache ALLOW chung cho mọi object chỉ vì user đã từng được phép ở một request**.

### Khi policy service timeout

- Không coi **cache miss** là `ALLOW`.
- Không dùng một quyền đã hết hạn như giấy phép mới.
- Có thể cho phép một số hoạt động read-only dựa trên chính sách cache được thiết kế rõ, với TTL/scope được đánh giá; không áp dụng tùy tiện cho tác vụ đặc quyền.
- Với mutation nhạy cảm, thiếu chứng cứ quyền hợp lệ thì không thực hiện side effect.
- Theo dõi circuit breaker của policy service riêng với authorization; circuit breaker không phải permission.

## 28. Retry theo tenant và tài nguyên: tránh gây DoS dây chuyền

Một tenant gửi nhiều request lỗi đến provider, hệ thống tự retry, làm đầy connection pool và queue. Tenant khác bị tăng latency mặc dù không gây ra lỗi.

### Giảm blast radius

- Concurrency limit theo tenant/action/dependency.
- Retry budget theo tenant hoặc workload class.
- Bulkhead cho user API so với admin/compliance jobs.
- Queue backlog limit, time-to-live, deadline và dead-letter handling.
- Quota riêng cho thao tác đắt đỏ như export, OCR, AI inference.
- Cắt retry đối với lỗi vĩnh viễn, và thận trọng khi provider quá tải.
- Metrics cho **amplification factor** và tác động ở dependency sâu.
- Kế hoạch giảm chức năng an toàn, ví dụ tạm dừng thao tác tạo payment mới nhưng vẫn cho xem lịch sử giao dịch đã cấp quyền.

**Rate limit và retry budget không thay authorization.** Một request duy nhất gửi nhầm dữ liệu tenant B vẫn là vi phạm bảo mật.

## 29. Timeout, retry và clock

Đặt deadline và thời gian hết hạn sai cách có thể tạo lỗi khó phát hiện.

### Monotonic clock cho elapsed time

Đối với **thời gian trôi qua trong cùng tiến trình**, dùng monotonic clock khi runtime hỗ trợ để tránh ảnh hưởng của việc đồng hồ hệ thống đổi. Ví dụ, đo còn bao nhiêu mili giây trước deadline của một operation đang chạy.

### Wall clock cho expiry liên hệ nhiều hệ thống

Token `exp`, timestamp webhook, thời hạn grant hoặc giá trị `Retry-After` theo thời gian tuyệt đối cần đồng hồ thực phù hợp và xử lý độ lệch đồng hồ. Đồng bộ thời gian đáng tin là một phần của vận hành.

### Deadline truyền qua mạng

Một process không thể truyền thẳng giá trị từ monotonic clock của mình và giả định process khác dùng cùng gốc. Thường cần:

- Chuyển ngân sách thời gian còn lại được chấp nhận hoặc một deadline có biểu diễn thời gian chung theo RPC framework.
- Giới hạn phía nhận để caller không tự yêu cầu thời gian xử lý vô hạn.
- Tính toán lại tại mỗi hop và chừa thời gian cho cleanup/response.
- Chú ý clock skew và độ trễ mạng.

**Đừng dùng một timeout tĩnh lớn cho mọi thao tác** khi mục tiêu nghiệp vụ và tác hại side effect khác nhau.

## 30. Không để timeout che giấu lỗi cấu hình và lỗi chính sách

Các lỗi thường **không nên được giải quyết bằng retry**:

- Certificate sai hostname hoặc TLS chain không được tin.
- Token không đúng audience, không đủ scope hoặc hết quyền.
- Destination không nằm trong allowlist.
- Payload vi phạm schema hoặc chứa resource ngoài tenant.
- Operation bị cấm theo policy/domain state.
- Secret đã bị revoke.
- Client gọi sai API version hoặc sai tham số bắt buộc.
- Provider trả lỗi nghiệp vụ vĩnh viễn.

Retry liên tục với lỗi này có thể:

- Che dấu nguyên nhân cần sửa.
- Làm đầy log và dashboard.
- Gây account lockout hoặc rate limit.
- Tạo spam tới đối tác.
- Khiến developer bật một cơ chế **fail-open** hoặc dùng token admin để “sửa nhanh”.

Một hệ thống an toàn **phân biệt transient failure và permanent/security failure**, trả lỗi/telemetry đủ cho vận hành nhưng không tiết lộ secret hoặc thông tin nhạy cảm cho caller không có quyền.

## 31. Observability: đo operation, không chỉ request

Một lần thanh toán có thể có 4 attempts nhưng chỉ một side effect. Nếu log chỉ ghi status của attempt cuối, đội vận hành khó chứng minh sự thật.

| Trường hoặc metric | Mục đích |
| --- | --- |
| `operationId` | Định danh ý định nghiệp vụ xuyên attempts |
| `requestId`/`traceId` | Theo dõi request và các hop |
| `attemptNumber`/`attemptCount` | Phát hiện amplification |
| `actorId`/`workloadIdentity` | Ai yêu cầu và ai thực thi |
| `tenantId`/`resourceId` | Phạm vi tác động, không cần raw PII |
| `authzDecision`/policy version | Có đủ quyền ở thời điểm phù hợp không |
| `deadlineRemainingMs` | Tại sao dừng trước khi retry |
| `timeoutPhase` | DNS/connect/TLS/write/headers/read/overall |
| `retryReason` | Vì sao chọn thử lại |
| `backoffMs`/`Retry-After` | Áp lực tải và tuân thủ hợp đồng |
| `idempotencyOperationRef` | Liên kết side effect chống lặp |
| `providerIntentId`/`jobId` | Đối soát kết quả |
| `outcome` | SUCCEEDED/FAILED/UNKNOWN/PENDING |
| `reconciliationLag` | Độ trễ giải quyết trạng thái chưa rõ |

### Bảo vệ dữ liệu trong log

Không ghi plaintext access token, API key, raw webhook signature secret, full payment body, PII không cần, signed URL hoặc nội dung file. Correlation ID phải đủ dùng điều tra mà không biến log thành **kênh rò dữ liệu**.

Cần audit kết quả nghiệp vụ **riêng với telemetry transport**: một trace ghi timeout chưa chứng minh payment đã thất bại.

## 32. Threat model cho timeout/retry

Có thể dùng các tình huống theo STRIDE kết hợp failure injection:

| Nguy cơ | Đường tấn công/lỗi | Biện pháp |
| --- | --- | --- |
| **Spoofing** | Retry dùng token sai account/tenant | Binding identity, token cache scoped, audience check |
| **Tampering** | Payload đổi giữa attempts nhưng dùng chung key | Fingerprint request, immutable operation record |
| **Repudiation** | Không truy ra lệnh nào tạo giao dịch | Operation ID, attempt/audit correlation |
| **Information disclosure** | Redirect retry mang bearer token đến host lạ | TLS/host/egress policy, không forward secret |
| **DoS** | Retry storm, queue redelivery, backoff không jitter | Bounded retries, budget, bulkhead, breaker |
| **Elevation of privilege** | Fallback admin key khi 403/timeout | Không mở quyền, kiểm tra authz ở đường thực thi |
| **Replay** | Webhook/job cũ thực thi lại sau revoke | Signature/freshness/inbox/idempotency, scoped job grant |
| **Consistency failure** | Timeout sau provider commit gây thanh toán đôi | Stable operation ID, provider idempotency, reconcile |

### Một câu hỏi security review

> Nếu kẻ tấn công có thể kích hoạt **nhiều lần timeout hoặc retry** bằng cách gửi các request hợp lệ nhưng chậm/khó xử lý, họ có thể làm lộ dữ liệu, chiếm tài nguyên hoặc khiến hệ thống thực hiện tác vụ ngoài quyền không?

Đừng chỉ kiểm thử trường hợp server phản hồi `200`. Kiểm thử cả **mất response sau commit**, thay đổi scope và redelivery.

## 33. Ma trận kiểm thử chấp nhận

| Kịch bản | Kết quả cần chứng minh |
| --- | --- |
| GET dữ liệu hợp lệ gặp lỗi mạng tạm thời | Có thể retry trong deadline; authorization vẫn đúng |
| User A gọi order của tenant B | DENY, không gọi provider dù có retry |
| Provider timeout sau khi đã tạo intent | Operation chuyển UNKNOWN/PENDING; không tạo intent thứ hai ngoài contract |
| Client retry cùng idempotency key/payload | Cùng business operation, không nhân side effect |
| Cùng key nhưng payload khác | Conflict, không tái sử dụng kết quả sai scope |
| Client/gateway/SDK đều bật retry | Attempts không bị nhân vượt budget |
| Provider trả 429 + Retry-After hợp lệ | Tôn trọng policy và deadline, không retry dồn |
| Provider trả 503 liên tục | Bounded backoff/jitter; breaker/backpressure hoạt động |
| HTTP 403 | Không retry bằng admin credential |
| Token hết hạn | Refresh đúng audience/scope nếu được phép; không tự nâng quyền |
| TLS certificate sai | Không kết nối plaintext hoặc bỏ xác minh |
| HTTP redirect sang host lạ | Không gửi token/PII tới host không được phê duyệt |
| Payload response sai schema | Không suy ra success, không mass-assign dữ liệu |
| Webhook thiếu/chữ ký sai | Không áp payment state, không fulfill |
| Webhook hợp lệ gửi hai lần | Không fulfill hai lần |
| Webhook đúng chữ ký nhưng sai amount/account | Không cập nhật order khác |
| Event đến sai thứ tự | State machine không ghi đè trạng thái sai |
| Worker crash sau provider side effect | Redelivery không tạo operation mới |
| Job grant hết hạn trước retry | Không thực hiện ngoài mô hình quyền |
| User bị revoke trong lúc request đang chạy | Xử lý theo policy, không mở scope |
| In-process mutex dưới nhiều replicas | Test phát hiện thiếu atomic DB/claim nếu có |
| Retry budget của tenant A cạn | Không chiếm toàn bộ quota của tenant B |
| Policy service timeout | Không tự ALLOW |
| Upload stream dừng giữa chừng | Không trả file sai phiên bản hoặc rò object khác |
| Client cancel sau khi gửi request | Side effect được theo dõi, không giả định đã rollback |
| Signed URL hết TTL | Không dùng được ngoài hạn theo contract |
| Log nhiều retry | Không lộ token hoặc dữ liệu nhạy cảm |
| Luồng hợp lệ khi dependency khỏe | Hoàn tất đúng, latency/chi phí trong mục tiêu |

### Given–When–Then

```gherkin
Scenario: Timeout sau side effect không tạo thanh toán đôi
  Given order O1 của tenant A có payment operation OP1
  And provider đã tạo intent cho OP1 nhưng phản hồi bị mất
  When client retry thanh toán bằng cùng operation và idempotency key
  Then service không tạo một operation độc lập ngoài hợp đồng
  And kết quả provider được tra cứu hoặc đối soát an toàn

Scenario: Retry không mở rộng quyền của caller
  Given user A không có payment.refund trên payment P
  When yêu cầu refund trả HTTP 403 hoặc policy timeout
  Then service không thử lại bằng admin token
  And không có lệnh refund được gửi tới provider

Scenario: Redirect không làm lộ credential
  Given outbound client giữ token chỉ dành cho provider X
  When provider X trả redirect sang host ngoài allowlist
  Then client không gửi token đến host đó
  And request được chặn theo destination policy

Scenario: Webhook trùng không giao hàng hai lần
  Given event E hợp lệ đã đánh dấu payment P thành công
  And fulfillment của order O đã được tạo
  When cùng event E được gửi lại
  Then trạng thái vẫn hợp lệ
  And không tạo fulfillment trùng ngoài contract

Scenario: Deadline ngăn retry quá lâu
  Given operation chỉ còn 100 ms trước deadline
  And attempt tiếp theo cần timeout/backoff vượt 100 ms
  When retry policy đánh giá khả năng thử lại
  Then không khởi tạo attempt không đủ ngân sách
  And trả trạng thái thích hợp thay vì giữ request vô hạn

Scenario: Một tenant không thể gây retry storm cho mọi tenant
  Given tenant A có nhiều request thất bại tạm thời
  And tenant B có các thao tác hợp lệ
  When retry budget của A cạn
  Then không tiếp tục retry vượt budget của A
  And giới hạn tải tránh ảnh hưởng không cần thiết tới B
```

**Kiểm tra trạng thái thực tế** ở database, queue, provider sandbox, object storage và audit. Một API trả `504` nhưng đã thu tiền hai lần là thất bại; một API trả `403` sau khi gửi refund cũng là thất bại.

## 34. Fault injection cho các điểm khó tái hiện

Trong môi trường kiểm thử/sandbox, có thể giả lập:

```text
A. DNS timeout trước khi thiết lập kết nối.
B. TCP connect timeout.
C. TLS handshake thất bại do certificate không hợp lệ.
D. Request body gửi xong, server chưa trả response.
E. Provider commit side effect rồi cắt response.
F. Gateway timeout trước khi downstream hoàn thành.
G. SDK và gateway cùng retry tạo amplification.
H. Provider trả 429 kèm Retry-After dài hơn deadline.
I. Broker redeliver sau khi worker gọi provider nhưng chưa ack.
J. Webhook event đến lặp và sai thứ tự.
K. User mất quyền trong khi operation ở hàng đợi.
L. Token hết hạn hoặc bị revoke trước attempt mới.
M. Cache/connection pool trộn tenant giữa hai retries.
N. Circuit breaker mở trong khi operation đang UNKNOWN.
O. Một worker cũ tiếp tục xử lý sau khi lease hết hạn.
P. Client cancel trong khi provider đã nhận request.
```

Với mỗi vị trí, trả lời:

- **Operation ID** có giữ nguyên không?
- Có giới hạn attempts/deadline và backoff hợp lý không?
- Có side effect nào đã xảy ra trước lỗi?
- Có risk cross-tenant, token leak, privilege escalation không?
- Có thể đối soát trạng thái chưa rõ và khôi phục an toàn không?
- Lỗi được phân loại, audit và quan sát như thế nào?

**Không tạo lỗi thật trên production payment hoặc data nhạy cảm chỉ để thử retry.** Dùng sandbox/fault injection có kiểm soát và test network trong môi trường phù hợp.

## 35. ADR mẫu: chính sách timeout và retry cho thanh toán

```text
Title:
  Bounded retry and reconciliation for payment operations.

Context:
  Checkout API calls an external payment provider.
  Client, gateway and SDK previously retried independently.
  A provider timeout may happen after payment intent creation.

Security invariants:
  - User cannot pay/refund outside authorized order/tenant.
  - One business payment operation cannot multiply side effects
    merely because of retry.
  - TLS, audience, destination and token scope remain enforced.
  - Unknown result must not be converted to success or failure.
  - Webhook duplicate/out-of-order must not double-fulfill.
  - Tenant A cannot consume all retry capacity of tenant B.

Decision:
  - Create durable payment operation before provider side effect.
  - Bind operationId/key to tenant, actor, action, order and payload.
  - Provider adapter owns bounded retry; disable conflicting
    gateway/SDK retries when possible.
  - Use overall deadline, per-attempt timeout, exponential
    backoff with jitter and retry budget.
  - Retry only transient failure and idempotent operations
    according to the provider's actual contract.
  - Record UNKNOWN when provider outcome is uncertain.
  - Reconcile via stable reference and verified provider state.
  - Verify webhook signature/freshness, mapping, state and dedup.
  - No authz bypass/admin fallback; strict TLS and fixed origin.
  - Audit operation and attempts without secrets or excessive PII.

Alternatives:
  A. Retry every failed HTTP request immediately.
  B. Never retry anything and return 500 to client.
  C. Durable operation + bounded retry + idempotency/reconcile.

Chosen:
  C. A causes duplication and overload; B cannot resolve
  ambiguous provider results and worsens user experience.

Tradeoffs:
  Extra operation state, reconciliation workers and monitoring.
  More complex tests and provider contract dependency.
  Better control of data, availability, blast radius and side effects.

Acceptance:
  Lost response after commit does not duplicate payment.
  403 never triggers privilege escalation.
  Retry amplification stays within configured budget.
  Webhook replay and wrong tenant do not cause fulfillment.
  Valid checkout still completes under normal conditions.
```

Một ADR đầy đủ phải ghi **giá trị timeout thực nghiệm**, lớp sở hữu retry, khả năng idempotency thực tế của provider, TTL của key, quy trình manual review và rủi ro còn lại. Không nên chốt số giây chỉ bằng cảm tính.

## 36. Quy trình triển khai chính sách retry an toàn

### Bước 1 — Kiểm kê các operation và dependency

Liệt kê tất cả HTTP/gRPC client, gateway, SDK, worker, webhook, DB transaction, queue và external side effect. Với mỗi đường, xác định nơi retry đang được bật.

### Bước 2 — Phân loại ngữ nghĩa và side effect

Đánh dấu:

- Read-only hay mutation?
- Idempotent theo contract hay chưa?
- Side effect có thể đảo ngược không?
- Ai là source of truth?
- User/tenant/resource nào bị ảnh hưởng?
- Nếu response mất sau commit, có cách đối soát không?

### Bước 3 — Viết invariants bảo mật

Ví dụ “Không thanh toán hai lần một order vì retry” và “Không dùng token tenant B cho attempt của tenant A”. Viết test âm tính trước khi thay policy.

### Bước 4 — Thiết kế deadline và owner của retry

Chọn end-to-end budget dựa trên SLO, thống nhất một lớp sở hữu retry và tránh nhân retries. Nếu cần bất đồng bộ, tạo operation/job có trạng thái bền vững.

### Bước 5 — Thiết kế idempotency

Đặt định danh operation, fingerprint, unique constraint, trạng thái và TTL; quyết định khi key trùng payload, khi request đang chạy, khi record hết hạn.

### Bước 6 — Giới hạn quyền và đích giao tiếp

Dùng credential đúng provider/account/action, TLS và certificate validation, host allowlist/egress, response validation; không forward secret theo redirect.

### Bước 7 — Thêm backoff, jitter, budget và overload controls

Giới hạn attempts, deadline, concurrency, Retry-After, breaker/bulkhead; theo dõi retry amplification theo tenant và endpoint.

### Bước 8 — Xử lý UNKNOWN và reconciliation

Không coi timeout là rollback. Xây cơ chế tra provider, webhook verification, idempotent state transition, audit và xử lý thủ công có quyền khi cần.

### Bước 9 — Kiểm thử lỗi và cạnh tranh

Tiêm lỗi trước/sau side effect; test redelivery, concurrent retries, revoke, token expiry, wrong tenant, redirect, TLS failure và quota.

### Bước 10 — Triển khai và theo dõi

Rollout theo phần, đo attempts per operation, unknown outcome rate, duplicate prevention, reconciliation lag, tải dependency và lỗi authz. Có rollback **không đưa hệ thống trở lại retry vô hạn hoặc admin fallback**.

## 37. Những ngộ nhận thường gặp

**“Timeout chứng minh server chưa nhận request.”** Sai. Request có thể đã được xử lý và response bị mất.

**“Retry càng nhiều thì hệ thống càng sẵn sàng.”** Không khi dependency đang quá tải hoặc mỗi lớp nhân số attempts; retry storm có thể gây outage.

**“Có exponential backoff là đủ.”** Cần jitter, bounded attempts, deadline, retry budget và kiểm soát idempotency.

**“POST không bao giờ được retry.”** Có thể retry nếu operation có hợp đồng idempotency/reconciliation thích hợp; không được mặc định mọi POST đều an toàn.

**“GET luôn an toàn dù implementation làm gì.”** Một GET có side effect như capture tiền là lỗi thiết kế; method name không cứu được implementation sai.

**“PUT/DELETE idempotent nghĩa là chẳng bao giờ có tác dụng phụ lặp.”** Ngữ nghĩa dự định là idempotent, nhưng notification, audit, external side effect vẫn phải được thiết kế đúng.

**“HTTP 500 nghĩa là operation đã rollback.”** Không; side effect trước lỗi có thể đã xảy ra.

**“HTTP 200 nghĩa là thanh toán đã thành công.”** Không nhất thiết; body có thể báo `PENDING` hoặc một trạng thái chưa cuối.

**“Idempotency key là bằng chứng có quyền.”** Không; vẫn cần authentication và object-level authorization.

**“Chỉ cần UUID mới mỗi retry để tránh trùng.”** Làm vậy tạo nhiều operation mới; phải dùng key ổn định cho cùng ý định.

**“Transaction DB bao phủ email và API đối tác.”** Không; cần outbox, idempotency hoặc đối soát cho side effect ngoài DB.

**“Có broker exactly-once là provider cũng exactly-once.”** Không thể suy ra exactly-once effect bên ngoài chỉ từ delivery guarantee nội bộ.

**“Mất quyền thì retry bằng admin credential.”** Đây là đường nâng quyền; lỗi quyền không phải lỗi transient cần bỏ qua.

**“TLS lỗi thì tắt certificate validation tạm.”** Làm yếu xác thực endpoint và có thể lộ secret; cần sửa cấu hình đúng.

**“Mọi 429/503 đều retry ngay.”** Retry-After/backoff và budget là cần thiết; với deadline hết, phải dừng.

**“Client cancel tức server hủy giao dịch.”** Cancellation thường best-effort; side effect có thể tiếp tục.

**“Request-local timeout đủ cho toàn hệ thống.”** Nhiều hop có thể có timeout khác nhau và retries ở mỗi lớp; cần end-to-end budget.

**“Signed URL hết hạn ở client nghĩa là stream cũ bị ngắt lập tức.”** TTL/capability không bảo đảm ngắt mọi kết nối đang hoạt động; phải kiểm tra contract storage và mức nhạy cảm.

**“Một rate limit cho mọi tenant là công bằng.”** Một tenant lỗi nhiều có thể chiếm retry budget; cần isolation phù hợp.

## 38. Bài tập tình huống

### Tình huống A — Mất response sau khi thu tiền

Client gửi request thanh toán với `opId=O1`, provider đã tạo intent nhưng response bị cắt. Backend retry với `opId=O2`.

*Yêu cầu:* xác định nguyên nhân tạo trùng; thiết kế operation record, stable key, trạng thái UNKNOWN và đối soát. Phân biệt thời điểm provider có thể đã xử lý.

### Tình huống B — Gateway và SDK cùng retry

Một request đi qua ba service, mỗi service có tối đa 3 attempts. Tất cả gửi tới một provider đang trả 503.

*Yêu cầu:* tính mức amplification tối đa theo cách các lớp tổ chức, đề xuất lớp sở hữu retry, retry budget, jitter và deadline đầu cuối.

### Tình huống C — Retry sau HTTP 403

Service user-facing nhận 403 từ partner rồi tự động thử lại bằng key có quyền admin để “giảm lỗi”.

*Yêu cầu:* phân tích privilege escalation, thiết kế policy phân biệt authentication/authorization và cách xử lý token hết hạn mà không mở scope.

### Tình huống D — Webhook đến trùng

Provider gửi event `payment.succeeded` hai lần do không nhận ack, hai worker cùng tạo shipment.

*Yêu cầu:* thiết kế inbox/idempotent fulfillment, unique constraint, mapping order, ack và test concurrent delivery.

### Tình huống E — Provider trả 429

Provider trả `429 Retry-After: 30`, nhưng deadline của request còn 2 giây. SDK vẫn ngủ 30 giây trong HTTP request.

*Yêu cầu:* giải thích cách tuân thủ budget, chuyển sang operation bất đồng bộ hoặc trả trạng thái chờ, giới hạn bộ nhớ/kết nối.

### Tình huống F — Redirect làm lộ token

API đối tác trả redirect sang một host ngoài. HTTP client tự forward header `Authorization`, rồi retry khi đích mới chậm.

*Yêu cầu:* đánh dấu trust boundary, thiết kế allowed destinations, TLS, credential scoping, redirect và egress.

### Tình huống G — Job bị replay sau revoke

Một export job được tạo khi user có quyền; người dùng bị thu hồi quyền trước khi DLQ replay. Worker dùng credential đọc mọi tenant.

*Yêu cầu:* so sánh recheck at execution với durable scoped grant, đề xuất timeout/TTL và kiểm chứng không lộ dữ liệu.

### Tình huống H — Stream tải file có khả năng resume

Client nhận 80% file D1, sau đó kết nối đứt. Trong lúc đó D1 được thay nội dung và quyền user đổi.

*Yêu cầu:* thiết kế authorization mỗi lần tải, ETag/version, Range/If-Range, token/capability TTL và chính sách khi quyền bị thu hồi.

### Tình huống I — Token cache nhầm account

Hai tenant gọi cùng đối tác. Retry logic lấy `lastProviderToken` trong singleton; tenant A có thể dùng token tenant B.

*Yêu cầu:* thiết kế credential cache theo tenant/provider/account/audience/scope; thêm test hai request xen kẽ.

### Tình huống J — Policy timeout nhưng vẫn giao dịch

Policy service không phản hồi. Service thanh toán bắt lỗi và cho phép để “hệ thống vẫn chạy”.

*Yêu cầu:* giải thích fail-open, đưa ra trạng thái trả về, retry xác minh policy có giới hạn và không side effect khi chưa có ALLOW.

### Tình huống K — Hủy request sau khi tạo job

Client đóng trình duyệt sau khi backend đã enqueue job gửi email. Worker tiếp tục gửi, nhưng user nghĩ thao tác đã hủy.

*Yêu cầu:* phân biệt cancel response với cancel operation, thiết kế job state, expiry và quyền hủy, idempotency và thông báo trạng thái.

### Tình huống L — Retry storm làm ngẽn tenant khác

Tenant A gửi các yêu cầu API ngoài hay timeout, tạo nhiều attempts; tenant B có request bình thường nhưng dùng chung connection pool.

*Yêu cầu:* đề xuất retry budget per tenant, bulkhead, concurrency limit, backpressure và metric đánh giá mức ảnh hưởng.

## 39. Checklist review timeout/retry trước triển khai

1. Đã xác định **business operation**, network request, attempt và external side effect là các khái niệm riêng chưa?
2. Với mỗi API, đã phân loại side effect, khả năng retry và nguồn trạng thái có thẩm quyền chưa?
3. Khi timeout xảy ra sau khi request gửi, hệ thống có tránh suy ra “server chưa làm gì” không?
4. Có overall deadline và ngân sách thời gian qua các hop không?
5. Timeout DNS/connect/TLS/write/read/idle và total có được hiểu đúng theo HTTP client/proxy thực tế không?
6. Streaming có idle timeout **và** tổng thời gian/size limit phù hợp không?
7. Retry có owner rõ giữa client, gateway, BFF, service, SDK và worker không?
8. Đã chặn **retry amplification** do nhiều lớp tự retry chưa?
9. Có max attempts, deadline, retry budget, backoff cap và jitter không?
10. HTTP status và lỗi transport có được phân loại theo **semantics của operation** không?
11. Có phân biệt lỗi permanent/authz/TLS với lỗi transient để không retry mù không?
12. `401`/`403` có tuyệt đối không kích hoạt fallback sang token admin không?
13. Token/certificate/destination/audience/scope có được xác minh qua mọi attempt và redirect không?
14. Retry/failover có nguy cơ SSRF, credential leak hoặc downgrade HTTPS không?
15. Một operation side effect có **idempotency key ổn định** qua retries không?
16. Key có gắn principal, tenant, action, resource, payload fingerprint và retention phù hợp không?
17. Retry cùng key khác payload có bị từ chối thay vì dùng nhầm kết quả không?
18. Nếu provider không hỗ trợ idempotency, đã xác định cách đối soát và rủi ro còn lại chưa?
19. Database có unique/conditional update hoặc transaction bảo vệ concurrent attempts không?
20. Side effect ngoài DB có trạng thái `UNKNOWN/PENDING` khi chưa biết kết quả không?
21. Outbox/inbox/consumer có xử lý duplicate, redelivery và crash đúng contract không?
22. Webhook có xác minh nguồn/chữ ký/freshness và mapping đúng tenant/order/amount không?
23. Event sai thứ tự có được xử lý bằng state machine và đối soát không?
24. Job retry sau revoke có tuân thủ mô hình recheck hoặc scoped durable grant không?
25. Worker có broker ACL, trusted job record, IAM/DB role tối thiểu và idempotency không?
26. Circuit breaker có giảm tải nhưng không tự bỏ policy hoặc xác nhận success giả không?
27. Bulkhead/quota/retry budget có ngăn một tenant làm cạn tài nguyên tenant khác không?
28. Client cancellation có được phân biệt với việc server/provider đã thực sự hủy operation không?
29. File streaming/resume có resource version, quyền và capability TTL phù hợp không?
30. Metrics/audit có trace được attempts theo operation mà không lộ token/PII không?
31. Test có mô phỏng mất response **sau provider commit**, không chỉ lỗi trước gửi không?
32. Negative tests có xác minh **không nhân side effect, không mở quyền, không trộn tenant** ở DB, queue và sandbox đối tác không?
33. ADR có mô tả deadline, retry owner, idempotency contract, reconciliation, trade-off và rủi ro còn lại không?

## Ghi nhớ

- **Timeout chỉ giới hạn thời gian chờ; không phải bằng chứng bên nhận chưa xử lý hoặc đã rollback.**
- **Retry an toàn đòi hỏi hợp đồng nghiệp vụ:** idempotency, authorization, trạng thái có thẩm quyền và đối soát khi kết quả chưa rõ.
- **Giới hạn mọi lần thử:** end-to-end deadline, per-attempt timeout, max attempts, backoff, jitter và retry budget.
- **Không khuếch đại lỗi:** phối hợp retry giữa gateway, service, SDK, broker và worker; bảo vệ dependency và tenant khác bằng breaker, bulkhead, backpressure.
- **Giao tiếp phải vẫn an toàn:** TLS/certificate, đúng endpoint, audience, token scope và dữ liệu; không fallback admin/plaintext hoặc gửi credential theo redirect lạ.
- **Queue, webhook và external API có thể lặp/sai thứ tự:** dùng state machine, trusted job, signature, mapping và idempotency tại điểm side effect.
- **Fail securely:** không có ALLOW rõ ràng hoặc kết quả nghiệp vụ chưa xác minh thì không tự cấp quyền hay đánh dấu thành công.
- **Bằng chứng quan trọng nhất là kiểm thử failure:** cắt response sau commit, buộc retries đồng thời, replay event, revoke quyền và đo tác dụng thực tế.

Khi review một kiến trúc, hãy hỏi: **“Nếu đối tác đã thực hiện thao tác nhưng phản hồi bị mất, request này được gửi lại từ ba lớp khác nhau trong khi quyền user đổi, hệ thống có vẫn bảo đảm không nhân đôi side effect, không mở quyền và có thể đối soát kết quả không?”** Câu trả lời đúng cần chỉ ra **operation ID, điểm kiểm tra quyền, deadline/budget, cơ chế idempotency, trạng thái UNKNOWN và các negative tests** — không chỉ là tùy chọn `retries: 3` trong HTTP client.
