# Tạo cụm Kubernetes cục bộ và kiểm tra node cùng các thành phần hệ thống

## 1. Mục tiêu bài học

Trong Kubernetes, cụm (*cluster*) là tập hợp các máy chạy workload dưới sự điều phối của **control plane**. Trước khi triển khai ứng dụng, cần xác minh rằng Kubernetes API truy cập được, các node ở trạng thái sẵn sàng, các thành phần hệ thống hoạt động và mạng nội bộ đủ khả năng phục vụ Pod.

Sau bài học, bạn có thể:

- Tạo cụm Kubernetes cục bộ gồm **1 control-plane node và 2 worker node** bằng **kind** (*Kubernetes IN Docker*).
- Phân biệt vai trò của control plane, kubelet, container runtime và các thành phần mạng/DNS.
- Dùng `kubectl` để xác nhận đúng context, trạng thái node, tình trạng control plane và workload trong namespace `kube-system`.
- Triển khai workload nhỏ để kiểm chứng quá trình scheduling, phân giải DNS và kết nối qua Service.
- Đọc triệu chứng lỗi ban đầu, thu thập bằng chứng bằng `describe`, `logs`, `events` và dọn dẹp tài nguyên thử nghiệm.

**Phạm vi:** Hướng dẫn này thiết lập cụm trên máy phát triển phục vụ học tập. Cụm có một control plane nên **không có tính sẵn sàng cao (HA)**, và không đại diện cho quy trình bảo mật, sao lưu, nâng cấp của production.

## 2. Cụm Kubernetes cục bộ hoạt động như thế nào?

Với **kind**, mỗi node Kubernetes chạy trong một **container trên máy chủ có Docker**. Bên trong node container có `kubelet` và container runtime (thông thường là `containerd`); các Pod ứng dụng lại được runtime của node quản lý. Vì vậy, Docker trên máy cá nhân tạo môi trường chứa các node, còn Kubernetes điều phối Pod **bên trong cụm**.

```mermaid
flowchart TB
    user["Máy phát triển: kubectl, kind, Docker"] -->|"kubectl gọi HTTPS API"| api["kube-apiserver<br/>control-plane node"]
    api <-->|"Đọc/ghi trạng thái"| etcd["etcd"]
    sched["kube-scheduler"] -->|"Quan sát và gán Pod vào node qua API"| api
    ctrl["kube-controller-manager"] -->|"Đối chiếu trạng thái mong muốn"| api
    cpK["kubelet trên control-plane node"] -->|"Báo trạng thái, nhận PodSpec"| api
    w1["kubelet trên worker 1"] -->|"Báo trạng thái, nhận PodSpec"| api
    w2["kubelet trên worker 2"] -->|"Báo trạng thái, nhận PodSpec"| api
    cpK --> sys["Pod hệ thống"]
    w1 --> p1["Pod ứng dụng"]
    w2 --> p2["Pod ứng dụng"]
```

| Thành phần | Chức năng cần hiểu | Dấu hiệu có thể kiểm tra |
| --- | --- | --- |
| `kube-apiserver` | Điểm tiếp nhận lệnh và yêu cầu Kubernetes API | `kubectl cluster-info`, endpoint `/readyz` |
| `etcd` | Lưu trạng thái cấu hình của cụm | Pod `etcd-...` trên control plane |
| `kube-scheduler` | Chọn node phù hợp cho Pod chưa được gán node | Pod `kube-scheduler-...`, trường `NODE` của Pod |
| `kube-controller-manager` | Duy trì trạng thái thực tế tiến về trạng thái mong muốn | Pod `kube-controller-manager-...` |
| `kubelet` | Agent trên **mỗi node**, quản lý Pod qua container runtime và báo tình trạng node | `kubectl describe node`; không mặc định có Pod riêng mang tên `kubelet` |
| `kube-proxy` | Thực thi cơ chế Service networking trong cấu hình kind mặc định | DaemonSet/Pod `kube-proxy` trong `kube-system` |
| CNI, ví dụ `kindnet` | Thiết lập kết nối mạng cho Pod | DaemonSet/Pod `kindnet` trong cụm kind mặc định |
| `CoreDNS` | Phân giải tên DNS cho Service và Pod | Deployment/Pod `coredns`, truy vấn `nslookup` |

