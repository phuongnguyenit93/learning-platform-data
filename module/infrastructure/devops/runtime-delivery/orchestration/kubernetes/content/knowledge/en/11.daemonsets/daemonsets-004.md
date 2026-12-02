# Chiến lược RollingUpdate và OnDelete

## Mục tiêu bài học

Trong module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`, chúng ta tìm hiểu cách Kubernetes điều phối workload từ Pod, Deployment và Service đến networking, lưu trữ, scheduling, RBAC và autoscaling; đồng thời thực hành triển khai, cập nhật, giám sát và khắc phục sự cố theo **trạng thái mong muốn** và nguyên tắc **vận hành an toàn**. Ở chương **DaemonSet**, bài này tập trung vào quyết định quan trọng khi thay đổi một agent chạy trên nhiều node: **cập nhật tự động theo từng bước hay chỉ cập nhật Pod khi người vận hành cho phép xóa Pod cũ?**

Sau bài học, bạn có thể:

1. Giải thích DaemonSet chọn **node đủ điều kiện** để duy trì Pod và phân biệt nó với Deployment/ReplicaSet.
2. Nêu được cách hoạt động của `updateStrategy.type: RollingUpdate` và `OnDelete`, đặc biệt khi sửa `spec.template`.
3. Hiểu `maxUnavailable`, `maxSurge`, `minReadySeconds` và tác động của chúng đến tính sẵn sàng của agent trên từng node.
4. Thực hành cập nhật DaemonSet tự động rồi chuyển sang cập nhật thủ công; quan sát trạng thái `desiredNumberScheduled`, `updatedNumberScheduled` và `numberReady`.
5. Đọc được tiến độ rollout, revision history, điều kiện Pod/Node, sự kiện scheduler/kubelet và xử lý bản cập nhật lỗi mà không làm gián đoạn toàn cluster.

> **Cảnh báo vận hành:** DaemonSet thường được dùng cho agent ghi log, giám sát, mạng, lưu trữ hoặc bảo mật. Một thay đổi sai có thể tác động tới **mọi node đủ điều kiện**, không chỉ một service. Các lệnh làm thay đổi DaemonSet bên dưới chỉ dùng trong **cluster lab được cấp quyền**, không chạy trên CNI, CSI, log agent hay system DaemonSet của production.

## 1. DaemonSet làm nhiệm vụ gì?

**DaemonSet** là controller đảm bảo trên **mỗi node đủ điều kiện** có một Pod của workload tương ứng (ngoại trừ khoảng thời gian chuyển tiếp, ví dụ rollout có surge). Khi node phù hợp được thêm vào cluster, controller tạo Pod để chạy trên node đó; khi node rời cluster hoặc không còn phù hợp, controller điều chỉnh tập Pod theo trạng thái mong muốn.

Các trường hợp sử dụng quen thuộc:

- Thu thập log hoặc metrics từ từng node.
- Chạy agent quan sát host, bảo mật runtime hoặc kiểm tra tuân thủ.
- Chạy một số thành phần networking, DNS/node cache hoặc storage node plugin.
- Chạy một daemon nội bộ mà **mỗi node** cần có một instance.

DaemonSet **không sử dụng `spec.replicas`** để người vận hành chọn số Pod như Deployment. Số Pod mong muốn hình thành từ **tập node được chọn** qua label/affinity, taints/tolerations và các ràng buộc có liên quan.

```mermaid
flowchart TB
    DS["DaemonSet node-agent\nPod template và updateStrategy"]
    N1["Node worker-a\nđủ điều kiện"]
    N2["Node worker-b\nđủ điều kiện"]
    N3["Node worker-c\nkhông phù hợp nodeSelector/taint"]
    DS -->|"duy trì Pod"| P1["node-agent-... trên worker-a"]
    DS -->|"duy trì Pod"| P2["node-agent-... trên worker-b"]
    P1 --> N1
    P2 --> N2
    DS -.->|"không tạo Pod"| N3
```

### 1.1. “Mỗi node” không có nghĩa “mọi node bất kể điều kiện”

Một DaemonSet có thể chỉ chọn Linux node bằng `nodeSelector`, yêu cầu phần cứng nhất định bằng node affinity hoặc không chạy trên node có taint mà Pod không toleration. DaemonSet Pods được Kubernetes tự thêm **một số toleration hệ thống** để hoạt động trong các tình huống node đặc biệt, nhưng không có nghĩa chúng tự vượt qua mọi taint tùy chỉnh.

Trong Kubernetes hiện đại, DaemonSet controller tạo Pod nhắm đến node đủ điều kiện và scheduler tham gia việc bind Pod đến node phù hợp. Các bước scheduling, admission, pull image, mount volume và readiness vẫn có thể thất bại.

**Đếm Pod trước rồi suy ra số node là cách dễ sai.** Hãy đối chiếu:

```bash
kubectl get nodes -o wide
kubectl get daemonsets -A -o wide
kubectl describe daemonset NAME -n NAMESPACE
```

Quan sát node selectors, tolerations, số node đủ điều kiện và số Pod trên từng node. DaemonSet hệ thống ở `kube-system` chỉ nên được xem ở chế độ đọc khi đang học.

## 2. Điều gì tạo ra một rollout mới?

DaemonSet chứa `spec.template`, tức **Pod template** gồm metadata của Pod và cấu hình container. Khi template thay đổi, DaemonSet controller nhận thấy các Pod hiện có chưa khớp template mới. **Chiến lược cập nhật** quyết định controller xử lý những Pod cũ đó thế nào.

Ví dụ thay đổi Pod template:

- Đổi container image/tag/digest.
- Đổi biến môi trường, command/args, requests/limits hoặc probes.
- Thêm/sửa annotation nằm trong `spec.template.metadata.annotations`.
- Đổi mount/volume hoặc securityContext của Pod template.

Ví dụ **không** tự tạo rollout chỉ vì thay đổi đó:

- Chỉ sửa `metadata.labels` hoặc `metadata.annotations` trên **object DaemonSet**, không nằm trong Pod template.
- Chỉ đổi tên hiển thị/ghi chú bên ngoài API, chẳng hạn sửa tài liệu runbook.
- Thay `updateStrategy` nhưng không đổi template: điều này đổi **chính sách xử lý các Pod cần cập nhật**, chứ tự thân không tạo revision Pod template mới.

**Phân biệt hai vị trí metadata:**

```yaml
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: node-agent
  annotations:
    example.com/change-ticket: "CHG-2001"  # Trên DaemonSet object
