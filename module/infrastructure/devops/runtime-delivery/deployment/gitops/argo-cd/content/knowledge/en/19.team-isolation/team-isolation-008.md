# Chuẩn hóa quy trình tự phục vụ với giới hạn và quyền phê duyệt rõ ràng

Một đội có thể tự đăng ký ứng dụng, đề nghị bản phát hành và theo dõi kết quả mà không cần quyền quản trị Argo CD. Điều kiện là đường tự phục vụ phải có hợp đồng đầu vào, giới hạn được thực thi và người chịu trách nhiệm cho từng quyết định.

Nếu mỗi yêu cầu đều phải nhờ platform sửa YAML thủ công, quy trình khó mở rộng. Nếu chỉ trao quyền tạo Application hoặc sửa ApplicationSet rộng, đội có thể nhận khả năng vượt quá phạm vi đã thống nhất. Chuẩn hóa quy trình giúp các thao tác lặp lại đi theo một đường rõ ràng, còn thay đổi ranh giới được xử lý bởi đúng người có thẩm quyền.

Bài thuộc chương **Phân tách nhóm** của module **DEVOPS_ARGO_CD**. Trọng tâm là thiết kế luồng GitOps tự phục vụ, nối quyền Git với AppProject, RBAC và chính sách Kubernetes, đồng thời lưu được bằng chứng phê duyệt và triển khai.

## 1. Xác định đơn vị tự phục vụ và người sở hữu

Trước khi chọn portal hoặc generator, mô tả thứ đội được yêu cầu. Ví dụ:

```text
Sản phẩm: đăng ký ứng dụng của Red trong môi trường dev
Đầu vào: tên ứng dụng, commit workload đã kiểm tra
Đầu ra: một Application theo mẫu chuẩn
Phạm vi: repository workload Red, namespace team-red-dev
Chủ sở hữu nghiệp vụ: đội Red
Chủ sở hữu mẫu và giới hạn: platform
Đường yêu cầu: pull request trong repository khai báo
```

Đơn vị tự phục vụ có thể là một Application, một môi trường tạm hoặc một lần promotion. Không nên gom tất cả vào một biểu mẫu tùy ý nhận nguyên manifest quản trị.

### Phân biệt thao tác trong phạm vi và thay đổi phạm vi

Đổi revision của ứng dụng Red trong namespace dev đã được cấp là thao tác trong phạm vi. Thêm cluster, cho phép CRD, đổi project hoặc cấp exec là thay đổi phạm vi.

Hai loại yêu cầu có thể dùng cùng hệ thống tiếp nhận, nhưng cần người phê duyệt và đường thực thi khác nhau. Người review bản phát hành không mặc nhiên được mở rộng quyền cho cả đội.

### Mỗi thứ cần một nguồn quản lý rõ ràng

Một thiết kế mẫu có thể giao:

| Đối tượng | Nguồn quản lý | Owner |
|---|---|---|
| Workload, Helm values hoặc Kustomize overlay | Repository workload | Đội ứng dụng |
| Yêu cầu đăng ký/promotion | Repository khai báo | Đội đề xuất, reviewer được giao |
| ApplicationSet và template | Repository platform | Platform |
| AppProject, RBAC, credential | Repository quản trị hoặc cơ chế quản trị tương ứng | Platform/quản trị danh tính |
| Quota, admission, namespace nền tảng | Nguồn cấu hình cluster | Chủ quản cluster |

Application sinh từ ApplicationSet được thay đổi tại nguồn sinh. Sửa trực tiếp Application con rồi quên template có thể khiến thay đổi bị ghi lại ở vòng reconcile tiếp theo.

## 2. Một luồng chuẩn có điểm quyết định nhìn thấy được

Luồng minh họa:

```mermaid
flowchart TD
    A[Đội tạo yêu cầu trong Git] --> B[Kiểm tra schema và policy]
    B --> C[Render tập Application dự kiến]
    C --> D[Reviewer đúng phạm vi xem diff]
    D --> E[Merge vào nhánh được bảo vệ]
    E --> F[ApplicationSet tạo hoặc cập nhật Application]
    F --> G[Argo CD đối soát workload]
    G --> H[Đối chiếu revision, kết quả và owner]
    B -->|Không đạt| R[Trả lỗi cụ thể cho người yêu cầu]
    C -->|Vượt giới hạn| R
```

Các mũi tên không tự xuất hiện chỉ vì đã cài Argo CD. Git provider, CI, generator và cấu hình đồng bộ phải được nối theo thiết kế.

### Tự phục vụ không có nghĩa mọi yêu cầu đều chờ cùng một người

