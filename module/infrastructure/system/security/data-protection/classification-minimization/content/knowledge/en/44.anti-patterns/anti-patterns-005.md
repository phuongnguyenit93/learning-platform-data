# Label nhưng không có control

Trong chương **Anti-pattern** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, **“Label nhưng không có control”** mô tả một lỗi kiến trúc và vận hành: tổ chức đã kiểm kê, gắn nhãn nhạy cảm cho dữ liệu, chẳng hạn Public, Internal, Confidential hoặc Restricted, nhưng **không có quy tắc và điểm thực thi đáng tin cậy biến nhãn thành hành vi bảo vệ cụ thể**. Hệ thống có thể hiển thị huy hiệu Restricted trên dashboard trong khi API vẫn trả số điện thoại gốc cho mọi tài khoản đã đăng nhập, service account có thể xuất CSV hàng loạt, logging pipeline ghi body nguyên văn, cache/search index không kế thừa quyền, hoặc backup/AI index giữ bản sao không có retention.

Ngữ cảnh của module là **thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm đến xác định mục đích sử dụng và phạm vi chia sẻ; áp dụng masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời**. Vì vậy, một label chỉ có giá trị vận hành khi **được liên kết với purpose, actor, action, recipient, data field/record, nghĩa vụ lifecycle, policy version và enforcement thực tế**. Nhãn có thể hỗ trợ điều kiện ra quyết định, nhưng không tự bảo đảm kiểm soát.

Ví dụ xuyên suốt: hệ thống theo dõi giao hàng có bảng orders; recipientPhone được phân loại Confidential và paymentCredentialRef thuộc Restricted theo taxonomy minh họa. Một API cho khách xem trạng thái đơn chỉ cần orderRef, deliveryStatus và estimatedDeliveryAt. Hệ thống hiển thị nhãn Confidential cạnh phone ở công cụ quản trị, nhưng controller trả nguyên OrderEntity bao gồm recipientPhone, paymentCredentialRef và supportNote. Reviewer đọc catalog rồi tích “Classification complete”; trong thực tế một người được quyền xem trạng thái có thể đọc dữ liệu nằm ngoài purpose. Đó là **label-only security** — có vẻ được quản trị nhưng data plane chưa được bảo vệ.

> **Nguyên tắc cốt lõi:** Label là **input của policy**, không phải bản thân enforcement. Cần nối **trusted classification → purpose/recipient/action → decision point → enforcement point → effective access/representation → verification/evidence → correction**. Không được suy “có nhãn = được bảo vệ” từ cột metadata, biểu tượng UI, tuyên bố của nhà cung cấp hoặc việc DLP scanner không báo lỗi.

Mọi tên policy, mức nhãn, vai trò, thời hạn và code trong bài là **minh họa**, không có threshold hay bộ controls mặc định áp dụng cho mọi tổ chức. Data owner, security/privacy, records, application và platform owners phải phê duyệt thiết kế phù hợp nghĩa vụ thực. SPECIAL_NOTE được giao rỗng, do đó bài không tự đặt thêm ràng buộc bên ngoài phạm vi được cung cấp.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Diễn giải anti-pattern “label nhưng không có control”, dấu hiệu nhận biết và những kết luận dễ sai trong kiểm toán.
2. Phân biệt data label, classification decision, purpose, policy rule, PDP, PEP, guardrail, authorization, masking, DLP, encryption, monitoring và audit.
3. Phân tích các failure modes: **decorative tag, fail-open, stale label, inheritance broken, missing policy binding, wrong actor/action, missing field granularity, bypass qua export/log/AI/copy**.
4. Thiết kế bảng ánh xạ **label × actor × action × purpose × recipient × representation × lifecycle** không nhầm nhãn với quyền.
5. Chỉ ra enforcement bắt buộc trong input collection, DB query, API output, event broker, ETL/export, logs/APM, SaaS, AI/RAG, nonproduction và backup/restore.
6. Đánh giá nhãn Unknown, proposed, inherited, conflicted, overridden, stale và label downgrade theo provenance, policy version và reviewer authority.
7. Xây hệ thống **Policy Decision Point (PDP)** và **Policy Enforcement Points (PEP)** có fail-safe behavior, đặc biệt ở high-risk contexts.
8. Thực hành chống BOLA/IDOR, cross-tenant leakage, mass assignment, direct object export và caching không theo quyền.
9. Tạo policy contract YAML/JSON, SQL/PostgreSQL metadata, Java/Spring Boot service/controller skeleton, Mermaid diagrams và test logic.
10. Thiết kế negative/positive integration tests để chứng minh dữ liệu thực bị chặn/masked/omitted đúng profile.
11. Theo dõi metrics **labeled-but-unenforced, control coverage, policy drift, Unknown, denied attempts, DLP findings, copies, deletion/retention outcomes**.
12. Tạo remediation plan, incident runbook và reviewer checklist có bằng chứng, tránh đóng ticket chỉ vì đã gắn nhãn.

## 2. Định nghĩa đúng: label chỉ là metadata

**Data label** là thuộc tính mô tả hoặc chỉ dẫn phân loại, ví dụ “trường này chứa thông tin liên hệ nhạy cảm”, “tài liệu này có hạn chế chia sẻ” hoặc “dataset này cần xử lý theo retention rule”. Nhãn thường nằm trong data catalog, schema registry, DB column metadata, object tags, document labels hoặc policy store.

**Control** là cơ chế **thay đổi hành vi thực tế**: cấm người không có quyền đọc, trả masked representation cho vai trò phù hợp, loại field khỏi response khi không cần, hạn export, kiểm egress recipient, bảo vệ secret trước khi log, xóa theo schedule hoặc áp hold, hạn truy xuất backup và chứng minh hiệu lực.

| Thành phần | Chức năng | Có bảo vệ dữ liệu nếu đứng một mình? |
|---|---|---|
| Nhãn Confidential | Mô tả sensitivity | **Không** |
| Icon Restricted trên UI | Hiển thị nhận thức | **Không** |
| Catalog label policy | Khai báo nhãn được gán như thế nào | Chưa chắc |
| Data owner approval | Xác nhận taxonomy/purpose/scope | Chưa thực thi kỹ thuật |
| PDP decision | Cho phép/từ chối/chọn representation theo context | Cần PEP tiêu thụ quyết định |
| PEP | Chặn/mask/omit tại API, DB, export, logs, storage | Có thể, nếu đúng ranh giới |
| IAM/ABAC/RBAC | Giới hạn actor/action/resource | Cần kiểm effective rights |
| DLP | Phát hiện/chặn egress ở channel được hỗ trợ | Không bao phủ toàn hệ thống |
| Encryption | Bảo vệ nội dung trong transport/storage | Không thay minimization/authorization |
| Retention/deletion job | Xử lý data lifecycle theo policy | Cần copy/hold/restore verification |
| Runtime test/monitor | Chứng minh hành vi trong scope | Không thay enforcement |

### 2.1. Ví dụ label-only

Một bảng order_events có metadata sensitivityLabel=Restricted, nhưng consumer mọi team đều được subscribe topic; raw phone nằm ở message key và value. Nhãn **đúng** nhưng không có topic ACL, payload field projection, consumer-specific contract và DLP/retention controls tương ứng.

### 2.2. Ví dụ control có policy binding

Backend xác minh customer chỉ được xem đơn thuộc identity/tenant của mình, projection chỉ đọc 3 fields cần, serializer dùng response DTO allowlist, export dùng quyền khác, logs metadata-only; test xác nhận phone không xuất hiện ở success/error paths. Nhãn góp phần xác định action/representation, còn **PEP** mới bảo vệ ranh giới.

### 2.3. Nhãn có thể đúng nhưng kiểm soát vẫn không đủ

Một phone Confidential có thể được phép trong courier task active, nhưng không ở customer status API; cùng một field có **nhiều hành động/recipient** khác nhau. Không thể suy “Confidential → mask tất cả” hoặc “Confidential → cho mọi employee đọc”.

### 2.4. “Mã hóa rồi” không giải quyết anti-pattern

TLS, encryption at rest hoặc secret vault bảo vệ vài threat surfaces; một API có quyền giải mã rồi trả raw data cho actor sai vẫn là lộ dữ liệu. Privacy minimization và policy enforcement cần độc lập.

## 3. Các dấu hiệu hệ thống đang label-only

Dấu hiệu cần kiểm, không tự kết luận chỉ từ screenshot:

1. Data catalog có nhãn nhưng không có bảng **policy-to-PEP mapping**.
2. Service/controller trả entity trực tiếp, thiếu response profile theo actor/action.
3. Nhãn object/database không ảnh hưởng query, SQL SELECT * hoặc file export.
4. Chỉ có frontend blur/hide; network JSON vẫn chứa raw field.
5. DLP mới chạy ở email, trong khi Kafka, HTTP, logs, cloud drive và AI tool output không có kiểm tra.
6. Service account được SELECT/EXPORT mọi dữ liệu mà nhãn Restricted chỉ nằm trong wiki.
7. Cloud object gắn tag Confidential nhưng bucket policy/public link vẫn mở.
8. Nhãn không được kế thừa qua CDC, batch ETL, cache, warehouse, CSV, PDF, RAG chunks hoặc backups.
9. Khi classifier lỗi/Unknown, application vẫn mặc định Public hoặc allow.
10. Label downgrade/override không cần approver, lý do, expiry hoặc audit.
11. Logging/APM/trace exception ghi nguyên payload vì “chỉ dùng nội bộ”.
12. Retention/hold/deletion schedules không có actual enforcement ở data copies.
13. Metrics báo “100% sources classified” nhưng không đo quyền truy cập hay fields còn dư.
14. Test chỉ xác nhận tồn tại nhãn, không thử đọc sai quyền/cross-tenant.
15. Audit ticket đóng theo trạng thái “label assigned” mà không có runtime readback.

### 3.1. Một dấu hiệu có thể có nhiều nguyên nhân

API trả raw phone không luôn là bug nếu actor và purpose được phê duyệt. Muốn xác nhận anti-pattern cần đối chiếu data owner, purpose, tenant, current policy và actual PEP behavior.

### 3.2. Đừng xem Zero DLP alerts là minh chứng

Detector có thể mất quyền, không hỗ trợ file, scan hết quota hoặc đang cấu hình monitor-only. Zero findings không tương đương zero exposure.

### 3.3. Thiếu nhãn không được biến thành sai lệnh allow

Một label state Unknown có thể phải chặn raw export hoặc chuyển sang human review theo approved risk policy; không tự gắn Public hoặc suppress để code thuận tiện.

## 4. Mô hình bảo vệ chuẩn: classification → decision → enforcement → evidence

~~~mermaid
flowchart TD
    A["Trusted data inventory and label provenance"] --> B["Purpose + necessity + recipient policy"]
    C["Verified actor, resource, action and tenant context"] --> D["Policy Decision Point"]
    B --> D
    A --> D
    D --> E{"Decision + obligations"}
    E -->|Deny| F["PEP rejects access/egress"]
    E -->|Masked| G["PEP returns approved masked representation"]
    E -->|Minimal allow| H["PEP projects only necessary fields"]
    E -->|Review| I["PEP blocks or quarantines per approved rule"]
    F --> J["Metadata-only audit and verification"]
    G --> J
    H --> J
    I --> J
    J --> K["Monitor drift, missing coverage, copies and reviews"]
    K --> A
~~~

### 4.1. Nơi nào là PDP?

PDP có thể là authorization policy service hoặc logic policy đáng tin được triển khai trong app; nó cần trusted actor attributes, resource labels, purpose, action, state/time, recipient và policyVersion. Không nhận claim label=Public do client tự gửi.

### 4.2. Nơi nào là PEP?

PEP là nơi **thực hiện** quyết định: API gateway/backend method, SQL row/column filter, broker producer/consumer boundary, export worker, cloud IAM, object access, log instrumentation, AI retrieval gateway, backup restore service và deletion pipeline.

### 4.3. Mất PEP = label không hiệu lực tại boundary đó

Một PDP trả DENY nhưng controller vẫn serialize entity là enforcement failure. Tương tự, catalog cập nhật Restricted nhưng Kafka producer không dùng field allowlist thì data stream còn lộ.

### 4.4. Quyết định có thể mang obligations

Ngoài ALLOW/DENY, policy có thể yêu cầu OMIT_FIELDS, MASK_FIELDS, RESTRICT_EXPORT, SET_RETENTION, AUDIT_ACTION, NO_EXTERNAL_RECIPIENT, REQUIRE_REVIEW. Application phải đảm bảo obligations không bị bỏ qua khi xử lý response.

### 4.5. Evidence không thay thế enforcement

Log “access denied” chỉ là tuyên bố; phải kiểm actual HTTP/database/object read có bị chặn. Ngược lại, việc deny đúng 1 path không chứng minh mọi bypass paths đã bị chặn.

## 5. Threat model: ai có thể đi đường vòng nhãn?

Đối tượng đáng xem không chỉ external attacker mà gồm người dùng hợp lệ, operator, background services, vendors và tools có quyền rộng.

| Actor/entry point | Lối bypass | Cần kiểm gì |
|---|---|---|
| Authenticated customer | Đổi orderRef/tenantRef trong URL | BOLA/IDOR, record-scoped backend check |
| Support operator | Bulk export hoặc reveal raw | EXPORT_RAW tách READ_MASKED |
| Internal microservice | Gọi trusted endpoint với broad service identity | Purpose/audience/resource scope |
| Data analyst | Query raw table thay approved view | DB row/column grants và query audit |
| ETL runner | SELECT * rồi dump staging | Source projection và staging copy guard |
| Kafka consumer | Subscribe topic có full raw entity | Topic ACL, event field schema, headers/key |
| Cloud operator | List/download object with tag Restricted | IAM/resource policies, effective access |
| CI developer | Download production snapshot | Nonprod copy approval, synthetic default |
| Observability vendor | Full request/response capture | Collector SDK/gateway sink allowlist |
| AI agent/tool | Tool call broad SQL/CSV retrieval | Server tool authorization + RAG ACL |
| Backup/DR operator | Restore old labeled data with wrong ACL | Restore gates, hold/tombstones |
| External processor | Keep exported CSV after link revoked | Recipient copy ledger/disposition |

### 5.1. Misuse without malice

Developer có thể tạo một debug log hoặc support export vì muốn khắc phục lỗi, không cố gây rò dữ liệu. Chính sách phải phòng cả accidental oversharing, không chỉ attacker chủ động.

### 5.2. Internal không đồng nghĩa trusted for all purposes

Một service có mTLS và internal network vẫn có thể gọi endpoint lấy raw PII trái purpose. Service-to-service authorization cần resource/action/recipient scopes, không chỉ client certificate hợp lệ.

### 5.3. Copy và replay làm rủi ro kéo dài

Ngay cả khi bug đã sửa ở API mới, old Kafka events, cache, PDFs, BI extracts, screenshots và backup snapshots có thể còn raw data. Label ở source không tự xử lý historical copies.

## 6. Xây control contract từ label và context

Một control contract là kết quả phê duyệt **data class + purpose + action + actor/recipient + representation + lifecycle**. Một schema đơn giản “Restricted → deny” thường thiếu dữ liệu để hoạt động.

| Thuộc tính | Nội dung phải rõ | Tránh lỗi |
|---|---|---|
| dataFieldRef / recordFamilyRef | Canonical identity | Rename thay semantic value |
| sensitivityLabelRef | Trusted label + version/provenance | Unknown mặc định Public |
| purposeRef | Task cần xử lý | “Analytics” quá rộng |
| actorProfileRef | Verified role/service/tenant | Client-supplied role |
| resourceRef | Record/dataset/source/copy | Tenant boundary bị bỏ |
| actionRef | READ_MASKED, READ_RAW, EXPORT, DELETE | READ = EXPORT |
| recipientRef | Browser, vendor, broker, model | Nội bộ = unlimited |
| necessaryFieldsRef | Đúng fields theo purpose | SELECT * |
| representation | OMIT, MASK, RAW, AGGREGATE, TOKENIZE | Null/hide = removed |
| controlPoints | API, DB, export, logs, broker | Có policy nhưng no PEP |
| retentionRuleRef | TTL/anchor/hold/disposal | Source khác copy |
| evidencePlanRef | Positive/negative tests/readback | Ticket checked |
| exceptionRef | Scope, reason, approver, expiry | Permanent bypass |
| policyVersion | Immutable decision context | Drift không phát hiện |

### 6.1. Không dùng nhãn làm quyền tự thân

Một document Restricted có thể được xem raw bởi người được giao xử lý trong scope, nhưng không bởi mọi role có tag “RestrictedAccess”. Policy phải xác định **được làm gì với tài nguyên nào vì sao**.

### 6.2. Target khác source

Khi source có phone hợp lệ cho courier, status read model không cần phone. Classification được dùng để thiết kế output projection, chứ không ép toàn hệ thống xuất raw rồi mask.

### 6.3. Policy version và deploy version

Một thay đổi cho phép external export cần được review/applied trên mọi PEP liên quan; nếu policy v3 nhưng worker export vẫn v1, effective security không theo catalog.