spec:
  selector:
    matchLabels:
      app: node-agent
  template:
    metadata:
      labels:
        app: node-agent
      annotations:
        example.com/agent-revision: "v2"    # Trên Pod template
    spec:
      containers:
        - name: agent
          image: busybox:1.36
          command: ["/bin/sh", "-c", "sleep 3600"]
```

Đoạn trên chỉ là manifest tối giản minh họa vị trí trường; chưa có cấu hình vận hành đầy đủ. Sửa annotation trên **Pod template** làm thay đổi mẫu Pod và có thể kích hoạt rollout; sửa annotation ở `DaemonSet.metadata` thì không có tác dụng đó theo cơ chế mặc định.

### 2.1. DaemonSet ghi nhận lịch sử thế nào?

DaemonSet sử dụng các bản ghi **ControllerRevision** để duy trì lịch sử revision của template; nó **không tạo ReplicaSet** như Deployment. Có thể xem thông tin qua:

```bash
kubectl rollout history daemonset/node-agent -n daemonset-lab
kubectl get controllerrevisions -n daemonset-lab
```

Lịch sử phải thực sự tồn tại mới có thể quay lui. `revisionHistoryLimit` giới hạn số bản cũ còn được giữ theo chính sách controller; đừng coi ControllerRevision là backup cho ConfigMap/Secret, dữ liệu hay hạ tầng của node.

## 3. RollingUpdate: controller thay Pod theo từng bước

`RollingUpdate` là **chiến lược mặc định** của DaemonSet. Khi Pod template thay đổi, DaemonSet controller tự động thay Pod cũ bằng Pod mới theo giới hạn sẵn sàng và, nếu cấu hình, giới hạn surge.

Ví dụ cấu hình:

```yaml
spec:
  updateStrategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 1
      maxSurge: 0
  minReadySeconds: 5
```

**Ý nghĩa:**

- `maxUnavailable`: số **node/DaemonSet Pod cần thiết** tối đa được phép ở trạng thái không available trong quá trình rolling update. Có thể là số nguyên hoặc phần trăm; với phần trăm, Kubernetes làm tròn theo quy tắc controller.
- `maxSurge`: số Pod DaemonSet **dư so với số node mong muốn** có thể được tạo trong quá trình cập nhật. Đặt lớn hơn 0 cho phép một số node tạm thời có **Pod cũ và Pod mới** cùng tồn tại.
- `minReadySeconds`: Pod phải giữ `Ready` liên tục đủ thời gian này mới được tính `Available` trong các điều kiện liên quan.

Nếu không khai báo cụ thể, mặc định thường là `maxUnavailable: 1` và `maxSurge: 0`. Hai giá trị `maxUnavailable` và `maxSurge` **không được đồng thời bằng 0**; khi đều bằng 0, không có khả năng tiến hành thay thế Pod theo một trong hai hướng.

### 3.1. RollingUpdate với `maxSurge: 0`

Khi không cho surge, để thay một Pod trên node, controller thường phải chấm dứt Pod cũ trước khi Pod mới có thể chạy trên node đó. Giới hạn `maxUnavailable` kiểm soát số node đang chịu khoảng gián đoạn trong lúc rollout.

```text
Ba node đủ điều kiện: worker-a, worker-b, worker-c
RollingUpdate: maxUnavailable=1, maxSurge=0

Ban đầu:
worker-a  agent v1 [Ready]
worker-b  agent v1 [Ready]
worker-c  agent v1 [Ready]

Một khoảng chuyển tiếp:
worker-a  agent v1 [xóa] -> agent v2 [Starting] -> [Ready]
worker-b  agent v1 [Ready]
worker-c  agent v1 [Ready]

Tiếp theo:
worker-a  agent v2 [Ready]
worker-b  agent v1 [xóa] -> agent v2 ...
worker-c  agent v1 [Ready]
```

Đây là **sơ đồ diễn giải**, không phải cam kết thứ tự tên node. Controller có thể chọn node theo cách riêng; thời gian scheduling, image pull và readiness khác nhau.

Với agent quan trọng trên node, khoảng không có agent trong lúc thay Pod cũ bằng Pod mới có thể gây **mất giám sát tạm thời** hoặc giảm chức năng. Ví dụ nếu đó là một thành phần mạng thiết yếu, cần thiết kế kế hoạch cập nhật và phương án phục hồi riêng; không mặc định RollingUpdate đồng nghĩa zero downtime.

### 3.2. RollingUpdate với `maxSurge` lớn hơn 0

Ví dụ:

```yaml
spec:
  updateStrategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
```

Với cấu hình phù hợp, controller có thể tạo **Pod mới** trên một node **trước khi** chấm dứt Pod cũ; khi Pod mới đủ điều kiện available, Pod cũ được dọn. Lợi ích là giảm khoảng trống agent trên node; chi phí là **tạm thời dùng tài nguyên của hai Pod trên cùng node**.

```mermaid
flowchart LR
    A["Node: Pod agent v1 Ready"] --> B["Tạo agent v2 trên cùng node\nnếu đủ điều kiện"]
    B --> C["Đợi agent v2 Ready / Available"]
    C --> D["Kết thúc agent v1"]
    D --> E["Chỉ còn agent v2"]
```

**Không bật surge một cách máy móc.** Nhiều daemon dùng `hostNetwork`, `hostPort`, socket hoặc file lock độc quyền, node-level mount, hoặc chỉ cho phép một tiến trình thao tác với một tài nguyên. Hai bản cùng chạy trên một node có thể:

- Cạnh tranh cùng cổng hoặc endpoint.
- Ghi chung file/socket và làm hỏng trạng thái.
- Dùng vượt memory/CPU hoặc giới hạn attach/mount.
- Xử lý một sự kiện hai lần, gây duplicate log, metric hoặc side effect.
- Xung đột khi cùng quản lý iptables/eBPF, thiết bị, kernel module hay cấu hình host.

`maxSurge` được hỗ trợ trong các phiên bản Kubernetes hiện đại; hãy xác nhận tính tương thích API server/kubelet và hành vi của ứng dụng trước khi sử dụng. Với các agent CNI/CSI đặc thù, cần theo runbook của nhà cung cấp; **có khả năng tạo Pod mới không chứng minh chạy song song an toàn**.

### 3.3. Đọc trạng thái rollout RollingUpdate

```bash
kubectl get daemonset node-agent -n daemonset-lab -o wide
kubectl describe daemonset node-agent -n daemonset-lab
kubectl rollout status daemonset/node-agent \
  -n daemonset-lab --timeout=180s
