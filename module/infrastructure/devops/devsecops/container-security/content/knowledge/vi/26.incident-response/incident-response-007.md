# Đánh giá phạm vi lan truyền tới node và workload khác

> **Chương:** Ứng phó sự cố  
> **Mô-đun:** DEVSECOPS_CONTAINER_SECURITY  
> **Phạm vi:** Điều tra một container/Pod nghi bị xâm nhập, đánh giá khả năng lan sang kernel/node, Pod khác cùng node hoặc khác node, namespace/cluster, dữ liệu dùng chung, Kubernetes API, cloud identities và chuỗi cung ứng; quyết định containment, khôi phục và bằng chứng kết luận.  
> **Quy tắc an toàn:** Bài học dành cho phân tích và phòng thủ. Không thử container escape, brute force API, dump token/Secret, mount runtime socket, tạo Pod đặc quyền, SSH vào node production hoặc cô lập/drain/delete workload thật khi chưa có phê duyệt và runbook. Lab dùng dữ liệu giả hoặc lệnh **chỉ đọc** trong sandbox được cấp phép.

Một container bị khai thác không đương nhiên làm cả node hoặc cluster bị xâm nhập. Nhưng một sự cố bắt đầu ở container cũng **không nhất thiết dừng trong container**: tiến trình có thể đọc credential đã mount, gọi API ngoài Pod, tương tác với PVC được chia sẻ, gửi request tới workload khác hoặc tận dụng quyền host đã cấp. Nếu có bằng chứng lỗi runtime/kernel bị khai thác hay thành phần node có quyền cao bị can thiệp, giả định tin cậy của toàn bộ host cũng phải được đánh giá lại.

Đó là lý do phải trả lời **hai câu hỏi riêng biệt**:

1. **Attacker có thể tiếp cận những gì?** Từ ranh giới tính toán, mạng, danh tính, storage, registry và control plane.
2. **Attacker thực sự đã làm gì, vào thời điểm nào, với bằng chứng nào?** Không suy ra compromise chỉ từ một đường kết nối có thể tồn tại.

Ví dụ: phát hiện shell bất thường trong Pod xử lý đơn hàng, kèm kết nối tới endpoint ngoài baseline. Điều này có thể là application compromise. Để biết liệu node hoặc các Pods cùng node đã bị ảnh hưởng, phải kiểm tra quyền process, host mounts, kernel/runtime indicators, Kubernetes API audit, network flows, PVC access, node co-residence theo thời gian và mức đáng tin của telemetry. **Một IP/Pod name hiện tại hoặc một alert severity cao không đủ kết luận có lateral movement.**

Ngược lại, một ServiceAccount bị lộ có quyền sửa Deployment trên namespace khác có thể dẫn tới sự cố cross-workload **mà không cần container escape**. Khi đó node kernel vẫn có thể toàn vẹn, nhưng control-plane blast radius đã vượt Pod ban đầu. Phân tích tốt phải đi theo **đường tấn công thực tế và quyền có hiệu lực**, không chỉ theo vị trí địa lý trong cluster.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt *initial foothold*, attack path, exposure, confirmed compromise, potential blast radius và residual uncertainty.
2. Mô tả các ranh giới process → container → Pod → node → namespace/cluster → cloud/registry và trường hợp bỏ qua bậc qua credential/network/storage.
3. Đánh giá thời gian một workload cùng node với Pod bị nghi compromise bằng **Pod UID, node assignment, start/finish time**, thay vì chỉ xem trạng thái Pod hiện tại.
4. Xác định các đường tác động qua Linux kernel/CRI/kubelet, hostPath/runtime socket, containers trong cùng Pod, CNI network, ServiceAccount/RBAC và cloud IAM.
5. Phân tích PVC/RWX/cache/snapshots, secrets và image/CI/registry làm nguồn lan truyền hoặc impact ngoài Pod ban đầu.
6. Phân biệt sự kiện **attempt**, **success**, **actual access** và **exfiltration**, nêu giới hạn của mỗi nguồn chứng cứ.
7. Lập bảng evidence với nguồn, timestamp, identity, outcome, preservation status và confidence.
8. Xây attack-path graph và ma trận **CONFIRMED / SUSPECTED / EXPOSED / INSUFFICIENT_EVIDENCE / NOT_OBSERVED_IN_SCOPE**.
9. Ước lượng khả năng ảnh hưởng tới các Pods đồng trú, Pods ở node khác, Kubernetes resources và tài sản cloud với giả định tường minh.
10. Đề xuất containment tương xứng, tránh lệnh phá hủy evidence hoặc gây outage không cần thiết.
11. Thiết kế recovery khi node trust có thể bị mất: immutable rebuild, patch, credential rotation, kiểm chứng Pod scheduling và security policies.
12. Nhận biết điểm mù từ sensor outage, PID/IP reuse, short-lived Pods, VM sandbox, NAT và log retention.
13. Thực hành trên bộ dữ liệu giả và các truy vấn Kubernetes **chỉ đọc, có quyền** mà không khai thác lỗ hổng.
14. Viết báo cáo phạm vi ảnh hưởng và quyết định mở rộng/thu hẹp sự cố có owner, certainty, evidence và next action.

## 1. Định nghĩa chính xác: “lan truyền” nghĩa là gì?

### 1.1. Bốn khái niệm không được đánh đồng

| Khái niệm | Định nghĩa trong điều tra | Ví dụ |
|---|---|---|
| **Initial foothold** | Vị trí đầu tiên có bằng chứng attacker kiểm soát | RCE trong process web ở Pod A |
| **Reachability / exposure** | Có đường truy cập *có thể* sử dụng trong điều kiện hiện tại hoặc tại thời điểm sự cố | Pod A có egress tới Pod B; SA có quyền `get pods` |
| **Lateral movement** | Actor chuyển quyền kiểm soát/khả năng thực hiện hành động sang đối tượng khác | Token bị dùng để sửa Deployment B; API audit xác nhận |
| **Blast radius / impact** | Tập tài sản bị ảnh hưởng hoặc có nguy cơ từ sự cố, phân theo bằng chứng | Pod A confirmed; PVC shared exposed; node integrity unknown |

Khả năng truy cập không tự chứng minh hành động đã xảy ra; một kết nối không tự chứng minh account đã bị đánh cắp; quyền `create pods` không chứng minh attacker thực đã tạo Pods mới. Nhưng exposure nghiêm trọng vẫn có thể buộc phòng ngừa rộng hơn trong lúc thiếu chứng cứ.

### 1.2. “Đã thấy” và “chưa thấy” có chất lượng khác nhau

```text
Observed:        process A exec /bin/sh successfully.
Observed:        SA token volume was mounted in Pod A.
Observed:        network flow A -> service B, bytes_out=2048.
Not established: token was stolen or used.
Not established: service B was compromised.
Not established: host kernel was escaped.
Not established: 2048 bytes were customer data.
```

Nếu runtime sensor có 20 phút mất events hoặc API audit không lưu `get secrets`, **không thấy** sự kiện không tương đương **không xảy ra**. Ngôn ngữ báo cáo phải phản ánh khả năng quan sát.

### 1.3. Tập phân loại phạm vi đề xuất

| Trạng thái | Tiêu chí | Cách dùng |
|---|---|---|
| **CONFIRMED_AFFECTED** | Có bằng chứng độc lập đáng tin tài sản bị đọc/sửa/điều khiển trái phép hoặc integrity bị phá | Impact đã xác nhận |
| **SUSPECTED_AFFECTED** | Có nhiều dấu hiệu phù hợp, thiếu xác nhận cuối | Ưu tiên điều tra/contain theo risk |
| **EXPOSED_POTENTIAL** | Có khả năng truy cập hữu hiệu nhưng chưa có event sử dụng | Đánh giá phòng ngừa, rotate/limit khi cần |
| **INSUFFICIENT_EVIDENCE** | Logs, identity, time hoặc sensor coverage không đủ | Không dùng làm “không ảnh hưởng” |
| **NOT_OBSERVED_IN_SCOPE** | Đã tìm trong những nguồn/khung thời gian xác định, không thấy event liên quan | Chỉ là kết quả truy vấn có scope |
| **NOT_APPLICABLE** | Không có ranh giới/đường truy cập theo topology được xác nhận | Ghi lý do kiểm chứng |

Không tạo trạng thái `SAFE` chỉ vì không thấy alert. Một tài sản có thể vừa `EXPOSED_POTENTIAL` theo quyền và `NOT_OBSERVED_IN_SCOPE` theo các logs sẵn có.

### 1.4. Đánh giá phạm vi là một quá trình lặp

1. Khoanh initial foothold và khoảng thời gian.
2. Lập các đường quyền/network/storage/host có thể đi từ foothold.
3. Lấy evidence mỗi đường và kiểm chứng identity/outcome.
4. Mở rộng scope khi có evidence hoặc rủi ro cao chưa kiểm chứng.
5. Contain/khôi phục theo mức tin cậy và tác động.
6. Truy cập lại quyết định sau khi có logs, snapshots, rotation và verification.

Không chốt scope một lần rồi bỏ qua thông tin mới từ SIEM, cloud audit hoặc affected workload owner.

## 2. Bản đồ ranh giới tin cậy: Pod không phải điểm dừng duy nhất

### 2.1. Sơ đồ các đường lan truyền

```mermaid
flowchart LR
  ATT["Attacker-controlled input"]
  PROC["Process trong Pod A"]
  POD["Containers/sidecars cùng Pod"]
  HOST["Shared host kernel, kubelet, CRI và node resources"]
  PEER["Pods khác cùng node"]
  NET["Service/CNI network tới Pods khác node"]
  API["Kubernetes API, ServiceAccount/RBAC"]
  DATA["Secrets, PVC/RWX, object storage"]
  CI["Registry, CI/CD, signed artifact trust"]
  CLOUD["Cloud IAM, KMS, metadata và services"]
  ATT --> PROC
  PROC --> POD
  PROC --> HOST --> PEER
  PROC --> NET
  PROC --> API
  PROC --> DATA
  PROC --> CI
  PROC --> CLOUD
  API --> PEER
  API --> NET
  DATA --> PEER
  CI --> PEER
```

Các mũi tên **biểu diễn đường cần kiểm tra**, không khẳng định mọi đường đều tồn tại hoặc đã bị lợi dụng. Trong một hệ thống cụ thể, phải loại các đường không khả thi bằng cấu hình và test/evidence, đồng thời ghi phần chưa biết.

### 2.2. Bốn mặt phẳng cần tách riêng

| Mặt phẳng | Tài sản/ranh giới | Ví dụ lan truyền |
|---|---|---|
| **Compute/node** | Kernel, container runtime, kubelet, node agents, memory/devices | Một host compromise ảnh hưởng mọi workloads đồng trú |
| **Network/data** | Service endpoints, CNI, ingress/egress, PVC/RWX, caches, databases | App A gọi API B hoặc đọc shared storage |
| **Control/identity** | Kubernetes API, RBAC, SAs, cloud IAM/KMS | Token A sửa Deployment B hoặc đọc Secrets |
| **Supply chain/management** | Registry, CI, GitOps, signing keys, node images | Compromised release artifact được triển khai rộng |

Điều quan trọng: attacker có thể chuyển từ process A sang Kubernetes API rồi tới Pod B **mà không có kernel escape**. Ngược lại, compromised host kernel làm giảm độ tin cậy telemetry/processes trên toàn node, dù không có API credential bị lộ.

### 2.3. Trong cùng Pod: shared network và volumes

Containers của một Pod thường chia sẻ network namespace và có thể chia sẻ volumes. Sidecar log forwarder, proxy hoặc helper có thể truy cập localhost endpoints, writable mounts hoặc cùng ServiceAccount identity trong các cách cấu hình nhất định. Khi Pod A nghi bị compromise:

- Liệt kê **tất cả** containers, init containers, sidecars và ephemeral containers.
- Phân biệt container ID/digest/start time từng instance.
- Xem shared volumes, localhost services, socket/filesystem permissions.
- Xem sidecar API tokens/secrets được mount riêng hay chia sẻ volume.
- Không kết luận sidecar đã bị compromise chỉ vì cùng Pod, nhưng xem nó thuộc trust scope cần triage.

### 2.4. Cùng node: shared kernel và hệ thống có quyền cao

Các Pods khác nhau trên cùng Linux node chia sẻ host kernel và có thể cùng sử dụng CNI, CSI, kubelet, node agents, device drivers và hypervisor components. Shared-kernel container bình thường không có guest kernel riêng. Nhưng **shared kernel không đồng nghĩa tất cả Pods có thể đọc nhau bằng quyền mặc định**. Phải xét:

- Kernel/runtime vulnerability evidence và effective privileges.
- `privileged`, hostPID/hostNetwork/hostIPC, hostPath, host devices, runtime socket exposure.
- Userns/rootless, seccomp, AppArmor/SELinux, capabilities.
- Cgroups/resource contention/DoS và device/driver sharing.
- Guest VM/sandboxed runtime có ranh giới khác theo actual handler.
- Node filesystem/host namespaces và agents privileged.

### 2.5. Khác node nhưng cùng cluster

Pods ở node khác không chia sẻ **cùng host kernel instance**, nhưng thường vẫn cùng Kubernetes API, service network/overlay, registry, secrets stores và một phần node management plane. Những đường cross-node phổ biến là **network service access, stolen API/cloud credentials, shared storage, compromised management plane**. Không cần kernel escape để chuyển qua các đường đó.

### 2.6. Khác cluster vẫn có khả năng lan

Hai clusters có thể dùng chung:

- Cloud IAM organization/service principals.
- GitOps controller/CI runner.
- Image registry push credentials và mutable tags.
- KMS/Secret manager, object storage/backup.
- VPN/peering/service mesh federation.
- Centralized observability và management platform.

Phải mở scope ra ngoài cluster khi có evidence một credential/artifact được tin cậy ở nhiều môi trường, không chỉ vì “incident xảy ra trên Kubernetes”.

### 2.7. Đặc biệt: VM-based sandbox và confidential workloads

Kata/microVM có thể tạo guest kernel/hypervisor boundary; gVisor userspace-kernel có semantics khác. Điều tra node co-residence phải kiểm tra **RuntimeClass → actual CRI handler/VM mapping**, không suy từ tên class. Host eBPF sensor có thể không thấy guest syscalls; guest identity/network/volume paths vẫn cần kiểm tra. Confidential computing có TEE/attestation trong threat model riêng và không tự ngăn Pod A dùng token được cấp để gọi API B.

## 3. Threat model và giả định trước khi mở scope

### 3.1. Xác nhận initial foothold bằng bằng chứng

Một alert “shell trong container” là detection hypothesis; để phân loại:

1. Source nào phát alert: kernel exec, Docker `exec` event, Kubernetes `pods/exec` audit hay application log?
2. Exec attempt hay success; executable/parent/UID nào?
3. Process thuộc Pod UID/container ID/node/boot/time nào?
4. Có maintenance/debug/CI/script hợp lệ không?
5. Có artifact/image digest, network/file/identity activity liên quan không?
6. Sensor logs có bị drop hoặc process context bị sai không?
7. Có incident ticket và risk owner xác nhận giả thuyết ban đầu không?

Không cần chạy exploit để xác minh; chỉ dùng evidence được phép và safe tests.

### 3.2. Đặt đồng hồ sự cố

```text
T-24h    Baseline release, Pod deployment, normal flow identity
T-60m    First unusual app request / API activity?
T0       Earliest *credible* suspicious event, not simply first alert
T+10m    Observed file/network/credential activity
T+20m    Detection alert received
T+40m    Containment executed under approval
T+2h     Data/credential/node impact reviewed
T+1d     Recovery and post-incident validation
```

T0 là **thời điểm sự kiện sớm nhất hiện có chứng cứ** và có thể dịch về trước khi điều tra. Clock skew, ingestion lag, audit retention và node reboot có thể khiến các nguồn lệch; báo cáo phải nêu ± uncertainty khi cần.

### 3.3. Các actor/entry point thường gặp

| Actor ban đầu | Có thể điều khiển | Kiểm tra phạm vi |
|---|---|---|
| External client khai thác app | HTTP input/app process | App context, secrets, service calls, workload network |
| User chạy arbitrary CI/job | Scripts/processes trong runner | Host mounts, token/cache, node co-tenancy, registry/CI identity |
| Tenant được tạo Pod | Image/spec theo RBAC/admission | Pod privileges, runtime class, RBAC, storage/network |
| Compromised ServiceAccount | Kubernetes API theo grants | Resources/namespaces/clusters có quyền |
| Compromised node agent | Host access theo agent privileges | Node trust, CRI/kubelet, all co-resident workloads |
| Compromised registry/CI | Image artifacts và deployments | Every deployment đã pull/activate artifact |
| Insider có cluster/cloud admin | Management-plane operations | Multiple namespaces/clusters/cloud assets |

Một attacker có thể chỉ có một số quyền trong bảng. Không gán capabilities khi chưa có evidence.

### 3.4. Scoping questions quan trọng nhất

- **Tài sản gì?** Dữ liệu PII, tiền, secrets, registry, kubelet, control plane, image signer?
- **Phần nào thực sự compromised?** Process/container, SA token, node kernel, API resource hay artifact?
- **Điểm chuyển ranh giới nào được chứng minh?** API call success, storage read/write, host-integrity alert, peer process execution?
- **Những peers nào cùng node trong khoảng T0 tới containment?**
- **Những Pods khác node nào reachable** qua service DNS/network policies hoặc share credentials/PVC?
- **Kubernetes/cloud IAM nào có thể bị sử dụng** từ Pod A?
- **Dữ liệu có bị truy xuất hay chỉ truy cập được về mặt lý thuyết?**
- **Log nào thiếu, đã bị xóa hoặc có thể do attacker kiểm soát?**
- **Quyết định containment nào giảm rủi ro mà không làm mất evidence?**

### 3.5. Tín hiệu nâng mức ưu tiên điều tra node

Không có một indicator duy nhất là proof of host compromise, nhưng cần ưu tiên khi có:

- Evidence unauthorized host-level process/kernel/CRI/kubelet modifications.
- Agent có quyền host cao hoặc runtime socket bị actor không tin cậy sử dụng.
- File integrity trên node OS/runtime bị thay không có approved maintenance.
- Credential kubelet/node identity bị nghi sử dụng trái phép.
- Node kernel/runtime CVE phù hợp prerequisites, đi kèm exploitation indicators.
- Privileged Pod/hostPath/host namespaces được tạo ngoài policy.
- Multiple independent workloads cùng node có hành vi bất thường liên tiếp.
- Host security sensor bị tắt cùng lúc với anomalies khác, cần loại trừ outage/maintenance.

Nếu actor có host-root hoặc hypervisor-management rights, telemetry **chỉ từ host đó** có thể không còn là nguồn độc lập đáng tin. Cần lấy dữ liệu từ control plane, CNI/cloud/network, remote logs và trusted infrastructure.

## 4. Khung phân tích đường đi: từ foothold tới tài sản

### 4.1. Đánh giá mỗi cạnh của attack graph

Một cạnh `Pod A → Pod B` cần mô tả:

| Trường | Câu hỏi |
|---|---|
| Edge type | Compute/node, network, API/identity, storage hay supply chain? |
| Prerequisite | Quyền/route/volume/token nào phải tồn tại? |
| Time validity | Quyền/route/mount đó có trong incident window không? |
| Evidence | Config hiện tại, audit history, syscall/flow, IAM logs, forensic proof? |
| Outcome | Attempt, successful access, confirmed control hay unknown? |
| Confidence | Coverage/source trust/clock/context đầy đủ đến đâu? |
| Impact | Có thể đọc/sửa/điều khiển gì? |
| Owner | Ai xác nhận rule/route và quyết định risk? |

Một sơ đồ network cho thấy hai Pods liên thông chỉ chứng minh **đường truyền có thể có**, không chứng minh app B đã nhận request hay attacker kiểm soát B.

### 4.2. Ví dụ đồ thị hai đường tấn công khác nhau

```mermaid
flowchart TB
  A["Pod A: suspicious app process"]
  T["SA token A mounted and possibly exposed"]
  API["Kubernetes API / RBAC"]
  DEP["Deployment B changed"]
  B["Pod B new revision"]
  NODE["Node X host kernel/CRI"]
  PEER["Pod C on Node X"]
  A -->|"Possible token access"| T
  T -->|"API call only if token valid/granted"| API
  API -->|"Audit-success if confirmed"| DEP
  DEP --> B
  A -.->|"Requires host boundary failure"| NODE
  NODE -.->|"Could affect host peers"| PEER
```

**Đường liên tục:** Token → API → Deployment nếu có request/authorization/success evidence. **Đường đứt:** Container → kernel/node chỉ là giả thuyết cho đến khi có node/root/runtime evidence. Không dùng API abuse làm proof of kernel escape.

### 4.3. Exposure windows thay đổi theo thời gian

Một RoleBinding bị thu hồi lúc T+15 phút có thể đã tồn tại lúc T0. Một Pod bị reschedule sang node Y lúc T+30 không có nghĩa nó không từng đồng trú node X. Một network policy được triển khai sau incident không chứng minh kết nối trước đó bị chặn. Vì thế phải lấy **configuration history và thời điểm hiệu lực**, không chỉ current snapshots.

### 4.4. Tầm quan trọng của “đã từng tồn tại”

Người học thường chạy `kubectl get pods -o wide` sau sự cố rồi ghi mọi Pods hiện có là “cùng node tại T0”. Cách này bỏ sót short-lived Jobs, terminated Pods, container restarts và workloads đã được scheduler di chuyển. Phải dùng:

- Historical Pod UID→node assignment nếu hệ thống lưu.
- Deployment/ReplicaSet/Job/CronJob history, Events và API audit.
- Container runtime/node telemetry retention.
- Owner/cloud/node lifecycle logs và timestamps.
- Source confidence và time range.

Nếu lịch sử không còn, ghi `INSUFFICIENT_EVIDENCE`; không tự sinh các Pod names để lấp thiếu hụt.

### 4.5. Một quyền được cấp có thể bị lạm dụng từ Pod khác

Nếu token SA A được sao chép, API calls có thể đến từ IP/node khác hoặc qua proxy. Không suy mọi API request với `user=system:serviceaccount:team:sa-a` đều do process A thực hiện; cần token/session audit, caller IP, time, resource scope, audit stage và provider-specific identity claims nếu có. IP mạng có thể bị NAT/egress gateway, nên attribution có mức không chắc chắn.

### 4.6. Prioritize theo hậu quả, không phải số hàng logs

Một request `get secret` thành công có thể có impact cao hơn hàng nghìn connections benign. Một kernel integrity alert đáng tin hoặc compromised image signing key có thể mở phạm vi rộng dù số events ít. Dùng sensitivity của asset, effective permissions, actual success và source trust để quyết định scope.

