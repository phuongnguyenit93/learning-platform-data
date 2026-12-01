# Xác định nhu cầu Config Management Plugin ngoài công cụ tích hợp sẵn

Một pipeline hiện có dùng nhiều lệnh shell chưa chắc cần đưa toàn bộ pipeline vào Argo CD. Cần xác định bước nào tạo Kubernetes desired manifests và bước nào là build, kiểm tra, cấp bí mật hoặc thao tác runtime. Config Management Plugin chỉ nên được cân nhắc khi có khoảng trống cụ thể ở bước tạo manifest và có người chịu trách nhiệm vận hành khoảng trống đó.

Trong module **DEVOPS_ARGO_CD**, Git giữ trạng thái mong muốn và Argo CD đối soát với cluster. Công cụ tích hợp sẵn xử lý nhiều cấu trúc triển khai phổ biến. CMP mở rộng cách tạo manifests, đồng thời đưa thêm công cụ, code và quyền vào môi trường render; cần so sánh lợi ích với các phương án dùng native tool hoặc render trước trong CI.

Bài học đưa ra quy trình quyết định và lab nhỏ trước khi cài plugin. Tên repository, registry, image, context và namespace là minh họa; thay bằng dữ liệu lab thật. Không dùng credential production, không apply output chỉ vì renderer đã chạy thành công và không cài một plugin chưa được đánh giá vào instance dùng chung.

## 1. CMP mở rộng bước render, không thay toàn bộ Argo CD

```mermaid
flowchart LR
    G[Source tại revision đã chọn] --> R{Cách tạo manifests}
    R --> N[Directory, Helm, Kustomize, Jsonnet]
    R --> P[Config Management Plugin]
    N --> M[Kubernetes YAML hoặc JSON]
    P --> M
    M --> D[Argo CD compare và diff]
    D --> S[Sync theo quyền và policy]
    S --> K[Workload tại cluster đích]
```

CMP nhận source/đầu vào phù hợp và tạo object Kubernetes để Argo CD xử lý tiếp. Nó không tự thay controller sync, quyền AppProject, Kubernetes RBAC hoặc cơ chế health của resource.

Những việc sau thường thuộc lớp khác:

| Nhu cầu | Lớp cần xem xét trước |
|---|---|
| Build/test/push image | CI và hệ thống artifact |
| Sinh nhiều Application theo cluster/môi trường | ApplicationSet/generator |
| Chạy migration ở thời điểm sync | Cơ chế lifecycle/hook cùng thiết kế migration |
| Chờ thứ tự áp dụng resource | Sync waves/phases và điều kiện sẵn sàng |
| Định nghĩa health cho custom resource | Resource health customization |
| Hiển thị thông tin trên UI | UI extension hoặc cấu hình giao diện |
| Tạo manifest từ định dạng/công cụ chưa được hỗ trợ | Có thể là CMP hoặc bước render CI |

Nếu plugin định chạy kubectl apply trong generate, cần xem lại trách nhiệm. Kết quả render nên được Argo CD diff và sync theo policy. Một lệnh mutate cluster trước khi có diff có thể làm mất ranh giới giữa tạo desired state và triển khai.

Không dùng CMP làm cách vượt một resource bị Project/RBAC từ chối. Sau render, object vẫn phải thỏa phạm vi được chấp nhận và quyền thực ở cluster đích.

## 2. Kiểm tra công cụ tích hợp sẵn trước

Argo CD hỗ trợ các công cụ native Helm, Kustomize, Jsonnet và trường hợp đọc manifests từ directory. Chọn theo input thực và output cần tạo, không theo số lượng file hoặc cảm giác repo đã “phức tạp”.

| Input và nhu cầu | Khả năng cần kiểm tra |
|---|---|
| Kubernetes YAML/JSON đã render | Directory, include/exclude/recurse theo cấu trúc |
| Chart và values/parameters | Helm source của Application |
| Base/overlay, patch, namespace, image override | Kustomize source |
| Cấu hình sinh bằng Jsonnet | Jsonnet support và input tương ứng |
| Chart version/tool version riêng | Cấu hình tool/version có sẵn trước khi thay render pipeline |
| Một định dạng nội bộ hoặc tool khác | Xác định renderer và xem khoảng trống CMP/CI |

