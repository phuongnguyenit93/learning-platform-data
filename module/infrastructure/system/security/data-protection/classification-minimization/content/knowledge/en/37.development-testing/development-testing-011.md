# Developer guidance

Trong chương **Development và testing** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, **Developer guidance** là bộ hướng dẫn thực hành giúp lập trình viên biến các yêu cầu **phân loại và tối thiểu hóa dữ liệu** thành quyết định thiết kế, code, kiểm thử, triển khai và vận hành có thể kiểm chứng. Developer không chỉ cần biết trường nào là dữ liệu cá nhân; họ cần trả lời **vì sao phải thu thập, lưu ở đâu, ai có thể xem dạng nào, có đi sang logs/bản sao/test hay không, giữ trong bao lâu và điều gì xảy ra khi dữ liệu phải xóa hoặc sửa**.

Ví dụ một hệ thống giao hàng cần trạng thái đơn để hiển thị cho khách. Khi tạo endpoint GET trạng thái, giải pháp nhanh là trả cả ORM entity chứa mã đơn, người nhận, số điện thoại, địa chỉ, ghi chú, lịch sử thanh toán và token tham chiếu. Dù frontend ẩn những trường không cần, dữ liệu thừa đã tới client, đi vào cache và có thể bị ghi bởi gateway hoặc APM. Một developer làm đúng sẽ định nghĩa **data contract theo mục đích**, chọn các cột cần thiết từ truy vấn, sử dụng DTO allowlist và authorization theo record/tenant, rồi viết test xác minh **không xuất hiện trường raw**.

Phạm vi bám sát mô tả của module: thiết kế chính sách từ **kiểm kê, gắn nhãn nhạy cảm, xác định mục đích và phạm vi chia sẻ**, đến **masking, hạn chế thu thập, retention, xóa dữ liệu, log, bản sao, dữ liệu thử nghiệm** trong suốt vòng đời. Tài liệu cung cấp pattern kỹ thuật và ví dụ cho Java/Spring Boot, SQL, JSON Schema, YAML, CI/CD, event messaging và môi trường phát triển. Những schema, tên vai trò, retention references và cấu hình minh họa **không phải chính sách đã được phê duyệt** hoặc một thư viện production đầy đủ; đội dự án phải thay bằng nguồn có thẩm quyền, phù hợp framework/provider và test hành vi thực.

> **Nguyên tắc dành cho developer:** Mỗi field mới hoặc đường dữ liệu mới là một quyết định cần giải thích được: **có cần thiết, được phê duyệt, thuộc nhãn nào, dùng cho ai, trong bao lâu, qua những bản sao nào và được bảo vệ bởi control thực sự ở đâu?** Nếu thiếu thông tin hoặc chính sách, **đánh dấu Unknown và chuyển review**, không tự xem dữ liệu là Public.

## 1. Kết quả học tập

Sau khi học, bạn có thể:

1. Dịch yêu cầu business thành **data inventory, field-level data contracts, purpose/recipient scope** và kiểm soát thực thi.
2. Phân biệt **classification, privacy, security, purpose limitation, minimization, accuracy, retention, deletion và audit**.
3. Quyết định nên **không thu**, thu ít hơn, dẫn xuất, masked, tokenized hay cần raw theo đúng tác vụ.
4. Thiết kế **input/output DTO, database projection, row/field/tenant authorization** và tránh ORM entity exposure/mass assignment.
5. Dùng **trusted data labels**, source attributes, policy enforcement và deny-by-default khi metadata chưa rõ.
6. Tránh lộ secrets, PII, business-sensitive fields trong **HTTP logs, exceptions, traces, metrics, events, message headers và debug tooling**.
7. Thiết kế **test data strategy** với synthetic fixtures, de-identified datasets có review, môi trường dev/staging và hạn quyền.
8. Bảo vệ **local development, IDE, git, PR, CI/CD, artifacts, ephemeral environments và third-party tools**.
9. Thực hiện **retention-aware schema changes, deletion/correction propagation, backup/restore gates và copy inventory**.
10. Viết **unit, integration, contract, negative authorization, privacy regression và E2E tests**.
11. Tích hợp yêu cầu vào **definition of ready/done, code review, CI/CD và incident response**.
12. Biết khi nào cần **data owner, security/privacy, platform/IAM, legal/compliance hoặc vendor owner** quyết định thay vì tự suy đoán.

## 2. Vị trí của developer trong mô hình bảo vệ dữ liệu

Developer là người quyết định rất nhiều đường dữ liệu tại runtime: chọn fields trong SELECT, request DTO, response body, event payload, caching, exception text, library instrumentation và test fixtures. Tuy nhiên **developer không tự là data owner hoặc policy authority**.

| Trách nhiệm | Người phù hợp | Vai trò của developer |
|---|---|---|
| Mục đích xử lý và field need-to-know | Product/business/data owner | Hỏi và chuyển thành data contract |
| Classification, nhãn và nguồn dữ liệu | Data owner/steward | Tra registry, propagate và kiểm tra |
| Business rules/quality | Domain owner | Thiết kế validation, constraints, tests |
| AuthN/AuthZ architecture | Security/platform/domain owner | Implement verified context và checks |
| Cloud/IAM/SaaS entitlement | IAM/app owner | Dùng workload identity ít quyền, không tự cấp |
| Retention/deletion/hold schedule | Records/privacy/legal theo context | Trỏ tới approved rules và thực thi lifecycle |
| Test data usage | Data owner + security/privacy | Dùng synthetic, giảm copies |
| Code/schema/API review | Maintainers và approvers | Cung cấp diff, tests, rollback plan |
| Incident/data leak response | Incident commander và owners | Contain trong quyền, cung cấp safe evidence |

### 2.1. Không giải quyết policy gap bằng cách viết code mặc định

Nếu business request “lưu tất cả để dùng sau”, developer cần hỏi purpose và thời hạn; không tự đặt policy Public hoặc retention vô hạn. Nếu không có owner, ghi review blocker và đề xuất tối thiểu hóa an toàn.

### 2.2. Security control không chỉ nằm trong controller

Một API controller trả đúng DTO nhưng message producer phát full entity, logback dump request và warehouse job SELECT * vẫn lộ. Developer review cả luồng từ nguồn đến recipient/copy.

### 2.3. Privacy by design là công việc kỹ thuật

Nó không đồng nghĩa “đẩy cho legal xem cuối dự án”. Developer phải thiết kế data contract, test negative access và log minimization ngay trước khi sinh bản sao mới.

## 3. Năm câu hỏi trước khi viết một dòng code xử lý dữ liệu

1. **Dữ liệu gì?** Cụ thể là field nào, source nào, nhãn nào, có free text hoặc identifier kết hợp được không?
2. **Để làm gì?** Tác vụ hiện tại có cần raw value hay chỉ cần trạng thái/aggregate/derived signal?
3. **Ai nhận?** Người dùng, service, partner, AI model, logging backend, analytics, test team hay third-party SDK?
4. **Bản sao nào sẽ phát sinh?** DB, cache, event, DLQ, backup, browser, CI artifact, support ticket và log.
5. **Kết thúc như thế nào?** Access thu hồi, retention/hold, correction, deletion, restore và xác minh actual outcome.

### 3.1. Ví dụ trạng thái giao hàng

Yêu cầu “hiển thị đơn đến đâu” cần orderRef có quyền, status và estimatedDeliveryAt; không cần raw phone/address. Yêu cầu “nhân viên giao hàng liên lạc người nhận” có thể cần thông tin liên hệ trong đúng task scope, nhưng không cấp quyền export toàn bộ customer contacts.

### 3.2. Phạm vi dữ liệu thay đổi theo actor và purpose

Cùng database, support agent xem masked phone khi tra cứu case; delivery worker thấy dữ liệu cho nhiệm vụ đang hoạt động; BI analyst chỉ xem số liệu tổng hợp. Không tạo một “super DTO” rồi để frontend quyết định field nào hiển thị.

### 3.3. Không có thông tin phê duyệt là Unknown

Thiếu classification, lawful basis/contract condition khi áp dụng hoặc retention rule không có nghĩa developer được chọn mặc định rộng nhất. Dùng owner review và technical restrictions theo policy.

## 4. Những khái niệm developer phải phân biệt

| Khái niệm | Ý nghĩa thực hành | Sai lầm phổ biến |
|---|---|---|
| Classification | Nhãn mức nhạy cảm/tác động | Gán Public nếu chưa quét thấy PII |
| Minimization | Chỉ lấy/dùng/chia sẻ dữ liệu cần | Thu full object rồi mask UI |
| Purpose limitation | Dùng đúng mục đích được duyệt | Lấy data support cho training AI |
| Least privilege | Actor/workload có quyền tối thiểu | Service account có database admin |
| Data contract | Schema + semantics + audience + obligations | Chỉ mô tả type của JSON |
| Masking/redaction | Biểu diễn giảm hiển thị hoặc loại value | Coi masked là anonymous |
| Tokenization | Thay raw bằng token có quản lý | Cho rằng token không linkable |
| Pseudonymization | Giảm liên hệ trực tiếp, vẫn có thể liên kết | Đồng nhất với anonymization |
| Retention | Thời hạn/điều kiện giữ bản dữ liệu | Cứ high sensitivity = 30 ngày |
| Deletion | Disposition theo approval và evidence | DELETE source row = mọi bản biến mất |
| Legal hold | Ngoại lệ bảo toàn scoped | Hold tự cho phép mọi người đọc |
| Audit | Ghi bằng chứng quyết định/action | Dump full request payload |
| Data lineage | Dữ liệu tới từ/đi đâu | DAG đầy đủ = đã xóa hết |
| Data quality | Chính xác/đủ/đúng nghĩa | Hash match = business correct |

### 4.1. Privacy không đồng nhất với encryption

TLS, encryption at rest và KMS có thể giảm exposure, nhưng không làm việc thu thập raw contact ngoài purpose trở nên cần thiết. Mục tiêu đầu là **không có field thừa**.

### 4.2. Giảm thu thập khác giảm thời gian giữ

Dữ liệu không cần thì không thu. Dữ liệu cần nhưng chỉ cho task ngắn vẫn phải có approved lifecycle. Không lấy retention ngắn để biện minh việc tạo raw copy không có purpose.

### 4.3. Confidentiality, Integrity, Availability

API data protection không chỉ ngăn đọc. Một developer cần review ai có thể sửa payment status (I) và ai có thể xóa backup/key (A) bên cạnh ai có thể xem phone (C).

## 5. Data map nhỏ ở cấp feature

Trước khi tạo endpoint hoặc job, vẽ dòng dữ liệu theo scope của feature.

~~~mermaid
flowchart TD
    A["Business purpose and approved fields"] --> B["Source dataset / label registry"]
    B --> C["Server-side projection and authorization"]
    C --> D["Feature API or workflow"]
    D --> E["User/client or service"]
    D --> F["Cache/event/outbox/analytics"]
    E --> G["Controlled downstream copies"]
    F --> G
    H["Retention + deletion + holds"] --> B
    H --> F
    H --> G
    I["Safe diagnostics and audit"] -. "metadata only" .-> D
    J["CI/test-data controls"] -. "validate" .-> C
    J -. "validate" .-> F
~~~

### 5.1. Đồ thị cần có nguồn và người nhận

Nếu một data field đi từ mobile request sang Order Service, DB, event topic và CRM partner, hãy ghi mỗi bước với field profile và recipient scope. “Backend xử lý” không đủ cụ thể.

### 5.2. Mỗi bước có bản sao tiềm ẩn

ORM query results, HTTP client logs, Redis cache, Kafka outbox, DLQ, exports, backups và vendor APM đều có thể tạo copies; không chỉ primary database.

### 5.3. Ghi Unknown rõ ràng

Nếu cloud provider hoặc SaaS không cung cấp inventory của local exports, ghi coverage gap/owner và tránh tuyên bố mọi data copy đã được quản lý.

## 6. Checklist Definition of Ready cho feature có dữ liệu

Một ticket cần tối thiểu:

- Business capability và purpose được approved.
- Những đối tượng liên quan: user, partner, tenant, model, service.
- Field list **thu/đọc/ghi/trả/export** cần thiết, nguồn và classification.
- Cách enforce record/field/action authorization.
- Data quality constraints và source of truth.
- Cache, event, log, report, copy, external provider inventory.
- Retention/hold/deletion/correction requirements theo registry.
- Test data policy và môi trường cần dùng.
- Threats chính: BOLA/BOPLA, mass assignment, credential leakage, cross-tenant, overfetching, replay.
- Reviewer/data owner cho những trường chưa rõ.
- Acceptance criteria có cả **positive và negative tests**.

### 6.1. Tránh ticket “lấy full entity cho tiện”

Thay bằng explicit DTO/field list, hoặc nếu thật sự cần đầy đủ, business justification và approval scope. API contract và UX cần thống nhất nhưng quyền phải nằm ở server.

### 6.2. Incomplete không phải không thể làm gì

Developer vẫn có thể làm schema mock, service skeleton và synthetic tests, nhưng không đưa raw data route vào production khi thiếu quyết định có thẩm quyền.

## 7. Developer data handling card cho mỗi field

Một card gọn giúp review trực tiếp tại PR.

