# Chọn node pool theo độ tin cậy của workload

> **Chương:** Ranh giới Kubernetes  
> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Bối cảnh:** Một image được thiết kế tối giản, quét CVE, có SBOM, ký và pin digest vẫn cần môi trường runtime đáng tin. Trên Kubernetes, các Pod ở **cùng node thường chia sẻ nhân (kernel) và nhiều thành phần hệ thống**. Vì vậy quyết định đặt workload vào node pool nào là một phần của bảo mật container: giảm phạm vi ảnh hưởng khi một Pod bị xâm nhập, tách workload có mức tin cậy khác nhau và kiểm soát nơi dữ liệu nhạy cảm được xử lý.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Xây dựng phân loại **độ tin cậy của workload** và **mức bảo đảm của node**, không đánh đồng môi trường `prod` với mức tin cậy hoặc dùng chi phí tài nguyên làm tiêu chí duy nhất.
2. Giải thích các giới hạn của **node pool**, Linux namespaces/cgroups, Kubernetes Namespace và NetworkPolicy; chỉ ra khi nào cần **node riêng hoặc cluster riêng** thay vì chia sẻ node.
3. Cấu hình **nodeSelector**, `nodeAffinity.requiredDuringSchedulingIgnoredDuringExecution`, `taints` và `tolerations` đúng vai trò; phân biệt ràng buộc **bắt buộc** với ưu tiên mềm.
4. Bảo vệ nhãn dùng để quyết định trust tier bằng **Node authorizer + NodeRestriction admission**, RBAC và admission policy; biết rằng nhãn do workload/operator tự đặt không mặc nhiên đáng tin.
5. Kết hợp **node hardening, workload securityContext, Pod Security Admission, IAM, secrets, storage, network segmentation**, chữ ký image và runtime monitoring thành defense in depth.
6. Thực hành kiểm toán scheduling đọc-only, dựng cluster `kind` tạm thời với hai worker pools và quan sát cả **được xếp lịch** lẫn **bị từ chối xếp lịch** trong một sandbox.
7. Vận hành node pool với autoscaling, upgrades, capacity, node compromise và incident response mà không tự động hạ mức cô lập để giữ Pod ở trạng thái Running.

**Phạm vi an toàn:** Lệnh thao tác node/taint/label ở bài tập chỉ dành cho cluster `kind` do chính người học tạo. Trên cluster doanh nghiệp, chỉ sử dụng lệnh **đọc-only** nếu chưa có phê duyệt; không tự `kubectl taint`/`label` node production, `drain`, xóa pool hoặc đổi admission để “thử”.

## 1. Vì sao node là một ranh giới quan trọng trong bảo mật container?

Một Pod không phải là một máy ảo hoàn toàn độc lập. Các container trên một Kubernetes node Linux thông thường dùng kernel của hệ điều hành node. Linux namespaces, cgroups, seccomp, AppArmor/SELinux và user namespaces (khi có và cấu hình phù hợp) giới hạn những gì process nhìn thấy hoặc làm được, nhưng phần mềm kernel/container runtime/CNI/CSI vẫn thuộc **bề mặt tấn công chung**.

Nếu cùng node chứa:

- Workload xử lý khóa ký, dữ liệu thanh toán hoặc PII;
- Workload public-facing có thể bị tấn công từ Internet;
- Pod từ tenant chưa được tin cậy hoặc chạy code do người dùng tải lên;

thì compromise của một workload có thể tăng rủi ro cho các workload khác, đặc biệt khi có lỗi kernel/runtime, quyền privileged, hostPath, hostPID/hostNetwork, host device hoặc quyền đối với kubelet.

~~~mermaid
flowchart TB
    U["Traffic công khai / code chưa tin cậy"] --> L["Node pool SHARED / LOW TRUST"]
    H["Dịch vụ thanh toán, signing, PII"] --> T["Node pool RESTRICTED / HIGH ASSURANCE"]
    subgraph N1["Node nhóm shared"]
      W["Front/test jobs"]
      K1["Kernel + runtime + kubelet"]
    end
    subgraph N2["Node nhóm restricted"]
      S["Workload dữ liệu nhạy cảm"]
      K2["Kernel + runtime + kubelet"]
    end
    L --> N1
    T --> N2
    W -. "không cùng node" .-> S
    K1 -. "bề mặt host tách" .-> K2
~~~

**Lợi ích chính của node pools theo trust tier:** loại bỏ việc **đồng trú (co-residency)** giữa các lớp workload không nên chia sẻ kernel, giảm blast radius của một số lỗi node và tạo cơ sở hardening, giám sát, quyền mạng/storage riêng.

**Không được suy quá mức:** Node pool vẫn có thể nằm trong cùng cluster và cùng control plane; compromise RBAC mạnh, kubelet credentials, storage backend, CNI, hệ thống CI/CD hoặc cloud IAM vẫn có thể vượt ranh giới pool. Với tenant chủ động thù địch hoặc yêu cầu tách biệt cao, cần đánh giá **cluster riêng, account/project riêng hoặc runtime sandbox/microVM**, không xem pool là security boundary tuyệt đối.

## 2. Threat model: điều gì có thể đi sai khi đặt Pod nhầm node?

| Nguy cơ | Điều kiện làm tăng rủi ro | Hậu quả | Rào chắn cần thiết |
| --- | --- | --- | --- |
| Public-facing Pod cùng node với xử lý secrets | Kernel/runtime chung, khả năng khai thác escape | Tấn công ngang vào workload nhạy cảm | Node pool riêng, giảm đặc quyền, node hardening |
| Job chạy code từ PR không tin cậy lên node release | Runner có quyền build, cache/credential hoặc token signing | Supply-chain compromise | Pool riêng cho untrusted CI, signing identity tách biệt |
| Pod tự tuyên bố `trust=high` | Nhãn Pod/Node hoặc tolerations không được kiểm quyền | Được xếp lên pool nhạy cảm | Trusted labels, admission/RBAC, required nodeAffinity |
| Pod dùng `nodeName` trực tiếp | Bỏ qua scheduler tiêu chuẩn | Một số ràng buộc scheduler như `NoSchedule` không được xét như kỳ vọng | Admission chặn nodeName tùy actor, hạn quyền create Pod |
| Kubelet/node bị chiếm | Node credentials, container runtime, network/storage | Truy cập nhiều Pod trên node, nguy cơ ảnh hưởng cluster | Node IAM hạn, runtime audit, rotate và rebuild node |
| Autoscaler thiếu node restricted | Team bỏ ràng buộc cứng để Pod chạy | Workload nhạy cảm rơi vào shared pool | Fail closed, capacity/reservation, alerts |
| Pod privileged/hostPath trên trusted node | Shared host resources | Lỗi một Pod đe dọa nhiều workload | Pod Security Restricted cho app, exception hẹp |
| Nhãn `tier=high` do kubelet tự đặt | Node độc hại tự nhận high trust | Xếp workload nhạy cảm lên node không phù hợp | Node authorizer/NodeRestriction và node attestation |
| Node pool khác nhau nhưng chung quyền cloud IAM | Node instance role đọc quá nhiều secrets/storage | Vượt ranh giới bằng API cloud | Workload identity và node role tối thiểu |
| Scheduler dùng `preferred` thay vì `required` | Hết node high trust | Pod tự sang pool thấp hơn | Hard affinity và kiểm sau scheduling |

**Câu hỏi threat model quan trọng:** Ta muốn bảo vệ **workload nhạy cảm khỏi ai**? Nếu đối thủ kiểm soát một Pod thường trên cùng node, tách node có ích. Nếu đối thủ kiểm soát cluster-admin hoặc cloud account, tách node pool trong cùng cluster thường **chưa đủ**.

## 3. Phân loại workload và cấp bảo đảm của node pool

Một cách phân nhóm tham khảo, **không phải chuẩn Kubernetes bắt buộc**:

| Nhóm | Workload ví dụ | Mức ảnh hưởng nếu compromise | Đề xuất vị trí |
| --- | --- | --- | --- |
| **Sandbox/untrusted** | Preview PR, runner thực thi code chưa review, fuzzing, user-supplied jobs | Có khả năng chủ động độc hại | Pool/cluster tách biệt; sandboxed runtime khi phù hợp |
| **Shared service** | Web frontend, API thường, worker không có secret đặc biệt | Rủi ro public-facing hoặc lateral movement thông thường | Shared pool với baseline hardening, NetworkPolicy |
| **Restricted data** | PII, finance, dữ liệu có yêu cầu compliance | Lộ dữ liệu hoặc thay đổi giao dịch nghiêm trọng | Dedicated pool có kiểm soát scheduling và IAM |
| **Critical/privileged** | Signing service, secrets broker, control-plane helpers, security tooling | Kiểm soát chuỗi phát hành hoặc đặc quyền hạ tầng | Pool/cluster hoặc hệ thống riêng, đánh giá isolation mạnh hơn |

Độ tin cậy của **workload** và mức bảo đảm của **node** không cùng một thuộc tính:

- Workload chưa tin cậy có thể cần node pool **ít quyền truy cập cloud** nhưng **cách ly mạnh hơn**, không phải node cấu hình kém an toàn.
- Workload critical đòi node có patch/hardening/attestation, monitoring, disk encryption, quyền metadata/storage và cơ chế quản trị nghiêm hơn.
- Một image có chữ ký hợp lệ **không** tự làm workload trở thành đáng tin nếu runtime được cho phép chạy code untrusted hoặc credentials rất mạnh.
- Cùng thuộc tính `prod` không nói rõ sự khác biệt của front-end công khai với signer hoặc database nhạy cảm.

