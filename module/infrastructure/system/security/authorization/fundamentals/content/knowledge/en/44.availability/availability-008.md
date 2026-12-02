# Version consistency: Bảo đảm các điểm thực thi dùng đúng phiên bản chính sách phân quyền

## 1. Vì sao version consistency quan trọng?

Trong một hệ thống phân quyền, quyết định ALLOW hoặc DENY phụ thuộc vào chính sách đang có hiệu lực. Khi policy được cập nhật, các API, worker, gateway và Policy Decision Point (PDP) có thể nhận phiên bản mới ở những thời điểm khác nhau. Trong một khoảng rollout, một request tới node A có thể được đánh giá bằng policy v12, trong khi request tương tự tới node B vẫn dùng v11.

**Version consistency** là khả năng bảo đảm các thành phần đưa ra quyết định phân quyền dựa trên phiên bản policy và dữ kiện quyền phù hợp với yêu cầu nhất quán đã định nghĩa. Mục tiêu là tránh những quyết định khác nhau ngoài ý muốn do node, cache, region hoặc service đang chạy phiên bản khác nhau.

Ví dụ:

~~~text
08:00  Policy v11 cho phép role REPORT_VIEWER đọc report.
08:10  Security team publish v12 để thu hồi quyền đó.
08:11  PDP-A đã kích hoạt v12.
08:11  PDP-B vẫn chạy v11 do rollout chậm.
08:12  Cùng một user gọi cùng API:
       request qua A -> DENY
       request qua B -> ALLOW
~~~

Sự khác biệt này có thể gây rò rỉ dữ liệu hoặc tạo trạng thái nghiệp vụ không nhất quán. Với thao tác nhạy cảm, một node cũ có thể tiếp tục cho phép hành động đã bị thu hồi.

Bài học thuộc chương **Availability** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Nội dung liên kết tính sẵn sàng với RBAC, ABAC, ACL cấp đối tượng, tenant, PEP/PDP, quản lý policy, kiểm toán và kiểm thử phân quyền.

Sau bài này, người học có thể:

- Phân biệt policy được tạo, được duyệt, được publish và thực sự được kích hoạt tại từng điểm thực thi.
- Thiết kế version manifest có policy ID, scope, sequence, digest, engine/schema compatibility.
- Chọn mô hình nhất quán phù hợp với mức rủi ro của action.
- Triển khai rollout, acknowledgement, fencing và xử lý node stale.
- Kết hợp policy version với membership, role, ACL, resource revision và cache.
- Thiết kế rollback có lịch sử, audit và khả năng tái hiện quyết định.
- Kiểm thử multi-node, multi-region, partial rollout, cache stale, partition và version downgrade.

## 2. Những thứ có version trong một quyết định authorization

Một quyết định phân quyền không nhất thiết phụ thuộc vào một version duy nhất. Nó có thể phụ thuộc vào nhiều thành phần:

| Thành phần | Ví dụ version | Thay đổi khi |
| --- | --- | --- |
| Policy bundle | `document-access v12` | Rule, target, effect, condition hoặc combining algorithm đổi |
| Policy schema | `schema-v3` | Cấu trúc input/output hoặc semantics DSL đổi |
| Policy engine | `engine-5.2` | Cách parse/evaluate hoặc built-in function đổi |
| Role definition | `role-revision-18` | Role-to-permission mapping đổi |
| Membership | `membership-rev-8` | User được cấp/thu hồi role hoặc rời tenant |
| Object ACL | `resource-authz-rev-21` | Owner, grant, visibility hoặc ACL đổi |
| Resource state | `resource-version-44` | Trạng thái nghiệp vụ ảnh hưởng condition đổi |
| Context/facts | `facts-snapshot-90` | Thuộc tính động dùng trong ABAC thay đổi |

Một policy bundle v12 có thể được evaluate trên engine v5.2, nhưng nếu policy yêu cầu engine v6 hoặc schema input v4 thì không tương thích. Tương tự, policy v12 có thể đã được cập nhật nhưng membership revision vẫn là dữ liệu cũ.

Do đó, hệ thống cần phân biệt:

- **Policy version consistency:** các node dùng đúng bundle và semantics policy.
- **Authorization data consistency:** các node đánh giá trên membership, role, ACL và resource attributes đủ mới.
- **Decision consistency:** cùng một input snapshot và cùng semantics cho kết quả tương đương.
- **Enforcement consistency:** PEP thực sự áp dụng quyết định và obligations theo contract.
- **Audit consistency:** có thể truy ra phiên bản nào đã tạo quyết định và phiên bản nào đang có hiệu lực.

Chỉ đồng bộ file policy không bảo đảm toàn bộ quyết định đã nhất quán.

## 3. Publish không đồng nghĩa activate

