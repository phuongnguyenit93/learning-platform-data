# Phân tích theo lớp từ ứng dụng đến workload, nút và mặt phẳng điều khiển

Khi một dịch vụ chạy trên cluster Kubernetes gặp sự cố, biểu hiện mà người dùng nhìn thấy thường không chỉ ra ngay thành phần gây lỗi. Một yêu cầu HTTP bị timeout có thể bắt nguồn từ ứng dụng xử lý chậm, Pod chưa sẵn sàng, Service không có endpoint phù hợp, đường mạng bị chặn, nút thiếu tài nguyên hoặc API và các thành phần điều khiển của cluster đang gặp vấn đề. Nếu chỉ nhìn vào một Pod hoặc chạy lệnh khởi động lại ngay, người vận hành có thể bỏ qua nguyên nhân gốc và làm mất bằng chứng cần thiết.

Phân tích theo lớp là cách thu hẹp phạm vi có hệ thống. Bắt đầu từ tác động quan sát được ở ứng dụng, lần lượt kiểm tra workload, nút chạy workload và mặt phẳng điều khiển; đồng thời kiểm tra các phụ thuộc liên quan như DNS, mạng, lưu trữ và dịch vụ bên ngoài. Mỗi bước cần trả lời ba câu hỏi: điều gì đang hỏng, bằng chứng nào xác nhận giả thuyết và lớp nào có khả năng chịu trách nhiệm. Cách làm này phù hợp với mục tiêu của `DEVOPS_ORCHESTRATION_FUNDAMENTALS`: hiểu trạng thái mong muốn, scheduling, discovery, lưu trữ và vòng đời workload để vận hành, tự phục hồi và chẩn đoán sự cố trên cluster.

## 1. Mô hình phân tích theo lớp

Có thể xem dịch vụ được triển khai trên Kubernetes như một chuỗi phụ thuộc từ trải nghiệm người dùng xuống hạ tầng:

```mermaid
flowchart TB
    subgraph CP[Mặt phẳng điều khiển]
        API[API server] <--> ETCD[(etcd)]
        CTRL[Scheduler và controllers] <--> API
    end
    subgraph NODE[Môi trường thực thi trên node]
        K[Kubelet, container runtime, CNI và CSI]
    end
    subgraph DP[Đường xử lý request]
        U[Người dùng hoặc hệ thống gọi] --> S[Ingress, Service và DNS]
        S --> P[Pod và ứng dụng]
        P --> D[Volume, database, queue hoặc dịch vụ ngoài]
    end
    API <--> K
    K --> P
```

Sơ đồ tách đường xử lý request khỏi mặt phẳng điều khiển. Request đi qua các thành phần data plane tới Pod và dependency; API server, scheduler và controller quản lý trạng thái, còn kubelet cùng runtime triển khai Pod trên node và trao đổi trạng thái với API server. Không phải mọi yêu cầu đều đi qua tất cả thành phần theo một thứ tự cố định. Ví dụ, ứng dụng có thể gọi một database bên ngoài cluster; một workload có thể gặp lỗi do volume dù nút và API server vẫn khỏe mạnh.

| Lớp | Câu hỏi trọng tâm | Dấu hiệu thường gặp | Nguồn bằng chứng chính |
|---|---|---|---|
| Ứng dụng | Tiến trình có xử lý đúng và đáp ứng đúng hạn không? | HTTP 5xx, timeout, lỗi nghiệp vụ, latency tăng, queue backlog | Metric ứng dụng, log, trace, health endpoint |
| Discovery và mạng | Yêu cầu có tìm đúng đích và đi đến được đích không? | DNS lỗi, kết nối bị từ chối, timeout, Service không có endpoint | Service, EndpointSlice, DNS, NetworkPolicy, kiểm tra kết nối |
| Workload | Pod và controller có đạt trạng thái mong muốn không? | Pod Pending, restart liên tục, rollout treo, replica thiếu | Deployment, ReplicaSet, Pod, event, probe, log container |
| Nút | Máy chạy Pod có đủ điều kiện vận hành không? | Node NotReady, MemoryPressure, DiskPressure, kubelet/runtime lỗi | Node condition, allocatable, event, log hệ thống |
| Mặt phẳng điều khiển | Cluster có tiếp nhận yêu cầu và điều hòa trạng thái được không? | API chậm hoặc không truy cập được, scheduling ngừng, controller không cập nhật | API readiness, event, trạng thái thành phần và log control plane |
| Phụ thuộc dữ liệu và dịch vụ ngoài | Thành phần mà ứng dụng cần có sẵn và đúng cấu hình không? | Mount lỗi, volume pending, database từ chối kết nối, queue không tiêu thụ | PVC/PV, StorageClass, log ứng dụng, metric hệ phụ thuộc |

Phụ thuộc dữ liệu được đặt thành một nhánh riêng vì nó có thể nằm trong hoặc ngoài cluster và ảnh hưởng đến nhiều lớp cùng lúc. Khi chẩn đoán, hãy xác định nơi phụ thuộc thực sự chạy trước khi kết luận đó là lỗi Kubernetes.

## 2. Chuẩn bị trước khi chẩn đoán

Trước khi thay đổi hệ thống, hãy xác định phạm vi và ghi lại trạng thái ban đầu. Một phiếu sự cố tối thiểu nên có:

