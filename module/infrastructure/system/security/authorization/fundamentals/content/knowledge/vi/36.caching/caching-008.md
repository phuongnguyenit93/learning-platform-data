# Cache PDP response: Bộ nhớ đệm quyết định của Policy Decision Point

## 1. Bối cảnh và mục tiêu

Trong chương **Caching** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, chủ đề **Cache PDP response** giải thích cách lưu tạm kết quả đánh giá chính sách phân quyền để giảm độ trễ, tải hệ thống và số lần truy vấn, **nhưng không được làm sai quyết định cấp quyền khi chính sách hoặc dữ liệu quyền thay đổi**.

**Policy Decision Point (PDP)** là thành phần đánh giá xem một **chủ thể (subject)** có được thực hiện **hành động (action)** trên **tài nguyên (resource)** trong **ngữ cảnh (context)** cụ thể hay không. **Policy Enforcement Point (PEP)** là nơi bắt buộc thi hành quyết định, thường nằm trong API, service hoặc data access layer. PDP có thể trả PERMIT, DENY, NOT_APPLICABLE, INDETERMINATE cùng nghĩa vụ và phạm vi dữ liệu tùy hợp đồng.

Ví dụ: Alice đăng nhập thành công vào tenant A, có vai trò Analyst và được ACL chia sẻ báo cáo R17. Mỗi khi Alice chạy báo cáo, API hỏi PDP xem Alice được phép xem những phòng ban nào. Nếu một lần đánh giá tốn 15 ms và report endpoint có lưu lượng cao, cache kết quả giúp giảm thời gian phản hồi. Vấn đề: nếu quyền của Alice vừa bị thu hồi, **có được tiếp tục sử dụng PERMIT cũ trong cache?**

Đây là một bài toán **tính đúng, tính mới và mức bảo đảm thu hồi quyền**, chứ không chỉ là lựa chọn Redis hay TTL. Cache không phải bằng chứng quyền vĩnh viễn, không thay thế authorization ở server, và không thể làm quyết định xác thực danh tính trở thành quyết định phân quyền. Với **RBAC**, quyền phụ thuộc role và phiên bản grant; với **ABAC**, quyền còn phụ thuộc thuộc tính chủ thể, tài nguyên và ngữ cảnh; với quyền theo **ACL/đối tượng** và **tenant**, quyết định có thể khác nhau ngay cả khi hai người dùng có cùng role.

Sau bài học, người học có thể:

1. Phân biệt cache PDP response, cache chính sách, cache thuộc tính và cache dữ liệu.
2. Thiết kế cache key theo đúng subject, action, resource, context, tenant, policy và phiên bản dependency.
3. Tính toán thời hạn hiệu lực, TTL, invalidation và mức chấp nhận stale permission.
4. Xử lý PERMIT/DENY/NOT_APPLICABLE/INDETERMINATE, scope và obligations đúng cách.
5. Triển khai cache tại PEP với fail closed, không lộ dữ liệu chéo tenant.
6. Thiết kế kiểm thử revocation, cache poisoning, concurrency, multi-region và TOCTOU.

## 2. Chính xác thứ gì được cache?

Không phải tất cả thứ có tên authorization cache đều giống nhau:

| Dạng cache | Lưu gì? | Nguy cơ chính |
| --- | --- | --- |
| **Policy cache** | Rule/policy đã biên dịch | Dùng rule cũ sau khi policy thay đổi |
| **Attribute cache** | Roles, group membership, trạng thái thiết bị | Dùng thuộc tính đã lỗi thời |
| **Relationship/ACL cache** | Quyền trên từng object, owner, nhóm được chia sẻ | Dùng quyền đã thu hồi |
| **PDP decision cache** | Kết quả đánh giá một tập input cụ thể | PERMIT của subject/tenant/context khác bị dùng lại |
| **PEP-local cache** | Bản sao decision trong instance API | Các instance có trạng thái không đồng bộ |
| **HTTP/data response cache** | Nội dung báo cáo hoặc API response | Trả dữ liệu riêng tư cho người không có quyền |
| **Authentication/session cache** | Principal đã xác thực, session, token metadata | Nhầm kết quả xác thực thành quyền trên resource |

**Đối tượng của bài này là PDP decision cache.** Một entry có thể chứa:

~~~json
{
  "decision": "PERMIT",
  "decisionId": "dec-204",
  "policyVersion": "policy-v17",
  "reasonCode": "REPORT_ACL_AND_SCOPE_GRANTED",
  "effectiveScope": {
    "departmentIds": ["D1"],
    "visibleFields": ["reportId", "summary"]
  },
  "obligations": [
    { "type": "AUDIT_ACCESS", "level": "sensitive" }
  ]
}
~~~

**Không được lưu mỗi PERMIT rồi bỏ scope và obligations.** Nếu policy chỉ cho xem D1 và trường summary, nhưng PEP trả cả D2 và email khách hàng khi cache hit, hệ thống có lỗ hổng quyền truy cập dù PDP đã đánh giá đúng.

Một response thể hiện **REQUIRE_STEP_UP** hoặc nghĩa vụ MFA chưa đáp ứng cũng không đồng nghĩa đã có quyền thực thi. Cache chỉ có thể lưu yêu cầu chính sách; trạng thái hoàn thành step-up phải được xác minh cho request hiện tại theo chính sách.

## 3. Threat model và bất biến bảo mật

Những lỗ hổng phổ biến không cần phá mật mã:

- **Cross-user:** key không có subject, Bob dùng PERMIT của Alice.
- **Cross-tenant:** key không có active tenant, quyền trong tenant A bị dùng cho B.
- **Cross-action:** PERMIT report:view được tái sử dụng cho report:export.
- **Cross-resource:** resource ID trùng giữa loại đối tượng hoặc tenant, key thiếu namespace.
- **Stale permit:** role hoặc ACL bị thu hồi nhưng cache chưa hết TTL.
- **Stale policy:** rule mới đã cấm, cache cũ vẫn mang PERMIT.
- **Stale context:** thời gian, risk score, trạng thái thiết bị hoặc nguồn mạng thay đổi.
- **Obligation bypass:** cached PERMIT tồn tại trong khi challenge một lần, approval hoặc grant JIT đã hết hạn.
- **Cache poisoning:** thành phần không đáng tin cậy chèn hoặc đổi decision trong cache.
- **Multi-instance/multi-region lag:** một node đã invalidated, node khác còn bản cũ.

**Bất biến bắt buộc:**

