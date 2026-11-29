# Thiết lập tiện ích cần thiết và phân biệt thành phần lõi với add-on

## Mục tiêu bài học

Để triển khai được một workload Kubernetes, bạn thường cần nhiều hơn một lệnh `kubectl apply`. Cluster phải có các thành phần điều khiển và thực thi Pod, đường mạng giữa các Pod, công cụ quản trị, và đôi khi thêm DNS, thu thập metric, lưu trữ, Ingress/Gateway hoặc giám sát. Nếu không phân biệt những nhóm này, người mới dễ gặp hai sai lầm: **cài quá nhiều thứ trước khi có nhu cầu** và **cho rằng tạo cluster thành công nghĩa là mọi khả năng vận hành đều sẵn sàng**.

Sau bài này, bạn có thể:

- Phân biệt **thành phần lõi của control plane**, **thành phần trên Node**, **add-on**, **công cụ phía máy quản trị** và **ứng dụng chạy trên cluster**.
- Lý giải tại sao CNI, CoreDNS, kube-proxy hoặc thành phần thay thế, Metrics Server, CSI driver và Ingress controller có vai trò khác nhau.
- Chọn nhóm công cụ phù hợp để học với `kind`/`kubectl` hoặc xây dựng cluster bằng `kubeadm`, và hiểu ranh giới trách nhiệm ở managed Kubernetes.
- Kiểm tra điều kiện máy, quyền truy cập, ngữ cảnh `kubectl`, phiên bản công cụ, tài nguyên Node, DNS và khả năng liên lạc Pod/Service.
- Quan sát thành phần nào được cung cấp sẵn và cân nhắc một add-on theo **nhu cầu → phụ thuộc → phạm vi quyền → cách xác minh → cách gỡ**.
- Thực hành tạo cluster lab, triển khai một workload mẫu, xác minh DNS/Service và khảo sát việc cài add-on Metrics Server qua Helm.
- Chẩn đoán các tình huống thường gặp như Node `NotReady` do mạng Pod, `kubectl top` không có dữ liệu, Ingress không được xử lý hoặc PVC mãi `Pending`.

**Phạm vi:** Đây là bài trong chương *Thiết lập cụm* thuộc module Kubernetes về điều phối từ Pod, Deployment, Service đến networking, lưu trữ, scheduling, RBAC và autoscaling. Nội dung dùng nguyên tắc trạng thái mong muốn và vận hành an toàn; không giả định mọi cluster đều có cùng add-on hoặc cùng cách bootstrap. Các lệnh cài mới trong phần thực hành chỉ dành cho **cluster lab do bạn sở hữu**.

## 1. Câu hỏi đầu tiên: “cần cài gì” là cài ở đâu?

Hãy xét một kỹ sư muốn phát hành ứng dụng HTTP có ba bản sao lên Kubernetes. Có ít nhất bốn nơi cần phân biệt:

1. **Máy quản trị (workstation/CI runner):** nơi chạy `kubectl`, Helm hoặc công cụ GitOps/CI. Máy này thường không chạy Pod của cluster.
2. **Control plane:** nơi Kubernetes API tiếp nhận thay đổi, lưu cấu hình và đưa ra các quyết định điều khiển.
3. **Worker Node:** nơi kubelet phối hợp container runtime chạy container của các Pod được gán.
4. **Các dịch vụ/add-on của cluster:** cung cấp mạng Pod, DNS, metric, khả năng lưu trữ hoặc định tuyến theo nhu cầu ứng dụng.

```mermaid
flowchart TB
    Operator["Workstation / CI<br/>kubectl, Helm, kubeconfig"] -->|"Kubernetes API (TLS)"| API["Control plane<br/>kube-apiserver"]
    subgraph CP["Control plane"]
       API <--> E[("etcd")]
       SCH["kube-scheduler"]
       CM["kube-controller-manager"]
    end
    API <--> SCH
    API <--> CM
    API -->|"PodSpec, status"| N1
    subgraph N1["Worker Node A"]
       K1["kubelet"]
       CRI1["Container runtime"]
       P1["Pod ứng dụng"]
       K1 --> CRI1 --> P1
    end
    API -->|"PodSpec, status"| N2
    subgraph N2["Worker Node B"]
       K2["kubelet"]
       CRI2["Container runtime"]
       P2["Pod ứng dụng"]
       K2 --> CRI2 --> P2
    end
    subgraph ADD["Các dịch vụ / add-on tùy cấu hình"]
       CNI["Pod networking / CNI"]
       DNS["CoreDNS"]
       MET["Metrics Server"]
       CSI["CSI / storage"]
       ING["Ingress / Gateway controller"]
    end
    N1 -. "Mạng và dịch vụ" .-> ADD
    N2 -. "Mạng và dịch vụ" .-> ADD
```

Sơ đồ mô tả chức năng, không phải cấu trúc tiến trình cố định. Một cluster một Node có thể đặt control plane và workload trên cùng máy; các dịch vụ add-on có thể là Pod trong cluster, DaemonSet trên các Node hoặc do nhà cung cấp vận hành bên ngoài.

**Phân loại theo vai trò, không theo tên lệnh:** `kubectl` là client chạy trên máy quản trị; `kubelet` là agent trên Node; `kubeadm` là công cụ bootstrap; `CoreDNS` là dịch vụ DNS; `Metrics Server` là add-on nguồn metric. Cài được công cụ client chưa đồng nghĩa đã tạo được cluster.

## 2. Phân biệt “lõi”, “Node”, “add-on” và “tiện ích”

### 2.1. Thành phần lõi của control plane

| Thành phần | Trách nhiệm | Vai trò khi cluster hoạt động |
|---|---|---|
| `kube-apiserver` | Cung cấp Kubernetes API; xác thực, phân quyền, admission và đọc/ghi trạng thái qua kho dữ liệu | Điểm truy cập trung tâm của các lệnh quản trị và controller |
| `etcd` | Kho key-value lưu dữ liệu trạng thái cluster | Cần được bảo vệ, sao lưu và quản lý tính sẵn sàng |
| `kube-scheduler` | Lựa chọn Node phù hợp cho các Pod chưa được gán | Quyết định nơi đặt Pod dựa trên requests và ràng buộc |
| `kube-controller-manager` | Chạy nhiều controller đối soát trạng thái (Deployment, ReplicaSet, Node, Job...) | Liên tục cố đưa trạng thái quan sát về mục tiêu |
| `cloud-controller-manager` (nếu dùng tích hợp cloud) | Kết nối một số chức năng Kubernetes với API hạ tầng đám mây | Có thể là thành phần cần thiết theo môi trường; không phải mọi cluster tự quản lý đều có |

Các thành phần này thực hiện điều khiển, lưu trữ và scheduling; chúng **không thay container runtime để chạy ứng dụng**.

### 2.2. Thành phần tại Node

| Thành phần | Chức năng |
|---|---|
| `kubelet` | Theo dõi Pod được gán cho Node, yêu cầu runtime chạy container, thực hiện probe và báo trạng thái |
| Container runtime tương thích CRI | Kéo image, quản lý Pod sandbox và vòng đời container (ví dụ containerd, CRI-O) |
| Triển khai networking của Node | Kết nối Pod vào mạng, cấp phát/định tuyến IP theo giải pháp đã chọn; thường thông qua CNI |
| `kube-proxy` hoặc dataplane thay thế | Chuyển tiếp lưu lượng Service theo cách triển khai cluster |

**Kube-proxy cần phân biệt cẩn thận:** nó thường được liệt kê là một thành phần Node trong kiến trúc Kubernetes và được các công cụ bootstrap cài mặc định, nhưng một số giải pháp mạng có thể thay thế chức năng chuyển tiếp Service của kube-proxy. Vì vậy không nên khẳng định “mọi cluster hợp lệ đều phải có Pod kube-proxy”.

### 2.3. Add-on là gì?

**Add-on** là thành phần bổ sung chức năng cụ thể cho cluster, thường được triển khai và nâng cấp độc lập với Kubernetes control plane. Ví dụ quen thuộc gồm CoreDNS, Metrics Server, driver CSI, Ingress controller, dashboard hoặc giải pháp quan sát.