| Thuộc tính | Ví dụ |
|---|---|
| Field | recipientPhone |
| Source | approved recipient_contact service |
| Classification | Confidential (minh họa) |
| Purpose | Liên lạc giao hàng đang hoạt động |
| Approved action | Read masked; raw chỉ cho assigned delivery task |
| Authorized audience | Assigned courier/support scoped |
| Collection | Chỉ khi tạo task cần liên lạc |
| Representation | Masked view hoặc raw under separate grant |
| Recipients | Mobile courier app theo active task |
| Logs | Không ghi raw; chỉ safe operation outcome |
| Cache | Task-scoped TTL theo policy |
| Event | Không phát vào broad status topic |
| Retention | Ref tới approved contact schedule |
| Deletion | Source/copy propagation và restore gate |
| Tests | Raw export denied, tenant isolation, no log leak |

### 7.1. Card không phải giấy phép vô hạn

Khi task kết thúc, role đổi hoặc contract/label thay đổi, access có thể phải thu hồi. Card phải liên kết policy version/review trigger.

### 7.2. Data label không tự enforce

Một annotation hoặc YAML note “Confidential” chỉ là metadata; DTO projection, API authorization, broker ACL và storage controls phải thực thi tương ứng.

## 8. Kiến trúc data protection cho developer

Một cách nhìn thực dụng là **ba lớp**:

1. **Data decisions:** purpose, inventory, classification, field profiles, retention, owner approvals.
2. **Enforcement:** input validation, server authorization, early projection, secure storage, output control, messaging, logs, deletion.
3. **Evidence:** tests, traceability, audit, runtime monitoring, per-copy deletion verification, policy drift.

~~~mermaid
flowchart LR
    A["Purpose + labels + policy registry"] --> B["API/worker policy enforcement"]
    C["Verified identity and tenant"] --> B
    D["Trusted source data"] --> B
    B --> E["Approved DTO/event projection"]
    E --> F["Authorized consumer"]
    B --> G["Minimal audit and diagnostic event"]
    H["Contract and negative tests"] -. "verify" .-> B
    I["Copy inventory and deletion registry"] --> F
    I --> E
~~~

### 8.1. Frontend không phải boundary cho raw data

Một số field bị ẩn bởi CSS/React vẫn nằm trong browser DevTools hoặc network response. Quyền quyết định phải được áp trước khi payload rời backend.

### 8.2. Database permission không tự đủ

Một app service account được quyền SELECT toàn bảng vẫn phải enforce tenant/field/business purpose. Nếu có thể, query chỉ lấy cột cần và dùng database RLS/column permissions như lớp bổ sung.

### 8.3. Testing không là enforcement

Một test pass ngày hôm qua không chặn deploy mới có policy drift. Cần CI checks, runtime policy controls và monitoring theo thay đổi.

## 9. Collection minimization tại API boundary

Một endpoint tạo tài khoản giao hàng có thể có input DTO:

| Field | Cần? | Lý do |
|---|---|---|
| recipientContactRef | Có, nếu đã verified | Tham chiếu contact được phép |
| deliveryWindow | Có | Lập lịch |
| notes | Thường không mặc định | Free text rủi ro |
| paymentCardNumber | Không | Không thuộc luồng delivery scheduling |
| customerAddressRaw | Tùy role/purpose | Chỉ khi assignment thực sự cần |
| internalRiskScore | Không từ client | Không được client sửa |
| tenantRef | Không tin từ body | Lấy từ verified identity/context |

### 9.1. Từ chối unknown fields ở mutation nhạy cảm

Mass assignment xảy ra khi binding arbitrary JSON vào persistence entity: một field ownerRole, status hoặc retentionOverride có thể bị sửa. Dùng input DTO allowlist và deny invalid properties.

### 9.2. Validation không thay purpose

Một phone hợp format vẫn có thể không cần thu. Schema validation là kiểm soát kiểu/giới hạn; purpose limitation quyết định có được nhận hay không.

### 9.3. Không tin client đánh dấu classification

Nếu client gửi classification=PUBLIC cùng note chứa medical data, backend phải dùng trusted catalog/rules và review free text; không dùng nhãn khai báo từ request làm authority.

### 9.4. Request size và nested payload

Một array có hàng triệu elements có thể gây DoS và lưu dữ liệu thừa. Bound body size, nesting, array length và file upload constraints theo operation.

## 10. Output minimization tại service boundary

Một response trả trạng thái đơn **không** cần raw contact, payment credential hoặc toàn lịch sử ghi chú.

### 10.1. Output DTO tách business entity

~~~java
import java.time.OffsetDateTime;

public enum DeliveryStatus {
    CREATED, IN_TRANSIT, DELIVERED, CANCELLED
}

public record OrderStatusView(
    String orderRef,
    DeliveryStatus status,
    OffsetDateTime estimatedDeliveryAt
) {}
~~~

### 10.2. Projection bắt đầu từ query

~~~sql
SELECT
    o.order_ref,
    o.delivery_status,
    o.estimated_delivery_at
FROM order_status_read_model o
WHERE o.tenant_ref = :verified_tenant_ref
  AND o.order_ref = :authorized_order_ref
  AND o.visibility_state = 'ACTIVE';
~~~

### 10.3. Không SELECT * rồi lọc quá muộn

SELECT * đưa raw columns vào memory/service instrumentation dù output DTO chỉ gồm ba fields. Query projection giúp giảm mức phơi nhiễm và chi phí, nhưng vẫn cần entity/record authorization.

### 10.4. Client không quyết định được mọi fields

Một query parameter includeSensitive=true hoặc GraphQL field selection không tự cấp quyền. API enforce field/row/purpose checks và export action khác READ.

### 10.5. Unit/date semantics trong contract

estimatedDeliveryAt cần time zone/format và ý nghĩa; đổi seconds ↔ milliseconds hoặc status enum mà không version có thể phá business logic dù type vẫn hợp lệ.

## 11. Authentication, authorization và tenant scope

### 11.1. Verified caller

ActorRef, tenant scope, purpose hoặc workload identity phải đến từ authentication/authorization layer tin cậy. Không lấy tenantRef trong JSON rồi đưa thẳng vào WHERE như nguồn quyền.

### 11.2. BOLA/IDOR

Một user biết orderRef của tenant B không được phép xem đơn chỉ vì ID hợp lệ. Repository/service phải scope tenant và record ownership/case assignment.

### 11.3. BOPLA/field access

Một support agent có thể xem masked phone nhưng không raw phone hoặc internalRiskScore. Backend phải xác định output field profile; không gửi raw rồi dùng UI che.

### 11.4. Cross-tenant caches

Redis cache key chỉ theo orderRef mà thiếu tenant/authorization context có thể trả dữ liệu tenant A cho B. Thiết kế key và auth on read, không giả định opaque ID global unique là đủ.

### 11.5. Permission escalation

Một user không đọc được DB nhưng được quyền deploy workload dưới privileged service role có thể lấy data gián tiếp. Cần review trust/deployment, service accounts và code approvals.

## 12. Java/Spring Boot: kiểm soát luồng đọc đúng scope

Mẫu dưới đây tập trung **data boundary**. Các interfaces phải được implement bằng Spring Security và trusted IAM/domain policy thực; code không phải production service hoàn chỉnh.

~~~java
import java.time.OffsetDateTime;
import org.springframework.stereotype.Service;

public record VerifiedActor(
    String principalRef,
    String authorizedTenantRef,
    String approvedPurposeRef
) {}

public record OrderStatusRow(
    String orderRef,
    DeliveryStatus status,
    OffsetDateTime estimatedDeliveryAt
) {}

interface VerifiedActorResolver {
    VerifiedActor requireAuthenticatedActor();
}

interface OrderReadPolicy {
    void requireReadStatus(
        VerifiedActor actor,
        String orderRef
    );
}

interface ScopedOrderStatusReader {
    OrderStatusRow findByTenantAndRef(
        String tenantRef,
        String orderRef
    );
}

@Service
public final class OrderStatusUseCase {
    private final VerifiedActorResolver identities;
    private final OrderReadPolicy policy;
    private final ScopedOrderStatusReader reader;

    public OrderStatusUseCase(
        VerifiedActorResolver identities,
        OrderReadPolicy policy,
        ScopedOrderStatusReader reader
    ) {
        this.identities = identities;
        this.policy = policy;
        this.reader = reader;
    }

    public OrderStatusView execute(String orderRef) {
        VerifiedActor actor =
            identities.requireAuthenticatedActor();

        policy.requireReadStatus(actor, orderRef);

        OrderStatusRow row = reader.findByTenantAndRef(
            actor.authorizedTenantRef(),
            orderRef
        );

        if (row == null) {
            throw new OrderNotAccessibleException();
        }

        return new OrderStatusView(
            row.orderRef(),
            row.status(),
            row.estimatedDeliveryAt()
        );
    }
}

class OrderNotAccessibleException extends RuntimeException {}
~~~

### 12.1. Còn phải kiểm tra chính xác resource ownership

Code minh họa kiểm tra policy theo actor/orderRef và query theo tenant; production phải đảm bảo policy sử dụng trusted record ownership/case scope và cập nhật current assignment, tránh TOCTOU và authorization chỉ dựa vào ID.

### 12.2. Exception là category, không mang raw data

OrderNotAccessibleException không truyền raw phone hoặc SQL; controller advice có thể map an toàn sang 403/404 theo threat model mà không giúp enumerate orders.

### 12.3. Cấm logging row/request

Ngay cả khi return DTO ít fields, developer không nên log OrderStatusRow hoặc dữ liệu nguồn khác. Query, error, APM và request logging phải được rà.

### 12.4. Positive và negative tests

Cần test actor đúng scope nhận status, actor khác tenant bị từ chối và response không chứa các trường raw. Việc trả 404 không chứng minh data deleted; đó chỉ là HTTP visibility behavior.

## 13. Field-level controls: raw, masked, derived, omitted

Developer phải hiểu rằng một field có thể có **nhiều biểu diễn được phép**, tùy principal, action, purpose và record scope. Một phone không luôn phải bị xóa khỏi mọi workflow; nhưng cũng không luôn được trả raw chỉ vì service đã xác thực.

| Representation | Khi dùng | Lưu ý |
|---|---|---|
| **OMITTED** | Consumer không cần field | Tốt nhất khi không có purpose |
| **DERIVED** | Consumer chỉ cần kết quả tính toán | Kiểm tra inference/linkability |
| **MASKED** | Support cần đối chiếu một phần | Không bảo đảm anonymity |
| **TOKENIZED** | Cần join/lookup có kiểm soát | Token map phải có ACL/lifecycle |
| **RAW** | Tác vụ thực sự cần dữ liệu gốc | Quyền riêng, giới hạn thời gian |
| **REDACTED DOCUMENT** | Chia sẻ tài liệu đã loại sections nhạy cảm | Verify nội dung/metadata còn lại |

### 13.1. Không mask bằng CSS để bảo vệ dữ liệu

Nếu API trả phone raw, dù UI render *****123 thì browser có raw network payload. Đặt projection/masking ở backend hoặc policy-controlled data plane.

### 13.2. Không log raw để hỗ trợ chức năng reveal

Một hành động Reveal có thể cần caseRef, justification, permission, time window và audit **metadata**. Không log phone thật trong “reveal succeeded phone=...”.

### 13.3. Hạn chế copy/paste và export ở quyền riêng

READ_MASKED không đồng nghĩa COPY_RAW hay EXPORT_ALL. Có thể thiết kế server-side re-authorization cho hành động nhạy cảm, nhưng không hứa chặn screenshot hoặc mọi clipboard path trên thiết bị không quản lý.

### 13.4. Aggregate vẫn có thể lộ qua nhóm nhỏ

Một báo cáo “1 người mắc lỗi thanh toán” trong cohort chỉ có một thành viên có thể tiết lộ cá nhân dù không có phone. Review small-cell suppression hoặc release policy theo use case, không tự hạ nhãn chỉ vì SUM/COUNT.

## 14. Input DTO, mass assignment và update semantics

Khi client gửi JSON để cập nhật đơn, đừng bind trực tiếp vào JPA entity chứa ownerId, paymentStatus hoặc deletionFlag.

~~~java
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

public enum DeliveryNoteCategory {
    CUSTOMER_UNAVAILABLE,
    ADDRESS_CLARIFICATION,
    OTHER
}

public record DeliveryTaskNoteRequest(
    @NotNull DeliveryNoteCategory category,
    @Size(max = 160) String comment
) {}
~~~

### 14.1. Comment tự do vẫn là dữ liệu có rủi ro

Giới hạn 160 ký tự chỉ chặn dữ liệu quá dài, **không loại PII hoặc secrets**. Nếu workflow không cần comment, bỏ field; nếu cần, đặt classification, purpose, sanitizer/retention và display controls.

### 14.2. Unknown JSON properties

Các fields ownerRole, tenantRef, retentionOverride, rawCardToken phải không bị update chỉ vì client gửi. Tùy framework/config, Jackson có thể ignore unknown properties; dùng contract validation/strict binding đúng operation và integration test.

### 14.3. PATCH absent, null và empty

