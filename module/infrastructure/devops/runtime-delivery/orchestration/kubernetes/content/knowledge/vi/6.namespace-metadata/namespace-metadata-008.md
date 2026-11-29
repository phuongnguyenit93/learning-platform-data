# Xóa namespace và xử lý tài nguyên hoặc finalizer còn tồn đọng

## 1. Vì sao xóa namespace không phải lúc nào cũng hoàn tất ngay?

`Namespace` là ranh giới tổ chức các **tài nguyên có phạm vi namespace** trong Kubernetes, chẳng hạn Pod, Deployment, Service, ConfigMap, Secret, Role và PersistentVolumeClaim. Một namespace thường được dùng để tách workload giữa môi trường thử nghiệm, nhóm hoặc ứng dụng. Khi xóa namespace, người vận hành kỳ vọng các tài nguyên bên trong cũng được dọn. Nhưng một lệnh:

```bash
kubectl --context LAB_CONTEXT delete namespace TEN_NAMESPACE
```

có thể tiếp tục chờ, hoặc namespace vẫn xuất hiện ở trạng thái `Terminating` sau khi lệnh xóa được chấp nhận. Điều này **không nhất thiết có nghĩa API server không nhận lệnh**. Kubernetes cần hoàn tất nhiều bước: tìm tất cả loại tài nguyên bên trong, xóa chúng, chờ các controller dọn phụ thuộc/finalizer rồi mới kết thúc chính namespace.

Bài thuộc chương **Namespace và metadata** của mô-đun **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**, nơi người học vận hành Pod, Deployment, Service, networking, lưu trữ, scheduling, RBAC và autoscaling theo nguyên tắc **trạng thái mong muốn**. Nắm cơ chế xóa namespace giúp bạn dọn môi trường sau triển khai, xử lý workload mắc kẹt và tránh để lại ổ đĩa, load balancer hay dữ liệu ngoài cluster.

Sau khi học, bạn cần:

1. Giải thích luồng xóa namespace và mối quan hệ giữa namespace controller, garbage collector, finalizer và các controller quản lý tài nguyên.
2. Đọc `metadata.deletionTimestamp`, `spec.finalizers` và `status.conditions` của namespace để xác định lý do chờ xóa.
3. Phân loại nguyên nhân: tài nguyên con còn tồn tại, finalizer của tài nguyên con, API discovery lỗi, admission/webhook/RBAC hoặc controller bên ngoài không hoàn tất cleanup.
4. Thực hành tạo namespace thử nghiệm bị giữ lại bởi một finalizer, xử lý đúng tài nguyên gây tắc và xác nhận namespace được xóa.
5. Biết khi nào **không** nên ép xóa/finalize namespace và cách kiểm kê tài nguyên ngoài Kubernetes.

## 2. Kubernetes thực sự làm gì khi nhận lệnh xóa?

Lệnh `kubectl delete namespace` gửi yêu cầu đến Kubernetes API. Thông thường quy trình diễn ra như sau:

1. **Đánh dấu đang xóa:** API server ghi `metadata.deletionTimestamp` vào namespace; khi namespace đang được xóa, việc **tạo tài nguyên namespaced mới** trong đó bị chặn theo cơ chế admission mặc định.
2. **Khám phá loại tài nguyên:** namespace controller tra cứu các API resource có phạm vi namespace mà cluster đang cung cấp, kể cả nhiều CustomResourceDefinition (CRD).
3. **Dọn nội dung:** controller yêu cầu xóa các tài nguyên trong namespace. Tài nguyên có finalizer hoặc phụ thuộc chưa hoàn thành có thể vẫn hiện diện.
4. **Chờ điều kiện hoàn tất:** controller kiểm tra liệu còn resource, finalizer, hoặc lỗi discovery/deletion không.
5. **Finalize namespace:** khi namespace đã được dọn đầy đủ, controller loại bỏ finalizer hệ thống trong `spec.finalizers`; API server có thể xóa hoàn toàn bản ghi namespace.

```mermaid
flowchart TD
    A["kubectl delete namespace"] --> B["API server đặt deletionTimestamp"]
    B --> C["Namespace controller khám phá namespaced APIs"]
    C --> D{"Discovery thành công?"}
    D -->|Không| E["Namespace chờ; điều tra APIService/CRD"]
    D -->|Có| F["Yêu cầu xóa tài nguyên bên trong"]
    F --> G{"Còn resource hoặc finalizer?"}
    G -->|Có| H["Controller liên quan dọn phụ thuộc, gỡ finalizer"]
    H --> G
    G -->|Không| I["Namespace controller hoàn tất spec.finalizers"]
    I --> J["Namespace biến mất khỏi API"]
```

