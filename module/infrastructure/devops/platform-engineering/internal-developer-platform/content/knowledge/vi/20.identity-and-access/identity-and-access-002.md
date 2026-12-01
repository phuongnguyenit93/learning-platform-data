# Ánh xạ người dùng, nhóm và vai trò với tài nguyên nền tảng

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Để các thao tác self-service an toàn, nền tảng cần biết ai đang yêu cầu, người đó thuộc nhóm nào, được giao vai trò gì và có thể tác động tới tài nguyên nào. Danh tính, nhóm và vai trò phải được ánh xạ thành quyền cụ thể trên service, môi trường, template, workflow, namespace, cluster và tài nguyên dùng chung.

Ánh xạ quyền không chỉ là đồng bộ danh sách người dùng từ hệ thống đăng nhập. IDP cần kết hợp danh tính đã xác thực với thông tin tổ chức, ownership trong service catalog, role assignment và scope tài nguyên. Một developer thuộc team Commerce có thể được xem log và tạo deployment cho service của team trong development; quyền deploy production có thể cần vai trò khác, approval và điều kiện bổ sung. Người đó không mặc nhiên có quyền trên mọi service cùng cluster.

## 1. Các khái niệm nền tảng

Trước khi thiết kế mapping, cần phân biệt các khái niệm thường bị dùng lẫn:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Identity | Danh tính được hệ thống nhận diện | Người dùng `alice@example.com`, workload identity của pipeline |
| Principal | Thực thể đang thực hiện request và được authorization kiểm tra | User, service account hoặc workload |
| Group | Tập hợp principal được quản lý theo tổ chức hoặc mục đích | `team-commerce`, `platform-sre` |
| Role | Tập hợp quyền gắn với trách nhiệm | `service-developer`, `production-approver` |
| Permission | Một hành động trên loại tài nguyên | `service.read`, `deployment.execute`, `template.publish` |
| Resource | Đối tượng được bảo vệ | Service, environment, namespace, cluster, template |
| Scope | Phạm vi tài nguyên mà permission có hiệu lực | `orders-api/staging`, team Commerce hoặc cluster `dev-a` |
| Role binding | Liên kết principal/group với role trong một scope | Team Commerce có `service-developer` trên các service thuộc team |
| Ownership | Trách nhiệm quản lý vòng đời và hỗ trợ tài nguyên | `ownerTeam: team-commerce` |

Identity trả lời “ai đang gọi?”. Group biểu diễn thành viên có chung quan hệ hoặc trách nhiệm. Role mô tả những action được phép. Resource và scope xác định quyền áp dụng ở đâu. Ownership chỉ ra ai chịu trách nhiệm với tài nguyên; nó có thể là đầu vào cho policy nhưng không tự động cấp mọi quyền quản trị.

### Principal của con người và principal của workload

IDP thường phục vụ hai loại principal:

- **Human principal:** developer, service owner, approver, SRE hoặc platform operator đăng nhập qua identity provider.
- **Workload principal:** pipeline, controller, automation hoặc service account gọi API để thực hiện công việc.

Không nên dùng tài khoản cá nhân làm identity chạy workflow lâu dài. Workload cần danh tính riêng, quyền tối thiểu, credential ngắn hạn hoặc cơ chế federation phù hợp. Audit cần phân biệt người yêu cầu với workload thực thi để biết ai khởi tạo và thành phần nào đã thay đổi tài nguyên.

## 2. Kiến trúc identity và access trong IDP

Một kiến trúc thường gồm identity provider của tổ chức, lớp federation, bộ ánh xạ nhóm/role, authorization service và các API quản lý tài nguyên.

```mermaid
flowchart TD
    USER["Developer / Operator"] --> IDP["Corporate Identity Provider"]
    IDP --> FED["OIDC / SAML Federation"]
    FED --> TOKEN["Identity token / claims"]
    TOKEN --> MAP["Group and attribute mapping"]
    MAP --> BIND["Role bindings + resource scopes"]
    BIND --> AUTHZ["Authorization / Policy decision"]
    REQUEST["Portal / CLI / API request"] --> AUTHZ
    CATALOG["Service catalog + ownership"] --> AUTHZ
    AUTHZ -->|Allow| API["Platform APIs / Controllers"]
    AUTHZ -->|Deny| DENY["Deny + audit"]
    API --> RESOURCE["Services / Environments / Templates / Clusters"]
    WORKLOAD["Pipeline / Controller identity"] --> WIF["Workload identity federation"]
    WIF --> AUTHZ
```

