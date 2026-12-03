# Data minimization trong integration: chỉ chia sẻ dữ liệu đủ cho mục đích được phép

## 1. Integration làm dữ liệu vượt qua ranh giới tin cậy

Một hệ thống SaaS thường phải kết nối với CRM, cổng thanh toán, nền tảng gửi email, hệ thống phân tích, đối tác logistics, ứng dụng kế toán hoặc các dịch vụ nội bộ. Integration giúp tự động hóa công việc, nhưng mỗi kết nối cũng tạo một **đường dữ liệu rời khỏi thành phần đang kiểm soát nó**.

Giả sử dịch vụ bán hàng cần gửi thông báo “đơn hàng đã giao” qua nhà cung cấp email. Một cách triển khai nhanh là gửi nguyên object `Order`:

~~~json
{
  "order_id": "ord-A17",
  "tenant_id": "tenant-A",
  "customer_id": "cus-831",
  "customer_name": "Lan",
  "email": "example@example.test",
  "phone": "000-000-000",
  "shipping_address": "Example address",
  "payment_token": "DO_NOT_SEND",
  "internal_risk_score": 0.84,
  "discount_strategy": "private-campaign-2026",
  "agent_notes": "Internal only",
  "order_status": "DELIVERED"
}
~~~

Nhà cung cấp email có thể chỉ cần **địa chỉ người nhận, mã đơn hiển thị và nội dung thông báo**. Những trường còn lại làm tăng lượng thông tin bên thứ ba được nhìn thấy, lưu giữ, ghi log hoặc vô tình trả lại qua sự cố.

**Data minimization trong integration** là thiết kế để mỗi luồng trao đổi **chỉ thu thập, truy xuất, biến đổi, truyền, lưu và giữ lại tập dữ liệu thật sự cần thiết cho một mục đích cụ thể, trong thời gian và phạm vi quyền phù hợp**.

Đây là nội dung thuộc chương **Minimized sharing** của module **Secure Design Principles**. Bài học liên kết với:

- **Least privilege:** integration identity chỉ đọc/ghi loại dữ liệu và tài nguyên cần cho công việc.
- **Secure defaults:** một trường mới thêm vào model nội bộ **không tự xuất hiện** trong payload đối tác.
- **Defense in depth:** kiểm tra quyền nguồn, DTO allowlist, giới hạn kênh truyền, IAM, audit, retention và test đầu ra.
- **Fail securely:** khi không xác minh được đối tác, tenant, sự đồng ý/cơ sở xử lý hay purpose binding theo policy, không chuyển sang xuất dữ liệu rộng hơn.
- **Trust boundaries:** coi API bên thứ ba, message bus, data warehouse và hệ thống hỗ trợ là những miền tin cậy riêng.
- **Attack surface reduction:** giảm số integration, endpoint, field, credential, callback và bản sao lưu không cần thiết.

**Mục tiêu học tập:** người học có thể xác định một luồng integration thật sự cần dữ liệu nào, thiết kế contract giới hạn theo purpose/tenant/action, xây kiến trúc biến đổi dữ liệu trước khi gửi, kiểm soát rủi ro webhook–API–ETL–analytics và lập phép thử rò rỉ dữ liệu **trước khi triển khai**.

## 2. Data minimization không phải đơn giản “xóa bớt vài field”

Một thiết kế có thể chỉ gửi ba trường, nhưng nếu gửi chúng tới **sai đối tác, sai tenant, sai thời điểm hoặc giữ quá lâu**, nó vẫn vi phạm mục tiêu tối thiểu hóa và bảo mật.

Hãy phân tích theo những chiều sau:

| Chiều tối thiểu hóa | Câu hỏi thiết kế | Ví dụ |
|---|---|---|
| **Mục đích** | Tại sao bên nhận cần dữ liệu này? | Gửi xác nhận giao hàng, không phải chấm điểm tín dụng |
| **Thuộc tính** | Trường nào là tối thiểu đủ? | Email, mã đơn và mã trạng thái |
| **Độ chi tiết** | Có cần giá trị chính xác hay chỉ nhóm/tổng hợp? | Nhóm tuổi thay vì ngày sinh |
| **Tập bản ghi** | Cần những đối tượng nào? | Chỉ đơn hàng đã giao trong tenant được cấp |
| **Chủ thể/tenant** | Ai có quyền yêu cầu chia sẻ? | Tenant A đã bật integration cho đúng tài khoản |
| **Người nhận** | Dịch vụ/account/region nào được phép nhận? | Đúng account của đối tác đã cấu hình và xác minh |
| **Thời điểm/tần suất** | Gửi lúc nào, có cần cập nhật liên tục? | Event khi đơn hoàn tất thay vì đồng bộ mỗi phút |
| **Thời hạn lưu** | Có cần giữ bản sao bao lâu? | TTL ở queue retry, log và storage theo hợp đồng |
| **Khả năng truy cập** | Ai tại bên nhận hoặc bên gửi có thể xem dữ liệu? | API key chỉ gọi chức năng gửi thông báo |
| **Vòng đời** | Khi thu hồi integration, dữ liệu và quyền được xử lý thế nào? | Dừng event, revoke token, xử lý dữ liệu theo retention contract |

**Không thu thập hoặc không gửi dữ liệu là lựa chọn có tính bảo mật**, nếu yêu cầu nghiệp vụ vẫn đáp ứng được. Tối ưu hóa payload chỉ là một phần của quá trình này.

### 2.1. “Need-to-know” khác “nice-to-have”

Tự hỏi: nếu bỏ trường X, tích hợp **có còn hoàn thành đúng hành động đã được chấp thuận** không?

- Nếu **có**, trường X có thể không cần.
- Nếu **không**, cần mô tả vai trò của X trong kết quả, quyền và mức chi tiết.
- Nếu **chưa biết**, phải xác minh yêu cầu trước khi cho phép truyền mặc định.

Đừng để mong muốn “dùng cho tính năng tương lai” trở thành lý do gửi toàn bộ hồ sơ từ hôm nay.

### 2.2. Data minimization không đồng nghĩa làm hỏng chức năng

Một cổng giao hàng có thể thật sự cần tên, số điện thoại và địa chỉ nhận; chỉ gửi mã đơn có thể khiến công việc không thực hiện được. Minimized sharing đòi **đủ cho mục đích được phép**, không phải số field thấp nhất bằng mọi giá.

Điểm cần chứng minh là **không có dữ liệu dư thừa so với mục đích, độ chính xác và hạn giữ cần thiết**, đồng thời các control khác bảo vệ luồng bắt buộc.

## 3. Xác định trust boundary và luồng dữ liệu integration

Một request có thể bắt đầu trong sản phẩm nhưng bản sao dữ liệu đi xa hơn API call ban đầu:

~~~mermaid
flowchart LR
    U["Tenant user"] --> API["SaaS API / domain"]
    API --> DB[("Tenant data store")]
    API --> POLICY["Identity + policy + integration config"]
    DB --> MAP["Purpose-specific mapper"]
    POLICY --> MAP
    MAP --> OUT["Outbound connector"]
    OUT --> EXT["External partner API"]
    MAP --> QUEUE[("Retry queue")]
    QUEUE --> OUT
    OUT --> LOG["Telemetry / audit"]
    EXT --> CB["Webhook callback"]
    CB --> API
    OUT --> WH[("Optional data warehouse")]
~~~

**Lưu ý:** sơ đồ này có nhiều **ranh giới** và một số nhánh có thể không cần tồn tại. Nếu một integration chỉ cần thông báo trạng thái, không nhất thiết đưa mọi payload vào data warehouse. Nếu retry queue cần lưu payload, đây là một **bản sao dữ liệu có vòng đời, quyền đọc và thời hạn riêng**.

### 3.1. Những ranh giới phải đánh giá

| Ranh giới | Thông tin có thể chưa đáng tin | Điều cần kiểm chứng |
|---|---|---|
| User → API | Tenant ID, account liên kết, yêu cầu export | Identity, membership, quyền chia sẻ và mục đích |
| API → domain/data | Resource ID, trạng thái và classification | Ownership, field-level policy, data scope |
| Domain → mapper | Entity chứa nhiều field hơn contract | Mapper allowlist, không tự serialize raw entity |
| Mapper → connector | Partner ID, destination URL, token | Recipient, audience, auth, egress và payload |
| Connector → partner | Payload rời miền kiểm soát nội bộ | Kênh TLS, account hợp lệ, contract và retention |
| Connector → queue | Retry metadata/body | TTL, encryption/access, idempotency và redaction |
| Connector → logs/traces | Request headers/body, lỗi SDK | Không ghi raw secrets hoặc PII không cần |
| Partner → webhook | Event, chữ ký, resource ID | Xác minh nguồn, chống replay, tenant mapping, schema |
| API → analytics | Dữ liệu gốc hoặc đã biến đổi | Mục đích, dữ liệu tối thiểu, scope dashboard và retention |
| Operator → integration admin | Cấu hình endpoint, token, scope | IAM, approval khi cần, audit thay đổi |

**Một kết nối HTTPS không tự bảo đảm data minimization.** TLS giúp bảo vệ kênh truyền theo cấu hình phù hợp, nhưng không quyết định **nên truyền những field nào và gửi cho ai**.

### 3.2. Lập bản đồ dữ liệu trước khi viết connector

Một **data-flow inventory** nên trả lời:

