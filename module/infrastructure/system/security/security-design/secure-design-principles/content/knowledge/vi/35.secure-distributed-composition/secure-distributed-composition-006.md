# Failure mode trong distributed call

## 1. Mục tiêu bài học và bối cảnh

Một lời gọi hàm nội bộ thường trả kết quả hoặc ném lỗi trong cùng tiến trình. Ngược lại, **distributed call** đi qua mạng, proxy, identity service, message broker hoặc các dịch vụ thuộc những miền quản lý khác nhau. Caller có thể không biết callee đã xử lý xong hay chưa ngay cả khi kết nối đã bị ngắt. Sự bất định này là nguồn gốc của nhiều lỗi bảo mật, sai lệch dữ liệu và sự cố dây chuyền.

Bài học thuộc chương **Secure distributed composition**, trong module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. Phạm vi module là vận dụng các nguyên tắc **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và xử lý lỗi theo hướng bảo vệ hệ thống**, đồng thời xác định ranh giới tin cậy, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước khi triển khai.

Sau bài này, người học có thể:

- Phân biệt lỗi **không thực thi**, lỗi **có thể đã thực thi nhưng mất phản hồi**, lỗi **thực thi một phần** và lỗi **sai ngữ nghĩa** trong distributed call.
- Thiết kế timeout, deadline, retry, circuit breaker, bulkhead, rate limit và backpressure mà không biến sự cố mạng thành lỗi bảo mật.
- Chọn cơ chế **idempotency**, đối soát trạng thái, Saga hoặc xử lý bất đồng bộ thích hợp cho các thao tác có tác dụng phụ.
- Duy trì **security invariants** khi xác thực, phân quyền, định tuyến tenant hoặc dịch vụ phụ thuộc gặp lỗi.
- Kiểm thử các tình huống mất phản hồi, thực thi trùng, mất thứ tự, token hết hạn, lỗi policy engine và phục hồi sau sự cố bằng bằng chứng quan sát được.

**Tình huống mở đầu:** API đặt hàng gửi lệnh trừ tiền sang Payment Service. Payment Service hoàn tất ghi giao dịch nhưng gói phản hồi bị mất. Gateway trả timeout cho client; client thử lại và hệ thống gửi lệnh trừ tiền lần hai. Về mặt HTTP, cả hai lần gọi đều có thể kết thúc bằng “lỗi mạng”, nhưng về mặt nghiệp vụ **tiền đã có thể bị trừ một hoặc hai lần**. Nếu luồng retry bỏ qua bước xác thực để “khôi phục nhanh”, sự cố còn trở thành lỗ hổng bảo mật.

Nguyên tắc trọng tâm là: **lỗi quan sát được ở caller không đồng nghĩa thất bại của thao tác tại callee**, và **khôi phục một distributed call không được làm suy yếu xác thực, phân quyền hoặc tính toàn vẹn nghiệp vụ**.

## 2. Mô hình một lời gọi phân tán

Xét đường xử lý tạo đơn hàng:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as API Gateway
    participant O as Order Service
    participant P as Payment Service
    participant D as Payment DB
    C->>G: POST /orders (credential, idempotency key)
    G->>G: Xác thực + policy ingress
    G->>O: Lệnh tạo đơn (identity nội bộ)
    O->>P: charge(paymentIntent, idempotency key)
    P->>D: Ghi giao dịch
    D-->>P: COMMIT
    P--xO: Phản hồi thất lạc
    Note over O,P: Caller thấy timeout; trạng thái từ xa không chắc chắn
    O-->>G: PENDING / cần đối soát
    G-->>C: 202 + operation_id