### 3.1. Ma trận placement có thể kiểm chứng

| Workload | Trust tier yêu cầu | Được lên pool nào? | Không được lên pool nào? | Bằng chứng |
| --- | --- | --- | --- | --- |
| Public API | `shared` | `shared` | `restricted` nếu không được phép | Node selector/affinity + thiếu toleration |
| Financial API | `restricted` | `restricted` | `shared` | Hard affinity + taint/toleration + admission |
| PR runner | `untrusted` | `untrusted` | `shared/restricted` | Dedicated nodes/cluster, IAM hạn |
| Signing workload | `critical` | Pool/cluster critical được duyệt | Tất cả pool khác | Cluster/pool identity, KMS IAM, audit |

Không nên thiết kế trust tier chỉ bằng tên pool. **Mỗi tier phải có một bộ bất biến vận hành**: chủ sở hữu, OS/container runtime, admission, metadata/IAM, network egress, CSI và khả năng phát hiện hành vi bất thường.

## 4. Điều khiển vị trí Pod: nodeSelector, affinity và scheduling profile

### 4.1. `nodeSelector`: điều kiện cứng đơn giản

~~~yaml
spec:
  nodeSelector:
    workload.example.com/trust-tier: restricted
~~~

Đây là **đoạn PodSpec**, không phải manifest có thể apply nguyên xi. Scheduler chỉ xem xét node có label khớp tất cả cặp key/value trong `nodeSelector` (nếu không có bypass hoặc cấu hình đặc biệt). Cờ này **không tự chứng minh label là đáng tin**, cũng không hạn quyền Pod khác yêu cầu cùng node.

### 4.2. Required node affinity: ràng buộc bắt buộc

~~~yaml
spec:
  affinity:
    nodeAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        nodeSelectorTerms:
          - matchExpressions:
              - key: workload.example.com/trust-tier
                operator: In
                values:
                  - restricted
~~~

Các `nodeSelectorTerms` khác nhau là **OR**; các `matchExpressions` trong **cùng** term là **AND**. Vì vậy không thêm term “fallback shared” nếu mục tiêu là chỉ chạy restricted. `nodeSelector` và `required nodeAffinity`, nếu dùng đồng thời, đều phải thỏa.

### 4.3. Preferred node affinity: gợi ý mềm, không đủ cho trust boundary

~~~yaml
spec:
  affinity:
    nodeAffinity:
      preferredDuringSchedulingIgnoredDuringExecution:
        - weight: 100
          preference:
            matchExpressions:
              - key: workload.example.com/trust-tier
                operator: In
                values: [restricted]
~~~

`preferred` chỉ tăng điểm node phù hợp; khi không có node restricted, scheduler có thể chọn node khác đáp ứng các ràng buộc còn lại. **Không dùng preferred làm kiểm soát bảo mật duy nhất.**

### 4.4. “IgnoredDuringExecution” có nghĩa gì?

Scheduler kiểm yêu cầu tại thời điểm xếp lịch. Nếu **sau đó** nhãn node thay đổi hoặc node không còn đáp ứng nodeAffinity, Pod đang chạy **không tự động bị evict chỉ vì affinity bị sai** theo semantics `IgnoredDuringExecution`. Muốn bảo đảm liên tục cần:

- Audit node labels/trust state và kiểm `Pod → Node` định kỳ.
- Quy trình cordon/drain/recreate trên pool không còn tin cậy, có phê duyệt.
- Admission, node lifecycle và workload controller xử lý node bị hạ độ tin cậy.

Taints và một số node conditions có thể dẫn đến eviction theo cơ chế riêng; không đánh đồng mọi thay đổi label với `NoExecute`.

## 5. Taints và tolerations: bảo vệ pool khỏi Pod không được phép

### 5.1. Vai trò

**Taint** nằm trên Node: ví dụ `dedicated=restricted:NoSchedule`. Nó nói rằng Pod **không toleration** phù hợp sẽ không được scheduler đặt mới lên node đó. **Toleration** nằm trên Pod: cho phép Pod vượt qua hạn chế taint tương ứng, **không buộc** nó phải chạy trên node có taint.

~~~mermaid
flowchart LR
    P["Sensitive Pod"] --> AF{"Node affinity<br/>restricted?"}
    AF -->|Không| D["Không chọn node"]
    AF -->|Có| T{"Tolerates<br/>dedicated=restricted?"}
    T -->|Không| D
    T -->|Có| R["Eligible restricted nodes<br/>+ xét resource / constraints"]
~~~

**Hai khóa bổ sung nhau:**

- **Affinity/selector hard**: *Pod nhạy cảm chỉ đến đúng pool*.
- **Taint `NoSchedule`**: *Pod thường không vô tình đến pool nhạy cảm*.

Toleration đơn lẻ là **quyền được xét**, không phải danh tính được cấp quyền bởi Kubernetes. Nếu người dùng có quyền tạo Pod và tự thêm toleration, họ có thể xin scheduler xét cả pool restricted, trừ khi RBAC/admission kiểm soát.

### 5.2. Ba hiệu ứng thường gặp

| Effect | Ý nghĩa | Chú ý |
| --- | --- | --- |
| `NoSchedule` | Scheduler không xếp Pod **mới** nếu không có toleration phù hợp | Không tự đuổi Pod đã chạy |
| `PreferNoSchedule` | Scheduler cố tránh, nhưng có thể vẫn xếp | Không phù hợp làm ranh giới trust cứng |
| `NoExecute` | Ngăn scheduling mới và có thể **evict Pod đang chạy** không toleration | Toleration có `tolerationSeconds` ảnh hưởng thời hạn; nguy cơ gián đoạn |

`kubectl taint` node production có thể làm hàng loạt Pod pending/evicted. Lab dưới đây chỉ taint node của cluster `kind` mới tạo.

### 5.3. Ví dụ hard placement kết hợp hai phía

~~~yaml
spec:
  nodeSelector:
    workload.example.com/trust-tier: restricted
  tolerations:
    - key: dedicated
      operator: Equal
      value: restricted
      effect: NoSchedule
~~~

Nếu cả selector và toleration cùng tồn tại, workload **không tự sang shared** khi restricted pool hết capacity. Đó là hành vi **fail closed** mong muốn cho dữ liệu nhạy cảm; xử lý thiếu node bằng mở rộng pool đã duyệt hoặc giải pháp DR tương đương, không bỏ nodeSelector cho Pod chạy tạm.

### 5.4. Một số bypass/ngộ nhận phải đưa vào threat model

- **`spec.nodeName`** đặt trực tiếp tên node có thể bỏ qua scheduler thông thường. `NoSchedule` chỉ là ràng buộc scheduler, không phải lớp xác thực của kubelet. Admission cho tenant nên hạn việc chỉ định nodeName.
- **Custom scheduler** hoặc actor đặc quyền có thể có cơ chế scheduling khác, cần đánh giá quyền `bind` Pod tới Node và policy tương ứng.
- **Tolerations tự đặt** không chứng minh Pod được phép sử dụng pool; cần admission governance.
- **System DaemonSets** và các agent từ cluster/platform có thể xuất hiện trên mọi pool do toleration rộng; cần kiểm các thành phần nền này trong threat model.
- **NoExecute** có thể đuổi Pod thiếu toleration, nhưng không thay thế admission, policy host và node compromise handling.

## 6. Bảo vệ nhãn node dùng cho quyết định trust

### 6.1. Nhãn thông thường và nhãn được bảo vệ

Nếu scheduler tin `workload.example.com/trust-tier=restricted` nhưng kubelet trên node ít tin cậy có thể tự gắn nhãn đó, node bị kiểm soát có thể **giả làm restricted node**.

Kubernetes hỗ trợ **Node authorizer** kết hợp **NodeRestriction admission plugin** để hạn việc kubelet tự chỉnh các nhãn có tiền tố được bảo vệ, ví dụ:

~~~yaml
spec:
  nodeSelector:
    example.com.node-restriction.kubernetes.io/trust-tier: restricted
~~~

Đây là ví dụ về **qualified label key** sử dụng đoạn tên `node-restriction.kubernetes.io/` theo hướng dẫn Kubernetes. Khi NodeRestriction và Node authorizer được bật/cấu hình đúng, kubelet không được tự đặt/sửa nhãn thuộc phạm vi được bảo vệ; nhãn do thành phần quản trị có thẩm quyền cấp sau khi kiểm chứng node.

**Giới hạn:**

- Phải xác minh cấu hình thực tế của control plane và chính sách gán nhãn, không chỉ dùng một key có tên “node-restriction” rồi coi đã an toàn.
- Cluster-admin hoặc principal có quyền thay nhãn Node theo policy vẫn có thể thay đổi chúng; phải audit và giới hạn.
- Protected label chỉ xác thực **nguồn gán nhãn trong giới hạn admission**, không chứng minh firmware, OS, kernel và container runtime chưa bị chiếm.
- Provider-managed node pools có thể cung cấp nhãn pool/instance class; không tự coi mọi label provider là thuộc nhóm NodeRestriction protected.

### 6.2. Quy trình gán trusted label

