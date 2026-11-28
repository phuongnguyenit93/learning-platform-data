# Policy approval: Phê duyệt thay đổi chính sách phân quyền một cách có kiểm soát

## 1. Policy approval là gì?

Trong chương **Policy management** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, **policy approval** là quy trình đánh giá và phê duyệt **một phiên bản chính sách phân quyền trước khi nó được phép trở thành chính sách có hiệu lực**. Chính sách ở đây là những quy tắc điều khiển ai (subject) được thực hiện hành động nào (action), trên tài nguyên nào (resource), trong điều kiện gì (context): RBAC, ABAC, ACL, phạm vi đối tượng, ranh giới tenant, thời hạn, nghĩa vụ xác thực bổ sung và các luật từ chối.

Ví dụ: hệ thống SaaS có tenant A và B. Quy tắc hiện hành chỉ cho vai trò Finance Analyst xem báo cáo tổng hợp của phòng ban được cấp. Một người đề xuất sửa policy để Finance Analyst **có thể export mọi báo cáo**. Đây không đơn thuần là thay một tập tin cấu hình: thay đổi có thể mở rộng quyền truy cập dữ liệu trên nhiều tài nguyên, dẫn tới rò rỉ dữ liệu và vi phạm cách ly tenant nếu rule quá rộng. Quy trình approval phải làm rõ **ai đề xuất, policy nào thay đổi, tác động dự kiến, ai có thẩm quyền duyệt, các kiểm thử nào đã đạt và phiên bản nào thật sự được triển khai**.

**Phải phân biệt hai loại approval:**

- **Policy approval:** phê duyệt **thay đổi định nghĩa chính sách** (ví dụ thêm rule, đổi điều kiện ABAC, sửa cách kết hợp PERMIT/DENY) trước khi policy mới có hiệu lực. Đây là trọng tâm bài.
- **Action/transaction approval:** phê duyệt **một thao tác nghiệp vụ cụ thể** theo policy đã có (ví dụ yêu cầu duyệt xuất dữ liệu, cấp role cho người dùng). Một policy có thể bắt buộc action approval, nhưng duyệt một giao dịch không cho phép tự ý sửa policy.

**Một approval không tự đồng nghĩa với deployment và không đồng nghĩa với PERMIT cho người dùng cuối.** Nó chỉ xác nhận rằng một phiên bản thay đổi đã vượt qua các điều kiện phê duyệt ở một thời điểm, trong một phạm vi xác định. Bước kích hoạt và enforcement sau đó vẫn phải được kiểm soát.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Thiết kế vòng đời Draft → Review → Approved → Published/Activated của policy và phân biệt trạng thái phê duyệt với trạng thái chạy thực tế.
2. Xác định ma trận người đề xuất, người đánh giá, người duyệt và người triển khai theo nguyên tắc phân tách nhiệm vụ (separation of duties).
3. Gắn approval với **nội dung bất biến**, phiên bản, tenant, môi trường và rủi ro để tránh triển khai “một thứ khác với thứ đã được duyệt”.
4. Kết hợp kiểm thử policy-as-code, phân tích tác động, thử nghiệm ranh giới tenant và cơ chế rollback.
5. Bảo vệ API/CI/CD không bị bypass approval, kể cả bởi tài khoản quản trị hay service account.
6. Ghi audit đầy đủ và kiểm thử thay đổi quyền, cạnh tranh, thu hồi approval và sự cố lúc publish.

## 2. Vì sao policy thay đổi cần quy trình phê duyệt?

Policy là mã điều khiển hành vi của PDP (**Policy Decision Point**). PEP (**Policy Enforcement Point**) áp dụng quyết định lên API, service, query, background job hoặc hành động quản trị. Một chỉnh sửa rất nhỏ có thể thay đổi hàng nghìn quyết định:

~~~text
Trước:
  Permit invoice:read khi subject.tenantId == invoice.tenantId
  và subject có quyền invoice:read.

Sau (lỗi):
  Permit invoice:read khi subject có quyền invoice:read.

Điều kiện đối chiếu tenant đã biến mất.
~~~

Khi rule mới bỏ qua tenant, một tài khoản đủ quyền chức năng trong tenant B có thể đọc hóa đơn tenant A. Người tạo thay đổi có thể nhầm lẫn hoặc bị xâm nhập, nên không thể xem quyền chỉnh sửa policy là quyền tự phê duyệt và kích hoạt tùy ý.

| Rủi ro | Ví dụ | Kiểm soát khi phê duyệt |
| --- | --- | --- |
| **Privilege escalation** | Role Editor được cấp action user:grant-role | Phân tích quyền mới, kiểm tra giới hạn role có thể cấp |
| **Cross-tenant access** | Bỏ điều kiện resource.tenantId | Test tenant A/B, so sánh phạm vi tài nguyên |
| **Object-level bypass (BOLA/IDOR)** | Chỉ kiểm tra action mà bỏ resource ACL | Test nhiều đối tượng cùng loại, ownership, ACL |
| **ABAC weakened** | Bỏ data classification hoặc device posture | Test điều kiện context và biên của thuộc tính |
| **Deny semantics changed** | Permit rule mới ghi đè explicit deny | Kiểm tra thuật toán combining rule và deny override |
| **Policy shadowing** | Rule tổng quát làm rule hạn chế không còn tác dụng | Phân tích thứ tự/ưu tiên và coverage |
| **Access outage** | Rule deny sai gây chặn người dùng hợp lệ | Negative/positive test, canary, rollback được chuẩn bị |
| **Audit disabled** | Action nhạy cảm không còn yêu cầu audit | Test obligations và bằng chứng kiểm toán |
| **Stale cache** | PDP/PEP tiếp tục dùng rule cũ | Version/epoch, cache invalidation, rollout monitoring |

**Policy approval là kiểm soát thay đổi**, không thay thế logic authorization. Một policy đã được ba người duyệt nhưng có lỗ hổng vẫn có thể cấp quyền sai; vì vậy review phải đi kèm bằng chứng kiểm thử và thực thi ở server.

## 3. Thuật ngữ cần tách bạch

| Khái niệm | Ý nghĩa | Không được hiểu nhầm thành |
| --- | --- | --- |
| **Policy definition** | Nội dung các rule và cách kết hợp quyết định | Kết quả đã cho phép một request |
| **Policy change request** | Đề nghị tạo/sửa/xóa rule hoặc binding | Policy đã có hiệu lực |
| **Policy revision** | Phiên bản nội dung cụ thể, có ID/digest | Nhánh Git luôn thay đổi được |
| **Review** | Đánh giá kỹ thuật, bảo mật, nghiệp vụ | Approval được cấp theo thẩm quyền |
| **Approval** | Quyết định cho phép một revision đi tiếp trong scope định trước | Lệnh publish trực tiếp |
| **Publish** | Phát hành phiên bản đã phê duyệt tới kênh triển khai | PDP đã đồng bộ và đang dùng phiên bản đó |
| **Activate** | Đặt policy revision thành hiệu lực cho scope thực tế | Mọi cache đã chắc chắn bị vô hiệu |
| **Rollout** | Phân phối phiên bản tới nhiều instance/vùng | Bảo đảm atomic trên toàn hệ thống |
| **Rollback** | Đưa một policy revision cũ trở lại hiệu lực | Tự động an toàn mà không cần kiểm tra lại |
| **Policy exception** | Quy trình ngoại lệ được cấp phép, có hạn và có audit | Bỏ qua kiểm tra vì một exception runtime |

Tách các khái niệm giúp định nghĩa rõ **cổng kiểm soát (gate)**. Một revision đã được approve vẫn có thể không được activate do thiếu kiểm thử, approval hết hạn, môi trường không khớp, người duyệt bị thu hồi thẩm quyền hoặc có thay đổi policy khác chen vào.