## 5. Phạm vi bên trong Pod: process, containers, volumes và localhost

### 5.1. Khi process A bị nghi xâm nhập

Hãy bắt đầu bằng process tree, không vội kết luận cả Pod compromised:

```text
Pod UID: lab-pod-orders-01
Container app:
  /app/orders-api, UID 10001
    └── /bin/sh, PID 42, unexpected, exec success

Container sidecar:
  /usr/local/bin/telemetry-proxy, UID 1337

Pod-local shared resources:
  localhost network
  /tmp shared emptyDir between app and proxy?
  projected ServiceAccount volume?
```

Danh sách cần xác minh:

- App process đã mở file/secret path nào và có **success outcome** không?
- Sidecar có lắng nghe localhost control/admin endpoint không?
- Có `shareProcessNamespace: true` hoặc PID namespace thực tế nào?
- Các containers có shared writable volumes hoặc Unix sockets không?
- App và sidecar có token/identity khác nhau hay cùng Pod ServiceAccount?
- Sidecar logs có phản ánh request từ app không?
- Có ephemeral container được thêm qua Kubernetes API không?

Nếu không có process/service/network/volume interaction evidence, sidecar là **EXPOSED_POTENTIAL theo Pod sharing**, không tự là CONFIRMED_AFFECTED.

### 5.2. Kubernetes Pod ServiceAccount không phải Linux UID

Một Linux process chạy UID 10001 có thể truy cập mounted API token của ServiceAccount nếu filesystem permissions và mount cho phép. RBAC của SA có thể cho đọc/sửa resources bên ngoài Pod. Ngược lại, một Pod dùng `automountServiceAccountToken: false` có thể giảm exposure nhưng vẫn phải kiểm tra manually projected tokens, cloud workload identities và ứng dụng secrets injection.

Khi đánh giá impact, tách:

1. **Linux credentials**: UID/GID/capabilities/user namespace.
2. **Kubernetes credentials**: ServiceAccount token, projected audience, RBAC grants.
3. **Cloud credentials**: workload identity federation, metadata endpoint, KMS grants.
4. **Application credentials**: database tokens, API keys, service mesh identities.

Một ranh giới bị xâm nhập có thể lan qua token thứ hai dù chưa tăng Linux privilege.

### 5.3. Không đo quyền bằng biến `privileged` đơn lẻ

Container `privileged: false` nhưng mount Docker socket của rootful daemon, hostPath nhạy cảm hoặc có capability nguy hiểm vẫn cần review node risk. Container `privileged: true` tạo blast radius cao hơn theo runtime/host configuration, nhưng presence alone không chứng minh attacker đã dùng quyền đó.

Kiểm tra Pod spec **được admit** và runtime context, không chỉ Helm values; mutating webhooks, defaults, init/ephemeral containers hoặc deployment revisions có thể khác source.

### 5.4. Evidence từ process/file/network ở Pod

| Evidence | Có thể nói | Không thể nói |
|---|---|---|
| Process `sh` exec success | Shell thực thi theo source semantics | Host đã bị chiếm |
| Sensitive file open success | Process mở file thành công | Toàn bộ file được đọc/exfiltrate |
| Connect to unusual IP success | Socket/network route được thiết lập theo telemetry | Peer service bị xâm nhập |
| Credential change `EPERM` | Attempt nâng quyền bị từ chối | Process thành root |
| API `pods/exec` allowed | Client được phép mở exec session | Shell đã thực thi các lệnh cụ thể |
| Sidecar shared writable volume | Có đường truy cập tệp tùy permissions | Sidecar đã bị sửa |

### 5.5. Kết luận cấp Pod

Một báo cáo chuẩn:

```text
Pod scope:
  CONFIRMED: unexpected app-child shell exec at T0.
  SUSPECTED: sensitive config accessed, purpose unresolved.
  EXPOSED: sidecar via Pod-local network/shared volume.
  UNKNOWN: token theft; file contents; sidecar integrity.
  NEXT: verify file outcome, network/request traces, SA mounts,
        sidecar checks and runtime sensor completeness.
```

Không đánh nhãn tất cả containers trong Pod đã compromised chỉ vì chúng chia sẻ network; nhưng với dữ liệu mật, cần containment tính đến rủi ro cross-container.

## 6. Phạm vi node: khi nào phải coi host trust bị đe dọa?

### 6.1. Container escape là một giả thuyết cần evidence

Một attacker có thể khai thác lỗi kernel/container runtime/CRI khi prerequisites phù hợp; nhưng **alert “shell spawned” không phải container escape**. Node compromise được đánh giá từ:

- Unauthorized host OS/CRI/kubelet process or configuration changes.
- Runtime socket/host mount access với outcome và permission proof.
- Evidence host-level credentials được dùng ngoài mục đích.
- Kernel/LSM integrity signals, unexpected module/BPF activity theo trusted instrumentation.
- Node security agent tampering có correlation với other indicators.
- Những Pods khác cùng node có unauthorized process/file modifications với common cause.
- Cloud/node audit evidence management-plane control altered.

Node event cũng có thể là maintenance, debugging hoặc tác động của CNI/CSI/system agent; phải kiểm tra approvals, time và provenance.

### 6.2. Quyền host thường xuất hiện ở đâu?

| Tài sản/giao diện | Rủi ro khi bị actor trái phép tiếp cận | Điều cần kiểm chứng |
|---|---|---|
| Docker/container runtime socket | Có thể điều khiển runtime/containers theo quyền daemon | Có mount/access, actor và API audit? |
| Host root filesystem path | Đọc/sửa dữ liệu OS/credentials theo permissions | HostPath path/type, RO/RW, file activity |
| `hostPID`/`hostNetwork`/`hostIPC` | Thay isolation assumptions cho process/network | Actual Pod spec, approved system use case |
| `privileged`/caps rộng | Mở kernel/host operation surface | Effective capabilities/LSM/ops observed |
| Kubelet credentials/config | Kubernetes node/control interactions | Node identity tokens/certs; protected audit |
| CNI/CSI DaemonSets | Host networking/storage access | Image digest, privileges, change history |
| GPU/device driver | Shared kernel/device surface | Device mounts, isolation support/vendor advisories |
| VM hypervisor/VMM | Guest-host boundary and management | Runtime handler, host telemetry, VMM patch status |

**Không thử** truy cập những giao diện này trong lab. Review configuration và evidence do platform security cung cấp.

### 6.3. Phân biệt host exposure và host takeover

Ví dụ Pod có hostPath `/var/log` read-only: cấu hình cho thấy host file access path được cấp, nhưng chưa chứng minh quyền sửa kubelet/runtime. Pod có Docker socket mount với quyền connect là exposure mức cao; có event runtime API tạo container mới trái phép mới là evidence hành động. Node file integrity violation có proof rõ hơn host impact so với chỉ nhìn CVE scanner báo kernel có lỗ hổng.

### 6.4. Shared kernel và riêng VM sandbox

Trong Linux containers mặc định, cùng node nghĩa có chung kernel. Với Kata/microVM, guest kernel tách khỏi host kernel theo implementation; với gVisor, userspace-kernel mediation khác VM boundary. Không dựa đơn thuần `runtimeClassName` để kết luận host exposure; cần xác minh CRI handler mapping, guest/host version và co-residency. Nếu instrument chỉ ở host, guest syscall events có thể không đầy đủ—đánh dấu blind spot.

### 6.5. Khi nghi host bị kiểm soát: thay trust assumptions

Nếu có evidence đáng tin attacker đã có host-root/kernel authority:

1. Liệt kê tất cả workloads/containers chạy trên node trong cửa sổ ảnh hưởng.
2. Xem kubelet/CRI/node IAM/registry/CSI credentials có thể đã bị tiếp cận.
3. Xem host filesystem, volumes/mounts và node-local network reachability.
4. Phân biệt workloads đã bị thao tác thực sự với **potentially exposed by untrusted host**.
5. Thu independent logs từ API server, registry, cloud audit, CNI/remote collector.
6. Quyết định containment node/identity theo incident commander và service owners.
7. Lập plan rebuild/reimage node từ trusted supply chain, không chỉ “restart Pod”.

Telemetry chỉ lưu tại node có thể đã bị sửa/xóa. Không dùng chính node đó làm nguồn duy nhất để kết luận integrity toàn node.

### 6.6. Node reboot/agent restart là dấu hiệu hay sự kiện bảo trì?

Một node reboot hoặc sensor heartbeat mất có thể do autoscaler/upgrade/kernel panic, mất mạng hoặc tampering. Phải đối chiếu:

- Maintenance/cloud provider events và instance lifecycle.
- Kubernetes Node conditions/Events.
- Agent deployment revisions/health.
- Audit quyền sửa DaemonSet/ConfigMap/Node.
- Independent network flow/cloud logs.
- Bằng chứng host OS integrity sau reboot.

Không suy “node bị xâm nhập” từ việc sensor Pod vắng 10 phút; cũng không suy “không có gì” khi khoảng vắng trùng chuỗi hành vi bất thường.

### 6.7. Phân loại node trust

| Phân loại | Căn cứ và phản ứng |
|---|---|
| **NODE_CONFIRMED_COMPROMISED** | Independent evidence host authority/integrity bị phá; xử lý node như nguồn không đáng tin |
| **NODE_SUSPECTED** | Indicators nghiêm trọng, chưa đủ forensic proof; hạn chế workload/credentials và điều tra |
| **NODE_EXPOSED** | High-risk host interface/privilege đã được cấp nhưng chưa có evidence misuse |
| **NODE_NO_INDICATOR_WITH_COVERAGE** | Không thấy host indicators trong scope logs cụ thể; không “certify clean” |
| **NODE_VISIBILITY_GAP** | Logs/agent/retention/time không đủ; conservative response theo risk |

Một node có thể chuyển từ EXPOSED sang CONFIRMED khi có API/node integrity evidence mới. Cập nhật status và hậu quả tới peers.

## 7. Liệt kê workload đồng trú theo **thời gian**, không chỉ hiện tại

### 7.1. Điểm dễ sai khi xem node

Lệnh `kubectl get pods -A -o wide` (nếu có quyền) liệt kê Pods hiện tại; nó **không tái tạo lịch sử** khi:

- Job ngắn đã Completed và bị TTL cleanup.
- Pod bị delete và tạo lại cùng tên khác UID.
- StatefulSet Pod được reschedule sang node khác.
- Deployment rollout thay ReplicaSet/Pod instances.
- Node bị reimage hoặc recycled.
- Container restart tạo container ID mới trong cùng Pod.

### 7.2. Bảng historical co-residence

| Pod UID | Workload/tenant | Node | Started UTC | Ended UTC | Overlap incident T0–T1? |
|---|---|---|---|---|---|
| `p-orders-01` | orders API | node-a | 08:00 | 10:30 | Có |
| `p-cache-02` | cache worker | node-a | 07:30 | 09:20 | Có |
| `p-batch-03` | report Job | node-a | 08:48 | 08:54 | Có |
| `p-pay-04` | payments API | node-b | 06:00 | 11:00 | Không cùng node |
| `p-orders-05` | orders replacement | node-b | 10:31 | 12:00 | Không cùng node sau reschedule |

Giả sử **incident window 08:45–09:15 UTC** trên node-a. Report Job `p-batch-03` đã kết thúc trước khi analyst chạy query lúc 10:00 nhưng vẫn đồng trú node-a trong thời gian nghi vấn. Chỉ nhìn current Pods có thể bỏ sót đúng workload cần đánh giá.

### 7.3. Công thức overlap

Với interval half-open `[start, end)`:

```text
pod_start < incident_end
AND (pod_end is null OR pod_end > incident_start)
AND pod_node == suspect_node
```

Điều kiện trên chỉ xác định **đồng trú trong cửa sổ thời gian**, không chứng minh compromised hoặc shared host data. Nếu time bounds chưa chắc, sử dụng conservative widened interval và ghi uncertainty.

### 7.4. Cần phân biệt node name và node identity

Node name có thể được tái sử dụng sau node recreate/scale event. Với cloud instance lifecycle, thêm node UID/provider ID/instance ID (được redacted nếu nhạy cảm), host boot ID và creation/deletion interval. Không gán Pod chạy trên node-a đời mới vào node-a đời cũ chỉ vì tên giống nhau.

### 7.5. Phân loại peers đúng

- **Co-resident during incident:** Cần xem host exposure khi node compromised/suspected.
- **Same node outside interval:** Không tự coi co-resident nếu evidence chỉ xác nhận ngoài thời gian.
- **Other node but shared data/API:** Vẫn có exposure theo đường khác.
- **System agent on node:** Có quyền cao và có thể là vector/asset độc lập.
- **Pods created after containment:** Cần kiểm tra node trust/recovery, không coi mặc định đã an toàn nếu host chưa reimage.
- **Historical Pods missing:** Ghi visibility gap, dùng API/cloud audit và retained runtime inventory.

### 7.6. Mức độ ưu tiên trong tập peers

Nếu host compromise là giả thuyết mạnh, ưu tiên:

1. Pods chứa sensitive credentials/regulated data.
2. Privileged CNI/CSI/observability and node-local agents.
3. Public-facing workloads và services có external egress.
4. CI builders và runners giữ artifact/signing privileges.
5. Shared PVC users, database clients hoặc backup agents.
6. Pods vừa restart/rollback hoặc có bất thường correlated.

Thứ tự phản ứng cuối phụ thuộc business availability và incident commander; không có nghĩa Pods ít ưu tiên được chứng nhận không bị ảnh hưởng.

## 8. Network lateral scope: Service, CNI và traffic thực tế

### 8.1. “Có thể kết nối” khác “đã kiểm soát”

Trong Kubernetes, network default behavior phụ thuộc CNI/NetworkPolicy/enforcement; nhiều cluster cho Pod-to-Pod traffic tương đối rộng khi không có policy. Nhưng network reachability vẫn phải xác minh qua topology/ACL/identity và thời điểm sự cố.

Một flow `Pod A → Service B:443` chứng minh traffic theo exporter, không chứng minh:

- Request được B xử lý thành công.
- B có vulnerability hoặc attacker khai thác được.
- Payload là command, credential hoặc customer data.
- Backend Pod B cụ thể nhận flow nếu Service load balancing/NAT không được map.

### 8.2. Các đường network cần rà

| Đường | Tài sản có thể tiếp cận | Chứng cứ cần |
|---|---|---|
| Pod A → same-Pod localhost | Sidecar/app admin endpoints | Pod shared network, app/proxy logs |
| Pod A → sibling Pod same node | Service/Pod IP | CNI flow, network policy, destination app logs |
| Pod A → Pod on other node | Cluster Service/overlay network | Network identity, NAT/backend attribution |
| Pod A → Kubernetes API | RBAC-sensitive API actions | API audit+SA identity, not just TCP |
| Pod A → cloud metadata | Cloud credentials/instance identity | Reachability/flow and provider audit |
| Pod A → database/object storage | Customer data/integrity | DB/object access audit and identity |
| Pod A → egress proxy/internet | External endpoints | Proxy/flow logs, volume, timing, DNS |
| hostNetwork/system Pod → node services | Kubelet/metrics/admin services | Host network policy, approved access |

### 8.3. NetworkPolicy không mặc nhiên bao phủ mọi thứ

NetworkPolicy là Kubernetes API cần CNI enforcement. HostNetwork, node-local traffic, service mesh sidecars, cloud metadata hoặc CNI-specific egress policies có thể có đặc tính khác. Muốn đánh giá:

1. Xác định CNI/plugin và NetworkPolicy implementation.
2. Thu policy revision **ở thời điểm incident**.
3. Đọc selectors và namespace labels **lúc đó**; tenant có sửa được labels không?
4. Xem ingress/egress, DNS, host services và exceptions.
5. So actual flows/proxy/database audit, không dựa vào YAML đơn lẻ.

### 8.4. NAT/Service IP cần mapping lịch sử

Một Service IP có thể load balance nhiều backend Pods; một external NAT IP có thể đại diện nhiều Pods; Pod IP tái sử dụng. Để chỉ rõ *workload khác* đã nhận traffic, cần Service→Endpoints/EndpointSlices lịch sử, proxy/ingress logs và Pod UID/time. Nếu thiếu, báo **service-level exposure**, không gán một backend Pod giả định.

### 8.5. Network access evidence levels

| Evidence | Kết luận phù hợp |
|---|---|
| NetworkPolicy thiếu default deny | Có thể có route rộng, còn phụ thuộc CNI |
| Egress socket connect attempt | Có ý định kết nối, chưa chắc thành công |
| CNI flow bytes > 0 | Flow có traffic được exporter đếm |
| HTTP 200 từ destination | Request đã được xử lý ở mức HTTP, chưa chứng minh compromise |
| Destination app audit unauthorized action | Có thể xác nhận tác động nghiệp vụ |
| Process B exec từ request ngoài baseline | Nghi bị RCE cần forensic correlation |

### 8.6. Khác node không phải ngoài scope

Nếu token đã dùng để gọi Kubernetes API, một compromised app có thể ảnh hưởng Pod bất kỳ mà RoleBinding cho phép sửa; network route còn cho phép truy cập services trên node khác. Điều này không hàm ý node B kernel compromised. Báo cáo rõ **cross-workload impact** và **node integrity** là hai kết luận khác nhau.

### 8.7. Không thử network scan từ Pod nghi bị xâm nhập

Không chạy scanner, ping sweep, port scan hoặc curl các endpoint nhạy cảm từ Pod production để “kiểm tra reachability”: hành động có thể tạo traffic mới, phá forensic timeline hoặc vi phạm phân quyền. Dùng policy/CNI flow logs, network topology, app audit và sandbox synthetic negative tests do owner duyệt.

## 9. Kubernetes API, ServiceAccount và RBAC: đường lan qua control plane

### 9.1. Vì sao đây là đường quan trọng?

ServiceAccount token hợp lệ được cấp quyền API có thể cho process trong container gọi Kubernetes API. Một Pod bị RCE có thể **không cần host-root** để đọc Secret, sửa ConfigMap, thay Deployment hoặc tạo Pod trong phạm vi được RBAC/admission cho phép. Tác động cụ thể tùy verb/resource/subresource, namespace, admission policies và thời gian token còn hợp lệ.

### 9.2. Phân tích privilege graph của ServiceAccount

```mermaid
flowchart TD
  A["Process Pod A"]
  T["Mounted/projected SA token?"]
  U["ServiceAccount identity"]
  R["Role/ClusterRole + Binding"]
  API["Authorized Kubernetes API operations"]
  DATA["Secrets/ConfigMaps/PVC objects"]
  WL["Deployments/Pods/Jobs"]
  CR["Cluster-scoped resources / nodes"]
  A -->|"File access only if permissions permit"| T
  T -->|"Token validity, audience, TTL"| U
  U --> R --> API
  API --> DATA
  API --> WL
  API --> CR
```

**Bốn chặng phải kiểm tra riêng:** token accessible, token valid/used, authorization granted, API request succeeded. Chỉ từ Pod YAML có `serviceAccountName` không thể kết luận token đã bị lấy hoặc dùng.

### 9.3. Role/Binding có phạm vi và thời điểm

Phân tích ít nhất:

- `Role` và `RoleBinding` theo namespace, `ClusterRole` và `ClusterRoleBinding` theo cluster.
- API verbs: `get`/`list`/`watch`, `create`, `update`, `patch`, `delete`, `bind`, `escalate`, `impersonate` theo resource.
- Subresources: `pods/exec`, `pods/attach`, `pods/ephemeralcontainers`, `serviceaccounts/token` tùy RBAC.
- Quyền tạo/sửa Pods và Pod templates có thể bị admission/PSA từ chối.
- Quyền sửa namespace labels, admission policy objects, RuntimeClasses hoặc controllers có thể ảnh hưởng guardrails.
- RoleBinding được thêm/gỡ trong incident window; hiện tại không phản ánh toàn bộ quá khứ.

Không “đọc toàn bộ cluster RBAC” bằng tài khoản thiếu quyền; lấy exports đã sanitized từ platform owner.

### 9.4. Control-plane evidence

| Source | Dấu hiệu | Giới hạn |
|---|---|---|
| Kubernetes audit `userInfo` | API principal được server xác thực | Có thể bị dùng bằng token đánh cắp |
| `objectRef` + verb + stage | Resource/operation requested | `CREATE` có thể bị deny; xem response |
| `responseStatus.code` | Kết quả HTTP/API | 2xx không chứng minh Pod đã chạy |
| Admission logs | Policy accepted/denied | Không thay RBAC hoặc runtime evidence |
| RBAC change audit | Grants đổi theo thời điểm | Grants không chứng minh usage |
| Controller revision events | Deployment/Job resource thay | Không tự xác nhận source actor intent |
| TokenRequest/cloud audit | Identity được phát/cấp và remote usage | Không log raw token hoặc Secret.data |

### 9.5. Ví dụ timeline API trái phép (dữ liệu giả)

```text
T0  Pod A process executes unexpected shell
T1  SA identity team-a:worker requests get Secret in team-b -> 403
T2  Same SA requests patch Deployment team-a:billing -> 200
T3  Deployment template digest changes (audit records)
T4  Controller creates new Pod billing revision (audit + metadata)
T5  Pod process starts; node assignment confirmed

Scope:
  T1: attempted cross-namespace API access, denied.
  T2-T4: confirmed deployment resource change/rollout.
  T5: new workload execution; image trust/behavior requires review.
  Host kernel compromise: NOT established by this sequence.
```

Các mã HTTP là fixture; với patch response thành công phải đối chiếu resourceVersion/spec diff và controller history. Không tự suy Pod được tạo từ một Deployment patch nếu ReplicaSet không tạo được Pod do admission/scheduling failures.

### 9.6. Phân biệt actor SA và process A

Kubernetes audit thấy principal `system:serviceaccount:team-a:worker`, không nhất thiết thấy process A: token có thể đã được dùng ở nơi khác. Để tăng attribution:

- Time/Pod UID/token mount access khi có.
- Source address/egress proxy/node và NAT mapping.
- Workload identity token audience/TTL.
- API audit event sequence, Pod/node lifecycle.
- Credentials bị chia sẻ cho Pods khác cùng SA hay không.

Không khẳng định “Pod A đã gọi API” chỉ vì cả namespace dùng một ServiceAccount chung.

### 9.7. Các mức containment identity

Các biện pháp phòng thủ có thể cần phê duyệt:

1. Ngăn cấp tokens mới cho bị nghi compromise workloads.
2. Thu hẹp RoleBindings/Cloud IAM grants được xác định quá mức.
3. Revoke/rotate app credentials và cân nhắc ServiceAccount tokens theo semantics/platform.
4. Tạm dừng automated deployments có dùng compromised principal.
5. Audit API writes/Secrets access trong toàn bộ time window và related namespaces.
6. Xác minh health của legitimate controllers trước khi cắt quyền.

