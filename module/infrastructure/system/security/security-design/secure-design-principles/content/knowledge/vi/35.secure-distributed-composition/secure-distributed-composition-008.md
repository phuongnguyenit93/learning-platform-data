# Idempotency của distributed operation

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **idempotency** trong thao tác phân tán và phân biệt tính lặp an toàn với việc mạng, message broker hoặc client chỉ gửi yêu cầu một lần.
2. Nhận diện các tình huống retry, timeout, gửi message lặp, xử lý song song và phản hồi bị thất lạc có thể tạo tác động nghiệp vụ trùng.
3. Thiết kế hợp đồng API gồm idempotency key, phạm vi chủ thể, dấu vân tay yêu cầu, thời hạn lưu và cách trả kết quả theo trạng thái.
4. Phối hợp unique constraint, transaction, transactional outbox, idempotent consumer và đối soát với hệ thống bên ngoài để bảo vệ các bước có side effect.
5. Xây dựng cơ chế kiểm tra authorization, chống replay, giới hạn tài nguyên và bảo vệ dữ liệu nhạy cảm phù hợp nguyên tắc thiết kế an toàn.
6. Kiểm thử các điều kiện lỗi thực tế và chứng minh bất biến nghiệp vụ quan trọng, thay vì chỉ thấy API trả mã thành công.

## 1. Bài toán: mạng không cho biết thao tác đã diễn ra hay chưa

Một khách hàng nhấn **Thanh toán** cho đơn hàng 850.000 đồng. Client gửi `POST /payments`. Server gửi yêu cầu tới nhà cung cấp thanh toán, tiền được ghi nhận, nhưng kết nối từ server về client đứt ngay trước khi trả response. Client chỉ thấy timeout nên thử lại.

Nếu mỗi lần nhận request tạo một giao dịch thanh toán mới, khách hàng có thể bị tính tiền hai lần. Nếu hệ thống “ngăn retry” bằng cách luôn trả lỗi mà không lưu trạng thái, khách hàng không thể biết đã thanh toán chưa. Trong hệ thống phân tán, **timeout chỉ chứng minh rằng bên đợi không nhận được phản hồi đúng hạn**; nó không chứng minh rằng side effect chưa xảy ra.

**Idempotency** là thuộc tính mà việc thực hiện lại một thao tác logic với cùng định danh và cùng tham số có hiệu lực nghiệp vụ như thực hiện một lần, trong **phạm vi và thời hạn được quy định rõ**. Ví dụ, tạo *một* thanh toán cho một ý định mua hàng vẫn chỉ có một giao dịch được ghi nhận, dù client gửi lại request hoặc message broker giao cùng event nhiều lần.

Đây là một nội dung của **Secure distributed composition** trong module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`: khi nhiều dịch vụ kết hợp, ta cần giữ nguyên các bất biến bảo mật và nghiệp vụ qua ranh giới tin cậy, theo nguyên tắc đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, giảm bề mặt tấn công và xử lý lỗi theo hướng bảo vệ hệ thống.

### 1.1. Tư duy về hiệu lực, không chỉ về request

Đối với một thao tác trạng thái `F` và đầu vào `x`, tính idempotent thường được diễn đạt ở mức ý nghĩa:

```text
F(F(state, x), x) = F(state, x)
```

Tức là lặp lại cùng một hành động hợp lệ không tạo thêm hiệu lực mong muốn. Đây là mô hình khái niệm; trong thực tế, thời gian, log, số lần đọc và response HTTP có thể khác nhau. Điều cần bảo đảm thường là **không nhân đôi side effect nghiệp vụ** như trừ tiền, tạo đơn, cấp quyền hoặc gửi hàng.

Ví dụ:

| Thao tác | Có thể idempotent về hiệu lực không? | Điều kiện |
| --- | --- | --- |
| Đặt trạng thái đơn hàng thành `CANCELLED` | Có | Lặp cùng yêu cầu không phát sinh một lần hoàn tiền mới |
| Gán vai trò `viewer` cho người đã có vai trò đó | Có | Không tạo thêm bản ghi quyền hoặc side effect độc lập |
| “Cộng thêm 100 điểm” | Không tự nhiên | Cần định danh nghiệp vụ của lần cộng điểm và loại trùng |
| “Tạo thanh toán 850.000 đồng” | Không tự nhiên | Cần key ổn định, lưu trạng thái giao dịch và hợp đồng với nhà cung cấp |
| Gửi email thông báo | Có thể cần cơ chế riêng | Không tạo hai email cho cùng một sự kiện nếu nghiệp vụ yêu cầu một lần |
| Lưu log/audit cho mỗi lần retry | Có thể có nhiều bản ghi thử gọi | Bảo đảm audit phân biệt lần thử với side effect duy nhất |

Không phải mọi thao tác lặp nhìn giống nhau đều là trùng. Khách hàng hoàn toàn có thể mua hai đơn hàng độc lập có cùng số tiền. **Cùng tham số không tự động đồng nghĩa cùng ý định nghiệp vụ**; hệ thống cần một định danh cho *cùng thao tác logic*, chẳng hạn `client_operation_id` hoặc idempotency key được dùng lại đúng cách.

### 1.2. Phân biệt với ngữ nghĩa HTTP

Các phương thức như `GET` (an toàn theo ngữ nghĩa HTTP), `PUT` và `DELETE` (idempotent về hiệu lực dự định) có quy ước riêng. Một `DELETE` được gọi hai lần có thể trả `204` lần đầu và `404` lần sau mà vẫn duy trì trạng thái tài nguyên đã bị xóa. `POST` không mặc định idempotent, nhưng **có thể được thiết kế** thành thao tác lặp an toàn với định danh và quy tắc lưu kết quả.

Không được hiểu “idempotent” là được phép bỏ qua authentication/authorization ở lần retry. Mỗi lần gọi đều phải chịu chính sách kiểm tra phù hợp tại thời điểm yêu cầu.

## 2. Vì sao duplicate xuất hiện trong hệ thống phân tán?

### 2.1. Nhiều nguồn lặp hợp lệ

- **Client retry:** người dùng nhấn hai lần, trình duyệt tự gửi lại khi timeout, mobile SDK thử lại sau mất mạng.
- **Load balancer / reverse proxy:** một số tầng có cơ chế retry khi kết nối lỗi; cấu hình thiếu hiểu biết về side effect gây rủi ro.
- **Message broker at-least-once:** broker có thể giao lại message khi consumer crash trước ack hoặc ack thất lạc.
- **Worker và scheduler:** job chạy lại sau restart, lease hết hạn, hai worker cùng nhận tác vụ hoặc lịch chạy chồng.
- **Sự kiện đến trễ / đảo thứ tự:** một lệnh `cancel` hoặc sự kiện trạng thái cũ đến sau lệnh mới.
- **Hệ thống bên ngoài:** nhà cung cấp đã xử lý thành công nhưng trả response muộn hoặc timeout khiến bên gọi không biết kết quả.
- **Người dùng gửi lại thủ công:** mở lại ứng dụng và thử hành động cũ mà không biết nó đã hoàn tất.

Một thiết kế tốt **chấp nhận có retry và duplicate** trong đường truyền, rồi làm cho hiệu lực nghiệp vụ vẫn đúng. Cố “đảm bảo không có duplicate message” ở một tầng không thay thế được bảo vệ đầu cuối.

### 2.2. At-most-once, at-least-once và “exactly-once”

| Mô hình | Ý nghĩa thường dùng | Vấn đề cần thiết kế thêm |
| --- | --- | --- |
| **At-most-once delivery** | Hệ thống cố không giao quá một lần | Có thể mất thao tác khi mạng hoặc tiến trình lỗi |
| **At-least-once delivery** | Có retry để tăng cơ hội xử lý, message có thể đến lặp | Consumer phải xử lý lặp an toàn |
| **Exactly-once trong một phạm vi** | Một nền tảng có thể đưa ra bảo đảm nhất định cho log/state hoặc transaction của chính nó | Không tự mở rộng sang database khác, email, thanh toán hay hệ thống bên thứ ba |

Một broker quảng cáo “exactly once” không có nghĩa thao tác **“ghi vào database A và trừ tiền tại provider B”** được commit nguyên tử trên cả hai hệ thống. Để bảo đảm đầu cuối, cần nhận diện transaction boundary và side effect ngoài transaction, phối hợp unique constraint, trạng thái nghiệp vụ, idempotency của provider và đối soát.

## 3. Xác định phạm vi thao tác và bất biến an toàn

### 3.1. Sơ đồ luồng thanh toán

```mermaid
flowchart LR
    U["Client"] --> G["API gateway"]
    G --> P["Payment API"]
    P --> DB[("Operation + payment DB")]
    P --> O[("Transactional outbox")]
    O --> B[("Message broker")]
    B --> W["Payment worker"]
    W --> X["Payment provider"]
    W --> DB
    X -. "Timeout / unknown outcome" .-> W
