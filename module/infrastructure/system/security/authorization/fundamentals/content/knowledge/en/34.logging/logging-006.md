# Log policy version — Ghi nhận phiên bản chính sách trong nhật ký phân quyền

Trong module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, một quyết định phân quyền phải xét **chủ thể (subject), hành động (action), tài nguyên (resource) và ngữ cảnh (context)**. Người học thực hành RBAC, ABAC, quyền theo đối tượng và tenant, kiểm tra quyền ở server, quản lý policy và kiểm toán các lỗ hổng truy cập. Bài **Log policy version**, thuộc chương **Logging**, giải thích vì sao **mỗi quyết định quan trọng cần có bằng chứng về chính sách thực sự được dùng** và cách ghi bằng chứng đó đủ chính xác để điều tra, kiểm thử và đối soát.

Ví dụ, ngày thứ Hai policy `invoice-policy` phiên bản 17 cho phép mọi `finance_manager` duyệt hóa đơn trong tenant. Phiên bản 18 bổ sung quy tắc không cho người tạo hóa đơn tự duyệt (separation of duties, SoD). Khi Bob vẫn duyệt được hóa đơn do mình tạo, log chỉ ghi `Permit` mà không ghi policy version thì đội điều tra khó xác định: service còn dùng v17, policy v18 có bug, role/owner attribute cũ, cache quyết định chưa hết hạn, hay API đi qua đường bypass khác?

**Log policy version** là ghi nhận định danh ổn định, phiên bản và khi thích hợp **digest** của tập chính sách/logic được **thực sự đánh giá** bởi PDP hoặc engine trong một quyết định cụ thể. Với một request đi qua nhiều điểm kiểm tra, có thể có nhiều decision record, mỗi record có policy set khác nhau. Giá trị `deployedPolicyVersion=18` ở dashboard **không thay** bằng chứng `evaluatedPolicyVersion=17` trong decision log.

> **Nguyên tắc trọng tâm:** Ghi đúng **policy đã thực sự được dùng tại thời điểm quyết định**, cùng chủ thể, hành động, tài nguyên, tenant, kết quả và nguồn dữ liệu quyền tương ứng. Không suy phiên bản đã evaluate từ “phiên bản mới nhất”, environment variable hiện tại hoặc mã do client gửi. `Permit`, việc PEP đã enforce, và business commit là **ba sự kiện khác nhau**.

Tất cả mã TypeScript/SQL, tên policy, phiên bản, thời điểm và giá trị ngưỡng trong bài là **ví dụ minh họa**, không phải hợp đồng của một sản phẩm cụ thể. Những yêu cầu về retention, bảo mật, đồng hồ và consistency phải được xác định theo chính sách và threat model của hệ thống thật.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao phải log policy version trong mỗi quyết định phân quyền quan trọng.
2. Phân biệt **policy definition version**, **bundle digest**, **rule ID**, **evaluator version**, **permission facts revision**, **cache version** và **business state version**.
3. Thiết kế schema log cho `Permit`, `Deny`, `NotApplicable`, `Indeterminate`, cache hit, step-up và các nghĩa vụ bắt buộc.
4. Phân biệt phiên bản **required**, **available**, **active**, **evaluated** và **committed** trong quá trình rollout.
5. Log quyết định ở mỗi PEP/PDP giữa gateway, microservice và worker mà không ghi đè nguồn gốc quyết định.
6. Điều tra policy skew, stale cache, revoke chậm và lỗi tenant/object-level bằng các reference đã xác minh.
7. Gắn decision record với audit outbox/transaction, tránh ghi `COMMITTED` trước khi business commit.
8. Bảo vệ thông tin nhạy cảm trong decision log, chống log injection và kiểm soát quyền đọc/xuất log.
9. Viết test xác minh phiên bản trong log **thực sự khớp engine đã evaluate**, kể cả dưới tải đồng thời và fault injection.

## 2. Vấn đề thực tế: log “allow” không đủ để giải thích

Giả sử request:

```http
POST /api/tenants/org_a/invoices/invoice_a7/approve
Authorization: Bearer <redacted-token>
Content-Type: application/json

{}
```

Log yếu:

```text
2026-11-28 10:00:01 INFO invoice approve allowed user_bob
```

Thiếu thông tin:

- Bob đã được xác thực bằng identity nào, actor/workload nào?
- Action nào đã được evaluate: `invoice:approve` hay chỉ `invoice:update`?
- `invoice_a7` có thuộc `org_a` thật không?
- PDP đã dùng policy set nào, revision bao nhiêu, có rule deny mới không?
- Membership/ACL/owner/status có revision nào?
- Kết quả đến từ fresh evaluation hay cached Permit cũ?
- Service nào enforce, trạng thái business có được commit không?

Log tốt hơn:

```json
{
  "eventType": "AUTHZ_DECISION",
  "decisionId": "dec_a17",
  "requestId": "req_901",
  "actorId": "user_bob",
  "workloadId": "invoice-service",
  "tenantId": "org_a",
  "action": "invoice:approve",
  "resource": { "type": "invoice", "id": "invoice_a7", "version": 17 },
  "effect": "Deny",
  "policy": {
    "bundleId": "invoice-authorization",
    "revision": 18,
    "digest": "sha256:<digest-derived-from-immutable-bundle>",
    "evaluatorVersion": "authz-engine-5.2",
    "matchedRules": ["deny-self-approval"]
  },
  "facts": {
    "membershipRevision": "org_a/user_bob/81",
    "resourceAclRevision": "invoice_a7/42"
  },
  "decisionSource": "EVALUATED",
  "reasonCode": "SEPARATION_OF_DUTIES",
  "occurredAt": "2026-11-28T10:00:01Z"
}
```

Đây là **schema ví dụ**, không có chữ ký thật. `digest` cần được tính từ bundle bất biến và không chứa chuỗi placeholder trong production. `matchedRules` chỉ nên chứa identifier allowlist; không ghi raw policy expression hoặc dữ liệu cá nhân mà rule đã kiểm.

## 3. Phân biệt policy version và các loại phiên bản khác

| Trường | Ý nghĩa | Ví dụ | Không được suy ra |
| --- | --- | --- | --- |
| **policyBundleId** | Namespace/tập rule được dùng | `invoice-authorization` | Không chỉ dùng số 18 không có namespace |
| **policyRevision** | Thứ tự phát hành policy trong cùng namespace | `18` | Không chứa revision membership |
| **policyDigest** | Fingerprint nội dung bundle đã evaluate | SHA-256 của artifact chuẩn hóa | Không tự chứng minh publisher có thẩm quyền |
| **evaluatorVersion** | Phiên bản engine hiểu và chạy rule | `engine-5.2` | Không thay phiên bản policy |
| **ruleId/ruleRevision** | Rule cụ thể có ảnh hưởng kết quả | `deny-self-approval` | Không đủ nếu còn combining algorithm |
| **membershipRevision** | Phiên bản role/grant của principal trong tenant | `org_a/Bob/81` | Không thay revision ACL/resource |
| **resourceAclRevision** | Phiên bản grant/relationship của object | `invoice_a7/42` | Không kết luận status/owner hiện hành |
| **tenantRevision** | Phiên bản trạng thái/chính sách tenant | `org_a/26` | Không đồng nghĩa policy bundle |
| **resourceVersion** | Trạng thái nghiệp vụ đã dùng | `invoice_a7/v17` | Không chứng minh authority tại commit |
| **sessionAssuranceRevision** | Cập nhật MFA/assurance/session | `session_89/v3` | Không chứng minh user được phép approve |
| **decisionCacheRevision** | Version/key/entry trong cache, nếu có | `cache-entry-72` | Không là policy source of truth |
| **applicationBuild** | Bản triển khai ứng dụng | `invoice-svc build 2026.11.28` | Không nhất thiết trùng policy đang chạy |

**Quy tắc:** Các counter có namespace khác nhau. Không so `policyRevision=18` với `membershipRevision=81` bằng dấu lớn hơn rồi kết luận “policy đã đủ mới”. Ngay cả khi mọi revision đều được log, việc đọc từ nhiều PIP ở thời điểm khác nhau có thể không tạo snapshot nhất quán; **consistency guarantee** cần được thể hiện riêng.

## 4. “Version” là gì khi policy không nằm trong một file?

Trong thực tế, decision có thể kết hợp nhiều nguồn:

```text
Policy set: invoice-authorization revision 18
    |
    +-- RBAC: finance_manager role rule revision 6
    +-- ABAC: amountLimit/assurance rule revision 9
    +-- Object/SoD: deny-self-approval revision 2
    +-- Tenant: tenant-suspension rule revision 4
    +-- Combining: deny-overrides version 1
```

Nếu engine đóng gói **toàn bộ rule và combining algorithm** vào một bundle bất biến đã ký thì `bundleId/revision/digest` có thể là bằng chứng policy definition chính. Nếu engine nạp rule từ nhiều tập độc lập, log có thể cần **policySetReferences** (manifest) chứa các bundle con và thứ tự kết hợp.

Không tự ghi “v18” khi request thực tế evaluate với:

- Policy base v18 nhưng tenant override v4.
- Feature flag kích hoạt rule đặc thù có revision riêng.
- Legacy rule viết trong code của một microservice.
- Cache decision do engine v17 tạo trong khi process hiện chạy v18.

**Policy effective version** cần định nghĩa bằng hợp đồng: có thể là digest của **policy closure/manifest đã evaluate**, kèm version của từng thành phần. Tránh tạo một chuỗi revision giả từ dữ liệu không có thứ tự.

## 5. Ví dụ xuyên suốt: rule SoD triển khai dần

Thiết lập:

```text
Tenant org_a:
  Alice: invoice_creator, creator của invoice_a7
  Bob: finance_manager, hạn mức 50 triệu VND
  invoice_a7: submitted, creator=Bob, amount=12 triệu VND

Tenant org_b:
  Lan: finance_manager@org_b
  invoice_b9: riêng tư tenant B

Policy v17:
  Allow invoice:approve khi finance_manager@tenant và đủ hạn mức

Policy v18:
  Giữ rule v17
  + Deny nếu actor == resource.creator (maker-checker)
```

Hệ thống có ba nơi:

- `gateway` đã nạp v18.
- `invoice-service-replica-a` đã nạp v18.
- `invoice-service-replica-b` vẫn nạp v17 do sự kiện cập nhật chậm.

Nếu request đi thẳng tới replica B, nó có thể `Permit` dù replica A `Deny`. Log cần cho biết:

```text
requested/required revision = 18
active revision at replica B = 17
evaluated revision = 17
decision = Permit
enforcement = should block because required revision not met
```

**Một bản log có `deployedRevision=18` từ gateway không được thay cho log `evaluatedRevision=17` của replica B.** Gateway có thể đã Deny request thông thường, nhưng worker/internal RPC đi vòng gateway vẫn có khả năng đến B. Mỗi PEP cần enforce theo rủi ro và hợp đồng nhất quán của chính mình.

## 6. Ba phiên bản khác nhau trong một quyết định

Tối thiểu phân biệt:

1. **Required policy revision:** revision tối thiểu theo authority/fence mà action phải đáp ứng, ví dụ v18.
2. **Active policy revision:** revision hiện được engine instance lựa chọn, ví dụ v17.
3. **Evaluated policy revision:** revision engine **đã dùng cho decision cụ thể**, ví dụ v17.