Không assume xóa Pod thu hồi mọi token đã bị sao chép. Kubernetes projected tokens thường có TTL/validation semantics; revoke strategies khác nhau theo token type và cluster setup.

## 10. Cloud IAM, metadata endpoints và tài sản ngoài Kubernetes

### 10.1. Từ Pod tới cloud mà không cần vượt node

Workload có thể sử dụng cloud workload identity federation, instance role, projected identity token hoặc application secret để gọi KMS, object storage, databases, registries và cloud APIs. Nếu process compromised và credential được phép sử dụng, attack path là:

```mermaid
flowchart LR
  P["Pod A process"]
  W["Workload identity / service token"]
  IAM["Cloud IAM principal / trust policy"]
  S["Storage / KMS / managed DB / compute APIs"]
  P --> W --> IAM --> S
```

Không có container escape nào cần thiết cho đường này; microVM/RuntimeClass không tự chặn API abuse mà ứng dụng có quyền thực hiện.

### 10.2. Các thông tin cần rà

- Cloud principal/role nào được Pod/SA liên kết?
- Trust conditions/audience/subject, TTL và allowed service APIs?
- Có instance metadata access được bảo vệ/giới hạn như thiết kế?
- Principal có dùng chung giữa nhiều Pods/nodes/clusters không?
- KMS permissions là encrypt/decrypt/sign hay key administration?
- Object-store prefixes/buckets và database grants bao gồm tenants nào?
- Cloud audit ghi API actions, source/time/outcome và affected resources gì?
- Có credential misuse sau khi Pod đã bị terminate hay không?

### 10.3. Không đo cloud scope từ Kubernetes RBAC

Một SA có `RBAC: no permissions` vẫn có thể liên kết cloud IAM role quyền rộng. Ngược lại, SA có quyền đọc Pods trong Kubernetes không tự có cloud permissions. Hai danh sách quyền phải được inventory riêng và nối theo federation configuration.

### 10.4. Network metadata và IAM

Cloud metadata endpoint có thể cung cấp credentials hoặc instance attributes tùy provider/platform. Có route tới metadata không chứng minh token đã bị lấy; có request/cloud audit credential use mới tăng confidence. NetworkPolicy/CNI/hostNetwork và managed metadata protections phải được kiểm chứng theo provider. Không truy cập metadata endpoint thật trong lab để “thử” credential.

### 10.5. Khi phải mở scope ra nhiều clusters

Nếu compromised cloud principal có thể deploy node pools, sửa IAM hoặc đọc object store chung của nhiều clusters, incident impact phải kiểm tra các resources đó—even if kubelet nodes ở cluster khác còn nguyên. Tương tự compromised CI signing/registry token có thể khiến future deployment ở nhiều clusters bị ảnh hưởng.

### 10.6. Ví dụ báo cáo cloud

```yaml
# SYNTHETIC EVIDENCE — không phải cloud provider audit record.
principal: workload-role-orders
source_workload: pod-orders-01
credential_access: EXPOSED_POTENTIAL
cloud_api_evidence:
  service: object-storage
  operation: ListObjects
  status: allowed
  time: "2026-12-14T09:02:30Z"
affected_prefix: "orders-reports/"
data_read_proven: false
shared_across_clusters: true
next_scope:
  - cloud_role_activity_across_regions
  - affected_object_metadata_and_access_audit
  - other_clusters_using_this_principal
```

`ListObjects` thành công chứng minh thao tác liệt kê theo semantics API, **không chứng minh tải toàn bộ object contents**. Để xác định dữ liệu đọc phải có data-plane audit tương ứng, và retention có thể giới hạn.

## 11. PVC, volumes, caches và dữ liệu chia sẻ là đường lan không qua network service

### 11.1. Khi process A có quyền vào volume

Một Pod có mount được phép có thể:

- Đọc/sửa files trên PVC trong phạm vi filesystem permissions.
- Tác động dữ liệu mà workload B cũng đọc/ghi.
- Thêm/sửa artifact được job khác xử lý.
- Đặt dữ liệu không mong đợi vào shared cache/artifact path.
- Tác động backup/snapshot hoặc logs nếu backend/role cho phép.

Không cần privilege escalation nếu quyền volume đã cấp đủ rộng.

### 11.2. Access modes không bằng authorization

Kubernetes PVC access modes như `ReadWriteOnce`, `ReadWriteMany` hoặc `ReadOnlyMany` liên quan yêu cầu mount theo storage semantics. Chúng **không tự biểu diễn tenant-level read/write authorization**: RWX có thể chia sẻ NFS/SMB backend, còn RWO không tự cấm hai containers cùng node/một số filesystem semantics truy cập dữ liệu theo mount hiện có. Cần ACL, UID/GID, storage credentials, mount flags, encryption và CSI/backend enforcement.

### 11.3. File propagation là impact hay compromise?

Ví dụ Pod A sửa thư viện/script trong shared artifact volume; Job B sau đó chạy file đó. Đây có thể là **supply/input data tampering dẫn đến workload impact** mà không có node escape. Tách evidence:

1. A có writable mount theo spec/permissions?
2. A thực sự có successful write/rename tới artifact file?
3. File digest/mtime/inode có thay và provenance không?
4. B có read/exec artifact ở thời điểm sau?
5. Có approved release/backup/maintenance thay file cùng lúc không?
6. B behavior có bằng chứng malicious execution không?

Chỉ chung PVC chưa chứng minh B compromised; successful malicious artifact execution có thể nâng B lên CONFIRMED_AFFECTED.

### 11.4. Các mount paths nhạy cảm

| Resource | Đường ảnh hưởng | Kiểm tra |
|---|---|---|
| Shared RWX PVC | Cross-Pod writes/reads | Access modes, backend ACL, mount history |
| `emptyDir` shared in Pod | Cross-container file/socket | Pod volumes/volumeMounts and permissions |
| HostPath | Host filesystem exposure | Effective path/RO/RW, Pod privileges |
| Secret/ConfigMap projection | Credential/config exposure | Mount scoping, file access metadata (no content) |
| CSI driver node plugin | Host-level storage agent | Driver privileges, compromised-node trust |
| Build cache/artifact share | Supply-chain tampering between jobs | Per-tenant isolation, artifact digest/signatures |
| Backup/snapshot | Retained affected data beyond Pod lifetime | Snapshot access/retention, restore plan |
| Object storage | Cross-namespace/cluster data | Cloud IAM, bucket/prefix ACL and data audit |

### 11.5. Data classification có thể làm scope tăng nhanh

Một volume có tên vô hại `shared-cache` có thể chứa artifacts của nhiều tenants hoặc credentials tạm. Storage owner phải xác nhận dữ liệu thật trên backend (không dump secrets vào chat) và tenants/readers/writers của từng khoảng thời gian. Nếu không xác định được, đánh dấu EXPOSED_POTENTIAL theo classification cao nhất có căn cứ và ghi uncertainty.

### 11.6. Thời gian mount cũng quan trọng

Job B có thể mount PVC lúc 09:00 và tháo lúc 09:10; Pod A sửa file 09:06. B hiện không tồn tại nhưng có thể đã đọc artifact. Phải xem CSI mount history, Pod lifecycle, storage audit/backup metadata và file operation events, không chỉ PVC hiện được mount ở đâu.

### 11.7. Containment storage thận trọng

Không tháo mount sản xuất hay thay ACL hàng loạt trong khi app ghi dữ liệu nếu chưa có owner/backup/consistency plan. Các hành động cần xem:

- Snapshot/forensic preservation trước thay đổi khi phù hợp.
- Tạm ngăn writer mới hoặc isolate compromised workload.
- Giảm storage credentials/permissions theo scope.
- Kiểm tra downstream readers và data integrity trước phục hồi.
- Chặn artifact cache propagation sang CI/release pipelines.
- Cleanup/rebuild cache từ nguồn tin cậy, không tái sử dụng compromised artifacts.

## 12. Chuỗi cung ứng, registry và CI/CD: lan qua artifact thay vì Pod

### 12.1. Tại sao node khác có thể bị ảnh hưởng?

Nếu attacker đã có registry push token, CI signing key, GitOps credentials hoặc write access tới artifact store, một image/config có thể bị thay rồi được triển khai sang nhiều workloads/nodes/clusters. Đường lan truyền đi qua **control/supply chain**, không phải mạng trực tiếp giữa Pods.

### 12.2. Phân biệt image tag và digest

| Thuộc tính | Phạm vi suy được |
|---|---|
| Mutable tag `org/app:latest` | Có thể trỏ đến artifact khác theo thời gian |
| OCI digest `sha256:...` | Nhận dạng bytes manifest/artifact theo registry semantics |
| Image signature | Evidence về signer/integrity khi verification đúng |
| SBOM | Danh sách thành phần theo tool/scope/time, không đảm bảo đầy đủ |
| Provenance | Build/source identity theo attestation policy |
| Deployed digest trên node | Evidence artifact Pod đã pull/chạy (cần runtime/container status) |

Một tag xuất hiện ở 100 Pods không có nghĩa chúng chạy cùng digest. Phải có imageID/digest, deployment revision và rollout time.

### 12.3. Câu hỏi supply-chain scope

1. Actor có quyền push/overwrite/delete tags hoặc artifacts nào?
2. Registry audit ghi push/pull/deletion/manifest updates khi nào?
3. Image digest nào được approve trước sự cố, digest nào được dùng sau?
4. CI/GitOps đã deploy hoặc rollback artifact nào?
5. Container runtime image IDs/digests trên các node khác gì?
6. Signature verification có enforced ở API/promotion không?
7. Cùng image/base layer/digest được dùng trong workloads/clusters nào?
8. Signing/provenance keys có thể đã bị lộ qua CI Pod không?
9. Build caches/artifacts có shared giữa trusted release và untrusted PR jobs không?
10. Registry replication/caches có giữ artifact suspect sau rollback không?

### 12.4. Kịch bản ví dụ

```text
T0: PR CI runner suspicious; it had an overprivileged registry push token.
T1: Registry audit shows a push to org/shared-base tag.
T2: Image digest for tag differs from signed approved digest.
T3: Deployment X on node-a pulls suspect digest.
T4: Deployment Y on node-b pulls same suspect digest.
T5: Workload Z still uses old approved digest.

Scope:
  X/Y: exposed/possibly affected by suspect artifact; inspect runtime.
  Z: not automatically affected solely because tag name matches.
  Nodes A/B host kernels: not proven compromised by digest deployment.
  Registry/signing account: investigate separately.
```

### 12.5. Không coi image CVE là proof of exploit

Một CVE scanner báo vulnerability ở image hoặc host kernel làm tăng risk assessment, nhưng **không chứng minh** attacker đã khai thác. Cần inventory affected versions, prerequisites, runtime indicators và advisories. Trong sự cố nghi bị xâm nhập, patch/mitigate có thể cần ngay dù chưa xác định exploit chain, nhưng ngôn ngữ báo cáo phải trung thực.

### 12.6. Containment chuỗi cung ứng

Các biện pháp đã phê duyệt có thể bao gồm khóa/quarantine suspect digest, revoke registry push/signing credentials, tạm dừng promotion/release, đối chiếu signed artifact, pin digest và rebuild từ trusted source. **Không xóa artifact/logs ngay** khi cần forensic evidence. Khôi phục cần verify signatures/provenance/CI role separation trên tất cả môi trường liên quan.

## 13. Nguồn chứng cứ cho đánh giá phạm vi

### 13.1. Evidence matrix

| Cần trả lời | Nguồn ưu tiên | Điểm mù/rủi ro |
|---|---|---|
| Initial Pod process did what? | Node runtime/eBPF/audit events, app logs | Event drops, host compromise, VM guest blindness |
| Container Pod identity at T0? | CRI metadata, Pod UID/node/time cache | Pod deleted, IDs reused, cache stale |
| Other Pods on node at T0? | Historical scheduling/API audit/Pod lifecycle | Current `get pods` incomplete |
| Host/kernel compromised? | Node integrity, remote EDR/cloud logs, trusted forensics | Local logs may be tampered |
| Another Pod contacted? | CNI flow, ingress/proxy, destination app logs | NAT/Service/backends ambiguity |
| K8s API token abused? | API audit, RBAC history, SA token metadata | Token bearer reuse, incomplete logging |
| Cloud services touched? | Cloud IAM/data-plane audit, identity mapping | Provider audit scope/retention |
| Shared PVC affected? | Pod volume mounts, CSI/FS audit, file integrity | No historical mounts/backend ACL |
| Image supply chain affected? | Registry audit, signing/provenance, digest inventory | Mutable tag, caching/replication |
| Credentials exported? | Restricted secret access logs, proxy/IAM audit | Absence of logs not proof of no theft |
| Agent coverage trustworthy? | Sensor heartbeat/drops, collector queue stats | Attacker controls host, clock skew |

### 13.2. Evidence grading (nguồn, không phải điểm số máy móc)

- **Trực tiếp, độc lập, đúng outcome:** Cloud audit thành công từ principal; API audit patch response + resource diff; signed remote host integrity evidence.
- **Trực tiếp nhưng attribution chưa đầy đủ:** CNI flow Pod-level không có process; file open không có read bytes; host sensor sau suspected root compromise.
- **Config/intended permission:** RBAC RoleBinding, PVC spec, NetworkPolicy, RuntimeClass; cho biết possible path, không chứng minh action.
- **Alert/inference:** Detection rule, anomaly score, correlated suspicious sequence; cần verify event semantics.
- **Không có evidence:** Missing logs, expired retention, failed probes; phải ghi unknown.

Không “cộng số sources” để ép CONFIRMED nếu tất cả lấy lại cùng một collector lỗi hoặc được suy từ một field sai.

### 13.3. Lập register chứng cứ

```yaml
# DOCUMENTATION-ONLY evidence registry: không chứa raw secrets.
incident_id: IR-SCOPE-LAB-007
evidence:
  - id: EV-001
    type: process_exec
    source: runtime-sensor-node-a
    event_time: "2026-12-14T08:47:00Z"
    ingested_time: "2026-12-14T08:47:02Z"
    pod_uid: p-orders-01
    outcome: success
    provenance: restricted-event-ref-001
    quality: partial-process-ancestry
  - id: EV-002
    type: kubernetes_api_audit
    source: control-plane-audit
    event_time: "2026-12-14T08:49:30Z"
    principal: "system:serviceaccount:orders:orders-sa"
    resource: deployments
    verb: patch
    outcome: forbidden
    provenance: restricted-event-ref-002
    quality: verified-api-response
preservation:
  owner: security-ir
  access: restricted
  contents_redacted: true
  retention: per-approved-incident-policy
```

Không đưa raw ServiceAccount tokens, Secret.data, kubeconfigs, cloud keys, customer PII hoặc packet payload vào hồ sơ. `provenance` nên là link/reference tới evidence store đã được kiểm soát quyền.

### 13.4. Evidence timestamps và hash/chain of custody

Lưu event occurrence time, ingest time, node boot ID/clock offset (khi có), source ID, exporter version và checksum/hash cho bundles theo forensics process. Một checksum bảo vệ *integrity của file được thu*, không chứng minh sensor đã bắt đủ mọi events. Nếu phải copy artifacts, thực hiện bởi đội pháp y có thẩm quyền, hạn chế mở nội dung nhạy cảm và ghi ai thao tác lúc nào.

### 13.5. Source independence quan trọng khi nghi node takeover

Khi có khả năng attacker kiểm soát node OS, các logs file trên chính node có thể bị sửa hoặc thiếu. Hãy đối chiếu với Kubernetes API audit tách node, CNI/network telemetry từ infrastructure, cloud IAM events, registry immutable history và external collectors (nếu đủ tin cậy). Một host-local log “không thấy attacker” không đủ để loại trừ node compromise.

### 13.6. Không làm hỏng timeline khi thu chứng cứ

Lệnh `kubectl exec` vào Pod đang nghi bị xâm nhập, đọc Secret trực tiếp, tạo debug container hoặc SSH node có thể thay process/filesystem logs và trigger rotate/restart. Nếu cần forensics thực, dùng quy trình có phê duyệt/recorded actions; lab chỉ phân tích metadata/fixtures.

## 14. Khôi phục timeline: join đúng identity và thứ tự thời gian

### 14.1. Hai loại thời gian

**Event time** ghi lúc activity xảy ra theo nguồn; **ingest time** là lúc collector/SIEM nhận. Khi queue lag 4 phút, một network flow tới SIEM sau Pod deletion không có nghĩa traffic xảy ra sau khi Pod chết. Lập timeline theo event time với clock skew/quality notes, và lưu ingest time để phát hiện gaps.

### 14.2. Các ID không đủ nếu đứng một mình

| Khóa | Điểm mạnh | Vì sao vẫn có thể sai |
|---|---|---|
| Pod name | Dễ trao đổi | Có thể tái sử dụng qua recreate |
| Pod IP | Hữu ích khi xem flows | Được tái sử dụng, NAT/Service khác IP |
| Container ID | Nhận diện container instance | Thay khi restart, ID prefixes có thể trùng |
| Host PID | Ghép process events | PID reuse, khác PID namespace |
| Pod UID | Nhận diện một Pod instance | Cần history nếu Pod đã bị xóa |
| Node name | Hữu ích co-residence | Node recreate có thể dùng cùng tên |
| ServiceAccount name | RBAC principal label | Nhiều Pods share SA; token stolen/reused |
| Image tag | Mô tả distribution label | Mutable; không định danh bytes thực |
| Image digest | Artifact identity | Không tự chứng minh digest đã chạy thành công |

### 14.3. Recommended join keys

```text
Process event:
  cluster + node UID/boot ID + host PID + PID namespace +
  process start time + container ID + event time

Pod identity:
  cluster + Pod UID + container ID + node assignment interval

Network flow:
  event time + 5-tuple + CNI endpoint/Pod UID +
  NAT/service/backend mapping where available

Kubernetes API:
  auditID + event time + userInfo + objectRef +
  operation + responseStatus + resource UID when available

Storage:
  PVC/PV/backend volume ID + mount interval +
  process/file/inode evidence + storage principal
```

Không tự tạo missing IDs hoặc join theo `namespace=prod` đơn thuần; nếu chưa map được, giữ `attribution: partial`.

### 14.4. Docker/containerd restart và Pod lifecycle

Một Pod có restart count 3 có thể có nhiều container IDs, rootfs mounts và process histories. Khi xem event ở T0, phải gắn **đúng container instance**, không lấy `.status.containerStatuses[0].containerID` hiện tại để suy tất cả events quá khứ. Runtime lifecycle history, CRI logs hoặc collector cache cần hỗ trợ mapping.

### 14.5. Node boot ID và forensic clock offsets

Kernel host PID có thể tái sử dụng sau reboot; monotonic timestamps reset theo boot. Nếu chuyển timestamp tương đối sang wall UTC, phải giữ offset/version để không sắp sai. Kubernetes API server có clock khác node và CNI exporter. Sai lệch vài giây có thể đảo thứ tự shell/file/connect, khiến analyst mô tả quan hệ nhân quả không tồn tại.

### 14.6. Edge cases trong Kubernetes

- **Init containers:** Chạy trước app; artifact/volume có thể tồn tại sau khi init kết thúc.
- **Ephemeral containers:** Có thể được thêm qua `pods/ephemeralcontainers`, cần audit.
- **Static Pods:** Do kubelet quản lý từ host manifest; không giống API CREATE admission path bình thường.
- **HostNetwork Pods:** Pod IP và network identity khác; có thể dùng node IP.
- **VM-based sandbox:** Host sensor có thể chỉ nhìn thấy VMM, không phải guest exec.
- **Controller Pods:** Deployment/StatefulSet/Job desired state và Pod actual state là hai hoạt động khác nhau.
- **Kubernetes Events TTL:** Không phải historical archive có độ tin cậy đầy đủ.

### 14.7. Kết luận khi metadata bị thiếu

Ví dụ `flow: 198.51.100.20:443` trong thời gian node-a có năm Pods nhưng thiếu CNI endpoint identity: phân loại **node/flow level observation**, không gán Pod A để củng cố một narrative đã chọn. Có thể mở rộng investigation tới các Pods có egress tới gateway hoặc app/proxy logs, nhưng giữ uncertainty.

## 15. Phương pháp mở rộng/thu hẹp scope dựa trên bằng chứng

### 15.1. Quy trình breadth-first theo attack paths

Không mở scope cho “mọi thứ” ngay từ phút đầu. Bắt đầu initial foothold và xét các cạnh:

1. **Pod-local**: process→sibling container qua localhost/volumes.
2. **Node**: privileges/host mounts/runtime socket/kernel compromise indicators.
3. **Co-residents**: Pod UID intervals trên suspect node.
4. **Network**: destinations thật và reachability chính sách tới other workloads.
5. **API/identity**: SA/RBAC, successful API operations, cloud IAM.
6. **Data**: PVC/cache/DB/object storage access và downstream consumers.
7. **Supply chain**: registry/CI artifacts, image digests, other deployments.
8. **Broader plane**: node/cluster/region/account scope nếu có control-plane/common credentials evidence.

Mỗi cạnh có status `not_checked`, `exposed`, `observed_success`, `denied`, `unknown` và next evidence owner.

### 15.2. Cách xác định tài sản bị ảnh hưởng

| Điều kiện | Mức scope thông thường |
|---|---|
| Successful unauthorized change to Deployment B via audit/resource diff | Workload B **CONFIRMED_AFFECTED** về desired state |
| Flow A→B với bytes nhưng không có server-side unauthorized action | B là **contacted/exposed**, không tự compromised |
| Confirmed host-root on node-a | All co-resident Pods/host credentials **at risk**, actual per-Pod compromise có thể unknown |
| Shared RWX volume writable by A, no write records | Readers/writers **EXPOSED_POTENTIAL** |
| Confirmed malicious file write consumed/executed by B | B **CONFIRMED_AFFECTED** theo artifact execution evidence |
| ClusterRoleBinding grants broad perms, no API usage evidence | Control-plane **EXPOSED_POTENTIAL**, xem token accessibility |
| Confirmed registry artifact tampering and digest deployed X/Y | X/Y **artifact-exposed**, runtime impact cần evidence |
| No host indicators with sensor outage | **INSUFFICIENT_EVIDENCE** để loại trừ host compromise |

### 15.3. Báo cáo hai vùng phạm vi

Một best practice là duy trì:

- **Observed impact set:** Các assets có evidence hành động trái phép hoặc integrity/access bị ảnh hưởng.
- **Precautionary exposure set:** Các assets có đường tiếp cận/credential/co-residence và hậu quả cao, dù chưa xác nhận tác động.

Tập thứ hai giúp quyết định rotate/contain khi evidence chưa đủ; tập thứ nhất giúp báo cáo facts và customer impact chính xác.

### 15.4. Risk tier cho quyết định containment

