# Khác biệt node Linux, Windows và kiến trúc CPU khi lựa chọn workload

Trong một cụm Kubernetes, các worker node có thể khác nhau về **hệ điều hành (OS)**, **kiến trúc CPU**, tài nguyên và các thành phần hỗ trợ. Một workload chạy tốt trên Linux x86-64 chưa chắc chạy được trên Linux ARM64, càng không thể mặc nhiên dùng cùng container image để chạy trên Windows. Tuy nhiên, Kubernetes vẫn cung cấp một API nhất quán để khai báo, lập lịch và quan sát những workload này.

Bài học thuộc chương **Kiến trúc cụm** trong lộ trình điều phối Kubernetes: từ Pod, Deployment, Service tới networking, lưu trữ, scheduling, RBAC và autoscaling. Trọng tâm là lựa chọn node phù hợp với workload, hiểu ranh giới giữa **trạng thái mong muốn** và **trạng thái thực tế**, và triển khai/khắc phục sự cố an toàn.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt vai trò, khả năng tương thích và giới hạn của **Linux node** và **Windows node**.
- Giải thích **amd64**, **arm64** và việc lựa chọn đúng biến thể container image.
- Sử dụng nhãn **kubernetes.io/os**, **kubernetes.io/arch** với **nodeSelector**, **nodeAffinity**, taints và tolerations.
- Biết khi nào dùng một Deployment đa kiến trúc và khi nào phải tách workload thành các node pool/Deployment riêng.
- Kiểm tra manifest, quan sát Pod được gán node, phân tích lỗi image, scheduling, Windows host và native dependency.

## 2. Hai chiều tương thích độc lập: OS và CPU architecture

Một container image có **platform** được biểu diễn bằng hệ điều hành và kiến trúc CPU:

~~~text
platform = OS / architecture

Ví dụ: linux/amd64
       linux/arm64
       windows/amd64
~~~

**OS** quyết định kernel và các API hệ thống mà tiến trình sử dụng. **Architecture** quyết định bộ lệnh máy mà chương trình nhị phân thực thi. Dù **amd64** và **arm64** đều là kiến trúc 64 bit, chúng không có cùng tập lệnh.

| Platform node | Ví dụ workload phù hợp | Điều cần xác nhận |
| --- | --- | --- |
| **linux/amd64** | Linux container cho máy chủ x86-64 | Image, runtime, thư viện và driver Linux x86-64 |
| **linux/arm64** | Linux container cho AArch64 | Image có biến thể ARM64; native library, JIT và SIMD phù hợp |
| **windows/amd64** | Windows container trên Windows worker được hỗ trợ | Windows base image, phiên bản host và runtime tương thích |
| **windows/arm64** | Không nên giả định được hỗ trợ rộng rãi | Chỉ dùng khi đã xác minh Kubernetes distribution, Windows host, runtime và image cụ thể |

Một Linux container không chạy trực tiếp trên Windows worker, và một Windows container không chạy trực tiếp trên Linux worker trong mô hình node Kubernetes thông thường. Tương tự, một binary được biên dịch cho ARM64 không thể chạy trực tiếp trên AMD64 chỉ nhờ sửa label hoặc manifest Kubernetes.

### CPU architecture khác với CPU capacity

Nhãn **kubernetes.io/arch: arm64** nói về tập lệnh. Trong khi đó, các trường **resources.requests.cpu: 500m**, **resources.limits.cpu** và **node.status.allocatable.cpu** nói về lượng tài nguyên xử lý. Node có đúng architecture nhưng không đủ CPU vẫn không thể đáp ứng một Pod; ngược lại, node rất nhiều CPU nhưng sai architecture cũng không giúp binary hoạt động.

## 3. Linux node và Windows node khác nhau ở đâu?

Kube-apiserver tiếp nhận các khai báo Kubernetes API; scheduler lựa chọn node; kubelet trên node làm việc với container runtime để thực thi Pod. Các thành phần này dùng chung mô hình trạng thái mong muốn, nhưng việc thực thi container phụ thuộc hệ điều hành.