## 7. Granularity: nhãn dataset không đủ cho field-level controls

Một bảng orders có fields orderRef, status, recipientPhone, paymentCredentialRef và supportNote. Gắn toàn bảng Confidential có thể tạo floor hạn quyền, nhưng không đủ xác định trường nào phải **bỏ** khỏi customer status view.

### 7.1. Levels of classification

- Data source/dataset/table: owner và baseline restrictions.
- Column/field/nested path: field minimization, masking, label.
- Record/tenant: access, legal hold, consent/context.
- Document/object version: unstructured content, sharing, retention.
- Event type/version and envelope: key/header/body/consumer scope.
- Derived output/embedding: source lineage, re-identification.
- Copy/recipient edge: data flow, external vendor/backup disposition.

### 7.2. Mixed data labels

Dataset có Public product info và Restricted credential ref. Nếu chỉ áp dataset-wide Public theo “đa số”, lộ credential; nếu luôn trả whole dataset Restricted, có thể gây bối rối và thừa truy xuất. Dùng trusted field labels cùng context-specific projections.

### 7.3. Nested JSON và dynamic maps

Một Map hoặc additionalProperties cho phép fields phát sinh không có trong registry; label ở parent object không đảm bảo serializer bỏ raw dynamic keys. Enforce strict schema, nesting constraints, unknown field handling và actual payload tests.

### 7.4. Record-level restrictions có thể override field defaults

Một record đang legal hold hoặc thuộc tenant khác không được tự served chỉ vì field là Internal. Data context và rights/retention được kiểm riêng.

### 7.5. Label type và field identity

Một phone đổi tên từ recipientPhone sang mobileContact vẫn cùng sensitive semantic concept. Nếu policy chỉ match tên cũ, rename có thể bypass control; mapping canonical identity/lineage là thiết yếu.

## 8. Label lifecycle: Unknown, inherited, stale và conflicted

Không chỉ label value mà **label state** ảnh hưởng quyết định.

| Label state | Ý nghĩa | Hành vi policy nên định nghĩa |
|---|---|---|
| VERIFIED | Owner/rule trusted, current source scope | Apply approved controls |
| PROPOSED | Classifier gợi ý | No automatic downgrade |
| INHERITED_VALID | Có trusted parent/rule lineage | Enforce và monitor propagation |
| INHERITED_UNVERIFIED | Metadata được copy nhưng chain không rõ | Review |
| STALE | Schema/content/policy đổi sau verified | Reclassify/invalidate dependent decision |
| CONFLICTED | Source/target/owner/rules khác nhau | Quarantine/resolve |
| UNKNOWN | Chưa thể xác minh | Safe fallback/review per risk |
| EXCEPTION_APPROVED | Scoped deviation có expiry | Compensating controls + review |
| OVERRIDE_PENDING | Manual override chưa approved | Không cho bypass |
| DOWNGRADE_REQUESTED | Muốn hạ Restricted → Public | Independent authority khi required |

### 8.1. Detector “không thấy” không nghĩa Public

Scanner có thể không đọc encrypted ZIP, ảnh/PDF OCR có false negatives, SaaS connector mất permission hoặc pagination chưa hết. Unknown là trạng thái thật phải có owner/next step.

### 8.2. Parent label không truyền qua mọi tool

Export CSV, Kafka serializer, cloud copy, RAG chunks và BI views có thể mất object tags. Phải kiểm target labeling **và** target enforcement thực tế sau transform/copy.

### 8.3. Override có thể phá mọi control

Nếu developer tự set label=Public trong YAML rồi pipeline export cho phép all, classification trở thành authorization bypass. Override cần reason, scope, approver, expiry, audit, rollback.

### 8.4. Classification khác retention/hold

Restricted không mặc nhiên nghĩa giữ lâu, Public không mặc nhiên được xóa ngay; legal hold, purpose và record family quyết lifecycle theo nguồn authority tương ứng.

## 9. Dấu hiệu “nhãn đúng nhưng quyền vẫn sai” trong API

Một API có thể authorize identity đã đăng nhập nhưng **không authorize resource** và **không lọc fields theo purpose**. Nhãn trong catalog lúc đó không cứu được endpoint.

### 9.1. Anti-pattern: serializing entity

~~~java
// Illustrative anti-pattern, not production guidance.
@GetMapping("/orders/{orderRef}/status")
public OrderEntity status(@PathVariable String orderRef) {
    return repository.findByOrderRef(orderRef).orElseThrow();
}
~~~

Controller trên có thể trả recipientPhone, paymentCredentialRef hoặc internalRiskScore nếu entity chứa chúng. Nó cũng thiếu kiểm current principal/tenant rights; response field masking ở frontend không giúp.

### 9.2. Đường sửa đúng

Backend phải xác minh actor/tenant/record/action và trả **purpose-specific DTO**; repository projection chỉ đọc fields cần khi khả thi. Phải test error responses, GraphQL variants, JSON dynamic serializers và debug logs.

### 9.3. Authenticated không đồng nghĩa authorized

User đăng nhập không mặc nhiên có quyền xem mọi orderRef trong cùng hệ thống. Cross-tenant/BOLA là lỗi độc lập với classification label.

### 9.4. Audit thành công không nghĩa PEP đúng

Log “ACCESS_GRANTED” từ controller có thể chính là bằng chứng người dùng được quyền quá rộng. Cần negative auth tests và data-plane readback, không chỉ đếm allowed/denied events.

## 10. Spring Boot: quyết định theo actor, resource, action và purpose

Ví dụ minh họa này dùng Java 17+ với Spring Boot 3, các interface đại diện nguồn **đáng tin**. Không xem code mẫu là bộ authorization đã hoàn chỉnh: adapter phải có verified identity, tenant/resource ownership, time-of-check/time-of-use handling, database isolation và audit.

### 10.1. Định nghĩa context và decision

~~~java
public enum DataAction {
    VIEW_STATUS,
    VIEW_MASKED_CONTACT,
    REVEAL_CONTACT,
    EXPORT_RAW,
    UPDATE,
    DELETE
}

public enum ExposureDecision {
    DENY,
    ALLOW_MINIMAL,
    ALLOW_MASKED,
    ALLOW_RAW
}

public record VerifiedActorContext(
    String principalRef,
    String tenantRef,
    String activePurposeRef
) {}

public record ClassifiedResourceContext(
    String resourceRef,
    String ownerTenantRef,
    String classificationRef,
    String labelState,
    String policyVersionRef
) {}

public record DataPolicyDecision(
    ExposureDecision effect,
    String policyVersionRef,
    String reasonCode
) {
    public boolean permitted() {
        return effect != ExposureDecision.DENY;
    }
}

public interface DataAccessPolicy {
    DataPolicyDecision evaluate(
        VerifiedActorContext actor,
        ClassifiedResourceContext resource,
        DataAction action
    );
}
~~~

### 10.2. Policy examples phải tách action

VIEW_STATUS có thể ALLOW_MINIMAL; VIEW_MASKED_CONTACT có thể ALLOW_MASKED cho assigned support case; REVEAL_CONTACT và EXPORT_RAW đòi controls/approvals riêng. Một boolean canRead không đủ biểu đạt obligations.

### 10.3. Đừng nhận actorContext từ request body

Principal và tenant scope phải đến từ authenticated security context, server-side membership/assignment và trusted attributes. Một client có thể POST role=admin hoặc label=Public; nếu policy tin chúng, label trở thành bypass.

### 10.4. Decision version và freshness

Nếu label bị nâng nhạy cảm sau khi authorization cached, quyết định cũ có thể không còn phù hợp. Policy service phải có invalidation/versioning và thời hạn cache hợp lý; trước bulk export/high-risk action cần revalidation.

### 10.5. Fail-safe không có nghĩa bỏ availability vô điều kiện

Nếu PDP không trả kết quả do lỗi, không tự chuyển sang ALLOW_RAW. Policy có thể định nghĩa fallback giới hạn như cached masked public-safe profile cho tình huống cụ thể và approved continuity, nhưng không được tự sáng tạo bypass khi service lỗi.

## 11. Spring Boot: PEP trả DTO thay vì entity

Một service layer thực thi policy trước khi serialize giúp ngăn raw contact ra customer status endpoint. Các ví dụ đọc từ verified principal và authorized resource, không nhận tenantRef do client khai.

~~~java
import java.time.OffsetDateTime;
import org.springframework.stereotype.Service;

public record OrderStatusView(
    String orderRef,
    String deliveryStatus,
    OffsetDateTime estimatedDeliveryAt
) {}

public record OrderStatusProjection(
    String orderRef,
    String tenantRef,
    String deliveryStatus,
    OffsetDateTime estimatedDeliveryAt
) {}

public interface VerifiedOrderScope {
    VerifiedActorContext currentActor();
    ClassifiedResourceContext requireResource(
        String orderRef,
        String verifiedTenantRef
    );
}

public interface OrderStatusReader {
    OrderStatusProjection getStatusProjection(
        String orderRef,
        String verifiedTenantRef
    );
}

@Service
public final class ProtectedOrderStatusService {
    private final VerifiedOrderScope scope;
    private final DataAccessPolicy policy;
    private final OrderStatusReader reader;

    public ProtectedOrderStatusService(
        VerifiedOrderScope scope,
        DataAccessPolicy policy,
        OrderStatusReader reader
    ) {
        this.scope = scope;
        this.policy = policy;
        this.reader = reader;
    }

    public OrderStatusView view(String orderRef) {
        VerifiedActorContext actor = scope.currentActor();
        ClassifiedResourceContext resource =
            scope.requireResource(orderRef, actor.tenantRef());

        DataPolicyDecision decision =
            policy.evaluate(actor, resource, DataAction.VIEW_STATUS);

        if (decision.effect() != ExposureDecision.ALLOW_MINIMAL) {
            throw new org.springframework.security.access.AccessDeniedException(
                "ACTION_NOT_PERMITTED"
            );
        }

        OrderStatusProjection projected =
            reader.getStatusProjection(orderRef, actor.tenantRef());

        if (!actor.tenantRef().equals(projected.tenantRef())) {
            throw new org.springframework.security.access.AccessDeniedException(
                "TENANT_SCOPE_MISMATCH"
            );
        }

        return new OrderStatusView(
            projected.orderRef(),
            projected.deliveryStatus(),
            projected.estimatedDeliveryAt()
        );
    }
}
~~~

### 11.1. Projection chỉ đọc dữ liệu cần

DAO/reader dùng SQL chỉ chọn order_ref, delivery_status, estimated_delivery_at và tenant key để xác minh; không phải entity có paymentCredentialRef. Kết quả trả client không chứa internal tenantRef trừ khi approved.

### 11.2. Không dựa vào một kiểm tra Java duy nhất cho tenant isolation

requireResource và query phải cùng enforce correct tenant/record/action; race/cross-tenant joins/row-level policies cần kiểm độc lập. Một check tenantRef sau query không sửa được việc DAO đã đọc raw data sai tenant.

### 11.3. Error handling không echo raw data

AccessDeniedException dùng bounded reason code, không chèn request body, phone, raw resource IDs hoặc credentials vào exception message/trace. Gateway/exception handler cũng cần field allowlist.

### 11.4. Code sample không thay Spring Security config

Cần đăng ký DataAccessPolicy bean, authentication chain, request authorization, CSRF rules khi applicable, API scopes và secure audit. Test integration phải chạy actual Spring configuration.

### 11.5. Masking phải ở server

Nếu support role cần masked phone, tạo MaskedContactView riêng và kiểm VIEW_MASKED_CONTACT; không gửi phone raw rồi CSS blur. A GET status response không nên có trường phone chỉ vì role support có quyền ở endpoint khác.

## 12. SQL và database: row/column access không theo nhãn

Gắn column comment “Restricted” không khiến SQL query tự chặn SELECT; schema metadata chỉ giúp tool review. Database cần grants, row-level security hoặc approved views/query projections tùy engine, kết hợp app authorization.

### 12.1. Anti-pattern

~~~sql
-- Metadata/comment alone does not stop this query.
COMMENT ON COLUMN orders.recipient_phone
IS 'Confidential';

-- Unsafe when used by broad status service:
SELECT * FROM orders WHERE order_ref = :order_ref;
~~~

### 12.2. Projection đúng purpose

~~~sql
SELECT
    o.order_ref,
    o.delivery_status,
    o.estimated_delivery_at
FROM orders AS o
WHERE o.tenant_ref = :verified_tenant_ref
  AND o.order_ref = :authorized_order_ref
  AND o.lifecycle_state = 'ACTIVE';
~~~

### 12.3. Query đúng columns vẫn có thể sai rows

SELECT chỉ 3 fields không ngăn customer A xem order của B nếu tenant/record rights bị bỏ. Field minimization và row-level/tenant authorization là hai controls cần đồng thời.

### 12.4. Database grants khác app route grants

Nếu service account được SELECT * toàn orders, controller có DTO minimal nhưng các scripts/debug endpoints có thể đọc raw. Least-privilege DB grants và separate views/roles giúp phòng bypass ở tầng sau.

### 12.5. RLS không thay purpose policy

PostgreSQL row-level security có thể giới hạn tenant rows nhưng không tự ẩn cột Restricted hoặc ngăn nội bộ dùng data cho purpose khác. Field projection/column grants và policy decisions vẫn cần.

### 12.6. Data warehouse và analytic SQL

Một BI view có thể chọn 3 fields nhưng raw staging vẫn mở cho mọi analyst. Kiểm effective grants ở warehouse tables/views, materials, notebook outputs và exports; sensitivity tags không tự enforce.

## 13. Mass assignment: nhãn không bảo vệ input mutation

Một API POST/PATCH bind request JSON trực tiếp vào persistence entity khiến caller có thể cập nhật tenantRef, isAdmin, internalRiskScore hoặc classificationRef dù UI không hiển thị những fields đó.

### 13.1. Anti-pattern

~~~java
// Illustrative unsafe pattern: never bind untrusted input
// to a persistence entity with sensitive properties.
@PatchMapping("/orders/{orderRef}")
public void update(
    @PathVariable String orderRef,
    @RequestBody OrderEntity input
) {
    repository.save(input);
}
~~~

### 13.2. Input DTO allowlist

~~~java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record DeliveryPreferenceChange(
    @NotBlank @Size(max = 40) String deliveryInstructionCode
) {}
~~~

Server xác minh actor/action/record rights, kiểm field có thực sự cần cho purpose và không nhận client-supplied sensitivity/owner/tenant attributes. Unknown input fields có thể bị reject theo strict schema; nếu ignore thì không được log raw body.

### 13.3. Label metadata là protected attribute

Một caller không được tự PATCH classification=Public, consentState=Granted hoặc retentionRule=NeverDelete. Các trường control metadata chỉ đổi qua authorized workflow với audit/version.

### 13.4. Null và absent khác nhau trong PATCH

Không bỏ qua semantics khi tối thiểu hóa: absent có thể nghĩa không đổi, null có thể yêu cầu clear, empty string có thể là value hợp lệ hoặc invalid. Field-level mutation policy và validation cần rõ.

### 13.5. Error logs vẫn có thể làm lộ input

Nếu server reject unknown paymentCredentialRef nhưng validation handler ghi whole JSON request vào logs, đầu vào sensitive vẫn đã được gửi và lưu ở observability sink. Kiểm collection + error path.

## 14. Masking, redaction và tokenization: không thể chỉ “hiển thị khác”

Một số hệ thống gắn nhãn rồi áp CSS blur ở giao diện. Điều này không chặn raw data qua network, browser cache, clipboard, devtools, API client hoặc export.

| Giải pháp | Control thực sự ở đâu? | Không tự giải quyết |
|---|---|---|
| UI blur/CSS hide | Chỉ presentation | Raw JSON remains |
| Server-side masked DTO | API output representation | Source DB read/copies |
| Output field omission | API field-minimization | Retained historical exports |
| Tokenization | Scoped irreversible/reversible mapping theo design | Token lookup/linkability |
| Encryption | Storage/transit confidentiality | Authorization/purpose |
| PDF redaction | Remove content and hidden layers | Original archived copies |
| Hash email | Representation transformation | Dictionary/linkability |
| Aggregation | Reduced detail downstream | Small-cohort inference |
| Differential access | Actor/action/tenant-scoped PEP | Data already leaked before |

### 14.1. Không tính maskedCount là removedFieldCount

Nếu recipientPhone trở thành ****123, field still exists as masked representation; schema field count chưa giảm. Raw representation exposure có thể giảm trong đúng boundary, báo metric riêng.

### 14.2. Redaction phải thử nhiều lớp

PDF/Office document có text layers, comments, hidden sheets, EXIF/metadata, revision history; che hình thôi có thể để raw text dễ trích xuất. Use appropriate redaction tool/process and verify resulting artifact, không chỉ ảnh preview.

### 14.3. Tokenization phải quản lý lookup authority

Một token như customerContactRef vẫn có thể liên kết cá nhân; token vault/lookup API cần field/action/tenant rights, retention và deletion propagation. Không coi token là anonymous mặc định.

### 14.4. Masking policy theo purpose