1. Cache hit chỉ có giá trị khi **mọi đầu vào có ảnh hưởng quyết định** còn tương thích với input lúc tính.
2. Principal, tenant, action, resource và ngữ cảnh được lấy/kiểm chứng từ nguồn server đáng tin.
3. Policy, ACL, thuộc tính, quan hệ và resource state đáp ứng độ mới mà chính sách yêu cầu.
4. PEP vẫn thi hành row/column scope, step-up, approval, audit và mọi nghĩa vụ tương ứng.
5. Lỗi cache, thiếu revision tin cậy hoặc PDP không xác định quyền không được biến thành PERMIT.
6. Hành động có yêu cầu thu hồi quyền tức thời không được dựa chỉ vào TTL như bảo đảm cuối cùng.

## 4. Kết quả PDP và tác động tới caching

| Quyết định | Ý nghĩa | Hướng cache |
| --- | --- | --- |
| **PERMIT** | Có quyền trong phạm vi và điều kiện đã tính | Có thể cache ngắn và gắn version/expiry nếu được policy cho phép |
| **DENY** | Chính sách khẳng định không được phép | Có thể cache nhưng phải tính đến cấp quyền mới |
| **NOT_APPLICABLE** | Không có rule áp dụng | Theo default deny thì từ chối; invalidation khi policy thay đổi |
| **INDETERMINATE** | Không đánh giá được do lỗi, thiếu dữ liệu, PDP timeout | Không trả một PERMIT; thông thường không cache thành quyết định quyền |

Một số PDP trả **CHALLENGE**, **REQUIRE_APPROVAL**, hoặc PERMIT có **obligations**. PEP phải biết rõ trong trường hợp nào kết quả cho phép thực thi và khi nào chỉ cho phép bắt đầu luồng hoàn thành nghĩa vụ.

**PERMIT khác việc xác thực thành công.** Alice đã đăng nhập hợp lệ vẫn chưa chắc có quyền export báo cáo R17. Không được dùng kết quả cache authentication cho việc đánh giá action/resource.

**INDETERMINATE khác DENY có căn cứ.** Cả hai đều không được thực thi, nhưng log và HTTP response có thể khác nhau. PDP timeout không thể được ghi thành policy denial thông thường, càng không được coi là trường hợp “không có rule cấm nên cho phép”.

## 5. Thiết kế cache key: Nơi dễ tạo lỗ hổng nhất

Giả sử input PDP gồm:

~~~json
{
  "subject": {
    "id": "alice",
    "tenantId": "tenant-a",
    "roleVersion": 9,
    "membershipVersion": 14
  },
  "action": "report:run",
  "resource": {
    "type": "report",
    "id": "R17",
    "tenantId": "tenant-a",
    "aclVersion": 22,
    "dataVersion": 7
  },
  "context": {
    "environment": "production",
    "assurance": "standard",
    "purpose": "monthly-review"
  },
  "policyVersion": "policy-v17"
}
~~~

Một cache key logic có thể biểu diễn:

~~~text
key = HMAC(cacheKeySecret, canonicalEncode({
  namespace: "authz-decision-v1",
  policyDomain: "reports",
  policyVersion: "policy-v17",
  subjectId: "alice",
  activeTenantId: "tenant-a",
  subjectRolesRevision: 9,
  groupMembershipRevision: 14,
  action: "report:run",
  resourceType: "report",
  resourceId: "R17",
  resourceTenantId: "tenant-a",
  resourceAclRevision: 22,
  resourceDataVersion: 7,
  contextFingerprint: "canonical-relevant-context"
}))
~~~

HMAC ở đây là lựa chọn thiết kế để tránh lộ trực tiếp dữ liệu dễ đoán trong key; không phải bắt buộc ở mọi hệ thống. Key digest cũng vẫn là metadata nhạy cảm cần kiểm soát quyền truy cập. Không xem hash thường của userId/tenantId là đã ẩn danh.

| Thành phần | Tại sao quan trọng? | Lỗ hổng nếu thiếu |
| --- | --- | --- |
| Subject ID | ACL/ownership và quyền riêng từng người | Bob dùng quyền của Alice |
| Active tenant ID | Một người có thể thuộc nhiều tenant | PERMIT tenant A bị dùng ở B |
| Action và biến thể | View, export, delete là quyền khác nhau | View thành export |
| Resource type/ID/tenant | ID có thể trùng giữa entity và tenant | Report 42 nhầm Invoice 42 |
| ACL/owner/relationship version | Quyền trên object thay đổi | Chấp nhận ACL đã thu hồi |
| Role/group/grant version | Group membership và role có thể bị thu hồi | Dùng vai trò cũ |
| Policy version/epoch | Rule bị sửa hoặc thu hồi | Áp dụng kết quả policy cũ |
| Authentication assurance | MFA có thể là điều kiện policy | Quyền của phiên mạnh bị dùng ở phiên yếu |
| Thuộc tính ABAC | Time, device, classification, purpose, risk | Bỏ qua điều kiện ngữ cảnh |
| Delegation/JIT grant | Scope và hạn dùng của quyền tạm thời | Dùng quyền hết hạn |

Key phải phản ánh **đúng tập dependency thực sự ảnh hưởng quyết định**, không chỉ nhồi càng nhiều field càng tốt. Field thừa làm tăng cardinality; field thiếu có thể tạo lỗ hổng. Nếu không thể xác định đầy đủ dependency, cần bypass decision cache hoặc thiết kế lại hợp đồng PDP.

### Không dùng role làm key thay cho subject khi có quyền object

Alice và Bob đều là Analyst của tenant A. Chỉ Alice được ACL chia sẻ R17. Nếu cache key chỉ là **Analyst:R17**, Bob có thể nhận PERMIT của Alice. Nếu quyết định phụ thuộc chủ thể, phải có subject cùng các quan hệ/phiên bản phù hợp.

## 6. Canonicalization và ngữ cảnh thay đổi nhanh

Fingerprint phải ổn định và không tạo va chạm do định dạng:

- Phân biệt resourceType, namespace tenant và ID thực.
- Tôn trọng quy tắc phân biệt chữ hoa/thường của ID; không tự lower-case nếu ID phân biệt.
- Chuẩn hóa kiểu số, null, field vắng mặt, timestamp/timezone, Unicode và thứ tự tập hợp.
- Chỉ lấy tenant, principal và phiên bản quyền từ ngữ cảnh đã xác minh tại server.
- Version hóa key schema, giới hạn kích thước key và field input để tránh DoS.
- Nếu quyết định dựa trên một tập group, thứ tự danh sách không được thay đổi digest một cách ngẫu nhiên.

**Context động** có thể làm TTL thông thường không đủ:

~~~text
allow if:
  localTime < 18:00
  AND devicePosture == compliant
  AND requestRisk < threshold
  AND temporaryGrant.expiresAt > now
~~~

PERMIT tạo lúc 17:59 với TTL 5 phút **không được dùng đến 18:04** nếu policy hết hiệu lực lúc 18:00. Có ba hướng:

1. **Không cache** quyết định với context biến đổi nhanh hoặc không có cách biết trạng thái mới.
2. Tính **effective expiry** không vượt mốc có ý nghĩa như grant expiry, policy boundary hoặc credential freshness.
3. Gắn context/version đáng tin cậy vào key và xác minh sự thay đổi trước khi dùng.

Ngữ cảnh gồm location/IP/device/risk có thể thay đổi mà không có sự kiện invalidation rõ ràng. Nếu không chứng minh được tính mới, không được tuyên bố TTL ngắn là thu hồi tức thời.

## 7. TTL, giới hạn thu hồi quyền và phân loại rủi ro

**TTL (time to live)** giới hạn thời gian một entry có thể tồn tại. TTL phải được chọn theo mức độ nhạy cảm và **revocation SLA** của hệ thống, không có một con số mặc định an toàn cho mọi hành động.

| Action | Hậu quả stale decision | Hướng sử dụng cache |
| --- | --- | --- |
| Đọc dữ liệu ít nhạy cảm | Rủi ro thấp hơn nếu độ trễ thu hồi được chấp nhận | TTL có giới hạn và version check theo policy |
| Đọc dữ liệu nhạy cảm có ACL | Rò rỉ tài nguyên vừa bị thu hồi quyền | Key có ACL version, invalidation và TTL phù hợp |
| Xuất dữ liệu hàng loạt | Dữ liệu khó thu hồi sau khi phát file | Thường bypass hoặc fresh check khi tạo/thực thi job |
| Cấp role, sửa policy | Leo thang đặc quyền | Fresh authorization tại thời điểm commit |
| Xóa tài nguyên, chuyển tiền | Hậu quả khó hoàn tác | Không dùng cached Permit làm bằng chứng cuối cùng |
| JIT/break-glass/step-up | Grant/proof có thời hạn ngắn và ràng buộc giao dịch | Có thể không cache; tối đa không vượt thời hạn nghĩa vụ |

Ví dụ TTL 30 giây chỉ minh họa thông số vận hành, không bảo đảm thu hồi trong 30 giây nếu có cache nhiều tầng, replica lag hay thời gian cập nhật metadata. Nếu chính sách yêu cầu thu hồi admin permission ngay lập tức, **dùng Permit cũ trong 30 giây là không phù hợp**.

Một giới hạn hiệu lực khái niệm:

~~~text
effectiveExpiresAt = min(
  createdAt + configuredTtl,
  policyValidUntil,
  grantExpiresAt,
  resourcePermissionValidUntil,
  nextKnownContextBoundary
)
~~~

Chỉ tính những mốc thực sự có dữ liệu đáng tin. Nếu dependency có thể đổi trước các mốc trên, hệ thống cần revision/invalidation hoặc bypass. **Không dùng sliding TTL để tự gia hạn vô hạn cached Permit** chỉ nhờ các request lặp lại.

### Stale-while-revalidate

Trả Permit cũ trước, đánh giá lại sau có thể tạo truy cập sai trong cửa sổ chờ PDP. Chỉ được áp dụng nếu có **chính sách chấp nhận stale Permit rõ ràng**, ranh giới rủi ro và giới hạn thời gian có thể chứng minh; với thao tác đặc quyền, nên fail closed hoặc bypass. Không coi stale-while-revalidate là lựa chọn mặc định an toàn cho authorization.

## 8. Invalidation, versioning và điểm nhất quán

Khi quyền thay đổi, cache phải nhận biết được thay đổi đó. Có nhiều phương án bổ sung cho nhau:

~~~mermaid
flowchart LR
    R[Role/group grants] --> S[Authorization revisions]
    A[Resource ACL + owner] --> S
    P[Policy versions] --> S
    G[JIT/delegation grants] --> S
    X[Context/attribute sources] --> S
    S --> E[Decision cache key + validation]
    E --> C{Cache entry still valid?}
    C -- Yes --> F[PEP applies scope and obligations]
    C -- No --> D[Fresh PDP evaluation]
~~~

**Event-driven invalidation:** Khi admin đổi role, ACL, membership hoặc policy, hệ thống phát sự kiện với subject/tenant/resource và version mới. Cache consumer xóa hoặc đánh dấu entry liên quan không hợp lệ. Hạn chế: bản tin có thể trễ, lặp, mất do sự cố; pub/sub đơn thuần **không chứng minh** mọi instance đã cập nhật.

**Versioned key:** Đưa policyVersion, entitlementsRevision, resourceAclRevision, tenantPolicyEpoch và dependency revisions vào key. Khi version thay đổi, request dùng key mới nên không truy cập entry cũ. Entry cũ chỉ còn chiếm bộ nhớ cho tới TTL/eviction.

**Version validation on read:** Trước sử dụng cache, lấy revision hiện hành từ nguồn tin cậy có mức consistency đúng yêu cầu. Nếu mismatch, coi là miss. Nếu không lấy được revision bắt buộc, **không dùng cached Permit** để xử lý hành động nhạy cảm.

**Bypass cache:** Đối với thao tác bắt buộc fresh authorization, gọi PDP mới và kiểm tra lại quyền gần thời điểm thực thi/commit, không trông đợi invalidation nhanh.

### TOCTOU: Từ lúc kiểm tra đến lúc sử dụng

Kịch bản:

1. PEP đọc revision=8, thấy PERMIT cache còn hợp lệ.
2. Admin thu hồi role và ghi revision=9.
3. PEP thực thi thao tác theo Permit revision=8.

Nếu policy đòi **ngăn tuyệt đối commit sau khi quyền bị thu hồi**, kiểm tra revision trước vài mili-giây vẫn chưa đủ. Cần cơ chế nhất quán với thao tác, như transaction/lock/version CAS hoặc protocol có bảo đảm rõ ràng. Không thể tuyên bố “thu hồi tức thời” nếu dữ liệu quyền chỉ đọc từ replica eventual-consistent.

## 9. Scope và obligations không được mất khi cache hit

Một phản hồi có thể chứa:

~~~json
{
  "decision": "PERMIT",
  "effectiveScope": {
    "departmentIds": ["D1", "D2"],
    "visibleFields": ["date", "amount"]
  },
  "obligations": [
    { "type": "AUDIT_ACCESS", "level": "sensitive" },
    { "type": "REQUIRE_STEP_UP", "maxAgeSeconds": 300 }
  ],
  "policyVersion": "v22"
}
~~~

