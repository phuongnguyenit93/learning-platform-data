# Xử lý DaemonSet, static Pod và dữ liệu tạm khi bảo trì node

> **Chương:** Vận hành node
>
> **Bối cảnh:** Kubernetes vận hành theo trạng thái mong muốn: controller và kubelet cố duy trì workload, nhưng mỗi loại Pod có cách quản lý vòng đời khác nhau. Khi đưa node ra khỏi phục vụ để bảo trì, cần hiểu Pod nào có thể được di dời, Pod nào vẫn bám node và dữ liệu nào sẽ biến mất khi Pod bị thay thế.

## 1. Vấn đề thực tế khi bảo trì một node

Giả sử node `worker-03` đang chứa:

- Ba Pod ứng dụng `checkout-api` thuộc Deployment, trong đó một Pod có volume `emptyDir` chứa tệp xử lý tạm.
- Một Pod `log-agent` thuộc DaemonSet, thu thập log cục bộ của node.
- Một Pod `storage-plugin` thuộc DaemonSet, cung cấp thành phần CSI trên node.
- Có thể có Pod dạng **static Pod** do kubelet trên node tạo trực tiếp từ manifest cục bộ, chẳng hạn thành phần control plane trên node do kubeadm quản lý.

Người vận hành cần nâng cấp hệ điều hành và dự định thực hiện:

~~~bash
kubectl drain worker-03 --ignore-daemonsets
~~~

Lệnh có thể chưa hoàn thành do Pod ứng dụng có `emptyDir`, Pod không có controller hoặc PodDisruptionBudget (PDB) không cho phép eviction. Ngay cả khi drain hoàn tất, Pod DaemonSet và static Pod vẫn có thể hiện diện. Khi node thực sự tắt, những Pod đó cũng ngừng hoạt động; thông điệp “drained” **không có nghĩa đã chuyển toàn bộ quá trình trên node sang chỗ khác**.

Cần trả lời ba câu hỏi độc lập:

1. **Ai quản lý Pod?** Deployment/StatefulSet/Job, DaemonSet, kubelet dưới dạng static Pod, hay Pod được tạo thủ công?
2. **Có thể chấm dứt và tạo lại Pod ở đâu?** Controller, scheduler, Eviction API, PDB, ràng buộc node và volume quyết định điều này.
3. **Dữ liệu nào sẽ tồn tại sau khi Pod bị thay thế hoặc node bị bảo trì?** `emptyDir`, container writable layer, `hostPath`, local PersistentVolume và storage mạng có vòng đời khác nhau.

**Mục tiêu bài học:** lập kế hoạch và thực hiện bảo trì node an toàn, biết vì sao `kubectl drain` xử lý DaemonSet/static Pod khác workload thông thường, định lượng rủi ro dữ liệu tạm, và xác minh hệ thống phục hồi sau bảo trì.

## 2. Bốn loại Pod cần phân biệt

| Loại Pod | Ai tạo và duy trì? | Ràng buộc với node | Khi `kubectl drain` chạy |
|---|---|---|---|
| Pod của Deployment/ReplicaSet | Controller API, scheduler và kubelet | Thường có thể được tạo lại trên node khác nếu đủ điều kiện | Thường được yêu cầu eviction; có thể bị PDB hoặc điều kiện khác chặn |
| Pod của StatefulSet/Job | Controller tương ứng, scheduler và kubelet | Có thể bị ràng buộc bởi volume, hostname, affinity | Thường được yêu cầu eviction, nhưng Pod thay thế chưa chắc schedule/mount được |
| **DaemonSet Pod** | DaemonSet controller tạo Pod cho các node đủ điều kiện | Thiết kế để chạy một bản trên node phù hợp | `drain` mặc định từ chối nếu không có `--ignore-daemonsets`; khi bỏ qua, Pod vẫn nằm trên node |
| **Static Pod** | Kubelet trên node đọc manifest tĩnh | Gắn trực tiếp với node và cấu hình cục bộ | `drain` không thể xóa static Pod qua API; mirror Pod không phải đối tượng điều khiển được từ API |
| Pod tạo thủ công, không có controller | Người dùng/API client | Có thể có ràng buộc node; không được tự tái tạo | `drain` có thể từ chối trừ khi dùng `--force`; Pod bị xóa sẽ không tự sinh lại |

“Có controller” là điểm phân biệt quan trọng nhưng chưa đủ để quyết định an toàn. Một Deployment có `nodeSelector` cứng, một StatefulSet sử dụng local PV hoặc một Job phụ thuộc dữ liệu chỉ tồn tại trên node cũ có thể không khôi phục được sau eviction.

### 2.1. Luồng xử lý của drain

~~~mermaid
flowchart TD
    A["Chuẩn bị bảo trì node"] --> B["Cordon: đánh dấu node<br/>unschedulable"]
    B --> C["Liệt kê các Pod trên node"]
    C --> D{"Phân loại Pod"}
    D --> E["Pod do controller<br/>thông thường quản lý"]
    D --> F["DaemonSet Pod"]
    D --> G["Static / mirror Pod"]
    D --> H["Pod không controller"]
    E --> I{"Eviction / PDB /<br/>dữ liệu tạm cho phép?"}
    I -- "Có" --> J["Evict Pod, controller<br/>tạo/thay thế theo nhu cầu"]
    I -- "Không" --> K["Drain chờ hoặc dừng,<br/>cần xử lý nguyên nhân"]
    F --> L["Chỉ bỏ qua khi có<br/>--ignore-daemonsets"]
    G --> M["Không xóa được từ API;<br/>xử lý theo kubelet/node"]
    H --> N["Cần xử lý thủ công;<br/>--force có thể cho phép xóa"]
    J --> O["Kiểm tra Pod thay thế<br/>Ready, dữ liệu và SLI"]
    L --> P["Node vẫn có thể còn<br/>DaemonSet/static Pod"]
    M --> P
    N --> O
    O --> Q["Bảo trì thực tế và<br/>kiểm chứng sau bảo trì"]
    P --> Q
~~~

Đây là cách hình dung, không thay thế hành vi chi tiết của `kubectl` theo phiên bản. Khi cần kết luận cho một sự cố, ưu tiên đọc thông báo cụ thể của lệnh drain, trạng thái Pod và Events trên cluster.

## 3. Lập danh sách Pod trên node trước mọi thao tác

Bắt đầu bằng các lệnh chỉ đọc. Thay toàn bộ placeholder `<TEN_NODE>`, `<NAMESPACE>` và `<TEN_POD>` bằng giá trị thật trước khi chạy.

~~~bash
kubectl get nodes -o wide
kubectl describe node <TEN_NODE>
kubectl get pods -A --field-selector spec.nodeName=<TEN_NODE> -o wide
kubectl get pdb -A
~~~

