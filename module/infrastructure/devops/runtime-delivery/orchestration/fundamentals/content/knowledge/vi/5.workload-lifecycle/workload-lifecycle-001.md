# Các giai đoạn chờ lập lịch, chuẩn bị môi trường, khởi động, chạy và kết thúc

## 1. Vòng đời workload là một chuỗi chuyển trạng thái

Một workload trên cluster không chuyển thẳng từ manifest sang trạng thái phục vụ người dùng. Kubernetes cần tiếp nhận yêu cầu, tìm node phù hợp, chuẩn bị môi trường chạy, tạo container, kiểm tra khả năng phục vụ và cuối cùng dừng tài nguyên khi workload được thay thế hoặc kết thúc. Mỗi giai đoạn có thành phần chịu trách nhiệm và tín hiệu quan sát riêng.

Có thể hình dung vòng đời của một Pod theo chuỗi sau:

```mermaid
flowchart TD
    A[Đối tượng Pod được API chấp nhận] --> B[Pending<br/>chờ lập lịch và chuẩn bị]
    B --> C[Scheduler gán node]
    C --> D[Kubelet chuẩn bị sandbox,<br/>mạng, volume và image]
    D --> E[Chạy init containers]
    E --> F[Khởi động application containers]
    F --> G[Running]
    G --> H{Pod có Ready?}
    H -- Chưa --> I[Tiếp tục khởi tạo,<br/>kiểm tra hoặc phục hồi]
    I --> H
    H -- Rồi --> J[Phục vụ workload]
    J --> K[Nhận yêu cầu kết thúc]
    K --> L[Ngừng nhận lưu lượng,<br/>preStop và SIGTERM]
    L --> M[Chờ tiến trình thoát]
    M --> N[Container dừng và Pod kết thúc]
```

Đây là mô hình khái quát. Trong thực tế, một Pod có thể lặp lại việc khởi động container sau lỗi, ở trạng thái Running nhưng chưa Ready, hoặc bị đánh dấu Unknown khi control plane không lấy được trạng thái từ node. Một workload controller như Deployment hoặc Job cũng có thể tạo Pod khác khi Pod cũ kết thúc.

Cần phân biệt hai cấp độ:

- **Vòng đời Pod:** trạng thái tổng quát của đối tượng Pod trong cluster, được thể hiện bằng trường status.phase và các condition.
- **Vòng đời container:** trạng thái của từng container trong Pod, thường là Waiting, Running hoặc Terminated.

Pod có thể ở phase Running trong khi một container đang chờ, đang khởi động lại hoặc chưa vượt qua readiness probe. Vì thế, chỉ nhìn phase không đủ để kết luận ứng dụng đã sẵn sàng nhận request.

Các Pod phase thường gặp:

| Pod phase | Ý nghĩa |
|---|---|
| Pending | Pod đã được API chấp nhận nhưng chưa hoàn tất việc chuẩn bị để chạy; có thể đang chờ scheduler, image, volume hoặc sandbox. |
| Running | Pod đã được gán node, các container đã được tạo và ít nhất một container đang chạy, khởi động hoặc khởi động lại. |
| Succeeded | Tất cả container đã kết thúc thành công và sẽ không được khởi động lại. Thường gặp ở Pod của Job đã hoàn thành. |
| Failed | Tất cả container đã kết thúc và ít nhất một container kết thúc với lỗi; Pod không còn được khởi động lại. |
| Unknown | Control plane không thể xác định trạng thái Pod, thường do mất liên lạc với node. |

## 2. Giai đoạn tiếp nhận yêu cầu và chờ lập lịch

Khi người dùng tạo Deployment, StatefulSet, Job hoặc Pod trực tiếp, yêu cầu được gửi tới kube-apiserver. API server xác thực, phân quyền, chạy các bước admission phù hợp và lưu object vào kho trạng thái. Controller tương ứng có thể tạo Pod từ Pod template. Pod mới thường bắt đầu với phase Pending.

Pending có nghĩa là Pod đã được API chấp nhận nhưng chưa hoàn tất quá trình thiết lập để chạy. Các nguyên nhân thường gặp gồm:

