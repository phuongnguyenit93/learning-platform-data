# Sử dụng Git directory generator theo cấu trúc thư mục

Git directory generator biến quy ước thư mục thành danh sách Application. Khi mỗi thư mục triển khai đại diện cho một ứng dụng hoặc một môi trường, bạn có thể thêm ứng dụng bằng một thay đổi Git được review thay vì sao chép nhiều manifest Application gần giống nhau.

Cách làm này hiệu quả khi cấu trúc repository có ý nghĩa ổn định. Nếu glob quá rộng hoặc tên thư mục được dùng tùy tiện, một lần dọn repository cũng có thể làm thay đổi danh sách Application. Bài học tập trung vào việc chọn đúng thư mục, đọc đúng tham số `.path`, preview đầu ra và quan sát tác động khi thêm, sửa hoặc đổi đường dẫn.

## 1. Generator chọn thư mục, Application triển khai nội dung

Git directory generator thực hiện bước khám phá: đọc repository tại một revision, tìm các thư mục khớp cấu hình `directories`, tạo một bộ tham số cho mỗi thư mục được chọn và đưa chúng vào template ApplicationSet. Git file generator là cơ chế khác: nó đọc nội dung file dữ liệu để tạo tham số. [Git Generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Git/).

Ví dụ quy ước:

```text
applications/
  dev/
    catalog/
      configmap.yaml
    checkout/
      configmap.yaml
    examples/
      README.md
```

Với include `applications/dev/*` và exclude `applications/dev/examples`, đầu ra mong đợi là hai Application: một cho catalog, một cho checkout.

```mermaid
flowchart LR
    Git[Repository tại revision] --> Match[Chọn thư mục và loại trừ]
    Match --> Params[Tham số path của từng thư mục]
    Params --> Template[Template ApplicationSet]
    Template --> Apps[Application catalog và checkout]
    Apps --> Render[Application controller render và sync workload]
```

Cần phân biệt ba kết quả:

- **Được chọn:** một thư mục tạo ra tham số generator.
- **Được sinh:** template tạo ra đối tượng Application hợp lệ và controller quản lý được nó.
- **Được triển khai:** Application đã render source thành tài nguyên Kubernetes và thực hiện sync thành công.

Một thư mục chỉ chứa README vẫn có thể khớp pattern. Điều đó không chứng minh trong thư mục có manifest triển khai hợp lệ. Ngược lại, một thư mục có manifest tốt nhưng bị exclude thì không sinh Application từ generator này.

Directory generator cũng không tự hiểu `enabled: false` trong một file bất kỳ. Nếu muốn quyết định bằng trường dữ liệu như team, cluster hay enabled trong YAML/JSON, cân nhắc Git file generator hoặc thiết kế kết hợp phù hợp. Chọn directory generator khi đường dẫn đã đủ biểu diễn đơn vị cần sinh.

## 2. Đọc tham số đường dẫn bằng Go template

Trong bài này dùng:

```yaml
goTemplate: true
goTemplateOptions: ["missingkey=error"]
```

Khi bật Go template, `.path` là một object. Source path cần `{{ .path.path }}`, không dùng `{{ .path }}` như thể đó là chuỗi. `missingkey=error` giúp lộ lỗi khi tham chiếu khóa không tồn tại; nó không kiểm tra tính duy nhất hay nội dung manifest workload. [Go Template](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/GoTemplate/).

Với thư mục `applications/dev/checkout`, các tham số có ý nghĩa:

| Biểu thức | Giá trị ví dụ | Công dụng thường gặp |
| --- | --- | --- |
| `{{ .path.path }}` | `applications/dev/checkout` | `spec.source.path` |
| `{{ .path.basename }}` | `checkout` | Tên thư mục cuối cùng |
| `{{ .path.basenameNormalized }}` | `checkout` | Thành phần tên đã thay ký tự không hỗ trợ |
| `{{ index .path.segments 0 }}` | `applications` | Thành phần đường dẫn thứ nhất |
| `{{ index .path.segments 1 }}` | `dev` | Thành phần đường dẫn thứ hai |
| `{{ index .path.segments 2 }}` | `checkout` | Thành phần đường dẫn thứ ba |

Chỉ số bắt đầu từ không. Nếu đổi cấu trúc thành `platform/applications/dev/checkout`, ý nghĩa của các chỉ số cũng thay đổi. Một template dùng segment cố định cần đi cùng quy ước độ sâu và kiểm tra đầu ra.

`basenameNormalized` giúp chuyển tên như `order_api` thành dạng phù hợp hơn cho tên tài nguyên, nhưng không chứng minh tính duy nhất. Hai thư mục `order_api` và `order-api` có thể cho cùng kết quả chuẩn hóa. Hai thư mục ở hai môi trường cũng có thể cùng basename `checkout`.

