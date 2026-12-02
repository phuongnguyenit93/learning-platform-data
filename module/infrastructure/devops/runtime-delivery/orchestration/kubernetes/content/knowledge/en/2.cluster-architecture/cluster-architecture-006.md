# Container runtime, CRI và mối quan hệ với containerd hoặc CRI-O

Một Pod đã được scheduler gán vào Node nhưng vẫn hiển thị `ContainerCreating`. Ai là người tải image, tạo container và khởi chạy tiến trình thực sự? Nếu cluster sử dụng **containerd** thay vì **CRI-O**, kubelet có cần học hai bộ lệnh hoàn toàn khác nhau không? Và tại sao máy chủ có Docker nhưng Kubernetes vẫn có thể báo không kết nối được container runtime?

Để trả lời, cần hiểu một ranh giới kiến trúc quan trọng: **Kubernetes quyết định workload cần chạy như thế nào; container runtime thực hiện vòng đời container trên từng Node; Container Runtime Interface (CRI) là hợp đồng giao tiếp giữa kubelet và runtime đó.** CRI cho phép kubelet dùng một nhóm API thống nhất, trong khi các runtime triển khai chi tiết nội bộ khác nhau.

Đây là một bài thuộc chương **Kiến trúc cụm** của module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Bài tập trung vào tầng thực thi container trên Node, đặt trong bức tranh điều phối Kubernetes từ Pod, Deployment, Service đến networking, lưu trữ, scheduling, RBAC, autoscaling và xử lý sự cố theo trạng thái mong muốn.

## Mục tiêu học tập

Hoàn thành bài này, bạn có thể:

1. Mô tả đúng trách nhiệm của kubelet, CRI, container runtime và OCI runtime.
2. Giải thích các nhóm API trong CRI, đặc biệt là `RuntimeService` và `ImageService`.
3. Phân biệt containerd và CRI-O về mục đích, luồng xử lý và khả năng tích hợp Kubernetes.
4. Nêu quan hệ giữa CRI, OCI, CNI và CSI mà không nhầm lẫn chức năng của chúng.
5. Theo dõi đường đi từ một PodSpec đến container chạy thực tế trên Node.
6. Dùng `kubectl` và, nếu có quyền truy cập Node, `crictl` để quan sát runtime và chẩn đoán lỗi.
7. Lựa chọn và vận hành runtime thận trọng, đặc biệt với socket, cgroup, mạng, image và nâng cấp.

## 1. Container nằm ở đâu trong kiến trúc Kubernetes?

Kubernetes có nhiều thành phần, nhưng chỉ một số trực tiếp tham gia thực thi container:

| Thành phần | Câu hỏi nó giải quyết | Phạm vi |
| --- | --- | --- |
| API server | “Trạng thái mong muốn/hiện tại của Pod được lưu và truy cập qua đâu?” | Control plane |
| Scheduler | “Pod chưa gán Node nên chạy ở máy nào?” | Control plane |
| Các controller, ví dụ Deployment/ReplicaSet | “Cần tạo hoặc duy trì bao nhiêu Pod theo khai báo?” | Control plane |
| **Kubelet** | “Các Pod đã gán cho Node này có đang hoạt động theo PodSpec không?” | Từng Node |
| **CRI** | “Kubelet gọi runtime tạo Pod sandbox, quản lý container và image bằng cách nào?” | Giao diện giữa kubelet và runtime trên Node |
| **containerd hoặc CRI-O** | “Thực hiện các yêu cầu CRI và quản lý vòng đời container trên Node ra sao?” | Từng Node |
| **OCI runtime**, ví dụ `runc` hoặc `crun` | “Tạo/chạy tiến trình cô lập theo mô tả OCI runtime spec thế nào?” | Tầng thực thi container trên Node |
| CNI plugin | “Kết nối Pod vào mạng ra sao?” | Tầng mạng Node/cluster |
| CSI driver | “Cấp/gắn/mount volume theo giao diện lưu trữ ra sao?” | Tầng lưu trữ cluster/Node |

Sơ đồ khái quát:

~~~mermaid
flowchart TB
    API["Kubernetes API server<br/>PodSpec, trạng thái"] -->|"Watch/đồng bộ"| K["kubelet trên Node"]
    K -->|"CRI qua gRPC/socket"| CRI["CRI RuntimeService + ImageService"]
    CRI --> R["Runtime triển khai CRI<br/>containerd hoặc CRI-O"]
    R -->|"gọi / phối hợp"| OCI["OCI runtime<br/>runc, crun, ..."]
    OCI --> OS["Linux kernel<br/>namespaces, cgroups, ..."]
    R -. "cấu hình mạng Pod" .-> CNI["CNI plugin"]
    K -. "phối hợp mount volume" .-> V["Volume manager / CSI"]
    R -. "tải và lưu image" .-> IMG["Registry / image store"]
~~~

Sơ đồ giản lược một số lớp trung gian. Ví dụ, containerd thường dùng **shim** để giám sát vòng đời tiến trình container, CRI-O thường sử dụng **conmon**; tương tác CNI, lưu trữ và logging có thể khác nhau theo phiên bản, cấu hình và bản phân phối Kubernetes. Điều cốt lõi vẫn giữ nguyên: **kubelet không trực tiếp biến image thành tiến trình ứng dụng bằng cách gọi `runc` trong luồng quản lý thông thường**.

### Một Node có thể chạy gì?

Trên một Node Linux điển hình, các tiến trình và dịch vụ có thể gồm:

~~~text
Node worker-1
├── kubelet
├── containerd  HOẶC  crio
│   ├── thành phần quản lý image/container
│   ├── shim/conmon theo runtime
│   └── gọi OCI runtime (runc/crun...)
├── plugin mạng CNI và các thành phần dataplane
├── CSI node plugin (nếu có workload dùng lưu trữ phù hợp)
└── Các tiến trình ứng dụng bên trong container của Pod
~~~

Runtime chạy **trên từng Node**. Cluster có thể hiển thị runtime của mỗi Node bằng `kubectl get nodes -o wide` hoặc qua trường `.status.nodeInfo.containerRuntimeVersion`; thông tin này không có nghĩa toàn cluster chỉ có một tiến trình containerd/CRI-O duy nhất.

## 2. CRI là gì và vì sao Kubernetes cần nó?

**Container Runtime Interface (CRI)** là giao diện do Kubernetes định nghĩa cho giao tiếp giữa **kubelet** và một triển khai container runtime. Giao diện này sử dụng **gRPC** với các lời gọi API theo protobuf, thường qua **Unix domain socket** cục bộ trên Linux. Trên nền tảng khác, cơ chế endpoint cụ thể có thể khác.