**Nguyên tắc trạng thái mong muốn:** Khi tạo Deployment có một replica, Kubernetes ghi nhận yêu cầu đó qua API. Controller tạo/duy trì Pod tương ứng, scheduler chọn node và kubelet trên node đó làm cho Pod chạy. Quan sát bằng `kubectl` giúp xác minh từng mắt xích của quá trình điều phối.

> Không suy luận rằng Docker host, container node và Pod là cùng một lớp. Lệnh `docker ps` trên máy phát triển cho thấy **các node kind**; lệnh `kubectl get pods` cho thấy **Pod Kubernetes**.

## 3. Chuẩn bị môi trường

Hướng dẫn sử dụng **Docker + kind + kubectl**. Cài đặt các công cụ theo hệ điều hành từ trang chính thức trước khi chạy. Ví dụ lệnh được viết để dùng được trong Bash và PowerShell, trừ thao tác tạo tệp cấu hình ở bước kế tiếp.

- **Docker Engine** đang chạy; trên Windows có thể dùng Docker Desktop với backend WSL 2 và chế độ Linux containers.
- **kind** để tạo, liệt kê và xóa cụm cục bộ.
- **kubectl** tương thích với phiên bản Kubernetes của cụm (nên chênh lệch tối đa một minor version so với API server).
- Kết nối Internet để tải node image và container image trong lần chạy đầu.
- Tài nguyên khuyến nghị cho ví dụ ba node: khoảng **4 CPU logic, 6–8 GiB RAM khả dụng** và đủ dung lượng đĩa cho image. Nhu cầu thực tế thay đổi theo hệ điều hành và image.

Xác nhận công cụ:

```bash
docker version
docker info --format '{{.OSType}}'
kind version
kubectl version --client
```

Kết quả `docker info` phải cho biết kiểu hệ điều hành container phù hợp, thông thường là `linux`; `docker version` cần truy cập được server. Nếu Docker chưa khởi động hoặc đang ở chế độ Windows containers, hãy sửa lỗi đó trước khi tạo cluster.

**Bảo vệ context hiện có:** Nếu máy bạn đã truy cập cụm khác, ghi nhớ context đang sử dụng trước khi làm bài:

```bash
kubectl config current-context
kubectl config get-contexts
```

Lệnh đầu có thể báo chưa có current context trên máy mới cài, và điều đó chưa phải lỗi. Khi kết thúc bài, bạn có thể chuyển lại context ban đầu.

## 4. Tạo cụm gồm ba node với kind

### 4.1. Viết cấu hình cụm

Trong một thư mục thực hành trên máy, tạo tệp `kind-config.yaml` có nội dung chính xác:

```yaml
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
nodes:
  - role: control-plane
  - role: worker
  - role: worker
```

Cấu hình khai báo **một control plane** để quản lý trạng thái và **hai worker** để thực thi workload. kind tự lo các thành phần nền tảng mặc định cần thiết cho bài tập. Không cần cài kubeadm, etcd hoặc CNI riêng trên máy phát triển.

### 4.2. Khởi tạo cluster

Chạy ở thư mục chứa `kind-config.yaml`:

```bash
kind create cluster --name lab-k8s --config kind-config.yaml --wait 5m
```

- `--name lab-k8s`: đặt tên cụm để không nhầm với cụm khác.
- `--config`: áp dụng cấu hình số lượng/vai trò node.
- `--wait 5m`: yêu cầu kind chờ control plane đạt trạng thái sẵn sàng, tối đa năm phút. Việc trả về thành công **chưa thay thế** các kiểm tra end-to-end bên dưới.

kind thường tạo context Kubernetes có tên **`kind-lab-k8s`** trong kubeconfig. Xác minh và chủ động chọn context trước mọi lệnh tiếp theo:

```bash
kind get clusters
kubectl config get-contexts
kubectl config use-context kind-lab-k8s
kubectl config current-context
kubectl cluster-info --context kind-lab-k8s
```

Kỳ vọng `kind get clusters` liệt kê `lab-k8s`, `current-context` là `kind-lab-k8s` và `cluster-info` hiển thị Kubernetes control plane cùng địa chỉ API (thường là địa chỉ localhost với cổng được ánh xạ từ Docker). Không cố định cổng API vì kind có thể chọn cổng khác mỗi lần tạo cụm.

### 4.3. Kiểm tra các node

