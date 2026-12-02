# Quản lý tác vụ cần xuất hiện trên từng nút thực thi

Một số tiến trình nền cần chạy trên từng node của Kubernetes thay vì chạy theo số replica tùy ý. Ví dụ thường gặp là agent thu thập log, agent giám sát tài nguyên, thành phần mạng, plugin lưu trữ hoặc tiến trình bảo vệ node. Khi cluster thêm node, các tiến trình này cần xuất hiện trên node mới; khi node bị loại bỏ, Pod tương ứng cũng kết thúc theo vòng đời node.

Kubernetes dùng **DaemonSet** để duy trì một Pod trên mỗi node phù hợp với điều kiện lựa chọn. DaemonSet phù hợp với workload gắn với tài nguyên hoặc hoạt động ở cấp node. Nó không phải cơ chế chạy một số lượng worker bất kỳ và không tự bảo đảm ứng dụng nghiệp vụ có đúng một bản sao trên toàn cluster. Số Pod được tạo phụ thuộc tập node đủ điều kiện, selector, affinity, toleration và khả năng cấp phát tài nguyên.

## DaemonSet giải quyết bài toán gì?

Deployment duy trì số replica mong muốn trên cluster. Scheduler có thể đặt các replica đó lên những node phù hợp, nhưng không có cam kết mỗi node đều có một Pod. DaemonSet có mục tiêu khác: giữ một Pod cho mỗi node thỏa điều kiện.

Các trường hợp sử dụng phổ biến:

- **Log agent:** đọc log container hoặc log hệ thống từ filesystem trên node rồi chuyển đến hệ thống tập trung.
- **Node monitoring:** thu thập CPU, memory, filesystem, network và trạng thái phần cứng của từng node.
- **Network agent:** chạy thành phần CNI hoặc agent xử lý mạng tại mỗi node theo kiến trúc của plugin.
- **Storage agent:** cung cấp thành phần node của CSI driver để mount/unmount volume.
- **Security agent:** giám sát tiến trình, cấu hình hoặc hoạt động trên node theo chính sách bảo mật.

DaemonSet thường chạy trong namespace dành cho thành phần nền tảng, ví dụ `kube-system` hoặc namespace riêng của đội vận hành. Quyền truy cập host filesystem, network namespace, device hoặc API server phải được giới hạn theo đúng nhu cầu của agent.

## DaemonSet duy trì Pod theo node đủ điều kiện

DaemonSet controller theo dõi danh sách node và trạng thái Pod do DaemonSet quản lý. Với mỗi node đủ điều kiện, controller bảo đảm có Pod tương ứng. Khi có node mới phù hợp, controller tạo Pod cho node đó. Khi node bị xóa, Pod gắn với node đó cũng được dọn theo vòng đời tài nguyên.

Một node được xem là đủ điều kiện dựa trên các ràng buộc của Pod template, bao gồm `nodeSelector`, `nodeAffinity` và taint/toleration. Pod vẫn phải vượt qua các kiểm tra scheduling như CPU/memory requests, tài nguyên mở rộng, volume và các ràng buộc khác. DaemonSet không thể buộc Pod chạy trên node không đáp ứng các điều kiện này.

```mermaid
flowchart TD
    A[DaemonSet controller theo dõi cluster] --> B[Đọc danh sách node]
    B --> C{Node khớp selector/affinity và toleration?}
    C -->|Không| D[Không tạo Pod cho node]
    C -->|Có| E[Đảm bảo có Pod của DaemonSet trên node]
    E --> F[Scheduler kiểm tra tài nguyên và ràng buộc]
    F --> G{Có thể lập lịch?}
    G -->|Có| H[Pod được gán node và khởi chạy]
    G -->|Không| I[Pod chưa được lập lịch; kiểm tra event]
    H --> J[Agent hoạt động trên node]
    B --> K[Node mới xuất hiện]
    K --> C
```