- Pod chưa được scheduler gán node.
- Không có node đáp ứng CPU, bộ nhớ hoặc tài nguyên được yêu cầu.
- Node selector, node affinity, taint/toleration hoặc topology spread constraint không phù hợp.
- PersistentVolume chưa được bind hoặc ràng buộc topology của volume chưa được đáp ứng.
- Yêu cầu tạo Pod có thể bị API từ chối nếu quota hoặc admission policy không cho phép; trường hợp này không tạo ra một Pod ở trạng thái Pending.
- Pod đã được gán node nhưng kubelet còn tải image hoặc chuẩn bị môi trường.

### Scheduler chọn node như thế nào?

Scheduler theo dõi các Pod chưa có spec.nodeName. Với mỗi Pod, scheduler đánh giá các node khả thi dựa trên yêu cầu và ràng buộc, sau đó chấm điểm các node còn lại để chọn vị trí phù hợp. Các yếu tố có thể bao gồm:

- CPU và bộ nhớ còn có thể cấp phát theo requests.
- Node selector, required node affinity và taints/tolerations.
- Pod affinity/anti-affinity và topology spread.
- Ràng buộc volume, zone và khả năng gắn thiết bị.
- Chính sách ưu tiên và điểm số của scheduler plugin.

Sau khi chọn node, scheduler ghi binding để Pod được gán cho node đó. Kubelet trên node nhận biết Pod được giao và bắt đầu chuẩn bị. Việc scheduler gán node thành công chỉ xác nhận quyết định placement; nó chưa chứng minh image đã tải, container đã chạy hoặc ứng dụng đã Ready.

Ví dụ, Pod yêu cầu 2 CPU và 4 GiB bộ nhớ. Cluster có ba node, nhưng chỉ một node còn đủ tài nguyên theo requests. Nếu node đó có taint mà Pod không toleration, Pod vẫn có thể Pending dù tổng tài nguyên toàn cluster nhìn qua có vẻ đủ. Khi chẩn đoán, cần đọc lý do cụ thể từ event và scheduler thay vì chỉ cộng tài nguyên của tất cả node.

Các lệnh kiểm tra:

```bash
# Xem phase, node và IP của Pod
kubectl get pods -n production -o wide

# Đọc condition, event và lý do Pod chưa được schedule
kubectl describe pod <pod-name> -n production

# Xem tài nguyên node và mức cấp phát
kubectl describe node <node-name>
```

Trong output của kubectl describe pod, các event như FailedScheduling thường cho biết scheduler không tìm được node phù hợp và nêu nguyên nhân như thiếu tài nguyên, taint hoặc ràng buộc volume.

## 3. Giai đoạn chuẩn bị môi trường trên node

Sau khi Pod được gán node, kubelet chịu trách nhiệm đưa Pod vào thực thi. Kubelet phối hợp với container runtime thông qua Container Runtime Interface (CRI). Các bước chuẩn bị có thể gồm:

1. Xác nhận cấu hình Pod và các tài nguyên liên quan.
2. Chuẩn bị Pod sandbox và cấu hình network namespace.
3. Container runtime gọi CNI plugin để thiết lập kết nối mạng và địa chỉ IP cho Pod trong quá trình tạo sandbox.
4. Chuẩn bị volume, mount dữ liệu và các nguồn cấu hình được khai báo.
5. Tải image còn thiếu theo image reference và image pull policy.
6. Khởi chạy init containers theo thứ tự, sau đó mới khởi chạy các application containers thông thường.

Thứ tự chi tiết và cách triển khai một số bước phụ thuộc runtime, CNI, CSI và loại volume. Điểm quan trọng là Pod đã được schedule nhưng vẫn có thể chưa có application container chạy được.

### Mạng và Pod sandbox

Runtime tạo môi trường cách ly cho Pod. CNI plugin cấu hình kết nối mạng theo cơ chế của cluster. Nếu CNI lỗi, Pod có thể mắc kẹt trong giai đoạn tạo sandbox hoặc không nhận được địa chỉ IP như mong đợi. Pod có thể đã được gán node nhưng chưa thể khởi động container bình thường.