- Thời điểm bắt đầu, thời điểm phát hiện, múi giờ và thời điểm gần nhất dịch vụ hoạt động bình thường.
- Dịch vụ, môi trường, cluster, namespace, workload và nhóm người dùng bị ảnh hưởng.
- Phạm vi ảnh hưởng: toàn bộ dịch vụ, một endpoint, một phiên bản, một vùng, một node hay một nhóm request.
- Mức độ nghiêm trọng theo tác động thực tế: tỷ lệ lỗi, latency, số người dùng hoặc giao dịch bị ảnh hưởng, mức suy giảm chức năng.
- Thay đổi gần thời điểm xảy ra lỗi: phát hành ứng dụng, thay đổi cấu hình, Secret, chart, policy mạng, node, storage hoặc phiên bản cluster.
- Bằng chứng đã thu thập: dashboard, log, trace, event, trạng thái tài nguyên và thao tác đã thực hiện.

Nếu có nhiều người tham gia, thống nhất một người điều phối và một dòng thời gian chung. Ghi rõ giả thuyết, bằng chứng ủng hộ, bằng chứng phản bác và bước kiểm tra kế tiếp. Không biến tương quan thời gian thành kết luận nguyên nhân: một lần rollout diễn ra trước sự cố là manh mối cần kiểm chứng, chưa phải bằng chứng rollout chắc chắn gây lỗi.

### Xác định điểm quan sát

Điểm quan sát nên bao phủ cả đường đi của request và trạng thái cluster:

1. Từ bên ngoài dịch vụ: tỷ lệ thành công, tỷ lệ lỗi, latency theo percentile, lưu lượng và timeout.
2. Bên trong ứng dụng: lỗi theo endpoint, dependency latency, số request đang xử lý, số worker, queue backlog và trạng thái kết nối.
3. Trong Kubernetes: số replica mong muốn và thực tế, trạng thái Pod, restart count, readiness, event và tiến trình rollout.
4. Ở node và cluster: node condition, mức sử dụng tài nguyên, lỗi scheduling, trạng thái API và các cảnh báo control plane.
5. Ở phụ thuộc: độ trễ và lỗi database, broker, DNS, storage, registry hoặc dịch vụ bên ngoài.

Metric cho biết xu hướng và mức độ; log cung cấp chi tiết sự kiện; trace giúp nối các bước của một request xuyên qua nhiều dịch vụ. Kết hợp các nguồn này sẽ hữu ích hơn việc chỉ dựa vào một dòng log hoặc một trạng thái `Running`.

## 3. Lớp ứng dụng: xác minh chức năng và tiến trình

Hãy bắt đầu bằng câu hỏi dịch vụ có thật sự đáp ứng yêu cầu hay không. Pod ở trạng thái `Running` chỉ cho biết container đã được khởi chạy theo góc nhìn của Kubernetes; nó không chứng minh ứng dụng xử lý đúng, kết nối được database hoặc trả lời request trong thời hạn.

### Những biểu hiện cần phân biệt

- **Lỗi nghiệp vụ:** request tới được ứng dụng nhưng kết quả sai, dữ liệu không nhất quán hoặc quy tắc nghiệp vụ bị vi phạm.
- **HTTP 5xx:** ứng dụng hoặc thành phần trung gian trả lỗi phía máy chủ. Cần xác định nơi tạo mã lỗi qua log, trace và header; không mặc định mọi 5xx đều do tiến trình ứng dụng.
- **HTTP 4xx tăng:** có thể do client gửi dữ liệu không hợp lệ, thay đổi hợp đồng API, xác thực hoặc phân quyền. Một đợt tăng 401/403 sau khi thay Secret hay policy cần được điều tra theo hướng danh tính và quyền.
- **Latency tăng nhưng tỷ lệ lỗi chưa tăng:** có thể là dấu hiệu sớm của pool kết nối cạn, hàng đợi nội bộ dài, CPU throttling, GC, lock contention hoặc dependency chậm.
- **Timeout:** request có thể bị chậm ở client, gateway, ứng dụng hoặc dependency. So sánh timeout ở từng chặng và trace để tìm nơi tiêu tốn thời gian.
- **Queue backlog tăng:** worker có thể không chạy, tốc độ xử lý giảm, message bị retry liên tục hoặc lượng message đầu vào vượt năng lực xử lý.

### Các bước kiểm tra

1. So sánh metric hiện tại với baseline cùng khung giờ hoặc cùng mức lưu lượng. Xem cả số tuyệt đối và tỷ lệ để tránh nhầm một vài lỗi trên lưu lượng rất thấp với một sự cố diện rộng.
2. Phân nhóm lỗi theo endpoint, phiên bản ứng dụng, vùng, tenant hoặc loại request. Nếu chỉ một phiên bản lỗi, kiểm tra rollout và cấu hình riêng của phiên bản đó.
3. Dùng trace để xác định chặng nào chiếm thời gian hoặc tạo lỗi. Nếu trace dừng trước khi vào ứng dụng, cần kiểm tra gateway và mạng; nếu chặng gọi database chiếm phần lớn thời gian, chuyển hướng sang dependency.
4. Đọc log quanh thời điểm xảy ra lỗi và đối chiếu request ID, trace ID, phiên bản và Pod. Tìm lỗi đầu tiên trong chuỗi, không chỉ dòng lỗi cuối cùng sau nhiều lần retry.
5. Kiểm tra cấu hình ứng dụng và biến môi trường theo tên tham chiếu. Xác minh ConfigMap, Secret và phiên bản cấu hình đang được workload sử dụng; không in hoặc chia sẻ giá trị bí mật trong log hay báo cáo sự cố.
6. Xác minh ứng dụng có lắng nghe đúng địa chỉ và cổng, có khởi tạo xong, có pool tài nguyên phù hợp và có xử lý shutdown đúng cách hay không.

