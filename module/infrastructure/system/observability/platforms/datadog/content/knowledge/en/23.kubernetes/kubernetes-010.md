# Kubernetes Explorer và điều tra restart, pending, OOMKilled

Kubernetes Explorer giúp bắt đầu từ một workload bị ảnh hưởng, tìm đúng pod/container và đối chiếu trạng thái với metrics, logs, traces cùng Kubernetes events. Giá trị của công cụ nằm ở việc nối các bằng chứng đó theo cùng đối tượng và thời gian.

Ba triệu chứng thường gặp là container restart, pod Pending và container có lý do kết thúc OOMKilled. Chúng thuộc những lớp trạng thái khác nhau và có thể xuất hiện nối tiếp trong cùng một sự cố. Bài học hướng dẫn phân loại, điều tra và kiểm chứng nguyên nhân trước khi thay đổi hệ thống.

## 1. Bắt đầu bằng ảnh hưởng dịch vụ

Trước khi lọc trạng thái pod, ghi nhận triệu chứng người vận hành cần giải quyết:

- Số replicas sẵn sàng giảm.
- Deployment không hoàn thành rollout.
- Request tăng lỗi hoặc độ trễ.
- Job không chạy đúng hạn.
- Queue backlog tăng.
- Một nhóm node hoặc namespace bị ảnh hưởng.

Một pod restart một lần sau nhiều ngày và một pod restart liên tục trong năm phút có mức ưu tiên khác nhau. Một pod Pending trong quá trình scale-up ngắn cũng khác pod Pending kéo dài khiến thiếu năng lực phục vụ.

Ghi rõ:

| Thông tin | Ví dụ |
|---|---|
| Cluster | learning-staging |
| Namespace | payments |
| Workload | checkout |
| Khoảng sự cố | Trước, trong và sau rollout |
| Container cần điều tra | app hoặc sidecar cụ thể |
| Version/image | Phiên bản đang gặp triệu chứng |
| Ảnh hưởng | Ready replicas giảm và latency tăng |

Không bắt đầu bằng thao tác xóa pod chỉ để trạng thái chuyển màu. Pod mới khỏe tạm thời có thể che bằng chứng mà chưa giải quyết nguyên nhân.

## 2. Bảo đảm Explorer có đúng dữ liệu

Kubernetes Explorer hiển thị tài nguyên và ngữ cảnh mà hệ thống đã thu thập. Resource inventory, events, metrics, logs và traces là các nguồn cần xác nhận riêng.

Trong triển khai Agent thông thường, kiểm tra cluster name, Agent/Cluster Agent health và cấu hình Orchestrator Explorer. Ví dụ fragment Operator:

```yaml
spec:
  global:
    clusterName: learning-staging
  features:
    orchestratorExplorer:
      enabled: true
```

Với chart Agent:

```yaml
datadog:
  clusterName: learning-staging
  orchestratorExplorer:
    enabled: true
```