Với mỗi node phù hợp, DaemonSet thường duy trì một Pod. Nếu Pod bị xóa hoặc container lỗi, controller/kubelet phối hợp tạo lại hoặc restart theo vòng đời workload. Nếu node không còn khớp điều kiện, DaemonSet controller có thể xóa Pod khỏi node đó. Thay đổi label hoặc taint vì vậy có thể làm thay đổi tập node mục tiêu.

DaemonSet không tạo Service để phân phối traffic cho các Pod. Nếu agent cần một endpoint quản trị hoặc API nội bộ, có thể tạo Service riêng với selector phù hợp; việc khám phá và cân bằng traffic là bài toán khác với đảm bảo một Pod trên mỗi node.

## Phân biệt DaemonSet, Deployment và Job

| Controller | Mục tiêu chính | Cách xác định số Pod |
|---|---|---|
| Deployment | Chạy ứng dụng lâu dài và duy trì số replica. | `spec.replicas`; scheduler chọn node phù hợp. |
| DaemonSet | Chạy một Pod trên mỗi node đủ điều kiện. | Số node khớp điều kiện và có thể lập lịch. |
| Job | Hoàn thành một công việc hữu hạn. | `completions`, `parallelism` và trạng thái hoàn tất. |
| CronJob | Tạo Job theo lịch. | Lịch chạy và chính sách concurrency/history. |

Ví dụ, API cần 6 replica nên dùng Deployment. Log collector cần chạy trên mọi node Linux nên dùng DaemonSet. Một tác vụ nén backup chạy một lần rồi kết thúc nên dùng Job. Chạy một worker trên từng node chỉ vì muốn tăng số worker không phải lý do đủ để dùng DaemonSet; cần xác định worker có thật sự cần truy cập tài nguyên cục bộ của node hay không.

## Chọn node bằng nodeSelector và node affinity

DaemonSet có thể giới hạn node mục tiêu bằng `nodeSelector` hoặc `nodeAffinity`. Ví dụ agent chỉ chạy trên node Linux:

```yaml
spec:
  template:
    spec:
      nodeSelector:
        kubernetes.io/os: linux
```

`nodeSelector` yêu cầu node có đủ các cặp label chỉ định. Nếu cần biểu thức phức tạp hơn, dùng `nodeAffinity`:

```yaml
spec:
  template:
    spec:
      affinity:
        nodeAffinity:
          requiredDuringSchedulingIgnoredDuringExecution:
            nodeSelectorTerms:
              - matchExpressions:
                  - key: node-pool
                    operator: In
                    values:
                      - observability
                      - general
```

Với `requiredDuringSchedulingIgnoredDuringExecution`, node phải thỏa điều kiện tại thời điểm scheduling. Phần `IgnoredDuringExecution` có nghĩa thay đổi label sau khi Pod đã chạy không tự động buộc kubelet dừng Pod ngay; controller DaemonSet có thể đánh giá lại node và điều chỉnh Pod theo trạng thái mong muốn. Cần kiểm tra tác động khi thay đổi label dùng làm selector.

Node label phải được quản lý có chủ đích. Nếu một agent cần chạy trên cả node control-plane và worker, không nên giả định tất cả node có cùng label. Hãy kiểm tra label thực tế bằng `kubectl get nodes --show-labels` và viết điều kiện rõ ràng.

## Toleration và node taint

Node taint có thể ngăn Pod thông thường được lập lịch lên node. DaemonSet controller tự thêm một số toleration cho các điều kiện node phổ biến để các agent nền tảng có thể tiếp tục được tạo trong các tình huống node đang không khỏe hoặc đã bị cordon. Tuy nhiên, DaemonSet không tự động bỏ qua mọi taint tùy chỉnh.

Ví dụ node pool observability có taint:

```bash
kubectl taint nodes worker-05 dedicated=observability:NoSchedule
```

DaemonSet muốn chạy trên node đó cần toleration tương ứng:

```yaml
spec:
  template:
    spec:
      tolerations:
        - key: dedicated
          operator: Equal
          value: observability
          effect: NoSchedule
```