Sơ đồ mô tả một luồng phổ biến. Quá trình còn phụ thuộc phiên bản Kubernetes, API đang đăng ký và controller thực tế. Một namespace có thể vừa gặp lỗi discovery vừa còn tài nguyên chưa xóa; khi đó cần xử lý **tất cả** nguyên nhân cản trở.

### “Terminating” nói lên điều gì?

Khi `kubectl get namespaces` hiển thị một namespace `Terminating`, thông thường có yêu cầu xóa đang chờ hoàn tất. Kiểm tra thông tin thật thay vì kết luận chỉ dựa vào cột `STATUS`:

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT get namespace TEN_NAMESPACE -o yaml
kubectl --context LAB_CONTEXT describe namespace TEN_NAMESPACE
```

**`LAB_CONTEXT` và `TEN_NAMESPACE` là giá trị minh họa**. Phải thay bằng context và namespace thực tế đã xác minh. Các lệnh `get`, `describe` là bước đọc trước khi can thiệp; không thực hiện thao tác xóa trên cụm sản xuất chỉ để thử hướng dẫn.

| Dữ liệu cần quan sát | Ý nghĩa |
| --- | --- |
| `metadata.deletionTimestamp` | Thời điểm yêu cầu xóa đã bắt đầu; không thể “hủy” yêu cầu bằng cách gỡ trường này |
| `status.phase: Terminating` | Trạng thái namespace được báo cáo đang trong quá trình xóa |
| `spec.finalizers` | Finalizer của namespace, thường có `kubernetes` cho luồng namespace controller |
| `status.conditions` | Gợi ý discovery, deletion, nội dung hoặc finalizer nào chưa hoàn thành |
| Các đối tượng còn trong namespace | Bằng chứng thực tế rằng bước xóa nội dung chưa xong |

**Điểm quan trọng:** `spec.finalizers` của **Namespace** khác với `metadata.finalizers` của các Pod, PVC, Service hay custom resource bên trong. Đừng gỡ `spec.finalizers` chỉ vì thấy chuỗi `kubernetes`; đây thường là chốt bảo vệ để namespace controller dọn nội dung xong.

## 3. Những gì bị xóa theo namespace và những gì có thể còn lại

Namespace deletion nhắm tới các tài nguyên **namespaced**. Nó không mang ý nghĩa xóa mọi thứ có liên quan logic đến ứng dụng, vì nhiều tài nguyên ở phạm vi cluster hoặc nằm ngoài Kubernetes.

| Loại | Ví dụ | Khi xóa namespace |
| --- | --- | --- |
| Tài nguyên namespaced | Pod, Deployment, ReplicaSet, Service, ConfigMap, Secret, Job, Role, RoleBinding, PVC | Được namespace controller yêu cầu xóa, có thể bị chặn bởi finalizer/phụ thuộc |
| Custom resource namespaced | CR của operator, ví dụ `Database` nếu CRD khai báo scope Namespaced | Cũng cần được khám phá và xóa; finalizer của operator có thể giữ CR lại |
| Tài nguyên cluster-scoped | Node, PersistentVolume, ClusterRole, ClusterRoleBinding, StorageClass, CRD | **Không tự động bị xóa** chỉ vì namespace biến mất |
| Tài nguyên ngoài API Kubernetes | Cloud disk, load balancer, địa chỉ IP, DNS, tài khoản dịch vụ ngoài, bản backup | Phụ thuộc controller, reclaim policy và cơ chế cleanup riêng; có thể còn lại và phát sinh chi phí |

Ví dụ: PVC là tài nguyên namespaced nhưng PV là tài nguyên cluster-scoped. Khi xóa PVC, số phận ổ đĩa phụ thuộc `PersistentVolume.reclaimPolicy` và trình provisioner/CSI. Với `Retain`, PV/dữ liệu backend có thể còn lại theo chủ đích; với `Delete`, controller/CSI phải thực hiện cleanup thành công mới kỳ vọng ổ đĩa biến mất. Tương tự, xóa Service kiểu `LoadBalancer` có thể cần cloud controller thu hồi hạ tầng ngoài cluster.

### Vì sao `kubectl get all` chưa đủ?

```bash
kubectl --context LAB_CONTEXT -n TEN_NAMESPACE get all
```

Lệnh này tiện để nhìn nhiều workload phổ biến nhưng tên `all` **không bao gồm toàn bộ loại resource**: Secret, ConfigMap, nhiều CRD, PVC và những tài nguyên khác có thể không nằm trong tập kết quả. Một namespace có thể trông “rỗng” với `get all` nhưng namespace controller vẫn tìm thấy đối tượng khác.

Để xem cluster hiện cung cấp những loại API namespaced nào:

```bash
kubectl --context LAB_CONTEXT api-resources --namespaced=true --verbs=list -o name
```

Sau đó truy vấn **đúng resource** đang nghi ngờ hoặc kiểm kê bằng script có kiểm soát. Ví dụ đọc các nhóm tài nguyên quen thuộc:

```bash
kubectl --context LAB_CONTEXT -n TEN_NAMESPACE get pods,deployments,services,configmaps,secrets,persistentvolumeclaims --ignore-not-found
kubectl --context LAB_CONTEXT -n TEN_NAMESPACE get jobs,cronjobs,roles,rolebindings --ignore-not-found
```

Nếu `api-resources` hoặc `get` cho một API lỗi, đó **cũng là bằng chứng cần điều tra**, không nên chỉ bỏ qua tài nguyên ấy và xem namespace đã sạch.

## 4. Đọc `Namespace.status.conditions` để khoanh vùng nguyên nhân

Trong nhiều phiên bản Kubernetes, `kubectl describe namespace TEN_NAMESPACE` hoặc `get namespace -o yaml` có thể hiển thị các condition sau. Tên condition và thông điệp thực tế có thể khác theo phiên bản hoặc tình trạng cụm.

| Condition thường gặp | Ý nghĩa khi báo lỗi/chưa hoàn tất | Việc cần kiểm tra |
| --- | --- | --- |
| `NamespaceDeletionDiscoveryFailure` | Không khám phá đầy đủ một hay nhiều API resource | APIService, aggregated API server, discovery endpoint, CRD |
| `NamespaceDeletionGroupVersionParsingFailure` | Không phân tích được thông tin group/version trả về | Group/version API hoặc discovery không nhất quán |
| `NamespaceDeletionContentFailure` | Namespace controller không xóa được một phần nội dung | RBAC, admission webhook, lỗi API, tình trạng controller |
| `NamespaceContentRemaining` | Vẫn còn tài nguyên trong namespace | Liệt kê đầy đủ loại resource đang tồn tại |
| `NamespaceFinalizersRemaining` | Tài nguyên con còn finalizer chưa được gỡ | Xác định key finalizer và controller có trách nhiệm |

Ví dụ **đầu ra minh họa**, không phải trạng thái cố định của mọi cluster:

```yaml
status:
  phase: Terminating
  conditions:
    - type: NamespaceContentRemaining
      status: "True"
      reason: SomeResourcesRemain
      message: "Some resources are remaining: configmaps. has 1 resource instances"
    - type: NamespaceFinalizersRemaining
      status: "True"
      reason: SomeFinalizersRemain
      message: "Some content in the namespace has finalizers remaining"