PEP vẫn phải:

1. Áp dụng đúng **row/column filters** vào query hoặc serialization.
2. Xác minh step-up của **request hiện tại**, với subject, session, action, resource, hạn dùng và nội dung được ràng buộc.
3. Kiểm tra phê duyệt độc lập/grant tạm thời còn hợp lệ nếu policy yêu cầu.
4. Ghi audit cho **mỗi lần thực thi tương ứng**, không dùng log của lần PDP evaluate cũ như audit thay thế.
5. Giữ nguyên các giới hạn dữ liệu khi chuyển từ API sang worker, export, search hoặc GraphQL resolver.

Một challenge một lần đã CONSUMED không được dùng lại vì cache nhớ PERMIT. Không lưu cờ **mfaPassed=true** từ client như bằng chứng quyền. Nếu obligation chưa thỏa, PEP không được cho phép thực thi dù decision.kind là PERMIT.

**Cache quyết định khác cache dữ liệu.** Khi PDP trả scope D1, nếu report query vẫn lấy cả D2 thì vấn đề nằm ở PEP; cache hit không thể được viện dẫn làm lý do bỏ scope.

## 10. Kiến trúc nhiều tầng L1, L2 và PDP

~~~mermaid
flowchart TD
    A[Request] --> B[Authenticate principal and active tenant]
    B --> C[Resolve scoped resource and current authz context]
    C --> D{High-risk or uncacheable?}
    D -- Yes --> P[Fresh PDP evaluation]
    D -- No --> E{L1 decision valid?}
    E -- Yes --> H[Validated decision]
    E -- No --> F{L2 decision valid?}
    F -- Yes --> H
    F -- No --> P
    P --> G{Cacheable and trusted?}
    G -- Yes --> I[Store bounded decision with versions]
    G -- No --> J[Do not cache as permit]
    I --> H
    H --> K[PEP enforces scope and obligations]
    J --> K
    K --> L{Allowed to execute now?}
    L -- Yes --> M[Execute with authorization + audit]
    L -- No --> N[Deny or fail closed + audit]
~~~

**L1 (in-process)** rất nhanh nhưng mỗi instance có trạng thái riêng. Cần TTL/epoch hợp lý và giám sát việc invalidation lan đến các node.

**L2 (Redis/cache tập trung)** có thể phục vụ nhiều PEP nhưng trở thành dependency mạng, cần ACL, workload identity và bảo vệ key/value. Một Redis key đã tồn tại không tự chứng minh decision còn hợp lệ.

**PDP** vẫn là nguồn đánh giá chính sách khi miss hoặc bypass. Nếu PDP không có quyết định hợp lệ, PEP phải dừng hành động được bảo vệ. Cache hỏng/không khả dụng có thể dẫn tới miss và gọi PDP mới, **không thể dẫn tới Permit mặc định**.

**HTTP/CDN response caching là mối quan tâm khác.** Dù PDP decision cache đúng, CDN vẫn có thể trả body riêng tư cho người khác nếu cache HTTP thiếu user/tenant/scope. Đối với dữ liệu nhạy cảm, cần Cache-Control thích hợp và response caching được thiết kế độc lập.

## 11. Ví dụ TypeScript: Cache decision với revision và bypass

Ví dụ dưới đây minh họa **hợp đồng backend**, không phải thư viện hoàn chỉnh. Nó giả định middleware đã xác thực principal, backend đã tải tài nguyên trong scope tenant và có dịch vụ đọc revision hiện hành đáng tin cậy.

~~~typescript
type Principal = {
  userId: string;
  tenantId: string;
  sessionId: string;
};

type Target = {
  type: "report";
  id: string;
  tenantId: string;
  version: number;
};

type RequestContext = {
  purpose: string;
  assuranceLevel: "standard" | "strong";
  riskTier: "low" | "high";
  deviceRevision: string;
};

type Decision =
  | {
      kind: "PERMIT";
      decisionId: string;
      policyVersion: string;
      scope: {
        departmentIds: string[];
        visibleFields: string[];
      };
      obligations: Array<{ type: string; value?: string }>;
    }
  | {
      kind: "DENY";
      reasonCode: string;
      policyVersion: string;
    }
  | {
      kind: "NOT_APPLICABLE";
      policyVersion: string;
    }
  | {
      kind: "INDETERMINATE";
      reasonCode: string;
    };

type AuthzSnapshot = {
  policyRevision: string;
  subjectEntitlementsRevision: string;
  groupMembershipRevision: string;
  resourceAclRevision: string;
  tenantPolicyRevision: string;
  contextRevision: string;
  validUntilEpochMs: number;
};

type CacheableDecision = Exclude<
  Decision,
  { kind: "INDETERMINATE" }
>;

type CacheEntry = {
  schemaVersion: 1;
  keyDigest: string;
  decision: CacheableDecision;
  snapshot: AuthzSnapshot;
  createdAtEpochMs: number;
  expiresAtEpochMs: number;
};

