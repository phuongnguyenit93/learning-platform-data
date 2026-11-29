# Tổng quan tạo cụm bằng kubeadm và trách nhiệm vận hành đi kèm

## Mục tiêu học tập

Trong module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`, người học tìm hiểu cơ chế điều phối Kubernetes từ Pod, Deployment, Service đến networking, lưu trữ, scheduling, RBAC và autoscaling; đồng thời thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload theo **trạng thái mong muốn** và nguyên tắc vận hành an toàn. Ở chương **Thiết lập cụm**, bài này trả lời hai câu hỏi gắn liền nhau:

1. **`kubeadm` hỗ trợ tạo một cluster Kubernetes như thế nào?**
2. **Sau lệnh khởi tạo thành công, ai phải duy trì cluster và duy trì những gì?**

Sau bài học, bạn có thể:

- Phân biệt phạm vi của `kubeadm` với việc chuẩn bị máy chủ, container runtime, mạng, lưu trữ và các dịch vụ vận hành.
- Giải thích trình tự khởi tạo control plane, kết nối worker node, cài Container Network Interface (CNI) và kiểm tra khả năng chạy workload.
- Nhận diện các quyết định thiết kế trước khi tạo cụm: topology, endpoint API, Pod/Service CIDR, etcd, bảo mật và tính sẵn sàng cao.
- Thực hiện một checklist kiểm tra ban đầu và chẩn đoán một số lỗi bootstrap thường gặp.
- Lập danh sách trách nhiệm dài hạn về cập nhật phiên bản, chứng chỉ, backup, monitoring, quyền truy cập, phục hồi sự cố và năng lực hạ tầng.

> **Phạm vi thực hành:** Ví dụ dùng máy Linux trong môi trường lab với quyền quản trị phù hợp. Các lệnh khởi tạo, thay cấu hình hệ thống hoặc thêm node cần được thực hiện **chỉ trên các máy đã chọn làm lab**. Cách cài đặt runtime, kubelet, công cụ mạng và CNI phụ thuộc bản phân phối Linux, phiên bản Kubernetes và thiết kế cụm.

## 1. kubeadm làm gì và không làm gì?

`kubeadm` là công cụ **bootstrap** của Kubernetes. Nó chuẩn bị cấu hình và khởi tạo các thành phần thiết yếu để một cluster Kubernetes có thể hoạt động theo cách tương đối chuẩn hóa. Hai thao tác tiêu biểu là:

- `kubeadm init`: khởi tạo **control plane đầu tiên** của cluster.
- `kubeadm join`: đưa một máy đã chuẩn bị vào cluster với vai trò **worker** hoặc, khi cấu hình phù hợp, **control-plane bổ sung**.

`kubeadm` phối hợp với `kubelet` và container runtime thông qua CRI để triển khai các thành phần điều khiển; nó không tự biến một máy trống thành một nền tảng sản xuất hoàn chỉnh.

| Việc cần làm | kubeadm hỗ trợ đến đâu? | Trách nhiệm còn lại |
| --- | --- | --- |
| Tạo control plane | Sinh cấu hình, chứng chỉ và manifest cho các thành phần cốt lõi; khởi tạo cụm | Cấp máy, DNS/API endpoint, môi trường hệ điều hành và tài nguyên |
| Thêm node | Hỗ trợ xác thực/bootstrap và cấu hình node tham gia | Cài kubelet/runtime, kết nối mạng, quản trị vòng đời node |
| Chạy container | Cấu hình để kubelet phối hợp với runtime | Cài và duy trì containerd/CRI-O hoặc runtime tương thích CRI |
| Mạng giữa Pod | Chuẩn bị cấu hình cần thiết của cluster | **Chọn, cài, cấu hình và nâng cấp CNI**; định tuyến, IPAM và NetworkPolicy tùy plugin |
| Dịch vụ nội bộ | Thường triển khai CoreDNS và kube-proxy trong quy trình bootstrap tiêu chuẩn | Thiết kế DNS/Service networking, LoadBalancer, Ingress/Gateway và quan sát luồng mạng |
| Lưu trữ ứng dụng | Cung cấp API và khả năng phối hợp volume | Cài CSI driver, StorageClass và chính sách backup/khôi phục dữ liệu |
| Tính sẵn sàng cao | Hỗ trợ thêm control plane và topology etcd được chọn | Load balancer/API endpoint ổn định, số node/quorum, quản lý failure domain |
| Vận hành lâu dài | Có lệnh hỗ trợ nâng cấp, kiểm tra/đổi chứng chỉ | Giám sát, vá lỗi, sao lưu, khôi phục, phân quyền, mở rộng và xử lý sự cố |

**Ghi nhớ:** “`kubeadm init` trả về thành công” chỉ có nghĩa là một phần quan trọng của **bootstrap** hoàn tất. Nó **không chứng minh** rằng cluster đã sẵn sàng chạy ứng dụng với khả năng phục hồi, bảo mật, lưu trữ và khả năng nâng cấp đáp ứng yêu cầu của tổ chức.

### 1.1. Các thành phần tham gia

- **API server:** cổng giao tiếp với Kubernetes API, tiếp nhận và xác thực yêu cầu.
- **etcd:** kho lưu trạng thái cluster; mất dữ liệu etcd có thể đồng nghĩa mất trạng thái điều khiển.
- **Controller manager:** thực hiện các vòng điều khiển nhằm đưa trạng thái thực tế về gần trạng thái mong muốn.
- **Scheduler:** lựa chọn node cho Pod cần được lập lịch.
- **kubelet:** agent trên node, giám sát Pod đã được gán và phối hợp chạy container.
- **Container runtime (CRI):** chạy container qua giao diện mà kubelet sử dụng.
- **CNI plugin:** thiết lập mạng cho Pod theo mô hình mạng mà cluster lựa chọn.
- **CoreDNS và kube-proxy hoặc phương án thay thế tương ứng:** phục vụ DNS và chuyển tiếp Service traffic; cách triển khai cụ thể tùy network stack.

Theo cấu hình kubeadm phổ biến, các thành phần control plane chính chạy dưới dạng **static Pod** do kubelet trên control-plane node quản lý, có manifest trong `/etc/kubernetes/manifests`; etcd có thể dùng topology **stacked/local** hoặc **external**. Việc dùng Kubernetes API để khai báo Deployment ứng dụng là một tầng khác với các static Pod này.

```mermaid
flowchart TD
    A["Chuẩn bị máy Linux, CRI, kubelet, mạng"] --> B["kubeadm init trên control plane đầu tiên"]
    B --> C["Kubelet khởi chạy static Pods của control plane"]
    C --> D["API server và etcd hoạt động"]
    D --> E["Cài CNI phù hợp Pod CIDR/topology"]
    E --> F["kubeadm join: worker/control plane bổ sung"]
    F --> G["Kiểm tra node, DNS, Service, Pod networking"]
    G --> H["Triển khai workload thử nghiệm"]
    H --> I["Vận hành: backup, bảo mật, giám sát, nâng cấp"]