```

Khi đọc, xét **`type`, `status`, `reason`, `message` và thời điểm chuyển trạng thái**. Với condition có tên `Failure` hoặc `Remaining`, `status: "True"` thường báo vấn đề tồn tại; `False` có thể là controller đã xác nhận không có lỗi/không còn nội dung theo loại condition đó. Đừng suy luận chỉ từ một dòng thông báo cũ; đối chiếu với việc liệt kê resource và log của controller.

## 5. Finalizer của resource con và finalizer của Namespace

### 5.1. Finalizer của tài nguyên con

`metadata.finalizers` là danh sách khóa yêu cầu công việc dọn dẹp hoàn tất trước khi tài nguyên được xóa. API server chỉ giữ đối tượng; **controller sở hữu khóa** cần thực hiện công việc dọn và gỡ khóa của mình.

Ví dụ một ConfigMap lab:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: hold-demo
  namespace: ns-finalizer-lab
  finalizers:
    - training.example.com/hold
data:
  reason: "Minh hoa tai nguyen cho xoa"
```

Khóa `training.example.com/hold` là một finalizer giả định **không có controller**. Nếu namespace bị xóa, namespace controller gửi yêu cầu xóa ConfigMap, nhưng ConfigMap vẫn có `deletionTimestamp` và còn khóa, nên nó chưa biến mất. Namespace vì vậy có thể chờ xóa.

Các finalizer có ý nghĩa thực tế khác:

- `kubernetes.io/pvc-protection`: PVC còn được Pod sử dụng có thể phải chờ trước khi xóa hẳn.
- `kubernetes.io/pv-protection` và finalizer của provisioner/CSI: liên quan vòng đời PV, tình trạng bind và cleanup lưu trữ.
- `service.kubernetes.io/load-balancer-cleanup`: với tích hợp hỗ trợ, giúp tránh bỏ lại load balancer ngoài cluster.
- Finalizer do operator tự đặt, ví dụ `operator.example.com/cleanup`: có thể bảo đảm dọn database, DNS, tài nguyên cloud hoặc tài khoản trước khi xóa CR.

Trong các trường hợp thực, gỡ khóa bằng tay khi controller chưa cleanup có thể để lại resource mồ côi, dữ liệu hoặc chi phí. **Không coi finalizer là trường metadata thừa.**

### 5.2. Finalizer của Namespace

Một Namespace thường chứa:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: ns-finalizer-lab
spec:
  finalizers:
    - kubernetes