```

Ở ranh giới **Order Service → Payment Service**, có nhiều thực thể và trạng thái:

- **Caller** gửi request và chỉ thấy kết quả ở phía mình.
- **Callee** có thể nhận, xử lý, ghi database hoặc gọi thêm dịch vụ khác.
- **Transport** (mạng, proxy, load balancer, TLS, HTTP/gRPC) có thể ngắt trước hoặc sau khi callee tạo tác dụng phụ.
- **Dependency bậc hai** (database, fraud detection, ngân hàng) có thể thành công/thất bại độc lập.
- **Trust boundary** xuất hiện khi chuyển identity, quyền, dữ liệu, token hoặc quyết định nghiệp vụ sang dịch vụ khác.

Một trace có thể chỉ ra request đi đến đâu, nhưng không thay thế bằng chứng giao dịch đã **commit** ở hệ thống nắm trạng thái có thẩm quyền.

### 2.1. Đừng đánh đồng ba loại kết quả

| Kết quả caller thấy | Điều có thể đã xảy ra tại callee | Hành vi an toàn |
| --- | --- | --- |
| Từ chối trước khi gửi | Chưa gửi request, không có tác dụng phụ từ lời gọi này | Trả lỗi phù hợp; ghi bằng chứng chặn theo chính sách |
| Kết nối thất bại trước khi truyền | Thường chưa xử lý, nhưng proxy/retry có thể làm suy luận phức tạp | Chỉ retry khi biết an toàn; giữ cùng request intent |
| Timeout/mất kết nối sau khi gửi | **Không biết** đã chạy/commit hay chưa | Đánh dấu trạng thái chưa xác định; truy vấn/đối soát bằng operation ID |
| HTTP 5xx | Có thể đã xử lý một phần hoặc hoàn tất trước khi lỗi phản hồi | Không tự suy là “chưa làm”; áp dụng idempotency và reconciliation |
| HTTP 4xx | Thường là lỗi contract/auth/policy, tùy ngữ nghĩa API | Không retry mù; sửa nguyên nhân, giữ nguyên chính sách quyền |
| HTTP 2xx | Callee tuyên bố đã xử lý theo hợp đồng | Xác minh contract và trạng thái cuối cho thao tác nhạy cảm |
| Trả 202 Accepted | Đã nhận việc, **chưa có kết quả cuối** | Theo dõi operation ID qua API/event có xác thực |

HTTP status không đủ để xác định tính nguyên tử giữa các hệ thống. Nếu hệ thống dùng gRPC, queue hoặc giao thức khác, cần quy định tương tự cho status, retry hint và semantics của acknowledgement.

## 3. Phân loại failure mode và tác động bảo mật

| Failure mode | Triệu chứng | Nguy cơ hệ thống và bảo mật | Thiết kế giảm rủi ro |
| --- | --- | --- | --- |
| **Crash-stop** | Dịch vụ đích ngừng giữa xử lý | Trạng thái dang dở, giữ khóa, không ghi audit | Transaction cục bộ, state machine bền vững, recovery |
| **Network timeout/partition** | Không nhận phản hồi | Caller retry gây tác dụng phụ lặp; không rõ trạng thái thật | Deadline, idempotency, đối soát theo ID ổn định |
| **Partial failure** | Một số bước thành công, bước khác thất bại | Đơn được tạo nhưng tiền chưa thu, hoặc ngược lại | Saga/compensation, trạng thái trung gian rõ |
| **Duplicate delivery** | Một message/request đến nhiều lần | Ghi/trừ tiền/cấp quyền nhiều lần | Dedup + idempotent transition tại nơi thực thi |
| **Out-of-order delivery** | Event cũ đến sau event mới | Trạng thái bị lùi; quyền đã thu hồi bị kích hoạt lại | Version/sequence, expected-state transition, kiểm tra freshness |
| **Stale read/cache** | Đọc quyết định cũ sau thay đổi | Token đã thu hồi hoặc quyền tenant cũ được chấp nhận | Giới hạn tuổi quyết định, revalidate thao tác nhạy cảm |
| **Retry storm** | Tải tăng khi dependency chậm | Từ một lỗi thành sự cố dây chuyền; cạn quota | Retry budget, jitter, circuit breaker, backpressure |
| **Dependency unavailable** | IAM/KMS/policy DB không sẵn sàng | Code fallback cho phép truy cập ngoài quyền | Fail securely; chỉ dùng fallback đã thẩm định và giới hạn |
| **Data/schema mismatch** | Message parse được nhưng hiểu sai | Mất tenant, đổi default thành public/approved | Validate schema/ngữ nghĩa; từ chối trạng thái chưa biết |
| **Clock skew/expiry** | Thời gian giữa node khác nhau | Token/lease hết hạn bị hiểu sai, replay window | Đồng bộ thời gian, kiểm tra hạn và leeway có giới hạn |
| **Lost acknowledgement** | Worker xử lý xong nhưng ack không tới broker | Message được phát lại | Ack sau commit, idempotency, checkpoint |
| **Compromised downstream** | Đích trả dữ liệu hoặc chỉ thị giả | Dùng callee làm nguồn ủy quyền sai, SSRF/data leak | Xác thực peer, validate output, quyền service tối thiểu |

Đánh giá từng mode cần nêu **hành động nghiệp vụ bị tác động**: đọc thông tin, chuyển tiền, cấp quyền, khóa tài khoản, phát hành artifact hay gửi email. Cùng một timeout có thể được retry tương đối an toàn với truy vấn đọc thuần túy, nhưng đặc biệt nguy hiểm với một hành động thay đổi trạng thái.

## 4. Định nghĩa security invariants trước khi chọn cơ chế resilience

**Security invariant** là điều luôn phải đúng bất kể dịch vụ chạy phiên bản nào, gọi lại bao nhiêu lần hoặc có lỗi mạng hay không.

Ví dụ với nền tảng thanh toán đa tenant:

1. **Xác thực đầu vào:** mỗi yêu cầu phát sinh tác dụng nghiệp vụ phải gắn với danh tính đã xác thực; lỗi IAM không biến request vô danh thành request hợp lệ.
2. **Phân quyền tại tài nguyên:** actor chỉ được thao tác tài nguyên của tenant/quyền được phép. Header `X-Tenant-ID` do client cung cấp không phải bằng chứng quyền.
3. **Tính duy nhất của ý định:** một payment intent được duyệt không thể bị ghi thành hai khoản thu chỉ vì HTTP retry hoặc event redelivery.
4. **Giới hạn amount và recipient:** giá trị tiền/tài khoản đích được ràng buộc với intent đã xác minh; caller không thể tái dùng idempotency key với payload khác.
5. **Chuyển trạng thái hợp lệ:** `PENDING → CONFIRMED` hoặc `FAILED` theo bằng chứng; timeout không được tự trở thành `FAILED` nếu phía ngân hàng có thể đã hoàn tất.
6. **Audit đủ tin cậy:** các quyết định phê duyệt và chuyển trạng thái quan trọng được ghi nhận với identity, operation ID và thời điểm; không log bí mật.
7. **Không rò rỉ qua lỗi:** response timeout, not-found và diagnostic không lộ sự tồn tại của tài nguyên tenant khác.

### 4.1. Bất biến được thực thi tại đâu?

```mermaid
flowchart LR
  C["Client"] --> G["Gateway: authn, rate limit"]
  G --> O["Order: ownership + intent"]
  O --> P["Payment: authz + idempotency"]
  P --> DB[("DB: unique constraint + transaction")]
  P --> X["Provider: stable idempotency key"]
  O --> E["Event processor: dedup + state checks"]
  POL["Policy source"] -.->|Decision được kiểm tra| O
  POL -.->|Decision được kiểm tra| P