Một thay đổi policy thường đi qua nhiều trạng thái:

~~~text
DRAFT
  -> VALIDATED
  -> APPROVED
  -> PUBLISHED
  -> DISTRIBUTING
  -> ACTIVATED (theo từng target)
  -> VERIFIED
~~~

| Trạng thái | Ý nghĩa | Bằng chứng cần có |
| --- | --- | --- |
| DRAFT | Bản nháp đang chỉnh sửa | Author, base version, change ID |
| VALIDATED | Cú pháp, schema, test cơ bản đạt | Validator/engine version, test result |
| APPROVED | Được phê duyệt đúng scope và nội dung | Approver, digest được duyệt |
| PUBLISHED | Bundle bất biến được phát hành | Bundle ID, digest, registry reference |
| DISTRIBUTING | Các target đang nhận bundle | Target list, delivery status |
| ACTIVATED | Target đã tải và dùng version mới | Target ID, active version, digest, thời điểm |
| VERIFIED | Rollout đạt tiêu chí đã định | Acknowledgements, health/consistency checks |
| FAILED/PARTIAL | Một hoặc nhiều target chưa cập nhật | Lỗi, phạm vi bị ảnh hưởng, remediation |

**Approved không có nghĩa deployed; published không có nghĩa active trên mọi node.** Khi điều tra một request lúc 08:12, phải biết PDP thực sự dùng bundle nào tại thời điểm đó, không chỉ xem version mới nhất trong registry.

Cần xác định rõ semantics của trạng thái ACTIVE: có thể là active tại một node, tại một region, hay active trên toàn bộ target bắt buộc. Tránh một cột `status=ACTIVE` chung chung che giấu rollout từng phần.

## 4. Manifest của một policy bundle

Một bundle nên có manifest bất biến để PEP/PDP kiểm tra trước khi kích hoạt.

~~~yaml
bundle_id: document-access-v12
policy_id: document-access
policy_scope:
  type: tenant
  tenant_id: tenant-acme
sequence: 12
parent_sequence: 11
content_digest: sha256:example-digest
policy_schema_version: schema-v3
required_engine:
  min: 5.2.0
  max_exclusive: 6.0.0
created_at: "2026-11-28T08:00:00Z"
approved_change_id: chg-731
approved_digest: sha256:example-digest
~~~

Đây là ví dụ minh họa, digest không phải giá trị hash thật. Manifest có thể bổ sung issuer/signature, environment, dependencies, tenant/global inheritance và thời điểm có hiệu lực.

Một target chỉ nên activate bundle sau khi:

1. Xác minh nguồn phát hành và chữ ký nếu dùng signed bundle.
2. Kiểm tra digest của nội dung nhận được khớp manifest.
3. Kiểm tra policy schema và engine compatibility.
4. Xác minh scope đúng môi trường/tenant.
5. Chạy validation/evaluation smoke test.
6. Kiểm tra approval gắn với **đúng digest**.
7. Chuyển active pointer một cách nguyên tử hoặc theo cơ chế không để request thấy bundle nửa ghi.

Version nên có thứ tự so sánh rõ, ví dụ sequence tăng đơn điệu trong một scope. Không so sánh version dạng chuỗi tùy tiện: `v10` có thể bị xếp trước `v9` theo lexicographic order. Nếu có branch hoặc nhiều policy bundle độc lập, định nghĩa version namespace và dependency rõ ràng.

## 5. Policy scope: global, tenant và project

Hệ thống đa tenant có thể có policy ở nhiều cấp:

~~~text
Platform policy
  └── Tenant policy (Acme)
        └── Project policy (Project-7)
              └── Resource ACL / grants
~~~

Cần định nghĩa cách kế thừa và kết hợp:

- Global guard có thể đặt các điều kiện bắt buộc như chặn tài khoản disabled hoặc cấm cross-tenant.
- Tenant policy có thể bổ sung quyền theo role và quy trình của tenant.
- Project/resource ACL có thể cấp hoặc thu hẹp quyền trên đối tượng cụ thể, theo combining semantics đã chọn.
- Exception có thể có scope, expiry, approval và audit riêng.

Không được giả định version `tenant-A/v12` thay thế version global hoặc project. Quyết định có thể phụ thuộc một **effective policy composition** gồm nhiều version:

~~~text
effectivePolicy = compose(
  platformPolicy@v8,
  tenantPolicy[Acme]@v12,
  projectPolicy[Project-7]@v4,
  resourceACL[doc-41]@rev21
)
~~~

Một cách triển khai là dùng manifest tổng hợp ghi digest và version của từng dependency. Khi một thành phần đổi, effective policy fingerprint thay đổi. Một cách khác là giữ các revision độc lập trong decision input/key và audit. Chọn một cách có thể truy vết, tránh tạo một con số version duy nhất nhưng không rõ nó đại diện cho những gì.