~~~text
Source      : Order service / tenant A
Trigger     : Order chuyển sang DELIVERED
Purpose     : Gửi thông báo giao hàng
Recipient   : Email provider account của tenant A
Data fields : recipient_email, display_order_id, delivery_status
Transform   : Lược bỏ payment/notes/phone/address, chuẩn hóa status
Authority   : Tenant A bật integration + workflow cho phép thông báo
Retention   : Phù hợp hợp đồng của provider, queue/log nội bộ theo policy
Revocation  : Disable connector, revoke credentials, stop future events
Owner       : Notification service + data owner
Test        : Không có trường nội bộ trong payload, queue, log, DLQ
~~~

Đây là **mẫu thiết kế minh họa**, không phải một policy/pháp lý mặc định. Thời gian lưu và thẩm quyền phải được xác định theo **sản phẩm, hợp đồng và phân loại dữ liệu** thực tế.

## 4. Phân loại dữ liệu trước khi đưa vào integration

Không thể quyết định field có cần thiết hay không nếu chưa biết chúng **là gì và mức nhạy cảm ra sao**.

| Nhóm | Ví dụ | Cân nhắc |
|---|---|---|
| **Public** | Tài liệu công khai, trạng thái dịch vụ công bố | Kiểm tra nội dung thực sự public, không trộn tenant |
| **Business internal** | Giá vốn, chiến lược giảm giá, ghi chú vận hành | Không chia sẻ nếu không nằm trong mục đích/contract |
| **Customer personal data** | Tên, email, điện thoại, địa chỉ | Mục đích, trường tối thiểu, recipient, retention |
| **Sensitive business data** | Doanh thu chi tiết, hợp đồng, hóa đơn | Quyền export, tenant scope, data processing agreement khi phù hợp |
| **Credential/secret** | Access token, API key, session cookie, signing key | Không đưa vào payload nghiệp vụ/log; xử lý qua secret manager |
| **Security metadata** | Risk score, fraud signal, flags phân quyền | Chỉ chia sẻ nếu mục đích thực sự yêu cầu và được phép |
| **Derived/aggregate** | Tổng số khách, thống kê theo nhóm | Xem rủi ro suy luận và kích thước nhóm |
| **Identifiers** | User ID, tenant ID, order ID, external ID | Định danh có thể liên kết/bóc tách người, không mặc nhiên vô hại |
| **Operational telemetry** | Trace ID, latency, error codes | Tránh nhúng payload, token hoặc ID nhận diện nhạy cảm không cần |

### 4.1. Một trường ít nhạy cảm trong DB vẫn có thể nhạy cảm khi chia sẻ

Ví dụ `customer_id` riêng không có tên người, nhưng đối tác đã có bảng đối chiếu `customer_id → email`. Khi ghép dữ liệu, ID này **có thể nhận diện cá nhân** hoặc liên kết hồ sơ giữa hệ thống. Vì thế **minimization phải xét bối cảnh của bên nhận** và khả năng nối dữ liệu.

### 4.2. Field-level classification cần cập nhật khi schema đổi

Nếu entity `Customer` được thêm `fraud_risk_score` nhưng connector dùng `serialize(customer)`, field mới có thể tự chảy ra bên ngoài. Một **allowlist projection** giúp field mới mặc định **không được xuất**, đúng tinh thần secure defaults.

Không chỉ kiểm tra model chính; nested object, metadata map, custom attributes và attached file cũng có thể chứa thông tin ngoài mục đích.

## 5. Từ “serialize entity” sang “purpose-specific projection”

### 5.1. Anti-pattern: gửi nguyên entity nội bộ

~~~python
# KHÔNG AN TOÀN VỀ THIẾT KẾ: mô tả cách dữ liệu dư thừa bị lộ.
def notify_delivery_bad(order, provider):
    payload = order.to_dict()  # Có thể chứa mọi field, kể cả field mới.
    provider.send_event("order.delivered", payload)
~~~

Code có vẻ ngắn và dễ bảo trì, nhưng **định dạng DB/domain trở thành contract đối tác không kiểm soát**. Một developer thêm trường vào entity có thể vô tình mở rộng dữ liệu chia sẻ.

### 5.2. Mẫu mapping có allowlist theo use case

~~~python
from dataclasses import dataclass, asdict

@dataclass(frozen=True)
class DeliveryNoticeV1:
    recipient_email: str
    display_order_id: str
    delivery_status: str

def build_delivery_notice(order, recipient):
    if order.status != "DELIVERED":
        raise ValueError("not a delivery event")

    return DeliveryNoticeV1(
        recipient_email=recipient.verified_notification_email,
        display_order_id=order.public_display_id,
        delivery_status="delivered",
    )

def send_delivery_notice(order, recipient, connector):
    payload = build_delivery_notice(order, recipient)
    connector.send("delivery.notice.v1", asdict(payload))
~~~

**Đây là mã minh họa, chưa phải production.** Thao tác gửi còn cần xác minh quyền của workflow, mapping tenant → provider account, consent/notification preference nếu nghiệp vụ và policy yêu cầu, idempotency, error handling, quản lý credential và audit. Không nên lấy `recipient_email` tùy ý từ một request và tự xem nó là người nhận đã được cấp phép.

### 5.3. Xây schema contract theo purpose thay vì theo bảng DB

~~~yaml
integration: delivery-notification
schema_version: 1
purpose: notify_delivery_status
trigger: order.delivered
allowed_fields:
  - recipient_email
  - display_order_id
  - delivery_status
forbidden_examples:
  - payment_token
  - internal_risk_score
  - agent_notes
  - customer_date_of_birth
recipient_scope: configured_provider_account_for_authorized_tenant
~~~

Đây là **mẫu mô tả contract**, không phải cấu hình IAM tự có hiệu lực. Contract cần được kiểm tra bằng code, review và test; một file YAML ghi `forbidden_examples` không thể tự chặn serializer tổng quát.

### 5.4. Vì sao field allowlist có lợi khi nâng cấp?

| Sự kiện thay đổi | Gửi raw entity | Gửi DTO projection |
|---|---|---|
| DB thêm `internal_note` | Có thể bị xuất tự động | Không xuất nếu DTO chưa đổi |
| Đổi tên cột nội bộ | Có thể phá contract đối tác | Mapper hấp thụ thay đổi |
| Một tenant có chính sách dữ liệu khác | Khó phân loại khi xuất toàn entity | Mapper/policy chọn field theo scope |
| Provider yêu cầu field mới | Có thể mở quá nhiều field để “cho tiện” | Review một thay đổi contract có mục đích |
| Cần test không lộ PII | Phải rà soát toàn object graph | Test tập key và nested schema rõ ràng |

## 6. Phạm vi dữ liệu theo tenant, principal và resource

**Data minimization không thay authorization.** Payload ba trường vẫn có thể gây rò nghiêm trọng nếu được xây từ tài nguyên thuộc tenant khác.

### 6.1. Những nguồn giá trị dễ bị nhầm thành quyền

| Input | Chỉ cho biết | Chưa chứng minh |
|---|---|---|
| `tenant_id` trong HTTP body | Tenant mà caller muốn nhắc tới | Caller có quyền chia sẻ dữ liệu tenant đó |
| `integration_id` trong URL | Cấu hình connector được yêu cầu | Connector thuộc tenant caller |
| `customer_id` trong event | ID được gửi tới consumer | Resource tồn tại trong scope được phép |
| `external_account_id` | Account đối tác được chỉ định | Account đó là người nhận hợp lệ |
| `X-User` trong request | Giá trị header | Caller thực sự là user này |
| Token còn hạn | Một số claim đã xác minh theo issuer/audience | Quyền export mọi field/resource |

Một tenant A có thể kết nối cùng loại CRM như tenant B, nhưng dùng **hai account/credential độc lập**. Nếu mapper chọn sai account, payload tối thiểu của A vẫn bị gửi đến B.

### 6.2. Luồng authorize trước khi chia sẻ

~~~mermaid
flowchart TD
    R["Integration trigger / request"] --> A["Xác thực caller hoặc job producer"]
    A --> T["Xác minh tenant, integration owner và purpose"]
    T --> P{"Policy cho phép export action/resource?"}
    P -- "Không / không thể xác minh" --> D["DENY, không gửi payload"]
    P -- "Có" --> Q["Query dữ liệu scoped theo tenant/resource"]
    Q --> M["Map purpose-specific DTO, field allowlist"]
    M --> V["Validate recipient, schema và data classification"]
    V --> O["Send qua connector/account được phép"]
    O --> AUD["Audit, retention và xử lý retry"]
~~~

**Quan trọng:** có thể cần lệnh đọc metadata để quyết định quyền, nhưng trước khi truy xuất toàn bộ dữ liệu/serialize ra ngoài phải có cơ chế lọc đúng. Quyền có thể thay đổi giữa lúc kiểm tra và gửi; với dữ liệu nhạy cảm, cần thiết kế tính mới, revision và điều kiện tại thời điểm gửi.

### 6.3. Pseudocode cho outbound integration đa tenant

~~~python
def export_contact_to_crm(request, contact_id):
    actor = authenticate(request)
    if actor is None:
        return response(401)

    selected_tenant = request.route_params["tenant_id"]
    try:
        integration = integration_store.get_by_tenant_and_purpose(
            tenant_id=selected_tenant,
            purpose="crm_contact_sync",
        )
        if integration is None or not integration.is_active:
            return response(404)

        contact = repository.get_contact_scoped(
            tenant_id=selected_tenant,
            contact_id=contact_id,
        )
        if contact is None:
            return response(404)
        if not policy.can(actor, "contact:export_to_crm", contact, integration):
            return response(403)

        projection = CrmContactV1(
            external_ref=contact.integration_reference,
            display_name=contact.name,
            business_email=contact.allowed_business_email,
        )
        connector = connector_registry.for_verified_account(integration)
        connector.enqueue_outbound(
            schema="crm.contact.v1",
            tenant_id=contact.tenant_id,
            integration_id=integration.id,
            resource_id=contact.id,
            resource_version=contact.version,
            payload=projection,
        )
    except PolicyUnavailable:
        return response(503)

    return response(202)
