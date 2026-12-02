# Production promotion cho thay đổi phân quyền

**Production promotion** là quá trình đưa một phiên bản phần mềm, cấu hình hoặc policy đã được kiểm tra qua các môi trường phát triển và kiểm thử để triển khai vào production theo quy trình có kiểm soát. Với hệ thống phân quyền, một thay đổi nhỏ trong policy có thể mở quyền đọc dữ liệu, cho phép sửa tài nguyên hoặc làm gián đoạn toàn bộ hoạt động của tenant. Vì vậy, promotion phải bảo đảm **đúng phiên bản được kiểm thử, đúng phạm vi được phê duyệt, đúng thời điểm có hiệu lực và có khả năng quan sát/khôi phục**.

Bài học thuộc chương **CI/CD** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Trọng tâm là triển khai thay đổi authorization một cách an toàn: policy-as-code, RBAC, ABAC, quyền cấp đối tượng và tenant phải tiếp tục được thực thi ở server. CI xác minh thay đổi; CD triển khai thay đổi; production promotion quyết định artifact/policy nào được phép đi tới môi trường production và theo những điều kiện nào.

## 1. Vì sao thay đổi authorization cần promotion chặt chẽ?

Một thay đổi có thể xuất hiện ở nhiều nơi:

- Code của Policy Enforcement Point (PEP), middleware hoặc API handler.
- Policy Decision Point (PDP), policy bundle, rule set, role/action registry.
- Cấu hình role, membership, tenant, ACL, resource tags hoặc feature flags.
- Schema dữ liệu và migration phục vụ authorization.
- Cấu hình IAM, resource policy, service account hoặc quyền của workload.
- Hạ tầng cache, policy distribution, audit pipeline và hệ thống thu hồi quyền.

Một lỗi có thể làm tăng quyền ngoài dự kiến, ví dụ đổi điều kiện:

~~~text
subject.tenant_id == resource.tenant_id
AND subject.role == "editor"
~~~

thành:

~~~text
subject.role == "editor"
~~~

Điều kiện tenant bị mất, khiến editor của tenant A có thể sửa tài liệu tenant B. Unit test chỉ kiểm tra user editor sửa tài liệu thông thường có thể vẫn pass. Promotion an toàn phải có kiểm thử phủ định cho truy cập chéo tenant và kiểm tra diff policy trước khi cho phép release.

Các tác động chính của một promotion lỗi:

| Loại lỗi | Hậu quả có thể xảy ra |
| --- | --- |
| Policy Allow quá rộng | Đọc, sửa, xóa hoặc export dữ liệu ngoài phạm vi |
| Policy Deny sai phạm vi | Người dùng hợp lệ bị khóa khỏi hệ thống |
| Thiếu tenant/resource predicate | BOLA/IDOR, truy cập chéo tenant |
| Role/action registry lệch phiên bản | API gọi action mới nhưng policy cũ không hiểu hoặc wildcard cấp nhầm |
| Policy bundle phân phối không đồng nhất | Các instance đưa ra quyết định khác nhau |
| Cache không invalidation | Quyền vừa thu hồi vẫn được chấp nhận |
| Migration không tương thích | PEP/PDP không đọc được dữ liệu quyền trong lúc rollout |
| Rollback mù quáng | Khôi phục policy cũ vô tình khôi phục quyền đã bị thu hồi |

## 2. Phân biệt CI, CD và production promotion

| Giai đoạn | Mục tiêu | Ví dụ kiểm soát |
| --- | --- | --- |
| **Continuous Integration (CI)** | Kiểm tra thay đổi trước khi tích hợp | Lint, schema validation, unit test, policy test, security test |
| **Continuous Delivery/Deployment (CD)** | Đóng gói và triển khai phiên bản đã qua kiểm tra | Build artifact, ký, deploy staging, rollout theo đợt |
| **Production promotion** | Cho phép phiên bản cụ thể được đưa vào production | Phê duyệt, xác minh digest, kiểm tra môi trường, rollout và theo dõi |
| **Post-deployment verification** | Xác nhận hệ thống sau promotion hoạt động đúng | Smoke test, audit events, authorization metrics, tenant isolation checks |