**Tenant admin không được thay đổi global policy chỉ vì có quyền quản trị tenant.** Phạm vi publish và activation phải được authorize như một action riêng trên đúng policy resource.

## 6. Consistency models và trade-off

Không phải mọi action đều cần cùng mức nhất quán. Một số mô hình:

| Mô hình | Ý nghĩa | Đặc điểm |
| --- | --- | --- |
| Strong/linearizable read | Request đọc được trạng thái mới nhất theo điểm đồng bộ xác định | Chi phí/độ trễ và phụ thuộc nguồn đồng bộ cao hơn |
| Read-your-writes | Actor thấy thay đổi mình vừa commit trong các request sau | Không tự bảo đảm mọi user/node thấy ngay |
| Monotonic reads | Một client không quay về version cũ sau khi đã thấy version mới | Cần theo dõi minimum version/session affinity hoặc nguồn version |
| Bounded staleness | Cho phép dữ liệu cũ trong giới hạn đã định | Phải đo và thực thi giới hạn stale |
| Eventual consistency | Các node hội tụ sau khi event/replication hoàn tất | Có cửa sổ quyết định khác nhau trong rollout |

Đây là các khái niệm nhất quán tổng quát; triển khai cụ thể có thể cung cấp bảo đảm khác nhau. Cần định nghĩa **mốc bắt đầu**, **phạm vi** và **giới hạn** cho từng bảo đảm.

Ví dụ:

- Đọc dashboard ít nhạy cảm có thể chấp nhận bounded staleness vài giây nếu policy và risk owner cho phép.
- Thu hồi quyền export dữ liệu nhạy cảm có thể yêu cầu request mới sau commit không dùng policy cũ.
- Cấp quyền admin hoặc thay đổi policy cấp hệ thống cần strong check tại điểm publish/commit.
- Đối với action thanh toán, policy version nhất quán thôi chưa đủ; trạng thái giao dịch và hạn mức cũng phải đủ mới.

Không chọn eventual consistency cho mọi thứ chỉ vì triển khai dễ. Cũng không cần strong consistency cho mọi request nếu chi phí làm hệ thống mất sẵn sàng mà không giảm rủi ro đáng kể. Phải đưa yêu cầu vào policy/SLO cụ thể theo action.

## 7. Xác định consistency contract theo action

Một contract có thể định nghĩa:

~~~text
Action                         Max accepted policy staleness
document.read (internal)       5 seconds
document.export (sensitive)   0 stale version after revocation barrier
role.grant                    authoritative version at commit
policy.publish                current approved digest and scope
payment.approve               current policy + current transaction state
~~~

Các con số chỉ là ví dụ. Tổ chức phải xác định dựa trên mức nhạy cảm, yêu cầu vận hành và khả năng kỹ thuật.

Contract nên trả lời:

1. Tính từ lúc nào: lúc admin submit, approval, database commit hay publish?
2. Áp dụng cho request mới hay cả request đang chạy/stream đang mở?
3. Phạm vi node, region, tenant và loại action nào?
4. Nếu target không xác nhận version mới thì có tiếp tục phục vụ không?
5. Ai được phép chấp nhận degraded mode và trong bao lâu?
6. Có cần audit, cảnh báo và hậu kiểm không?

Với **revocation barrier**, hệ thống có thể đánh dấu một revision tối thiểu mà mọi request sau barrier phải đạt trước khi cho phép. Node chưa đạt revision đó phải chặn action tương ứng hoặc route sang target đã cập nhật.

## 8. Control plane và data plane

Tách **control plane** quản lý policy khỏi **data plane** thực thi request giúp tổ chức rollout có kiểm soát.

- Control plane: quản trị policy, validate, approve, publish, quản lý manifest/version và theo dõi rollout.
- Data plane: API/PEP/PDP nhận bundle, activate, đánh giá request và báo trạng thái version đang dùng.

~~~mermaid
flowchart TD
  A[Policy author] --> B[Control plane]
  B --> C[Validate, test, approve]
  C --> D[Immutable bundle registry]
  D --> E[Rollout controller]
  E --> F[PDP region A]
  E --> G[PDP region B]
  E --> H[Embedded PDP/API nodes]
  F --> I[Activation acknowledgement]
  G --> I
  H --> I
  I --> J[Rollout status and audit]
~~~

Control plane có thể tạm thời không sẵn sàng trong khi data plane vẫn xử lý request bằng bundle đã kích hoạt, nếu consistency contract cho phép. Ngược lại, nếu policy bắt buộc cập nhật ngay để thu hồi quyền, data plane phải có cơ chế nhận biết target stale và không tiếp tục cấp quyền rủi ro.