```

Hệ thống phải bảo vệ các cạnh **client → API**, **API → database/outbox**, **broker → consumer** và **worker → provider**. Mỗi ranh giới có cơ chế retry khác nhau; một key ở API chưa bảo vệ được worker nếu worker tạo side effect mới cho mỗi lần nhận message.

### 3.2. Viết bất biến nghiệp vụ trước khi viết code

Ví dụ cho thanh toán:

1. Một `payment_intent_id` hợp lệ được tạo cho **một** ý định thanh toán đã được xác thực và ủy quyền.
2. Trong phạm vi thao tác đó, hệ thống chỉ ghi nhận **tối đa một kết quả thanh toán thành công** theo contract nghiệp vụ.
3. Request có cùng key nhưng khác payload không được âm thầm dùng lại kết quả hoặc thực thi như một thao tác khác.
4. Consumer chỉ chuyển trạng thái hợp lệ; sự kiện cũ, lặp hoặc không đúng chủ thể không thể làm mất quyết định mới.
5. Trạng thái không rõ ở provider được ghi là **cần xác minh**, không tự suy diễn thành thất bại để tạo thanh toán mới.
6. Mọi bước đọc/trả thông tin thanh toán vẫn kiểm tra quyền của tài khoản/tenant hiện tại.
7. Có đủ audit để tìm được từng lần thử và side effect duy nhất mà không ghi secret hoặc thông tin thẻ.

Không dùng idempotency key như bằng chứng người gọi có quyền truy cập thanh toán. Key là **một dấu định danh thao tác**, không phải credential xác thực.

### 3.3. Ranh giới tin cậy và dữ liệu không được tin mặc định

| Điểm vào | Nguy cơ | Kiểm soát bắt buộc |
| --- | --- | --- |
| HTTP header `Idempotency-Key` | Key trùng do cố ý, giá trị quá dài, dò đoán, dùng xuyên tài khoản | Kiểm tra định dạng/độ dài, scope theo danh tính đã xác thực, quota và ràng buộc payload |
| HTTP body | Người gọi đổi số tiền hoặc đối tượng nhưng tái sử dụng key cũ | Canonical request fingerprint, validation và authorization |
| Broker message | Đến lặp, đến trễ, bị sửa metadata, sai tenant | Consumer xác thực nguồn, kiểm tra schema, operation ID và tính hợp lệ chuyển trạng thái |
| Kết quả từ provider | Timeout, response lỗi, webhook lặp hoặc giả mạo | Xác minh nguồn webhook, idempotent processing, đối soát với transaction reference |
| Cache / lock phân tán | Race, hết hạn lease, trạng thái cũ | Ràng buộc bằng unique constraint/transaction ở kho có thẩm quyền |
| Data store / audit | Trùng bản ghi, rò rỉ key, thiếu quyền truy vấn | Ràng buộc duy nhất, RBAC, TTL/retention và dấu vết có giới hạn |

## 4. Hợp đồng idempotency ở HTTP API

### 4.1. Định nghĩa ý nghĩa của một key

Ứng dụng client tạo **một key đủ khó đoán** khi người dùng bắt đầu một hành động logic, giữ nguyên key cho mọi lần retry của hành động đó. Khi bắt đầu **hành động mới**, client tạo key mới. Ví dụ:

```http
POST /v1/payments
Authorization: Bearer <access-token>
Idempotency-Key: 9e4c8d4a-16df-4c97-a8bc-311a83b7f8d6
Content-Type: application/json

