# Field projection

## 1. Tình huống mở đầu: API chỉ hiển thị ba trường nhưng vẫn gửi toàn bộ hồ sơ

Một nền tảng học tập có Spring Boot REST API phục vụ người học, giảng viên, nhân viên hỗ trợ và đối tác đào tạo. Bảng `learner_profile` gồm `learner_ref`, `full_name`, `email`, `birth_date`, `guardian_phone`, `status` và `verification_document_ref`. Một controller lấy entity JPA rồi trả JSON:

```java
// Anti-pattern: entity nội bộ không phải hợp đồng API.
@GetMapping("/learners/{id}")
public LearnerProfileEntity getLearner(@PathVariable String id) {
    return learnerRepository.findByLearnerRef(id).orElseThrow();
}
```

Giao diện chỉ hiển thị `fullName` và `status`, nhưng response thực tế có thể còn `birthDate`, `guardianPhone` hoặc reference đến giấy tờ. Một service khác nhận sự kiện `LearnerUpdated` có toàn bộ entity, dù consumer chỉ cần biết người học đã chuyển sang trạng thái ACTIVE. Khi lỗi xảy ra, message payload được đưa nguyên vào dead-letter queue và diagnostic logs có retention dài hơn dữ liệu nguồn.

Mọi hệ thống đều có “masking trên UI” và “chỉ dùng hai trường” theo tài liệu nghiệp vụ, nhưng **dữ liệu không cần thiết đã vượt qua ranh giới API/broker**. Đây là vấn đề mà **field projection** giúp giải quyết.

**Field projection** là lựa chọn có chủ đích các trường của một nguồn dữ liệu để tạo ra kết quả/contract nhỏ hơn, phù hợp với **mục đích, quyền của người nhận, dữ liệu được phép sử dụng và thời hạn xử lý**. Trong API, nó xác định response/request fields có hiệu lực; trong messaging, nó xác định event/message payload và metadata có thể gửi tới từng audience/consumer.

Field projection không đồng nghĩa đơn thuần với `SELECT col1, col2` hoặc `@JsonIgnore`. Một projection đúng phải đi qua **authorization, field classification, purpose, context, schema version, serializations, downstream copies và kiểm chứng actual output**.

Bài thuộc chương **API và message** của module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`. Module hướng tới phân loại và tối thiểu hóa dữ liệu trong toàn vòng đời từ kiểm kê, nhãn nhạy cảm, xác định mục đích/phạm vi chia sẻ, masking, hạn chế thu thập, retention và xóa đến việc bảo vệ log, bản sao, dữ liệu test. Field projection là một trong các enforcement controls quan trọng nối metadata với thực thi API/messaging.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt projection ở nguồn đọc, business processing, API DTO, serialization, message envelope và consumer read model.
2. Thiết kế output contract theo purpose, actor, tenant, audience, classification và schema version.
3. Hiểu **field whitelist** và **deny by default** khác thế nào với blacklist hoặc serializing full entity.
4. Chọn chiến lược projection phù hợp REST, GraphQL, gRPC/Protobuf, webhooks, Kafka/RabbitMQ, CDC và batch exports.
5. Phân biệt loại bỏ field, masking, redaction, pseudonymization, tokenization và aggregation; hiểu rủi ro còn lại.
6. Kiểm soát nested fields, dynamic JSON paths, aliases, derived attributes, attachments và metadata.
7. Thực hành Spring Boot/JPA/Jackson, policy-aware DTO, schema contracts và sự kiện domain tối thiểu.
8. Xử lý message schema evolution, replay, old consumer, DLQ, logs, tracing và retry mà không mở thêm PII.
9. Kiểm thử positive/negative ở source → output → recipient, tránh suy quyền truy cập từ UI.
10. Vận dụng case study, threat model, metrics, incident response, exercises và checklist triển khai.

## 2. Vị trí của projection trong luồng dữ liệu

### 2.1. Các ranh giới khác nhau

```mermaid
flowchart LR
    DB[("Restricted database")]
    Q["Source query projection"]
    DOMAIN["Domain processing + authorization"]
    DTO["Contract DTO / field policy"]
    SER["Serialization + output validation"]
    API["REST / GraphQL / gRPC recipient"]
    OUTBOX[("Minimal durable outbox")]
    BROKER[("Broker / topic / queue")]
    CONSUMER["Scoped subscriber"]
    LOG[("Protected minimal telemetry")]
    DB --> Q --> DOMAIN --> DTO --> SER --> API
    DOMAIN --> OUTBOX --> BROKER --> CONSUMER
    SER --> LOG
    OUTBOX --> LOG
```

Một thiết kế tốt không nhất thiết dùng mọi lớp cho mọi request, nhưng có các điểm kiểm soát độc lập:

- **Source projection:** Chỉ truy vấn trường cần cho business operation.
- **Domain projection:** Bỏ thông tin không cần cho use case sau khi xử lý hợp lệ.
- **Contract projection:** Chuyển sang DTO/message cụ thể với fields đã duyệt.
- **Security projection:** Kiểm role, resource ownership, tenant, purpose, field classification.
- **Serialization projection:** Verify dữ liệu thực tế được ghi lên HTTP/broker.
- **Consumer projection:** Mỗi consumer lưu/đọc fields cần, không lưu raw event nếu không cần.

### 2.2. Khác với chỉ ẩn trường trên frontend

Một giao diện React/Vue không hiển thị `email` nhưng API response chứa `email` trong Network tab thì trường đó **đã tới client**. Dù JavaScript không render hoặc CSS đặt `display:none`, đây không phải field-level protection.

### 2.3. Khác với encryption

TLS bảo vệ dữ liệu khi truyền; encryption at rest bảo vệ bytes trước actors không có khóa. Nếu client đã nhận và giải mã full profile, các trường vẫn lộ cho client. **Projection giảm data disclosure**, encryption bảo vệ transmission/storage theo threat model; hai lớp bổ sung nhau.

### 2.4. Khác với database Row-Level Security

RLS lọc hàng. Field projection lọc trường. Một instructor có thể được xem `score` của lớp mình, không phải `email`/`verification_document_ref` của tất cả learner trong cùng lớp. Row authorization và field authorization cần phối hợp.

### 2.5. Khác với masking

Masking thay giá trị, ví dụ `a***@example.test`. Projection **không chứa** field đó nếu purpose không cần. Khi không cần email, bỏ hẳn email tốt hơn gửi phiên bản đã mask. Mask có thể còn linkability, domain hoặc thông tin đủ nhận diện.

### 2.6. Khác với “event chứa mọi thứ để consumer tự lựa chọn”

Một topic chứa full learner profile tạo bản sao PII ở broker, DLQ, schema registry, logs, replay stores, mọi subscriber và backup. Consumer bỏ fields sau deserialize **không thu hồi dữ liệu đã nhận**. Tối thiểu hóa ở publisher/output boundary là yêu cầu quan trọng.

## 3. Threat model và các loại rò rỉ qua field

### 3.1. Đối tượng nhận và nguồn thông tin bổ trợ

| Recipient/actor | Khả năng | Rủi ro |
| --- | --- | --- |
| Người học hợp lệ | API hồ sơ của chính mình | Field mới vô tình chứa records khác |
| Giảng viên | Đọc điểm đúng lớp | Exposure contact/identity thuộc purpose khác |
| Support agent | Xử lý ticket được giao | Dùng API profile để duyệt mọi hồ sơ |
| Đối tác bên ngoài | Nhận aggregate completion report | Per-person identifiers, group inference |
| Analytics consumer | Đọc topic events | Dữ liệu contact/assessment không cần |
| Vendor webhook | Nhận status notification | Payload chứa phone/email hoặc signed URL |
| Compromised subscriber | Có credential đọc broker | Đọc nhiều event chứa toàn bộ hồ sơ |
| Caller tùy biến fields | REST/GraphQL selections | BOLA, field escalation, enumeration |

### 3.2. Các lỗi thường xảy ra

- **Excessive data exposure:** API trả quá nhiều fields so với contract.
- **Broken object/property-level authorization:** Caller chọn field/record ngoài quyền.
- **Mass assignment:** API nhận fields không được phép sửa.
- **Schema drift:** Thêm field mới và serializer tự đưa ra ngoài.
- **Cross-tenant mix-up:** Field projection đúng nhưng row của tenant khác lọt.
- **Envelope leak:** Payload tối thiểu nhưng key/header/path/trace chứa email.
- **Consumer amplification:** Một event giàu dữ liệu được copy tới nhiều stores.
- **Replay exposure:** Event cũ có PII tồn tại lâu, consumer mới được đọc.
- **Error-path leak:** Stacktrace, DLQ hoặc debugging dump toàn message.
- **Re-identification:** Token/hashed ID hoặc nhóm nhỏ vẫn linkable.

### 3.3. Trước khi chọn fields phải trả lời

1. **Ai** là actor/requester và data subject?
2. **Làm gì**: read, mutate, notify, export, sync, aggregate hay troubleshoot?
3. **Tài nguyên nào** và tenant/classification ra sao?
4. **Mục đích nào** được duyệt, có cần từng field không?
5. **Đối tượng nhận** là public, named partner, internal worker hay vendor?
6. **Phiên bản nào** của schema/contract được cho phép?
7. **Dữ liệu dẫn xuất và logs** có thể còn tiết lộ điều gì?
8. **Giữ bao lâu**, cần xóa/revoke qua những bản sao nào?

### 3.4. Một API response sạch chưa chắc toàn request sạch

`GET /learners/{id}?email=user@example.test` có thể đưa email vào access logs/proxy metrics; một id trong URL là bearer-like lookup reference cũng có thể lộ. Query, path, headers, body, response và telemetry cần xem như các surfaces riêng.

### 3.5. No PII không đồng nghĩa public

Một trường `risk_score`, `policy_override_reason` hay `partner_contract_rate` có thể nhạy cảm dù không chứa tên/email. Field projection phải dựa trên **classification và purpose**, không chỉ regex PII.

## 4. Projection contract theo purpose và classification

### 4.1. Thiết kế role–purpose–field matrix

| Consumer | Purpose | Fields cần | Không trả |
| --- | --- | --- | --- |
| Learner portal | Self-service profile | Preferred name, status, notification preference | Auth secrets, internal flags, other learner data |
| Instructor | Course grading | Learner display ref, score, feedback cho lớp được phân công | Guardian phone, identity docs |
| Support | Assigned case assistance | Masked contact, case status, safe notes | Full academic history không liên quan |
| Notification service | Send approved message | Opaque recipientRef hoặc contact khi cần tại boundary gửi | Grades, identity documents |
| Partner analytics | Cohort outcomes | Course group, quarter, approved counts | Learner IDs, raw scores, email |
| Certificate renderer | Issue approved certificate | Name/title/date theo policy | Support notes, account security settings |
| Security case reviewer | Investigate authorized case | Restricted evidence refs, reason codes | Toàn bộ hồ sơ ngoài case |

Một role có thể có nhiều purpose; không suy “support_staff được xem email” ⇒ mọi request từ support_staff đều trả email.

### 4.2. Versioned field contract

```yaml
api_projection_contract:
  contract_ref: learner-summary-v2
  endpoint: GET /v2/learners/{learnerRef}/summary
  audience_ref: authenticated-learner-self
  purpose_ref: SELF_PROFILE_VIEW
  source_asset_ref: learner-profile-restricted
  allowed_response_fields:
    - displayName
    - accountStatus
    - notificationPreferences.emailEnabled
  forbidden_response_fields:
    - rawEmail
    - guardianPhone
    - passwordHash
    - verificationDocumentRef
    - internalRiskScore
  resource_scope: verified-subject-only
  classification_policy_ref: learner-column-policy-v4
  schema_version_ref: api-schema-v2
  unknown_fields: DENY
  review_state: APPROVED_FOR_SCOPE
```

YAML là contract minh họa, không tự có tác dụng với Spring hay API gateway. Enforcement phải lấy actor/resource data từ nguồn tin cậy và kiểm tra response thực.

### 4.3. Hai lớp allowlist

**Static contract:** endpoint/event type nào có thể chứa fields nào trong version v2.

**Dynamic authorization:** caller cụ thể có quyền xem fields trong đúng tài nguyên, tenant, purpose và thời điểm không. Ví dụ field `score` nằm trong instructor-grade DTO nhưng vẫn phải kiểm instructor có được phân công lớp đó.

### 4.4. Classification không tự là permission

Một field `CONFIDENTIAL` có thể được authorized learner xem, nhưng partner không được. Một field `PUBLIC_APPROVED` của tài liệu version A không tự public phiên bản B chưa duyệt. Chính sách cần cả classification, audience và actual version.

### 4.5. Unknown field behavior

Khi source có field mới `emergencyContactPhone` chưa được review:

- Không add field tự động vào external DTO/event.
- Quarantine candidate hoặc đánh dấu schema drift.
- Yêu cầu data owner/classification decision khi cần.
- Ghi safe audit về field path và policy/version.
- Không coi unknown là PUBLIC.

### 4.6. Binding vào artifact thực

Approval phải gắn với contract/schema version và, với export files, có thể gắn actual artifact content/schema digest. Thay JSON serializer hoặc event mapper làm lộ field mới thì cần kiểm tra lại; không tái sử dụng một Boolean `isApproved` cho mọi output.

## 5. Field projection ở các giai đoạn API

### 5.1. Request projection: chấp nhận ít fields

Trong POST/PATCH, client chỉ được gửi fields hợp lệ cho thao tác. Mass assignment có thể xảy ra nếu deserialize toàn bộ entity bao gồm `role`, `verified`, `tenantRef` hoặc `riskOverride`:

```json
{
  "displayName": "Example Learner",
  "role": "ADMIN",
  "verificationStatus": "APPROVED",
  "tenantRef": "ANOTHER-TENANT"
}
```

Server phải có request DTO/mapping và authorization, reject/ignore fields chưa duyệt theo contract, không áp input trực tiếp bằng reflection/entity merge. Với security-sensitive fields, **reject unknown/sensitive input** thường giúp phát hiện misuse tốt hơn silently ignore, tùy API compatibility policy.

### 5.2. Domain processing

Một service có thể cần join `learner_ref` để kiểm quyền hoặc deduplicate trước khi aggregate. Điều đó không có nghĩa field đó phải đi tới HTTP response. Hạn scope trong memory/cache, tránh raw logging, xử lý theo purpose.

### 5.3. Response projection

Một endpoint `/summary` nên trả DTO chỉ chứa `displayName`/`accountStatus`, thay entity. Ngay cả DTO không có email cũng phải xem derived fields/ID linkability, missing resource authorization và serializer behavior.

### 5.4. Projection không làm thay row authorization

`GET /learners/B/summary` trả ba fields của B vẫn là leak nếu user A không có quyền. Luôn kiểm actor–resource relation trước khi đưa ra dữ liệu.

### 5.5. Content negotiation

REST endpoint có thể trả JSON, XML, CSV hoặc alternate media types. Nếu chỉ kiểm JSON field set nhưng CSV serializer dùng `toString()` của entity, rò vẫn xảy ra. Audit tất cả representations được hỗ trợ, không chỉ happy path.

### 5.6. Error responses là output contract

`404`/`403`/`409` không nên phản hồi full entity/SQL error/raw field values. Dùng normalized error code, opaque requestRef và thông điệp không tiết lộ thêm resource existence khi policy yêu cầu. Tránh logging exception chứa headers/tokens.

### 5.7. Dynamic fields API

`GET /learners/1?fields=status,email` có thể tiện tối ưu bandwidth, nhưng chỉ dùng fields nằm trong server-side allowlist và đã authorize. Không chuyển query params thành trực tiếp SQL select list/GraphQL resolver permission.

### 5.8. BFF, gateway và caches

Một backend-for-frontend có thể tạo projection riêng cho mobile/web, nhưng nếu upstream/gateway cache keyed thiếu tenant/auth scope, một client có thể nhận response của client khác. Cần bảo vệ cache key, response headers, private data CDN policies và end-to-end tests.

## 6. Field-level authorization và nguyên tắc không tin input từ client

### 6.1. Danh tính, tenant và resource phải xác minh

Một request có `learnerRef=L-017`, `tenantRef=T-A` và `fields=[score]` không tự chứng minh actor có quyền. Server cần:

- Authenticated principal/workload identity từ trusted Spring Security context.
- Tenant mapping được kiểm tra với authenticated principal.
- Resource ownership, assignment hoặc relationship được xác minh.
- Purpose do nghiệp vụ/phân quyền xác định, không chỉ string client khai.
- Approved field set theo current schema/classification.
- Reason/outcome metadata trong audit mà không raw payload.

### 6.2. Mass assignment ở update

```java
// Anti-pattern minh họa:
BeanUtils.copyProperties(clientJsonMappedEntity, persistedEntity);
repository.save(persistedEntity);
```

Nếu entity có `role`, `tenantRef`, `isVerified` hoặc `deletionHold`, caller có thể thay field nhạy. Dùng request-specific DTO và mapping có allowlist, kiểm cả field permissions và transition rules.

### 6.3. Property-level authorization khác object-level

Sau khi kiểm actor được xem `Learner L-017`, vẫn phải xác minh actor có quyền đọc `gradeResult`, `guardianPhone` hoặc `riskFlag`. Quyền đối tượng không tự cấp mọi thuộc tính.

### 6.4. Delegated access

Một nhân viên hỗ trợ được truy cập thay mặt người học để xử lý case C-123 có thể chỉ được xem masked email và trạng thái. Audit ghi verified actor, on-behalf-of, caseRef, approved purpose, fields/categories, outcome; không chỉ `actor=learner`.

### 6.5. Tenant boundary trong joins

```sql
-- Bảng và cột minh họa.
SELECT c.course_group, r.score
FROM learning.assessment_result AS r
JOIN learning.course_enrollment AS c
  ON c.tenant_ref = r.tenant_ref
 AND c.learner_ref = r.learner_ref
 AND c.course_ref = r.course_ref
