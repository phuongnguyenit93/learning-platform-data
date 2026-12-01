# Quản lý resources finalizer và cascading deletion

## Mục tiêu và bối cảnh

Trong GitOps, xóa một Application là quyết định về vòng đời ứng dụng. Có lúc bạn muốn dọn toàn bộ workload; có lúc chỉ muốn dừng Argo CD quản lý và giữ tài nguyên để bàn giao. Hai mục tiêu này dẫn đến cách xóa khác nhau.

Bài học thuộc phần vòng đời tài nguyên của DEVOPS_ARGO_CD. Nội dung tập trung vào finalizer của Application, cascading deletion, tài nguyên được giữ lại và cách điều tra một Application đang chờ xóa. Bạn sẽ thực hành trên ConfigMap trong namespace lab riêng, sau đó liên hệ với ApplicationSet, App of Apps và tài nguyên có dữ liệu.

Sau bài học, bạn cần giải thích được:

- Ai thực hiện cleanup khi Application có resources finalizer.
- Foreground, background và non-cascading khác nhau ở đâu.
- Vì sao `Terminating` không đồng nghĩa controller bị lỗi.
- Khi nào nên khôi phục controller/quyền truy cập, khi nào mới xem xét gỡ finalizer thủ công.
- Vì sao xóa Application, prune khi sync và xóa Namespace là các thao tác có phạm vi khác nhau.

## 1. Finalizer là điều kiện hoàn tất xóa

Finalizer nằm trong `metadata.finalizers`. Nó là một khóa để controller nhận ra trách nhiệm cleanup, không phải đoạn mã mà API server tự thực thi.