{
  "order_id": "ord_demo_042",
  "amount_minor": 850000,
  "currency": "VND"
}
```

Định dạng key trong ví dụ chỉ mang tính minh họa. Nếu dùng UUID, phải tạo theo nguồn ngẫu nhiên phù hợp; có thể dùng định danh khác đủ entropy. Không gửi token thật vào tài liệu, log hoặc ví dụ.

Contract cần ghi rõ:

- **Scope:** theo tenant/chủ thể đã xác thực, loại thao tác và khi cần cả resource; không dùng một bảng key toàn cục để trả dữ liệu xuyên tài khoản.
- **Tham số bất biến:** cùng key phải tương ứng với cùng payload logic. Dấu vân tay nên tính trên biểu diễn **đã xác thực/chuẩn hóa**, không lệ thuộc thứ tự khóa JSON hoặc khác biệt định dạng không có ý nghĩa.
- **Kết quả lặp:** yêu cầu đã thành công có thể nhận lại trạng thái và resource ID hiện tại; server có thể trả cùng response nếu policy cho phép.
- **Đang xử lý:** request lặp trong khi thao tác đang chạy nhận trạng thái rõ, chẳng hạn `202 Accepted` kèm URL tra cứu, hoặc `409 Conflict` với hướng retry phù hợp hợp đồng.
- **Khác payload:** cùng key nhưng thay `amount_minor`, `currency` hay `order_id` phải bị từ chối; không chọn một payload ngẫu nhiên.
- **Retention / expiry:** lưu record đủ lâu so với cửa sổ retry và thời gian xác minh provider; nêu rõ việc dùng key sau khi hết hạn được xử lý thế nào.
- **Giới hạn:** kích thước key, tần suất tạo key, quyền và cách tránh bão request hoặc lưu trữ vô hạn.
- **Bảo mật:** authentication, authorization và giới hạn hiển thị dữ liệu áp dụng trên cả request đầu và request lặp.

### 4.2. Ma trận phản hồi tham khảo

| Tình huống | Hành vi server tham khảo | Vì sao |
| --- | --- | --- |
| Key mới, hợp lệ, payload hợp lệ | Tạo operation bền vững và trả `201` hoặc `202` theo contract | Chỉ có một ý định nghiệp vụ |
| Retry cùng key/payload khi đang thực thi | Trả trạng thái `PROCESSING`/URL tra cứu hoặc conflict tạm | Không chạy một side effect thứ hai |
| Retry cùng key/payload sau thành công | Trả kết quả ổn định hoặc resource hiện hành được phép xem | Giúp client giải quyết timeout |
| Cùng key nhưng payload khác | `409 Conflict` hoặc lỗi contract tương đương, không thực thi mới | Chống nhập nhằng ý định |
| Key của tenant/chủ thể khác | Không trả dữ liệu của bên sở hữu khác; kiểm tra quyền và scope riêng | Chống lộ thông tin xuyên tenant |
| Key đã hết hạn | Theo chính sách định trước; có thể từ chối và yêu cầu tra cứu operation gốc | Tránh tạo side effect mới khi outcome cũ chưa chắc chắn |
| Thao tác đã thất bại vĩnh viễn | Trả kết quả thất bại có thể lặp lại; muốn thao tác khác phải tạo ý định khác | Không làm mờ khác biệt retry và lệnh mới |
| Kết quả provider không rõ | Trả `PENDING_RECONCILIATION` hoặc trạng thái tương đương | Không giả định thất bại và phát lệnh trừ tiền lần nữa |

Mã HTTP chỉ là ví dụ; điều quan trọng là **contract nhất quán** và client biết khi nào retry, khi nào tra cứu, khi nào cần hành động mới. HTTP `409` không tự thay thế việc cung cấp thông tin cho client về trạng thái hiện có.

### 4.3. Phân biệt idempotency với chống replay bảo mật

Một thao tác idempotent về nghiệp vụ vẫn có thể bị lạm dụng nếu attacker liên tục gửi cùng key để dò trạng thái, gây tải hoặc đo sự tồn tại của một giao dịch. Với chức năng nhạy cảm:

- Xác thực đầy đủ **mỗi lần** request, kể cả đọc cached response.
- Kiểm tra quyền truy cập resource ở thời điểm trả kết quả; không tiết lộ thông tin từ kết quả đã cache sau khi người gọi mất quyền.
- Giới hạn kích thước, tần suất, số key mới và thời hạn record.
- Không dùng raw key làm token bearer cho phép bất kỳ ai đọc kết quả; key không thay authorization.
- Với thao tác được xác nhận bởi OTP/challenge, định nghĩa rõ hiệu lực của bằng chứng xác thực và cách retry hợp lệ mà không được dùng lại challenge đã hết hạn để **tạo tác vụ mới**.

Idempotency giảm rủi ro thực thi trùng. **Anti-replay, freshness và authorization** vẫn là các kiểm soát khác cần thiết; không được đánh đồng.

## 5. Kho trạng thái: một operation, một quyết định có thẩm quyền

### 5.1. Dùng unique constraint để phân xử tranh chấp

Trong hệ thống nhiều instance, hai request có thể cùng đến trước khi cache của instance kia được cập nhật. Kiểm tra kiểu “nếu key chưa tồn tại thì insert” không đủ khi hai luồng kiểm tra đồng thời.

Nên có **ràng buộc duy nhất tại nơi lưu có thẩm quyền**, ví dụ khóa tổng hợp:

```text
UNIQUE (tenant_id, authenticated_subject_id, operation_type, idempotency_key)
```

Tùy nghiệp vụ, scope có thể gắn vào account/tenant thay vì user riêng, nhưng phải có định nghĩa nhất quán cho quyền và ý định. Nếu người dùng đổi thiết bị hoặc một service thay người dùng gọi lại, contract phải giải thích cách các chủ thể hợp lệ cùng truy cập một operation. Không dựa vào `subject_id` tự khai trong body.

Lưu tối thiểu:

| Trường | Mục đích |
| --- | --- |
| `operation_id` | Định danh nội bộ ổn định xuyên các hop |
| `tenant_id`, `subject_id`, `operation_type`, `idempotency_key` | Scope chống trùng, giới hạn ranh giới tin cậy |
| `request_fingerprint` | Phát hiện cùng key nhưng khác yêu cầu |
| `status` và `revision` | Xử lý retry, concurrency và thứ tự cập nhật |
| `business_resource_id` | Liên kết đến thanh toán/đơn hàng/tác vụ duy nhất |
| `provider_reference` (khi cần) | Tra cứu kết quả của hệ thống bên ngoài |
| `created_at`, `updated_at`, `expires_at` | Retry window, retention và cleanup |
| `error_code` / kết quả chuẩn hóa | Trả lại outcome có kiểm soát cho client |

Dấu vân tay là fingerprint để **so sánh yêu cầu**, không phải cách ẩn danh. Nếu payload có dữ liệu có thể suy đoán hoặc dữ liệu nhạy cảm, cân nhắc fingerprint theo dữ liệu đã chuẩn hóa và hạn chế lưu/đọc; có thể dùng HMAC có khóa phù hợp khi cần chống dò từ fingerprint. Không đưa raw payload và secrets vào bảng idempotency chỉ để debug.

### 5.2. Máy trạng thái có lý do rõ ràng

```mermaid
stateDiagram-v2
    [*] --> RECEIVED: Chấp nhận key + payload
    RECEIVED --> PROCESSING: Worker claim công việc
    PROCESSING --> SUCCEEDED: Xác nhận side effect thành công
    PROCESSING --> FAILED_FINAL: Lỗi kết thúc không thể retry hợp lệ
    PROCESSING --> UNKNOWN: Timeout / kết quả bên ngoài chưa rõ
    UNKNOWN --> SUCCEEDED: Đối soát thấy đã thành công
    UNKNOWN --> FAILED_FINAL: Đối soát xác minh chưa thực hiện và kết thúc
    UNKNOWN --> PROCESSING: Retry có kiểm soát sau khi xác minh an toàn
    PROCESSING --> PROCESSING: Gia hạn lease hợp lệ / attempt mới
    SUCCEEDED --> [*]
    FAILED_FINAL --> [*]