## 4. Mô hình vòng đời Policy approval

Một workflow tham khảo:

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> IN_REVIEW: Gửi review, đóng băng candidate
    IN_REVIEW --> CHANGES_REQUESTED: Reviewer yêu cầu sửa
    CHANGES_REQUESTED --> DRAFT: Tạo revision mới
    IN_REVIEW --> REJECTED: Từ chối
    IN_REVIEW --> APPROVED: Đủ review + approvals còn hiệu lực
    APPROVED --> READY_TO_PUBLISH: Kiểm tra lại gates
    APPROVED --> EXPIRED: Approval hết hạn/thu hồi
    READY_TO_PUBLISH --> PUBLISHING: Cấp quyền publish
    PUBLISHING --> ACTIVE: Các điều kiện activation được xác nhận
    PUBLISHING --> FAILED: Lỗi deployment/validation
    FAILED --> READY_TO_PUBLISH: Khắc phục, kiểm tra lại
    ACTIVE --> SUPERSEDED: Policy revision mới được kích hoạt
    REJECTED --> [*]
    EXPIRED --> [*]
    SUPERSEDED --> [*]
~~~

Không phải mọi hệ thống phải có đúng những trạng thái này; có thể có **QUEUED**, **CANARY**, **ROLLED_BACK**, **REVOKED**, **ABORTED** hoặc **EMERGENCY_ACTIVE**. Điều quan trọng là **trạng thái review/approval và trạng thái triển khai/hiệu lực không bị nhập làm một**.

### Luồng chuẩn

1. Người đề xuất tạo change request với mục đích, phạm vi policy/tenant, rủi ro, phiên bản gốc và kế hoạch khôi phục.
2. Hệ thống chuẩn hóa và **đóng băng một candidate revision** để review. Mọi thay đổi nội dung tạo digest/revision mới.
3. CI và bộ kiểm thử thực thi schema validation, policy lint, phân tích quyền tăng/giảm, các kịch bản cho phép/từ chối và kiểm thử cách ly tenant.
4. Reviewer đánh giá tác động kỹ thuật, security và nghiệp vụ; người phê duyệt có thẩm quyền xét các bằng chứng đó.
5. Khi đủ điều kiện, approval được ghi cho **digest, scope và target environment cụ thể**.
6. Cổng publish kiểm tra lại digest, trạng thái approval, số lượng/quyền approver, test artifacts, version cơ sở và những điều kiện hiện hành.
7. Triển khai và kích hoạt có kiểm soát; cache, PDP instances và PEP phải quan sát được policy version phù hợp.
8. Ghi audit; canary/shadow evaluation hoặc đối chiếu sau rollout phát hiện sai lệch và kích hoạt rollback khi cần.

### Ranh giới trust

~~~mermaid
sequenceDiagram
    participant A as Policy author
    participant R as Reviewers / Approvers
    participant W as Policy workflow service
    participant CI as Validation and test pipeline
    participant P as Policy publisher
    participant PDP as PDP fleet
    participant AUD as Audit store

    A->>W: Submit immutable revision + scope
    W->>CI: Validate and test exact digest
    CI-->>W: Test attestations and findings
    W->>R: Review candidate + impact
    R->>W: Approve exact digest and target
    W->>AUD: Record approval evidence
    W->>P: Publish request with revision ID
    P->>W: Recheck approval, tests, scope, base version
    W-->>P: Authorized publication intent
    P->>PDP: Deploy signed/versioned artifact
    PDP-->>P: Version loaded/health status
    P->>AUD: Record rollout and activation outcome
~~~

Hệ thống thực tế cần đảm bảo publisher **không tin mù quáng vào chuỗi “approved”** trong request. Publisher phải xác minh trạng thái approval từ nguồn có thẩm quyền và sự ràng buộc với nội dung artifact được triển khai.

## 5. Phân tách nhiệm vụ và quyền của người phê duyệt

**Separation of duties (SoD)** là nguyên tắc không để một cá nhân tự tạo, tự phê duyệt và tự kích hoạt chính sách làm tăng quyền của chính họ mà không có kiểm soát độc lập.

| Vai trò quy trình | Được làm gì? | Không nên mặc định được làm gì? |
| --- | --- | --- |
| **Policy author** | Soạn đề xuất, sửa candidate khi review yêu cầu | Tự phê duyệt change mình tạo |
| **Technical reviewer** | Kiểm tra syntax, rule interactions, hiệu năng | Tự kích hoạt production chỉ vì code “chạy” |
| **Security reviewer** | Phân tích leo thang đặc quyền, tenant, fail closed | Vượt qua business approval khi scope cần chủ sở hữu |
| **Business/data owner** | Xác nhận mục đích sử dụng và phạm vi dữ liệu | Cho phép vượt chính sách tenant/platform |
| **Authorized approver** | Phê duyệt revision trong tenant/scope và risk tier được giao | Phê duyệt ngoài tenant hoặc tự cấp thêm quyền duyệt |
| **Publisher/deployer** | Triển khai artifact đã duyệt sau kiểm tra gate | Thay nội dung artifact hoặc bỏ kiểm tra approval |
| **Auditor** | Đọc lịch sử quyết định và deployment trong phạm vi | Sửa/xóa bằng chứng approval gốc |

RBAC giúp gán các quyền như **policy:propose**, **policy:review**, **policy:approve**, **policy:publish**, **policy:revoke-approval**. ABAC và cấp đối tượng giúp hạn chế sâu hơn: approver tenant A chỉ duyệt policy tenant A, trừ khi có quyền platform được cấp riêng; reviewer có thể chỉ xử lý nhóm resource **invoice** hoặc một môi trường **staging**.

**Không được kiểm tra mỗi role tên Admin.** Một Tenant Admin có thể có quyền chỉnh policy của tenant mình, nhưng không được sửa global deny rule hoặc cấp cho mình quyền duyệt policy cấp nền tảng.

### Quy tắc độc lập

- Người tạo change không được là người duyệt duy nhất khi chính sách yêu cầu SoD.
- Với thay đổi rủi ro cao, có thể cần **ít nhất hai người duyệt độc lập** từ các vai trò/bộ phận khác nhau.
- Thẩm quyền của approver phải còn hiệu lực tại lúc ký duyệt và tại lúc publish theo yêu cầu policy; nếu bị thu hồi, gate có thể yêu cầu duyệt lại.
- Người duyệt không thể tránh kiểm soát bằng cách dùng hai tài khoản thuộc cùng người nếu hệ thống yêu cầu hai cá nhân độc lập.
- Delegation/acting-on-behalf phải ghi actor thực và kiểm tra phạm vi, thời hạn, tránh dùng nó để tự phê duyệt gián tiếp.
- Emergency override nếu tồn tại phải là quy trình đặc biệt được định nghĩa rõ, không phải bỏ qua SoD không để lại dấu vết.

Ví dụ một rule phê duyệt: thay đổi policy tenant thông thường cần một security reviewer; thay đổi mở rộng quyền export nhạy cảm cần thêm data owner độc lập; thay đổi deny-by-default hoặc tenant isolation cấp toàn hệ thống cần approval platform security và quy trình triển khai riêng. **Ma trận cụ thể do tổ chức quyết định theo rủi ro**, không có một số approver chung cho mọi hệ thống.

## 6. Phân loại rủi ro để chọn policy approval gate