### Volume và dữ liệu

Tùy loại storage, attach/detach controller hoặc CSI controller có thể thực hiện thao tác attach; kubelet và CSI node plugin phối hợp stage, publish và mount volume trên node. Nếu volume chưa sẵn sàng, Pod có thể bị giữ ở trạng thái chờ. Những nguyên nhân thường gặp gồm PersistentVolumeClaim chưa bound, storage backend không truy cập được, lỗi attach hoặc lỗi mount do quyền và filesystem.

### Image và cấu hình

Kubelet cần tải image nếu image chưa có sẵn trên node. Sai tên image, tag không tồn tại, registry không truy cập được, thiếu image pull secret hoặc lỗi chứng chỉ đều có thể làm container ở trạng thái Waiting. ErrImagePull và ImagePullBackOff là các reason thường gặp trong container status.

ConfigMap, Secret, projected volume và biến môi trường cũng phải được cung cấp theo cấu hình Pod. Nếu một nguồn cấu hình bắt buộc không thể được chuẩn bị, container có thể chưa khởi chạy.

Các lệnh hữu ích:

```bash
# Xem trạng thái từng container và init container
kubectl get pod <pod-name> -n production -o yaml

# Xem sự kiện gần đây trong namespace
kubectl get events -n production --sort-by=.lastTimestamp

# Xem log của init container đã chạy
kubectl logs <pod-name> -n production -c <init-container-name>

# Xem log kubelet/runtime trên node qua công cụ quản trị node
```

Không phải lỗi chuẩn bị nào cũng được thể hiện trong log ứng dụng: nếu container chưa được tạo thì cần xem event của Pod, log kubelet, runtime, CNI hoặc CSI ở node.

## 4. Giai đoạn khởi động container

Khi sandbox, mạng, volume, image và cấu hình đã sẵn sàng, kubelet yêu cầu runtime khởi chạy container. Các init container thông thường chạy theo thứ tự và phải hoàn tất thành công trước khi application containers bắt đầu. Kubernetes cũng hỗ trợ restartable init container dùng làm sidecar: container này được khai báo trong danh sách init container với restart policy riêng là Always và tiếp tục chạy cùng application containers. Init container thường dùng để chuẩn bị dữ liệu, kiểm tra điều kiện phụ thuộc hoặc tạo file cấu hình ban đầu.

Ví dụ:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: web-example
spec:
  restartPolicy: Always
  initContainers:
    - name: prepare
      image: busybox:1.36
      command: ["sh", "-c", "echo ready > /work/state"]
      volumeMounts:
        - name: work
          mountPath: /work
  containers:
    - name: web
      image: nginx:1.27
      ports:
        - containerPort: 80
      volumeMounts:
        - name: work
          mountPath: /work
  volumes:
    - name: work
      emptyDir: {}