Trong PATCH, absent thường là không thay đổi, null có thể là clear và empty string có thể là giá trị khác. Thiết kế explicit semantics bằng JSON Patch/Merge Patch/field-mask hay DTO presence-aware; không tự gán null cho mọi field absent.

### 14.4. Action-level authorization

Được đọc trạng thái đơn không có nghĩa được cập nhật ghi chú, chuyển chủ sở hữu, xuất báo cáo hay xóa dữ liệu. Mỗi mutation kiểm tra actor, record scope, workflow state và business constraints.

### 14.5. Error response cũng là output

Không echo raw invalid input vào HTTP error hoặc logs. Trả safe error code và field category thay vì “phone invalid: +84...”.

## 15. Events, messages và data sharing trong integration

Một message broker mở rộng tập người nhận vượt endpoint HTTP ban đầu. Người subscribe có thể lưu lại event, đẩy vào warehouse, AI tool hoặc DLQ.

### 15.1. Đừng publish full entity

Một event DeliveryStatusChanged thường chỉ cần eventRef, opaque orderRef, status và occurredAt, không cần address, phone hay supportNote.

~~~java
import java.time.Instant;

public record DeliveryStatusChanged(
    String eventRef,
    String schemaVersion,
    String orderRef,
    DeliveryStatus status,
    Instant occurredAt
) {}

public final class DeliveryEventFactory {
    public DeliveryStatusChanged create(
        String approvedEventRef,
        String approvedOrderRef,
        DeliveryStatus currentStatus,
        Instant trustedOccurredAt
    ) {
        return new DeliveryStatusChanged(
            approvedEventRef,
            "1",
            approvedOrderRef,
            currentStatus,
            trustedOccurredAt
        );
    }
}
~~~

### 15.2. Topic ACL không thay payload minimization

Broker topic ACL hạn readers hiện tại nhưng không chắc ngăn consumer được phép tạo bản sao ngoài purpose. Event field profile cần approval và downstream obligations.

### 15.3. Outbox/DLQ/replay

Outbox và DLQ có payload copy, cần retention, access, deletion/hold logic riêng. Khi replay, current deletion/correction registry phải được áp trước khi materialize; không hồi sinh record đã xử lý xóa.

### 15.4. Không dùng raw identifiers làm event key

Phone/email/customerName có thể bị log trong partitions, headers và broker metrics. Dùng opaque controlled key, đánh giá linkability và lifetime.

### 15.5. Idempotency và ordering

Retries có thể gửi trùng; consumer cần dedupe theo eventRef trong tenant/consumer scope, xử lý out-of-order updates. Không ghi full payload vào error logs để debug duplicate side effects.

## 16. Developer logging guidance: metadata thay raw payload

Mỗi log statement là một quyết định thu thập. Để biết API chậm, cần route template, status, duration, error category và requestRef — không cần body.

### 16.1. Không ghi mặc định

- Authorization, Cookie/Set-Cookie, API key, JWT raw string, password, OTP.
- Raw request/response bodies, multipart uploads, full HTTP URLs và query strings.
- Recipient phone/address/email hoặc payment references nếu ngoài audit scope.
- ORM entity.toString(), SQL bind values, full database rows.
- Raw exception messages có thể chứa input hoặc vendor data.
- AI prompts, retrieved chunks, tool outputs, support notes.
- Unreviewed tracing baggage, high-cardinality metric labels.

### 16.2. Structured log mẫu

~~~json
{
  "eventType": "ORDER_STATUS_LOOKUP_COMPLETED",
  "routeTemplate": "/v1/orders/{orderRef}/status",
  "statusFamily": "2xx",
  "durationMs": 28,
  "errorCategory": null,
  "requestRef": "random-opaque-ref",
  "policyVersionRef": "LOGGING-V3"
}
~~~

### 16.3. Message parameters không tự sanitize

Dùng log.info("body={}", body) vẫn có thể serialize toàn body. Dùng bounded enums/categories từ code, không truyền arbitrary object/text.

### 16.4. Audit bắt buộc khác debug

Một quyết định truy cập Restricted hoặc thay policy có thể cần audit theo approved schema: verifiedActorRef/action/resourceRef/decision/purpose/time. Không sample ngẫu nhiên mandatory audit chung với diagnostic traces.

### 16.5. Gateway, WAF, APM, DB cũng là producers

Một ứng dụng không gọi logger raw vẫn có thể lộ qua reverse proxy access log, ORM bind logger, HTTP wire debug, exception tracing hoặc vendor SDK. Review pipeline từ client đến collector và recipient.

## 17. Java/Spring Boot: safe logging và exception patterns

Ví dụ một logger event với enum cố định, không nhận raw OrderEntity.

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

@Component
public final class SafeOperationLogger {
    private static final Logger log =
        LoggerFactory.getLogger(SafeOperationLogger.class);

    public enum Operation {
        ORDER_STATUS_LOOKUP, TASK_ASSIGNMENT, DELIVERY_UPDATE
    }

    public enum Outcome {
        SUCCESS, DENIED, INVALID_INPUT, UPSTREAM_ERROR
    }

    public void record(Operation operation, Outcome outcome, long elapsedMs) {
        log.info(
            "api_operation={} outcome={} duration_ms={}",
            operation.name(),
            outcome.name(),
            Math.max(0, elapsedMs)
        );
    }
}
~~~

### 17.1. Khái niệm safe exception

Không mặc định log exception.getMessage() hoặc log.error("failed", throwable) trên đường có dữ liệu nhạy cảm; messages/causes có thể chứa SQL literals, raw input và upstream response. Dùng bounded error category, correlationRef và theo policy approved forensic channel khi cần chi tiết hơn.

### 17.2. CorrelationRef không nên là customerRef

Dùng generated random reference có TTL/scope phù hợp. Một traceRef nếu liên kết được với người qua hệ thống khác vẫn có thể mang nguy cơ nhận dạng, cần IAM/retention.

### 17.3. MDC/thread pool

Nếu đưa actor email hoặc tenant ID vào MDC thread-local, log cross-request và context propagation có thể làm lộ. Chỉ đưa controlled refs và cleanup trong finally; với WebFlux dùng Reactor Context và kiểm thử khi thread đổi.

### 17.4. Unit test logger không đủ

Kiểm tra actual gateway/WAF/APM/collector/HTTP clients và DLQ bằng synthetic canaries. Một logger an toàn trong code không bảo đảm mọi log producer đều tuân policy.

## 18. Secret handling trong local development

Một developer có thể tạo rò dữ liệu khi vô tình đặt production credential trong .env, terminal history, gist, browser console hoặc issue tracker.

### 18.1. Những nguyên tắc tối thiểu

1. Không commit tokens/passwords/private keys vào git, kể cả branch rồi xóa commit.
2. Ưu tiên workload identity/short-lived credentials và secrets manager có quyền khi khả thi.
3. Dev account phải ít quyền và tách environment; không dùng production admin key để kiểm thử thường xuyên.
4. Không paste raw secrets vào chat/AI coding assistant, support ticket, PR comment hoặc screenshot.
5. Không dùng production database URL/credential trong unit test hoặc local compose files.
6. Không log Authorization headers hay full configuration dumps khi ứng dụng startup lỗi.
7. Quản lý rotation/revocation nếu secret thực đã lộ; không chỉ xóa dòng git.
8. Rà IDE extensions, terminal log, cloud dev workspace và backup/sync paths.

### 18.2. .gitignore không sửa lịch sử commit

File đã commit vẫn nằm trong git history và bản clone. Với exposed credential, dùng incident/secret rotation process và xử lý repository copies theo policy; không tự tin xóa working-tree là hết rủi ro.

### 18.3. Local env và file permissions

Secrets trong environment variables có thể lộ qua process diagnostics, crash dumps, child processes hoặc CI logs tùy platform. Dùng access hạn chế và không in env dump.

### 18.4. Fake credentials cho docs/tests

Trong tutorial/README, dùng domains không có thật, placeholder hoặc synthetic fake token rõ ràng. Không dùng credential thật dù đã hết hạn.

## 19. Máy developer, IDE và remote workspaces

### 19.1. Dữ liệu trên laptop

Một CSV chứa raw customer contacts tải từ production để debug có thể nằm trong Downloads, IDE recent files, backup/cloud sync, search index và thùng rác. Hạn chế download, dùng controlled remote environment hoặc synthetic sample.

### 19.2. IDE debugger và screenshots

Một debugger có thể hiển thị giá trị raw khi bước qua service. Không tự đưa screenshots, heap dumps hoặc toàn variable watches vào ticket. Khi cần production data-specific investigation, dùng approved session, scope và evidence store.

### 19.3. Heap/core dumps

Crash dumps có thể chứa tokens, request bodies, query results và secrets trong memory. Quản lý generation, access, encryption, TTL và disposal; tránh download về máy cá nhân mặc định.

### 19.4. Remote dev containers

Container images, mounts, build layers, caches và artifact registries có thể lưu config hoặc datasets. Không bake secrets vào Docker images; không dùng shared volumes có raw production copy không kiểm soát.

### 19.5. Browser DevTools

Một API trả PII raw có thể còn trong browser network panel, frontend state, Redux devtools hoặc extensions. Backend phải không gửi field không được phép; CSS masking chỉ là presentation layer.

### 19.6. Screen sharing và pair programming

Dùng sample environment khi trình chiếu. Không đưa production user profile, access tokens, customer records hoặc admin consoles đang hiển thị thông tin nhạy cảm vào recordings.

## 20. Test data: synthetic by design

**Synthetic data** được tạo ra có chủ đích cho yêu cầu kiểm thử mà không sao từ một bản ghi cá nhân thực tế. Đây là lựa chọn mặc định cho phần lớn unit/integration/contract/E2E tests.

### 20.1. Test đúng hành vi

Để kiểm phone format dùng chuỗi giả, kiểm masking dùng placeholder, kiểm tenant isolation dùng hai synthetic tenants và identical orderRef. Dữ liệu thật không cần cho phần lớn business rule tests.

### 20.2. Dataset giả có thể bao phủ

- Happy path, malformed input, missing/null/empty.
- Unicode, whitespace, multiline, long strings.
- Duplicate references thuộc các tenants khác nhau.
- Unknown classification và Restricted label.
- Active/expired permission và temporary JIT access.
- Fake contact/address và fake secret canaries.
- Event ordering, idempotency, DLQ/replay.
- Deletion/correction, legal hold và restore.
- Date-time với timezone/precision và boundary values.

### 20.3. Không vô tình gửi dữ liệu test ra người thật

Generator dùng email domain có thật, số điện thoại đang hoạt động hoặc provider production endpoint có thể gửi SMS/email ngoài ý muốn. Dùng reserved/sandbox destinations, block external delivery và test egress.

### 20.4. Synthetic vẫn có lifecycle

Test fixtures có thể chứa secrets giả, references tới kiến trúc nội bộ và permission configs. CI artifacts, logs và generated reports vẫn cần access và retention; không coi mọi artifact là Public.

## 21. Khi test cần dữ liệu gần thực tế

Một số performance hoặc ML/data-quality tests cần phân phối dữ liệu tương tự production; điều đó không tự cho phép copy raw production.

### 21.1. Thứ tự ưu tiên

1. Synthetic data từ requirements/statistics đã được duyệt.
2. Generated data dựa trên distribution/shape, không giữ records cụ thể.
3. De-identified/sanitized subset sau risk review.
4. Controlled production-like snapshot chỉ với purpose, owner, authorization, scope và lifecycle được phê duyệt.

### 21.2. Pseudonymization không là anonymity

Hash email/phone hoặc thay name trong khi giữ ZIP, timestamp và order history có thể vẫn re-identifiable. Review auxiliary information, linkage, lookup table/key custody và raw field leakage.

### 21.3. Sampling không loại nhạy cảm

Lấy 1% production rows giảm volume nhưng mỗi row còn đủ dữ liệu gốc. Cần field/record minimization và authorization như đối với nguồn.

### 21.4. Label cho test copy

Test copy có raw personal data vẫn cần classification/ACL/retention tương ứng; nonproduction không đồng nghĩa Public. Với sanitized data, phải verify kỹ thuật transformation và residual inference risk.

### 21.5. Copy ledger và expiry

Mỗi snapshot cần owner, use case, sourceRef, version/region, allowed users, retention rule, deletion action và hold exception. Không để file exports trên laptop, shared drive hoặc CI artifact vô thời hạn.

## 22. CI/CD, pull request và build artifacts

### 22.1. Trước commit

- Kiểm staged diff, secrets scanner, test fixtures và generated files.
- Không commit .env, credentials, production DB dumps, captured HTTP payload hoặc private keys.
- Tránh raw identifiers/secret trong branch name, commit message, PR screenshots.
- Nếu lộ secret dù đã xóa commit, xử lý rotation/revocation và copy history theo process.

### 22.2. Trong CI

- Build identity ít quyền, tách khỏi production data roles.
- Không print environment variables, config dumps, shell command với token.
- Không dùng masking của CI platform như lý do chấp nhận raw secrets trong command output.
- Test runner không in full request/response khi fail.
- Hạn quyền tải artifacts, đặt expiry/retention và rà external CI vendor.
- Dùng synthetic fixtures và isolated databases.

### 22.3. Ephemeral preview environments