```

Trong một số kế hoạch, lệnh `join` được chạy trước hoặc song song với việc cài CNI. Sơ đồ cho thấy **các điều kiện cần để sử dụng cluster**, không áp đặt thứ tự duy nhất cho mọi topology.

## 2. Quyết định kiến trúc **trước** khi chạy kubeadm

Việc lựa chọn topology và dải mạng trước bootstrap giúp tránh phải xây lại cụm hoặc di chuyển dữ liệu khi hệ thống đã có workload.

### 2.1. Một control plane hay high availability (HA)?

| Phương án | Phù hợp | Điều cần cân nhắc |
| --- | --- | --- |
| **Một control plane** với local etcd | Lab, thử nghiệm, môi trường chấp nhận gián đoạn điều khiển | Máy control plane hỏng có thể khiến Kubernetes API không hoạt động; workload đang chạy có thể tiếp tục một thời gian nhưng khả năng điều khiển bị mất |
| **Nhiều control plane, stacked etcd** | Cụm muốn HA với ít tầng hạ tầng hơn | Mỗi control-plane node thường đồng thời chạy etcd; cần đủ thành viên để duy trì **quorum** |
| **Nhiều control plane, external etcd** | Có yêu cầu vận hành etcd riêng biệt | Cần vận hành một cụm etcd độc lập, backup/quorum và hạ tầng bổ sung |

Với etcd dùng thuật toán đồng thuận, **quorum là đa số thành viên có quyền bỏ phiếu**. Với 3 thành viên, cần 2 thành viên hoạt động để tiếp tục đạt quorum; với 5 thành viên, cần 3. Việc có nhiều máy nhưng phân bố cùng một miền lỗi vẫn có thể dẫn tới mất đồng thời nhiều thành viên.

Trong topology HA, nên chuẩn bị **control-plane endpoint ổn định**, thường là DNS trỏ tới load balancer có health check phù hợp, ví dụ `api.k8s.internal.example:6443`. API endpoint được chọn phải xuất hiện đúng trong thiết kế certificate SAN, kết nối của node và cơ chế chuyển lưu lượng khi control plane lỗi. `kubeadm` không tự cung cấp load balancer bên ngoài.

### 2.2. Kế hoạch mạng và địa chỉ

Phân biệt ba loại địa chỉ:

- **Node network:** địa chỉ máy thật/ảo để các node liên lạc với nhau và với API server.
- **Pod network (Pod CIDR):** địa chỉ được CNI cấp cho Pod; yêu cầu kết nối giữa Pod theo mô hình mạng cluster.
- **Service network (Service CIDR):** địa chỉ ClusterIP ảo cho các Service Kubernetes.

Các dải phải được chọn sao cho **không xung đột** với nhau và với mạng công ty/VPC/VPN mà Pod cần truy cập. Một số CNI cần Pod CIDR khai báo khi `kubeadm init`, một số dùng cơ chế cấp phát riêng: phải đọc yêu cầu của **CNI đã chọn** trước khi cố định CIDR.

Ví dụ để hình dung (không phải giá trị chung bắt buộc):

| Loại mạng | Dải minh họa | Quy tắc |
| --- | --- | --- |
| Node network | `192.168.50.0/24` | IP được định tuyến giữa các node và API endpoint |
| Pod CIDR | `10.244.0.0/16` | Chỉ dùng khi phù hợp với cấu hình CNI |
| Service CIDR | `10.96.0.0/12` | Không chồng lấn lên Pod/network bên ngoài |

Ngoài IP/CIDR, cần kiểm tra DNS, đồng bộ thời gian, giao thức/port giữa các node, khả năng truy cập registry, proxy/firewall, MTU và cách xử lý đa card mạng hoặc NAT. Các cổng cụ thể phụ thuộc cả vai trò node lẫn network plugin.

### 2.3. Thiết kế bảo mật và khả năng phục hồi

Trước khi khởi tạo, xác định:

1. Ai có quyền quản trị API và sẽ giữ `admin.conf` ở đâu?
2. Chứng chỉ, khóa CA, bootstrap token và thông tin nhạy cảm sẽ được lưu, luân chuyển và bảo vệ ra sao?
3. Backup etcd chạy ở đâu, có mã hóa hay không, ai được quyền phục hồi, và mục tiêu RPO/RTO là gì?
4. CNI có thực thi NetworkPolicy không, và cần chính sách phân đoạn mạng nào?
5. Cơ chế lưu trữ động nào được dùng (CSI/StorageClass), volume dữ liệu sẽ có chính sách phục hồi riêng ra sao?
6. Cluster có yêu cầu HA, phân tán zone, giới hạn disruption khi nâng cấp hay không?

## 3. Checklist máy chủ trước bootstrap

Đây là những nhóm điều kiện nên được xác nhận **trên từng node**.

| Nhóm | Cần xác nhận | Nếu sai có thể thấy |
| --- | --- | --- |
| Hệ điều hành và tài nguyên | Linux được hỗ trợ; CPU/RAM/disk đủ cho vai trò node | Preflight báo thiếu tài nguyên, thành phần bị OOM hoặc đầy đĩa |
| Danh tính node | Hostname duy nhất, IP đúng interface, DNS/route đúng | Node không join được hoặc kubelet công bố sai địa chỉ |
| Container runtime | CRI runtime đang chạy; socket được cấu hình đúng | kubeadm không kết nối được runtime, Pod không tạo sandbox |
| Cấu hình kubelet | Đã cài kubelet tương thích và cấu hình cgroup driver phù hợp runtime | kubelet lỗi hoặc node `NotReady` |
| Kubernetes packages | Phiên bản kubeadm/kubelet/kubectl phù hợp chính sách version skew | Lỗi preflight hoặc hành vi không tương thích khi nâng cấp |
| Kernel và mạng | Module/sysctl cần thiết theo CNI, firewall/ports, forwarding, MTU | Pod networking hoặc Service networking không hoạt động |
| Swap | Cấu hình swap phải tương thích với phiên bản và cấu hình kubelet; lab thường tắt swap nếu chưa chủ động cấu hình hỗ trợ | Preflight/kubelet báo lỗi hoặc chính sách tài nguyên không như dự kiến |
| Đồng bộ thời gian | NTP hoặc dịch vụ đồng bộ giờ hoạt động | Xác thực TLS/certificate, log và điều tra lỗi khó khăn |
| Quản lý thay đổi | Quyền admin, phương án rollback, đường truy cập console | Mất truy cập khi đổi cấu hình mạng hoặc node |

### Các lệnh khảo sát cơ bản trên Linux

```bash
hostnamectl
ip -brief address
ip route
timedatectl
swapon --show
systemctl status containerd --no-pager
systemctl status kubelet --no-pager
```

Ví dụ dùng `containerd` làm runtime; nếu cluster sử dụng CRI-O thì thay bằng dịch vụ tương ứng. `kubelet` có thể chưa ở trạng thái hoạt động đầy đủ **trước** khi `kubeadm init/join` tạo cấu hình bootstrap. Điều cần kiểm tra là runtime và kubelet đã được cài đặt, cấu hình đúng và không có lỗi môi trường không thể khắc phục.

**Cgroup driver:** với môi trường sử dụng `systemd`, lựa chọn `systemd` cho cả kubelet và runtime thường là cấu hình phù hợp; sự bất đồng cgroup driver có thể làm kubelet/container runtime hoạt động không ổn định. Dùng tài liệu đúng phiên bản để xác định mặc định hiện tại và cách cấu hình, không dựa vào một file cấu hình sao chép từ phiên bản cũ.

**Tương thích phiên bản:** cài từ nguồn package chính thức/phù hợp của phiên bản Kubernetes định sử dụng; đọc **version skew policy** và release notes khi chọn version. Không nên nâng toàn bộ kubelet trên worker vượt trước control plane một cách tùy ý.

## 4. Luồng khởi tạo một cluster lab bằng kubeadm

Phần này minh họa **luồng triển khai**, không thay thế hướng dẫn cài package/CNI theo phiên bản thực tế. Giả sử một node control plane, một hoặc nhiều worker Linux đã chuẩn bị đủ tiền đề.

### Bước 1 — Khởi tạo control plane đầu tiên

Trên **node control plane**, chọn IP reachable của node và Pod CIDR theo thiết kế CNI. Thay các chuỗi `REPLACE_...` bằng giá trị thật trước khi chạy:

```bash
API_IP="REPLACE_WITH_CONTROL_PLANE_NODE_IP"
POD_CIDR="REPLACE_WITH_CNI_COMPATIBLE_POD_CIDR"

