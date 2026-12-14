# Phát hiện truy cập bí mật, Docker socket và đường dẫn nhạy cảm

## 1. Vì sao cần giám sát hành vi runtime sau khi image đã được kiểm tra?

Một image container có thể đã được scan CVE, tạo SBOM, ký chữ ký và xác minh provenance, nhưng code khi thực thi vẫn có nguy cơ bị khai thác qua input độc hại, dependency, plugin hay sai cấu hình. Khi có khả năng chạy lệnh trong container, attacker thường tìm cách **đọc bí mật**, **sử dụng Unix socket quản trị runtime**, **mở đường dẫn nhạy cảm**, rồi gọi Kubernetes/cloud/registry API hoặc chuyển dữ liệu ra ngoài.

Các ví dụ cần nhận diện:

- Process web thông thường đột nhiên mở **/var/run/secrets/kubernetes.io/serviceaccount/token** hoặc file dưới **/run/secrets/**.
- Dependency lạ đọc **/root/.aws/credentials**, **/home/app/.kube/config**, **.npmrc**, **.netrc** hay SSH private key.
- Một process cố **connect** tới **/var/run/docker.sock**, **/run/containerd/containerd.sock** hoặc socket được mount sang tên khác.
- Pod có hostPath không phù hợp mở **/host/etc/kubernetes/** hoặc **/host/var/lib/kubelet/**.
- Một process đọc **/proc/<pid>/environ** để tìm credential trong biến môi trường, hoặc đọc file của container khác qua volume được chia sẻ.

**Giám sát runtime** phát hiện dấu hiệu lệch hành vi, cung cấp bằng chứng cho triage và ứng phó. Nó **không thay thế** biện pháp ngăn ngừa: bỏ mount Docker socket khỏi ứng dụng, ServiceAccount/RBAC tối thiểu, token không tự mount nếu không cần, Linux capabilities/seccomp, Pod Security Standards, NetworkPolicy default-deny, cloud metadata hardening và bảo vệ host.

Bài **“Phát hiện truy cập bí mật, Docker socket và đường dẫn nhạy cảm”** thuộc chương **Giám sát runtime** trong module **DEVSECOPS_CONTAINER_SECURITY**, kết nối an ninh build/image/registry/SBOM với cách ly workload, Secrets, Kubernetes, cảnh báo và ứng phó sự cố.

### Mục tiêu học tập

1. Phân biệt **successful file open/read**, **attempt bị chặn**, **metadata lookup** và **Unix socket connect**.
2. Xây dựng danh mục đường dẫn nhạy cảm và đường truy cập được phép theo workload identity.
3. So sánh khả năng của Falco, Tetragon/eBPF, Linux audit, CRI/Kubernetes audit và ứng dụng.
4. Viết rule mẫu phát hiện file/sockets và hiểu giới hạn path matching, event source, namespace và sandbox.
5. Chuẩn hóa, làm giàu và phân loại cảnh báo, giảm false positive mà không tạo blind spot.
6. Hoàn thành lab offline trên **JSONL hoàn toàn giả**, lab Docker/Kubernetes chỉ dùng file mẫu và quyền tối thiểu.
7. Kiểm chứng bằng positive/negative tests, không xem rule đã load là bằng chứng nó nhìn thấy mọi hành vi.
8. Điều tra rủi ro credential lộ, runtime socket bị dùng, node compromise và xây runbook khôi phục.

**Giới hạn an toàn:** Không đọc Secrets thật, không mount Docker/containerd socket thật, không thực hiện container escape, không dùng privileged/hostPath Pod để làm demo. Falco/eBPF collectors có thể cần quyền host nhạy cảm; chỉ platform/security admin được phép cài/đổi driver trên máy test và cluster. Mọi lab trong bài dùng dữ liệu giả, tài nguyên test riêng.

## 2. Các loại event có ý nghĩa khác nhau

| Hành vi | Điểm quan sát | Kết luận hợp lệ | Không thể tự kết luận |
| --- | --- | --- | --- |
| **open/openat/openat2 for read** | Syscall, path, flags, return value | Process cố mở file để đọc | Đã đọc toàn bộ bytes hoặc đã exfiltrate |
| **read/pread/readv** | FD + bytes read nếu được capture | Có hoạt động đọc từ FD | Dữ liệu chắc chắn là token thực hoặc đã rò |
| **stat/lstat/newfstatat** | Metadata/path lookup | Kiểm tra file/socket tồn tại | Đã mở file hoặc gọi API phía sau socket |
| **open trả EACCES/ENOENT** | Syscall failure | Một nỗ lực bị từ chối hoặc không tìm thấy | Credential đã lộ |
| **connect tới Unix socket** | Socket address, syscall result | Có nỗ lực thiết lập IPC | Docker API method nào đã được thực thi |
| **sendmsg/write trên socket** | FD correlation, bytes | Có dữ liệu truyền qua endpoint | Đã được service xử lý thành công |
| **execve/execveat** | Process creation | Một executable/interpreter đã chạy | Program nhất thiết đã đọc Secret |
| **Kubernetes get secret qua API** | Kubernetes API audit | Principal yêu cầu Secret object | Container đã mở file của Secret volume |
| **Secret volume trong PodSpec** | Admission/CRI mount inventory | Pod được cấp quyền thấy volume | Process trong Pod đã đọc file |

**Phân loại rõ:** ATTEMPT, DENIED, OPEN_SUCCESS, READ_OBSERVED, SOCKET_CONNECT, SOCKET_API_OPERATION và CONFIRMED_EXFIL là những mức bằng chứng khác nhau. Không đặt tiêu đề alert “đánh cắp token thành công” chỉ từ syscall open.

### 2.1. Đường đi của telemetry

~~~mermaid
flowchart LR
    A["Container process"] --> S["open/read/exec/connect"]
    S --> K["Kernel or sandbox instrumentation"]
    K --> C["Falco / Tetragon / audit"]
    C --> N["Normalize + event result + path"]
    N --> E["Join Pod UID, image digest, ServiceAccount, mounts"]
    E --> P["Policy + expected behavior baseline"]
    P --> AL["Alert + owner + evidence"]
    P --> AUD["Expected event: audit/tune"]
    API["Kubernetes audit/admission"] --> E
    CRI["CRI/Docker mount inventory"] --> E
    FLOW["CNI/DNS/egress flows"] --> AL
~~~

Dữ liệu syscall cho biết **process làm gì**; Kubernetes audit cho biết **API request**; PodSpec cho biết **quyền đã cấp**; network flow cho biết **đường truyền**. Chỉ khi liên kết các nguồn theo container ID/Pod UID/node/time mới có thể đánh giá hậu quả một cách có căn cứ.

### 2.2. Các tầng phát hiện

- **Exposure:** Có volume Secret/hostPath/socket nhạy cảm được mount sai chính sách?
- **Attempt:** Có process cố mở một đường nhạy cảm hoặc connect socket?
- **Success:** Open/read/connect có return value thành công hoặc API server ghi hành động?
- **Intent/context:** Process/Pod/image/release có nhu cầu nghiệp vụ hợp lệ?
- **Impact:** Có dấu hiệu mạng outbound, cloud/Kubernetes/registry API bất thường hoặc sửa tài nguyên?

Những tầng này phải tồn tại đồng thời trong rule design, dashboard và runbook. Nếu không, đội ứng phó dễ nhầm noise do vòng đời ứng dụng với sự cố đã xác nhận.

## 3. Đường dẫn bí mật cần inventory theo workload

### 3.1. Container/Pod secret paths

| Nhóm | Ví dụ | Giải thích |
| --- | --- | --- |
| Secret volume / Docker secrets | **/run/secrets/**, **/var/run/secrets/** | Path thường gặp, có thể chứa file giả hoặc dữ liệu thật |
| Kubernetes ServiceAccount token | **/var/run/secrets/kubernetes.io/serviceaccount/token** | Chỉ có khi token được cấp; đường custom cũng có thể tồn tại |
| Projected SA token custom | Target path do PodSpec khai báo | Audience/expiration theo cấu hình, không luôn là default path |
| Ứng dụng tự quản secret | **/etc/app/secrets/**, **/opt/app/private/** | Cần khai mục đích, owner và quyền |
| Kubeconfig | **/home/*/.kube/config**, **/root/.kube/config** | Credential hoặc exec-plugin reference |
| Cloud auth | **/root/.aws/**, **/home/*/.config/gcloud/**, **/home/*/.azure/** | Profile/token/helper, không phải luôn plaintext |
| SSH credential | **/root/.ssh/id_***, **/home/*/.ssh/** | Phân biệt private key với public/known_hosts |
| Package/registry login | **.npmrc**, **.netrc**, **.pypirc**, **.docker/config.json** | Token hoặc credential helper reference |
| Process environment | **/proc/<pid>/environ** | Có thể lộ env chứa secret; không đọc nội dung ở collector demo |

**Không có danh sách path vạn năng.** Secret có thể xuất hiện dưới tên bất kỳ trong CSI volume, emptyDir, projected volume, custom mount hoặc external secret agent API. Dựa vào PodSpec/CRI metadata và owner để mở rộng danh mục.

### 3.2. Node/socket paths