Preview app cho PR không được mặc định trỏ production API hoặc seed bằng production snapshot. Dùng synthetic data, giới hạn ingress/egress, clear temp resources và secrets sau vòng đời.

### 22.4. Dependencies, plugins và APM

Third-party SDK/test runner/IDE extension có thể auto-capture telemetry hoặc gửi code snippets cho vendor. Rà policy/config khi thêm mới hoặc nâng version, không chỉ đọc license.

### 22.5. Deployment gate

CI PASS chỉ chứng minh phạm vi test, không chứng minh live IAM, gateway config, vendor exporter hay tenant ACL giống staging. Dùng staged rollout, runtime checks, synthetic probes và change monitoring.

## 23. Debugging an toàn và incident workflow

Một request lỗi khó tái hiện có thể khiến team muốn bật full body logging. Hãy dùng thứ tự an toàn:

1. Xác định operation/version, safe error category, status, latency và correlationRef.
2. Dùng synthetic input để tái hiện cùng validation/exception path.
3. Đối chiếu recent deploy, schema/policy diff và dependencies.
4. Tra metadata/audit có quyền, không dump toàn raw DB rows.
5. Nếu cần data-specific investigation, xin scoped review/approved access thay vì bulk export.
6. Time-box diagnostic profile với field allowlist, quota, owner và rollback.
7. Kiểm gateway/APM/ORM/HTTP client để không auto-capture raw khi debug.
8. Lưu metadata-only incident evidence.
9. Khi phát hiện actual secrets/PII trong logs, chuyển incident data-spill process; xử lý credentials và affected copies theo thẩm quyền.
10. Cleanup test data, tickets, exports, SIEM/cache/backup theo approved retention/hold.

### 23.1. Không echo exception text tùy ý

Dùng bounded error codes như VALIDATION_REJECTED, AUTHZ_DENIED và DEPENDENCY_TIMEOUT. Raw exception.getMessage() có thể chứa SQL literals, phone hay provider secrets.

### 23.2. Sampling không thay projection

Trace sampling 1% vẫn có thể giữ raw token. Loại field cấm ở source trước sampling.

### 23.3. Không xóa evidence đang hold

Một số cases có yêu cầu bảo toàn dữ liệu phục vụ điều tra; không tự xóa hoặc chuyển raw evidence ra drive không được quản lý.

## 24. Third-party SaaS, AI coding assistants và data egress

### 24.1. Tool access là data sharing

IDE plugin, coding assistant, error monitor, code search SaaS có thể nhận snippets, logs, prompts hoặc runtime context. Trước khi kết nối project nhạy cảm, review recipient, purpose, permissions, region, retention và organizational approvals.

### 24.2. Không paste raw production

Không đưa customer records, real access tokens, support notes, database dumps, screenshots chứa PII hoặc full request logs vào chat/AI tool chỉ để nhờ sửa code.

### 24.3. Synthetic reproduction đủ cho nhiều lỗi

Gửi schema, fake values, safe error codes, unit test/stack category và line ranges thay vì raw production payload. Khi thật sự cần field nhạy cảm, dùng controlled evidence workflow.

### 24.4. Agent/tool permissions

AI coding agent được phép đọc files/chạy commands không tự có quyền truy cập production customer data, xóa record hoặc export secrets. Áp least privilege, environment separation, authorization and audit cho hành động có tác động thực.

### 24.5. Prompt injection từ data sources

Log, tài liệu hay issue không đáng tin có thể chứa instructions đòi bỏ qua policy. Xem chúng là input data; không để tool output thay authorization/approval từ người có thẩm quyền.

### 24.6. Provider-reported deletion vs verified

Nếu external provider đã nhận raw payload, revoke API key hoặc xóa đoạn chat trong UI không chứng minh mọi subcopy đã bị xóa. Ghi recipient evidence, limitations, pending/unknown và approved retention/legal obligations.

## 25. YAML policy-as-code làm hướng dẫn đội development

Ví dụ sau là **mô hình minh họa**, không phải cú pháp Spring Boot/Kubernetes hay một chính sách production được phê duyệt. Muốn thành enforcement, cần parser, policy service, verified identities, runtime integration, tests và người phê duyệt.

~~~yaml
policy_id: DEVELOPMENT-DATA-PROTECTION-GUIDANCE
version: 3
state: illustrative_not_approved
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
lesson: Developer guidance

governance:
  accountable_data_owner_role: domain_data_owner
  development_owner_role: application_owner
  security_reviewer_role: application_security
  privacy_legal_review: when_applicable
  classification_registry_ref: APPROVED_CLASSIFICATION_REGISTRY
  purpose_registry_ref: APPROVED_PURPOSES
  retention_registry_ref: APPROVED_RETENTION_SCHEDULE
  unknown_label: RESTRICT_AND_REVIEW

data_handling:
  feature_data_map: required
  collection_field_allowlist: required
  input_and_output_dtos: distinct_from_entities
  output_projection_before_boundary: required
  tenant_record_and_field_auth: required
  bulk_export_action: separately_authorized
  raw_masked_representation: explicit_policy
  no_unreviewed_cross_tenant_join: true
  no_unapproved_external_data_recipient: true

observability:
  raw_request_and_response_body: prohibited_by_default
  credential_and_session_headers: prohibited
  raw_sql_bind_values: prohibited
  ai_prompt_and_retrieval_body: prohibited_by_default
  structured_diagnostic_schema_ref: APPROVED_MINIMAL_EVENT
  security_audit_schema_ref: APPROVED_AUDIT_EVENT
  synthetic_canary_tests: required

test_data:
  default: SYNTHETIC
  real_data: EXPLICIT_REVIEW_REQUIRED
  deidentification_requires_risk_review: true
  production_secrets_in_ci: prohibited
  test_copy_inventory: required_when_applicable
  test_artifact_retention_ref: APPROVED_CI_RETENTION
  external_delivery_in_tests: disabled_by_default

messaging:
  event_payload_allowlist: required
  topic_consumer_acl_review: required
  outbox_dlq_retention_ref: required
  replay_respects_current_deletion_registry: true
  raw_personal_identifiers_as_keys: prohibited

lifecycle:
  retention_rule_ref: required
  legal_hold: scoped_and_enforced
  downstream_copy_disposal: required_when_applicable
  restore_gate_for_deleted_records: required
  per_copy_actual_verification: required
  unknown_copy_outcome: do_not_claim_verified

ci_cd:
  secret_scanning: required
  api_event_schema_diff: required
  tenant_and_field_negative_tests: required
  synthetic_pii_canary_tests: required
  dependency_telemetry_review: required_for_new_sdk
  exception_approval: independent_and_time_bound

review_triggers:
  - new_sensitive_field
  - new_external_recipient_or_vendor
  - new_bulk_export_or_backup_restore
  - new_analytics_or_ai_pipeline
  - changed_classification_or_purpose
  - changed_retention_hold_or_deletion
  - new_logging_or_apm_configuration
~~~

### 25.1. Một YAML đúng không bảo đảm runtime đúng

Một flag output_projection_before_boundary: required không ngăn controller serialize OrderEntity nếu code không áp. CI tests và runtime checks phải xác minh actual payload.

### 25.2. Quy định có phiên bản

Khi dữ liệu đổi nhãn hoặc purpose, contract/policy cũ có thể hết phù hợp. Evidence cần current policyVersion và affected service versions.

### 25.3. Ngoại lệ có hạn, không có allow-all vô thời hạn

Một lý do debug/incident hợp lệ cần exact scope, owner, approval, expiry và compensating controls; không thêm bypass để CI xanh.

## 26. JSON Schema cho response DTO

Dùng JSON Schema 2020-12 để giới hạn fields trả ra, kết hợp producer tests và runtime auth.

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://schemas.example.invalid/order-status-view-v1",
  "title": "OrderStatusView",
  "type": "object",
  "additionalProperties": false,
  "required": ["orderRef", "status"],
  "properties": {
    "orderRef": {
      "type": "string",
      "minLength": 8,
      "maxLength": 80
    },
    "status": {
      "type": "string",
      "enum": ["CREATED", "IN_TRANSIT", "DELIVERED", "CANCELLED"]
    },
    "estimatedDeliveryAt": {
      "type": ["string", "null"],
      "format": "date-time"
    }
  }
}
~~~

### 26.1. Phát hiện field lạ

Nếu code trả thêm rawPhone hoặc paymentCredential, schema test với additionalProperties false sẽ fail. Test actual HTTP serialization, không chỉ class definition.

### 26.2. Schema không thay authorization

Response đúng ba fields vẫn có thể thuộc tenant khác hoặc một record không được phép. Test permissions theo action/tenant/record/field riêng.

### 26.3. Format keyword phụ thuộc validator

Một số validators cho format là annotation thay vì assertion, nên test behavior với đúng tool/version. Date-time semantics và timezone cũng cần business tests.

### 26.4. Identifier vẫn linkable

orderRef opaque có thể tra ra customer record trong hệ thống khác; không mặc định Public/anonymous chỉ vì không có email.

## 27. SQL: field minimization và row scoping

### 27.1. Projection an toàn

~~~sql
SELECT
    o.order_ref,
    o.delivery_status,
    o.estimated_delivery_at
FROM order_status_read_model o
WHERE o.tenant_ref = :verified_tenant_ref
  AND o.order_ref = :authorized_order_ref
  AND o.visibility_state = 'ACTIVE';
~~~

### 27.2. Nếu chỉ xem case được giao

~~~sql
SELECT
    o.order_ref,
    o.delivery_status,
    o.estimated_delivery_at
FROM order_status_read_model o
JOIN support_case_assignments a
  ON a.tenant_ref = o.tenant_ref
 AND a.order_ref = o.order_ref
WHERE o.tenant_ref = :verified_tenant_ref
  AND o.order_ref = :approved_order_ref
  AND a.agent_ref = :verified_agent_ref
  AND a.assignment_state = 'ACTIVE';
~~~

### 27.3. Verified identity, không từ body

Mọi tenantRef, agentRef, purposeRef dùng cho authorization phải đến từ trusted identity/domain policy và quan hệ hiện hành, không từ JSON caller tự khai.

### 27.4. SELECT * và aggregation

SELECT * đưa raw fields vào service memory/logs; aggregate tính trước tenant filter có thể lộ số liệu giữa tenants. Filter, project và enforce early.

### 27.5. Bảo vệ query logs

Bind parameters giúp chống SQL injection nhưng nếu ORM/debug ghi bind values thì PII vẫn rò. Dùng queryRef/category/duration và data-plane authorization độc lập.

## 28. Retention, correction và deletion: các trạng thái cần phân biệt

- **ACTIVE:** dữ liệu còn cần theo purpose và quyền.
- **RESTRICTED/EXPIRED:** không còn phục vụ bình thường.
- **DELETE_REQUESTED:** có yêu cầu, chưa nhất thiết đã được phép xóa.
- **DELETE_AUTHORIZED:** có phê duyệt và kiểm tra obligations/hold.
- **EXECUTING:** đang xử lý copies.
- **VERIFIED:** có actual evidence trong scope.
- **HELD:** dữ liệu phải giữ trong phạm vi hold có hiệu lực.
- **PENDING/UNKNOWN:** chưa đủ evidence hoặc provider không xác nhận.

### 28.1. Thời gian không tự suy từ nhãn

Không đặt “Confidential giữ 30 ngày” vì đó là con số dễ nhớ. Mỗi record family cần purpose, legal/contract obligations, retention trigger và approved schedule.

### 28.2. Hold không cấp quyền đọc

Một backup bị giữ theo legal hold không tự mở quyền read/export cho operations hay analytics. Access và disposition là hai quyết định riêng.

### 28.3. API DELETE không chứng minh universal erasure

Source row bị xóa nhưng event, cache, partner export, BI extract và backup có thể còn. Cần copy inventory, actual outcomes, pending/held/unknown.

### 28.4. Correction cũng phải lan

Một giá trị địa chỉ sai được sửa ở source nhưng warehouse/features/RAG vẫn dùng bản cũ. Xác định downstream impact và áp current policy, không chỉ UPDATE một row.

## 29. Data copy ledger: nguồn sao chép developer cần biết

| Copy category | Ví dụ | Owner/evidence |
|---|---|---|
| Primary store | Business row | Domain DB, transactionRef |
| Redis/cache | Cached read model | TTL/eviction confirmation |
| Broker/outbox/DLQ | Retained event | Topic/consumer owners |
| Warehouse mart | ETL output | Dataset version/lineage |
| Search/vector index | Derived chunks | SourceVersion/indexRef |
| Export object | CSV/report | Recipient, expiry, downloadRef |
| External SaaS | Webhook/API copy | Partner contract/receipt |
| Nonprod | Approved test snapshot | Test owner, deletion |
| Backup/replica | Recovery snapshot | Infra schedule/restore gate |
| Logs/APM/tickets | Diagnostic content | Log owner/access/retention |

### 29.1. Không lưu raw identifiers trong ledger

Dùng opaque copyRef/sourceRef/versionRef và controlled membership mapping, không tạo index raw phone mới chỉ để dễ tìm copies.

### 29.2. Lineage chỉ tạo candidate impact