async function evaluateWithPdpCache(
  actor: Principal,
  action: "report:run" | "report:export",
  target: Target,
  context: RequestContext
): Promise<Decision> {
  if (actor.tenantId !== target.tenantId) {
    return {
      kind: "DENY",
      policyVersion: "server-current",
      reasonCode: "TENANT_SCOPE_VIOLATION"
    };
  }

  // Export và context rủi ro cao cần đánh giá mới.
  const bypassCache =
    action === "report:export" || context.riskTier === "high";

  // Snapshot phải đến từ authority có consistency đúng yêu cầu.
  // Khi không lấy được revision bắt buộc, không dùng Permit cũ.
  const snapshot = await authzAuthority.getCurrentSnapshot({
    actor,
    action,
    target,
    context
  });

  const keyDigest = hmacCanonicalDecisionKey({
    namespace: "authz-decision/v1",
    actorId: actor.userId,
    activeTenantId: actor.tenantId,
    sessionId: actor.sessionId,
    action,
    resourceType: target.type,
    resourceId: target.id,
    resourceTenantId: target.tenantId,
    resourceVersion: target.version,
    context,
    snapshot
  });

  const now = clock.epochMilliseconds();
  if (!bypassCache) {
    try {
      const cached: CacheEntry | null =
        await decisionCache.get(keyDigest);

      if (
        cached !== null &&
        cached.schemaVersion === 1 &&
        cached.keyDigest === keyDigest &&
        cached.expiresAtEpochMs > now &&
        snapshot.validUntilEpochMs > now &&
        sameAuthorizationSnapshot(cached.snapshot, snapshot) &&
        isValidCacheDecisionSchema(cached.decision)
      ) {
        return cached.decision;
      }
    } catch (cacheError) {
      // Bỏ cache, chuyển sang PDP thực; KHÔNG cho phép mặc định.
      metrics.recordCacheReadFailure(
        classifySafeError(cacheError)
      );
    }
  }

  const decision = await pdp.evaluateFresh({
    actor,
    action,
    target,
    context,
    snapshot
  });
  if (!isValidPdpResponse(decision)) {
    return {
      kind: "INDETERMINATE",
      reasonCode: "INVALID_PDP_RESPONSE"
    };
  }

  // Nếu dependency thay đổi trong lúc PDP chạy, không
  // ghi một decision cho phiên bản đã lỗi thời vào cache.
  const revisionStillMatches =
    await authzAuthority.isSnapshotCurrent(snapshot);
  if (!revisionStillMatches) {
    return {
      kind: "INDETERMINATE",
      reasonCode: "AUTHORIZATION_STATE_CHANGED"
    };
  }

  if (
    !bypassCache &&
    decision.kind !== "INDETERMINATE" &&
    isAllowedToCache(decision, context)
  ) {
    const expiresAtEpochMs = Math.min(
      clock.epochMilliseconds() +
        ttlForRiskAndDecision(action, decision),
      snapshot.validUntilEpochMs
    );

    const remainingMs =
      expiresAtEpochMs - clock.epochMilliseconds();
    if (remainingMs > 0) {
      const entry: CacheEntry = {
        schemaVersion: 1,
        keyDigest,
        decision,
        snapshot,
        createdAtEpochMs: now,
        expiresAtEpochMs
      };
      try {
        await decisionCache.put(keyDigest, entry, remainingMs);
      } catch (cacheError) {
        metrics.recordCacheWriteFailure(
          classifySafeError(cacheError)
        );
        // Quyết định PDP vẫn có thể dùng theo policy;
        // lỗi tối ưu cache không tự cấp thêm quyền.
      }
    }
  }
  return decision;
}

async function runReportEndpoint(
  actor: Principal,
  target: Target,
  context: RequestContext
) {
  const decision = await evaluateWithPdpCache(
    actor,
    "report:run",
    target,
    context
  );

  if (decision.kind !== "PERMIT") {
    throw mapDecisionToPublicError(decision);
  }

  // PEP luôn kiểm tra obligations cho request hiện tại.
  await enforceCurrentRequestObligations(
    actor,
    target,
    decision.obligations
  );

  return reportRepository.queryWithinAuthorizedScope({
    tenantId: actor.tenantId,
    reportId: target.id,
    departmentIds: decision.scope.departmentIds,
    visibleFields: decision.scope.visibleFields
  });
}
~~~

**Những giới hạn cần hiểu trước khi áp dụng mẫu:**

1. **getCurrentSnapshot**, **isSnapshotCurrent** và **evaluateFresh** phải dùng nguồn dữ liệu tin cậy có tính nhất quán phù hợp. Hai lần đọc revision không tự bảo đảm permission đứng yên đến cuối request.
2. Đối với thao tác thay đổi nhạy cảm, phải có **tái kiểm tra quyền/version trong ranh giới commit**. Bypass cache không tự khắc phục TOCTOU.
3. Cache key có **sessionId** trong mẫu vì một số policy phụ thuộc độ bảo đảm của session; nếu chính sách không phụ thuộc session, có thể chọn input nhỏ hơn nhưng phải chứng minh tính tương đương.
4. **context** phải được xác minh; purpose hoặc riskTier do client tự khai không được tự quyết định cấp quyền hoặc bỏ qua fresh check.
5. Trong thực tế cần **validate schema** cả PDP response lẫn entry từ cache, có thể gắn source identity/signature hoặc giới hạn quyền ghi cache.
6. Snapshot có **validUntilEpochMs** chỉ khi authority biết được giới hạn hiệu lực thực tế. Không tự tạo mốc an toàn giả nếu thời gian hoặc dependency thay đổi theo quy tắc khác.
7. Cache read/write failure và PDP/authority failure phải được phân loại khác nhau. Nếu PDP không đưa ra quyết định hợp lệ, không có đường cho phép mặc định.

Ví dụ minh họa **cách lập trình có điều kiện** chứ không chứng minh tính thu hồi quyền tức thời. Các yêu cầu mạnh hơn như serializable authorization, khóa grant hoặc token gắn phiên bản cần được thiết kế ở cấp hệ thống.

## 12. Quản lý revision trong database

Để tránh phải xóa từng key, một thiết kế có thể dùng revision của subject, object và policy. Các bảng minh họa:

~~~sql
CREATE TABLE subject_authorization_revision (
  tenant_id UUID NOT NULL,
  subject_id UUID NOT NULL,
  entitlements_revision BIGINT NOT NULL,
  PRIMARY KEY (tenant_id, subject_id)
);

CREATE TABLE resource_acl_revision (
  tenant_id UUID NOT NULL,
  resource_type TEXT NOT NULL,
  resource_id UUID NOT NULL,
  acl_revision BIGINT NOT NULL,
  PRIMARY KEY (tenant_id, resource_type, resource_id)
);
~~~

Khi thu hồi vai trò của Alice, cập nhật grant và tăng revision **trong cùng transaction**:

~~~sql
BEGIN;

-- Đã xác thực và kiểm tra quyền admin thực hiện revoke.
DELETE FROM subject_role_grants
WHERE tenant_id = $1
  AND subject_id = $2
  AND role_id = $3;

UPDATE subject_authorization_revision
SET entitlements_revision = entitlements_revision + 1
WHERE tenant_id = $1
  AND subject_id = $2;

-- Service phải kiểm tra số dòng cập nhật hoặc dùng UPSERT
-- bảo đảm revision luôn tồn tại và tăng đơn điệu.
-- Ghi audit/outbox trong cùng transaction khi bắt buộc.
COMMIT;
~~~

Hệ thống dùng **group inheritance**, nhiều cấp tổ chức, quan hệ chia sẻ hoặc delegation phải đảm bảo **toàn bộ dependency ảnh hưởng quyết định** được version hóa. Khi đổi quyền của một group có 10.000 thành viên, có thể dùng group revision hoặc tenant policy epoch thay vì tăng revision từng người; vẫn phải đưa revision nhóm liên quan vào snapshot.

**Không dùng timestamp client làm version quyền.** Revision nên tăng đơn điệu và cập nhật cùng dữ liệu nguồn. Khi sự kiện invalidation đến sai thứ tự, version 8 không được ghi đè trạng thái đã thấy version 9.