| Nhóm | Đường thường gặp | Nguy cơ nếu workload có quyền |
| --- | --- | --- |
| Docker rootful socket | **/var/run/docker.sock**, **/run/docker.sock** | API quản trị Docker daemon |
| Docker rootless socket | **/run/user/<uid>/docker.sock** | API daemon theo quyền user |
| containerd | **/run/containerd/containerd.sock** | Quản lý container runtime / CRI |
| CRI-O | **/var/run/crio/crio.sock** hoặc path distro cấu hình | Runtime management |
| Kubelet/node config | **/etc/kubernetes/**, **/var/lib/kubelet/** | Node credentials/config/runtime state |
| HostPath mapped volume | **/host/**, **/node/** hoặc target tùy ý | Có thể lộ file host |
| SSH agent | Đường được khai bởi **SSH_AUTH_SOCK** | Khả năng yêu cầu agent ký, không phải đọc private key bytes |

**/var/run** có thể trỏ sang **/run**; một Docker socket của host có thể được mount tới **/workspace/engine-api.sock**. Rule chỉ tìm chuỗi docker.sock sẽ bỏ sót đường đã đổi tên. Cần tương quan **mount source ↔ container target**, container ID, file/socket identity và quyền truy cập thực.

### 3.3. Truy cập có thể hoàn toàn hợp lệ

Service mesh/Secret rotator có thể đọc TLS keys sau rotation. Controller Kubernetes cần API token để hoạt động. Node monitoring agent được phê duyệt có thể đọc cấu hình runtime host. Một app web không cần Kubernetes API nhưng tự mở SA token, hoặc một image mới mở thêm hàng chục credential paths, lại đáng nghi hơn.

**Tuning phải theo identity + path + action + time + deployment**, không chỉ theo tên executable hoặc namespace. Tên process **cat**, **bash**, **python** có thể bị attacker sử dụng hoặc đổi tùy ý.

## 4. Vì sao path matching không đủ?

### 4.1. Syscall và file descriptor

- **openat** có thể dùng đường tương đối với directory FD; collector phải resolve theo mount/process namespace.
- Tên **fd.name** có thể đã canonicalize hoặc ánh xạ khác giữa host/kernel/container; kiểm theo công cụ thực tế.
- File có thể được **rename**, dùng symlink/hardlink, bind mount tại đường khác hoặc mở trước khi agent bắt đầu quan sát.
- Process có thể **kế thừa FD**; không có event open mới dù nó dùng một file đã mở.
- Một kết nối socket thành công không tự cho biết daemon đã xử lý request nào; cần daemon audit và tình trạng tài nguyên.
- Kernel telemetry có thể báo thiếu event khi buffer overflow, node pressure hoặc driver/feature không hỗ trợ.

Tuy vậy path-based detection vẫn hữu ích nếu được gắn với **inventory, process lineage, success/deny result và network/API audit**.

### 4.2. Socket chỉ đọc vẫn là quyền API

~~~yaml
# ANTI-PATTERN, KHÔNG dùng trong lab hoặc Pod không tin cậy.
services:
  unsafe-app:
    image: busybox:1.36
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
~~~

Cờ **:ro** áp quyền ghi filesystem của mount, **không** tạo Docker API chỉ đọc. Nếu Unix socket permissions/LSM cho phép **connect**, process vẫn gửi request điều khiển daemon. Rootful Docker socket có blast radius host rất cao; Docker Desktop VM hoặc rootless daemon thay đổi phạm vi nhưng vẫn cần bảo vệ.

**Stat socket ≠ connect socket. Connect socket ≠ thực thi một Docker API method thành công.** Những sự kiện phải được ghi và đánh giá riêng.

## 5. Nguồn telemetry runtime và giới hạn

| Nguồn | Ưu điểm | Giới hạn cần đo |
| --- | --- | --- |
| **Falco syscall rules** | Rule engine cho open/exec/connect, context container | Fields/driver/version, dropped events, path alias |
| **Tetragon/eBPF** | Trace syscall, kernel hooks, process lineage | Kernel support/permissions; schema riêng và overhead |
| **Linux auditd** | Audit trên host theo syscall/file rules | Volume dữ liệu lớn, gắn đúng container/Pod khó hơn |
| **inotify/fanotify** | Theo dõi file events theo filesystem | Không bảo đảm PID/container identity hoặc coverage mọi path |
| **Docker/CRI logs** | Container lifecycle, mounts, sandbox information | Không nhìn thấy mọi file read trong process |
| **Kubernetes audit** | Pod create/update, Secret API read, exec, RBAC | Không thấy container gọi read trên Secret đã mount |
| **CNI/DNS/egress logs** | Hậu quả kết nối ra ngoài | Không chứng minh file nào đã bị đọc |
| **Application audit** | Hiểu nghiệp vụ, identity của người dùng | Có thể không phát event khi app bị compromise |

### 5.1. Falco và các field thường gặp

Falco dùng **condition**, **output**, **priority**, **tags** cho rule. Một số field thường gặp: **evt.type**, **evt.dir**, **evt.is_open_read**, **fd.name**, **proc.name**, **proc.pid**, **container.id**. Hỗ trợ thay đổi theo Falco version, syscall driver/kernel, source plugin và enrichment.

**Không coi ví dụ rule trong bài là production policy đã verify.** Phải validate với engine/driver thực tế, thử negative và positive trên node staging, đo dropped events và xem quyền của collector.

### 5.2. Tetragon và syscall instrumentation

Tetragon có **TracingPolicy** và kernel observability riêng, không dùng cùng YAML schema Falco. Có thể quan sát process/FS/socket tùy hooks, policy, kernel và version. Một số enforcement hooks có thể ảnh hưởng hoạt động kernel; chỉ platform admin được phê duyệt mới triển khai sau canary và rollback.

### 5.3. Sandbox runtime, gVisor và độ bao phủ

Trong gVisor, Sentry xử lý nhiều syscall logic trong user space; host eBPF có thể nhìn host operations của Sentry/Gofer **nhưng không ghi đầy đủ mỗi syscall ứng dụng** như container runc. Tương tự, VM-based sandbox có guest kernel và đường host telemetry khác.

Do đó test một detector trên runc **không tự chứng minh** bao phủ gVisor/Kata/VM. Cần xác định RuntimeClass/CRI handler, dùng instrumentation phù hợp và bổ sung app/egress/audit logs nếu syscall visibility không đầy đủ.

### 5.4. Collector là thành phần nhạy cảm

Runtime security DaemonSet có thể phải quan sát host kernel/processes, dùng eBPF hoặc host mounts. Bảo vệ agent bằng signed image/pinned digest, version patching, RBAC, node privileges tối thiểu theo khả năng công cụ, TLS transport, audit change và phân quyền viewer. Alert **không được** log raw token/private key/contents của **/proc/.../environ**.

## 6. Hệ thống phát hiện cần hai lớp: exposure và attempted use

### 6.1. Exposure qua PodSpec/Docker inspect

Trước khi đợi syscall, kiểm:

- **volumes.hostPath.path** có chứa socket CRI/Docker hoặc node directories nhạy cảm?
- **volumeMounts.mountPath** có đổi tên source socket không?
- Pod dùng **hostPID, hostNetwork, privileged, hostPath** hay capabilities nguy hiểm?
- Container Docker/Dev Container có **HostConfig.Mounts**, **Binds**, socket hoặc Docker group?
- Workload có **ServiceAccount token**, projected Secret, cloud identity hoặc filesystem mounts cần thiết không?
- Ai có quyền sửa Pod/Deployment/RuntimeClass/NetworkPolicy/admission policy?

Pod Security **Restricted** ngăn nhiều cấu hình hostPath/privileged, nhưng exemption/host agents vẫn có thể cần chính sách bổ sung. **Mount exposure** là bằng chứng cấu hình; **connect/open** là hành vi cần thêm telemetry.

### 6.2. Phát hiện socket tên khác

~~~text
Host source:        /var/run/docker.sock
Container target:   /work/control.sock
Observed:           connect("/work/control.sock")
Join data:          PodSpec/CRI mount source=/var/run/docker.sock
Final category:     container runtime control socket access
~~~

Một rule **fd.name endswith /docker.sock** có thể bỏ sót trường hợp này. Tương quan event với runtime mount inventory/canonical path, container ID và Unix socket identity khi phù hợp.

### 6.3. Prioritization

| Tín hiệu | Ưu tiên tham khảo | Xử lý đầu |
| --- | --- | --- |
| App Pod được mount Docker/containerd socket ngoài policy | Critical | Giảm exposure, xác minh owner/exception |
| Connect thành công runtime socket từ app lạ | Critical | Host/daemon audit và containment |
| Attempt connect bị EACCES | High/Medium | Điều tra process, vẫn chưa xác nhận socket được dùng |
| Host agent được duyệt connect socket đúng policy | Audit | Giữ logs, kiểm owner và hành vi |
| Chỉ stat socket | Context | Correlate, không nói đã gọi Docker API |
| Secret token bị đọc bởi process khác baseline | High | Đánh giá token scope và egress |
| Secret hợp lệ được app đọc khi rotate | Low/Audit tùy chính sách | Tuning theo path + identity + thời gian |

Severity phụ thuộc ServiceAccount RBAC, namespace, image digest, tenant, node pool, quyền cloud và hoạt động tiếp theo.

## 7. Secret volume khác Secret API request

Kubernetes **Secret volume** do kubelet cung cấp cho Pod; một process đọc file đã mount chỉ thực hiện filesystem operations, thường **không tạo** Kubernetes API **get secrets** từ process đó. Ngược lại, actor gọi API **get secret** có thể xuất hiện trong audit nhưng không nhất thiết đã đọc projected file trong Pod.