Nếu kubelet phụ thuộc trực tiếp vào cách gọi riêng của từng runtime, việc thay hoặc nâng runtime sẽ đòi hỏi thay đổi logic điều khiển trong kubelet. CRI tạo ra hợp đồng chuẩn: kubelet phát biểu **điều cần thực hiện**, runtime lựa chọn **cách thực hiện** phù hợp với công nghệ của nó.

### 2.1. Hai nhóm dịch vụ của CRI

| CRI service | Nhiệm vụ tiêu biểu | Một số RPC thường gặp |
| --- | --- | --- |
| **RuntimeService** | Kiểm tra runtime, tạo/dừng/xóa Pod sandbox; tạo/chạy/dừng/xóa container; đọc trạng thái, thống kê, hỗ trợ thao tác trực tiếp | `Version`, `Status`, `RunPodSandbox`, `StopPodSandbox`, `RemovePodSandbox`, `CreateContainer`, `StartContainer`, `StopContainer`, `RemoveContainer`, `ContainerStatus`, `ListContainers` |
| **ImageService** | Kiểm tra, tải và quản lý image mà container cần sử dụng | `ListImages`, `ImageStatus`, `PullImage`, `RemoveImage`, `ImageFsInfo` |

Danh sách trên minh họa các lời gọi cốt lõi, không phải toàn bộ API. CRI cũng có khả năng phục vụ các thao tác như lấy log, exec, attach, port-forward và thống kê container/Pod sandbox thông qua các lời gọi và cơ chế streaming thích hợp. `kubectl exec` hoặc `kubectl logs` ở phía người dùng đi qua Kubernetes API/kubelet và các đường tích hợp runtime tương ứng; đó **không phải** lệnh gọi trực tiếp từ máy người dùng vào socket CRI.

CRI còn hỗ trợ thông tin về **runtime handler**, cần cho việc chọn cách thực thi container được định nghĩa qua `RuntimeClass`. Handler chỉ hữu ích nếu runtime trên Node đã thực sự cấu hình triển khai tương ứng.

### 2.2. Pod sandbox khác container ứng dụng

Trong CRI, **Pod sandbox** là môi trường thực thi chung cho một Pod, đặc biệt các tài nguyên cô lập mạng mà các container trong Pod cần chia sẻ. Trên Linux, nhiều triển khai dùng một container hạ tầng nhỏ (thường gọi là **pause container**) để duy trì namespace mạng của Pod.

Ví dụ Pod có một container web và một sidecar:

~~~text
Pod "frontend"
├── Pod sandbox
│   └── Network namespace / Pod IP / các tài nguyên chung
├── Container web
└── Container sidecar

web và sidecar chia sẻ mạng của Pod:
  - có thể kết nối nhau qua localhost
  - cùng sử dụng địa chỉ IP mạng của Pod
  - khác PID/filesystem tùy cấu hình namespace và volume
~~~

**Không nên đồng nhất Pod sandbox với toàn bộ Pod hoặc ứng dụng.** `RunPodSandbox` chuẩn bị môi trường cho Pod; `CreateContainer`/`StartContainer` tạo và chạy từng container ứng dụng hoặc init container trong môi trường đó. Phần implementation của sandbox có thể khác giữa runtime và hệ điều hành.

Các container cùng một Pod thường chia sẻ network namespace, nhưng **không tự động chia sẻ mọi namespace, mọi file và mọi tiến trình**. Chúng chỉ cùng dùng volume khi được khai báo và mount tương ứng; có thể bật chia sẻ process namespace bằng cấu hình riêng.

### 2.3. CRI là API, không phải tên của một runtime

**CRI** là giao diện. **CRI-O** là tên một phần mềm triển khai giao diện CRI. Chữ “CRI” xuất hiện ở cả hai khái niệm nên rất dễ gây nhầm:

- “Kubelet dùng CRI” mô tả **giao thức và hợp đồng**.
- “Node chạy CRI-O” mô tả **triển khai runtime cụ thể**.
- “Node chạy containerd” vẫn có thể sử dụng **chính CRI đó**, thông qua thành phần CRI của containerd.

Kubelet không cần dùng một bộ API quản lý Pod riêng cho containerd và một bộ API quản lý Pod khác cho CRI-O, miễn là cả hai cung cấp phiên bản CRI tương thích với kubelet và cấu hình runtime hợp lệ.

## 3. CRI, OCI, CNI và CSI không thay thế nhau

Đây là bốn ranh giới kỹ thuật liên quan tới container nhưng giải quyết bốn bài toán khác nhau.

| Chuẩn/giao diện | Người sử dụng chính | Chức năng | Không chịu trách nhiệm trực tiếp |
| --- | --- | --- | --- |
| **CRI** (Container Runtime Interface) | kubelet ↔ runtime | Vòng đời Pod sandbox/container và image ở Node | Quyết định Node nào được chọn, quản lý Deployment |
| **OCI** (Open Container Initiative) | image tooling, runtime thấp hơn | Đặc tả định dạng image, runtime bundle/config và phân phối artifact | Lập lịch Pod, Service discovery |
| **CNI** (Container Network Interface) | Runtime/network integration ↔ network plugin | Thiết lập và tháo kết nối mạng cho sandbox/container, trả thông tin mạng | Tự chạy ứng dụng, tự tăng số replica |
| **CSI** (Container Storage Interface) | Kubernetes storage components ↔ storage driver | Tích hợp cấp phát, gắn, mount và vòng đời volume theo driver | Tự xử lý container crash, tự cân bằng lưu lượng |

### 3.1. OCI image và OCI runtime có vai trò gì?

Một **OCI image** mô tả các lớp filesystem, manifest/config và metadata cần để phân phối môi trường ứng dụng. Một **OCI runtime** như `runc` hoặc `crun` nhận thông tin cấu hình runtime, thao tác với khả năng của hệ điều hành để tạo tiến trình trong môi trường cô lập, ví dụ Linux namespaces và cgroups.

Chuỗi trách nhiệm giản lược:

~~~text
Image trong registry
    |
    v
CRI ImageService.PullImage
    |
    v
containerd / CRI-O: tải, kiểm tra, lưu image, chuẩn bị filesystem
    |
    v
OCI runtime: tạo / chạy tiến trình theo cấu hình container
    |
    v
Linux kernel: namespaces, cgroups, quyền truy cập, network...
~~~

**`runc` không phải “containerd” hay “CRI-O”.** `runc` là một OCI runtime cấp thấp; containerd và CRI-O là các runtime quản lý container ở tầng cao hơn và có thể gọi `runc`, `crun` hoặc triển khai phù hợp khác.

### 3.2. CNI thuộc luồng tạo Pod sandbox

Để ứng dụng trong Pod có mạng, runtime cần phối hợp với tích hợp mạng/CNI phù hợp. Khi xử lý `RunPodSandbox`, runtime thường thiết lập network namespace, rồi gọi thành phần mạng cần thiết để cấu hình địa chỉ và định tuyến cho Pod.