```

`UNKNOWN` thể hiện **bất định cần đối soát**, không đồng nghĩa `FAILED_FINAL`. Tương tự, hết lease của worker không chứng minh external side effect chưa xảy ra. Trạng thái `SUCCEEDED` không được tự trở lại `PROCESSING` chỉ vì một event cũ đến trễ.

Một số quy trình có trạng thái riêng `REJECTED` cho yêu cầu không hợp lệ trước khi được chấp nhận; cần phân biệt lỗi validation/authorization với lỗi xảy ra **sau khi** tạo operation. Không nhất thiết lưu mãi mọi request bị từ chối ở API như một operation nghiệp vụ.

### 5.3. Pseudocode: transaction nhận request và outbox

Mục tiêu: **tạo operation và bản ghi lệnh gửi đi trong cùng một transaction**. Code sau là pseudocode, không phải cú pháp SQL/ORM có thể chạy trực tiếp.

```text
function submit_payment(authenticated_context, request, idempotency_key):
    principal = verify_identity(authenticated_context)
    require_authorized_to_pay(principal, request.order_id)
    validated = validate_and_normalize(request)

    scope = (principal.tenant_id, principal.subject_id,
             "payment:create", idempotency_key)
    fingerprint = secure_fingerprint(validated)

    begin_transaction()

    inserted = insert_operation_if_absent(
        unique_scope=scope,
        fingerprint=fingerprint,
        status="RECEIVED",
        operation_id=new_random_operation_id()
    )

    if not inserted:
        existing = read_operation_for_scope(scope)
        if existing.fingerprint != fingerprint:
            commit_transaction()
            return KEY_REUSED_WITH_DIFFERENT_REQUEST
        commit_transaction()
        return response_for_existing_operation(existing, principal)

    operation = inserted.operation
    insert_business_payment_intent(
        operation_id=operation.id,
        order_id=validated.order_id,
        amount_minor=validated.amount_minor,
        currency=validated.currency
    )
    insert_outbox_event(
        event_id=stable_id_for(operation.id, "payment.requested"),
        operation_id=operation.id,
        type="payment.requested"
    )

    commit_transaction()
    return ACCEPTED(operation.id)
```

Ở lần trùng, logic trả dữ liệu phải tiếp tục kiểm tra authorization; ví dụ đơn hàng có thể đã chuyển chủ thể hoặc quyền xem đã bị thu hồi. Các bước insert phải tuân thủ ràng buộc duy nhất và isolation semantics của database thật. Một số database có hành vi khác nhau khi conflict, cần kiểm thử race trong implementation thực tế.

**Góc độ phòng vệ chiều sâu:** ngoài unique key idempotency, tạo unique constraint cho `business_payment_intent(operation_id)` và những bất biến nghiệp vụ khác. Việc client gửi **key mới** cho cùng một ý định cũ có thể cần thêm mã `checkout_session_id` hoặc `business_intent_id` được quản lý phía server; không suy luận hai ý định giống nhau chỉ vì cùng số tiền.

## 6. Transactional outbox và idempotent consumer

### 6.1. Vì sao ghi DB rồi publish event có điểm lỗi?

Giả sử API tạo đơn thành công trong database, sau đó gọi broker để phát `payment.requested`. Nếu process crash **sau DB commit nhưng trước publish**, đơn tồn tại nhưng worker không biết phải thanh toán. Nếu publish trước DB commit rồi transaction rollback, worker có thể thực hiện một hành động cho đơn không tồn tại.

**Transactional outbox** ghi bản ghi công việc (outbox event) cùng transaction với thay đổi nghiệp vụ. Một relay sau đó publish event; relay có thể gửi lại nhiều lần, vì vậy consumer vẫn cần cơ chế xử lý lặp.

```mermaid
sequenceDiagram
    participant A as API
    participant D as Database
    participant R as Outbox relay
    participant B as Broker
    participant W as Worker
    A->>D: Transaction: insert operation + outbox
    D-->>A: Commit
    A-->>A: Trả operation ID
    R->>D: Đọc outbox chưa gửi
    R->>B: Publish event ID ổn định
    B-->>R: Ack
    R->>D: Mark delivered
    Note over R,B: Crash trước mark delivered có thể gửi lại
    B->>W: Deliver event (có thể lặp)
    W->>D: Claim / dedup theo event và operation
```

Outbox làm cho **thay đổi nghiệp vụ và ý định phát event** nhất quán trong cùng database transaction; nó không bảo đảm broker chỉ giao một lần và không tự bảo đảm side effect tại provider xảy ra một lần.

### 6.2. Consumer: inbox / bảng processed message

Consumer nhận event mang `event_id` và `operation_id`. Cần xác minh nguồn, schema, tenant và tính hợp lệ thao tác; sau đó kiểm tra dedup trong transaction liên quan tới thay đổi cục bộ.

```text
on_message(message):
    verify_source_and_schema(message)
    require_known_operation_and_tenant(message.operation_id, message.tenant)

    begin_transaction()
    if inbox_already_contains(consumer_name, message.event_id):
        commit_transaction()
        acknowledge(message)
        return

    claim_or_validate_operation_transition(message.operation_id)
    apply_local_effect_once(message)
    insert_inbox_record(consumer_name, message.event_id)
    commit_transaction()

    acknowledge(message)