```text
Tier 0: Verified current app-only anomaly; low-impact data,
        no lateral indicators with adequate monitoring.
Tier 1: Cross-Pod reachability/identity/storage exposure,
        no confirmed misuse.
Tier 2: Successful unauthorized API/data action outside initial Pod.
Tier 3: Credible host integrity compromise or privileged control.
Tier 4: Confirmed multi-node/cluster/cloud/registry control-plane impact.
```

Đây là **thang minh họa**, không thay severity taxonomy của tổ chức. Một Tier 1 credential dẫn tới tài sản cực nhạy cảm vẫn có thể yêu cầu phản ứng khẩn; không tự động suy Tier 2 thấp hơn một incident data classification cao.

### 15.5. Quy tắc không thu hẹp quá sớm

Không loại một node/tenant khỏi scope chỉ vì:

- No alert khi sensor offline.
- Pod đã bị xóa nên không còn trong `kubectl get pods`.
- NetworkPolicy hiện tại có deny dù trước sự cố chưa deploy.
- ServiceAccount RoleBinding đã bị revoke sau T0.
- Image tag hiện được trỏ lại digest an toàn.
- Node reimaged rồi không còn local logs.
- Cùng tên Pod đang Running và healthy.
- Từng có explicit `403` ở một API endpoint khác mà không xem all granted routes.

### 15.6. Điều kiện giảm scope có trách nhiệm

Giảm scope khi đủ evidence rằng đường truy cập **không tồn tại trong incident window**, hoặc logs độc lập/forensic checks phù hợp đã kiểm tra có coverage đáng tin và không có hành động liên quan. Vẫn giữ residual unknown và khả năng reopened nếu chứng cứ mới xuất hiện.

### 15.7. Evidence matrix đầu ra

```yaml
# SYNTHETIC scope decision, không phải policy engine.
incident_id: IR-SCOPE-LAB-007
source_pod_uid: p-orders-01
window_utc: ["2026-12-14T08:45:00Z", "2026-12-14T09:15:00Z"]
scope:
  p-orders-01:
    status: CONFIRMED_AFFECTED
    evidence: [EV-001]
  node-a-host:
    status: INSUFFICIENT_EVIDENCE
    evidence: ["kernel-sensor-gap-5m"]
  p-cache-02:
    status: EXPOSED_POTENTIAL
    evidence: ["same-node-overlap"]
  team-b-deployment:
    status: NOT_OBSERVED_IN_SCOPE
    evidence: ["api-patch-attempt-denied"]
    warning: "only audited API operations assessed"
  shared-reports-pvc:
    status: EXPOSED_POTENTIAL
    evidence: ["shared-rw-access"]
next_evidence:
  - "node-integrity-from-independent-source"
  - "storage-write-history"
  - "cloud-and-kubernetes-api-usage"
```

Một status `NOT_OBSERVED_IN_SCOPE` ở một resource không nên xóa các risk paths khác chưa kiểm tra. Tách evidence trực tiếp và assumptions rõ ràng.

## 16. Containment: giảm lan truyền mà không phá evidence hoặc dịch vụ

### 16.1. Một hành động có thể gây hậu quả lớn

Các thao tác thường được nhắc như xóa Pod, cordon/drain node, chặn network egress, revoke ServiceAccount, dừng CI runner hoặc quarantine image đều có **operational side effects**. Chúng có thể làm mất ephemeral evidence, kích hoạt controllers tạo replacement Pods, làm hỏng in-flight transactions hoặc khiến storage/CSI detach không hoàn tất.

Bài học trình bày **decision playbook**, không yêu cầu học viên thực thi containment trên production.

### 16.2. Các lựa chọn theo đường lan

| Đường rủi ro | Containment có thể cân nhắc (phải duyệt) | Cạm bẫy |
|---|---|---|
| Suspected Pod app RCE | Giảm ingress/egress, isolate workload, giữ evidence | Xóa Pod gây evidence loss; restart lặp lại |
| SA token/API abuse | Thu hẹp RBAC/revoke credentials, monitor API | Break legitimate controllers; token có thể còn valid |
| Host/node compromise | Cordon/fence/isolate node; rebuild sau forensics | Draining có thể di chuyển compromised workload |
| Cross-tenant PVC writes | Restrict writer/storage ACL, snapshot data | Gây data corruption/availability issue |
| Unexpected network to peer | Enforce policy/firewall ở đúng source/destination | Policy có thể không áp hostNetwork/NAT |
| Registry push compromise | Revoke push keys, freeze promotion, pin digest | Delete artifact sớm phá forensic trace |
| Shared CI runner | Pause untrusted job queue, disable shared secrets | Build/release pipeline outage |
| Cloud IAM misuse | Revoke/rotate scoped roles/keys, policy deny | Ảnh hưởng multi-cluster apps/services |
| Sensor tampering | Restore independent visibility, restrict agent config | Không tin logs đã bị attacker kiểm soát |

### 16.3. Cordon, drain, delete khác nhau

- **Cordon** làm node unschedulable cho Pods mới theo scheduler semantics, **không tự dừng các Pods đang chạy**.
- **Drain** cố evict Pods theo điều kiện, PDBs, controllers, DaemonSets và local data handling; có thể làm workloads chạy lại ở nodes khác—nguy hiểm nếu chưa chặn compromised artifact/identity.
- **Delete Pod** gỡ Pod object/khởi động controller replacement tùy owner; không revoke token đã copy, không bảo đảm host trust.
- **Network isolate/fence** giảm truy cập nhưng có thể cắt control-plane/forensics/monitoring.
- **Reimage/reprovision** có thể phục hồi host trust tốt hơn restart app, nhưng phải bảo toàn evidence theo IR.

Không dùng `kubectl drain NODE --force --ignore-daemonsets` như lệnh lab; đây là thay đổi cluster có thể ảnh hưởng tenants khác.

### 16.4. Thứ tự containment minh họa

Với một Pod nghi bị RCE + API token exposure:

1. Incident commander phân loại sensitive data và availability.
2. Thu/snapshot evidence tối thiểu được phép, xác định Pod UID/time/node.
3. Ngăn further suspicious ingress/egress theo network owner.
4. Giảm/revoke token IAM/RBAC có rủi ro, đánh giá workloads legitimate.
5. Review node trust; nếu node suspected, khoanh các Pods lịch sử và move only with clean images/credentials.
6. Kiểm tra PVC/shared caches và cloud API activity.
7. Triển khai image/config đã patch trên trusted infrastructure.
8. Xác minh containment và update scope report.

Thứ tự thực tế có thể đảo khi ongoing exfiltration buộc containment ngay; cần ghi quyết định và lý do thay vì chờ hoàn chỉnh forensic.

### 16.5. Chính sách emergency exceptions

Nếu một workload thiết yếu cần credential/RBAC/network rộng hơn, exception phải:

- Có owner và approver.
- Scope theo identity, namespace, workload, time.
- Ghi controls bù trừ, telemetry và data sensitivity.
- Có expiry/review trigger.
- Không trao quyền “cluster-admin” chỉ vì lỗi `Forbidden`.
- Không dùng label/annotation do tenant tự đặt để bypass policy.

### 16.6. Duy trì traceability khi containment

Mỗi action nên ghi:

```text
Action ID:
  ...
Actor/approver:
  ...
Time UTC:
  ...
Target Pod UID / node UID / SA / cloud principal:
  ...
Why:
  ...
Evidence before action:
  ...
Expected side effects:
  ...
Rollback/restore conditions:
  ...
Verification after action:
  ...
```

Không in credential material trong log hành động; lưu references tới evidence store.

## 17. Khôi phục tin cậy ở node và workloads

### 17.1. Vì sao chỉ restart container không đủ khi node compromised?

Nếu attacker kiểm soát host kernel/runtime/kubelet hoặc host filesystem, restart một container vẫn dùng same node/agent/image cache/trust root. Cần:

- Điều tra và preserve evidence theo IR.
- Rebuild/reprovision node từ base image và tooling đáng tin.
- Patch host kernel/CRI/CNI/CSI/VMM, rotate node identities khi cần.
- Recreate workloads từ signed/pinned images và source-of-truth GitOps.
- Revalidate admission/RBAC/NetworkPolicy/runtime class.
- Review any credentials accessible to node before return to service.

“Node mới healthy” không chứng minh secret/token cloud đã bị lộ được thu hồi; identity and data-plane recovery phải đi song song.

### 17.2. Trust anchors và rotation

| Trust asset | Khi nào xem rotate/replace? |
|---|---|
| App API tokens/DB passwords | Nếu process có thể đã đọc hoặc có evidence misuse |
| Kubernetes SA token/grants | Nếu mounted/used trái phép hoặc identity scope không đủ |
| Cloud workload roles/federation | Nếu principal có access outside expected workload |
| Registry push tokens | Nếu CI job/Pod suspect được cấp |
| Image signing keys | Nếu signing pipeline/key material có khả năng bị truy cập |
| Node kubelet credentials | Nếu host compromise có khả năng tiếp cận |
| CSI/storage credentials | Nếu node/Pod có mount/driver rights rộng |
| KMS key policies | Nếu unauthorized key use/role control được phát hiện |

Không chỉ “rotate mọi secret toàn cluster” không đánh giá impact: làm như vậy có thể gây outage và không loại bỏ nguyên nhân credentials bị lộ. Dùng inventory exposure + prioritization + coordinated rotation.

### 17.3. Workload restart trên node sạch vẫn cần kiểm tra

1. Image digest và signature/provenance.
2. ServiceAccount/IRSA/workload identity scope.
3. Pods được schedule tới approved node pool/RuntimeClass.
4. Volumes/PVCs lấy từ nguồn dữ liệu đã được xác minh.
5. NetworkPolicy/CNI enforcement và egress.
6. Sidecar/init containers và admission mutations.
7. Runtime monitoring hooks/alerts ở node mới.
8. App smoke tests/data integrity và khách hàng ảnh hưởng.

### 17.4. Khi shared cache/artifact bị nghi sửa

Quarantine suspect artifacts theo digest, xác minh producer/signature, preserve forensic copies, rebuild cache từ trusted inputs và scan downstream consumers. Không tái sử dụng artifact chỉ vì đã chuyển Pod qua node sạch; input supply-chain vẫn có thể độc hại.

### 17.5. Registry/image restoration có hai chiều

Nếu tag đã bị chuyển về digest cũ, Pods đang chạy suspect digest **không tự quay về**. Ngược lại, rollback Deployment có thể kéo old digest từ cache hoặc registry nhưng phải xác minh old digest trusted. Kiểm kê image IDs ở runtime và GitOps desired state.

### 17.6. Confirm restoration

Kết luận recovery có các tầng:

| Tầng | Bằng chứng |
|---|---|
| **TRUST_ROOT_RECOVERED** | Node/cluster/CI components được reprovision/verify theo SOP |
| **IDENTITIES_ROTATED** | Affected credentials revoke/rotate và grants đúng |
| **DATA_INTEGRITY_VERIFIED** | PVC/DB/artifacts kiểm tra/restore có owner signoff |
| **WORKLOADS_REDEPLOYED** | Pinned approved digest, correct admission/runtime/network |
| **OBSERVABILITY_RESTORED** | Sensors/audit/CNI/cloud logs healthy, drops/latency measured |
| **INCIDENT_SCOPE_UPDATED** | Affected/exposed sets và residual uncertainty được công bố nội bộ |

Không đánh đồng `kubectl get pods` shows Running với việc tất cả các tầng đã được phục hồi.

## 18. Trao đổi phạm vi sự cố và privacy

### 18.1. Báo cáo cho ba đối tượng

- **Incident commander/SOC:** Evidence IDs, confidence, affected/exposed assets, gaps, containment decisions, immediate owner actions.
- **Platform/application owners:** Pod UID/node/time, rollouts, SA/PVC/network dependencies, SLO and approved recovery operations.
- **Business/privacy/legal:** Loại dữ liệu, impact đã xác nhận vs nghi ngờ, customer-facing availability, notification decision ownership, uncertainty.

Không gửi node forensics/Secret dumps đầy đủ cho mọi người trong mailing list.

### 18.2. Tránh cách diễn đạt kết luận quá mức

| Câu quá mức | Câu tốt hơn |
|---|---|
| “Attacker chiếm cả node vì web Pod có shell” | “Shell bất thường xác nhận trong Pod; node compromise chưa có evidence, đang kiểm tra host indicators” |
| “Toàn namespace bị hack vì RBAC rộng” | “RBAC tạo exposure tới một số resources; audit chưa xác nhận tất cả bị sử dụng” |
| “Không thấy logs nên không có lateral movement” | “Trong những nguồn có coverage từ T0–T1, chưa quan sát; sensor gap 8 phút tồn tại” |
| “Cùng node = toàn bộ Pods compromised” | “Các Pods đồng trú có potential host exposure; xác nhận per-Pod effects cần thêm evidence” |
| “Flow 2 GB = exfiltration 2 GB customer data” | “Exporter ghi 2 GB outbound; nội dung/owner chưa được xác định” |
| “Image tag được rollback nên mọi Pod sạch” | “Tag đã khôi phục; cần inventory runtime digests và replace suspect Pods” |

### 18.3. Mẫu executive summary không suy đoán

```text
Incident: IR-SCOPE-LAB-007 (synthetic)
Initial foothold: orders Pod p-orders-01, node-a, T0 08:47 UTC.
Confirmed: unexpected process exec in app container.
Suspected: sensitive file access and unusual egress, content unknown.
Potential scope:
  - Co-resident Pods p-cache-02/p-batch-03 during T0-T1.
  - Shared reporting PVC and reachable service B.
  - Orders ServiceAccount and its granted resources.
Not established:
  - Host kernel compromise.
  - Any other Pod's process compromise.
  - Secret theft, customer data exfiltration.
Visibility gap: node sensor missing events during an interval.
Decisions: restricted containment and independent evidence requests.
Next update: after Kubernetes/cloud audit and storage review.
```

Đây là mẫu huấn luyện, không xác nhận bất kỳ incident thật nào.

### 18.4. Privacy và notification

Xác định requirements theo data classification, hợp đồng, luật/quy định thực tế và tổ chức; không suy từ kỹ thuật rằng cứ có potential exposure thì phải gửi thông báo breach ngay. Privacy/legal/compliance owners quyết định notification dựa trên facts, obligations và thời gian yêu cầu. Báo cáo kỹ thuật phải cung cấp rõ confirmed/suspected/unknown, không diễn đạt sai để thuận tiện PR.

### 18.5. Cập nhật định kỳ theo chứng cứ

Mỗi lần scope thay đổi, ghi reason, evidence source, affected customers/workloads, containment/restore status, next decisions và ai approved. Không sửa đè timeline cũ mà không giữ audit history; postmortem cần biết vì sao từng quyết định được đưa ra tại thời điểm đó.

## 19. Bộ chứng cứ giả lập cho toàn bộ lab

### 19.1. Bối cảnh

Một công ty vận hành namespace `orders`, `reports` và `payments` trong cluster giả `sandbox-k8s`. Runtime detection báo shell bất thường trong Pod `p-orders-01` trên `node-a` lúc **08:47 UTC, ngày 14/12/2026**. Cửa sổ điều tra ban đầu là **08:45–09:15 UTC**; containment có thể kéo dài hơn nhưng phải định nghĩa tách.

Các IDs/time/IP dưới đây **chỉ là dữ liệu huấn luyện**; IP trong TEST-NET (RFC 5737). Không phải thông tin về hạ tầng thật và không chứa credentials.

### 19.2. Historical Pod placement

| Pod UID | Namespace/workload | Node | Start UTC | End UTC | Ghi chú |
|---|---|---|---|---|---|
| `p-orders-01` | orders / orders-api | node-a | 08:00 | 10:30 | Initial foothold |
| `p-cache-02` | reports / cache-writer | node-a | 07:30 | 09:20 | Có RWX PVC chung |
| `p-batch-03` | reports / short-job | node-a | 08:48 | 08:54 | Đã bị xóa trước lúc analyst hỏi |
| `p-pay-04` | payments / pay-api | node-b | 06:00 | 11:00 | Không cùng node, nhận traffic qua service |
| `p-orders-05` | orders / replacement | node-b | 10:31 | 12:00 | Pod instance khác sau sự cố |
| `p-agent-06` | kube-system / CSI agent | node-a | 06:00 | 12:00 | Agent hệ thống có host integrations |
| `p-search-07` | search / read-only service | node-c | 06:00 | 10:00 | Reachability qua cluster Service |
| `p-pay-08` | payments / batch signer | node-d | 09:30 | 10:15 | Ngoài interval ban đầu |

Khoảng start/end là time bounds của Pods, **không phải chứng cứ Pod bị ảnh hưởng**. Giả định node IDs đại diện cùng một instance trong fixture; ngoài đời phải gắn node UID/provider ID để tránh reuse.

### 19.3. Credentials và storage (chỉ metadata)

```yaml
# OFFLINE FIXTURE: credential values deliberately absent.
identities:
  orders-sa:
    mounted_in: [p-orders-01]
    k8s_permissions:
      - "get pods in orders"
      - "patch deployments in orders"
    cloud_role: orders-storage-reader
  reports-sa:
    mounted_in: [p-cache-02, p-batch-03]
    k8s_permissions:
      - "get configmaps in reports"
    cloud_role: none
  payments-sa:
    mounted_in: [p-pay-04]
    k8s_permissions: []
    cloud_role: payments-api-only

storage:
  reports-rwx-pvc:
    mounted_by:
      p-orders-01: read-only
      p-cache-02: read-write
      p-batch-03: read-write
    classification: internal-reports
  payments-private-pvc:
    mounted_by:
      p-pay-04: read-write
    classification: regulated

network:
  orders-api-to-pay-api:
    policy: allowed
    destination: "198.51.100.20:443"
  orders-api-to-search:
    policy: denied
  orders-api-to-kubernetes-api:
    policy: allowed
```

**Ghi chú:** `reports-rwx-pvc` có thể tạo exposure cho reports jobs theo permissions/dữ liệu, nhưng trong fixture Pod orders **chỉ read-only mount**; không suy orders đã sửa volume nếu không có đường ghi khác. `orders-sa` có quyền patch Deployment ở **orders**, không được mặc định suy quyền ở `payments`.

### 19.4. Bộ event theo thời gian

```jsonl
{"id":"E01","time":"2026-12-14T08:47:00Z","source":"runtime","kind":"process.exec","pod_uid":"p-orders-01","container_id":"c-orders-01","action":"execve:/bin/sh","outcome":"success"}
{"id":"E02","time":"2026-12-14T08:47:05Z","source":"runtime","kind":"file.open","pod_uid":"p-orders-01","path":"/app/config/private.yaml","outcome":"success","bytes_read":"unknown"}
{"id":"E03","time":"2026-12-14T08:48:00Z","source":"cni","kind":"network.flow","pod_uid":"p-orders-01","dst":"198.51.100.20:443","bytes_out":2048,"backend_pod_uid":"unknown"}
{"id":"E04","time":"2026-12-14T08:49:30Z","source":"k8s-audit","kind":"api.request","principal":"system:serviceaccount:orders:orders-sa","resource":"deployments","namespace":"orders","name":"orders-worker","verb":"patch","http_status":200}
{"id":"E05","time":"2026-12-14T08:50:00Z","source":"k8s-resource-history","kind":"deployment.diff","namespace":"orders","name":"orders-worker","change":"image_digest_changed","authorized_change":"none-recorded"}
{"id":"E06","time":"2026-12-14T08:51:15Z","source":"k8s-audit","kind":"api.request","principal":"system:serviceaccount:orders:orders-sa","resource":"secrets","namespace":"payments","verb":"get","http_status":403}
{"id":"E07","time":"2026-12-14T08:52:10Z","source":"runtime","kind":"process.credential_change","pod_uid":"p-orders-01","request":"setresuid(euid=0)","outcome":"EPERM"}
{"id":"E08","time":"2026-12-14T08:53:05Z","source":"storage-audit","kind":"file.write","principal":"reports-sa","volume":"reports-rwx-pvc","path":"/reports/daily.csv","outcome":"success","exact_pod_uid":"unknown"}
{"id":"E09","time":"2026-12-14T08:54:00Z","source":"node-sensor-health","kind":"coverage.gap","node":"node-a","duration_sec":180,"start":"2026-12-14T08:54:00Z"}
{"id":"E10","time":"2026-12-14T08:57:30Z","source":"registry-audit","kind":"image.pull","pod_uid":"p-worker-09","digest":"sha256:APPROVED_DIGEST_FIXTURE","outcome":"success"}
{"id":"E11","time":"2026-12-14T09:03:00Z","source":"cloud-audit","kind":"objectstorage.ListObjects","principal":"orders-storage-reader","outcome":"success","bucket":"demo-orders"}
{"id":"E12","time":"2026-12-14T09:10:00Z","source":"cni","kind":"network.policy","pod_uid":"p-orders-01","destination":"search-service","outcome":"denied"}
```

**Cố ý thiết kế các bẫy diễn giải:** E03 có bytes nhưng backend Pod UID không rõ; E04/E05 xác minh thay Deployment desired state, chưa xác minh Pod mới đã chạy; E06 bị từ chối; E07 bị `EPERM`; E08 attribution chỉ tới `reports-sa` dùng chung, không xác định Pod nào ghi; E09 tạo blind interval; E10 có Pod UID không nằm trong bảng lịch sử và digest minh họa, không thể gán vào suspect rollout; E11 chỉ là `ListObjects`; E12 bị deny. Không được điền những dữ kiện thiếu bằng tưởng tượng.

### 19.5. Những gì fixture cho phép kết luận

| Asset | Kết luận tạm | Căn cứ |
|---|---|---|
| Pod `p-orders-01` | CONFIRMED_AFFECTED ở mức unexpected process/API-change scenario | E01, E04/E05 theo assumption no approved change |
| Deployment `orders/orders-worker` | CONFIRMED_AFFECTED desired state | E04 API response + E05 diff |
| Node `node-a` host integrity | INSUFFICIENT_EVIDENCE | No host takeover proof, E09 gap |
| Pods `p-cache-02`, `p-batch-03` | EXPOSED_POTENTIAL theo co-residence | Historical overlap, không có compromise evidence |
| CSI agent `p-agent-06` | EXPOSED_POTENTIAL node-level/privileged workload | Historical node co-residence, high-privilege sensitivity |
| Pod `p-pay-04` | Contacted/exposed qua network-level, compromise not proven | E03 destination/service attribution incomplete |
| Payment Secrets | NOT_OBSERVED/denied in stated API attempt | E06 403, nhưng không nói mọi attempts |
| `reports-rwx-pvc` | Access by reports SA confirmed, attacker link UNKNOWN | E08 attribution không biết exact Pod |
| Cloud orders bucket | List operation confirmed, data reading unknown | E11 |
| Node-c search | Denied by network policy in fixture | E12, không nói other routes |

