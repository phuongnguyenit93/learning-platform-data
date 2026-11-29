# Finalizer và lý do tài nguyên có thể chờ xóa

## 1. Vấn đề: đã gọi Delete, vì sao đối tượng vẫn tồn tại?

Trong Kubernetes, lệnh xóa một đối tượng là **yêu cầu bắt đầu quá trình xóa**, không phải lúc nào cũng là thao tác xóa ngay lập tức. Một tài nguyên có thể còn được API server trả về sau khi chạy `kubectl delete`, vì có công việc cần hoàn tất trước khi loại bỏ bản ghi của nó: thu hồi hạ tầng mạng, giải phóng ổ đĩa, ngắt tham chiếu, xóa tài nguyên phụ thuộc hoặc hoàn tất quy trình do controller riêng quản lý.

Ví dụ:

- Xóa một `Service` kiểu `LoadBalancer` có thể đòi hỏi controller thu hồi load balancer tại nhà cung cấp cloud.
- Xóa một `PersistentVolumeClaim` (PVC) đang được Pod sử dụng có thể phải chờ để tránh mất hoặc hỏng dữ liệu.
- Xóa một custom resource (CR) do operator quản lý có thể yêu cầu xóa database, DNS record hoặc tài nguyên ngoài cluster trước.
- Xóa `Namespace` có thể chờ các tài nguyên bên trong được dọn và các API còn phải khám phá được.

**Finalizer** là cơ chế API giúp giữ lại đối tượng trong khi công việc dọn dẹp đang diễn ra. Bài này thuộc chương **API và đối tượng**: học cách đọc `metadata.finalizers` và `metadata.deletionTimestamp`, phân biệt chúng với garbage collection và thời gian dừng Pod, xác định nguyên nhân tài nguyên chờ xóa và xử lý an toàn trên cluster.

Sau bài học, bạn có thể:

1. Giải thích chu trình xóa đối tượng có finalizer và vai trò của controller.
2. Quan sát một ConfigMap cố tình bị giữ lại sau lệnh xóa.
3. Chẩn đoán trường hợp `Terminating` do finalizer, dependent resource, RBAC, controller hoặc lỗi tích hợp.
4. Biết khi nào được gỡ finalizer thủ công và hiểu hậu quả nếu bỏ qua bước dọn dẹp.

## 2. Cách finalizer hoạt động

Đối tượng Kubernetes có thể chứa danh sách chuỗi finalizer tại `metadata.finalizers`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: cleanup-example
  namespace: default
  finalizers:
    - training.example.com/cleanup
data:
  purpose: demonstrate-finalizer
```

Trong ví dụ này, `training.example.com/cleanup` chỉ là **tên khóa**. API server không tự chạy mã dọn dẹp chỉ vì khóa đó xuất hiện. Một controller có trách nhiệm theo dõi đối tượng, thực hiện việc dọn dẹp tương ứng, sau đó **xóa khóa finalizer do mình sở hữu** khỏi danh sách.

Chu trình điển hình:

1. **Tồn tại bình thường:** `metadata.deletionTimestamp` chưa có; controller có thể thêm khóa finalizer khi bắt đầu quản lý tài nguyên.
2. **Nhận yêu cầu xóa:** API server ghi thời điểm xóa vào `metadata.deletionTimestamp` nếu đối tượng còn finalizer; đối tượng chưa bị loại khỏi API.
3. **Chờ dọn dẹp:** controller thấy đối tượng đang xóa, xử lý các phụ thuộc và thu hồi tài nguyên liên quan.
4. **Hoàn tất:** controller loại bỏ finalizer của nó. Khi không còn finalizer và các điều kiện xóa khác đã thỏa mãn, API server có thể xóa đối tượng.
5. **Bị kẹt:** nếu controller không chạy, lỗi quyền, không truy cập được hạ tầng ngoài hoặc không bao giờ bỏ khóa, đối tượng có thể chờ xóa vô thời hạn.

```mermaid
flowchart TD
    A["Đối tượng đang tồn tại"] --> B["Yêu cầu DELETE"]
    B --> C{"Còn finalizer?"}
    C -->|Không| D["Xóa theo điều kiện và thời gian áp dụng"]
    C -->|Có| E["Ghi deletionTimestamp; đối tượng còn trong API"]
    E --> F["Controller quan sát và dọn tài nguyên"]
    F --> G{"Dọn dẹp thành công?"}
    G -->|Chưa| H["Đối tượng tiếp tục chờ xóa"]
    H --> F
    G -->|Rồi| I["Controller gỡ finalizer của mình"]
    I --> J{"Còn finalizer khác?"}
    J -->|Có| E
    J -->|Không| D
