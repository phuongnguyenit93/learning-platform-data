# Khi nào cách ly mặc định chưa đáp ứng mô hình đe dọa

> **Chương:** Cách ly nâng cao  
> **Mô-đun:** DEVSECOPS_CONTAINER_SECURITY  
> **Trọng tâm:** Đánh giá ranh giới tin cậy của container Linux mặc định; xác định khi nào shared-kernel isolation không còn đủ; lựa chọn giữa hardening, user namespaces/rootless, sandboxed runtimes, lightweight VM/microVM, VM, node hoặc cluster chuyên biệt và confidential computing; kiểm chứng thực tế trên Docker/Kubernetes.  
> **Nguyên tắc thực hành:** Chỉ thực hiện các bài tập trên dữ liệu giả hoặc sandbox được cấp phép. Không chạy exploit kernel, không cố vượt container, không triển khai Pod privileged, hostPath nguy hiểm, host network hoặc thay RuntimeClass/CRI toàn cluster để thử. Những ví dụ có image/digest placeholder **không được deploy nguyên xi**.

Một container Linux sử dụng namespaces, cgroups, Linux capabilities, seccomp và các cơ chế kiểm soát khác để tạo môi trường chạy tương đối tách biệt. Đây là nền tảng hiệu quả cho rất nhiều ứng dụng tin cậy vừa phải. Tuy nhiên, **container mặc định không phải một máy ảo riêng**: nhiều containers vẫn chia sẻ kernel của node. Một lỗi kernel, cấu hình cấp quyền sai, mount nhầm đường dẫn host hoặc service account quá mạnh có thể khiến sự cố ở một workload ảnh hưởng đến các workloads khác.

Vì thế, câu hỏi kiến trúc không phải **“Docker hay Kubernetes có an toàn không?”**, mà là:

> **Với tài sản, đối thủ, quyền đang cấp và hậu quả cụ thể của hệ thống này, ranh giới cách ly mặc định có còn đủ hay phải thêm một ranh giới độc lập hơn?**

Ví dụ: một web service nội bộ đã được kiểm soát mã nguồn, chỉ xử lý request thông thường và không chứa dữ liệu nhạy cảm có thể phù hợp với container hardened. Ngược lại, nền tảng CI chạy mã do người dùng không tin cậy gửi lên, dịch vụ cho nhiều tenants có yêu cầu chống tràn ranh giới nghiêm ngặt hoặc workload chứa khóa giải mã cấp cao có thể cần runtime sandbox có kernel riêng, dedicated VM/cluster, chính sách identity/storage chặt hơn hoặc môi trường confidential computing tùy threat model.

**Không có giải pháp “hoàn toàn cách ly”**. MicroVM vẫn phụ thuộc hypervisor và host management plane; sandboxed runtime vẫn có attack surface; dedicated node vẫn có network/storage/identity risks; TEE không tự sửa lỗi ứng dụng. Một quyết định tốt phải có giả định, residual risks, tiêu chí kiểm thử và khả năng vận hành.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Mô tả các ranh giới trong Linux container: namespaces, cgroups, capabilities, seccomp, AppArmor/SELinux, user namespaces và host kernel.
2. Chỉ ra các lỗ hổng về *mô hình* mà hardening chỉ giảm thiểu chứ không xóa: shared kernel, host integration, multi-tenant resource sharing, đường truy cập dữ liệu và quyền API.
3. Viết threat model dựa trên tài sản, attacker entry point, quyền ban đầu, giả định tin cậy, đường tấn công, hậu quả và mức chấp nhận rủi ro.
4. Nhận biết dấu hiệu phải đánh giá enhanced isolation: chạy mã không tin cậy, cross-tenant workloads, yêu cầu regulatory/data residency, đặc quyền kernel/host, độ nhạy dữ liệu cao hoặc hậu quả compromise lớn.
5. Phân biệt rootless container, user namespace remapping, restricted Pod và sandboxed runtime; không đánh đồng các giải pháp đó với VM có kernel riêng.
6. So sánh gVisor, Kata Containers/microVM, hypervisor VM, dedicated node/cluster và confidential containers theo trust boundary, tính tương thích, hiệu năng và chi phí.
7. Hiểu vai trò `RuntimeClass`, CRI runtime handler, node scheduling, admission policies, workload identity và network/storage isolation trong Kubernetes.
8. Nhận biết vì sao taints/tolerations, node affinity hoặc namespace riêng **không tự tạo security boundary** giữa các tenants.
9. Thiết kế defense-in-depth cho image/supply chain, RBAC, ServiceAccount, secrets, network, storage, runtime và incident response.
10. Lập access/threat matrix và ra quyết định theo mức rủi ro, không lựa chọn công nghệ chỉ dựa vào tên sản phẩm.
11. Thực hành static review, mô phỏng offline và kiểm tra metadata an toàn mà không cần exploit hoặc quyền cluster-admin.
12. Xây tiêu chí nghiệm thu, metrics/negative tests, rollback và runbook khi sandbox hoặc node isolation thất bại.

## 1. Cách ly container mặc định thực sự bảo vệ những gì?

### 1.1. Một container không khởi chạy kernel riêng

Trong kiến trúc container Linux phổ biến:

```mermaid
flowchart TB
  H["Physical host / virtual machine node"]
  K["Một Linux host kernel dùng chung"]
  R["Container runtime / CRI / kubelet"]
  A["Container A: web app"]
  B["Container B: batch worker"]
  C["Container C: tenant khác"]
  H --> K
  K --> R
  R --> A
  R --> B
  R --> C
```

Containers được tách một số “góc nhìn” hệ thống và quyền; hệ điều hành nền tảng vẫn cung cấp syscall và quản lý tài nguyên. Do đó:

- Lỗi trong **ứng dụng** A thường có thể bị giới hạn trong container A nếu các lớp kiểm soát đúng.
- Lỗi trong **kernel/shared runtime** có thể vượt ranh giới này tùy vulnerability, quyền và cơ chế khai thác.
- Một container được cấp `--privileged`, mount host root, Docker socket hoặc quyền kernel rộng có thể phá nhiều giả định ban đầu.
- Một container không có quyền root vẫn có thể gây hại qua credential đã mount, API RBAC, network và dữ liệu shared.

Sự khác biệt giữa container và VM là **ranh giới kernel và trust domain**, không phải “container dễ tấn công nên không bao giờ nên dùng”. Thực tế container hardened có thể đủ cho nhiều workloads, và VM cấu hình sai vẫn có thể bị compromise.

### 1.2. Các namespaces phổ biến

| Linux namespace | Tách góc nhìn/tài nguyên gì? | Điều không giải quyết |
|---|---|---|
| Mount | Bảng mount và filesystem view | Không chặn hostPath hoặc host mount bị cấp cho container |
| PID | Process identifier tree | Không ngăn tác động qua kernel flaw hoặc privilege/hostPID |
| Network | Interfaces, routing, ports, network stack context | Không thay Kubernetes NetworkPolicy hoặc chặn egress qua CNI sai |
| IPC | Một số inter-process communication resources | Không thay auth khi cùng Pod dùng network/shared volumes |
| UTS | Hostname/domain name | Không là boundary nhạy cảm dữ liệu |
| User | Ánh xạ UID/GID và capabilities theo user namespace | Không tạo kernel riêng; không tự chặn mọi lỗi kernel |
| Cgroup | Cgroup namespace che một phần view cgroups | Không chính nó áp limits; phải có controllers/limits |
| Time | Một số offset clock view khi hỗ trợ | Không tách wall-clock/security policy toàn diện |

Linux namespaces không bao trùm mọi tài nguyên kernel: một số interfaces, device capabilities, kernel subsystems, filesystem mounts hoặc host integrations có thể vẫn là đường tương tác chung. Runtime và kernel version quyết định chi tiết.

### 1.3. Cgroups là kiểm soát tài nguyên, không phải “tường bảo mật”

Cgroups giúp giới hạn CPU, memory, PIDs và một số resource budgets khi kernel/runtime hỗ trợ. Chúng rất quan trọng để giảm:

- Memory exhaustion/OOM lan rộng.
- Fork bombs/process-count abuse.
- Tranh chấp CPU giữa workloads.
- Mức sử dụng tài nguyên không kiểm soát.

Nhưng cgroup giới hạn không **mã hóa dữ liệu**, không chặn mọi side channel, không thay kernel memory safety và không bảo đảm QoS tuyệt đối trong mọi trường hợp. Một tenant có quota đúng vẫn có thể khai thác phần kernel có bug hoặc egress tới dịch vụ nhạy cảm nếu network/RBAC cho phép.

### 1.4. Linux capabilities và `privileged`

Process root trong container có thể vẫn bị giới hạn capabilities. Một số ví dụ:

- `CAP_SYS_ADMIN` có phạm vi rất rộng và đặc biệt cần hạn chế.
- `CAP_NET_ADMIN` có thể thay network settings trong namespace tương ứng.
- `CAP_SYS_PTRACE` liên quan khả năng quan sát/debug processes theo điều kiện.
- `CAP_DAC_OVERRIDE` có thể bỏ qua phần DAC checks trong phạm vi quyền.
- `CAP_CHOWN` cho phép thay ownership theo điều kiện.

Chính xác capability cho phép thao tác nào còn phụ thuộc user namespace, kernel và LSM. Đặt `privileged: true` hoặc cấp capabilities rộng có thể biến container thành một phần hạ tầng có quyền cao; không dùng chỉ để xử lý `Permission denied` hoặc chạy một tiện ích debug.

### 1.5. Seccomp, LSM và root filesystem

Các lớp thường dùng:

- **Seccomp:** Giảm syscall surface theo profile; `RuntimeDefault` là điểm khởi đầu nếu runtime hỗ trợ.
- **AppArmor/SELinux:** Mandatory access control theo profile/label/policy để hạn chế truy cập host/filesystems/processes.
- **`no_new_privs`/`allowPrivilegeEscalation: false`:** Hạn chế một số cách tăng đặc quyền khi exec.
- **`readOnlyRootFilesystem: true`:** Hạn chế viết vào container root filesystem, nhưng writable volumes vẫn tồn tại.
- **`capabilities.drop: ["ALL"]`:** Giảm Linux capabilities, chỉ add capability thật sự cần được review.
- **`runAsNonRoot` + numeric UID:** Giảm quyền của process, không tạo ranh giới kernel.

Những control này **giảm tấn công và hậu quả**, không chứng minh không còn lỗi kernel hoặc mọi đường dữ liệu bị cô lập.

### 1.6. Pod không phải một VM riêng cho từng container

Trong Kubernetes, containers trong cùng Pod thường **chia sẻ network namespace** và có thể chia sẻ volumes; PID namespace có thể được chia sẻ theo cấu hình. Một sidecar có quyền cao có thể làm thay đổi threat model của app container. Việc khác container name/image **không** tự tách trust domain:

- Localhost của Pod có thể nối được giữa containers.
- Shared volumes có thể chứa secrets hoặc credential data.
- Pod-level Linux group/security settings tác động đến nhiều containers.
- Sidecar/mutating webhook injection có thể thêm mounts/credentials sau render.

Nếu hai thành phần thực sự thuộc hai tenants khác nhau, đừng đặt chung Pod rồi kỳ vọng container boundary đủ như hai VM biệt lập.

## 2. Ranh giới tin cậy: phân biệt "vùng nhìn thấy" và "vùng có thể ảnh hưởng"

### 2.1. Một sơ đồ trust boundary thực tế

```mermaid
flowchart LR
  U["Untrusted input / code / tenant"]
  APP["Application process"]
  NS["Linux namespaces, cgroup, seccomp, LSM"]
  K["Host kernel + CRI"]
  NODE["Node & peer Pods"]
  API["Kubernetes API / RBAC"]
  DATA["PVC / shared data / secrets"]
  NET["Network & cloud metadata"]
  U --> APP
  APP --> NS --> K --> NODE
  APP --> API
  APP --> DATA
  APP --> NET
```

Một attacker không nhất thiết phải “container escape” để tạo sự cố nghiêm trọng:

1. RCE trong app và đọc ServiceAccount token đã mount.
2. Dùng RBAC rộng để đọc Kubernetes Secrets hoặc tạo Pod đặc quyền.
3. Đọc shared PVC của tenant khác qua group/ACL sai.
4. Gọi cloud metadata endpoint và lấy cloud identity.
5. Tấn công dịch vụ nội bộ qua egress không hạn chế.
6. Lạm dụng imagePullSecrets, CI tokens hoặc registry credentials có quyền push.

Vì vậy, **nâng cấp runtime isolation** chỉ là một phần đáp án. Nếu credential vẫn quá rộng, microVM sẽ không tự ngăn API abuse được app cho phép.

### 2.2. Ba mặt phẳng cần xét

| Mặt phẳng | Ví dụ | Lớp kiểm soát chính |
|---|---|---|
| Data plane | Process syscall, file, network, kernel, volumes | Namespaces/LSM/seccomp/VM/NetworkPolicy/ACL |
| Control plane | Kubernetes API, admission, controllers, CRI operations | RBAC, API authn/authz, admission, audit, HA |
| Supply chain | Image registry, build runner, SBOM, CI secrets, provenance | Scan, signed digest, isolation runner, secret scopes |

Nếu control plane credentials bị lộ, attacker có thể phá ranh giới data plane bằng cách tạo workload mới qua API (tùy RBAC và admission). Nếu image bị thay bằng artifact độc hại, hardened runtime có thể giảm blast radius nhưng không đảm bảo dữ liệu app đang được phép đọc được bảo vệ khỏi chính mã độc đó.

### 2.3. Rủi ro theo mối quan hệ tenant

- **Single trusted team, nhiều microservices:** Có thể chấp nhận shared-kernel containers hardened với policy và monitoring.
- **Multiple teams thuộc một tổ chức:** Cần tăng chặt RBAC, network/secret/storage isolation; đánh giá khả năng bị compromise một team.
- **Multiple customers/tenants với mức tin cậy khác nhau:** Shared kernel có thể vượt risk appetite; cân nhắc sandbox runtime, VM hoặc node/cluster isolation.
- **User-provided code / plugin / untrusted CI:** Mặc định coi code có thể độc hại; cần sandbox mạnh và hạn chế egress/credentials/lifetime.
- **Confidential regulated workloads:** Ngoài runtime, xem memory encryption, attestation, key release, data lifecycle và cloud operator threat model.

Không quyết định chỉ dựa vào số Pod hoặc tên namespace. **Ai kiểm soát code và ai chịu hậu quả compromise** quan trọng hơn số container.

### 2.4. Mức hậu quả của sai sót

Một container escape trên node chỉ chạy dữ liệu giả có tác động khác với một escape trên node có:

- ServiceAccount/metadata credentials quyền cao.
- Khóa KMS, database encryption keys, HSM access.
- HostPath hoặc CSI volume chứa dữ liệu của khách hàng khác.
- Container runtime socket hoặc kubelet credentials.
- Network tới control-plane/admin systems.
- Các workloads billing, payments, authentication.

Risk đánh giá bằng **likelihood × impact** (có thể dùng thang định tính), không chỉ CVSS của một lỗi kernel.

## 3. Viết threat model trước khi chọn công nghệ

### 3.1. Đầu vào tối thiểu

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Asset | Dữ liệu/credential/availability nào cần bảo vệ? |
| Actor | Ai có thể chủ động gửi mã, YAML, image, syscall hoặc request? |
| Entry point | Web API, CI job, notebook, plugin, untrusted image, shell? |
| Initial privilege | UID/GID/capabilities, SA RBAC, volumes, network egress? |
| Trust boundary | App→container→kernel→node→cluster→cloud IAM ở đâu? |
| Attack path | Có đường đọc secrets/hostPath/API/metadata hoặc kernel surface không? |
| Consequence | Data leak, lateral movement, integrity corruption, DoS, host takeover? |
| Existing mitigations | PSA, seccomp, userns, NetworkPolicy, isolation runtime, monitoring? |
| Residual risk | Sau mitigations, điều gì vẫn có thể xảy ra và ai chấp nhận? |
| Verification | Bằng chứng kỹ thuật nào đo được giả định, không cần exploit? |

### 3.2. Ví dụ A — API nội bộ tin cậy vừa phải

**Workload:** REST API do team nội bộ phát triển, image qua CI signed, không chạy user-supplied code, dữ liệu customer được tách bằng application authorization và PVC riêng.

**Attacker:** Có thể gửi HTTP input, có khả năng khai thác lỗi app; không trực tiếp push arbitrary image hoặc tạo Pod.

**Thiết kế ban đầu hợp lý:** Restricted Pod, non-root, drop capabilities, RuntimeDefault seccomp, read-only rootfs nếu tương thích, không mount SA token khi không cần, scoped RBAC, NetworkPolicy/egress, secrets management, isolated PVC và runtime monitoring.

**Điểm tăng cấp:** Nếu API xử lý dữ liệu cấp tối mật, chạy trên node cùng tenants không tin cậy hoặc có thêm untrusted code execution, cần đánh giá VM/sandbox/dedicated infrastructure. Không kết luận luôn cần microVM cho mọi REST API.

### 3.3. Ví dụ B — CI chạy pull request của người lạ

**Workload:** Build/test code từ repository public; contributor có thể gửi arbitrary code trong Dockerfile, test scripts hoặc build steps.

**Attacker:** Chủ động điều khiển mã chạy bên trong runner; có thể cố đọc CI secrets, metadata credentials, sibling jobs hoặc phá node.

**Ranh giới cần xem:**

1. Runner có Docker socket/privileged/DinD không?
2. Runner là shared/long-lived hay ephemeral per job?
3. Có mount source cache/artifact của tenants khác?
4. Job có cloud credentials hoặc network tới control plane không?
5. Worker có VM/microVM riêng hoặc sandboxed container runtime không?
6. Node sau job có được tái tạo/reset theo trust policy không?

**Kết luận minh họa:** Với arbitrary untrusted code, shared-kernel container thông thường thường **không phải lựa chọn mặc định đủ an toàn** nếu nhiều customers cùng node và hậu quả cross-tenant lớn. Cân nhắc disposable VM/microVM, network isolation, no ambient credentials, cache partition và node lifecycle.

### 3.4. Ví dụ C — Multi-tenant analytics

**Workload:** Người dùng chạy SQL extension, notebook hoặc Python code tự viết.

**Rủi ro:** Access tới host kernel, dữ liệu tenant khác trong RWX share, GPU/device drivers, outbound network, sensitive environment variables.

**Hướng thiết kế:** Sandbox per tenant/job, stricter egress, identity TTL, no host device unless necessary, storage isolation và quota. Nếu workload dùng GPU, phải đánh giá **GPU driver/device isolation và DMA/IOMMU**; VM riêng vẫn cần xác minh pass-through/vGPU boundary, không tự đảm bảo.

### 3.5. Phân tích STRIDE theo ranh giới

| STRIDE | Ví dụ trong container platform | Control phù hợp |
|---|---|---|
| Spoofing | Dùng lại SA token/cloud credentials từ container khác | Scoped identity, short-lived tokens, no unnecessary mount |
| Tampering | Ghi shared PVC, sửa image tag, hostPath writes | RO mounts, ACL, immutable digest, registry protection |
| Repudiation | Không biết job/tenant nào đã gọi Kubernetes API | Audit identity, tracing, signed job metadata |
| Information disclosure | Đọc host secrets, tenant memory/file/cache | Isolation runtime, no host mounts, network/data segregation |
| Denial of service | Memory/PID/IO contention, kernel panic | Cgroups, quota, dedicated node, rate limit, fault domains |
| Elevation of privilege | Privileged Pod, broad capabilities, kernel exploit | PSA/admission, seccomp/LSM, userns, sandbox/VM boundary |

STRIDE là cách tổ chức câu hỏi, **không tự chứng minh một attack path khả thi**. Cần evidence về quyền, exposure và environment cụ thể.

## 4. Dấu hiệu cho thấy cách ly mặc định có thể chưa đủ

### 4.1. Mười hai tín hiệu cần mở architecture review

1. **Chạy arbitrary/untrusted code** của khách hàng, contributor, plugin hoặc data-science notebook.
2. **Multi-tenant host** với tenants không có quan hệ tin cậy và dữ liệu cần cô lập nghiêm ngặt.
3. **High-impact data/keys**: PII nhạy cảm, tiền, xác thực, signing key, regulated records.
4. **Kernel attack surface lớn**: syscall/device/network/FS code paths phức tạp, yêu cầu capabilities rộng.
5. **Host integration bắt buộc**: `privileged`, `hostPID`, `hostNetwork`, hostPath, runtime socket, device plugins.
6. **Container escape/lateral movement có hậu quả lớn** vì node đặt workloads đặc quyền hoặc nhiều tenants.
7. **Yêu cầu memory confidentiality** chống một số threat actors thuộc host/hypervisor/cloud operator.
8. **Runner/worker tồn tại lâu**, giữ cache, volumes hoặc credentials từ nhiều jobs/tenants.
9. **Shared resources yếu isolation**: RWX PVC cross-tenant, shared GPU, kubelet host paths, socket.
10. **Lịch sử incident hoặc security findings** chỉ ra giới hạn hiện tại đã bị vượt hoặc không thể kiểm chứng.
11. **Risk appetite/contract/regulatory requirements** đòi dedicated tenancy, independent kernel hoặc cryptographic attestation.
12. **Thiếu ability to patch** kernel nhanh dù workload tiếp xúc mã không tin cậy, hoặc cần fault-domain independence hơn.

Một tín hiệu chưa tự quyết định phải dùng microVM; nó kích hoạt review để chọn **control phù hợp với attack path**.

### 4.2. Những trường hợp chỉ cần hardening tốt hơn

Không phải mọi security finding yêu cầu thay runtime:

- Container đang chạy root vì image chưa được sửa → sửa UID/capabilities.
- App gắn ServiceAccount token dù không dùng API → tắt auto-mount, giảm RBAC.
- Pod dùng `latest` không pin digest → kiểm soát supply chain và registry.
- Secrets được đặt trong environment/log → sửa secrets handling.
- Không có egress policy → xây CNI NetworkPolicy/proxy enforcement.
- PVC group/ACL mở quá rộng → tách data/permissions.
- CI có sẵn root credentials → cắt giảm quyền, secret scope và token TTL.

Chuyển sang VM mà giữ các lỗi trên **không làm chúng biến mất**.

### 4.3. Mức độ đe dọa theo quyền kiểm soát của attacker

