# Static Pod, mirror Pod và quản lý thành phần hệ thống theo cách cài cụm

Khi học Kubernetes, chúng ta thường tạo Pod qua Deployment, DaemonSet hoặc StatefulSet và để API Server cùng các controller duy trì trạng thái mong muốn. Tuy nhiên, ở một số kiểu cài đặt, chính những thành phần cốt lõi như `kube-apiserver`, `kube-scheduler`, `kube-controller-manager` và `etcd` lại phải khởi động **trước khi API Server hoạt động bình thường**. Cơ chế **static Pod** cho phép kubelet trên một node chạy Pod trực tiếp từ manifest cục bộ mà không cần một controller workload trong API Server.

Khi API Server có thể liên lạc, kubelet thường tạo một **mirror Pod** tương ứng để người vận hành *quan sát* static Pod bằng `kubectl`. Mirror Pod không phải nguồn cấu hình điều khiển static Pod. Sự khác biệt này ảnh hưởng trực tiếp đến cách khắc phục lỗi control plane: thay đổi một đối tượng Pod trên API Server thường không sửa được manifest đang được kubelet theo dõi trên node.

Bài học thuộc chương **Vận hành control plane** trong module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Mục tiêu là hiểu cơ chế điều phối, networking và trạng thái mong muốn ở tầng nền tảng, rồi chẩn đoán và vận hành an toàn **đúng theo cách cluster được cài đặt và do ai quản lý**. Một cluster tạo bằng `kubeadm`, một bản phân phối Kubernetes tự quản lý và một dịch vụ Kubernetes managed có thể dùng các mô hình triển khai control plane rất khác nhau.

## 1. Kết quả cần đạt

Sau bài này, bạn có thể:

- Phân biệt static Pod, mirror Pod, Pod do controller quản lý và thành phần hệ thống chạy dưới dạng tiến trình/dịch vụ của hệ điều hành.
- Giải thích kubelet nạp static Pod manifest từ node, vì sao static Pod tiếp tục được quản lý khi API Server tạm thời không truy cập được, và vì sao mirror Pod không phải đối tượng để sửa cấu hình.
- Nhận biết cách triển khai control plane thường gặp ở cluster `kubeadm`, cluster tự quản lý bằng bản phân phối khác và cluster managed.
- Chọn đường chẩn đoán phù hợp: `kubectl` khi API hoạt động; `journalctl`, `crictl`, manifest và log trên node khi API Server không truy cập được.
- Hiểu tác động của thay đổi manifest, chứng chỉ, cấu hình etcd, quyền truy cập và HA lên sự sẵn sàng của Kubernetes.
- Thiết kế runbook thay đổi có kiểm soát, sao lưu/khôi phục và kiểm chứng các thành phần control plane sau bảo trì.

## 2. Control plane là gì và vì sao cách cài đặt quyết định cách vận hành?

Các thành phần chính:

| Thành phần | Vai trò | Khi có lỗi, dấu hiệu thường thấy |
| --- | --- | --- |
| `kube-apiserver` | Cửa vào Kubernetes API; xác thực, phân quyền, admission và thao tác với dữ liệu trạng thái cluster. | `kubectl` mất kết nối/timeout, request API thất bại, các controller không đồng bộ được. |
| `etcd` | Kho key-value lưu dữ liệu trạng thái của control plane. | API không đọc/ghi được trạng thái hoặc báo lỗi storage/quorum; cần xác định topology etcd. |
| `kube-controller-manager` | Chạy nhiều vòng lặp điều khiển để đưa trạng thái thực tế về trạng thái mong muốn. | Node/Pod/ReplicaSet hoặc các tài nguyên khác không hội tụ như dự kiến. |
| `kube-scheduler` | Gán Pod chưa có node vào node phù hợp theo ràng buộc/tài nguyên. | Pod Pending vì chưa được gán node, dù cần phân biệt với các lý do Pending khác. |
| `kubelet` trên node | Quản lý vòng đời container/Pod, theo dõi static Pod manifest và báo trạng thái lên API khi có thể. | Static Pod không chạy, không tạo/cập nhật mirror Pod, lỗi CRI/image/mount hoặc kubelet không hoạt động. |

`kube-apiserver`, scheduler, controller-manager và etcd không bắt buộc phải được triển khai theo **cùng một hình thức** trong mọi cluster. Tài nguyên “hệ thống” của Kubernetes cũng không có một loại workload cố định: `CoreDNS` thường là Deployment; các agent node như `kube-proxy`/CNI thường là DaemonSet trong nhiều môi trường; một số cluster dùng thành phần thay thế hoặc quản lý add-on qua nền tảng. Phải đọc kiến trúc triển khai thực tế trước khi can thiệp.

### 2.1. Mối quan hệ giữa node và API Server

```mermaid
flowchart TD
    FILE["Manifest static Pod trên node"] --> K["kubelet"]
    K --> CRI["Container runtime / CRI"]
    CRI --> CP["Container control plane"]
    K -. "tạo/cập nhật phản chiếu khi API khả dụng" .-> MIRROR["Mirror Pod trên API Server"]
    API["API Server"] --- MIRROR
    DEP["Deployment/StatefulSet/DaemonSet"] --> CTRL["Controller tương ứng"]
    CTRL --> API
    API --> ORD["Pod object được scheduler/kubelet xử lý"]
```