```

Finalizer trong `spec.finalizers` là một phần luồng xóa namespace; namespace controller bỏ nó khi đã dọn các namespaced resource và xác minh đủ điều kiện. Namespace có **API phụ `/finalize`** dùng cho thao tác finalization đặc biệt.

Không thể dùng `kubectl patch configmap ... metadata.finalizers` để thay thế cho cơ chế `/finalize` của Namespace, và cũng không nên sửa `spec.finalizers` để bỏ qua resource con đang mắc kẹt.

### 5.3. Phân biệt garbage collection và finalizer

Quan hệ `ownerReferences` và garbage collector quyết định cách xóa tài nguyên phụ thuộc; `propagationPolicy: Foreground` có thể khiến chủ sở hữu chờ dependent biến mất. Finalizer lại là hàng rào cụ thể của từng tài nguyên để công việc dọn dẹp có thể kết thúc trước khi đối tượng mất khỏi API. Hai cơ chế có thể tương tác: dependent đang chờ finalizer sẽ làm quá trình xóa chủ sở hữu hoặc namespace kéo dài.

Một Pod hiện `Terminating` cũng có thể chờ grace period, kubelet hoặc volume unmount mà không có finalizer. Luôn kiểm tra `metadata.finalizers` và Events, không mặc định mọi tình huống chờ xóa đều cần patch.

## 6. Thực hành an toàn: tạo namespace bị kẹt có chủ đích rồi xử lý

**Mục tiêu:** nhìn thấy namespace `Terminating` do một ConfigMap còn finalizer, gỡ đúng khóa giả định sau khi xác minh không có tài nguyên ngoài Kubernetes, rồi để namespace controller tự hoàn tất.

Chỉ làm trên **cluster thử nghiệm** như kind/minikube, có quyền tạo/xóa namespace và ConfigMap. Không dùng namespace đang chạy workload chung hoặc production. Trong các lệnh sau, thay `LAB_CONTEXT` bằng context lab thực tế sau khi xem `kubectl config get-contexts`.

### Bước 1 — Xác minh context và tạo namespace riêng

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT cluster-info
kubectl --context LAB_CONTEXT create namespace ns-finalizer-lab
kubectl --context LAB_CONTEXT get namespace ns-finalizer-lab -o yaml
```

Quan sát `status.phase: Active` và `spec.finalizers` nếu có trong output. Nếu namespace đã tồn tại, **không tiếp tục xóa** trước khi biết nó thuộc ai; chọn lab namespace riêng sau khi kiểm tra chủ sở hữu.

### Bước 2 — Tạo ConfigMap có finalizer giả định

Lưu đoạn sau thành `hold-demo.yaml` trên **máy thực hành**:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: hold-demo
  namespace: ns-finalizer-lab
  finalizers:
    - training.example.com/hold
data:
  purpose: "namespace finalizer demonstration"
