# API response filtering — Lọc, masking và redaction dữ liệu trước khi trả phản hồi API

## 1. API response filtering là gì?

**API response filtering** là việc kiểm soát **những dữ liệu nào được phép xuất hiện trong phản hồi của API** dựa trên mục đích nghiệp vụ, danh tính và quyền của người gọi, phạm vi bản ghi, nhãn nhạy cảm và hợp đồng đầu ra. Cơ chế có thể bao gồm:

- **Loại bỏ trường (field omission):** không trả `payment_reference` vì tác vụ không cần.
- **Phép chiếu cho phép (allowlist/projection):** chỉ tạo output từ các trường đã duyệt.
- **Masking:** giữ một phần giá trị có mục đích, ví dụ `***1234`, che phần còn lại.
- **Redaction:** thay hoặc bỏ toàn bộ nội dung nhạy cảm, ví dụ `[REDACTED]`.
- **Field-level authorization:** chỉ người có quyền phù hợp mới thấy một trường ở dạng đầy đủ.
- **Row-level authorization:** không trả bất kỳ trường nào của một bản ghi nằm ngoài phạm vi được phép.
- **Purpose- và recipient-aware transformation:** cùng một bản ghi có thể tạo ra phản hồi khác nhau cho khách, nhân viên hỗ trợ, nhà vận chuyển và đối tác.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, chủ đề này là một kỹ thuật thực hành quan trọng của **phân loại và tối thiểu hóa dữ liệu**. Dữ liệu có thể được lưu hợp lệ trong hệ thống nguồn nhưng **không có nghĩa mọi API tiêu thụ nguồn đều được phép trả toàn bộ dữ liệu đó**.

Ví dụ, một bảng đơn hàng chứa `customer_email`, `delivery_address`, `payment_reference`, `order_total` và `shipment_status`. API “xem trạng thái giao hàng” có thể chỉ cần:

~~~json
{
  "orderRef": "ORD-TEST-1042",
  "shipmentStatus": "IN_TRANSIT",
  "statusUpdatedAt": "2026-11-30T08:15:00Z"
}
~~~

Đây là phản hồi được **thiết kế cho mục đích**, chứ không phải entity nguồn đã được serialize toàn bộ rồi dùng CSS ẩn phần nhạy cảm.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt response filtering, masking, redaction, tokenization, pseudonymization và encryption.
2. Xác định quyền theo **actor × action × row × field × purpose × recipient**.
3. Thiết kế DTO/response contract dạng allowlist và hạn chế dữ liệu từ tầng truy vấn.
4. Xử lý các trường nhạy cảm trong JSON lồng nhau, mảng, lỗi, header và metadata.
5. Triển khai một ví dụ ứng dụng Java/Spring Boot không trả entity trực tiếp.
6. Nhận diện rủi ro tại GraphQL, gRPC, REST, batch export, streaming và caching.
7. Đặt đúng ranh giới tin cậy cho masking/redaction và không phụ thuộc frontend.
8. Xây kiểm thử hồi quy chống field leakage, IDOR/BOLA, schema drift và logging leak.
9. Thiết kế monitoring, policy version, retention và kiểm soát bên nhận.

## 2. Vì sao lọc phản hồi API liên quan trực tiếp tới data minimization?

Một API có thể có quyền truy cập database rộng để xử lý nghiệp vụ, nhưng **client chỉ cần một phần nhỏ thông tin**. Nếu service trả tất cả trường, rủi ro dữ liệu tăng ở:

- Thiết bị và bộ nhớ ứng dụng của người nhận.
- Browser developer tools, network inspector và mobile logs.
- Gateway, reverse proxy và CDN có cache response.
- Application performance monitoring (APM), debug traces.
- File HAR, ảnh chụp màn hình hoặc ticket support.
- Tích hợp bên thứ ba nhận API response rồi lưu riêng.
- AI agent/tool nhận output chứa trường không cần.
- Các bản export, cache và lịch sử replay sau khi dữ liệu nguồn thay đổi.

**Trả nhiều dữ liệu hơn nhu cầu không chỉ là vấn đề băng thông.** Nó tạo thêm nơi thông tin cá nhân và bí mật doanh nghiệp có thể tồn tại, liên kết hoặc bị truy cập.

### 2.1. Quyết định bảo vệ phải xảy ra trước egress

~~~mermaid
flowchart LR
  A["Authenticated caller"] --> B["Action + purpose authorization"]
  B --> C["Row-scoped query"]
  C --> D["Approved field projection"]
  D --> E["Field masking / redaction"]
  E --> F["Response contract validation"]
  F --> G["API response to approved recipient"]
  B -. "deny" .-> H["Minimal error"]
  F -. "audit metadata" .-> I["Protected audit"]
~~~

Đây là mô hình lý tưởng. Một ứng dụng legacy có thể đọc nhiều trường rồi lọc ở service; nhưng khi có thể, nên **giới hạn ngay ở truy vấn**, vì dữ liệu không nạp vào bộ nhớ service sẽ ít có cơ hội rơi vào trace, log, mapper hay cache.

### 2.2. Tối thiểu hóa theo ba trục

| Trục | Câu hỏi | Ví dụ |
|---|---|---|
| **Rows** | User được đọc bản ghi nào? | Chỉ đơn thuộc tenant và assignment |
| **Fields** | Trong bản ghi ấy, trường nào cần? | Chỉ `status` và `updatedAt` |
| **Values** | Có cần thấy toàn bộ giá trị không? | Chỉ 4 số cuối liên hệ, phần còn lại mask |

Ngoài ra phải xác định **purpose**, **recipient** và **thời gian**. Một nhân viên có quyền đọc số điện thoại cho việc giao hàng không có quyền sử dụng nó cho mục đích tiếp thị mới chỉ vì đã được trả về ở API.

## 3. Phân biệt filtering, masking, redaction và các kỹ thuật liên quan

Các thuật ngữ dễ bị dùng lẫn, dẫn tới kỳ vọng bảo vệ sai.

| Kỹ thuật | Ví dụ đầu ra | Đặc điểm | Không bảo đảm |
|---|---|---|---|
| **Allowlist projection** | Chỉ `status`, `updatedAt` | Không trả trường ngoài hợp đồng | Không tự kiểm tra quyền với row |
| **Field omission** | Không có khóa `email` | Trường không tồn tại trong phản hồi | Trường không bị log ở nơi khác |
| **Masking một phần** | `***1234` | Giữ phần đủ nhận biết theo tác vụ | Không thể suy luận/tái nhận dạng |
| **Redaction toàn bộ** | `[REDACTED]` | Không trả giá trị gốc ở vị trí đó | Không còn bản gốc ở DB/log |
| **Generalization** | `30–39` thay tuổi chính xác | Giảm độ chi tiết | Không bị suy luận qua tổ hợp trường |
| **Pseudonymization** | `customer_ref: C-opaque` | Thay định danh trực tiếp bằng tham chiếu | Đã ẩn danh hoàn toàn |
| **Tokenization** | `payment_token_ref` | Dữ liệu thật được giữ ở vault/nguồn có kiểm soát | Token không thể dùng để liên kết hoặc tra ngược |
| **Hashing** | Digest của giá trị | Hữu ích cho integrity/đối chiếu phù hợp | Hash dễ đoán không bị brute force/dictionary |
| **Encryption** | Ciphertext | Bảo vệ khi lưu/truyền theo quyền giải mã | Có quyền giải mã đồng nghĩa đúng purpose |

**Khuyến nghị về tư duy:** nếu tác vụ không cần trường, **bỏ trường** thường tốt hơn masking; nếu tác vụ cần phân biệt giá trị nhưng không cần giá trị thật, **masking có kiểm soát** có thể hữu ích; nếu cần trích dẫn nội dung free text, dùng **redaction theo phạm vi nhạy cảm**, nhưng phải hiểu độ tin cậy và lỗi detector.

### 3.1. Masking không phải luôn là ẩn danh

Ví dụ số điện thoại `***0321` có thể đủ nhận diện người trong một danh sách nhỏ. Trong một tenant có đúng một người liên hệ số đuôi 0321, phần đuôi vẫn là tín hiệu liên kết. Nhãn và quyền của phản hồi phải xét **ngữ cảnh, tập người nhận và khả năng JOIN**, không chỉ số ký tự đã che.

### 3.2. Chỗ trống, `null` và placeholder có khác nhau?

~~~json
{
  "contactPhone": null,
  "contactPhoneMasked": "***0321",
  "contactPhoneRedacted": "[REDACTED]"
}
~~~

Ba cách biểu diễn trên khác nhau về semantics:

- Khóa **không có**: có thể là API không cung cấp field này theo contract.
- Khóa có `null`: giá trị thật không tồn tại, chưa biết, hoặc cố tình không trả; phải định nghĩa rõ.
- Placeholder `[REDACTED]`: có thể tiết lộ sự tồn tại của dữ liệu bị che.
- Masked string: có thể tiết lộ độ dài, định dạng hoặc một phần giá trị.

Không dùng một cách biểu diễn tùy tiện cho mọi API; hãy chọn **hợp đồng ổn định** và thử cả khả năng suy luận thông tin qua sự tồn tại của trường.

## 4. Bắt đầu từ data classification, mục đích và người nhận