### 19.6. Questions to preserve uncertainty

1. E04 có thể do actor khác dùng chung token `orders-sa` không?
2. E05 thay digest thành gì? Có signed/approved image không?
3. Controller đã tạo Pods mới từ changed Deployment chưa?
4. Flow E03 được backend nào nhận, có HTTP request log không?
5. File E02 có data classification nào; đã đọc bytes chưa?
6. E08 có phải hành động bình thường của reports writer, có source Pod identity không?
7. Sensor gap E09 che mất evidence về node host activity không?
8. Orders cloud role được dùng ở nơi khác hay bởi workload hiện tại?
9. E10 có liên quan không khi Pod UID khác và digest giả?
10. Có network/API/source telemetry độc lập để backfill gaps không?

## 20. Quy tắc thực hành an toàn và chấm evidence

### 20.1. Ba mức bài lab

- **Offline:** Chỉ suy luận từ fixture, bảng, pseudocode hoặc Python standard library dùng constants trong bộ nhớ.
- **Kubernetes read-only sandbox:** `kubectl auth can-i` và `kubectl get` trong namespace/Pod được cấp; không đọc Secrets/env/exec/host.
- **Tabletop incident:** Diễn tập quyết định, không thực hiện containment hay attack trên cluster.

Không có lab nào yêu cầu root, cluster-admin, exploit CVE, network scan, registry push, cloud token, mount Docker socket hoặc thay Pod Security policies.

### 20.2. Bằng chứng và hạn chế

Mỗi lab nộp:

```text
Scenario / scope:
  ...
Inputs (fixture version):
  ...
Known incident window UTC:
  ...
Confirmed assets/evidence IDs:
  ...
Potentially exposed assets/attack paths:
  ...
Not-observed-in-scope and coverage:
  ...
Unknowns and next evidence owners:
  ...
Containment proposal (NOT EXECUTED):
  ...
Impact/availability concerns:
  ...
Reviewer and risk acceptance:
  ...
```

Không ghi `executed=true` hay `PASS_K8S` chỉ vì code/output kỳ vọng xuất hiện trong tài liệu.

### 20.3. Positive và negative tests

Đánh giá một phương pháp scoping dựa trên:

1. **Positive:** Pod A thực sự overlap node-a trong interval, API patch success và diff phải được gán đúng.
2. **Negative:** Pod khác node chỉ có flow không bị gắn “node kernel compromised”.
3. **Negative:** `403`/`EPERM` không được gắn unauthorized success.
4. **Negative:** Pod lifecycle sau incident không được tự coi co-resident tại T0.
5. **Unknown:** Sensor gap hoặc missing Pod UID phải trả uncertainty, không false clean.
6. **Data privacy:** Không in token, Secret.data, kubeconfig, customer file content.

### 20.4. Báo cáo test evidence nên cụ thể

Một câu có ích là: “Với fixture v1, E04+E05 xác nhận Deployment orders-worker bị patch, nhưng E03 chỉ là Pod-level flow nên chưa kết luận payments Pod compromised; E09 làm node integrity scope không đủ chứng cứ.”

Một câu không đủ là: “Script PASS, hệ thống an toàn.”

## 21. Lab A — Vẽ attack graph và lập bảng phạm vi thủ công

### 21.1. Mục tiêu và giới hạn

Lab A **100% offline**, không cần container/cluster. Dùng ``19.2–19.4, phân loại mỗi tài sản và attack path theo evidence.

### 21.2. Bước A1 — Chọn T0, T1 và sơ đồ node

```text
Incident window = [08:45, 09:15) UTC.

node-a:
  p-orders-01 [08:00, 10:30) -> overlap YES
  p-cache-02  [07:30, 09:20) -> overlap YES
  p-batch-03  [08:48, 08:54) -> overlap YES
  p-agent-06  [06:00, 12:00) -> overlap YES

node-b:
  p-pay-04     [06:00, 11:00) -> not same node
  p-orders-05  [10:31, 12:00) -> not same node at T0

node-c:
  p-search-07 [06:00, 10:00) -> not same node

node-d:
  p-pay-08    [09:30, 10:15) -> outside initial interval
```

Với `p-batch-03`, kết luận đúng là **co-resident at 08:48–08:54** dù đã kết thúc trước 09:15 và không còn xuất hiện trong current Pod listing.

### 21.3. Bước A2 — Phân loại edges

| Edge | Phân loại | Chứng cứ | Kết luận |
|---|---|---|---|
| orders Pod → node-a | Shared kernel/host | Placement, no host exploit proof | Exposure, not host compromise |
| orders Pod → cache Pod | Co-resident + shared PVC | Placement/mounts | Potential, no confirmed lateral movement |
| orders Pod → short Job | Historical co-residence | Overlap interval | Potential, historical workload |
| orders Pod → payments service | Network | E03 | Contacted service, Pod backend unknown |
| orders SA → orders Deployment | Kubernetes API | E04/E05 | Confirmed unauthorized desired-state change in fixture |
| orders SA → payments Secret | Kubernetes API | E06 403 | Attempt denied |
| orders Pod → host root | Privilege transition | E07 EPERM | No successful escalation shown |
| reports SA → RWX file | Storage | E08 | Write success; exact Pod and relation to attacker unknown |
| orders cloud role → bucket | Cloud API | E11 | List success; content download unproven |
| orders Pod → search service | Network | E12 denied | Attempt denied via recorded path |

### 21.4. Bước A3 — Phân chia affected và exposed sets

```yaml
# EXPECTED EXERCISE OUTPUT — not an actual incident.
confirmed:
  - p-orders-01-unexpected-process
  - orders-orders-worker-deployment-change
exposed_potential:
  - node-a-co-resident-workloads
  - reports-shared-pvc
  - payments-service-network-path
  - cloud-orders-storage-role
uncertain:
  - host-root-integrity
  - payments-backend-pod-attribution
  - reports-sa-writer-exact-pod
  - customer-data-exfiltration
  - actions-during-sensor-gap
denied_observations:
  - payments-secret-get-403
  - process-euid0-EPERM
  - search-network-policy-deny
```

### 21.5. Bước A4 — Đề xuất evidence kế tiếp

1. Kubernetes audit/resource history cho changed Deployment và Pod creations.
2. API audit các calls khác của `orders-sa` và token validity/exposure.
3. CNI/proxy/destination logs để map flow E03 tới backend.
4. Remote host integrity/cloud instance logs cho node-a, đặc biệt E09 gap.
5. CSI/storage audit để xác định exact writer của E08.
6. Cloud data-plane audit để xem `GetObject` sau E11 hay không.
7. Registry/image digest verification và CI approvals cho worker deployment.
8. Secrets management owner review data access and rotation need.

### 21.6. Điều kiện đạt Lab A

Đúng interval, không gộp node impact với API impact, không đánh dấu all co-resident Pods compromised, không suy exfil từ bytes, và giữ đủ UNKNOWNs; có next evidence owner và containment proposal tương xứng.

## 22. Lab B — Python offline để tính co-residence và scope

### 22.1. Mục tiêu

Script chỉ dùng **standard library**, hardcoded fixture trong bộ nhớ; **không** đọc/ghi file, gọi Kubernetes/cloud API, chạy Docker, mở network hoặc có các hoạt động đối với host. Worker **không thực thi** code; người học có thể lưu vào file tên `incident_scope_lab.py` trong môi trường học riêng và chạy nếu được phép.

### 22.2. Script hoàn chỉnh

```python
#!/usr/bin/env python3
"""Offline blast-radius scope simulation. No filesystem or network activity."""

from datetime import datetime


def utc(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


PODS = [
    {"uid": "p-orders-01", "node": "node-a", "start": "2026-12-14T08:00:00Z",
     "end": "2026-12-14T10:30:00Z"},
    {"uid": "p-cache-02", "node": "node-a", "start": "2026-12-14T07:30:00Z",
     "end": "2026-12-14T09:20:00Z"},
    {"uid": "p-batch-03", "node": "node-a", "start": "2026-12-14T08:48:00Z",
     "end": "2026-12-14T08:54:00Z"},
    {"uid": "p-pay-04", "node": "node-b", "start": "2026-12-14T06:00:00Z",
     "end": "2026-12-14T11:00:00Z"},
    {"uid": "p-orders-05", "node": "node-b", "start": "2026-12-14T10:31:00Z",
     "end": "2026-12-14T12:00:00Z"},
    {"uid": "p-agent-06", "node": "node-a", "start": "2026-12-14T06:00:00Z",
     "end": "2026-12-14T12:00:00Z"},
    {"uid": "p-search-07", "node": "node-c", "start": "2026-12-14T06:00:00Z",
     "end": "2026-12-14T10:00:00Z"},
    {"uid": "p-pay-08", "node": "node-d", "start": "2026-12-14T09:30:00Z",
     "end": "2026-12-14T10:15:00Z"},
]

INCIDENT_START = utc("2026-12-14T08:45:00Z")
INCIDENT_END = utc("2026-12-14T09:15:00Z")
SUSPECT_NODE = "node-a"
INITIAL_POD = "p-orders-01"


def overlaps(pod, start, end):
    """Use [start, end) intervals; an absent end means still running."""
    pod_start = utc(pod["start"])
    pod_end = utc(pod["end"]) if pod["end"] is not None else None
    return pod_start < end and (pod_end is None or pod_end > start)


def co_residents(pods, node, start, end, initial_uid):
    return sorted(
        p["uid"] for p in pods
        if p["node"] == node
        and p["uid"] != initial_uid
        and overlaps(p, start, end)
    )


PEERS = co_residents(PODS, SUSPECT_NODE,
                     INCIDENT_START, INCIDENT_END, INITIAL_POD)
assert PEERS == ["p-agent-06", "p-batch-03", "p-cache-02"]
assert "p-pay-04" not in PEERS      # Other node, even if network reachable.
assert "p-orders-05" not in PEERS   # Later replacement on other node.


EVIDENCE = [
    {"id": "E04", "kind": "api.patch", "asset": "orders-worker",
     "status": 200},
    {"id": "E06", "kind": "api.get_secret", "asset": "payments-secret",
     "status": 403},
    {"id": "E07", "kind": "process.seteuid0", "asset": "host-root",
     "status": "EPERM"},
    {"id": "E03", "kind": "network.flow", "asset": "payments-service",
     "status": "bytes-observed"},
]


def classify(record):
    if record["status"] in (403, "EPERM"):
        return "DENIED_ATTEMPT"
    if record["kind"] == "api.patch" and record["status"] == 200:
        return "API_WRITE_SUCCESS_CHECK_RESOURCE_DIFF"
    if record["kind"] == "network.flow":
        return "CONTACT_OBSERVED_PEER_COMPROMISE_UNPROVEN"
    return "INSUFFICIENT_EVIDENCE"


DECISIONS = {r["id"]: classify(r) for r in EVIDENCE}
assert DECISIONS["E04"] == "API_WRITE_SUCCESS_CHECK_RESOURCE_DIFF"
assert DECISIONS["E06"] == "DENIED_ATTEMPT"
assert DECISIONS["E07"] == "DENIED_ATTEMPT"
assert DECISIONS["E03"] == "CONTACT_OBSERVED_PEER_COMPROMISE_UNPROVEN"

print("Historical co-residents:", PEERS)
for event_id in sorted(DECISIONS):
    print(event_id, "=>", DECISIONS[event_id])
print("LAB PASS")
```

### 22.3. Expected output

```text
Historical co-residents: ['p-agent-06', 'p-batch-03', 'p-cache-02']
E03 => CONTACT_OBSERVED_PEER_COMPROMISE_UNPROVEN
E04 => API_WRITE_SUCCESS_CHECK_RESOURCE_DIFF
E06 => DENIED_ATTEMPT
E07 => DENIED_ATTEMPT
LAB PASS
```

Output trên là **kết quả dự kiến**, không phải kết quả worker đã chạy trên filesystem/cluster.

### 22.4. Script chưa đủ cho sản xuất vì sao?

- Node name có thể được tái sử dụng; thiếu node UID/provider ID/boot identity.
- Pod start/end time có thể không đáng tin nếu event history thiếu.
- API `200` có thể chỉ là status; cần object diff/resourceVersion và actor identity.
- Flow evidence thiếu backend Pod UID, NAT/Service attribution.
- Không xử lý source clock skew, ingestion lag hoặc event loss.
- Không mô hình quyền RBAC, cloud IAM/PVC và data classification đầy đủ.
- Không tự xác định whether initial shell is malicious.
- Không có forensic chain-of-custody hoặc sensitive data handling.

### 22.5. Negative tests mở rộng

1. Đổi p-batch-03 start thành 09:16 → không còn overlap incident.
2. Đổi p-cache-02 end thành 08:44 → không còn overlap.
3. Thêm Pod same node từ 09:15 trở đi → do half-open intervals không tính.
4. Thêm Pod cùng node tên giống nhưng UID khác → vẫn là instance khác.
5. Thêm `end: None` cho Pod đang chạy → overlap theo start.
6. Đổi `E06.status` từ 403 sang 200 → không tự gán CONFIRMED compromise; cần xem resource/data audit.
7. Đổi `E07.status` thành success → mở điều tra credential transition; không tự suy host-root nếu là userns.
8. Thêm Pod trên node-b nhưng share PVC → co-resident test không bắt, cần separate storage graph.
9. Thêm sensor gap 180 giây → không được dùng “no host activity” như proof sạch.
10. Tạo report JSON chỉ chứa synthetic data, không có token/Secret data.

### 22.6. Điều kiện đạt

Học viên phải hiểu script trả **historical overlap**, không chứng minh compromise. Những event denied vẫn phải được ghi nhưng không gán successful action; flow không chứng minh service takeover. Mọi suy luận ngoài input cần marked `UNKNOWN`.

## 23. Lab C — Kubernetes chỉ đọc: inventory hiện tại và giới hạn của nó

### 23.1. Điều kiện bắt buộc

Lab C **tùy chọn**, chỉ khi operator đã cung cấp một Kubernetes **sandbox** và namespace `ir-scope-lab` với RBAC đọc được phép. Không yêu cầu sửa RBAC, cluster-wide access, live network scanning, `kubectl exec`, `kubectl debug`, token access hoặc force deletion. Nếu không được cấp quyền, dùng Lab A/B.

### 23.2. Bước C1 — Xác nhận quyền thay vì thử bypass

```bash
# Chỉ hỏi quyền principal hiện có. Không tạo quyền mới.
kubectl auth can-i get pods -n ir-scope-lab
kubectl auth can-i get events -n ir-scope-lab
kubectl auth can-i get deployments -n ir-scope-lab
```

Nếu `no` hoặc `Forbidden`, dừng phần query tương ứng và nhờ platform owner cung cấp **sanitized metadata**. Không sử dụng `--as=system:admin` hay kubeconfig khác để “kiểm tra cho đủ”.

### 23.3. Bước C2 — Pod UID, node và container lifecycle

```bash
# Metadata một Pod trong namespace lab, không dump env/Secrets.
kubectl get pod POD_NAME -n ir-scope-lab \
  -o jsonpath='{.metadata.name}{"\t"}{.metadata.uid}{"\t"}{.spec.nodeName}{"\t"}{.status.phase}{"\n"}'

# Container IDs/restart counts phục vụ correlation.
kubectl get pod POD_NAME -n ir-scope-lab \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{"\t"}{.containerID}{"\t"}{.restartCount}{"\n"}{end}'

# ServiceAccount name, không đọc token.
kubectl get pod POD_NAME -n ir-scope-lab \
  -o jsonpath='{.spec.serviceAccountName}{"\t"}{.spec.automountServiceAccountToken}{"\n"}'
```

**Giới hạn:** `automountServiceAccountToken` trống có thể nghĩa không khai báo; cần xét default và projected volumes theo policy, không tự coi không có token. Pod status hiện tại không có full historical container IDs khi old instances đã bị thu dọn.

### 23.4. Bước C3 — Pod Events

```bash
# Chỉ khi được phép xem Events namespace lab.
kubectl get events -n ir-scope-lab \
  --field-selector involvedObject.name=POD_NAME \
  --sort-by=.lastTimestamp
```

Events giúp xem FailedScheduling, Started, BackOff, Killing và lifecycle hints, nhưng Kubernetes Events có TTL/aggregation và khác phiên bản; không phải forensic archive. `Pod Running` không chứng minh node integrity hay absence of lateral movement.

### 23.5. Bước C4 — Workload controller metadata

```bash
# Đọc một Deployment do operator chỉ định.
kubectl get deployment DEPLOYMENT_NAME -n ir-scope-lab \
  -o jsonpath='{.metadata.name}{"\t"}{.metadata.generation}{"\t"}{.status.observedGeneration}{"\n"}'

# Container image ref của template, không phải digest đã pull vào mọi node.
kubectl get deployment DEPLOYMENT_NAME -n ir-scope-lab \
  -o jsonpath='{range .spec.template.spec.containers[*]}{.name}{"\t"}{.image}{"\n"}{end}'
```

Deployment `.spec.template` là desired state; Pod có thể bị admission deny, fail image pull, chưa schedule hoặc dùng runtime image ID khác. Không suy actual binary/digest từ image tag template.

### 23.6. Bước C5 — Lập inventory evidence

| Field hiện có | Dùng để | Không dùng để |
|---|---|---|
| `metadata.uid` | Join sự kiện Pod instance | Xác nhận container process đã bị compromise |
| `spec.nodeName` | Node assignment hiện tại | Tái tạo lịch sử mọi Pods đã xóa |
| `containerID` | Nhận dạng running/recent instance | Suy mọi container IDs trước restart |
| `restartCount` | Gợi ý lifecycle | Chứng minh compromise hoặc forensic cause |
| `serviceAccountName` | Gắn principal/RoleBinding graph | Khẳng định token bị dùng |
| `template.spec.containers[*].image` | Intent của Deployment | Xác nhận signed digest đã chạy |
| Kubernetes Events | Lifecycle hints | Full kernel/syscall/network audit |

### 23.7. Bước C6 — Điều cần nhờ operator cung cấp

Để tái tạo co-residence thực:

- Historical Pod UID/node assignment with start/end.
- Node instance UID/provider ID and creation times.
- Container runtime lifecycle/Pod deletion retention.
- Kubernetes API audit cho Pod creations/deletions/rollouts.
- CNI flow maps/network policies trong incident window.
- Sensor coverage/drops và source clocks.

Không tự có dữ liệu này thì báo `HISTORICAL_SCOPE_NOT_VERIFIED`. **Không chạy cluster-admin scripts để quét nodes**.

### 23.8. Bài nộp

Viết bảng field nào được quan sát thực ở sandbox và field nào là historical requirement chưa có. Có thể đạt Lab C bằng cách đánh dấu gap đúng, không cần “lấy đủ mọi Pod” bằng quyền vượt phạm vi.

## 24. Lab D — Ma trận RBAC/storage/network tĩnh, không sử dụng credentials

### 24.1. Mục tiêu

Lab D chỉ dùng fixture metadata mục 19, không đọc Kubernetes Secret.data hoặc thử gọi cloud APIs thật. Mục tiêu là nhận biết **một asset có thể có nhiều đường exposure** và phân biệt đường có evidence thành công với đường chưa được kiểm chứng.

### 24.2. Ma trận quyền và đường tiếp cận

| Điểm xuất phát | Tài sản đích | Đường có thể có | Evidence | Kết luận |
|---|---|---|---|---|
| orders app process | orders Deployment | SA patch quyền orders | E04/E05 | Desired state change confirmed |
| orders app process | payments Secret | SA không có grant phù hợp | E06 403 | Denied attempt |
| orders app process | reports RWX data | Read-only mount theo fixture | Mount metadata, no direct write by orders | Read exposure, write unproven |
| orders app process | payments service | NetworkPolicy allows | E03 flow | Contact observed, compromise unproven |
| orders app process | search service | Policy denies | E12 | Recorded attempt denied |
| orders cloud role | orders bucket | Cloud IAM grants | E11 ListObjects success | List access, file read unknown |
| reports SA | reports RWX file | Storage backend write allowed | E08 | File written by reports SA, exact Pod unknown |
| compromised host node-a | p-agent-06 | Co-residency | Only placement/gap | Node compromise unproven |

### 24.3. Bài tập phân biệt quyền

1. `orders-sa` có `patch deployments in orders`: quyền có cho `patch deployments in payments` không?
2. `payments Secret` query bị 403: có đủ loại trừ mọi đường tới payments không?
3. orders mount RWX backend read-only: có bằng chứng writer orders sửa reports file không?
4. E08 source `reports-sa` được share giữa hai Pods: gán exact writer thế nào?
5. E03 network bytes tới payments service: những chứng cứ nào cần để xác định backend Pod?
6. Cloud `ListObjects` chứng minh `GetObject` không?
7. Khi Pod A không mount token nhưng có injected cloud credential, cần mở scope ở đâu?
8. Dùng current NetworkPolicy để suy rules ở T0 có sai không?

### 24.4. Phân tích một thay đổi giả lập

Thay `orders-sa` RBAC thêm `get secrets in payments` **trong bảng giấy**, không apply:

```yaml
# COUNTERFACTUAL MODEL ONLY — do not apply to Kubernetes.
change:
  identity: orders-sa
  added_permission: "get secrets in payments"
  effective_from: "2026-12-14T08:40:00Z"
assessment:
  payments_secret: EXPOSED_POTENTIAL
  observed_use: "revisit E06 and other API audit, not auto-confirmed"
  scope: "payments namespace and any downstream key consumers"
```

Nếu grant tồn tại từ T0, exposure tăng; nhưng E06 403 vẫn là event bị từ chối trong fixture. Phải giải thích vì sao grant giả định và observed API denial mâu thuẫn, cần xem timestamp/token validity/admission/API error/authz chain—**không sửa lại E06 thành 200 để làm đẹp story**.

### 24.5. Phân tích storage counterfactual

Nếu orders Pod được thêm writable mount tới reports PVC lúc 08:46, risk data tampering tăng. Nhưng để xác nhận reports file bị đổi do orders process vẫn cần file operation outcome/storage audit/UID backend hoặc artifact digest. Shared volume **không** thay thế attribution evidence.

### 24.6. Yêu cầu xác minh

Người học phải nộp affected/exposed/unknown sets trước và sau giả định, nêu nguồn quyền, hướng dẫn kiểm tra được phân quyền và hạn chế privacy. Không dùng real token, file content hoặc active permission changes.

## 25. Lab E — Tabletop node suspected, buộc chọn containment có trách nhiệm

### 25.1. Kịch bản mở rộng

Từ fixture mục 19, incident commander nhận thêm:

```text
09:16  Host integrity monitor từ hệ thống độc lập ghi đổi file node runtime config.
09:18  Platform owner xác nhận không có maintenance/change approval.
09:19  Cloud audit ghi node service principal gọi một API không thường dùng.
09:20  CSI agent trên node-a vẫn phục vụ reports PVC.
09:21  Business owner nói orders API là dịch vụ tier-1, cấm downtime bất ngờ.
09:22  Proposed action: drain node-a ngay và xóa tất cả Pods.
```

Đây là **tabletop**, không phải evidence thật và không yêu cầu chạy `drain`.

### 25.2. Câu hỏi dẫn dắt

1. Host integrity change + no approval có đủ CONFIRMED node compromise không, hay cần thêm forensic source?
2. Các co-resident Pods lịch sử nào cần scope; p-batch-03 đã biến mất thì sao?
3. Node CSI agent có thể đã tiếp cận PVC/credentials nào?
4. Drain trước khi preserve evidence gây hậu quả gì?
5. Drain có đưa Pods suspect tới node sạch và làm lây artifact/token không?
6. Network isolate/fence node có thể cắt DB/CSI/control-plane thế nào?
7. Orders tier-1 nên phối hợp HA/traffic shift/PDB/SLI với ai?
8. Nếu node-root suspected, local sensor logs còn đáng tin độc lập không?
9. Cần revoke kubelet/node/cloud credentials nào theo exposure?
10. Mỗi tenant/payment/CI workload ở khác node có cần rotate không?
11. Reimage node sau preservation giải quyết gì, chưa giải quyết gì?
12. Khi nào có thể cho node pool nhận workloads mới?

### 25.3. Câu trả lời dạng khung

**P0 — Contain ongoing impact:** Incident commander và platform/owner xác định biện pháp ít phá hủy đủ giảm khả năng tiếp tục xâm nhập, có thể hạn chế ingress/egress/identity trước một node drain không có kế hoạch.

**P1 — Preserve independent evidence:** Remote integrity monitor, API/cloud audit, network flows, node/node service account config history; khi cần host forensics phải do người có quyền thực hiện và ghi chain of custody.

**P2 — Historical peer scope:** p-cache-02, p-batch-03, p-agent-06, p-orders-01 trên node-a trong window; thêm những Pods khác theo inventory thực. Không coi pay Pod node-b host compromised chỉ vì service flow.

**P3 — Identity/data review:** Node principal, kubelet/CSI credentials, PV mounts, registry tokens, cloud IAM and shared PVC readers/writers.

**P4 — Controlled isolation/recovery:** Phối hợp business availability, PDBs, replica capacity; không tự drain nếu nó đẩy suspect image/identity sang nodes khác. Rebuild node từ trusted image theo forensic/IR approval.

**P5 — Validate and communicate:** Evidence-based status cho mỗi asset, security controls, signature/digest, registry, node image, runtime sensors và data integrity; ghi unknown/limitations.

### 25.4. Decision table

| Hành động đề xuất | Giá trị | Điều kiện/nhược điểm |
|---|---|---|
| Cordon suspect node | Tránh scheduler đặt Pods mới | Existing Pods vẫn chạy |
| Preserve forensic artifacts | Giữ root cause/evidence | Có thể kéo dài thời gian exposure, cần IR judgement |
| Network isolation scoped | Giảm egress/lateral | Có thể cắt monitoring/cluster connectivity |
| Revoke cloud/node principal | Chặn API misuse | Có thể ngắt CSI/CNI/managed services |
| Drain/evict Pods | Chuyển workload/giảm node occupancy | Có nguy cơ lan code/credential sang nodes mới |
| Reimage node | Khôi phục host OS trust | Dữ liệu/identities/registry artifacts ngoài node vẫn cần xử lý |
| Restore from verified images | Giảm supply-chain risk | Không chữa source/CI/signing compromise nếu còn |
| Verify all peers individually | Đánh giá impact cụ thể | Thiếu logs có thể phải giữ precautionary scope |

### 25.5. Mẫu quyết định tabletop

```yaml
# TABLETOP FIXTURE; no actions were executed.
incident_id: IR-SCOPE-NODE-LAB-007
new_evidence:
  - independent-host-integrity-alert
  - unapproved-node-runtime-config-change
  - abnormal-node-cloud-principal-use
node_scope: SUSPECTED_AFFECTED_HIGH_PRIORITY
co_resident_pods:
  - p-orders-01
  - p-cache-02
  - p-batch-03
  - p-agent-06
containment_plan:
  owner: incident-commander-and-platform
  change_required: true
  preserve_evidence_first_when_safe: true
  assess_service_availability: true
  prevent_silent-redeploy-of-suspect-artifact: true
recovery:
  - verify-node-root-of-trust
  - rotate-exposed-identities
  - audit-pvc-and-service-access
  - controlled-rebuild-and-smoke-tests
status: NEEDS_APPROVAL_AND_MORE_EVIDENCE
```

### 25.6. Điều kiện đạt

Không tự chạy lệnh production, không chọn “xóa tất cả Pods ngay” thiếu phê duyệt, không quên historical short-lived Pods, không coi node-a compromise là proof cluster-admin compromised và có kế hoạch bảo toàn evidence/khôi phục danh tính/các volumes.

## 26. Troubleshooting khi scope không nhất quán hoặc thiếu dữ liệu

### 26.1. Ma trận triệu chứng

| Triệu chứng | Giả thuyết/cạm bẫy | Kiểm chứng ít rủi ro |
|---|---|---|
| `kubectl get pods` không thấy short Job | Pod đã terminate/TTL cleanup | Historical API audit/CRI/collector cache |
| Hai Pods cùng tên nhưng events khác | Pod recreate/UID mới | Compare Pod UID/creation timestamps |
| Node name xuất hiện lại sau reimage | Node identity bị tái sử dụng | Node UID/provider ID/instance history |
| One node shows zero events | Sensor offline/filter/kernel hook lỗi | Heartbeat, attach status, remote logs, drops |
| Events đảo thời gian | Clock skew/ingest lag | Source clocks/occurred_at/ingested_at |
| File open event không có bytes | Syscall event chỉ open FD | Read/FD tracking and application audit |
| Network flow tới Service B, Pod B không có logs | NAT/backend ambiguity, missing logs | Service→Endpoint history/proxy audit |
| 403 API audit nhưng RBAC hiện tại cho phép | RBAC changed sau incident, token invalid, other admission/authorization layer | Permission history, userInfo, response/stage |
| Cloud role API dùng sau khi Pod bị xóa | Copied token, another workload sharing principal, provider lag | Identity issuance/use audit and source mapping |
| Node runtime socket được mount nhưng không có action | Exposure có thể có, no observed misuse | Actual mount perms, runtime audit, incident window |
| RuntimeClass tên sandbox nhưng kernel event thiếu | Guest isolation/host probe blind spot | Handler/VM and guest observability evidence |
| Multiple alerts chỉ từ một event | Duplicate shipping/multiple detectors | Event IDs/source independence, dedupe |
| Sensor report success nhưng API denied | Khác actions/layers, incorrect correlation | Actor/resource/time and outcome per source |
| Egress flow bytes lớn không khớp app log | Proxy/NAT/sidecar, clock skew | CNI/proxy/service logs, payload not assumed |
| RWX PVC write không biết Pod nào | Shared SA/UID/backend audit thiếu | CSI mount history/FS audit/process evidence |
| Image tag trùng nhưng digests khác | Mutable tag/pull time | Runtime image IDs, registry manifest audit |
| Pod Running nhưng Deployment spec suspect | Rollout incomplete/multiple ReplicaSets | Pod ownership/digests/revisions |
| API audit có `create Pod` nhưng Pod không tồn tại | Admission deny, controller cleanup, TTL | Response status, audit stage, lifecycle |
| Payment Pod khác node bị gọi | Network path có, host kernel khác | Distinguish service impact from node takeover |
| Analyst không có RBAC xem namespace khác | Access boundary đúng | Ask platform owner for sanitized evidence |
| CSI system agent shared node | High host privileges/required co-residence | Driver/agent owner and node isolation |
| Storage snapshots vẫn chứa suspect data | Backups persist beyond Pod | Backup owner/retention/restore inventory |
| Response team disagree on “compromised” | Đang trộn exposure với confirmed actions | Common status taxonomy/evidence ID |
| Node sensor logs có thể bị sửa | Suspected host compromise | Independent API/cloud/network/remote logs |

### 26.2. Diagnostic decision tree

```mermaid
flowchart TD
  A["New suspect peer/workload"]
  B{"Same host instance during incident?"}
  C["Check historical Pod UID/node interval"]
  D{"Independent network/API/storage/supply path?"}
  E["Check flow/permissions/mounts/digest history"]
  F{"Actual unauthorized action observed?"}
  G["Gather outcome, resource diff, data/host evidence"]
  H["CONFIRMED_AFFECTED if evidence sufficiently strong"]
  I["EXPOSED_POTENTIAL or SUSPECTED_AFFECTED"]
  J{"Telemetry reliable/complete?"}
  K["INSUFFICIENT_EVIDENCE; prioritize independent sources"]
  L["NOT_OBSERVED_IN_SCOPE; record exact query bounds"]
  A --> B
  B -->|"Unknown"| C --> D
  B -->|"Yes/No"| D
  D -->|"Unknown"| E --> F
  D -->|"Yes/No"| F
  F -->|"Yes"| G --> H
  F -->|"No/uncertain"| I --> J
  J -->|"No"| K
  J -->|"Yes"| L
```

**Sơ đồ đơn giản hóa**: Có thể có evidence compromise trực tiếp dù không biết node placement, và một asset có thể có nhiều đường/nhãn đồng thời. Không dùng sơ đồ làm policy engine tự động delete workloads.

### 26.3. Khi Pod đã bị xóa

Không tạo lại Pod với image suspect để “lấy log”. Dùng:

- Kubernetes API audit (Pod creation/deletion, owner reference).
- Centralized container logs/process telemetry đã lưu.
- CRI/container lifecycle records nếu có.
- GitOps/Deployment/ReplicaSet/Job history.
- Node/instance schedule lifecycle.
- Network/cloud/storage events giữ theo TTL.

Nếu không thể khôi phục Pod UID/node interval, ghi gap; không suy từ Pod name hiện tại.

### 26.4. Khi nghi bị xóa/đổi logs

Một attacker có host-root có thể sửa local files hoặc ngăn collector. Kiểm tra:

1. Central collector heartbeat và last event time.
2. Node sensor kernel hook attach/drop metrics.
3. Kubernetes API/cloud audit không nằm trên host.
4. Network flow/proxy logs ở independent infrastructure.
5. Image/node config hashes signed/versioned.
6. Tamper events và RBAC changes lên monitoring components.

Không tìm cách sửa tình trạng thiếu logs bằng việc chạy privileged debug Pod tự phát trên node đã nghi compromised.

### 26.5. Khi RBAC báo Forbidden nhưng user tưởng có quyền

`kubectl auth can-i` thể hiện authorization cho caller/resource/namespace tại thời điểm đó; không tái tạo grants historical. Nếu analyst thiếu quyền đọc Pods trên namespace payments, đó là security boundary cần tôn trọng. Nhờ authorized team trích xuất sanitized Pod UID/owner/time/volume metadata, không mượn token/impersonate privileged accounts.

### 26.6. Khi có nhiều data planes

Một Service B có thể đi qua ingress, egress proxy, mesh, load balancer, kube-proxy hoặc eBPF service routing. Source/destination IP/port thay; process B có thể không trực tiếp thấy source Pod A. Cần mapping time-aware và application request IDs. Nếu chưa có backend identity, kết luận ở **service-level**.

### 26.7. Khi chỉ có CVE finding

Vulnerability report cho kernel/CRI/image là evidence **exposure/prerequisite**, không phải successful exploit. Review version, configuration, vendor advisory, exploitability conditions và incident runtime indicators; vẫn patch/mitigate theo severity và business risk. Không chạy public exploit PoC trên production để xác nhận.

### 26.8. Khi “không có flow” nhưng API call xuất hiện

Network exporter có thể không bao phủ hostNetwork, in-cluster API route, proxy/guest VM, hoặc bị sensor loss. API audit độc lập có thể ghi request; không phủ nhận API audit vì không thấy flow. Kiểm tra nguồn/schema/time và xác nhận identity/response.

### 26.9. Khi co-resident Pods đã được chuyển nơi

Sau drain/restart, Pod B có thể đang node-b; vẫn cần historical placement ở node-a trước containment. Nếu node-a suspected host-root, từng ở đó trong window có potential exposure dù B hiện đã chạy ổn ở node mới. Review data/identities và image integrity của B trước khi đánh dấu recovered.

### 26.10. Khi một sự kiện có hai diễn giải hợp lý

Ví dụ E08 write từ reports SA dùng chung: có thể là `p-cache-02` bình thường hoặc `p-batch-03` hoặc token misuse. Không chọn điều khớp narrative ưa thích. Nêu giả thuyết, bằng chứng phân biệt (file inode/process/Pod UID, CSI logs, API/cloud source), và action owner.

## 27. Runbook tổng hợp cho incident commander và platform team

### 27.1. Pha 0 — Kích hoạt và bảo đảm an toàn

- Xác nhận incident owner/commander, contact points, secret/privacy owner và change authority.
- Đánh giá nguy cơ đang diễn ra: active exfiltration, API abuse, ransomware-like file writes, node compromise.
- Giới hạn trao đổi raw logs/keys tới kênh được phê duyệt.
- Ghi incident ID, T0 provisional, systems/tenants data classes.
- Nếu cần containment khẩn cấp trước forensic preservation, ghi reason và approval.

### 27.2. Pha 1 — Khoanh initial foothold

- Pod UID/container ID/node instance/boot/time, image digest, ServiceAccount, volumes, runtimeClassName.
- Runtime process/file/network events, API audit, application traces.
- Distinguish attempted vs successful operations.
- Confirm owner expected behavior/maintenance windows.
- Mark sensor coverage/time gaps.

### 27.3. Pha 2 — Compute/node scope

- Xác định host interfaces/privileged capabilities; node-root evidence?
- Historical co-residents in affected time window.
- CSI/CNI/agent privileges và node identity exposure.
- Independent host integrity/log sources; possible forensic restrictions.
- Node containment/rebuild strategy với scheduler/PDB/HA review.

### 27.4. Pha 3 — Network/service scope

- Flows and destination services, CNI verdicts/NAT/mesh backends.
- Application/server-side audit and database request logs.
- Identify contacted vs unauthorized action vs RCE evidence.
- Check actual network policy at T0 and exceptions.
- Include cross-node service risk but don't imply kernel compromise.

### 27.5. Pha 4 — Identity/control plane scope

- ServiceAccount token mounts/validity/RBAC history.
- Kubernetes API audit verbs/resources/stages/outcomes and Deployment/Pod diffs.
- Cloud IAM federation/metadata paths, cloud API/data-plane audit.
- Registry/CI/GitOps/signing credentials and shared identities.
- Revoke/rotate based on effective exposure and service dependencies.

### 27.6. Pha 5 — Storage/supply-chain scope

- PVC/PV, RWX/ACL, CSI mount and file audit history.
- Data sensitivity/readers/writers/snapshots/backups.
- Image digest/signature and registry pull/push history.
- Downstream consumers/Jobs and artifact integrity.
- Decide if data restore/cache invalidation or rollout freeze needed.

### 27.7. Pha 6 — Containment decisions

- Match each action to a documented attack path and expected effect.
- Coordinate service owners, PDB/replica capacity and business SLAs.
- Avoid automatic delete/drain/fallback that spreads suspect images.
- Preserve evidence before irreversible operations when safe.
- Restrict raw evidence access and prevent accidental credential logging.
- Record action/time/approver/rollback/verification.

### 27.8. Pha 7 — Recovery và xác minh

- Rebuild node/control components from trusted supply chain when trust lost.
- Patch kernel/runtime/CSI/CNI/app and verify configuration.
- Rotate exposed credentials and review RBAC/IAM.
- Recover/validate data and artifacts before reconnecting workloads.
- Recreate Pods from pinned signed images on approved nodes/runtimes.
- Validate NetworkPolicy/storage identity/access negative tests.
- Verify monitoring/API/cloud logs coverage and incident closing criteria.

### 27.9. Pha 8 — Postmortem và công bố phạm vi

- Cập nhật affected/exposed/unknown assets và confidence.
- Giải thích root cause, detection delays và event gaps.
- Tách confirmed customer impact khỏi potential exposure.
- Ghi decisions thay đổi theo chứng cứ và thời gian.
- Tạo action owners với deadlines, retrospective controls, retest triggers.
- Notification/legal/privacy decisions được thực hiện bởi owners chuyên trách.

### 27.10. Mẫu phiếu trạng thái mỗi tài sản

```yaml
# DOCUMENTATION FIXTURE, not production incident data.
asset_id: p-cache-02
asset_type: kubernetes-pod
incident: IR-SCOPE-LAB-007
time_window: "2026-12-14T08:45Z/2026-12-14T09:15Z"
relationships:
  - same_node_instance_as_initial_pod
  - shared_volume_reports_rwx
classification: EXPOSED_POTENTIAL
confirmed_compromise: false
evidence:
  - historical-node-overlap
  - volume-mount-inventory
evidence_gaps:
  - node-integrity-during-sensor-outage
  - exact-storage-file-write-attribution
containment_decision: "platform-owner-review"
recovery_decision: "not-yet-final"
owner: platform-security
updated_at: "2026-12-14T12:00:00Z"
```

Không hiểu `confirmed_compromise: false` là đã chứng minh an toàn: classification EXPOSED và evidence gaps vẫn tồn tại.

### 27.11. Kiểm tra đủ điều kiện đóng phạm vi

| Chủ đề | Dấu hiệu đạt |
|---|---|
| Initial foothold | Process/resource evidence và root cause đã được xác định hoặc uncertainty được phê duyệt |
| Node trust | Host integrity/rebuild/patch bằng nguồn tin cậy và peers đã được đánh giá |
| Cross-workload | Historical co-residents + API/network/storage/supply-chain paths reviewed |
| Credentials | Exposure inventory, revocation/rotation, access audit and owner signoff |
| Data integrity | Sensitive files/PVC/DB/object store assessed, restore verified if needed |
| CI/registry | Provenance/signatures/digests/promotion and downstream rollout checked |
| Telemetry | Known coverage/gap, independent sources and alerts restored |
| Service operations | Recovery/rollback/app readiness/data correctness confirmed |
| Communications | Confirmed vs potential impact separated; legal/privacy decisions recorded |

Đừng đóng incident chỉ vì “alerts stopped” hoặc “Pods Running”; attacker có thể đã lấy token ngoài cluster hoặc artifact suspect còn trong registry.

## 28. Mười bốn tình huống thực tế

### Tình huống A — Shell RCE được nghi trong web Pod

**Dữ kiện:** Web process spawn `/bin/sh` ngoài baseline. Pod non-root, capabilities drop ALL, seccomp RuntimeDefault, không thấy host-level events. Một quản lý kết luận: “Toàn node đã bị chiếm”.

**Phân tích:** Shell thực thi trong Pod là tín hiệu cần điều tra; thiếu evidence host boundary failure. Hardening giảm một số nguy cơ, không chứng minh impossible escape. Node status nên là `NO_HOST_INDICATOR_WITH_KNOWN_COVERAGE` hoặc `INSUFFICIENT_EVIDENCE` nếu coverage thiếu, không CONFIRMED.

**Hành động:** Process lineage, file/network events, SA volumes, node host integrity from independent source và historical peer mapping. Contain app risk theo owner, không reimage node bừa bãi chỉ từ shell event.

### Tình huống B — Runtime socket được mount vào Pod

**Dữ kiện:** Một build Pod chạy non-root nhưng Docker socket của rootful daemon được mount RW; attacker-controlled CI script bị nghi thực thi.

**Nguy cơ:** Socket access có thể trao quyền runtime/host mạnh hơn process UID thông thường; node và all co-residents trở thành **EXPOSED_POTENTIAL** mức cao theo effective socket permissions.

**Chứng cứ cần:** Socket mount permissions, CI job identity, runtime API logs/container creations, node integrity, historical co-residents, signing/release secrets. Không dùng việc có socket làm proof host actually taken over.

**Khuyến nghị:** Ngừng cấp socket cho untrusted jobs trong design, dùng isolated builder/VM, rotate exposed credentials nếu risk; containment/rebuild theo approved IR.

### Tình huống C — Resource DoS cùng node

**Dữ kiện:** Một untrusted batch Pod tạo nhiều processes, CPU/memory pressure làm Pod payments trên cùng node bị OOMKill/restart; không có kernel exploit evidence.

**Phân tích:** Đây có thể là **availability impact cross-workload**, dù không có attacker đọc file/process khác. Node resource sharing/cgroups/limits/priority/eviction là boundary phải kiểm soát.

**Hành động:** Xác minh CPU/PID/memory metrics, OOM/eviction events, Pod requests/limits, incident timeline; tách noisy neighbors, quotas, node pool và monitor. Báo scope ảnh hưởng availability, **không gọi payments credential compromised** nếu không có chứng cứ.

### Tình huống D — Job đã bị xóa trước điều tra

**Dữ kiện:** Sensor bị nghi compromised lúc 08:47 trên node-a. Job `p-batch-03` chạy 08:48–08:54 nhưng đã xóa do TTL trước 10:00.

**Phân tích:** `kubectl get pods` hiện tại bỏ sót Job; historical Pod UID/node assignment cho thấy co-residence trong incident window.

**Hành động:** Lấy API audit/CRI/job history/central logs, phân loại exposure và xác minh output/artifacts của Job. Không tự loại Job khỏi scope vì không còn Pod object.

### Tình huống E — Cross-namespace Secret request bị từ chối

**Dữ kiện:** Orders SA gửi `get Secret` tới payments namespace; API trả 403.

**Phân tích:** Đây là unauthorized or anomalous **attempt** theo context; không có evidence secret payload được trả từ request đó. Nhưng attacker có thể còn đường khác qua cloud IAM/network/shared data.

**Hành động:** Review SA token/RBAC/other API calls/time/source IP, classify denied attempt, không gửi thông báo “payment Secret stolen” chỉ từ 403.

### Tình huống F — Deployment bị patch thành image digest lạ

**Dữ kiện:** API audit patch `orders-worker` 200, resource diff ghi image digest thay ngoài change window, controller đã tạo một Pod mới trên node-b.

**Phân tích:** **Desired-state modification confirmed**; Pod mới là artifact-exposed, cần image signature/provenance, runtime imageID, process behavior và impact evidence. Node-b kernel **không tự compromised** chỉ vì chạy image suspect.

**Hành động:** Suspend unauthorized rollout/promotion, quarantine digest theo IR, verify image and downstream workloads, review who used SA and patch scope.

### Tình huống G — Cloud IAM role dùng ở nơi khác

**Dữ kiện:** App Pod A có workload identity role được dùng để liệt kê object store sau Pod termination.