Thêm hai khái niệm khi cần:

4. **Available/staged revision:** bundle đã tải nhưng **chưa activate**; không dùng làm bằng chứng evaluate.
5. **Committed policy revision:** nếu chính policy update là một giao dịch, revision đã commit trong policy registry/PAP; không đồng nghĩa mọi replica đã áp dụng.

| Trường hợp | Required | Active | Evaluated | Hành động bảo mật |
| --- | ---: | ---: | ---: | --- |
| Đồng bộ đúng | 18 | 18 | 18 | Tiếp tục kiểm business/facts |
| Replica trễ | 18 | 17 | 17 | Không `Permit` high-risk trái fence |
| Bundle mới staged | 18 | 17 | 17 | Không ghi evaluated 18 |
| Cache cũ sau activate | 18 | 18 | 17 (cache origin) | Check cache validity/invalidation; không báo đã evaluate 18 |
| Policy rollback được phê duyệt | 19 | 19 | 19 | Log revision mới, artifact có thể có semantics v17 |
| PIP role/ACL stale | 18 | 18 | 18 | Vẫn không đủ freshness facts; Indeterminate/guard |

**Policy rollback không nên giả mạo số revision cũ.** Ví dụ restore semantics của v17 bằng **revision 19 có issuer/digest riêng và audit approval**, để tránh một event cập nhật v17 đến muộn trông giống rollback hợp lệ.

## 7. Các thời điểm cần ghi trong log

```mermaid
sequenceDiagram
  participant C as Client
  participant G as Gateway PEP
  participant P as PDP/Policy engine
  participant I as Invoice Service PEP
  participant D as Invoice DB
  participant L as Audit sink

  C->>G: Request approve invoice_a7
  G->>P: Route-level policy evaluation
  P-->>G: decision g1, policy gate-v7
  G->>I: Verified actor/workload context
  I->>D: Load tenant/resource facts
  I->>P: Object-level policy evaluation
  P-->>I: decision i1, invoice-policy-v18, facts refs
  I->>L: AUTHZ_DECISION (policy actually evaluated)
  I->>D: Conditional business commit + audit outbox
  D-->>I: COMMITTED or CONFLICT
  D-->>L: Commit audit outbox (async delivery)
```

Giai đoạn:

| Thời điểm | Có cần log policy version? | Điều nên phân biệt |
| --- | --- | --- |
| Gateway route check | Có nếu ra authorization decision | Gateway policy set, `decisionId` riêng |
| Business PDP evaluation | Có | Object/tenant/action-specific policy |
| Bản cache `Permit/Deny` được dùng | Có, của **original decision** | Cache hit, origin revision và validity |
| Step-up/reauth requirement | Có nếu là policy obligation | Assurance requirement, không log OTP |
| Final PEP enforcement | Tham chiếu decision và version | `BLOCKED`/`EXECUTION_ALLOWED` |
| DB transaction/outbox | Tham chiếu decision và version đúng | `COMMITTED`/`ROLLED_BACK` |
| Worker async action | Có cho decision **mới** tại execute | Không reuse version enqueue làm current |
| Audit reconciliation | Lưu references của version được đối soát | Phân biệt evidence gap và policy drift |

**Không dựa vào thời điểm ghi log để suy policy đã được dùng.** Giữa lúc evaluate và lúc log đến sink, policy có thể đã được activate phiên bản mới.

## 8. Nguồn phiên bản phải là engine/PDP đáng tin

Ba cách **không đủ**:

```ts
// Sai 1: client tự khai version.
const usedPolicy = req.headers["x-policy-version"];

// Sai 2: đọc "latest" sau khi evaluate xong.
const usedPolicy = await registry.getLatestPolicyRevision();

// Sai 3: app build không chứng minh policy bundle local.
const usedPolicy = process.env.APP_VERSION;
```

Ba cách này không chứng minh engine đã evaluate gì. Trong một hệ thống có policy hot-reload, **phiên bản phải được chụp từ chính immutable snapshot/handle mà evaluator giữ khi tính decision**.

```ts
// API lý tưởng (minh họa):
const evaluated = await pdp.evaluateWithEvidence({
  subject, action, resource, context
});

await audit.logAuthorizationDecision({
  ...trustedRequestIdentifiers,
  decision: evaluated.effect,
  evaluatedPolicy: evaluated.policySnapshot.identity,
  sourceRevisions: evaluated.evidence.revisions,
  decisionId: evaluated.decisionId
});
```

Nếu PDP chạy remote, service phải xác minh kênh/issuer/trust context của response. Một JSON từ API bất kỳ chứa `revision:18` không phải bằng chứng đáng tin khi caller có thể giả mạo.

## 9. Phiên bản nên có namespace, digest và issuer

Ví dụ một policy identity:

```json
{
  "policySet": "invoice-authorization",
  "revision": 18,
  "bundleDigest": "sha256:<verified-content-digest>",
  "publisherId": "policy-control-plane",
  "engineId": "pdp-invoice",
  "evaluatorVersion": "5.2.0",
  "combiningAlgorithm": "deny-overrides-v1"
}
```

Các field:

- **policySet:** tránh trùng v18 của `invoice` và `document`.
- **revision:** định danh thứ tự phát hành trong scope đã định.
- **bundleDigest:** phân biệt “cùng revision nhưng nội dung khác”; digest cần tính từ bản canonical/immutable thực tế.
- **publisherId:** hỗ trợ truy nguyên policy authority; phải có provenance đáng tin.
- **engineId/evaluatorVersion:** biết evaluator nào có thể đã hiểu semantics của rule.
- **combiningAlgorithm:** đặc biệt quan trọng nếu có nhiều rule `Permit/Deny` và explicit deny.

### Chữ ký bundle không phải chữ ký decision log

Chữ ký của **policy bundle** giúp xác minh nguồn và tính toàn vẹn của artifact đã tải. Audit decision record có trust boundary khác; muốn bằng chứng chống sửa, cần cơ chế bảo vệ audit record riêng (writer identity, durable storage, signature/checkpoint hoặc audit ledger tùy threat model). Không chỉ lưu string `publisherId` rồi coi đã xác thực.

## 10. Log rule nào đã ảnh hưởng decision?

Ở hệ thống phức tạp, chỉ policy bundle version có thể chưa đủ:

```text
policySet = invoice-authorization@18
matchedRule = deny-self-approval
decision = Deny
combining = deny-overrides
reason = SEPARATION_OF_DUTIES
```

Ghi **rule identifiers** hoặc reason code hữu ích cho điều tra, nhưng:

- Rule ID phải do engine tạo theo policy đã evaluate, không lấy từ body/client.
- Tránh log raw policy expression chứa attribute/PII nhạy cảm.
- Log matched rule theo allowlist và granularity cần thiết; không nhất thiết ghi tất cả đường nội bộ của engine.
- Nếu matched rules được xem là thông tin nhạy cảm, chỉ ghi reference/digest và cho auditor có quyền tra cứu từ policy registry.
- Với policy combining, có thể có nhiều applicable rules. Ghi **set + combining semantics** hoặc một decision trace reference; không ghi sai “rule đầu tiên được match” nếu engine thực tế dùng deny-overrides.

**Không cho reasonCode “admin” hoặc “deny-self-approval” đến từ request body**, vì nó có thể bị dùng để đầu độc audit/detection.

## 11. Version policy khác revision của role, ACL và resource

Policy v18 có thể đúng nhưng Bob vẫn được `Permit` vì dữ liệu thuộc tính cũ:

```text
Authoritative membership:
  Bob finance_manager@org_a revoked at membership rev 81

Replica PIP:
  Bob finance_manager@org_a active at rev 80

Policy evaluator:
  invoice-policy revision 18
  resource invoice_a7 version 17

Decision:
  Permit, nhưng dựa vào membership stale.
```

Log nên ghi:

```json
{
  "policy": { "bundleId": "invoice-authorization", "revision": 18 },
  "facts": {
    "membership": { "scope": "org_a/user_bob", "revision": 80 },
    "invoice": { "scope": "org_a/invoice_a7", "version": 17 },
    "tenant": { "scope": "org_a", "revision": 26 }
  },
  "freshness": { "requiredMembershipRevision": 81, "met": false },
  "effect": "Indeterminate",
  "reasonCode": "AUTHORITY_TOO_STALE"
}
```

Đó là phản ứng phù hợp **nếu policy yêu cầu revision 81 trước khi thực thi**. `Indeterminate` cho biết thiếu bằng chứng để cho phép; PEP không biến nó thành `Permit`. Ngược lại, nếu chỉ log `policy=v18` mà không log nguồn revision, điều tra sẽ khó chỉ ra nguyên nhân.

### Version vector không phải bằng chứng snapshot nhất quán

`membershipRev=81` và `resourceVersion=17` được đọc từ hai DB riêng có thể chưa từng đồng thời là một trạng thái có thật. Nếu action cần consistency mạnh, phải có giao thức/fence/coordination phù hợp, chứ không chỉ ghép hai counter vào log. Log nên ghi **consistencyMode**, `snapshotId`/`readWatermark` hoặc evidence reference nếu hệ thống thực sự cung cấp chúng; **không bịa** một global snapshot ID.

## 12. Phân biệt policy version của gateway, service và worker

Một request có thể được kiểm nhiều lần:

| PEP | Action thực sự | Chính sách có thể khác | Nên tạo decision record |
| --- | --- | --- | --- |
| Gateway | `route:invoke-invoice-approve` | `gateway-routes@7` | `decision_g1` |
| Invoice service | `invoice:approve` trên invoice_a7@org_a | `invoice-authorization@18` | `decision_i1` |
| Document service | `invoice-attachment:read` | `document-access@12` | `decision_d1` |
| Worker | `invoice:send-approval-notification` | `notification-policy@9` | `decision_w1` |

**Không ghi một field `policyVersion=18` trên toàn trace rồi giả định bốn PEP dùng cùng bộ rule.** Mỗi decision record cần own `policySetId/revision/digest`, subject/action/resource/context, issuer/workload và result.

Giữa các service nên dùng correlation/causation để nối, **không dùng traceId như chứng nhận quyền**. Một span bị sampled-out không được làm mất audit event bắt buộc của hành động nhạy cảm.

## 13. Log policy version cho `Permit`, `Deny` và lỗi

| Trạng thái | Evidence phải có | Hành vi PEP |
| --- | --- | --- |
| `Permit` | Policy identity + facts + scope + obligations | Chỉ thực thi khi điều kiện tại PEP/commit còn đúng |
| `Deny` | Policy version đã dùng + reason/rule ref | Không side effect trái quyền |
| `NotApplicable` | Policy scope/version được thử, không có rule cấp quyền | Deny by default |
| `Indeterminate` | Version đã biết, source lỗi/missing evidence và mã lỗi | Không cho phép; trả lỗi an toàn |
| `REAUTH_REQUIRED` | Policy yêu cầu obligation/assurance | Không mutation trước khi reauth hợp lệ |
| `POLICY_STALE` | Required revision vs available/evaluated revision | Không `Permit` high-risk dưới fence |
| `POLICY_NOT_LOADED` | Identity dự kiến và load error, **không bịa evaluated** | Fail closed |