**Availability không có nghĩa cứ giữ node cũ phục vụ mọi action.** Cần định nghĩa action nào có thể degraded và action nào phải fail closed khi không đạt version tối thiểu.

## 9. Rollout policy an toàn

Một quy trình rollout:

1. Build bundle từ source đã review.
2. Validate schema, engine compatibility, dependency và digest.
3. Chạy test corpus và impact analysis.
4. Approve digest cụ thể, không chỉ approve policy ID.
5. Publish bundle bất biến.
6. Deploy canary tới một số target.
7. Kiểm tra target báo đúng digest, version và health.
8. Mở rộng rollout theo batch.
9. Xác minh toàn bộ target bắt buộc đã đạt version.
10. Chỉ tuyên bố VERIFIED khi tiêu chí rollout đã được thỏa.

Các chiến lược:

| Chiến lược | Mô tả | Rủi ro/điều kiện |
| --- | --- | --- |
| Rolling | Cập nhật từng node | Có thời gian chạy song song hai version |
| Blue/green | Chuẩn bị nhóm mới rồi chuyển traffic | Cần đồng bộ trạng thái/traffic và readiness |
| Canary | Thử version mới trên một phần target/request | Chọn traffic đại diện, có tiêu chí dừng |
| Coordinated barrier | Chờ target đạt minimum version trước khi cho action tiếp tục | Có thể giảm availability nếu node không đạt |
| Shadow evaluation | Evaluate version mới song song nhưng chưa dùng để quyết định | Không thay thế activation; tránh side effect |

Với policy mở rộng quyền, canary cần tránh chỉ nhìn tỷ lệ ALLOW/DENY tổng thể; phải phân tích theo action, tenant và test scenario. Với policy thu hồi quyền, một số request canary có thể vẫn bị node cũ cho phép; cần giới hạn traffic và không xem shadow evaluation là biện pháp chặn.

## 10. Activation phải nguyên tử ở từng PDP

Một PDP không nên để request đọc một bundle đang được ghi dở. Mẫu thực hiện:

~~~text
1. Download bundle v12 vào vùng staging.
2. Verify signature, digest, schema và engine compatibility.
3. Compile/prepare evaluator v12 độc lập.
4. Run local smoke tests.
5. Atomically swap active evaluator pointer: v11 -> v12.
6. Record active version/digest and activation timestamp.
7. Emit acknowledgement.
~~~

Nếu bước 2–4 thất bại, v12 không được thành active. Nếu swap thất bại, giữ trạng thái cũ theo policy vận hành và báo rollout failure. Nhưng với một **revocation khẩn cấp**, tiếp tục dùng v11 có thể không được phép; controller cần đặt barrier hoặc ngừng action nhạy cảm ở target chưa đạt version.

Acknowledgement nên chứa ít nhất:

~~~json
{
  "target_id": "pdp-acme-region-a-03",
  "policy_id": "document-access",
  "scope": "tenant-acme",
  "active_sequence": 12,
  "active_digest": "sha256:example-digest",
  "engine_version": "5.2.1",
  "activated_at": "2026-11-28T08:11:03Z",
  "status": "ACTIVE"
}
~~~

Một status `ACTIVE` không có target ID hoặc digest không đủ chứng minh node đã chạy đúng nội dung được duyệt.

## 11. Stale node và version fencing

Một node có thể chậm do mất kết nối registry, event bus, replication hoặc do lỗi deploy. Đừng giả định node stale tự biết nó stale.

Một cơ chế **fencing** có thể yêu cầu request/action nhạy cảm phải đạt minimum sequence:

~~~text
requiredPolicySequence(tenant, policy) = 12

PDP-A active sequence = 12 -> action may proceed
PDP-B active sequence = 11 -> action is fenced
~~~

PEP có thể:

- Route request sang target đủ version.
- Từ chối action nhạy cảm với lỗi availability có thể retry.
- Chặn một nhóm action cho tới khi node cập nhật.
- Tiếp tục các action ít nhạy cảm theo bounded-staleness contract nếu được cho phép.

Fencing token/minimum sequence phải đến từ nguồn có thẩm quyền, được xác thực và không thể bị client hạ xuống. Nếu PEP lấy minimum sequence từ cache stale, fence có thể mất tác dụng.

Khi node reconnect, nó phải lấy current manifest/revision, xác minh rồi activate. Không phát lại một version cũ chỉ vì nó là message đến sau.

## 12. Version monotonicity và chống downgrade

Một node không nên tự động quay từ v12 về v11 chỉ vì event v11 đến trễ. Version sequence cần so sánh theo scope và chỉ cho phép chuyển tiến trong quy trình bình thường.

~~~text
if incoming.sequence < active.sequence:
    reject as stale
else if incoming.sequence == active.sequence:
    require same digest; otherwise conflict