~~~

**Mã giả học thuật.** Trường `allowed_business_email` phải được tính đúng theo chính sách, không chỉ được đặt tên như vậy. Tạo job và lưu intent cần cơ chế nhất quán; worker phải kiểm tra đúng integration/account và quyền theo thời điểm được chọn, chống replay, giữ dữ liệu tối thiểu trong queue và quản lý lỗi/bản sao.

### 6.4. Chia sẻ liên tenant hợp lệ

Một tổ chức có thể chủ động chia sẻ dữ liệu với kế toán của tổ chức khác. Đây không phải ngoại lệ “bỏ authorization”, mà là **grant có scope rõ**:

- Ai cấp quyền, dựa trên action và owner nào?
- Bên nhận là principal, tenant hay ứng dụng cụ thể nào?
- Những resource/field nào, cho mục đích gì?
- Có thời hạn, quyền thu hồi, downstream sharing và audit không?
- Integration có được phép lưu bản sao hoặc chuyển tiếp tiếp không?

Grant `invoice:read` không tự đồng nghĩa `invoice:export_all`; một quyền xem hóa đơn qua ứng dụng không mặc định cho phép gửi bản đầy đủ sang bất kỳ webhook URL nào.

## 7. Outbound API: chỉ cấp scope và chỉ gửi payload cần thiết

Một connector không chỉ chia sẻ data qua JSON. **Credential** và **network permission** của nó cũng định hình khả năng truy cập dữ liệu ở các bên.

### 7.1. Giới hạn token và quyền gọi API

Không dùng cùng API key có quyền “đọc mọi contact, xóa mọi account, sửa billing” chỉ để gửi một thông báo. Nếu nhà cung cấp hỗ trợ scope/role, chọn **scope thấp nhất đủ cho tính năng**.

| Việc tích hợp | Quyền cần thiết theo mục đích | Quyền không nên cấp nếu không cần |
|---|---|---|
| Gửi thông báo email | Gửi email theo sender/tenant đã cấu hình | Đọc toàn contact DB hoặc quản trị tài khoản provider |
| Đồng bộ contact sang CRM | Tạo/cập nhật contact trong account được chọn | Xóa CRM hoặc export mọi dữ liệu account |
| Nhận trạng thái thanh toán | Đọc event/trạng thái payment liên quan | Refund/payment administration nếu không dùng |
| Đọc tồn kho | Read inventory API ở scope phù hợp | Create purchase order hoặc write price |
| Gửi dữ liệu phân tích | Ingest event với schema đã cấp | Query raw customer dataset hoặc quản trị workspace |

Phân quyền tối thiểu không thay cho **field minimization**: token có scope `contacts:write` vẫn có thể truyền quá nhiều PII nếu payload gửi raw entity.

### 7.2. Không cho client tự chọn destination tùy ý

Ví dụ nguy hiểm:

~~~python
# KHÔNG AN TOÀN: người gọi tự chỉ định endpoint nhận dữ liệu.
def send_customer_bad(request, customer):
    http.post(request.json["destination_url"], json=customer.to_dict())
~~~

Nếu caller có thể chọn URL nội bộ, localhost hoặc một địa chỉ của đối thủ, nguy cơ gồm **SSRF**, truy cập network nội bộ và **exfiltration** dữ liệu. Cần dùng **registry các integration destination đã được kiểm soát**, xác minh quyền sửa cấu hình, DNS/redirect/IP policy theo threat model và giới hạn egress thực tế.

**Chỉ kiểm tra URL bằng một regex hoặc prefix hostname là chưa đủ**, đặc biệt khi có redirect, DNS rebinding, IPv6, IDN hoặc đường proxy. Nếu hệ thống cho phép webhook URL tùy chỉnh theo sản phẩm, cần quy tắc chống SSRF và người tạo endpoint có thẩm quyền theo tenant.

### 7.3. Bảo vệ secret của integration

Credential nên được quản lý qua secret manager hoặc cơ chế bảo vệ tương ứng, được cấp cho đúng workload/connector, có rotate/revoke và không xuất trong:

- JSON payload nghiệp vụ.
- Exception, tracing, debug log hoặc metrics label.
- File export/ticket hỗ trợ.
- URL query string nếu có cơ chế an toàn hơn.
- Queue message hoặc DLQ mà nhiều consumer có thể đọc.

**Không gắn global admin token vào mọi connector** chỉ vì tiện cấu hình. Khi tenant tắt integration hoặc credential bị thu hồi, không dùng cache credential cũ vô thời hạn.

## 8. Webhook: minimization phải có ở cả chiều gửi lẫn nhận

Webhook có thể là **outbound** từ SaaS sang đối tác hoặc **inbound** từ đối tác vào SaaS. Hai chiều có trust boundary khác nhau.

### 8.1. Outbound webhook: tránh “event toàn bộ object”

Với event `order.delivered`, payload có thể:

~~~json
{
  "event_id": "evt-A004",
  "event_type": "order.delivered.v1",
  "tenant_ref": "tenant-A-alias-for-this-connector",
  "order_ref": "ord-display-17",
  "delivered_at": "2026-12-03T03:00:00Z"
}
~~~

Những trường ở trên chỉ là **ví dụ**. `tenant_ref` có thể không cần nếu mỗi webhook endpoint đã gắn với một account/tenant; ID và timestamp cũng cần được review theo mục đích. Nếu đối tác cần chi tiết hơn, có thể dùng **API pull với token/scope riêng** thay vì nhồi toàn bộ object vào event push.

### 8.2. Event notification so với full data push

| Mẫu | Lợi ích | Điều cần cân nhắc |
|---|---|---|
| Full object push | Bên nhận không cần request tiếp | Dễ lộ field dư, payload/copy lưu ở nhiều nơi |
| Minimal event envelope | Giảm dữ liệu được đẩy qua webhook | Bên nhận có thể cần API pull theo quyền |
| Reference + scoped fetch | Dữ liệu lấy đúng lúc, có quyền/TTL riêng | Thêm latency, authn/authz, vòng đời reference |
| Aggregated/batched event | Giảm request | Tăng blast radius, log/retry có thể chứa dữ liệu nhiều người |

**Reference không tự là vô hại:** một ID có thể cho phép lookup hoặc nhận diện người dùng, và link có capability cần được giới hạn. Không đưa URL tải trực tiếp dài hạn vào một event sẽ đi qua nhiều hệ thống nếu không cần.

### 8.3. Inbound webhook: không tin dữ liệu đã ký thành quyền toàn cục

Một chữ ký hợp lệ có thể chứng minh payload đến từ nguồn nắm secret theo hợp đồng; nó không chứng minh đối tác có quyền **sửa tenant hay resource tùy ý**.

Luồng inbound đề xuất:

1. Xác định provider account/credential và tenant mapping từ cấu hình server đã xác minh.
2. Xác thực chữ ký trên **raw request bytes** theo scheme provider, giới hạn kích thước và thời gian/replay phù hợp.
3. Parse schema version được hỗ trợ, reject type/field không hợp lệ.
4. Đối chiếu event/resource với integration ownership và trạng thái tại nguồn có thẩm quyền.
5. Chỉ áp dụng hành động nghiệp vụ được phép cho đúng resource.
6. Dùng idempotency theo event/intent để không nhân side effect khi retry.
7. Audit tối thiểu, tránh log raw payload nhạy cảm.

### 8.4. Replay và payload lưu ở DLQ

Một webhook/event có thể được phát lại sau khi đã đổi tenant, revoke integration hoặc xóa dữ liệu. Khi xử lý replay, không tự xem “sự kiện từng hợp lệ” là quyền hiện hành; chọn rõ hợp đồng snapshot/reauthorization. DLQ cũng là bản sao cần **TTL, access control, redaction và quy trình xử lý**.

## 9. Event bus và async worker: bản tin tối thiểu, authority rõ

Trong kiến trúc sự kiện, một event có thể có nhiều consumer. Nếu producer đưa **toàn bộ entity** vào event bus, mọi consumer được phép subscribe có thể nhận dữ liệu nhạy cảm mà họ không cần.

### 9.1. Event envelope và phần dữ liệu nghiệp vụ

~~~text
Event envelope:
  event_id
  event_type/version
  source/service identity (được broker/producer chứng thực)
  resource_ref
  tenant scope phù hợp
  occurred_at
  correlation_id không chứa secret

Purpose-specific body:
  chỉ những trường consumer cần cho event này.
~~~

Không phải mọi event đều phải có toàn bộ metadata trên. `correlation_id` hoặc `tenant_id` có thể là dữ liệu nhạy cảm trong một ngữ cảnh; cần kiểm tra hợp đồng và người nhận.

### 9.2. Phân biệt event nội bộ và event đối tác

Không nên tái sử dụng nguyên một event `CustomerUpdatedInternal` có thông tin vận hành cho outbound webhook `customer.updated`. Tốt hơn là **public integration event mapper** đọc thông tin cần thiết rồi xuất schema riêng, có review và version.

| Nội bộ | Outbound cho đối tác |
|---|---|
| Có thể chứa entity revision, internal actor ID, risk flags | Chỉ field theo purpose và contract |
| Consumer là những service được giới hạn bằng IAM | Consumer ở miền tin cậy riêng |
| Có thể phục vụ nhiều workflow nội bộ | Không tiết lộ chi tiết triển khai không cần |
| Schema có vòng đời theo code domain | Schema version/compatibility phục vụ đối tác |

### 9.3. Queue payload hay chỉ job reference?

