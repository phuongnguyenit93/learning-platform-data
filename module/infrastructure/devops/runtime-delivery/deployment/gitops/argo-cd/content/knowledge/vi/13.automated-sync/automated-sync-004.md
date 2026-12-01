# Đánh giá allowEmpty khi tập manifest trở thành rỗng

Khi một Application đang quản lý tài nguyên nhưng kết quả render mới không còn resource nào, automated sync có pruning sẽ đứng trước khả năng xóa toàn bộ tập tài nguyên được quản lý. `allowEmpty` là lựa chọn cho phép tình huống rỗng đó đi qua cơ chế bảo vệ tương ứng của chính sách tự động.

Quyết định bật cờ này cần dựa trên ý định vòng đời ứng dụng và bằng chứng về đầu vào render. Tập rỗng có thể là kết quả thu hồi đúng kế hoạch, cũng có thể đến từ một thay đổi values, filter hoặc overlay không đúng ý định.

Bài học thuộc chương **Đồng bộ tự động** của module **DEVOPS_ARGO_CD**, tập trung vào cách đánh giá trạng thái desired rỗng trong luồng GitOps và kiểm chứng tác động trước, trong, sau khi cho phép triển khai.

## 1. “Rỗng” phải được hiểu ở kết quả render

Desired là tập Kubernetes resource mà Argo CD tạo ra từ những nguồn của Application. Số file còn trong repository không phải số resource desired.

| Quan sát ở nguồn | Có thể kết luận desired rỗng ngay không? |
|---|---|
| Một thư mục không còn file Deployment | Chưa; vẫn có thể còn Service hoặc nguồn khác |
| Helm values tắt tính năng chính | Chưa; chart có thể vẫn sinh những resource khác |
| Kustomize không còn tham chiếu resource | Cần build đúng cấu hình để xác nhận |
| Một nguồn chỉ chứa values cho chart | Nguồn đó không tự sinh resource vẫn có thể đúng thiết kế |
| Công cụ render trả lỗi và không có stdout | Không được coi là render thành công với tập rỗng |
| Render thành công, không có object Kubernetes | Có bằng chứng về tập rỗng, vẫn cần xác định có đúng ý định không |

Ví dụ Kustomize:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources: []
```

File vẫn tồn tại trong Git nhưng cấu hình này không đưa resource nào vào tập kết quả. Ngược lại, một repository còn nhiều YAML không bảo đảm Application đang đọc đúng path hoặc những YAML đó còn được build vào desired.

### Tách hai câu hỏi

```text
Render có thành công và trả về không có resource không?
Kết quả không có resource đó có đúng mục tiêu thay đổi không?
```

Một kết quả hợp lệ về cú pháp vẫn có thể sai mục tiêu triển khai. `allowEmpty` không thể tự trả lời câu hỏi về ý định của người thay đổi.

## 2. Vị trí cấu hình và quan hệ với các cờ khác

Đoạn cấu hình liên quan nằm trên Application:

```yaml
spec:
  syncPolicy:
    automated:
      enabled: true
      prune: true
      selfHeal: false
      allowEmpty: false
```

Các field có vai trò riêng:

| Field | Câu hỏi nó điều khiển |
|---|---|
| `enabled` | Có cho controller khởi phát đồng bộ tự động không? |
| `prune` | Có cho tự động xóa resource không còn desired không? |
| `selfHeal` | Có tự động sửa sai lệch chỉ phát sinh ở live không? |
| `allowEmpty` | Có cho phép trường hợp rỗng trong auto-prune không? |

Theo tài liệu, `allowEmpty` mặc định là `false`; để tự động xóa toàn bộ resource khi desired rỗng, cần đánh giá nó cùng automated prune. [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

Khai báo tường minh giúp người review nhìn thấy lựa chọn. Cấu trúc policy là một phần của Application spec, không đặt vào Deployment hay annotation tùy ý. [Application Specification](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

### Bảng quyết định khái niệm

Bảng dưới giả định desired được render thành công nhưng không còn tài nguyên, live còn những resource thuộc phạm vi Application và không có operation khác đang xử lý:

| Automated hoạt động? | Auto-prune? | allowEmpty? | Cách đọc chính sách |
|---|---|---|---|
| Không | Bất kỳ | Bất kỳ | Không dùng chính sách này để khởi phát auto-sync |
| Có | Không | Không hoặc có | Chưa cho tự động xóa tập resource dư thừa |
| Có | Có | Không | Có cơ chế chặn lần tự động có thể xóa hết |
| Có | Có | Có | Đã cho phép trường hợp rỗng đi qua kiểm tra đó |

Đây là bảng đọc quyền cho phép, không phải lời hứa thao tác luôn bắt đầu hoặc mọi object chắc chắn bị xóa. Những điều kiện khác vẫn cần được đáp ứng.

## 3. Cơ chế bảo vệ nằm ở bước nào?

Có thể hiểu đường đi như sau:

```mermaid
flowchart TD
    A[Đọc nguồn và render] --> B{Có lỗi render?}
    B -- Có --> C[Điều tra lỗi nguồn hoặc công cụ]
    B -- Không --> D[Đối chiếu desired và live]
    D --> E{Đủ điều kiện auto-sync?}
    E -- Chưa --> F[Đọc trạng thái và lý do chờ]
    E -- Có --> G{Tự động prune có thể xóa hết?}
    G -- Có --> H{allowEmpty cho phép?}
    H -- Không --> I[Chặn khởi phát theo kiểm tra tập rỗng]
    H -- Có --> J[Tiếp tục tạo operation]
    G -- Không --> J
    J --> K[Thực thi theo quyền và sync options]