Một thay đổi dev đúng hợp đồng có thể cần reviewer của đội. Promotion production có thể cần người được giao trách nhiệm phát hành. Thêm destination mới cần chủ quản hạ tầng và platform.

Chuẩn hóa nghĩa là biết trước yêu cầu thuộc loại nào, kiểm tra gì và ai được quyết định. Những yêu cầu thông thường không cần được platform diễn giải lại từ đầu.

### Không coi trạng thái biểu mẫu là quyền thực thi

Một field như `approved: true`, một nhãn `ready` hay annotation chứa số ticket có thể hỗ trợ theo dõi. Nếu người yêu cầu tự sửa được chúng, chúng không tự chứng minh đã có người có thẩm quyền phê duyệt.

Quyết định thực thi phải dựa vào cơ chế có kiểm soát: required review, rule của repository, workflow tin cậy hoặc hệ thống phê duyệt đã tích hợp. Metadata chỉ trỏ tới bằng chứng tương ứng.

## 3. Viết ma trận quyền trước khi cấp credential

Ví dụ ma trận cho Red:

| Hành động | Người đề xuất | Người phê duyệt | Cơ chế thực thi |
|---|---|---|---|
| Đăng ký app dev trong phạm vi đã cấp | Thành viên Red | Reviewer Red theo quy tắc nhóm | PR hợp lệ, ApplicationSet do platform quản lý |
| Đổi revision dev | Thành viên Red/CI được giao | Theo chính sách dev | Merge rồi automated sync |
| Promotion production | Thành viên Red | Reviewer phát hành được chỉ định | PR production, merge vào nguồn được theo dõi |
| Mở repository hoặc namespace mới | Đội có nhu cầu | Platform và chủ quản đích | Thay policy ở nguồn quản trị |
| Cấp log, exec, action hoặc token | Owner đề nghị | Người quản trị quyền tương ứng | Thay binding/policy có kiểm chứng |
| Xóa ứng dụng có dữ liệu | Owner ứng dụng | Người chịu trách nhiệm dữ liệu và vận hành | Kế hoạch lifecycle riêng |
| Xử lý khẩn cấp | Người trực được giao | Theo cơ chế khẩn cấp của tổ chức | Quyền có phạm vi, thời hạn và bằng chứng |

Đây là chính sách mẫu để thiết kế, không phải một tập role mặc định của Argo CD.

### Tách ba quyết định khác nhau

**Phê duyệt nội dung** trả lời bản thay đổi có phù hợp không. **Phê duyệt mở rộng quyền** trả lời đội được phép làm thêm điều gì. **Cho phép thực thi tại thời điểm hiện tại** trả lời bản đã duyệt có được triển khai ngay không.

Một nút Sync chỉ là thao tác thực thi với quyền tương ứng. Nó không tự yêu cầu một người khác review nội dung trước đó.

Nếu tổ chức yêu cầu người đề xuất và người phê duyệt khác nhau, quy tắc đó phải được thực thi ở hệ thống phê duyệt. Tên hai nhóm trong tài liệu chưa bảo đảm không có cùng một người ở cả hai vai trò.

## 4. Giới hạn phải được đặt ở đúng lớp

Không có một field Argo CD duy nhất kiểm soát mọi phần của quy trình.

| Điều cần giới hạn | Lớp phù hợp trong thiết kế |
|---|---|
| Ai sửa yêu cầu, ai merge | Quyền repository, branch protection/ruleset |
| Field đầu vào được phép | Schema và kiểm tra CI |
| Project/repository/destination của Application được sinh | Template do platform sở hữu và AppProject |
| Ai thao tác qua API/UI Argo CD | Argo CD RBAC |
| Ai sửa Application/AppProject trực tiếp qua kubectl | Kubernetes RBAC và admission phù hợp |
| CPU, RAM, số object trong namespace | ResourceQuota/LimitRange và chính sách cluster |
| Số Application được sinh từ bộ yêu cầu | Kiểm tra toàn bộ tập đầu vào, giới hạn của dịch vụ tự phục vụ |
| Hình thức workload được chấp nhận | Render checks và admission policy |
| Thời điểm đồng bộ | Chính sách phát hành và sync windows nếu sử dụng |