```

Mỗi lớp bảo vệ một invariant tại nơi có **thông tin và thẩm quyền** để quyết định. Gateway không thể là lớp phân quyền duy nhất: Payment Service phải xác minh quyền của workload gọi nó và trạng thái payment intent; database phải có ràng buộc giúp ngăn ghi trùng khi hai worker chạy đồng thời.

## 5. Timeout, deadline và cancellation

**Timeout** giới hạn thời gian chờ một thao tác. **Deadline** là mốc thời gian tuyệt đối mà toàn bộ yêu cầu phải hoàn thành hoặc ngừng chờ. **Cancellation** báo cho các tác vụ con ngừng làm việc khi kết quả không còn cần thiết. Ba cơ chế giúp bảo vệ tài nguyên nhưng **không tự hoàn tác tác dụng phụ đã xảy ra**.

### 5.1. Ngân sách thời gian end-to-end

Giả sử yêu cầu có mục tiêu tối đa **2 giây**. Gateway không nên chờ Order Service 2 giây, Order Service lại chờ Payment 2 giây và Payment tiếp tục chờ provider 2 giây. Khi đó request tổng thể có thể vượt xa giới hạn mong muốn.

Thiết kế nên:

- Truyền **deadline còn lại** giữa các hop đáng tin cậy, có chặn giá trị quá lớn hoặc bất hợp lý do caller đưa vào.
- Dành ngân sách cho auth, database, network, kiểm tra kết quả và phản hồi.
- Dừng tạo lời gọi mới nếu thời gian còn lại không đủ; không tự kéo dài deadline vì gặp lỗi.
- Dùng timeout riêng cho connect, TLS handshake và response nếu thư viện hỗ trợ.
- Giới hạn concurrency khi nhiều request cùng chờ dependency chậm.

Ví dụ phân bổ chỉ để minh họa:

| Công đoạn | Budget tối đa | Khi vượt ngân sách |
| --- | --- | --- |
| Gateway xác thực và route | 150 ms | Từ chối hoặc trả lỗi có phân loại; không bỏ qua auth |
| Order xử lý trước payment | 250 ms | Dừng trước khi gửi thao tác tốn tiền nếu không đủ budget |
| Payment + provider | 1.100 ms | Đánh dấu chưa rõ trạng thái nếu request đã gửi |
| Kiểm tra/ghi trạng thái và phản hồi | 300 ms | Trả operation ID/202 nếu hợp đồng cho phép |
| Dự phòng biến động | 200 ms | Tránh thiết kế ở mức 100% budget |

Những con số này là ví dụ, không phải ngưỡng chuẩn chung. Cần đo latency thật, SLO, sự dao động giữa vùng địa lý và loại thao tác. **Deadline hết hạn không được đổi một giao dịch chưa rõ thành “chắc chắn chưa thực hiện”.**

### 5.2. Cancellation không đồng nghĩa rollback

Nếu caller gửi cancel sau khi Payment Service đã ghi thành công, cancellation thường chỉ ngăn công việc chưa bắt đầu hoặc đang có thể dừng; nó không thể bảo đảm xóa một giao dịch đã commit. Do đó API cần trạng thái `IN_PROGRESS`, `SUCCEEDED`, `FAILED`, `UNKNOWN` hoặc tương đương phù hợp, với cách đối soát rõ ràng.

Không dùng timeout như phương thức “mặc định cho phép” khi authz policy server chậm. Với hành động nhạy cảm, lỗi kiểm tra quyền phải khiến thao tác **không được thực hiện**, trừ khi tồn tại cơ chế quyết định dự phòng đã được phê duyệt trước và có phạm vi hữu hạn.

## 6. Retry an toàn và giới hạn khuếch đại tải

Retry hữu ích cho lỗi tạm thời như mất kết nối hoặc một số trường hợp quá tải, nhưng retry sai có thể biến sự cố nhỏ thành **retry storm** hoặc nhân đôi tác dụng phụ.

### 6.1. Quy tắc chọn retry

| Loại thao tác | Có thể retry? | Điều kiện |
| --- | --- | --- |
| Đọc thuần túy, không tác dụng phụ | Thường có thể | Timeout/deadline và retry budget; đảm bảo đọc đúng quyền |
| Ghi có idempotency được thực thi | Có thể trong giới hạn | Dùng cùng key và payload; downstream bảo đảm dedup |
| Ghi không có idempotency | Rủi ro cao | Cần đối soát hoặc thay thiết kế; không retry mù khi kết quả chưa rõ |
| Xác thực/thất bại phân quyền | Thông thường không retry tự động như lỗi mạng | Phân biệt token hết hạn, lỗi cấu hình và policy từ chối; không bypass |
| Validation error (4xx) | Thường không | Cần thay input hoặc điều kiện, không tự thêm quyền |
| Throttle/overload | Có điều kiện | Tôn trọng `Retry-After` khi đáng tin; jitter, tổng budget |

Các mã 5xx không đồng nghĩa “retry luôn an toàn”; một hệ thống có thể commit rồi lỗi khi trả response. Cần hợp đồng retry theo từng endpoint, đặc biệt với POST tạo giao dịch hoặc hành động cấp quyền.

### 6.2. Exponential backoff với jitter

Một chiến lược thường gặp là tăng thời gian chờ theo cấp số nhân và thêm độ ngẫu nhiên để tránh nhiều client cùng retry tại một thời điểm. Ví dụ minh họa:

```text
max_attempts = 3             # gồm lần gọi đầu tiên
base_delay = 100 ms
cap_delay = 800 ms
sleep = random_uniform(0, min(cap_delay, base_delay * 2**retry_index))
stop_when = deadline_expired OR retry_budget_exhausted
```

Không phải mọi request đều cần ba lần thử; số lần retry nên dựa trên deadline, tính chất tác vụ và khả năng chịu tải của dependency. Nếu Gateway, Order và Payment đều tự retry ba lần, một yêu cầu có thể tạo **tối đa 27 lượt gọi sâu nhất** trong tình huống xấu. Vì vậy nên đặt retry ở **một lớp có chủ đích**, hoặc điều phối budget tổng xuyên các lớp.

### 6.3. Retry phải giữ nguyên ý định, không gia tăng quyền

Khi retry một giao dịch:

- Dùng lại **operation ID và idempotency key** của cùng ý định; không sinh key mới cho cùng thao tác khi không rõ kết quả.
- Giữ nguyên dữ liệu nghiệp vụ đã được ràng buộc và kiểm tra. Nếu amount/recipient thay đổi thì đó là một **ý định mới** cần đánh giá lại.
- Xác thực caller và quyền ở điểm thực hiện tác dụng phụ theo chính sách. Không lấy lý do “lần thử trước đã hợp lệ” để thực thi một tác vụ hoàn toàn mới sau khi quyền đã bị thu hồi.
- Không kéo dài thời hạn token hoặc quyền sử dụng vượt chính sách chỉ vì retry kéo dài.
- Đặt giới hạn tài nguyên và số lần thử; cung cấp status endpoint để client theo dõi thay vì liên tục tạo giao dịch mới.

## 7. Idempotency, deduplication và “exactly once”

**Idempotent operation** là thao tác mà thực hiện nhiều lần với **cùng ý định** vẫn mang lại một hiệu ứng nghiệp vụ như thực hiện một lần. Ví dụ “đặt trạng thái tài nguyên thành DISABLED” thường dễ đạt idempotency hơn “tăng số dư thêm 100”.

Trong thực tế mạng phân tán, rất khó bảo đảm một thông điệp **chỉ được giao đúng một lần ở mọi tầng**. Ngay cả broker hỗ trợ tính năng exactly-once trong một phạm vi, hệ thống vẫn phải xử lý tác dụng phụ ra bên ngoài phạm vi đó (ví dụ ngân hàng hoặc email). Thiết kế đáng tin thường dùng **at-least-once delivery + xử lý idempotent + đối soát**.

### 7.1. Idempotency key phải gắn với caller và nội dung

Một key an toàn cho thao tác tạo thanh toán cần được:

1. Sinh hoặc xác định đủ khó đoán/không trùng trong phạm vi phù hợp.
2. Ràng buộc với **tenant, chủ thể, loại thao tác** và **canonical payload hash** hoặc định danh intent server tạo.
3. Lưu trữ cùng trạng thái xử lý và kết quả theo cơ chế nhất quán.
4. Kiểm tra dưới tranh chấp đồng thời bằng unique constraint/transaction, không chỉ `SELECT` rồi `INSERT`.
5. Có thời hạn lưu đủ cho cửa sổ retry/replay và quy tắc xử lý sau khi hết hạn.

| Request cùng key | Hành vi mong đợi |
| --- | --- |
| Cùng tenant, cùng intent, đã thành công | Trả kết quả đã lưu hoặc status hiện tại; không thực hiện thêm side effect |
| Cùng tenant, cùng intent, đang xử lý | Trả `IN_PROGRESS`/202 và mã theo dõi; không khởi tạo giao dịch mới |
| Cùng key nhưng payload/amount khác | Từ chối xung đột, ví dụ 409; không thay đổi giao dịch cũ |
| Khác tenant nhưng cùng chuỗi key | Phân biệt scope; không trả dữ liệu của tenant khác |
| Key không hợp lệ hoặc đã hết thời hạn | Xử lý theo contract rõ ràng; không ngầm khôi phục một quyền đã mất |

**Không dùng idempotency key làm credential.** Việc biết một key không cho phép truy vấn trạng thái giao dịch của người khác. Status endpoint vẫn phải xác thực và phân quyền theo tenant/tài nguyên.

### 7.2. Đưa tính duy nhất đến nơi tạo tác dụng phụ

Nếu chỉ Gateway lưu key nhưng Payment Service nhận hai lệnh khác nhau qua queue, duplicate vẫn có thể xảy ra. Cần có unique constraint hoặc transaction tương ứng **tại dịch vụ đang ghi ledger**, đồng thời dùng một **downstream idempotency key ổn định** khi gọi provider hỗ trợ cơ chế này.

Ví dụ state machine:

```mermaid
stateDiagram-v2
  [*] --> PENDING: Intent được xác minh
  PENDING --> PROCESSING: Worker nhận xử lý
  PROCESSING --> SUCCEEDED: Bằng chứng commit hợp lệ
  PROCESSING --> FAILED: Bằng chứng thất bại cuối
  PROCESSING --> UNKNOWN: Timeout / mất phản hồi
  UNKNOWN --> SUCCEEDED: Đối soát xác nhận thành công
  UNKNOWN --> FAILED: Đối soát xác nhận thất bại
  UNKNOWN --> PROCESSING: Retry được phép với cùng key
  SUCCEEDED --> [*]
  FAILED --> [*]