Nếu chỉ một endpoint hỏng trong khi các endpoint khác khỏe, ưu tiên kiểm tra mã xử lý, dữ liệu đầu vào và dependency riêng của endpoint đó. Nếu tất cả endpoint cùng lỗi ở cùng thời điểm, mở rộng điều tra sang cấu hình dùng chung, tài nguyên, mạng, xác thực hoặc hạ tầng.

## 4. Lớp discovery và mạng: xác minh đường đi của request

Trong Kubernetes, Service cung cấp một điểm truy cập ổn định cho một nhóm Pod. EndpointSlice biểu diễn các endpoint được liên kết với Service. DNS trong cluster thường giúp client tìm tên Service. NetworkPolicy có thể giới hạn lưu lượng giữa các Pod hoặc giữa Pod và các đích khác, tùy khả năng của plugin mạng.

Một Service tồn tại không có nghĩa nó có endpoint khỏe mạnh. Một Pod sẵn sàng cũng không có nghĩa mọi client đều có thể kết nối đến nó. Cần kiểm tra từng chặng: tên đích, địa chỉ được phân giải, endpoint được chọn, cổng đích, policy và đường mạng thực tế.

### Kiểm tra Service và endpoint

```bash
kubectl get service -n <namespace>
kubectl describe service <service-name> -n <namespace>
kubectl get endpointslice -n <namespace> \
  -l kubernetes.io/service-name=<service-name>
```

Đối chiếu `selector` của Service với label của Pod. Kiểm tra endpoint có tồn tại, địa chỉ và port có đúng, trạng thái điều kiện endpoint có cho phép nhận lưu lượng hay không. Nếu EndpointSlice trống, kiểm tra selector, label, namespace và readiness của Pod trước khi sửa Service.

### Kiểm tra DNS và kết nối

Từ một Pod kiểm tra được trong cùng phạm vi mạng, xác minh:

- Tên ngắn và tên DNS đầy đủ của Service có phân giải đúng không.
- Client đang gọi đúng namespace, port và protocol không.
- Kết nối TCP có được thiết lập không; nếu được, ứng dụng có trả lời đúng không.
- Lỗi có chỉ xuất hiện từ một namespace, node, zone hoặc nhóm client hay không.

Ví dụ, có thể dùng một Pod chẩn đoán được phê duyệt để kiểm tra phân giải DNS và kết nối TCP. Nếu cluster không cho phép tạo Pod tạm, dùng công cụ chẩn đoán đã có sẵn trong môi trường. Xóa tài nguyên chẩn đoán sau khi kết thúc theo quy trình của nhóm vận hành.

### Kiểm tra policy và cổng

```bash
kubectl get networkpolicy -n <namespace>
kubectl get service <service-name> -n <namespace> -o yaml
kubectl get pod -n <namespace> --show-labels
```

Kiểm tra cả ingress và egress policy, label của Pod nguồn và Pod đích, port/protocol, cũng như chính sách mặc định của namespace. Hành vi thực thi NetworkPolicy phụ thuộc vào CNI hỗ trợ chính sách mạng; việc nhìn thấy một đối tượng NetworkPolicy không tự chứng minh mọi đường mạng đều được kiểm soát như mong muốn.

Phân biệt ba loại lỗi thường gặp:

| Biểu hiện | Hướng điều tra ưu tiên |
|---|---|
| DNS không phân giải được | Tên Service, namespace, CoreDNS, cấu hình DNS của Pod và đường tới DNS |
| Kết nối bị từ chối ngay | Địa chỉ/port, tiến trình có lắng nghe, targetPort, endpoint và proxy trung gian |
| Kết nối timeout hoặc mất gói | Route, policy, CNI, node, firewall, quá tải hoặc đường truyền tới dependency |

Không nên kết luận chỉ từ thông báo lỗi của client. Ví dụ, timeout có thể do ứng dụng không nhận request kịp thời, còn `connection refused` có thể do không có tiến trình lắng nghe tại đích hoặc một thành phần trung gian chủ động từ chối.

## 5. Lớp workload: kiểm tra Pod và controller

Workload là nơi trạng thái mong muốn được thể hiện qua các đối tượng như Deployment, StatefulSet, DaemonSet, Job và các Pod do chúng quản lý. Ở lớp này, mục tiêu là xác định controller có tạo đúng số lượng Pod hay không, Pod có được lập lịch và khởi chạy không, container có ổn định không và readiness có phù hợp với khả năng phục vụ không.

### Kiểm tra trạng thái tổng quan

```bash
kubectl get deployment,replicaset,pod -n <namespace> -o wide
kubectl get pod -n <namespace> --show-labels
kubectl get events -n <namespace> --sort-by=.metadata.creationTimestamp
```