| Khía cạnh | Linux worker | Windows worker |
| --- | --- | --- |
| Kernel | Linux kernel | Windows kernel |
| Cơ chế container thường gặp | Linux namespaces, cgroups, cơ chế bảo mật kernel | Windows container isolation qua các thành phần container của Windows |
| Container image | Image platform **linux/...** | Image platform **windows/...** |
| Lệnh, đường dẫn | ELF binary, shell Linux, **/** | Executable/DLL Windows, **C:\**, cmd/PowerShell tùy image |
| User và quyền tiến trình | UID/GID, Linux capabilities, seccomp, AppArmor/SELinux tùy cấu hình | Windows account, Windows security options, có thể dùng gMSA |
| Host networking | CNI và dataplane hỗ trợ Linux | CNI và tính năng dataplane phải hỗ trợ Windows |
| Volume | Driver CSI, filesystem, mount kiểu Linux | Driver CSI và các kiểu mount phải hỗ trợ Windows |
| Agent/DaemonSet | Có thể dùng agent phụ thuộc **/proc**, cgroups, eBPF, iptables | Cần phiên bản agent được phát triển cho Windows, tránh phụ thuộc Linux-only |
| Khả năng Kubernetes | Nhiều tính năng phát triển và hỗ trợ trước trên Linux | Một số field/tính năng có giới hạn theo phiên bản và runtime |

Trong cụm có Windows worker, **control plane thường chạy trên Linux**; Windows dùng làm node thực thi Windows Pod khi bản phân phối Kubernetes hỗ trợ. Windows kubelet vẫn trao đổi trạng thái Pod/Node với Kubernetes API như kubelet Linux.

~~~mermaid
flowchart LR
    API["Kubernetes API và control plane"] --> S["kube-scheduler"]
    S --> L1["Linux pool: amd64"]
    S --> L2["Linux pool: arm64"]
    S --> W["Windows pool: amd64"]
    L1 --> P1["Linux amd64 Pod"]
    L2 --> P2["Linux arm64 Pod"]
    W --> P3["Windows amd64 Pod"]
~~~

Sơ đồ chỉ ra khả năng đặt Pod theo platform. Scheduler thực tế còn xét requests, taints, affinity và các điều kiện khác, chứ không chỉ hai nhãn OS/architecture.

### 3.1. Một số yêu cầu riêng của Windows node

- **Tương thích Windows base image và host:** Windows container thường chạy theo process isolation và yêu cầu tương thích giữa phiên bản Windows trên host và phiên bản image. Tag như **ltsc2022** phải được kiểm tra với Windows Server host cụ thể.
- **Security context:** các thiết lập Linux như UID/GID, capabilities và seccomp không có cùng semantics trên Windows. Windows dùng cơ chế danh tính và các tùy chọn **windowsOptions** tương ứng.
- **Agent hệ thống:** DaemonSet dùng binary Linux hoặc phụ thuộc kernel Linux không thể hoạt động trên Windows chỉ bằng thay **nodeSelector**. Cần image/agent Windows đúng loại.
- **Networking, storage:** mức hỗ trợ NetworkPolicy, CNI, CSI và volume phụ thuộc plugin, bản phân phối và phiên bản đang dùng. Cần kiểm tra riêng, không mặc định mọi tính năng Linux hoạt động giống trên Windows.
- **HostProcess container:** là loại container đặc thù cho tác vụ liên quan host Windows, có quyền nhạy cảm. Đây không phải bản sao trực tiếp của Linux privileged container.

Các giới hạn Windows thay đổi theo phiên bản Kubernetes và nhà cung cấp cluster. Khi thiết kế production, hãy xác minh ma trận hỗ trợ **Kubernetes version + Windows Server version + container runtime + CNI/CSI + image**.

## 4. amd64 và arm64 ảnh hưởng ứng dụng như thế nào?