```

> Khi `deletionTimestamp` đã được đặt, yêu cầu xóa không thể được “hoàn tác” bằng cách xóa trường này. Kubernetes cũng không cho thêm finalizer mới vào đối tượng đang trong quá trình xóa; chỉ được gỡ các khóa còn lại theo luồng hoàn tất dọn dẹp.

### Đọc các trường quan trọng

| Trường/khái niệm | Vai trò | Điều cần nhớ |
| --- | --- | --- |
| `metadata.finalizers` | Danh sách các khóa ngăn đối tượng bị xóa hẳn | Mỗi khóa thường gắn với một controller có trách nhiệm dọn dẹp |
| `metadata.deletionTimestamp` | Thời điểm API server ghi nhận yêu cầu xóa | Có trường này nghĩa là đã bắt đầu quá trình xóa; không đồng nghĩa tài nguyên đã biến mất |
| `metadata.deletionGracePeriodSeconds` | Thời gian gia hạn áp dụng cho kiểu tài nguyên có hỗ trợ | Đặc biệt liên quan việc dừng Pod; khác với công việc được bảo vệ bởi finalizer |
| `metadata.ownerReferences` | Mô tả quan hệ chủ sở hữu–phụ thuộc | Garbage collector dựa vào trường này để xử lý các đối tượng phụ thuộc |
| `status.conditions` / `Events` | Thông tin tiến trình hoặc lỗi, tùy loại tài nguyên/controller | Giúp biết bước nào chưa hoàn thành; không phải đối tượng nào cũng có conditions |

Danh sách finalizer **không biểu thị thứ tự thực thi**. Nếu có nhiều khóa, những controller tương ứng có thể xử lý độc lập; chỉ khi tất cả khóa được gỡ thì hàng rào finalizer mới hết hiệu lực.

### “Terminating” có luôn là finalizer không?

Không. `Terminating` thường là cách công cụ hiển thị đối tượng đang được xóa, nhưng không phải một `status.phase` chung cho mọi resource. Một Pod có thể hiện `Terminating` vì còn thời gian grace period, kubelet hoặc tiến trình container chưa kết thúc, hay node không phản hồi; Namespace có thể bị kẹt do quá trình khám phá API hoặc tài nguyên con. Vì vậy cần **kiểm tra trường thực tế và events** trước khi kết luận nguyên nhân là finalizer.

## 3. Phân biệt finalizer, garbage collection và dừng Pod

Ba cơ chế thường xuất hiện cùng lúc nhưng trả lời ba câu hỏi khác nhau:

| Cơ chế | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| **Finalizer** | “Công việc gì phải xong trước khi xóa hẳn đối tượng này?” | Controller thu hồi load balancer hoặc ổ đĩa ngoài cluster |
| **Garbage collection** | “Đối tượng phụ thuộc nào cũng cần bị xóa khi chủ sở hữu bị xóa?” | Deployment sở hữu ReplicaSet, ReplicaSet sở hữu Pod |
| **Graceful termination** | “Container/Pod được cho bao nhiêu thời gian để dừng?” | Kubelet gửi tín hiệu dừng và đợi grace period |

Khi xóa đối tượng có `ownerReferences`, chế độ propagation có thể ảnh hưởng thứ tự dọn đối tượng phụ thuộc:

- **Background:** chủ sở hữu có thể biến mất trước; garbage collector tiếp tục dọn đối tượng phụ thuộc.
- **Foreground:** chủ sở hữu được giữ lại trong lúc xóa các dependent liên quan; Kubernetes có thể dùng finalizer `foregroundDeletion` để thực hiện việc này. Các dependent có `blockOwnerDeletion: true` và hiển thị với garbage collector có thể chặn việc xóa chủ sở hữu.
- **Orphan:** giữ lại dependent, loại bỏ liên hệ sở hữu thay vì xóa chúng theo chủ sở hữu.

Lệnh minh họa trên **cluster lab** (tên Deployment giả định đã tồn tại):

```bash
kubectl --context LAB_CONTEXT -n finalizer-lab delete deployment web --cascade=foreground
```

Lệnh trên không thích hợp để chạy trong lab ConfigMap ở mục 5 nếu chưa tạo Deployment `web`. Nó minh họa lựa chọn garbage collection; không phải cú pháp thêm/xóa finalizer tùy ý.

**Lưu ý với Pod:** `preStop`, `terminationGracePeriodSeconds` và `kubectl delete pod --grace-period=...` tác động đến quá trình dừng Pod; chúng không tự động giải quyết một finalizer đang chờ controller. Ép xóa Pod khỏi API cũng không đảm bảo tiến trình trên node đã thực sự dừng.

## 4. Những finalizer thường gặp khi vận hành Kubernetes

| Tài nguyên | Finalizer/cơ chế có thể gặp | Vì sao cần đợi? |
| --- | --- | --- |
| `PersistentVolumeClaim` | `kubernetes.io/pvc-protection` | Bảo vệ PVC đang được Pod sử dụng khỏi bị xóa khi còn phụ thuộc |
| `PersistentVolume` | `kubernetes.io/pv-protection` và có thể thêm finalizer của cơ chế provisioner/CSI | Tránh xóa tài nguyên lưu trữ đang bị ràng buộc; với chính sách reclaim phù hợp có thể cần hoàn tất xóa volume backend |
| `Service` kiểu `LoadBalancer` | Chẳng hạn `service.kubernetes.io/load-balancer-cleanup` khi tích hợp hỗ trợ | Chờ cloud controller dọn load balancer để tránh hạ tầng bị bỏ lại |
| Custom resource của operator | Khóa do operator định nghĩa, ví dụ `example.com/cleanup` | Xóa tài nguyên ngoài Kubernetes, liên kết mạng hoặc tài khoản mà operator tạo |
| Chủ sở hữu xóa theo foreground | `foregroundDeletion` | Đợi garbage collector xử lý các đối tượng phụ thuộc liên quan |
| `Namespace` | Đặc biệt có `spec.finalizers`, thường chứa `kubernetes` | Namespace controller cần dọn nội dung và xác minh quá trình finalization |

Không phải cluster nào cũng có cùng finalizer cho mọi tài nguyên: điều đó phụ thuộc phiên bản Kubernetes, controller, trình cung cấp hạ tầng và loại tài nguyên. Khi xử lý sự cố, **đọc khóa trên đối tượng thực tế** thay vì đoán từ tên resource.

Đặc biệt, Namespace có luồng finalization riêng thông qua `spec.finalizers` và API phụ `/finalize`. Không nên áp dụng máy móc cách sửa `metadata.finalizers` của ConfigMap cho một Namespace đang bị kẹt.

## 5. Lab thực hành: tự quan sát tài nguyên chờ xóa

Lab dùng một ConfigMap độc lập, không có cloud resource hay ổ đĩa thật. Ta cố ý thêm một finalizer **không có controller xử lý** để nhìn rõ cơ chế. Khi dọn dẹp, việc gỡ khóa thủ công trong lab này là an toàn vì ConfigMap không có tài nguyên bên ngoài cần thu hồi.

### Bước 1 — Xác minh cluster và tạo namespace riêng

Chuẩn bị một cluster **kind hoặc minikube dành cho lab**, có `kubectl` kết nối được. Trong tất cả ví dụ dưới đây, **thay `LAB_CONTEXT` bằng tên context chính xác sau khi kiểm tra**, không chạy nguyên tên giả định lên cluster đang vận hành:

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT cluster-info
kubectl --context LAB_CONTEXT create namespace finalizer-lab
```