sudo kubeadm init \
  --apiserver-advertise-address="$API_IP" \
  --pod-network-cidr="$POD_CIDR"
```

Nếu thiết kế **HA hoặc dự định HA**, cần lên kế hoạch `--control-plane-endpoint` dùng DNS/load balancer ổn định và cấu hình phù hợp thay cho lệnh lab tối giản. Với cluster cần tính lặp lại/kiểm soát thay đổi, nên lưu cấu hình kubeadm bằng **file cấu hình có API version đúng với phiên bản kubeadm** rồi dùng `kubeadm init --config <file>`. Không nên chọn endpoint, CIDR hoặc certificate SAN bằng cách thử ngẫu nhiên trên cluster đang chạy.

Trong quá trình `init` tiêu chuẩn, kubeadm:

1. Kiểm tra điều kiện tiên quyết (preflight).
2. Tạo hoặc dùng các chứng chỉ/khóa cần thiết và kubeconfig cho thành phần điều khiển.
3. Ghi manifest static Pod của API server, controller manager, scheduler và local etcd nếu dùng topology này.
4. Để kubelet khởi chạy các thành phần control plane qua container runtime.
5. Thiết lập các bước bootstrap và addon cốt lõi tương ứng cấu hình, thường có CoreDNS và kube-proxy.
6. Trả hướng dẫn cấu hình truy cập `kubectl` và lệnh `kubeadm join` cho node khác.

**Không đăng công khai output nhạy cảm** của bước bootstrap. Lệnh join có thể chứa token; quy trình thêm control plane có thể dùng khóa phân phối certificate tạm thời. Các giá trị này là thông tin xác thực, cần bảo quản và giới hạn thời gian sử dụng.

### Bước 2 — Cấu hình quyền truy cập cluster

Trên control-plane node, file `/etc/kubernetes/admin.conf` thường chứa kubeconfig với quyền rất cao. Khi cần thao tác trực tiếp trên **máy lab tin cậy**, có thể cấu hình cho tài khoản hiện tại:

```bash
mkdir -p "$HOME/.kube"
sudo cp -i /etc/kubernetes/admin.conf "$HOME/.kube/config"
sudo chown "$(id -u):$(id -g)" "$HOME/.kube/config"
chmod 600 "$HOME/.kube/config"