```

Áp dụng và kiểm tra:

```bash
kubectl --context LAB_CONTEXT apply -f hold-demo.yaml
kubectl --context LAB_CONTEXT -n ns-finalizer-lab get configmap hold-demo -o yaml
```

**Kỳ vọng:** ConfigMap tồn tại, có `metadata.finalizers: [training.example.com/hold]` và chưa có `deletionTimestamp`.

### Bước 3 — Yêu cầu xóa namespace, không chờ client

```bash
kubectl --context LAB_CONTEXT delete namespace ns-finalizer-lab --wait=false
kubectl --context LAB_CONTEXT get namespace ns-finalizer-lab -o yaml
kubectl --context LAB_CONTEXT describe namespace ns-finalizer-lab
kubectl --context LAB_CONTEXT -n ns-finalizer-lab get configmap hold-demo -o yaml
```

**Kỳ vọng:** namespace có `deletionTimestamp`, thông thường hiển thị `Terminating`. Namespace controller đã yêu cầu xóa ConfigMap, nên ConfigMap có thể mang `deletionTimestamp` nhưng vẫn còn `training.example.com/hold`; namespace controller không tự xóa khóa lạ này. Tùy thời điểm, `status.conditions` có thể báo `NamespaceContentRemaining` hoặc `NamespaceFinalizersRemaining`.

Vì lệnh có `--wait=false`, CLI trả quyền điều khiển ngay sau khi gửi yêu cầu; **cờ này không vượt qua finalizer**. Nếu dữ liệu điều kiện chưa cập nhật tức thì, kiểm tra lại bằng `get` hoặc `describe` sau khi controller reconcile.

### Bước 4 — Thực hiện cleanup giả định và gỡ đúng finalizer

Trong lab, ConfigMap chỉ chứa một chuỗi `data`, không tạo cloud resource, volume hoặc phụ thuộc ngoài. Ta có thể đóng vai controller và gỡ khóa:

```bash
kubectl --context LAB_CONTEXT -n ns-finalizer-lab edit configmap hold-demo
```

Trong trình biên tập, chỉ xóa dòng `training.example.com/hold` của `metadata.finalizers` (hoặc bỏ trường `metadata.finalizers` nếu danh sách chỉ có khóa đó), lưu rồi thoát. **Không** sửa finalizer của Namespace.

Nếu sử dụng Bash hoặc shell xử lý chuỗi JSON tương thích Bash, lệnh tương đương với **trường hợp chỉ có một finalizer của lab**:

```bash
kubectl --context LAB_CONTEXT -n ns-finalizer-lab patch configmap hold-demo --type=merge -p '{"metadata":{"finalizers":[]}}'
```

Trong PowerShell, cách escape chuỗi JSON khi truyền cho chương trình ngoài có thể khác giữa phiên bản; dùng `kubectl edit` để tránh lỗi trích dẫn. Khi gỡ khóa của ConfigMap, API server có thể xóa hẳn nó vì đã có yêu cầu delete. Namespace controller ở vòng reconcile sau sẽ có cơ hội hoàn tất.

### Bước 5 — Xác minh namespace đã biến mất

```bash
kubectl --context LAB_CONTEXT wait --for=delete namespace/ns-finalizer-lab --timeout=120s
kubectl --context LAB_CONTEXT get namespace ns-finalizer-lab
```

**Kỳ vọng:** `kubectl wait` hoàn tất và `get` trả `NotFound`. `NotFound` ở bước này là tín hiệu thành công: namespace đã được xóa khỏi Kubernetes API.

Nếu `wait` quá thời gian, không ép finalizer. Lặp lại các bước quan sát ở mục 7 để xem còn API discovery lỗi hay tài nguyên khác. Sau khi namespace đã biến mất, file `hold-demo.yaml` trên máy local có thể xóa theo quy trình dọn lab, nhưng không cần tác động cluster thêm.

## 7. Runbook chẩn đoán namespace đang `Terminating`

Khi gặp một namespace thực tế không xóa được, **ưu tiên nguyên nhân trước, thao tác sau**. Quy trình dưới đây dùng lệnh đọc; ví dụ giả định namespace `TEN_NAMESPACE` và context `LAB_CONTEXT` đã xác minh.

### 7.1. Thu thập thông tin API và condition

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT get namespace TEN_NAMESPACE -o yaml
kubectl --context LAB_CONTEXT describe namespace TEN_NAMESPACE
kubectl --context LAB_CONTEXT get events -n TEN_NAMESPACE --sort-by=.metadata.creationTimestamp
```

Từ `metadata` và `status`, ghi lại `deletionTimestamp`, `spec.finalizers`, danh sách conditions và message. Nếu namespace chưa có `deletionTimestamp`, xác minh lệnh xóa đã thực sự được gửi đến đúng cluster; đừng tự “sửa” finalizer.

### 7.2. Xem còn resource namespaced nào

```bash
kubectl --context LAB_CONTEXT api-resources --namespaced=true --verbs=list -o name
kubectl --context LAB_CONTEXT -n TEN_NAMESPACE get all
kubectl --context LAB_CONTEXT -n TEN_NAMESPACE get configmaps,secrets,persistentvolumeclaims,roles,rolebindings --ignore-not-found
```

Danh sách `get all` và lệnh nhóm resource chỉ là **bước sàng lọc**, không chứng minh namespace hoàn toàn rỗng. Với cluster có CRD, phải liệt kê cả các loại custom resource namespaced đang tồn tại. Ví dụ, sau khi `api-resources` cho biết tên resource `widgets.example.com`:

```bash
kubectl --context LAB_CONTEXT -n TEN_NAMESPACE get widgets.example.com
```

`widgets.example.com` chỉ là **tên giả định**, thay bằng resource thực tế trong discovery. Các API bị lỗi khi liệt kê phải được điều tra, bởi namespace controller cũng có thể không khám phá đủ tài nguyên đó.

Để xem finalizer của một resource cụ thể:

```bash
kubectl --context LAB_CONTEXT -n TEN_NAMESPACE get pvc TEN_PVC -o yaml
kubectl --context LAB_CONTEXT -n TEN_NAMESPACE describe pvc TEN_PVC
```

Nếu namespace không có PVC, thay bằng loại tài nguyên thực sự tồn đọng. Kiểm tra `metadata.finalizers`, `ownerReferences`, Events và `status` để biết controller nào chờ thao tác dọn.

### 7.3. Kiểm tra lỗi discovery và API mở rộng

Nếu `NamespaceDeletionDiscoveryFailure=True` hoặc nhận lỗi như không thể liệt kê API resource:

```bash
kubectl --context LAB_CONTEXT get apiservices
kubectl --context LAB_CONTEXT get crds
kubectl --context LAB_CONTEXT api-resources --namespaced=true -o name
```

Với APIService nào có trạng thái `Available=False`, dùng `kubectl describe apiservice TEN_APISERVICE` và kiểm tra Service, Pod, TLS, network hoặc endpoint của aggregated API server. Với CRD, kiểm tra tình trạng phục vụ API và controller liên quan. **Không xóa bừa APIService/CRD** để làm namespace biến mất: thao tác đó có thể ảnh hưởng toàn cluster và che mất resource cần cleanup.

Nếu một admission webhook cản trở deletion, xem thông báo lỗi của API server/controller và trạng thái webhook/service; khôi phục endpoint hoặc sửa policy theo quy trình quản trị. Việc vô hiệu webhook diện rộng chỉ để xóa namespace có thể tạo lỗ hổng kiểm soát cho workload khác.

### 7.4. Kiểm tra finalizer, controller và quyền

| Dấu hiệu | Controller/phụ thuộc cần kiểm tra | Hướng xử lý ưu tiên |
| --- | --- | --- |
| Custom resource có finalizer operator | Deployment/Pod operator, log lỗi, API ngoài, RBAC | Khôi phục operator hoặc sửa lỗi cleanup; gỡ finalizer chỉ sau khi dọn phụ thuộc |
| PVC còn `kubernetes.io/pvc-protection` | Pod sử dụng PVC, trạng thái Pod, VolumeAttachment, PV/CSI | Tháo phụ thuộc theo kế hoạch bảo vệ dữ liệu; chờ controller xóa |
| PV/volume hoặc CSI cleanup lỗi | StorageClass, reclaim policy, CSI controller và cloud disk | Kiểm tra lưu trữ backend, quyền, topology và kết quả xóa thực |
| Service `LoadBalancer` chờ finalizer | Cloud controller, LoadBalancer ngoài cloud, IAM/quota | Khôi phục quyền/kết nối rồi để controller thu hồi tài nguyên |
| Workload có `ownerReferences` và foreground deletion | Dependent object, garbage collector và finalizer con | Xử lý dependent còn kẹt trước |
| Không còn resource nhưng discovery lỗi | APIService/CRD/aggregated API | Khôi phục discovery, rồi để namespace controller reconcile |
| Pod còn `Terminating` nhưng không có finalizer | Node, kubelet, grace period, volume unmount | Xử lý quá trình dừng Pod; không patch finalizer không tồn tại |

Kiểm tra RBAC theo danh tính đang dùng, chỉ để xác định quyền:

```bash
kubectl --context LAB_CONTEXT auth can-i delete pods -n TEN_NAMESPACE
kubectl --context LAB_CONTEXT auth can-i patch configmaps -n TEN_NAMESPACE
kubectl --context LAB_CONTEXT auth can-i get namespaces
```

Nếu log controller báo `Forbidden`, cần kiểm tra **ServiceAccount của controller** có quyền tương ứng, không suy ra từ quyền của người đang đăng nhập. Các controller tích hợp cloud có thể còn cần IAM/quyền API của nhà cung cấp và kết nối mạng ngoài cluster.

## 8. Các tình huống vận hành thường gặp

### Tình huống A — Xóa namespace nhưng PVC và dữ liệu vẫn còn

Giả sử một namespace dùng StatefulSet và PVC. Namespace controller yêu cầu xóa workload/PVC; PVC đang được Pod sử dụng hoặc PV có cleanup CSI chưa xong. Nếu xóa ngay finalizer của PVC/PV, volume có thể bị bỏ lại hoặc trạng thái API không phản ánh ổ đĩa thực tế.

**Cách tiếp cận:** đọc `describe pod/pvc/pv`, kiểm tra consumer, trạng thái workload, storage controller, `reclaimPolicy` và dữ liệu cần sao lưu; thực hiện quy trình ngắt dịch vụ/tháo volume; xác nhận backend theo ý định giữ hay xóa dữ liệu trước khi tiếp tục.

### Tình huống B — LoadBalancer vẫn phát sinh phí

Namespace chứa Service kiểu `LoadBalancer` và Service đã được đánh dấu xóa. Cloud controller không đủ quyền thu hồi load balancer, nên Service giữ finalizer cleanup.

**Cách tiếp cận:** đối chiếu IP/LB thực tế trong cloud, khôi phục IAM/network/controller để xóa đúng hạ tầng, xác nhận LB đã biến mất, rồi chờ Service và namespace hoàn tất. Gỡ finalizer trước cleanup có thể để lại LB mồ côi tiếp tục mở cổng hoặc tính phí.

### Tình huống C — Gỡ operator quá sớm

Custom resource còn finalizer của operator nhưng Deployment operator đã bị xóa khi dọn môi trường. Không có controller nào xóa tài nguyên ngoài cluster.