```

Lệnh `rollout status` chờ DaemonSet đạt các điều kiện cập nhật theo trạng thái controller. Kết quả thành công **không phải** kiểm thử end-to-end cho agent: một Pod Ready có thể vẫn chưa đẩy log thành công, chưa thu đủ metrics hoặc chưa xử lý dữ liệu từ node theo yêu cầu.

## 4. OnDelete: thay Pod cũ chỉ khi chúng bị xóa

`OnDelete` là chiến lược để **không tự động thay các Pod hiện hữu chỉ vì Pod template đổi**:

```yaml
spec:
  updateStrategy:
    type: OnDelete
```

Khi người vận hành sửa image, env hoặc một trường khác trong `spec.template`:

1. API server ghi nhận Pod template mới trong DaemonSet.
2. DaemonSet controller **không tự động xóa những Pod cũ** chỉ để cập nhật template.
3. Các Pod cũ tiếp tục chạy với cấu hình đã được tạo trước đó, nếu không có nguyên nhân khác khiến chúng bị thay thế.
4. Khi **một Pod cũ bị xóa** (hoặc mất vì nguyên nhân khác), controller tạo Pod thay thế trên node đủ điều kiện theo **template mới nhất**.
5. Khi node mới đủ điều kiện xuất hiện, Pod vừa được tạo trên node đó cũng dùng **template hiện tại**, không nhất thiết cùng phiên bản với các Pod cũ đang chạy.

Vì thế, với OnDelete, trong thời gian chuyển đổi có thể tồn tại **nhiều phiên bản agent khác nhau theo node**. Đây vừa là khả năng kiểm soát thủ công, vừa là một rủi ro drift cần theo dõi.

### 4.1. So sánh RollingUpdate và OnDelete

| Tiêu chí | RollingUpdate | OnDelete |
| --- | --- | --- |
| Khi `spec.template` thay đổi | Controller **tự động** thay Pod theo chính sách | Pod cũ **không tự được thay** chỉ vì template đổi |
| Điều khiển tốc độ | `maxUnavailable`/`maxSurge` cùng readiness/availability | Người vận hành hoặc automation quyết định **xóa Pod nào, khi nào** |
| Node mới xuất hiện | Pod theo template hiện tại | Pod theo template hiện tại |
| Hỗ trợ cập nhật từng nhóm node | Gián tiếp qua node eligibility hoặc quy trình rollout | Có thể chủ động chọn Pod/node để xóa; phải có runbook rõ |
| Rủi ro lớn | Lỗi Pod template lan đến nhiều node theo rollout | Hệ thống chạy lẫn version lâu dài; lỗi thao tác xóa nhầm Pod |
| Kiểm tra hoàn tất | `rollout status` và số Pod updated/available | Cần kiểm tra từng node và chủ động thay hết Pod cũ |
| Phù hợp hơn khi | Agent chịu được thay thế tự động, có readiness rõ và giới hạn gián đoạn | Agent nhạy cảm cần phê duyệt từng node hoặc quy trình maintenance có kiểm soát |

**OnDelete không phải `pause` của DaemonSet.** `kubectl rollout pause` là lệnh dành cho những controller hỗ trợ pause (điển hình Deployment), **không dùng như cách tạm dừng DaemonSet**. Khi chuyển DaemonSet sang OnDelete, thay đổi Pod template tiếp theo sẽ có hành vi OnDelete; việc này không quay ngược hay tự hủy những Pod đã được cập nhật trước đó.

### 4.2. Điểm rất dễ sai khi quan sát OnDelete

`kubectl get daemonset` vẫn có thể báo `DESIRED`, `CURRENT` và `READY` đều đạt số node mong muốn dù **Pod trên một số node còn chạy template cũ**. Cần xem riêng `UPDATED`/`updatedNumberScheduled` và Pod spec thực tế.

Một lệnh `kubectl rollout status` cũng có thể **chờ mãi tới timeout** (theo `--timeout`) khi vẫn còn Pod cũ, vì OnDelete không tự thay chúng để đạt tiến độ. Timeout ở đây có thể là **hệ quả đúng của chiến lược thủ công**, không phải lỗi scheduler.

Nếu bạn định dùng OnDelete để cập nhật đúng một nhóm node, cần bảng xác nhận:

- Node nào đã cập nhật phiên bản?
- Node nào vẫn còn Pod cũ?
- Trạng thái readiness và agent health có đạt không?
- Đã có dấu hiệu lỗi ở log, network, metrics hay storage chưa?
- Có đủ điều kiện chuyển sang node tiếp theo không?

## 5. Các field và chỉ số cần hiểu khi giám sát

`DaemonSet.status` cung cấp một số counter để đọc cùng nhau:

| Field | Câu hỏi | Diễn giải |
| --- | --- | --- |
| `desiredNumberScheduled` | Có bao nhiêu node được DaemonSet xác định là cần Pod? | Mục tiêu theo điều kiện node và selector |
| `currentNumberScheduled` | Bao nhiêu node mong muốn đã có Pod của DaemonSet? | Không đồng nghĩa Pod đã Ready hoặc updated |
| `updatedNumberScheduled` | Bao nhiêu node mong muốn có Pod theo Pod template hiện tại? | Quan trọng nhất khi dùng OnDelete và theo dõi rollout |
| `numberReady` | Bao nhiêu node có DaemonSet Pod Ready? | Kiểm tra sức khỏe cơ bản, chưa chứng minh nghiệp vụ agent |
| `numberAvailable` | Bao nhiêu Pod/node được tính available theo điều kiện sẵn sàng? | Có thể bị ảnh hưởng bởi `minReadySeconds` |
| `numberUnavailable` | Bao nhiêu node mong muốn chưa có Pod available? | Liên quan ngân sách rollout và gián đoạn |
| `numberMisscheduled` | Có Pod DaemonSet trên node không còn nằm trong tập mong muốn? | Có thể do label/taint/node eligibility thay đổi |
| `observedGeneration` | Controller đã quan sát phiên bản spec nào? | Nếu thấp hơn `metadata.generation`, status có thể chưa phản ánh spec mới |

Truy vấn trực tiếp:

```bash
kubectl get daemonset node-agent -n daemonset-lab -o yaml