Đối chiếu số replica mong muốn, số replica đã cập nhật, số replica sẵn sàng và số replica khả dụng. Sau đó lần theo quan hệ owner từ Pod đến ReplicaSet và Deployment. Với StatefulSet, DaemonSet hoặc Job, dùng đúng controller tương ứng thay vì áp dụng mọi giả định của Deployment.

### Diễn giải trạng thái Pod phổ biến

| Trạng thái hoặc lý do | Ý nghĩa cần kiểm chứng | Hướng kiểm tra tiếp theo |
|---|---|---|
| `Pending` | Pod chưa được gán node hoặc chưa hoàn tất chuẩn bị | Event scheduling, requests, quota, taints/tolerations, affinity, PVC |
| `ContainerCreating` | Runtime đang chuẩn bị container hoặc tài nguyên liên quan | Event, kéo image, mount volume, CNI, secret/config reference |
| `ImagePullBackOff` hoặc `ErrImagePull` | Không lấy được image | Tên/tag/digest, registry, imagePullSecret, quyền truy cập và kết nối |
| `CrashLoopBackOff` | Container khởi động rồi thoát nhiều lần | Exit code, log hiện tại và trước đó, cấu hình, dependency, probe |
| `OOMKilled` | Container bị kết thúc do vượt giới hạn bộ nhớ hoặc chịu tác động OOM | Memory usage, limit, leak, tải tăng và mức bộ nhớ của node |
| `Running` nhưng chưa `Ready` | Container đang chạy nhưng chưa được đánh giá sẵn sàng phục vụ | Readiness probe, dependency, cổng, thời gian khởi tạo và log |
| `Terminating` kéo dài | Quá trình dừng chưa hoàn tất hoặc có finalizer/volume detach liên quan | Grace period, preStop, tiến trình thoát, finalizer và CSI event |

Các trạng thái này là dấu hiệu định hướng, không phải chẩn đoán cuối cùng. Ví dụ `Pending` có thể do thiếu CPU, nhưng cũng có thể do PVC chưa bind hoặc ràng buộc topology không đáp ứng.

### Kiểm tra log, event và probe

```bash
kubectl describe pod <pod-name> -n <namespace>
kubectl logs <pod-name> -n <namespace> --all-containers=true
kubectl logs <pod-name> -n <namespace> -c <container-name> --previous
```

`describe` giúp xem event, điều kiện và cấu hình Pod. `logs --previous` hữu ích khi container đã restart và cần xem log của lần chạy trước. So sánh thời điểm restart với event và thời điểm metric suy giảm để xác định chuỗi diễn biến.

Phân biệt ba loại probe:

- **Startup probe** cho ứng dụng thời gian khởi tạo dài cơ hội hoàn tất trước khi liveness hoặc readiness được áp dụng theo cấu hình.
- **Liveness probe** giúp kubelet nhận biết container cần được khởi động lại khi tiến trình bị kẹt hoặc không còn hoạt động theo tiêu chí đã định.
- **Readiness probe** quyết định Pod có đủ điều kiện nhận lưu lượng qua các cơ chế định tuyến tích hợp hay không.

Probe sai có thể tạo ra sự cố do chính cấu hình kiểm tra. Readiness quá nghiêm ngặt có thể loại tất cả Pod khỏi endpoint; liveness quá nhạy có thể tạo vòng lặp restart khi ứng dụng chỉ đang quá tải; probe không kiểm tra đúng chức năng có thể đánh dấu một ứng dụng không khỏe thành sẵn sàng. Hãy đối chiếu ngưỡng, timeout, period, failure threshold và hành vi thực tế của endpoint kiểm tra.

### Kiểm tra rollout và cấu hình

```bash
kubectl rollout status deployment/<deployment-name> -n <namespace>
kubectl rollout history deployment/<deployment-name> -n <namespace>
kubectl describe deployment <deployment-name> -n <namespace>
```

Nếu rollout bị treo, tìm Pod không sẵn sàng, image không kéo được, thiếu quota/tài nguyên, probe thất bại hoặc ràng buộc scheduling. So sánh ReplicaSet hiện tại với revision trước và xác định thay đổi nào xuất hiện trong release. Khi ứng dụng được cài bằng Helm, có thể xem lịch sử release bằng Helm, nhưng vẫn phải kiểm tra trạng thái tài nguyên Kubernetes sau thao tác.

Không xóa Pod theo phản xạ để xử lý `CrashLoopBackOff` hoặc rollout lỗi. Controller có thể tạo Pod thay thế nhưng nguyên nhân như cấu hình sai, thiếu tài nguyên hay dependency hỏng sẽ vẫn còn; thao tác xóa còn có thể làm mất log và trạng thái cần phân tích.

## 6. Lớp nút: xác minh môi trường thực thi

Khi nhiều Pod trên cùng một node cùng gặp vấn đề, hoặc event cho thấy node không đủ điều kiện, hãy chuyển trọng tâm sang node. Node bao gồm hệ điều hành, tài nguyên, kubelet, container runtime, plugin mạng và plugin lưu trữ. Một node `Ready` không đảm bảo mọi chức năng của node đều bình thường, nhưng trạng thái `NotReady` hoặc các pressure condition là dấu hiệu quan trọng.

### Kiểm tra trạng thái và điều kiện node

