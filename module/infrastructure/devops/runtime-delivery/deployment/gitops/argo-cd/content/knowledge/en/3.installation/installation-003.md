# Lựa chọn manifest cài đặt hoặc Helm chart được quản lý phù hợp

Có hai cách phổ biến để đưa Argo CD vào Kubernetes: dùng tập manifest của một release Argo CD hoặc dùng Helm chart được duy trì cho Argo CD. Cả hai đều tạo tài nguyên Kubernetes, nhưng khác nhau về cách biểu diễn tùy chỉnh, quản lý phiên bản, theo dõi thay đổi và xử lý vòng đời.

Quyết định tốt cần trả lời được: nguồn cài đặt đến từ đâu, phiên bản nào đã được chấp thuận, ai sở hữu tài nguyên sau khi cài và lần nâng cấp tiếp theo sẽ diễn ra bằng cách nào.

Bài học thuộc chương **Cài đặt**. Nội dung cung cấp tiêu chí lựa chọn và khung thực hành cho môi trường dev; không cố định một phiên bản “mới nhất” vì phiên bản, hỗ trợ Kubernetes và cấu trúc chart thay đổi theo thời gian.

Sau bài học, bạn có thể:

- Chọn manifest hoặc Helm theo năng lực và quy trình của nhóm.
- Phân biệt phiên bản chart, phiên bản Argo CD và image đang chạy.
- Pin đầu vào cài đặt để kết quả có thể tái hiện.
- Xác định cách quản lý CRD, values, overlay và quyền sở hữu.
- Chuẩn bị đường nâng cấp và khôi phục trước khi cài.

## 1. Chọn cơ chế quản lý trước khi chọn lệnh

Một lệnh cài đặt ngắn không mô tả đầy đủ hệ thống vận hành. Trước khi chạy lệnh, cần quyết định:

| Câu hỏi | Vì sao cần trả lời? |
|---|---|
| Cài để học, thử nghiệm hay phục vụ nhiều nhóm? | Ảnh hưởng mô hình thành phần và mức sẵn sàng |
| Argo CD triển khai vào cluster nào? | Ảnh hưởng quyền của controller và kết nối cluster |
| Ai cập nhật cấu hình cài đặt? | Xác định nguồn quản lý lâu dài |
| Dùng phiên bản nào và vì sao? | Tái hiện, hỗ trợ và đánh giá tương thích |
| CRD do ai quản lý? | Tránh hai công cụ cùng nâng cấp hoặc bỏ sót schema |
| Tùy chỉnh được lưu ở đâu? | Tránh sửa tay rồi mất cấu hình khi nâng cấp |
| Gỡ hoặc chuyển công cụ thế nào? | Tránh xóa nhầm tài nguyên và cấu hình đang dùng |

Ví dụ, một nhóm đã dùng Kustomize cho hạ tầng có thể quản lý manifest upstream cùng overlay. Một nhóm đã có quy trình quản lý Helm release có thể dùng chart và values được review.

Cả hai mô hình đều có thể được lưu trong Git. GitOps không bắt buộc phải chọn Helm và cũng không loại trừ Helm.

## 2. Ba thứ thường bị gọi chung là “bản cài”

### 2.1. Bản phân phối Argo CD

Dự án Argo CD cung cấp các bộ manifest cho các mô hình cài đặt. Chúng xác định thành phần, quyền, service và các tài nguyên liên quan.

Cần chọn đúng biến thể theo yêu cầu về API/UI, quyền và khả năng sẵn sàng. Một bản cài Core có phạm vi tính năng khác bản cài đầy đủ; một bản cài non-HA có mục tiêu khác bản cài HA.

### 2.2. Gói Helm chart

Chart là gói template và giá trị mặc định để render tài nguyên. Chart có vòng phiên bản riêng và có thể cung cấp các tùy chọn tích hợp, ingress, resource, replica và các cấu hình khác.