| Loại thay đổi | Ví dụ | Phê duyệt/kiểm tra gợi ý |
| --- | --- | --- |
| **Giảm quyền có kiểm soát** | Thu hồi action không còn dùng | Review tác động outage, test đường hợp lệ, chuẩn bị rollback |
| **Mở rộng quyền giới hạn** | Thêm report:view cho một nhóm trong cùng tenant | Reviewer có quyền, positive/negative tests, scope review |
| **Mở rộng quyền nhạy cảm** | Thêm export:data, role:grant, secret:read | Security + data owner, test rò rỉ, step-up khi phù hợp |
| **Ảnh hưởng tenant isolation** | Sửa predicate subject.tenantId == resource.tenantId | Phê duyệt platform-level, test nhiều tenant và object |
| **Thay đổi policy combining algorithm** | Đổi deny-overrides sang permit-overrides | Phân tích toàn cục, test xung đột rules, rollout hạn chế |
| **Thay đổi quyền quản trị policy** | Cấp policy:approve/publish | SoD nghiêm ngặt, audit và chống tự nâng quyền |
| **Emergency fix** | Chặn ngay đường truy cập sai | Kênh khẩn cấp có TTL/giám sát/hậu kiểm nếu được phê duyệt |

Không giả định **giảm quyền** luôn ít rủi ro: rule quá chặt có thể làm hệ thống sản xuất ngừng hoạt động. Risk assessment nên xét **tính bảo mật, tính sẵn có, tenant count, tài nguyên bị ảnh hưởng, khả năng khôi phục và tính thuận nghịch**.

### Bộ thông tin tối thiểu của change request

~~~yaml
changeId: pc-104
policyId: report-access
scope:
  level: tenant
  tenantId: tenant-a
targetEnvironment: production
baseRevision: 17
candidateRevision: 18
candidateDigest: sha256:example-candidate-digest
riskTier: high
intent: "Cho nhóm Finance Exporter xuất báo cáo trong phạm vi D1"
requestedBy: user-alice
testsRequired:
  - tenant-isolation
  - resource-acl
  - export-scope
  - deny-precedence
rollbackTargetRevision: 17
~~~

Đây chỉ là tài liệu minh họa; digest thực phải được tính từ artifact canonical và kiểm chứng được, không nhận giá trị do client tự khai làm sự thật. Phần **intent** hỗ trợ người duyệt hiểu mục tiêu, không thay thế bằng chứng đánh giá thay đổi quyền thật.

## 7. Ràng buộc approval với nội dung bất biến

Đây là bất biến cốt lõi: **approver phải duyệt đúng policy artifact sẽ được kích hoạt**.

Một quy trình không an toàn:

1. Alice mở pull request thay đổi rule report:view.
2. Carol duyệt vì thay đổi chỉ ảnh hưởng tenant A.
3. Alice sửa thêm rule cấp quyền export toàn hệ thống sau lúc duyệt.
4. Pipeline chỉ kiểm tra trạng thái “PR đã approved” và triển khai nội dung cuối cùng.

Đó là **approval bypass do nội dung thay đổi sau duyệt**.

### Thiết kế chặt chẽ

Approval nên gắn với:

- **policy ID, tenant/scope và target environment**;
- **candidate revision ID + canonical content digest**;
- **base revision hoặc điều kiện tương thích** nếu policy phụ thuộc trạng thái trước đó;
- **risk tier** và bộ người duyệt bắt buộc;
- **test evidence** tương ứng với cùng digest (không dùng report test từ commit khác);
- **identity của approver**, thời gian, hạn dùng, trạng thái bị thu hồi hay không;
- **purpose/approval decision**, mã yêu cầu thay đổi và phạm vi được cấp phép.

Khi bất kỳ trường vật chất nào như nội dung policy, scope tenant, target environment hoặc effective semantics đổi, approval cũ **phải bị vô hiệu hoặc yêu cầu duyệt lại** theo policy; không được tự động mang sang revision mới.

### Kiểm chứng digest

~~~text
canonicalArtifact = canonicalEncode({
  schemaVersion,
  policyId,
  scope,
  rules,
  combiningAlgorithm,
  obligations,
  defaultDecision,
  dependencies
})

candidateDigest = SHA-256(canonicalArtifact)

approvalBinding = {
  changeId, policyId, candidateDigest, targetEnvironment,
  tenantScope, reviewerId, approvedAt, expiresAt
}
~~~

Một hash không bảo vệ được gì nếu người có quyền sửa cả artifact lẫn hồ sơ approval có thể ghi đè digest. Vì vậy cần **quyền ghi tách biệt, lịch sử append-only, kiểm soát nguồn dữ liệu, artifact repository có bảo vệ**; có thể ký hoặc attestation tùy mức rủi ro. **Digest chứng minh nội dung khớp với bản đã duyệt, không chứng minh bản đó an toàn**.

Trong workflow Git, nên yêu cầu review mới khi commit thay đổi, khóa branch chính, kiểm tra commit SHA/artifact digest, và thực thi deployment bằng service identity được cấp quyền riêng. Trong workflow quản lý qua database, revision cần immutable và gate kiểm tra trạng thái approval từ nguồn có thẩm quyền.

## 8. Policy-as-code và bằng chứng trước phê duyệt

Policy có thể lưu dưới dạng code, DSL, JSON, YAML hoặc record trong database. Dù hình thức khác nhau, quy trình review cần **bằng chứng máy kiểm chứng được**.

### Các loại kiểm tra

| Kiểm tra | Mục đích |
| --- | --- |
| **Schema/syntax validation** | Policy parse đúng, trường/enum hợp lệ |
| **Type checking** | Subject/action/resource/context được dùng đúng kiểu |
| **Rule linting** | Cảnh báo rule unreachable, wildcard hoặc điều kiện thiếu |
| **Positive tests** | Trường hợp có quyền vẫn PERMIT với scope đúng |
| **Negative tests** | Trường hợp sai quyền vẫn DENY/NOT_APPLICABLE |
| **Cross-tenant tests** | User tenant A không chạm tài nguyên tenant B |
| **Object-level tests** | Cùng role nhưng không có ACL không truy cập được object |
| **Deny-precedence tests** | Rule chặn bắt buộc không bị rule Permit rộng che lấp |
| **ABAC boundary tests** | Classification, trạng thái, giờ, rủi ro, device, ownership |
| **Obligation tests** | Step-up, approval, audit, row/column filtering còn hiệu lực |
| **Backward compatibility** | Service PEP/PDP cũ xử lý policy mới đúng hợp đồng |
| **Performance & load** | Policy mới không gây timeout/DoS cho PDP |

Đặc biệt quan trọng: **kiểm thử âm tính**. Một policy cho phép thêm đúng người mong muốn vẫn có thể vô tình cho phép cả người không mong muốn. Test chỉ chứng minh một trường hợp PERMIT là chưa đủ.

### Ví dụ ma trận policy test

| Principal | Tenant | Action | Resource | Kỳ vọng |
| --- | --- | --- | --- | --- |
| Alice, Finance Exporter | A | report:export | R17 của A, ACL cấp, D1 | PERMIT trong D1 nếu đủ nghĩa vụ |
| Bob, Viewer | A | report:export | R17 của A | DENY |
| Carol, Finance Exporter | B | report:export | R17 của A | DENY hoặc not visible |
| Alice | A | report:export | R18 của A, ACL không cấp | DENY |
| Alice | A | report:export | R17, yêu cầu cả D2 | DENY hoặc giới hạn D1 theo hợp đồng API |
| Alice | A | report:export | R17, step-up chưa đạt | Không thực thi; challenge/deny phù hợp |
| Alice | A | report:export | R17, PDP thiếu thuộc tính bắt buộc | Fail closed/INDETERMINATE |

Kết quả **PERMIT có scope D1** phải được kiểm tra cả ở query/serializer, không chỉ ở PDP. Policy change approval không bảo đảm an toàn nếu PEP bỏ qua row-level filter.

## 9. Phân tích thay đổi quyền trước và sau policy