**amd64** là tên Kubernetes/OCI dùng cho x86-64, còn **arm64** chỉ AArch64. Một số công cụ hệ điều hành có thể báo **x86_64** hoặc **aarch64**; khi viết nodeSelector, cần dùng chính xác nhãn Kubernetes là **amd64** hoặc **arm64**.

| Loại ứng dụng | Khả năng chuyển kiến trúc | Rủi ro cần xác minh |
| --- | --- | --- |
| Go, Rust, C/C++ | Biên dịch cho target tương ứng | Native libraries, CGO, SIMD, build flags, toolchain |
| Java | Bytecode có tính di động | JDK/JRE image, JNI, native agents, thư viện native |
| Node.js, Python | Mã nguồn thường dùng lại | Native package, runtime và wheel/binary theo architecture |
| .NET hiện đại | Có thể hỗ trợ đa nền tảng | Runtime image và dependency; Windows API nếu có |
| .NET Framework truyền thống | Thường phụ thuộc Windows | Windows image và Windows worker |
| ML, mã hóa, media processing | Tùy pipeline và môi trường | SIMD, accelerator/GPU, driver, hiệu năng thực tế |

Không nên chọn ARM64 chỉ vì kỳ vọng giảm chi phí mà chưa benchmark và thử build image. Các ứng dụng sử dụng native dependency, driver, bộ lệnh SIMD hay binary tải sẵn cần kiểm thử theo từng target.

## 5. Container image phải khớp OS và CPU

OCI registry có thể phát hành một image tag với nhiều biến thể platform thông qua **image index/manifest list**:

~~~text
registry.example.com/team/api:1.4.0
  ├── linux/amd64   -> manifest và layers cho x86-64
  ├── linux/arm64   -> manifest và layers cho ARM64
  └── windows/amd64 -> manifest/layers Windows nếu có build tương ứng
~~~

Khi kubelet yêu cầu runtime kéo image, container runtime chọn biến thể phù hợp với platform của node nếu registry có cung cấp. **Image tag đa kiến trúc không có nghĩa hỗ trợ cả Linux và Windows**: nhiều image chỉ công bố Linux amd64/arm64. Nếu thiếu biến thể phù hợp, quá trình pull hoặc tạo container có thể thất bại.

Kiểm tra các platform được công bố bằng Docker Buildx khi có quyền truy cập registry:

~~~bash
docker buildx imagetools inspect registry.example.com/team/api:1.4.0
~~~

Ví dụ xây dựng image đa kiến trúc **Linux** với builder tương thích và đã đăng nhập registry:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/team/api:1.4.0 \
  --push .
~~~

Lệnh minh họa dùng cú pháp xuống dòng của Bash. Dockerfile, base image và dependencies phải build được cho cả hai target; một số builder cần worker khác kiến trúc hoặc công cụ cross-compilation/emulation. Xây dựng Windows image thường đòi môi trường build Windows phù hợp; không thể mặc nhiên thêm **windows/amd64** vào lệnh trên rồi có image đúng.

Trong production, nên dùng version bất biến hoặc **digest**. Nếu pin digest đa kiến trúc, cần biết đang pin **index digest** (giữ khả năng chọn các platform trong index) hay **manifest digest** riêng một architecture.

## 6. Kubernetes đặt Pod lên đúng node bằng cách nào?

Mỗi node thông thường có nhãn chuẩn:

~~~yaml
kubernetes.io/os: linux
kubernetes.io/arch: amd64
~~~

Có thể xem nhãn và điều kiện của node bằng:

~~~bash
kubectl get nodes -L kubernetes.io/os,kubernetes.io/arch
kubectl describe node <ten-node>
~~~

### 6.1. nodeSelector

Ví dụ Pod chỉ được xét trên **Linux amd64 node**:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: linux-amd64-demo
  namespace: os-arch-lab
spec:
  nodeSelector:
    kubernetes.io/os: linux
    kubernetes.io/arch: amd64
  containers:
    - name: web
      image: nginx:1.27.5
      ports:
        - containerPort: 80
      resources:
        requests:
          cpu: 50m
          memory: 64Mi
~~~