### Resource version chưa đủ nếu quyền nằm ở nơi khác

Giữ nguyên report.version không chứng minh report ACL còn như cũ. Nếu ACL nằm ở bảng chia sẻ riêng, phải theo dõi **aclRevision** hoặc relationship revision. Ngược lại, resource state như classification, owner, workflow state có thể ảnh hưởng ABAC mà ACL không đổi; cần thêm dependency tương ứng.

### Cache key cũ được xử lý ra sao?

Versioned key làm request mới dùng namespace khác, nhưng entry cũ vẫn chiếm bộ nhớ cho tới TTL/eviction. Do đó cần kiểm soát **cardinality, capacity, TTL tối đa và eviction policy**. Việc xóa cache phải chỉ gây cache miss, tuyệt đối không gây cấp quyền rộng hơn.

## 13. Cache DENY, NOT_APPLICABLE và INDETERMINATE

### DENY có thể cache nhưng cũng có tính mới

Cache DENY giúp giảm tải khi cùng request sai quyền được lặp lại nhiều lần. Tuy nhiên nếu admin vừa cấp quyền cho Bob, **stale DENY** có thể khiến Bob không truy cập được dù policy mới đã cho phép. Vì vậy:

- Dùng đầy đủ subject/tenant/action/resource/context/dependency revisions như với PERMIT.
- Có TTL/invalidation khi grant, ACL hoặc policy thay đổi.
- Ghi reasonCode rõ ràng để không nhầm DENY hợp lệ với sự cố PDP.
- Không dùng cache DENY thay cho rate limiting hoặc bảo vệ chống DoS.

### NOT_APPLICABLE theo nguyên tắc default deny

Nếu không có rule nào áp dụng, mô hình mặc định từ chối sẽ không thực thi. Cache NOT_APPLICABLE phải bị vô hiệu khi policy mới thêm rule cho trường hợp đó. Không được coi “không có rule cấm” là một Permit.

### INDETERMINATE khi PDP hoặc nguồn thuộc tính gặp sự cố

PDP timeout, đọc ACL thất bại hoặc response sai schema không phải kết quả cấp quyền. Thông thường cần:

1. Trả lỗi hạ tầng phù hợp và **không thực thi hành động**.
2. Ghi mã vận hành như POLICY_EVALUATION_UNAVAILABLE, cùng requestId.
3. Thử lại có giới hạn/circuit breaker nếu thiết kế cho phép, không thực thi trước khi xác định quyền.
4. Không chuyển về PERMIT chỉ vì cache vừa hết hạn hoặc PDP bị quá tải.

Có thể giữ một operational negative cache rất ngắn để hạn chế retry vào dịch vụ đang lỗi, nhưng **không được biến nó thành quyết định chính sách** và không cấp quyền. Với stale Permit, mọi ngoại lệ sử dụng sau lỗi PDP phải là **chính sách rủi ro được chấp thuận rõ ràng**, không phải catch-all fallback mặc định.

## 14. Bảo vệ cache store và cách ly tenant

Một cache PDP có thể tiết lộ metadata nhạy cảm: ai có quyền trên object nào, policy ID, ACL, phạm vi dữ liệu, trạng thái grant nâng quyền hoặc sự tồn tại của tài nguyên.

**Biện pháp bắt buộc theo threat model:**

- Cache key có tenant namespace và resource namespace; không gộp userId và resourceId mơ hồ.
- Chỉ PEP/PDP tin cậy được đọc/ghi entry; xác thực service identity và giới hạn ACL trên cache.
- Không chấp nhận một cached decision do browser gửi lên rồi cho phép ngay.
- Không dùng raw bearer token, OTP, secret hoặc toàn bộ request body làm key/log.
- Không ghi raw payload cache chứa PII vào telemetry không được bảo vệ.
- Với cache tập trung, bảo vệ kênh truyền, snapshot/backup và quyền vận hành.
- Có namespace riêng giữa dev/staging/prod; không chia sẻ môi trường production với test.
- Khi cần, dùng mã hóa key/value, nhưng mã hóa không thay thế quyền đọc/ghi và isolation.

### Cache poisoning và nhầm khóa

Nếu client khai tenantId trong body rồi server dùng trực tiếp làm key, có thể xảy ra trường hợp **entry của một tenant được ghi vào namespace tenant khác**. Phải xác minh tenant từ principal đã xác thực, resource từ truy vấn theo tenant và PDP input từ service tin cậy.

Nên lưu metadata của entry như schemaVersion, inputDigest, policyVersion, source/authority khi có ích. PEP phải từ chối entry sai định dạng, khác namespace, khác revision hoặc đến từ nguồn không đáng tin.

### Response cache là đường lộ dữ liệu riêng

Một API đã kiểm tra PDP đúng ở request đầu nhưng CDN/shared HTTP cache sau đó trả body cho user khác vẫn là lỗ hổng. Đối với dữ liệu cá nhân theo tenant, phải chọn Cache-Control phù hợp như **private/no-store** theo tính chất response, và thiết kế response cache key theo chủ thể/scope nếu cache nội dung.

## 15. Concurrency, cache stampede và nhiều vùng

### Cache stampede

Khi entry hết hạn và hàng trăm request cùng miss, PDP có thể quá tải. Có thể dùng:

- **Singleflight/request coalescing** chỉ trong phạm vi **cùng key đầy đủ**.
- **Jitter TTL** để tránh hết hạn đồng loạt.
- Rate limit và giới hạn concurrency tới PDP, retry có kiểm soát.
- Circuit breaker cho phụ thuộc hạ tầng nhưng không tạo fallback Permit.

Không gộp evaluation của Alice và Bob chỉ vì cùng role. Các request dùng chung evaluation vẫn phải kiểm tra nghĩa vụ và data scope cho lần thực thi hiện tại.

### Race giữa write cache và revoke

Kịch bản:

1. Request A đọc entitlementsRevision=9.
2. A gọi PDP nhưng response chưa về.
3. Admin thu hồi quyền và tăng revision lên 10.
4. A nhận PERMIT của revision 9 và ghi cache.

Nếu tất cả PEP lấy revision **mới nhất đáng tin** trước khi chấp nhận cache thì entry revision 9 không được dùng ở request mới. Tuy nhiên request A đã bắt đầu trước khi revoke có thể vẫn thực thi nếu không có kiểm tra tại commit. Phải phân biệt **ngăn cache reuse sai** với **bảo đảm giao dịch không commit sau revoke**.