Điểm mấu chốt: đối với static Pod, **file manifest cục bộ là đầu vào trực tiếp** cho kubelet. Đối với Pod thông thường, API object và controller liên quan mới là nguồn biểu đạt trạng thái mong muốn. Mirror Pod chỉ phản ánh trạng thái static Pod lên API.

## 3. Static Pod: kubelet quản lý trực tiếp

### 3.1. Định nghĩa và cơ chế

**Static Pod** là Pod được kubelet quản lý trực tiếp trên **một node cụ thể**, thường từ file YAML/JSON trong thư mục đã cấu hình. Kubelet theo dõi thay đổi của manifest rồi tạo, cập nhật hoặc dừng Pod tương ứng thông qua container runtime. Pod này không cần một Deployment, ReplicaSet hay StatefulSet làm chủ sở hữu.

Kubelet có thể được cấu hình để dùng đường dẫn manifest bằng trường `staticPodPath` trong cấu hình kubelet; một số cách khởi chạy/phiên bản dùng tùy chọn tương đương như `--pod-manifest-path`. Trên cluster `kubeadm` thông dụng, thư mục manifest control plane là:

```text
/etc/kubernetes/manifests/
  kube-apiserver.yaml
  kube-controller-manager.yaml
  kube-scheduler.yaml
  etcd.yaml             # chỉ có nếu dùng kiểu local/stacked etcd phù hợp
```

Đây là **mẫu thường gặp của kubeadm**, không phải quy ước bắt buộc cho mọi cluster. Với topology external etcd, kubeadm không nhất thiết đặt `etcd.yaml` trên node control plane. Ở nền tảng managed, người dùng thường không được truy cập node control plane hay các file này.

### 3.2. Static Pod được tạo lại khi nào?

Kubelet tiếp tục giám sát static Pod. Nếu container kết thúc, kubelet thực hiện restart theo cơ chế và `restartPolicy` áp dụng; nếu manifest đổi, kubelet nhận thay đổi và cập nhật Pod/container theo cơ chế của nó. Nếu manifest bị xóa hoặc chuyển ra khỏi thư mục đang theo dõi, kubelet không còn cấu hình để duy trì Pod đó và sẽ dừng workload tương ứng.

Điều này giải thích hai hiện tượng quan trọng:

1. **Xóa mirror Pod trên API Server không dừng static Pod thật.** Kubelet vẫn có manifest và có thể tạo lại mirror Pod.
2. **Chỉnh sửa hoặc xóa manifest trên node có thể làm gián đoạn control plane ngay lập tức.** Một flag sai, đường dẫn chứng chỉ sai hoặc nội dung YAML lỗi có thể khiến API Server hoặc scheduler không khởi động lại được.

Đối với kubeadm, các static Pod control plane thường dùng `hostNetwork: true` để thành phần nền tảng có thể hoạt động mà không phụ thuộc hoàn toàn vào mạng Pod/CNI. Tuy nhiên, không giả định mọi static Pod hoặc mọi bản phân phối đều có cấu hình mạng này.

### 3.3. Giới hạn và đặc trưng

| Đặc điểm | Static Pod |
| --- | --- |
| Nguồn cấu hình | File/nguồn manifest do kubelet đọc trên node cụ thể. |
| Người điều khiển vòng đời | Kubelet tại node, không phải Deployment controller. |
| Scheduling | Đã gắn với node chứa manifest, không có quá trình scheduler chọn node khác như Pod thông thường. |
| Nhân bản/di chuyển | Kubelet không tự tạo replica trên node khác. Muốn HA phải thiết kế nhiều instance/nhiều node theo cách triển khai cluster. |
| Liên hệ API | Có thể có mirror Pod nếu API Server sẵn sàng; hoạt động của static Pod không phụ thuộc sự tồn tại mirror Pod. |
| Phụ thuộc đối tượng API | Static Pod không được thiết kế để tham chiếu các đối tượng API khác như ConfigMap, Secret hay ServiceAccount như Pod thông thường. |
| Sửa cấu hình | Sửa tại nguồn manifest do kubelet quản lý, theo quy trình của distribution/installer. |

Không dùng static Pod để thay thế tùy tiện cho Deployment/DaemonSet trong workload nghiệp vụ. Static Pod phù hợp với các thành phần bootstrap hoặc hệ thống gắn với node; nó thiếu các tiện ích điều phối workload như ReplicaSet, rollout và scheduling đa node.

## 4. Mirror Pod: cửa sổ quan sát trên API Server

Khi kubelet quản lý một static Pod và giao tiếp được với API Server, nó thường cố gắng tạo một **mirror Pod** trong API. Tên mirror Pod thường có hậu tố tên node, chẳng hạn `kube-apiserver-cp-01`. Trong output `kubectl get pods -n kube-system`, mirror Pod trông giống Pod thông thường và có thông tin trạng thái, restart, node, image; điều này dễ dẫn tới hiểu nhầm rằng có thể điều khiển nó qua API.

### 4.1. Phân biệt bằng nguồn dữ liệu