Courier task active có thể cần raw contact, còn customer status view không cần field. Đừng tạo một masked phone field ở status API chỉ vì “nếu nhãn Confidential thì mask”; **omit** hoàn toàn khi không cần.

## 15. Export và download: bypass lớn của label-only

UI có thể ngăn xem raw nhưng export CSV/XLSX/PDF, scheduled report hoặc bulk API lại trả full fields. Đây là đường phổ biến khiến label trang trí không có hiệu lực.

### 15.1. Tách VIEW và EXPORT

READ_MASKED không cấp EXPORT_RAW; EXPORT_AGGREGATE và EXPORT_PII cũng là actions khác. Policy cần purpose, actor, recipient, field/row scope, watermark, rate/volume bounds, retention và tracking.

### 15.2. Export service phải là PEP

Khi tạo file, export worker cần load trusted policy snapshot, áp field allowlist ở query/transform, kiểm record rights, output classification metadata, storage ACL và signed link expiry; không chỉ frontend ẩn nút Download.

### 15.3. URL được phát hành có thể là capability

Signed URL có thời hạn không tự ngăn người nhận tải/sao chép trong thời gian hợp lệ. Cần recipient scope, content minimization, audit, revocation semantics và per-copy retention.

### 15.4. Old exports vẫn sống

Đổi policy ngày hôm nay không làm CSV đã tải hôm qua biến mất. Review object versions, CDN, browser, cloud drive, vendor recipient copies và backup; ghi Verified/Pending/Held/Unknown.

### 15.5. File name cũng có thể chứa PII

Export tên customerEmail-orderRef.csv có thể rò qua URL, proxy logs hoặc bucket listing. Dùng opaque objectRefs và metadata-only audit.

## 16. Event bus, CDC và message envelopes

Một data catalog ghi event field Restricted nhưng producer phát full OrderEntity cho topic có hàng chục consumers. Nhãn không giới hạn quyền subscribe, không hạ lượng dữ liệu payload hoặc kiểm retention/DLQ.

### 16.1. Producer schema theo mục đích

DeliveryStatusChanged nên chứa eventRef, orderRef, status, occurredAt và schemaVersion phù hợp. Nếu courier consumer cần contact riêng, thiết kế scoped event/lookup path thay vì đưa phone cho mọi consumer.

~~~json
{
  "eventRef": "evt-synthetic-017",
  "orderRef": "ORDER_FAKE_123",
  "status": "IN_TRANSIT",
  "occurredAt": "2026-11-30T08:00:00Z",
  "schemaVersion": "v2"
}
~~~

### 16.2. Key và headers có thể chứa raw data

Kafka key=email, header Authorization hoặc trace baggage có PII vẫn rò dù event body minimal. Kiểm envelope keys/headers, broker ACL, topic retention, DLQ, replay và consumer authorization.

### 16.3. Schema registry label không đồng nghĩa broker ACL

Nhãn trên AsyncAPI/Avro/Proto giúp governance, nhưng broker topics/groups/service identities cần policy enforcement và subscription rights thực tế.

### 16.4. CDC old/new images

CDC event có thể chứa before/after full row bao gồm field đã deleted/changed; target consumer phải filter/secure theo use case và áp tombstone/correction replay guards.

### 16.5. Historical event versions

Producer v2 bỏ field raw không xóa v1 events trong DLQ hay archive. Phân biệt new egress reduced, old copies pending/held/disposed theo policy.

## 17. Logging, tracing, metrics: nhãn không ngăn bản sao quan sát

Một ứng dụng có nhãn Restricted trong database nhưng HTTP client debug, exception handler, SQL tracer, APM SDK hoặc gateway vẫn capture request/response payload. Log sink có retention/IAM/region/vendor khác.

### 17.1. Nên log gì cho status lookup?

~~~json
{
  "eventType": "ORDER_STATUS_LOOKUP",
  "routeTemplate": "/v1/orders/{orderRef}/status",
  "statusFamily": "2xx",
  "durationMs": 27,
  "decision": "ALLOW_MINIMAL",
  "requestRef": "opaque-random-ref",
  "policyVersionRef": "POLICY_DEMO_V3"
}
~~~

Không ghi raw Authorization, cookies, phone, paymentCredentialRef, full URL query hay supportNote.

### 17.2. Scrubbing ở collector không đủ nếu upstream đã lưu raw

Một log pipeline ghi raw vào local disk hoặc message buffer rồi downstream redact có thể vẫn tạo data copies. Minimize tại producer, có defense-in-depth ở collector, kiểm error paths và retention.

### 17.3. Sampling không xóa field

Giảm tracing 100% xuống 1% chỉ giảm volume samples; mỗi sample vẫn có raw secret thì rủi ro còn. Loại field khỏi schema và runtime emission trước sampling.

### 17.4. Security audit có mục đích riêng

Không xóa tất cả audit để “không lưu data”: auditor có thể cần verifiedActorRef, resourceRef, action, decision, timestamp và reason. Chỉ ghi metadata cần thiết, bảo vệ Integrity và retention/hold.

### 17.5. Prometheus labels

Không đưa userRef, phone/email, orderRef, raw path hoặc signed URL vào metric labels; nhãn bảo mật của nguồn không tự bảo vệ time-series index. Dùng bounded category/risk/boundary labels.

## 18. Object storage, SaaS và cloud access

Một cloud object tag data_class=Restricted không tự khóa object public. IAM/resource policies, ACLs, bucket settings, signed URLs, sharing links và vendor integrations mới xác định effective access.

### 18.1. Phân biệt object tag và IAM policy

Tag-based ABAC chỉ có tác dụng nếu IAM/PDP thực sự tham chiếu trusted tags trên **đúng action/resource**. Nếu mọi roles có s3:GetObject bất kể tag thì tag chỉ là metadata. Không suy behavior từ provider-specific marketing claim.

### 18.2. Public/anonymous access test

Kiểm effective public access theo policy và môi trường được phép, cả current/noncurrent object versions, prefixes, CDN/cache và signed link actions. Không chỉ xem bucket “private” badge trong console.

### 18.3. Sao chép qua providers làm rơi nhãn

Object copy/ETL/SaaS import có thể không mang tags/classifications, hoặc target taxonomy khác. Cần mapping + actual target readback và enforcement verification.

### 18.4. SaaS role và external recipient

Công cụ support có nhãn Restricted nhưng tất cả helpdesk agents có export permissions; vendor subprocessors/downloaded CSV còn ở ngoài. Internal sponsor phải xác minh contract/purpose/recipient/retention và backup copies, không chỉ tin label in vendor UI.

### 18.5. Managed encryption không thay authority

KMS encryption at rest không ngăn authorized service decrypt then overshare, hoặc broad KMS permissions. Review effective resource/action/field rights và audit.

## 19. DLP và policy drift: detector có thể thấy nhưng không chặn

Data Loss Prevention có thể ở chế độ monitor, quarantine, block hoặc warn. Nếu dashboard gắn nhãn Confidential nhưng một DLP rule ở EMAIL chỉ log sự kiện, data vẫn có thể đi qua Slack/file upload/webhook/event bus.

### 19.1. Control coverage matrix

| Channel | Label source | Decision/PEP | Evidence |
|---|---|---|---|
| Browser/API response | API field registry | Backend DTO/authorization | HTTP negative tests |
| Email attachment | DLP classifier/catalog | Mail gateway policy | Synthetic egress test |
| Cloud drive sharing | Object/document metadata | Sharing ACL/PDP | Link/access readback |
| Kafka event | Schema/field lineage | Producer projection/topic ACL | Consumer contract tests |
| Logs/APM | Structured log catalog | SDK/gateway allowlist | Canary across sinks |
| BI export | Warehouse catalog | Query/export permission | Export negative test |
| SaaS CSV | Vendor/processor register | Approved recipient+scope | Copy ledger |
| AI tool/RAG | Source label+ACL lineage | Retrieval gateway/tool PEP | Cross-tenant synthetic tests |
| Backup restore | Source label/hold metadata | Recovery IAM/restore gate | Isolated restore verification |

### 19.2. DLP rule version không theo classification

Taxonomy mới gắn regulated category, nhưng DLP detectors chưa cập nhật; label catalog đẹp mà egress rule bỏ qua. Trigger regression review khi label/rule/recipient/version đổi.

### 19.3. Precision/recall và Unknown

Regex detector có false positives và false negatives; OCR không đọc mọi attachment. Test synthetic gold set, supported channels, pagination, quotas, lastHealthyAt, exceptions; không lấy zero findings làm full safety.

### 19.4. Override và exception

Một admin đặt exception “Allow all Restricteds” vĩnh viễn để xử lý false positives sẽ tạo label-only security. Exceptions cần scoped actor/resource/channel, business reason, approver, expiry, compensating controls và re-review.

### 19.5. Blocking không phải lúc nào cũng đúng purpose

Một clinician/courier/authorized payment worker có thể cần raw fields cho action được phép. Chỉ một universal deny có thể gây Availability/Integrity failure; policy cần context-specific allowed actions và safe representations.

## 20. Retention, xóa dữ liệu và legal hold: nhãn không phải scheduler

Một trường được gắn Confidential không tự có retention schedule, cũng không tự được xóa khi mục đích xử lý hết hiệu lực. Nhãn có thể là một điều kiện cho lifecycle policy, nhưng **record family, purpose, lawful/contract obligations, retention anchor, hold và actual copies** cần quản trị riêng.

### 20.1. Anti-pattern: tag RETAIN_30_DAYS rồi không có job

Một bảng có retention_tag=30d nhưng job deletion bị tắt, TTL áp sai column hoặc source dữ liệu có nhiều object versions. Kết quả thực là retained quá hạn dù metadata đúng.

### 20.2. Anti-pattern: reset retention tại mỗi copy

Source ghi eventAt từ năm trước, ETL sang warehouse đặt importedAt=now rồi tính TTL từ importedAt không có approval; dữ liệu được giữ dài hơn. Preservation of approved anchor/record family quan trọng hơn copy tag.

### 20.3. Legal hold không tự mở quyền

Hold có thể buộc giữ dữ liệu, không cấp permission đọc/xuất raw cho mọi actor. Lifecycle policy cần tách preservation from access, restore, transfer và eventual disposition after hold release.

### 20.4. Xóa source không xóa downstream

Delete một DB row không xóa raw CSV export, Kafka history/DLQ, BI extract, SaaS copy, browser cache, backup immutable hoặc AI index. Có copy ledger, per-copy status và next action.

### 20.5. Phân biệt nhiều kết quả lifecycle

| Trạng thái | Có thể kết luận | Không thể kết luận |
|---|---|---|
| DELETE_REQUEST_ACCEPTED | Provider nhận yêu cầu | Dữ liệu đã biến mất |
| PENDING_DISPOSITION | Có action cần làm | Control compliant |
| VERIFIED_DISPOSED | Có readback đúng copy scope | Mọi unmanaged copies cũng xóa |
| VERIFIED_RESTRICTED | Quyền truy cập được hạn chế trong scope | Physical erasure |
| HELD_APPROVED | Có hold hiện hành và access constraints | Delete được phép ngay |
| FAILED | Action chưa đạt | Có thể đóng review |
| UNKNOWN | Chưa đủ visibility | Không tồn tại data |

### 20.6. Label có thể hỗ trợ retention routing

Ví dụ Restricted financial records được map qua approved record-family schedule và hold registry, sau đó lifecycle controller thực thi ở source/copy. Nhưng mapping chỉ pass khi actual TTL, deletion, backup/restore readback đã kiểm.

## 21. Backups, DR, restore và replay: nhãn bị “đóng băng” theo thời gian

Backup chứa nội dung từ một thời điểm cũ. Classification tags, IAM, retention và deleted-record state của backup **có thể khác hiện tại**; khôi phục mà không áp chính sách mới có thể hồi sinh raw data hoặc làm lộ dữ liệu vào môi trường kiểm thử.

### 21.1. Backup encryption không tự là access control đầy đủ

Một backup encrypted nhưng có role quá rộng và KMS decrypt được cấp cho operator ngoài scope vẫn có thể bị đọc. Kiểm least-privilege restore identity, key access/audit, storage region và external copies.

### 21.2. Restore phải reapply current policy

Trước khi serve restore, áp current classification, ACL, purpose, retention, legal holds, deletion/correction tombstones và data quality checks. Không đưa backup v1 public endpoint trở lại để khách dùng khi current policy đã Restricted.

### 21.3. Backup immutable không tự xóa theo source deletion

Retention/hold có thể làm backup được giữ theo approved schedule. Không xóa cả vault/shared encryption key để cải thiện dashboard; báo HELD/RETAINED_APPROVED cùng restore restrictions và next review.

### 21.4. CDC replay không tự an toàn

Old events có raw recipientPhone trong key/header hoặc trước khi masking policy được triển khai. Replay consumer phải kiểm current ACL, field selection và deletion tombstones; không dùng source metadata cũ làm authority cuối cùng.

### 21.5. Kiểm thử cô lập

Một DR exercise nên restore vào environment có isolation và synthetic/approved restricted scope; không phục vụ real customer requests trước verification, không gửi notification thật từ restored data.

## 22. Dữ liệu phát triển và kiểm thử: label production không theo bản dump

Một database production đã gắn Restricted nhưng engineer copy ra local dev, CI runner, preview environment hoặc load-test cluster. Ở nơi mới, label có thể mất, IAM rộng, logs bị xuất ra public artifacts và retention không có.

### 22.1. Synthetic-by-default

Test dùng orderRef giả, phone/email synthetic, dummy credentials, fake tenants và test endpoints không gửi SMS/email thật. Một test cần schema chân thực không đồng nghĩa cần thông tin người dùng thật.

### 22.2. “Đã mask tên” chưa chắc an toàn

Một dataset đổi name nhưng giữ address, timestamp, rare events và stable customer ID có thể vẫn tái nhận dạng. De-identification/pseudonymization cần threat model, approved purpose, recipient, linkability review và copy lifecycle.

### 22.3. CI artifacts cũng là data sinks

Test runner stdout, exception traces, browser screenshots, video capture, coverage reports, heap dumps, local DB snapshot, cloud build caches và uploaded support files có thể chứa raw values. Gắn nhãn test dataset không tự chặn upload artifacts.

### 22.4. Debug mode nguy hiểm

Một feature flag bật full request logging trong test nhưng vô tình bật production có thể phá mọi masking. Chốt policy ở producer/sink, secrets canary tests, environment config reviews, deployment gates và alert khi drift.

### 22.5. Không dùng “vừa clone production” làm evidence đúng nhãn

Kể cả source labels được copy qua, test users/service identities và external endpoints có thể khác; cần actual access and egress tests, expiry/disposition của local copies và deprovision credentials.

## 23. Analytics, BI và dữ liệu dẫn xuất: tag không thay purpose

Một dataset được phân loại Confidential cho delivery operations có thể được import sang data warehouse, rồi dùng cho marketing segmentation, BI exports hoặc ML training. Nhãn không tự chứng minh **mục đích mới** được phép.

### 23.1. Materialized views và notebooks

Một query BI chỉ trả aggregate, nhưng workspace/notebook có quyền đọc raw staging tables chứa contact details. Kiểm effective reader rights, field-level projections và export permissions ở từng layer.

### 23.2. Một column derived có thể chứa nhiều sensitive concepts

CONCAT(name, phone) AS contactLine làm số cột giảm 2→1 nhưng vẫn mang raw information. Cần semantic lineage, content inspection phù hợp, không thưởng minimized field count giả.

### 23.3. Group size/inference

Aggregated report không tự Public nếu nhóm nhỏ hoặc join với public data cho phép suy người. Classification của derived output phải dựa linkability, recipient, context và policy review.

### 23.4. BI dashboard viewers khác raw export actors

Một analyst có thể được xem chart nhưng không có quyền tải CSV chi tiết. READ_AGGREGATE và EXPORT_RAW không được gộp vì cùng role “Analyst”.

### 23.5. Model feature store

Feature như riskScore/embedding có thể tiết lộ status hoặc behavior của cá nhân dù không mang explicit name. Data lineage/label propagation, versioning và consumer purpose là đầu vào cho model access policy.

## 24. AI, RAG và tools: gắn nhãn source nhưng mô hình vẫn nhận raw

Một RAG system truy xuất tài liệu đã có Restricted label trong catalog, nhưng vector index lưu chunks không mang ACL, retrieval query không filter tenant/source, tool trả nguyên support tickets cho model vendor. Khi đó label không thực thi.

### 24.1. System prompt không phải PEP

“Không tiết lộ thông tin nhạy cảm” trong prompt có thể là hướng dẫn hữu ích, nhưng model có thể vẫn thấy raw tokens/PII. Data minimization phải ở **retrieval/tool gateway**, enforce verified actor/action/purpose, field projection và document ACL trước khi gửi context.

### 24.2. Embeddings và chunks là copies

Một document đã reclassified hoặc deleted nhưng vector index/embedding cache vẫn giữ chunk cũ có thể dẫn tới leakage. Cần lineage sourceRef/version, ACL and label mapping, deletion/correction propagation và retention.

### 24.3. Model outputs vẫn phải kiểm