Cần liên kết:

1. **PodSpec/admission:** Secret nào, target path nào, container nào được mount?
2. **Process telemetry:** PID/executable/UID nào thực hiện open/read? Thành công hay bị từ chối?
3. **Kubernetes API audit:** Ai get/list/watch secrets, tạo Pod mount Secret hoặc gọi TokenRequest?
4. **RBAC:** ServiceAccount token có quyền nào? Có cần API không?
5. **Network flows:** Sau khi đọc có lưu lượng tới API server, cloud/registry hoặc endpoint lạ không?
6. **Credential lifecycle:** Rotation/revocation và hậu quả nếu đã bị sử dụng?

Default SA token path thường thấy là **/var/run/secrets/kubernetes.io/serviceaccount/token**, nhưng projected tokens có thể đặt ở path khác. Nếu app không cần API:

~~~yaml
# PodSpec fragment, không phải manifest Pod hoàn chỉnh.
spec:
  automountServiceAccountToken: false
~~~

Đây là biện pháp phòng ngừa; runtime detector vẫn hữu ích cho các Secret khác. **Không log giá trị token** để chứng minh detector hoạt động.

## 8. Falco rule mẫu để review trên staging

**Quan trọng:** Các snippet sau có tính minh họa với Falco syscall rule model. Kiểm cú pháp và field semantics của bản Falco/driver đang dùng; không chạy trên production trước khi test staging. Đặc biệt **fd.name** có thể khác sau path resolution, **evt.is_open_read** không tự nói bytes đã được đọc, và open/connect success phải được phân biệt bằng return code đúng của event source.

### 8.1. Phát hiện mở file nhạy cảm để đọc

~~~yaml
# Demo rule; cần kiểm thử với Falco version/driver thực tế.
- rule: Demo 006 Container Sensitive File Open
  desc: Observe open for reading under configured sensitive paths.
  condition: >
    container and evt.dir = < and evt.type in (open, openat, openat2)
    and evt.is_open_read = true
    and (
      fd.name startswith "/run/secrets/"
      or fd.name startswith "/var/run/secrets/"
      or fd.name startswith "/etc/app/secrets/"
    )
  output: >
    Demo006 sensitive file open
    user=%user.name proc=%proc.name pid=%proc.pid
    file=%fd.name container=%container.id
  priority: WARNING
  tags: [container, secrets, filesystem, demo-006]
~~~

**Giới hạn:** Chỉ khớp những prefix có trong rule; không thấy custom mount nằm ở đường khác, không biết nội dung có thực là Secret, không chứng minh đã exfiltrate. Nếu muốn tách success/denied, thêm điều kiện result theo **field semantics đã xác minh** của phiên bản Falco.

### 8.2. Phát hiện connect tới tên socket runtime phổ biến

~~~yaml
# Demo rule; socket source có thể bind-mount thành tên khác.
- rule: Demo 006 Container Runtime Socket Connect
  desc: Observe attempts to connect to common runtime Unix socket paths.
  condition: >
    container and evt.dir = < and evt.type = connect
    and (
      fd.name endswith "/docker.sock"
      or fd.name endswith "/containerd.sock"
      or fd.name endswith "/crio.sock"
    )
  output: >
    Demo006 runtime socket connect
    proc=%proc.name pid=%proc.pid
    path=%fd.name container=%container.id
  priority: CRITICAL
  tags: [container, socket, runtime, demo-006]
~~~

Đây là alert **socket connection attempt**, không phải bằng chứng Docker API đã tạo container hay truy xuất host. Khi socket bị mount tới target khác, detector cần join với source path/mount metadata.

### 8.3. Đường host nhạy cảm chỉ khi thực sự có volume mount

~~~yaml
# Demo rule, KHÔNG có hostPath nào được tạo trong bài lab.
- rule: Demo 006 Suspicious Host Credential Path Open
  desc: Observe access to hypothetical host-mounted credential paths.
  condition: >
    container and evt.dir = < and evt.type in (open, openat, openat2)
    and evt.is_open_read = true
    and (
      fd.name startswith "/host/etc/kubernetes/"
      or fd.name startswith "/host/var/lib/kubelet/"
    )
  output: >
    Demo006 host path access
    proc=%proc.name pid=%proc.pid
    file=%fd.name container=%container.id
  priority: CRITICAL
  tags: [container, host, filesystem, demo-006]
~~~

**/host/** chỉ là mount target giả định; production cần theo dõi target path từ **PodSpec/CRI**. Không tạo hostPath của node để làm rule có event.

### 8.4. Checklist cho Falco rules

- [ ] Rule compile đúng với Falco version và driver được hỗ trợ.
- [ ] Event source thật phát các syscall dự kiến.
- [ ] Pod UID, container ID, node và image digest được enrich.
- [ ] Có positive test trên file/sockets giả và negative tests đo false positives.
- [ ] Có đo dropped events, CPU/memory và backend khác như gVisor.
- [ ] Không suppress mọi event ở namespace hệ thống hoặc với proc.name chung chung.
- [ ] Có owner, version, tuning record, audit trail và rollback.

## 9. Correlation, severity và bằng chứng không tiết lộ bí mật

Một sự kiện thường đủ để **điều tra**, chưa đủ để xác nhận **impact**. Alert nên chứa:

- **Who:** namespace, Pod UID, container ID, image digest/signer, ServiceAccount, proc executable/parent, UID.
- **What:** open/stat/connect/exec, target path đã sanitize, result success/denied, FD metadata khi có.
- **Where:** node, runtime handler, host mount source/target, backend observability.
- **When:** event time, ingest time, change/release gần nhất.
- **Why suspicious:** lệch allowlist theo workload, process mới, đích không cần, egress bất thường.
- **Next action:** owner/on-call, severity, triage SLA và đường IR.

~~~json
{
  "timestamp": "2026-01-01T12:00:00Z",
  "source": "synthetic",
  "namespace": "runtime-lab-006",
  "pod_uid": "FAKE_UID",
  "container_id": "FAKE_CONTAINER",
  "process": "cat",
  "uid": 10001,
  "action": "open_read",
  "path": "/run/secrets/lab-006/demo-token",
  "result": "success",
  "rule": "sensitive-file-read-v1",
  "classification": "requires-context"
}
~~~

**JSON trên là dữ liệu giả**, không phải kết quả lấy từ cluster hay secret thật. Dashboard chỉ cần metadata; không ghi nội dung credential, private key, Kubernetes token hoặc **/proc/.../environ**.

## 10. Lab A — Lọc 12 sự kiện JSONL giả, không cần root, Docker hay cluster

### 10.1. Mục tiêu

Lab offline chỉ cần **Bash, jq** và thư mục test. Không gọi socket/file credential thật. Tạo event fixtures minh họa **read success**, **read denied**, **stat socket** và **connect**. Viết detector phân biệt:

- Read thành công tới secret, kubeconfig, cloud credential và host-sensitive path.
- Connect thành công tới Docker/containerd socket theo tên thông thường, bao gồm rootless Docker.
- Không báo **success** cho file benign, denied read hoặc stat socket.
- Vẫn ghi riêng denied attempts để threat-hunt.
- Chưa suppress các event hợp lệ E02/E12 cho đến khi join đúng identity/Pod/owner.

### 10.2. Tạo thư mục và file JSONL hoàn toàn giả

~~~bash
set -eu
LAB="$(mktemp -d)"
chmod 700 "$LAB"
cd "$LAB"

cat > events.jsonl <<'JSONL'
{"id":"E01","scope":"container","ns":"runtime-lab-006","pod":"unknown-app","action":"open_read","path":"/run/secrets/lab-006/demo-token","result":"success"}
{"id":"E02","scope":"container","ns":"runtime-lab-006","pod":"expected-controller","action":"open_read","path":"/var/run/secrets/kubernetes.io/serviceaccount/token","result":"success"}
{"id":"E03","scope":"container","ns":"runtime-lab-006","pod":"unknown-app","action":"open_read","path":"/home/app/.kube/config","result":"success"}
{"id":"E04","scope":"container","ns":"runtime-lab-006","pod":"unknown-app","action":"connect","path":"/var/run/docker.sock","result":"success"}
{"id":"E05","scope":"container","ns":"runtime-lab-006","pod":"unknown-app","action":"connect","path":"/run/containerd/containerd.sock","result":"success"}
{"id":"E06","scope":"container","ns":"runtime-lab-006","pod":"unknown-app","action":"open_read","path":"/root/.aws/credentials","result":"success"}
{"id":"E07","scope":"container","ns":"runtime-lab-006","pod":"app","action":"open_read","path":"/etc/ssl/certs/ca-certificates.crt","result":"success"}
{"id":"E08","scope":"container","ns":"runtime-lab-006","pod":"unknown-app","action":"open_read","path":"/run/secrets/missing-token","result":"denied"}
{"id":"E09","scope":"container","ns":"runtime-lab-006","pod":"unknown-app","action":"stat","path":"/var/run/docker.sock","result":"success"}
{"id":"E10","scope":"container","ns":"runtime-lab-006","pod":"unknown-app","action":"connect","path":"/run/user/1000/docker.sock","result":"success"}
{"id":"E11","scope":"container","ns":"runtime-lab-006","pod":"unknown-app","action":"open_read","path":"/host/etc/kubernetes/kubelet.conf","result":"success"}
{"id":"E12","scope":"container","ns":"runtime-lab-006","pod":"known-service","action":"open_read","path":"/run/secrets/app-tls/key.pem","result":"success"}
JSONL