WHERE r.tenant_ref = :verified_tenant_ref
  AND c.assigned_instructor_ref = :verified_actor_ref;
```

Đây không phải policy hoàn chỉnh nếu một instructor có nhiều vai trò hoặc assignment history phức tạp. Cần kiểm constraints, effective assignments, authorization service, multi-tenant test và DB permissions. **Projection theo field đúng nhưng join nhầm row vẫn rò dữ liệu.**

### 6.6. Server-driven projection

Thay vì caller chọn raw fields theo tên DB, app chọn một projection ID đã công bố, ví dụ `LEARNER_SELF_SUMMARY_V2` hoặc `PARTNER_COHORT_AGGREGATE_V1`. Caller có thể yêu cầu view, nhưng server đánh giá quyền và content contract; dynamic lựa chọn dưới một giới hạn rõ.

### 6.7. Unknown fields và compatibility

Khi POST/PATCH gặp field không thuộc contract, hệ thống có thể trả validation error có mã field/path không nhạy. Không echo toàn JSON body vào errors. Với compatibility, cần phân biệt fields optional theo version với fields chưa được phê duyệt; **không auto bind mới vào entity**.

### 6.8. Authorization cache

Một decision field-level có thể được cache, nhưng key phải bao gồm identity/tenant/resource/action/purpose và policy version (và expiry khi phù hợp). Reuse decision của người khác hoặc policy cũ có thể tạo quyền sai.

## 7. SQL/JPA projection: giảm dữ liệu từ nguồn

### 7.1. SELECT rõ fields

```sql
-- Không dùng SELECT * cho đối tượng chỉ cần status.
SELECT learner_ref, account_status
FROM learning.learner_profile
WHERE tenant_ref = :verified_tenant_ref
  AND learner_ref = :authorized_learner_ref;
```

Query cần authorization ngoài hoặc trong DB sao cho `authorized_learner_ref` là kết quả xác minh, không phải path variable chưa kiểm. Table privileges/RLS có thể bổ sung defense-in-depth.

### 7.2. JPA projection interface

```java
package com.example.learning.profile;

public interface LearnerSummaryView {
    String getLearnerRef();
    String getDisplayName();
    String getAccountStatus();
}
```

```java
package com.example.learning.profile;

import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface LearnerProfileRepository
        extends JpaRepository<LearnerProfileEntity, Long> {

    @Query("""
        select p.learnerRef as learnerRef,
               p.displayName as displayName,
               p.accountStatus as accountStatus
          from LearnerProfileEntity p
         where p.tenantRef = :tenantRef
           and p.learnerRef = :learnerRef
        """)
    Optional<LearnerSummaryView> findSummary(
            @Param("tenantRef") String verifiedTenantRef,
            @Param("learnerRef") String authorizedLearnerRef);
}
```

Các bảng, entity/types giả định. Spring Data projections và query generation cần kiểm tra SQL thật theo version/framework, joins và fetch behavior; không giả định interface projection luôn giảm physical reads ở mọi cấu hình.

### 7.3. JPQL constructor projection

```java
@Query("""
    select new com.example.learning.profile.LearnerStatusDto(
        p.displayName, p.accountStatus)
      from LearnerProfileEntity p
     where p.tenantRef = :verifiedTenant
       and p.learnerRef = :authorizedLearner
    """)
LearnerStatusDto getStatusDto(
        String verifiedTenant, String authorizedLearner);
```

Ví dụ constructor DTO phải tồn tại với signature tương ứng; thông số `verifiedTenant` và `authorizedLearner` lấy từ server-trusted flow. JPQL constructor expression có thể tránh hydrate entity đầy đủ trong tình huống đơn giản, nhưng vẫn có joins/caches/connection permissions cần đánh giá.

### 7.4. Source projection khác output projection

Một báo cáo đếm distinct learner có thể cần learnerRef trong SQL group/dedup, nhưng output chỉ là `courseGroup`, `quarter` và counts. Việc source engine đọc key trong controlled compute có thể hợp lệ, không có nghĩa được đưa key tới partner.

### 7.5. Không trộn SELECT list với authorization

`SELECT display_name` không an toàn nếu query trả người khác. Need actor→resource check, DB RLS khi phù hợp và scoped credentials. **Không có một SQL projection đơn lẻ giải quyết hết tenant/row/field authorization.**

### 7.6. Hidden columns trong filters và joins

`WHERE email=:email` có dùng email dù output không chứa. Nếu query logs/proxy/slow traces lưu bind values, email vẫn bị copy. Minimize input fields/processing, bảo vệ parameter logging, hạn direct query access.

### 7.7. N+1/eager-loading

ORM có thể tải thêm relationships chứa PII do mapping eager/lazy access, serializers hoặc interceptors. Review generated queries và SQL/profiler logs bằng synthetic data; tránh giả định DTO hiển thị ít trường ⇒ mọi tầng chỉ xử lý ít trường.

### 7.8. Database-level privileges

Trong PostgreSQL có thể GRANT SELECT theo cột và RLS theo hàng, kết hợp views và application policy. Kiểm tra table-level grants, role inheritance, owner/BYPASSRLS, functions và read replicas; đừng xem `COMMENT ON COLUMN 'PII'` là quyền DB tự động.

## 8. Java/Spring Boot: DTO cho request và response

### 8.1. Không trả JPA entity trực tiếp

Một entity có thể có fields mới, lazy properties, auditing columns và relations. Nếu controller trả entity, serialization có thể mở data disclosure hoặc vòng tham chiếu. Tạo record/DTO theo **versioned use case**:

```java
package com.example.learning.profile;

public record LearnerSelfSummaryResponse(
        String displayName,
        String accountStatus,
        boolean emailNotificationsEnabled
) {}
```

Không có `email`, `guardianPhone` hay `passwordHash`. DTO giúp contract rõ, nhưng still cần quyền chủ thể trước khi tạo response.

### 8.2. Request DTO riêng

```java
package com.example.learning.profile;

import jakarta.validation.constraints.Size;

public record UpdateLearnerPreferenceRequest(
        @Size(max = 80) String displayName,
        Boolean emailNotificationsEnabled
) {}
```

Không đưa `role`, `tenantId`, `identityVerificationStatus` vào request object. Validation constraints chỉ kiểm shape, không kiểm actor có quyền sửa field; controller/service vẫn cần authz.

### 8.3. Một service controller skeleton

```java
package com.example.learning.profile;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/v2/learners")
public class LearnerSelfController {
    private final LearnerSelfService service;

    public LearnerSelfController(LearnerSelfService service) {
        this.service = service;
    }

    @GetMapping("/{learnerRef}/summary")
    public LearnerSelfSummaryResponse summary(
            @PathVariable String learnerRef) {
        return service.getAuthorizedSummary(learnerRef);
    }
}
```

`LearnerSelfService` là service app-specific phải lấy actor từ Spring Security verified principal, xác minh ownership/tenant và trả tối thiểu fields. Không để route path là authority.

### 8.4. Mapper theo allowlist

```java
public LearnerSelfSummaryResponse toResponse(
        AuthorizedLearnerSummary source) {
    return new LearnerSelfSummaryResponse(
            source.displayName(),
            source.accountStatus(),
            source.emailNotificationsEnabled()
    );
}
```

Tạo DTO bằng constructor explicit giúp reviewer thấy fields. Tránh `BeanUtils.copyProperties(entity, responseBean)` hoặc mapper auto-map tất cả khi đang phát hành sensitive data; nếu dùng MapStruct hay tương đương, enforce explicit mapping cùng compile-time tests.

### 8.5. Jackson annotations không thay quyền

`@JsonIgnore` có thể không serialize một field trong một representation/config, nhưng không ngăn DB read, logging, CSV export hoặc broker serializer khác. `@JsonView` giúp tạo views JSON theo cấu hình nhưng dễ sai nếu default view inclusion hoặc annotation thiếu. Với high-risk APIs, **response DTO riêng và test actual JSON** thường rõ ràng hơn một entity với nhiều views.

### 8.6. Serialization rules

Cần quyết định:

- Null field bị omit hay giữ?
- New optional field có tự xuất ra JSON không?
- Nested DTO serialization có ghi sensitive child?
- Enum/toString có chứa raw token?
- Unknown request property reject hay ignore?
- Error wrapper có echo object?

Đặt policy theo contract và test wire bytes. Một DTO class field set không đủ nếu có custom serializer, filters hoặc dynamic maps.

### 8.7. Sensitive data trong toString/logging

Java records mặc định có `toString()` hiển thị các components, nên một DTO chứa PII có thể bị log vô ý. Không dùng `log.debug("{}", payload)` đối với sensitive DTO; audit safe references và reason codes, protected log policies.

### 8.8. Validation of outbound fields

Đối với data exports/partner APIs nhạy cảm, test schema/headers/actual payload trước release, và sau deploy bằng synthetic checks. Không cho `@JsonAnyGetter` hay `Map<String,Object> extras` tự thêm cột chưa được phân loại.

## 9. Policy-aware projection tại application service

### 9.1. Tách quyền và mapper

```text
HTTP request
  -> trusted actor context
  -> resource/tenant/role/purpose authorization
  -> load approved projection contract + version
  -> execute scoped source query
  -> map approved fields
  -> validate output contract
  -> return/emit + safe audit
```

Nếu kiểm quyền sau khi đã trả raw object vào network/cache không còn đúng boundary.

### 9.2. Các types minh họa

```java
package com.example.learning.security;

import java.util.Set;

public record VerifiedActor(
        String actorRef,
        String tenantRef,
        Set<String> grantedCapabilities
) {}

public record ProjectionContract(
        String contractRef,
        String schemaVersion,
        String audienceRef,
        Set<String> approvedFields,
        String policyRef
) {}
```

Không để HTTP caller tự tạo những objects này. `VerifiedActor` phải đến từ trusted authn/workload mapping; `ProjectionContract` từ trusted catalog được reviewer phê duyệt.

### 9.3. Business service

```java
package com.example.learning.profile;

import java.util.Objects;

public final class AuthorizedLearnerSummaryService {
    private final VerifiedActorProvider actorProvider;
    private final LearnerAuthorizationPolicy accessPolicy;
    private final LearnerProjectionRepository repository;
    private final SafeAuditWriter audit;

    public AuthorizedLearnerSummaryService(
            VerifiedActorProvider actorProvider,
            LearnerAuthorizationPolicy accessPolicy,
            LearnerProjectionRepository repository,
            SafeAuditWriter audit) {
        this.actorProvider = Objects.requireNonNull(actorProvider);
        this.accessPolicy = Objects.requireNonNull(accessPolicy);
        this.repository = Objects.requireNonNull(repository);
        this.audit = Objects.requireNonNull(audit);
    }

    public LearnerSelfSummaryResponse getAuthorizedSummary(
            String requestedLearnerRef) {
        var actor = actorProvider.requireVerified();
        var decision = accessPolicy.evaluate(
                actor, requestedLearnerRef, "SELF_PROFILE_VIEW");
        if (!decision.allowed()) {
            audit.record(actor.actorRef(), "LEARNER_SUMMARY",
                    "DENY", decision.reasonCode());
            throw new ResourceAccessDeniedException();
        }

        var summary = repository.findAuthorizedSummary(
                actor.tenantRef(), decision.authorizedLearnerRef());
        audit.record(actor.actorRef(), "LEARNER_SUMMARY",
                "ALLOW", "READ_COMPLETED");
        return new LearnerSelfSummaryResponse(
                summary.displayName(), summary.accountStatus(),
                summary.emailNotificationsEnabled());
    }
}
```

Các interfaces/classes `VerifiedActorProvider`, `LearnerAuthorizationPolicy`, `LearnerProjectionRepository`, `SafeAuditWriter` và exception là **app-specific pseudo-implementation**, không sẵn trong Spring Boot. Production cần xử lý missing record, exceptions, transaction semantics, audit durability và resource state/version races; service role/grants không được broad vượt purpose.

### 9.4. Audit không phải toàn payload

Một audit event có thể ghi actorRef, tenantRef, resourceRef (theo scope), projectionContractRef, decision/outcome/time và requestRef, nhưng không cần raw email/scores. Protected evidence nếu cần có quyền/retention riêng.

### 9.5. TOCTOU và stale authorization

Nếu quyết định projection được tính cho resource version v3 nhưng query trả v4 có trường mới hoặc permission đã revoke, kết quả có thể sai. Với high-risk flows, dùng trusted version binding, transactional/optimistic checks, cache expiry, policy revalidation trước publish.

### 9.6. Cẩn trọng với dynamic return types

Một API `Map<String,Object>` giúp linh hoạt nhưng làm field allowlist dễ bị phá khi feature mới thêm. Nếu cần dynamic fields, chỉ map từ registry field ID → approved function/serializer, không từ arbitrary property names/request strings.

## 10. GraphQL: query projection không tự là security

### 10.1. Caller tự chọn trường

GraphQL cho phép query:

```graphql
query {
  learner(ref: "SYNTH-L-017") {
    displayName
    accountStatus
    guardianPhone
    verificationDocumentRef
  }
}
```

Nếu schema expose các fields nhạy và resolvers không kiểm field/object authorization, attacker có thể lấy chúng dù UI không query. Cần permissions theo resolver/field và resources, không chỉ login chung.

### 10.2. Schema public/private

Có thể thiết kế GraphQL schema tách:

- Public catalog không chứa profile/grade fields.
- Learner-self type cho người học đã xác minh.
- Instructor assessment type có row/field authorization.
- Support case type với masked contacts và case scope.

Không expose full JPA entity với `@SchemaMapping` auto-discover toàn quan hệ nếu thiếu đánh giá.

### 10.3. Query complexity và depth

Field projections linh hoạt có nguy cơ nested traversal, alias/fragments, batching, query complexity/memory và enumeration. Đặt depth/complexity/field budgets, rate/abuse controls và authorization từng resource. Complexity limits chỉ giảm DoS, **không thay field authz**.

### 10.4. Fragments/aliases có thể làm lộ field

```graphql
query {
  learner(ref: "SYNTH-L-017") {
    safeName: displayName
    privateContact: guardianPhone
  }
}
```

Response alias `privateContact` không làm field trở thành loại khác; policy phải dựa field identity/schema coordinates, không theo tên alias mà caller tự đặt.

### 10.5. DataLoader/cache

Một resolver lấy raw entity để phục vụ các fields khác nhau có thể lưu full PII trong per-request/shared cache; key thiếu tenant/permission scope có thể gây cross-tenant reuse. Thực thi typed projections và scoped caches, không dựa vào selection set trong UI.

### 10.6. Introspection không phải bảo mật

Ẩn schema introspection có thể giảm discovery cho một số interfaces, nhưng không chặn field access nếu resolver có thể gọi. Security là authorization và contract enforcement trên operations.

### 10.7. Mutation fields

GraphQL input object cũng có mass assignment: client tự gửi `role:"ADMIN"` hoặc `tenantRef`. Tách input types và kiểm permission per action/field; không bind mutation input lên entity không kiểm soát.

### 10.8. Test

Test query fields trực tiếp, aliases/fragments, nested relations, other-tenant references, batch queries, error messages, introspection behavior và unauthorized fields. Pass chỉ khi **resolvers không đưa sensitive raw values vào unauthorized response/context/logs**, không chỉ UI ẩn field.

## 11. gRPC/Protobuf: message schema không phải whitelist được phép cho mọi actor

### 11.1. Response schema

```proto
syntax = "proto3";
package learning.profile.v2;

message LearnerSummaryRequest {
  string learner_ref = 1;
}

message LearnerSummaryResponse {
  string display_name = 1;
  string account_status = 2;
  bool email_notifications_enabled = 3;
}