kubectl get daemonset node-agent -n daemonset-lab \
  -o jsonpath='{.status.desiredNumberScheduled}{" desired; "}{.status.updatedNumberScheduled}{" updated; "}{.status.numberReady}{" ready; "}{.status.numberAvailable}{" available\n"}'

kubectl get pods -n daemonset-lab -l app=node-agent -o wide
```

**Cẩn trọng với dữ liệu tức thời:** Status được cập nhật bất đồng bộ. Trong lúc chuyển chiến lược hoặc node bị thêm/xóa, các counter có thể tạm thời lệch khỏi điều bạn tính từ snapshot `kubectl get nodes`. Nếu `observedGeneration` chưa kịp, cần theo dõi thêm trước khi kết luận controller không hoạt động.

## 6. Lựa chọn thông số rollout theo rủi ro

### 6.1. `maxUnavailable`: tốc độ đổi lấy mức độ gián đoạn

Giả sử DaemonSet có 20 node đủ điều kiện:

- `maxUnavailable: 1`: thường giới hạn tối đa một node không available do quá trình rolling update tại một thời điểm; phù hợp cách triển khai thận trọng.
- `maxUnavailable: "20%"`: ngân sách tương đương tối đa bốn node với ví dụ 20 node; rollout có thể nhanh hơn nhưng vùng ảnh hưởng lớn hơn nếu Pod mới lỗi.
- `maxUnavailable: 0` và `maxSurge: 1`: ưu tiên có Pod mới available trước khi thay cũ, nhưng cần agent có thể chạy chồng lấn và đủ capacity.

Với phần trăm, giá trị được làm tròn theo quy tắc Kubernetes. Phải xem số **node mong muốn thực tế** tại thời điểm rollout, vì nodeSelector/taints có thể làm tập node thay đổi.

Không nên chọn số lớn chỉ để đẩy nhanh upgrade hệ thống logging/security/CSI khi chưa đo ảnh hưởng. Mặt khác, `maxUnavailable: 1` trên cluster lớn có thể kéo dài rollout; phải cân bằng tiến độ bảo trì với độ tin cậy của dịch vụ và rủi ro lỗi đồng loạt.

### 6.2. `maxSurge`: giảm khoảng trống nhưng tăng chi phí

Surge hữu ích khi hai phiên bản agent **có thể chạy song song** mà không vi phạm ràng buộc tài nguyên hoặc cổng/socket. Ví dụ một exporter chỉ đọc thông số node có thể dễ chịu với surge hơn một daemon sở hữu độc quyền một thiết bị. Dù vậy, việc tạo thêm Pod vẫn có thể không thực hiện được nếu node đã sát memory/CPU limit hoặc quota namespace không cho phép.

Nếu bật surge làm Pod mới `Pending`, **đừng lập tức xóa Pod cũ bằng force** để giải phóng chỗ, nhất là với CNI/CSI. Hãy đọc Events, requests/limits, host port và ràng buộc ứng dụng; điều chỉnh chiến lược theo runbook.

### 6.3. `minReadySeconds` và readiness probe

Khi `minReadySeconds: 10`, Pod phải giữ Ready liên tục tối thiểu 10 giây mới được coi là available trong ngữ nghĩa của DaemonSet. Readiness probe cần kiểm tra điều kiện đủ ý nghĩa:

- Với log collector: agent có đọc được đường dẫn nguồn và xử lý hàng đợi đúng không?
- Với exporter: endpoint metrics có phản hồi đủ điều kiện không?
- Với network agent: health endpoint có phản ánh dataplane cần thiết không?

Readiness không thể bảo đảm mọi chức năng node agent đều đúng. Một Pod trả mã HTTP 200 nhưng không còn đẩy log vẫn có thể trông “xanh”; cần dashboard, log và kiểm tra chuyên biệt.

## 7. Lab A — RollingUpdate một DaemonSet không cần đặc quyền host

Lab dùng BusyBox chạy vòng lặp và in log kèm tên node. Nó **không mount hostPath**, không cần `privileged` và không tác động CNI/CSI hay file hệ thống. Mục đích là quan sát cơ chế controller, không phải xây dựng agent production.

### 7.1. Điều kiện thực hành

- Cluster lab có ít nhất một Linux worker node chạy được Pod và pull được image `busybox:1.36`.
- Đã cấu hình `kubectl` trỏ đúng context; có quyền tạo/xóa namespace và DaemonSet.
- Node đủ resources; kiểm tra taints nếu Pod không được schedule. Nếu cluster chỉ có control-plane node với taint mặc định, DaemonSet minh họa có thể không có Pod eligible; không thêm toleration rộng chỉ để demo trên control plane.
- Namespace `daemonset-lab` chỉ được tạo khi tên đó chưa dùng bởi người khác; không xóa namespace dùng chung.

Kiểm tra:

```bash
kubectl config current-context
kubectl get nodes -o wide
kubectl auth can-i create daemonsets.apps -n default

kubectl create namespace daemonset-lab
```

### 7.2. Viết manifest

Tạo file `daemonset-demo.yaml`:

```yaml
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: node-agent
  namespace: daemonset-lab
  labels:
    app: node-agent
spec:
  revisionHistoryLimit: 5
  minReadySeconds: 3
  selector:
    matchLabels:
      app: node-agent
  updateStrategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 1
      maxSurge: 0
  template:
    metadata:
      labels:
        app: node-agent
      annotations:
        example.com/lab-description: "DaemonSet rollout experiment"
    spec:
      nodeSelector:
        kubernetes.io/os: linux
      terminationGracePeriodSeconds: 20
      containers:
        - name: agent
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              trap 'echo "SIGTERM received"; exit 0' TERM INT
              echo ready > /tmp/ready
              while true; do
                echo "node=$NODE_NAME agent heartbeat"
                sleep 10
              done
          env:
            - name: NODE_NAME
              valueFrom:
                fieldRef:
                  fieldPath: spec.nodeName
          readinessProbe:
            exec:
              command: ["/bin/sh", "-c", "test -f /tmp/ready"]
            periodSeconds: 3
            timeoutSeconds: 2
          resources:
            requests:
              cpu: "20m"
              memory: "24Mi"
            limits:
              cpu: "100m"
              memory: "64Mi"