Toleration cho phép Pod được xem xét trên node có taint tương ứng; nó không buộc scheduler chọn node đó. Node affinity/selector vẫn cần khớp và node phải đủ tài nguyên.

Kubernetes tự thêm một số toleration cho Pod DaemonSet, chẳng hạn các taint liên quan `not-ready`, `unreachable`, `disk-pressure`, `memory-pressure`, `pid-pressure` và `unschedulable`. Toleration `network-unavailable` có thể được thêm trong một số cấu hình như Pod dùng `hostNetwork`. Danh sách và hành vi cụ thể phụ thuộc phiên bản Kubernetes; hãy kiểm tra Pod spec thực tế thay vì dựa vào giả định rằng DaemonSet tolerates mọi taint.

## Ví dụ DaemonSet cho log agent

Ví dụ sau chạy một log agent trên các node Linux có label phù hợp. Agent đọc thư mục log của host ở chế độ chỉ đọc và khai báo requests/limits để scheduler tính tài nguyên.

```yaml
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: node-log-agent
  namespace: observability
spec:
  selector:
    matchLabels:
      app: node-log-agent
  updateStrategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 1
  template:
    metadata:
      labels:
        app: node-log-agent
    spec:
      nodeSelector:
        kubernetes.io/os: linux
      containers:
        - name: agent
          image: registry.example.com/observability/log-agent:1.8.0
          args:
            - --path=/host/var/log
          resources:
            requests:
              cpu: 50m
              memory: 100Mi
            limits:
              cpu: 500m
              memory: 300Mi
          volumeMounts:
            - name: host-logs
              mountPath: /host/var/log
              readOnly: true
      volumes:
        - name: host-logs
          hostPath:
            path: /var/log
            type: Directory
```

Đây là cấu hình minh họa; image, tham số và đường dẫn log phải theo agent thực tế. Thư mục `/var/log` trên các node có thể khác nhau theo hệ điều hành và cấu hình container runtime. Nếu đường dẫn không tồn tại, `hostPath.type: Directory` khiến mount thất bại; chỉ dùng `DirectoryOrCreate` khi việc tự tạo thư mục trên host là hành vi được chấp nhận.

Selector của DaemonSet phải khớp với label trong Pod template. `maxUnavailable: 1` giới hạn số Pod DaemonSet không khả dụng trong quá trình rolling update theo chính sách cập nhật. Với cluster lớn, có thể cân nhắc giá trị phần trăm để cập nhật theo từng phần của tập node.

## Tác động của hostPath, hostNetwork và quyền đặc biệt

DaemonSet thường cần tích hợp với node, vì vậy có thể cần quyền truy cập cao hơn ứng dụng thông thường. Những quyền này làm tăng phạm vi ảnh hưởng nếu agent bị khai thác hoặc cấu hình sai.

| Cấu hình | Mục đích có thể có | Rủi ro và kiểm soát |
|---|---|---|
| `hostPath` | Đọc log, socket runtime hoặc dữ liệu hệ thống trên node. | Mount đúng đường dẫn, ưu tiên read-only, tránh mount toàn bộ host filesystem. |
| `hostNetwork: true` | Dùng network namespace của node hoặc bind port node. | Có thể xung đột port và mở endpoint ra mạng node; giới hạn port/interface. |
| `hostPID: true` | Quan sát tiến trình host cho agent bảo mật/monitoring. | Cho phép quan sát tiến trình host; chỉ cấp khi thực sự cần. |
| `privileged: true` | Truy cập device hoặc thao tác kernel/network đặc biệt. | Quyền rất rộng; ưu tiên capability cụ thể hoặc thiết kế ít đặc quyền hơn. |
| `hostPort` | Mở port cố định trên từng node. | Xung đột khi nhiều Pod cùng bind hoặc agent khác đã dùng port. |
| ServiceAccount/RBAC | Đọc metadata node, Pod hoặc tài nguyên cluster. | Chỉ cấp API verb và resource cần thiết; không dùng quyền cluster-admin mặc định. |