else:
    validate and prepare incoming version
~~~

Nếu cùng sequence nhưng digest khác, đây là xung đột nghiêm trọng: cùng một version ID đang đại diện cho hai nội dung. Không tự chọn bản nhận sau cùng.

Rollback cũng không nên được biểu diễn như downgrade âm thầm. Nếu v12 có lỗi và cần khôi phục hành vi tương đương v11, hãy phát hành **v13** chứa nội dung phục hồi hoặc bundle được tham chiếu/đóng gói lại theo contract. Như vậy lịch sử cho biết v12 từng có hiệu lực và v13 được tạo để phục hồi.

Trong môi trường có branch/parallel tenant policy, sequence phải nằm trong đúng namespace. Không so sequence của Acme với sequence của Beta hoặc global policy như thể chúng cùng một bộ đếm.

## 13. Policy version và authorization data version phải khớp

Giả sử policy v12 yêu cầu role `REPORT_EXPORTER`, nhưng một replica membership vẫn trả role mapping cũ. PDP dùng policy mới trên dữ kiện cũ vẫn có thể cấp quyền sai. Chiều ngược lại, policy v11 cũ có thể kết hợp với ACL v21 mới tạo quyết định không theo một snapshot được mong muốn.

Một decision input có thể mang version vector:

~~~json
{
  "policy": {
    "bundle_sequence": 12,
    "digest": "sha256:policy-digest"
  },
  "engine": {
    "version": "5.2.1",
    "schema": "schema-v3"
  },
  "subject_facts": {
    "membership_revision": 8,
    "role_definition_revision": 18
  },
  "resource_facts": {
    "resource_authz_revision": 21
  },
  "context": {
    "session_revision": 4
  }
}
~~~

Đây là một ví dụ **version vector**, không phải một version duy nhất. Có thể không cần mọi thành phần cho mọi policy, nhưng dependency nào ảnh hưởng condition phải được đưa vào consistency contract.

Các chiến lược:

- Đọc các revision từ nguồn có thẩm quyền đủ mới.
- Nếu nhiều nguồn không có transaction chung, định nghĩa snapshot/version contract hoặc chấp nhận bounded staleness rõ ràng.
- Không trộn fact từ hai phiên bản không tương thích mà không có semantics.
- Khi facts cần thiết không thể xác minh, trả ERROR/INDETERMINATE và PEP fail closed.
- Lưu revision đã dùng trong decision audit để có thể điều tra.

## 14. Cache phải gắn với policy và fact versions

Cache key chỉ chứa subject/action/resource có thể tái sử dụng kết quả sau khi policy hoặc ACL đổi.

~~~text
authz:{tenant}:{subject}:{action}:{resource}:
  policySeq={policySeq}:
  membershipRev={membershipRev}:
  roleRev={roleRev}:
  resourceAuthzRev={resourceRev}:
  context={fingerprint}
~~~

Khi request mới đọc version mới, nó tạo key mới; entry cũ có thể được dọn theo TTL/LRU. Cách này giúp tránh đọc nhầm decision cũ **nếu revision được lấy đủ mới**.

Eviction event hỗ trợ dọn L1/L2, nhưng không thay thế version authoritative. Một node offline có thể bỏ lỡ broadcast. TTL cũng chỉ giới hạn thời gian, không bảo đảm quyền mới có hiệu lực tức thời.

Không cache ERROR như ALLOW/DENY. Không để cache decision sống lâu hơn token, session, temporary grant hoặc thời hạn context liên quan. Với action nhạy cảm, có thể bỏ qua decision cache và kiểm tra lại quyền ở thời điểm commit.

## 15. Request đang chạy khi policy thay đổi

Một câu hỏi khó: nếu request bắt đầu lúc policy v11 còn active, nhưng policy v12 được kích hoạt trước khi request commit, request nên dùng version nào?

Cần định nghĩa theo loại action:

- **Read request ngắn:** có thể pin một policy snapshot tại thời điểm authorize và dùng nhất quán trong toàn request, nếu contract cho phép.
- **Long-running stream/download:** cần quy tắc về thời điểm mở stream, thời gian stream và việc revocation có dừng stream đang chạy không.
- **Async export/job:** cần xác định quyền được kiểm tra khi tạo job, khi worker thực thi và khi user tải kết quả.
- **Sensitive mutation:** kiểm tra quyền và trạng thái tại transaction/commit hoặc dùng version fence để ngăn commit theo policy đã hết hiệu lực.
- **Admin action/policy publish:** cần kiểm tra version/digest hiện hành và approval tại điểm commit.

Một request nên **pin** decision metadata:

~~~text
requestId
subjectId
action
resourceId
policySequence
policyDigest
membershipRevision
resourceAuthorizationRevision
decisionTime
~~~