Một số lỗi thuộc CNI:

- Plugin CNI chưa được cài hoặc cấu hình không khớp.
- Không cấp phát được IP cho Pod.
- Không thể tạo interface hoặc thiết lập route.
- Network policy hay dataplane làm lưu lượng bị chặn mặc dù container vẫn chạy.

Lỗi `FailedCreatePodSandBox` thường xuất hiện ở giai đoạn sandbox/mạng. Điều đó khác lỗi `ErrImagePull`, lỗi start container theo OCI runtime hay ứng dụng crash sau khi chạy.

### 3.3. CSI nằm ở luồng volume

Kubelet chịu trách nhiệm bảo đảm volume cần thiết được chuẩn bị/mount theo PodSpec, phối hợp với các thành phần và CSI driver khi workload dùng lưu trữ hỗ trợ CSI. Runtime nhận cấu hình mount/container để chạy ứng dụng. Vì vậy lỗi gắn volume có thể ngăn container khởi động dù CRI socket và image service đều khỏe.

Không nên quy kết mọi Pod `ContainerCreating` là lỗi containerd/CRI-O. Cần đọc **Events** để xác định giai đoạn đang chờ: mạng, image, sandbox, mount, volume, secret hay bước khác.

## 4. Containerd: runtime tổng quát có tích hợp CRI

**containerd** là một container runtime quản lý vòng đời container và image. Nó cung cấp các dịch vụ liên quan tới image/content store, snapshot filesystem, task/process management và các plugin. Containerd có thể phục vụ nhiều kiểu client và không được thiết kế chỉ dành cho Kubernetes.

Kubernetes giao tiếp với containerd thông qua **thành phần triển khai CRI của containerd**. Tùy phiên bản, cách đóng gói và cấu hình plugin có thể khác nhau, nhưng hợp đồng với kubelet vẫn là CRI.

### 4.1. Luồng xử lý thường gặp

~~~mermaid
flowchart TD
    K["kubelet"] -->|"gRPC CRI"| C["containerd: CRI integration"]
    C --> I["Image/content store<br/>snapshotter"]
    C --> P["Pod sandbox, container và task"]
    P --> SH["containerd-shim"]
    SH --> O["OCI runtime, ví dụ runc"]
    O --> PR["Tiến trình container trên Linux"]
    C -. "Thiết lập mạng Pod" .-> N["CNI integration"]
~~~

Các tầng hay gặp:

1. **CRI integration:** nhận các yêu cầu từ kubelet, diễn giải Pod sandbox và container configuration.
2. **Image/content store:** tải manifest/layer, lưu content và metadata image.
3. **Snapshotter:** chuẩn bị root filesystem cho container, ví dụ dùng OverlayFS khi môi trường hỗ trợ.
4. **Containerd shim:** làm trung gian giám sát task/IO và quản lý vòng đời tiến trình, giúp daemon containerd không phải trực tiếp giữ mọi quan hệ process.
5. **OCI runtime:** khởi tạo container theo OCI runtime specification.

Chi tiết shim và snapshotter phụ thuộc cấu hình, hệ điều hành, phiên bản containerd và runtime được chọn. Không phải mọi Node containerd đều sử dụng cùng một shim, snapshotter hoặc OCI runtime.

### 4.2. Namespace của containerd khác namespace Kubernetes

Containerd có khái niệm **namespace nội bộ** để phân tách metadata/đối tượng giữa các client. Với cách triển khai containerd phổ biến cho Kubernetes, đối tượng do CRI quản lý nằm trong containerd namespace `k8s.io`.

Điều này **khác** Kubernetes Namespace như `default`, `production` hoặc `kube-system`:

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| Kubernetes Namespace | Phân nhóm tài nguyên API Kubernetes và phạm vi áp dụng nhiều chính sách/quyền |
| Containerd namespace | Không gian phân chia metadata/đối tượng bên trong một daemon containerd |
| Linux network namespace | Ranh giới cô lập stack mạng của tiến trình/container |

Không suy ra rằng `kubectl -n production` tương đương `ctr -n production`. Hai chương trình đi vào **hai lớp hệ thống hoàn toàn khác nhau**.

### 4.3. Vì sao `ctr` không phải công cụ chuẩn nhất để chẩn đoán CRI?

Containerd có công cụ dòng lệnh cấp thấp `ctr`. Nó hữu ích cho một số tác vụ chẩn đoán containerd, nhưng không phải API tương tác Kubernetes được chuẩn hóa. Dùng `ctr` không đúng ngữ cảnh có thể gây hiểu lầm vì metadata/namespace hoặc đường đi thao tác khác với những gì kubelet quản lý qua CRI.

**`crictl` phù hợp hơn để quan sát góc nhìn CRI**; nó cũng hoạt động với CRI-O. Nếu cần xem trạng thái đối tượng nội bộ containerd để debug sâu, có thể cân nhắc `ctr` hoặc `nerdctl` với namespace đúng, nhưng phải hiểu rõ rằng đó là công cụ khác lớp và tránh thay đổi trực tiếp workload do Kubernetes quản lý.

## 5. CRI-O: runtime tập trung vào Kubernetes

**CRI-O** là container runtime được thiết kế để triển khai **Kubernetes Container Runtime Interface** và chạy các container theo chuẩn OCI. CRI-O tập trung vào vai trò runtime cho Kubernetes, thay vì trở thành một daemon quản lý container với nhiều loại client như containerd.

### 5.1. Luồng xử lý thường gặp

~~~mermaid
flowchart TD
    K["kubelet"] -->|"gRPC CRI"| O["CRI-O / crio"]
    O --> I["Image storage / image libraries"]
    O --> S["Pod sandbox và cấu hình mạng"]
    O --> CM["conmon"]
    CM --> R["OCI runtime<br/>runc hoặc crun..."]
    R --> P["Tiến trình container trên Linux"]
    O -. "Tích hợp mạng" .-> C["CNI plugin"]
~~~

Các thành phần thường gặp:

- **`crio` daemon:** triển khai CRI, nhận yêu cầu về sandbox, container và image từ kubelet.
- **Image và storage libraries:** tải, kiểm tra và lưu trữ image/layer theo cấu hình.
- **`conmon`:** theo dõi tiến trình container và quản lý một số mặt như vòng đời, exit status, logging.
- **OCI runtime:** thường là `runc` hoặc `crun`, được cấu hình để tạo và chạy tiến trình.
- **Networking integration:** phối hợp với CNI khi tạo/huỷ môi trường mạng Pod.

Các tên thành phần mô tả kiến trúc thường gặp; việc triển khai cụ thể có thể thay đổi theo phiên bản CRI-O và hệ điều hành. Không phải **mọi** node CRI-O đều sử dụng đúng cùng một OCI runtime.