CI thành công không tự động có nghĩa thay đổi được phép lên production. Production promotion là một quyết định có căn cứ: **commit nào, artifact digest nào, policy version nào, environment nào, ai phê duyệt, test nào đã đạt và rollback/recovery ra sao**.

~~~mermaid
flowchart TD
    A["Pull request: code / policy / config"] --> B["CI: lint + schema + tests"]
    B --> C{"CI và security checks đạt?"}
    C -->|Không| X["Block merge / sửa lỗi"]
    C -->|Có| D["Build artifact bất biến<br/>digest + signature + provenance"]
    D --> E["Deploy test / staging"]
    E --> F["Integration + negative auth tests"]
    F --> G{"Staging đạt và được review?"}
    G -->|Không| X
    G -->|Có| H["Production approval<br/>đúng digest / policy version"]
    H --> I["Canary / progressive rollout"]
    I --> J["Theo dõi metrics + audit + smoke tests"]
    J --> K{"Health và policy behavior đạt?"}
    K -->|Không| L["Stop rollout / rollback hoặc forward-fix"]
    K -->|Có| M["Hoàn tất promotion<br/>ghi release evidence"]
~~~

## 3. Build once, promote the same immutable artifact

Một nguyên tắc quan trọng là **build một lần, promote cùng artifact**. Nếu staging kiểm thử artifact A nhưng production build lại từ source để tạo artifact B, kết quả staging không chứng minh B có cùng nội dung. Khác biệt compiler, dependency, build argument hoặc file policy có thể làm thay đổi hành vi.

Một artifact có thể bao gồm:

- Binary/container image của service PEP/PDP.
- Policy bundle đã compile hoặc package.
- Schema/version của policy và action registry.
- Metadata release, commit SHA, build ID và digest.
- SBOM và provenance/attestation theo quy trình tổ chức.
- Tài liệu cấu hình bắt buộc và compatibility range.

Ví dụ metadata release:

~~~yaml
release:
  service: authorization-api
  source_commit: "8a17c4f"
  image: "registry.example.test/security/authorization-api"
  image_digest: "sha256:8f3d...c921"
  policy_bundle:
    version: "policy-2026.11.28.3"
    digest: "sha256:2ab1...09ef"
  policy_schema: "v4"
  action_registry: "actions-v7"
  build_id: "build-18452"
~~~

Các digest ở trên là ví dụ minh họa. Production phải triển khai đúng digest đã được kiểm thử và xác minh chữ ký/provenance theo trust root của tổ chức. Tag như `latest` hoặc `stable` có thể bị di chuyển; không đủ để chứng minh nội dung artifact.

**Cấu hình môi trường không nên làm thay đổi artifact đã kiểm thử.** Endpoint, tenant-specific settings và secret thường được inject từ nguồn cấu hình riêng có kiểm soát. Tuy nhiên, cấu hình cũng có thể làm thay đổi quyết định quyền nên cần schema validation, versioning, review và audit như code. Nếu policy bundle khác nhau giữa staging và production, phải ghi rõ đó là cấu hình dự kiến, kiểm tra tương thích và không giả định staging đã xác minh nội dung policy production.

## 4. Quản lý policy-as-code trong CI/CD

Policy-as-code đưa rule phân quyền vào version control để có diff, review, test và lịch sử thay đổi. Một cấu trúc repository minh họa:

~~~text
authorization/
  actions/
    registry.yaml
  roles/
    roles.yaml
  policies/
    documents.rego
    reports.rego
    tenant-boundaries.rego
  schemas/
    policy-schema.json
  tests/
    documents_test.rego
    cross-tenant_test.rego
    deny-precedence_test.rego
  releases/
    manifest.yaml
~~~