Vì vậy, tên Application nên chứa các thành phần ổn định đủ phân biệt phạm vi, chẳng hạn `dirdemo-dev-checkout`. Với namespace và label value, cần kiểm tra giới hạn độ dài riêng; một tên Application chấp nhận được không có nghĩa toàn bộ chuỗi đó dùng được ở mọi loại metadata.

Có thể thêm các chuỗi dùng chung qua `generators.git.values`:

```yaml
generators:
  - git:
      repoURL: https://git.example.com/platform/gitops-training.git
      revision: main
      directories:
        - path: applications/dev/*
      values:
        environment: dev
        deliveryOwner: platform-delivery
```

Trong template, tham chiếu bằng `{{ .values.environment }}` và `{{ .values.deliveryOwner }}`. Đây là giá trị do cấu hình generator cung cấp, không phải nội dung tự đọc từ file trong từng thư mục. Nếu kết hợp nhiều Git generator sau này, `pathParamPrefix` giúp tránh trùng tên nhóm tham số đường dẫn; không cần dùng trong lab một generator này.

## 3. Chọn đúng độ sâu và hiểu exclude

### 3.1. Pattern được so với đường dẫn trong repository

Đường dẫn generator là đường dẫn tương đối trong Git, dùng dấu `/`, không phải đường dẫn filesystem trên máy chạy CLI. `H:\repo\applications\dev\*` không phải cấu hình phù hợp cho repository Git của lab.