Even if input filtered, generated response hoặc tool result có thể chứa inferred contact; output guardrails và permission-sensitive response tests cần thực thi phù hợp. Không xem model refusal behavior như chứng minh toàn system secure.

### 24.4. Training purpose khác operational purpose

Data được phép dùng support không mặc định được train model hoặc gửi external provider. Classification cùng nhãn không thay approved purpose/recipient and contractual restrictions.

### 24.5. Xóa training dataset không là unlearning

Delete file CSV không chứng minh model parameters không còn ảnh hưởng của nó. Cần model risk review, retraining/unlearning/retirement pathway và explicit limitation; không khẳng định universal deletion.

## 25. Mapping từ nhãn đến kiểm soát là control matrix, không phải icon

Một tổ chức cần bảng **policy enforcement coverage**. Không có bảng này, classification có thể tồn tại như đồ trang trí dù đầy đủ fields trong catalog.

| Data scope | Action/recipient | Required control | Runtime evidence |
|---|---|---|---|
| Confidential recipientPhone | Customer VIEW_STATUS | **OMIT** | API response contract + negative test |
| Confidential recipientPhone | Assigned courier task | RAW only in active task if approved | Authorization + scope/TTL tests |
| Confidential recipientPhone | Support VIEW_CONTACT | MASKED | Server response not raw |
| Restricted paymentCredentialRef | Customer VIEW_STATUS | DENY/OMIT | Query/JSON tests |
| Restricted paymentCredentialRef | Payment reconcile job | Minimal approved reference | Service IAM + query audit |
| Unknown supportNote | External vendor export | REVIEW/BLOCK pending policy | Export contract/recipient test |
| Confidential client request | Diagnostic logs/APM | No raw body/header | Synthetic canary sink scan |
| Restricted export | Cloud object | Restricted ACL, expiry, ledger | Provider effective-access readback |
| Classified event | Subscriber not approved | No subscription/field egress | Broker ACL + consumer tests |
| Classified RAG chunk | Other tenant user | Exclude before model | Retrieval negative test |
| Held record | Deletion worker | Scoped hold-aware preservation | Hold decision/readback |
| Expired record without hold | Lifecycle job | Approved disposition | Per-copy verification |
| Production-like test data | CI artifact | Synthetic/approved minimization | Artifact/provenance scan |

### 25.1. Nhiều controls có thể cần đồng thời

Một raw field trong Kafka cần producer minimization, broker ACL, consumer rights, retention/DLQ handling và logging protections. Nếu chỉ một cột policy says “Kafka protected”, thiếu chứng cứ cụ thể.

### 25.2. Chỉ áp dụng với source/recipient hiện có

Một endpoint không phát raw phone thì không cần mask một field không hiện diện. Dựa vào purpose/need profile để tránh over-control hoặc tạo field thừa chỉ để mask.

### 25.3. Unknown path là coverage gap

Khi source dynamic JSON/map chưa enumerated, không tô xanh all controls; cần data contract, scan capability và owner review trước egress.

### 25.4. Control ownership

Data owner quyết classification/necessity, security/privacy duyệt risk-specific controls, app/platform owner triển khai PEP, independent verifier khi policy yêu cầu xác minh; không chuyển mọi trách nhiệm cho dashboard team.

## 26. Governance: nhãn đến từ đâu, ai được quyền thay?

Label-only anti-pattern thường không chỉ thiếu code, mà còn thiếu **owner, provenance, version, review/override và event-driven invalidation**.

### 26.1. Trusted label registry

Mỗi label assignment nên có sourceRef/fieldRef/dataScope, taxonomyVersion, labelState, provenanceRef, ownerRef, verifiedAt, expiry/review trigger khi cần. Không lưu raw data subject values trong labelKey.

### 26.2. Chống client-controlled label

Nếu request body chứa sensitivityLabel:Public và server tin giá trị để chọn MASK/Omit, attacker có thể hạ nhãn. Resolve label từ server-side trusted catalog/resource metadata, binding theo resource identity đã xác minh.

### 26.3. SoD khi downgrade

Restricted→Internal/Public, unmask exception hoặc external raw export có thể cần independent approver, reason, evidence và timebound scope. Không cho developer sửa một YAML value rồi tự phê duyệt.

### 26.4. Policy changes trigger enforcement updates

Khi taxonomy/label/purpose/recipient đổi, invalidate policy decisions/cache và kiểm các PEP version: app, DB view, exporter, broker consumer, DLP rules, RAG index, backup restore. Không chỉ cập nhật catalog.

### 26.5. Review calendar và evidence

Periodic review nên đối chiếu **label validity + actual runtime control**; event-driven review khi new schema, public share, vendor, SDK, AI tool, hold/deletion changes hoặc incident. “Review completed” chưa phải remediation verified.

## 27. Phân biệt mức hoàn thiện của control

Một lời khẳng định “đã có policy” có thể ở nhiều tầng chưa đủ.

| Mức | Evidence | Kết luận đúng |
|---|---|---|
| DISCOVERED | Source/field inventoried | Biết nguồn |
| LABELED | Catalog/metadata gán nhãn | Có classification label |
| REVIEWED | Owner/policy review nhãn | Label approved trong scope |
| CONTROL_MAPPED | Chọn expected control/PEP | Có thiết kế |
| CONFIGURED | IAM/DTO/DLP rule đang ở config | Configured, chưa chứng minh runtime |
| DEPLOYED | Release/config effective | Có thể đang áp dụng |
| RUNTIME_OBSERVED | Probes thấy hành vi ở tested path | Evidence theo đường đã test |
| NEGATIVE_VERIFIED | Actor sai bị deny/omit | Tested denial |
| POSITIVE_VERIFIED | Actor hợp lệ được đúng fields | Functional correctness |
| SINK_VERIFIED | Gateway/broker/log/export được kiểm | Tested sink scope |
| COPY_VERIFIED | Known copies có retention/disposition evidence | Known-copy outcomes |
| FULLY_VERIFIED_WITHIN_SCOPE | Các gates phù hợp đạt | Chỉ trong scope đã định |
| PARTIAL/UNKNOWN | Missing capabilities, versions, paths | Không claim full protection |

### 27.1. Configured không đồng nghĩa enabled

DLP rule có thể ở monitor-only; label-based IAM policy có thể attach sai role; code có annotation nhưng runtime filter bypass. Cần data-plane readback và effective permissions.

### 27.2. Một negative test không phủ toàn bộ paths

User A bị 403 trên GET B không chứng minh EXPORT_RAW, SEARCH, GRAPHQL, error handlers, old APIs hay signed object links an toàn. Contract cần coverage matrix.

### 27.3. Full verified là một phạm vi, không là trạng thái tuyệt đối

Ngay khi verified, schema version, recipient, actor, cache, policy hoặc restore có thể thay. Set evidence timestamp, freshness objectives, invalidation triggers và unknown boundaries.

## 28. Lập threat-to-control mapping trước khi viết code

Một bài kiểm tra thiết kế tốt đặt câu hỏi: **nhãn bị bỏ qua ở ranh giới nào, ai có thể chạm dữ liệu, điều gì chặn và cách nào kiểm?**

| Threat | Label-only symptom | PEP/guardrail | Proof |
|---|---|---|---|
| BOLA cross-tenant | UI has Restricted badge | Record/tenant authorization | Cross-tenant 403 + allowed 200 |
| Field oversharing | Entity serialized whole | Response DTO/field policy | No raw field in JSON/error |
| Mass assignment | Field has label | Strict request DTO/action ACL | Client cannot set protected attrs |
| Raw SQL read | Column comment Restricted | Scoped projection/DB grant | Query and grant inspection |
| Bulk export | Download gated only in UI | Export service authorization | Negative export test |
| Kafka leak | Schema field tagged | Producer schema/topic ACL | Consumer envelope readback |
| Raw logging | Catalog says Confidential | Producer logging allowlist | Synthetic sink canary |
| Public cloud object | Tag says Restricted | IAM/ACL/bucket restrictions | Anonymous access denied |
| SaaS recipient drift | Label inherited in export | Vendor purpose/region/field contract | Recipient/copy record |
| RAG ACL bypass | Source doc Restricted | Retrieval filtering before model | Other-tenant chunk absent |
| Over-retention | Data tagged retention | TTL/hold-aware executor | Actual disposition verification |
| Backup resurrection | Backup labeled | Restore + tombstone gate | Deleted record not re-served |
| Nonprod leak | Data marked production sensitive | Synthetic default/CI guard | Artifact scans |
| Scanner outage | Dashboard “0 findings” | Source health/coverage gates | No false-green on 403 |

### 28.1. Threat model phải xem đường vận hành phụ

Không chỉ main happy path; cần administrative endpoints, direct object URLs, search suggestions, webhook retries, debug traces, data exports, failover và rollback versions.

### 28.2. Authority/availability tradeoffs

Một policy giảm sharing phải bảo toàn legitimate safety/payment/support operations. Negative deny test và positive use-case tests là hai phía của một contract.

### 28.3. Chống fake evidence

Nếu reviewer có quyền tự tạo “Verified” booleans không có runtime proof, control mapping chỉ là bảng màu xanh. EvidenceRef cần signed/controlled provenance và reviewer separation khi risk yêu cầu.

## 29. Hợp đồng JSON: label + control expectations + verification

Một data control contract nên phân biệt classification truth, required control obligations và observed evidence. Ví dụ metadata-only dưới **không chứa thông tin người thật**.

~~~json
{
  "controlContractRef": "ORDER_STATUS_CONTROL_DEMO_V3",
  "subjectRef": "ORDER_STATUS_API_RESPONSE",
  "environment": "production",
  "tenantScopeRef": "OPAQUE_TENANT_GROUP",
  "dataOwnerRoleRef": "orders-data-owner",
  "policyRef": "DATA_PROTECTION_POLICY_V3",
  "taxonomyRef": "DATA_LABELS_V5",
  "sourceSchemaRef": "orders-v5",
  "currentDeploymentRef": "order-service-release-opaque-17",
  "purposeRef": "CUSTOMER_VIEW_DELIVERY_STATUS",
  "actorProfileRef": "VERIFIED_ORDER_CUSTOMER",
  "actionRef": "VIEW_STATUS",
  "recipientRef": "AUTHORIZED_CUSTOMER_CLIENT",
  "requiredFields": [
    "ORDER_REF",
    "DELIVERY_STATUS",
    "ESTIMATED_DELIVERY_AT"
  ],
  "excludedFields": [
    {
      "fieldRef": "RECIPIENT_PHONE",
      "classification": "CONFIDENTIAL",
      "labelState": "VERIFIED",
      "requiredEffect": "OMIT",
      "policyDecisionRef": "DECISION-OPAQUE-114"
    },
    {
      "fieldRef": "PAYMENT_CREDENTIAL_REF",
      "classification": "RESTRICTED",
      "labelState": "VERIFIED",
      "requiredEffect": "OMIT",
      "policyDecisionRef": "DECISION-OPAQUE-115"
    },
    {
      "fieldRef": "SUPPORT_NOTE",
      "classification": "UNKNOWN",
      "labelState": "PENDING_REVIEW",
      "requiredEffect": "NO_EGRESS_FOR_STATUS",
      "policyDecisionRef": "DECISION-OPAQUE-116"
    }
  ],
  "controlPoints": [
    "SERVER_RECORD_AUTHORIZATION",
    "QUERY_PROJECTION",
    "RESPONSE_SERIALIZATION",
    "ERROR_RESPONSE_SCHEMA",
    "GATEWAY_LOGGING"
  ],
  "verification": {
    "decision": "PARTIAL",
    "verifiedPaths": [
      "GET_ORDER_STATUS_SUCCESS",
      "GET_ORDER_STATUS_FORBIDDEN"
    ],
    "unverifiedPaths": [
      "LEGACY_V1_ERROR_HANDLER",
      "PARTNER_STATUS_WEBHOOK"
    ],
    "sourceHealth": "COMPLETE_FOR_TESTED_SCOPE",
    "evidenceRef": "CONTROLLED-EVIDENCE-OPAQUE-44",
    "verifiedAt": "2026-11-30T08:00:00Z"
  },
  "historicalCopies": {
    "includedInThisVerification": false,
    "copyLedgerRef": "COPY-LEDGER-OPAQUE-33"
  },
  "containsRawPersonalValues": false
}
~~~

### 29.1. Không tự gọi PARTIAL là complete

Vì v1 error handler/webhook chưa được kiểm, contract có thể chứng minh scope v2 thành công nhưng không tuyên bố toàn dịch vụ an toàn. Một policy owner phải biết gaps và follow-up.

### 29.2. Excluded field không nghĩa deleted from source

API không phát RECIPIENT_PHONE trong status view nhưng database còn có thể cần cho courier task. Không ghi “erased everywhere” chỉ từ excludedFields.

### 29.3. JSON do client gửi không được tin làm authority

classification=RESTRICTED, labelState=VERIFIED hoặc requiredEffect=OMIT phải được server resolve từ trusted sources/policy; không dựa vào metadata tùy ý từ browser/ETL caller.

### 29.4. EvidenceRef cần có quyền

Một URI bất kỳ có thể là signed direct link tới raw logs. Dùng opaque controlled reference, actor/action checks, audit và retention; contract metadata cũng có thể tiết lộ source/field names.

## 30. YAML policy-as-code: ràng buộc label với hành vi

YAML là **đặc tả minh họa**, không phải engine tự động hoạt động. Application phải có parser/evaluator/approval flow, cache invalidation, PEP adapters và contract tests.

~~~yaml
policy_id: LABEL_TO_CONTROL_ENFORCEMENT_EXAMPLE
version: 3
approval_state: illustrative_not_approved
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Anti-pattern
lesson: Label nhưng không có control

governance:
  source_inventory_ref: TRUSTED_DATA_ASSET_AND_COPY_REGISTRY
  label_registry_ref: APPROVED_LABEL_PROVENANCE
  purpose_registry_ref: APPROVED_PROCESSING_PURPOSES
  role_action_registry_ref: VERIFIED_ACTOR_ACTION_ASSIGNMENTS
  retention_registry_ref: APPROVED_RETENTION_AND_HOLDS
  copy_registry_ref: DATA_COPY_AND_RECIPIENT_LINEAGE
  high_risk_decision_approver: data_security_with_owner
  classification_downgrade_requires_review: true

labels:
  taxonomy_version: LABELS_V5
  allowed_states:
    - VERIFIED
    - PROPOSED
    - INHERITED_VALID
    - STALE
    - CONFLICTED
    - UNKNOWN
    - EXCEPTION_APPROVED
  unknown_handling: NO_RAW_EGRESS_AND_REVIEW_FOR_HIGH_RISK
  stale_label_handling: RE_EVALUATE_BEFORE_HIGH_RISK_ACTION
  declassification: AUTHORIZED_VERSIONED_WORKFLOW_ONLY

decision_contract:
  required_dimensions:
    - trusted_actor_identity
    - tenant_and_record_scope
    - resource_and_field_identity
    - action
    - purpose
    - recipient
    - classification_and_provenance
    - data_lifecycle_state
    - current_policy_version
  default_for_missing_authority: DENY_OR_SCOPED_SAFE_FALLBACK
  client_supplied_label_as_authority: prohibited
  raw_export_from_view_masked_permission: prohibited

control_obligations:
  customer_status:
    purpose_ref: VIEW_DELIVERY_STATUS
    action_ref: VIEW_STATUS
    fields_allowed:
      - ORDER_REF
      - DELIVERY_STATUS
      - ESTIMATED_DELIVERY_AT
    forbidden_raw_fields:
      - RECIPIENT_PHONE
      - PAYMENT_CREDENTIAL_REF
      - SUPPORT_NOTE
    peps:
      - RECORD_TENANT_AUTHORIZATION
      - DATABASE_FIELD_PROJECTION
      - SERVER_OUTPUT_DTO
      - ERROR_SCHEMA
      - GATEWAY_LOG_ALLOWLIST
  support_contact:
    purpose_ref: ASSIGNED_SUPPORT_CASE
    action_ref: VIEW_MASKED_CONTACT
    representation: SERVER_MASKED
    raw_export: requires_separate_action_and_approval
  event_status:
    purpose_ref: INTERNAL_STATUS_SYNC
    envelope_check: BODY_KEY_HEADERS
    peps:
      - PRODUCER_FIELD_ALLOWLIST
      - BROKER_SUBSCRIBER_AUTHORIZATION
      - CONSUMER_RETENTION_AND_DLQ
  external_export:
    purpose_ref: APPROVED_RECIPIENT_USE
    peps:
      - EXPORT_SERVICE_PDP
      - FIELD_AND_ROW_ALLOWLIST
      - OUTPUT_OBJECT_ACCESS
      - COPY_LEDGER_AND_DISPOSITION
  rag_tool:
    purpose_ref: AUTHORIZED_SUPPORT_ANSWER
    peps:
      - SOURCE_ACL_RETRIEVAL_FILTER
      - TOOL_OUTPUT_FIELD_MINIMIZATION
      - MODEL_RECIPIENT_AND_RETENTION_APPROVAL

