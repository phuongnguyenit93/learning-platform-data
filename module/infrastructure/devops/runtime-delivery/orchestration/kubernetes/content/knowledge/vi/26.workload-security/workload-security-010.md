# Đánh giá ranh giới cách ly container, node và cụm khi chạy mã không tin cậy

Một nền tảng Kubernetes cung cấp dịch vụ **chạy code người dùng tải lên**, thực thi bài kiểm tra tự động, phân tích notebook, build pull request từ Internet hoặc chạy plugin của đối tác. Mỗi lần thực thi được đặt trong một Pod riêng, có CPU/memory limits và chạy với UID không phải root. Nhóm kỹ thuật đặt câu hỏi: **“Nếu code đó cố tình phá cách ly, dữ liệu của các Pod khác, node và toàn cluster có an toàn không?”**

Câu trả lời không thể rút gọn thành “container đã được cách ly” hay “đặt `runAsNonRoot: true` là đủ”. Container Linux thông thường **chia sẻ kernel với host**, Pod có thể chia sẻ namespace mạng và volume giữa nhiều container, node có kubelet/runtime/CNI/CSI cùng những credential hạ tầng, còn Kubernetes API có các cơ chế xác thực và phân quyền riêng. Giới hạn CPU/RAM giúp kiểm soát **tiêu thụ tài nguyên**, nhưng **không tự tạo ranh giới bảo mật mạnh giữa hai bên không tin nhau**.