```bash
kubectl get nodes -o wide
kubectl describe node <node-name>
kubectl get pods -A -o wide --field-selector spec.nodeName=<node-name>
```

Quan sát các condition như `Ready`, `MemoryPressure`, `DiskPressure` và `PIDPressure`; kiểm tra taint, allocatable, phiên bản kubelet và thời điểm condition thay đổi. Xác định workload nào bị ảnh hưởng trên node đó. Nếu lỗi tập trung vào một node trong khi các node khác bình thường, giả thuyết lỗi node hoặc đường mạng/lưu trữ gắn với node trở nên đáng kiểm tra hơn.

### Phân biệt thiếu tài nguyên và lỗi node

- **CPU:** xem requests/limits, mức sử dụng, throttling và tải trên node. CPU limit có thể làm ứng dụng bị throttling dù node vẫn còn CPU tổng thể.
- **Bộ nhớ:** xem working set, giới hạn container, OOMKilled, MemoryPressure và tiến trình tiêu thụ bộ nhớ lớn.
- **Dung lượng và inode:** kiểm tra DiskPressure, image filesystem, log tăng bất thường và dung lượng ephemeral storage.
- **PID:** xem PIDPressure, số tiến trình và lỗi tạo process/thread.
- **Runtime và kubelet:** kiểm tra trạng thái container runtime, lỗi tạo sandbox, đồng bộ trạng thái Pod, chứng chỉ và kết nối kubelet tới API server.
- **CNI/CSI:** kiểm tra lỗi cấp địa chỉ mạng, tạo interface, attach/mount volume, detach và timeout từ plugin.

Trong cluster tự quản lý, quản trị viên có thể cần kiểm tra journal của kubelet, container runtime và log hệ điều hành trên node. Trong dịch vụ Kubernetes được quản lý, log và thao tác truy cập node có thể do nhà cung cấp kiểm soát; dùng dashboard, metric, event và kênh hỗ trợ được cung cấp thay vì giả định có quyền truy cập trực tiếp.

### Kiểm tra scheduling liên quan đến node

Pod không được lập lịch có thể do tổng tài nguyên yêu cầu vượt phần còn khả dụng, node selector hoặc affinity không khớp, taint chưa có toleration, topology spread constraint không thỏa mãn hoặc PVC chưa sẵn sàng. Kiểm tra event của Pod và mô tả node để phân biệt các trường hợp này.

```bash
kubectl describe pod <pod-name> -n <namespace>
kubectl describe node <node-name>
kubectl get resourcequota,limitrange -n <namespace>
```

Không suy ra khả năng scheduling chỉ bằng cách nhìn phần trăm CPU hoặc RAM đang dùng. Scheduler xét requests và các ràng buộc liên quan; vì vậy một node có mức sử dụng thực tế thấp vẫn có thể không đủ allocatable theo requests của Pod.

## 7. Lớp mặt phẳng điều khiển: kiểm tra khả năng quản lý cluster

Mặt phẳng điều khiển tiếp nhận yêu cầu qua API server và phối hợp duy trì trạng thái cluster. Các thành phần thường gặp gồm API server, scheduler, controller manager và kho dữ liệu trạng thái etcd. Cách triển khai và mức độ hiển thị của từng thành phần phụ thuộc cluster tự quản lý hay dịch vụ được quản lý.

Sự cố control plane thường có phạm vi rộng: nhiều namespace không tạo được tài nguyên, Pod mới không được lập lịch, controller không cập nhật replica hoặc truy vấn API chậm và thất bại. Tuy nhiên, không phải mọi lỗi `kubectl` đều là control-plane incident; xác thực, RBAC, mạng từ máy quản trị hoặc context sai cũng có thể gây ra biểu hiện tương tự.

### Phân loại lỗi khi gọi API

- **Không phân giải hoặc không kết nối được endpoint API:** kiểm tra kubeconfig context, DNS, route, proxy, firewall và endpoint cluster.
- **401 Unauthorized:** kiểm tra danh tính, token, chứng chỉ hoặc cơ chế xác thực được cluster sử dụng.
- **403 Forbidden:** xác thực có thể đã thành công nhưng chủ thể không được phép thực hiện hành động. Kiểm tra RBAC và scope namespace/cluster.
- **Timeout hoặc 5xx:** kiểm tra khả năng sẵn sàng của API server, tải, kết nối tới etcd và sự cố mạng/control plane.
- **API trả về nhưng tài nguyên không đổi:** kiểm tra admission, controller tương ứng, event và trạng thái reconcile; yêu cầu đã được chấp nhận không có nghĩa controller đã hoàn tất xử lý.

Có thể kiểm tra nhanh API server bằng các endpoint health được cung cấp qua API:

```bash
kubectl get --raw='/readyz?verbose'
kubectl get --raw='/livez?verbose'
```

Các endpoint này phản ánh trạng thái health của API server theo các kiểm tra mà nó công bố. Chúng không thay thế việc kiểm tra scheduler, controller manager, etcd, mạng hoặc dịch vụ phụ thuộc; quyền truy cập cũng có thể bị giới hạn bởi cấu hình cluster.

### Kiểm tra scheduler và controller