Identity provider xác thực người dùng và phát claims. IDP xác minh token, ánh xạ group/attribute sang role binding, sau đó kiểm tra action trên resource cụ thể. Service catalog cung cấp metadata như owner, environment và criticality để policy đánh giá scope. Các API và controller phải dùng cùng nguyên tắc authorization, không chỉ dựa vào việc portal đã ẩn hoặc hiện nút.

### Federation thay vì quản lý mật khẩu riêng

IDP thường tích hợp với hệ thống danh tính doanh nghiệp qua OIDC hoặc SAML. Federation giúp dùng chung quy trình đăng nhập, MFA, conditional access và vòng đời tài khoản. IDP nên xác minh issuer, audience, signature, expiry và các claim cần thiết trước khi tin cậy token.

Không nên tự tạo một kho mật khẩu riêng cho developer portal nếu tổ chức đã có identity provider. Local account chỉ nên tồn tại cho trường hợp được quản trị rõ ràng, chẳng hạn break-glass, và cần cơ chế bảo vệ cùng kiểm toán riêng.

## 3. Ánh xạ user và group từ identity provider

Identity provider thường cung cấp các thuộc tính như subject ID, email, display name, department, group membership và trạng thái tài khoản. IDP cần chọn thuộc tính ổn định làm định danh và không nên dựa hoàn toàn vào email hoặc tên hiển thị vì chúng có thể thay đổi.

### Chọn định danh ổn định

Một mapping có thể dùng:

- `issuer` để xác định nguồn danh tính.
- `subject` hoặc immutable directory ID làm user key.
- `groupId` ổn định để nhận diện group.
- `displayName` chỉ dùng để hiển thị.
- `email` dùng liên lạc, không nhất thiết là primary key.
- `department` hoặc `costCenter` làm attribute nếu có nguồn dữ liệu tin cậy.

Nếu tổ chức có nhiều identity provider hoặc tenant, định danh principal nên có namespace để tránh trùng. Ví dụ, hai hệ thống có thể cùng phát `sub=12345` nhưng đó không phải cùng một người.

### Group mapping

Group giúp gán quyền cho nhiều người cùng lúc. Một số nhóm thường gặp:

| Group | Ý nghĩa tổ chức | Role có thể ánh xạ |
|---|---|---|
| `team-commerce` | Thành viên team Commerce | `service-developer` trên service do team sở hữu |
| `team-payments` | Thành viên team Payments | `service-developer` trong scope Payments |
| `platform-engineering` | Nhóm xây dựng và vận hành IDP | `platform-operator` theo phạm vi công việc |
| `platform-sre` | Nhóm reliability engineering | `sre-operator` trên service/cluster được phân công |
| `release-approvers` | Người có trách nhiệm duyệt release | `production-approver` theo policy |
| `security-reviewers` | Nhóm review security | `security-reviewer` trên request cần đánh giá |

Tên group chỉ là ví dụ. Mapping thực tế cần dựa trên group ID và owner của group trong directory. Không nên gán quyền nhạy cảm chỉ vì tên group có chứa từ `admin`, `ops` hoặc `developer`.

### Nested groups và membership

Một số directory hỗ trợ group lồng nhau. IDP cần xác định có mở rộng membership đệ quy hay chỉ dùng direct membership. Nếu hỗ trợ nested group, cần tránh vòng lặp, giới hạn độ sâu và xác định cách xử lý khi một group cha thay đổi.

Không nên giả định token luôn chứa đầy đủ group membership. Một số identity provider giới hạn số group trong token hoặc trả về tham chiếu để client truy vấn directory. Khi cần, IDP có thể đồng bộ group qua API directory hoặc SCIM, nhưng phải kiểm tra quyền và freshness của dữ liệu.

### Tránh mapping theo chuỗi tên không kiểm soát

Mapping kiểu “nếu group name bắt đầu bằng `prod-admin-` thì cấp admin” dễ bị sai khi tên group đổi hoặc có nhóm mới được tạo. Nên dùng group ID đã được quản lý, mapping config có review và allowlist rõ ràng. Nếu phải dựa trên naming convention, cần có kiểm tra owner, uniqueness và quy trình cấp group.

## 4. Từ group tới role: tách membership khỏi permission