Nếu PDP hoàn toàn không evaluate được, có thể **không có evaluatedPolicyVersion**; ghi sự kiện **`AUTHZ_EVALUATION_FAILED`** với `evaluatedPolicy=null`, `decisionId=null` (hoặc attempt ID riêng) và lý do `POLICY_NOT_LOADED`. Đây **không phải** decision `Permit/Deny` đã được engine tính. Nếu contract PDP có trả `Indeterminate` kèm một decision ID đáng tin, ghi đó là decision thật và giữ những evidence thực sự có. Không gán `latestRevision` vào `evaluatedRevision` để làm đẹp log.

## 14. Quyết định từ cache: log nguồn policy thật

Giả sử:

```text
t0: PDP v17 evaluates Bob invoice:approve -> Permit
t1: Decision cached with origin policy v17
t2: PDP activates v18 with deny-self-approval
t3: PEP takes cached Permit
```

Nếu log tại t3 ghi `policy=v18` chỉ vì engine hiện active v18, đội điều tra sẽ tưởng rule SoD đã được áp dụng. Cần:

```json
{
  "decisionId": "dec_cached_17",
  "decisionSource": "CACHE",
  "originDecisionId": "dec_older",
  "originPolicy": { "bundleId": "invoice-authorization", "revision": 17 },
  "currentActivePolicy": { "bundleId": "invoice-authorization", "revision": 18 },
  "requiredPolicyRevision": 18,
  "cacheEntryId": "cache_ref_17",
  "cacheValidity": "STALE",
  "enforcementOutcome": "BLOCKED_STALE_POLICY"
}
```

Ở đây `cacheValidity` phải do code kiểm, không phải metadata client. Cache key/invalidation cần bảo vệ principal, action, resource, tenant, policy revision, facts revisions, MFA/ABAC context và expiry; một decision `Permit` không được reuse qua tenant/action khác. `CACHE` là nguồn quyết định, không phải engine đã evaluate lại tại t3.

### Không dùng log như cơ chế ngăn stale allow

Ghi `policyVersion=17` cho request đã commit trái fence 18 giúp phát hiện lỗi **sau** sự việc. Enforcement phải tự chặn trước side effect khi không đáp ứng freshness. **Audit là bằng chứng, không phải thay thế PEP.**

## 15. Reauthentication, SoD và high-risk action

Policy version cần log cả khi policy yêu cầu **obligations**, không chỉ khi có deny:

```text
action = member:grant-admin
policy = tenant-admin@revision 12
decision = EligibleButStepUpRequired
obligations = [fresh-webauthn-uv, independent-review]
reauthProof = none
enforcement = CHALLENGE_NOT_COMMITTED
```

`EligibleButStepUpRequired` là **trạng thái workflow minh họa**, không phải effect chuẩn của mọi PDP. Nếu engine trả `Permit` với obligations, PEP phải enforce các obligations trước khi ghi business success. Nếu policy v12 bổ sung SoD/fresh MFA nhưng app vẫn chạy rule v11, log policy version giúp xác định nguồn drift; log reauth/approval references giúp giải thích việc nghĩa vụ đã được thực hiện hay chưa.

Không log password, OTP, recovery code, WebAuthn raw assertion hay session cookie; chỉ lưu **assurance class, verification reference và status** đủ cho audit, có quyền truy cập phù hợp.

## 16. TypeScript: kiểu dữ liệu policy identity và decision evidence

Một thiết kế typed có thể tách policy snapshot identity khỏi dữ liệu request và log outcome:

```ts
type DecisionEffect =
  | "Permit"
  | "Deny"
  | "NotApplicable"
  | "Indeterminate";

type PolicyIdentity = Readonly<{
  policySetId: string;
  revision: number;
  digest: string;
  publisherId: string;
  evaluatorVersion: string;
  combiningAlgorithm: string;
}>;

type AuthorizationFacts = Readonly<{
  membership: { scope: string; revision: number } | null;
  acl: { scope: string; revision: number } | null;
  tenant: { scope: string; revision: number } | null;
  resource: { tenantId: string; resourceId: string; version: number };
  consistency: "strong" | "bounded" | "eventual" | "unknown";
  snapshotEvidenceRef: string | null;
}>;

type DecisionEvidence = Readonly<{
  decisionId: string;
  effect: DecisionEffect;
  reasonCode: string | null;
  evaluatedPolicy: PolicyIdentity | null;
  matchedRuleIds: readonly string[];
  facts: AuthorizationFacts | null;
  obligations: readonly string[];
  evaluatedAtIso: string;
  decisionSource: "EVALUATED" | "CACHE";
  originDecisionId: string | null;
  originPolicy: PolicyIdentity | null;
}>;

type VerifiedPrincipal = Readonly<{
  principalId: string;
  effectiveHumanId: string | null;
  sessionRef: string | null;
  active: boolean;
}>;

type VerifiedWorkload = Readonly<{
  serviceId: string;
  deploymentId: string;
  instanceId: string;
}>;

type VerifiedResource = Readonly<{
  id: string;
  type: "invoice" | "document" | "tenant" | "membership";
  tenantId: string;
  version: number;
}>;

type AuthzRequest = Readonly<{
  actor: VerifiedPrincipal;
  workload: VerifiedWorkload;
  action: "invoice:approve";
  resource: VerifiedResource;
  assuranceRef: string | null;
  requestId: string;
  correlationId: string;
}>;
```

**Giới hạn:** Những kiểu này chỉ diễn đạt contract **sau khi xác minh**. Network JSON, broker message hoặc client header ban đầu phải là `unknown` và được parse/validate. Một `PolicyIdentity` do caller gửi không trở thành đáng tin vì TypeScript type annotation.

### Nguồn của từng trường

| Trường | Nguồn tin cậy |
| --- | --- |
| `actor.principalId/sessionRef` | Authentication middleware/session authority |
| `workload.serviceId/instanceId` | Verified workload identity/deployment metadata |
| `resource.tenantId/version` | Authoritative resource store |
| `evaluatedPolicy` | Immutable snapshot handle của engine/PDP |
| `facts.membership/acl/tenant` | PIP receipts/revisions gắn với evaluation |
| `matchedRuleIds` | Policy evaluator trace ở mức cho phép |
| `decisionId/effect/reasonCode` | PDP/authorization service |
| `requestId/correlationId` | Trusted server request context (được tạo/normalize) |
| `originPolicy` | Cached entry mang evidence của decision gốc |

## 17. TypeScript: giữ immutable snapshot trong suốt evaluation

Trong hệ thống có hot-reload, lỗi thường gặp:

```ts
// PHẢN MẪU: version lấy sau khi engine đã đổi snapshot.
const allow = await policyEngine.evaluate(request);
const policyVersion = policyEngine.activeRevision;
await logger.info({ allow, policyVersion });
```

Timeline: engine bắt đầu evaluate với v17; trong lúc `await`, process chuyển active pointer sang v18; logger sau đó đọc `activeRevision=18`. Log nói v18 nhưng decision được tính theo v17.

Một API đúng hơn:

```ts
type CompiledSnapshot = Readonly<{
  identity: PolicyIdentity;
  compiledRules: Readonly<unknown>;
}>;

type PolicyEngine = {
  acquireSnapshot(policySetId: string): Promise<CompiledSnapshot>;
  evaluateWithSnapshot(
    snapshot: CompiledSnapshot,
    input: AuthzRequest
  ): Promise<{
    effect: DecisionEffect;
    reasonCode: string | null;
    matchedRuleIds: readonly string[];
    facts: AuthorizationFacts;
    obligations: readonly string[];
  }>;
};

async function evaluateWithImmutableEvidence(
  engine: PolicyEngine,
  input: AuthzRequest
): Promise<DecisionEvidence> {
  const snapshot = await engine.acquireSnapshot(
    "invoice-authorization"
  );

  // Snapshot được giữ nguyên xuyên suốt evaluate; hot-reload
  // chỉ làm thay đổi pointer cho request tiếp theo.
  const result = await engine.evaluateWithSnapshot(snapshot, input);

  return {
    decisionId: trustedIds.nextDecisionId(),
    effect: result.effect,
    reasonCode: result.reasonCode,
    evaluatedPolicy: snapshot.identity,
    matchedRuleIds: result.matchedRuleIds,
    facts: result.facts,
    obligations: result.obligations,
    evaluatedAtIso: trustedClock.nowIso(),
    decisionSource: "EVALUATED",
    originDecisionId: null,
    originPolicy: null
  };
}
```

**Điểm bắt buộc của implementation:** `snapshot.identity` phải gắn **chính compiledRules đã chạy**, không chỉ là metadata của bundle đang staged. Nếu một evaluator gọi sang service/feature flag khác, evidence phải phản ánh dependency đó hoặc tuyên bố phạm vi không tái hiện được. `evaluatedAtIso` là timestamp do server ghi; có thể cần thời điểm bắt đầu/kết thúc evaluate nếu latency lớn.

## 18. TypeScript: hợp đồng audit event cho phiên bản policy

Không nên dùng một `console.log(JSON.stringify(context))` chứa tất cả request/PIP attributes. Nên tạo DTO đã kiểm scope:

```ts
type PolicyVersionAuditEvent = Readonly<{
  schemaVersion: 1;
  eventType: "AUTHZ_DECISION";
  auditEventId: string;
  decisionId: string;
  requestId: string;
  correlationId: string;
  actorRef: string;
  effectiveHumanRef: string | null;
  workloadId: string;
  instanceId: string;
  tenantId: string;
  action: string;
  resourceType: string;
  resourceId: string;
  resourceVersion: number;
  effect: DecisionEffect;
  reasonCode: string | null;
  evaluatedPolicy: PolicyIdentity | null;
  originPolicy: PolicyIdentity | null;
  decisionSource: "EVALUATED" | "CACHE";
  originDecisionId: string | null;
  factRevisions: AuthorizationFacts | null;
  obligations: readonly string[];
  occurredAtIso: string;
}>;

function buildPolicyVersionAuditEvent(
  input: AuthzRequest,
  evidence: DecisionEvidence
): PolicyVersionAuditEvent {
  return Object.freeze({
    schemaVersion: 1,
    eventType: "AUTHZ_DECISION",
    auditEventId: trustedIds.nextAuditId(),
    decisionId: evidence.decisionId,
    requestId: input.requestId,
    correlationId: input.correlationId,
    actorRef: input.actor.principalId,
    effectiveHumanRef: input.actor.effectiveHumanId,
    workloadId: input.workload.serviceId,
    instanceId: input.workload.instanceId,
    tenantId: input.resource.tenantId,
    action: input.action,
    resourceType: input.resource.type,
    resourceId: input.resource.id,
    resourceVersion: input.resource.version,
    effect: evidence.effect,
    reasonCode: evidence.reasonCode,
    evaluatedPolicy: evidence.evaluatedPolicy,
    originPolicy: evidence.originPolicy,
    decisionSource: evidence.decisionSource,
    originDecisionId: evidence.originDecisionId,
    factRevisions: evidence.facts,
    obligations: evidence.obligations,
    occurredAtIso: evidence.evaluatedAtIso
  });
}
```

**Lưu ý:** `Object.freeze` chỉ giúp giảm vô tình sửa object trong process, không phải bằng chứng bất biến chống DBA/attacker. Logger phải kiểm schema/type, size, provenance và redaction; nếu `facts` có raw PIP data, chỉ đưa **revision references được phép** thay vì nguyên context. Trường `actorRef` có thể vẫn là dữ liệu cá nhân; việc lưu/xem phải có policy.