`kubectl get pods -A --field-selector spec.nodeName=...` giúp xác định Pod hiện được API ghi nhận trên node, bao gồm Pod ứng dụng, DaemonSet và mirror Pod nếu kubelet đã tạo bản ghi mirror. Không kết luận là node không còn process chỉ vì một API query không trả kết quả: kubelet, network partition hoặc API server không khả dụng có thể làm dữ liệu quan sát bị chậm.

Để xem một Pod được controller nào quản lý:

~~~bash
kubectl -n <NAMESPACE> get pod <TEN_POD> -o yaml
kubectl -n <NAMESPACE> describe pod <TEN_POD>
~~~

Chú ý:

- `metadata.ownerReferences`: `kind: DaemonSet`, `ReplicaSet`, `StatefulSet` hoặc `Job`.
- `spec.nodeName`: node hiện được chỉ định thực thi Pod.
- `spec.volumes` và `containers[].volumeMounts`: dữ liệu tạm, local storage và mount nào sẽ bị ảnh hưởng.
- `status.conditions`, đặc biệt `Ready`, và container termination state.
- `metadata.annotations`: dấu hiệu mirror Pod như `kubernetes.io/config.mirror` hoặc nguồn `kubernetes.io/config.source: file`, nếu kubelet tạo.

**Cẩn trọng với ownerReferences:** Pod của Deployment thường có owner trực tiếp là ReplicaSet, rồi ReplicaSet mới thuộc Deployment; vì vậy không thấy `kind: Deployment` trong owner của Pod là bình thường.

Một số tín hiệu nhận dạng khác:

~~~bash
kubectl get daemonsets -A -o wide
kubectl -n kube-system get pods -o wide
kubectl -n kube-system get pod <TEN_POD> -o yaml
~~~

Static Pod có thể có mirror Pod mang tên kèm tên node và không có ownerReference của Deployment/DaemonSet. **Không phải mọi Pod thiếu ownerReference đều là static Pod**; phải kiểm tra annotation và nguồn cấu hình kubelet nếu có quyền quản trị node.

## 4. DaemonSet: vì sao drain không tự di dời?

### 4.1. DaemonSet được sinh ra để gắn với node

DaemonSet đảm bảo một Pod chạy trên mỗi node phù hợp hoặc tập node phù hợp, tùy selector, affinity và taint/toleration. Các trường hợp phổ biến:

- CNI agent hỗ trợ mạng Pod trên từng node.
- CSI node plugin hỗ trợ mount/unmount volume.
- `kube-proxy` hoặc thành phần dataplane tương đương.
- Log/metrics/trace collector chạy gần tài nguyên node.
- Node security, hardware device hoặc monitoring agent.

Nếu node `worker-03` được bảo trì, mục tiêu thường là **dừng việc phục vụ workload ứng dụng trên node đó** và sau đó đưa node quay lại cluster. Không có “Pod DaemonSet thay thế trên node khác” cho chính node `worker-03`: các node khác vốn có Pod DaemonSet riêng của chúng.

DaemonSet controller có những toleration đặc thù để đáp ứng điều kiện node, trong đó các Pod phù hợp thường có thể chạy trên node được đánh dấu unschedulable. Vì vậy `kubectl cordon` không đồng nghĩa xóa DaemonSet Pod.

### 4.2. Cờ --ignore-daemonsets có ý nghĩa chính xác gì?

Nếu drain gặp DaemonSet Pod, thường cần:

~~~bash
kubectl drain <TEN_NODE> --ignore-daemonsets
~~~

Cờ `--ignore-daemonsets` **cho phép drain bỏ qua DaemonSet Pod** trong quá trình xử lý; **không xóa** và **không di chuyển** DaemonSet Pod. Các DaemonSet Pod có thể vẫn Running trên node đã cordon cho đến lúc bảo trì khiến node hoặc kubelet ngừng hoạt động.

Không nhầm:

| Hành động | DaemonSet Pod trên node |
|---|---|
| `kubectl cordon` | Thông thường vẫn chạy |
| `kubectl drain` không có `--ignore-daemonsets` | Có thể dừng với lỗi yêu cầu bỏ qua DaemonSet |
| `kubectl drain --ignore-daemonsets` | DaemonSet Pod bị bỏ qua, không bị drain xóa |
| Bảo trì/reboot node | DaemonSet Pod sẽ dừng khi runtime/node dừng; sau khi node trở lại, kubelet/controller sẽ hội tụ theo cấu hình |
| Xóa một DaemonSet Pod thủ công | DaemonSet controller có thể tạo lại Pod cho node phù hợp; có nguy cơ gián đoạn agent ngay lúc bảo trì |

**Vì sao không xóa DaemonSet Pod để “làm sạch node”?** CNI, CSI và logging agent có thể cần cho phần còn lại của việc drain: nếu dừng network/storage plugin trước khi evict workload, kết nối và detach volume có thể gặp sự cố. Phải đánh giá phụ thuộc thực tế và theo runbook của nhà cung cấp/add-on.

### 4.3. Đọc trạng thái DaemonSet

~~~bash
kubectl get daemonsets -A -o wide
kubectl -n kube-system describe daemonset <TEN_DAEMONSET>
kubectl -n kube-system get pods -o wide
~~~

Với DaemonSet, những chỉ số quan trọng gồm:

- `DESIRED`: số node được xác định cần chạy DaemonSet Pod.
- `CURRENT`: số node đã có Pod do DaemonSet quản lý.
- `READY`: số node có Pod DaemonSet Ready.
- `AVAILABLE`: số Pod DaemonSet được tính available theo thông tin controller.
- `UP-TO-DATE`: số Pod mang Pod template hiện tại.

Số lượng DaemonSet Pod có thể thay đổi trong quá trình node thêm/bớt, thay label/taint hoặc rollout DaemonSet. Không dùng “DaemonSet Ready trên các node còn lại” để chứng minh agent trên node đang bảo trì đã xử lý xong dữ liệu local: cần kiểm tra riêng khả năng flush và mức mất log/metric được chấp nhận.

### 4.4. Đặc biệt chú ý agent có dữ liệu trong bộ đệm

Một log collector có thể đặt buffer trên `emptyDir` hoặc `hostPath`. Khi node bị reboot:

- Buffer trong `emptyDir` của Pod bị tạo lại có thể mất.
- Buffer trên `hostPath` có thể còn sau reboot trên cùng máy, nhưng không chuyển sang node khác và có thể mất khi reimage/thay ổ đĩa.
- Nếu output backend tạm thời không truy cập được, cần đánh giá khả năng flush và retry trước khi ngắt node.
- Agent có thể bị ngắt nguồn đột ngột khi node mất điện dù lần bảo trì ban đầu đã lên lịch.