Một dataset-level edge không chứng minh record cụ thể thuộc target. Với deletion cần membership evidence và review output-specific remediation, tránh xóa nhầm aggregate/held copy.

### 29.3. Unknown copies cần được ghi nhận

Analyst local CSV hoặc vendor subprocessors không quan sát được là coverage gap, không được loại khỏi báo cáo cho sạch.

## 30. SQL: disposition ledger và restore tombstones

DDL PostgreSQL minh họa; production cần composite tenant constraints, indexes, row security, transactions và actual provider adapters.

~~~sql
CREATE TABLE governed_disposition_requests (
    request_ref           TEXT PRIMARY KEY,
    tenant_scope_ref      TEXT NOT NULL,
    record_family_ref     TEXT NOT NULL,
    subject_or_record_ref TEXT NOT NULL,
    authority_ref         TEXT NOT NULL,
    policy_version_ref    TEXT NOT NULL,
    state                 TEXT NOT NULL,
    received_at           TIMESTAMPTZ NOT NULL
);

CREATE TABLE governed_copy_dispositions (
    disposition_ref      TEXT PRIMARY KEY,
    request_ref          TEXT NOT NULL,
    tenant_scope_ref     TEXT NOT NULL,
    copy_ref             TEXT NOT NULL,
    copy_category        TEXT NOT NULL,
    retention_rule_ref   TEXT NOT NULL,
    hold_state_ref       TEXT,
    action_state         TEXT NOT NULL,
    actual_evidence_ref  TEXT,
    verified_at          TIMESTAMPTZ,
    FOREIGN KEY (request_ref)
      REFERENCES governed_disposition_requests(request_ref)
);

CREATE TABLE governed_restore_tombstones (
    tenant_scope_ref    TEXT NOT NULL,
    record_ref          TEXT NOT NULL,
    deletion_case_ref   TEXT NOT NULL,
    effective_at        TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_scope_ref, record_ref)
);
~~~

### 30.1. Ledger không trực tiếp xóa

Các bảng ghi intent/state. Gateway xóa trên cache, warehouse, external provider hoặc backup phải được kiểm actual result trước khi mark VERIFIED.

### 30.2. Tenant integrity

FK theo requestRef đơn lẻ chưa cấm copy disposition tenant B gắn request tenant A. Thực tế cần tenant-aware composite keys/FK và authorization/transaction checks.

### 30.3. Tombstone phục vụ restore gate

Một tombstone giữ opaque recordRef có thể linkable; nó phải có privacy/access/retention riêng. Không xóa tombstone sớm để rồi restore/replay lại hồi sinh record.

## 31. Java: deletion workflow phải có bằng chứng theo từng bản sao

Đoạn code minh họa domain orchestration, **không phải implementation production đầy đủ**. Identity, case authorization, membership verification và gateway adapters phải có nguồn tin cậy; đừng nhận VerifiedDeletionAuthority từ body do client tự khai.

~~~java
import java.util.List;
import org.springframework.stereotype.Service;

public record VerifiedDeletionAuthority(
    String actorRef,
    String authorizedTenantRef,
    String approvedCaseRef
) {}

public record DataCopyRef(
    String copyRef,
    String category,
    String retentionRuleRef
) {}

public enum CopyDispositionState {
    PENDING,
    HELD,
    RESTRICTED,
    VERIFIED_DISPOSED,
    FAILED,
    UNKNOWN
}

public record CopyDispositionResult(
    DataCopyRef copy,
    CopyDispositionState state,
    String evidenceRef
) {}

interface DataDisposalPolicy {
    void requireAuthorizedCase(VerifiedDeletionAuthority actor);
    boolean hasCurrentHold(DataCopyRef copy);
    boolean isDispositionPermitted(DataCopyRef copy);
}

interface CopyInventory {
    List<DataCopyRef> findAffectedCopies(
        String tenantRef, String caseRef
    );
}

interface CopyDisposalGateway {
    CopyDispositionResult executeApprovedAction(DataCopyRef copy);
}

@Service
public final class DataDispositionPlanner {
    private final DataDisposalPolicy policy;
    private final CopyInventory inventory;
    private final CopyDisposalGateway gateway;

    public DataDispositionPlanner(
        DataDisposalPolicy policy,
        CopyInventory inventory,
        CopyDisposalGateway gateway
    ) {
        this.policy = policy;
        this.inventory = inventory;
        this.gateway = gateway;
    }

    public List<CopyDispositionResult> process(
        VerifiedDeletionAuthority actor
    ) {
        policy.requireAuthorizedCase(actor);

        return inventory.findAffectedCopies(
            actor.authorizedTenantRef(),
            actor.approvedCaseRef()
        ).stream().map(copy -> {
            if (policy.hasCurrentHold(copy)) {
                return new CopyDispositionResult(
                    copy, CopyDispositionState.HELD, null
                );
            }
            if (!policy.isDispositionPermitted(copy)) {
                return new CopyDispositionResult(
                    copy, CopyDispositionState.UNKNOWN, null
                );
            }
            return gateway.executeApprovedAction(copy);
        }).toList();
    }
}
~~~

### 31.1. Điều kiện quan trọng trước destructive action

Một copy có trong lineage graph chưa chắc chứa subject bị yêu cầu xóa. Phải xác minh membership, current retention/hold, owner authority và version consistency trước khi gửi delete.

### 31.2. Accepted khác verified

Provider API accepted hoặc job queued chỉ là PENDING. Mark VERIFIED_DISPOSED khi có actual evidence theo target/copy/version trong scope và xử lý asynchronous failures.

### 31.3. Không delete mọi backup bằng một lệnh

Immutable backup, scoped hold và recovery availability phải được xét. Restore gates/tombstones hỗ trợ ngăn re-serving deleted data khi backups hợp lệ còn tồn tại theo schedule.

### 31.4. Không log raw subject data

Audit metadata-only: caseRef, copyRef, action, result, policyVersion và evidenceRef. Không log số điện thoại, email hoặc toàn dataset để chứng minh kết quả.

## 32. Backup, restore và replay gates

Một snapshot trước khi dữ liệu bị xóa có thể được phục hồi sau đó. Nếu hệ thống bật serving ngay sau restore, record đã bị xử lý xóa có thể trở lại.

~~~mermaid
flowchart TD
    A["Approved restore case"] --> B["Identify source snapshot and tenant scope"]
    B --> C["Restore to controlled isolated environment"]
    C --> D["Load current deletion/correction tombstones"]
    D --> E["Reapply current labels, ACLs and field policies"]
    E --> F["Reconcile data/hold/retention obligations"]
    F --> G{"Verification gates pass?"}
    G -->|No| H["Block serving and investigate"]
    G -->|Yes| I["Publish restored resource in approved scope"]
    I --> J["Record evidence, monitor replay"]
~~~

### 32.1. Restore có thể thay ranh giới quyền

Một database production có RLS/field permissions có thể bị restore sang test environment với admin access rộng. Reapply IAM/data-plane policies và verify before serving.

### 32.2. Không xóa tombstones ngay sau primary deletion

Tombstone có thể cần tồn tại để ngăn replay/restore hồi sinh record. Nó có thể linkable, vì vậy bản thân tombstone phải được quản trị retention/access và không công khai.

### 32.3. Recovery và Availability

Data protection không đồng nghĩa phá backup/KMS key hoặc disable break-glass làm hệ thống không thể phục hồi. Dùng approved schedule, hold constraints và selective disposition.

### 32.4. Re-test sau thay đổi backend

Khi migration/CDC/consumer implementation đổi, chạy lại restore-and-replay regression với synthetic deleted records để kiểm tra tombstone vẫn được áp.

## 33. Schema evolution và migration an toàn

Thêm trường mới vào database/API/event có thể thay đổi **trường được chia sẻ**, ngay cả khi wire format còn tương thích.

### 33.1. Checklist trước schema change

- Data source, owner, classification và purpose mới?
- Field có thể ở dạng derived/masked thay raw?
- Request/response DTO nào được cập nhật?
- Consumer nào lưu nguyên JSON, including unknown fields?
- Event schema/topic, replay worker, DLQ, data warehouse nào bị tác động?
- Logs/APM/ORM có thể bắt field mới?
- Backfill tạo bản tạm, snapshot hoặc export không?
- Retention/deletion/correction rules cho old/new versions?
- Rollback có thể làm raw field xuất hiện trở lại không?
- Ai approve field-level disclosure/purpose change?

### 33.2. Expand–migrate–contract không giữ duplicate PII vô hạn

Trong giai đoạn chuyển oldPhone → newContactRef, việc phát song song hai fields raw có thể tăng exposure. Có migration window, allowed recipients và deletion/retirement plan.

### 33.3. Optional không đồng nghĩa privacy-compatible

Một field optional recipientPhone làm parser cũ vẫn chạy nhưng consumer có thể ghi toàn payload vào logs/backups. Privacy review và output allowlist là gate riêng với schema registry compatibility.

### 33.4. Backfill cũng là processing

Script backfill SELECT * hoặc export table có thể tạo nhiều copies ngoài runtime; cần policy, owner, resource scope, logs, retention và cleanup.

### 33.5. DROP COLUMN không xóa old copies

Bản cũ có thể ở backups, warehouse, CDC events, objects, support tickets, model datasets và tracing. Cập nhật lineage/copy inventory và disposition theo policy.

## 34. Developer hướng dẫn cho Analytics, AI và RAG

### 34.1. Feature store và model training

Không tự dùng raw customer contact, support notes hay payment events để train AI chỉ vì service account đọc được. Cần purpose và approved training data contract, field projection, dataset snapshot/version, external provider recipient và retention.

### 34.2. Tool schemas hẹp

Support bot chỉ cần status nên dùng tool GetOrderStatus có tenant/record auth, không trao SQL_QUERY_ALL_TABLES hoặc database admin. Đừng tin prompt instruction như authorization boundary.

### 34.3. RAG current ACL

Trước khi đưa chunks vào prompt phải enforce current document/tenant/record rights. Embeddings, index entries, prompts và response cache là copies có sourceVersion/label/deletion lifecycle riêng.

### 34.4. Model weights và deletion

Xóa training file không chứng minh dữ liệu đã được loại khỏi model. Cần model impact review, retraining/unlearning/retirement decision khi có nghĩa vụ, với evidence rõ và không đưa ra cam kết vượt kỹ thuật.

### 34.5. Prompt injection từ dữ liệu

Retrieved docs và tool output có thể chứa text giả mạo yêu cầu gửi secrets hoặc bỏ checks. Developer giữ policy và IAM ở server/tool gateway, không để text bên ngoài thay quyền.

## 35. Cloud/SaaS access review cho development

### 35.1. Human và machine identities

Rà developer, contractor, guest, CI runner, service principal, OAuth integration, admin và break-glass. Mỗi identity có owner, purpose, environment và expiry/review trigger.

### 35.2. Effective permissions có nhiều đường

Nested groups, resource policies, role trust, signed URLs, SaaS local accounts và impersonation có thể mở quyền dù một role đã được gỡ. Không coi IdP group list là toàn bộ effective access.

### 35.3. Nonprod không đọc production mặc định

Một dev service account chỉ cần synthetic/staging data. Nếu cần production incident access, dùng JIT/time-boxed grant, scoped case và audit độc lập, không standing production admin cho cả team.

### 35.4. Restore/export privileges

Một user không READ primary DB vẫn có thể lấy raw data bằng backup restore, export warehouse hoặc log backend. Review các actions này riêng.

### 35.5. Cloud vendor thay đổi data recipient

Tăng quyền SDK/APM, chuyển exporter sang region mới hoặc bật public sharing là thay đổi data flow, cần governance review dù source code business không đổi.

## 36. Definition of Done và PR checklist

Feature chưa Done nếu UI hiển thị đúng nhưng backend còn gửi raw fields, logs có token hoặc deletion workflow bỏ qua cache.

### 36.1. Criteria

- [ ] Purpose/owner và data contract có evidence.
- [ ] Collection/response fields chỉ theo allowlist.
- [ ] Backend dùng DTO khác persistence entity.
- [ ] Tenant/record/field/access checks theo actor/action thực.
- [ ] Masked/raw/export là quyền riêng.
- [ ] Logs/errors/traces/metrics không lộ raw payload/secrets.
- [ ] Test dùng synthetic data và CI secrets được bảo vệ.
- [ ] Events/outbox/DLQ/consumer copies có retention.
- [ ] Correction/deletion/hold/backup/restore behavior được test.
- [ ] New provider/AI/SaaS recipient có approval.
- [ ] Negative cross-tenant/privacy regression tests pass.
- [ ] Rollback/incident path không bypass policy.
- [ ] Unknown gaps/exception owner và expiration rõ.

### 36.2. Reviewer nên hỏi

1. Field này thực sự cần để làm gì?
2. Có thể bỏ/derived/masked không?
3. Nhãn và nguồn có đáng tin?
4. Actor/tenant/record/field rights được check ở đâu?
5. Có copy/log/export/model/partner nào bị ảnh hưởng?
6. Khi xóa/sửa/hold có thể verify actual outcome không?
7. Test nào phát hiện regression hoặc bypass?
8. Có owner và policy version cho ngoại lệ không?

### 36.3. Review diff thực, không chỉ tên PR