```

Trong controller, kiểm tra liên quan được thực hiện trước khi đặt operation tự động; khi auto-prune được bật và allowEmpty chưa cho phép, controller kiểm tra tập resource cần prune và có thể ghi một điều kiện lỗi thay vì bắt đầu operation mới. [Đường xử lý autoSync](https://raw.githubusercontent.com/argoproj/argo-cd/stable/controller/appcontroller.go).

Điều này giải thích một quan sát dễ nhầm: Application đã đọc revision mới và đang OutOfSync, nhưng operation state vẫn mô tả lần triển khai trước. Không có operation xóa mới không có nghĩa controller chưa nhìn thấy commit.

Đọc cả conditions, message, source revision và trạng thái tài nguyên. Không chỉ nhìn dòng kết quả sync gần nhất.

## 4. Phân biệt render rỗng với lỗi render

Hai trường hợp có hướng xử lý khác nhau:

| Trường hợp | Dấu hiệu cần xác minh | Cách xử lý |
|---|---|---|
| Lỗi truy cập repository | Lỗi xác thực, TLS, mạng hoặc revision | Sửa truy cập và nguồn |
| Path không hợp lệ | Không tìm thấy thư mục hoặc cấu hình nguồn sai | Sửa Application/nguồn sở hữu |
| Helm/Kustomize/plugin thất bại | Exit code lỗi và message công cụ | Sửa nguyên nhân build |
| Render thành công nhưng số object bằng 0 | Output hợp lệ và không có object | Đánh giá ý định tập rỗng |
| Script chỉ thu stdout và bỏ lỗi | Trông rỗng nhưng thiếu kết quả thực thi | Sửa bước quan sát trước khi quyết định |

Không bật allowEmpty để chữa lỗi repository, YAML hoặc plugin. Cờ này không biến một lần render thất bại thành cấu hình ứng dụng hợp lệ.

### Ví dụ đọc manifest có kiểm tra lỗi lệnh

Với Application một nguồn Git:

```powershell
$rendered = argocd app manifests empty-review-lab --revision REPLACE_WITH_COMMIT_SHA
if ($LASTEXITCODE -ne 0) {
    throw 'Không đọc được manifest tại revision cần đánh giá'
}
$rendered
```

Thay SHA bằng commit thật. Lệnh hỗ trợ lấy manifest ở revision được chọn; đối với nhiều nguồn cần dùng bộ revision phù hợp. [argocd app manifests](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_manifests/).

Một script kiểm tra nâng cao nên parse YAML thành object và xác minh kết quả thực thi. Đếm dòng stdout hoặc số dấu `---` dễ nhầm comment, tài liệu rỗng và object thật.

### Render local hỗ trợ điều tra, kết quả Argo CD vẫn cần được đọc

Dùng local build giúp tìm nguyên nhân nhanh, nhưng phải xét phiên bản công cụ, options, values và quyền truy cập nguồn. Một lệnh local thành công với đầu vào khác chưa chứng minh repo-server render cùng kết quả.

Ghi đầu vào thực tế thay vì chỉ gửi một ảnh terminal có output trống.

## 5. Xác định vì sao tập desired trở thành rỗng

Những nguyên nhân có thể tạo tập rỗng hợp lệ nhưng không đúng mục tiêu:

- Values tắt tất cả nhóm template có điều kiện.
- Overlay bỏ nhầm base/resource trong lúc refactor.
- Filter của directory hoặc plugin loại hết resource.
- Application trỏ nhầm môi trường/path vẫn hợp lệ.
- Chart hoặc generator thay đổi cách đặt điều kiện.
- Một script render xử lý lỗi đầu vào bằng cách xuất kết quả rỗng.

Cũng có những mục tiêu hợp lệ:

- Kết thúc một môi trường preview đã hết vòng đời.
- Thu hồi một ứng dụng sau khi chuyển hoàn toàn sang hệ thống khác.
- Giữ Application để biểu đạt một trạng thái tạm thời không có workload.
- Một quy trình vòng đời đã được thiết kế để chuyển giữa có resource và không có resource.

Giá trị của cờ cần theo mục tiêu cuối cùng, không theo mong muốn làm mất một cảnh báo ở hiện tại.

### Bản ghi nguyên nhân nên cụ thể

```text
Không đủ: “manifest rỗng nên bật allowEmpty”.