**Phân tích:** Có thể là copied token, another Pod sharing role, long-lived session hoặc cloud audit delay. Kubernetes RBAC không mô tả cloud IAM grants.

**Hành động:** Cloud identity/source/session audit, token TTL/federation mapping, object data-plane operations và cross-cluster usage; scoped credential revocation/rotation do cloud owner. Không suy host-root escape.

### Tình huống H — Shared RWX PVC có file bị thay

**Dữ kiện:** Reports cache file digest thay lúc 08:53, storage audit chỉ ghi `reports-sa` write, shared giữa cache and batch jobs.

**Phân tích:** Có integrity change confirmed, nhưng **writer Pod chưa được attribution** nếu hai Pods dùng same principal. Cần check approved report update, file owner, CSI/FS/process telemetry và B downstream consumption.

**Hành động:** Preserve version/snapshot, isolate write access theo owner, verify artifact provenance, không xóa volume hoặc chỉ định arbitrary Pod làm thủ phạm.

### Tình huống I — Mất sensor đúng thời điểm nghi compromise

**Dữ kiện:** Runtime sensor node-a có gap 3 phút bắt đầu 08:54, CNI và cloud audit vẫn tiếp tục.

**Phân tích:** Không thể gọi không có exec/file events trong gap là không có hoạt động. Cần independent telemetry và đánh dấu `NODE_VISIBILITY_GAP`.

**Hành động:** Heartbeat/kernel support/collector metrics, platform maintenance, tamper signals, API/flow/cloud logs và forensic process. Phục hồi sensor không backfill được events đã mất nếu nguồn không lưu.

### Tình huống J — Image tag bị đổi rồi trả lại

**Dữ kiện:** Registry `org/app:release` trỏ tới digest suspect trong 20 phút rồi quay về digest approved; các Pods ở node-a/node-c pull ở thời điểm khác nhau.

**Phân tích:** Tag hiện tại không chứng minh các Pods đang dùng approved artifact. Phải inventory per-Pod runtime imageID/digest và pull/deployment timeline.

**Hành động:** Quarantine suspect digest, registry audit, signer/CI key review, scan/rebuild/redeploy affected consumers; đừng xóa registry audit trước forensic preservation.

### Tình huống K — Network flow đi tới Service IP

**Dữ kiện:** CNI báo Pod A gửi 2 MB tới Service B; Service B có bốn backend Pods ở node-b/node-c, không có preserved EndpointSlice history.

**Phân tích:** Có Service-level contacted path, nhưng không thể gán backend UID/tenant cụ thể nếu không có proxy/server logs. Bytes không chứng minh dữ liệu nhạy cảm.

**Hành động:** Load balancer/proxy logs, app server audit, flow identifiers, time-aware endpoints, network policy actual state. Giữ `backend_attribution=unknown`.

### Tình huống L — Pod Kata không hiện guest syscalls trên host sensor

**Dữ kiện:** Node có eBPF sensor healthy; Kata-based Pod guest processes không có trong host exec telemetry.

**Phân tích:** Host probe có thể chỉ thấy VMM/proxy, không thấy full guest kernel syscalls. Absence of host event không thể loại guest compromise.

**Hành động:** Runtime handler/guest attestation/guest sensor/application logs, cloud/network/control audit, coverage matrix. Không “fix” bằng privileged host debug Pod trái quyền.

### Tình huống M — Node compromised nhưng peer Pod hiện đã chuyển đi

**Dữ kiện:** Host integrity violation confirmed trên node-a. Pod B từng ở node-a lúc T0, sau đó được scheduler tạo lại trên node-b; hiện Running/Ready.

**Phân tích:** B vẫn có potential past exposure tới host-root attacker; Pod mới có thể giữ credentials/data/artifacts từng bị tiếp cận. `Running` không có nghĩa integrity recovery complete.

**Hành động:** Review B historical access, rotate relevant tokens, verify PVC/data and digest, validate new node and runtime controls. Mở scope node-b chỉ khi có đường cụ thể từ suspect artifacts/identity/behavior; không tự coi kernel node-b compromised.

### Tình huống N — Containment vô tình làm lan mã độc

**Dữ kiện:** Đội vận hành định drain suspect node-a ngay. Controller sẽ recreate Pods từ Deployment vừa bị patch sang digest suspect trên node-b/node-c.

**Nguy cơ:** Drain có thể **phân phối suspect artifact** sang nodes sạch và làm mất local evidence.

**Hành động:** IR commander cần đồng bộ quarantine image, suspend altered rollout/replica controllers hoặc admission control phù hợp, preserve forensics, service capacity/PDB, rotate identities và staged redeploy trusted digest. Không chạy drain tự phát.

### 28.1. Tổng hợp ba điều dễ nhầm nhất

| Dữ kiện | Kết luận đúng | Kết luận sai |
|---|---|---|
| Same-node co-residence | Potential host exposure khi node trust bị ảnh hưởng | All Pods confirmed compromised |
| SA API patch Deployment success | Cross-workload desired-state impact qua control plane | Host kernel escape đã xảy ra |
| Flow tới Service khác node | Network contact/exposure | Destination kernel hoặc backend Pod đã bị chiếm |

### 28.2. Bài học

Nhìn qua **node topology** là cần thiết nhưng chưa đủ. Kết hợp historical placement, trust boundary, RBAC/cloud IAM, PVC/network, image digest và actual outcomes. Câu trả lời tốt không phải “lan tới mấy Pod?” dưới dạng một số duy nhất, mà là **tập confirmed, tập exposed, tập unknown và căn cứ/decision cho từng tập**.

## 29. Mười lăm bài tập tự đánh giá

### Bài tập 1 — Từ process tới node

Một web Pod có `execve(/bin/sh) success` và file open bất thường. Lập bốn cấp conclusion cho process, Pod, node và cluster. Với từng cấp, chỉ ra evidence nào cho phép nâng từ SUSPECTED sang CONFIRMED, và vì sao shell không tự là kernel escape.

### Bài tập 2 — Historical Pod co-residence

Với bảng `19.2` và incident window `[08:45,09:15)`, xác định toàn bộ Pods đồng trú node-a, bao gồm short Jobs và system agents. Giải thích vì sao `p-orders-05` và `p-pay-04` không thuộc tập same-node exposure này. Nêu tác dụng node UID/instance ID.

### Bài tập 3 — Phân biệt API và kernel boundary

SA orders có quyền patch Deployment orders. Audit xác nhận patch success ngoài change window. Workload mới được tạo ở node-b. Vẽ graph Pod A→SA→API→Deployment→Pod B, rồi giải thích vì sao không thể kết luận node-a hoặc node-b host kernel đã compromised.

### Bài tập 4 — RBAC `403` và privilege

Giải thích ít nhất ba nguyên nhân request `get Secret payments` có thể trả 403 và nó chứng minh gì. Nếu cùng SA có RoleBinding khác trong namespace orders, quyền đó có áp sang payments không? Viết cách rà audit/RoleBinding history không đọc token thật.

### Bài tập 5 — Cloud workload identity

Một Pod chạy với `automountServiceAccountToken: false` nhưng cloud federation role vẫn truy cập object storage. Nêu vì sao Kotlin/Go app non-root không chặn đường này. Thiết kế inventory principal, trust policy, bucket prefixes, API data events và rotation.

### Bài tập 6 — Network Service and NAT

Flow tới ClusterIP có 2 MB bytes_out, bốn backend Pods, không có EndpointSlice history. Viết kết luận đúng về service-level contact và những evidence cần để gắn request tới backend UID. Tại sao không thể nói “2 MB customer data đã bị exfiltrate”?

### Bài tập 7 — Shared PVC data impact

Hai jobs share RWX PVC; một file digest bị đổi. Storage audit chỉ ghi shared ServiceAccount. Đề xuất cách phân biệt writer, thời gian mount, ACL, file lineage, backup và downstream consumers. Nếu A chỉ mount read-only, điều đó loại trừ kiểu ghi nào và chưa loại trừ các đường khác nào?

### Bài tập 8 — Docker socket và privileged agent

Một container CI non-root mount rootful Docker socket, trong khi CNI DaemonSet hostPath agent cùng node. Liệt kê effective host interfaces và những control/forensic evidence cần review mà không mở socket hoặc chạy exploit. Vì sao process UID non-root không đủ?

### Bài tập 9 — Node sensor gap

Runtime agent trên node-a mất 3 phút events đúng lúc incident. Kubernetes audit và cloud audit vẫn có dữ liệu. Viết status phù hợp cho node trust và cách dùng independent sources; giải thích vì sao không có exec event trong khoảng này không phải negative proof.

### Bài tập 10 — Mutable tag và registry

Tag production bị trỏ tới suspect digest trong 20 phút; ba Pods ở các node khác nhau vẫn cùng image tag nhưng imageIDs/digests khác nhau. Thiết kế cách xác định consumers affected, lấy registry/CI audit, verify signatures và xử lý suspicious artifact không làm mất forensic evidence.

### Bài tập 11 — Containment và PodDisruptionBudget

Với node suspect có service tier-1, người vận hành muốn drain. Nêu các tradeoffs: evidence, PDB, replica capacity, CSI mounts, identity, suspect image propagation, scheduling. Viết decision record không có command thực thi, có approver/rollback.

### Bài tập 12 — Python scope fixture

Đọc `incident_scope_lab.py`:

1. Vì sao kết quả có `p-batch-03` dù Job đã kết thúc?
2. Vì sao `p-pay-04` không nằm trong peers?
3. Nếu Pod start đúng 09:15 thì có overlap theo half-open interval không?
4. `E06 403` có thể ghi làm successful Secret read không?
5. `E04 200` cần additional resource diff gì?
6. Thêm node UID và process/container lifecycle vào mô hình.
7. Thêm test để không map `p-orders-05` vào node-a incident.

### Bài tập 13 — Phân loại 14 scenarios

Chọn bốn tình huống mục 28 (khác loại đường lan) và viết `edge, prerequisite, evidence, observed, inferred, unknown, status, containment owner`. Giải thích trường hợp một workload cùng node bị availability impact nhưng chưa có unauthorized data access.

### Bài tập 14 — Privacy và forensic preservation

Incident report của nhóm vô tình chứa raw JWT/Secret.data từ `kubectl get -o yaml`. Nêu kế hoạch restrict access, token revoke/rotation, kiểm tra nơi lưu/export/backups, preserve sanitized evidence và sửa playbook. Vì sao checksum một raw dump không chứng minh node chưa bị compromise?

### Bài tập 15 — Đề án điều tra end-to-end

Một SaaS có 200 nodes, các nhóm billing, payments, reporting và public CI, shared registry/KMS, một phần workloads chạy Kata. Pod A bị RCE, cloud role có quyền đọc một số buckets, CI token push registry có khả năng bị expose; node sensor mất 8 phút. Hãy:

1. Viết initial foothold, T0 và confidence.
2. Vẽ compute/network/control/data/supply-chain trust graph.
3. Lập historical Pod/node overlaps và node trust decision.
4. Xác định service destinations và CNI/mesh attribution.
5. Lập Kubernetes RBAC/SA/API audit và cloud IAM evidence plan.
6. Đánh giá PVC/RWX, object storage, backups và snapshots.
7. So registry tag/digest/provenance/CI signing paths.
8. Phân loại ảnh hưởng theo CONFIRMED/SUSPECTED/EXPOSED/UNKNOWN.
9. Ghi guest-Kata visibility gaps và source independence.
10. Lập containment không gây uncontrolled drain/redeploy.
11. Lập node/credential/data recovery, smoke tests và SLO.
12. Ghi privacy, evidence chain-of-custody, business/legal signoffs.
13. Viết ba câu executive summary không suy exfil/root compromise.
14. Định nghĩa điều kiện đóng và evidence còn thiếu.
15. Nêu ba giả định mà nếu sai sẽ làm thay đổi scope.

**Tiêu chí:** Bài làm không dùng exploit, không đọc token thật, không tự đổi RBAC/Node/PVC trên cluster. Chọn controls theo attack path, không gán compromised chỉ vì cùng node và không loại khỏi scope vì thiếu logs.

## 30. Checklist đánh giá blast radius tới node và workload khác

Checklist dùng cho **mỗi incident, node pool/cluster và data classification**. Mục không có bằng chứng phải đánh dấu `UNKNOWN/NEEDS_REVIEW`, không điền PASS. “Không áp dụng” cần nêu owner và lý do.

### 30.1. Kích hoạt, phân loại và thời gian

- [ ] Incident ID, commander, platform/IR/data owners và kênh liên lạc được xác định.
- [ ] Initial foothold/asset type/tenant/source alert được xác minh.
- [ ] T0 là earliest credible suspicious event, không chỉ alert ingest time.
- [ ] T1/end window, containment time và time precision được ghi.
- [ ] Có occurred_at/ingested_at, clock skew/boot ID khi cần.
- [ ] Data sensitivity, customer/privacy/business impact được xác định.
- [ ] Phân biệt confirmed, suspected, exposed, not observed in scope và insufficient evidence.
- [ ] Có phiên bản threat model và asset graph cập nhật khi evidence thay đổi.
- [ ] Audit mọi quyết định scope expansion/reduction và risk owner.

### 30.2. Process/Pod initial foothold

- [ ] Process exec/file/network/credential events có source, outcome và identifiers.
- [ ] Process UID, eUID, capabilities, seccomp/LSM và userns semantics rõ.
- [ ] Parent/child process tree và image digest/entrypoint baseline được review.
- [ ] Pod UID, container ID, node, restart/start times và owner refs được ghi.
- [ ] Sidecars/init/ephemeral containers trong cùng Pod có interaction review.
- [ ] Shared Pod volumes/localhost endpoints/Unix sockets được inventory.
- [ ] SA token auto-mount/manual projection, app secrets và cloud identity được xem.
- [ ] RuntimeClass/CRI handler, VM guest visibility nếu có được xác minh.
- [ ] Không suy successful secret read/exfiltration từ file-open hoặc flow đơn lẻ.
- [ ] Không coi `EPERM`/`403` là successful privilege or API access.

### 30.3. Node/host trust

- [ ] Các host interfaces/privilege exposures: `privileged`, caps, hostPath, namespaces, sockets được inventory.
- [ ] Kernel/CRI/kubelet/CNI/CSI and node agent patch/integrity evidence có owner.
- [ ] Host-root/kernel compromise indicators được phân biệt với Pod RCE.
- [ ] Node instance identity/UID/provider ID và boot/reimage lifecycle được xem.
- [ ] Sensor health/attach/drops/gaps và log trust được đánh giá.
- [ ] Khi host compromise suspected, dùng independent API/cloud/network/remote logs.
- [ ] System privileged DaemonSets và node credentials nằm trong potential scope.
- [ ] Shared kernel vs VM-based sandbox actual handler được phân biệt.
- [ ] Các node có cloud metadata/instance role exposure được kiểm tra.
- [ ] Node reimage/rebuild trust decision được phê duyệt, không chỉ restart Pods.

### 30.4. Historical co-residence

- [ ] Incident window và Pod half-open start/end intervals được sử dụng.
- [ ] Dùng Pod UID/node instance, không chỉ Pod name/current Pod IP.
- [ ] Include terminated Jobs, deleted Pods, init/sidecar instances khi data có.
- [ ] Tách owner/tenant/workload class/data sensitivity của peers.
- [ ] Liệt kê CNI/CSI/observability privileged agents trên node.
- [ ] Xem shared PVC/devices/GPU/CPU contention, không chỉ kernel attack path.
- [ ] Node-resident workloads sau containment/restart được xem theo timeline riêng.
- [ ] Gap về historical scheduling được báo rõ thay vì đoán.
- [ ] Không tự phân loại toàn bộ co-residents CONFIRMED_AFFECTED.

### 30.5. Kubernetes control-plane/RBAC

- [ ] ServiceAccounts/token mounts/TokenRequests liên quan được inventory (không đọc token).
- [ ] Role/ClusterRole/Bindings và permission history được xem trong incident window.
- [ ] Chú ý dangerous verbs/subresources, namespace labels và admission policies.
- [ ] API audit userInfo/objectRef/verb/stage/responseStatus và resource diff được tương quan.
- [ ] Controller/Deployment/ReplicaSet/Job creations và actual Pods được kiểm tra riêng.
- [ ] Direct API writes/`pods/exec`/ephemeral containers có audit khi relevant.
- [ ] Phân biệt principal đã dùng API với process/Pod nào thực cầm token.
- [ ] Không gán 403/authorization denial thành Secret disclosure.
- [ ] Có plan revoke/rotate grants/tokens theo thực tế và tính đến availability.
- [ ] Cluster-admin/management-plane trust có được xem riêng khỏi host compromise.

### 30.6. Cross-node network/service

- [ ] Actual CNI/provider network policy enforcement và policy history được xác minh.
- [ ] Source Pod UID/container/time và network 5-tuple/bytes/verdict có metadata.
- [ ] NAT/ClusterIP/EndpointSlice/mesh/proxy backend mapping được xét.
- [ ] Network flow có backend identity missing được giữ ở service-level scope.
- [ ] Pod IP reuse/hostNetwork/node-local endpoints được xử lý.
- [ ] Reachability không tự suy command execution/privilege escalation ở peer.
- [ ] Destination application/database audits được xem để xác nhận unauthorized action.
- [ ] Cloud metadata, Kubernetes API, egress gateways và public internet là đường riêng.
- [ ] Network scan/lateral probes không được chạy từ suspect production Pod.

### 30.7. Storage/data/shared artifacts

- [ ] PVC/PV/CSI volume/backend IDs và mount read/write times được inventory.
- [ ] RWX/RWO/ROX semantics không bị nhầm với tenant ACL.
- [ ] Shared volumes/caches/hostPath/ConfigMap/Secret projections được xem.
- [ ] File open/read/write/rename outcomes có owner/process attribution nếu hỗ trợ.
- [ ] File digest/snapshot/backup history và downstream consumers được kiểm tra.
- [ ] Không gán writer Pod chỉ từ shared ServiceAccount nếu chưa đủ evidence.
- [ ] Object storage/DB/KMS data-plane logs được bảo vệ và review.
- [ ] Cần freeze/snapshot/quarantine theo data owner, tránh phá consistency.
- [ ] Nội dung nhạy cảm không bị đưa vào incident ticket/chat/SIEM exports tùy tiện.

### 30.8. Cloud IAM, registry/CI và supply chain

- [ ] Cloud workload identity federation/instance roles/metadata paths được inventory.
- [ ] Cloud API outcome, resource scope, source/session và regions/clusters được rà.
- [ ] Shared principals across namespaces/clusters có potential scope riêng.
- [ ] Registry push/pull/mutable tags và digest history được xem.
- [ ] App image digest/signature/SBOM/provenance và node guest image khi relevant được kiểm tra.
- [ ] CI/GitOps/release/signing credentials và shared caches được đánh giá.
- [ ] Downstream deployments/Pull timestamps/Runtime imageIDs có inventory.
- [ ] Không gán toàn bộ Pods cùng tag là cùng digest.
- [ ] Suspect artifact có preservation/quarantine trước rollback/cleanup.
- [ ] Credential revocation/rotation và signed rebuild có owners.

### 30.9. Evidence quality và forensic trust

- [ ] Mỗi assertion có event ID/source/provenance/time/outcome.
- [ ] Có documentation về coverage/drop/retention/backpressure/clock offsets.
- [ ] Sensor compromised host không là nguồn độc lập duy nhất.
- [ ] API audit/flow/cloud logs/registry history hỗ trợ corroboration.
- [ ] Dedupe không nhân một event thành nhiều independent evidences.
- [ ] Process PID/PID namespace/start time và Pod UID correlation đúng.
- [ ] Source metadata thiếu được ghi `unknown`, không đổi thành false.
- [ ] Hash/custody/version evidence bundles theo approved SOP.
- [ ] Access control, encryption, retention, sanitized exports được kiểm tra.
- [ ] Không chạy exploit/network scanning/privileged host debug để lấp evidence gaps.

### 30.10. Containment và recovery

- [ ] Containment targets đúng đường lan và có approval.
- [ ] Cordon/drain/delete/network isolation effects được hiểu riêng.
- [ ] PDBs, replica capacity, CSI mounts và workloads critical được xét.
- [ ] Không phát tán image/credentials suspect sang clean nodes khi drain.
- [ ] Preserve forensic evidence trước phá hủy khi phù hợp và an toàn.
- [ ] Restrict/revoke/rotate compromised or exposed credentials theo risk.
- [ ] Host trust lost → plan reprovision/rebuild/patch from approved images.
- [ ] Data/registry artifacts được kiểm chứng trước re-use.
- [ ] Negative access tests, policy, monitoring và app readiness được xác minh sau recovery.
- [ ] Recovery decisions phân loại node trust, identity trust và data integrity riêng.

### 30.11. Communications và postmortem

- [ ] Affected vs exposed vs unknown assets được tách trong executive summary.
- [ ] Không dùng “breached” khi chỉ thấy reachability hoặc missing logs.
- [ ] Customer/privacy/legal/compliance notification decisions có owner.
- [ ] Service/tenant impact và uncertainty được ghi đúng thời điểm.
- [ ] Updates có evidence IDs, next actions, responsible owners và review time.
- [ ] Root cause và false positive/visibility gaps được phân tích.
- [ ] Regression actions được tích hợp vào hardening, RBAC, network/storage và supply chain.
- [ ] Không coi “alerts zero” hoặc “Pods Running” là closing proof.

### 30.12. Ma trận release/incident closure decision

| Trạng thái | Điều kiện |
|---|---|
| **BLOCK** | Host compromise chưa contain, unauthorized writes tiếp diễn, suspect image/identity vẫn được deploy, dữ liệu nhạy cảm không có owner response |
| **NEEDS_REVIEW** | Co-residence history thiếu, cloud/RBAC/data impact chưa rà, event loss/retention không rõ, node trust unknown |
| **CONDITIONAL_RESTORE** | Rủi ro còn lại được owner chấp thuận, controls bù trừ/monitoring có hạn và review deadline |
| **PASS_SCOPE_ASSESSMENT** | Confirmed/exposed/unknown sets với evidence, source confidence, time window và owners rõ |
| **PASS_CONTAINMENT** | Các attack paths có rủi ro cao được ngăn/giới hạn, identity/asset response đã verify |
| **PASS_RECOVERY** | Node/data/identity/supply chain được khôi phục có tests và signoffs |
| **PASS_POSTMORTEM** | Root cause/impact/notification/gaps/controls/owners được ghi và theo dõi |

Không sử dụng PASS_SCOPE_ASSESSMENT như tuyên bố “không còn compromise”; nó chỉ nói quá trình đánh giá có phạm vi/evidence chuẩn. Một incident có thể được vận hành tạm sau conditional approval dù một số unknowns còn tồn tại, nếu risk được chấp nhận và được ghi minh bạch.

