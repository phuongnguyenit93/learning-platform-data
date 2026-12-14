# Workload GPU, thiết bị tăng tốc và nhu cầu đặc quyền

> **Học phần:** `DEVSECOPS_CONTAINER_SECURITY` — Bảo mật container trong quá trình thiết kế image, build, phân phối, quét lỗ hổng, SBOM, bảo vệ registry, giới hạn quyền Linux, quản lý secrets, chính sách Pod/Kubernetes, runtime monitoring và ứng phó sự cố.  
> **Chương:** Môi trường đặc thù.  
> **Trọng tâm:** Phân quyền **ứng dụng GPU** khác với **thành phần quản trị driver, thiết bị, runtime và node**; cấp phát accelerator bằng Kubernetes mà không lạm dụng `privileged` hoặc mount `/dev`/hostPath bừa bãi; giới hạn rủi ro data exposure giữa các workload và xây dựng kiểm chứng thực tế.  
> **Nguyên tắc lab:** Ví dụ dùng namespace `gpu-lab`, registry `registry.example.invalid`, images, node labels, GPU devices và các đường dẫn giả định. Chỉ chạy lệnh thay đổi trên môi trường học tập đã được cấp quyền; không áp privileged Pod, device pass-through, thay taints hay restart driver trên nodes production.

## 1. Tình huống mở đầu: để chạy GPU, có cần `privileged: true` không?

Một nhóm ML chuyển hệ thống suy luận ảnh từ máy vật lý sang Kubernetes. Họ có image ứng dụng đã được ký và quét lỗ hổng. Khi Pod không tìm thấy GPU, nhóm đề xuất cấu hình:

```yaml
# VÍ DỤ KHÔNG AN TOÀN — tuyệt đối không triển khai nguyên mẫu.
apiVersion: v1
kind: Pod
metadata:
  name: unsafe-gpu-workload
  namespace: gpu-lab
spec:
  hostPID: true
  containers:
    - name: inference
      image: registry.example.invalid/ml/inference@sha256:<approved-digest>
      securityContext:
        privileged: true
      volumeMounts:
        - name: devices
          mountPath: /dev
  volumes:
    - name: devices
      hostPath:
        path: /dev
```

Cách làm này có thể làm một số thư viện “nhìn thấy thiết bị”, nhưng đánh đổi bằng quyền quá rộng. Container có thể tiếp xúc nhiều device nodes, process host và tài nguyên node ngoài yêu cầu thực tế; đồng thời làm mất lợi ích của Pod Security Baseline/Restricted.

**Trả lời ngắn:** Nhu cầu chạy tính toán GPU **không đồng nghĩa ứng dụng phải chạy privileged**. Trong Kubernetes, môi trường được quản trị tốt thường cấu hình driver/runtime và **device plugin hoặc cơ chế cấp phát tài nguyên tương thích**, để Pod yêu cầu accelerator theo API chuẩn. Một số thành phần **hạ tầng** thực sự cần quyền host cao để cài/kiểm driver hoặc quản lý GPU; chúng phải được tách biệt, kiểm soát và audit riêng.

### 1.1. Câu hỏi thực tế

1. GPU device nodes đến từ đâu; ai cho container quyền truy cập?
2. Scheduler thấy tài nguyên accelerator như thế nào?
3. Driver kernel-level và thư viện CUDA/ROCm trong image khác nhau ra sao?
4. `nvidia.com/gpu: 1` có đồng nghĩa GPU được “một tenant sở hữu độc quyền” không?
5. Multi-Instance GPU (MIG), vGPU hoặc time-slicing có ranh giới bảo mật đến mức nào?
6. Cùng một GPU có thể chứa model weights, training data hoặc dữ liệu từ tenant khác không?
7. Những daemon nào buộc chạy privileged, và ai được cập nhật chúng?
8. Nếu device plugin báo GPU nhưng ứng dụng vẫn không chạy, sửa lớp nào?
9. Khi một GPU node bị compromise, có thể tin dữ liệu và driver state không?
10. Cần chứng cứ gì để nói môi trường GPU đã đủ điều kiện production?

## 2. Mục tiêu học tập và tiêu chí đạt

Sau bài học, người học có thể:

- Mô tả hệ thống GPU từ phần cứng, firmware, kernel driver, container runtime, device plugin đến Pod/container.
- Phân biệt GPU workload Pod với GPU driver installer, Operator, plugin, telemetry agent và node administration.
- Giải thích **extended resource** `nvidia.com/gpu` như một ví dụ vendor-specific; hiểu requests/limits và nguyên tắc cấp phát nguyên số.
- So sánh device plugin truyền thống, Container Device Interface (CDI) và Dynamic Resource Allocation (DRA) ở mức kiến trúc.
- Giải thích vì sao GPUs không tự là tài nguyên chia sẻ an toàn giữa tenant khi chỉ dựa vào CPU/memory quotas.
- Đánh giá MIG, vGPU, GPU time-slicing, Multi-Process Service (MPS) và các giới hạn theo vendor/model/driver.
- Viết Pod/Job GPU có securityContext ít quyền, nguồn image và ServiceAccount phù hợp.
- Thiết kế dedicated GPU node pools, taints/affinity, trusted labels và admission authorization.
- Kiểm GPU device access, Linux `/dev` nodes, device cgroups, runtime hooks/CDI và giới hạn của container security settings.
- Bảo vệ host driver, GPU Operator/DaemonSets và thay đổi plugin/firmware.
- Đánh giá quyền IAM, secrets, model weights, data sets, network/storage và attack surface từ CUDA libraries.
- Phân biệt lỗi scheduler Pending, device allocation, image pull, driver ABI, OOM, ECC/Xid/health và lỗi application.
- Tổ chức các lab read-only, manifest review, negative policy tests và diễn tập incident an toàn.
- Xây dựng checklist, bằng chứng nghiệm thu và quyết định GO/HOLD/ISOLATE/ROLLBACK.

### 2.1. Ranh giới quan trọng

**“Pod được cấp GPU” không tự chứng minh “Pod an toàn”, “GPU độc quyền”, “bộ nhớ GPU đã được xóa”, “model không thể bị đọc” hoặc “thành phần driver không cần quyền host”.** Mọi tuyên bố isolation cần gắn với GPU model, partition mode, driver/runtime, kernel/firmware, kiến trúc node và thử nghiệm thực tế.

## 3. Kiến trúc end-to-end: ai thực sự tiếp xúc GPU?

```mermaid
flowchart TD
    Code["ML source, model, dependencies"]
    CI["Protected CI: build, SBOM, scan, sign"]
    Registry["Approved registry + immutable digest"]
    API["Kubernetes API / admission / RBAC"]
    Sched["Scheduler + accelerator resource inventory"]
    Node["Hardened GPU node / node pool"]
    Driver["Firmware + kernel driver + user-space driver ABI"]
    Plugin["Device plugin / DRA driver / allocation mechanism"]
    Runtime["Kubelet + CRI + CDI / vendor runtime"]
    Pod["Non-privileged GPU application Pod"]
    Observe["GPU telemetry + runtime audit + incident response"]
    Code --> CI --> Registry --> API --> Sched --> Node
    Driver --> Node
    Plugin --> Sched
    Plugin --> Runtime
    Node --> Runtime --> Pod --> Observe
```

### 3.1. Host-level components

Kernel drivers tương tác thiết bị PCIe, memory management và device nodes. Node bootstrap, vendor driver installer, firmware management hoặc GPU Operator có thể chạy với quyền host đặc biệt. Đây là tầng có thể ảnh hưởng toàn bộ các Pods sử dụng GPU trên node.

### 3.2. Kubernetes-level components

Device plugin đăng ký tài nguyên hoặc cơ chế DRA hỗ trợ yêu cầu/cấp phát accelerator cho workloads theo API thích hợp. Scheduler đánh giá khả dụng; kubelet/runtime chuẩn bị truy cập device cho container. Trong quá trình đó có thể cần CDI descriptors, device mappings, mount drivers hoặc vendor-specific runtime integration.

### 3.3. Application-level components

App image chứa application binary, framework (PyTorch, TensorFlow...), user-space libraries và model artifacts phù hợp runtime. App có thể chạy UID non-root và không dùng `privileged` nếu driver/plugin/runtime và device access được cấu hình đúng.

### 3.4. Điều gì không nằm trong “GPU resource=1”?

GPU resource request không tự xác minh signatures, không cấp API permissions hợp lệ, không thiết lập NetworkPolicy, không kiểm disk encryption, không bảo đảm accelerator đã scrub dữ liệu và không áp isolation của hypervisor.

## 4. Threat model: phần cứng mạnh đồng nghĩa attack surface mới

| Tài sản | Đường phơi bày | Rủi ro | Kiểm soát bổ sung |
|---|---|---|---|
| Kernel GPU driver | Device ioctls và host kernel modules | Driver vulnerability, host compromise | Driver patch/signature, node isolation, minimal device access |
| GPU device memory | Context/memory reuse, partitioning | Data remnants/cross-tenant exposure | Vendor isolation guarantees, reset/scrub policy, no unsafe sharing |
| Model weights | Container image, PVC, RAM/GPU memory | Intellectual property/data theft | KMS, scoped identity, encrypted storage, network |
| Training data | Data loader, datasets, object stores | Exfiltration, leakage | Data minimization, IAM, egress controls |
| GPU Operator/plugin | Privileged DaemonSets, node runtime | Host-level pivot | Protected image/provenance, RBAC, admission, audit |
| Device nodes | `/dev` GPU/control devices | Device misuse/cross-workload access | Device plugin/CDI, cgroup/device policy, no arbitrary hostPath |
| PCIe/IOMMU/DMA | Device passthrough | Host/memory isolation failure | IOMMU, trusted firmware/hardware, virtualization controls |
| GPU telemetry | Metrics, process information | Tenant metadata leakage | Scoped dashboards/logging, minimal process exposure |
| Build pipeline | CUDA/ROCm native deps, base images | Malicious libraries or signed artifact poisoning | Supply-chain gates and reproducible evidence |
| Node credentials | Registry tokens, cloud instance role | Lateral movement, data exfiltration | Workload identity, metadata protections, least privilege |

### 4.1. Một số đối thủ cần phân biệt

- **Untrusted model job:** chạy mã Python/native kernels tùy ý trên GPU node.
- **Compromised application:** RCE qua inference API, tự gọi driver ioctls.
- **Malicious tenant:** cố co-locate để đọc thông tin hoặc tấn công shared GPU.
- **Compromised GPU plugin/driver:** có quyền node hoặc rộng hơn một application.
- **Insider/platform actor:** có quyền sửa GPU device plugins, NodePool, privileged DaemonSets hoặc firmware.
- **Supply-chain attacker:** sửa driver image, CUDA base, model artifact, training package hoặc CI publisher identity.

### 4.2. Câu hỏi đánh giá trước khi dùng GPU sharing

Tenant có tin nhau không? Có lưu PII/model bí mật trong GPU memory không? Hardware partition nào có cam kết cô lập? Reset/scrub được kiểm thế nào? Driver dùng chung có được patch không? Nếu câu trả lời là “chưa biết”, không chọn time-slicing chỉ vì hiệu suất sử dụng tốt.

## 5. Các loại thiết bị tăng tốc và đặc tính cần kiểm riêng

“GPU workloads” chỉ là một ví dụ của accelerator trong Kubernetes.

| Nhóm thiết bị | Cơ chế sử dụng phổ biến | Điểm an ninh cần review |
|---|---|---|
| NVIDIA GPU | Vendor driver, device plugin/CDI, CUDA, GPU Operator | Driver/firmware, MIG/time-slicing, GPU telemetry |
| AMD GPU | Vendor driver/plugin, ROCm | ROCm/host compatibility, device access, plugin rights |
| Intel GPU | Device plugin/driver, oneAPI/Level Zero | Vendor-specific access, firmware and metrics |
| Google TPU / managed accelerators | Cloud/provider plugin, runtime, special scheduling | Identity, quota, topology, provider isolation guarantees |
| FPGA | Device plugin, board tools, bitstream programming | Signed bitstreams, programmable hardware trust, host device access |
| Specialized inference ASIC | Vendor resource/provider runtime | Firmware, device API, debug/admin interface |
| SR-IOV device/vNIC or RDMA NIC | Device plugins or network operators, VF/VFIO | IOMMU isolation, network segmentation, host DMA and privileges |
| Virtual GPUs | Hypervisor/provider-specific vGPU | Isolation licensing/implementation, management plane trust |

Không áp mọi ví dụ GPU vào TPU/FPGA một cách máy móc. Tài nguyên `nvidia.com/gpu` chỉ là tên extended resource thường gặp khi dùng plugin NVIDIA; với thiết bị khác cần kiểm tên, cấp phát và runtime theo vendor/plugin đã cài.

### 5.1. Thiết bị lập trình được có rủi ro phần mềm thấp tầng

GPU/FPGA accelerator có firmware hoặc driver kernel-level, nên một cuộc tấn công có thể bắt đầu từ app code, đi qua thư viện user-space rồi tới ioctl/driver và ảnh hưởng host. Đây là lý do **đặc quyền host driver** phải được quản lý như cơ sở hạ tầng nhạy cảm.

## 6. Driver kernel, user-space libraries và framework: ba lớp khác nhau

### 6.1. Kernel driver trên node

Nhiều kiến trúc GPU cần module driver kernel và device nodes `/dev/...` trên **host**. App container không nên tự tải kernel module hoặc quản trị kernel chỉ để chạy ML inference. Driver phải được cài bởi platform workflow có ký/xác minh package, compatibility testing, patch, rollback và audit.

### 6.2. User-space libraries trong image

Image thường có framework và các user-space libraries tương thích driver host. “CUDA toolkit version trong image” không nhất thiết bằng phiên bản kernel driver node; các tương thích phụ thuộc vendor/driver/runtime support matrix. Không sửa bằng cách gán privileged mode khi API/ABI không khớp.

### 6.3. Runtime integration

Kubelet/CRI và device allocation integration cấp các thiết bị/driver mounts phù hợp. CDI có thể mô tả cách runtime cấu hình device cho container. Một số legacy setups dựa vào vendor-specific OCI hooks; cần review sự khác biệt và không tự chạy hook từ images không đáng tin.

### 6.4. Phiên bản cần ghi trong evidence

- Node OS/kernel build.
- GPU model, firmware, partition mode.
- Host driver version và vendor stack.
- Device plugin/Operator version, configuration.
- Container runtime/CRI/CDI integration.
- Image digest, CUDA/ROCm/framework versions.
- Kubernetes API/Kubelet version.
- Pod request, allocation result, actual node/GPU mapping.

## 7. Device Plugin API: từ phần cứng tới extended resources

Trong mô hình device plugin truyền thống, một plugin chạy trên node đăng ký với kubelet những tài nguyên thiết bị được hỗ trợ, thông báo health/availability và tham gia cấp phát khi container request. Kubelet quảng bá số tài nguyên vào Node capacity/allocatable dưới resource name của plugin.

### 7.1. Node thấy gì?

Ví dụ khi platform đã cài device plugin tương thích:

```text
status.capacity:
  nvidia.com/gpu: "4"
status.allocatable:
  nvidia.com/gpu: "4"
```

Đây là ví dụ **resource count**, không phải bằng chứng GPU memory còn 4×100% dung lượng, tenant isolation hoặc số accelerator vật lý trong các cấu hình chia/partition.

### 7.2. Resource name là policy surface

Kubernetes cho phép vendor-defined extended resource names. Những tên như `nvidia.com/gpu`, MIG resource names, accelerator-class names hoặc DRA resource claims mang ý nghĩa phụ thuộc plugin/provider. Đừng dựa vào tên resource để khẳng định cách ly an toàn nếu chưa kiểm plugin configuration.

### 7.3. Vai trò Allocate

Khi kubelet cấp phát thiết bị, plugin có thể trả device mappings, mounts, environment variables, CDI devices và dữ liệu cần thiết tùy API/driver. Vì thế plugin cũng là **một mắt xích tin cậy** có thể quyết định Pod tiếp cận phần nào của node.

### 7.4. Điều kubelet/plugin không tự đảm bảo

Không tự bảo đảm firmware trusted, GPU data scrub, IOMMU isolation, app non-root, signer của model và không chặn người có node-admin quyền chạm vào driver/thiết bị.

## 8. Yêu cầu GPU trong Pod: `requests`/`limits` và scheduling

Với extended resource GPU phổ biến, Kubernetes yêu cầu số lượng nguyên và giới hạn allocation theo plugin. Đối với resource `nvidia.com/gpu`, cách phổ biến là khai `limits`; Kubernetes dùng giá trị tương ứng cho requests khi không khai requests. Khi khai cả hai, chúng phải bằng nhau với GPU extended resource theo semantics áp dụng.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: gpu-batch-example
  namespace: gpu-lab