Group mô tả ai thuộc cùng một đơn vị hoặc tập hợp; role mô tả người đó có thể làm gì. Tách hai khái niệm giúp tổ chức thay đổi cấu trúc team mà không phải sửa từng permission, và thay đổi quyền của role mà không phải cập nhật membership thủ công.

Ví dụ:

```text
Group: team-commerce
  -> Role: service-developer
  -> Scope: services where ownerTeam == team-commerce

Group: platform-sre
  -> Role: sre-operator
  -> Scope: services and clusters assigned to SRE rotation

Group: release-approvers
  -> Role: production-approver
  -> Scope: production release requests covered by approval policy
```

Không nên ánh xạ group trực tiếp thành quyền quản trị toàn cục nếu group chỉ đại diện cho team. Một team developer thường cần quyền đọc và thay đổi tài nguyên do team sở hữu, không cần quyền quản trị toàn bộ portal hoặc cluster.

### Role cần có danh sách permission rõ ràng

Một role có thể bao gồm:

| Role | Permission ví dụ | Phạm vi điển hình |
|---|---|---|
| `service-reader` | `service.read`, `logs.read`, `dependencies.read` | Service được giao |
| `service-developer` | `service.read`, `request.create`, `deployment.dev`, `diagnostics.run` | Service của team trong dev/test |
| `service-owner` | `service.manage`, `member.request`, `config.update`, `release.request` | Service do principal/team sở hữu |
| `production-deployer` | `deployment.execute` | Service và production environment được phân công |
| `production-approver` | `release.approve`, `change.review` | Request thuộc phạm vi approval |
| `template-maintainer` | `template.read`, `template.update`, `template.publish` | Template được giao |
| `platform-operator` | `platform.observe`, `resource.reconcile`, `incident.operate` | Cluster hoặc platform scope được phân công |
| `policy-administrator` | `policy.read`, `policy.update`, `policy.publish` | Policy scope được ủy quyền |

Permission string chỉ minh họa. Cần định nghĩa chính xác action semantics và điều kiện bổ sung. Ví dụ `deployment.execute` không nên cho phép sửa artifact hoặc bỏ qua approval; quyền triển khai cần gắn với artifact đã xác minh và request cụ thể.

## 5. Ánh xạ role với cây tài nguyên nền tảng

Tài nguyên IDP thường có quan hệ phân cấp. Một service thuộc team, có nhiều environment, mỗi environment chứa deployment và resource; template và workflow lại có vòng đời riêng. Authorization cần xác định scope trên cây tài nguyên.

Ví dụ mô hình:

```text
Organization
  ├── Team: Commerce
  │    ├── Service: orders-api
  │    │    ├── Environment: development
  │    │    │    ├── Namespace
  │    │    │    └── Deployment
  │    │    ├── Environment: staging
  │    │    └── Environment: production
  │    └── Service: catalog-api
  └── Team: Payments
       └── Service: payment-api

Platform
  ├── Template registry
  ├── Workflow registry
  ├── Shared services
  └── Cluster / cloud accounts
```

Một role binding ở cấp team có thể kế thừa xuống service do team sở hữu, nhưng không nhất thiết áp dụng cho shared service hoặc cluster. Cần định nghĩa quy tắc inheritance và ngoại lệ rõ ràng.

### Scope inheritance

Một mô hình có thể cho phép role ở scope cha áp dụng cho resource con nếu quan hệ ownership hợp lệ. Ví dụ, `service-developer` gán cho `team-commerce` được áp dụng trên `orders-api` và `catalog-api` khi cả hai có `ownerTeam=team-commerce`.

Tuy nhiên:

- Không tự động kế thừa quyền production nếu role chỉ dành cho development.
- Không kế thừa qua ranh giới team chỉ vì service phụ thuộc vào service khác.
- Không cho phép team owner thay đổi resource thuộc platform control plane.
- Không áp dụng role lên resource có owner hoặc classification chưa xác định.
- Cần có cách xử lý khi ownership chuyển từ team này sang team khác.

Nếu scope inheritance phức tạp, có thể dùng explicit role binding trên resource thay vì suy ra từ toàn bộ cây. Ưu tiên quy tắc dễ hiểu, có thể kiểm tra và không mở rộng quyền bất ngờ.

## 6. RBAC, ABAC và policy decision

