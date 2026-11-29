# Kiểm tra kubelet, runtime và chứng chỉ của node

## 1. Mục tiêu và bối cảnh vận hành

Một node Kubernetes chỉ có thể tiếp nhận và duy trì workload ổn định khi **kubelet**, **container runtime** và **đường xác thực đến API server** hoạt động phù hợp. Khi node chuyển sang `NotReady` hoặc `Unknown`, Pod không khởi tạo được, image không kéo được, hay lệnh `kubectl logs/exec` gặp lỗi, cần xác định thành phần nào hỏng trước khi thực hiện thao tác khôi phục.

Sau bài học, bạn có thể:

- Đọc trạng thái node, `NodeCondition`, sự kiện và dấu hiệu từ Node Lease để xác định phạm vi sự cố.
- Kiểm tra tiến trình kubelet, cấu hình liên quan và log trên máy Linux dùng `systemd`.
- Kiểm tra container runtime qua giao diện **CRI**, phân biệt lỗi runtime, kubelet, CNI và registry.
- Nhận biết **chứng chỉ client của kubelet**, **chứng chỉ serving của kubelet** và chứng chỉ của control plane; xác định thời hạn, cơ chế xoay vòng và CSR.
- Thực hiện xử lý an toàn, theo dõi khôi phục và tránh thay đổi có thể làm gián đoạn workload không cần thiết.

**Phạm vi minh họa:** cluster Kubernetes dùng Linux node, `systemd`, containerd và có thể được khởi tạo bằng **kubeadm**. Đường dẫn, tên dịch vụ, quyền SSH và cách quản lý chứng chỉ có thể khác ở cluster managed, node image tùy biến hoặc runtime CRI-O. Luôn kiểm tra cấu hình thực tế trước khi dùng lệnh mẫu.

## 2. Kubelet, CRI và API server phối hợp thế nào?

Kubelet là agent chạy trên từng node. Nó nhận PodSpec do API server cung cấp, yêu cầu runtime tạo và quản lý Pod/container, chạy các probe, theo dõi tài nguyên và cập nhật trạng thái node/Pod lên API server. Runtime (chẳng hạn containerd hoặc CRI-O) thực thi vòng đời container thông qua **Container Runtime Interface — CRI**. Hạ tầng mạng Pod thường còn phụ thuộc plugin **CNI**.

~~~mermaid
flowchart TD
    A["API server: PodSpec, Node, CSR"] -->|"watch / đăng ký / cập nhật trạng thái"| B["kubelet trên node"]
    B -->|"CRI qua Unix socket"| C["container runtime"]
    C --> D["Pod sandbox và containers"]
    C --> E["CNI plugin: cấu hình mạng Pod"]
    B -->|"TLS client"| A
    F["kubectl logs / exec / port-forward"] -->|"API server chuyển tiếp theo cơ chế tương ứng"| B
~~~

Các đường kết nối quan trọng:

| Đường kết nối | Chức năng | Dấu hiệu khi lỗi |
| --- | --- | --- |
| **kubelet → API server** | Đăng ký node, watch Pod, báo trạng thái, gửi CSR. | Node `Unknown/NotReady`, lỗi `x509`, `Unauthorized`, `connection refused`, `timeout` trong log kubelet. |
| **kubelet → CRI socket** | Tạo sandbox/container, lấy trạng thái runtime. | `container runtime is down`, `container runtime not ready`, socket không truy cập được. |
| **runtime → registry** | Kéo image và xác minh TLS/credentials. | `ImagePullBackOff`, `ErrImagePull`, lỗi DNS/TLS/auth của registry. |
| **runtime/CNI → mạng Pod** | Thiết lập network namespace, interface, route cho Pod. | `NetworkPluginNotReady`, `FailedCreatePodSandBox`, plugin CNI thiếu/lỗi. |
| **API server → kubelet** | Phục vụ các thao tác tương tác node, phụ thuộc cấu hình và đường mạng. | `kubectl logs`, `exec` hoặc metric node có thể lỗi dù container vẫn chạy. |

Một số triệu chứng có thể xuất phát từ nhiều lớp. Chẳng hạn, `kubectl logs` thất bại có thể do kubelet ngừng chạy, chứng chỉ serving, kubelet authorization hoặc firewall; không nên kết luận do runtime chỉ từ một thông báo lỗi.