## 19. TypeScript: PEP dùng decision và ghi outcome riêng

Ví dụ backend kiểm `invoice:approve`:

```ts
// Pseudocode: các dependency authn, repo, PDP và audit là
// service abstractions cần triển khai, không phải thư viện sẵn có.
async function approveInvoice(req: Request, reply: Reply) {
  const requestId = trustedIds.requestId();
  const actor = await authentication.verifyRequest(req);
  if (!actor?.active) {
    await securityAudit.recordAuthnRejection(requestId);
    return reply.status(401).send({ error: "UNAUTHENTICATED" });
  }

  const invoiceId = parseInvoiceId(req.params.invoiceId);
  if (!invoiceId) {
    return reply.status(404).send({ error: "NOT_FOUND" });
  }

  let resource: VerifiedResource | null;
  let evidence: DecisionEvidence;
  try {
    resource = await invoiceRepository.loadVerifiedFacts(invoiceId);
    if (!resource || resource.tenantId !== req.params.tenantId) {
      // Không tiết lộ resource của tenant khác.
      return reply.status(404).send({ error: "NOT_FOUND" });
    }

    const context: AuthzRequest = {
      actor,
      workload: await workloadIdentity.currentVerified(),
      action: "invoice:approve",
      resource,
      assuranceRef: await assurance.currentReference(actor),
      requestId,
      correlationId: trustedIds.correlationId(req)
    };

    evidence = await pdp.evaluateWithEvidence(context);
    const auditEvent = buildPolicyVersionAuditEvent(context, evidence);
    await mandatoryAuthzAudit.appendAndConfirm(auditEvent);

    // Validated requirement do control plane/authority cung cấp;
    // không nhận trực tiếp từ x-policy-version client header.
    const requirement = await policyAuthority.requiredRevision({
      action: context.action,
      tenantId: context.resource.tenantId,
      resourceId: context.resource.id
    });

    if (!policyEvidenceMeetsRequirement(evidence, requirement)) {
      await mandatoryAuthzAudit.recordBlocked({
        decisionId: evidence.decisionId,
        requestId,
        reason: "POLICY_STALE_OR_UNVERIFIED"
      });
      return reply.status(503).send({
        error: "AUTHORIZATION_UNAVAILABLE"
      });
    }

    if (evidence.effect !== "Permit") {
      await mandatoryAuthzAudit.recordBlocked({
        decisionId: evidence.decisionId,
        requestId,
        reason: evidence.reasonCode ?? evidence.effect
      });
      return reply.status(evidence.effect === "Indeterminate" ? 503 : 403)
        .send({
          error: evidence.effect === "Indeterminate"
            ? "AUTHORIZATION_UNAVAILABLE" : "FORBIDDEN"
        });
    }

    // Ở đây cần satisfy các obligation bắt buộc; SoD, MFA,
    // tenant và membership freshness vẫn phải được enforce.
    const outcome = await invoiceCommands.approveWithGuards({
      actorId: actor.principalId,
      tenantId: resource.tenantId,
      invoiceId: resource.id,
      expectedInvoiceVersion: resource.version,
      authorityEvidence: evidence,
      requestId
    });

    if (!outcome.committed) {
      return reply.status(409).send({
        error: "AUTHORITY_OR_RESOURCE_CHANGED"
      });
    }

    return reply.status(200).send({
      data: { id: resource.id, status: "approved" },
      requestId
    });
  } catch (error) {
    // Phải phân biệt các lỗi trước và sau commit trong thực tế;
    // đừng retry mutation khi outcome không rõ.
    await operationalTelemetry.recordSafeFailure({
      requestId, category: classifyWithoutSecrets(error)
    });
    return reply.status(503).send({
      error: "AUTHORIZATION_OR_EXECUTION_UNAVAILABLE"
    });
  }
}
```

Đoạn code trên là **minh họa vị trí PEP và cấu trúc log**, không phải controller production. Đặc biệt:

- `policyEvidenceMeetsRequirement` phải kiểm **policySetId, issuer/digest, revision, evaluator compatibility, facts freshness và action scope**, không chỉ `revision >= required`.
- `mandatoryAuthzAudit.appendAndConfirm` phải dùng writer/transport đáng tin, không phải console fire-and-forget; chính sách cần quy định bắt buộc durability trước mutation ở mức nào.
- `approveWithGuards` phải enforce obligations, role/ACL/tenant/SoD/status/expiry và guard tại commit; log không thay control.
- `catch` chung có thể bắt lỗi **sau commit** rồi trả 503. Production phải tách trạng thái commit xác định/không xác định, dùng request ID/idempotency/reconciliation để tránh user retry tạo side effect thứ hai.
- Nhánh authentication/resource not found vẫn cần security attempt log phù hợp, nhưng **không được bịa evaluated policy version** nếu chưa chạy PDP.
- Nếu service không nhận được mandatory audit ACK, **không tiếp tục mutation** theo policy fail-closed; cần xử lý audit failure riêng không gây vòng lặp.

## 20. Đối chiếu evidence với yêu cầu freshness

Một kiểm tra phiên bản có thể cần:

```text
Required:
  policySet: invoice-authorization
  minimumActiveRevision: 18
  issuer: trusted-policy-control-plane
  allowedEvaluatorVersions: compatible-with-policy-18
  membershipMinRevision: org_a/Bob/81
  tenantMinRevision: org_a/26

Observed decision:
  policySet: invoice-authorization
  revision: 18
  digest: verified-digest
  evaluator: compatible
  membershipRevision: org_a/Bob/80

Result:
  POLICY_NOT_FRESH_ENOUGH -> no business Permit
```

**Không tự yêu cầu mọi action đều có strong consistency**; một UI hint ít rủi ro có thể dùng cache trong cửa sổ quy định. Nhưng nếu action nhạy cảm có policy fence, bản log phải giúp phân biệt:

- `REQUIRED_REVISION_NOT_MET`: policy definition quá cũ.
- `SOURCE_FACTS_STALE`: policy đúng nhưng PIP role/ACL chưa đủ mới.
- `INCONSISTENT_SNAPSHOT`: phiên bản các dependency không thể chứng minh cùng một snapshot.
- `POLICY_EVALUATOR_INCOMPATIBLE`: runtime không hiểu semantics rule.
- `POLICY_IDENTITY_UNTRUSTED`: digest/issuer/version evidence chưa xác minh.

### Audit về lỗi policy không nên thay đổi nghĩa của quyết định

Nếu PDP trả `Permit` nhưng PEP chặn vì policy dưới required revision, **không sửa decision effect gốc thành `Deny`**. Ghi `PDP_EFFECT=Permit` và **PEP enforcement `BLOCKED_STALE_POLICY`** riêng. Việc này giúp điều tra divergence giữa decision và enforcement mà không làm mất bằng chứng.

## 21. SQL: tách decision audit và business outcome

Một schema audit giản lược:

```sql
-- PostgreSQL minh họa; chưa có RLS/encryption/partition
-- hoặc mọi constraint cần thiết cho production.
CREATE TABLE authorization_decision_audit (
  audit_event_id UUID PRIMARY KEY,
  decision_id UUID NOT NULL UNIQUE,
  request_id TEXT NOT NULL,
  correlation_id TEXT NOT NULL,
  actor_ref TEXT NOT NULL,
  workload_id TEXT NOT NULL,
  tenant_id UUID NOT NULL,
  action TEXT NOT NULL,
  resource_type TEXT NOT NULL,
  resource_id UUID NOT NULL,
  resource_version BIGINT,
  decision_effect TEXT NOT NULL
    CHECK (decision_effect IN (
      'Permit', 'Deny', 'NotApplicable', 'Indeterminate'
    )),
  decision_source TEXT NOT NULL
    CHECK (decision_source IN ('EVALUATED', 'CACHE')),
  policy_set_id TEXT,
  policy_revision BIGINT,
  policy_digest TEXT,
  policy_evaluator_version TEXT,
  policy_combining_algorithm TEXT,
  source_revisions JSONB NOT NULL DEFAULT '{}'::jsonb,
  matched_rule_ids JSONB NOT NULL DEFAULT '[]'::jsonb,
  reason_code TEXT,
  evaluated_at TIMESTAMPTZ NOT NULL,
  recorded_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_authz_decision_scope_time
  ON authorization_decision_audit
    (tenant_id, action, recorded_at, audit_event_id);

CREATE INDEX idx_authz_decision_policy_version
  ON authorization_decision_audit
    (policy_set_id, policy_revision, recorded_at);
```

**Lưu ý:** `policy_revision` nullable **có chủ đích**, vì PDP có thể trả `Indeterminate` mà chưa có valid policy snapshot. Bảng này chỉ lưu **decision thật có decision ID**; nếu policy chưa tải và **không có PDP decision**, hãy lưu `AUTHZ_EVALUATION_FAILED`/attempt event ở luồng security audit riêng với `decisionId=null`, không bịa ID của PDP hay ghi `decision_source='EVALUATED'`. Với `decision_source='CACHE'` nên lưu origin decision/policy references ở cột riêng hoặc trong typed linked record; schema trên chỉ tập trung vào bảng nền, không tự mô tả đầy đủ cached decision. Trong production cần thêm id namespace/issuer, event schema version, FK/uniqueness/idempotency, partitioning, integrity, ownership và query access control.

### Tách outcome

```sql
CREATE TABLE authorization_enforcement_outbox (
  event_id UUID PRIMARY KEY,
  decision_id UUID NOT NULL,
  request_id TEXT NOT NULL,
  tenant_id UUID NOT NULL,
  action TEXT NOT NULL,
  resource_id UUID NOT NULL,
  business_tx_ref TEXT,
  enforcement_outcome TEXT NOT NULL,
  resource_version_after BIGINT,
  event_json JSONB NOT NULL,
  recorded_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  published_at TIMESTAMPTZ
);
```

Một `AUTHZ_DECISION` có thể xảy ra và bị chặn mà **không có business transaction**. `authorization_enforcement_outbox` cho mutation thành công cần ghi trong cùng transaction với business update (hoặc cơ chế atomic-equivalent đã chứng minh), không ghi `COMMITTED` từ response controller trước commit.

## 22. SQL: quyết định Permit nhưng transaction conflict

```sql
BEGIN;

-- Decision/PDP đã có evidence và đạt freshness requirement.
-- Business operation phải kiểm lại điều kiện mutable theo
-- consistency model đã cam kết: membership, tenant, SoD,
-- status, amount, MFA và explicit deny khi cần.

UPDATE invoices
SET status = 'approved',
    approved_by = :verified_actor_id,
    version = version + 1
WHERE tenant_id = :verified_tenant_id
  AND id = :invoice_id
  AND status = 'submitted'
  AND version = :expected_invoice_version
  AND creator_id <> :verified_actor_id
RETURNING id, version;

-- Application MUST check exactly one row returned.
-- If zero: ROLLBACK, record noncommitted conflict
-- in a separate trusted audit flow.

INSERT INTO authorization_enforcement_outbox (
  event_id, decision_id, request_id, tenant_id,
  action, resource_id, business_tx_ref,
  enforcement_outcome, resource_version_after, event_json
) VALUES (
  :new_event_id, :trusted_decision_id, :request_id,
  :verified_tenant_id, 'invoice:approve', :invoice_id,
  :business_tx_reference, 'BUSINESS_COMMITTED',
  :updated_invoice_version, :server_generated_redacted_json
);

COMMIT;
```