| Attacker có thể... | Mô hình phòng thủ nên bắt đầu từ đâu? |
|---|---|
| Chỉ gửi HTTP requests | Secure coding, input validation, WAF/rate limit, hardened container, monitoring |
| Upload file được app parse | Parser sandbox/resource limits, FS/egress isolation, consider enhanced isolation theo rủi ro |
| Gửi custom WASM/plugin nhưng runtime giới hạn | Review language sandbox và host calls, stronger isolation khi escape impact lớn |
| Chạy arbitrary native code trong job | Sandbox/microVM/ephemeral VM, no ambient credentials, dedicated fault domain |
| Tự đẩy image và tạo Pod | Admission/supply-chain+RBAC policy, sandbox class và tenant separation |
| Có quyền root trong host/node | Container boundary không đáng tin; tập trung host/cluster root controls, VM/cloud isolation và incident response |
| Điều khiển Kubernetes cluster-admin | Nhiều Pod policies có thể bị thay/bỏ; phải tách admin plane/trust domain và audit |

### 4.4. Đặt câu hỏi “nếu container escape thì sao?”

Một phép thử suy nghĩ hiệu quả:

> Nếu attacker có thể thực thi mã với quyền process hiện tại, và giả sử tồn tại một lỗi kernel/CRI cho phép vượt ranh giới container, tài sản nào trên cùng node/cluster có thể bị ảnh hưởng?

Không cần mô tả cách khai thác lỗi. Hãy lập danh sách workloads cùng node, credentials, host mount paths, network reachability, data classification, khả năng thay runtime socket và tốc độ phát hiện/khôi phục. Nếu mức ảnh hưởng vượt risk appetite, cần **tách thêm ranh giới**, không chỉ tăng điểm benchmark.

## 5. Thang lựa chọn isolation theo rủi ro

### 5.1. Đừng nhầm “mạnh hơn” với “thay thế mọi control”

Ta có thể hình dung các lựa chọn từ ít thay đổi hạ tầng đến thêm ranh giới độc lập hơn:

```mermaid
flowchart TD
  A["Shared-kernel container + least privilege"]
  B["User namespaces / rootless + hardened policies"]
  C["Sandboxed container runtime: userspace kernel hoặc VM boundary"]
  D["Dedicated VM/microVM per tenant/job"]
  E["Dedicated node / node pool / cluster / account"]
  F["Confidential computing + attestation theo threat model"]
  A --> B --> C --> D --> E
  E -.->|"Có thể kết hợp, không phải bậc tuyến tính"| F
  B -.->|"Có thể bổ sung"| E
  C -.->|"Vẫn cần RBAC/network/storage"| F
```

Sơ đồ không nói mỗi hàng chắc chắn bảo vệ nhiều hơn trên mọi tiêu chí. Ví dụ:

- gVisor giảm tiếp xúc trực tiếp tới host kernel nhưng có compatibility/overhead khác VM.
- Kata thêm guest kernel và hypervisor boundary nhưng device/virtio/host integration là attack surface.
- Dedicated node tách scheduler/data-plane placement nhưng **không tách Kubernetes control plane** nếu cùng cluster.
- Dedicated cluster/account tách blast radius quản trị tốt hơn nhưng vẫn có provider IAM/shared services.
- Confidential containers nhắm bảo vệ dữ liệu trong khi chạy khỏi một số host-level threat actors; không tự làm app/identity/network an toàn.

### 5.2. Bảng quyết định nhanh

| Giải pháp | Boundary chính | Phù hợp khi | Không tự giải quyết |
|---|---|---|---|
| Hardened Linux container | Namespaces/cgroups/LSM/seccomp/capabilities trên kernel chung | Trusted code; rủi ro shared kernel chấp nhận được | Kernel escape, excessive API credentials |
| User namespaces/rootless | UID/GID mapping và giảm host-root authority | Giảm rủi ro container root, nested workloads tùy thiết kế | Kernel flaw, host mounts/secret exposure |
| gVisor-like sandbox | Userspace kernel/syscall interception boundary | Code ít tin cậy cần giới hạn host kernel syscalls | Mọi kernel/runtime bug; storage/network identity |
| Kata/microVM sandbox | Guest kernel tách khỏi host kernel qua hypervisor | Untrusted code/multi-tenant compute, cần OS isolation rõ hơn | Hypervisor/VM escape, cloud IAM, side channels |
| Per-job VM | Guest OS riêng và lifecycle độc lập | Disposable untrusted CI, stronger per-tenant fault domain | Shared control-plane credentials, poor secret policies |
| Dedicated node/pool | Placement/host separation | High-impact workloads cần tránh co-resident attacker | Cluster-admin/common control-plane compromise |
| Dedicated cluster/account | API/control-plane/IAM và data plane tách hơn | Regulated tenant, separate trust ownership | Shared cloud dependencies, configuration weaknesses |
| Confidential VM/container | Hardware-backed protected memory/attestation ở supported platform | Host/hypervisor confidentiality threat model | Malicious guest app, compromised tenant API credentials |

### 5.3. Hai trục không được cộng gộp

**Trục A — Compute execution isolation:** Khả năng code của tenant tác động host kernel/hypervisor/peer workloads.

**Trục B — Data/control-plane isolation:** Ai có quyền mount volumes, đọc secret, gọi Kubernetes/cloud API, tạo workload, thay network policy, truy cập KMS?

Một VM có compute isolation tốt nhưng được cấp cloud IAM role `*:*` vẫn nguy hiểm. Một container hardened có secrets scope tốt nhưng đặt cạnh arbitrary untrusted code trên shared kernel vẫn có residual host-kernel risk.

### 5.4. Tiêu chí chọn có trọng số

| Tiêu chí | Câu hỏi đánh giá |
|---|---|
| Attack surface | Kernel syscalls/devices/network/filesystems nào bị phơi bày? |
| Isolation strength | Có thêm guest kernel/hypervisor hay chỉ thay mapping? |
| Tenant boundary | Tenant A có cùng host kernel/control plane/data share với B không? |
| Credential blast radius | Token nào được cấp và có TTL/scope gì? |
| Workload compatibility | Có cần ptrace/eBPF/FUSE/GPU/hugepages/host networking? |
| Performance | Cold start, syscall overhead, IOPS, networking latency, memory tax? |
| Operability | Runtime handler, node images, upgrade, logs, debugging, backup? |
| Recovery | Có recreate/reset VM/job/node nhanh và cô lập được không? |
| Assurance | Có test, attestation, telemetry và vendor support đúng version không? |
| Cost | Mật độ workload, chi phí VM/cluster, rollout và vận hành? |

Nên ghi rõ **tiêu chí nào là hard requirement**: ví dụ “arbitrary native code của 2 customers không được dùng chung host kernel” không thể được giải quyết bằng cách chỉ tăng requests/limits.

### 5.5. Ma trận đề xuất theo tình huống (không phải luật cứng)

| Workload giả định | Hướng đầu tiên | Trigger nâng cấp |
|---|---|---|
| Web service nội bộ, code được review | Hardened container + PSA/RBAC/NetworkPolicy | Dữ liệu/tenancy hay exploit impact tăng |
| Job xử lý file untrusted theo parser native | Hardened + parser sandbox; cân nhắc gVisor/microVM | Parser chạy code/untrusted native operations |
| CI public pull requests | Per-job ephemeral VM/microVM hoặc sandbox mạnh | Shared-kernel runners chứa nhiều tenants/secrets |
| Notebook SaaS chạy Python arbitrary | Sandbox per tenant/job + isolated storage/egress | High-value cross-tenant exposure |
| CNI/CSI agent cần host privileges | Dedicated privileged node/system pool + review host controls | Host compromise ảnh hưởng workloads không tin cậy |
| Customer-controlled containers | Sandboxed runtime và/hoặc VM per customer | Contract isolation/escape blast radius quá lớn |
| Highly regulated signer/key service | Dedicated plane, KMS/HSM, possibly confidential compute | Host/cloud operator confidentiality requirement |
| GPU multi-tenant ML | GPU-aware isolation, driver audit, node/VM strategy | GPU side-channel/device risk không chấp nhận |

Trong tất cả trường hợp vẫn cần image scanning, secrets governance, vulnerability remediation, logging và incident response.

## 6. Mô hình “blast radius” và residual risk

### 6.1. Đánh giá hậu quả theo các ranh giới

Một incident có thể ảnh hưởng các cấp:

```text
Level 0: Process / container
Level 1: Pod / shared volumes and localhost
Level 2: Node kernel / kubelet / peer Pods
Level 3: Namespace / shared PVC / network
Level 4: Kubernetes API / cluster admin plane
Level 5: Cloud account / registry / KMS / other clusters
```

Đây chỉ là phân loại tác động; không phải mọi attack path tự tiến từ Level 0→5. Ví dụ token cloud IAM đã mount có thể làm attacker chạm tài sản cloud từ chính Level 0 **mà không cần container escape**.

### 6.2. Minh họa hai cấu hình cùng process UID

| Thuộc tính | App A | App B |
|---|---|---|
| Container UID | 10001 | 10001 |
| Privileged | false | false |
| SA token | Không mount | Đã mount |
| RBAC | Không quyền API | List/watch Secrets trong namespace |
| Volumes | PVC riêng | Shared RWX chứa tenant khác |
| Network egress | Chỉ backend API | Tới Kubernetes API/cloud metadata |
| Node | Dedicated trusted pool | Shared với untrusted CI jobs |

Dù cả hai cùng non-root, App B có attack paths và blast radius lớn hơn. Nếu chỉ thêm microVM cho App B nhưng giữ RBAC/list secrets và shared PVC quá rộng, tác động dữ liệu có thể vẫn lớn. Phải **sửa data/control-plane permissions đồng thời** với compute isolation.

### 6.3. Attack surface reduction khác containment

- **Prevention:** Chặn tạo Pod privileged, chặn unsigned image, không cấp hostPath, review CVEs.
- **Surface reduction:** Seccomp, caps drop, network egress restrictions, không mount token.
- **Containment:** Sandbox guest kernel, per-tenant VM, dedicated node/cluster, quota.
- **Detection:** eBPF/audit/runtime events, anomalous API access, SIEM alerts.
- **Recovery:** Ephemeral runner reset, immutable redeploy, rotate credentials, snapshot restore.

Không đặt tất cả thành một chỉ số “container security 95%”; các control đo khía cạnh khác nhau và phụ thuộc assumptions.

### 6.4. Chính sách chấp nhận rủi ro có trách nhiệm

Một kiến trúc được chấp thuận nên có:

```yaml
# DOCUMENTATION EXAMPLE — không phải Kubernetes resource.
risk_decision_id: ISO-RISK-LAB-001
asset: "customer-job-compute"
trust_level: "untrusted-native-code"
attacker_starting_access: "arbitrary-code-inside-job"
impact_if_host-compromised: "cross-tenant-compute-and-secrets"
non-negotiable_requirement: "no-cross-tenant-host-kernel-sharing"
selected_isolation: "per-job-microvm"
additional_controls:
  - "no-ambient-service-account-token"
  - "per-job-ephemeral-storage"
  - "egress-allowlist"
  - "signed-base-image"
  - "tenant-scoped-identity"
residual_risks:
  - "hypervisor-or-guest-breakout"
  - "allowed-application-data-exfiltration"
  - "cloud-control-plane-access-if-IAM-misconfigured"
verification_owner: "platform-security"
review_trigger: "runtime-upgrade-or-severity-one-incident"
approval_status: "needs-review"
```

Bản mẫu cho thấy **lý do** chọn microVM. Không coi một trường `selected_isolation` trong hồ sơ là bằng chứng hệ thống thực dùng microVM.

## 7. Hardening ở mức container: phải làm trước hoặc song song với isolation nâng cao

### 7.1. Baseline cho code được tin cậy vừa phải

Một Pod được harden thường ưu tiên:

- Image từ nguồn đã kiểm soát, digest pinning, scan CVE và SBOM.
- Process non-root, số UID/GID rõ, quyền file phù hợp.
- Drop all Linux capabilities, chỉ add tối thiểu khi cần.
- `allowPrivilegeEscalation: false`.
- `seccompProfile: RuntimeDefault`; AppArmor/SELinux profiles khi hỗ trợ.
- `readOnlyRootFilesystem: true` khi application compatible; writable `emptyDir`/PVC giới hạn.
- Không `privileged`, host namespaces, hostPath, host devices/runtime socket.
- Không tự động mount ServiceAccount token nếu ứng dụng không dùng Kubernetes API.
- Resource budgets CPU/memory/PIDs phù hợp, quota.
- Namespace default-deny egress/ingress theo CNI support và allowlist cần thiết.
- ServiceAccount riêng với RBAC tối thiểu.
- Không đặt root/KMS/admin credentials ở Pod env hoặc image layer.
- Audit, rollout/canary/rollback, runtime detection.

### 7.2. Pod YAML baseline để review

```yaml
# CẤU HÌNH THAM KHẢO; image digest/SA là placeholder, không deploy nguyên xi.
apiVersion: v1
kind: Pod
metadata:
  name: hardened-service
  namespace: isolation-lab
  labels:
    app: hardened-service
spec:
  serviceAccountName: app-no-api
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 65532
    runAsGroup: 65532
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      image: registry.example.invalid/org/api@sha256:REPLACE_WITH_APPROVED_DIGEST
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
      resources:
        requests:
          cpu: 25m
          memory: 32Mi
        limits:
          cpu: 250m
          memory: 128Mi
      volumeMounts:
        - name: scratch
          mountPath: /tmp
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: 64Mi
```

**Không bảo đảm manifest chạy ngay:** ServiceAccount `app-no-api` phải tồn tại trong namespace và image phải có digest hợp lệ, app tương thích non-root/RO rootfs, memory/PIDs/FS permissions đúng. Pod Security Admission/RuntimeClass/CSI/NetworkPolicy ở cluster còn ảnh hưởng. Ví dụ này thể hiện **baseline**, không phải proof of isolation.

### 7.3. Vì sao `readOnlyRootFilesystem` không che credential?

Một rootfs read-only ngăn ghi vào image filesystem, **không ngăn đọc** file được mount tại `/var/run/secrets`, không chặn ghi tới PVC RW và không cô lập network namespace khỏi container khác trong Pod. Token vẫn có thể bị exfiltrate từ một process bị compromise. Cần scope/duration của secrets, group permissions và identity riêng.

### 7.4. Khi hardening đi ngược compatibility

Ứng dụng có thể cần ghi cache/log hoặc bind cổng thấp; giải pháp:

1. Chuyển logs ra stdout/stderr.
2. Cấu hình cache vào `emptyDir` size-limited hoặc storage riêng.
3. Dùng non-privileged port khi có thể.
4. Loại bỏ dependency yêu cầu `CAP_SYS_ADMIN` nếu không thật sự cần.
5. Test startup/cold-start/error-path và profiler trong staging.
6. Nếu vẫn cần đặc quyền, đưa workload vào **lớp vận hành riêng** với approval, không nới toàn namespace.

Không mặc định tăng capabilities hay disable seccomp để chữa lỗi trước khi xác định syscall/permission thực.

### 7.5. Pod Security Admission và policy bổ sung

PSA `restricted`/`baseline` giúp đặt giới hạn Pod-level cho nhiều cấu hình đặc quyền, nhưng không:

- Kiểm soát mọi cloud IAM credential.
- Tự xác minh image signatures.
- Bảo đảm user namespace hoặc microVM thật đang dùng.
- Chứng minh NetworkPolicy enforcement.
- Bảo vệ tất cả kernel flaws.
- Quyết định tenant nào được mount một PVC theo data classification.

Điều cần có là **policy matrix** phối hợp PSA, RBAC, signed images, admission cho RuntimeClass/host mounts, network/storage controls và actual runtime evidence.

## 8. User namespaces và rootless: giảm host-root risk đúng cách

### 8.1. Numeric UID bên trong không phải host UID

User namespace ánh xạ UID/GID bên trong container/Pod sang IDs khác ở host. Ví dụ:

```text
Inside namespace: uid 0
Host mapped uid: 100000 (minh họa)

Inside namespace: uid 1000
Host mapped uid: 101000 (minh họa)
```

Nếu support và mapping được cấu hình đúng, root trong user namespace **không đồng nghĩa host root** và capabilities được giới hạn theo phạm vi user namespace. Điều này giúp giảm tác hại của một số trường hợp process trong container giữ UID 0 hoặc thao tác files.

### 8.2. User namespace không có kernel riêng

Userns:

- Giảm một phần quyền host UID/capabilities.
- Có thể giảm attack impact của container process khi filesystem mapping đúng.
- Tương tác với volume/ID mapping, storage và runtime support.

Nhưng:

- Vẫn gọi host kernel.
- Một số kernel attack surface liên quan userns có thể khác/increase nếu cấu hình rộng.
- Không cắt cloud API/SA token exfiltration.
- Không thay NetworkPolicy, SELinux/AppArmor, seccomp.
- Không tự tách cross-tenant workloads thành VM độc lập.

**Không thể dùng “UID đã remap” làm bằng chứng chống kernel escape tuyệt đối.**

### 8.3. Docker rootless khác container non-root

| Khái niệm | Điều thay đổi | Không đảm bảo |
|---|---|---|
| App chạy `USER 10001` | Process UID trong container | Docker daemon vẫn có thể chạy root trên host |
| Docker `--user 10001:10001` | Runtime process UID/GID | Không rootless hóa daemon |
| Docker userns-remap | Ánh xạ container UIDs tới subuids trên host | Không thay security của mọi mounts/devices |
| Rootless Docker Engine | Daemon + containers chạy không có host-root theo thiết kế | Mọi network/storage feature tương thích hay immune kernel bugs |
| Kubernetes Pod user namespaces | UID/GID mapping cho Pod khi kernel/runtime/cluster hỗ trợ | Mọi Pod/PVC/CSI dùng được tự động |

Chọn đúng control cho đúng threat model. Nếu attacker chiếm một container trên rootful Docker host với Docker socket được mount, chạy app non-root thường không ngăn truy cập Docker API nếu socket permission cho phép.

### 8.4. Kubernetes `hostUsers: false` là option có điều kiện

Kubernetes hỗ trợ Pod user namespaces trong các versions/runtime/storage/kernel đáp ứng yêu cầu; ví dụ **minh họa**:

```yaml
# PHỤ THUỘC KUBERNETES VERSION / RUNTIME / NODE / VOLUME SUPPORT.
# KHÔNG APPLY NẾU CHƯA KIỂM TRA FEATURE VÀ COMPATIBILITY.
apiVersion: v1
kind: Pod
metadata:
  name: userns-lab-demo
  namespace: isolation-lab
spec:
  hostUsers: false
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: worker
      image: registry.example.invalid/org/worker@sha256:REPLACE_WITH_APPROVED_DIGEST
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
```

**Không** khẳng định mọi Kubernetes version chấp nhận field hoặc node support mappings. Check:

1. Kubernetes API/schema version và feature support.
2. Kernel capabilities và CRI runtime version.
3. Filesystem/idmapped mounts/CSI/storage compatibility.
4. Pod security policies và các field không tương thích.
5. Effective host UID/GID mapping qua sanitized platform telemetry.
6. App/sidecar và backup/restore file ownership behavior.

### 8.5. Nếu volume ownership hiển thị “lạ”

Userns/ID mapping có thể khiến `stat` hiển thị numeric UID/GID khác phía host. Không “sửa” bằng `chown -R` trên PVC production khi chưa hiểu mapping, vì có thể phá dữ liệu của workloads khác. Cần phối hợp storage owner, CSI provider, snapshot/restore test và scope migration.

### 8.6. Rootless không phải sandbox cho arbitrary code tự động

Một runner rootless nhưng dùng chung kernel/node với tenant khác vẫn có host kernel attack surface và network/storage shared-resource paths. Với arbitrary hostile native code, cần đánh giá sandbox/VM boundary ngay cả khi rootless đã bật, tùy hậu quả nếu breakout.

## 9. Seccomp, LSM, syscall và host kernel attack surface

### 9.1. Vì sao syscall surface quan trọng?

Native process trong container giao tiếp với Linux kernel qua syscalls. Kernel thực thi logic của filesystem, network, memory management, namespaces, IPC, io_uring, device handling và nhiều subsystems khác tùy kernel/version. Lỗi trong kernel code path có thể tác động vượt ra khỏi process gọi nó.

Điều này tạo ra hai hướng giảm rủi ro:

1. **Giảm syscalls/permissions có thể gọi** qua seccomp, capabilities, LSM, rootless/userns và hạn chế thiết bị.
2. **Tách kernel boundary** khi threat model yêu cầu, ví dụ guest kernel trong VM hoặc userspace-kernel sandbox có cơ chế riêng.

Các hướng nên được kết hợp, không lựa chọn chỉ một.

### 9.2. `RuntimeDefault` và custom seccomp profiles

Ví dụ:

```yaml
spec:
  securityContext:
    seccompProfile:
      type: RuntimeDefault
```

`RuntimeDefault` yêu cầu runtime dùng profile mặc định của nó; danh sách syscall bị chặn và behavior phụ thuộc runtime/version. Nó hữu ích làm baseline, nhưng **không đồng nhất giữa containerd, CRI-O và các sandbox runtimes**. `Localhost` có thể tham chiếu profile tại node theo cách Kubernetes hỗ trợ, đòi hỏi lifecycle/configuration quản trị.

Custom seccomp profiles có thể chặn thêm syscalls, nhưng phải:

- Được xây từ workload behavior hợp pháp, không từ một test ngẫu nhiên duy nhất.
- Test cold start, high load, failure paths, upgrades, debug/backup operations.
- Có owner/version và rollback.
- Không khiến app yêu cầu tắt profile toàn bộ chỉ vì thiếu một syscall ít gặp.

### 9.3. AppArmor/SELinux bảo vệ tài nguyên gì?

LSM có thể ràng buộc process truy cập files, capabilities, network operations hoặc domain transitions theo policy. Cấu hình khác nhau theo distribution/runtime:

- AppArmor dùng profiles/path-oriented restrictions.
- SELinux dùng labels/types và policy-based mediation.

Không suy rằng mọi Linux node đều có cùng LSM hoặc policy đang `enforcing`. Cần kiểm tra provider/node support, sandbox/test denial và audit data. **Không** tắt SELinux/AppArmor toàn cluster để chạy một image.

### 9.4. `CAP_SYS_ADMIN` và host integrations thay đổi assumptions