Nếu Pod mới không được gán node, kiểm tra event `FailedScheduling`, ràng buộc Pod và tài nguyên node trước. Nếu Pod đã được tạo nhưng số replica không hội tụ, kiểm tra controller, ReplicaSet, event và lỗi API. Với cluster tự quản lý, log các thành phần control plane có thể cung cấp nguyên nhân chi tiết. Với control plane do nhà cung cấp quản lý, dùng metric, audit log, event và thông tin tình trạng dịch vụ mà nhà cung cấp công bố.

### Kiểm tra kho dữ liệu trạng thái

etcd lưu trạng thái cluster mà API server sử dụng. Sự cố về quorum, độ trễ ghi/đọc hoặc dung lượng có thể khiến API server không thể hoạt động bình thường. Kiểm tra etcd thường đòi hỏi quyền quản trị và công cụ riêng; không tự chạy lệnh sửa chữa, khôi phục snapshot hoặc thay đổi thành viên cluster khi chưa có quy trình và người chịu trách nhiệm. Trong môi trường được quản lý, chuyển bằng chứng và thời điểm lỗi tới nhà cung cấp nếu dữ liệu chẩn đoán này không hiển thị cho người dùng cluster.

## 8. Kiểm tra phụ thuộc lưu trữ và dịch vụ ngoài

Không phải mọi sự cố của Pod đều xuất phát từ ứng dụng hoặc node. Một workload có thể chờ PVC, volume attach/mount có thể thất bại, database có thể hết connection hoặc broker có thể tích lũy message. Hãy xác định phụ thuộc cụ thể và kiểm tra ở cả hai phía: tài nguyên Kubernetes đại diện cho phụ thuộc và dịch vụ thực sự cung cấp dữ liệu.

### Với lưu trữ

```bash
kubectl get pvc,pv -n <namespace>
kubectl describe pvc <claim-name> -n <namespace>
kubectl get storageclass
```

Nếu PVC ở trạng thái `Pending`, xem StorageClass, provisioner, access mode, dung lượng, topology và event. Nếu Pod không mount được volume, kiểm tra event của Pod, trạng thái PV/PVC, attach/detach và log CSI khi có quyền. Với StatefulSet, cần thận trọng vì mỗi replica có thể gắn với một claim riêng và dữ liệu có vòng đời khác Pod.

### Với database, queue và dịch vụ ngoài

Kiểm tra kết nối từ đúng namespace và đúng danh tính mà ứng dụng sử dụng; xem giới hạn connection, quota, latency, lỗi xác thực, TLS, DNS và tình trạng dịch vụ. Đối chiếu metric phía client và phía server. Nếu database khỏe nhưng chỉ một workload không kết nối được, kiểm tra cấu hình Secret, DNS, NetworkPolicy và pool kết nối của workload đó.

Không xóa PVC, PV hoặc dữ liệu để thử khắc phục một sự cố kết nối. Xóa hoặc tạo lại tài nguyên lưu trữ có thể gây mất dữ liệu hoặc làm thay đổi vòng đời dữ liệu. Mọi thao tác phục hồi dữ liệu cần dựa trên chính sách backup, snapshot và quy trình khôi phục đã được xác nhận.

## 9. Quy trình thực hiện một vòng chẩn đoán

Quy trình sau giúp nhóm vận hành đi từ biểu hiện tới nguyên nhân với các bước có thể kiểm chứng:

```mermaid
flowchart TD
    A[Tiếp nhận tín hiệu và xác định tác động] --> B[Chụp trạng thái, ghi mốc thời gian và thay đổi gần đây]
    B --> C[Kiểm tra ứng dụng: lỗi, latency, log, trace]
    C --> D{Ứng dụng có nhận và xử lý request?}
    D -- Không --> E[Kiểm tra discovery, DNS, Service và đường mạng]
    D -- Có --> F{Lỗi nằm trong logic hoặc dependency?}
    F -- Có --> G[Khoanh vùng ứng dụng hoặc dịch vụ phụ thuộc]
    F -- Chưa rõ --> H[Kiểm tra Pod, controller, probe và rollout]
    E --> H
    H --> I{Pod được lập lịch và sẵn sàng?}
    I -- Không --> J[Kiểm tra event, tài nguyên, PVC và ràng buộc scheduling]
    I -- Có --> K[Kiểm tra node và các plugin runtime/network/storage]
    J --> K
    K --> L{Nhiều workload hoặc API cùng bị ảnh hưởng?}
    L -- Có --> M[Kiểm tra mặt phẳng điều khiển và tình trạng cluster]
    L -- Không --> N[Xác minh giả thuyết tại lớp cục bộ]
    M --> O[Chọn biện pháp giảm tác động có kiểm soát]
    N --> O
    G --> O
    O --> P[Theo dõi chỉ số, xác nhận phục hồi và ghi nhận nguyên nhân]
```

Khi đi theo quy trình, không nhất thiết phải hoàn tất toàn bộ lớp mới được quay lại một lớp trước. Bằng chứng mới có thể làm thay đổi giả thuyết. Ví dụ, nếu metric ứng dụng cho thấy request không hề đến Pod, cần quay lại gateway, DNS và Service thay vì tiếp tục phân tích stack trace của ứng dụng.

### Bảng quyết định nhanh