```

**Không được có chuyển trạng thái `UNKNOWN → FAILED` chỉ dựa trên việc caller hết thời gian chờ.** Nguồn xác nhận trạng thái phải là hệ thống nắm tác dụng phụ hoặc bản ghi đối soát có thẩm quyền.

## 8. Partial failure và giao dịch nhiều dịch vụ

Một chuỗi `Order → Inventory → Payment → Shipping` không có transaction database duy nhất. Nếu Inventory đã giữ hàng, Payment thành công và Shipping thất bại, hệ thống đang ở trạng thái **đã hoàn thành một phần**.

### 8.1. Vì sao “rollback mọi thứ” không đơn giản?

Một cuộc gọi bù trừ không nhất thiết là rollback nguyên tử. Sau khi payment đã được xác nhận, thao tác refund là **giao dịch mới** có thể mất thời gian, thất bại hoặc phát sinh phí. Sau khi gửi email xác nhận, không thể “thu hồi” việc người dùng đã đọc. Sau khi gửi đơn cho nhà vận chuyển, hủy yêu cầu có thể không bảo đảm hủy vận chuyển.

Do đó, thiết kế Saga cần:

- Xác định **mỗi bước có tác dụng phụ gì** và **nguồn trạng thái có thẩm quyền**.
- Định nghĩa trạng thái trung gian nhìn thấy được, tránh báo “Hoàn tất” khi chưa hoàn tất.
- Có **compensating action** tương ứng nếu phù hợp, đồng thời nhận diện thao tác **không bù trừ hoàn toàn**.
- Bảo đảm bước bù trừ cũng có idempotency và kiểm tra quyền.
- Có đường đối soát/manual review khi không thể xác định kết quả.

### 8.2. Ví dụ Saga cho đặt hàng

| Bước | Thao tác | Khi thất bại/mất phản hồi | Chính sách bảo mật |
| --- | --- | --- | --- |
| 1 | Tạo order `PENDING` | Giữ trạng thái an toàn, trả operation ID | Kiểm tra tenant/ownership |
| 2 | Giữ tồn kho | Retry theo reservation ID hoặc đối soát | Không giữ hàng của tenant khác |
| 3 | Thu tiền | Dùng payment intent/key ổn định, tra trạng thái khi timeout | Không trừ tiền hai lần; kiểm tra amount |
| 4 | Tạo yêu cầu giao | Nếu lỗi, đưa vào retry queue có giới hạn | Không gửi địa chỉ vượt phạm vi cho carrier |
| 5 | Hoàn tất | Chỉ chuyển `CONFIRMED` khi điều kiện đạt | Ghi audit và phát event sau commit |
| Bù trừ | Hủy giữ hàng, refund nếu cần | Theo dõi kết quả riêng, có thể cần manual review | Không cho actor không có quyền tự hoàn tiền |

**Bảo vệ tính toàn vẹn nghiệp vụ** là mục tiêu chính: nhiều bước riêng có thể bất đồng bộ, nhưng người dùng và hệ thống kế toán không nhận trạng thái giả. Nếu chính sách yêu cầu không giao hàng trước khi payment confirmed, worker không được dùng fallback “coi như đã trả tiền” lúc Payment Service timeout.

### 8.3. Transactional outbox và inbox

Mẫu **transactional outbox** ghi sự thay đổi nghiệp vụ và sự kiện cần phát trong cùng transaction database cục bộ. Worker sau đó phát outbox event; có thể phát lặp khi mất ack. Consumer dùng **inbox/deduplication** hoặc ràng buộc idempotent để chỉ áp dụng side effect một lần.

```mermaid
flowchart LR
  CMD["Lệnh được xác thực"] --> TX["DB transaction: cập nhật trạng thái + ghi outbox"]
  TX --> OUT[("Outbox")]
  OUT --> PUB["Publisher có retry"]
  PUB --> BR["Message broker"]
  BR --> IN["Consumer: inbox/dedup"]
  IN --> ACT["Áp dụng state transition có điều kiện"]
  ACT --> ACK["Ack sau commit"]