| Câu hỏi | Static Pod thật | Mirror Pod |
| --- | --- | --- |
| Nằm ở đâu? | Được kubelet vận hành trên node từ manifest cục bộ. | Là object trên API Server phản ánh static Pod. |
| Ai tạo? | Kubelet từ cấu hình static Pod. | Kubelet tạo/cập nhật khi có thể kết nối API. |
| Có thể sửa `spec` bằng `kubectl edit pod` để thay đổi workload không? | Không: thay đổi đúng nguồn manifest. | Không thể dùng mirror Pod làm nguồn cấu hình static Pod. |
| Xóa mirror Pod thì container có dừng không? | Không, manifest vẫn tồn tại. | Object có thể bị tạo lại; việc xóa mirror không thay thế thao tác trên node. |
| Có thể vắng mặt khi API lỗi không? | Static Pod vẫn có thể chạy nếu kubelet và runtime còn hoạt động. | Có thể không tạo/cập nhật được khi API không sẵn sàng. |
| Kiểm tra khi API hoàn toàn mất kết nối? | Dùng kubelet, CRI, process/log và manifest trên node. | Không dựa vào `kubectl` khi không truy cập được API. |

### 4.2. Dấu hiệu nhận diện

Nếu cluster có API Server hoạt động, một cluster kubeadm có thể cho thấy:

```bash
kubectl get pods -n kube-system -o wide
kubectl describe pod kube-apiserver-cp-01 -n kube-system
kubectl get pod kube-apiserver-cp-01 -n kube-system -o yaml
```

`cp-01` là tên node minh họa; không mặc định cluster thực tế có Pod này. Trên mirror Pod, metadata thường có annotation mang khóa `kubernetes.io/config.mirror` để phản ánh đây là mirror; kubelet có thể gắn thêm metadata phản ánh nguồn file. Cách hiển thị phụ thuộc phiên bản/triển khai nên cần xác minh từ object thật.

**Không thay đổi hoặc xóa Pod chỉ vì thấy nó thuộc namespace `kube-system`.** Một số thành phần hệ thống là Deployment/DaemonSet, một số là static Pod, còn một số do nhà cung cấp quản lý. Phương thức khôi phục khác nhau hoàn toàn.

### 4.3. Vì sao `kubectl delete pod` không phải cách sửa static Pod?

Với Pod Deployment, xóa Pod thường khiến ReplicaSet tạo Pod thay thế theo `replicas`. Với static Pod, nguồn mong muốn nằm ở manifest của kubelet. Xóa mirror Pod chỉ thao tác trên object phản chiếu và kubelet vẫn quản lý container thật. Tùy quyền và trạng thái API, thao tác đối với mirror Pod có thể bị từ chối hoặc object được tạo lại; **không** dùng nó để sửa flag, image hay chứng chỉ của control plane.

Để xác định nơi sửa, cần lần theo **cluster installation method → node/runtime owner → manifest/process source of truth**, sau đó thay đổi theo runbook của phương thức triển khai đó.

## 5. So sánh theo cách cài cụm: không có một runbook dùng cho mọi nơi

| Mô hình triển khai | Control plane thường chạy ở đâu? | Cách quản trị thành phần | Những gì người dùng thường quan sát được |
| --- | --- | --- | --- |
| **`kubeadm` tự quản lý** | Các thành phần control plane chính chạy dạng static Pod trên node control plane; `etcd` có thể local/stacked hoặc external. | Quản lý node, kubelet, manifest, chứng chỉ và quy trình `kubeadm`/hạ tầng của tổ chức. | Mirror Pod `kube-system`, manifest cục bộ, kubelet và CRI logs. |
| **Kubernetes tự quản lý bằng bản phân phối khác** | Có thể là static Pod, process/service của hệ điều hành, container được trình quản lý riêng tạo hoặc kiến trúc khác. | Theo cấu hình và công cụ vòng đời của distribution. | Có thể thấy mirror Pod, workload hệ thống hoặc không thấy control plane dưới dạng Pod. |
| **Kubernetes managed (dịch vụ cloud)** | Nhà cung cấp vận hành phần lớn control plane; người dùng thường chỉ quản node worker và add-on được phơi bày. | Dùng API và quy trình nâng cấp, bảo trì, sự cố của nhà cung cấp; không sửa file host control plane. | API, metrics/events, thông tin health/status do nền tảng cung cấp; không nhất thiết thấy mirror Pod của API Server/etcd. |
| **Hybrid hoặc control plane ngoài cluster** | Một hoặc nhiều thành phần chạy ngoài các node workload hoặc dưới dạng dịch vụ riêng. | Công cụ quản lý cluster cùng hạ tầng ngoài Kubernetes. | Các đối tượng API/add-on nhìn thấy có thể không phản ánh đủ nơi chạy thành phần cốt lõi. |

Ví dụ, khi `kubectl -n kube-system get pods` **không thấy `kube-apiserver`**, có ít nhất hai khả năng rất khác nhau: cluster dùng kiểu triển khai không đưa API Server ra như Pod trong không gian quan sát của người dùng, **hoặc** thành phần thực sự gặp sự cố. Không chẩn đoán chỉ từ tên Pod vắng mặt.

### 5.1. Với kubeadm

Các thành phần `kube-apiserver`, `kube-controller-manager`, `kube-scheduler` thường được kubelet khởi chạy từ static manifest tại `/etc/kubernetes/manifests`. Với cấu hình local/stacked etcd, `etcd` cũng có thể là static Pod. `kubeadm` quản lý các bước khởi tạo/nâng cấp/đổi chứng chỉ theo cơ chế riêng; sửa YAML bằng tay không thay thế quy trình nâng cấp chuẩn.