```

**Điều kiện quan trọng:** `apply_local_effect_once` chỉ áp dụng cho side effect **bên trong cùng transaction cục bộ**. Nếu nó gọi payment provider hoặc gửi email qua mạng, transaction của database không thể atomically commit kết quả ở bên ngoài. Khi đó cần tách bước gọi bên ngoài thành một operation có định danh ổn định, trạng thái và cơ chế reconcile riêng.

Cũng cần dedup ở **mức business operation**: hai event ID khác nhau vẫn có thể cùng yêu cầu một thanh toán. Vì vậy ràng buộc `operation_id`, business unique constraint và state machine là lớp bảo vệ bổ sung cho inbox.

### 6.3. Worker song song, lease và fencing

Hai worker có thể cùng xử lý khi lease hết hạn hoặc network partition. Distributed lock kiểu `SETNX` với TTL không đủ để bảo đảm một tác vụ ngoài hệ thống chỉ chạy một lần: worker cũ có thể tiếp tục sau khi lock hết hạn.

Hướng thiết kế:

- Dùng **claim có điều kiện** tại kho có thẩm quyền, chẳng hạn cập nhật trạng thái/revision bằng compare-and-swap.
- Nếu dùng lease, ghi nhận `lease_owner`, `lease_deadline` và khi thích hợp **fencing token** tăng đơn điệu để hệ thống nhận phía sau có thể từ chối tác nhân cũ.
- Sau khi worker có quyền xử lý, vẫn dùng idempotent operation ID ở từng side effect cục bộ.
- Chỉ ack message theo contract khi trạng thái đã được ghi bền vững; ack quá sớm làm mất việc, ack quá muộn có thể tạo duplicate.
- Tránh quy trình dựa hoàn toàn vào bộ nhớ tiến trình hoặc cache không bền; cần hiểu cơ chế failover và tính nhất quán của data store.

Fencing chỉ giúp khi **tài nguyên nhận side effect thực sự kiểm tra fencing token**; không thể tự giả định payment provider hỗ trợ nó.

## 7. Tác động bên ngoài: idempotency không dừng ở database

### 7.1. Timeout tại nhà cung cấp thanh toán

Ví dụ worker gửi lệnh thu tiền tới provider. Provider có thể trả mã giao dịch hoặc timeout. Khi timeout, không có cơ sở chắc chắn cho rằng lệnh chưa được xử lý.

Cách xử lý an toàn là:

1. Tạo và lưu **provider operation reference ổn định**, gắn với payment intent của hệ thống.
2. Nếu provider hỗ trợ idempotency key, dùng **cùng key cho mọi attempt của cùng thao tác** trong phạm vi và thời gian provider cam kết hỗ trợ.
3. Khi nhận timeout, đánh dấu `UNKNOWN`/`PENDING_RECONCILIATION` và tra cứu transaction/status từ provider theo reference đáng tin.
4. Nếu xác minh provider đã thành công, ghi nhận cùng một business result; nếu xác minh chắc chắn chưa thực hiện, quyết định có retry theo hợp đồng.
5. Nếu provider không hỗ trợ idempotency hoặc không thể xác minh trạng thái, giới hạn tự động retry và chuyển sang quy trình đối soát/điều tra để tránh thu tiền trùng.
6. Xác minh callback/webhook (chữ ký, thời gian, replay policy) và xử lý callback lặp bằng event/transaction reference. **Webhook không phải bằng chứng tin cậy chỉ vì chứa operation ID đúng.**

Định nghĩa “thành công” cũng cần thống nhất: `authorized`, `captured`, `settled` và `refunded` có thể là các trạng thái khác nhau. Một khoản tiền có hai bước authorize/capture phải có **idempotency riêng cho từng thao tác** và quy tắc không capture hai lần ngoài ý định.

### 7.2. Chống tạo side effect hai lần bằng business key

Trong một số nghiệp vụ, mã giao dịch do hệ thống sinh (`payment_intent_id`) mới là căn cứ duy nhất; client key chỉ dùng để nối các lần retry của API.

```text
Client idempotency key  ──>  API operation ID
                             │
                             ├──> Payment intent ID (unique)
                             │       │
                             │       ├──> Provider authorize key (stable)
                             │       └──> Provider capture key (stable per capture)
                             │
                             └──> Outbox event ID / consumer dedup
```

Mỗi id có **ngữ nghĩa và phạm vi riêng**. Không tái sử dụng key cho hai hành động khác nhau như authorize và capture chỉ vì cùng đơn hàng. Không để một thông báo `payment.succeeded` đến trễ làm mở lại đơn đã bị hủy nếu state machine đã quy định không thể chuyển như vậy.

### 7.3. Saga, bù trừ và giới hạn của “rollback”

Một giao dịch đa dịch vụ có thể gồm đặt hàng, giữ kho, thu tiền và tạo vận đơn. Thường không có transaction nguyên tử phủ lên tất cả. **Saga** tổ chức chuỗi bước với trạng thái và hành động bù trừ khi cần.

Ví dụ:

```text
OrderCreated
  -> ReserveInventory (unique by order_id)
  -> AuthorizePayment (unique by payment_intent_id)
  -> CommitOrder
  -> ScheduleShipping (unique by shipment_intent_id)

Nếu AuthorizePayment thất bại xác nhận:
  -> ReleaseInventory (chỉ release reservation còn hiệu lực)
  -> MarkOrderFailed

Nếu kết quả provider UNKNOWN:
  -> Không tạo authorize mới bằng key khác
  -> ReconcilePayment
  -> Sau khi biết kết quả mới chọn tiếp tục hoặc bù trừ