Lọc phản hồi phải là **một quyết định có căn cứ**, không chỉ là danh sách field “trông có vẻ PII”.

Giả sử hệ thống thương mại có:

~~~text
orders(
    order_id, tenant_id, customer_id,
    customer_name, email, phone,
    delivery_address, shipment_status,
    order_total, payment_reference,
    negotiated_discount, internal_note,
    status_updated_at
)
~~~

Một ma trận minh họa:

| Field | Mức nhãn minh họa | Tác vụ xem trạng thái | Tác vụ giao hàng | Tác vụ đối soát |
|---|---|---|---|---|
| `order_id` | Confidential khi liên kết chủ thể | Tham chiếu đã scope | Tham chiếu shipment | Có thể cần ID nội bộ |
| `shipment_status` | Confidential theo quan hệ đơn | Trả | Trả | Có thể không cần |
| `status_updated_at` | Internal/Confidential tùy ngữ cảnh | Trả với độ chi tiết cần | Có thể cần | Không mặc định |
| `customer_name` | Restricted theo mẫu chính sách | Không trả | Chỉ khi cần, có quyền | Không mặc định |
| `email` | Restricted | Không trả | Một kênh liên hệ nếu cần | Không trả |
| `phone` | Restricted | Không trả | Chỉ trường hợp cần giao hàng | Không trả |
| `delivery_address` | Restricted | Không trả | Chỉ shipment đang được giao | Không trả |
| `order_total` | Confidential | Không trả | Không mặc định | Có thể cần |
| `payment_reference` | Confidential/Restricted | Không trả | Không trả | Chỉ token/ref theo scope |
| `negotiated_discount` | Confidential | Không trả | Không trả | Chỉ nhóm được phép |
| `internal_note` | Phụ thuộc nội dung; có thể Restricted | Không trả | Không trả | Không mặc định |

Đây là **ví dụ chính sách**, không phải bảng nhãn bắt buộc cho mọi tổ chức. Nhãn không tự cấp quyền. Cùng một field Confidential, người ở tenant khác vẫn không được phép đọc.

### 4.1. Công thức quyết định

~~~text
response_allowed(actor, resource, action, purpose, recipient) =
    authenticated(actor)
    AND authorized_action(actor, action)
    AND authorized_row(actor, resource)
    AND approved_purpose(actor, purpose)
    AND approved_recipient(recipient)

field_decision(field, context) =
    OMIT       if field not needed for purpose
    DENY       if field requires permission actor lacks
    MASK       if partial value is necessary and approved
    REDACT     if field/content must not be revealed
    FULL       if exact value is necessary and authorized
~~~

Tùy API, `DENY` có thể khiến toàn request thất bại thay vì chỉ bỏ field. Ví dụ một tác vụ yêu cầu quyền đọc hồ sơ pháp lý không thể hoàn thành đúng nghĩa bằng cách trả một đối tượng giả có toàn `null`; phải báo không được phép hoặc chức năng không có dữ liệu hợp lệ.

### 4.2. Có thể có field không cần masking nhưng vẫn không nên trả

Một field `last_login_ip` có thể không chứa tên, nhưng không cần cho API trạng thái đơn. Nếu không thuộc hợp đồng mục đích, **không trả**. Không phải mọi phép lọc đều là biến đổi PII: **data minimization thường bắt đầu từ field allowlist**, sau đó mới xét masking.

## 5. Threat model: API thường làm lộ dữ liệu qua đâu?

| Rủi ro | Kịch bản | Kiểm soát thiết kế |
|---|---|---|
| **Over-serialization** | Trả trực tiếp ORM entity, lộ field mới | Explicit DTO và contract test |
| **BOLA/IDOR** | Đổi `/orders/{id}` sang đơn người khác | Authorization trên record và tenant |
| **Field escalation** | Client gửi `fields=*&include=payment` | Server-side allowlist theo principal |
| **Mass assignment / over-post** | Trường request không được kiểm soát | Input allowlist riêng, không lẫn response filtering |
| **Nested leakage** | `customer.profile.address` nằm trong object con | Recursive field policy, nested DTO |
| **Error leakage** | Stack trace/SQL exception chứa email/token | Sanitized errors, metadata-only logs |
| **Header leakage** | `Location` hoặc custom header chứa internal ID/token | Header contract và sensitivity review |
| **GraphQL introspection/selection** | User truy vấn field nhạy cảm được expose | Field resolvers auth và schema design |
| **gRPC/protobuf** | Field mới tự serialize vào output | Response message tách biệt, contract checks |
| **Streaming event** | Chunk sau bị thiếu filter hoặc cancel không cleanup | Filter trước từng chunk và quyền theo stream |
| **Cache cross-scope** | Response admin bị trả từ shared cache cho user | Scope-aware cache hoặc không cache |
| **Export alternate path** | API JSON lọc, CSV/PDF export không lọc | Shared authorization/field policy |
| **Proxy/APM copy** | Middleware log response trước mask | Lọc trước egress; hạn chế telemetry |
| **Inference** | Error/status khác nhau tiết lộ record tồn tại | Response policy xem cả metadata và timing |
| **Policy drift** | Role/label đổi nhưng cache/filter cũ | Versioning, revocation và regression tests |

### 5.1. Filter không thay thế row authorization

Một API trả `{ "status": "PAID" }` của đơn tenant khác vẫn là rò rỉ dữ liệu. **Lọc trường có thể giảm tác động nhưng không làm truy cập trái quyền trở thành hợp lệ**.

### 5.2. Không tin frontend

Frontend có thể ẩn trường bằng conditional rendering, nhưng phản hồi vẫn xuất hiện ở DevTools, network, browser cache và ứng dụng bên thứ ba. Việc bảo vệ dữ liệu phải xảy ra **trước khi API gửi response**.

### 5.3. Không tin role/field list do client tự khai

Một request:

~~~text
GET /orders/ORD-TEST-1042?fields=id,status,customerEmail
X-Requested-Role: admin
~~~

không tự tạo quyền nhận `customerEmail`. Field selection chỉ là **đề nghị**; server phải đối chiếu quyền và mục đích qua identity/authorization đáng tin.

## 6. Nguyên tắc kiến trúc: lọc ở nhiều lớp, không phụ thuộc một “magic sanitizer”

Một cách tổ chức ranh giới:

~~~mermaid
flowchart TD
  A["User / service"] --> B["Authentication + action policy"]
  B --> C{"Row/tenant authorized?"}
  C -->|"No"| X["Minimal denied/not-found response"]
  C -->|"Yes"| D["Source query with row scope<br/>and minimum columns"]
  D --> E["Use-case DTO / field policy"]
  E --> F{"Field classification<br/>and purpose"}
  F --> G["Omit / mask / redact / full"]
  G --> H["Response contract validation"]
  H --> I["Transport: REST / GraphQL / gRPC"]
  H -. "safe metadata" .-> J["Audit"]
  I --> K["Approved recipient"]
  L["Trusted policy / label registry"] -.-> E
  L -.-> F
~~~

Ở các hệ thống hỗ trợ row-level security, database có thể là **một hàng rào**; application vẫn cần biết use case, purpose, assignment và output contract. Không kỳ vọng một framework annotation đơn lẻ giải quyết mọi trường, nhất là object lồng nhau, GraphQL resolver, batch export và dữ liệu được tạo từ nhiều nguồn.

### 6.1. Defense-in-depth nhưng không nhân bản dữ liệu thô

- **Query layer:** hạn dòng/cột trước khi nạp lên application.
- **Service authorization:** xác minh actor, relationship và purpose.
- **DTO mapper:** chỉ tạo trường đầu ra đã duyệt.
- **Serialization/response validation:** phát hiện field drift, không dùng để thay authorization.
- **API gateway:** kiểm soát recipient/egress, auth header, cache và metadata; không dựa duy nhất vào gateway để lọc nội dung nghiệp vụ.
- **Observability:** không log raw responses, chỉ sự kiện quyền và lỗi đủ mục đích.

Tập trung logic policy trong một thành phần có thể tái sử dụng, nhưng **không trả về object thô cho mọi path rồi hy vọng middleware cuối cùng luôn chạy**. Những đường như streaming, exception và file export có thể bypass middleware.

### 6.2. Fail closed có nghĩa gì?

Nếu hệ thống không xác định được quyền với một field nhạy cảm, phản hồi không được chứa field đó ở dạng đầy đủ. Tùy contract, có thể:

- Bỏ field và ghi nhận sự kiện policy phù hợp.
- Trả trạng thái không được cấp quyền.
- Hủy response nếu không thể bảo đảm schema và tính nhất quán.
- Chuyển yêu cầu sang review nếu là workflow không đồng bộ.

Không để lỗi policy service dẫn tới `return entity` như “fallback để hệ thống vẫn chạy”.

## 7. Allowlist DTO/projection — lớp kiểm soát chính

### 7.1. Anti-pattern: trả trực tiếp entity từ database

Ví dụ giả mã:

~~~text
GET /orders/{id}

entity = orderRepository.findById(id)
return JSON.serialize(entity)
~~~

Nguy cơ: hôm nay entity có `status`, ngày mai thêm `payment_reference` hoặc `internal_note`. Nếu serializer tự xử lý tất cả field, API tăng dữ liệu mà không qua design review. Kể cả annotation hide một số field, vẫn có nguy cơ lỗi với object mới, lazy-loading hoặc đường response khác.