Cụ thể hơn:
“Môi trường preview PR-248 đã đóng. Revision X bỏ toàn bộ resource
của môi trường này sau khi xác minh không còn người dùng và dữ liệu
cần giữ. Application vẫn được giữ để truy vết quá trình thu hồi”.
```

Ví dụ trên minh họa cách mô tả ý định. Với dữ liệu hoặc môi trường dùng chung, điều kiện thu hồi cần bổ sung theo quyền sở hữu thật.

## 6. Giới hạn quan trọng: đây không phải ngưỡng số lượng xóa

`allowEmpty: false` không có nghĩa mọi thay đổi xóa nhiều resource đều bị chặn. Nếu desired vẫn còn một nhóm resource, việc xóa phần còn lại cần được đánh giá theo phạm vi pruning thông thường.

Ví dụ khái niệm:

```text
Trước: 40 resource
Sau:   1 ConfigMap vẫn còn desired
```

Tập desired chưa rỗng, dù phần workload quan trọng có thể đã biến mất. Vì thế, không dùng cờ này làm quy tắc duy nhất để phát hiện giảm số lượng bất thường.

Một số kiểm tra bổ sung phù hợp trong quy trình nguồn:

| Kiểm tra | Điều cần phát hiện |
|---|---|
| Danh sách resource trước/sau render | Resource nào biến mất, không chỉ tổng số |
| Loại resource bắt buộc theo môi trường | Workload/route cần có nhưng bị bỏ |
| Phạm vi namespace và cluster | Nội dung bị chuyển nhầm vị trí |
| Thay đổi tỷ lệ lớn | Một refactor làm giảm phần lớn desired |
| Ý định thu hồi được ghi nhận | Tập rỗng có phải lựa chọn có chủ đích không? |

Đây là gợi ý thiết kế kiểm tra, không phải hành vi có sẵn mà allowEmpty tự cung cấp.

### Không thêm resource “giữ chỗ” để tránh kiểm tra

Nếu mục tiêu là thu hồi toàn bộ ứng dụng, một ConfigMap giữ lại chỉ để desired khác rỗng sẽ làm ý định khó hiểu hơn. Nếu resource giữ lại có chức năng thật, mô tả chức năng đó và đánh giá riêng phần xóa còn lại.

## 7. Đánh giá tập hợp cuối cùng khi Application có nhiều nguồn

Một Application nhiều nguồn render rồi kết hợp nội dung của các nguồn. Việc một nguồn không sinh resource không tự có nghĩa tập desired toàn Application rỗng. [Multiple Sources for an Application](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/).

Ví dụ:

```text
Nguồn A: chart ứng dụng              → 8 resource
Nguồn B: repository chứa values     → 0 resource tự sinh
Nguồn C: manifest bổ sung           → 1 resource
Tập hợp cuối cùng                   → vẫn có resource
```

Nguồn values không cần tự sinh object để tham gia tạo nội dung chart. Ngược lại, nếu chart không còn sinh workload nhưng nguồn bổ sung vẫn còn một ConfigMap, ứng dụng có thể mất chức năng chính dù tập hợp cuối cùng không rỗng.

Khi điều tra:

1. Ghi bộ revision theo đúng nguồn.
2. Xem kết quả render của Application.
3. Xác định nguồn nào làm resource biến mất.
4. Đánh giá tập resource cuối cùng và chức năng còn lại.

Không lấy số source, số repository hoặc số file values thay cho bằng chứng về desired.

## 8. Cho phép rỗng vẫn phải đánh giá khả năng xóa thực tế

Sau khi cho phép trường hợp rỗng, việc xóa vẫn liên quan tới quyền cluster, sync options, yêu cầu xác nhận và cơ chế Kubernetes.

Ví dụ `Prune=false` có thể giữ một object, `Prune=confirm` yêu cầu xác nhận và lựa chọn propagation ảnh hưởng xử lý quan hệ phụ thuộc. Chúng là những cơ chế riêng với allowEmpty. [Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/).

Bảng đánh giá tác động:

| Đối tượng trong tập bị loại bỏ | Điều cần biết |
|---|---|
| Deployment hoặc StatefulSet | Workload nào sẽ dừng, chuyển giao phục vụ đã hoàn tất chưa? |
| Service/Ingress/route | Client, DNS và endpoint còn được dùng không? |
| Secret/ConfigMap | Có workload hoặc hệ thống khác còn tham chiếu không? |
| PVC/PV | Dữ liệu cần giữ, reclaim policy và phục hồi là gì? |
| Namespace | Có resource hoặc bên sở hữu khác bên trong không? |
| Custom resource | Controller có dọn tài nguyên ngoài cluster không? |
| Application con | Cơ chế xóa của Application con sẽ tác động tài nguyên nào? |

Với PVC/PV, khả năng giữ hoặc xóa phần lưu trữ phụ thuộc cấu hình và lifecycle tương ứng. Tạo lại manifest không tự phục hồi dữ liệu đã bị xóa. [Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/).

### Xóa đang chờ hoàn tất

Một object có thể đã nhận yêu cầu xóa nhưng còn finalizer. `deletionTimestamp` và controller chịu trách nhiệm cleanup giúp giải thích trạng thái đó. [Finalizers](https://kubernetes.io/docs/concepts/overview/working-with-objects/finalizers/).

Không coi mọi object còn hiện trong API là bằng chứng allowEmpty không hoạt động. Xác định operation đã bắt đầu, đã yêu cầu xóa hay còn bị chặn ở bước nào.

## 9. Phân biệt ba thao tác có vòng đời khác nhau

| Tình huống | Đối tượng bị điều khiển trực tiếp |
|---|---|
| Desired của một Application còn tồn tại trở thành rỗng | Tập resource workload thuộc Application đó |
| Xóa object Application | Vòng đời Application và cơ chế cascade/finalizer |
| ApplicationSet không còn sinh một Application | Vòng đời Application được generator/controller quản lý |

`allowEmpty` trong automated policy của một Application không phải công tắc bảo vệ việc ApplicationSet xóa Application đó. ApplicationSet có cơ chế ownership và xóa tài nguyên riêng cần được đánh giá. [Application Pruning & Resource Deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/).

Tương tự, manual sync có yêu cầu pruning là một thao tác riêng. Không dùng allowEmpty false như bằng chứng mọi đường xóa thủ công đều bị khóa; CLI cho phép yêu cầu prune theo phạm vi operation. [argocd app sync](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_sync/).

Khi báo cáo “đã bảo vệ khỏi xóa hết”, phải nói rõ đường đi nào đã được kiểm tra và đường đi nào vẫn cần cơ chế kiểm soát tương ứng.

## 10. Quy trình quyết định trước khi bật allowEmpty

Một trình tự đánh giá có thể dùng trong review:

1. Chốt Application, môi trường và revision/bộ revision cần đánh giá.
2. Xác nhận đọc/render thành công, ghi nhận tập desired cuối cùng.
3. Giải thích nguyên nhân tập rỗng và đối chiếu với mục tiêu thay đổi.
4. Liệt kê tài nguyên live được quản lý và tác động khi loại bỏ.
5. Xác nhận ownership, dependency, dữ liệu và bên tiếp nhận nếu có.
6. Đọc toàn bộ policy/options cùng trạng thái operation hiện tại.
7. Sửa ở nguồn sở hữu policy và theo dõi tác động sau áp dụng.

Bản ghi quyết định:

```text
Application/instance/môi trường:
Nguồn và revision đã kiểm tra:
Bằng chứng render thành công với tập rỗng:
Mục tiêu trạng thái rỗng:
Resource và dữ liệu bị ảnh hưởng:
Điều kiện chuyển giao hoặc thu hồi:
Giá trị policy trước/sau:
Kết quả quan sát sau khi áp dụng:
Phương án đưa ứng dụng về trạng thái cần thiết nếu có sự cố:
```

### Sửa ở nguồn thực sự sở hữu Application

Nếu Application do ApplicationSet hoặc Application cha quản lý, sửa template/nguồn sinh Application. Một patch trực tiếp bị lớp cha khôi phục có thể khiến giá trị cờ đổi qua lại và làm việc quan sát khó hiểu.

Nếu dùng cờ cho một đợt thu hồi cụ thể, mô tả chính sách sau đợt đó: giữ khả năng rỗng lâu dài hay đưa cấu hình trở về lựa chọn mặc định. Đừng để một thay đổi phục vụ sự kiện đơn lẻ trở thành thiết lập không còn ai nhớ lý do.

## 11. Lab: quan sát bảo vệ tập rỗng bằng Kustomize

Lab dùng hai ConfigMap, Application một nguồn Git và namespace `gitops-empty-lab` đã tồn tại. Namespace này được tạo ngoài Application, không phải resource trong desired của lab.

Mục tiêu là thấy khác biệt giữa tập rỗng bị chặn theo policy và tập rỗng được phép thu hồi. Không dùng PVC, Namespace dùng chung hoặc tài nguyên dữ liệu cho bài thực hành.

### 11.1. Tạo nguồn ban đầu

Cấu trúc repository lab:

```text
labs/empty-review/
  kustomization.yaml
  configmaps.yaml