| Tín hiệu đầu tiên | Kiểm tra ngay | Nếu kết quả bình thường, chuyển tới |
|---|---|---|
| Người dùng báo lỗi, metric ứng dụng tăng 5xx | Log, trace, endpoint và phiên bản ứng dụng | Gateway, Service, dependency và workload |
| Service không có endpoint | Selector, label, Pod readiness và EndpointSlice | Controller, probe và trạng thái Pod |
| Pod `Pending` | Event scheduling, requests, quota, taint, affinity, PVC | Node capacity, scheduler và storage |
| Pod restart liên tục | Exit code, log `--previous`, probe, OOM | Config/Secret, dependency, runtime và node |
| Nhiều Pod trên một node cùng lỗi | Node condition, event, kubelet, runtime, CNI/CSI | Control plane hoặc sự cố hạ tầng node |
| Nhiều namespace không tạo/cập nhật được tài nguyên | API connectivity, xác thực/RBAC, API readiness | Admission, scheduler, controllers, etcd hoặc nhà cung cấp |
| Chỉ request gọi database bị chậm | Trace, pool kết nối, DNS, TLS và metric database | NetworkPolicy, CNI, node và dịch vụ ngoài |

## 10. Ví dụ: dịch vụ web tăng timeout sau một lần phát hành

Giả sử ngay sau khi phát hành phiên bản mới, tỷ lệ timeout tăng từ mức nền thấp lên mức cao. Một số người dùng vẫn truy cập được, một số request chậm hoặc thất bại. Cluster vẫn trả lời lệnh `kubectl`.

**Bước 1 — Xác định phạm vi.** Dashboard cho thấy lỗi tập trung ở một phiên bản ứng dụng và một nhóm endpoint. Các dịch vụ khác vẫn hoạt động. Điều này làm giảm khả năng xảy ra sự cố control plane diện rộng, nhưng chưa loại trừ lỗi mạng hoặc dependency dùng chung.

**Bước 2 — Kiểm tra ứng dụng.** Trace cho thấy request chậm ở chặng truy vấn database. Log của phiên bản mới có nhiều lần timeout khi lấy connection từ pool. Các endpoint không dùng database vẫn khỏe. Giả thuyết ban đầu chuyển sang cấu hình pool hoặc kết nối database.

**Bước 3 — Kiểm tra workload.** Deployment có đủ replica nhưng một phần Pod mới chưa sẵn sàng. `kubectl describe pod` cho thấy readiness probe thất bại sau khi thời gian khởi tạo tăng. Log `--previous` không cho thấy container crash; số restart thấp. Điều này cho thấy ứng dụng vẫn chạy nhưng chưa đáp ứng điều kiện sẵn sàng.

**Bước 4 — Kiểm tra Service và mạng.** EndpointSlice có các Pod sẵn sàng, selector khớp và DNS phân giải đúng. Kiểm tra kết nối từ Pod mới tới database thành công nhưng độ trễ cao khi tải tăng. NetworkPolicy không có thay đổi gần thời điểm phát hành. Giả thuyết lỗi DNS hoặc policy mạng yếu đi.

**Bước 5 — Kiểm tra node và control plane.** Các Pod cũ và mới phân bố trên nhiều node; node condition bình thường, không có pressure đáng kể. API readiness bình thường, các workload khác được điều hòa. Không có bằng chứng cho thấy control plane gây ra sự cố.

**Bước 6 — Xác minh dependency và cấu hình.** So sánh values và cấu hình hiệu lực giữa hai revision cho thấy phiên bản mới giảm giới hạn pool connection trong khi tăng số worker đồng thời. Database không hết tài nguyên tổng thể, nhưng ứng dụng mới tạo ra tranh chấp connection và chờ pool. Nhóm vận hành có thể cân nhắc khôi phục cấu hình đã biết là tốt hoặc phát hành cấu hình sửa lỗi theo quy trình thay đổi; sau đó xác nhận latency, timeout, readiness và số connection trở về phạm vi bình thường.

Trong ví dụ này, việc API server khỏe không chứng minh ứng dụng khỏe; việc Pod `Running` không chứng minh Pod sẵn sàng; và việc Service có endpoint không chứng minh dependency phía sau đáp ứng được tải. Mỗi lớp trả lời một câu hỏi khác nhau, giúp loại trừ nguyên nhân dựa trên bằng chứng.

## 11. Giảm tác động và xác minh phục hồi

Chẩn đoán và khôi phục có liên quan nhưng là hai hoạt động cần kiểm soát. Khi tác động đang diễn ra, có thể cần giảm lưu lượng, tạm dừng rollout, chuyển traffic hoặc khôi phục phiên bản/cấu hình đã biết là tốt. Chọn biện pháp dựa trên phạm vi ảnh hưởng, khả năng đảo ngược và rủi ro dữ liệu. Tuân thủ quyền hạn và quy trình thay đổi của môi trường trước khi thực hiện hành động có tác động.

Một số nguyên tắc khi giảm tác động:

- Ưu tiên biện pháp có phạm vi nhỏ, có thể quan sát và có thể đảo ngược.
- Ghi lại trạng thái và revision trước khi thay đổi để có thể so sánh sau đó.
- Tránh tăng replica một cách máy móc nếu dependency hoặc node đã quá tải; việc thêm tải có thể làm tình hình xấu hơn.
- Không xóa tài nguyên lưu trữ, Secret, namespace hoặc node như một bước thử nghiệm tùy tiện.
- Nếu nghi ngờ lỗi control plane hoặc storage có nguy cơ ảnh hưởng dữ liệu, phối hợp với người quản trị cluster hoặc nhà cung cấp trước khi thao tác phục hồi.