### 7.2. Phương án: DTO riêng theo use case

Ví dụ Java/Spring Boot tối giản, sử dụng record cho response:

~~~java
public record OrderStatusResponse(
    String orderRef,
    String shipmentStatus,
    Instant statusUpdatedAt
) {}
~~~

Service được thiết kế để **truy vấn đúng đơn và đúng trường**:

~~~java
@Service
public class OrderStatusService {
    private final OrderReadRepository orders;
    private final OrderAccessPolicy access;

    public OrderStatusService(
        OrderReadRepository orders,
        OrderAccessPolicy access
    ) {
        this.orders = orders;
        this.access = access;
    }

    public OrderStatusResponse getStatus(
        String orderRef,
        AuthenticatedPrincipal principal
    ) {
        // Không lấy tenant/role từ request body để làm quyền.
        var scope = access.authorizedOrderScope(
            principal, "order_status"
        );

        var order = orders.findStatusWithinScope(orderRef, scope)
            .orElseThrow(OrderNotVisibleException::new);

        return new OrderStatusResponse(
            order.publicOrderRef(),
            order.shipmentStatus(),
            order.statusUpdatedAt()
        );
    }
}
~~~

Những interface và exception ở trên là **mô hình minh họa**, không phải Spring Boot API có sẵn. Phương thức `authorizedOrderScope` phải xác thực principal, tenant/assignment/purpose; `findStatusWithinScope` phải enforce điều kiện trên nguồn và projection đúng ba field.

Điểm mạnh: **giới hạn field bằng kiểu dữ liệu response**, không phụ thuộc vào việc developer nhớ che một loạt field trong entity.

### 7.3. Repository projection

Một ví dụ SQL:

~~~sql
SELECT
    o.public_order_ref,
    o.shipment_status,
    o.status_updated_at
FROM orders AS o
WHERE o.public_order_ref = :requested_ref
  AND o.tenant_id = :trusted_tenant_id
  AND EXISTS (
      SELECT 1
      FROM order_view_assignments AS a
      WHERE a.order_id = o.id
        AND a.tenant_id = o.tenant_id
        AND a.actor_id = :trusted_actor_id
        AND a.active = TRUE
  );
~~~

Các biến `trusted_tenant_id` và `trusted_actor_id` phải đến từ context được xác minh, không lấy trực tiếp từ tham số user. Ví dụ này minh họa assigned-agent; API cho chính chủ khách hàng có thể có quan hệ authorization khác.

**Lưu ý:** không thể chỉ so sánh tenant rồi tuyên bố bảo vệ đã đủ nếu trong cùng tenant còn các quy tắc theo owner/assignment hoặc purpose.

### 7.4. Mapper không nên là nơi “suy đoán quyền”

Nếu mapper tự lấy `principal.role` từ global thread-local không rõ scope, có nguy cơ sai khi async/streaming hoặc test. Nên chuyển **validated policy decision/context** rõ vào service/mapper, có version và kiểu output cụ thể, và tránh mutating shared entity.

## 8. Field-level authorization theo người nhận và mục đích

Cùng một record có thể cần nhiều **view model**:

| Recipient/use case | Field trả về | Field không trả |
|---|---|---|
| Khách xem trạng thái | `orderRef`, `status`, `statusUpdatedAt` | Địa chỉ, payment details, nội bộ |
| Nhân viên hỗ trợ có ticket được giao | Trạng thái, tên hiển thị đã duyệt, contact masked nếu cần | Payment secret, thương lượng giá |
| Nhân viên giao hàng được phân công | Shipment ref, địa chỉ/kênh liên hệ cần cho lần giao đó | Full order history, đối soát, ghi chú không liên quan |
| Finance được cấp quyền | Giá trị thanh toán/đối soát đúng scope | Địa chỉ, raw chat, contact nếu không cần |
| Analytics | Chỉ số tổng theo kỳ và group được duyệt | Raw profile và định danh bền vững nếu không cần |
| Đối tác ngoài | Field theo contract riêng, đúng record/recipient | Toàn bộ entity hoặc trường “dự phòng” |

### 8.1. Không dùng “mask cho tất cả vai trò trừ admin”

Role admin có thể quản lý tài khoản hoặc hạ tầng nhưng không cần đọc toàn bộ dữ liệu liên hệ. Authorization nên gắn với **hành động và nhiệm vụ thật**, chẳng hạn `support.contact.verify` trong phạm vi ticket được giao.

### 8.2. Quyền xem bản rõ là một action riêng

Có thể tách:

~~~text
orders.status.read
orders.contact.read_masked
orders.contact.read_full_for_delivery
orders.payment_reference.read_scoped
orders.export_approved_fields
~~~

Đây là tên action minh họa. Mỗi action gắn với subject, resource, purpose, recipient và thời hạn. Một quyền `orders.read` chung không mặc định cho phép xem mọi trường.

### 8.3. Quyền xem và quyền export khác nhau

Một user được phép xem một phần số liên hệ trên màn hình không tự được xuất CSV chứa toàn bộ danh bạ. Export phải kiểm tra **số bản ghi, trường, mục đích, người nhận, retention và đường link tải**; không coi định dạng khác chỉ là cùng API response.

## 9. Masking có kiểm soát: chỉ tiết lộ phần thật sự cần

### 9.1. Chọn phép masking theo mục đích

| Dữ liệu | Mục đích ví dụ | Dạng đầu ra có thể phù hợp | Cảnh báo |
|---|---|---|---|
| Điện thoại | Xác nhận đúng kênh liên hệ | `***0321` | Có thể nhận diện trong tập nhỏ |
| Email | Nhắc địa chỉ đã cấu hình | `n***@example.invalid` hoặc bỏ hẳn | Domain có thể nhạy cảm |
| Mã giao dịch | Đối chiếu support | Một đoạn suffix đã duyệt | ID không khó đoán hoặc có thể liên kết |
| Địa chỉ | Vùng giao hàng | Nhóm khu vực | Không phải lúc nào vùng nhỏ đã an toàn |
| Ngày sinh | Chỉ cần ngưỡng tuổi | Trả boolean `isEligible` | Không gửi ngày sinh chính xác |
| Văn bản chat | Tóm tắt nghiệp vụ | Summary hạn chế, đã review | Có thể còn PII gián tiếp |

**Không có công thức masking chung cho mọi field, mọi tenant và mọi đối tượng nhận.** Phải xét độ dài giá trị, tập kết quả, khả năng đối chiếu và nghiệp vụ cần.

### 9.2. Ví dụ hàm Java che số liên hệ minh họa

~~~java
public final class ContactMasking {
    private ContactMasking() {}

    public static String keepLastFour(String input) {
        if (input == null || input.isBlank()) {
            return null;
        }

        // Chỉ dùng cho contact đã chuẩn hóa và được phép trả dạng masked.
        String digits = input.replaceAll("[^0-9]", "");
        if (digits.length() < 4) {
            return "[REDACTED]";
        }

        return "***" + digits.substring(digits.length() - 4);
    }
}
~~~

Đây là ví dụ **định dạng hiển thị**, không phải bộ xử lý số điện thoại chuẩn quốc tế. Nó làm mất extension, ký hiệu và không xác minh country code; trong sản phẩm thật nên chuẩn hóa và xác thực đầu vào theo domain, rồi xét có nên trả suffix hay không. Nếu số quá ngắn hoặc dữ liệu không hợp lệ, **không trả phần có thể tiết lộ quá nhiều**.

### 9.3. Mask tại server, không chỉ tại UI

Sai:

~~~text
API returns phone = "+[FULL_CONTACT]"
Browser displays "***0321"
~~~

Đúng hơn:

~~~text
DB/authorized source
  -> field permission check
  -> server-side masked view or omission
  -> API returns "***0321"
~~~

Nếu người gọi đủ quyền nhận bản rõ cho nhiệm vụ khác, nên sử dụng endpoint/response policy riêng, ghi audit và kiểm soát cache. Không gửi cả `phoneFull` và `phoneMasked` trong cùng response rồi chỉ hiển thị trường masked.

### 9.4. Masked field vẫn có thể là dữ liệu cá nhân

Một giá trị đã được biến đổi có thể vẫn liên kết một chủ thể khi ghép với `order_ref`, tên, thời gian hoặc tài khoản. Tiếp tục phân loại, retention và hạn quyền theo rủi ro thực; không mặc định masked output là Public.

## 10. Redaction: nội dung phi cấu trúc và dữ liệu nhạy cảm lẫn trong text

Dữ liệu như chat, email, PDF trích xuất, log hoặc bình luận có thể chứa thông tin nhạy cảm **ở bất kỳ vị trí nào**, khó dùng DTO loại toàn bộ nếu tác vụ vẫn cần một phần nội dung.

Ví dụ:

~~~text
Nội dung ban đầu:
"Khách yêu cầu đổi lịch giao, số liên hệ [SENSITIVE_PHONE],
  ghi chú mã truy cập [SENSITIVE_SECRET]."

Nội dung sau redaction:
"Khách yêu cầu đổi lịch giao, số liên hệ [REDACTED_PHONE],
  ghi chú mã truy cập [REDACTED_SECRET]."
~~~

Các giá trị ở ví dụ trên là placeholder để không chứa thông tin thật.