Chủ đề thuộc chương **Bảo mật workload** của module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`. Mục tiêu module là hiểu điều phối Kubernetes từ Pod, Deployment, Service đến networking, storage, scheduling, RBAC và autoscaling; thực hành triển khai, cập nhật, giám sát và khắc phục sự cố dựa trên **trạng thái mong muốn** và **vận hành an toàn**. Bài này tập trung vào **cách đánh giá ranh giới cách ly khi chạy mã không tin cậy**, không phải hướng dẫn khai thác lỗ hổng container hay thực thi mã nguy hiểm.

**Sau bài học, bạn có thể:**

1. Phân biệt **container, Pod, node, cluster và cloud account** là những phạm vi kỹ thuật và trust boundaries khác nhau.
2. Giải thích vai trò và giới hạn của Linux namespaces, cgroups, seccomp, capabilities, AppArmor/SELinux, UID/GID và user namespaces.
3. Nhận diện rủi ro `privileged`, `allowPrivilegeEscalation`, `hostPID`, `hostNetwork`, `hostIPC`, `hostPath`, device mounts, host socket và `mountPropagation`.
4. Hiểu vì sao **Pod là đơn vị chia sẻ** và một sidecar cùng Pod không phải tenant cách ly mạnh.
5. Đánh giá blast radius khi mã không tin cậy tiếp cận kubelet, container runtime, CNI/CSI agents, node metadata/credentials hoặc tài nguyên từ Kubernetes API.
6. Kết hợp Pod Security Admission, SecurityContext, ServiceAccount/RBAC, NetworkPolicy, quotas và admission/supply-chain policies theo hướng **defense in depth**.
7. Phân biệt runtime tiêu chuẩn với sandbox runtime như gVisor, Kata Containers hoặc cơ chế VM isolation của nền tảng; hiểu trade-off và điều kiện hỗ trợ.
8. Chọn **dedicated nodes, dedicated clusters hoặc tài khoản/cloud project riêng** khi mức độ không tin cậy vượt quá bảo đảm của container thông thường.
9. Viết cấu hình workload thử nghiệm với `runAsNonRoot`, `allowPrivilegeEscalation: false`, `capabilities.drop: ["ALL"]`, `seccompProfile: RuntimeDefault` và root filesystem read-only.
10. Làm lab **không chạy code đối kháng**, chỉ quan sát SecurityContext và Pod Security Admission trong namespace riêng.
11. Thiết kế checklist review, monitoring, phản ứng sự cố và quy trình xóa worker sandbox sau khi chạy tác vụ.

> **Nguyên tắc lớn:** container thông thường là đơn vị đóng gói và cách ly tiến trình/tài nguyên, **không tương đương một máy ảo hoặc ranh giới tuyệt đối trước attacker kiểm soát code**. Với code cố tình độc hại, bảo mật phải bắt đầu từ mô hình đe dọa, giới hạn credential và network, isolation của runtime/node/cluster, rồi mới đến YAML hardening.

## 1. “Mã không tin cậy” có thể kiểm soát những gì?

Không phải mọi workload đều có cùng độ rủi ro. Một ứng dụng nội bộ đã qua code review khác với đoạn code khách hàng tùy ý submit, và một image từ registry công cộng chưa kiểm chứng cũng khác ứng dụng nội bộ được ký, quét và pin digest.

| Cấp độ đầu vào | Người/nguồn kiểm soát | Ví dụ | Định hướng cách ly |
| --- | --- | --- | --- |
| **Trusted, reviewed** | Team nội bộ, release pipeline được bảo vệ | API được build từ source đã review | Hardening tiêu chuẩn, least privilege, monitoring |
| **Third-party dependency** | Vendor/open-source supply chain | Image phụ trợ/agent/plugin | Kiểm provenance, scan, pin digest, rights tối thiểu |
| **Partially trusted** | PR từ cộng tác viên, code của tenant có hợp đồng | CI test của external PR | Isolated runner, không dùng production credentials, egress/quotas |
| **Hostile/unknown** | Bất kỳ người dùng nào có thể nộp code | Code execution service, online judge, public notebook | Sandbox mạnh, hạn chế node/cluster blast radius, có thể cần VM/dedicated cluster |
| **Compromised workload** | Attacker đã khai thác app | RCE trong một API Pod | Giả định process đã bị chiếm, kiểm credential/lateral movement |

### 1.1. Đừng chỉ hỏi “container có chạy root không?”

Một threat model đầy đủ cần trả lời:

- **Attacker controls:** source code? image? container command? environment variables? file writes? pipeline YAML? Pod manifest?
- **Attacker không kiểm soát:** Kubernetes admission? scheduling? node image? CSI/CNI installation? IAM permissions? Những giả định này có được enforce không?
- **Assets cần bảo vệ:** Secrets, database credentials, customer code/data, node host filesystem, kubelet credentials, Kubernetes API, cloud IAM account, network segments.
- **Trust boundaries:** container→Pod khác, Pod→node, node→API server, cluster→cloud, tenant A→tenant B.
- **Tác động có thể chấp nhận:** CPU abuse, crypto-mining, data exfiltration, denial-of-service, privilege escalation, supply-chain compromise, persistent foothold.
- **Thời gian/quan sát:** tác vụ chạy vài giây hay nhiều giờ? Token hết hạn sau bao lâu? Audit/logs/metrics lưu ở đâu? Có thể thu hồi ngay không?

Mức rủi ro thay đổi theo **quyền và reachability**. Một container không có Kubernetes token nhưng có egress tới database nội bộ vẫn có đường gây hại. Ngược lại, một container bị network deny nhưng được mount host runtime socket vẫn có rủi ro host takeover cực cao.

### 1.2. Mô hình ranh giới nhiều tầng

~~~mermaid
flowchart TB
    U["Mã không tin cậy trong container"] --> CP["Container process / Linux isolation"]
    CP --> POD["Pod: network namespace, volumes, identity"]
    POD --> NODE["Node: kernel, kubelet, CRI, CNI/CSI, filesystem"]
    NODE --> CLUSTER["Cluster: API server, RBAC, control plane, workloads"]
    CLUSTER --> CLOUD["Cloud/account: IAM, disks, metadata, external services"]
    NET["Egress / DNS / network paths"] -.-> POD
    CREDS["SA tokens / secrets / workload IAM"] -.-> POD
    POLICY["Admission / PSA / image policy / RuntimeClass"] -.-> POD
~~~

Mỗi mũi tên là **một câu hỏi đánh giá rủi ro**, không có nghĩa attacker mặc định có thể vượt mọi ranh giới. Các lớp guardrails khác nhau sẽ giảm khả năng và hậu quả của việc vượt ranh giới, nhưng không một field YAML đơn lẻ đảm bảo an toàn tuyệt đối.

## 2. Container Linux: namespace và cgroup bảo vệ điều gì?

Kubernetes thường chạy containers qua một container runtime tương thích CRI (ví dụ containerd/CRI-O) với cơ chế containerization Linux. Các kernel primitives là nền tảng quan trọng nhưng có **giới hạn bảo mật**.

### 2.1. Linux namespaces

| Namespace | Mục đích cách ly | Lưu ý khi chạy code không tin cậy |
| --- | --- | --- |
| **PID** | Tầm nhìn/định danh processes | HostPID hoặc shared process namespace tăng phạm vi nhìn tiến trình |
| **Mount** | Cây mount và filesystem view | hostPath, host mounts hoặc mount propagation có thể xuyên boundary |
| **Network** | Interfaces, routes, ports, network stack | Các containers trong cùng Pod thường **chia sẻ** network namespace |
| **IPC** | Shared memory, message queues, semaphores | hostIPC hoặc IPC sharing tăng surface |
| **UTS** | Hostname/domain name | Không phải isolation dữ liệu/credential |
| **User** | UID/GID mapping trong user namespace | Có thể giảm host-root blast radius khi cấu hình/hỗ trợ đúng |
| **Cgroup namespace** | Góc nhìn về cgroup hierarchy | Không tự bảo đảm CPU/memory quotas hoặc escape protection |

Namespaces giới hạn khả năng nhìn/thao tác một số tài nguyên kernel nhưng **không tạo kernel riêng**. Code trong container vẫn thực hiện system calls vào **kernel của node** (trừ các runtime sandbox có cơ chế interception/kernel isolation bổ sung).

### 2.2. Cgroups và ResourceQuota giải quyết availability, không thay authorization

~~~yaml
resources:
  requests:
    cpu: 100m
    memory: 64Mi
  limits:
    cpu: 500m
    memory: 128Mi
~~~

**Requests** phục vụ scheduling/resource planning; **limits** có thể khiến CPU bị throttled và process bị OOM kill khi vượt memory limit. Chúng giúp giảm tài nguyên tiêu thụ không kiểm soát, nhưng:

- Không ngăn process truy cập network endpoint nếu network path cho phép.
- Không kiểm tra quyền đọc Kubernetes Secret hoặc hostPath.
- Không tự giới hạn **mọi tài nguyên kernel/host**, ví dụ một số dạng disk I/O, ephemeral storage, network bandwidth, inode/PID exhaustion khi không có cơ chế bổ sung.
- Không loại bỏ denial-of-service do nhiều Pods, tạo quá nhiều connections hoặc tác động shared dependencies.
- Không tạo ranh giới kernel tương đương VM.

Với workloads không tin cậy, còn cần **namespace ResourceQuota**, `LimitRange`, Pod count, ephemeral-storage quota, thời gian chạy tối đa, giới hạn số concurrent executions, cancellation và quota ở tầng platform.

### 2.3. Container “root” không đương nhiên là host root, nhưng vẫn nguy hiểm

UID 0 trong container dùng namespaces/capabilities mặc định không đồng nghĩa toàn quyền host; tuy nhiên **root trong container** làm tăng tác động nếu có mount bí mật, kernel vulnerability, host namespace, capability hoặc misconfiguration. `runAsNonRoot` giảm một lớp rủi ro nhưng **không bảo đảm escape không thể xảy ra**.

~~~yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  runAsGroup: 10001
~~~

Nếu image/app bắt buộc root để bind port 80 hoặc ghi vào root filesystem, nên sửa image/app (ví dụ bind cổng cao, cấp quyền thư mục đúng) thay vì mặc định thêm `privileged: true`. UID 10001 là **ví dụ**, cần phù hợp file ownership/entrypoint của image được dùng.

### 2.4. Linux capabilities: “không root” vẫn có thể có quyền kernel

Linux capabilities chia nhỏ một số đặc quyền truyền thống của root, chẳng hạn cấu hình network hoặc thao tác hệ thống. Container runtime có bộ capabilities mặc định theo cấu hình; một non-root user cũng có thể nhận capabilities qua cơ chế phù hợp nếu cấu hình cấp.

~~~yaml
securityContext:
  allowPrivilegeEscalation: false
  capabilities:
    drop: ["ALL"]
~~~

`drop: ["ALL"]` loại bỏ default capabilities đã được cấp cho process; ứng dụng thật đôi khi cần **một capability rất cụ thể** được review, không phải cả `SYS_ADMIN` hay `NET_ADMIN`. Dùng `allowPrivilegeEscalation: false` giúp giảm khả năng tăng quyền qua exec/setuid/file capabilities trong phạm vi Linux semantics, nhưng không coi đây là sự thay thế của sandbox runtime.

Một số điều kiện như `privileged: true` có thể làm cách hiểu `allowPrivilegeEscalation` không còn như kỳ vọng. Vì thế phải xem **toàn bộ PodSpec cuối cùng sau mutation/admission**, không chỉ một đoạn YAML securityContext.

### 2.5. Seccomp, AppArmor và SELinux

Ba cơ chế bảo vệ khác nhau:

- **seccomp** lọc/giới hạn tập syscalls theo profile. `RuntimeDefault` dùng profile do runtime cung cấp, không đồng nghĩa chặn mọi kernel exploit.
- **AppArmor** là MAC (Mandatory Access Control) theo profile cho process: có thể giới hạn file/network/capabilities theo hỗ trợ của kernel/node.
- **SELinux** dùng labels và policy MAC để kiểm soát tương tác giữa tiến trình/tệp/tài nguyên khi được cấu hình.

Ví dụ seccomp:

~~~yaml
securityContext:
  seccompProfile:
    type: RuntimeDefault
~~~

Để sử dụng Localhost seccomp/AppArmor profile, node phải có profile phù hợp được cài/triển khai an toàn. Profile mạnh có thể chặn app hợp lệ; profile không hỗ trợ hoặc không được enforce không tạo bảo vệ. Không tự coi tên annotation hoặc một field YAML là bằng chứng runtime thực sự đã enforce.

### 2.6. Read-only root filesystem không làm mọi volume read-only

~~~yaml
securityContext:
  readOnlyRootFilesystem: true
~~~

Điều này hạn chế ghi vào **root filesystem** của container. Nó **không tự** làm mọi mounted volume/Secret/PVC/`emptyDir` read-only và không ngăn ghi ra external storage/network. Nếu app cần đường dẫn tạm, có thể dùng `emptyDir` với sizeLimit và mount chỉ vào path cần:

~~~yaml
volumes:
  - name: scratch
    emptyDir:
      sizeLimit: 16Mi
containers:
  - name: app
    image: docker.io/library/busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    volumeMounts:
      - name: scratch
        mountPath: /tmp
~~~

`emptyDir` vẫn là storage gắn vòng đời Pod, có thể sử dụng node disk/memory tùy medium và ảnh hưởng node capacity; `sizeLimit` có giới hạn thực tế tùy backend/quota/ephemeral storage accounting. Không dùng volume tạm để xử lý dữ liệu khách hàng cần lưu bền hoặc chứa credentials lâu dài.

## 3. Pod: cùng một Pod không phải hai tenant độc lập

**Pod là đơn vị triển khai có ranh giới chia sẻ**. Nhiều containers trong cùng một Pod được thiết kế để phối hợp với nhau, không phải để đặt hai đoạn code đối kháng độc lập và kỳ vọng isolation tương đương hai VMs.

### 3.1. Chia sẻ network namespace

Hai containers cùng Pod thường chia sẻ **Pod IP, network interfaces và port space**. Một container có thể gọi localhost tới cổng của container khác nếu dịch vụ lắng nghe và network stack cho phép.

~~~text
Pod IP: 10.x.y.z
  Container A: HTTP app :8080
  Container B: sidecar :15001

Container B → http://127.0.0.1:8080
~~~

Kubernetes NetworkPolicy thông thường áp trên **Pod endpoints**, không cung cấp một firewall chung cho traffic localhost giữa containers trong cùng Pod. Đặt code không tin cậy vào một sidecar cạnh container giữ secrets nhạy cảm là thiết kế sai trust boundary.

### 3.2. Chia sẻ volume có chủ đích

Một Pod có thể mount cùng `emptyDir`/PVC vào nhiều containers. Nếu mã không tin cậy được mount read-write cùng volume chứa artifact/credential của sidecar, nó có thể đọc/sửa dữ liệu theo permission filesystem.

~~~yaml
volumes:
  - name: shared-data
    emptyDir: {}
containers:
  - name: app
    image: docker.io/library/busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    volumeMounts:
      - name: shared-data
        mountPath: /work
  - name: helper
    image: docker.io/library/busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    volumeMounts:
      - name: shared-data
        mountPath: /work
~~~

Manifest chỉ minh họa sharing, **không phải mẫu để chạy code không tin cậy**. Nếu có trust boundary giữa app/helper, tách Pods và giao tiếp qua API được xác thực/ủy quyền, không dựa vào việc chúng là hai container names.

### 3.3. Process namespace sharing và debug containers

Mặc định containers trong Pod có process isolation riêng theo runtime/config; `shareProcessNamespace: true` cho phép chia sẻ PID namespace trong Pod. Điều đó hỗ trợ debugging nhưng có thể làm lộ process metadata, `/proc`, environment/arguments hoặc giao tiếp process tùy permissions.

~~~yaml
spec:
  shareProcessNamespace: true  # Chỉ khi có nhu cầu rõ, không mặc định cho untrusted.
~~~

Ephemeral containers để debug cũng có thể tương tác với workload đang chạy và truy cập thông tin nhạy cảm tùy security context/process namespace. Vì vậy `pods/ephemeralcontainers` và `pods/exec` là **RBAC permissions nhạy cảm**, không cấp cho người dùng chạy code không tin cậy.

### 3.4. Init containers và sidecars cùng chia sẻ rủi ro

Init container có thể chuẩn bị data/volume được main container dùng; nếu init script hoặc image từ nguồn không tin cậy bị chiếm, hậu quả có thể xảy ra **trước khi main app start**. Sidecar của service mesh/telemetry có thể cần kết nối hoặc credentials khác, làm tăng surface.

Review **tất cả** `containers[]`, `initContainers[]` và injected sidecars sau admission. Không chỉ harden container app mà bỏ qua sidecar có root, capabilities hoặc mounts rộng.

## 4. Từ Pod tới node: những cấu hình làm thu hẹp hoặc biến mất ranh giới

Node vận hành **kubelet, container runtime, network/storage plugins, kernel và nhiều Pods của các workload khác nhau**. Khi code không tin cậy chạy chung kernel với node, phải đánh giá cả **quyền trong container** lẫn **khả năng tiếp cận thành phần trên host**.

### 4.1. Privileged container

~~~yaml
# PHẢN VÍ DỤ để nhận diện — KHÔNG ÁP DỤNG cho mã không tin cậy.
securityContext:
  privileged: true
~~~

Container privileged có thể nhận nhiều khả năng truy cập kernel/devices vượt cấu hình container mặc định; tùy runtime/OS, nó có thể vô hiệu hoặc làm yếu đáng kể một số confinement mechanisms. Đây là **ngưỡng rủi ro rất cao** khi code được thực thi do người không tin cậy kiểm soát.

Không tự cấp `privileged: true` để sửa lỗi ứng dụng không mở được port, thiếu permission file, không mount được filesystem hoặc một test báo “operation not permitted”. Phải kiểm operation cụ thể rồi quyết định có thể thay image, thêm mount hẹp, capability hẹp hoặc dùng một service được quản trị thay thế không.

Các DaemonSets như CNI/CSI/monitoring/node agents đôi khi cần đặc quyền phục vụ hạ tầng. **Tư cách “system agent” phải đến từ supply-chain và platform ownership**, không phải vì workload tự gắn nhãn `system`.

### 4.2. Host namespaces

~~~yaml
# CÁC CỜ RỦI RO — không bật trong lab/production untrusted.
spec:
  hostNetwork: true
  hostPID: true
  hostIPC: true
~~~

| Field | Ranh giới bị ảnh hưởng | Hệ quả cần đánh giá |
| --- | --- | --- |
| `hostNetwork: true` | Pod dùng network namespace của node | Nhìn/thao tác trong network context của host theo process capabilities; NetworkPolicy có thể khác |
| `hostPID: true` | Pod chia sẻ PID namespace host | Có thể quan sát processes host và tương tác tùy Linux permissions |
| `hostIPC: true` | Pod chia sẻ IPC namespace host | Có thể tác động/đọc IPC resources tùy permissions |
| `hostUsers: false` nếu được hỗ trợ | Pod dùng user namespace tách UID/GID khỏi host | Có thể giảm rủi ro UID 0 trong Pod ánh xạ sang root host, nhưng không thay sandbox/kernel isolation |

Các cờ host namespaces thường bị hạn chế bởi Pod Security Standards. **Dùng Pod UID không phải root không tự xóa mọi rủi ro của hostNetwork/hostPID/hostIPC** nếu có lỗ hổng hoặc tương tác sai với host services.

### 4.3. hostPath và host volumes

`hostPath` cho Pod mount một path từ filesystem của **node**. Nếu path chứa cấu hình kubelet, socket runtime, credentials, logs hay file của workload khác, Pod có thể tiếp xúc dữ liệu/vùng điều khiển vượt phạm vi ứng dụng.

~~~yaml
# PHẢN VÍ DỤ NHẬN DIỆN — không áp dụng manifest này.
volumes:
  - name: host-root
    hostPath:
      path: /
      type: Directory
~~~

Mount `/` từ host vào untrusted container là rủi ro nghiêm trọng; nếu container còn có quyền ghi hoặc capability cao, hậu quả có thể rất lớn. Ngay cả mount `readOnly: true` **không tự đủ** nếu bản thân dữ liệu host chứa secrets hoặc có các cơ chế mount khác.

Đặc biệt lưu ý **runtime control sockets** như đường dẫn Docker socket trong môi trường dùng Docker, socket của containerd/CRI-O hoặc kubelet endpoints. Quyền truy cập một socket điều khiển runtime có thể tương đương quyền quản lý các containers/host, tùy socket API và access controls. **Không mount socket này vào Pod thực thi code không tin cậy**, kể cả để tiện build image.

Khi CI cần build OCI image, ưu tiên **remote build service, rootless builder được kiểm chứng, ephemeral sandbox hoặc isolated dedicated runners**, không cấp full container-runtime socket của node production.

### 4.4. Device mounts và mountPropagation

Gán thiết bị host, GPU, FUSE hoặc volume mounts với propagation rộng có thể tạo các đường chia sẻ ngoài dự kiến. Một số thiết bị cần node-level driver/plugin; tài nguyên GPU có cơ chế sharing và isolation riêng, không thể suy “chỉ định GPU resource limit” là bảo vệ toàn bộ device/kernel.

`mountPropagation: Bidirectional` cho phép propagation mount giữa host/container theo semantics và thường đòi quyền tương ứng, do đó **không dùng cho code untrusted**. Với CSI plugins/DaemonSets đặc quyền, chỉ platform owner được phép vận hành theo thiết kế driver; không đưa sidecar plugin đặc quyền vào Pod của người dùng tùy ý.

### 4.5. Kernel là shared failure domain

Thông thường, **mọi container trên cùng Linux node dùng chung kernel**. RuntimeDefault seccomp và capabilities giảm attack surface, nhưng nếu attacker khai thác được một lỗi kernel/container runtime thích hợp, tác động có thể vượt container sang node. Không có YAML nào bảo đảm tuyệt đối “kernel escape không thể xảy ra”.

Vì thế quản lý **node OS/kernel/container runtime patching**, image provenance, reboot/rollout có kế hoạch, runtime security telemetry và **node blast radius** quan trọng như securityContext trong Pod.

### 4.6. Node compromise ảnh hưởng những gì?

Nếu một node bị chiếm quyền với đặc quyền cao, attacker có thể có cơ hội tiếp cận:

- Process/memory/files/volumes của các Pods trên node, tùy isolation/storage và kỹ thuật tấn công.
- Kubelet credentials hoặc cấu hình node access; Node authorizer/NodeRestriction được thiết kế giới hạn identity node, nhưng không thay ranh giới host process.
- ServiceAccount tokens/Secrets đang được sử dụng bởi workload trên node nếu cơ chế bảo vệ và lưu trữ cho phép.
- Container runtime, plugin sockets, local logs và network traffic host.
- Cloud instance identity, instance metadata service (IMDS) hoặc mounted cloud credentials nếu node có đường truy cập và quyền.

**Không kết luận node compromise đồng nghĩa toàn cluster compromise trong mọi thiết kế**, nhưng cũng không cho rằng Node authorizer bảo vệ được mọi điều nếu attacker chiếm host. Cần xem RBAC/iam, workload credential scopes, trusted daemon workloads, control plane access và cloud IAM blast radius.

## 5. Ranh giới node ↔ cluster: Kubernetes API, RBAC và identity

### 5.1. ServiceAccount token trong container

Một Pod được auto-mount ServiceAccount token có thể dùng credential để gọi API server theo quyền của ServiceAccount đó. Mã không tin cậy chạy trong container **nên được giả định có thể đọc những file/token mà process được phép truy cập**.

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: sandbox-example
spec:
  serviceAccountName: sandbox-runner
  automountServiceAccountToken: false
  containers:
    - name: app
      image: docker.io/library/busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
~~~

`automountServiceAccountToken: false` giảm việc cấp credential API **tự động** khi Pod không cần. Đây **không phải một sandbox tuyệt đối**: người được phép tạo Pod có thể yêu cầu token projection tường minh hoặc dùng các sources khác tùy cluster/admission. Nếu Pod vẫn cần API, cấp projected token có audience phù hợp, thời hạn ngắn và **RBAC tối thiểu**.

### 5.2. Không gắn ServiceAccount mạnh cho Pod chạy code user

**Lỗi thiết kế nguy hiểm:** platform controller tạo Pod từ code người dùng nhưng gán `serviceAccountName: platform-operator` có quyền tạo/xóa workloads, đọc Secrets hoặc cập nhật RBAC toàn cluster. Nếu code của tenant đọc được token tương ứng, blast radius vượt xa một Pod.

Phương án phù hợp:

1. **Platform controller** dùng identity riêng với quyền quản lý lifecycle sandbox.
2. **Sandbox Pod** dùng ServiceAccount riêng **không có RBAC grants cần thiết**, tắt auto-mount khi có thể.
3. Admission chặn Pod untrusted chọn ServiceAccount tùy ý, đặc biệt ServiceAccount của controller.
4. Tenant không được quyền chỉnh ClusterRoleBindings, admission policies hoặc RuntimeClass của platform.
5. Token của controller không được mount vào container chạy user code, không truyền qua environment variables hoặc shared volume.

Kubernetes RBAC cơ bản **không tự kiểm quyền “được dùng ServiceAccount X” khi tạo Pod**. Nếu một tenant có quyền tạo Pod và được phép chọn ServiceAccount có quyền cao trong cùng namespace, đây có thể là đường leo thang gián tiếp. Cần namespace separation và admission guardrails ngoài RBAC.

### 5.3. Secrets và CSI storage

Pod có thể đọc dữ liệu trong Secret volume/env khi được mount hoặc inject, dù code trong container không có RBAC trực tiếp `get secrets`. **Không coi Secret mount là vùng bí mật an toàn trước process chạy bên trong Pod**. Tránh đặt production credentials hoặc signing keys cạnh code không tin cậy.

PVC/CSI mount có thể chứa dữ liệu của tenant khác nếu cấu hình storage lifecycle, claim binding hoặc multi-writer sai; securityContext không sửa được lỗi chia sẻ volume. Cần cô lập PVC, ownership, retention, encryption, access mode và backup/cleanup theo thiết kế.

### 5.4. RBAC là quyền Kubernetes API, không phải tất cả cloud IAM

Một Pod không có RBAC vẫn có thể tiếp cận cloud APIs nếu được cấp workload identity federation/instance role hoặc metadata credentials. Ngược lại, RoleBinding cho phép `get pods` không tự cấp quyền object storage.

~~~text
Pod → Kubernetes API          : Kubernetes authentication + RBAC
Pod → Object store / Cloud IAM: Cloud workload identity / IAM policy
Pod → Internal HTTP API        : App identity, network policy, mTLS/authz
Pod → Secret mounted in Pod    : File permissions, mount/volume controls
Pod → Node runtime socket      : Host/runtime access controls
~~~

Đánh giá từng đường riêng. **Không dùng một “no RBAC” check để tuyên bố Pod không có bất kỳ credential hoặc khả năng exfiltration nào**.

### 5.5. Kubelet, CNI/CSI và node agents

Kubelet và các DaemonSets privileged thực hiện chức năng điều phối trên node. Một số control planes/addons cấp các quyền cluster-scoped cho controllers. Khi code không tin cậy chạy gần những thành phần này:

- Đừng để nó mount sockets/host files của agents.
- Không dùng cùng Pod/volume với trusted controller.
- Dùng admission policy chặn host namespaces, hostPath, privileged và nguy cơ patch workload.
- Cập nhật node, CNI/CSI drivers và rà quyền của DaemonSet.
- Đặt node labels/taints quản trị bởi platform, không cho tenant tự thay security labels để được scheduler tin.

## 6. Network boundary: hạn chế egress và lateral movement

Container không cần vượt kernel để gây hại nếu network cho phép nó kết nối đến database, APIs nội bộ, metadata service, DNS hoặc hệ thống của tenant khác.

### 6.1. NetworkPolicy làm gì và không làm gì?

`NetworkPolicy` chuẩn thường là chính sách **L3/L4 trên Pod traffic**: chọn Pods bằng labels/namespace selectors, quy định ingress/egress theo IP blocks, namespace/Pod selectors và ports. Nó phụ thuộc **CNI có thực thi NetworkPolicy**.

NetworkPolicy **không tự**:

- Mã hóa traffic hoặc bật mTLS.
- Xác thực HTTP user, JWT hoặc ứng dụng.
- Bảo vệ node filesystem/runtime sockets.
- Giới hạn truy cập localhost giữa containers trong cùng Pod theo cách tạo tenant isolation.
- Bảo đảm lọc FQDN/HTTP path/L7 theo API chuẩn.
- Áp dụng cùng semantics cho hostNetwork/node traffic, DNAT/SNAT và NodeLocal DNS trên mọi CNI.
- Ngăn mọi dạng exfiltration khi vẫn cho egress tới proxy hoặc endpoint do attacker kiểm soát.

### 6.2. Default deny cần cả ingress lẫn egress

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-all-pod-ingress-egress
  namespace: sandbox-net-lab
spec:
  podSelector: {}
  policyTypes: ["Ingress", "Egress"]
  ingress: []
  egress: []
~~~

Ví dụ này chỉ để giải thích chính sách; **không apply vào namespace có workload đang chạy hoặc vào namespace dùng chung** vì có thể làm mất DNS, API server access, metrics, HTTP traffic hoặc dependencies khác. Policy chỉ có hiệu quả nếu CNI thực thi. Những **allow NetworkPolicies khác được cộng dồn**, nên một deny-all policy không thể phủ định một allow policy đã tồn tại.

NetworkPolicy là isolation của **network endpoint**, không là bằng chứng rằng code không thể tương tác với kernel, hostPath hoặc ServiceAccount token đã mount.

### 6.3. DNS, NAT và metadata endpoints

Egress isolation phải xem:

- DNS resolver của cluster (`kube-dns/CoreDNS` hoặc NodeLocal DNSCache), cả UDP/TCP 53 khi có nhu cầu và cấu hình thực tế.
- API server Service VIP vs API server endpoints ngoài cluster; các flow có thể trải qua NAT và được CNI đánh giá ở bước khác nhau.
- Cloud metadata address, node-local agents, private network routes, IPv4/IPv6 và internet egress gateways.
- Proxy chung, NAT gateways, external DNS-over-HTTPS và egress allowlists.
- HostNetwork Pods/host services hoặc CNI-specific policies.

Không mặc định “default-deny egress” cắt được mọi đường cloud metadata trên mọi cloud/CNI. **Đo bằng probes an toàn, policy telemetry và tài liệu provider** trong môi trường thử nghiệm; không truy xuất credentials của instance metadata service để kiểm tra.

### 6.4. NetworkPolicy không đủ cho nhiều tenants có ý đồ đối kháng

Nếu attacker có thể chạy code trong Pod với quyền tùy ý mở network connections, cần một thiết kế egress policy **enforced**, private network isolation, workload identities hẹp, DNS/HTTP proxy được quản trị và giám sát exfiltration. Tùy môi trường, **dedicated node hoặc separate cluster/network account** mới đạt mục tiêu tenant isolation.

## 7. Pod Security Standards và Pod Security Admission

Kubernetes định nghĩa **Pod Security Standards (PSS)** với ba profiles:

| Profile | Mục tiêu | Dùng ở đâu? | Giới hạn |
| --- | --- | --- | --- |
| **Privileged** | Chính sách gần như không hạn chế các trường Pod security | Namespaces hạ tầng cần đặc quyền có kiểm soát | Không an toàn để làm policy mặc định cho untrusted |
| **Baseline** | Chặn những hình thức leo thang rõ ràng/đã biết | Workloads phổ thông cần chuyển đổi dần | Chưa đáp ứng mọi hardening của Restricted |
| **Restricted** | Áp nhiều giới hạn theo best practices hardening Pod | Workload ứng dụng và lab untrusted có thể tương thích | Không thay VM boundary, NetworkPolicy, RBAC, supply chain hay runtime updates |

### 7.1. PSA là admission, không phải sandbox runtime

**Pod Security Admission (PSA)** kiểm các Pod security fields khi Pod hoặc Pod template liên quan được gửi tới API theo policy được cấu hình. PSA không tự vá kernel, không quét code/image, không mã hóa storage, không tạo NetworkPolicy, không thiết lập IAM và không kiểm tra toàn bộ các quan hệ giữa ServiceAccount/Secrets.

PSA namespace labels mẫu:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: workload-security-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
~~~

**KHÔNG apply namespace này trên một namespace đã có workload** mà chưa thử compatibility. `enforce` từ chối Pod mới không phù hợp, `warn` trả warning ở API response, `audit` thêm annotation/dữ liệu phù hợp trong audit flow. Những modes này **không tự sửa Pod đang chạy** thành an toàn hoặc kill Pods đã được tạo trước.

Trong production, nên xem xét **pin version label** `pod-security.kubernetes.io/enforce-version`, `audit-version`, `warn-version` theo phiên bản Kubernetes đã kiểm tra để tránh tiêu chuẩn đổi theo upgrade, rồi chủ động review khi nâng version. Không bịa version label cụ thể khi không biết version cluster.

### 7.2. Restricted yêu cầu những gì?

Các kiểm soát thường được đánh giá trên Linux workloads theo version gồm:

- Không dùng privileged containers.
- Không dùng hostPID/hostIPC/hostNetwork theo Restricted/Baseline controls.
- Không dùng hostPath volumes và một số volume types không được phép.
- Yêu cầu `allowPrivilegeEscalation: false` cho Linux containers trong các điều kiện áp dụng.
- Yêu cầu non-root process theo `runAsNonRoot: true` hoặc bảo đảm phù hợp; không cho `runAsUser: 0` theo policy.
- Yêu cầu capabilities drop `ALL` (chỉ cho phép bổ sung một số capability hạn chế khi policy hỗ trợ).
- Yêu cầu seccomp profile phù hợp, không dùng `Unconfined` cho Linux.
- Hạn chế AppArmor/SELinux settings, procMount và các tùy chọn khác theo profile/version.

**Chi tiết thay đổi theo Kubernetes/PSS version và OS field**. Ví dụ các field chỉ áp dụng Linux có cách đánh giá khác với Windows containers, và version tương thích cần được xác minh. Đừng áp copy-paste Linux `securityContext` như một cam kết an toàn trên Windows nodes.

### 7.3. PSA không mặc định enforce Restricted trên toàn cluster

Việc control plane có Pod Security Admission plugin không có nghĩa mọi namespace đang bị enforce Restricted. Cluster có thể dùng namespace labels khác, policy mặc định khác hoặc **exemptions** cho usernames/namespaces/runtime classes theo cấu hình quản trị.

~~~bash
kubectl get namespace workload-security-lab --show-labels
kubectl get namespace workload-security-lab -o yaml
~~~

Chỉ nhìn một PodSpec có `runAsNonRoot` không chứng minh admission đang enforce. Để kiểm tra, cần xem namespace labels, API responses, cluster admission configuration và có thể thử **server-side dry-run** cho manifest vi phạm (trong namespace lab riêng, không chạy Pod không an toàn).

### 7.4. Không sửa namespace labels để bypass policy

Một actor có quyền update namespace labels có thể làm thay đổi profile PSA được áp dụng trong mô hình tùy cấu hình. Vì vậy **quyền sửa Namespace** và các policy labels phải được kiểm soát bởi platform/security owner. Kubernetes có thêm protections với việc thay đổi PSA labels tùy authorizer/admission version, nhưng không dựa vào một cơ chế đơn lẻ để bảo vệ boundary.

### 7.5. Restricted không nhất thiết đòi root filesystem read-only

`readOnlyRootFilesystem: true` là hardening hữu ích, nhưng **không nên tuyên bố đó luôn là một requirement bắt buộc của PSS Restricted**. Cấu hình ứng dụng nên đặt root FS read-only khi tương thích, ngoài các field Restricted thực sự kiểm.

## 8. Sandbox runtime và RuntimeClass: khi shared kernel không đủ

Với code attacker có thể tùy ý thực thi, Linux container hardening chỉ là một phần của threat model. Một số nền tảng dùng **sandboxed container runtime** nhằm thêm ranh giới giữa process không tin cậy và host kernel, hoặc dùng **VM/microVM isolation**.

### 8.1. So sánh các mô hình isolation

| Mô hình | Ranh giới chính | Điểm mạnh | Giới hạn/chi phí |
| --- | --- | --- | --- |
| Container OCI tiêu chuẩn trên shared node | Linux namespaces/cgroups/LSM/seccomp, **chung kernel host** | Nhanh, mật độ cao, hệ sinh thái rộng | Kernel/runtime shared attack surface |
| Container hardened + PSA Restricted | Như trên, thêm admission và SecurityContext | Giảm nhiều cấu hình dễ leo thang | Vẫn chung kernel; không thay tenant isolation mạnh |
| **gVisor** hoặc user-space kernel sandbox | Interception/emulation nhiều syscalls, giảm tương tác trực tiếp với host kernel | Giảm một số host-kernel attack surface | Syscall/performance/compatibility trade-off; không bảo đảm tuyệt đối |
| **Kata Containers** hoặc VM-backed sandbox | Guest kernel/VM isolation do hypervisor quản lý | Ranh giới kernel được tách tốt hơn cho nhiều threat models | Memory/startup overhead, thiết bị/storage/network integration, hypervisor vulnerabilities |
| Dedicated nodes (per tenant/trust tier) | Host/kernel không dùng chung với tenant khác | Cắt rủi ro cross-tenant trên cùng node | Kube API/control plane/cloud account có thể vẫn chung |
| Dedicated cluster + cloud/account boundary | API server/node pools/credentials & governance riêng | Thu hẹp blast radius cross-cluster, quản lý independent | Cost, vận hành, networking/organization trust vẫn cần thiết kế |

Tên runtime không tự bảo đảm “cách ly an toàn”. Phải kiểm runtime version/patches, sandbox implementation, syscall compatibility, thiết bị được pass-through, image/startup behavior, kernel/guest kernel update, monitoring và **mức đối kháng cụ thể**. Một VM dùng chung credentials/proxy rộng vẫn có thể exfiltrate dữ liệu qua network.

### 8.2. RuntimeClass chọn runtime handler, không tự cài runtime

Kubernetes cung cấp API `RuntimeClass` để Pod có thể yêu cầu một runtime handler đã được platform thiết lập:

~~~yaml
# VÍ DỤ KHÁI NIỆM cho cluster đã cài sandbox handler.
apiVersion: node.k8s.io/v1
kind: RuntimeClass
metadata:
  name: sandboxed
handler: REPLACE_WITH_INSTALLED_RUNTIME_HANDLER
~~~

Pod chỉ định:

~~~yaml
spec:
  runtimeClassName: sandboxed
~~~

**Không apply nguyên văn**: `REPLACE_WITH_INSTALLED_RUNTIME_HANDLER` là placeholder; runtime class chỉ hoạt động nếu runtime/CRI, nodes, handler và scheduling đã được platform owner cài/cấu hình. Đặt `runtimeClassName` đơn thuần **không biến runc/containerd tiêu chuẩn thành Kata hoặc gVisor**, và không có nghĩa cloud cluster chắc chắn hỗ trợ.

RuntimeClass còn có thể khai báo **scheduling constraints** và **overhead** để phản ánh node availability và Pod resources. Chi tiết phải theo plugin/provider và workload compatibility; chọn RuntimeClass sai có thể làm Pod `Pending` hoặc container không start.

### 8.3. RuntimeClassName không phải policy nếu tenant có thể bỏ field

Một operator tạo runtime class `sandboxed` nhưng tenant có quyền tạo Pod và tùy ý bỏ `runtimeClassName`. Nếu không có admission policy bắt buộc, code untrusted có thể chạy bằng runtime mặc định.

Để đạt policy “mọi Pod trong namespace untrusted phải dùng sandbox runtime”, cần:

1. Admission validation chặn Pod không dùng đúng `runtimeClassName` hoặc mutation đáng tin kết hợp validation.
2. Quản lý quyền thay RuntimeClass/namespace labels/node placement của tenants.
3. Kiểm runtime handler thực tế trên nodes và không cho fallback im lặng sang runtime yếu hơn.
4. Thu thập evidence từ admission, PodSpec, scheduler và runtime telemetry.
5. Thử thất bại khi runtime không có: **fail closed**, không tự chạy runc mặc định để “tạm phục vụ”.

PSA có thể chấp nhận Restricted Pod dùng runtime mặc định; nó **không thay policy chọn sandbox runtime** theo thiết kế platform.

### 8.4. gVisor/Kata cũng cần least-privilege và network isolation

Sandbox runtime giảm một số risk classes liên quan syscall/host kernel, **không** tự bảo vệ:

- Token/Secret đã được đưa vào Pod.
- Network egress đến private APIs/cloud metadata hoặc Internet.
- Mã độc tự gửi dữ liệu hợp lệ mà nó có thể đọc.
- Tài nguyên cloud được cấp qua IAM role quá rộng.
- Side-channel, timing/resource contention hoặc hardware/device pass-through risk.
- Thao tác API server được RBAC cho phép quá mức.

Vì vậy phải kết hợp Sandbox + **PSA/Pod hardening + identity + RBAC + egress + quotas + dedicated placement** theo nhu cầu.

## 9. Node placement, tenant isolation và dedicated clusters

### 9.1. Taints/tolerations và node affinity là cơ chế scheduling

Node pool có label và taint để phân biệt workloads:

~~~yaml
# TRÍCH PODSPEC minh họa placement; không áp dụng nếu không có node pool.
spec:
  nodeSelector:
    workload-isolation: sandbox
  tolerations:
    - key: workload-isolation
      operator: Equal
      value: sandbox
      effect: NoSchedule
~~~

Điều này hướng scheduler đặt Pod vào nodes có label/taint phù hợp, nhưng **không tự là security boundary**:

- `NoSchedule` ngăn những Pods **không có toleration** đặt lên node, nhưng Pod được tenant kiểm soát có thể cố thêm toleration nếu không có admission restriction.
- `nodeSelector` yêu cầu label đúng; nếu user có quyền sửa PodSpec, họ có thể bỏ/chỉnh selector nếu admission không enforce.
- Node labels được tin dùng cho policy placement phải thuộc nhóm **platform quản trị**. Không cho tenant/kubelet không tin cậy tự tạo hoặc sửa những nhãn dùng để khẳng định security isolation.
- `RuntimeClass.scheduling` có thể giúp chọn đúng nodes; vẫn cần validation/ownership.

Khi yêu cầu node pool dedicated cho code không tin cậy, hãy kiểm **scheduler enforcement và admission**, không chỉ nhìn cluster có taint.

### 9.2. Dedicated nodes giảm cross-tenant kernel sharing

Nếu người dùng tùy ý submit code, đặt code untrusted trên node pool riêng giúp không chạy chung host kernel với dữ liệu production hoặc control-plane-adjacent workloads. Cần tiếp tục đánh giá:

- Kubelet/node credential và quyền tương tác API server.
- DaemonSets privileged được đặt tự động trên sandbox nodes.
- Node metadata/instance IAM role có thể truy cập cloud services.
- Network access giữa sandbox node subnet và production networks.
- Storage volumes/CSI daemon host mounts.
- Node egress gateways và logs có thể chứa data.
- Node image/runtime patching, wipe/reprovision và thời gian sử dụng của node.

**Dedicated node không tự chia tách Kubernetes API, namespaces, controllers hoặc cloud account**. Nó chủ yếu giảm blast radius và shared kernel giữa workload classes.

### 9.3. Khi cần dedicated cluster?

Các kịch bản nên cân nhắc cluster hoặc account/project riêng:

- Dịch vụ công khai chạy code không xác minh nguồn với số lượng lớn tenants không tin nhau.
- Dữ liệu production có mức nhạy cảm cao, không chấp nhận rủi ro shared control plane/cluster admin.
- Build từ untrusted pull requests có thể cố đánh cắp pipeline secrets hoặc container runtime/registry creds.
- Khách hàng có yêu cầu compliance/hard isolation độc lập với các tenants khác.
- Runtime sandbox/patching/PSA/egress không thể được enforce và kiểm chứng đầy đủ trên cluster hiện tại.

Kể cả dedicated cluster, vẫn cần **tách cloud IAM, secrets, networks, VPC peering, build caches, container registry permissions, KMS keys, billing quotas**. Nếu sandbox cluster dùng cùng cloud admin credentials với production, boundary có thể bị phá từ bên ngoài Kubernetes.

### 9.4. Chọn cấp isolation theo risk appetite

| Mức code/asset | Mục tiêu | Lựa chọn hướng tới |
| --- | --- | --- |
| App nội bộ đã review, không có user code execution | Hardening và guardrails cơ bản | PSA Restricted, least-privilege SA, seccomp, NetworkPolicy, patching |
| Plugin/vendor code cần chạy trong hệ thống | Giảm quyền và tác động một plugin bị chiếm | Container hardening + sandbox/dedicated pool khi phù hợp |
| CI cho PR từ fork bên ngoài, không tin build script | Tránh exfiltration CI/production secrets | Ephemeral runner, không có prod tokens, sandbox/VM, restricted egress/caches |
| Public online judge hoặc notebook execute tùy ý | Chống code đối kháng và cross-tenant breach | Strong runtime isolation/VM + dedicated nodes/clusters tùy threat model |
| Regulated data/high-value secrets trên cluster production | Không cho untrusted chia sẻ failure domain | Tách cluster/account/network, không co-locate với code không tin cậy |

**Không dùng một nhãn “trusted” trong Kubernetes metadata làm bằng chứng đáng tin** nếu ai có quyền tạo/sửa Pod labels cũng có thể tự đặt nhãn ấy. Chính sách phải dựa trên nguồn cấp tin cậy hoặc admission/identity được quản trị.

## 10. SecurityContext: hardening thực tế nhưng phải kiểm cả Pod

### 10.1. Pod minh họa với các lớp bảo vệ phổ biến

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: hardened-demo
  namespace: workload-security-lab
  labels:
    app: hardened-demo
spec:
  serviceAccountName: sandbox-runner
  automountServiceAccountToken: false
  hostNetwork: false
  hostPID: false
  hostIPC: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  restartPolicy: Never
  containers:
    - name: app
      image: docker.io/library/busybox:1.36
      imagePullPolicy: IfNotPresent
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "Đây là workload giả lập vô hại."
          echo "Không thực thi code từ người dùng."
          sleep 3600
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
          ephemeral-storage: 8Mi
        limits:
          cpu: 100m
          memory: 64Mi
          ephemeral-storage: 32Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
        runAsNonRoot: true
        seccompProfile:
          type: RuntimeDefault
~~~

Đây là **mẫu cho lab vô hại**, không phải runtime sandbox production để chạy arbitrary code. Chỉ dùng trên cluster thử nghiệm, với image được phê duyệt. Với một ứng dụng thực, cần sửa UID/GID, filesystem permissions, writable mounts, networking và probe. `restartPolicy: Never` không hỗ trợ Deployment replicas theo cùng cách vì Deployment yêu cầu Always; ví dụ chủ ý dùng Pod thực hành chạy ngắn.

### 10.2. Đọc từng trường securityContext

| Field | Bảo vệ mong muốn | Điều không bảo đảm |
| --- | --- | --- |
| `runAsNonRoot: true` | Ngăn chạy root theo kiểm tra runtime tương ứng | Không tạo kernel boundary hay kiểm host mounts |
| `runAsUser: 10001` | Chọn UID non-root cụ thể | Không tự tạo filesystem permissions phù hợp |
| `runAsGroup: 10001` | Đặt primary GID | Không ngăn supplementary group hoặc mounts khác nếu được cấp |
| `allowPrivilegeEscalation: false` | Hạn chế cơ chế tăng quyền qua exec theo Linux semantics | Không chữa hostPath/privileged hoặc code được phép gọi API |
| `capabilities.drop: ALL` | Gỡ các Linux capabilities từ default set | Không chặn mọi syscall hoặc network |
| `seccompProfile: RuntimeDefault` | Áp profile syscall của runtime | Không bảo đảm block mọi kernel exploit |
| `readOnlyRootFilesystem: true` | Giảm khả năng sửa rootfs | Không làm mọi mounted volume hay network read-only |
| `automountServiceAccountToken: false` | Không tự đưa API token vào Pod | Không ngăn user khai báo explicit token projection |
| CPU/memory/ephemeral-storage limits | Giới hạn tiêu thụ một số tài nguyên | Không chặn mọi DoS/egress/credential leak |
| `hostNetwork/hostPID/hostIPC:false` | Tránh chủ ý dùng host namespaces | Không tạo kernel riêng |

### 10.3. Kiểm file permissions trong image

Ứng dụng chạy dưới UID 10001 chỉ hoạt động nếu entrypoint executable, thư viện, working directory và các mount paths có permission phù hợp. Nếu thiếu quyền, **đừng giải quyết bằng privileged: true hoặc chmod 777 trên hostPath**. Xây image với ownership phù hợp và writable `emptyDir` chỉ ở nơi cần, xác nhận file ownership mà không chạm host.

### 10.4. User namespaces `hostUsers: false`

Trên những Kubernetes versions, OS và container runtimes hỗ trợ Pod user namespaces theo cấu hình tương ứng, `spec.hostUsers: false` có thể ánh xạ UID/GID bên trong Pod sang một dải UID/GID khác ở host, giảm tác động khi container dùng UID 0. Tuy nhiên:

- Feature support/maturity thay đổi theo Kubernetes/runtime/node version.
- CSI volumes, filesystem ownership, host mounts, SELinux và container behavior có thể có constraints.
- Nó **không phải** thay thế hypervisor/user-space kernel sandbox đối với code đối kháng.
- Không nên giả định field luôn được chấp nhận hoặc được enforce trong mọi managed cluster.

Nếu cân nhắc user namespaces, kiểm version matrix và thử workload/storage compatibility trong cluster thử nghiệm, **không tự bật feature gate trên control plane production**.

### 10.5. Không bỏ sót mutation/injection

Một mutating admission webhook có thể chèn proxy, init container hoặc mount. Cấu hình cuối cùng sau admission có thể khác manifest trong Git. Kiểm:

~~~bash
kubectl -n workload-security-lab get pod hardened-demo -o yaml
kubectl -n workload-security-lab describe pod hardened-demo
~~~

PodSpec cuối cùng giúp thấy các container/volumes được thêm vào; telemetry runtime/node và policy status vẫn cần thiết để kiểm enforcement. Nếu sidecar được injection theo namespace labels, người thiết kế sandbox phải biết sidecar đó có quyền gì và có tin code người dùng trong cùng Pod không.

## 11. Admission + RBAC + supply-chain: nhiều lớp guardrails, mỗi lớp một nhiệm vụ

Một cluster có PSS Restricted mà vẫn cho tenant tạo image tùy ý, thêm ServiceAccount mạnh, chọn nodes tùy ý hoặc kết nối Internet có thể chưa đạt mục tiêu chạy code đối kháng. Cần thiết kế **policy stack** theo từng lớp rủi ro.

| Vấn đề cần chặn | Cơ chế phù hợp | Giới hạn cần hiểu |
| --- | --- | --- |
| Privileged, host namespaces, hostPath, capabilities | PSS Restricted qua PSA hoặc admission policy tương ứng | Không thay sandbox runtime hoặc RBAC |
| Pod không chọn RuntimeClass đúng | Validating admission policy/webhook/tenant workflow | RuntimeClass chỉ hoạt động khi handler/nodes thực tế hỗ trợ |
| Tenant chọn ServiceAccount có đặc quyền | Admission validation + namespace trust separation | RBAC cơ bản không kiểm “permission to use this SA” |
| Image từ nguồn không được phép | Image admission + provenance/signature checks | Registry allowlist không chứng minh image không chứa mã độc |
| Runtime socket/host mounts | PSA/PodSpec validation, runtime/node controls | Cần bảo vệ cả DaemonSets/sidecars |
| Kubernetes API permission | ServiceAccount token policy + RBAC | RBAC không thay NetworkPolicy/cloud IAM |
| Egress/lateral movement | NetworkPolicy được CNI enforce, proxy/firewall/network segmentation | DNS/metadata/hostNetwork/NAT khác theo môi trường |
| CPU/memory/ephemeral storage | Limits, ResourceQuota, LimitRange, scheduler | Không ngăn mọi kernel, network hoặc dependency DoS |
| Số job/chi phí/duration | Platform rate limits, quotas, `activeDeadlineSeconds`, TTL cleanup | TTL không phải cơ chế hard termination tuyệt đối của toàn bộ hạ tầng |
| CVE node/runtime/image | Patch/rollout, vulnerability scanning, signed artifacts | Scan không ngăn zero-day; runtime isolation vẫn cần |
| Dữ liệu tenant | Dedicated volumes/identity, encryption, retention/backup policy | Một mounted Secret readable vẫn đọc được từ process |

### 11.1. Admission có thể enforce các ràng buộc ngoài PSA

Nếu platform cần quy tắc “untrusted namespace chỉ được dùng RuntimeClass `sandboxed` và ServiceAccount `sandbox-runner`”, Pod Security Admission Restricted **không tự bảo đảm** yêu cầu cụ thể ấy. Platform có thể dùng **ValidatingAdmissionPolicy (CEL)** hoặc validating admission webhook/policy engine phù hợp để kiểm:

~~~text
Mục tiêu admission (pseudocode, KHÔNG phải YAML để apply):
IF namespace thuộc trust-tier=untrusted:
  REQUIRE spec.runtimeClassName == "sandboxed"
  REQUIRE spec.serviceAccountName == "sandbox-runner"
  REQUIRE spec.automountServiceAccountToken == false
  REQUIRE spec.hostNetwork/hostPID/hostIPC == false
  DENY hostPath and dangerous volume/device mounts
  REQUIRE all containers/initContainers/ephemeralContainers policy-compliant
  DENY unauthorized image sources, privileged and capabilities
  REQUIRE resource requests/limits and job deadline
~~~

Điều kiện thực có thể phải áp ở các objects tạo Pod templates (Deployment, Job, CronJob), xử lý mutation order, object updates và đặc quyền của controllers. **Không sao chép pseudocode thành policy production**; CEL/webhook API có schema, match conditions, failure policy và version riêng cần kiểm thử.

### 11.2. Fail-closed hay fail-open?

Nếu validating webhook dùng để giữ tenant không chạy container privileged mà webhook bị timeout, `failurePolicy: Ignore` có thể khiến request được tiếp tục mà **không kiểm policy**. Với enforcement security-critical, platform thường muốn fail closed nếu hạ tầng đủ HA, có breaker/runbook và được thử nghiệm.

Đánh đổi:

- Fail closed giảm khả năng bypass khi policy backend lỗi, nhưng có thể chặn toàn bộ Pod creation.
- Fail open duy trì availability, nhưng ranh giới security có thể mất trong lúc webhook down.
- PSA nội bộ và các admission modes khác có semantics khác với external webhooks; đánh giá riêng từng tầng.

Không đặt một policy engine không HA trên đường tạo mọi Pod production rồi quên monitoring; admission availability là một phần của control-plane reliability.

### 11.3. RBAC cho tenant càng hẹp càng tốt

Tenant nên **không** có quyền:

- Update Namespaces hoặc những labels điều khiển PSA/trust tier.
- Create/patch arbitrary ClusterRoles/ClusterRoleBindings.
- `bind`, `escalate`, `impersonate` hoặc create `serviceaccounts/token` cho ServiceAccount mạnh.
- Patch DaemonSets hoặc privileged operators của platform.
- Thay RuntimeClass/ValidatingAdmissionPolicy/mutating webhooks.
- Điều khiển nodes, kubelets hoặc security-related node labels.

Nếu tenant có quyền tạo Pod, admission phải giữ PodSpec trong template do platform kiểm soát hoặc kiểm đầy đủ các fields nhạy cảm; **RBAC không có bộ lọc field-level tích hợp** để chỉ cho phép sửa image mà không sửa ServiceAccount/hostPath.

### 11.4. Image provenance và build pipeline

Đối với image/workloads:

1. Pin **immutable digest** khi phù hợp thay vì tin tag mutable như `latest`.
2. Xác minh nguồn image/registry, chữ ký hoặc attestation của artifact theo supply-chain policy.
3. Quét CVEs và rà dependency/script; cập nhật theo chu kỳ được kiểm soát.
4. Build từ source không tin cậy bằng runner **không có production tokens**.
5. Không đưa cloud credentials, registry write keys, Kubernetes kubeconfig hoặc signing keys vào môi trường build untrusted.
6. Cách ly shared cache/artifact store giữa các trust tiers nếu có khả năng poisoning/credential leak.
7. Dùng registry permissions tối thiểu và bảo đảm image được đưa vào runtime là artifact đã qua policy.

**Khi chạy code người dùng tùy ý, image scan/signed image không đủ**: image “sạch” có thể chứa interpreter hợp lệ và thực thi một script đối kháng được tải qua request. Phải giới hạn **runtime capability của đoạn code thực**, không chỉ kiểm image ở build time.

### 11.5. Không xem `imagePullPolicy: Always` là chữ ký

`Always` giúp runtime kiểm tra/cập nhật image theo registry resolution mỗi lần start theo semantics của runtime và cache, nhưng không tự xác minh chữ ký/provenance và không ngăn tag bị đổi sang một artifact không đáng tin. Chiến lược image integrity cần digest pinning và admission verification riêng theo tổ chức.

## 12. Các dạng từ chối dịch vụ (DoS) ngoài CPU/RAM limits

Một attacker có thể khai thác **khối lượng công việc** hoặc **tài nguyên chia sẻ** thay vì leo thang đặc quyền. Resource limits là nền tảng nhưng cần thiết kế quota nhiều lớp.

### 12.1. Những nguồn resource pressure

| Bề mặt | Ví dụ rủi ro | Biện pháp |
| --- | --- | --- |
| CPU | Busy loop, quá nhiều instances | CPU limits, namespace quotas, concurrency/rate limits |
| RAM | Heap growth, memory bomb | Memory limits, OOM monitoring, max input size |
| Ephemeral storage | Ghi logs/tmp quá lớn, fill node disk | Ephemeral-storage requests/limits/quota, log rotation |
| PIDs/processes | Fork/process storm | PID limits theo node/runtime và job runtime policy |
| Network | Flooding connections, egress bandwidth | Network egress limits/gateway quotas; NetworkPolicy không tự rate-limit |
| DNS | QPS quá cao vào CoreDNS | DNS quotas/rate controls, monitoring, resolver caching |
| Filesystem inodes | Tạo rất nhiều file nhỏ | Storage sizing/limits và thời gian chạy |
| API server | Tạo/quét resources quá nhanh | RBAC, admission, API Priority and Fairness, tenant rate limits |
| Storage | IOPS/latency tranh chấp trên shared backend | Storage QoS/pools, topology, quotas, noisy-neighbor isolation |
| Cloud | Tạo quá nhiều Pods/nodes/disks | Namespace quotas, cluster node pool maxima, cloud budget alerts |

Không có field `limits.networkBandwidth` tiêu chuẩn, phổ quát trong Kubernetes Pod resource requests/limits. Network bandwidth control phụ thuộc CNI, shaping/egress gateways hoặc hạ tầng cloud.

### 12.2. ResourceQuota và LimitRange theo namespace

Ví dụ **chỉ áp dụng nếu namespace `workload-security-lab` là lab của bạn**:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: sandbox-budget
  namespace: workload-security-lab
spec:
  hard:
    pods: "5"
    requests.cpu: "500m"
    requests.memory: 256Mi
    limits.cpu: "1"
    limits.memory: 512Mi
    requests.ephemeral-storage: 200Mi
---
apiVersion: v1
kind: LimitRange
metadata:
  name: sandbox-container-bounds
  namespace: workload-security-lab
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: 10m
        memory: 16Mi
      default:
        cpu: 100m
        memory: 64Mi
      max:
        cpu: 500m
        memory: 256Mi
~~~

Quota/LimitRange không tự tạo CPU/memory limits “an toàn tuyệt đối”; tính **tổng số tasks đồng thời, session duration và ảnh hưởng CPU throttling/evictions**. Với production multi-tenant, cần policy ở tầng tenant/platform và cloud quota/budget ngoài namespace.

### 12.3. Thời gian chạy hữu hạn với Job

Khi chạy các tác vụ batch có giới hạn thời gian, platform có thể sử dụng `Job.spec.activeDeadlineSeconds` và `backoffLimit`, cùng `ttlSecondsAfterFinished` để cleanup Job/Pods đã kết thúc:

~~~yaml
# MẪU NHIỆM VỤ VÔ HẠI; không chạy code người dùng trong ví dụ.
apiVersion: batch/v1
kind: Job
metadata:
  name: harmless-bounded-task
  namespace: workload-security-lab
spec:
  activeDeadlineSeconds: 120
  backoffLimit: 0
  ttlSecondsAfterFinished: 300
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
        - name: task
          image: docker.io/library/busybox:1.36
          command: ["sh", "-c", "echo harmless-run; sleep 5"]
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
~~~

Các giới hạn **không thay một hệ thống giám sát/tạm dừng execution ở tầng platform**. Job deadline sẽ yêu cầu termination theo controller semantics nhưng có thể có độ trễ khi node unreachable. TTL controller xóa Job sau completion/failure và có thể ảnh hưởng log availability; cần external log/audit retention nếu data quan trọng.

### 12.4. Đừng biến quota thành sự cố cho tenant khác

Các Pods cùng namespace hoặc nodes vẫn tranh chấp hệ thống. Với workloads không tin cậy, cân nhắc **priority classes, preemption policies, node pool dedicated**, quota tương đối nhỏ và tránh quyền tạo `PriorityClass`/sử dụng class cực cao. Nếu code untrusted được phép đặt priority cao tùy ý, nó có thể tác động việc scheduling/eviction của service cần ưu tiên.

## 13. Bảo vệ dữ liệu, artifacts, logs và lifecycle của sandbox

### 13.1. Không đưa secrets vào môi trường untrusted

Một đoạn code không tin cậy có thể đọc:

- Environment variables và command-line arguments của process của nó.
- Các files được mount trong container, bao gồm Secret volumes nếu được cấp quyền filesystem.
- Inputs/source code/artifacts mà platform cung cấp cho execution.
- Network endpoints mà Pod được phép truy cập và các credentials có thể lấy từ những endpoints đó.

**Không dùng Secret volume hoặc environment variables chứa production credentials trong Pod chạy user code**. Nếu cần một API key truy cập đối tượng test, sử dụng credential cực ngắn hạn, scoped vào dữ liệu lab, có rate limits và audit; cân nhắc qua trusted broker không gửi key gốc vào sandbox.

### 13.2. Artifact pipeline là đường ra dữ liệu

Một hệ thống chạy code cần thu kết quả stdout/stderr, files và metrics. Đó là **egress channel có chủ đích**. Ngay cả khi tắt Internet egress, code có thể đưa data nhạy cảm vào logs/artifacts, để collector hoặc người dùng lấy sau.

Thiết kế nên:

1. Giới hạn input được phép đưa vào sandbox, tránh cấp secrets ngay từ đầu.
2. Limit stdout/stderr bytes và thời gian để tránh logging DoS.
3. Validate/scan artifacts khi phục vụ khách hàng hoặc đẩy vào downstream processes.
4. Tách quyền **ghi artifacts** từ sandbox và quyền **đọc artifacts** theo tenant.
5. Dùng object store paths/identities riêng, giới hạn upload size và TTL.
6. Không mount signing keys/production registry push credentials để sandbox tự publish artifacts tùy ý.

### 13.3. Filesystem cleanup và volume reuse

Với disposable execution:

~~~text
Task finishes / times out
  → ngừng process, revoke task lease
  → thu logs/artifacts theo retention policy
  → xóa Pod/Job theo owner
  → xem PVC/PV/emptyDir và data retention
  → thu hồi workload identity/egress policy liên quan
  → node/VM được wipe/reprovision nếu threat model yêu cầu
~~~

`emptyDir` dữ liệu gắn vòng đời Pod, còn PVC/PV có thể tồn tại qua Pod deletion. Reclaim policy `Retain` có thể để lại disk chứa dữ liệu tenant trước; `Delete` có thể xóa backend volume khi claim bị xóa. **Không tái cấp volume cho tenant khác trước khi có quy trình xóa dữ liệu được kiểm chứng**.

Khi dùng sandbox runtimes/VMs, xem liệu memory/disk state được tái sử dụng giữa executions hay không. Mục tiêu “ephemeral” cần được kiểm nghiệm bằng lifecycle thật, không chỉ đặt tên Job là ephemeral.

### 13.4. Log pipeline và credential leaks

Secret không nên xuất hiện trong logs, nhưng code không tin cậy có thể **cố ý** ghi nội dung được đọc vào stdout. Vì vậy người đọc logs, log shipping agent, SIEM và artifact retention cũng thuộc trust boundary. Không lưu raw bearer token vào events/audit/body; phải redact/detect secrets trước khi phân phối.

### 13.5. Tách nhiệm vụ control plane và executor

Không chạy platform scheduler/controller, API credential broker và code người dùng trong **cùng Pod hoặc cùng container** để “dễ truyền file”. Giữ control plane có quyền tạo/xóa sandbox ở khu vực trusted và chỉ gửi **job description/inputs đã được kiểm soát** tới sandbox worker:

~~~mermaid
flowchart LR
    USER["Người dùng / external PR"] --> GATE["API: auth, quota, validation"]
    GATE --> QUEUE["Task queue"]
    CTRL["Trusted controller: narrow cluster permissions"] --> QUEUE
    QUEUE --> EXEC["Sandbox executor: isolated Pod/VM, no prod credentials"]
    EXEC --> RESULT["Artifact broker: limited upload / retention"]
    RESULT --> USER
    CTRL -.->|"Create/delete bounded Jobs; cleanup"| EXEC
~~~

**Controller có quyền Kubernetes API không truyền token của mình cho executor.** Sandbox nhận job/task identity hẹp nếu cần. Artifact broker phải kiểm tenant ownership; một object storage bucket công cộng hoặc shared writable volume có thể phá ranh giới dù compute isolation đúng.

## 14. Lab an toàn: kiểm tra PSA Restricted và SecurityContext

**Mục tiêu:** quan sát chính sách Pod Security Admission và cấu hình Pod hardening trong namespace riêng **`workload-security-lab`**, không chạy bất kỳ đoạn code đối kháng nào, không yêu cầu privileged container, không mount hostPath/socket và không thu thập tokens.

Lab tạo một Pod BusyBox chạy lệnh `sleep` vô hại, sử dụng resource limits, ServiceAccount không có RoleBinding do lab cấp và tắt auto-mount token. Một manifest khác **cố ý không phù hợp Restricted** chỉ dùng với `--dry-run=server` để quan sát admission denial; không tạo Pod nguy hiểm.

### 14.1. Phạm vi an toàn và quyền cần có

Trước khi chạy:

1. Được phép dùng **cluster thử nghiệm**, không phải node chứa production secrets hoặc code khách hàng.
2. Có quyền tạo một namespace riêng, ServiceAccount và Pod; không dùng credential chung.
3. Cluster có Pod Security Admission hoặc chính sách tương đương phù hợp; nếu không, quan sát kết quả và dừng nhánh negative test thay vì sửa control plane.
4. Image BusyBox được mirror/duyệt nếu registry công cộng không được phép.
5. Không tồn tại namespace tên `workload-security-lab` của người khác. Nếu đã tồn tại và không do bạn sở hữu, dùng namespace khác và sửa **toàn bộ** references.
6. Không có dữ liệu người khác cần giữ ở namespace lab.

Preflight:

~~~bash
kubectl config current-context
kubectl auth whoami
kubectl auth can-i create namespaces
kubectl get namespace workload-security-lab
kubectl get nodes -o wide
~~~

Lệnh `get namespace` có thể trả NotFound — điều này bình thường khi namespace mới chưa tồn tại. Nếu bị RBAC Forbidden, hỏi owner thay vì nâng quyền. Không chạy lệnh tiếp nếu context không phải cluster thử nghiệm được phép.

### 14.2. Tạo namespace và enforce Restricted

~~~bash
# CHỈ khi namespace chưa tồn tại và bạn có quyền tạo trong cluster test.
kubectl create namespace workload-security-lab

# Chỉ gắn nhãn vào namespace lab do bạn tạo, KHÔNG vào namespace dùng chung.
kubectl label namespace workload-security-lab \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/audit=restricted \
  pod-security.kubernetes.io/warn=restricted

kubectl get namespace workload-security-lab --show-labels
~~~

`enforce` sẽ từ chối Pod không phù hợp profile trong scope không được exempt; `warn` cho warning; `audit` giúp audit theo cấu hình. Lệnh label không chứng minh mọi request đều phải qua PSA nếu cluster có exemptions, policy thay thế hoặc admission settings đặc biệt.

**Không áp Restricted vào namespace hiện có của team khác chỉ để demo**. Với cluster đa-OS hoặc upgrade, hãy xác minh và pin version policy phù hợp với version thực tế trước khi đưa vào production.

### 14.3. Tạo ServiceAccount lab riêng và không cấp RoleBinding

~~~bash
kubectl -n workload-security-lab create serviceaccount sandbox-runner
kubectl -n workload-security-lab get serviceaccount sandbox-runner -o yaml
~~~

Lab **không tạo Role/ClusterRole/RoleBinding/ClusterRoleBinding** cho `sandbox-runner`. Trong cluster thực, các nhóm mặc định hoặc ClusterRoleBindings khác có thể đã cấp quyền, nên không tuyên bố “ServiceAccount chắc chắn không có quyền gì” chỉ vì lab không cấp quyền mới.

Pod mẫu ở mục 10.1 dùng:

~~~yaml
spec:
  serviceAccountName: sandbox-runner
  automountServiceAccountToken: false
~~~

Đây là hai quyết định khác nhau: **identity là ServiceAccount riêng**, nhưng Pod **không tự nhận bearer token Kubernetes API** khi nó không cần gọi API.

### 14.4. Lưu và thử mẫu Pod đã harden bằng server-side dry-run

Lưu **toàn bộ YAML Pod ở mục 10.1** thành `hardened-demo.yaml`. Trước khi tạo Pod, dùng:

~~~bash
kubectl apply --dry-run=server -f hardened-demo.yaml
~~~

Server-side dry-run yêu cầu API server xử lý validation/admission ở mức tương ứng nhưng không lưu Pod. Một số admission webhooks phải hỗ trợ dry-run hoặc có failure behavior riêng; nếu bị từ chối, đọc nguyên nhân và kiểm cluster policy thay vì tắt PSA.

Nếu dry-run pass và cluster test cho phép tạo:

~~~bash
kubectl apply -f hardened-demo.yaml
kubectl -n workload-security-lab wait \
  --for=condition=Ready pod/hardened-demo --timeout=180s
kubectl -n workload-security-lab get pod hardened-demo -o wide
kubectl -n workload-security-lab describe pod hardened-demo
~~~

Pod đang chạy lệnh `sleep 3600` để còn thời gian quan sát. Nó không dùng network services, API token hoặc host mounts. Nếu Pod bị Pending/không Ready do registry, node resource hoặc policy khác, hãy xem Events và các giới hạn của cluster thử nghiệm.

### 14.5. Kiểm securityContext mà không cần vào shell node

~~~bash
kubectl -n workload-security-lab get pod hardened-demo \
  -o jsonpath='{.spec.serviceAccountName}{"\n"}'

kubectl -n workload-security-lab get pod hardened-demo \
  -o jsonpath='{.spec.automountServiceAccountToken}{"\n"}'

kubectl -n workload-security-lab get pod hardened-demo \
  -o jsonpath='{.spec.securityContext}{"\n"}'

kubectl -n workload-security-lab get pod hardened-demo \
  -o jsonpath='{.spec.containers[0].securityContext}{"\n"}'

kubectl -n workload-security-lab get pod hardened-demo \
  -o jsonpath='{.spec.containers[0].resources}{"\n"}'
~~~

Quan sát `sandbox-runner`, `false`, `runAsNonRoot`, `seccompProfile.type=RuntimeDefault`, `allowPrivilegeEscalation=false`, `readOnlyRootFilesystem=true`, `capabilities.drop=ALL` và requests/limits.

**Lưu ý:** đọc PodSpec chỉ xác nhận **cấu hình Kubernetes cuối cùng**, không là chứng minh tuyệt đối kernel/LSM/runtime đã enforce tất cả. Kiểm enforcement nghiêm ngặt cần runtime/node evidence và kiểm định sandbox theo platform owner.

### 14.6. Negative test: manifest không phù hợp Restricted, chỉ dry-run

Lưu `psa-rejection-only.yaml`:

~~~yaml
# CHỈ DÙNG VỚI kubectl apply --dry-run=server.
# KHÔNG tạo Pod thật với manifest này.
apiVersion: v1
kind: Pod
metadata:
  name: psa-rejection-only
  namespace: workload-security-lab
spec:
  restartPolicy: Never
  containers:
    - name: app
      image: docker.io/library/busybox:1.36
      command: ["sh", "-c", "sleep 5"]
      securityContext:
        runAsNonRoot: false
        allowPrivilegeEscalation: true
~~~

Manifest này cố ý thiếu một số yêu cầu Restricted và explicit cho phép root/privilege escalation, **không phù hợp để thực thi**. Chỉ chạy:

~~~bash
kubectl apply --dry-run=server -f psa-rejection-only.yaml
~~~

Trên cluster/namespace đang **enforce Restricted** và không có exemptions, kết quả dự kiến là admission **từ chối** với thông tin về fields không tuân thủ. **Không chạy `kubectl apply -f psa-rejection-only.yaml` mà bỏ `--dry-run=server`**. Nếu dry-run lại PASS, điều đó có thể chỉ ra PSA chưa enforce như mong đợi, policy exceptions, API/version khác hoặc request không đi qua cơ chế bạn nghĩ; cần xác minh với platform owner, không biến dry-run thành Pod thật.

Server-side dry-run cũng **không thể chứng minh container có thể bị escape hoặc không**. Nó chỉ là phép thử admission validation trên cấu hình API.

### 14.7. Quan sát logs và cleanup

~~~bash
kubectl -n workload-security-lab logs pod/hardened-demo
kubectl -n workload-security-lab get pods,serviceaccounts
~~~

Logs chỉ nên có hai dòng mô tả workload vô hại. Lab không tạo PVC hay image registry credentials. Dọn tài nguyên sau khi xác nhận namespace do mình sở hữu:

~~~bash
kubectl delete namespace workload-security-lab
~~~

**Không xóa namespace dùng chung**, không dùng lệnh xóa cluster-scoped security policies, RuntimeClasses hoặc DaemonSets. Xóa namespace không thu hồi toàn bộ credentials ở ngoài cluster nếu một thực thể đã lưu chúng trước đó — cần incident response/rotation khi có rò rỉ.

### 14.8. Khi lab không chạy, đừng “nới security để cho chạy”

| Triệu chứng | Nguyên nhân phổ biến | Cách xử lý an toàn |
| --- | --- | --- |
| Không tạo namespace được | RBAC không cho phép | Yêu cầu namespace lab do platform chuẩn bị |
| Không gắn được PSA labels | Quyền Namespace/admission policy hạn chế | Không bypass; làm lab trong scope được cấp |
| `PSA restricted` từ chối Pod hardening mẫu | Sidecar injection, field thiếu, OS profile, version policy | Đọc warning, PodSpec, policy và điều chỉnh đúng yêu cầu |
| `ImagePullBackOff` | Registry access, image policy, tag/digest | Dùng mirror/image được phê duyệt |
| `runAsNonRoot` gây lỗi khi start | Image entrypoint/user ownership sai | Sửa image/file permissions, không chạy root |
| `Read-only file system` | App cố ghi rootfs | Cho writable ephemeral mount hẹp và quota |
| `Operation not permitted` | Capabilities/seccomp/LSM chặn syscall | Hiểu syscall/app requirement và dùng giải pháp an toàn, không thêm privileged |
| RuntimeClass không tồn tại | Handler chưa cài trên cluster | Không tự tạo placeholder RuntimeClass để “chạy” |
| Negative test PASS bất ngờ | PSA enforcement/exemption/config chưa như dự kiến | Dừng ở dry-run, rà policy với owner |
| Pod Running nhưng bị NetworkPolicy chặn API | Egress policy không cho flow | Điều chỉnh rule chỉ khi thực sự cần API, không bỏ default deny tùy tiện |

## 15. Troubleshooting ranh giới cách ly khi workload bị từ chối hoặc gặp sự cố

Với security controls, một **Pod bị chặn** có thể là policy đang hoạt động đúng. Không coi mọi `Forbidden` hoặc `Operation not permitted` là lỗi cần giải quyết bằng privileged container.

### 15.1. Quy trình quan sát read-only

~~~bash
kubectl config current-context
kubectl -n <NAMESPACE> get pods -o wide
kubectl -n <NAMESPACE> describe pod <POD_NAME>
kubectl -n <NAMESPACE> get pod <POD_NAME> -o yaml
kubectl -n <NAMESPACE> get events --sort-by=.lastTimestamp
kubectl get namespace <NAMESPACE> --show-labels
kubectl auth can-i create pods -n <NAMESPACE>
~~~

Nếu Pod chưa tồn tại vì admission deny, `describe pod` không thể đọc Pod; xem thông báo từ yêu cầu create/apply, audit logs được phép hoặc policy logs của platform. Không cần in ServiceAccount token hoặc host credentials để bắt đầu điều tra.

### 15.2. Bảng triệu chứng và boundary

| Triệu chứng | Boundary liên quan | Kiểm tra và hướng xử lý |
| --- | --- | --- |
| `violates PodSecurity restricted` | Admission/PSS | Namespace labels, PodSpec, init/sidecar/ephemeral fields |
| `privileged containers are not allowed` | Pod security | Loại bỏ privileged, dùng feature/service được quản trị |
| `hostPath volumes are forbidden` | Host filesystem | Thay bằng volume hợp lệ; không mount host runtime socket |
| `runAsNonRoot` startup error | UID/image/process | Image user, UID/GID, permissions; không nới thành root |
| `read-only file system` | Filesystem writable scope | Cho `emptyDir` tại path cụ thể nếu cần, size/quota |
| `Permission denied` trên PVC/Secret | File permissions/CSI/SELinux | Kiểm UID/GID, fsGroup, mount flags, driver semantics |
| `Operation not permitted` khi syscall | Seccomp/capabilities/LSM | Kiểm profile, syscall requirement, OS/runtime logs theo quyền |
| `FailedCreatePodSandBox` | Runtime/CNI/RuntimeClass | Handler, node readiness, CNI configuration/conditions |
| RuntimeClass sandbox Pod Pending | Scheduling/node handler | RuntimeClass, handler availability, nodeSelector/taints/overhead |
| Pod có ServiceAccount token ngoài ý định | Identity projection | automount policy, explicit projected volume, mutating webhook |
| `401 Unauthorized` khi app gọi Kubernetes API | Authentication/token | Audience/expiry/issuer, refresh, SA binding |
| `403 Forbidden` khi gọi API | Authorization/RBAC | Quyền trên identity thực, RoleBindings, verb/resource/namespace |
| Pod có quyền get Secrets ngoài ý định | RBAC/indirect privileges | Grants khác, SA identity, workload creation rights |
| Workload dùng hostNetwork và egress policy không đúng | Node networking/CNI | CNI host traffic semantics, node/metadata paths |
| `OOMKilled`/`Evicted` | Resource isolation/availability | Limits, node pressure, ephemeral storage, quota |
| Node disk/CPU đầy dù Pod có limit | Shared resource/DoS | Logs/inodes/I/O/PID/ephemeral capacity, per-tenant rate limits |
| Có kết nối cross-namespace dù dùng NetworkPolicy | CNI/allow policies | Selector, direction, additive policies, hostNetwork/NAT/DNS |
| Pod trỏ RuntimeClass sandboxed nhưng không có isolation kỳ vọng | Runtime config | Kiểm CRI handler thực và monitoring, không chỉ PodSpec |
| Secrets xuất hiện trong artifact/logs | Data egress pipeline | Thu hồi credential, hạn chế input, review collectors/retention |
| Tenant tự đổi node placement | Scheduling/admission | Enforce required runtime/node pool, hạn chế namespace/node label permissions |

### 15.3. Không chạy “test escape” trên production

Để kiểm tra chính sách, dùng **conformance/admission tests, harmless syscalls, inspection và lab tách biệt**. Không chạy kernel exploits, container escape proof-of-concepts, DoS/fork bombs hoặc script thăm dò node credentials trên production/shared cluster. Nếu yêu cầu kiểm thử xâm nhập thực sự, cần phê duyệt, phạm vi, thời gian, snapshot/rollback, logging và người giám sát theo quy trình của tổ chức.

### 15.4. Khi nghi ngờ container bị chiếm quyền

Không tự xóa sạch Pod và logs trước khi thu thập bằng chứng. Quy trình khái quát:

1. Xác định namespace/Pod UID/node/tenant, thời điểm, image digest và runtime class.
2. Phân loại rủi ro bị lộ token/Secrets, network egress và host mounts.
3. Cô lập network/task scheduling hoặc node theo runbook; tránh biện pháp làm mất khả năng điều tra.
4. Thu audit Kubernetes, node/runtime telemetry, egress flow logs và artifacts theo quyền.
5. Rotate/revoke credentials có khả năng lộ và đánh giá cloud IAM cùng Kubernetes RBAC.
6. Kiểm tra workloads khác cùng node/cluster theo blast radius và trust tier.
7. Cập nhật runtime/kernel/image/admission/egress policy và kiểm soát tái diễn.
8. Chỉ khôi phục service từ image/VM/node state đáng tin đã được kiểm định, không coi restart container là “dọn sạch” chắc chắn.

Nếu có bằng chứng host compromise, ưu tiên xử lý **node như một trust boundary đã bị mất** theo playbook của security/platform team; chỉ `kubectl delete pod` không đủ để xác nhận host sạch.

## 16. Case study 1 — CI chạy pull request từ fork bên ngoài

**Bối cảnh:** nền tảng CI trên Kubernetes cho phép người ngoài gửi pull request. Pipeline cần chạy unit tests bằng code do PR tác giả kiểm soát, nhưng project còn có registry push token, cloud credentials và kubeconfig deploy production.

### 16.1. Sai lầm thiết kế

~~~text
Trusted CI runner:
  - has production kubeconfig
  - has container runtime socket of the node
  - mounts shared build cache with private repos
  - executes scripts from unreviewed external PR
~~~

Một script trong PR không cần escape container nếu credential đã được đưa vào environment hoặc shared filesystem của nó. Thậm chí container chạy non-root và có CPU limit vẫn có thể **sử dụng hợp lệ** các credentials mà process đọc được.

### 16.2. Thiết kế theo boundary

- **Credential:** không cung cấp deploy keys, registry write token hoặc cloud production credential cho PR runner.
- **Runner:** mỗi job hoặc trust tier có ephemeral sandbox/VM/node pool phù hợp; không mount container runtime socket.
- **Network:** hạn chế egress tới nội bộ; dùng dependency proxy hoặc allowlist kiểm soát khi cần packages.
- **Cache/artifacts:** không dùng shared writable cache có thể ảnh hưởng trusted main-branch build; kiểm integrity.
- **Identity:** sandbox SA không có RBAC grants cần thiết, token auto-mount false.
- **Lifetime:** Job deadline, rate limits, quotas, cleanup và log size limits.
- **Promotion:** chỉ pipeline trusted sau review mới được quyền ký/push/deploy artifacts, dựa trên provenance.

**Bài học:** đừng đưa code không tin cậy vào môi trường đã có secrets rồi hy vọng `securityContext` sẽ ngăn nó đọc các files/env mà chính app được phép dùng.

## 17. Case study 2 — Third-party sidecar cùng Pod với ứng dụng có Secret

**Bối cảnh:** một API xử lý thanh toán cần mount Secret chứa credentials truy cập backend. Team thêm sidecar do vendor cung cấp để debug request, và cho hai container cùng mount một `emptyDir` có transaction artifacts.

**Rủi ro:** sidecar cùng Pod có thể gọi `localhost` tới app và truy cập shared volume. Nếu sidecar bị chiếm, container boundaries trong cùng Pod không phải isolation đủ mạnh giữa hai tenants. Nếu app vô tình ghi secrets vào shared logs/files, sidecar có thể lấy mà không cần `get secrets` qua Kubernetes API.

### Phương án

1. Kiểm image provenance và quyền sidecar trước khi injection.
2. Không share Secret volume hoặc writable artifacts nếu vendor không thật sự cần.
3. Tách telemetry qua API/agent có authn/authz và nội dung được lọc/redact.
4. Khi trust boundary không phù hợp, dùng Pod/process service riêng, có NetworkPolicy và workload identity hẹp.
5. Với mã đối kháng, không cho chạy một container cạnh process giữ thông tin production nhạy cảm **ngay cả khi cả hai có UID khác nhau**.

**Bài học:** mô hình sidecar phù hợp cho **các thành phần tin nhau và phối hợp**, không cho hai bên có yêu cầu cô lập bảo mật mạnh.

## 18. Case study 3 — Node pool có taint nhưng tenant vẫn đặt được Pod sai nơi

**Bối cảnh:** operator tạo node pool dành cho sandbox, thêm taint `workload-isolation=sandbox:NoSchedule` và label `workload-isolation=sandbox`. Platform tin rằng mọi user code chỉ chạy ở đây. Tuy nhiên tenant có quyền tạo Pod với spec tùy ý, và admission không bắt buộc nodeSelector/runtimeClassName.

**Rủi ro:** tenant có thể gửi Pod không có nodeSelector hoặc thêm toleration khác để tìm placement không như ý định, tùy cấu hình node pools. Taint là **scheduling mechanism**, không phải authorization rule buộc tenant phải chọn node sandbox.

### Phương án

- Platform tạo PodSpec từ template được kiểm, không tin Pod fields do tenant cung cấp.
- Admission bắt buộc runtimeClassName, node placement và những SecurityContext fields cần thiết.
- Chỉ cluster admin/platform owner sửa labels/taints dùng cho security.
- Dedicated nodes không chạy trusted applications có dữ liệu nhạy cảm.
- Audit Pod node assignment thực tế, không chỉ config từ Git.
- Thử negative tests khi tenant bỏ/chỉnh selector/toleration bằng **server-side dry-run** hoặc unit test admission trên cluster test, không tự chạy workload privileged.

**Bài học:** runtime/placement chính sách phải được **enforce**, không chỉ được khuyến nghị trong ví dụ YAML.

## 19. Case study 4 — “Default deny egress” nhưng dữ liệu vẫn có đường ra

**Bối cảnh:** namespace sandbox có NetworkPolicy `Egress: []` để default-deny. Admin cho rằng code không tin cậy không thể gửi dữ liệu ra bên ngoài.

Các điểm cần kiểm:

- Có NetworkPolicies **allow egress** khác cộng dồn không?
- CNI đã enforce NetworkPolicy thật chưa?
- Pod có `hostNetwork` hoặc cơ chế bypass network namespace không?
- Node-local metadata/resolver/daemon hoặc traffic SNAT/DNAT có semantics khác theo plugin không?
- Platform đã cấp dữ liệu/credentials nào cho sandbox và có **stdout/artifact upload** ra ngoài không?
- API server/Ingress/egress proxy có expose endpoints mà attacker có thể dùng như kênh gửi dữ liệu không?

**Bài học:** NetworkPolicy là một lớp phòng thủ nhưng không phải tuyên bố tuyệt đối “không có data exfiltration”. Khi egress được chặn nhưng artifact pipeline cho tải stdout lên hệ thống chia sẻ, dữ liệu vẫn có thể rời sandbox qua kênh do platform chủ động cung cấp.

## 20. Case study 5 — PSA Restricted đã bật nhưng node vẫn thiếu isolation cần thiết

**Bối cảnh:** một sản phẩm chạy code tùy ý đặt tất cả Pods trong namespace có `pod-security.kubernetes.io/enforce=restricted`. Pod có UID non-root, seccomp RuntimeDefault và drop capabilities. Cả production API Pods và untrusted Pods vẫn chạy chung Linux node.

### Đánh giá

PSA giúp **từ chối một số cấu hình Pod nguy hiểm**. Nó không tự tạo guest kernel riêng, không đánh giá mọi kernel vulnerability và không giữ production credentials khỏi shared node failure domain. Với threat model code có thể cố tình khai thác kernel, co-location giữa trusted production và untrusted là quyết định rủi ro cao.

### Phương án phù hợp hơn

- Tách untrusted sang dedicated sandbox nodes hoặc cluster.
- Bắt buộc RuntimeClass có isolation mạnh hơn nếu tương thích và được platform kiểm chứng.
- Patch kernel/runtime, giảm device passthrough, bảo vệ CSI/CNI/DaemonSet privileged agents.
- Tách cloud IAM/node roles, mạng/metadata, Secrets, volumes và control-plane identities.
- Chấp nhận rõ trade-off latency/cost/compatibility và kiểm định theo threat model.

**Bài học:** tuân thủ Restricted là **một lớp hardening**, không phải chứng nhận container sẽ giữ an toàn tuyệt đối trước mã đối kháng trên cùng host.

## 21. Ma trận đánh giá ranh giới trước khi cho chạy mã không tin cậy

Một báo cáo security review nên nêu **giả định, bằng chứng và mức rủi ro còn lại**, thay vì chỉ ghi “đã enable securityContext”.

| Boundary | Câu hỏi kiểm tra | Bằng chứng nên thu thập | Khi không đạt |
| --- | --- | --- | --- |
| **Input/identity** | Ai có thể gửi code/image/PodSpec? | Authn, tenant mapping, task API validation | Chặn upload/creation hoặc thêm broker kiểm soát |
| **Container process** | Có non-root, drop caps, no privilege escalation? | Final PodSpec, admission result, runtime config | Sửa image/Pod template, không thêm privileged |
| **Kernel** | Code đối kháng có dùng chung host kernel với trusted workloads? | RuntimeClass/CRI handler/node inventory | Sandbox runtime/VM/dedicated nodes |
| **Pod** | Có share volumes/localhost/process với trusted container? | Final PodSpec, volume mounts, sidecar injection | Tách Pods/identities và authenticated APIs |
| **Host** | Có hostPath/runtime socket/device/host namespace? | Admission policy, Pod specs, node security inventory | Chặn qua policy, tách agent đặc quyền |
| **Scheduling** | Code được bắt buộc đặt vào nodes đúng trust tier? | Node pools, labels/taints, admission tests, Pod assignment | Enforce placement, khóa quyền sửa labels |
| **Network** | Egress tới API, DB, metadata và Internet như thế nào? | CNI policy, flow logs, network architecture | Default deny + allowlist đã kiểm, proxy/IAM controls |
| **Kubernetes API** | Có token nào mount, SA có quyền gì? | Pod volumes, SA/RBAC grant audit, can-i tests | Automount false, SA riêng, RBAC hẹp |
| **Cloud IAM** | Node/task có credentials cloud gì? | IAM policy, workload federation/metadata settings | Role/account boundary, short-lived credentials |
| **Storage** | Có PVC/host volume/shared cache với tenant khác? | PV/PVC ownership, claim lifecycle, cache ACLs | Volume isolation, sanitize/wipe/reclaim |
| **Resource availability** | Có giới hạn CPU/memory/PIDs/disk/log size/concurrency? | Quota/LimitRange/node settings, job deadline | Rate limit, node pool, job cancel/cleanup |
| **Supply chain** | Image/runtime/kernel/plugin đã kiểm và patch? | Digest/attestation/scan/patch inventory | Deny release không đạt; update/rollout |
| **Audit/incident** | Nếu mất quyền container, phát hiện và cô lập được không? | Audit logs, runtime/network telemetry, runbooks | Bổ sung signals và containment procedures |
| **Lifecycle** | Dữ liệu còn ở đâu sau khi task kết thúc? | PVC/PV reclaim, artifact retention, sandbox teardown | Wipe, revoke, data isolation, cleanup |

### 21.1. Đánh giá theo mức độ tin cậy, không chọn một policy cho mọi nơi

Đặt một application backend đã code review và một public code interpreter vào cùng mô hình isolation là sai lầm phổ biến. Hai workload có thể dùng cùng Kubernetes API để quản lý Pods, nhưng **risk appetite và trust model** khác nhau.

Một đánh giá hợp lý ghi:

~~~text
Threat actor: người dùng ngoài có thể chạy Python tùy ý.
Assets: code/Secrets tenant khác, node kernel, Kubernetes API, cloud IAM.
Allowed: đọc input của chính task, viết stdout giới hạn, timeout sau N giây.
Not allowed: runtime socket, hostPath, serviceaccount tokens, cloud metadata,
             egress nội bộ, privileged, co-locate với workloads production.
Required isolation: sandbox runtime/VM, dedicated node pool/cluster theo risk.
Evidence: admission tests, RuntimeClass handler, node/namespace audit,
          network flow policy, quota/expiry/cost controls.
Residual risks: sandbox/runtime vulnerabilities, metadata/network side channels,
                implementation/configuration errors, third-party dependencies.
Owner: platform security + service owner, review theo định kỳ và mỗi upgrade.
~~~

Đây là **mẫu threat model**, không phải một yêu cầu bắt buộc cho mọi workload. Khi assets có mức nhạy cảm hoặc adversary capability cao hơn, chuyển sang boundary mạnh hơn; đừng ghi “residual risk = 0”.

## 22. Runbook triển khai hệ thống chạy code không tin cậy

### Bước 1 — Chốt rõ ai được phép gửi code và họ kiểm soát phần nào

Tách người dùng, IdP/groups, trust tiers và các mặt đầu vào: source snippets, uploaded files, arbitrary image, command/env, PodSpec, namespace hoặc plugin. **Không để người dùng tùy ý gửi PodSpec** rồi chỉ dựa vào “default securityContext” của template nếu họ có thể ghi đè nó.

### Bước 2 — Định nghĩa assets, hậu quả và boundary chấp nhận được

Liệt kê code/dữ liệu khách hàng, production secrets, cloud credentials, node/kernel, Kubernetes API, registry keys, artifact store, logs, analytics và build caches. Nêu rõ mức độc hại giả định và tác động nào phải được ngăn: exfiltration, cross-tenant reads, kernel escape, denial-of-service, persistence hay crypto-mining.

### Bước 3 — Chọn runtime/nodes/clusters phù hợp

Đối với code đã review, container hardened với PSA Restricted có thể phù hợp khi rủi ro được chấp nhận. Với public arbitrary execution, đánh giá sandbox runtime/VM và **dedicated sandbox node pool** hoặc **cluster/account riêng** theo risk. Không co-locate untrusted và production sensitive workload trên cùng node nếu threat model không cho phép.

### Bước 4 — Tách control plane và executor

Giữ API/queue/controller có quyền quản lý Jobs trong một trust domain. Sandbox nhận input đúng phạm vi task, không nhận kubeconfig/operator token, signing key hoặc shared admin credentials. Controller lifecycle được audit, quota và rate limit; executor có thể chết/replace mà không ảnh hưởng owner.

### Bước 5 — Enforce PodSpec và namespace policy

Áp PSA Restricted hoặc policy tương đương đã kiểm version. Enforce sandbox RuntimeClass, allowed ServiceAccount, không privileged/host namespaces/hostPath/sockets và resource bounds. Kiểm mutation sidecars/initContainers và các API tạo Pod templates. Với security-critical policy webhooks, xác định rõ failure behavior và availability.

### Bước 6 — Tạo identity tối thiểu

ServiceAccount riêng cho sandbox, không cấp ClusterRoleBinding hay Secrets read mặc định. Đặt `automountServiceAccountToken:false` nếu executor không cần Kubernetes API. Đối với cloud API, dùng credentials per task với IAM hẹp, ngắn hạn và không cho lấy instance metadata của node theo đường không mong muốn.

### Bước 7 — Giới hạn network và data movement

Thiết kế CNI NetworkPolicy ingress/egress; đo thực tế DNS, API server, metadata service, node-local paths và NAT semantics. Dùng authenticated egress broker/allowlist nếu phải download dependencies. Giới hạn stdout/stderr/artifacts và tenant ownership của outputs. **Không mặc định policy L3/L4 đồng nghĩa “không thể xuất dữ liệu”.**

### Bước 8 — Quản trị CPU/RAM/disk/PIDs và thời gian chạy

Đặt requests/limits, namespace quotas, LimitRanges, max concurrent tasks, max runtime/deadline, log/file limits, admission rate limits và node autoscaler budget. Với Jobs, đặt `activeDeadlineSeconds`/`backoffLimit` và cleanup. Đo node pressure, controller queues, storage IOPS và chi phí thực tế.

### Bước 9 — Kiểm supply chain và cập nhật node/runtime

Quản lý node OS/kernel patches, CRI/runtime versions, sandbox guest kernel/monitor, CNI/CSI plugins, container images và ingress/egress proxy. Pin image digests khi phù hợp, xác minh provenance/signature, scan vulnerabilities và có rollout/rollback plan. Image scan không thay runtime sandbox cho arbitrary code.

### Bước 10 — Thực hiện positive/negative policy tests

Kiểm một Pod hardened có thể chạy **vô hại**; một Pod không tuân thủ Restricted phải bị **server-side dry-run** từ chối. Kiểm fail-closed với RuntimeClass không hợp lệ, namespace PodSpec không đúng trust tier, ServiceAccount sai, vượt quota và egress policies. Đừng thực thi container escape test hoặc code đối kháng trên shared cluster.

### Bước 11 — Thu evidence, giám sát và diễn tập phản ứng sự cố

Theo dõi Pod admission denials, unexpected privileged/hostPath configurations, runtime class mismatch, node pressure, untrusted network flow anomalies, unusual SA token usage và credential leaks. Diễn tập node quarantine, credential rotation, isolate runner pool, rebuild node và artifact cleanup. Đặt alert thresholds có owner/on-call.

### Bước 12 — Nghiệm thu và rà lại khi có thay đổi

Ghi security review có **threat model, runtime/cluster topology, policy enforcement evidence, permissions matrix, test results, incident runbook và residual risks**. Rà lại khi thay Kubernetes version, CNI/CSI, runtime handler, OS kernel, node pool, feature gate, IdP/IAM hoặc bổ sung capabilities GPU/network/storage. Không dùng chứng nhận từ lần triển khai trước để suy bảo đảm cho môi trường đã thay đổi.

### 22.1. Tín hiệu cần theo dõi

| Nhóm | Tín hiệu hoặc chỉ số | Câu hỏi vận hành |
| --- | --- | --- |
| Admission | PSA violation/rejection, policy webhook availability | Pod không đúng boundary có bị chặn thật không? |
| Runtime | RuntimeClass distribution, sandbox startup failures | Pods untrusted có dùng đúng handler và node không? |
| Pod security | privileged, hostPath/hostNetwork/hostPID, added capabilities | Có drift/ngoại lệ nào không? |
| Identity | SA token automount, RBAC grants, token activity | Có credential dư hoặc role bị mở rộng? |
| Network | Egress flows, DNS/metadata attempts, policy denies | Sandbox kết nối tới đâu? |
| Host | Runtime/kernel patch age, CNI/CSI status, node anomalies | Shared host trust đã thay đổi chưa? |
| Resources | OOMKilled, Evicted, disk pressure, Pod count, API QPS | Có noisy-neighbor/DoS risk? |
| Data | Artifact volume, stdout/stderr size, secret scanning findings | Dữ liệu có rời sandbox qua output không? |
| Lifecycle | Job deadline, leftover Pods/PVCs/VMs, node reuse | Có tài nguyên hoặc dữ liệu còn sót sau task? |
| Tenant | Cross-tenant access checks, isolation violations | Ranh giới tenant có bị phá? |
| Cloud | Node IAM role usage, unusual account API calls | Container/node có tác động vượt cluster không? |
| Cost | Node/VM hours, storage, network egress | Có runaway executions hoặc quota thiếu không? |

## 23. Câu hỏi tự kiểm tra

**1. Container Linux tiêu chuẩn có kernel riêng như VM không?**  
Không. Các containers trên cùng Linux node thường dùng chung host kernel, chỉ được phân tách qua namespaces/cgroups/security mechanisms và runtime.

**2. CPU/memory limits có chặn một Pod lấy cắp Secret đã được mount không?**  
Không. Limits chủ yếu giải quyết tài nguyên/availability; file/identity permission cần cơ chế riêng.

**3. `runAsNonRoot: true` có chứng minh không thể container escape không?**  
Không. Nó giảm quyền process nhưng không thay kernel/runtime isolation, seccomp, admission hay node controls.

**4. `allowPrivilegeEscalation: false` và `capabilities.drop: ["ALL"]` có ý nghĩa gì?**  
Hạn chế cách process tăng đặc quyền theo Linux semantics và loại bỏ default capabilities, nhưng không tự khóa network hoặc token đã mount.

**5. `seccompProfile: RuntimeDefault` có phải profile giống hệt trên mọi runtime không?**  
Không. Nội dung profile và enforcement phụ thuộc runtime/node; cần kiểm runtime implementation và OS support.

**6. AppArmor/SELinux và seccomp có cùng chức năng không?**  
Không hoàn toàn. Seccomp hạn chế syscalls; AppArmor/SELinux là Mandatory Access Control theo profile/labels/policy.

**7. Hai containers cùng Pod có chia sẻ network namespace không?**  
Thông thường có. Chúng cùng Pod IP và có thể tương tác qua localhost theo network/app behavior.

**8. Có nên đặt code khách hàng không tin cậy vào sidecar cạnh app chứa Secret không?**  
Không khi yêu cầu tenant isolation mạnh. Pod có nhiều tài nguyên chia sẻ và không phải security boundary tương đương hai VMs.

**9. Tại sao `privileged: true` nguy hiểm với code không tin cậy?**  
Nó mở rộng quyền kernel/host/device và làm yếu những bảo vệ container mặc định, tăng blast radius.

**10. `hostPath: /` có phải giải pháp lưu file tạm cho sandbox không?**  
Không. Nó liên kết filesystem host và có thể làm lộ dữ liệu/host control. Dùng storage ephemeral hẹp khi cần.

**11. Mount container runtime socket vào Pod build image có thể gây rủi ro gì?**  
Actor có thể tiếp cận API điều khiển runtime với đặc quyền host/container khác, tùy socket access; cần builder/runner được cô lập.

**12. `hostNetwork: true` có tác động tới NetworkPolicy không?**  
Có thể. Traffic hostNetwork/host-level có semantics phụ thuộc CNI và không được đảm bảo cô lập giống Pod network chuẩn.

**13. Một Pod có RoleBinding nào đó nhưng `automountServiceAccountToken: false` thì RoleBinding tự biến mất?**  
Không. RBAC grant còn tồn tại; chỉ automatic token projection bị tắt. Nếu Pod nhận credential bằng nguồn được cho phép, quyền vẫn được xét.

**14. Không có Kubernetes RBAC có nghĩa không có cloud credentials?**  
Không. Workload identity, node instance metadata, IAM role hoặc application credentials là các đường khác.

**15. Một user có quyền tạo Pod có thể chọn ServiceAccount mạnh không?**  
Có thể nếu admission/trust boundaries không hạn chế; Kubernetes RBAC cơ bản không kiểm field này như một quyền “use SA” độc lập.

**16. Secret mount có an toàn trước code không tin cậy chạy trong cùng container không?**  
Không. Nếu process được phép đọc file, nó có thể đọc nội dung Secret mà không cần `get secrets` qua API.

**17. PSA `enforce=restricted` có tự mã hóa traffic không?**  
Không. PSA kiểm cấu hình Pod; mã hóa/authn/network policy là các cơ chế khác.

**18. PSA Restricted có tự chuyển container sang gVisor/Kata không?**  
Không. RuntimeClass và CRI/runtime handler phải được platform cài và policy enforce riêng.

**19. `RuntimeClass.handler` có được cài tự động chỉ vì tạo resource RuntimeClass không?**  
Không. Handler phải tồn tại trên nodes/container runtime và được vận hành/scheduled đúng.

**20. Taints/tolerations có đủ để ngăn người dùng cố tình chọn node production không?**  
Không khi PodSpec/tolerations có thể bị chỉnh. Cần admission enforce placement và quyền sửa node/namespace labels bị hạn chế.

**21. Dedicated node có đồng nghĩa đã tách Kubernetes API/control plane không?**  
Không. Pods vẫn có thể dùng chung API server, RBAC domain, cloud account và network; cluster/account tách biệt khi threat model cần.

**22. NetworkPolicy default deny có thể coi là bảo đảm không còn đường exfiltration nào không?**  
Không. CNI, hostNetwork, NAT/metadata, các allow policies khác và stdout/artifact pipeline đều phải được xem.

**23. `readOnlyRootFilesystem: true` có tự biến PVC và Secret mount thành read-only không?**  
Không. Nó điều khiển root filesystem của container; mounted volumes có semantics và permission riêng.

**24. `emptyDir` tồn tại sau khi Pod bị xóa không?**  
Không như PVC bền vững; `emptyDir` có vòng đời theo Pod, nhưng dữ liệu đã được gửi ra logs/artifacts có retention khác.

**25. Một Job có `activeDeadlineSeconds` có bảo đảm node đã được wipe/reprovision không?**  
Không. Deadline điều khiển vòng đời Job/Pods theo controller semantics, không phải cơ chế xóa host state/VM disks.

**26. Dùng `kubectl apply --dry-run=server` với manifest không đạt PSA có tác dụng gì?**  
Kiểm validation/admission ở API mà không lưu Pod; không phải chạy container hoặc kiểm escape runtime.

**27. Tại sao `kubectl get pod -o yaml` chưa đủ chứng minh seccomp/runtime isolation được enforce?**  
Nó cho PodSpec cuối cùng ở API; enforcement phụ thuộc kubelet/runtime/node/LSM thực và cần telemetry/verification thêm.

**28. Nếu image đã ký và scan CVE, có thể tin code user submit chạy trong interpreter không?**  
Không. Artifact provenance không biến input code không tin cậy thành code đáng tin; phải sandbox execution.

**29. Sự cố nghi node compromise có xử lý xong chỉ bằng `kubectl delete pod` không?**  
Không. Cần node containment, kiểm credentials, audit, rebuild/reprovision đáng tin và điều tra ảnh hưởng workloads khác.

**30. Tại sao cần tách CI build runner của untrusted PR khỏi release signer?**  
Để script chưa review không tiếp cận signing keys, registry push permissions, production kubeconfig hoặc cache trusted.

**31. `resourceNames` trong RBAC hoặc NetworkPolicy có thể giới hạn syscalls của container không?**  
Không. RBAC và NetworkPolicy có phạm vi khác; syscall filtering do seccomp/runtime/OS mechanisms.

**32. Có thể dùng PDB/Deployment replicas để bảo vệ dữ liệu tenant khỏi code đối kháng không?**  
Không. Chúng hỗ trợ availability/lifecycle, không là container isolation hoặc application/data authorization.

**33. Vì sao cần kiểm initContainers và injected sidecars?**  
Chúng có thể có volumes/capabilities/credentials riêng và chạy trong cùng Pod boundary, mở thêm attack surface.

**34. Khi nào nên cân nhắc dedicated cluster hoặc account riêng?**  
Khi nguy cơ code đối kháng hoặc yêu cầu dữ liệu/compliance không chấp nhận shared node/control-plane/cloud trust domain, hoặc khi policy/sandbox không enforce đủ mức cần.

**35. Security review thành công có cần nêu residual risk không?**  
Có. Không có chính sách/runtimes bảo đảm rủi ro bằng không; cần chủ sở hữu, evidence, assumptions và lịch review lại.

## 24. Checklist cuối bài và tài liệu tham khảo

| Cần xác minh | Giá trị/điểm quan sát |
| --- | --- |
| Đề bài security | Ai kiểm soát code/image/PodSpec và assets nào cần bảo vệ? |
| Ranh giới container | Linux namespaces/cgroups, no root, no privilege escalation, drop capabilities |
| Syscall/MAC | `seccompProfile: RuntimeDefault`, AppArmor/SELinux theo node/profile |
| RootFS | `readOnlyRootFilesystem: true` và writable volumes hẹp nếu cần |
| Host access | Không privileged, hostPath, hostPID/IPC/Network, runtime sockets, device mounts rộng |
| Pod sharing | Containers/init/sidecar, localhost, shared volumes/process namespace |
| Identity | ServiceAccount riêng, `automountServiceAccountToken: false` khi không cần |
| API permission | RBAC least-privilege, không có broad ClusterRoleBinding |
| Cloud | Không lộ metadata/instance role/production credentials |
| Network | CNI-enforced NetworkPolicy, egress/DNS/metadata/proxy rõ ràng |
| Pod Security | PSA `enforce/warn/audit` và policy version/exemptions được kiểm tra |
| Custom admission | Enforce runtimeClassName, ServiceAccount, allowed images và node placement |
| Runtime isolation | RuntimeClass handler thật, sandbox support/monitoring |
| Node placement | Sandbox node pool, labels/taints platform-owned, không co-locate nhạy cảm |
| Cluster isolation | Cân nhắc cluster/account riêng cho high-risk tenants |
| Resource control | CPU/memory/ephemeral limits, quotas, PID/network controls |
| Thời gian chạy | `activeDeadlineSeconds`, concurrency limit, cancellation/cleanup |
| Supply chain | Image provenance, pin digest, signing/scan, patched kernel/runtime/plugins |
| Data flow | Chỉ input được phép; logs/artifacts có size limits, retention và tenant ACLs |
| Storage | Không shared PVC với trusted tenant, reclaim/wipe phù hợp |
| Tests | Server dry-run allow/deny; không chạy PoC tấn công trên production |
| Monitoring | Pod admission, runtime alerts, node health, network flows và audits |
| Incident response | Credential rotate, node containment/reimage, evidence preservation |
| Documentation | Owner, assumptions, residual risk, change/review cadence |

Nguồn tham khảo chính thức (đối chiếu với **Kubernetes version, OS, CNI, CRI/runtime và platform implementation thực tế**):

- [Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Baseline, Restricted, host namespaces/capabilities/seccomp.
- [Enforce Pod Security Standards with Namespace Labels](https://kubernetes.io/docs/tasks/configure-pod-container/enforce-standards-namespace-labels/) — namespace enforce/warn/audit và cách kiểm.
- [Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) — admission modes và policy versioning.
- [Configure a Security Context for a Pod or Container](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — UID/GID, capabilities, filesystem, seccomp và user namespaces.
- [Runtime Class](https://kubernetes.io/docs/concepts/containers/runtime-class/) — API RuntimeClass, handler, overhead và scheduling.
- [Seccomp in Kubernetes](https://kubernetes.io/docs/tutorials/security/seccomp/) — syscall filtering và profile behavior.
- [AppArmor in Kubernetes](https://kubernetes.io/docs/tutorials/security/apparmor/) — AppArmor profile concepts và deployment considerations.
- [Multi-Tenancy](https://kubernetes.io/docs/concepts/security/multi-tenancy/) — shared clusters, namespaces, node isolation và threat boundaries.
- [Application Security Checklist](https://kubernetes.io/docs/concepts/security/application-security-checklist/) — workload hardening/security practices.
- [Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — Pod network isolation và CNI support.
- [RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — ServiceAccount API permissions, resource/subresource scope.
- [Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — Pod workload identity và token lifecycle.
- [Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/) — giới hạn tài nguyên theo namespace.
- [Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/job/) — deadlines, retries và lifecycle.
- [Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/) — field-level CEL policy khi cần ngoài PSA.
- [Kubernetes Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — ghi nhận API identities/operations và điều tra sự cố.
- [gVisor Documentation](https://gvisor.dev/docs/) — cơ chế syscall isolation và compatibility theo runtime.
- [Kata Containers](https://katacontainers.io/) — VM-backed sandbox containers và triển khai theo platform.

**Kết luận:** Khi chạy mã không tin cậy, câu hỏi đúng không phải “Pod đã có securityContext chưa?” mà là **“attacker kiểm soát code có thể tác động đến những tài nguyên nào, qua boundary nào, và ai chứng minh các guardrails đang được enforce?”** Container tiêu chuẩn dùng chung kernel node; containers trong cùng Pod chia sẻ nhiều tài nguyên; node có runtime, kubelet, plugins và credentials; cluster/cloud có identity, network và data boundaries riêng. **PSA Restricted, non-root, seccomp, drop capabilities, RBAC, NetworkPolicy và quota** là lớp bảo vệ cần thiết nhưng không tự biến container thành VM. Với code đối kháng, phải cân nhắc **sandbox runtime/VM, dedicated nodes hoặc separate cluster/account**, kiểm soát data/artifact paths và giới hạn execution lifetime. Nghiệm thu cần **evidence từ admission, runtime, node placement, API permissions, egress, storage và incident runbook**, cùng sự chấp nhận rõ ràng đối với rủi ro còn lại.