Cần biết ý nghĩa của `at-most-once`, `at-least-once` và khả năng chịu trùng của pipeline log/telemetry thực tế. Một drain thành công không tự bảo đảm mọi log đã đến backend.

## 5. Static Pod và mirror Pod: kubelet quản lý trực tiếp

### 5.1. Static Pod khác Pod thông thường ở đâu?

**Static Pod** được kubelet trên một node quản lý từ manifest cục bộ hoặc cấu hình tĩnh đã chỉ định, **không được tạo bởi Deployment/DaemonSet controller thông thường**. Kubelet sẽ cố chạy Pod theo manifest khi có điều kiện, kể cả khi API server không hoạt động, bởi nguồn mong muốn nằm tại kubelet.

Ở một số cluster dùng kubeadm, các thành phần control plane như `kube-apiserver`, `kube-controller-manager`, `kube-scheduler` và đôi khi `etcd` được triển khai bằng static Pod. Tuy nhiên cluster managed/cloud có thể quản trị control plane theo cách khác; không suy cấu trúc hệ thống từ tên node.

Kubelet thường tạo một **mirror Pod** trong Kubernetes API để có thể xem trạng thái static Pod bằng `kubectl get pods`. Mirror Pod phản ánh static Pod, nhưng thay đổi hoặc xóa mirror Pod thông qua API **không phải** là cách thay đổi manifest chạy trên node. Kubelet có thể tạo lại mirror Pod.

### 5.2. Vì sao drain không xóa static Pod?

`kubectl drain` làm việc qua Kubernetes API và Eviction API cho những Pod có thể quản lý theo cơ chế đó. Static Pod gắn với kubelet và nguồn manifest cục bộ; mirror Pod không phải workload có thể trực tiếp điều khiển bằng xóa/eviction qua API server.

Vì vậy:

- `kubectl drain` **không xóa mirror Pod** và không dừng static Pod thông qua Eviction API.
- `--ignore-daemonsets` chỉ xử lý việc bỏ qua DaemonSet; nó không chuyển static Pod thành Pod thường.
- `--force` của `kubectl drain` không biến mirror Pod thành Pod có thể xóa qua API.
- Khi node thực sự dừng/reboot, static Pod trên node đó cũng dừng; khi kubelet trở lại và manifest vẫn tồn tại, kubelet tiếp tục cố chạy nó.

Điều này có hệ quả lớn nếu node đang vận hành control plane: một cuộc bảo trì đơn lẻ có thể tạm mất một API server instance; một cuộc bảo trì đồng thời nhiều node có thể làm mất quorum `etcd` hoặc mất khả dụng control plane.

### 5.3. Tìm nguồn cấu hình static Pod

Trên node có quyền quản trị, kiểm tra cấu hình kubelet, đặc biệt trường `staticPodPath`. Với nhiều cài đặt kubeadm, đường dẫn thường gặp là `/etc/kubernetes/manifests`, nhưng **không mặc định mọi cluster đều dùng đường dẫn này**.

Ví dụ câu lệnh kiểm tra khi đang đăng nhập vào node được phép quản trị:

~~~bash
sudo grep -n 'staticPodPath' /var/lib/kubelet/config.yaml
sudo ls -la /etc/kubernetes/manifests
~~~

Câu lệnh thứ hai chỉ có ý nghĩa khi manifest thực sự nằm ở đó. Việc kiểm tra phải tuân theo quy trình quyền truy cập node của tổ chức. Không chỉnh sửa hay di chuyển file trong thư mục static Pod chỉ để kiểm tra: kubelet có thể nhận thay đổi ngay và khởi tạo lại thành phần quan trọng.

**Giới hạn của static Pod:** Vì được kubelet quản lý ngoài cơ chế controller thông thường, static Pod không thể tham chiếu các API object khác theo cách một Pod thông thường làm, như `ServiceAccount`, `ConfigMap` hay `Secret`. Với control plane, credential/certificate thường được cung cấp qua cấu hình hoặc file trên node theo cơ chế của distribution. Không áp dụng máy móc manifest Deployment sang static Pod.

### 5.4. Các bước bảo trì control-plane node cần khác worker node

Đối với node chứa static Pod control plane, cần kiểm tra trước:

1. Control plane có bao nhiêu replica và được phân bố trên những node nào?
2. Nếu dùng etcd, cluster có quorum và các member còn lại khỏe không?
3. Load balancer/API endpoint có điều phối được khi một API server instance dừng không?
4. Có backup/snapshot và kế hoạch khôi phục phù hợp với etcd/storage quan trọng không?
5. Nhà cung cấp hoặc distribution có quy trình node upgrade, certificate rotation hay control-plane failover bắt buộc không?

Không coi `kubectl drain` là thủ tục đủ cho control-plane node. Nó giải quyết phần di dời các Pod có thể evict, **không đảm bảo an toàn quorum, backup hay lifecycle của static Pod**.

## 6. Dữ liệu tạm: phải hiểu vòng đời trước khi evict

### 6.1. emptyDir là gì?

Volume `emptyDir` được tạo khi Pod được gán lên node và có một thư mục dành cho Pod. Nó có thể lưu file tạm, cache, vùng trao đổi dữ liệu giữa container hoặc dữ liệu trung gian.

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: temp-worker
  namespace: batch
spec:
  containers:
    - name: worker
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      volumeMounts:
        - name: scratch
          mountPath: /scratch
  volumes:
    - name: scratch
      emptyDir: {}
~~~

Các tính chất quan trọng:

- **Container restart trong cùng Pod** thường không xóa `emptyDir`; dữ liệu còn trong phạm vi vòng đời Pod trên node.
- **Pod bị xóa/evict và một Pod mới được tạo**: Pod mới nhận `emptyDir` mới, không tự có dữ liệu của Pod trước.
- **Pod trên node mất hoàn toàn dữ liệu hoặc node được thay mới/reimage**: không thể dựa vào `emptyDir` để phục hồi.
- `emptyDir` không phải backup, không nhân bản dữ liệu giữa các node và không có cơ chế migrate dữ liệu khi drain.
- Có thể dùng `medium: Memory` cho vùng dữ liệu trên tmpfs; dữ liệu sẽ mất khi Pod kết thúc và tiêu thụ bộ nhớ thực tế.

Đừng hiểu chữ “empty” là thư mục luôn trống trong lúc Pod đang chạy. Nó có thể chứa hàng GB dữ liệu cần thiết cho request/job hiện tại; kubelet không biết liệu ứng dụng có thể tái tạo dữ liệu hay không.

### 6.2. emptyDir trên đĩa và trên RAM