Một số job cần payload để tránh lấy lại dữ liệu đã đổi; số khác chỉ cần `job_id` và fetch scoped data khi xử lý. Đánh đổi:

- **Payload snapshot:** chính xác theo thời điểm tạo, nhưng lưu thêm bản sao PII trong broker/DLQ/backup.
- **Job reference:** giảm PII trong queue và có thể reauthorize tại lúc xử lý, nhưng thêm dependency đọc job store và phải giải quyết consistency.
- **Encrypted payload:** bảo vệ một số rủi ro khi lưu/đọc trái phép nhưng không loại bỏ dữ liệu dư thừa; bên giải mã vẫn có thể thấy toàn payload.

Quyết định dựa vào purpose, freshness, tính nguyên tử và nguồn tin cậy. Không có một mẫu duy nhất đúng cho mọi event.

### 9.4. Hạn chế subscribe và quyền đọc broker

Minimization còn là **ai có thể nhận event**. Dù payload ít field, một consumer không liên quan vẫn không nên có quyền subscribe nếu không cần. Tách topic, IAM, consumer group, environment và tenant/sensitivity khi thích hợp; theo dõi số bản sao và retention ở broker.

## 10. Data warehouse, analytics và ETL: chia sẻ dữ liệu dẫn xuất

Analytics thường được coi là “hậu trường”, nhưng vẫn là một integration có trust boundary. Warehouse hoặc BI tool có thể chứa bản sao dữ liệu chi tiết, kết hợp nhiều tenant và mở khả năng truy vấn khác với ứng dụng chính.

### 10.1. Câu hỏi trước khi xuất dữ liệu phân tích

- Mục đích là đo lượt truy cập, phát hiện lỗi hay phân tích doanh thu?
- Có cần **user ID ổn định**, hay chỉ đếm event?
- Có cần **toàn văn nội dung** hay chỉ loại hành động và thời lượng?
- Có cần từng transaction hay chỉ aggregate theo ngày/tenant?
- Có cần ghép qua nhiều thiết bị hoặc sản phẩm không?
- Ai có quyền truy vấn warehouse và export kết quả?
- Bao lâu sau khi kết thúc phân tích thì dữ liệu có thể được giảm độ chi tiết hoặc xóa?

### 10.2. Ví dụ telemetry ít dữ liệu hơn

Anti-pattern:

~~~json
{
  "event": "search",
  "user_email": "example@example.test",
  "query_text": "private medical details",
  "request_headers": {"Authorization": "DO_NOT_LOG"},
  "full_result": [{"customer_record": "DO_NOT_EXPORT"}]
}
~~~

Thay bằng event theo purpose đo hiệu năng:

~~~json
{
  "event_type": "search.completed.v1",
  "service": "search-api",
  "duration_ms": 83,
  "result_bucket": "1-10",
  "query_category": "general"
}
~~~

**Ví dụ trên không có nghĩa mọi analytics đều nên bỏ tenant/user ID**. Có trường hợp đo quota hoặc phát hiện gian lận cần định danh; khi đó phải nêu mục đích, quyền và retention rõ. Hãy chọn độ chi tiết thấp nhất đủ đáp ứng câu hỏi cần trả lời.

### 10.3. Aggregate có thể vẫn tiết lộ thông tin

Một dashboard công bố “1 người dùng thuộc nhóm nguy cơ cao” của một tenant rất nhỏ có thể tiết lộ thông tin dù không có tên. Aggregate còn có khả năng bị **suy luận qua truy vấn chênh lệch**, nhóm quá nhỏ hoặc kết hợp nguồn khác.

Biện pháp cân nhắc tùy mục đích và threat model:

- Giới hạn query theo tenant, nhóm và quyền.
- Chỉ công bố nhóm đủ lớn khi cần.
- Làm tròn, bucket hóa hoặc giảm độ chi tiết.
- Chặn hoặc kiểm soát truy vấn có thể suy luận cá nhân.
- Dùng kỹ thuật privacy-preserving phù hợp nếu yêu cầu nghiên cứu/thống kê; đừng gắn nhãn “anonymous” chỉ vì đã bỏ tên.

### 10.4. ETL không tự có quyền export toàn bộ

ETL/backfill thường dùng credential rộng và chạy theo lịch. Cần giới hạn **nguồn, bảng, cột, tenant, vùng dữ liệu, đích và thời gian**. Một pipeline analytics không cần truy cập password hash hoặc refresh token, dù bảng nguồn chứa chúng.

Lưu ý loại **materialized view, staging table, export file, checkpoint và backup** phát sinh trong ETL; chúng cũng cần quyền và retention.

## 11. Pseudonymization, anonymization, masking và encryption

Đây là các biện pháp khác nhau, không nên dùng lẫn từ để tuyên bố dữ liệu không còn nhạy cảm.

| Biện pháp | Mục tiêu | Giới hạn |
|---|---|---|
| **Field omission** | Không gửi field không cần | Thường là bước minimization trực tiếp, hiệu quả |
| **Masking/truncation** | Chỉ lộ một phần như bốn chữ số cuối | Có thể vẫn định danh hoặc cho phép suy luận |
| **Tokenization** | Thay dữ liệu bằng token/reference | Ai có vault/mapping vẫn có thể liên kết/khôi phục |
| **Pseudonymization** | Giảm khả năng liên kết trực tiếp với danh tính | Thường vẫn có thể tái nhận diện với khóa/mapping/dữ liệu bổ sung |
| **Aggregation** | Chia sẻ thống kê thay record | Nhóm nhỏ/differencing có thể rò dữ liệu |
| **Anonymization** | Làm dữ liệu không còn quy về cá nhân theo tiêu chí đánh giá phù hợp | Khó chứng minh, cần xét nguồn liên kết và bối cảnh |
| **Encryption** | Bảo vệ dữ liệu khỏi bên không có khóa | Bên nhận có quyền giải mã vẫn nhìn thấy nội dung |
| **Hashing** | Tạo đại diện một chiều trong mô hình nhất định | Email/số điện thoại có không gian nhỏ dễ bị dò hoặc nối, hash ổn định còn tạo tracking ID |

### 11.1. Hash email không mặc định thành dữ liệu ẩn danh

Nếu đối tác nhận `SHA256(email)` và có danh sách email khả dĩ, họ có thể tự băm để đối chiếu. Hash ổn định còn cho phép liên kết nhiều sự kiện về cùng người. Vì vậy **chỉ hash không chứng minh anonymization**, nhất là với dữ liệu nhận dạng có miền giá trị đoán được.

Nếu cần liên kết trong một phạm vi cụ thể, cân nhắc pseudonym có **khóa tách biệt, rotation và mục đích giới hạn**, nhưng vẫn cần quản lý khóa, quyền và retention.

### 11.2. Encryption không sửa việc gửi sai field

Một provider cần email để gửi thông báo; gửi toàn bộ hồ sơ khách hàng qua TLS chỉ làm payload được bảo vệ **trên đường truyền**, chứ không biến dữ liệu dư thừa thành cần thiết. Cần giảm field trước, rồi bảo vệ kênh và nơi lưu.

### 11.3. Cách chọn theo purpose

~~~text
Nếu mục đích chỉ cần biết "đã có giao dịch?"
  -> cân nhắc trạng thái/bộ đếm.

Nếu mục đích cần biết "giao dịch nào?"
  -> cân nhắc reference có scope, không phải toàn bản ghi.

Nếu mục đích cần liên hệ người nhận?
  -> chỉ trường liên lạc hợp lệ, không thêm hồ sơ khác.

Nếu mục đích cần nghiên cứu xu hướng?
  -> xem aggregate và mức bảo vệ chống suy luận.

Nếu mục đích cần đồng bộ record đầy đủ?
  -> rà soát từng trường, quyền export, retention, account và môi trường đích.
~~~

## 12. Tối thiểu hóa dữ liệu theo vòng đời: không chỉ tại thời điểm gửi

Một integration có thể gửi đúng ba field nhưng vẫn tạo **mười bản sao**: payload trong outbox, retry queue, DLQ, log, APM trace, hỗ trợ kỹ thuật, object storage, backup, hệ thống provider và warehouse. Cần quản lý **số bản sao, quyền đọc và thời hạn sống** tương ứng.

### 12.1. Tập trung vào toàn bộ data lifecycle

~~~mermaid
flowchart TD
    A["Data source có owner/tenant"] --> B["Chọn field theo purpose"]
    B --> C["Outbound request / event"]
    C --> D["Provider nhận dữ liệu"]
    C --> E["Retry/outbox/DLQ"]
    C --> F["Log/trace/metrics"]
    D --> G["Provider storage / subprocessors"]
    E --> H["TTL + replay/quarantine policy"]
    F --> I["Redaction + retention"]
    G --> J["Retention/deletion theo contract"]
    H --> K["Expiry / secure disposal"]
    I --> K
    J --> K
~~~

Từng nhánh trong sơ đồ cần được trả lời: **có thật cần lưu dữ liệu không?** Nếu cần, **ai có quyền đọc, trong bao lâu, bằng chứng xóa hoặc hết hạn là gì?**

### 12.2. Ma trận retention