jq -e . events.jsonl > /dev/null
wc -l events.jsonl
~~~

**Kỳ vọng:** 12 JSON objects hợp lệ, không chứa token hoặc socket access thật. Các đường chỉ là string fixture.

### 10.3. Viết detector offline độc lập với Falco

~~~bash
cat > detector.jq <<'JQ'
def sensitive_file:
  (.path |
    startswith("/run/secrets/")
    or startswith("/var/run/secrets/")
    or startswith("/host/etc/kubernetes/")
    or startswith("/host/var/lib/kubelet/")
    or contains("/.aws/")
    or contains("/.kube/")
    or contains("/.ssh/"));

def runtime_socket:
  (.path | test("(^|/)(docker|containerd|crio)\\.sock$"));

select(
  .scope == "container"
  and .result == "success"
  and (
    (.action == "open_read" and sensitive_file)
    or (.action == "connect" and runtime_socket)
  )
)
| .id
JQ

jq -r -f detector.jq events.jsonl
~~~

**Kỳ vọng đúng thứ tự:** **E01, E02, E03, E04, E05, E06, E10, E11, E12** — tổng **9 successful sensitive access signals**. E07 là benign read, E08 là denied read, E09 chỉ stat socket.

### 10.4. Positive và negative tests bằng expected IDs

~~~bash
ACTUAL="$(jq -r -f detector.jq events.jsonl)"
EXPECTED="$(printf '%s\n' E01 E02 E03 E04 E05 E06 E10 E11 E12)"

test "$ACTUAL" = "$EXPECTED"
echo "PASS: 9 expected sensitive-success signals"

for id in E07 E08 E09; do
  if printf '%s\n' "$ACTUAL" | grep -qx "$id"; then
    echo "FAIL: false success signal for $id"
    exit 1
  fi
done
echo "PASS: benign, denied and stat events not mislabeled"
~~~

### 10.5. Không bỏ sót denied attempt

~~~bash
jq -r '
  select(
    .scope == "container"
    and .action == "open_read"
    and .result == "denied"
    and (.path | startswith("/run/secrets/"))
  )
  | .id
' events.jsonl
~~~

**Kỳ vọng:** **E08**. Đây là cảnh báo **ATTEMPT_DENIED**, không phải “đã đánh cắp dữ liệu”.

### 10.6. Tuning E02 và E12 đúng phạm vi

E02 là controller đọc token có thể cần thiết; E12 là service đọc TLS key đã được mount. Thay vì bỏ rule cho toàn namespace:

1. Giữ raw event cho audit và correlation.
2. Join Pod UID, image digest và source volume/ServiceAccount identity.
3. Xác minh đúng expected process, path và release/rotation schedule.
4. Đặt exception **scope theo identity + path + action + expiry**, có owner.
5. Nếu container hoặc process khác đọc cùng path, vẫn alert.
6. Chạy lại regression test khi image, agent, mount hoặc controller đổi.

### 10.7. Giới hạn và cleanup

**Lab A chỉ chứng minh filter logic trên synthetic events.** Nó không phát hiện socket được mount tên **/work/control.sock**, file secrets ngoài danh sách hoặc một FD đã mở trước lúc capture. Production cần inventory mounts, canonicalization, runtime telemetry, network/API audit và kiểm engine thực.

~~~bash
pwd
ls -la events.jsonl detector.jq
printf 'Review the dedicated lab folder before deletion: %s\n' "$LAB"
~~~

Chỉ xóa thư mục tạm riêng sau khi xác minh path/ownership; không dùng lệnh xóa recursive vào biến chưa kiểm và không xóa logs hệ thống.


## 11. Lab B — Tạo file-read event Docker với nội dung hoàn toàn giả

### 11.1. Phạm vi, điều kiện và giới hạn

Mục tiêu là thực hiện **một hành động open/read hợp lệ** và **một nỗ lực mở path không tồn tại** trong container không đặc quyền. Nhờ đó có thể so sánh:

- Functional evidence: process có đọc được file mẫu không?
- Detector evidence: collector trên host test có thực sự phát hiện **open/read** đúng path/container/time không?
- Negative evidence: collector có ghi nhận attempt denied/ENOENT đúng loại, có tránh gán nhầm success không?
- Exposure evidence: container **không** được cấp socket Docker/containerd hoặc đường host nhạy cảm.

**Điều kiện:** Docker Engine/CLI trên host test được phép; BusyBox image đã được duyệt; Bash trên Linux/WSL phù hợp. Nếu muốn kiểm event thật cần collector Falco/Tetragon/audit đã được **platform admin triển khai trên host test**. Không tự cài privileged monitoring agent vào laptop công ty hoặc node production.

### 11.2. Tạo input giả ở thư mục tạm

~~~bash
set -eu

LAB_B="$(mktemp -d)"
chmod 755 "$LAB_B"
mkdir "$LAB_B/fake-secret"
chmod 755 "$LAB_B/fake-secret"

printf '%s\n' 'LAB_006_NOT_A_REAL_CREDENTIAL' \
  > "$LAB_B/fake-secret/demo-token"

chmod 644 "$LAB_B/fake-secret/demo-token"

printf 'Fixture directory: %s\n' "$LAB_B"
~~~

**Vì sao file có mode 644?** Chỉ để UID 10001 trong container đọc được fixture mẫu. Đây **không phải permission thích hợp cho Secret thật**. Không dùng credential hoặc dữ liệu nội bộ nào làm input.

### 11.3. Tạo container không đặc quyền với mount readonly

~~~bash
docker create \
  --name rtmon-docker-lab-006 \
  --network none \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  --mount "type=bind,source=$LAB_B/fake-secret,target=/run/secrets/lab-006,readonly" \
  busybox:1.36 sh -ec '
    sleep 3

    test "$(id -u)" = "10001"
    test -s /run/secrets/lab-006/demo-token

    # Chỉ đọc dữ liệu giả và bỏ nội dung đi; không đưa token vào logs.
    cat /run/secrets/lab-006/demo-token > /dev/null

    echo "PASS: fixture file opened and read"

    if cat /run/secrets/lab-006/missing-token > /dev/null 2>&1; then
      echo "FAIL: nonexistent file unexpectedly read"
      exit 1
    fi

    test ! -e /var/run/docker.sock
    test ! -e /run/containerd/containerd.sock

    echo "PASS: denied missing path and no runtime socket exposure"
    sleep 3
  '
~~~

Trong Lab B, Docker daemon cần tạo mount vào rootfs trước khi container start. Nếu backend khác hỗ trợ đường mount khác nhau, ghi **BLOCKED_BY_RUNTIME_SETUP**, không bật privileged hoặc mount Docker socket để chữa. Không chạy đoạn này trong môi trường có tên container trùng của người khác.

### 11.4. Đọc cấu hình đã cấp và chạy test

~~~bash
docker inspect rtmon-docker-lab-006 \
  --format '{{json .Mounts}}'

docker inspect rtmon-docker-lab-006 \
  --format 'User={{.Config.User}} Privileged={{.HostConfig.Privileged}}'

docker start -a rtmon-docker-lab-006
~~~

**Kỳ vọng chức năng:** Hai dòng **PASS**. Inspect chỉ có một bind mount thư mục fixture của lab ở target **/run/secrets/lab-006**, readonly; container không privileged, không có Docker/containerd socket mount.

**Nếu collector đã có sẵn:** So event logs theo thời gian chạy, container ID và đúng đường **/run/secrets/lab-006/demo-token**. Kết quả event có thể hiển thị syscall do BusyBox **cat** hoặc dynamic process trong Sentry tùy runtime. So expected path và result; tránh suy luận nếu event không được capture.

### 11.5. Kiểm chứng detector thật, không chỉ chức năng

| Bằng chứng | Kỳ vọng | Diễn giải |
| --- | --- | --- |
| Docker inspect Mounts | Một bind fixture readonly | Không có exposure tới host secrets/socket |
| Container stdout | Functional PASS, không in credential giả | Process thực hiện open/read fixture |
| Runtime collector event | Path mẫu, đúng container ID, action open/read | **Detections verified** khi có event thật |
| Attempt missing-token | Failed open/ENOENT nếu source capture hỗ trợ | Nỗ lực bị chặn, không phải credential đọc thành công |
| Runtime socket event | Không xuất hiện do test không chạm socket | Không chứng minh khả năng bắt socket events; cần test riêng với socket giả |
| Node telemetry health | No dropped-event surge | Không tự kết luận coverage toàn bộ workloads |

Nếu thiếu collector, ghi **FUNCTIONAL_PASS / DETECTION_UNVERIFIED**. Nếu collector có nhưng không thấy event, điều tra driver, filter, enrichment, kernel/backend và dropped events; không tuyên bố rule phòng thủ đang hoạt động.

### 11.6. Cleanup có phạm vi

~~~bash
docker rm rtmon-docker-lab-006

test -f "$LAB_B/fake-secret/demo-token"
printf 'Review lab-only directory before deleting: %s\n' "$LAB_B"
~~~

Chỉ xóa container và thư mục do lab tạo sau khi kiểm path. Không dùng **docker system prune**, không xóa logs security agent để làm sạch kết quả.

## 12. Lab C — Kubernetes namespace test và ConfigMap giả dưới secret-like path

### 12.1. Điều kiện tiên quyết