Điểm quan trọng: **“add-on” không đồng nghĩa với “không cần thiết”.** Một cluster Linux được tạo bằng kubeadm thông thường cần cài giải pháp mạng Pod (thường là CNI plugin) để các Pod có mạng hoạt động đầy đủ. Dù triển khai mạng được phân phối dạng add-on, nó vẫn là **phụ thuộc thiết yếu về mặt chức năng** cho phần lớn workload.

Phân biệt theo ba câu hỏi:

1. **Nó có phải một thành phần của control plane hoặc cơ chế chạy Pod cơ bản?** Nếu có, xếp nhóm lõi/Node theo chức năng.
2. **Nó bổ sung một khả năng mà ứng dụng hoặc cách triển khai cluster cần?** Nếu có, xem như add-on/phần tích hợp.
3. **Nó chỉ là CLI dùng để thao tác, cài chart hoặc quan sát hệ thống?** Nếu có, đó là công cụ phía người vận hành, dù nó có thể tạo các đối tượng trên cluster.

### 2.4. Bảng phân loại tổng hợp

| Tên | Nhóm chính | Có phải mặc định ở mọi cluster? | Khi nào thực sự cần? |
|---|---|---|---|
| `kube-apiserver`, `etcd`, scheduler, controller-manager | Control plane lõi | Kiến trúc quản lý có thể khác khi dùng dịch vụ managed; các chức năng là nền tảng | Để vận hành Kubernetes API và điều khiển cluster |
| `kubelet`, CRI runtime | Thành phần chạy Pod ở Node | Cần cơ chế tương đương trên Node vận hành workload | Để thực thi Pod |
| `kube-proxy` | Thành phần Node/dataplane Service thông dụng | Có thể được thay bởi dataplane khác | Khi triển khai Service forwarding theo kube-proxy |
| CNI/network implementation | Phần tích hợp mạng Pod, thường đóng gói dạng add-on | Không có một lựa chọn bắt buộc cho mọi bản phân phối | Để Pod có kết nối mạng theo mô hình cluster |
| CoreDNS | DNS add-on | Phổ biến, có thể đã được bootstrap mặc định | Khi workload cần khám phá Service và DNS trong cluster |
| Metrics Server | Resource metrics add-on | Không mặc định ở tất cả cluster | `kubectl top`; HPA dùng CPU/memory metric |
| CSI driver / StorageClass | Storage integration | Tùy hạ tầng hoặc bản phân phối | PVC, persistent storage, cấp volume động khi cần |
| Ingress controller | Edge HTTP routing add-on | Không mặc định | Khi dùng tài nguyên Ingress để định tuyến HTTP(S) vào cluster |
| Gateway API controller | Edge/network controller bổ sung | Không mặc định | Khi dùng Gateway API và cần implementation xử lý |
| cert-manager | Add-on tự động hóa chứng chỉ | Không mặc định | Khi có nhu cầu quản lý vòng đời chứng chỉ qua Kubernetes |
| Prometheus/agent log/OTel collector | Observability add-on | Không mặc định | Giám sát, log và trace theo yêu cầu vận hành |
| `kubectl` | CLI máy quản trị | Phải cài ở nơi cần thao tác, hoặc có trong môi trường cung cấp sẵn | Gửi truy vấn và thay đổi qua Kubernetes API |
| `kubeadm` | Công cụ bootstrap và nâng cấp cụm tự quản lý | Không cần trên workstation khi dùng managed hoặc kind | Dùng khi xây cluster bằng kubeadm |
| `kind`/Minikube | Công cụ tạo cluster học tập cục bộ | Không phải thành phần chạy trong mọi cluster | Tạo môi trường thử nghiệm |
| Helm | CLI quản lý ứng dụng/chart | Không bắt buộc | Đóng gói/cài/upgrade/rollback ứng dụng hoặc add-on qua chart |
| Kustomize | Công cụ biến đổi manifest; tích hợp vào `kubectl -k` | Tùy quy trình | Tạo biến thể cấu hình theo môi trường |

Phân loại “lõi so với add-on” mang tính **vai trò và trách nhiệm vận hành**; cách gói cài đặt thay đổi giữa kubeadm, kind, cloud managed và các bản phân phối khác.

## 3. Xác định nhu cầu trước khi cài tiện ích

Một nhóm vận hành API stateless, API có database và hệ thống nhiều dịch vụ công khai có nhu cầu khác nhau. Dùng ma trận sau để tránh cài mọi add-on chỉ vì “Kubernetes thường có”.

| Nhu cầu | Thành phần/khả năng cần xem xét | Dấu hiệu cần kiểm chứng |
|---|---|---|
| Cluster nhận manifest và Pod chạy | API/control plane, scheduler, kubelet, runtime, Pod network | Node `Ready`, Pod được gán Node và `Ready` |
| Pod gọi Service bằng tên | CoreDNS hoặc DNS tương đương, Service dataplane, Pod network | DNS resolution thành công và kết nối tới Service được |
| Theo dõi CPU/RAM bằng `kubectl top` | Metrics Server và API metrics tương thích | `kubectl top nodes/pods` trả dữ liệu |
| HPA theo CPU/RAM | Metrics API, HPA, requests phù hợp, capacity Node | HPA nhận metric và Pod có thể được scheduling |
| PVC có dữ liệu bền | CSI/in-tree integration tương ứng, StorageClass, backend lưu trữ | PVC `Bound`, Pod mount volume thành công, có backup |
| HTTP công khai theo hostname/path | Ingress/Gateway controller, DNS ngoài, TLS, load balancer/đường vào | Request đi qua entrypoint tới Service/Pod |
| Phân quyền quản trị | RBAC, ServiceAccount, identity integration, admission policy | Chỉ danh tính có quyền mới sửa được tài nguyên |
| Log/metric/trace và cảnh báo | Nền tảng quan sát theo tiêu chuẩn của tổ chức | Dữ liệu, dashboard và cảnh báo được kiểm chứng |
| Phát hành qua chart | Helm, chart được review, cơ chế quản lý phiên bản | Có thể xem diff, history, rollback theo phạm vi |

Một khả năng có thể cần **nhiều mảnh ghép**. Ví dụ Ingress object được API chấp nhận không có nghĩa ngoài Internet đã truy cập được: còn cần Ingress controller, cách đưa lưu lượng đến controller, DNS và TLS. Tương tự, PVC được tạo không có nghĩa đã có driver và storage backend có thể cấp đĩa.

## 4. Ba cách thiết lập cluster và điều gì đã được cài sẵn?

### 4.1. Cluster cục bộ để học: kind hoặc Minikube

`kind` chạy Kubernetes Node dưới dạng container trên máy phát triển, hữu ích để học manifest, Pod, Deployment, Service và một số đặc tính mạng/điều khiển. Minikube là lựa chọn khác cung cấp môi trường local với driver phù hợp.

Ưu điểm: tạo/xóa nhanh, dễ tái tạo, phạm vi ảnh hưởng hẹp. Hạn chế: mạng và lưu trữ không giống hệt production, một số tích hợp LoadBalancer/CSI/cloud controller có thể vắng mặt, tính HA và fault domain không phản ánh hạ tầng thật.

### 4.2. Cluster tự quản lý với kubeadm

`kubeadm` hỗ trợ tạo control plane và kết nạp Node. Nó **không thay thế** kubelet, container runtime hay việc lựa chọn giải pháp mạng Pod.

Thông thường trước khi chạy bootstrap cần chuẩn bị:

- Máy Linux, địa chỉ và kết nối Node ổn định, DNS/hostname hợp lệ.
- Container runtime tương thích CRI, cấu hình cgroup phù hợp và các yêu cầu kernel/network/port theo bản Kubernetes.
- `kubelet` và `kubeadm` có phiên bản tương thích; quy trình nâng cấp theo thứ tự được hỗ trợ.
- Chiến lược control plane endpoint, chứng chỉ, PKI, etcd, backup, phân quyền và khả năng phục hồi phù hợp môi trường.
- Phương án mạng Pod và dải CIDR không chồng lấn mạng hạ tầng; dải cụ thể phụ thuộc CNI và kiến trúc.