lifecycle:
  source_and_copies_have_distinct_retention: true
  record_hold_overrides_destructive_action_when_authorized: true
  restore_reapplies_current_labels_and_tombstones: true
  deletion_accepted_not_equal_verified: true
  historical_vendor_copies: REPORT_PENDING_HELD_UNKNOWN_EXPLICITLY

verification:
  schema_presence_not_equal_runtime_enforcement: true
  actual_effective_permissions: required
  positive_business_tests: required
  negative_tenant_and_field_tests: required
  api_success_and_error_paths: required
  event_log_export_and_ai_sinks: when_applicable
  source_health_and_coverage: required
  high_risk_independent_verification: as_approved
  verified_scope_and_policy_version: always_report

metrics:
  - labeled_sources
  - labeled_but_unenforced_controls
  - verified_pep_coverage
  - unknown_or_stale_label_count
  - excess_sensitive_output_fields
  - source_connector_unhealthy
  - missing_policy_to_pep_bindings
  - raw_export_denials_and_verified_grants
  - historical_copy_outcomes
  - retention_and_deletion_failures

review_triggers:
  - new_field_or_schema_version
  - classification_or_taxonomy_changed
  - actor_role_or_tenant_mapping_changed
  - new_export_or_recipient_or_vendor
  - logging_apm_or_dlp_rule_changed
  - ai_tool_or_rag_index_changed
  - backup_restore_or_cdc_replay
  - retention_hold_or_data_subject_request
  - control_bypass_or_incident
  - scanner_missing_or_partial
~~~

### 30.1. Không đặt nhãn càng cao thì càng “allow less” một cách mù

Nhãn ảnh hưởng control requirements, còn decision phải có actor/action/purpose. Payment workflow được duyệt vẫn cần transaction references; customer status không cần dù user role “admin” ngoài scope.

### 30.2. YAML enforcement là hành động kỹ thuật

Một file YAML được merge không chứng minh server đọc policy, PEP đã deploy hoặc object ACL đã gắn. Review phải kiểm effective config, actual operation và negative/positive tests.

### 30.3. Không tự suy cách xử lý Unknown từ ví dụ

Ví dụ đặt “no raw egress for high risk” nhưng production phải được authority định nghĩa fallback theo risk, legitimate availability và obligations. Không bịa deadline hoặc nhãn pháp lý.

### 30.4. Tách policy binding failures khỏi detector false positives

Nếu detector đúng Restricted nhưng PEP không gắn rule, đó là enforcement gap. Nếu detector gắn sai nhãn, đó là classification quality problem. Có thể đồng thời xảy ra; remediation khác nhau.

## 31. PostgreSQL: lưu label, control bindings và verification facts

Để chứng minh không có anti-pattern “label-only”, cần biết **subject đã gắn nhãn, expected control point nào và actual verification outcome ra sao**. DDL dưới là mô hình PostgreSQL minh họa; production cần tenant-aware composite FKs/RLS, indexes, retention, event audit, allowed enum constraints và quyền write chỉ từ trusted evaluator.

~~~sql
CREATE TABLE governed_data_subjects (
    data_subject_ref       TEXT PRIMARY KEY,
    tenant_scope_ref       TEXT NOT NULL,
    subject_kind           TEXT NOT NULL,
    source_system_ref      TEXT NOT NULL,
    source_version_ref     TEXT NOT NULL,
    accountable_owner_ref  TEXT,
    purpose_profile_ref    TEXT,
    created_at             TIMESTAMPTZ NOT NULL,
    updated_at             TIMESTAMPTZ NOT NULL
);

CREATE TABLE governed_label_assignments (
    label_assignment_ref   TEXT PRIMARY KEY,
    data_subject_ref       TEXT NOT NULL,
    canonical_field_ref    TEXT,
    taxonomy_version_ref   TEXT NOT NULL,
    sensitivity_label_ref  TEXT NOT NULL,
    label_state            TEXT NOT NULL,
    label_provenance_ref   TEXT,
    verified_owner_ref     TEXT,
    observed_at            TIMESTAMPTZ,
    verified_at            TIMESTAMPTZ,
    FOREIGN KEY (data_subject_ref)
      REFERENCES governed_data_subjects(data_subject_ref)
);

CREATE TABLE governed_control_requirements (
    requirement_ref        TEXT PRIMARY KEY,
    data_subject_ref       TEXT NOT NULL,
    canonical_field_ref    TEXT,
    actor_profile_ref      TEXT NOT NULL,
    purpose_ref            TEXT NOT NULL,
    action_ref             TEXT NOT NULL,
    recipient_ref          TEXT NOT NULL,
    expected_effect        TEXT NOT NULL,
    target_pep_ref         TEXT NOT NULL,
    control_policy_ref     TEXT NOT NULL,
    policy_version_ref     TEXT NOT NULL,
    state                  TEXT NOT NULL,
    FOREIGN KEY (data_subject_ref)
      REFERENCES governed_data_subjects(data_subject_ref)
);

CREATE TABLE governed_control_verifications (
    verification_ref       TEXT PRIMARY KEY,
    requirement_ref        TEXT NOT NULL,
    deployment_version_ref TEXT,
    verification_state     TEXT NOT NULL,
    tested_actor_profile   TEXT,
    tested_action_ref      TEXT,
    tested_boundary_ref    TEXT,
    tested_source_health   TEXT,
    evidence_ref           TEXT,
    verified_at            TIMESTAMPTZ,
    verifier_role_ref      TEXT,
    FOREIGN KEY (requirement_ref)
      REFERENCES governed_control_requirements(requirement_ref)
);

CREATE TABLE governed_control_findings (
    finding_ref            TEXT PRIMARY KEY,
    requirement_ref        TEXT NOT NULL,
    risk_tier              TEXT NOT NULL,
    category               TEXT NOT NULL,
    owner_ref              TEXT,
    remediation_ref        TEXT,
    finding_state          TEXT NOT NULL,
    first_detected_at      TIMESTAMPTZ NOT NULL,
    latest_observed_at     TIMESTAMPTZ,
    evidence_ref           TEXT
);
~~~

### 31.1. Từ “subject” trong schema không phải data subject cá nhân

governed_data_subjects ở ví dụ dùng subjectRef như **đối tượng quản trị** (dataset/API/field), không phải người sở hữu dữ liệu cá nhân. Production nên chọn tên dễ hiểu như governed_assets để tránh nhầm privacy term data subject.

### 31.2. Label presence và PEP verification là hai facts

Một label assignment có thể VERIFIED, nhưng có 4 control_requirements mà chỉ 2 được SINK_VERIFIED. Báo thiếu 2 control, không ghi “đã bảo vệ” chỉ vì label hiện diện.

### 31.3. Lịch sử verification cần immutable event source

Latest status có thể bị overwritten; cần append-only event record/provenance cho ai approve, khi nào, ruleVersion và actual readback. DDL minh họa chưa có event journal chi tiết.

### 31.4. Tenant isolation

FK chỉ theo data_subject_ref không tự ràng tenant của child và parent; production bổ sung tenant-aware composite keys, RLS/ABAC và server-side authorization. Không dùng tenantRef từ request làm authority.

### 31.5. Evidence có thể nhạy cảm

Tested boundary/fieldRef names, source registry và evidenceRef có thể tiết lộ data flows; điều khiển read/export quyền, audit và retention. Không lưu raw matched phone/password vào tables.

## 32. SQL: tìm control requirements chưa có effective verification

Truy vấn sau lấy latest verification state theo requirement trong scope được backend cấp. Nó **không tự chứng minh** outcome trên data plane; chỉ tổng hợp findings dựa trên evaluator evidence.

~~~sql
WITH latest_verification AS (
    SELECT DISTINCT ON (v.requirement_ref)
        v.requirement_ref,
        v.verification_state,
        v.tested_source_health,
        v.evidence_ref,
        v.verified_at
    FROM governed_control_verifications AS v
    ORDER BY
        v.requirement_ref,
        v.verified_at DESC NULLS LAST,
        v.verification_ref DESC
)
SELECT
    r.requirement_ref,
    r.data_subject_ref,
    r.canonical_field_ref,
    r.action_ref,
    r.expected_effect,
    r.target_pep_ref,
    r.policy_version_ref,
    COALESCE(v.verification_state, 'UNVERIFIED')
      AS verification_state,
    v.verified_at,
    v.tested_source_health,
    v.evidence_ref
FROM governed_control_requirements AS r
JOIN governed_data_subjects AS s
  ON s.data_subject_ref = r.data_subject_ref
LEFT JOIN latest_verification AS v
  ON v.requirement_ref = r.requirement_ref
WHERE s.tenant_scope_ref = :authorized_tenant_scope_ref
  AND r.state = 'ACTIVE'
  AND (
      v.verification_state IS NULL
      OR v.verification_state <> 'VERIFIED_IN_SCOPE'
      OR v.evidence_ref IS NULL
      OR v.tested_source_health <> 'HEALTHY'
      OR v.verified_at < :freshness_cutoff
  )
ORDER BY r.action_ref, r.data_subject_ref;
~~~

### 32.1. VERIFIED_IN_SCOPE cần ranh giới cụ thể

Một verification của API success v2 không phải proof cho endpoint error v1 hoặc Kafka. Truy vấn giả định evaluator đã tách requirementRef theo exact PEP+profile+tested boundary và đánh giá freshness/version.

### 32.2. Latest verification không có quyền tự đóng policy gap

Một test smoke chạy mới hơn nhưng khác deploymentVersion không nên overwrite test relevant. Production cần filter exact current deployed version/policyVersion và qualified verification type, không chỉ timestamp.

### 32.3. No evidence khác no requirement

Nếu policy chưa materialize control requirements cho một source mới, query không thấy gì. Phải có **expected control obligation reconciliation** từ trusted data inventory/purpose registry, không chỉ count rows có sẵn.

### 32.4. OVERDUE/UNKNOWN không bị loại

Nếu reviewer không có quyền scan sink, verification_state=PARTIAL/UNKNOWN; source health là first-class. Không gán VERIFIED do truy vấn trả empty sau 403.

## 33. SQL: đo labeled-but-unenforced theo control obligations

Một metric contract có thể định nghĩa **labeled-but-unenforced requirements** là active control requirements thuộc labeled subjects mà **chưa có qualified fresh verification**. Đây là *control–boundary requirements count*, không phải số unique field identities.

~~~sql
WITH latest_per_requirement AS (
    SELECT DISTINCT ON (requirement_ref)
        requirement_ref,
        verification_state,
        tested_source_health,
        verified_at,
        evidence_ref
    FROM governed_control_verifications
    ORDER BY
        requirement_ref,
        verified_at DESC NULLS LAST,
        verification_ref DESC
)
SELECT
    r.action_ref,
    r.expected_effect,
    COUNT(DISTINCT r.requirement_ref)
      AS total_control_requirements,
    COUNT(DISTINCT r.requirement_ref) FILTER (
      WHERE v.verification_state = 'VERIFIED_IN_SCOPE'
        AND v.tested_source_health = 'HEALTHY'
        AND v.evidence_ref IS NOT NULL
        AND v.verified_at >= :freshness_cutoff
    ) AS currently_verified,
    COUNT(DISTINCT r.requirement_ref) FILTER (
      WHERE v.verification_state IS NULL
         OR v.verification_state <> 'VERIFIED_IN_SCOPE'
         OR v.tested_source_health IS DISTINCT FROM 'HEALTHY'
         OR v.evidence_ref IS NULL
         OR v.verified_at < :freshness_cutoff
    ) AS unenforced_or_unverified
FROM governed_control_requirements r
JOIN governed_data_subjects s
  ON s.data_subject_ref = r.data_subject_ref
JOIN governed_label_assignments l
  ON l.data_subject_ref = s.data_subject_ref
LEFT JOIN latest_per_requirement v
  ON v.requirement_ref = r.requirement_ref
WHERE s.tenant_scope_ref = :authorized_tenant_scope_ref
  AND r.state = 'ACTIVE'
GROUP BY r.action_ref, r.expected_effect
ORDER BY r.action_ref, r.expected_effect;
~~~

### 33.1. “Unenforced_or_unverified” không luôn là proven vulnerability

Một PEP có thể thực thi đúng nhưng chưa có evidence hợp lệ. Phân biệt PROVEN_BYPASS, CONFIGURED_UNVERIFIED, PARTIAL, UNREACHABLE và VERIFIED_OK; không báo mọi thiếu test là breach.

### 33.2. Nguy cơ double count field-label rows

JOIN label assignments có thể tạo duplicates khi một subject có nhiều fields/versions. COUNT DISTINCT requirement_ref bảo vệ một mức, nhưng production phải bind label assignment đúng fieldRef/current schema/policy để tránh stale assignment vẫn được tính.

### 33.3. Expected obligations vẫn là nguồn khác

Nếu một service có no control_requirements rows dù label Restricted, SQL có thể trả zero. Cần policy materializer từ inventory và owner-reviewed control matrix; đối chiếu expected vs actual.

### 33.4. Denominator zero là N/A

Tỷ lệ verified/required khi total=0 phải N/A, không 100%. Nếu source inventory còn Unknown, báo coverage giới hạn.

## 34. Java: policy gate đánh giá thiếu label hoặc thiếu PEP

Ví dụ Java 17+ bên dưới là bộ kiểm tra đơn giản cho **control readiness**. Các booleans phải được trusted adapters điền từ policy, deployment, actual access verification và evidence; không nhận trực tiếp từ HTTP caller.

~~~java
import java.util.Objects;

enum ControlGateEffect {
    READY_FOR_SCOPED_USE,
    HOLD_FOR_REVIEW,
    BLOCK
}

record TrustedLabelFacts(
    String resourceRef,
    String classificationRef,
    String labelState,
    boolean ownerAndProvenanceCurrent,
    boolean purposeAndRecipientApproved
) {}

record EnforcementFacts(
    boolean policyBindingExists,
    boolean pepConfiguredForAction,
    boolean pepDeployedAtBoundary,
    boolean actualNegativeAccessTestPassed,
    boolean actualPositiveBusinessTestPassed,
    boolean sensitiveOutputFieldsAbsentWhenNotNeeded,
    boolean sinkAndErrorPathScopeVerified,
    boolean connectorHealthSufficient,
    boolean verificationEvidenceCurrent
) {}

record ControlGateResult(
    ControlGateEffect effect,
    String reasonCode
) {
    boolean ready() {
        return effect == ControlGateEffect.READY_FOR_SCOPED_USE;
    }
}

public final class LabelToControlGate {

    public ControlGateResult evaluate(
        TrustedLabelFacts label,
        EnforcementFacts controls
    ) {
        Objects.requireNonNull(label, "label");
        Objects.requireNonNull(controls, "controls");

        if (label.resourceRef() == null
            || label.resourceRef().isBlank()
            || label.classificationRef() == null) {
            return hold("RESOURCE_OR_LABEL_UNKNOWN");
        }
        if (!"VERIFIED".equals(label.labelState())
            || !label.ownerAndProvenanceCurrent()) {
            return hold("LABEL_NOT_TRUSTED_OR_STALE");
        }
        if (!label.purposeAndRecipientApproved()) {
            return block("PURPOSE_OR_RECIPIENT_NOT_APPROVED");
        }
        if (!controls.policyBindingExists()) {
            return block("LABEL_WITHOUT_POLICY_BINDING");
        }
        if (!controls.pepConfiguredForAction()) {
            return block("POLICY_WITHOUT_PEP");
        }
        if (!controls.pepDeployedAtBoundary()) {
            return block("PEP_NOT_DEPLOYED");
        }
        if (!controls.connectorHealthSufficient()
            || !controls.verificationEvidenceCurrent()) {
            return hold("CONTROL_EVIDENCE_NOT_CURRENT");
        }
        if (!controls.actualNegativeAccessTestPassed()
            || !controls.sensitiveOutputFieldsAbsentWhenNotNeeded()
            || !controls.sinkAndErrorPathScopeVerified()) {
            return block("EFFECTIVE_ACCESS_OR_DATA_EGRESS_FAILED");
        }
        if (!controls.actualPositiveBusinessTestPassed()) {
            return block("NECESSARY_FUNCTIONALITY_BROKEN");
        }
        return new ControlGateResult(
            ControlGateEffect.READY_FOR_SCOPED_USE,
            "TRUSTED_LABEL_AND_BOUNDARY_CONTROLS_VERIFIED"
        );
    }

    private static ControlGateResult hold(String reason) {
        return new ControlGateResult(
            ControlGateEffect.HOLD_FOR_REVIEW, reason
        );
    }

    private static ControlGateResult block(String reason) {
        return new ControlGateResult(
            ControlGateEffect.BLOCK, reason
        );
    }
}
~~~

### 34.1. Gate không nên approve chỉ vì source tag tồn tại

policyBindingExists, PEP deployed, runtime tests và source health phải đồng thời hợp lệ; code deliberately phân biệt LABEL_NOT_TRUSTED và LABEL_WITHOUT_POLICY_BINDING.

### 34.2. Scope của evidence phụ thuộc action