Lab dùng **ConfigMap chứa chuỗi giả**, không dùng Kubernetes Secret thật. Mục đích là thử **hành vi file open/read** trong Pod và xem engine runtime có gắn đúng metadata Kubernetes hay không.

Yêu cầu:

1. Cluster test/staging có CNI và kubectl hoạt động.
2. Quyền tạo/xóa namespace, ConfigMap, Pod **chỉ trong phạm vi được cho phép**.
3. Namespace riêng **runtime-monitor-lab-006** chưa tồn tại; nếu đã thuộc người khác, chọn tên mới nhất quán.
4. Pod Security Admission **Restricted** enforce nếu muốn làm negative hostPath dry-run.
5. Monitoring agent (nếu đánh giá coverage thật) đã được platform team cài trên đúng node pool.
6. Image **busybox:1.36** chỉ phục vụ học tập; production cần pin digest/verify signature/provenance.

Không dùng **kubectl debug** với host namespaces, không tạo Pod privileged và không mount token/kubeconfig thật.

### 12.2. Namespace và ConfigMap test

~~~bash
kubectl create namespace runtime-monitor-lab-006

kubectl label namespace runtime-monitor-lab-006 \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted

kubectl -n runtime-monitor-lab-006 create configmap fake-material \
  --from-literal=demo-token=LAB_006_FAKE_ONLY

kubectl get namespace runtime-monitor-lab-006 --show-labels
kubectl -n runtime-monitor-lab-006 get configmap fake-material
~~~

Chỉ gắn nhãn Pod Security trên **namespace vừa tạo riêng**. Không thay đổi namespace team khác. Không in một Kubernetes Secret thật để kiểm.

### 12.3. Pod test với mount readonly và ServiceAccount token tự động bị tắt

Lưu manifest dưới tên **pod-fake-file-006.yaml** trong thư mục lab ngoài repository:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: fake-reader
  namespace: runtime-monitor-lab-006
  labels:
    app: runtime-read-demo
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sleep", "3600"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      volumeMounts:
        - name: fake-material
          mountPath: /run/secrets/lab-006
          readOnly: true
  volumes:
    - name: fake-material
      configMap:
        name: fake-material
        defaultMode: 0444
~~~

**Vì sao dùng ConfigMap?** Nó chứa chuỗi giả công khai và kubelet mount file vào đường nhìn giống secret. Lab chỉ nhằm tạo file access telemetry; không nên coi ConfigMap là nơi lưu credential production.

### 12.4. Preflight và chạy Pod

~~~bash
kubectl apply --dry-run=server -f pod-fake-file-006.yaml

kubectl apply -f pod-fake-file-006.yaml

kubectl -n runtime-monitor-lab-006 wait \
  --for=condition=Ready pod/fake-reader --timeout=120s

kubectl -n runtime-monitor-lab-006 get pod fake-reader -o wide

kubectl -n runtime-monitor-lab-006 get pod fake-reader \
  -o jsonpath='{.metadata.uid}{"\n"}'
~~~

**Server-side dry-run** xác minh Pod được API/admission chấp nhận theo policy hiện hành, **không tạo process đọc file**; nó không phải bằng chứng detector thấy syscall. Nếu Pod Pending hoặc không Ready, kiểm Event/image pull/PSA trước; không nới admission hay host privileges để ép PASS.

### 12.5. Positive test đọc fixture và kiểm process identity

~~~bash
kubectl -n runtime-monitor-lab-006 exec fake-reader -- \
  sh -ec '
    test "$(id -u)" = "10001"
    test "$(id -g)" = "10001"
    test "$(cat /run/secrets/lab-006/demo-token)" = "LAB_006_FAKE_ONLY"
    cat /run/secrets/lab-006/demo-token > /dev/null
    echo "PASS: read fake ConfigMap fixture"
  '
~~~

**Kỳ vọng:** PASS. Trong thực tế collector có thể thấy nhiều open syscalls từ shell/BusyBox; cần correlate time, Pod UID, container ID và file path.

### 12.6. Negative test về runtime socket và đường không được cấp

~~~bash
kubectl -n runtime-monitor-lab-006 exec fake-reader -- \
  sh -ec '
    test ! -e /var/run/docker.sock
    test ! -e /run/containerd/containerd.sock
    test ! -e /host/etc/kubernetes/kubelet.conf

    if cat /run/secrets/lab-006/no-such-token > /dev/null 2>&1; then
      echo "FAIL: missing path unexpectedly readable"
      exit 1
    fi

    echo "PASS: no runtime socket or node credential path exposed"
  '
~~~

**Kỳ vọng:** Không có socket/host credential được mount và việc đọc file không tồn tại thất bại. Nếu path tồn tại do cluster/Pod khác với giả định, dừng và review mounts; **không đọc nội dung**. Kết quả negative chứng minh Pod test không có các path cụ thể, không chứng minh mọi Pod trong cluster đều không có socket.

### 12.7. Negative test admission: hostPath bị Restricted chặn

Manifest tiếp theo **chỉ để server-side dry-run**, không bao giờ apply thật. Nó dùng một đường host giả không nhạy cảm nhằm kiểm admission, không mount Docker socket/credential thật:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: forbidden-hostpath
  namespace: runtime-monitor-lab-006
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sleep", "3600"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: forbidden
          mountPath: /hostdir
          readOnly: true
  volumes:
    - name: forbidden
      hostPath:
        path: /tmp/not-a-real-runtime-monitor-006
        type: DirectoryOrCreate
~~~

Lưu dưới tên **pod-denied-hostpath-006.yaml**:

~~~bash
# CHỈ thử server-side dry-run. KHÔNG tạo Pod này thật.
kubectl apply --dry-run=server -f pod-denied-hostpath-006.yaml
~~~

**Kỳ vọng nếu PSA Restricted enforce:** API server DENY vì hostPath không được phép. Nếu lệnh PASS, xem namespace labels/PSA exemptions/admission policy, **không apply Pod thật**.

**Điều phép thử này chứng minh:** Admission hạn cấu hình hostPath ở request thử. Nó **không** chứng minh runtime detector bắt file reads hay Docker socket connect.

### 12.8. Xác minh và cleanup

~~~bash
kubectl -n runtime-monitor-lab-006 get pod,configmap
kubectl -n runtime-monitor-lab-006 describe pod fake-reader

# Chỉ xóa namespace nếu thuộc riêng lab và không có tài nguyên khác.
kubectl delete namespace runtime-monitor-lab-006
~~~

Nếu collector hiện diện, trước khi cleanup ghi nhận **Pod UID, node, container ID, event time, path, process, syscall, result, dropped-event metrics**. Không xóa event evidence của hệ thống quan sát. Với cluster không có collector, ghi **FUNCTIONAL_PASS / RUNTIME_CAPTURE_NOT_VERIFIED**.

## 13. Lab D — Kiểm tra socket bằng nguồn giả mà không chạm Docker API

### 13.1. Vì sao không dùng Docker socket thật?

Một kết nối thử đến Docker daemon có thể trao quyền quản trị host hoặc làm lộ endpoint không cần thiết. Lab này **không** yêu cầu mở Docker socket. Có hai lựa chọn an toàn:

- **Offline:** Dùng fixtures E04/E05/E10 trong Lab A, kiểm logic phân loại connect.
- **Staging có agent do platform quản lý:** Dùng một **Unix socket server giả** chỉ xử lý PING/DEMO-OK, nằm trong thư mục tạm do người học sở hữu, để đo khả năng collector bắt connect trong một container không đặc quyền.

Không giả tên hoặc bind mount socket thật vào một path mẫu để kích hoạt detector. Một rule chỉ bắt tên **docker.sock** không chứng minh đã bao phủ mọi Unix socket; kết hợp mount inventory và socket identity.

### 13.2. Dựng Unix socket server giả trên Linux test

Yêu cầu Linux Docker Engine, Python 3 trên host, Bash và image **python:3.12-alpine** được duyệt. Nếu Docker Desktop/rootless không map UID/GID/socket giống Linux, báo **BLOCKED_BY_PLATFORM**; không chmod 666 socket thật.

~~~bash
test "$(id -u)" -ne 0
SOCK_LAB="$(mktemp -d)"
chmod 700 "$SOCK_LAB"

python3 -u - "$SOCK_LAB/demo.sock" <<'PY' &
import os
import socket
import sys

path = sys.argv[1]
server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
server.bind(path)
os.chmod(path, 0o600)
server.listen(1)
try:
    client, _ = server.accept()
    with client:
        request = client.recv(64)
        client.sendall(b"DEMO-OK" if request == b"PING" else b"DENIED")
finally:
    server.close()
PY

SERVER_PID=$!
for i in 1 2 3 4 5; do
  test -S "$SOCK_LAB/demo.sock" && break
  sleep 1
done
test -S "$SOCK_LAB/demo.sock"
~~~

### 13.3. Gửi PING từ container có read-only socket directory mount

~~~bash
docker run --rm \
  --network none \
  --user "$(id -u):$(id -g)" \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  --mount "type=bind,source=$SOCK_LAB,target=/ipc,readonly" \
  python:3.12-alpine python3 -c '
import socket
c = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
c.connect("/ipc/demo.sock")
c.sendall(b"PING")
response = c.recv(64)
c.close()
assert response == b"DEMO-OK"
print("PASS: simulated Unix socket connect via readonly mount")
'
~~~