Khi chạy `kubeadm init`, các thành phần control plane và một số add-on mặc định như CoreDNS/kube-proxy có thể được cài vào cluster; **cần cài Pod network add-on phù hợp** theo tài liệu giải pháp bạn chọn. Tùy bản phân phối, CoreDNS có thể `Pending` trước khi mạng Pod hoạt động. Không nên lấy Pod `Pending` này làm bằng chứng “kubeadm init thất bại hoàn toàn” khi các điều kiện mạng chưa hoàn tất.

**Không chạy lệnh `kubeadm init/reset/join` trên máy đang phục vụ production chỉ để thử bài học.** Các lệnh đó tác động đến trạng thái cluster/Node và cần runbook riêng. Bài này dùng kind làm lab an toàn.

### 4.3. Managed Kubernetes (dịch vụ cloud/enterprise)

Nhà cung cấp có thể vận hành control plane, tự cài mạng Pod, DNS, một số CSI driver, load balancer integration hoặc cơ chế thu metric. Bạn thường chịu trách nhiệm với Node pool hoặc cấu hình compute, namespace, quyền, manifest ứng dụng và các add-on bổ sung do mình tự cài.

Không áp dụng cứng hướng dẫn cài CNI hay kube-proxy từ một cluster kubeadm vào managed cluster: chúng có thể bị nhà cung cấp quản lý hoặc dùng implementation khác. Trước khi cài add-on, kiểm tra tài liệu của **đúng bản phân phối và phiên bản cluster**.

| Câu hỏi | kind | kubeadm | Managed Kubernetes |
|---|---|---|---|
| Ai tạo và vận hành control plane? | Công cụ kind tạo Node mô phỏng qua container | Nhóm tự quản trị | Nhà cung cấp chịu phần lớn trách nhiệm |
| Ai cung cấp runtime/Node? | Image Node của kind và container engine của máy host | Nhóm cấu hình | Nhà cung cấp và/hoặc nhóm theo mô hình Node pool |
| Ai thiết lập Pod network? | kind cung cấp cơ chế mạng mặc định theo cấu hình | Nhóm chọn và cài giải pháp phù hợp | Thường theo integration/cấu hình nhà cung cấp |
| CoreDNS/Service dataplane có sẵn? | Thường có mặc định trong cluster kind cơ bản | Tùy bước bootstrap và add-on network | Phụ thuộc dịch vụ; cần kiểm tra |
| Metrics Server/CSI/Ingress mặc định? | Không nên mặc định tất cả đều có | Nhóm quyết định từng nhu cầu | Khác nhau theo nhà cung cấp/gói cấu hình |
| Phù hợp bài lab này? | **Có**, vì dễ tạo/xóa | Chỉ khi có lab Node riêng | Có thể, nếu được cấp môi trường thử nghiệm và quyền phù hợp |

## 5. Thiết lập công cụ trên máy quản trị

### 5.1. Bộ công cụ tối thiểu

Tùy mục tiêu, bạn có thể chuẩn bị:

| Công cụ | Cần ở đâu? | Khi nào dùng? | Kiểm tra đã có |
|---|---|---|---|
| `kubectl` | Workstation hoặc CI runner | Quản trị/truy vấn Kubernetes API | `kubectl version --client` |
| `kind` | Máy học có container engine | Tạo cluster lab cục bộ | `kind version` |
| Docker hoặc container engine được kind hỗ trợ | Máy chạy kind | Làm nền tảng chạy các Node container của kind | `docker info` hoặc lệnh phù hợp engine |
| Helm | Máy phát hành ứng dụng/add-on qua chart | Template, install/upgrade, rollback | `helm version` |
| `kubeadm` | Các Node của cluster kubeadm | Khởi tạo/join/nâng cấp theo quy trình | `kubeadm version` |
| `kubelet` | Node chạy Pod | Duy trì container và báo Pod status | Thường quản trị qua dịch vụ Node |
| `crictl` (cri-tools) | Node hoặc môi trường debug có CRI access | Xem trạng thái runtime khi `kubectl` không đủ thông tin | `crictl --version` |

**Không cần cài `kubeadm`, `kubelet` hoặc containerd lên workstation chỉ để gửi `kubectl` tới cluster đã có.** Ngược lại, có `kubectl` trên máy không đồng nghĩa cluster đã tồn tại hay bạn có quyền quản trị.

### 5.2. Lấy gói cài từ đâu?

Vì cách cài và version thay đổi theo hệ điều hành, hãy chọn gói theo hướng dẫn chính thức của phiên bản bạn dùng thay vì sao chép một lệnh tải binary không kiểm chứng:

- `kubectl`: [Hướng dẫn cài đặt kubectl](https://kubernetes.io/docs/tasks/tools/) — hỗ trợ các nền tảng thông dụng.
- `kind`: [kind – Quick Start](https://kind.sigs.k8s.io/docs/user/quick-start/).
- Helm: [Helm – Installing Helm](https://helm.sh/docs/intro/install/).
- `kubeadm`/`kubelet`: [Installing kubeadm](https://kubernetes.io/docs/setup/production-environment/tools/kubeadm/install-kubeadm/).
- Công cụ runtime/CRI: chọn theo hướng dẫn của Kubernetes và bản phân phối Node; tránh cài nhiều runtime/sockets không chủ đích.

Trên Windows có thể dùng PowerShell và một trình quản lý gói phù hợp; trên macOS/Linux có thể dùng package manager hệ thống. Đối với doanh nghiệp, cần tuân thủ mirror/proxy, checksum/signature và chính sách nguồn gói của tổ chức.

### 5.3. Kiểm tra công cụ và version

```bash
kubectl version --client
kubectl config get-contexts
kubectl config current-context

# Khi sử dụng kind cho môi trường lab
kind version
docker info

# Nếu cần triển khai chart
helm version
```

Không phải mọi máy đều cài toàn bộ công cụ. Nếu `kind version` hoặc `helm version` báo “command not found”, chỉ cần cài khi bài học hoặc công việc của bạn thực sự dùng chúng.

**Tương thích phiên bản:** phiên bản `kubectl` và API server phải nằm trong khoảng tương thích được Kubernetes hỗ trợ; `kubeadm`, `kubelet`, runtime và add-on cũng có version matrix riêng. Không coi “CLI chạy được” là bằng chứng về tính tương thích khi nâng cấp cluster. Với cluster hiện có, đọc phiên bản server và tra chính sách version skew trước khi cập nhật công cụ.

### 5.4. kubeconfig: kết nối và quyền

`kubectl` dùng **kubeconfig** để biết API endpoint, CA/trust material, thông tin xác thực và context gồm cluster + user + namespace mặc định. File kubeconfig có thể chứa token hoặc tham chiếu credential; phải được xử lý như dữ liệu nhạy cảm.

Các lệnh kiểm tra:

```bash
kubectl config get-contexts
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
kubectl auth can-i list pods --all-namespaces
```

Nếu `cluster-info` không kết nối được, có thể do thiếu kubeconfig, sai API endpoint, DNS/VPN, chứng chỉ hoặc credential. Nếu có kết nối nhưng `auth can-i` trả `no`, đó là vấn đề quyền theo RBAC/admission, không đồng nghĩa cluster đã chết.

**Thói quen bắt buộc trước khi thay đổi:** xem context, chọn namespace chính xác và chỉ tác động tới cluster bạn được phép vận hành. Khi sử dụng nhiều môi trường, thêm `--context <ten-context>` vào lệnh `kubectl` là cách giảm nguy cơ thao tác nhầm.

## 6. Thực hành phần A: tạo cluster lab với kind

Lab sử dụng tên cố định `addons-lab`; kind thường tạo context tương ứng là `kind-addons-lab`. Trước khi tạo, bảo đảm:

- Máy có đủ CPU/RAM/đĩa và container engine đang chạy. Nếu máy đang chạy nhiều workload, giảm tài nguyên lab hoặc dùng cấu hình một Node.
- Bạn có quyền tạo/xóa cluster local. Không dùng lệnh này để quản trị Node production.
- Registry cần thiết có thể truy cập; mạng proxy/firewall có thể gây lỗi tải image.
- Chưa có cluster kind cùng tên `addons-lab` mà người khác đang dùng.

### 6.1. Tạo cấu hình hai Node

Lưu file `kind-config.yaml`:

```yaml
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
nodes:
  - role: control-plane
  - role: worker
```

Cấu hình này tạo một control-plane Node và một worker Node. Đây là cluster lab tối giản để quan sát scheduling; **không phải mô hình control plane HA production**.

### 6.2. Tạo và kiểm tra cluster

```bash
kind create cluster --name addons-lab --config kind-config.yaml --wait 180s

# Dùng context cụ thể để tránh tác động cluster khác
kubectl --context kind-addons-lab cluster-info
kubectl --context kind-addons-lab get nodes -o wide
kubectl --context kind-addons-lab get pods -A -o wide
```

Nếu tạo thành công, bạn sẽ thấy Node của kind ở trạng thái `Ready` khi các thành phần cần thiết đã sẵn sàng. Trường hợp image registry không truy cập được hoặc container engine thiếu tài nguyên, `kind create cluster` có thể thất bại; cần xem lỗi thực tế, không cố tạo liên tục mà không khắc phục nguyên nhân.

### 6.3. Xem thành phần lõi và add-on hiện có

```bash
# Liệt kê tài nguyên hệ thống trên cluster lab
kubectl --context kind-addons-lab -n kube-system get pods -o wide
kubectl --context kind-addons-lab -n kube-system get deployments,daemonsets,services

# Xem Node và khả năng phân bổ
kubectl --context kind-addons-lab describe nodes

# Xem loại driver lưu trữ đã đăng ký (nếu có)
kubectl --context kind-addons-lab get storageclasses
kubectl --context kind-addons-lab get csidrivers
```

Ở cluster kind thông dụng, bạn có thể thấy Pod cho `kube-apiserver`, `etcd`, scheduler, controller-manager, CoreDNS và kube-proxy, bên cạnh thành phần networking của cluster. Một số thành phần control plane chạy dưới dạng **static Pod**, được kubelet duy trì từ manifest cục bộ. Danh sách chính xác phụ thuộc phiên bản/cấu hình kind; **không suy ra mọi cluster production đều phải có cùng tên Pod và DaemonSet**.

Lưu ý: `kubectl get storageclasses` có thể trả về không có StorageClass; điều đó không ảnh hưởng việc chạy một ứng dụng stateless, nhưng sẽ quan trọng khi cần PVC. `get csidrivers` chỉ cho biết các CSI driver được đăng ký theo API, chưa chứng minh backend thật có thể cấp volume.

### 6.4. Diễn giải output thay vì học thuộc tên

Hãy tự đặt câu hỏi:

| Tài nguyên nhìn thấy | Câu hỏi cần trả lời |
|---|---|
| Pod `kube-apiserver` trên control-plane Node | Thành phần nào nhận request từ `kubectl`? |
| Pod `kube-scheduler` | Ai quyết định nơi đặt Pod chưa được gán? |
| `kubelet` không xuất hiện như một Pod thông thường | Vì sao kubelet là agent chạy trên Node chứ không phải workload Deployment? |
| Deployment `coredns` | Vì sao DNS hoạt động như dịch vụ trong cluster và có thể được cập nhật riêng? |
| DaemonSet `kube-proxy` (nếu có) | Nó hỗ trợ Service forwarding theo cách nào, có dataplane thay thế không? |
| Không thấy Metrics Server | `kubectl top` có chắc hoạt động không? |
| Có StorageClass | Có chứng cứ nào PVC sẽ `Bound` và volume mount thành công không? |

Trong cluster managed, một số mục không hiển thị vì nhà cung cấp không expose chi tiết control plane. Điều đó không chứng minh thành phần tương ứng thiếu; hãy đọc cách nhà cung cấp triển khai.

## 7. Thực hành phần B: kiểm tra Pod networking, DNS và Service

Để xác minh cluster chạy workload chứ không chỉ API lên được, ta tạo một namespace, Deployment NGINX, Service nội bộ và Pod test DNS/HTTP. Không cần cài add-on ngoài ở bước này: mục tiêu là **đo xem những khả năng mặc định hoạt động ra sao**.

### 7.1. Tạo workload thử nghiệm

```bash
# Chỉ trên cluster lab vừa tạo
kubectl --context kind-addons-lab create namespace addon-check

kubectl --context kind-addons-lab -n addon-check \
  create deployment web --image=nginx:1.28-alpine

kubectl --context kind-addons-lab -n addon-check \
  expose deployment web --port=80 --target-port=80

kubectl --context kind-addons-lab -n addon-check \
  rollout status deployment/web --timeout=180s

kubectl --context kind-addons-lab -n addon-check get pods,deployments,services -o wide
```

Đọc kết quả:

- Deployment quản lý Pod theo trạng thái mong muốn.
- Scheduler gán Node cho Pod; kubelet và runtime chạy NGINX.
- Service `web` loại `ClusterIP` có địa chỉ logic nội bộ. IP Pod có thể thay đổi mà tên Service vẫn ổn định.

Nếu Pod vẫn `Pending`, xem scheduling và Node trước; nếu `ImagePullBackOff`, kiểm tra image/registry; nếu `Running` nhưng không Ready, kiểm tra ứng dụng/probe. **Không quy mọi lỗi startup thành lỗi CNI hay CoreDNS.**

### 7.2. Kiểm tra DNS và HTTP từ bên trong cluster

```bash
kubectl --context kind-addons-lab -n addon-check run dns-check \
  --image=busybox:1.36 \
  --restart=Never \
  --command -- sh -c 'nslookup web.addon-check.svc.cluster.local && wget -q -O - http://web.addon-check.svc.cluster.local/'

kubectl --context kind-addons-lab -n addon-check get pod dns-check -w

# Khi Pod đã chạy xong, ngừng lệnh watch bằng Ctrl+C và đọc log
kubectl --context kind-addons-lab -n addon-check logs pod/dns-check
```

Kết quả mong đợi khi thành công:

1. `nslookup` phân giải tên `web.addon-check.svc.cluster.local` thành địa chỉ Service.
2. `wget` gửi HTTP đến Service và nhận nội dung trang mặc định NGINX.
3. Pod kiểm tra hoàn thành với phase `Succeeded` và không cần chạy liên tục.

**Những gì thí nghiệm xác minh được:** có Pod networking đủ để liên lạc giữa các Pod, có cơ chế DNS Service hoạt động và dataplane Service chuyển được lưu lượng tới Pod backend. Nó **chưa** kiểm chứng Ingress public, TLS, lưu trữ lâu dài, khả năng HA hay HPA.

Nếu thất bại, đọc:

```bash
kubectl --context kind-addons-lab -n addon-check describe pod dns-check
kubectl --context kind-addons-lab -n addon-check get endpointslices \
  -l kubernetes.io/service-name=web
kubectl --context kind-addons-lab -n kube-system get pods -o wide
kubectl --context kind-addons-lab -n kube-system get services
```

Phân biệt ba trường hợp:

- DNS không phân giải tên: kiểm tra CoreDNS, network và cấu hình DNS của Pod.
- DNS phân giải nhưng HTTP không kết nối: kiểm tra Service selector, EndpointSlice, cổng NGINX, readiness và dataplane/network policy.
- Pod `dns-check` còn chưa chạy: kiểm tra scheduling, image, runtime và CNI trước khi xem kết quả DNS.

### 7.3. Kiểm tra đường truy cập từ máy host

Bạn có thể dùng port-forward để kiểm tra trực tiếp một Service lab mà không cần Ingress/LoadBalancer:

```bash
kubectl --context kind-addons-lab -n addon-check port-forward service/web 8080:80
```

Ở terminal khác:

```bash
curl -i http://localhost:8080/
```

Nhấn `Ctrl+C` để đóng port-forward. Đây là đường hầm phục vụ kiểm tra và gỡ lỗi; nó **không phải cấu hình phát hành Internet hoặc production**.

## 8. CNI và kube-proxy: nền tảng networking, không phải một gói duy nhất

### 8.1. CNI giúp giải quyết điều gì?

Trong Kubernetes, các Pod thông thường cần có IP và kết nối với Pod khác theo mô hình mạng cluster. CNI là giao diện/chuẩn tích hợp plugin mạng container; các giải pháp CNI có thể thực thi cấp phát IP, route, overlay hoặc dataplane mạng bằng những công nghệ khác nhau.

Khi cluster kubeadm chưa cài Pod network implementation phù hợp, Node có thể `NotReady` hoặc Pod bị kẹt khi tạo sandbox; CoreDNS có thể chưa hoạt động dù Deployment của nó đã tồn tại. Một số giải pháp mạng sử dụng DaemonSet agent và các CRD/controller riêng.

Trước khi chọn mạng Pod, cần xem:

- Dải Pod CIDR, Service CIDR và mạng Node có chồng lấn nhau không?
- Triển khai on-prem hay cloud, cần overlay/routing trực tiếp hay công nghệ khác?
- Có yêu cầu NetworkPolicy, egress, IPv6, dual-stack hoặc encryption không?
- CNI hỗ trợ phiên bản Kubernetes, kernel và môi trường Node của bạn không?
- Có giải pháp quản lý iptables/nftables/eBPF hoặc thay thế kube-proxy không?

**Không cài hai CNI chính đồng thời trên một cluster chỉ để “bổ sung tính năng”.** Việc chuyển giải pháp mạng đòi hỏi quy trình migration được thiết kế riêng vì có thể cắt kết nối Pod và Service.

### 8.2. Kube-proxy và Service dataplane

Kube-proxy thường triển khai quy tắc chuyển tiếp Service trên các Node. Một số CNI hoặc dataplane có thể thay thế chức năng này. Vì vậy hãy xác minh **Service truy cập được từ Pod** thay vì chỉ suy ra từ sự hiện diện của DaemonSet kube-proxy.

Một cluster với mạng Pod hoạt động nhưng Service forwarding lỗi có thể có các triệu chứng: Pod A gọi IP Pod B thành công, nhưng gọi ClusterIP Service lại không kết nối. Ngược lại, nếu Pod sandbox không tạo được, cần kiểm tra CNI/runtime trước cả bước thử Service.

### 8.3. NetworkPolicy không mặc định được thực thi

Kubernetes API cho phép khai báo NetworkPolicy, nhưng chính plugin/dataplane mạng phải hỗ trợ và **thực thi** chính sách. Việc tạo đối tượng NetworkPolicy thành công không chứng minh lưu lượng đã bị chặn. Cần thử nghiệm luồng ingress/egress cụ thể và xem tài liệu giải pháp CNI.

## 9. CoreDNS: add-on nhỏ nhưng thường là phụ thuộc của ứng dụng

CoreDNS thường cung cấp DNS trong cluster, bao gồm tên Service và các tên khác theo quy tắc Kubernetes DNS. Pod thường được cấu hình DNS để gọi tên như:

```text
web.addon-check.svc.cluster.local
orders-api.production.svc.cluster.local
```

Hậu tố `cluster.local` là giá trị thường gặp, **có thể thay đổi** theo cấu hình `clusterDomain`. Cùng namespace, Pod thường có thể truy cập Service bằng tên ngắn `web`.

### Cần kiểm tra gì khi DNS không hoạt động?

```bash
kubectl --context kind-addons-lab -n kube-system get deployment coredns
kubectl --context kind-addons-lab -n kube-system get pods -l k8s-app=kube-dns
kubectl --context kind-addons-lab -n kube-system get service kube-dns
kubectl --context kind-addons-lab -n kube-system logs deployment/coredns --tail=100
```

Đây là các tên thường có trong cluster kind thông dụng; với bản phân phối khác có thể khác label/tên, nên cần kiểm tra bằng `get deployments,pods,services` trước.

Đừng mặc định “CoreDNS Pod Running = DNS chắc chắn đúng”. Còn có các phụ thuộc như mạng Pod, đường truy cập đến Service `kube-dns`, cấu hình `resolv.conf` của Pod, CoreDNS Corefile và khả năng truy vấn upstream DNS.

## 10. Metrics Server: add-on để lấy resource metrics

Metrics Server tổng hợp metric sử dụng CPU/memory ở mức Node/Pod từ các nguồn phù hợp với kiến trúc Kubernetes và cung cấp chúng qua **Metrics API** (thường nhóm `metrics.k8s.io`). Các công cụ sử dụng:

- `kubectl top nodes` và `kubectl top pods`.
- Horizontal Pod Autoscaler (HPA) khi dùng resource metrics như CPU/memory, với điều kiện workload và HPA được cấu hình đúng.

**Metrics Server không phải hệ thống lưu lịch sử metric dài hạn, dashboard quan sát toàn diện hay tracing.** Để lưu và phân tích lịch sử, cảnh báo và SLI/SLO, cần hệ thống observability phù hợp.

### 10.1. Đầu tiên hãy kiểm tra, chưa vội cài

Trên cluster lab:

```bash
kubectl --context kind-addons-lab get apiservices | grep metrics.k8s.io
kubectl --context kind-addons-lab -n kube-system get deployments
kubectl --context kind-addons-lab top nodes
```

`grep` là tiện ích dòng lệnh thường có trên Linux/macOS; trong PowerShell có thể dùng `Select-String 'metrics.k8s.io'` thay thế. Nếu `top` báo Metrics API không sẵn sàng, kiểm tra xem Metrics Server đã được cài và khỏe chưa. Đừng nhầm tình huống thiếu add-on với lỗi kubelet; kubelet vẫn có thể chạy workload bình thường.

### 10.2. Quy trình cân nhắc cài bằng Helm (lab hoặc môi trường được duyệt)

Helm là **CLI/package manager cho chart Kubernetes**. Helm 3 không cần một tiến trình Tiller chạy thường trực trong cluster. Trước khi cài chart, xem chart tạo những đối tượng nào, quyền RBAC/ClusterRole, các APIService và yêu cầu tương thích.

Ví dụ truy vấn chart chính thức của dự án Metrics Server:

```bash
helm repo add metrics-server https://kubernetes-sigs.github.io/metrics-server/
helm repo update
helm show chart metrics-server/metrics-server

# Chỉ render manifest, chưa gửi thay đổi đến cluster
helm template metrics-server metrics-server/metrics-server \
  --namespace kube-system
```

Ở bước này, bạn nên đọc nguồn chart, phiên bản app/chart và manifest được render. Khi làm việc theo quy trình production, **pin chart version**, lưu cấu hình values vào quản lý phiên bản và kiểm tra signature/provenance nếu nhà cung cấp hỗ trợ. Lệnh `helm repo update` có thể làm kết quả phụ thuộc repo mới nhất, nên không dùng nó như cơ chế cố định phiên bản triển khai.

**Chỉ khi đã quyết định cài add-on trong cluster lab riêng và chắc chắn chưa có release Metrics Server do hệ thống khác quản lý**, bạn mới chạy lệnh sau:

```bash
helm --kube-context kind-addons-lab upgrade --install metrics-server \
  metrics-server/metrics-server \
  --namespace kube-system \
  --wait --timeout 5m

kubectl --context kind-addons-lab -n kube-system get deployment metrics-server
kubectl --context kind-addons-lab get apiservice v1beta1.metrics.k8s.io
kubectl --context kind-addons-lab top nodes
kubectl --context kind-addons-lab -n addon-check top pods
```

**Giới hạn cần biết về kind:** trong một số cấu hình local, chứng chỉ TLS mà kubelet trình bày hoặc địa chỉ/kết nối mạng giữa Metrics Server và kubelet không phù hợp mặc định của add-on. Khi đó Helm có thể cài tài nguyên nhưng Metrics API vẫn chưa hoạt động. Hãy đọc log của Metrics Server và sửa chuỗi tin cậy/chứng chỉ hoặc cấu hình kết nối theo tài liệu của phiên bản đang dùng; **không tắt xác minh TLS trên cluster thật để lách lỗi cho nhanh**.

Lệnh chẩn đoán:

```bash
kubectl --context kind-addons-lab -n kube-system describe deployment metrics-server
kubectl --context kind-addons-lab -n kube-system logs deployment/metrics-server --tail=100
kubectl --context kind-addons-lab describe apiservice v1beta1.metrics.k8s.io
kubectl --context kind-addons-lab -n kube-system get events \
  --sort-by=.metadata.creationTimestamp
```

Nếu `kubectl top` chưa hoạt động sau khi cài, chưa thể coi bước này thành công; phải xác minh APIService và dữ liệu thật. Đây là ví dụ cho nguyên tắc **đã tạo đối tượng ≠ add-on đã cung cấp chức năng**.

### 10.3. Vì sao HPA còn cần hơn một Metrics Server?

HPA có thể tăng/giảm số Pod theo metric, nhưng số Pod yêu cầu có chạy được hay không còn do scheduler, Node capacity, quota, Pod requests, image và network. CPU utilization-based HPA cần những CPU requests phù hợp và dữ liệu metric tương ứng. Nếu Node hết chỗ, HPA có thể tăng desired replica nhưng Pod mới vẫn `Pending`; autoscaling Node là cơ chế độc lập.

## 11. CSI, Ingress/Gateway và các add-on khác: chọn theo chức năng

### 11.1. Lưu trữ và CSI

Container thường có filesystem không phù hợp để lưu dữ liệu cần sống sót khi Pod bị thay thế. Kubernetes dùng PV/PVC/StorageClass để biểu đạt yêu cầu và quản lý volume; **CSI driver** tích hợp với backend lưu trữ cụ thể.

```bash
kubectl --context kind-addons-lab get storageclasses
kubectl --context kind-addons-lab get csidrivers
kubectl --context kind-addons-lab get persistentvolumes
```

Khi PVC `Pending`, có thể do không có StorageClass mặc định, không có dynamic provisioner, thông số truy cập/size không phù hợp hoặc backend đang lỗi. Một CSI driver tồn tại không tự bảo đảm backup/snapshot hay khả năng chuyển volume sang Node khác. Với dữ liệu quan trọng phải thiết kế replication, backup, khôi phục, quyền và kiểm thử RPO/RTO.

### 11.2. Ingress và Gateway API

Một Service `ClusterIP` thường chỉ phục vụ bên trong cluster. Để client bên ngoài truy cập HTTP(S), có thể dùng:

- **Ingress + Ingress controller** phù hợp.
- **Gateway API + Gateway controller/implementation** phù hợp.
- Hạ tầng LoadBalancer/NodePort và chính sách mạng theo môi trường.

Đối tượng Ingress hoặc Gateway được API chấp nhận **không tự tạo bộ điều khiển**. Nếu cluster thiếu controller hoặc không có đường mạng từ bên ngoài đến nó, hostname/path rule sẽ không mang lại truy cập thực tế.

```bash
kubectl --context kind-addons-lab get ingressclasses
kubectl --context kind-addons-lab get gatewayclasses
kubectl --context kind-addons-lab get services -A
```

Lệnh `get gatewayclasses` có thể báo máy chủ không nhận ra loại tài nguyên nếu Gateway API CRD chưa được cài. Đây là tín hiệu API bổ sung chưa tồn tại, không có nghĩa control plane lõi hỏng. Việc cài Gateway API CRD/controller cần xét version tương thích và quyền cluster-wide.

### 11.3. cert-manager, quan sát và bảo mật

cert-manager hỗ trợ tự động hóa vòng đời chứng chỉ khi đã có issuer phù hợp, nhưng không tự bảo đảm bạn sở hữu DNS hay có quyền cấp chứng chỉ. Prometheus, OpenTelemetry Collector và giải pháp log giúp thu thập tín hiệu; chúng không thay logic ứng dụng và thường cần lưu trữ/quản lý quyền riêng.

RBAC, ServiceAccount và API admission là **các cơ chế Kubernetes**, không mặc định là add-on. Một số policy engine, scanner hoặc workload identity integration lại là phần mở rộng/add-on được cài theo nhu cầu. Tương tự, đối tượng NetworkPolicy nằm trong Kubernetes API nhưng hiệu lực phụ thuộc implementation mạng.

## 12. Quy trình chọn và cài một add-on theo trạng thái mong muốn

Đối với một add-on, đừng bắt đầu bằng lệnh `helm install`. Hãy diễn đạt rõ **mục tiêu** và **cách kiểm tra sau cài**.

```mermaid
flowchart TD
    Need["Nhu cầu cụ thể<br/>Ví dụ: HPA CPU cần Metrics API"] --> Existing{"Cluster đã có<br/>chức năng phù hợp?"}
    Existing -->|Có| Verify["Đo/kiểm tra chức năng hiện tại"]
    Existing -->|Chưa| Compatibility["Kiểm tra distro, version,<br/>phụ thuộc, RBAC, network, storage"]
    Compatibility --> Source["Chọn nguồn và phiên bản add-on<br/>Review chart/manifests"]
    Source --> Plan["Render/diff, review phạm vi thay đổi"]
    Plan --> Install["Áp dụng có kiểm soát vào cluster phù hợp"]
    Install --> Health{"Pod/controller/API<br/>và use case đã hoạt động?"}
    Health -->|Chưa| Diagnose["Xem Events, logs, status,<br/>sửa nguyên nhân"]
    Diagnose --> Health
    Health -->|Rồi| Operate["Ghi nhận owner, cấu hình,<br/>giám sát, backup/upgrade/rollback"]
    Verify --> Operate
```

### Checklist trước khi cài

1. **Vì sao cần?** Ví dụ “đọc CPU/RAM từ `kubectl top`” khác “lưu metric lịch sử 30 ngày”.
2. **Ai quản lý?** Có phải cluster managed đã cài hoặc sở hữu add-on đó chưa? Có xung đột release/CRD/DaemonSet không?
3. **Tương thích ra sao?** Kiểm tra version Kubernetes, kernel, architecture, container runtime, CNI, TLS, StorageClass và API phiên bản.
4. **Phạm vi quyền gì?** Xem ClusterRole, ServiceAccount, quyền hostNetwork/privileged, volume hostPath, APIService hoặc CRD mà chart tạo.
5. **Cấu hình có được review không?** Pin phiên bản, lưu values/manifest, xem diff và tác động tới namespace khác.
6. **Tiêu chí thành công?** Không chỉ Pod Running; phải có bài kiểm tra chức năng, chẳng hạn Metrics API trả metric hoặc PVC thực sự Bound.
7. **Ai chịu vận hành sau cài?** Xác định log, metric, cảnh báo, nâng cấp, rollback, backup và cách gỡ an toàn.

### Helm và Kustomize khác nhau như thế nào?

| Công cụ | Mục đích | Điều cần lưu ý |
|---|---|---|
| Helm | Cài/upgrade/release/chart, quản lý tham số values và lịch sử release | Chart có thể tạo tài nguyên phạm vi cluster; cần review template và hook |
| Kustomize | Tổ hợp và biến đổi manifest YAML, ví dụ khác replica/image/namespace giữa các môi trường | Được tích hợp qua `kubectl apply -k`, không tự đảm bảo quy trình rollback hoặc cập nhật add-on |
| `kubectl apply` | Gửi cấu hình Kubernetes API theo khai báo | Chưa đảm bảo controller đã hội tụ hoặc add-on chạy đúng |
| GitOps controller (nếu cài) | Theo dõi nguồn Git và đồng bộ trạng thái mong muốn theo chính sách | Không có sẵn chỉ vì cluster chạy được; phải phân định quyền sở hữu với thao tác thủ công |

Ví dụ, Helm không phải một “thành phần lõi” của Kubernetes dù nhiều đội dùng Helm để cài chính các add-on thiết yếu.

## 13. Xử lý sự cố: thiếu lõi, thiếu add-on hay thiếu quyền?

### 13.1. Bắt đầu từ API, Node, rồi mới đến add-on

```bash
# Thay kind-addons-lab bằng context thực của bạn nếu kiểm tra môi trường khác
kubectl --context kind-addons-lab cluster-info
kubectl --context kind-addons-lab get nodes -o wide
kubectl --context kind-addons-lab get pods -A -o wide
kubectl --context kind-addons-lab -n kube-system get events \
  --sort-by=.metadata.creationTimestamp
```

Thứ tự tư duy:

1. **Không kết nối được API:** kiểm tra kubeconfig, VPN/network, endpoint, TLS, credential và tình trạng control plane.
2. **API trả được nhưng Node không Ready:** xem condition Node, kubelet/runtime, mạng Pod và tài nguyên; không vội cài thêm add-on tùy ý.
3. **Node Ready nhưng Pod Pending/ContainerCreating:** xem scheduling, image, volume, network sandbox hoặc chính sách.
4. **Pod Running nhưng dịch vụ không truy cập được:** xem readiness, Service selector, EndpointSlice, DNS, dataplane và NetworkPolicy.
5. **Workload cơ bản chạy nhưng tính năng nâng cao không có:** xác định add-on tương ứng, API/CRD và khả năng tích hợp thực tế.

### 13.2. Bảng triệu chứng điển hình

| Triệu chứng | Thành phần cần kiểm tra | Hành động xác minh hợp lý |
|---|---|---|
| `kubectl get nodes` báo không kết nối server | API endpoint, kubeconfig, mạng, chứng chỉ | `kubectl config current-context`, `kubectl cluster-info`, connectivity |
| Có API nhưng báo `Forbidden` | RBAC/admission/danh tính | `kubectl auth can-i ...`, thông tin role/binding theo quyền |
| CoreDNS ở `Pending` sau kubeadm bootstrap | Pod network, Node readiness, scheduling | `describe pod`, Node conditions, cài CNI đúng tài liệu |
| Pod lỗi `FailedCreatePodSandBox` | Runtime/CNI | Events Pod, log kubelet/CNI có quyền tương ứng |
| Pod gọi IP Pod khác được nhưng gọi ClusterIP lỗi | Service dataplane, EndpointSlice | Kiểm tra Service selector, endpoint, kube-proxy/thay thế |
| `nslookup` tên Service thất bại | CoreDNS/cluster DNS, networking | CoreDNS health/log, Service `kube-dns`, DNS config của Pod |
| `kubectl top nodes` báo Metrics API not available | Metrics Server/APIService | Kiểm tra deployment, `apiservice` và log Metrics Server |
| HPA báo không lấy được CPU utilization | Metrics API và resource requests | `kubectl describe hpa`, Metrics API, CPU requests |
| PVC `Pending` | StorageClass, CSI, provisioner/backend | `describe pvc`, `get sc/csidrivers`, Events |
| Ingress đã tạo nhưng không có routing | Ingress controller, IngressClass, entrypoint | `get ingressclasses`, log controller, DNS/TLS/load balancer |
| Service LoadBalancer `EXTERNAL-IP <pending>` trên lab local | Tích hợp LoadBalancer không có | Xem loại Service và giải pháp LB phù hợp môi trường |
| Node có `MemoryPressure` hoặc `DiskPressure` | Tài nguyên Node/kubelet | `describe node`, resource requests, image/log storage |

### 13.3. Những suy luận sai cần tránh

**Sai:** “Tạo cluster xong, mọi add-on cần thiết chắc chắn có sẵn.”  
**Đúng:** xác minh từng khả năng theo bản phân phối, đặc biệt DNS, Pod networking, Metrics API, CSI và Ingress.

**Sai:** “CNI là add-on, vậy có thể bỏ qua mạng Pod.”  
**Đúng:** add-on là cách phân phối/tích hợp; một giải pháp mạng hoạt động là phụ thuộc thiết yếu cho phần lớn workload Kubernetes.

**Sai:** “`kubectl top` lỗi chứng minh kubelet chết.”  
**Đúng:** Metrics API/Metrics Server có thể chưa được cài hoặc chưa hoạt động; kubelet vẫn có thể đang chạy Pod.

**Sai:** “Cài Metrics Server là đủ để có tự mở rộng Node.”  
**Đúng:** resource metrics phục vụ quan sát/HPA; mở rộng Node cần giải pháp riêng và tích hợp hạ tầng.

**Sai:** “Tạo Ingress là internet truy cập được.”  
**Đúng:** cần controller cùng đường mạng, DNS, TLS và quyền/chính sách phù hợp.

**Sai:** “Cài chart Helm thành công là add-on khỏe.”  
**Đúng:** phải quan sát rollout, APIService/CRD/driver và chạy test chức năng thực tế.

## 14. Vận hành và bảo mật khi thêm thành phần vào cluster

Một add-on có thể có quyền cao hơn ứng dụng bình thường: chạy DaemonSet trên mọi Node, xem metadata nhiều namespace, gắn hostPath hoặc đăng ký APIService/CRD phạm vi cluster. Vì vậy, tác động của add-on không chỉ nằm ở namespace cài đặt.

Các nguyên tắc cần áp dụng:

1. **Ưu tiên thành phần do nền tảng quản lý khi phù hợp.** Tránh cài đè CoreDNS/CNI/CSI/Ingress có sẵn trên managed Kubernetes mà chưa hiểu trách nhiệm ownership.
2. **Phân quyền tối thiểu.** Review ClusterRole/RoleBinding, ServiceAccount, admission, Pod Security và các quyền truy cập Node/host.
3. **Chọn nguồn và phiên bản đáng tin cậy.** Dùng tài liệu chính thức, kiểm tra version compatibility, provenance/checksum khi có; pin chart và image phù hợp quy trình.
4. **Phân tách lab/staging/production.** Thử nâng cấp, rollback và cấu hình mạng/lưu trữ trên môi trường không phục vụ người dùng trước khi áp dụng.
5. **Giữ cấu hình có thể tái tạo.** Lưu manifest/Helm values/Kustomize trong nguồn version control với review; tránh thay đổi tay không được ghi nhận.
6. **Thiết kế giám sát và cập nhật.** Theo dõi trạng thái Pod, APIService, log, latency, resource usage, CVE và vòng đời chứng chỉ của add-on.
7. **Bảo vệ dữ liệu và chứng chỉ.** PVC/CSI, etcd, Secret và công cụ cấp chứng chỉ có yêu cầu backup/trust riêng; base64 trong Secret không phải mã hóa bảo mật.
8. **Chuẩn bị cách gỡ an toàn.** Gỡ CNI/CSI/Ingress không giống xóa ứng dụng thông thường; có thể làm gián đoạn hàng loạt workload, đường mạng hoặc volume. Xác định phụ thuộc trước khi tháo.

Với Helm, `helm uninstall` xóa nhiều tài nguyên do release quản lý, nhưng **không bảo đảm** xóa mọi CRD, dữ liệu lưu trữ hoặc tài nguyên được tạo độc lập. Không gỡ add-on cốt yếu khỏi một cluster đang chạy chỉ vì muốn “dọn dẹp”.

## 15. Dọn dẹp lab và kiểm tra kết quả

Phần này chỉ áp dụng nếu bạn đã tạo **cluster kind riêng tên `addons-lab`** cho bài học.

### 15.1. Dọn workload thử nghiệm

```bash
kubectl --context kind-addons-lab -n addon-check get all
kubectl --context kind-addons-lab delete namespace addon-check
```

Xóa Namespace sẽ xóa mọi tài nguyên trong Namespace đó theo cơ chế Kubernetes. Chỉ làm khi bạn chắc chắn namespace này dành riêng cho bài học.

### 15.2. Nếu đã cài Metrics Server bằng Helm trong lab

Chỉ gỡ release `metrics-server` nếu **chính bạn đã cài release đó trong cluster lab** và không có thành phần khác phụ thuộc vào nó:

```bash
helm --kube-context kind-addons-lab list --namespace kube-system
helm --kube-context kind-addons-lab uninstall metrics-server --namespace kube-system
```

Nếu không cài Metrics Server ở phần tùy chọn, bỏ qua bước này.

### 15.3. Xóa toàn bộ cluster kind riêng

```bash
kind get clusters
kind delete cluster --name addons-lab
```

Lệnh `kind delete cluster` xóa **toàn bộ cluster local** có tên tương ứng, không chỉ Pod ví dụ. Chỉ dùng khi đây là cluster do bạn tạo và không có workload/dữ liệu nào cần giữ. Việc xóa cluster không tự xóa mọi file manifest bạn đã lưu trên máy quản trị.

## 16. Tình huống tổng hợp: thiết lập để chạy API có HPA và lưu trữ

Giả sử nhóm cần triển khai dịch vụ `inventory-api` gồm ba Pod, đọc cấu hình và gọi một backend có trạng thái. Người dùng bên ngoài gọi API qua HTTPS, hệ thống cần tự thay đổi số bản sao theo CPU.

Thứ tự phân tích:

1. **Cluster hoạt động:** API/control plane, Node, kubelet, runtime, Pod networking và Service dataplane đáp ứng. Nếu chưa có, chưa bàn đến HPA.
2. **Tên dịch vụ nội bộ:** kiểm tra CoreDNS/tương đương, Service và kết nối từ Pod; không phụ thuộc IP Pod.
3. **Khả năng HTTP(S) từ bên ngoài:** xem Ingress/Gateway controller, đường vào, DNS, TLS và NetworkPolicy. Nếu cluster managed có giải pháp tích hợp, ưu tiên dùng đúng cơ chế đó.
4. **Metric để autoscale:** cài/kích hoạt Metrics API nếu chưa có, cấu hình requests phù hợp và HPA. Đồng thời xem Node pool có capacity hay giải pháp mở rộng Node không.
5. **Lưu trữ:** chỉ khi workload cần volume bền mới cần đánh giá StorageClass/CSI và backend, đồng thời chuẩn bị backup. Nếu database là dịch vụ được quản lý ngoài cluster, không nhất thiết cài CSI chỉ để truy cập database qua mạng.
6. **Bảo mật và giám sát:** ServiceAccount/RBAC phù hợp, Secret theo chính sách, giới hạn mạng và log/metric/trace; kiểm thử rollout, rollback và lỗi phụ thuộc.

Hãy coi đây là **đồ thị phụ thuộc** thay vì một danh sách lệnh cài độc lập:

```mermaid
flowchart TD
    A["Control plane + Node + runtime"] --> B["Pod networking / Service dataplane"]
    B --> C["Pod ứng dụng Ready"]
    B --> D["CoreDNS / DNS Service"]
    C --> S["Service backend"]
    D --> S
    S --> E["Ingress / Gateway + TLS + entrypoint"]
    C --> F["Resource requests + Metrics API"]
    F --> G["HPA tăng / giảm replica"]
    G --> H["Scheduler + capacity Node"]
    C --> I["PVC/CSI nếu workload cần volume"]
    I --> J["Backend storage + backup"]
```

Thứ tự có thể thay đổi theo môi trường, nhưng một hệ thống chỉ “đủ thành phần” khi **từng nhu cầu chức năng đã được kiểm chứng**. Việc nhìn thấy tên một add-on trong namespace hệ thống là bằng chứng chưa đủ.

## 17. Bài tập tự kiểm tra

### Bài 1: phân loại theo vai trò

Xếp các mục sau vào nhóm **control plane**, **Node**, **add-on/tích hợp**, **CLI quản trị** hoặc **ứng dụng**: `kube-apiserver`, `containerd`, `kubelet`, `Helm`, `CoreDNS`, `Metrics Server`, `kubeadm`, `CNI`, `kube-controller-manager`, `kubectl`, `ingress-nginx`, `orders-api`.

**Gợi ý:** một số mục như CNI hay kube-proxy có thể xuất hiện trong nhóm “thành phần mạng Node” hoặc “add-on” tùy cách mô tả cơ chế và bản phân phối. Hãy nêu rõ tiêu chí phân loại của mình.

### Bài 2: đánh giá một cluster mới tạo

Một kỹ sư đã chạy kubeadm init. API hoạt động nhưng Node `NotReady`, CoreDNS `Pending`, ứng dụng cũng không lên. Hãy viết ba bước kiểm tra **theo thứ tự** và giải thích tại sao cần xác minh Pod networking/CNI trước khi cài Metrics Server hoặc Ingress.

### Bài 3: kiểm tra kết quả thay vì kiểm tra tên

Một managed cluster hiển thị một Deployment `metrics-server` ở trạng thái `Running`, nhưng `kubectl top nodes` trả lỗi. Bạn sẽ kiểm tra những thành phần nào? Vì sao không đủ để kết luận “Metrics Server cài thành công” chỉ từ trạng thái Pod?

### Bài 4: lựa chọn add-on tối thiểu

Với từng nhu cầu dưới đây, chọn thành phần tương ứng:

| Nhu cầu | Gợi ý |
|---|---|
| Pod gọi `http://payments` bằng tên ngắn trong cùng namespace | DNS Service và Service dataplane |
| Tăng Pod API khi CPU utilization vượt ngưỡng | Metrics API, HPA, requests/capacity |
| PV/PVC cho database chạy trong cluster | StorageClass/CSI/backend và backup |
| Phục vụ hostname `shop.example.com` bên ngoài | Ingress/Gateway controller, DNS, TLS, đường vào |
| Triển khai nhiều manifest với cấu hình dev/staging | Kustomize hoặc Helm theo quy trình |
| Kiểm tra phân quyền một kỹ sư có được tạo Deployment không | RBAC và `kubectl auth can-i` |

### Câu hỏi ghi nhớ

1. Vì sao `kubectl` là công cụ quản trị chứ không phải thành phần control plane?
2. `kubeadm` tạo cluster khác gì với `kubelet` duy trì Pod?
3. Vì sao CNI có thể là add-on nhưng lại thiết yếu cho networking?
4. Kube-proxy có bắt buộc tồn tại dưới dạng DaemonSet ở mọi cluster không?
5. `kubectl top` và HPA CPU thường phụ thuộc vào hệ thống metric nào?
6. Vì sao tạo một Ingress mà không có Ingress controller thường chưa tạo được đường truy cập?
7. Tại sao PVC `Pending` chưa đủ để khẳng định lỗi nằm ở Pod image?
8. Cài chart Helm đã trả về thành công có đồng nghĩa add-on đáp ứng bài kiểm tra chức năng không?
9. Vì sao trước khi gỡ CNI, CSI hoặc một add-on cluster-wide phải kiểm tra phụ thuộc của workload?
10. Sau khi cluster mới tạo, bạn sẽ kiểm chứng khả năng Pod-to-Pod, DNS và Service như thế nào?

## 18. Tổng kết

Muốn thiết lập một cụm Kubernetes có thể vận hành an toàn, hãy phân biệt rõ **thành phần lõi điều khiển**, **thành phần thực thi trên Node**, **add-on cung cấp chức năng** và **công cụ phía người vận hành**. API server, etcd, scheduler, controller-manager điều khiển trạng thái; kubelet và container runtime thực thi Pod; triển khai networking hỗ trợ kết nối; các add-on như CoreDNS, Metrics Server, CSI và Ingress/Gateway bổ sung những khả năng cụ thể.

**“Đã cài” khác “đã hoạt động đúng”.** Với mỗi tính năng, cần kiểm tra bằng hành vi thực tế: Pod Ready, Service kết nối được, DNS phân giải được, Metrics API có dữ liệu, PVC Bound và mount được, hoặc request HTTPS vào đúng backend. Dùng `kind` và `kubectl` cho lab giúp nhận diện từng tầng; dùng Helm/Kustomize và quy trình review giúp triển khai lặp lại có kiểm soát.

Nắm được ranh giới giữa lõi và add-on là bước chuẩn bị quan trọng trước khi học sâu hơn về Kubernetes networking, lưu trữ, scheduling, RBAC, autoscaling, rollout, giám sát và khắc phục sự cố workload theo trạng thái mong muốn.