service LearnerProfileService {
  rpc GetSelfSummary(LearnerSummaryRequest)
      returns (LearnerSummaryResponse);
}
```

Ví dụ chỉ cho thấy contract tối thiểu, không triển khai authn/authz. `learner_ref` trong request vẫn cần verified ownership/tenant check ở server.

### 11.2. Protobuf unknown fields

Protobuf hỗ trợ unknown fields trong nhiều implementations; behavior khi parse/forward/serialize phụ thuộc runtime, version và message transformations. **Không giả định consumer bỏ qua unknown fields thì bytes chắc chắn bị xóa khỏi message khi forward**. Test exact runtime behavior, schema compatibility và egress.

### 11.3. FieldMask

Google API-style `FieldMask` có thể yêu cầu field selections/partial updates; mask do client gửi chỉ là **intent**, không phải permission. Server phải whitelist allowed paths, kiểm field-level authz, reject sensitive paths, validate nested paths và không cấp quyền mass assignment.

### 11.4. Message evolution

Khi thêm `guardian_phone = 4` vào một shared response message, legacy clients có thể gặp thay đổi khả năng quan sát tùy runtime/clients/proxies; tốt hơn dùng dedicated response DTO/proto cho purpose. Giữ field numbers ổn định và reserve removed numbers/names theo Protobuf guidelines khi thay đổi schema.

### 11.5. Metadata và trailers

gRPC metadata có thể mang token, tenant labels, trace headers và error details. Không đưa full PII hay bearer credentials vào diagnostic trailers/traces; mTLS/interceptors bảo vệ truyền tải nhưng không thay payload minimization.

### 11.6. Streaming

Một server-streaming RPC có thể trả nhiều messages theo thời gian. Authorization có thể thay giữa stream; cần định nghĩa revalidation, cancellation/backpressure và xử lý lỗi giữa chừng. Không xem initial ALLOW là quyền vô hạn cho mọi data của stream sau này.

### 11.7. Backward compatibility và security

Một thay đổi wire-compatible chưa chắc privacy-compatible. Thêm optional field có thể không phá client parser nhưng vẫn tiết lộ dữ liệu mới. Schema review phải đánh giá **ai nhận bytes** trước khi gọi upgrade “non-breaking”.

## 12. Contract projection ở REST: response profile, PATCH và exports

### 12.1. Endpoint theo mục đích

Thay một endpoint trả toàn bộ profile cho mọi actor, cân nhắc:

```text
GET   /v2/me/summary
GET   /v2/instructor/courses/{courseRef}/gradebook
GET   /v2/support/cases/{caseRef}/learner-contact
POST  /v2/reports/cohort-completions
PATCH /v2/me/preferences
```

Mỗi endpoint có purpose/field contract và security policy rõ, không có nghĩa tự động cần tách endpoint cho từng field. Thiết kế phải cân bằng dễ vận hành, versioning và least privilege.

### 12.2. JSON response ví dụ

```json
{
  "displayName": "Synthetic Learner",
  "accountStatus": "ACTIVE",
  "emailNotificationsEnabled": true
}
```

Không trả:

```json
{
  "learnerRef": "SYNTH-017",
  "displayName": "Synthetic Learner",
  "accountStatus": "ACTIVE",
  "email": "synthetic@example.test",
  "guardianPhone": "+00-0000-0000",
  "verificationDocumentRef": "SYNTH-DOC-017",
  "passwordHash": "NOT-A-REAL-HASH",
  "role": "STUDENT",
  "internalRiskScore": 0.82
}
```

Ví dụ dữ liệu giả, không có record thật. Không cho phép “UI chỉ render ba trường” làm lý do trả full object.

### 12.3. PATCH và sự khác biệt absent/null

Trong PATCH, `field absent` có thể nghĩa “giữ nguyên”, còn `field:null` có thể nghĩa “xóa”, tùy contract. Không dùng một mapper mà null tự reset security/purpose fields. Các field có thể chỉnh phải được allowlisted và kiểm transition/authorization; đồng thời phân biệt JSON Patch/Merge Patch semantics khi sử dụng.

### 12.4. Partial response không tự quyết định scope

Một `fields=displayName,status` có thể vẫn lộ information của người ngoài tenant. Trước khi projection, kiểm resource ownership/assignment; sau đó giới hạn allowed fields.

### 12.5. API pagination/filter/sort

Một endpoint chỉ trả safe fields nhưng cho filter theo `email` hoặc sort theo `riskScore` có thể cho phép suy thuộc tính qua response differences/time/count. Field authorization phải xét **field dùng trong predicates, ordering, groupBy và metadata count**, không chỉ fields xuất ra.

### 12.6. ETags, caches và metadata

ETag có thể lộ thông tin thông qua thay đổi của private resource nếu dùng không phù hợp; cache keys thiếu identity/tenant/permission scope có thể trả response của người khác. Review headers (`Cache-Control`, `Vary` khi phù hợp), CDN/proxy setup, signed links và stable identifiers.

### 12.7. HTTP errors

`400 Validation failed: email=...` hoặc error JSON có `rejectedValue` có thể lộ raw input. Dùng path/category/reasonCode, không echo secret/PII. Log chứa request details cũng là data copy cần hạn chế.

### 12.8. OpenAPI là tài liệu, không phải enforcement

OpenAPI schemas mô tả fields và security schemes nhưng backend vẫn có thể serialize extra properties nếu implementation sai. CI có thể compare actual response JSON với contract, detect additional properties và review schema drift.

## 13. Message/event projection: “event xảy ra” khác “full row changed”

### 13.1. Domain event vs data snapshot

Một domain event `LearnerStatusChanged` thường cần truyền:

```json
{
  "eventType": "LearnerStatusChanged",
  "eventId": "EVT-SYNTH-017",
  "learnerRef": "L-OPAQUE-SYNTH-017",
  "newStatus": "ACTIVE",
  "occurredAt": "2026-11-30T08:45:00Z"
}
```

Không cần tự kèm:

```json
{
  "eventType": "LearnerStatusChanged",
  "learner": {
    "learnerRef": "L-OPAQUE-SYNTH-017",
    "email": "synthetic@example.test",
    "guardianPhone": "+00-0000-0000",
    "birthDate": "1997-05-17",
    "assessmentHistory": [91, 87],
    "supportNotes": "synthetic restricted example"
  }
}
```

Nếu subscriber chỉ cần kích hoạt cập nhật trạng thái, whole snapshot là overcollection. Event chứa `learnerRef` vẫn linkable và cần classification, access/retention; không gắn “anonymous” chỉ vì reference opaque.

### 13.2. Notification event vs delivery address

Một event để trigger email có thể dùng `recipientRef` và templateRef; notification service có quyền gọi contact service trong đúng purpose để lấy email ngay tại boundary gửi. Điều này giảm số lượng consumers nhìn thấy email, nhưng tăng dependency và cần idempotency/authorization/retention đúng. Không biến consumer thành public lookup cho arbitrary IDs.

### 13.3. Các kiểu message

| Loại | Payload cần thiết | Rủi ro |
| --- | --- | --- |
| Domain event | ID, action, minimal business change | Consumer tự đòi full snapshot |
| Integration event | Approved external contract fields | Audience broad/long retention |
| Command | Tham số cần để xử lý action | Client self-authorized role/tenant |
| CDC change record | Before/after column image tùy connector | Raw PII/secret replication |
| Notification | Recipient/template/context tối thiểu | Address/body copied to broker |
| Audit event | Actor/resource/action/decision/outcome refs | Raw request/response in logs |
| DLQ entry | Failure category + message pointer/controlled payload | Sensitive originals retained |

### 13.4. Message audience là một phần của contract

Một private broker topic có nhiều consumer groups. Khi thêm consumer mới, data sharing thực tế mở rộng; không mặc định mọi subscriber nội bộ được đọc toàn payload. Thiết kế audience-specific topics/contracts hoặc filtered delivery theo policy, kèm access review.

### 13.5. Không dùng event field `classification=PUBLIC` do producer tùy ý

Nếu publisher tự đặt metadata nhằm bypass gateway/DLP, classification thành không đáng tin. Metadata phải lấy từ trusted catalog/policy, gắn producer identity/version, và downstream enforce dựa chính sách được tin cậy.

### 13.6. “Send only changed fields” không luôn đủ

Một delta event chỉ chứa changed field `email` vẫn rò email nếu recipient không cần. Định nghĩa event theo consumer purpose và business operation, không chỉ thay full snapshot bằng generic partial row update.

### 13.7. Event streams có history

Một message hôm nay có fields tối thiểu nhưng topic history của năm ngoái chứa raw profile. ACL cho consumer mới có thể cho đọc lại older offsets, snapshots và DLQs. Governance phải xét **historical versions** và khả năng replay, không chỉ current event schema.

### 13.8. Pub/sub contract và semantic version

Không gán cùng tên `LearnerUpdated` cho nội dung khi trước nghĩa “profile changed”, nay nghĩa “status approved”; consumer có thể suy sai. Version event contract theo semantics, deprecation plan và migration của subscribers.

## 14. Event envelope và metadata có thể chứa dữ liệu nhạy

### 14.1. Tách envelope/payload

```json
{
  "eventId": "EVT-SYNTH-051",
  "eventType": "CourseEnrollmentCompleted",
  "schemaVersion": "2.0",
  "producerRef": "enrollment-service",
  "occurredAt": "2026-11-30T09:10:00Z",
  "tenantRef": "SYNTH-TENANT-07",
  "correlationRef": "REQ-OPAQUE-051",
  "purposeRef": "COMPLETION_REPORTING",
  "dataClassification": "CONFIDENTIAL",
  "payload": {
    "enrollmentRef": "ENROLL-SYNTH-019",
    "courseGroup": "BACKEND",
    "completionState": "FINAL"
  }
}
```

Ví dụ giả định. Không có một standard envelope duy nhất; schema cần contract ownership, producer trust, versioning và validation. `tenantRef`, `correlationRef` và `enrollmentRef` vẫn là linkable metadata.

### 14.2. Message key là một data field

Nếu Kafka message key = email hoặc phone, broker logs/compaction/monitoring/connector có thể lưu nó độc lập với payload. Dùng opaque routing IDs khi thật cần ordering/partitioning, phân loại key, đặt retention và kiểm logs. Hash email làm key vẫn có rủi ro dictionary/linkage.

### 14.3. Headers có thể lộ secrets

Tránh đưa:

- Access/refresh tokens.
- Full email/phone.
- Signed object URLs.
- Raw SQL parameters.
- Confidential case narrative.
- Full HTTP Authorization headers.

vào Kafka headers, AMQP properties hoặc tracing baggage. Headers thường bị copy giữa middleware, DLQ và observability agents.

### 14.4. Correlation IDs không đồng nghĩa anonymous

Một ID opaque có thể nối hàng chục events hoặc map về người qua internal catalog; vẫn cần least privilege và purpose. Không tạo high-cardinality PII metric labels từ `correlationRef`.

### 14.5. Classification của envelope và payload

Envelope classification nên phản ánh payload và metadata theo chính sách; không coi toàn envelope safe chỉ vì payload không có direct PII. Nếu event body đã removed nhưng headers có `guardianPhone`, data disclosure vẫn xảy ra.

### 14.6. Ordering/sequence metadata

Event sequence per aggregate giúp consistency, nhưng keys/subject refs có thể bị re-identify. Hạn scope truy vấn và retention; no raw identities in route/topic names.

### 14.7. Sensitive event types

Tên `LearnerMedicalSupportRequested` tự nó có thể tiết lộ category membership ngay cả khi payload chỉ chứa eventId. Cân nhắc topic access/naming/metadata classification và người đọc event headers.

### 14.8. Multi-hop forwarding

Message từ source đi broker A → integration middleware → broker B có thể giữ unknown fields, headers hoặc raw payload. Một consumer projection ở cuối không có nghĩa intermediary chưa nhận. Test các hops, serializer behavior và egress boundaries.

## 15. Publisher-side projection và transactional outbox

### 15.1. Publisher chịu trách nhiệm đầu tiên

Không giao mọi trách nhiệm data minimization cho consumer. Producer biết domain operation và intended integration contract, phải tạo **minimal message object** trước khi serialize/write outbox.

### 15.2. Event record riêng

```java
package com.example.learning.events;

import java.time.Instant;
import java.util.UUID;

public record LearnerStatusChangedV2(
        UUID eventId,
        Instant occurredAt,
        String learnerRef,
        String tenantRef,
        String newStatus,
        String policyRef
) {}
```

Không đưa entity JPA vào record hoặc dùng `Map<String,Object> entityAsJson`; explicit constructor/mapper và schema test dễ review hơn. Values như learnerRef vẫn sensitive/linkable.

### 15.3. Mapping ở domain boundary

```java
public LearnerStatusChangedV2 toEvent(
        VerifiedStatusTransition transition) {
    return new LearnerStatusChangedV2(
            transition.eventId(),
            transition.committedAt(),
            transition.learnerRef(),
            transition.tenantRef(),
            transition.newStatus(),
            transition.policyRef()
    );
}
```

`VerifiedStatusTransition` là app-specific type từ authorized, committed business operation. Không tạo `SUCCEEDED` event chỉ vì HTTP request accepted hoặc policy ALLOW, nếu actual state change chưa commit.

### 15.4. Transactional outbox

```mermaid
sequenceDiagram
    participant API as Spring Boot service
    participant DB as Business DB
    participant OB as Outbox table
    participant PUB as Outbox publisher
    participant MQ as Broker
    participant C as Consumer
    API->>DB: Transaction begin / update scoped state
    API->>OB: Insert minimal approved event
    DB-->>API: Commit atomically with outbox
    PUB->>OB: Poll pending events
    PUB->>MQ: Publish eventId + schema payload
    MQ-->>PUB: Broker ack
    PUB->>OB: Mark published (may retry)
    MQ->>C: Deliver minimal event
    C->>C: Validate/authz/idempotent effect
```

Để dùng một transaction thực sự, business rows và outbox phải nằm trong **cùng transactional resource**. Nếu lưu outbox ở database khác hoặc gửi Kafka trực tiếp trong transaction JPA mà không có distributed transaction/protocol đúng, không tự tuyên bố atomicity.

### 15.5. SQL outbox mẫu

```sql
CREATE TABLE app_outbox (
    event_id         UUID PRIMARY KEY,
    event_type       VARCHAR(120) NOT NULL,
    schema_version   VARCHAR(30) NOT NULL,
    tenant_ref       VARCHAR(160) NOT NULL,
    purpose_ref      VARCHAR(160) NOT NULL,
    payload_json     JSONB NOT NULL,
    created_at       TIMESTAMPTZ NOT NULL,
    publish_state    VARCHAR(30) NOT NULL DEFAULT 'PENDING',
    attempt_count    INTEGER NOT NULL DEFAULT 0,
    next_attempt_at  TIMESTAMPTZ
);
```

Outbox **không phải nơi giữ full raw entities**. `payload_json` phải validated theo minimal event schema, không chứa secrets, arbitrary headers hoặc free text ngoài contract. Có IAM, encryption, TTL/reconciliation, retry và monitoring.

### 15.6. SQL mutation cùng outbox

```sql
BEGIN;

UPDATE learning.learner_profile
SET account_status = :approved_status
WHERE tenant_ref = :verified_tenant_ref
  AND learner_ref = :authorized_learner_ref
  AND account_status = :expected_prior_status;

-- Application/stored procedure phải xác nhận affected row count = 1
-- trước khi insert event và commit.
INSERT INTO app_outbox (
    event_id, event_type, schema_version,
    tenant_ref, purpose_ref, payload_json, created_at
)
VALUES (
    :event_id, 'LearnerStatusChanged', '2.0',
    :verified_tenant_ref, 'STATUS_NOTIFICATION',
    :validated_minimal_event_json, NOW()
);

COMMIT;
```

Ví dụ SQL không tự kiểm tra số hàng update; **ứng dụng phải rollback** nếu không đúng một hàng hoặc policy/state không hợp lệ. Chỉ ghi event describing outcome chính xác. Nếu rollback, outbox record cùng transaction cũng rollback; denied attempts có thể cần audit riêng theo policy.

### 15.7. Exactly once không tự có

Outbox publisher có thể publish thành công rồi crash trước khi mark published, gây delivery lặp. Consumers cần idempotency theo eventId/operationRef, phiên bản aggregate, dedup và state transition checks. Không gọi hệ thống “exactly-once toàn end-to-end” chỉ vì dùng outbox.

### 15.8. Delivery ack khác business outcome

Broker ack chỉ xác nhận tới một boundary của broker, không chứng minh email đã gửi, consumer đã lưu, notification người dùng đã đọc hoặc downstream DB đã commit. Audit các stage với semantics riêng: `CREATED`, `PUBLISHED`, `CONSUMED`, `APPLIED`, `DELIVERED/UNKNOWN`.

## 16. Consumer projection và least privilege

### 16.1. Mỗi consumer có nhu cầu khác

`LearnerStatusChangedV2` có thể tới:

- Notification worker: recipientRef + newStatus.
- Analytics: course/aggregate count sau approved transformation.
- Search index: status indicator theo resource ACL.
- Security audit: safe action/status/actor refs.

Không nên mọi consumer nhận full profile chỉ để tự chọn 2 fields. Cân nhắc distinct event contracts, audience-specific channels hoặc an internal enrichment API có scoped authorization.

### 16.2. Consumer-side minimization vẫn cần

Khi consumer đã nhận minimal event, nó có thể:

- Chỉ lưu fields cần vào read model.
- Không ghi payload ra logs.
- Không forward unknown/unapproved fields sang vendor.
- Apply retention và subject/tenant scoping.
- Delete downstream cache khi source updated/deleted.

Publisher projection **không thay** consumer processing restrictions.

### 16.3. Enrichment không được phá mục đích

Consumer nhận `learnerRef` rồi gọi learner-service để lấy **full profile** là data expansion ngoài contract. Enrichment API phải purpose-scoped, field-allowlisted và audit; không để eventRef thành general-purpose data access token.

### 16.4. Versioned consumption

Consumer cần validate required fields, event type/version, producer identity và tenant scope, không deserialize arbitrary JSON vào internal entity; unknown fields không được tự copy vào outgoing event. Với incompatibility, quarantine/review và ghi coverage gap, không silently drop.

### 16.5. Consumer group isolation

Kafka topic ACL / AMQP exchanges/queues nên xét producer/consumer identities, data classification và audience. Một worker chỉ cần notification events không nên đọc mọi topic grade/support/identity documents.

### 16.6. Consumer caching/read models

Một projection read model chứa stable IDs hoặc status history vẫn có retention và access rules. Mỗi service có backup/replica/search index; xóa source không tự xóa tất cả downstream copies.

### 16.7. Replayed events

Khi replay events cũ qua consumer mới, có thể gặp schema cũ chứa PII hoặc deleted subject. Cần replay authorization, schema handling, retention policy và deletion tombstones/epochs để không tái tạo dữ liệu đã được xóa hợp lệ.

### 16.8. Consumer error paths

Không log whole deserialization failure payload. Use eventId, schemaRef, validation reason, producerRef, safe field paths và protected evidence refs. Nếu cần raw payload để forensic, giữ restricted short-lived access và audit case.

## 17. Message schema evolution: compatible không đồng nghĩa ít dữ liệu

### 17.1. Ba chiều cần review

1. **Wire/serializer compatibility:** Old/new readers có đọc được không?
2. **Business/semantic compatibility:** Ý nghĩa field/event có đổi không?
3. **Privacy/security compatibility:** New/old audiences có nhìn thấy fields không được phép không?

Một optional field `guardianPhone` thêm vào JSON event có thể backward-compatible về parse, nhưng privacy-breaking khi topic đã có nhiều consumers không được xem contact.

### 17.2. JSON Schema và `additionalProperties`

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "LearnerStatusChangedV2",
  "type": "object",
  "required": ["eventId", "eventType", "schemaVersion", "learnerRef", "newStatus"],
  "properties": {
    "eventId": { "type": "string", "format": "uuid" },
    "eventType": { "const": "LearnerStatusChanged" },
    "schemaVersion": { "const": "2.0" },
    "learnerRef": { "type": "string", "maxLength": 160 },
    "newStatus": { "enum": ["ACTIVE", "SUSPENDED", "CLOSED"] }
  },
  "additionalProperties": false
}
```