## 3. Quan sát từ control plane trước khi vào node

Thực hiện các lệnh sau từ máy có `kubectl` và quyền phù hợp. Thay `<node>` bằng tên node thực tế.

~~~bash
kubectl get nodes -o wide
kubectl describe node <node>
kubectl get node <node> -o jsonpath='{.status.conditions}'
kubectl get node <node> -o jsonpath='{.status.nodeInfo.containerRuntimeVersion}{"\n"}'
kubectl get pods -A --field-selector spec.nodeName=<node> -o wide
kubectl -n kube-node-lease get lease <node> -o yaml
kubectl get events -A --sort-by=.lastTimestamp
~~~

Những tín hiệu cần đọc cùng nhau:

- **Ready=True:** kubelet đang báo node đủ điều kiện theo cách Kubernetes đánh giá; không bảo đảm mọi ứng dụng đều khỏe.
- **Ready=False:** kubelet đã báo node chưa sẵn sàng, có thể do runtime, network plugin hoặc điều kiện hệ thống.
- **Ready=Unknown:** controller không nhận được cập nhật trạng thái/heartbeat trong khoảng cho phép; thường cần kiểm tra khả năng liên lạc, kubelet và node. Không suy ngay rằng máy đã tắt.
- **MemoryPressure, DiskPressure, PIDPressure:** vấn đề tài nguyên có thể ảnh hưởng đến scheduling, eviction hoặc khả năng chạy container.
- **NetworkUnavailable:** được cập nhật tùy network provider/CNI, không phải mọi cluster đều dùng cùng cách.
- **Node Lease:** đối tượng trong namespace `kube-node-lease`, có `spec.renewTime`; giúp quan sát heartbeat nhẹ. Node Lease không thay thế hoàn toàn việc đọc `NodeCondition`.

**Ví dụ suy luận:** nếu `Lease.renewTime` dừng cập nhật, `Ready=Unknown`, ứng dụng đã chạy từ trước vẫn xử lý request nhưng không tạo Pod mới được, cần ưu tiên kiểm tra kết nối và kubelet. Nếu Lease vẫn cập nhật còn `Ready=False` kèm thông báo `container runtime network not ready`, kiểm tra CRI/CNI trước.

Khi đánh giá tác động, xem Pod trên node lỗi có thuộc Deployment, StatefulSet, DaemonSet hoặc Job hay không; kiểm tra replica available, Service endpoints, PDB và dung lượng node còn lại. Node `NotReady` có thể làm giảm endpoint phục vụ hoặc dẫn tới thay thế Pod theo chính sách controller và taint/eviction hiện hành.

## 4. Kiểm tra dịch vụ kubelet trên Linux node

Cần quyền vào node và quyền đọc system logs. Với node dùng `systemd`:

~~~bash
sudo systemctl status kubelet --no-pager -l
sudo systemctl is-active kubelet
sudo journalctl -u kubelet --since "30 minutes ago" --no-pager
sudo systemctl cat kubelet
sudo ss -lntp
~~~

Hãy đối chiếu **thời điểm kubelet đổi trạng thái**, log lỗi đầu tiên và thời điểm node mất heartbeat. Một tiến trình đang `active` không bảo đảm nó kết nối được API server hoặc CRI; log là bằng chứng quan trọng hơn trạng thái process riêng lẻ.

Các nhóm thông báo thường gặp:

| Thông báo trong log kubelet | Cách diễn giải ban đầu | Hướng kiểm tra tiếp |
| --- | --- | --- |
| `failed to run Kubelet`, `failed to load kubelet config` | Không đọc được cấu hình hoặc tham số khởi động không hợp lệ. | Unit/drop-in, đường dẫn config, quyền tệp, cờ command line. |
| `container runtime is down`, `CRI ... unavailable` | Không kết nối được runtime hoặc runtime chưa đủ điều kiện. | Dịch vụ containerd/CRI-O, Unix socket, `crictl info`, log runtime. |
| `NetworkPluginNotReady` | CNI hoặc mạng Pod chưa sẵn sàng. | Runtime status, CNI config/binary, DaemonSet của plugin mạng, event Pod. |
| `x509: certificate has expired or is not yet valid` | Lỗi thời gian/chứng chỉ trên một kết nối TLS. | Đồng hồ node, chứng chỉ liên quan, endpoint TLS và CA tin cậy. |
| `certificate signed by unknown authority` | Chuỗi CA không được bên kết nối tin cậy. | CA và server endpoint; tránh tắt TLS verification. |
| `Unauthorized` hoặc `Forbidden` | Vấn đề authentication/authorization, không nhất thiết do chứng chỉ hết hạn. | Danh tính kubelet, Node authorizer, RBAC, cấu hình cluster. |
| `failed to register node` | Kubelet không đăng ký/cập nhật Node được. | API server URL, DNS/routing, TLS, chứng thực và quyền. |
| `eviction manager` liên quan `DiskPressure` | Dung lượng đĩa/inode đang chạm ngưỡng. | `df -h`, `df -i`, log eviction, thư mục image/log. |

Trong cài đặt kubeadm, thường thấy cấu hình kubelet tại `/var/lib/kubelet/config.yaml`, kubeconfig tại `/etc/kubernetes/kubelet.conf` và tham số systemd/drop-in của kubelet. Có thể kiểm tra các trường không bí mật:

~~~bash
sudo grep -E '^(rotateCertificates|serverTLSBootstrap|cgroupDriver|containerRuntimeEndpoint):' /var/lib/kubelet/config.yaml
sudo grep -E '^[[:space:]]*(server:|certificate-authority:|client-certificate:)' /etc/kubernetes/kubelet.conf
sudo systemctl show kubelet -p ExecStart -p EnvironmentFiles
~~~

Đường dẫn trên **không phải chuẩn áp dụng cho mọi distribution**. Kubeconfig có thể chứa dữ liệu chứng chỉ/khóa mã hóa dạng base64; không chia sẻ toàn bộ file hoặc private key lên ticket/chat. Xác định cấu hình qua cơ chế được bản phân phối của cluster hỗ trợ.

## 5. Kiểm tra container runtime và CRI

Kiểm tra tên dịch vụ và Unix socket thực tế trước khi chạy lệnh. Với **containerd**, ví dụ:

~~~bash
sudo systemctl status containerd --no-pager -l
sudo journalctl -u containerd --since "30 minutes ago" --no-pager
sudo ls -l /run/containerd/containerd.sock
sudo crictl --runtime-endpoint unix:///run/containerd/containerd.sock info
sudo crictl --runtime-endpoint unix:///run/containerd/containerd.sock pods
sudo crictl --runtime-endpoint unix:///run/containerd/containerd.sock ps -a
sudo crictl --runtime-endpoint unix:///run/containerd/containerd.sock images
~~~

Với **CRI-O**, tên service thường là `crio`, còn socket thường là `/var/run/crio/crio.sock`; phải kiểm tra cấu hình kubelet thực tế. `crictl` là công cụ chẩn đoán CRI phù hợp để xác minh góc nhìn của kubelet. Công cụ `ctr` của containerd là giao diện cấp thấp của containerd, không hoàn toàn tương đương với CRI; nếu cần đối chiếu trạng thái Kubernetes Pod, nên bắt đầu bằng `crictl`.

Nếu container có ID cụ thể:

~~~bash
sudo crictl --runtime-endpoint unix:///run/containerd/containerd.sock inspect <container-id>
sudo crictl --runtime-endpoint unix:///run/containerd/containerd.sock logs <container-id>
sudo crictl --runtime-endpoint unix:///run/containerd/containerd.sock stats
~~~

Đọc các trường `RuntimeReady` và `NetworkReady` trong kết quả `crictl info` cùng log runtime. Một runtime service `active` vẫn có thể trả `NetworkReady=false` nếu CNI chưa được cài đúng hoặc mất cấu hình.

Các bước xác minh thường dùng:

1. **Socket có tồn tại và truy cập được?** Sai đường dẫn CRI endpoint hoặc quyền socket làm kubelet mất khả năng liên lạc với runtime.
2. **Runtime có khỏe không?** Nếu service liên tục crash, đọc log và xem bản cập nhật package/config gần đây.
3. **CNI có sẵn và nhất quán không?** Kiểm tra Pod DaemonSet mạng qua `kubectl`, event `FailedCreatePodSandBox`; trên node kiểm tra các thư mục CNI thực tế mà runtime dùng.
4. **Có đủ disk/inode và tài nguyên không?** Lỗi image unpack và tạo sandbox có thể bắt nguồn từ thiếu dung lượng.