Một diff văn bản có thể rất nhỏ nhưng tác động ngữ nghĩa lớn. Cần so sánh quyết định giữa policy cũ và candidate trên một tập tình huống có ý nghĩa:

~~~text
oldPolicy   newPolicy   Ý nghĩa
DENY        PERMIT      Quyền mở rộng, cần đánh giá rủi ro cao
PERMIT      DENY        Quyền bị thu hẹp, có thể gây outage
PERMIT D1   PERMIT D1,D2  Phạm vi dữ liệu bị mở rộng
PERMIT+MFA  PERMIT      Nghĩa vụ bảo vệ bị gỡ
DENY        DENY        Kết quả giống nhau, reason/metadata vẫn có thể đổi
~~~

Một kỹ thuật là **shadow evaluation**: chạy policy candidate trong chế độ chỉ đánh giá trên input được lựa chọn (hoặc đã ẩn danh/được bảo vệ), so sánh quyết định với policy active mà **không dùng kết quả candidate để cấp quyền**.

~~~mermaid
flowchart TD
    A[Trusted test inputs / protected sampled requests] --> B[Current policy]
    A --> C[Candidate policy, shadow mode]
    B --> D[Decision diff engine]
    C --> D
    D --> E[Risk report: broadened, narrowed, changed obligations]
    E --> F[Human reviewer + approval gate]
~~~

**Shadow traffic không thay thế test âm tính:** dữ liệu thực tế có thể không chứa các mẫu truy cập chéo tenant mà kẻ tấn công sẽ thử. Kết hợp test chủ động, các property/security invariants và so sánh ngữ nghĩa trong giới hạn engine hỗ trợ.

### Các bất biến không được vượt qua

- Default deny khi không có policy áp dụng.
- Tenant isolation và resource ownership/ACL không bị một role chung vô hiệu.
- Explicit deny hoặc deny-overrides được bảo toàn nếu đó là yêu cầu thiết kế.
- Action cấp role, sửa policy và export dữ liệu nhạy cảm vẫn yêu cầu nghĩa vụ phù hợp.
- Không phụ thuộc vào việc ẩn nút frontend; enforcement ở server.
- Không có đường API/worker/bulk/export dùng policy cũ hoặc bỏ policy sau khi triển khai.

## 10. Kiểm soát đặc biệt với thay đổi rule quản trị và policy engine

Các thay đổi dưới đây cần được coi là **high-risk policy changes**:

- Cho phép một role sửa RBAC/ABAC rules hoặc cấp quyền **policy:approve**.
- Đổi policy combination từ deny-overrides sang permit-overrides.
- Cho phép truy cập xuyên tenant, tenant-wide wildcard, object wildcard.
- Gỡ yêu cầu step-up, approval độc lập hoặc audit bắt buộc.
- Thay đổi cách xác định principal hoặc chấp nhận tenantId do client khai.
- Tạo đường bypass emergency không có hạn hoặc không có giám sát.
- Sửa policy cho **chính hệ thống quản lý policy**.

### Vòng phụ thuộc quản trị

Nếu người dùng có thể tự cấp **policy:approve** bằng cách sửa chính policy kiểm soát quyền approve, quá trình phê duyệt có thể tự mở khóa. Cần có **bootstrap/root policy** hoặc cơ chế quản trị cấp cao hơn, tách biệt với policy tenant thông thường, bảo vệ quyền sửa và phê duyệt các rule thuộc vùng tin cậy này.

Với những policy gốc, nên áp dụng phân tách nhiệm vụ mạnh hơn và môi trường triển khai riêng. Không để một policy candidate chưa được duyệt tự được sử dụng để quyết định **ai có quyền duyệt chính nó**.

## 11. Hạn dùng, thu hồi approval và thay đổi trong lúc chờ

Approval có thể trở nên không còn hợp lệ ngay cả khi policy content không đổi:

1. Người duyệt mất role hoặc bị vô hiệu hóa tài khoản.
2. Thay đổi được đề xuất cho tenant/môi trường khác.
3. Base policy revision đã thay đổi khiến ngữ nghĩa candidate không còn giống lúc đánh giá.
4. Bằng chứng test đã quá hạn hoặc không tương ứng với dependency mới.
5. Quy tắc approval mới yêu cầu thêm người duyệt hoặc review một loại rủi ro mới.
6. Phê duyệt bị rút lại do phát hiện lỗi bảo mật.

Vì vậy, approval record nên có trạng thái rõ **APPROVED/REVOKED/EXPIRED/SUPERSEDED** và được kiểm tra tại publish gate. Một record APPROVED trong database không nên được coi là hiệu lực vĩnh viễn.

### Phòng lỗi TOCTOU

Nếu gate kiểm tra policyDigest=x, thấy đủ approvals, rồi một luồng khác sửa candidate hoặc kích hoạt baseRevision mới trước lúc publish, hệ thống có nguy cơ **time-of-check to time-of-use**. Candidate phải immutable; bước ghi publication intent cần dùng lock/version CAS trong transaction hoặc một giao thức nhất quán tương đương.

**Approval là quyền cho đúng revision**, không phải một tấm vé dùng lại cho mọi revision về sau. Một approver ký cho phiên bản policy A không tự duyệt rollback về A sau nhiều tháng nếu điều kiện hiện tại đã thay đổi; việc rollback cần quy trình được thiết kế và đánh giá rủi ro phù hợp.

## 12. Thiết kế dữ liệu phê duyệt và bảo vệ tính toàn vẹn

Một hệ thống quản lý policy nên lưu **revision bất biến** và **approval event** như hai tập dữ liệu riêng. Không cần sao chép nguyên policy vào mỗi approval; chỉ cần tham chiếu có thể kiểm chứng tới nội dung đã đóng băng.

### Mô hình dữ liệu tham khảo

~~~sql
CREATE TABLE policy_revisions (
  revision_id UUID PRIMARY KEY,
  policy_id UUID NOT NULL,
  tenant_id UUID,
  target_environment TEXT NOT NULL,
  base_revision_id UUID,
  content_digest TEXT NOT NULL,
  content_uri TEXT NOT NULL,
  risk_tier TEXT NOT NULL,
  created_by UUID NOT NULL,
  created_at TIMESTAMPTZ NOT NULL,
  status TEXT NOT NULL,
  UNIQUE(policy_id, tenant_id, target_environment, content_digest)
);

CREATE TABLE policy_approval_events (
  event_id UUID PRIMARY KEY,
  revision_id UUID NOT NULL REFERENCES policy_revisions(revision_id),
  approver_id UUID NOT NULL,
  decision TEXT NOT NULL,
  authority_scope TEXT NOT NULL,
  approval_policy_version TEXT NOT NULL,
  reviewed_content_digest TEXT NOT NULL,
  test_attestation_ref TEXT,
  decided_at TIMESTAMPTZ NOT NULL,
  expires_at TIMESTAMPTZ,
  event_type TEXT NOT NULL
);

CREATE TABLE active_policy_bindings (
  policy_id UUID NOT NULL,
  tenant_key TEXT NOT NULL,
  target_environment TEXT NOT NULL,
  active_revision_id UUID NOT NULL,
  binding_version BIGINT NOT NULL,
  PRIMARY KEY (policy_id, tenant_key, target_environment)
);
~~~

**Đây là schema minh họa, không phải migration hoàn chỉnh.** Trong production cần ràng buộc FK, định danh tenant toàn cục (ví dụ tenant key chuẩn thay cho NULL), check constraint cho enum, uniqueness theo semantics SQL thực tế, bảo vệ trạng thái immutable, quyền cập nhật và chỉ mục phù hợp. Tránh giả định **UNIQUE** luôn xử lý NULL như một tenant duy nhất ở mọi cơ sở dữ liệu.

Hai chi tiết quan trọng:

- **policy_revisions.content_digest** là digest của artifact thực sự được kiểm chứng; bản nguồn artifact phải immutable hoặc có chứng thực tính toàn vẹn. Không cho author sửa content_uri trỏ sang nội dung khác sau khi review.
- **policy_approval_events** nên là các **sự kiện append-only**; nếu thu hồi approval, ghi event REVOKED hoặc cập nhật trạng thái trong hệ thống có audit bất biến thay vì âm thầm xóa lịch sử phê duyệt. Effective approval được tính từ các event còn hiệu lực.

### Không lấy số approval bằng cách đếm số dòng

Một approver bấm Approve hai lần hoặc gửi retry không tạo ra hai người duyệt độc lập. Phải đếm **distinct approved people/independent roles**, lọc những event đã thu hồi, hết hạn, sai revision, sai tenant hay sai policy approval version.

Đối với quy định “hai người độc lập”, điều kiện có thể là hai **định danh người** khác nhau, và trong trường hợp nghiêm ngặt có thêm điều kiện tổ chức/phân cấp hoặc SoD. Hai service accounts hoặc hai tài khoản của cùng một người không tự thỏa quy định độc lập.

### Approval evidence và audit

Một sự kiện phê duyệt có thể có:

~~~json
{
  "eventType": "POLICY_APPROVAL_GRANTED",
  "eventId": "evt-ap-901",
  "changeId": "pc-104",
  "revisionId": "rev-18",
  "policyId": "report-access",
  "tenantId": "tenant-a",
  "targetEnvironment": "production",
  "candidateDigest": "sha256:illustrative-digest",
  "approvedBy": "security-reviewer-7",
  "approvalRole": "tenant-security-reviewer",
  "approvalPolicyVersion": "approval-matrix-v4",
  "reviewedTestAttestationRef": "ci-run-781",
  "decision": "APPROVED",
  "occurredAt": "2026-11-28T08:00:00Z",
  "expiresAt": "2026-12-05T08:00:00Z"
}
~~~

**Approval record là dữ liệu bảo mật**, có thể tiết lộ policy, tổ chức, quyền đặc biệt và hoạt động quản trị. Quyền xem, tìm kiếm, export hoặc hủy/thu hồi approval cần authorization riêng và audit tương ứng.

## 13. Ví dụ TypeScript: Phê duyệt một policy revision

Ví dụ dùng kiểu dữ liệu minh họa, tách **người phê duyệt** khỏi **người đề xuất**. Những hàm repository và policy engine dưới đây phải được hiện thực riêng.

~~~typescript
type Principal = {
  userId: string;
  tenantId: string | null;
  principalType: "user" | "service";
};

type PolicyRevision = {
  id: string;
  policyId: string;
  tenantId: string | null;
  targetEnvironment: "staging" | "production";
  contentDigest: string;
  baseRevisionId: string;
  authorId: string;
  riskTier: "low" | "medium" | "high" | "critical";
  status: "IN_REVIEW" | "APPROVED" | "REJECTED";
  version: number;
};

type ReviewApproval = {
  revisionId: string;
  approverId: string;
  contentDigest: string;
  targetEnvironment: string;
  approvalMatrixVersion: string;
  testAttestationRef: string;
  approvedAt: string;
};

async function approvePolicyRevision(
  actor: Principal,
  revisionId: string,
  submittedDigest: string,
  requestId: string
) {
  return database.transaction(async tx => {
    const revision: PolicyRevision | null =
      await tx.policyRevisions.findForUpdate(revisionId);
    if (!revision || revision.status !== "IN_REVIEW") {
      throw new Error("REVISION_NOT_REVIEWABLE");
    }
    if (revision.contentDigest !== submittedDigest) {
      throw new Error("CONTENT_CHANGED_REVIEW_REQUIRED");
    }

    // Không dùng candidate policy chưa duyệt để xác định
    // chính ai có quyền phê duyệt candidate đó.
    await approvalAuthority.assertCanApprove({
      actor,
      policyId: revision.policyId,
      tenantId: revision.tenantId,
      targetEnvironment: revision.targetEnvironment,
      riskTier: revision.riskTier,
      action: "policy:approve",
      transaction: tx
    });

    await separationOfDuties.assertIndependent({
      approverId: actor.userId,
      authorId: revision.authorId,
      revision,
      transaction: tx
    });

    const attestation =
      await validationArtifacts.getTrustedAttestation({
        revisionId: revision.id,
        digest: revision.contentDigest
      });
    if (!attestation.passedMandatoryChecks) {
      throw new Error("MANDATORY_POLICY_TESTS_FAILED");
    }

    const approval: ReviewApproval = {
      revisionId: revision.id,
      approverId: actor.userId,
      contentDigest: revision.contentDigest,
      targetEnvironment: revision.targetEnvironment,
      approvalMatrixVersion:
        await approvalAuthority.currentMatrixVersion(),
      testAttestationRef: attestation.id,
      approvedAt: serverClock.isoTimestamp()
    };

    // Unique approval identity + idempotency theo revision và
    // reviewer; retry không được nhân đôi quorum.
    await tx.approvalEvents.appendUniqueApproval(approval);
    await tx.auditOutbox.append({
      eventType: "POLICY_APPROVAL_GRANTED",
      requestId,
      policyId: revision.policyId,
      revisionId: revision.id,
      actorId: actor.userId,
      tenantId: revision.tenantId,
      candidateDigest: revision.contentDigest,
      approvalMatrixVersion: approval.approvalMatrixVersion
    });

    // Không kích hoạt policy tại endpoint approve.
    return { revisionId: revision.id, approvalRecorded: true };
  });
}
~~~

**Các điểm cần điều chỉnh cho production:**

1. **Approval authority** phải đọc trạng thái phân quyền đáng tin cậy và đủ mới; không dùng quyền được định nghĩa bởi chính candidate chưa duyệt để tự phê duyệt. Quyền của actor có thể bị thu hồi giữa lúc kiểm tra và commit; cần version/consistency phù hợp.
2. **Validation artifact** phải chứng minh test thực sự chạy cho đúng digest và dependency, không chỉ dựa vào URL log CI do client cung cấp.
3. **Approval event** nên có hạn dùng, approval role, phạm vi tenant/môi trường và actor thực khi ủy quyền; mã ví dụ rút gọn một số metadata.
4. **Chỉ ghi approval** chưa tạo ra trạng thái APPROVED có hiệu lực nếu chưa đủ quorum. Có thể tính effective status từ ledger events hoặc cập nhật state atomically sau kiểm tra.
5. **Không để một người approve một revision nhiều lần** tạo thành quorum; unique key phải bao gồm identity và quy tắc điều chỉnh khi rút lại/approve lại.
6. Nếu audit là điều kiện bắt buộc, việc ghi event trong outbox phải thành công cùng transaction approval. Sự kiện ngoài transaction có thể bị mất.

## 14. Cổng publish: Không triển khai chỉ vì thấy APPROVED

Đây là nơi một quy trình approval thường bị bypass. Publisher hoặc CI/CD deployment service phải **xác minh lại sự phù hợp với chính sách approval và nội dung artifact** trước khi tạo publication intent.

### Các điều kiện tối thiểu của publish gate

1. Candidate revision bất biến tồn tại, digest artifact đúng, source đáng tin.
2. Target tenant và environment khớp approval được cấp.
3. **Đủ số người và vai trò duyệt độc lập**, còn hiệu lực; không bị revoke/expire.
4. Reviewer đã xem đúng digest, risk tier và phạm vi; không có commit mới thay đổi nội dung.
5. Test/lint/impact attestations tương ứng với digest và policy matrix hiện hành theo quy định.
6. Base revision phù hợp active binding; không có cập nhật đồng thời chưa được review.
7. Người/đơn vị yêu cầu publish có quyền **policy:publish** trong scope này.
8. Change window, emergency procedure hoặc feature flag đáp ứng chính sách triển khai.
9. Có kế hoạch rollout, theo dõi, rollback và audit provenance.