**Cách tiếp cận:** nếu khả thi, khôi phục operator phiên bản tương thích và quyền cần thiết ở một namespace còn hoạt động, kiểm tra cleanup theo hướng dẫn operator; chỉ xử lý thủ công sau khi đã kiểm kê toàn bộ phụ thuộc.

### Tình huống D — Namespace trông rỗng nhưng vẫn `Terminating`

`kubectl get all` không trả resource nào, nhưng `status.conditions` cho biết `NamespaceContentRemaining=True` hoặc `NamespaceDeletionDiscoveryFailure=True`.

**Cách tiếp cận:** xem các loại namespaced resource ngoài tập `all`, bao gồm Secret, PVC, RoleBinding và CR; kiểm tra APIService/CRD lỗi; đọc message của condition. Không kết luận namespace “sạch” chỉ từ một lệnh `get all`.

### Tình huống E — Namespace đã mất nhưng PV hoặc cloud resource còn lại

Namespace bị xóa thành công nhưng PV `Retain`, ổ đĩa, DNS hoặc tài nguyên bên ngoài chưa được thu hồi. Namespace deletion không phải hệ thống quản lý vòng đời cho mọi resource ngoài cluster.

**Cách tiếp cận:** kiểm kê resource cluster-scoped và cloud theo nhãn, tag, ID và bản ghi IaC; quyết định giữ/xóa theo chính sách dữ liệu; cập nhật nhật ký cleanup để tránh bỏ sót chi phí hoặc làm mất dữ liệu.

## 9. Có nên xóa finalizer hoặc dùng API `/finalize` để ép hoàn tất?

**Thường là không.** Finalizer biểu thị công việc cleanup chưa được xác nhận hoàn tất. Xóa khóa chỉ làm API server bỏ cơ chế chờ; nó **không** tự thu hồi ổ đĩa, IP, LoadBalancer, database, Secret ngoài hệ thống hay custom resource mà controller đáng lẽ phải xử lý.

Phân biệt hai trường hợp:

1. **Finalizer của resource con (`metadata.finalizers`):** sửa ở đúng tài nguyên con sau khi controller đã dọn phụ thuộc hoặc sau quy trình cleanup thủ công được kiểm chứng. Trên lab ConfigMap không có phụ thuộc, thao tác gỡ được dùng để minh họa.
2. **Finalizer của Namespace (`spec.finalizers`):** namespace controller thông thường phải tự loại bỏ qua **API phụ `/finalize`**. Đưa `spec.finalizers` về rỗng bằng API đặc biệt khi tài nguyên còn tồn tại có thể khiến namespace biến mất trong khi object bên trong trở thành resource mồ côi/khó quản lý.

Chỉ xem can thiệp `/finalize` là **phương án khôi phục cuối cùng** khi đã xác minh đủ các điều kiện sau:

- Đúng context/cluster và tên namespace; đã xác nhận quyền và phạm vi thay đổi.
- Đã liệt kê toàn bộ resource namespaced có thể truy vấn, điều tra và xử lý lỗi discovery/API.
- Đã xác nhận các finalizer và phụ thuộc còn lại, dọn hạ tầng ngoài, rà soát PV/disk/LB/DNS và tình trạng dữ liệu.
- Đã chuẩn bị sao lưu hoặc chứng cứ cần thiết, đánh giá rủi ro orphan resource và ghi rõ trách nhiệm cleanup sau thao tác.
- Có quy trình phê duyệt, log/audit và người có thẩm quyền chịu trách nhiệm với môi trường đang dùng.

Để nhận diện đường API trong tài liệu vận hành chuyên sâu: `/api/v1/namespaces/<namespace>/finalize` là endpoint đặc biệt mà namespace controller dùng khi hoàn tất. **Không coi đây là lệnh sửa lỗi mặc định**; người học không cần gọi endpoint đó trong lab. Nếu phải dùng vì sự cố khẩn, cần runbook đặc thù của hệ thống, nội dung Namespace JSON đã được rà soát và đối chiếu hậu quả với tài nguyên thực sau khi API object bị xóa.

> `kubectl delete namespace --force --grace-period=0` không giải quyết nghĩa vụ của finalizer. `--wait=false` chỉ khiến client không chờ; nó cũng không bỏ finalizer. Nếu resource vẫn còn hoặc controller không hoạt động, tìm nguyên nhân nền trước.

## 10. Quy trình dọn môi trường an toàn theo trạng thái mong muốn

Trong hệ thống dùng manifest, Helm, GitOps hoặc IaC, việc xóa namespace nên là một phần quy trình thu hồi hạ tầng, không chỉ là một lệnh CLI đơn lẻ.