Tài liệu cài đặt Argo CD trỏ tới chart trong repository `argoproj/argo-helm` và mô tả chart được cộng đồng duy trì. Cần đánh giá cả release notes của Argo CD lẫn thay đổi của chart được chọn. [Argo CD Installation](https://argo-cd.readthedocs.io/en/stable/operator-manual/installation/)

### 2.3. Cấu hình của tổ chức

Đây là những quyết định dành cho môi trường của bạn:

- Namespace và tên release.
- Mô hình quyền.
- Mức sẵn sàng và phân bố Pod.
- Requests/limits.
- TLS và cách truy cập UI/CLI/API.
- SSO, RBAC và nguồn cấu hình được tin cậy.
- Kết nối repository, cluster và cách cung cấp credential.
- Metric, cảnh báo và kế hoạch khôi phục.

Không nên đồng nhất “dùng chart” với “đã có tất cả thiết lập production”. Cũng không nên xem manifest upstream là bản cấu hình cuối cùng phù hợp cho mọi tổ chức.

## 3. So sánh manifest và Helm chart

| Tiêu chí | Manifest theo release | Helm chart được pin phiên bản |
|---|---|---|
| Đầu vào chính | Manifest upstream và các patch/overlay | Chart, values và dependency của chart |
| Cách tùy chỉnh | Sửa bản quản lý hoặc dùng Kustomize/patch | Thay values theo API cấu hình của chart |
| Tái hiện | Pin release/commit và lưu tùy chỉnh | Pin chart, values và các override có hiệu lực |
| Lịch sử thao tác | Git cùng cơ chế triển khai đã chọn | Git và, nếu dùng Helm CLI, lịch sử release |
| Nâng cấp | So sánh manifest cũ/mới và áp dụng overlay | Đọc thay đổi chart, đổi version và đánh giá render |
| CRD | Theo tập manifest và quy trình quản lý | Phụ thuộc cách chart cụ thể đóng gói CRD |
| Trách nhiệm của nhóm | Hiểu trực tiếp tài nguyên và patch | Hiểu values, template, defaults và hành vi chart |
| Điểm dễ lỗi | Sửa tay upstream, quên pin nguồn, thiếu patch | Nhầm chart/app version, values cũ, quyền sở hữu release |

### Khi manifest phù hợp

- Nhóm muốn bám trực tiếp tập tài nguyên upstream.
- Các tùy chỉnh có thể được diễn đạt rõ bằng overlay.
- Nhóm đã có quy trình review YAML/Kustomize.
- Không cần thêm một lớp Helm release để quản lý vòng đời.

### Khi Helm phù hợp

- Nhóm đã quản lý các thành phần nền tảng bằng Helm.
- Cần tham số hóa nhiều thiết lập được chart hỗ trợ.
- Có quy trình quản lý values và theo dõi release.
- Có người đọc thay đổi chart và kiểm tra đầu ra khi nâng cấp.

Nếu nhóm chưa hiểu cả hai, có thể dùng manifest cho bài thực hành đầu tiên để quan sát tài nguyên, rồi đánh giá Helm trong môi trường riêng. Đây là lựa chọn học tập, không phải thứ tự bắt buộc khi vận hành thật.

## 4. Pin phiên bản để biết chính xác mình đang cài gì

### 4.1. Với manifest

Một URL chứa branch di động như `stable` hoặc `main` có thể trả nội dung khác ở hai thời điểm. Điều này hữu ích cho tài liệu minh họa nhưng không đủ để ghi lại đầu vào vận hành lâu dài.

Nên chọn release hoặc commit cụ thể đã được nhóm chấp thuận. Có thể:

- Tham chiếu URL có tag release cụ thể.
- Lưu bản manifest đã kiểm tra vào thư mục vendor của repository quản trị.
- Ghi lại nguồn, revision và thông tin kiểm tra tính toàn vẹn của artifact.
- Giữ patch/overlay riêng để dễ so sánh khi đổi upstream.

Một checksum do nhóm ghi lại giúp phát hiện file thay đổi so với bản đã review; nó không tự chứng minh nguồn phát hành là đáng tin nếu bước lấy nguồn ban đầu chưa được kiểm soát.

### 4.2. Với Helm

Có ít nhất ba thông tin:

| Thông tin | Ý nghĩa |
|---|---|
| `version` của chart | Phiên bản gói template và defaults |
| `appVersion` | Thông tin phiên bản ứng dụng mà chart khai báo |
| Image tag/digest có hiệu lực | Artifact thực tế sẽ chạy sau khi merge values và override |

Chart version không phải phiên bản Argo CD. Một lần đổi chart có thể thay template hoặc defaults dù image không đổi. Ngược lại, override image có thể làm image khác với giá trị mà người đọc chỉ suy từ appVersion.

Helm mô tả version và appVersion là hai trường khác nhau trong Chart.yaml; appVersion không có cùng vai trò với version của chart. [Helm Charts](https://helm.sh/docs/topics/charts/)

### 4.3. Ghi lại một bộ đầu vào

~~~text
Cơ chế: manifest hoặc Helm
Nguồn:
Phiên bản manifest/chart:
Phiên bản Argo CD dự kiến:
Image có hiệu lực:
Phiên bản Kubernetes:
Phiên bản công cụ triển khai:
Đường dẫn overlay/values:
Cách quản lý CRD:
Người sở hữu:
~~~

Nếu chỉ có một dòng “Argo CD đã cài”, sẽ thiếu dữ liệu để tái hiện hoặc đánh giá nâng cấp.

## 5. Chọn biến thể cài đặt và phạm vi quyền

Cách đóng gói và mô hình triển khai là hai quyết định riêng. Dùng manifest hay chart vẫn cần chọn thành phần và quyền phù hợp.

### Các câu hỏi cần đánh giá

- Có cần API server, Web UI và SSO không?
- Có cần phục vụ nhiều nhóm trên cùng instance không?
- Workload ở cùng cluster hay cluster bên ngoài?
- Namespace là ranh giới nào trong mô hình quyền?
- Thành phần nào cần nhiều replica hoặc phân bố trên nhiều node?
- Redis và các dependency được quản lý theo cách nào?

Cài vào một namespace riêng không có nghĩa toàn bộ quyền của bản cài chỉ giới hạn trong namespace. Cần xem ClusterRole, ClusterRoleBinding, CRD và credential cluster đích.

Bản `namespace-install.yaml` có đặc điểm khác `install.yaml` và không bao gồm CRD. Việc dùng namespace khác mặc định còn phải kiểm tra subject của role binding và các tham chiếu namespace liên quan. [Argo CD Installation](https://argo-cd.readthedocs.io/en/stable/operator-manual/installation/)

Với yêu cầu HA, cần thiết kế topology và dependency phù hợp. Chỉ tăng replica API server không tự biến toàn bộ hệ thống thành HA.

## 6. Luồng thực hành với manifest theo release

Các lệnh dưới đây là khung thực hành PowerShell cho một môi trường mới được phép sử dụng. Chúng không được chạy tự động trong bài học. Giá trị placeholder phải được thay bằng phiên bản đã kiểm tra với Kubernetes và chính sách hỗ trợ của môi trường.

### 6.1. Tải đúng artifact để review

~~~powershell
$argoCdVersion = '<ARGO_CD_VERSION>'

if ($argoCdVersion -notmatch '^v\d+\.\d+\.\d+$') {
    throw 'Hãy đặt phiên bản release cụ thể, ví dụ theo dạng vX.Y.Z.'
}

New-Item -ItemType Directory -Force -Path './vendor/argo-cd' | Out-Null

$argoManifestUrl = "https://raw.githubusercontent.com/argoproj/argo-cd/$argoCdVersion/manifests/install.yaml"

Invoke-WebRequest -Uri $argoManifestUrl -OutFile './vendor/argo-cd/install.yaml'

Get-FileHash -Algorithm SHA256 -LiteralPath './vendor/argo-cd/install.yaml'
~~~

Đây là biến thể cài đặt đầy đủ non-HA để minh họa luồng. Với nhu cầu khác, chọn đúng tập manifest trước khi tải.

Sau khi tải, đọc thành phần, quyền và image. Không chỉnh trực tiếp nhiều nơi trong file vendor rồi quên ghi nhận khác biệt với upstream.

### 6.2. Tách tùy chỉnh thành overlay

Một cấu trúc có thể dùng:

~~~text
argo-cd-installation/
├── vendor/
│   └── argo-cd/
│       └── install.yaml
└── overlays/
    └── dev/
        └── kustomization.yaml
~~~

File `overlays/dev/kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: argocd
resources:
  - ../../vendor/argo-cd/install.yaml
~~~

Có thể thêm patch được review khi cần tùy chỉnh. Ví dụ giữ namespace mặc định để tránh đưa bài toán đổi namespace vào lần cài đầu tiên.

Render trước khi áp dụng:

~~~powershell
kubectl kustomize ./overlays/dev
~~~

Render cho thấy đầu ra, nhưng chưa chứng minh cluster có đủ quyền, API hoặc tài nguyên để chấp nhận và chạy toàn bộ thành phần.

### 6.3. Áp dụng trong môi trường đã chọn

Sau khi review đầu vào và kiểm tra đúng kubecontext:

~~~powershell
kubectl config current-context

kubectl create namespace argocd --dry-run=client -o yaml | kubectl apply -f -

kubectl apply --server-side --namespace argocd --kustomize ./overlays/dev
~~~

Server-Side Apply phù hợp để tránh các giới hạn của annotation client-side apply đối với CRD lớn. Nếu có xung đột quyền sở hữu trường ở một hệ thống đã tồn tại, cần điều tra manager và kế hoạch chuyển quyền trước khi cưỡng bức ghi đè.

Hướng dẫn nâng cấp upstream có thể sử dụng các cờ cụ thể cho đường nâng cấp của nó; việc đưa các cờ đó vào quy trình của nhóm cần dựa trên trạng thái cài đặt thực tế. [Argo CD Upgrading Overview](https://argo-cd.readthedocs.io/en/stable/operator-manual/upgrading/overview/)

### 6.4. Giữ cơ chế quản lý nhất quán

Sau khi dùng overlay làm nguồn quản lý, các thay đổi lâu dài nên đi vào overlay hoặc bản vendor đã được nâng phiên bản. Sửa trực tiếp Deployment trong cluster sẽ tạo ra khác biệt mà lần apply tiếp theo có thể ghi đè.

## 7. Luồng thực hành với Helm chart

### 7.1. Thêm nguồn và xem phiên bản đã chọn

~~~powershell
helm repo add argo https://argoproj.github.io/argo-helm
helm repo update

$argoChartVersion = '<CHART_VERSION>'

if ($argoChartVersion -notmatch '^\d+\.\d+\.\d+$') {
    throw 'Hãy đặt chart version cụ thể theo dạng X.Y.Z.'
}

helm show chart argo/argo-cd --version $argoChartVersion
helm show values argo/argo-cd --version $argoChartVersion
~~~

Đọc chart version, appVersion, yêu cầu Kubernetes và hướng dẫn của **đúng chart version**. README trên branch chính có thể đã mô tả khóa values chưa có ở bản bạn chọn.

Khung này dùng release ổn định theo dạng X.Y.Z. Nếu nhóm đánh giá prerelease, cần điều chỉnh cách chọn và quy trình thử nghiệm tương ứng.

### 7.2. Lưu values có chủ đích

Ví dụ `values-dev.yaml` tối thiểu để diễn đạt ý định truy cập nội bộ và quản lý CRD bằng chart:

~~~yaml
crds:
  install: true
  keep: true

server:
  service:
    type: ClusterIP
  ingress:
    enabled: false
~~~

Ví dụ không thiết kế HA hoặc cấu hình production hoàn chỉnh. Cần xác nhận các khóa này có trong chart đã pin và xem đầu ra render.

Chỉ ghi các giá trị nhóm muốn kiểm soát giúp đọc diff dễ hơn. Sao chép toàn bộ defaults vào values riêng có thể khiến lần nâng cấp vô tình giữ lại rất nhiều quyết định cũ mà không ai còn hiểu lý do.

Credential và secret không nên được chép bản rõ vào file values để commit. Dùng cơ chế quản lý secret phù hợp với hệ thống.

### 7.3. Render để review

~~~powershell
helm template argocd argo/argo-cd --namespace argocd --version $argoChartVersion --include-crds --values ./values-dev.yaml
~~~

Cần xem ít nhất:

- Namespace và tên tài nguyên.
- Image có hiệu lực.
- CRD và phạm vi RBAC.
- Thành phần được bật/tắt.
- Kiểu service và cách truy cập.
- Storage, replica và các yêu cầu topology liên quan.
- ConfigMap, Secret và dữ liệu nhạy cảm có thể xuất hiện trong đầu ra.

Lệnh render cục bộ không đại diện cho mọi kiểm tra tại Kubernetes API. Nếu ghi đầu ra ra file để review, lưu file theo mức nhạy cảm của dữ liệu bên trong.

### 7.4. Cài bằng Helm CLI

Sau khi xác nhận môi trường và chấp thuận đầu ra:

~~~powershell
kubectl config current-context

helm upgrade --install argocd argo/argo-cd --version $argoChartVersion --namespace argocd --create-namespace --values ./values-dev.yaml --wait --timeout 10m
~~~

`--version` pin chart. `--values` đưa vào cấu hình đã review. `--wait` và timeout yêu cầu Helm theo dõi các điều kiện nó hỗ trợ trong khoảng thời gian hữu hạn; chúng không thay thế việc kiểm tra toàn bộ chức năng Argo CD sau cài.

Cần kiểm tra tùy chọn theo phiên bản Helm mà môi trường sử dụng. Tài liệu lệnh mô tả hành vi upgrade, values và các lựa chọn chờ/khôi phục của phiên bản công cụ tương ứng. [Helm Upgrade](https://helm.sh/docs/helm/helm_upgrade/)

Có thể quan sát release:

~~~powershell
helm list --namespace argocd
helm status argocd --namespace argocd
helm history argocd --namespace argocd
~~~

Release có trạng thái thành công chưa đủ chứng minh mọi kết nối Git, SSO, cluster đích và ứng dụng đều hoạt động.

## 8. CRD cần một quyết định vòng đời riêng

Application, AppProject và ApplicationSet là custom resource. Schema của các loại tài nguyên này được đăng ký bằng CRD, có phạm vi cluster.

Có ba quyết định cần ghi rõ:

1. Công cụ nào cài CRD lần đầu?
2. Công cụ nào nâng CRD khi đổi phiên bản?
3. CRD và custom resource được giữ hay xóa khi gỡ thành phần?

Helm có cơ chế đặc biệt cho CRD đặt trong thư mục `crds/`; cơ chế đó không có cùng hành vi nâng cấp và xóa như tài nguyên template thông thường. Không nên dùng một quy tắc chung của Helm rồi kết luận mọi chart đều quản lý CRD giống nhau. [Helm: Custom Resource Definitions](https://helm.sh/docs/chart_best_practices/custom_resource_definitions/)

Chart Argo CD mô tả cách quản lý CRD của chính nó, gồm các tùy chọn `crds.install` và `crds.keep`; các bản chart đã chuyển CRD vào template có hành vi khác cách đóng gói cũ. Phải đọc hướng dẫn tương ứng với phiên bản đã chọn. [Argo CD Chart README](https://raw.githubusercontent.com/argoproj/argo-helm/main/charts/argo-cd/README.md)

### Hai mô hình có thể dùng

| Mô hình | Điều kiện để vận hành rõ ràng |
|---|---|
| CRD do cùng cơ chế cài Argo CD quản lý | Biết chính xác cách nâng cấp, giữ và xóa của manifest/chart |
| CRD do một quy trình nền tảng riêng quản lý | Có phiên bản tương thích, thứ tự triển khai và một đầu mối sở hữu |

Nếu quản lý CRD ngoài chart, phải cấu hình để chart không cùng giành quyền quản lý chúng. Nếu chart quản lý CRD, tránh một job khác định kỳ apply schema từ branch di động.

Xóa CRD có thể kéo theo mất các custom resource thuộc loại đó. Không dùng việc gỡ rồi cài lại CRD như bước sửa lỗi thông thường.

## 9. Helm CLI và Argo CD render Helm là hai mô hình khác nhau

Cụm từ “cài bằng Helm” có thể chỉ hai cách:

~~~mermaid
flowchart TD
    Chart["Chart và values"]
    HelmCLI["Helm CLI"]
    Release["Helm release và tài nguyên"]
    Argo["Argo CD render chart"]
    Managed["Tài nguyên do Argo CD đối soát"]
    Chart --> HelmCLI
    HelmCLI --> Release
    Chart --> Argo
    Argo --> Managed
~~~

### Helm CLI quản lý release

Bạn chạy install/upgrade bằng Helm. Helm lưu thông tin release và những thao tác vòng đời của release được thực hiện qua công cụ đó.

### Argo CD dùng Helm để render

Một Application tham chiếu chart; Argo CD dùng Helm để sinh manifest rồi quản lý vòng đời tài nguyên theo cơ chế Argo CD. Đây không phải cùng một mô hình thao tác release bằng Helm CLI. [Argo CD Helm](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/)

Do đó, một chart được Argo CD triển khai không mặc nhiên xuất hiện như release do Helm CLI cài trong `helm list`.

### Chọn một chủ thể quản lý lâu dài

Nếu Helm CLI quản lý một tập tài nguyên, sau đó một Application cũng đối soát chính tập tài nguyên đó, hai đường có thể ghi đè giá trị của nhau.

Trước khi chuyển công cụ, cần:

- Kiểm kê tài nguyên và metadata sở hữu.
- Render cùng tên và cấu hình dự kiến.
- Xem thay đổi hoặc xung đột quyền sở hữu.
- Quyết định xử lý lịch sử release.
- Thống nhất công cụ nào dừng ghi.
- Chuyển giao có quan sát và phương án khôi phục.

Cài Helm đè lên một tập manifest đã tồn tại không phải thao tác chuyển đổi không có rủi ro. Tương tự, áp dụng manifest upstream lên tài nguyên chart quản lý có thể làm mất các tùy chỉnh của chart.

## 10. Cài xong cần xác minh điều gì?

Quan sát tài nguyên thực tế trước:

~~~powershell
kubectl --namespace argocd get deployment,statefulset,pod,service
kubectl --namespace argocd get events --sort-by=.metadata.creationTimestamp
kubectl get crd applications.argoproj.io appprojects.argoproj.io applicationsets.argoproj.io
~~~

Tập thành phần phụ thuộc bản cài đã chọn. Không kết luận thiếu API server là lỗi nếu chủ đích là cài Core; ngược lại, đừng chọn Core rồi chờ Web UI của bản đầy đủ xuất hiện.

### Các mức xác minh

| Mức | Cần kiểm tra |
|---|---|
| Tài nguyên | Đúng thành phần, namespace, CRD và quyền |
| Runtime | Pod sẵn sàng, không có lỗi scheduling/image/configuration |
| Truy cập | UI/CLI/API theo cách đã thiết kế |
| Danh tính | Đăng nhập, nhóm và quyền hiệu lực đúng |
| Nguồn | Đọc được repository và render được cấu hình |
| Cluster đích | Có quyền đọc/ghi trong phạm vi đã chấp thuận |
| GitOps | Một Application dev có thể đối soát và báo kết quả đúng |
| Vận hành | Metric, cảnh báo, secret và người sở hữu có quy trình rõ |

Kiểm tra một Application dev nhỏ giúp xác nhận đường đi từ nguồn tới cluster. Không cần đưa ngay workload production vào một hệ thống vừa cài chỉ để kiểm tra giao diện.

## 11. Chuẩn bị nâng cấp và khôi phục ngay từ lần cài đầu

### Với manifest

- Đổi bản upstream đã pin trong một thay đổi riêng, dễ review.
- So sánh tài nguyên cũ/mới.
- Áp lại overlay và đánh giá patch còn khớp.
- Xem schema CRD, RBAC và các thành phần thêm/bỏ.
- Thử trên môi trường đại diện rồi triển khai theo kế hoạch.

### Với Helm

- Đọc release notes của chart và của appVersion mục tiêu.
- So sánh defaults và các khóa values bị đổi.
- Render với values đã lưu.
- Kiểm tra CRD, tên tài nguyên và các dependency.
- Thực hiện qua đúng cơ chế sở hữu release hoặc Application.

Không nên xem việc chỉ đổi image tag của chart là tương đương hoàn toàn với nâng lên chart phù hợp. Template, schema và các tham số của phiên bản mới cũng có thể cần thay đổi.

### Khôi phục có nhiều lớp

Helm rollback hoặc revert manifest có thể đưa một phần tài nguyên về đầu vào trước đó, nhưng không tự đảm bảo khôi phục được mọi trạng thái sau thay đổi schema, secret hoặc cấu hình ngoài phạm vi quản lý.

Cần có bản sao và cơ chế khôi phục phù hợp cho dữ liệu quản trị Argo CD, credential, khóa cần thiết và những thành phần bên ngoài Git. Workload cùng dữ liệu ứng dụng có kế hoạch bảo vệ riêng.

## 12. Các lỗi lựa chọn thường gặp

| Cách làm | Hệ quả có thể gặp | Cách điều chỉnh |
|---|---|---|
| Cài từ branch di động rồi không ghi phiên bản | Khó tái hiện đầu vào | Pin release/commit hoặc chart version |
| Cho rằng chart version là Argo CD version | Đánh giá sai thay đổi | Ghi cả chart, appVersion và image có hiệu lực |
| Dùng values từ README mới cho chart cũ | Khóa không có hiệu lực hoặc render sai | Đọc tài liệu đúng phiên bản |
| Chỉ nâng image, bỏ qua chart/manifest | Thiếu thay đổi schema hoặc tham số | Đánh giá bộ cài như một tập cấu hình |
| Hai quy trình cùng quản lý CRD | Xung đột hoặc schema bị đổi lại | Chọn một chủ thể sở hữu |
| Sửa tay Deployment sau cài | Tùy chỉnh mất ở lần cập nhật sau | Đưa thay đổi vào overlay/values |
| Tăng replica rồi coi là HA hoàn chỉnh | Dependency hoặc topology vẫn là điểm lỗi | Đánh giá từng thành phần và ràng buộc node |
| Gỡ bản cài để thử lại mà chưa kiểm kê | Có thể mất cấu hình hoặc custom resource | Thiết kế chuyển đổi và giữ dữ liệu trước |
| Commit credential vào values | Lộ dữ liệu nhạy cảm qua Git/render | Dùng cơ chế secret được quản lý |
| Chỉ kiểm tra Pod Running | Bỏ sót quyền, kết nối và đối soát | Kiểm tra các mức chức năng cần thiết |

## 13. Thực hành ra quyết định và lưu bộ cài

Chọn một môi trường dev hoặc cluster thử nghiệm được phép sử dụng.

### Phần A: Ghi lựa chọn

Hoàn thành một bản ghi ngắn:

~~~text
Mục tiêu:
Cơ chế chọn: manifest / Helm
Lý do:
Nguồn và phiên bản:
Kubernetes đích:
Biến thể cài đặt:
Cách truy cập:
Cách quản lý CRD:
Nơi lưu overlay/values:
Công cụ sở hữu lâu dài:
Cách nâng cấp:
Điều kiện xác minh:
Phương án khôi phục:
~~~

### Phần B: Chuẩn bị kết quả có thể review

1. Lấy đúng bản manifest hoặc chart đã pin.
2. Lưu tùy chỉnh theo cơ chế đã chọn.
3. Render và xem thành phần, quyền, image cùng CRD.
4. Giải thích rõ những giá trị đang dùng defaults.
5. Xác định trước các đầu ra có thể chứa secret.
6. Đánh giá khả năng tương thích và tài nguyên môi trường.

### Phần C: Cài và xác minh trong phạm vi thực hành

Dùng đúng một luồng cài của bài cho môi trường mới. Sau đó đối chiếu tài nguyên thực tế với kết quả render, xác minh khả năng truy cập và một lần đối soát Application dev.

Kết quả cần lưu là bộ đầu vào có thể tái hiện cùng bằng chứng hoạt động. Một lựa chọn phù hợp là lựa chọn mà nhóm có thể giải thích, review và duy trì qua lần nâng cấp tiếp theo.