| Khai báo | Nơi lưu trữ | Rủi ro khi bảo trì |
|---|---|---|
| `emptyDir: {}` | Node ephemeral storage theo cấu hình kubelet/runtime | Dữ liệu mất khi Pod bị xóa/thay thế; tiêu thụ dung lượng node |
| `emptyDir: {medium: Memory}` | tmpfs dùng RAM | Mất khi Pod kết thúc; có thể góp phần gây memory pressure/OOM |
| `emptyDir` có `sizeLimit` | Có giới hạn kích thước được cấu hình; hành vi thực thi phụ thuộc loại storage và tài nguyên | Giới hạn không biến dữ liệu thành bền vững, cũng không thay backup |
| Container writable layer | Lớp ghi của **container instance** | Có thể mất khi container restart/recreate, ngay cả khi Pod vẫn tồn tại |
| `hostPath` | Thư mục/file của host node | Có thể còn trên cùng node sau Pod bị xóa, nhưng không được di chuyển; rủi ro bảo mật và phụ thuộc node |
| Local PersistentVolume | Dữ liệu local có PV/PVC và node affinity | Pod có thể không schedule được sang node khác; không tự replicate/migrate |
| Network/CSI PersistentVolume | Backend bền vững theo StorageClass/driver | Có thể attach trên node khác nếu access mode, topology và driver cho phép; cần xét detach/attach và khôi phục |
| Projected ConfigMap/Secret volume | Nội dung từ API object qua kubelet | Có thể tái tạo từ đối tượng nguồn; không dùng làm nơi lưu dữ liệu ứng dụng |

`hostPath` và local PV **không phải là `emptyDir`**. Cờ `--delete-emptydir-data` không giải quyết việc sao lưu dữ liệu trên hostPath hoặc sự phụ thuộc node của local PV.

### 6.3. Cách kiểm tra Pod có dùng emptyDir

Trước maintenance, xem manifest từng Pod trên node:

~~~bash
kubectl -n <NAMESPACE> get pod <TEN_POD> -o yaml
kubectl -n <NAMESPACE> describe pod <TEN_POD>
~~~

Trong `spec.volumes`, tìm:

~~~yaml
volumes:
  - name: cache
    emptyDir:
      sizeLimit: 2Gi
  - name: scratch-in-memory
    emptyDir:
      medium: Memory
      sizeLimit: 128Mi
~~~

Sau đó đối chiếu `containers[].volumeMounts` để biết ứng dụng đang ghi vào đường dẫn nào; một Pod có thể dùng nhiều volume cho các mục đích khác nhau.

Nếu file quan trọng nằm trong `/tmp` hoặc đường dẫn do ứng dụng chọn, phải xác định nó nằm trên container writable layer, `emptyDir` hay một volume khác. Chỉ nhìn tên thư mục `/tmp` không đủ để kết luận dữ liệu được lưu thế nào.

### 6.4. Phân loại dữ liệu trước khi quyết định mất

| Dữ liệu | Ví dụ | Có thể xóa khi drain? | Biện pháp phù hợp |
|---|---|---|---|
| Cache tái tạo được | Download cache, build cache | Có thể, nếu tác động thời gian warm-up chấp nhận được | Đo cold-start, capacity và độ trễ sau restart |
| File tạm của request đang xử lý | Upload chưa hoàn tất, file transcode | Chỉ khi có retry/checkpoint hoặc chấp nhận mất request | Graceful shutdown, hoàn tất/in-flight retry |
| Checkpoint của job dài | Tiến độ tính toán, offset nội bộ | Không nếu không có nơi bền vững | Đồng bộ vào PVC/object storage/DB trước eviction |
| Session/người dùng chỉ lưu local | Session file, token trạng thái | Thường không an toàn để mất | Lưu session bên ngoài Pod hoặc thiết kế stateless |
| Buffer log/metrics chưa gửi | Agent queue trên node | Tùy mục tiêu mất dữ liệu chấp nhận | Flush, durable buffer và kiểm tra exporter |
| Dữ liệu database/PV local | Database files, WAL | Không coi là dữ liệu tạm có thể bỏ | Quorum, replica, snapshot, fencing và migration riêng |

Phân loại theo **RPO** (mức dữ liệu có thể mất) và **RTO** (thời gian phục hồi có thể chấp nhận). Nếu không có cơ chế tái tạo, checkpoint hoặc backup, thao tác chấp nhận xóa `emptyDir` có thể đồng nghĩa mất dữ liệu nghiệp vụ.

## 7. Các cờ kubectl drain thường gây hiểu nhầm

~~~bash
kubectl drain <TEN_NODE> --ignore-daemonsets --timeout=15m
~~~

Lệnh này đưa node vào trạng thái unschedulable và cố evict Pod có thể xử lý theo Eviction API. Tuy nhiên, kết quả phụ thuộc loại Pod, PDB, storage và dữ liệu tạm. Cần đánh giá các cờ sau:

| Cờ | Tác dụng thực tế | Rủi ro/giới hạn |
|---|---|---|
| `--ignore-daemonsets` | Bỏ qua DaemonSet Pod trong drain | DaemonSet vẫn chạy trên node, không được chuyển đi |
| `--delete-emptydir-data` | Cho phép tiếp tục xóa/evict Pod dùng `emptyDir` dù dữ liệu trong volume này sẽ mất | Không sao lưu dữ liệu; không giải quyết hostPath/local PV |
| `--force` | Cho phép drain khi có một số Pod không do controller quản lý | Pod thủ công có thể bị xóa mà không được tạo lại; không đồng nghĩa bỏ qua PDB |
| `--disable-eviction` | Dùng thao tác DELETE thay cho Eviction API | Có thể bỏ qua bảo vệ PDB; rủi ro làm giảm số replica khỏe |
| `--grace-period=<giây>` | Điều chỉnh thời gian grace cho Pod bị xóa, tùy cách gọi | Có thể rút ngắn cơ hội hoàn thành request/flush dữ liệu |
| `--timeout=<duration>` | Giới hạn thời gian lệnh chờ hoàn thành drain | Hết timeout không tự rollback những Pod đã bị evict |
| `--ignore-daemonsets` + `--delete-emptydir-data` | Cho phép bỏ qua DaemonSet và chấp nhận mất `emptyDir` ở Pod sẽ bị xóa | **Không khiến DaemonSet/static Pod bị xóa**, không bảo toàn bất kỳ dữ liệu tạm nào |

**Không tự động thêm mọi cờ vào lệnh drain.** Nếu lệnh dừng do `emptyDir`, đó là tín hiệu cần xác nhận dữ liệu có thể mất; không phải lỗi cần “sửa” bằng một flag mà chưa kiểm tra workload.