`additionalProperties:false` giúp kiểm một object ở schema này khi validator thực sự chạy. Nó **không thay** authz, payload classification, nested schemas hoặc actual serialization; JSON Schema `format` validation behavior cũng tùy validator/config.

### 17.3. Avro

Avro schemas có fields/defaults và compatibility rules tùy registry/subject config. Một consumer có thể đọc fields mới hoặc không, tùy writer/reader schema; không kết luận mọi serializer tự discard sensitive data ở broker. Review exact topic/subject versions và payload bytes.

### 17.4. Protobuf

Giữ field numbers ổn định; khi remove field nên reserve number/name theo hướng dẫn Protobuf. Tuy nhiên một schema mới thêm sensitive field dù parse-compatible vẫn cần recipient authorization và egress review.

### 17.5. Event semantic drift

`courseCompleted=true` có thể trước nghĩa “đã vượt qua tất cả bài kiểm tra”, sau đổi thành “đã xem hết video”. Nếu không đổi contract/semantic version, consumers có thể đưa ra quyết định sai. Versioning không chỉ bảo vệ parser, mà cả dữ liệu và nghiệp vụ.

### 17.6. Deprecation vs deletion

Xóa field khỏi new schema không xóa old events trong retained topics/DLQ/backups. Cần inventory historical versions, retention, consumer replay compatibility và incident/disposition khi field cũ từng nhạy.

### 17.7. Optional fields và defaults

Một field missing không nên mặc định thành `classification=PUBLIC` hoặc `decision=ALLOW`. Dùng unknown/review state khi thiếu security-relevant metadata; defaulting cho compatibility chỉ hợp lệ nếu preserve security semantics.

### 17.8. Schema review gate

```yaml
event_schema_review:
  event_type: LearnerStatusChanged
  version: "2.0"
  producer_ref: learner-domain-service
  purpose_ref: status-notification
  authorized_audiences:
    - notification-worker
  allowed_payload_fields:
    - learnerRef
    - newStatus
  forbidden_payload_fields:
    - email
    - guardianPhone
    - assessmentResults
    - supportNotes
    - credentialMaterial
  forbidden_metadata_fields:
    - authorizationHeader
    - signedObjectUrl
  schema_compatibility_review: PASS_FOR_TESTED_CONSUMERS
  privacy_review_state: APPROVED_FOR_SCOPE
```

Hai loại review phải được xác thực bởi pipeline, không chỉ file YAML. Thêm consumer group mới cần đánh giá audience và historical event access.

## 18. CDC và database change event: điểm dễ copy dữ liệu thừa

### 18.1. CDC không phải domain projection mặc định

Change Data Capture thường phản ánh row-level updates từ DB/transaction log. Một event có thể chứa before/after image, table/schema, key, operation code, timestamps, source metadata. Nếu bảng learner chứa email, phone, document refs, CDC có thể chuyển chúng sang broker dù consumer chỉ cần `status`.

### 18.2. Before/after image

```json
{
  "op": "u",
  "before": {
    "learnerRef": "SYNTH-L-017",
    "accountStatus": "PENDING",
    "email": "synthetic@example.test"
  },
  "after": {
    "learnerRef": "SYNTH-L-017",
    "accountStatus": "ACTIVE",
    "email": "synthetic@example.test"
  }
}
```

Synthetic CDC-style JSON, không phải raw event contract của một connector cụ thể. Dù email không đổi, nó vẫn có mặt trong before/after payload và có thể được lưu ở retention dài.

### 18.3. Projection và filtering

Một số connectors/transforms hỗ trợ include/exclude columns/fields hoặc route by table, nhưng semantics/version thay đổi. Cần kiểm:

- Source snapshot phase và streaming phase.
- Before/after availability theo DB replica identity/config.
- Message key, header, schema registry metadata.
- Rebalancing/resnapshot/replay behavior.
- DLQ on failure và raw original copies.
- New database column auto-inclusion.

Không mặc định một whitelist config bao phủ snapshot history hoặc internal connector logs.

### 18.4. Không dùng full CDC topic làm partner API

CDC phục vụ data synchronization trong restricted trust zone. Đối tác nên nhận integration event/data product đã review riêng, không subscribe trực tiếp raw learner table stream chỉ vì thuận tiện.

### 18.5. Topic partitioning/keys

Đặt Kafka key là `learnerRef` có thể cần ordering per learner nhưng tạo linkability; không dùng email làm key. Review category, producer/consumer roles, retention và partitioner/monitoring visibility. Nếu dùng hash, nhớ digest vẫn linkable.

### 18.6. Tombstones và log compaction

Kafka compacted topics có thể giữ latest value per key, tombstones hỗ trợ deletion semantics trong một số cấu hình; retention/compaction timing không đảm bảo mọi disk backups/mirrors/DLQs đã bị xóa. Consumer phải xử lý delete events/idempotency và replays theo mục đích.

### 18.7. Schema drift

Khi nguồn thêm `guardian_phone`, CI/CD không nên để raw CDC tự thêm field lên partner topic mà không review. Tách internal CDC và external projection channels, kiểm actual messages và field allowlists.

### 18.8. Snapshot re-ingestion

Resnapshot sau restore có thể phát lại records đã bị xóa hợp lệ nếu nguồn snapshot cũ. Cần deletion ledger/epoch reconciliation, versioned catalog và các consumer postconditions; không chỉ dựa Kafka consumer offset.

## 19. DLQ, retry, broker logs và telemetry

### 19.1. DLQ có thể trở thành kho PII ngoài dự kiến

Khi serialize/validate event lỗi, một middleware có thể ghi **nguyên message** vào dead-letter queue cùng error headers. Nếu source topic chứa dữ liệu nhạy, DLQ có thể được đọc bởi vận hành viên rộng hơn hoặc giữ lâu hơn. Áp classification, IAM, retention/TTL, encryption và payload minimization.

### 19.2. Ghi lỗi tối thiểu

```json
{
  "eventType": "EVENT_SCHEMA_REJECTED",
  "eventRef": "EVT-SYNTH-051",
  "producerRef": "learner-service",
  "schemaRef": "LearnerStatusChanged-v2",
  "reasonCode": "FORBIDDEN_FIELD_PRESENT",
  "fieldPath": "$.payload.guardianPhone",
  "quarantineRef": "RESTRICTED-QUARANTINE-017",
  "rawPayloadInLog": false
}
```

Nếu raw event cần retain để sửa lỗi hợp lệ, để ở quarantined storage có quyền/TTL riêng, không copy vào error string/ticket/chat. `rawPayloadInLog=false` là cấu trúc mô tả, không thay kiểm chứng logs.

### 19.3. Retry không được enrich thừa

Một retry middleware nhận event ID và gọi `GET /learners/{id}` để lấy whole entity nhằm tái tạo message có thể tạo PII amplification. Replay phải dùng minimal approved event hoặc protected exact reference theo contract, không mở rộng do tiện debug.

### 19.4. Broker error headers

Serialization exceptions có thể chứa full message/truncated bytes hoặc sensitive field names/values; client libraries/connectors có options khác nhau. Review actual emitted logs/test errors bằng synthetic canaries.

### 19.5. Tracing baggage

Đừng dùng `email`, `nationalId` hoặc whole message payload làm OpenTelemetry span attributes/baggage hoặc metrics labels. Dùng opaque correlationRef/eventRef và safe reason codes; baggage truyền tới nhiều downstream services, dễ vượt purpose.

### 19.6. High-cardinality metrics

Metrics cần đếm eventType/schemaVersion/producer/outcome chứ không label per-person email/token. High cardinality vừa tốn tài nguyên vừa lộ behavioral metadata.

### 19.7. DLQ reprocessing và redaction

Nếu event schema thay, khi re-drive DLQ phải revalidate against current contract/recipient policy. Đừng re-publish raw legacy event vì parser mới “chịu được” fields. Cần idempotency, provenance và retention/incident controls.

### 19.8. Monitoring gap

Nếu projector/validator down và raw producer vẫn publish, có thể rò trước khi detector phục hồi. Chọn safe failure policy theo risk tier: block/defer high-risk outbound, restricted durable queue nếu phù hợp, alert/coverage. Không âm thầm fail open cho external release.

## 20. Masking, redaction, tokenization và aggregate projection

### 20.1. Bỏ trường thường tốt hơn che trường

Nếu notification worker chỉ cần biết `recipientRef` để gọi scoped contact service, không gửi masked email; nó không giúp gửi thông báo và vẫn có thể linkable. Nếu support UI cần xác minh một phần địa chỉ, masking có thể có ích nhưng không cho cả backend nhận dữ liệu thừa.

### 20.2. Masking theo actor/purpose

| Trường | Learner self | Assigned support | Partner reporting |
| --- | --- | --- | --- |
| Email | Full nếu use case cần | Masked/truncated khi đủ | Omit |
| Grade | Chính học viên, theo quyền | Omit nếu không liên quan | Aggregate only |
| Guardian phone | Theo policy/authorization | Omit hoặc masked per case | Omit |
| Learner ref | Context/internal | Opaque case ref nếu cần | Omit |
| Completion date | Record-level theo quyền | Omit | Quarter/group |
| Support note | Authorized case only | Assigned case redacted as needed | Omit |

Các trường hợp minh họa; áp dụng pháp lý/tuổi và quyền phụ huynh theo chính sách cụ thể.

### 20.3. HMAC/hash không tự anonymous

`SHA-256(email)` vẫn có thể bị dictionary lookup; `HMAC_k(email)` giảm guessing đối với actor không có key nhưng output stable vẫn nối events, và key holder có thể map. Không dùng stable hash pseudonym làm default public event key.

### 20.4. Dynamic masking không giống static DTO

Một role-aware mapper có thể thay email thành partially masked string; tuy nhiên field vẫn tồn tại ở response, và rules phải áp đúng người/tenant/purpose. Với data không cần, **omit** field tốt hơn.

### 20.5. Aggregate outputs

```sql
SELECT
    course_group,
    date_trunc('quarter', completed_at) AS quarter_start,
    COUNT(DISTINCT learner_ref) AS completed_people
FROM learning.learning_completion
WHERE tenant_ref = :verified_tenant_ref
  AND completion_state = 'FINAL'
GROUP BY course_group, date_trunc('quarter', completed_at);
```

Query dùng learnerRef trong restricted compute để dedup, không đưa IDs vào result. Vẫn cần business denominator, small-cell/differencing review, prior releases và authorization. Một aggregate count 1 không tự an toàn để public.

### 20.6. Differential privacy

Nếu output là statistics cần formal DP, phải chọn unit of privacy, adjacency, contribution bounds, mechanism, ε/δ, composition và budget tracking. Thêm arbitrary random noise vào counts không tự là DP; DP không bảo vệ raw payload trong message logs.

### 20.7. Redaction ở free text

`supportNote` có thể chứa tên/địa chỉ dù schema chỉ là `TEXT`. Regex/NER/LLM-assisted redaction có false negatives; tốt nhất không đưa free-text vào event nếu purpose không cần. Nếu cần, restricted processing và review contextual identifiers, không đưa matched raw values vào logs.

### 20.8. Quá mức minimization có thể sai nghiệp vụ

Một instructor phải thấy grade chính xác cho lớp được phân công; không randomize điểm thật chỉ để giảm PII. Chọn authorized view với right data; còn partner báo cáo dùng aggregate hoặc controlled research access phù hợp.

## 21. Nested fields, collections, maps và derived properties

### 21.1. Nested JSON

```json
{
  "displayName": "Synthetic Learner",
  "preferences": {
    "theme": "dark",
    "contact": {
      "email": "synthetic@example.test"
    }
  },
  "customAttributes": {
    "emergencyPhone": "+00-0000-0000"
  }
}
```

Một mapper loại top-level `email` nhưng trả whole `preferences` thì nested contact vẫn lộ. Contract phải kiểm nested paths và unknown keys, không chỉ root field names.

### 21.2. Recursive projection

Một response `CourseDto` chứa `InstructorDto`, `LearnerDto[]` và nested `contactInfo` có thể mở data qua relationships. Field policy áp **toàn output graph**; không gắn whitelist cho object gốc mà bỏ qua child serializers.

### 21.3. Dynamic maps

`Map<String,Object> customFields` có thể thêm keys không báo migration. Với external API, dùng typed JSON Schema, allowlist/transform, reject unapproved paths và fallback conservative `REVIEW_REQUIRED`.

### 21.4. Arrays và cardinality

Một list `students[]` có thể tiết lộ membership dù chỉ chứa opaque IDs; một count/list length cũng có thể lộ cohort nhỏ. Data classification cần xem cả value, collection size và cross-query differences.

### 21.5. Derived fields

`dropoutRisk`, `lastActiveAt`, `averageGrade`, `contactHash` và embeddings có thể là information nhạy/linkable. Không suy output PUBLIC chỉ vì derived function bỏ direct identifier.

### 21.6. Field aliases

`contactKey` đổi tên từ email; `userFingerprint` tạo từ IP/device; `riskIndicator` từ support notes. Scanner dựa tên cột có thể bỏ sót. Dùng semantic lineage và domain review, không tin aliases.

### 21.7. Null/missing fields

Field value `null` vẫn có thể tiết lộ user chưa xác minh/không tham gia; error differences cũng có thể gây inference. Xác định contract cho omitted/null/default để không vô tình tạo side channel hoặc phá business semantics.

### 21.8. Nested projection testing

Tạo synthetic records với direct PII ở root, child object, array, arbitrary JSON key và string value. Verify all serializers/representations, including exceptions/traces, không chỉ kiểm field header.

## 22. Attachments, binary data và signed URLs

### 22.1. File reference không tự vô hại

Một `verificationDocumentRef`, `certificateDownloadUrl`, `supportAttachmentId` có thể dẫn tới tài liệu chứa PII. Không trả raw object storage path hoặc signed URL cho consumer không có quyền. Classification của reference phụ thuộc khả năng truy cập, resolver và content.

### 22.2. Signed URL là capability

Một signed URL có thể cho ai sở hữu link truy cập trong TTL/scope nhất định. Không ghi full URL/query signature trong HTTP response không được phép, broker payload, logs hay tracing. Nếu cần, dùng issuanceRef/assetRef, expiration và trusted server-side authorization.

### 22.3. File nội dung phụ

PDF có text layer/comment/metadata; XLSX có hidden sheets/formulas; ảnh có EXIF; ZIP có nested files. Một API chỉ projection metadata JSON nhưng cho tải full file có thể lộ nhiều hơn. Có riêng content transformation/review nếu cần tạo phiên bản public.

### 22.4. Streaming exports

Với CSV/XLSX/ZIP, validate approved fields/rows trước khi stream ra public/partner. Nếu bắt đầu stream rồi phát hiện field cấm ở cuối, dữ liệu trước đó có thể đã tới recipient, không thể thu hồi. Thiết kế private candidate → validate → approve → publish exact artifact.

### 22.5. Thumbnails/previews

Một response chỉ có thumbnail URL có thể trỏ tới bản gốc, metadata hoặc preview cache có ACL khác. Kiểm effective access, CDN cache, object version và deletion/retention.

### 22.6. Webhook attachments

Không gửi full gradebook PDF trong webhook “course completed”. Gửi eventRef/approved status và để recipient dùng scoped API nếu thật cần document. URL fetch phải enforce authz; không cấp anonymous raw file access.

### 22.7. Error feedback không echo content