Nếu agent chỉ cần đọc log, không nên bật `privileged`, `hostPID` hoặc `hostNetwork` theo thói quen. Nếu cần socket container runtime, hãy mount đúng socket và hiểu rằng quyền truy cập socket có thể tương đương quyền điều khiển container trên node.

Kubernetes Secret hoặc credential dùng để gửi dữ liệu ra hệ thống ngoài phải được cấp riêng cho agent, không đóng trong image. Không ghi token, certificate private key hoặc toàn bộ environment vào log agent.

## Tính tài nguyên theo số node

DaemonSet tạo Pod trên mỗi node đủ điều kiện, vì vậy tổng tài nguyên tiêu thụ tăng theo số node. Nếu mỗi agent request 100m CPU và 200Mi memory, cluster có 40 node đủ điều kiện sẽ cần khoảng 4 CPU và 8.000Mi memory requests cho agent, chưa tính overhead và các container khác.

Khi lập kế hoạch capacity, cần xem:

- Số node theo từng pool và số node có thể được autoscaler thêm.
- Requests/limits của mỗi agent và số container phụ đi kèm.
- Tài nguyên dành cho kubelet, runtime, CNI/CSI và các agent hệ thống khác.
- CPU/memory burst khi node khởi động hoặc log tăng đột biến.
- Giới hạn Pod trên node, IP Pod và tài nguyên mở rộng.
- Tác động khi nhiều DaemonSet cùng cập nhật hoặc khởi động sau node reboot.

Requests quá thấp có thể làm agent bị tranh chấp CPU/memory, mất log hoặc chậm phát hiện sự cố. Requests quá cao làm giảm capacity dành cho workload nghiệp vụ và có thể khiến Pod DaemonSet không lập lịch được trên node nhỏ. Đo mức dùng thực tế trên node đại diện và kiểm thử khi node ở tải cao.

## Vòng đời khi node được thêm, cordon, drain hoặc xóa

DaemonSet gắn chặt với vòng đời node:

- **Node mới:** nếu node thỏa selector/affinity và toleration, DaemonSet controller tạo Pod tương ứng.
- **Node cordon:** node bị đánh dấu unschedulable cho Pod thông thường. Pod DaemonSet có toleration cho taint unschedulable nên vẫn có thể được tạo trên node đó; đây là hành vi có chủ đích để agent nền tảng vẫn tồn tại.
- **Node drain:** `kubectl drain` bỏ qua Pod do DaemonSet quản lý khi dùng `--ignore-daemonsets`; các Pod đó không được eviction như Pod workload thông thường.
- **Node shutdown hoặc xóa:** Pod trên node kết thúc cùng node; khi node mới hoặc node quay lại đủ điều kiện, DaemonSet bảo đảm Pod tương ứng.
- **Node đổi label/taint:** tập node đủ điều kiện có thể thay đổi; Pod có thể được tạo hoặc xóa theo kết quả đánh giá lại.

Drain không có nghĩa DaemonSet Pod được chuyển sang node khác. Mục tiêu của DaemonSet là giữ agent trên từng node, nên mỗi node còn lại đã có Pod riêng. Khi node được thay bằng node mới, controller tạo Pod mới trên node mới.

Ví dụ drain node để bảo trì:

```bash
# Xem các Pod trên node
kubectl get pods -A -o wide --field-selector spec.nodeName=worker-05

# Cordon node
kubectl cordon worker-05

# Drain workload thông thường; bỏ qua Pod do DaemonSet quản lý
kubectl drain worker-05 --ignore-daemonsets

# Sau bảo trì, cho phép node nhận workload trở lại
kubectl uncordon worker-05
```

Các lệnh chỉ minh họa quy trình. `--ignore-daemonsets` không xóa Pod DaemonSet và không thay thế việc kiểm tra các Pod khác, local data, PDB hoặc PVC. Nếu node bị xóa hẳn, agent trên node đó mất cùng node; autoscaler hoặc nền tảng cần tạo node thay thế khi có nhu cầu.