~~~bash
df -h
df -i
sudo journalctl -u kubelet --since "15 minutes ago" --no-pager
sudo journalctl -u containerd --since "15 minutes ago" --no-pager
~~~

Lỗi image pull thường cần kiểm tra registry URL, DNS, TLS của **registry**, `imagePullSecrets`, quota và quyền truy cập mạng. Chứng chỉ TLS của registry là một vấn đề riêng với chứng chỉ client của kubelet dùng để truy cập API server.

**Không xóa thủ công** `/var/lib/containerd`, `/var/lib/kubelet` hoặc thư mục CNI như một bước “reset” phổ quát. Các thư mục đó giữ trạng thái runtime, Pod và volume; xóa có thể gây gián đoạn và mất khả năng chẩn đoán.

## 6. Ba nhóm chứng chỉ cần phân biệt

Kubernetes dựa trên TLS và danh tính X.509 ở nhiều đường giao tiếp khác nhau. Với phạm vi node:

| Nhóm chứng chỉ | Được dùng ở đâu? | Lưu ý vận hành |
| --- | --- | --- |
| **Kubelet client certificate** | Kubelet chứng thực với API server. | Thường có danh tính `CN=system:node:<node-name>`, `O=system:nodes`; có thể được xoay vòng tự động qua CSR khi cấu hình phù hợp. |
| **Kubelet serving certificate** | Kubelet tiếp nhận các kết nối HTTPS đến endpoint của chính kubelet, thường cổng 10250. | Có thể do kubelet tự tạo/self-signed hoặc được cấp qua CSR tùy cấu hình; cách xác thực của client và việc phê duyệt CSR phụ thuộc cluster. |
| **Chứng chỉ control plane** | API server, etcd và kết nối giữa các thành phần control plane. | Cơ chế cấp/gia hạn khác chứng chỉ kubelet; không dùng quy trình gia hạn control plane để tự kết luận đã sửa được kubelet client certificate. |

Ngoài ra còn có **CA tin cậy của cluster**, chứng chỉ giữa API server và các thành phần khác, cũng như CA của private registry. Một thông báo `x509` phải được gắn với **đích kết nối và vai trò client/server** trước khi xác định certificate nào có vấn đề.

### 6.1. Kiểm tra chứng chỉ client của kubelet

Trên node dùng kubeadm với xoay vòng client certificate, đường dẫn phổ biến là:

~~~bash
sudo ls -l /var/lib/kubelet/pki/kubelet-client-current.pem
sudo openssl x509 \
  -in /var/lib/kubelet/pki/kubelet-client-current.pem \
  -noout -subject -issuer -dates
timedatectl status
~~~

Đối chiếu:

- **Subject:** `system:node:<node-name>` có khớp tên node thực không? Sai tên có thể gây lỗi xác thực/ủy quyền.
- **Issuer:** có thuộc hệ CA được API server tin cậy không?
- **notBefore / notAfter:** thời điểm hiện tại theo UTC có nằm trong khoảng hợp lệ không?
- **Đồng hồ hệ thống:** lệch thời gian khiến chứng chỉ còn hiệu lực trông như `not yet valid` hoặc hết hạn.
- **Symlink:** `kubelet-client-current.pem` có trỏ tới chứng chỉ tồn tại và mới không? Đừng tự sửa symlink khi chưa xác định quy trình bootstrap/rotation của bản phân phối.

Nếu dùng chứng chỉ nhúng trong kubeconfig hoặc đường dẫn khác, hãy xác minh qua cấu hình kubelet; không coi việc thiếu `kubelet-client-current.pem` là bằng chứng chắc chắn kubelet thiếu chứng chỉ.

### 6.2. Kiểm tra CertificateSigningRequest (CSR)

Từ máy quản trị cluster:

~~~bash
kubectl get csr
kubectl describe csr <csr-name>
kubectl get csr <csr-name> -o yaml
~~~