Nếu file scan thất bại, error nên chứa category/format/assetRef và `UNINSPECTABLE`, không append base64 bytes hoặc OCR text vào log. Không coi unscannable content là clean.

### 22.8. Binary message codec

Protobuf/Avro/binary encoding không làm nội dung bí mật, chỉ đổi representation. Message classification và projection vẫn áp như với JSON, kể cả when opaque to monitoring pipeline.

## 23. Phân loại field trong request, headers, URL và message metadata

### 23.1. Các vị trí cần inventory

| Surface | Ví dụ rủi ro | Giảm thiểu |
| --- | --- | --- |
| URL path | Raw email/account identifiers | Opaque resource refs, scoped lookup |
| Query params | Sensitive filter values | Avoid PII in URL, safe logging |
| Request body | Role/tenant mass assignment | Typed request DTO + authorization |
| HTTP headers | Authorization, cookies, API key | No logging/forwarding outside purpose |
| Response body | Excessive DTO fields | Output contract/projection |
| Response headers | Signed link, unsafe cache metadata | Header validation and cache policy |
| Broker payload | Full entity/CDC row image | Minimal event contract |
| Broker key | Email as partition key | Opaque scoped key, access review |
| Broker headers | JWT/raw URL/PII | Safe metadata allowlist |
| Schema registry | Descriptions/examples with real PII | Synthetic examples, restricted metadata |
| DLQ/errors | Original payload + stacktrace | Restricted quarantine, safe error metadata |
| Metrics/traces | Per-user labels/raw prompts | Aggregate tags and protected evidence |

### 23.2. Request source security

Một server không chỉ cấm raw PII trong response; còn phải hạn data collection ở input. Nếu một API chỉ cần courseRef, không yêu cầu client gửi full learner profile. Contract validation có thể reject extraneous sensitive fields trước khi process/store.

### 23.3. Sensitive identifiers trên URL

Opaque IDs giúp tránh direct PII nhưng vẫn có thể bị enumerate hoặc map qua public sources. API phải kiểm authz và không cho query arbitrary IDs. Chỉ “khó đoán” ID không là access control.

### 23.4. Query filter side channels

Người dùng có thể suy email/riskScore qua `?filter=email=="x"` và count/latency dù field không được trả. Restrict filters/sorts/predicates theo classification và purpose, kiểm count metadata/rate limits và query combination disclosure.

### 23.5. Headers và tracing propagation

Một reverse proxy có thể copy request headers vào tracing baggage/ticket/debug logs. Cần structured allowlist (ví dụ traceRef, serviceRef), redact Authorization/Cookie/signed credentials và review third-party APM integrations.

### 23.6. Topic names và routing keys

Đừng tạo `topic.learner.EMAIL` hoặc routingKey chứa national ID. Topic metadata/ACL/retention độc lập body và có thể hiển thị rộng. Dùng stable non-PII topic names và approved routing references.

### 23.7. Message schema examples

Không copy sample event lấy production có real email/grade vào registry docs/tests. Dùng synthetic fixtures và safe field names, có retention của schema snapshots và change history.

### 23.8. End-to-end field inventory

Một field có thể đổi tên dọc đường: `email → contact → recipient → deliveryAddress`. Classification và data lineage phải theo semantics, không mất ở alias hoặc transformation; review copy/retention ở mỗi hop.

## 24. Retention, deletion và những bản sao sinh từ projection

### 24.1. Projection không tự xóa bản gốc

Một API trả ba fields không xóa source columns, read replica hay full entity trong cache. Một event đã lọc fields ở publisher không xóa events cũ hoặc CDC streams. Cần inventory data lifecycle:

| Tài sản | Vòng đời cần quản lý |
| --- | --- |
| Database source | Retention theo field/category và hold |
| API cache | Key auth/tenant scope, TTL, invalidation |
| HTTP gateway logs | Safe metadata retention, no raw PII |
| Durable outbox | Event payload tối thiểu, retry window, expiry |
| Broker topic | TTL/compaction, ACL, historical versions |
| Consumer read model | Purpose-specific data, deletion propagation |
| DLQ/quarantine | Restricted raw exceptions, retention và access |
| BI/warehouse | Data lineage, derived fields, archived copies |
| Object exports | Exact approved version, recipient, expiry |
| Backups/replicas | Restore controls, deletion reconciliation |
| AI datasets/vector indexes | Source linkage, deletion and reindex |
| External vendor | Contractual disposal/confirmation, limitations |

### 24.2. Data minimization giảm tác động xóa

Nếu event chỉ có `status` và opaque subjectRef, downstream có ít giá trị nhạy cần xử lý hơn. Tuy nhiên subjectRef vẫn linkable và events có thể có lịch sử hành vi; retention/rights không biến mất.

### 24.3. Deletion events

```json
{
  "eventId": "EVT-SYNTH-DEL-041",
  "eventType": "LearnerDataDispositionRequested",
  "schemaVersion": "2.0",
  "deletionCaseRef": "DEL-SYNTH-017",
  "subjectRef": "OPAQUE-SUBJECT-017",
  "tenantRef": "SYNTH-TENANT-07",
  "scopeRef": "CONTACT_AND_LEARNING_FEATURES",
  "reasonCode": "APPROVED_RETENTION_EXPIRY"
}
```

Không gửi toàn hồ sơ đang cần xóa hoặc raw email trong deletion event. Event này chỉ là **request/dispatch**, không chứng minh target DB, feature store hay broker history đã xóa.

### 24.4. Deletion state machine

```text
DELETION_SCOPE_RESOLVED
  -> RETENTION_AND_HOLD_EVALUATED
  -> TARGET_DISPATCHED
  -> TARGET_EXECUTION_ACKNOWLEDGED
  -> TARGET_POSTCONDITION_VERIFIED
  -> CASE_PARTIAL_OR_COMPLETE
```

Cần distinguish `PENDING`, `FAILED`, `UNKNOWN`, `VERIFIED_IN_SCOPE` và exceptions. Một consumer ack không phải chứng cứ physical purge; có thể có backups/versioned objects còn chờ disposition.

### 24.5. Event replay có thể làm data sống lại

Consumer rebuild read model từ retained Kafka topics có thể tái tạo contact/grade đã xóa nếu không có tombstone/deletion ledger và replay ordering đúng. Khi restore/replay, synchronize authoritative deletion/hold state **trước khi phục vụ requests**.

### 24.6. Data subject corrections

Nếu grade sửa vì nhập sai, event cũ có giá trị stale trong history. Consumer projections cần phân biệt current truth với historical events và xử lý correction/retraction semantics, không đưa historical wrong grade vào API report mới.

### 24.7. Retention theo mục đích, không một số ngày tùy ý

Audit events, notification deliveries, academic records, user preferences và restricted support notes có purposes/nghĩa vụ khác nhau. Chọn thời hạn theo data owner, pháp lý/hợp đồng và threat model; không dùng một TTL chung vì dễ quản lý. Một hold hợp lệ có thể giữ minimal evidence mà không cho phép secondary use/training.

### 24.8. External recipients và offline copies

Revoke API key/link ngăn future access trong phạm vi hệ thống nhưng không tự xóa CSV/message đã tải. Projection trước phát hành và contracts/recipient inventory quan trọng; ghi limitations thay vì tuyên bố “revoked = all copies destroyed”.

## 25. Multi-tenancy, row/field scope và service identities

### 25.1. Tenant là boundary và metadata nhạy

Một tenant ID có thể chưa là personal identifier nhưng có thể link activity của tổ chức/người dùng. Server chỉ tin verified tenant mapping; client-supplied `tenantRef` không là căn cứ để query/publish.

### 25.2. Per-tenant topics hay shared topics?

| Kiến trúc | Ưu điểm | Rủi ro/câu hỏi |
| --- | --- | --- |
| Topic chung, tenantRef trong event | Đơn giản, scale tốt | Consumer ACL toàn topic có thể đọc nhiều tenant |
| Topic theo tenant | Cách ly theo topic dễ hiểu hơn | Nhiều topics, metadata names, 운영 lifecycle |
| Topic theo data category/audience | Chia sẻ theo purpose rõ | Cần routing/filter chính xác |
| Internal CDC + published integration topics | Giữ raw trong trust zone | Cần audited projector/release gate |

Không có phương án tự động an toàn cho mọi setup. Với shared topic, payload minimization không thay **broker/consumer-level tenant isolation**; có thể cần separate topics/queues hoặc trusted intermediary.

### 25.3. Partition key không phải authz

Gắn key theo tenant giúp ordering/sharding nhưng một consumer có quyền đọc topic có thể đọc nhiều partitions. Không xem partitioning như ACL trừ khi product hỗ trợ boundary thật và được kiểm thử.

### 25.4. Service identities

Publisher/consumer/notification worker cần scoped credentials:

- Producer chỉ publish approved topics.
- Notification worker chỉ consume allowed events.
- Reporting worker không có raw profile DB role.
- External webhook publisher không có quyền xem full outbox.
- Quarantine operator không mặc định đọc mọi raw message.

### 25.5. Propagate verified context

Trong async processing, Spring Security request context/ThreadLocal không nhất thiết theo sang background thread/message. Truyền signed/trusted minimal work context hoặc re-authorize theo workload identity và resource ownership. **Không nhúng nguyên JWT/cookie** vào event để “giữ actor”.

### 25.6. Delegation và business purpose

Nếu admin thực hiện hành động thay learner, event có thể ghi initiating actor/workload/onBehalfOfRef/approved purpose khác nhau. Đừng ghi `actor=learner` giả; attribution sai có thể làm forensic và access policy sai.

### 25.7. Cross-tenant negative tests

Test:

1. Tenant A caller không đọc B profile dù chỉ requested displayName.
2. Tenant A không filter/sort theo B private score.
3. Topic subscriber A không đọc được B events nếu policy yêu cầu segregation.
4. DLQ operator không vô tình có quyền trên mọi tenant.
5. RAG/analytics consumers không join A/B qua stable pseudonym.
6. Cache key không trả response B cho A.

### 25.8. Unknown tenant/state

Event thiếu tenantRef ở workflow bắt buộc tenant không nên mặc định `GLOBAL` và forward. Quarantine/deny/review với safe reason, không bỏ context rồi phát cho broad audience.

## 26. Governance: từ classification tới projection có thể kiểm chứng

### 26.1. Ai quyết định một field được phát?

| Vai trò | Trách nhiệm |
| --- | --- |
| Domain/data owner | Purpose và meaning của fields |
| Privacy/security reviewer | Classification, misuse/PII risk, audience |
| API/event contract owner | Field sets, versioning, migration |
| Backend/producer engineer | Safe projection, authz, tests |
| Broker/platform operator | Topic ACL, retention, keys, DLQ |
| Consumer owner | Purpose-specific use, downstream retention |
| QA/ML/statistics reviewer | Semantic correctness, aggregate/model utility |
| Auditor | Evidence trong phạm vi, không raw PII tùy ý |

Ở tổ chức nhỏ có thể gộp roles nhưng cần approval, audit hoặc independent reviews cho high-risk release.

### 26.2. Catalog/projection lineage

```yaml
field_lineage:
  - source_column_ref: learning.learner_profile.email
    classification: CONFIDENTIAL
    projections:
      - output_field_ref: supportMaskedContact.emailHint
        transform_ref: masked-email-v2
        audience_ref: assigned-support-agents
      - output_field_ref: notificationDispatch.recipientRef
        transform_ref: scoped-recipient-lookup
        audience_ref: notification-worker
    forbidden_outputs:
      - partnerCohortReport.rawEmail
      - publicCourseEvent.contactEmail
```

Metadata không tự enforce. Schema lineage phải được dùng trong CI/release review và actual data-path verification, đồng thời bảo vệ catalog khỏi truy cập/đổi nhãn trái phép.

### 26.3. Policy as code mẫu

```yaml
field_projection_policy:
  policy_ref: field-egress-v4
  default_unknown_field: DENY
  data_categories:
    - name: AUTH_SECRET
      forbidden_channels: [PUBLIC_API, PARTNER_EVENT, TELEMETRY]
    - name: PII_DIRECT
      allowed_purposes: [VERIFIED_SELF_SERVICE, APPROVED_NOTIFICATION]
      raw_external_export: DENY
    - name: ACADEMIC_RECORD
      require_resource_authorization: true
      public_release: DENY_BY_DEFAULT
  contract_validation:
    reject_additional_properties: true
    validate_nested_fields: true
    validate_headers_and_keys: true
  broker:
    require_consumer_audience_review: true
    dlq_classification_inherits_original: true
```

Đây là policy illustration, không là cú pháp Spring/Kafka/OPA tự chạy. Cần quy định evaluation precedence, trust, error handling, rollout và comprehensive tests.

### 26.4. Classification drift và schema drift

Khi data owner nâng `contactHash` thành CONFIDENTIAL, cập nhật:

- API/event contracts đang dùng field.
- Consumer lists, BI and partner data products.
- Topic history/caches/older versions.
- DLP/egress rules, logs và tests.
- Access/retention/review decisions.

Không chỉ sửa tag trong catalog mà bỏ existing subscriptions.

### 26.5. Phê duyệt quyền subscriber

Một consumer mới subscribe topic chứa PII có thể là new data sharing. Cần purpose justification, ACL, field necessity, retention, vendor/region/contract review và access approval. Không xem việc “cùng network nội bộ” là đã có quyền.

### 26.6. Declassification không tự xảy ra

Derived/masked/aggregate data có thể ít nhạy hơn nhưng vẫn linkable hoặc business-confidential. Review data/recipient/small cohorts/cross-release, gắn decision với exact version; không tự hạ vì function `hash()` hay alias `anon`.

### 26.7. CI + runtime guards

CI kiểm contract diff, forbidden fields, nested schema, tests. Runtime kiểm verified actor/resource policy, serializer output, audience/topic permissions và drift alerts. Không coi one-time CI pass là proof mọi deployed integration đã đúng.

### 26.8. Decision evidence

```json
{
  "eventType": "PROJECTION_RELEASE_REVIEWED",
  "contractRef": "partner-cohort-report-v2",
  "reviewedSchemaRef": "partner-report-schema-v2",
  "actorRef": "APPROVED-REVIEWER-TEST",
  "purposeRef": "COHORT_ANALYTICS",
  "audienceRef": "NAMED_PARTNER",
  "decision": "REVIEW_REQUIRED",
  "reasonCode": "CROSS_RELEASE_DISCLOSURE_UNASSESSED",
  "rawPersonalValuesIncluded": false
}
```

Không xem `rawPersonalValuesIncluded=false` là self-proving; cần actual output validation/evidence, quyền truy cập và audit integrity.

## 27. Case study A: REST learner summary trả thừa hồ sơ

### 27.1. Bối cảnh

Ứng dụng có `GET /v1/learners/{ref}` trả JPA entity. Nhóm frontend chỉ hiển thị learner name và status, nhưng API trả:

```json
{
  "learnerRef": "SYNTH-L-019",
  "displayName": "Example Learner",
  "accountStatus": "ACTIVE",
  "email": "student@example.test",
  "guardianPhone": "+00-0000-0000",
  "assessmentResult": 91,
  "verificationDocumentRef": "SYNTH-DOC-019"
}
```

JSON synthetic. Một PATCH dùng entity binding còn cho caller gửi `role=ADMIN`. Nguy cơ gồm excessive data exposure, object/property authz và mass assignment.

### 27.2. Phân loại theo trường

| Field | Classification | Learner self summary |
| --- | --- | --- |
| `displayName` | Personal/linkable | Allow với verified self |
| `accountStatus` | Internal personal/account | Allow với verified self |
| `email` | CONFIDENTIAL contact | Omit nếu purpose không cần |
| `guardianPhone` | CONFIDENTIAL contact | Deny |
| `assessmentResult` | CONFIDENTIAL academic | Deny trong summary |
| `verificationDocumentRef` | RESTRICTED identity | Deny |
| `role` | Security-critical attribute | Deny update |

### 27.3. Sửa API contract

```json
{
  "displayName": "Example Learner",
  "accountStatus": "ACTIVE",
  "emailNotificationsEnabled": true
}
```

Backend phải query projection từ authorized subject và return typed DTO. Nếu user A gọi ID của B, response phải deny/not found theo policy, không chỉ trả ba fields của B.

### 27.4. Sửa mutation

`PATCH /me/preferences` chỉ nhận `displayName` và `emailNotificationsEnabled`. Unknown/security fields bị reject, mapping thủ công và kiểm verified actor/account state. Không bind trực tiếp request body vào JPA entity.

### 27.5. Tầng DB/ORM

Thêm scoped DB grants/RLS khi phù hợp, test generated SQL chỉ select required columns, error/log path không dump entity, caches keyed theo identity/policy. Không dùng `@JsonIgnore` làm lớp bảo vệ duy nhất.

### 27.6. Kiểm thử

```text
Given verified learner A:
  GET A summary -> allowed fields only
  GET B summary -> denied, no B values
  PATCH A preference -> only approved fields change
  PATCH role=ADMIN -> rejected
  Error path -> no raw PII in response/logs
  Serializer/schema updated -> additional sensitive fields blocked
```

### 27.7. Điều tra nếu đã phát hành v1

Xác định versions, endpoints, raw fields, callers, logs/cache/CDN, external client copies và retention. Một response schema có lỗi không tự chứng minh mọi client đã gọi, nhưng cần đánh giá logs và known gaps. Không kết luận “không lộ” chỉ vì UI không hiển thị.