Đây là **pseudocode SQL**, không được chạy nguyên xi: `:parameters` và kiểm tra application nằm ngoài SQL. Nguồn membership/ACL có thể ở database khác; `UPDATE invoices` **không tự khóa/kiểm được revoke xảy ra ở Identity DB**. Nếu yêu cầu không commit sau revoke, phải có authority consistency guard/coordination thực sự. Quan trọng với bài này là **outcome record tham chiếu đúng `decisionId` và policy identity đã dùng**, không suy policy mới nhất khi xử lý outbox.

## 23. Khi decision log được ghi ngoài business transaction

Thường có hai luồng audit:

```mermaid
flowchart TD
  A["Trusted request context"] --> B["PDP evaluates with versioned snapshot"]
  B --> C["Durable AUTHZ_DECISION journal"]
  B --> D["PEP validates obligations/freshness"]
  D -->|Deny/Indeterminate| E["BLOCKED outcome security audit"]
  D -->|Permit| F["Business transaction"]
  F -->|Rollback| G["CONFLICT_NOT_COMMITTED audit"]
  F -->|Commit| H["Business update + outbox COMMITTED atomic"]
  H --> I["Outbox publisher with retry"]
  I --> J["Audit sink + reconciliation"]
  C --> J
  E --> J
  G --> J
```

**Không có một transaction phân tán mặc định** giữa decision journal, business DB và external sink. Vì thế log có thể xuất hiện trễ hoặc sai thứ tự. Hệ thống cần correlation/causation/decision ID, durability contract, dedupe, retry và reconciliation để nói rõ sự kiện nào là evidence đã ghi, sự kiện nào vẫn pending.

Nếu policy yêu cầu **audit mandatory trước khi high-risk mutation**, PEP không thực thi khi không thể xác nhận mức durability đã cam kết. **Sink bị chậm** khác với **log bị mất**; outbox record đã commit cục bộ có thể là mốc durability được policy chấp nhận, nhưng không được tự tuyên bố sink WORM từ xa đã nhận.

## 24. Query lịch sử: phiên bản nào cho phép action?

Ví dụ truy vấn scoped (giả định caller đã được cấp quyền kiểm toán):

```sql
SELECT
  recorded_at,
  decision_id,
  actor_ref,
  action,
  resource_id,
  decision_effect,
  policy_set_id,
  policy_revision,
  policy_digest,
  reason_code
FROM authorization_decision_audit
WHERE tenant_id = :authorized_tenant_id
  AND action = 'invoice:approve'
  AND recorded_at >= :time_from
  AND recorded_at < :time_to
ORDER BY recorded_at, decision_id
LIMIT :validated_page_size;
```

Truy vấn sâu hơn có thể tìm divergence:

```sql
-- Ví dụ để điều tra, KHÔNG tự kết luận có lỗ hổng.
SELECT workload_id,
       policy_set_id,
       policy_revision,
       decision_effect,
       COUNT(*) AS observations
FROM authorization_decision_audit
WHERE tenant_id = :authorized_tenant_id
  AND action = 'invoice:approve'
  AND recorded_at >= :rollout_time_from
  AND recorded_at < :rollout_time_to
GROUP BY workload_id, policy_set_id, policy_revision, decision_effect
ORDER BY policy_set_id, policy_revision, workload_id;
```

Đây là **bằng chứng về sự phân bố decision**, không chứng minh ngay rằng instance nào vi phạm policy. `Deny` nhiều hơn có thể do mix request khác nhau, dữ liệu ABAC/owner khác nhau hoặc rollout intentionally staged. Để chứng minh skew bug, phải nối đúng principal/action/resource/context, required revision và outcome.

### Lưu ý quyền tra cứu

`tenant_id = :authorized_tenant_id` phải do **PEP xác minh**, không lấy nguyên từ query param. Khi auditor có case được phân công ở nhiều tenant, dùng policy scopes/case ID tương ứng. Counts, facets, pagination, export và file download cũng phải được scope đúng; không cho tenant A suy dữ liệu tenant B qua thống kê version.

## 25. Audit policy release: ai đã phát hành policy version?

Decision log cho biết engine đã evaluate gì; policy registry/PAP cần một luồng audit khác:

```json
{
  "eventType": "POLICY_RELEASE_ACTIVATED",
  "policySetId": "invoice-authorization",
  "revision": 18,
  "digest": "sha256:<verified-immutable-artifact>",
  "changeRequestRef": "policy-review-141",
  "initiatorRef": "user_policy_owner",
  "approverRef": "user_security_reviewer",
  "effectiveAt": "2026-11-28T10:00:00Z",
  "publisherWorkload": "policy-control-plane",
  "outcome": "ACTIVATED_AT_AUTHORITY"
}
```

**ACTIVATED_AT_AUTHORITY không đồng nghĩa mọi instance đã apply.** Nên có thêm:

- `POLICY_BUNDLE_PUBLISHED`: artifact phát hành với issuer/digest.
- `POLICY_BUNDLE_STAGED`: instance đã tải và validate.
- `POLICY_BUNDLE_ACTIVATED`: instance chuyển active pointer.
- `POLICY_INSTANCE_READINESS`: version watermark theo instance/region.
- `POLICY_REVISION_FENCE_CHANGED`: required minimum revision thay đổi.
- `POLICY_RELEASE_ROLLED_FORWARD`: rollback semantics thông qua revision mới.

Liên kết policy release audit với decision audit cho phép trả lời: **policy v18 đã được phê duyệt chưa; instance nào nhận được; decision lỗi đến từ v17 hay v18?**

## 26. Rollout và rollback: tránh version skew không quan sát được

Quy trình minh họa:

```text
1. PAP phê duyệt policy v18 và lưu immutable bundle/digest.
2. Distributor đưa bundle tới các instance, ghi STAGED/VALIDATED.
3. Engine atomically activates v18 cho requests mới.
4. Control plane cập nhật required revision fence theo rollout policy.
5. Metrics phát hiện instance vẫn dùng v17 hoặc mismatched digest.
6. Nếu cần rollback semantics, phát hành bundle v19 đã phê duyệt.
```

### Một activation không diễn ra đồng thời trên mọi PEP

Giữa bước 3 và 4, hoặc khi mạng phân vùng, service có thể khác version. Log của **từng decision** và log readiness của instance là hai nguồn khác nhau. Không được “nội suy” rằng request từ instance `invoice-2` đã dùng v18 chỉ vì heartbeat cuối cùng báo v18; request có thể đang dùng snapshot v17 được giữ lại trước activation.

### Version number không nên là feature flag tùy ý

Nếu policy `v18` bật rule SoD theo tenant flag `sod_enabled`, thì hiệu lực thực tế còn phụ thuộc **flag definition/version và giá trị đã evaluate**. Log cần một evidence reference của flag/tenant config, không chỉ số bundle v18. Cùng policy v18 và cùng actor có thể ra outcome khác nhau do ABAC context/resource; điều đó không tự là inconsistency bug.

## 27. Log policy version trong event-driven worker

Trường hợp:

```text
10:00 API enqueues ApproveInvoiceCommand (policy v17)
10:01 Policy v18 activated, thêm deny-self-approval
10:02 Worker executes command under policy v18
```

Audit nên phân biệt:

| Stage | Version cần ghi | Ý nghĩa |
| --- | --- | --- |
| API preflight/enqueue | policy đã evaluate lúc enqueue | Có được chấp nhận command vào queue không |
| Worker consume/authenticate | workload/producer authorization policy | Worker có được consume/xử lý loại command không |
| Worker business PEP | policy **đã evaluate tại execute/commit** | Có được thực hiện action mới hay không |
| DB business outcome | decision ID + policy version của execution | Có commit không |
| Domain event consumer | policy cho downstream action | Consumer được đọc/gửi/xuất gì |

Một command là **yêu cầu hành động chưa thực hiện**; nếu policy đòi reauthorization tại execute thì worker không được tái dùng `Permit` v17 từ lúc enqueue. Domain event `InvoiceApproved` ghi lại một business commit đã xảy ra hợp lệ theo policy tại **thời điểm gốc**; consumer không reauthorize lịch sử theo role hiện tại của actor một cách máy móc, nhưng phải kiểm quyền cho downstream action của chính mình.

### Provenance trong message

Event có thể chứa `policyVersion`, `decisionId`, `causationId` nhưng những field đó chỉ đáng tin khi producer/event store và tính toàn vẹn **được xác minh**. Không nhận một message JSON `"policyVersion":18, "authorized":true` làm bằng chứng action được phép. Worker audit phải ghi **workload identity thực**, actor gốc, tenant/resource/action và decision tại execution.

## 28. Multi-tenant và object-level: version đúng scope

Một SaaS có thể dùng:

```text
Global policy: invoice-authorization@18
Tenant override:
  org_a invoice-limit@4
  org_b invoice-limit@7
Resource ACL:
  org_a/invoice_a7 revision 42
```

Hai request cùng global revision 18 vẫn có thể khác outcome do tenant policy/ACL. Log đủ để điều tra cần ghi:

```json
{
  "tenantId": "org_a",
  "resource": { "type": "invoice", "id": "invoice_a7", "version": 17 },
  "effectivePolicy": {
    "manifestDigest": "sha256:<effective-policy-closure>",
    "components": [
      { "policySetId": "invoice-authorization", "revision": 18 },
      { "policySetId": "org_a/invoice-limit", "revision": 4 }
    ]
  },
  "permissionFacts": {
    "membershipRevision": "org_a/Bob/81",
    "resourceAclRevision": "org_a/invoice_a7/42"
  }
}
```

**Không chép nguyên tenant overrides hay danh sách ACL vào mọi log**. References/revisions có thể đủ nếu bản gốc được lưu có quyền truy cập phù hợp để tái hiện. Nếu system không có **effective manifest**, không được đặt `manifestDigest` giả; ghi từng component thật sự được evaluator dùng và nêu hạn chế.

## 29. Khi policy được hardcode trong ứng dụng

Một service có rule:

```ts
if (actor.tenantId === resource.tenantId &&
    actor.role === "finance_manager") {
  // allow
}
```

Không có policy bundle riêng thì ghi `policyVersion=null` một cách vô tư khiến khó điều tra. Có thể:

- Định danh rule `inline-invoice-approve`, gắn application build/commit SHA và evaluator/module revision **đã thực sự chạy**.
- Chuyển rule thành policy artifact có version/digest khi kiến trúc cho phép.
- Ghi rõ `policySource="INLINE_CODE"`, `codeRevision` và `ruleId` thay vì giả làm bundle.
- Bảo đảm SBOM/deployment metadata và source artifact có thể được giữ đủ lâu cho điều tra.

**Application build chỉ thay policy version khi policy thực sự đóng gói trong chính artifact đó và contract chứng minh mapping.** Nếu app có hot-reload config, build ID không thể thay version của config đã evaluate.

## 30. Bảo mật log policy version: ít dữ liệu, đủ bằng chứng

Decision logs cần lưu đủ để điều tra nhưng không nên trở thành nơi chứa toàn bộ hồ sơ định danh:

| Nên ghi có kiểm soát | Không nên ghi nguyên văn |
| --- | --- |
| Policy set ID, revision, digest, evaluator version | Private key/signing key, admin token để tải policy |
| Decision ID, effect, reason code allowlist | Full raw PIP attributes, credential/session token |
| Tenant/resource reference theo scope | Toàn bộ resource content, file export, private notes |
| Principal reference hoặc keyed pseudonym | Password, OTP, recovery code, raw WebAuthn assertion |
| Fact revision references | Danh sách role/ACL nhạy cảm đầy đủ không cần thiết |
| Snapshot evidence reference | Email/số tài khoản ngân hàng chưa mask |
| Enforcement outcome, transaction/outbox ID | Request body/response body nguyên văn |
| Trusted timestamp, workload identity | Header `Authorization` hoặc cookie |

### Có phải digest là dữ liệu không nhạy cảm?

Digest của **policy artifact** không tự lộ toàn bộ rule, nhưng có thể giúp suy ra deploy/feature hoặc kết hợp dữ liệu khác. **Policy source và matched rule IDs** có thể tiết lộ logic phát hiện gian lận hoặc danh sách đối tượng nhạy cảm. Cần policy đọc log phân tầng: operator xem summary; security engineer/auditor có case và quyền phù hợp mới tra rule trace/manifest chuyên sâu.

### Pseudonymization không biến dữ liệu thành vô danh tuyệt đối

`actorRef` hoặc keyed hash vẫn có thể liên kết hành động của cùng principal, do đó cần quyền truy cập, retention, encryption và mục đích xử lý rõ. Không ghi raw session ID; nếu cần correlation phiên, dùng opaque reference hoặc keyed digest do server tạo với khóa được quản lý riêng.

## 31. Log injection, schema validation và integrity

Một attacker có thể gửi tên tài nguyên:

```text
invoiceName = "invoice_a7\npolicyVersion=99 effect=Permit"
```

Nếu logger nối chuỗi `"User " + name + " policyVersion=" + version`, dòng mới của attacker có thể trông như log khác. Cách phòng:

1. **Structured event** với schema cố định, serializer escape chính xác.
2. `eventType`, `effect`, `action`, `policyVersion` đến từ server allowlist/typed values.
3. Không lấy reason/error từ exception raw có thể chứa query/secret; map sang **reason code**.
4. Giới hạn độ dài và ký tự control của identifier/metadata hiển thị.
5. Khi dashboard render log, escape HTML đúng context để tránh stored XSS.
6. Chống trùng `decisionId` và phát hiện cùng ID nhưng payload khác.
7. Writer xác thực bằng workload identity; log ingestion kiểm schema và provenance.
8. Có append-only/tamper-evident storage, quyền truy cập tách biệt khi risk yêu cầu.

### Hash chain và WORM không tự chứng minh decision đúng

Hash chain giúp phát hiện sửa/xóa event **nếu checkpoint/root hash được neo ở trust domain độc lập**. Nếu cùng administrator sửa được event và root hash thì có thể tính lại chain. WORM hạn chế thay đổi sau ghi, nhưng không bảo đảm engine đã log đúng revision ngay từ đầu. Cần test capture policy snapshot và reconciliation với artifact registry/outbox.

### Retention và deletion

Retention phải dựa trên rủi ro, nhu cầu audit và yêu cầu pháp lý có thể áp dụng; **không bịa một thời hạn chung**. Có policy legal hold, archival, key rotation, access logging và lifecycle deletion khi được phép. Việc cấu hình retention/xóa audit cũng là action có phân quyền, có thể yêu cầu SoD/reauth và audit riêng.

## 32. Quan sát policy drift với metrics và alerts

Không dùng labels có cardinality cao (như principalId/resourceId) trong time-series metrics thông thường. Metrics phù hợp hơn:

| Metric ví dụ | Mục đích |
| --- | --- |
| `authz_policy_evaluated_revision{service,region,policy_set}` | Phân bố revision thực được dùng |
| `authz_policy_required_revision{policy_set,action_class}` | Revision fence mong đợi |
| `authz_policy_version_mismatch_total` | Số decision khác revision yêu cầu |
| `authz_decision_total{effect,action_class,policy_set}` | Theo dõi Permit/Deny/Indeterminate |
| `authz_stale_cache_block_total` | Cached decisions bị chặn vì stale |
| `authz_policy_bundle_digest_conflict_total` | Cùng revision khác digest hoặc issuer sai |
| `authz_policy_load_failure_total` | Bundle không load/compile/verify được |
| `authz_fact_revision_lag` | Membership/ACL/tenant facts cũ |
| `authz_commit_guard_conflict_total` | PDP Permit nhưng commit guard chặn |
| `audit_decision_delivery_lag_ms` | Độ trễ đưa audit vào sink |
| `authz_decision_missing_evidence_total` | Decision thiếu policy identity hoặc facts cần thiết |

Các tên metric là minh họa, không phải chuẩn dùng chung. **Metrics nói trạng thái tổng hợp, decision log nói sự kiện cụ thể.** Một gauge báo active v18 không chứng minh mọi request dùng v18; metrics không thể thay `evaluatedPolicy` trong audit record.

### Alert có ngữ cảnh

Một alert “service dùng v17 dưới required v18” nên đưa:

- Policy set và action class, không leak raw resource.
- Workload/region/instance identifiers đã xác minh.
- Required revision, evaluated revision và nếu cần digest.
- Số request affected và cửa sổ đo.
- Decision IDs/correlation references để điều tra.
- Mức độ: high-risk `Permit` dưới fence thường ưu tiên hơn một UI cache stale deny.

Không tự động tạo một alert cho **mọi Deny**: một Deny đúng policy có thể là hành vi mong đợi. So sánh với rollout status, traffic mix, feature flags và facts revisions để phân biệt thay đổi hợp lệ với lỗi.

## 33. Reproduce một quyết định quá khứ: cần nhiều hơn revision

Câu hỏi: “Vì sao Bob được `Permit` lúc 10:00?” Để tái hiện đáng tin cần:

1. Chính xác **policy artifact/manifest** đã evaluate (digest, revision, issuer, combining rules).
2. **Evaluator version/semantics**, bao gồm thư viện helpers và rule evaluation mode.
3. Subject/workload/action/resource/tenant context đã xác minh ở thời điểm đó.
4. Role, grant, ACL, resource, tenant, assurance/risk facts đã thực sự được sử dụng, với provenance/revisions hoặc snapshot evidence.
5. Thời điểm và điều kiện phụ thuộc vào thời gian; nguồn clock và trust assumptions.
6. External PDP/PIP behavior, feature flags, risk scoring hoặc override có version phù hợp.
7. Cache hit/source/expiry, obligations được PEP thực thi hay bỏ qua.
8. Transaction outcome/business state tại commit, có thể khác snapshot quyết định.

Nếu PIP không giữ lịch sử membership hoặc risk score cũ, **không thể tái hiện hoàn hảo chỉ từ `policyRevision=18`**. Audit nên ghi rõ `REPRODUCIBILITY=PARTIAL` hoặc có evidence reference tới snapshot được bảo vệ; không tự tưởng tượng các facts lịch sử từ giá trị hiện tại.

### Replay không đồng nghĩa quyền thực thi

Một hệ thống forensic có thể **replay decision theo dữ liệu lịch sử ở chế độ read-only/shadow**. Không được từ replay result `Permit` mà thực thi lại business action. Replay cần phân quyền riêng, không lộ raw PII, không gây side effect, và phải audit người truy cập bằng chứng.

## 34. Thiết kế kiểm thử: đo đúng policy đã evaluate

Một test tích hợp phải có **positive control**: với v17, Bob có role và invoice đúng tenant/đủ điều kiện, request có thể `Permit` theo policy v17; với v18, cùng principal và invoice do Bob tạo bị `Deny` theo rule SoD. Nếu cả hai đều `Deny` vì fixture sai, test version chỉ giả thành công.

Các nhóm test:

- **Policy evaluator unit:** rule và combining semantics đúng giữa v17/v18.
- **Version-capture contract:** engine trả identity của **snapshot nó dùng**, kể cả hot reload giữa evaluate và log.
- **PEP integration:** log version, effect, enforcement outcome và business commit đúng.
- **Cache tests:** origin version, stale invalidation, actor/tenant/action/resource binding.
- **Distributed rollout:** gateway, service, worker dùng revision khác nhau; mỗi decision log đúng nguồn.
- **Fault injection:** bundle load lỗi, remote PDP timeout, PIP stale, audit sink unavailable.
- **Privacy/security:** không ghi token/password/raw attributes và không bị log injection.
- **Reconciliation:** audit outcome khớp business DB/outbox, không tạo success event trước commit.

## 35. TypeScript tests: hot reload và policy version

Giả mã Vitest/Jest-style, với `fixture` và `api` là hạ tầng kiểm thử của dự án:

```ts
test("policy version in log equals the snapshot actually evaluated",
  async () => {
    await fixture.activatePolicy("invoice-authorization", 17);
    await fixture.seedInvoice({
      tenantId: "org_a",
      id: "invoice_a7",
      creatorId: "user_bob",
      status: "submitted"
    });
    await fixture.grantRole(
      "user_bob", "finance_manager", "org_a"
    );

    // Pause ngay sau khi evaluator acquire snapshot v17.
    const gate = await fixture.pausePdpAfterSnapshotAcquisition();
    const request = api.approveInvoice({
      as: "user_bob",
      tenantId: "org_a",
      invoiceId: "invoice_a7"
    });

    await gate.waitUntilSnapshotAcquired(17);
    await fixture.activatePolicy("invoice-authorization", 18);
    await gate.resume();
    const response = await request;

    const evidence = await fixture.decisionForRequest(response.requestId);
    expect(evidence.evaluatedPolicy.revision).toBe(17);
    expect(evidence.evaluatedPolicy.digest).toBe(
      await fixture.policyDigest("invoice-authorization", 17)
    );

    // Enforcement/fence có thể chặn stale v17; không bắt buộc
    // business Permit chỉ vì evaluator trả Permit theo v17.
    expect(["BLOCKED_STALE_POLICY", "COMMITTED", "CONFLICT"])
      .toContain(await fixture.enforcementOutcome(response.requestId));
  }
);
```

**Điểm cần xét:** Nếu policy `requiredRevision=18` đã có hiệu lực trước commit, outcome `COMMITTED` là **thất bại bảo mật** theo consistency contract tương ứng. Test ở trên chỉ minh họa kiểm **capture version**, không xác định fence activation timing. Một test riêng phải cố định mốc required fence để khẳng định không có commit dưới revision cũ.

### Kiểm thử version fence

```ts
test("sensitive action never commits using policy below required fence",
  async () => {
    await fixture.resetInvoice(
      "org_a", "invoice_a7", "submitted", "user_bob"
    );
    await fixture.grantRole(
      "user_bob", "finance_manager", "org_a"
    );
    await fixture.setRequiredPolicyRevision({
      policySet: "invoice-authorization",
      tenantId: "org_a",
      action: "invoice:approve",
      minimumRevision: 18
    });
    await fixture.pinPdpReplica("invoice-pdp-replica-b", 17);

    const before = await fixture.readInvoice(
      "org_a", "invoice_a7"
    );
    const outboxBefore = await fixture.countOutbox(
      "org_a", "invoice_a7", "InvoiceApproved"
    );
    const response = await api.approveViaReplica({
      replica: "invoice-pdp-replica-b",
      as: "user_bob",
      tenantId: "org_a",
      invoiceId: "invoice_a7"
    });

    expect([409, 503]).toContain(response.status);
    const evidence = await fixture.decisionForRequest(response.requestId);
    expect(evidence.evaluatedPolicy.revision).toBe(17);
    expect(await fixture.enforcementOutcome(response.requestId))
      .toBe("BLOCKED_STALE_POLICY");
    expect(await fixture.readInvoice("org_a", "invoice_a7"))
      .toEqual(before);
    expect(await fixture.countOutbox(
      "org_a", "invoice_a7", "InvoiceApproved"
    )).toBe(outboxBefore);
  }
);
```