**nodeSelector** yêu cầu **AND** giữa hai nhãn: node phải là Linux và amd64. Nếu chỉ yêu cầu Linux, có thể bỏ nhãn architecture, nhưng cần bảo đảm image và mọi dependency hỗ trợ **tất cả architecture Linux** mà scheduler có thể chọn.

Nếu không có node phù hợp, lệnh tạo Pod vẫn có thể được kube-apiserver chấp nhận, còn Pod sẽ **Pending** vì scheduler không tìm được nơi chạy. API write thành công không đồng nghĩa container đã chạy.

### 6.2. nodeAffinity cho nhiều architecture

Với image Linux hỗ trợ cả amd64 và arm64, có thể dùng affinity:

~~~yaml
affinity:
  nodeAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      nodeSelectorTerms:
        - matchExpressions:
            - key: kubernetes.io/os
              operator: In
              values: ["linux"]
            - key: kubernetes.io/arch
              operator: In
              values: ["amd64", "arm64"]
~~~

Đây là đoạn cấu hình đặt dưới **Pod spec.affinity**. Các **matchExpressions** trong một **nodeSelectorTerm** kết hợp bằng AND; nhiều terms kết hợp bằng OR. Tùy chọn **requiredDuringSchedulingIgnoredDuringExecution** là ràng buộc bắt buộc lúc scheduling. Tùy chọn **preferredDuringSchedulingIgnoredDuringExecution** là ưu tiên mềm.

### 6.3. spec.os.name không tự thay thế scheduling constraint

Pod có thể khai báo OS đích:

~~~yaml
spec:
  os:
    name: windows
  nodeSelector:
    kubernetes.io/os: windows
~~~

**spec.os.name** mô tả OS dự kiến, có ý nghĩa đối với validation và xử lý phù hợp theo nền tảng. Để scheduler lựa chọn đúng OS, vẫn nên khai báo **nodeSelector** hoặc **nodeAffinity** theo **kubernetes.io/os**. Không dựa vào mỗi **spec.os.name** để chọn node.

### 6.4. Taints và tolerations

Ví dụ quản trị viên đặt taint tùy biến cho Windows node pool:

~~~text
os=windows:NoSchedule
~~~

Pod muốn chạy trên pool đó có thể cần:

~~~yaml
nodeSelector:
  kubernetes.io/os: windows
  kubernetes.io/arch: amd64
tolerations:
  - key: os
    operator: Equal
    value: windows
    effect: NoSchedule
~~~

**Toleration cho phép Pod vượt qua taint; nó không tự chọn Windows node.** Taint **os=windows** chỉ là ví dụ về quy ước của cluster, không phải taint mặc định bắt buộc trong mọi cluster.

## 7. Hai manifest Deployment minh họa

Những manifest dưới đây dùng namespace **os-arch-lab**, chỉ chạy trên cluster thử nghiệm đã chuẩn bị. Trong production cần điều chỉnh image/version, resource requests, chính sách bảo mật và các điều kiện môi trường.

### 7.1. Linux Deployment hỗ trợ amd64/arm64

File **linux-web.yaml**:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: linux-web
  namespace: os-arch-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: linux-web
  template:
    metadata:
      labels:
        app: linux-web
    spec:
      os:
        name: linux
      nodeSelector:
        kubernetes.io/os: linux
      containers:
        - name: nginx
          image: nginx:1.27.5
          ports:
            - containerPort: 80
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              memory: 128Mi
~~~

Deployment trên không khóa CPU architecture. Scheduler có thể chọn node Linux amd64 hoặc arm64 nếu đáp ứng các ràng buộc khác. **Trước khi dùng đa kiến trúc**, cần kiểm tra image tag cụ thể và mọi dependency có biến thể hỗ trợ. Nếu chỉ muốn ARM64, thay **nodeSelector** trong Pod template bằng:

~~~yaml
nodeSelector:
  kubernetes.io/os: linux
  kubernetes.io/arch: arm64
~~~

