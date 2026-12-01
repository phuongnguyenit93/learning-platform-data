# Chọn ứng dụng, image và ánh xạ tham số Helm hoặc Kustomize

Tự động tìm thấy một image mới chưa đủ để cập nhật đúng ứng dụng. Công cụ cần chọn đúng Application, theo dõi đúng repository image và ghi đúng tham số mà Helm hoặc Kustomize thực sự dùng. Một lỗi ở bất kỳ liên kết nào có thể khiến không có thay đổi, sửa nhầm container hoặc làm nhiều môi trường cùng nhận một phiên bản ngoài ý muốn.

Trong module **DEVOPS_ARGO_CD**, Git giữ desired state còn Argo CD đối soát với Kubernetes. Argo CD Image Updater là controller bổ sung để phát hiện phiên bản image phù hợp và ghi thông tin cập nhật theo cấu hình. Argo CD vẫn chịu trách nhiệm render, diff, sync và quan sát tài nguyên; phát hiện image mới không tự chứng minh workload đã triển khai thành công.

Bài học dùng cấu hình `ImageUpdater` CRD theo tài liệu stable hiện hành, hai lab riêng cho Helm và Kustomize, cùng phần đối chiếu annotation cũ. URL, registry, image, tag, tên context và file minh họa phải được thay bằng dữ liệu lab thật. Không đưa secret vào YAML công khai hoặc dùng ví dụ để mở rộng phạm vi tự động cập nhật sang production.

## 1. Nhìn toàn bộ chuỗi chọn và ghi image

```mermaid
flowchart LR
    A[Application trong namespace được quản lý] --> B[Rule tên và label]
    B --> C[Image alias và repository cần theo dõi]
    C --> D[Candidate phù hợp policy]
    D --> E[Ánh xạ Helm hoặc Kustomize]
    E --> F[Write-back đúng repo, branch và file]
    F --> G[Argo CD render và diff]
    G --> H[Sync rồi kiểm tra workload]
```

Đừng gộp các tên khác nhau trong chuỗi thành một “tên image” duy nhất:

| Thành phần | Ví dụ | Dùng để làm gì |
|---|---|---|
| Application name | `storefront-dev` | Chọn đối tượng Argo CD được quản lý |
| Application label | `environment: dev` | Giới hạn tập Application |
| Image alias | `web` | Nhận diện cấu hình một image trong updater |
| Registry/repository | `registry.example.com/training/web` | Nơi tra phiên bản artifact |
| Container name | `frontend` | Field của workload Kubernetes |
| Helm key | `frontend.image.tag` | Input mà chart đọc khi render |
| Kustomize image name | `registry.example.com/training/api` | Khóa image để transformer thay thế |
| Write-back target | `helmvalues:/helm-lab/values.yaml` | File lưu thay đổi khi dùng Git |

Alias `web` không tự khớp container tên web, không tự tìm Helm key web.image và không phải tên Deployment. Quan hệ đó phải được thiết kế và kiểm tra bằng manifest render.

Bản đồ tốt có thể đọc từ hai hướng: từ image mới tìm tới field sẽ đổi, và từ một container trong manifest tìm ngược tới input mà updater được phép sửa. Khi không xác định được cả hai, chưa nên bật vòng cập nhật tự động.

## 2. Xác nhận phiên bản, CRD và namespace trước khi viết cấu hình

Không trộn schema của Image Updater với phiên bản Argo CD. Có cài Argo CD không đồng nghĩa cluster đã có controller/CRD Image Updater. Mẫu bài dùng `apiVersion: argocd-image-updater.argoproj.io/v1alpha1` và `kind: ImageUpdater`; kiểm tra bản cài trước khi áp dụng.

Các lệnh đọc ở cluster quản lý lab, với context minh họa `management`:

```bash
kubectl --context management get crd imageupdaters.argocd-image-updater.argoproj.io
kubectl --context management explain imageupdater.spec.applicationRefs --recursive
kubectl --context management -n argocd get deployment argocd-image-updater \
  -o jsonpath='{.spec.template.spec.containers[*].image}'
kubectl --context management -n argocd get applications
```

Thay tên Deployment nếu bản cài dùng tên khác. Nếu CRD chưa có hoặc không có field trong ví dụ, xác định phiên bản/controller tương ứng trước; không bỏ field hoặc chuyển sang annotation ngẫu nhiên chỉ để YAML được nhận.