### 7.1. Drain thất bại có thể để lại trạng thái trung gian

Khi `kubectl drain` trả lỗi hoặc hết `--timeout`:

- Node có thể đã được cordon và vẫn `SchedulingDisabled`.
- Một số Pod có thể đã bị evict thành công, các Pod khác vẫn ở trên node.
- Controller có thể đang tạo Pod thay thế trên node khác.
- PDB hoặc quota/scheduling có thể đang ngăn phần còn lại.
- DaemonSet và mirror/static Pod vẫn còn theo thiết kế.

Vì vậy **đừng giả định drain là một transaction có rollback**. Cần quan sát trạng thái hiện tại, quyết định tiếp tục hoặc hủy bảo trì; khi hủy, chỉ `uncordon` sau khi đánh giá node sẵn sàng và các Pod/SLI đã phục hồi.

### 7.2. PDB không phải bản sao lưu dữ liệu

PDB bảo vệ số lượng Pod healthy đối với eviction có chủ đích qua Eviction API. Nó không biết nội dung `emptyDir` có quan trọng hay không, không bảo đảm Pod thay thế schedule được và không cứu dữ liệu khi node hỏng.

Nếu chỉ một replica đang chạy và PDB `minAvailable: 1`, drain có thể bị chặn. Nếu không có PDB hoặc PDB cho phép eviction, dữ liệu tạm vẫn có thể mất. Cần kiểm tra cả **khả dụng** lẫn **độ bền dữ liệu**.

## 8. Runbook bảo trì node an toàn

### Giai đoạn 1 — Xác nhận phạm vi và điều kiện ban đầu

Trước thay đổi:

1. Xác nhận node thuộc worker hay control plane; có static Pod hoặc etcd member không.
2. Ghi danh sách tất cả Pod trên node, loại controller, số replica, namespace và vai trò.
3. Xác định DaemonSet hệ thống cần còn hoạt động tới khi kết thúc các bước di chuyển workload.
4. Liệt kê các Pod có `emptyDir`, `hostPath` hoặc local PV; hỏi owner khả năng mất dữ liệu và checkpoint.
5. Kiểm tra PDB, số Pod Ready, topology spread, quota, taint, affinity và capacity trên node khác.
6. Kiểm tra hệ thống quan sát: SLI HTTP/gRPC, logs, metrics, queue lag và giám sát storage.
7. Xác định ai có quyền duyệt rủi ro mất dữ liệu và điều kiện phải dừng bảo trì.

Một nhóm lệnh chỉ đọc:

~~~bash
kubectl get node <TEN_NODE> -o wide
kubectl describe node <TEN_NODE>
kubectl get pods -A --field-selector spec.nodeName=<TEN_NODE> -o wide
kubectl get pdb -A
kubectl get daemonsets -A -o wide
kubectl get events -A --sort-by=.lastTimestamp
~~~

Nếu là control-plane node, bổ sung kiểm tra quorum/control-plane availability theo tài liệu distribution; **không** áp dụng nguyên vẹn runbook worker node vào cụm một control-plane instance.

### Giai đoạn 2 — Chuẩn bị dữ liệu và ứng dụng

Đối với mỗi Pod có `emptyDir`:

- Kiểm tra file nào chỉ là cache; file nào là checkpoint, upload tạm, session hoặc kết quả chưa đồng bộ.
- Nếu dữ liệu cần giữ, hoàn tất job, drain request, flush buffer hoặc sao lưu sang storage bền vững trước khi Pod bị evict.
- Xác nhận bản sao/backup có thể phục hồi được; tránh coi lệnh copy chưa kiểm chứng là phương án dự phòng.
- Với ứng dụng nhạy cảm shutdown, kiểm tra `terminationGracePeriodSeconds`, xử lý `SIGTERM`, preStop và readiness.
- Dự phòng thời gian cold start/cache warm-up trên node khác.
- Với local PV hoặc storage stateful, thực hiện quy trình migration/fencing của storage chứ không dựa vào `--delete-emptydir-data`.

Đối với DaemonSet, kiểm tra collector buffer, CNI/CSI dependencies và cách nó khởi động lại sau reboot; nếu là monitoring agent, hiểu khoảng gián đoạn dữ liệu giám sát.

### Giai đoạn 3 — Cordon rồi drain có kiểm soát

`kubectl drain` tự đánh dấu node unschedulable, nhưng tách `cordon` trước có thể giúp quan sát rõ trạng thái bảo trì:

~~~bash
kubectl cordon <TEN_NODE>
kubectl get node <TEN_NODE>
kubectl drain <TEN_NODE> --ignore-daemonsets --timeout=15m
~~~

Câu lệnh cuối **có thể cố ý dừng** nếu có Pod mang `emptyDir`. Khi đó xác định Pod liên quan và loại dữ liệu trước khi quyết định bổ sung `--delete-emptydir-data`.

Chỉ sau khi đã xác nhận mọi `emptyDir` của các Pod sẽ bị evict có thể bị mất:

~~~bash
kubectl drain <TEN_NODE> --ignore-daemonsets --delete-emptydir-data --timeout=15m
~~~

Cần kiểm tra thêm các Pod không có controller. **Không** thêm `--force` khi chưa xác định ai sẽ tạo lại Pod đó và liệu nó có giữ dữ liệu/traffic quan trọng không.

### Giai đoạn 4 — Quan sát trong quá trình di chuyển workload

~~~bash
kubectl get pods -A --field-selector spec.nodeName=<TEN_NODE> -o wide
kubectl get nodes -o wide
kubectl get pdb -A
kubectl get events -A --sort-by=.lastTimestamp
~~~

Đồng thời quan sát Pod thay thế trên các node khác:

- Có được scheduler đặt trên node thích hợp và đủ tài nguyên không?
- Readiness có đạt đúng điều kiện phục vụ?
- PVC có được gắn vào node mới mà không vi phạm access mode/topology không?
- Service có endpoint khỏe, request error rate và latency có nằm trong ngưỡng không?
- App đã hoàn tất in-flight requests và ghi checkpoint hay chưa?

Nếu drain hoàn tất, vẫn có thể còn DaemonSet/static Pod. **Đừng khẳng định node đã trống** chỉ dựa vào dòng `node drained`; kiểm tra các loại Pod còn lại và xác nhận đó là trạng thái được dự kiến.

### Giai đoạn 5 — Bảo trì thực tế

Tùy nền tảng, bảo trì có thể gồm cập nhật OS/kernel, thay disk, thay node hoặc reboot. Thao tác này cần runbook riêng cho cloud/on-prem, quyền truy cập máy và chế độ HA của cluster.