Các biện pháp có thể phối hợp: versioned key, conditional cache write, invalidation broadcast, kiểm tra revision gần thời điểm thực thi và transaction/lock với thao tác nhạy cảm.

### Multi-region/replica lag

Vùng B có thể chưa thấy revoke đã commit ở vùng A. Việc đọc revision từ replica eventual-consistent có thể vẫn trả 9 dù nguồn đã 10. Nếu action bắt buộc revoke tức thời, không dùng replica đó làm bằng chứng tính mới duy nhất. Đối với action ít rủi ro, tổ chức có thể định nghĩa **cửa sổ stale hữu hạn** và giám sát độ trễ.

### Eviction không được ảnh hưởng quyền

Entry bị evict chỉ dẫn đến đánh giá mới hoặc lỗi an toàn; không được khiến PEP bỏ qua kiểm tra. Một cache miss chậm thường ít nguy hiểm hơn một cache hit trả quyền sai.

## 16. Logging, audit và quan sát hệ thống cache

Giảm số lần gọi PDP không được làm mất audit về **việc thi hành quyền**. Khi PEP sử dụng cached PERMIT để trả dữ liệu nhạy cảm, vẫn cần một event gắn với request/action/resource hiện tại.

~~~json
{
  "eventType": "AUTHORIZATION_ENFORCEMENT",
  "requestId": "req-918",
  "actorId": "alice",
  "tenantId": "tenant-a",
  "action": "report:run",
  "resourceType": "report",
  "resourceRef": "R17",
  "decision": "PERMIT",
  "decisionSource": "PDP_CACHE",
  "cachedDecisionId": "dec-204",
  "policyVersion": "policy-v17",
  "entitlementsRevision": "9",
  "resourceAclRevision": "22",
  "scopeRef": "scope-d1",
  "outcome": "AUTHORIZED_FOR_EXECUTION"
}
~~~

**cachedDecisionId** liên kết lần đánh giá PDP trước, không phải ID chứng minh PDP vừa đánh giá lại. Nên có enforcement event ID riêng và sự kiện outcome sau khi thao tác nghiệp vụ hoàn tất. Event từ cache vẫn phải tuân thủ redaction, tenant isolation và thời hạn lưu như audit khác.

| Metric | Dùng để phát hiện |
| --- | --- |
| Decision cache hit/miss theo action và risk tier | Lợi ích hiệu năng và mức độ bypass |
| Miss reason: TTL/version/bypass/invalid-schema | Lý do cache không dùng được |
| PDP latency, error rate, timeout | Sự cố policy evaluation |
| INDETERMINATE và fail-closed count | Khả năng bảo vệ khi dependency lỗi |
| Invalidation lag, epoch mismatch | Độ trễ quyền mới/thu hồi đến các PEP |
| Cache hit nhưng obligation không đáp ứng | Có dấu hiệu lạm dụng/thiếu proof |
| Cached PERMIT sau revoke | Dấu hiệu cửa sổ stale nguy hiểm |
| Audit events từ PDP và PEP | Kiểm tra đủ vết và tránh đếm trùng |

Không đưa userId/resourceId tự do thành label metric cardinality cao. Có thể dùng log/audit có quyền đọc chặt cho thông tin định danh, còn metric dùng action, decision, riskTier và reasonCode chuẩn hóa.

**Hit rate cao không chứng minh cache an toàn.** Quan trọng hơn là revocation correctness, scope enforcement, consistency, hiệu lực nghĩa vụ và tỷ lệ hành động nhạy cảm được đánh giá mới khi cần.

## 17. Ma trận kiểm thử Cache PDP response

Kiểm thử nên chạy ở **API/PEP, PDP, cache và source of truth**. Tạo ít nhất hai principal, hai tenant và hai resource có ACL khác nhau; kiểm chứng cả response và tác động thực tế.

| Tình huống | Kỳ vọng |
| --- | --- |
| Alice có quyền report:run R17 tenant A | Có thể PERMIT và cache hit đúng scope |
| Bob cùng role nhưng không có ACL R17 | Không nhận PERMIT của Alice |
| Alice có view nhưng không có export | PERMIT view không cấp export |
| Alice chuyển active tenant sang B | Không dùng entry tenant A |
| Resource khác type nhưng trùng ID | Không trùng key giữa resource types |
| ACL R17 thay đổi từ Permit thành Deny | Revision/invalidation ngăn dùng lại entry cũ |
| Role của Alice bị thu hồi | Không dùng PERMIT vượt revocation SLA |
| Bob được cấp quyền mới | Stale DENY được refresh đúng theo chính sách |
| Policy v17 được cập nhật lên v18 | Key/revision không dùng response v17 |
| Resource đổi owner/classification/state | Cache miss hoặc evaluation mới |
| Thời gian vượt mốc policy cấm | Không dùng PERMIT quá validUntil |
| Device posture hoặc risk thay đổi | Không dùng Permit cho context cũ |
| Step-up challenge hết hạn/đã dùng | Cache không bỏ qua xác minh mới |
| Approval bị thu hồi | Không commit nhạy cảm theo quyết định cũ |
| PDP timeout khi miss | Fail closed, không default PERMIT |
| Revision authority lỗi | Không dùng cached Permit nếu freshness không xác minh được |
| Redis trả sai schema/entry bị sửa | Không tin dữ liệu, miss/lỗi an toàn |
| Client chèn decision hoặc tenant giả | Backend không chấp nhận |
| Hai request đồng thời sau eviction | Singleflight đúng key, không cross-user/tenant |
| Invalidation event đến trễ/lặp/sai thứ tự | Không khôi phục revision cũ |
| Multi-region replica có lag | Hành vi đúng revoke SLA; high-risk fail closed |
| PERMIT scope D1 | Query không bao giờ trả D2 |
| Audit obligation trong response | Có audit phù hợp ở mỗi lần thực thi |
| List/search/export/job background | Có PEP kiểm tra đúng và fresh check khi cần |
| Cache process restart/eviction | Chỉ ảnh hưởng hiệu năng, không nới quyền |

### Integration test minh họa

~~~typescript
it("does not reuse Alice's permit for Bob", async () => {
  await fixture.report({
    id: "R17",
    tenantId: "tenant-a",
    acl: ["alice"]
  });

  const first = await api.runReportAs("alice", "R17");
  expect(first.status).toBe(200);

  const second = await api.runReportAs("bob", "R17");
  expect([403, 404]).toContain(second.status);
  expect(await fixture.countUnauthorizedDataExposures()).toBe(0);
});