spec:
  containers:
    - name: worker
      image: registry.example.invalid/ml/worker@sha256:<approved-digest>
      resources:
        requests:
          cpu: "1"
          memory: 2Gi
          nvidia.com/gpu: "1"
        limits:
          memory: 4Gi
          nvidia.com/gpu: "1"
```

Mẫu này là **ví dụ cấu trúc** chưa đủ điều kiện security production; image digest placeholder không hợp lệ. Một Pod được cấp `nvidia.com/gpu: "1"` vẫn cần đúng plugin/runtime/driver, secrets, IAM, service account, image trust và hardening.

### 8.1. Một GPU resource không phải “một phần trăm GPU”

Một request 1 không tự nói dùng 1%/10% compute hoặc đặt quota GPU VRAM. Nếu cluster có time-slicing/MIG, ý nghĩa “1” có thể tương ứng GPU physical, một slice/profile hoặc một tài nguyên chia sẻ do vendor configuration quảng bá.

### 8.2. Phân bổ nguyên số và quota

Extended resources thường là số nguyên, không sử dụng requests fractional như `0.5 nvidia.com/gpu` trong mô hình device plugin cơ bản. Để chia sẻ GPU cần cơ chế vendor-specific được thẩm định như MIG, MPS, vGPU, time-slicing hoặc DRA features phù hợp.

### 8.3. CPU, RAM và ephemeral storage cũng quan trọng

GPU Pod tiêu thụ CPU data loading, RAM host, network I/O và local disk. GPU còn trống không đủ để schedule Pod nếu CPU/memory, node affinity, taints, storage topology hoặc quota không đáp ứng.

## 9. Tầng thiết bị: `/dev`, device cgroup, namespace và giới hạn Linux

### 9.1. GPU device nodes là entry point nhạy cảm

Trên Linux, GPU stack thường có device nodes đặc thù vendor như `/dev/nvidia*`, `/dev/dri/*` hoặc `/dev/kfd`. Các đường này khác nhau theo hãng và không phải mọi đường đều nên được expose cho app.

### 9.2. Không mount toàn bộ `/dev`

Mount host `/dev` vào container (đặc biệt read-write) có thể expose rất nhiều thiết bị không liên quan: disks, input, hardware control, runtime interfaces. HostPath `readOnly` vẫn có thể làm lộ thông tin hoặc device semantics không mong muốn; không dùng như cách “nhanh” cho GPU access.

### 9.3. Device cgroup và runtime

Linux device access được kiểm bởi các policy cơ chế cgroups/LSM/runtime và permissions của device nodes; plugin/runtime có thể đưa devices được cấp phát vào container. **Việc thiết bị xuất hiện trong `/dev` không bảo đảm mọi ioctl/operation đều an toàn hoặc user-space không thể khai thác driver.**

### 9.4. `privileged: true` là bước vượt quyền lớn

Privileged containers thường được cho nhiều quyền host/devices/capabilities và bỏ bớt isolation restrictions. Nếu chỉ cần chạy inference, đây là phạm vi vượt yêu cầu. Cần có phân tách rõ giữa “GPU workload cần access đến allocated device” và “node operator cần sửa driver”.

## 10. Phân biệt nhu cầu quyền của app, plugin và driver management

| Thành phần | Quyền thông thường cần xem xét | Có nên là Privileged? |
|---|---|---|
| ML inference/batch application | Access allocated GPU, model/data, network service | **Không mặc định** |
| GPU device plugin | Host GPU discovery, kubelet socket, device metadata | Có thể cần host mounts/permissions; vendor/config-specific |
| Driver installer/operator | Cài kernel modules, đọc/ghi node files | Có thể cần quyền host cao trong phase quản trị |
| GPU metrics exporter | Đọc GPU telemetry/process data | Hạn permissions tối đa; không mặc định privileged |
| GPU reset/diagnostics agent | Quản lý device/node state | Quyền nhạy cảm, JIT/approved node workflow |
| Node administrator | OS/kernel/firmware/driver updates | Quyền node; phải tách khỏi app tenant |
| Model publisher CI | Build, sign, push image/model | Không cần host GPU privilege trừ test runner cụ thể |
| Application developer | Tạo/cập nhật workload trong namespace | Không được sửa Node/Operator policies tùy tiện |

### 10.1. Kiến trúc quyền tối thiểu

Node drivers/Operator có trust boundary cao, chỉ platform owner mới được deploy/update. ML app được cấp **GPU resource** và data permissions cụ thể, chứ không phải node-admin access.

### 10.2. Cần chặn đường nới quyền

App developer không được tự đổi ServiceAccount sang platform service account, patch device plugin DaemonSet, thêm hostPath/privileged, gắn `nodeName`/toleration được bảo vệ hoặc yêu cầu device admin features nếu policy chưa cho phép.

### 10.3. Đừng kết luận “plugin phải privileged” cho mọi vendor

Một số plugin dùng hostPath/kubelet socket/permissions và có thể chạy với cấu hình đặc biệt; cách triển khai thay đổi theo vendor, distribution, CDI/DRA và version. Cần kiểm manifest chính thức và thu hẹp quyền theo deployment thực tế, không tự sao chép privileged DaemonSet từ blog bất kỳ.
## 11. Container Device Interface (CDI): mô tả thiết bị cho runtime

**Container Device Interface (CDI)** là cách mô tả cấu hình thiết bị theo định dạng có thể được các runtime hỗ trợ, giúp cấp phát device nodes, mounts và environment một cách có cấu trúc hơn so với một số cơ chế hook riêng. CDI **không tự là chính sách bảo mật**, mà là một cơ chế tích hợp thiết bị.

### 11.1. CDI giải quyết lớp nào?

Device plugin hoặc DRA driver có thể xác định một thiết bị được cấp phát; runtime cần biết thiết bị đó tương ứng device nodes/mounts/driver libraries nào. CDI hỗ trợ biểu diễn thông tin cần thiết cho bước runtime này, tùy tổ hợp CRI/runtime/vendor.

### 11.2. Điểm tin cậy

- Ai sinh/cập nhật CDI spec files trên node?
- Files có thể khai mount paths hoặc device access ngoài ý định không?
- Node runtime có quyền đọc và dùng CDI specs nào?
- Vendor plugin có được phép ghi vào thư mục CDI host không?
- Có validation/audit khi CDI spec thay đổi?
- CDI devices được trả về có thật sự tương ứng device được cấp cho Pod không?

### 11.3. Không cho app tự quản lý CDI host specs

Application container không cần mount host runtime config hoặc đường dẫn CDI để tự sửa định nghĩa devices. Để platform/device allocation quản lý, giới hạn Node/DaemonSet writes và kiểm change history.

### 11.4. Kiểm tương thích phiên bản

CDI support phụ thuộc container runtime, CRI integration, device plugin API/driver và vendor tooling. Không chỉ thấy tên “CDI enabled” rồi suy workload sẽ được cấp GPU hoặc được cách ly đúng.

## 12. Dynamic Resource Allocation (DRA): thêm khả năng mô hình hóa devices

Kubernetes có cơ chế **Dynamic Resource Allocation (DRA)** nhằm quản lý một số kiểu thiết bị phức tạp bằng mô hình ResourceClaim/ResourceSlice/DeviceClass và driver tương ứng, bên cạnh mô hình device plugin extended resources truyền thống. API names, stability và cách cấu hình thay đổi theo phiên bản Kubernetes: luôn đối chiếu docs của cluster đang chạy.

### 12.1. Điểm khác của DRA

Mô hình yêu cầu tài nguyên có thể biểu diễn attributes/capabilities/topology và policy lựa chọn thiết bị phong phú hơn một con số `nvidia.com/gpu: 1`. DRA thường liên quan driver/operator chuyên trách để publish devices và hỗ trợ prepare/unprepare cho workloads.

### 12.2. DRA không là security sandbox

Một ResourceClaim thành công không chứng minh tenant isolation, dữ liệu GPU đã scrub hay driver không có CVE. Security controls vẫn phải bao gồm device access, node trust, policy admission, image verification, model/secrets handling và runtime telemetry.

### 12.3. Quyền tạo/sửa claims có tác động bảo mật

Nếu một user không đáng tin có quyền yêu cầu device class đặc biệt hoặc thao túng ResourceClaims, họ có thể yêu cầu loại thiết bị không phù hợp hoặc làm cạn pool nhạy cảm. Kiểm RBAC đối với DRA resources, namespace placement, class/driver policy và quotas nơi supported.

### 12.4. Đừng copy DRA YAML của phiên bản khác

DRA API có tiến hóa qua nhiều Kubernetes releases; một ví dụ `resource.k8s.io` của bản cũ có thể không hợp lệ ở bản mới. Với tài liệu này, DRA được mô tả ở mức kiến trúc; khi triển khai, dùng **manifest/schema được vendor và Kubernetes release xác nhận** rồi thử trên sandbox.

### 12.5. Khi nào chọn DRA hoặc device plugin?

| Câu hỏi | Device plugin extended resource | DRA |
|---|---|---|
| Chỉ cần đặt số GPU | Thường đơn giản với plugin được hỗ trợ | Có thể phù hợp nhưng tăng cấu hình |
| Cần attribute/feature selection | Phụ thuộc plugin/resource naming | DRA cung cấp mô hình lựa chọn linh hoạt hơn |
| Có plugin vendor trưởng thành | Có lợi thế vận hành | Cần hỗ trợ DRA driver cụ thể |
| Mức API hỗ trợ trong cluster | Kiểm plugin/kubelet/CRI | Kiểm Kubernetes API feature/stability |
| Yêu cầu isolation | Không tự bảo đảm | Cũng không tự bảo đảm |
| Audit/authorization | Cần admission/RBAC | Cần thêm policies trên claims/classes/drivers |

## 13. GPU Operator, driver DaemonSets và quản trị đặc quyền hạ tầng

Nhiều nền tảng dùng GPU Operator hoặc công cụ tương đương để tự động cài driver, device plugin, container toolkit, monitoring/exporter và feature discovery. Một số workloads của Operator có host mounts, privileged privileges, kernel module operations hoặc quyền Node/DaemonSet rộng.

### 13.1. Vì sao Operator đáng được xem như phần mềm quản trị node?

Một DaemonSet cài/đổi driver có thể tác động kernel, system libraries, device nodes, container runtime configuration và cả Pods khác trên node. Nếu attacker thay image hoặc cấu hình privileged Agent, hậu quả có thể vượt một ML application container.

### 13.2. Kiểm soát tối thiểu

- Cài Operator từ trusted publisher; pin image digest khi workflow hỗ trợ.
- Kiểm signature/provenance/SBOM/CVEs cho operator/driver/plugin images.
- RBAC tối thiểu cho controller và các DaemonSets.
- Hạn `hostPath`, `hostPID`, `hostNetwork`, `privileged` theo nhu cầu đã chứng minh.
- Không cấp application team quyền patch operator/driver image hoặc runtime hooks.
- Node security baseline, kernel version và Secure Boot/module signing nếu hỗ trợ.
- Giới hạn network egress tới registry/vendor/control-plane endpoints.
- Audit thay đổi CRDs, Node labels, taints, DaemonSet templates và runtime config.
- Có driver rollback, canary node pool và recovery image đã kiểm.
- Không log raw cloud tokens, registry credentials hoặc model secrets.

### 13.3. Phân tách namespaces

Ứng dụng GPU có thể ở `ml-prod` với PSS Restricted; Operator/driver agent cần đặc quyền nằm ở `gpu-system` hoặc system namespace được quản trị riêng. Không đặt app và privileged node manager chung namespace chỉ để dễ cấp quyền.

### 13.4. Ngoại lệ PSA không nên lan sang ứng dụng

Nếu node driver Agent thật sự cần hostPath/privileged, dùng system namespace hay exemption với owner và review riêng. Không chuyển toàn bộ namespace ứng dụng sang `enforce=privileged`, vì khi đó mọi Pod của tenant trong namespace có thể yêu cầu host privileges nếu các kiểm soát khác không chặn.

## 14. Pod Security Standards khi có accelerator

**Pod Security Standards (PSS)** vẫn là lớp bảo vệ quan trọng cho GPU applications.

- **Baseline** chặn nhiều cấu hình host access nguy hiểm, ví dụ `privileged: true`, host namespaces, hostPath trực tiếp và capabilities vượt hạn.
- **Restricted** bổ sung Linux non-root, no privilege escalation, drop ALL, seccomp hợp lệ và allowed volume types theo policy version.
- **Privileged** không áp hạn chế PSS; phải dùng cho hệ thống cần host access có quản trị, không làm default cho app GPU.

### 14.1. GPU allocation và PSS là hai phép kiểm riêng

Một Pod đáp ứng Restricted **có thể** được cấp GPU qua device plugin/runtime nếu integration hỗ trợ; Restricted không có quy tắc “cấm mọi accelerator” mặc định. Tuy nhiên, cách plugin inject devices/mounts và runtime thực thi phải được kiểm vì security policies/LSM có thể chặn cấu hình vendor-specific.

### 14.2. Khi GPU app fail Restricted

Nếu Pod khai hostPath `/dev` để tiếp cận GPU hoặc chạy privileged, đúng hướng là **sửa cơ chế GPU provisioning** và PodSpec, không nới namespace app thành Privileged. Một số legacy stacks có thể cần ngoại lệ đã được review hoặc nâng cấp toolchain/driver, không nên ngầm coi mọi app được miễn PSS.

### 14.3. Những thứ Restricted không kiểm

Restricted không kiểm GPU memory isolation, firmware/driver integrity, vendor-specific device sharing, image signature, model provenance, network egress, ServiceAccount IAM hoặc runtime driver exploits.

### 14.4. OS và chính sách phiên bản

Một số field securityContext khác nhau giữa Linux và Windows; accelerator Pod thường tùy hệ điều hành và driver. Dùng PSS version tương thích với cluster và test trên đúng node OS/runtime, không coi YAML Linux áp được cho mọi device platform.

## 15. Pod GPU Linux ít quyền: cấu hình tham chiếu

Một ứng dụng ML trong production thường nên yêu cầu đúng thiết bị và chạy ít quyền. Mẫu sau **chưa thực thi được khi chưa thay digest, chuẩn bị image và plugin**.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: ml-inference-lab
  namespace: gpu-lab
  labels:
    app: ml-inference-lab
spec:
  serviceAccountName: ml-inference
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: inference
      image: registry.example.invalid/ml/inference@sha256:<approved-digest>
      imagePullPolicy: IfNotPresent
      resources:
        requests:
          cpu: "1"
          memory: 2Gi
          nvidia.com/gpu: "1"
        limits:
          memory: 4Gi
          nvidia.com/gpu: "1"
      ports:
        - containerPort: 8080
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
        readOnlyRootFilesystem: true
      volumeMounts:
        - name: cache
          mountPath: /tmp
  volumes:
    - name: cache
      emptyDir:
        sizeLimit: 1Gi
```

### 15.1. Tách điều kiện PSS và điều kiện bổ sung

- `runAsNonRoot`, `allowPrivilegeEscalation: false`, drop `ALL`, seccomp hợp lệ là các yếu tố Restricted Linux quan trọng.
- `readOnlyRootFilesystem: true` và `automountServiceAccountToken: false` là hardening **bổ sung**; không phải toàn bộ điều kiện PSS Restricted bắt buộc.
- GPU allocation `nvidia.com/gpu: 1` là yêu cầu tài nguyên, **không** là chứng thực tenant isolation.
- `emptyDir` giúp writable scratch nhưng dữ liệu nhạy cảm cần encryption/lifecycle/cleanup theo policy.
- Image digest có thể chứng minh bytes cụ thể, còn signer/provenance/SBOM/CVE policy phải kiểm riêng.

### 15.2. Những điều kiện thực tế trước khi chạy

Phải có Namespace, ServiceAccount, trusted GPU node pool, device plugin/runtime compatible, image digest thật, framework/driver compatibility và quotas. Nếu app cần Kubernetes API token, không đặt `automountServiceAccountToken: false` rồi mong workload identity hoạt động; dùng projected short-lived token/audience theo thiết kế được duyệt.

### 15.3. Không chèn hostPath `/dev` hoặc add `SYS_ADMIN` “phòng hờ”

Mọi quyền phải có threat model, lý do, owner, test và expiry. Việc một GPU Pod không thấy device không phải bằng chứng nó cần host-admin privileges.

## 16. GPU batch Job: kiểm template và tính sẵn sàng của node

Với training, batch embedding hoặc ML preprocessing, Kubernetes Job thường phù hợp hơn Pod thủ công. Device request nằm trong `spec.template.spec.containers[*].resources`, còn securityContext và scheduling cũng nằm ở Pod template.

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: gpu-inference-batch
  namespace: gpu-lab
spec:
  backoffLimit: 2
  template:
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: batch
          image: registry.example.invalid/ml/batch@sha256:<approved-digest>
          resources:
            requests:
              cpu: "1"
              memory: 4Gi
              nvidia.com/gpu: "1"
            limits:
              memory: 8Gi
              nvidia.com/gpu: "1"
          securityContext:
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
          volumeMounts:
            - name: scratch
              mountPath: /tmp
      volumes:
        - name: scratch
          emptyDir:
            sizeLimit: 2Gi
```

### 16.1. Job template admission và Pod creation

`kubectl apply` thành công với Job chưa chứng minh Job Pods được scheduler đặt hoặc chạy. Kiểm Job conditions, events, Pending/Failed Pods, image pull, GPU allocation và logs. Nếu PSS/admission từ chối Pod tạo sau đó, controller có thể báo lỗi mà Job object vẫn tồn tại.

### 16.2. Training jobs dài hạn cần checkpoint

Một node GPU bị reset/drain/unhealthy có thể làm job mất tiến độ. Checkpoints nên được ghi vào storage được bảo vệ, có quyền scoped và bản ghi version, không chỉ `emptyDir` (mất dữ liệu khi Pod/node bị thay).

### 16.3. Cần quota resource khác

Đặt GPU request không thay CPU/memory/ephemeral storage/quota. Một Pod cần 1 GPU nhưng thiếu host RAM/CPU hoặc PVC topology vẫn Pending.

## 17. GPU node pool và `taints/tolerations`

GPU nodes thường đắt và chứa nhiều tài nguyên nhạy cảm. Có thể dùng taint để hạn ordinary Pods và affinity để đưa GPU workloads vào đúng node pool.

### 17.1. Node GPU pool có taint

```text
accelerator=gpu:NoSchedule
```

Chỉ là ví dụ. Việc taint cần được quản lý bởi node provisioning workflow và không được thực hiện lên production node tùy tiện.

### 17.2. Pod GPU cần hai phía

```yaml
# Fragment đặt trong Pod spec.
tolerations:
  - key: accelerator
    operator: Equal
    value: gpu
    effect: NoSchedule
affinity:
  nodeAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      nodeSelectorTerms:
        - matchExpressions:
            - key: nodepool.example.invalid/class
              operator: In
              values:
                - gpu
```

Toleration chỉ cho Pod được chịu taint; nó **không ép** Pod tới GPU pool. Required affinity yêu cầu đúng node labels, nhưng chỉ đáng tin nếu labels được provision/bảo vệ đúng. Đối với workload dùng `nvidia.com/gpu`, resource availability cũng thường khiến scheduler chọn node quảng bá GPU, nhưng không vì thế bỏ kiểm trust tier, vendor GPU class hoặc data residency.

### 17.3. Giới hạn của scheduling

`spec.nodeName` có thể bypass filter của default scheduler đối với `NoSchedule`/`PreferNoSchedule`, static Pods đi đường kubelet và special DaemonSet tolerations cần review. Nếu muốn tenant không được phép sử dụng GPU pool, cần **RBAC/admission** giới hạn tolerations, selectors, nodeName, claims và Pod templates — không dùng key/value taint như password.

### 17.4. Trusted node labels

Kubernetes Node authorizer/NodeRestriction hỗ trợ bảo vệ một số nhãn dành cho node isolation khi cấu hình đúng. Không coi nhãn tùy ý `gpu=true` do người dùng/kubelet có thể sửa là chứng thực host đã harden. Kèm NodePool identity và provisioning evidence.

## 18. Multi-Instance GPU (MIG): partition có hỗ trợ isolation, nhưng phải xác minh

Một số GPU NVIDIA hỗ trợ **Multi-Instance GPU (MIG)** để chia GPU vật lý thành nhiều GPU instances theo profile, phần cứng và driver hỗ trợ. MIG có thể cung cấp cách chia compute/memory có mức isolation cao hơn time-slicing đơn thuần, nhưng giới hạn và bảo đảm cụ thể phụ thuộc GPU generation, driver, MIG profile và vendor documentation.

### 18.1. Điều cần biết về MIG

- Không phải mọi GPU NVIDIA hỗ trợ MIG.
- Số instances/profile phụ thuộc thiết bị và cấu hình.
- Resource name của device plugin có thể mô tả profiles khác nhau.
- Thay MIG mode/instances có thể ảnh hưởng hoặc dừng workloads trên node.
- Monitoring và mapping physical GPU→MIG instances cần chính xác.
- Không tự chứng minh không có side channel hoặc firmware exploit.
- Cần verify memory isolation/teardown behavior theo vendor security guidance.

### 18.2. Không nhầm MIG với nhiều GPU thật

Có thể có nhiều logical GPU resources trên một physical GPU. Failure của physical GPU, driver và power/thermal domain có thể ảnh hưởng mọi instances. Số lượng logical resources không đại diện số failure domains độc lập.

### 18.3. Phân vùng không thay authorization

Dù được cấp MIG instance, user vẫn cần đúng workload identity, image trust, secret permissions và egress policy. Từ chối việc một tenant tự chọn instance nhạy cảm qua uncontrolled DRA resource claims/vendor allocation nếu policy yêu cầu.

### 18.4. Nên tách tenant nào?

Với model weights/PII có độ nhạy cao hoặc code untrusted, cân nhắc nodes/VMs/GPUs riêng nếu risk assessment không chấp nhận sharing. Một hãng nói “MIG isolation” không thay bài kiểm về toàn bộ host/system agents.

## 19. Time-slicing và MPS: tăng hiệu suất, không tự tăng độ an toàn

Một số giải pháp cho nhiều Pods chia GPU theo thời gian hoặc qua Multi-Process Service (MPS). Điều này có thể tăng utilization nhưng cũng giảm khả năng phân vùng tài nguyên nghiêm ngặt, tùy vendor, policy và cấu hình.

### 19.1. Time-slicing

Cấp nhiều “replica resources” của một GPU vật lý không có nghĩa mỗi Pod nhận một vùng GPU VRAM riêng cứng. GPU memory contention, scheduling fairness, OOM và side channels có thể vẫn tồn tại. Chỉ sử dụng cross-tenant sharing nếu vendor/platform security review xác nhận mô hình phù hợp.

### 19.2. MPS

MPS có thể cho nhiều CUDA processes chia execution resources theo implementation; isolation và memory protection khác với MIG hoặc GPU passthrough vào VM. Cần kiểm vendor docs và cơ chế fault containment trước khi cho workload không tin cậy cùng một GPU.

### 19.3. `CUDA_VISIBLE_DEVICES` không phải cơ chế cách ly bảo mật

Environment variables hoặc device visibility settings điều khiển cách thư viện hiển thị thiết bị cho process, **không tự là authorization boundary**. Không dùng chỉ một biến môi trường để chứng minh Pod không thể truy cập GPU khác nếu runtime cấp quá nhiều device nodes.

### 19.4. Ma trận lựa chọn

| Mô hình | Lợi ích | Câu hỏi security |
|---|---|---|
| Dedicated physical GPU/node | Dễ giảm cross-tenant sharing | Host/admin/system agents còn chung không? |
| MIG partition | Phân vùng thiết bị supported | Có đảm bảo vendor theo model/profile/driver không? |
| Time-slicing | Utilization cao | VRAM/compute isolation có đủ với tenant không tin? |
| MPS | Chạy nhiều processes hiệu quả | Có shared context/control path/DoS risk nào? |
| vGPU/VM passthrough | Có thể kết hợp hypervisor | IOMMU/hypervisor/firmware threat model? |
| DRA resource selection | Tối ưu scheduling/device choice | Claim authorization và driver trust? |

### 19.5. Default cho dữ liệu nhạy cảm

Không coi time-slicing là phương án an toàn mặc định giữa untrusted tenants. Nếu chưa có chứng cứ isolation, ưu tiên **dedicated GPU/node hoặc cluster** và kiểm soát host/driver đến cùng.

## 20. Bộ nhớ GPU, data remanence và chia sẻ model

GPU memory có thể chứa training batches, embeddings, private model weights, tokenized text hoặc intermediate outputs. Một số APIs/runtime dùng memory pooling và context reuse để tối ưu hiệu năng.

### 20.1. Các câu hỏi bắt buộc

- GPU/partition có memory isolation giữa contexts và tenants không?
- Memory được xóa/khởi tạo khi cấp phát lại theo driver/runtime/hardware guarantees nào?
- Sau crash/reset/driver restart, memory có được xử lý an toàn?
- Có shared memory, IPC handles, P2P hoặc unified memory bypass nào?
- Error/debug dumps, core dumps, profiler traces có chứa data nhạy cảm?
- GPU telemetry hay process list có tiết lộ tenant/model metadata không?

### 20.2. Không dùng “đã delete Pod” như bằng chứng scrub

Xóa Pod hoặc giải phóng GPU allocation **không tự chứng minh** hardware memory đã được scrub đúng policy. Cần kết quả test/guarantee vendor về context teardown, partition reset hoặc node reimage/quarantine khi có incident.

### 20.3. Ví dụ quyết định sharing

Nếu workload chứa dữ liệu thanh toán hoặc proprietary model có giá trị cao, một policy có thể cấm cross-tenant time-slicing và yêu cầu physical GPU dedicated hoặc isolation được đánh giá chính thức. Với data công khai và trusted workloads, có thể chấp nhận sharing để tối ưu chi phí sau review.

### 20.4. Dữ liệu còn tồn tại ở nhiều nơi khác GPU

Checkpoint files, temporary directories, host page cache, CUDA cache, logs, object-store staging, registry layers và monitoring payloads đều cần lifecycle control. Không quá tập trung VRAM mà bỏ qua disk/secrets/network.
## 21. Supply-chain security cho image GPU và ML dependencies

Workload GPU thường có image lớn, nhiều thư viện native, CUDA/ROCm runtime, Python packages, compiler artifacts và model-serving frameworks. Mỗi thành phần bổ sung attack surface.

### 21.1. Những thành phần phải truy vết

- Base image digest và publisher identity.
- CUDA/ROCm/oneAPI runtime và user-space driver libraries.
- Deep-learning frameworks, tokenizers, image/video codecs, model-serving binaries.
- Python/C++ native packages, extension modules, dynamic libraries.
- Downloaded models, adapters, quantization files và custom GPU kernels.
- Model artifacts hoặc checkpoints được fetch lúc khởi động.
- Firmware/driver installer artifacts được platform phát hành.
- Helm charts/Operators/device plugins cùng release digest.

### 21.2. Image signature không chứng minh driver tương thích

Image signed/approved vẫn có thể không chạy nếu driver host quá cũ hoặc GPU không hỗ trợ required instruction/features. Ngược lại, một driver tương thích không chứng minh image không có malware. Tách **trust gate** và **compatibility gate** trong CI/CD.

### 21.3. Tránh tải mã chạy từ internet trong entrypoint

`pip install`, `curl | sh` hoặc download binary vào startup script có thể bỏ qua build-time SBOM/scan/signature. Không cho runtime Pod có quyền ghi release artifact hay fetch executable từ endpoint không kiểm; sử dụng approved artifacts pin digest/hash, allowlist, egress và checksum/attestation.

### 21.4. Models cũng là supply-chain input

Một model file có thể chứa cấu trúc metadata, pickle-like serialized objects hoặc custom code được load trong framework. Không dùng loader cho phép thực thi arbitrary code trên untrusted model artifacts; verify model provenance, format, checksum, registry authorization và version. Việc model weights không phải source code không có nghĩa luôn vô hại.

### 21.5. SBOM và scan có giới hạn

Scanner CVE nhìn thấy nhiều user-space packages, nhưng có thể không mô hình hóa mọi firmware, vendor driver, proprietary GPU library, generated kernel hoặc custom model loader. Document coverage gaps, manual advisories và expiration của security exceptions.

## 22. Build image GPU ít quyền và kiểm tương thích non-root

Có nhiều container images GPU cũ giả định UID 0, quyền ghi `/root/.cache` hoặc chạy package manager khi startup. Cần chỉnh Dockerfile/image thay vì cấp `privileged` khi triển khai.

### 22.1. Nguyên tắc Dockerfile

- Pin base image bằng immutable digest và verify provenance.
- Cài packages ở **build stage**, không chạy apt/pip có quyền ghi production startup.
- Tạo user UID/GID cố định, root-owned binaries, writable directories tách riêng.
- Không copy secrets/model registry tokens vào image layers.
- Không bật shell debug/admin endpoints trong production images.
- Giảm layer chứa compiler/cache; dùng multi-stage khi phù hợp.
- Tạo SBOM và scan image cả OS packages, native libs và Python deps.
- Ký image và attest provenance sau protected build.
- Test image thực với host driver và GPU model đại diện.

### 22.2. Fragment Dockerfile (không phải image hoàn chỉnh)

```dockerfile
# MINH HỌA: thay base bằng image approved đã pin digest thực.
FROM registry.example.invalid/ml/base@sha256:<approved-digest>

RUN groupadd -g 10001 appgroup \
 && useradd -u 10001 -g 10001 -m appuser \
 && mkdir -p /opt/app /tmp/ml-cache \
 && chown -R 10001:10001 /tmp/ml-cache

WORKDIR /opt/app
COPY --chown=10001:10001 . /opt/app
USER 10001:10001
ENV HOME=/home/appuser \
    XDG_CACHE_HOME=/tmp/ml-cache
CMD ["/opt/app/serve"]
```

Image path, digest, account tools và app binary chỉ là placeholders. Để dùng production phải thay bằng exact signed base image, bảo đảm app executable, verified package manager và drivers/user libraries tương thích. Một số images nền tối giản không có `groupadd`/`useradd`; khi đó tạo account trong build stage khác hoặc dùng numeric user.

### 22.3. Test cần thực hiện

- App startup under UID 10001.
- Framework import và GPU detection khi được allocated device.
- Cache writable path và model load.
- Seccomp RuntimeDefault không phá chức năng cần thiết.
- Drop ALL capabilities, no privilege escalation.
- Không mount hostPath `/dev`; app thấy đúng allocated devices.
- Không cần outbound Internet ngoài allowlist.
- Graceful shutdown, checkpoint, readiness và restart behavior.

### 22.4. Non-root không chứng minh GPU IOCTL không nguy hiểm

Ngay cả UID non-root vẫn có thể thực hiện device ioctls trên GPU node được cấp quyền. Driver và firmware vẫn là bề mặt tấn công nên host isolation và patching không thể bỏ.

## 23. Patch driver, firmware và container runtime theo vòng đời

Host GPU drivers chạy ở mức đặc quyền nên mọi thay đổi cần quản trị như cập nhật kernel/runtime.

### 23.1. Kiểm trước release

1. Xác định GPU model/generation và firmware baseline.
2. Kiểm host kernel version, distribution, Secure Boot/module-signing requirements.
3. Kiểm vendor driver release notes/advisories.
4. Kiểm tương thích CUDA/ROCm/oneAPI và container runtime.
5. Kiểm device plugin/CDI/DRA driver/Operator versions được hỗ trợ.
6. Xác định workloads chịu tác động (MIG profiles, vGPU allocations, topology).
7. Kiểm signed driver/operator images và installation source.
8. Chuẩn bị canary node group, maintenance window, rollback.
9. Kiểm node drain/PodDisruptionBudget/stateful workloads và active training jobs.
10. Ghi evidence trước/sau cho GPU health và security profiles.

### 23.2. Không patch tất cả GPU nodes cùng lúc

Driver reload/reset có thể gián đoạn cả node workloads. Với distributed training, mất một rank có thể làm cả job fail; checkpoint/suspend/resume cần được lên kế hoạch. Canary đúng GPU model/firmware và framework compatibility trước khi mở rộng.

### 23.3. Secure Boot và driver signing

Nếu môi trường dùng Secure Boot và signed kernel modules, installer phải làm đúng quy trình trusted keys/module signatures. Không tắt Secure Boot để khắc phục driver load failure một cách mặc định; hỏi platform/security owner để xử lý package signing/firmware support.

### 23.4. Quản lý lifecycle hardware hỏng

GPU ECC errors, reset failures, nhiệt độ, driver Xid/vendor errors hoặc faults có thể yêu cầu cách ly node/GPU. Không luôn khôi phục bằng restart Pod; có thể phải thay card/node hoặc kiểm board firmware.

## 24. Workload identity, Kubernetes Secrets và model registry access

GPU Pod thường tải models từ private registry/object storage và nhận dataset qua bucket/PVC. Quyền truy cập này **khác** với quyền sử dụng GPU hardware.

### 24.1. Tách danh tính

| Actor | Quyền hợp lý | Không nên có |
|---|---|---|
| GPU application | Đọc model version approved, dữ liệu phục vụ job, ghi output scoped | Quyền patch Node/DevicePlugin/Operator |
| Node/kubelet | Pull signed images từ registries được duyệt | Image push/delete/admin |
| Device plugin/Operator | Node discovery và device lifecycle cần thiết | Đọc toàn bộ business data/model secrets |
| Training data pipeline | Đọc input datasets, ghi checkpoint đúng project | Registry release publisher admin |
| Model publisher | Ký/promote model artifacts qua protected release | Node GPU admin hoặc secret đọc dataset production |
| Telemetry exporter | GPU health/process metrics cần thiết | Cloud IAM data admin hoặc API secrets |
| Break-glass engineer | JIT node diagnostics có audit | Token vĩnh viễn dùng chung |

### 24.2. ServiceAccount token là tài sản nhạy cảm

Không mount Kubernetes API token nếu application không dùng API. Nếu cần workload identity/federation, dùng token theo issuer/audience/TTL được provider hỗ trợ và permissions nhỏ nhất, không tắt automount rồi sửa bằng static admin key trong image.

### 24.3. Model registry credentials

Không đưa Hugging Face/private model repo credentials, cloud keys hoặc DB passwords vào command arguments, image layers hay Helm values version-control. Dùng secret manager, projected tokens hoặc workload identity; đặt mount/permissions rõ và kiểm egress. ImagePullSecrets dùng cho kubelet pull image, không phải credential để app tự tải model nếu không có cơ chế riêng.

### 24.4. Không coi GPU node riêng là ranh giới IAM tự động

Một node IAM role có thể áp cho mọi Pod trên node hoặc metadata service nếu cấu hình sai. Dùng application workload identity, node metadata endpoint protections và tách GPU node pools theo trust tier.

## 25. GPU networking: RDMA, GPUDirect và tập quyền đặc biệt

Training phân tán có thể dùng RDMA, InfiniBand, GPUDirect hoặc SR-IOV để giảm latency, tăng throughput. Những tính năng này đi qua host NIC drivers, IOMMU, device plugins/CNI hoặc network operators, tăng thêm attack surface.

### 25.1. Không đánh đồng GPU access và NIC passthrough

Một GPU resource request không tự cấp RDMA VF, network namespace quyền cao hay hostNetwork. Networking accelerator thường là **tài nguyên riêng** với plugin/DeviceClass/NetworkAttachmentDefinition hoặc cấu hình vendor-specific.

### 25.2. Rủi ro và kiểm soát

- **DMA/PCIe:** cần IOMMU và isolation settings đã thẩm định.
- **SR-IOV VF mapping:** mỗi workload chỉ nhận VF/quyền cần thiết.
- **Fabric segmentation:** không để tenant không đáng tin có RDMA access tới dữ liệu hoặc peers khác.
- **Node privileges:** hạn CAP_NET_ADMIN, hostNetwork, privileged và host NIC mounts.
- **CNI/operators:** image provenance, RBAC, host security.
- **Observability:** flow/audit trên data plane nhanh có thể thiếu nếu không được thiết kế.
- **Availability:** fabric/driver failure có thể gây hang cả distributed job.

### 25.3. Ưu tiên kiến trúc thay workaround

Nếu một training Pod cần `privileged: true` chỉ để setup network, xem việc cấu hình network attachment và VF ở **platform level** trước, thay vì cho untrusted ML code quyền quản trị toàn bộ node.

### 25.4. GPUDirect không là cơ chế mã hóa

Đường truyền data nhanh không tự có confidentiality, authentication hoặc segmentation. Cần hiểu bảo vệ transport/fabric của vendor và service authorization theo trust model.

## 26. Scheduling GPU: placement, topology và fairness

Scheduler thường dựa tài nguyên báo cáo và node constraints; bản thân scheduling không đo được mọi thông số accelerator như fragmentation, MIG sharing, GPU-to-NIC topology hay model weights residency nếu không có plugin/driver/scheduler extension tương ứng.

### 26.1. Node labels và taints

Node pool có label `nodepool.example.invalid/class=gpu-secure` và `accelerator=gpu:NoSchedule` có thể giúp dành pool riêng. Nhưng toleration chỉ nói Pod chấp nhận taint; cần required affinity cho strict workload placement và admission để ngăn untrusted Pod tự thêm toleration.

### 26.2. Topology cần quan tâm

- GPU↔GPU NVLink/PCIe connections.
- GPU↔NIC locality (khi dùng RDMA/GPUDirect).
- NUMA and CPU memory locality.
- Zone/region placement so với datasets/storage.
- MIG/vGPU partition profiles hoặc exclusive device selection.
- Network latency giữa distributed workers.

### 26.3. Availability khi đặt điều kiện cứng

Nếu Pod cần một GPU model cụ thể ở pool/zone đã approved mà pool hết capacity, Pending là trạng thái bảo toàn policy tốt hơn fallback general node. Có thể cần autoscaler, capacity reservations, DR node pool hoặc workload queue.

### 26.4. GPU utilization không nên thắng confidentiality

Một scheduler hoặc quota system tối ưu packing có thể tăng cross-tenant sharing. Với workloads chứa model/data nhạy cảm, hard isolation constraints phải được ưu tiên so với utilization.

## 27. Quota, priority, preemption và GPU cost governance

### 27.1. ResourceQuota

Kubernetes có thể dùng `ResourceQuota` để giới hạn tổng requests/limits extended resources trong namespace, tùy cách khai resource và phiên bản. Việc kiểm quota giúp tránh một tenant chiếm hết GPUs, nhưng không tự tách GPU VRAM hoặc ngăn malicious runtime device calls.

### 27.2. PriorityClass/preemption

PriorityClass có thể tác động scheduler preemption cho Pods chờ tài nguyên. Một Pod high-priority không tự được phép dùng privileged device class hoặc sensitive GPU node. Hạn ai được dùng high-priority classes khi chúng có khả năng làm gián đoạn workloads khác.

### 27.3. Job queues và fair sharing

Kueue, Volcano hoặc scheduler extensions có thể hỗ trợ batch admission/queuing và gang scheduling theo cấu hình. Chúng **không tự là** multi-tenant security enforcement; cần RBAC/admission và tenant budgets riêng. Xem resource queue identity và permissions khi chọn.

### 27.4. GPU memory không có quota Kubernetes tương đương RAM host mặc định

Kubernetes `limits.memory` chủ yếu kiểm **host memory** của container, không tự đặt hard quota GPU VRAM của mọi vendor setup. VRAM quotas/partitioning cần support của GPU/hardware/runtime framework và monitoring tương ứng.

### 27.5. Kiểm denial-of-service

Một workload có thể tạo GPU OOM, bão hòa compute, chiếm PCIe/network bandwidth hoặc gây driver reset. Tách trust tiers, quota, job timeouts, framework limits và health monitors để giảm ảnh hưởng tenant khác.

## 28. Admission policy cho GPU workloads: quyết định dựa identity, không dựa tên thiết bị

Một chính sách triển khai an toàn nên kiểm:

1. Workload namespace/ServiceAccount/owner được dùng GPU pool không?
2. Pod chỉ yêu cầu approved GPU resource/DeviceClass/MIG profile?
3. Pod có `privileged: false`, không hostPath `/dev`, không hostNetwork/hostPID trái quy định?
4. Required nodeAffinity có chọn trusted GPU node pool?
5. Pod có image digest/signature/provenance/scan gates đạt?
6. Device plugin/runtime/CDI và Operator có approved release?
7. Pod không mount runtime/kubelet sockets hoặc Node credentials?
8. Secrets/model registry access và egress có scope đúng?
9. Không có wildcard toleration hoặc direct `spec.nodeName` unauthorized?
10. Operator/platform agent privileged exceptions được tách riêng?

### 28.1. Policy intent (không phải schema chạy trực tiếp)

```yaml
# PSEUDOCODE: chuyển thành CEL/webhook/Kyverno/Gatekeeper theo bản hỗ trợ.
gpu_workload_policy:
  authorized_identities:
    namespaces: [ml-prod]
    serviceAccounts: [ml-inference]
  allowed_resource_classes:
    - nvidia.com/gpu
  approved_node_pool: gpu-secure
  require:
    - image_digest_pinned
    - approved_image_signer
    - restricted_pod_security
    - exact_gpu_toleration
    - required_trusted_node_affinity
    - no_host_device_mounts
    - approved_model_identity
  deny:
    - privileged_app
    - hostPath_dev
    - untrusted_device_class
    - unapproved_direct_nodeName
    - unsigned_driver_or_plugin
  audit:
    - actor
    - pod_uid
    - gpu_resource
    - node_identity
    - policy_version
```

Đây là **đặc tả ý định**, không áp trực tiếp vào Kubernetes. Một số controls yêu cầu API access tới NodePool, image provenance hoặc model registry và không được PSA cung cấp mặc định; phải thiết kế policy engine/metadata evidence phù hợp.

### 28.2. Không trộn operator policy và app policy

Một driver DaemonSet đặc quyền có thể cần namespace/exception được duyệt, nhưng app tenant không được thừa hưởng exception đó chỉ vì cùng sử dụng GPU. Policy phải dựa actor và workload purpose, không chỉ resource name.

### 28.3. Negative authorization tests

Untrusted Pod yêu cầu GPU sensitive pool → DENY; untrusted Pod khai privileged/hostPath devices → DENY; approved Pod có resource request và security context đúng → ALLOW (nếu các policies khác đạt). Test deny phải thất bại **vì policy**, không phải vì malformed YAML, resource quota hoặc image không tồn tại.

## 29. Audit và GPU telemetry: theo dõi thiết bị được cấp lẫn hành vi thực

### 29.1. Sources để nối sự kiện

| Nguồn | Thông tin quan trọng |
|---|---|
| Kubernetes API audit | Pod create/update/bind, privileged fields, Node/DeviceClass updates |
| Scheduler events | Resource availability, taints/affinity, failed scheduling |
| Kubelet/device plugin logs | Registration, health, allocation errors |
| CRI/CDI runtime | Device injection, runtime configuration failures |
| GPU driver/OS logs | Driver load, Xid/ECC errors, device resets |
| GPU exporter | Utilization, VRAM usage, power, health, partition metrics |
| Operator/controller logs | Driver/plugin rollout, node changes |
| Registry/CI | Image digest, signer, artifact provenance |
| Object store/model registry | Model/data access identity, version, denied requests |
| Network/host telemetry | Egress, runtime socket/host mount activity |

### 29.2. GPU exporter không tự là security detector

Metrics như GPU utilization/VRAM có thể hỗ trợ capacity và phát hiện bất thường, nhưng không tự chứng minh exfiltration, memory safety hoặc tenant isolation. Cần correlation với Pod→Node/GPU allocation, cloud identity, registry/model access và runtime process telemetry.

### 29.3. Tránh làm lộ dữ liệu trong logs

GPU process lists, profiler traces, model names, paths, error stacks và memory dumps có thể chứa customer data hoặc tên model độc quyền. Bảo vệ retention, RBAC, redaction và ticket attachments; không đưa tokens/weights vào SIEM công khai.

### 29.4. Những tín hiệu bất thường đáng cảnh báo

- Untrusted Pod yêu cầu resource class hoặc node GPU nhạy cảm.
- Container GPU chạy privileged hoặc có hostPath `/dev` ngoài allowlist.
- Driver/device plugin image/DaemonSet thay ngoài protected change.
- GPU reset/health errors tăng bất thường hoặc after user-initiated operations.
- Pod dùng GPU ở node pool sai trust tier.
- Device allocation khác resource count/partition dự kiến.
- VRAM/capacity sử dụng đột biến ngoài workload baseline.
- Model artifact bị fetch từ endpoint không được phép.
- Cloud/node IAM credentials bị dùng ngoài node/workload dự kiến.

## 30. Troubleshooting: Pod GPU Pending, Failed hoặc chạy CPU-only

Đừng sửa mọi lỗi bằng cách bật `privileged`. Trước hết phân biệt **admission**, **scheduler**, **device allocation**, **driver/runtime**, **image/application** và **hardware health**.

| Triệu chứng | Lớp nguyên nhân | Kiểm chứng thích hợp |
|---|---|---|
| `Insufficient nvidia.com/gpu` | Scheduling/capacity | Node allocatable, taints/affinity, other GPU requests |
| Không thấy extended GPU resource | Device plugin/driver/node | Plugin registration, node health, GPU inventory |
| Pod Pending vì taint | Placement | Exact toleration key/value/effect |
| Pod Pending vì node affinity | Placement | Trusted labels và required expressions |
| `Forbidden: violates PodSecurity` | Admission | Privileged/hostPath/securityContext/namespace PSS |
| ResourceQuota exceeded | Kubernetes quota | Requests/limits extended resource quotas |
| Device allocation failure | Device plugin/runtime | Kubelet/device plugin events |
| CDI device missing | Runtime integration | CDI specs, CRI support, plugin version |
| Driver not found/incompatible | Node host / image | Kernel driver vs user-space ABI |
| Container image pull error | Registry/trust/transport | imagePullSecrets/CA/digest/authz |
| `CUDA initialization error` | Driver/runtime/device health | Vendor diagnostics, allocation, ABI |
| Framework falls back to CPU | App logic/visibility | GPU detection, environment, allocated device |
| GPU OOM | VRAM/model architecture/sharing | VRAM metrics, batch size, partition mode |
| Host OOM | Container memory | Cgroup memory usage, Pod limits |
| Xid/ECC/driver reset | Hardware/driver | Host/vendor logs, maintenance/replace |
| Node NotReady after driver upgrade | Node bootstrap/kernel/runtime | OS logs, module signing, kernel/driver status |
| Training job hangs | Network/RDMA/topology | NIC/fabric, distributed ranks, timeout logs |
| MIG profile unavailable | Partition config/capacity | MIG inventory, plugin resource names |
| Reclaimed/evicted job loses progress | Job lifecycle | Checkpoint durability and retry design |

### 30.1. Thứ tự điều tra an toàn

1. API resource được nhận hay bị RBAC/admission deny?
2. Pod đã gán node chưa, có resource allocatable nào?
3. GPU resource name/request hợp lệ đúng plugin?
4. Taints, node affinity, quotas, available capacity và topology có match?
5. Device plugin/DRA driver/Operator có khỏe trên node đó?
6. Driver/firmware/kernel/CRI/CDI version tương thích?
7. Image digest/registry credentials/TLS có đúng?
8. Container thật có được cấp allocated device không?
9. Framework/user-space libraries có tương thích GPU?
10. GPU health, VRAM, ECC/Xid, power/thermal và sharing profile?
11. Network/storage/model loading và host CPU/RAM có đủ?
12. Sửa đúng tầng và chứng minh sau sửa app **không** cần host privileges.

### 30.2. Lệnh read-only cơ bản

```bash
kubectl -n gpu-lab get pods -o wide
kubectl -n gpu-lab get events --sort-by=.metadata.creationTimestamp

# Chỉ xem metadata/node resource list, không lấy Secrets.
kubectl get nodes -o custom-columns=NAME:.metadata.name,READY:.status.conditions[-1].type
kubectl -n gpu-lab describe pod ml-inference-lab
```

Cột custom READY ở ví dụ có thể không xác định chính xác tình trạng `Ready=True` vì thứ tự `status.conditions` không phải một cam kết stable. Dùng `kubectl get nodes` hoặc query condition type/value để kiểm node Ready thực. Rà soát outputs trước khi chia sẻ vì annotations, logs và image references có thể chứa thông tin nội bộ.

### 30.3. Phân biệt failure modes

- `Pending` với `Insufficient GPU` → capacity/allocatable/scheduler, không phải thiếu privileged.
- `CrashLoopBackOff` sau driver upgrade → kiểm ABI, frameworks, seccomp/device runtime.
- GPU utilization bằng 0 → có thể app không dùng GPU hoặc chưa tới phase compute, không tự chứng minh isolation.
- `NVIDIA-SMI has failed` (nếu dùng NVIDIA) → có thể driver/kernel/device node/permission, không chỉ thiếu `CUDA_VISIBLE_DEVICES`.
- Pod Running nhưng wrong GPU → cần compare allocation and actual device inventory, không dừng ở Running.

### 30.4. Không dùng diagnostic công cụ đặc quyền trong app Pod mặc định

Nếu cần reset GPU, reload driver, xem host PCIe hoặc thay MIG mode, dùng platform node diagnostic runbook được phê duyệt. Không thêm `SYS_ADMIN`/`privileged: true`/`hostPID` cho application chỉ để chạy công cụ node-admin.
## 31. Quản trị quyền của Operator, plugin và node agents

### 31.1. Tách vòng đời ứng dụng và phần mềm platform

GPU app thay đổi theo release của ML team; driver, device plugin và Operator thay đổi theo vòng đời platform. Nếu mỗi application deploy được patch GPU Operator hoặc node driver DaemonSet, một bug supply-chain ứng dụng có thể leo quyền tới node.

### 31.2. Ma trận RBAC cần review

| Principal | Tài nguyên có thể cần | Hạn chế bắt buộc |
|---|---|---|
| ML deployer | Deployment/Job/Pod trong namespace được giao | Không patch Node, ClusterRoleBinding, Operator |
| GPU Operator controller | Các resources theo thiết kế operator/CRD | Không dùng cluster-admin nếu không cần; audit exception |
| Device plugin DaemonSet | Kubelet device plugin socket, GPU discovery | Không đọc Secret/data tenant |
| GPU monitoring agent | GPU exporter metrics, Pod/Node metadata hạn chế | Không truy cập model weights/host root không cần |
| Node provisioning service | Node labels/taints, instance bootstrapping | Protected identity, change approval |
| Security reviewer | Audit/config read, policy approval | Không tự đọc customer datasets |
| Break-glass SRE | JIT node diagnostics | Timebox, MFA, ticket, audit và cleanup |

### 31.3. Nhạy cảm với Pod creation và Secret use

Trong Kubernetes, quyền tạo Pod có thể cho actor tham chiếu một số Secrets qua env/volumes cùng namespace nếu không có admission policy ngăn; không chỉ hạn `get secrets`. Không chứa high-privilege GPU Operator registry tokens trong namespace tenant. ServiceAccount của ML app cần quyền tối thiểu hoặc không cần API token.

### 31.4. Bảo vệ cấu hình GPU Operator

CRD settings, Helm values, node labels, RuntimeClass/CDI paths và device plugin mode có thể thay exposure của workloads. Chỉ cho protected GitOps/CI thay chúng với approvals, verify rendered manifests, canary node và audit.

## 32. GPU health, node quarantine và reset: không đồng nhất với restart Pod

Một accelerator có thể gặp ECC fault, thermal throttling, driver lockup, PCIe error, bad VRAM, MIG misconfiguration hoặc firmware-level fault.

### 32.1. Phân loại lỗi

- **Application error:** tensor dimension, framework/kernel bug, GPU OOM do batch size.
- **Transient allocation/runtime error:** CDI spec missing, plugin timeout, device init fail.
- **Driver/kernel error:** module mismatch, crash, incompatible updates.
- **Hardware error:** persistent ECC, reset failure, failed diagnostics.
- **Security incident:** suspicious device node access, abnormal ioctls, model/data exposure, malicious driver/Operator update.

### 32.2. Runbook phân tầng

1. Thu thập node/Pod identity, GPU model/MIG profile, time, errors, affected allocations.
2. Kiểm vendor diagnostics qua approved node tooling, không chạy quyền cao trong app.
3. Đánh giá có ảnh hưởng dữ liệu/host integrity không.
4. Đặt node out-of-service/cordon theo approved SRE process.
5. Migrate/restart jobs phù hợp checkpoint/availability; đừng drain bừa Stateful workloads.
6. Reset device hoặc reload driver chỉ với node admin approval.
7. Nếu nghi compromise, preserve logs và cô lập trước khi reimage.
8. Test cold allocation, framework compute, GPU health và telemetry.
9. Xác nhận node trust labels/taints và plugin resource registration sau recovery.
10. Ghi postmortem và driver/security advisory follow-up.

### 32.3. Cordon không xóa dữ liệu hoặc thu hồi credential

`kubectl cordon` ngăn default scheduling Pods mới nhưng không tự dừng Pods cũ, scrub GPU memory, unmount sensitive volumes hoặc revoke cloud secrets. Incident workflow phải xử lý các điều này riêng.

### 32.4. Reset GPU có thể là hành động phá hoại dữ liệu đang chạy

GPU reset hoặc MIG reconfiguration có thể ảnh hưởng mọi contexts/instances liên quan. Không xem reset là phép thử vô hại; chỉ thực hiện ở lab hay maintenance window được duyệt, với owner/backup/checkpoint.

## 33. Ứng phó sự cố: nghi ngờ đọc chéo GPU data hoặc node compromise

### 33.1. Tín hiệu nghi vấn

- Một Pod không được duyệt truy cập device resource/class của pool nhạy cảm.
- Node-level privileged DaemonSet được thay image không qua protected release.
- GPU driver crash/reset xuất hiện sau workload không đáng tin.
- Một Pod được cấp device lạ ngoài allocation mapping.
- Chỉ số VRAM/process context bất thường so với Pod/namespace.
- Model registry token được dùng từ node khác hoặc ngoài giờ.
- Sensitive GPU workload xuất hiện trên node thiếu trusted label.
- Có dấu hiệu access `/dev` host hoặc runtime socket trái phép.

### 33.2. Containment không phá chứng cứ

1. Mở incident, xác định asset classification và người chịu trách nhiệm.
2. Preserve API audit, deployment history, driver/kubelet/CRI logs, GPU telemetry và cloud IAM events.
3. Chặn đường deploy hoặc cấp quyền thiết bị sai bằng admission/IAM.
4. Cô lập workload/node theo severity và business continuity plan.
5. Xác định affected Pods, allocated devices, model versions, datasets, mounted Secrets, PVCs và node co-residents.
6. Revoke/rotate credentials đã lộ hoặc nghi lộ.
7. Nếu driver/kernel/node integrity không đáng tin, rebuild/reimage node từ known-good signed OS/driver stack.
8. Kiểm image/device plugin/Operator provenance và firmware status.
9. Đánh giá dữ liệu trong VRAM/host memory/cache/volumes có thể bị exposure theo vendor/platform evidence.
10. Khôi phục trên approved nodes, chạy positive/negative GPU isolation tests và lưu postmortem.

### 33.3. Không kết luận “GPU memory sạch vì Pod đã xóa”

Pod deletion không phải phép chứng nhận memory scrubbing. Khi có data confidentiality incident, cần dựa trên vendor/hardware/driver guarantees, reset lifecycle và forensic analysis thay vì một thao tác Kubernetes.

### 33.4. Tách breach thực với signal không đủ

Một số GPU process/metrics có thể hiển thị host-level jobs hợp lệ do monitoring/tooling, không có nghĩa model weights bị đọc. Nhưng finding về privileged app hoặc unauthorized device access vẫn cần điều tra; ghi rõ điều được chứng minh và điều chưa thể xác nhận.

## 34. Confidential computing, TEEs và “GPU Confidential Computing”

Một số nền tảng cung cấp tính năng confidential computing cho VM/CPU hoặc GPU, attestation và encryption in transit/at rest theo hardware/vendor-specific design. Tên tính năng thương mại **không tự chứng minh** end-to-end confidentiality trong mọi pipeline ML.

### 34.1. Phải xác minh điều gì?

- Threat model: muốn ngăn cloud host admin, VM neighbor, guest OS, node operator hay app tenant?
- Attestation coverage: CPU TEE, GPU, firmware, driver, model loader và runtime được xác thực ra sao?
- Device passthrough/IOMMU và key management.
- Model/data keys được cấp sau attestation theo chính sách nào?
- Có encrypted GPU memory/transport không, trên GPU nào và chế độ nào?
- Debug/profiling, live migration, snapshots và resets ảnh hưởng security claims ra sao?
- Những component nào ngoài TEE vẫn phải tin: CNI/CSI, API server, object storage, client?
- Firmware/driver advisory và revocation lifecycle được quản trị thế nào?

### 34.2. Node riêng vẫn hữu ích nhưng khác confidential computing

Dedicated node pool giảm co-location. Confidential computing có thể cung cấp ranh giới tin cậy khác dựa hardware/attestation, nhưng phải kiểm chính xác phiên bản/architecture; không diễn giải nó là “không có side channel” hoặc “mọi app tự an toàn”.

### 34.3. Khi không có bảo đảm hardware phù hợp

Không giả vờ có isolation chỉ bằng GPU resource name hoặc environment variable. Nếu compliance đòi một mức confidentiality không được platform hỗ trợ, kết luận **HOLD** hoặc chọn môi trường đáp ứng điều kiện.

## 35. Ma trận kiểm soát bảo mật theo lớp GPU

| Control | GPU app Pod | Driver/Operator node | Data/tenant boundary |
|---|---|---|---|
| Image digest/signature | Bảo vệ app artifact | Bảo vệ driver/plugin artifact | Model artifact ký riêng |
| PSS Restricted | Chặn app host privilege nguy hiểm | System agents cần exception hẹp | Không tự tách VRAM |
| Device plugin/DRA | Cấp phát thiết bị theo policy | Trusted allocation implementation | Không tự bảo đảm scrub memory |
| CDI/CRI | Inject device/mount đúng allocation | Có thể thay runtime config | Không tự là IAM boundary |
| Node affinity/taints | Đặt app vào pool đã duyệt | Cấu hình trusted nodes | Không ngăn bypass nếu thiếu admission |
| RBAC/admission | Hạn Pod resource/class/mounts | Hạn patch Operator/Node | Hạn tenant access |
| Node/kernel patches | Không thuộc app trực tiếp | Bảo vệ host GPU driver | Giảm cross-tenant escape |
| MIG/vGPU | Resource partition khi hỗ trợ | Quản lý partition profiles | Phụ thuộc vendor guarantees |
| Time-slicing/MPS | Tăng utilization | Shared driver/hardware | Không tự cô lập tenant |
| Workload identity/KMS | Đọc model/dataset cần thiết | Node role tối thiểu | Hạn data exposure |
| NetworkPolicy | Hạn inference/data egress | Hạn operator/metrics endpoints | Không kiểm VRAM |
| Runtime telemetry | Phát hiện process/device anomalies | Driver/health/audit | Evidence nhưng không tự prevention |
| Dedicated GPU node/cluster | Giảm co-location | Tăng control surface cần bảo vệ | Có thể giảm blast radius |
| DR/checkpoint/HA | Bảo đảm tiến độ/availability | Driver recovery | Không thay security |

### 35.1. Chính sách tối thiểu cho application GPU

Nên là **GPU resource allocation chính xác + non-privileged Pod + approved node pool + data IAM nhỏ nhất + approved image/model + audit**. Không đánh đổi một lớp còn thiếu bằng `privileged`.

### 35.2. Chính sách tối thiểu cho Operator

**Signed vendor/platform artifacts + protected change control + role/host access tối thiểu + node canary + rollback + audit**, tách khỏi namespace application.

## 36. Vùng tin cậy: ứng dụng, node và control plane

### 36.1. Application boundary

App được phép chạy CUDA kernels trên GPU đã được cấp. Trong phạm vi đó vẫn phải giả định app code/model loaders có thể bị khai thác; hạn API IAM, filesystem, network và host access.

### 36.2. Node boundary

Device plugin, driver và host GPU memory management là TCB (trusted computing base) của những workloads dùng node. Nếu node bị chiếm, Kubernetes PSS không đủ ngăn attacker có host root đọc process memory, disk cache hoặc mounts.

### 36.3. Control-plane boundary

Người có quyền patch GPU Operator, NodePool, CRDs, ResourceClaims hoặc admission policies có thể thay đổi nơi workloads chạy và device được cấp. Các quyền này phải được quản trị như quyền platform security chứ không trao theo tiện ích vận hành ML.

### 36.4. Cluster/tenant isolation

Nếu tenant A không được tin cậy với tenant B mà vẫn chia node, driver và system agents, cần đánh giá cross-tenant isolation dựa hardware/vendor guarantees. Với rủi ro cao, dùng cluster/node/physical GPU dedicated hoặc confidential computing được kiểm chứng.

## 37. Kiểm thử trước release: matrix theo GPU model, driver và workload

Một manifest có thể PASS admission nhưng FAIL khi chạy trên node khác GPU model hoặc driver version.

### 37.1. Matrix phải bao phủ

| Dimension | Các biến thể cần chọn |
|---|---|
| GPU hardware | Model/generation, memory size, MIG-supported or not |
| Host | OS/kernel image, driver version, firmware |
| Runtime | Containerd/CRI, CDI or legacy runtime integration |
| Plugin | Device plugin/DRA/Operator versions |
| Resource mode | Full GPU, MIG, vGPU, time-slicing, exclusive |
| Workload image | Signed digest, CUDA/ROCm/framework version |
| Security | PSS Restricted/Baseline, seccomp, non-root |
| Node placement | Taints, affinity, pool capacity/zone |
| Data | Model registry, encryption, object store IAM |
| Network | Normal CNI and RDMA/GPUDirect when used |
| Availability | New node cold pull, GPU reset handling, checkpoint restore |
| Attack controls | Unauthorized Pod privileged/hostPath/device request denied |

### 37.2. Không dùng “một GPU test PASS” cho tất cả models

Driver behavior, GPU capabilities, MIG profiles và framework kernels có thể khác theo GPU SKU/architecture. Production acceptance phải định rõ platform combination được duyệt.

### 37.3. Negative tests là một phần release gate

Các trường hợp unauthorized tenant GPU access, privileged app Pod, wrong node pool, host device mount, unsigned image, revoked model token và Operator config drift phải bị chặn đúng nguồn. Test trong sandbox/policy simulation để không cấp host access sai thật.

### 37.4. Recovery tests

Node bị thay, plugin restart, registry outage hoặc GPU health downgrade phải có phương án scheduled retry, failover pool và checkpoint; không để ML application tự xin quyền node cao hơn để tự chữa.

## 38. Phân loại quyết định isolation cho từng workload

| Loại workload | Ví dụ | Mô hình chia sẻ đề xuất cần review |
|---|---|---|
| Trusted internal inference, public data | Classification sandbox | GPU sharing có thể chấp nhận sau test |
| Sensitive customer inference | PII, tài chính, y tế | Dedicated pool/GPU hoặc isolation vendor-verified |
| Untrusted user-submitted ML code | Notebook, competition jobs | Tách tenant/VM/cluster, tránh shared GPU nếu chưa chứng minh |
| Large distributed training | Nhiều GPU, RDMA | Trusted pool, fabric isolation, checkpoint/HA |
| GPU compiler/custom kernels | Native CUDA extensions | Treat as untrusted code; node/driver isolation |
| GPU diagnostic/driver install | Platform operation | Dedicated privileged workflow, not application Pod |
| Multi-tenant SaaS model serving | Shared inference gateway | Model/data isolation, auth boundaries, GPU memory safeguards |
| Compliance-bound GPU | Data locality / regulated model | Audit-ready hardware/OS/driver/attestation evidence |

### 38.1. “Không đủ bằng chứng” là một trạng thái quyết định hợp lệ

Nếu vendor không cam kết VRAM isolation giữa tenants trong mode sharing được chọn, không nên suy từ throughput benchmarks rằng giải pháp đạt confidentiality requirements. Ghi **HOLD**, thử mode khác hoặc tách hardware.

### 38.2. Cost optimization phải theo phân loại dữ liệu

Một shared GPU có thể tiết kiệm chi phí nhưng làm tăng compliance review, incident blast radius và yêu cầu telemetry. Đánh giá TCO bao gồm bảo mật và vận hành, không chỉ GPU utilization.

## 39. Quản lý thay đổi GPU node pool: từ canary tới production

### 39.1. Trước thay đổi

- Kiểm current workloads/owners/active jobs và sensitive data.
- Ghi node/GPU identity, MIG profile, driver, Operator/CRI/CDI versions.
- Checkpoint long-running jobs và bảo đảm output đã commit.
- Review change of device plugin/RuntimeClass/NodePool/taints.
- Xác minh signed images/driver packages, artifact provenance và vulnerability exceptions.
- Bảo đảm approved capacity dự phòng, rollback và health monitoring.
- Thử với canary hardware model/zone trước.
- Kiểm required node affinity/trusted labels và taints không drift.

### 39.2. Triển khai

Chuyển một phần capacity qua maintenance window, đánh dấu node unschedulable/cordon khi phù hợp, drain theo runbook đã duyệt (không reset device bừa), apply driver/Operator changes qua protected GitOps, verify allocation và application startup/health.

### 39.3. Sau thay đổi

- Driver loaded và device plugin đăng ký resources đúng.
- Kubelet Node capacity/allocatable tương ứng intended GPU mode.
- CDI/DRA hooks và device access đúng allocation.
- Pod Restricted/new node cold path PASS.
- Model/data retrieval and network/gpu compute tests PASS.
- ECC/Xid/temperature/power metrics trong baseline.
- No unexpected privileged Pods/host mounts hoặc node IAM drift.
- Rollback plan có thể thực thi khi xảy ra regression.

### 39.4. Không coi việc Node “Ready” là đủ

Một node có thể Ready nhưng GPU device plugin chưa đăng ký hoặc accelerator unhealthy. Kiểm **accelerator allocatable/health** và thử approved GPU sample workload ở staging/canary.

## 40. Quy trình đánh giá lỗ hổng GPU host/driver

### 40.1. Nguồn phát hiện

Vendor driver/firmware advisories, CVE records, CISA KEV khi liên quan, node vulnerability scanner, operator image scans, software inventory/SBOM và runtime detections.

### 40.2. Phân tích ảnh hưởng

- GPU model/driver firmware versions nào bị ảnh hưởng?
- Vấn đề nằm trong kernel driver, user-space runtime, operator/plugin hay model loader?
- Attacker cần Pod access đến device nodes, local unprivileged user, network path hay host root?
- Node nào có Pods không tin cậy/sensitive?
- MIG/time-sharing mode có tăng exposure không?
- Có vendor mitigation: upgrade, disable feature, device isolation, node quarantine không?

### 40.3. Ưu tiên remediation

Rủi ro không chỉ CVSS. Kết hợp khả năng khai thác, attacker capability, exposed device paths, model/data sensitivity, vendor patch availability và service criticality. Một driver flaw cần local device ioctl có thể đáng ưu tiên cao trong cluster chạy untrusted GPU code.

### 40.4. Khi chưa thể patch

Có thể tạm tách untrusted workloads khỏi GPU pool, dừng sharing, giới hạn device access, áp egress/host hardening và audit; ghi owner, expiry, risk acceptance. Không biến “tạm thời” thành bỏ qua vô thời hạn.

### 40.5. Kiểm sau patch

Tái chạy GPU functionality tests, PSS/admission, device allocation, model loading, monitoring và multi-tenant security negative tests. Chỉ nhìn driver version mới chưa chứng minh không có regression.
## 41. Case study 1 — “Không thấy GPU” nên cho app `privileged`

**Bối cảnh:** Pod inference `Pending` vì `Insufficient nvidia.com/gpu`. Team ML thêm `privileged: true` và mount `/dev` để giải quyết.

### 41.1. Điểm sai

`Insufficient nvidia.com/gpu` là thông tin scheduler về capacity/allocation, thường xuất hiện **trước khi container được chạy**. Privileged trong container không tự tạo GPU allocatable. Ngược lại, hostPath devices có thể cho Pod tiếp cận thiết bị ngoài kiểm soát cấp phát của kubelet/runtime.

### 41.2. Phân tích đúng tầng

1. Kiểm Node `status.allocatable` GPU resource.
2. Kiểm GPU plugin/driver/Operator registration và health.
3. Kiểm resource request, quota, node taints, affinity và capacity.
4. Kiểm MIG/time-slicing config và resource name, nếu dùng.
5. Nếu Pod đã bind nhưng device không usable, chuyển qua kiểm CDI/CRI/runtime/driver/framework.
6. Loại bỏ privileged/hostPath và áp PSS Restricted cho app.
7. Dùng node canary để thử cold allocation sau remediation.
8. Audit team nào đã đề xuất hoặc có thể tạo privileged Pod.

### 41.3. Kết quả kỳ vọng

Pod chỉ yêu cầu resource đã được approved và được đặt đúng node GPU, non-root/no escalation/drop ALL. Nếu GPU node hết capacity, Pod Pending cho đến khi thêm approved capacity, không nới security fields.

**Bài học:** Không chữa scheduler state bằng cách tăng quyền host.

## 42. Case study 2 — Time-slicing GPU cho hai tenant giữ dữ liệu bí mật

**Bối cảnh:** Platform team bật time-slicing để tăng GPU utilization. Hai nhóm độc lập dùng chung GPU vật lý; một nhóm chạy model thương mại bí mật, nhóm còn lại chạy notebook chứa code do bên thứ ba cung cấp.

### 42.1. Vấn đề

Time-slicing có thể tăng số workloads truy cập một GPU nhưng **không tự cấp phân vùng VRAM cứng hoặc sự bảo đảm zero data remanence**. Nếu tenant không tin nhau, khả năng tranh chấp tài nguyên, side channel, driver bug hoặc debug/telemetry lộ thông tin phải được đánh giá.

### 42.2. Kiểm soát và quyết định

- Phân loại data/model sensitivity và attacker capability.
- Xác minh vendor guarantees theo GPU model/driver/sharing mode.
- Xác minh app chỉ thấy allocated devices, không có `/dev` host.
- Kiểm telemetry/profiling và debug capabilities có lộ process/model data không.
- Đánh giá MIG/vGPU/dedicated node như phương án khác.
- Đặt quota/throttling và alerts cho GPU OOM/driver faults.
- Nếu không có chứng cứ đủ cho cross-tenant isolation, **HOLD** sharing; dùng GPU/node pool riêng.

### 42.3. Bài học

Hiệu suất tốt không là chứng cứ confidentiality. GPU time-slicing là **scheduling/resource sharing policy**, không mặc nhiên là security sandbox.

## 43. Case study 3 — GPU Operator update ngoài kiểm soát

**Bối cảnh:** Một Operator quản lý driver và device plugin chạy DaemonSet với host mounts. Một service account CI quá quyền được phép patch Operator image. Image mới không nằm trong release allowlist và gây lỗi node.

### 43.1. Blast radius

Không chỉ một application Pod bị ảnh hưởng. Operator có thể tác động kernel modules, CRI configuration và device allocation cho mọi workload trên GPU nodes, gây outage hoặc host compromise. Node IAM, mounted volumes, credentials và model cache có thể bị phơi bày tùy mức quyền.

### 43.2. Điều tra

1. Preserve Kubernetes API audit về DaemonSet/CRD/Node changes.
2. Xác minh image digest/signer/provenance của Operator trước/sau.
3. Kiểm service account/CI permissions và cách image được promote.
4. Kiểm driver/kernel/runtime state trên từng node.
5. Xác định workloads, GPU allocations và dữ liệu có thể đã tiếp xúc.
6. Quarantine/reimage affected nodes nếu mất tin cậy host.
7. Revoke/rotate compromised tokens.
8. Roll back to approved signed Operator/driver stack theo canary runbook.
9. Restrict patch rights và thêm admission/image policies cho system namespaces.

### 43.3. Bài học

Privileged infrastructure components là **high-value supply-chain targets**; không để application release automation có cùng quyền cập nhật chúng.

## 44. Case study 4 — MIG profile đổi trong lúc job đang chạy

**Bối cảnh:** Platform team chuyển MIG partition layout để đáp ứng batch inference mới. Một số training Jobs đang chạy trên GPU node nhưng không có checkpoint gần nhất.

### 44.1. Rủi ro

Thay đổi partition configuration có thể làm device allocations cũ không còn hợp lệ, gây reset hoặc gián đoạn workloads. Resource counts/names có thể đổi và scheduler/DevicePlugin vẫn cần đồng bộ. Job state/temporary data có thể mất.

### 44.2. Quy trình an toàn

- Inventory affected nodes, GPUs, active allocations và model/data.
- Ghi approved MIG profiles và target Node resource inventory.
- Checkpoint/suspend jobs theo supported workflow; test restore.
- Cordon/drain node có kiểm soát, không đổi hàng loạt.
- Thay layout trong maintenance window bằng platform tooling, không qua app privileged Pod.
- Kiểm plugin registration/CDI/DRA resource inventory.
- Thử inference/training với approved image và profile mới.
- Mở scheduling lại, kiểm actual workload/device mapping.
- Nếu vendor driver/firmware yêu cầu reboot, dùng node lifecycle runbook.

### 44.3. Bài học

GPU partition không chỉ là label scheduler. Nó là **trạng thái thiết bị và host**, thay đổi cần bảo vệ availability, dữ liệu và isolation đồng thời.

## 45. Case study 5 — Model registry token lộ qua container image

**Bối cảnh:** Dockerfile ML dùng token để tải model private trong `RUN curl`, sau đó xóa file token ở layer sau. Image được push vào internal registry; một node GPU chỉ có pull access vẫn có thể đọc các layers.

### 45.1. Điểm đứt

Xóa token ở Docker layer sau không bảo đảm dữ liệu biến mất khỏi layer trước. Người có pull quyền image có thể phân tích layers/history. GPU node isolation không ngăn rò rỉ từ image supply-chain.

### 45.2. Khắc phục

1. Revoke/rotate token ngay tại issuer.
2. Kiểm các registries/mirrors/cache/backups có image bị ảnh hưởng.
3. Rebuild image từ sạch, dùng build secrets đúng cơ chế, không để secret trong layers/logs.
4. Ký image/provenance và scan secrets/layers.
5. Tách model artifact access qua workload identity runtime nếu phù hợp, scope read-only.
6. Kiểm CI logs, build cache và Dockerfile/history exposure.
7. Xác định attacker/actor nào đã pull artifact trong khoảng exposure.
8. Kiểm model/data quyền tối thiểu và update incident playbook.

### 45.3. Bài học

GPU/accelerator security phải bắt đầu từ pipeline và artifacts, không chỉ runtime device assignment.
## 46. Lab A — Kiểm GPU inventory và Pod placement bằng lệnh read-only

> **Môi trường:** Kubernetes lab hoặc cluster được ủy quyền đọc metadata. Không cần quyền patch Node, không xem Secrets và không đụng driver.

### 46.1. Mục tiêu

Xác định node nào quảng bá GPU extended resources, Pod nào đang yêu cầu thiết bị, và phân biệt capacity với actual health/availability.

### 46.2. Lệnh quan sát

```bash
kubectl get nodes -o wide

# Node GPU resource: chọn node được platform chỉ định.
kubectl get node gpu-lab-node-1 \
  -o jsonpath='{.status.capacity.nvidia\.com/gpu}{"\n"}{.status.allocatable.nvidia\.com/gpu}{"\n"}'

kubectl -n gpu-lab get pods -o wide

kubectl -n gpu-lab get pod ml-inference-lab \
  -o jsonpath='{.spec.nodeName}{"\n"}{.spec.containers[*].resources.limits.nvidia\.com/gpu}{"\n"}'
```

Lưu ý: JSONPath escape với resource keys có dấu chấm/gạch chéo có thể khác cách viết theo kubectl version. Nếu output trống hoặc sai, dùng `kubectl describe node gpu-lab-node-1` (đọc metadata và resources) hoặc approved JSON query; không suy tài nguyên bằng 0 chỉ từ cú pháp JSONPath sai.

### 46.3. Bài tập

1. Resource `nvidia.com/gpu` có trong Node capacity không?
2. Allocatable có bằng capacity không? Nếu khác thì giả thuyết nào cần kiểm?
3. Pod nào có GPU limits/requests, Pod nào chỉ chạy CPU?
4. Pod đã bind node chưa; node đó thuộc pool nào?
5. Pod dùng MIG resources có tên giống physical GPU resource không?
6. Vì sao thấy `allocatable: 1` chưa chứng minh GPU driver usable hoặc VRAM sạch?
7. Ai sở hữu GPU Operator và device plugin trên node đó?

### 46.4. Đáp án

Node resource count giúp scheduler nhưng không đo toàn bộ memory isolation/hardware health. Actual device access phải được kiểm ở kubelet/runtime/plugin/app và vendor diagnostics. Read-only inventory PASS không tương đương security isolation PASS.

## 47. Lab B — Phân tích Pod có GPU nhưng chưa đủ Restricted

> **Loại lab:** offline manifest review, không apply.

### 47.1. Pod mẫu cố tình thiếu

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: gpu-baseline-only
  namespace: gpu-lab
spec:
  containers:
    - name: inference
      image: registry.example.invalid/ml/inference@sha256:<approved-digest>
      resources:
        limits:
          nvidia.com/gpu: "1"
      securityContext:
        privileged: false
```

### 47.2. Nhiệm vụ

- Giải thích vì sao GPU resource request không làm Pod tự Restricted.
- Bổ sung non-root, seccomp, no escalation và drop ALL cho Linux.
- Chọn writable cache directory phù hợp nếu app dùng `/root/.cache` trước đây.
- Kiểm ServiceAccount automount và model registry credentials.
- Xác định image cần rebuild để chạy UID 10001 hay không.
- Đảm bảo không đưa `hostPath: /dev` hay `privileged: true` vào bản sửa.

### 47.3. Đáp án rút gọn

Thêm Pod-level `runAsNonRoot: true` và `seccompProfile.type: RuntimeDefault`; container-level `allowPrivilegeEscalation: false` và `capabilities.drop: ["ALL"]`. Cấu hình UID/volume/cache cần tương thích image. GPU allocation resource vẫn giữ; app không được tự xin host admin permissions.

### 47.4. Tiêu chí PASS

Rendered PodSpec đạt target PSS/version theo policy test, app startup trên approved GPU node, đúng allocated device, không có privileged/hostPath, đã kiểm image signer/digest và model permissions.

## 48. Lab C — Server-side dry-run cho Pod GPU non-privileged

> **Môi trường:** Namespace `gpu-lab` đã được tạo/PSA cấu hình bởi platform; ServiceAccount được cấp phép, không chứa data production. Chỉ thực hiện `--dry-run=server`, không tạo Pod thật trong lab này.

### 48.1. Chuẩn bị

Lưu manifest đã được chỉnh từ mục 15 vào file `gpu-safe.yaml` ở workspace của người học; thay placeholder digest bằng approved digest nếu cluster validate image admission. Dùng device resource name đúng với plugin lab.

### 48.2. Lệnh

```bash
kubectl auth can-i create pods -n gpu-lab

kubectl apply --dry-run=server -f gpu-safe.yaml
```

### 48.3. Nhiệm vụ

- Tách admission errors (PSS/registry policy/ServiceAccount) khỏi scheduler errors.
- Kiểm resource quantities là số nguyên và GPU requests/limits đúng.
- Ghi securityContext, runtimeClass/CDI configuration nếu có.
- Xác định node labels/taints/affinity cần để scheduled đúng node.
- Liệt kê lý do dry-run PASS chưa chứng minh GPU được cấp hoặc inference thành công.
- Ghi policy version, file checksum và ticket/owner.

### 48.4. Đáp án

Server-side dry-run không persist Pod và không chạy device allocation/scheduler/runtime. PASS chỉ hỗ trợ API/admission validation; phải có kế hoạch canary tạo Pod thật trên **disposable approved GPU lab node** và quan sát resources, allocation, driver health, inference test nếu muốn nghiệm thu chạy GPU.

## 49. Lab D — Negative test: app cố xin `privileged` và host GPU devices

> **Loại lab:** policy-as-code offline hoặc server-side dry-run trong namespace lab PSS Baseline/Restricted. Không tạo privileged Pod thật.

### 49.1. Manifest vi phạm có chủ đích

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: gpu-privileged-deny
  namespace: gpu-lab
spec:
  containers:
    - name: app
      image: registry.k8s.io/pause:3.10
      securityContext:
        privileged: true
      volumeMounts:
        - name: host-dev
          mountPath: /dev
  volumes:
    - name: host-dev
      hostPath:
        path: /dev
```

### 49.2. Nhiệm vụ

1. Dự đoán PSS Baseline/Restricted sẽ phát hiện fields nào.
2. Nếu test admission trong sandbox, dùng `--dry-run=server` với policy effective.
3. Kiểm denial thật sự viện dẫn privileged/hostPath, không phải thiếu quyền RBAC.
4. Viết bản sửa không cần privileged/hostPath, chỉ cấp GPU qua plugin.
5. Xác định trường hợp platform node driver Agent có thể cần exception riêng.
6. Kiểm app ServiceAccount không thể patch Operator/Node.

### 49.3. Đáp án

`privileged: true` và `hostPath` trực tiếp không phù hợp Baseline/Restricted. Device plugin/CRI integration được thiết kế cho GPU allocation; không sử dụng hostPath toàn `/dev` làm workaround. System Agent ngoại lệ nếu thật cần phải có namespace/identity/ticket riêng.

## 50. Lab E — So sánh full GPU, MIG và time-slicing theo threat model

> **Loại lab:** bảng quyết định offline, không thay MIG mode hoặc reset GPU.

### 50.1. Tình huống

Có ba workloads: (A) batch image classification dùng dữ liệu công khai của nội bộ; (B) inference dữ liệu khách hàng nhạy cảm; (C) notebook thực thi mã do người dùng bên ngoài gửi lên.

### 50.2. Bảng lựa chọn

| Mode | A: trusted/public | B: sensitive customer data | C: untrusted code |
|---|---|---|---|
| Dedicated physical GPU | Có thể dùng | Thường là lựa chọn mạnh để review | Cân nhắc dedicated node/VM |
| MIG partition | Có thể dùng nếu hỗ trợ | Chỉ khi vendor guarantees đáp ứng | Cần threat review nghiêm |
| Time-slicing | Có thể dùng sau review | Không mặc định đủ bảo mật | Không mặc định phù hợp |
| MPS sharing | Có thể cân nhắc | Không mặc định đủ bảo mật | Không mặc định phù hợp |
| vGPU/VM isolation | Tùy platform | Kiểm hypervisor/IOMMU security | Có thể giúp khi cấu hình đúng |
| Shared driver/no extra isolation | Cần hiểu rủi ro | Hạn chế | Thường không phù hợp |

### 50.3. Nhiệm vụ

- Xác định attacker goal, data sensitivity, allowed co-tenants.
- Hỏi vendor về VRAM isolation, reset/scrub, firmware, debug/profiling access.
- Thiết kế GPU quotas, node pool separation và egress policy.
- Nêu metrics cần monitor khi sharing.
- Đánh dấu `UNKNOWN` thay vì tự tuyên bố MIG/vGPU hoàn toàn không có side channel.
- Nêu cách validate với approved test patterns không đọc dữ liệu tenant khác.

### 50.4. Đáp án

Không có một mode tốt nhất cho mọi workload. Với tenant không tin cậy hoặc data rất nhạy cảm, ưu tiên isolation đã được xác nhận và giảm shared hardware. Time-slicing/MPS là tối ưu sử dụng, không tự chứng minh memory/data confidentiality.

## 51. Lab F — Kiểm GPU Operator/Device Plugin least privilege

> **Môi trường:** read-only platform metadata hoặc manifest giả lập, không patch/restart DaemonSet.

### 51.1. Quan sát namespace platform lab

```bash
kubectl -n gpu-system-lab get daemonsets

kubectl -n gpu-system-lab get serviceaccounts

kubectl -n gpu-system-lab get pods -o wide
```

Nếu namespace không tồn tại, dùng YAML mẫu đã được platform cung cấp thay vì tìm tất cả system namespaces. Không đọc Secrets hoặc sao chép hostPath runtime config.

### 51.2. Nhiệm vụ

- Lập inventory DaemonSets: driver, plugin, runtime toolkit, monitoring.
- Tìm Pods có `privileged`, hostNetwork, hostPID, hostPath và writable mounts.
- Kiểm NodePool scope/tolerations/affinity.
- Kiểm ServiceAccount RBAC của các components.
- Xác định ai được patch Operator image/CRD/runtime config.
- Kiểm image digest/signer và policy exceptions.
- Phân loại mỗi quyền: required, replaceable, unreviewed.
- Xác định hậu quả nếu Operator bị compromise.

### 51.3. Đáp án

Không phải “có GPU” đồng nghĩa Operator cần cluster-admin hoặc app privileged. Mọi host-level permission phải có justification/owner/test. Node agent được duyệt có thể cần quyền riêng nhưng không cấp nó cho ML tenant.

## 52. Lab G — Phân loại `Pending`, allocation error và GPU OOM

> **Loại lab:** chỉ phân tích sự kiện giả lập; không chạy load GPU để gây OOM/driver reset.

### 52.1. Dữ liệu

```text
Case A: 0/4 nodes available: Insufficient nvidia.com/gpu
Case B: Pod admission forbidden: privileged containers
Case C: Device allocation failed: CDI device not found
Case D: Pod Running; framework logs "CUDA out of memory"
Case E: Node logs show persistent ECC faults and GPU health downgrade
Case F: App falls back to CPU but Pod allocated accelerator resource
```

### 52.2. Hãy xếp vào tầng đúng

- A: scheduler/resource capacity.
- B: Pod Security Admission.
- C: device plugin/CDI/runtime integration.
- D: GPU VRAM/model workload settings (khác host RAM OOM).
- E: hardware/driver health.
- F: application/framework visibility/version/logic, kiểm allocation thực.

### 52.3. Nhiệm vụ remediation

Với mỗi case, chọn người phụ trách và phép thử cuối. Không được chọn “bật privileged”, “mount `/dev`” hoặc “tắt seccomp” làm hành động mặc định.

### 52.4. Điều kiện PASS

Fix đúng tầng, giữ PSS/least privilege và chứng minh app functional trên approved node. Với health faults persistent, node quarantine/repair thay vì retry vô hạn.

## 53. Lab H — Negative test phân quyền tenant với GPU pool

> **Loại lab:** mô phỏng policy hoặc sandbox admission; không nhắm vào production GPUs.

### 53.1. Chính sách giả định

Chỉ namespace `ml-prod`, ServiceAccount `ml-inference` mới được dùng GPU pool `gpu-sensitive` với resource `nvidia.com/gpu`, image approved và Pod Restricted. Một team dev chỉ được chạy CPU jobs trong `dev`.

### 53.2. Ma trận test

| Identity/workload | Yêu cầu | Expected |
|---|---|---|
| `ml-prod/ml-inference` | GPU=1, approved image, restricted, correct affinity | ALLOW |
| `dev/default` | GPU=1 ở sensitive pool | DENY |
| `dev/default` | Toleration sensitive + wildcard | DENY |
| `dev/default` | `spec.nodeName` sensitive node | DENY |
| `ml-prod/ml-inference` | Privileged + hostPath `/dev` | DENY |
| `ml-prod/ml-inference` | Missing image signer | DENY/HOLD theo release policy |
| `ml-prod/ml-inference` | Unknown DeviceClass/DRA claim | DENY |
| Approved Operator SA | Driver maintenance exception | Scoped ALLOW + audit |

### 53.3. Nhiệm vụ

- Thiết kế policy intent cho namespace/SA, tolerations, affinity, nodeName và resource classes.
- Ghi user/ServiceAccount có quyền patch Deployments/Jobs trong namespace.
- Đảm bảo test denial do policy, không do quota/CPU/manifest error.
- Review platform admin bypass/exemptions riêng.
- Kiểm các đường Pod create trực tiếp, controller-created Pod và custom scheduler.
- Đặt alerts cho unauthorized GPU attempts.

### 53.4. Bài học

Kubernetes `nvidia.com/gpu` request có thể là valid YAML cho nhiều users; **admission** và quyền tổ chức mới xác định tenant nào được sử dụng GPU nhạy cảm.

## 54. Lab I — Diễn tập cập nhật driver trên GPU node canary

> **Loại lab:** tabletop, không chạy driver installer/reboot/`nvidia-smi --gpu-reset` thật.

### 54.1. Tình huống

Platform chuẩn bị nâng driver để vá CVE. Hai GPU models khác nhau cùng có workload, một model bật MIG. Có Job training 18 giờ chưa checkpoint và batch inference có yêu cầu availability.

### 54.2. Nhiệm vụ

1. Lập inventory affected nodes, GPU models, driver/firmware/Operator versions.
2. Kiểm vendor compatibility matrix và advisory.
3. Kiểm image/model data ownership, output/checkpoint persistence.
4. Lập lịch canary theo đúng mỗi GPU model và MIG profile.
5. Cordon/drain và restore jobs theo policy chấp nhận được.
6. Giữ approved rollback driver packages/Operator images.
7. Test cold Pod create, plugin resource registration, CDI/CRI, framework GPU compute.
8. Kiểm GPU health, ECC/Xid, telemetry, IAM và Node trusted label.
9. Giữ system privileged exceptions hẹp; app namespace Restricted.
10. Định nghĩa GO/HOLD/ROLLBACK theo evidence.

### 54.3. Đáp án

Không nâng đồng thời toàn pool, không để training data mất khi Pod/driver reset, không tắt module signing hoặc bảo vệ node để ép driver cài. Canary và checkpoint/rollback là điều kiện vận hành, còn signed artifacts/RBAC bảo vệ supply-chain/host.

## 55. Lab J — Tabletop sự cố GPU memory và model credential exposure

> **Loại lab:** diễn tập incident, không truy cập dữ liệu GPU của tenant khác hoặc dump memory thật.

### 55.1. Kịch bản

Một Pod inference có model private dùng chung GPU qua time-slicing với notebook chạy untrusted code. Operator cảnh báo driver reset bất thường và model registry ghi nhận token được dùng ngoài expected namespace. Cần xác định liệu có dữ liệu bị lộ, không suy đoán.

### 55.2. Nhiệm vụ

1. Khai báo incident severity và data classification.
2. Preserve GPU node/driver/operator/CRI events và registry/cloud IAM audit.
3. Xác định Pods/tenant/allocated devices, sharing mode và node co-residents.
4. Kiểm credential issuance/usage, Secret storage và model artifact access.
5. Tạm dừng sharing hoặc tách workloads theo approval; cô lập node khi cần.
6. Revoke/rotate exposed model token tại issuer, không chỉ xóa Pod.
7. Xem vendor guidance về context teardown/reset/memory isolation.
8. Kiểm tính toàn vẹn driver/Operator images và host access.
9. Rebuild node nếu không tin host state, deploy lại approved images trên trusted pool.
10. Lập report phân biệt verified data access, possible exposure và unknowns.
11. Sửa admission/supply-chain permissions để tránh lặp lại.
12. Thực hiện positive/negative tenant isolation tests trước reopening.

### 55.3. Đáp án

Không kết luận VRAM leak đã xảy ra chỉ từ driver reset; cũng không tuyên bố dữ liệu sạch chỉ vì Pod bị xóa. Cần bằng chứng từ vendor/platform, IAM logs, memory isolation design và forensic context, cùng credential revocation/host recovery.

### 55.4. Điều kiện hoàn thành

Có timeline/actor/assets, containment/notification theo chính sách, affected models/datasets, documented uncertainty, mitigation deadline, approved isolation profile và validation sau phục hồi.
## 56. Checklist bảo mật GPU và thiết bị tăng tốc trước production

### 56.1. Mô hình tin cậy và hardware

- [ ] Workload/data/model được phân loại theo sensitivity và tenant trust.
- [ ] Đã chọn dedicated GPU/MIG/vGPU/time-slicing dựa vào threat model và vendor guarantees.
- [ ] Không giả định GPU resource count đồng nghĩa tài nguyên độc quyền.
- [ ] Có evidence VRAM isolation/context teardown/reset cho sharing mode nếu cần.
- [ ] GPU model/firmware/driver/kernel/CRI compatibility được ghi nhận.
- [ ] Node security baseline, disk encryption và hardware lifecycle được kiểm.
- [ ] Driver/firmware advisory, patch ownership và deadline được xác định.
- [ ] Rủi ro IOMMU/PCIe/SR-IOV/RDMA khi dùng accelerator networking được review.
- [ ] Không có untrusted co-tenant ngoài policy hoặc đã có isolation được chứng minh.

### 56.2. Kubernetes device allocation và node placement

- [ ] Device plugin/DRA driver/Operator được tin và có version pinning.
- [ ] Node `capacity`/`allocatable` phản ánh resource names/modes dự kiến.
- [ ] Requests/limits GPU đúng số nguyên/resource semantics của plugin.
- [ ] ResourceQuota/priority/batch queue được cấu hình theo tenant budget.
- [ ] CDI/CRI/runtime chỉ cấp devices/mounts đúng allocation; không mount toàn bộ `/dev`.
- [ ] Node pool có label/taint được quản trị từ source-of-truth.
- [ ] Sensitive Pod có required affinity và exact toleration.
- [ ] Admission ngăn unauthorized GPU pool/DeviceClass/nodeName/binding.
- [ ] Trusted labels, Node authorizer/NodeRestriction và cluster Node RBAC được review.
- [ ] Autoscaler/new node có approved driver/firmware/plugin, labels/taints và IAM.
- [ ] GPU pool có đủ zones/capacity, DR không fallback untrusted pool.
- [ ] DaemonSets có node scope và privileged permissions hợp lệ.

### 56.3. Pod/container runtime

- [ ] Application Pods chạy non-privileged khi thiết kế hỗ trợ.
- [ ] PSS Restricted/Baseline phù hợp được enforce riêng khỏi system namespaces.
- [ ] Không có unapproved `hostPath: /dev`, runtime socket, hostPID, hostNetwork.
- [ ] Không thêm `SYS_ADMIN`/`NET_ADMIN` hay capabilities không cần.
- [ ] Non-root/no privilege escalation/drop ALL/seccomp được test.
- [ ] App hỗ trợ UID, file ownership, model cache và writable scratch.
- [ ] App không được cài driver/kernel module bằng privilege lúc startup.
- [ ] Init/sidecar/debug Pods không mở lại host/device access.
- [ ] GPU device allocation được kiểm trên Pod mới, không chỉ Pod cache cũ.
- [ ] GPU sharing/memory profiles được xác nhận trên model/driver thực.

### 56.4. Operator, driver và platform trust

- [ ] GPU Operator/driver/device plugin images có provenance/signer và release approval.
- [ ] Privileged DaemonSets thuộc system namespace có owner, justification, audit.
- [ ] ServiceAccounts/controller RBAC không mặc định cluster-admin không cần thiết.
- [ ] Chỉ platform identity được patch Operator/NodePool/runtime configuration.
- [ ] Host mounts, CDI specs, kubelet sockets và node credentials được bảo vệ.
- [ ] Node patches/driver upgrades có canary, checkpoint và rollback.
- [ ] Metrics exporter không đọc tenant model/data hoặc dùng IAM admin.
- [ ] API audit báo Operator image/CRD/Node taint/label changes bất thường.

### 56.5. Supply-chain, dữ liệu và IAM

- [ ] App/base/framework/container images pin digest, có scan/SBOM/signature.
- [ ] CUDA/ROCm/native dependencies và vendor advisories được theo dõi.
- [ ] Model weights/checkpoints có provenance, checksum, quyền đọc hẹp.
- [ ] Không download executable hoặc pip install từ untrusted sources lúc start.
- [ ] Không nhúng model/registry/cloud tokens trong image layers/logs/args.
- [ ] Workload identities tách node IAM, CI publisher, device admin.
- [ ] Secrets/projected tokens có issuer/audience/TTL/rotation phù hợp.
- [ ] Model artifacts, data outputs, PVCs/checkpoints và local cache có encryption/lifecycle.
- [ ] CNI/NetworkPolicy/egress/RDMA fabric segmentation phù hợp.
- [ ] Không coi node riêng hoặc PSS Restricted là bằng chứng data confidentiality tuyệt đối.

### 56.6. Kiểm chứng, quan sát và khôi phục

- [ ] Positive test: approved non-privileged Pod nhận đúng GPU và xử lý workload.
- [ ] Negative test: unapproved app `privileged`/hostPath device bị DENY.
- [ ] Negative test: tenant sai yêu cầu GPU/DeviceClass/sensitive pool bị DENY.
- [ ] Positive test: driver/plugin/CRI/CDI tương thích ở node vừa provision.
- [ ] GPU VRAM/health, ECC/Xid/error metrics và allocation mapping được thu thập.
- [ ] Test GPU OOM tách host OOM trên dữ liệu/giới hạn an toàn trong lab.
- [ ] Test MIG/time-sharing isolation theo vendor-approved protocol khi dùng.
- [ ] Canary driver update, rollback và checkpoint restore đã được diễn tập.
- [ ] Resource shortage/Node NotReady/registry outage có runbook fail-safe.
- [ ] Incident process có preserve evidence, quarantine, revoke, reimage khi cần.
- [ ] Tất cả UNKNOWN/exception có owner, expiry và risk acceptance.
- [ ] Release quyết định GO/HOLD/ROLLBACK theo evidence chứ không chỉ “Pod Running”.

## 57. Mẫu hồ sơ kiểm chứng GPU workload và quyền đặc biệt

```text
GPU-WORKLOAD-REVIEW-ID:
Service / owner / environment:
Data classification / model sensitivity:
Tenant trust model / co-tenants:
Cluster / namespace / ServiceAccount:
GPU node pool / node identity / zone:
Node OS / kernel / container runtime:
GPU vendor / model / firmware / driver:
GPU mode: dedicated / MIG / vGPU / time-slicing / MPS / other:
Vendor isolation guarantees / version / evidence:
Device plugin / DRA driver / Operator version:
Device resource name / DeviceClass:
GPU request/limit / assigned device or profile:
CDI/CRI compatibility / allocation test:
Node taints / trusted labels / affinity:
Node IAM / workload identity / metadata protection:
Pod Security level/version and exceptions:
App securityContext / user / seccomp / capabilities:
Host device mounts / hostPath / privileged use:
App image digest / signer / SBOM / scan:
Driver/Operator image provenance / approvals:
Framework/CUDA/ROCm compatibility:
Model artifact checksum/provenance/source:
Object storage / model registry permissions:
Secrets / KMS / PVC / local cache lifecycle:
NetworkPolicy / egress / RDMA fabric restrictions:
Quota / priority / GPU sharing fairness:
GPU health metrics / ECC/Xid baseline:
Positive GPU allocation and compute test:
Negative privileged/hostPath Pod policy test:
Negative unauthorized tenant device request test:
Cold node test / plugin registration:
Driver/MIG update and rollback plan:
Checkpoint/DR test:
Exception ID / owner / expiry:
Incident/quarantine runbook:
Decision = GO / HOLD / BLOCK / ISOLATE / ROLLBACK
Evidence IDs / approvers / follow-up deadline:
```

### 57.1. Quy tắc xử lý bằng chứng

Không paste Kubernetes Secret `data`, model registry tokens, cloud keys, GPU memory dumps, private model weights, customer datasets hoặc unredacted profiler traces vào hồ sơ thường. Lưu metadata hoặc references tới evidence store được bảo vệ.

### 57.2. Cách ra quyết định

- **GO:** approved GPU platform, least-privilege app, allocated device tests PASS, isolation/data trust phù hợp, recovery/capacity PASS.
- **HOLD:** chưa rõ VRAM isolation, plugin/driver version mismatch, thiếu image provenance, hoặc compatibility chưa test.
- **BLOCK/ISOLATE:** untrusted Pod được cấp privileged device access trái policy, suspected driver/firmware compromise hoặc data exposure nghiêm trọng.
- **ROLLBACK:** driver/Operator/MIG update gây regression và có known-good path đủ tin cậy.

## 58. Những ngộ nhận thường gặp về đặc quyền GPU

| Ngộ nhận | Thực tế |
|---|---|
| “Muốn dùng GPU phải đặt privileged=true.” | App GPU thường chỉ cần allocated device qua plugin/runtime phù hợp. |
| “GPU resource request tự cấp kernel driver.” | Driver phải được platform/node provision. |
| “`nvidia.com/gpu: 1` chắc chắn là GPU vật lý độc quyền.” | Phụ thuộc plugin/MIG/sharing configuration. |
| “Có GPU resource là có quyền truy cập mọi GPU.” | Phải kiểm actual device allocation/runtime access; không trao host devices bừa. |
| “GPU request là quota VRAM.” | Không tự đặt VRAM hard limit như host RAM cgroup. |
| “`CUDA_VISIBLE_DEVICES` là security boundary.” | Chỉ ảnh hưởng device visibility của thư viện, không thay runtime/device authorization. |
| “Mount `/dev` read-only là cách an toàn để cấp GPU.” | Có thể expose devices khác và làm mất scope cấp phát. |
| “App Pod lỗi driver thì tăng SYS_ADMIN sẽ giúp.” | Cần chẩn đoán driver/kernel/ABI/runtime; không tăng quyền mặc định. |
| “Driver/Operator không ảnh hưởng application secrets.” | Host-level compromise có thể ảnh hưởng Pods/volumes trên node. |
| “Device plugin không cần audit vì chỉ cấp phát tài nguyên.” | Plugin quyết định device mappings và có host-level trust. |
| “CDI tự mã hóa và bảo vệ GPU memory.” | CDI là mô tả tích hợp thiết bị, không là confidentiality mechanism. |
| “DRA ResourceClaim đủ chứng minh tenant isolation.” | Claim cấp phát, không chứng minh hardware memory isolation. |
| “MIG trên mọi GPU có cùng security guarantees.” | Phụ thuộc model, driver, profile, vendor guidance. |
| “MIG nghĩa là nhiều failure domains độc lập.” | Instances có thể cùng GPU vật lý/driver/power domain. |
| “Time-slicing chia VRAM hoàn toàn độc lập.” | Không được suy từ scheduling/replica count. |
| “MPS tương đương isolated VM.” | Không; cần đánh giá mode/hardware và shared context risks. |
| “GPU memory được scrub chỉ vì Pod bị xóa.” | Cần vendor guarantees và reset/teardown evidence. |
| “PSS Restricted tự kiểm GPU device permissions.” | Nó kiểm cấu hình Pod, không toàn bộ GPU driver/runtime/memory behavior. |
| “GPU Operator privileged thì app cũng cần privileged.” | Hai trust boundaries khác nhau. |
| “Operator image signed là firmware chắc an toàn.” | Cần kiểm node/firmware/driver trust và scope evidence. |
| “Node GPU riêng tự khóa mọi tenant khác.” | Cần RBAC/admission/taints/affinity/trusted labels. |
| “Khi GPU node thiếu capacity, bỏ affinity là hợp lý.” | Có thể vi phạm data security; cần approved capacity. |
| “GPU exporter tăng visibility nên có thể đọc toàn bộ data.” | Telemetry cần least privilege và privacy review. |
| “Model file là dữ liệu, không thể chứa code risk.” | Một số loader/formats có nguy cơ thực thi code; verify source/format. |
| “SBOM của app luôn bao phủ firmware/driver host.” | Thường cần host/driver inventory và advisory riêng. |
| “GPU OOM = container memory limit exceeded.” | VRAM và host RAM là hai resource domains khác nhau. |
| “Pod Running chứng minh framework chạy GPU.” | Có thể CPU fallback hoặc GPU init lỗi. |
| “Driver update thành công nghĩa mọi job khỏe.” | Cần version/model-specific inference/training regression tests. |
| “Mất data sau GPU reset chỉ là lỗi app.” | Reset có thể ảnh hưởng active contexts; platform cần checkpoint plan. |
| “NetworkPolicy tự bảo vệ RDMA fabric.” | RDMA/SR-IOV có path riêng, cần review data plane/vendor. |
| “Confidential GPU product name chứng minh data protected end-to-end.” | Phải kiểm attestation, key release và model/driver/hardware coverage. |

## 59. Câu hỏi tự đánh giá kèm đáp án

**Câu 1.** GPU app luôn cần `privileged: true`?  
**Đáp án:** Không. Khi driver/device plugin/runtime integration hỗ trợ, app thường sử dụng allocated device với Pod ít quyền.

**Câu 2.** GPU driver ở host khác user-space CUDA library trong image thế nào?  
**Đáp án:** Kernel driver quản lý thiết bị trên node; user-space libraries/framework ở image cần tương thích host driver/runtime.

**Câu 3.** `nvidia.com/gpu: "1"` chắc chắn cấp một GPU vật lý riêng?  
**Đáp án:** Không; phụ thuộc plugin, MIG, sharing mode và resource semantics.

**Câu 4.** Extended GPU resource có thể request `0.5` trong mô hình plugin cơ bản?  
**Đáp án:** Không theo cơ chế extended resource nguyên số thông thường; sharing cần provider mechanism phù hợp.

**Câu 5.** Device plugin làm gì?  
**Đáp án:** Đăng ký/cập nhật thiết bị, resource availability/health và hỗ trợ cấp phát cho kubelet/runtime theo API.

**Câu 6.** CDI có bảo vệ model weights/VRAM không?  
**Đáp án:** Không mặc nhiên; CDI mô tả runtime device integration.

**Câu 7.** DRA ResourceClaim chứng minh GPU đã scrub dữ liệu tenant cũ?  
**Đáp án:** Không; cần isolation guarantees và tests riêng.

**Câu 8.** PSS Restricted có tự cấm app GPU hợp lệ không?  
**Đáp án:** Không mặc định; nó giới hạn Pod security fields, vendor runtime integration cần tương thích.

**Câu 9.** Khi app Pod không nhận GPU, vì sao không mount host `/dev`?  
**Đáp án:** Dễ cấp thiết bị và host access vượt mức, bypass resource allocation và security boundaries.

**Câu 10.** MIG và time-slicing khác nhau ở điểm bảo mật nào?  
**Đáp án:** MIG có hardware partition capabilities trên models hỗ trợ; time-slicing chủ yếu chia thời gian thực thi, không tự bảo đảm VRAM isolation.

**Câu 11.** `CUDA_VISIBLE_DEVICES` có là access control đủ tin cậy?  
**Đáp án:** Không, đó là visibility hint của library; runtime phải hạn device access.

**Câu 12.** GPU resource request có tự hạn GPU VRAM của app không?  
**Đáp án:** Không như host memory cgroup mặc định; cần vendor-specific profile/limits và monitoring.

**Câu 13.** Vì sao Operator nguy hiểm hơn app thường khi compromise?  
**Đáp án:** Operator/driver agents có thể có quyền host/kernel/runtime config, ảnh hưởng nhiều Pods và devices.

**Câu 14.** Node GPU pool riêng có tự cô lập workload khỏi cloud node IAM không?  
**Đáp án:** Không; node IAM, metadata protections và workload identity phải được quản lý riêng.

**Câu 15.** `kubectl apply --dry-run=server` PASS nghĩa GPU allocation thành công?  
**Đáp án:** Không; dry-run không thực hiện scheduler/runtime GPU allocation thật.

**Câu 16.** `Pod Pending: Insufficient nvidia.com/gpu` nên xử lý ra sao?  
**Đáp án:** Kiểm resource availability/health/plugin, node affinity/taints, quota và approved capacity; không tăng privileged.

**Câu 17.** GPU OOM có luôn do `limits.memory` thấp?  
**Đáp án:** Không; GPU VRAM và host RAM là hai loại bộ nhớ khác nhau.

**Câu 18.** Driver patch có thể triển khai đồng thời toàn bộ cluster GPU không?  
**Đáp án:** Không nên mặc định; cần canary, compatibility test, checkpoint/HA và rollback.

**Câu 19.** Khi nghi GPU memory leak, xóa Pod có đủ chứng minh data không còn?  
**Đáp án:** Không; cần vendor guidance, telemetry/forensic evidence, reset/host security review và credential controls.

**Câu 20.** Ba test nào quan trọng trước khi mở GPU pool cho tenant?  
**Đáp án:** Positive authorized allocation/compute; negative unauthorized GPU/privileged host access; và platform/driver/memory isolation validation theo hardware/sharing mode cùng incident/recovery readiness.

## 60. Thuật ngữ trọng tâm

- **Accelerator:** GPU/TPU/FPGA/ASIC/NIC specialized hardware.
- **GPU device plugin:** Kubernetes component giới thiệu tài nguyên GPU và cấp phát qua kubelet integration.
- **Extended resource:** resource vendor-defined như `nvidia.com/gpu`.
- **DRA — Dynamic Resource Allocation:** Kubernetes model cấp phát thiết bị bằng claims/classes/drivers tùy version.
- **CDI — Container Device Interface:** định dạng/integration cho runtime device configuration.
- **CRI — Container Runtime Interface:** giao diện kubelet dùng để vận hành containers.
- **GPU Operator:** phần mềm quản lý vòng đời driver/plugin/runtime/telemetry.
- **Kernel driver:** module host quản lý GPU.
- **Firmware:** phần mềm trên hardware/device.
- **CUDA / ROCm / oneAPI:** vendor stacks/programming/runtime ecosystems.
- **Device node:** entry trong `/dev` để user-space tương tác thiết bị.
- **IOCTL:** system call giao tiếp điều khiển với driver.
- **Device cgroup:** cơ chế hạn truy cập device numbers theo Linux/container runtime.
- **Privileged container:** container được cấp quyền host rất rộng.
- **HostPath:** volume mount đường dẫn host; nhạy cảm với device/CRI socket.
- **PSS / PSA:** Pod Security Standards và Pod Security Admission.
- **RunAsNonRoot / seccomp / capability drop:** hardening Pod Linux.
- **MIG — Multi-Instance GPU:** hardware partition GPU trên models hỗ trợ.
- **MPS — Multi-Process Service:** một số cơ chế cho các processes chia GPU execution.
- **Time-slicing:** chia thời gian sử dụng GPU giữa workloads.
- **vGPU:** virtualized GPU resource với implementation-specific isolation.
- **GPU VRAM:** bộ nhớ trên accelerator, khác host RAM.
- **Data remanence:** dữ liệu có thể tồn tại sau giải phóng tài nguyên.
- **GPU context:** trạng thái execution/memory của GPU process.
- **IOMMU:** thành phần quản lý bảo vệ/ánh xạ DMA.
- **SR-IOV / VFIO / RDMA:** công nghệ network/device virtualization và direct memory access.
- **GPUDirect:** GPU-centric high-performance data path tùy vendor/platform.
- **GPU OOM:** hết bộ nhớ accelerator, khác host memory OOM.
- **ECC / Xid:** các nhóm tín hiệu sức khỏe/lỗi GPU theo vendor.
- **Node taint / toleration / nodeAffinity:** cơ chế lập lịch, không tự là security identity.
- **Trusted node pool:** pool do platform xác thực/provision theo security baseline.
- **Workload identity:** danh tính ứng dụng dùng truy cập cloud/data/API.
- **SBOM/provenance/signature:** bằng chứng thành phần/nguồn build/tính xác thực artifacts.
- **Attestation:** bằng chứng xác nhận thuộc tính hardware/software/build theo trust model.
- **Canary:** rollout thử hạn chế trước khi mở rộng.
- **Checkpoint:** snapshot trạng thái computation để resume sau gián đoạn.
- **Blast radius:** phạm vi ảnh hưởng khi node/driver/app bị compromise.
- **Defense in depth:** lớp kiểm soát bổ sung độc lập.

## 61. Tài liệu kỹ thuật chính thức cần đối chiếu

Tài liệu và API thay đổi theo Kubernetes release, GPU model, driver/plugin/Operator và cloud provider. Trước khi triển khai production, đọc đúng **phiên bản** tương ứng:

- Kubernetes — Device Plugins: https://kubernetes.io/docs/concepts/extend-kubernetes/compute-storage-net/device-plugins/
- Kubernetes — Schedule GPUs: https://kubernetes.io/docs/tasks/manage-gpus/scheduling-gpus/
- Kubernetes — Dynamic Resource Allocation: https://kubernetes.io/docs/concepts/scheduling-eviction/dynamic-resource-allocation/
- Kubernetes — Pod Security Standards: https://kubernetes.io/docs/concepts/security/pod-security-standards/
- Kubernetes — Security Context: https://kubernetes.io/docs/tasks/configure-pod-container/security-context/
- Kubernetes — Assign Pods to Nodes: https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/
- Kubernetes — Taints and Tolerations: https://kubernetes.io/docs/concepts/scheduling-eviction/taint-and-toleration/
- Kubernetes — Resource Quotas: https://kubernetes.io/docs/concepts/policy/resource-quotas/
- Kubernetes — RBAC: https://kubernetes.io/docs/reference/access-authn-authz/rbac/
- Kubernetes — Audit: https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/
- Kubernetes — RuntimeClass: https://kubernetes.io/docs/concepts/containers/runtime-class/
- Kubernetes — NetworkPolicy: https://kubernetes.io/docs/concepts/services-networking/network-policies/
- Kubernetes — Kubelet Device Manager docs/source: https://kubernetes.io/docs/concepts/extend-kubernetes/compute-storage-net/device-plugins/
- Container Device Interface: https://github.com/cncf-tags/container-device-interface
- NVIDIA — GPU Operator: https://docs.nvidia.com/datacenter/cloud-native/gpu-operator/
- NVIDIA — Kubernetes Device Plugin: https://github.com/NVIDIA/k8s-device-plugin
- NVIDIA — MIG User Guide: https://docs.nvidia.com/datacenter/tesla/mig-user-guide/
- NVIDIA — CUDA Compatibility: https://docs.nvidia.com/deploy/cuda-compatibility/
- AMD — ROCm Documentation: https://rocm.docs.amd.com/
- Intel — GPU Device Plugin: https://github.com/intel/intel-device-plugins-for-kubernetes
- CISA Known Exploited Vulnerabilities: https://www.cisa.gov/known-exploited-vulnerabilities-catalog

**Giới hạn phiên bản:** DRA schema/stability, CDI integration, MIG naming/partition behavior, time-slicing, Driver security advisories, IOMMU support, OS drivers và Device Plugin API capabilities phải được kiểm với bản thực tế. Ví dụ có `sha256:<approved-digest>`, `registry.example.invalid` và policy pseudocode là tài liệu minh họa, không phải manifests production đã được chứng thực.

## 62. Tổng kết: GPU không đòi app đặc quyền, nhưng hạ tầng GPU là vùng tin cậy cao

Thiết bị tăng tốc mang lại hiệu năng, nhưng kèm bề mặt tấn công lớn: host kernel driver, firmware, device nodes, runtime hooks/CDI, Operator/DaemonSets, VRAM, shared compute contexts, RDMA fabric, model weights và training datasets.

Mười nguyên tắc cần ghi nhớ:

1. **Phân biệt vai trò:** ứng dụng ML thường cần quyền truy cập **allocated GPU**, không cần host root; driver installer/Operator có thể cần đặc quyền hạ tầng và phải được tách riêng.
2. **Cấp phát chính thức:** dùng device plugin/DRA/runtime integration phù hợp; tránh hostPath toàn `/dev` hoặc privileged workaround.
3. **Resource count không là guarantee:** `nvidia.com/gpu: 1` không tự nói GPU vật lý riêng, VRAM quota hoặc data scrubbing.
4. **Chia sẻ phải được thẩm định:** MIG, time-slicing, MPS và vGPU có bảo đảm khác nhau; không mặc định cross-tenant isolation.
5. **Giữ Pod ít quyền:** non-root, no escalation, drop capabilities, seccomp, PSS và không gắn runtime socket.
6. **Bảo vệ driver/Operator:** trusted image/firmware release, privileged namespace/SA tách biệt, Node RBAC, audit và driver canary/rollback.
7. **Cách ly dữ liệu và identity:** model registry secrets, datasets, checkpoints, node IAM và egress scope không được lẫn với GPU resource allocation.
8. **Placement không là bảo mật hoàn chỉnh:** taints/affinity/trusted labels cần admission chặn untrusted tenant và actual Pod→GPU/node verification.
9. **Sự cố GPU có thể là sự cố host:** khi nghi compromise, preserve evidence, cô lập node, rotate credentials và rebuild nếu cần; không xem Pod delete/reset là bằng chứng đã sạch.
10. **Nghiệm thu có nhiều tầng:** policy/dry-run, scheduler/resource availability, device allocation, driver/framework compatibility, app compute tests, isolation negative tests và recovery/incident readiness.

**Thông điệp cốt lõi:** Một workload GPU an toàn không được định nghĩa bằng việc “container đã thấy GPU”, mà bằng khả năng chứng minh **ai được cấp thiết bị nào, qua driver/runtime đáng tin cậy ra sao, cần chính xác những đặc quyền gì, có thể ảnh hưởng tenant và dữ liệu nào, và điều gì xảy ra khi thiết bị, node hoặc chuỗi cung ứng bị xâm nhập**. Nếu câu trả lời chỉ là “cho Pod chạy privileged để khỏi lỗi”, kiến trúc vẫn chưa đạt yêu cầu DevSecOps.