### Pseudocode publish gate

~~~typescript
async function requestPolicyPublication(
  publisher: Principal,
  revisionId: string,
  expectedActiveRevisionId: string,
  operationId: string
) {
  return database.transaction(async tx => {
    const revision =
      await tx.policyRevisions.findImmutable(revisionId);
    const binding = await tx.policyBindings.findForUpdate({
      policyId: revision.policyId,
      tenantId: revision.tenantId,
      environment: revision.targetEnvironment
    });

    if (binding.activeRevisionId !== expectedActiveRevisionId) {
      throw new Error("BASE_POLICY_REVISION_CHANGED");
    }

    await publishAuthority.assertCanPublish({
      principal: publisher,
      policy: revision,
      transaction: tx
    });

    // Quorum phải tính từ approval hợp lệ, khác người và đúng
    // digest/tenant/environment/risk/matrix version.
    const approvals = await tx.approvalEvents.effectiveFor(revision.id);
    const matrix = await approvalAuthority.currentMatrixFor(revision);
    if (!matrix.isSatisfiedBy(approvals, revision)) {
      throw new Error("APPROVAL_QUORUM_NOT_SATISFIED");
    }

    const testEvidence =
      await attestations.verifiedForDigest(revision.contentDigest);
    if (!testEvidence.passes(matrix.requiredTestSuites)) {
      throw new Error("POLICY_VALIDATION_NOT_CURRENT");
    }

    const artifact =
      await immutableArtifactStore.getVerified(revision.id);
    if (artifact.digest !== revision.contentDigest) {
      throw new Error("ARTIFACT_DIGEST_MISMATCH");
    }

    // Không kích hoạt rải rác nhiều vùng ngay trong transaction.
    // Chỉ tạo publication intent được bảo vệ và có version CAS.
    const intent = await tx.policyPublicationIntents.insertUnique({
      operationId,
      revisionId: revision.id,
      baseRevisionId: binding.activeRevisionId,
      targetEnvironment: revision.targetEnvironment,
      tenantId: revision.tenantId,
      status: "READY_TO_DEPLOY"
    });

    await tx.auditOutbox.append({
      eventType: "POLICY_PUBLICATION_AUTHORIZED",
      operationId,
      actorId: publisher.userId,
      revisionId: revision.id,
      contentDigest: revision.contentDigest,
      tenantId: revision.tenantId
    });
    return intent;
  });
}
~~~

Ví dụ cố ý chỉ tạo **publication intent**. Triển khai thực tế tới PDP fleet là một bước khác, có kiểm soát trạng thái, xác minh artifact và xác nhận activation. Nếu hệ thống chỉ có một database authoritative, có thể thiết kế cập nhật active binding trong transaction với version CAS; nếu nhiều vùng/PDP instances thì cần protocol rollout và quy tắc khi một phần không load được.

**Cảnh báo TOCTOU:** Các bước kiểm tra approval matrix, artifact và version có thể phụ thuộc dịch vụ ngoài database. Muốn có bảo đảm mạnh, cần chứng minh rằng dữ liệu được đọc có phiên bản nhất quán hoặc được ràng buộc bằng snapshot, signature, lock hay compare-and-swap. Việc chạy transaction trong một database không tự khóa trạng thái ở những hệ thống bên ngoài.

## 15. Policy rollout, policy version và cache invalidation

Một revision được approve và publish chưa chắc được mọi PDP sử dụng ngay. Trong mô hình phân tán:

- PDP instance A đã load revision 18.
- PDP instance B còn revision 17.
- PEP có thể đang cache PERMIT tính từ revision 17.
- Worker chạy job được lập từ trước vẫn giữ context authorization cũ.

Muốn quản lý rủi ro, rollout nên có:

**Version pinning:** Mọi quyết định cần biết policy ID/version được dùng. PEP có thể từ chối hoặc đánh giá lại khi policy version không đáp ứng version hiệu lực của tenant/action.

**Revision/epoch invalidation:** Khi policy active thay đổi, cập nhật epoch/revision từ nguồn đáng tin để cached PDP responses của revision cũ không còn được coi là hợp lệ. Một thông báo pub/sub đơn thuần có thể đến muộn; với quyền nhạy cảm cần kiểm tra nguồn version nhất quán.

**Canary rollout:** Chỉ gửi phần lưu lượng/tenant được phê duyệt tới revision mới, theo dõi tỷ lệ PERMIT/DENY, INDETERMINATE, latency và lỗi ứng dụng. Canary phải được thiết kế để không phá ranh giới tenant hoặc sử dụng candidate như Permit thật khi chưa qua gate.

**Shadow evaluation:** So sánh candidate với active mà không dùng kết quả candidate để cấp quyền; thích hợp trước activation hoặc trong giai đoạn điều tra khác biệt.

**Rollback:** Khi phát hiện lỗ hổng, có thể dùng publication intent đưa revision an toàn trở lại, nhưng cũng phải kiểm tra tính tương thích hiện tại, approval/đường khẩn cấp và ghi audit. “Quay lại phiên bản cũ” có thể không an toàn nếu data model, service contract hoặc dependency đã đổi.

### Trường hợp bảo mật cần ưu tiên deny

Nếu revision mới đóng một lỗ hổng truy cập nghiêm trọng, trong lúc rollout không thể giả định mọi PEP đã chặn được. Có thể cần **tạm ngăn action nhạy cảm**, dùng deny gate độc lập hoặc chặn route trong giai đoạn chuyển đổi, kèm audit và kế hoạch khôi phục. Không dựa vào kết quả cache cũ chỉ vì lỗi PDP hoặc policy store.

## 16. Đường emergency change và quyền break-glass

Một thay đổi để chặn truy cập sai có thể cần phát hành khẩn cấp ngoài lịch. Tuy nhiên emergency không đồng nghĩa “bất kỳ admin nào được sửa mọi policy”.

Một quy trình hợp lệ có thể gồm:

- Phân loại **emergency security fix** với lý do và incident ID cụ thể.
- Giới hạn người được kích hoạt, tenant/đối tượng/action, phạm vi và thời hạn (TTL).
- Yêu cầu xác thực mạnh, một hoặc nhiều người phê duyệt độc lập khi khả thi.
- Bằng chứng tự động tối thiểu: syntax, default deny, tenant isolation, những regression quan trọng.
- Ghi immutable audit về ai kích hoạt, artifact digest, ai duyệt, phạm vi và thời điểm.
- Giới hạn chính sách tạm và yêu cầu review hậu kiểm sau sự cố; không biến emergency thành quyền vĩnh viễn.
- Kịch bản khi người phê duyệt không khả dụng phải được chấp thuận từ trước bởi cơ chế quản trị cấp cao, có kiểm soát khác bù đắp.

**Phân biệt:** Một người dùng có **break-glass access grant** để xử lý sự cố không có nghĩa có quyền sửa quy trình phê duyệt policy. Nếu emergency policy change dùng đường đặc biệt, vẫn cần kiểm soát tính toàn vẹn của revision và audit.

## 17. Logging, audit và truy vết policy approval

Audit cần trả lời những câu hỏi sau:

- Ai đề xuất policy change và với mục đích gì?
- Candidate digest, base revision, scope tenant/environment và risk tier là gì?
- Ai review, ai approve/reject, thẩm quyền ở thời điểm đó và có độc lập hay không?
- Test nào chạy trên đúng revision nào, kết quả và lý do exception?
- Approval nào đã bị rút lại/hết hạn, được thay thế bởi approval mới nào?
- Ai ra lệnh publish, khi nào artifact được load và tenant nào đã kích hoạt?
- Có rollback, fail closed, deployment error hoặc thay đổi bất thường sau publish không?