## Cập nhật DaemonSet

DaemonSet hỗ trợ hai update strategy chính:

| Strategy | Hành vi | Khi phù hợp |
|---|---|---|
| `RollingUpdate` | Controller thay Pod trên các node theo từng đợt, giới hạn số Pod không khả dụng bằng `maxUnavailable`. | Cập nhật agent theo tiến trình có kiểm soát. |
| `OnDelete` | Pod cũ chỉ được thay sau khi bị xóa; controller tạo Pod mới từ template hiện tại. | Cần tự kiểm soát node/đợt cập nhật hoặc phối hợp với bảo trì. |

Ví dụ cấu hình:

```yaml
spec:
  updateStrategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 10%
  minReadySeconds: 10
  revisionHistoryLimit: 5
```

Với `RollingUpdate`, `maxUnavailable` có thể là số nguyên hoặc phần trăm. Giá trị phần trăm được tính trên số Pod DaemonSet mong muốn; cần hiểu cách làm tròn và kích thước tập node để tránh cập nhật quá nhiều agent cùng lúc. `minReadySeconds` yêu cầu Pod duy trì Ready trong khoảng thời gian cấu hình trước khi được tính là Available. `revisionHistoryLimit` giới hạn số ControllerRevision cũ được giữ.

Một số phiên bản Kubernetes hỗ trợ `maxSurge` cho DaemonSet RollingUpdate để tạo Pod mới trước khi xóa Pod cũ trên node, nhưng khả năng và điều kiện áp dụng phụ thuộc phiên bản cluster. Nếu dùng, cần kiểm tra API version và tài liệu phiên bản đang vận hành; đồng thời tính đến việc hai agent cùng chạy tạm thời trên một node có thể xung đột hostPort, file lock hoặc tài nguyên host.

Không nên cập nhật đồng loạt agent nền tảng nếu agent đó tham gia mạng hoặc lưu trữ. Cập nhật CNI/CSI sai thứ tự có thể ảnh hưởng khả năng tạo Pod, mount volume hoặc giao tiếp của node. Hãy tuân theo quy trình nâng cấp của plugin và kiểm thử trên một nhóm node trước khi mở rộng.

## Quan sát trạng thái DaemonSet

DaemonSet status cung cấp số lượng Pod mong muốn, đang chạy, Ready, đã cập nhật và các Pod không nằm đúng tập node mục tiêu. Một số trường thường dùng:

| Trường status | Ý nghĩa |
|---|---|
| `desiredNumberScheduled` | Số node mà DaemonSet mong muốn có Pod. |
| `currentNumberScheduled` | Số node hiện có Pod của DaemonSet. |
| `numberReady` | Số Pod đang Ready. |
| `numberAvailable` | Số Pod đã Ready đủ thời gian `minReadySeconds`, nếu được áp dụng. |
| `numberUnavailable` | Số Pod chưa Available. |
| `updatedNumberScheduled` | Số Pod đang dùng template revision mới. |
| `numberMisscheduled` | Số Pod đang chạy trên node không còn nằm trong tập mong muốn. |

Các lệnh kiểm tra:

```bash
# Liệt kê DaemonSet
kubectl get daemonsets -A

# Xem trạng thái và điều kiện của DaemonSet
kubectl describe daemonset node-log-agent -n observability

# Xem Pod của agent và node tương ứng
kubectl get pods -n observability \
  -l app=node-log-agent -o wide

# Theo dõi rollout
kubectl rollout status daemonset/node-log-agent -n observability

# Xem lịch sử revision
kubectl rollout history daemonset/node-log-agent -n observability
```

Nếu `desiredNumberScheduled` lớn hơn `currentNumberScheduled`, có node mục tiêu chưa có Pod tương ứng. Nếu `currentNumberScheduled` cao nhưng `numberReady` thấp, Pod đã được tạo nhưng chưa sẵn sàng hoặc gặp lỗi runtime. Nếu `numberMisscheduled` khác 0, kiểm tra label, affinity, taint và trạng thái node.