Cấu trúc thực tế tùy policy engine và tổ chức. Điều cần bảo đảm:

- Policy có owner, reviewer, version và mô tả lý do nghiệp vụ.
- Action và resource identifiers dùng tên canonical; không để client tự chọn action để tăng quyền.
- Schema validation từ chối field lạ, type sai, principal không hợp lệ hoặc action/resource chưa đăng ký.
- Policy mới được kiểm thử cả trường hợp Allow và Deny, bao gồm tenant, owner, ACL, trạng thái tài nguyên và context.
- Thay đổi role/action group được review như thay đổi quyền, vì thêm action vào một nhóm có thể mở rộng mọi policy tham chiếu nhóm đó.
- Policy bundle được đóng gói và định danh bằng digest; không tải policy không xác minh từ URL hoặc nguồn do request client chỉ định.

### 4.1. Ví dụ policy và test phủ định

Một policy giả định cho phép editor cập nhật tài liệu trong tenant của họ:

~~~text
allow if
  principal.authenticated
  and membership.active
  and "editor" in membership.roles
  and request.action == "document:update"
  and resource.type == "document"
  and membership.tenant_id == resource.tenant_id
  and request.tenant_id == resource.tenant_id
  and resource.state != "locked"
~~~

Các test cần bao gồm:

~~~text
test_editor_updates_document_in_same_tenant:
  editor tenant-a + document tenant-a + document:update -> Allow

test_editor_cannot_update_other_tenant:
  editor tenant-a + document tenant-b + document:update -> Deny

test_viewer_cannot_update_document:
  viewer tenant-a + document tenant-a + document:update -> Deny

test_editor_cannot_update_locked_document:
  editor tenant-a + locked document tenant-a -> Deny

test_unauthenticated_request:
  no verified principal -> Deny

test_unknown_action:
  document:admin-export not in action registry -> Deny
~~~

Test phủ định có giá trị ngang với test thành công. Nếu chỉ kiểm “editor có thể sửa tài liệu”, pipeline có thể không phát hiện việc một thay đổi vô tình bỏ điều kiện tenant. Nên có test chống hồi quy cho mọi ranh giới nhạy cảm và kiểm thử property-based/fuzzing khi policy engine hoặc biểu thức có độ phức tạp cao.

### 4.2. Các lớp kiểm tra trong CI

| Check | Nội dung | Điều kiện chặn |
| --- | --- | --- |
| Format/lint | Cú pháp, naming, style và lỗi cơ bản | Lỗi parse hoặc convention bắt buộc |
| Schema validation | Cấu trúc policy, principal/action/resource/condition | Field sai, thiếu hoặc không hỗ trợ |
| Static policy analysis | Wildcard, public principal, điều kiện quá rộng, unreachable rule | Finding mức nghiêm trọng theo baseline |
| Unit tests | Các case Allow/Deny cho từng rule | Bất kỳ test bắt buộc nào fail |
| Cross-tenant tests | User/role tenant A truy cập resource tenant B | Có bất kỳ quyết định Allow ngoài ý muốn |
| Integration tests | PEP → PDP → repository/resource adapter | Quyết định hoặc side effect sai |
| Compatibility tests | PEP, PDP, schema, bundle và action registry | Phiên bản không tương thích |
| Security checks | Secret scanning, dependency/image scan, provenance | Vi phạm release policy |
| Diff review | Quyền mới, principal mới, wildcard, Deny bị xóa | Thay đổi nhạy cảm chưa có owner/reviewer |

Không phải finding nào cũng có thể tự động chặn giống nhau; tổ chức cần severity, exception có thời hạn, owner và bằng chứng. Exception không nên được dùng để bỏ qua test tenant isolation hoặc cho phép release không có phê duyệt cần thiết.

## 5. Môi trường và dữ liệu cấu hình

Thông thường có development, test, staging/pre-production và production. Mỗi môi trường cần boundary riêng:

| Môi trường | Mục tiêu | Quyền và dữ liệu |
| --- | --- | --- |
| Development | Thử nghiệm nhanh | Tài khoản/tenant giả lập, quyền hẹp, không dùng secret production |
| Test/CI | Kiểm thử lặp lại | Fixture tổng hợp, policy test cố định, workload identity ngắn hạn |
| Staging | Mô phỏng đường triển khai production | Cấu hình gần production, dữ liệu đã khử định danh hoặc synthetic |
| Production | Phục vụ người dùng thật | Protected environment, phê duyệt, danh tính triển khai chuyên biệt, audit đầy đủ |

Không sao chép credential production sang staging để “test giống thật”. Nên dùng workload identity/federation và credential ngắn hạn. Secret được lấy từ secret manager khi job cần, với quyền chỉ đọc đúng secret cần thiết. Log pipeline không được in token, private key, cloud credentials hay nội dung secret.

**Policy có thể khác theo môi trường nhưng phải khác có chủ đích.** Ví dụ account ID, resource ARN và tenant domain có thể là config; nguyên tắc không truy cập chéo tenant và default deny phải giữ giống nhau. Nếu staging cho phép bypass auth để test nhưng production không, bypass đó phải được cô lập trong test harness, không được đóng gói vào artifact hoặc bật bằng biến môi trường có thể bị sửa tùy ý.

## 6. Approval và separation of duties

Production promotion cần phân định ai viết, ai review, ai phê duyệt và ai có thể thực thi. Không nhất thiết mọi thay đổi đều cần một cuộc họp, nhưng các quyền nhạy cảm cần một quy trình rõ.

| Vai trò | Trách nhiệm |
| --- | --- |
| Author | Đề xuất code/policy/config và giải thích lý do |
| Code/policy reviewer | Kiểm tra semantics, scope, test và diff |
| Security/policy owner | Review thay đổi có thể mở rộng quyền, thay đổi trust hoặc tenant boundary |
| Release approver | Xác nhận evidence và cho phép promote tới production |
| Deployment identity | Thực thi deployment bằng quyền ngắn hạn, đúng environment |
| Operator/on-call | Theo dõi, dừng rollout, xử lý sự cố theo quy trình |

Với thay đổi quyền cao như cấp admin, mở cross-account, public access, sửa trust policy hoặc thay đổi tenant boundary, nên có review độc lập và phê duyệt theo risk. Người viết không nên tự phê duyệt chính thay đổi nhạy cảm của mình khi quy định yêu cầu separation of duties.

Approval phải gắn với **phiên bản cụ thể**: commit, artifact digest, policy bundle digest và environment. Nếu artifact hoặc policy thay đổi sau khi được duyệt, approval cũ không còn chứng minh nội dung mới đã được review.

### 6.1. Production environment protection

Các biện pháp thường dùng:

- Protected branch/ruleset, bắt buộc review và checks.
- Environment approval gate cho production.
- Deployment identity riêng, giới hạn repository/workflow/branch/environment được phép sử dụng.
- OIDC/workload identity federation để cấp credential tạm thời thay vì lưu access key lâu dài.
- Giới hạn quyền deploy theo service/resource và tách quyền deploy code khỏi quyền sửa IAM policy nếu phù hợp.
- Ghi audit người phê duyệt, workflow, commit, digest, thời điểm và kết quả.

Một pipeline chạy thành công không được tự cấp cho nó quyền quản trị toàn bộ cloud account. Deployment role chỉ nên có các thao tác cần thiết cho release, với guardrail và giới hạn resource rõ ràng.

## 7. Progressive rollout: canary, staged rollout và shadow mode

Không nhất thiết chuyển toàn bộ production sang policy mới trong một lần. Progressive rollout giới hạn blast radius và giúp phát hiện lỗi trước khi mở rộng.

Một trình tự minh họa:

