# Phát hiện repository bằng SCM Provider generator

Khi mỗi dịch vụ có một repository, một danh sách Application viết tay dễ trở nên thiếu hoặc lỗi thời. SCM Provider generator cho phép ApplicationSet gọi API của hệ thống quản lý mã nguồn, tìm repository đáp ứng quy ước và sinh Application bằng một template chung.

Điểm cần làm rõ là repository được phát hiện chưa chắc đã được triển khai. Còn có bộ lọc, identity Application, credential Git, project, destination và thao tác sync. Bài học dùng GitHub để quan sát từng bước với hai repository lab chỉ chứa ConfigMap.

## 1. SCM discovery giải quyết bài toán nào?

SCM Provider generator phù hợp khi **danh sách repository** là dữ liệu đầu vào, chẳng hạn mỗi dịch vụ nằm trong một repository thuộc organization. Nếu đã biết một repository và muốn tìm các thư mục bên trong, Git directory generator thường phù hợp hơn. Nếu đơn vị vòng đời là pull request, cần xem Pull Request generator.

```mermaid
flowchart LR
    SCM[API của SCM provider] --> Inventory[Repository và branch ứng viên]
    Inventory --> Filter[Lọc tên, topic, branch và path]
    Filter --> Params[Tham số của từng kết quả]
    Params --> Set[Template ApplicationSet]
    Set --> App[Application được sinh]
    App --> Git[Repo-server đọc Git]
    Git --> Cluster[Render và sync workload]
```

Trong thiết kế này có hai đường truy cập tách biệt:

| Đường truy cập | Thành phần sử dụng | Mục đích |
| --- | --- | --- |
| API SCM | ApplicationSet controller | Khám phá repository, branch và metadata |
| Git clone/fetch | Thành phần repository của Argo CD | Đọc manifest tại revision của Application |

Token gọi API thành công không tự chứng minh clone Git thành công. Clone được cũng chưa chứng minh project hoặc quyền Kubernetes cho phép triển khai.

GitHub, GitLab, Gitea, Bitbucket và các provider khác có cấu hình riêng. Ví dụ GitHub quét organization; GitLab dùng group và có tùy chọn subgroup. Chọn đúng loại provider và kiểm tra các khả năng đang được phiên bản Argo CD của bạn hỗ trợ. [SCM Provider Generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-SCM-Provider/).

## 2. Hiểu phạm vi repository và branch

Với GitHub, cấu hình tối thiểu thường cần organization và cách xác thực API:

```yaml
github:
  organization: your-lab-org
  allBranches: false
  excludeArchivedRepos: true
  tokenRef:
    secretName: scm-discovery-token
    key: token
```

`allBranches: false` chỉ khám phá default branch của từng repository. Nó không có nghĩa tất cả repository đều dùng main. Nếu bật `allBranches: true`, một repository có thể tạo nhiều bộ tham số theo branch; cần xem lại cả filter lẫn identity Application.

Trong lab, yêu cầu default branch là main và thêm điều kiện `branchMatch: '^main$'`. Nếu ai đổi default branch sang develop, main vẫn tồn tại nhưng không tự được chọn khi chỉ khám phá default branch.