Nhiều workloads hệ thống cần tương tác với kernel/host:

- CNI networking agent.
- CSI node plugin.
- Observability/eBPF node agent.
- Device/GPU drivers.
- Debug/forensics component.

Chúng có thể cần host namespaces/mounts hoặc capabilities. Không đặt các workload này cùng trust domain với untrusted tenant code trên cùng node nếu hậu quả host compromise lớn. Dùng dedicated system node pool, minimal hostPath mounts, seccomp/LSM rules phù hợp, image signing và controlled runtime access.

### 9.5. `/var/run/docker.sock` là đường vào control plane của runtime

Một container được mount Docker/container runtime socket có thể điều khiển daemon/runtime theo quyền socket và API; trong nhiều cấu hình rootful Docker, quyền đó tương đương mức host-privileged rất cao. Non-root `runAsUser` không bảo vệ nếu group/socket permissions vẫn cho phép API call.

**Không mount runtime socket** vào application/CI jobs chỉ để build image. Ưu tiên remote/isolated builders và workload identity tối thiểu. Nếu sản phẩm thực sự cần node runtime access, tách node/role, bảo vệ API và audit.

### 9.6. eBPF không phải đồng nghĩa “kernel escape”

eBPF dùng cho networking/observability/security, có verifier và permission model khác nhau theo kernel. Privileged eBPF operations có thể mở thêm kernel-facing capabilities nếu cấp cho tenant không tin cậy.

Đối với node agents cần eBPF:

- Xác định kernel feature và minimal permissions.
- Không cấp host-wide eBPF quyền cho application Pods.
- Tách agent runtime khỏi untrusted workloads khi cần.
- Xác minh updates/kernel compatibility và audit.

Không tự coi mọi eBPF agent độc hại; rủi ro nằm ở **quyền và code trust**.

### 9.7. Threat model kernel CVE cần cách tiếp cận đúng

Khi có CVE kernel/CRI liên quan namespaces, userns hoặc filesystem:

1. Xác định kernel/node image/CRI versions thực sự ảnh hưởng.
2. Kiểm tra vendor advisory và exploit prerequisites.
3. Đánh giá code trust và node co-tenancy.
4. Patch/replace nodes theo change process.
5. Nếu không patch ngay, giảm surface/đường vào, cô lập untrusted workloads hoặc chuyển sang sandbox/VM nếu khả thi.
6. Review runtime telemetry/incident indicators và residual risk.

Không dựng exploit proof-of-concept trên production để “xác minh CVE”; dùng vendor confirmation, inventory và sandbox được cho phép.

## 10. Kubernetes Pod/namespace/node: cô lập logic khác cô lập bảo mật

### 10.1. Namespace Kubernetes không phải Linux kernel namespace

Kubernetes `Namespace` cung cấp phạm vi đặt tên/authorization/quota cho API resources. Nó không tự:

- Tách kernel của Pods.
- Chặn traffic giữa namespaces.
- Mã hóa shared PVC.
- Chặn đọc ServiceAccount token.
- Phân quyền cloud IAM.
- Ngăn scheduler đặt Pods thuộc nhiều namespaces lên cùng node.

Ngược lại, Linux namespaces làm việc ở mức kernel process resources, không thay Kubernetes RBAC. Hai khái niệm trùng tên nhưng khác mục đích.

### 10.2. Taints, tolerations, affinity không phải security boundary cứng

Kubernetes scheduling controls:

- `nodeSelector` và node affinity giúp **chọn node**.
- `taints/tolerations` cho phép/hạn chế scheduler đặt Pods theo taints, nhưng toleration là quyền **được xét scheduling**, không bắt buộc node affinity.
- `topologySpreadConstraints` giúp phân tán workload theo topology.
- `RuntimeClass.scheduling` có thể bổ sung nodeSelector/tolerations cho runtime tương ứng.

**Giới hạn:** Các cơ chế này không tạo hypervisor boundary và không chống một actor có quyền thay Pod specs/taints/labels hoặc có node admin. Với yêu cầu dedicated nodes, phải kết hợp:

1. Node labels do trusted platform xác lập và bảo vệ khỏi kubelet tự sửa tùy ý bằng mechanisms phù hợp (NodeRestriction/Node authorizer khi được cấu hình).
2. Admission policy kiểm soát tenant node selectors/affinity/tolerations.
3. RBAC bảo vệ quyền tạo Pod và sửa node/RuntimeClass.
4. Dedicated node pool provisioning/host access policies.
5. Runtime/sandbox, network/storage/IAM controls tương ứng.

### 10.3. Pod Security Admission là baseline, không phải VM switch

PSA `restricted` có thể ngăn nhiều cấu hình Pod privilege không phù hợp. Nhưng nó không biến shared-kernel container thành VM, không đảm bảo `runtimeClassName` trỏ tới sandbox runtime và không tự thực hiện tenant-aware scheduling.

Một sandboxed Pod vẫn cần PSA/runtime hardening trong phạm vi platform tương thích. Một VM-based Pod có `hostNetwork`, shared privileged sidecar hoặc quá rộng cloud IAM vẫn có security gaps.

### 10.4. ServiceAccount là một đường ngoài filesystem/kernel

Khi app bị RCE, nếu Pod có mounted ServiceAccount token và RBAC `list secrets`, attacker có thể gọi Kubernetes API qua network cho dù container runtime là gVisor/Kata/VM. Cần:

- `automountServiceAccountToken: false` cho workload không dùng Kubernetes API.
- ServiceAccount riêng mỗi workload/role.
- Minimal RBAC và không cấp cluster-admin.
- Short-lived bound tokens/projected tokens audience-specific nếu cần.
- Cloud workload identity trust scope riêng.
- API audit và network egress restrictions.

**Giảm quyền credential thường đem lại lợi ích lớn trước cả việc thay runtime**.

### 10.5. Shared PVC phá ranh giới compute mạnh

Hai Pods chạy trên hai VM sandbox khác nhau nhưng cùng mount RWX share có group `0777` hoặc ACL rộng vẫn có thể đọc/sửa dữ liệu của nhau. VM sandbox không sửa POSIX ACL trên NFS/SMB backend.

Thiết kế storage theo tenant:

- PVC/backing store tách theo trust domain.
- Named ACL/group policies và mount read-only khi phù hợp.
- Encryption key management và backup/snapshot isolation.
- Không cấp hostPath/raw block host devices ngoài use case đã review.
- Theo dõi metadata ownership/volume mounts sau admission.

### 10.6. NetworkPolicy phụ thuộc CNI

NetworkPolicy là API mô tả traffic selection/policy. **Không thể giả định nó có hiệu lực nếu CNI/plugin không implement enforcement**. Một default-deny chỉ là YAML nếu enforcement không có hoặc đường network bypass nằm ngoài phạm vi CNI.

Kiểm tra:

1. CNI plugin và network policy implementation.
2. Namespace/Pod selectors và policy types ingress/egress.
3. DNS, control-plane, metadata and registry endpoints cần thiết.
4. Egress đến cloud metadata server (provider-specific).
5. Pod `hostNetwork`/node-local services và exceptions.
6. Negative connectivity tests trên sandbox.

Network isolation không thay compute isolation khi nhiều tenants share host kernel.

## 11. RuntimeClass: cầu nối tới runtime handler

### 11.1. Kubernetes không tự đổi sang sandbox nếu chỉ đặt một tên

`RuntimeClass` là tài nguyên cluster-scoped dùng để chọn container runtime handler tương ứng với CRI trên nodes. Một `RuntimeClass` có thể chỉ tới:

- Runtime thông thường.
- Sandboxed runtime.
- VM-based runtime.
- Runtime đặc biệt có scheduling/overhead behavior riêng.

**Tên `runtimeClassName: kata` hay `gvisor` không tự chứng minh Pod đang chạy trên guest kernel/microVM.** Platform phải cấu hình đúng handler, node support, runtime image/version và quan sát thực.

### 11.2. Ví dụ RuntimeClass (platform-owned; không apply lab)

```yaml
# MINH HỌA CLUSTER-SCOPED. KHÔNG TẠO/SỬA TRÊN CLUSTER CHUNG.
apiVersion: node.k8s.io/v1
kind: RuntimeClass
metadata:
  name: sandboxed-lab
handler: sandboxed-handler
overhead:
  podFixed:
    cpu: "100m"
    memory: "128Mi"
scheduling:
  nodeSelector:
    isolation.example.invalid/runtime: sandbox-capable
  tolerations:
    - key: "isolation.example.invalid/sandbox-nodes"
      operator: "Equal"
      value: "true"
      effect: "NoSchedule"
```

Các numbers, handler, label, taint là **giả định**, không phải khuyến nghị tài nguyên cho gVisor/Kata cụ thể. Runtime handler phải tồn tại trên các nodes; `overhead.podFixed` chỉ là budgeting cho runtime overhead, không đo chính xác cost của mọi ứng dụng.

### 11.3. Ví dụ workload tham chiếu RuntimeClass

```yaml
# REVIEW ONLY: class/SA/image không tồn tại trong cluster giả định.
apiVersion: batch/v1
kind: Job
metadata:
  name: sandboxed-parser
  namespace: isolation-lab
spec:
  backoffLimit: 0
  template:
    spec:
      runtimeClassName: sandboxed-lab
      serviceAccountName: no-api-access
      automountServiceAccountToken: false
      restartPolicy: Never
      securityContext:
        runAsNonRoot: true
        runAsUser: 65532
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: parser
          image: registry.example.invalid/org/parser@sha256:REPLACE_WITH_APPROVED_DIGEST
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: 100m
              memory: 256Mi
            limits:
              cpu: 1
              memory: 512Mi
          volumeMounts:
            - name: input
              mountPath: /input
              readOnly: true
            - name: scratch
              mountPath: /tmp
      volumes:
        - name: input
          configMap:
            name: fake-parser-input
        - name: scratch
          emptyDir:
            sizeLimit: 64Mi
```

**Không chạy**: Đây là mẫu cấu trúc nhằm thảo luận. Job thiếu dữ liệu/command cụ thể, ConfigMap/SA/runtime handler/digest giả; không khẳng định những flags đã được sandbox runtime thực thi tương đương kernel runtime mặc định.

### 11.4. Scheduler và runtime phải cùng thống nhất

Muốn Pod thực sự dùng sandbox handler:

1. Cluster admin provision RuntimeClass với handler chính xác.
2. CRI runtime ở target nodes đã đăng ký handler đó và image/runtime components.
3. Labels/taints/affinity dẫn Pod đến đúng node pool.
4. Admission ngăn tenant chọn default runtime khi policy bắt buộc sandbox.
5. Pod creation/kubelet logs/metrics xác minh handler được chọn và workload chạy đúng.
6. CI/static checks kiểm tra Pod templates of Deployment/Job/CronJob/StatefulSet.
7. Negative tests xác minh không thể bỏ `runtimeClassName` hoặc thay bằng class yếu hơn ngoài exception.

Một Pod có `runtimeClassName` hợp lệ về schema nhưng node thiếu handler có thể fail tại scheduling/kubelet/runtime. Đó là **runtime provisioning error**, không có nghĩa sandbox security pass.

### 11.5. `overhead` và QoS có tác động vận hành

Sandbox per-Pod/VM có overhead CPU/memory tăng so với shared-kernel containers. `RuntimeClass.overhead` giúp scheduler và kubelet tính phần fixed overhead theo support; cần đo:

- Thời gian tạo sandbox/VM và startup.
- Memory/CPU usage của guest kernel, proxy/shim và host components.
- Mật độ Pod/node, scheduling pressure.
- CPU throttling, OOM/restarts, disk/network I/O.
- HPA/autoscaling/cluster-autoscaler behavior.

Không copy `100m/128Mi` từ ví dụ làm universal default; nó tùy runtime workload profile.

### 11.6. RuntimeClass là một control có quyền cao

Tenant chỉ nên được phép chọn RuntimeClass phù hợp workload classification. Nếu dùng admission để bắt buộc `runtimeClassName`, policy phải:

- Check **default omission** (field không có).
- Check allowed values theo namespace/SA/data class.
- Check injected containers và controllers’ Pod templates.
- Không cho user tự set exception annotation để bỏ policy.
- Có platform owner, expiry và audit.

RuntimeClass cluster-scoped được bảo vệ bằng RBAC. Không tạo class “insecure” cho tenant tùy ý chỉ để vượt compatibility.

### 11.7. RuntimeClass không thay node isolation khi workload cần device host

Sandbox runtime hỗ trợ thiết bị/volume/privilege khác nhau. GPU hoặc passthrough một device driver phức tạp có thể mở boundary tới host theo cách riêng. Nếu cần host-device access, phải đánh giá cụ thể với vendor/runtime, IOMMU/SR-IOV/vGPU và node separation, không assume mọi RuntimeClass tên sandbox hỗ trợ GPU an toàn.

## 12. Sandboxed runtime kiểu gVisor: giảm tiếp xúc host kernel

gVisor triển khai nhiều system calls qua lớp userspace kernel thay vì để ứng dụng dùng trực tiếp toàn bộ syscall surface của host.

### 12.1. Ý tưởng kiến trúc

gVisor là một dự án sandboxed container runtime với lớp triển khai nhiều Linux system calls trong userspace (thường được gọi là **userspace kernel** hoặc Sentry). Cơ chế platform/systrap/KVM integration và các thành phần I/O thay đổi theo version/configuration.

```mermaid
flowchart TB
  A["Untrusted application"]
  B["Sandbox userspace kernel / Sentry"]
  C["I/O proxy / runtime support"]
  D["Host kernel và node"]
  A --> B
  B --> C
  C --> D
```

So với shared-kernel container thông thường, nhiều syscall đi qua lớp sandbox interface thay vì trực tiếp thực thi tất cả code paths trên host kernel theo cách ứng dụng yêu cầu. Nhưng **host kernel vẫn tồn tại**, và sandbox code, proxy, I/O implementation, kernel communication vẫn có vulnerability surface.

### 12.2. Khi nào phù hợp?

- Chạy untrusted scripts/CI tasks không cần nhiều features kernel đặc biệt.
- Multi-tenant web workers hoặc sandbox processing cần POSIX-ish Linux environment.
- Workloads có thể kiểm thử và chấp nhận syscall/filesystem/network compatibility differences.
- Cần giảm host kernel attack surface mà không vận hành một full VM image cho mỗi job theo mô hình được chọn.

### 12.3. Những giới hạn cần test

| Nhóm | Câu hỏi |
|---|---|
| Syscalls | App có dùng syscall chưa được sandbox runtime hỗ trợ hoàn toàn? |
| Network | TCP/UDP/DNS, loopback, packet processing, performance giống kỳ vọng không? |
| Filesystem | Mount/overlay/FUSE/inotify/io_uring/xattrs/mmap behavior có tương thích không? |
| Process tools | ptrace/profiling/perf/debugging có bị giới hạn? |
| Devices | GPU, RDMA, block devices, eBPF, custom kernel modules cần không? |
| Performance | Nhiều syscalls/file I/O có latency tăng không? |
| Isolation | Sandbox I/O proxy/host integrations có quyền và security updates gì? |
| Operations | Logs, crash dumps, metrics, runtime upgrades/rollback và CVE patch? |

Không tự khẳng định tính tương thích hoặc benchmark cụ thể; phải đo theo **gVisor version, execution platform, workload, kernel và storage/network stack**.

### 12.4. gVisor không đồng nghĩa guest kernel riêng

Trong mô hình gVisor userspace-kernel, sandbox cung cấp nhiều chức năng Linux kernel cho ứng dụng nhưng không tương đương một full Linux guest kernel được ảo hóa theo kiểu Kata/microVM. Đây là khác biệt quan trọng khi viết requirement “each tenant requires an independent kernel”:

- Một policy yêu cầu **không gọi trực tiếp nhiều host-kernel syscalls** có thể phù hợp gVisor.
- Một policy yêu cầu **guest kernel riêng được hypervisor cô lập** phải đánh giá VM-based runtime như Kata/microVM.

Các cơ chế sandbox có nhiều triển khai/phụ thuộc phiên bản; không rút ra bảo đảm chung chỉ từ chữ “sandboxed”.

### 12.5. Dữ liệu, identity và network vẫn phải tách

Ngay cả khi code chạy dưới gVisor:

- Nếu Pod có ServiceAccount token, application vẫn có thể gọi Kubernetes API theo RBAC.
- Nếu network egress mở, app có thể gửi dữ liệu đã được phép đọc ra ngoài.
- Nếu PVC RWX được mount, POSIX ACL/backend permissions vẫn quyết định access.
- Nếu input chứa secrets, code xử lý có thể đọc secrets trong phạm vi app được cấp.

Sandbox giảm một loại attack path nhưng không sửa credential/IAM logic. Thiết kế ephemeral identity, no unnecessary mounts và egress controls là bắt buộc cho untrusted jobs.

### 12.6. Cách xác minh không gây nguy hiểm

- Đối chiếu RuntimeClass → CRI handler → nodes hỗ trợ với platform owner.
- Xem runtime version/configuration và vendor docs, không dựa vào Pod label.
- Chạy app smoke/integration tests trong **sandbox được cấp**.
- Đo cold start, CPU/memory, file/network I/O trên dữ liệu giả.
- Kiểm tra failure modes và rollback, không chạy exploit container escape.
- Xác minh effective SA/volumes/network permissions của Pod đã được admit.

## 13. Kata Containers và microVM: thêm guest kernel/hypervisor boundary

### 13.1. Mô hình

Kata Containers đưa workloads container vào môi trường lightweight virtual machine; một Pod sandbox có thể chạy trong VM boundary tùy runtime configuration. Guest kernel xử lý nhiều syscalls của process, còn hypervisor và các host-side agents/proxies thực hiện liên lạc với node.

```mermaid
flowchart TB
  H["Host node / hypervisor and host kernel"]
  V["Lightweight VM boundary"]
  GK["Guest Linux kernel"]
  P["Pod containers / application processes"]
  HS["Host-side VM agent / runtime integration"]
  H --> V --> GK --> P
  H --> HS
  HS --> V
```

**Điểm thay đổi:** Application code không chia sẻ **cùng kernel instance** trực tiếp như trong container Linux thông thường; nó chạy dưới guest kernel qua hypervisor boundary. Nhưng khả năng escape vẫn có thể tồn tại qua hypervisor, virtio devices, guest-host channels, volume/network integrations hoặc management plane.

### 13.2. MicroVM là gì?

MicroVM thường chỉ VM tối giản, giảm thiết bị/firmware/emulated hardware và tối ưu startup/footprint so với full VM truyền thống. Một số hệ sinh thái dùng Firecracker hoặc hypervisor khác tùy setup. **Kata Containers** là runtime framework có thể hỗ trợ các hypervisor khác nhau; **Firecracker** là một VMM/microVM implementation. Không coi hai tên là một sản phẩm giống nhau hoặc bảo đảm Kata đang dùng Firecracker khi chưa xem cấu hình.

### 13.3. Lợi ích trong một threat model phù hợp

- Tách host kernel khỏi guest kernel cho workload.
- Giảm một số đường tấn công kernel giữa tenants khi workloads chạy trong guest boundaries riêng.
- Tạo fault domain rõ hơn cho crashes/guest issues trong phạm vi hypervisor support.
- Có thể làm sandbox cho arbitrary code hoặc service pods multi-tenant khi configured đúng.
- Cho phép quản lý guest OS/kernel patch/lifecycle riêng tùy platform.

### 13.4. Giới hạn và tradeoffs

| Chủ đề | Câu hỏi bắt buộc |
|---|---|
| VM boundary | Mỗi Pod/job/tenant có VM riêng hay nhiều containers chia VM? |
| Guest kernel | Kernel image được cập nhật/scan/verify provenance thế nào? |
| Host hypervisor | VMM/hypervisor version và CVE patch SLA? |
| Volumes | Shared mount/virtio-fs/9p/block pass-through có semantics và quyền gì? |
| Network | Veth/tap/vsock/network policy egress được enforce ở đâu? |
| Credentials | SA token/cloud metadata có xuất hiện trong guest không? |
| Devices | GPU/FPGA/accelerator passthrough có bảo đảm cách ly nào? |
| Density | Memory overhead của VM và peak concurrent Pod count? |
| Startup | Boot/cold-start SLO có đạt cho short jobs không? |
| Debug | Logging/exec/profiling có phải thêm host privilege? |
| Recovery | VM/job bị compromise có thể destroy/recreate không? |

Guest VM vẫn cần image scan, RBAC, network/storage isolation và runtime monitoring phù hợp; thêm VM chỉ thay ranh giới compute.

### 13.5. Một Pod với hai containers có thể chia VM

VM-per-Pod không đồng nghĩa VM-per-container. App và sidecar trong cùng Pod có thể cùng guest VM, share localhost/volumes hoặc workload identity theo Pod. Nếu hai tenants không tin cậy nhau, không ghép chúng vào một Pod/guest VM chỉ vì “đã có Kata”.

### 13.6. Firecracker, Kata và Kubernetes scheduling

Khi platform dùng một microVM-based runtime:

1. RuntimeClass handler phải trỏ đúng CRI integration.
2. Nodes phải có kernel virtualization support và runtime binaries.
3. Guest kernel/root filesystem phải có provenance và patch process.
4. Network/CSI/secret injection phải tương thích.
5. Scheduler phải tính overhead và allowed node pool.
6. Admission bắt buộc class phù hợp cho untrusted workloads.
7. Có health/drift telemetry để xác nhận VM isolation thực đang hoạt động.

Không chạy lệnh tự cài hypervisor/CRI trên cluster production cho một bài lab.

### 13.7. VM sandbox chưa chắc đủ nếu tenant cần external trust isolation

Hai guest VMs khác nhau trên cùng host vẫn có thể chia:

- Physical CPU/cache/NUMA/memory controllers (side-channel/fault-domain questions).
- Hypervisor và host management.
- Network/underlying storage infrastructure.
- Cloud IAM/control plane.

Nếu contract yêu cầu dedicated physical tenancy hoặc chống co-residence ở mức host, cần node/host placement separation hoặc dedicated hardware/cloud option ngoài microVM.

## 14. Dedicated VM, node pool và cluster: tách co-tenancy và control plane

### 14.1. Ba cấp phân tách thường gặp