1. **Pre-production:** Deploy lên môi trường staging và chạy integration/security tests.
2. **Shadow evaluation:** Đánh giá policy mới song song với policy hiện hành, ghi nhận quyết định khác nhau nhưng chưa dùng kết quả mới để cấp quyền.
3. **Canary:** Áp dụng policy mới cho một phạm vi đã chọn, ví dụ một service instance, một nhóm tenant thử nghiệm hoặc một tỷ lệ traffic có thể kiểm soát.
4. **Observe:** So sánh Allow/Deny, latency, lỗi PDP, audit và phản hồi nghiệp vụ với baseline.
5. **Expand:** Tăng phạm vi theo các checkpoint và tiêu chí sức khỏe đã định nghĩa.
6. **Complete:** Xác nhận toàn bộ instance dùng đúng policy version/digest và không có phiên bản cũ phục vụ request ngoài thời hạn cho phép.

~~~mermaid
flowchart LR
    A["Staging"] --> B["Shadow evaluation"]
    B --> C["Canary scope"]
    C --> D{"Metrics và security checks đạt?"}
    D -->|Không| E["Dừng rollout<br/>điều tra / khôi phục"]
    D -->|Có| F["Mở rộng từng đợt"]
    F --> G["Toàn bộ production"]
~~~

### 7.1. Shadow mode không phải bằng chứng Allow

Trong shadow mode, policy mới chỉ tính “nếu dùng policy này thì kết quả là gì?”; policy cũ vẫn quyết định request thật. Điều này hữu ích để phát hiện false deny/false allow nhưng phải bảo vệ log và dữ liệu context. Shadow evaluation không được gọi downstream action, truy cập dữ liệu ngoài phạm vi hoặc thực thi side effect.

Đặc biệt, nếu policy mới trả Allow trong khi policy cũ trả Deny, không được tự động chuyển sang Allow chỉ vì một tỷ lệ canary đã bật. Mỗi khác biệt phải được hiểu theo yêu cầu nghiệp vụ và test. Với policy security-sensitive, shadow mode cần đủ coverage cho cả nhóm tenant, action và trạng thái tài nguyên.

### 7.2. Tiêu chí dừng rollout

Đặt ngưỡng cụ thể trước khi triển khai, chẳng hạn:

- Có bất kỳ dấu hiệu truy cập chéo tenant hoặc quyền ngoài phạm vi đã định.
- Decision mismatch nghiêm trọng giữa baseline và policy mới.
- Tỷ lệ Deny tăng bất thường đối với action hợp lệ.
- P95/P99 latency hoặc timeout PDP vượt ngưỡng vận hành.
- Một phần instance không nạp được bundle hoặc đang chạy sai digest.
- Audit event bị mất hoặc không thể liên kết request với policy version.

Không dùng một ngưỡng chung cho mọi dịch vụ; cần dựa trên baseline và độ nhạy dữ liệu. Dấu hiệu vượt quyền phải dừng rollout ngay theo incident procedure, không chờ metric latency.

## 8. Versioning và tương thích giữa code, policy, schema

PEP/PDP và policy bundle có thể được triển khai ở thời điểm khác nhau. Ví dụ code mới phát action `document:publish` nhưng policy bundle cũ chưa đăng ký action này. Ngược lại, policy mới có thể tham chiếu attribute mà code/schema cũ chưa cung cấp.

Nên version hóa các thành phần:

| Thành phần | Ví dụ | Cần kiểm tra |
| --- | --- | --- |
| Service artifact | `authorization-api@sha256:...` | Code và dependency đúng digest |
| Policy bundle | `policy-v12` | Rule và condition đã được test |
| Policy schema | `schema-v4` | PEP/PDP có đọc đúng format |
| Action registry | `actions-v7` | Handler và policy hiểu cùng danh mục action |
| Resource/attribute schema | `resource-v3` | Thuộc tính tenant/owner/status có semantics tương thích |
| Database schema | `migration-2026-11-28` | Rollout và rollback không làm mất dữ liệu quyền |
| Cache namespace/version | `authz-v12` | Không tái sử dụng kết quả của policy cũ sai phạm vi |