Các trường cần chú ý gồm `spec.signerName`, `spec.username`, `spec.groups`, `spec.request` (CSR mã hóa), điều kiện `Approved`, `Denied`, `Failed` và chứng chỉ đã được phát hành hay chưa.

Hai signer thường gặp:

- `kubernetes.io/kube-apiserver-client-kubelet`: cấp **client certificate** cho kubelet truy cập API server.
- `kubernetes.io/kubelet-serving`: cấp **serving certificate** cho kubelet; phê duyệt CSR loại này thường cần chính sách/kiểm chứng riêng và không nên giả định cluster tự động approve.

`rotateCertificates: true` trong KubeletConfiguration cho phép kubelet yêu cầu xoay vòng **client** certificate khi cơ chế cấp phát được cấu hình. `serverTLSBootstrap: true` kích hoạt luồng yêu cầu **serving** certificate; việc cấp chứng chỉ còn phụ thuộc signer/approver và chính sách cluster. Các CSR `Pending` có thể chỉ ra approval workflow thiếu hoặc CSR không hợp lệ.

**Không phê duyệt hàng loạt CSR Pending.** Trước khi dùng quyền approve, cần xác thực người yêu cầu, signer, danh tính, SAN/IP/DNS, quan hệ với node và chính sách PKI. Phê duyệt nhầm CSR có thể cấp chứng chỉ cho danh tính không được phép.

### 6.3. Phân biệt quy trình kubeadm với chứng chỉ kubelet

Trên control plane được quản lý bằng kubeadm, lệnh:

~~~bash
sudo kubeadm certs check-expiration
~~~

có thể kiểm tra các chứng chỉ mà kubeadm quản lý ở control plane; **không phải báo cáo đầy đủ cho mọi chứng chỉ kubelet trên worker node**, cũng không kiểm chứng được mọi PKI bên ngoài. Lệnh `kubeadm certs renew` thuộc quy trình quản lý chứng chỉ control plane và chỉ dùng sau khi nắm rõ phương pháp triển khai, tác động và hướng dẫn tương ứng. Không dùng `kubeadm certs renew all` như cách sửa chung cho node `NotReady`.

## 7. Chẩn đoán theo triệu chứng

| Triệu chứng | Ưu tiên xác minh | Tránh kết luận quá sớm |
| --- | --- | --- |
| Node `Unknown`, Lease cũ, kubelet `inactive` | Process/service, journal, tài nguyên máy, boot hoặc node outage. | “Hết hạn chứng chỉ” chỉ vì heartbeat mất. |
| Node `Unknown`, kubelet chạy nhưng log kết nối timeout | Node → API server: DNS, route, firewall, LB, API server sức khỏe. | Restart runtime khi kết nối API server mới là vấn đề. |
| Node `NotReady`, `ContainerRuntimeNotReady` | CRI endpoint, service/runtime logs, socket, disk. | Xóa state runtime để “làm sạch”. |
| `NetworkPluginNotReady`, sandbox tạo thất bại | CNI DaemonSet, network config, plugin binary, runtime network status. | Cấp lại chứng chỉ kubelet khi CRI thông báo lỗi mạng. |
| `x509: certificate has expired or is not yet valid` trong log kubelet khi gọi API server | Thời gian node, cert kubelet client, CA, URL/hostname và log TLS. | Gia hạn mọi chứng chỉ control plane mà không xác định cert lỗi. |
| CSR kubelet client Pending sau khi cert gần/hết hạn | Phê duyệt CSR theo chính sách, bootstrap/rotation, controller manager signer. | Approve không kiểm tra danh tính. |
| `kubectl logs` hoặc `exec` lỗi TLS tới kubelet | Serving certificate, đường API server → kubelet:10250, authorization và mạng. | Kết luận Pod container đã dừng. |
| Pod `ImagePullBackOff` trên một node | Registry DNS/TLS/auth, runtime logs, imagePullSecrets, node egress. | Đổ lỗi cho kubelet client certificate của API server. |
| `DiskPressure`, nhiều image/log | Disk/inode, kubelet eviction, chính sách garbage collection. | Xóa trực tiếp thư mục quản lý của runtime/kubelet. |