Tool detection có thể dựa vào Chart.yaml hoặc các file Kustomization khi không chọn source tool rõ ràng. Path trỏ sai hoặc một source bị khai báo nhầm tool có thể gây lỗi trông giống thiếu tính năng. Xem [Argo CD Tool Detection](https://argo-cd.readthedocs.io/en/stable/user-guide/tool_detection/).

Directory không phải shell runner. Đặt file config.sh hoặc một JSON nghiệp vụ không có kind/apiVersion trong source directory không làm Argo CD tự biết phải chạy/chuyển nó thành Kubernetes objects. Xem [Directory applications](https://argo-cd.readthedocs.io/en/stable/user-guide/directory/).

Jsonnet có hỗ trợ native nên “cần sinh YAML bằng code” chưa phải lý do đủ để chọn CMP. Cần so khả năng duy trì ngôn ngữ/tool hiện có, schema, kiểm thử và người vận hành thay vì thêm plugin chỉ để nối một lệnh đơn giản. Xem [Jsonnet support](https://argo-cd.readthedocs.io/en/stable/user-guide/jsonnet/).

Nếu native feature đủ, giữ source đó và kiểm tra cấu hình đúng. Plugin không cần thiết tạo thêm image runtime, dependency và đường debug phải duy trì mà không đổi kết quả mong muốn.

## 3. Viết khoảng trống render bằng một tình huống cụ thể

Một mô tả tốt có input, output, giới hạn hiện tại và ví dụ có thể lặp lại:

```text
Input: release-plan.json schema v1, dependency lock và profile trong Git.
Output: Deployment + ConfigMap có tên/labels ổn định.
Renderer hiện có: công cụ platform đã được kiểm chứng, phiên bản 1.7.2.
Khoảng trống: source tool native không thực thi hợp đồng renderer đó trực tiếp.
Giới hạn: không đọc cluster, không mutate dịch vụ ngoài, không lấy secret lúc render.
```

Đây là hồ sơ nhu cầu minh họa. “Muốn chạy script giống CI” hoặc “Helm phức tạp” chưa chỉ rõ tính năng cần mở rộng. Cần biết script làm gì và native tool đang thiếu bước nào.

Các câu hỏi cần trả lời:

- Có một renderer chuẩn đang được sử dụng hay chỉ là tiện tay viết thêm shell?
- Có thể biểu diễn cùng desired state bằng Helm/Kustomize/Jsonnet với chi phí duy trì chấp nhận được không?
- Có thể commit output đã kiểm chứng thay vì chạy renderer trong Argo CD không?
- Source revision, tool version, dependencies và các input ngoài Git được xác định thế nào?
- Thất bại ở bước nào, ai hỗ trợ và quay về công cụ cũ bằng cách nào?

Nhu cầu đáng cân nhắc CMP có thể là một DSL/tool nội bộ đã có hợp đồng ổn định, hoặc một chuỗi render cần giữ ngữ nghĩa/công cụ mà native integration hiện tại không đáp ứng. Vẫn phải chứng minh output là desired state phù hợp, không phải một kế hoạch thao tác tùy thời điểm.

Một tool chuyên dùng hạ tầng có state, apply/destroy hoặc thao tác provider không tự trở thành renderer Kubernetes chỉ bằng cách bọc vào generate. Nếu nó không tạo object Kubernetes hợp lệ và không chạy lặp lại an toàn, CMP thường không đúng điểm tích hợp.

## 4. So sánh ba cách đặt renderer

| Phương án | Nơi tạo manifests | Lợi ích cần đánh giá | Chi phí/ràng buộc |
|---|---|---|---|
| Native source | Argo CD qua tích hợp sẵn | Ít runtime tùy chỉnh, cùng luồng cấu hình quen thuộc | Phải diễn tả được nhu cầu bằng công cụ đó |
| CMP | Môi trường plugin gắn với repo-server | Giữ tool/DSL và tạo desired state theo source được chọn | Vận hành image, quyền, cache, lỗi và tương thích plugin |
| Render trong CI rồi lưu output | CI theo input/tool đã pin; Argo CD đọc output | Có thể review generated manifests, giảm tool đặc thù trong Argo CD | Quản lý quan hệ source-output, chống stale output và lịch sử promotion |

Render trong CI không được hiểu là upload một artifact tạm bất kỳ rồi Argo CD sẽ tự đọc. Phải có source/đường phân phối mà Application thực sự theo dõi, gắn input/tool/output và cơ chế chấp nhận thay đổi phù hợp.

Nếu lưu output vào Git, xác định ai được sửa generated files và cách kiểm tra chúng được tạo đúng từ source. Không để một thay đổi source chưa render khiến output stale rồi coi Application Synced là source mới đã được triển khai.

Nếu dùng CMP, deploy source commit chưa đủ mô tả toàn bộ input khi tool image/dependency thay đổi độc lập. Cần ghi cả phiên bản renderer/plugin và các input quan trọng để tái hiện được manifest khi điều tra hoặc phục hồi.

Một lựa chọn có thể khác theo môi trường: tool được dùng để nghiên cứu/prototype ở lab nhưng output được kiểm chứng và promote theo luồng khác ở production. Quyết định phải nhất quán với nguồn desired state mà Application đang đọc.

## 5. Kiểm tra cấu hình/version trước khi kết luận cần plugin

Một số lỗi thuộc cấu hình tool, không phải thiếu extension. Ví dụ file values sai path, parameter ưu tiên cao hơn che values, Kustomize overlay không có resource cần patch hoặc Jsonnet input chưa truyền đúng.

Cần dựng được lệnh local tương ứng với source Application, cùng version/tool flags, rồi so output. Không so Helm local ở một version với môi trường Argo CD khác mà bỏ qua values, API versions và capability đầu vào.

Trường hợp Kustomize render Helm charts cần --enable-helm là ví dụ có đánh đổi cấu hình: tài liệu Argo CD nêu có thể dùng plugin hoặc bật build option tương ứng ở cấu hình Kustomize. Thay đổi global ảnh hưởng nhiều app, nên chọn theo phạm vi và policy, không tự suy ra mọi helmCharts đều bắt buộc CMP. Xem [Kustomizing Helm charts](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/#kustomizing-helm-charts).

Tương tự, cần binary/version khác có thể thuộc cấu hình custom tooling của môi trường. Có binary trong container chưa tự tạo một integration mới; ngược lại, có CMP config nhưng image thiếu tool cũng không tạo được output. Xem [Custom Tooling](https://argo-cd.readthedocs.io/en/stable/operator-manual/custom_tools/).

Lập bảng sai khác local và Argo CD: revision, path, tool version, flags, values/profile, dependency lock, môi trường và file được truyền. Sau khi loại các sai khác đó, mới dùng kết quả để mô tả feature gap.

## 6. Hợp đồng tối thiểu trước khi chấp nhận CMP

CMP được repo-server dùng để tạo manifest từ source theo cấu hình. Plugin được tin cậy thực thi công cụ, nên operator cần đánh giá code/image và quyền trước khi cài. Xem [Config Management Plugins](https://argo-cd.readthedocs.io/en/stable/operator-manual/config-management-plugins/).

Hợp đồng thực hành cần có:

| Thuộc tính | Câu hỏi kiểm tra |
|---|---|
| Input rõ | File/parameter nào được đọc và có schema/version không? |
| Output đúng | Chỉ Kubernetes YAML/JSON hợp lệ, không trộn log vào stdout? |
| Lặp lại được | Cùng input/tool/dependency có ra cùng desired state không? |
| Không tác dụng phụ triển khai | Có apply, ghi Git, đổi provider hoặc cấp credential khi render không? |
| Lỗi đúng | Input thiếu/lỗi có trả nonzero thay vì stream rỗng/partial output thành công? |
| Quyền tối thiểu | Cần network, credential, volume và API nào? |
| Vận hành | Có owner, metric/log, giới hạn tài nguyên và cách khôi phục không? |

Tránh tạo timestamp, random ID hoặc tự chọn latest dependency trong mỗi lần render nếu dữ liệu đó làm desired manifests đổi ngoài quyết định release. Những output như vậy có thể làm drift/diff khó giải thích và phá khả năng tái hiện.

Nếu renderer cần dữ liệu ngoài Git, ghi rõ phiên bản/TTL/lỗi và cách phát hiện khi dữ liệu đó đổi. Không tuyên bố chỉ cần Git SHA để rollback toàn bộ input trong trường hợp này.

Không dùng secret thật để thử log/error. Một renderer lấy secret có thể đưa plaintext vào generated manifests/cache; cần đánh giá thêm ranh giới dữ liệu hoặc dùng secret delivery ở cluster đích theo kiến trúc phù hợp.

## 7. Lab A: nhu cầu overlay đơn giản dùng Kustomize native

Giả sử ứng dụng catalog chỉ cần một Deployment và cấu hình môi trường không bí mật. Repo lab có:

```text
native/
├── base/
│   ├── deployment.yaml
│   └── kustomization.yaml
└── overlays/dev/
    ├── configmap.yaml
    └── kustomization.yaml
```

`native/base/deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
spec:
  replicas: 1
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      containers:
        - name: app
          image: registry.example.com/training/catalog:1.2.3
          envFrom:
            - configMapRef:
                name: catalog-runtime
```

`native/base/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - deployment.yaml
```

`native/overlays/dev/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-runtime
data:
  ENVIRONMENT: dev
```

`native/overlays/dev/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base
  - configmap.yaml
replicas:
  - name: catalog
    count: 2
```

Render local từ root repo lab:

```bash
kubectl kustomize native/overlays/dev
```

Kỳ vọng có Deployment catalog replicas=2 và ConfigMap catalog-runtime có ENVIRONMENT=dev. Đây là hợp đồng native đã đủ: thêm plugin chỉ để thay replica hoặc nối ConfigMap không mang lại một feature gap cụ thể.

Nếu đưa lên Argo CD, source có thể là:

```yaml
source:
  repoURL: https://git.example.com/platform/cmp-decision-lab.git
  targetRevision: main
  path: native/overlays/dev
  kustomize: {}
```

Đây chỉ là source fragment; project/destination/namespace/credential được quản lý riêng khi tạo Application đầy đủ. Không cần plugin block cho trường hợp này.

Manifest trong lab tối giản để học quyết định render. Dùng image lab thật có tiến trình phù hợp và bổ sung probes/resources/security policy khi chạy workload. Bài không yêu cầu apply output native và output CMP của lab sau cùng lúc vào một namespace có cùng tên resource.

## 8. Lab B: xác định hợp đồng của một renderer đầu vào riêng

Giả sử nhóm platform đã có công cụ chuẩn đọc release-plan.json để sinh manifest. Trong repo lab chỉ có input cho ứng dụng:

```text
custom/
└── catalog-dev/
    └── release-plan.json
```

Nội dung `custom/catalog-dev/release-plan.json`:

```json
{
  "schemaVersion": 1,
  "application": "catalog",
  "environment": "dev",
  "replicas": 2,
  "image": "registry.example.com/training/catalog:1.2.3"
}
```

Đây là JSON nghiệp vụ, chưa phải Kubernetes object. Nó thiếu apiVersion/kind vì renderer sẽ tạo các field đó theo schema/hợp đồng. Bật directory recurse không tự biến nó thành Deployment.

Renderer nhỏ dưới đây chỉ minh họa giao diện. Trong trường hợp thực, lý do giữ tool riêng phải đến từ hợp đồng/ngữ nghĩa và chi phí duy trì đã có; ví dụ đơn giản này vẫn có thể được biểu diễn bằng Helm/Kustomize/Jsonnet. Đừng tạo một DSL mới chỉ để có lý do cài CMP.

Lưu script mẫu `render-release-plan.sh` trong thư mục tool lab tách với source Application, chạy bằng Bash có jq. Khi dùng trong plugin thật, đóng gói tool được quản lý vào image và gọi bằng path cố định; không tự chạy script bất kỳ lấy từ repo ứng dụng.

```bash
#!/usr/bin/env bash
set -euo pipefail

source_file=${1:-release-plan.json}
if [[ ! -f "$source_file" ]]; then
  printf '%s\n' 'release-plan: input-missing' >&2
  exit 2
fi

if ! jq -e '
  type == "object" and
  .schemaVersion == 1 and
  (.application | type == "string") and
  (.application | test("^[a-z]([a-z0-9-]{0,38}[a-z0-9])?$")) and
  (.environment == "dev" or .environment == "staging") and
  (.replicas | type == "number") and
  (.replicas == (.replicas | floor)) and
  (.replicas >= 1 and .replicas <= 5) and
  (.image | type == "string") and
  (.image | length > 0)
' "$source_file" >/dev/null 2>/dev/null; then
  printf '%s\n' 'release-plan: invalid-input' >&2
  exit 2
fi

jq '
  . as $plan |
  [
    {
      apiVersion: "v1",
      kind: "ConfigMap",
      metadata: {name: ($plan.application + "-runtime")},
      data: {ENVIRONMENT: $plan.environment}
    },
    {
      apiVersion: "apps/v1",
      kind: "Deployment",
      metadata: {name: $plan.application},
      spec: {
        replicas: $plan.replicas,
        selector: {matchLabels: {app: $plan.application}},
        template: {
          metadata: {labels: {app: $plan.application}},
          spec: {
            containers: [
              {
                name: "app",
                image: $plan.image,
                envFrom: [
                  {configMapRef: {name: ($plan.application + "-runtime")}}
                ]
              }
            ]
          }
        }
      }
    }
  ] | .[]
' "$source_file"
```

Script validate trước khi xuất object để input không hợp lệ không được diễn giải thành “không có resource”. jq dựng JSON bằng cấu trúc, không eval giá trị input thành lệnh shell. Error text được chuẩn hóa và không dẫn lại toàn bộ source.

Kiểm tra này là hợp đồng schema nhỏ, không phải toàn bộ Kubernetes validation hoặc image policy. Image string chỉ được kiểm tra có dữ liệu; trước deploy cần kiểm tra reference, artifact, resource policy và điều kiện runtime thực.

Tool lab không đọc clock, random value, Kubernetes API hoặc secret provider. Cùng file input và tool/dependency sẽ cho một output ổn định trong phạm vi ví dụ. Khi tool thật có dependency bên ngoài, phải nêu rõ thêm đầu vào để giữ khả năng tái hiện.

## 9. Chứng minh renderer chạy độc lập trước khi thêm CMP

Từ root repo lab, gọi script ngoài source path. Thay đường dẫn tool bằng vị trí thực trong môi trường học:

```bash
bash /duong-dan-tool-lab/render-release-plan.sh \
  custom/catalog-dev/release-plan.json > rendered-first.json
bash /duong-dan-tool-lab/render-release-plan.sh \
  custom/catalog-dev/release-plan.json > rendered-second.json
cmp rendered-first.json rendered-second.json
jq -s 'map({apiVersion, kind, name: .metadata.name})' rendered-first.json
```

Kỳ vọng hai stream JSON giống nhau, gồm ConfigMap catalog-runtime và Deployment catalog replicas=2, image theo input. Kiểm tra cả selector/template labels và reference ConfigMap, không chỉ số object.

Có thể thêm kiểm tra nhỏ cho hợp đồng output:

```bash
jq -s -e '
  length == 2 and
  any(.[]; .apiVersion == "v1" and .kind == "ConfigMap" and
    .metadata.name == "catalog-runtime" and .data.ENVIRONMENT == "dev") and
  any(.[]; .apiVersion == "apps/v1" and .kind == "Deployment" and
    .metadata.name == "catalog" and .spec.replicas == 2)
' rendered-first.json >/dev/null
```

Kiểm tra render không thay test runtime; Deployment này vẫn là manifest tối giản như Lab A. Thay image/resource/security/probe theo ứng dụng thật nếu chạy và giữ đúng namespace/project được giao.

Thử input lỗi trên bản sao, không sửa file đang dùng cho một app live:

```bash
jq '.replicas = 0' custom/catalog-dev/release-plan.json > invalid-plan.json
if bash /duong-dan-tool-lab/render-release-plan.sh invalid-plan.json \
  > invalid-output.json 2> invalid-error.log; then
  printf '%s\n' 'unexpected-success' >&2
  exit 1
fi
test ! -s invalid-output.json
```

Kỳ vọng renderer trả lỗi và stdout không có object. Không đổi wrapper thành “nếu lỗi thì echo chuỗi rỗng và exit 0”. Một lần render rỗng thành công có thể làm Argo CD hiểu desired set đã rỗng, đặc biệt cần thận trọng khi prune được bật.

Các phép thử bổ sung gồm thiếu input, JSON sai cú pháp, schemaVersion không hỗ trợ, replicas không nguyên và environment ngoài danh sách. Với tool thật, thêm dependency thiếu, timeout, lỗi provider/network nếu chúng nằm trong hợp đồng.

Nếu lệnh local chưa tạo được output đúng và lỗi rõ ràng, cài CMP chưa giải quyết phần thiếu. Hoàn thiện renderer và xác định người hỗ trợ trước; plugin chỉ là điểm tích hợp vào môi trường Argo CD.

Các output/lỗi của lab không có secret nhưng vẫn là file thử riêng; không đặt generated output vào source directory đang được Directory app quét nếu chưa chọn thiết kế lưu output đó làm desired state.

## 10. Mẫu tích hợp CMP sau khi có quyết định phù hợp

Giả sử đánh giá cho thấy cần giữ renderer chuẩn trong Argo CD. Operator đóng gói `/usr/local/bin/render-release-plan` cùng jq và runtime phù hợp vào image đã pin/xác minh. Input repo không mang renderer tùy ý; image/tool có owner và quy trình phát hành riêng.

File `plugin.yaml` trong môi trường CMP:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ConfigManagementPlugin
metadata:
  name: release-plan
spec:
  version: v1
  discover:
    fileName: release-plan.json
  generate:
    command:
      - /usr/local/bin/render-release-plan
    args:
      - release-plan.json
  preserveFileMode: false
  provideGitCreds: false
```

Đây là file cấu hình được cài vào sidecar, không phải CR để kubectl apply trực tiếp. Plugin name/version, đường dẫn file và binary cần khớp bản cài. Sidecar phải được đăng ký theo hướng dẫn release, có CMP entrypoint/volume cần thiết và tmp tách với repo-server.

Bài tập quyết định không yêu cầu thay toàn bộ Deployment repo-server. Trước khi dùng Application mẫu, operator phải chuẩn bị được image/tool, plugin config và sidecar trên instance lab, xác nhận render hoạt động với UID/quyền được chọn.

Application mẫu chỉ dùng sau các bước chuẩn bị đó:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: catalog-cmp-lab
  namespace: argocd
spec:
  project: cmp-decision-lab
  source:
    repoURL: https://git.example.com/platform/cmp-decision-lab.git
    targetRevision: main
    path: custom/catalog-dev
    plugin:
      name: release-plan-v1
  destination:
    server: https://kubernetes.default.svc
    namespace: cmp-decision-plugin
```

Project cmp-decision-lab phải có scope repo, đích và resource Deployment/ConfigMap phù hợp; namespace được bootstrap riêng. Repo read credential được chuẩn bị theo quyền cần thiết. Không bật automated sync/prune trong bước thử đầu để người học đọc manifest/diff có chủ đích.

Source plugin là cách tạo output của source này, không phải một câu lệnh tự động chạy sau source. Không đặt helm, kustomize và plugin cùng source rồi kỳ vọng Argo CD tự nối chúng thành pipeline theo thứ tự. Nếu một chuỗi chuyển đổi thật sự cần CMP, wrapper được đánh giá phải nêu rõ toàn bộ chuỗi và hợp đồng lỗi.

Nếu đối chiếu với native lab, dùng namespace/app thử riêng và tránh hai Application cùng sở hữu Deployment catalog trong cùng namespace. Chọn tool không giải quyết tranh quyền resource giữa các app.

## 11. Đánh giá các quyền và chi phí vận hành trước khi chấp nhận

CMP thêm code thực thi vào luồng tạo desired manifests. Không chỉ hỏi “tool có chạy được”, mà còn hỏi “tool được phép làm gì khi source hoặc dependency không như mong đợi”.

| Nhóm đánh giá | Phạm vi cần ghi nhận |
|---|---|
| Image/tool | Nguồn tin cậy, version/digest, SBOM/kiểm chứng theo policy |
| Filesystem | Tmp/cache writable cần thiết, volume/socket được chia sẻ |
| Git/provider credential | Repo/path/identity cần thiết, có thể bỏ quyền nào |
| Network | Dependency/provider nào, có cần truy cập Internet lúc render không |
| Input người dùng | Parameter/path/profile nào được chấp nhận, không eval thành command |
| Output/lỗi | Manifest có secret không, stdout/stderr/log/cache giữ dữ liệu gì |
| Tài nguyên | CPU/memory/disk, concurrency và thời gian render chấp nhận |
| Vòng đời | Owner, upgrade, rollback, tương thích source schema |

Plugin chỉ render nên không tự cần cluster-admin hoặc kubeconfig của application controller. Nếu muốn lấy Secret/provider data, phải đánh giá phạm vi mới và khả năng rò rỉ qua generated output; đừng cấp quyền rộng chỉ để hết lỗi.

Repo-server/CMP cùng Pod vẫn có các ràng buộc dùng chung của Pod, như network và ServiceAccount. Giới hạn volume/runtime giúp giảm tiếp xúc nhưng không tự cô lập các miền tin cậy hoàn toàn. Plugin không rõ nguồn hoặc chạy script tùy ý từ repo không nên được xem như một thư viện dữ liệu thụ động.

Cache và môi trường render có thể làm lỗi chẩn đoán khó nhìn hơn một lệnh local. Cần có cách xác định version tool đang thực thi, source revision, stage và thời điểm; không giải bằng dump toàn bộ environment hoặc credential.

Timeout có nhiều lớp theo controller/repo-server/CMP. Trước khi tăng timeout, đo thời gian và dependency; một tool gọi API ngoài không ổn định vẫn gây rủi ro vận hành dù timeout lớn. Không ghi vào hồ sơ nhu cầu một con số timeout mặc định như hợp đồng vĩnh viễn cho mọi release.

Giới hạn tài nguyên quá nhỏ có thể gây OOM/timeout; quá rộng mở khả năng ảnh hưởng nhiều app ở instance dùng chung. Chọn theo đo đạc và tải thực, kèm phạm vi rollout nhỏ thay vì bật cho mọi source cùng lúc.

## 12. So sánh output trước khi chuyển Application thật

Nếu chuyển từ native tool hoặc CI-rendered manifests sang CMP, giữ nguyên identity/resource scope của output nếu mục tiêu không yêu cầu đổi chúng. Xem xét cả object bị mất, bị thêm và field thay đổi; đổi renderer có thể vô tình đổi tên/namespace/selector hoặc tracking metadata.

Một bản so sánh hữu ích gồm:

- Cùng input revision và profile đã xác định.
- Renderer/native tool/dependency versions được ghi lại.
- Danh sách group/kind/namespace/name của cả hai bộ output.
- Diff dữ liệu có ý nghĩa, cùng lý do cho từng khác biệt cần chấp nhận.
- Phạm vi apply/prune dự kiến, health và quyền ở cluster đích.

Không bỏ qua một object biến mất vì cho rằng chỉ là đổi format YAML. Nếu prune được cho phép, mất object khỏi desired state có thể dẫn đến xóa resource. Tương tự, selector immutable hoặc đổi name có thể là thay thế resource thay vì cập nhật tại chỗ.

Trên instance lab đã có CMP, đọc render trước sync:

```bash
argocd app get catalog-cmp-lab --refresh
argocd app manifests catalog-cmp-lab --source git
argocd app diff catalog-cmp-lab
```

Các lệnh dùng context Argo CD/credential đã cấu hình cho lab. Không sync nếu render thiếu hoặc sai object; kiểm tra đúng image, replica, selector và ConfigMap reference trước khi đưa workload thật vào.

Khi thử được chấp nhận, sync theo quy trình và quan sát resource runtime/health riêng. CMP tạo manifest thành công chưa chứng minh image chạy được hoặc dịch vụ đáp ứng đúng. Test thất bại cũng cần chỉ rõ thuộc input/render hay apply/runtime để không đổ mọi lỗi vào plugin.

Chuẩn bị đường quay lui source/plugin/tool image trước rollout. Giữ khả năng dùng lại renderer version/schema tương ứng với source cũ; nếu đã xóa tool hỗ trợ schema cũ, một Git revert có thể không render được.

## 13. Ghi quyết định bằng vấn đề, bằng chứng và owner

Một quyết định CMP có thể được lưu theo mẫu sau trong hệ thống quản lý kiến trúc của nhóm, không cần tạo thêm file vận hành nếu quy trình hiện có đã chứa các thông tin này:

```yaml
problem:
  inputContract: release-plan schema v1
  requiredOutput: Deployment and ConfigMap
  nativeGap: '<TINH_NANG_HOAC_HOP_DONG_CHUA_DUOC_DAP_UNG>'
options:
  nativeTools: '<KET_QUA_THU_NGHIEM_VA_CHI_PHI>'
  ciRenderedOutput: '<LUONG_SOURCE_OUTPUT_REVIEW>'
  cmp: '<LOI_ICH_VA_RUI_RO_CU_THE>'
decision:
  chosenApproach: '<NATIVE_CMP_HOAC_CI_RENDER>'
  scope: '<APPLICATION_MOI_TRUONG_DUOC_CHON>'
  owner: '<NHOM_CHIU_TRACH_NHIEM>'
  rendererVersion: '<VERSION_HOAC_IMAGE_DIGEST>'
  recovery: '<CACH_QUAY_LUI_DA_THU>'
evidence:
  renderContract: '<KET_QUA_TEST_OUTPUT_VA_LOI>'
  permissionReview: '<PHAM_VI_CREDENTIAL_NETWORK_VOLUME>'
  rolloutObservation: '<KET_QUA_LAB_VA_GIOI_HAN>'
```

Đây là schema hồ sơ minh họa, không phải Kubernetes resource. Thay placeholder bằng dữ liệu cụ thể; không dùng “cần CMP vì custom” làm kết luận thay cho thử nghiệm.

Ví dụ Lab A có kết luận dùng Kustomize native vì replica/config đáp ứng đầy đủ và không có renderer đặc thù cần giữ. Lab B chỉ đủ để chứng minh giao diện renderer; quyết định CMP còn phụ thuộc công cụ chuẩn có thật, chi phí chuyển native, cách quản lý output CI và quyền vận hành.

Nếu không có owner bảo trì image/tool/schema, đó là chi phí cần giải quyết trước khi đưa vào đường triển khai quan trọng. Đừng coi một prototype chạy một lần là sản phẩm render đã có khả năng vận hành lâu dài.

Khi nhu cầu thay đổi, sửa lại quyết định theo implementation cuối. Một plugin từng cần thiết có thể được thay bằng native feature hoặc CI-render sau khi môi trường/công cụ thay đổi; không giữ CMP chỉ vì trước đây đã cài.

## 14. Các tình huống dễ dẫn tới chọn nhầm CMP

| Tình huống | Điều cần kiểm tra trước |
|---|---|
| Chỉ cần đổi image/replica theo môi trường | Helm values, Kustomize overlay/image override |
| Có nhiều cluster/app giống nhau | ApplicationSet và cấu trúc repo |
| Muốn chạy kiểm thử sau sync | Lifecycle/hook hoặc pipeline phù hợp |
| Chart cần một flag/version khác | Khả năng cấu hình native/custom tool và scope ảnh hưởng |
| Có file JSON nhưng Directory không nhận | JSON đó là Kubernetes object hay input cần renderer? |
| Muốn Helm rồi patch thêm | Nhu cầu chuyển đổi cụ thể và khả năng Kustomize/native trước |
| Local chạy được, Argo CD lỗi | Tool version, path, file được truyền, permission và dependency |
| Muốn inject secret lúc render | Kiến trúc secret delivery, cache/output và quyền cần thiết |
| Tool cần apply hoặc giữ state ngoài cluster | Có phù hợp hợp đồng tạo Kubernetes manifest không? |
| Renderer trả output rỗng khi lỗi | Sửa hợp đồng lỗi trước khi tích hợp |

Một plugin có thể bọc nhiều bước hợp lệ, nhưng mỗi bước thêm vào cần có input/output và giới hạn rõ. Thêm retry, credential hoặc network để che một dependency không xác định không làm hợp đồng render bền vững hơn.

Nếu discovery bắt nhầm nhiều source, thu hẹp file/pattern và phạm vi Application; không mở plugin cho toàn instance chỉ để một app tìm thấy nó. Mỗi ứng dụng lab cần được xác nhận tool thực được chọn bằng cấu hình và output, không chỉ tên file trong repo.

Nếu UI vẫn hiện lỗi cũ sau thay đổi plugin, phân biệt cache lỗi và việc tool/config đã được rollout đúng. Dùng chẩn đoán theo release để xác định lần render thực; restart tùy tiện không thay được bằng chứng version/input đang chạy.

Không sao chép hướng dẫn plugin cũ vào bản hiện hành mà bỏ qua cách cài sidecar/config file. Xác nhận schema và đường tích hợp theo release thay vì thử apply một kind không được hỗ trợ rồi tăng quyền Kubernetes để chữa lỗi.

## 15. Tiêu chí hoàn tất việc xác định nhu cầu

Bài thực hành hoàn tất khi người học có thể:

- Chỉ ra bước tạo manifest và phân biệt với CI, lifecycle, ApplicationSet hoặc runtime operation.
- Thử native tool phù hợp trước và mô tả khoảng trống bằng input/output có thể tái hiện.
- So sánh CMP với phương án lưu output render từ CI, gồm lịch sử, review và phục hồi.
- Chạy renderer lab độc lập, kiểm tra output ổn định và lỗi input trả nonzero không có desired set giả.
- Nêu rõ quyền, image/tool/dependency và owner phải có trước khi vận hành CMP.
- Ghi quyết định với bằng chứng và phạm vi, kể cả khi kết luận cuối là không cần plugin.

Nếu chọn CMP, tiếp tục triển khai trên instance lab theo hướng dẫn release, kiểm tra manifest/diff và vòng đời ứng dụng trước khi mở rộng. Nếu chọn native hoặc CI-render, giữ cùng yêu cầu về input, output, quyền và khả năng dựng lại desired state.

CMP hữu ích khi nó nối một hợp đồng render cần thiết vào Argo CD bằng giao diện có thể vận hành. Quyết định tốt xác định được tính năng còn thiếu, cách kiểm chứng và người duy trì, thay vì biến mọi khác biệt trong pipeline thành một plugin mới.