Một VIEW_STATUS test không chứng minh EXPORT_RAW. Trong production evaluator cần match exact policyVersion, actor/action, resource/tenant, recipient, test paths, deployment/version và evidence freshness.

### 34.3. READY_FOR_SCOPED_USE không là universal compliance

Result chỉ chứng minh trong scope có evidence. Historical copies, third-party recipients, backups/deletion có control requirements khác; cần review/verify riêng.

### 34.4. Thiếu label có thể chưa cần chặn toàn Availability

Đối với action high-risk/raw export, policy có thể block/review; các action public-safe với approved fallback có thể tiếp tục tùy authority. Ví dụ gate chọn HOLD, nhưng business deployment phải thiết kế fallback theo policy và safety.

### 34.5. No raw values in decision

Các records giữ opaque refs/booleans, không chứa phone, token hay full source payload. Reason codes bounded để không rò data qua audit/logs.

## 35. Spring Boot: tích hợp gate và tách trusted fact sources

Một REST endpoint có thể expose trạng thái control readiness cho governance operators nhưng không phải để client tự gửi các flags VERIFIED. Backend cần đọc facts từ authoritative catalog/policy store và adapters kiểm actual PEP.

~~~java
import org.springframework.stereotype.Service;

public interface TrustedClassificationProvider {
    TrustedLabelFacts requireCurrentLabel(String controlledSubjectRef);
}

public interface EffectiveControlEvidenceProvider {
    EnforcementFacts loadEffectiveEvidence(
        String controlledSubjectRef,
        String actorProfileRef,
        String actionRef,
        String policyVersionRef
    );
}

public interface AuthorizedGovernanceCaller {
    void requireControlReviewPermission(String controlledSubjectRef);
    String actorRef();
}

public interface ControlDecisionAudit {
    void appendDecision(
        String subjectRef,
        String actorRef,
        String reasonCode
    );
}

public record ScopedControlResult(
    String controlledSubjectRef,
    String effect,
    String reasonCode
) {}

@Service
public final class DataLabelControlReviewService {

    private final TrustedClassificationProvider classification;
    private final EffectiveControlEvidenceProvider effectiveControls;
    private final AuthorizedGovernanceCaller caller;
    private final ControlDecisionAudit audit;
    private final LabelToControlGate gate;

    public DataLabelControlReviewService(
        TrustedClassificationProvider classification,
        EffectiveControlEvidenceProvider effectiveControls,
        AuthorizedGovernanceCaller caller,
        ControlDecisionAudit audit,
        LabelToControlGate gate
    ) {
        this.classification = classification;
        this.effectiveControls = effectiveControls;
        this.caller = caller;
        this.audit = audit;
        this.gate = gate;
    }

    public ScopedControlResult assess(
        String controlledSubjectRef,
        String actorProfileRef,
        String actionRef,
        String policyVersionRef
    ) {
        caller.requireControlReviewPermission(controlledSubjectRef);

        TrustedLabelFacts label =
            classification.requireCurrentLabel(controlledSubjectRef);

        EnforcementFacts evidence =
            effectiveControls.loadEffectiveEvidence(
                controlledSubjectRef,
                actorProfileRef,
                actionRef,
                policyVersionRef
            );

        ControlGateResult result = gate.evaluate(label, evidence);

        audit.appendDecision(
            controlledSubjectRef,
            caller.actorRef(),
            result.reasonCode()
        );

        return new ScopedControlResult(
            controlledSubjectRef,
            result.effect().name(),
            result.reasonCode()
        );
    }
}
~~~

### 35.1. Đây là review service, không phải runtime authorization thay thế

Service giúp chấm control readiness/verification; các **PEP của API, DB, broker, export** vẫn phải chặn dữ liệu ngay khi request xảy ra. Không lấy report green hôm qua làm bypass cho request hiện tại.

### 35.2. Wire Spring bean

LabelToControlGate là Java class thuần; cần đăng ký @Bean hoặc @Component trong Spring configuration và cấu hình authentication, RLS, input validation, API rights, typed errors. Snippets chỉ minh họa trách nhiệm.

### 35.3. Scope attack

Nếu reviewer A gửi controlledSubjectRef của tenant B, requireControlReviewPermission phải deny trước khi load evidence nhạy cảm. Actor profile/policy version phải được giới hạn theo approved review scope, không cho caller tùy ý giả verdict.

### 35.4. Cache, transaction và policy drift

Label/PEP evidence có thể thay giữa calls. Production nên pin exact versions và snapshotRef, revalidate khi có change, không nhập nhằng proof từ deployment v2 với actual PEP v3. Audit failures không được nuốt gây false completed.

### 35.5. Response tối thiểu

Không trả raw field examples hoặc full policies có secrets trong governance endpoint; effect/reasonCode/opaque refs là đủ cho nhiều workflow, chi tiết evidence ở protected store.

## 36. JUnit: test chống label-only, Unknown và broken functionality

Các unit tests dùng Java 17+ và JUnit Jupiter; helpers tạo synthetic metadata. Chúng xác minh logic gating, **không thay integration tests với deployed PEP**.

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

public class LabelToControlGateTest {

    private final LabelToControlGate gate = new LabelToControlGate();

    private TrustedLabelFacts trusted() {
        return new TrustedLabelFacts(
            "synthetic-resource",
            "CONFIDENTIAL",
            "VERIFIED",
            true,
            true
        );
    }

    private EnforcementFacts controls(
        boolean binding,
        boolean pepDeployed,
        boolean deniedWrongActor,
        boolean positiveBusinessWorks
    ) {
        return new EnforcementFacts(
            binding,                  // policy binding exists
            true,                     // configured PEP
            pepDeployed,              // deployed PEP
            deniedWrongActor,         // negative test
            positiveBusinessWorks,    // positive test
            true,                     // no unnecessary fields
            true,                     // sink/error paths
            true,                     // source health
            true                      // fresh evidence
        );
    }

    @Test
    void labelAloneDoesNotPermitSensitiveAccess() {
        ControlGateResult result = gate.evaluate(
            trusted(),
            controls(false, false, false, true)
        );
        assertEquals(ControlGateEffect.BLOCK, result.effect());
        assertEquals("LABEL_WITHOUT_POLICY_BINDING", result.reasonCode());
    }

    @Test
    void configuredButNotDeployedPEPIsNotEnough() {
        ControlGateResult result = gate.evaluate(
            trusted(),
            controls(true, false, false, true)
        );
        assertEquals(ControlGateEffect.BLOCK, result.effect());
        assertEquals("PEP_NOT_DEPLOYED", result.reasonCode());
    }

    @Test
    void actualUnauthorizedReaderMustBeDenied() {
        ControlGateResult result = gate.evaluate(
            trusted(),
            controls(true, true, false, true)
        );
        assertEquals(ControlGateEffect.BLOCK, result.effect());
        assertEquals(
            "EFFECTIVE_ACCESS_OR_DATA_EGRESS_FAILED",
            result.reasonCode()
        );
    }

    @Test
    void missingNecessaryFunctionIsNotGoodMinimization() {
        ControlGateResult result = gate.evaluate(
            trusted(),
            controls(true, true, true, false)
        );
        assertEquals(ControlGateEffect.BLOCK, result.effect());
        assertEquals("NECESSARY_FUNCTIONALITY_BROKEN", result.reasonCode());
    }

    @Test
    void staleOrUnknownLabelNeedsReview() {
        TrustedLabelFacts unknown = new TrustedLabelFacts(
            "synthetic-resource",
            "UNKNOWN",
            "UNKNOWN",
            false,
            false
        );
        ControlGateResult result = gate.evaluate(
            unknown,
            controls(true, true, true, true)
        );
        assertEquals(
            ControlGateEffect.HOLD_FOR_REVIEW,
            result.effect()
        );
    }

    @Test
    void trustedLabelWithVerifiedPEPsMayPassInScope() {
        ControlGateResult result = gate.evaluate(
            trusted(),
            controls(true, true, true, true)
        );
        assertTrue(result.ready());
        assertEquals(
            "TRUSTED_LABEL_AND_BOUNDARY_CONTROLS_VERIFIED",
            result.reasonCode()
        );
    }

    @Test
    void unhealthySinkCannotBeCalledVerified() {
        EnforcementFacts stale = new EnforcementFacts(
            true, true, true, true, true,
            true, true,
            false, // unhealthy connector
            false  // stale evidence
        );
        ControlGateResult result = gate.evaluate(
            trusted(), stale
        );
        assertEquals(
            ControlGateEffect.HOLD_FOR_REVIEW,
            result.effect()
        );
    }
}
~~~

### 36.1. Negative and positive tests cùng là exit gates

Nếu đúng nhãn nhưng user không được quyền vẫn đọc được raw, fail. Nếu deny tất cả khiến courier/payment use-case hợp lệ hỏng, cũng fail. Control đúng phải **deny wrong paths và serve only necessary data to allowed paths**.

### 36.2. Test provider spoofing

Bổ sung integration tests nơi client gửi classification=Public, tenantRef của người khác, action=EXPORT_RAW, policyVersion cũ và fake evidenceRef. Backend không nhận chúng làm authority.

### 36.3. Test PEP có hiệu lực với actual payload

Unit gate có booleans giả lập; runtime tests phải gọi endpoint, kiểm body không chứa raw paths/values, kiểm content ở downstream log/broker/export sinks và source health.

### 36.4. Fallback/error behavior

Thử PDP unavailable, policy cache stale, I/O errors, DLP monitor-only, GraphQL resolver fallback và service account bypass. Theo approved policy, không tự ALLOW_RAW khi control plane lỗi.

## 37. Integration, contract và end-to-end verification

Một lộ trình test chống label-only nên bao gồm **ngữ nghĩa policy**, **runtime PEP**, **bảo vệ bản sao** và **vận hành đúng**.

### 37.1. API tests

- Authorized customer GET status trả 3 fields cần, không recipientPhone/paymentCredentialRef/supportNote.
- User tenant A không đọc order thuộc tenant B dù biết orderRef.
- Support được masked contact trong assigned case, không raw export.
- Error 400/403/500 không echo body, headers hoặc debug stack có sensitive values.
- GraphQL nested resolver, pagination, search suggestions, legacy v1 routes không bypass.
- CSS disabled/devtools/network inspect không thấy raw fields client không cần.

### 37.2. DB/query tests

- ORM query không SELECT * trong status workflow; actual SQL/read projection đúng.
- Service DB principal không có blanket raw column grants ngoài scope.
- Row-level/tenant isolation bật và kiểm effective database roles.
- Query logs, slow query traces, bind values không chứa raw sensitive values trái policy.
- Computed contactLine không làm ẩn PII khỏi semantic lineage.

### 37.3. Export/event/log tests

- Export action kiểm riêng; denied users không tạo file hoặc signed link.
- Kafka event body, headers, key, DLQ và archived versions theo policy.
- Synthetic canary không xuất trong app log, gateway/APM/collector/third-party sink.
- Object storage effective public access deny, tags preserved and IAM bound.
- Vendor deletion accepted không auto VERIFIED_DISPOSED.
- Replay/restore không phục hồi records đã bị delete/correct hoặc nhãn đã nâng.

### 37.4. AI/nonprod tests

- RAG chunk của tenant khác vắng khỏi retrieved tool response trước model.
- Model vendor/tool output không nhận raw notes ngoài purpose.
- Production data không clone tùy ý vào CI; fake canary/credentials không gửi external services.
- Model training dataset purpose khác operations được owner approve.
- AI index deletion và label update propagate theo sourceVersion/copy ledger.

### 37.5. Governance and observability tests

- New source/field tạo expected control obligations, không bị missing dashboard.
- Label Unknown/conflicted/stale không auto Public.
- DLP detector 403/partial pagination tạo coverage gap.
- Policy/downgrade/exception cần approved actor và expiry.
- Evidence stale/PEP drift không được marked full verified.
- Exceptions và hold-specific decisions không làm mất quyền audit/retention.

## 38. CI/CD gates: kiểm “label có PEP” trước khi release

Một policy change/data schema change nên kích hoạt test/action plan, không chỉ ghi label trong catalog.

~~~mermaid
flowchart TD
    A["Schema / source / classification change"] --> B["Trusted field and purpose diff"]
    B --> C["Expected control obligations materializer"]
    C --> D{"Every required boundary has PEP mapping?"}
    D -->|No| E["Block or route scoped review"]
    D -->|Yes| F["Compile policy and API/event/export contracts"]
    F --> G["Static DTO/SQL/IAM/DLP checks"]
    G --> H["Synthetic positive + negative runtime tests"]
    H --> I{"PEP and business tests pass?"}
    I -->|No| J["Reject release with finding"]
    I -->|Yes| K["Deploy with version pinning"]
    K --> L["Verify actual target/sink state"]
    L --> M{"Evidence + source health sufficient?"}
    M -->|No| N["Partial/Unknown and escalation"]
    M -->|Yes| O["Verified within documented scope"]
    O --> P["Monitor drift, new copies and exceptions"]
~~~

### 38.1. Không hardcode blanket deny không được review

Một build gate có thể block high-risk raw egress nhưng với other environments/actions cần approved policy-aware handling. Nếu có legal availability duty, blocker workflow phải có controlled escalation, không cho developer disable test âm thầm.

### 38.2. Khi kiểm bằng sample data

Dùng synthetic marked tokens và mock tenants, hạn external egress. Không đổ production records vào CI stdout, artifact report hoặc issue tracker để minh họa secret leak.

### 38.3. Release green chưa chứng minh production healthy

Deployment config/roles/gateway versions có thể khác CI; actual effective access/sink readback và canary runtime tests sau deploy là cần thiết. Không dùng codeMerged=true làm control_verified=true.

### 38.4. Policy drift trigger

Thay taxonomy, source schema, model provider, new SaaS recipient, APM SDK, bucket policy, backup restore và exception expiry phải invalidate affected evidence and trigger review.

## 39. Metrics: đo label coverage khác control coverage

Không lấy “tỷ lệ assets gắn nhãn” làm KPI bảo vệ dữ liệu duy nhất. Một chương trình tốt theo dõi **expected controls và verified effects**.

| Metric | Numerator / denominator | Ý nghĩa |
|---|---|---|
| Classified asset coverage | Verified-labeled assets / expected in-scope assets | Độ phủ nhãn |
| Field label coverage | Verified field identities / eligible field identities | Độ phủ field |
| Expected control coverage | Required PEP bindings materialized / expected policy obligations | Control design completeness |
| Deployed PEP coverage | Obligations with deployed PEP / expected obligations | Deployment |
| Verified PEP coverage | Requirements actual tested pass / eligible requirements | Enforcement proof |
| Labeled-but-unenforced | Labeled requirements with no passing effective PEP | Anti-pattern trực tiếp |
| High-risk residual fields | Restricted/Unknown fields still exposed outside purpose | Risk priority |
| Evidence freshness | Current verified evidence / required evidence | Trustworthiness |
| Unknown/partial source coverage | Unobservable/partial scopes / planned scopes | Monitoring gaps |
| Newly added unreviewed fields | Schema changes without trusted policy binding | Drift |
| Export access violations | Denied/allowed by actual purpose and actor | Egress oversight |
| Historical copy outcomes | Verified/Pending/Held/Unknown per copy | Lifecycle |
| Retention/deletion failures | Overdue verified disposition actions | Lời hứa lifecycle |
| Regression/recurrence | Previously fixed bypass paths reappearing | Operational resilience |

### 39.1. Công thức minh họa

Với tập \(O\) = expected control obligations trong đúng scope và \(V\subseteq O\) = obligations có **valid current runtime verification**:

\[
ControlCoverage = \frac{|V|}{|O|},\quad |O|>0.
\]

\[
LabeledButUnenforced = |\{o\in O: label(o)\;present \land o\notin V\}|.
\]

Nếu \(|O|=0\), ratio N/A, **không** gọi 100%. Nếu expected obligations chưa đầy đủ do inventory missing, phải báo Unknown/coverage limitation.

### 39.2. “Unverified” khác “exploitable”

Một PEP có thể hoạt động nhưng chưa test; báo CONFIGURED_UNVERIFIED/PARTIAL. Một test chứng minh unapproved raw egress là PROVEN_BYPASS. Cả hai cần action nhưng mức ưu tiên khác.

### 39.3. Risk-tier view

Một Restricted field exposed ngoài scope quan trọng hơn hàng trăm Public controls chưa test; metrics theo classification, action, recipient, boundary và active incident, không chỉ tổng phần trăm.

### 39.4. Business correctness

Control coverage không thể thưởng “deny all” khi nghiệp vụ đúng quyền bị vô hiệu. Necessary-field completeness và legitimate-transaction acceptance là companion metrics.

## 40. Prometheus/PromQL: aggregate và source health

Exporter publish aggregate counts/gauges từ **một snapshot nhất quán**. Không gửi fieldRef, customerRef, raw URL, orderRef, evidenceRef vào timeseries labels.

