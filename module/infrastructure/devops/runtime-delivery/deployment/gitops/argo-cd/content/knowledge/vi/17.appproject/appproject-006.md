# Thiết kế project roles cho nhóm hoặc tài khoản tích hợp

Một nhóm cần xem trạng thái ứng dụng, một nhóm phát hành cần đồng bộ và một pipeline chỉ cần kích hoạt đúng một Application. Nếu cả ba đều dùng cùng một tài khoản quản trị, quyền thực tế vượt xa nhu cầu và việc thu hồi một tích hợp có thể ảnh hưởng những bên không liên quan.

Project roles giúp gắn **hành động, phạm vi ứng dụng và danh tính sử dụng** vào một AppProject. Role cho nhóm người thường được nối với claims từ SSO. Role cho automation có thể được dùng qua project token với thời hạn và vòng đời riêng.

Bài thuộc chương **AppProject** của module **DEVOPS_ARGO_CD**, tập trung vào thiết kế quyền có thể review, khai báo role, kiểm chứng quyền hiệu lực và quản lý token cho tích hợp GitOps.

## 1. Bắt đầu từ nhiệm vụ cần thực hiện

Đừng bắt đầu bằng câu “nhóm này cần admin hay readonly”. Hãy viết nhiệm vụ cụ thể:

| Chủ thể | Nhiệm vụ | Phạm vi hợp lý để bắt đầu |
|---|---|---|
| Nhóm quan sát | Xem tình trạng các app của đội | get trên app trong project |
| Nhóm phát hành staging | Xem và yêu cầu sync | get, sync trong project staging |
| Pipeline Catalog | Đọc trạng thái và sync Catalog API | Đúng một Application |
| Công cụ báo cáo | Đọc thông tin để lập báo cáo | Những app thực sự cần đọc |
| Người quản trị nền tảng | Sửa chính sách project | Được cấp riêng theo trách nhiệm quản trị |

Từ bảng đó mới chọn cách xác thực, role và object pattern.

Một role có tên `reader` nhưng policy là `applications, *, project/*` không phải role chỉ đọc. Tên chỉ hỗ trợ con người; policy quyết định hành vi được cho phép.

### Tách trách nhiệm người và máy khi vòng đời khác nhau

Một nhóm kỹ sư có thành viên thay đổi qua IdP. Một pipeline có secret, thời hạn token, runner và owner khác. Dùng hai role riêng giúp thay đổi quyền hoặc thu hồi credential mà không phải giải thích nhiều mục đích trong cùng một role.

Nếu hai pipeline cùng phạm vi và lifecycle có thể dùng chung role, vẫn cần định danh credential và owner của từng tích hợp. Nếu phạm vi khác, tách role thường làm việc review và thu hồi rõ hơn.

## 2. Xác thực và phân quyền là hai bước khác nhau

| Khái niệm | Câu hỏi |
|---|---|
| Authentication | Request này thuộc danh tính nào? |
| Authorization | Danh tính đó được phép làm hành động nào trên object nào? |
| AppProject policy | Ứng dụng có được lấy nguồn/đi tới đích/tạo loại resource đó không? |
| Kubernetes authorization | Identity thực thi operation có quyền API cần thiết không? |

Có JWT hợp lệ chưa có nghĩa được sync mọi app. Có quyền sync app cũng chưa có nghĩa Application được vượt destination policy hoặc quyền API của cluster.

Project roles phục vụ quyền trong Argo CD; chúng không tạo Kubernetes RoleBinding cho người dùng và không tự cấp quyền kubectl vào namespace ứng dụng.

### Ba loại danh tính cần phân biệt

```text
Người đăng nhập SSO → claims người/nhóm → role/policy tương ứng
Project token       → subject gắn project role → policy của role
Local account token → tài khoản Argo CD riêng → RBAC của tài khoản đó
```

Không tạo một local account chỉ bằng cách thêm `name` vào `spec.roles`. Role là định nghĩa quyền trong project, không phải một tài khoản có mật khẩu.