### Ví dụ sự kiện

~~~json
{
  "eventType": "POLICY_REVISION_ACTIVATED",
  "eventId": "evt-9012",
  "operationId": "policy-release-83",
  "occurredAt": "2026-11-28T09:00:00Z",
  "actorId": "policy-deployer-service",
  "initiatingActorId": "user-operator-2",
  "policyId": "report-access",
  "tenantId": "tenant-a",
  "environment": "production",
  "oldRevisionId": "rev-17",
  "newRevisionId": "rev-18",
  "newContentDigest": "sha256:illustrative-digest",
  "approvalSetRef": "approval-set-104",
  "testAttestationRef": "ci-run-781",
  "result": "ACTIVATED"
}
~~~

Một deployment record phải phản ánh **sự thật**: nếu chỉ gửi artifact tới publisher, event là PUBLISH_REQUESTED; nếu PDP đang load không đồng đều, event có thể là PARTIALLY_ROLLED_OUT; chỉ ghi ACTIVATED khi đã đáp ứng định nghĩa activation của hệ thống.

Audit có thể là dữ liệu nhạy cảm, chứa thông tin về quyền quản trị, cấu trúc policy và tenant. Không ghi token, private key, raw credential hay toàn bộ nội dung policy nhạy cảm vào log đại trà. Bảo vệ quyền xem/xuất audit, giữ provenance, correlation IDs và retention theo chính sách tổ chức.

Với thay đổi policy bắt buộc có audit, transactional outbox hoặc cơ chế lưu bền vững tương đương giúp tránh tình huống phê duyệt/kích hoạt đã ghi trong database nhưng không có bằng chứng. Outbox không tự bảo đảm audit store nhận tức thì; cần retry, idempotency và theo dõi backlog.

## 18. Những anti-pattern của Policy approval

**1. Tự duyệt chính mình.** Người tạo policy có quyền policy:approve và publisher không kiểm tra SoD. Hậu quả: leo thang đặc quyền kín đáo. Sửa: tách quyền, kiểm tra actor identity và thẩm quyền thực tế.

**2. Approve một nhánh, deploy một commit khác.** Trạng thái PR “approved” còn hiệu lực sau khi code đã sửa. Sửa: bind approval vào immutable artifact digest và yêu cầu review lại nếu digest thay đổi.

**3. Duyệt theo role chung không giới hạn tenant.** Tenant Admin A duyệt policy của tenant B. Sửa: authorization trên chính change request và target scope.

**4. Chỉ test PERMIT.** Policy mới cho đúng nhóm nhưng cũng cho nhiều nhóm không mong muốn. Sửa: negative tests, quyền ngoài tenant, ACL, deny precedence và property tests.

**5. Không xem nghĩa vụ là một phần policy.** Rule vẫn PERMIT nhưng bỏ MFA, audit hoặc approval. Sửa: diff cả effective scope và obligations.

**6. Mọi approval không bao giờ hết hạn.** Approver đã bị thu hồi quyền vẫn được dùng làm căn cứ publish sau nhiều tháng. Sửa: hiệu lực và thẩm quyền được kiểm tra tại gate theo quy định.

**7. Kiểm tra gate ở UI nhưng để CI/CD deploy trực tiếp.** Một API hoặc service account đặc quyền bỏ qua workflow. Sửa: gate nằm phía server và có rào chắn tại publisher/artifact registry.

**8. Auto-rollback không có đánh giá.** Candidate lỗi thì quay về policy cũ mặc dù policy cũ vừa bị phát hiện lỗ hổng hoặc hệ thống đã đổi data schema. Sửa: chọn rollback target có kiểm chứng và có emergency gate.

**9. Chỉ dùng Git commit SHA để chứng minh người duyệt.** Commit là tham chiếu nội dung, không tự xác nhận authority/quorum. Sửa: liên kết commit/digest với approval events và security controls.

**10. Tin rằng ACTIVE tức mọi PEP đã áp dụng.** Replica/PDP cache còn version cũ. Sửa: xác định semantics activation, theo dõi version và áp dụng consistency/revocation SLA.

**11. Dùng policy candidate để tính ai được approve candidate.** Candidate tự thêm rule cho author. Sửa: approval authority độc lập hoặc dựa trên policy hiện hành được bảo vệ, không dựa trên bản đang xin duyệt.

**12. Gộp nhiều thay đổi không liên quan để lách review.** Một phần code không nhạy cảm che thay đổi cấp quyền rộng. Sửa: phân tích semantic diff, thay đổi risk tier theo tác động lớn nhất và chia proposal khi phù hợp.

## 19. Tình huống thực hành: Mở quyền export báo cáo

Một hệ thống SaaS có:

| Thành phần | Vai trò/phạm vi |
| --- | --- |
| Alice | Policy Author của tenant A |
| Bob | Technical Reviewer tenant A |
| Carol | Data Owner của tenant A |
| Dave | Security Reviewer cấp platform |
| Eve | Tenant Admin của tenant B |
| Current policy v17 | Analyst chỉ xem báo cáo được ACL cấp trong tenant, giới hạn phòng ban |
| Candidate policy v18 | Thêm action report:export cho Finance Exporter trên dữ liệu D1 |
| Hệ thống | Có RBAC, ABAC, object ACL, tenant isolation, step-up cho export |

Workflow yêu cầu review độc lập của Security và Data Owner cho thay đổi export nhạy cảm, cùng tập negative tests cross-tenant/ACL/data scope. Candidate được lưu với digest H18.

### Câu hỏi

1. Alice vừa tạo candidate vừa gửi yêu cầu tự approve: có hợp lệ không?
2. Bob review code nhưng không có thẩm quyền Data Owner: có thay Carol duyệt một mình được không?
3. Carol phê duyệt H18, sau đó Alice sửa rule thành export mọi phòng ban và tạo digest H19. Approval H18 có dùng cho H19 không?
4. Eve có role Tenant Admin ở tenant B. Có được phê duyệt thay đổi policy tenant A không?
5. Candidate v18 pass positive test của Alice nhưng cho user tenant B export R17 của tenant A. Được phê duyệt không?
6. Security Reviewer Dave đã bị thu hồi quyền trước publish. Publisher nên làm gì?
7. Policy v17 có deny khi device posture không đạt; v18 vô tình bỏ nghĩa vụ này nhưng vẫn trả PERMIT cho ca bình thường. Vì sao diff text chưa đủ?
8. Dịch vụ CI/CD chỉ nhận revisionId và bỏ qua kiểm tra digest/approval, rồi triển khai một artifact khác. Đây là lỗi gì?
9. Sau activate v18 ở vùng A, vùng B vẫn dùng v17 và cache old PERMIT. Có thể tuyên bố rollout hoàn tất không?
10. Cần rollback gấp vì v18 gây lỗi. Có được tự động trở lại bất kỳ revision cũ nào không?

### Đáp án và lý giải

1. **Không** theo SoD của workflow. Tác giả không thể là approver độc lập của chính thay đổi họ tạo.
2. **Không.** Review kỹ thuật không thay thế authority của Data Owner; cần đủ vai trò/quorum được định nghĩa cho risk tier.
3. **Không.** Phê duyệt gắn với digest H18. H19 là revision khác, phải review/test/approve lại.
4. **Không** nếu Eve chỉ có quyền tenant B. Quyền admin không tự xuyên tenant.
5. **Không.** Kiểm thử âm tính phát hiện vi phạm ranh giới tenant là blocker; không thể chấp nhận nhờ test PERMIT thành công.
6. Cổng publish phải kiểm tra authority/quorum theo quy định tại thời điểm publish, yêu cầu approval thay thế nếu còn thiếu.
7. Vì nghĩa vụ và effective scope là một phần ngữ nghĩa chính sách; so sánh PERMIT/DENY bình thường không phát hiện bỏ bảo vệ trên ca rủi ro.
8. **Approval/artifact substitution bypass**. Publisher cần xác minh artifact digest và trạng thái approval từ nguồn tin cậy.
9. **Chưa.** Định nghĩa activation/rollout cần kiểm soát coverage, policy version, cache freshness và trạng thái PDP/PEP thực tế.
10. **Không.** Rollback target cần đủ tương thích và an toàn trong bối cảnh mới, đi qua chính sách rollback/emergency được định nghĩa và có audit.