Không dùng chung namespace với workload khác để thử xóa.

### Bước 2 — Khai báo ConfigMap có finalizer

Lưu đúng nội dung sau vào file `finalizer-demo.yaml` trên máy thực hành:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: blocked-demo
  namespace: finalizer-lab
  finalizers:
    - training.example.com/hold-delete
data:
  reason: "Demonstrate deletion blocked by a finalizer"
```

Tạo và kiểm tra:

```bash
kubectl --context LAB_CONTEXT apply -f finalizer-demo.yaml
kubectl --context LAB_CONTEXT -n finalizer-lab get configmap blocked-demo -o yaml
```

Kỳ vọng: có `metadata.finalizers` với một phần tử `training.example.com/hold-delete`, chưa có `metadata.deletionTimestamp`.

### Bước 3 — Gửi yêu cầu xóa nhưng không đợi

```bash
kubectl --context LAB_CONTEXT -n finalizer-lab delete configmap blocked-demo --wait=false
kubectl --context LAB_CONTEXT -n finalizer-lab get configmap blocked-demo -o yaml
```

Tùy phiên bản và thời điểm, lệnh xóa trả về thông báo đã tiếp nhận yêu cầu. Vì có finalizer không ai gỡ, `get` vẫn đọc được ConfigMap và trường `metadata.deletionTimestamp` đã có giá trị. Quan sát mẫu rút gọn:

```yaml
metadata:
  name: blocked-demo
  namespace: finalizer-lab
  deletionTimestamp: "2026-01-01T12:00:00Z"
  finalizers:
    - training.example.com/hold-delete