```

Trong ví dụ, init container ghi một file vào volume emptyDir; application container dùng cùng volume. Nếu init container thất bại, kubelet sẽ thử lại theo restart policy và application container thông thường chưa được khởi động. Khi chẩn đoán Pod chưa chạy, hãy kiểm tra initContainerStatuses thay vì chỉ xem container chính.

### Ba trạng thái container

| Container state | Ý nghĩa | Dấu hiệu thường gặp |
|---|---|---|
| Waiting | Container chưa chạy; runtime hoặc kubelet đang chờ điều kiện | ContainerCreating, ErrImagePull, ImagePullBackOff, CreateContainerConfigError |
| Running | Tiến trình container đang chạy | Có startedAt, có thể có trạng thái Ready hoặc chưa Ready |
| Terminated | Container đã kết thúc | Có exit code, reason, thời điểm bắt đầu/kết thúc và có thể có message |

CrashLoopBackOff thường xuất hiện như một reason trong trạng thái chờ khi container liên tục thoát và kubelet đang áp dụng thời gian backoff trước lần khởi động tiếp theo. Đây không phải là một Pod phase. Cần đọc exit code và log của lần chạy hiện tại hoặc lần trước để tìm nguyên nhân.

Một container có thể kết thúc bình thường với exit code 0, ví dụ tiến trình xử lý batch hoàn tất. Điều đó không đồng nghĩa workload lỗi. Ngược lại, một web server có thể liên tục thoát với mã khác 0 và được restart theo chính sách của Pod.

## 5. Giai đoạn chạy và kiểm tra sức khỏe

Pod chuyển sang phase Running khi đã được gán node, các container đã được tạo và ít nhất một container đang chạy, đang khởi động hoặc đang khởi động lại theo định nghĩa trạng thái Pod. Phase này không đồng nghĩa tất cả container đều Ready hoặc ứng dụng đang phục vụ thành công.

Kubernetes cung cấp các tín hiệu condition và probe để mô tả tiến độ cũng như khả năng phục vụ:

- PodScheduled: Pod đã được gán node.
- Initialized: các init container thông thường đã hoàn tất; restartable init sidecar nếu có đã được khởi động.
- ContainersReady: các container trong Pod đã đạt trạng thái Ready.
- Ready: Pod đáp ứng điều kiện sẵn sàng; các readiness gate nếu có cũng được tính đến.

### Startup probe

Startup probe dành cho ứng dụng khởi động lâu. Khi startup probe chưa thành công, kubelet chưa chạy liveness probe và readiness probe của container đó. Nhờ vậy, một ứng dụng mất nhiều thời gian nạp dữ liệu hoặc khởi tạo cache không bị liveness probe kết luận chết quá sớm.

### Liveness probe

Liveness probe kiểm tra tiến trình có còn ở trạng thái cần thiết để tiếp tục chạy hay không. Nếu probe thất bại đủ số lần theo cấu hình, kubelet khởi động lại container. Probe này hữu ích khi ứng dụng có thể bị treo hoặc rơi vào trạng thái không thể tự phục hồi.

### Readiness probe

Readiness probe xác định container có thể nhận lưu lượng hay chưa. Khi readiness thất bại, container vẫn có thể tiếp tục chạy nhưng Pod không được xem là Ready; endpoint tương ứng thường bị loại khỏi tập endpoint sẵn sàng của Service. Khi readiness thành công trở lại, Pod có thể được đưa lại vào phục vụ.

Ví dụ cấu hình probe:

```yaml
containers:
  - name: api
    image: example/api:1.8.0
    ports:
      - containerPort: 8080
    startupProbe:
      httpGet:
        path: /startup
        port: 8080
      periodSeconds: 5
      failureThreshold: 30
    livenessProbe:
      httpGet:
        path: /healthz
        port: 8080
      periodSeconds: 10
      failureThreshold: 3
    readinessProbe:
      httpGet:
        path: /ready
        port: 8080
      periodSeconds: 5
      failureThreshold: 2
```

Ba probe trả lời ba câu hỏi khác nhau. Startup probe kiểm tra ứng dụng đã khởi động xong chưa; liveness probe kiểm tra có cần khởi động lại container không; readiness probe kiểm tra có nên gửi request mới tới container không. Không nên dùng một endpoint duy nhất với cùng ngữ nghĩa cho cả ba mục đích nếu hành vi phục hồi cần khác nhau.

### Restart policy và vòng lặp phục hồi

restartPolicy của Pod quy định cách kubelet xử lý container kết thúc:

| Chính sách | Hành vi |
|---|---|
| Always | Thử khởi động lại container khi container kết thúc, bất kể exit code. Đây là chính sách dùng cho Pod do Deployment quản lý. |
| OnFailure | Khởi động lại container khi container kết thúc với lỗi. |
| Never | Không khởi động lại container đã kết thúc. |

Restart policy áp dụng ở cấp Pod. Deployment yêu cầu Always; Job thường dùng OnFailure hoặc Never tùy cách thiết kế. Kubelet áp dụng backoff khi container liên tục thất bại để tránh restart quá nhanh. Khi cần xác định lỗi, đọc restartCount, lastState, reason, exit code và log lần trước:

```bash
# Xem trạng thái container, số lần restart và node
kubectl get pod <pod-name> -n production -o wide