Một cách triển khai an toàn là **expand–migrate–contract**:

1. Expand: thêm schema/field tương thích ngược, giữ code cũ chạy được.
2. Deploy code hiểu cả phiên bản cũ và mới.
3. Migrate/backfill dữ liệu và xác minh.
4. Promote policy version mới sau khi tất cả consumer tương thích.
5. Contract: chỉ xóa field/format cũ khi không còn consumer nào sử dụng.

Nếu một policy bundle cần attribute mới, hãy bảo đảm PEP/PDP cung cấp attribute đó trước khi policy mới được bật. Thiếu attribute phải được xử lý theo semantics an toàn, thường là không đủ điều kiện Allow.

## 9. Rollback, roll-forward và thu hồi quyền

Rollback authorization cần thận trọng hơn rollback một giao diện. Phiên bản policy cũ có thể chứa quyền đã bị thu hồi vì lý do bảo mật. **Không được mặc định “quay về phiên bản trước” luôn an toàn.**

Phân biệt:

- **Rollback ứng dụng:** Quay lại binary/service version trước nếu code mới lỗi.
- **Rollback policy:** Chuyển về policy bundle trước đó, chỉ khi policy cũ còn hợp lệ với yêu cầu quyền hiện tại.
- **Roll-forward:** Phát hành bản sửa mới để khắc phục lỗi, thường phù hợp khi policy cũ không còn an toàn.
- **Emergency deny/revocation:** Áp dụng một biện pháp chặn khẩn cấp, có audit và quyền thực thi riêng, để chặn principal/action/resource bị xâm phạm.

Một playbook sự cố có thể là:

1. Dừng mở rộng canary và xác định phiên bản/digest trên từng instance.
2. Nếu có nguy cơ vượt quyền, áp dụng biện pháp chặn phù hợp ngay theo incident process; không đợi build release đầy đủ mới thu hồi quyền khẩn cấp.
3. Kiểm tra cache, policy distribution và session/credential đang hoạt động; invalidation phải bao phủ các instance liên quan.
4. Chọn rollback hoặc roll-forward dựa trên review policy diff và trạng thái quyền hiện tại.
5. Chạy lại test hồi quy, cross-tenant và smoke test trước khi mở traffic.
6. Ghi lại phạm vi ảnh hưởng, quyết định, người phê duyệt, thời gian revoke và bằng chứng xác minh.

### 9.1. Cache và policy distribution

Nếu policy được phân phối dưới dạng bundle, mọi instance cần biết bundle version/digest đang sử dụng. Không nên có tình trạng một nửa production chạy policy mới, nửa còn lại chạy policy cũ mà không có compatibility plan.

Cần thiết kế:

- Version/digest trong log quyết định để biết request được đánh giá bởi policy nào.
- TTL và invalidation cho cache decision, membership, role và resource attributes.
- Cơ chế thông báo khi policy version đổi và xác nhận instance đã nạp.
- Quy tắc xử lý khi không lấy được policy mới: dùng snapshot cũ trong thời gian được phép hay fail closed; với thay đổi revoke khẩn cấp, snapshot cũ không được phép tiếp tục cấp quyền.
- Giới hạn stale rõ ràng và đo độ trễ từ lúc promotion/revoke đến khi toàn bộ instance thực thi policy mới.

Không chỉ kiểm tra bundle đã upload thành công. Phải kiểm tra **bundle đã được load, được xác minh chữ ký, được áp dụng và đang được dùng** ở các instance phục vụ request.

## 10. Database migration và thay đổi quyền

Authorization thường phụ thuộc bảng role, membership, ACL, ownership, tenant mapping hoặc audit. Migration có thể làm thay đổi cách PDP hiểu dữ liệu.

Ví dụ đổi schema từ:

~~~sql
memberships(user_id, tenant_id, role)
~~~

sang:

~~~sql
memberships(user_id, tenant_id, role_id, status, version)
~~~

Nếu deploy code mới trước khi migration tương thích, một số instance có thể đọc sai membership. Nếu migration xóa role cũ trước khi policy mới được nạp, người dùng hợp lệ có thể bị từ chối hoặc một fallback sai có thể mở quyền.

Nguyên tắc:

- Migrations nên có tính tương thích qua các bước deploy.
- Backfill phải xác minh số lượng và tính toàn vẹn dữ liệu.
- Không đặt mặc định role có quyền rộng cho record thiếu field mới.
- Kiểm tra uniqueness và tenant scope trên membership/ACL.
- Có backup và phương án phục hồi; rollback schema không được làm mất audit hoặc thông tin revoke.
- Dữ liệu quyền quan trọng cần transaction, versioning và concurrency control phù hợp.

## 11. Post-deployment verification và audit

Sau khi promotion, kiểm tra cả **sức khỏe dịch vụ** và **hành vi phân quyền**:

| Nhóm | Kiểm tra |
| --- | --- |
| Deployment | Artifact digest, policy bundle digest, schema và action registry đúng phiên bản |
| Distribution | Tỷ lệ instance đã nạp bundle, lỗi chữ ký, lag phân phối |
| Functional | Smoke test đăng nhập, đọc tài nguyên được phép, từ chối tài nguyên ngoài phạm vi |
| Tenant isolation | Thử user tenant A truy cập resource tenant B bằng các endpoint chính |
| Security | Unknown action, missing attribute, expired credential, explicit Deny, revoke |
| Performance | P50/P95/P99 PDP latency, timeout, cache hit/miss, query count |
| Audit | Request ID, subject, action, resource, tenant, decision, policy version và reason code |
| Operations | Alert, rollback/forward procedure, on-call ownership và release record |

Một audit record minh họa:

~~~json
{
  "timestamp": "2026-11-28T10:20:00Z",
  "request_id": "req-8d21",
  "subject": "user-42",
  "tenant": "tenant-a",
  "action": "document:update",
  "resource": "document-81",
  "decision": "deny",
  "reason_code": "TENANT_MISMATCH",
  "policy_version": "policy-v12",
  "service_digest": "sha256:8f3d...c921"
}
~~~

Ví dụ không ghi token hoặc secret. Trong production, cân nhắc pseudonymization, quyền đọc audit, retention và dữ liệu nhạy cảm. Audit cần đủ để giải thích quyết định và điều tra, nhưng không được biến thành kho credential.

## 12. Ví dụ pipeline promotion ở mức khái niệm

Đây là pseudocode để thể hiện điều kiện và thứ tự, không phải cú pháp của một CI provider cụ thể:

~~~yaml
pipeline:
  pull_request:
    - validate_policy_schema
    - lint_policy_and_action_registry
    - run_unit_allow_deny_tests
    - run_cross_tenant_negative_tests
    - run_integration_tests
    - scan_dependencies_and_secrets
    - review_permission_diff

  build:
    - build_service_once
    - package_policy_bundle
    - generate_sbom_and_provenance
    - sign_artifacts
    - publish_immutable_digests

  staging:
    - verify_signature_and_provenance
    - deploy_exact_digests
    - run_end_to_end_authorization_tests
    - compare_policy_decisions
    - verify_audit_and_metrics

  production:
    requires:
      - protected_environment_approval
      - approved_commit_and_digests
      - security_review_for_privilege_changes
    steps:
      - verify_same_artifact_digest
      - deploy_canary
      - run_smoke_and_negative_tests
      - monitor_policy_and_service_health
      - expand_rollout_if_healthy
      - record_release_evidence
~~~

Pipeline phải fail nếu một check bắt buộc không chạy, không có kết quả hoặc không thể xác minh artifact. Không coi “job bị skip” như “test đã pass”. Nếu một exception được chấp nhận, exception phải có phạm vi, owner, thời hạn và bằng chứng phê duyệt.