```

Thời điểm ở trên **chỉ để minh họa**, không phải giá trị bạn phải nhận. Nếu chạy `kubectl delete` mà không có `--wait=false`, client có thể tiếp tục đợi tài nguyên biến mất và trông như “treo”, dù API server đã nhận yêu cầu xóa.

### Bước 4 — Giả lập controller hoàn tất dọn dẹp

Trong lab này ta **chủ động đóng vai controller**: xác nhận ConfigMap không gắn tài nguyên ngoài cluster, sau đó gỡ finalizer. Cách tương thích nhiều shell là chạy:

```bash
kubectl --context LAB_CONTEXT -n finalizer-lab edit configmap blocked-demo
```

Trong trình biên tập, chỉ xóa mục `training.example.com/hold-delete` khỏi `metadata.finalizers` (hoặc xóa cả trường `finalizers` nếu nó chỉ có khóa đó), lưu và thoát. Đối tượng sẽ được xóa hẳn.

Nếu dùng Bash hoặc shell tương thích cú pháp trích dẫn của Bash, có thể dùng lệnh không tương tác tương đương:

```bash
kubectl --context LAB_CONTEXT -n finalizer-lab patch configmap blocked-demo --type=merge -p '{"metadata":{"finalizers":[]}}'
```

Trên Windows PowerShell, cách escape chuỗi JSON cho tham số `-p` có thể khác; `kubectl edit` ở trên tránh phụ thuộc cú pháp shell. Xác nhận đối tượng đã biến mất:

```bash
kubectl --context LAB_CONTEXT -n finalizer-lab get configmap blocked-demo
```

Kết quả mong đợi: `NotFound`. Đây là kết quả **thành công** của thao tác xóa, không phải sự cố cần khắc phục.

### Bước 5 — Dọn namespace lab

```bash
kubectl --context LAB_CONTEXT delete namespace finalizer-lab --wait=false
kubectl --context LAB_CONTEXT wait --for=delete namespace/finalizer-lab --timeout=90s
```

Nếu namespace không biến mất, đừng xóa ép; dùng quy trình chẩn đoán ở mục 7. Không thêm finalizer giả định này vào workload thật vì không có controller nào thu hồi nó.

## 6. Một controller xử lý finalizer đúng cách

Operator/controller thường dùng vòng lặp reconcile: tạo/sửa tài nguyên để đạt trạng thái mong muốn khi đối tượng còn sống; khi phát hiện `deletionTimestamp` thì chuyển sang nhánh cleanup. Pseudocode sau giải thích **logic**, không phải một đoạn chương trình chạy trực tiếp:

```text
reconcile(resource):
    key = "operator.example.com/external-cleanup"

    if resource.deletionTimestamp is absent:
        if key not in resource.metadata.finalizers:
            add key, update resource, then reconcile again
        ensure external resources match desired state
        return

    if key in resource.metadata.finalizers:
        delete or release external resources
        if cleanup failed:
            record error and retry later; keep key
            return

        remove only key from resource.metadata.finalizers
        update resource (retry safely on version conflict)

    return