GitHub dùng **repository topics** cho label filtering. Topic `gitops-lab` trên repository khác label trên issue/pull request và khác Kubernetes label trên Application. [GitHub mode](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-SCM-Provider/#github).

Một số tham số dùng trong template:

| Biểu thức Go template | Ý nghĩa | Cách dùng trong bài |
| --- | --- | --- |
| `{{ .organization }}` | Tổ chức/chủ thể chứa repository | Annotation truy vết |
| `{{ .repository }}` | Tên repository | Thành phần identity |
| `{{ .url }}` | Clone URL theo protocol đã chọn | `source.repoURL` |
| `{{ .branch }}` | Branch đang được khám phá | Ghi lại nguồn khám phá |
| `{{ .sha }}` | Commit của branch được khám phá | Pin `source.targetRevision` |
| `{{ .labels }}` | Chuỗi labels/topics phân cách bằng dấu phẩy | Annotation mô tả |
| `{{ .branchNormalized }}` | Branch được chuẩn hóa ký tự | Có ích khi thiết kế nhiều branch |

Còn có repository ID và các dạng SHA rút gọn. Nên dùng SHA đầy đủ để pin source; không đưa SHA vào tên Application khi muốn giữ một đối tượng qua nhiều phiên bản. Nếu tên chứa commit, mỗi lần code đổi lại có thể trở thành một identity mới.

Bài này dùng `goTemplate: true` và `missingkey=error` để lộ lỗi tham chiếu khóa chưa có. Go template xử lý các trường chuỗi theo từng trường; nó không tự kiểm tra trùng tên hay destination. [Go Template](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/GoTemplate/).

## 3. Thiết kế filter: AND trong một mục, OR giữa các mục

Một filter dùng cho lab:

```yaml
filters:
  - repositoryMatch: '^scm-demo-(catalog|checkout)$'
    branchMatch: '^main$'
    labelMatch: '^gitops-lab$'
    pathsExist:
      - k8s/lab.yaml
    pathsDoNotExist:
      - .gitops/disabled
```

Cùng một mục filter yêu cầu tất cả điều kiện đạt. Khi khai báo nhiều mục filter, một mục đạt có thể đủ để đưa kết quả vào tập sinh. Không có filters thì bạn chưa giới hạn tập bằng các điều kiện này. [SCM filters](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-SCM-Provider/#filters).

Ví dụ sai với ý định “đúng tên và đúng topic”:

```yaml
filters:
  - repositoryMatch: '^scm-demo-'
  - labelMatch: '^gitops-lab$'
```

Đây là hai đường chọn riêng. Repository khớp tên hoặc repository khớp topic có thể lọt vào; muốn cả hai thì đặt cùng một mục.

Các trường match dùng regex, không phải glob chọn thư mục. Anchor `^` và `$` giúp giới hạn toàn bộ tên. `pathsExist`/`pathsDoNotExist` kiểm tra những đường dẫn cụ thể cần có hoặc không có; không suy luận `k8s/*.yaml` sẽ tự quét mọi file YAML.

File tồn tại chỉ là một điều kiện khám phá. Nó có thể chứa YAML lỗi, kind không được project cho phép hoặc tài nguyên trỏ sai namespace. Vì thế, preview Application vẫn phải đi cùng render/diff workload.

Topic hoặc marker file có thể hoạt động như nút tham gia/rời tập ứng dụng. Người có thể thêm topic, đổi branch hay thêm `.gitops/disabled` cũng đang thay đổi đầu vào vận hành, ngay cả khi YAML của ApplicationSet không đổi.

## 4. Xác thực theo từng đường truy cập

### 4.1. Credential API SCM

`tokenRef` tham chiếu một key trong Kubernetes Secret để controller gọi API. GitHub còn hỗ trợ GitHub App qua `appSecretName` theo định dạng được tài liệu chỉ định. Chọn cơ chế phù hợp với hệ thống cấp danh tính; lab dùng tokenRef để dễ theo dõi.

Với fine-grained GitHub token, API liệt kê repository cần Metadata read; API branch và kiểm tra nội dung/path liên quan Contents read. Phạm vi repository được cấp, chính sách organization và phê duyệt token cũng quyết định dữ liệu token nhìn thấy. Chỉ cấp quyền đọc cần thiết cho khám phá. [Organization repositories](https://docs.github.com/en/rest/repos/repos#list-organization-repositories), [Branches](https://docs.github.com/en/rest/branches/branches), [Repository contents](https://docs.github.com/en/rest/repos/contents#get-repository-content).

GitHub App cũng cần đúng installation, permission và danh sách repository được cấp. Một app được cài trong organization không nhất thiết đọc mọi repository ở đó.

### 4.2. Credential Git

`cloneProtocol: https` chọn kiểu clone URL được đưa vào `.url`. Nó không nhúng tokenRef vào URL, cũng không tự cấu hình credential clone cho Argo CD.

Với repository private, chuẩn bị repository credential hoặc credential template phù hợp với URL thực tế và project. Nếu dùng SSH thì cần key, known hosts và protocol nhất quán. Không đặt token vào repoURL hoặc annotation để nối hai đường truy cập. [Private Repositories](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/).

Có thể tổ chức cấp danh tính cho API và Git bằng cùng một hệ thống, nhưng vẫn phải cấu hình và xác minh cả hai. Cần biết token bị thu hồi sẽ ảnh hưởng discovery, clone hay cả hai.

### 4.3. Quyền điều khiển và phạm vi triển khai

Project cần cho phép source repository, destination và resource kind. Token SCM không cấp quyền Kubernetes. Đồng thời, quyền sửa ApplicationSet là quyền sửa cơ chế phân phối: người sửa có thể thay filter, template, endpoint hoặc Secret reference.

Giữ project cố định trong template lab. Không lấy project từ tên repository để tiện mở rộng trước khi thiết kế kiểm soát dữ liệu đầu vào. Quản trị viên phải kiểm soát cả manifest set lẫn nguồn dữ liệu generator. [ApplicationSet Security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/).

Một số installation tắt SCM generator, giới hạn custom API URL hoặc bật tokenRef strict mode. Với strict mode, Secret được tham chiếu phải có label `argocd.argoproj.io/secret-type: scm-creds`. Kiểm tra cấu hình hiệu lực trước khi chẩn đoán lỗi thành lỗi token. Allowlist API có phạm vi riêng, không thay thế quyền sửa manifest hoặc kiểm soát mạng. [SCM Providers secrets consideration](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Appset-Any-Namespace/#scm-providers-secrets-consideration).

## 5. Lab GitHub với hai repository được kiểm soát

### 5.1. Chuẩn bị organization và dữ liệu

Dùng organization lab thuộc phạm vi được phép quản trị. Cần Argo CD/ApplicationSet controller, CLI tương thích server, `kubectl` và `jq`. Những lệnh shell dưới đây dùng Bash; PowerShell cần đổi cú pháp gán biến, nối dòng và quote. Đây là hướng dẫn để thực hành, không phải các lệnh đã được thực thi trong môi trường của bạn.

```bash
export KUBE_CONTEXT='training-lab'
export ARGO_CONTEXT='training-lab'
kubectl config get-contexts
argocd context
argocd version --argocd-context "$ARGO_CONTEXT"
```

Xác nhận management cluster và installation đúng. Destination `https://kubernetes.default.svc` là cluster nội bộ của installation, không tự lấy theo Kubernetes context đang chọn trên terminal.

Thay `your-lab-org` bằng organization thật trong cả project và set. Alias `ghlab` trong tên Application là phạm vi SCM lab ổn định do bạn chọn.

Chuẩn bị ba repository:

| Repository | Default branch | `k8s/lab.yaml` | Topic `gitops-lab` | Marker `.gitops/disabled` | Kết quả ban đầu |
| --- | --- | --- | --- | --- | --- |
| scm-demo-catalog | main | Có | Có | Không | Được chọn |
| scm-demo-checkout | main | Có | Chưa có | Không | Chưa được chọn |
| scm-demo-docs | main | Không bắt buộc | Có thể có | Không | Không khớp tên filter |

Hai repository workload phải có commit thật trên main. Trong scm-demo-catalog, tạo file `k8s/lab.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: scm-discovery-demo
  labels:
    training.example.com/lab: scm-provider
    training.example.com/component: catalog
data:
  component: catalog
  message: discovered-from-github
```

Trong scm-demo-checkout, dùng cùng cấu trúc nhưng đổi component ở label và data thành checkout. Không khai báo namespace cố định; destination Application sẽ chọn namespace riêng.

Lưu project và ApplicationSet trong vùng quản trị riêng. SCM generator sẽ khám phá các repository dịch vụ, không tự đọc lại YAML quản trị để cập nhật chính manifest set đang chạy.

### 5.2. Chuẩn bị namespace và project

```bash
kubectl --context "$KUBE_CONTEXT" create namespace scm-lab-catalog
kubectl --context "$KUBE_CONTEXT" create namespace scm-lab-checkout
```

Nếu tên đã tồn tại, kiểm tra chủ quản và nội dung trước khi tiếp tục. Xác nhận tương tự với set/Application sẽ tạo; không dùng ghi đè để bắt đầu lại lab.

File `scm-lab-project.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: scm-lab
  namespace: argocd
spec:
  description: SCM discovery lab for two reviewed repositories
  sourceRepos:
    - https://github.com/your-lab-org/scm-demo-catalog.git
    - https://github.com/your-lab-org/scm-demo-checkout.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: scm-lab-catalog
    - server: https://kubernetes.default.svc
      namespace: scm-lab-checkout
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

Project chỉ cho phép hai repository đã review và hai namespace được chuẩn bị. Chưa cấp quyền tạo namespace, chưa cho phép tài nguyên cluster scope.

```bash
kubectl --context "$KUBE_CONTEXT" apply -f scm-lab-project.yaml
```

### 5.3. Chuẩn bị Secret khám phá

Ưu tiên cấp token bằng cơ chế quản lý bí mật của tổ chức. Trong lab cục bộ có thể tạo Secret từ một file bảo vệ bên ngoài Git:

```bash
kubectl --context "$KUBE_CONTEXT" -n argocd create secret generic scm-discovery-token \
  --from-file=token=/secure/runtime/scm-provider-token

kubectl --context "$KUBE_CONTEXT" -n argocd label secret scm-discovery-token \
  argocd.argoproj.io/secret-type=scm-creds

kubectl --context "$KUBE_CONTEXT" -n argocd get secret scm-discovery-token --show-labels
```

Đường dẫn file là ví dụ, phải thay bằng file thật chỉ chứa token, không BOM hoặc ký tự thừa, có quyền truy cập giới hạn. Không đặt giá trị token trên dòng lệnh, không in data Secret vào artifact review và không commit file token.

Secret ở cùng namespace argocd với set lab. Nếu đã tồn tại, kiểm tra chủ quản trước khi cập nhật bằng cơ chế được thống nhất. Nếu dùng repository private, hoàn tất cấu hình credential Git riêng trước khi sync Application workload.

### 5.4. Khai báo ApplicationSet có bộ lọc hẹp

File `scm-lab-appset.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: scm-discovery-lab
  namespace: argocd
  labels:
    training.example.com/lab: scm-provider
spec:
  goTemplate: true
  goTemplateOptions: ["missingkey=error"]
  generators:
    - scmProvider:
        cloneProtocol: https
        requeueAfterSeconds: 1800
        github:
          organization: your-lab-org
          allBranches: false
          excludeArchivedRepos: true
          tokenRef:
            secretName: scm-discovery-token
            key: token
        filters:
          - repositoryMatch: '^scm-demo-(catalog|checkout)$'
            branchMatch: '^main$'
            labelMatch: '^gitops-lab$'
            pathsExist:
              - k8s/lab.yaml
            pathsDoNotExist:
              - .gitops/disabled
  syncPolicy:
    preserveResourcesOnDeletion: true
  template:
    metadata:
      name: '{{ printf "scm-ghlab-%s" .repository | normalize }}'
      labels:
        training.example.com/lab: scm-provider
        governance.example.com/set-key: scm-discovery-lab
        governance.example.com/delivery-owner: platform-delivery
      annotations:
        governance.example.com/source-organization: '{{ .organization }}'
        governance.example.com/source-repository: '{{ .repository }}'
        governance.example.com/discovered-branch: '{{ .branch }}'
        governance.example.com/discovered-sha: '{{ .sha }}'
        governance.example.com/repository-topics: '{{ .labels }}'
    spec:
      project: scm-lab
      source:
        repoURL: '{{ .url }}'
        targetRevision: '{{ .sha }}'
        path: k8s
        directory:
          recurse: false
          include: lab.yaml
      destination:
        server: https://kubernetes.default.svc
        namespace: '{{ printf "scm-lab-%s" (trimPrefix "scm-demo-" .repository) }}'
      syncPolicy: {}
```

Alias `ghlab` được ghi cố định ở công thức tên để phân biệt phạm vi SCM của lab. Nếu cần truyền thêm giá trị dùng chung qua `scmProvider.values`, hãy tham chiếu bằng `.values.<key>` trong template và kiểm tra đầu ra tương ứng.

Tên Application dự kiến là `scm-ghlab-scm-demo-catalog`; namespace workload là `scm-lab-catalog`. Tên Application giữ ổn định qua commit; SHA được dùng làm source revision và annotation truy vết.

`directory.include: lab.yaml` chỉ render file lab đã chọn trong thư mục k8s của mỗi repository. Đây là cấu hình renderer workload, khác các path filter của SCM discovery. Đối với Helm/Kustomize cần thiết kế source phù hợp, không giữ cấu hình plain directory rồi mong nó tự chọn công cụ. [Directory applications](https://argo-cd.readthedocs.io/en/stable/user-guide/directory/).

Application con chưa bật auto-sync. Controller vẫn có thể sinh/cập nhật Application, nhưng chưa tự triển khai ConfigMap. `preserveResourcesOnDeletion: true` tác động việc thêm deletion finalizer cho Application được sinh; nó không giữ mọi Application khỏi bị xóa khi tập kết quả thay đổi.

### 5.5. Preview trước khi tạo set

Chạy với manifest đã thay organization thật, Secret đã được cấp và provider được phép sử dụng:

```bash
argocd appset generate scm-lab-appset.yaml -o yaml \
  --argocd-context "$ARGO_CONTEXT"
```

Ban đầu chỉ có một Application với các thuộc tính:

| Thuộc tính | Giá trị mong đợi |
| --- | --- |
| Name | `scm-ghlab-scm-demo-catalog` |
| Source repository | HTTPS clone URL của scm-demo-catalog trong organization lab |
| Source revision | SHA đầy đủ, không rỗng |
| Source path | k8s |
| Project | scm-lab |
| Destination namespace | scm-lab-catalog |
| Auto-sync | Chưa bật |

Không có checkout vì thiếu topic, không có docs vì không khớp tên. Xem toàn bộ output để phát hiện Application hoặc destination ngoài dự kiến. Preview gọi dữ liệu provider nên không phải thao tác render hoàn toàn offline.

Có thể xem danh sách tên qua dry-run hiện hành:

```bash
if ! argocd appset create scm-lab-appset.yaml --dry-run -o json \
  --argocd-context "$ARGO_CONTEXT" > scm-preview.json; then
  printf '%s\n' 'STOP: SCM preview failed; do not create the set'
  exit 1
fi

jq '.status.resources | map(.name) as $names |
    {total: ($names | length), names: $names,
     duplicates: ($names | group_by(.) | map(select(length > 1) | .[0]))}' \
  scm-preview.json
```

Số lượng phải bằng một và duplicates rỗng. Nếu output thiếu field, JSON lỗi hoặc API trả lỗi, dừng để kiểm tra; không biến lỗi preview thành danh sách rỗng rồi coi là hợp lệ. Lệnh dry-run không lưu ApplicationSet. Tham khảo [appset generate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/) và [appset create](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_create/).

Metadata SCM có thể thay đổi giữa hai lần preview: ai đó thêm topic hoặc push commit mới. Ghi thời điểm, danh sách kết quả và SHA được phát hiện; xem lại nếu đầu vào thay đổi trước lúc triển khai.

### 5.6. Tạo set và kiểm tra Application trước khi sync

Sau review và xác nhận inventory tên chưa xung đột:

```bash
kubectl --context "$KUBE_CONTEXT" apply -f scm-lab-appset.yaml

kubectl --context "$KUBE_CONTEXT" -n argocd get applicationset scm-discovery-lab -o yaml
kubectl --context "$KUBE_CONTEXT" -n argocd get applications \
  -l governance.example.com/set-key=scm-discovery-lab \
  -o custom-columns='NAME:.metadata.name,REPO:.spec.source.repoURL,REVISION:.spec.source.targetRevision,DEST:.spec.destination.namespace'
```

Chờ reconcile và kiểm tra conditions nếu Application chưa xuất hiện. Không áp dụng lại output preview dưới dạng Application do con người quản lý song song; set sẽ quản lý Application được sinh.

Lab dùng apply để bootstrap set đã review. Nếu set thuộc một Application quản trị trong hệ thống GitOps, cập nhật qua chủ quản đó thay vì duy trì thêm đường ghi trực tiếp.

Xem Application catalog:

```bash
kubectl --context "$KUBE_CONTEXT" -n argocd \
  get application scm-ghlab-scm-demo-catalog -o json \
  | jq '{name: .metadata.name, uid: .metadata.uid,
         owners: .metadata.ownerReferences,
         discoveredSHA: .metadata.annotations["governance.example.com/discovered-sha"],
         project: .spec.project, source: .spec.source,
         destination: .spec.destination, syncPolicy: .spec.syncPolicy}'
```

Owner reference phải trỏ về set hiện tại, source URL đúng HTTPS repository lab, targetRevision đúng SHA đã được phát hiện và destination đúng namespace. Dừng nếu có giá trị ngoài phạm vi; không sync để “xem có chạy không”.

### 5.7. Sync riêng workload catalog

```bash
argocd app get scm-ghlab-scm-demo-catalog --refresh \
  --argocd-context "$ARGO_CONTEXT"
argocd app diff scm-ghlab-scm-demo-catalog --argocd-context "$ARGO_CONTEXT"
```

Diff dự kiến chỉ tạo ConfigMap scm-discovery-demo ở scm-lab-catalog. Nếu renderer, repo credential hoặc project báo lỗi, sửa đúng tầng đó trước.

```bash
argocd app sync scm-ghlab-scm-demo-catalog --argocd-context "$ARGO_CONTEXT"
argocd app wait scm-ghlab-scm-demo-catalog --sync --timeout 120 \
  --argocd-context "$ARGO_CONTEXT"

kubectl --context "$KUBE_CONTEXT" -n scm-lab-catalog \
  get configmap scm-discovery-demo -o yaml

argocd app get scm-ghlab-scm-demo-catalog -o json \
  --argocd-context "$ARGO_CONTEXT" \
  | jq '{desiredRevision: .spec.source.targetRevision,
         comparedRevision: .status.sync.revision,
         syncStatus: .status.sync.status,
         operation: .status.operationState.phase}'
```

Xác nhận ConfigMap đúng component catalog và revision sync khớp SHA desired. Discovery thành công, Application được tạo và workload được triển khai là ba bằng chứng riêng.

## 6. Thêm repository vào tập bằng topic

Giữ nguyên filter và template. Trên repository scm-demo-checkout của organization lab, thêm topic `gitops-lab` qua cơ chế quản trị GitHub được phép. Không thêm topic cho repository ngoài danh sách lab.

Chạy lại preview. Tập kết quả phải tăng từ một lên hai:

| Application | Source repository | Namespace |
| --- | --- | --- |
| scm-ghlab-scm-demo-catalog | scm-demo-catalog | scm-lab-catalog |
| scm-ghlab-scm-demo-checkout | scm-demo-checkout | scm-lab-checkout |

Đây là minh họa một thay đổi metadata SCM làm đổi tập mong muốn mà không sửa YAML ApplicationSet. Cần quy định ai được gắn topic tham gia triển khai và ghi lại thay đổi trong hồ sơ vận hành.

Controller sử dụng chu kỳ kiểm tra được cấu hình. Trong lab đặt `requeueAfterSeconds: 1800`, tương ứng 30 phút; đó cũng là mặc định trong mã nguồn phiên bản stable được đối chiếu. Không nhầm với khoảng mặc định ba phút của Git generator. [SCM provider polling implementation](https://github.com/argoproj/argo-cd/blob/stable/applicationset/generators/scm_provider.go).

Có thể yêu cầu reconcile sớm trong lab bằng refresh annotation:

```bash
kubectl --context "$KUBE_CONTEXT" -n argocd annotate applicationset scm-discovery-lab \
  argocd.argoproj.io/application-set-refresh=true --overwrite

kubectl --context "$KUBE_CONTEXT" -n argocd get applications \
  -l governance.example.com/set-key=scm-discovery-lab
```

Chờ controller xử lý; annotation không bảo đảm vượt được API rate limit hoặc credential lỗi. Sau khi Application checkout xuất hiện đúng spec, xem diff và sync riêng nó:

```bash
argocd app get scm-ghlab-scm-demo-checkout --refresh \
  --argocd-context "$ARGO_CONTEXT"
argocd app diff scm-ghlab-scm-demo-checkout --argocd-context "$ARGO_CONTEXT"
argocd app sync scm-ghlab-scm-demo-checkout --argocd-context "$ARGO_CONTEXT"
argocd app wait scm-ghlab-scm-demo-checkout --sync --timeout 120 \
  --argocd-context "$ARGO_CONTEXT"

kubectl --context "$KUBE_CONTEXT" -n scm-lab-checkout \
  get configmap scm-discovery-demo -o yaml
```

Kết quả có hai ConfigMap ở hai namespace và đúng component. Không cần sync hàng loạt mọi ứng dụng trong installation để hoàn tất thay đổi này.

## 7. Commit mới cập nhật revision mà giữ Application

Ghi UID hiện tại của Application catalog:

```bash
CATALOG_UID_BEFORE=$(kubectl --context "$KUBE_CONTEXT" -n argocd \
  get application scm-ghlab-scm-demo-catalog -o jsonpath='{.metadata.uid}')
```

Thay data.message của ConfigMap trong catalog, review và merge vào main. Sau reconcile SCM, source targetRevision và annotation discovered-sha phải đổi về commit mới; tên Application và namespace vẫn giữ nguyên.

```bash
CATALOG_UID_AFTER=$(kubectl --context "$KUBE_CONTEXT" -n argocd \
  get application scm-ghlab-scm-demo-catalog -o jsonpath='{.metadata.uid}')
test -n "$CATALOG_UID_BEFORE" && test "$CATALOG_UID_BEFORE" = "$CATALOG_UID_AFTER"
```

Phép kiểm tra phải thành công. Nếu UID đổi, tìm thao tác delete/recreate hoặc thay identity ngoài ý định; không coi việc cuối cùng vẫn có cùng tên là đủ.

Do chưa bật auto-sync, ConfigMap live vẫn có thể giữ message cũ cho tới khi Application được sync. Xem diff rồi sync catalog để hoàn tất phiên bản mới. Dùng `.sha` giúp revision desired được ghi cụ thể; không có nghĩa mọi commit đều đã được triển khai. Nếu branch tiến nhiều lần giữa các lần poll, controller có thể thấy trạng thái mới nhất thay vì tạo một operation cho từng commit trung gian.

## 8. Mở rộng branch cần thiết kế identity và destination lại

Chỉ preview trên bản cấu hình thử nghiệm, không thay trực tiếp set đang chạy: bật `allBranches: true` rồi giới hạn branch bằng regex phù hợp, ví dụ main và các branch release được tổ chức quy định.

Nếu tên chỉ phụ thuộc repository, nhiều branch sẽ tranh cùng tên Application. Một dạng minh họa là kết hợp alias provider, repository và branchNormalized. Tuy nhiên, chuẩn hóa có thể làm hai branch khác nhau cùng kết quả; tên dài còn có giới hạn. Phải kiểm tra collision trên toàn tập đầu ra và với Application đã tồn tại.

Destination cũng phải phân biệt. Hai Application khác tên nhưng cùng triển khai ConfigMap cùng tên vào cùng namespace vẫn có thể tranh một tài nguyên. Không dùng tên khác nhau để suy luận workload đã được cô lập.

Mở toàn branch làm tăng số Application, yêu cầu API, số path check và phạm vi mã được đưa vào cluster. Branch chứa thử nghiệm không nên tự nhận quyền của môi trường production. Nếu mục tiêu là preview theo PR mở/đóng, thiết kế bằng Pull Request generator có thể phù hợp hơn vòng đời branch chung.

## 9. Repository không còn khớp có thể làm Application rời tập

Các thay đổi sau đều có thể thu hẹp đầu ra:

| Thay đổi | Tác động cần đánh giá |
| --- | --- |
| Gỡ topic gitops-lab | Repository không đạt labelMatch |
| Thêm marker .gitops/disabled | Không đạt pathsDoNotExist |
| Xóa hoặc chuyển k8s/lab.yaml | Không đạt pathsExist |
| Đổi default branch | Không còn khớp branchMatch trong lab |
| Archive repository | Bị loại khi excludeArchivedRepos được bật |
| Credential mất quyền nhìn repository | Tập nhìn thấy có thể thay đổi hoặc generator báo lỗi |

Không thực hiện thử gỡ topic/marker trên các Application đang giữ workload chỉ để quan sát xóa. Có thể preview trên môi trường riêng và so sánh danh sách trước/sau. Với vận hành thật, quyết định giữ, chuyển giao hoặc xóa workload phải được duyệt trước khi thu hẹp tập.

`applicationsSync: create-update` có thể ngăn ApplicationSet xóa Application do thay đổi đầu ra. Cấu hình `--policy` của controller có thể được ưu tiên nếu override chưa được cho phép; kiểm tra policy hiệu lực trước khi dựa vào field tại set. Chính sách này không khóa việc xóa set hoặc giải quyết handoff ownership. [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

Application được sinh có owner reference về set. Deletion finalizer trên Application có thể kéo theo xóa workload khi Application bị xóa. `preserveResourcesOnDeletion` không đồng nghĩa giữ Application hoặc khôi phục dữ liệu đã xóa; phải xem metadata live và inventory. [Application Pruning & Resource Deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/).

Credential rotation cũng là thay đổi vận hành: kiểm tra tập repository nhìn thấy trước/sau, kiểm tra path API bằng danh tính mới và credential clone riêng. Không thay token rồi chỉ xác nhận Secret có tên đúng.

## 10. Chẩn đoán theo từng tầng

### 10.1. Không thấy repository mong đợi

Kiểm tra lần lượt:

1. Organization/group và endpoint provider có đúng không.
2. Danh tính SCM có quyền nhìn đúng repository không; app installation hoặc token có được cấp repository đó chưa.
3. Repository có commit và default branch phù hợp không.
4. Tất cả điều kiện trong filter có đạt tại branch được khám phá không.
5. Topic được kiểm tra có phải repository topic không.
6. Provider có bị tắt, API URL bị chặn hoặc Secret reference bị strict mode từ chối không.

```bash
kubectl --context "$KUBE_CONTEXT" -n argocd get applicationset scm-discovery-lab -o json \
  | jq '{generation: .metadata.generation, conditions: .status.conditions}'
```

Dùng công cụ API được tổ chức chuẩn hóa để kiểm tra bằng **cùng danh tính** với controller. Tài khoản cá nhân trên trình duyệt có thể thấy repository mà token controller không thấy. Không đưa token hoặc toàn bộ HTTP Authorization header vào ticket/log.

GitHub có thể trả 404 cho tài nguyên tồn tại nhưng danh tính không được truy cập. Vì vậy, 404 chưa đủ kết luận path/repository không tồn tại; cần đối chiếu quyền cùng URL, ref và danh tính. [Troubleshooting GitHub REST API](https://docs.github.com/en/rest/using-the-rest-api/troubleshooting-the-rest-api#404-not-found-for-an-existing-resource).

### 10.2. Có lỗi API hoặc rate limit

Nhiều repository, nhiều branch và nhiều path filter làm tăng yêu cầu API. Khi có 403/429, kiểm tra thông báo provider, response headers về rate limit và thời gian reset theo runbook. Không liên tục refresh hoặc giảm polling để xử lý lỗi rate limit. [GitHub rate limit status](https://docs.github.com/en/rest/rate-limit/rate-limit).

Với GitHub Enterprise hoặc SCM tự quản, phân biệt hostname API, hostname clone, proxy và CA của từng đường. API reachable không tự chứng minh repo-server đi được mạng Git. Sửa trust/proxy ở đúng thành phần thay vì tắt xác minh TLS như bước xử lý mặc định.

Lỗi generator và tập rỗng hợp lệ là hai trạng thái khác nhau. Nếu preview thất bại, không bỏ qua exit code rồi xem file output rỗng như quyết định xóa toàn bộ ứng dụng.

### 10.3. Có Application nhưng workload chưa đúng

| Hiện tượng | Tầng cần kiểm tra |
| --- | --- |
| Repository đã được phát hiện nhưng clone thất bại | Credential Git, URL/protocol, CA và mạng repo-server |
| Project từ chối source hoặc destination | sourceRepos, destinations và project thực tế của Application |
| Revision không truy cập được | SHA được khám phá, quyền Git và trạng thái repository |
| Render thiếu/lỗi manifest | Path k8s, include lab.yaml và renderer phù hợp |
| Application OutOfSync nhưng ConfigMap chưa đổi | Template đang sync thủ công; xem diff trước sync |
| Hai repository tạo trùng tên | Công thức tên và collision sau normalize |
| Tên Application khác nhưng tài nguyên tranh nhau | Group/kind/namespace/name tại destination |

Các bước đọc trạng thái nên chỉ in thông tin cần thiết: tên, source URL không chứa credential, revision, destination, conditions và operation error. Không yêu cầu dump toàn namespace Secret để chẩn đoán discovery.

## 11. Dọn lab tường minh

Ghi inventory hiện tại trước khi dọn: có một Application nếu chưa thêm topic checkout, hoặc hai nếu đã hoàn tất phần đó. Nếu ApplicationSet được một Application quản trị quản lý, phối hợp gỡ khỏi nguồn quản trị trước để tránh tái tạo.

Xóa set bằng orphan để giữ Application con tạm thời:

```bash
kubectl --context "$KUBE_CONTEXT" -n argocd \
  delete applicationset scm-discovery-lab --cascade=orphan

kubectl --context "$KUBE_CONTEXT" -n argocd get applications \
  -l governance.example.com/set-key=scm-discovery-lab -o yaml
```

Chờ orphan hoàn tất và xem ownerReferences/finalizers. Khi chủ đích là xóa cả ConfigMap lab, yêu cầu cascade từng Application đã xác nhận:

```bash
argocd app delete scm-ghlab-scm-demo-catalog --cascade=true \
  --argocd-context "$ARGO_CONTEXT"
```

Nếu checkout đã được sinh, xóa riêng nó:

```bash
argocd app delete scm-ghlab-scm-demo-checkout --cascade=true \
  --argocd-context "$ARGO_CONTEXT"
```

`--cascade=true` là yêu cầu xóa tài nguyên Application quản lý, kể cả khi set trước đó đã cấu hình bảo toàn workload. CLI có thể thêm deletion finalizer để thực hiện yêu cầu; không dùng tùy chọn này nếu muốn giữ workload. [argocd app delete](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_delete/).

Kiểm tra ConfigMap scm-discovery-demo không còn ở các namespace đã dùng. Chỉ gỡ project, namespace và credential riêng của lab sau khi xác nhận không có phụ thuộc khác. Thu hồi token/API app installation không còn cần qua chủ quản danh tính; xóa Secret lab không tự thu hồi token ở SCM. Không cần xóa repository để hoàn tất dọn tài nguyên Kubernetes.

## 12. Tự kiểm tra hiểu biết

**1. SCM Provider generator và Git directory generator khác nhau ở dữ liệu đầu vào nào?**

SCM Provider khám phá danh sách repository qua API nhà cung cấp. Git directory generator khám phá thư mục bên trong repository đã xác định.

**2. Hai mục filter riêng có bắt buộc cùng đạt không?**

Không. Các điều kiện trong một mục là AND; nhiều mục có thể tạo các đường OR. Muốn tên và topic cùng đạt thì đặt cùng mục.

**3. allBranches false có nghĩa luôn đọc main không?**

Không. Nó đọc default branch. Lab yêu cầu default branch main và có branchMatch riêng.

**4. Token API đọc được repository có chứng minh Application clone được Git không?**

Không. Cần kiểm tra credential Git của Argo CD và URL/protocol được sinh.

**5. Vì sao không dùng SHA trong tên Application?**

SHA thay đổi theo commit. Đưa nó vào identity có thể tạo Application mới thay vì cập nhật revision của đối tượng ổn định.

**6. Gỡ topic gitops-lab chỉ là sửa metadata vô hại phải không?**

Không. Nó có thể làm repository rời tập sinh, ảnh hưởng vòng đời Application và workload theo policy/finalizer hiệu lực.

**7. Vì sao parent/set có trạng thái tốt vẫn chưa đủ xác nhận workload?**

Cần kiểm tra Application được sinh, revision mong muốn, operation sync và tài nguyên ở destination. Discovery, render và sync là những bước cần bằng chứng riêng.

Một quy trình SCM discovery rõ ràng cần giới hạn tập repository, kiểm soát ai được thay dữ liệu đầu vào, giữ identity ổn định và quan sát cả đường API lẫn đường Git. Khi mở rộng số dịch vụ, hãy kiểm tra đầu ra sinh ra và phạm vi triển khai trước khi mở thêm filter hoặc tự động sync.