| Thiết kế | Tách được gì? | Chưa tự tách |
|---|---|---|
| Per-job disposable VM | Guest kernel/lifecycle cho mỗi job | Physical host/hypervisor/cloud account |
| Dedicated node pool trong cùng cluster | Host kernel và node resources giữa workload classes | Kubernetes API server, cluster-admin, shared registry/KMS |
| Dedicated Kubernetes cluster/account | API/control plane và cloud IAM theo trust domain (nếu cấu hình đúng) | Organization-level IAM/shared services, provider admin, network links |

Một node pool với taints không ngăn tenant nếu họ có quyền sửa Pod tolerations/node selectors; cần admission/RBAC ownership. Một cluster riêng có thể vẫn dùng chung registry credentials và KMS role — phải review cross-cluster trust.

### 14.2. Per-job ephemeral VM đặc biệt hữu ích cho CI

Thiết kế CI an toàn hơn cho arbitrary code:

```text
Untrusted PR:
  -> Scheduler tạo một job identity có TTL.
  -> Provision disposable VM/microVM trong node pool được cách ly.
  -> Pull signed base image và source snapshot không chứa secrets.
  -> Build/test với egress allowlist, no registry push credentials.
  -> Export artifacts qua cổng đã kiểm tra và scan.
  -> Teardown VM/disk/network identity sau job.
  -> Rotate/revoke scoped temporary credentials, audit run metadata.
```

Điểm quan trọng:

- Tránh tái sử dụng workspace/cache giữa tenants không có key isolation.
- Bảo vệ output artifacts khỏi untrusted provenance.
- Không cho PR job đọc signing keys/release tokens.
- Tách trusted release pipeline khỏi untrusted test pipeline.
- Recreate sandbox sau job thay vì cố “lau sạch” một host dài hạn đã chạy arbitrary code.

### 14.3. Dedicated node pool cho privileged agents

Một CSI/CNI/observability DaemonSet có thể cần host privileges nhưng không thể chạy dưới gVisor/Kata do yêu cầu node integration. Khi đó nên tách:

- Privileged system workloads trên node pool chuyên biệt theo product constraints.
- Application tenants trên nodes không host những agents bổ sung không cần thiết.
- Signed agent images, restricted hostPath scopes, node-level LSM và audit.
- Node upgrade lifecycle và patch SLA ngắn.
- Cluster RBAC/admission bảo vệ quyền deploy/modify DaemonSets.

**Giới hạn:** CNI/CSI agents phổ biến thường phải chạy trên hầu hết nodes để cung cấp chức năng, nên không phải lúc nào cũng tách hết khỏi app nodes. Threat model cần xem privilege của những agents bắt buộc co-reside và khả năng dùng platform-managed components.

### 14.4. Một cluster riêng có đáng không?

Hãy đặt câu hỏi:

1. Tenant có thực sự cần tách cluster-admin/IAM khỏi tenant khác không?
2. Có ràng buộc audit/compliance hợp đồng đòi isolation?
3. Network peering/ingress/egress giữa clusters có thể hạn chế không?
4. Shared registry, CI/CD, secrets/KMS, DNS, observability có rủi ro cross-cluster không?
5. Patch/upgrade/backup/disaster recovery cho nhiều clusters có đủ nhân lực/SLO không?
6. Mật độ workload và chi phí có chấp nhận được không?

Cluster separation giảm một số blast radius nhưng tăng operational complexity. Không tạo thêm clusters mà không có quản trị identity, policy-as-code, baseline và drift detection.

### 14.5. Khi cần dedicated hosts/physical tenancy

Một số use cases yêu cầu chống co-residence hoặc host administrator threat model vượt khả năng runtime/VM shared hardware. Có thể cân nhắc:

- Dedicated bare metal hosts.
- Cloud dedicated host/single-tenant hardware options.
- Trusted hardware attestation/secure boot theo requirement.
- Host OS/hypervisor patch/audit và restricted management.

Đừng suy rằng mọi dedicated node pool là **dedicated physical server**; cloud nodes có thể là VMs chạy trên shared provider hardware.

## 15. Confidential containers và TEE: bảo vệ dữ liệu đang xử lý theo mô hình riêng

### 15.1. Confidential computing giải quyết rủi ro nào?

Confidential computing thường sử dụng Trusted Execution Environment (TEE) hoặc confidential VM technology để bảo vệ **memory/data in use** khỏi một số tầng hạ tầng không được tin cậy, tùy hardware/platform features và threat model. Có thể kết hợp remote attestation để một bên xác minh workload/TEE measurements trước khi phát hành keys.

Các công nghệ thường được nhắc đến gồm AMD SEV-SNP, Intel TDX và các TEE/secure enclave models khác; **bảo đảm cụ thể khác nhau**, bao gồm memory isolation, integrity protection, attestation evidence, device/I/O trust và cloud management.

### 15.2. Khác với VM isolation thông thường

VM-based runtime mục tiêu chính có thể là cách ly guest/host execution. Confidential VM thêm bảo vệ memory/attestation cho một số adversaries như host administrator hoặc hypervisor threats theo supported hardware model.

Không nên kết luận:

- “Mã chạy trong TEE thì không thể bị hack”.
- “Hệ thống không bao giờ rò dữ liệu”.
- “Confidential VM chặn mọi side channel”.
- “Remote attestation tự bảo đảm app không có RCE”.
- “Kubernetes cluster-admin không thể làm gián đoạn dịch vụ”.

Guest OS/app vẫn có vulnerabilities; I/O, metadata, side channels và lifecycle có thể nằm ngoài bảo đảm.

### 15.3. Remote attestation và key release

Một luồng khái niệm:

```mermaid
sequenceDiagram
  participant App as Confidential workload
  participant TEE as TEE / Confidential VM
  participant Att as Attestation verifier
  participant KMS as Key release service
  App->>TEE: Khởi chạy guest/workload
  TEE-->>Att: Evidence + platform measurements
  Att->>Att: Verify signature, freshness, policy
  Att-->>KMS: Approved attestation result
  KMS-->>App: Release scoped key over authenticated channel
```

**Giới hạn quan trọng:** Evidence, nonce/freshness, reference measurements, certificate chain, verifier trust, key binding và chống replay phải được thiết kế đúng. Attestation của guest/base image không tự chứng minh mọi secret/access của application được quản lý đúng.

### 15.4. Lựa chọn khi threat model có cloud/host operator

Nếu dữ liệu xử lý yêu cầu confidentiality khỏi một số privileged infrastructure operators, hãy đánh giá:

- Hardware TEE feature support trên instance/node.
- Guest image signing/measurements và trusted bootstrap.
- Remote attestation verifier/KMS trust policy.
- Side-channel/memory rollback/snapshot migration risks.
- Data ingress/egress, shared volumes và log redaction.
- Disaster recovery khi keys chưa được release hoặc TEE không available.
- Update policy: thay guest kernel/image làm measurements thay đổi.

Không tự triển khai TEE từ một Helm value khi chưa có provider integration, key lifecycle và attestation test.

### 15.5. Confidential Containers không thay cluster security

Trong Kubernetes, confidential workloads vẫn chịu:

- Admission/RBAC/ServiceAccount control plane.
- Image/supply-chain integrity.
- NetworkPolicy/CNI và identity federation.
- Storage ACL/encryption ngoài TEE.
- Node placement, maintenance/HA.
- Secrets logging/backup and incident response.

Một Pod trong confidential VM vẫn có thể **tự gửi plaintext ra ngoài** nếu application code đã bị compromise và egress cho phép. Confidential computing giải quyết **một tập attacker assumptions**, không thay secure application design.

## 16. Compatibility, hiệu năng và chi phí: đổi ranh giới thì đổi giả định vận hành

### 16.1. Có những loại overhead nào?

| Tiêu chí | Hardened container thông thường | Sandboxed userspace-kernel | VM/microVM sandbox |
|---|---|---|---|
| Startup | Thường thấp | Có thể thêm runtime initialization | Có thêm VM/guest boot, tùy optimization |
| Memory | App + runtime overhead thấp tương đối | Thêm sandbox processes/buffers | Guest kernel, VMM, VM-related memory |
| Syscalls | Chủ yếu host Linux kernel | Có mediation/userspace implementation | Guest kernel + virtualization transitions |
| Filesystem | Native mount/runtime storage path | Sandbox I/O layer/compatibility impact | Host-guest shared FS/virtual block path |
| Networking | CNI/kernel path | Sandbox network stack integration | VM networking/tap/vsock/virtio integration |
| Devices | Tùy container/runtime privilege | Có thể hạn chế nhiều kernel/device features | Passthrough/virtualization compatibility cần đánh giá |
| Debug/profiling | Tooling/container runtime thông thường | Một số syscall/tooling restrictions | Guest+host observability integration |
| Security boundary | Shared host kernel | Mediated access to host kernel | Guest kernel/hypervisor separation |

Bảng so sánh khái niệm, **không phải benchmark**. Một gVisor configuration cho CPU-bound code có thể gần baseline hơn ứng dụng syscall-heavy, trong khi microVM được tối ưu có startup khác full VM. Cần đo trên target nodes/provider/kernel/driver.

### 16.2. Workload benchmark phải gắn với security goal

Benchmark tối thiểu:

1. **Cold start p50/p95/p99:** Từ Pod create đến readiness.
2. **Steady-state CPU/memory:** Cả app lẫn runtime overhead, scheduler capacity.
3. **Syscall-heavy throughput:** File access/small I/O/process management trên fixture.
4. **Network latency/bandwidth:** DNS, HTTPS, service-to-service, egress proxy.
5. **Storage:** PVC mounts, fsGroup, CSI behavior, large file/small file IOPS.
6. **Resilience:** Node restart, runtime upgrade, guest crash và redeploy.
7. **Compatibility:** Seccomp/LSM, DNS, signals, multi-container Pod, init containers, sidecars.
8. **Observability:** Logs, metrics, traces, crash dumps/redaction.
9. **Security posture:** Pod final spec, RuntimeClass/handler, guest kernel updates, IAM/egress.
10. **Cost:** Node density, VM memory tax, storage/network overhead, operational support.

Không chạy benchmark trong production tenant data hoặc gây tải lớn khi chưa phê duyệt; dùng profile dữ liệu giả và quota.

### 16.3. Các chỉ số dễ đo sai

- Pod `Running` không chứng minh sandbox guest VM thực sự boot với handler mong muốn.
- Kubernetes `runtimeClassName` chỉ nói lựa chọn yêu cầu trong spec, không tự xác minh runtime node.
- `kubectl top pod` có thể không biểu thị đầy đủ host-side VM overhead.
- Một benchmark đơn lẻ ở idle không nói gì về burst concurrency và noisy neighbor.
- Dữ liệu xóa/restore từ PVC có thể làm I/O results khác nhau vì cache.
- `CPU throttling` do limits quá thấp có thể bị nhầm thành runtime syscall overhead.
- Image pull latency và init container startup có thể lấn át VM boot time.

Phải đo bằng **nhiều runs, cùng workload/infra baseline, variance, resource limits và timestamps**.

### 16.4. Chọn fallback theo compatibility

Khi app không chạy dưới sandbox runtime:

1. Xác định syscall/FS/network/device requirement nào fail.
2. Kiểm tra runtime version/support/known limitations.
3. Thử refactor dependency hoặc thay storage/network integration.
4. Nếu phải fallback sang runtime yếu hơn, đánh giá risk owner và compensating controls.
5. Với high-risk arbitrary code, **không tự fallback sang shared-kernel default runtime** chỉ để đạt availability.
6. Có thể chọn per-job VM hoặc dedicated node nếu gVisor/Kata không hỗ trợ tính năng cần thiết.

Fallback phải được định nghĩa trước và enforce ở admission, không để một user tự bỏ `runtimeClassName`.

## 17. Network, storage và identity sau khi tăng compute isolation

### 17.1. “Không cùng kernel” chưa chắc “không thể gọi API”

Compute sandbox có thể cho Pod đầy đủ TCP/IP connectivity. Một compromised app trong VM guest vẫn có thể gửi request tới:

- Kubernetes API nếu reachability và credential/RBAC cho phép.
- Cloud metadata/instance APIs nếu egress không bị chặn.
- Internal databases/cache nếu network segmentation yếu.
- Webhook endpoints, artifact stores, secret brokers và control-plane proxies.

Nên xây **egress matrix theo workload**, không chỉ đặt default-deny mà quên DNS/registry/KMS requirements.

### 17.2. Network policy và cloud metadata

Ví dụ policy mục tiêu cho untrusted code:

```text
Allow:
  DNS resolver được cấp phép
  artifact upload endpoint qua HTTPS
  dependency mirrors đã kiểm soát nếu job cần

Deny:
  Kubernetes API (job không cần)
  cloud instance metadata (job không dùng cloud IAM)
  internal admin databases
  other tenants' service endpoints
  node-local control services
```

Hãy xác minh egress thực qua CNI/network firewall/proxy trong **sandbox**, nhất là hostNetwork/nodes/external address cases. Không coi NetworkPolicy là policy host-level/hypervisor-wide cho mọi traffic path.

### 17.3. Token/credential blast radius

| Credential | Rủi ro khi arbitrary code đọc được | Thiết kế tốt hơn |
|---|---|---|
| Kubernetes SA bearer token | Gọi API theo RBAC, có thể tạo/đọc resources | Không mount nếu không dùng; RBAC hẹp, audience/TTL |
| Cloud workload identity token | Đổi sang cloud credentials theo trust policy | Scoped IAM, federation conditions, no unnecessary injection |
| Registry push token | Đẩy image độc hại hoặc ghi đè tag | Chỉ release pipeline dùng, scoped short-lived token |
| CI signing key | Ký artifact không đáng tin | Không cấp untrusted PR jobs; signing service/HSM |
| Database password | Đọc/sửa customer data | Per-job read-only/rate-limited credential hoặc không cấp |
| API secret in env | Rò qua logs/error dump/process | Secret broker + policy + redaction/rotation |

Không khẳng định một token có TTL ngắn vô hại: attacker có thể dùng ngay khi nó còn hợp lệ. Muốn thu hẹp blast radius phải giảm scope và khả năng tiếp cận.

### 17.4. Shared data/volumes trong sandbox

Với container VM-based, dữ liệu có thể được cung cấp qua virtio-fs, block device, CSI volume, object-store gateway hoặc các mount paths khác. Hãy xác minh:

- Bên nào enforce file ACL/mount readOnly?
- Có chung host-path/share giữa tenants không?
- Có hỗ trợ fsGroup/group mapping và snapshot permissions không?
- Driver có mount privileged host daemon/helper không?
- Có data leak qua cache, logs, crash dumps hoặc tempfile không?
- Teardown job có xóa/detach storage và revoke access không?

Một sandbox VM mount RWX `/shared` mở rộng có thể làm tenant A sửa dữ liệu tenant B **mà không cần vượt hypervisor**.

### 17.5. Một Pod có sidecar đặc quyền

Nâng main container sang sandbox runtime nhưng injector thêm sidecar gắn cloud identity volume hoặc host interface có thể làm ranh giới yếu:

- Pod-level RuntimeClass có áp cho cả containers như mong đợi không?
- Sidecar có share network/volumes trong guest không?
- Sidecar có quyền container/guest/host gì?
- Injection có thay securityContext, mounts hoặc ServiceAccount settings?
- Validation kiểm tra final admitted Pod đã mutate chưa?

Đừng chỉ kiểm tra YAML source của main container.

### 17.6. Key release khi dùng confidential workload

Nếu KMS chỉ cấp khóa sau attestation, cần thêm:

- Authenticated channel và binding attestation tới key session.
- Fresh nonce/chống replay.
- Trust anchor policy cho hardware/TEE/measurements.
- Update flow khi guest image/kernel đổi measurements.
- Revocation/incident response cho verifier/KMS compromise.
- Data key scope và audit theo tenant.

Không ghi unencrypted keys vào image, Pod annotations hoặc CI logs để “chữa lỗi attestation”.

## 18. Supply-chain security và vulnerability response cho sandbox runtime

### 18.1. Tăng isolation cũng tăng tập thành phần phải vá

Với shared-kernel Pod, patch inventory đã gồm:

- Application dependencies/image packages.
- Host OS/kernel và container runtime/CRI.
- CNI/CSI, kubelet, API server.

Với sandbox:

- Userspace kernel/sandbox runtime components.
- VMM/hypervisor và host-side agents/proxies.
- Guest kernel/rootfs image khi VM-based.
- Runtime handler config, guest image digest/cert trust.
- Confidential TEE firmware/attestation agents/verifier khi dùng.

**Một runtime sandbox lỗi thời có thể tạo thêm attack surface**, dù ý định ban đầu là nâng cấp isolation.

### 18.2. Provenance cho guest kernel và base image

Đối với Kata/microVM:

1. Có inventory guest kernel image digest/build ID.
2. Kiểm tra nguồn tải và chữ ký/attestation khi được hỗ trợ.
3. Có owner/vulnerability advisory review và patch SLA.
4. Có regression tests cho guest boot, PVC/network, resource overhead.
5. Có staged rollout/canary và rollback.
6. Có incident plan khi hypervisor/runtime CVE ảnh hưởng.

Không chỉ scan **application OCI image** rồi bỏ qua guest kernel/rootfs và host-side VM components.

### 18.3. Image signatures không bảo đảm runtime isolation

Signed image chứng minh một số thuộc tính về nguồn/identity/integrity khi verification triển khai đúng; nó không chứng minh:

- Không có 0-day.
- RuntimeClass mapping đến VM.
- Không có ServiceAccount token.
- Code không gửi dữ liệu qua allowed network.
- Guest kernel/host kernel sạch CVE.

Ngược lại, sandbox runtime không chứng minh image đã qua SCA/SBOM. Supply chain và isolation là các controls bổ sung.

### 18.4. Chuỗi kiểm soát đề xuất

```mermaid
flowchart TD
  A["Source & dependencies"]
  B["CI test, SCA/SBOM, policy scanning"]
  C["Signed digest / provenance"]
  D["Registry promotion/retention"]
  E["Helm/Kustomize render Pod template"]
  F["Admission: image, PSA, RuntimeClass, SA, volumes"]
  G["Sandboxed runtime / VM + network/storage controls"]
  H["Runtime detection, patching, drift monitoring"]
  A --> B --> C --> D --> E --> F --> G --> H
```

CI bảo vệ đường hợp lệ qua GitOps; API admission bảo vệ cả direct API writes theo quyền/constraints; runtime/VM bảo vệ behavior sau khi Pod chạy. Nếu actor có cluster-admin/cloud IAM root, cần quản trị trust domain tách biệt để bảo vệ controls khỏi bị tắt.

### 18.5. Khi có CVE nghiêm trọng ở runtime sandbox

Hành động:

- Xác định sandbox runtime/guest kernel/VMM versions đang dùng.
- Xác định Pods/tenants/nodes bị ảnh hưởng qua inventory, không qua thử exploit.
- Ưu tiên patch platform runtime/host/guest images.
- Nếu patch chưa có, giảm code exposure/di chuyển workloads đặc biệt rủi ro sang fault domain khác được xác minh.
- Không fallback im lặng sang runc/shared kernel; mọi fallback cần risk approval.
- Monitor indicators of compromise và hậu quả identity/data plane.
- Retest RuntimeClass handler mapping và security properties sau upgrade.

Không dùng một lệnh `kubectl rollout restart` toàn cluster như thay thế cho incident assessment/upgrade plan.

## 19. Kiểm chứng một quyết định isolation từ source tới runtime

### 19.1. Ba mức bằng chứng

| Mức | Có thể chứng minh | Không chứng minh |
|---|---|---|
| `PASS_CONFIG` | Manifest/values/policy yêu cầu RuntimeClass, SA, PSA, network, volumes đúng | Node thật đã chạy handler/VM |
| `PASS_ADMISSION` | API server cho phép/chặn đúng Pods theo policy, final Pod spec đúng | Container runtime đã boot sandbox an toàn |
| `PASS_OPERATIONAL` | Runtime/guest evidence, app smoke tests, performance, isolation configuration và monitoring đạt | Không bao giờ có vulnerability mới |

Nếu yêu cầu hợp đồng là “tenants không chia sẻ host kernel”, `PASS_CONFIG` với `runtimeClassName: kata` **chưa đủ**. Cần chứng cứ từ platform runtime deployment/host/guest verification và placement policy.

### 19.2. Inventory từ client/GitOps

Với mỗi workload:

```text
Workload/namespace/owner:
  ...
Data classification/tenant:
  ...
Source commit + image digest:
  ...
Pod template runtimeClassName:
  ...
ServiceAccount / RBAC:
  ...
Volume/PVC mounts and readOnly flags:
  ...
Network egress allowlist:
  ...
Admission policy/exception IDs:
  ...
Target node pool and runtime handler:
  ...
Guest/kernel/VMM versions (if applicable):
  ...
Test evidence and risk owner:
  ...
```

Không lưu bearer tokens, kubeconfigs hoặc raw customer data trong record.

### 19.3. Các field nên kiểm tra trên admitted Pod

```bash
# LỆNH CHỈ ĐỌC — chạy bởi người học khi được cấp quyền ở namespace lab.
kubectl get pod POD_NAME -n isolation-lab \
  -o jsonpath='{.metadata.name}{"\t"}{.spec.runtimeClassName}{"\t"}{.spec.nodeName}{"\n"}'

kubectl get pod POD_NAME -n isolation-lab \
  -o jsonpath='{.spec.serviceAccountName}{"\t"}{.spec.automountServiceAccountToken}{"\n"}'

kubectl get pod POD_NAME -n isolation-lab \
  -o jsonpath='{range .spec.containers[*]}{.name}{"\t"}{.securityContext.privileged}{"\t"}{.securityContext.allowPrivilegeEscalation}{"\n"}{end}'
```

**Giới hạn:** JSONPath trống nghĩa field có thể không khai báo, không phải false. `spec.runtimeClassName` là **requested value**, chưa xác nhận handler hoạt động. Node name, group/labels có thể là metadata nội bộ; không đưa nguyên output vào public tickets.

### 19.4. Xem RuntimeClass/CSIDriver theo quyền được cấp

```bash
# Chỉ metadata names; cluster-scoped read permission không mặc nhiên có.
kubectl get runtimeclass -o name

# Chỉ được thực hiện khi platform owner cho phép xem class cụ thể.
kubectl get runtimeclass RUNTIME_CLASS_NAME \
  -o jsonpath='{.metadata.name}{"\t"}{.handler}{"\t"}{.overhead.podFixed.memory}{"\n"}'
```