1. Xác minh node được tạo từ image OS đã chuẩn hóa, đúng node pool/account/subnet, được patch, cấu hình kubelet/runtime và IAM đúng.
2. Chỉ pipeline/control plane/administrator được duyệt mới đặt nhãn trust-tier được bảo vệ.
3. Giám sát sự kiện tạo/sửa/xóa node labels, node registration, certificate rotation và bất thường kubelet API.
4. Khi node không còn đáng tin, thực hiện cordon/eviction/replacement theo incident playbook và **rà soát Pod đã được xếp từ trước**.

### 6.3. Ví dụ cho production mang tính thiết kế, không phải lệnh áp

~~~text
Trusted node label:
  example.com.node-restriction.kubernetes.io/trust-tier=restricted

Trusted node taint:
  dedicated=restricted:NoSchedule

Sensitive Pod requirements:
  required nodeAffinity -> protected trust-tier=restricted
  toleration            -> dedicated=restricted:NoSchedule
  admission             -> deny unauthorized toleration/affinity/nodeName
  runtime               -> non-root, no privilege escalation, no hostPath

Independent verification:
  Pod.status/spec.nodeName -> Node labels/taints -> node inventory
~~~

Trong **lab kind**, ta dùng `lab.example.com/trust-tier` để học scheduling. Nhãn đó **không phải nhãn NodeRestriction được bảo vệ**; không sao chép tên này vào production rồi báo “trusted enforcement”.

## 7. Admission, RBAC và chính sách kiểm tra placement

### 7.1. Taints/labels là tín hiệu scheduling, không phải policy phân quyền đầy đủ

Một developer có quyền tạo Pod trong namespace của mình thường có thể tự điền `nodeSelector`, `affinity` và `tolerations`. Nếu các workload tenant không đáng tin được quyền xin nhãn high-trust và bổ sung toleration, **scheduler không biết vì sao tenant đó không được phép**.

Ranh giới đầy đủ cần kết hợp:

- **RBAC:** ai được tạo/sửa Pod, controller template, Job, DaemonSet, Node, label, taint, Pod binding, runtime class và policy?
- **Admission:** workload nào được chọn node restricted, được toleration `dedicated=restricted` và được chỉ định `nodeName`? Chính sách có xét service account, namespace, owner, artifact và đường approval không?
- **Node inventory:** nhãn/node attestation do bên quản trị đáng tin cấp, không do tự khai báo.
- **Runtime:** node OS/kernel, kubelet, plugin và Pod privileges được khóa đúng mức.
- **Cloud IAM:** node identity, workload identity và quyền chạm tới storage/secrets phân tách theo trust zone.

### 7.2. Chính sách cho nhóm workload restricted

Pseudo-policy sau nêu mục tiêu; **không phải CEL/Kyverno/Gatekeeper YAML có thể apply nguyên xi**:

~~~text
IF workload is classified "restricted":
  REQUIRE trusted protected node-affinity tier = restricted
  REQUIRE exact toleration dedicated=restricted:NoSchedule
  REQUIRE image pinned by digest and verified by release policy
  REQUIRE runAsNonRoot, seccomp RuntimeDefault, no privilege escalation
  DENY privileged, hostPID, hostIPC, hostNetwork, unapproved hostPath
  DENY direct nodeName and unapproved schedulerName

IF workload is not explicitly approved for restricted tier:
  DENY protected node-affinity tier = restricted
  DENY dedicated=restricted tolerations
  DENY nodeName targeting restricted nodes

IF policy cannot evaluate critical trust constraints:
  REJECT production admission (fail closed)
~~~

Nếu tổ chức dùng Pod Security Admission, policy restricted/baseline của Kubernetes **không tự kiểm** business-specific trust-tier, nodeAffinity, tolerations hay nhãn NodeRestriction. Cần admission riêng để enforce những ràng buộc đó. Hạn chế cả quyền sửa Deployment/Job/CronJob templates và tạo Pod trực tiếp để tránh luồng không được kiểm.

### 7.3. Quyền nào có thể phá ranh giới?

| Chủ thể | Quyền cần giới hạn | Rủi ro khi cấp quá rộng |
| --- | --- | --- |
| App developer | `create pods`, sửa Pod template, tolerations và `nodeName` | Đặt Pod trực tiếp vào restricted pool |
| Node operator | `patch/update nodes`, sửa labels/taints | Đổi phân loại trust node |
| Platform controller | Pod `binding`, schedulerName, DaemonSet | Bypass giả định scheduler chuẩn |
| Admission admin | Sửa/disable policy, exclusions | Mở đường cho Pod không đủ điều kiện |
| Cluster admin | Quyền toàn cluster | Có thể vượt mọi trust pool trong cùng control plane |
| Cloud/CSI admin | Instance profile, disk/snapshot, KMS key, storage mounts | Truy cập dữ liệu vượt ranh giới pool |

Đối với admin quyền cao, áp dụng approval, break-glass, MFA và audit độc lập. **Tách cluster** có thể cần thiết nếu threat model không chấp nhận cùng nhóm admin/control plane có thể quản lý hai trust domain.

### 7.4. Admission không thay runtime audit

Admission kiểm object khi được tạo/sửa qua API theo khả năng policy engine. Node labels hoặc trạng thái attestation có thể đổi sau khi Pod đã được đặt; Pod chạy sẵn không tự bị đuổi bởi nodeAffinity. Vì vậy cần kiểm định kỳ **danh sách các Pod → node đã được xếp → nhãn/trạng thái node** và có playbook xử lý node không đạt.

## 8. Những lớp hardening quyết định node pool có đáng tin hay không

Một pool tên `restricted` nhưng chạy host OS lỗi thời, kubelet mở quá nhiều quyền hoặc có DaemonSet privileged không kiểm soát **không tạo được mức bảo đảm mong muốn**.

### 8.1. Bảo vệ node và container runtime

- Quản lý **node OS image** chuẩn hóa, update kernel và container runtime, vá CVE theo mức phơi lộ; tạo node mới từ image đáng tin thay vì sửa tay dài hạn.
- Kiểm secure boot/measured boot/attestation khi hạ tầng có hỗ trợ và threat model yêu cầu. Chỉ dùng `trusted` label sau khi có bằng chứng phù hợp, không tin nhãn tự khai.
- Hạn SSH/interactive admin vào node, bật logs tập trung, runtime detection/EDR và immutable/ephemeral node lifecycle khi phù hợp.
- Bảo vệ kubelet API và credentials; không cấp token node hoặc cloud instance role rộng hơn nhu cầu.
- Kiểm CNI, CSI, container runtime sockets, kube-proxy/ebpf agents và các daemon có quyền host.
- Bật các cơ chế kernel phù hợp: seccomp RuntimeDefault cho Pod, AppArmor/SELinux nếu hỗ trợ, cgroups, user namespaces khi phù hợp; đánh giá tác động hiệu năng/tính tương thích.

### 8.2. Giảm đặc quyền của Pod trên pool restricted

~~~yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  runAsGroup: 10001
  seccompProfile:
    type: RuntimeDefault
containers:
  - name: api
    securityContext:
      readOnlyRootFilesystem: true
      allowPrivilegeEscalation: false
      capabilities:
        drop: ["ALL"]
~~~

Đây là **minh họa cách đặt field trong PodSpec**, không phải manifest hoàn chỉnh. Kiểm các init containers, sidecars và ephemeral containers. Không dùng host network, host PID/IPC, privileged hoặc hostPath cho ứng dụng thường. Nếu một agent phải có quyền rộng, cân nhắc pool hạ tầng riêng hoặc quyền/namespace được kiểm duyệt thay vì cho DaemonSet quyền host trên mọi tier.

### 8.3. Secrets và cloud metadata

Chọn pool restricted không tự hạn chế API cloud:

- **Node instance profile/managed identity** chỉ có quyền bootstrap/kubelet và tài nguyên node thực sự cần; tránh node role có quyền đọc toàn bộ secret hoặc bucket dữ liệu.
- Dùng **workload identity** (service account tương ứng với IAM role được giới hạn theo namespace/identity) khi hệ thống hỗ trợ; không chia một static cloud credential cho cả pool.
- Giảm quyền truy cập cloud metadata endpoint theo cơ chế của provider; không coi NetworkPolicy chuẩn là bảo đảm chặn mọi host-local route.
- Secrets/projected tokens, encryption at rest, key rotation, KMS, registry credentials và CSI mount phải thuộc đúng trust domain.

### 8.4. Storage, network và điều tra

- **PVC/CSI:** bảo đảm data volume restricted chỉ được attach/mount bởi workload được duyệt, có encryption và backup/restore. Node pool label không tự bảo vệ dữ liệu nếu storage backend có quyền chung.
- **NetworkPolicy:** cô lập ingress và egress cho namespace/pods; tránh các luồng lateral movement không cần, nhưng hiểu giới hạn hostNetwork/node traffic và NAT/CNI.
- **Signing/SBOM:** image của restricted workloads cần digest, chữ ký/attestation và cổng scan; chữ ký chứng minh subject được kiểm, không chứng minh node đích an toàn.
- **Runtime monitoring:** quan sát process/network/file access, kubelet, CNI/CSI và API audit; khi node bị chiếm phải coi mọi Pod đang đồng trú là có khả năng bị ảnh hưởng.