Khi thay Pod template, Deployment sẽ tạo Pod mới theo chiến lược rollout; Pod đang chạy không được “di chuyển” trực tiếp từ CPU amd64 sang ARM64.

### 7.2. Windows Deployment, chỉ áp dụng khi có Windows worker phù hợp

File **windows-diagnostics.yaml**:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: windows-diagnostics
  namespace: os-arch-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: windows-diagnostics
  template:
    metadata:
      labels:
        app: windows-diagnostics
    spec:
      os:
        name: windows
      nodeSelector:
        kubernetes.io/os: windows
        kubernetes.io/arch: amd64
      containers:
        - name: diagnostics
          image: mcr.microsoft.com/windows/servercore:ltsc2022
          command: ["cmd.exe", "/S", "/C"]
          args: ["ping -t 127.0.0.1"]
          resources:
            requests:
              cpu: 100m
              memory: 256Mi
~~~

Image **Windows Server Core ltsc2022** được chọn chỉ để minh họa lệnh cmd trong container Windows. Trước khi triển khai, phải kiểm tra **Windows Server host build, tính tương thích base image, kubelet/containerd và chính sách của cluster**. Nếu host không tương thích với tag **ltsc2022**, cần chọn base image/host đúng ma trận hỗ trợ. Vòng lặp ping là ví dụ kiểm tra tiến trình, không phải workload production. Nếu Windows pool có taint, bổ sung toleration phù hợp.

**Không gộp Linux container và Windows container vào cùng một Pod.** Tất cả container trong một Pod chạy trên **cùng một node** và phụ thuộc môi trường kernel của node đó. Nếu hệ thống gồm dịch vụ Windows và sidecar/agent Linux, hãy thiết kế thành những Pod/Deployment riêng và kết nối qua Kubernetes Service hoặc một cơ chế truyền thông phù hợp.

## 8. Networking, storage, security và autoscaling cũng ảnh hưởng lựa chọn

Chọn node đúng nhãn mới là **điều kiện cần**. Workload còn phụ thuộc khả năng của hệ sinh thái quanh node.

| Hạng mục | Câu hỏi kiểm tra | Hệ quả |
| --- | --- | --- |
| CNI/NetworkPolicy | Plugin có hỗ trợ OS đó và tính năng mạng cần dùng không? | Pod có thể chạy nhưng traffic/policy hoạt động khác dự kiến |
| CSI/volume | CSI driver, filesystem, access mode và mount path có hỗ trợ không? | Pod có thể kẹt ở bước gắn volume |
| Security context | Các tùy chọn Linux/Windows có phù hợp runtime không? | Pod bị từ chối hoặc container không thể khởi động |
| DaemonSet/agent | Logging, metrics, tracing và security agent có image đúng OS/arch không? | Node có thể thiếu giám sát/bảo vệ |
| CPU/memory | Requests/limits có phù hợp tài nguyên khả dụng không? | Pod Pending hoặc thiếu tài nguyên |
| Node provisioning | Node pool mới có đúng nhãn, taint và phiên bản OS không? | Autoscaler có thể không cấp được node phù hợp |
| Availability/rollout | Có đủ node cùng platform để đáp ứng replica, disruption và surge? | Deployment không đạt số replicas Ready mong muốn |

### Phân chia node pool theo platform

Một kiến trúc thường gặp:

~~~text
Cluster
├── linux-amd64-pool
├── linux-arm64-pool
└── windows-amd64-pool  (nếu distribution hỗ trợ)
~~~

Nên dùng nhãn chuẩn **kubernetes.io/os**, **kubernetes.io/arch** để ràng buộc platform và nhãn do tổ chức quản lý để mô tả mục đích node pool. Các taint riêng có thể giúp cô lập pool đặc thù, nhưng phải kết hợp đúng selector/toleration.

### HPA và Cluster Autoscaler làm những việc khác nhau