Tài liệu User Management phân biệt project role token, local user API token và các phương án tích hợp khác. [CI/CD Pipeline Authentication](https://argo-cd.readthedocs.io/en/stable/operator-manual/user-management/#cicd-pipeline-authentication).

## 3. Đọc đúng cấu trúc policy của role

Ví dụ:

```yaml
spec:
  roles:
    - name: ci-catalog
      description: Đọc và đồng bộ Catalog API staging
      policies:
        - p, proj:catalog-staging:ci-catalog, applications, get, catalog-staging/catalog-api-staging, allow
        - p, proj:catalog-staging:ci-catalog, applications, sync, catalog-staging/catalog-api-staging, allow
```

Một dòng policy có dạng:

```text
p, subject, resource, action, object, effect
```

Đọc dòng sync:

| Thành phần | Giá trị trong ví dụ | Ý nghĩa |
|---|---|---|
| subject | proj:catalog-staging:ci-catalog | Role ci-catalog của project catalog-staging |
| resource | applications | Đối tượng phân quyền Argo CD |
| action | sync | Hành động được yêu cầu |
| object | catalog-staging/catalog-api-staging | Phạm vi app được xét quyền |
| effect | allow | Cho phép theo policy này |

Subject của project role phải khớp cấu trúc `proj:<project-name>:<role-name>`. Không chỉ đổi tên role trong YAML mà giữ subject cũ trong policies. [Project Roles](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/#project-roles).

### Applications không phải tên Kubernetes kind

`applications` trong policy nói về resource phân quyền của Argo CD. Nó không phải danh sách `Deployment`, `Service` hoặc `ConfigMap` được phép tạo.

Resource kind policy của project là phần cấu hình riêng. Một pipeline có `applications, sync` vẫn phải tuân thủ những giới hạn nguồn, đích và loại tài nguyên mà AppProject áp dụng.

### Role có thể có quyền đọc project để hỗ trợ truy cập

Khi đọc policy hiệu lực, có thể thấy quyền đọc chính project do cơ chế project role tạo ra. Đừng dùng giả định “chỉ có hai dòng đã viết nên không thể có bất kỳ quyền hỗ trợ nào” để thay việc kiểm chứng.

Mã thực thi tạo runtime policy và xử lý project subject khi đánh giá request. [Project RBAC policy enforcement](https://raw.githubusercontent.com/argoproj/argo-cd/stable/server/rbacpolicy/rbacpolicy.go).

## 4. Thiết kế role cho nhóm người dùng SSO

Ví dụ một nhóm quan sát và một nhóm phát hành:

```yaml
spec:
  roles:
    - name: observer
      description: Xem các Application staging của Catalog
      groups:
        - org:catalog-observers
      policies:
        - p, proj:catalog-staging:observer, applications, get, catalog-staging/*, allow
    - name: releaser
      description: Xem và đồng bộ các Application staging của Catalog
      groups:
        - org:catalog-releasers
      policies:
        - p, proj:catalog-staging:releaser, applications, get, catalog-staging/*, allow
        - p, proj:catalog-staging:releaser, applications, sync, catalog-staging/*, allow
```

Các giá trị groups là ví dụ. Chúng phải khớp claims mà cấu hình SSO/RBAC thực tế cung cấp, không phải tên nhóm tùy ý chỉ tồn tại trong AppProject.

### Xem group mà phiên đăng nhập thực sự có

Với người dùng lab đã đăng nhập đúng server:

```bash
argocd account get-user-info
```

Lệnh hỗ trợ đọc thông tin người dùng/nhóm trong ngữ cảnh hiện tại. [argocd account get-user-info](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_account_get-user-info/).

Không sao chép JWT phiên đăng nhập vào công cụ giải mã trên web để tìm group. Chỉ cần thông tin danh tính/claims phù hợp từ cơ chế được quản trị.

Nếu group không có trong phiên, thêm một dòng allow chưa chắc giải quyết được lỗi. Cần kiểm tra cấu hình IdP, scopes/claims, giá trị group và phiên đã được làm mới theo cơ chế của môi trường.

### Chỉ thêm quyền quan sát bổ sung khi có nhu cầu

Đọc thông tin Application, đọc logs và exec vào Pod là những khả năng khác nhau. Một nhóm quan sát trạng thái chưa chắc cần terminal trong workload.

Nếu cần logs, biểu đạt riêng và kiểm chứng theo resource/action tương ứng. Đừng mở toàn bộ resource/action bằng `*` để khắc phục một màn hình logs chưa truy cập được.

## 5. Thiết kế role cho tài khoản tích hợp hoặc pipeline

Một pipeline chỉ sync một Application có thể dùng role không gắn human group:

```yaml
spec:
  roles:
    - name: ci-catalog-api
      description: Tích hợp phát hành Catalog API staging
      policies:
        - p, proj:catalog-staging:ci-catalog-api, applications, get, catalog-staging/catalog-api-staging, allow
        - p, proj:catalog-staging:ci-catalog-api, applications, sync, catalog-staging/catalog-api-staging, allow
```

Phạm vi này dễ giải thích hơn `catalog-staging/*` khi pipeline không cần thao tác worker hoặc UI.

### Không cấp update chỉ để pipeline kích hoạt sync

Nếu nguồn/destination đã được quản lý bằng Git, pipeline thường chỉ cần yêu cầu đồng bộ và đọc kết quả. Quyền sửa Application, xóa Application hoặc sửa AppProject phải được đánh giá như nhu cầu khác.

Nếu workflow thật sự cần tạo/sửa Application, hãy xác định nguồn sở hữu và lý do không thực hiện bằng thay đổi khai báo trong Git. Đừng âm thầm nâng role sync thành role quản trị để tránh thiết kế workflow đó.

### Sync vẫn là quyền thay đổi môi trường

Một sync có thể cập nhật workload, chạy hook và tham gia lifecycle resource theo cấu hình/operation được phép. Cấp sync không phải cấp một phép đọc vô hại.

Các khả năng như override, resource action hoặc thao tác đặc biệt cần được xem riêng theo phiên bản. Đừng dùng `applications, *` như cách bảo đảm mọi pipeline command sẽ chạy.

### Không suy rằng thiếu dòng rollback đã chặn rollback

Tài liệu hiện hành có kiểm tra quyền rollback riêng theo cấu hình opt-in. Khi chưa bật cơ chế đó, rollback tiếp tục dùng quyền sync để tương thích. Vì vậy cần kiểm chứng nếu yêu cầu tổ chức là tách người sync và người rollback. [RBAC — Separate Rollback Permission](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/#enabling-separate-rollback-permission).

## 6. Object pattern phải đúng với vị trí Application CR

Trong mô hình Application nằm ở namespace control plane, ví dụ thường dùng:

```text
catalog-staging/catalog-api-staging
catalog-staging/*
```

Nếu bật Application ở namespace khác, object identity trong RBAC có thêm namespace của Application:

```text
<project>/<application-namespace>/<application-name>
```

Ví dụ:

```text
catalog-staging/catalog-apps/catalog-api-staging
```

Namespace ở giữa là nơi chứa Application CR, không phải mặc định namespace workload. Application trong namespace control plane vẫn có quy tắc tương thích được tài liệu mô tả. [Applications in any namespace — Application RBAC](https://argo-cd.readthedocs.io/en/stable/operator-manual/app-any-namespace/#application-rbac).

### Wildcard cần được review theo matcher đang dùng

Không coi dấu `/` như một hàng rào đường dẫn filesystem trong mọi pattern RBAC. Với glob mode, cách matching có thể làm một pattern ngắn khớp nhiều dạng object/action hơn người viết dự kiến.

Khi cần đúng một app, dùng object cụ thể. Khi dùng wildcard cho toàn project, ghi rõ nó còn áp dụng cho app mới được thêm vào project về sau.

Nếu cấu hình dùng matcher khác, kiểm tra theo matcher đó. Không mang kết quả từ một công cụ glob cục bộ sang coi là bằng chứng cho server Argo CD.

## 7. Đọc tổng quyền hiệu lực, không chỉ role vừa thêm

Một người có thể nhận quyền từ nhiều group, global role và policy mặc định. Thêm một role nhỏ không tự thu hẹp những quyền rộng đã có từ nơi khác.

Các phần cần đối chiếu:

| Nguồn quyền | Điều cần đọc |
|---|---|
| Project roles | Subject, group binding, action và object |
| Global RBAC | Role/group assignment và các policy liên quan |
| policy.default | Mức quyền mặc định của danh tính được áp dụng |
| Phiên đăng nhập | Claims/group thực tế tại thời điểm request |
| Tính năng phiên bản | Quy tắc rollback, fine-grained resource permission hoặc tùy chọn liên quan |

Tài liệu lưu ý quyền mặc định của người đã xác thực không thể bị thu hồi bằng một deny thông thường như cách người viết dễ suy luận. Chính sách mặc định phải được thiết kế phù hợp ngay từ đầu. [RBAC Configuration — Default Policy](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/#default-policy-for-authenticated-users).

### Deny không thay việc tìm nguồn quyền

Nếu người dùng vẫn thấy ứng dụng ngoài phạm vi mong muốn, đừng thêm nhiều deny ngẫu nhiên vào project. Hãy xác định request đang dùng danh tính nào và quyền đến từ đâu.

Với project token, đọc đường xử lý project subject và phạm vi chính sách tương ứng của phiên bản. Không suy rằng token của một project trở thành tài khoản quản trị toàn hệ thống vì có một chuỗi policy rộng.

### Quyền ngoài Argo CD cũng cần được nhận diện

Một người có quyền sửa trực tiếp AppProject hoặc Application bằng Kubernetes API có một đường thao tác khác với API Argo CD. Kiểm chứng role qua UI không mô tả đầy đủ quyền của credential kubectl đó.

Khi thử project role, không dùng `--core` để thay cho đường API server thông thường rồi kết luận token/SSO policy đã được kiểm chứng. Mô hình xác thực và phân quyền của đường đó khác.

## 8. Project token là credential của role

Một project token gắn với subject của role. Policy thay đổi thì quyền được đánh giá theo policy hiện tại, không phải một bản snapshot bất biến của quyền lúc phát hành token.

Điều này giúp thu hẹp hoặc điều chỉnh phạm vi, nhưng cũng có nghĩa mở role từ một app sang toàn project có thể mở rộng khả năng của những token còn hiệu lực thuộc role đó.

### Thông tin cần quản lý cho mỗi token

```text
Project và role:
Owner vận hành:
Pipeline/job sử dụng:
Mục đích và app được phép:
ID, thời điểm phát hành và hết hạn:
Nơi lưu secret đã được quản lý:
Quy trình rotation:
Điều kiện và người thu hồi:
```

Định danh/metadata token không phải toàn bộ chuỗi bearer token. Không đưa giá trị token vào Git, ảnh chụp hướng dẫn, log pipeline hoặc mô tả ticket.

### Tạo token có thời hạn

CLI hỗ trợ tạo token với thời hạn và output chỉ token:

```bash
argocd proj role create-token catalog-staging ci-catalog-api --expires-in 24h --token-only
```

Lệnh trên tạo và trả một credential mới; trong vận hành thật, đưa output trực tiếp qua đường lưu secret đã được quản lý, không để pipeline in nó vào log. Cờ và hành vi thời hạn được mô tả tại [argocd proj role create-token](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_proj_role_create-token/).

Thời hạn phải phù hợp tần suất chạy và khả năng rotation. Token ngắn hạn nhưng không có bên cấp lại hợp lệ sẽ làm workflow dừng khi hết hạn; token dài hạn không có lịch thu hồi tạo nợ vận hành.

### Ai được phát hành và thu hồi?

Đừng mặc định chỉ một chuỗi policy sync quyết định toàn bộ quyền quản lý token. Quyền project và group membership có thể tham gia vào việc phát hành/thu hồi theo phiên bản; cần kiểm tra cấu hình thật.

Mã server hiện hành xét quyền update project hoặc membership của role theo cơ chế tương ứng. Điều này cần được tính khi gắn human group vào một role. [Project token API implementation](https://raw.githubusercontent.com/argoproj/argo-cd/stable/server/project/project.go).

## 9. Rotation và thu hồi phải được kiểm chứng

Một trình tự rotation dễ theo dõi:

1. Tạo credential mới có metadata/owner rõ ràng cho đúng role.
2. Đưa vào secret store của đúng tích hợp.
3. Chạy kiểm chứng bằng credential mới với những action/object đã chốt.
4. Thu hồi token cũ qua cơ chế của phiên bản đang vận hành.
5. Xác minh token cũ không còn được chấp nhận và workflow mới vẫn hoạt động.

Không chỉ xóa giá trị khỏi một biến CI rồi coi credential đã bị thu hồi ở server. Bản sao cũ có thể còn ở runner hoặc hệ thống khác.

### Dùng đúng định danh khi revoke

CLI được tài liệu mô tả có cú pháp:

```text
argocd proj role delete-token PROJECT ROLE-NAME ISSUED-AT
```

Đọc metadata của đúng token và xác minh đối số mà CLI version đó yêu cầu. Không tự truyền một UUID vào vị trí mà CLI đang yêu cầu issued-at dạng số. [argocd proj role delete-token](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_proj_role_delete-token/).

### Không lẫn ba thao tác

| Thao tác | Phạm vi cần hiểu |
|---|---|
| Thu hồi một token | Credential cụ thể không còn dùng được |
| Sửa policy role | Ảnh hưởng những chủ thể/token đang dựa vào role |
| Xóa role hoặc bỏ group binding | Ảnh hưởng đường nhận quyền tương ứng, không tự xóa mọi quyền từ nguồn khác |

Thu hồi token cũng không phải thao tác hoàn tác operation đã được server chấp nhận. Nếu một sync đã chạy, phải xử lý trạng thái operation và workload theo quy trình vận hành riêng.

## 10. Kiểm chứng role bằng ma trận hành động

Với role `ci-catalog-api`, một ma trận ban đầu:

| Action/resource/object | Mong muốn |
|---|---|
| get applications catalog-staging/catalog-api-staging | Cho phép |
| sync applications catalog-staging/catalog-api-staging | Cho phép |
| update applications catalog-staging/catalog-api-staging | Không được role này cấp |
| delete applications catalog-staging/catalog-api-staging | Không được role này cấp |
| sync applications catalog-staging/catalog-worker-staging | Không được role này cấp |
| update projects catalog-staging | Không được role này cấp |

Những dòng “không được role này cấp” cần được kiểm chứng trên tổng quyền hiệu lực của chủ thể, không chỉ đọc YAML.

CLI có thể hỏi quyền của danh tính hiện tại:

```bash
argocd account can-i get applications catalog-staging/catalog-api-staging
argocd account can-i sync applications catalog-staging/catalog-api-staging
argocd account can-i update applications catalog-staging/catalog-api-staging
argocd account can-i delete applications catalog-staging/catalog-api-staging
argocd account can-i sync applications catalog-staging/catalog-worker-staging
```

Cú pháp được mô tả tại [argocd account can-i](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_account_can-i/).

### Tránh dùng admin để kiểm tra role của người khác

Nếu lệnh đang dùng phiên admin, kết quả cho biết admin được làm gì. Nó không mô phỏng role chỉ vì người chạy vừa đọc tên role đó.

Công cụ kiểm tra policy cục bộ hữu ích cho cú pháp/matching, nhưng phải hiểu tập policy nó đã nạp. Một file global policy không tự chứng minh đã bao gồm runtime policy của AppProject, claims, token validity và mọi cấu hình server.

Đọc giới hạn công cụ và đầu vào tại [argocd admin settings rbac can](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_admin_settings_rbac_can/). Sau kiểm tra policy, vẫn cần kiểm chứng đường request thật bằng chủ thể phù hợp.

## 11. Lab: token chỉ được đồng bộ một Application

Lab cần một Argo CD dành cho thực hành, namespace đích `project-role-lab` đã tồn tại và quyền quản trị phù hợp để chuẩn bị project/token. Không thay global default policy của hệ thống dùng chung chỉ để làm kết quả thử khớp bảng.

Các giả định khác:

- Application CR ở namespace `argocd`.
- Cluster đích cùng nơi cài Argo CD; URL in-cluster được dùng trong ví dụ.
- Repository lab có thể được đọc và mọi tên object đều dành riêng cho bài.
- Có CLI context `role-lab-admin` để chuẩn bị bằng danh tính được cấp quyền.
- Thử quyền qua API server Argo CD, không qua `--core`.

### 11.1. Khai báo project và role automation

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: project-role-lab
  namespace: argocd
spec:
  description: Kiểm chứng role giới hạn đúng một Application
  sourceRepos:
    - https://git.example.com/training/argo-labs.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: project-role-lab
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
  roles:
    - name: ci-alpha
      description: Chỉ đọc và sync Application role-alpha
      policies:
        - p, proj:project-role-lab:ci-alpha, applications, get, project-role-lab/role-alpha, allow
        - p, proj:project-role-lab:ci-alpha, applications, sync, project-role-lab/role-alpha, allow
```

Thay URL bằng nguồn thật, áp dụng project qua quy trình lab và đọc lại role/policy. Role này không gắn group người dùng trong bài.

### 11.2. Chuẩn bị hai Application có resource khác nhau

Ở path `labs/project-roles/alpha`, dùng ConfigMap tên `role-alpha-settings`. Ở path `labs/project-roles/beta`, dùng ConfigMap tên `role-beta-settings`. Ví dụ manifest Alpha:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: role-alpha-settings
  namespace: project-role-lab
data:
  owner: alpha
```

Manifest Beta có tên `role-beta-settings` và `data.owner: beta`. Hai nguồn không cùng khai báo một danh tính ConfigMap.

Application:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: role-alpha
  namespace: argocd
spec:
  project: project-role-lab
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: main
    path: labs/project-roles/alpha
  destination:
    server: https://kubernetes.default.svc
    namespace: project-role-lab
---
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: role-beta
  namespace: argocd
spec:
  project: project-role-lab
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: main
    path: labs/project-roles/beta
  destination:
    server: https://kubernetes.default.svc
    namespace: project-role-lab
```

Commit/push nguồn, tạo hai Application và review baseline bằng danh tính chuẩn bị. Không bật automated sync để quan sát thao tác của token lab.

### 11.3. Phát hành token lab mà không in giá trị

Trong một phiên được phép phát hành, bảo đảm không có biến token CI đang ghi đè credential quản trị. Ví dụ PowerShell giữ output trong biến:

```powershell
$labRoleToken = argocd --argocd-context role-lab-admin proj role create-token `
    project-role-lab ci-alpha --expires-in 20m --token-only
if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($labRoleToken)) {
    throw 'Không tạo được token lab'
}
$labRoleToken = $labRoleToken.Trim()
```

Không `Write-Output` biến token, không bật chế độ transcript/debug làm lộ credential. Dùng phiên thực hành được kiểm soát hoặc secret injection phù hợp.

Bằng danh tính chuẩn bị, ghi metadata token qua cơ chế quản lý role: project, role, issued-at, expiry và ID. Không xuất toàn bộ bearer token vào hồ sơ bài tập.

### 11.4. Thực sự dùng credential của role để hỏi quyền

Đoạn sau tạm dùng token trong process và khôi phục giá trị môi trường trước đó:

```powershell
$previousRoleLabAuth = $env:ARGOCD_AUTH_TOKEN
try {
    $env:ARGOCD_AUTH_TOKEN = $labRoleToken
    argocd --argocd-context role-lab-admin account can-i get applications project-role-lab/role-alpha
    argocd --argocd-context role-lab-admin account can-i sync applications project-role-lab/role-alpha
    argocd --argocd-context role-lab-admin account can-i update applications project-role-lab/role-alpha
    argocd --argocd-context role-lab-admin account can-i delete applications project-role-lab/role-alpha
    argocd --argocd-context role-lab-admin account can-i sync applications project-role-lab/role-beta
    argocd --argocd-context role-lab-admin app get role-alpha
}
finally {
    if ($null -eq $previousRoleLabAuth) {
        Remove-Item Env:ARGOCD_AUTH_TOKEN -ErrorAction SilentlyContinue
    }
    else {
        $env:ARGOCD_AUTH_TOKEN = $previousRoleLabAuth
    }
}
```

Tên context chọn endpoint/server đang dùng; biến môi trường trong khối thử cung cấp token role. Xác minh phiên bản CLI thực tế dùng credential mong muốn, không còn auth flag hoặc cơ chế khác ghi đè.

Ghi kết quả từng dòng. Các phép `can-i` không thực hiện delete/update thật. Nếu quyền ngoài ma trận xuất hiện, điều tra danh tính và policy hiệu lực trước khi tiếp tục.

### 11.5. Sync Alpha trong phạm vi lab

Sau khi ma trận quyền được xác nhận, dùng cùng cách cấp token tạm thời để review rồi chạy:

```bash
argocd app get role-alpha
argocd app sync role-alpha
argocd app get role-alpha --show-operation
```

Ba lệnh này phải được thực hiện bằng credential role, không phải lặp lại dưới phiên admin sau khi đã khôi phục biến môi trường. Đồng thời kiểm tra ConfigMap Alpha qua API bằng danh tính đọc cluster đã được cấp.

Không thử xóa Beta để chứng minh role không có quyền. Kết quả `can-i sync` trên Beta và các kiểm chứng không phá hủy phù hợp đã đáp ứng mục tiêu quyền của bài.

### 11.6. Thu hồi và xác nhận token cũ không còn dùng được

Khôi phục danh tính được phép quản lý token. Đọc đúng issued-at của token vừa tạo và dùng cú pháp revoke của CLI đang chạy:

```text
argocd --argocd-context role-lab-admin proj role delete-token project-role-lab ci-alpha ISSUED_AT_CUA_TOKEN_LAB
```

Thay đối số cuối bằng giá trị số thực tế, xác nhận đúng credential lab khi CLI hỏi. Không dùng thời điểm mẫu hoặc chọn một token khác chỉ vì cùng role.

Sau revoke, tạm dùng lại `$labRoleToken` cho một request đọc vô hại như `app get role-alpha` để xác nhận credential cũ không còn được chấp nhận. Khôi phục môi trường và bỏ biến token sau khi hoàn tất:

```powershell
$labRoleToken = $null
```

Không ghi token lỗi vào báo cáo. Lưu loại lỗi/trạng thái và metadata đủ đối chiếu.

### 11.7. Kết quả lab cần có

| Kiểm chứng | Bằng chứng |
|---|---|
| Subject đúng role | Project/role và credential đã dùng |
| Alpha get/sync được phép | can-i và operation Alpha |
| Update/delete không được role cấp | Kết quả kiểm tra quyền, không thao tác xóa thật |
| Beta không được sync bởi role | Kết quả can-i với object Beta |
| Sync không vượt policy project | Resource Alpha đúng namespace/loại được phép |
| Token đã thu hồi | Request đọc bằng token cũ bị từ chối |

Kết thúc, dọn đúng Application/ConfigMap lab theo ownership và lifecycle đã chốt. Việc dọn bài không yêu cầu mở rộng role CI thành role xóa tài nguyên.

## 12. Quản lý role như chính sách có owner

Role nên nằm trong nguồn khai báo AppProject được review. Ghi mục đích, owner và nhóm tích hợp chịu ảnh hưởng trước khi thay policy.

Những thay đổi cần được đánh giá về phạm vi:

- Đổi object cụ thể thành wildcard.
- Thêm action update, delete, override hoặc exec.
- Gắn thêm một group có membership rộng.
- Chuyển role dùng cho staging sang phạm vi production.
- Mở quyền quản lý ApplicationSet hoặc tài nguyên cấu hình nền tảng.

Đây là những thay đổi hành vi, không chỉ là chỉnh văn bản YAML. Kiểm thử cả trường hợp phải được phép và phải bị từ chối bằng danh tính phù hợp.

### Thay đổi membership và phiên đăng nhập

Bỏ một người khỏi nhóm IdP cần được đánh giá theo cơ chế token/session/claim refresh của hệ thống. Không hứa rằng một phiên cũ đã lập tức mất mọi quyền chỉ vì directory vừa thay đổi.

Với sự cố credential tích hợp, xác định token cần revoke, role/policy liên quan và operation đã chạy. Bỏ group binding của người dùng không tự thay cơ chế revoke project token đã được phát hành.

### Không để nguồn cũ phục hồi quyền đã thu hồi

Nếu role được Helm, Kustomize hoặc một Application quản trị tạo ra, sửa đúng nguồn. Một thao tác live có thể bị nguồn cấp trên ghi lại, làm role hoặc policy rộng xuất hiện trở lại.

Sau thay đổi, đọc lại AppProject live và kiểm chứng request. Không chỉ dựa vào việc commit đã merge hoặc UI vừa hiển thị thông báo lưu thành công.

## 13. Điều tra lỗi role theo từng lớp

| Hiện tượng | Kiểm tra đầu tiên |
|---|---|
| Người có group nhưng không nhận quyền | Group/claims của phiên có khớp groups trong role không? |
| Role có tên đúng nhưng policy không tác dụng | Subject có đúng proj:project:role và object có đúng định dạng không? |
| Token đăng nhập được nhưng không sync Alpha | Role có action sync trên đúng object không? |
| Can-i báo cho phép nhưng operation thất bại | Project source/destination/resource policy, sync window, API và trạng thái môi trường |
| Người chỉ được dự kiến xem nhưng vẫn sửa được | Quyền global/default/group khác hoặc credential đang dùng |
| App ở namespace khác bị từ chối | Object policy có đúng project/namespace/application không? |
| Token tự hết hạn giữa workflow | Thời hạn, clock và quy trình cấp lại/rotation |
| Revoke một token nhưng pipeline vẫn chạy được | Có token mới/cached secret khác, đúng server và đúng credential chưa? |
| Role bị mở rộng ngoài ý định | Nguồn quản lý policy, thay đổi wildcard/action và owner review |
| Đã thu hồi mà sync vẫn đang chạy | Operation có được chấp nhận trước thời điểm thu hồi không? |

Khi thu thập bằng chứng, giữ endpoint Argo CD, danh tính/role, action/object, thời điểm và message. Tránh đính kèm bearer token; nó không cần thiết để người review hiểu sai lệch quyền.

## 14. Kết quả cần đạt

Bạn cần thiết kế được role từ một nhiệm vụ cụ thể, viết đúng subject/action/object, chọn cách gắn danh tính phù hợp và kiểm chứng tổng quyền hiệu lực bằng request thật.

Role cho nhóm người cần nối với membership và phiên đăng nhập được quản trị. Role cho tích hợp cần credential có owner, thời hạn, rotation và thu hồi có kiểm chứng. Khi cả hai được quản lý trong nguồn khai báo và giữ phạm vi rõ ràng, AppProject trở thành nơi thể hiện trách nhiệm vận hành của nhóm ứng dụng trong GitOps.