it("does not reuse a permit past revocation visibility", async () => {
  await fixture.allowAction("alice", "report:run", "R17");
  await api.runReportAs("alice", "R17"); // Warm cache

  await adminApi.revokeAction("alice", "report:run", "R17");
  await fixture.waitForRevocationVisibilityRequiredByPolicy();

  const response = await api.runReportAs("alice", "R17");
  expect([403, 404]).toContain(response.status);
  expect(await fixture.countPermitsAfterRevocation()).toBe(0);
});

it("enforces scope even after a cache hit", async () => {
  await fixture.allowReportScope("alice", "R17", ["D1"]);
  await api.runReportAs("alice", "R17");
  const again = await api.runReportAs("alice", "R17");

  expect(again.status).toBe(200);
  expect(again.body.rows.every(
    (row: { departmentId: string }) => row.departmentId === "D1"
  )).toBe(true);
});
~~~

Đây là các test giả định helper. Đặc biệt, **waitForRevocationVisibilityRequiredByPolicy** phải phản ánh SLA đã cam kết; nếu cần revoke tức thời, không dùng sleep như một cách chứng minh tính nhất quán. Cần thêm concurrency tests và failure injection trên nhiều PEP instance, replica và Redis thật hoặc môi trường có semantics tương đương.

## 18. Tình huống thực hành: Báo cáo SaaS đa tenant

Hệ thống có hai tenant **T-A** và **T-B**:

| Thành phần | Thông tin |
| --- | --- |
| Alice | Analyst của T-A, có ACL xem R17 nhưng chỉ dữ liệu D1 |
| Bob | Analyst của T-A, không có ACL trên R17 |
| Carol | Finance Manager của T-A, được export R17 sau step-up |
| Dave | Admin của T-B, không có quyền tài nguyên T-A |
| Report R17 | Tenant A, ACL version 22, chứa D1 và D2 |
| Policy | v17, có điều kiện role, ACL, tenant, data scope và assurance |
| Cache | L1 TTL 30 giây, L2 TTL 2 phút, invalidation theo ACL/policy |

Tổ chức quy định một SLA thu hồi quyền đọc nhạy cảm; quyền export cần **fresh authorization tại bước khởi tạo và lúc job thực thi nếu chính sách yêu cầu**.

**Câu hỏi:**

1. Alice chạy R17 lần thứ hai với cùng context. Khi nào được dùng cache?
2. Bob gọi R17. Nếu key chỉ gồm role=Analyst và reportId=R17, điều gì xảy ra?
3. Alice chuyển sang tenant B bằng cùng tài khoản. Có dùng kết quả T-A không?
4. ACL bị thu hồi, L1 chưa nhận sự kiện nhưng nguồn version đã tăng 22 → 23. PEP phải làm gì?
5. Policy cấm xem sau 18:00. Alice được PERMIT lúc 17:59 với TTL 5 phút: có được hit lúc 18:01 không?
6. Carol xác thực step-up cho export E1 rồi thử dùng proof đó với E2. Có an toàn không?
7. PDP timeout khi Carol yêu cầu export rủi ro cao. Có dùng Permit cũ được không?
8. Cache trả Permit giới hạn D1, API query cả D1 và D2. Lỗi thuộc về thành phần nào?
9. Alice mất quyền sau khi server đã đọc revision nhưng trước khi commit một thay đổi nhạy cảm. TTL có đủ không?
10. Sau cập nhật policy v17 thành v18, có phải xóa mọi key ngay không?

**Đáp án:**

1. Cache key đúng user/tenant/action/resource/context/revisions, còn hạn; PEP thực thi đúng scope và nghĩa vụ cho request mới.
2. **Cross-user access:** Bob nhận quyết định của Alice. Cần subject/ACL và version liên quan.
3. **Không.** Active tenant là input phân quyền; quyết định của T-A không dùng cho T-B.
4. Bỏ cache version 22, tính lại theo revision 23. Invalidation đến trễ không phải lý do dùng Permit cũ.
5. **Không.** Effective expiry không được vượt mốc 18:00 nếu rule có giới hạn đó.
6. **Không** nếu proof được ràng buộc một lần với giao dịch E1; cần proof hợp lệ riêng theo policy E2.
7. **Không.** Export cần fresh authorization, gặp lỗi thì fail closed.
8. **PEP enforcement lỗi.** Cached PERMIT không bao giờ cho phép bỏ row/column scope.
9. **Không.** Cần kiểm tra quyền/version trong ranh giới nhất quán của commit.
10. Có thể dùng version/epoch tin cậy để không truy cập key v17. Key cũ vẫn cần TTL/eviction, và tính mới của version phải được bảo đảm.

## 19. Checklist triển khai an toàn

- [ ] Phân biệt rõ policy cache, attribute cache, PDP decision cache và HTTP/data cache.
- [ ] Xác định hợp đồng PDP theo subject, action, resource, context, tenant và toàn bộ dependency.
- [ ] Key có namespace, tenant, subject, action, resource, policy và revision liên quan.
- [ ] Canonicalization/fingerprint có version và không tin context/decision do client tự khai.
- [ ] Cache entry giữ đầy đủ decision, effective scope, obligations, policy version và thời hạn.
- [ ] PEP kiểm tra nghĩa vụ cho request hiện tại, áp dụng dữ liệu đúng scope và ghi audit.
- [ ] Có revocation SLA, TTL/validUntil và invalidation phù hợp mức rủi ro.
- [ ] Version và dependency đến từ authority đáng tin; xử lý event trễ/trùng/sai thứ tự.
- [ ] Hành động nhạy cảm fresh-evaluate và recheck ngay trước commit theo consistency phù hợp.
- [ ] DENY/NOT_APPLICABLE áp dụng default deny; INDETERMINATE không thành Permit.
- [ ] Cache/revision/PDP lỗi hoặc entry sai schema không tạo fail-open.
- [ ] Cache key/value được bảo vệ khỏi cross-tenant, poisoning và rò rỉ thông tin.
- [ ] Có metric hit/miss, PDP lỗi, invalidation lag, stale Permit và audit enforcement.
- [ ] Test cross-user/cross-tenant, thay role/ACL/policy, context boundary, race/TOCTOU và multi-region.

**Ghi nhớ:** Cache PDP response chỉ được tái sử dụng khi **quyết định còn đúng với chính chủ thể, hành động, tài nguyên, tenant, ngữ cảnh và các phiên bản quyền/chính sách ảnh hưởng tới nó**, đồng thời PEP thực thi đầy đủ phạm vi và nghĩa vụ. Cache có thể làm authorization nhanh hơn; nó **không được biến quyền đã thu hồi thành quyền còn hiệu lực** hoặc biến sự cố đánh giá chính sách thành quyền truy cập.