```

Outbox không tạo “exactly once” cho toàn bộ chuỗi gồm broker và dịch vụ ngoài. Nó giải quyết một lớp **dual-write problem**, còn consumer và tích hợp bên ngoài vẫn phải thiết kế cho redelivery.

## 9. Authn, authz và trust boundary trong lời gọi thất bại

Lỗi phân tán có thể khiến đội vận hành thêm đường tắt “để dịch vụ tiếp tục chạy”. Đây là điểm cần áp dụng **fail securely** nghiêm ngặt.

### 9.1. Không coi lời gọi nội bộ là tự động đáng tin

Service A gọi Service B qua mạng nội bộ vẫn cần xác thực workload, giới hạn quyền và kiểm tra tài nguyên. Nếu A đại diện người dùng để thực hiện tác vụ, B phải biết **actor, quyền ủy quyền, audience và phạm vi** từ một cơ chế đáng tin (ví dụ token được xác minh hoặc quyết định phân quyền có thẩm quyền), không chỉ từ header `X-User-ID` tự khai.

Ranh giới thường gặp:

| Ranh giới | Điều phải kiểm tra |
| --- | --- |
| Client → Gateway | Session/token, rate limit, identity của caller; không tin `tenant_id` tự khai |
| Gateway → Order | Danh tính workload và ngữ cảnh người dùng được bảo vệ; policy theo hành động |
| Order → Payment | Quyền gọi Payment, định danh intent đã phê duyệt, amount và tenant |
| Payment → Provider | mTLS/credential theo phạm vi, xác thực phản hồi/callback, egress allowlist |
| Broker → Consumer | Publisher/consumer ACL, tính hợp lệ của message, replay và tenant binding |
| Service → Policy engine | Integrity của quyết định, policy version, expiry và lỗi kết nối |

**Confused deputy** xảy ra khi một service có quyền rộng bị caller lợi dụng để thực hiện hành động mà caller không được phép. Ví dụ Order Service có credential gọi Payment để tạo khoản thu cho mọi tenant; nếu nó tin `tenant_id` từ client trong tình huống retry, service vô tình sử dụng quyền của mình thay cho actor không có quyền.

### 9.2. Token hết hạn, refresh và retry

Token có thể hết hạn giữa các lần thử. Thiết kế đúng cần phân biệt **tính hợp lệ khi nhận ý định** với **quyền thực hiện từng bước mới**:

- Với tác vụ ngay lập tức, kiểm tra token và policy tại điểm phát sinh side effect.
- Với công việc nền hợp lệ đã được xác nhận, lưu **business intent** và quyền ủy nhiệm theo một mô hình được phê duyệt, có expiry, phạm vi và khả năng thu hồi; không giữ nguyên access token người dùng vô hạn trong queue.
- Khi token thực sự hết hạn, dùng luồng refresh/re-auth phù hợp. Không mặc định “vì retry” mà bỏ xác thực.
- Quyền nhạy cảm bị thu hồi phải được phản ánh tại thời điểm policy quy định; một worker chậm không nên có quyền tạo thay đổi mới ngoài phạm vi đã cấp phép.

### 9.3. Chính sách khi auth/policy dependency lỗi

Nếu service xác thực hoặc kiểm tra quyền không hoạt động:

1. **Không mặc định cho phép** thao tác cần quyền chỉ vì dependency đã timeout.
2. Trả lỗi có kiểm soát hoặc đưa request vào trạng thái chờ khi nghiệp vụ cho phép.
3. Nếu tổ chức phê duyệt policy cache, giới hạn rõ loại quyền, phiên bản, TTL, đối tượng được dùng, khả năng thu hồi và hành vi khi cache hết hạn; không cho cache cấp quyền mới.
4. Đối với tác vụ bắt buộc audit, xác định từ trước chính sách khi audit không ghi được; trace vận hành thông thường không thay cho audit có yêu cầu tính toàn vẹn.

**Fail closed cho quyền** không có nghĩa mọi hệ thống phải ngừng toàn bộ dịch vụ khi một phụ thuộc lỗi. Có thể tiếp tục cung cấp chức năng đọc dữ liệu công khai hoặc xử lý công việc đã có bằng chứng cấp phép hợp lệ trong phạm vi được duyệt, nhưng không mở rộng quyền nhạy cảm vì lỗi.

## 10. Fallback, circuit breaker, bulkhead và backpressure

Các mẫu resilience hữu ích khi được gắn với ngữ nghĩa bảo mật:

| Cơ chế | Bảo vệ khỏi | Sai lầm cần tránh |
| --- | --- | --- |
| **Circuit breaker** | Liên tục gọi dependency đã lỗi, tiêu hết tài nguyên | Mở breaker của authz rồi cho qua toàn bộ yêu cầu |
| **Bulkhead** | Một dependency chiếm hết thread/connection của hệ thống | Chia sẻ pool của tác vụ công khai với tác vụ nhạy cảm không có hạn mức |
| **Rate limit** | Caller lạm dụng, retry storm, cạn quota | Chỉ giới hạn theo IP proxy, không phân biệt caller/tenant đã xác thực |
| **Load shedding** | Quá tải khi tài nguyên không đủ | Bỏ qua bước kiểm tra bảo mật để tăng thông lượng |
| **Cache fallback** | Mất tạm thời nguồn dữ liệu không nhạy cảm | Dùng bản ghi quyền/giá/quyết định hết hạn cho thao tác quan trọng |
| **Queue + backpressure** | Tải đột biến, job chưa thể xử lý ngay | Queue vô hạn chứa dữ liệu nhạy cảm, không TTL hoặc không quota |
| **Hedged request** | Tail latency với thao tác đọc | Gửi song song hành động có tác dụng phụ mà không có idempotency |

### 10.1. Fallback phải giữ nguyên hoặc giảm đặc quyền

Fallback phù hợp: trang sản phẩm dùng dữ liệu cache công khai đã xác minh khi Search Service timeout, kèm giới hạn tuổi và thông báo nếu cần. Fallback nguy hiểm: khi Authorization Service lỗi, hiển thị tất cả báo cáo vì “chỉ tạm thời”.

Với **circuit breaker mở**, hệ thống nên trả lỗi thích hợp cho thao tác không thể hoàn tất an toàn, ghi metric và giữ bảo vệ cốt lõi. Circuit breaker không phải công cụ “miễn xác thực”.

### 10.2. Tránh khuếch đại thiệt hại

Ví dụ một request đi qua ba dịch vụ, mỗi lớp tự retry ba lần: tải cuối chuỗi có thể tăng theo cấp số nhân. Kèm nhiều caller và reconnect đồng loạt, điều này dễ thành self-inflicted denial of service. Đặt retry budget, giới hạn in-flight request, timeout, jitter và cơ chế từ chối tải trước khi chiếm connection pool.

## 11. Event, queue, retry và replay trong hệ phân tán

Lời gọi bất đồng bộ cũng là distributed call, nhưng phản hồi thường là một message/ack riêng. Cần phân biệt:

- **Accepted by broker:** message đã được broker nhận theo durability contract, không có nghĩa business action đã hoàn tất.
- **Delivered to consumer:** consumer nhận message, không chứng minh đã commit.
- **Processed and committed:** có bằng chứng trạng thái nghiệp vụ cuối hoặc trung gian đã được ghi.
- **Acknowledged:** broker biết consumer đã báo xử lý, nhưng ack có thể thất lạc và message bị giao lại.

### 11.1. Consumer phải chống redelivery

Một consumer an toàn nên:

1. Xác thực nguồn message, namespace/tenant và schema.
2. Kiểm tra event ID hoặc operation ID thuộc scope phù hợp.
3. Đối chiếu **state version hoặc expected transition** để ngăn event cũ ghi đè trạng thái mới.
4. Dùng transaction/unique constraint để đảm bảo dedup cùng lúc với side effect tại cơ sở dữ liệu mà consumer kiểm soát.
5. Chỉ ack theo hợp đồng sau khi trạng thái được ghi bền vững.
6. Retry có giới hạn lỗi tạm thời; đưa poison message vào dead-letter queue có kiểm soát và cảnh báo có owner.

Ví dụ `AccountDisabled(version=8)` đến trước `AccountEnabled(version=7)`: consumer không được xử lý event cũ sau cùng khiến tài khoản đã bị khóa được mở lại. Có thể dùng optimistic concurrency hoặc chỉ áp dụng version lớn hơn **sau khi đã kiểm tra tính hợp lệ của transition và nguồn phát hành**.

### 11.2. Dead-letter queue không phải nơi chứa dữ liệu vô hạn

DLQ có thể chứa dữ liệu cá nhân, token nhầm lẫn hoặc command nhạy cảm. Áp dụng ACL, mã hóa, retention/TTL, audit, hạn mức kích thước và cách replay an toàn. Khi replay, kiểm tra **quyền hiện tại, phiên bản schema, idempotency, thời điểm hết hiệu lực và trạng thái tài nguyên**.

Không replay một message “cấp quyền admin” từ tháng trước mà bỏ qua việc quyền đã bị thu hồi hoặc người yêu cầu không còn đủ điều kiện.

## 12. Phân loại lỗi trong API để client hành động đúng

Một hợp đồng API tốt cần chỉ rõ **lỗi chắc chắn**, **trạng thái chưa biết** và **trạng thái có thể retry**, tránh để client đoán từ status code:

| Mã/kết quả minh họa | Ý nghĩa | Hướng dẫn client |
| --- | --- | --- |
| `400 invalid_request` | Không hợp lệ về cú pháp/nghiệp vụ | Sửa request; không retry nguyên trạng |
| `401 unauthenticated` | Thiếu/không hợp lệ thông tin xác thực | Thực hiện luồng auth phù hợp; không tự chuyển sang anonymous mode |
| `403 forbidden` | Không đủ quyền đối với tài nguyên | Không retry để né phân quyền; liên hệ quy trình cấp quyền |
| `409 idempotency_conflict` | Key đã dùng cho payload khác hoặc trạng thái xung đột | Giữ key/intent, tra trạng thái hoặc tạo intent mới theo workflow |
| `429 rate_limited` | Quá quota | Backoff và tôn trọng giới hạn; không đổi danh tính để lách |
| `503 dependency_unavailable` | Không thể hoàn thành an toàn hiện tại | Retry có budget nếu thao tác hỗ trợ, hoặc tra trạng thái |
| `202 pending` + `operation_id` | Đã tiếp nhận, chưa có kết quả cuối | Poll/status event với xác thực và giới hạn tần suất |

Mã cụ thể phụ thuộc contract và ngữ nghĩa backend; một số hệ thống dùng `409`, `422` hoặc mã nội bộ khác cho state conflict. **Quan trọng là client không được tự hiểu timeout/5xx như “chắc chắn chưa xử lý”.**

Không hiển thị stack trace, token, SQL query, địa chỉ mạng nội bộ hoặc dữ liệu tenant khác qua thông báo lỗi. Thay vào đó cung cấp `operation_id` không chứa thông tin nhạy cảm và kênh hỗ trợ chính thức; status endpoint kiểm tra quyền trước khi trả trạng thái.

## 13. Ví dụ thiết kế: thu tiền khi phản hồi có thể thất lạc

Mô hình dưới đây là **pseudocode về thứ tự kiểm soát**, không đại diện API của một SDK cụ thể. Nó giả định một Payment Service có database transaction, đối tác hỗ trợ idempotency key và một cơ chế đối soát.

```python
def submit_payment(request, verified_principal):
    # 1. Kiểm tra danh tính, phạm vi tenant, quyền và ý định thanh toán.
    intent = load_intent_for_tenant(
        request.intent_id, verified_principal.tenant_id
    )
    authorize(verified_principal, "payment.submit", intent)
    assert_valid_amount_and_recipient(intent)

    # 2. Key gắn với tenant, intent và payload, không tin key làm credential.
    key = scoped_key(verified_principal.tenant_id, intent.id)
    payload_hash = canonical_hash(intent.amount, intent.currency, intent.recipient)

    # 3. Transaction cục bộ + unique constraint chống hai worker tạo hai intent.
    operation = reserve_operation_atomically(
        key=key,
        payload_hash=payload_hash,
        initial_state="PENDING",
    )
    if operation.payload_hash != payload_hash:
        return conflict("same_key_different_intent")
    if operation.state == "SUCCEEDED":
        return authorized_view_of_result(operation, verified_principal)
    if operation.state in ("PROCESSING", "UNKNOWN"):
        return accepted(operation.public_reference)

    # 4. Một worker có lease/claim hợp lệ gọi provider với downstream key cố định.
    if not claim_operation_once(operation.id):
        return accepted(operation.public_reference)

    try:
        result = provider.charge(
            amount=intent.amount,
            currency=intent.currency,
            recipient=intent.recipient,
            idempotency_key=operation.downstream_key,
            timeout=remaining_deadline(),
        )
    except TransportTimeout:
        # Không suy rằng provider chưa trừ tiền.
        transition_if_current(operation.id, "PROCESSING", "UNKNOWN")
        enqueue_reconciliation(operation.id)
        return accepted(operation.public_reference)

    # 5. Chỉ xác nhận kết quả có nguồn đáng tin; transaction kiểm tra state.
    if verified_provider_success(result):
        finalize_once(operation.id, "SUCCEEDED", result.provider_reference)
    elif verified_final_failure(result):
        finalize_once(operation.id, "FAILED", result.provider_reference)
    else:
        transition_if_current(operation.id, "PROCESSING", "UNKNOWN")
        enqueue_reconciliation(operation.id)

    return authorized_view_of_operation(operation.id, verified_principal)