kubectl cluster-info
kubectl get nodes -o wide
```

Lệnh `cp -i` yêu cầu xác nhận nếu `config` đã tồn tại, tránh ghi đè nhầm kubeconfig cá nhân. **Không dùng `admin.conf` như kubeconfig thông thường cho mọi developer, CI/CD hoặc máy không tin cậy.** Sau bootstrap, cấp danh tính và quyền RBAC tối thiểu cho từng nhóm/chức năng; bảo vệ và thu hồi thông tin truy cập khi cần.

### Bước 3 — Cài CNI được chọn

`kubeadm` không tự cài CNI. Sau bootstrap, cần cài một CNI **tương thích phiên bản cluster, Pod CIDR, hệ điều hành và yêu cầu NetworkPolicy/topology**. Cách cài có thể là manifest YAML, Helm chart hoặc operator chính thức của plugin; dùng hướng dẫn dành cho phiên bản CNI đang triển khai.

Trước khi CNI hoạt động, node có thể báo `NotReady` với dấu hiệu `NetworkPluginNotReady` hoặc `cni plugin not initialized`. CoreDNS cũng có thể ở `Pending` hoặc chưa hoạt động bình thường. Đây là tình trạng thường gặp của quá trình bootstrap dở dang, không đủ căn cứ kết luận API server hay scheduler hỏng.

Khi CNI đã sẵn sàng, quan sát:

```bash
kubectl get nodes -o wide
kubectl get pods -n kube-system -o wide
kubectl get daemonsets -n kube-system
```

**Kiểm tra NetworkPolicy riêng:** việc Kubernetes chấp nhận object `NetworkPolicy` không chứng minh chính sách được thực thi. Hãy kiểm tra khả năng enforcement của CNI và thử kết nối theo policy trong môi trường lab.

### Bước 4 — Cho worker tham gia cluster

Trên control-plane node, kubeadm có thể in lại câu lệnh join khi cần:

```bash
kubeadm token create --print-join-command
```

Kết quả có dạng (chỉ là **minh họa**, không phải thông tin xác thực dùng được):

```bash
sudo kubeadm join API_ENDPOINT:6443 \
  --token BOOTSTRAP_TOKEN \
  --discovery-token-ca-cert-hash sha256:CA_CERT_HASH