## 31. Câu hỏi thường gặp

**1. Một Pod bị RCE có nghĩa node đã compromised không?**

Không. RCE ở process không tự chứng minh kernel/container runtime boundary bị vượt. Cần host-level indicators/forensics và kiểm tra quyền/host integrations.

**2. Nếu cùng host kernel thì mọi Pod cùng node đã bị hack?**

Không. Shared kernel tạo một đường rủi ro khi host compromised, nhưng co-residence chỉ là potential exposure nếu thiếu actual impact evidence.

**3. Có cần xem Pods đã bị xóa không?**

Có. Short-lived Jobs, terminated Pods hoặc Pods bị recreate có thể cùng node tại T0, dù không còn xuất hiện khi chạy `kubectl get pods`.

**4. Lệnh `kubectl get pods -A -o wide` có đủ để tìm peers?**

Không. Nó chủ yếu hiện current state, không tái tạo đầy đủ historical node assignments/container IDs/Pod deletes.

**5. Pod UID khác Pod name như thế nào?**

Pod UID xác định một instance; name có thể được tái sử dụng sau recreate, nhất là StatefulSet. Dùng UID và time/lifecycle để join.

**6. Node name có đủ làm host identity không?**

Không luôn đủ. Auto-scaling/recreate có thể tái sử dụng tên; cần node UID/provider instance ID/boot time khi relevant.

**7. Một Pod khác node có nằm ngoài scope không?**

Không nhất thiết. Network service, Kubernetes/cloud credentials, shared PVC/registry/CI paths có thể tác động across nodes mà không cần kernel escape.

**8. Lateral movement và blast radius có giống nhau không?**

Không. Lateral movement là actor thực hiện chuyển quyền/tác động qua ranh giới; blast radius bao gồm tài sản đã bị ảnh hưởng và những tài sản có nguy cơ, theo classification/evidence.

**9. Reachability có chứng minh attacker đã tới Pod B không?**

Không. Có route hoặc flow chưa chứng minh unauthorized action/successful exploitation. Cần destination app/API/data-plane evidence.

**10. Network flow bytes_out lớn có phải proof exfiltration?**

Không. Exporter đếm bytes trong một flow, không xác định nội dung là dữ liệu khách hàng hoặc được gửi bởi process nào nếu attribution thiếu.

**11. Một Service IP có thể được gắn tới một Pod backend cố định không?**

Không luôn. Kubernetes Service có thể load balance; cần lịch sử EndpointSlice/proxy/backend logs và time-aware mapping.

**12. NetworkPolicy YAML có đảm bảo ingress/egress bị chặn lúc sự cố không?**

Không mặc nhiên. CNI phải enforce và cần biết policy/namespace labels **ở incident time**, cùng exceptions/hostNetwork/service mesh paths.

**13. `kubectl auth can-i` giúp gì trong IR?**

Nó hỏi quyền authorization của principal ở thời điểm truy vấn; không khôi phục RBAC grants historical hoặc chứng minh token attacker đã dùng.

**14. Token ServiceAccount đã mount có nghĩa bị đánh cắp chưa?**

Không. Mount cho biết exposure/capability; cần file access/API usage/token issuance và attribution để kết luận.

**15. Xóa Pod có revoke token đã bị sao chép không?**

Không thể giả định. Token validity/bound object/TTL/revocation mechanisms phụ thuộc loại token/platform; phải review và thực hiện identity response phù hợp.

**16. RBAC role `patch deployments in orders` có tự áp cho payments không?**

Không nếu chỉ RoleBinding scope namespace orders; ClusterRole/ClusterRoleBinding và các bindings khác phải được xem riêng.

**17. API trả `403` có chứng minh attacker đã đọc Secret không?**

Không. Đó là request bị từ chối theo API response, dù vẫn có thể là suspicious attempt.

**18. API `200` khi patch Deployment có chứng minh Pod mới Running không?**

Không. Deployment desired state được thay, còn controller/scheduler/admission/kubelet/image pull là các bước riêng.

**19. Kubernetes API abuse có chứng minh container escape không?**

Không. Một process trong container có mounted token/RBAC grants có thể gọi API mà không vượt host kernel.

**20. Cloud IAM và Kubernetes RBAC có cùng phạm vi không?**

Không. Cloud principal có permissions theo provider IAM/trust policy; Kubernetes RBAC quản API cluster. Workload có thể có một trong hai hoặc cả hai.

**21. Cloud `ListObjects` chứng minh object contents bị đọc không?**

Không. Nó chứng minh list operation thành công theo service semantics; `GetObject`/data-plane audit cần để xác nhận content read, nếu logging có đủ.

**22. Storage `ReadWriteMany` có tự phân quyền giữa tenants không?**

Không. RWX là access mode/mount support; backend ACL/UID/GID/storage credentials và volume mapping quyết định access.

**23. Shared PVC có nghĩa Pod A đã sửa dữ liệu Pod B không?**

Không. Có thể là exposure. Cần file write success, exact process/Pod/owner mapping, digest/snapshot và downstream consumption để xác nhận.

**24. Nếu file tampering confirmed có phải node kernel compromised?**

Không nhất thiết. App có legitimate write access tới shared data và có thể gây integrity impact mà không có host/root privilege.

**25. Một image tag giống nhau có chứng minh các Pods chạy cùng bytes?**

Không. Tags mutable; cần OCI digest/runtime imageID, registry history và pull time.

**26. Image đã ký có tự bảo đảm Pod không bị compromise không?**

Không. Signature/provenance tăng trust supply chain khi verification đúng; app vẫn có thể có RCE, excessive IAM hoặc runtime vulnerabilities.

**27. Một CVE kernel được scanner báo có chứng minh kernel escape?**

Không. CVE là finding/risk prerequisite; exploit confirmation cần evidence độc lập, không chạy public PoC trên production.

**28. Kata/microVM có làm cùng-node kernel risk biến mất tuyệt đối không?**

Không. Nó thay guest-host boundary theo implementation nhưng hypervisor/VMM, host agents, device I/O và identity/network/storage risks vẫn tồn tại.

**29. Host eBPF sensor có thấy mọi process trong Kata guest VM?**

Không mặc định. Host có thể nhìn thấy VMM/proxy nhưng không toàn bộ guest syscalls; cần supported guest instrumentation hoặc runtime-specific evidence.

**30. Sensor không ghi event trong 3 phút có cho phép kết luận không có hành động không?**

Không. Đó là visibility gap; dùng API/cloud/network/remote logs độc lập và ghi uncertainty.

**31. Vì sao phải phân biệt event time với ingestion time?**

Queue/network lag hoặc host clock skew khiến thứ tự events nhận được khác thứ tự chúng xảy ra. Timeline phải giữ cả hai.

**32. `kubectl delete pod` có đủ làm containment?**

Không. Controller có thể recreate Pod, credentials có thể còn hợp lệ, host/registry/data vẫn có thể bị compromise và evidence có thể mất.

**33. `kubectl cordon NODE` có dừng Pods hiện tại không?**

Không. Cordon ngăn scheduler đặt Pods mới theo semantics, không tự cô lập network hoặc dừng workloads đang chạy.

**34. Vì sao `drain` có thể làm scope lan rộng?**

Eviction có thể khiến controller tạo Pods trên node khác, kéo cùng image/credentials suspect sang clean nodes nếu chưa chặn artifact/identity.

**35. Khi nghi host-root có nên chỉ restart Docker/containerd?**

Không đủ để phục hồi trust root nếu host compromised. Cần forensic assessment, rebuild/reimage và credential/data/supply-chain recovery tùy evidence.

**36. Làm sao đánh giá host integrity khi local logs có thể bị sửa?**

Dùng independent Kubernetes API audit, cloud control/network logs, remote sensor telemetry và authorized forensic evidence; ghi giới hạn nguồn.

**37. Có nên tự chạy vulnerability exploit để xác nhận lateral movement?**

Không trên production. Dùng vendor advisories, runtime/config inventory, evidence-based analysis và security tests trên isolated sandbox được phê duyệt.

**38. Khi nào báo “confirmed affected” cho workload B?**

Khi có evidence đáng tin của unauthorized modification/access/control hoặc impact trực tiếp tới B theo tình huống, không chỉ co-residence/route.

**39. Khi nào thu hẹp scope?**

Khi evidence xác nhận attack path không tồn tại trong incident window hoặc sources đủ coverage/quality hỗ trợ không thấy action trong phạm vi xác định; vẫn giữ unknown/residual risks.

**40. Khi nào coi đánh giá blast radius hoàn tất?**

Khi confirmed/exposed/unknown assets, node/cluster/cloud/data/supply paths, source limitations, containment/recovery, communication và signoffs đều được ghi, kiểm chứng trong phạm vi khả thi; không cần bịa kết luận chắc chắn cho phần log đã mất.

## 32. Tài liệu tham khảo, thuật ngữ và mẫu quyết định

Các liên kết dưới đây dùng để kiểm tra chính xác thuật ngữ và cơ chế. Hành vi cụ thể còn phụ thuộc **Kubernetes minor version, Linux kernel, runtime/CRI, CNI/CSI, cloud IAM, audit policy, storage backend và vendor implementation**. Với hệ thống thực, phải kiểm tra release notes và configurations của cluster đang vận hành; không suy một lệnh hoặc một manifest minh họa bảo đảm an ninh cho mọi môi trường.

### 32.1. Kubernetes workloads, node identity và scheduling

- [Kubernetes — Pods](https://kubernetes.io/docs/concepts/workloads/pods/): Pod lifecycle, shared resources và UID.
- [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/): phases, conditions, container states và restarts.
- [Kubernetes — Nodes](https://kubernetes.io/docs/concepts/architecture/nodes/): node objects, lifecycle và conditions.
- [Kubernetes — Assigning Pods to Nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/): nodeSelector, node affinity và scheduler placement.
- [Kubernetes — Taints and Tolerations](https://kubernetes.io/docs/concepts/scheduling-eviction/taint-and-toleration/): placement semantics, không phải hypervisor boundary.
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): rollout, revision và Pod template vs actual state.
- [Kubernetes — ReplicaSets](https://kubernetes.io/docs/concepts/workloads/controllers/replicaset/): controllers tạo Pods và desired state.
- [Kubernetes — Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/job/): short-lived workloads và cleanup implications.
- [Kubernetes — CronJobs](https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/): recurring Jobs, historical execution.
- [Kubernetes — Static Pods](https://kubernetes.io/docs/tasks/configure-pod-container/static-pod/): kubelet-managed workloads trên node.
- [Kubernetes — RuntimeClass](https://kubernetes.io/docs/concepts/containers/runtime-class/): CRI runtime handler và sandboxed Pod execution.
- [Kubernetes — Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/): eviction, PodDisruptionBudgets và availability.
- [Kubernetes — Safely Drain a Node](https://kubernetes.io/docs/tasks/administer-cluster/safely-drain-node/): admin-only operation có hậu quả, **không phải lab command**.

### 32.2. Kubernetes identities, network, storage và audit

- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): workload API identity, projected/bound tokens và token mounts.
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): Role/ClusterRole/Bindings, verbs, impersonate/escalate/bind và namespace scope.
- [Kubernetes — Authentication](https://kubernetes.io/docs/reference/access-authn-authz/authentication/): identity và API authentication flow.
- [Kubernetes — Authorization](https://kubernetes.io/docs/reference/access-authn-authz/authorization/): authz decisions và Forbidden errors.
- [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/): admission vs authorization; resource policy gates.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): audit policy levels/stages, sensitive request bodies và logs.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): baseline/restricted/privileged policies.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): Namespace enforce/warn/audit.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): Linux UID/GID, capabilities, seccomp, privilege escalation.
- [Kubernetes — NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/): API semantics và CNI enforcement.
- [Kubernetes — Services](https://kubernetes.io/docs/concepts/services-networking/service/): Service addresses và backends.
- [Kubernetes — EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/): endpoint identity và topology.
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/): PV/PVC, access modes, reclaim và storage lifecycle.
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): secret exposure, access controls và bảo vệ dữ liệu nhạy cảm.
- [Kubernetes — Cluster Logging](https://kubernetes.io/docs/concepts/cluster-administration/logging/): node/container log architecture và limitations.

### 32.3. Linux, runtime, network observability và supply chain

- [Linux namespaces(7)](https://man7.org/linux/man-pages/man7/namespaces.7.html): shared-kernel namespaces.
- [Linux user_namespaces(7)](https://man7.org/linux/man-pages/man7/user_namespaces.7.html): host/container UID mapping.
- [Linux capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html): root capabilities và Linux privilege model.
- [Linux cgroups(7)](https://man7.org/linux/man-pages/man7/cgroups.7.html): resource limits và availability impact.
- [Linux seccomp(2)](https://man7.org/linux/man-pages/man2/seccomp.2.html): syscall filtering.
- [Linux kernel documentation](https://docs.kernel.org/): audit, Linux security/LSM và kernel interfaces.
- [Docker Engine security](https://docs.docker.com/engine/security/): rootless/runtime/user namespace/socket privileges.
- [containerd](https://containerd.io/): container runtime architecture.
- [gVisor documentation](https://gvisor.dev/docs/): userspace-kernel sandbox model và host visibility.
- [Kata Containers](https://katacontainers.io/): VM-based sandbox/guest kernel boundary.
- [Falco](https://falco.org/docs/): syscall/runtime detection rules, telemetry và limitations.
- [Tetragon](https://tetragon.io/docs/): eBPF runtime events, process tracing và Kubernetes context.
- [Cilium Hubble](https://docs.cilium.io/en/stable/observability/hubble/): network flow metadata và policy visibility.
- [OpenTelemetry](https://opentelemetry.io/docs/): logs, traces, metrics, collectors và correlation; không tự thay kernel forensic source.
- [Sigstore](https://docs.sigstore.dev/): artifact signing/verification.
- [SLSA](https://slsa.dev/): build provenance/supply-chain integrity.
- [OCI Image Specification](https://github.com/opencontainers/image-spec): OCI manifests/digests và image identity.

### 32.4. Incident response, threat modeling và container security

- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): container image/runtime/host/orchestrator threat model.
- [NIST Computer Security Incident Handling Guide](https://csrc.nist.gov/pubs/sp/800/61/): incident response lifecycle và các phiên bản/hướng dẫn liên quan.
- [MITRE ATT&CK — Containers Matrix](https://attack.mitre.org/matrices/enterprise/containers/): container attack techniques và detection mapping.
- [MITRE ATT&CK — Cloud Matrix](https://attack.mitre.org/matrices/enterprise/cloud/): cloud identity/control-plane lateral activity.
- [OWASP Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html): Pod hardening, RBAC, NetworkPolicy và supply chain.
- [OWASP Docker Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Docker_Security_Cheat_Sheet.html): container privileges/host exposures.
- [CIS Kubernetes Benchmark](https://www.cisecurity.org/benchmark/kubernetes): cluster/node baseline controls.
- [CISA Incident Response Playbooks](https://www.cisa.gov/resources-tools/resources/federal-government-cybersecurity-incident-and-vulnerability-response-playbooks): structured IR workflow tham khảo; adapt theo tổ chức.

**Lưu ý:** Các tài liệu ở trên hỗ trợ phương pháp điều tra và kiến trúc; không chứng nhận một incident cụ thể có compromised node, successful exfiltration hay affected customer data. Evidence phải đến từ hệ thống được phép xem và còn giữ nguyên provenance.

### 32.5. Bảng thuật ngữ

| Thuật ngữ | Định nghĩa sử dụng trong bài |
|---|---|
| **Foothold** | Vị trí có bằng chứng actor bắt đầu kiểm soát hoặc thực hiện hoạt động trái phép |
| **Lateral movement** | Chuyển quyền tác động/kiểm soát sang asset khác qua một attack path |
| **Blast radius** | Phạm vi tài sản bị ảnh hưởng hoặc có nguy cơ theo control boundary |
| **Reachability** | Có thể đến một endpoint/resource theo route/grants; chưa chắc truy cập thành công |
| **Exposure** | Có đường tiếp cận hoặc quyền hữu hiệu có thể làm phát sinh tác động |
| **Confirmed affected** | Có bằng chứng đáng tin về unauthorized access/modification/control/impact |
| **Suspected affected** | Dấu hiệu phù hợp nhưng chưa đủ proof |
| **Insufficient evidence** | Không đủ coverage/identity/outcome để kết luận |
| **Not observed in scope** | Chưa thấy activity trong nguồn/time scope xác định, không đảm bảo không xảy ra |
| **Residual risk** | Rủi ro còn lại sau kiểm soát/khôi phục, có owner |
| **Shared-kernel container** | Linux container chạy cùng host kernel với peer workloads |
| **Node trust** | Mức độ tin cậy kernel/OS/runtime/kubelet/node agents và identifiers |
| **Co-residence** | Workloads chạy đồng thời trên cùng node instance |
| **Pod UID** | Định danh một Pod instance, không phải tên hiển thị |
| **Container ID** | Định danh runtime container instance, có thể đổi khi restart |
| **Node UID / instance identity** | Phân biệt các lần node được tạo/recreate |
| **CRI** | Container Runtime Interface được kubelet dùng để giao tiếp runtime |
| **HostPath** | Mount host filesystem path vào Pod, có thể mở host data path |
| **Runtime socket** | Interface quản trị container runtime, có thể mang quyền cao |
| **ServiceAccount** | Workload identity cho Kubernetes API, khác Linux UID |
| **RoleBinding** | Ràng buộc Kubernetes roles tới principals theo scope |
| **Kubernetes API audit** | Nhật ký API requests, actor, resources, outcomes theo policy |
| **CNI** | Container Network Interface và enforcement/telemetry implementation |
| **NetworkPolicy** | Policy API cho Pod network traffic, cần CNI support |
| **EndpointSlice** | Kubernetes endpoints/resource grouping cho Service backends |
| **PVC/RWX** | PersistentVolumeClaim/mount mode hỗ trợ nhiều readers/writers khi backend cho phép |
| **Cloud IAM** | Provider identity, trust policy, permission grants ngoài Kubernetes RBAC |
| **Image digest** | Identity của OCI artifact manifest/content, khác mutable tag |
| **Provenance** | Bằng chứng về quá trình tạo artifact theo supply-chain trust model |
| **Incident window** | Khoảng thời gian điều tra được nêu rõ và có uncertainty |
| **Event time** | Thời điểm activity xảy ra theo nguồn |
| **Ingest time** | Thời điểm backend nhận được event |
| **Event loss / coverage gap** | Phần telemetry bị thiếu/không có khả năng quan sát |
| **Independent evidence** | Nguồn quan sát tách khỏi hệ thống nghi đã bị actor kiểm soát |
| **Containment** | Hạn chế đường tấn công/tác động tiếp diễn có kiểm soát |
| **Cordon** | Đánh dấu node unschedulable, không dừng Pods hiện tại |
| **Drain** | Thao tác evict/drain workloads khỏi node theo Kubernetes constraints |
| **Forensic preservation** | Lưu evidence và chain of custody theo quy trình |
| **PASS_SCOPE_ASSESSMENT** | Phạm vi đánh giá được mô tả có evidence/unknowns/owners |
| **PASS_CONTAINMENT** | Attack paths có rủi ro cao được kiểm soát và xác minh |
| **PASS_RECOVERY** | Node/data/identity/supply-chain services được phục hồi có evidence |

### 32.6. Mẫu quyết định cuối cùng

```yaml
# DOCUMENTATION FIXTURE; không áp dụng vào cluster thật.
incident_id: IR-SCOPE-LAB-007
time_window_utc:
  start: "2026-12-14T08:45:00Z"
  end: "2026-12-14T09:15:00Z"
initial_asset:
  pod_uid: p-orders-01
  node_instance: node-a-fixture
  evidence: [E01]
classification:
  confirmed_affected:
    - asset: p-orders-01
      reason: unexpected-process-exec-success
    - asset: orders-orders-worker-deployment
      reason: successful-unapproved-patch-and-diff
  suspected_affected:
    - asset: node-a-host
      reason: not-confirmed-requires-independent-integrity-review
  exposed_potential:
    - asset: p-cache-02
      reason: historical-same-node-and-shared-storage
    - asset: p-batch-03
      reason: short-job-historical-overlap
    - asset: p-agent-06
      reason: privileged-system-agent-co-resident
    - asset: payments-service
      reason: network-contact-backend-unresolved
  unknown:
    - file-content-exfiltration
    - host-kernel-compromise
    - exact-rwx-writer-pod
    - node-events-during-sensor-gap
controls_to_verify:
  - credential-scope-and-rotation
  - node-integrity-and-pod-scheduling-history
  - api-audit-and-deployment-revision
  - network-service-backend-mapping
  - shared-pvc-data-integrity
  - registry-image-digest-provenance
  - remote-sensor-coverage
restore_decision: NEEDS_REVIEW
incident_owner: security-commander
platform_owner: platform-security
notes: "Synthetic exercise; no containment actions executed."
```

**Một record đầy đủ không thay kết quả forensic thật.** Các giá trị `confirmed` trong fixture được định nghĩa dựa trên assumptions/evidence giả lập; chúng không mô tả hệ thống hay sự cố thật.

## Tổng kết

**Đánh giá phạm vi lan truyền từ container sang node và workload khác là bài toán ranh giới tin cậy, thời gian và bằng chứng—không phải chỉ đếm Pods đang chạy trên cùng node.** Một shell bất thường trong Pod chưa chứng minh kernel escape; Pod đồng trú trên node suspect là exposure, chưa tự confirmed compromised; còn credential/API/PVC/registry paths có thể đưa sự cố tới workload ở node khác mà không cần vượt host kernel.

Để kết luận có trách nhiệm, phải **xác định foothold → dựng incident time window → tái tạo Pod UID/node co-residence lịch sử → kiểm tra network/API/cloud IAM/storage/supply-chain edges → ghép nguồn độc lập và outcome → phân loại confirmed/suspected/exposed/unknown → containment đúng rủi ro → phục hồi node, identity, data và artifacts → cập nhật báo cáo**. Network flow không tự chứng minh exfiltration, `403` không phải API read thành công, `EPERM` không phải nâng quyền, image tag không định danh bytes đang chạy, và sensor vắng không có nghĩa activity vắng.

Một quyết định DevSecOps tốt để đóng sự cố phải có **tập tài sản bị ảnh hưởng đã xác nhận, tập tài sản có thể bị ảnh hưởng cần phòng ngừa, khoảng trống chứng cứ, các biện pháp containment/khôi phục đã kiểm chứng, dữ liệu nhạy cảm được bảo vệ và chủ sở hữu chấp nhận rủi ro còn lại**. Đây mới là cơ sở để giới hạn phạm vi chính xác mà không bỏ sót rủi ro hoặc tuyên bố quá mức.