```

`kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: gitops-empty-lab
resources:
  - configmaps.yaml
```

`configmaps.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: empty-review-a
data:
  release: lab-v1
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: empty-review-b
data:
  release: lab-v1
```

Argo CD hỗ trợ render thư mục Kustomize dựa trên cấu hình ở path nguồn. Kiểm tra đúng version/options của môi trường khi tái hiện. [Kustomize](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/).

### 11.2. Khai báo Application có bảo vệ tập rỗng

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: empty-review-lab
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: main
    path: labs/empty-review
  destination:
    server: https://kubernetes.default.svc
    namespace: gitops-empty-lab
  syncPolicy:
    automated:
      enabled: true
      prune: true
      selfHeal: false
      allowEmpty: false
```

Thay repository bằng nguồn thật, kiểm tra project/quyền và phiên bản hỗ trợ schema. File Application được quản lý ngoài thư mục workload để nó không trở thành một resource giữ cho desired của chính lab luôn khác rỗng.

Commit nguồn ban đầu, tạo Application theo quy trình lab và quan sát tự động triển khai:

```bash
argocd app get empty-review-lab --refresh --show-operation
kubectl get configmap empty-review-a empty-review-b -n gitops-empty-lab
```

Chỉ tiếp tục khi cả hai ConfigMap đã được triển khai, có tracking phù hợp và không có operation đang chạy.