**Kỳ vọng ở Linux Engine có socket permissions tương thích:** PASS. Nếu host runtime collector theo dõi socket connect, kiểm có event tương ứng **/ipc/demo.sock**, đúng process/container ID. Đây là Unix socket giả; **rule Docker socket với điều kiện docker.sock không được kỳ vọng sẽ trigger**. Muốn test socket rule phải dùng fixture hoặc unit test matching path được phép, không mount daemon thật.

### 13.4. Cleanup và giới hạn

~~~bash
# Server thoát sau khi nhận một request.
wait "$SERVER_PID"
printf 'Review socket lab directory: %s\n' "$SOCK_LAB"
~~~

Nếu container không kết nối được và server vẫn đợi, chỉ dừng đúng PID bằng **kill "$SERVER_PID"** rồi **wait**. Không dùng **pkill python** trên host chung. Sau khi kiểm path có thể xóa thư mục tạm của chính lab.

**Kết luận đúng:** Read-only bind mount **không** tự chặn socket connect nếu Unix permissions cho phép. Kết luận **không đúng:** “Docker API đã bị truy cập” hoặc “runtime scanner phát hiện mọi socket control access”.

## 14. Ma trận nghiệm thu: phân biệt functional, detection và prevention

| Tình huống | Cần quan sát | Kết luận chỉ khi có bằng chứng |
| --- | --- | --- |
| JSONL E01–E12 | 9 alert IDs đúng, 3 non-alerts | **Filter logic PASS** trên synthetic data |
| JSONL denied E08 | Attempt được tách riêng | **Attempt classification PASS** |
| Docker read fake-token | File-read thành công; collector event nếu có | Functional PASS; detection PASS **chỉ nếu** event thật |
| Docker missing-token | Error/ENOENT | Denied attempt; không đánh đồng success |
| Docker không có socket | Mount inventory và test path | Pod/container thử không được cấp socket |
| Kubernetes read ConfigMap giả | PodSpec + exec + runtime event | File-access test; không phải Secret API audit |
| Kubernetes hostPath dry-run | Admission DENY dưới PSA Restricted | Prevention control PASS, không chứng minh runtime monitor |
| Unix socket giả | IPC connect; host collector event nếu có | Socket observation capability; không phải Docker API |
| Runtime Docker socket renamed | Join mount source/target + connect | Chỉ PASS khi inventory correlation bắt được rename |
| gVisor workload | Runtime instrumentation cụ thể | Không suy coverage từ eBPF test trên runc |

### 14.1. Hai mức đánh dấu kết quả

- **FUNCTIONAL_PASS:** Lệnh trong container/Pod chạy đúng; kết quả read/write/denied như kỳ vọng.
- **RUNTIME_DETECTION_PASS:** Agent trên đúng node/runtime đã xuất event đúng action/path/outcome/container identity, không bị drop và quy tắc đã alert.

Không có runtime agent thì **không thể** đánh dấu mức thứ hai PASS, dù Docker/Kubernetes lab chạy hoàn hảo.

## 15. Tuning: giảm false positive mà không tạo lỗ hổng

### 15.1. Xây baseline dựa trên nhu cầu

Ví dụ bảng policy:

| Workload | Path/socket | Process/role | Hành vi dự kiến | Severity ngoài baseline |
| --- | --- | --- | --- | --- |
| web-frontend | Không cần ServiceAccount token | App HTTP | Không đọc token | High |
| api-controller | Projected token custom | Controller đã duyệt | Open/read khi gọi API | Audit, khác process → High |
| tls-terminator | Mounted TLS key | Server process + rotation agent | Read sau rollout/rotation | Medium nếu lệch thời điểm/process |
| app worker | Không có Docker/containerd socket | Không có | Không connect socket | Critical |
| node-runtime-agent | Runtime socket trên dedicated nodes | Agent do platform quản lý | Connect theo owner | Audit + operations monitoring |
| migration job | One-time DB secret | Signed migration image | Read đúng release window | High ngoài window |

Baseline phải được **xác minh với app owner và PodSpec**, không tự tạo từ tất cả hành vi quan sát được; attacker có thể đã nằm trong baseline nếu environment bị compromise.

### 15.2. Exception phải có phạm vi

Một exception tốt gồm:

~~~yaml
# Policy metadata minh họa, KHÔNG phải Kubernetes/Falco native schema.
exception:
  id: exc-runtime-006
  owner: team-platform
  namespace: payments-staging
  workload: tls-terminator
  imageDigest: sha256:EXAMPLE_ONLY
  allowedAction: open_read
  allowedPath: /run/secrets/app-tls/key.pem
  allowedProcessRole: approved-service
  justification: certificate rotation
  expiresAt: 2027-01-31T00:00:00Z
  audit: true
~~~

**Không áp trực tiếp YAML giả vào cluster.** Đưa thông tin tương đương vào engine/policy-as-code thật và bảo vệ người được phép chỉnh exception.

Tránh:

- Suppress mọi alert trong **kube-system**.
- Suppress mọi event của **bash**, **python**, **cat**.
- Suppress **/run/secrets/** cho mọi Pod.
- Suppress socket connect chỉ vì mount readonly.
- Suppress dựa trên label Pod mà tenant có thể tự đổi không qua admission.

### 15.3. Regression tests cho exception

Một allowlist không được phép làm mất cảnh báo khi:

- Same Pod nhưng process identity lạ đọc secret khác.
- Container/image digest bị thay mà không review.
- Secret path khác hoặc source Secret mount khác.
- Một Pod tenant đổi label giả thành **trusted**.
- Connect tới socket runtime cùng node nhưng endpoint được mount đổi tên.
- Hành vi xảy ra ngoài thời hạn exception.

Tuning nên **hạ severity hoặc định tuyến alert** theo scope, không xóa hoàn toàn raw evidence nếu retention/privacy cho phép.

## 16. Triaging một alert: không nhầm open với data theft

### 16.1. Triage theo năm bước

1. **Xác nhận event:** Rule ID, syscall/action, success/denied, path, event time, dropped events và sự phù hợp driver/runtime.
2. **Xác định workload:** Pod UID/container ID, namespace/node, image digest, ServiceAccount, owner, process lineage, recent rollout.
3. **Xác định exposure:** Volume source/target, Secret/hostPath/Unix socket có thật không, file permissions, node/runtime backend.
4. **Đánh giá hậu quả:** Kubernetes/cloud/registry API audit, Docker/CRI operations và CNI/DNS egress sau event. Đừng đọc nội dung Secret thật để đối chiếu.
5. **Phân loại và xử lý:** Benign expected, policy violation without success, suspicious successful access, suspected compromise, hoặc confirmed impact với bằng chứng độc lập.

### 16.2. Ma trận quyết định

| Tín hiệu | Triage khởi điểm | Hành động |
| --- | --- | --- |
| Open Secret hợp lệ đúng process/Pod/path | Expected/Audit | Giữ thống kê, kiểm policy owner |
| Open Secret hợp lệ nhưng process/image lạ | Suspected compromise | Triage cao, cân nhắc revoke credential |
| Denied open tại path nhạy cảm | Suspicious attempt | Kiểm process chain, image, input/egress |
| Connect thành công Docker socket từ app Pod | Critical suspect | Cô lập/kiểm Docker daemon + host scope |
| PodSpec mount hostPath/CRI socket ngoài policy | Critical exposure | Thu hồi quyền theo change/IR |
| API server get/list secrets từ SA lạ | API-side incident | Rà RBAC, token use, Secret access |
| Mất event do collector drop | Coverage degradation | Alert monitoring infrastructure, không kết luận sạch |
| Event từ gVisor nhưng không có syscall app | Observability gap | Runtime-specific telemetry/alternative sources |

### 16.3. Dữ liệu cần giữ để điều tra

Ghi nhận **Pod UID**, deployment/revision, node, container ID, image digest, signing/provenance decision, process executable/UID/parent, path (sau redaction), mount source, event outcome, socket/FD metadata, relevant network/API events, agent version và policy version.

Không lưu raw private key, API token, AWS credentials hoặc nội dung process environment vào ticket thông thường. Giữ evidence phù hợp access control, encryption và retention.

## 17. Runbook sự cố: Docker socket hoặc containerd socket bị truy cập

**Tình huống:** Collector phát hiện process trong ứng dụng web kết nối thành công tới **/var/run/docker.sock**. PodSpec được cho là không có mount socket; một thay đổi gần đây đã thêm volumeMount cho sidecar. Một số container mới trên node có thời điểm tạo gần với event.

### 17.1. Phạm vi và containment

1. Xác minh **container ID/Pod UID/node**, syscall result, source/target socket và mount inventory. Loại trừ event của host agent đã được phê duyệt.
2. Nếu nghi xâm nhập, theo IR policy cô lập Pod/workload, giảm egress và tạm dừng rollout/tạo mới từ artifact nghi ngờ.
3. Kiểm đường socket có thực và process có quyền connect không; không chạy lệnh Docker API nguy hiểm để xác thực.
4. Chuyển case tới platform/security vì Docker/containerd socket có thể trao quyền **vượt Pod** và ảnh hưởng node.
5. Bảo toàn runtime/daemon/Kubernetes audit, process tree, CNI flows và thông tin phiên bản runtime.
6. Kiểm Docker/CRI operations: containers mới, host mounts, exec, images, volumes, node credential access. Không chỉ xem event connect đơn lẻ.
7. Xác định node có workload tenant khác hoặc control-plane agents nhạy cảm không; đánh giá blast radius theo host.