Directory patterns dùng quy tắc `path.Match`; `*` khớp chuỗi ký tự không chứa `/`, còn `?` khớp một ký tự không chứa `/`. Pattern phải khớp toàn bộ đường dẫn. Đừng mặc định `**` có nghĩa duyệt đệ quy như một số shell hoặc công cụ glob khác. [Go path.Match](https://pkg.go.dev/path#Match).

Ví dụ với các thư mục bên dưới:

```text
applications/dev/catalog
applications/dev/checkout
applications/dev/checkout/assets
applications/prod/catalog
applications/shared/base
```

| Pattern | Kết quả liên quan |
| --- | --- |
| `applications/dev/*` | Chọn catalog và checkout ở đúng một cấp dưới dev |
| `applications/*/catalog` | Chọn catalog tại dev và prod nếu các đường dẫn đó tồn tại |
| `applications/*/*` | Chọn các thư mục ở đúng hai cấp dưới applications, gồm shared/base |
| `applications/dev/*/assets` | Chọn checkout/assets nếu tồn tại |

Pattern rộng không có khái niệm “đây chỉ là thư mục dùng chung”. Nếu `applications/shared/base` khớp include, nó có thể trở thành đơn vị sinh Application dù tác giả chỉ muốn dùng làm base.

### 3.2. Exclude thắng include, không phụ thuộc thứ tự

Cấu hình:

```yaml
directories:
  - path: applications/dev/*
  - path: applications/dev/examples
    exclude: true
```

Thư mục examples bị loại dù khớp include. Thêm một include chính xác cho examples ở cuối danh sách không làm nó được chọn lại. Một exclude khớp đã đủ loại thư mục; đây không phải luật “dòng cuối thắng”. Các thư mục bắt đầu bằng dấu chấm cũng được tự động loại theo hành vi directory generator. [Git Generator: Directories](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Git/#git-generator-directories).

Đừng dùng exclude một cấp rồi suy luận nó loại mọi đường dẫn con ở mọi độ sâu. Nếu thay include thành pattern sâu hơn, xem lại từng pattern exclude tương ứng. Lab chỉ chọn đúng một cấp dưới `applications/dev`, vì vậy exclude chính xác examples là đủ cho phạm vi đó.

Trong review, hãy ghi danh sách đường dẫn mong đợi, không chỉ nói “đã thêm exclude”. Một rule đúng cú pháp vẫn có thể chọn nhầm nhóm hoặc không chọn gì.

## 4. Quy ước repository cần được xem như giao diện

Một quy ước nhỏ cho lab:

| Thành phần | Quy ước |
| --- | --- |
| Thư mục triển khai | `applications/dev/<app-key>` |
| App key | Chữ thường, số, dấu gạch ngang; ngắn và ổn định |
| Nội dung | Manifest ConfigMap trực tiếp trong thư mục |
| Tên Application | `dirdemo-dev-<app-key>` |
| Namespace workload | Cùng chuỗi `dirdemo-dev-<app-key>` |
| Thư mục ví dụ | `applications/dev/examples`, luôn bị exclude |
| Cấu hình quản trị | Đặt ngoài cây thư mục được khám phá |

Việc thêm, đổi tên hoặc di chuyển thư mục vì thế là thay đổi API đầu vào của generator. Người review cần biết số Application trước/sau, tên và destination sinh ra, không chỉ diff nội dung file.

Git không gửi các thư mục chỉ tồn tại trong working tree lên controller. Cần file đã commit trong tree của revision mà generator đọc. Một thư mục mới tạo trên máy nhưng chưa có file được theo dõi sẽ không xuất hiện như đơn vị triển khai trong repository từ xa. Dùng `git ls-tree` để kiểm tra tree của commit thay vì chỉ nhìn trình quản lý file. [git-ls-tree](https://git-scm.com/docs/git-ls-tree).

Có hai revision cần phân biệt:

- `generators.git.revision`: revision dùng khám phá danh sách thư mục.
- `template.spec.source.targetRevision`: revision mỗi Application dùng render workload.

Chúng có thể cùng là `main`, nhưng không tự tạo một snapshot nguyên tử chung cho mọi lần reconcile. Nếu một branch tiến lên giữa các bước, thời điểm khám phá và thời điểm render workload có thể khác nhau. Khi cần tái lập chặt chẽ, có thể pin cả hai về commit đã duyệt rồi chủ động nâng revision theo quy trình; ghi lại revision thực tế thay vì suy luận từ tên branch.

## 5. Lab tạo Application từ hai thư mục

### 5.1. Điều kiện và phạm vi

Dùng cluster lab riêng có Argo CD, ApplicationSet controller và quyền quản trị phù hợp. Cần Git, `kubectl`, CLI `argocd` tương thích server và `jq` để xem JSON. Các lệnh shell bên dưới dùng Bash; PowerShell cần đổi cú pháp gán biến và nối dòng.

```bash
export KUBE_CONTEXT='training-lab'
export ARGO_CONTEXT='training-lab'
kubectl config get-contexts
argocd context
argocd version --argocd-context "$ARGO_CONTEXT"
```

Xác nhận hai context trỏ đúng management cluster và Argo CD installation. Destination `https://kubernetes.default.svc` là cluster nội bộ của installation. Không suy luận nó từ Kubernetes context hiện tại ở terminal.

Tạo repository lab có cấu trúc:

```text
bootstrap/
  dirdemo-project.yaml
  dirdemo-appset.yaml
applications/
  dev/
    catalog/
      configmap.yaml
    checkout/
      configmap.yaml
      assets/
        README.md
    examples/
      README.md
```

Nội dung README chỉ cần giải thích đây là tài liệu lab. `checkout/assets` là thư mục sâu hơn để kiểm tra pattern, không chứa manifest Kubernetes.

Thay mọi URL `git.example.com` bằng repository thật có thể đọc được từ Argo CD. Với repository private, quản trị viên chuẩn bị credential qua cơ chế quản lý Secret của môi trường. Không đặt token trong manifest ApplicationSet hoặc commit vào Git.

Chuẩn bị ba namespace dành riêng cho lab, bao gồm namespace cho ứng dụng sẽ thêm ở bước sau:

```bash
kubectl --context "$KUBE_CONTEXT" create namespace dirdemo-dev-catalog
kubectl --context "$KUBE_CONTEXT" create namespace dirdemo-dev-checkout
kubectl --context "$KUBE_CONTEXT" create namespace dirdemo-dev-notifications
```

Nếu tên đã tồn tại, dừng để kiểm tra namespace và quyền sở hữu. Tương tự, xác nhận set `dirdemo-dev` và các Application cùng tiền tố chưa thuộc một chủ quản khác; không dùng ghi đè làm cách bắt đầu lại lab.

### 5.2. Project giới hạn workload lab

File `bootstrap/dirdemo-project.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: dirdemo
  namespace: argocd
spec:
  description: Directory generator lab with ConfigMaps only
  sourceRepos:
    - https://git.example.com/platform/gitops-training.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: dirdemo-dev-catalog
    - server: https://kubernetes.default.svc
      namespace: dirdemo-dev-checkout
    - server: https://kubernetes.default.svc
      namespace: dirdemo-dev-notifications
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

Project không cấp quyền tạo namespace. Namespace được chuẩn bị ngoài Application và không có `CreateNamespace=true` trong template. Điều này làm rõ đâu là trách nhiệm bootstrap và đâu là workload đang được khám phá.

### 5.3. Hai thư mục workload

File `applications/dev/catalog/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: directory-demo
  labels:
    training.example.com/lab: directory-generator
    training.example.com/component: catalog
data:
  component: catalog
  message: catalog-v1
```

File `applications/dev/checkout/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: directory-demo
  labels:
    training.example.com/lab: directory-generator
    training.example.com/component: checkout
data:
  component: checkout
  message: checkout-v1
```

Hai ConfigMap cùng tên sẽ ở hai namespace riêng. Không khai báo namespace cố định trong manifest workload, để destination của Application biểu diễn môi trường đích.

### 5.4. ApplicationSet directory generator

File `bootstrap/dirdemo-appset.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: dirdemo-dev
  namespace: argocd
  labels:
    training.example.com/lab: directory-generator
spec:
  goTemplate: true
  goTemplateOptions: ["missingkey=error"]
  generators:
    - git:
        repoURL: https://git.example.com/platform/gitops-training.git
        revision: main
        requeueAfterSeconds: 180
        directories:
          - path: applications/dev/*
          - path: applications/dev/examples
            exclude: true
        values:
          environment: dev
          deliveryOwner: platform-delivery
  syncPolicy:
    preserveResourcesOnDeletion: true
  template:
    metadata:
      name: 'dirdemo-{{ .values.environment }}-{{ .path.basenameNormalized }}'
      labels:
        training.example.com/lab: directory-generator
        governance.example.com/environment: '{{ .values.environment }}'
        governance.example.com/delivery-owner: '{{ .values.deliveryOwner }}'
        governance.example.com/set-key: dirdemo-dev
      annotations:
        governance.example.com/source-directory: '{{ .path.path }}'
    spec:
      project: dirdemo
      source:
        repoURL: https://git.example.com/platform/gitops-training.git
        targetRevision: main
        path: '{{ .path.path }}'
        directory:
          recurse: false
      destination:
        server: https://kubernetes.default.svc
        namespace: 'dirdemo-{{ .values.environment }}-{{ .path.basenameNormalized }}'
      syncPolicy: {}
```

`source.directory.recurse: false` nói Application render manifest ở source directory theo chế độ plain directory, không quét đệ quy workload. Nó độc lập với pattern khám phá của generator. Khi dùng Helm hoặc Kustomize, cần cấu hình source phù hợp thay vì giữ cấu hình plain directory của lab. [Directory applications](https://argo-cd.readthedocs.io/en/stable/user-guide/directory/).

Application con không bật auto-sync. Set vẫn được phép sinh Application; triển khai ConfigMap là thao tác riêng. `preserveResourcesOnDeletion: true` được dùng cho tài nguyên mới của lab để không gắn deletion finalizer theo cơ chế của set; nó không phải chính sách giữ Application khi đầu ra generator thay đổi.

### 5.5. Đưa dữ liệu lên revision mà generator thực sự đọc

Commit các file, mở PR, review và merge vào `main` của repository lab trước khi preview cấu hình đang trỏ tới `main`. Việc tạo thư mục trên máy chưa thay đổi tree Git mà Argo CD nhìn thấy.

Từ checkout đã cập nhật đúng commit được merge, xem tree:

```bash
git ls-tree -r --name-only HEAD -- applications/dev
```

Cần thấy file của catalog, checkout và examples. Đây là kiểm tra dữ liệu đã commit ở checkout, chưa phải bằng chứng server Argo CD đã đọc đúng remote revision. Tiếp tục đối chiếu repository URL, branch và preview phía server.

Quản trị viên tạo project đã review:

```bash
kubectl --context "$KUBE_CONTEXT" apply -f bootstrap/dirdemo-project.yaml
```

### 5.6. Preview đường dẫn và Application trước khi tạo set

```bash
argocd appset generate bootstrap/dirdemo-appset.yaml \
  -o yaml --argocd-context "$ARGO_CONTEXT"
```

Lệnh này render template từ dữ liệu generator; không đọc danh sách thư mục chưa commit trong working tree của bạn. Đầu ra cần thỏa mãn:

| Application | Source path | Destination namespace |
| --- | --- | --- |
| `dirdemo-dev-catalog` | `applications/dev/catalog` | `dirdemo-dev-catalog` |
| `dirdemo-dev-checkout` | `applications/dev/checkout` | `dirdemo-dev-checkout` |

Không có Application cho examples hoặc checkout/assets. Cả hai dùng project `dirdemo`, cùng repository dự kiến và không có auto-sync. Kiểm tra annotation source-directory để thấy nguyên đường dẫn, thay vì suy luận từ tên Application.

Có thể xem thêm danh sách tài nguyên qua dry-run hiện hành:

```bash
if ! argocd appset create bootstrap/dirdemo-appset.yaml \
  --dry-run -o json --argocd-context "$ARGO_CONTEXT" > dirdemo-preview.json; then
  printf '%s\n' 'STOP: preview failed; do not apply'
  exit 1
fi

jq '.status.resources | map(.name) as $names |
    {total: ($names | length), names: $names,
     duplicates: ($names | group_by(.) | map(select(length > 1) | .[0]))}' \
  dirdemo-preview.json
```

Tổng phải bằng hai, tên phải đúng và duplicates phải rỗng. Nếu output của phiên bản đang dùng không có `status.resources`, kiểm tra tài liệu và output thực tế trước khi điều chỉnh bước xem JSON; không mặc định field thiếu thành kết quả hợp lệ. Tham khảo [argocd appset generate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/) và [argocd appset create](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_create/).

Lưu output tạm ngoài thư mục workload. Không apply bản YAML preview của Application như một bộ tài nguyên do con người quản lý song song; ApplicationSet sẽ là chủ quản của các Application được sinh.

### 5.7. Tạo set và quan sát trước khi sync workload

Chỉ khi preview đúng và tên chưa xung đột:

```bash
kubectl --context "$KUBE_CONTEXT" apply -f bootstrap/dirdemo-appset.yaml

kubectl --context "$KUBE_CONTEXT" -n argocd get applicationset dirdemo-dev -o yaml
kubectl --context "$KUBE_CONTEXT" -n argocd get applications \
  -l governance.example.com/set-key=dirdemo-dev \
  -o custom-columns='NAME:.metadata.name,PROJECT:.spec.project,PATH:.spec.source.path,DEST:.spec.destination.namespace'
```

Chờ controller reconcile và kiểm tra conditions nếu chưa có đủ hai Application. Không dùng một lần đọc ngay sau apply để kết luận generator sai.

Lab dùng apply để bootstrap manifest set đã lưu trong Git. Nếu môi trường dùng một Application quản trị triển khai ApplicationSet, sửa và sync qua chủ quản đó; không duy trì hai đường ghi độc lập. Generator theo dõi dữ liệu ở `applications/dev`, không tự đọc lại YAML `bootstrap/dirdemo-appset.yaml` để cập nhật chính cấu hình set đang chạy.

Xem một Application đã sinh:

```bash
kubectl --context "$KUBE_CONTEXT" -n argocd \
  get application dirdemo-dev-checkout -o json \
  | jq '{name: .metadata.name, uid: .metadata.uid,
         sourceDirectory: .metadata.annotations["governance.example.com/source-directory"],
         ownerReferences: .metadata.ownerReferences,
         project: .spec.project, source: .spec.source,
         destination: .spec.destination, syncPolicy: .spec.syncPolicy}'
```

Owner reference cần trỏ tới ApplicationSet `dirdemo-dev` với UID của set hiện tại. Source path là đường dẫn thật `applications/dev/checkout`; tên và namespace dùng dạng đã chuẩn hóa. Không thay source path bằng basenameNormalized, vì Git vẫn lưu đường dẫn gốc.

Lúc này Application có thể OutOfSync do ConfigMap chưa được tạo. Đây là kết quả dự kiến của lab sync thủ công, không phải lỗi khám phá thư mục.

### 5.8. Sync hai Application workload

```bash
argocd app get dirdemo-dev-catalog --refresh --argocd-context "$ARGO_CONTEXT"
argocd app get dirdemo-dev-checkout --refresh --argocd-context "$ARGO_CONTEXT"

argocd app sync dirdemo-dev-catalog --argocd-context "$ARGO_CONTEXT"
argocd app sync dirdemo-dev-checkout --argocd-context "$ARGO_CONTEXT"

argocd app wait dirdemo-dev-catalog --sync --timeout 120 \
  --argocd-context "$ARGO_CONTEXT"
argocd app wait dirdemo-dev-checkout --sync --timeout 120 \
  --argocd-context "$ARGO_CONTEXT"

kubectl --context "$KUBE_CONTEXT" -n dirdemo-dev-catalog \
  get configmap directory-demo -o yaml
kubectl --context "$KUBE_CONTEXT" -n dirdemo-dev-checkout \
  get configmap directory-demo -o yaml
```

Kết quả mong đợi là ConfigMap catalog chứa `catalog-v1`, ConfigMap checkout chứa `checkout-v1`, ở đúng hai namespace. Ghi revision sync của từng Application nếu cần tái lập kết quả.

## 6. Thêm ứng dụng bằng một thư mục mới

Tạo file `applications/dev/notifications/configmap.yaml` trong repository lab:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: directory-demo
  labels:
    training.example.com/lab: directory-generator
    training.example.com/component: notifications
data:
  component: notifications
  message: notifications-v1
```

Mở PR và mô tả tác động dự kiến: thêm đúng một Application `dirdemo-dev-notifications`; giữ nguyên tên, source và destination của hai Application hiện có. Namespace và project destination cho notifications đã được chuẩn bị trong lab, nên không cần mở rộng quyền ở bước này.

Nếu muốn preview trước merge, generator phải đọc được commit trên remote. Có thể tạo bản cấu hình preview riêng ở vị trí tạm ngoài thư mục triển khai, pin `generators.git.revision` và `template.spec.source.targetRevision` về SHA đã push của PR, rồi chạy `appset generate` trên bản đó. Không apply bản preview vào cluster. Preview với `revision: main` không thấy thư mục chỉ mới có trên branch PR.

Sau khi merge vào `main`, preview lại cấu hình chính. Phải có đúng ba Application với ba source path tương ứng. Không sửa template chỉ để thêm notifications vì nó đã tuân theo cùng quy ước thư mục.

Controller sẽ khám phá thay đổi theo chu kỳ. Nếu cần yêu cầu refresh trong lab:

```bash
kubectl --context "$KUBE_CONTEXT" -n argocd annotate applicationset dirdemo-dev \
  argocd.argoproj.io/application-set-refresh=true --overwrite

kubectl --context "$KUBE_CONTEXT" -n argocd get applications \
  -l governance.example.com/set-key=dirdemo-dev \
  -o custom-columns='NAME:.metadata.name,PATH:.spec.source.path,DEST:.spec.destination.namespace'
```

Annotation refresh của ApplicationSet được controller gỡ sau reconcile; nó khác refresh một Application workload. Với phiên bản hỗ trợ hành vi được mô tả, annotation này yêu cầu resolve Git reference trực tiếp, bỏ qua revision cache. [Git Generator: refresh annotation](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Git/#the-argocdargoprojioapplication-set-refresh-annotation).

Khi Application mới có đúng spec, xem và sync riêng nó:

```bash
argocd app get dirdemo-dev-notifications --refresh \
  --argocd-context "$ARGO_CONTEXT"
argocd app sync dirdemo-dev-notifications --argocd-context "$ARGO_CONTEXT"
argocd app wait dirdemo-dev-notifications --sync --timeout 120 \
  --argocd-context "$ARGO_CONTEXT"

kubectl --context "$KUBE_CONTEXT" -n dirdemo-dev-notifications \
  get configmap directory-demo -o yaml
```

Không cần sync lại tất cả Application chỉ vì có thêm một thư mục. Tuy nhiên, vẫn kiểm tra hai Application cũ không bị thay đổi ngoài ý định trong lần reconcile này.

## 7. Phân biệt sửa nội dung, đổi đường dẫn và xóa thư mục

| Thay đổi Git | Đầu ra generator dự kiến | Điều cần kiểm tra |
| --- | --- | --- |
| Sửa `checkout/configmap.yaml` | Vẫn một Application checkout với cùng source path | Diff và revision workload |
| Thêm `notifications/configmap.yaml` | Thêm Application notifications | Tên, namespace và quyền destination |
| Đổi checkout thành checkout-v2 | Tên theo basename có thể thay đổi | Application cũ/mới và vòng đời workload |
| Chuyển `applications/dev/checkout` sang ngoài pattern | Checkout không còn được chọn | Chính sách xóa Application và tài nguyên còn lại |
| Thêm exclude cho catalog | Catalog không còn trong đầu ra | Tác động tương đương loại bỏ khỏi tập mong muốn |
| Đổi tên thư mục cha nhưng giữ basename | Có thể giữ tên Application nhưng đổi source path | Spec, nguồn manifest mới và tài nguyên đang quản lý |

### 7.1. Sửa nội dung không cần sinh identity mới

Thử đổi `checkout-v1` thành `checkout-v2` trong data của ConfigMap, review và merge. Danh sách ba Application phải giữ nguyên. Source path cũng không đổi; Application checkout có thể OutOfSync sau refresh vì nội dung desired workload thay đổi.

Xem diff rồi sync checkout theo quy trình lab để đưa ConfigMap về giá trị mới. Generator không cần một tham số mới để thể hiện mọi thay đổi nội dung file. Việc đọc nội dung workload là trách nhiệm của Application, không phải directory generator.

### 7.2. Rename là thay đổi vòng đời nếu tên Application phụ thuộc đường dẫn

Chỉ làm bài tập preview trên branch riêng, không merge hoặc apply thay đổi rename của phần này: giả sử đổi thư mục checkout thành checkout-v2. Preview với commit branch đã push sẽ cho tên `dirdemo-dev-checkout-v2` và namespace mới theo template; tên cũ không còn trong tập sinh.

Đây không phải một thao tác đổi label. Tùy chính sách hiệu lực, ApplicationSet có thể tạo Application mới và xóa Application cũ. Namespace mới cũng chưa được project lab cho phép. Không mở rộng project hoặc cho sync chỉ để làm rename “chạy được”; trước hết cần thiết kế chuyển giao identity và workload.

`applicationsSync: create-update` có thể ngăn xóa Application do đầu ra generator thay đổi, nhưng cấu hình `--policy` của controller có thể được ưu tiên. Nó cũng không giải quyết tự động việc di chuyển workload hay xóa set. [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

Với policy giữ Application cũ, cần quản lý phần còn lại rõ ràng: đối tượng có thể vẫn tồn tại và tiếp tục theo source path đã không còn. Việc không xóa chưa chứng minh hệ thống đã chuyển đổi thành công.

### 7.3. Xóa hoặc exclude không chỉ là dọn repository

Application được sinh có owner reference về set. Nếu Application bị xóa và có deletion finalizer của Argo CD, workload liên quan có thể bị xóa theo. `preserveResourcesOnDeletion` tác động cơ chế thêm finalizer, không giữ mọi Application trong tập sinh và không thay thế kiểm tra trạng thái live. [Application Pruning & Resource Deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/).

Trong bài này không thực hiện thử xóa thư mục trên set đang quản lý workload. Hãy dùng preview để chỉ ra đối tượng biến mất khỏi tập mong muốn; thực hành dọn tường minh ở phần cuối. Với production, cần quyết định giữ, chuyển giao hay xóa workload trước khi merge thay đổi làm thu hẹp tập thư mục.

## 8. Mở rộng nhiều môi trường nhưng giữ định danh rõ ràng

Khi cấu trúc trở thành `applications/<environment>/<app-key>`, có thể chọn đúng hai cấp:

```yaml
directories:
  - path: applications/*/*
  - path: applications/*/examples
    exclude: true
  - path: applications/shared/*
    exclude: true
```

Đây là minh họa thiết kế, không thay trực tiếp vào set lab. Template lúc đó phải lấy môi trường từ đường dẫn hoặc dữ liệu tương ứng, thay vì giữ `values.environment: dev` cho mọi thư mục.

Ví dụ tên:

```yaml
metadata:
  name: 'dirdemo-{{ index .path.segments 1 }}-{{ .path.basenameNormalized }}'
```

Với `applications/prod/catalog`, tên dự kiến là `dirdemo-prod-catalog`. Source path vẫn dùng `.path.path`. Destination và project phải được thiết kế để prod không vô tình đi vào namespace dev hoặc dùng quyền của môi trường khác.

Một glob chọn nhiều môi trường không tự chọn nhiều cluster. Nếu destination server cố định, mọi Application vẫn nhắm cluster đó. Để triển khai theo tổ hợp app/cluster, cần thiết kế dữ liệu và generator phù hợp, không suy luận cluster từ việc có thư mục mang tên prod.

Nếu các môi trường có yêu cầu review, quyền và vòng đời khác nhau, tách ApplicationSet hoặc repository theo ranh giới quản trị có thể dễ kiểm soát hơn một glob chung quá rộng. Dù chọn cách nào, kiểm tra tên trùng sau normalize và kiểm tra cả workload destination; tên Application khác nhau vẫn có thể trỏ cùng tài nguyên đích.

## 9. Chẩn đoán theo từng bước của luồng dữ liệu

### 9.1. Không sinh Application

Kiểm tra theo thứ tự:

1. URL và revision có đúng repository/commit mong đợi không.
2. Các file đã commit và có trên remote revision đó chưa.
3. Đường dẫn có đúng độ sâu, dấu `/`, phân biệt chữ hoa/thường và exclude không.
4. Credential có đọc được repository, và controller/repo-server có truy cập được Git không.
5. Template có lỗi trường thiếu, segment không tồn tại hoặc tên không hợp lệ không.
6. Conditions của set có ghi lỗi, và policy hiệu lực có cho phép tạo không.

```bash
kubectl --context "$KUBE_CONTEXT" -n argocd get applicationset dirdemo-dev -o json \
  | jq '{generation: .metadata.generation, conditions: .status.conditions}'
```

Không coi một tập preview rỗng là thành công nếu mong đợi hai hoặc ba Application. Nếu generator báo lỗi, cũng không suy luận nó đã tính ra tập rỗng hợp lệ; cần đọc lỗi và inventory live riêng.

### 9.2. Đã merge nhưng controller chưa thấy thư mục mới

Git generator thường poll theo mặc định khoảng ba phút, có thể được thay đổi qua cấu hình controller hoặc `requeueAfterSeconds`. Revision cache của repo-server cũng ảnh hưởng thời điểm thấy commit. Webhook có thể giảm độ trễ nhưng không thay thế việc xác minh revision; endpoint webhook ApplicationSet khác endpoint webhook của Argo CD API server. [Git Polling Interval](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Git/#git-polling-interval).

Đối chiếu remote revision, thử refresh đúng ApplicationSet rồi xem conditions và log liên quan theo runbook của môi trường. Đừng liên tục hạ polling interval để che lỗi credential, branch hoặc cache configuration.

### 9.3. Có Application nhưng render/sync lỗi

Tập trung vào source của Application đó:

| Triệu chứng | Hướng kiểm tra |
| --- | --- |
| Source path không tồn tại | Generator revision và workload targetRevision có khác nhau không |
| Không có manifest mong đợi | Thư mục chỉ có tài liệu, file chưa commit hoặc renderer cấu hình sai |
| Project từ chối destination | Namespace đã chuẩn bị nhưng chưa nằm trong destinations của project |
| Không được tạo tài nguyên | Resource allowlist và quyền Kubernetes của controller/credential |
| Helm/Kustomize render sai | Template đang ép `source.directory` của lab vào source dùng công cụ khác |
| Nhiều thư mục tạo cùng tên | Basename trùng hoặc normalize làm mất phân biệt |

Một source path hợp lệ chưa chứng minh render thành công, và render thành công chưa chứng minh sync đủ quyền. Giữ bằng chứng riêng cho từng tầng thay vì thay glob khi lỗi nằm ở project hoặc manifest.

### 9.4. Kiểm soát ai được thêm thư mục

Với directory generator, người có thể thêm đường dẫn khớp pattern có thể làm tăng số Application. Cần quyền review và giới hạn phạm vi source/destination phù hợp, đặc biệt nếu thay project bằng biểu thức template. Bài này giữ project cố định và không lấy project từ tên thư mục. [ApplicationSet Security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/).

Quy tắc thư mục là một hợp đồng kỹ thuật; kiểm tra CI hoặc review nên phát hiện basename trùng, app key không hợp lệ, thư mục ngoài phạm vi và tăng số lượng bất thường trước merge.

## 10. Dọn lab theo inventory

Trước khi dọn, ghi lại số Application thực tế: hai nếu chưa làm phần notifications, ba nếu đã hoàn tất phần thêm ứng dụng. Nếu manifest set được một Application quản trị bên ngoài theo dõi, gỡ nó khỏi nguồn quản trị hoặc phối hợp ngừng tái tạo trước khi xóa; xóa live trong khi Git vẫn yêu cầu tồn tại có thể khiến set được tạo lại.

Xóa set theo chế độ orphan để giữ Application con tạm thời và xem từng đối tượng:

```bash
kubectl --context "$KUBE_CONTEXT" -n argocd \
  delete applicationset dirdemo-dev --cascade=orphan

kubectl --context "$KUBE_CONTEXT" -n argocd get applications \
  -l governance.example.com/set-key=dirdemo-dev -o yaml
```

Chờ orphan hoàn tất, kiểm tra ownerReferences/finalizers và xác nhận chỉ còn các Application lab dự kiến. Khi chủ đích là xóa cả ConfigMap lab, yêu cầu cascade từng Application:

```bash
argocd app delete dirdemo-dev-catalog --cascade=true \
  --argocd-context "$ARGO_CONTEXT"
argocd app delete dirdemo-dev-checkout --cascade=true \
  --argocd-context "$ARGO_CONTEXT"
```

Nếu đã tạo notifications, xóa riêng nó sau khi xác nhận đúng đối tượng:

```bash
argocd app delete dirdemo-dev-notifications --cascade=true \
  --argocd-context "$ARGO_CONTEXT"
```

`--cascade=true` chủ động yêu cầu xóa cả tài nguyên Application quản lý; CLI có thể thêm finalizer để thực hiện yêu cầu, dù set ban đầu đã cấu hình bảo toàn workload. Không dùng tùy chọn này khi đang muốn giữ workload. [argocd app delete](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_delete/).

Kiểm tra ConfigMap `directory-demo` không còn ở từng namespace đã sử dụng. Namespace và project có thể để lại cho việc xem lại bằng chứng; chỉ gỡ khi chắc chắn không có tài nguyên hoặc Application khác phụ thuộc. Không xóa namespace như một cách bỏ qua đối tượng đang kẹt finalizer.

## 11. Tự kiểm tra hiểu biết

**1. Pattern `applications/dev/*` có tạo Application cho `applications/dev/checkout/assets` không?**

Không theo độ sâu của pattern này. Dấu `*` không đi qua `/`; assets là một cấp sâu hơn.

**2. Đặt include chính xác sau exclude có chọn lại thư mục không?**

Không. Exclude khớp có ưu tiên hơn include, không phụ thuộc thứ tự khai báo.

**3. Thư mục có README mà không có manifest có bị generator tự bỏ qua không?**

Không nên suy luận như vậy. Generator chọn theo đường dẫn; cần kiểm tra nội dung triển khai và output Application riêng.

**4. Vì sao source path dùng `.path.path`, còn tên dùng basename hoặc basenameNormalized?**

Source cần đúng đường dẫn Git đầy đủ. Tên chỉ cần thành phần định danh, thường kết hợp thêm môi trường; normalize giúp xử lý ký tự nhưng vẫn cần kiểm tra collision.

**5. Preview có thấy thư mục vừa tạo trên máy chưa push không?**

Không. Git generator đọc revision trong repository mà server truy cập được, không đọc working tree cục bộ của người chạy CLI.

**6. Sửa ConfigMap có cần đổi tên Application không?**

Không. Cùng source path và quy ước identity thì danh sách Application giữ nguyên; thay đổi nội dung được xử lý qua diff và sync workload.

**7. Vì sao rename thư mục phải review như một thay đổi vòng đời?**

Nếu tên Application hoặc destination phụ thuộc đường dẫn, rename có thể sinh đối tượng mới và làm đối tượng cũ biến mất khỏi tập mong muốn. Cần kiểm tra policy, owner reference, finalizer và tài nguyên đích.

Directory generator làm cho cấu trúc Git trở thành đầu vào vận hành. Chọn độ sâu rõ ràng, giữ app key ổn định, preview đúng remote revision và kiểm tra riêng bước sinh Application với bước sync workload sẽ giúp quy ước thư mục dễ mở rộng và dễ chẩn đoán.