Không sửa/delete RuntimeClass hoặc CRI config đang hoạt động; một class name có thể được dùng bởi nhiều tenants và thay handler có thể ảnh hưởng toàn cluster.

### 19.5. Bằng chứng từ runtime không chỉ là Pod metadata

Cần platform owner cung cấp:

- CRI handler mapping ở **node đã chạy Pod**, phiên bản runtime.
- Runtime-specific indication of sandbox VM/userspace-kernel actually started.
- Guest kernel/VMM image/version/provenance, nếu VM-based.
- Node label/taint enforcement và admission class restrictions.
- Measured sandbox startup/compatibility metrics.
- Guest network/storage integration và access tests.
- Approved exceptions, security alerts and patch SLAs.

Người học không được chạy privileged debug Pod/đọc runtime socket để “xác minh” VM boundary trên production. Use sanitized platform evidence hoặc sandbox riêng.

### 19.6. Những false positives cần tránh

- Có `runtimeClassName: sandboxed-lab` trong source mà chart không render field.
- API chấp nhận runtimeClassName nhưng scheduling thất bại vì node thiếu handler.
- Pod chạy trên node có label `sandbox-capable` nhưng handler thực vẫn là default runtime.
- Một VM per Pod được tạo nhưng token/volume/network cho phép tenant đọc dữ liệu không thuộc quyền.
- Image được ký nhưng guest kernel/VM runtime chưa được vá.
- Node pool có taints nhưng user có quyền tự thêm tolerations/labels.
- Confidential VM được bật nhưng attestation/key release không enforce đúng identity.
- CNI NetworkPolicy tồn tại nhưng không được CNI enforce.

### 19.7. Expected negative tests

Trong một sandbox được cấp phép:

1. Workload phân loại untrusted không đặt RuntimeClass → admission phải deny nếu policy bắt buộc.
2. Workload chọn class default thay class approved → deny.
3. Trusted workload hợp lệ dùng approved class → allow.
4. Actor thiếu RBAC sửa RuntimeClass → authorization deny.
5. User tự thêm exception label không có approval → vẫn deny.
6. Token không cần thiết có automount false nhưng manual projection thêm token → policy review.
7. Pod runtime handler không có trên node → scheduling/runtime failure được alert, không fallback im lặng.
8. Guest VM tạo thành công nhưng egress vượt allowlist → network test fail.
9. Shared RWX ACL cho phép đọc dữ liệu giả của tenant khác → data isolation test fail.
10. Guest/host runtime version outdated → vulnerability gate/patch plan fail.

**Không dùng exploit** để chứng minh security: negative tests về chính sách, network/volume giả, quyền, handler mapping và compatibility đủ để kiểm tra giả định quan trọng.

## 20. Lab A — Threat-model workshop không cần cluster

### 20.1. Mục tiêu

Lab A hoàn toàn **offline**: không có container, Kubernetes, VM, cloud account hay file dữ liệu thật. Người học lập một threat model, xác định điểm không đủ của default isolation và chọn controls theo từng risk path.

### 20.2. Bốn workload giả định

| Workload | Ai kiểm soát code? | Dữ liệu/khả năng tác động | Môi trường |
|---|---|---|---|
| A — Internal HTTP API | Team nội bộ; image signed | Customer metadata, DB read-only | Shared app node pool |
| B — Public PR runner | Anonymous contributor | Build artifacts, không cần secrets | Shared CI host chạy nhiều tenants |
| C — Notebook SaaS | Paying customers gửi Python tùy ý | Per-tenant datasets, cloud storage | Node pool có GPU |
| D — Payment signing service | Team nội bộ + approval | Signing keys, compliance | Shared cluster/control plane |

### 20.3. Người học phải trả lời

1. Asset nào cần bảo vệ? Tách confidentiality, integrity, availability.
2. Attacker bắt đầu ở đâu? HTTP input, arbitrary native code, cloud IAM hay node admin?
3. Attacker có thể đọc token/volume/network nào **mà không cần escape**?
4. Nếu kernel isolation bị vượt, những Pods/tenants nào trên node bị ảnh hưởng?
5. Hardening nào cần làm dù không thay runtime?
6. Userns/rootless có giảm attack path nào? Có kernel riêng không?
7. gVisor có tương thích workload/device/syscall không?
8. Kata/microVM/VM per job có giải quyết requirement độc lập kernel không?
9. Dedicated node/cluster có cần để tách host/control-plane co-tenancy không?
10. Confidential computing có thực sự nằm trong threat model (host operator) không?
11. Negative tests/attestation nào chứng minh điều kiện đã đạt?
12. Ai chấp nhận residual risk, khi nào phải review lại?

### 20.4. Gợi ý hướng giải

**A:** Hardened container + scoped ServiceAccount/NetworkPolicy/PVC, image scanning và runtime monitoring thường là điểm xuất phát có lý. Nếu high-impact data/node co-tenancy khác yêu cầu, tăng isolation theo review.

**B:** Arbitrary hostile code; đánh giá per-job ephemeral VM/microVM hoặc sandbox runtime mạnh với isolation của caches/secrets/egress. Không để untrusted PR job nhận signing/release credentials.

**C:** Sandbox/VM per tenant/job; đánh giá GPU/device driver isolation, data storage partition, egress và API tokens. Userns riêng không giải quyết mọi GPU/kernel risk.

**D:** Dedicated trust domain/cluster hoặc host theo risk, HSM/KMS, signing process isolation; confidentiality against operator có thể thêm TEE/attestation. Chỉ microVM mà vẫn lộ signing key cho main process bị RCE thì chưa đủ.

Các hướng trên là **khởi điểm**, không thay đánh giá môi trường target.

### 20.5. Bảng nộp mẫu

```text
Workload:
  ...
Attacker:
  ...
Initial access:
  ...
Host-kernel risk:
  ...
Credential/data-plane risk:
  ...
Selected runtime:
  ...
Required independent boundary:
  ...
Residual risk:
  ...
Verification and negative tests:
  ...
Risk owner/review trigger:
  ...
```

Đánh giá dựa trên **mối liên hệ threat path → control → evidence**, không dựa vào việc chọn công nghệ “cao cấp” nhất.

## 21. Lab B — Static review của Kubernetes Pod/RuntimeClass

### 21.1. Mục tiêu và giới hạn

Lab B chỉ đọc YAML **giả định**, không cần kết nối cluster. Không apply `RuntimeClass` cluster-scoped và không tự chỉnh CRI/containerd config. Học viên tìm sai lệch cấu hình và đề xuất bản sửa.

### 21.2. Manifest có nguy cơ (chỉ là anti-pattern)

```yaml
# KHÔNG TRIỂN KHAI. Manifest cố ý rủi ro và thiếu nhiều nguồn lực.
apiVersion: v1
kind: Pod
metadata:
  name: untrusted-job-unsafe
  namespace: isolation-lab
  labels:
    job-type: untrusted-code
spec:
  # runtimeClassName missing: có thể chạy default shared-kernel runtime.
  hostNetwork: true
  hostPID: true
  automountServiceAccountToken: true
  containers:
    - name: runner
      image: registry.example.invalid/untrusted/code:latest
      securityContext:
        privileged: true
      volumeMounts:
        - name: host-data
          mountPath: /host
  volumes:
    - name: host-data
      hostPath:
        path: /
        type: Directory
```

Đây không phải cách thực hiện lab; không có command thực thi hoặc hướng khai thác. Hãy xác định ít nhất **tám điểm rủi ro**:

- Pod dùng host network.
- Pod dùng host PID namespace.
- Privileged container.
- Host root bind mount.
- Auto-mount SA token cho job không dùng API.
- Image mutable tag không pin digest/provenance.
- Không khai báo RuntimeClass approved.
- Không giới hạn capability/privilege escalation.
- Không runAsNonRoot hoặc security profiles.
- Không resource budgets.
- Không egress restrictions hoặc tenant-specific PVC.

### 21.3. Mẫu đã giảm quyền để thảo luận

```yaml
# MẪU TÀI LIỆU; runtime class/SA/ConfigMap/digest chưa tồn tại.
apiVersion: batch/v1
kind: Job
metadata:
  name: untrusted-job-reviewed
  namespace: isolation-lab
spec:
  backoffLimit: 0
  ttlSecondsAfterFinished: 600
  template:
    metadata:
      labels:
        job-class: sandboxed-untrusted
    spec:
      runtimeClassName: sandboxed-lab
      serviceAccountName: no-api-access
      automountServiceAccountToken: false
      restartPolicy: Never
      securityContext:
        runAsNonRoot: true
        runAsUser: 65532
        runAsGroup: 65532
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: runner
          image: registry.example.invalid/team/runner@sha256:REPLACE_WITH_APPROVED_DIGEST
          securityContext:
            privileged: false
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 512Mi
          volumeMounts:
            - name: input
              mountPath: /input
              readOnly: true
            - name: scratch
              mountPath: /tmp
      volumes:
        - name: input
          configMap:
            name: fake-input
        - name: scratch
          emptyDir:
            sizeLimit: 128Mi
```

Đây là **giảm quyền ở manifest**, không tự chứng minh sandbox isolation. Để deploy thật, phải có:

1. Approved digest/image compatible với UID/RO rootfs.
2. RuntimeClass handler được cấu hình, guest/kernel/VMM patched và node pool đúng.
3. SA/ConfigMap/namespace tồn tại và đúng data boundary.
4. NetworkPolicy/egress/metadata endpoint restrictions do CNI/platform enforce.
5. Storage isolation và ephemeral identity/teardown.
6. Admission policy bắt buộc class cho untrusted workloads.
7. Runtime smoke/negative tests trên target infra.

### 21.4. Bảng so sánh hai manifest

| Kiểm soát | Manifest cố ý sai | Manifest giảm quyền | Kiểm chứng còn thiếu |
|---|---|---|---|
| Host namespace | `hostNetwork/hostPID: true` | Không yêu cầu host namespaces | Admitted Pod fields/PSA |
| Container privilege | `privileged: true` | `privileged: false`, caps drop | Runtime actual privileges |
| Host files | Host `/` được mount | ConfigMap input + scratch | PVC/network/host paths final |
| Identity | Auto-mount API token | `automountServiceAccountToken: false` | Manual injected tokens/SA RBAC |
| Image | Mutable `latest` | Digest placeholder to replace | Signature/scan/provenance |
| Runtime | Default | `runtimeClassName: sandboxed-lab` | CRI handler/guest evidence |
| Resources | Không limits | Requests/limits | PIDs/IO and runtime overhead |
| Lifecycle | Pod dài hạn | Job TTL after finished | Runner/VM cleanup, snapshots |
| Tenant data | Host root mount | Scoped input/read-only | Storage ACL/isolation |

### 21.5. Các câu hỏi phải trả lời

1. Nếu `runtimeClassName` không có, Pod sẽ dùng runtime mặc định nào? Có được phép không?
2. Nếu SA `no-api-access` không tồn tại, Pod sẽ được admit hay fail? Cần kiểm tra ở bước nào?
3. Nếu image không chạy với UID 65532, có được bỏ `runAsNonRoot` không?
4. Nếu cần build container image, có phải mount Docker socket không? Có thể dùng isolated builder không?
5. Nếu sandbox runtime không support FUSE hoặc GPU, fallback nào phù hợp?
6. Nếu TTL Job xóa object nhưng volumes hoặc cloud credentials vẫn còn, cần cleanup gì?
7. Nếu Pod được admit nhưng node runtime handler thiếu, lỗi thuộc tầng nào?
8. Nếu attacker có RoleBinding sửa Namespace labels, họ có thể né policy scope không?
9. Nếu cloud metadata egress chưa chặn, microVM có giảm rủi ro IAM không?
10. Bằng chứng nào chứng minh job đã dùng sandbox thực chứ không chỉ Pod field?

### 21.6. Kết luận lab

Một code review tốt cần phát hiện **configuration flaws** và **assurance gaps**. Chuyển từ `privileged` sang `false` là hữu ích nhưng chưa đủ nếu tenant vẫn có secrets/RBAC/shared volumes quá rộng hoặc class không thực thi.

## 22. Lab C — Mô phỏng threat-based isolation bằng Python (offline)

### 22.1. Phạm vi

Script minh họa cách biến **threat assumptions** thành các điều kiện review. Chỉ dùng Python standard library trên các dictionaries cố định trong bộ nhớ, **không** đọc ghi file, gọi API, tạo container, probe kernel hoặc network. Worker viết bài **không thực thi** chương trình; người học có thể chạy trong môi trường lab riêng nếu muốn.

**Không** dùng model này làm risk scoring engine production: real risk review cần inventory, architecture, vendor/driver evidence và người chấp nhận rủi ro.

### 22.2. Logic cố ý đơn giản

1. Nếu workload có **credential/data exposure đã xác định**: phải sửa hoặc hạn chế trước, không dùng việc chọn VM để đánh dấu PASS.
2. Nếu cần bảo vệ khỏi host/hypervisor operator: xem confidential computing, attestation và key lifecycle.
3. Nếu requirement là kernel boundary độc lập: xem VM/microVM và bằng chứng guest kernel.
4. Nếu chạy untrusted code nhiều tenants nhưng chưa có requirement độc lập kernel: xem sandbox runtime/VM theo đánh giá.
5. Nếu không có tín hiệu nâng cấp: hardened container có thể là baseline.
6. Trong mọi trường hợp, final approval yêu cầu **verification evidence**.

### 22.3. Script

```python
#!/usr/bin/env python3
"""Offline architecture-review fixture, not a real security policy engine."""

WORKLOADS = [
    {
        "name": "internal-api",
        "untrusted_native_code": False,
        "cross_tenant": False,
        "requires_independent_kernel": False,
        "host_operator_in_threat_model": False,
        "broad_credential_or_shared_data": False,
    },
    {
        "name": "public-pr-runner",
        "untrusted_native_code": True,
        "cross_tenant": True,
        "requires_independent_kernel": True,
        "host_operator_in_threat_model": False,
        "broad_credential_or_shared_data": False,
    },
    {
        "name": "notebook-review",
        "untrusted_native_code": True,
        "cross_tenant": True,
        "requires_independent_kernel": False,
        "host_operator_in_threat_model": False,
        "broad_credential_or_shared_data": False,
    },
    {
        "name": "confidential-key-service",
        "untrusted_native_code": False,
        "cross_tenant": False,
        "requires_independent_kernel": True,
        "host_operator_in_threat_model": True,
        "broad_credential_or_shared_data": False,
    },
    {
        "name": "overprivileged-workload",
        "untrusted_native_code": False,
        "cross_tenant": False,
        "requires_independent_kernel": False,
        "host_operator_in_threat_model": False,
        "broad_credential_or_shared_data": True,
    },
]


def suggest(workload):
    # A VM never substitutes for fixing excessive API/data permissions.
    if workload["broad_credential_or_shared_data"]:
        return "FIX_DATA_AND_IDENTITY_BOUNDARY_FIRST"

    if workload["host_operator_in_threat_model"]:
        return "CONFIDENTIAL_COMPUTING_ATTESTATION_REVIEW"

    if workload["requires_independent_kernel"]:
        return "VM_OR_MICROVM_BOUNDARY_REVIEW"

    if workload["untrusted_native_code"] and workload["cross_tenant"]:
        return "SANDBOX_OR_VM_REVIEW"

    return "HARDENED_CONTAINER_BASELINE"


EXPECTED = {
    "internal-api": "HARDENED_CONTAINER_BASELINE",
    "public-pr-runner": "VM_OR_MICROVM_BOUNDARY_REVIEW",
    "notebook-review": "SANDBOX_OR_VM_REVIEW",
    "confidential-key-service": "CONFIDENTIAL_COMPUTING_ATTESTATION_REVIEW",
    "overprivileged-workload": "FIX_DATA_AND_IDENTITY_BOUNDARY_FIRST",
}

for item in WORKLOADS:
    decision = suggest(item)
    print(item["name"], "=>", decision)
    assert decision == EXPECTED[item["name"]]

assert len(WORKLOADS) == 5
print("LAB PASS")
```

### 22.4. Expected output

```text
internal-api => HARDENED_CONTAINER_BASELINE
public-pr-runner => VM_OR_MICROVM_BOUNDARY_REVIEW
notebook-review => SANDBOX_OR_VM_REVIEW
confidential-key-service => CONFIDENTIAL_COMPUTING_ATTESTATION_REVIEW
overprivileged-workload => FIX_DATA_AND_IDENTITY_BOUNDARY_FIRST
LAB PASS
```

### 22.5. Phải giải thích giới hạn model

- `VM_OR_MICROVM_BOUNDARY_REVIEW` không có nghĩa mọi VM sản phẩm đều đạt requirement.
- `SANDBOX_OR_VM_REVIEW` không có nghĩa gVisor luôn tốt hơn runc cho mọi workload.
- `CONFIDENTIAL_COMPUTING_ATTESTATION_REVIEW` không chứng minh hardware/keys/attestation có sẵn.
- `HARDENED_CONTAINER_BASELINE` không phải “không có nguy cơ escape”.
- `FIX_DATA_AND_IDENTITY_BOUNDARY_FIRST` không có nghĩa không cần isolation nâng cao sau khi sửa quyền.

### 22.6. Negative tests

1. Đổi internal-api thành chạy untrusted code trên shared-tenant host → hướng xử lý phải thay.
2. Đổi notebook-review thành yêu cầu independent kernel → review VM/microVM.
3. Đặt broad credentials=true cho public-pr-runner → phải ưu tiên sửa permissions; VM vẫn có thể cần.
4. Thêm host-operator threat cho internal-api → cần confidential computing review.
5. Thêm field `has_gpu` rồi giải thích vì sao code chưa đủ đánh giá device isolation.
6. Thêm field `regulatory_dedicated_host` và đề xuất một nhánh review node/physical placement.
7. Liệt kê ba trường hợp script khuyến nghị sai vì input giả định hoặc thiếu dữ liệu.

Học viên không được xóa assertions để tạo `LAB PASS`.

## 23. Lab D — Chỉ đọc Kubernetes metadata và dry-run trong sandbox

### 23.1. Điều kiện

Lab D **tùy chọn**, chỉ thực hiện khi có namespace `isolation-lab`, cluster sandbox và RBAC do platform owner cấp. Không sử dụng kubeconfig cluster-admin, không chạy privileged Pod, không sửa RuntimeClass/CRI handler, không cài Kata/gVisor/Firecracker, không thử kernel exploits. Nếu thiếu quyền, làm Lab A–C mà không cần thao tác cluster.

### 23.2. Xác minh quyền của principal

```bash
# Chạy khi được cấp quyền xem namespace lab.
kubectl auth can-i get pods -n isolation-lab
kubectl auth can-i create pods -n isolation-lab
kubectl auth can-i get runtimeclasses
```

`kubectl auth can-i` là hỏi authorizer cho identity hiện tại; **không** chứng minh Pod đã dùng runtime nào. Nếu chưa có permission, không tự dùng `--as=system:admin` hay token người khác để “thử”.

### 23.3. Xem các RuntimeClass được public trong sandbox

```bash
# Chỉ liệt kê tên, nếu có quyền cluster-scoped read.
kubectl get runtimeclass -o name

# Chỉ đọc tên và handler của class đã được operator chỉ định.
kubectl get runtimeclass RUNTIME_CLASS_NAME \
  -o jsonpath='{.metadata.name}{"\t"}{.handler}{"\n"}'
```

Nếu tool báo Forbidden hoặc resource không tồn tại, ghi lại đúng lỗi. **Không tự tạo RuntimeClass** để sửa lab; class cluster-scoped ảnh hưởng những Pods khác.

### 23.4. Đọc Pod lab đã có

```bash
kubectl get pod POD_NAME -n isolation-lab \
  -o jsonpath='{.metadata.name}{" | "}{.spec.runtimeClassName}{" | "}{.spec.nodeName}{"\n"}'

kubectl get pod POD_NAME -n isolation-lab \
  -o jsonpath='{.spec.automountServiceAccountToken}{"\n"}'

kubectl get pod POD_NAME -n isolation-lab \
  -o jsonpath='{range .spec.volumes[*]}{.name}{" "}{end}{"\n"}'
```

**Điều kiện:** Đây là Pod lab được owner cấp quyền. Lệnh chỉ đọc metadata, không dump token/Secret contents hoặc container environment. Empty field có thể là “không khai báo”, không tự coi default là secure.

### 23.5. Dry-run kiểm tra API policy, không chạy container

Với một manifest non-secret đã được owner duyệt, có image digest hợp lệ hoặc fixture không deploy:

```bash
# Client dry-run: không gọi server-side admission.
kubectl create --dry-run=client -f pod-isolation.lab.yaml

# Chỉ khi được phép dùng API server dry-run tại namespace sandbox.
# API server admission có thể chạy nhưng Pod KHÔNG persist.
kubectl create --dry-run=server -f pod-isolation.lab.yaml -o yaml
```

Không coi server dry-run PASS là:

- VM đã boot hoặc runtime handler tồn tại trên node.
- NetworkPolicy đã enforce.
- Image có chữ ký/không có CVE.
- Node co-tenancy đã đạt.
- Guest/hypervisor an toàn.
- App chạy được với syscalls/storage API đang dùng.

Nếu server dry-run bị từ chối vì webhook không hỗ trợ dry-run, RBAC hoặc policy, ghi nguyên nhân an toàn (không in credentials) và yêu cầu platform owner review.

### 23.6. So sánh source vs admitted Pod

| Bằng chứng | Nguồn | Kết luận giới hạn |
|---|---|---|
| Helm/Kustomize rendered `runtimeClassName` | CI source | Ý định dùng class |
| API accepted Pod spec | Server dry-run/Pod stored spec | Admission/cấu hình field được chấp nhận |
| RuntimeClass handler | RuntimeClass resource | Handler name được đăng ký |
| Node CRI config/telemetry | Platform owner | Handler thực tồn tại và được chọn |
| Guest VM/kernel evidence | Runtime-specific metrics | Pod/job có VM boundary như thiết kế |
| Egress/ACL tests | Sandbox network/storage | Data/control-plane isolation thực |
| Runtime health/latency | Logs/metrics | Compatibility/performance và recovery |

### 23.7. Khi nào dừng lab?