```

Thực thi lệnh join **thực tế** trên worker đã chuẩn bị kubelet/runtime và truy cập API endpoint. Giá trị `--discovery-token-ca-cert-hash` giúp worker xác thực danh tính CA của cluster trong quá trình discovery; không nên bỏ qua kiểm tra này để “chữa nhanh” lỗi kết nối.

Để thêm **control plane** vào topology HA còn cần cấu hình `--control-plane`, chia sẻ/chuyển giao chứng chỉ theo cách được kubeadm hỗ trợ và bảo đảm endpoint/etcd đã sẵn sàng. Quy trình và thông tin nhạy cảm khác với join worker, vì thế **không dùng lệnh worker join để suy diễn quy trình HA**.

### Bước 5 — Xác thực cluster bằng workload nhỏ

Trước tiên xác nhận các node là `Ready`, các Pod hệ thống tương ứng đang khỏe và API server sẵn sàng:

```bash
kubectl get nodes -o wide
kubectl get pods -A -o wide
kubectl get --raw='/readyz?verbose'
kubectl get services -A
```

Thực hành ứng dụng đơn giản trên cluster lab có node cho phép nhận workload:

```bash
kubectl create deployment kubeadm-smoke-test --image=nginx:1.27-alpine
kubectl rollout status deployment/kubeadm-smoke-test --timeout=120s
kubectl get pods -l app=kubeadm-smoke-test -o wide
kubectl delete deployment kubeadm-smoke-test
```

Nếu lab chỉ có **một control-plane node**, kubeadm thường đặt taint `node-role.kubernetes.io/control-plane:NoSchedule` để tránh các Pod ứng dụng thông thường. Pod smoke test có thể chờ scheduling cho đến khi có worker; **không tùy tiện gỡ taint control plane ở môi trường có yêu cầu phân tách workload**.

Kiểm tra sâu hơn khi cần: tạo Pod dùng DNS nội bộ, truy cập Service ClusterIP, thử kết nối Pod-to-Pod giữa các node, kiểm tra egress/ingress, và thử một PVC nếu đã triển khai CSI. Các phép thử này xác nhận nhiều tầng hơn việc `kubectl get nodes` chỉ hiển thị `Ready`.

## 5. Khi nào được xem là cluster “sẵn sàng”?

Nên định nghĩa **điều kiện chấp nhận** thay vì dừng ở thông báo `Your Kubernetes control-plane has initialized successfully!`.

| Tiêu chí | Cách xác nhận | Ý nghĩa |
| --- | --- | --- |
| API server | `kubectl cluster-info`, `/readyz` | Thành phần điều khiển tiếp nhận yêu cầu được |
| Node | `kubectl get nodes -o wide`, trạng thái `Ready` | Kubelet và các điều kiện node cơ bản đáp ứng |
| Hệ thống | `kubectl get pods -n kube-system -o wide` | CoreDNS, CNI, kube-proxy hoặc thành phần thay thế hoạt động theo thiết kế |
| Scheduling | Pod test được gán node, có thể `Running` | Scheduler và kubelet phối hợp thành công |
| DNS/Service | Pod phân giải được tên Service và gọi được ứng dụng đích | Luồng DNS và Service routing hoạt động |
| Mạng Pod | Pod giao tiếp theo mô hình CNI, bao gồm khác node nếu có | CNI, route/overlay và firewall không chặn ngoài ý muốn |
| Storage | Tạo PVC, gắn volume, đọc/ghi và thử phục hồi theo yêu cầu | CSI/StorageClass và hạ tầng volume đáp ứng |
| Bảo mật | RBAC tối thiểu, audit và chính sách cần thiết có hiệu lực | Tránh giữ nguyên quyền bootstrap không kiểm soát |
| Vận hành | Đã có cảnh báo, backup, quy trình nâng cấp/khôi phục | Cluster có thể tiếp tục vận hành sau ngày triển khai |

`Ready` là tín hiệu **cần**, nhưng không đủ để kết luận mọi thành phần ứng dụng, mạng, dữ liệu và an toàn vận hành đều đã sẵn sàng.

## 6. Trách nhiệm vận hành sau bootstrap

### 6.1. Duy trì phiên bản, hệ điều hành và node

Vòng đời cluster bao gồm vá kernel/OS, container runtime, kubelet, kubeadm, CNI/CSI, các addon và thành phần control plane. Với kubeadm, nâng cấp phải đi theo **đường nâng cấp được Kubernetes hỗ trợ** và version skew policy của phiên bản mục tiêu.

Luồng thay đổi có kiểm soát thường gồm:

1. Xem release notes, matrix tương thích addon/CNI/CSI, thay đổi API bị loại bỏ và chính sách version skew.
2. Kiểm tra sức khỏe cụm, capacity dự phòng và **backup etcd đã được kiểm thử** trước khi nâng cấp.
3. Nâng cấp các thành phần control plane theo thứ tự được hướng dẫn cho topology đang dùng, bảo vệ quorum và API endpoint.
4. Nâng từng worker có kế hoạch **cordon/drain** phù hợp, tuân thủ PodDisruptionBudget và điều kiện dữ liệu, cập nhật kubelet/runtime rồi đưa node trở lại phục vụ.
5. Xác nhận API, system pods, ứng dụng, Service/DNS/networking, lưu trữ và cảnh báo sau mỗi đợt.

`kubectl drain` có thể gây gián đoạn ứng dụng nếu thiếu replica, thiếu capacity hoặc cấu hình PodDisruptionBudget chưa phù hợp; cũng cần chú ý workload dùng local data, DaemonSet và Pod không do controller quản lý. Không coi `drain` hay `kubeadm upgrade` là thao tác vô hại có thể chạy hàng loạt mà không phân tích tác động.

### 6.2. etcd: sao lưu **trạng thái điều khiển**

etcd lưu dữ liệu về object Kubernetes và các thông tin trạng thái trọng yếu. Với cluster dùng etcd, phải có lịch **snapshot**, chính sách giữ bản sao, mã hóa/quản lý quyền truy cập và quy trình **khôi phục đã diễn tập**. Cách snapshot/restore phụ thuộc topology và phiên bản công cụ etcd; với external etcd, phải sao lưu đúng cụm etcd bên ngoài.

Đừng nhầm snapshot etcd với backup dữ liệu ứng dụng:

- **etcd backup** giúp khôi phục trạng thái tài nguyên Kubernetes trong API.
- **Backup volume/cơ sở dữ liệu ứng dụng** bảo vệ nội dung của hệ thống lưu trữ gắn cho Pod; dữ liệu này không tự xuất hiện trong snapshot etcd.
- **Chứng chỉ/PKI, cấu hình kubeadm, cấu hình CNI/CSI và bí mật phục hồi** có thể cần được bảo quản riêng để phục hồi cluster đúng cách.

Một kế hoạch disaster recovery tốt xác định **RPO** (mức mất dữ liệu tối đa chấp nhận) và **RTO** (thời gian phục hồi tối đa chấp nhận), thường xuyên thử khôi phục ở môi trường cô lập. Không nên chỉ kiểm tra “job backup đã chạy” mà bỏ qua khả năng **dùng được** bản backup.

### 6.3. Chứng chỉ, token và tài khoản

Cluster sử dụng nhiều chứng chỉ TLS để xác thực và mã hóa liên lạc giữa API server, kubelet, các thành phần control plane và etcd. Chứng chỉ có thời hạn; cần có cảnh báo trước khi hết hạn và quy trình gia hạn đúng phiên bản.

```bash
sudo kubeadm certs check-expiration
sudo kubeadm token list
```

Các lệnh trên giúp **kiểm tra** tình trạng nhưng không thay thế việc thiết kế quy trình gia hạn. `kubeadm certs renew` chỉ là một phần của kế hoạch; tùy thành phần và cách bootstrap có thể cần cập nhật kubeconfig, khởi động lại static Pod/thành phần, hoặc xử lý certificate được quản lý bên ngoài. Tránh tự động đổi chứng chỉ trên production khi chưa hiểu cơ chế reload và ảnh hưởng tới HA.

Ngoài ra, cần:

- Cấp tài khoản riêng qua cơ chế xác thực được tổ chức hỗ trợ, giới hạn quyền theo **RBAC** và namespace/role thực tế.
- Quản lý và luân chuyển bootstrap token; xóa token không còn cần thiết.
- Bảo vệ `/etc/kubernetes/pki` và kubeconfig chứa certificate/key, đặc biệt là `admin.conf`.
- Định nghĩa chính sách lưu trữ Kubernetes Secret và cân nhắc **encryption at rest**; nó không được bảo đảm chỉ bằng việc chạy `kubeadm init`.
- Dùng admission policy/Pod Security Admission, audit log và NetworkPolicy phù hợp với security baseline đã chọn.

### 6.4. Quan sát hệ thống và phản ứng sự cố

Các mức cần quan sát:

| Tầng | Tín hiệu nên theo dõi | Hệ quả nếu bỏ qua |
| --- | --- | --- |
| API/control plane | `/readyz`, lỗi request, độ trễ API, tình trạng scheduler/controller | Điều khiển và cập nhật workload bị đình trệ |
| etcd | Quorum, latency, dung lượng DB, I/O và kết quả snapshot | Mất tính sẵn sàng hoặc dữ liệu trạng thái |
| Node | `Ready`, CPU/memory/disk pressure, inode, kubelet/runtime | Pod bị evict, không khởi chạy hoặc Pending |
| CNI/CoreDNS/Service | Lỗi DNS, mất gói, độ trễ, agent CNI và policy | Ứng dụng không giao tiếp được dù Pod đang Running |
| Storage | PVC/PV, attach/mount failures, latency và dung lượng | Ứng dụng treo hoặc lỗi ghi dữ liệu |
| Workload | Replica mong muốn/thực tế, restart, readiness, latency, error rate | Không đạt SLO của dịch vụ |
| Bảo mật | Audit events, thay đổi RoleBinding/ClusterRoleBinding, chứng chỉ sắp hết hạn | Mất truy vết và gia tăng quyền ngoài dự kiến |

Hệ sinh thái quan sát có thể dùng metrics-server cho chỉ số tài nguyên cơ bản; hệ thống metrics, log và tracing tập trung dùng các công cụ được chọn theo hạ tầng. **metrics-server không thay thế hệ thống monitoring/alerting dài hạn**.

### 6.5. Mở rộng và quản lý năng lực

`kubeadm` giúp đưa node tham gia cluster nhưng **không tự tạo máy ảo**, không phải công cụ autoscaling node và không bảo đảm Pod luôn được lập lịch. Khi mở rộng, cần phối hợp:

- **HPA** điều chỉnh replica mong muốn của ứng dụng dựa trên metric.
- **Scheduler** gán từng Pod vào node thỏa resource requests và ràng buộc.
- **Node autoscaler/provisioner** (nếu có) yêu cầu thêm hoặc giảm năng lực máy theo chính sách.
- **Người vận hành** bảo đảm CPU/RAM, zone, quota, volume, networking và ngân sách đủ đáp ứng yêu cầu thực tế.

Nếu thêm máy bằng công cụ khác, worker vẫn cần được chuẩn bị kubelet/runtime và đăng ký vào cluster đúng cách. Nếu giảm máy, cần tính toán drain và tác động lên stateful workload trước khi loại node.

## 7. Phân chia trách nhiệm theo đối tượng vận hành

Đối với mô hình **kubeadm self-managed**, tổ chức sở hữu nhiều trách nhiệm mà ở Kubernetes managed service có thể thuộc nhà cung cấp. Bảng là **gợi ý phân vai**, không phải quy định cố định của Kubernetes.

| Hạng mục | Nhóm platform/cluster cần chịu trách nhiệm | Nhóm ứng dụng cần phối hợp |
| --- | --- | --- |
| Hạ tầng, node, OS, runtime | Provisioning, vá lỗi, cấu hình kubelet, capacity | Khai báo resource requests/limits và yêu cầu hiệu năng |
| Control plane và etcd | Availability, certificate, backup/restore, upgrade | Kiểm tra ứng dụng sau nâng cấp; không phụ thuộc API deprecated |
| Mạng và truy cập | CNI, DNS/Service, firewall, Ingress/LB, policy baseline | Khai báo Service/Ingress/Gateway và luồng mạng cần thiết |
| Lưu trữ | CSI, StorageClass, volume lifecycle và giải pháp bảo vệ dữ liệu | Chọn chế độ ghi/đọc, kế hoạch backup dữ liệu ứng dụng |
| Bảo mật | Authn/Authz nền tảng, RBAC, audit, admission và secrets policy | Quyền tối thiểu, image nguồn tin cậy, secret handling trong app |
| SLO và sự cố | Sức khỏe cluster, tài nguyên, quá trình recovery | Readiness/liveness, replica, rollout, rollback và kiểm thử chức năng |

Trách nhiệm có thể thuê ngoài một phần, nhưng phải **có chủ sở hữu rõ ràng**. Ví dụ nhà cung cấp hạ tầng chịu trách nhiệm VM nhưng tổ chức vẫn tự quản lý kubeadm control plane; hoặc nhóm platform quản lý CNI còn nhóm ứng dụng chịu trách nhiệm cấu hình NetworkPolicy riêng trong namespace.

## 8. Những lỗi thường gặp khi tạo cụm bằng kubeadm

Đọc thông báo lỗi **trước khi** thực hiện thay đổi. Nên ưu tiên lệnh kiểm tra, đặc biệt trong môi trường đã có workload:

```bash
kubectl get nodes -o wide
kubectl get pods -n kube-system -o wide
kubectl get events -A --sort-by=.metadata.creationTimestamp
kubectl describe node NODE_NAME