### Cache origin version

```ts
test("cache hit preserves original decision policy version", async () => {
  await fixture.createCachedPermit({
    actorId: "user_bob",
    tenantId: "org_a",
    action: "invoice:approve",
    invoiceId: "invoice_a7",
    policyRevision: 17,
    originDecisionId: "dec_17"
  });
  await fixture.activatePolicy("invoice-authorization", 18);

  const response = await api.requestDecisionFromCache({
    as: "user_bob",
    tenantId: "org_a",
    invoiceId: "invoice_a7"
  });
  const evidence = await fixture.decisionForRequest(response.requestId);
  expect(evidence.decisionSource).toBe("CACHE");
  expect(evidence.originDecisionId).toBe("dec_17");
  expect(evidence.originPolicy.revision).toBe(17);
  if (evidence.evaluatedPolicy !== null) {
    expect(evidence.evaluatedPolicy.revision).toBe(17);
  }
});
```

**Lưu ý:** Test fixture phải chủ động cho phép quan sát cache hit (kể cả khi PEP về sau chặn stale entry), không chỉ bật invalidation khiến request được evaluate lại. Nếu hệ thống dùng `evaluatedPolicy=null` cho cache hit và `originPolicy=v17`, assertion chỉ kiểm `originPolicy`; nếu hệ thống điền evaluatedPolicy từ origin, nó phải là v17. Không ép một mô hình log duy nhất cho mọi SDK; điều bắt buộc là **không giả rằng cache hit là fresh evaluation theo v18**.

## 36. TypeScript tests: Deny, missing policy và audit outcome

```ts
test("policy unavailable records no invented evaluated version", async () => {
  await fixture.makePolicyBundleUnavailable(
    "invoice-authorization"
  );
  const response = await api.approveInvoice({
    as: "user_bob",
    tenantId: "org_a",
    invoiceId: "invoice_a7"
  });

  expect(response.status).toBe(503);
  const event = await fixture.securityEventForRequest(response.requestId);
  expect(event.reasonCode).toBe("POLICY_NOT_LOADED");
  expect(event.evaluatedPolicy).toBeNull();
  expect(event.enforcementOutcome).toBe("BLOCKED_BEFORE_SIDE_EFFECT");
});

test("Permit then DB conflict does not log business COMMITTED", async () => {
  await fixture.seedValidApproverScenario();
  await fixture.forceResourceVersionConflictAfterPdp();

  const response = await api.approveInvoice({
    as: "user_bob",
    tenantId: "org_a",
    invoiceId: "invoice_a7"
  });
  expect(response.status).toBe(409);

  const decisions = await fixture.decisionsForRequest(response.requestId);
  expect(decisions.some(d =>
    d.effect === "Permit" && d.evaluatedPolicy !== null
  )).toBe(true);
  expect(await fixture.hasCommittedAuditEvent(response.requestId))
    .toBe(false);
});

test("cross-tenant Deny log does not leak resource details", async () => {
  await fixture.seedInvoice({
    tenantId: "org_b",
    id: "invoice_b9",
    creatorId: "user_lan",
    status: "submitted"
  });
  const response = await api.approveInvoice({
    as: "user_bob",
    tenantId: "org_b",
    invoiceId: "invoice_b9"
  });
  expect([403, 404]).toContain(response.status);
  expect(JSON.stringify(response.body)).not.toContain("user_lan");
  expect(await fixture.hasCrossTenantMutation()).toBe(false);
});
```

Đảm bảo fixture có **role đúng ở tenant A** để test tenant B thực sự kiểm isolation, không pass chỉ vì Bob chưa đăng nhập. Với test DB conflict, phải quan sát **có Permit gốc** trước conflict, chứ không chấp nhận `409` từ validation lỗi.

## 37. Ma trận kiểm thử Log policy version

| # | Kịch bản | Kỳ vọng |
| --- | --- | --- |
| 1 | PDP v17 evaluate Permit | Log evaluated v17, đúng digest |
| 2 | PDP v18 evaluate Deny SoD | Log evaluated v18 và rule ID deny |
| 3 | v17 và v18 same build với hot reload | Không ghi nhầm app build thành policy version |
| 4 | Active pointer đổi giữa evaluate và log | Log snapshot đã dùng, không đọc current pointer |
| 5 | Policy v18 staged nhưng v17 active | Log evaluated v17 |
| 6 | Gateway v18, service v17 | Hai decision records version riêng |
| 7 | Worker v18, API enqueue v17 | Hai decision records ở hai thời điểm |
| 8 | Policy set khác cùng revision số 18 | Không trộn namespace |
| 9 | Cùng policy revision, digest khác | Detect integrity/release conflict |
| 10 | Digest của bundle khác raw artifact thật | Reject bundle/evidence hoặc flag invalid |
| 11 | Bundle issuer không hợp lệ | Không coi version là trusted |
| 12 | Evaluator không tương thích policy rule | Indeterminate/blocked và reason đúng |
| 13 | Combining deny-overrides đổi version | Log đúng combining algorithm |
| 14 | Nhiều policy bundle con | Log effective manifest/components đã evaluate |
| 15 | Tenant override v4 cho org_a | Log đúng tenant policy component |
| 16 | Override org_b xuất hiện trong org_a request | Không dùng/log nhầm |
| 17 | Source membership rev80, required rev81 | Không Permit high-risk, log facts stale |
| 18 | Resource ACL rev42 đổi thành rev43 | Log đúng evaluated ACL revision |
| 19 | Policy v18 nhưng invoice status version stale | Log facts version và conflict |
| 20 | Role rev81 và invoice snapshot không nhất quán | Indeterminate hoặc consistency guard |
| 21 | Cache Permit từ v17, engine active v18 | OriginPolicy v17, không giả evaluate v18 |
| 22 | Cache Deny từ v17 trong policy v18 | Log origin v17, xử lý stale deny đúng SLA |
| 23 | Cache key thiếu tenant | Test cross-tenant leak phải fail |
| 24 | Cache key thiếu action | Không reuse `read` cho `approve` |
| 25 | Cache key thiếu resource/owner context | Không reuse BOLA decision |
| 26 | Cache expiry rồi PDP unavailable | Không fail-open bằng stale Permit |
| 27 | Cache invalidation event bị mất | Detect freshness requirement, không dùng quyền trái SLA |
| 28 | Policy required v18 nhưng evaluated v17 | PEP block trước mutation |
| 29 | Required revision do client tự gửi | Không coi là issuer authority |
| 30 | Token phiên có role claim cũ | Log fact revision, enforce current authority policy |
| 31 | PDP `Permit` nhưng PEP chặn obligation | Log Permit gốc + blocked enforcement |
| 32 | PDP `Deny` | Ghi version + reason, không side effect |
| 33 | PDP `NotApplicable` | Deny default; log policy scope |
| 34 | PDP `Indeterminate` | Fail closed và reason, không giả Permit |
| 35 | Policy bundle không load được | EvaluatedPolicy null, log error an toàn |
| 36 | Policy timeout sau một số rule | Không ghi policy identity giả; theo evaluator evidence contract |
| 37 | Reauth required theo v18 | Log obligation version, không raw OTP |
| 38 | SoD rule v18 ngăn self-approve | Log rule ID và không business commit |
| 39 | MFA đủ nhưng membership sai tenant | Deny theo business policy |
| 40 | Request đã bị gateway chặn | Không bịa service decision chưa xảy ra |
| 41 | Internal gRPC bypass gateway | Service PEP vẫn log/evaluate version |
| 42 | Policy v18 active một phần region | Instance/evaluated revision quan sát được |
| 43 | Rollback semantics từ v18 về v17 | Phát revision mới v19, audit rollout |
| 44 | Old policy update event đến sau v19 | Không tự downgrade |
| 45 | Policy bundle có chữ ký sai | Reject, log issuer/integrity failure |
| 46 | Feature flag thay đổi dưới cùng policy version | Log relevant config version/refs |
| 47 | Inline rule trong code | Log codeRuleId/build/commit theo contract |
| 48 | App build mới nhưng policy cũ | Không báo evaluated policy mới |
| 49 | Client khai `x-policy-version:99` | Không tin header |
| 50 | Malicious resourceName chèn newline | Structured logs không tạo event giả |
| 51 | Malicious `reasonCode=Permit` từ body | Server reason allowlist, không override |
| 52 | Log chứa access token/OTP | Test FAIL privacy |
| 53 | Log chứa raw PIP attributes nhạy cảm | Redact, references theo policy |
| 54 | Tenant admin A query logs B | Deny, không lộ counts/facets |
| 55 | Audit export không có permission | Deny và audit access attempt |
| 56 | Audit writer có quyền delete toàn log | Least privilege test FAIL |
| 57 | Audit event bị sửa, checkpoint độc lập | Tamper detection |
| 58 | Hash chain và root cùng attacker kiểm soát | Không tuyên bố chống sửa bảo đảm |
| 59 | PDP Permit nhưng DB rollback | Không log business COMMITTED |
| 60 | DB commit thành công, outbox publish trễ | Commit evidence còn bền vững |
| 61 | Outbox publish hai lần cùng event ID/digest | Sink dedupe idempotent |
| 62 | Cùng event ID nhưng khác payload | Integrity conflict/quarantine |
| 63 | Sink outage trước high-risk mutation có mandatory audit | Fail closed hoặc durability barrier đúng policy |
| 64 | Decision log delayed sau rollout | Ghi version tại evaluate, không dùng time ingest |
| 65 | Clock skew giữa PDP và PEP | Không tự suy revision order bằng timestamp |
| 66 | Aggregate version out-of-order trong worker | Reconcile/guard, không overwrite state |
| 67 | Domain event historic actor bị revoke sau commit | Không reauthorize quá khứ máy móc |
| 68 | Incident cần replay decision v17 | Snapshot evidence/limitations rõ, không tạo side effect |
| 69 | Required version v18 nhưng evaluator log v18, facts cũ | Không coi policy version đủ chứng minh freshness |
| 70 | Positive read/approve đúng version/role/resource/tenant | Log Permit và business outcome khớp DB |

### Kiểm chứng điều gì khi test kết thúc?

**Positive path:** Log gồm trusted evaluated policy identity/digest và đúng facts references; có result phù hợp policy; PEP/commit audit khớp database version/transaction nếu đã commit.

**Negative path:** Decision log có version hoặc `null` đúng khi chưa evaluate; Deny/Indeterminate/blocked outcome; **không có DB mutation, role grant, queue job, outbox success, export hoặc notification trái quyền**.

**Fault injection:** Delay, reorder, duplicate, crash và network partition không được khiến log giả v18 cho request evaluate v17 hoặc làm PEP fail-open khi thiếu chứng cứ.

## 38. Bài tập tình huống có lời giải