## 13. Bài tập tình huống: promotion policy cập nhật tenant boundary

Một pull request thay đổi policy từ:

~~~text
allow document:update
  if role == "editor"
  and principal.tenant_id == resource.tenant_id
~~~

sang:

~~~text
allow document:update
  if role == "editor"
~~~

Tác giả cho rằng staging test đã pass vì editor có thể sửa tài liệu của chính tenant mình. Pipeline hiện chỉ có unit test happy path, build image mới ở staging và build lại lần nữa khi deploy production. Không có negative test, approval riêng cho policy hoặc log policy digest ở mỗi instance.

**Câu hỏi:**

1. Thay đổi policy làm mất điều kiện bảo mật nào?
2. Vì sao happy-path test không phát hiện được vấn đề?
3. Những check nào phải thêm vào CI trước khi merge?
4. Vì sao production nên dùng đúng artifact digest đã được kiểm thử ở staging?
5. Ai nên phê duyệt thay đổi có thể mở quyền xuyên tenant?
6. Nếu policy lỗi đã rollout 20% traffic, phải xử lý thế nào? Có nên tự động rollback policy cũ không?

### Đáp án gợi ý

1. Mất điều kiện tenant isolation; editor ở tenant A có thể sửa resource tenant B nếu các điều kiện khác cho phép.
2. Test chỉ chứng minh case cùng tenant được Allow; nó không kiểm case khác tenant phải Deny.
3. Schema/lint, policy diff review, test Allow/Deny, cross-tenant negative tests, integration qua PEP/PDP, compatibility và security checks. Test phải chạy trên policy bundle sẽ được phát hành.
4. Build lại tạo artifact khác có thể khác dependency, policy, build args hoặc nội dung; kết quả staging không còn chứng minh production artifact.
5. Cần reviewer độc lập và policy/security owner theo risk, cùng release approver được phân quyền. Approval gắn với commit và digest cụ thể.
6. Dừng rollout, đánh giá phạm vi, áp dụng emergency Deny/revoke nếu cần, kiểm cache và instance, chọn rollback chỉ sau khi xác nhận policy cũ không khôi phục quyền đã bị thu hồi; nếu không, roll-forward bằng policy sửa. Chạy lại negative tests và xác minh audit trước khi mở rộng.

## 14. Checklist trước khi promote authorization lên production

- [ ] Code, policy, action registry, schema và migration đều có version và owner?
- [ ] Policy schema/lint và static analysis đã chạy?
- [ ] Unit, integration, negative, cross-tenant và deny-precedence tests đã pass?
- [ ] Artifact/policy bundle đã được build một lần, ký, xác minh digest và provenance?
- [ ] Staging dùng đúng artifact digest sẽ promote?
- [ ] Cấu hình/secret production được inject từ nguồn tin cậy, không nằm trong artifact hoặc log?
- [ ] Thay đổi quyền nhạy cảm có review độc lập và approval đúng thẩm quyền?
- [ ] Deployment identity có quyền tối thiểu và credential ngắn hạn?
- [ ] Canary/shadow rollout có phạm vi, metric, tiêu chí dừng và owner?
- [ ] Policy version, cache invalidation, revocation và consistency giữa instance đã được xác minh?
- [ ] Rollback/roll-forward và emergency deny không vô tình khôi phục quyền đã thu hồi?
- [ ] Smoke tests, audit, alert và release evidence được kiểm tra sau triển khai?

**Ghi nhớ:** Production promotion không chỉ là thao tác deploy. Đó là việc đưa **đúng artifact và policy đã được kiểm chứng** vào môi trường thật, với approval, rollout, quan sát và phương án phục hồi rõ ràng. Mọi thay đổi vẫn phải bảo toàn quyết định theo **chủ thể – hành động – tài nguyên – tenant – ngữ cảnh**, thực thi tại server và mặc định từ chối khi không thể chứng minh quyền hợp lệ.