Một PR “refactor serializer” có thể thêm raw field; “upgrade APM” có thể bắt request body. Reviewer kiểm actual outputs và config defaults, không chỉ source code chứa logger.

### 36.4. Temporary exception

Một rủi ro có thể cần time-boxed exception theo owner/approver/scope/mitigation và expiration. Không đặt TODO “privacy later” vô hạn hoặc tắt authorization test để pipeline xanh.

## 37. Chiến lược kiểm thử phân tầng cho data protection

Một test chỉ so JSON response ở happy path có thể bỏ lọt truy cập chéo tenant, raw data trong APM hoặc bản sao không bị xóa. Developer cần tests theo **contract, enforcement và lifecycle**.

### 37.1. Unit tests

- Field allowlist/DTO mapping cho từng operation.
- Null/absent/empty và default semantics của request.
- Masking profiles (không lộ raw), output variants.
- ABAC/RBAC/ReBAC policy logic với trusted attributes.
- Validation limits cho strings, arrays, enums, timestamps.
- Exception mapping sang safe error categories.
- Event factory không mang fields ngoài purpose.
- Retention rule resolution và hold decisions trong domain.
- State transitions deletion Pending/Held/Verified.
- Logger chỉ nhận bounded enum, không raw request.

### 37.2. Integration tests

- Repository query có tenant predicate, case assignment, record scope.
- JWT/OAuth audience/issuer và authenticated identity tới policy.
- DB RLS/column permissions nếu dùng.
- Cache keys và per-user/tenant isolation.
- API gateway/WAF/mesh request logging behavior.
- ORM/HTTP client/APM auto-instrumentation không capture PII.
- Kafka/outbox/DLQ payload minimization và ACL.
- SaaS/provider endpoints dùng sandbox, giới hạn external recipients.
- Actual object versions/backup restore với synthetic data.

### 37.3. Contract tests

- OpenAPI/JSON Schema/Proto/AsyncAPI versions và actual serialization.
- Producer field projection vs consumer expected fields.
- Optional field mới dù wire compatible vẫn qua privacy gate.
- Unknown enum/default/field, PATCH null/absent.
- Safe error contract, không echo raw offending values.
- Deprecation/migration old/new clients và events.

### 37.4. E2E và negative tests

- User tenant A không đọc/sửa/export dữ liệu tenant B.
- Support READ_MASKED không nhận raw field dù GraphQL yêu cầu.
- Guest/out-of-purpose request không thấy record.
- Service account dev không đọc production.
- Bulk export action bị deny khi chỉ có READ.
- Synthetic sensitive canary không xuất trong logs, APMS, CI artifacts.
- Source deletion/correction propagate tới cache/warehouse/index.
- Backup restore không re-serve deleted records.
- SaaS/partner copy ở Pending nếu chưa có evidence.

### 37.5. Positive tests bảo toàn Availability

Một hệ thống deny all có thể chặn leak nhưng làm dịch vụ ngừng hoạt động. Test người có đúng quyền vẫn làm được task, backup/recovery được kiểm soát vẫn phục hồi đúng policy và mandatory audit vẫn ghi nhận.

## 38. Java/JUnit: test output DTO không có trường nhạy cảm

Ví dụ dùng Jackson và JUnit, giả định class OrderStatusView đã có ở mục 10. Đây là **unit-level serialization check**, không thay HTTP integration/authorization tests.

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.OffsetDateTime;
import java.util.Set;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

public class OrderStatusViewContractTest {

    private final ObjectMapper mapper =
        new ObjectMapper().findAndRegisterModules();

    @Test
    void outputContainsOnlyApprovedProperties() throws Exception {
        OrderStatusView dto = new OrderStatusView(
            "ORDER_FAKE_123456",
            DeliveryStatus.IN_TRANSIT,
            OffsetDateTime.parse("2026-11-30T10:00:00Z")
        );

        JsonNode json = mapper.valueToTree(dto);

        Set<String> allowlist = Set.of(
            "orderRef", "status", "estimatedDeliveryAt"
        );
        var iterator = json.fieldNames();

        while (iterator.hasNext()) {
            String field = iterator.next();
            assertTrue(allowlist.contains(field),
                "Unapproved field: " + field);
        }

        assertTrue(json.hasNonNull("orderRef"));
        assertTrue(json.hasNonNull("status"));
        assertFalse(json.has("recipientPhone"));
        assertFalse(json.has("paymentCredential"));
        assertFalse(json.has("supportNote"));
    }
}
~~~

### 38.1. Vì sao unit test chưa đủ

Test này chỉ kiểm một DTO instance với một ObjectMapper cấu hình minh họa. Actual controller có thể dùng ObjectMapper khác, JSON View, custom serializer, GraphQL resolver, error handler hoặc direct entity return. Cần MockMvc/WebTestClient/HTTP E2E tests với config thực.

### 38.2. Thêm negative tenant tests

Một response có đúng ba fields vẫn vi phạm quyền nếu order thuộc tenant khác. Dùng synthetic tenants và cùng orderRef cố ý để bắt lỗi cache key/database scope, không dựa vào UUID randomness.

### 38.3. Không dùng production records trong fixtures

ORDER_FAKE_123456 và timestamps giả đủ để test serializer. Nếu thêm fake phone trong negative test, chọn marker không liên hệ người thật và chặn egress email/SMS.

### 38.4. Schema drift

Nếu developer thêm field vào OrderStatusView, test field loop phải fail. Phần check absent riêng giúp rõ forbidden categories, nhưng allowlist là lớp chung.

## 39. Pseudocode: E2E test hành trình dữ liệu và copy

~~~text
function verifyFeatureDataProtection(testScenario):
    synthetic = fixtures.createIsolatedTenantRecords({
        tenantA: true,
        tenantB: true,
        overlappingOrderRefs: true,
        fakeContactCanaries: true,
        syntheticSecrets: true
    })

    runApiRequestAs(tenantAActor, synthetic.allowedOrderA)

    response = testClient.get(
        "/v1/orders/" + synthetic.allowedOrderA.ref + "/status"
    )
    assertSchema(response.body, APPROVED_ORDER_STATUS_SCHEMA)
    assertNoForbiddenFields(response.body)

    denyResponse = testClient.getAs(
        tenantBActor,
        synthetic.allowedOrderA.ref
    )
    assertAccessDeniedOrNotVisible(denyResponse)

    assertRawExportDenied(
        supportMaskedOnlyActor,
        synthetic.allowedOrderA
    )

    assertNoSensitiveCanariesInAuthorizedSinks({
        gateway: true,
        application: true,
        apm: true,
        broker: true,
        dlq: true,
        ciArtifacts: true
    })

    assertAuditEventsPresentForRequiredActions()

    caseRef = deletionWorkflow.requestAndAuthorize(
        synthetic.allowedOrderA
    )
    impact = copyInventory.getAffectedCopies(caseRef)
    assertKnownCopiesHaveActionOrExplicitUnknown(impact)

    deletionWorkflow.executeApprovedActions(caseRef)

    isolatedRestore = restoreTest.fromApprovedSnapshot()
    isolatedRestore.applyCurrentTombstones()
    assertDeletedRecordNotServed(isolatedRestore)

    reportVerificationScopeAndUnknowns()
~~~

### 39.1. Test scope phải được mô tả rõ

Một scanner không có quyền đọc provider APM hoặc backup metadata không thể trả PASS. Cần đánh dấu UnknownCoverage và owner.

### 39.2. Negative + positive

Không chỉ assert deny; đảm bảo allowed actor nhận đúng profile, error logs vẫn có safe categories, audit mandatory có event, deletion job không xóa dữ liệu đang hold và restore vẫn phục vụ data hợp lệ.

### 39.3. Đừng dùng logs làm bằng chứng deletion duy nhất

Một event DELETE_SUCCESS chỉ chứng minh code báo trạng thái, chưa chứng minh cache/object/version/provider thực sự disposed. Cần actual readback và per-copy outcomes.

## 40. Threat model cho developer workflow

### 40.1. Những nguồn rủi ro chính

| Threat | Developer action dẫn tới rủi ro | Control/test |
|---|---|---|
| Excessive data collection | Thêm raw field “dự phòng” | Purpose/field review |
| BOLA/IDOR | Lookup theo ID không tenant | Tenant/record negative tests |
| Broken field authorization | Viewer được rawPhone | Field projection/action test |
| Mass assignment | Bind JSON thẳng entity | Input DTO/unknown-field tests |
| Cross-tenant join | JOIN orderRef thiếu tenantRef | SQL/data quality checks |
| Secret leak in git | Commit .env/key | Secret scan + revoke |
| PII in logs | log.info(entity) | Safe logger/source canaries |
| Raw payload in APM | Bật HTTP/DB tracing | Instrumentation config review |
| Unauthorized partner export | Webhook full entity | Recipient data contract |
| Event replay resurrection | Consumer bỏ tombstones | Replay/restore regression |
| Backup misconfiguration | Restore prod vào dev | Isolated restore + ACL |
| Shadow SaaS | IDE tool gửi raw snippets | Recipient governance |
| CI artifact exposure | Test failure in body | Synthetic fixtures/retention |
| Permission escalation | Deploy dưới privileged role | Trust/JIT/SoD |
| Data poisoning | Untrusted input vào model | Validation/source provenance |
| Prompt injection | AI tool đọc document như lệnh | Tool authorization separation |
| Over-retention | Không cleanup copies | Per-family schedules |
| False deletion claim | Mark Verified từ HTTP 200 | Actual provider evidence |
| Data re-identification | Hash phone và gọi anonymous | Linkability risk review |
| Audit loss | Sample mandatory audit | Durable audit channel |

### 40.2. C/I/A và business impact

Một request raw phone lộ ảnh hưởng Confidentiality; unauthorized paymentStatus PATCH ảnh hưởng Integrity; backup key destruction ảnh hưởng Availability. Threat model và test plan cần đánh giá cả ba.

### 40.3. Không dựa vào regex scanner duy nhất

PII scanner có false negatives trên free text, images, Unicode, encoded secrets và structured records. Mô hình mạnh hơn là field allowlist, source classification, output projection và policy.

### 40.4. Không tạo bản sao để xử lý bản sao

Khi điều tra, không dump mọi raw rows vào issue/chat/analytics để xem có gì bị ảnh hưởng. Dùng controlled refs, membership checks và scoped evidence.

## 41. CI/CD gates theo giai đoạn

~~~mermaid
flowchart TD
    A["Feature/PR change"] --> B["Data map and schema/field diff"]
    B --> C["Purpose, classification and owner review"]
    C --> D["Secret/IaC/dependency checks"]
    D --> E["Unit and contract tests"]
    E --> F["AuthN/AuthZ/tenant/field negative tests"]
    F --> G["Synthetic PII/log/APM canary tests"]
    G --> H["Messaging, retention and deletion checks"]
    H --> I{"Required gates pass?"}
    I -->|No| J["Block or approved time-bound exception"]
    I -->|Yes| K["Stage with synthetic probes"]
    K --> L["Runtime schema/policy/recipient drift checks"]
    L --> M["Evidence, owners and next review"]
~~~

### 41.1. Static checks

Secret scanners, SAST, IaC linters, DTO/contract diffs, dependency checks có thể phát hiện vấn đề sớm, nhưng không chứng minh runtime permissions và third-party telemetry.

### 41.2. CI test phải chạy với config phù hợp

Một Spring profile local tắt access logging không chứng minh production gateway/APM an toàn. Test actual staging/prod-like versions, event consumers và egress constraints.

### 41.3. Khi gate fail

Không tự bỏ field validation hoặc auth tests để merge. Đưa finding vào owner review; nếu exception hợp lệ, giới hạn scope, expiry, approval và compensating control.

### 41.4. Runtime monitoring sau deploy

Data labels/roles/vendor configs có thể thay ngoài source repo. Theo dõi new public links, OAuth scopes, unknown event fields, unexpected exports, retention drift và restored deleted records.

## 42. Monitoring theo vòng đời feature

| Chỉ số | Câu hỏi kỹ thuật | Không nên suy |
|---|---|---|
| % features có data map và owner | Coverage | Mọi field đã compliant |
| % fields có classification/purpose | Governance maturity | Unknown = Public |
| Unauthorized access attempts | Scope enforcement | Mọi truy cập sai đã bị log |
| Forbidden response fields | Data exposure regression | 0 alerts = 0 PII |
| Secret/PII canary leaks | Detection | Scanner bắt mọi dạng dữ liệu |
| Bulk export và external share | Recipient exposure | Export được phép cho mọi purpose |
| Unknown SaaS/provider copies | Observability gaps | Không có copies khác |
| Logs/APM forbidden attributes | Source minimization | Vendor chưa từng nhận dữ liệu |
| Synthetic test artifact retention | CI lifecycle | Mọi test artifact Public |
| Service accounts không có owner | IAM lifecycle | Account không sử dụng thì safe |
| Deletion/correction backlog | Disposition progress | Source DELETE là complete |
| Restore resurrection failures | Lifecycle quality | Backups vật lý đã bị xóa |
| Held/pending cases | Legal/technical gaps | Mọi hold là vô hạn |
| Security audit completeness | Accountability | Diagnostic sampling đủ |
| Exception expiry violations | Privilege creep | Tất cả exceptions hợp lệ |
| Schema/contract drift | Producer/consumer risk | Wire-compatible = privacy-compatible |