| Nơi lưu | Nội dung ưu tiên | Nguy cơ dư thừa | Quy tắc cần thiết kế |
|---|---|---|---|
| Outbox | Event ID, scope, payload tối thiểu hoặc reference | Lưu PII quá hạn và nhiều bản duplicate | TTL theo yêu cầu delivery/replay, access control |
| Retry queue | Metadata đủ để retry, hạn và idempotency | Body đầy đủ tồn tại lâu khi provider lỗi | Giới hạn retries/backoff, expiry, encrypt nếu phù hợp |
| Dead-letter queue | Nguyên nhân lỗi và reference/quarantine | Hàng lỗi có thể chứa PII vô hạn | Quyền truy cập riêng, TTL, quy trình điều tra |
| App logs | Event ID, status, latency, mã lỗi | Log body/header/credential | Structured logging, redaction, retention |
| Tracing/APM | Thời gian, span và mã kết quả | URL/query/baggage có dữ liệu người dùng | Giới hạn tag/attribute, sampling và masking |
| Local cache | Data subset cần cho quá trình | Cache stale, dùng chung qua tenant | Key scope, TTL và quyền đọc/ghi |
| Export file | Report theo action/tenant | File copy không có thời hạn | Object owner, TTL, quyền download, lifecycle |
| Backup | Khôi phục nghiệp vụ | Dữ liệu đã xóa vẫn còn trong snapshot | Retention/restore policy, access control |
| Provider storage | Dữ liệu đã chuyển ra ngoài | Không còn quyền chủ động xóa từng bản sao | Điều khoản xử lý dữ liệu, delete/retention contract và kiểm chứng phù hợp |

Không thể bảo đảm “xóa tức thời khỏi mọi backup và downstream” chỉ bằng cách xóa bản ghi nguồn. Hệ thống phải có **contract retention và erasure thực tế**, được đánh giá theo công nghệ, thỏa thuận và các nghĩa vụ áp dụng.

### 12.3. Tắt integration có nghĩa gì?

Khi tenant ngắt một connector:

1. Ngừng tạo event mới và chặn outbound jobs không còn quyền.
2. Thu hồi credential/token, webhook secret hoặc scope cần thiết.
3. Quyết định xử lý job đang chờ, retry và DLQ theo hợp đồng.
4. Không cho operator replay vô tình gửi dữ liệu sau khi bị disable.
5. Quản lý bản sao đã truyền cho provider theo retention/deletion agreement.
6. Ghi audit về ai tắt, các quyền bị thu hồi và trạng thái xử lý.

**Không xóa đơn giản queue rồi coi như đã thu hồi dữ liệu đã gửi.** Những bản copy ở phía đối tác có thể cần quy trình riêng và không nhất thiết nằm dưới quyền kỹ thuật của ứng dụng gốc.

## 13. Đồng bộ toàn bộ hay theo sự kiện và delta?

Một integration ban đầu có thể cần **initial import**; sau đó không cần gửi lại toàn bộ database mỗi giờ. Có thể giảm chia sẻ bằng **delta sync** hoặc event có scope.

### 13.1. So sánh mô hình đồng bộ

| Cách tích hợp | Dữ liệu trao đổi | Lợi ích | Rủi ro/đánh đổi |
|---|---|---|---|
| Full snapshot định kỳ | Toàn bộ tập dữ liệu trong scope | Triển khai đơn giản, dễ rebuild khi đủ quyền | Truyền bản sao lớn, nhiều dữ liệu không đổi |
| Delta sync theo version/cursor | Record đã thay đổi | Ít dữ liệu và bandwidth hơn | Cursor, ordering, deletion và re-sync phức tạp |
| Event notification | ID/trạng thái event tối thiểu | Ít field, phản ứng nhanh | Consumer cần xử lý retry/replay |
| Scoped pull API | Đối tác yêu cầu dữ liệu đúng lúc | Data access có thể kiểm tra quyền/tính mới | Nhiều lời gọi, cần rate limit và token |
| Aggregate-only export | Tổng hợp theo mục đích | Giảm chi tiết cá nhân | Không phù hợp nếu đối tác cần từng record |
| Federated/query-in-place | Truy vấn có giới hạn thay vì copy toàn bộ | Có thể giảm bản sao bền vững | Governance, hiệu năng và bảo mật truy vấn phức tạp |

### 13.2. Delta không đồng nghĩa tự an toàn

Một cursor dùng chung giữa tenant A và B có thể làm lộ ID hoặc record chéo tenant. Delta response cần:

- Tenant scope và field projection được xác minh.
- Token/cursor được ràng buộc với principal, integration, filter và phiên bản theo hợp đồng.
- Thời hạn và quyền dùng cursor rõ.
- Delete/tombstone event không vô tình chứa dữ liệu nhạy cảm.
- Xử lý quyền thay đổi giữa lần đồng bộ trước và sau.
- Re-sync không tự rơi về full export không kiểm soát.

### 13.3. Initial sync là thao tác nhạy cảm

Initial sync thường có **blast radius lớn nhất** vì có thể xuất toàn bộ contact hoặc lịch sử transaction. Nên có scope, số lượng ước tính, approval khi rủi ro đòi hỏi, rate/quota và audit. Không giả định rằng một tenant admin có quyền bật integration thì **tự được quyền export mọi loại dữ liệu nhạy cảm**.

## 14. Purpose binding: vì sao quyền đọc không tự là quyền chia sẻ

Một nhân viên có thể xem hồ sơ khách hàng trong ứng dụng nhưng không có quyền chuyển danh sách khách sang đối tác marketing. Đây là sự khác biệt giữa:

- `customer:read` để phục vụ màn hình nội bộ.
- `customer:export_to_crm` để đồng bộ phục vụ bán hàng.
- `customer:send_to_marketing` cho mục đích truyền thông.
- `customer:share_with_vendor` theo đối tác và contract.

**Quyền chia sẻ dữ liệu ra ngoài là một hành động riêng** trong nhiều mô hình. Nó có thể cần xác minh data owner, tenant policy, classification, sự đồng ý/cơ sở xử lý phù hợp hoặc approval; những điều kiện này **không thể suy ra chỉ từ việc có quyền xem**.

### 14.1. Mô hình policy có purpose

~~~text
ALLOW export_contact_to_crm(actor, contact, integration) nếu:
  actor và tenant context được xác thực;
  contact thuộc tenant hoặc grant được phép;
  actor được cấp action export-to-crm;
  integration có owner/recipient/account đúng tenant;
  integration đang active và scope được chấp thuận;
  purpose và field projection đã được review;
  những điều kiện về preference/consent/contract áp dụng đều thỏa;
  resource/field classification không cấm chuyển.

Không xác minh được điều kiện bắt buộc -> không gửi.
~~~

Đây là **policy minh họa**. Không mặc định mọi doanh nghiệp hoặc mọi khu vực pháp lý đều yêu cầu cùng một loại consent; vấn đề pháp lý, hợp đồng và cơ sở xử lý phải được đội có trách nhiệm xác nhận theo bối cảnh. Về mặt kỹ thuật, cần **khả năng biểu diễn và thực thi** quyết định đã xác định.

### 14.2. Approval và separation of duties khi nào có ý nghĩa?

Với export dữ liệu hàng loạt nhạy cảm, một số hệ thống có thể yêu cầu phê duyệt từ data owner hoặc security reviewer. Không phải mọi webhook đơn giản cần quy trình hai người.

Cân nhắc theo:

- Mức nhạy cảm dữ liệu và số record.
- Người nhận mới hay nhà cung cấp đã được thẩm định.
- Có chuyển dữ liệu sang region/processor mới không.
- Khả năng đảo ngược khi dữ liệu đã ra ngoài.
- Quyền caller, tập tài nguyên và tần suất.

Approval chỉ hữu ích khi **được kiểm tra lại ở điểm thực thi**, ràng buộc với scope/version và không thể bị giả bằng `approved=true` trong payload.

## 15. Rủi ro bên thứ ba: contract không đủ nếu không vận hành được

Data minimization giảm dữ liệu trao cho partner nhưng không loại bỏ rủi ro đối tác bị xâm nhập, sử dụng sai, xử lý chậm xóa hoặc mở rộng subprocessor.

### 15.1. Những câu hỏi trước khi kết nối

| Nhóm | Câu hỏi |
|---|---|
| **Purpose** | Bên nhận làm gì với từng field? Có quyền tái sử dụng cho mục đích khác không? |
| **Scope** | Gửi qua account của tenant nào, data subject nào, vùng địa lý nào? |
| **Access** | Ai bên nhận có thể truy cập; API token quyền tới đâu? |
| **Storage** | Dữ liệu có lưu bền vững, backup, subprocessor hoặc log không? |
| **Retention** | Khi nào xóa/giảm chi tiết; có hỗ trợ yêu cầu xóa hoặc dừng xử lý theo contract? |
| **Incidents** | Kênh liên hệ và nghĩa vụ thông báo/xử lý sự cố theo thỏa thuận? |
| **Security** | Kết nối, xác thực, secret rotation, rate limit, audit, môi trường test? |
| **Lifecycle** | Khi connector disable hoặc tenant rời hệ thống, các bản copy được xử lý thế nào? |
| **Change** | Khi provider thêm field cần thiết, scope hoặc subprocessor, ai phê duyệt thay đổi? |

Không chỉ dựa vào biểu tượng “secure” của nhà cung cấp. Cần **tính phù hợp với purpose và dữ liệu gửi thực tế**; việc thẩm định đầy đủ có thể do bộ phận pháp lý, privacy, procurement và security phối hợp tùy tổ chức.

### 15.2. Đừng lẫn hợp đồng với enforcement

Một thỏa thuận “provider chỉ dùng dữ liệu để gửi email” không tự ngăn app vô tình đưa `payment_token` vào payload. Ngược lại, mapper allowlist không thay thế review retention hoặc quyền bên nhận.

**Lớp bảo vệ bổ sung:**

- Contract mục đích/field/retention rõ.
- Schema projection ở code.
- Quyền API/credential giới hạn.
- Địa chỉ account/destination có thẩm quyền.
- Network egress giới hạn khi phù hợp.
- Test outbound payload và audit.
- Quy trình dừng, thu hồi và xử lý sự cố.