Nếu node có static control-plane Pod, phải áp dụng trình tự của control plane và bảo đảm quorum; nếu có local PV, quyết định liệu node có quay lại hay cần di chuyển dữ liệu. Không coi node mất kết nối tạm thời là đã an toàn cho việc gắn cùng volume stateful ở nơi khác.

### Giai đoạn 6 — Đưa node vào hoạt động lại

Sau khi node đã khởi động và đạt điều kiện sức khỏe cần thiết:

~~~bash
kubectl get node <TEN_NODE> -o wide
kubectl describe node <TEN_NODE>
kubectl get pods -A --field-selector spec.nodeName=<TEN_NODE> -o wide
kubectl get daemonsets -A -o wide
~~~

Xác minh DaemonSet của CNI/CSI/log/metrics trên node Ready, network/volume đã hoạt động và static Pod cần thiết đã phục vụ trở lại. Chỉ khi node thực sự đủ điều kiện nhận workload:

~~~bash
kubectl uncordon <TEN_NODE>
kubectl get nodes -o wide
~~~

Sau đó tiếp tục theo dõi SLI, độ trễ, error rate, replica Ready, dữ liệu ứng dụng và mức tiêu thụ disk/memory. Nếu node bị thay thế chứ không quay lại, cần quy trình decommission để xử lý Pod, PV, node object và dữ liệu local phù hợp.

## 9. Chẩn đoán các tình huống drain thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý có căn cứ |
|---|---|---|
| Drain báo không thể xóa DaemonSet Pod | Không có `--ignore-daemonsets` | Xác nhận DaemonSet là agent dự kiến, sau đó bỏ qua; không tự xóa agent |
| Drain từ chối vì Pod dùng local storage | Pod sử dụng `emptyDir` và chưa chấp nhận mất dữ liệu | Xác định nội dung volume; checkpoint/flush; chỉ dùng `--delete-emptydir-data` khi an toàn |
| Drain từ chối vì Pod không controller | Pod tạo thủ công hoặc controller không được nhận diện | Xác minh owner và kế hoạch tái tạo; tránh `--force` nếu chưa có kế hoạch |
| Drain chờ PDB | Số Pod healthy chưa đủ để eviction tiếp | Sửa Pod unhealthy/capacity; xem `disruptionsAllowed`; không bỏ PDB tùy tiện |
| Drain thành công nhưng vẫn còn Pod trên node | DaemonSet hoặc static/mirror Pod bị bỏ qua theo thiết kế | Xác nhận loại Pod; chuẩn bị shutdown node theo runbook riêng |
| Pod mới Pending sau drain | Taint, affinity, quota, thiếu tài nguyên hoặc volume node affinity | Đọc `kubectl describe pod` và FailedScheduling Events |
| Application không còn file sau khi Pod thay thế | Dữ liệu lưu trong `emptyDir` hoặc container writable layer | Khôi phục từ nguồn bền vững, bổ sung checkpoint hoặc thiết kế stateless |
| Pod có PVC local không chạy ở node khác | Local PV bị ràng buộc với node cũ | Dùng kế hoạch storage migration/restore; không “sửa” bằng cờ emptyDir |
| Static Pod điều khiển control plane mất sau sửa manifest | Kubelet đọc cấu hình tĩnh thay đổi hoặc bị xóa | Khôi phục manifest theo quy trình control-plane, kiểm tra quorum |
| Node Ready nhưng ứng dụng mất kết nối | CNI/CSI DaemonSet chưa Ready hoặc backend chưa ổn định | Kiểm tra agent trên node, Event, EndpointSlice, network/storage |
| Drain timeout rồi node vẫn SchedulingDisabled | Drain đã cordon và chỉ hoàn tất một phần | Đánh giá trạng thái, tiếp tục hoặc hủy bảo trì có kiểm chứng; uncordon khi phù hợp |
| Sau reboot log có khoảng trống | Log agent còn buffer chưa flush hoặc dùng storage tạm | Đối chiếu chính sách durability, buffer và telemetry backend |

### 9.1. Phân biệt sự cố node với lỗi khởi động Pod thay thế

Nếu Pod mới báo `CreateContainerConfigError`, `ImagePullBackOff`, `FailedMount`, `CrashLoopBackOff` hoặc `FailedScheduling`, phải xử lý nguyên nhân cụ thể của trạng thái đó; không tiếp tục drain node khác khi workload vẫn chưa hồi phục. PDB chỉ có thể bảo vệ khỏi một số eviction, không sửa cấu hình Deployment, registry, network hay storage.

### 9.2. Một DaemonSet Pod sử dụng emptyDir có bị xóa vì --delete-emptydir-data?

**Không, nếu DaemonSet Pod đang được `drain --ignore-daemonsets` bỏ qua.** Cờ `--delete-emptydir-data` chỉ cho phép xử lý các Pod được chọn để xóa/evict có `emptyDir`; nó không thay đổi việc DaemonSet Pod bị bỏ qua.

Tuy nhiên khi node **thực sự reboot hoặc bị thay thế**, Pod DaemonSet và các buffer tạm của nó vẫn có thể bị gián đoạn hoặc mất. Cần hai bước đánh giá độc lập: hành vi của lệnh drain và hậu quả của bảo trì node.

## 10. Ví dụ phân tích node chứa nhiều workload

Giả sử node `worker-03` có bảng sau:

| Pod | Nguồn quản lý | Volume | Tác động của drain |
|---|---|---|---|
| `orders/checkout-api-xxx` | ReplicaSet thuộc Deployment | `emptyDir` chứa cache dựng lại được | Có thể evict khi chấp nhận mất cache; Pod mới cần warm-up |
| `jobs/video-encoder-yyy` | Job | `emptyDir` chứa file transcode 80% | Không evict an toàn cho đến khi checkpoint hoặc chấp nhận chạy lại |
| `kube-system/cni-agent-zzz` | DaemonSet | `hostPath` và thư mục runtime local | Bị bỏ qua bởi drain; chỉ dừng khi node dừng |
| `observability/log-agent-aaa` | DaemonSet | `emptyDir` buffer log | Bị bỏ qua bởi drain; cần flush/đảm bảo RPO trước reboot |
| `databases/orders-db-0` | StatefulSet | Local PV ràng buộc node | Pod có thể không phục hồi được ở node khác; cần kế hoạch storage |
| `kube-system/kube-apiserver-node` | Static Pod (nếu node control plane) | Manifest và chứng chỉ local | Không thể evict qua API; cần bảo trì control plane riêng |

Cùng có “local data”, nhưng quyết định khác nhau. Cache có thể mất nếu hệ thống chịu được cold start; file transcode chưa checkpoint cần được xử lý; log buffer cần xác nhận exporter; local PV cần storage migration. **Một lựa chọn `--delete-emptydir-data` không thể thay mọi đánh giá trên**.