### 10.1. Các phương pháp redaction

| Phương pháp | Phù hợp | Rủi ro |
|---|---|---|
| Regex/pattern | Số thẻ/mẫu ID/secret có định dạng rõ | False positive và false negative |
| Named entity recognition | Tên người, tổ chức, địa điểm | Nhầm ngữ cảnh; sai với ngôn ngữ, tên viết tắt |
| Dictionary/known entities | Danh sách secret/key nội bộ có kiểm soát | Không phát hiện giá trị mới |
| Structured metadata | Trường có nhãn từ nguồn | Nhãn thiếu, lỗi propagation |
| Human review | Evidence pháp lý, redaction rủi ro cao | Tốn thời gian; reviewer phải được phân quyền |
| Hybrid | Kết hợp schema, pattern, ML và review | Cần thiết kế ưu tiên và test |

**Không dựa hoàn toàn vào regex hoặc LLM để đảm bảo không rò PII**. Nội dung tự do có thể chứa dữ liệu hiếm, định dạng lỗi, hình ảnh nhúng hoặc mô tả nhận diện gián tiếp. Nếu không thể đảm bảo an toàn, cần **không trả nội dung** hoặc đưa vào review/luồng hạn quyền.

### 10.2. Redaction không đồng nghĩa xóa bản gốc

API có thể trả bản text redacted nhưng database, index, LLM prompt, log hoặc file gốc vẫn tồn tại. Redaction phải đặt **trước mỗi điểm egress cần bảo vệ**, đồng thời lifecycle của bản gốc vẫn phải được quản lý.

### 10.3. Redaction giữ được tính đúng của nội dung ở mức nào?

Che cả một đoạn có thể làm mất ý nghĩa nghiệp vụ; che quá ít có thể rò thông tin. Nên định nghĩa output contract:

~~~yaml
redaction_profile:
  id: support-chat-summary
  purpose: case_topic_reporting
  allowed_information:
    - issue_category
    - case_status
    - non-identifying_summary
  remove_or_redact:
    - direct_contact_details
    - payment_credentials
    - access_secrets
    - unrelated_personal_details
  low_confidence_action: withhold_and_review
  output_classification: review_based_on_content
  audit_raw_text: false
~~~

Đây là metadata mô tả, không phải một engine tự động đảm bảo redaction.

## 11. JSON lồng nhau, collection và polymorphic responses

API thường trả object/array phức tạp:

~~~json
{
  "orderRef": "ORD-TEST-1042",
  "status": "IN_TRANSIT",
  "customer": {
    "displayName": "Customer Example",
    "contact": {
      "email": "demo@example.invalid",
      "phone": "[SENSITIVE_CONTACT]"
    }
  },
  "items": [
    {
      "sku": "SKU-TEST-A",
      "quantity": 1,
      "supplierInternalCost": 240
    }
  ],
  "metadata": {
    "internalNote": "[SENSITIVE_NOTE]"
  }
}
~~~

Một filter chỉ chặn `customer.phone` ở root có thể bỏ sót:

- `customer.contact.phone` ở nhánh con.
- Danh sách `contacts[]`, `addresses[]` và `attachments[]`.
- Object đa hình chứa subtype mới có thêm field nhạy cảm.
- Dynamic map có keys theo dữ liệu do user nhập.
- Nested GraphQL fields do resolver khác trả.
- `_links`/`included`/`extensions` chứa object được mở rộng.

### 11.1. Thiết kế theo schema cho từng response

Tốt hơn là DTO riêng:

~~~json
{
  "orderRef": "ORD-TEST-1042",
  "status": "IN_TRANSIT",
  "items": [
    {
      "sku": "SKU-TEST-A",
      "quantity": 1
    }
  ]
}
~~~

Nếu cần trả `items`, phải xác định trường được phép **ở từng phần tử**, không clone item entity. Cần kiểm soát depth/size/field count để giảm overfetch và khả năng exfiltration.

### 11.2. Null field và empty array cũng cần hợp đồng rõ

Một số API có thể dùng `customer: null` khi không được phép đọc và cũng dùng `customer: null` khi không tồn tại dữ liệu. Điều này có thể gây nhầm nghiệp vụ. Tùy threat model, có thể chọn omission hoặc phản hồi lỗi chung khi người gọi không có quyền; quan trọng là **không để khác biệt tùy tiện tiết lộ trạng thái bảo mật không cần thiết**.

### 11.3. Không dùng generic recursive “regex replace JSON” làm lớp duy nhất

Một middleware tìm mọi key chứa `password` hay `token` dễ bỏ sót field như `secretAnswer`, `internal_note`, hoặc thay nhầm field không nhạy cảm. Khi payload có object phức tạp hoặc format khác JSON, lớp lọc đó còn có thể không chạy. Nên bắt đầu từ **schema/DTO allowlist**, kết hợp detector và output gate như lớp bổ sung.

## 12. Header, status code, URL và error response cũng là đầu ra API

Phản hồi không chỉ gồm JSON body. Dữ liệu có thể lộ qua:

- `Location` trỏ tới resource ID hoặc đường dẫn chứa contact/secret.
- `Content-Disposition` với filename có tên khách hàng.
- `ETag` hoặc custom headers có thể liên kết tới bản ghi.
- `Set-Cookie` chứa giá trị nhạy cảm không được bảo vệ đúng.
- `Retry-After`, count, pagination total, facets hoặc metadata chứa số liệu ngoài quyền.
- Thông báo lỗi trả stack trace, SQL, nội dung validation hoặc giá trị tham số.
- Khác biệt giữa `403`/`404` hoặc thời gian phản hồi tiết lộ có/không có record trong một số ngữ cảnh.

### 12.1. Error contract tối thiểu

~~~json
{
  "error": {
    "code": "RESOURCE_NOT_AVAILABLE",
    "message": "Không thể truy cập tài nguyên yêu cầu.",
    "correlationId": "req-test-1042"
  }
}
~~~

Không trả:

~~~json
{
  "error": {
    "message": "Order ORD-TEST-1042 belongs to tenant SECRET-TENANT-B",
    "databaseQuery": "SELECT * FROM orders WHERE ...",
    "debugContext": "[RAW_REQUEST_BODY]"
  }
}
~~~

Response `403` hay `404` phải tuân thủ threat model và contract nhất quán, chứ không có một lựa chọn đúng cho mọi API. Điều bắt buộc là **không lộ dữ liệu hoặc chi tiết nhận diện ngoài quyền**.

### 12.2. Validation errors

Một lỗi như “email `customer@example.invalid` không hợp lệ” có thể tiết lộ giá trị nếu được ghi trong lỗi/analytics hoặc hiện cho actor không được phép. Khi phản hồi lỗi, chỉ trả **field name, error code và mô tả an toàn** khi đủ để người gọi sửa request, tránh phản chiếu dữ liệu nhạy cảm nguyên dạng.

## 13. Filter tại các kiểu API: REST, GraphQL, gRPC và Streaming

### 13.1. REST và OpenAPI

- Định nghĩa schema response riêng cho từng endpoint và mục đích.
- Không dùng entity database làm schema contract công khai.
- Nếu hỗ trợ `fields=`, phải **giao** danh sách fields với allowlist đã được duyệt ở server.
- Nếu hỗ trợ `include=`, mỗi relation phải có auth riêng và giới hạn depth.
- Không tự tăng phạm vi dữ liệu trong cùng API version khi thêm một trường nhạy cảm.
- Cả JSON và các định dạng thay thế (CSV/XML/PDF) cần chính sách output tương đương.

### 13.2. GraphQL

GraphQL cho caller chọn field, **nhưng caller được chọn không có nghĩa được phép xem**.

Ví dụ schema:

~~~graphql
type Order {
  orderRef: ID!
  status: String!
  customerContact: MaskedContact
  internalPaymentReference: String
}
~~~

Nếu `internalPaymentReference` được expose, phải có field resolver authorization và policy purpose. Không chỉ ẩn field trên frontend. Cần xét:

- Field-level policy và relation/tenant scope.
- Nested resolver/batch loader không tải trái quyền.
- Aliases, fragments và introspection tùy threat model.
- Query complexity, depth và batch size giới hạn khả năng trích xuất hàng loạt.
- Error paths/partial results không làm lộ giá trị/chi tiết ngoài quyền.
- Cache có scope theo principal và field-set.

Tốt nhất là **không expose field không có use case hợp lệ**, thay vì expose rồi phụ thuộc mọi client đều không yêu cầu.

### 13.3. gRPC / Protobuf

Khi định nghĩa protobuf message, thêm field mới có thể được các client và service serializer mới đưa vào output. Nên dùng **message types riêng theo use case**, quản lý version/compatibility, kiểm tra server-side authorization và các đường transcoding JSON. Quy tắc `field_mask` hay `read_mask` do client đưa phải bị giới hạn bởi quyền server.

### 13.4. WebSocket, SSE và streaming responses

Với streaming, dữ liệu có thể đã rời server trước khi toàn bộ payload hoàn thành. Không thể “lọc lại cuối response” sau khi client đã nhận chunk. Cần:

- Validate actor/action/row scope trước khi mở stream.
- Filter/redact **trước từng message hoặc chunk**.
- Kiểm tra quyền khi stream tồn tại lâu, đặc biệt sau thu hồi assignment.
- Tránh gửi raw object vào channel “debug” chung.
- Chặn error event chứa raw exception/payload.
- Đánh giá replay buffer và retention của broker.

**Nguyên tắc:** không để một chunk nhạy cảm đi ra rồi mới phát hiện cần redaction sau khi stream đã gửi.

## 14. Cache, CDN và reverse proxy: phản hồi đã lọc vẫn cần bảo vệ

Sau khi API trả dữ liệu, response có thể được cache tại application, proxy, CDN hoặc client. Một trường đã được phép cho actor A **không tự trở thành dữ liệu có thể dùng lại cho actor B**.

### 14.1. Lỗi cache cross-user và cross-tenant

~~~text
Request 1:
  Agent A1 -> GET /orders/ORD-42
  Response: { "phoneMasked": "***0321" }

Shared cache:
  key = "/orders/ORD-42"

Request 2:
  Agent B2 -> GET /orders/ORD-42
  Cache trả response của A1
~~~

Kể cả dữ liệu đã masked, B2 có thể **không có quyền với order này**. Một cache chỉ dựa trên URL có thể vô tình bypass việc kiểm tra authorization ở service.

### 14.2. Quyết định cache theo sensitivity

| Tình huống | Cách tiếp cận |
|---|---|
| API chứa dữ liệu cá nhân, trạng thái tài khoản | Ưu tiên `Cache-Control: no-store` khi cần tránh lưu cache không mong muốn |
| Response chỉ cho actor cụ thể | Không để shared cache dùng chung; cần key/phạm vi theo principal hoặc revalidation đúng |
| Public catalog đã duyệt công khai | Có thể dùng shared cache theo data contract |
| Bảng tổng hợp theo tenant | Cache phải gắn tenant/role/purpose và thay quyền có cơ chế invalidation |
| Masked data | Không mặc định được cache công khai chỉ vì đã che |
| Presigned link hoặc file export | TTL, audience và quyền tải phải được kiểm soát |

`Cache-Control: private` và `no-store` có ý nghĩa khác nhau; cách hành xử thực còn phụ thuộc client/proxy. **Cấu hình header cần được kiểm tra qua stack thực**, không phải lời đảm bảo tuyệt đối rằng mọi bản sao đã biến mất khỏi bộ nhớ hoặc telemetry.

### 14.3. Thứ tự thực thi quan trọng

Nếu cache giữ **raw entity** rồi mọi request đọc được một phần dữ liệu từ cache trước khi authorization/field projection, đã có nguy cơ lộ. Có thể cache **record ref + metadata không nhạy cảm** hoặc query/projection theo mục đích; nếu phải cache dữ liệu nhạy cảm, cần ACL, TTL và cơ chế thu hồi quyền phù hợp.

### 14.4. Vấn đề khi policy thay đổi

Nếu agent bị thu hồi assignment hoặc nhãn từ Confidential thành Restricted, response đã cache có thể không còn hợp lệ. Nên đánh giá:

- Policy version là gì và cache có nhận biết version không?
- Quyền được đánh giá lại trước khi trả cache không?
- Có cơ chế invalidation theo user, tenant, record, purpose không?
- Dữ liệu nhạy cảm có nằm ở CDN hoặc browser cache ngoài phạm vi kiểm soát không?
- Thời hạn cache và storage retention có đang bị nhầm với nhau không?

## 15. Pagination, filter, statistics và metadata leakage

Một list API trả đúng các dòng được phép nhưng `totalCount` lại tính trên toàn tenant hoặc toàn hệ thống vẫn có thể tiết lộ dữ liệu.

Ví dụ không phù hợp:

~~~json
{
  "items": [
    { "orderRef": "ORD-A-1", "status": "DONE" }
  ],
  "totalCount": 432180,
  "hasMore": true
}
~~~

Nếu actor chỉ được xem một đơn nhưng `totalCount` bằng tổng đơn toàn platform, metadata đã vượt phạm vi được phép.

### 15.1. Danh sách phải scope trước pagination

~~~sql
SELECT
    public_order_ref,
    shipment_status,
    status_updated_at
FROM orders
WHERE tenant_id = :trusted_tenant
  AND status = :filter_status
  AND EXISTS (
      SELECT 1
      FROM allowed_order_rows AS p
      WHERE p.order_id = orders.id
        AND p.actor_id = :trusted_actor
        AND p.active = TRUE
  )
ORDER BY status_updated_at DESC, id
LIMIT :page_size
OFFSET :page_offset;
~~~

Đây là mô hình quan hệ giả định; query cụ thể phải được tối ưu và test. `page_size` có giới hạn theo policy; không tải một triệu dòng rồi lọc bằng application sau khi phân trang.

### 15.2. Aggregates và faceted search

Ngay cả khi không trả ID, số lượng theo nhóm quá nhỏ có thể làm lộ một cá nhân. Những câu trả lời như “có đúng 1 đơn bị từ chối tại vùng nhỏ” có thể suy luận từ dữ liệu phụ. Biện pháp:

- Chỉ tính trên row scope được phép.
- Giảm độ chi tiết của group và filter.
- Giới hạn truy vấn lặp/differencing khi cần.
- Review nhóm nhỏ và người nhận trước công bố.
- Không xem một ngưỡng `COUNT >= N` là bảo đảm ẩn danh tuyệt đối.

### 15.3. Cursor và nextPageToken cũng cần bảo vệ

Không nhúng email, raw customer ID, SQL statement hoặc secret vào `nextPageToken` để client giải mã đọc được. Nếu token chứa state nhạy cảm, cần thiết kế ký/mã hóa thích hợp, scope vào principal/purpose và hạn hiệu lực. Base64 **không** phải mã hóa bảo mật.

## 16. Export CSV/PDF, file tải và webhook: các đường response khác

Một hệ thống có thể lọc JSON API nhưng quên các chức năng xuất file hoặc webhook.

### 16.1. Không đồng nhất quyền view và export

| Hành động | Ví dụ | Kiểm soát |
|---|---|---|
| `view_status` | Xem trạng thái một đơn | Row scope + status-only DTO |
| `view_masked_contact` | Xem suffix số liên hệ | Field-level authorization + masked output |
| `view_full_delivery_contact` | Giao hàng cụ thể | Assignment, purpose, thời gian và audit |
| `export_cases` | Xuất hàng loạt ticket | Bulk-export permission + field/row scope + recipient |
| `share_with_vendor` | Gửi payload sang đối tác | Data contract, destination authorization, retention |
| `download_evidence` | Tải chứng cứ nhạy cảm | Case scope, watermark hoặc kiểm soát bổ sung khi phù hợp |

### 16.2. CSV và spreadsheet formula injection

Khi xuất CSV từ nội dung người dùng nhập, cần xem xét giá trị bắt đầu bằng ký tự có thể được spreadsheet diễn giải thành **công thức**. Đây là rủi ro injection và integrity, khác với PII redaction nhưng xảy ra ở cùng đường xuất. Cần xử lý theo chính sách output encoding và công cụ nhận file, không chỉ dùng HTML escaping.

Đồng thời kiểm tra filename, export manifest và metadata; một tên file như `customer_full_name-contract-2026.pdf` có thể lộ thông tin ngay cả khi nội dung được mã hóa.

### 16.3. Webhook là response theo người nhận

Webhook payload phải được lọc theo hợp đồng **của bên nhận**, không tái sử dụng tùy tiện response nội bộ của admin. Một shipment provider cần trường giao nhận của shipment được phân, không cần tất cả discount, internal note và payment reference.

Cần xác thực endpoint, giới hạn data fields, ký/xác minh webhook theo thiết kế, hạn retry/DLQ, và kiểm tra event replay sau khi quyền hoặc trạng thái đã thay đổi.

### 16.4. URL tải file không tự tạo quyền

Một pre-signed URL có thể được chuyển tiếp. Phải đánh giá audience, TTL, scope, storage permission và dữ liệu trong file. Không tạo file raw toàn tenant rồi đưa link đó cho user chỉ được xem một số bản ghi.

## 17. Lọc phản hồi từ nhiều nguồn và hệ thống dữ liệu phái sinh

Một API tổng hợp có thể truy vấn DB, CRM, search, BI, vendor và AI. Quyền đọc một nguồn **không tự cấp quyền dùng tất cả thuộc tính từ nguồn ấy trong output mới**.

### 17.1. API composition

Ví dụ “Customer 360”:

~~~text
GET /customer/{id}/overview

Orders DB        -> purchase history
Support CRM      -> case notes
Delivery service -> addresses / contact
Analytics mart   -> engagement score
Finance          -> payment status
~~~

Một object tổng hợp kiểu này có rủi ro **nâng độ nhạy cảm** nhờ khả năng liên kết. Cần:

1. Xác minh mục đích của API tổng hợp.
2. Lấy đúng dòng, đúng quan hệ từ từng nguồn.
3. Hạn trường theo **nguồn và use case**, không phải chỉ hạn ở JSON cuối.
4. Phân loại lại output sau khi JOIN/composition.
5. Chặn recipient không được phép với một số thành phần.
6. Không mặc định cache hoặc log toàn bộ combined object.
7. Quản lý retention của output nếu được lưu thành bản copy.

### 17.2. Search và retrieval