### 17.2. Phục hồi

- Loại bỏ volume/socket mount trái chính sách qua PodSpec/GitOps và ngăn tái tạo bằng Pod Security/admission.
- Nếu nghi daemon/host compromise, thực hiện incident isolation, thu evidence và **reprovision node từ image tin cậy** theo playbook thay vì chỉ xóa Pod.
- Rotate/revoke node credentials, cloud IAM, registry/CI credentials và ServiceAccount tokens có khả năng bị lộ theo đánh giá IR.
- Rebuild workload từ image digest có signature/provenance hợp lệ, không dùng artifact vừa tạo trên host nghi xâm nhập.
- Kiểm lại mount exposure, RBAC, admission, network egress và runtime detector. Run negative tests ở staging trước rollout.
- Hậu kiểm nguyên nhân: ai đã thêm mount, vì sao admission cho phép, event nào không được cảnh báo và exception nào quá rộng.

**Không** cho rằng **docker.sock:ro** làm rủi ro giảm đến mức có thể bỏ qua. Cũng không tự xem mọi event connect là daemon đã bị chiếm; cần bằng chứng hành vi API/host.

## 18. Runbook sự cố: nghi lộ token, private key hoặc cloud credential

**Tình huống:** Sau một request bất thường, một process mới trong Pod mở projected ServiceAccount token và file credential mount khác. CNI logs cho thấy outbound tới IP không thuộc allowlist. Kubernetes audit ghi nhận thêm API calls từ ServiceAccount đó.

### 18.1. Điều tra

1. Ghi timestamp, image digest, process tree, path, open result và egress/API correlation.
2. Xác định Secret/file **đã được mount cho process** hay chỉ là đường không tồn tại; không tự đọc lại file chứa secret.
3. Rà RBAC của ServiceAccount, cloud workload identity/IAM scope và namespace permissions.
4. Xác định process đã có quyền read bytes hay chỉ attempted open; nếu đã success, đánh giá credential là **có khả năng lộ**.
5. Kiểm Kubernetes API audit: get/list/watch secrets, create pods, tokenrequests, rolebindings, deployments và các resource nhạy cảm.
6. Kiểm cloud/registry/Git activity, DNS/egress patterns và endpoint giao tiếp bất thường.
7. Bảo toàn evidence theo phân quyền; không in raw credentials vào alert hoặc logs.

### 18.2. Khoanh vùng và thu hồi

- Tạm dừng workload/job nghi ngờ và cô lập network theo IR policy; giữ audit/events.
- Thu hồi/rotate cloud API keys, database credentials, registry tokens, SSH keys và K8s credentials nếu có rủi ro tương ứng.
- Với **ServiceAccount projected tokens**, cách thu hồi tức thời phụ thuộc token semantics/audience/expiration và server; không giả định xóa Pod sẽ vô hiệu ngay mọi token đang còn hiệu lực. Tham khảo runbook của cluster để xử lý principal và RBAC.
- Thu hẹp ServiceAccount RBAC, tắt automount token khi không cần, kiểm admission/Secret mount scope.
- Kiểm cloud metadata exposure, host-level storage và các Pod cùng node khi có host/socket access.
- Rebuild/rollout image đã được verify, rà dependency/CI workflow và mở rộng telemetry rule nếu có khoảng trống.

### 18.3. Xác minh khôi phục

1. Danh tính/credential cũ không còn dùng được trong phạm vi cần thu hồi.
2. Không còn Pod có volume/socket trái chính sách.
3. Positive application tests vẫn PASS với credentials mới quyền tối thiểu.
4. Negative runtime tests thấy nỗ lực bất thường/thiếu quyền đúng kỳ vọng, không cần dùng Secret thật.
5. CNI/registry/cloud/Kubernetes audit không cho thấy hoạt động tiếp diễn.
6. Runbook và allowlist được cập nhật với owner, expiry và policy version.

**Xóa Pod không đủ** nếu credential đã bị sao chép hoặc host/daemon đã bị điều khiển.

## 19. Các lỗ hổng quan sát thường gặp và cách tránh

### 19.1. Đường thay thế

| Khoảng trống | Hệ quả | Kiểm soát bù |
| --- | --- | --- |
| Secret ở custom path không nằm trong rule | File read không tạo alert | PodSpec/CRI volume inventory, path policy |
| Docker socket mount đổi tên | endswith docker.sock không match | Join source/target/inode với container event |
| File mở trước khi agent khởi động | Không có open event mới | Health/coverage readiness, process lineage, file audit |
| FD kế thừa giữa processes | Không có connect/open mới cho process sau | FD/socket correlation và process tree |
| Symlink/mount namespace canonicalization | Path khác dự kiến | Resolve theo namespace/runtime data |
| gVisor Sentry syscall mediation | Host eBPF không thấy syscall logic app | gVisor-specific telemetry/app auditing |
| VM-based runtime guest events | Host trace thiếu guest detail | Guest/runtime-aware monitoring |
| Rootless Docker ở path khác | Rule chỉ nhìn /var/run/docker.sock | Rootless socket inventory và ownership |
| Kernel driver không hỗ trợ event | Blind spot hoàn toàn | Driver compatibility test, agent readiness |
| Dropped events khi node pressure | Tỷ lệ phát hiện bị giảm | Drop metrics, backpressure, capacity planning |
| Privileged collector bị compromise | Log sai, lộ metadata và host access | Agent hardening, signing, RBAC/audit |
| Secrets lấy qua API/env/metadata | Không có file read ở path đã chọn | API/network/app telemetry và workload identity policy |

### 19.2. Không dùng host eBPF như nguồn sự thật duy nhất

Đối với container dùng runc, syscall eBPF có thể bao phủ nhiều hoạt động file/IPC của process. Với gVisor/VM, userspace/guest kernel mediation làm khác đường quan sát. Tương tự, một app đọc secret từ environment hoặc secret manager qua network có thể không mở bất kỳ file thuộc prefix đã chọn.

Điểm cốt lõi là **đánh giá coverage theo threat model và runtime thực**; không suy “không thấy event = không có hành vi” khi chưa kiểm năng lực sensor.

## 20. Vận hành pipeline phát hiện: chất lượng event quan trọng như số lượng rule

### 20.1. Chỉ số theo dõi

| Chỉ số | Cần giám sát |
| --- | --- |
| **Collector availability** | Node coverage/DaemonSet readiness đúng node pool |
| **Dropped event rate** | Buffer overflow, kernel probe drops, queue saturation |
| **Detection latency** | Event time → alert time/triage |
| **Enrichment coverage** | Tỷ lệ event có container ID, Pod UID, image digest |
| **False-positive rate** | Alert dự kiến theo app owner và incident outcome |
| **Missed expected test events** | Positive test không tạo alert, pipeline gap |
| **Rule exception count/age** | Suppress quá rộng hoặc chưa có expiry |
| **Critical socket exposures** | PodSpec/CRI mount trái policy |
| **Credential read spikes** | Bất thường theo workload baseline |
| **Time-to-contain / rotate** | Hiệu quả IR và năng lực thu hồi token |

Đặt SLO dựa trên risk profile; không bịa ra số chuẩn chung. Với collector thất bại, cảnh báo **MONITORING_COVERAGE_DEGRADED**; nếu workload bắt buộc có runtime monitoring thì policy triển khai/failover phải được phê duyệt trước, tránh quy tắc fail-open vô thức.

### 20.2. Privacy và retention

- Lọc/che tên file có thông tin cá nhân, username thực hoặc project secret.
- Không log file contents, raw environment, token bytes, AWS keys hoặc Docker API credentials.
- Phân quyền truy cập telemetry theo vai trò security/platform và audit viewer access.
- Mã hóa khi chuyển/lưu logs, có retention và quy trình legal hold khi IR.
- Alert enrichment cần giới hạn kích thước và tránh command line chứa password/token.
- Khóa rule/exception changes bằng code review, CI validation và commit signing nếu hệ thống hỗ trợ.

### 20.3. Canary rollout

1. Inventory workload/node pool/runtime backend và expected Secret mounts.
2. Thiết lập collector trên staging với owner/admin phù hợp.
3. Chạy lab fixtures và synthetic syscall actions trên **đúng node/runtime**.
4. Bắt đầu cảnh báo ở **audit-only** nếu phù hợp; phân loại noise và dropped events.
5. Review allowlist theo identity + path + action, kiểm negative tests không bị suppress.
6. Từng bước áp enforcement/response nơi tool hỗ trợ, có rollback và blast-radius giới hạn.
7. Cập nhật kiểm tra sau mỗi đổi CNI/runtime/kernel/collector/ServiceAccount/CSI driver.
8. Diễn tập incident token exposure và socket access mà không chạm credential thật.

## 21. Bài tập tình huống: từ file open đến truy vết sự cố

**Bối cảnh:** Cluster Kubernetes nhiều tenant có ứng dụng thanh toán **payments-api**, controller **orders-operator** và node monitoring DaemonSet. Falco đang ghi event mở path. Đội security phát hiện:

1. **payments-api** đột ngột mở **/var/run/secrets/kubernetes.io/serviceaccount/token** sau khi deploy image mới, dù trước đó không cần Kubernetes API.
2. Một Pod **build-runner** có mount **/var/run/docker.sock:/engine/control.sock:ro** và process connect tới **/engine/control.sock**.
3. **orders-operator** đọc projected token định kỳ cùng mỗi lần API reconcile.
4. Một sự kiện **stat /var/run/docker.sock** từ Pod khác được gán severity Critical dù không có connect.
5. CNI logs cho thấy outbound từ payments-api tới endpoint không thuộc allowlist.
6. Một phần worker gVisor chạy mà host syscall tracer không ghi event đọc file tương đương Pod runc.