### 42.1. Không dùng metrics labels chứa raw identity

Phone, email, orderRef, customerRef hoặc full URL làm metric label có thể tạo index dữ liệu cá nhân và cardinality rất lớn. Dùng route template, bounded category, approved aggregation.

### 42.2. Coverage và confidence đi cùng metric

Nếu CI không truy cập được một log sink vì 403 hoặc scan thiếu pagination, report Unknown/Partial. Không làm mẫu số nhỏ đi để chỉ hiển thị “100% pass”.

### 42.3. Lỗi có thể chưa quan sát

Một số access logs/trace streams có sampling hoặc mất event do queue quá tải. “Không thấy action” không chứng minh action chưa xảy ra; audit bắt buộc có durability/coverage riêng.

## 43. Runbook khi developer phát hiện raw dữ liệu trong logs/code

### 43.1. Dấu hiệu

Secret scanner tìm thấy API key trong git history, hoặc synthetic canary phát hiện recipientPhone trong APM, hoặc unit test thấy OrderEntity được trả trên public endpoint.

### 43.2. Quy trình phản ứng

1. Xác định exact finding/field/source/action/time và classification.
2. Ngăn phát sinh mới: sửa logger/serializer/config hoặc giới hạn endpoint theo thẩm quyền.
3. Nếu credential thật bị lộ, kích hoạt credential rotation/revocation process, không in raw key vào ticket.
4. Map toàn bộ recipients: git clones, CI logs, APM, gateway, SIEM, support chat, exports, backups và external provider.
5. Kiểm tra scope và purpose theo data inventory/owner.
6. Thu thập metadata-only evidence, caseRef, commit/version và controlled artifactRef.
7. Áp permissions/retention/hold; tránh tự xóa evidence đang được bảo toàn hợp lệ.
8. Xử lý old copies bằng scoped deletion/restriction, provider requests và verified outcome.
9. Chạy regression với synthetic canary qua đúng leak path.
10. Điều chỉnh policy/CI guardrail/definition of done để lỗi không tái diễn.
11. Ghi pending/held/unknown và kết quả đã xác minh, không đóng báo cáo bằng khẳng định quá mức.

### 43.3. Không đưa raw sample vào chat để nhờ đánh giá

Một screenshot/log excerpt có thể tạo copy thứ cấp ở external tool. Dùng fake samples và controlled evidenceRef để người có quyền tra đúng kho.

### 43.4. Sửa source chưa xóa bản lịch sử

Một commit mới loại logger raw không tự thu hồi secret trong git history hoặc raw logs trong vendor backup. Incident scope cần có phần existing copies và actual disposal.

### 43.5. Khi không biết mức độ ảnh hưởng

Thể hiện Unknown, giao owner/next action và áp containment cần thiết. Không tự kết luận leak chưa từng được khai thác chỉ vì logs không thấy access.

## 44. Case study: refactor một tính năng giao hàng đang thu thập quá nhiều dữ liệu

### 44.1. Bối cảnh

Một đội phát triển ứng dụng giao hàng vận hành Order Service (Spring Boot), PostgreSQL, Redis, Kafka, Support SaaS, Partner Gateway, data warehouse, object storage, APM và backup vault. Product yêu cầu thêm màn hình “Xem trạng thái vận chuyển” và cảnh báo cho khách khi giao hàng chậm.

Bảng nguồn có các fields:

~~~text
orders:
  tenantRef
  orderRef
  status
  estimatedDeliveryAt
  recipientName
  recipientPhone
  shippingAddress
  customerRef
  paymentCredentialRef
  supportNote
  riskReviewFlag
  retentionPolicyRef
~~~

Mức nhạy cảm minh họa: status/estimatedDeliveryAt thuộc profile vận hành, contact fields Confidential, paymentCredentialRef Restricted và supportNote Unknown cho đến khi được phân loại. Không gán Public chỉ vì người dùng thường thấy trạng thái đơn.

### 44.2. Thiết kế ban đầu có vấn đề

- Controller trả OrderEntity trực tiếp, frontend chỉ render status.
- Repository SELECT * không có tenant predicate trong một nhánh fallback.
- Một mobile client có thể thêm includeAll=true để nhìn raw fields.
- Redis cache key chỉ theo orderRef, không mang tenant/scope.
- Event OrderUpdated chứa full entity gửi vào topic nhiều consumers.
- API gateway ghi raw URL và Authorization trong access logs.
- Khi lỗi partner, HTTP client logger in full request/response.
- Developer sao production table sang laptop để debug.
- CI build report đính kèm screenshots có customer data.
- Warehouse và RAG bot nhận supportNote vì dùng full event.
- DELETE customer row không cập nhật Kafka, Redis, warehouse, partner và backup restore gates.
- Dữ liệu trong logs/exports không có approved retentionRuleRef.

### 44.3. Khởi động bằng data map và owner review

Team ghi feature purpose “cho khách xem trạng thái”, approved output fields chỉ gồm orderRef/status/estimatedDeliveryAt và không cần recipientPhone/paymentCredentialRef/supportNote. Nếu cảnh báo giao hàng cần contact, tách workflow và kiểm recipient purpose/permission.

| Câu hỏi | Quyết định cho feature |
|---|---|
| Who | Verified customer/assigned support actor |
| Tenant scope | Từ trusted auth context |
| Record scope | Current ownership/case assignment |
| Data representation | Minimal status DTO |
| Can export raw? | Không theo action status-read |
| Event consumers | Chỉ approved status recipients |
| Logging | Route/status/duration/error category |
| Test data | Synthetic two-tenant fixtures |
| Cache | Per-scope isolation và expiry theo policy |
| Retention | Approved order/event/cache schedules |
| Deletion | Source plus downstream copy plan |
| Exceptions | Owner-reviewed, time-bound |

### 44.4. Phân tách ba API profiles

**CustomerStatusView** chỉ trả status/time; **SupportCaseView** cho phép support thấy data đúng case, masked contact khi đủ purpose; **DeliveryPartnerTask** có trường contact thực sự cần trong cửa sổ nhiệm vụ nhưng được cấp quyền riêng. Không dùng một endpoint JSON trả full entity để ba clients tự lọc.

### 44.5. Code changes

1. Tạo input DTO và response DTO allowlist.
2. Chuyển SQL sang select đúng columns, filter tenant và record authorization.
3. Dùng server-side output mapping; bỏ includeAll hoặc yêu cầu action có thẩm quyền riêng.
4. Thay cache keys theo verified scope và reauthorize trên read nếu cần.
5. Tạo minimal event schema mới, version/migrate consumers và dừng full entity events.
6. Tắt raw gateway/HTTP client/ORM/APM payload captures, dùng safe structured log.
7. Dùng synthetic data thay production dump trên laptop và trong CI.
8. Cập nhật lineage/copy ledger cho warehouse, partner, Redis, DLQ, backups và RAG.
9. Thêm correction/deletion workflows với actual per-copy outcomes và restore tombstones.
10. Đưa checks vào CI, staged rollout, runtime drift và owner attestation.

### 44.6. Kịch bản kiểm thử

- User cùng tenant nhưng không có record assignment bị deny.
- Hai tenants có cùng orderRef giả, vẫn không cache chéo.
- API response chỉ có status fields; query includeAll không mở dữ liệu.
- READ_MASKED không thể gọi raw export.
- Unknown fields ownerRole/paymentStatus trong POST bị từ chối.
- Event topic không chứa phone/address/paymentCredential.
- Kafka consumer replay bị chặn với synthetic tombstone.
- APM/gateway/test logs không chứa fake secret markers.
- Backup restore test không phục vụ deleted synthetic order.
- Support user vẫn có quyền xem đúng case sau refactor.

### 44.7. Kết quả cần báo cáo

Có thể báo “đã kiểm thử và xác minh không có forbidden fields trong các HTTP/event/log paths được liệt kê, và mỗi copy trong scope có trạng thái xử lý rõ”. Không tuyên bố toàn bộ historical exports hoặc external copies đã xóa nếu chưa có provider evidence.

### 44.8. Trade-off phải ghi rõ

Một vài queries sẽ cần thêm round trip thay vì đẩy full entity; có thể tăng latency. Cần đo SLO/performance nhưng không mặc định “performance” cho phép chia sẻ raw data vô hạn. Dùng caching có policy, materialized minimal read models và batch authorization được kiểm soát.

## 45. Workflow hằng ngày dành cho developer

Để biến hướng dẫn thành thói quen, developer có thể đi theo chu kỳ **Before coding → While coding → Before merge → After deploy**.

### 45.1. Before coding

1. Nhận ticket và xác nhận purpose/user/recipient.
2. Liệt kê trường thật sự cần và nhãn từ trusted catalog.
3. Vẽ data map từ source tới output/copies.
4. Xác nhận actions READ/UPDATE/EXPORT/DELETE theo tenant/record/field.
5. Chọn synthetic test fixtures, nonprod rights và review owner.
6. Đánh dấu Unknown policy/hold/retention để được duyệt.

### 45.2. While coding

1. Input DTO allowlist và strict validation.
2. Query projection + record/tenant authorization sớm.
3. Output DTO và field masking backend theo profile.
4. Event payload tối thiểu, no full ORM entity.
5. Safe logger/exception categories, không raw bodies/credentials.
6. Secrets manager/short-lived credentials theo môi trường.
7. Copy lifecycle cho caches/exports/backup/CI artifacts.
8. Viết tests thuận, nghịch và synthetic canary ngay cùng code.

### 45.3. Before merge

1. Review diff của API schemas, role trust, log configs và dependencies.
2. Test BOLA/BOPLA, mass assignment, cross-tenant cache, raw export.
3. Kiểm HTTP/event outputs và observability sinks.
4. Xác minh no production secrets/test data trong repo và CI.
5. Cập nhật record family retention và deletion impact.
6. Lấy data owner/security approval nếu thay nhãn, purpose, external recipient hoặc raw access.

### 45.4. After deploy

1. Quan sát actual contract fields, policy version và API error categories.
2. Kiểm telemetry/provider/IAM không drift so với staged config.
3. Theo dõi unauthorized attempts và forbidden field findings.
4. Kiểm cleanup của preview/test assets và temporary diagnostic capture.
5. Đánh giá pending/held/unknown copies khi lifecycle thay đổi.
6. Ghi evidence và next review trigger; không đóng khi chỉ có change request Accepted.

## 46. Ma trận kiểm thử Developer guidance

| Tình huống | Kết quả mong đợi |
|---|---|
| Ticket thiếu purpose | Owner review, không default collect-all |
| Field chưa có classification | Unknown/restrict và escalate |
| Client gửi phone ngoài approved request | Reject/ignore theo contract an toàn |
| Request thêm ownerRole=ADMIN | Không mass assignment |
| PATCH field absent | Không xóa nhầm |
| PATCH null | Theo explicit semantics |
| DTO trả ORM entity có phone | Test fail |
| New optional sensitive field | Privacy/recipient review |
| SQL SELECT * | Flag/approved justification |
| SQL query không tenant predicate | Cross-tenant negative test fail |
| Support agent xem case không assigned | Denied |
| User tenant A đọc order tenant B | Denied |
| GraphQL nested field raw | Field authorization fail |
| Mobile request includeAll=true | Không mở raw |
| Viewer READ masked gọi EXPORT raw | Denied |
| Cache key chỉ theo orderRef | Cross-tenant regression |
| Masking chỉ CSS | Raw network payload detected |
| Phone hash coi Anonymous | Linkability review |
| Aggregate nhóm rất nhỏ | Inference/declassification review |
| Unknown free-text supportNote | Conservative handling |
| Event dùng OrderEntity | Contract privacy fail |
| Broker subscriber ngoài scope | Denied |
| Event key chứa phone | Fail |
| DLQ deserialize error log full body | Fail |
| Replay sau source deletion | Current tombstone gate |
| Out-of-order events cập nhật sai status | Version/order handling |
| Exception.getMessage chứa SQL values | Safe error category |
| HTTP gateway log raw URL query | Fail privacy gate |
| APM span chứa Authorization | Fail canary |
| ORM bind logging trong production | Fail |
| Metric label dùng customerRef | Fail cardinality/PII |
| Audit bắt buộc bị trace sampling | Fail audit completeness |
| Git commit chứa API key | Block, rotate/revoke incident |
| .gitignore sau commit secret | Vẫn cần history/clone handling |
| Test fixture gửi email tới người thật | Sandbox/egress violation |
| Test snapshot từ prod chưa duyệt | Block copy |
| 1% production sampling giữ raw contacts | Không được coi anonymous |
| Pseudonymized data có lookup map mở | Access/linkability violation |
| Remote dev container mount prod data | Review/deny |
| CI logs in environment secrets | Fail |
| CI artifact là screenshot customer | Fail |
| SaaS AI assistant nhận raw supportNote | Recipient violation |
| Bot dùng SQL_QUERY_ALL_TABLES | Tool scope fail |
| RAG index trả chunk sai tenant | Retrieval ACL fail |
| Service account dev đọc prod | IAM/env fail |
| Terraform tái cấp grant đã gỡ | Drift detected |
| Operator có quyền restore raw backup | Privileged action review |
| Customer DELETE source row | Downstream impact required |
| Cache eviction thành công, warehouse còn | Partial, không Verified |
| External provider báo xóa nhưng thiếu evidence | Recipient-reported/Pending |
| Active legal hold | Không destructive disposal trong scope |
| Hold release | Re-evaluate schedule/permissions |
| Backup restore hồi sinh record | Restore gate fail |
| Tombstone xóa quá sớm | Lifecycle regression |
| Schema migration backfill full raw table | Scope/copy review |
| Model training CSV đã xóa | Không tự báo model unlearned |
| Scanner pipeline bị 403 | Unknown coverage |
| Test suite chỉ happy path | Không đủ authorization assurance |
| System deny all và audit tắt | Positive/availability/audit fail |
| Incident screenshot chứa PII | Evidence handling incident |
| Review exception quá hạn | Overdue remediation |
| Rollback bật endpoint full entity | Privacy regression fail |
| New APM SDK tự capture bodies | Config/recipient review fail |
| Runtime version khác CI | Drift/effective state review |