Ở một control plane có nhiều node, mỗi node có thể chạy một bộ static Pod riêng. Cơ chế HA phụ thuộc tải qua load balancer/API endpoint, tính sẵn sàng của từng thành phần và topology etcd. **Không cập nhật manifest trên tất cả control plane node cùng lúc** nếu chưa chứng minh hệ thống có khả năng chịu gián đoạn cần thiết.

### 5.2. Với bản phân phối tự quản lý khác

Đừng suy diễn mọi bản phân phối đều dùng `/etc/kubernetes/manifests` hoặc có tiến trình `kube-apiserver` như một container độc lập. Một số công cụ quản lý các thành phần qua systemd service hoặc launcher chung; một số dùng static Pod nhưng đường dẫn, tùy chọn và cách đồng bộ file khác. Cấu hình có thể bị công cụ quản lý tự ghi lại, nên sửa trực tiếp một file sinh tự động có thể bị ghi đè.

Trước khi can thiệp, xác định **công cụ cài đặt, kiểu HA, vị trí cấu hình nguồn, cơ chế chứng chỉ, phương thức sao lưu và lịch sử thay đổi**. Nếu không có quyền hoặc tài liệu triển khai, chỉ thực hiện bước quan sát và chuyển vấn đề cho nhóm sở hữu cluster.

### 5.3. Với managed Kubernetes

Trong dịch vụ managed, quyền đối với worker node, namespace `kube-system` hoặc cluster-admin ở Kubernetes API **không đồng nghĩa** có quyền vào máy chạy control plane. Một thành phần API/etcd gặp lỗi có thể cần nhà cung cấp xử lý. Operator tập trung vào trạng thái API, tính khả dụng theo zone/region, node/add-on của mình, metrics và quy trình hỗ trợ của nền tảng.

Nâng cấp Kubernetes version, thay thế control plane instance, cơ chế cấp chứng chỉ hoặc quản lý etcd thường phải theo thao tác do nhà cung cấp cho phép. Tránh dùng hướng dẫn `kubeadm` cho một dịch vụ cloud chỉ vì cả hai đều dùng Kubernetes API.

## 6. Xác định mô hình của cluster trước khi gỡ lỗi

Trả lời lần lượt:

1. **Ai tạo và quản trị cluster?** `kubeadm`, nhà cung cấp managed, công cụ hạ tầng hoặc bản phân phối tự quản lý?
2. **Ai quản node control plane?** Có quyền truy cập OS/CRI trên node không? Có HA nhiều control plane không?
3. **etcd ở đâu?** Local/stacked trên control plane, external cluster hay provider-managed?
4. **Nguồn cấu hình thực là gì?** Static manifests, systemd unit, công cụ quản lý distribution, hoặc API/cloud management layer?
5. **Nhà cung cấp có runbook nâng cấp/khôi phục riêng không?** Có snapshot/backup và đường rollback tương thích không?

Với quyền API còn hoạt động, bắt đầu bằng các lệnh đọc:

```bash
kubectl cluster-info
kubectl get nodes -o wide
kubectl get pods -n kube-system -o wide
kubectl get deployments,daemonsets -n kube-system
kubectl get events -n kube-system --sort-by=.metadata.creationTimestamp
kubectl get --raw='/readyz?verbose'
```

Lệnh `kubectl get --raw='/readyz?verbose'` hỏi readiness của API Server **đang phục vụ request đó**. Phản hồi thành công là tín hiệu API endpoint hiện tại sẵn sàng, không chứng minh toàn bộ control plane hoặc mọi API Server sau load balancer đều khỏe. Lệnh có thể bị từ chối vì RBAC hoặc thiếu kết nối; phân biệt phản hồi HTTP với lỗi mạng/xác thực.

Nếu API không truy cập được, **không tiếp tục lặp vô hạn các lệnh kubectl**. Đường điều tra chuyển sang node và hệ thống quản lý cluster tương ứng. Chỉ dùng các lệnh hệ điều hành dưới đây khi thực sự có quyền vào node control plane tự quản lý.

## 7. Chẩn đoán static control plane trên node tự quản lý

### 7.1. Kiểm tra nguồn manifest và kubelet

Trên node Linux dùng kiểu kubeadm điển hình, có thể đọc:

```bash
# Thực hiện trên node control plane tự quản lý, không phải trên máy client
sudo systemctl status kubelet --no-pager
sudo journalctl -u kubelet -n 200 --no-pager
sudo grep -n staticPodPath /var/lib/kubelet/config.yaml
sudo ls -la /etc/kubernetes/manifests/
```

Đường dẫn trên chỉ mang tính tham chiếu cho kubeadm. Nếu `staticPodPath` trống hoặc tệp không tồn tại, kiểm tra cách cấu hình kubelet của distribution trước khi tìm manifest tại vị trí khác. Không tự tạo `/etc/kubernetes/manifests` rồi giả định kubelet sẽ dùng nó.

Trong `journalctl`, tìm lỗi không parse được YAML, permission/đường dẫn manifest, chứng chỉ, kubelet không kết nối được CRI, không pull được image hoặc restart lặp lại. Xem thời điểm thay đổi cuối của file cùng lịch sử triển khai.

