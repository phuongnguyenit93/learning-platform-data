# Bảo vệ quyền project và thông tin xác thực trước dữ liệu từ pull request

Pull Request generator giúp tạo môi trường preview từ PR, nhưng PR là dữ liệu do người đóng góp có thể thay đổi. Tên nhánh, tiêu đề, labels, head commit và manifest ở commit đó không nên tự quyết định project đặc quyền, cluster đích hoặc credential mà controller được phép sử dụng.

Mục tiêu của bài học là giữ ranh giới rõ ràng: quản trị viên kiểm soát quyền và template; PR chỉ cung cấp dữ liệu trong phạm vi được phép. Lab dùng một PR cụ thể, project chỉ cho ConfigMap, namespace riêng, sync thủ công và kiểm tra SHA đã được duyệt trước khi triển khai.

## 1. Xác định đầu vào nào không đáng tin cậy

PR từ thành viên nội bộ vẫn có thể chứa lỗi hoặc thay đổi chưa được review. PR từ fork còn thuộc phạm vi quyền khác. Không suy luận PR an toàn chỉ vì được hệ thống SCM trả về qua API có xác thực.

| Dữ liệu | Ai có thể làm thay đổi? | Cách sử dụng phù hợp |
| --- | --- | --- |
| Title, branch | Người tạo hoặc người cập nhật PR theo quyền SCM | Hiển thị có escape hoặc điều kiện khám phá hạn chế |
| PR number | Provider cấp trong phạm vi repository | Thành phần identity kết hợp repo/instance cố định |
| Labels | Người có quyền quản lý labels trên PR | Tín hiệu workflow, không thay thế phê duyệt commit |
| Head SHA | Thay đổi khi PR nhận commit mới | Revision cụ thể để review và triển khai |
| Manifest tại head SHA | Tác giả mã nguồn của PR | Render/kiểm tra trong phạm vi quyền preview |
| ApplicationSet, AppProject, Secret reference | Quản trị viên được tin cậy | Chính sách cố định ngoài quyền sửa của PR |

Một label preview-approved có thể tiếp tục tồn tại khi tác giả push commit mới. Pin source vào head_sha giúp biết chính xác commit đang được yêu cầu, nhưng head_sha mới vẫn không tự trở thành commit đã được phê duyệt.

Pull Request generator hỗ trợ metadata và revision như number, branch, title, head_sha. Tài liệu cũng lưu ý rủi ro khi template hóa project bằng dữ liệu PR. [Pull Request Generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Pull-Request/).

## 2. Tách mặt phẳng quản trị khỏi repository workload PR

```mermaid
flowchart TD
    Admin[Quản trị viên và reviewer chính sách] --> Control[Git quản trị: ApplicationSet, Project, Secret reference]
    Author[Tác giả PR] --> PR[Metadata PR và head commit]
    Control --> Template[Template cố định về quyền và destination]
    PR --> Params[Tham số PR được giới hạn]
    Params --> Template
    Template --> App[Application preview]
    App --> Review[Kiểm tra manifest và SHA đã duyệt]
    Review --> Sandbox[Namespace hoặc cluster preview]
```

Không để PR workload có quyền sửa đồng thời template quản trị đang quyết định project, nguồn credential hoặc quyền cluster. Nếu các file cùng repository, đường triển khai quản trị phải đọc một revision/path được bảo vệ riêng và review phù hợp; không theo chính branch PR chưa duyệt để cập nhật policy của nó.

ApplicationSet là khả năng tạo và sửa Application trên diện rộng. Người được sửa set có thể đổi nguồn dữ liệu hoặc tham chiếu Secret; quyền Kubernetes sửa set và quyền API Argo CD sửa set đều cần được kiểm soát. [ApplicationSet Security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/).

Một thay đổi PR bình thường không nên cần các quyền update AppProject, sửa argocd-rbac-cm, ghi cluster credential hoặc tạo ApplicationSet trong namespace điều khiển Argo CD.

## 3. Hard-code những trường quyết định quyền

Cấu hình nguy hiểm với ý định preview không đặc quyền:

```yaml
template:
  spec:
    project: '{{ .branch }}'
```

Tên nhánh lúc này trở thành lựa chọn project. Normalize tên nhánh chỉ giúp xử lý ký tự; nó không biến tên project do PR chọn thành quyết định được quản trị viên duyệt.

Thiết kế preview nên giữ cố định:

```yaml
template:
  spec:
    project: pr-preview
    source:
      repoURL: https://github.com/your-lab-org/preview-service.git
      targetRevision: '{{ .head_sha }}'
      path: preview
    destination:
      server: https://kubernetes.default.svc
      namespace: 'pr-safe-{{ .number }}'
```