Pin giúp request nhất quán với chính nó và audit được version. Nhưng pin không tự cho phép một action nhạy cảm commit theo version đã bị thu hồi; điều đó phụ thuộc revocation contract và điểm kiểm tra cuối.

## 16. Rollback là version mới và có audit

Ví dụ:

~~~text
v11: policy trước thay đổi
v12: policy mở quyền export quá rộng
v13: khôi phục logic gần với v11 sau khi phát hiện sự cố
~~~

Không xóa v12 hoặc ghi đè nội dung v12 bằng v11. Giữ snapshot/digest để điều tra các request đã dùng v12.

Rollback phải có:

- Người yêu cầu, người phê duyệt và lý do/incident.
- Bundle mới có sequence và digest mới.
- Kiểm tra engine/schema compatibility.
- Phạm vi target và trạng thái activation.
- Minimum version/fencing nếu cần chặn v12.
- Kiểm tra lại các decision cache và facts revision.
- Audit về thời điểm từng node rời version lỗi.
- Hậu kiểm dữ liệu đã được truy cập hoặc thay đổi trong thời gian v12 active.

Rollback không thể hoàn tác một dữ liệu đã bị đọc, tải hoặc gửi ra ngoài. Nếu v12 đã cho phép export, cần điều tra các export job và file đã phát hành; policy v13 chỉ ngăn hành vi tiếp diễn.

## 17. Multi-region và replication lag

Trong hệ thống đa vùng, control plane có thể publish ở region A trước, sau đó bundle được replicate sang region B/C. Nếu traffic được định tuyến theo latency, cùng user có thể nhận quyết định khác nhau khi đi qua các region.

Các lựa chọn:

1. **Regional activation tracking:** mỗi region báo version/digest active.
2. **Global barrier:** chỉ cho action nhạy cảm khi tất cả region bắt buộc đạt minimum version.
3. **Routing theo version:** route request tới region đủ version trong thời gian rollout.
4. **Bounded staleness:** cho phép một số action tiếp tục với version cũ trong giới hạn được chấp thuận.
5. **Emergency deny/fence:** truyền một guard/epoch thu hồi tối thiểu qua cơ chế có thẩm quyền.

Cần phân biệt bundle replication thành công với PDP thật sự đã activate. Region B có thể đã download v12 nhưng chưa load thành công; registry replica ghi v12 không chứng minh data plane đã dùng nó.

Khi network partition xảy ra, không thể đồng thời giả định mọi node vừa phục vụ action nhạy cảm như bình thường vừa có được version mới nhất. Policy cần chọn giữa availability và việc chặn action cho tới khi consistency được khôi phục.

## 18. Availability khi không thể lấy version mới

Một PDP có thể không truy cập registry hoặc version service. Cách xử lý phải theo action và consistency contract:

| Tình huống | Hướng xử lý |
| --- | --- |
| Node có bundle đã verify, còn trong bounded-staleness cho action đọc ít nhạy cảm | Có thể tiếp tục theo contract, ghi metric |
| Node chưa đạt minimum version của action nhạy cảm | Fence/route/reject; không dùng policy cũ để cấp quyền |
| Không xác minh được digest/chữ ký | Không activate bundle |
| Policy schema không tương thích engine | Giữ trạng thái chưa activate, báo lỗi |
| PIP không lấy được membership/ACL bắt buộc | ERROR, không cấp quyền từ dữ kiện tùy tiện |
| Control plane tạm offline, không có revocation khẩn cấp | Data plane có thể tiếp tục bundle active nếu contract cho phép |
| Có revocation khẩn cấp trong lúc partition | Dùng barrier/fence đáng tin cậy hoặc chặn action bị ảnh hưởng |
| Rollout chỉ thành công một phần | Trạng thái PARTIAL, không báo toàn hệ thống VERIFIED |

**Fail closed không đồng nghĩa toàn bộ hệ thống phải ngừng hoạt động.** Có thể giới hạn fail-closed cho các action bị ảnh hưởng, còn những action công khai hoặc ít nhạy cảm tiếp tục theo policy riêng. Ngược lại, không dùng availability làm lý do mặc định chấp nhận stale ALLOW cho mọi action.

## 19. PEP và PDP cần biết version của nhau

Nếu PEP gọi PDP từ xa, response nên có metadata version:

~~~json
{
  "decision": "ALLOW",
  "policy_id": "document-access",
  "policy_sequence": 12,
  "policy_digest": "sha256:example-digest",
  "engine_version": "5.2.1",
  "input_revision": {
    "membership": 8,
    "resource_acl": 21
  },
  "decision_id": "dec-771"
}
~~~

PEP có thể kiểm tra response có đáp ứng minimum version/freshness yêu cầu của action không. Nếu PDP trả v11 nhưng request yêu cầu tối thiểu v12, PEP không được coi ALLOW v11 là đủ.