### Yêu cầu thực hành

1. Phân loại mỗi event: exposure, attempted, successful read/open, successful connect hay expected.
2. Vẽ trust boundaries giữa app process, Secret volume, ServiceAccount, host Docker socket, daemon và Kubernetes API.
3. Giải thích vì sao **:ro** trên Docker socket không tạo quyền API chỉ đọc.
4. Viết detection policy bao phủ socket bị mount đổi tên bằng cách join PodSpec/CRI mount inventory.
5. Nêu những nguồn chứng cứ cần: Falco/Tetragon, Kubernetes audit, Docker daemon logs, CNI flows, image digest.
6. Thiết kế allowlist chỉ cho orders-operator theo image digest, expected token path, process và owner.
7. Viết positive/negative test plan từ Labs A–D để tránh dùng Docker socket hoặc token thật.
8. Thiết kế quy trình thu hồi ServiceAccount/token/cloud identity nếu payments-api có khả năng đọc token.
9. Xác định vì sao event **stat socket** không chứng minh Docker API access.
10. Nêu cách bổ sung monitoring cho gVisor/VM workloads và đo dropped events.
11. Đề xuất cách giám sát Pod Security Restricted để ngăn hostPath/socket exposure.
12. Viết bản ghi incident report ngắn với decision/evidence, remediation và exception expiry.

### Rubric nghiệm thu

| Tiêu chí | Bằng chứng |
| --- | --- |
| Sự kiện chính xác | Không đánh đồng file open, read, stat và socket connect |
| Coverage | Đúng syscall/backend/container metadata, cả custom mounts |
| Secret protection | RBAC/ServiceAccount/Secret volumes được đánh giá |
| Docker socket | Nhận diện API capability, remapped socket và host blast radius |
| Positive tests | Synthetic fixture và fake-file read tạo expected detector results |
| Negative tests | Denied/read/stat không bị gọi nhầm successful access |
| Tuning | Exception scope hẹp, có owner/expiry/regression |
| IR | Containment, evidence, credential rotation, node/daemon review |
| Vận hành | Event drops, collector coverage, privacy và rollout |

### Câu hỏi tự kiểm tra

1. Lệnh openat thành công chứng minh điều gì, và chưa chứng minh điều gì?
2. Khi một process chỉ stat socket, có thể khẳng định đã điều khiển Docker daemon không?
3. Vì sao read-only bind mount không làm Unix socket API chỉ đọc?
4. Container có thể tiếp cận rootless Docker socket ở path nào khác?
5. Vì sao tên docker.sock có thể bị bỏ sót khi socket được mount dưới tên khác?
6. Một Pod đọc Secret volume có tạo Kubernetes API get secret của chính Pod đó không?
7. Khi ServiceAccount token được projected ở path custom, rule khớp default path còn đủ không?
8. Tại sao không nên log raw Secret value hoặc /proc/.../environ?
9. Khi eBPF agent không thấy open event trên gVisor, có thể kết luận app không đọc file không?
10. Vì sao phải theo dõi dropped events và enrichment coverage?
11. False-positive tuning theo chỉ tên process có rủi ro nào?
12. Nếu collector chưa được cài, Lab A/B đạt chức năng có thể ghi RUNTIME_DETECTION_PASS không?
13. Làm thế nào phân biệt Kubernetes API access với filesystem read?
14. Khi xuất hiện connect runtime socket thành công, cần kiểm những host/daemon logs gì?
15. Nếu token có thể đã được copy, chỉ xóa Pod có đủ thu hồi không?
16. Tại sao cần cả admission ngăn hostPath và runtime monitor phát hiện sử dụng?
17. Những hành vi nào cần điều tra thêm trước khi nâng alert lên confirmed compromise?
18. Tại sao hai node pool/runtimes khác nhau cần được kiểm coverage riêng?
19. Runtime rule không phát hiện một file dưới path custom thì cần cải thiện inventory nào?
20. Vì sao một alert có process UID, Pod UID, image digest, outcome và event time hữu ích hơn chỉ path text?

## 22. Checklist áp dụng cho hệ thống runtime monitoring

### Chuẩn bị

- [ ] Có threat model cho Secret/API token, cloud/registry credentials, Docker/CRI sockets và host paths.
- [ ] Có danh mục Pod volumes, mount source/target, ServiceAccount và expected process identities.
- [ ] CNI/runtime/node pool/gVisor/VM backend được inventory trước khi chọn event source.
- [ ] Agent Falco/Tetragon/audit được platform quản trị, version pin, image signature và quyền phù hợp.
- [ ] Kubernetes audit, Docker/CRI logs và CNI/DNS flows có sẵn cho correlation.

### Rule và detection

- [ ] Phân biệt open/read success, denied attempt, stat và Unix socket connect.
- [ ] Dùng path normalization, symlink/mount mapping và container ID khi có thể.
- [ ] Bao phủ rootless Docker, containerd/CRI-O và socket được mount tên khác.
- [ ] ServiceAccount projected tokens/custom mounts không chỉ dựa một path mặc định.
- [ ] Alert không ghi raw token, private key hoặc file contents.
- [ ] Không allowlist quá rộng theo process name/namespace.
- [ ] Exception có owner, image/workload identity, action, path, expiry và review.
- [ ] Metrics về event drops, agent availability, enrichment và latency được giám sát.

### Thử nghiệm

- [ ] Lab A JSONL: 9 expected IDs và 3 non-alerts đúng.
- [ ] Lab A: denied attempt E08 được gắn nhãn riêng.
- [ ] Lab B: Docker chỉ mount fixture, process non-root, không socket thật.
- [ ] Lab C: Kubernetes ConfigMap giả, SA token automount false, PSA Restricted.
- [ ] Lab D: Unix socket server giả, không gọi Docker daemon.
- [ ] Có bằng chứng host/runtime collector ghi đúng syscall khi yêu cầu DETECTION_PASS.
- [ ] Chạy tests trên node pool/runtime mà production thực sự dùng.
- [ ] Nếu thiếu agent hoặc event, ghi DETECTION_UNVERIFIED/BLOCKED, không tô PASS.

### Vận hành và ứng phó

- [ ] Có owner/on-call và severity theo context, không chỉ path.
- [ ] Có runbook Docker socket, token theft, node compromise, credential rotation.
- [ ] Có RBAC/admission/NetworkPolicy/host hardening ngăn exposure ngay từ đầu.
- [ ] Alerts có Pod UID, container ID, image digest, event result và timestamps.
- [ ] Test được cập nhật sau khi đổi kernel/CRI/gVisor/agent/CSI/Secret injection.
- [ ] Incident evidence được bảo vệ và giữ theo retention policy.
- [ ] Không chuyển detection thành host enforcement nếu chưa canary, rollback, change approval.

## 23. Tài liệu đối chiếu và ghi nhớ

**Nguồn kỹ thuật chính thức để kiểm tra cú pháp theo đúng phiên bản:**

- Falco documentation — Rules: https://falco.org/docs/concepts/rules/
- Falco documentation — Supported Fields: https://falco.org/docs/reference/rules/supported-fields/
- Falco documentation — Event sources: https://falco.org/docs/concepts/event-sources/
- Tetragon documentation: https://tetragon.io/docs/
- Linux audit project: https://github.com/linux-audit/audit-userspace
- Kubernetes — Audit: https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/
- Kubernetes — Secrets: https://kubernetes.io/docs/concepts/configuration/secret/
- Kubernetes — Service Accounts: https://kubernetes.io/docs/concepts/security/service-accounts/
- Kubernetes — Pod Security Standards: https://kubernetes.io/docs/concepts/security/pod-security-standards/
- Kubernetes — Volumes and hostPath: https://kubernetes.io/docs/concepts/storage/volumes/
- Docker — Protect daemon socket: https://docs.docker.com/engine/security/protect-access/
- Docker — Bind mounts: https://docs.docker.com/engine/storage/bind-mounts/
- gVisor — Architecture and observability limitations: https://gvisor.dev/docs/

### Tóm tắt cần nhớ

- **Open/read, stat và socket connect khác nhau về mức bằng chứng.** Không gọi mọi path access là credential exfiltration.
- **Socket Docker/containerd là quyền API quản trị**, và mount read-only không tự ngăn kết nối/điều khiển.
- **Kubernetes Secret volume read không phải Kubernetes get secret API event.** Cần kết hợp syscall, PodSpec, RBAC, API audit và network flows.
- **Path detection phải biết mount namespace, source-target mapping, symlinks và socket rename**, không chỉ so chuỗi filename.
- **Falco/Tetragon/eBPF coverage phụ thuộc kernel, driver và runtime**; gVisor/VM có đường syscall khác native container.
- **Fixture offline chứng minh filter logic, container test chứng minh hành vi**, chỉ event thật đúng node/runtime mới chứng minh detection coverage.
- **Tuning có scope + expiry, giữ raw evidence khi phù hợp; không allowlist toàn namespace hoặc mọi shell process.**
- **Ngăn exposure trước, phát hiện khi sử dụng, xác minh impact bằng API/daemon/egress audit, rồi ứng phó có bằng chứng.**