Đọc thông báo có **ngữ cảnh trước/sau**, thời gian và endpoint kết nối. Cùng một chuỗi lỗi TLS có thể xuất phát từ API server, private registry, proxy hoặc webhook bên ngoài.

## 8. Quy trình xử lý an toàn trên node đang phục vụ traffic

Trước khi thay đổi trên node production, xác định replica available, khả năng chuyển Pod sang node khác và PodDisruptionBudget. Với node đã mất heartbeat, khả năng `drain` thành công có thể bị giới hạn; đừng ép xóa Pod và volume nếu chưa đánh giá ảnh hưởng, đặc biệt với StatefulSet.

### Bước 1 — Khoanh vùng

~~~bash
kubectl get node <node> -o wide
kubectl describe node <node>
kubectl get pods -A --field-selector spec.nodeName=<node> -o wide
kubectl get pdb -A
kubectl -n kube-node-lease get lease <node>
~~~

Nếu có nhiều node cùng lỗi, xem xét nguyên nhân chung: API server, LB, DNS, CNI, PKI hoặc thay đổi cấu hình tập trung.

### Bước 2 — Thu thập bằng chứng trước khi khôi phục

Lưu mốc thời gian sự cố, log kubelet/runtime, trạng thái `systemd`, `crictl info`, lỗi CSR và các thay đổi vừa triển khai. Tránh công khai thông tin nhạy cảm trong kubeconfig, chứng chỉ private key, bootstrap token hoặc secrets của registry.

### Bước 3 — Chỉ sửa nguyên nhân đã xác định

- **Kubelet không chạy:** sửa cấu hình hoặc phụ thuộc bị lỗi, sau đó có thể chạy `sudo systemctl restart kubelet` nếu quy trình vận hành cho phép. Restart kubelet thường không tự dừng mọi container đang chạy khi runtime vẫn hoạt động, nhưng tạm gián đoạn quản lý/trạng thái Pod là điều có thể xảy ra.
- **Runtime không khỏe:** xử lý lỗi cấu hình, ổ đĩa hoặc binary; cân nhắc mức ảnh hưởng trước khi restart `containerd`/`crio` vì hành vi ảnh hưởng Pod phụ thuộc runtime và thiết lập.
- **Thiếu kết nối API server:** khôi phục DNS, routing, firewall/LB hoặc endpoint cấu hình; chứng chỉ còn hạn không giúp được khi đường mạng đứt.
- **Chứng chỉ client có vấn đề:** kiểm tra bootstrap kubeconfig, rotation, CSR và approver theo tài liệu cluster; thực hiện quy trình cấp lại đúng nguồn quản lý.
- **CNI chưa sẵn sàng:** kiểm tra agent mạng, config và quyền trên node; sau sửa phải xác minh sandbox mới được tạo và Pod trở lại Ready.

Nếu node còn `Ready` nhưng cần bảo trì có chủ đích, phương án thường dùng là:

~~~bash
kubectl cordon <node>
# Kiểm tra PDB, replica và dung lượng node khác trước khi drain
kubectl drain <node> --ignore-daemonsets
# Sau khi bảo trì và đã kiểm chứng node khỏe
kubectl uncordon <node>
~~~

`drain` có thể bị PDB chặn, bị Pod dùng local storage cản trở, hoặc cần xử lý Pod không được controller quản lý. **Không thêm tùy chọn force, xóa dữ liệu local hoặc bỏ qua eviction một cách máy móc.** Với node đã `NotReady`, cần xét khả năng bảo vệ dữ liệu và tình trạng thực tế của VM/máy trước khi thực hiện thay thế.

### Bước 4 — Xác minh hồi phục từ ba lớp

~~~bash
# Control plane
kubectl get nodes -o wide
kubectl describe node <node>
kubectl -n kube-node-lease get lease <node> -o yaml
kubectl get pods -A --field-selector spec.nodeName=<node> -o wide

# Trên node
sudo systemctl is-active kubelet
sudo systemctl is-active containerd
sudo crictl --runtime-endpoint unix:///run/containerd/containerd.sock info
sudo journalctl -u kubelet --since "10 minutes ago" --no-pager
~~~

