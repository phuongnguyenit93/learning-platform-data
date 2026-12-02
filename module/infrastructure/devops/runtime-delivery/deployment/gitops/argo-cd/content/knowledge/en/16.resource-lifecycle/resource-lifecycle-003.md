# Tách installationID khi nhiều Argo CD instance cùng quản lý cluster

Một cluster Kubernetes có thể nhận ứng dụng từ nhiều Argo CD instance: một instance của platform, một instance của đội sản phẩm hoặc một instance mới đang được chuẩn bị cho migration. Những hệ thống này có thể dùng tên Application giống nhau. Nếu chỉ nhìn thấy tên `catalog`, người vận hành chưa biết đó là Application của bên nào.

`installationID` bổ sung danh tính của bản cài Argo CD vào cơ chế resource tracking bằng annotation. Cấu hình này giúp phân biệt quan hệ quản lý khi nhiều instance nhìn vào cùng cluster. Nó cần đi cùng phạm vi tài nguyên rõ ràng và kế hoạch chuyển giao khi thay đổi chủ sở hữu.

Bài thuộc chương **Vòng đời tài nguyên** của module **DEVOPS_ARGO_CD**. Mục tiêu là thiết lập danh tính ổn định cho từng instance, đọc bằng chứng trên tài nguyên và xử lý thay đổi mà vẫn giữ Git là nguồn trạng thái mong muốn.

## 1. Hai loại trùng tên cần được phân biệt

Giả sử có hai instance độc lập:

| Thành phần | Instance platform | Instance sản phẩm |
|---|---|---|
| Namespace control plane | argocd-platform | argocd-product |
| installationID dự kiến | platform-main | product-main |
| Tên Application | catalog | catalog |
| Namespace đích | platform-catalog | product-catalog |
| ConfigMap ứng dụng | app-settings | app-settings |

Hai ConfigMap có tên giống nhau nhưng ở namespace khác nhau. Chúng là hai object khác nhau; mỗi instance có thể quản lý object của mình.

Một tình huống khác:

```text
Instance platform → Service / catalog-prod / api
Instance sản phẩm → Service / catalog-prod / api
```

Nếu cả hai nguồn đều khai báo cùng Service trong cùng cluster và namespace, chúng cùng nhắm đến một object. Đặt hai installationID khác nhau không tạo ra hai Service độc lập.