sudo journalctl -u kubelet -n 100 --no-pager
sudo crictl ps -a
```

`crictl` phải trỏ đúng runtime endpoint nếu máy có nhiều socket CRI. Lệnh `kubectl` chỉ hoạt động sau khi kubeconfig và API endpoint đã được cấu hình đúng; khi API server chưa lên, kiểm tra kubelet/static Pod và runtime trên control-plane node trước.

| Triệu chứng | Giả thuyết đầu tiên | Hướng xác minh |
| --- | --- | --- |
| `kubeadm init` báo lỗi preflight | Runtime/CRI, port, swap, phiên bản, tài nguyên hoặc cấu hình host | Đọc toàn bộ preflight output; kiểm tra kubelet/runtime và cấu hình host |
| API server không reachable | Endpoint/DNS/LB/route/firewall hoặc API server chưa chạy | Kết nối tới `:6443`, static Pod, log kubelet và runtime |
| Worker `kubeadm join` thất bại | Token hết hạn, hash CA sai, kết nối API lỗi hoặc node đã có cấu hình cũ | Kiểm tra thời hạn token, CA pinning, DNS/IP, TLS và trạng thái máy |
| Node `NotReady` sau `init/join` | CNI chưa sẵn sàng, kubelet/runtime lỗi, node pressure | `kubectl describe node`, kubelet logs, Pod CNI trong `kube-system` |
| CoreDNS `Pending` | Thiếu CNI, không có node được phép nhận Pod hoặc thiếu capacity | `kubectl describe pod`, scheduling events, taints/resource requests |
| Pod `ContainerCreating` kéo dài | CNI sandbox, image, mount volume, runtime | `kubectl describe pod` và log runtime/kubelet |
| Pod `Pending` chưa có `spec.nodeName` | Scheduler chưa tìm được node thỏa affinity/taint/resources/topology | `FailedScheduling`, requests, labels, taints và storage topology |
| Pod chạy nhưng không phân giải DNS | CoreDNS, `kube-dns` Service, kết nối Pod/Service, policy | Pod CoreDNS, endpoint và đường mạng đến DNS Service |
| Service `LoadBalancer` ở `Pending` | Chưa có controller/provider thực hiện cấp external LB | Kiểm tra cloud-controller-manager hoặc triển khai LB cho bare metal |
| PVC không bind được | Thiếu CSI/provisioner/StorageClass hoặc topology không phù hợp | `kubectl describe pvc`, event, CSI controller và storage backend |
| Lỗi `x509: certificate has expired` | Chứng chỉ hết hạn hoặc đồng hồ sai | `kubeadm certs check-expiration`, đồng bộ thời gian, phạm vi cert bị ảnh hưởng |

**Không nên dùng `kubeadm reset` như bước chẩn đoán đầu tiên.** Đây là thao tác có thể phá cấu hình kubeadm trên node, không tự dọn đầy đủ mọi thành phần CNI/firewall và có thể làm gián đoạn cụm. Việc reset hoặc thay node phải thuộc quy trình có sao lưu, hiểu rõ vai trò node và tình trạng etcd.

### Ví dụ phân tích lỗi: node Ready nhưng workload vẫn không chạy

Giả sử control plane báo Ready, CoreDNS hoạt động, nhưng Deployment đầu tiên vẫn `Pending`. Có thể:

1. Cluster chỉ có control-plane node với taint `NoSchedule`; workload thông thường không có toleration tương ứng.
2. Worker chưa join thành công, chưa `Ready` hoặc không đủ tài nguyên được yêu cầu.
3. Pod có `nodeSelector`/node affinity trỏ đến nhãn không có thật.
4. PVC của Pod có ràng buộc storage topology mà các node sẵn có không đáp ứng.

Lúc này **không nên mặc định cài lại cluster**. Dùng `kubectl describe pod` để đọc `Events / FailedScheduling`, rồi điều chỉnh thành phần gây ra ràng buộc sai hoặc bổ sung worker/capacity hợp lệ.

## 9. Checklist bàn giao cluster sau khi tạo

Một cluster được coi là **đủ điều kiện bàn giao vận hành** khi có bằng chứng cho các mục sau (điều chỉnh theo quy mô và mức độ quan trọng):

- [ ] Ghi nhận topology, phiên bản, API endpoint/DNS, Pod CIDR, Service CIDR, CNI, CSI và chính sách phân vùng node.
- [ ] Kiểm tra health của API server, etcd/quorum, control plane, kubelet, hệ thống DNS và Pod/Service networking.
- [ ] Có ít nhất một bài smoke test có thể tái chạy để xác nhận Pod, Service, DNS và (nếu dùng) volume.
- [ ] Tài khoản, RBAC, kubeconfig, certificates, bootstrap token và secret được bàn giao an toàn, có chủ sở hữu rõ ràng.
- [ ] Thiết lập monitoring/alerting, log/audit, tiêu chí SLO và đầu mối ứng cứu.
- [ ] Có backup etcd và dữ liệu ứng dụng theo yêu cầu; đã thử restore và ghi nhận RPO/RTO.
- [ ] Tài liệu hóa quy trình nâng cấp, rollback/thay node, xử lý chứng chỉ hết hạn và diễn tập sự cố.
- [ ] Có capacity dự phòng, chính sách thay đổi, lịch bảo trì và trách nhiệm phân công cho platform/app.

## Tổng kết

`kubeadm` giúp **khởi tạo và kết nạp node** để Kubernetes có một control plane và các thành phần cốt lõi, nhưng hành trình vận hành bắt đầu ngay sau bootstrap. Để Pod, Deployment và Service hoạt động ổn định, cluster còn cần runtime, CNI, DNS, CSI, endpoint API, hạ tầng node, tài nguyên và cấu hình bảo mật phù hợp.

Chọn đúng topology, dải địa chỉ, endpoint và ranh giới trách nhiệm từ đầu giúp hệ thống dễ bảo trì hơn. Sau đó, **monitoring, backup/restore, quản lý chứng chỉ, nâng cấp có kiểm soát, phân quyền và thử nghiệm phục hồi** là công việc liên tục nhằm giữ cluster gần trạng thái mong muốn và giảm rủi ro khi triển khai hoặc khắc phục sự cố workload.