## 16. Logging, tracing và error handling: kênh chia sẻ không chủ ý

Các thư viện HTTP hoặc SDK thường có chế độ debug ghi **request body, response body và headers**. Dữ liệu đã được minimization trước khi gọi provider vẫn có thể bị nhân bản vào logging ở môi trường vận hành.

### 16.1. Anti-pattern

~~~python
# KHÔNG AN TOÀN: ghi nguyên payload và response.
logger.info("sync request=%s", payload)
response = http_client.post(url, json=payload, headers=headers)
logger.error("sync failed: %s", response.text)
~~~

Response của partner có thể phản hồi PII, token hoặc raw record; log nguyên response cũng có nguy cơ dù application không tự xuất thêm field.

### 16.2. Structured logs ít thông tin hơn

~~~python
logger.info(
    "integration_delivery_result",
    extra={
        "integration_type": "crm",
        "operation": "upsert_contact",
        "schema_version": 1,
        "request_id": safe_correlation_id,
        "status_class": "2xx",
        "duration_ms": duration_ms,
        "attempt": attempt,
    },
)
~~~

`safe_correlation_id` ở đây là một ID được thiết kế để không chứa secret; không chỉ đặt tên biến là “safe”. Nếu tenant ID cần để điều tra, phải cân nhắc phân quyền log và hạn giữ. Hạn chế dùng **tên khách hàng, email, access token, URL có query nhạy cảm** làm label của metrics.

### 16.3. Chẩn đoán lỗi khi không có raw payload

Có thể dùng:

- Mã lỗi có cấu trúc, field path đã làm sạch và schema version.
- Hash/fingerprint nội bộ được tính an toàn cho việc đối chiếu, không làm lộ giá trị.
- Event ID, job ID và metadata không nhạy cảm.
- Quarantine có quyền và TTL riêng cho các tình huống thật sự cần điều tra payload.

Không hứa rằng mọi kiểu hash “không thể suy ngược”; với dữ liệu miền nhỏ như email/phone, hash thông thường vẫn có rủi ro nối và dò. **Giảm lưu payload** thường tốt hơn việc lưu rồi hy vọng redaction hoàn toàn.

### 16.4. Error response có thể là exfiltration

Một integration có thể trả lỗi:

~~~text
400 Invalid customer:
  email=..., internal_account_status=..., payment_reference=...
~~~

Nếu API chuyển nguyên lỗi provider cho client khác tenant, nội dung lỗi trở thành một đường rò. Cần **error translation** theo contract, không trả stack trace/response body chứa dữ liệu hoặc credential không cần.

## 17. Isolation và môi trường: tránh dữ liệu production chảy vào test

Một rủi ro phổ biến trong integration là dùng production payload cho sandbox/staging để “thử nhanh”, dù môi trường test có ít kiểm soát hơn.

### 17.1. Phân tách tối thiểu

- Credential dev/staging/prod và provider accounts riêng khi khả thi.
- Không mặc định copy dữ liệu production sang test hoặc nhà cung cấp sandbox.
- Dùng dữ liệu giả lập hoặc đã biến đổi phù hợp với mục đích kiểm thử.
- Giới hạn các endpoint outbound/ingress và network egress theo môi trường.
- Không dùng token production trên developer laptop hoặc script debug.
- Có policy rõ nếu cần kiểm thử bằng dữ liệu gần thực tế; bao gồm phê duyệt, access và retention.

### 17.2. Tenant boundary ở môi trường tích hợp

Nếu nhiều tenant dùng chung một connector worker, cần xác minh **routing tài khoản và credential theo tenant** trước khi gửi. Một worker bị lỗi cache `current_provider_account` từ request tenant A sang B có thể gửi payload B tới account A, dù field projection đã được giảm tối đa.

### 17.3. Bản sao test cũng có vòng đời

Tệp JSON xuất để debug, bản ghi test trong provider account, artifact CI, ảnh chụp màn hình hoặc ticket hỗ trợ đều có thể giữ dữ liệu lâu hơn dự kiến. Cần inventory, quyền và cơ chế dọn dẹp phù hợp; **không cho staging trở thành data warehouse không kiểm soát**.

## 18. Kịch bản xuyên suốt: đồng bộ khách hàng từ SaaS sang CRM

### 18.1. Bối cảnh

Một SaaS quản lý bán hàng có hai tenant **Aster** và **Boreal**. Aster sử dụng CRM của bên thứ ba để theo dõi lead doanh nghiệp; Boreal chỉ dùng module báo cáo nội bộ. Entity `Customer` của SaaS chứa:

~~~text
Customer {
  id
  tenant_id
  display_name
  business_email
  business_phone
  billing_address
  shipping_address
  credit_limit
  payment_token_reference
  churn_risk_score
  internal_sales_notes
  marketing_preference
  last_login_ip
  classification
  version
}
~~~

CRM của Aster chỉ cần: tên liên hệ, business email và một external reference ổn định **trong account Aster**.

### 18.2. Thiết kế sai ban đầu

~~~python
def sync_customer_bad(request, customer_id):
    customer = database.get_customer(customer_id)
    destination = request.json["crm_url"]
    http.post(destination, json=customer.__dict__)
    logger.info("sent customer=%s", customer.__dict__)
~~~

Lỗi tiềm ẩn:

1. Không có xác thực và quyền `customer:export_to_crm` được thể hiện.
2. Truy vấn theo ID không ràng buộc tenant.
3. URL nhận do client kiểm soát, có nguy cơ gửi dữ liệu sai đích/SSRF.
4. Gửi **toàn bộ object**, bao gồm payment reference/risk/notes.
5. Không phân biệt account provider của Aster và Boreal.
6. Log toàn bộ payload, thêm bản copy dữ liệu.
7. Không có schema version, kiểm soát field mới và vòng đời.
8. Không có idempotency, retention, revocation hoặc audit theo purpose.

### 18.3. Thiết kế mục tiêu

| Thành phần | Quyết định |
|---|---|
| **Integration registry** | Chỉ Aster có CRM connector active với account/provider được xác minh |
| **Authorization** | Kiểm tra caller, tenant Aster, resource owner và action `customer:export_to_crm` |
| **Data source** | Scoped query theo tenant/resource, không lấy raw object ngoài quyền |
| **Projection** | `CrmContactV1` chỉ có external ref, tên và business email cho phép |
| **Credential** | Scope chỉ upsert contact cho account tương ứng; rotate/revoke |
| **Destination** | Không dùng URL tùy ý từ request; connector quản lý endpoint/egress |
| **Queue** | Lưu job/ref/metadata tối thiểu, TTL và idempotency; bảo vệ DLQ |
| **Logs** | Job ID, kết quả, latency; không log raw PII/secret |
| **Lifecycle** | Disable/revoke, xử lý jobs đang chờ, provider retention theo contract |
| **Tests** | Aster sync đúng, Boreal không được export; không chứa field cấm ở bất cứ điểm nào |

### 18.4. Chuỗi xử lý đề xuất

~~~mermaid
sequenceDiagram
    participant U as Aster user
    participant API as SaaS API
    participant P as Policy + registry
    participant DB as Tenant data store
    participant Q as Outbox / queue
    participant W as Connector worker
    participant C as CRM provider
    U->>API: Sync customer contact
    API->>P: Verify actor, tenant, purpose, recipient
    P-->>API: Authorized config, allowed projection
    API->>DB: Read customer scoped to Aster
    DB-->>API: Source data
    API->>API: Map CrmContactV1
    API->>Q: Job intent/ref, scoped recipient and version
    Q-->>W: Authorized job ID
    W->>P: Recheck config and job authority per contract
    W->>C: Send minimal contact fields
    C-->>W: Provider result
    W->>Q: Update status/idempotency, audit
~~~

**Giới hạn:** sơ đồ không thể thay cho việc chọn consistency contract cho job. Nếu API lưu payload snapshot trong outbox, payload cũng phải được tối thiểu hóa và bảo vệ; nếu chỉ lưu ref, worker cần kiểm tra phiên bản/resource scope và chính sách khi fetch. Cả hai mẫu đều có trade-off.

### 18.5. Data contract cụ thể cho `CrmContactV1`

~~~json
{
  "external_ref": "a-account:contact-438",
  "display_name": "Example Contact",
  "business_email": "contact@example.test"
}
~~~

Không đưa `tenant_id` gốc hoặc internal user ID nếu account provider đã bảo đảm phân vùng và reference riêng là đủ. Nếu external ref cần tồn tại ổn định, phải đánh giá nguy cơ dùng nó để liên kết người qua tenant hoặc qua nhiều partner.

### 18.6. Khi provider yêu cầu thêm số điện thoại

Không tự sửa `Customer.to_dict()` để gửi toàn bộ. Nhóm cần:

1. Xác minh purpose mới và field có thật sự cần.
2. Kiểm tra policy, tenant preference và classification.
3. Xác nhận format, retention và nơi nhận.
4. Cập nhật schema/DTO/version và test outbound payload.
5. Review những đường tương thích: retries, API cũ, cache, ETL.
6. Có bằng chứng release rằng field được bổ sung **có giới hạn**, không rò các field khác.

## 19. Security invariants cho data minimization trong integration

Mỗi invariant dưới đây là yêu cầu có thể dùng để thiết kế test, **không phải khẳng định đã đạt**:

| ID | Bất biến | Bằng chứng chấp nhận |
|---|---|---|
| MS-01 | Mọi integration có purpose và data owner được xác định | Data-flow inventory và review |
| MS-02 | Payload outbound chỉ chứa field được allowlist theo schema/purpose | Exact-key/schema contract test |
| MS-03 | Field mới trong domain model không tự chảy ra provider | Regression test khi thêm field nhạy cảm |
| MS-04 | Quyền đọc nội bộ không tự cấp quyền export/share | Action/resource authorization tests |
| MS-05 | Tenant/resource/account đích được xác minh từ nguồn có thẩm quyền | Cross-tenant routing/recipient tests |
| MS-06 | Caller không tự quyết định destination không kiểm soát | SSRF/redirect/config authorization tests |
| MS-07 | Secret/token/credential không nằm trong payload, URL hoặc log không được phép | Redaction/secret-scanning và trace tests |
| MS-08 | Scope của provider credential chỉ đủ cho mục đích | Effective provider/IAM permissions |
| MS-09 | Event webhook chỉ gửi dữ liệu cần thiết; inbound event có nguồn/authority phù hợp | Payload and signature/replay tests |
| MS-10 | Queue, outbox, DLQ, cache và backup có quyền/TTL tương xứng | Config, retention và access tests |
| MS-11 | Disable/revoke connector chặn gửi tiếp ngoài policy | Pending job/retry/replay tests |
| MS-12 | Analytics/search/export không phát lộ record hoặc metadata ngoài purpose | Field/aggregate/tenant tests |
| MS-13 | Pseudonym/aggregate không mặc nhiên được xem là anonymous | Privacy threat review và re-identification assessment phù hợp |
| MS-14 | Khả năng retry/idempotency không nhân bản dữ liệu hoặc tác động ngoài contract | Duplicate/event/order tests |
| MS-15 | Policy/registry/credential lỗi không làm fallback sang scope/account rộng hơn | Fault injection và no-send assertions |
| MS-16 | Production data không tự sao chép sang staging hoặc provider sandbox | Environment separation tests |
| MS-17 | API/schema/provider changes không mở rộng field/mục đích nếu chưa review | CI gate, version/compatibility tests |
| MS-18 | Các dữ liệu đã gửi có vòng đời retention/deletion được mô tả và vận hành | Lifecycle evidence và provider contract |
| MS-19 | Error, audit và telemetry đủ điều tra nhưng không nhân bản PII không cần | Logging/response/DLQ review |
| MS-20 | Workload/ETL/control-plane chỉ có quyền theo nhiệm vụ, giới hạn blast radius | IAM, service identity và data permission checks |

**Một integration thành công về mặt chức năng chưa chứng minh MS-01..MS-20 đạt.** Phải quan sát payload thực, các bản sao, effective permission và hành vi khi lỗi.

## 20. Ma trận kiểm thử dữ liệu chia sẻ ra ngoài

### 20.1. Schema, purpose và field minimization

| Test | Kịch bản | Kỳ vọng |
|---|---|---|
| T01 | Gửi delivery notice cho đúng người trong tenant A | Payload đúng field, không có dữ liệu nội bộ thừa |
| T02 | Bổ sung `risk_score` vào entity nguồn | Payload đối tác không tự xuất field mới |
| T03 | Lồng `internal_notes` trong metadata map | Mapper không đưa nested field dư |
| T04 | Provider yêu cầu field ngoài contract | Connector không nới schema tự động |
| T05 | Email notification chỉ cần status | Không xuất đầy đủ shipping/payment information |
| T06 | API chỉ gửi masked phone theo purpose | Không có số nguyên vẹn trong payload/log |
| T07 | Analytics chỉ cần latency/bucket | Không ghi full query, email, raw result |
| T08 | Aggregate nhóm quá nhỏ | Chính sách disclosure/suppression phù hợp được áp |
| T09 | Dùng hash email ổn định cho nhiều provider | Privacy review phát hiện khả năng liên kết |
| T10 | Tên customer chứa nội dung bất thường | Không bị log/reflect ngoài contract khi lỗi |

### 20.2. Quyền và ranh giới tenant/recipient

| Test | Kịch bản | Kỳ vọng |
|---|---|---|
| T11 | User tenant B thử sync customer A | Không gửi/contact data của A |
| T12 | User có quyền `customer:read` nhưng không `export_to_crm` | Không tạo outbound job |
| T13 | Client sửa `tenant_id` hoặc `integration_id` sang B | Không dùng credential/account của B |
| T14 | Worker xử lý liên tiếp A rồi B | Không giữ destination/account của A cho B |
| T15 | User A chỉ có grant xem một record B | Không export hàng loạt B ngoài grant |
| T16 | Provider URL bị sửa sang domain tùy ý | Bị chặn theo destination/egress policy |
| T17 | Destination redirect sang nội bộ | Không SSRF/exfiltrate qua redirect không được phép |
| T18 | Cấu hình custom webhook do user thiếu quyền thay đổi | Không mở rộng người nhận |
| T19 | Provider token có quyền quá rộng so với action | Security config/effective permission test phát hiện |
| T20 | Integration bị disable sau khi job đã tạo | Job xử lý theo revocation contract, không gửi trái quyền |

### 20.3. Queue, webhook, storage và logging

| Test | Kịch bản | Kỳ vọng |
|---|---|---|
| T21 | Webhook outbound được retry ba lần | Không nhân business side effect ngoài idempotency contract |
| T22 | Event inbound có chữ ký sai | Không apply update |
| T23 | Event inbound ký hợp lệ nhưng resource thuộc tenant khác | Không thao tác sai tenant |
| T24 | Inbound event phát lại quá thời hạn/chưa được phép | Không replay side effect |
| T25 | DLQ giữ payload hết TTL | Có chính sách expire/quarantine đúng |
| T26 | Logging HTTP client ở DEBUG | Không ghi body/token/headers nhạy cảm |
| T27 | Provider trả lỗi kèm PII/credential | Response client/log được dịch và che theo contract |
| T28 | Outbox chứa raw `CustomerEntity` | Test phát hiện dữ liệu dư và chặn release |
| T29 | Export file hoặc cache bị shared giữa tenant | Không lộ kết quả ngoài account/permission |
| T30 | Thay đổi policy sau khi payload nằm trong queue | Tính mới của quyền khi gửi theo contract |

### 20.4. Lifecycle, failure và deployment

| Test | Kịch bản | Kỳ vọng |
|---|---|---|
| T31 | Policy service timeout khi chuẩn bị outbound | Không fallback thành gửi mọi field |
| T32 | Integration registry không tìm được account | Không gửi tới account mặc định toàn hệ thống |
| T33 | Credential provider hết hạn | Không chuyển sang token admin chung |
| T34 | Provider down lâu, queue tích lũy PII | TTL/quota/backoff/DLQ theo thiết kế |
| T35 | Aster tắt connector rồi operator replay job cũ | Không gửi nếu contract đã chặn |
| T36 | Migrate schema và rollback connector | Không tái bật raw entity export |
| T37 | Bản sao production bị đưa vào staging connector | Kiểm soát môi trường phát hiện/chặn |
| T38 | Token/secret xuất hiện trong APM trace | Security test phát hiện và remediation |
| T39 | Re-sync sau lỗi mất cursor | Không thực hiện full export ngoài scope/approval |
| T40 | Tenant đóng tài khoản khi còn DLQ, backup, provider copy | Lifecycle vận hành theo retention/deletion contract |
| T41 | Provider thêm endpoint/subprocessor/field cần dùng | Change review trước khi mở rộng dữ liệu |
| T42 | Job gửi chậm sau khi resource đổi owner | Không xuất dữ liệu sai tenant hoặc quyền |

### 20.5. So sánh trạng thái, không chỉ kiểm HTTP status

~~~python
# Pseudocode kiểm thử, không phải kết quả chạy.
request = sync_contact_as("authorized_A_user", contact_id="contact_A1")
assert request.status == 202

outbound = capture_outbound_requests_for_test_provider()
assert len(outbound) == 1
assert set(outbound[0].json) == {
    "external_ref", "display_name", "business_email"
}
assert "payment_token_reference" not in outbound[0].json
assert "churn_risk_score" not in outbound[0].json
assert "internal_sales_notes" not in outbound[0].json

denied = sync_contact_as("user_B", contact_id="contact_A1")
assert denied.status in (403, 404)
assert no_new_outbound_job_or_provider_request()
assert no_sensitive_payload_in_logs_traces_or_dead_letters()
~~~

Thực tế cần capture các **request đã retry, queue body, webhook, log và destination account**. Không thể kết luận an toàn chỉ bằng cách test DTO trong unit test mà không kiểm **đường vận hành thực**. Những test gửi dữ liệu ra ngoài chỉ thực hiện trên provider sandbox/endpoint được phép với **dữ liệu giả lập**.

## 21. Bài tập thực hành: giảm dữ liệu khi đồng bộ hóa đối tác

Một nền tảng SaaS có tenant **Orchid** và **Maple**, quản lý khách hàng và đơn hàng. Orchid bật integration đến CRM và email provider, còn Maple chỉ bật analytics.

**Tình trạng ban đầu:**

1. API `syncCustomer` gọi `customer.to_dict()`, gửi nguyên object đến CRM.
2. CRM credential do worker dùng có quyền đọc/xóa mọi contact của account.
3. User có `customer:read` được phép bấm “Sync to CRM”.
4. Destination URL lấy từ request body, không có registry hoặc SSRF policy.
5. Event `order.updated` chứa customer email, phone, full address, payment token reference, nội dung đơn và internal notes.
6. Toàn event được lưu ở Kafka topic dùng chung, ba consumer không cần email vẫn đọc được.
7. Provider HTTP SDK bật debug logging cả body và header.
8. Analytics export user email, query text và raw result, dù dashboard chỉ cần số search theo ngày.
9. Khi Orchid tắt integration, queue tiếp tục retry những event đã lưu.
10. Support có thể export toàn bộ DLQ mà không cần ticket hoặc audit.