```

Để luồng này an toàn:

- **Thêm finalizer trước khi cấp phát phụ thuộc bên ngoài**, nếu không đối tượng có thể bị xóa trước khi controller kịp gắn khóa và dọn tài nguyên.
- Cleanup cần **idempotent**: chạy lại nhiều lần không gây hỏng dữ liệu hoặc tạo lỗi mới khi tài nguyên đã được xóa.
- Nếu lỗi tạm thời (API cloud timeout, thiếu quyền, mất mạng), controller cần ghi sự kiện/log/condition hữu ích và thử lại; không nên gỡ finalizer khi bước dọn bắt buộc chưa hoàn tất.
- Controller chỉ gỡ **khóa của mình**, tránh sửa danh sách finalizer của controller khác. Cập nhật đối tượng cần xử lý xung đột `resourceVersion`.
- Quyền RBAC của controller phải cho phép thao tác cần thiết, ví dụ `get`, `update`/`patch` resource tương ứng và quyền cho các đối tượng phụ thuộc. Phân quyền trên Kubernetes không tự cấp quyền truy cập cloud API.
- Bảo đảm controller còn chạy trong lúc tháo gỡ operator/CRD. Xóa controller quá sớm có thể để lại nhiều custom resource với finalizer không ai xử lý.

Quy trình tương tự có thể áp dụng khi cần cập nhật, giám sát và khắc phục sự cố các workload có Pod, Deployment, Service, lưu trữ và networking; nhưng **lifecycle cleanup** không thay thế cơ chế trạng thái mong muốn ở đường chạy bình thường.

## 7. Quy trình chẩn đoán tài nguyên bị kẹt

Trước khi sửa đối tượng, trả lời lần lượt: **đang xóa đối tượng nào, ai giữ finalizer, công việc gì chưa hoàn thành, controller nào có trách nhiệm?**

### 7.1. Xác minh đúng context, resource và namespace

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT -n finalizer-lab get configmap blocked-demo -o yaml
kubectl --context LAB_CONTEXT -n finalizer-lab describe configmap blocked-demo
```

Đối với đối tượng thực tế, thay `configmap blocked-demo` và namespace bằng giá trị cần kiểm tra. Từ YAML chú ý `deletionTimestamp`, `finalizers`, `ownerReferences` và `status.conditions` (nếu có); đọc `Events` bằng `describe` hoặc `get events` ở namespace liên quan:

```bash
kubectl --context LAB_CONTEXT -n finalizer-lab get events --sort-by=.metadata.creationTimestamp
```

Nếu `deletionTimestamp` không có, đối tượng chưa ở trạng thái xóa tại API hoặc bạn đang nhìn nhầm đối tượng/context. Nếu timestamp đã có **và** finalizers không rỗng, xác định controller sở hữu từng khóa. Nếu finalizers rỗng, tìm nguyên nhân khác như grace period, garbage collection, kubelet/node hoặc sự cố API.

### 7.2. Tìm controller và phụ thuộc

Các hướng kiểm tra tùy loại đối tượng:

| Dấu hiệu | Kiểm tra phù hợp | Diễn giải |
| --- | --- | --- |
| Finalizer thuộc operator riêng | Deployment/Pod của operator, logs, `status.conditions` và quyền RBAC | Controller có chạy và nhìn thấy sự kiện xóa không? Có thể thiếu quyền cleanup |
| Finalizer của load balancer | Service `LoadBalancer`, Events, cloud controller logs, quyền/quota cloud | Load balancer bên ngoài có đang được gỡ không? |
| PVC/PV protection hoặc CSI finalizer | Pod đang sử dụng PVC, `kubectl describe pvc/pv`, StorageClass, CSI controller | Có thể vẫn có consumer hoặc lỗi xóa volume backend |
| `foregroundDeletion` | `ownerReferences` và dependent objects | Dependent còn tồn tại hoặc có finalizer riêng? |
| Namespace chờ xóa | `kubectl describe namespace TEN_NAMESPACE`, namespace conditions, `kubectl get apiservices` | Có lỗi discovery, tài nguyên còn lại hoặc finalizer con không được giải quyết? |
| Pod có biểu hiện `Terminating` nhưng thiếu finalizer | `kubectl describe pod`, node, kubelet và grace period | Có thể là quá trình dừng Pod, không phải finalizer |