**HPA** có thể tăng **spec.replicas** theo metrics, nhưng không bảo đảm Pod mới có nơi chạy. Khi pod chỉ cho phép **windows/amd64** mà cluster không còn capacity Windows, Pod vẫn Pending dù HPA tăng replicas. Cơ chế cấp phát node (như Cluster Autoscaler hoặc công cụ tương đương) cần biết **node pool template, nhãn, taint, giới hạn và loại instance** mới quyết định có thể thêm node phù hợp hay không.

Khi một pool scale về 0, việc mô tả nhãn/taint của node mẫu đặc biệt quan trọng để Pod Pending có thể kích hoạt cấp phát đúng loại node. Autoscaling cũng không tự tạo image đa kiến trúc hoặc sửa xung đột Windows host/base image.

### Rollout an toàn trong cụm đa nền tảng

Trước khi nâng image, xác minh image mới có các platform cần thiết. Với ứng dụng chạy cả amd64 và arm64, thử canary theo từng architecture, theo dõi Ready replicas và lỗi native dependency. Khi cần kiểm soát resource requests, rollout hoặc SLO khác nhau theo architecture, có thể tách thành **hai Deployment**. Với Windows/Linux, sự khác nhau về Pod template và image thường khiến việc tách Deployment là lựa chọn rõ ràng.

## 9. Lab thực hành: kiểm tra node và quan sát kết quả scheduling

**Điều kiện:** Có cluster thử nghiệm, kubectl, quyền xem node và quyền tạo Deployment trong namespace lab. Các bước Windows chỉ thực hiện khi có Windows worker và phiên bản image tương thích. Không thêm/xóa taint trên production node chỉ để làm lab.

### Bước 1 — Xem context và nền tảng node

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get nodes -L kubernetes.io/os,kubernetes.io/arch
~~~

Ghi lại node thuộc nhóm **linux/amd64**, **linux/arm64**, **windows/amd64**. Nếu cluster chỉ có Linux amd64, vẫn có thể phân tích YAML ARM64/Windows nhưng không kỳ vọng các Pod đó chạy được.

### Bước 2 — Tạo namespace thử nghiệm

~~~bash
kubectl auth can-i create namespaces
kubectl create namespace os-arch-lab
kubectl auth can-i create deployments -n os-arch-lab
~~~

Nếu không có quyền tạo namespace, dùng namespace được cấp riêng và cập nhật **metadata.namespace** trong manifest. Nếu namespace đã tồn tại, kiểm tra xem đó có phải môi trường lab của bạn không.

### Bước 3 — Kiểm tra manifest và triển khai Linux

~~~bash
kubectl apply --dry-run=server -f linux-web.yaml
kubectl apply -f linux-web.yaml
kubectl -n os-arch-lab get deployments,pods -o wide
kubectl -n os-arch-lab rollout status deployment/linux-web --timeout=120s
~~~

**--dry-run=server** cho phép API server xử lý phép thử mà không lưu kết quả; nó không chứng minh node đã có capacity. Nếu rollout chưa hoàn tất, xem sự kiện thay vì áp dụng lại liên tục.

### Bước 4 — Kiểm tra node thực tế và lỗi scheduling

~~~bash
kubectl -n os-arch-lab get pods -o wide
kubectl -n os-arch-lab describe deployment linux-web
kubectl -n os-arch-lab get events --sort-by=.metadata.creationTimestamp
~~~

Đối chiếu cột **NODE** của mỗi Pod với nhãn OS/arch ở bước 1. Khi Pod Pending, chạy **kubectl -n os-arch-lab describe pod <ten-pod>** để xem scheduler events; khi Pod được gán node nhưng không khởi động, kiểm tra image và kubelet/runtime events.

### Bước 5 — Thử ARM64 hoặc Windows nếu có node hỗ trợ

Thay nodeSelector Linux thành **linux/arm64** như mục 7.1 và áp dụng lại:

~~~bash
kubectl apply -f linux-web.yaml
kubectl -n os-arch-lab rollout status deployment/linux-web --timeout=120s
~~~

Nếu muốn thử Windows và đã xác minh host/image compatibility:

~~~bash
kubectl apply --dry-run=server -f windows-diagnostics.yaml
kubectl apply -f windows-diagnostics.yaml
kubectl -n os-arch-lab get pods -o wide
~~~

Không ép Windows image sang Linux node khi không tìm được Windows worker. Sửa đúng điều kiện môi trường hoặc dừng thử nghiệm.

### Bước 6 — Dọn workload do bài lab tạo

~~~bash
kubectl -n os-arch-lab delete deployment linux-web --ignore-not-found
kubectl -n os-arch-lab delete deployment windows-diagnostics --ignore-not-found
~~~

Chỉ xóa toàn bộ namespace nếu chắc chắn đã tạo riêng cho bài lab và namespace không chứa tài nguyên của người khác.

## 10. Khắc phục sự cố theo tầng

Nên xác định lần lượt: **API có chấp nhận object không? → scheduler có gán node không? → runtime có kéo và tạo container không? → ứng dụng có Ready không?**

| Triệu chứng | Khả năng liên quan | Hướng kiểm tra |
| --- | --- | --- |
| Pod Pending, báo node selector/affinity không khớp | Không có node OS/arch tương thích | So Pod spec và nhãn node |
| Pending, untolerated taint | Pool có taint nhưng Pod chưa được phép | Xem taints của node và tolerations của Pod |
| Pending, insufficient cpu/memory | Node phù hợp không đủ tài nguyên | Kiểm tra requests, allocatable và node autoscaling |
| ImagePullBackOff/ErrImagePull | Image tag, registry, quyền hoặc thiếu platform manifest | Pod events; kiểm tra image index và pull credentials |
| **exec format error** | Binary/entrypoint sai CPU architecture hoặc OS | Kiểm tra build target, image platform và native dependency |
| Windows container không tạo được | Host Windows và base image không tương thích, runtime/cấu hình lỗi | Kiểm tra Windows build, tag image, kubelet/containerd events |
| CrashLoopBackOff | Ứng dụng thoát, command/path/native dependency lỗi | Log, exit code, config và runtime |
| Running nhưng không Ready | Readiness, mạng hoặc dependency lỗi | Pod conditions, logs, events, Service endpoints |

Lệnh kiểm tra hữu ích:

~~~bash
kubectl -n os-arch-lab get pods -o wide
kubectl -n os-arch-lab describe pod <ten-pod>
kubectl -n os-arch-lab logs <ten-pod> --all-containers=true --previous
kubectl get nodes -L kubernetes.io/os,kubernetes.io/arch
~~~

**--previous** chỉ có dữ liệu nếu container từng chạy và có phiên bản trước đó; với image chưa pull được thường phải đọc **Events** thay vì logs.

### Tình huống 1: Pod ARM64 Pending

Pod yêu cầu **kubernetes.io/arch=arm64** nhưng node ARM64 chưa tồn tại, đang thiếu tài nguyên hoặc bị taint. Đọc scheduler events trước khi nghi ngờ binary. Nếu có công cụ cấp phát node, kiểm tra node pool template/taint/giới hạn.

### Tình huống 2: Pod chạy trên ARM64 báo exec format error

Scheduler đã gán node, nhưng entrypoint hoặc một native library được build cho amd64. Kiểm tra OCI image index, target trong Dockerfile/build pipeline và toàn bộ binary native; sửa lại build và phát hành image phù hợp.

### Tình huống 3: Windows Pod được gán node nhưng không tạo container

Kiểm tra base image Windows **ltsc...** với host OS build, container runtime, Windows-specific security context, command, mount paths và events của kubelet. Không thể xử lý bằng cách đổi nhãn Windows thành Linux.

## 11. Quy trình ra quyết định lựa chọn platform