# Xem log lần chạy trước của container
kubectl logs <pod-name> -n production -c api --previous

# Đọc condition và nguyên nhân
kubectl describe pod <pod-name> -n production
```

Khi Pod thuộc Deployment bị xóa hoặc không thể phục hồi, ReplicaSet controller có thể tạo Pod thay thế. Pod thay thế là object mới với UID mới; Pod không được di chuyển nguyên trạng từ node này sang node khác. Với Job, controller theo dõi việc hoàn thành công việc và tạo Pod theo chính sách retry của Job.

## 6. Giai đoạn kết thúc có kiểm soát

Pod có thể bắt đầu kết thúc khi người vận hành xóa Pod, Deployment thay thế phiên bản, node bị drain, node pressure kích hoạt eviction hoặc controller giảm số replica. Với Job, các container trong Pod có thể kết thúc khi tiến trình batch hoàn tất; object Pod ở phase Succeeded thường được giữ lại cho tới khi có chính sách dọn dẹp như TTL hoặc thao tác xóa riêng. Kết thúc Pod là một quy trình, không chỉ là thao tác xóa object khỏi API.

Khi API server chấp nhận yêu cầu xóa, Pod được đánh dấu deletionTimestamp và bắt đầu thời gian grace period. Kubelet trên node nhận biết yêu cầu kết thúc và phối hợp dừng container. Việc cập nhật EndpointSlice và shutdown trên node có thể diễn ra gần như đồng thời, nên không nên giả định mọi proxy đã ngừng gửi request trước khi ứng dụng bắt đầu thoát.

Trình tự thường gặp:

1. Pod được đánh dấu đang terminating; các thành phần điều phối cập nhật trạng thái endpoint để ngừng đưa request mới tới Pod theo cơ chế của Service.
2. Nếu có preStop hook, kubelet thực thi hook trong thời gian grace period.
3. Runtime gửi tín hiệu SIGTERM tới tiến trình container để ứng dụng có cơ hội đóng kết nối, hoàn tất request đang xử lý và giải phóng tài nguyên.
4. Kubelet chờ tiến trình thoát trong khoảng thời gian còn lại của grace period.
5. Khi hết thời gian, tiến trình chưa dừng có thể bị kết thúc cưỡng bức bằng SIGKILL; runtime hoàn tất việc dừng container và Pod được dọn dẹp.

Mặc định, terminationGracePeriodSeconds là 30 giây nếu không được cấu hình khác. Thời gian thực tế cần đủ cho ứng dụng ngừng nhận request, hoàn tất công việc đang chạy và đóng kết nối. preStop hook tiêu thụ thời gian trong grace period; hook không tạo thêm một khoảng chờ độc lập ngoài giới hạn đó.

Ví dụ:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: graceful-web
spec:
  terminationGracePeriodSeconds: 45
  containers:
    - name: web
      image: example/web:2.1.0
      lifecycle:
        preStop:
          exec:
            command: ["/bin/sh", "-c", "sleep 5"]
```

Ví dụ chỉ minh họa hook. Trong hệ thống thật, ứng dụng nên xử lý SIGTERM đúng cách và có cơ chế graceful shutdown phù hợp với framework. Một hook sleep đơn giản không đảm bảo request đã được xử lý xong.

### Endpoint và lưu lượng trong lúc kết thúc

Khi Pod bắt đầu terminating, EndpointSlice có thể đánh dấu endpoint là terminating và ready thường là false để tránh chọn endpoint đó cho lưu lượng mới. Trường serving có thể giúp thể hiện endpoint terminating còn đang phục vụ hay không trong một số tình huống. Việc cập nhật endpoint và proxy có độ trễ; ứng dụng vẫn cần chịu được request đang trên đường tới hoặc kết nối đang tồn tại khi quá trình kết thúc bắt đầu.

### Xóa thường và xóa cưỡng bức