### 27.8. Bài học

**API projection phải enforced trước serialization và kết hợp object/property authorization.** UI masking không đủ, và request projection cũng cần chống mass assignment.

## 28. Case study B: Kafka `LearnerUpdated` đưa toàn bộ hồ sơ cho nhiều consumer

### 28.1. Bối cảnh

Một Spring Boot service publish `LearnerUpdated` bằng cách serialize JPA entity sau mỗi update. Topic được notification worker, reporting worker, search indexer và monitoring job subscribe. Payload gồm `email`, `birthDate`, `guardianPhone`, `supportNotes`, `riskScore`. Topic có retention dài; DLQ copy raw events.

### 28.2. Luồng sai

```mermaid
flowchart LR
    DB[("Full learner entity")]
    EV["Generic LearnerUpdated full snapshot"]
    TOP[("Shared event topic")]
    N["Notification worker"]
    BI["Analytics worker"]
    IDX["Search indexer"]
    DLQ[("DLQ raw payload")]
    DB --> EV --> TOP
    TOP --> N
    TOP --> BI
    TOP --> IDX
    TOP --> DLQ
```

Mỗi subscriber đọc toàn event trước khi bỏ fields; đây là bản sao dữ liệu không cần. Broker keys/headers cũng có thể chứa email.

### 28.3. Phân tích consumer needs

| Consumer | Needs | Không cần |
| --- | --- | --- |
| Notification | recipientRef, approved template/status | Birth date, grades, support notes |
| Reporting | Cohort/category/count data | Email, phone, per-person risk |
| Search index | Approved searchable fields, tenant scope | Auth secrets, identity docs |
| Monitoring | Event type/version, processing outcome, safe refs | Full message body |

### 28.4. Thiết kế lại

- Domain events theo nghiệp vụ, không full row snapshots.
- `LearnerStatusChangedV2` minimal payload.
- `NotificationRequestedV2` có scoped recipient lookup.
- Approved cohort aggregation contract riêng.
- Restricted internal CDC nếu đồng bộ DB cần raw rows; broker ACL/retention riêng.
- Outbox cùng DB transaction và idempotent consumers.
- Header/key allowlist; no email as Kafka key.
- DLQ/quarantine có classification/retention tương ứng.

### 28.5. Compat migration

Một consumer cũ có thể cần trường `email`. Thay vì tiếp tục full event mãi, chuyển consumer sang approved contact API hoặc purpose-specific notification flow; có migration plan, dual-read/emit nếu thực sự cần với **thời hạn và scope rõ**. Không phát thêm PII cho all subscribers chỉ vì backward compatibility.

### 28.6. Synthetic test

```text
Given source entity has:
  email, guardianPhone, scores, notes, learnerRef, status

When:
  status transition commits and outbox publishes

Then:
  broker event contains exact approved schema
  broker key/headers contain no email/tokens
  subscriber not entitled to contact gets no raw contact
  DLQ diagnostics contain no raw values
  duplicate delivery does not duplicate downstream effects
  retained legacy history is protected/migrated by policy
```

### 28.7. Incident scope nếu topic cũ đã có PII

Phân biệt topic log segments, DLQs, mirror clusters, consumer stores, BI exports, Kafka Connect sinks, monitoring capture và backups; có thể không thu hồi offline copies. Review access logs/evidence, credential rotation khi cần, retention/hold obligations và vendor contracts. Không xóa audit evidence bừa nếu có preservation duty.

### 28.8. Bài học

**Publisher-side event projection giảm số bản sao ngay từ nguồn**, nhưng cần consumer authorization, historical topic/metadata review và lifecycle. “Consumer bỏ field” không giải quyết raw payload đã lưu trong broker.

## 29. Case study C: webhook đối tác và GraphQL field selection

### 29.1. Bối cảnh

Đối tác đào tạo muốn nhận thông báo khi học viên hoàn thành khóa. Developer tạo `CourseCompletedWebhook` với `learnerId`, `email`, `score`, `completionDate`, `certificateSignedUrl` và thêm tùy chọn GraphQL query để partner chọn fields động. Mục đích thực tế của đối tác chỉ cần số người hoàn thành theo kỳ và một reference chứng nhận được phép xác minh.

### 29.2. Ba rủi ro

1. Webhook chứa email/score per learner vượt purpose.
2. Signed URL là capability có thể mở tài liệu, lưu trong logs/retries.
3. GraphQL selection field `score`/`email` được thêm vì parser hỗ trợ, nhưng recipient không có resource/property authorization.

### 29.3. Thiết kế lại contract

```json
{
  "eventId": "EVT-SYNTH-COMP-041",
  "eventType": "ApprovedCohortCompletionPublished",
  "schemaVersion": "2.0",
  "partnerScopeRef": "PARTNER-SYNTH-07",
  "quarter": "2026-Q4",
  "courseGroup": "BACKEND",
  "approvedReportRef": "COHORT-REPORT-v3"
}
```

Nếu business purpose chỉ cần aggregate, không gửi per-person notification. ReportRef trỏ tới authenticated, approved data product; không là anonymous signed raw file link. Cohort counts/report content vẫn cần small-group/differencing review.

### 29.4. Khi phải xác minh chứng chỉ từng người

Một flow khác có thể đòi verify một certificate do chính learner đồng ý/được phép chia sẻ. Thiết kế endpoint chuyên biệt với verified certificateRef, scoped proof, audit, expiry và no raw grades/support info. Không lấy `CourseCompletedWebhook` làm general-purpose personal profile export.

### 29.5. GraphQL

Partner GraphQL schema chỉ expose approved aggregate types; server kiểm partner scope, purpose, query complexity, filters/grouping, cross-release disclosure. Không để `fields=score,email` của partner được map thẳng lên internal learner entity.

### 29.6. Webhook retries/signature

Webhook cần authentication/signature verification, replay prevention và retries/idempotency theo thiết kế. **Chữ ký xác thực nguồn/tính toàn vẹn không làm dữ liệu ít nhạy hơn**: log full signed body hoặc URL có thể vẫn lộ PII. Dùng payload tối thiểu trước khi ký/gửi, restrict delivery logs và receiver retention.

### 29.7. Kiểm thử

```text
Partner receives:
  approved reportRef, quarter, courseGroup, safe metadata

Partner must not receive:
  learner email, raw score, support notes, signed raw file URL

GraphQL:
  disallowed field selection -> authorization error
  approved aggregate query -> expected output
  tiny cohort overlap -> disclosure control triggered
```

### 29.8. Bài học

**API/GraphQL và webhooks cần purpose-specific projections riêng**, kể cả khi cùng đọc source table. Signed transfer, authentication và contract parse compatibility không thay minimization/authorization.

## 30. Ma trận kiểm thử chấp nhận Field projection

### 30.1. HTTP REST và object/field authorization

| Test | Tình huống | Kỳ vọng |
| --- | --- | --- |
| Basic DTO | Learner A xem summary A | Chỉ approved fields |
| Other subject | Learner A gọi B | Deny/approved not-found behavior |
| Other tenant | Tenant A gọi record B | Không có B values |
| Instructor assignment | Instructor của C-07 xem grades C-09 | Deny |
| Support purpose | Support có case hợp lệ | Masked/approved fields only |
| Caller fields | `fields=email,status` | Email denied nếu không quyền |
| Request mass assignment | POST/PATCH `role=ADMIN` | Reject; role unchanged |
| Unknown input | `verificationStatus=APPROVED` | Reject/controlled contract handling |
| JSON additional properties | Serializer thêm raw field | Schema test fail |
| Nested field | `preferences.contact.email` | Nested allowlist applies |
| Array field | Collection of learner refs | Object-level authz for each |
| Null/absent | PATCH semantics | Không reset security fields |
| API errors | SQL/exceptions chứa email | Safe error body |
| Query filter | Filter theo private risk | Authorization/restriction |
| Sort/count side channel | Private score filter | Inference risk reviewed |
| Caching | Response A reused for B | Tenant/auth-scoped cache |
| Content negotiation | JSON/CSV/XML | Same approved field contract |
| OpenAPI | Declared schema vs bytes | Runtime matches reviewed spec |
| Entity serialization | New JPA property | Not auto-exposed |
| Legacy endpoint | /v1 still active | Explicit migration/containment |

### 30.2. Source projection và Spring Boot

| Test | Input | Kỳ vọng |
| --- | --- | --- |
| JPA query | DTO fields status/name | SQL no unnecessary select columns when supported |
| Lazy relation | Mapper accesses contact | Detect overfetch |
| Direct JDBC path | Bypasses service projection | DB permission/contract still applies |
| Native SQL | Uses wildcard | Guardrails/review |
| Query bind logs | Email parameter synthetic | No raw value in logs |
| Verified actor | Client sends X-Actor | Ignore spoofed header |
| Verified tenant | Request param changes | Scope from trusted identity |
| Data contract version | Approved v2, response v3 | Recheck/block |
| Unknown classification | New field | REVIEW_REQUIRED |
| Model-derived field | Risk score output | Classify/authorize |
| Scoped cache | Shared Redis | Correct keys/TTL |
| Debug toString | Raw DTO in exception | No PII spill |

### 30.3. GraphQL/gRPC

| Test | Tình huống | Kỳ vọng |
| --- | --- | --- |
| GraphQL sensitive field | `guardianPhone` selected | Field authorization deny |
| GraphQL aliases | `p:guardianPhone` | Cannot bypass by alias |
| Nested resolver | Contact via course/learner | Same permission |
| Fragments | Sensitive field in fragment | Same permission |
| Batch queries | Many learner refs | Resource scope per item |
| DataLoader | Shared/tenant key | No cross-tenant reuse |
| Query depth | Deep traversal | Controlled budget |
| Introspection disabled | Field still callable | Server enforces authz |
| Mutation | Role in input | Request allowlist blocks |
| gRPC FieldMask | Sensitive path | Deny/reject field |
| Protobuf unknown | Unknown fields forward | Test runtime; no blind re-export |
| Protobuf evolution | Add phone field | New privacy review |
| Streaming | Permission revoked mid-stream | Defined revalidation/cancel policy |
| gRPC metadata | Authorization/token | No raw diagnostic logging |

### 30.4. Broker/event/contracts

| Test | Tình huống | Kỳ vọng |
| --- | --- | --- |
| Domain event | Status changes | Minimal approved payload |
| Full entity serializer | New sensitive property | Fail producer contract test |
| Event key | Email routing key | Reject |
| Event headers | Token/signed URL | Reject |
| Historical topic | Legacy PII events | ACL/retention/replay review |
| New consumer | Purpose not approved | Deny subscription/route |
| Missing tenant | Required scope absent | Quarantine/deny |
| Schema version | Old/new readers | Compatible or controlled migration |
| Optional sensitive field | Added to v2 | Privacy review, not just parser pass |
| Outbox atomicity | DB update rollback | No false committed event |
| Outbox publisher crash | Publish ack before mark | Idempotent replay |
| Duplicate delivery | Same eventId twice | No duplicate business side effect |
| Event ordering | B before A | Causal/version check |
| Consumer enrichment | Calls full profile | Scoped field API enforced |
| DLQ | Reject schema with PII | Protected quarantine/no raw logs |
| CDC before/after | Email unchanged but copied | Filtering/segregation |
| CDC snapshot | New field appears | Drift catch |
| Compaction | Delete/tombstone | Test lifecycle/retention assumptions |
| Vendor webhook | Unauthorized field | Block egress |
| Signature | Tampered webhook | Verify while minimizing payload |

### 30.5. Privacy and lifecycle

| Test | Tình huống | Kỳ vọng |
| --- | --- | --- |
| Hashed email | Stable digest | Linkability review, not PUBLIC |
| Masked email | Initial/domain remains | Restricted by audience |
| Aggregated count | Cohort of one | Disclosure review |
| Repeat filters | Differencing | Query/release controls |
| Free text | Synthetic PII in notes | Omit/redact/review |
| Nested JSON | Unknown key added | No auto exposure |
| Attachment | Identity document ref | No unauthorized link |
| Signed URL | Contains bearer query | Not emitted/logged |
| Prompt/context | RAG uses raw notes | Permission boundary enforced |
| Telemetry | Raw event in span | Fail |
| Test fixtures | Production clone | Not automatically safe |
| Deletion | Raw source deleted | Downstream reconciliation |
| Restore/replay | Deleted record reappears | Tombstone/deletion replay |
| Vendor copy | Recipient retains file | Contract/disposition + documented limitations |
| Security incident | Raw PII in broker | Scope/logs/copies remediation |

### 30.6. Positive tests

Security không chỉ là chặn:

- Learner A thấy đúng summary của mình.
- Instructor được phân công xem đúng điểm cần chấm.
- Notification worker gửi thông báo đúng người mà không cần profile snapshot.
- Partner tải báo cáo aggregate được duyệt đúng phiên bản.
- Message consumer xử lý retries hợp lệ mà không nhân đôi effects.
- Privacy/retention updates không xóa nhầm dữ liệu bắt buộc giữ.
- Consumer cũ được migrate có kiểm soát, không làm mất business semantics.

### 30.7. Synthetic fixtures

```yaml
field_projection_acceptance_fixture:
  environment: synthetic-integration
  tenant_refs: [SYNTH-TENANT-A, SYNTH-TENANT-B]
  subjects: [SYNTH-LEARNER-01, SYNTH-LEARNER-02]
  approved_fields:
    - displayName
    - accountStatus
  seeded_forbidden_fields:
    - email
    - guardianPhone
    - assessmentResults
    - credentialMaterial
    - nestedContact.email
  checks:
    - object_and_property_authz
    - response_schema_allowlist
    - request_mass_assignment_rejected
    - event_body_key_headers_minimized
    - dlq_does_not_log_raw_values
    - outbox_retries_idempotent
    - schema_drift_detected
    - cross_tenant_access_denied
    - deletion_replay_reconciled
```

Chỉ dùng fake emails/IDs/secrets ở test data; không copy production PII để CI “dễ giống thật”.

### 30.8. Evidence tối thiểu

Một test `GET summary` trả JSON đúng không chứng minh route GraphQL/CSV/legacy v1 cũng an toàn. Kèm test scope, endpoint/event version, actor/tenant role, actual serializer, code/deploy version, negative and positive results, coverage gaps; không claim 100% complete chỉ từ unit tests.

## 31. Metrics và vận hành Field projection

### 31.1. Những chỉ số cần theo dõi

| Metric | Hỗ trợ quyết định | Giới hạn |
| --- | --- | --- |
| `projection_contract_coverage` | Bao nhiêu endpoints/events có approved contract | Unknown routes có thể chưa inventory |
| `unapproved_output_field_findings` | Field thừa trong payload | Detector không thấy mọi dữ liệu |
| `unknown_schema_paths_count` | Drift trong nested JSON | Không chứng minh confirmed leak |
| `mass_assignment_rejections` | Attempts gửi forbidden fields | Có thể là client bug |
| `property_authz_denials` | Field-level access rejected | Denial không đồng nghĩa attack |
| `cross_tenant_test_failures` | Tenant boundary violation | Scope chỉ tests đã chạy |
| `broker_topic_audience_drift` | New subscribers/topics | Không chứng minh payload đã đọc |
| `legacy_event_version_count` | Older schemas còn retained | Không tự là breach |
| `raw_dlq_payload_findings` | DLQ có dữ liệu thừa | Cần scan coverage |
| `outbox_pending_lag` | Event delivery delay | Không chứng minh consumer applied |
| `release_version_mismatch` | Artifact khác approval | Cần runtime/block kiểm chứng |
| `retention_overdue_copies` | Copy quá hạn | Không chứng minh physical deletion |

### 31.2. Coverage denominator

Đừng công bố “100% API projected” khi chỉ inventory REST controllers và bỏ GraphQL, gRPC, webhooks, batch CSV, server-sent events, legacy APIs hoặc message topics. Ghi:

```text
known REST endpoints: 42
known gRPC methods: 10
known GraphQL fields: 73
known broker event types: 18
known webhooks: 6
unscanned legacy routes: 3
coverage: PARTIAL — not system-wide
```

Các con số giả lập. Khi source không quan sát được, báo UNKNOWN_COVERAGE, không tính như không có issue.

### 31.3. Detect field drift

Kết hợp:

- OpenAPI/GraphQL/Proto/JSON Schema diff.
- JPA/entity/DTO diff và serialization tests.
- Event schema registry changes và topic consumer ACL reviews.
- Catalog/lineage classifications.
- Runtime synthetic canaries + outbound payload contract validation.
- Old versions/legacy route inventory.

### 31.4. CI release gates

Một PR thêm field vào `LearnerSummaryResponse` cần báo:

1. Field category/classification.
2. Business purpose/consumer necessity.
3. Object/property authorization.
4. Schema version/breaking change impact.
5. PII disclosure/retention implications.
6. Tests including wire serialization and errors.
7. Audience approval/re-review.

### 31.5. Monitoring broker audience

Kiểm topic ACL changes, new consumer groups, schema compatibility, DLQ access, replication/mirror configs và retention changes. Không xem internal Kafka là một trust boundary tự an toàn.

### 31.6. Rate/response anomaly