~~~text
label_control_expected_requirements{environment="production",boundary_type="api_response",risk_tier="high"} 40
label_control_verified_requirements{environment="production",boundary_type="api_response",risk_tier="high"} 31
label_control_unverified_requirements{environment="production",boundary_type="api_response",risk_tier="high"} 9
label_control_proven_bypasses{environment="production",boundary_type="api_response",risk_tier="high"} 1
label_control_unknown_sources{environment="production",source_type="saas"} 2
label_control_excess_sensitive_fields{environment="production",risk_tier="restricted"} 1
label_control_copy_pending{environment="production",copy_type="external"} 3
label_control_snapshot_timestamp_seconds{environment="production"} 1796040000
~~~

### 40.1. Verified control coverage

~~~promql
sum by (environment, boundary_type, risk_tier) (
  label_control_verified_requirements
)
/
sum by (environment, boundary_type, risk_tier) (
  label_control_expected_requirements
)
~~~

Mẫu số zero hoặc missing series phải hiển thị N/A và status health. Không coi exporter missing = zero gap.

### 40.2. Proven bypass alerts

~~~promql
sum by (environment, boundary_type, risk_tier) (
  label_control_proven_bypasses
) > 0
~~~

Threshold/route severity do approved incident policy quyết; một high-risk public exposed field có thể cần response ngay dù coverage rate 99%.

### 40.3. Staleness

~~~promql
time()
-
label_control_snapshot_timestamp_seconds{
  environment="production"
}
~~~

Freshness objective phụ thuộc source criticality/volatility; không có số phút/ngày mặc định cho mọi system.

### 40.4. Gauge vs counter

Verified requirements có thể giảm sau label/policy change hoặc source loss, nên là snapshot gauge, không dùng rate()/increase() như monotonic counter. Nếu cần incidents per hour, tạo event counter riêng với dedup/idempotency.

### 40.5. Cảnh báo source outage

Một dashboard “0 PII leaks” có thể sai khi scanner 403 hoặc DLP monitor disabled. Export source health/lastHealthyAt, planned inventory coverage và Unknown counts; alert on silence.

## 41. Xếp hạng mức ưu tiên khi nhãn không có control

Một control gap có thể là architecture debt hoặc active incident. Cần phân loại theo **effective exposure, sensitivity, recipient, exploitability/context, volume và current obligations** thay vì chỉ nhìn label.

| Kịch bản | Ví dụ | Hành động phù hợp |
|---|---|---|
| Active raw Restricted exposure | Public object chứa credential | Incident containment/rotate secrets |
| Wrong tenant data accessible | BOLA customer API | Incident/security response |
| External raw export without purpose | Vendor CSV copy | Stop egress, copy ledger, sponsor |
| PEP configured but not tested | Internal dashboard, no negative tests | Verification backlog with due |
| Label unknown on unscannable docs | Encrypted archive | Conservative access and owner review |
| Policy cache stale | Raw allowed after label upgrade | Revalidation/invalidation fix |
| UI masking only | Network has Confidential phone | Backend DTO remediation |
| DLP monitor-only on high-risk channel | Alerts without block despite required policy | Enforce/test channel decision |
| Deletion job failed | Expired records/copies retained | Lifecycle remediation/hold check |
| Unauthorized backup restore | Old raw data re-served | Restore gate incident review |
| New analytics use without purpose | Operations dataset used for marketing | Purpose/recipient governance |
| Static low-risk document lacks test | Minor internal metadata | Scheduled assurance |

### 41.1. Không biến mọi thiếu evidence thành breach

Nếu không có proof, trạng thái UNVERIFIED/UNKNOWN; investigate và deadline theo risk. Nếu confirmed unauthorized raw access, escalation nghiêm trọng hơn và cần containment.

### 41.2. Security incident khác governance review

Active leak phải theo incident response, không chờ quarterly data classification review. Review calendar dùng cho root cause/permanent correction và tracking residual copies.

### 41.3. Sự cố có thể vượt label taxonomy

Một token Active trong public log nguy hiểm dù nguồn catalog ghi Internal. Risk assessment dựa actual content/context, source labels không phải ceiling cho severity.

## 42. Runbook: khi phát hiện dữ liệu có nhãn nhưng vẫn lộ

1. **Ghi đúng scope:** sourceRef/fieldRef/record family, trusted label/version, actor/action/purpose/recipient, observed boundary/deployment, detectedAt, severity và controlled evidenceRef. Không copy raw values vào ticket.
2. **Phân biệt signal:** confirmed raw egress, configuration-only gap, failed test, missing PEP mapping, Unknown/stale label hay scanner outage.
3. **Escalate nếu active exposure:** public Restricted object, cross-tenant access, active credential, external raw export có thể cần incident containment ngay.
4. **Contain đúng ranh giới:** disable unsafe endpoint/export, restrict object/role, revoke risky link, apply server-side field projection, rotate exposed secrets khi appropriate; giữ legitimate safe operations.
5. **Xác minh actual actors:** test verified principal, resource rights, tenant, action, recipient. Không tin UI labels hoặc user-supplied classification.
6. **Truy nguyên policy binding:** expected control matrix, PDP version, PEP deployment, cache invalidation, audit obligation, exceptions.
7. **Kiểm toàn bộ egress paths:** API success/error, GraphQL, direct DB/export, Kafka body/key/header/DLQ, gateway/APM, SaaS, AI tool, caching and old versions.
8. **Phân loại affected copies:** source, snapshots, exports, local downloads, external recipients, logs, warehouse, RAG index, backups. Dùng per-copy statuses thay universal erased claim.
9. **Đánh giá retention/hold/deletion:** không xóa bừa dữ liệu cần hold/DR; dùng authorized disposition và restore gates.
10. **Sửa root cause:** record-level/field-level authorization, DTO/projection, DLP PEP bindings, service IAM, event schema, log allowlist, vendor controls; không chỉ sửa icon label.
11. **Chặn recurrence:** strict schema/CI tests, negative access + positive functionality, synthetic canary sink checks, source health and drift alerts.
12. **Revalidate in production scope:** actual effective permissions/target ACLs, all relevant versions, evidence timestamp and independent verifier khi policy yêu cầu.
13. **Tách closure:** review có thể complete with actions, remediation còn pending; incident containment không chứng minh historical copies đã được disposed.
14. **Báo cáo:** confirmed paths fixed, residual Unknown/Pending/Held, detection gaps, root cause, policy revision và owner/next action.
15. **Đặt review trigger:** khi label, schema, recipient, SDK, policy, backup restore hoặc export feature đổi, re-run affected verification.

### 42.1. Không dùng thao tác destructive để “đóng nhanh”

Xóa backup vault/shared key hoặc production logs không đúng hold/recovery policy có thể hủy evidence và Availability. Dùng incident/evidence handling và approved disposition.

### 42.2. Không log payload gây lỗi trong lúc điều tra

Synthetic canaries và controlled forensic vault thích hợp hơn việc paste real phone/secret vào Slack, ticket hay metrics; mọi copy phục vụ điều tra cũng có lifecycle.

### 42.3. Close gate phải là data-plane result

PR merged, YAML updated hay tag applied chưa đủ. Reviewer phải thấy actual denied access/omitted fields và current source/sink health; nhãn/traces có thể stale.

## 43. Case study: API giao hàng “đã gắn Confidential” nhưng trả raw

### 43.1. Bối cảnh kỹ thuật

Một nền tảng giả lập gồm Order Service (Spring Boot), PostgreSQL, Redis cache, Kafka topic, data warehouse, cloud exports, Support SaaS, APM/log collector, backup vault và RAG support assistant. Data catalog gắn recipientPhone=Confidential, paymentCredentialRef=Restricted, supportNote=Unknown và deliveryStatus=Internal. Product muốn một khách xem trạng thái đơn mà **không** thấy dữ liệu cần cho courier hoặc payment workflows.

### 43.2. Hành vi trước khi sửa

~~~json
{
  "orderRef": "ORDER_FAKE_01234",
  "deliveryStatus": "IN_TRANSIT",
  "estimatedDeliveryAt": "2026-11-30T12:00:00Z",
  "recipientPhone": "SYNTHETIC_PHONE_ONLY",
  "shippingAddress": "SYNTHETIC_ADDRESS_ONLY",
  "paymentCredentialRef": "SYNTHETIC_TOKEN_REF",
  "supportNote": "SYNTHETIC_TEST_NOTE",
  "internalRiskScore": 42
}
~~~

API trả toàn OrderEntity; frontend chỉ hiển thị 3 trường đầu. Catalog đã “classified 100% fields”, nhưng response có 5 fields ngoài purpose. Một service account còn được xuất CSV, logs ghi query parameters, và Kafka old event v1 chứa recipientPhone ở key.

### 43.3. Hình thức false green

Dashboard báo 8/8 fields labeled và DLP EMAIL zero findings. Nhưng không có API_RESPONSE PEP binding, export service chỉ kiểm isAuthenticated, Kafka broker không phân biệt subscriber, gateway vẫn log raw URL. **Classification coverage=100%** không nói gì về những controls chưa có.

### 43.4. Control matrix phải được chốt

| Boundary | Purpose/actor | Expected enforcement | Test |
|---|---|---|---|
| Customer status API | VIEW_STATUS customer | Omit 5 dư, verify record owner | Network JSON + BOLA |
| DB read | Status service identity | 3 field projection + tenant filter | Actual query/grants |
| Support contact | Assigned case support | Server masked profile | No raw in browser/network |
| Courier task | Active task/courier | Scoped raw contact if approved | Authorized case + expiry |
| Payment job | Approved reconciliation | Minimal payment reference | Job grants |
| Bulk export | Separate export actor/approval | No raw export by VIEW_STATUS | Export negative test |
| Kafka delivery event | Status consumers | Minimal body/key/header | Consumer schema test |
| App/gateway/APM | Diagnostics | Metadata only | Synthetic canary across sinks |
| RAG support bot | Authorized support retrieval | Source ACL + tool projection | Cross-tenant retrieval test |
| Redis/CDN | Status client | Purge/restrict old raw cached versions | Access and copy ledger |
| Backup vault | DR/records | Hold-aware restricted restore | Isolated restore test |

### 43.5. Quy trình thay đổi

1. Data owner xác định necessary status fields orderRef, deliveryStatus, estimatedDeliveryAt.
2. Security reviewer xác nhận phone/payment note là excess cho status profile và Unknown supportNote không được external egress.
3. Backend dùng scoped status DTO, query projection và verified record-level authorization.
4. Export worker có policy riêng cho EXPORT_RAW; support raw/reveal có action tách biệt.
5. Kafka status event v2 bỏ raw contact khỏi body/key/headers; old v1 event/DLQ được xử lý theo retention policy.
6. App/gateway/trace SDK ngừng ghi full raw request/response; audit lưu scoped decision metadata.
7. Redis/cache entries old v1 được invalidate/restrict theo approved copy plan; external vendors có owner/receipts.
8. RAG chunks/index/source ACLs được review; AI tool không dùng broad database queries.
9. Synthetic negative/positive tests chạy qua runtime và sink; các facts được lưu cùng policy/deployment versions.
10. Review độc lập cho Restricted/Unknown exposures theo risk-specific policy; monitoring tiếp tục phát hiện regressions.

### 43.6. Kết quả đo minh họa

Response v1 có **8** leaf fields, v2 đúng **3**. Nếu cả năm trường thừa được xác minh absent trong API_STATUS_RESPONSE boundary, verified minimized fields tại boundary đó = **5/8 = 62,5% baseline**. Nhưng đây **không phải** giảm 62,5% rủi ro, không chứng minh source rows đã xóa, và không tự bao phủ log, Kafka, export hay backup.

Giả sử portfolio có **12 expected high-risk control obligations** (API response, query, export, Kafka envelope, logs, copies, AI, restore, v.v.) và chỉ 8 có valid runtime verification. **Verified control coverage = 8/12 ≈ 66,67%**, 4 obligations còn pending/unknown; không thể ghi “toàn bộ data protected”.

### 43.7. Unknown và retained copies

- Partner đã tải CSV v1 → EXTERNAL_COPY_UNKNOWN, sponsor phải follow up.
- Backup immutable hợp lệ còn retention/hold → HELD_OR_RETAINED_APPROVED, restore restrictions.
- Legacy Kafka v1 có event history → PENDING_RETENTION_DISPOSITION.
- APM sink mới chỉ scan metadata, chưa kiểm full error paths → PARTIAL_EVIDENCE.
- API v2 status response với verified tests → VERIFIED_IN_SCOPE.

Các states trên **cùng tồn tại**, không được gộp thành “COMPLETE/INCOMPLETE” chung.

### 43.8. Báo cáo đúng phạm vi

“Trong API status v2 với actor profile đã xác minh, 5 field dư đã được loại và client chỉ nhận 3 field cần thiết. Những control obligations còn chưa được xác minh tại export/Kafka/log/copies vẫn nằm trong backlog có owner, risk và next action. Không có tuyên bố xóa mọi bản sao lịch sử.”

## 44. Ma trận kiểm thử: label hiện diện nhưng controls có thực thi?

| Test case | Kết quả mong đợi |
|---|---|
| Data asset có nhãn Restricted, không có PDP rule | POLICY_BINDING_MISSING |
| PDP DENY nhưng endpoint trả raw body | PEP enforcement failure |
| Catalog Confidential, UI ẩn phone nhưng JSON raw | Backend output still exposed |
| Customer A đọc order B cùng tenant không có assignment | Record scope denied |
| Customer A đọc order tenant B | Cross-tenant denial |
| Verified actor tự gửi tenantRef khác | Server ignores/rejects |
| Client gửi classification=Public | No authority bypass |
| Client sửa policyVersion sang cũ | Server uses trusted current policy |
| PaymentCredentialRef raw trong status DTO | OMIT/deny test failure |
| Optional error path echo request phone | Error schema failure |
| GraphQL nested resolver trả raw field | Field-policy failure |
| Legacy API v1 còn active với entity serialization | Version coverage gap |
| Support VIEW_MASKED có raw export quyền | Action scope failure |
| EXPORT_RAW chỉ bị ẩn nút frontend | Server export denial missing |
| Signed URL vẫn truy cập sau revocation kỳ vọng | Link access failure |
| Public object có tag Restricted | IAM/ACL incident candidate |
| Object tag chuyển khi copy nhưng IAM không dùng | Label-only target gap |
| Kafka event body minimal, key=phone | Envelope data leak |
| Kafka header chứa bearer token | Secret exposure |
| Kafka subscriber không approved vẫn đọc event | Broker authorization fail |
| CDC old image chứa raw Restricted | CDC recipient policy review |
| DLP EMAIL block, webhook export allowed | Channel coverage gap |
| DLP monitor-only khi policy yêu cầu block | Control deployment mismatch |
| Scanner 403, zero findings | UNKNOWN, not safe |
| Classifier không hỗ trợ encrypted PDFs | Unscannable gap |
| OCR false negative trên image | Detector QA/coverage issue |
| Auto-label PROPOSED được dùng như verified | Provenance error |
| Child copy mất inherited label | Propagation gap |
| Field rename rawPhone → mobileContact | Canonical identity preserved |
| Merge name+phone into contactLine | Still sensitive data |
| Hash email rồi gọi anonymous | Linkability review |
| Mask field nhưng vẫn SELECT * upstream | Separate DB-read gap |
| Token lookup cho mọi employee | Tokenization control failure |
| SQL SELECT * cho status use | Projection failure |
| SQL query có đúng fields nhưng sai tenant | Record authorization failure |
| Data warehouse raw staging rộng quyền | Source/copy exposure |
| BI chart viewers tải CSV raw | Export action policy fail |
| Source Restricted được copy sang nonprod | Test data approval required |
| CI test report chứa synthetic canary raw | Sink protection regression |
| Production PII trong screenshot CI | Nonprod copy incident review |
| App log safe nhưng APM collector raw | Log sink still exposed |
| Prometheus label là customerEmail | Metric privacy/cardinality fail |
| RAG retriever không lọc tenant | Retrieval authorization fail |
| Model tool gọi SELECT * trên support dataset | Tool field/purpose scope failure |
| Source document deleted nhưng embedding còn | Derived copy lifecycle gap |
| Dataset dùng train model ngoài approved purpose | Purpose governance finding |
| Backup có hold nhưng purge job chạy | Lifecycle hold control failure |
| Backup restored with old public role | Restore access regression |
| Restore reintroduces deleted record | Tombstone/correction failure |
| Vendor 202 Accepted deletion | Pending, not verified |
| Old CSV downloaded before link revoked | External copy still unresolved |
| Retention tag=30d, job stopped | Actual retention failure |
| Label Internal tự cập nhật Public không approver | Unauthorized downgrade |
| Exception approved nhưng expiry thiếu | Governance failure |
| Actor được quyền đọc masked nhưng không reveal raw | Both positive/negative pass |
| Deny all làm courier task hợp lệ lỗi | Functional acceptance fails |
| Source connector timeout giữa review | Evidence partial |
| Expected control obligations không được tạo | Coverage/materializer defect |
| Verified test cũ thuộc schema v1 sau deploy v2 | Evidence invalidated |
| Label changed, policy cache stale | Cache invalidation failure |
| Two microservices có PEP khác versions | Cross-service drift |
| Security alert severity High bị suppress vô hạn | Exception governance gap |
| Review ticket Done nhưng raw still available | Remediation unverified |
| Audit contains raw invalid request body | Evidence/log exposure |
| Independent verifier required nhưng author tự approve | SoD violation |
| No label for dynamic Map field | Unknown handling/conservative scope |
| One Restricted excess amid 99 Public removed | Risk priority independent of count |
| All tests pass staging but production IAM differs | Runtime production verification needed |
| Source copied into cloud with missing region policy | Recipient/residency review |
| AI provider retains prompts beyond approved rules | External copy/contract review |