~~~mermaid
flowchart TD
    A["Workload phụ thuộc Windows API/runtime?"] -->|Có| W["Chọn Windows worker phù hợp và Windows image"]
    A -->|Không| B["Ứng dụng và dependency chạy Linux?"]
    B -->|Chưa chắc| T["Kiểm thử runtime/native dependencies"]
    B -->|Có| C{"Image hỗ trợ architecture nào?"}
    C -->|amd64| X["Linux amd64 pool"]
    C -->|amd64 + arm64| M["Benchmark và chọn Linux pool phù hợp"]
    W --> D["Kiểm tra CNI, CSI, security, capacity, rollout"]
    X --> D
    M --> D
    T --> D
~~~

Ví dụ:

- **API Java với dependency thuần Java:** chọn Linux nếu runtime/agent phù hợp; xây dựng image Linux amd64/arm64, kiểm tra JNI và benchmark rồi mới cho phép hai pool.
- **Ứng dụng .NET Framework phụ thuộc Windows DLL:** xây dựng Windows image đúng phiên bản, bố trí trên Windows worker và kiểm tra network/storage plugin trước khi mở traffic.
- **Job xử lý media dùng SIMD đặc thù:** đo hiệu năng và xác minh native binary/accelerator trước khi di chuyển từ amd64 sang arm64; architecture ảnh hưởng cả tính đúng đắn lẫn tốc độ.

Khi đã tương thích, tiếp tục tối ưu giá thành, tài nguyên và HA. Việc cluster có hai loại CPU không tự tạo lợi ích nếu CI/CD không phát hành image tương ứng hoặc workload bị khóa bởi dependency.

## 12. Những nhầm lẫn phổ biến

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “amd64 và arm64 đều 64 bit, một binary chạy được cả hai” | Cần build binary/image đúng tập lệnh hoặc dùng cơ chế tương thích riêng đã được kiểm chứng |
| “Image đa kiến trúc chắc chắn có Windows” | Xem OCI image index; có thể chỉ có linux/amd64 và linux/arm64 |
| “spec.os.name tự làm scheduler chọn đúng node” | Dùng nodeSelector/nodeAffinity để đặt yêu cầu OS rõ ràng |
| “Có toleration là đủ để chọn Windows pool” | Toleration cho phép qua taint; selector/affinity mới ràng buộc platform |
| “kubectl apply thành công tức Pod chạy được” | Kube-apiserver ghi trạng thái mong muốn; scheduler/kubelet/runtime còn phải thực thi |
| “HPA tăng replica thì tự có node ARM64/Windows” | Phải có node pool và cơ chế cấp phát node tương thích |
| “Windows container và Linux sidecar có thể ở chung một Pod” | Các container trong cùng Pod chạy trên cùng node/kernel; tách thành Pod riêng |
| “Image chạy tốt trên Linux x86-64 thì ARM64 chỉ là đổi nhãn” | Cần manifest ARM64 và kiểm tra runtime/native dependency |

## 13. Câu hỏi tự kiểm tra

1. Một Pod cần image **linux/amd64** nhưng scheduler gán vào **linux/arm64** vì manifest không có nodeSelector. Những lớp nào có thể báo lỗi, và cách phòng ngừa là gì?
2. Khác biệt giữa **kubernetes.io/arch: arm64** và **resources.requests.cpu: 500m** là gì?
3. Vì sao **spec.os.name: windows** chưa phải là cách đầy đủ để đặt một Pod lên Windows worker?
4. Khi Windows Pod báo lỗi tạo container dù được gán đúng node, cần xác minh những loại tương thích nào?
5. Tại sao HPA không tự giải quyết tình trạng thiếu node ARM64 hoặc Windows?
6. Khi chuyển một ứng dụng Java từ Linux amd64 sang ARM64, cần kiểm tra những thành phần nào ngoài source code?
7. Vì sao hai dịch vụ Linux và Windows nên chạy thành các Deployment/Pod riêng?

**Ghi nhớ:** Kubernetes thống nhất API và mô hình desired state, nhưng khả năng chạy workload phụ thuộc **OS, kiến trúc CPU, image, runtime, CNI/CSI, tài nguyên và chính sách đặt Pod**. Hãy kiểm tra platform của node, manifest image và sự kiện thực tế của Pod để lựa chọn nền tảng và khắc phục sự cố an toàn.