### 5.2. CRI-O không phải “CRI phiên bản nâng cao”

CRI-O và CRI nằm ở **hai tầng khác nhau**:

~~~text
Kubernetes định nghĩa CRI (hợp đồng API)
             |
       kubelet gọi API
             |
    +--------+--------+
    |                 |
containerd         CRI-O
CRI integration     CRI native
    |                 |
 OCI runtime       OCI runtime
    |                 |
  Linux             Linux
~~~

Tên CRI-O gợi ý mối quan hệ giữa **CRI** và **OCI**, nhưng không có nghĩa CRI-O thay thế CRI hay containerd bắt buộc phải dùng CRI-O làm lớp trung gian. **Containerd và CRI-O là hai lựa chọn runtime ở cùng tầng khi kubelet dùng CRI**.

## 6. So sánh containerd và CRI-O để chọn đúng

| Khía cạnh | containerd | CRI-O |
| --- | --- | --- |
| Định hướng | Runtime tổng quát, cung cấp dịch vụ image/container cho nhiều loại client | Runtime tập trung vào triển khai CRI cho Kubernetes |
| Kết nối kubelet | Qua thành phần CRI của containerd | Qua CRI mà CRI-O triển khai |
| Thực thi tiến trình | Thường qua containerd shim và OCI runtime | Thường qua conmon và OCI runtime |
| OCI runtime | Có thể dùng `runc` hoặc runtime khác tùy cấu hình | Có thể dùng `runc`, `crun` hoặc runtime khác tùy cấu hình |
| Image/storage | Dịch vụ content/image, snapshotter của containerd | Cơ chế image/storage do CRI-O tích hợp |
| Công cụ quan sát ở tầng CRI | `crictl` | `crictl` |
| Công cụ đặc thù | `ctr`, công cụ client containerd; `nerdctl` trong môi trường phù hợp | `crio` và công cụ/hệ thống quản trị của bản phân phối; `crictl` cho CRI |
| Mức độ phụ thuộc vào Kubernetes | Có thể phục vụ workload/client ngoài Kubernetes | Chủ yếu thiết kế cho Kubernetes |
| Đánh giá hiệu năng/bảo mật | Phụ thuộc phiên bản, kernel, snapshotter, OCI runtime, CNI và cấu hình | Phụ thuộc phiên bản, kernel, OCI runtime, CNI và cấu hình |

**Không thể kết luận đơn giản “containerd nhanh hơn CRI-O” hay ngược lại** chỉ từ tên runtime. Để chọn cho môi trường thực tế, cần xem tương thích với Kubernetes/bản phân phối, chính sách bảo mật, hệ điều hành, cgroup, phiên bản OCI runtime, khả năng giám sát, hỗ trợ nâng cấp và kinh nghiệm vận hành của đội.

### Những tiêu chí nên xác minh khi lựa chọn

1. **Bản phân phối Kubernetes hỗ trợ runtime nào?** Managed Kubernetes thường quyết định/giới hạn lựa chọn này.
2. **Runtime tương thích phiên bản CRI mà kubelet yêu cầu không?** Cấu hình endpoint có chính xác không?
3. **Hệ điều hành và kernel hỗ trợ gì?** Linux cgroup v2, storage driver, hệ thống mạng và security primitives có thể ảnh hưởng vận hành.
4. **Runtime handler nào được cấu hình?** Nếu cần sandbox mạnh hơn cho một số workload, hãy đánh giá `RuntimeClass` và runtime thích hợp.
5. **Vòng đời image và logging ra sao?** Cần tích hợp registry, xác thực, kiểm soát image, log rotation và giám sát.
6. **Chính sách nâng cấp Node thế nào?** Phải bảo đảm kubelet, runtime, CNI/CSI và phần mềm Node tương thích, có quy trình drain/rollout phù hợp.

Việc đổi runtime trên một Node đang phục vụ workload không nên được coi là “đổi một chuỗi cấu hình rồi restart”. Hai runtime có thể dùng khác kho image, metadata, cách tạo sandbox và cấu hình mạng. Phải có kế hoạch thay thế Node hoặc drain/bảo trì theo khả năng cluster.

## 7. Kubernetes còn liên quan Docker như thế nào?

Lịch sử Docker dễ gây hiểu nhầm khi học CRI:

- **Docker Engine** là một sản phẩm/daemon có CLI `docker` để build, chạy và quản lý container. Nhiều bản Docker Engine sử dụng **containerd** ở bên dưới, nhưng Docker API **không phải** CRI.
- Trước đây Kubernetes có **dockershim** tích hợp để kết nối kubelet với Docker Engine.
- **Dockershim tích hợp đã bị loại khỏi Kubernetes từ phiên bản 1.24.** Vì thế kubelet hiện đại không dựa vào dockershim nội bộ để chạy container thông qua Docker Engine.
- Nếu thật sự cần sử dụng Docker Engine làm runtime cho kubelet, có thể có một adapter CRI bên ngoài như **`cri-dockerd`**, với điều kiện được triển khai và hỗ trợ tương thích. Đây không phải đường mặc định của containerd hoặc CRI-O.

Sơ đồ so sánh:

~~~text
Một đường tích hợp Kubernetes thông dụng:
kubelet → CRI → containerd hoặc CRI-O → OCI runtime

Docker Engine (ví dụ ở máy phát triển):
docker CLI → Docker Engine API → Docker Engine
                                 └→ containerd/OCI runtime theo triển khai

Đường qua Docker Engine nếu chủ động dùng adapter:
kubelet → CRI → cri-dockerd → Docker Engine → tầng runtime
~~~

**Điều không thay đổi:** các nhóm phát triển vẫn có thể dùng Docker hoặc công cụ tương thích để **build image** và đẩy image vào registry, rồi Kubernetes chạy image đó bằng containerd/CRI-O. Khả năng build image và lựa chọn runtime cho Node là hai vấn đề khác nhau.

**Điều cần tránh:** chạy `docker ps` trên Node rồi thấy không có container không đồng nghĩa Kubernetes không chạy Pod; chúng có thể được containerd/CRI-O quản lý, không phải Docker Engine. Hãy kiểm tra đúng Node và công cụ quan sát CRI.

## 8. Từ PodSpec đến tiến trình thực: theo dõi một vòng đời

Giả sử nhóm phát triển gửi Deployment với hai replica ứng dụng web, sau đó controller tạo Pod. Đường đi của **một Pod** thường như sau:

~~~mermaid
sequenceDiagram
    participant U as kubectl/API client
    participant A as API server
    participant C as Controller
    participant S as Scheduler
    participant K as kubelet
    participant R as CRI runtime
    participant N as CNI
    participant O as OCI runtime

    U->>A: apply Deployment
    C->>A: tạo ReplicaSet / Pod
    S->>A: bind Pod vào Node
    K->>A: watch PodSpec đã gán
    K->>R: RuntimeService.RunPodSandbox
    R->>N: cấu hình mạng sandbox
    R-->>K: PodSandbox ID
    K->>R: ImageService.PullImage (khi cần)
    K->>R: RuntimeService.CreateContainer
    R->>O: chuẩn bị/tạo container
    K->>R: RuntimeService.StartContainer
    O-->>R: tiến trình đang chạy
    K->>A: cập nhật Pod/container status
~~~

Sơ đồ mô tả trình tự ý niệm; kubelet có thể kiểm tra image, chuẩn bị volume, secrets và một số điều kiện ở các thời điểm khác nhau tùy thực tế. Runtime có thể tạo container ở trạng thái chưa chạy trước khi nhận yêu cầu `StartContainer`. CNI có thể được tích hợp theo nhiều cách; việc gọi CNI không phải luôn tương ứng một tiến trình duy nhất.

### 8.1. Giai đoạn scheduling

Scheduler lựa chọn Node dựa trên tài nguyên yêu cầu, Node selectors, affinity/anti-affinity, taints/tolerations, topology constraints và trạng thái phù hợp. **CRI không chọn Node**. Khi Pod đã được bind, kubelet ở Node đó mới chịu trách nhiệm đưa Pod tiến tới trạng thái chạy.

### 8.2. Giai đoạn chuẩn bị sandbox và network

Kubelet yêu cầu runtime chạy Pod sandbox. Runtime triển khai môi trường sandbox, mạng và các tài nguyên cấp Pod; CNI thường giúp cấp Pod IP và kết nối dataplane. Nếu thất bại, Pod có thể kẹt `ContainerCreating` và Events nêu `FailedCreatePodSandBox`.

### 8.3. Giai đoạn image

Runtime tìm image cục bộ và tải từ registry nếu cần theo image pull policy. Lỗi DNS, xác thực registry, chứng chỉ, quyền truy cập, tag không tồn tại hoặc rate limit có thể gây `ErrImagePull` rồi `ImagePullBackOff`. Lỗi này chưa chứng minh OCI runtime không tạo được tiến trình: ứng dụng thường chưa tới bước start.

### 8.4. Giai đoạn container

Kubelet yêu cầu tạo container với image, biến môi trường, mounts, security context và tài nguyên được khai báo. Runtime chuẩn bị rootfs qua cơ chế storage/snapshot, gọi OCI runtime để tạo/chạy tiến trình. Các giới hạn CPU/RAM, UID/GID, capabilities, seccomp, AppArmor/SELinux có thể cần hỗ trợ của hệ điều hành và runtime.

### 8.5. Giai đoạn running, probe và tái hòa giải

Kubelet tiếp tục theo dõi container và cập nhật trạng thái về API server. Readiness probe chi phối việc Pod có đủ điều kiện phục vụ traffic qua Service; liveness/startup probe có thể dẫn đến khởi động lại container. Khi Pod bị xóa hoặc hết vòng đời, kubelet yêu cầu runtime dừng/xóa container/sandbox và dọn tài nguyên phù hợp.

Nếu Pod do Deployment quản lý bị mất, **ReplicaSet** mới là controller bảo đảm số lượng Pod mong muốn; runtime **không tự tạo Pod thay thế ở Node khác**. Nếu tải tăng và HPA thay đổi số replica, runtime chỉ triển khai các Pod mới được kubelet giao trên từng Node; CRI **không tự tính số replica để autoscale**.

## 9. Thực hành: kiểm tra runtime Kubernetes đang sử dụng

Phần thực hành chủ yếu dùng **lệnh quan sát, không thay đổi cấu hình runtime**. Các ví dụ phù hợp với Node Linux có containerd hoặc CRI-O; shell và đường dẫn có thể khác giữa hệ điều hành và bản phân phối.

### 9.1. Bước 1 — Quan sát từ Kubernetes API

Trước tiên xác minh cluster/context đích:

~~~bash
kubectl config current-context
kubectl get nodes -o wide
~~~

Trong output của `kubectl get nodes -o wide` thường có cột `CONTAINER-RUNTIME`, ví dụ minh họa:

~~~text
NAME       STATUS   ROLES    VERSION   CONTAINER-RUNTIME
worker-1   Ready    <none>   v1.xx.x   containerd://1.x.x
worker-2   Ready    <none>   v1.xx.x   cri-o://1.x.x
~~~

**Đây là dữ liệu ví dụ, không phải kết quả từ cluster cụ thể.** Thực tế nhiều cluster dùng một loại runtime thống nhất cho tất cả worker Node; thông tin hiển thị phụ thuộc Kubernetes và bản phân phối.

Có thể đọc trường runtime của một Node:

~~~bash
kubectl get node NODE_NAME -o jsonpath='{.status.nodeInfo.containerRuntimeVersion}{"\n"}'
kubectl describe node NODE_NAME
~~~

Thay `NODE_NAME` bằng tên Node thật. Lệnh trên **không** tiết lộ toàn bộ cấu hình socket, cgroup driver hay OCI runtime của Node. Để đọc những chi tiết đó có thể cần quyền truy cập ở tầng máy chủ.

### 9.2. Bước 2 — Đọc tình trạng Pod trước khi đi xuống runtime

Nếu cluster đã có workload thử nghiệm, quan sát:

~~~bash
kubectl get pods -A -o wide
kubectl -n NAMESPACE describe pod POD_NAME
kubectl -n NAMESPACE get events --sort-by=.lastTimestamp
~~~

Trong các lệnh, thay `NAMESPACE` và `POD_NAME` bằng giá trị thực, chọn workload được phép kiểm tra. Cần phân biệt:

- `Pending` do **chưa được scheduler gán Node**: thường phải xem scheduling/resources, chưa vội kết luận runtime lỗi.
- Pod đã có Node nhưng `ContainerCreating`: kiểm tra sandbox, CNI, image, mount và runtime events.
- `ImagePullBackOff`: tập trung registry và image.
- `CrashLoopBackOff`: container đã từng chạy rồi kết thúc lặp lại; cần xem log, exit code, probe, OOM.
- Pod `Running` nhưng `Ready=False`: không đồng nghĩa runtime không chạy container; kiểm tra readiness và kết nối ứng dụng.

### 9.3. Bước 3 — Trên Node Linux, xác nhận socket và dịch vụ

Chỉ thực hiện trên Node **bạn được phép quản trị**. Trong managed Kubernetes, quyền truy cập hệ điều hành có thể bị giới hạn; nếu vậy chỉ sử dụng `kubectl` và hệ thống quan sát do nhà cung cấp hỗ trợ.

Các endpoint phổ biến:

| Runtime | Endpoint CRI thường gặp trên Linux |
| --- | --- |
| containerd | `unix:///run/containerd/containerd.sock` |
| CRI-O | `unix:///var/run/crio/crio.sock` hoặc đường dẫn tương đương qua `/run` |

Đây là ví dụ đường dẫn, không phải giá trị bắt buộc ở mọi bản phân phối. Runtime endpoint mà kubelet dùng phải trỏ tới **dịch vụ thực sự nói CRI**, không phải bất kỳ Unix socket nào có tên giống container runtime.

Nếu Node dùng systemd và bạn có quyền phù hợp:

~~~bash
systemctl status kubelet
systemctl status containerd
systemctl status crio
~~~

Chỉ một trong hai dịch vụ `containerd`/`crio` có thể tồn tại trên Node; lệnh báo không tìm thấy dịch vụ còn lại **không phải lỗi**. Với Node không dùng systemd, kiểm tra qua cơ chế quản lý tiến trình tương ứng.

### 9.4. Bước 4 — Dùng crictl để xem góc nhìn CRI

**`crictl`** là công cụ dòng lệnh tương tác trực tiếp với CRI để chẩn đoán Node. Nó không thay thế `kubectl`, không thao tác qua Kubernetes API và không áp dụng RBAC của Kubernetes cho socket cục bộ. Truy cập socket runtime thường cần quyền hệ điều hành đủ cao.

Ví dụ với **containerd**:

~~~bash
sudo crictl \
  --runtime-endpoint unix:///run/containerd/containerd.sock \
  --image-endpoint unix:///run/containerd/containerd.sock \
  info

sudo crictl \
  --runtime-endpoint unix:///run/containerd/containerd.sock \
  --image-endpoint unix:///run/containerd/containerd.sock \
  pods

sudo crictl \
  --runtime-endpoint unix:///run/containerd/containerd.sock \
  --image-endpoint unix:///run/containerd/containerd.sock \
  ps -a
~~~

Với **CRI-O**, thay cả hai endpoint thành `unix:///var/run/crio/crio.sock` nếu đó là socket thực tế của Node. Có thể cấu hình endpoint mặc định trong `/etc/crictl.yaml` để không phải lặp tham số, nhưng việc sửa file cấu hình cần được thực hiện đúng quy trình quản trị Node; bài này chỉ dùng lệnh đọc.

Một số lệnh quan sát khác:

~~~bash
# Ví dụ khi crictl đã được cấu hình endpoint CRI chính xác.
sudo crictl images
sudo crictl pods
sudo crictl ps -a
sudo crictl inspectp POD_SANDBOX_ID
sudo crictl inspect CONTAINER_ID
sudo crictl logs CONTAINER_ID
~~~

Các giá trị `POD_SANDBOX_ID` và `CONTAINER_ID` là ID do `crictl pods`/`crictl ps -a` trả về, **khác** tên Kubernetes Pod. `inspectp` đọc Pod sandbox; `inspect` đọc container. Lệnh `crictl logs` có thể truy cập log instance container tại Node, nhưng thời gian tồn tại log còn phụ thuộc runtime/log rotation và vòng đời container.

Trong môi trường production, **không** dùng trực tiếp `crictl rm`, `crictl rmp`, `crictl stop`, `ctr tasks kill` hoặc thao tác xóa image để “dọn” workload do kubelet quản lý, trừ khi đang thực hiện quy trình khắc phục sự cố Node đã được xác định rõ. Các thao tác thấp tầng có thể làm lệch trạng thái thực tế và trạng thái mà Kubernetes đang cố duy trì.

### 9.5. Bước 5 — Đối chiếu Kubernetes và CRI

Nếu cần xác định một container của Pod cụ thể, từ API server có thể đọc container ID:

~~~bash
kubectl -n NAMESPACE get pod POD_NAME \
  -o jsonpath='{.status.containerStatuses[*].containerID}{"\n"}'
~~~

Kết quả thường có dạng:

~~~text
containerd://<id>
~~~

hoặc:

~~~text
cri-o://<id>
~~~

Phần `<id>` là container ID; tiền tố là scheme do runtime báo. Trên **đúng Node được gán Pod**, dùng `crictl ps -a` và `crictl inspect` để đối chiếu ID, Pod sandbox, image, thời điểm tạo và exit reason. Nếu đã đổi Pod sang Node khác, bạn phải truy cập **Node mới** để quan sát container mới.

Khi quan sát ID, nhớ rằng:

- **Kubernetes Pod UID** xác định đối tượng Pod trong API.
- **PodSandbox ID** là định danh sandbox do CRI runtime quản lý.
- **Container ID** xác định instance container cụ thể.

Restart container thường làm đổi container ID nhưng vẫn giữ UID Pod. Thay Pod tạo UID mới và sandbox mới. Các ID thuộc các lớp khác nhau nên không nên so sánh chuỗi ID như thể chúng cùng một loại đối tượng.

## 10. Phân tích sự cố theo tầng nào bị hỏng

Khi Pod không khởi động, **đọc Events từ Kubernetes trước**, rồi đi xuống đúng tầng Node. Một lộ trình thực tế:

~~~mermaid
flowchart TD
    A["Pod chưa phục vụ"] --> B{"Pod đã có Node chưa?"}
    B -- "Chưa" --> S["Xem scheduler, quota,<br/>requests, taint/affinity"]
    B -- "Rồi" --> C{"Có lỗi image?"}
    C -- "Có" --> I["Kiểm tra registry, DNS,<br/>imagePullSecrets, tag, cert"]
    C -- "Không" --> D{"FailedCreatePodSandBox?"}
    D -- "Có" --> N["Kiểm tra CRI runtime,<br/>CNI và Pod network"]
    D -- "Không" --> E{"Container đã start?"}
    E -- "Chưa" --> O["Đọc create/start error,<br/>OCI, mount, security, storage"]
    E -- "Rồi" --> P["Xem logs, OOM, probe,<br/>ready/Service endpoint"]
~~~

### Bảng triệu chứng và nguyên nhân cần điều tra