RBAC gán permission qua role; ABAC bổ sung thuộc tính của principal, resource và context. IDP thường cần kết hợp cả hai.

Ví dụ, một developer có role `service-developer`, nhưng chỉ được tạo deployment nếu:

- Service thuộc team của họ.
- Environment là development hoặc staging.
- Artifact đã qua kiểm tra bắt buộc.
- Request không vượt quota.
- Không có policy deny đang áp dụng.

Một production deployer có thể có quyền `deployment.execute`, nhưng request production vẫn cần approval hợp lệ và artifact digest đã được phê duyệt.

### Thuộc tính thường dùng trong ABAC

| Nhóm thuộc tính | Ví dụ | Nguồn dữ liệu |
|---|---|---|
| Principal | `subjectId`, `department`, `employmentStatus` | Identity provider / HR directory |
| Group | `groupIds`, `teamMembership` | Directory / group sync |
| Role | `roleBindings`, `permissionSet` | IDP authorization service |
| Resource | `serviceId`, `ownerTeam`, `environment`, `criticality` | Service catalog / resource registry |
| Request | `action`, `artifactDigest`, `changeType`, `approvalRef` | API / workflow |
| Context | `incidentId`, `timeWindow`, `networkZone`, `riskLevel` | Incident system / policy context |

Nguồn thuộc tính cần có mức tin cậy và freshness. Ví dụ, `ownerTeam` từ catalog có thể là nguồn có thẩm quyền cho service; `team` do client tự gửi trong request không nên được dùng để cấp quyền nếu chưa xác minh.

### Ví dụ policy minh họa

```text
ALLOW service.read
  IF principal has role service-reader
  AND resource.ownerTeam in principal.teamMembership

ALLOW deployment.execute
  IF principal has role production-deployer
  AND resource.environment == "production"
  AND resource.serviceId in principal.assignedServices
  AND request.artifact.scanStatus == "passed"
  AND request.approval.status == "approved"

DENY access
  IF principal.employmentStatus != "active"

DENY secret.read
  IF principal is a human user
  AND request.action is direct-secret-value-read
```

Đây là pseudo-policy, không phải cú pháp của một policy engine cụ thể. Cần có default-deny cho action nhạy cảm, kiểm thử allow/deny và định nghĩa rõ cách xử lý khi attribute thiếu hoặc stale. Không nên coi giá trị thiếu là điều kiện được phép.

## 7. Ownership không đồng nghĩa với quyền truy cập toàn phần

Service catalog thường lưu `ownerTeam` hoặc `owner` để xác định ai chịu trách nhiệm vận hành. Ownership giúp định tuyến thông báo, incident, access request và review. Nhưng quyền của owner cần được định nghĩa theo action.

Ví dụ, service owner có thể:

- Cập nhật metadata, tài liệu và kênh hỗ trợ của service.
- Yêu cầu thêm thành viên hoặc role binding trong phạm vi team.
- Tạo release request và xem trạng thái deployment.
- Xem log/metrics đã được cấp cho service.
- Phê duyệt một số thay đổi theo policy nếu không có xung đột lợi ích.

Owner không mặc nhiên được:

- Đọc secret thô của workload.
- Thay đổi policy bảo mật toàn tổ chức.
- Truy cập database của service khác.
- Bỏ qua approval production.
- Sửa cluster hoặc cloud account ngoài phạm vi được giao.

Nếu ownership thay đổi, IDP cần cập nhật owner metadata và đánh giá lại role binding kế thừa. Không nên để team cũ giữ quyền vô thời hạn sau khi service đã chuyển giao.

## 8. Vòng đời identity và tự động cập nhật quyền

Quyền truy cập thay đổi khi nhân sự gia nhập, chuyển team, nghỉ việc hoặc thay đổi trách nhiệm. IDP cần đồng bộ vòng đời identity để tránh quyền cũ tồn tại lâu hơn nhu cầu.

### Joiner, mover, leaver

- **Joiner:** người mới gia nhập; tài khoản được tạo, group membership và quyền cơ bản được cấp theo vai trò công việc.
- **Mover:** người chuyển team hoặc vị trí; quyền cũ cần được đánh giá và thu hồi trước hoặc cùng lúc quyền mới được cấp.
- **Leaver:** người rời tổ chức; tài khoản và session cần bị vô hiệu hóa, group membership/role binding được thu hồi, token và credential liên quan được xử lý.