```

Giải thích:

1. `nodeSelector` lọc Linux node; taints/tolerations và lịch biểu thực tế còn quyết định Pod có chạy được không.
2. `maxUnavailable: 1`, `maxSurge: 0` cho một đợt cập nhật thận trọng, thay từng Pod mà không tạo hai Pod agent cùng lúc trên một node.
3. `NODE_NAME` lấy từ **Downward API**, giúp log cho biết Pod đang chạy trên node nào mà không cần quyền truy cập Kubernetes API trong container.
4. `readinessProbe` kiểm tra một marker local. Nó **chỉ phù hợp cho bài lab**, không phải kiểm tra sức khỏe thực của logging/network agent.
5. Resources nhỏ giúp lab nhẹ, nhưng phải tính tổng số Pod theo số node eligible.

### 7.3. Áp manifest và xác nhận mỗi node eligible có Pod

```bash
kubectl apply -f daemonset-demo.yaml

kubectl rollout status daemonset/node-agent \
  -n daemonset-lab --timeout=180s

kubectl get daemonset node-agent -n daemonset-lab -o wide
kubectl get pods -n daemonset-lab -l app=node-agent -o wide
kubectl describe daemonset node-agent -n daemonset-lab
```

Đối chiếu cột `NODE` của các Pod với các node đáp ứng điều kiện. Nếu DaemonSet có `DESIRED=0`, hãy kiểm tra nodeSelector, taints, worker nodes và node eligibility trước khi đánh giá lệnh rollout.

Xem log của **một** Pod thực tế:

```bash
kubectl get pods -n daemonset-lab -l app=node-agent
kubectl logs POD_NAME -n daemonset-lab -c agent --tail=20
```

Thay `POD_NAME` bằng tên nhận được; log sẽ có `node=... agent heartbeat`. Đây chỉ là bằng chứng container đang chạy, không đo được một agent production có hoàn thành trách nhiệm hay không.

### 7.4. Kích hoạt RollingUpdate bằng thay đổi Pod template

`kubectl set env` là cách đơn giản để sửa Pod template mà vẫn dùng cùng image:

```bash
kubectl set env daemonset/node-agent \
  -n daemonset-lab AGENT_REVISION=v2

kubectl rollout status daemonset/node-agent \
  -n daemonset-lab --timeout=180s

kubectl get daemonset node-agent -n daemonset-lab -o wide
kubectl get pods -n daemonset-lab -l app=node-agent -o wide
kubectl rollout history daemonset/node-agent -n daemonset-lab
```

Vì đang dùng `RollingUpdate`, controller dần thay Pod có template cũ bằng Pod có biến môi trường `AGENT_REVISION=v2`. Có thể mở terminal khác để theo dõi:

```bash
kubectl get pods -n daemonset-lab -l app=node-agent -w -o wide
```

Ngắt watch bằng **Ctrl+C**. Nếu cluster chỉ có một worker node, việc thay Pod có thể diễn ra quá nhanh để quan sát nhiều bước; điều đó không thay đổi ý nghĩa của chiến lược.

Để kiểm tra version trong Pod template thực tế, thay `POD_NAME`:

```bash
kubectl describe pod POD_NAME -n daemonset-lab
kubectl get daemonset node-agent -n daemonset-lab -o yaml
```

So `Environment`/`AGENT_REVISION` ở Pod với `spec.template.spec.containers` trong DaemonSet; xác nhận `updatedNumberScheduled` đã bằng `desiredNumberScheduled` sau rollout.

## 8. Lab B — Chuyển sang OnDelete và cập nhật từng Pod

Chỉ bắt đầu khi Lab A đã hoàn thành, agent hiện có ở phiên bản env `v2` và bạn đang làm việc trong namespace `daemonset-lab`.

### 8.1. Đổi chiến lược, không xóa Pod

Chuyển DaemonSet sang `OnDelete`:

```bash
kubectl patch daemonset node-agent -n daemonset-lab \
  --type=merge \
  -p '{"spec":{"updateStrategy":{"type":"OnDelete","rollingUpdate":null}}}'

kubectl get daemonset node-agent -n daemonset-lab \
  -o jsonpath='{.spec.updateStrategy.type}{"\n"}'
```

Phần `rollingUpdate: null` trong merge patch giúp loại cấu hình riêng của RollingUpdate khi chuyển sang OnDelete. Với manifest YAML toàn phần, đơn giản khai báo `updateStrategy.type: OnDelete` và bỏ `rollingUpdate`.

Khi mới đổi chiến lược mà **không** đổi template, các Pod đang chạy không cần thay chỉ vì thao tác đó.

### 8.2. Sửa Pod template khi OnDelete

```bash
kubectl set env daemonset/node-agent \
  -n daemonset-lab AGENT_REVISION=v3

kubectl get daemonset node-agent -n daemonset-lab \
  -o jsonpath='{.spec.updateStrategy.type}{"\t"}{.status.updatedNumberScheduled}{" updated / "}{.status.desiredNumberScheduled}{" desired\n"}'

kubectl get pods -n daemonset-lab -l app=node-agent -o wide
kubectl rollout history daemonset/node-agent -n daemonset-lab
```

Kỳ vọng:

- DaemonSet Pod template có `AGENT_REVISION=v3`.
- **Pod hiện có vẫn sử dụng `AGENT_REVISION=v2`** vì OnDelete không tự thay chúng.
- `updatedNumberScheduled` có thể **nhỏ hơn** `desiredNumberScheduled` cho đến khi các Pod cũ bị thay.

Nếu một Pod bị lỗi/mất đúng lúc này, controller có thể thay nó theo template `v3` mà **không cần thao tác xóa thủ công**. Do đó OnDelete không bảo đảm giữ nguyên 100% tập Pod cũ trước mọi loại sự cố.

### 8.3. Cho phép cập nhật một node bằng cách xóa đúng Pod lab

Liệt kê tên Pod và node trước:

```bash
kubectl get pods -n daemonset-lab -l app=node-agent -o wide
```

Chọn **một Pod do DaemonSet lab tạo**, ghi nhận node trong cột `NODE`, rồi mới thực hiện:

```bash
# CHỈ thực hiện với Pod của DaemonSet node-agent trong namespace lab
kubectl delete pod POD_NAME -n daemonset-lab --wait=true