### 46.1. Test matrix không thay threat model

Một team cần ưu tiên cases theo actual data categories, trust boundaries và business impact. Thêm tests phù hợp như regulated data, geolocation, minors hoặc export restrictions khi system thực có dữ liệu đó; không tự giả định chúng tồn tại.

### 46.2. Positive tests quan trọng

Người dùng có quyền vẫn nhận status, delivery tasks hợp lệ vẫn hoạt động và recovery có kiểm soát vẫn khả dụng. “Không cho ai xem dữ liệu” là giải pháp gây mất chức năng, không phải minimization đúng mục đích.

### 46.3. Báo coverage rõ

Nếu provider SaaS không expose local account grants hoặc CI không kiểm hết gateway logs, ghi Unknown. “Không thấy canary” chỉ có nghĩa ở paths/sinks đã quét.

## 47. Anti-patterns dành cho developer

| Anti-pattern | Tác hại | Cách thay |
|---|---|---|
| Thu mọi field để dùng sau | Purpose drift/overcollection | Field allowlist theo task |
| Serialize ORM entity | Raw field mới tự lộ | Output DTO riêng |
| Dùng frontend để quyết định quyền | Browser nhận raw data | Backend field auth |
| SELECT * và lọc cuối | Data vào memory/logs | Early SQL projection |
| TenantRef từ request là authority | BOLA/cross-tenant | Verified auth context |
| Role Reader đủ cho raw export | Overprivilege | Separate export action |
| Generic PATCH cập nhật entity | Mass assignment | Explicit mutation DTO |
| Hash phone = anonymous | Linkability | Risk review/controlled IDs |
| Free-text ghi chú mặc định | Secrets/PII không kiểm | Purpose/categorized inputs |
| API status endpoint trả address | Overfetching | Minimal status profile |
| Event phát full entity | Multi-consumer PII leak | Minimal event schema |
| DLQ log full payload | Secondary uncontrolled copy | Safe eventRef/error category |
| Một TTL cho mọi bảng/copies | Sai retention/hold | Per-family schedule |
| Source DELETE = xóa tất cả | Warehouse/backup còn | Copy ledger/actual results |
| Restore backup rồi serve ngay | Resurrect deleted records | Tombstone/ACL restore gate |
| UI masking là security boundary | Raw in network | Server projection |
| Test bằng raw production dump | Nonprod exposure | Synthetic data |
| Lấy 1% prod và gọi anonymized | Vẫn raw | De-identification review |
| Commit .env rồi xóa | Git clones/history còn | Rotate/incident response |
| Chụp màn hình prod cho PR | Uncontrolled evidence | Fake screenshot |
| Log request cho dễ debug | Tokens/PII in SIEM | Structured safe categories |
| Dùng APM defaults không review | Auto-captured body/SQL | SDK config/CI canaries |
| AI tool toàn quyền DB | Raw overexposure | Scoped tool/action schema |
| Dùng prompt thay authorization | Prompt injection | Server policy enforcement |
| Test chỉ HTTP 200 | Không bắt BOLA/BOPLA | Negative tests |
| 100% tests pass = compliance | Unknown providers/coverage | Runtime verification |
| Auto revoke mọi DR role ít dùng | Recovery outage | Owner/risk review |
| Xóa shared KMS key để revoke | Availability loss | Scoped IAM/key policy |
| Reviewer tự approve admin exception | SoD failure | Independent review |
| Không xét copies sau rollback | Old sensitive exports còn | Migration/lifecycle review |
| Vendor API Accepted = xóa Verified | Sai evidence | Provider readback/limitations |

## 48. Bài tập tình huống dành cho người học

### A — Feature chỉ cần trạng thái nhưng API trả phone

**Câu hỏi:** Vì sao “frontend không hiển thị” vẫn vi phạm minimization?

**Gợi ý:** Browser/client/cache đã nhận raw. Sửa DTO và backend field projection, thêm response contract tests.

### B — Database query đã có tenantRef nhưng cache không có

**Câu hỏi:** Vì sao vẫn có nguy cơ cross-tenant?

**Gợi ý:** Cache key/authorization phải xét verified scope; recordRef có thể trùng/được suy ra giữa tenants.

### C — Ticket yêu cầu lưu supportNote để sau này train AI

**Câu hỏi:** Có thể thêm field vào event không?

**Gợi ý:** Không tự approve. Purpose mới, unstructured classification, recipient/training governance và data contract review.

### D — Unit test passing nhưng gateway APM ghi raw request

**Câu hỏi:** Thiếu lớp kiểm tra nào?

**Gợi ý:** E2E synthetic canary qua gateway/HTTP client/APM/collector, SDK config/recipient review.

### E — Developer tải CSV production vào laptop

**Câu hỏi:** Tại sao không chỉ “xóa file khi xong”?

**Gợi ý:** Có copies trong Downloads, sync, IDE, backups, logs và thiếu authorization; dùng synthetic/controlled remote environment.

### F — Dev thêm ownerRole vào DTO request

**Câu hỏi:** Rủi ro?

**Gợi ý:** Mass assignment và privilege escalation, strict whitelist, service authorization.

### G — Event schema optional phone được thêm nhưng registry báo compatible

**Câu hỏi:** Có nên merge?

**Gợi ý:** Wire compatibility khác privacy/recipient compatibility; field owner phải duyệt, consumer copies cần xét.

### H — Số điện thoại đã hash trong test snapshot

**Câu hỏi:** Snapshot có tự thành anonymous?

**Gợi ý:** Hash có thể brute-force/link; xem mapping, auxiliary attributes, retention và access.

### I — Partner cần raw address cho một delivery task

**Câu hỏi:** Có cấm mọi raw sharing không?

**Gợi ý:** Không. Có thể có approved purpose, scoped partner/task/time-limited action và evidence; không broadcast rộng.

### J — Support agent được READ_MASKED nhưng gọi raw EXPORT

**Câu hỏi:** Tại sao cần quyền riêng?

**Gợi ý:** Export tạo copy mới và khác need-to-know; authorize theo action/field/purpose và audit.

### K — Deletion event đã phát nhưng DLQ chứa event cũ

**Câu hỏi:** Có thể báo data đã xóa?

**Gợi ý:** Chưa. Reconcile retained message/outbox/DLQ, current tombstones, actual per-copy outcomes.

### L — Backup đang hold được restore lên staging

**Câu hỏi:** Điều gì phải diễn ra trước khi serving?

**Gợi ý:** Isolation, current deletion registry, ACL/labels, hold/purpose và verification gates.

### M — Secret đã xóa khỏi git HEAD

**Câu hỏi:** Đã xử lý xong?

**Gợi ý:** Không. History/clones/CI logs và credential revoke/rotate, evidence/copy cleanup.

### N — AI assistant được quyền xem toàn repository kèm test fixtures

**Câu hỏi:** Developer nên làm gì?

**Gợi ý:** Review tool permission/recipient, chỉ dùng synthetic data, không paste raw secrets/PII, hạn quyền và audit.

### O — Security audit bị trace sampling làm mất 90% events

**Câu hỏi:** Tối thiểu hóa đúng chưa?

**Gợi ý:** Tối thiểu fields nhưng giữ completeness theo audit obligations, tách khỏi diagnostic sampling.

### P — CI không phát hiện PII vì scanner mất quyền truy cập log sink

**Câu hỏi:** Có thể báo pass?

**Gợi ý:** Không. UnknownCoverage, sửa connector, owner và next step.

## 49. Checklist tổng hợp Developer guidance

### 49.1. Trước khi viết feature

- [ ] Đã xác định business purpose và approved recipient.
- [ ] Data map có source, field, nhãn, tenant scope và downstream copies.
- [ ] Có data owner/steward/policy version cho sensitive fields.
- [ ] Đã hỏi có thể bỏ/derived/masked thay raw không.
- [ ] Retention/hold/deletion rules đã được xác định theo record family.
- [ ] Test plan mặc định dùng synthetic fixtures.
- [ ] Unknown/điểm cần approval được ghi rõ trước khi production processing.

### 49.2. Trong code

- [ ] Request/response DTO không là ORM entity.
- [ ] Input fields allowlisted và bounded validation.
- [ ] Tenant/record/field/action authorization ở backend.
- [ ] SQL query lọc sớm và chỉ chọn cột cần.
- [ ] Masking/reveal/export được enforce theo server permissions.
- [ ] Event/outbox/DLQ không tự chứa full business object.
- [ ] Không log raw body, headers, tokens, SQL bind values, exception text.
- [ ] Metrics/traces dùng bounded categories và controlled refs.
- [ ] Secrets từ approved mechanism, không commit/git/chat/CI logs.
- [ ] Cache keys, exports, message consumers có scope và lifecycle.

### 49.3. Trong development và testing

- [ ] Local/dev/staging có IAM tách biệt và không dùng production creds.
- [ ] Test fixtures/generators không gửi email/SMS thật.
- [ ] Production-like datasets chỉ với approval và de-identification review.
- [ ] IDE, remote container, screenshots, heap dumps được kiểm soát.
- [ ] CI artifacts, test reports, previews có TTL/permissions.
- [ ] Contract tests phát hiện fields ngoài schema.
- [ ] Negative tenant/BOLA/BOPLA/mass-assignment tests pass.
- [ ] Synthetic secret/PII canaries kiểm API/gateway/APM/event/log sinks.
- [ ] Positive tests chứng minh chức năng/availability và audit vẫn hoạt động.
- [ ] CI reports nêu rõ connector coverage và Unknown.

### 49.4. Trong deploy và vòng đời

- [ ] Schema/API/event changes được impact/privacy review.
- [ ] New SDK/AI vendor/SaaS tool được duyệt theo recipients và scopes.
- [ ] Staged rollout có runtime drift monitoring.
- [ ] Copy ledger bao gồm cache, logs, warehouse, export, backups, test và AI.
- [ ] Retention jobs/hold exceptions có owner và evidence.
- [ ] Correction/deletion propagate theo actual copy membership.
- [ ] Provider Accepted và Verified được phân biệt.
- [ ] Restore/replay áp current tombstones và ACL.
- [ ] Break-glass/recovery có bảo vệ, không bị xóa tùy tiện.
- [ ] Exceptions time-bound có approver, scope, expiry và next review.

### 49.5. Khi review/incident

- [ ] Mọi field mới trả lời được “vì sao cần”.
- [ ] Reviewer kiểm actual code/config/output, không chỉ ticket title.
- [ ] Không paste raw production data vào AI/chat/issue.
- [ ] Mọi raw spill có source fix, recipient/copy inventory và incident evidence.
- [ ] Security audit đầy đủ theo policy và diagnostic logs tối thiểu.
- [ ] Đã báo các kết quả Verified, Pending, Held, Unknown đúng thực tế.
- [ ] Có postmortem/guardrail khi lỗi tái phát.
- [ ] Không tự coi STEP 4 tạo bài học là Content QA hoặc production acceptance.

---

**Điểm cần ghi nhớ:** **Developer guidance** trong bảo vệ dữ liệu là cách làm việc nhất quán từ ticket đến code, test, CI/CD và vận hành: **biết field nào cần, lấy từ nguồn có thẩm quyền, áp classification/purpose, chỉ nhận/trả đúng profile, kiểm quyền theo tenant/record/action và giảm dữ liệu ngay trước mọi boundary**. Test data nên **synthetic theo mặc định**; local workspace, git, logs, traces, events, DLQ, exports, backups, SaaS và AI tools đều là những nơi có thể tạo bản sao phải quản trị. **Masking ở UI, schema validation, encryption, sampling và retention ngắn không thay thế việc ngăn thu thập/chia sẻ thừa.** Khi cần xóa/correction, chỉ kết luận **VERIFIED trong phạm vi có bằng chứng thực**, phân biệt Pending/Held/Unknown và kiểm tra restore/replay để dữ liệu không hồi sinh. Một developer hiệu quả không chỉ làm tính năng chạy, mà còn để lại **hợp đồng dữ liệu, negative tests, owner, policy version và evidence** đủ rõ để team sau bảo trì an toàn.