**Rủi ro đặc biệt của thư mục static manifest:** kubelet xem các file trong thư mục được cấu hình và không nhất thiết chỉ giới hạn đuôi `.yaml`. Một bản sao như `kube-apiserver.yaml.bak` trong cùng thư mục có thể bị kubelet đọc như manifest thứ hai hoặc gây hành vi không mong muốn. Nếu cần sao lưu phục vụ thay đổi, lưu bản sao **bên ngoài** thư mục đang được kubelet theo dõi.

### 7.2. Kiểm tra container runtime trực tiếp

Khi API Server chết, `kubectl logs` có thể không hoạt động. Nếu node dùng runtime có CRI tương thích với `crictl` và công cụ đã được cấu hình endpoint:

```bash
sudo crictl pods
sudo crictl ps -a
sudo crictl logs CONTAINER_ID
sudo crictl inspect CONTAINER_ID
```

Thay `CONTAINER_ID` bằng ID thật từ `crictl ps -a`. Kiểm tra container còn tồn tại không, trạng thái exit/restart, image, args và log tương ứng. Nếu `crictl` không nối được runtime, cần xác minh socket CRI của môi trường (`containerd` hoặc runtime khác); **không suy đoán socket cố định** khi cluster chưa được xác định.

Có thể kiểm tra local listener và tài nguyên hệ điều hành:

```bash
sudo ss -lntp
df -h
free -h
```

Với kubeadm, API Server thường phục vụ ở cổng `6443`, nhưng địa chỉ/cổng thực tế phụ thuộc cấu hình. Việc cổng mở chỉ chứng minh có tiến trình lắng nghe, chưa đủ để khẳng định API và etcd khỏe; cần kết hợp health endpoint, log và tình trạng data store.

### 7.3. Lần theo triệu chứng trước khi chạm manifest

| Triệu chứng | Nghi vấn ưu tiên | Bằng chứng nên kiểm tra |
| --- | --- | --- |
| `kubectl` báo connection refused/timeout; node còn truy cập OS | API Server container không chạy, listener sai, LB/firewall lỗi hoặc endpoint không trỏ đúng node. | `crictl ps -a`, log kubelet/API, socket listener, LB target health. |
| Có mirror Pod `kube-apiserver-*` nhưng `CrashLoopBackOff` | Container được kubelet restart nhiều lần; nguyên nhân có thể là flag, chứng chỉ, etcd, image hoặc tài nguyên. | Log container trước/lúc crash, manifest hiện hành, kubelet journal. |
| API Server không có mirror Pod nhưng container local vẫn chạy | API không sẵn sàng để tạo/đồng bộ mirror Pod, hoặc cách triển khai không hỗ trợ hình thức quan sát đó. | Log kubelet, trạng thái CRI, mô hình cài cluster. |
| API hoạt động nhưng Pod Pending không được gán node | Scheduler không khỏe, không có node phù hợp hoặc ràng buộc scheduling. | Log scheduler và Events `FailedScheduling`; không quy ngay cho scheduler crash. |
| Số replica không hội tụ, node status cập nhật chậm | Controller-manager, API connectivity hoặc nhiều controller/workload gặp lỗi. | Log controller-manager, API health, Events và trạng thái controller. |
| API liên tục lỗi storage/timeout | etcd không khỏe, mất quorum, latency cao, disk hoặc kết nối mạng/ TLS giữa API và etcd. | Log API/etcd, trạng thái endpoint/quorum và dung lượng disk theo topology thật. |
| Container `kube-apiserver` không start sau khi sửa file | Manifest YAML/flag/image/volume mount sai, chứng chỉ không đọc được. | `journalctl -u kubelet`, `crictl logs`, lịch sử thay đổi manifest. |

Khi chỉ một endpoint API sau load balancer hỏng, các request có thể thành công rồi thất bại luân phiên; cần phân biệt **health của từng API Server instance** với health của một hostname/LB chung. Trong HA, kiểm tra số instance còn khỏe và trạng thái etcd trước khi bảo trì instance kế tiếp.

## 8. Thay đổi static Pod manifest: điều gì thực sự xảy ra?

Giả sử một cluster tự quản lý có static Pod `kube-scheduler` tại node. Khi người vận hành đổi đường dẫn image, flags, certs hoặc volumes trong manifest do kubelet theo dõi, kubelet sẽ phát hiện thay đổi và thực hiện cập nhật Pod. Điều này có thể kéo theo việc dừng/khởi động lại container.

**Không nên thử sửa static manifest trên control plane production chỉ để quan sát cơ chế.** Những thay đổi có thể làm mất khả năng phục vụ API và ảnh hưởng toàn cluster. Đối với `kubeadm`, thay đổi liên quan nâng cấp phiên bản/chứng chỉ nên theo quy trình hỗ trợ của công cụ và có bản sao lưu tương thích.

### 8.1. Minh họa static Pod riêng cho lab

Trên một **node thử nghiệm** có kubelet được cấu hình đọc static manifests, có thể tạo một Pod nhẹ để minh họa cơ chế:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: static-demo
  namespace: default
  labels:
    lab: static-pod