## Chẩn đoán Pod DaemonSet không xuất hiện trên một node

Khi một node không có agent, kiểm tra theo thứ tự:

1. Node có ở trạng thái `Ready` và có label mà selector/affinity yêu cầu không?
2. Node có taint tùy chỉnh mà Pod chưa tolerates không?
3. DaemonSet selector có khớp Pod template và label được áp dụng không?
4. Node còn đủ CPU/memory, Pod capacity và tài nguyên mở rộng không?
5. Pod có được tạo nhưng `Pending`, `ImagePullBackOff`, `CreateContainerError` hoặc `CrashLoopBackOff` không?
6. Volume `hostPath`, socket, device hoặc quyền security context có tồn tại và cho phép truy cập không?
7. Registry, network, CNI hoặc credential pull image có hoạt động không?

Lệnh quan sát:

```bash
# Xem label, taint và trạng thái node
kubectl get nodes --show-labels
kubectl describe node worker-05

# Xem DaemonSet selector, template và status
kubectl describe daemonset node-log-agent -n observability

# Xem Pod, node và trạng thái
kubectl get pods -n observability \
  -l app=node-log-agent -o wide

# Xem event và log của Pod lỗi
kubectl describe pod <pod-name> -n observability
kubectl logs <pod-name> -n observability

# Xem event gần đây trong namespace
kubectl get events -n observability \
  --sort-by=.metadata.creationTimestamp
```

Nếu Pod chưa được tạo, xem selector, affinity, taint và trạng thái node. Nếu Pod đã tạo nhưng chưa chạy, đọc event scheduling, image pull, mount và container runtime. Không chỉ nhìn số Pod tổng của DaemonSet vì một agent có thể thiếu trên đúng node đang cần chẩn đoán.

## Thiết kế readiness và khả năng chịu lỗi của node agent

Một agent cần có health check phản ánh khả năng thực hiện nhiệm vụ. Process tồn tại không có nghĩa agent đã đọc được host log, kết nối được collector hoặc nạp được cấu hình.

Readiness probe có thể xác nhận agent đã khởi tạo và có thể thực hiện nhiệm vụ cốt lõi. Liveness probe nên phát hiện trạng thái nội bộ bị kẹt mà restart có thể khắc phục. Tránh để liveness phụ thuộc vào endpoint collector bên ngoài; nếu collector gián đoạn, tất cả agent trên node có thể restart đồng loạt và mất thêm log trong lúc phục hồi.

Với log agent, cần có buffer giới hạn, backpressure và chính sách xử lý khi collector mất kết nối. Buffer không giới hạn có thể làm đầy disk node. Với monitoring agent, cần giới hạn cardinality và tần suất scrape. Với network/storage agent, health check phải phối hợp với quy trình nâng cấp của plugin để tránh báo Ready trước khi dataplane hoặc mount path thực sự hoạt động.

## Lập kế hoạch tài nguyên và ưu tiên cho agent nền tảng

DaemonSet thường chạy trên mọi node, nên lỗi cấu hình requests hoặc image có thể ảnh hưởng đồng thời cả cluster. Hãy:

- Đặt requests đủ để scheduler dành capacity cho agent trên node nhỏ nhất dự kiến.
- Đặt limits có chủ đích; CPU limit quá thấp có thể làm agent bị throttling và bỏ lỡ sự kiện.
- Tính tổng requests của tất cả DaemonSet, kubelet và workload trên mỗi node.
- Kiểm thử khi log/metric tăng đột biến và khi nhiều agent khởi động sau reboot.
- Chọn `PriorityClass` phù hợp nếu agent thực sự thiết yếu cho vận hành node; không tùy tiện dùng `system-node-critical`.
- Tránh để agent chiếm hết tài nguyên khiến workload nghiệp vụ không thể lập lịch.