Một search service có thể trả document snippets, highlights và facets. Nếu chỉ lọc kết quả trên frontend sau retrieval, snippet trái quyền có thể đã đi vào server log hoặc AI context. Cần:

- Filter theo tenant/record scope **trước khi cung cấp kết quả**.
- Kiểm tra quyền với document/chunk và metadata.
- Redact hoặc không trả snippet chứa PII ngoài purpose.
- Áp policy cho highlights, raw extracted text và attachments.
- Reindex/invalidate khi classification, assignment hoặc deletion thay đổi.

### 17.3. AI tool response

AI agent nhận JSON tool response cũng là một **người tiêu thụ dữ liệu**. Nếu tool trả full customer profile để AI chỉ trả lời trạng thái đơn, dữ liệu dư đã đi vào model context.

Định nghĩa tool output như DTO:

~~~json
{
  "tool": "getOrderStatus",
  "result": {
    "orderRef": "ORD-TEST-1042",
    "status": "IN_TRANSIT"
  }
}
~~~

Không kèm raw address/contact/payment history, trừ khi tác vụ được duyệt thật sự cần và actor có quyền. Redact prompt/output, filter retrieval và đánh giá log/provider retention riêng. **Prompt injection trong tài liệu nguồn không phải lệnh cấp quyền** cho tool.

## 18. API response policy có version và audit

Để tránh xử lý tùy tiện, mỗi nhóm response nên có **data contract** nêu rõ field, dạng hiển thị, owner và review triggers.

### 18.1. Mẫu YAML policy

~~~yaml
response_policy:
  id: order-status-response
  version: 2026-11-30-v1
  owner: commerce-api-team
  purpose: order_status
  recipients:
    - authenticated_customer_with_order_relationship
    - assigned_support_agent
  source:
    asset: commerce.orders
    row_scope:
      tenant_isolation: required
      subject_relationship: required
      active_assignment_for_support: required
  output:
    media_type: application/json
    allowed_fields:
      orderRef: full_scoped_reference
      shipmentStatus: full
      statusUpdatedAt: full_when_needed
    denied_fields:
      - customer_name
      - customer_email
      - customer_phone
      - delivery_address
      - payment_reference
      - negotiated_discount
      - internal_note
    unknown_field_behavior: reject_or_omit_per_contract
  masking_profiles:
    contact_preview:
      enabled_for_this_response: false
      if_enabled: show_approved_suffix_only
  classification:
    source: confidential
    output_assessment: required
  transport:
    allow_shared_cache: false
    avoid_unnecessary_response_logging: true
    correlation_id_only_in_errors: true
  governance:
    owner_approval: required
    versioned_contract_tests: required
    review_on:
      - new_field
      - new_purpose
      - new_recipient
      - role_or_assignment_change
      - classification_change
      - export_format_change
      - cache_policy_change
  lifecycle:
    audit_retention_ref: policies/order-api-audit
    response_copy_inventory_when_materialized: required
~~~

Đây là **policy mô tả để học tập**, chưa tự chạy trong framework. Cần ánh xạ vào DTO/schema, authorization, mapper, gateway và test. `source: confidential` hay `output_assessment: required` không phải quyết định cho mọi tổ chức; nhãn thực tế tùy rủi ro và chính sách.

### 18.2. Field policy matrix dùng chung nhiều endpoint

Một số hệ thống có thể có policy engine quyết định `FULL/MASK/REDACT/OMIT/DENY` theo field.

~~~text
decision = fieldPolicy.evaluate({
    actorIdentity: trustedPrincipal,
    resource: authorizedOrder,
    fieldPath: "delivery.contact.phone",
    purpose: "order_support",
    recipient: "assigned_support_agent",
    label: "RESTRICTED",
    action: "orders.contact.read_masked"
})
~~~

Kết quả policy **không thay việc kiểm tra row scope và identity**. Không cho client tự đặt nhãn/purpose hoặc tự khẳng định role để mở field.

### 18.3. Chính sách thay đổi theo thời gian

Khi sửa contract hoặc label, cần xem:

- Response đã cache và links/export còn hiệu lực không?
- Các client cũ có thực sự cần field mới không?
- SDK analytics hoặc APM có tự thu field mới không?
- Có consumer nào phụ thuộc masked string format như mã định danh không?
- Tính đúng nghiệp vụ và compatibility sẽ được giữ thế nào?
- Policy ở GraphQL resolvers và streaming handlers có cùng phiên bản không?

**Không làm data contract leak chỉ vì muốn giữ backward compatibility.** Có thể dùng version endpoint/response riêng hoặc lộ trình chuyển đổi có kiểm soát, nhưng không để field dư tồn tại vô hạn.

## 19. Monitoring, audit và phát hiện field leakage

Một hệ thống cần kiểm tra sự khác nhau giữa **policy trên giấy** và payload thực gửi qua mạng.

### 19.1. Audit tối thiểu

~~~yaml
event_id: api-response-decision-0142
occurred_at: 2026-11-30T08:15:00Z
service: orders-api
operation: orders.status.read
actor_ref: opaque-agent-42
resource_ref: opaque-order-1042
purpose_id: order_support
response_contract_id: order-status-response
response_contract_version: 2026-11-30-v1
field_policy_version: field-policy-v3
decision: allowed
fields_returned_count: 3
masked_fields_count: 0
redacted_fields_count: 0
raw_payload_logged: false
~~~

Metadata như actor/resource refs, thời gian và số lượng trường vẫn có thể liên kết người và hoạt động. Log cần quyền, retention và export policy phù hợp.

### 19.2. Không thu raw payload để “chứng minh không lộ PII”

Để kiểm tra, có thể sử dụng:

- Synthetic integration test với dữ liệu giả.
- Schema validation và field-path allowlist.
- Test có giá trị marker nhạy cảm (ví dụ `SYNTHETIC_SECRET_MARKER`) và xác minh nó không xuất hiện.
- DLP scan được kiểm soát trên luồng thử nghiệm.
- Telemetry về số lượng lỗi policy, field mismatch và blocked responses.
- Sampling payload thật **chỉ khi có căn cứ, phạm vi hạn chế và kiểm soát tương ứng**, không tự bật full response logging.

Nếu lưu payload nhạy cảm để điều tra, đó là **một luồng xử lý riêng** cần authorization và retention; không phải chức năng quan sát mặc định.

### 19.3. Những tín hiệu cần cảnh báo

| Tín hiệu | Diễn giải | Phản ứng |
|---|---|---|
| Response có field ngoài allowlist | Schema drift hoặc bypass | Block/fail test, rà endpoint |
| User đọc field Restricted không có purpose | Field authorization failure | Chặn và điều tra |
| Cross-tenant response | Row authorization failure | Chặn, đánh giá khả năng exposure |
| Export lớn bất thường | Có thể thu dữ liệu quá mức | Xác minh actor, purpose và volume |
| Admin view không áp field policy | Bypass logic | Khắc phục role flow và test |
| SDK bật log response body | Bản sao mới ở telemetry | Tắt/giảm, review dữ liệu đã lưu |
| Masked value xuất ở cache chia sẻ | Cross-scope cache | Invalidate và kiểm tra quyền |
| Label nâng mức nhưng DTO không thay | Policy drift | Reclassify, review và rollback nếu cần |

Một lượt bị chặn **không đồng nghĩa dữ liệu đã bị lộ**; một lượt được phép cũng không đồng nghĩa xử lý đúng mục đích nếu policy thiếu. Cần phân biệt attempted, denied, possible exposure, confirmed exposure, remediation verified.

## 20. Thiết kế test: kiểm chứng không có dữ liệu dư thoát qua API

Kiểm thử phải gồm **positive và negative cases**, nhiều role, tenant, trạng thái dữ liệu và kiểu response.

### 20.1. Ma trận test

| Test | Dữ liệu/tình huống | Kỳ vọng |
|---|---|---|
| Customer đúng đơn | Truy cập đơn của mình | Chỉ `orderRef`, `status`, `updatedAt` |
| Cross-tenant | User A biết order ID tenant B | Không trả dữ liệu order B |
| Same tenant, wrong assignment | Agent A1 đọc ticket A2 | Không trả trường nhạy cảm hay status ngoài scope |
| Support masked contact | Có quyền preview | Chỉ suffix được duyệt; không có full contact |
| Support không có permission | Đề nghị `contactPhone` | Omit/deny theo contract |
| Delivery full contact | Shipment được phân đúng carrier | Chỉ field giao hàng cần, có purpose |
| Admin infrastructure | DB operator gọi API nghiệp vụ | Không tự xem profile đầy đủ |
| New entity field | Schema thêm `payment_secret` | Không xuất API khi DTO chưa đổi |
| Nested object | `customer.address.phone` | Không lộ qua JSON nhánh con |
| Array item | `items[].supplierCost` | Field ngoài contract bị loại |
| GraphQL alias/fragment | Request field nhạy cảm qua alias | Resolver auth, không lộ |
| gRPC field mask | Client yêu cầu field cao | Server chỉ trả field được phép |
| SSE/WebSocket | Stream message có PII | Lọc trước mỗi event |
| Error stack trace | Repository ném exception | Error contract không chứa SQL/PII |
| Validation echo | Request body có secret | Không phản chiếu raw secret |
| Location/header | Response redirect có ID nhạy cảm | Không lộ ngoài contract |
| Pagination count | Actor thấy 3/1000 đơn | Count chỉ từ scope được phép |
| Faceted search | Nhóm nhỏ theo khu vực | Disclosure review/giảm chi tiết |
| Cache cross-user | A1 rồi B2 truy cập cùng path | Không trả response từ A1 trái quyền |
| Policy revocation | Agent hết assignment | Không còn response được phép |
| Label upgrade | Cột nhạy cảm hơn theo policy | Trường được mask/redact/omit tương ứng |
| List/CSV export | User được xem một số dòng | Xuất đúng row/field scope |
| Webhook | Provider chỉ được giao shipment | Không nhận full order entity |
| AI tool | AI hỏi trạng thái đơn | Tool result chỉ trả trường cần |
| Raw logging | Bật debug ở lỗi giả lập | Log không chứa synthetic secret |
| Unknown field | Field mới trong object mapping | Block/omit theo allowlist |
| Invalid/short phone | Số thiếu 4 chữ số | Không trả suffix làm lộ toàn giá trị |
| Redaction false negative | Text chứa pattern lạ | Withhold/review theo sensitivity |
| Large response | List nhiều records | Rate/volume cap theo policy |
| Retention | Cache/export sau hết mục đích | Cleanup/hạn quyền có evidence |