spec:
  containers:
    - name: worker
      image: busybox:1.36
      command: ["sh", "-c", "echo static-pod-started; sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
  restartPolicy: Always
```

Lưu manifest thành file trong **đường dẫn staticPodPath của node lab**, không dùng `kubectl apply` để tạo static Pod. Kubelet sẽ tạo container; khi API hoạt động có thể nhìn thấy một mirror Pod tên tương tự `static-demo-NODE`. Nếu xóa mirror Pod trong API, file vẫn khiến kubelet tiếp tục duy trì container thật. Nếu di chuyển manifest ra ngoài thư mục đang theo dõi, kubelet dừng duy trì static Pod đó.

Ví dụ này có một số giới hạn có chủ ý: image phải được runtime tải về, node cần đủ tài nguyên, lệnh `sleep` không chứng minh hành vi của thành phần control plane, và namespace `default` chỉ dùng trong lab. **Đừng đặt file thử nghiệm vào thư mục manifest của control plane production.**

### 8.2. Cơ chế thay đổi an toàn hơn trong môi trường thực

1. Xác nhận nguồn cấu hình có phải file tĩnh tự quản lý không, hay file do công cụ cài đặt sinh ra.
2. Ghi lại phiên bản Kubernetes, runtime, cluster topology, flags/chứng chỉ liên quan, lịch sử và hiện trạng health.
3. Chuẩn bị bản backup/snapshot **ngoài** thư mục manifest đang được kubelet theo dõi và phương án khôi phục thử được.
4. Kiểm tra cấu hình trước khi áp dụng bằng công cụ/quy trình phù hợp distribution; lên lịch thay đổi từng node nếu HA và quorum cho phép.
5. Sau thay đổi, quan sát kubelet journal, container runtime, API readiness, scheduler/controller-manager, etcd và request nghiệp vụ.
6. Nếu phát sinh sự cố, dùng nguồn cấu hình được công cụ quản lý hỗ trợ để rollback; không sửa nhiều node cùng lúc trong trạng thái mất kiểm soát.

Một “rollback” bằng cách đưa file cũ vào thư mục manifest cũng là **thay đổi trực tiếp đến thành phần control plane**. Chỉ làm khi biết chắc file sao lưu, phiên bản API/flag và chứng chỉ vẫn tương thích và đã đánh giá ảnh hưởng.

## 9. Quản lý chứng chỉ, etcd và tính sẵn sàng của control plane

### 9.1. Chứng chỉ và thời hạn

API Server, etcd, kubelet và một số thành phần control plane sử dụng TLS/mTLS theo thiết kế cluster. Nếu chứng chỉ hết hạn hoặc sai CA/SAN, biểu hiện có thể là không kết nối được API, gói tin TLS bị từ chối, thành phần không đọc được etcd hoặc controller liên tục báo lỗi.

Trên kubeadm, có công cụ kiểm tra chứng chỉ như:

```bash
# Chỉ áp dụng trên node kubeadm tự quản lý có đủ quyền
sudo kubeadm certs check-expiration
```

Lệnh trên phục vụ kiểm tra theo phạm vi quản lý của kubeadm; không đảm bảo liệt kê mọi chứng chỉ của hạ tầng, nhất là external CA hoặc external etcd. Việc gia hạn và phân phối chứng chỉ phải theo **runbook của cluster**, kiểm tra SAN, CA, endpoint, thời gian hệ thống và lịch restart thành phần. Không tự thay tệp chứng chỉ trong Pod manifest mà chưa hiểu toàn bộ chuỗi trust.

### 9.2. etcd và quorum

Etcd là kho trạng thái nền tảng. Trong cluster có nhiều thành viên etcd, tính sẵn sàng đọc/ghi phụ thuộc quorum. **Mất quorum không thể giải quyết bằng cách restart tùy tiện mọi node**. Cần nhận biết dạng topology:

- **Stacked/local etcd:** các member etcd cùng nằm trên node control plane (trong kubeadm phổ biến là static Pod).
- **External etcd:** member etcd chạy ở các node/hạ tầng khác, được API Server kết nối qua cấu hình endpoint và TLS.
- **Provider-managed:** khách hàng không trực tiếp vận hành etcd; kiểm tra qua trạng thái/incident của nhà cung cấp.

Kiểm tra latency và disk space, kết nối giữa các member, member health/quorum và log; chỉ dùng `etcdctl`/snapshot theo endpoint và chứng chỉ **đã xác minh của cluster**. Restore etcd là thao tác có ảnh hưởng rất lớn đến trạng thái hệ thống và cần runbook riêng, backup đúng phiên bản và kế hoạch phục hồi toàn bộ control plane.

### 9.3. HA control plane không phải “ba Pod là đủ”

Ba API Server instance trên ba node khác nhau có thể chịu được lỗi một instance **chỉ khi** load balancer/API endpoint, chứng chỉ, etcd và các controller phù hợp đều còn hoạt động. Scheduler/controller-manager trong cấu hình HA có cơ chế leader election; một Pod hiện Running không tự chứng minh thành phần đó đang làm leader hay có thể điều khiển hiệu quả.

Để vận hành an toàn, trước bảo trì hãy xác nhận quorum etcd, số API Server endpoint khỏe, failover của LB, năng lực node, backup và cơ chế quay lại. Tránh sửa hoặc nâng cấp đồng thời mọi node control plane chỉ vì mỗi node đều dùng static Pod.

## 10. Runbook chẩn đoán khi API Server mất kết nối

Giả sử người vận hành đang xử lý một cluster **kubeadm tự quản lý** có ít nhất một node control plane. Client báo:

```text
The connection to the server CLUSTER_ENDPOINT was refused
```

Thông báo này chưa đủ để phân biệt API Server hỏng, LB sai, firewall hay client cấu hình sai.

### Bước 1: Khoanh vùng ảnh hưởng

Ghi nhận thời điểm, endpoint, thay đổi gần nhất, phạm vi client bị ảnh hưởng và có node nào còn truy cập API được không. Kiểm tra kết nối từ môi trường mạng phù hợp tới endpoint, DNS/LB, port và TLS. Nếu một API Server khác còn phục vụ, thu thập bằng chứng qua API để so sánh các node.

### Bước 2: Xác minh node và kubelet

Trên **node control plane do bạn được phép quản lý**:

```bash
sudo systemctl status kubelet --no-pager
sudo journalctl -u kubelet -n 200 --no-pager
sudo ls -la /etc/kubernetes/manifests/
sudo crictl ps -a
```

Đọc journal để xem kubelet có tải được static manifests và runtime hay không. Đối chiếu tên/timestamp manifest với lần thay đổi trước sự cố. Không chỉnh manifest trước khi biết lỗi nằm ở đâu.

### Bước 3: Phân biệt API Server với etcd

Nếu container `kube-apiserver` không chạy hoặc crash liên tục, xem `crictl logs` của container liên quan. Nếu API Server chạy nhưng không Ready, kiểm tra log cho lỗi không kết nối được etcd, TLS hoặc storage. Nếu etcd cũng lỗi, xem tình trạng member/quorum, disk và kết nối mạng theo topology thực.

Không kết luận “thiếu mirror Pod nên cần tạo Pod trên API”: khi API Server đang mất kết nối, mirror Pod có thể không phản ánh trạng thái mới, trong khi kubelet vẫn chạy container.

### Bước 4: Khôi phục theo chủ sở hữu cấu hình

Nếu lỗi do một flag/manifest vừa thay và cluster tự quản lý, dùng cơ chế rollback được hỗ trợ của installer cùng bản cấu hình đã xác minh. Nếu lỗi do chứng chỉ hoặc etcd, thực hiện quy trình chuyên biệt; nếu cluster managed, kiểm tra health/status của provider và mở incident theo quy trình. Tránh “xóa Pod” hoặc restart toàn bộ control plane đồng thời.

### Bước 5: Kiểm chứng end-to-end

Khi API trở lại, kiểm tra:

```bash
kubectl cluster-info
kubectl get --raw='/readyz?verbose'
kubectl get nodes -o wide
kubectl get pods -n kube-system -o wide
kubectl get deployments -A
kubectl get events -A --sort-by=.metadata.creationTimestamp
```

Đối chiếu node Ready, thành phần hệ thống, scheduler còn gán Pod, controller tiếp tục reconcile Deployment, dịch vụ thực tế có backend Ready và error rate/latency ổn định. Nếu HA, thử sức khỏe của từng instance theo phương pháp được phép và kiểm tra load balancer; một request `kubectl get nodes` thành công chưa đủ để kết luận sự cố đã hết.

## 11. Bốn tình huống để luyện suy luận

### Tình huống A: Mirror Pod biến mất, container API Server vẫn chạy

**Dữ kiện:** `kubectl get pods -n kube-system` lúc được lúc không; trên node `crictl ps` vẫn thấy `kube-apiserver` Running. Log kubelet liên tục báo không cập nhật được Pod status lên API.

**Phân tích:** Kubelet vẫn có thể quản lý static Pod. Mirror Pod không xuất hiện/không cập nhật do đường API thiếu ổn định, không nhất thiết do manifest bị xóa. Kiểm tra API readiness, LB/DNS, chứng chỉ và đường network; so log kubelet với API. **Không tạo Deployment `kube-apiserver` mới** chỉ để bù một mirror Pod mất.

### Tình huống B: Xóa mirror Pod nhưng static Pod “tự xuất hiện lại”

**Dữ kiện:** Người vận hành xóa `kube-scheduler-cp-01` qua API, nhưng Pod lại xuất hiện. Kiểm tra node cho thấy `kube-scheduler.yaml` vẫn nằm trong thư mục manifest.

**Phân tích:** Object bị xóa chỉ là mirror; kubelet giữ static Pod theo file và tái phản chiếu trạng thái khi có thể. Nếu cần đổi flag image scheduler, dùng đúng nguồn manifest hoặc công cụ cấu hình distribution. Việc sửa spec ở API sẽ không tạo rollout kiểu Deployment.

### Tình huống C: Sau khi sao lưu YAML, API Server restart liên tục

**Dữ kiện:** Trước bảo trì, thư mục manifest có `kube-apiserver.yaml`. Người vận hành sao chép thành `kube-apiserver.yaml.backup` **ngay trong cùng thư mục** và sửa file gốc. Kubelet báo lỗi khi đọc/đồng bộ manifest.

**Phân tích:** Kubelet có thể xử lý cả file backup vì nó đọc các file trong thư mục manifest theo quy tắc của kubelet, không đơn thuần lọc `*.yaml`. Việc có hai định nghĩa hoặc file không hợp lệ có thể tạo xung đột. Đưa bản sao lưu ra ngoài đường dẫn được theo dõi và xác định lại file nguồn hợp lệ theo runbook. Không xóa hàng loạt file khi chưa biết cái nào là nguồn hợp lệ.

### Tình huống D: Control plane managed không hiện static Pod

**Dữ kiện:** Người dùng có quyền `kubectl` với worker node nhưng không tìm thấy `kube-apiserver-*`, `etcd-*` hay thư mục `/etc/kubernetes/manifests` trên worker.

**Phân tích:** Đây có thể là hành vi hoàn toàn bình thường: provider vận hành control plane ở hạ tầng không phơi bày cho khách hàng. Kiểm tra trạng thái API, health của cluster theo provider, add-on/worker và quyền truy cập thực tế; không cài lại API Server trên worker hoặc cố “tạo mirror Pod”.

## 12. Thực hành đọc trạng thái và quyết định hành động

### Bài 1: Chọn nguồn cấu hình

Cluster X dùng kubeadm với một control plane node và static Pod manifest `kube-apiserver.yaml`. Cluster Y là managed Kubernetes, chỉ cho người dùng API và worker node.

**Câu hỏi:**

1. Với cluster X, sửa `kubectl edit pod kube-apiserver-NODE` có phải cách đổi image API Server không? Tại sao?
2. Nếu cluster X không còn truy cập API, có thể xem log control plane bằng công cụ nào?
3. Với cluster Y, tại sao không tìm `kube-apiserver.yaml` trên worker?

**Đáp án:** (1) Không: mirror Pod không phải nguồn cấu hình, cần dùng quy trình/manifest do kubeadm quản lý trên control plane. (2) Kiểm tra `kubelet journal` và `crictl ps/logs` trên node control plane; nếu có vướng mắc phải xác minh runtime endpoint. (3) Control plane do provider sở hữu; worker không nhất thiết có các file/tiến trình đó.

### Bài 2: Xác định chuỗi lỗi

Một cluster kubeadm nhiều control plane có API trả lỗi không ổn định sau bảo trì một node. Container API Server trên node vừa bảo trì báo lỗi kết nối etcd, trong khi hai node khác vẫn Running.

**Hãy xác định:** Cần kiểm tra những bằng chứng gì trước khi restart tiếp một node khác? Có nên đổi tất cả static manifest API Server cùng lúc không?

**Đáp án định hướng:** Kiểm tra topology/quorum etcd, member health, log API/etcd, chứng chỉ và đường mạng giữa node vừa bảo trì với etcd; xác nhận từng API endpoint/LB, tác động đến request người dùng và phương án rollback. Không sửa/restart đồng thời toàn bộ node control plane khi chưa chứng minh khả năng chịu lỗi.

### Bài 3: Mirror Pod không phản ánh trạng thái

Kubelet log báo lỗi tạo mirror Pod vì API không truy cập được, nhưng `crictl` trên node cho thấy static `kube-controller-manager` Running.

**Hỏi:** Thành phần này chắc chắn không hoạt động vì mirror Pod thiếu không? Phép kiểm chứng tiếp theo là gì?

**Đáp án:** Không. Mirror Pod thiếu không chứng minh container dừng. Cần đọc log controller-manager, kết nối tới API, leader election (nếu có HA), các tín hiệu reconcile khi API quay lại và tình trạng runtime/kubelet.

## 13. Checklist vận hành control plane

- [ ] Xác định cluster là kubeadm, distribution tự quản lý hay managed; ai sở hữu control plane và source of truth.
- [ ] Phân biệt static Pod trên node với mirror Pod chỉ để quan sát qua API.
- [ ] Biết đường dẫn `staticPodPath` thực tế; không mặc định mọi cluster dùng `/etc/kubernetes/manifests`.
- [ ] Không sửa mirror Pod bằng `kubectl edit/delete` với kỳ vọng thay đổi static Pod.
- [ ] Khi API lỗi, dùng kubelet journal, CRI/container logs và manifest local trên node được phép quản lý.
- [ ] Kiểm tra API Server, etcd, controller-manager, scheduler theo vai trò và bằng chứng riêng; tránh suy diễn từ một cột `STATUS`.
- [ ] Kiểm tra topology/quorum etcd, HA, load balancer/API endpoint và chứng chỉ trước bảo trì.
- [ ] Không đặt bản sao YAML/backup trong thư mục static manifest mà kubelet theo dõi.
- [ ] Thay đổi chứng chỉ/image/flag qua quy trình của installer; thay đổi từng phần với khả năng rollback đã kiểm chứng.
- [ ] Với managed cluster, dùng provider health/upgrade/support workflow thay cho thao tác node control plane tự quản lý.
- [ ] Sau sửa, kiểm chứng API readiness, node, scheduling, controller reconciliation, networking và request nghiệp vụ.

**Ghi nhớ:** Static Pod do **kubelet trên node** điều khiển từ manifest; mirror Pod là **bản phản chiếu trong API Server**. Nơi chạy và cách quản lý `kube-apiserver`, scheduler, controller-manager, etcd **phụ thuộc phương thức cài cluster**. Xác định đúng nguồn trạng thái mong muốn trước khi sửa sẽ giúp tránh thao tác sai lớp, bảo toàn khả năng phục hồi và vận hành Kubernetes an toàn.