Chỉ coi sự cố đã xử lý khi node duy trì `Ready=True`, Lease tiếp tục cập nhật, runtime/CNI ổn định, Pod có thể tạo mới và trở thành Ready, không còn lỗi chứng chỉ/kết nối lặp lại. Với workload thực tế, kiểm chứng thêm endpoint Service, tỷ lệ 5xx, latency và luồng request/queue.

## 9. Thực hành: điều tra một node chuyển sang NotReady

**Bối cảnh:** trong cluster chạy API qua Deployment 3 replicas, một node `worker-b` chuyển `NotReady` sau khi cập nhật cấu hình runtime. Một Pod ở node đó không nhận traffic, Pod thay thế đang Pending.

**Đầu bài:** tìm bằng chứng đủ để phân biệt ba giả thuyết: (a) kubelet không chạy, (b) CRI socket không đúng/không sẵn sàng, (c) chứng chỉ kubelet client không hợp lệ.

Thực hiện theo chu trình:

1. Từ control plane, chụp `kubectl describe node worker-b`, sự kiện và `Lease`; xác định `Ready=False` hay `Ready=Unknown`.
2. Trên node, kiểm tra `systemctl status kubelet` và 30 phút log; tìm lỗi đầu tiên trùng mốc cập nhật.
3. Kiểm tra `systemctl status containerd`, đường socket đang được kubelet cấu hình và `crictl info`; so sánh `RuntimeReady`/`NetworkReady`.
4. Chỉ khi log cho thấy vấn đề TLS/authentication, kiểm tra thời gian, certificate subject/expiry và CSR có liên quan.
5. Chọn một thay đổi có mục tiêu trong môi trường thực hành được phép; quan sát Lease, Node Ready, Pod mới và endpoint Service sau thay đổi.

**Ví dụ kết quả phân tích có căn cứ:**

> `kubelet` vẫn active, log lặp lại `dial unix ...: connect: no such file or directory`; `containerd` active nhưng đang lắng nghe socket khác; `crictl` cũng thất bại với endpoint kubelet đang dùng. Điều này ủng hộ lỗi cấu hình CRI endpoint. Việc cấp lại chứng chỉ không xử lý được gốc lỗi. Cần đưa kubelet và runtime về cùng đường socket hợp lệ theo cấu hình được hỗ trợ, sau đó quan sát khôi phục.

**Tiêu chí hoàn thành:** người học phải đưa được log/event minh chứng cho nguyên nhân, mô tả thay đổi dự kiến cùng rủi ro, và cho thấy Node Ready/Lease/CRI/Pod Ready được kiểm chứng. Không coi một lệnh `systemctl restart` thành công là bằng chứng đủ.

## 10. Checklist khi trực ca

| Câu hỏi | Bằng chứng tối thiểu |
| --- | --- |
| Sự cố chỉ ở một node hay nhiều node? | `kubectl get nodes`, thời điểm bắt đầu, sự kiện chung. |
| Node có đang gửi heartbeat? | `Ready`, `Lease.renewTime`, log kubelet. |
| Kubelet có hoạt động và đọc đúng cấu hình? | `systemctl status`, `journalctl -u kubelet`, unit/drop-in. |
| Runtime và CRI socket có đáp ứng? | `systemctl status containerd/crio`, `crictl info`. |
| Mạng Pod/CNI có sẵn sàng? | CRI `NetworkReady`, event sandbox, CNI DaemonSet. |
| Lỗi thật sự liên quan chứng chỉ nào? | Endpoint TLS, subject/issuer/notBefore/notAfter, CSR và đồng hồ. |
| Sửa lỗi có làm gián đoạn workload khác không? | Replica, Service endpoints, PDB, StatefulSet/volume, capacity. |
| Khôi phục đã bền vững chưa? | Node Ready ổn định, Lease cập nhật, Pod mới chạy/Ready, metrics/log không còn lỗi. |

**Ghi nhớ:** **Node `NotReady` là triệu chứng**. Hãy đọc trạng thái cluster trước, lần theo **kubelet → CRI/CNI** và **kubelet → API server/TLS**, xác định lỗi bằng bằng chứng rồi mới can thiệp. Mục tiêu vận hành Kubernetes là đưa node và workload trở lại **trạng thái mong muốn** có thể kiểm chứng, đồng thời giữ an toàn cho lưu lượng và dữ liệu đang phục vụ.