### 8.5. Sandboxed runtime hoặc cluster riêng khi nào?

Các giải pháp như **gVisor** hoặc **Kata Containers** (nếu hạ tầng và phiên bản hỗ trợ) có thể bổ sung ranh giới giữa workload với host kernel bằng cơ chế sandbox khác nhau. Chúng vẫn đòi đánh giá attack surface, syscall/IO compatibility, hiệu năng và integration với Kubernetes `RuntimeClass`; không phải “chỉ thêm runtimeClass là hết rủi ro”.

Với **tenant đối kháng**, workload thực thi mã không tin cậy hoặc yêu cầu kiểm toán tách biệt admin/control plane, một cluster/account/project riêng có thể phù hợp hơn pool riêng trong cùng cluster. Việc lựa chọn phải được bảo vệ bằng threat model, không chỉ chi phí vận hành.

## 9. Chọn pool trong vận hành: capacity, availability và upgrade

### 9.1. Khi pool restricted thiếu tài nguyên

Nếu workload khai báo hard node affinity và restricted pool không còn capacity, Pod có thể ở trạng thái `Pending` với sự kiện `FailedScheduling` (chẳng hạn taint không được toleration, selector không match, thiếu CPU/memory hoặc giới hạn topology).

**Không** khắc phục bằng cách:

- Đổi từ `required` sang `preferred`;
- Gỡ `nodeSelector`, xóa taint restricted, thêm fallback shared;
- Thêm toleration `operator: Exists` không giới hạn chỉ để scheduling thành công.

**Cách xử lý:** xác minh scheduler events, resource requests/limits, capacity và trạng thái node; mở rộng pool restricted **cùng mức bảo đảm**, kiểm autoscaler/provider quotas, hoặc áp quy trình giảm tải/DR được duyệt. Nếu giữ Pod Pending để không hạ trust tier, đó là hành vi **fail closed**, nhưng phải có SLO và kế hoạch phục hồi phù hợp.

### 9.2. Autoscaler và pool provenance

Node pool autoscaling không chỉ tăng số node. Node mới phải nhận **đúng**:

1. OS image/node configuration/hardening được phê duyệt;
2. Cloud IAM, network subnet/security group, disk encryption, CSI/CNI phù hợp;
3. Nhãn trust do controller đáng tin cấp và taint bảo vệ pool;
4. Kubelet/bootstrap credentials, audit/monitoring;
5. Khả năng nhận đúng workload dưới admission policy và không cho untrusted workloads đồng trú.

Với cluster autoscaler/Karpenter hoặc dịch vụ managed node pool, cấu hình template/NodePool phải phù hợp với ràng buộc Pod; **cơ chế provisioner có thể khác nhau**, nên kiểm tài liệu và phiên bản vận hành thực. Nếu bootstrap thiếu taint, có thể có cửa sổ Pod không phù hợp được xếp; hãy kiểm việc taint/label được áp trước khi node sẵn sàng cho workload.

### 9.3. Upgrade/eviction và tính sẵn sàng

- Duy trì ít nhất số node phù hợp cho replica, vùng lỗi và yêu cầu bảo đảm; tránh một pool critical chỉ có một node nhưng giả định HA.
- Dùng `PodDisruptionBudget`, readiness probes, topology spread/anti-affinity cho **availability**, không nhầm chúng với rào chắn trust.
- Chỉ drain/replace restricted nodes theo change/incident plan; chú ý daemon workloads và local storage.
- Kiểm lại nhãn taint, admission, runtime và quyền node khi nâng Kubernetes/container runtime/CNI/CSI.
- Chú ý workload dùng `requiredDuringSchedulingIgnoredDuringExecution` sẽ không tự rời node bị thay label; cần điều phối remediations.

### 9.4. Topology spread có vai trò gì?

Đặt replica ở các node/zone khác nhau có thể giảm tác động mất một node. Nhưng `topologySpreadConstraints` **không thay thế** nodeAffinity trust-tier. Một số lựa chọn `whenUnsatisfiable: ScheduleAnyway` chỉ là gợi ý, còn `DoNotSchedule` là ràng buộc availability; cả hai phải đi cùng yêu cầu pool cứng. Nếu chỉ pool restricted có một zone, việc thêm quy tắc phân bố quá chặt có thể làm Pod Pending.

## 10. Ví dụ Deployment cho workload restricted

Mẫu sau minh họa **ý đồ policy**, không deploy được nguyên xi khi chưa thay image digest, namespace, resource sizing, labels và cấu hình của hệ thống thật:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: billing-api
  namespace: finance
  labels:
    app: billing-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: billing-api
  template:
    metadata:
      labels:
        app: billing-api
    spec:
      automountServiceAccountToken: false
      nodeSelector:
        example.com.node-restriction.kubernetes.io/trust-tier: restricted
      tolerations:
        - key: dedicated
          operator: Equal
          value: restricted
          effect: NoSchedule
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.invalid/finance/billing-api@sha256:<APPROVED_DIGEST>
          ports:
            - name: http
              containerPort: 8080
          securityContext:
            readOnlyRootFilesystem: true
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              memory: 512Mi
          volumeMounts:
            - name: work
              mountPath: /tmp
      volumes:
        - name: work
          emptyDir:
            medium: Memory
            sizeLimit: 32Mi
~~~

**Ý nghĩa từng lớp:**

- **Placement:** protected label buộc restricted pool, toleration cho phép scheduler vượt taint restricted.
- **SecurityContext:** giảm đặc quyền Linux, rootfs chỉ đọc; writable `/tmp` chỉ là volume giới hạn.
- **Artifact:** image theo digest, phải được scan, ký và verify trước khi deploy; nếu multi-platform, xác minh index/leaf phù hợp.
- **Credentials:** không tự mount service account token vì workload demo không cần Kubernetes API; ở hệ thống thật, cấp tài khoản/identity chỉ nếu cần.

**Chưa bao gồm nhưng production bắt buộc đánh giá:** NetworkPolicy, Pod Security Admission/exception, KMS/IAM, TLS, workload identity, readiness/liveness, PDB, topology spread, logging và runtime detection. Không nên copy trực tiếp `namespace: finance` hoặc placeholder digest lên cluster thật.

### 10.1. Có nên dùng nodeSelector và taint/toleration cùng nhau?

**Có, cho use case phân vùng trust:** nodeSelector/required affinity buộc *workload nhạy cảm đi đúng nơi*; taint cản *workload không phù hợp đi vào nơi đó*. Admission kiểm **ai được khai báo những trường này**. Đây không phải duplicate không cần thiết mà là kiểm soát hai chiều.

### 10.2. Vì sao không chỉ đặt label trên namespace?

Một namespace tên `finance` không khiến scheduler tự hiểu nên chọn node restricted. Namespace labels hữu ích cho admission và RBAC, nhưng placement thực tế vẫn cần nodeSelector/affinity hoặc cấu hình scheduler/provisioner tương đương có enforcement và bằng chứng. Kubernetes NetworkPolicy cũng chủ yếu là kiểm traffic, không điều phối Node.

## 11. Lab A — kiểm toán node pool bằng lệnh đọc-only

**Mục tiêu:** Phân biệt claim “Pod đang ở pool restricted” với bằng chứng **Pod được gán node nào, node đó mang nhãn/taint gì, và workload đang khai báo hard scheduling hay chỉ preferred**. Lab này không thay node/Pod.

**Điều kiện:** `kubectl` được phép đọc Pod/Node trong namespace/cluster **được ủy quyền**. Nếu không có quyền cluster-scope để đọc Node, yêu cầu báo cáo xuất từ platform team; không xin quyền admin chỉ để học bài.

### Bước 1. Xem cluster context trước mọi thao tác

~~~bash
kubectl config current-context
kubectl auth can-i list nodes
kubectl auth can-i list pods --all-namespaces
~~~

Chỉ tiếp tục trên cluster bạn được cấp phép. Với quyền hạn chế, thay `-A` bằng `-n` cho namespace được cấp, và ghi rõ phạm vi chưa quan sát để tránh báo cáo quá mức.

### Bước 2. Inventory node labels và taints

~~~bash
kubectl get nodes --show-labels
kubectl get nodes -o wide