```bash
kubectl get nodes -o wide
kubectl wait --for=condition=Ready nodes --all --timeout=180s
```

Ví dụ **minh họa** (phiên bản, IP, tuổi và thứ tự có thể khác):

```text
NAME                    STATUS   ROLES           AGE   VERSION
lab-k8s-control-plane   Ready    control-plane   ...   v1.x.y
lab-k8s-worker          Ready    <none>          ...   v1.x.y
lab-k8s-worker2         Ready    <none>          ...   v1.x.y
```

Tiêu chí đạt: **đủ ba node**, đều có `STATUS=Ready`. Cột `ROLES=<none>` của worker có thể là **bình thường** vì đây chỉ là nhãn hiển thị, không phải dấu hiệu node lỗi. Vai trò worker không bắt buộc có nhãn riêng; hãy dùng trạng thái, taint và Pod được đặt lên node để phân tích scheduling.

Khảo sát một node, thay tên theo kết quả thực tế nếu cần:

```bash
kubectl describe node lab-k8s-worker
```

Tập trung đọc các mục:

| Mục từ `describe node` | Cách diễn giải |
| --- | --- |
| `Conditions` | `Ready=True` là dấu hiệu node phục vụ workload; xem thêm `MemoryPressure`, `DiskPressure`, `PIDPressure`, `NetworkUnavailable` nếu hiện diện |
| `Capacity` / `Allocatable` | Tài nguyên tổng và phần tài nguyên có thể dùng cho Pod |
| `Taints` | Ràng buộc ảnh hưởng khả năng scheduler đặt Pod |
| `Non-terminated Pods` | Danh sách Pod hiện có trên node |
| `Events` | Các sự kiện liên quan đến vòng đời node, nếu còn trong thời hạn lưu sự kiện |

**Lưu ý:** `Ready=True` là điều kiện cần, chưa chứng minh ứng dụng có thể pull image, phân giải DNS hoặc truy cập Service. Vì vậy phải kiểm tra tiếp hệ thống và chạy smoke test.

## 5. Kiểm tra control plane và các thành phần hệ thống

### 5.1. API server và trạng thái sẵn sàng

```bash
kubectl cluster-info
kubectl get --raw='/readyz'
kubectl get --raw='/readyz?verbose'
```

Kỳ vọng `/readyz` trả `ok`; biến thể verbose liệt kê các bước kiểm tra readiness của API server. Endpoint này nói về **API server**, không phải phép kiểm tra toàn bộ node, DNS hoặc ứng dụng. Nếu API không truy cập được, kiểm tra context, trạng thái Docker và cụm kind trước.

### 5.2. Quan sát namespace kube-system

```bash
kubectl get pods -n kube-system -o wide
kubectl get deployments,daemonsets,services -n kube-system
kubectl rollout status deployment/coredns -n kube-system --timeout=180s
kubectl get pods -A -o wide
```

Thông thường ở cụm kind mặc định bạn sẽ thấy:

- Các **static Pod** của control plane: `kube-apiserver`, `etcd`, `kube-controller-manager`, `kube-scheduler` trên control-plane node. Những Pod này do kubelet quản lý từ manifest tĩnh và được biểu diễn trong API bằng *mirror Pod*.
- Deployment `coredns`: cung cấp DNS nội bộ cụm; cần đủ replica sẵn sàng.
- DaemonSet `kube-proxy`: chạy agent mạng Service trên các node theo cấu hình mặc định.
- DaemonSet CNI `kindnet` trong các cụm kind dùng cấu hình mạng mặc định; số Pod thường theo số node thích hợp.

Tập trung vào `READY`, `STATUS`, `RESTARTS`, `NODE` và thời gian tồn tại của Pod. Sau khi khởi tạo, một số Pod có thể tạm thời `ContainerCreating`; chờ một khoảng ngắn và kiểm tra lại. Pod thuộc Job đã hoàn thành có thể hiển thị `Completed` mà không phải lỗi.

**Không áp đặt danh sách Pod cố định cho mọi phiên bản kind:** cấu hình Kubernetes, bản kind và tùy chọn mạng có thể làm thành phần triển khai khác nhau. Mục tiêu là biết **vai trò**, xác minh thành phần thực sự được bật và giải thích được sự khác biệt.

### 5.3. Kiểm tra sự kiện và StorageClass