- Có yêu cầu đọc Kubernetes Secret/token, private key hoặc registry credentials.
- Người học được đề nghị gắn `hostPath: /` hoặc Docker socket vào Pod để xem node.
- Platform thiếu permission hoặc sandbox feature support.
- Test có thể làm gián đoạn runtime handler/service của các tenants khác.
- Cần tạo/sửa cluster-scoped RuntimeClass/Admission policy ngoài scope cho phép.

Khi đó, ghi `BLOCKED_BY_SCOPE` và dùng chứng cứ được owner cung cấp. Không bypass controls để đạt điểm lab.

## 24. Lab E — Tabletop kiến trúc và sự cố runtime nâng cao

### 24.1. Kịch bản

Nền tảng SaaS cho khách hàng chạy Python notebook:

```text
Tenants: A và B, code không tin cậy nhau
Current runtime: Linux shared-kernel containers
Existing controls: non-root, seccomp RuntimeDefault, resource quotas
Network: outbound internet mở, metadata server reachable
Storage: shared RWX cache giữa A/B
Identity: mỗi job có một SA với RBAC khá rộng
Incident: tenant A job cố truy cập tenant B's data (chưa rõ thành công)
Business request: "chuyển tất cả notebook sang Kata ngay"
```

### 24.2. Mười câu hỏi

1. Việc đổi RuntimeClass có chữa shared PVC/cache ACL không?
2. Userns/rootless giải quyết những rủi ro nào? Những gì vẫn còn?
3. Yêu cầu kernel independent có là hard requirement không?
4. Kata/gVisor support workloads GPU/notebook/syscalls hiện tại ra sao?
5. Ai có quyền thay RuntimeClass/Namespace labels và tạo Pod trực tiếp?
6. Nếu job có metadata/cloud IAM token, guest VM có ngăn exfiltration không?
7. NetworkPolicy có CNI enforcement không? Metadata server restriction ở đâu?
8. Có cần node/cluster riêng theo contract của customers không?
9. Dữ liệu tenant B có bị đọc/đổi chưa, cần audit gì?
10. Rollout, canary, migration, cache isolation, guest patch và rollback thế nào?

### 24.3. Kế hoạch xử lý trước khi chuyển runtime

**Phase 0 — Contain/audit:** Khoanh vùng cache/volume access theo owner, bảo toàn metadata/audit, kiểm tra API/cloud IAM use, không xóa evidence hoặc chạy exploit.

**Phase 1 — Fix data-plane risks:** Tách cache/PVC theo tenant, giảm RBAC, không auto-mount token không cần, chặn metadata egress.

**Phase 2 — Define independent-boundary requirement:** Chọn sandbox userspace-kernel, VM/microVM hoặc dedicated pool theo threat model và workload compatibility.

**Phase 3 — Pilot:** Deploy một nhóm workload có dữ liệu giả trên node/runtime đã chuẩn bị; đo guest evidence, p95 latency, syscalls, GPU/FS, network deny tests, job lifecycle.

**Phase 4 — Admission enforce:** Chặn tenants tự chọn default runtime/privileged mode, kiểm tra Pod templates, ensure no silent fallback.

**Phase 5 — Rollout/monitor:** Canary, staged tenant migration, alerts, spare capacity, guest updates, rollback có security approval.

### 24.4. Các điều kiện BLOCK

- RuntimeClass chỉ có tên, không có mapping handler/node/guest evidence.
- Tenant A/B vẫn share writable data không được phân quyền đúng.
- PR/notebook code được cấp registry push/signing secrets hoặc cluster-admin.
- Egress tới metadata/control plane mở không có use case.
- Có fallback âm thầm sang shared-kernel runtime với arbitrary code.
- Chưa có guest/VMM/kernel patch owner và monitoring.
- Chưa test app/FS/GPU compatibility hoặc rollback.
- Bên đề xuất hiểu nhầm “đã có microVM nên không cần IAM/ACL”.

### 24.5. Mẫu báo cáo kết quả tabletop

```yaml
# DOCUMENTATION RECORD, không phải tài nguyên deploy.
review_id: ADV-ISO-LAB-001
workload: multi-tenant-notebook
threat_actor: arbitrary-customer-code
assets:
  - tenant-datasets
  - cloud-service-credentials
  - peer-node-workloads
current_boundary: shared-host-kernel
mandatory_fix_before_cutover:
  - separate-tenant-storage
  - reduce-service-account-rbac
  - block-unused-cloud-metadata
proposed_boundary: vm-based-sandbox
target_runtime_class: sandboxed-lab
evidence_required:
  - handler-and-guest-kernel
  - cross-tenant-negative-access-tests
  - app-compatibility-and-performance
  - admission-no-fallback-policy
  - guest-and-host-patch-runbook
review_status: NEEDS_REVIEW
```

Đây là thông tin giả để luyện tư duy; không gán kết quả PASS cho một platform thật nếu chưa có tests và approval.

## 25. CI/CD, admission và policy-as-code cho enhanced isolation

### 25.1. Bắt buộc runtime theo workload classification

Đối với các workload đã được phân loại `untrusted-native-code`, một baseline policy có thể yêu cầu:

- `runtimeClassName` nằm trong allowlist sandbox.
- Không privileged, hostNetwork/hostPID/hostIPC, hostPath nguy hiểm.
- ServiceAccount không có quyền Kubernetes API nếu không cần.
- Image digest/signed provenance theo promotion policy.
- Namespace/node pool được bảo vệ khỏi tenant tự sửa labels và exceptions.
- CPU/memory/PIDs budgets và lifetime policy.
- Network egress và storage isolation theo tenant.
- Không dùng host devices/sidecars rộng ngoài exception đã review.

Không biến một field runtimeClassName thành lời hứa security đầy đủ. Admission kiểm tra **ý định** và có thể chặn field violation; runtime/handler/guest evidence cần kiểm tra độc lập.

### 25.2. Mẫu policy tóm tắt không phụ thuộc engine

```yaml
# PSEUDOPOLICY — không phải Kubernetes resource; KHÔNG APPLY.
policy_id: ISO-UNTRUSTED-001
target:
  workload_class: untrusted-native-code
  scope: namespaces-managed-by-platform
requirements:
  approved_runtime_classes:
    - sandboxed-lab
  require_non_root: true
  require_drop_all_capabilities: true
  require_no_privilege_escalation: true
  forbid:
    - privileged
    - hostPID
    - hostIPC
    - hostNetwork
    - hostPath
    - unrestricted-device-access
  default_service_account_token: false
  external_network: explicit-allowlist
  data_storage: per-tenant-isolated
  image: digest-plus-provenance-review
exceptions:
  require:
    - owner
    - exact-workload-and-namespace
    - reviewed-security-justification
    - approver
    - expiry
verification:
  - "rendered-pod-template"
  - "admitted-pod-spec"
  - "runtime-handler-and-guest-evidence"
  - "negative-egress-and-storage-tests"
```

Một thực thi production có thể dùng ValidatingAdmissionPolicy/CEL, Kyverno, Gatekeeper/OPA hoặc platform-specific controller theo version. Policy engine không thể tự đọc mọi runtime details của node từ YAML; cần inventory/telemetry.

### 25.3. Native CEL có thể kiểm tra class, không thể chứng minh guest VM

Ví dụ biểu thức **minh họa** cho Pod:

```yaml
# FRAGMENT GIẢ ĐỊNH của một ValidatingAdmissionPolicy.
# Không copy/apply trực tiếp; review version/schema và Binding.
validations:
  - expression: "has(object.spec.runtimeClassName) && object.spec.runtimeClassName == 'sandboxed-lab'"
    message: "Untrusted Pod must request approved sandboxed RuntimeClass"
```

Điểm cần nhớ:

- Rule chỉ tác dụng khi match Pod requests và được Bind/Enforce đúng scope.
- Pod template ở Deployment/CronJob cần CI/static checks; Pod do controller tạo sẽ đi qua API riêng.
- Để thực sự enforce cho nhóm untrusted, namespace/SA/labels classification phải **đáng tin cậy và được quản trị**.
- Một user có quyền đổi namespace label/mutating webhook/RuntimeClass có thể phá guardrails nếu RBAC sai.
- CEL không chứng minh host node đã cài sandbox runtime đúng hoặc guest kernel đã vá.

### 25.4. Đừng dùng caller-controlled opt-out

Anti-pattern:

```yaml
metadata:
  annotations:
    isolation.example.invalid/skip-sandbox: "true"
```

Nếu developer/tenant chỉ cần thêm annotation này là được dùng default runtime, đó là **bypass do client điều khiển**, không phải security exception. Exception phải có identity owner/approver, namespace/workload scope, expiry, review logs và policy enforcement không thể tự giả mạo.

### 25.5. Kiểm tra Helm/Kustomize rendered manifests

Một chart có:

```yaml
# values.yaml — chart-specific, không phải schema Kubernetes.
runtimeClassName: sandboxed-lab
podSecurityContext:
  runAsNonRoot: true
isolation:
  requireSandbox: true
```

Vẫn có thể không render `spec.template.spec.runtimeClassName` nếu template bỏ qua value, hoặc production overlay override sang default. CI phải:

1. Render đúng profiles/values/overlays.
2. Kiểm tra Pod templates theo từng Deployment/Job/CronJob/StatefulSet/DaemonSet.
3. Test negative: thiếu class hoặc class không nằm allowlist.
4. Verify ServiceAccount, sidecar injection, host mounts, network and PVC.
5. Compare desired manifests với admitted Pod metadata sau rollout.

### 25.6. Gate hai tầng cho runtime isolation

| Gate | Nội dung | Evidence |
|---|---|---|
| Source/CI | Workload classification, signed image, runtimeClassName, privilege, identity, mounts | Rendered manifests, policy tests, commit/revision |
| API admission | Final Pod + namespace identity/scope + allowed runtime class | Admission allow/deny, stored Pod spec |
| Node/runtime | CRI handler, guest VMM/kernel, scheduled pool, startup/sandbox telemetry | Platform owner attestation/metadata |
| Data/network | Tenant ACL, egress deny/allow, SA/cloud credentials | Negative tests và access evidence |
| Operational | Performance, patching, restart, rollback, incident detection | SLO/baselines/runbooks |

**Không coi CI PASS là Runtime PASS.** Một Pod có thể được API server chấp nhận nhưng node không có handler, hoặc runtime compatibility lỗi, hoặc network policy không enforce.

### 25.7. Platform change ownership

Những thay đổi cần platform/security owner phê duyệt:

- RuntimeClass tạo/sửa/xóa.
- CRI handler config, sandbox runtime/VMM/guest image.
- Node pool labels/taints và admission scope.
- Pod Security Admission namespace standards hoặc exceptions.
- Network CNI policies bảo vệ cluster/tenant.
- CSI volume topology/permission semantics.
- KMS/attestation verifier trust policy.

Application team có thể đề xuất requirements/manifest; không nên tự cấp cluster-admin để đổi runtime infrastructure.

### 25.8. Negative tests khi nâng cấp

- Thay runtime handler version → chứng minh Pod vẫn vào sandbox, không fallback.
- Thay guest kernel image → kiểm chứng signed image/attestation policy và workload compatibility.
- Thay Helm values → đảm bảo production template không mất class.
- Thay PSP/PSA policy/exception → đảm bảo untrusted Pods không privileged.
- Thay CNI/network rules → metadata/cluster egress vẫn bị chặn.
- Thay CSI mount path → tenant A không đọc tenant B dữ liệu giả.
- Thay webhook deployment → fail-closed/fail-open như đã phê duyệt, không tự khóa platform.
- Thay node pool → workload high-risk không bị schedule lên default pool.

## 26. Troubleshooting: khi sandbox Pod không chạy hoặc không đáp ứng SLO

### 26.1. Ma trận triệu chứng

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra an toàn |
|---|---|---|
| Pod `Pending`, không node fit | RuntimeClass scheduling/node labels/taints/resource overhead | Pod events, nodes/runtime class metadata qua quyền đọc |
| Pod nhận lỗi runtime handler missing | CRI node không đăng ký handler như RuntimeClass | Platform runtime inventory và node logs đã redacted |
| `ContainerCreating` lâu | Guest boot, image pull, VM init, CSI mount | Timeline events/metrics; tách boot với storage delay |
| Pod accepted nhưng sandbox không start | Hypervisor/KVM support thiếu, host permissions, VMM crash | Node/runtime logs từ platform, không cấp privileged Pod |
| gVisor app lỗi syscall | Syscall chưa support hoặc behavior khác | Official compatibility docs, app integration tests |
| App không mount PVC | CSI/virtio-fs/9p/block mapping không support | Driver/runtime compatibility/volume metadata |
| NFS/SMB permission errors | Userns/guest UID mapping hoặc ACL backend | Read-only stat/ACL trên file giả, storage owner |
| Networking khác baseline | Sandbox network stack/vsock/CNI integration | DNS/HTTP negative+positive tests, policies |
| Cold start p99 tăng | VM boot/guest kernel/image pull/pool capacity | Observability breakdown, tune scheduling/capacity |
| OOM khi app trước đây ổn | Runtime guest memory overhead chưa tính | `RuntimeClass.overhead`, node memory, limits |
| GPU/device không hoạt động | Sandbox không support passthrough/driver | Vendor support matrix và authorized device tests |
| Logs/profiles thiếu | Runtime-specific observability integration | Logging agents, guest-vs-host telemetry, permissions |
| Userns file owner lạ | UID/GID mappings khác host/PVC | Review idmap and filesystem metadata, no chown-R |
| RuntimeClass đúng tên nhưng vẫn shared-kernel | Handler config sai hoặc class thực trỏ default | Runtime evidence; treat as security blocker |
| Pod có Sandbox nhưng API secrets vẫn bị đọc | SA token/RBAC quá rộng | Review SA/TokenRequest/network/API audit |
| Tenant A đọc tenant B shared RWX | Backend ACL/mount policy sai | Scope volume/ACL, no data copy in logs |
| TEE attestation thất bại | Measurements/nonce/verifier cert/trust mismatch | Verifier logs và KMS policy đã redacted |
| Confidential VM không nhận key | KMS không release do attestation/policy | Key lifecycle/attestation metadata, không ghi key thô |
| Runtime upgrade gây outage | Guest kernel/driver/CRI version mismatch | Staging rollback, version compatibility matrix |
| Node drain khó | VM shutdown/guest cleanup/CSI detach | Node maintenance runbook và capacity |
| Jobs hoàn tất nhưng volumes/caches còn | Teardown/TTL/storage lifecycle không đủ | Operator cleanup inventory, snapshots/credentials |

### 26.2. Phân tầng lỗi

```mermaid
flowchart TD
  A["Workload không đạt yêu cầu"]
  B{"Manifest/admission đúng?"}
  C["CI/PSA/RBAC/RuntimeClass policy review"]
  D{"Scheduled tới node có handler?"}
  E["Node pool, taints/labels, CRI mapping"]
  F{"Sandbox boot thành công?"}
  G["Hypervisor/runtime/guest kernel logs & resources"]
  H{"App/volume/network tương thích?"}
  I["Compatibility/CSI/CNI/UID mapping tests"]
  J{"Data/identity boundary đúng?"}
  K["RBAC, tokens, ACL, egress controls"]
  L["SLO, audit & release validation"]
  A --> B
  B -->|"Không"| C
  B -->|"Có"| D
  D -->|"Không"| E
  D -->|"Có"| F
  F -->|"Không"| G
  F -->|"Có"| H
  H -->|"Không"| I
  H -->|"Có"| J
  J -->|"Không"| K
  J -->|"Có"| L
```

Không sửa lỗi handler bằng cách xóa `runtimeClassName` khỏi Pod high-risk. Nếu threat model bắt buộc VM boundary, fallback phải dừng/review hoặc dùng một backend thay thế có boundary tương đương.

### 26.3. Thứ tự kiểm tra trên sandbox có cấp quyền

1. **Pod conditions/events:** Chưa schedule, mount lỗi hay container runtime lỗi?
2. **RuntimeClass object:** Tên/handler/overhead/scheduling fields đúng?
3. **Node readiness/capability:** Node pool có support KVM/hypervisor runtime?
4. **CRI integration:** Handler tồn tại và runtime image/kernel đã update?
5. **Guest startup logs:** Boot failure, disk/image/volume/network error?
6. **Application logs:** Syscall unsupported, permission errors, startup faults?
7. **Identity/network:** SA token, cloud metadata, DNS/egress requirements?
8. **Operational SLO:** Cold start, memory, throughput, error rate; compare baseline.

Không in full Kubernetes Secrets/kubeconfig, không SSH vào node production nếu không thuộc phạm vi quyền, không chạy privileged debug Pod để lấy runtime socket.

### 26.4. Khi Seccomp/LSM và sandbox xung đột

Một số syscalls cần cho sandbox runtime/guest integration nhưng bị node profile chặn, hoặc application cần syscall sandbox không hỗ trợ. Cần:

- Xác định **bên nào** bị từ chối: guest app, sandbox Sentry, hypervisor process hay host LSM.
- Dùng logs/metrics/official docs thay vì đoán.
- Chỉnh profile trong phạm vi runtime owner, test regression.
- Không tắt seccomp/SELinux toàn cluster.
- Nếu không tương thích và workload untrusted, chọn isolation architecture khác với risk approval.

### 26.5. TEE and attestation failures

Khi confidential workload không nhận key:

- Check hardware/firmware/guest measurements/version và attestation verifier trust.
- Kiểm tra nonce/freshness và certificate chain.
- Kiểm tra KMS attestation policy đã được cập nhật sau guest image upgrade chưa.
- Xem network route tới verifier/key broker, DNS/TLS.
- Xem quota/permission/incident blocklist.
- Không đổi sang “phát key plaintext không cần attestation” để phục hồi nhanh mà không có break-glass approval.

### 26.6. Phân biệt performance regression và security failure

Một sandbox có startup chậm nhưng vẫn đúng boundary có thể cần capacity/tuning. Một Pod start nhanh nhưng thực dùng default runc thay VM class dù policy yêu cầu **là security failure**, cho dù ứng dụng healthy. Metrics phải có cả correctness/performance/security evidence; không đưa quyết định chỉ dựa trên p95 latency.

## 27. Ứng phó sự cố: nghi container escape hoặc phá ranh giới tenant

### 27.1. Phân loại sự cố

| Incident | Dấu hiệu | Hành động ưu tiên |
|---|---|---|
| Suspected container escape | Host/runtime activity khác baseline; node integrity alert | Cô lập node/workloads theo IR, bảo toàn evidence |
| Credential exfiltration | SA/cloud API usage bất thường | Revoke/giảm quyền, kiểm tra API audit và data access |
| Cross-tenant file access | Shared volume ACL sai, access log lạ | Khoanh vùng dataset, bảo toàn metadata/log |
| Sandbox fallback bypass | Pod high-risk dùng default runtime | Dừng tạo Pods tiếp, xác định scope và class enforcement |
| Guest/hypervisor vulnerability | Vendor advisory ảnh hưởng VMM version | Patch/isolate affected nodes, risk decision |
| Untrusted CI cache leak | Artifact chứa dữ liệu tenant trước | Suspend runner class, điều tra cache/reset lifecycle |
| TEE attestation compromise | Evidence/trust policy sai, keys release không đúng | Halt key release, rotate keys theo IR, verify measurements |
| Privileged sidecar drift | Mutator thêm hostPath/capability | Roll back policy/sidecar, review admitted Pods và node exposure |
| Availability attack | Many jobs gây host/cluster resource exhaustion | Rate limits/quota/isolation, traffic shaping/scale response |

### 27.2. Runbook 12 bước

1. **Detect:** EDR/runtime/audit alerts, abnormal system calls/host mounts, SA access, resource exhaustion.
2. **Classify:** Confidentiality, integrity, availability; xác định adversary đã/được quyền gì.
3. **Scope:** Workload UID, Pod namespace, RuntimeClass/handler, node, tenant, image digest, identities, volumes.
4. **Contain:** Theo incident commander, giảm API/network access và tách node pool/job queue; tránh xóa evidence.
5. **Preserve:** Host/guest/runtime logs, audit, metadata, image/guest digests, Kubernetes events và snapshots theo forensic process.
6. **Determine boundary status:** Pod có thực vào sandbox/VM không; có fallback/handler mismatch không?
7. **Identity assessment:** SA tokens, cloud IAM, registry/signing keys, KMS grants và scopes cần revoke/rotate.
8. **Data assessment:** PVC/shared storage/egress/application logs; tenant datasets nào có thể bị đọc/ghi?
9. **Patch/isolate:** Vendor kernel/CRI/guest/VMM advisories, replace nodes/VMs theo controlled plan.
10. **Restore:** Recreate ephemeral sandbox từ trusted images, rotate credentials, restore data/backups nếu cần.
11. **Verify:** Negative access tests, handler evidence, patched versions, runtime monitoring và customer impact.
12. **Postmortem:** Root cause, blast radius, detection gap, approval, follow-up và review threat model.

### 27.3. Không tự thực hiện “container escape test”

Khi nghi kernel vulnerability:

- Không chạy public exploit/PoC trên production để xem có thoát container được không.
- Không mở root shell trên node tùy ý hoặc dùng privileged Pod để “điều tra nhanh”.
- Không copy toàn bộ memory dumps, customer data hoặc Secrets vào ticket/chat.
- Không xóa host/guest ngay trước khi bảo toàn forensic evidence trừ khi incident commander quyết định vì containment.
- Dùng vendor advisories, node/CRI/runtime inventory và authorized forensic tooling.

Thử nghiệm an toàn tập trung vào **cấu hình, quyền, runtime evidence, negative network/storage tests và patch status**.

### 27.4. Khi attacker không cần escape

Nếu process bị RCE và đọc cloud token:

1. Compute isolation có thể vẫn hoạt động đúng.
2. Attacker có thể gọi API được token cho phép.
3. Phải revoke/rotate token, giảm IAM/RBAC, audit access.
4. Kiểm tra dữ liệu bị đọc/ghi và ứng dụng đã được patch.
5. Không tự kết luận VM boundary bị phá khi mọi dấu hiệu nằm ở credential misuse.

Phân biệt root cause giúp tránh sửa sai control và bỏ sót rủi ro.

### 27.5. Nếu sandbox runtime bị compromise

Cần đánh giá:

- Runtime/guest/VMM versions và scope node/tenant bị ảnh hưởng.
- Khả năng attacker đã chạm host resources nào qua guest-host channels.
- Sibling workloads trên cùng host kernel/hypervisor.
- Credentials/logs/volumes có thể đã bị ảnh hưởng.
- VM teardown và host rebuild/reimage requirements.
- Những workloads có fallback sang runtime khác hoặc guest version cũ.