### 21.1. Nhiệm vụ

1. Vẽ **trust-boundary/data-flow diagram** cho client, API, data source, mapper, connector, queue, provider, analytics, logging và support.
2. Tìm **ít nhất tám dữ liệu hoặc đường chia sẻ không cần thiết/trái quyền**.
3. Đề xuất **field-level contract** cho CRM upsert, delivery email và search analytics.
4. Tách quyền `customer:read` với `customer:export_to_crm` và xác định owner của integration.
5. Thiết kế credential, destination account, outbound egress, queue retention và disable/revoke flow.
6. Viết **tám negative tests**, hai test lỗi phụ thuộc và một test schema evolution.
7. Đề xuất bằng chứng triển khai: payload thực, IAM, event topic, DLQ, logging và retention.

### 21.2. Gợi ý lời giải

**Vấn đề:** raw entity export; token provider có quyền rộng; dùng quyền read thành export; URL do client tự khai gây sai destination/SSRF; event chứa PII và payment metadata quá mức; consumer không cần dữ liệu vẫn nhận event; SDK log raw payload; analytics dư query/email; retry sau disable; DLQ export không kiểm soát.

**Contract gợi ý:**

| Integration | Purpose | Field được cân nhắc | Field không cần trong mục đích này |
|---|---|---|---|
| CRM contact upsert | Đồng bộ contact kinh doanh | External ref trong account Orchid, display name, business email | Payment token, risk, internal notes, password, full order |
| Delivery email | Thông báo trạng thái giao hàng | Email người nhận được phép, mã đơn hiển thị, trạng thái | Credit limit, full payment data, sales notes |
| Search analytics | Đếm và đo độ trễ tìm kiếm | Loại event, ngày/bucket, thời gian, nhóm số kết quả | Raw search text, email, token, toàn kết quả |

**Kiểm soát:** outbound mapper tách theo purpose/version; quyền export action-specific; registry kiểm soát tenant → provider account; credential upsert-only; outbound network policy; event tối thiểu hoặc reference + scoped pull; tách consumer access theo topic; logging redacted; queue/DLQ có TTL; disable integration ngăn retry theo policy; support access theo ticket/scope/audit.

**Test đề xuất:** user Maple không sync contact Orchid; reader Orchid không export khi thiếu scope; raw `payment_token_reference` không có trong CRM payload; event consumer email không nhận full notes; provider URL không thể đổi sang địa chỉ nội bộ; logs/trace không chứa token hoặc email nếu không cần; DLQ export thiếu quyền bị từ chối; disable rồi replay job không tiếp tục gửi; registry timeout không fallback sang global account; provider token hết hạn không dùng admin key; thêm field `customer_health_score` vào model không làm thay payload outbound.

### 21.3. Đánh giá thiết kế sau cải tiến

Không chỉ đếm số field giảm. Hãy yêu cầu nhóm giải thích:

- Tại sao **mỗi field** còn lại cần cho purpose?
- Bên nhận có quyền dùng lại hoặc chuyển tiếp dữ liệu không?
- Chuyện gì xảy ra khi **tenant hoặc quyền bị thu hồi**?
- Bản sao nào vẫn tồn tại và bao lâu?
- Một service/credential bị chiếm có thể xuất nhiều hơn scope đã cấp không?
- Khi provider yêu cầu thêm field, ai phê duyệt và test gì phải cập nhật?

Một lời giải tốt cần chứng minh **mức chia sẻ thật đã giảm**, không chỉ có một DTO đẹp mà một đường legacy vẫn gửi toàn bộ entity.

## 22. Quy trình review kiến trúc và phát hành integration

### 22.1. Trước khi viết code

1. **Mô tả mục đích** của integration bằng một hành động/nhu cầu có thể kiểm chứng.
2. Liệt kê tài sản, dữ liệu, classification, tenant và người nhận.
3. Vẽ luồng có cả queue, log, analytics, backup và support.
4. Liệt kê field bắt buộc, có thể thay thế bằng aggregate/reference/nhóm giá trị hay không.
5. Xác định quyền **export/share**, điều kiện preference/consent/contract nếu áp dụng.
6. Chọn outbound schema/DTO và version độc lập với domain entity.
7. Chọn account/credential/destination IAM, quyền network/egress phù hợp.
8. Định nghĩa retries, duplicate handling, TTL, disable, revoke và retention.
9. Đưa failure mode và security invariants vào ADR/design review.

### 22.2. Trong pull request và CI/CD

| Gate | Điều cần xác minh |
|---|---|
| **Projection allowlist** | Tập key outbound đúng contract; nested object không chứa field mới |
| **Authorization** | Chỉ principal/workflow được cấp quyền export; resource/tenant scope chuẩn |
| **Destination** | Integration account/destination được kiểm soát, không lấy URL tùy ý |
| **Credential** | Không cần global admin scope, secret không log |
| **Schema/version** | Thêm field/consumer/provider là thay đổi có review và test |
| **Async pipeline** | Job/retry/DLQ có owner, TTL, revocation và idempotency |
| **Logging** | SDK, error translation, APM và metrics không chứa raw payload/secret |
| **Environment** | Staging/sandbox không nhận dữ liệu production trái policy |
| **Lifecycle** | Connector disable, tenant deletion và provider retention được kiểm thử |
| **Rollback** | Không trở lại serializer raw entity hoặc endpoint legacy rộng hơn |

### 22.3. Sau khi deploy

- Theo dõi outbound event type, schema version, destination account, retry và lỗi; hạn chế tag nhạy cảm.
- Alert khi tần suất/khối lượng export tăng khác thường hoặc có endpoint lạ.
- Review thay đổi quyền provider, secret rotation và integration config.
- Kiểm tra định kỳ retention của queue/DLQ, export artifacts và log.
- Diễn tập dừng connector, thu hồi token và xử lý event đang chờ.
- Khi có sự cố, xác định dữ liệu **đã thực sự gửi, nhận và lưu** ở đâu; khoanh vùng và thu hồi quyền, không chỉ xóa payload khỏi source DB.

**Không hứa một kết quả pháp lý hoặc chứng nhận compliance chỉ từ các checklist kỹ thuật.** Mức đầy đủ của retention, consent, data transfer và trách nhiệm bên nhận phải được xác nhận theo chính sách/quan hệ thực tế.

## 23. Checklist cuối: data minimization trong integration

- [ ] Mọi integration có purpose, data owner, người nhận và phạm vi sử dụng rõ.
- [ ] Đã phân loại dữ liệu theo mức nhạy cảm và khả năng liên kết/nhận diện.
- [ ] Mỗi field outbound có lý do cần thiết; loại bỏ dữ liệu “để dành cho tương lai”.
- [ ] DTO/projection allowlist tách khỏi domain/ORM entity và có schema version.
- [ ] Field mới trong model nội bộ không được tự động xuất ra đối tác.
- [ ] Đã xem nested object, metadata, attachment, error payload và response provider.
- [ ] Quyền read nội bộ không được dùng thay quyền export/share tới bên thứ ba.
- [ ] Tenant, resource owner và integration account được xác minh từ nguồn đáng tin.
- [ ] Custom destination/URL có policy, chống SSRF và giới hạn egress phù hợp.
- [ ] Provider token, workload IAM và quyền broker/DB/storage tuân thủ least privilege.
- [ ] Không đưa credential, access token hoặc raw PII không cần vào queue/log/trace.
- [ ] Outbound webhook không gửi full entity nếu notification/reference đủ mục đích.
- [ ] Inbound webhook xác minh nguồn, schema, tenant mapping và chống replay.
- [ ] Event bus/consumer có phân quyền nhận dữ liệu theo nhiệm vụ; không publish dư PII.
- [ ] Full sync và initial export có scope/approval/quota; cân nhắc delta hoặc aggregate khi phù hợp.
- [ ] Analytics/dashboard chỉ nhận dữ liệu/độ chi tiết cần; đánh giá rủi ro suy luận.
- [ ] Hashing, masking, tokenization và encryption không bị coi là anonymization tự động.
- [ ] Retry, outbox, DLQ, cache, backup, export file và provider copies có lifecycle rõ.
- [ ] Disable/revoke connector có contract cho job đang chờ, secret và bản copy đã gửi.
- [ ] Không fallback sang global account, quyền admin hoặc payload rộng hơn khi dependency lỗi.
- [ ] Production/staging/test có credential và dữ liệu theo phạm vi đã phê duyệt.
- [ ] Test cross-tenant, không có quyền export, destination lạ, payload dư và log rò.
- [ ] Có test schema evolution, provider outage, replay, thu hồi và rollback.
- [ ] Kết quả test kiểm tra payload qua network, queue, DLQ, provider sandbox và audit.
- [ ] Đã ghi nhận effective permissions, retention contract, owner, build và rủi ro tồn dư.

**Kết luận:** **Data minimization trong integration** không chỉ là bỏ một vài trường trước khi gọi API. Đó là quyết định **dữ liệu nào thật sự cần rời ranh giới tin cậy, cho mục đích gì, tới đúng người nhận nào, dưới thẩm quyền nào và tồn tại trong bao lâu**. Hãy thiết kế purpose-specific projection, quyền export riêng, tenant/account routing đáng tin, credential tối thiểu và lifecycle cho mọi bản sao từ webhook đến log, queue và analytics. Khi các trường dữ liệu, đường truyền, quyền, thời hạn và hành vi lỗi đều được kiểm chứng, nguyên tắc **Minimized sharing** mới thực sự giảm blast radius và bảo vệ dữ liệu trước khi triển khai.