Xóa Pod theo cách thông thường cho phép kubelet thực hiện graceful termination. Xóa cưỡng bức với grace period bằng 0 có thể loại object khỏi API trước khi xác minh tiến trình trên node đã dừng. Nếu node bị mất kết nối, tiến trình cũ có thể vẫn tồn tại trong khi controller tạo Pod thay thế ở node khác. Điều này có thể dẫn tới hai tiến trình cùng thực hiện một công việc hoặc cùng truy cập dữ liệu. Chỉ sử dụng force delete khi đã hiểu rõ tình trạng node và tác động của việc trùng lặp.

Finalizer cũng có thể giữ object ở trạng thái Terminating cho tới khi controller thực hiện bước dọn dẹp liên quan. Nếu Pod ở Terminating lâu, cần kiểm tra finalizer, node/kubelet, hook, thời gian grace period và tình trạng volume detach thay vì chỉ lặp lại lệnh xóa.

## 7. Những tín hiệu quan sát theo từng giai đoạn

| Giai đoạn | Tín hiệu cần xem | Câu hỏi chẩn đoán |
|---|---|---|
| Tiếp nhận và lập lịch | PodScheduled, FailedScheduling, scheduler events | Pod đã được gán node chưa? Ràng buộc nào chưa đáp ứng? |
| Chuẩn bị môi trường | Events, ContainerCreating, FailedMount, FailedCreatePodSandBox, image pull errors | Mạng, volume, image và cấu hình đã sẵn sàng chưa? |
| Khởi động | Init container status, container Waiting, exit code, startup probe | Bước chuẩn bị nào chưa hoàn tất? Tiến trình có khởi động được không? |
| Chạy | Pod conditions, restartCount, readiness/liveness, logs, metrics | Ứng dụng còn hoạt động và có thể nhận request không? |
| Kết thúc | deletionTimestamp, Pod Terminating, hook, grace period, finalizer, endpoint conditions | Vì sao Pod chưa dừng hoặc chưa được dọn dẹp? |

Các lệnh thường dùng trong quá trình kiểm tra:

```bash
# Theo dõi Pod thay đổi theo thời gian
kubectl get pods -n production -w

# Xem chi tiết trạng thái và event
kubectl describe pod <pod-name> -n production

# Đọc log container hiện tại
kubectl logs <pod-name> -n production -c api

# Đọc log lần chạy trước
kubectl logs <pod-name> -n production -c api --previous

# Xem rollout của Deployment
kubectl rollout status deployment/<deployment-name> -n production

# Xem endpoint của Service
kubectl get endpointslice -n production
```

Nên kết hợp trạng thái API với log kubelet/runtime, metrics và request thực tế. Một event có thể hết thời gian lưu giữ; một log có thể không còn sau khi container bị dọn; vì vậy hệ thống production cần thu thập log và metrics tập trung để giữ bằng chứng qua các lần restart và xóa Pod.

## 8. Tình huống thực hành: Pod đi qua các giai đoạn và gặp lỗi

Một Deployment yêu cầu ba replica cho dịch vụ orders. Khi rollout phiên bản mới, quan sát được các bước:

| Thời điểm | Quan sát | Diễn giải |
|---|---|---|
| T0 | Pod mới ở Pending; event có FailedScheduling | Scheduler chưa tìm được node phù hợp do requests hoặc ràng buộc placement. |
| T1 | Pod được gán node; ContainerCreating kéo dài | Scheduler đã hoàn thành; kubelet đang chuẩn bị sandbox, volume hoặc image. |
| T2 | Init container kết thúc với exit code khác 0 | Application container chưa bắt đầu; cần kiểm tra log và cấu hình init container. |
| T3 | Init container thành công; application container Running nhưng Pod chưa Ready | Tiến trình đã chạy nhưng readiness probe chưa thành công hoặc readiness gate chưa đạt. |
| T4 | Pod Ready; endpoint được cập nhật | Pod đủ điều kiện nhận lưu lượng mới qua Service. |
| T5 | Rollout thay thế Pod cũ; Pod cũ ở Terminating | Ứng dụng cần xử lý shutdown, đóng kết nối và thoát trong grace period. |