kubectl get pods -n daemonset-lab -l app=node-agent -o wide
kubectl describe daemonset node-agent -n daemonset-lab
```

Controller tạo Pod thay thế trên node đủ điều kiện, với Pod template `v3`. Pod khác chưa bị xóa vẫn có thể chạy `v2`. **Không dùng `kubectl delete pods --all` hoặc selector rộng** để mô phỏng OnDelete trong cluster có thành phần hệ thống. Không force-delete Pod để “đẩy nhanh” controller khi node/network đang lỗi.

Kiểm tra Pod mới cùng node đã Ready và `AGENT_REVISION=v3` trước khi nghĩ đến việc tiếp tục. Khi cần cập nhật mọi node **bằng OnDelete**, quy trình maintenance nên chọn từng node theo danh sách, xóa Pod tương ứng, chờ bản mới sẵn sàng và kiểm tra health thực tế rồi mới chuyển tiếp.

### 8.4. Quay lại RollingUpdate để controller cập nhật các Pod còn cũ

Trong bài lab, thay vì xóa thủ công toàn bộ Pod còn lại, có thể chuyển lại chiến lược tự động:

```bash
kubectl patch daemonset node-agent -n daemonset-lab \
  --type=merge \
  -p '{"spec":{"updateStrategy":{"type":"RollingUpdate","rollingUpdate":{"maxUnavailable":1,"maxSurge":0}}}}'

kubectl rollout status daemonset/node-agent \
  -n daemonset-lab --timeout=180s

kubectl get daemonset node-agent -n daemonset-lab -o wide
kubectl get pods -n daemonset-lab -l app=node-agent -o wide
```

Khi switch về RollingUpdate, controller sẽ xử lý những Pod chưa khớp template mới nhất theo ngân sách đã cấu hình. Nếu lab có một node và Pod đó đã được xóa/thay thủ công ở bước trước, lần này có thể **không còn Pod cũ** để cập nhật; đó là kết quả hợp lệ.

**Không làm thao tác này với agent production** khi chưa kiểm tra tập node còn lại và mức độ an toàn của template mới. Chuyển sang RollingUpdate đồng nghĩa cho phép controller tự động tiếp tục trên các node chưa đổi.

## 9. Kiểm tra history, restart và rollback

### 9.1. Rollout history và undo

DaemonSet hỗ trợ quan sát lịch sử rollout:

```bash
kubectl rollout history daemonset/node-agent -n daemonset-lab
kubectl rollout history daemonset/node-agent \
  -n daemonset-lab --revision=2
```

Revision `2` chỉ là **ví dụ**; cần đọc số revision thực tế trước khi truy vấn hay quay lui. Khi một Pod template mới gây lỗi, bạn có thể cân nhắc:

```bash
kubectl rollout undo daemonset/node-agent -n daemonset-lab
kubectl rollout status daemonset/node-agent \
  -n daemonset-lab --timeout=180s
```

`rollout undo` hướng DaemonSet trở về **Pod template** của một revision trước, nếu revision đó vẫn được giữ. **Hành vi thay Pod sau undo vẫn chịu `updateStrategy` hiện tại**. Nếu DaemonSet đang ở `OnDelete`, việc đổi template về bản cũ **không tự buộc** tất cả Pod đang chạy bị thay; phải xác minh từng Pod hoặc chuyển chiến lược có chủ đích.

Rollback không khôi phục các tài nguyên nằm ngoài Pod template: ConfigMap, Secret, NetworkPolicy, Service, node configuration, dữ liệu lưu trữ hay hạ tầng CNI/CSI. Nếu có GitOps/Helm/controller khác, source of truth có thể áp lại template lỗi sau khi undo thủ công.

### 9.2. Rollout restart khác undo

```bash
kubectl rollout restart daemonset/node-agent -n daemonset-lab
```

`restart` cập nhật Pod template (thường bằng annotation thời điểm restart) để kích hoạt một lần thay Pod theo chiến lược hiện tại. Nó **không** chọn image từ revision trước. Với `RollingUpdate`, các Pod được thay dần; với `OnDelete`, các Pod cũ không tự bị xóa chỉ vì template thay đổi.

Không dùng `rollout restart` trên logging/CNI/CSI daemon chỉ để “thử xem lỗi có hết không”: tác động có thể trải rộng mọi node đủ điều kiện.

## 10. Khi nào chọn RollingUpdate, OnDelete hoặc điều chỉnh node pool?

### 10.1. Agent có thể thay từng Pod an toàn

Một metrics exporter nhỏ, đọc-only, có readiness/telemetry rõ và không giữ khóa độc quyền có thể phù hợp `RollingUpdate` với `maxUnavailable` thấp. Nếu cho chạy chồng lấn và đủ capacity, cân nhắc `maxSurge`. Trước khi đưa lên production, thử lỗi image, restart và drain trên node lab.

### 10.2. Agent chỉ được thay sau bước kiểm tra từng node

Một daemon có tác động sâu đến host hoặc phục vụ thành phần nhạy cảm có thể cần `OnDelete` theo quy trình:

1. Chọn node đã được phê duyệt.
2. Xác nhận redundancy và cửa sổ bảo trì.
3. Xác định chính xác Pod trên node đó.
4. Xóa Pod cũ theo cách kiểm soát được, chờ Pod thay thế.
5. Kiểm tra agent functionality và sức khỏe node.
6. Ghi nhận revision/node đã cập nhật rồi chuyển node kế tiếp.

**OnDelete chỉ cung cấp cơ chế API**, không tự thực hiện kiểm thử, phê duyệt hoặc bảo vệ dữ liệu.

### 10.3. Cập nhật theo nhóm node

Với cluster lớn hoặc có topology nhiều vùng, có thể dùng node labels/node affinity, pool riêng hoặc nhiều DaemonSet với selector **không chồng lấn**, tùy kiến trúc và khả năng quản trị. Cần kiểm soát quyền sửa labels của node và tránh việc một node vô tình có **hai bản agent cùng chạy** hoặc không bản nào chạy.

Chỉ đổi `nodeSelector` có thể làm DaemonSet tạo/xóa Pod trên nhiều node, không phải cách canary “không ảnh hưởng gì”. Với CNI/CSI hoặc node agent nền tảng, phải dùng hướng dẫn triển khai nâng cấp do hệ thống đó cung cấp.

### 10.4. Bảng quyết định

| Tiêu chí | RollingUpdate | OnDelete |
| --- | --- | --- |
| Chấp nhận gián đoạn ngắn trên một số node | Có, với ngân sách kiểm soát | Có thể chủ động chọn node/bảo trì |
| Cần controller tự hoàn tất rollout | Phù hợp | Không phù hợp nếu không có automation xóa Pod cũ |
| Cần phê duyệt từng node | Cần giải pháp điều phối khác bổ sung | Phù hợp hơn |
| Muốn giữ ổn định version trên tất cả node trong lúc cập nhật | Có thể đạt sau rollout; giai đoạn chuyển tiếp vẫn lẫn version | Có thể lẫn version kéo dài nếu quên cập nhật |
| Có thể chạy hai agent cùng node | Có thể cân nhắc `maxSurge > 0` | Không phải tính năng mặc định của OnDelete |
| Cần giới hạn blast radius khi agent lỗi | Chọn `maxUnavailable` thấp, monitor và rollback | Cập nhật chọn lọc từng node, monitor |

## 11. Chẩn đoán khi DaemonSet không hoàn tất rollout

### 11.1. Trình tự điều tra

Ưu tiên thao tác **chỉ đọc**:

```bash
kubectl get daemonset node-agent -n daemonset-lab -o wide
kubectl describe daemonset node-agent -n daemonset-lab
kubectl get daemonset node-agent -n daemonset-lab -o yaml
kubectl get pods -n daemonset-lab -l app=node-agent -o wide
kubectl get events -n daemonset-lab \
  --sort-by=.metadata.creationTimestamp