### 20.2. Test DTO bằng strict field-set

Giả mã test:

~~~text
response = callApiAs(assignedAgent, "/orders/ORD-TEST-42")

assert response.status == 200
assert keys(response.json) ==
       {"orderRef", "shipmentStatus", "statusUpdatedAt"}

assert not containsAnyOf(response.body, [
    "SYNTHETIC_SECRET_MARKER",
    "demo@example.invalid",
    "payment_reference",
    "delivery_address",
    "internal_note"
])
~~~

Kỳ vọng này có ích vì **đúng field-set** sẽ phát hiện một field mới vô tình xuất hiện, kể cả field chưa được detector phân loại. Kết hợp thêm kiểm tra nested paths và các format khác JSON.

### 20.3. Ví dụ JUnit kiểm tra API response

Mã sau là **đoạn minh họa trong project Spring Boot có cấu hình MockMvc và security test context**, không phải unit test độc lập đã biên dịch:

~~~java
@Test
void orderStatusShouldNotContainSensitiveFields() throws Exception {
    mockMvc.perform(get("/orders/{ref}/status", "ORD-TEST-42")
            .with(user("assigned-agent")))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.orderRef").exists())
        .andExpect(jsonPath("$.shipmentStatus").exists())
        .andExpect(jsonPath("$.customerEmail").doesNotExist())
        .andExpect(jsonPath("$.paymentReference").doesNotExist())
        .andExpect(jsonPath("$.deliveryAddress").doesNotExist())
        .andExpect(jsonPath("$.internalNote").doesNotExist());
}
~~~

**Lưu ý:** mock principal `user("assigned-agent")` không tự chứng minh authorization phức tạp đã được cấu hình đúng. Cần integration test với **mapping user–tenant–assignment thực** và các trường hợp denied; đồng thời kiểm tra payload/serializer ở đường service production.

### 20.4. Contract test khi schema nguồn đổi

Kịch bản:

~~~text
Before:
  orders(entity) has field shipmentStatus

Change:
  orders(entity) adds customerNationalIdentifier

Expected:
  /orders/{id}/status response schema unchanged
  new field absent from JSON, GraphQL/gRPC output
  no raw response body in logs or traces
  consumer/webhook/export paths audited
~~~

Không kiểm thử chỉ “API vẫn trả HTTP 200”; cần kiểm tra **đúng các trường và đúng scope**.

### 20.5. Fuzz/property tests

Sinh các object giả với:

- Field nhạy cảm xuất hiện ở những cấp JSON khác nhau.
- Key dùng chữ hoa/thường, ký tự Unicode, dấu gạch, field alias.
- Object subtype và mảng rỗng/nhiều phần tử.
- Text chứa email/phone/secret marker ở định dạng bất thường.
- Policy role thay đổi trong khi stream đang chạy.
- Query parameters yêu cầu field không tồn tại hoặc toàn bộ field.
- Exception giữa chừng, timeout và retry.

Mục tiêu là chứng minh **output không chứa dữ liệu ngoài allowlist** và hành vi khi thiếu context là fail closed, không phải khẳng định mọi detector redaction đạt 100% recall.

## 21. Vận hành và quản trị thay đổi response filtering

Một sơ đồ quản trị thực tế:

1. **Data owner** xác nhận ý nghĩa trường, classification và mục đích.
2. **Product owner** xác định output cần thiết theo tác vụ và người dùng.
3. **Security/Privacy** review quyền, sensitivity, recipient và rủi ro suy luận.
4. **API team** cập nhật DTO/mapper, authorization và response schema.
5. **QA** tạo test positive/negative, leak marker và schema drift.
6. **Platform/SRE** kiểm tra cache, gateway, CDN, logs/APM và traffic.
7. **Data engineering** review webhook, export, BI, search và AI tools nếu dùng chung dữ liệu.
8. **Reviewer được ủy quyền** xác nhận thay đổi ở mức rủi ro cao, không tự hạ nhãn hoặc mở purpose.
9. **Operations** theo dõi runtime drift, revocation và bản sao/retention.

### 21.1. Khi nào cần review lại?

- Thêm field vào entity, DTO hoặc GraphQL schema.
- Đổi nhãn hoặc độ nhạy cảm của một trường.
- Thêm role, tenant relation, recipient hoặc purpose.
- Bật automatic serializer, mapper code generation hay auto-exposed schema.
- Thêm export format hoặc webhook.
- Thay chính sách caching.
- Đưa API response vào analytics, search, AI hoặc provider khác.
- Dùng shared library mới cho masking/redaction.
- Tăng mức chi tiết data output, thêm summary, filter hoặc total count.
- Thay retention/deletion hoặc quyền truy cập của dữ liệu nguồn.

### 21.2. Backward compatibility không phải lý do để giữ field dư mãi

Một client cũ có thể đang dựa vào field không còn được phép. Phương án phải cân nhắc product migration, contract versioning và thông báo thay đổi, nhưng **không được giữ trường nhạy cảm sai mục đích vô hạn chỉ để tránh lỗi client**. Nếu chưa thể rút field ngay, cần quản trị ngoại lệ có scope, owner, expiry và kiểm soát bù phù hợp.

### 21.3. Kế hoạch rollback

Nếu một phiên bản API mới vô tình mở PII:

- Chặn/rollback đường response không an toàn.
- Vô hiệu hóa cache và links/export liên quan.
- Giữ audit metadata để đánh giá khả năng truy cập.
- Điều tra bản sao downstream theo phạm vi thực.
- Sửa DTO/policy và bổ sung regression tests.
- Phân biệt lỗi phát hiện, dữ liệu có thể đã đi ra và exposure đã xác minh.
- Không log/copy raw PII nhiều hơn trong quá trình điều tra.

## 22. Tình huống thực hành: API đơn hàng đa tenant

Một nền tảng nhiều tenant có những thành phần:

~~~text
Customer Web / Support UI / Delivery Provider
  -> Orders API (REST + GraphQL)
  -> Orders database
  -> Customer profile database
  -> Order search index
  -> Analytics warehouse
  -> Notification webhook
  -> API gateway + CDN + APM
~~~

Model nguồn:

~~~text
orders(
    order_id, public_order_ref, tenant_id, customer_id,
    shipment_status, status_updated_at, order_total,
    payment_reference, negotiated_discount,
    delivery_address, internal_note
)

customers(
    customer_id, full_name, email, phone,
    marketing_preferences
)

support_assignments(
    tenant_id, order_id, agent_id,
    assignment_status
)

delivery_assignments(
    tenant_id, shipment_id, provider_id,
    assignment_status
)
~~~

Chính sách mẫu: `email`, `phone` và địa chỉ cần bảo vệ chặt; `order_total` và `negotiated_discount` là Confidential; `internal_note` có thể chứa dữ liệu Restricted; ID giao dịch liên kết khách cũng có thể nhạy cảm. Những nhãn này chỉ để minh họa.

### 22.1. Yêu cầu A — Customer xem trạng thái

API cũ:

~~~text
GET /orders/ORD-TEST-42
return orderEntity // full serialization
~~~

**Yêu cầu:** thiết kế DTO chỉ trả reference, status và thời điểm cập nhật; kiểm tra row scope khách–đơn; nêu cách không đưa data dư vào cache hoặc APM.

### 22.2. Yêu cầu B — Agent xem masked contact

Support agent A1 được giao đơn và chỉ cần xác nhận bốn số cuối điện thoại. API cũ trả cả `phoneFull` lẫn `phoneMasked` và frontend chỉ hiển thị masked.

**Yêu cầu:** loại `phoneFull` khỏi response; kiểm tra assignment/purpose và rủi ro phần đuôi; đề xuất hành động riêng nếu thực sự cần xem full contact.

### 22.3. Yêu cầu C — Provider giao hàng

Nhà vận chuyển được phân một shipment; cần địa chỉ giao và liên hệ cho shipment đó, không cần lịch sử mua và discount.

**Yêu cầu:** xác định data contract của provider, quyền theo shipment/tenant, nơi kiểm tra recipient, log, retry queue và retention của payload đã gửi.