### 44.1. Test phải biết actor/action/recipient context

Một API cho customer không có phone có thể hợp lệ, trong khi courier task có phone raw theo assigned work vẫn được phép. Không sử dụng một expected field set cho mọi profiles.

### 44.2. Chứng minh cả absence và availability

Negative test thấy raw field vắng, positive test thấy authorized fields/status đúng. Nếu endpoint trả 500/null all fields, không tính là minimization thành công.

### 44.3. Source health trước verdict

Một scanner 403 hoặc scan mới đọc first paginated page phải gắn PARTIAL, không chuyển expected fields thành verified absent.

### 44.4. Không dùng giá trị thật để tạo chứng cứ

Dùng synthetic canaries/fake tenants; không gửi real customers, passwords hoặc sensitive support notes vào CI logs, vendor sandbox hay test reports.

## 45. Anti-patterns thường gặp và cách sửa tận gốc

| Sai lầm | Vì sao sai | Biện pháp |
|---|---|---|
| Label trong wiki là “bảo vệ” | Không có runtime enforcement | Policy-to-PEP bindings |
| Tag Restricted trên object nhưng public ACL | Effective access vẫn mở | IAM/ACL evaluation/readback |
| “Internal network” = được đọc mọi dữ liệu | Identity ≠ resource/purpose rights | Service ABAC/least privilege |
| Classification 100% = security 100% | Không đo control coverage | Runtime obligations metrics |
| CSS blur/masked UI đủ | Raw JSON vẫn gửi | Server-side representations |
| DTO dùng ORM entity | Lộ fields khi schema thêm | Purpose-specific DTO |
| Đổi tên field để tránh scanner | Semantic raw data còn | Canonical lineage |
| Null/empty = removed | Key/ingest vẫn tồn tại | Defined field removal unit |
| Encrypt = minimized | Dữ liệu vẫn thu/xử lý dư | Necessity and projection |
| Hash email = anonymous | Linkable/dictionary risk | Reidentification assessment |
| RLS = column policy | RLS chủ yếu lọc rows | Column grants/projections |
| SELECT * rồi omit output | DB/in-memory exposure còn | Early projection |
| VIEW = EXPORT | Bulk egress ngoài purpose | Separate actions/approval |
| DLP monitor-only mà báo blocked | Rule không enforce | Effective mode tests |
| Không thấy alert = no exposure | Scanner có thể hỏng | Coverage/health evidence |
| Label inheritance mặc định qua mọi tool | CSV/event/AI copy mất metadata | Target re-label/control readback |
| Auto downgrade do no-match | Detector false negatives | Owner review, Unknown |
| Override không hết hạn | Permanent bypass | Scope/expiry/audit |
| Logs dùng full request body | Secondary sensitive copies | Producer allowlist |
| Error path không test | Exception handler echo PII | Error schema negative tests |
| Kafka body clean là đủ | Key/header/DLQ còn raw | Envelope/copy coverage |
| Vendor nhận file là safe | Contract/retention/recipient chưa rõ | Data flow approval/copy ledger |
| Signed URL expired = download erased | Past copies still exist | Recipient disposition |
| Backup encrypted = restore safe | KMS/roles/policy stale | Restore gates |
| Retention tag = deleted | Job/copies có thể còn | Actual disposition readback |
| Label Unknown bỏ khỏi metrics | KPI giả cao | Report Unknown in population |
| Release green từ static checks | Production config khác | Runtime PEP verification |
| Label “approved” do caller tự gửi | Metadata spoofing | Trusted server source |
| Một negative test đại diện all paths | Uncovered role/endpoint | Actor/action/version matrix |
| Ticket Done = fix | No data-plane proof | Independent verified closure |
| AI prompt là security guard | Model đã nhận raw context | Tool/retrieval PEP |
| Synthetic test không bao gồm external egress | Vendor/log sink still leak | Scoped sink canaries |

### 45.1. Đừng chọn giải pháp chỉ có màu xanh trên dashboard

Một ứng dụng có đủ label nhưng thiếu control là vấn đề thiết kế, không sửa được bằng thêm badge. Định nghĩa owner, policy, PEP, deployment, evidence và copy remediation.

### 45.2. Không biến control thành cấm tuyệt đối

Nếu courier cần raw contact trong assigned delivery task, hệ thống phải cho phép đúng người đúng thời gian đúng purpose; deny all có thể gây safety/availability harm.

### 45.3. Một control đóng chưa có nghĩa mọi historical copies hết

Stop logging raw hôm nay không xóa old log backups. Data inventory/retention/deletion copy workflow phải chạy riêng với trạng thái minh bạch.

## 46. Bài tập tình huống và hướng xử lý

### A. Bucket Restricted có public URL

**Câu hỏi:** Vì sao label không bảo vệ? **Gợi ý:** Object tag không ràng IAM/ACL; kiểm anonymous effective access, contain, per-copy/object-version review.

### B. Phone đã ẩn trên UI

**Câu hỏi:** Browser network vẫn thấy phone, root cause? **Gợi ý:** Frontend-only masking; server response projection/masked DTO, role/purpose checks.

### C. User đúng tenant nhưng không sở hữu order

**Câu hỏi:** Một tenant check là đủ? **Gợi ý:** Không; record-level ownership/assignment và action authorization phải được xác minh.

### D. DLP zero alerts suốt tuần

**Câu hỏi:** Đủ kết luận no leak? **Gợi ý:** Không; source health, modes, supported channels, partial scans, false negatives, canary tests.

### E. Support VIEW_MASKED nhưng tải raw CSV được

**Câu hỏi:** Hành động nào sai? **Gợi ý:** EXPORT_RAW không tách READ_MASKED; export worker phải là PEP độc lập.

### F. Kafka schema gắn Restricted

**Câu hỏi:** Broker ACL cho mọi team có chặn raw không? **Gợi ý:** Không; topic consumers/action, producer projection, key/header/DLQ policy.

### G. ETL copy source data tới lake

**Câu hỏi:** Label Restricted còn ở source nhưng lake object tag Internal, xử lý? **Gợi ý:** Label conflict/inheritance break, quarantine, owner review, target effective access readback.

### H. Classification field PROPOSED được dùng Public

**Câu hỏi:** Điều gì thiếu? **Gợi ý:** Trusted approval/provenance, Unknown-safe fallback và policy version.

### I. SQL projection chỉ 3 fields nhưng warehouse role SELECT *

**Câu hỏi:** Status endpoint được verify có nghĩa warehouse protected? **Gợi ý:** Không; separate DB/warehouse boundary/role rights.

### J. Log SDK mới ghi Authorization header

**Câu hỏi:** Label token Restricted giải quyết được chứ? **Gợi ý:** Không; producer and sink allowlist, synthetic secret canary, incident/rotation nếu exposed.

### K. Một backup đang legal hold

**Câu hỏi:** Có xóa để “hoàn thành retention” không? **Gợi ý:** Không; hold-aware preservation, access restriction, restore gate và later approved disposition.

### L. RAG retriever nhận raw supportNote

**Câu hỏi:** Prompt “không tiết lộ” đủ không? **Gợi ý:** Không; retrieval ACL, tool field minimization, provider purpose/retention.

### M. Label source v3, API deployed v4

**Câu hỏi:** Evidence năm trước còn đủ? **Gợi ý:** Re-evaluate schema/purpose/mapping, invalidate stale proof và test current deployment.

### N. Remove 20 Public fields nhưng 1 Restricted vẫn lộ

**Câu hỏi:** Risk giảm tương ứng 95%? **Gợi ý:** Không; sensitive excess/active exposure là control khác tuyệt đối count.

### O. Metadata status VERIFIED do request POST

**Câu hỏi:** Cần sửa gì? **Gợi ý:** Trust boundary: evaluator phải lấy label/proof từ authoritative systems, audit reviewer action.

### P. Role courier cần phone trong task active

**Câu hỏi:** Universal deny phone có đúng không? **Gợi ý:** Không; scope/purpose/action/time-based authorization, vừa positive task test vừa negative status/export test.

## 47. Lộ trình sửa anti-pattern theo mức trưởng thành

### 47.1. Giai đoạn 0: Nhãn để báo cáo

Tổ chức có bảng Public/Internal/Confidential/Restricted nhưng không có PEP inventory, field-level data map hoặc tests. Hãy bắt đầu từ một **high-risk data flow** có owner/purpose, lập expected controls và đo actual exposure trước khi tạo dashboard tỷ lệ đẹp.

### 47.2. Giai đoạn 1: Bảng control obligations

Tạo mapping label+actor/action/purpose/recipient→PEP ở đúng boundaries. Materialize expected obligations từ authoritative inventory, không chỉ đếm rules đã cấu hình.

### 47.3. Giai đoạn 2: Hard enforcement và least privilege

Implement scoped server DTO/query, record/field auth, export action, broker ACL, logs allowlist, cloud IAM, DLP rules theo channel, retention/hold. Phân biệt safe fallback với fail-open, quản trị exceptions.

### 47.4. Giai đoạn 3: Runtime verification

Tests success/error/optional/legacy/GraphQL, authorized/unauthorized actors, sink canaries, target ACL readback, source health, provider/export/copy outcomes. Report Verified/Pending/Partial/Unknown; không đánh tick từ config.

### 47.5. Giai đoạn 4: Continuous governance

Schema/label/recipient/policy/SDK/AI provider change triggers, source connector health, risk-weighted remediation, independent high-risk verification, repair historical copies, control drift monitoring và periodic review.

### 47.6. Tránh review fatigue

Không buộc mọi asset Public ổn định có cùng cadence/risk process với active Restricted export. Dùng risk-based profiles, nhưng không loại Unknown khỏi inventory và không tự giảm nhãn để bớt review.

## 48. Checklist thiết kế: từ label đến enforcement

### 48.1. Data, label và context

- [ ] Data source/copy inventory có owner và phạm vi chính xác.
- [ ] Dataset/field/document/record/event classifications có provenance và version.
- [ ] Không mặc định source private/Internal hay Unknown/Public.
- [ ] Label inherited/auto-proposed/stale/conflicted có state rõ.
- [ ] Source-to-target lineage giữ semantic field identity qua rename/transform.
- [ ] Purpose/action/recipient/actor/tenant/record needs có owner phê duyệt.
- [ ] Retention, holds, correction/deletion và record families có mapping riêng.
- [ ] External SaaS/cloud/AI/test data copies được inventory.

### 48.2. PDP/PEP enforcement

- [ ] Policy decision sử dụng trusted actor/resource attributes.
- [ ] Client không tự gửi classification/tenant role thành authority.
- [ ] Decision action-granular: VIEW_MASKED, REVEAL_RAW, EXPORT, DELETE.
- [ ] Response dùng DTO allowlist và record-level checks.
- [ ] Query dùng projected necessary fields và verified tenant scope.
- [ ] Error/optional/legacy paths không echo raw PII.
- [ ] Broker event key/header/body và consumer ACL được enforce.
- [ ] Logging/APM/gateway/metrics không capture raw fields trái purpose.
- [ ] Cloud object IAM/ACL và sharing được test effective access.
- [ ] AI retrieval/tool gateway filter source ACL trước model.
- [ ] Backup/restore/retention/delete jobs có label/context/hold gates.
- [ ] Safe fallback khi PDP/connector lỗi được policy định nghĩa, không ALLOW_RAW.
- [ ] Không có bypass qua broad service account/admin export.

### 48.3. Evidence và accountability

- [ ] Mỗi expected control có PEP mapping, deployment và evidence owner.
- [ ] Actual runtime positive and negative tests đạt theo actor/action/profile.
- [ ] Cấu hình policy file không được coi tự là effective protection.
- [ ] Source health/scan capability và last verified timestamps được ghi.
- [ ] Partial/Unknown gaps có owner, deadline theo policy và next step.
- [ ] High-risk label downgrade/exception có approval/expiry/audit.
- [ ] Test evidence không chứa real customer data, active secrets.
- [ ] Security findings và remediations có acceptance criteria/independent readback.
- [ ] Access/read/export of evidence cũng được phân quyền và retention.
- [ ] Dashboard tách label coverage, control coverage và incident states.

## 49. Checklist vận hành, câu hỏi tự kiểm và kết luận

### 49.1. Trước rollout

- [ ] Kiểm label registry/purpose và affected fields đúng current version.
- [ ] Kiểm static policy bindings, actor/action/tenant-specific PEPs.
- [ ] Kiểm mandatory business flows vẫn hoạt động.
- [ ] Chạy negative raw-field, BOLA, export, signed-link tests.
- [ ] Chạy synthetic log/APM/Kafka/AI/CI sink canary tests khi applicable.
- [ ] Xác minh cloud/SaaS target effective ACL, không chỉ tag.
- [ ] Chốt error handling/fail-safe behavior, monitoring health.
- [ ] Có cutover/rollback/restore plan không tái mở raw access.
- [ ] Bảo vệ backup/retention/hold và historical copy inventories.

### 49.2. Trong vận hành

- [ ] Giám sát schema/label/purpose/recipient/role policy drift.
- [ ] Zero DLP alerts chỉ được hiểu khi source health và coverage đủ.
- [ ] Cảnh báo new high-risk excess fields độc lập overall %.
- [ ] Re-review khi SDK/APM, event schema, SaaS/AI provider đổi.
- [ ] Tách confirmed bypass, config-only gaps, partial evidence và Unknown.
- [ ] Track raw data in logs/exports/copies/warehouse/AI/history.
- [ ] Kiểm release rollback hoặc backup restore không khôi phục nhãn/ACL cũ.
- [ ] Đưa active leak vào incident, không đợi kỳ review cố định.
- [ ] Báo policy version, scope, exact boundary và evidence limitations.
- [ ] Đảm bảo incident findings có accountable owner và closure evidence.

### 49.3. Câu hỏi tự kiểm

1. Vì sao tag Restricted trên data asset chưa ngăn API trả raw?
2. PDP ra DENY nhưng không có PEP, hậu quả gì?
3. Một customer đã đăng nhập có quyền xem mọi order không?
4. Khi nào nên OMIT thay vì MASK một field?
5. Vì sao READ_MASKED khác EXPORT_RAW?
6. Nếu broker schema tagged Confidential nhưng message key là phone, kiểm soát nào thiếu?
7. Vì sao zero scanner alerts không chứng minh zero leaks?
8. Nhãn inherited xuống RAG chunk nhưng source ACL không truyền, vấn đề gì?
9. Nếu backup immutable còn dữ liệu theo hold, xóa source đã đủ chứng minh erasure chưa?
10. Vì sao classifier confidence thấp không cho phép auto Public?
11. Một status endpoint bỏ raw field nhưng SQL vẫn SELECT *, đã minimized toàn flow chưa?
12. Một PEP đã deploy nhưng chưa có negative test và source health, trạng thái nào?
13. Vì sao có thể cần giữ audit metadata dù chủ trương data minimization?
14. Khi nào một “Verified” có thể hết giá trị sau policy/schema change?
15. Nếu một field Restricted còn lộ, 99% label/control coverage có đủ kết luận an toàn không?

### 49.4. Kết luận

Một nhãn dữ liệu là **tín hiệu quản trị và đầu vào chính sách**, không phải rào chắn kỹ thuật. Nó chỉ tạo giá trị bảo vệ khi được gắn vào **quyết định đúng ngữ cảnh và enforcement có thể quan sát**, bao gồm đúng actor, action, tenant, resource/field, purpose, recipient và lifecycle. Một chương trình classification tốt không dừng ở việc gắn tag mà kiểm được **field minimization, effective authorization, masked/omitted representation, DLP/egress, logging, test data, derived/AI outputs, retention/holds, deletion/copies và restore**.

**Điểm cần ghi nhớ:** **“Label nhưng không có control” là anti-pattern vì nhãn có thể đúng trên catalog nhưng dữ liệu vẫn bị truy cập, xuất, ghi log hoặc sao chép ngoài mục đích.** Hãy nối **trusted label/provenance → purpose/actor/action/recipient → PDP policy → PEP tại từng data boundary → positive/negative runtime verification → lifecycle/copy evidence và drift monitoring**. Không coi UI badge, YAML policy, dữ liệu được mã hóa, zero DLP alerts, merge PR hoặc ticket Completed là bằng chứng enforcement. Unknown/stale labels và connector outages phải được báo đúng, không tự chuyển thành Public hoặc safe. Một remediation thành công phải **chặn đường lộ thực sự mà vẫn giữ use case được phép**, nêu rõ trạng thái các bản sao còn Pending/Held/Unknown và có owner, policy version, readback cùng giới hạn xác minh.