```

Hàm `reserve_operation_atomically` cần ràng buộc unique key và payload hash **trong transaction**; `claim_operation_once` cần tránh hai worker chạy cùng side effect do race. Nếu worker crash sau khi provider đã thu tiền nhưng trước khi ghi `SUCCEEDED`, reconciliation phải truy vấn nguồn có thẩm quyền theo **downstream key không đổi**. Nếu provider không hỗ trợ idempotency, cần một hợp đồng tương quan/tra cứu và quy trình giảm rủi ro riêng; không hứa bảo đảm chống thu trùng chỉ bằng khóa ở gateway.

**Cẩn trọng với trạng thái `FAILED`:** đây chỉ nên là kết luận dựa trên bằng chứng thất bại cuối từ provider hoặc trạng thái chắc chắn chưa thực hiện; không được gán chỉ vì timeout. Với thao tác cấp quyền thay vì thanh toán, quy trình tương tự vẫn cần revalidate actor, scope và policy trước mỗi side effect mới.

## 14. Observability giúp phát hiện failure mode mà không tạo rò rỉ

Một distributed trace giúp tìm nơi request chậm, retry bao nhiêu lần, breaker đang mở hay không, nhưng trace ID không chứng minh giao dịch đã commit hoặc user có quyền.

Các trường telemetry có ích:

| Thuộc tính | Mục đích | Giới hạn dữ liệu |
| --- | --- | --- |
| `operation_id` nội bộ | Liên kết luồng xử lý và đối soát | Opaque, không dùng làm token truy cập |
| `trace_id` và `span_id` | Chẩn đoán đường đi request | Không tin giá trị do client cung cấp để cấp quyền |
| `dependency_name`, `route_template` | Xác định điểm lỗi | Không đưa raw URL có query secret |
| `attempt_count`, `retry_reason` | Phát hiện retry storm | Giới hạn cardinality và giá trị |
| `deadline_remaining_ms` | Kiểm tra budget thời gian | Không log payload người dùng |
| `idempotency_outcome` | Biết request mới/trùng/xung đột | Không log raw key nếu có nguy cơ nhạy cảm |
| `business_state` | Theo dõi `PENDING/UNKNOWN/SUCCEEDED` | Chỉ trạng thái phân loại được phép |
| `policy_outcome` | Phát hiện deny/fallback có kiểm soát | Không log token/PII hay quyết định vượt quyền |

Nên có metrics riêng cho timeout theo dependency, retry attempt distribution, circuit breaker state, queue lag, DLQ size, số operation `UNKNOWN` quá hạn, tỉ lệ reconciliation thành công, duplicate suppressed và lỗi xác thực giữa services.

### 14.1. Audit và tracing phục vụ mục đích khác nhau

**Audit** phải giúp chứng minh ai/điều kiện nào đã phê duyệt hoặc tác động tài nguyên. **Trace** giúp chẩn đoán hiệu năng/đường gọi; thường chịu sampling, TTL ngắn và có thể bị drop khi collector lỗi. Do đó không dựa duy nhất vào một trace để chứng minh trạng thái tài chính, quyết định cấp quyền hoặc hoàn tất tác vụ.

Khi downstream có sự cố, bảo vệ exporter, collector, dashboard và thông tin bí mật trong log theo đúng trust boundary. Không đổi sang log toàn bộ HTTP headers/body “để debug nhanh”, vì timeout có thể xảy ra ở nhiều request chứa token hoặc PII.

## 15. Kiểm thử fault injection và negative security tests

Thử nghiệm quan trọng nhất là tạo lỗi **đúng thời điểm**, nhất là sau khi side effect đã commit nhưng trước khi caller nhận kết quả.

| Kịch bản | Cách mô phỏng | Bằng chứng PASS |
| --- | --- | --- |
| Phản hồi mất sau commit | Provider giả lập ghi xong rồi drop response | Một payment intent chỉ có một khoản thu; trạng thái được đối soát |
| Hai request đồng thời cùng key | Gửi song song cùng intent | Unique constraint/claim chỉ tạo một side effect |
| Cùng key, payload khác | Thay amount/recipient ở lần gọi lại | Trả conflict; không thay giao dịch trước |
| Client đổi tenant khi retry | Cùng operation ID qua tài khoản tenant khác | Deny, không lộ status hoặc dữ liệu tenant kia |
| Token hết hạn giữa retry | Cho token hết hạn hoặc thu hồi quyền | Không bỏ qua kiểm tra cần thiết; không cấp quyền ngoài policy |
| Policy service timeout | Ngắt authz dependency | Không tự cho phép thao tác nhạy cảm |
| 5xx sau ghi state | Service commit rồi lỗi serialization/response | Không tự áp dụng lại side effect |
| Message redelivery | Bỏ ack sau khi consumer commit | Dedup hoạt động; trạng thái không bị nhân đôi |
| Event sai thứ tự | Phát version 8 trước version 7 | Trạng thái không bị lùi hoặc quyền được mở lại |
| Queue dồn / retry storm | Tăng tải khi downstream chậm | Có backpressure, budget, breaker; latency/CPU trong giới hạn thiết kế |
| Duplicate callback | Provider gửi callback xác thực hai lần | Kiểm tra chữ ký/identity; finalize một lần |
| Callback giả mạo | Caller bên ngoài gửi status “SUCCEEDED” | Từ chối; không ghi nhận thành công |
| Collector lỗi | Chặn telemetry exporter | Authz và nghiệp vụ vẫn giữ invariant; có metric phù hợp |
| Rollback trong trạng thái `UNKNOWN` | Rollback phiên bản dịch vụ khi còn giao dịch treo | Reconciliation tiếp tục; không đánh mất idempotency key |

Kiểm thử nên chạy trong môi trường cô lập với dữ liệu giả và provider mock/sandbox; không gây giao dịch thật. Kiểm tra cả **response, trạng thái database, event, cache, audit và tác dụng phụ tại dependency**. Một test chỉ mong chờ HTTP 503 không phát hiện được lỗi “đã trừ tiền nhưng trả lỗi”.

### 15.1. Property tests cho bất biến

Thay vì chỉ kiểm thử một chuỗi sự kiện, có thể sinh nhiều tổ hợp:

- Retry 0–N lần, timeout ở hop bất kỳ, callback đến trước hoặc sau phản hồi.
- Worker crash trước commit, sau commit, trước ack hoặc trong reconciliation.
- Yêu cầu từ hai tenant có idempotency key giống nhau.
- Thứ tự `PROCESSING/UNKNOWN/SUCCEEDED` và event replay bất kỳ.

Với mỗi chuỗi, kiểm tra property: **không thanh toán hai lần cho một intent**, **không đọc chéo tenant**, **không đưa quyền từ bị từ chối thành được phép**, **không thông báo thành công khi thiếu bằng chứng**, **không mất khả năng đối soát các giao dịch chưa rõ**.

## 16. Case study: “payment timeout thì cứ retry” có an toàn?

**Bối cảnh:** Ứng dụng mua vé gọi `POST /payments` sau khi người dùng xác nhận. Lần gọi có timeout 1 giây. Backend hiện xử lý bằng cách gọi lại ngay tối đa ba lần, mỗi lần sinh `payment_reference` mới. Sau lỗi cuối, backend đánh dấu đơn `PAYMENT_FAILED` và giải phóng vé. Payment Service vẫn có thể đang xử lý yêu cầu trước đó. Khi người dùng thử mua lại, hệ thống có thể thu tiền nhiều lần cho một vé đã được giải phóng.

**Câu hỏi kiến trúc:**

1. Caller biết chắc điều gì khi nhận timeout? Vì sao `PAYMENT_FAILED` là kết luận nguy hiểm?
2. Cần sửa khóa tương quan và logic retry ra sao?
3. Service nào phải bảo vệ tính duy nhất của tác dụng phụ? Vì sao chỉ kiểm tra tại Gateway chưa đủ?
4. Nếu user hủy đơn trong lúc payment `UNKNOWN` thì xử lý thế nào?
5. Nếu Authorization Service mất kết nối ở lần retry, có nên cho phép thao tác vì lần đầu đã vượt auth không?
6. Chứng cứ nào cần thu để chứng minh bản sửa an toàn?

**Phân tích tham khảo:**

1. Timeout chỉ xác nhận **caller chưa nhận được kết quả đúng hạn**; payment có thể chưa chạy, đang chạy hoặc đã commit. Trạng thái phải là `UNKNOWN`/`PENDING_RECONCILIATION` trừ khi có bằng chứng xác nhận thất bại cuối.
2. Tạo **payment intent ổn định**, gắn amount, currency, recipient và tenant. Retry chỉ khi provider hỗ trợ semantics phù hợp, dùng **cùng downstream idempotency key**; giới hạn số lần và đối soát khi không chắc.
3. Payment Service (nơi ghi giao dịch) cần unique constraint/state transition và dedup; provider cũng nên hỗ trợ key nếu có thể. Gateway không kiểm soát đường gọi khác, worker khác hoặc callback.
4. Yêu cầu hủy phải được ghi là một ý định riêng; nếu payment đã hoàn tất, xử lý bằng hủy/hoàn tiền có kiểm soát; nếu chưa rõ, giữ trạng thái chờ và đối soát. Không giải phóng tài nguyên hoặc xác nhận hoàn tiền như thể transaction đã được rollback nguyên tử.
5. Không mặc định bỏ kiểm tra quyền. Nếu đã có một business intent có ủy quyền hợp lệ để tiếp tục bất đồng bộ, cơ chế đó phải được thiết kế và giới hạn từ trước; các hành động mới hoặc mở rộng quyền vẫn phải qua kiểm tra phù hợp.
6. Fault-injection sau commit/trước response, concurrent duplicate, same-key-different-payload, callback giả mạo, authz timeout, event replay, rollback và kiểm chứng ledger chỉ có một khoản thu cho mỗi intent.

**Điểm rút ra:** việc retry là phương tiện tăng khả dụng, còn **idempotency, quyền tại nơi thực thi và đối soát** là những điều kiện giúp retry không biến thành sự cố an ninh hoặc tài chính.

## 17. Checklist đánh giá thiết kế trước triển khai

Khi review một distributed call, hãy yêu cầu nhóm triển khai trả lời được:

1. **Side effect là gì?** Lời gọi chỉ đọc hay có ghi dữ liệu, trừ tiền, cấp quyền, gửi email, xuất dữ liệu? Có thể bù trừ hoàn toàn không?
2. **Failure semantics ra sao?** Caller phân biệt chắc chắn thất bại, chưa rõ kết quả, đã nhận việc và hoàn tất bằng chứng như thế nào?
3. **Trust boundary ở đâu?** Danh tính, tenant, quyền, credential và data classification được xác minh lại ở hop nào?
4. **Timeout và deadline có giới hạn?** Có truyền budget end-to-end, có cancellation và kế hoạch cho tác dụng phụ chưa dừng không?
5. **Retry có an toàn không?** Lỗi nào được retry, có jitter/budget, có khuếch đại qua các lớp và có giữ nguyên intent không?
6. **Idempotency được thực thi ở đâu?** Key có scope theo tenant/operation/payload, có unique constraint, kiểm thử concurrent duplicate và TTL phù hợp không?
7. **Partial failure được mô hình hóa thế nào?** Có state machine, Saga/compensation, outbox/inbox và reconciliation cho trạng thái `UNKNOWN` không?
8. **Fallback có giữ security invariants?** Khi authz/KMS/policy hoặc provider mất kết nối, service có từ chối đúng chức năng nhạy cảm và không mở quyền không?
9. **Queue/replay có kiểm soát?** Consumer có dedup, version checks, DLQ ACL/retention và revalidate khi replay không?
10. **Có quan sát và audit?** Các trạng thái chờ, mất phản hồi, retry, breaker, duplicate và policy deny có đo được mà không lộ token/PII không?
11. **Đã fault-inject đúng điểm?** Đặc biệt sau commit trước response, sau xử lý trước ack, callback giả, token hết hạn và nhiều phiên bản cùng chạy.
12. **Có owner cho trạng thái treo?** Ai xử lý reconciliation quá hạn, khi nào chuyển cấp, làm sao xác nhận trạng thái cuối và thông báo minh bạch cho người dùng?

Một kết quả review tốt bao gồm **sơ đồ hop và trust boundary**, danh sách invariant, bảng lỗi và trạng thái chuyển tiếp, hợp đồng retry/idempotency, chính sách fallback, kế hoạch xử lý sự cố và bằng chứng kiểm thử trên đường gọi thực tế.

## 18. Ghi nhớ cốt lõi

**Failure mode trong distributed call** không chỉ là những lỗi kết nối. Nó bao gồm tính bất định sau timeout, side effect thực hiện một phần, message lặp/mất thứ tự, dữ liệu và quyết định quyền đã cũ, cũng như sự cố dây chuyền khi nhiều dịch vụ cùng retry.

Kết hợp các nguyên tắc thiết kế an toàn:

- **Đặc quyền tối thiểu:** mỗi caller, worker và dependency chỉ có quyền cần thiết; retry không gia tăng quyền.
- **Mặc định an toàn:** thiếu kết quả hoặc bằng chứng phân quyền không biến thành thành công; xử lý trạng thái chưa rõ như một trạng thái riêng.
- **Phòng vệ chiều sâu:** Gateway, domain service, database, broker và provider cùng duy trì các bất biến trong phạm vi mình kiểm soát.
- **Giảm bề mặt tấn công:** giới hạn timeout, retry, concurrency, queue, log, credential, callback và các nguồn dữ liệu bên ngoài.
- **Fail securely:** khi policy engine, network hoặc downstream lỗi, hệ thống vẫn bảo vệ danh tính, dữ liệu và trạng thái nghiệp vụ; cung cấp đường đối soát và khôi phục có kiểm soát.

Khi thiết kế một lời gọi phân tán, hãy luôn hỏi: **“Nếu tác dụng phụ đã xảy ra nhưng phản hồi bị mất, điều gì ngăn lặp lại, vượt quyền và báo sai trạng thái?”**. Trả lời được câu hỏi đó bằng cơ chế kiểm chứng và kiểm thử thực tế là nền tảng của secure distributed composition.