```bash
kubectl get events -A --sort-by=.metadata.creationTimestamp
kubectl get storageclass
```

Sự kiện giúp truy vết `FailedScheduling`, `FailedMount`, lỗi tải image và lỗi khởi động container. Sự kiện có thời hạn lưu hữu hạn nên không thay thế log hoặc hệ thống quan sát dài hạn.

`StorageClass` cho biết cụm có lớp cấp phát volume động hay không. Một số bản/phân phối kind cài lớp lưu trữ mặc định để thử nghiệm, nhưng **không nên mặc định rằng mọi cụm Kubernetes đều có**. Bài này chưa tạo PVC, vì trọng tâm là sẵn sàng của node và mạng.

Lệnh `kubectl top nodes` yêu cầu **Metrics Server** hoặc API metrics tương đương; kind không mặc nhiên cung cấp Metrics Server. Nếu `top` báo không có Metrics API thì không thể kết luận cluster bị hỏng.

## 6. Kiểm thử end-to-end: scheduling, DNS và Service

Để chứng minh cụm dùng được, tạo namespace riêng rồi chạy một Deployment nginx, một Service nội bộ và một Pod kiểm thử DNS/HTTP.

### 6.1. Tạo workload thử nghiệm

Trước hết xác minh lại context đang trỏ đúng cụm cục bộ:

```bash
kubectl config current-context
```

Kết quả phải là `kind-lab-k8s`. Sau đó chạy:

```bash
kubectl create namespace cluster-lab
kubectl -n cluster-lab create deployment web --image=nginx:stable-alpine
kubectl -n cluster-lab rollout status deployment/web --timeout=180s
kubectl -n cluster-lab expose deployment web --name=web --port=80 --target-port=80
kubectl -n cluster-lab get deployment,pods,services -o wide
kubectl -n cluster-lab get endpointslices -l kubernetes.io/service-name=web
```

Các kết quả cần thấy:

1. Deployment `web` có đủ replica sẵn sàng; Pod tương ứng có `STATUS=Running`.
2. Pod được gán một node trong cột `NODE`, chứng tỏ scheduler và kubelet đã xử lý workload.
3. Service `web` có loại `ClusterIP` và cổng TCP 80; EndpointSlice có endpoint cho Pod `web` sẵn sàng. IP của Pod và ClusterIP có thể thay đổi sau mỗi lần tạo.

Deployment là ví dụ trực quan cho trạng thái mong muốn: nếu container chưa khởi động, Deployment có thể đã tồn tại nhưng `AVAILABLE` vẫn bằng 0. Không xem lệnh `create` thành công là dấu hiệu ứng dụng đã sẵn sàng.

### 6.2. Kiểm tra DNS và truy cập Service từ bên trong cụm

Tạo một Pod BusyBox tồn tại đủ lâu để chạy lệnh qua `kubectl exec`:

```bash
kubectl -n cluster-lab run toolbox --image=busybox:1.36 --restart=Never -- sleep 3600
kubectl -n cluster-lab wait --for=condition=Ready pod/toolbox --timeout=180s
kubectl -n cluster-lab exec toolbox -- nslookup kubernetes.default.svc.cluster.local
kubectl -n cluster-lab exec toolbox -- nslookup web.cluster-lab.svc.cluster.local
kubectl -n cluster-lab exec toolbox -- wget -qO- http://web:80
```

Diễn giải:

- `kubernetes.default.svc.cluster.local` phân giải thành ClusterIP của Service `kubernetes` tích hợp trong namespace `default`: bằng chứng DNS cụm hoạt động.
- `web.cluster-lab.svc.cluster.local` phân giải được: CoreDNS nhận biết tên Service trong namespace `cluster-lab`.
- `wget` trả về HTML trang mặc định của nginx: ít nhất một luồng lưu lượng từ Pod kiểm thử qua Service đã tới Pod backend.

Tên rút gọn `web` hoạt động vì Pod `toolbox` và Service `web` cùng namespace. Tên đầy đủ giúp tránh nhầm namespace. Bài kiểm thử này xác nhận đường đi Service/DNS cơ bản; nó **không tự động chứng minh** lưu lượng đã đi qua hai worker khác nhau. Muốn đánh giá mạng liên node, phải quan sát `NODE` của hai Pod và chủ động bố trí chúng trên hai node khác nhau.