Kubernetes xác định object theo loại tài nguyên, namespace khi có phạm vi namespace và tên; UID phân biệt các lần tồn tại của object. Installation ID không tham gia vào danh tính API đó. [Object Names and IDs](https://kubernetes.io/docs/concepts/overview/working-with-objects/names/).

### Câu hỏi đầu tiên khi thiết kế

Hãy viết danh tính tài nguyên mà mỗi nguồn định quản lý:

```text
cluster + API group + kind + namespace + name
```

Với tài nguyên cấp cluster, không dùng namespace để tạo cảm giác đã tách biệt. Hai bản khai báo cùng CRD vẫn trùng danh tính dù Application nằm trong hai namespace control plane khác nhau.

## 2. installationID nằm ở đâu trong resource tracking?

Với tracking bằng annotation, một object được Argo CD áp dụng có thể mang metadata như sau:

```yaml
metadata:
  name: app-settings
  namespace: product-catalog
  annotations:
    argocd.argoproj.io/installation-id: product-main
    argocd.argoproj.io/tracking-id: catalog:/ConfigMap:product-catalog/app-settings
```

Đọc hai annotation theo hai câu hỏi:

| Metadata | Câu hỏi được hỗ trợ |
|---|---|
| installation-id | Quan hệ tracking này thuộc bản cài Argo CD nào? |
| tracking-id | Application và danh tính resource được liên kết là gì? |

`installationID` được cấu hình trong ConfigMap Argo CD; annotation trên resource là kết quả của quá trình tracking. Tài liệu mô tả cách này để nhiều instance có thể dùng Application trùng tên. [Resource Tracking — Installation ID](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/#installation-id).

Không cần thêm tiền tố installationID vào chuỗi tracking-id bằng tay. Cũng không thêm `spec.installationID` vào từng Application: đó không phải vị trí cấu hình được dùng trong bài.

### Metadata phục vụ việc nhận diện, không thay toàn bộ hồ sơ ownership

Một annotation hiện có cần được đối chiếu với cấu hình instance, Application, manifest mong muốn và những writer khác. Nếu ai đó vừa patch metadata hoặc restore một object cũ, annotation không tự kể được lịch sử đó.

Khi điều tra một resource, ghi cả thời điểm quan sát và UID. Nếu object bị xóa rồi tạo lại cùng tên, một ảnh chụp metadata từ hôm trước có thể đang nói về object khác.

## 3. Chọn tracking method tương thích với mục tiêu

Cấu hình cần được đọc cùng nhau:

```yaml
data:
  application.resourceTrackingMethod: annotation
  installationID: product-main
```

Các phương án:

| Tracking method | Cách áp dụng trong thiết kế này |
|---|---|
| annotation | Dùng annotation làm căn cứ tracking; lựa chọn trực tiếp cho lab |
| annotation+label | Vẫn tracking bằng annotation; label bổ sung phục vụ công cụ khác |
| label | Không suy rằng chỉ thêm installationID đã tạo cùng sự phân tách như hai mode trên |

Mã nguồn hiện hành đọc installation-id trong nhánh xử lý tracking annotation. Nhánh `label` lấy tên ứng dụng từ label; thao tác ghi của nhánh đó cũng không đi qua phần gắn installation-id của annotation. Đây là lý do cần kiểm tra mode thật, không chỉ tìm một dòng installationID trong ConfigMap. [Resource tracking implementation](https://raw.githubusercontent.com/argoproj/argo-cd/stable/util/argo/resource_tracking.go).

Đọc tài liệu/mã nguồn tương ứng phiên bản đang cài khi thực hiện thay đổi. Không giả định default của một phiên bản mới chính là cấu hình của môi trường đã nâng cấp qua nhiều đời.

### Nếu còn công cụ dùng app.kubernetes.io/instance

Trước khi chuyển mode, tìm những dashboard, policy, script hoặc selector đang đọc label đó. Với `annotation+label`, label vẫn có vai trò tương thích nhưng annotation mới là căn cứ tracking.

Phân biệt một quy ước lọc inventory với selector vận hành thực tế. Đổi giá trị label mà Service hoặc controller đang phụ thuộc có thể ảnh hưởng hành vi ứng dụng; kế hoạch tracking phải tính những consumer này.

## 4. Đặt ID cho một bản cài logic

Nên coi ID là định danh bền vững của một bản cài Argo CD có trách nhiệm vận hành rõ ràng.

Ví dụ một sổ đăng ký nội bộ:

| installationID | Control plane | Phạm vi chính | Chủ vận hành |
|---|---|---|---|
| platform-main | argocd-platform | Hạ tầng dùng chung | Platform |
| product-main | argocd-product | Namespace sản phẩm | Nhóm sản phẩm |
| delivery-lab-a | argocd-lab-a | Bài thực hành A | Đào tạo |
| delivery-lab-b | argocd-lab-b | Bài thực hành B | Đào tạo |

Chọn chuỗi dễ đọc, ổn định và không trùng giữa những instance có phạm vi cluster giao nhau. Một quy ước duy nhất trong fleet thường dễ kiểm kê hơn nhiều quy ước địa phương.

Không dùng những giá trị thay đổi theo mỗi lần triển khai như Pod UID, tên ReplicaSet, build number hoặc thời điểm khởi động. Chúng khiến quan hệ tracking thay đổi dù trách nhiệm quản lý chưa đổi.

### Một instance quản lý nhiều cluster

ID thuộc bản cài Argo CD. Không cần đặt một ID mới cho mỗi Application hoặc mỗi cluster mà bản cài đó quản lý. Hồ sơ resource vẫn phải ghi cluster để phân biệt những tài nguyên cùng tên ở hai nơi.

### Replica HA không phải những instance độc lập

Nhiều replica hoặc shard trong một hệ thống HA phục vụ cùng bản cài logic không nên được gán installationID riêng theo từng Pod. Chúng cần cùng cách hiểu về danh tính của bản cài đó.

Thiết kế HA có cấu trúc controller, phân phối và thành phần riêng; đừng dùng ID để thay cơ chế HA. [Argo CD High Availability](https://argo-cd.readthedocs.io/en/stable/operator-manual/high_availability/).

## 5. Cấu hình tại đúng nguồn sở hữu argocd-cm

Ví dụ phần cấu hình của instance platform:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-cm
  namespace: argocd-platform
  labels:
    app.kubernetes.io/part-of: argocd
data:
  application.resourceTrackingMethod: annotation
  installationID: platform-main
```

Instance sản phẩm có cấu hình tương ứng:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-cm
  namespace: argocd-product
  labels:
    app.kubernetes.io/part-of: argocd
data:
  application.resourceTrackingMethod: annotation
  installationID: product-main
```

Đây là ví dụ thể hiện các field liên quan. Không thay toàn bộ ConfigMap đang có bằng bản rút gọn này. Hãy thêm/sửa hai key trong nguồn đang quản lý cấu hình và giữ các thiết lập khác cần thiết. Vị trí key được mô tả trong [argocd-cm.yaml example](https://argo-cd.readthedocs.io/en/stable/operator-manual/argocd-cm-yaml/).

### Khi Argo CD được cài bằng Helm, Kustomize hoặc operator

Xác định lớp nào tạo ConfigMap thực tế. Với Helm, dùng schema/values của đúng chart version rồi đọc manifest render để xác nhận hai key đi vào `data` của ConfigMap đúng namespace. Với Kustomize, đọc kết quả build của overlay thật. Với operator, dùng cơ chế cấu hình mà operator hỗ trợ.

Một patch live không được giữ trong nguồn có thể mất khi controller cấp trên đối soát. Khi đó đội vận hành tưởng ID đã ổn định nhưng lần nâng cấp sau lại phục hồi ID cũ hoặc làm nó rỗng.

Không cần thay nguồn ứng dụng Helm/Kustomize chỉ để lặp lại installationID trong mọi template. Trách nhiệm gắn tracking nằm ở bản cài Argo CD thực hiện operation.

### Đọc cấu hình live có mục tiêu

Ví dụ PowerShell cho một control plane đã biết:

```powershell
$cdConfig = kubectl --context management-prod get configmap argocd-cm `
    -n argocd-product -o json | ConvertFrom-Json
if ($LASTEXITCODE -ne 0) { throw 'Không đọc được cấu hình instance sản phẩm' }
[PSCustomObject]@{
    Namespace = $cdConfig.metadata.namespace
    TrackingMethod = $cdConfig.data.'application.resourceTrackingMethod'
    InstallationID = $cdConfig.data.installationID
}
```

Nếu tên context khác, thay bằng context đã xác minh. Khi Argo CD chạy ở cluster quản trị riêng, lệnh này trỏ vào cluster control plane, còn lệnh kiểm tra resource ứng dụng phải trỏ vào cluster đích.

## 6. Tách nhận diện và giới hạn quyền thao tác

Một thiết kế nhiều instance nên mô tả từng lớp:

| Lớp | Việc cần quyết định |
|---|---|
| Installation identity | Mỗi bản cài logic có ID nào? |
| Application discovery | Controller nào được phép đọc/xử lý những Application nào? |
| Project policy | Nguồn, destination và loại resource nào được phép? |
| Kubernetes authorization | Credential của instance được thực hiện những API operation nào? |
| Resource ownership | Nguồn nào là nơi quyết định cấu hình của từng object? |
| Điều phối thay đổi | Ai bảo đảm không có hai writer hoạt động trong lúc chuyển giao? |

AppProject cung cấp chính sách nguồn/destination/tài nguyên ở lớp Argo CD. Nó cần được cấu hình trên từng instance theo phạm vi tương ứng. [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

Quyền Kubernetes được đánh giá bằng danh tính và các quyền được cấp qua cơ chế authorization, chẳng hạn RBAC. Một annotation installation-id không tự thu hồi quyền patch/delete của credential đang có. [Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

### Không dùng một lớp để che lỗ hổng ở lớp khác

Nếu instance A và B đều có quyền rộng, đều render `catalog-prod/api`, ID khác nhau không biến thiết kế đó thành an toàn. Hãy chọn một nguồn quản lý Service và để nguồn còn lại sử dụng nó qua hợp đồng rõ ràng.

Tương tự, ID không phân chia các Application nếu hai controller vốn đang cấu hình để xử lý cùng tập Application CR. Phải làm rõ phạm vi discovery và mô hình cài đặt độc lập trước.

## 7. Tài nguyên dùng chung vẫn cần một nguồn quyết định

Một cluster có thể dùng chung CRD, ingress controller, policy hoặc namespace nền tảng. Nhiều ứng dụng sử dụng các thành phần này không có nghĩa mỗi instance phải áp dụng lại cùng một manifest.

```mermaid
flowchart LR
    P[Argo CD platform<br/>platform-main] --> S[CRD và operator dùng chung]
    A[Argo CD sản phẩm A<br/>product-a] --> RA[Custom resource A]
    B[Argo CD sản phẩm B<br/>product-b] --> RB[Custom resource B]
    S --> RA
    S --> RB
```

Ở thiết kế minh họa, platform sở hữu API/controller chung; các instance sản phẩm sở hữu những CR có danh tính riêng. Cần thống nhất thứ tự cung cấp API, quyền và yêu cầu tương thích trước khi triển khai CR.

### FailOnSharedResource là một kiểm tra có phạm vi

Argo CD có tùy chọn làm sync thất bại khi phát hiện tài nguyên đã do Application khác áp dụng:

```yaml
spec:
  syncPolicy:
    syncOptions:
      - FailOnSharedResource=true
```

Đọc hành vi chính thức tại [Fail the sync if a shared resource is found](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#fail-the-sync-if-a-shared-resource-is-found).

Không suy từ tùy chọn này thành một khóa phân tán giữa mọi instance. Khi tracking được phân tách theo ID, một instance có thể không nhận resource mang ID khác như resource do một Application của chính nó quản lý. Do đó phải kiểm thử phạm vi nhận diện của phiên bản thực tế; không dựa riêng vào tùy chọn để cho hai instance cùng khai báo một object. Đây là hệ quả thiết kế rút ra từ việc tách tracking, không phải cam kết về mọi đường phát hiện xung đột.

## 8. Kiểm kê trước khi thêm ID cho hệ thống đang chạy

Việc thiết lập từ đầu thường rõ hơn thay đổi một bản cài đã quản lý hàng nghìn resource. Trước thay đổi, tạo một hồ sơ tối thiểu:

```text
Control plane và endpoint Argo CD:
Phiên bản server/controller:
Nguồn quản lý argocd-cm:
Tracking method hiện tại:
Installation ID hiện tại, kể cả rỗng:
Danh sách cluster/namespace trong phạm vi:
Application và nguồn mong muốn:
Writer khác hoặc instance khác cùng truy cập:
Tài nguyên có dữ liệu và cơ chế phục hồi:
```

Đối chiếu configuration với annotation thật trên một mẫu resource thuộc nhiều Application. Không lấy một ConfigMap thử nghiệm làm đại diện cho mọi loại resource hoặc mọi cluster.

### Đọc metadata của object cụ thể

```powershell
$liveObject = kubectl --context workload-prod get deployment catalog-api `
    -n catalog-prod -o json | ConvertFrom-Json
if ($LASTEXITCODE -ne 0) { throw 'Không đọc được workload cần kiểm kê' }
[PSCustomObject]@{
    Namespace = $liveObject.metadata.namespace
    Name = $liveObject.metadata.name
    UID = $liveObject.metadata.uid
    InstallationID = $liveObject.metadata.annotations.'argocd.argoproj.io/installation-id'
    TrackingID = $liveObject.metadata.annotations.'argocd.argoproj.io/tracking-id'
}
```

Bản ghi này phục vụ đối chiếu, không đủ để kết luận được phép nhận quản lý. Muốn chuyển nguồn phải đọc cả desired manifest, consumer và những operation đang chạy.

### Những điểm khiến kế hoạch phải được làm rõ hơn

- Một số app dùng mode hoặc metadata lịch sử khác với dự kiến.
- Một bản cài khác có tên app trùng và scope giao nhau.
- Có AppProject hoặc automation cho phép deploy ngoài ranh giới đã thống nhất.
- ApplicationSet hay một nguồn cấp trên có thể tạo lại Application vừa bị sửa.
- Operator hoặc workflow vận hành vẫn duy trì object dự định chuyển giao.

Giải quyết các điểm này trước khi chạy hàng loạt operation để đổi metadata.

## 9. Thay đổi ID là thay đổi cách nhận diện

Nếu instance trước đây không có ID, resource cũ có thể chưa có installation-id. Khi cấu hình ID mới, không mặc định toàn bộ resource cũ đã lập tức được gắn lại chỉ vì ConfigMap đổi.

Cũng không mặc định đảo ConfigMap về giá trị trước đó sẽ đảo toàn bộ metadata đã được các operation trung gian ghi xuống. Cấu hình của controller và trạng thái trên resource là hai phần cần đối chiếu riêng.

### Một trình tự triển khai có thể review

1. Chốt danh sách Application, cluster và resource thuộc đợt thay đổi.
2. Kiểm tra các nguồn phát sinh operation; ngăn những operation cạnh tranh trong phạm vi đó.
3. Ghi lại cấu hình/metadata trước thay đổi và phương án phục hồi theo loại resource.
4. Cập nhật đúng nguồn cấu hình của instance, xác nhận live đã nhận đúng ID/method.
5. Chọn một Application nhỏ, đọc desired, diff và trạng thái quan sát sau refresh.
6. Thực hiện operation được review cho nhóm thử nghiệm, chưa dùng prune như phép thử ownership.
7. Đọc lại metadata, UID, dữ liệu cần giữ và kết quả operation trên từng resource.
8. Mở rộng theo đợt khi kết quả thử nghiệm khớp tiêu chí đã đặt.

Trình tự này là khung lập kế hoạch; bước kỹ thuật cụ thể còn phụ thuộc phiên bản, phương thức apply và hiện trạng của hệ thống.

### Tắt automated sync chưa có nghĩa mọi writer đã dừng

Người dùng vẫn có thể khởi tạo manual sync, pipeline vẫn có thể gọi API và một operation đã chạy có thể còn đang thực hiện. Nguồn ApplicationSet cũng có thể khôi phục chính sách của Application.

Trước bước chuyển quan hệ quản lý, xác minh trạng thái operation thật ở các bên liên quan. Không suy rằng một field policy vừa đổi đã là bằng chứng cluster đang yên.

### Vì sao không bật prune để kiểm chứng nhanh?

Một danh sách resource không còn được nhận như trước có thể phản ánh thay đổi tracking, không chứng minh chúng hết nhu cầu. Phép kiểm chứng nên ưu tiên đọc trạng thái và một operation có phạm vi đã review.

Tài nguyên dữ liệu, namespace và tài nguyên cấp cluster cần tiêu chí phục hồi riêng. Không dùng xóa/tạo lại như cách mặc định để làm annotation đẹp.

## 10. Lab: hai Application cùng tên thuộc hai instance độc lập

Lab minh họa mô hình không tranh tài nguyên. Cần chuẩn bị trước:

- Hai Argo CD instance dành riêng cho lab, đã cài và không cùng xử lý một tập Application CR.
- Hai namespace control plane: `argocd-lab-a`, `argocd-lab-b`.
- Hai context CLI Argo CD đã đăng nhập: `delivery-lab-a`, `delivery-lab-b`.
- Một cluster lab với kube-context `workload-lab`; hai namespace đích đã được cấp: `install-id-lab-a`, `install-id-lab-b`.
- Quyền đọc/cấu hình phù hợp; repository lab có thể được cả hai instance truy cập.

Trong ví dụ, control plane cũng ở cluster lab nên destination dùng URL in-cluster. Nếu control plane ở nơi khác, thay server bằng cluster đích đã đăng ký trên từng instance. Không đổi server theo phỏng đoán.

### 10.1. Cấu hình danh tính hai bản cài

Tại nguồn quản lý argocd-cm của A:

```yaml
data:
  application.resourceTrackingMethod: annotation
  installationID: delivery-lab-a
```

Tại nguồn của B:

```yaml
data:
  application.resourceTrackingMethod: annotation
  installationID: delivery-lab-b
```

Áp dụng qua quy trình cấu hình lab, đọc lại hai ConfigMap và xác nhận ID khác nhau trước khi tạo workload. Đây là những instance mới trong bài, không phải thao tác migration hàng loạt hệ thống đang chạy.

### 10.2. Tạo AppProject giới hạn namespace đích

Project cho A:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: installation-id-lab
  namespace: argocd-lab-a
spec:
  sourceRepos:
    - https://git.example.com/training/argo-labs.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: install-id-lab-a
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

Project cho B:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: installation-id-lab
  namespace: argocd-lab-b
spec:
  sourceRepos:
    - https://git.example.com/training/argo-labs.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: install-id-lab-b
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

Thay repository bằng địa chỉ thật nhất quán trong toàn bộ ví dụ. Các namespace đích được chuẩn bị trước nên Application không cần quyền tạo Namespace cấp cluster.

### 10.3. Chuẩn bị hai nguồn có cùng tên resource

Trong path `labs/installation-id/a`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: identity-demo
  namespace: install-id-lab-a
data:
  source: lab-a
```

Trong path `labs/installation-id/b`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: identity-demo
  namespace: install-id-lab-b
data:
  source: lab-b
```

Không tự chép tracking annotation vào hai file. Commit/push nguồn rồi xác nhận những tên này chưa bị công cụ khác dùng trong namespace lab.

### 10.4. Khai báo hai Application cùng tên

Application của A:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: identity-demo
  namespace: argocd-lab-a
spec:
  project: installation-id-lab
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: main
    path: labs/installation-id/a
  destination:
    server: https://kubernetes.default.svc
    namespace: install-id-lab-a
```

Application của B:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: identity-demo
  namespace: argocd-lab-b
spec:
  project: installation-id-lab
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: main
    path: labs/installation-id/b
  destination:
    server: https://kubernetes.default.svc
    namespace: install-id-lab-b
```

Tạo project/Application theo quy trình lab đã cấp quyền. Hai manifest không bật automated sync để người học đọc từng operation.

### 10.5. Review và sync từng bên với context rõ ràng

```bash
argocd --argocd-context delivery-lab-a app diff identity-demo
argocd --argocd-context delivery-lab-a app sync identity-demo
argocd --argocd-context delivery-lab-a app get identity-demo --refresh

argocd --argocd-context delivery-lab-b app diff identity-demo
argocd --argocd-context delivery-lab-b app sync identity-demo
argocd --argocd-context delivery-lab-b app get identity-demo --refresh
```

`--argocd-context` chọn context server Argo CD. Nó khác với kube-context dùng để đọc cluster qua kubectl. Cơ chế liệt kê/chọn context được mô tả tại [argocd context](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_context/).

Nếu CLI/server hoặc cách cài yêu cầu tên namespace Application khi truy vấn, dùng tùy chọn tương ứng của phiên bản đang chạy. Không suy từ việc app cùng tên rằng CLI đã trỏ đúng bên.

### 10.6. Đối chiếu metadata thật

```powershell
foreach ($targetNamespace in @('install-id-lab-a', 'install-id-lab-b')) {
    $item = kubectl --context workload-lab get configmap identity-demo `
        -n $targetNamespace -o json | ConvertFrom-Json
    if ($LASTEXITCODE -ne 0) { throw "Không đọc được ConfigMap tại $targetNamespace" }
    [PSCustomObject]@{
        Namespace = $item.metadata.namespace
        Name = $item.metadata.name
        UID = $item.metadata.uid
        Source = $item.data.source
        InstallationID = $item.metadata.annotations.'argocd.argoproj.io/installation-id'
        TrackingID = $item.metadata.annotations.'argocd.argoproj.io/tracking-id'
    }
}
```

Kỳ vọng trong mô hình lab:

| Namespace | Source | Installation ID |
|---|---|---|
| install-id-lab-a | lab-a | delivery-lab-a |
| install-id-lab-b | lab-b | delivery-lab-b |

Đọc cả tracking-id để xác nhận nó tham chiếu đúng ConfigMap trong namespace tương ứng. Ghi UID riêng của hai object.

Refresh giúp lấy lại dữ liệu Application; nó không phải lệnh nhận quản lý hoặc tự ghi lại annotation trên mọi resource. [argocd app get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/).

### 10.7. Kiểm chứng thay đổi độc lập

Đổi `data.source` trong nguồn A thành `lab-a-v2`, commit/push, review diff và sync chỉ A. Sau đó đọc cả hai ConfigMap và cả hai Application:

- A phản ánh revision và dữ liệu mới.
- B vẫn có dữ liệu thuộc nguồn B.
- UID của từng ConfigMap được đối chiếu với operation đã thực hiện.
- Installation ID không đổi vì bản cài logic không đổi.

Đây là kiểm chứng trên hai object độc lập. Nó không chứng minh hai instance có thể an toàn cùng ghi một object.

Kết thúc lab, chỉ thu hồi các tài nguyên lab theo hồ sơ đã ghi. Không xóa namespace control plane hoặc instance dùng chung chỉ để dọn một ConfigMap thực hành.

## 11. Chuyển Application từ instance A sang instance B

Một migration có thể giữ nguyên object live nhưng đổi nguồn chịu trách nhiệm. Việc này cần một kế hoạch bàn giao thay vì chỉ sửa installation-id bằng kubectl.

Ví dụ bảng kế hoạch:

| Mốc | Instance A | Instance B | Bằng chứng cần giữ |
|---|---|---|---|
| Trước chuyển | Nguồn đang có trách nhiệm | Chuẩn bị, chưa operation | Desired, live, UID và dữ liệu |
| Ngừng writer cũ | Không còn operation cạnh tranh | Chưa nhận quản lý | Policy, automation và operation thật |
| Nhận quản lý có phạm vi | Không ghi hoặc prune object bàn giao | Thực hiện bước đã review | Diff, result và metadata sau operation |
| Sau chuyển | Không tái tạo nguồn cũ | Nguồn chịu trách nhiệm mới | Quan hệ tracking và khả năng vận hành |

Đừng xóa Application cũ theo kiểu cascading trước khi đánh giá tài nguyên bên dưới. Cũng đừng bỏ manifest khỏi nguồn cũ trong khi automated prune vẫn có thể chạy mà chưa có cơ chế giữ tài nguyên bàn giao phù hợp.

Cần kiểm thử quy trình retention/adoption trên môi trường tương đương, theo phiên bản thật. Không có một lần đổi annotation đơn lẻ bảo đảm chuyển được mọi loại resource, ownerReference, dữ liệu và hành vi apply.

### Khi dừng giữa chừng

Nếu mới chuyển được một phần, lập danh sách resource đã mang ID mới, resource còn ID cũ và những operation chưa hoàn tất. Chọn rõ bên tiếp tục quản lý từng nhóm.

Không bật lại đồng thời cả A và B để mong reconcile tự ổn định. Hai nguồn có thể tiếp tục thay metadata hoặc cấu hình qua lại nếu vẫn nhắm cùng object.

## 12. Restore, clone và rollback cấu hình

Giả sử backup chứa `installationID: product-main`.

| Mục đích phục hồi | Cách quyết định danh tính |
|---|---|
| Khôi phục bản cài logic cũ sau sự cố | Đánh giá giữ ID cũ và bảo đảm bản cũ không còn hoạt động cạnh tranh |
| Tạo một bản cài độc lập để thử nghiệm | Chọn ID riêng và scope riêng trước khi cho phép operation |
| Migration sang bản cài thay thế | Xác định đây là tiếp nối hay bàn giao, rồi kiểm thử quy trình tương ứng |

Argo CD có hướng dẫn export/import phục vụ disaster recovery. Phương án backup cụ thể cần gắn với phiên bản và dữ liệu thực tế được phục hồi. [Disaster Recovery](https://argo-cd.readthedocs.io/en/stable/operator-manual/disaster_recovery/).

### Bản sao cấu hình không phải quyết định ownership

Một bản clone có thể mang nguyên credential, Application, project và ID của bản gốc. Trước khi kết nối tới cluster đang chạy, kiểm tra những phần nào sẽ thực sự hoạt động và ghi xuống API.

Với rollback thay đổi ID, đọc lại cả cấu hình và metadata resource đã được chạm tới. Phục hồi một file cấu hình không tự đảo lịch sử của các operation. Tiêu chí thành công cần nêu bên quản lý cuối cùng và tình trạng dữ liệu/workload, không chỉ giá trị của một key.

## 13. Điều tra khi hai instance vẫn gây nhiễu

| Hiện tượng | Hướng điều tra có mục tiêu |
|---|---|
| Hai instance hiện cùng một resource như của app trùng tên | ID có rỗng/trùng không, mode tracking thật là gì, scope có giao nhau không? |
| ConfigMap đã có ID mới nhưng resource chưa có | Cấu hình đã đến đúng instance chưa, resource đã trải qua operation phù hợp chưa? |
| Annotation đổi A/B liên tục | Hai nguồn có cùng desired identity hoặc writer khác đang gắn metadata không? |
| Sau đổi ID, cây resource thay đổi bất ngờ | Đối chiếu metadata cũ/mới, method, cache và scope quan sát trước khi thao tác |
| Nâng cấp xong ID trở về cũ | Nguồn quản lý argocd-cm có giữ giá trị đã chọn không? |
| Không đọc được resource của bên khác | Kiểm tra quyền và phạm vi, không kết luận resource đã bị xóa |
| ID khác nhưng giá trị spec/data vẫn thay đổi qua lại | Kiểm tra nguồn cùng khai báo một object và quyền ghi thực tế |
| CRD bị tranh quản lý dù app khác namespace | Đối chiếu danh tính resource cấp cluster, không dùng namespace Application để suy luận |

Thu thập log/controller result và metadata cùng mốc thời gian. Tên manager trong managedFields có thể giống giữa những bản cài; riêng chuỗi manager chưa đủ chứng minh instance nào đã phát lệnh. Khi cần truy vết writer, đối chiếu thêm operation, danh tính API/audit và nguồn khai báo phù hợp.

Không patch toàn bộ cluster để thêm ID chỉ vì tìm thấy một nhóm resource thiếu annotation. Tập thiếu có thể gồm tài nguyên do operator sinh, tài nguyên dùng chung hoặc object không thuộc phạm vi quản lý của instance đó.

## 14. Kết quả cần đạt

Thiết kế hoàn chỉnh cần trả lời được ba câu: bản cài Argo CD nào có trách nhiệm, Application nào khai báo resource và danh tính Kubernetes nào được phép thay đổi.

Installation ID ổn định cùng tracking bằng annotation giúp phân biệt các bản cài. Phạm vi nguồn, quyền và quy trình bàn giao giúp giữ vòng đời tài nguyên rõ ràng khi những bản cài đó cùng làm việc với một cluster. Khi đổi ID hoặc đổi instance, dùng bằng chứng trước/sau trên resource thật để xác nhận kết quả, thay vì chỉ nhìn cấu hình control plane.