1. **Xác định phạm vi:** namespace thuộc môi trường nào, owner nào, còn dịch vụ hoặc dữ liệu cần giữ không; đối chiếu đối tượng trong GitOps/IaC và thông tin kubeconfig.
2. **Dừng luồng tạo lại tài nguyên:** cập nhật nguồn trạng thái mong muốn, tắt/điều chỉnh controller hoặc job liên quan theo cách được hệ thống hỗ trợ; tránh race giữa cleanup và cơ chế tự tạo lại.
3. **Ghi nhận phụ thuộc:** kiểm tra PVC/PV, reclaim policy, database, backup, LoadBalancer, DNS, quyền IAM và các resource cluster-scoped.
4. **Xóa theo thứ tự có chủ đích nếu cần:** thu hồi ứng dụng và tài nguyên liên quan theo runbook; dành cơ hội cho controller xử lý finalizer; tránh tháo operator/CSI/cloud controller trước khi cleanup xong.
5. **Yêu cầu xóa namespace:** chỉ sau khi xác nhận mục đích và quyền thao tác.
6. **Quan sát hội tụ:** đọc `deletionTimestamp`, conditions, remaining resource và log controller cho đến khi namespace biến mất; điều tra lỗi thay vì patch theo thói quen.
7. **Đối chiếu ngoài cluster:** xác nhận tài nguyên cloud, volume, IP/DNS và chi phí đã về trạng thái mong đợi; lưu kết quả trong hệ thống quản trị.

Quy trình này kết nối trực tiếp với nguyên tắc Kubernetes: controller liên tục so sánh trạng thái thực tế với trạng thái được khai báo. Khi dọn môi trường, cần đồng bộ cả **trạng thái mong muốn trong GitOps/IaC** và **trạng thái thực tế của cluster/hạ tầng**.

## 11. Câu hỏi luyện tập

1. **Tại sao `kubectl delete namespace` trả về nhưng namespace vẫn `Terminating`?** Vì API server có thể đã nhận yêu cầu xóa; namespace controller còn phải khám phá và dọn resource, chờ finalizer và xác nhận điều kiện hoàn tất.
2. **`kubectl get all -n X` không ra kết quả. Có chắc namespace X rỗng?** Không. Nhiều namespaced resource như Secret, PVC và custom resource không nhất thiết nằm trong tập `all`.
3. **Namespace báo `NamespaceDeletionDiscoveryFailure=True`. Bước tiếp theo?** Kiểm tra `APIService`, CRD, API discovery và endpoint của aggregated API; khôi phục sự cố trước khi can thiệp finalizer.
4. **ConfigMap có `metadata.finalizers: [training.example.com/hold]`, không có controller nào. Trên lab độc lập, cần làm gì?** Xác nhận không có phụ thuộc ngoài, gỡ đúng khóa trên ConfigMap, đợi namespace controller hoàn tất.
5. **Tại sao không xóa `spec.finalizers: [kubernetes]` ngay khi namespace chờ lâu?** Vì nó chặn việc hoàn tất khi namespace controller chưa xác nhận các resource đã được dọn. Bỏ qua có thể tạo orphan resource.
6. **Namespace đã biến mất có bảo đảm PV và cloud disk cũng được xóa?** Không. PV là cluster-scoped; reclaim policy, CSI/cloud controller và tài nguyên ngoài phải được kiểm chứng riêng.
7. **Controller báo `Forbidden` khi gỡ finalizer của CR. Nên cấp `cluster-admin` cho người dùng không?** Không mặc định. Xác định chính xác ServiceAccount/controller và quyền thiếu, rồi cấp hoặc sửa quyền tối thiểu qua quy trình quản trị.
8. **Khi nào cần dùng `/finalize` thủ công?** Chỉ như phương án cuối sau khi điều tra và cleanup đầy đủ, với quyền, kiểm kê và quy trình phê duyệt phù hợp.

### Ghi nhớ

- **`Terminating` là trạng thái của quá trình xóa, không phải chẩn đoán nguyên nhân.** Đọc `deletionTimestamp`, `spec.finalizers` và `status.conditions` trước.
- **Namespace controller chỉ hoàn tất khi có thể khám phá và dọn nội dung.** Một API lỗi, CR còn tồn tại hoặc finalizer không có controller đều có thể giữ namespace lại.
- **Resource con dùng `metadata.finalizers`; Namespace có luồng `spec.finalizers` riêng.** Sửa nhầm trường sẽ không giải quyết đúng vấn đề.
- **Xóa namespace không đồng nghĩa xóa mọi tài nguyên cluster-scoped hoặc ngoài cloud.** Cần kiểm kê PV, disk, LB, IP, DNS và chính sách giữ dữ liệu.
- **Ưu tiên sửa controller/phụ thuộc và để hệ thống hội tụ.** Ép finalize chỉ dành cho xử lý sự cố có kiểm soát sau khi nghĩa vụ cleanup đã được đánh giá.