```

**Bù trừ không phải đảo ngược thời gian**: hoàn tiền không loại bỏ ngay mọi tác động của một lần thu tiền; gửi email báo hủy không xóa email đã gửi; một khoản phí dịch vụ hoặc hậu quả pháp lý có thể vẫn tồn tại. Vì vậy từng bước và từng hành động bù trừ cũng cần idempotent, có audit và điều kiện chuyển trạng thái rõ.

## 8. Các kiểm soát bảo mật của idempotency

### 8.1. Least privilege và kiểm tra quyền tại mỗi lớp

- API xác thực người gọi và kiểm tra quyền trên **tài nguyên nghiệp vụ thực** trước khi tạo hoặc đọc lại operation.
- Worker chỉ có quyền thực hiện action cần thiết với resource thuộc scope đã được xác nhận, không có credential quản trị rộng “để retry cho tiện”.
- Broker topic, inbox, outbox và database có quyền đọc/ghi tách theo service; event không tự cấp quyền truy cập dữ liệu của tenant khác.
- Bản ghi `operation_id` hoặc `idempotency_key` không thay thế authorization. Người có được ID từ log không mặc nhiên được xem hoặc cập nhật giao dịch.
- Thay đổi quyền giữa các lần retry phải được phản ánh khi truy vấn kết quả; không phát lại response nhạy cảm đã cache cho người không còn quyền.

### 8.2. Mặc định an toàn và lỗi không rõ kết quả

Những hành động cần được chặn thay vì đoán:

- **Không tìm thấy record nhưng có dấu hiệu operation cũ chưa được đối soát**: không tự tạo thanh toán mới chỉ vì record key đã hết TTL.
- **Không đọc được kho trạng thái**: không coi sự im lặng là “key mới”; chọn cách từ chối/tạm hoãn có kiểm soát.
- **Provider timeout**: không tự gọi lại bằng provider key mới.
- **Authorization không kiểm chứng được**: không dùng kết quả cache để bỏ qua chính sách.
- **Message không xác minh được nguồn**: không tin payload dù `operation_id` trông hợp lệ.

Với nghiệp vụ có rủi ro thấp hơn, có thể cân nhắc chiến lược khác nếu được thiết kế và kiểm chứng phù hợp. Nguyên tắc là fail-safe theo **phạm vi tác động**, không gây gián đoạn toàn bộ sản phẩm ngoài nhu cầu bảo vệ.

### 8.3. Quản lý key, retention và thông tin nhạy cảm

| Quyết định | Hướng thiết kế |
| --- | --- |
| Định dạng và entropy key | Giới hạn độ dài, loại ký tự, dùng nguồn ngẫu nhiên phù hợp, không tạo từ email/số tài khoản |
| Scope key | Ràng buộc tenant/chủ thể đã xác thực + operation type; nếu cần thêm business intent |
| Dấu vân tay payload | So sánh yêu cầu chuẩn hóa; không lưu toàn body nhạy cảm; bảo vệ fingerprint |
| TTL | Dài hơn cửa sổ retry và quy trình đối soát; tránh tạo duplicate sau khi xóa record |
| Quota | Giới hạn số key mới và tốc độ theo tenant/principal; chống lạm dụng bộ nhớ |
| Logging | Ghi operation ID/reference phù hợp, trạng thái và reason code; không in access token, payload nhạy cảm |
| Response cache | Không lưu vô thời hạn dữ liệu thanh toán/PII; kiểm tra quyền mỗi lần trả |
| Cleanup | Tách lịch sử audit nghiệp vụ cần giữ với bộ nhớ dedup ngắn hạn; có kế hoạch an toàn khi record hết hạn |

Một key dễ đoán hoặc dùng chung toàn hệ thống có thể bị dùng để gây nhiễu trạng thái hoặc dò thông tin. Tuy vậy, **key ngẫu nhiên dài không tự bảo đảm chống truy cập trái phép**; scope và authorization mới là nền tảng.

### 8.4. Bề mặt tấn công do retry và duplicate

Một attacker có thể khai thác retry để:

1. Gửi nhiều key mới cho một mục đích nhằm vượt dedup và gây nhiều side effect.
2. Gửi cùng key với payload khác nhằm gây race hoặc tạo xung đột trong hệ thống.
3. Dùng key của người khác để dò giao dịch hoặc lấy response cache.
4. Gửi message cũ để ghi đè trạng thái mới hoặc kích hoạt lại quyền đã thu hồi.
5. Tạo bão key khiến bảng dedup, queue hoặc provider bị quá tải.

Giải pháp cần kết hợp **business invariant + idempotency + authorization + rate limiting + validation + replay protection + observability**. Idempotency không thay thế bất cứ lớp bảo vệ nào trong số đó.

## 9. Observability: chứng minh không có side effect trùng

### 9.1. Tín hiệu nên thu

| Metric / event | Mục đích | Lưu ý quyền riêng tư |
| --- | --- | --- |
| `idempotency.requests_total{outcome}` | Phân biệt `new`, `reused`, `conflict`, `in_progress` | Không dùng raw key hoặc user ID làm nhãn metric |
| `operation.inflight` và tuổi operation | Phát hiện xử lý treo, unknown kéo dài | Tổng hợp theo service/operation type |
| `consumer.duplicate_events_total` | Phát hiện broker giao lại hoặc worker xử lý lặp | Đếm theo event family, không dùng event ID làm label |
| `outbox.pending_age_seconds` | Tìm sự kiện chưa publish hoặc relay lỗi | Cảnh báo cả tình trạng mất telemetry |
| `provider.unknown_outcomes_total` | Tìm những thanh toán cần đối soát | Dùng link tra cứu có phân quyền |
| `business.duplicate_prevented_total` | Đo số lần unique constraint/business rule chặn hiệu lực lặp | Không diễn giải số tăng là có lỗ hổng đã xảy ra |
| `operation.state_transitions_total` | Kiểm tra chuyển trạng thái bất thường | Giới hạn số nhãn và có audit riêng cho trường hợp nhạy cảm |

Log có thể dùng `trace_id`, `operation_id`, `attempt_number`, `event_id` dạng tham chiếu được bảo vệ. **Không dùng những ID có cardinality cao làm metric labels**. Khi nhận nhiều retry hợp lệ, số request có thể lớn hơn số operation thành công; metric kết quả nghiệp vụ phải gắn vào operation ID để tránh nhân đôi.

### 9.2. Alert nên dẫn tới hành động

Ví dụ alert hữu ích:

> **[HIGH] Payment operations UNKNOWN quá ngưỡng quy định**  
> Hệ thống đang có thao tác với kết quả từ provider chưa được xác minh; không mở retry bằng key mới. Kiểm tra độ trễ đối soát, tình trạng outbox/consumer và runbook provider. Owner: Payment On-call. Link dashboard và danh sách operation có phân quyền.

Cảnh báo cần nêu số lượng, thời gian, scope, owner và hành động; không đưa dữ liệu thẻ, họ tên khách hàng, access token hoặc raw provider response vào kênh chat/pager.

### 9.3. Ba câu hỏi khi có sự cố

Khi một đơn bị nghi thu tiền hai lần, cần tìm:

1. Có **hai ý định nghiệp vụ hợp lệ** khác nhau hay chỉ một ý định bị retry?
2. Có bao nhiêu operation ID, provider reference, event và attempt; chúng liên quan với nhau như thế nào?
3. Bằng chứng cuối cùng từ kho nghiệp vụ và provider xác nhận bao nhiêu side effect đã xảy ra?

Không khẳng định “chỉ xử lý một lần” chỉ từ một dòng log `payment.succeeded`. Có thể log bị mất hoặc worker cũ vẫn gọi provider sau khi lease hết hạn.

## 10. Kiểm thử lỗi và race condition

### 10.1. Ma trận kiểm thử

| Kịch bản | Kỳ vọng |
| --- | --- |
| Client gửi lại cùng key/payload sau timeout | Một operation, một hiệu lực; kết quả hoặc trạng thái truy vấn được |
| Hai request đến đồng thời trên hai API instance | Unique constraint phân xử, không tạo hai payment intent |
| Cùng key nhưng thay số tiền hoặc tài nguyên | Trả lỗi conflict, không thực thi thay đổi |
| Key thuộc tenant khác | Không đọc được kết quả hoặc ghi đè trạng thái của bên kia |
| Quyền xem đơn bị thu hồi giữa hai lần gọi | Retry không làm lộ cached response nhạy cảm |
| API crash trước DB commit | Không có operation/outbox nửa vời; client có thể retry theo contract |
| API crash sau commit nhưng trước response | Retry tìm lại operation đã ghi, không tạo mới |
| Relay publish xong nhưng crash trước đánh dấu delivered | Event có thể lặp; consumer dedup hiệu lực |
| Consumer crash trước commit local effect | Event được giao lại và thực thi đúng một lần ở transaction cục bộ |
| Consumer crash sau commit nhưng trước ack | Event đến lại; inbox/business unique ngăn lặp |
| Hai worker claim khi lease hết hạn | Chuyển trạng thái có phiên bản/fencing phù hợp; side effect vẫn được bảo vệ |
| Provider thu tiền nhưng response timeout | Chuyển trạng thái UNKNOWN, đối soát, không tự tạo khoản thu mới |
| Webhook provider đến lặp hoặc sai thứ tự | Xác minh nguồn, dedup, không chuyển từ trạng thái cuối về trạng thái cũ |
| Hủy đơn trong lúc thanh toán chưa rõ | Giữ trạng thái nghiệp vụ an toàn, reconcile trước compensation |
| Bảng idempotency/DB không truy cập được | Không coi mọi key là mới và tạo side effect trùng |
| Key hết TTL nhưng tác vụ cũ chưa xác minh | Không tạo ý định mới trái bất biến; có cơ chế tra cứu business ID |
| Retry ồ ạt bằng nhiều key mới | Quota/rate limit, giới hạn tài nguyên và kiểm soát theo business intent |
| Audit/metrics bị gián đoạn | Báo mất quan sát, không coi vắng lỗi là không có duplicate |

### 10.2. Fault injection có kiểm soát

Một bài kiểm thử có ý nghĩa phải mô phỏng **đứt mạng đúng tại ranh giới commit**, không chỉ gửi hai request liên tiếp khi hệ thống đang bình thường. Chọn các điểm cắt:

```text
A. Trước khi tạo operation
B. Sau khi tạo operation/outbox nhưng trước trả response
C. Sau khi relay publish, trước khi ghi trạng thái delivered
D. Sau khi consumer commit local effect, trước khi ack
E. Sau khi provider nhận lệnh, trước khi trả response
F. Trong lúc lease worker cũ hết hạn và worker mới bắt đầu
G. Sau khi người dùng mất quyền xem, trước lần retry đọc kết quả
```

Tại mỗi điểm, thu bằng chứng từ database, outbox/inbox, provider sandbox và audit để đối chiếu **số ý định nghiệp vụ, số attempt, số side effect thực tế**. Dùng tài khoản và giao dịch mô phỏng trong môi trường được kiểm soát; không cần gây mất tiền hoặc lỗi dữ liệu người dùng thật.

### 10.3. Bằng chứng chấp nhận

Những tiêu chí sau mạnh hơn chỉ kiểm tra “API không lỗi”:

- Mọi retry cùng ý định đều gắn đúng **một** business operation; không có side effect trùng.
- Khi payload khác, hệ thống không chấp nhận lại key cũ.
- Retry không vượt qua authorization hoặc ranh giới tenant.
- Record, outbox và business state nhất quán theo transaction; consumer chịu được giao lại.
- Unknown external outcome luôn có đường đối soát rõ ràng, không được tự tính là thất bại.
- State machine không cho phép event cũ phục hồi quyền/đơn hàng đã kết thúc.
- Kết quả được quan sát và chứng minh cả khi hệ thống gặp lỗi ở nhiều thời điểm.

## 11. Tình huống thực hành: hai lần trừ điểm cho cùng một bài nộp

**Bối cảnh.** Nền tảng học trực tuyến có dịch vụ `submission-api` nhận bài làm và đẩy event `submission.graded` qua broker. Dịch vụ `reward-worker` cộng điểm thành tích cho người học. Broker dùng at-least-once delivery. Trong một lần deploy, worker đã cộng 50 điểm vào database nhưng crash trước khi ack; broker gửi lại event và worker cộng thêm 50 điểm.

Đội kỹ thuật đề xuất “đặt Redis lock 30 giây để ngăn lặp” và bỏ qua những cải tiến khác.

### 11.1. Phân tích

**Lỗi gốc:** hiệu lực `add_points(+50)` không idempotent; worker không có ràng buộc nghiệp vụ xác định sự kiện chấm một bài chỉ được cộng điểm một lần. Redis lock có thể giảm xử lý đồng thời nhưng không giải quyết crash sau commit và trước ack, hoặc worker cũ hoạt động sau TTL.

**Invariant:** với cặp `(student_id, submission_id, reward_rule_version)` đã được xác minh, có **tối đa một** khoản cộng điểm cho một lần chấm được công nhận; việc chấm lại theo chính sách riêng phải có định danh thay đổi rõ. Event không tự cho phép worker sửa điểm của sinh viên ngoài scope đã xác thực.

**Thiết kế tham khảo:**

```text
DB transaction:
    verify authoritative submission + grade state
    INSERT INTO reward_ledger(
        student_id, submission_id, rule_version, amount
    )
    ON CONFLICT (student_id, submission_id, rule_version)
    DO NOTHING

    if insert_succeeded:
        UPDATE student_points SET total = total + amount
    record_processed_message_if_needed()