# In những field phù hợp cho kiểm placement; không chỉnh Node.
kubectl get nodes -o json |
  jq -r '
    .items[] |
    [
      .metadata.name,
      (.spec.providerID // "-"),
      (.metadata.labels["workload.example.com/trust-tier"] // "-"),
      (.metadata.labels["example.com.node-restriction.kubernetes.io/trust-tier"] // "-"),
      ([.spec.taints[]? | (.key + "=" + (.value // "") + ":" + .effect)] | join(",")),
      ([.status.conditions[]? | select(.type == "Ready") | .status] | first // "-")
    ] | @tsv
  '
~~~

**Cách đọc:** Bảng cho biết trạng thái **tự khai** của Node. Không kết luận label protected đã thật sự được NodeRestriction bảo vệ nếu chưa kiểm policy control plane và nguồn cấp label. Tránh đăng công khai `providerID`/node identity/labels nội bộ nếu chúng nhạy cảm.

### Bước 3. Đối chiếu Pod, nodeName và ràng buộc placement

~~~bash
NS="security-sandbox"

kubectl get pods -n "$NS" -o wide

kubectl get pods -n "$NS" -o json |
  jq -r '
    .items[] |
    [
      .metadata.name,
      (.spec.nodeName // "UNSCHEDULED"),
      (.metadata.labels.app // "-"),
      ((.spec.nodeSelector // {}) | tostring),
      ((.spec.affinity.nodeAffinity.requiredDuringSchedulingIgnoredDuringExecution // {}) | tostring),
      ([.spec.tolerations[]? | (.key // "") + ":" + (.effect // "")] | join(","))
    ] | @tsv
  '
~~~

**Kỳ vọng:** Với Pod nhạy cảm đang Running, kiểm `spec.nodeName` và Node tương ứng có đủ hard labels/toleration; nếu không có quyền đọc Node, kết luận là **chưa xác minh được node tier**. Nếu Pod Pending, kiểm sự kiện `FailedScheduling` trước khi sửa policy.

### Bước 4. Kiểm một Pod cụ thể và sự kiện scheduling

~~~bash
NS="security-sandbox"
POD="example-sensitive-pod"

# Thay POD bằng tên có thật mà bạn được quyền xem:
kubectl get pod -n "$NS" "$POD" -o yaml
kubectl describe pod -n "$NS" "$POD"

NODE="$(kubectl get pod -n "$NS" "$POD" \
  -o jsonpath='{.spec.nodeName}')"
if [ -n "$NODE" ]; then
  kubectl get node "$NODE" --show-labels
  kubectl describe node "$NODE"
else
  echo "Pod chua duoc xep lich; xem Events"
fi
~~~

**Kiểm chứng thành công:** Có thể trình bày *tên node → nhãn đáng tin do platform cấp → taint → ràng buộc hard của Pod → lý do Pod đáp ứng*. Nếu chỉ thấy `preferred` hoặc toleration, **không** coi là chứng minh placement restricted.

## 12. Lab B — dựng hai node pool trên cluster `kind` tạm thời

**Mục tiêu:** Học scheduler semantics mà **không sửa Node trên cluster thật**:

- Worker 1 được gán nhãn `restricted` và taint `dedicated=restricted:NoSchedule`.
- Worker 2 được gán nhãn `shared`, không có taint dành riêng.
- Pod `sensitive` yêu cầu restricted **và có** toleration nên được scheduler đặt lên worker 1.
- Pod `web` yêu cầu shared nên được đặt lên worker 2.
- Pod `unauthorized` yêu cầu restricted **nhưng không có** toleration nên phải `Pending`.

**Điều kiện:** Docker hoặc container engine được `kind` hỗ trợ, công cụ `kind`, `kubectl`, shell Bash/WSL/Linux/macOS, khả năng tải Kubernetes node image và `busybox:1.36`. Máy local có tài nguyên cho một control-plane node và hai worker containers. Đây chỉ là mô phỏng **pool bằng label/taint**, không phải node group độc lập về hạ tầng, không tạo NodeRestriction-protected trust.

### Bước 1. Tạo cấu hình cluster ba node

~~~bash
set -euo pipefail
LAB_NAME="trust-pools-lab"
CTX="kind-$LAB_NAME"

# Không đè cluster trùng tên dù nó là cluster thử nghiệm của người khác.
if kind get clusters | grep -Fxq "$LAB_NAME"; then
  echo "STOP: cluster $LAB_NAME đã tồn tại; dùng tên khác" >&2
  exit 1
fi

mkdir -p "$HOME/node-trust-lab"
cd "$HOME/node-trust-lab"

cat > kind.yaml <<'YAML'
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
nodes:
  - role: control-plane
  - role: worker
  - role: worker
YAML

kind create cluster --name "$LAB_NAME" --config kind.yaml
kubectl --context "$CTX" get nodes -o wide
~~~

**Kỳ vọng:** Cluster thử nghiệm có các Node `trust-pools-lab-control-plane`, `trust-pools-lab-worker` và `trust-pools-lab-worker2`. Nếu tên Node khác do phiên bản/runtime, **kiểm lại danh sách** trước khi dùng lệnh label/taint, không sao chép tên node production.

**An toàn:** `kind create cluster` có thể đổi kubeconfig current context. Tất cả lệnh Kubernetes sau đây dùng **`--context "$CTX"`** để tránh tác động nhầm cluster khác. Không thực hiện các thao tác này nếu `kubectl --context "$CTX" get nodes` không cho thấy đúng cluster do bạn vừa tạo.

### Bước 2. Gắn nhãn và taint **chỉ trên kind workers**

~~~bash
CTX="kind-trust-pools-lab"
HIGH_NODE="trust-pools-lab-worker"
SHARED_NODE="trust-pools-lab-worker2"

# Kiểm chắc cả hai node thuộc đúng cluster local.
kubectl --context "$CTX" get node "$HIGH_NODE" "$SHARED_NODE"

# Label lab.example.com/trust-tier KHÔNG là nhãn bảo mật được bảo vệ.
kubectl --context "$CTX" label node "$HIGH_NODE" \
  lab.example.com/trust-tier=restricted

kubectl --context "$CTX" label node "$SHARED_NODE" \
  lab.example.com/trust-tier=shared

kubectl --context "$CTX" taint node "$HIGH_NODE" \
  dedicated=restricted:NoSchedule

kubectl --context "$CTX" get nodes -L lab.example.com/trust-tier
kubectl --context "$CTX" describe node "$HIGH_NODE"
~~~

**Kỳ vọng:** Node restricted có label `trust-tier=restricted` và taint `dedicated=restricted:NoSchedule`. Node shared có label `trust-tier=shared`. Ta không gắn nhãn restricted lên control plane.

**Đây không phải chính sách bảo mật production:** người học đang dùng tài khoản quản trị trong cluster tạm để thay nhãn/taint. Production cần **Node authorizer/NodeRestriction, protected labels, admission** và kiểm nguồn gán nhãn độc lập.

### Bước 3. Tạo namespace lab và ba Pod đơn giản

~~~bash
cat > workloads.yaml <<'YAML'
apiVersion: v1
kind: Namespace
metadata:
  name: trust-lab
  labels:
    owner: trust-pools-lab
---
apiVersion: v1
kind: Pod
metadata:
  name: sensitive
  namespace: trust-lab
  labels:
    app: sensitive
spec:
  automountServiceAccountToken: false
  nodeSelector:
    lab.example.com/trust-tier: restricted
  tolerations:
    - key: dedicated
      operator: Equal
      value: restricted
      effect: NoSchedule
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        readOnlyRootFilesystem: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
---
apiVersion: v1
kind: Pod
metadata:
  name: web
  namespace: trust-lab
  labels:
    app: web
spec:
  automountServiceAccountToken: false
  nodeSelector:
    lab.example.com/trust-tier: shared
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        readOnlyRootFilesystem: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
---
apiVersion: v1
kind: Pod
metadata:
  name: unauthorized
  namespace: trust-lab
  labels:
    app: unauthorized
spec:
  automountServiceAccountToken: false
  nodeSelector:
    lab.example.com/trust-tier: restricted
  # CỐ Ý không có toleration dedicated=restricted:NoSchedule.
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        readOnlyRootFilesystem: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
YAML

CTX="kind-trust-pools-lab"
kubectl --context "$CTX" apply --dry-run=client -f workloads.yaml
kubectl --context "$CTX" apply -f workloads.yaml

kubectl --context "$CTX" -n trust-lab wait \
  --for=condition=Ready pod/sensitive --timeout=180s
kubectl --context "$CTX" -n trust-lab wait \
  --for=condition=Ready pod/web --timeout=180s
~~~

**Kỳ vọng:** Pod `sensitive` và `web` Ready, `unauthorized` Pending. Pod Pending ở đây là **kết quả chủ đích**, không phải cần thêm toleration để chữa. Nếu `sensitive` không Ready vì image pull/network/capacity, đọc Events trước khi kết luận chính sách đã có tác dụng.

### Bước 4. Kiểm tra kết quả placement và lý do từ chối

~~~bash
CTX="kind-trust-pools-lab"
kubectl --context "$CTX" -n trust-lab get pods -o wide

kubectl --context "$CTX" -n trust-lab get pods -o json |
  jq -r '
    .items[] |
    [
      .metadata.name,
      (.status.phase // "-"),
      (.spec.nodeName // "UNSCHEDULED"),
      ((.spec.nodeSelector // {}) | tostring),
      ([.spec.tolerations[]? |
        (.key // "") + ":" + (.effect // "")] | join(","))
    ] | @tsv
  '

kubectl --context "$CTX" -n trust-lab describe pod unauthorized
~~~

**Giải thích:**

- `sensitive` cần node label restricted **và** toleration taint nên được chọn worker restricted.
- `web` cần label shared; không cần toleration restricted, nên nằm trên worker shared.
- `unauthorized` **có nodeSelector restricted nhưng không có toleration**, nên scheduler không chọn được worker restricted. Events thường ghi `FailedScheduling` và taint không được toleration.

Nếu cả ba Pod bị Pending do node NotReady/không pull image, lab **chưa chứng minh** taint hay affinity. Phải xác minh các đường thành công và failure reason phù hợp. Nếu `unauthorized` được xếp, xem có Node restricted khác **không có taint**, xem label cấu hình, schedulerName hay cơ chế bypass.

### Bước 5. Negative test theo đúng điều kiện chặn

~~~bash
CTX="kind-trust-pools-lab"

# Chỉ đọc trạng thái, không phải lệnh làm Pending.
UNAUTH_NODE="$(kubectl --context "$CTX" -n trust-lab \
  get pod unauthorized -o jsonpath='{.spec.nodeName}')"

if [ -n "$UNAUTH_NODE" ]; then
  echo "FAIL: unauthorized đã được xếp lên $UNAUTH_NODE" >&2
  exit 1
fi

echo "PASS: unauthorized chưa được bind tới node nào"

SENSITIVE_NODE="$(kubectl --context "$CTX" -n trust-lab \
  get pod sensitive -o jsonpath='{.spec.nodeName}')"
WEB_NODE="$(kubectl --context "$CTX" -n trust-lab \
  get pod web -o jsonpath='{.spec.nodeName}')"

test "$SENSITIVE_NODE" = "trust-pools-lab-worker" || {
  echo "FAIL: sensitive không ở worker restricted" >&2
  exit 1
}
test "$WEB_NODE" = "trust-pools-lab-worker2" || {
  echo "FAIL: web không ở worker shared" >&2
  exit 1
}

echo "PASS: sensitive restricted; web shared; unauthorized Pending"
~~~

**Không đánh đồng pending với security PASS nếu Events là image pull, thiếu CPU hoặc pod admission:** đối chiếu `describe pod unauthorized` và trạng thái hai Pod còn lại. **Không** dùng `nodeName` để “ép” Pod unauthorized lên node restricted, vì điều đó cố ý bỏ qua scheduler và làm sai mục đích lab.

### Bước 6. Dọn riêng cluster lab

~~~bash
# Chỉ xóa cluster kind có tên vừa tạo ở Bước 1.
# Không xóa cluster hoặc Node nào khác.
kind delete cluster --name trust-pools-lab
~~~

Nếu muốn làm Lab C, **chưa chạy Bước 6**. Chuyển sang phần tiếp theo rồi xóa cluster sau khi hoàn thành. Không dùng `kubectl delete nodes` để dọn bài tập: Node kind được xóa cùng cluster khi chạy lệnh kind.

## 13. Lab C — quan sát nhãn thay đổi sau scheduling

**Mục tiêu:** Tự chứng minh `requiredDuringSchedulingIgnoredDuringExecution` và cả ràng buộc vị trí cứng chỉ kiểm khi scheduling: **Pod đang chạy không tự rời node chỉ vì nhãn placement bị xóa**. Sau đó chứng minh Pod mới không còn được xếp khi không có node match.

**Yêu cầu:** Cluster `kind` Lab B còn chạy, hai Pod `sensitive`/`web` Ready, `unauthorized` Pending; người học chỉ thay **nhãn Node trong kind**. Không áp các lệnh này vào node cloud hoặc production.

### Bước 1. Xác nhận đúng cluster và trạng thái ban đầu

~~~bash
CTX="kind-trust-pools-lab"
HIGH_NODE="trust-pools-lab-worker"

kubectl --context "$CTX" get node "$HIGH_NODE" \
  -L lab.example.com/trust-tier
kubectl --context "$CTX" -n trust-lab get pods -o wide
~~~

Nếu context không có hoặc node khác tên, **dừng**, không thử với node khác. Đảm bảo `sensitive` đã lên worker restricted trước khi tháo nhãn.

### Bước 2. Gỡ nhãn restricted khỏi **node kind duy nhất**

~~~bash
# XÓA NHÃN CHỈ TRÊN NODE kind LOCAL.
kubectl --context "$CTX" label node "$HIGH_NODE" \
  lab.example.com/trust-tier-

kubectl --context "$CTX" get node "$HIGH_NODE" \
  -L lab.example.com/trust-tier
kubectl --context "$CTX" -n trust-lab get pod sensitive -o wide
~~~

**Kỳ vọng:** Pod `sensitive` vẫn ở worker cũ và có thể tiếp tục Running, bởi thay nhãn **không tự evict Pod đã chạy** theo semantics `IgnoredDuringExecution`. Đây là rủi ro nếu tin rằng chỉ cần thay label là workload nhạy cảm tự rời node không đáng tin.

### Bước 3. Tạo Pod mới cần restricted tier

~~~bash
cat > new-sensitive.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: sensitive-new
  namespace: trust-lab
spec:
  automountServiceAccountToken: false
  nodeSelector:
    lab.example.com/trust-tier: restricted
  tolerations:
    - key: dedicated
      operator: Equal
      value: restricted
      effect: NoSchedule
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        readOnlyRootFilesystem: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
YAML

kubectl --context "$CTX" apply -f new-sensitive.yaml
kubectl --context "$CTX" -n trust-lab get pod sensitive-new -o wide
kubectl --context "$CTX" -n trust-lab describe pod sensitive-new
~~~

**Kỳ vọng:** `sensitive-new` Pending vì **không node nào còn nhãn restricted**, dù Pod có toleration đúng. Đây là cách hiểu “toleration không tự thu hút Pod tới tainted node”.

### Bước 4. Khôi phục nhãn kind để lịch mới có thể được xếp

~~~bash
kubectl --context "$CTX" label node "$HIGH_NODE" \
  lab.example.com/trust-tier=restricted

kubectl --context "$CTX" -n trust-lab wait \
  --for=condition=Ready pod/sensitive-new --timeout=180s

kubectl --context "$CTX" -n trust-lab get pods -o wide
~~~

**Kỳ vọng:** `sensitive-new` sau đó được xếp lên worker restricted. Nếu lỗi image pull hoặc thiếu resources, xem Events; không mở placement sang shared để làm test PASS.

**Lưu ý bảo mật:** Trên node production vừa bị phát hiện không đáng tin, **không** phục hồi nhãn trusted chỉ để Pod tiếp tục chạy. Kịch bản kind chỉ nhằm chứng minh scheduler semantics. Incident thật phải kiểm chứng/quarantine/rebuild node theo playbook.

### Bước 5. Dọn toàn bộ bài tập

~~~bash
# CHỈ thao tác trên cluster kind mà chính bạn đã tạo.
kind delete cluster --name trust-pools-lab
~~~

Nếu muốn kiểm tra sau dọn, có thể chạy `kind get clusters`; không xóa những cluster khác. File `kind.yaml`/`workloads.yaml`/`new-sensitive.yaml` ở thư mục lab chỉ chứa dữ liệu giả, có thể giữ để học hoặc xóa sau khi xác nhận đúng đường dẫn.

### Tóm tắt kết quả ba lab

| Lab | Điều chứng minh | Điều chưa chứng minh |
| --- | --- | --- |
| **A: read-only audit** | Pod được gán node nào và node/policy khai báo gì | Node label có thật sự do nguồn tin cậy gán hay không |
| **B: taint + selector** | Pod có điều kiện đúng được xếp; thiếu toleration bị Pending | Node pool là ranh giới bảo mật chống cluster-admin/node compromise |
| **C: label đổi sau scheduling** | Pod đã chạy không tự evict; Pod mới bị cản nếu thiếu nhãn | Production phải xử lý compromised node bằng label đơn thuần |

## 14. Các quyết định kiến trúc cần chốt trước khi dùng node pool làm ranh giới

### 14.1. Pool riêng hay cluster riêng?

| Tiêu chí | Shared pool cùng cluster | Dedicated pool cùng cluster | Cluster/account tách biệt |
| --- | --- | --- | --- |
| Đồng trú trên node | Nhiều loại Pod cùng host | Có thể tránh đồng trú với tier khác | Không chia sẻ node/cluster theo thiết kế |
| Kubernetes control plane | Chung | Chung | Có thể tách control plane và admin scope |
| Phân quyền tenant | Cần RBAC/admission rất chặt | Vẫn cần RBAC/admission và protected labels | Vẫn cần IAM/RBAC, nhưng blast radius có thể nhỏ hơn |
| CNI/CSI và services nền | Có khả năng dùng chung | Có thể vẫn dùng chung DaemonSets/backends | Có thể tách hoặc vẫn chia sẻ hạ tầng bên ngoài |
| Chi phí/độ phức tạp | Thường thấp hơn | Trung bình | Thường cao và tăng vận hành |
| Tình huống phù hợp | App cùng trust domain | Dữ liệu/đặc quyền khác nhau nhưng cùng admin domain được chấp nhận | Tenant đối kháng hoặc yêu cầu tách trust/control-plane rõ |

Chọn phương án theo **đối thủ và mục tiêu bảo vệ**, không chỉ ngân sách. Nếu một tenant không đáng tin có thể dùng Pod với hostPath/privileged, cluster-admin hoặc kubelet credentials, không thể dùng node pool label đơn thuần để khẳng định isolation mạnh.

### 14.2. Sự khác biệt của sandboxed runtime

Trong một số môi trường, có thể dùng **RuntimeClass** để chọn sandboxed runtime trên node hỗ trợ, giúp hạn bề mặt shared kernel. Nhưng RuntimeClass không tự thay thế:

- Node pool/cluster provenance và quyền admin;
- Secrets/workload identity/egress;
- Admission kiểm workload nào được chọn runtime nào;
- Kiểm định khả năng tương thích syscall, device, network và volumes;
- Bản vá runtime và sự kiện host compromise.

Ví dụ:

~~~yaml
spec:
  runtimeClassName: sandboxed
  nodeSelector:
    workload.example.com/trust-tier: untrusted
~~~

Đây chỉ là đoạn PodSpec: `sandboxed` phải là RuntimeClass có thật với handler, node placement và runtime phù hợp. Một tên RuntimeClass tùy ý không tự triển khai sandbox hoặc microVM.

### 14.3. Chiến lược hợp lý cho CI runner

CI build từ code chưa được review nên thường là **đầu vào không tin cậy**. Đừng đặt runner này trên cùng node với pipeline ký release, registry admin hoặc service quản lý secrets.

Mô hình tốt hơn:

1. **Untrusted build pool/cluster:** short-lived workers, không có quyền Sign production, token scopes hạn và egress cần thiết.
2. **Trusted release pool/cluster:** nhận artifact digest đã build/quét, xác minh provenance và approval; dùng signing identity tách biệt.
3. **Node/registry isolation:** tách cache có thể bị đầu độc, Docker socket, volume và identity; không chia sẻ writable build cache giữa nhiều trust tiers nếu không có integrity policy.

Node pool chỉ góp phần phân tách. Bảo mật release vẫn phụ thuộc image digest/signatures, CI identity, IAM và cách artifact được promote.

### 14.4. Đường quản trị và DaemonSet xuyên pool

Cần inventory các thành phần đặc quyền xuất hiện trên cả shared và restricted:

- CNI node agent, CSI node plugin, kube-proxy/eBPF agent;
- Logging, monitoring, security agents;
- Node-local DNS, host network services và cloud metadata;
- Automation có quyền `kubectl exec`/`attach`, patch Pod/Node, đọc Secrets.

Nếu một DaemonSet có host mounts và service account/daemon credentials rất mạnh chạy trên mọi node, compromise của agent hoặc image của nó có thể vượt qua phân vùng workload. Đánh giá image ký/scan, RBAC, admission exception, node access, token rotation và logging cho các daemon này như hạ tầng quan trọng.

## 15. Kiểm tra liên tục sau khi workload đã chạy

### 15.1. Chỉ so manifest với nodeSelector là chưa đủ

Một manifest có hard `nodeAffinity` đẹp chưa chứng minh runtime placement phù hợp. Cần đo:

1. Deployment/Job/Pod template đang áp dụng có nodeSelector/affinity **bắt buộc**, không phải preferred?
2. Pod đang chạy có `spec.nodeName` nào, Node đó có nhãn protected đúng do platform cấp?
3. Node còn đúng OS/runtime/patch/attestation và pool lifecycle không?
4. Taints có được áp, có tolerations wildcard hoặc policy nào làm mở rộng quyền không?
5. Scheduler event hoặc override `nodeName`/`schedulerName` có phá giả định không?
6. Pod có đang dùng node khác sau node recycling/autoscaling và vẫn đáp ứng yêu cầu không?

### 15.2. Lệnh kiểm một workload nhạy cảm (chỉ đọc)

~~~bash
NS="finance"
APP="billing-api"

kubectl get deployment -n "$NS" "$APP" -o yaml
kubectl get pods -n "$NS" -l app="$APP" -o wide

# Kiểm node của từng Pod; tránh tự tin chỉ nhờ tên node.
kubectl get pods -n "$NS" -l app="$APP" -o json |
  jq -r '
    .items[] |
    [
      .metadata.name,
      (.status.phase // "-"),
      (.spec.nodeName // "UNSCHEDULED"),
      ((.spec.nodeSelector // {}) | tostring)
    ] | @tsv
  '

# Chỉ với tên Node đã được xác nhận trong phạm vi được cấp:
NODE="APPROVED_NODE_NAME"
kubectl get node "$NODE" -o json |
  jq -r '
    {
      name: .metadata.name,
      protectedTier:
        (.metadata.labels[
          "example.com.node-restriction.kubernetes.io/trust-tier"
        ] // "MISSING"),
      taints: (.spec.taints // []),
      ready: ([.status.conditions[]?
        | select(.type=="Ready") | .status] | first // "-")
    }
  '
~~~

**Kết luận hợp lệ:** Nếu nhãn Node đúng nhưng chưa kiểm NodeRestriction, nguồn cấp label và policy provisioning, báo **“placement quan sát đúng theo labels, trust provenance chưa xác minh”**. Không coi lệnh `kubectl get node` tự đủ cho chứng nhận isolation.

### 15.3. Kiểm dấu hiệu sai lệch theo thời gian

| Tín hiệu | Ý nghĩa có thể có | Phản ứng |
| --- | --- | --- |
| Pod restricted có nodeName trên shared node | Bypass scheduler, nhãn bị đổi, policy lỗi | Điều tra ngay; giữ bằng chứng; giảm blast radius |
| Pod có toleration wildcard `operator: Exists` | Có thể vào nhiều tainted pools | Review admission và danh sách workload được phép |
| Node mất nhãn protected sau khi Pod đã chạy | Trust state đổi nhưng Pod chưa bị evict | Quarantine/replace theo playbook, kiểm Pod co-residency |
| Pending/FailedScheduling tăng | Pool thiếu capacity, taint/selector conflict | Autoscale cùng tier, sửa policy có kiểm soát |
| Node mới thiếu taint trong bootstrap | Cửa sổ scheduling không đúng domain | Kiểm provisioner template, ngăn node Ready sớm |
| Cloud IAM/node credentials đổi đột ngột | Có thể vượt ranh giới qua API | Audit IAM, rotate và kiểm privilege |
| Privileged DaemonSet xuất hiện trên restricted node | Bề mặt host attack tăng | Kiểm owner, chữ ký image, scope, exceptions |
| Kết nối mạng trái flow giữa tiers | Lateral movement hoặc NetworkPolicy chưa đủ | CNI logs, ứng dụng auth, incident triage |

### 15.4. SLO và policy exception

Nên đo **tỷ lệ Pod nhạy cảm đang chạy trên node đã xác minh**, thời gian node patch/replace, số Pod Pending do thiếu capacity, tỷ lệ node pass bootstrap policy, số exception và thời hạn của chúng. Nếu ngoại lệ placement phải được duyệt vì sự cố, ghi owner, lý do, phạm vi, thời hạn, biện pháp bù và phương án trở về trust tier ban đầu.

Tránh “ngoại lệ vĩnh viễn” kiểu bỏ ràng buộc hard vì một lần autoscaler chậm. Điều này biến trust pool thành lựa chọn ưu tiên hiệu năng thay vì một kiểm soát.

## 16. Ứng phó khi node pool hoặc node bị nghi không đáng tin

**Tình huống A:** Hệ thống phát hiện kubelet/node credential bất thường trên worker trong pool restricted.

1. **Triage:** xác định Node, pool, Pod đang và đã từng đồng trú, image digests, service accounts, host mounts, secrets, PV/CSI mounts và thời gian nghi compromise.
2. **Bảo toàn bằng chứng:** API audit, kubelet/container runtime/CNI/CSI logs, node telemetry, events và nguồn gốc Node labels/taints; làm theo yêu cầu forensics, tránh xóa nguồn chứng cứ tùy tiện.
3. **Ngăn đặt Pod mới:** có thể `cordon` hoặc cách ly node theo playbook của SRE/Security sau khi đánh giá tác động; đây là **thao tác production có gián đoạn**, không tự chạy như một lab.
4. **Đánh giá co-residency và lateral movement:** xem service account tokens, cloud IAM, credentials, registry access, storage attachments, network flows và agent đặc quyền trên node.
5. **Cách ly quyền bị nghi:** rotate/revoke kubelet/node/cloud credentials và workload secrets phù hợp, hạn egress, tách backend storage nếu cần.
6. **Khôi phục:** ưu tiên **reprovision node từ trusted OS image/pool template**, xác minh attestation/hardening, rồi reschedule workload từ image digest đã được quét/ký; không chỉ gán lại `trust-tier=restricted` lên node đang nghi bị chiếm.
7. **Kiểm chứng:** admission từ chối unauthorized workloads, labels protected, taints, IAM, CNI/CSI, PodSecurity và positive/negative placement tests hoạt động.
8. **Đóng sự cố:** lưu phạm vi, quyết định xử lý dữ liệu/keys, nguyên nhân gốc, thay đổi provisioning/monitoring và bài học vận hành.

**Tình huống B:** Trong bản nâng cấp, node restricted bị thay nhãn và một Pod cũ vẫn chạy ở đó. Đó không phải scheduler “không tuân thủ”: `IgnoredDuringExecution` không tự evict. Cần chính sách giám sát trust drift và cơ chế tái bố trí/replace an toàn, không tin cập nhật label là đủ.

**Tình huống C:** Cluster thiếu restricted nodes, một nhóm thêm fallback shared vì áp lực SLA. Đây là quyết định hạ mức cô lập phải được đánh giá như **security exception/incident**, không chỉ một thay đổi `values.yaml` nhỏ. Có thể cần chọn giữa trì hoãn workload, DR ở pool tương đương và thay đổi mức dịch vụ có phê duyệt, chứ không tự thả lỏng.

## 17. Checklist trước khi phê duyệt trust-tier node pool

| Nhóm | Câu hỏi kiểm tra | Minh chứng PASS |
| --- | --- | --- |
| Threat model | Pool nhằm ngăn kiểu đồng trú/đối thủ nào? | Phân tích rủi ro và owner |
| Placement | Workload nhạy cảm có `nodeSelector`/`required nodeAffinity` không? | YAML template và runtime Pod→Node |
| Taints | Pool restricted dùng `NoSchedule` hoặc policy tương đương? | Node taints và scheduling negative test |
| Tolerations | Ai được đặt toleration restricted? Có wildcard? | Admission/RBAC và audit |
| Protected labels | Node authorizer/NodeRestriction đã được cấu hình và kiểm chưa? | Control-plane config + label provenance |
| Scheduler bypass | Có kiểm `nodeName`/`schedulerName`/Pod binding? | Admission tests/role review |
| Hard vs soft | Có fallback shared hoặc preferred làm kiểm soát duy nhất? | Negative manifests và policy review |
| Workload hardening | Non-root, no privilege escalation, seccomp, capabilities, host restrictions? | Pod Security/admission và runtime checks |
| Node assurance | OS image, kernel/runtime patch, bootstrap, attestation theo nhu cầu? | Node lifecycle/verification record |
| Node IAM | Cloud instance role, metadata, workload identity tách tier? | IAM policy, audit, negative access tests |
| Network | Có NetworkPolicy ingress/egress và kiểm đường giữa tiers? | CNI flow tests, network matrix |
| Storage | CSI/PVC, host mounts, secrets và keys tách quyền? | Storage/IAM review, mount inventory |
| DaemonSets | Agents đặc quyền có xuất hiện trên mọi pool? | DaemonSet inventory, signed images |
| Supply chain | Image digest được quét, SBOM và chữ ký? | Release attestation + admission evidence |
| Capacity | Autoscaler tạo node cùng trust profile, không fallback? | Node bootstrap tests, Pending alerts |
| Availability | Có PDB, capacity theo zone/node, kế hoạch upgrade? | SLO/HA tests, maintenance plan |
| Monitoring | Có cảnh báo node label drift và Pod placement sai? | SIEM/dashboard/owner, drill |
| Incident | Có playbook quarantine, rotate, rebuild và review co-residency? | Diễn tập, phân công và biên bản |

**Tiêu chí hoàn thành bài:** Có thể chỉ ra sự khác nhau giữa node pool, cluster và runtime sandbox; cấu hình hard placement + taint phù hợp; chứng minh unauthorized workload không được scheduler đặt; giải thích nhãn NodeRestriction và `IgnoredDuringExecution`; biết kiểm Pod→Node, IAM và node provenance trước khi tuyên bố workload được cách ly.

## 18. Câu hỏi tự đánh giá

**Câu 1.** Vì sao hai Pod ở hai Kubernetes namespaces khác nhau nhưng cùng node vẫn có thể tạo rủi ro đồng trú?

**Câu 2.** Một Pod chỉ có toleration `dedicated=restricted:NoSchedule`. Nó có bắt buộc chạy trên restricted node không?

**Câu 3.** Nếu chỉ có nodeSelector restricted mà pool không có taint, Pod từ tenant khác có thể xin cùng pool không?

**Câu 4.** Khi không còn restricted node, `preferredDuringSchedulingIgnoredDuringExecution` có ngăn workload rơi vào shared pool không?

**Câu 5.** `requiredDuringSchedulingIgnoredDuringExecution` có tự đuổi Pod nếu nhãn node thay đổi sau khi xếp không?

**Câu 6.** Một Pod khai báo `spec.nodeName` trực tiếp. Vì sao chỉ dùng taint NoSchedule chưa đủ?

**Câu 7.** NodeRestriction và Node authorizer giúp bảo vệ điều gì? Nhãn protected có chứng minh OS không bị compromise không?

**Câu 8.** Một node pool tên `restricted` nhưng instance profile có quyền đọc mọi secret trong account. Rủi ro còn lại là gì?

**Câu 9.** Có thể dùng Pod Security Admission `restricted` làm chính sách duy nhất để chọn pool không?

**Câu 10.** Vì sao cần kiểm cả Pod↔Node thực tế thay vì chỉ đọc manifest Deployment?

**Câu 11.** Với CI chạy mã PR chưa review, có nên dùng cùng pool với job ký release không?

**Câu 12.** Pod `unauthorized` trong Lab B Pending. Điều kiện nào phải xác nhận trước khi gọi đây là security PASS?

**Câu 13.** Khi autoscaler thiếu capacity ở restricted pool, cách xử lý nào giữ được fail-closed?

**Câu 14.** Tại sao tách node pool chưa chắc đủ cho tenant đối kháng hoặc cluster-admin compromise?

**Câu 15.** Sandbox runtime gVisor/Kata có tự thay thế node IAM, Secrets và policy mạng không?

**Câu 16.** Khi nghi node bị chiếm, gắn lại nhãn `trust-tier=restricted` có đủ để khôi phục độ tin cậy không?

### Đáp án gợi ý

1. Vì Pod trên cùng node có thể chia sẻ kernel, runtime, kubelet/CNI/CSI và host attack surface; namespace Kubernetes không phải hypervisor.
2. **Không.** Toleration chỉ cho phép vượt taint, không buộc node placement; cần hard affinity/selector.
3. **Có thể.** Nếu actor có quyền khai báo selector và pool không có chính sách chống vào, cần taint + admission/RBAC.
4. **Không.** Preferred là ưu tiên mềm; workload có thể lên node khác đáp ứng các yêu cầu còn lại.
5. **Không.** `IgnoredDuringExecution` không tự evict khi node label không còn match.
6. Vì `nodeName` có thể bypass scheduler; `NoSchedule` chủ yếu áp lúc scheduling, cần admission hạn bypass.
7. Chúng hạn kubelet thay nhãn thuộc prefix được bảo vệ khi cấu hình đúng; **không** tự chứng minh node OS/runtime đáng tin.
8. Kẻ tấn công trên node có thể có đường tới cloud APIs/credentials vượt pool; cần node IAM tối thiểu, workload identity và metadata protection.
9. **Không.** Pod Security kiểm nhiều thuộc tính Pod hardening, không tự áp trust-tier nodeAffinity/taint authorization.
10. Vì labels, node capacity, custom scheduler, nodeName và trạng thái đã thay sau scheduling; phải xác minh node thực tế và nguồn trust.
11. **Không nên.** Tách untrusted build pool/cluster và release signing authority, tránh chia sẻ kernel/cache/secrets.
12. Kiểm Pod khác cùng cluster Ready, Events `FailedScheduling` liên quan taint, Node labels/taints đúng, không phải image pull/network hoặc Pod crash.
13. Giữ hard placement, tăng capacity pool restricted đã kiểm hoặc dùng DR tương đương có phê duyệt; chấp nhận Pending có kiểm soát.
14. Vì nhiều pool có thể vẫn dùng chung control plane, RBAC admin, IAM, CSI/CNI và cluster-level agents; đối thủ quyền cao có thể vượt.
15. **Không.** Sandbox là lớp thêm; vẫn cần IAM, secrets, network, patching và admission.
16. **Không.** Cần quarantine, điều tra, revoke/rotate credentials và rebuild/reprovision node từ nguồn đáng tin cùng xác minh lại.

## 19. Tài liệu tham khảo

- [Kubernetes — Assigning Pods to Nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/): nodeSelector, node affinity, hard/soft scheduling và semantics `IgnoredDuringExecution`.
- [Kubernetes — Taints and Tolerations](https://kubernetes.io/docs/concepts/scheduling-eviction/taint-and-toleration/): NoSchedule, PreferNoSchedule, NoExecute, toleration và eviction.
- [Kubernetes — Node authorization](https://kubernetes.io/docs/reference/access-authn-authz/node/): Node authorizer, NodeRestriction và nhãn node được bảo vệ.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Restricted/Baseline, host namespaces, capabilities và privilege.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): enforce/audit/warn theo namespace.
- [Kubernetes — Multi-tenancy](https://kubernetes.io/docs/concepts/security/multi-tenancy/): cách ly tenant, node/cluster trust và giới hạn chia sẻ control plane.
- [Kubernetes — RuntimeClass](https://kubernetes.io/docs/concepts/containers/runtime-class/): chọn container runtime và cấu hình scheduling phù hợp.
- [Kubernetes — Pod Topology Spread Constraints](https://kubernetes.io/docs/concepts/scheduling-eviction/topology-spread-constraints/): availability và phân bố replica.
- [Kubernetes — RBAC authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): giới hạn quyền Pod, Node và policy resources.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): phân đoạn network giữa Pods/namespaces.
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/): tác động của storage và quyền truy cập dữ liệu.
- [kind — Quick Start](https://kind.sigs.k8s.io/docs/user/quick-start/): tạo và xóa cluster Kubernetes tạm thời để thực hành.
- [Kubernetes — Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/): PodDisruptionBudget và tính sẵn sàng khi bảo trì node.

**Điểm cốt lõi:** Node pool theo trust tier là một **quyết định bố trí workload để giảm đồng trú và blast radius**, không phải bức tường bảo mật tuyệt đối. Với workload nhạy cảm, dùng **hard node affinity/selector trên nhãn được bảo vệ + taint/toleration phù hợp + admission/RBAC**, sau đó kiểm **Pod thực sự ở node nào và node đó đáng tin bằng chứng gì**. Kết hợp node hardening, IAM, mạng, storage, secrets, image signing và runtime monitoring; khi pool không đạt yêu cầu, ưu tiên **fail closed và khôi phục capacity đúng tier** thay vì thả workload sang pool thấp hơn.