Khi đã hoàn tất:

```bash
kubectl -n cluster-lab get pods -o wide
kubectl delete namespace cluster-lab
```

Xóa namespace sẽ xóa Deployment, Service và Pod thử nghiệm trong đó. Chỉ thực hiện khi context vẫn là `kind-lab-k8s`.

## 7. Xử lý sự cố theo bằng chứng

Bắt đầu từ **phạm vi hẹp nhất đang lỗi**: công cụ/Docker → context/API → node → Pod hệ thống → Pod ứng dụng → DNS/Service. Các lệnh chẩn đoán thường dùng:

```bash
kind get clusters
kubectl config current-context
kubectl get nodes -o wide
kubectl get pods -A -o wide
kubectl get events -A --sort-by=.metadata.creationTimestamp
kubectl describe node lab-k8s-worker
```

Khi biết tên Pod cụ thể, dùng `kubectl describe pod <ten-pod> -n <namespace>`, `kubectl logs <ten-pod> -n <namespace>` và `kubectl logs <ten-pod> -n <namespace> --previous` (nếu có container từng chạy rồi khởi động lại). Trong PowerShell/Bash, **thay** các chuỗi đặt trong dấu `<...>` bằng tên thực tế trước khi chạy.

| Triệu chứng | Kiểm tra trước | Nguyên nhân thường gặp và hướng xử lý |
| --- | --- | --- |
| `kind create cluster` không kết nối Docker | `docker version`, `docker info` | Docker daemon chưa chạy; Docker Desktop đang dùng Windows containers; cần bật Linux containers |
| Tạo cluster lỗi khi tải image | Output của `kind create cluster`, kết nối registry | Kết nối Internet, DNS, proxy, firewall hoặc disk; kiểm tra khả năng pull image và cấu hình proxy của môi trường |
| `kubectl` báo `connection refused` hoặc timeout | `kubectl config current-context`, `kind get clusters`, `docker ps` | Sai context; cụm đã bị xóa; node container/control plane chưa khởi động |
| Node `NotReady` | `kubectl describe node ...` và `kubectl get pods -n kube-system` | Thiếu CPU/RAM/đĩa, lỗi kubelet hoặc CNI; đọc `Conditions` và `Events` trước khi sửa |
| CoreDNS `Pending` / `CrashLoopBackOff` | `kubectl describe pod`, `kubectl logs -n kube-system deployment/coredns` | Scheduling, mạng, cấu hình hoặc giới hạn tài nguyên; không thể kết luận chỉ từ tên trạng thái |
| Pod thử nghiệm `Pending` | `kubectl -n cluster-lab describe pod ...` | Thiếu tài nguyên, taint/affinity, hoặc scheduler chưa tìm được node; đọc `FailedScheduling` |
| Pod `ImagePullBackOff` | `kubectl describe pod` và Events | Image sai, lỗi registry, giới hạn mạng hoặc xác thực |
| DNS phân giải được nhưng HTTP thất bại | `get pods,svc,endpointslices`; `describe` Pod | Backend chưa Ready, Service không có endpoint sẵn sàng, cổng hoặc selector không khớp, hoặc sự cố mạng |
| `kubectl top nodes` lỗi | `kubectl get apiservices` | Metrics API chưa được cài; không phải bằng chứng trực tiếp node bị `NotReady` |

Nếu các đối tượng API chưa đủ thông tin hoặc cluster chưa khởi động, thu thập log từ kind:

```bash
kind export logs --name lab-k8s ./kind-logs
```

Thư mục `kind-logs` chứa bằng chứng giúp kiểm tra kubelet, control plane và môi trường node. Tránh tự xóa dữ liệu của cluster để “thử lại” khi chưa xác định nguyên nhân; việc tạo lại có thể che mất dấu vết lỗi.

### Ví dụ phân tích: Pod mãi ở Pending

Giả sử `kubectl -n cluster-lab get pods` hiển thị `web-...` ở `Pending`. Thực hiện theo thứ tự:

1. `kubectl -n cluster-lab describe pod <ten-pod>`: xem mục `Events` có `FailedScheduling` hay không.
2. `kubectl get nodes` và `kubectl describe node ...`: đối chiếu `Ready`, `Allocatable`, `Taints`.
3. Nếu `FailedScheduling` báo thiếu CPU/memory, giảm workload hoặc tăng tài nguyên Docker host; nếu báo taint, rà soát toleration và node phù hợp.
4. Nếu Pod đã có `NODE` nhưng container chưa chạy, chuyển sang xem kéo image, mount volume và log của container. Đừng tiếp tục quy mọi lỗi cho scheduler.

Cách này đi từ triệu chứng → bằng chứng → giả thuyết → thay đổi nhỏ có thể kiểm chứng.

## 8. Dọn dẹp và giữ an toàn môi trường

Nếu còn cần học các bài tiếp theo, **giữ cụm** và chỉ xóa namespace `cluster-lab` như bước 6. Nếu không cần cụm nữa, xác nhận tên rồi xóa:

```bash
kind get clusters
kind delete cluster --name lab-k8s
kind get clusters
```

Lệnh xóa cluster phá hủy toàn bộ dữ liệu Kubernetes nằm **trong cụm kind đó**, bao gồm Pod, Service và volume cục bộ gắn với cụm. Không dùng lệnh này cho cluster chứa dữ liệu bạn muốn giữ.

Nếu ban đầu đang dùng context khác, đưa `kubectl` về context cũ bằng:

```bash
kubectl config get-contexts
kubectl config use-context TEN_CONTEXT_TRUOC_DO
```

Thay `TEN_CONTEXT_TRUOC_DO` bằng tên đã ghi ở bước 3. Sau khi xóa kind cluster, context tương ứng thường cũng được kind dọn khỏi kubeconfig.

## 9. Tự đánh giá kết quả

Một cụm đạt mục tiêu thực hành khi bạn **tự giải thích được bằng chứng**, không chỉ sao chép một màn hình lệnh thành công:

| Điều cần chứng minh | Bằng chứng tối thiểu |
| --- | --- |
| Đang thao tác đúng cụm | `kubectl config current-context` là `kind-lab-k8s` |
| Control plane nhận yêu cầu | `kubectl cluster-info` truy cập được và `/readyz` trả `ok` |
| Node có thể nhận workload | Ba node đều `Ready`; `describe node` không cho thấy áp lực/tình huống chặn phù hợp |
| Thành phần nền tảng đang phục vụ | CoreDNS sẵn sàng; các Pod control plane và thành phần mạng được bật hoạt động bình thường |
| Scheduling và kubelet hoạt động | Deployment `web` có replica `Available`, Pod `Running` và được gán node |
| DNS/Service khả dụng | Pod `toolbox` phân giải tên Service và nhận HTML từ `http://web:80` |

**Câu hỏi ôn tập**

1. Vì sao `kubectl get nodes` báo `Ready` chưa đủ chứng minh DNS và Service hoạt động?
2. Tại sao ở cụm kind, bạn có thể thấy ba node bằng `docker ps` nhưng phải dùng `kubectl` để xem Pod chạy trong node?
3. Khi Deployment tồn tại nhưng Pod ở `Pending`, scheduler, kubelet và container runtime có thể đang ở những giai đoạn nào?
4. Vì sao worker có `ROLES=<none>` không đồng nghĩa node không phục vụ workload?
5. Nếu `nslookup web.cluster-lab.svc.cluster.local` thành công nhưng `wget http://web:80` thất bại, bạn kiểm tra đối tượng nào tiếp theo và tại sao?

Kết nối với phần orchestration rộng hơn: cụm vừa tạo là môi trường để tiếp tục học **Deployment/ReplicaSet**, **Service networking**, **storage**, **scheduling**, **RBAC** và **autoscaling**. Các chức năng này đều dựa vào vòng điều khiển trạng thái mong muốn, nhưng có thể đòi hỏi addon hoặc cấu hình khác trước khi thử nghiệm.

### Tài liệu tham khảo

- [kind – Quick Start](https://kind.sigs.k8s.io/docs/user/quick-start/)
- [Kubernetes – Install Tools](https://kubernetes.io/docs/tasks/tools/)
- [Kubernetes – Cluster Architecture](https://kubernetes.io/docs/concepts/architecture/)
- [Kubernetes – API Health Endpoints](https://kubernetes.io/docs/reference/using-api/health-checks/)
- [Kubernetes – Debugging a Cluster](https://kubernetes.io/docs/tasks/debug/debug-cluster/)