### 22.4. Yêu cầu D — GraphQL lộ nested field

GraphQL response `order.customer.profile.address` có thể được user yêu cầu qua aliases và fragments. Frontend bình thường chỉ chọn `order.status`.

**Yêu cầu:** field resolver authorization, schema exposure và kiểm tra list/nested paths; test khai thác qua GraphQL không dựa vào việc UI không hiện field.

### 22.5. Yêu cầu E — Cache response theo URL

Một agent có quyền masked contact gọi endpoint trước; shared cache giữ response theo `/orders/{id}`, sau đó một agent khác truy cập cùng URL mà không được phân công.

**Yêu cầu:** giải thích vì sao masked response vẫn lộ; thiết kế caching/authorization đúng và cơ chế invalidation khi assignment đổi.

### 22.6. Yêu cầu F — Export, error và AI tool

Một endpoint CSV xuất full order profile; error handler phản chiếu raw SQL; AI support tool lấy full customer entity để trả lời status.

**Yêu cầu:** áp cùng policy cho CSV/error/tool, tránh raw PII ở APM, kiểm tra field allowlist và data minimization theo mục đích.

### 22.7. Gợi ý giải pháp

| Tình huống | Ranh giới bảo vệ | Cách làm chính |
|---|---|---|
| A | Customer–order relationship và fields | Row-scoped query + status-only DTO |
| B | Assignment/purpose và masked contact | Server-side masking; không gửi full contact song song |
| C | Provider, shipment và field scope | Recipient-specific contract + authorization + retention |
| D | Nested resolver và GraphQL schema | Field-level policy + query depth/complexity controls |
| E | Principal/tenant/record cache scope | Authorization trước cache; no-store hoặc cache riêng có kiểm soát |
| F | Alternate output paths | Export/AI/error riêng, cùng nguyên tắc field allowlist và audit |

### 22.8. Bài nộp và tiêu chí chấm

Một lời giải đầy đủ nên có:

1. **Ma trận actor × action × row scope × field scope × purpose × recipient**.
2. Ít nhất ba **DTO/response contracts** cho customer, support và provider.
3. Một SQL/query chỉ chọn record được phép và trường tối thiểu.
4. Quy tắc masking/redaction cho contact và free text, cùng giới hạn của chúng.
5. Cơ chế phòng IDOR/BOLA và cross-tenant access.
6. Sơ đồ API → policy → projection → output → cache/log/recipient.
7. Phương án cho GraphQL/gRPC/streaming, nested fields và errors.
8. Kiểm soát CSV/AI tool/webhook để không đi đường tắt.
9. Kiểm thử field drift, cache isolation, policy revocation và schema evolution.
10. Bằng chứng vận hành cho audit, contract version và output minimization.

**Không đạt** nếu chỉ viết “dùng regex thay email và điện thoại trước khi trả JSON” nhưng bỏ qua quyền theo record, dữ liệu lồng nhau, cache và các định dạng xuất khác.

## 23. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Serialize ORM entity trực tiếp | Trường mới tự lộ | Use-case DTO và allowlist |
| Chỉ ẩn ở frontend | Browser/client vẫn nhận raw | Filter tại server trước egress |
| Chỉ có field masking, không row auth | Xem trạng thái record của người khác | Object/tenant/assignment authorization |
| Tin client khai role/purpose | Tự nâng quyền xem field | Trusted principal + verified context |
| Trả full và masked cùng response | Client có bản rõ | Chỉ trả dạng được phép |
| Coi `***1234` là anonymous | Linkability vẫn có | Phân loại theo ngữ cảnh và tập người nhận |
| Dùng `null` cho mọi trường bị chặn | Lẫn dữ liệu thiếu với bị che | Contract rõ, omit/deny khi phù hợp |
| Coi regex/LLM redaction 100% | Free text lộ PII hiếm/secret | Layered controls, review, withhold |
| Chỉ lọc các field ở root | Nested object/array lộ | Nested DTO + field-path tests |
| Để GraphQL expose nhạy cảm | Alias/fragment truy vấn được | Field resolvers auth, schema review |
| Không kiểm tra gRPC messages | Field mới có thể xuất | Response message riêng và tests |
| Lọc khi stream đã gửi | Chunk nhạy cảm đã rời server | Filter trước từng chunk |
| Bỏ error/header metadata | SQL, ID, PII lộ qua status/header | Error/header contracts |
| Count ngoài row scope | Metadata tiết lộ dataset | Scope count/facets trước output |
| Cache chung theo URL | Cross-user/tenant disclosure | Cache scope hoặc no-store |
| Đánh đồng quyền view và export | CSV tải hàng loạt dữ liệu | Export permission + field/row controls |
| Dùng full internal DTO cho webhook | Vendor có dữ liệu dư | Recipient-specific data contract |
| AI tool trả hồ sơ đầy đủ | Model nhận dữ liệu không cần | Tool response minimization |
| Log raw response để audit | APM trở thành kho PII | Audit metadata tối thiểu |
| Không thử schema drift | Field mới vào response bất ngờ | Strict field-set contract test |
| Không xét policy revocation | Mask/ACL/cache lỗi thời | Policy version và invalidation |
| Thêm annotation hide mọi nơi | Lỗi ở format/serializer khác | Design DTO + output validation |
| Chỉ kiểm tra 200 OK | Không biết có field dư | Test chính xác schema và negative cases |
| Coi encryption thay masking | Actor nhận ciphertext/bản rõ ngoài purpose | Minimization + authorization + encryption |
| Giữ field cũ vì compatibility vô hạn | Tiếp tục xử lý dữ liệu không cần | Migration có quản trị và deadline |

## 24. Checklist triển khai API response filtering

- [ ] Endpoint có purpose, owner và recipient được xác định rõ.
- [ ] Phân biệt row access, field access và value masking/redaction.
- [ ] Authentication và authorization được thực thi bằng identity đáng tin.
- [ ] Mọi resource có row/tenant/owner/assignment check phù hợp.
- [ ] Data necessity matrix chỉ rõ trường cần, không cần và cần masked.
- [ ] Query/repository ưu tiên lấy đúng trường theo use case.
- [ ] Không serialize entity nguồn trực tiếp ra public/integration API.
- [ ] Response DTO/schema dùng **allowlist rõ ràng**, không dựa vào blacklist đơn lẻ.
- [ ] Client `fields/include` bị ràng buộc bởi quyền server, không mở theo request tùy ý.
- [ ] Các view model của customer, support, finance, provider được tách theo mục đích.
- [ ] Không trả full và masked value trong cùng response nếu actor chỉ được masked.
- [ ] Nhãn và policy của dữ liệu được rà khi trường hoặc purpose thay đổi.
- [ ] Masking suffix/prefix xét khả năng suy luận, trường ngắn và định dạng lỗi.
- [ ] Redaction free text có xử lý low-confidence, không tuyên bố detector hoàn hảo.
- [ ] Field được omit hoặc deny khi tác vụ không cần, thay vì mask để vẫn giữ dư.
- [ ] JSON lồng nhau, mảng, object subtype và dynamic maps được kiểm thử.
- [ ] GraphQL resolvers/aliases/fragments và gRPC field masks có kiểm tra quyền.
- [ ] REST list, search, pagination count và aggregation chỉ theo row scope.
- [ ] WebSocket/SSE/stream filter trước từng event/chunk và xử lý revocation.
- [ ] Error, validation, header, redirect và filename không chứa dữ liệu nhạy cảm dư.
- [ ] Cache/CDN/proxy không trả response user/tenant khác; TTL/invalidation đúng policy.
- [ ] CSV/PDF/webhook/AI tool có response contract và recipient authorization riêng.
- [ ] Không log raw request/response hoặc field nhạy cảm tại gateway/APM/debug path.
- [ ] Audit chỉ chứa metadata tối thiểu, có quyền và retention.
- [ ] Test positive/negative gồm actor khác tenant và assignment khác.
- [ ] Strict field-set/schema tests phát hiện field mới không được duyệt.
- [ ] Có regression tests cho nested field, GraphQL, gRPC, streaming và export.
- [ ] Có kiểm tra policy server fail closed khi thiếu context hoặc policy service lỗi.
- [ ] Có review khi classification, recipient, purpose, schema, cache hoặc format đổi.
- [ ] Có kế hoạch rollback và điều tra khi phát hiện response leakage.
- [ ] Có evidence chứng minh payload thực được lọc, không chỉ UI bị ẩn.

**Điểm cần ghi nhớ:** *API response filtering* là **điểm kiểm soát dữ liệu trước khi ra khỏi ranh giới hệ thống**, kết nối chính sách phân loại với quyền theo bản ghi, quyền theo trường, mục đích và người nhận. Biện pháp mạnh nhất thường bắt đầu bằng **không lấy hoặc không tạo trường không cần**, sau đó mới áp masking/redaction cho giá trị thật sự phải xuất. Lọc phải hoạt động trên **mọi kiểu response, dữ liệu lồng nhau, error, streaming, cache, export, webhook và tool AI**. Một API chỉ đạt minimization khi **người nhận chỉ thấy đúng dữ liệu cần và được phép**, và các bài kiểm thử chứng minh điều đó sau mỗi lần thay đổi schema hoặc policy.