Trong mô hình CRD này, Application được chọn trong cùng namespace với ImageUpdater CR. Controller còn cần watch scope và RBAC phù hợp. Lab đặt cả Application và CR ở `argocd`, còn workload nằm ở namespace khác. Xem [Installation và namespace scope](https://argocd-image-updater.readthedocs.io/en/stable/install/installation/).

Namespace của Application là nơi lưu đối tượng điều khiển Argo CD; `spec.destination.namespace` là nơi chạy workload. Đặt label selector trên Pod ở namespace đích không làm Application được chọn nếu metadata của Application không có label đó.

## 3. Chọn Application bằng tên và label có chủ đích

Bắt đầu bằng tên chính xác, sau đó thêm label để thể hiện opt-in và môi trường. Ví dụ metadata của Application Helm:

```yaml
metadata:
  name: storefront-dev
  namespace: argocd
  labels:
    environment: dev
    team: commerce
    tutorial.example.com/image-updates: enabled
```

Rule lựa chọn tương ứng:

```yaml
applicationRefs:
  - namePattern: storefront-dev
    labelSelectors:
      matchLabels:
        environment: dev
        team: commerce
        tutorial.example.com/image-updates: enabled
    images:
      - alias: web
        imageName: registry.example.com/training/web:~1.4
```

`namePattern` dùng glob; không coi nó là regular expression. Khi có label selector, Application còn phải thỏa các điều kiện label của rule. Với rule chồng lấn trong cùng CR, bản hiện hành chọn rule cụ thể hơn; không xem các danh sách image của mọi rule là tự động được cộng lại. Xem [Application selection](https://argocd-image-updater.readthedocs.io/en/stable/configuration/applications/).

Trong lab, giữ đúng một rule cho mỗi Application và không để nhiều ImageUpdater CR cùng sở hữu một Application. Lựa chọn này tránh phải phụ thuộc vào tie-break giữa các rule hoặc để các controller luân phiên ghi cấu hình khác nhau.

Chỉ mở rộng `storefront-dev` thành pattern như `storefront-*` khi mọi Application có cùng hợp đồng values và được phép nhận policy đó. Các app có chart version khác nhau, môi trường khác nhau hoặc dùng chung file values cần được kiểm kê trước. Tên giống nhau không tự chứng minh cấu trúc tham số giống nhau.

Nếu Application do ApplicationSet sinh ra, đặt các label opt-in trong template ApplicationSet và kiểm tra Application con đã nhận chúng. Một lần sửa trực tiếp metadata của Application con có thể bị nguồn quản lý của nó đối soát lại.

## 4. Chọn repository image, alias và phạm vi phiên bản

Mỗi entry image cần alias riêng trong application reference và định danh repository cần theo dõi. Lab dùng alias ngắn chỉ gồm chữ/số để dễ đối chiếu. Alias không thay đổi khi tag mới được chọn.

```yaml
images:
  - alias: web
    imageName: registry.example.com/training/web:~1.4
    commonUpdateSettings:
      updateStrategy: semver
  - alias: metrics
    imageName: registry.example.com/training/metrics:~2.1
    commonUpdateSettings:
      updateStrategy: semver
```

Với semver, `~1.4` là ràng buộc nhánh 1.4 trong ví dụ, không phải tag literal tên `~1.4` phải có trong registry. Tách rõ constraint lựa chọn với tag đang render như `1.4.0`. Một policy semver không phù hợp cho tag chỉ chứa Git SHA; cần strategy/filter phù hợp với quy ước build. Xem [Update strategies](https://argocd-image-updater.readthedocs.io/en/stable/basics/update-strategies/).

Image Updater đối chiếu image đang được Application báo cáo và phân biệt repository đầy đủ, kể cả registry. Mặc định không cập nhật một image không xuất hiện trong trạng thái liên quan; `forceUpdate` là tùy chọn cho trường hợp có lý do rõ, không phải cách sửa mọi lỗi mapping. Xem [Updating container images](https://argocd-image-updater.readthedocs.io/en/stable/basics/update/).

Đọc image mà Application đang biết:

```bash
kubectl --context management -n argocd get application storefront-dev \
  -o jsonpath='{.status.summary.images}'
```

Nếu chart dùng registry mirror hoặc Kustomize đổi repository, đối chiếu reference render thực với `imageName`. Không coi `web`, `docker.io/example/web` và `registry.example.com/training/web` là đương nhiên cùng một artifact.

Registry credential để updater liệt kê tag/metadata khác quyền kubelet pull image tại namespace workload, và cũng khác credential ghi Git. Chuẩn bị ba luồng quyền theo phạm vi cần thiết. Không xử lý lỗi registry auth bằng cách cấp Git writer thêm quyền quản trị cluster.

## 5. Ánh xạ Helm từ cách chart ghép image

Đọc template trước, rồi mới chọn key. Nếu chart có:

```yaml
image: {{ printf "%s:%s" .Values.frontend.image.repository .Values.frontend.image.tag | quote }}
```

Thì ánh xạ cho image frontend là:

```yaml
manifestTargets:
  helm:
    name: frontend.image.repository
    tag: frontend.image.tag
```

`name` là tên field cấu hình updater, còn giá trị `frontend.image.repository` mới là đường dẫn key chart. Nó không buộc chart dùng key tên `name`. Việc đoán mặc định `image.name` hoặc `image.tag` có thể tạo một key tồn tại trong values nhưng không được template đọc.

Nếu chart đọc nguyên reference từ một field, dùng dạng ánh xạ khác:

```yaml
manifestTargets:
  helm:
    spec: frontend.image.fullReference
```

Template tương ứng phải đọc `.Values.frontend.image.fullReference`. `spec` nhận nguyên image reference và có ưu tiên thay cho mapping name/tag. Chọn một dạng theo hợp đồng chart; không đặt cả ba rồi kỳ vọng chart tự hiểu. Xem [HelmTarget trong API ImageUpdater](https://github.com/argoproj-labs/argocd-image-updater/blob/master/api/v1alpha1/imageupdater_types.go).

Chart có thể dùng list, ví dụ full reference ở `extraContainers[1].image`. Mapping theo index cần đúng thứ tự list hiện tại; nếu người sửa chart chèn item trước đó, phải kiểm tra lại container đích. Với chart do mình quản lý, key ổn định theo vai trò thường dễ bảo trì hơn phụ thuộc vào vị trí list.

Đặc biệt, chart ghép `repository + ':' + tag` và chart ghép `repository + '@' + digest` là hai hợp đồng khác nhau. Không ánh xạ một digest vào bất kỳ field tên tag nào rồi giả định output hợp lệ. Khi chuyển policy sang digest, kiểm tra định dạng reference cuối và khả năng của chart/bản updater đang dùng.

## 6. Lab Helm có hai image và key tách biệt

Chuẩn bị một repo GitOps lab, branch `image-mapping-lab`, trong đó:

```text
helm-lab/
├── Chart.yaml
├── values.yaml
└── templates/deployment.yaml
```

`helm-lab/Chart.yaml`:

```yaml
apiVersion: v2
name: image-mapping
version: 0.1.0
type: application
```

`helm-lab/values.yaml`:

```yaml
replicaCount: 1
frontend:
  image:
    repository: registry.example.com/training/web
    tag: "1.4.0"
metrics:
  image:
    repository: registry.example.com/training/metrics
    tag: "2.1.0"
```

`helm-lab/templates/deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: storefront
spec:
  replicas: {{ .Values.replicaCount }}
  selector:
    matchLabels:
      app: storefront
  template:
    metadata:
      labels:
        app: storefront
    spec:
      containers:
        - name: frontend
          image: {{ printf "%s:%s" .Values.frontend.image.repository .Values.frontend.image.tag | quote }}
        - name: metrics
          image: {{ printf "%s:%s" .Values.metrics.image.repository .Values.metrics.image.tag | quote }}
```

Đây là manifest tối giản để tập trung vào mapping. Dùng hai image lab thật có tiến trình phù hợp; bổ sung probes, resource/security policy nếu chạy workload. Không mặc định image metrics bất kỳ đều có thể dùng như sidecar này.

Application `storefront-application.yaml` được quản lý từ nguồn khai báo phù hợp:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: storefront-dev
  namespace: argocd
  labels:
    environment: dev
    team: commerce
    tutorial.example.com/image-updates: enabled
spec:
  project: image-mapping-lab
  source:
    repoURL: https://git.example.com/platform/image-mapping-config.git
    targetRevision: image-mapping-lab
    path: helm-lab
  destination:
    server: https://kubernetes.default.svc
    namespace: image-mapping-lab
```

Project `image-mapping-lab` phải tồn tại, chỉ cho phép repo/đích/resource lab; namespace đích, repo read credential và quyền image pull cũng cần được chuẩn bị. Application không khai báo automated sync để người học xem diff rồi sync có chủ đích.

Trước khi bật updater, render local baseline và thay riêng một key để chứng minh mapping:

```bash
helm template storefront-dev ./helm-lab --namespace image-mapping-lab
helm template storefront-dev ./helm-lab --namespace image-mapping-lab \
  --set-string frontend.image.tag=1.4.1
```

Ở output thứ hai, container frontend phải đổi sang 1.4.1 và container metrics vẫn 2.1.0. Lệnh này chỉ thử quan hệ chart/input, không lưu thay đổi và không chứng minh candidate đã có trong registry.

## 7. Khai báo ImageUpdater cho Helm và chọn file ghi về Git

Mẫu `helm-updater.yaml`:

```yaml
apiVersion: argocd-image-updater.argoproj.io/v1alpha1
kind: ImageUpdater
metadata:
  name: storefront-dev-images
  namespace: argocd
spec:
  commonUpdateSettings:
    updateStrategy: semver
    forceUpdate: false
  writeBackConfig:
    method: git:secret:image-update-git
    gitConfig:
      branch: image-mapping-lab
      writeBackTarget: helmvalues:/helm-lab/values.yaml
  applicationRefs:
    - namePattern: storefront-dev
      labelSelectors:
        matchLabels:
          environment: dev
          team: commerce
          tutorial.example.com/image-updates: enabled
      images:
        - alias: web
          imageName: registry.example.com/training/web:~1.4
          manifestTargets:
            helm:
              name: frontend.image.repository
              tag: frontend.image.tag
        - alias: metrics
          imageName: registry.example.com/training/metrics:~2.1
          manifestTargets:
            helm:
              name: metrics.image.repository
              tag: metrics.image.tag
```

Secret `image-update-git` là credential ghi Git đã được chuẩn bị trong namespace `argocd` và được ServiceAccount updater đọc theo policy. Mẫu không chứa nội dung credential. Registry private cần cơ chế registry credential riêng được cấu hình trong bản cài.

Bản đồ của lab:

| Alias | Repository theo dõi | Key repository | Key tag | File viết |
|---|---|---|---|---|
| `web` | `registry.example.com/training/web` | `frontend.image.repository` | `frontend.image.tag` | `helm-lab/values.yaml` |
| `metrics` | `registry.example.com/training/metrics` | `metrics.image.repository` | `metrics.image.tag` | `helm-lab/values.yaml` |

Đường dẫn write-back bắt đầu bằng `/` được hiểu từ root repo theo cơ chế updater, không phải filesystem root của Pod. `helmvalues:` chọn ghi values file cụ thể; mapping Helm vẫn cần chỉ rõ key bên trong. Tham khảo [ImageUpdater Git write-back examples](https://argocd-image-updater.readthedocs.io/en/stable/examples/).

Một candidate web mới chỉ được phép thay field repository/tag của frontend theo quyết định cập nhật; không làm metrics nhận tag web. Nếu cả hai image có candidate phù hợp, chúng có thể cùng được cập nhật theo policy của mỗi entry, nên kiểm tra diff từng image thay vì kỳ vọng mọi commit chỉ có một dòng.

Giữ file values này dành riêng cho phạm vi lab. Nếu nhiều môi trường cùng đọc một values file, ghi đúng key vẫn có thể làm nhiều Application nhận thay đổi. Phạm vi file dùng chung cần được đánh giá cùng phạm vi selector.

## 8. Lab Kustomize: khóa image và overlay đích

Thêm một Application độc lập `backend-dev` vào repo lab với cấu trúc:

```text
kustomize-lab/
├── base/
│   ├── deployment.yaml
│   └── kustomization.yaml
└── overlays/dev/
    └── kustomization.yaml
```

`kustomize-lab/base/deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: backend
spec:
  replicas: 1
  selector:
    matchLabels:
      app: backend
  template:
    metadata:
      labels:
        app: backend
    spec:
      containers:
        - name: api
          image: registry.example.com/training/api:3.2.0
```

`kustomize-lab/base/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - deployment.yaml
```

`kustomize-lab/overlays/dev/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base
images:
  - name: registry.example.com/training/api
    newTag: "3.2.0"
```

Kustomize `images` transformer thay đổi image reference theo tên khớp, có thể dùng newName/newTag hoặc digest tùy cấu hình. Field `name` ở đây là image name dùng để khớp, không phải container name `api` hoặc Deployment name `backend`. Xem [Kubernetes Kustomize image customization](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/#customizing).

Application `backend-application.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: backend-dev
  namespace: argocd
  labels:
    environment: dev
    team: commerce
    tutorial.example.com/image-updates: enabled
spec:
  project: image-mapping-lab
  source:
    repoURL: https://git.example.com/platform/image-mapping-config.git
    targetRevision: image-mapping-lab
    path: kustomize-lab/overlays/dev
  destination:
    server: https://kubernetes.default.svc
    namespace: image-mapping-lab
```

Render local từ root repo:

```bash
kubectl kustomize kustomize-lab/overlays/dev
```

Kỳ vọng image trong Deployment là `registry.example.com/training/api:3.2.0`. Dùng image lab thật và điều kiện vận hành phù hợp trước khi sync. Application không dùng `spec.source.kustomize.images` bổ sung trong baseline, để dễ nhìn một nguồn điều khiển image.

Chọn ghi vào overlay dev thay vì base dùng chung để giới hạn ảnh hưởng. Đổi image trong base có thể tác động mọi overlay kế thừa nó; ngay cả khi selector updater chỉ chọn backend-dev, file dùng chung vẫn có thể làm app khác nhận thay đổi khi render lần sau.

## 9. Ánh xạ Kustomize và trường hợp đổi registry

Mẫu `kustomize-updater.yaml` chỉ sở hữu backend-dev, không trùng với CR Helm:

```yaml
apiVersion: argocd-image-updater.argoproj.io/v1alpha1
kind: ImageUpdater
metadata:
  name: backend-dev-images
  namespace: argocd
spec:
  commonUpdateSettings:
    updateStrategy: semver
    forceUpdate: false
  writeBackConfig:
    method: git:secret:image-update-git
    gitConfig:
      branch: image-mapping-lab
      writeBackTarget: kustomization:/kustomize-lab/overlays/dev
  applicationRefs:
    - namePattern: backend-dev
      labelSelectors:
        matchLabels:
          environment: dev
          team: commerce
          tutorial.example.com/image-updates: enabled
      images:
        - alias: api
          imageName: registry.example.com/training/api:~3.2
          manifestTargets:
            kustomize:
              name: registry.example.com/training/api
```

`manifestTargets.kustomize.name` nhận khóa image cần thay. Write-back target `kustomization:` trỏ tới thư mục chứa kustomization, không trỏ trực tiếp tới file deployment.yaml hoặc tên container. Như vậy candidate 3.2.1 được ghi qua cấu hình image của overlay và kiểm tra ở manifest sau build.

Một biến thể độc lập là base dùng image `quay.io/example/api`, nhưng tổ chức muốn theo dõi bản mirror/fork ở `registry.example.com/training/api`. Khi đó bản đồ có hai tên khác nhau:

```yaml
images:
  - alias: api
    imageName: registry.example.com/training/api:~3.2
    manifestTargets:
      kustomize:
        name: quay.io/example/api
```

Kustomization của biến thể có thể biểu diễn rõ việc đổi repository:

```yaml
images:
  - name: quay.io/example/api
    newName: registry.example.com/training/api
    newTag: "3.2.0"
```

Ở đây `imageName` là repository cần tìm candidate, còn target name là tên gốc để transformer khớp. Không thay target bằng alias `api` chỉ vì trông ngắn hơn. Nếu mapping không khớp tên gốc, tạo thêm một entry images vẫn có thể không thay bất kỳ container mong muốn nào.

Biến thể đổi registry cần được render và đối chiếu trước. Nếu image mới chưa xuất hiện trong Application status, có thể cần `forceUpdate` trong một chuyển đổi đã thẩm định; không bật mặc định cho mọi app. Giữ baseline không force khi Application đã báo đúng image theo dõi. Tham khảo [Custom images with Kustomize](https://argocd-image-updater.readthedocs.io/en/stable/configuration/images/#custom-images-with-kustomize).

Đây là biến thể để hiểu quan hệ tên, không áp dụng đồng thời như một rule thứ hai vào backend-dev đang do CR lab quản lý. Khi chuyển hợp đồng image, sửa nguồn khai báo, kiểm tra ownership rồi chuyển cấu hình có chủ đích.

## 10. Phân biệt mapping tham số, file đích và ưu tiên render

Ba câu hỏi cần trả lời riêng:

1. Updater theo dõi artifact nào trong registry?
2. Input nào của công cụ render nhận reference mới?
3. Thay đổi input đó được lưu ở đâu và có được Application đọc không?

| Cấu hình | Vai trò | Không thay thế cho |
|---|---|---|
| `images[].imageName` | Chọn repository/constraint | Key Helm hoặc tên image gốc của transformer |
| `manifestTargets.helm` | Chọn key repository/tag/full reference | Đường dẫn values file |
| `manifestTargets.kustomize.name` | Chọn image name cần override | Đường dẫn overlay |
| `writeBackConfig.gitConfig.branch` | Chọn branch ghi Git | Branch mà Application chắc chắn đang theo dõi |
| `writeBackTarget` | Chọn loại/file/thư mục ghi | Kiểm chứng manifest cuối |

Git write-back mặc định có thể dùng file `.argocd-source-<appName>.yaml`; muốn sửa trực tiếp values hoặc Kustomization cần chọn target tương ứng. Phương thức `argocd` sửa tham số trên Application, khác với việc lưu commit Git, và thay đổi có thể bị nguồn khai báo Application ghi lại. Xem [Update methods](https://argocd-image-updater.readthedocs.io/en/stable/basics/update-methods/).

Trong lab, Application theo cùng branch `image-mapping-lab` mà updater ghi. Nếu Application pin một commit cũ, updater ghi branch mới không làm commit đó thay đổi. Nếu ghi vào branch đề xuất/PR, thay đổi chỉ tới branch được theo dõi sau quy trình merge tương ứng; không coi push bất kỳ là đã đổi desired state được Argo CD dùng.

Với Helm, một values file đúng vẫn có thể bị tham số ưu tiên cao hơn che. Argo CD áp dụng thứ tự `parameters > valuesObject > values > valueFiles > values.yaml` của chart; giữa nhiều values file, file sau có ưu tiên cao hơn. Xem [Helm values precedence](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#helm-value-precedence).

Ví dụ chart values đã lên frontend tag 1.4.1 nhưng Application còn parameter frontend.image.tag=1.4.0. Render có thể vẫn 1.4.0; không sửa bằng cách cho updater ghi thêm nhiều nơi. Chọn một nguồn quản lý image hiệu lực và dọn/xử lý override theo quy trình đã được giao.

Với Kustomize, cũng kiểm tra image overrides khai báo trên Application và các lớp overlay/patch liên quan. Argo CD có cấu hình `source.kustomize.images`; nguồn này phải nằm trong bản đồ điều khiển của bạn. Tham khảo [Argo CD Kustomize options](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/).

Nếu Application dùng chart từ Helm repository hoặc nhiều sources, không coi repoURL đầu tiên đương nhiên là Git repo/file cần ghi. Xác định source chart, source values, ref/path và khả năng của phiên bản updater; hai lab single-source Git ở bài không đại diện cho mọi cấu trúc multiple-sources.

## 11. Thực hành xác minh theo từng lớp trước khi mở rộng selector

Chuẩn bị trước:

- Controller/CRD đúng schema đang chạy trong cluster quản lý, theo dõi namespace argocd và có RBAC cần thiết.
- Repo/branch lab chứa cả hai bộ manifest; Project và namespace workload đã được cấp đúng phạm vi.
- Registry có image lab thật tại web 1.4.0, metrics 2.1.0 và api 3.2.0, cùng quyền đọc/pull phù hợp.
- Credential `image-update-git` trong argocd cho updater ghi branch lab; không dùng credential quản trị rộng chỉ để vượt lỗi quyền.
- Chưa có CR khác hoặc bot khác sở hữu cùng Application/field của lab.

### 11.1. Ghi lại baseline và tập Application sẽ chọn

Tạo Application từ nguồn khai báo được quản lý trong lab, thay URL/image bằng dữ liệu thật trước:

```bash
kubectl --context management apply -f storefront-application.yaml
kubectl --context management apply -f backend-application.yaml
argocd app get storefront-dev --refresh
argocd app diff storefront-dev
argocd app sync storefront-dev
argocd app get backend-dev --refresh
argocd app diff backend-dev
argocd app sync backend-dev
```

Đọc output manifest và image status sau baseline. Workload phải có điều kiện chạy phù hợp; nếu lỗi pull/runtime thì sửa nguyên nhân trước khi dựa vào status để thử updater.

```bash
kubectl --context management -n argocd get applications \
  -l 'environment=dev,team=commerce,tutorial.example.com/image-updates=enabled' \
  --show-labels
kubectl --context management -n argocd get application storefront-dev \
  -o jsonpath='{.status.summary.images}'
kubectl --context management -n argocd get application backend-dev \
  -o jsonpath='{.status.summary.images}'
```

Lệnh selector liệt kê ứng viên theo label; vẫn phải đối chiếu namePattern và namespace của mỗi CR. Ghi lại repo, branch, path, container và image baseline cho từng Application.

### 11.2. Kiểm tra schema rồi mới lưu CR

```bash
kubectl --context management apply --dry-run=server -f helm-updater.yaml
kubectl --context management apply --dry-run=server -f kustomize-updater.yaml
```

Server dry-run giúp kiểm tra schema/admission/quyền ở bước gửi resource; không chạy đầy đủ vòng chọn image, không chứng minh Helm key được template đọc và không xác nhận credential push thành công. Các phép render local ở trước vẫn cần thiết.

Khi tập đích và bản đồ đã đúng, bật riêng phạm vi lab:

```bash
kubectl --context management apply -f helm-updater.yaml
kubectl --context management apply -f kustomize-updater.yaml
kubectl --context management -n argocd get imageupdaters
kubectl --context management -n argocd get imageupdater storefront-dev-images -o yaml
kubectl --context management -n argocd get imageupdater backend-dev-images -o yaml
```

Đọc status/conditions và log theo bản cài. CR được API server lưu chưa phải bằng chứng hai Application đều được chọn hoặc cả ba image đều cập nhật.

### 11.3. Phát hành candidate có kiểm soát và đọc diff Git

Dùng CI/registry lab phát hành candidate web 1.4.1 và api 3.2.1; giữ metrics chưa có candidate mới để quan sát sự độc lập. Nếu đã có phiên bản cao hơn trong cùng constraint, updater có thể chọn phiên bản đó, nên ghi nhận tập tag thật trước khi đưa ra kỳ vọng.

Sau khi controller xử lý, fetch branch lab và đọc diff commit do updater tạo. Kỳ vọng:

| Đích | Thay đổi cần thấy | Phần cần giữ |
|---|---|---|
| Helm web | frontend.image.tag lên candidate được chọn | metrics tag, replica và field ngoài quyền image |
| Kustomize API | Override image trong overlay dev lên candidate | Base dùng chung và overlay khác |
| Application ngoài selector | Không do hai CR này xử lý | Desired image của ứng dụng đó |

Đọc manifest Argo CD sau refresh, không chỉ file Git:

```bash
argocd app get storefront-dev --refresh
argocd app manifests storefront-dev --source git
argocd app diff storefront-dev
argocd app get backend-dev --refresh
argocd app manifests backend-dev --source git
argocd app diff backend-dev
```

Vì baseline không bật automated sync, đọc và chấp nhận diff lab rồi mới sync. Sau sync, kiểm tra Deployment/Pod thực tại đúng cluster/namespace, gồm image spec, readiness và rollout. Update log hoặc commit Git không tự chứng minh mọi Pod đã chạy candidate.

### 11.4. Thử một lỗi mapping và chứng minh phát hiện được

Trên một nhánh/clone thử riêng, đổi nhầm mapping web sang key không được chart đọc, chẳng hạn frontend.image.version. Render cùng bộ input và xác nhận container frontend không đổi như mong đợi. Phép thử này giải thích vì sao chỉ kiểm tra YAML hợp lệ hoặc key đã được ghi là chưa đủ.

Không thử lỗi bằng cách để updater production ghi tùy ý. Với Kustomize, làm phép thử tên không khớp trên bản sao local và kiểm tra output build. Sau đó giữ nguồn khai báo lab ở mapping đúng; không thêm forceUpdate để che dấu lỗi key/tên.

## 12. Đối chiếu annotation cũ mà không trộn hai kiểu cấu hình

Tài liệu cũ thường cấu hình trên annotation Application. Bản CRD có cơ chế `useAnnotations` để đọc kiểu cũ khi được hỗ trợ; không tự coi annotation cũ luôn hoạt động mà không có CR lựa chọn. Xem [Migration Guide](https://argocd-image-updater.readthedocs.io/en/stable/configuration/migration/).

| Ý nghĩa | Annotation cũ sau prefix `argocd-image-updater.argoproj.io/` | Field CRD |
|---|---|---|
| Danh sách image | `image-list` | `applicationRefs[].images` |
| Key Helm repository | `<alias>.helm.image-name` | `manifestTargets.helm.name` |
| Key Helm tag | `<alias>.helm.image-tag` | `manifestTargets.helm.tag` |
| Key full reference | `<alias>.helm.image-spec` | `manifestTargets.helm.spec` |
| Tên image Kustomize | `<alias>.kustomize.image-name` | `manifestTargets.kustomize.name` |

Ví dụ annotation để đọc hiểu, không áp dụng song song với CR lab:

```yaml
metadata:
  annotations:
    argocd-image-updater.argoproj.io/image-list: web=registry.example.com/training/web:~1.4
    argocd-image-updater.argoproj.io/web.helm.image-name: frontend.image.repository
    argocd-image-updater.argoproj.io/web.helm.image-tag: frontend.image.tag
```

Khi chọn `useAnnotations: true`, các cấu hình images/manifestTargets, commonUpdateSettings và writeBackConfig trong CR không còn là nơi điều khiển các phần đó. Xác định đầy đủ cấu hình annotation và write-back đang hiệu lực; đừng khai báo hai mapping khác nhau rồi đoán cái nào thắng.

Một lần chuyển đổi cần chọn rõ owner/config mode, đối chiếu từng alias/key và xác minh render trước khi bật. Không để CR cũ, CR mới và ApplicationSet cùng ghi các giá trị image khác nhau.

## 13. Chẩn đoán theo điểm đứt trong chuỗi ánh xạ

| Triệu chứng | Kiểm tra ưu tiên | Hướng xử lý |
|---|---|---|
| CR được lưu nhưng không có Application đích | Namespace, namePattern, label trên Application, watch/RBAC | Thu hẹp lại đúng đối tượng trước |
| App đã chọn nhưng image bị bỏ qua | Repository đầy đủ và status.summary.images | Xác định image thật được render/báo cáo |
| Candidate không được tìm thấy | Tag/constraint/strategy và registry credential | Đối chiếu tập tag thực cùng policy |
| Ghi một key mới nhưng container vẫn cũ | Template có đọc key không | Sửa mapping theo hợp đồng chart |
| Values đổi nhưng render không đổi | Parameter/valuesObject/file override ưu tiên hơn | Chọn một nguồn image hiệu lực |
| Kustomization có thêm entry nhưng image không đổi | Target name so với image gốc | Sửa khóa transformer, build lại overlay |
| Đổi nhầm sidecar | Hai alias trỏ cùng key hoặc key bị đảo | Đối chiếu bảng alias-container-key |
| Dev update làm staging thay đổi | File/base values dùng chung | Đánh giá lại file đích và phạm vi tái sử dụng |
| Git có commit mới nhưng app vẫn cũ | Branch/ref Application, refresh và resolved revision | Kiểm tra app thực đang đọc commit nào |
| Image đổi qua lại sau mỗi chu kỳ | CR/bot/override cùng sở hữu một app hoặc field | Xác lập một owner, xử lý xung đột nguồn |
| Push bị từ chối | Credential, branch protection, competing writer | Sửa luồng write-back, không ép force push |
| Desired image đúng nhưng Pod chưa đúng | Sync/rollout/pull/runtime tại cluster đích | Chuyển sang xử lý vận hành workload |

Tách bằng chứng theo lớp: CR spec, tập Application chọn, image status, candidate policy, commit/parameter được ghi, manifest cuối và Pod thực. Một log “updated” chỉ chứng minh bước mà log đó mô tả, không thay toàn bộ chuỗi.

Đừng đổi đồng thời selector, strategy, credential và mapping chỉ để thấy image thay đổi. Bắt đầu với một Application và một image, chứng minh target đúng rồi mới thêm image tiếp theo hoặc mở rộng pattern. Với trường hợp không có candidate mới, vẫn phải chứng minh được mapping bằng render thử có kiểm soát.

Khi điều tra version/schema, dùng tài liệu đúng release cùng CRD đang cài. Các khả năng như status chi tiết, plugin, multiple-sources và chế độ ghi PR có thể khác giữa các bản; không suy diễn từ một ví dụ Helm single-source rằng mọi source type sẽ hành xử giống nhau.

## 14. Tiêu chí hoàn tất và giữ hợp đồng mapping khi thay chart

Một cấu hình sẵn sàng trong phạm vi đã duyệt khi có thể chứng minh:

- Mỗi ImageUpdater chọn đúng Application theo namespace, tên và label; có ứng dụng đối chứng ngoài phạm vi.
- Mỗi image có alias rõ, repository đúng và policy chọn candidate phù hợp quy ước phát hành.
- Mỗi alias có đích render xác định: key Helm hoặc tên image Kustomize; container mong muốn thay đổi trong output.
- File/overlay và branch write-back được Application thực sự đọc, với credential giới hạn đúng vai trò.
- Override ưu tiên cao hơn đã được nhận diện; không có nhiều nguồn tranh quyền image ngoài ý muốn.
- Git/parameter diff chỉ có thay đổi được phép; manifest, sync và rollout được kiểm tra riêng.

Khi nâng chart version, đổi tên values key, sắp lại list container hoặc chuyển registry, coi mapping là một phần cần kiểm tra lại. API server vẫn có thể chấp nhận một CR cũ dù key chart đã đổi, vì schema CR không biết template chart của bạn.

Khi cần tạm dừng một phạm vi, thay nguồn khai báo selector/opt-in hoặc cấu hình owner theo cơ chế quản lý đang dùng và xác nhận controller đã quan sát thay đổi. Dừng chọn cho các vòng sau không tự hoàn tác commit đã ghi hoặc thu hồi một sync đang diễn ra; sửa desired state cần có quyết định và bằng chứng riêng.

Ánh xạ chính xác là khả năng nối Application được chọn với artifact được theo dõi và đúng input đang tạo ra image trong manifest. Khi chuỗi này rõ ràng và được kiểm chứng từng lớp, việc mở rộng cập nhật image mới giữ được ranh giới ứng dụng, môi trường và quyền sở hữu cấu hình.