RepoURL là repository đã được quản trị viên cho phép, không lấy URL tùy ý từ PR. Namespace được tạo từ PR number trong repo đã cố định, không dùng trực tiếp title hoặc tên nhánh làm destination. Trong lab còn giới hạn đúng một PR number và một namespace bằng project.

Đừng dùng project default như một lựa chọn tiện lợi nếu nó vẫn có source/destination/resource quyền rộng. Tạo project riêng với source, destination và kind tối thiểu cần thiết. [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

Nguồn Git được cho phép không có nghĩa mọi commit trong nguồn đó đã được review. AppProject sourceRepos giới hạn repository, không phải một cơ chế approval cho từng SHA.

## 4. Phân biệt ba nhóm credential

| Credential | Ai sử dụng? | Phạm vi cần kiểm soát |
| --- | --- | --- |
| API SCM | ApplicationSet controller gọi API PR | Repository được đọc, metadata PR, vòng đời token |
| Git repository | Repo-server đọc source ở revision preview | Clone URL, repository/credential template, quyền đọc cần thiết |
| Cluster deployment | Argo CD apply tài nguyên vào đích | Cluster/namespace/resource verbs tối thiểu |

Token API đọc được PR không tự cấp quyền clone Git. Credential clone không tự giới hạn quyền Kubernetes. Cả ba không nên được mount vào workload PR hoặc đưa vào annotation, Helm values, ConfigMap hay log preview.

Với repository private, cấu hình credential Git phù hợp qua cơ chế quản trị Argo CD. Không nhúng token vào repoURL hoặc tạo URL có password để làm preview hoạt động. [Private Repositories](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/).

Giữ tokenRef.secretName/key và custom API endpoint trong cấu hình quản trị cố định. Nếu người không đáng tin cậy có thể thay endpoint gửi request đồng thời chọn Secret reference, credential có thể bị gửi ra ngoài phạm vi dự định. Quản trị viên có thể giới hạn endpoint, tắt SCM/PR generators khi không dùng và bật tokenRef strict mode.

Khi strict mode bật, Secret tokenRef cần label argocd.argoproj.io/secret-type=scm-creds. Label này cho phép Secret tham gia cơ chế reference theo cấu hình, không làm token tự trở nên ít quyền hoặc an toàn để lộ. API allowlist cũng chỉ áp dụng theo phạm vi hỗ trợ của provider, không thay thế quyền sửa manifest. [SCM Providers secrets consideration](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Appset-Any-Namespace/#scm-providers-secrets-consideration).

Kiểm tra token rotation bằng cùng danh tính và cùng repository, không chỉ xác nhận Secret có tên đúng. Xóa Secret trong Kubernetes cũng không tự thu hồi token ở SCM.

## 5. Giới hạn project chưa đủ để cách ly mã PR chạy trong Pod

Project có thể giới hạn repository, destination và loại tài nguyên. Nó không thay thế admission policy kiểm tra trường của Pod, quyền Kubernetes của credential hoặc kiểm soát mạng giữa các namespace.

Nếu PR được triển khai Deployment, tác giả có thể điều khiển image, command, serviceAccountName, volumes và nhiều trường khác trừ khi có policy chặn. Không cho kind Secret trong project chưa đủ ngăn workload đọc Secret sẵn có trong cùng namespace bằng cách mount.

Kubernetes lưu ý quyền tạo workload có thể mang theo khả năng dùng tài nguyên và ServiceAccount trong namespace đó. Vì vậy, không đặt token quản trị, production Secret hay ServiceAccount đặc quyền trong namespace chạy mã preview không đáng tin cậy. [Kubernetes RBAC good practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/#workload-creation).

Với preview có Pod, cần thiết kế thêm theo mô hình đe dọa thực tế:

- Namespace hoặc cluster riêng theo mức độ tin cậy, không triển khai vào namespace Argo CD.
- ServiceAccount runtime ít quyền; không tự mount token API khi workload không cần.
- Admission policy kiểm soát đặc quyền, host access, image và ServiceAccount được dùng.
- NetworkPolicy có hiệu lực với CNI để giới hạn kết nối tới hệ thống nội bộ/metadata endpoint theo thiết kế.
- Quota và thời hạn sống cho môi trường PR để giới hạn tài nguyên sử dụng.

Pod Security Admission và network/tenant isolation là các lớp bổ sung, không tự được tạo bởi ApplicationSet. [Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/), [Kubernetes Multi-tenancy](https://kubernetes.io/docs/concepts/security/multi-tenancy/).

Lab dưới đây chỉ cho ConfigMap, không chạy mã PR dưới dạng Pod. Điều này giúp tập trung kiểm tra ranh giới cấu hình mà không đòi hỏi dựng đầy đủ sandbox cho mã thực thi. Kết quả lab không chứng minh một project cho Deployment tùy ý đã có mức cách ly tương đương.

## 6. Tránh biến dữ liệu PR thành YAML hoặc lệnh thực thi

Title và branch chỉ nên là dữ liệu. Không nối chúng trực tiếp vào shell command, URL đặc quyền hoặc YAML patch mà thiếu validation/escaping đúng ngữ cảnh.

`templatePatch` có thể sửa nhiều trường của template. Tài liệu cảnh báo rủi ro chèn cấu trúc từ input không tin cậy và gợi ý toJson cho trường hợp cần escape chuỗi, chẳng hạn newline. Đồng thời, spec.project không được hỗ trợ trong templatePatch; không vì giới hạn đó mà suy luận patch hoàn toàn an toàn. [Template Patch](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Template/#template-patch).

Hai lớp cần phân biệt:

| Kiểm soát | Giải quyết điều gì? |
| --- | --- |
| Escape/serialize đúng kiểu | Giữ dữ liệu trong cấu trúc chuỗi, tránh phá cú pháp |
| Allowlist và policy quyền | Quyết định giá trị/trường đó có được phép ảnh hưởng triển khai không |

Một chuỗi đã escape tốt vẫn có thể là tên project hoặc endpoint không được phép nếu logic cho người dùng chọn chúng. Lab không dùng templatePatch, không dùng title để tạo policy và chỉ dùng number/head SHA ở những vị trí đã xác định.

Nếu CI dùng sự kiện PR đặc quyền để cấp credential, không checkout và thực thi mã PR chưa tin cậy trong cùng job có token/quyền rộng. Tách việc kiểm tra mã với bước cấp phép triển khai và secret delivery. [GitHub Actions secure use](https://docs.github.com/en/actions/reference/security/secure-use).

## 7. Lab một PR cụ thể với ConfigMap

### 7.1. Chuẩn bị trước khi gắn label

Dùng cluster và repository lab, Argo CD/ApplicationSet controller hoạt động, CLI tương thích server, kubectl và jq. Lệnh bên dưới dùng Bash; PowerShell cần đổi biến, quote và nối dòng. Đây là hướng dẫn thực hành, không phải lệnh đã chạy trong môi trường của bạn.

```bash
export KUBE_CONTEXT='training-lab'
export ARGO_CONTEXT='training-lab'
set -o pipefail
kubectl config get-contexts
argocd context
argocd version --argocd-context "$ARGO_CONTEXT"
```

Repo ví dụ là your-lab-org/preview-service. Thay owner/repo bằng repository thật ở mọi manifest. Ví dụ dùng PR number 17; thay tất cả số 17 tương ứng bằng PR lab thực tế, không chỉ sửa tên Application.

Mở PR có file `preview/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: preview-message
  labels:
    training.example.com/lab: pr-boundary
data:
  message: reviewed-preview-content
```

Không chứa credential hoặc dữ liệu thật. Chưa gắn label preview-approved. Ghi URL repository, PR number, base/head repository, author và head SHA đang review. Nếu là fork, kiểm tra Argo CD có thể lấy đúng commit qua source đã cố định; khi không resolve được, dừng để thiết kế cơ chế fetch/artifact tin cậy, không đổi repoURL thành URL bất kỳ từ PR.

### 7.2. Chuẩn bị namespace và project quản trị riêng

Kiểm tra namespace pr-safe-17, set pr-safe-lab và Application pr-safe-17 chưa thuộc đối tượng khác rồi tạo namespace:

```bash
kubectl --context "$KUBE_CONTEXT" create namespace pr-safe-17
```

File quản trị `pr-preview-project.yaml` nằm ngoài quyền sửa của PR workload:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: pr-preview
  namespace: argocd
spec:
  description: ConfigMap-only preview for one reviewed lab PR
  sourceRepos:
    - https://github.com/your-lab-org/preview-service.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: pr-safe-17
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

Project không cho Secret, Pod, Deployment, Role, RoleBinding, Application hoặc ApplicationSet. Không cho tài nguyên cluster scope và không cho destination namespace argocd. Đây là allowlist cho manifest Argo CD sẽ triển khai, không thay đổi quyền Kubernetes thực tế của controller.

Trong lab cô lập có thể dùng destination nội bộ như trên. Hệ thống preview chạy mã thật cần credential đích/cluster sandbox có quyền thấp đã được kiểm chứng. Không thay cluster Secret của một installation đang dùng chung để áp dụng mẫu lab này.

```bash
kubectl --context "$KUBE_CONTEXT" apply -f pr-preview-project.yaml
```

### 7.3. Token khám phá không nằm trong PR

Quản trị viên cấp token API có quyền đọc PR của đúng repository qua cơ chế quản lý bí mật. Nếu lab dùng file token được bảo vệ ngoài Git:

```bash
kubectl --context "$KUBE_CONTEXT" -n argocd create secret generic pr-discovery-token \
  --from-file=token=/secure/runtime/pr-discovery-token

kubectl --context "$KUBE_CONTEXT" -n argocd label secret pr-discovery-token \
  argocd.argoproj.io/secret-type=scm-creds

kubectl --context "$KUBE_CONTEXT" -n argocd get secret pr-discovery-token --show-labels
```

Đường dẫn là ví dụ; file thật chỉ chứa token hợp lệ, không có ký tự thừa và không được commit. Không in data Secret để chứng minh token đã tạo. Secret ở namespace argocd, không ở namespace workload PR. Credential clone Git được cấu hình riêng nếu repository private.

### 7.4. ApplicationSet cố định project/repository và giới hạn đúng PR

File quản trị `pr-safe-appset.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: pr-safe-lab
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions: ["missingkey=error"]
  generators:
    - pullRequest:
        requeueAfterSeconds: 1800
        github:
          owner: your-lab-org
          repo: preview-service
          tokenRef:
            secretName: pr-discovery-token
            key: token
          labels:
            - preview-approved
      selector:
        matchLabels:
          number: "17"
  syncPolicy:
    preserveResourcesOnDeletion: true
  template:
    metadata:
      name: 'pr-safe-{{ .number }}'
      labels:
        governance.example.com/set-key: pr-safe-lab
        training.example.com/lab: pr-boundary
      annotations:
        governance.example.com/pr-number: '{{ .number }}'
        governance.example.com/discovered-head: '{{ .head_sha }}'
    spec:
      project: pr-preview
      source:
        repoURL: https://github.com/your-lab-org/preview-service.git
        targetRevision: '{{ .head_sha }}'
        path: preview
        directory:
          recurse: false
          include: configmap.yaml
      destination:
        server: https://kubernetes.default.svc
        namespace: 'pr-safe-{{ .number }}'
      syncPolicy: {}
```

Không có automated hoặc RollingSync. ApplicationSet vẫn tự cập nhật targetRevision khi head đổi, nhưng Application workload không tự apply vì cấu hình lab không có cơ chế tự sync.

Source ép renderer plain directory và chỉ chọn configmap.yaml. Điều đó giới hạn phạm vi render trong lab; PR vẫn có thể sửa nội dung của chính file đó, vì vậy project và bước review manifest vẫn cần thiết. Không bật plugin hoặc đổi sang Helm chỉ để chạy file chưa đánh giá.

Label là tín hiệu khám phá, selector number là giới hạn inventory của lượt lab. Cả hai không phải bằng chứng commit đã được duyệt. Identity dùng PR number trong repository đã cố định, không dùng title hay head SHA để tạo tên Application mới theo từng commit.

### 7.5. Gắn label có kiểm soát và preview đúng inventory

Reviewer kiểm tra nội dung PR và ghi head SHA cụ thể đã duyệt. Sau đó người có quyền quản lý workflow mới gắn label preview-approved. Đừng để tác giả tự gắn label như một cách tự cấp quyền triển khai nếu mô hình tin cậy không cho phép.

```bash
argocd appset generate pr-safe-appset.yaml -o yaml \
  --argocd-context "$ARGO_CONTEXT"
```

Đầu ra phải đúng một Application pr-safe-17, project pr-preview, repository cố định, revision bằng head SHA được review, source path preview, destination pr-safe-17 và không có automated.

Nếu chưa có label hoặc PR không còn mở, tập có thể rỗng theo điều kiện khám phá. Trong giai đoạn bạn đang mong đợi một PR đã được duyệt, tập rỗng là điều cần giải thích trước khi tiếp tục; lỗi API không phải một tập rỗng hợp lệ.

Có thể kiểm tra tên với dry-run hiện hành:

```bash
if ! argocd appset create pr-safe-appset.yaml --dry-run -o json \
  --argocd-context "$ARGO_CONTEXT" > pr-preview.json; then
  printf '%s\n' 'STOP: PR preview failed'
  exit 1
fi

if ! jq -e '
  (.status.resources | type == "array") and
  ([.status.resources[].name] == ["pr-safe-17"])
' pr-preview.json; then
  printf '%s\n' 'STOP: unexpected PR Application inventory'
  exit 1
fi
```

Điều chỉnh cách đọc output nếu phiên bản có schema khác sau khi đối chiếu tài liệu; không dùng fallback rỗng để bỏ qua lỗi. Preview Application không phải bước triển khai workload hoặc bằng chứng quyền đã đủ chặt. [appset generate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/), [appset create](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_create/).

Quản trị viên tạo set từ nguồn quản trị đã review:

```bash
kubectl --context "$KUBE_CONTEXT" apply -f pr-safe-appset.yaml
```

Chờ controller sinh Application; kiểm tra owner reference về UID set hiện tại và các field quyền/source/destination. Không apply output Application riêng bằng tay để tạo đường quản lý song song.

### 7.6. Gắn approval vào repository, PR và SHA

Một bản ghi approval tối thiểu:

```text
SCM instance: github.com
Repository: your-lab-org/preview-service
PR: 17
Reviewed head SHA: ...
Rendered manifest reviewed: ...
Allowed project/destination: pr-preview / training-lab / pr-safe-17
Reviewer and time: ...
Approval expires or becomes stale when head changes: yes
```

Head SHA phải được lấy từ PR/API tin cậy rồi đối chiếu nội dung đã review, không lấy từ một chuỗi do title/comment của tác giả cung cấp.

Trong shell của người thực hiện triển khai đã được cấp quyền:

```bash
export APPROVED_SHA='replace-with-the-reviewed-head-commit-sha'
```

Không copy nguyên placeholder. Với GitHub lab dùng SHA-1 đầy đủ, kiểm tra biến là 40 ký tự hex:

```bash
if ! printf '%s' "$APPROVED_SHA" | jq -R -e 'test("^[0-9a-f]{40}$")' >/dev/null; then
  printf '%s\n' 'STOP: provide the full reviewed GitHub head SHA'
  exit 1
fi
```

Đây là kiểm tra hình thức, không xác minh commit đã được duyệt. Cơ chế approval bên ngoài vẫn phải quyết định SHA đó được phép triển khai.

### 7.7. Kiểm tra Application có đúng giới hạn trước render/sync

```bash
if ! argocd app get pr-safe-17 -o json --argocd-context "$ARGO_CONTEXT" \
  > pr-safe-application.json; then
  printf '%s\n' 'STOP: unable to read Application'
  exit 1
fi

if ! jq -e --arg sha "$APPROVED_SHA" '
  .metadata.name == "pr-safe-17" and
  .metadata.namespace == "argocd" and
  .spec.project == "pr-preview" and
  .spec.source.repoURL == "https://github.com/your-lab-org/preview-service.git" and
  .spec.source.targetRevision == $sha and
  .spec.source.path == "preview" and
  .spec.source.directory.include == "configmap.yaml" and
  (.spec.source.directory.recurse != true) and
  .spec.destination.server == "https://kubernetes.default.svc" and
  .spec.destination.namespace == "pr-safe-17" and
  ((.spec.sources // []) | length == 0) and
  (.spec.source.plugin == null) and
  (.spec.syncPolicy.automated == null)
' pr-safe-application.json; then
  printf '%s\n' 'STOP: Application differs from the reviewed boundary or SHA'
  exit 1
fi
```

Thay repository literal trong gate cùng với manifest. Kiểm tra này dùng snapshot Application; nó không khóa object khỏi mọi cập nhật sau đó. Vì PR head có thể đổi giữa các bước, lần sync phải chỉ rõ SHA đã duyệt, không chỉ gọi sync vào “revision hiện tại” một cách ngầm định.

Lab không có Helm parameters, Kustomize overrides, multiple sources hay plugin. Khi mở rộng, những field đó cũng cần nằm trong review/policy; chỉ kiểm tra project và repoURL chưa đủ chứng minh manifest render giống checkout được duyệt.

### 7.8. Render và diff tại SHA đã duyệt

```bash
argocd app manifests pr-safe-17 --revision "$APPROVED_SHA" \
  --argocd-context "$ARGO_CONTEXT"

argocd app diff pr-safe-17 --revision "$APPROVED_SHA" \
  --argocd-context "$ARGO_CONTEXT"
```

Review output ở đúng revision: trong lab chỉ có ConfigMap preview-message, đúng data, không có tài nguyên quản trị, hook hoặc namespace khác. Diff có thể dùng exit code biểu thị có khác biệt; cần phân biệt diff dự kiến với lỗi render/API.

Các lệnh render/diff không tự duyệt nội dung. Nếu output có Secret hay dữ liệu nhạy cảm ngoài dự kiến, xử lý qua kênh phù hợp và không đăng toàn bộ artifact lên PR công khai. [app manifests](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_manifests/), [app diff](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_diff/).

### 7.9. Sync đúng SHA bằng danh tính triển khai tin cậy

Người hoặc bot triển khai phải là danh tính được quản trị, có scope đúng Application và không chạy mã PR trong tiến trình giữ credential đó. Thực hiện:

```bash
argocd app sync pr-safe-17 --revision "$APPROVED_SHA" \
  --argocd-context "$ARGO_CONTEXT"
argocd app wait pr-safe-17 --operation --timeout 120 \
  --argocd-context "$ARGO_CONTEXT"
```

Revision tường minh giữ operation nhắm đúng commit đã duyệt ngay cả khi generator nhận head mới sau bước kiểm tra. Không dùng --retry-refresh để tự chuyển retry sang revision mới chưa được duyệt. Không thay SHA bằng tên branch ở bước cuối. [app sync](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_sync/).

Một số installation yêu cầu quyền override khi truyền revision tường minh. Từ Argo CD 3.2 có cấu hình `application.sync.requireOverridePrivilegeForRevisionSync` để kiểm soát đường này. Không cấp override rộng cho tác giả PR hoặc tắt kiểm tra chỉ để lệnh thành công; danh tính release/bot được tin cậy và giới hạn scope phải được thiết kế trước. [RBAC override](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/#the-override-action).

Nếu môi trường không cho phép cách sync revision này, dùng quy trình promotion tin cậy pin Application desired về SHA đã được duyệt rồi triển khai qua đường được phê duyệt. Không tự mở quyền. Một approval catalog hoặc manifest quản trị riêng chứa SHA approved là cách tách giá trị đang được PR đề nghị khỏi giá trị thực sự được phép deploy.

Đọc operation result và workload:

```bash
argocd app get pr-safe-17 -o json --argocd-context "$ARGO_CONTEXT" \
  | jq --arg sha "$APPROVED_SHA" '
      {desiredRevision: .spec.source.targetRevision,
       phase: .status.operationState.phase,
       operationRevision: .status.operationState.syncResult.revision,
       approvedRevisionApplied:
         (.status.operationState.phase == "Succeeded" and
          .status.operationState.syncResult.revision == $sha)}'

kubectl --context "$KUBE_CONTEXT" -n pr-safe-17 \
  get configmap preview-message -o yaml
```

approvedRevisionApplied phải true và data đúng nội dung reviewed. Nếu head mới xuất hiện trong lúc thao tác, Application có thể OutOfSync với desired mới; đó không phải lý do tự sync thêm. Ghi lại trạng thái và chờ approval mới.

## 8. Thử head đổi nhưng label còn để kiểm tra gate

Trên PR lab, sửa message trong ConfigMap và push commit mới nhưng giữ label preview-approved. Đây là thay đổi dữ liệu vô hại để chứng minh một approval cũ không tự bao phủ commit mới.

Sau controller reconcile:

| Thành phần | Trạng thái cần thấy |
| --- | --- |
| PR number và Application name | Giữ nguyên |
| Head SHA/targetRevision được generator yêu cầu | Đổi sang commit mới |
| Label preview-approved | Có thể vẫn còn |
| ConfigMap live | Giữ nội dung approved trước vì chưa có sync mới |
| Gate so với APPROVED_SHA cũ | Dừng vì desired SHA đã đổi |

Không auto-sync và không có controller điều phối sync khác là điều kiện của lab. Kiểm tra account/audit nếu workload tự đổi ngoài dự kiến.

Để triển khai commit mới, review lại nội dung và rendered manifest, tạo approval cho SHA mới rồi thực hiện lại gate/sync. Với automation thật, sự kiện head thay đổi nên làm approval cũ hết hiệu lực trong hệ thống phê duyệt, không chỉ thêm một lời nhắc ở comment.

Có thể thay title PR thành một chuỗi bất thường nhưng vô hại, chẳng hạn nhiều dấu câu hoặc xuống dòng, rồi preview lại. Project, repoURL, destination và Secret reference phải giữ nguyên vì template không dùng title ở những vị trí đó. Bài tập không cần thử đọc Secret hoặc gửi credential ra ngoài để chứng minh ranh giới.

## 9. Kiểm tra quyền bằng cả trường hợp được phép và bị từ chối

Dùng tài khoản đại diện cho từng vai trò, không dùng admin để kết luận mọi người đã bị giới hạn. Argo CD RBAC và Kubernetes RBAC là hai hệ thống quyền khác nhau.

Ví dụ kiểm tra Argo CD theo người đang đăng nhập:

```bash
argocd account can-i get applications pr-preview/pr-safe-17 \
  --argocd-context "$ARGO_CONTEXT"
argocd account can-i update projects pr-preview --argocd-context "$ARGO_CONTEXT"
argocd account can-i update applicationsets pr-preview/pr-safe-lab \
  --argocd-context "$ARGO_CONTEXT"
```

Với người xem PR, chỉ các quyền đã phân công được phép; không được sửa project hoặc set. Với người/bot release, kiểm tra quyền sync đúng Application và quyền revision override theo thiết kế. Đừng giả định thiếu một rule allow đã đủ nếu policy.default hoặc nhóm SSO khác vẫn cấp quyền rộng. [account can-i](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_account_can-i/).

Ma trận kiểm tra gợi ý:

| Danh tính/đường truy cập | Hành động | Kết quả cần theo thiết kế |
| --- | --- | --- |
| Tác giả PR | Sửa code/manifest trong PR | Được phép trong repo của họ |
| Tác giả PR | Sửa ApplicationSet/AppProject hoặc Secret Argo CD | Bị từ chối |
| Reviewer workflow | Gắn label tham gia preview | Chỉ khi đã được cấp quyền SCM |
| Bot release | Sync đúng SHA đã approved của app lab | Được phép theo quy trình |
| Người xem preview | Override local manifest, đổi destination | Bị từ chối |
| Credential deploy preview | Ghi ConfigMap trong namespace lab | Được phép nếu cần |
| Credential deploy preview | Đọc Secret quản trị hoặc ghi namespace khác | Bị từ chối |

Chỉ kiểm tra quyền deploy bằng danh tính Kubernetes thực sự được Argo CD sử dụng cho destination. Chạy kubectl auth can-i bằng context admin cá nhân không chứng minh controller ít quyền. Nếu dùng impersonation để kiểm tra, quản trị viên cần có quyền phù hợp và biết chính xác principal đang đánh giá.

### 9.1. Kiểm tra âm tính với manifest vô hại

Ở một lượt lab riêng hoặc branch thử nghiệm chưa được duyệt để sync, thay kind trong file preview thành một loại ngoài allowlist, dùng dữ liệu giả không nhạy cảm. Render và kiểm tra policy để xác nhận nó bị loại trước triển khai. Không dùng production Secret, credential thật hoặc payload đọc dữ liệu để kiểm tra.

Trong lab chính, AppProject chỉ cho ConfigMap. Thêm Pod, Secret, RoleBinding hay ApplicationSet không nên được chấp nhận như workload hợp lệ chỉ vì chúng nằm trong repository được phép. Nếu policy gate/render validator của tổ chức chưa bắt được, dừng trước sync để sửa lớp kiểm tra.

Với kiểm tra cần xác nhận enforcement Argo CD/Kubernetes, chỉ thực hiện ở môi trường lab với tài nguyên vô hại và tiêu chí thất bại rõ ràng. Không coi việc diff hiện một tài nguyên là bằng chứng nó đã được cho phép apply; xem condition/operation và xác nhận đối tượng không được tạo.

### 9.2. Kiểm tra số lượng và destination

Giới hạn đúng PR number trong lab giúp chỉ sinh một Application. Khi mở rộng nhiều PR, đặt ngân sách số Application, namespace và thời gian sống. Người đóng góp tạo nhiều PR không nên có thể làm cạn tài nguyên preview ngoài kế hoạch.

Kiểm tra cả metadata.namespace do manifest workload khai báo, destination của Application và quyền Kubernetes thực tế. Namespace riêng không tự tạo ranh giới mạng/compute cứng; kết quả cần được đánh giá theo lớp isolation triển khai. Không mở destination thành argocd hoặc mọi namespace chỉ để một manifest thử nghiệm sync được.

## 10. Mô hình tự động hóa mạnh hơn cho nhiều PR

Khi muốn auto-sync preview, không chỉ bật automated trong template hiện tại rồi giữ nguyên quy trình duyệt bằng label. Cần một đường quyết định tin cậy:

```text
PR head được đề nghị
        ↓
Kiểm tra code + rendered manifest + policy trong môi trường không giữ credential rộng
        ↓
Bản ghi approved: repo identity + PR number + head SHA + policy version
        ↓
Thành phần tin cậy xuất cấu hình/artifact được phép triển khai
        ↓
Argo CD sync vào sandbox với credential giới hạn
```

Bản ghi approved không do mã PR tùy ý ghi. Khi SHA thay đổi, component tin cậy không được tự coi bản ghi cũ là approval cho head mới. Cần thu hồi/đánh dấu stale hoặc chờ review lại theo chính sách.

Build artifact cũng cần gắn với nội dung đã kiểm tra, chẳng hạn digest được xác minh trong quy trình build. Một tag mutable mang tên PR không chứng minh image hiện tại tương ứng SHA approved. Không đưa token release vào job build mã fork không đáng tin cậy.

Nếu dùng Helm/Kustomize hoặc plugin, kiểm tra dependency/remote source và môi trường render. Renderer nhìn manifest từ PR là một ranh giới xử lý dữ liệu cần được quản lý; project ở tầng apply không phải sandbox cho mọi công cụ render.

Chọn mức tự động hóa theo khả năng isolation và kiểm chứng thực tế. Lab ConfigMap chỉ thiết lập nguyên tắc phân quyền/approval, chưa cung cấp một nền tảng chạy mã tùy ý từ mọi fork.

## 11. Sự cố thường gặp và bằng chứng cần thu

| Hiện tượng | Hướng điều tra |
| --- | --- |
| Application chọn project ngoài preview | Project bị template hóa, override template hoặc nguồn quản trị không được bảo vệ |
| Token API hợp lệ nhưng không clone được Git | Credential Git, URL, fork SHA accessibility và quyền repository |
| Head đổi, workload tự cập nhật | Auto-sync, RollingSync, bot hoặc người có quyền sync ngoài quy trình |
| Có label approved nhưng SHA chưa review | Workflow approval không gắn với commit hoặc chưa làm stale khi push |
| Project từ chối tài nguyên | Manifest PR vượt kind/destination, không nên mở quyền ngay để bỏ lỗi |
| TokenRef bị từ chối | Secret name/key, namespace và strict-mode label; không dump token |
| API request đi sai host | Endpoint/allowlist/network policy và quyền sửa ApplicationSet |
| Tài khoản viewer sửa được set/project | policy.default, nhóm SSO hoặc Kubernetes RBAC trực tiếp đang cấp quyền |

Bằng chứng hữu ích gồm ApplicationSet UID/generation, tên project, source URL không chứa credential, PR number, discovered SHA, approved SHA, operation revision, condition/error và thời điểm. Không đăng token, private key hay toàn bộ Secret lên PR/ticket.

Nếu nghi credential đã lộ, thu hồi/rotate ở hệ thống cấp danh tính và kiểm tra log/audit phù hợp; chỉ xóa Kubernetes Secret chưa hoàn tất thu hồi. Xác định credential API/Git/cluster nào thực sự bị ảnh hưởng để xử lý đúng phạm vi.

## 12. Dọn preview khi PR đóng hoặc hết hạn

PR đóng hoặc mất điều kiện label/selector có thể làm Application rời tập sinh. Việc Application bị xóa và workload được giữ hay xóa còn phụ thuộc policy/finalizer, không chỉ trạng thái PR.

Lab dùng preserveResourcesOnDeletion=true nên cần inventory tài nguyên còn lại. Giữ nguồn quản trị không tạo lại set, rồi xóa set bằng orphan nếu muốn kiểm soát từng đối tượng:

```bash
kubectl --context "$KUBE_CONTEXT" -n argocd \
  delete applicationset pr-safe-lab --cascade=orphan

kubectl --context "$KUBE_CONTEXT" -n argocd get application pr-safe-17 -o yaml
```

Nếu Application còn và mục đích là dọn ConfigMap lab, sau khi kiểm tra đúng đối tượng:

```bash
argocd app delete pr-safe-17 --cascade=true --argocd-context "$ARGO_CONTEXT"
```

Cascade yêu cầu xóa tài nguyên Application quản lý và có thể thêm finalizer, dù set trước đó dùng preserve=true. Nếu Application đã bị xóa khi PR rời tập nhưng ConfigMap còn, kiểm tra UID/chủ quản rồi xóa đúng ConfigMap lab trực tiếp; không tạo lại Application chỉ để dọn.

```bash
kubectl --context "$KUBE_CONTEXT" -n pr-safe-17 get configmap preview-message
```

Chỉ gỡ namespace/project và credential riêng của lab khi không còn phụ thuộc. Thu hồi token ở SCM nếu không còn dùng. Với platform preview thật, có owner và TTL cho workload/namespace còn lại, không để mã PR giữ tài nguyên vô thời hạn sau khi workflow kết thúc.

## 13. Tự kiểm tra hiểu biết

**1. Dữ liệu PR được trả qua API có token có trở thành dữ liệu tin cậy không?**

Không. Token xác thực đường API; title, branch và nội dung commit vẫn do các chủ thể khác nhau kiểm soát.

**2. Normalize branch rồi dùng làm project có giải quyết quyền không?**

Không. Normalize xử lý ký tự, không quyết định project đó được phép cho người đóng góp sử dụng.

**3. Pin targetRevision=head_sha có đồng nghĩa SHA được approved không?**

Không. Head mới là giá trị đang được PR đề nghị. Approval phải gắn với SHA đã review cụ thể.

**4. Vì sao không đặt API token trong namespace preview?**

Nếu mã PR được chạy bằng workload có khả năng dùng tài nguyên cùng namespace, token có thể nằm trong phạm vi nó tiếp cận. Credential quản trị phải tách khỏi workload không tin cậy.

**5. Không cho kind Secret có đủ bảo vệ Secret sẵn có khỏi một Pod được phép tạo không?**

Không. Cần đánh giá quyền tạo workload, mount resources, ServiceAccount, admission và isolation thực tế.

**6. Escape templatePatch bằng toJson có thay thế allowlist quyền không?**

Không. Escape bảo vệ cấu trúc dữ liệu; vẫn phải giới hạn trường và giá trị được quyền ảnh hưởng.

**7. Label approved còn sau push commit mới thì phải làm gì?**

Làm approval cũ stale theo workflow, giữ gate không triển khai SHA chưa duyệt và review lại commit mới trước khi cấp phép.

Một cơ chế preview an toàn cần để PR đề nghị nội dung, còn cấu hình quản trị và danh tính triển khai quyết định phạm vi được phép. Project cố định, credential tách biệt, sandbox phù hợp và approval gắn với revision cùng tạo nên ranh giới có thể kiểm chứng.