| Biểu hiện | Tầng ưu tiên xem | Dấu hiệu/lệnh hữu ích |
| --- | --- | --- |
| Node `NotReady` với thông báo runtime không hoạt động | Kubelet ↔ CRI endpoint/runtime service | `kubectl describe node`; trên Node xem dịch vụ và log kubelet/runtime |
| Kubelet báo không kết nối được CRI socket | Endpoint/socket/quyền truy cập hoặc runtime chết | Xác minh đường socket thực tế, trạng thái daemon, CRI version |
| Pod `Pending` và `FailedScheduling` | Scheduler/Node capacity | `kubectl describe pod`; requests, taints, affinity, topology, quota |
| `FailedCreatePodSandBox`, lỗi thiết lập mạng | CRI sandbox/CNI | Pod events, kubelet/runtime logs, CNI config/plugin và cấp IP |
| `ErrImagePull` / `ImagePullBackOff` | ImageService, registry, xác thực | Image name/tag, imagePullSecrets, network, registry cert |
| `CreateContainerError` hoặc `RunContainerError` | Cấu hình container/OCI runtime | Pod events, runtime logs, mounts, security context, cgroup |
| `CrashLoopBackOff` | Ứng dụng, probe, tài nguyên | `kubectl logs --previous`, exit code, `OOMKilled`, liveness |
| Pod `Running` nhưng `0/1 Ready` | Readiness/ứng dụng | `kubectl describe pod`, readiness endpoint, dependencies |
| Pod Ready nhưng không kết nối được qua Service | Service/EndpointSlice/CNI/network policy | Selector, EndpointSlice, DNS, dataplane, NetworkPolicy |
| Pod đang chạy nhưng lỗi volume mount | Kubelet volume manager/CSI/storage | `FailedMount`, CSI driver, PV/PVC, quyền gắn volume |

Một ví dụ lỗi socket:

~~~text
kubelet cần CRI RuntimeService
  → runtime endpoint được cấu hình không tồn tại
  → kết nối gRPC thất bại
  → kubelet không thể quản lý container như dự kiến
  → Node có thể báo container runtime chưa sẵn sàng
~~~

Hướng xử lý không phải cứ xóa Pod. Trước hết phải xác minh daemon runtime đang chạy, đường socket hợp lệ, quyền truy cập, version/tương thích API và log.

Một ví dụ lỗi image:

~~~text
RunPodSandbox có thể thành công
  → PullImage thất bại do registry trả unauthorized
  → container chưa được tạo/chạy
  → Pod hiển thị ErrImagePull hoặc ImagePullBackOff
~~~

Hướng xử lý là sửa thông tin registry/imagePullSecrets, image/tag hoặc quyền truy cập. Restart daemon containerd/CRI-O hàng loạt trong trường hợp này thường không giải quyết nguyên nhân.

### 10.1. Nhật ký Node bổ sung điều gì?

Trên Node Linux dùng systemd, nếu có quyền:

~~~bash
sudo journalctl -u kubelet -n 100 --no-pager
sudo journalctl -u containerd -n 100 --no-pager
sudo journalctl -u crio -n 100 --no-pager
~~~

Chỉ xem dịch vụ có tồn tại và liên quan trên Node đang kiểm tra. Kubelet logs thường chỉ ra lời gọi CRI thất bại hoặc lý do không tạo được sandbox/container. Log runtime giúp làm rõ lỗi image, OCI runtime, storage, plugin, kết nối socket hoặc CNI. Lệnh `kubectl logs` lại chủ yếu phản ánh **stdout/stderr của tiến trình ứng dụng**; cả hai nguồn log phục vụ những tầng khác nhau.

Không nhất thiết mọi cluster đều cho phép SSH vào Node hoặc truy cập journal. Khi không có quyền, dùng Pod events, Node conditions và logging/observability được nhà cung cấp quản lý hỗ trợ.

## 11. Vận hành an toàn và tương thích

### 11.1. Socket CRI là bề mặt quyền lực cao

Socket CRI cho phép yêu cầu quản lý image/container trên Node. Người có quyền truy cập socket cục bộ có thể có năng lực ảnh hưởng đáng kể tới workload và môi trường Node. **Kubernetes RBAC kiểm soát truy cập Kubernetes API; nó không tự bảo vệ mọi truy cập trực tiếp tới CRI socket trên host.**

Các nguyên tắc cần áp dụng:

- Giới hạn quyền truy cập Node và socket runtime theo nguyên tắc đặc quyền tối thiểu.
- Không mount socket runtime vào Pod ứng dụng nếu không có nhu cầu đặc biệt đã được đánh giá bảo mật.
- Không mở socket runtime cho mạng bên ngoài chỉ để tiện giám sát.
- Ưu tiên quan sát qua API, công cụ Node được quản trị và hệ thống thu thập metrics/logs.
- Kiểm soát user namespace, capabilities, seccomp, AppArmor/SELinux, read-only rootfs và các security context phù hợp với threat model.

**Sandbox container không mặc định là ranh giới bảo mật tương đương máy ảo.** Các container Linux thường chia sẻ kernel Node. Nếu workload có yêu cầu cô lập mạnh hơn, cần đánh giá RuntimeClass và runtime handler hỗ trợ cơ chế sandbox thích hợp; khả năng thực thi phải được cấu hình thật trên Node.

### 11.2. RuntimeClass chọn handler, không chọn một Node tùy ý

`RuntimeClass` là đối tượng API dùng để gắn một tên runtime handler với Pod. Ví dụ minh họa:

~~~yaml
apiVersion: node.k8s.io/v1
kind: RuntimeClass
metadata:
  name: sandboxed
handler: kata
---
apiVersion: v1
kind: Pod
metadata:
  name: example
spec:
  runtimeClassName: sandboxed
  containers:
    - name: app
      image: nginx:1.27-alpine
~~~

**Không áp dụng nguyên trạng** manifest này nếu cluster chưa có handler `kata` và runtime tương ứng trên những Node có thể được scheduler chọn; tên handler chỉ là ví dụ. RuntimeClass có thể đi cùng cấu hình scheduling/overhead thích hợp, nhưng runtime cụ thể và các Node phải hỗ trợ nó. Một cluster có thể sử dụng các handler khác nhau cho lớp workload khác nhau mà kubelet vẫn gọi CRI.

### 11.3. Cgroup và giới hạn tài nguyên

Kubernetes dựa trên việc kubelet và runtime cấu hình, quan sát cgroups phù hợp để áp dụng requests/limits và quản lý tài nguyên của container. Trên các hệ thống dùng systemd, cần đặc biệt chú ý **cgroup driver** của kubelet và runtime tương thích. Trên các thế hệ Kubernetes/runtime mới hơn, cơ chế phát hiện hoặc truyền thông tin driver có thể khác nhau; hãy theo hướng dẫn của phiên bản và bản phân phối cụ thể.

Đổi runtime mà không kiểm tra cgroup driver, cgroup v1/v2, kernel và cấu hình security/storage có thể gây lỗi tạo container hoặc hành vi resource accounting bất thường.

### 11.4. Nâng cấp và vận hành Node

Trước khi nâng cấp kubelet/containerd/CRI-O:

1. Kiểm tra ma trận hỗ trợ của Kubernetes distribution, runtime, OS và CNI/CSI.
2. Xác minh API CRI mà kubelet yêu cầu được runtime cung cấp; kiểm tra chính xác cấu hình runtime endpoint.
3. Đánh giá ảnh hưởng của nâng cấp tới image store, snapshotter/storage driver, sandbox image, networking và logs.
4. Chuẩn bị kế hoạch thay Node hoặc bảo trì/drain phù hợp, bảo đảm workload có replica trên các failure domain khác.
5. Theo dõi Node conditions, Pod readiness, các Events và metrics sau mỗi đợt triển khai.

Với cluster nhiều Node, cập nhật tuần tự và quan sát workload giúp giảm rủi ro gián đoạn diện rộng. Tuy nhiên, **PodDisruptionBudget chỉ xử lý một số loại gián đoạn tự nguyện**, không bảo vệ trước mọi lỗi runtime hay mất điện Node.

### 11.5. Khi nào thao tác trực tiếp ở runtime?

Trong vận hành bình thường, dùng Kubernetes API để tạo/xóa/scale/rollout Pod và Deployment; kubelet sẽ truyền yêu cầu qua CRI. Tầng runtime nên dùng cho **quan sát và điều tra sâu**, hoặc thao tác cứu hộ Node theo quy trình đã được phê duyệt.

Nếu trực tiếp xóa một container bằng công cụ runtime, kubelet/controller có thể cố tạo lại nó vì trạng thái mong muốn vẫn còn. Khi đang phân tích sự cố, thay đổi thấp tầng trước khi thu thập logs/events có thể làm mất bằng chứng và khiến trạng thái khó giải thích hơn.

## 12. Câu hỏi luyện tập và tình huống

### Câu hỏi tự kiểm tra

1. Vì sao CRI là **giao diện**, còn containerd và CRI-O là **triển khai**? Việc thay runtime ảnh hưởng kubelet như thế nào?
2. Phân biệt `RunPodSandbox`, `CreateContainer` và `StartContainer`. Vì sao Pod sandbox và container ID không phải cùng một đối tượng?
3. Khi Pod có `ErrImagePull`, bạn ưu tiên kiểm tra ImageService, CNI hay ứng dụng? Giải thích.
4. Containerd namespace `k8s.io` có đồng nghĩa với Kubernetes Namespace `kube-system` không? Vì sao?
5. Sự khác nhau giữa `runc`, containerd và CRI-O là gì?
6. Node hiển thị `containerd://...` nhưng `docker ps` trống. Có thể suy ra Pod không chạy không?
7. Nếu Pod đã có Node nhưng Event là `FailedCreatePodSandBox` liên quan CNI, thành phần nào cần điều tra?
8. Vì sao HPA tăng số replica không có nghĩa runtime đang dùng sẽ tự thêm worker Node?
9. Có thể dùng `crictl` trên mọi máy có `kubectl` hay không? Những điều kiện về vị trí, endpoint và quyền cần có?
10. Vì sao thay đổi runtime tại một Node production đòi hỏi kế hoạch bảo trì chứ không chỉ thay tên socket?

### Tình huống thực hành A — Phân định lỗi runtime và ứng dụng

Bạn nhận được:

~~~text
Node worker-3: NotReady
Pod web-1: ContainerCreating
Events: FailedCreatePodSandBox
Kubelet log: unable to connect to runtime endpoint
~~~

Hãy lập thứ tự kiểm tra: tình trạng kubelet, daemon runtime, đường CRI socket và quyền truy cập, sau đó tới phiên bản API và mạng CNI. Tại sao tăng số replica của Deployment chưa phải cách sửa nguyên nhân?

**Gợi ý:** kubelet không gọi được RuntimeService; không thể giả định Pod đã được tạo đúng sandbox/container trên Node. Các Pod khác chỉ giúp duy trì dịch vụ nếu đang ready trên những Node khỏe; vẫn cần khắc phục tầng Node.

### Tình huống thực hành B — Không nhầm CRI với OCI

Một Pod báo:

~~~text
CreateContainerError: OCI runtime create failed
~~~

Lỗi này cho thấy yêu cầu đã đi qua một phần đường CRI, nhưng tầng tạo container theo OCI không hoàn tất. Hãy kiểm tra chi tiết Pod Events và runtime logs, mounts, user/capabilities, seccomp, cgroups và cấu hình container. Vì sao không kết luận ngay “CRI sai phiên bản”?

**Gợi ý:** CRI có thể hoạt động đủ để chuyển yêu cầu đến runtime; lỗi hiện tại phát sinh sâu hơn trong thao tác chuẩn bị/tạo tiến trình. Cần căn cứ vào thông báo đầy đủ để xác định nguồn lỗi.

### Tình huống thực hành C — Chọn runtime

Đội vận hành đang chuẩn bị một cluster dùng Kubernetes và có hai lựa chọn containerd/CRI-O. Hãy lập bảng đánh giá theo: hỗ trợ của bản phân phối, tương thích CRI, khả năng bảo mật, logging, cgroup, OCI runtime, CNI/CSI, image registry, quy trình nâng cấp và năng lực hỗ trợ của đội.

**Gợi ý:** không chọn chỉ dựa vào nhận xét “runtime X nhẹ hơn”. Hãy xác định yêu cầu vận hành và dùng benchmark/kiểm thử trên cấu hình thực tế nếu hiệu năng là yếu tố quyết định.

## Tóm tắt trọng tâm

- **Kubelet** trên Node quan sát Pod đã được gán và gửi yêu cầu quản lý sandbox/container/image qua **CRI**.
- **CRI** là hợp đồng API gồm các dịch vụ như `RuntimeService` và `ImageService`; nó **không phải** một runtime độc lập.
- **containerd** và **CRI-O** là hai lựa chọn runtime có thể triển khai CRI cho Kubernetes. Containerd là runtime tổng quát có tích hợp CRI; CRI-O tập trung vào vai trò runtime của Kubernetes.
- Runtime phối hợp với **OCI runtime** để khởi chạy tiến trình, với **CNI** để cấu hình mạng Pod và cùng các thành phần Kubernetes/**CSI** để đáp ứng nhu cầu lưu trữ.
- Lỗi ở **scheduler**, **CRI socket**, **CNI**, **image pull**, **OCI runtime** hay **ứng dụng** cần được phân biệt bằng Pod Events, Node conditions, `kubectl`, `crictl` và log đúng lớp.
- Vận hành an toàn đòi hỏi bảo vệ socket runtime, tương thích cgroup/API, kiểm soát phiên bản và bảo trì Node theo quy trình.

Điểm mấu chốt của kiến trúc cụm là **tách phần điều phối và trạng thái mong muốn khỏi phần thực thi container cục bộ**. Nhờ CRI, kubelet có thể duy trì một cách tương tác chuẩn với các runtime như containerd hoặc CRI-O, còn đội vận hành có thể xác định đúng tầng sự cố thay vì quy tất cả lỗi Pod cho “Kubernetes” hay “Docker”.