Khi nhận yêu cầu xóa object có finalizer, Kubernetes đặt `metadata.deletionTimestamp` và giữ object cho đến khi các finalizer được xử lý. Controller phụ trách hoàn tất công việc rồi bỏ khóa của mình. Sau khi yêu cầu xóa đã bắt đầu, không thể thêm finalizer mới hoặc xóa deletion timestamp để “hủy xóa” object đó. [Kubernetes Finalizers](https://kubernetes.io/docs/concepts/overview/working-with-objects/finalizers/).

Ví dụ phần metadata của Application:

~~~yaml
metadata:
  name: lifecycle-demo
  namespace: argocd
  finalizers:
    - resources-finalizer.argocd.argoproj.io
~~~

Finalizer trên Application yêu cầu Argo CD xử lý vòng đời các resource được Application quản lý trước khi hoàn tất xóa theo cơ chế cascade. Nó không có nghĩa Kubernetes tự hiểu quan hệ giữa Application trong namespace `argocd` và mọi workload ở cluster đích.

### 1.1. Diễn tiến cần quan sát

~~~mermaid
sequenceDiagram
    participant U as Người vận hành
    participant K as Kubernetes API
    participant A as Argo CD controller
    participant D as API cluster đích
    U->>K: DELETE Application có finalizer
    K-->>U: Đã nhận yêu cầu xóa
    K->>K: Đặt deletionTimestamp, giữ Application
    A->>K: Quan sát Application đang xóa
    A->>D: Xóa các resource đủ điều kiện
    D-->>A: Trạng thái resource và cleanup
    A->>K: Bỏ resources finalizer khi hoàn tất phần việc
    K->>K: Hoàn tất xóa khi không còn finalizer
~~~

Sơ đồ thể hiện vai trò, không phải cam kết mọi API call diễn ra đúng một lần hay theo một khoảng thời gian cố định. Nếu còn finalizer khác trên Application, việc Argo CD đã bỏ resources finalizer chưa đủ để object biến mất.

### 1.2. Finalizer không phải cơ chế lưu giữ vĩnh viễn

Một object có finalizer vẫn có thể đã nhận lệnh xóa và đã bắt đầu cleanup. Finalizer làm chậm điểm hoàn tất; nó không bảo đảm toàn bộ workload tiếp tục chạy như trước.

Không đánh đồng:

~~~text
Application còn trong API
        với
Chưa có resource nào bị xóa
~~~

Một Application đang `Terminating` có thể đã xóa Service và Deployment nhưng còn chờ một custom resource hoàn tất cleanup. Nếu lúc đó gỡ finalizer của Application, những resource đã mất không tự được khôi phục.

## 2. Hai tầng cascading deletion

Cần phân biệt cleanup do Argo CD điều phối và garbage collection do Kubernetes điều phối.

| Tầng | Căn cứ chính | Ví dụ |
| --- | --- | --- |
| Argo CD | Tracking của Application và resources finalizer | Xóa Application dẫn đến yêu cầu xóa Deployment được quản lý ở cluster đích |
| Kubernetes garbage collector | `metadata.ownerReferences` và propagation policy | Xóa Deployment dẫn đến cleanup ReplicaSet và Pod phụ thuộc |

Application có thể ở cluster quản trị, còn workload ở cluster khác. Ngay trong một cluster, owner reference xuyên namespace cũng bị giới hạn. Vì vậy không thể coi mọi Deployment do Argo CD phân phối là Kubernetes dependent trực tiếp của Application.

Kubernetes dùng owner references để xử lý quan hệ owner/dependent. Foreground giữ owner trong quá trình cleanup các dependent có khả năng chặn xóa; background cho phép cleanup dependent diễn ra sau khi owner bị loại bỏ. Các finalizer và khả năng quan sát của garbage collector vẫn có ảnh hưởng. [Kubernetes Garbage Collection](https://kubernetes.io/docs/concepts/architecture/garbage-collection/).

### 2.1. Foreground của Argo CD

Finalizer thông dụng:

~~~yaml
metadata:
  finalizers:
    - resources-finalizer.argocd.argoproj.io
~~~

Khi cascade, Argo CD gửi yêu cầu xóa resource với foreground propagation theo cấu hình tương ứng. Với Deployment, bạn còn phải xét ReplicaSet, Pod và finalizer trong chuỗi phụ thuộc.

Đây là lựa chọn phù hợp khi muốn theo dõi cleanup trước khi Application kết thúc vòng đời. Tuy nhiên, foreground không biến quy trình thành giao dịch nguyên tử: một phần tài nguyên vẫn có thể bị xóa trước khi phần khác gặp lỗi.

### 2.2. Background của Argo CD

Biến thể finalizer:

~~~yaml
metadata:
  finalizers:
    - resources-finalizer.argocd.argoproj.io/background
~~~

Biến thể này yêu cầu background propagation khi Argo CD xóa resource. Cleanup dependent có thể tiếp tục sau khi owner tương ứng đã mất. Không nên dùng thời điểm Application biến mất làm bằng chứng rằng mọi Pod, volume hoặc hạ tầng bên ngoài đã được dọn.

Background cũng không bỏ qua finalizer trên resource. Trong mã controller được đối chiếu, Argo CD chọn propagation policy và còn quan sát các resource thuộc phạm vi cleanup; một resource đang chờ xóa có thể làm tiến trình chưa hoàn tất. Vì vậy không cam kết “chọn background thì Application luôn biến mất ngay”. Khi cần kết luận cho một release cụ thể, đối chiếu mã/tag và trạng thái live. [Mã finalizeApplicationDeletion](https://github.com/argoproj/argo-cd/blob/master/controller/appcontroller.go).

Chỉ chọn một kiểu resources finalizer phù hợp trên Application. Không đặt cả hai khóa foreground và background rồi kỳ vọng chúng tạo hai bước cleanup có thứ tự.

### 2.3. Non-cascading: xóa Application, giữ resource

Non-cascading deletion dùng khi bạn chủ động giữ tài nguyên đã phân phối. Argo CD bỏ resources finalizer tương ứng trước khi xóa Application.

Tài liệu chính thức phân biệt rõ cascade và non-cascade; CLI có `--cascade=false` để giữ resource và `--propagation-policy foreground|background` cho cascade. [Argo CD App Deletion](https://argo-cd.readthedocs.io/en/stable/user-guide/app_deletion/).

Giữ lại resource có nghĩa là chúng vẫn tồn tại tại cluster đích, còn Application vừa xóa không tiếp tục reconcile chúng. Các Kubernetes controller như Deployment controller vẫn hoạt động. Một Argo CD khác, Application khác hoặc pipeline khác vẫn có thể tác động nếu chúng có cấu hình và quyền tương ứng.

Non-cascade không tự tạo chủ sở hữu GitOps mới. Tracking annotation có thể còn trên resource. Trước bàn giao, cần có inventory, nguồn desired state và người nhận trách nhiệm; đừng mặc định tài nguyên đã được “giải phóng hoàn toàn” chỉ vì Application không còn.

## 3. Cách xóa phải thể hiện đúng ý định

Ví dụ dùng Argo CD CLI context `lab-cd` và Application ở namespace `argocd`. Đây là các tên minh họa, cần thay đúng môi trường.

### 3.1. Xóa Application cùng các resource đủ điều kiện cleanup

~~~powershell
argocd app delete lifecycle-demo --argocd-context lab-cd --app-namespace argocd --cascade=true --propagation-policy foreground
~~~

Nếu đã chọn background theo kế hoạch:

~~~powershell
argocd app delete lifecycle-demo --argocd-context lab-cd --app-namespace argocd --cascade=true --propagation-policy background
~~~

Hai lệnh là hai lựa chọn, không chạy cả hai để so sánh trên cùng một lần xóa. CLI hiện hành mặc định cascade là true; viết tường minh giúp người đọc thấy ý định. `--wait` có thể chờ Application bị xóa, còn `--yes` bỏ lời nhắc xác nhận của CLI. Kiểm tra `argocd app delete --help` của phiên bản đang dùng. [Tham chiếu argocd app delete](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_delete/).

Phản hồi thành công của yêu cầu xóa chưa chắc là cleanup đã xong. Sau lệnh, đọc Application và resource tại cluster đích.

### 3.2. Xóa Application và giữ resource

~~~powershell
argocd app delete lifecycle-demo --argocd-context lab-cd --app-namespace argocd --cascade=false
~~~

Không kết hợp `--cascade=false` với `--propagation-policy`. Không chạy lệnh non-cascade như cách thử “hủy” một đợt cascade đã bắt đầu: resource đã nhận delete có thể tiếp tục bị xóa.

API Argo CD điều chỉnh các resources finalizer trước khi gửi delete Application. Những finalizer khác do controller khác quản lý là trách nhiệm riêng; non-cascade không có nghĩa bỏ toàn bộ finalizer của mọi hệ thống. [Mã API xóa Application](https://github.com/argoproj/argo-cd/blob/master/server/application/application.go).

### 3.3. Xóa qua kubectl khác với xóa qua Argo CD API

~~~powershell
kubectl --context lab-k8s -n argocd delete application lifecycle-demo
~~~

Lệnh này gửi delete trực tiếp đến Kubernetes. Nó không thay bạn lựa chọn và thiết lập resources finalizer như Argo CD CLI.

| Metadata Application trước lệnh kubectl delete | Hành vi cần dự kiến |
| --- | --- |
| Có resources finalizer | Argo CD có thể tiến hành cascading cleanup |
| Không có resources finalizer | Không yêu cầu cleanup theo resources finalizer; resource đã phân phối thường được giữ lại nếu không có cơ chế khác xóa |
| Có finalizer khác | Object còn có thể chờ controller phụ trách finalizer đó |
| Đã có deletionTimestamp | Đợt xóa đã bắt đầu; không thể thêm finalizer mới để sửa kế hoạch ban đầu |

Trước khi dùng `kubectl`, đọc finalizer live. Nếu cần thêm resources finalizer, thực hiện ở nguồn khai báo trước khi bắt đầu xóa và kiểm tra live đã nhận.

Một merge patch chứa toàn bộ `metadata.finalizers` sẽ thay danh sách đó. Ví dụ “patch finalizers thành null” có thể bỏ cả khóa của controller khác. Đây không phải thao tác mặc định để xử lý sự cố.

### 3.4. Kubernetes --cascade=orphan không vô hiệu hóa finalizer Argo CD

`kubectl delete ... --cascade=orphan` điều khiển garbage collection dựa trên owner references. Nó không tự xóa khóa `resources-finalizer.argocd.argoproj.io`.

Nếu Application vẫn có resources finalizer, Argo CD vẫn có thể thực hiện cleanup của mình. Vì vậy không dùng lệnh sau như công thức thay thế cho non-cascade của Argo CD:

~~~text
kubectl delete application ... --cascade=orphan
~~~

Muốn giữ resource, hãy thiết kế việc bỏ resources finalizer đúng lớp điều khiển và xác nhận kết quả, thay vì suy từ tên cờ `orphan`.

## 4. Phân biệt xóa Application, prune và bảo toàn dữ liệu

| Mục tiêu | Cơ chế liên quan | Không tự bảo đảm |
| --- | --- | --- |
| Xóa resource đã bỏ khỏi Git khi sync | Prune và các sync option về prune | Chính sách giữ resource khi xóa Application |
| Xóa Application cùng resource | Resources finalizer và cascade | Cleanup mọi hạ tầng ngoài Kubernetes hoặc mọi resource lịch sử |
| Xóa Application nhưng giữ workload | Non-cascade | Bàn giao ownership cho một controller khác |
| Giữ một resource trong đợt xóa Application | `Delete=false` trên resource | Chống xóa trực tiếp hoặc xóa qua Namespace/owner |
| Giữ object khỏi prune | `Prune=false` | Giữ nó khi xóa Application |
| Chờ xác nhận trước cleanup resource | `Delete=confirm` | Backup dữ liệu hoặc quyền API bị hạn chế |

Ví dụ ConfigMap cần giữ khi xóa Application:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: retained-config
  namespace: lifecycle-lab
  annotations:
    argocd.argoproj.io/sync-options: Delete=false
data:
  retention: keep-after-application-delete
~~~

`Delete=false` và `Prune=false` phục vụ hai thời điểm khác nhau. Nếu chính sách cần cả hai, có thể khai báo chúng cùng trong annotation và kiểm chứng hành vi phù hợp. Với `Delete=confirm`, Argo CD có quy trình xác nhận xóa; thiếu xác nhận có thể là lý do cleanup đang chờ, không phải lỗi kết nối. [Sync Options về xóa và prune](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/).

Các option phải có mặt trên resource live đúng lúc controller đánh giá việc xóa. Thêm `Delete=false` vào Git nhưng chưa sync thành công rồi xóa Application không chứng minh chính sách giữ lại đã có hiệu lực.

### 4.1. Namespace và owner có thể tạo đường xóa khác

Giả sử một PVC có `Delete=false` nhưng Namespace chứa PVC cũng bị xóa. Annotation của Argo CD không ngăn namespace controller xử lý tài nguyên trong Namespace.

Tương tự, nếu một custom controller hoặc Kubernetes garbage collector xóa resource qua quan hệ owner, `Delete=false` không phải một luật cưỡng chế toàn cluster. Hãy xác định mọi đường xóa liên quan, không chỉ thao tác trực tiếp của Argo CD.

Trong namespace dùng chung, cần một chủ sở hữu rõ ràng cho Namespace. Không đưa Namespace dùng chung vào một Application rồi coi các annotation trên từng resource con là cơ chế bảo toàn toàn diện.

### 4.2. Dữ liệu có vòng đời riêng

Với PVC/PV, database operator, Service kiểu LoadBalancer hoặc custom resource tạo hạ tầng ngoài cluster, cần xem:

- Controller nào xử lý finalizer và cleanup.
- Dữ liệu hoặc tài nguyên bên ngoài có bị xóa theo resource không.
- Reclaim/retention policy của hệ thống liên quan.
- Backup/restore đã được kiểm chứng ở mức nào.
- Ai tiếp nhận resource cố ý giữ lại.

Không kết luận “Application đã xóa thành công nên dữ liệu đã dọn sạch”, cũng không kết luận “còn PVC nên dữ liệu chắc chắn an toàn”. Những kết luận đó cần bằng chứng từ lớp lưu trữ và controller cụ thể.

Mã cleanup của Argo CD còn có bộ lọc cho một số loại/trường hợp và quyền AppProject. Vì vậy từ “cascade” không nên được diễn giải thành lệnh quét xóa mọi thứ từng xuất hiện trong repository. Bản kê thực tế vẫn cần được đối chiếu sau thao tác.

## 5. Khi Application do tài nguyên khác sinh ra

### 5.1. Chuỗi ApplicationSet → Application → resource

ApplicationSet thường tạo Application với owner reference quay về ApplicationSet. Nếu Application có resources finalizer, việc ApplicationSet bị xóa có thể dẫn đến Application bị Kubernetes garbage collector xóa, rồi Argo CD tiếp tục xóa resource đã triển khai.

Cấu hình liên quan trên ApplicationSet:

~~~yaml
spec:
  syncPolicy:
    preserveResourcesOnDeletion: true
~~~

Đây là `ApplicationSet.spec.syncPolicy`, không phải `ApplicationSet.spec.template.spec.syncPolicy`. Tùy chọn này dùng cho chính sách giữ resource khi Application bị xóa, thông qua việc không thêm resources finalizer theo cơ chế ApplicationSet. Với Application đã tồn tại, phải đọc finalizer live và hành vi phiên bản trước khi xóa; không suy từ giá trị vừa sửa rằng mọi CR cũ đã thay đổi. [ApplicationSet Application Pruning & Resource Deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/).

Một thao tác orphan ở tầng ApplicationSet có thể giữ Application nhưng để nguyên resources finalizer trên chúng. Sau này xóa các Application đó vẫn có thể cascade xuống workload. Tách từng mối quan hệ khi lập kế hoạch:

~~~text
ApplicationSet bị xóa
    └─ Application có bị xóa theo ownerReference không?
        └─ Nếu có, resources finalizer của Application yêu cầu gì?
            └─ Resource đích còn finalizer/owner/retention nào?
~~~

Các chính sách hạn chế cập nhật hoặc xóa Application của ApplicationSet không nên được coi là cơ chế thay thế mọi quy tắc garbage collection khi ApplicationSet bị xóa.

### 5.2. App of Apps và Application bị tạo lại

Một Application cha có thể quản lý manifest Application con. Nếu xóa con khỏi Git và cha prune con, finalizer của con quyết định cleanup tiếp xuống workload.

Nếu bạn chỉ xóa live Application con nhưng nguồn của cha hoặc ApplicationSet vẫn tạo ra nó, con có thể được tạo lại. Cần thay đổi đúng nguồn sở hữu trong Git hoặc generator trước khi decommission.

Tắt auto-sync ở Application con không có nghĩa đã vô hiệu hóa resources finalizer. Tắt auto-sync cũng không phải cách ngăn một owner bên ngoài xóa Application CR. Đây là các hành vi khác nhau: cập nhật desired state, quản lý CR con và hoàn tất xóa.

## 6. Thực hành trên namespace riêng

### 6.1. Chuẩn bị

Lab giả định:

- Kubernetes context `lab-k8s` trỏ đến cluster thử nghiệm.
- Argo CD CLI context `lab-cd` đã đăng nhập.
- Argo CD ở namespace `argocd`.
- AppProject `default` của môi trường lab đã cho phép repository và destination này; nếu không, dùng AppProject lab đã được cấp quyền tương ứng.
- Application độc lập, không được ApplicationSet hoặc Application cha tái tạo.
- Không có hook, autosync hoặc sync option recreate trong Application lab.
- Git repository dùng được, URL và commit SHA sẽ được thay bằng giá trị thật.

Chỉ chạy các thao tác xóa dưới đây trong namespace lab chuyên dụng không chứa dữ liệu thật. Các đoạn lệnh là nội dung thực hành; chúng không phải lệnh cần chạy trên hệ thống đang phục vụ người dùng.

Tạo `lab-namespace.yaml`:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: lifecycle-lab
~~~

~~~powershell
kubectl --context lab-k8s apply -f lab-namespace.yaml
if ($LASTEXITCODE -ne 0) { throw 'Không tạo được namespace lab' }
~~~

Namespace này do người thiết lập lab quản lý, không nằm trong đường dẫn Git workload để tránh việc xóa Namespace làm nhiễu phép thử giữ ConfigMap.

### 6.2. Tạo hai ConfigMap trong Git

`lifecycle-demo/ordinary.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: ordinary-config
  namespace: lifecycle-lab
data:
  purpose: delete-with-application
~~~

`lifecycle-demo/retained.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: retained-config
  namespace: lifecycle-lab
  annotations:
    argocd.argoproj.io/sync-options: Delete=false
data:
  purpose: retain-after-application-delete
~~~

Commit, push và ghi SHA đầy đủ.

Tạo Application, thay URL repository và SHA:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: lifecycle-demo
  namespace: argocd
  finalizers:
    - resources-finalizer.argocd.argoproj.io
spec:
  project: default
  source:
    repoURL: https://github.com/YOUR_ORG/argocd-learning.git
    targetRevision: REPLACE_WITH_FULL_COMMIT_SHA
    path: lifecycle-demo
  destination:
    server: https://kubernetes.default.svc
    namespace: lifecycle-lab
~~~

Lưu Application ở file quản trị `lifecycle-application.yaml` ngoài đường dẫn workload. Apply và sync:

~~~powershell
kubectl --context lab-k8s apply -f lifecycle-application.yaml
if ($LASTEXITCODE -ne 0) { throw 'Tạo Application lab thất bại' }

argocd app sync lifecycle-demo --argocd-context lab-cd --prune=false --dry-run=false
if ($LASTEXITCODE -ne 0) { throw 'Sync lab thất bại' }
~~~

Đọc lại finalizer của Application và annotation `Delete=false` trên `retained-config`. Không dùng nội dung file local làm bằng chứng thay cho metadata live.

### 6.3. Chụp baseline bằng UID

~~~powershell
$rawMaps = kubectl --context lab-k8s -n lifecycle-lab get configmaps ordinary-config retained-config -o json
if ($LASTEXITCODE -ne 0) { throw 'Không đọc được baseline ConfigMap' }

$baselineMaps = $rawMaps | ConvertFrom-Json
$baseline = @(
    $baselineMaps.items | ForEach-Object {
        [PSCustomObject]@{
            Name = $_.metadata.name
            UID = $_.metadata.uid
            Finalizers = @($_.metadata.finalizers) -join ','
            DeleteOptions = $_.metadata.annotations.'argocd.argoproj.io/sync-options'
        }
    }
)
$baseline | Format-Table -AutoSize
if ($baseline.Count -ne 2) { throw 'Lab chưa có đủ hai ConfigMap' }

$ordinaryUid = ($baseline | Where-Object { $_.Name -eq 'ordinary-config' }).UID
$retainedUid = ($baseline | Where-Object { $_.Name -eq 'retained-config' }).UID
~~~

UID giúp chứng minh một object vẫn là lần tồn tại cũ, không chỉ là resource cùng tên vừa được tạo lại.

### 6.4. Tình huống A: giữ cả hai resource bằng non-cascade

~~~powershell
argocd app delete lifecycle-demo --argocd-context lab-cd --app-namespace argocd --cascade=false
if ($LASTEXITCODE -ne 0) { throw 'Yêu cầu non-cascade thất bại' }
~~~

Sau khi Application đã được xóa, kiểm tra bằng `--ignore-not-found`:

~~~powershell
$appRemaining = kubectl --context lab-k8s -n argocd get application lifecycle-demo --ignore-not-found -o name
if ($LASTEXITCODE -ne 0) { throw 'Không kiểm tra được Application' }
if ($appRemaining) { throw 'Application vẫn còn; đọc deletionTimestamp và finalizer' }

$rawKept = kubectl --context lab-k8s -n lifecycle-lab get configmaps ordinary-config retained-config -o json
if ($LASTEXITCODE -ne 0) { throw 'Không đọc được resource sau non-cascade' }

$kept = $rawKept | ConvertFrom-Json
if (($kept.items | Where-Object { $_.metadata.name -eq 'ordinary-config' }).metadata.uid -ne $ordinaryUid) {
    throw 'ordinary-config không còn đúng UID ban đầu'
}
if (($kept.items | Where-Object { $_.metadata.name -eq 'retained-config' }).metadata.uid -ne $retainedUid) {
    throw 'retained-config không còn đúng UID ban đầu'
}
~~~

Kỳ vọng là Application không còn, cả hai ConfigMap vẫn giữ UID cũ. `ordinary-config` được giữ vì non-cascade, dù nó không có `Delete=false`. Việc tồn tại của `retained-config` ở tình huống này chưa chứng minh riêng hiệu lực của `Delete=false`; cần tình huống B.

Nếu Application chưa biến mất ngay, đọc trạng thái thay vì coi lệnh đầu tiên đã hoàn tất toàn bộ vòng đời. Đừng gửi lại một lệnh cascade khác chỉ để “thử cho xong”.

### 6.5. Tình huống B: cascade và giữ một resource có Delete=false

Tạo lại Application từ cùng file, sync cùng revision và đọc lại metadata. Đây là một Application CR mới, còn các ConfigMap được tiếp nhận từ trạng thái live đã có trong lab. Không có một Application khác cùng quản lý các object này.

~~~powershell
kubectl --context lab-k8s apply -f lifecycle-application.yaml
if ($LASTEXITCODE -ne 0) { throw 'Tạo lại Application lab thất bại' }

argocd app sync lifecycle-demo --argocd-context lab-cd --prune=false --dry-run=false
if ($LASTEXITCODE -ne 0) { throw 'Sync lại lab thất bại' }
~~~

Kiểm tra `retained-config` vẫn có `Delete=false` rồi yêu cầu cascade foreground:

~~~powershell
argocd app delete lifecycle-demo --argocd-context lab-cd --app-namespace argocd --cascade=true --propagation-policy foreground
if ($LASTEXITCODE -ne 0) { throw 'Yêu cầu cascade thất bại' }
~~~

Quan sát đến khi Application bị xóa. Nếu còn, đọc `deletionTimestamp`, finalizer và điều kiện lỗi; không bỏ qua trạng thái đang chờ.

Kiểm chứng kết quả:

~~~powershell
$ordinaryRemaining = kubectl --context lab-k8s -n lifecycle-lab get configmap ordinary-config --ignore-not-found -o name
if ($LASTEXITCODE -ne 0) { throw 'Không kiểm tra được ordinary-config' }
if ($ordinaryRemaining) { throw 'ordinary-config vẫn còn; cleanup chưa kết thúc như dự kiến' }

$rawRetained = kubectl --context lab-k8s -n lifecycle-lab get configmap retained-config -o json
if ($LASTEXITCODE -ne 0) { throw 'retained-config đã mất hoặc không đọc được' }

$retained = $rawRetained | ConvertFrom-Json
if ($retained.metadata.uid -ne $retainedUid) { throw 'retained-config đổi UID' }
if ($retained.metadata.deletionTimestamp) { throw 'retained-config cũng đã nhận delete' }
~~~

Kỳ vọng:

| Object | Sau cascade foreground |
| --- | --- |
| Application `lifecycle-demo` | Bị xóa sau khi phần cleanup hoàn tất |
| ConfigMap `ordinary-config` | Bị xóa |
| ConfigMap `retained-config` | Còn, cùng UID baseline, không có deletionTimestamp |
| Namespace `lifecycle-lab` | Còn vì không thuộc Application |

Bài thử không dùng PVC để tránh kéo thêm cơ chế storage protection và reclaim policy vào việc quan sát finalizer cơ bản.

### 6.6. Tình huống C: tạo một finalizer giữ chờ có chủ đích

Phần này chỉ dùng ConfigMap của lab và một khóa giả đã biết trước. Không dùng quy trình này để bỏ finalizer của operator hoặc storage thật.

Sửa `ordinary.yaml` trong Git:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: ordinary-config
  namespace: lifecycle-lab
  finalizers:
    - learning.example.com/hold
data:
  purpose: observe-pending-deletion
~~~

Khóa giả không có controller cleanup. Nó cố ý giữ ConfigMap ở trạng thái pending deletion để bạn quan sát cơ chế.

Commit/push, cập nhật SHA trong file Application lab, tạo lại Application và sync. Xác nhận finalizer `learning.example.com/hold` đã có trên ConfigMap live trước khi xóa Application.

Yêu cầu cascade foreground giống tình huống B, không dùng `--wait` ở bước này để còn quan sát:

~~~powershell
argocd app delete lifecycle-demo --argocd-context lab-cd --app-namespace argocd --cascade=true --propagation-policy foreground
if ($LASTEXITCODE -ne 0) { throw 'Gửi yêu cầu xóa lab thất bại' }

kubectl --context lab-k8s -n argocd get application lifecycle-demo -o yaml
kubectl --context lab-k8s -n lifecycle-lab get configmap ordinary-config -o yaml
~~~

Sau khi controller xử lý yêu cầu, kỳ vọng:

- Application có `metadata.deletionTimestamp` và còn resources finalizer.
- `ordinary-config` có `metadata.deletionTimestamp` và còn `learning.example.com/hold`.
- `retained-config` vẫn được giữ theo `Delete=false`.
- Không có controller nào tự bỏ khóa giả; chờ thêm không giải quyết được nguyên nhân.

Đây là ví dụ Application đang chờ vì một điều kiện cleanup ở resource, không phải vì Argo CD cần bị restart.

### 6.7. Giải phóng đúng khóa giả trong lab

Vì khóa này do chính bài thử đặt ra và không có cleanup bên ngoài, bạn có thể chủ động bỏ riêng nó để hoàn tất lab.

Đọc lại object và lập JSON Patch có điều kiện:

~~~powershell
$rawBlocked = kubectl --context lab-k8s -n lifecycle-lab get configmap ordinary-config -o json
if ($LASTEXITCODE -ne 0) { throw 'Không đọc được ConfigMap đang chờ' }

$blocked = $rawBlocked | ConvertFrom-Json
if (-not $blocked.metadata.deletionTimestamp) { throw 'ConfigMap chưa ở trạng thái pending deletion' }

$finalizers = @($blocked.metadata.finalizers)
$holdIndex = [Array]::IndexOf($finalizers, 'learning.example.com/hold')
if ($holdIndex -lt 0) { throw 'Không có đúng khóa hold của lab' }

$patch = @(
    @{ op = 'test'; path = '/metadata/uid'; value = $blocked.metadata.uid }
    @{ op = 'test'; path = '/metadata/resourceVersion'; value = $blocked.metadata.resourceVersion }
    @{ op = 'test'; path = "/metadata/finalizers/$holdIndex"; value = 'learning.example.com/hold' }
    @{ op = 'remove'; path = "/metadata/finalizers/$holdIndex" }
)

$patchJson = ConvertTo-Json -InputObject $patch -Depth 6
[System.IO.File]::WriteAllText(
    (Join-Path (Get-Location) 'release-lab-hold.json'),
    $patchJson,
    (New-Object System.Text.UTF8Encoding($false))
)

kubectl --context lab-k8s -n lifecycle-lab patch configmap ordinary-config --type json --patch-file release-lab-hold.json
if ($LASTEXITCODE -ne 0) {
    throw 'Patch không được áp dụng; đọc lại object và xác định thay đổi trước khi thử tiếp'
}
~~~

Patch chỉ nhắm khóa giả và kiểm tra UID/resourceVersion để tránh sửa object hoặc phiên bản khác với thứ vừa đọc. Nếu có thay đổi đồng thời, patch có thể thất bại; đó là tín hiệu cần quan sát lại, không phải lý do thay bằng `finalizers: null`.

Sau khi bỏ khóa giả, ConfigMap đã có deletion timestamp sẽ bị xóa; Application có thể tiếp tục hoàn tất cleanup. Kiểm tra cả hai bằng `get --ignore-not-found`, đồng thời xác nhận `retained-config` còn đúng UID.

Cuối lab, bỏ khóa giả khỏi Git và xử lý resource cố ý giữ lại theo kế hoạch. Chỉ xóa Namespace sau khi kiểm kê mọi resource còn trong đó; xóa Namespace trước sẽ làm mất ý nghĩa phép thử retention.

## 7. Điều tra Application đang Terminating

### 7.1. Chụp trạng thái trước khi sửa

Ví dụ đọc Application:

~~~powershell
$rawApp = kubectl --context lab-k8s -n argocd get application lifecycle-demo -o json
if ($LASTEXITCODE -ne 0) { throw 'Không đọc được Application' }

$app = $rawApp | ConvertFrom-Json
[PSCustomObject]@{
    Name = $app.metadata.name
    UID = $app.metadata.uid
    DeletionTimestamp = $app.metadata.deletionTimestamp
    Finalizers = @($app.metadata.finalizers) -join ','
    Project = $app.spec.project
    DestinationServer = $app.spec.destination.server
    DestinationNamespace = $app.spec.destination.namespace
}
$app.status.conditions | Format-Table type, message -Wrap
~~~

Đọc resource còn lại ở cluster đích và ghi:

- Tọa độ, UID, deletion timestamp, finalizer.
- Owner references và resource phụ thuộc.
- Tracking/Application/installation liên quan.
- Annotation giữ lại hoặc yêu cầu xác nhận.
- Lỗi API và log của controller phụ trách.

`kubectl get all` không phải inventory đầy đủ: nó không bao gồm mọi ConfigMap, Secret, PVC và custom resource. Dùng danh sách đã chụp trước thao tác cùng tập resource mà Application quản lý, rồi truy vấn các loại còn thiếu.

### 7.2. Chẩn đoán theo lớp

| Quan sát | Khả năng cần kiểm tra | Cách tiến triển |
| --- | --- | --- |
| Application có deletionTimestamp nhưng controller không xử lý | Controller không chạy, không watch đúng namespace, đang bận hoặc lỗi | Khôi phục controller/phạm vi theo dõi và đọc log |
| Lỗi kết nối cluster đích | Endpoint, mạng, TLS, credential | Sửa đường truy cập và kiểm chứng bằng danh tính triển khai |
| Forbidden khi list/delete | Kubernetes RBAC, credential, impersonation nếu dùng | Cấp lại đúng quyền cần thiết theo phạm vi |
| Resource đã có deletionTimestamp và finalizer riêng | Operator/storage/cloud controller còn cleanup | Khôi phục controller sở hữu finalizer; xem trạng thái cleanup ngoài cluster |
| Resource yêu cầu Delete=confirm | Chưa hoàn tất quy trình phê duyệt xóa | Kiểm tra phạm vi rồi xác nhận theo quy trình của phiên bản |
| Resource cố ý Delete=false | Đây là retention có chủ đích | Ghi nhận người sở hữu mới; đừng coi là rác phải xóa |
| Một finalizer khác còn trên Application | Cleanup khác chưa xong | Xác định controller và trách nhiệm riêng |
| Application mới xuất hiện lại | AppSet, Application cha hoặc pipeline đang tái tạo | Sửa nguồn sở hữu trước khi xóa tiếp |

Không xóa cluster registration chỉ để gỡ kẹt. Mất thông tin cluster không phải bằng chứng cleanup hoàn tất; có phiên bản/nhánh xử lý có thể bỏ qua cleanup khi destination không còn xác định, để tài nguyên ở lại. Đọc release và trạng thái thật trước khi quyết định.

Không dùng một quyền `cluster-admin` cấp rộng như phản xạ đầu tiên. Lỗi cần được xác định là list, watch, delete hay patch trên loại resource nào, ở cluster/namespace nào.

### 7.3. Gỡ finalizer thủ công là nhận trách nhiệm cleanup

Trước khi bỏ khóa trong sự cố thực, cần có kết luận rõ:

1. Khóa thuộc controller nào và chờ công việc gì.
2. Công việc đã hoàn tất, có thể hoàn tất thủ công, hay được chấp nhận bỏ lại.
3. Những resource hoặc hạ tầng nào sẽ còn tồn tại khi Application biến mất.
4. Ai theo dõi và dọn phần còn lại.
5. Các tác nhân GitOps/pipeline khác có tạo lại object không.

Ưu tiên sửa controller, credential hoặc điều kiện đang chặn để controller tự hoàn tất. Nếu phải sửa metadata, nhắm đúng object/UID và đúng khóa, giữ các finalizer khác.

Đặc biệt, gỡ resources finalizer của Application không đồng nghĩa gỡ finalizer của resource đích. Hai thao tác có tác động khác nhau. Với resource đã nhận lệnh xóa, gỡ khóa của nó có thể cho phép object và tài nguyên ngoài cluster bị xóa ngay sau đó.

Các cờ `--force` hoặc `--grace-period=0` không phải giải pháp tổng quát cho nghĩa vụ cleanup do finalizer đại diện. Đừng biến một Application không còn trong UI thành tiêu chí duy nhất của “sự cố đã hết”.

## 8. Lập kế hoạch decommission có thể kiểm chứng

Trước một đợt xóa có chủ đích, ghi rõ kết quả muốn đạt:

~~~text
Application cần xóa:
  tên, namespace, UID, Argo CD instance

Nguồn tạo Application:
  manifest độc lập / App of Apps / ApplicationSet / pipeline

Resource cần xóa:
  danh sách tọa độ và phạm vi

Resource cần giữ:
  lý do, annotation/policy, chủ sở hữu tiếp nhận

Cách xóa:
  cascade foreground / cascade background / non-cascade

Điều kiện hoàn tất:
  Application, resource, dependent và hạ tầng bên ngoài

Phần tồn dư:
  ai xử lý và cách theo dõi
~~~

Trình tự thường phù hợp:

1. Loại bỏ nguy cơ Application bị tạo lại từ nguồn sở hữu.
2. Chụp inventory và kiểm tra chính sách giữ/xóa live.
3. Kiểm tra controller và credential cần cho cleanup còn hoạt động.
4. Gửi đúng một lựa chọn xóa đã xác định.
5. Quan sát Application và resource đích, bao gồm finalizer.
6. Xử lý blocker theo chủ sở hữu controller.
7. Đối chiếu resource đã xóa, resource giữ lại và hạ tầng ngoài cluster.
8. Chỉ tháo credential/controller không còn cần sau khi cleanup đã được xác minh.

Không gỡ Argo CD controller trước rồi mới mong resources finalizer của Application được xử lý. Nếu đang tháo chính nền tảng GitOps, thứ tự decommission phải giữ thành phần thực hiện cleanup hoạt động cho đến khi phần việc của nó kết thúc.

Một lần cascade không có rollback tự động. Nếu đã xóa workload, việc khôi phục phải dựa trên nguồn desired state, dữ liệu và runbook phục hồi; bỏ deletion timestamp là cách không hợp lệ.

## 9. Câu hỏi tự kiểm tra

**Application có resources finalizer nhưng auto-sync đang tắt. Xóa Application có cascade không?**

Có thể có. Auto-sync điều khiển tự đồng bộ desired state; resources finalizer điều khiển cleanup khi Application bị xóa. Hai cơ chế độc lập về mục đích.

**Dùng kubectl delete Application --cascade=orphan là đủ giữ workload?**

Không thể kết luận như vậy. Cờ này điều khiển Kubernetes garbage collection, còn finalizer Argo CD vẫn có thể yêu cầu cleanup resource.

**Chọn background có bỏ qua finalizer của PVC hoặc custom resource không?**

Không. Background không vô hiệu hóa trách nhiệm cleanup của controller khác. Cần kiểm chứng resource và dependent thực tế, kể cả khi Application đã mất.

**Có Prune=false trên PVC thì xóa Application sẽ giữ PVC?**

Chưa đủ. Cần chính sách xóa Application như `Delete=false` hoặc non-cascade, đồng thời xét Namespace, owner, storage policy và các đường xóa khác.

**Application đang Terminating có thể chuyển lại thành hoạt động bằng cách bỏ deletionTimestamp không?**

Không. Yêu cầu xóa không được hủy bằng cách sửa timestamp. Cần hoàn tất hoặc xử lý có chủ đích phần cleanup; việc tạo lại là một vòng đời object mới.

**Một ConfigMap còn sau non-cascade có chứng minh Delete=false hoạt động không?**

Không. Non-cascade giữ resource theo lựa chọn xóa Application. Muốn kiểm chứng retention theo resource cần một phép thử cascade với tập tài nguyên đã xác định.

**Xóa ApplicationSet theo orphan rồi xóa từng Application có luôn giữ workload không?**

Không. Các Application được giữ vẫn có thể có resources finalizer. Phải đọc và quản lý chính sách ở tầng Application trước khi xóa chúng.

## 10. Tiêu chí hoàn thành

Bạn hoàn thành bài khi:

- Đọc được resources finalizer, deletionTimestamp và nguồn sở hữu của Application.
- Chọn được cascade hoặc non-cascade theo kết quả cần đạt.
- Phân biệt propagation policy của resource với việc bỏ cleanup finalizer.
- Chứng minh lab non-cascade giữ cả hai ConfigMap bằng UID.
- Chứng minh lab cascade xóa ConfigMap thường và giữ ConfigMap có `Delete=false`.
- Quan sát được chuỗi chờ do khóa giả trong lab và giải phóng đúng khóa đó.
- Lập được hướng điều tra blocker mà không xóa toàn bộ finalizer.
- Kiểm kê được phần resource cố ý giữ và người tiếp nhận trách nhiệm.

Quản lý vòng đời bằng GitOps cần làm rõ cả lúc tạo lẫn lúc kết thúc ứng dụng. Resources finalizer nối vòng đời Application với việc cleanup resource; cách xóa và bằng chứng sau xóa quyết định việc kết thúc đó có đúng ý định hay không.