Với embedded PDP, version metadata nên gắn với evaluator instance được swap nguyên tử. Với distributed PDP, PEP cần xác thực nguồn response và tránh nhận response cũ/replayed ngoài contract.

Nếu có nhiều PEP độc lập, hãy thống nhất protocol version, action naming, tenant scope, handling của ERROR và obligations. Một service trả ALLOW nhưng service downstream hiểu obligation khác nhau cũng là một dạng enforcement inconsistency.

## 20. Policy compatibility và thay đổi schema

Một bundle mới có thể dùng thuộc tính mới `subject.clearance_rank` hoặc function mới `isManagedDevice`. Nếu một PDP cũ chưa hiểu thuộc tính/function đó, nó không nên âm thầm bỏ qua condition.

Ví dụ:

~~~text
v11:
  allow document.export if hasPermission("document.export")

v12:
  allow document.export if
    hasPermission("document.export")
    AND subject.deviceTrust == "MANAGED"
~~~

Nếu engine cũ không nhận ra `deviceTrust` và coi điều kiện đó là true hoặc bỏ qua, v12 có thể mở quyền rộng hơn. Ngược lại, coi mọi thuộc tính mới là false có thể gây outage. Contract nên quy định unknown field/function là validation error hoặc ERROR/INDETERMINATE; bundle không tương thích không được activate.

Một chiến lược migration:

1. Triển khai PIP/PEP hỗ trợ field/function mới trước.
2. Kiểm tra version capability của mọi target.
3. Publish policy bundle yêu cầu capability mới.
4. Fence node chưa hỗ trợ.
5. Xác nhận activation và kết quả test.
6. Chỉ sau đó loại bỏ code/field cũ theo kế hoạch.

Dùng schema version và engine compatibility range trong manifest. Không dựa vào “cùng file YAML nên node nào cũng chạy được”.

## 21. Monitoring và audit version consistency

Metrics vận hành nên có:

~~~text
authorization_policy_active_sequence{region="a",scope="tenant"} 12
authorization_policy_stale_targets_total 2
authorization_policy_activation_lag_seconds 3.4
authorization_policy_digest_mismatch_total 0
authorization_policy_eval_error_total 7
authorization_policy_min_version_rejected_total 4
~~~

Tên metric minh họa. Tránh đưa raw user ID, resource ID hoặc tenant nhạy cảm làm label cardinality cao. Có thể dùng region, action class, policy family hoặc tenant tier nếu phù hợp.

Audit decision nên ghi:

- Request/trace ID và actor reference.
- Action, resource type/reference an toàn, tenant scope.
- Decision ALLOW/DENY/ERROR.
- Policy ID, sequence, digest, engine/schema version.
- Membership/role/ACL/resource revisions đã dùng.
- PDP target/region và decision source (local/remote/cache).
- Thời điểm đánh giá và outcome thực tế.

Sự kiện rollout cần ghi ai publish, digest được duyệt, target nào đã activate, target nào stale và khi nào hoàn tất. Nếu cùng request qua nhiều service, trace/correlation ID giúp liên kết các quyết định và version được dùng.

Không log token, credential, nội dung policy nhạy cảm hoặc full input facts nếu không có mục đích và quyền truy cập. Audit store cũng phải có retention, integrity và phân quyền đọc phù hợp.

## 22. Kiểm thử version consistency

Tạo môi trường test gồm ít nhất hai API/PDP instances và hai tenant. Có policy v11/v12/v13, membership revision 7/8, ACL revision 3/4, bundle registry, event bus có thể delay/duplicate/out-of-order và controlled clock.

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Hai PDP cùng active v12, cùng input snapshot | Decision tương đương |
| PDP-A v12, PDP-B v11 trong rollout | Target/version được ghi rõ; action theo contract được fence hoặc bounded stale |
| Publish v12 nhưng PDP chưa activate | Không báo toàn bộ hệ thống đã active |
| Bundle digest không khớp manifest | Reject, không activate |
| Approver duyệt digest A, deploy digest B | Publish/activation bị chặn |
| Engine không hỗ trợ schema/function yêu cầu | Không activate |
| Event v12 đến trước v11 | Active sequence không lùi |
| Cùng sequence nhưng digest khác | Conflict/security alert |
| Node offline bỏ lỡ invalidation | Không dùng stale version vượt freshness/minimum-version contract |
| Một region active v12, region khác v11 | Global status là PARTIAL; action theo policy |
| Role bị thu hồi nhưng policy version không đổi | Membership revision phải làm decision đổi |
| Policy đổi nhưng ACL revision cũ | Không dùng snapshot không tương thích nếu contract yêu cầu đồng bộ |
| Cache key thiếu policy sequence | Test phải phát hiện decision v11 được dùng dưới v12 |
| Request đã authorize v11, commit sau revocation barrier | Sensitive mutation bị chặn/rechecked |
| Rollback v12 bằng v13 | Lịch sử v12 giữ nguyên; v13 có digest mới |
| PDP timeout khi cần version mới | Không dùng stale ALLOW ngoài contract |
| Control plane offline, node có bundle hợp lệ | Hành vi đúng bounded-staleness/degraded-mode policy |
| Node mới khởi động | Lấy manifest/version có thẩm quyền trước action nhạy cảm |
| Tenant Acme publish policy | Không thay version policy của Beta/global ngoài scope |
| Audit quyết định | Có policy digest, engine và input revisions |
| PEP yêu cầu min version 12, PDP trả v11 ALLOW | PEP không thực thi |
| Search/export/worker dùng policy khác API đọc | Integration test phát hiện enforcement mismatch |