### 10.1. Trình tự đề xuất trong ví dụ

1. Đọc trạng thái PDB/replica và xác minh capacity node khác; không bắt đầu bằng shutdown.
2. Chờ hoặc checkpoint job transcode; kiểm tra retry có idempotent không.
3. Xác định cache checkout chỉ có ảnh hưởng hiệu năng, cho phép mất nếu SLO chấp nhận.
4. Bảo đảm log agent gửi hết phần dữ liệu còn lưu trong buffer theo cơ chế pipeline.
5. Tách bài toán local PV ra khỏi drain thường; khôi phục/migrate theo quy trình storage.
6. Nếu có static Pod control-plane, xác minh quorum và HA; thực hiện theo runbook control-plane.
7. Drain ứng dụng có thể evict, kiểm tra endpoint và SLI, sau đó mới reboot.
8. Sau reboot, kiểm tra CNI/CSI/metrics/log DaemonSet và các static Pod trước uncordon.

## 11. Bài thực hành an toàn: quan sát vòng đời emptyDir

**Mục đích:** chứng minh rằng `emptyDir` tồn tại trong đời Pod, nhưng không được mang sang Pod mới của cùng Deployment. Bài lab không drain node và không chỉnh sửa DaemonSet/static Pod hệ thống.

**Điều kiện:** có quyền tạo namespace/Deployment trong cluster thực hành; registry cho phép image `busybox:1.36` hoặc một image BusyBox tương đương đã phê duyệt.

### Bước 1 — Tạo manifest riêng

Lưu vào file `lab-emptydir.yaml` trên máy thực hành:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: lab-node-maintenance
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: scratch-demo
  namespace: lab-node-maintenance
spec:
  replicas: 1
  selector:
    matchLabels:
      app: scratch-demo
  template:
    metadata:
      labels:
        app: scratch-demo
    spec:
      containers:
        - name: worker
          image: busybox:1.36
          command: ["sh", "-c", "while true; do sleep 60; done"]
          volumeMounts:
            - name: scratch
              mountPath: /scratch
      volumes:
        - name: scratch
          emptyDir: {}
~~~

Triển khai và chờ Pod sẵn sàng:

~~~bash
kubectl apply -f lab-emptydir.yaml
kubectl -n lab-node-maintenance rollout status deployment/scratch-demo --timeout=120s
kubectl -n lab-node-maintenance get pods -l app=scratch-demo -o wide
~~~

### Bước 2 — Ghi dữ liệu vào emptyDir

Lấy tên Pod vừa tạo và thay vào placeholder `<POD_CU>`:

~~~bash
kubectl -n lab-node-maintenance exec <POD_CU> -- touch /scratch/temporary-marker
kubectl -n lab-node-maintenance exec <POD_CU> -- ls -l /scratch/temporary-marker
kubectl -n lab-node-maintenance get pod <POD_CU> -o jsonpath='{.metadata.uid}{"\n"}'
~~~

Ghi lại Pod UID và xác nhận file marker đã tồn tại. Đây là dữ liệu mẫu vô hại của bài lab.

### Bước 3 — Thay Pod, không thay Deployment

Chỉ xóa Pod thuộc namespace lab:

~~~bash
kubectl -n lab-node-maintenance delete pod <POD_CU>
kubectl -n lab-node-maintenance get pods -l app=scratch-demo -w
~~~

Nhấn Ctrl+C để thoát theo dõi. Deployment sẽ tạo Pod mới để duy trì `replicas: 1`. Sau khi Pod mới Ready, lấy tên mới `<POD_MOI>`:

~~~bash
kubectl -n lab-node-maintenance get pods -l app=scratch-demo -o wide
kubectl -n lab-node-maintenance get pod <POD_MOI> -o jsonpath='{.metadata.uid}{"\n"}'
kubectl -n lab-node-maintenance exec <POD_MOI> -- ls -la /scratch
~~~

Kỳ vọng: Pod UID mới khác UID cũ; `/scratch/temporary-marker` không còn, vì `emptyDir` là volume của vòng đời Pod cũ. Nếu Pod mới chưa Ready hoặc image pull lỗi, đọc Events trước khi kết luận kết quả lab.

**Điểm cần hiểu:** `kubectl delete pod` trong bài lab mô phỏng một cách tạo Pod thay thế; đây **không phải** phép thử của Eviction API hoặc PDB. Kết luận chỉ giới hạn ở vòng đời `emptyDir` khi Pod được thay thế.

### Bước 4 — Quan sát DaemonSet theo cách chỉ đọc

Không xóa Pod hệ thống; chỉ quan sát:

~~~bash
kubectl get daemonsets -A -o wide
kubectl -n kube-system get pods -o wide
~~~

Chọn một DaemonSet hiện có mà tài khoản được phép xem:

~~~bash
kubectl -n <NAMESPACE> describe daemonset <TEN_DAEMONSET>
kubectl -n <NAMESPACE> get pod <TEN_POD_DAEMONSET> -o yaml
~~~

Xác định `ownerReferences.kind: DaemonSet`, `spec.nodeName`, và volume mà agent dùng. Trả lời: vì sao Pod đó sẽ không được chuyển sang node khác khi dùng `--ignore-daemonsets`?

### Bước 5 — Quan sát static Pod nếu cluster có

Nếu cluster có mirror Pod của static Pod và bạn có quyền đọc:

~~~bash
kubectl -n kube-system get pods -o wide
kubectl -n kube-system get pod <TEN_POD_NGHI_LA_STATIC> -o yaml
~~~

Tìm annotation `kubernetes.io/config.mirror` hoặc metadata liên quan. Việc không thấy static Pod trong một managed cluster **không phải lỗi của bài lab**; nền tảng có thể quản lý control plane ngoài cluster bạn được phép truy cập. Không tìm cách xóa mirror Pod hoặc sửa manifest static Pod để “tạo minh chứng”.

### Bước 6 — Dọn dẹp namespace lab

Chỉ sau khi bảo đảm namespace này được tạo riêng và không chứa tài nguyên khác cần giữ:

~~~bash
kubectl delete namespace lab-node-maintenance
~~~

### Tiêu chí hoàn thành

- Phân biệt được Pod UID cũ/mới và giải thích vì sao `emptyDir` trống trong Pod mới.
- Phân biệt Pod do ReplicaSet quản lý với Pod do DaemonSet quản lý qua `ownerReferences`.
- Giải thích được `--ignore-daemonsets` chỉ bỏ qua, không di chuyển DaemonSet Pod.
- Biết vì sao mirror Pod của static Pod không điều khiển được từ API server.
- Lập được bảng phân loại dữ liệu tạm có thể mất hoặc cần checkpoint trước khi drain.