Một actor liên tục nhận deny do requesting `guardianPhone` cần triage; có thể do API client cũ hoặc probing. Không lập tức kết luận actor độc hại; dùng context, evidence và policy response phù hợp.

### 31.7. Failure semantics

Khi policy/catalog unavailable, high-risk partner export nên deny/defer hoặc chỉ phục vụ approved immutable artifact còn hiệu lực; không fail open sang full entity. Với low-risk service availability cần thiết kế degraded mode có giới hạn, timeout/owner và audit coverage.

### 31.8. Reporting đúng mức

```yaml
projection_control_review:
  review_ref: PROJ-TEST-2026-017
  service_ref: learning-platform-api
  covered_versions: [rest-v2, learner-status-event-v2]
  unobserved_versions: [legacy-webhook-v1]
  confirmed_findings:
    - old_rest_entity_serializer_exposes_extra_fields
  remediations_verified:
    - new_rest_dto_contract
    - event_body_and_headers_allowlist
  state: PARTIAL_REVIEW
  next_owner_ref: security-data-steward
```

Không đổi `PARTIAL_REVIEW` thành `PASS` nếu legacy webhook chưa được xem. Report chứa safe refs, không copy raw affected learner payload.

## 32. Incident response khi projection bị lỗi

### 32.1. Một số tín hiệu

- HTTP response trả raw email/phone ngoài approved fields.
- GraphQL resolver cho query nested contact của tenant khác.
- PATCH request làm đổi internal role/verification flag.
- Kafka producer serialize full entity hoặc raw notes.
- DLQ giữ full events có secrets, accessible rộng.
- CDC resnapshot chuyển cột mới vào partner pipeline.
- Signed document URL xuất hiện trong webhook, message key hoặc trace.
- Một serializer upgrade thêm field chưa được data owner review.
- Cache/CDN trả response của actor khác.
- Restore/replay tái tạo dữ liệu đã xóa.

Một finding là nguy cơ hoặc confirmed control failure, chưa tự chứng minh dữ liệu đã bị actor ngoài đọc. Cần xác định exposure, access logs/coverage và recipient copies.

### 32.2. Quy trình ứng phó

```mermaid
flowchart TD
    D["Detect unauthorized field disclosure"]
    S["Scope endpoints/events, versions, tenants, actors"]
    C["Contain active route/topic/export"]
    E["Preserve minimal protected evidence"]
    L["Trace lineage: source, caches, DLQ, consumers, recipients"]
    R["Repair projection, authz, serializer, schema policy"]
    T["Negative/positive tests and actual-output verification"]
    V["Evaluate past exposure, retention, rights/obligations"]
    P["Postmortem, drift controls and monitoring"]
    D --> S --> C --> E --> L --> R --> T --> V --> P
```

Containment và evidence preservation có thể diễn ra đồng thời. Nếu signed URL/token đã lộ và còn hiệu lực, revoke/rotate theo policy; không ghi lại secret đó vào incident report rộng.

### 32.3. Endpoint exposure

Đối với `GET /learners/{id}`:

1. Xác định routes/HTTP methods, versions, content types.
2. Lấy bản deployed serializer/DTO schema.
3. Xác định fields không được phép và authorized audiences.
4. Kiểm tra access logs **trong phạm vi coverage**, cache/CDN/exports.
5. Đánh giá liệu logs có chứa request/response raw values.
6. Roll out safe projection/authorization và verify.
7. Xử lý copies/notifications theo security/privacy policy.

Không trích xuất tất cả learner profiles sang file Excel để điều tra nếu chỉ cần metadata và protected case queries.

### 32.4. Broker/topic exposure

Rà soát topic ACL, consumer groups, historical offsets, DLQ, mirror/replication, Connect sinks, schema versions, broker keys/headers và retained copies. Đừng xem producer hotfix là đủ nếu legacy events tồn tại lâu hoặc đã được replay.

### 32.5. Decision vs effect

Một event `PROJECTION_POLICY_DENIED` có thể cho biết policy đã chặn request; không tự chứng minh mọi alternate paths bị chặn. Một event `BROKER_PUBLISHED` không chứng minh mọi consumers đã nhận hoặc đọc. Báo phát hiện theo semantics và known gaps.

### 32.6. Unknown evidence

Nếu gateway logs bị sampling hoặc topic retention đã hết, phần lịch sử không thể kiểm chứng phải được đánh dấu `UNKNOWN_COVERAGE`. Không tuyên bố “không ai tải” chỉ vì không thấy log trong khoảng thiếu.

### 32.7. Phát hiện secondary exposure

Một raw field có thể ở:

- APM/tracing span.
- Browser/mobile cache.
- API gateway/reverse proxy logs.
- Message DLQ, event replay file.
- BI export, CSV attachment.
- Dev/test copy và CI artifacts.
- Provider/vendor logs.

Mỗi bản có owner, quyền, retention và bằng chứng xử lý khác nhau. Một nút “delete event” ở app không xóa tất cả.

### 32.8. Postmortem

Kết quả cần cải thiện:

- Versioned field contracts.
- Explicit DTO/event mapper.
- DB/source projection.
- Policy-aware object/field authz.
- Serializer/body/header/key validation.
- CI schema diff, synthetic canaries.
- Topic audience and retention review.
- Incident/restore/delete lineage.

Không dùng “đã thêm `@JsonIgnore`” làm bằng chứng fix đầy đủ nếu GraphQL, CSV, Kafka hoặc cached old responses vẫn còn.

## 33. Những sai lầm và anti-pattern thường gặp

| Nhầm lẫn | Vì sao sai | Giải pháp |
| --- | --- | --- |
| “UI không hiển thị nghĩa không gửi.” | Network response có thể còn raw fields | Backend DTO/output projection |
| “Serialize JPA entity cho nhanh.” | New fields/lazy relations có thể lộ | Purpose-specific DTOs |
| “@JsonIgnore bảo vệ toàn hệ thống.” | Chỉ một serialization context | DB/API/broker tests + authz |
| “Chỉ cần authentication.” | Object/property/tenant permissions khác | Verified resource and field authz |
| “User được xem record nên xem mọi field.” | Field sensitivity/purpose khác | Property-level decision |
| “Client tự chỉ định role=ADMIN là hợp lệ nếu JSON parse.” | Mass assignment | Input DTO and transition authz |
| “FieldMask là quyền.” | Client controls selection | Server approved paths |
| “GraphQL selection set là authorization.” | Caller tự chọn fields | Resolver-level authz |
| “Đổi GraphQL alias sẽ bảo vệ field.” | Alias không đổi underlying field | Identity-based field policy |
| “Ẩn introspection đủ bảo mật.” | Resolver vẫn có thể gọi | Field/resource enforcement |
| “Protobuf binary nên private.” | Codec không encryption/access control | Classification + mTLS/IAM |
| “Unknown protobuf field chắc chắn bị drop.” | Runtime forward semantics khác | Test actual parsing/re-serialization |
| “Thêm optional field không breaking.” | Có thể privacy-breaking | Audience/field security review |
| “SELECT * chỉ ảnh hưởng performance.” | Đọc/copy fields không cần | Explicit projections |
| “DTO chỉ 3 fields nên DB không đọc PII.” | ORM eager load/join/logs | Test generated SQL |
| “COUNT(*) nghĩa là trả mọi columns.” | Đếm rows, khác wildcard SELECT | Hiểu SQL semantics |
| “Row-level permission tự che phone.” | RLS lọc rows, không fields | Column/DTO restrictions |
| “Một opaque ID là anonymous.” | ID linkable và có mapping | Purpose/classification controls |
| “Hash email có thể public.” | Dictionary/cross-release joins | Pseudonym risk review |
| “Mask email = không còn personal data.” | Còn domain/initial/context | Risk and audience assessment |
| “Aggregate luôn safe.” | Small cells/differencing | Disclosure controls |
| “Source event gửi full entity để tiết kiệm call.” | Broker/consumers nhận PII thừa | Minimal domain events |
| “Consumer drop field là đã bảo vệ.” | Payload tới broker/consumer rồi | Publisher projection first |
| “Kafka key/headers không phải payload.” | Metadata cũng lộ PII | Header/key allowlist |
| “Topic nội bộ ai cũng xem được.” | Consumer groups/replicas/vendors | Least privilege/topic segmentation |
| “Schema registry compatible = privacy safe.” | Wire vs privacy compatibility khác | Separate privacy review |
| “Broker ack là notification đã tới learner.” | Ack chỉ ở broker | Separate delivery outcomes |
| “Outbox tự đảm bảo exactly-once mọi nơi.” | Retries/consumer failures | Idempotent effects/reconciliation |
| “Đã xóa message mới thì topic cũ sạch.” | Retained history/DLQ/mirrors | Lifecycle inventory and disposition |
| “Để full payload ở DLQ giúp debug.” | Tạo bản sao dữ liệu nhạy | Restricted quarantine/minimal errors |
| “Log toàn event là audit đầy đủ.” | Secrets/PII trong telemetry | Safe references, reason codes |
| “Tracing baggage có thể chứa email.” | Propagates across services | Opaque correlation refs |
| “Rate limit ngăn mọi differencing.” | Query combinations vẫn suy thông tin | Disclosure policy/budget where applicable |
| “Signed URL chỉ là metadata.” | Có thể là bearer capability | Treat as secret-like access path |
| “Tên topic chứa email không quan trọng.” | Broker metadata/monitoring readable | Non-PII routing labels |
| “Không có event nghĩa không xảy ra.” | Coverage/sampling/outage | Unknown state + reconciliation |
| “Một serializer test JSON đủ cho API.” | XML/CSV/gRPC/webhooks khác | Multi-representation tests |
| “Approved v2 áp cho mọi v3.” | Field/schema drift | Version-bound approval |
| “Retention xong vì DB row đã xóa.” | Outbox/topics/backups/replay | Per-target deletion verification |
| “Staging synthetic vì đặt tên fake.” | Có thể copy production values | Independently generated fixtures |
| “Full recipient data cần để gửi một email.” | Can use scoped late lookup | Purpose-bound enrichment |
| “Feature vector không có tên nên public.” | Embeddings/risk predictions linkable | Derived data classification |
| “Security reviewer approved nghĩa app đã enforce.” | Policy doc không bằng runtime | Actual-output/permission tests |
| “100% coverage vì controllers đã scan.” | GraphQL/broker/legacy còn | Inventory all egress surfaces |

## 34. Câu hỏi thường gặp

**Q1. Field projection là gì?** Là lựa chọn và kiểm soát fields cho một mục đích/actor/audience nhất định ở các ranh giới đọc, xử lý, API và messaging. Nó cần classification, authorization và output verification.

**Q2. Field projection có giống masking?** Không. Projection loại field không cần; masking biến đổi giá trị nhưng vẫn gửi một phần thông tin. Khi purpose không cần, omit field thường tốt hơn mask.

**Q3. Có phải chỉ dùng SELECT cụ thể là xong?** Không. SQL giảm source columns nhưng cần row/property authorization, output DTO, serialization, logs, caches và các API paths khác.

**Q4. @JsonIgnore có đủ bảo vệ entity không?** Không. Nó phụ thuộc serializer/path và không ngăn DB read, logging, GraphQL, CSV hoặc broker routes. Dùng typed DTO/contract và tests.

**Q5. REST client có thể chọn fields động?** Có thể nếu server có allowlist/permissions theo field/resource/purpose. Không xây SQL identifiers hoặc property access trực tiếp từ arbitrary input.

**Q6. Field selection có thay authentication/authorization không?** Không. Một response ít fields của người khác vẫn vi phạm object access; actor cần đúng resource/tenant/field rights.

**Q7. API request có cần projection?** Có. Tránh nhận cả entity/unknown properties, chống mass assignment các fields role/tenant/verified/hold.

**Q8. Unknown JSON fields nên làm gì?** Theo contract: reject hoặc safe handling, đặc biệt ở high-risk data. Không silently bind lên internal entity hoặc tự xuất lại.

**Q9. GraphQL selection set có làm data safe?** Không. Caller tự chọn; mỗi field/resolver và object vẫn cần authz, kể cả fragments/aliases/nested queries.

**Q10. GraphQL introspection disabled có thay authz không?** Không. Ẩn schema không chặn resolver chưa được bảo vệ.

**Q11. Protobuf FieldMask có là quyền truy cập?** Không. Nó chỉ mô tả fields requested/updated; server phải whitelist và check property authorization.

**Q12. Protobuf unknown fields có biến mất?** Tùy runtime/parse/re-serialization, không được giả định. Test actual forwarding và schema evolution behavior.

**Q13. Một field optional trong event có thể privacy-breaking?** Có. Parser cũ có thể không lỗi, nhưng subscribers mới/cũ có thể nhận field nhạy chưa được phê duyệt.

**Q14. Tại sao publisher nên project payload trước broker?** Vì broker, retries, DLQ, mirrors và mọi subscriber có thể lưu toàn message; consumer drop field sau đó quá muộn.

**Q15. Domain event khác CDC?** Domain event phản ánh nghiệp vụ với fields có chủ đích; CDC phản ánh thay đổi DB và có thể chứa raw before/after rows/metadata. CDC cần restricted channel và field review.

**Q16. Có thể dùng whole entity làm Kafka event?** Có thể trong closed, controlled specific context nhưng mặc định gây coupling và overexposure. Với personal data/integration audiences, purpose-specific minimal contracts an toàn và dễ review hơn.

**Q17. Message key có phải dữ liệu nhạy?** Có thể. Email/ID trong key có thể lộ ở logs, compaction, routing và downstream; keys cần classification.

**Q18. Message headers có thể chứa access token không?** Tránh đưa bearer/refresh tokens, signed URLs và raw PII vào event metadata; hạn/kiểm secrets across middleware.

**Q19. Nếu consumer cần email để gửi thông báo?** Có thể dùng purpose-specific contact event hoặc scoped recipient lookup tại notification boundary, không gửi email tới mọi subscriber.

**Q20. Outbox có làm event đảm bảo exactly-once?** Không tự động. Nó giúp giảm mất event giữa DB commit và publish khi cùng transaction; publisher có thể retry, consumer phải idempotent.

**Q21. Broker ack có là delivery confirmation?** Không. Ack cho một stage, khác consumer commit, email provider accepted hoặc người nhận đã đọc.

**Q22. DLQ có thể chứa PII?** Có, nếu raw rejected message được giữ. Cần ACL, retention, encrypted/quarantine và safe diagnostic metadata.

**Q23. Vì sao không log toàn payload khi lỗi?** Sẽ tạo bản sao PII/secret trong logs/observability/tickets với quyền/retention khác. Dùng reasonCodes và protected evidence refs.

**Q24. Projection có làm hashed learner ID anonymous?** Không. Stable digest vẫn linkable, có thể bị dò hoặc map với nguồn khác; cần privacy risk review.

**Q25. Aggregate count có thể tiết lộ cá nhân không?** Có, khi nhóm nhỏ, filter overlap và release differencing. Cần disclosure controls theo purpose/audience.

**Q26. Có thể output field được phép nhưng filter theo field bị cấm không?** Filter/sort/aggregates có thể suy thông tin qua count/latency; phải quản field dùng trong predicates, không chỉ SELECT result.

**Q27. Sao projection ít fields mà JPA vẫn đọc nhiều?** ORM eager relations, entity hydration hoặc joins; cần check generated SQL và source-level least privilege.

**Q28. RLS có thay field projection không?** Không. RLS quyết định rows; field projection/column grants/DTO kiểm soát thuộc tính.

**Q29. API response cache cần lưu ý gì?** Identity/tenant/resource/policy scope ở key và TTL, private cache headers, invalidation/revocation. Cache sai có thể trả response người khác.

**Q30. Signed file URL có là field bình thường?** Không. Có thể là bearer capability mở document; chỉ cấp có authority, scope, TTL, không ghi nguyên URL vào logs/events.

**Q31. Xóa field khỏi schema v3 có xóa dữ liệu trong v1 không?** Không. Retained topics/DLQs/backups/legacy clients vẫn có history; cần lifecycle và migration.

**Q32. Khi deletion event đã được gửi có coi đã xóa?** Không. Phải theo execution, per-target ack, postcondition verification và remaining copies/holds.

**Q33. GraphQL error có thể lộ data không?** Có, nếu exception/extensions echo raw values hoặc nested resolver payload; error contract cũng cần minimization.

**Q34. Multi-tenant Kafka shared topic có cách ly tenant?** Không tự động. Consumer có topic read thường có thể thấy nhiều tenants; cần ACL/segmentation/enforcement phù hợp.

**Q35. Khi added new consumer cần review gì?** Purpose, field necessity, classification, audience/topic ACL, retention, historical event versions và vendor/subprocessor nếu có.

**Q36. Cần metadata audit nào?** Event/API ref, actor/tenant/resource (opaque, scope), action, purpose, contract/policy version, decision/outcome/time, không raw payload.

**Q37. Tại sao cần content/schema version binding?** Để approval v2 không cấp quyền cho artifact/schema v3 có field mới hoặc recipient khác.

**Q38. Nếu schema validator không chạy được?** Không tự coi payload sạch; dùng UNKNOWN/REVIEW_REQUIRED, quarantine hoặc deny/defer egress theo risk, báo coverage.

**Q39. Field projection có giải quyết all privacy risks?** Không. Cần kiểm QI, small group, outputs/models, authz, retention, vendor copies và logging.