## 20. Ma trận kiểm thử workflow và publish gate

Kiểm thử theo **API/integration level** để chứng minh quyền và trạng thái thực thi thực sự, không chỉ kiểm tra nút Approve trong frontend.

| Tình huống | Kỳ vọng |
| --- | --- |
| Author không có policy:approve | Không approve được candidate |
| Author cố tự approve thay đổi cần SoD | Bị từ chối; audit lý do phù hợp |
| Hai tài khoản thuộc cùng một người trong quorum độc lập | Không được đếm thành hai approver nếu policy yêu cầu hai cá nhân |
| Approver tenant B duyệt policy tenant A | Bị từ chối ở server |
| Tenant approver cố duyệt global policy | Bị từ chối nếu thiếu platform scope |
| Digest candidate đổi sau approval | Approval cũ không áp dụng cho revision mới |
| Environment staging được duyệt, publish production | Bị từ chối khi thiếu production approval |
| Risk tier tăng sau test | Quorum/test mới được áp dụng, không reuse lỏng |
| Approval hết hạn hoặc bị revoke | Publisher từ chối khi không đủ quorum |
| Approver mất authority trước publish | Kết quả theo policy hiện hành; yêu cầu reapproval nếu cần |
| CI artifact được tạo từ digest khác | Cổng publish từ chối |
| Test negative cross-tenant thất bại | Không cho publish |
| Policy mới xóa deny override | Security tests/semantic diff phát hiện và chặn khi trái invariant |
| Hai publish cạnh tranh cùng base revision | Version CAS cho phép một intent phù hợp, không ghi đè âm thầm |
| Client gửi status=APPROVED tự khai | Backend không tin trạng thái từ request |
| CI/CD service deploy không có publish authority | Bị từ chối ở deployment gate |
| PDP lỗi khi load policy mới | Không tự chấp nhận policy không kiểm chứng; xử lý fail closed/rollback theo policy |
| Rollout một phần, cache revision cũ | Giám sát phát hiện version mismatch; không tuyên bố hoàn tất |
| Publisher retry cùng operationId | Idempotent; không tạo nhiều activation không kiểm soát |
| Audit outbox insert lỗi ở bước bắt buộc | Transaction rollback hoặc không công bố thành công |
| Job/CLI/admin API chỉnh policy ngoài workflow | Không bypass approval; log và cảnh báo |
| Emergency change hết hạn | Tự thu hồi/hậu kiểm theo thiết kế; không tạo quyền vĩnh viễn |

### Ví dụ integration test minh họa

~~~typescript
it("requires reapproval after candidate digest changes", async () => {
  const change = await fixture.createPolicyChange({
    tenantId: "tenant-a",
    authorId: "alice",
    targetEnvironment: "production",
    digest: "H18"
  });
  await fixture.approveAs("carol", change.id, "H18");
  await fixture.approveAs("dave", change.id, "H18");

  // Khi chỉnh policy, backend tạo revision mới H19.
  const changed = await fixture.revisePolicy(change.id, "H19");
  const result = await api.requestPublishAs(
    "publisher", changed.revisionId
  );
  expect([403, 409, 422]).toContain(result.status);
  expect(await fixture.activePolicyDigest("tenant-a")).not.toBe("H19");
});

it("rejects approval from outside the policy tenant", async () => {
  const change = await fixture.policyRevision({
    tenantId: "tenant-a",
    digest: "H18"
  });
  const result = await api.approvePolicyAs("eve-tenant-b", change.id);

  expect([403, 404]).toContain(result.status);
  expect(await fixture.effectiveApprovals(change.id)).toHaveLength(0);
});

it("rejects publish when required review evidence is stale", async () => {
  const change = await fixture.approvedPolicyRevision({
    tenantId: "tenant-a",
    digest: "H18"
  });
  await fixture.invalidatePolicyTestAttestation(change.id);

  const result = await api.requestPublishAs(
    "publisher", change.revisionId
  );
  expect([403, 409, 422]).toContain(result.status);
  expect(await fixture.isRevisionActive(change.revisionId)).toBe(false);
});
~~~

Mã kiểm thử minh họa dùng helper giả định. Mã HTTP 403/409/422 chỉ là các lựa chọn theo hợp đồng API; bất biến cốt lõi là **không phê duyệt hay kích hoạt trái điều kiện**. Đối với policy lưu tại Git, test cần xác minh commit/digest thực tế được deploy; đối với policy lưu database, test cần mô phỏng transaction concurrency và kiểm tra state transition.

## 21. Checklist trước khi cho phép policy mới có hiệu lực

- [ ] Candidate revision có ID/digest bất biến, target tenant, environment, base revision và risk tier rõ ràng.
- [ ] Phân biệt policy approval với action approval; không coi approval là một Permit cho người dùng cuối.
- [ ] Quyền policy:propose/review/approve/publish/revoke được kiểm tra ở server theo RBAC/ABAC, tenant và object scope.
- [ ] Có SoD phù hợp: tác giả không thể tự duyệt khi yêu cầu review độc lập; quorum đếm người và vai trò thật.
- [ ] Approval gắn vào exact digest, content schema, policy scope, environment và evidence đã được kiểm chứng.
- [ ] Khi nội dung, scope, base policy hoặc risk tier đổi, approval cũ không tự được dùng lại.
- [ ] Kiểm tra quyền của approver còn hiệu lực, approval chưa hết hạn/thu hồi tại publish gate theo chính sách.
- [ ] CI chạy syntax/type/lint, positive/negative, BOLA/IDOR, cross-tenant và ABAC boundary tests.
- [ ] Phân tích cả effective data scope, obligations, deny precedence, access expansion và nguy cơ outage.
- [ ] Publisher xác minh artifact provenance/digest, đủ approvals, test attestations và quyền publish.
- [ ] Publication intent/version CAS chống cạnh tranh, không để thao tác khác thay artifact sau approval.
- [ ] Chính sách gốc điều khiển quyền duyệt/publish không cho candidate tự nâng quyền approval.
- [ ] Rollout/canary/shadow có version tracking, cache invalidation và giới hạn rủi ro rõ ràng.
- [ ] Rollback/emergency có quy trình phê duyệt, phạm vi, thời hạn và audit riêng.
- [ ] Audit ghi đề xuất, review, approval/revocation, publish, activation, rollback và kết quả thực tế.
- [ ] Kiểm thử bypass từ API, CLI, CI/CD, job và service account; không chỉ kiểm tra frontend.

**Ghi nhớ:** Policy approval bảo vệ **quy trình thay đổi quyền** bằng cách chỉ cho phép một **policy revision cụ thể**, có phạm vi rõ ràng, được **người có thẩm quyền độc lập** đánh giá và có **bằng chứng kiểm thử phù hợp** đi tới bước triển khai. Phê duyệt không thay thế enforcement tại server; khi publish phải kiểm tra lại digest, điều kiện hiệu lực, version và quyền của publisher. Một policy được triển khai an toàn cần kiểm soát từ đề xuất đến audit, activation, cache invalidation và khả năng phục hồi.