Ví dụ các lệnh **chỉ đọc**, dùng trên context đã xác minh:

```bash
kubectl --context LAB_CONTEXT get namespace TEN_NAMESPACE -o yaml
kubectl --context LAB_CONTEXT describe namespace TEN_NAMESPACE
kubectl --context LAB_CONTEXT get apiservices
kubectl --context LAB_CONTEXT get pvc,pv -A
kubectl --context LAB_CONTEXT get nodes
```

Lưu ý: `kubectl get pvc,pv -A` liệt kê resource có scope khác nhau; nếu phiên bản client không xử lý tổ hợp này như mong đợi, tách thành `kubectl get pvc -A` và `kubectl get pv`. Để kiểm tra controller cụ thể, đọc logs Pod/Deployment controller **sau khi đã xác minh đúng tên và namespace**.

### 7.3. Kiểm tra quyền và tích hợp ngoài cluster

Khi log báo `Forbidden` hoặc không xóa được dependency, kiểm tra quyền Kubernetes:

```bash
kubectl --context LAB_CONTEXT auth can-i patch configmaps -n finalizer-lab
kubectl --context LAB_CONTEXT auth can-i update configmaps -n finalizer-lab
```

Với controller thật, cần xác minh **ServiceAccount của controller** có quyền, không chỉ user đang đăng nhập. Ngoài RBAC còn có IAM/identity cho API cloud, network outbound, cấu hình webhook/controller và quota. Finalizer có thể đang giữ lại đối tượng **đúng chức năng** để báo rằng chưa thể thu hồi resource ngoài Kubernetes.

## 8. Tình huống điển hình và cách xử lý

### Trường hợp A — PVC vẫn được Pod sử dụng

Một PVC có `deletionTimestamp` và `kubernetes.io/pvc-protection`. Thay vì patch bỏ khóa ngay, kiểm tra Pod nào còn gắn PVC, quá trình dừng workload, `PersistentVolume` tương ứng và reclaim policy. **Xóa hoặc chuyển workload theo kế hoạch bảo vệ dữ liệu**, đợi PVC không còn được sử dụng, rồi theo dõi controller hoàn tất. Nếu đang vận hành StatefulSet, việc xóa có thể ảnh hưởng dữ liệu và tính sẵn sàng của ứng dụng.

### Trường hợp B — Service LoadBalancer chờ xóa

Một Service từng cấp load balancer bên ngoài và có khóa cleanup. Quan sát Events và cloud controller, kiểm tra quyền API, vùng mạng/subnet, trạng thái load balancer thực tế. Nếu gỡ khóa khi LB chưa được xóa, tài nguyên cloud có thể trở thành **orphan**, tiếp tục phát sinh phí hoặc để lộ điểm truy cập ngoài ý muốn.

### Trường hợp C — CR bị kẹt sau khi gỡ operator

Custom resource còn finalizer `operator.example.com/cleanup` nhưng operator đã bị tháo khỏi cluster. Khôi phục controller hoặc dùng quy trình cleanup của operator nếu có, để nó thu hồi tài nguyên đã tạo. Chỉ cân nhắc gỡ khóa bằng tay sau khi kiểm kê/phân loại phụ thuộc, xử lý tài nguyên ngoài và có biên bản xác nhận.

### Trường hợp D — Namespace `Terminating`

`kubectl describe namespace` có thể cho thấy conditions liên quan API discovery, content deletion hoặc finalizer còn lại. Nếu một APIService/CRD không phục vụ được discovery, Namespace controller có thể không hoàn tất liệt kê/xóa tài nguyên. Khôi phục API bị hỏng hoặc xử lý resource con trước. **Không chuyển thẳng sang sửa `spec.finalizers` hoặc gọi `/finalize`**: có thể để lại resource mồ côi mà Namespace đã không còn để truy cập bình thường.

### Trường hợp E — Pod `Terminating`

Quan sát `kubectl describe pod`, tình trạng node và thời gian grace period. Nếu không có finalizer, hướng điều tra là kubelet/CRI, tiến trình ứng dụng, volume unmount hoặc kết nối node. Không có cơ sở để “sửa” bằng cách xóa finalizer vốn không tồn tại.