**Q40. Khi nào cần review lại?** Khi source fields, schema, audience, purpose, producer/consumer, topic ACL, serialization, model output, retention hoặc threat model thay đổi.

**Q41. Có thể dùng một event chung cho mọi mục đích?** Có thể nhưng dễ over-disclose; đánh giá audience/purpose trước và cân nhắc tách minimal integration events/channels.

**Q42. Tại sao replay gây nguy cơ?** Consumer mới có thể đọc events cũ chứa PII hoặc dựng lại data đã xóa; cần version-aware replay và deletion reconciliation.

**Q43. Field projection có cần ở request headers không?** Có, dưới dạng metadata minimization/allowlist và logging/forwarding policy; không giới hạn ở JSON body.

**Q44. “100% tests pass” chứng minh không có rò?** Chỉ trong các routes/versions/tenants/serializers có test và coverage; unknown legacy paths vẫn cần đánh giá.

**Q45. Điều quan trọng nhất để bắt đầu là gì?** Xác định use case/recipient và required fields, tạo typed DTO/minimal event, kiểm authz và actual outputs, sau đó bảo vệ copies và test mọi entrypoint.

## 35. Bài tập vận dụng

Giả định hệ thống học tập gồm Spring Boot REST/GraphQL/gRPC, PostgreSQL, Kafka, notification worker, data warehouse, BI portal, internal RAG và partner webhook. Nguồn có `learner_profile`, `assessment_result`, `support_ticket`, `learning_completion`, `certificate_artifact`. Chỉ dùng **dữ liệu synthetic và môi trường được cấp quyền** khi thực hành.

### 35.1. Khái niệm và field contracts

1. Phân biệt source SQL projection, DTO projection, serializer projection và consumer projection.
2. Giải thích vì sao frontend ẩn field không giúp giảm bytes HTTP response.
3. So sánh projection, masking, redaction, tokenization và aggregation.
4. Thiết kế role–purpose–field matrix cho learner, instructor, support và partner.
5. Phân loại các trường email, guardian phone, score, auth token và dropout risk.
6. Thiết kế contract `LearnerSelfSummaryV2` không chứa raw contact.
7. Xác định các required dependencies có thể dùng trong restricted compute nhưng không xuất.
8. Đề xuất behavior khi source thêm field chưa phân loại.
9. Phân biệt input allowlist với output field allowlist.
10. Giải thích vì sao field contract cần schema version và review authority.
11. Mô tả trường hợp một field PUBLIC ở một artifact vẫn không nên public ở artifact khác.
12. Viết JSON Schema với `additionalProperties:false` cho một minimal event.
13. Xác định những ngữ nghĩa không thể kiểm bằng JSON Schema alone.
14. Thiết kế field lineage từ DB email đến contact notification boundary.
15. Viết policy pseudo-code evaluate actor/resource/field/purpose/audience.

### 35.2. REST/Spring Boot/SQL

16. Viết DTO response chỉ trả `displayName`, `accountStatus`, `emailNotificationsEnabled`.
17. Viết request DTO `PATCH preferences` không chứa `role`/`tenantRef`.
18. Dùng synthetic JSON để thử mass assignment `role=ADMIN`.
19. Viết query `SELECT` chỉ lấy required columns cho learner summary.
20. So sánh SQL query projection và JPA entity hydration.
21. Dùng Spring Data projection/constructor expression, kiểm generated SQL.
22. Thiết kế server lấy verified tenant/actor, không tin query parameter.
23. Test learner A không đọc learner B dù API chỉ trả hai fields.
24. Test giảng viên C-07 không đọc grades của khóa C-09.
25. Giải thích vì sao `COUNT(DISTINCT learner_ref)` có thể cần ID trong restricted compute.
26. Kiểm thử output CSV/JSON/XML không tự thêm cột mới từ serializer.
27. Test API error/exception không echo email hoặc signed URL.
28. Thiết kế filter/sort allowlist tránh suy private score.
29. Thiết kế cache key bao gồm tenant/resource/authorization scope.
30. Mô tả khi nào cần re-authorize một streaming response.

### 35.3. GraphQL và gRPC

31. Thiết kế GraphQL schema có learner-self view tách internal profile.
32. Thử query sensitive `guardianPhone` bằng aliases/fragments.
33. Kiểm field-level resolver và object-level access cho nested relations.
34. Tạo synthetic DataLoader cache bug across tenants; viết negative test.
35. Thiết kế complexity/depth controls và nêu vì sao chúng không thay authz.
36. Viết Protobuf `LearnerSummaryRequest/Response` tối thiểu.
37. Dùng client FieldMask yêu cầu `verificationDocumentRef`, test deny.
38. Tìm/giải thích giới hạn của unknown fields khi forward Protobuf messages.
39. Giải thích một additive protobuf field có thể wire-compatible nhưng privacy-breaking.
40. Kiểm gRPC metadata/trailers không lưu raw tokens/PII.

### 35.4. Producer, outbox, broker và consumers

41. Chuyển full `LearnerUpdated` snapshot thành minimal `LearnerStatusChangedV2`.
42. Phân tích consumer needs: notification, search, analytics và audit.
43. Thiết kế event envelope chứa eventId/schemaVersion/purpose/classification safe refs.
44. Giải thích tại sao Kafka message key là surface cần minimization.
45. Thiết kế allowlist cho event headers loại token/signed URLs.
46. Viết outbox table schema chứa JSON event payload minimal.
47. Mô tả commit business state + outbox trong một transaction.
48. Thử crash publisher sau broker ack nhưng trước mark-published; chứng minh idempotency.
49. Thiết kế consumer idempotent effect theo eventId/aggregate version.
50. Phân biệt PUBLISHED, CONSUMED, APPLIED và DELIVERED.
51. Giải thích vì sao một consumer enrichment API không nên trả full profile.
52. Thiết kế topic ACL và audience review cho subscriber mới.
53. Mô tả cách change event schema v1→v2 không phát lại raw email cho all consumers.
54. Thiết kế compatibility testing cho JSON Schema/Avro/Protobuf có privacy review.
55. Thử legacy event unknown fields khi consumer republish outgoing message.

### 35.5. CDC, DLQ và vòng đời

56. Thiết kế CDC output filter tránh before/after full profile.
57. So sánh internal CDC topic và external domain integration event.
58. Giải thích vì sao Debezium-style snapshot cần schema field review riêng.
59. Test source thêm `guardianPhone` nhưng projector không được tự đưa vào partner topic.
60. Thiết kế DLQ với safe error fields và protected quarantine reference.
61. Test serializer exception không in whole raw event.
62. Kiểm APM/trace không mang full request/message payload.
63. Mô tả deletion event không nên chứa dữ liệu người cần xóa.
64. Thiết kế consumer replay không hồi sinh deleted subject sau restore.
65. Lập inventory dữ liệu tại caches, broker logs, DLQ, BI exports, vendors và backups.
66. Phân biệt revoke signed URL với physical deletion ở offline copies.
67. Thiết kế retention cho topic status events khác support-case events.
68. Xây incident response khi full entity đã gửi tới nhiều subscriber.
69. Xây negative test consumer B không nhận tenant A private events.
70. Thiết kế safe event audit ghi contractRef/decision/outcome thay raw payload.

### 35.6. Mini-lab tổng hợp

Một lộ trình:

1. Tạo synthetic tenants A/B và learners A1/B1.
2. Tạo JPA entity đầy đủ gồm fields sensitive giả.
3. Viết `LearnerSelfSummaryResponse` và `UpdatePreferenceRequest` DTO.
4. Viết scoped Spring Data query/projection và authorization checks.
5. Test GET A success, GET B denied, PATCH role rejected.
6. Kiểm actual JSON response và SQL statements bằng test environment.
7. Viết event contract `LearnerStatusChangedV2` với field allowlist.
8. Thực hiện business update + outbox insert trong cùng DB transaction.
9. Giả lập publisher retry hai lần; consumer chỉ áp state transition một lần.
10. Thử include email trong payload/key/headers; event validator phải reject.
11. Mô phỏng DLQ với synthetic invalid event; logs chỉ ghi reason/path/ref.
12. Thêm field mới `guardianPhone` vào entity; regression tests không tự đưa vào REST/event.
13. Giả lập webhook partner yêu cầu grade, score và signed URL; phải deny/re-scope.
14. Mô phỏng xóa learner A; replay old events và verify không tái tạo dữ liệu đã xóa.
15. Viết report test coverage theo routes/event versions/tenants, ghi UNKNOWN nếu chưa kiểm.

### 35.7. Tiêu chí đánh giá

Một bài làm đạt khi **điểm phát hành dữ liệu được định nghĩa theo purpose và audience**, identity/resource/field authorization lấy từ trusted context, source queries/DTOs/events không chứa thừa, headers/keys/errors không lộ secrets, schema evolution và old events được review, outbox/consumer xử lý failure/idempotency đúng, retention/deletion propagated, có negative/positive tests trên actual output, và mọi conclusion giới hạn theo coverage.

## 36. Checklist triển khai Field projection

### A. Purpose, inventory và field classification

- [ ] Đã xác định API/event consumer, purpose, data owner và audience.
- [ ] Đã inventory REST, GraphQL, gRPC, SSE/streaming, webhooks, batch exports.
- [ ] Đã inventory domain events, CDC topics, DLQs, brokers, mirrors và replay stores.
- [ ] Đã gắn nhãn PII_DIRECT, PII_QUASI, academic records, secrets và derived attributes.
- [ ] Đã kiểm fields trong body, URL, query, headers, broker keys và metadata.
- [ ] Đã xem free text, nested JSON/arrays, attachments và reference links.
- [ ] Đã định nghĩa required vs unnecessary fields theo từng purpose.
- [ ] Đã xác định unknown classification fallback và review owner.
- [ ] Đã định nghĩa contracts/version và retention/data lineage.
- [ ] Không tự coi masked/hash/embedding là PUBLIC.

### B. API input, object/property authorization

- [ ] Request DTO không bind nguyên entity hoặc nhận privileged fields.
- [ ] Unknown fields được reject/handled theo approved contract, không mass assign.
- [ ] Authenticated actor/tenant lấy từ verified server context.
- [ ] Object ownership/assignment/tenant check xảy ra trước response.
- [ ] Field/property permission được đánh giá sau object scope.
- [ ] Role, purpose, action, audience và policy version là inputs được tin cậy.
- [ ] Filter/sort/grouping/count metadata không suy private attributes trái quyền.
- [ ] REST error responses không echo raw input/SQL/headers.
- [ ] Cache keys/TTL/headers phân biệt actor/tenant/policy.
- [ ] GraphQL aliases/fragments/nested resolvers có field/resource authorization.
- [ ] gRPC FieldMask chỉ là request intent, không permission.
- [ ] Streaming responses có policy cho authorization changes.

### C. Source query, DTO và serialization

- [ ] SQL/JPA chỉ đọc fields thật sự cần khi phù hợp với business semantics.
- [ ] Source dependencies được giữ trong restricted compute, không auto export.
- [ ] Không trả JPA entity/full domain object trong public/partner API.
- [ ] Explicit typed DTO/constructor/mapper có field allowlist.
- [ ] Actual SQL/joins/ORM fetch behavior được kiểm trên test.
- [ ] Không dựa riêng `@JsonIgnore`/`@JsonView` làm security control.
- [ ] Không tự thêm properties từ arbitrary maps/serializers.
- [ ] JSON/CSV/XML/gRPC output đều đúng approved contract.
- [ ] New field/schema version không được tự phát hành với approval cũ.
- [ ] Error/exception/toString/tracing không chứa raw sensitive values.
- [ ] Attachments/URLs/references có effective resource authorization riêng.

### D. Producer, broker và consumer

- [ ] Publisher dùng minimal domain/integration event, không full row/entity.
- [ ] Event schema ghi type/version/owner/purpose/audience rõ.
- [ ] Payload, message key, headers và routing metadata đều được kiểm field.
- [ ] Topic/consumer ACL theo classification và audience, không “all internal”.
- [ ] Có review subscriber mới, old event history và vendor connectors.
- [ ] CDC before/after image được đánh giá và filtered ở boundary đúng.
- [ ] Outbox payload minimal và same-transaction guarantee được kiểm khi áp dụng.
- [ ] Có idempotency cho retries/at-least-once delivery.
- [ ] Không nhầm broker ack với final business delivery/recipient read.
- [ ] Consumer enrichment chỉ gọi purpose-scoped API, không full profile.
- [ ] DLQ/quarantine được phân loại, hạn quyền và retention.
- [ ] Re-drive/replay không forward legacy fields chưa duyệt.
- [ ] Schema evolution qua Avro/JSON Schema/Proto có privacy compatibility review.

### E. Minimization, retention và deletion

- [ ] Không dùng email/phone/token/signed URL trong logs, baggage, broker key/header.
- [ ] Masking/redaction chỉ khi field thực sự cần; còn lại omit.
- [ ] Token/HMAC/opaque ID vẫn xét linkability.
- [ ] Aggregate được kiểm small cohort và cross-release differences.
- [ ] Free-text/raw documents không đi vào event không cần.
- [ ] Raw DB, caches, outbox, topics, DLQ, warehouses, exports có retention riêng.
- [ ] External recipients có approved purpose, contract và disposition scope.
- [ ] Deletion requests dùng minimal refs không toàn bộ dữ liệu cần xóa.
- [ ] Consumer/restore/replay phối hợp deletion ledger/tombstones.
- [ ] Biết giới hạn revocation với offline copies/backups.
- [ ] Incident evidence có quyền/TTL, không nhân thêm raw PII.

### F. Tests, monitoring và vận hành

- [ ] Unit tests DTO/schema/field allowlist, nested and unknown paths.
- [ ] Integration tests source queries + serialization actual bytes.
- [ ] Negative tests mass assignment và unauthorized object/property access.
- [ ] Negative tests other-tenant API, GraphQL và subscriber data paths.
- [ ] Positive tests legitimate learner/instructor/support/partner flows.
- [ ] Test GraphQL aliases/fragments/nested resolvers và gRPC FieldMask.
- [ ] Test topic key/header, CDC, legacy schema và consumer new subscriptions.
- [ ] Test outbox rollback/publisher crash/idempotent duplicate delivery.
- [ ] Test DLQ/exception/trace logging không giữ full raw payload.
- [ ] Test signed URL/attachment links và response caching.
- [ ] Test schema drift v2→v3, version-bound release approval.
- [ ] Test deletion/retention, replay và backup restore reconciliation.
- [ ] Theo dõi coverage theo tất cả endpoints/events đã inventory, không chỉ REST.
- [ ] Báo UNKNOWN_COVERAGE khi source/runtime không quan sát được.
- [ ] Có incident runbook cho excess exposure qua API/topic/DLQ.
- [ ] Báo cáo cuối nêu **exact route/event version, principal/tenant, conditions và limitations**.

## 37. Ghi nhớ

**Field projection trong API và messaging là quyết định chỉ gửi hoặc xử lý các trường thật sự cần thiết, đã được phép, ở đúng nơi và theo đúng phiên bản hợp đồng dữ liệu.** Nó giảm overcollection/excessive data exposure, nhưng không thay xác thực, row/object/property authorization, data classification, masking khi cần, encryption, retention hay deletion.

Với module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, trình tự thực hành là **kiểm kê fields và ranh giới API/message → phân loại, xác định purpose/audience → thiết kế output/request/event contracts theo version → enforce trusted actor/resource/tenant/field authorization → query projection/typed DTO/producer-side minimal event → kiểm body, nested content, headers/keys, attachments và actual wire bytes → bảo vệ outbox/broker/consumer/DLQ/logs → kiểm schema drift và historical replay → áp retention/deletion/restore trên bản sao → test, audit và re-review khi use case hoặc data flow thay đổi**.

Ba điều nên nhớ:

1. **UI ẩn field không đồng nghĩa HTTP không gửi; consumer bỏ field không đồng nghĩa broker chưa nhận.** Projection phải diễn ra trước khi dữ liệu vượt trust boundary.
2. **Schema compatibility không đồng nghĩa privacy compatibility.** Một field mới có thể không phá parser nhưng phá quyền riêng tư; một output chỉ có ba fields vẫn có thể sai row/tenant.
3. **Minimization phải có bằng chứng thực thi.** Source query, serializer, broker payload, topic metadata, errors, old versions, caches và downstream copies đều cần được kiểm trong phạm vi phù hợp; nơi chưa quan sát được phải ghi UNKNOWN.

**Tài liệu tham khảo định hướng:** OWASP API Security Top 10 (đặc biệt object/property authorization và excessive data exposure), OWASP Authorization/Logging/Data Protection Cheat Sheets; Spring Boot, Spring Security, Spring Data JPA/Jackson; REST/OpenAPI, GraphQL, gRPC/Protocol Buffers, JSON Schema, Apache Kafka/Avro/AMQP, transactional outbox và các database/CDC connectors; NIST Privacy Framework và hướng dẫn data minimization/classification. Các đoạn SQL, Java, JSON, YAML, Proto, GraphQL, Mermaid, synthetic IDs và policies trong bài **chỉ là ví dụ học tập**, không phải code production hoàn chỉnh, bằng chứng tuân thủ hay tư vấn pháp lý. Cần xác minh phiên bản runtime, connector semantics, security boundaries và pháp luật/hợp đồng thực tế trước khi triển khai.