Agent phục vụ network hoặc storage có thể cần ưu tiên cao để node hoạt động đúng, nhưng mức ưu tiên phải theo thiết kế cluster. Preemption của Pod ưu tiên cao có thể đẩy Pod khác ra khỏi node; cần hiểu tác động và bảo đảm không tạo vòng lặp thiếu capacity.

## Runbook triển khai một DaemonSet mới

Trước khi triển khai:

1. Xác định agent có thật sự cần chạy trên từng node hay chỉ trên một nhóm node.
2. Liệt kê label, taint, architecture, OS và loại node cần hỗ trợ.
3. Xác định hostPath, socket, device, hostNetwork hoặc quyền đặc biệt tối thiểu.
4. Tính requests/limits theo số node và capacity còn lại.
5. Chọn namespace, ServiceAccount và RBAC tối thiểu.
6. Chọn image tag bất biến hoặc digest; kiểm tra image hỗ trợ OS/architecture của node.
7. Thử trên một nhóm node đại diện, theo dõi Pod Ready và chức năng agent.
8. Mở rộng selector đến các node còn lại và theo dõi DaemonSet status.
9. Kiểm tra log, metric, event và ảnh hưởng đến workload trên node.

Khi cập nhật:

1. Kiểm tra revision hiện tại, image digest và trạng thái tất cả agent.
2. Đọc release note của agent/plugin, đặc biệt với CNI, CSI và security agent.
3. Chọn `RollingUpdate` với `maxUnavailable` phù hợp hoặc `OnDelete` nếu cần kiểm soát thủ công.
4. Cập nhật trước trên một nhóm node có thể quan sát.
5. Theo dõi `updatedNumberScheduled`, `numberReady` và `numberUnavailable`.
6. Kiểm tra chức năng thực tế trên node sau cập nhật, không chỉ trạng thái Pod.
7. Nếu lỗi, dừng rollout và rollback revision khi phiên bản cũ tương thích với cấu hình/runtime hiện tại.

## Các sai lầm thường gặp

- Dùng Deployment khi yêu cầu thực tế là một agent trên mỗi node đủ điều kiện.
- Dùng DaemonSet cho worker nghiệp vụ có số lượng cần điều chỉnh độc lập với số node.
- Cho rằng DaemonSet tự tolerates mọi taint tùy chỉnh.
- Không khai báo node selector/affinity rõ ràng, khiến agent chạy trên cả node không hỗ trợ.
- Quên rằng Pod vẫn cần đủ requests và phải vượt qua scheduler.
- Mount toàn bộ host filesystem hoặc bật privileged/hostPID/hostNetwork mà không cần thiết.
- Dùng image chỉ hỗ trợ một kiến trúc trong cluster có nhiều loại node.
- Đặt requests quá thấp khiến agent thiếu tài nguyên khi node tải cao.
- Cập nhật CNI/CSI đồng loạt mà không theo quy trình plugin.
- Kỳ vọng `kubectl drain` xóa hoặc di chuyển Pod DaemonSet như Pod thông thường.
- Cho rằng `cordon` ngăn mọi Pod mới, kể cả DaemonSet Pod có toleration unschedulable.
- Chỉ kiểm tra số Pod tổng mà không kiểm tra node nào đang thiếu agent.

## Ghi nhớ

DaemonSet duy trì một Pod trên mỗi node phù hợp với selector, affinity và toleration. Nó phù hợp với log agent, monitoring agent, network/storage plugin và tiến trình quản trị node. Deployment quản lý số replica tùy ý, còn DaemonSet gắn số Pod với tập node đủ điều kiện.

Khi vận hành, hãy kiểm tra label/taint, tài nguyên, host access và quyền tối thiểu; hiểu hành vi khi node được thêm, cordon, drain hoặc xóa; cập nhật theo từng đợt và theo dõi trạng thái Ready trên từng node. DaemonSet không thay thế Service, Job hoặc cơ chế quản lý membership của ứng dụng stateful. Muốn cluster tự phục hồi đúng, agent phải vừa được đặt đúng node vừa có health check, tài nguyên và quy trình cập nhật phù hợp.