IDP không nên tự suy ra toàn bộ vòng đời nhân sự. Nguồn có thẩm quyền như directory hoặc HR system cần phát sự kiện; IDP phản ánh thay đổi vào role binding và access cache theo SLA đã xác định.

### Đồng bộ group và role

Có thể dùng SCIM hoặc API directory để đồng bộ user/group khi hệ thống nguồn hỗ trợ. Quy trình đồng bộ cần:

1. Xác thực nguồn và quyền truy cập directory.
2. Lấy thay đổi theo delta hoặc full sync.
3. Xác minh group ID và trạng thái membership.
4. Cập nhật mapping và role binding.
5. Thu hồi quyền đã mất, kể cả quyền kế thừa.
6. Ghi audit và metric về độ trễ đồng bộ.

Nếu sync thất bại, cần có cảnh báo và chính sách fail-safe. Với quyền nhạy cảm, không nên giữ quyền cũ vô thời hạn chỉ vì không đồng bộ được directory. Ngược lại, xóa hàng loạt role binding do lỗi dữ liệu tạm thời cũng có thể làm gián đoạn vận hành. Cần phân loại thay đổi, kiểm tra tính hợp lệ và có quy trình xử lý sự cố sync.

### Token và session sau khi thu hồi quyền

Thu hồi group membership không nhất thiết làm token đã phát hành mất hiệu lực ngay. Cần xác định:

- Access token sống bao lâu.
- Có introspection hoặc revocation mechanism không.
- API có kiểm tra role binding hiện tại hay chỉ đọc claims trong token.
- Cache authorization được làm mới khi nào.
- Session có thể bị revoke hoặc buộc đăng nhập lại ra sao.

Với action production hoặc secret access, có thể cần kiểm tra quyền gần thời điểm thực thi thay vì chỉ dựa vào token claims cũ. Token ngắn hạn giúp giảm cửa sổ rủi ro nhưng không thay thế cơ chế thu hồi và authorization đúng scope.

## 9. Provisioning và deprovisioning quyền

Quyền có thể được cấp qua group mapping, role binding hoặc access request có approval. Nền tảng cần lưu nguồn gốc của quyền để biết tại sao principal có một permission.

### Access request

Một access request nên ghi:

- Người yêu cầu và principal nhận quyền.
- Role hoặc permission được yêu cầu.
- Resource scope và environment.
- Lý do nghiệp vụ và thời hạn cần quyền.
- Owner hoặc approver có thẩm quyền.
- Điều kiện hoàn tất và ngày hết hạn.

Ví dụ, một developer cần quyền `service-operator` trên `orders-api/staging` trong hai ngày để điều tra incident test. Request nên cấp scope và TTL cụ thể, không thêm người đó vào group `platform-admin`.

### Quyền tạm thời

Quyền tạm thời phù hợp với incident, migration, hỗ trợ hoặc công việc đặc biệt. Cần:

- Scope nhỏ nhất.
- Thời hạn rõ ràng và tự hết hiệu lực.
- Approval theo risk level.
- Audit mọi action trong thời gian elevation.
- Thu hồi ngay khi incident hoặc công việc kết thúc.
- Review sau khi hết hạn.

Không nên dùng role lâu dài cho một nhiệm vụ ngắn hạn. Nếu quyền tạm thời được gia hạn nhiều lần, cần xem xét trách nhiệm hoặc quy trình vận hành có thay đổi lâu dài không.

### Deprovisioning

Khi principal rời group hoặc không còn ownership, hệ thống cần xác định quyền nào bị thu hồi. Cần xét cả role trực tiếp, role qua group, role được kế thừa từ team và quyền tạm thời. Việc thu hồi phải có audit và cập nhật các cache/token theo chính sách.

## 10. Service identity và quyền của automation

Pipeline, controller và automation là principal riêng. Ví dụ, workflow tạo repository cần quyền trên source control; deployment controller cần quyền apply resource trong namespace; log collector cần quyền đọc telemetry. Mỗi workload chỉ nên có permission cần cho action của nó.

### Workload identity federation

Thay vì lưu cloud key hoặc token dài hạn trong secret, có thể dùng workload identity federation để đổi identity của pipeline/runtime thành token ngắn hạn tại provider. Điều kiện trust nên giới hạn theo:

- Issuer và audience.
- Repository/project hoặc pipeline identity.
- Branch, environment hoặc workflow ref khi phù hợp.
- Service account hoặc workload namespace.
- Resource scope và permission cần thiết.