## 12. Điều cần đo sau khi bảo trì

Công việc kết thúc khi workload và dịch vụ thực sự ổn định, không chỉ khi CLI trả exit code 0.

| Hạng mục | Tín hiệu cần kiểm tra | Vì sao |
|---|---|---|
| Node | `Ready`, condition về memory/disk/network, lịch sử reboot | Node có đủ điều kiện nhận workload không? |
| DaemonSet | Desired/Ready/Available và Pod trên node vừa bảo trì | CNI/CSI/telemetry agent có khôi phục không? |
| Static Pod | Trạng thái mirror Pod, kubelet, control-plane health/quorum | Thành phần trọng yếu trên node có chạy trở lại không? |
| Deployment/StatefulSet | Replica Ready, rollout status, Pending và Events | Pod thay thế có hội tụ về trạng thái mong muốn không? |
| Service networking | EndpointSlice, DNS, khả năng kết nối thực tế | Client đã truy cập được backend chưa? |
| Storage | PVC/PV binding, mount, dữ liệu và ứng dụng dùng volume | Có mất/mất truy cập dữ liệu không? |
| Dữ liệu tạm | Checkpoint, retry, file xuất ra storage bền vững, log buffer | Có dữ liệu nào bị bỏ lại/mất không? |
| Người dùng | Request success, latency, timeout và giao dịch quan trọng | Mức độ khả dụng có trở lại ngưỡng mong muốn không? |

Một số lệnh đọc tổng quát:

~~~bash
kubectl get nodes -o wide
kubectl get daemonsets -A -o wide
kubectl get pods -A -o wide
kubectl get pdb -A
kubectl get events -A --sort-by=.lastTimestamp
~~~

Các lệnh này chỉ cho bức tranh Kubernetes. Đối chiếu thêm metrics/logs/traces, health checks và RPO/RTO của ứng dụng. Nếu log agent bị ngắt trong reboot, một khoảng trống trong telemetry có thể phản ánh chính đường thu thập bị gián đoạn, không phải chắc chắn hệ thống không có sự kiện nào.

## 13. Câu hỏi tự kiểm tra

**Tình huống A — Drain còn DaemonSet:** Sau `kubectl drain node-a --ignore-daemonsets` thành công, Pod CNI vẫn hiện trên `node-a`.

**Giải thích:** đúng theo thiết kế. Drain bỏ qua DaemonSet Pod; khi node dừng, CNI Pod trên node đó cũng dừng. Sau node trở lại, phải xác minh CNI agent khỏe trước khi nhận workload.

**Tình huống B — Drain chặn vì emptyDir:** Pod Job còn file checkpoint trong `emptyDir`, và lệnh drain báo không muốn xóa dữ liệu local.

**Giải thích:** không thêm `--delete-emptydir-data` cho đến khi checkpoint được lưu bền vững, job hoàn tất hoặc owner chấp nhận chạy lại/mất dữ liệu theo RPO.

**Tình huống C — Static Pod còn sau drain:** Mirror Pod `kube-apiserver-node-a` vẫn hiện dù node đã drained.

**Giải thích:** static Pod do kubelet điều khiển, mirror Pod không phải đối tượng Eviction API quản lý. Cần quy trình control-plane; không xóa mirror Pod để dừng thành phần này.

**Tình huống D — Pod mới dùng PVC local Pending:** Sau drain, StatefulSet tạo Pod mới nhưng scheduler báo node affinity conflict với local PV.

**Giải thích:** PV gắn với node cũ; `--delete-emptydir-data` không di chuyển local PV. Cần kế hoạch storage/node hoặc restore dữ liệu đã kiểm chứng.

**Tình huống E — Log buffer mất sau reboot:** DaemonSet log-agent dùng `emptyDir` làm buffer; drain bỏ qua nó nhưng reboot khiến phần log chưa xuất biến mất.

**Giải thích:** bỏ qua DaemonSet khi drain không bảo vệ dữ liệu tạm. Cần flush/remote durable buffer hoặc chấp nhận mất dữ liệu theo thiết kế.

**Tình huống F — Drain hết timeout:** Node đã `SchedulingDisabled`, một số Pod còn chạy và một số đã có Pod thay thế trên node khác.

**Giải thích:** drain thực hiện từng bước và có thể hoàn thành một phần. Kiểm tra trạng thái thực tế; chỉ uncordon nếu hủy bảo trì và node vẫn sẵn sàng.

**Tình huống G — Container restart nhưng marker còn:** Container trong cùng Pod restart và file trên `emptyDir` vẫn tồn tại.

**Giải thích:** `emptyDir` có vòng đời Pod, không phải vòng đời một instance container. Nếu toàn bộ Pod bị xóa và Pod mới xuất hiện, volume cũ không được mang theo.

## 14. Những nguyên tắc cần nhớ

1. **Kiểm kê và phân loại trước drain.** DaemonSet, static Pod, workload có controller và Pod tạo thủ công có hành vi khác nhau.
2. **`--ignore-daemonsets` không xóa DaemonSet.** CNI/CSI/logging agent vẫn cần được quản lý khi node thực sự reboot hoặc rời cluster.
3. **Static Pod thuộc quyền điều khiển của kubelet.** Mirror Pod trên API chỉ phản ánh trạng thái; bảo trì control plane đòi hỏi quy trình riêng và bảo vệ quorum.
4. **`emptyDir` gắn với vòng đời Pod.** Evict hoặc thay Pod có thể làm mất dữ liệu; container restart trong cùng Pod là trường hợp khác.
5. **`--delete-emptydir-data` là chấp nhận mất dữ liệu**, không phải cơ chế di chuyển hay sao lưu. HostPath/local PV lại có giới hạn và runbook riêng.
6. **Drain có thể hoàn thành một phần.** Khi bị PDB, Pod unmanaged, local storage hoặc timeout chặn, cần kiểm tra trạng thái node và các Pod đã thay đổi.
7. **Đưa node trở lại sau khi kiểm chứng.** Kiểm tra DaemonSet, static Pod, network, storage, readiness, dữ liệu và SLI trước/sau uncordon.
8. **Sửa ở nguồn cấu hình và vận hành an toàn.** Không biến thao tác xóa cưỡng bức, bỏ qua PDB hoặc sửa manifest control-plane thành cách chữa nhanh thiếu kiểm chứng.

Quy trình đáng tin cậy là **kiểm kê Pod → xác định controller và vòng đời dữ liệu → chuẩn bị checkpoint/backup và capacity → drain theo đúng ngữ nghĩa từng loại Pod → bảo trì node → xác minh agent, static Pod và ứng dụng → uncordon khi đã an toàn**.