## 9. Khi nào được gỡ finalizer thủ công?

**Nguyên tắc:** finalizer là dấu hiệu một nghĩa vụ dọn dẹp. Việc bỏ khóa bằng tay chỉ nên là bước khôi phục có chủ đích, sau khi đã xử lý nghĩa vụ đó hoặc chấp nhận có kiểm soát hậu quả còn lại.

Quy trình quyết định cho môi trường thực:

1. Xác nhận cluster, namespace, tên/UID resource và khóa finalizer thuộc controller nào; xem tình trạng phụ thuộc thật.
2. Tìm và khắc phục nguyên nhân controller không hoàn tất: thiếu quyền, cấu hình sai, pod CrashLoopBackOff, API ngoài không sẵn sàng, resource vẫn còn được sử dụng.
3. Nếu controller không thể khôi phục, tự thực hiện cleanup tương đương bằng quy trình được hệ thống cho phép, kiểm kê cloud/disk/network và lưu bằng chứng.
4. Chỉ sau đó mới gỡ **đúng khóa finalizer bị kẹt**; không xóa toàn bộ mảng khi có nhiều controller khác còn nghĩa vụ.
5. Kiểm tra đối tượng đã biến mất, các dependent/volume/LB thực sự được xử lý và không còn resource ngoài cluster bị bỏ lại.

Không dùng thao tác dưới đây như “mẹo” chữa chung:

- Patch `metadata.finalizers: []` bừa bãi trên PV/PVC, Service hoặc CR quan trọng.
- Xóa namespace qua `/finalize` chỉ để biến mất nhãn `Terminating` khi chưa xác định nội dung còn sót.
- Dùng `--force --grace-period=0` trên Pod mà không hiểu trạng thái node/process và volume; ép xóa API object có thể làm hệ thống nhìn nhận khác với tiến trình thực tế.
- Xóa trước controller/operator/CRD rồi mới dọn resource đang do chúng quản lý.

Lệnh patch xóa **một** phần tử bằng JSON Patch có thể chính xác hơn việc xóa cả danh sách, nhưng vị trí phần tử trong mảng phải được xác minh trước. Khi xử lý production, ưu tiên controller chính chủ, công cụ vận hành đã có và thao tác audit được.

## 10. Câu hỏi tự kiểm tra

1. **API server có tự chạy mã cleanup khi thấy finalizer không?** Không. API server giữ lại đối tượng; controller chịu trách nhiệm xử lý và bỏ khóa.
2. **Một đối tượng có `deletionTimestamp` và hai finalizer. Controller A đã bỏ khóa của mình; đối tượng có biến mất ngay không?** Chưa. Finalizer còn lại vẫn chặn xóa hẳn.
3. **Có thể dùng `kubectl delete --wait=false` để vượt qua finalizer không?** Không. Cờ này chỉ khiến client không chờ đối tượng biến mất.
4. **Pod `Terminating` có chắc bị kẹt finalizer?** Không. Cần kiểm tra finalizers, grace period, node/kubelet và Events.
5. **Xóa finalizer của Service LoadBalancer khi cloud controller lỗi có thể gây gì?** API object có thể mất nhưng load balancer bên ngoài vẫn tồn tại, gây phí hoặc rủi ro truy cập.
6. **Khi xóa Namespace còn chờ, nên làm gì trước khi can thiệp `/finalize`?** Đọc namespace conditions, kiểm tra API discovery, resource con và finalizer của chúng.

### Tổng kết

Finalizer diễn đạt một quy tắc đơn giản của Kubernetes: **“đã yêu cầu xóa” không luôn đồng nghĩa “đã dọn dẹp xong”**. `deletionTimestamp` cho biết quá trình xóa đã bắt đầu; `finalizers` cho biết còn bước cleanup cần hoàn tất; controller thực hiện việc đó và bỏ khóa khi an toàn. Khi debug, luôn quan sát trạng thái mong muốn và trạng thái thực tế, xác định controller/phụ thuộc, kiểm tra quyền và sự cố tích hợp, rồi mới cân nhắc can thiệp thủ công. Đó là nền tảng để vận hành an toàn các API resource liên quan đến networking, lưu trữ, workload và operator trong Kubernetes.