### 11.3. Tạo desired rỗng có chủ đích

Sửa `kustomization.yaml` trong Git thành:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: gitops-empty-lab
resources: []
```

Có thể giữ `configmaps.yaml` trong repository; vì không còn được tham chiếu trong build này, nó không thuộc tập render. Cách thực hành này làm rõ sự khác nhau giữa file còn tồn tại và resource còn desired.

Commit, push và ghi SHA mới. Kiểm tra đúng revision:

```bash
argocd app manifests empty-review-lab --revision REPLACE_WITH_EMPTY_SHA
argocd app get empty-review-lab --refresh --show-operation
argocd app diff empty-review-lab
kubectl get configmap empty-review-a empty-review-b -n gitops-empty-lab
```

Xác nhận manifest được đọc thành công và rỗng. Đọc conditions/message để nhận ra quyết định bảo vệ. Hai ConfigMap live cần được theo dõi theo trạng thái thật; không gửi manual sync có prune trong lượt này vì sẽ đổi đường đi đang thử nghiệm.

Những câu cần trả lời:

- Controller đã đọc revision rỗng chưa?
- Tập desired có rỗng thật hay lệnh render lỗi?
- Có operation xóa mới hay mới chỉ có điều kiện chặn?
- Operation state hiển thị có thuộc revision trước không?
- Hai ConfigMap hiện còn tồn tại không?

### 11.4. Đánh giá rồi cho phép thu hồi trong lab

Đọc lại danh sách ứng viên và xác nhận chỉ có hai ConfigMap lab, không có người dùng hoặc dữ liệu cần giữ. Sau đó đổi nguồn policy của Application:

```diff
     automated:
       enabled: true
       prune: true
       selfHeal: false