COMMIT
acknowledge_broker_message()
```

Đây là pseudocode: câu lệnh và cách nhận biết `insert_succeeded` tùy database. **Ledger unique constraint và cập nhật điểm phải nằm trong cùng transaction** để không có trường hợp đã ghi ledger nhưng chưa cộng điểm, hoặc ngược lại. Nếu điểm có thể thay đổi do chấm lại, cần mô hình **event adjustment** với định danh và luật riêng thay vì tái dùng cùng ledger key tùy tiện.

### 11.2. Kiểm thử lời giải

1. Giao cùng `submission.graded` 20 lần với `event_id` ổn định hoặc các event ID khác nhau nhưng cùng business intent.
2. Cho hai worker xử lý song song, rồi crash một worker sau cập nhật database nhưng trước ack.
3. Xác nhận ledger có đúng một bản ghi cho scope, tổng điểm tăng 50 chứ không tăng 100 hay 1.000.
4. Thử event cùng `submission_id` nhưng `student_id` khác, chữ ký/nguồn không hợp lệ và yêu cầu vượt quyền; phải bị từ chối hoặc cô lập.
5. Mô phỏng bài được chấm lại với `reward_rule_version` hoặc sự kiện điều chỉnh hợp lệ; kiểm tra quy tắc cộng/trừ riêng, không làm trùng thưởng.

Bài tập này cho thấy idempotency cần bảo vệ **bất biến nghiệp vụ tại nguồn dữ liệu có thẩm quyền**, không chỉ chặn các request trùng có cùng nội dung.

### 11.3. Câu hỏi tự luyện

Một ứng dụng thanh toán nhận hai request có cùng amount và currency nhưng **khác idempotency key** trong vòng một giây. Có nên tự động gộp chúng thành một giao dịch không?

**Gợi ý:** không thể kết luận chỉ từ số tiền. Hãy xác minh đây là hai hành động mua độc lập hay cùng checkout intent; xét `order_id`, `checkout_session_id`, sự chấp thuận thanh toán, trạng thái đơn và hợp đồng API. Thiết kế business identity giúp chặn thanh toán trùng ngoài ý muốn nhưng vẫn cho phép hai giao dịch hợp lệ có cùng số tiền.

## 12. Những sai lầm thường gặp

| Dấu hiệu | Rủi ro | Cách khắc phục |
| --- | --- | --- |
| Check key trong cache rồi insert | Hai instance cùng vượt check trước khi ghi | Unique constraint và transaction tại nguồn có thẩm quyền |
| Dùng lock 30 giây làm cơ chế duy nhất | Lease hết hạn, process crash, network partition | Fencing/claim có kiểm soát và idempotent business effect |
| Dùng cùng key nhưng bỏ qua khác biệt payload | Một ý định bị nhập nhằng số tiền hoặc tài nguyên | Fingerprint canonical request, trả conflict |
| Key dùng chung toàn hệ thống | Trùng hoặc truy cập dữ liệu xuyên tenant | Scope gắn với danh tính đã xác thực, operation type và resource phù hợp |
| Dùng key như access token | Người nhặt được key xem được dữ liệu | Xác thực, phân quyền ở mỗi lần gọi và trả kết quả |
| Ack broker trước commit | Mất thông điệp khi worker crash | Ack sau khi state đủ bền theo contract |
| Publish event sau DB commit không có outbox | Đơn hàng tồn tại nhưng không có event | Transactional outbox và relay |
| Gọi provider lại bằng key mới khi timeout | Có thể trừ tiền hai lần | Reuse provider reference, trạng thái unknown và reconcile |
| Giả định “exactly once” của broker là toàn cục | Side effect ở hệ thống ngoài transaction vẫn có thể lặp | Bảo vệ tại từng boundary và business intent |
| Xóa record quá sớm | Retry muộn tạo operation mới | TTL phù hợp, business key và chiến lược tra cứu outcome |
| Cache response nhưng không kiểm tra lại quyền | Rò rỉ dữ liệu sau thay đổi authorization | Reauthorize và giới hạn nội dung được cache |
| Log raw key, token hoặc payload | Lộ dữ liệu và tăng khả năng dò trạng thái | Chỉ ghi tham chiếu an toàn, hạn chế retention |
| Đánh dấu timeout là FAILED_FINAL | Retry tạo side effect mới dù provider đã xử lý | Trạng thái UNKNOWN và quy trình đối soát |
| Chỉ thử duplicate tuần tự | Bỏ sót race đồng thời và crash windows | Test concurrency, fault injection, replay và trạng thái cuối |

## 13. Checklist review trước khi phát hành distributed operation

- [ ] Đã định nghĩa **ý định nghiệp vụ** và invariant về side effect tối đa một lần theo scope cụ thể.
- [ ] Biết những chặng có retry, duplicate, timeout, message đảo thứ tự và worker chạy đồng thời.
- [ ] Client giữ nguyên idempotency key cho cùng ý định và tạo key mới cho ý định mới.
- [ ] API xác thực key, giới hạn kích thước/tần suất và scope theo chủ thể/tenant đã xác thực.
- [ ] Có canonical request fingerprint, xử lý conflict rõ khi key cũ mang payload khác.
- [ ] Response khi `PROCESSING`, `SUCCEEDED`, `FAILED_FINAL` và `UNKNOWN` được tài liệu hóa.
- [ ] Key không thay thế credential; quyền truy cập và tenant isolation được kiểm tra ở mỗi lần gọi.
- [ ] Kho có thẩm quyền dùng unique constraint/transaction, không chỉ check-then-insert hoặc Redis lock.
- [ ] Thay đổi nghiệp vụ và outbox event được lưu cùng transaction.
- [ ] Consumer có inbox/event dedup và ràng buộc theo business operation, ack đúng thời điểm.
- [ ] Side effect bên ngoài có key/reference ổn định, chính sách retry và đối soát khi outcome không rõ.
- [ ] Lease, state revision và event đến trễ không thể ghi đè kết quả cuối hoặc tạo effect trùng.
- [ ] Saga và hành động bù trừ có idempotency riêng, không giả định hoàn tác là transaction nguyên tử.
- [ ] Record TTL/retention phù hợp cửa sổ retry và tình huống xử lý muộn; không để tái tạo operation sai.
- [ ] Có kiểm soát tài nguyên, quota, chống replay và quản lý thông tin nhạy cảm trong log/trace.
- [ ] Metric, alert, audit và runbook phân biệt số lần thử với số thao tác thực sự thành công.
- [ ] Đã thử race, crash trước/sau commit, outbox publish lặp, timeout provider và quyền bị thu hồi.
- [ ] Đội API, worker, database, SRE và bảo mật thống nhất owner, cách xử lý incident và điều kiện đóng.

## Kết luận

**Idempotency của distributed operation** là lời cam kết về **hiệu lực nghiệp vụ khi cùng một thao tác được yêu cầu nhiều lần**, chứ không phải lời hứa rằng mạng sẽ không bao giờ gửi message lặp. Thiết kế đúng bắt đầu từ định danh ý định và bất biến nghiệp vụ, dùng unique constraint/transaction ở nơi lưu có thẩm quyền, outbox/inbox cho xử lý bất đồng bộ, cùng key/reference ổn định và đối soát với hệ thống bên ngoài. Khi kết hợp kiểm tra danh tính, phân quyền, bảo vệ key, state machine và kiểm thử ở các thời điểm lỗi, một giao dịch phân tán vẫn có thể vận hành an toàn dù request timeout, worker crash hoặc message được gửi lại nhiều lần. Đây là cách áp dụng đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và xử lý lỗi an toàn vào kiến trúc phân tán.