Không tin VM teardown là đủ nếu đã có bằng chứng host compromise; trust root của host/management plane có thể phải được phục hồi.

### 27.6. Mẫu evidence không chứa dữ liệu người dùng

```yaml
# INCIDENT RECORD — illustrative, not a Kubernetes resource.
incident_id: ADV-ISO-IR-LAB-001
category: suspected-runtime-boundary-bypass
tenant_scope: "unknown-pending-investigation"
workload: untrusted-job-sample
namespace: isolation-lab
requested_runtime_class: sandboxed-lab
actual_runtime_handler: "VERIFY_FROM_PLATFORM_TELEMETRY"
node_and_guest_versions: "REDACTED_METADATA"
evidence:
  - "sanitized-api-audit-reference"
  - "runtime-handler-status"
  - "guest-image-digest-reference"
  - "node-security-alert-reference"
containment: "incident-commander-approval-required"
credentials_review: pending
storage_review: pending
restore_status: pending
owner: platform-security
status: investigating
```

Không ghi raw ServiceAccount tokens, cloud credentials, keys, image registry auth hoặc dữ liệu tenant thật vào hồ sơ.

## 28. Mười bốn tình huống thực tế và quyết định cách ly

### Tình huống A — Web API nội bộ có mã nguồn được kiểm soát

Một team đề xuất chuyển tất cả web APIs không chạy user code sang microVM ngay vì “container dùng chung kernel không an toàn”. App đang có default ServiceAccount token, image dùng tag `latest` và network egress mở.

**Đánh giá:** Threat model có HTTP RCE, nhưng rủi ro credential/data control hiện hữu có thể đáng kể hơn việc chưa có guest kernel riêng. **Ưu tiên:** non-root/caps/seccomp/LSM, image digest+scan/provenance, scoped SA, egress policy, storage isolation, runtime monitoring; sau đó xem VM khi residual kernel/co-tenancy risk vượt mức chấp nhận.

**Bài học:** Không dùng microVM để né sửa những lỗi cơ bản.

### Tình huống B — CI public PR có Docker socket

Build job chạy code contributor không được tin cậy, bind Docker socket của host để build image, shared node với release pipeline.

**Nguy cơ:** Host runtime API access có thể cho phép điều khiển containers/host tùy quyền socket; signing/release credentials có nguy cơ bị lộ. Non-root container hoặc `readOnlyRootFilesystem` không chữa socket access.

**Giải pháp:** Tách untrusted PR jobs khỏi release pipeline, dùng builder không cần host Docker socket, per-job disposable VM/microVM và short-lived/no sensitive credentials, isolate caches/egress, enforce placement.

### Tình huống C — Notebook SaaS có GPU

Mỗi customer có Pod riêng, `runAsNonRoot`, NetworkPolicy default deny, nhưng GPU device plugin cấp cùng một physical GPU cho nhiều tenants.

**Nguy cơ:** Device driver/GPU memory/side-channel/isolation model có thể không tương đương CPU namespaces. Một VM-based runtime có thể hạn chế hoặc không hỗ trợ GPU passthrough theo driver/version.

**Giải pháp:** Threat model GPU, vendor isolation support, device/IOMMU mapping, node pool segregation, sandbox compatibility, storage ACL và IAM. Không tuyên bố VM tự đảm bảo vGPU tenant separation.

### Tình huống D — Sandbox Pod vẫn đọc được Kubernetes Secrets

Kata-based Pod có guest kernel riêng nhưng application ServiceAccount được bind `get/list secrets` và token mặc định được mount.

**Nguy cơ:** RCE trong app có thể sử dụng API credential ngay từ guest, không cần vượt VM boundary.

**Giải pháp:** Tách SA per workload, giảm RBAC, bỏ token auto-mount khi không cần, audience/TTL phù hợp, hạn chế API egress và monitor audit. **MicroVM bảo vệ host kernel, không tự revoke API token.**

### Tình huống E — Node pool có taint nhưng tenant tự toleration

Platform tạo dedicated node pool cho confidential workloads, nhưng tenant có `create pods` và được tự đặt tolerations/node selectors; cluster không có admission kiểm soát placement.

**Nguy cơ:** Untrusted Pod có thể schedule lên protected node pool nếu điều kiện node/toleration phù hợp, phá policy co-residence.

**Giải pháp:** Trusted labels và NodeRestriction khi phù hợp, RBAC/admission kiểm soát tolerations/affinity/runtime class, inventory actual node placement, audit. Taint không là security boundary độc lập.

### Tình huống F — RuntimeClass có tên “kata” nhưng handler sai

Manifest có `runtimeClassName: kata`, API chấp nhận Pod. Platform owner phát hiện CRI handler thực trỏ đến default container runtime trên một số nodes.

**Nguy cơ:** Chính sách tuyên bố tenant độc lập kernel nhưng thực tế Pods có thể dùng host kernel chung.

**Giải pháp:** Block/review affected workloads, sửa handler/node provisioning, admission+node attestation/runtime telemetry, negative tests chống silent fallback. Không xác nhận PASS từ tên class.

### Tình huống G — Guest kernel lâu ngày không được vá

Host kernel đã patch nhưng guest kernel image trong Kata VM của nhiều jobs đã lỗi thời.

**Nguy cơ:** Vulnerabilities trong guest/agent/virtio integration hoặc workload escape paths còn tồn tại; host-only patch inventory bỏ sót.

**Giải pháp:** Quản lý SBOM/provenance và CVE inventory cho guest kernel/rootfs/VMM, rollout staged, test compatibility và reset ephemeral VMs. Không chỉ scan application OCI image.

### Tình huống H — gVisor không hỗ trợ syscall cần cho ứng dụng

Ứng dụng sử dụng một kernel feature hoặc tracing tool không được sandbox runtime hỗ trợ. Developer muốn xóa `runtimeClassName` để workload chạy ngay.

**Nguy cơ:** Với arbitrary code, fallback về shared-kernel có thể vi phạm hard requirement.

**Giải pháp:** Review syscall dependency, điều chỉnh app/tooling hoặc chọn VM-based alternative/dedicated node có boundary tương đương; chỉ fallback khi risk owner approved và policy điều chỉnh minh bạch. Không im lặng dùng runtime yếu hơn.

### Tình huống I — Hai microVM vẫn chia RWX cache

Tenant A/B chạy trong guest VMs khác nhau nhưng cùng mount RWX PVC có group write mở rộng, không có per-tenant ACL.

**Nguy cơ:** Attacker sửa/xóa file tenant khác qua quyền mount hợp lệ, không cần phá VM.

**Giải pháp:** Separate PVC/cache, strict ACL/readOnly, mount allowlists, stable GIDs và logging storage. Test negative access trên dữ liệu giả; không coi microVM là thay filesystem permissions.

### Tình huống J — PSA Restricted nhưng CI code không tin cậy

Namespace restricted, app non-root/caps drop/seccomp, nhưng customer tải native plugin chạy trong host-kernel container cùng node với tenant khác.

**Phân tích:** PSA là Pod privilege baseline, không tách host kernel. Nếu threat model yêu cầu chống ảnh hưởng từ arbitrary attacker-controlled syscalls, cần sandbox/userspace-kernel/VM hoặc dedicated host boundary.

**Giải pháp:** Đưa untrusted code vào runtime isolation class cao hơn, giảm identity/egress/storage; kiểm chứng handler thực và compatibility.

### Tình huống K — Confidential VM bị RCE và tự gửi dữ liệu ra ngoài

Workload chạy confidential VM có successful attestation và được KMS phát key. Application có RCE, attacker dùng chính quyền app giải mã dữ liệu rồi gửi tới endpoint cho phép.

**Phân tích:** TEE bảo vệ trước một số privileged infrastructure threats, không ngăn code đã được cấp quyền sử dụng keys trong trusted guest.

**Giải pháp:** Secure coding, least-privilege APIs, scoped/conditional keys, egress restrictions, anomaly detection, rotation và application isolation. Không công bố “đã dùng TEE nên không thể data leak”.

### Tình huống L — CSI node agent privileged cùng node với SaaS tenant

Một DaemonSet hệ thống cần hostPath và CAP_SYS_ADMIN để phục vụ volumes; customer notebooks trên cùng nodes.

**Nguy cơ:** Agent là privileged co-resident component; compromise của agent có thể mở rộng host risk. Ngược lại, sandbox workload không sửa quyền của agent.

**Giải pháp:** Giảm hostPath/permissions, signed agent images, node-level hardening, security advisories, segregate trust domains khi khả thi và review agent bắt buộc cài trên mọi node.

### Tình huống M — VM overhead khiến service không đạt SLO

Tổ chức chuyển tất cả short-lived jobs sang microVM, nhưng p99 startup và memory/node capacity vượt budget.

**Phân tích:** Runtime isolation tăng chi phí có thật; không nên đánh giá chỉ trên CPU-bound benchmark ngắn.

**Giải pháp:** Profile cold-start phases, RuntimeClass overhead, autoscaling/capacity, image/guest optimizations, batching hoặc chọn sandbox architecture khác **nếu vẫn đáp ứng hard security requirements**. Không tắt security runtime do áp lực latency mà không risk review.

### Tình huống N — Incident thấy Pods high-risk dùng default runtime

Một chart production overlay bỏ field `runtimeClassName`, admission policy chỉ kiểm tra source Git base chứ không kiểm tra final Pod. Một số jobs chạy trên shared-kernel nodes.

**Nguy cơ:** Threat boundary bắt buộc không còn hiệu lực dù CI base template từng PASS.

**Giải pháp:** Contain jobs, audit affected Pods/nodes/tenants, fix rendered values/overlays, enforce Pod-level admission, verify handler and guest evidence; review breach window và credentials/data. Không tin source setting thay actual runtime state.

## 29. Mười lăm bài tập tự đánh giá

### Bài tập 1 — Giải thích shared-kernel model

Vẽ hai containers trên một host Linux và hai VM guest trên một hypervisor. Liệt kê namespaces/cgroups/capabilities/seccomp/LSM bảo vệ gì và vì sao container mặc định không có guest kernel riêng.

### Bài tập 2 — Thực hành STRIDE

Một service parse PDF do khách hàng tải lên. Xác định spoofing, tampering, information disclosure, DoS và elevation-of-privilege risks. Chọn controls trước và sau khi có requirement isolation nâng cao.

### Bài tập 3 — Quyền của attacker

So sánh hai attackers: A chỉ gửi HTTP input; B đưa arbitrary native code vào CI job. Liệt kê khả năng syscall, credentials, file/network, và vì sao B thường cần boundary mạnh hơn.

### Bài tập 4 — Rootless/user namespace

Giải thích khác nhau giữa `USER 10001` trong Dockerfile, `docker --user`, Docker rootless daemon, userns-remap và Kubernetes Pod `hostUsers: false` khi hỗ trợ. Loại nào tạo guest kernel riêng?

### Bài tập 5 — Docker socket risk

Một CI container non-root có thể truy cập Docker socket rootful host. Nêu lý do UID non-root/RO rootfs không bảo đảm host isolation. Đề xuất builder/VM/job lifecycle phù hợp mà không dùng các lệnh thao tác daemon thật.

### Bài tập 6 — gVisor vs Kata

So sánh userspace-kernel mediation và guest-kernel/hypervisor boundary. Với ứng dụng cần GPU/FUSE/ptrace, hãy liệt kê compatibility tests và khi nào phải chọn alternative.

### Bài tập 7 — RuntimeClass

Giải thích ý nghĩa `RuntimeClass.handler`, `overhead` và `scheduling`. Một Pod có `runtimeClassName: sandboxed-lab` chạy thành công có đủ bằng chứng độc lập kernel không? Cần thêm dữ liệu gì từ node/CRI?

### Bài tập 8 — Node pool không là security boundary

Một node pool có taints, nhưng tenants được tự thêm tolerations và chọn arbitrary node labels. Viết policy cần bổ sung: labels trusted, RBAC/admission, RuntimeClass, negative placement tests.

### Bài tập 9 — Cross-tenant RWX PVC

Hai VMs chia chung NFS RWX volume `0777`. Giải thích attack path không cần container escape. Đề xuất tách PVC/ACL, backend encryption, reader/writer roles và tests trên file giả.

### Bài tập 10 — Cloud identity và secrets

Workload dùng microVM nhưng có SA token với `list secrets` và cloud metadata reachable. Thiết kế giảm blast radius và giải thích vì sao VM boundary không sửa RBAC/network IAM.

### Bài tập 11 — Confidential computing

Nêu threat actor mà TEE/confidential VM nhắm đến, ý nghĩa remote attestation, nonce/freshness/key release, residual risks từ guest RCE/egress. Khi nào không cần TEE?

### Bài tập 12 — CI/admission control

Thiết kế rule yêu cầu RuntimeClass approved cho untrusted Pods. Nêu cách bảo vệ namespace labels, CI checks rendered Deployments/CronJobs, Pod-level admission, exception owner/expiry và node handler verification.

### Bài tập 13 — Lab Python

Dùng `advanced_isolation_review.py` nếu tự xây từ fixture của mục 22:

1. Xác minh 5 expected decisions.
2. Đổi internal API thành chạy arbitrary code, nhận xét.
3. Thêm host-operator threat và đánh giá confidential review.
4. Thêm broad credentials cho PR runner; ưu tiên sửa boundary nào?
5. Liệt kê ít nhất 7 inputs thực mà script không đánh giá (GPU, kernel version, runtime handler, CSI, egress, IAM, node tenancy, cost).

### Bài tập 14 — Performance and rollback

Sau triển khai Kata, p99 startup tăng và 5% jobs fail do guest FS mount. Lập plan đo baseline/sandbox metrics, compatibility, patch, canary, fallback policy và điều kiện **BLOCK** nếu hard isolation requirement không còn.

### Bài tập 15 — Viết security architecture approval

Một SaaS có 50 tenants chạy arbitrary notebooks, shared GPU node pool, Kubernetes SA credentials, RWX shared cache và private registry; business yêu cầu “không tenant nào đọc dữ liệu của tenant khác hoặc tấn công host”.

Hãy viết:

1. Asset/attacker/trust-boundary graph.
2. Attack paths **không cần** container escape.
3. Host kernel/device attack paths và residual risks.
4. Lựa chọn sandbox/VM/node/cluster theo hard requirements.
5. Network egress, SA/RBAC, cloud IAM, PVC/cache và GPU isolation.
6. Supply chain cho app image/guest kernel/VMM.
7. Admission RuntimeClass and namespace policy, no fallback.
8. Runtime evidence cho handler/guest/node placement.
9. Positive/negative tests trên sandbox và throughput benchmarks.
10. Rollout, backup/teardown/incident runbook.
11. Cost/operability và risk owner approval.
12. Kết luận `PASS_CONFIG`, `PASS_ADMISSION`, `PASS_OPERATIONAL` hoặc `BLOCK/NEEDS_REVIEW`.

**Tiêu chí:** Không tuyên bố “microVM giải quyết mọi chuyện” hoặc “Pod non-root là đủ”; phải chỉ ra control cụ thể cho từng attack path và có bằng chứng thật.

## 30. Checklist kiến trúc, triển khai và vận hành

Checklist này áp dụng theo **workload class + tenant trust domain + runtime/node pool**. Đánh dấu `N/A` chỉ khi giải thích được vì sao; mục `UNKNOWN` phải giữ `NEEDS_REVIEW`, không tự chuyển `PASS`.

### 30.1. Threat model và tài sản

- [ ] Người kiểm soát source code, image, job scripts, plugins và tenant datasets đã được xác định.
- [ ] Phân biệt trusted internal code với arbitrary untrusted native code.
- [ ] Data classification, customer contractual requirements và regulatory constraints được ghi.
- [ ] Xác định host kernel, hypervisor, cloud operator và cluster-admin có nằm trong threat model không.
- [ ] Liệt kê tất cả secrets, SA tokens, cloud IAM roles, KMS keys, registry credentials mà workload được tiếp cận.
- [ ] Liệt kê peer Pods/tenants trên cùng node, PVC, GPU và network plane.
- [ ] Phân loại hậu quả confidentiality/integrity/availability và blast radius.
- [ ] Đã xem attack paths không cần escape như RBAC, metadata service, RWX ACL và egress.
- [ ] Đã ghi những rủi ro từ kernel/device/CRI và hệ thống host management.
- [ ] Có residual risk statement và risk owner/approval/review trigger.

### 30.2. Container hardening baseline

- [ ] Image có digest pinning, scan, SBOM/provenance theo policy.
- [ ] Non-root numeric UID/GID phù hợp, không dùng root vô cớ.
- [ ] Linux capabilities drop ALL, các capabilities add lại có lý do cụ thể.
- [ ] `allowPrivilegeEscalation: false` và `RuntimeDefault` seccomp khi tương thích.
- [ ] AppArmor/SELinux policy được xác minh trên node/provider khi support.
- [ ] Root filesystem read-only nếu app compatible, writable paths có scope/limits.
- [ ] Không `privileged`, hostPID/hostIPC/hostNetwork, host root path, runtime socket nếu không cần.
- [ ] CPU/memory/PIDs và storage/network quotas đủ để hạn chế DoS.
- [ ] ServiceAccount token không auto-mount nếu workload không dùng Kubernetes API.
- [ ] ServiceAccount/RBAC, secrets và imagePullSecrets có scope/TTL riêng.
- [ ] Không dùng hardening baseline như bằng chứng đã có guest kernel riêng.

### 30.3. User namespaces/rootless

- [ ] Đã phân biệt app non-root, userns mapping, rootless daemon và VM sandbox.
- [ ] Kubernetes version/CRI/kernel hỗ trợ `hostUsers: false` nếu dùng.
- [ ] Effective UID/GID mapping không phá storage/backup permission semantics.
- [ ] Không cấp host runtime socket/devices chỉ vì process đã remap UID.
- [ ] Rootless networking/ports/mounts compatibility được kiểm thử.
- [ ] Hiểu userns vẫn có host kernel attack surface.
- [ ] Có patch/monitoring cho host kernel và runtime.

### 30.4. Sandboxed runtime/VM boundary

- [ ] Runtime class được chọn do workload threat classification, không chỉ do tên “sandbox”.
- [ ] `RuntimeClass.handler` trỏ đúng CRI runtime trên node đích.
- [ ] Node kernel/hypervisor/runtime/VMM capabilities được platform xác minh.
- [ ] gVisor-like userspace-kernel và Kata-like guest-VM models được phân biệt rõ.
- [ ] Nếu requirement là independent guest kernel, có evidence thực của guest/hypervisor.
- [ ] Guest kernel/rootfs/VMM versions, image digests và CVE SLAs được quản trị.
- [ ] Không có fallback âm thầm sang default shared-kernel class.
- [ ] Multi-container Pod/sidecar share trust boundary được review.
- [ ] Device/GPU/FUSE/ptrace/io_uring/network/CSI compatibility được kiểm tra theo workload.
- [ ] `RuntimeClass.overhead` và scheduler capacity được đo, không copy con số mẫu.
- [ ] Có readiness/startup latency/SLO baselines và canary/rollback.
- [ ] Không chạy exploit/privileged debug Pod để “kiểm chứng” isolation.

### 30.5. Placement và tenancy

- [ ] Node/pool labels trusted, admission kiểm soát selectors/tolerations.
- [ ] Taints/affinity chỉ là scheduler controls, không được quảng cáo là VM boundary.
- [ ] Kubernetes namespaces không bị coi là Linux namespaces.
- [ ] Actor có quyền thay Node/Namespace/RuntimeClass/cluster-wide policy đã được giới hạn.
- [ ] Có node separation/VM/dedicated cluster khi hard requirement đòi.
- [ ] Hypervisor/host physical co-tenancy residual risks được ghi.
- [ ] System CNI/CSI/observability agents có host privilege và co-residence review.
- [ ] Shared cluster-admin/KMS/registry/DNS giữa tenants/clusters được đánh giá.

### 30.6. Data, network và identities

- [ ] PVC/RWX/cache/object storage được tách theo tenant hoặc ACL/permission thực sự phù hợp.
- [ ] Read-only mounts không bị nhầm với immutable backend khi còn writers khác.
- [ ] NetworkPolicy/CNI enforcement được kiểm chứng, gồm metadata/control-plane exceptions.
- [ ] Egress tới cloud metadata, internal admin services và sibling tenants bị hạn chế nếu không cần.
- [ ] SA/RBAC không cấp `list secrets`, `create privileged Pods` hoặc cluster-admin ngoài use case.
- [ ] Cloud IAM federation subjects/audience/TTL/permissions được kiểm tra.
- [ ] Không có signing/release/registry push credentials trong untrusted jobs.
- [ ] Shared build caches/artifacts có tenant isolation, signing/provenance và cleanup.
- [ ] VM teardown xóa/revoke ephemeral credentials/volumes/snapshots theo retention policy.
- [ ] Không nhận định VM bảo vệ dữ liệu app được phép đọc khỏi chính RCE trong app.

### 30.7. Confidential computing nếu thuộc threat model

- [ ] Host/hypervisor operator threat model được định nghĩa rõ.
- [ ] Hardware/platform TEE support, firmware và guest image measurements được chứng thực.
- [ ] Remote attestation verifier trust, nonce/freshness và key release binding được thiết kế.
- [ ] KMS không release secrets khi attestation không đạt ngoài exception được duyệt.
- [ ] Side-channel/metadata/I/O và malicious guest app residual risks được ghi.
- [ ] Guest update làm measurement thay đổi có migration/rollback.
- [ ] Logs, egress, storage và encryption keys không bị lộ ngoài TEE paths.
- [ ] Không dùng “confidential container” như thay thế application security.

### 30.8. CI/CD, admission và supply chain

- [ ] Helm/Kustomize rendered templates có runtimeClassName và securityContext đúng.
- [ ] CI có negative tests cho untrusted Pod thiếu class hoặc class không approved.
- [ ] Pod-level admission enforce class/privilege/SA/mounts đúng scope.
- [ ] Namespace/object labels không cho requester tự opt-out mandatory policies.
- [ ] RuntimeClass, CRI config, node pool labels được quản trị bởi platform owner.
- [ ] Controller-generated Pods/sidecar injection và update/subresource paths được review.
- [ ] Image signatures/SBOM/CVE scans bao gồm app và guest/runtime components phù hợp.
- [ ] Runtime/class/guest version upgrades có staging compatibility tests.
- [ ] Existing Pods và drift/fallback được inventory, không chỉ source YAML.
- [ ] Exceptions có exact workload/SA/namespace, owner, approver, expiry.