Nếu chỉ nhìn phase Running, người vận hành có thể bỏ qua lỗi readiness ở T3. Nếu chỉ nhìn Pod cũ đã biến mất khỏi danh sách sau force delete, cũng chưa chắc tiến trình cũ đã dừng an toàn trên một node mất kết nối. Phải ghép tín hiệu từ scheduler, kubelet, container runtime, endpoint và request thực tế để hiểu đầy đủ vòng đời.

## 9. Nguyên tắc thiết kế workload dễ vận hành

**Khai báo requests và limits phù hợp.** Requests giúp scheduler đặt Pod vào node có đủ tài nguyên được cấp phát; limits giới hạn mức sử dụng của container. Requests quá cao có thể làm Pod Pending, còn requests quá thấp có thể khiến node bị overcommit và workload cạnh tranh tài nguyên.

**Thiết kế probe theo hành vi ứng dụng.** Startup probe dành cho thời gian khởi động; readiness probe điều khiển việc nhận lưu lượng; liveness probe phát hiện tiến trình cần restart. Probe quá nhạy có thể tạo restart loop, còn probe quá lỏng có thể để Pod lỗi tiếp tục nhận request.

**Đảm bảo ứng dụng có graceful shutdown.** Xử lý SIGTERM, ngừng nhận công việc mới, hoàn tất hoặc hủy công việc đang chạy theo giới hạn thời gian, đóng kết nối và flush dữ liệu cần thiết. Đặt grace period dựa trên thời gian xử lý thực tế và phối hợp với timeout của load balancer, Service proxy và client.

**Không dựa vào một Pod duy nhất để đảm bảo sẵn sàng.** Replica và topology spread giúp phân tán rủi ro node/zone. PodDisruptionBudget có thể giới hạn số Pod sẵn sàng bị gián đoạn bởi các thao tác eviction tự nguyện, nhưng không ngăn mọi loại lỗi hoặc force delete.

**Thiết kế tiến trình khởi tạo có thể thử lại.** Init container và startup routine nên xử lý được retry, timeout và dependency chưa sẵn sàng. Tránh tạo side effect không thể lặp an toàn khi kubelet phải khởi động lại container.

**Giữ bằng chứng qua vòng đời.** Thu thập event, logs, metrics và traces tập trung. Gắn correlation ID cho request để có thể lần theo lỗi trước và sau khi container restart hoặc Pod được thay thế.

## 10. Tự kiểm tra

1. Pod ở phase Pending có luôn đồng nghĩa scheduler chưa tìm được node không? Nêu thêm hai nguyên nhân khiến Pod vẫn Pending sau khi đã được gán node.
2. Vì sao PodScheduled=True chưa chứng minh container đã chạy?
3. Phân biệt Waiting, Running, Terminated với các Pod phase Pending, Running, Succeeded, Failed.
4. Một container đang Running nhưng readiness probe thất bại. Điều gì xảy ra với container và lưu lượng từ Service?
5. CrashLoopBackOff là Pod phase hay container waiting reason? Bạn sẽ xem những trường và log nào để tìm nguyên nhân?
6. Khi Pod bị xóa, preStop, SIGTERM và grace period phối hợp ra sao? Điều gì có thể xảy ra nếu force delete một Pod trên node mất kết nối?

**Gợi ý trả lời:** Pending bao gồm cả thời gian chờ schedule lẫn chuẩn bị trên node, như image pull hoặc mount volume. PodScheduled chỉ cho biết đã gán node. Pod phase tóm tắt vòng đời của Pod, còn container state mô tả từng container. Readiness thất bại khiến Pod không sẵn sàng nhận lưu lượng mới nhưng container vẫn có thể chạy. CrashLoopBackOff là reason của trạng thái Waiting; cần kiểm tra restart count, lastState, exit code, events và logs trước đó. Khi kết thúc, hook chạy trong grace period, sau đó tiến trình nhận SIGTERM và có thể bị SIGKILL khi hết thời gian. Force delete có thể xóa object trước khi xác nhận tiến trình cũ đã dừng.