Các fragment được hợp nhất vào cấu hình hiện có; không thay toàn bộ cấu hình credentials hoặc workload. Tài liệu hiện hành mô tả Explorer mặc định bật trong nhiều triển khai Operator/Helm, nhưng vẫn cần xác nhận cấu hình hiệu lực. [Kubernetes Explorer](https://docs.datadoghq.com/containers/monitoring/kubernetes_explorer/).

### Events cần đường thu thập phù hợp

Ví dụ fragment Operator:

```yaml
spec:
  features:
    eventCollection:
      collectKubernetesEvents: true
```

Với chart và Cluster Agent:

```yaml
datadog:
  collectEvents: true
clusterAgent:
  enabled: true
  rbac:
    create: true
```

Kiểm tra quyền thực tế theo cách nền tảng quản lý RBAC. Không thêm các khóa này vào sai schema hoặc tạo thêm Agent chỉ để bật events. [Kubernetes event collection](https://docs.datadoghq.com/containers/kubernetes/configuration/#enable-kubernetes-event-collection).

Nếu Explorer có pod nhưng tab Logs trống, có thể log collection chưa bật hoặc không thu nguồn đó. Điều này khác với việc pod chưa từng ghi log.

## 3. Dùng Explorer để thu hẹp phạm vi

Trong Kubernetes Explorer:

1. Chọn loại tài nguyên cần xem, thường bắt đầu từ Pods hoặc workload.
2. Lọc cluster và namespace.
3. Thu hẹp bằng workload, labels hoặc tags thực tế.
4. Group theo node, workload hoặc version để tìm mẫu chung.
5. Chọn pod/container cần điều tra.
6. Đối chiếu trạng thái với Events, Metrics và Logs.

Explorer có bảng tài nguyên, cluster map và panel chi tiết; panel có các đường xem YAML, events cùng telemetry liên quan khi dữ liệu được thu. [Explorer usage](https://docs.datadoghq.com/containers/monitoring/kubernetes_explorer/#usage).

Ví dụ filter theo metadata đã có:

```text
kube_cluster_name:learning-staging kube_namespace:payments
label#app:checkout
```

Không giả định mọi cluster dùng đúng các tag hoặc label trong ví dụ. Chọn facets sẵn có và xác nhận danh sách kết quả.

### Grouping để phân biệt phạm vi sự cố

| Mẫu quan sát | Giả thuyết ban đầu |
|---|---|
| Chỉ version mới có lỗi | Thay đổi image/cấu hình của rollout |
| Nhiều workload cùng lỗi trên một node | Vấn đề node hoặc tài nguyên dùng chung |
| Chỉ container app lỗi, proxy khỏe | Ưu tiên ứng dụng |
| Chỉ init container lỗi | Ứng dụng chính có thể chưa chạy |
| Nhiều pod Pending cùng lý do scheduling | Giới hạn năng lực hoặc ràng buộc placement |

Đây là cách chọn hướng điều tra. Cần bằng chứng chi tiết trước khi chốt nguyên nhân.

## 4. Phân biệt pod phase, container state và reason

Không đọc mọi từ trong cột Status như cùng một trường của Kubernetes API.

| Khái niệm | Ví dụ | Ý nghĩa |
|---|---|---|
| Pod phase | Pending, Running, Succeeded, Failed | Tóm tắt vòng đời pod |
| Pod condition | PodScheduled, Ready | Một điều kiện cụ thể |
| Container state | Waiting, Running, Terminated | Trạng thái container hiện tại |
| Waiting reason | CrashLoopBackOff, ImagePullBackOff | Lý do đang chờ |
| Termination reason | OOMKilled, Error, Completed | Lý do container kết thúc |
| Last state | Lần kết thúc trước | Bối cảnh trước khi container chạy lại |
| Restart count | Số lần restart của container | Dấu hiệu lịch sử trong vòng đời được quan sát |

Kubernetes xác định pod phase là tóm tắt cấp cao, không phải toàn bộ trạng thái. CrashLoopBackOff hoặc Terminating có thể xuất hiện trong cột Status của kubectl nhưng không phải pod phase. [Pod lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/).

### Một trạng thái có thể mang nhiều thông tin

Ví dụ rút gọn:

```yaml
status:
  phase: Running
  containerStatuses:
    - name: app
      ready: false
      restartCount: 5
      state:
        running:
          startedAt: "2026-11-29T02:16:00Z"
      lastState:
        terminated:
          reason: OOMKilled
          exitCode: 137
          finishedAt: "2026-11-29T02:15:55Z"
```

Ở thời điểm này:

- Pod có phase Running.
- Container app đang chạy lại.
- Container chưa Ready.
- Lần chạy trước kết thúc với reason OOMKilled.
- Restart count cho thấy cần điều tra lịch sử.

Không lọc duy nhất “container hiện đang Terminated” rồi kết luận không có OOM trước đó. Container có thể đã restart và đang chạy.

## 5. Ghi identity trước khi mở nhiều màn hình

Một bộ định danh nên gồm:

```text
cluster
namespace
pod name
pod UID
container name
container ID hoặc vòng đời khi có
node
owner workload
image/version
thời gian quan sát
```

Pod name không phải luôn đủ để nối dữ liệu lâu dài. Controller có thể tạo pod mới; StatefulSet có thể dùng lại tên trong một vòng đời khác. UID giúp phân biệt object.

### Restart khác với thay pod

| Hiện tượng | Điều xảy ra |
|---|---|
| Container restart trong pod | Pod UID có thể giữ nguyên, container có vòng đời mới |
| Deployment tạo replacement pod | Có pod object/UID mới |
| Rollout tạo ReplicaSet mới | Nhóm pod và version thay đổi |
| Node mất và workload được tạo lại | Cần xét cả node events và owner |

Restart count không phải bộ đếm mọi lần deployment từng tạo pod mới. Nếu pod cũ bị thay, nhìn pod mới có count 0 không có nghĩa workload không từng gặp lỗi.

Events, logs và metric cũng có thời gian lưu/độ phân giải riêng. Thu thập bằng chứng sớm trong lúc object và lần chạy trước còn truy cập được.

## 6. Một cây quyết định chung

```mermaid
flowchart TD
    A[Workload không khỏe] --> B{Pod đã được gán node?}
    B -- Chưa --> C[PodScheduled và FailedScheduling]
    B -- Rồi --> D{Container đã chạy?}
    D -- Chưa --> E[Image, volume, Secret, init container]
    D -- Đã chạy --> F{Restart hoặc kết thúc?}
    F -- Có --> G[Last state, reason, exit code, logs trước]
    F -- Chưa --> H[Readiness, dependency và hiệu năng]
    G --> I{OOMKilled?}
    I -- Có --> J[Memory usage/limit, runtime và node]
    I -- Không --> K[Ứng dụng, probes, cấu hình hoặc node events]
```

Cây quyết định giúp tránh tìm log ứng dụng khi app container chưa từng khởi động, hoặc tăng memory khi nguyên nhân thực tế là liveness probe cấu hình sai.

Trong Explorer, kiểm tra container cụ thể. Một pod nhiều container có thể hiển thị trạng thái tổng hợp từ container khác với app bạn đang xem.

## 7. Nhánh restart: xác định container nào và lúc nào

Bắt đầu từ:

1. Container name.
2. Restart count và thời điểm tăng.
3. Current state và last state.
4. Termination reason, exit code, started/finished time.
5. Events cùng khoảng.
6. Logs của lần chạy hiện tại và trước đó.
7. Thay đổi workload gần thời điểm bắt đầu.

### Những nguyên nhân cần phân biệt

| Bằng chứng | Hướng điều tra |
|---|---|
| Error, exit code khác 0 | Ứng dụng thoát hoặc lỗi startup |
| OOMKilled | Nhánh bộ nhớ |
| Events nói liveness/startup probe failed | Health check và thời gian khởi động |
| Completed rồi restart | Entry point và restart policy của workload |
| Nhiều pod cùng node mất kết nối | Node hoặc runtime |
| Chỉ version mới lỗi | Image, dependencies, cấu hình |
| Init container lặp lỗi | Điều kiện trước khi app chạy |

CrashLoopBackOff mô tả cơ chế backoff khi container thất bại lặp lại. Nó không phải tên nguyên nhân gốc. Truy ngược lần kết thúc và log để biết vì sao container thoát.

### Đọc restart count theo thời gian

Một giá trị count bằng 20 tại thời điểm hiện tại không cho biết cả 20 lần xảy ra trong năm phút vừa qua. Cần nhìn mức tăng theo cửa sổ và giữ identity phù hợp.

Không cộng các mẫu count của cùng container qua thời gian rồi gọi kết quả là “số lần restart mới”. Một giá trị tích lũy quan sát nhiều lần sẽ bị đếm lặp.

Nếu công cụ cho số tăng theo cửa sổ, kiểm tra cách xử lý reset, pod mới và dữ liệu mất.

## 8. Logs của lần chạy trước thường quan trọng hơn log mới

Các lệnh trong bài là ví dụ đọc dữ liệu của môi trường bạn được phép quản lý. Thay tên bằng pod/container đã xác định.

```bash
kubectl logs checkout-example -n payments -c app --since=15m
kubectl logs checkout-example -n payments -c app --previous --timestamps=true
```

`--previous` yêu cầu logs của instance container trước khi nó restart, nếu dữ liệu đó còn có sẵn. Đây không phải kho lưu mọi vòng đời lịch sử. [kubectl logs](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_logs/).

Nếu Pod có init container, chỉ rõ đúng tên:

```bash
kubectl logs checkout-example -n payments -c init-config --timestamps=true
```

Kubernetes có trường status và cách lấy logs riêng cho init containers. [Debug init containers](https://kubernetes.io/docs/tasks/debug/debug-application/debug-init-containers/).

### Cần tìm gì?

- Exception hoặc lỗi cấu hình ngay trước kết thúc.
- Không đọc được file/Secret/dependency.
- Port, command hoặc arguments không đúng.
- Thời gian warm-up.
- Shutdown do signal hoặc health check.
- Mã build/version thực tế.

Startup log của lần chạy mới có thể chỉ nói ứng dụng đang khởi động bình thường. Đó chưa phải bằng chứng giải thích lần crash trước.

Không kỳ vọng OOM kill luôn có exception cuối trong logs. Process có thể bị kết thúc trước khi flush.

## 9. Probes: readiness không có cùng tác động với liveness

| Probe | Câu hỏi | Khi thất bại theo cấu hình |
|---|---|---|
| Readiness | Có sẵn sàng nhận traffic không? | Ảnh hưởng khả năng được coi là Ready |
| Liveness | Có cần restart container không? | Có thể dẫn đến restart |
| Startup | Khởi động đã hoàn thành chưa? | Bảo vệ giai đoạn startup theo cấu hình, có thể dẫn đến restart nếu thất bại |

Kubernetes phân biệt vai trò các probes. Khi startup probe được dùng, liveness/readiness chờ startup thành công theo cơ chế của kubelet. [Configure liveness, readiness and startup probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/).

Ví dụ ứng dụng mất khoảng 70 giây để warm-up nhưng liveness bắt đầu quá sớm và fail liên tục. Events có thể cho thấy kubelet restart trước khi app hoàn tất khởi động.

Trước khi chỉnh probe, xác nhận:

- Endpoint và port có đúng không.
- Timeout và failure threshold phù hợp quan sát thực tế không.
- Probe có phụ thuộc vào một dịch vụ ngoài khiến nhiều pod bị restart dây chuyền không.
- CPU throttling hoặc startup load có làm phản hồi chậm không.
- Readiness failure có đang bị hiểu nhầm là nguyên nhân restart không.

Không tắt mọi probe để làm pod “xanh”. Cần giữ mục đích kiểm tra sức khỏe và điều chỉnh theo hành vi ứng dụng.

## 10. Nhánh Pending: trước hết kiểm tra đã schedule hay chưa

Pending bao gồm thời gian trước scheduling và một số bước chuẩn bị container sau đó, như tải image. Không kết luận mọi Pending đều do thiếu CPU. [Pod API: phase](https://kubernetes.io/docs/reference/kubernetes-api/core/pod-v1/).

### Chưa được gán node

Xem PodScheduled condition, node assignment và FailedScheduling events.

| Lý do có thể gặp | Điều cần đối chiếu |
|---|---|
| Insufficient cpu/memory | Requests, allocatable và workload đã đặt |
| Node selector/affinity không khớp | Labels node và constraints |
| Taints chưa được tolerate | Taints và tolerations mong muốn |
| Pod anti-affinity/topology constraints | Phạm vi placement có thể đáp ứng không |
| Volume binding hoặc topology | PVC, storage class, zone |
| Host port hoặc giới hạn khác | Tài nguyên/ràng buộc mà scheduler đang báo |

Thông báo scheduler là bằng chứng cụ thể hơn việc thấy CPU cluster trung bình thấp. [Debug running pods: Pending example](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/).

### Đã có node nhưng container chưa bắt đầu

Xem waiting reason và events:

- ImagePullBackOff hoặc ErrImagePull.
- ContainerCreating kéo dài.
- Volume mount/attach.
- Secret hoặc ConfigMap thiếu key.
- Init container chưa hoàn tất.
- Lỗi runtime/network setup.

Trong nhánh này, việc tăng số node chưa chắc giải quyết được một image sai tên hoặc Secret bị thiếu.

## 11. Requests và usage trả lời khác nhau trong scheduling

Ví dụ một node có 4 CPU allocatable. Requests hiện đã đặt là 3,5 CPU. Pod mới yêu cầu thêm 1 CPU, trong khi usage hiện tại chỉ 0,8 CPU.

```text
Theo requests:
3,5 + 1 = 4,5 CPU > 4 CPU allocatable

Theo usage tức thời:
chỉ mới dùng 0,8 CPU
```

CPU rảnh lúc này không tự làm pod mới vừa với ràng buộc requests. Kubernetes dùng requests khi quyết định placement. [Resource management for Pods and containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/).

Đây là ví dụ số học, không phải lời khuyên giảm requests xuống bằng usage một thời điểm.

### Chọn hướng xử lý theo bằng chứng

- Nếu requests quá lớn so với nhu cầu đã đo, đánh giá right-sizing.
- Nếu workload cần đúng lượng đó, xem năng lực/node pool.
- Nếu constraints sai, sửa tại nguồn quản lý workload.
- Nếu volume topology không khớp, xử lý storage/placement.
- Nếu autoscaler không đáp ứng, xem events và giới hạn của cơ chế đó.

Không gỡ taint hoặc affinity trên toàn cluster chỉ để một pod được schedule. Những constraints đó có thể bảo vệ một yêu cầu vận hành thật.

Sau thay đổi, kiểm tra pod được schedule, app bắt đầu và Ready; không dừng ở việc FailedScheduling event không tăng nữa.

## 12. Nhánh OOMKilled: đọc lần kết thúc và phạm vi bộ nhớ

Kubernetes có thể ghi `reason: OOMKilled` trong trạng thái kết thúc hiện tại hoặc `lastState.terminated` sau restart. Tài liệu thực hành memory thể hiện ví dụ container bị kill rồi chạy lại, vì vậy status hiện tại có thể đã trở về Running. [Assign memory resources](https://kubernetes.io/docs/tasks/configure-pod-container/assign-memory-resource/).

Cần xác nhận:

1. Container nào bị kết thúc.
2. Thời gian kết thúc.
3. Reason và exit code.
4. Memory limit có hiệu lực ở thời điểm đó.
5. Memory usage trước sự kiện.
6. Node memory pressure/events.
7. Hành vi runtime và tải ứng dụng.

Exit code 137 có thể xuất hiện khi process bị SIGKILL, nhưng riêng mã đó chưa chứng minh nguyên nhân là OOM. Dùng reason và bằng chứng hệ điều hành/Kubernetes để củng cố.

### Những phép đo không đồng nhất

| Phép đo | Mục đích |
|---|---|
| Container memory usage | Accounting trong ranh giới container |
| Working set/RSS | Các góc nhìn bộ nhớ theo nguồn đo |
| Heap used/max | Phần bộ nhớ runtime quản lý |
| Native/direct buffers/threads | Những phần có thể nằm ngoài heap |
| Node available memory | Bối cảnh toàn node |
| Memory events/termination | Bằng chứng đã có sự kiện |

Một JVM heap chưa đầy vẫn có thể đi cùng container OOM nếu footprint ngoài heap hoặc phần accounting khác tạo áp lực. Host còn RAM cũng không loại trừ memory limit của container.

Không lấy một biểu đồ heap làm đại diện cho mọi bộ nhớ của process/container.

## 13. Không thấy đỉnh memory không loại trừ OOM

Ví dụ container có limit 1 GiB. Mẫu gần nhất ghi 850 MiB, sau đó container bị OOM kill và restart. Mẫu tiếp theo của process mới chỉ 250 MiB.

Có thể spike xảy ra giữa các lần lấy mẫu hoặc dữ liệu cuối chưa kịp gửi. Đường đồ thị không nhất thiết đi đúng đến 1 GiB.

Đối chiếu:

- Timestamp của termination.
- Metric interval/rollup.
- Vòng đời container cũ và mới.
- Bằng chứng OOM/events trên node.
- Logs/runtime metrics trước kết thúc.
- Thay đổi concurrency, payload hoặc batch size.

### Đừng suy leak từ một sự kiện

Các nguyên nhân có thể gồm:

- Memory leak thật.
- Batch hoặc payload lớn.
- Số công việc đồng thời tăng.
- Cache/warm-up.
- Runtime heap và container limit không có headroom phù hợp.
- Native memory hoặc buffers tăng.
- Node pressure hoặc vấn đề dùng chung.

Tăng limit có thể là một hành động giảm ảnh hưởng khi phù hợp, nhưng cần xem node capacity, requests và tổng replicas. Đo lại không chỉ restart count mà cả footprint và sức khỏe dịch vụ.

## 14. OOMKilled khác với Evicted

Kubelet có thể evict pod khi node chịu áp lực memory, disk hoặc inode. Đây là cơ chế node-pressure eviction, khác với việc một container cụ thể bị OOM kill trong vòng đời của nó. [Node-pressure eviction](https://kubernetes.io/docs/concepts/scheduling-eviction/node-pressure-eviction/).

| Dấu hiệu | Hướng phân tích |
|---|---|
| Container last termination OOMKilled | Container/process, limit và node OOM context |
| Pod reason Evicted với message memory | Node pressure và workload placement |
| Evicted với disk/inode pressure | Storage/node filesystem |
| Nhiều workload cùng node bị ảnh hưởng | Tài nguyên hoặc tình trạng node |
| Chỉ app mới bị lỗi | Phiên bản/cấu hình/tải của app |

Các cơ chế có thể liên quan về bối cảnh, nhưng không được gộp thành cùng một nguyên nhân chỉ vì đều làm giảm replicas sẵn sàng.

Không kết luận mọi OOMKilled đều do một heap leak, hoặc mọi eviction đều sửa được bằng tăng memory limit container.

## 15. Dùng YAML history để tìm thay đổi, không thay timeline trạng thái

Explorer có YAML definition history trong phạm vi tính năng/phiên bản hỗ trợ. Tài liệu mô tả bảy ngày lịch sử từ Agent 7.44, với thời điểm thay đổi mang tính xấp xỉ. Các cập nhật chỉ thuộc status bị loại khỏi phần lịch sử định nghĩa đó. [Explorer information panel](https://docs.datadoghq.com/containers/monitoring/kubernetes_explorer/#information-panel).

Do đó, dùng history để so:

- Image hoặc version.
- Requests/limits.
- Command/args.
- Environment references.
- Probe settings.
- Affinity, tolerations, volumes.
- Labels và annotation ảnh hưởng instrumentation.

Không dùng nó như nhật ký đầy đủ mọi restart hoặc mọi lần Ready đổi trạng thái. Events, metrics và container status phục vụ phần đó.

Nếu ứng dụng lỗi ngay sau rollout, tương quan thời gian là điểm bắt đầu. Cần chứng minh thay đổi nào gây cơ chế lỗi thay vì kết luận mọi sự cố gần deploy đều do code mới.

## 16. Một bộ lệnh đọc bổ sung khi cần đối chiếu cluster

Ví dụ dưới dùng tên giả để bạn thay bằng tài nguyên đã xác định:

```bash
kubectl get pod checkout-example -n payments -o wide
kubectl describe pod checkout-example -n payments
kubectl get deployment checkout -n payments
kubectl get replicasets -n payments -l app=checkout
```

Để xem các trường trạng thái thay vì xuất toàn bộ manifest:

```bash
kubectl get pod checkout-example -n payments -o jsonpath='{.metadata.uid}{"\n"}{.status.phase}{"\n"}{range .status.containerStatuses[*]}{.name}{"\t"}{.restartCount}{"\t"}{.state}{"\t"}{.lastState}{"\n"}{end}'
```

Với events, thu hẹp theo object khi có UID:

```bash
kubectl get events -n payments --field-selector involvedObject.uid="<POD_UID>" --sort-by=.metadata.creationTimestamp
```

Thay UID placeholder bằng UID thật. Events có thể được gộp thành bản ghi lặp kèm count; thứ tự creation timestamp của object event không thay thế việc đọc thời điểm và count bên trong sự kiện.

Nếu cần kiểm tra node:

```bash
kubectl describe node "<NODE_NAME>"
```

Các lệnh chỉ cung cấp dữ liệu đang có. Không giả định events hoặc logs lịch sử tồn tại mãi sau khi tài nguyên bị xóa.

Khi chia sẻ output, che command arguments, environment literals hoặc chi tiết nhạy cảm. Một lỗi scheduling không yêu cầu gửi credentials của pod cho người hỗ trợ.

## 17. Metrics hỗ trợ theo dõi nhưng cần đúng ngữ nghĩa

Datadog Kubernetes State Metrics Core cung cấp các metric về restart, readiness, running/waiting/terminated và reason của trạng thái hiện tại. Ví dụ `kubernetes_state.container.restarts` được mô tả là số restarts theo container; các metric status-report phân biệt waiting và terminated. [Kubernetes State Metrics Core](https://docs.datadoghq.com/integrations/kubernetes_state_core/).

Kubelet integration cũng có metric như `kubernetes.containers.restarts` và dữ liệu trạng thái liên quan. [Kubelet integration](https://docs.datadoghq.com/integrations/kubelet/).

### Chọn tín hiệu theo câu hỏi

| Câu hỏi | Tín hiệu phù hợp |
|---|---|
| Container có restart mới gần đây không? | Mức tăng count theo identity/cửa sổ |
| Hiện có bao nhiêu container đang waiting? | State metric theo phạm vi |
| Workload có thiếu Ready replicas không? | Workload/pod readiness |
| Đã từng OOM trong khoảng nào? | Termination history/events và dữ liệu được lưu |
| Pending kéo dài do đâu? | Conditions, events và scheduling context |
| Có ảnh hưởng người dùng không? | Errors, latency, throughput, queue |

Không thay “đang terminated với reason OOMKilled” bằng “mọi OOM đã xảy ra trong giờ qua”. Container có thể đã chạy lại và current-state metric đổi.

Không bật đồng thời nhiều nguồn metric rồi cộng chúng nếu chúng đang đo cùng số restart của cùng container.

### Cảnh báo có thể hành động

Thiết kế monitor cần scope, grouping, cửa sổ, điều kiện dữ liệu thiếu và mức ảnh hưởng. Một alert tổng toàn cluster có thể che workload nhỏ đang crash liên tục.

Đừng gắn mọi pod UID vào metric dài hạn nếu chỉ cần xu hướng workload. Giữ khả năng drill-down phục vụ điều tra và quản lý cardinality theo mục tiêu.

## 18. Lập timeline để kiểm chứng giả thuyết

Ví dụ timeline giả định:

| Thời điểm | Bằng chứng |
|---|---|
| 02:00 | Deployment version mới bắt đầu |
| 02:03 | Container app khởi động |
| 02:04 | Memory tăng theo batch đầu tiên |
| 02:05 | Last termination ghi OOMKilled |
| 02:05–02:07 | Restart count tăng, Ready replicas giảm |
| 02:06 | Errors/queue của dịch vụ tăng |
| 02:10 | Thử cấu hình canary có kiểm soát |
| Sau thử | Đối chiếu memory, restart và ảnh hưởng |

Mỗi dòng cần nguồn: YAML change, status, event, log, metric hoặc trace. Ghi rõ quan sát và suy luận.

Một giả thuyết tốt có dạng:

```text
Giả thuyết:
Version mới xử lý batch đồng thời nhiều hơn,
làm footprint container vượt khả năng cấp hiện tại.

Bằng chứng cần:
- Thay đổi concurrency hoặc hành vi batch.
- Mức tăng memory theo tải/batch.
- OOM termination cùng vòng đời.
- Kết quả thử giảm concurrency hoặc sửa nguồn cấp phát.
```

Đừng chỉ đặt cạnh hai biểu đồ cùng tăng rồi kết luận nhân quả.

## 19. Case study: rollout không hoàn thành vì hai nhánh lỗi khác nhau

Deployment checkout cần 6 replicas. Sau rollout, nhóm thấy 3 Ready, 2 Pending và 1 container restart liên tục.

### Điều tra Pending

Hai pod chưa có node. Events báo insufficient memory theo requests. Đây là nhánh scheduling; app chưa chạy nên không có application logs là điều có thể dự kiến.

Nhóm xem requests và năng lực node pool, đồng thời kiểm tra rollout có tạo thêm pod theo chiến lược triển khai hay không.

### Điều tra restart

Pod đã chạy trên node, lastState app ghi OOMKilled. Memory trước lỗi tăng khi xử lý batch; sidecar không có cùng biểu hiện.

Đây là nhánh riêng với Pending. Việc thêm node có thể giúp placement cho hai pod nhưng chưa chứng minh sửa được hành vi memory của container app.

### Phương án kiểm chứng

1. Giữ bằng chứng identity và timeline.
2. Xác định mức ảnh hưởng dịch vụ.
3. Xử lý năng lực placement theo owner nền tảng.
4. Thử điều chỉnh hoặc sửa nguồn tăng bộ nhớ trên canary.
5. Đánh giá số Ready, restart, memory và hành vi dịch vụ.
6. Chỉ mở rộng sau khi giải thích được cả hai nhánh.

Một trạng thái rollout “chưa xong” có thể là tổng của nhiều nguyên nhân, không phải một lỗi duy nhất áp cho mọi pod.

## 20. Chọn hành động và điều kiện hoàn thành

| Nguyên nhân được củng cố | Hành động có thể xem xét | Điều kiện kiểm chứng |
|---|---|---|
| Config/entrypoint sai | Sửa cấu hình hoặc artifact | Container chạy và xử lý được công việc |
| Probe không phù hợp | Điều chỉnh theo thời gian/hành vi thật | Không restart giả, readiness đúng |
| Scheduling thiếu chỗ theo requests | Right-size hoặc thêm năng lực phù hợp | Pod được schedule và hệ thống ổn định |
| Image/registry lỗi | Sửa image/pull configuration | Container bắt đầu với đúng image |
| Memory theo tải vượt ranh giới | Sửa allocation/concurrency hoặc cấp phát | Không OOM dưới tải đại diện |
| Node pressure | Xử lý nguồn áp lực và placement | Node/workloads phục hồi |
| Dependency gây lỗi startup | Sửa dependency hoặc logic khởi động | Startup và phục vụ ổn định |

Các hành động cần theo quyền và quy trình của môi trường. Đặc biệt với StatefulSet, jobs hoặc dữ liệu bền, xóa pod không phải thao tác thay thế cho phân tích vòng đời.

Sau sửa, kiểm chứng đủ một chu kỳ có thể tái hiện lỗi: warm-up, batch, peak hoặc rollout. Một phút Running không chứng minh sự cố xuất hiện sau 30 phút đã được giải quyết.

## 21. Bài tập vận dụng

Bạn nhận được ba pod của cùng workload:

| Pod | Quan sát |
|---|---|
| A | Running, Ready false, restart count tăng |
| B | Pending, chưa có node |
| C | Running sau restart, lastState OOMKilled |

Thực hiện:

1. Xác định cluster, namespace, UID, container và node/owner.
2. Với A, lấy lastState, events và logs trước.
3. Với B, đọc PodScheduled và scheduler message.
4. Với C, đối chiếu memory limit, usage, runtime và node pressure.
5. Tạo timeline cùng một cửa sổ thời gian.
6. Nêu ít nhất hai giả thuyết cho mỗi nhánh.
7. Chỉ ra dữ liệu nào còn thiếu và cách xác minh.
8. Chọn một hành động canary cùng điều kiện rollback.
9. Định nghĩa hoàn thành bằng sức khỏe workload và ảnh hưởng dịch vụ.

Không cần tạo OOM hoặc gây gián đoạn production để học. Có thể dùng trạng thái mẫu và bài lab riêng với giới hạn rõ.

Kết quả tốt là một bộ bằng chứng nối được trạng thái Kubernetes với vòng đời container, ranh giới tài nguyên và hành vi ứng dụng. Mỗi kết luận cần thể hiện điều đã thấy, điều suy luận và phép kiểm chứng giúp xác nhận nguyên nhân.