AppProject có thể giới hạn repository nguồn, destination và loại resource; đây là lớp chính sách ứng dụng, không thay toàn bộ quy trình review. [Argo CD Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

### Kiểm tra tại CI và tại API có mục đích khác nhau

CI cho lỗi sớm trên nội dung dự kiến merge. Admission kiểm tra request thực tế đi vào Kubernetes theo policy đang có hiệu lực.

Nếu có đường ghi trực tiếp được cấp hợp lệ, chỉ kiểm tra CI không tự phủ đường đó. Ngược lại, admission không biết mọi ý nghĩa nghiệp vụ như dịch vụ đã có owner trực hay chưa, trừ khi hệ thống được thiết kế để cung cấp và kiểm tra thông tin ấy.

Kubernetes hỗ trợ chính sách xác thực admission khai báo bằng CEL qua ValidatingAdmissionPolicy; policy và binding cần được cấu hình để có hiệu lực. [Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/).

## 5. Hợp đồng đầu vào nhỏ và có phiên bản

Ví dụ dịch vụ tự phục vụ phiên bản `application-registration-v1` chỉ nhận hai field:

```json
{
  "appName": "catalog",
  "revision": "0123456789abcdef0123456789abcdef01234567"
}
```

SHA trên chỉ minh họa định dạng; thay bằng commit thật đã được kiểm tra trong repository workload.

Hợp đồng mẫu:

| Field/điều kiện | Quy tắc |
|---|---|
| appName | Tên đã đăng ký cho đội, định dạng DNS đơn giản và độ dài giới hạn |
| revision | Commit đầy đủ thuộc repository workload được cấp, có kết quả kiểm tra phù hợp |
| Field lạ | Từ chối để tránh người dùng tưởng field đó có hiệu lực |
| Một đăng ký | Một appName duy nhất trong phạm vi đội/môi trường |
| Đường dẫn nguồn | Sinh từ template chuẩn và appName đã xác thực |
| Số đăng ký dev | Ví dụ tối đa 20; kiểm tra trên toàn bộ tập dự kiến sau merge |
| Owner | Lấy từ đăng ký quyền sở hữu được quản lý, không tự đổi tùy ý |

Regex kiểm tra SHA không chứng minh commit tồn tại, thuộc nhánh phát hành hay đã qua kiểm tra. Regex tên không chứng minh đội có quyền dùng tên đó. Cần kiểm tra cả ý nghĩa của giá trị.

### Field ranh giới không nằm trong form thông thường

Trong thiết kế này, người yêu cầu không chọn tự do `project`, `repoURL`, cluster server, destination namespace, plugin, credential hoặc sync options.

Platform cố định các field đó trong template. Nếu cần thay chúng, người dùng đi theo loại yêu cầu mở rộng phạm vi, thay vì thêm một key vào JSON rồi chờ controller chấp nhận.

### Tên và path cần được kiểm tra trước render

Tên app được dùng để sinh tên Application và source path. Chỉ cho giá trị phù hợp hợp đồng; không nhận đường dẫn tùy ý hoặc dùng chuỗi chưa xác thực làm template.

Sau render vẫn phải kiểm tra tên hợp lệ, không trùng Application khác và không tạo nhiều nguồn cùng quản lý một danh tính Kubernetes. Hai Application tên khác nhau có thể render cùng một ConfigMap hoặc Deployment.

## 6. Tổ chức repository và review theo quyền sở hữu

Repository khai báo minh họa:

```text
self-service-config/
  requests/
    team-red/
      dev/
        catalog.json
      prod/
        catalog.json
  platform/
    applicationsets/
    projects/
  policies/
  .github/
    CODEOWNERS
    workflows/
```

Cùng repository chỉ là một lựa chọn minh họa. Nếu quyền ghi, rule và độ tin cậy khó tách, có thể dùng repository quản trị riêng.

Với GitHub, một CODEOWNERS minh họa:

```text
/requests/team-red/dev/  @example/red-reviewers
/requests/team-red/prod/ @example/red-release-approvers
/platform/              @example/platform-owners
/policies/              @example/platform-owners
/.github/               @example/platform-owners
```

Những team này phải tồn tại và có quyền phù hợp. Đặt CODEOWNERS trên nhánh đích và bảo vệ chính các file quyết định review/CI.

### CODEOWNERS cần đi cùng quy tắc bắt buộc

GitHub CODEOWNERS chỉ định người chịu trách nhiệm; required code-owner review phải được bật để việc review trở thành điều kiện merge. Trên một dòng có nhiều owner, một owner phê duyệt có thể đã thỏa điều kiện đó; không suy rằng ghi hai team tự yêu cầu cả hai team đồng ý. [About code owners](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners).

Nếu chính sách production đòi hai loại người phê duyệt độc lập, triển khai và kiểm chứng rule/workflow có khả năng thực thi đúng điều kiện ấy.

### Phê duyệt phải gắn với nội dung cuối cùng

Yêu cầu status checks và review trên thay đổi cuối; cấu hình xử lý approval cũ khi diff thay đổi theo yêu cầu của tổ chức. Kiểm soát cả quyền bypass và direct push của người, bot và quản trị viên được giao.

GitHub branch protection có các lựa chọn required reviews, required checks và hạn chế bypass. Khả năng cụ thể phụ thuộc loại repository và gói dịch vụ đang dùng. [About protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches).

Một PR đã có comment “đồng ý” chưa chắc đã bị chặn merge khi thiếu điều kiện. Thử chính đường merge thực tế bằng danh tính phù hợp trong lab.

## 7. AppProject cho phạm vi đã được cấp

Ví dụ project Red dev dành cho một dịch vụ thực hành chỉ triển khai ConfigMap:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: team-red-dev
  namespace: argocd
spec:
  description: Red dev applications created through the approved catalog
  sourceRepos:
    - https://git.example.com/teams/red-workloads.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: team-red-dev
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

Namespace workload được platform cấp trước. Mẫu này không tạo Namespace, CRD, RoleBinding hoặc object quản trị Argo CD.

Khi phát triển dịch vụ cho Deployment/Service thật, platform phát hành phiên bản mẫu và mở loại resource có chủ đích, đi cùng policy workload. Không thêm wildcard chỉ để mọi loại manifest đều qua được.

### Repository được phép không đồng nghĩa mọi path đã được phân quyền

Một AppProject cho repository Red không tự tạo ACL Git theo thư mục. Trong thiết kế bài, source path bị cố định về cấu trúc và còn được kiểm tra ở CI.

Nếu nhiều nhóm có quyền khác nhau trên cùng repository, cần đánh giá toàn bộ nguồn mà từng nhóm có thể sửa và workload mà nguồn đó tạo. Quyền destination cũng cần khớp namespace thật của resource được render.

### Không đặt tài nguyên governance trong nguồn workload của tenant

Quyền sửa workload không nên tự cho phép thay AppProject, RBAC, template hoặc credential đã định ra ranh giới. Các đối tượng này nằm ở nguồn quản trị với owner riêng.

Đừng dùng một project có quyền ghi vào `argocd` như mặc định tiện lợi cho mọi đội. Thiết kế bài giữ namespace workload tách khỏi control plane.

## 8. ApplicationSet do platform quản lý, đầu vào do đội đề xuất

Git file generator có thể lấy tham số từ JSON/YAML để sinh Application. Ví dụ sau dùng Go template và báo lỗi khi thiếu key cần thiết. [Git Generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Git/).

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: team-red-dev-catalog
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - git:
        repoURL: https://git.example.com/platform/self-service-config.git
        revision: main
        files:
          - path: requests/team-red/dev/*.json
  template:
    metadata:
      name: 'red-{{.appName}}-dev'
      labels:
        owner-team: red
        environment: dev
        catalog-version: application-registration-v1
    spec:
      project: team-red-dev
      source:
        repoURL: https://git.example.com/teams/red-workloads.git
        targetRevision: '{{.revision}}'
        path: 'apps/{{.appName}}'
      destination:
        server: https://kubernetes.default.svc
        namespace: team-red-dev
      syncPolicy:
        automated:
          enabled: true
          prune: false
          selfHeal: true
          allowEmpty: false
```

Thay URL và revision đầu vào bằng nguồn thực tế; kiểm tra phiên bản/CRD hỗ trợ các field. Repository generator và repository workload có mục đích khác nhau. Credential đọc chúng do platform cấp theo cơ chế của bản cài, không lấy từ nội dung request.

### Template này chưa phải bộ máy xác thực hoàn chỉnh

`missingkey=error` giúp phát hiện thiếu tham số, không tự kiểm tra tên thuộc Red, SHA đã được duyệt, tổng số ứng dụng hoặc schema cấm field lạ. Những kiểm tra đó phải được triển khai tại đường nhận/merge request.

Project, repo và destination trong template là giá trị cố định. Đội không được sửa ApplicationSet hoặc nguồn chứa nó qua đường tự phục vụ thông thường.

### Quyền sửa generator source cũng là quyền có tác động

ApplicationSet có khả năng tạo/cập nhật/xóa nhiều Application. Nguồn đầu vào cần được kiểm soát ngay cả khi người dùng không có quyền sửa CR ApplicationSet; ví dụ thêm rất nhiều file có thể làm tăng lượng ứng dụng được sinh.

Giữ quyền quản trị ApplicationSet ở platform và review nguồn sinh theo giới hạn dịch vụ. Đặc biệt tránh đưa project tùy ý từ request vào template. [ApplicationSet Security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/).

### Không dùng sửa Application con làm đường tùy biến

Nếu cần một field mới, phát hành phiên bản hợp đồng/template có kiểm tra và owner. Tránh tạo thói quen sửa con bằng UI rồi chờ controller giữ nguyên.

Với thao tác tạm thời như ngừng automated sync, tìm đúng nguồn thực sự điều khiển field đó. Chỉ thay Application con chưa chắc tạo ra trạng thái bền vững trong mô hình ApplicationSet.

## 9. Quyền Argo CD theo nhu cầu quan sát và thao tác

Luồng chính của bài triển khai qua Git đã được phê duyệt và automated sync. Thành viên Red chỉ cần đọc Application để theo dõi; không cần token quản trị để portal gọi API Sync cho mọi yêu cầu.

Ví dụ các dòng policy ghép vào nguồn RBAC đang được quản lý:

```csv
p, role:red-observer, applications, get, team-red-dev/red-*-dev, allow
p, role:red-observer, applications, get, team-red-prod/red-*-prod, allow
g, org:red-members, role:red-observer
```

Ví dụ giả định Application nằm ở namespace control plane và nhóm SSO đã được xác minh. Nếu đặt Application ở namespace khác, object RBAC còn có namespace Application; cần đổi định danh theo mô hình đó.

Giữ `policy.default` ở mức tối thiểu phù hợp. Quyền từ default role không bị thu lại chỉ bằng một deny trong policy riêng. Xem [RBAC Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/).

### Cấp thêm quyền theo thao tác cụ thể

Đọc Application không tự có nghĩa được xem log, exec, restart, sửa field hoặc xóa tài nguyên. Nếu đội cần thao tác thêm, ghi rõ loại hành động, phạm vi app và người phê duyệt quyền đó.

Không cấp `applications, *` chỉ để người dùng xem trạng thái. Không dùng chung tài khoản quản trị cho người và portal; nếu dịch vụ cần API, nó dùng danh tính có phạm vi riêng và được quản lý lifecycle.

### Đường Kubernetes phải khớp thiết kế Git

Nếu thành viên vẫn có quyền patch Application hoặc AppProject trực tiếp bằng Kubernetes, họ có một đường khác với PR đang được mô tả. Kiểm tra các RoleBinding/ClusterRoleBinding thực tế và admission liên quan.

Trong mô hình Application ở `argocd`, đội không được giao quyền ghi trực tiếp vào namespace control plane. Nếu chọn Applications in any namespace, còn phải phối hợp global namespace scope, `sourceNamespaces` và Kubernetes RBAC theo tài liệu tính năng. [Applications in any namespace](https://argo-cd.readthedocs.io/en/stable/operator-manual/app-any-namespace/).

## 10. Phê duyệt promotion và thời điểm triển khai

Một thiết kế production có thể dùng ApplicationSet riêng, project riêng, destination riêng và nguồn request production được bảo vệ. Template cố định phạm vi production; request chỉ chọn revision đã đủ điều kiện.

Nếu automated sync được bật, merge request production chính là hành động đưa desired state đã duyệt vào đường triển khai. Quy trình phải nói rõ điều này để reviewer biết phê duyệt của mình có thể dẫn đến triển khai tự động.

Argo CD có thể đối soát tự động khi nhận thấy khác biệt giữa nguồn mong muốn và trạng thái live. Pipeline không nhất thiết phải gọi API Sync nếu dùng luồng này. [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

### Revision được duyệt cần khớp revision thực thi

Pin commit đầy đủ giúp chỉ ra nguồn workload cụ thể. Với Helm/Kustomize hoặc nhiều nguồn, còn phải biết dependency, values, overlay và artifact thực tế đã được sử dụng; một trường SHA trong request không tự chứng minh toàn bộ đầu vào bên ngoài đều cố định.

Manifest dùng namespace cố định cho dev không tự trở thành manifest production khi chỉ đổi destination namespace. Chuẩn bị nguồn/overlay production và kiểm tra kết quả render theo môi trường.

### Nếu cần bước thực thi thủ công sau phê duyệt

Có thể chọn automated sync tắt và một executor riêng thực hiện release sau khi kiểm tra điều kiện. Khi đó phải mô tả ai gọi executor, executor xác minh approval nào và revision nào được phép.

Quyền `sync` của Argo CD không tự biểu diễn điều kiện “chỉ SHA trong ticket đã duyệt”. Lệnh sync có khả năng chọn revision; quyền API phải được đánh giá cùng đường gọi và chính sách của executor. [argocd app sync](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_sync/).

Nếu yêu cầu ràng buộc chặt revision, không chỉ phát quyền Sync rộng cho con người rồi dựa vào lời nhắc trong runbook. Executor là thành phần tin cậy phải giữ credential, kiểm tra đầu vào và lưu bằng chứng phù hợp.

### Sync windows là điều kiện thời gian

Sync windows có thể cho phép/chặn đồng bộ theo lịch và ảnh hưởng cả manual lẫn automated sync; cấu hình còn có lựa chọn cho manual. Chúng không tự xác minh reviewer đã duyệt bản thay đổi. [Sync Windows](https://argo-cd.readthedocs.io/en/stable/user-guide/sync_windows/).

Một bản đã duyệt nhưng ngoài giờ có thể đang chờ window. Một window đang mở cũng không thay điều kiện nội dung phải được duyệt ở nguồn quản trị.

## 11. Giới hạn tài nguyên và lượng công việc

Giới hạn tổng số app cần đi cùng giới hạn workload. Ví dụ một namespace dev có quota do platform quản lý:

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-red-dev-budget
  namespace: team-red-dev
spec:
  hard:
    requests.cpu: "2"
    requests.memory: 4Gi
    limits.cpu: "4"
    limits.memory: 8Gi
    pods: "20"
    configmaps: "40"
```

Đây là ví dụ budget cần điều chỉnh theo nhu cầu thực tế. Khi dịch vụ cho phép Pod/Deployment, nguồn workload phải đáp ứng yêu cầu requests/limits và policy tương ứng.

ResourceQuota giới hạn tổng tài nguyên hoặc số object theo namespace. Nó không tự là quota “20 Application của project Red” khi nhiều project đặt Application trong cùng `argocd`. [Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/).

### Kiểm tra tập kết quả thay vì từng file riêng lẻ

CI cần xem tập Application dự kiến sau thay đổi: tổng số, tên, owner, source, destination và những app bị loại khỏi tập sinh.

Một file hợp lệ về schema vẫn có thể tạo xung đột với file khác. Nhiều PR cùng được kiểm tra trên base cũ cũng có thể cùng vượt hạn mức sau merge; lựa chọn cơ chế kiểm tra trạng thái merge cuối phù hợp với Git provider.

### Cân đối cả năng lực phục vụ của control plane

Đừng chỉ tính CPU của workload. Số app, số object, tần suất thay đổi, render Helm/Kustomize và polling generator cũng tạo tải vận hành.

Đặt mức ban đầu theo năng lực đo được, theo dõi thời gian xử lý yêu cầu và queue/reconcile, rồi điều chỉnh bằng thay đổi policy có owner. Một con số tùy ý trong tài liệu chưa phải giới hạn được thực thi.

## 12. Kiểm tra và thông báo lỗi trong đường tự phục vụ

Một pipeline trước merge có thể thực hiện theo thứ tự:

1. Xác thực quyền sửa các path và schema request; từ chối field không hỗ trợ.
2. Kiểm tra tên đã được cấp, revision tồn tại và đủ điều kiện phát hành.
3. Sinh tập Application dự kiến bằng công cụ phù hợp phiên bản đã chọn.
4. Kiểm tra project, source, destination, policy và giới hạn số lượng.
5. Render workload tại đúng revision bằng Helm/Kustomize tương ứng; kiểm tra loại resource, namespace và thay đổi lifecycle.
6. Xuất diff và kết quả cho reviewer trên nội dung cuối cùng dự kiến merge.

Không coi việc parse JSON thành công là đã kiểm tra manifest, quyền đích và ảnh hưởng của thay đổi.

### Đầu vào chưa tin cậy không được tự sửa luật kiểm tra

Workflow, policy và template là phần của nguồn quản trị. Việc một PR thay chính rule để qua được check phải được review theo quyền quản trị tương ứng.

Thiết kế CI cho PR không chạy mã chưa tin cậy với credential triển khai đặc quyền. Credential dùng cho kiểm tra nguồn, nếu cần, có phạm vi phù hợp; secret không được in vào log hoặc đưa vào artifact diff.

### Lỗi cần dẫn tới hành động cụ thể

Ví dụ thông báo tốt:

```text
Yêu cầu: team-red/dev/catalog
Không đạt: revision không có kết quả kiểm tra phát hành bắt buộc
Giá trị đã kiểm tra: <commit SHA>
Cách xử lý: hoàn tất pipeline workload rồi gửi lại revision đủ điều kiện
Owner hỗ trợ: nhóm quản lý pipeline workload
```

Thông báo “không đủ quyền” chung chung khó giúp đội tự phục vụ. Phân biệt lỗi hợp đồng, lỗi policy, lỗi nguồn không đọc được, app bị window chặn và lỗi workload sau triển khai.

Không tự nới policy hoặc chuyển project khi gặp lỗi. Nếu cần mở rộng phạm vi, chuyển yêu cầu sang đúng loại thay đổi để được quyết định.

## 13. Lab nhỏ: đăng ký một app qua đường chuẩn

Lab dùng instance Argo CD riêng, một namespace `team-red-dev` đã được cấp và hai repository minh họa đã thay bằng URL thật. Chỉ triển khai ConfigMap để quan sát quy trình mà không cần ứng dụng ngoài.

### 13.1. Chuẩn bị nguồn và danh tính

Platform quản lý project/template ở các phần trước. Git provider có rule review và checks theo thiết kế. Người Red có quyền đề xuất tại request dev, quyền đọc Application và không có quyền sửa governance trực tiếp.

Trong repository workload, path `apps/catalog` chứa manifest:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-settings
  namespace: team-red-dev
data:
  release: lab-v1
  owner: red
```

Commit manifest, lấy SHA thật và chạy những kiểm tra workload đã quy định. Request `requests/team-red/dev/catalog.json` dùng `appName: catalog` và SHA đó.

Nếu tạo lại lab, xác nhận ConfigMap cùng danh tính chưa thuộc app khác. Không dùng tài nguyên đang có owner khác làm vật thử tự phục vụ.

### 13.2. Đi qua yêu cầu, review và merge

Tạo PR request. Đối chiếu kết quả schema, revision, tập Application dự kiến và workload render. Reviewer đúng phạm vi xem diff rồi phê duyệt theo rule đã cài.

Sau merge, ApplicationSet dự kiến tạo `red-catalog-dev` trong `argocd`. Không tạo Application con thủ công để làm phép thử thành công.

Với danh tính đã được cấp quyền quan sát:

```bash
argocd app get red-catalog-dev --refresh
argocd app wait red-catalog-dev --sync --health --timeout 180
```

Quản trị lab hoặc người có quyền Kubernetes đọc workload đối chiếu:

```bash
kubectl get configmap catalog-settings -n team-red-dev -o yaml
```

Kiểm tra desired revision, trạng thái sync, condition và giá trị `data.release`. Nếu wait hết thời gian, đọc lỗi thực tế thay vì coi timeout tự chứng minh policy đang chặn đúng.

### 13.3. Kiểm tra cả đường không được phép

| Phép thử trong lab | Kết quả cần chứng minh |
|---|---|
| Thêm field project vào request | Schema từ chối field ngoài hợp đồng |
| Dùng revision không tồn tại | Kiểm tra nguồn báo lỗi trước merge |
| Đổi appName sang tên chưa được cấp | Kiểm tra ownership từ chối |
| Vượt số đăng ký cho phép | Check toàn bộ tập sau thay đổi thất bại |
| Sửa platform/template bằng danh tính Red | Không thể merge qua quyền review thường của đội |
| Thiếu reviewer bắt buộc | Merge bị chặn trên Git provider |
| Gọi API Sync bằng observer | RBAC từ chối theo thiết kế |
| Ghi Application trực tiếp qua kubectl | Kubernetes authorization không cho đường ghi đó |

Một số phép thử cần branch/request mới, không phá baseline đã triển khai. Phép thử policy nên dừng ở kiểm tra quyền hoặc merge gate khi đủ chứng minh; không cần sync chéo thật.

Ví dụ kiểm tra Argo CD RBAC dưới danh tính observer:

```bash
argocd account can-i get applications team-red-dev/red-catalog-dev
argocd account can-i sync applications team-red-dev/red-catalog-dev
argocd account can-i update projects team-red-dev
```

Kỳ vọng get được phép, sync và update project bị từ chối. Kiểm tra đúng server/context, group và default role để giải thích kết quả.

### 13.4. Thay revision qua cùng quy trình

Commit workload mới với `data.release: lab-v2`, hoàn tất checks rồi đề xuất đổi request sang SHA mới. Sau review/merge, theo dõi Application cập nhật và đối chiếu ConfigMap.

Không sửa ConfigMap live để đại diện cho lần phát hành. Với self-heal của mẫu, thay đổi live còn có thể bị đối soát về nguồn mong muốn.

Lab hoàn tất khi có thể nối một thay đổi request đã được duyệt tới đúng Application và đúng ConfigMap live, đồng thời những đường vượt phạm vi bị chặn bởi lớp đã thiết kế.

## 14. Xóa, rollback và ngoại lệ là những luồng được định nghĩa riêng

### Xóa file đăng ký có thể có tác động lifecycle

ApplicationSet có thể loại Application khỏi tập được sinh khi request biến mất. Tác động tiếp theo còn phụ thuộc policy controller, ownerReferences, finalizer và cách xóa thực tế.

Không diễn giải `prune: false` trong Application là cam kết giữ mọi tài nguyên khi Application/ApplicationSet bị xóa. Policy `create-update` của ApplicationSet cũng không tự bảo vệ mọi đường xóa do quan hệ sở hữu. [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

Với dịch vụ tự phục vụ, thay đổi xóa cần hiển thị rõ app bị loại, resource/data cần giữ, consumer, owner và cách xác nhận đã dọn xong. Lab cũng được thu hồi bằng kế hoạch này, không thử xóa ngẫu nhiên để suy ra hành vi production.

### Rollback cần quay lại trạng thái mong muốn đã chốt

Trong luồng request pin revision, một phương án là đề xuất lại revision đã biết tốt qua cùng đường phê duyệt phù hợp. Đánh giá khả năng tương thích dữ liệu và hiệu ứng đã xảy ra; quay về manifest cũ không tự hoàn tác migration hoặc side effect bên ngoài.

Nếu dùng thao tác khẩn cấp trên live, cần ghi lại và đưa nguồn Git về trạng thái vận hành mong muốn. Nếu nguồn vẫn chỉ bản lỗi, vòng đối soát tiếp theo có thể đưa ứng dụng về bản đó.

### Ngoại lệ có owner và điều kiện kết thúc

Ví dụ ngoại lệ cần ghi:

```text
Yêu cầu/incident:
Phạm vi app, môi trường và thao tác:
Lý do đường chuẩn chưa đáp ứng:
Người quyết định và người thực hiện:
Thời hạn hoặc điều kiện thu hồi:
Revision/trạng thái trước và sau:
Cách quay về nguồn quản lý chuẩn:
Bằng chứng thu hồi quyền và kiểm tra kết quả:
```

Không biến credential khẩn cấp thành tài khoản mặc định của portal. Khi ngoại lệ lặp lại, xem lại sản phẩm tự phục vụ để bổ sung khả năng đúng phạm vi thay vì kéo dài quyền rộng vô thời hạn.

## 15. Bằng chứng và chỉ số cho một quy trình có thể vận hành

Mỗi lần thay đổi cần có đủ thông tin để nối các hệ thống:

| Bằng chứng | Điều nó giúp trả lời |
|---|---|
| PR, commit cuối và kết quả checks | Nội dung nào đã đi qua đường kiểm tra? |
| Review/rule merge và người quyết định | Ai phê duyệt trong phạm vi nào? |
| Phiên bản template/policy | Application được sinh bằng hợp đồng nào? |
| Application namespace/name/project | Đối tượng Argo CD nào xử lý thay đổi? |
| Workload revision và kết quả operation | Nguồn nào được đối soát, kết quả ra sao? |
| Namespace/resource identity và trạng thái live | Ứng dụng thực tế nằm ở đâu? |
| Incident/ngoại lệ nếu có | Điều gì đã đi ngoài đường thông thường? |

Git author không tự là người bấm Sync. Với automated sync, hành động API có thể do controller thực hiện; Kubernetes audit thường thấy danh tính của thành phần Argo CD. Cần nối bằng chứng thay vì suy một danh tính duy nhất đại diện cho mọi bước.

Không lưu bearer token hoặc Secret vào artifact bằng chứng. Chỉ lưu định danh và thông tin cần thiết theo quyền truy cập của hệ thống bằng chứng.

### Theo dõi chất lượng dịch vụ tự phục vụ

Có thể theo dõi thời gian từ yêu cầu tới merge, từ merge tới kết quả đối soát, tỷ lệ bị từ chối theo loại lỗi, yêu cầu phải escalated và số ngoại lệ đang mở.

Phân biệt thời gian chờ reviewer, chờ window, lỗi nguồn và lỗi workload. Nếu mọi chậm trễ được gán cho Argo CD, đội sẽ khó sửa đúng điểm nghẽn.

## 16. Kết quả cần đạt

Một quy trình tự phục vụ tốt giúp đội biết mình được yêu cầu gì, đầu vào nào hợp lệ, ai phê duyệt và kết quả sẽ xuất hiện ở đâu. Platform giữ quyền sở hữu giới hạn và template; đội thực hiện công việc thường ngày trong phạm vi đã cấp.

Khi triển khai thực tế, cần chứng minh được cả đường cho phép và đường từ chối, giữ phê duyệt gắn với nội dung cuối cùng, rồi nối được Git với Application và trạng thái cluster. Đó là nền tảng để tự phục vụ có thể mở rộng mà quyền quyết định vẫn rõ ràng.