kubectl get nodes --show-labels
```

Nếu Pod đã xuất hiện, xem một Pod cụ thể:

```bash
kubectl describe pod POD_NAME -n daemonset-lab
kubectl logs POD_NAME -n daemonset-lab -c agent --tail=100
kubectl get pod POD_NAME -n daemonset-lab -o yaml
```

Khi điều tra production, không in Secret/token hoặc thông tin nhạy cảm vào hệ thống log công cộng. Việc xem `-o yaml` có thể làm lộ biến môi trường hoặc cấu hình không phù hợp nếu copy nguyên output ra kênh không bảo mật.

### 11.2. Bảng triệu chứng

| Triệu chứng | Nguyên nhân thường gặp | Xác minh và hướng xử lý |
| --- | --- | --- |
| `DESIRED=0` dù cluster có node | `nodeSelector`/node affinity không khớp, hoặc taint không được toleration | Kiểm tra node labels, taints, Pod template và điều kiện eligibility |
| `DESIRED > CURRENT` | Pod chưa được tạo/bind, node không phù hợp hoặc admission lỗi | `describe daemonset`, Events, scheduler, quota và RBAC/admission |
| Có Pod `Pending` | Thiếu resources, ràng buộc node/taint, image/volume hoặc hostPort | `describe pod`, `FailedScheduling`, CSI/CNI/port constraints |
| RollingUpdate đứng ở một Pod | Pod mới chưa Ready/Available và `maxUnavailable` đã sử dụng hết | Kiểm tra readiness, startup, image pull và node health |
| `ImagePullBackOff` trên nhiều node | Tag/digest sai, registry auth/mạng node | Xem image của template, Events, pull secret; sửa template rồi rollout lại |
| `CrashLoopBackOff` sau upgrade | Command/env/config/permission/liveness lỗi | Xem logs `--previous`, container state, resources và probes |
| `updatedNumberScheduled < desiredNumberScheduled`, Pod vẫn Ready | OnDelete còn Pod cũ hoặc RollingUpdate chưa xong | Đọc strategy, revision của từng Pod, không chỉ cột READY |
| OnDelete đổi env nhưng Pod không đổi | Đúng hành vi OnDelete | Xóa có chọn lọc Pod lab hoặc lập kế hoạch node-by-node |
| Rollout báo timeout | Pod chưa updated/available, readiness không đạt hoặc OnDelete chưa thay hết Pod | Đọc status, events, template, strategy và node eligibility |
| Surge làm Pod mới Pending | Thiếu CPU/memory, hostPort/socket/volume không cho hai Pod chạy | Kiểm tra capacity và đặc tính agent, giảm surge nếu không an toàn |
| Node mới không có agent | Node không được chọn, taint, image pull, admission hoặc scheduler | `get nodes --show-labels`, `describe node/pod/daemonset` |
| Có Pod trên node không còn được chọn | Node labels/taints đổi, status chưa reconcile hoặc Pod cũ đang terminating | Xem `numberMisscheduled` và sự kiện controller |

### 11.3. Rollout bị kẹt sau thay đổi chiến lược

Một kịch bản điển hình:

1. DaemonSet đang `RollingUpdate` và một số Pod đã sang version mới.
2. Người vận hành chuyển thành `OnDelete` khi còn Pod cũ.
3. Sau đó `kubectl rollout status` không hoàn thành vì `updatedNumberScheduled` vẫn thấp.

Giải pháp không phải lập tức xóa toàn bộ Pod. Hãy xác định **version nào đang chạy trên node nào**, mức độ ổn định của agent mới, thời điểm bảo trì và mục đích chuyển chiến lược. Nếu muốn tự động thay tiếp, quyết định chuyển về RollingUpdate với ngân sách an toàn; nếu muốn kiểm thử chọn lọc, tiếp tục OnDelete theo danh sách node và health checks.

### 11.4. Node drain và DaemonSet

`kubectl drain` thường yêu cầu xử lý riêng Pod do DaemonSet quản lý. Tùy chọn `--ignore-daemonsets` cho phép thao tác drain bỏ qua các Pod DaemonSet không thể xóa trực tiếp qua quy trình drain thông thường; **nó không có nghĩa DaemonSet Pods đã được evict hoặc agent đã dừng**.

Do đó đừng dùng drain như một cách thay tất cả Pod của DaemonSet để kích hoạt OnDelete. Việc bảo trì node, CNI/CSI driver, Pod eviction, system service và khả năng agent chạy trên node cordoned cần được điều phối theo runbook hạ tầng.

## 12. An toàn triển khai và khôi phục sau sự cố

Một bản cập nhật DaemonSet ảnh hưởng trực tiếp hạ tầng chạy ứng dụng. Trước khi thao tác trên môi trường quan trọng:

1. **Xác định agent và blast radius.** Nếu là log collector, rủi ro có thể là mất telemetry; nếu là CNI/CSI, rủi ro có thể là mất mạng/mount volume trên nhiều node.
2. **Chốt source of truth.** Kiểm tra template hiện hành, Git/Helm/Operator, image digest, registry, Secret/ConfigMap và revision muốn lên.
3. **Kiểm tra điều kiện node.** Danh sách node eligible, taints/labels, OS/arch, resource capacity và sự phân bố vùng.
4. **Kiểm tra khả năng chạy chồng lấn.** Chỉ bật surge khi agent không tranh cổng/socket/lock và không ảnh hưởng thiết bị.
5. **Chọn chiến lược rõ ràng.** RollingUpdate với ngân sách nhỏ hoặc OnDelete từng node; có kế hoạch xử lý Pod kẹt và timeout hữu hạn.
6. **Thiết kế tín hiệu health hữu ích.** Readiness của Pod, tính năng agent, node metrics, log shipping/CSI/CNI metrics và cảnh báo SLO.
7. **Giảm quyền.** Nếu agent cần hostPath/privileged/hostNetwork, review thật kỹ quyền và Pod Security Admission. Bài lab này không cần bất kỳ đặc quyền host nào.
8. **Giám sát trong và sau rollout.** `updatedNumberScheduled`, `numberReady`, `numberAvailable`, Events, tỉ lệ lỗi ứng dụng và tính sẵn sàng hạ tầng.
9. **Khôi phục có chủ đích.** Dùng rollback về template còn lịch sử hoặc áp manifest đã kiểm chứng; khôi phục ConfigMap/Secret/nền tảng phụ thuộc riêng nếu lỗi không nằm trong template.
10. **Đồng bộ thay đổi.** GitOps/Helm có thể ghi đè `kubectl set env`/`undo` thủ công. Sau incident, cập nhật nguồn khai báo trạng thái mong muốn để tránh lỗi tái phát.

**Không coi DaemonSet rollout complete là bằng chứng cluster an toàn.** CNI/CSI hoặc security agent có thể trả readiness mà vẫn sai hành vi thực tế. Cần bài test chuyên môn phù hợp loại agent: network connectivity, volume attach/mount, metrics scrape, log ingestion và kiểm tra trên nhiều loại node.

## 13. Dọn lab đúng phạm vi

Sau khi đã hoàn thành thực hành và xác nhận namespace `daemonset-lab` **do bạn tạo riêng**, có thể xóa DaemonSet rồi namespace:

```bash
kubectl delete daemonset node-agent -n daemonset-lab
kubectl delete namespace daemonset-lab
```

Nếu namespace được dùng chung, **không xóa namespace**; chỉ dọn đúng DaemonSet lab sau khi được phép. Lệnh xóa namespace xóa toàn bộ các tài nguyên namespaced bên trong, có thể ảnh hưởng PVC, Secret hoặc workload khác. Đừng dùng selector rộng hoặc tên gần giống DaemonSet hệ thống để dọn tài nguyên.

## 14. Câu hỏi tự kiểm tra

1. Vì sao DaemonSet không có `spec.replicas` như Deployment nhưng vẫn có `desiredNumberScheduled`?
2. Khi sửa `DaemonSet.metadata.annotations` mà không sửa `spec.template`, có chắc DaemonSet tạo Pod mới không?
3. `RollingUpdate` mặc định giải quyết việc thay Pod trên node như thế nào?
4. `maxUnavailable: 1` và `maxSurge: 0` khác gì `maxUnavailable: 0` và `maxSurge: 1`?
5. Vì sao surge có thể gây lỗi với agent sử dụng `hostPort` hoặc socket độc quyền trên host?
6. Khi chuyển DaemonSet sang `OnDelete` rồi sửa image, các Pod cũ có tự được thay không?
7. Nếu DaemonSet dùng OnDelete, node mới gia nhập sẽ dùng template cũ hay template hiện tại?
8. Tại sao `READY=DESIRED` không đồng nghĩa mọi node đang chạy revision mới?
9. Vì sao `kubectl rollout status` có thể timeout khi OnDelete mà scheduler và kubelet vẫn hoạt động bình thường?
10. `kubectl rollout restart` và `kubectl rollout undo` khác nhau thế nào?
11. Nếu DaemonSet OnDelete được undo về template cũ, các Pod đang chạy có tự quay về version cũ hết không?
12. Khi DaemonSet network agent update lỗi trên nhiều node, vì sao không nên force-delete hàng loạt Pod?
13. `kubectl drain --ignore-daemonsets` có xóa/evict Pod của DaemonSet không?
14. Những kiểm tra ngoài `Pod Ready` nào có ý nghĩa đối với logging, CSI hoặc CNI agent?

**Gợi ý:** (1) số Pod phụ thuộc node eligible; (2) không, phải đổi Pod template; (3) controller tự thay từng bước theo ngân sách; (4) cấu hình thứ hai có thể tạo Pod mới trước khi dừng Pod cũ nhưng dùng thêm tài nguyên; (5) hai instance có thể xung đột; (6) không; (7) template hiện tại; (8) Pod cũ vẫn có thể Ready; (9) chưa chủ động xóa Pod cũ nên updated chưa đạt; (10) restart yêu cầu tạo lại Pod bằng template mới được thay annotation, undo khôi phục template revision cũ; (11) không, OnDelete cần Pod được thay; (12) có thể làm mất chức năng hạ tầng; (13) không; (14) kiểm thử log shipping, network connectivity, attach/mount volume và chỉ số chuyên biệt.

## Tổng kết

DaemonSet đặt một Pod lên **mỗi node đủ điều kiện** theo chính sách lựa chọn node, không dựa trên số replica cố định. Khi Pod template thay đổi, **`RollingUpdate`** tự thay Pod theo ngân sách `maxUnavailable`/`maxSurge`, còn **`OnDelete`** để Pod cũ chạy tiếp và chỉ sử dụng template mới khi những Pod đó bị xóa hoặc cần tạo lại. Vì vậy, lựa chọn chiến lược là lựa chọn về **tốc độ, quyền kiểm soát, tính sẵn sàng và blast radius**.

Khi vận hành an toàn, cần đọc đồng thời `desiredNumberScheduled`, `updatedNumberScheduled`, `numberReady`, `numberAvailable`, Pod/Node Events và sức khỏe thật của agent; đừng suy ra việc cập nhật hoàn tất chỉ từ số Pod Ready. `maxSurge` không phù hợp với mọi daemon, `OnDelete` có thể để hệ thống chạy lẫn phiên bản, và rollback chỉ khôi phục Pod template chứ không bảo đảm khôi phục hạ tầng phụ thuộc. Chọn chiến lược dựa trên rủi ro của **agent đang chạy trên từng node**, thử trong lab và đồng bộ lại nguồn trạng thái mong muốn sau mỗi thay đổi.