-      allowEmpty: false
+      allowEmpty: true
```

Áp dụng qua nguồn quản lý Application theo mô hình lab. Khi policy mới có hiệu lực và đủ điều kiện, operation có thể bắt đầu ngay; chuẩn bị quan sát trước khi thay đổi.

```bash
argocd app get empty-review-lab --refresh --show-operation
kubectl get configmap empty-review-a -n gitops-empty-lab
kubectl get configmap empty-review-b -n gitops-empty-lab
```

Sau khi xóa hoàn tất, lệnh đọc tên tương ứng dự kiến trả NotFound. Phân biệt NotFound với lỗi quyền, lỗi mạng hoặc đọc nhầm context.

Xác nhận object Application và namespace tạo ngoài nó vẫn còn, rồi đọc sync status cùng kết quả operation. Không dùng trạng thái của hai object bên ngoài tập desired để kết luận tập workload chưa rỗng.

### 11.5. Đưa lab về trạng thái có resource

Khôi phục tham chiếu `configmaps.yaml` bằng commit mới, xác nhận desired có hai ConfigMap và đưa policy về lựa chọn mong muốn sau bài thực hành. Quan sát resource được tạo lại từ Git.

Resource được tạo lại là object mới; việc tái tạo ConfigMap trong lab không chứng minh khôi phục dữ liệu đã xóa của một ứng dụng có trạng thái.

## 12. Điều tra khi kết quả không như dự đoán

| Hiện tượng | Giả thuyết cần kiểm tra |
|---|---|
| Không có output manifest | Lệnh lỗi hay render thật sự rỗng? |
| allowEmpty false nhưng nhiều resource vẫn bị xóa | Desired có còn resource không, operation có thủ công không? |
| allowEmpty true nhưng không có operation mới | Automated có hoạt động không, controller đã đọc revision/policy chưa? |
| Policy vừa đổi lại quay về cũ | Lớp cha/ApplicationSet đang quản lý giá trị nào? |
| Có operation nhưng resource được giữ | Sync options, xác nhận, quyền hoặc phạm vi |
| Resource ở Terminating | Finalizer, cleanup controller hoặc dependency |
| Một nguồn rỗng nhưng app không rỗng | Những nguồn khác còn sinh resource nào? |
| History chưa có lượt xóa mới | Có thể bị chặn trước khởi phát, cần xem conditions |
| App Synced nhưng dịch vụ đã dừng | Trạng thái desired rỗng có thể đã được thực hiện đúng cấu hình; kiểm tra ý định |

Câu cuối đặc biệt quan trọng: trạng thái đồng bộ thành công mô tả sự khớp với khai báo. Nếu khai báo đã cho phép thu hồi toàn ứng dụng, hệ thống không còn phục vụ có thể đúng với khai báo nhưng sai mục tiêu kinh doanh ban đầu.

## 13. Phản ứng khi tập rỗng không đúng ý định

Trước hết ghi lại revision, policy live, message và operation hiện tại. Xác định hệ thống đang ở một trong ba mốc:

```text
A. Chưa có operation xóa
B. Operation đã gửi một phần yêu cầu xóa
C. Resource đã được thu hồi hoàn tất
```

Ở mốc A, sửa nguồn gây rỗng hoặc chính sách theo quyền sở hữu có thể tránh một operation không đúng mục tiêu. Ở mốc B/C, phải kiểm tra những gì đã xảy ra và thực hiện phương án phục hồi tương ứng.

Tắt automated sync hay đưa allowEmpty về false không phải phép hoàn tác yêu cầu xóa đã gửi. Revert Git có thể tái khai báo object, còn dữ liệu, tài sản ngoài cluster và danh tính object cần được đánh giá riêng.

Sau xử lý, bổ sung kiểm tra vào điểm đã làm mất ý định: values, overlay, render pipeline, đường dẫn Application hoặc quy trình thu hồi. Một thay đổi có nguyên nhân cụ thể sẽ giúp quyết định dùng allowEmpty về sau chính xác hơn.

## 14. Kết quả cần đạt khi đánh giá allowEmpty

Bạn nên giải thích được tập desired rỗng được tạo ra như thế nào, vì sao trạng thái đó hợp lệ hoặc không hợp lệ, những resource nào bị ảnh hưởng và policy nào đang có hiệu lực.

Chọn allowEmpty dựa trên vòng đời ứng dụng đã được mô tả. Khi kết hợp bằng chứng render, phạm vi pruning và kết quả thực thi, người vận hành có thể phân biệt một lần thu hồi có chủ đích với một cấu hình nguồn vô tình làm ứng dụng biến mất.