Sau khi áp dụng biện pháp, xác minh theo đúng triệu chứng ban đầu:

1. Tỷ lệ lỗi và latency đã trở về ngưỡng chấp nhận được trong khoảng thời gian đủ dài chưa?
2. Request mẫu có hoàn thành đúng chức năng và dữ liệu có nhất quán không?
3. Số replica mong muốn, replica sẵn sàng và trạng thái rollout có hội tụ không?
4. Event, restart count, node condition, PVC và EndpointSlice có còn biểu hiện bất thường không?
5. Các dependency có phục hồi và backlog có giảm theo tốc độ dự kiến không?
6. Biện pháp giảm tác động có tạo ra tác dụng phụ hoặc che khuất lỗi ban đầu không?

Không đánh dấu sự cố đã giải quyết chỉ vì một lệnh trả về thành công hoặc một Pod chuyển sang `Running`. Phục hồi cần được xác nhận bằng trải nghiệm dịch vụ, chỉ số vận hành và trạng thái tài nguyên liên quan.

## 12. Ghi nhận nguyên nhân và cải thiện khả năng quan sát

Sau sự cố, lập báo cáo có thể tái hiện diễn biến và giúp giảm thời gian xử lý lần sau. Báo cáo nên có:

- **Tác động:** ai hoặc thành phần nào bị ảnh hưởng, thời gian bắt đầu/kết thúc, mức độ và chức năng suy giảm.
- **Dòng thời gian:** tín hiệu đầu tiên, thay đổi gần nhất, các phát hiện, quyết định, hành động và thời điểm phục hồi.
- **Nguyên nhân trực tiếp và điều kiện góp phần:** ví dụ cấu hình pool sai là nguyên nhân trực tiếp; thiếu cảnh báo connection wait hoặc readiness không phản ánh dependency là điều kiện góp phần.
- **Bằng chứng:** dashboard, log, trace, event, manifest/revision, trạng thái tài nguyên và kết quả kiểm tra trước/sau.
- **Biện pháp xử lý:** điều gì đã giảm tác động, điều gì đã sửa nguyên nhân và cách xác nhận hiệu quả.
- **Hành động tiếp theo:** chủ sở hữu, mức ưu tiên và tiêu chí hoàn thành cho việc cải thiện code, cấu hình, tài nguyên, cảnh báo, runbook hoặc quy trình phát hành.

Nên cải thiện khả năng quan sát ở nơi quá trình chẩn đoán bị dừng vì thiếu bằng chứng. Nếu không biết request nào chậm ở dependency nào, bổ sung trace và metric phù hợp. Nếu không xác định được Pod restart vì sao, bảo đảm log được lưu đủ lâu và có event alert. Nếu sự cố chỉ xảy ra trên một node nhưng không có dashboard node condition, bổ sung metric và cảnh báo cho node, kubelet, runtime và dung lượng đĩa.

## 13. Checklist thực hành

Trước khi kết thúc một vòng điều tra, hãy kiểm tra các câu sau:

- [ ] Đã mô tả tác động, phạm vi, thời điểm và mức độ nghiêm trọng.
- [ ] Đã lưu bằng chứng ban đầu trước khi thay đổi hệ thống.
- [ ] Đã đối chiếu metric, log và trace ở lớp ứng dụng.
- [ ] Đã kiểm tra DNS, Service, EndpointSlice, port và policy mạng khi đường request có dấu hiệu bất thường.
- [ ] Đã kiểm tra controller, replica, Pod, event, log trước đó và probe.
- [ ] Đã kiểm tra node condition, tài nguyên, kubelet/runtime và plugin mạng/lưu trữ khi có dấu hiệu liên quan.
- [ ] Đã phân biệt lỗi truy cập API, xác thực, phân quyền, admission và các thành phần điều khiển.
- [ ] Đã kiểm tra PVC/PV hoặc dịch vụ phụ thuộc nếu ứng dụng cần chúng.
- [ ] Mỗi giả thuyết quan trọng có bằng chứng ủng hộ hoặc phản bác.
- [ ] Biện pháp giảm tác động có phạm vi phù hợp và được thực hiện theo quyền hạn/quy trình.
- [ ] Phục hồi được xác nhận bằng chức năng dịch vụ và trạng thái tài nguyên.
- [ ] Báo cáo có dòng thời gian, nguyên nhân, bằng chứng và hành động cải thiện có chủ sở hữu.

## Kết luận

Phân tích theo lớp giúp chuyển một triệu chứng mơ hồ thành các giả thuyết có thể kiểm chứng. Bắt đầu từ ứng dụng để hiểu tác động thực tế, kiểm tra discovery và mạng để xác nhận đường đi của request, xem workload để đánh giá trạng thái mong muốn, kiểm tra node để tìm vấn đề môi trường thực thi và mở rộng tới mặt phẳng điều khiển khi phạm vi ảnh hưởng cho thấy cluster không thể quản lý trạng thái bình thường. Luôn xem xét phụ thuộc dữ liệu và dịch vụ ngoài, lưu bằng chứng trước khi thay đổi và xác minh phục hồi bằng cả trải nghiệm dịch vụ lẫn trạng thái cluster.