Không nên tin mọi job từ một repository đều có quyền production. Cần phân biệt pull request từ fork, branch không được bảo vệ và pipeline release đã qua policy.

### Tách identity theo nhiệm vụ

Không dùng một service account có quyền quản trị rộng cho mọi workflow. Có thể tách:

| Workload identity | Quyền điển hình |
|---|---|
| `repo-provisioner` | Tạo repository và thiết lập team permission |
| `namespace-provisioner` | Tạo namespace và gắn quota/policy trong cluster được giao |
| `deployment-controller` | Triển khai workload vào namespace/environment được phép |
| `catalog-sync` | Đọc metadata và cập nhật entity catalog theo scope |
| `log-query-service` | Truy vấn log qua service account có tenant filter |
| `diagnostic-runner` | Chạy probe allowlist với network scope giới hạn |

Tách identity làm giảm blast radius khi credential hoặc workflow bị lộ. Cần xoay vòng, thu hồi và theo dõi quyền của workload tương tự human identity.

## 11. Access review và phát hiện quyền dư thừa

Quyền được cấp hợp lệ hôm nay có thể không còn cần thiết sau khi team, service hoặc nhiệm vụ thay đổi. Access review giúp xác nhận các role binding còn đúng mục đích.

Một access review nên xem xét:

- Principal còn hoạt động và thuộc đúng team không?
- Group membership có owner và nguồn dữ liệu rõ không?
- Role có phù hợp trách nhiệm hiện tại không?
- Scope có rộng hơn mức cần thiết không?
- Quyền production hoặc secret access có còn cần không?
- Quyền tạm thời đã hết hạn nhưng vẫn tồn tại không?
- Service owner và approver có còn đúng không?
- Workload identity có permission không được sử dụng không?

Review có thể theo chu kỳ hoặc kích hoạt khi có thay đổi quan trọng như chuyển team, đổi owner, service decommission hoặc incident. Quyền nhạy cảm cần review thường xuyên hơn quyền đọc metadata công khai.

### Quy trình review

1. Tạo snapshot role binding và nguồn cấp quyền.
2. Gửi danh sách cho manager, service owner hoặc resource owner có trách nhiệm.
3. Yêu cầu xác nhận giữ, thu hẹp hoặc thu hồi.
4. Escalate các quyền không được xác nhận đúng hạn.
5. Thực hiện thay đổi và xác minh đã có hiệu lực.
6. Lưu quyết định, người review và bằng chứng audit.

Không nên xem việc không phản hồi là xác nhận giữ quyền. Với quyền rủi ro cao, policy có thể yêu cầu thu hồi hoặc chuyển escalation khi quá hạn.

## 12. Audit và khả năng giải thích quyết định quyền

Khi một request được allow hoặc deny, IDP cần có khả năng giải thích dựa trên dữ liệu và policy đã dùng. Audit record nên lưu:

- Principal ID, issuer và loại principal.
- Group membership hoặc role binding liên quan.
- Action và resource scope.
- Policy/rule version và context quan trọng.
- Kết quả allow/deny và reason code.
- Thời điểm, request/correlation ID và client.
- Nguồn đồng bộ identity gần nhất nếu liên quan.

Không nên lưu access token, refresh token hoặc secret thô vào audit. Nếu cần lưu claims để điều tra, chỉ lưu các claim cần thiết, có phân loại dữ liệu và retention rõ.

### Access decision explanation

Thông báo deny nên giúp người dùng hiểu cần làm gì mà không tiết lộ cấu trúc bảo mật nội bộ quá mức. Ví dụ:

- “Bạn chưa có quyền deploy vào production cho service này.”
- “Bạn có thể tạo request staging; production cần approver được phân công.”
- “Quyền truy cập đã hết hạn; gửi access request mới nếu nhiệm vụ vẫn cần.”
- “Service owner chưa được xác định trong catalog; liên hệ platform support.”

Operator có thể xem chi tiết rule, role binding và source claim theo quyền cao hơn. Developer không cần nhận toàn bộ policy source hoặc danh sách group nhạy cảm để biết bước tiếp theo.

## 13. Mô hình role binding minh họa

Một role binding có thể biểu diễn như sau:

```yaml
apiVersion: platform.example/v1
kind: RoleBinding
metadata:
  name: commerce-service-developers
spec:
  subjects:
    - kind: Group
      id: "grp-7a31"
      source: corporate-idp
  roleRef:
    name: service-developer
    version: "2.0"
  scope:
    resourceType: Service
    selector:
      ownerTeam: team-commerce
    environments:
      - development
      - test
      - staging
  conditions:
    principalStatus: active
    requireMfaForSensitiveActions: true
  lifecycle:
    managedBy: identity-sync
    reviewEveryDays: 90
```

Đây là ví dụ mô hình hóa, không phải schema chuẩn của Kubernetes hoặc một identity provider cụ thể. Trong triển khai thật, selector cần được giới hạn và kiểm tra; role version phải bất biến; nguồn group phải được xác minh. Quyền production có thể cần một binding khác với scope, approval và thời hạn riêng.

### Không dùng wildcard scope thiếu kiểm soát

Một binding áp dụng cho `resourceType: *` hoặc mọi environment có thể cấp quyền rộng ngoài ý muốn. Nếu cần role toàn cục cho platform operator, scope và permission phải được review rõ, có owner, có thời hạn hoặc access review phù hợp. Wildcard nên là ngoại lệ có chủ đích, không phải default.

## 14. Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Dùng email làm identity key duy nhất | Đổi email có thể làm mất hoặc gán nhầm quyền | Dùng immutable subject/directory ID cùng issuer |
| Ánh xạ group name theo chuỗi tùy ý | Đổi tên hoặc tạo group mới có thể cấp quyền sai | Dùng group ID, allowlist và owner rõ |
| Gộp group và role | Cấu trúc tổ chức bị gắn cứng với permission | Tách membership, role, permission và scope |
| Gán role toàn cục cho team developer | Developer có thể truy cập service ngoài team | Scope theo ownership và resource assignment |
| Coi owner là admin toàn quyền | Ownership vượt quá trách nhiệm thực tế | Định nghĩa action cụ thể cho service owner |
| Không xử lý nested group | Quyền thiếu hoặc mở rộng ngoài dự kiến | Công bố semantics và test group expansion |
| Không thu hồi quyền khi chuyển team/nghỉ việc | Quyền cũ tồn tại lâu dài | JML sync, token/session revocation và audit |
| Chỉ dựa vào claims cũ trong token | Quyền đã thu hồi vẫn có thể được sử dụng | Token ngắn hạn và kiểm tra authorization hiện tại cho action nhạy cảm |
| Dùng tài khoản cá nhân cho automation | Khó audit, quyền phụ thuộc nhân sự | Workload identity riêng và least privilege |
| Không review role binding | Quyền dư thừa tích tụ | Access review theo chu kỳ và sự kiện |
| Không giải thích quyết định deny | Người dùng gửi ticket vòng lặp | Reason code và hướng dẫn access request |

## Câu hỏi tự kiểm tra

1. Identity, principal, group, role, permission, resource và scope khác nhau như thế nào?
2. Vì sao cần dùng định danh ổn định từ identity provider thay vì chỉ dùng email hoặc display name?
3. Group membership được ánh xạ sang role binding theo quy tắc nào?
4. Khi nào role ở scope team có thể kế thừa xuống service và khi nào phải dừng inheritance?
5. RBAC và ABAC kết hợp như thế nào để kiểm tra quyền deploy production?
6. Ownership trong service catalog có ý nghĩa gì và vì sao không đồng nghĩa với quyền admin toàn phần?
7. Joiner, mover và leaver cần kích hoạt những thay đổi access nào?
8. Làm thế nào để thu hồi quyền khi token hoặc session cũ vẫn còn hiệu lực?
9. Vì sao pipeline và controller cần workload identity riêng thay vì dùng tài khoản cá nhân hoặc credential quản trị chung?
10. Access review cần kiểm tra những role binding, scope và quyền tạm thời nào?
11. Một quyết định allow/deny cần lưu dữ liệu gì để có thể audit và giải thích?

Ánh xạ người dùng, nhóm và vai trò với tài nguyên nền tảng là nền tảng của self-service an toàn. Khi identity được liên kết với nguồn có thẩm quyền, group được tách khỏi role, permission được giới hạn theo resource scope và vòng đời quyền được đồng bộ, IDP có thể trao quyền tự chủ cho từng team mà vẫn bảo vệ được ranh giới giữa service, môi trường và tổ chức.