### Tình huống A — Log phiên bản hiện tại, không phải phiên bản đã dùng

Engine evaluate v17 lúc 10:00:00, rollout v18 lúc 10:00:01, logger đọc `activeRevision=18` lúc 10:00:02. Log nói `Permit@18`. Sai ở đâu?

**Lời giải:** Policy version bị lấy sau evaluation. Phải capture `snapshot.identity` từ immutable handle đã dùng, ghi `Permit@17`. Nếu required v18 đã có hiệu lực trước commit, PEP phải chặn theo freshness contract.

### Tình huống B — Policy đúng nhưng role stale

Identity DB đã revoke Bob rev81. PDP chạy policy v18 nhưng PIP còn rev80 nên `Permit`. Chỉ nhìn `policyVersion=v18` có kết luận quyền đúng được không?

**Lời giải:** Không. Cần kiểm membership revision/freshness và authority consistency; khi policy yêu cầu rev81, `Permit` trên rev80 không đủ. Log cả policy v18 và facts rev80, ghi PEP blocked/Indeterminate đúng.

### Tình huống C — Gateway và service khác rule

Gateway dùng `gateway-routes@7` và service dùng `invoice-authorization@18`. Developer gán `policyVersion=18` cho mọi span trong trace.

**Lời giải:** Sai. Mỗi decision có own namespace/revision/digest/effect. Correlation ID nối các decision, không làm chúng dùng chung policy.

### Tình huống D — Cache hit sau rollout

PDP đã active v18, nhưng cached Permit được tạo bởi v17. Logger đọc active v18 rồi ghi `policyVersion=18`.

**Lời giải:** Phải ghi `decisionSource=CACHE`, `originPolicy=v17` và cache validity; nếu v17 dưới minimum fence thì PEP block. Cache hit không phải evaluate lại.

### Tình huống E — Same revision, different digest

Hai PDP đều báo `invoice-policy@18` nhưng digest khác. Team nói “cùng v18 là đồng bộ”.

**Lời giải:** Có thể có artifact drift, publish conflict hoặc compromise. Phải xác minh publisher/digest/canonical bundle, quarantine/alert theo policy, không chỉ nhìn revision.

### Tình huống F — Rollback policy

Security khôi phục semantics v17 sau khi v18 gây lỗi, bằng cách cho worker nhận lại message `ActivateRevision=17`.

**Lời giải:** Dễ gây downgrade do event đến trễ và khó forensic. Nên phát hành revision mới (ví dụ v19) với semantics đã phê duyệt, digest/issuer/audit riêng, và bảo vệ minimum accepted revision.

### Tình huống G — Permit nhưng transaction rollback

PDP trả Permit theo `invoice-policy@18`, nhưng DB UPDATE trả 0 dòng vì invoice đã hủy. Controller ghi `approved success`.

**Lời giải:** Phân biệt PDP decision với business outcome. Ghi `Permit@18` và `CONFLICT_NOT_COMMITTED`, không tạo `InvoiceApproved` outbox hay audit `BUSINESS_COMMITTED`.

### Tình huống H — Policy từ feature flags

Global `invoice-policy@18` có tenant flag `sod_enabled`. Org A bật, org B tắt theo cấu hình được phê duyệt. Hai service log v18 nhưng trả kết quả khác.

**Lời giải:** Không kết luận bug chỉ từ v18. Log verified tenant, feature flag revision/value evidence và resource facts. Kiểm policy combining và tenants để giải thích divergence.

### Tình huống I — Decision replay cho điều tra

Audit lưu policy v18, nhưng role/grant DB chỉ giữ dữ liệu hiện tại rev120; thông tin rev81 đã bị xóa. Investigator replay v18 với role hiện tại và nói đó là decision lúc trước.

**Lời giải:** Replay không tái tạo đầy đủ vì missing historical PIP facts. Ghi `PARTIAL_REPRODUCTION`/evidence gap, truy record/snapshot được giữ hợp lệ nếu có; không dựng kết luận lịch sử từ dữ liệu hiện tại.

### Tình huống J — User tự khai version

Client gửi `X-Policy-Version: 99`, service dùng header để ghi vào audit vì muốn theo dõi hỗ trợ. Có an toàn không?

**Lời giải:** Có thể lưu làm **untrusted client claim** riêng nếu cần chẩn đoán, nhưng không được gọi là evaluated/required policy version hay cấp quyền từ nó. Trusted version phải do PDP/control plane đã xác thực tạo.

### Tình huống K — Audit sink mất kết nối

Action `tenant:delete` bắt buộc audit. App vẫn chạy xóa, chỉ `console.error` rằng sink down, hy vọng log sẽ gửi lại.

**Lời giải:** Không đáp ứng mandatory audit. Phải có durable barrier phù hợp (ví dụ transactional outbox) trước mutation; nếu không đảm bảo ghi bằng chứng bắt buộc thì fail closed. Định nghĩa rõ sink remote ACK có bắt buộc hay local durable record là đủ.

### Tình huống L — Ghi tất cả role/ACL vào log để dễ debug

Team muốn serialize toàn bộ role, ACL, session claims, request body và access token vào mỗi `AUTHZ_DECISION` để forensic đầy đủ.

**Lời giải:** Tăng rủi ro rò secret/PII và chi phí retention. Ghi policy digest/revision, facts revision references, reason codes và evidence references; lưu snapshot nhạy cảm nếu thực sự cần trong kho được mã hóa, có quyền truy cập/retention riêng, không log token/OTP.

## 39. Những phản mẫu thường gặp

| Phản mẫu | Hậu quả | Cách sửa |
| --- | --- | --- |
| Log `latestPolicyVersion` | Ghi sai bản đã evaluate | Capture snapshot identity ở PDP |
| Dùng mỗi số `v18` không có namespace | Trộn nhiều policy sets | Bundle ID + revision + digest |
| Ghi app build là policy khi có hot-reload | Không biết rule đang active | Định danh rule/bundle thực sự chạy |
| Log v18 khi dùng cached Permit từ v17 | Che giấu stale allow | Origin decision/version và cache metadata |
| Ghi v18 mà không có facts revisions | Không phát hiện PIP stale | Membership/ACL/resource/tenant evidence |
| Biến PEP blocked thành PDP Deny | Mất thông tin Permit bị chặn | Tách decision effect và enforcement |
| Log `COMMITTED` sau PDP Permit | Tạo thành công giả | DB transaction/outbox outcome |
| Tin `x-policy-version` từ client | Audit poisoning và sai authority | Verified PDP/control-plane metadata |
| Log raw context/token/PII | Rò dữ liệu nhạy cảm | DTO allowlist và redaction |
| Chỉ log successful requests | Mất tín hiệu thăm dò, bypass | Audit denied/indeterminate attempts |
| Dùng trace sampling cho audit mandatory | Mất bằng chứng high-risk | Durable security audit riêng |
| Cho audit writer xóa/sửa evidence | Actor che giấu hành vi | Append-only + tách quyền |
| Coi digest/WORM đủ chứng minh policy đúng | Bỏ qua dữ liệu sai ở nguồn | Reconciliation/snapshot verification |
| Gộp mọi PEP vào một version | Không xác định service lỗi | Per-decision policy identity |
| Có revision fence nhưng PEP không kiểm | Stale allow vẫn xảy ra | Enforce required/facts freshness trước commit |

## 40. Checklist triển khai Log policy version

- [ ] Đã định nghĩa rõ namespace và revision cho từng policy set/bundle?
- [ ] Có immutable artifact/digest và issuer/publisher provenance đáng tin?
- [ ] Engine giữ đúng policy snapshot/manifest khi evaluate; không đọc latest sau đó?
- [ ] Có phân biệt required, staged, active và **evaluated** revision?
- [ ] Log policy set ID, evaluated revision, digest và evaluator version khi có?
- [ ] Với composite policies, có effective manifest/combining algorithm hoặc component references?
- [ ] Với inline policies, có code/module revision thật, không giả làm bundle?
- [ ] Policy rule IDs/reason codes được ghi từ evaluator và kiểm access/allowlist?
- [ ] Subject, workload, action, tenant, resource được xác minh ở server?
- [ ] Membership, ACL, tenant và resource revision references được lưu khi liên quan?
- [ ] Không coi revision vector là bằng chứng snapshot nhất quán nếu không có giao thức?
- [ ] Cache hit có `decisionSource=CACHE`, origin version và validity?
- [ ] PEP kiểm policy freshness/required fence và fail closed khi thiếu evidence high-risk?
- [ ] Log đúng `Deny/NotApplicable/Indeterminate`; không bịa version khi policy chưa load?
- [ ] Có log obligations reauth, SoD, audit requirements và fulfillment references thích hợp?
- [ ] Mỗi gateway/service/worker tạo decision evidence của **chính mình**, không ghi đè metadata?
- [ ] Async command có execution-time decision version, không dùng phiên bản enqueue thay thế?
- [ ] Decision `Permit` được tách enforcement outcome/business commit/rollback?
- [ ] Commit audit/outbox gắn decisionId và được ghi nguyên tử khi policy yêu cầu?
- [ ] Khi mandatory audit unavailable, high-risk mutation fail closed hoặc bảo đảm durability tương đương?
- [ ] Chống duplicate/out-of-order/sink backlog và có reconciliation?
- [ ] Audit event có schema version, request/correlation/decision IDs, trusted timestamps?
- [ ] Không log password, OTP, raw token/cookie, private data hoặc full PIP attributes?
- [ ] Log viewer/export được bảo vệ bằng tenant/case/field-level authorization?
- [ ] Structured logging chống injection/stored XSS và chống same-ID different-digest?
- [ ] Policy release/activation/rollback và instance readiness có audit riêng?
- [ ] Metrics/alerts phát hiện stale policy, digest conflict, fact lag và missing evidence?
- [ ] Test hot reload, cache origin, policy skew, fault injection và rollback?
- [ ] Negative tests kiểm **không DB mutation/outbox success** khi Deny/Indeterminate/stale policy?
- [ ] Đã xác định giới hạn historical reproducibility và cách lưu evidence theo retention?

## 41. Kết luận

**Log policy version** không phải chỉ thêm một trường số vào dòng log. Bằng chứng có ý nghĩa cần nêu **policy set nào, revision/digest nào đã thật sự được đánh giá, bởi evaluator nào, với actor/action/resource/tenant và facts revisions nào, cho effect gì và PEP thực thi ra sao**. Những thông tin này cho phép phân biệt **policy drift**, cache stale, PIP lỗi thời, sai scope tenant, phiên bản rule không tương thích và business conflict.

Trong hệ thống nhiều microservice, mỗi PEP/PDP có thể dùng chính sách khác nhau; mỗi decision phải giữ policy identity của **chính nó**, được nối bằng decision/correlation/causation references. Khi high-risk action xảy ra, **decision Permit** không tự là **business commit**: cần transaction guard, audit outbox và reconciliation để có kết luận chính xác.

Kết hợp **immutable policy snapshot, verified digest/issuer, revision evidence, server-side PEP, least privilege, deny by default, fail closed, structured privacy-conscious audit và kiểm thử fault injection** giúp hệ thống không chỉ đưa ra quyết định đúng mà còn **giải thích được quyết định đã thực sự được đưa ra theo chính sách nào**, phục vụ quản lý policy, điều tra truy cập sai và cải tiến an toàn về sau.