### Bất biến tự động hóa

~~~text
assert activated_bundle_digest == approved_bundle_digest
assert active_sequence_never_decreases_within_same_scope
assert same_input_snapshot_and_same_engine_policy -> same_decision
assert request_policy_sequence >= action_minimum_sequence
assert decision_audit_contains_policy_and_fact_versions
assert incompatible_bundle_never_becomes_active
assert rollback_creates_new_version_and_preserves_old_history
assert sensitive_action_never_uses_stale_allow_beyond_contract
assert tenant_policy_update_does_not_change_unrelated_scope
~~~

Không chỉ unit test parser hoặc deployment controller. Cần integration test qua PEP thật, multi-instance, multi-region simulation, cache, worker, search và export. Test phải xác minh cả **decision** lẫn **side effect**.

## 23. Bài tập thực hành: triển khai policy v12 trên nhiều PDP

Một SaaS có hai tenant Acme và Beta. Policy `document-access` v11 cho phép `REPORT_VIEWER` đọc tài liệu cùng tenant. v12 yêu cầu thêm điều kiện clearance và thu hồi quyền đọc tài liệu `RESTRICTED` cho role này. Có ba PDP: hai node ở region A, một node ở region B; API có L1 decision cache và PIP membership/ACL.

Yêu cầu:

1. Định nghĩa manifest v11/v12, policy scope, sequence, digest, engine/schema compatibility.
2. Thiết kế trạng thái draft/approved/published/distributing/active/verified.
3. Chọn consistency contract riêng cho document.read, document.export và policy.publish.
4. Thiết kế canary/rolling rollout và cách xác nhận từng target active đúng digest.
5. Định nghĩa minimum version/fencing cho action nhạy cảm trong lúc rollout.
6. Gắn membership revision, ACL revision và policy sequence vào decision/cache/audit.
7. Mô phỏng event đến sai thứ tự, node offline, cache fill race, region partition và engine cũ.
8. Thiết kế rollback bằng v13, giữ bằng chứng các request đã dùng v12.
9. Viết integration test chứng minh user không đọc được tài liệu RESTRICTED sau khi revocation barrier có hiệu lực.
10. Xác định hành vi khi control plane không khả dụng nhưng data plane vẫn có bundle active.

### Checklist trước khi phát hành

- Có phân biệt version được approve, publish và thực sự active tại mỗi target không?
- Bundle có digest bất biến và approval gắn đúng digest/scope không?
- Policy schema, engine version và function/attribute dependency có tương thích?
- Version sequence có monotonic theo đúng policy scope?
- Có consistency contract theo action và mốc bắt đầu rõ?
- Request nhạy cảm có minimum version hoặc revocation barrier?
- Membership, role, ACL và resource revision có được tính cùng policy version?
- L1/L2 cache có gắn version và xử lý node bỏ lỡ event?
- Multi-region partial rollout có được thể hiện đúng trạng thái?
- Rollback tạo version mới, không xóa lịch sử?
- PEP có kiểm tra PDP version/freshness và không thực thi stale ALLOW?
- Audit có thể tái hiện policy, engine và fact versions đã dùng?
- Integration tests có mô phỏng partition, race, downgrade và side effect?

**Ghi nhớ:** **Version consistency bảo đảm các điểm thực thi đưa ra quyết định theo đúng phiên bản policy và dữ kiện quyền mà hệ thống cam kết.** Publish không đồng nghĩa activate, và activate ở một node không chứng minh toàn cluster đã cập nhật. Cần bundle bất biến, digest được duyệt, rollout có acknowledgement, version monotonic, revision cho membership/ACL, consistency contract theo action, fencing khi cần, rollback có lịch sử và kiểm thử phân tán. Với hành động nhạy cảm, không được dùng stale ALLOW vượt giới hạn đã định chỉ để duy trì availability.