### 30.9. Verification, availability, incident response

- [ ] `PASS_CONFIG` evidence là source/rendered manifest và policy review.
- [ ] `PASS_ADMISSION` evidence gồm final Pod spec/allowed-denied tests.
- [ ] `PASS_OPERATIONAL` evidence gồm actual handler/guest/node verification.
- [ ] Cross-tenant access negative tests dùng dữ liệu giả và scoped identities.
- [ ] Performance tests có cold start p50/p95/p99, memory overhead, syscall/FS/network workloads.
- [ ] Node drain, runtime/guest crash, job teardown và rollback được diễn tập.
- [ ] Monitoring phát hiện Pod thiếu class, handler mismatch, guest CVEs, unusual API access và policy drift.
- [ ] Có incident runbook cho suspected escape, credential leak, ACL violations và TEE key release errors.
- [ ] Forensic evidence không chứa bearer tokens, keys, raw customer files hoặc private image auth.
- [ ] Không fallback sang runtime yếu hơn khi hard isolation requirement chưa được risk owner chấp thuận.

### 30.10. Ma trận release decision

| Quyết định | Điều kiện |
|---|---|
| **BLOCK** | Arbitrary tenant code trên shared kernel trái hard requirement; handler không được chứng thực; privileged/host socket; cloud credentials quá rộng; cross-tenant RWX access |
| **NEEDS_REVIEW** | Chưa rõ guest/VMM version, node placement, device isolation, KMS/attestation hoặc compatibility |
| **CONDITIONAL_APPROVAL** | Ngoại lệ time-bound có owner/approver, controls bù trừ và monitoring |
| **PASS_CONFIG** | Threat model, manifest, policy, identity, mounts và runtime class đúng ý định |
| **PASS_ADMISSION** | API controls allow/deny, final mutated Pod/namespace policy đúng |
| **PASS_OPERATIONAL** | Runtime guest/handler/node evidence, app compatibility, data/network negative tests, SLO, patch/rollback đạt |

Một Pod đã `Running` nhưng không có guest/handler evidence vẫn có thể là **NEEDS_REVIEW** nếu security requirement là guest kernel độc lập. Một workload dùng dedicated VM nhưng IAM/PVC cho phép cross-tenant access là **BLOCK** về bảo mật dữ liệu.

## 31. Câu hỏi thường gặp

**1. Container mặc định có dùng kernel riêng không?**

Không trong mô hình Linux containers phổ biến. Containers chia sẻ host Linux kernel, được tách view/resources qua namespaces/cgroups và kiểm soát quyền bằng các lớp khác.

**2. Kubernetes Namespace có tạo kernel boundary không?**

Không. Kubernetes Namespace là scope API/resource/authorization; nó không tự tách Linux kernel của Pods trên cùng node.

**3. Vì sao non-root container vẫn có rủi ro escape?**

Non-root giảm quyền process nhưng app vẫn gọi host kernel và có thể sử dụng token/network/volumes đã được cấp. Kernel/runtime flaws tùy điều kiện có thể vượt boundaries.

**4. Có phải mọi container shared-kernel đều không an toàn?**

Không. Nhiều trusted workloads có thể đáp ứng threat model bằng hardening + identity/storage/network controls. Cần đánh giá attacker, assets, co-tenancy và residual risk cụ thể.

**5. Khi nào bắt đầu nghĩ tới isolation nâng cao?**

Khi chạy arbitrary code, multi-tenant không tin cậy, có high-impact data/keys, host/device privileges rộng hoặc yêu cầu độc lập kernel/host/cloud operator theo hợp đồng/threat model.

**6. Cgroups có ngăn container escape không?**

Chúng chủ yếu quản lý resource budgets, giảm DoS/noisy neighbor; không cung cấp guest kernel riêng hoặc chặn mọi kernel bugs.

**7. Seccomp có thay gVisor/Kata không?**

Không. Seccomp giảm syscalls được phép; gVisor điều phối nhiều syscalls qua userspace kernel, Kata dùng guest VM. Các lớp có thể bổ sung nhau.

**8. `RuntimeDefault` seccomp có giống trên mọi node/runtime không?**

Không đảm bảo. Runtime profile/implementation thay đổi theo runtime/version. Phải kiểm tra platform behavior và application compatibility.

**9. Capabilities drop ALL có làm kernel không còn vulnerability không?**

Không. Nó giảm quyền process có thể sử dụng, không sửa kernel flaws hoặc credential/data access được cấp.

**10. `readOnlyRootFilesystem` có ngăn lộ secrets không?**

Không. Read-only ngăn writes vào rootfs; secret volumes, env, API credentials và network egress vẫn cần kiểm soát.

**11. Rootless Docker có giống `USER 10001` không?**

Không. `USER`/`--user` thay UID app, trong khi rootless Engine nhằm chạy daemon/container không có host-root; user namespaces mapping là một cơ chế riêng. Tất cả đều vẫn có giới hạn.

**12. User namespace có guest kernel riêng không?**

Không. Userns ánh xạ UID/GID/capabilities trong host Linux kernel; nó không tạo Linux kernel instance mới.

**13. `hostUsers: false` có chạy được trên mọi Kubernetes cluster không?**

Không. Cần cluster/kubelet/runtime/kernel/storage support theo Kubernetes version; phải kiểm tra schema, feature availability và ID-mapped volume compatibility.

**14. gVisor bảo vệ theo cơ chế chính nào?**

Nó thực thi/mô phỏng nhiều Linux kernel interfaces trong sandbox userspace, giảm direct exposure tới host kernel; còn có sandbox/runtime/host I/O attack surface.

**15. gVisor có tương đương guest VM của Kata không?**

Không. gVisor userspace-kernel design khác VM-based Kata, nơi application có guest kernel và hypervisor boundary. Chọn theo requirement và implementation/version.

**16. Kata Containers luôn sử dụng Firecracker không?**

Không. Kata là framework VM-based container runtime có thể dùng các hypervisor khác nhau; Firecracker là một VMM/microVM implementation. Cần xem config thực.

**17. MicroVM có chặn mọi kiểu container escape không?**

Không. Nó thay boundary compute nhưng hypervisor, guest-host channels, device emulation và management plane vẫn có vulnerabilities hoặc sai cấu hình.

**18. VM-per-Pod có nghĩa VM-per-container không?**

Không. Nhiều containers trong cùng Pod có thể chia guest VM/network/volumes; không ghép hai tenants không tin cậy chỉ vì Pod dùng VM.

**19. Dedicated node pool có đồng nghĩa dedicated physical host?**

Không. Cloud node có thể là VM trên hardware shared, và node pool cùng cluster còn chia sẻ control plane/IAM/services.

**20. Taints/tolerations có bảo đảm Pods tenant không thể lên protected node không?**

Không riêng chúng. Tenant có thể chọn tolerations/affinity nếu RBAC/admission không hạn chế. Cần trusted labels, policies và actual placement validation.

**21. Dedicated cluster có chống mọi cross-tenant attack không?**

Không. Shared organization IAM, registries, KMS, networking/peering, admins và CI pipelines vẫn là common trust boundaries nếu không tách.

**22. Confidential computing có khác microVM thông thường không?**

Có thể thêm bảo vệ data-in-use/attestation chống một số host/hypervisor threats theo TEE platform. Không thay secure code, RBAC, network hoặc key lifecycle.

**23. Remote attestation xác nhận điều gì?**

Nó có thể cung cấp evidence về platform/workload measurements và tính hợp lệ của môi trường theo policy; cần verifier trust, freshness/nonce, reference measurements và key binding. Không chứng minh app không có lỗ hổng.

**24. Nếu app trong TEE bị RCE, dữ liệu có thể bị lấy không?**

Có thể. Attacker có thể dùng quyền app hợp lệ để giải mã/đọc/gửi dữ liệu nếu app và egress cho phép. TEE không sửa authorization bugs của app.

**25. Có cần TEE cho mọi workload có dữ liệu khách hàng?**

Không. Phải xem threat actor (host operator/hypervisor), data sensitivity, attestation requirements, chi phí và controls hiện có.

**26. NetworkPolicy có bắt buộc chặn cloud metadata server không?**

Tùy threat model và integration. Nếu workload không cần metadata/IAM, nên hạn chế đường đó; cần verify CNI/network implementation và provider-specific paths.

**27. Dùng Kata nhưng ServiceAccount có cluster-admin thì sao?**

Vẫn rất nguy hiểm. App bị compromise có thể dùng token quyền cao gọi Kubernetes API, không cần phá VM. Phải giảm RBAC/auto-mount và hạn chế egress.

**28. Read-only volume mount có bảo vệ tuyệt đối dữ liệu tenant không?**

Không. Nó chặn writes từ mount đó; other writers hoặc ACL/backend sai vẫn có thể đọc/ghi, và app có thể đọc dữ liệu không thuộc quyền nếu được mount.

**29. Hai microVM dùng chung RWX PVC có được xem là tenant isolation không?**

Chỉ compute isolation tốt hơn không đủ. Phải phân quyền storage ACL/mounts, tách datasets/caches và kiểm tra negative read/write.

**30. `runtimeClassName: kata` có đủ chứng minh Pod dùng microVM không?**

Không. Cần RuntimeClass.handler, node CRI config, actual runtime/guest evidence, node placement và admission no-fallback test.

**31. Nếu RuntimeClass handler không có trên node thì điều gì xảy ra?**

Pod có thể fail ở scheduling/kubelet/runtime theo điều kiện cluster. Không tự fallback sang runtime khác nếu policy isolation bắt buộc.

**32. `RuntimeClass.overhead` có là mức overhead thực tế luôn đúng không?**

Không. Nó là thông tin resource budgeting, phải đo p95/p99 startup, CPU/memory và VM density trong workload thực.

**33. Tại sao sandbox có thể làm ứng dụng lỗi dù OCI image không đổi?**

Syscall/filesystem/network/device semantics, guest kernel, seccomp/LSM và host integration có thể khác runtime mặc định. Cần compatibility tests.

**34. Có nên bỏ sandbox runtime để sửa lỗi FUSE/GPU nhanh không?**

Không mặc định. Nếu hard threat requirement đòi strong isolation, cần giải pháp compatible tương đương hoặc risk approval có hạn.

**35. Image đã ký có chứng minh sandbox an toàn không?**

Không. Chữ ký/provenance bảo vệ software supply chain theo cấu hình xác minh, còn guest/host runtime boundary và IAM là controls khác.

**36. Guest kernel/VMM cũng phải vá CVE không?**

Có. VM-based runtime thêm guest kernel/rootfs/VMM/agents vào patch inventory, ngoài host kernel/CRI và application image.

**37. Runtime monitoring còn cần khi đã dùng microVM không?**

Có. Cần audit credential/data operations, runtime anomalies, guest patch/drift, incidents và resource exhaustion theo privacy controls.

**38. Có nên dùng public kernel exploit để thử escape trên production không?**

Không. Dùng vendor advisories, runtime/version inventory, static review, sandbox negative access tests và authorized security assessment; không thử exploit trên production.

**39. Pod `Running` có chứng minh boundary được enforce không?**

Không. Running chỉ là trạng thái Pod; phải xác minh actual runtime handler/guest/node placement, identity/storage/egress và policy coverage.

**40. Thế nào là một quyết định cách ly tốt?**

Threat model rõ, control chọn đúng attack path, compatibility/cost chấp nhận được, policy no-bypass, runtime evidence, negative tests, patch/incident/rollback và residual risk được owner phê duyệt.

## 32. Tài liệu tham khảo và hướng đào sâu

Tài liệu chính thức có thể thay đổi theo **Kubernetes version, CRI runtime, host kernel, sandbox runtime, VMM/hypervisor, CNI/CSI, hardware TEE và cloud provider**. Trước khi triển khai hoặc viết compliance statement, đối chiếu implementation docs và release notes trên platform target. Các ví dụ trong bài dùng placeholders để ngăn việc áp dụng vô tình lên cluster thật.

### 32.1. Kubernetes runtime, node placement và Pod security

- [Kubernetes — Runtime Class](https://kubernetes.io/docs/concepts/containers/runtime-class/): `RuntimeClass.handler`, scheduling và overhead semantics.
- [Kubernetes — Configure a Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): UID/GID, Linux capabilities, seccomp, AppArmor/SELinux, privilege escalation.
- [Kubernetes — Linux User Namespaces](https://kubernetes.io/docs/concepts/workloads/pods/user-namespaces/): `hostUsers`, requirements và volume/runtime support.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): privileged/baseline/restricted.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): enforce/warn/audit cho namespaces.
- [Kubernetes — Assign Pods to Nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/): node selectors/affinity và scheduling.
- [Kubernetes — Taints and Tolerations](https://kubernetes.io/docs/concepts/scheduling-eviction/taint-and-toleration/): scheduler matching, không phải host isolation boundary.
- [Kubernetes — Node Isolation/Restriction](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/#noderestriction): node labels và NodeRestriction considerations.
- [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): CPU/memory budgets.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): network segmentation và CNI enforcement.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): Pod API identity và token mounts.
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): least-privilege Kubernetes API access.
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/): PVC access modes và dữ liệu dùng chung.
- [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/): built-in enforcement và webhook integration.

### 32.2. Linux kernel isolation primitives

- [Linux man-pages — namespaces(7)](https://man7.org/linux/man-pages/man7/namespaces.7.html): Linux namespace types và semantics.
- [Linux man-pages — user_namespaces(7)](https://man7.org/linux/man-pages/man7/user_namespaces.7.html): UID/GID mapping và capabilities.
- [Linux man-pages — capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html): Linux capability system.
- [Linux man-pages — seccomp(2)](https://man7.org/linux/man-pages/man2/seccomp.2.html): syscall filtering primitives.
- [Linux man-pages — cgroups(7)](https://man7.org/linux/man-pages/man7/cgroups.7.html): resource control groups.
- [Linux kernel documentation](https://docs.kernel.org/): LSM, security subsystems và virtualization details.
- [AppArmor](https://apparmor.net/): security profile model.
- [SELinux Project Wiki](https://selinuxproject.org/page/Main_Page): mandatory access control concepts.

### 32.3. Sandboxed runtimes, microVM và confidential computing

- [gVisor official documentation](https://gvisor.dev/docs/): userspace-kernel sandbox architecture, runtime installation và limitations.
- [gVisor GitHub](https://github.com/google/gvisor): source, releases, security updates và implementation.
- [Kata Containers](https://katacontainers.io/): VM-based sandboxed container runtime architecture.
- [Kata Containers GitHub](https://github.com/kata-containers/kata-containers): source, supported hypervisors, releases, guest kernel/runtime compatibility.
- [Firecracker microVM GitHub](https://github.com/firecracker-microvm/firecracker): microVM/VMM design, devices, release/security information.
- [Confidential Containers](https://confidentialcontainers.org/): confidential containers architecture và attestation concepts.
- [Confidential Computing Consortium](https://confidentialcomputing.io/): confidential computing/TEE terminology.
- [Kubernetes CSI documentation](https://kubernetes-csi.github.io/docs/): storage drivers, capabilities và data path.
- [Docker rootless mode](https://docs.docker.com/engine/security/rootless/): rootless daemon và container runtime.
- [Docker user namespace remapping](https://docs.docker.com/engine/security/userns-remap/): Docker UID/GID mapping.

**Lưu ý:** Những nguồn trên mô tả dự án/platform capabilities; chúng không chứng nhận một cluster cụ thể có guest kernel isolation, TEE hoặc device boundary tương ứng khi chưa có cấu hình và verification evidence.

### 32.4. Threat modeling, supply chain và hardening

- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): container image, runtime, host và orchestrator risks.
- [OWASP Docker Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Docker_Security_Cheat_Sheet.html): least privileges, isolation và host interface risks.
- [OWASP Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html): Pod hardening, RBAC, network policies, workloads.
- [CIS Kubernetes Benchmark](https://www.cisecurity.org/benchmark/kubernetes): baseline security review cho cluster/node.
- [MITRE ATT&CK Containers Matrix](https://attack.mitre.org/matrices/enterprise/containers/): container/cloud attack techniques và detection mapping.
- [SLSA](https://slsa.dev/): software supply-chain integrity/provenance framework.
- [Sigstore](https://docs.sigstore.dev/): artifact signature/verification ecosystem.
- [Open Policy Agent](https://www.openpolicyagent.org/docs/latest/): policy-as-code concepts.
- [Kyverno](https://kyverno.io/docs/): Kubernetes policy validation/mutation.
- [OPA Gatekeeper](https://open-policy-agent.github.io/gatekeeper/website/docs/): Kubernetes admission constraints.

### 32.5. Từ vựng cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| **Shared-kernel container** | Container Linux sử dụng cùng một host kernel với peer workloads |
| **Linux namespace** | Cơ chế chia một số góc nhìn tài nguyên của process |
| **Kubernetes Namespace** | Scope tài nguyên/RBAC/API; không tạo guest kernel |
| **Cgroups** | Resource limits/accounting cho processes |
| **Capabilities** | Tập privileges phân nhỏ của process so với root truyền thống |
| **Seccomp** | Filter system calls theo policy |
| **LSM** | Linux Security Module như AppArmor/SELinux |
| **User namespace** | Ánh xạ UID/GID và capabilities theo namespace |
| **Rootless runtime** | Daemon/runtime không giữ host-root theo thiết kế hỗ trợ |
| **Sandboxed runtime** | Runtime bổ sung lớp trung gian/VM để giảm attack surface |
| **Userspace kernel** | Implementation của nhiều kernel interfaces trong userspace, ví dụ gVisor Sentry |
| **Guest kernel** | Kernel chạy bên trong VM, tách với host kernel |
| **MicroVM** | VM tối giản nhằm giảm overhead/boot/device complexity |
| **Hypervisor/VMM** | Thành phần cung cấp/điều phối virtualization và VM execution |
| **RuntimeClass** | Kubernetes resource chọn CRI runtime handler cho Pod |
| **CRI handler** | Runtime handler name được cấu hình trên node/CRI |
| **Dedicated node** | Node dành cho một workload class/trust domain theo placement và governance |
| **Dedicated cluster** | Cluster API/control plane riêng theo scope/hạ tầng |
| **TEE** | Trusted Execution Environment với protection/attestation capabilities tùy platform |
| **Remote attestation** | Quy trình kiểm tra bằng chứng môi trường thực thi theo trust policy |
| **Blast radius** | Phạm vi tài sản/tenants bị ảnh hưởng khi một boundary thất bại |
| **Residual risk** | Rủi ro còn lại sau controls, cần owner chấp nhận |
| **No silent fallback** | Không tự dùng runtime yếu hơn khi handler sandbox không khả dụng |
| **Negative test** | Thử tình huống bị chặn theo policy và xác minh denial đúng |
| **PASS_CONFIG** | Cấu hình/manifest/source policy hợp lệ về intent |
| **PASS_ADMISSION** | API admission enforce scope/allow-deny như dự kiến |
| **PASS_OPERATIONAL** | Runtime evidence, performance, identity/storage/network controls đạt |

### 32.6. Mẫu quyết định cuối cùng cho một workload

```yaml
# ARCHITECTURE REVIEW RECORD — tài liệu, không phải Kubernetes resource.
review_id: ADV-ISOLATION-LESSON-001
workload: customer-code-execution
trust_boundary: cross-customer
attacker_initial_access: arbitrary-native-code
asset_impact:
  confidentiality: high
  integrity: high
  availability: medium
hard_requirements:
  - no-shared-host-kernel-with-other-customer-workloads
  - no-direct-cloud-metadata-access
  - no-unnecessary-kubernetes-api-credential
  - per-tenant-isolated-storage
selected_boundary: vm-based-sandbox
requested_runtime_class: sandboxed-lab
evidence_still_required:
  - actual-cri-handler-and-guest-kernel
  - correct-node-pool-and-no-fallback
  - negative-network-and-volume-access-tests
  - guest-vmm-and-host-cve-inventory
  - workload-compatibility-benchmarks
  - teardown-and-rollback-drill
residual_risks:
  - guest-hypervisor-or-device-vulnerabilities
  - authorized-application-data-exfiltration
  - cloud-control-plane-identity-configuration
decision: NEEDS_REVIEW
risk_owner: platform-security
```

Đây là *bản mẫu để kiểm tra tư duy*: nó chưa có evidence của một deployment thật nên trạng thái hợp lý là `NEEDS_REVIEW`, không phải `PASS`.

## Tổng kết

**Cách ly container mặc định là một ranh giới có giá trị, nhưng không phải ranh giới độc lập kernel.** Namespaces, cgroups, capabilities, seccomp, AppArmor/SELinux và non-root giúp giảm quyền/tài nguyên/attack surface; chúng không xóa sự thật nhiều containers có thể chia sẻ host kernel. Khi attacker điều khiển arbitrary native code, nhiều customers không tin cậy nhau cùng node hoặc impact của kernel/host compromise quá lớn, cần đánh giá tăng cường isolation.

Lựa chọn phải bám vào **threat model**: rootless/user namespaces làm giảm một số host-root risks nhưng vẫn chia sẻ kernel; gVisor giảm tiếp xúc trực tiếp với nhiều host-kernel syscalls qua userspace sandbox; Kata/microVM thêm guest kernel/hypervisor boundary; dedicated node/VM/cluster tách co-tenancy và một phần control plane; confidential computing/attestation xử lý một số host/hypervisor confidentiality threats. **Không giải pháp nào tự sửa RBAC, secrets, network egress, shared volumes, image provenance hoặc ứng dụng có lỗ hổng.**

Một quy trình DevSecOps vững chắc gồm **xác định tài sản và attacker → mô hình hóa đường tấn công → hardening + giới hạn identity/data/network → chọn ranh giới compute phù hợp → kiểm tra RuntimeClass/CRI/guest evidence → test tính tương thích và negative access → rollout có no-silent-fallback → patch/monitor/incident response**. Thành công không chỉ là Pod `Running` hay RuntimeClass có tên “sandbox”, mà là **rủi ro đã được xử lý bằng ranh giới được kiểm chứng, có thể vận hành và có người chịu trách nhiệm cho phần rủi ro còn lại**.
