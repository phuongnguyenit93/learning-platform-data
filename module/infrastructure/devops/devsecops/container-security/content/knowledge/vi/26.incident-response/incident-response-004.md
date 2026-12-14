# Thu thập tiến trình, kết nối, thay đổi tệp và metadata

## 1. Bối cảnh: một container khả nghi có thể biến mất trước khi điều tra

Khi một container bị nghi xâm nhập, phản xạ thường gặp là **restart Pod, xóa container hoặc redeploy image sạch**. Những hành động này có thể khôi phục dịch vụ nhanh nhưng đồng thời xóa thông tin dễ mất: cây tiến trình, socket đang mở, kết nối mạng, file descriptor, dữ liệu trong writable layer, log container chưa đẩy đi và trạng thái tại thời điểm phát hiện. Ngược lại, để workload nghi bị chiếm quyền chạy vô hạn nhằm chờ thu thập bằng chứng cũng có thể khiến dữ liệu tiếp tục bị rò rỉ. Cần một quy trình **cân bằng containment, bảo toàn bằng chứng, tính toàn vẹn và tính sẵn sàng**.

Ví dụ sự cố:

- Một Pod ứng dụng web xuất hiện process lạ sau khi nhận request; kết nối ra ngoài tăng đột biến.
- Một container vốn bất biến có file mới dưới thư mục ghi tạm, hoặc executable trong writable layer bị thay.
- Một Deployment bị đổi image tag, service account, volume hoặc command ngoài cửa sổ phát hành.
- Process trong container truy cập Unix socket quản trị runtime hoặc tệp credentials được mount.
- Job ngắn hạn đã kết thúc trước khi on-call xem Pod; chỉ còn container termination metadata, logs trước restart và audit events.

**Bài “Thu thập tiến trình, kết nối, thay đổi tệp và metadata”** thuộc chương **Ứng phó sự cố** của module **DEVSECOPS_CONTAINER_SECURITY**. Đây là bước chuyển từ phát hiện runtime sang bảo toàn, phân tích và khôi phục. Những chứng cứ thu được phải được đối chiếu với image digest và provenance, Pod Security/RBAC, Linux privileges, Secrets, network policies, registry và runtime monitoring.

### Mục tiêu học tập

Sau khi hoàn thành bài, người học có thể:

1. Giải thích thứ tự thu thập bằng chứng **dễ mất (volatile) → bền hơn (persistent)** và tác động của thao tác điều tra.
2. Thu thập có kiểm soát thông tin **process/PID/PPID, command, UID/GID, container ID, Pod UID, thời điểm và trạng thái**.
3. Phân biệt **socket LISTEN/ESTABLISHED**, DNS/flow logs, network namespace, Unix socket và các hạn chế của ảnh chụp kết nối.
4. Kiểm tra thay đổi **container writable layer**, writable volumes, ConfigMap/Secret mounts và image digest baseline mà không đánh đồng chúng.
5. Lấy metadata Docker/Kubernetes theo **các field cần thiết**, tránh đưa secret vào báo cáo.
6. Dùng hash, manifest, đồng bộ thời gian UTC, chain of custody và quy trình chuyển giao bằng chứng.
7. Thực hành lab Docker và Kubernetes chỉ với tệp/connection giả, plus lab xác minh tính toàn vẹn chứng cứ offline.
8. Lập timeline, phân biệt observation với inference, triage và quyết định containment/rebuild/credential rotation.
9. Hiểu giới hạn forensics với distroless image, gVisor/VM sandbox, managed Kubernetes và vòng đời Pod ngắn.
10. Áp checklist nghiệm thu và runbook mà không làm mất dữ liệu ngoài mục đích.

**Phạm vi an toàn:** Lab chỉ dùng host/container và namespace test mà người học được phép quản trị; không thu thập private key, token, process environment, memory dump hoặc filesystem node thật. Không dùng privileged container, hostPath hay Docker/containerd socket từ trong Pod. Ví dụ có lệnh tạo/xóa container test, được đánh dấu rõ; không chạy trực tiếp trên production. Không tự cài agent node đặc quyền hoặc thay đổi logging/audit policies của cluster.

## 2. Mục tiêu điều tra và giới hạn chứng cứ

### 2.1. Bốn nhóm cần thu thập

| Nhóm | Cần biết | Nguồn khả dụng | Điều không thể kết luận chỉ từ một snapshot |
| --- | --- | --- | --- |
| **Tiến trình** | Process nào đang chạy, cha/con, UID, executable, args, start time, resource usage | Docker top, /proc khi được phép, host EDR/eBPF, application/runtime logs | Process chưa từng tồn tại nếu hiện không thấy |
| **Kết nối** | Endpoint/protocol/socket, listen/established, netns, flow time, bytes | ss hoặc /proc/net trong sandbox test, CNI flows, firewall/DNS logs, eBPF | Không có kết nối trước thời điểm snapshot |
| **Thay đổi tệp** | File nào được thêm/sửa/xóa, hash/mtime/owner, thuộc layer hay volume nào | Docker diff, approved volume snapshot, FIM/audit, image digest baseline | Một file đã bị đọc/exfiltrate chỉ vì mtime đổi |
| **Metadata** | Pod UID, owner, node, container ID, imageID, restart count, RuntimeClass, service account, volume refs, policy | Docker inspect chọn field, Kubernetes get JSONPath, audit/events | Config hợp lệ đồng nghĩa workload an toàn |

**Không được gộp “thấy file thay đổi” thành “malware đã sửa file”** nếu chưa phân biệt tác vụ hợp lệ, overlayfs semantics, image update, cấu hình ứng dụng và cơ chế mounts.

### 2.2. Cần phân biệt ba tầng trạng thái

~~~mermaid
flowchart LR
    A["Image đã build/ký và digest"] --> B["Container runtime instance"]
    B --> C["Process và filesystem writable"]
    K["Pod/Deployment spec tại API"] --> R["kubelet/CRI tạo sandbox"]
    R --> B
    V["PVC, emptyDir, projected volumes"] --> C
    MON["Runtime/network/API audit logs"] --> E["Incident evidence"]
    C --> E
    K --> E
    A --> E
~~~

- **Image:** Thành phần immutable theo digest tại registry, nhưng tag có thể di chuyển. Image signature/provenance xác nhận chuỗi phát hành chứ không ghi mọi thay đổi lúc runtime.
- **Container instance:** Có ID riêng, writable layer hoặc mount riêng, lifecycle và PID cụ thể. Redeploy/restart có thể tạo container mới với ID khác.
- **Kubernetes Pod:** Có UID, spec, node và các container statuses; một Deployment name có thể gắn với nhiều Pod UIDs theo thời gian.
- **Volumes:** PersistentVolumeClaim có thể sống qua Pod recreation; emptyDir tồn tại theo vòng đời Pod; ConfigMap/Secret projected volume được kubelet cập nhật theo cơ chế riêng.
- **Host/node:** Hệ thống tập trung bằng chứng, CNI, kubelet, CRI, kernel tracing và log collector cần được xử lý qua quyền platform/IR riêng.

### 2.3. Câu hỏi điều tra phải kiểm chứng được

Trước khi thu thập, đặt giả thuyết cụ thể, ví dụ:

1. Image đang chạy có đúng digest đã được approve không?
2. Process lạ bắt đầu sau request/rollout nào, có quan hệ cha/con và identity gì?
3. Có TCP/UDP/Unix socket nào bất thường ở đúng network namespace?
4. File nào phát sinh trong writable layer, file nào nằm ở volume được cấp quyền?
5. Một Pod đang chạy bằng ServiceAccount, capabilities, seccomp và runtime class nào?
6. Ai/sự kiện nào đã sửa Deployment/Secret/ConfigMap/RoleBinding?
7. Đường network nào xuất hiện trước/sau mốc file change?
8. Credential được mount/cấp cho workload có khả năng bị lộ không?
9. Khi không còn Pod hoặc container, evidence nào vẫn tồn tại ở central logs/audit/storage?
10. Mức tin cậy của mỗi quan sát là gì, và còn nguồn chứng cứ bù nào?

## 3. Ưu tiên bảo toàn dữ liệu dễ mất và containment

### 3.1. Thứ tự phụ thuộc mức độ khẩn cấp

| Độ biến động | Ví dụ | Cách xử lý ưu tiên |
| --- | --- | --- |
| **Rất dễ mất** | Process state, open FDs, socket connections, in-flight request | Nếu không làm tăng nguy cơ, lấy snapshot nhanh từ công cụ hiện hữu |
| **Dễ mất** | Pod/container status trước restart, Docker writable layer, ephemeral volume | Bảo toàn trước delete/recreate nếu khả thi và được IR cho phép |
| **Có vòng đời ngắn** | Kubernetes Events, container stdout logs, previous container logs, node journal | Chuyển đến hệ thống tập trung/đúng quyền ngay; kiểm retention |
| **Tương đối bền** | Deployment/Pod specs trong API, registry image digest, GitOps commits, CI provenance | Ghi revision/resourceVersion và truy vết thời gian |
| **Bền hơn nếu được bảo vệ** | Object storage immutable, registry signed artifact, central audit/SIEM, approved volume snapshot | Hash, ghi chuỗi bàn giao và bảo vệ truy cập |

Thứ tự này **không phải quy tắc chờ thu đủ rồi mới cô lập**. Khi đang có dấu hiệu exfiltration hoặc điều khiển daemon/node, responder phải thực hiện containment theo quy trình ngay hoặc song song với capture. Ghi rõ bằng chứng nào đã mất vì quyết định cô lập; an toàn hệ thống và giảm thiểu thiệt hại có thể được ưu tiên hơn độ đầy đủ pháp chứng.

### 3.2. Các thao tác có thể thay đổi chứng cứ

- **kubectl delete pod / rollout restart / docker rm:** Làm mất container instance, process tree, socket và writable layer không persistent.
- **kubectl exec / docker exec:** Tạo thêm process, FD, logs và có thể làm thay đổi filesystem; chỉ dùng trong lab hoặc khi IR cho phép.
- **kubectl debug / ephemeral container:** Thay đổi PodSpec/status và tạo workload mới; cần quyền admission riêng, không được coi là snapshot không xâm lấn.
- **Đọc file nhạy cảm:** Có thể ghi access logs, thay atime theo mount options và làm lộ nội dung vào terminal/ticket.
- **Copy/tar volume sống:** Có thể không nhất quán với writes đang diễn ra, chạm file metadata; cần snapshot/quiesce theo ứng dụng nếu muốn bảo đảm consistency.
- **Chạy tool trên node:** Có thể cần đặc quyền lớn, tiêu tốn tài nguyên, thay process state; dùng công cụ platform/IR được phê duyệt.
- **Thay đổi network policy:** Có thể ngắt kết nối đang cần quan sát, nhưng cũng là biện pháp containment quan trọng; phải ghi thời điểm và decision owner.

**Trong production, ưu tiên API/agent read-only có sẵn trước khi xem xét công cụ intrusive.** Kỹ thuật chụp memory, disk image hoặc forensic collection sâu thuộc quy trình IR nâng cao riêng, không dùng làm lab cấp quyền host.

### 3.3. Decision record tối thiểu

~~~text
Incident ID: IR-CONTAINER-004-DEMO
Detection time (UTC): 2026-12-01T09:00:00Z
Decision owner: on-call security / platform
Scope: namespace, Pod UID, container ID, node (nếu biết)
Risk: suspicious process + external connection
Action: snapshot metadata/logs and isolate egress
Evidence possible before containment: yes/no + reason
Action time (UTC): actual recorded time, not assumed
Tradeoff: which volatile evidence may be lost
Next checkpoint: image digest / SA RBAC / filesystem changes / audit
~~~

Các giá trị là placeholder. Không đưa token, passwords hay raw env vào record. Dùng đồng hồ UTC có nguồn đáng tin; nếu các node lệch thời gian, ghi offset/uncertainty thay vì tự sắp xếp events chắc chắn.

## 4. Ghi danh tính đúng: cluster, Pod UID, container ID và image digest

### 4.1. Không dùng chỉ tên Pod hoặc image tag

| Trường | Câu hỏi | Lưu ý |
| --- | --- | --- |
| **cluster/context** | Đang kiểm hệ thống nào? | Không gửi lệnh nhầm production khi tưởng là kind |
| **namespace** | Workload thuộc security boundary nào? | Tên namespace có thể được tái dùng |
| **Pod name và UID** | Pod instance nào? | UID phân biệt Pod cùng tên qua recreate |
| **ownerReferences** | Pod thuộc ReplicaSet/Job/DaemonSet nào? | Controller revision và ownership cần correlate |
| **nodeName** | Pod được schedule ở node nào? | Quan trọng cho CRI/CNI/eBPF coverage |
| **container name và containerID** | Instance nào của app/init/sidecar? | Restart tạo ID mới; không thay bằng name |
| **image ref và imageID** | Tag/digest khai báo và nội dung đã pull? | Kiểm manifest/index và runtime digest semantics |
| **restartCount/startedAt/lastState** | Vòng đời container ra sao? | Chỉ trạng thái hiện có, không thay central log history |
| **runtimeClassName** | Runtime được yêu cầu? | Phải kiểm CRI handler thực nếu cần |
| **serviceAccountName** | Identity K8s nào được gắn? | Không chứng minh token đã được đọc |
| **securityContext/volumes** | Quyền nào đã cấp? | Cần rà hostPath/Secret mounts và khả năng thay đổi |

**PodSpec là trạng thái đã được API chấp nhận**, không tự xác nhận process thực sự đã làm gì. Ngược lại, một event syscall không tự nói ai đã thay Deployment: cần Kubernetes audit/GitOps.

### 4.2. Giữ thông tin bản phát hành và chuẩn baseline

- Thu thập **image digest** (nếu có) thay vì chỉ **nginx:latest** hoặc **app:v1**.
- Tra GitOps commit, CI build ID, SBOM, signature/provenance verification result.
- So PodSpec hiện tại với manifest/version đã approved, chú ý mutation từ admission.
- Rà timestamps của rollout, image pull, container start và API changes.
- Kiểm registry audit nếu có image digest mới hoặc tag bị đổi.
- Không tự cho rằng một process lạ là của attacker nếu nó đã có trong image/release baseline.

## 5. Thu thập thông tin tiến trình mà không làm thay đổi hệ thống quá nhiều

### 5.1. Process snapshot cần những trường nào?

Một bản ghi tối thiểu cho mỗi process:

~~~text
UTC timestamp
Host/node + container ID + Pod UID
PID in observed namespace, PPID, executable, name
UID/GID, start time, state, CPU/memory context if captured
Command line (redacted; may contain secrets)
Parent/child lineage and related process event IDs
Runtime/collector version and provenance of observation
Known limitations: process already exited? PID namespace visibility? dropped events?
~~~

**PID trong container và PID của host có thể khác nhau**. PID cũng có thể được tái sử dụng sau khi process thoát. Một row chỉ có PID=1234 không đủ kết luận nó là cùng process qua các timestamp; cần process start time, container ID và nguồn telemetry.

### 5.2. Nguồn thu thập theo mức xâm lấn

| Nguồn | Hành động | Mức can thiệp / giới hạn |
| --- | --- | --- |
| **Docker top** | Xem processes của container từ daemon | Không cần chạy shell mới bên trong container, vẫn qua daemon API |
| **Docker inspect** | Lấy PID host, state, container ID | Snapshot trạng thái, không có process history |
| **Falco/Tetragon/EDR logs** | Lịch sử exec/process tree | Chỉ đáng tin theo coverage và event drops đã kiểm |
| **Kubernetes/CRI metadata** | Lấy container statuses, node và runtime | Kubernetes API không có lệnh process-list native cho container |
| **/proc** từ inside container | PID, comm, status, fd, net | Cần exec/intrusive và quyền tương ứng; distroless có thể thiếu tools |
| **kubectl debug/ephemeral container** | Bổ sung công cụ quan sát | Mutates Pod và ranh giới quyền; cần phê duyệt riêng |
| **Node tooling được IR quản trị** | Nhìn host PID/netns và cgroup | Quyền host rất cao; không làm tùy tiện |

### 5.3. Ý nghĩa của command line

Trường **cmdline/args** rất hữu ích khi phát hiện shell bất thường, script interpreter hoặc thay đổi entrypoint, nhưng có thể chứa:

- Password hoặc token truyền nhầm qua flags;
- User/customer identifiers hoặc đường nội bộ;
- Query/URL có bearer token;
- Data được process tự đặt trong argv.

Cần **redact có chủ đích** trước khi lưu ra dashboard/ticket. Không xuất nguyên **/proc/*/environ**, shell history hoặc dump memory làm thao tác kiểm tra thông thường.

### 5.4. Liên kết process tree với sự kiện khác

Một event process cần correlate với:

1. **Image digest**: executable có nằm trong release hợp lệ không?
2. **Process parent**: app server, shell từ exec, cron-like job hay sidecar?
3. **Command/event time**: sau request, rollout, user exec hay credential read?
4. **UID/GID/capabilities**: least privilege có hiệu lực không?
5. **Open file/socket**: có chạm secret, config hay control socket?
6. **Network egress**: process có mở kết nối ngoài baseline không?
7. **Kubernetes audit**: có kubectl exec/ephemeral container được admin chủ động thêm vào không?

**Thiếu process hiện tại không chứng minh process chưa từng tồn tại.** Short-lived process có thể thoát trước snapshot; cần exec history và central event logs nếu đã cấu hình.

## 6. Thu thập kết nối mạng và Unix sockets

### 6.1. Phân biệt LISTEN, ESTABLISHED và lịch sử flow

~~~mermaid
flowchart TD
    S["Socket/network telemetry"] --> L["LISTEN: endpoint đang chờ"]
    S --> E["ESTABLISHED: TCP hiện có"]
    S --> U["UDP socket / datagrams"]
    S --> X["Unix domain socket IPC"]
    L --> C["Join netns + PID + Pod/container"]
    E --> C
    U --> C
    X --> C
    C --> F["CNI/firewall/DNS/flow/API audit timeline"]
~~~

**LISTEN** cho biết process hoặc service lắng nghe tại một endpoint, không có nghĩa client ngoài đã truy cập. **ESTABLISHED** ở snapshot cho biết TCP connection tại thời điểm đó, không phải tất cả kết nối trước đó. **UDP** không có trạng thái kết nối giống TCP; telemetry gửi/nhận datagrams có thể cần nguồn riêng. **Unix socket** có thể là socket Docker/containerd/SSH agent hoặc socket ứng dụng nội bộ; ý nghĩa phụ thuộc service phía sau.

### 6.2. Địa chỉ theo namespace

- Container có network namespace riêng; **127.0.0.1 trong container** không nhất thiết là host.
- Các containers cùng Kubernetes Pod thường chia sẻ Pod network namespace, nhưng không đồng nghĩa cùng process namespace.
- HostNetwork Pod, CNI dataplane, overlay/encapsulation, Service NAT và proxy có thể làm địa chỉ ở host khác với địa chỉ process nhìn thấy.
- Docker bridge, rootless network backend, Desktop VM hoặc remote daemon có behavior riêng.
- NetworkPolicy và service mesh có thể thay đường gói tin; cần flow logs theo topology thật.

**Đừng dựa duy nhất vào lệnh ss chạy trên host rồi kết luận socket đó thuộc process của Pod nào.** Cần netns, cgroup, container ID/Pod UID và CNI/CRI mapping.

### 6.3. Nguồn kết nối có thể thu

| Nguồn | Thông tin | Hạn chế |
| --- | --- | --- |
| **ss -tunap/-xap** ở đúng namespace và quyền | TCP/UDP/Unix socket, port, process nếu kernel cho phép | Snapshot, process mapping có thể thiếu, command có thể nhạy cảm |
| **/proc/net/tcp, /proc/net/udp** | Raw socket table của network namespace | Hex address/state, chưa gắn process chắc chắn |
| **Falco/Tetragon/EDR** | connect/accept/send/recv events | Kernel/runtime coverage, dropped events |
| **CNI/Hubble/flow telemetry** | Pod-to-Pod/egress, policy verdict | Không trực tiếp chứng minh process đọc file |
| **DNS logs** | Domain queried/resolved | Không phải bằng chứng đã giao tiếp thành công |
| **Service mesh/access logs** | HTTP/gRPC destination/status, mTLS identity | Chỉ bao phủ traffic qua proxy |
| **Firewall/conntrack** | Flows/translation theo thời điểm | Có thể trôi nhanh, không luôn biết process |
| **Docker inspect NetworkSettings** | IP/network attachments, ports | Không có lịch sử TCP connections |

Đối với điều tra **Docker socket**: một Unix socket file được mount read-only **vẫn có thể được kết nối** khi permissions cho phép. Sự kiện connect chỉ chứng minh kết nối (hoặc nỗ lực) tới API endpoint; cần daemon audit để biết thao tác nào đã được yêu cầu/thực thi.

### 6.4. Không dùng lệnh tạo kết nối mới để giả làm snapshot

Một lệnh **curl** tự tạo traffic và có thể làm thay đổi hệ thống. Trên production, dùng flow logs hiện có và snapshot khi được IR phê duyệt; nếu phải kiểm network active, ghi rõ đó là **test traffic**, không trộn vào timeline hành vi nghi ngờ.

Trong lab, chủ động tạo **kết nối loopback giữa các process test** để phân biệt LISTEN và request, không cần egress Internet hay quét port.

## 7. Thu thập thay đổi tệp: writable layer, mount và image baseline

### 7.1. Docker diff cho biết gì?

Docker có lệnh **docker diff CONTAINER** để liệt kê khác biệt của filesystem layer có thể ghi của container so với image baseline theo khả năng engine. Các ký hiệu thường gặp:

| Ký hiệu | Nghĩa | Ví dụ |
| --- | --- | --- |
| **A** | Added | Tệp mới tạo trong writable layer |
| **C** | Changed | Tệp/metadata thay đổi |
| **D** | Deleted | Tệp trong image bị whiteout/ẩn ở writable layer |

Ví dụ kết quả minh họa:

~~~text
A /tmp/ir-demo-004.txt
C /var/cache/app
D /etc/example-old.conf
~~~

**Cảnh báo:** Đây chỉ là output minh họa. **docker diff không phải công cụ so sánh mọi mounted volume hoặc PVC**. Data trên bind mounts, named volumes hoặc một số filesystem external thường **không** được phản ánh như thay đổi writable image layer. Đây không phải snapshot pháp chứng không thể sửa đổi. Một file A có thể do ứng dụng tạo hợp lệ, không mặc nhiên là malware.

### 7.2. Không nhầm các lớp filesystem

~~~mermaid
flowchart TD
    IMG["OCI image layers / digest baseline"] --> ROOT["Container merged rootfs"]
    UPPER["Container writable layer"] --> ROOT
    BIND["Bind mount từ host"] --> ROOT
    VOL["Named volume / PVC / emptyDir"] --> ROOT
    PRJ["ConfigMap/Secret projected volume"] --> ROOT
    ROOT --> EVID["Quan sát file changes cần xác định nguồn"]
~~~

- **Image:** Dùng digest và release manifest đã xác minh để biết nội dung dự kiến. Image pull/tag không ghi nhận được mọi runtime write.
- **Writable layer:** Dữ liệu theo instance container, mất khi instance bị xóa (tùy runtime lifecycle).
- **Bind/named volumes:** Có vòng đời và owner riêng; có thể tồn tại qua container recreate.
- **PVC:** Bản chất lưu trữ thuộc CSI/StorageClass; snapshot cần đủ quyền, có thể không crash-consistent cho app.
- **emptyDir:** Gắn với vòng đời **Pod**; không giống PVC và có thể mất khi Pod bị xóa.
- **ConfigMap/Secret projected volume:** Cơ chế cập nhật/atomic symlink của kubelet có thể làm inode/mtime khác; không mặc định đây là hành vi độc hại.

### 7.3. Metadata của file cần thu

| Trường | Mục đích |
| --- | --- |
| **Canonical path và mount source** | Biết file ở image layer, volume hay hostPath |
| **Type/mode/UID/GID/ACL** | Ai có thể đọc/ghi, quyền đã thay chưa |
| **Size, mtime, ctime, inode** | Dấu thay đổi và định danh file trong FS tương ứng |
| **atime** | Có thể hỗ trợ suy luận đọc tùy mount options, nhưng dễ sai |
| **Content hash (SHA-256)** | Kiểm tính toàn vẹn bytes trong snapshot |
| **Image digest và volume snapshot ID** | Baseline để đối chiếu |
| **Timestamp + tool/collector + scope** | Truy vết cách thu bằng chứng |
| **Symlink/overlayfs/CSI semantics** | Tránh hiểu sai inode/path/time |

**ctime trong Unix không có nghĩa chuẩn “creation time”.** Nó chủ yếu ghi thay đổi inode/status metadata, tùy filesystem. **mtime** không chứng minh ai là người sửa; **atime** có thể bị vô hiệu hóa/relatime, hoặc thay đổi do chính hoạt động điều tra. Hash cho biết bytes của một bản chụp, không xác định ai đã tạo bytes đó.

### 7.4. Trường hợp file đã bị xóa

Khi file bị xóa, vẫn có thể có:

- Docker diff ký hiệu **D** nếu thuộc vùng writable layer được engine hỗ trợ;
- Central file integrity/audit logs;
- Open FD tới inode đã unlink nếu process còn giữ và monitoring có quyền truy xuất;
- Snapshot/backup của volume;
- Image baseline hoặc Git artifact.

**Không tự thực hiện data carving hoặc đọc disk node trực tiếp** trong lab/cluster. Forensic disk acquisition yêu cầu quyền và quy trình IR riêng, có thể làm ngừng workload và ảnh hưởng tenants khác.

### 7.5. Hash không bảo đảm source sạch

SHA-256 của một file được thu chứng minh khả năng **so lại bytes của bản được thu**; nó không chứng minh file gốc không bị thay trước lúc capture. Cần kết hợp baseline đã ký, registry attestations, audit logs, chain of custody và storage bất biến. Không đặt hash vào log rồi gọi đó là “chữ ký số” hoặc “provenance”.

## 8. Thu metadata Docker với trường tối thiểu

### 8.1. Hệ thống Docker nào đang được dùng?

Docker CLI có thể trỏ đến local daemon, remote daemon hoặc Docker Desktop VM. Trước khi thu:

~~~bash
# Trên host Docker TEST được phép hoặc trong quy trình IR đã phê duyệt.
docker context show
docker version
~~~

**Không dùng context vừa nhận từ cấu hình lạ để chạy lệnh destructive.** Quyền vào Docker daemon/rootful socket thường tương đương quyền quản trị host lớn; responder phải được ủy quyền và kết quả có thể chứa thông tin nhạy cảm về paths, volumes và môi trường.

### 8.2. Field-level snapshots

~~~bash
# CONTAINER là tên hoặc ID do người học/IR sở hữu.
docker inspect CONTAINER \
  --format 'id={{.Id}} name={{.Name}} image_ref={{.Config.Image}} image_id={{.Image}}'

docker inspect CONTAINER \
  --format 'started={{.State.StartedAt}} running={{.State.Running}} host_pid={{.State.Pid}}'

docker inspect CONTAINER \
  --format 'user={{.Config.User}} privileged={{.HostConfig.Privileged}} netmode={{.HostConfig.NetworkMode}}'

docker inspect CONTAINER \
  --format '{{json .Mounts}}'

docker inspect CONTAINER \
  --format '{{json .NetworkSettings.Networks}}'

docker top CONTAINER
docker diff CONTAINER
docker logs --timestamps --tail 100 CONTAINER
~~~

Các lệnh là **ví dụ quan sát**, cần thay **CONTAINER** bằng tài nguyên được phép. **docker inspect full JSON** còn có thể chứa plaintext env/labels/paths/secret refs; do đó ví dụ chủ ý chọn các trường. Ngay cả **docker top** hoặc logs cũng có thể chứa token trong argv/output; không đẩy raw output vào ticket không bảo vệ.

### 8.3. Metadata image cần đối chiếu

- **Config.Image** trong container có thể là tag/reference người dùng khai báo.
- **Image** trong container inspect thường là image ID phía engine, không phải lúc nào đồng nhất với **OCI manifest digest từ registry**.
- **RepoDigests** từ image metadata (nếu có) giúp tra tham chiếu registry nhưng cần hiểu multi-platform index/manifest.
- **ImageID** của Kubernetes containerStatuses cũng có thể được trình bày theo định dạng runtime cụ thể.
- **Chữ ký và provenance** phải verify trên **đúng subject digest** đã triển khai, không giả định ký tag là đủ.

Trong incident report, lưu riêng **image_ref**, **runtime image ID**, **registry manifest/index digest** đã xác minh và nơi lấy từng trường. Không đổi tên chúng thành một biến chung **image_digest** nếu thuật toán/đối tượng khác nhau.

## 9. Thu metadata Kubernetes an toàn theo field-level selectors

### 9.1. Vì sao không dump mọi thứ?

Một file **kubectl get pod -o yaml/json** có thể chứa:

- Literal environment variables, command args hoặc annotations có dữ liệu nhạy cảm do ứng dụng khai báo;
- Đường mount volume, Secret references, imagePullSecrets;
- Internal IPs, cloud identifiers hoặc tên tài nguyên nội bộ;
- Dấu vết debug/incident annotations không nên chia sẻ rộng.

**Đọc PodSpec có quyền là cần thiết nhưng không có nghĩa xuất tất cả vào log công khai.** Trong bài, ưu tiên **JSONPath/custom-columns** chỉ lấy metadata ít nhạy cảm. Khi phải lưu object đầy đủ để bảo toàn chứng cứ, cần kho IR có encryption, RBAC và redaction trước khi chia sẻ.

### 9.2. Các lệnh API read-only

~~~bash
# Kiểm context/cluster trước khi thu; không dùng lệnh chỉnh resource.
kubectl config current-context
kubectl cluster-info

# Thay namespace/pod bằng workload được phân quyền.
kubectl -n YOUR_NAMESPACE get pod YOUR_POD \
  -o jsonpath='{.metadata.name}{"\n"}{.metadata.uid}{"\n"}{.metadata.resourceVersion}{"\n"}'

kubectl -n YOUR_NAMESPACE get pod YOUR_POD \
  -o jsonpath='{.spec.nodeName}{"\n"}{.spec.serviceAccountName}{"\n"}{.spec.runtimeClassName}{"\n"}'

kubectl -n YOUR_NAMESPACE get pod YOUR_POD \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{"\t"}{.containerID}{"\t"}{.imageID}{"\t"}{.restartCount}{"\n"}{end}'

kubectl -n YOUR_NAMESPACE get pod YOUR_POD \
  -o jsonpath='{range .status.initContainerStatuses[*]}{.name}{"\t"}{.containerID}{"\t"}{.imageID}{"\t"}{.restartCount}{"\n"}{end}'
~~~

Các JSONPath trả rỗng khi field chưa có; ví dụ **runtimeClassName** có thể thiếu khi dùng runtime mặc định. Không suy ra runtime là **runc** chỉ từ field rỗng; cần node/CRI config nếu điều đó ảnh hưởng kết luận.

### 9.3. Trạng thái, Events và logs

~~~bash
kubectl -n YOUR_NAMESPACE get pod YOUR_POD -o wide

kubectl -n YOUR_NAMESPACE get events \
  --field-selector involvedObject.name=YOUR_POD \
  --sort-by=.metadata.creationTimestamp

kubectl -n YOUR_NAMESPACE logs pod/YOUR_POD \
  -c YOUR_CONTAINER --timestamps --tail=100

# Chỉ nếu container đã restart và previous log còn tồn tại:
kubectl -n YOUR_NAMESPACE logs pod/YOUR_POD \
  -c YOUR_CONTAINER --previous --timestamps --tail=100
~~~

**Kubernetes Events có TTL/retention ngắn và không phải nguồn audit bất biến.** **kubectl logs --previous** chỉ lấy log của previous terminated container nếu kubelet/runtime còn giữ; không có nghĩa sẽ lấy được lịch sử của mọi lần restart. Container stdout/stderr cũng có thể bị log rotation hoặc log collector mất kết nối.

**Không tự in toàn bộ logs production vào chat.** Logs có thể chứa credential, PII, authorization headers hoặc payload của khách hàng. Thu theo quy trình IR, lọc thời gian/khối lượng và bảo vệ đầu ra.

### 9.4. Các nguồn phục vụ dựng timeline

1. Pod creation/updates, ownerReferences, resourceVersion và deployment history.
2. Kubernetes API audit (nếu được bật): actor, verb, resource, result và timestamp.
3. Admission policy decision, Sigstore/image verification, Pod Security events.
4. Container runtime/CRI/kubelet lifecycle logs.
5. CNI flow/DNS, cloud provider audit và ingress gateway/access logs.
6. GitOps/CI changes, registry push/tag/signature/provenance records.
7. Volume snapshot/backup và file integrity events.

Một **resourceVersion** không phải timestamp/sequence toàn cục dùng so giữa mọi resource; kết hợp **event timestamps và audit records**, ghi lại nguồn, timezone và uncertainty.

## 10. Quy trình chain of custody cho chứng cứ số

### 10.1. Thu thập có kiểm soát

Mỗi collection action nên có:

~~~text
Case: IR-CONTAINER-004
Collector/owner: role approved by response team
Time collected: UTC ISO 8601 with source clock
System: cluster/context, namespace, Pod UID, node, container ID
Evidence type: process | sockets | filesystem | metadata | logs
Method/tool/version: exact read-only command or approved collector
Source scope: fields/files, start/end timestamps
Permissions: approved read access, no privileged debug by default
Output: protected evidence object path or ID
Hash: SHA-256 of collected bytes, verified after transfer
Redaction: note whether content is raw/protected or sanitized derivative
Impact on source: none known | exec created process | containment performed
Custody: person/service and timestamp for each transfer
Gaps: missing logs, dropped events, node clock skew, Pod already terminated
~~~

Nếu có hai bản **raw restricted** và **redacted analytic copy**, tính hash độc lập và ghi quan hệ nguồn → bản dẫn xuất. Không lấy hash của bản redacted để thay thế hash bản raw.

### 10.2. SHA-256 và bằng chứng tính toàn vẹn

Ví dụ với một thư mục chứng cứ **chỉ chứa dữ liệu lab**:

~~~bash
# Chạy trong thư mục EVIDENCE_TEST được kiểm tra trước.
sha256sum processes.txt network.txt changes.txt metadata.txt \
  > evidence.sha256

sha256sum -c evidence.sha256
~~~

**Kỳ vọng:** Các dòng đều **OK** nếu file không đổi. Nhưng một attacker có quyền sửa cả file lẫn checksum manifest có thể cập nhật hash tương ứng; cần lưu manifest trong kho IR **bảo vệ quyền ghi/immutable retention**, thời gian xác thực và audit. Hash không chứng minh ai đã tạo file hoặc nguồn đã trung thực trước thời điểm thu.

### 10.3. Đồng bộ thời gian và uncertainty

- Log Kubernetes API server, node, daemon, CNI, CI và registry có thể có clock skew.
- UTC với timestamp đầy đủ, timezone offset và đơn vị nanosecond/millisecond rõ ràng sẽ giảm nhầm lẫn.
- Khi timestamp thiếu timezone hoặc độ chính xác, đánh dấu **UNKNOWN OFFSET** thay vì suy đoán.
- **Ingest time** khác **event time**; collector có thể gửi event chậm.
- Sự kiện **kubectl exec của responder** cũng cần ghi vào timeline để không nhầm với process của attacker.

**Một timeline đúng không chỉ là sắp xếp một cột timestamp.** Nó phải có source, context, confidence và khoảng sai số.

## 11. Phân biệt thu thập read-only với thao tác intrusive

| Hành động | Tính chất | Khuyến nghị |
| --- | --- | --- |
| Get Pod/container metadata theo field | Read-only API | Ưu tiên đầu |
| Đọc central audit/CNI/Falco/EDR logs | Read-only theo quyền | Ưu tiên đầu, hạn secrets |
| Docker top/inspect/diff | Quan sát qua daemon API | Dùng khi được ủy quyền và container còn sống |
| kubectl logs/--previous | Đọc container stdout/stderr | Dùng sớm, kiểm retention/redaction |
| docker exec/kubectl exec để chạy ps/ss/hash | Tạo process mới và có thể thay trạng thái | **Chỉ lab hoặc IR phê duyệt**, đánh dấu tác động |
| kubectl debug/ephemeral container | Thay PodSpec và thêm container | Hạn chế, không coi là zero-impact |
| CSI snapshot/PVC clone | Có thể bảo toàn volume lâu hơn | Platform/storage admin, kiểm consistency |
| Node root shell, disk image, memory capture | Quyền rộng, nhiều dữ liệu nhạy cảm | Đường chuyên trách IR, không lab ở cluster chung |
| Delete/recreate container/Pod | Mất bằng chứng dễ mất | Chỉ sau decision record/containment cần thiết |

**Điều tra có thể cần can thiệp**, nhưng phải phân biệt hành động của responder với hành vi nghi ngờ. Không đánh dấu node/Pod “sạch” chỉ vì một lệnh **ps** không thấy process khi nó đã thoát hoặc bị restart.


## 12. Lab A — Docker: tái hiện tiến trình, loopback, writable layer và metadata

### 12.1. Mục tiêu và điều kiện

Lab Docker này dùng **một container được tạo riêng**, lắng nghe HTTP **chỉ trên loopback**, tạo **một file giả dưới /tmp** và thu các bằng chứng khác nhau. Nó không quét mạng, không dùng Docker socket trong container, không truy cập credentials, không mount home và không có traffic Internet.

**Điều kiện:**

- Host Docker Engine hoặc Docker Desktop **test** mà bạn được phép chạy Docker CLI, shell Bash, **sha256sum**.
- Image **python:3.12-alpine** đã được team cho phép; đây là tag minh họa, production cần pin digest + verify chữ ký.
- Tên container **ir-docker-lab-004** chưa tồn tại; nếu đã có resource của người khác, **không xóa/ghi đè**, hãy chọn tên khác và sửa nhất quán các lệnh.
- Máy/daemon còn đủ tài nguyên cho một Python HTTP server nhỏ.
- Không chạy lab trên Docker host dùng cho production workload.

**Chủ ý quan trọng:** Container lab **không bật --read-only** để có một writable image layer quan sát bằng Docker diff. Đây là cấu hình test được cách ly bằng network none, UID non-root, capability drop và resource limits; **không phải khuyến nghị cho application production**. Production nên dùng read-only root filesystem với writable volumes phù hợp, và cần công cụ thu volume riêng.

### 12.2. Preflight context và thư mục bằng chứng lab

~~~bash
set -eu

docker context show
docker version

LAB_D="$(mktemp -d)"
chmod 700 "$LAB_D"

printf 'Evidence folder (lab only): %s\n' "$LAB_D"

# Kiểm tra tên riêng trước khi tạo; nếu tồn tại, không overwrite.
docker ps -a --filter 'name=^/ir-docker-lab-004$' \
  --format '{{.Names}}'
~~~

**Kỳ vọng:** Dòng tên container trống trước khi tạo. Nếu không trống, dừng và chọn tên mới. Đường **LAB_D** là nơi thu **bằng chứng giả**, không dùng làm thư mục evidence production.

### 12.3. Khởi động server chỉ nghe loopback, không mở port trên host

~~~bash
docker run -d \
  --name ir-docker-lab-004 \
  --network none \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --pids-limit 64 \
  --memory 192m \
  --cpus 0.50 \
  python:3.12-alpine \
  python -B -m http.server 18080 \
    --bind 127.0.0.1 \
    --directory /tmp
~~~

**Kỳ vọng:** Container chạy server Python, chỉ bind **127.0.0.1:18080 bên trong namespace container**, không publish port hoặc có egress ra mạng ngoài nhờ **--network none**. Host không tự có HTTP service cổng 18080 từ ví dụ này.

Nếu Docker backend không hỗ trợ tùy chọn tài nguyên hoặc loopback với network none, dừng và ghi **BLOCKED_BY_RUNTIME**. Không đổi sang **--network host**, **--privileged** hoặc mount socket quản trị để ép PASS.

### 12.4. Thu process và metadata từ Docker daemon

~~~bash
docker inspect ir-docker-lab-004 \
  --format 'id={{.Id}} ref={{.Config.Image}} image_id={{.Image}} started={{.State.StartedAt}}' \
  > "$LAB_D/identity.txt"

docker inspect ir-docker-lab-004 \
  --format 'user={{.Config.User}} privileged={{.HostConfig.Privileged}} netmode={{.HostConfig.NetworkMode}} host_pid={{.State.Pid}}' \
  > "$LAB_D/runtime.txt"

docker top ir-docker-lab-004 > "$LAB_D/processes.txt"

docker inspect ir-docker-lab-004 \
  --format '{{json .NetworkSettings.Networks}}' \
  > "$LAB_D/network-attachments.json"

cat "$LAB_D/identity.txt"
cat "$LAB_D/runtime.txt"
~~~

**Kỳ vọng:** user **10001:10001**, privileged **false**, netmode **none**, container ID/image ID và process Python. **Docker top** đọc process thông qua Docker daemon, không tạo thêm một shell trong container. Command lines có thể chứa secret trong môi trường thật; lab không dùng secrets. Đừng tự động gửi toàn bộ **docker top** production sang ticket công khai.

### 12.5. Tạo một kết nối loopback có chủ đích

~~~bash
# Lab only: docker exec tạo thêm process và sẽ được ghi vào timeline.
docker exec ir-docker-lab-004 python -B -c '
from urllib.request import urlopen
with urlopen("http://127.0.0.1:18080/", timeout=3) as response:
    assert response.status == 200
print("PASS: loopback HTTP request 200")
'
~~~

**Kỳ vọng:** **PASS: loopback HTTP request 200**, và HTTP server ghi GET vào stdout/stderr. Nếu server chưa kịp start, có thể kiểm **docker logs** và thử lại trong môi trường test; không coi timeout là security alert.

**Dấu vết điều tra:** Đây là traffic do responder chủ động tạo. Phải ghi **test-generated** trong timeline, không phân loại như outbound kết nối của attacker.

### 12.6. Chụp snapshot netns qua /proc/net/tcp

~~~bash
docker exec ir-docker-lab-004 python -B -c '
from pathlib import Path
rows = Path("/proc/net/tcp").read_text().splitlines()[1:]
listeners = [
    row for row in rows
    if len(row.split()) > 3
    and ":46A0" in row.split()[1]
    and row.split()[3] == "0A"
]
for row in listeners:
    print(row)
assert listeners, "Expected listener port 18080 not found"
print("PASS: local TCP LISTEN observed")
' > "$LAB_D/network.txt"

cat "$LAB_D/network.txt"
~~~

**Giải thích:** **46A0** là cổng **18080** biểu diễn hex; **0A** là trạng thái TCP **LISTEN** trong cấu trúc **/proc/net/tcp** của Linux. Lệnh kiểm đường trong netns của container, không đụng network host. Nếu runtime che/biến đổi /proc hoặc server đã chết, điều tra environment và ghi **NOT_OBSERVED**, không kết luận “không có socket”.

**LISTEN không đồng nghĩa một client từ bên ngoài đã kết nối.** Kết nối client ở bước trước ngắn nên có thể không còn trong snapshot; logs/flow event mới giúp dựng lịch sử.

### 12.7. Tạo file thay đổi giả và kiểm docker diff

~~~bash
docker exec ir-docker-lab-004 python -B -c '
from pathlib import Path
p = Path("/tmp/ir-demo-004.txt")
p.write_text("SYNTHETIC_CHANGE_ONLY\n", encoding="utf-8")
assert p.read_text(encoding="utf-8") == "SYNTHETIC_CHANGE_ONLY\n"
print("PASS: fake file created in writable layer")
'

docker diff ir-docker-lab-004 > "$LAB_D/changes.txt"

cat "$LAB_D/changes.txt"

grep -F '/tmp/ir-demo-004.txt' "$LAB_D/changes.txt"
~~~

**Kỳ vọng:** Output Docker diff liệt kê file mới, thường dưới dạng **A /tmp/ir-demo-004.txt**. Đây là dấu thay đổi có chủ đích của responder, **không phải malware**. Vì image rootfs lab cho phép ghi, khác production rootfs read-only.

**Ranh giới:** Khi file nằm trên Docker bind mount/named volume hoặc Kubernetes PVC, **docker diff có thể không thấy thay đổi đó**; phải dùng snapshot/hash/volume monitoring theo đúng storage. Một file **A** trong Docker diff không chứng minh process nào đã tạo nếu không có process/file audit.

### 12.8. Thu logs, snapshot cuối và hash

~~~bash
docker logs --timestamps --tail 50 ir-docker-lab-004 \
  > "$LAB_D/logs.txt" 2>&1

(
  cd "$LAB_D"
  sha256sum identity.txt runtime.txt processes.txt \
    network-attachments.json network.txt changes.txt logs.txt \
    > evidence.sha256

  sha256sum -c evidence.sha256
)
~~~

**Kỳ vọng:** Mọi entry trong manifest **evidence.sha256** đều OK. Hash xác nhận các bản **đã thu** không đổi kể từ khi manifest được tạo; không xác minh nguồn đã sạch trước đó. Log HTTP request có thể có timestamp do Docker ghi, còn process snapshot và file snapshot có thời điểm thu riêng; đừng tự cho chúng cùng thời điểm.

### 12.9. Negative checks cấu hình bảo vệ

~~~bash
# Không cho network bên ngoài trong bài lab.
test "$(docker inspect ir-docker-lab-004 \
  --format '{{.HostConfig.NetworkMode}}')" = "none"

# Container test không privileged.
test "$(docker inspect ir-docker-lab-004 \
  --format '{{.HostConfig.Privileged}}')" = "false"

# Process UID/GID là danh tính non-root.
test "$(docker inspect ir-docker-lab-004 \
  --format '{{.Config.User}}')" = "10001:10001"

echo "PASS: isolated demo config"
~~~

**Kỳ vọng:** PASS. Không có socket Docker/CRI, kubeconfig hoặc cloud token được chủ động mount. Đây là **configuration validation**, không chứng minh một runtime/kernel hoàn toàn không thể bị khai thác.

### 12.10. Cleanup đúng container và giữ chứng cứ giả theo nhu cầu

~~~bash
# Chỉ khi container do lab tạo và không có dữ liệu người khác.
docker stop ir-docker-lab-004
docker rm ir-docker-lab-004

# Không dùng prune trên toàn Docker host.
printf 'Review lab evidence before optional cleanup: %s\n' "$LAB_D"
~~~

Giữ **LAB_D** nếu muốn thực hành timeline/hash tiếp theo. Không xóa một workload thật ngay sau thu evidence nếu chưa có quyết định containment/ownership; lệnh stop/rm ở đây chỉ áp dụng cho container test đã tạo.

### 12.11. Bảng nghiệm thu Docker

| Bằng chứng | Dự kiến | Phạm vi kết luận |
| --- | --- | --- |
| identity/runtime | ID/start time/nonroot/network none | Runtime config của container test |
| docker top | Process Python server | Process tồn tại lúc snapshot |
| network.txt | TCP LISTEN local 18080 | Listener đang hoạt động lúc snapshot |
| logs.txt | HTTP GET từ loopback test | Có request do lab tạo |
| changes.txt | File A dưới /tmp | Writable layer changed |
| evidence.sha256 | Tất cả OK | File chứng cứ lab chưa bị sửa sau khi hash |
| Không Docker/CRI socket mount | Không có path trong cấu hình test | Chỉ container lab không được cấp mount đó |
| stop/rm | Tài nguyên lab được dọn | Bằng chứng volatile sau đó không còn |

## 13. Lab B — Kubernetes: metadata, process, loopback và volume change

### 13.1. Tiền đề và quyền hạn

Lab này dùng **namespace test mới**, không yêu cầu quyền host/root, không mount Docker socket, không dùng kubeconfig trong Pod. Người học có quyền tạo namespace/ConfigMap/Pod và dùng **kubectl exec/logs** trong lab do mình quản lý. Với production, **kubectl exec tạo process và có thể làm thay đổi chứng cứ**, nên không được coi lệnh lab này là một collection technique không xâm lấn.

**Giả định:**

- Cluster test/staging có Kubernetes API, scheduler, CNI/CRI và image pull phù hợp.
- Image **python:3.12-alpine** được platform cho phép; production phải pin verified digest.
- Namespace **ir-collection-lab-004** chưa thuộc người khác; nếu tên đã tồn tại, dừng/chọn tên khác nhất quán.
- Pod Security Admission **Restricted** có thể được enforce trên namespace riêng.
- Nếu cài runtime sandbox như gVisor, cần kiểm tính tương thích /proc và filesystem riêng; không mặc định host eBPF thấy từng syscall của app.

### 13.2. Tạo namespace riêng và ConfigMap dữ liệu giả

~~~bash
# Chỉ trên cluster test được phép và namespace chưa tồn tại.
kubectl config current-context

kubectl create namespace ir-collection-lab-004

kubectl label namespace ir-collection-lab-004 \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted

kubectl -n ir-collection-lab-004 create configmap ir-baseline-004 \
  --from-literal=baseline.txt=REFERENCE-DEMO-ONLY

kubectl get namespace ir-collection-lab-004 --show-labels
~~~

ConfigMap chứa dữ liệu giả, không chứa token/password. Namespace được tạo mới chỉ cho bài lab; không thay policy của namespace production hoặc của team khác.

### 13.3. PodSpec an toàn: không root, không token và filesystem root chỉ đọc

Lưu thành **pod-ir-collection-004.yaml** ở thư mục riêng của người học:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: ir-pod-004
  namespace: ir-collection-lab-004
  labels:
    app: forensic-demo
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: python:3.12-alpine
      command:
        - python
        - -B
        - -m
        - http.server
        - "18080"
        - --bind
        - 127.0.0.1
        - --directory
        - /work
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
      resources:
        requests:
          cpu: 20m
          memory: 32Mi
        limits:
          cpu: 250m
          memory: 192Mi
      volumeMounts:
        - name: work
          mountPath: /work
        - name: reference
          mountPath: /reference
          readOnly: true
  volumes:
    - name: work
      emptyDir:
        sizeLimit: 16Mi
    - name: reference
      configMap:
        name: ir-baseline-004
        defaultMode: 0444
~~~

**Ý nghĩa:**

- Rootfs chỉ đọc, **emptyDir /work** là nơi ghi tạm có scope riêng; **fsGroup** hỗ trợ quyền file trên volume theo hỗ trợ của kubelet/driver.
- **/reference** là ConfigMap read-only, không phải Kubernetes Secret.
- Server chỉ nghe loopback **127.0.0.1:18080 của Pod network namespace**, không tạo Service hoặc Ingress.
- Không cấp ServiceAccount token tự động; app không cần gọi API server.
- **Python -B** hạn chế viết bytecode cache vào read-only rootfs trong demo.
- Nếu Pod không chạy do permissions/CSI/runtime policy, điều tra tương thích, không mở privileged hoặc hostPath.

### 13.4. Validation trước và sau khi tạo Pod

~~~bash
kubectl apply --dry-run=server -f pod-ir-collection-004.yaml

kubectl apply -f pod-ir-collection-004.yaml

kubectl -n ir-collection-lab-004 wait \
  --for=condition=Ready pod/ir-pod-004 --timeout=120s

kubectl -n ir-collection-lab-004 get pod ir-pod-004 -o wide
~~~

**Kỳ vọng:** Server dry-run hợp lệ và Pod Ready khi platform tương thích. **Server dry-run không tạo process hoặc socket**, chỉ kiểm API/admission. Pod Ready chứng minh container lifecycle/health cơ bản, không chứng minh dữ liệu đã được thu pháp chứng.

### 13.5. Thu metadata qua API trước khi exec

~~~bash
kubectl -n ir-collection-lab-004 get pod ir-pod-004 \
  -o jsonpath='{.metadata.uid}{"\n"}{.metadata.resourceVersion}{"\n"}'

kubectl -n ir-collection-lab-004 get pod ir-pod-004 \
  -o jsonpath='{.spec.nodeName}{"\n"}{.spec.serviceAccountName}{"\n"}'

kubectl -n ir-collection-lab-004 get pod ir-pod-004 \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{"\t"}{.containerID}{"\t"}{.imageID}{"\t"}{.restartCount}{"\n"}{end}'

kubectl -n ir-collection-lab-004 get events \
  --field-selector involvedObject.name=ir-pod-004 \
  --sort-by=.metadata.creationTimestamp
~~~

Ghi **Pod UID, node, container ID và imageID** trước khi tạo các process quan sát thêm bằng exec, vì đó là identity để correlate logs/trace/events. Nếu field còn trống do Pod chưa Running, đánh dấu unknown và thu lại sau, không tự bịa dữ liệu.

### 13.6. Lab-only: chụp thông tin process từ /proc

~~~bash
# Lab only; exec sẽ tạo thêm process quan sát bên trong Pod.
kubectl -n ir-collection-lab-004 exec ir-pod-004 -c app -- \
  sh -ec '
    echo "PID 1 executable:"
    cat /proc/1/comm
    echo "PID 1 status (safe selected metadata):"
    grep -E "^(Name|State|Pid|PPid|Uid|Gid):" /proc/1/status
  '
~~~

**Kỳ vọng:** PID 1 là Python server, UID/GID của process tương ứng giá trị cấu hình. Một số runtime dùng PID namespace/visibility khác và tool có thể thiếu; trong trường hợp này ghi giới hạn thay vì cài thêm tool privileged.

Không đọc **/proc/1/environ**, **/proc/*/mem** hoặc command line chứa secrets trong hệ thống thật. Các lệnh đó có thể làm rò dữ liệu và cần quy trình IR riêng.

### 13.7. Lab-only: kiểm connection loopback

~~~bash
kubectl -n ir-collection-lab-004 exec ir-pod-004 -c app -- \
  python -B -c '
from urllib.request import urlopen
with urlopen("http://127.0.0.1:18080/", timeout=3) as response:
    assert response.status == 200
print("PASS: test Pod loopback request 200")
'
~~~

**Kỳ vọng:** 200, server ghi log một HTTP GET. Đây là **test traffic do người học tạo**, không phải external egress.

Lấy socket snapshot nếu /proc được runtime hỗ trợ:

~~~bash
kubectl -n ir-collection-lab-004 exec ir-pod-004 -c app -- \
  python -B -c '
from pathlib import Path
rows = Path("/proc/net/tcp").read_text().splitlines()[1:]
matches = [
    row for row in rows
    if len(row.split()) > 3
    and ":46A0" in row.split()[1]
    and row.split()[3] == "0A"
]
for row in matches:
    print(row)
assert matches, "Expected loopback TCP LISTEN not observed"
print("PASS: Pod netns listener")
'
~~~

**Kỳ vọng:** Có LISTEN tại port 18080. Nếu Pod chạy sandbox runtime thay thế mà /proc không hiển thị như native, đánh dấu **RUNTIME_OBSERVABILITY_GAP** và dùng runtime/CNI telemetry được phê duyệt.

### 13.8. Lab-only: thay đổi file trên emptyDir và so hash

~~~bash
kubectl -n ir-collection-lab-004 exec ir-pod-004 -c app -- \
  sh -ec '
    echo "Baseline ConfigMap SHA-256:"
    sha256sum /reference/baseline.txt

    printf "%s\n" "FAKE_RUNTIME_FILE_CHANGE" > /work/change-004.txt

    echo "Runtime volume file SHA-256:"
    sha256sum /work/change-004.txt

    echo "Runtime volume file metadata:"
    ls -l /work/change-004.txt
    echo "PASS: synthetic change in emptyDir"
  '
~~~

**Kỳ vọng:** Có file **/work/change-004.txt**, hash của file giả và metadata file. Rootfs Pod vẫn read-only; file được tạo trên **emptyDir**, không nằm trong container writable image layer. Nếu **emptyDir** không writable do file permissions/runtime settings, kiểm fsGroup/volume behavior; không chạy as root và không đổi Pod thành privileged.

**Không có Kubernetes API chuẩn tương đương docker diff để so mọi file trong Pod.** Kubernetes metadata không tự liệt kê nội dung/changes của emptyDir/PVC. Cần filesystem inventory/snapshot/audit của runtime hoặc storage, theo quyền và tính nhất quán.

### 13.9. Negative tests: không chạm host/socket hoặc cấu hình ngoài quyền

~~~bash
kubectl -n ir-collection-lab-004 exec ir-pod-004 -c app -- \
  sh -ec '
    test ! -e /var/run/docker.sock
    test ! -e /run/containerd/containerd.sock
    test ! -e /host/etc/kubernetes/kubelet.conf

    if touch /reference/unauthorized-004 2>/dev/null; then
      echo "FAIL: readonly ConfigMap unexpectedly writable"
      exit 1
    fi

    echo "PASS: no runtime sockets/host paths; reference volume readonly"
  '
~~~

**Kỳ vọng:** PASS trong Pod mẫu. Đây là negative test về **cấp mount/quyền**, không phải bằng chứng toàn cluster không có Pod được mount socket. Nếu path bất ngờ tồn tại, **không đọc file đó**; dừng và kiểm PodSpec/CRI inventory.

### 13.10. Thu logs và Events sau khi test

~~~bash
kubectl -n ir-collection-lab-004 logs pod/ir-pod-004 \
  -c app --timestamps --tail=50

kubectl -n ir-collection-lab-004 get events \
  --field-selector involvedObject.name=ir-pod-004 \
  --sort-by=.metadata.creationTimestamp
~~~

**Kỳ vọng:** Log HTTP server có một request loopback do lab tạo. Process/connection snapshot thu tại các thời điểm khác nhau, nên timeline phải ghi rõ lúc **exec**, request và file write.

### 13.11. Cleanup namespace đúng quyền

~~~bash
# Trước khi xóa, kiểm namespace không chứa workload người khác.
kubectl -n ir-collection-lab-004 get pod,configmap

# Chỉ khi namespace thuộc riêng lab và không cần giữ state.
kubectl delete namespace ir-collection-lab-004
~~~

Xóa namespace sẽ xóa Pod và **emptyDir**, tức là **mất bằng chứng tạm**. Đây chỉ là cleanup test sau khi đã ghi kết quả. Trong incident thật, phải có decision record và strategy bảo toàn/containment trước khi xóa Pod.

### 13.12. Nghiệm thu Kubernetes

| Kiểm tra | Kỳ vọng | Phạm vi kết luận |
| --- | --- | --- |
| PSA Restricted + PodSpec | Non-root, no token, no hostPath | Prevention controls đúng cho Pod test |
| Pod UID/node/containerID/imageID | Có metadata xác thực | Correlation identity |
| PID 1 status | Python UID/GID 10001 | Process snapshot tại thời điểm exec |
| Loopback request | HTTP 200 và log | Hành vi test được tạo chủ đích |
| /proc/net/tcp | LISTEN 18080 nếu backend hỗ trợ | Socket snapshot, không phải flow history |
| /reference baseline | Hash và readonly | ConfigMap projection phục vụ baseline giả |
| /work/change-004.txt | Hash và file có mặt | emptyDir có runtime change |
| Runtime sockets absent | Ba đường mẫu không tồn tại | Không chứng minh mọi đường socket khác |
| Namespace cleanup | Tài nguyên lab được xóa | Volatile state đã mất có chủ ý |

## 14. Lab C — Hash, chain of custody và kiểm thử sai lệch trên dữ liệu giả

### 14.1. Tạo bộ chứng cứ offline

Lab này không cần Docker hoặc Kubernetes; chỉ cần Bash và **sha256sum** trên Linux/WSL. Tất cả dữ liệu đều là giả để thực hành phân biệt **capture time**, source, event, artifact và integrity.

~~~bash
set -eu

CASE_DIR="$(mktemp -d)"
TEST_DIR="$(mktemp -d)"
chmod 700 "$CASE_DIR" "$TEST_DIR"

cat > "$CASE_DIR/processes.txt" <<'TXT'
time_utc=2026-12-01T09:00:01Z source=synthetic pid=11 ppid=1 exe=python uid=10001
time_utc=2026-12-01T09:01:04Z source=synthetic pid=22 ppid=11 exe=worker uid=10001
TXT

cat > "$CASE_DIR/connections.txt" <<'TXT'
time_utc=2026-12-01T09:01:05Z source=synthetic netns=demo tcp=127.0.0.1:18080 state=LISTEN
TXT

cat > "$CASE_DIR/file-changes.txt" <<'TXT'
time_utc=2026-12-01T09:01:06Z source=synthetic action=A path=/tmp/fake-change-004.txt
TXT

cat > "$CASE_DIR/metadata.txt" <<'TXT'
case=IR-CONTAINER-004-SYNTHETIC
pod_uid=SIMULATED_POD_UID
container_id=SIMULATED_CONTAINER_ID
image_id=SIMULATED_IMAGE_ID
collector=student_lab
clock=UTC
TXT

(
  cd "$CASE_DIR"
  sha256sum processes.txt connections.txt file-changes.txt metadata.txt \
    > evidence.sha256
  sha256sum -c evidence.sha256
)
~~~

**Kỳ vọng:** Cả bốn file được xác minh **OK**. Bộ này không chứng minh một sự cố thật; nó chỉ tạo form chuẩn để học cách bảo toàn integrity và provenance của **bản thu**.

### 14.2. Negative test: thay một bản sao, không sửa chứng cứ gốc

~~~bash
cp "$CASE_DIR/processes.txt" "$TEST_DIR/"
cp "$CASE_DIR/connections.txt" "$TEST_DIR/"
cp "$CASE_DIR/file-changes.txt" "$TEST_DIR/"
cp "$CASE_DIR/metadata.txt" "$TEST_DIR/"
cp "$CASE_DIR/evidence.sha256" "$TEST_DIR/"

printf '%s\n' "SYNTHETIC_TAMPER" >> "$TEST_DIR/processes.txt"

(
  cd "$TEST_DIR"
  if sha256sum -c evidence.sha256 > /dev/null 2>&1; then
    echo "FAIL: modified evidence copy unexpectedly passed integrity check"
    exit 1
  else
    echo "PASS: modified copy rejected; original evidence untouched"
  fi
)

(
  cd "$CASE_DIR"
  sha256sum -c evidence.sha256
)
~~~

**Kỳ vọng:** Bản sao bị sửa **FAIL** integrity, bản gốc vẫn **OK**. Chỉ cần đổi một byte là SHA-256 của file sẽ khác với manifest cũ. **Không sửa luôn manifest của bản sao để ép PASS**; trong thực tế manifest phải được lưu trong kho có quyền ghi/retention bảo vệ.

### 14.3. Chứng cứ và dẫn xuất phân tích

Khi phân tích incident thật:

- Lưu **raw evidence** theo quyền hạn và retention, không thay đổi bản gốc.
- Dùng **working copy** để gắn nhãn, ghép timeline, redact dữ liệu nhạy cảm.
- Hash raw và dẫn xuất **riêng**, ghi rõ input hashes và tool/version chuyển đổi.
- Một event được sinh bởi responder phải gắn **investigator_action**, không trộn với event tấn công.
- Khi đầu ra có log nhạy cảm, bảo vệ kho và phân quyền; không công bố các file raw ra môi trường học tập.

### 14.4. Cleanup

~~~bash
printf 'Original synthetic case directory: %s\n' "$CASE_DIR"
printf 'Modified-copy directory: %s\n' "$TEST_DIR"
~~~

Sau khi kiểm đường và quyền sở hữu, người học có thể xóa **đúng hai thư mục tạm của lab**. Không dùng lệnh xóa recursive trên đường được tạo từ input chưa xác minh hoặc kho chứng cứ chung.

## 15. Lab D — Lập timeline từ dữ liệu giả và ghi mức độ chắc chắn

### 15.1. Dữ liệu ví dụ

~~~text
09:00:00Z  API audit: Pod UID P1 created from approved Deployment revision R1
09:00:01Z  CRI: container ID C1 starts; image ID I1; node N1
09:01:03Z  Process event: PID 22 spawned by PID 11 (collector observation)
09:01:04Z  Network event: connection attempt from process family to endpoint E
09:01:05Z  File event: /tmp/fake-change-004.txt created in writable layer
09:01:06Z  Container log: error/retry recorded by application
09:02:00Z  Security on-call collects metadata and starts containment
09:02:10Z  Pod restarted; container ID changes from C1 to C2
~~~

Toàn bộ là **timeline hư cấu**, không chứng minh sự cố có thật.

### 15.2. Các câu hỏi cần trả lời

1. **P1** là Pod UID; nếu Pod mới cùng tên nhưng UID P2, có còn cùng instance không?
2. **C1 → C2** có ảnh hưởng việc xem process tree và writable layer không?
3. Một network attempt có đủ chứng minh endpoint đã nhận dữ liệu không?
4. Event file create có chứng minh đã có malicious payload hoặc data exfil không?
5. PID 22 có thể là process của responder hoặc script hợp lệ không?
6. Có clock skew giữa API audit/CRI/agent và ứng dụng không?
7. Sự kiện trước **09:02:00Z** có thể đã biến mất sau restart không?
8. Quyết định containment là đúng, nhưng bằng chứng nào không còn thu được?
9. Phải dùng các nguồn nào để đối chiếu actor đã sửa Deployment/image?
10. Nếu event time thiếu timezone, nên ghi confidence thế nào?

### 15.3. Mẫu timeline chất lượng

| Event time UTC | Source | Identity | Observation | Confidence | Gap / next check |
| --- | --- | --- | --- | --- | --- |
| 09:00:00 | API audit | Pod P1, owner R1 | Pod created | High nếu audit reliable | Match change ticket |
| 09:00:01 | CRI | Container C1, node N1 | Container start | High | Verify image ref/digest |
| 09:01:03 | Runtime events | PID 22 parent PID 11 | New process | Medium–High theo drop metrics | Compare expected process tree |
| 09:01:04 | CNI/EDR | Connection E | Attempt/flow observed | Medium theo topology | Check destination and success |
| 09:01:05 | FIM/docker diff | Writable layer path | File added | Medium | Determine who wrote and hash |
| 09:02:00 | IR action | On-call | Containment started | High | Record actions and scope |
| 09:02:10 | Kubelet/CRI | C1 → C2 | Instance changed | High | Preserve prior logs if available |

**Confidence** chỉ là mô tả mức tin theo chất lượng nguồn; đừng tự tạo phần trăm chính xác không có phương pháp. Chứng cứ được thu sau sự cố có thể bị sửa/thiếu trước khi responder đến.


## 16. Khi container đã chết, Pod đã bị xóa hoặc node không còn sẵn sàng

### 16.1. Không cố tìm thứ không còn tồn tại

Nếu Pod đã bị xóa, việc chạy **kubectl exec** hoặc **kubectl logs --previous** trên tên cũ thường không thể khôi phục process/socket state của container đã mất. Nếu controller tạo Pod mới cùng tên, instance mới có **Pod UID khác**; event từ Pod trước phải ghép theo UID cũ và thời điểm, không chỉ name.

Ưu tiên những nguồn đã được lưu bên ngoài lifecycle của workload:

- **Central logging** của application/stdout và runtime/CRI/kubelet theo container ID cũ.
- **Kubernetes API audit** cho create/update/delete, exec, admission, ServiceAccount, RoleBinding và request actor.
- **CNI flow logs/EDR/Falco/Tetragon** đã xuất khỏi node, kèm Pod UID/container ID/time.
- **Registry/GitOps/CI provenance** để xác minh image và release đã chạy.
- **PV/PVC backups và VolumeSnapshots** đã tồn tại theo chính sách, nếu có.
- **Docker image registry và container metadata snapshots** đã được lưu; local container đã remove không bảo đảm còn writable layer.
- **Cloud provider audit** cho node/cluster IAM, storage, load balancer và egress.
- **Ticket/chat/monitoring changes** của on-call, nhưng cần đánh dấu như lời khai/ngữ cảnh chứ không thay raw system evidence.

**Không giả vờ có full forensic coverage nếu agent chưa bật hoặc retention đã hết.** Ghi chính xác missing source, thời điểm lỗ hổng và mức ảnh hưởng đến kết luận.

### 16.2. Container restart khác Pod recreation

| Tình huống | Có thể còn | Có thể mất |
| --- | --- | --- |
| Container process restart trong cùng Pod | Pod UID, PodSpec, một số logs previous, emptyDir | PID/socket state trước restart, writable layer của instance cũ |
| Pod bị xóa và controller tạo Pod mới | Deployment/ReplicaSet/Job, central logs/audit | Pod UID cũ không còn ở API, emptyDir cũ, live process |
| Docker container bị stop nhưng chưa rm | Inspect, Docker diff, logs tùy engine | Live socket/process state |
| Docker container bị rm | Registry image/baseline, central logs | Container inspect/diff/local logs và writable layer nếu chưa được lưu |
| Node bị thay/reprovision | API resources, central logs, backed-up volumes | Local node journals, runtime cache, local forensic traces |
| PVC reattached sang Pod khác | PVC dữ liệu tùy storage | Process/socket state; snapshot consistency không tự có |

Một số container runtimes giữ artifacts thêm một thời gian sau termination, nhưng không nên dựa vào cache tạm như retention policy. Với **Job/CronJob**, cấu hình TTL, garbage collection và log pipeline cần được thiết kế **trước sự cố**.

### 16.3. Không quên init container, sidecar và ephemeral containers

- **initContainers** có riêng status, imageID, logs và exit reason.
- **sidecar** có thể cùng Pod network/volumes nhưng process/permission khác; workload gồm nhiều containers cần gom đầy đủ.
- **ephemeralContainers** có thể được thêm để debug; đây là **sự kiện điều tra hoặc hoạt động admin**, không phải process mặc định của app.
- **kubectl exec** vào một container cụ thể không cho thấy mọi process của containers khác trong Pod nếu process namespace không được chia sẻ.
- Hệ thống hỗ trợ **Pod sandbox** và CNI riêng, nên socket/network hiện có cần map vào Pod UID và network namespace thực.

## 17. Quy trình ứng phó theo bốn loại phát hiện

### 17.1. Trường hợp A — Process lạ trong application container

**Tín hiệu:** Runtime detector báo **execve** của một executable không có trong baseline sau HTTP request. Process đã thoát trước khi responder dùng kubectl.

**Thu thập ưu tiên:**

1. Event nguồn, timestamp UTC, agent version, dropped-event metrics, process lineage.
2. Pod UID/container ID/node, imageID/digest, ServiceAccount và PodSpec security context.
3. Container stdout/central logs, ingress request metadata được phép, application traces.
4. CNI flow events từ cùng Pod và network identity trong khoảng thời gian nghi vấn.
5. File integrity events, writable-layer change logs/snapshot nếu có.
6. API audit xem có exec/debug/rollout của responder hoặc developer trùng thời điểm không.

**Phân tích:** Không thấy process trong snapshot sau đó **không** loại trừ detection trước đó. So process với app release, support scripts, cron/jobs và hành động điều tra. Nếu có bằng chứng code execution trái phép, thực hiện containment, vá entrypoint và rotate secrets có khả năng được process đọc.

### 17.2. Trường hợp B — Kết nối ngoài chính sách

**Tín hiệu:** CNI flow logs cho thấy Pod gửi kết nối ra một external endpoint không thuộc allowlist.

**Thu thập ưu tiên:**

- Pod UID, namespace, node, container image digest/owner.
- Flow start/end, source/destination IP/port, protocol, bytes, verdict và DNAT/SNAT metadata nếu có.
- DNS queries/resolutions theo khoảng thời gian; không kết luận domain là endpoint cuối chỉ từ DNS.
- Service mesh/ingress/application logs để biết request path và app identity.
- Process/socket/FD events nếu collector có hỗ trợ.
- NetworkPolicy, egress gateway/cloud security groups và chính sách runtime có hiệu lực khi event xảy ra.

**Đánh giá:** Một DNS lookup **không chứng minh** có kết nối; một TCP connection **không chứng minh** có secret exfil. Cần payload-independent evidence như request/auth logs, số bytes, endpoint reputation, correlation với credential read và endpoint/server audit. Nếu exfil đang tiếp diễn, containment không chờ đủ bằng chứng payload.

### 17.3. Trường hợp C — File thay đổi hoặc xuất hiện bất thường

**Tín hiệu:** FIM hoặc Docker diff ghi file mới dưới **/tmp** hoặc binary dưới đường ứng dụng.

**Thu thập ưu tiên:**

1. Định danh source là writable layer, bind/named volume, PVC hay projected volume.
2. Metadata path, type, owner, mode, size, timestamps, inode và file hash của bản được bảo toàn.
3. Baseline cùng image digest/manifest và cấu hình image đã verify.
4. Process/file access events liên quan đến hành động write/rename/delete.
5. Pod rollout, app cache/migration/temp-file behavior, init container và volume mount changes.
6. Snapshot approved của volume nếu còn và cần điều tra; không tự đọc data khách hàng.

**Đánh giá:** Có thể là tệp tạm hợp lệ, không phải attack. Với source code/script hoặc executable mới ngoài baseline, ưu tiên IR cao hơn, nhưng vẫn cần corroboration. Docker diff **không đủ** cho PVC/hostPath.

### 17.4. Trường hợp D — Pod metadata đổi ngoài kế hoạch

**Tín hiệu:** Deployment đột nhiên có thêm hostPath, ServiceAccount quyền rộng hoặc image tag khác.

**Thu thập ưu tiên:**

- API audit: **actor, verb, userAgent, resource, responseStatus, timestamp**.
- Deployment/ReplicaSet/Pod revisions, ownerReferences, Pod UIDs và current resourceVersion.
- GitOps commit/changelog, CI release identity, image digest/signature/provenance.
- Admission decisions/PSA violations, RBAC changes và rolebindings.
- Container runtime mounts, HostConfig/CRI metadata để xác nhận effective configuration.
- Network/host activity sau thời điểm thay spec.

**Đánh giá:** Một thay đổi PodSpec hợp lệ ở API có thể do GitOps/controller, manual hotfix hoặc mutation webhook; cần biết actor và change authorization. Ngược lại, API audit không nhất thiết thấy runtime exploit bên ngoài Kubernetes API.

## 18. Runbook khi nghi container hoặc node bị chiếm quyền

### 18.1. Phát hiện và quyết định ban đầu

**Tình huống:** Một Pod có process chưa rõ nguồn, egress lạ và file mới trong writable layer, đồng thời một volume của Pod có thể chứa credential ứng dụng.

1. Xác nhận điều kiện từ nhiều nguồn, ghi **incident ID, UTC timestamps, detection rule/owner**.
2. Xác định **cluster/context, namespace, Pod UID, container ID, node**. Giảm nhầm với workload cùng tên đã recreate.
3. Xác định dấu hiệu **active exfiltration, lateral movement, runtime socket/hostPath access** để quyết định containment ngay.
4. Nếu có thể không trì hoãn containment, thu nhanh metadata/API logs/flow events và process snapshot từ collector sẵn có.
5. Ghi lại **người, công cụ, lệnh và thời điểm** của hành động đáp ứng, để không nhầm evidence do responder tạo.

### 18.2. Khoanh vùng theo mức rủi ro

| Đánh giá rủi ro | Hành động thường cần xem xét | Tác động lên chứng cứ |
| --- | --- | --- |
| App container bị nghi nhưng node chưa có dấu hiệu | Hạn egress, tạm dừng deploy/job, isolate workload theo policy | Có thể mất/đổi live sockets |
| Secret có thể bị đọc | Revoke/rotate theo secret owner, giảm RBAC/IAM scope | Token có thể còn hiệu lực theo cơ chế issuer |
| Runtime socket/hostPath đã bị sử dụng | Đánh giá Docker/CRI/node scope, bảo vệ node credentials, tăng mức IR | Có thể cần node isolation |
| Nghi node root compromise | Phối hợp platform/SRE để cordon/drain/isolate hoặc reprovision có kiểm soát | Drain/restart làm mất process/volatiles; cần decision record |
| Chỉ file change hợp lệ đã xác nhận | Audit, theo dõi thêm và cập nhật baseline | Tránh containment gây outage không cần thiết |
| Collector mất coverage | Báo cảnh báo degraded, bổ sung nguồn audit | Không có event không chứng minh host sạch |

**Không tự động chạy** một playbook xóa Pod/node với mọi alert: containment theo risk và availability, có owner/phê duyệt. Tuy nhiên khi thiệt hại đang diễn ra, không trì hoãn ngăn chặn chỉ để thu process snapshot cho đủ checklist.

### 18.3. Nếu nghi runtime socket hoặc node compromise

- Kiểm **Docker/containerd/CRI socket exposure** trong PodSpec, Dev Container config, host mounts và image/runtime identities.
- Rà daemon/CRI logs, container creations/exec/mounts, node/system logs có sẵn.
- Xác định phạm vi các Pod cùng node, kubelet credentials, cloud IAM và storage mounts.
- Không gắn Docker socket vào một Pod mới để điều tra; dùng platform-approved node/daemon tooling.
- Nếu node có dấu hiệu đã bị chiếm root, **không coi việc xóa một container là khôi phục trust của node**.
- Cân nhắc reprovision node từ image đã verify và rotate credentials có khả năng bị lộ theo IR policy.

### 18.4. Khôi phục sau containment

1. Xác định root cause: application vuln, dependency, image drift, RBAC/hostPath policy, credential leak hoặc runtime exploit.
2. Rebuild từ protected source/approved image digest, verify signatures/provenance/SBOM và scan theo release gate.
3. Vá app/container runtime/host kernel và thu hẹp ServiceAccount/IAM/NetworkPolicy/volume mounts.
4. Reprovision node khi trust boundary bị nghi xâm phạm.
5. Khôi phục volume từ backup/snapshot đã được kiểm tra tính nhất quán và mức độ tin cậy, khi cần.
6. Chạy positive/negative tests trên staging để kiểm fix và detection coverage.
7. Xác minh logs/audit/flow/credential usage không tiếp tục cho thấy bất thường.
8. Hậu kiểm hành động response: bằng chứng đã mất do restart? clock skew? tool nào thiếu? policy nào fail-open?

**Không tự kết luận “đã xử lý” chỉ từ Pod Ready hoặc image mới được rollout.** Cần bằng chứng quyền đã thu hẹp và source compromise đã bị loại bỏ.

## 19. Trường hợp đặc thù và giới hạn kỹ thuật

### 19.1. Image distroless hoặc scratch

Distroless image có thể **không có sh, ps, ss, cat, tar**. Không sửa image đang nghi xâm nhập để cài tools rồi gọi đó là quan sát trung lập. Ưu tiên:

- Docker/CRI metadata và process snapshots từ host-approved collector;
- Kubernetes API logs/Pod statuses và external runtime/flow telemetry;
- Agent đã cài trước sự cố, application logs và OpenTelemetry;
- Ephemeral debug container chỉ nếu IR phê duyệt, ghi thay đổi Pod và quyền.

Không coi **kubectl exec báo command not found** là bằng chứng thiếu process đáng ngờ.

### 19.2. gVisor, VM sandbox và runtime khác

Trong gVisor, Sentry cung cấp nhiều Linux syscalls trong user space; host syscall tracer có thể không thấy từng hành vi ứng dụng như runc. Kata/VM cũng khác giữa host kernel và guest kernel. Vì thế:

- Xác định RuntimeClass, node CRI handler và sandbox backend thực tế.
- Đo coverage trên đúng runtime, không dựa vào một test runc.
- Dùng logging/tracing của sandbox, ứng dụng, CNI và audit phù hợp.
- Không dùng một raw host PID/host /proc view để suy chắc toàn bộ process graph trong guest.
- Nếu thiếu visibility, ghi **COLLECTION_GAP**, đánh giá impact và cập nhật threat model.

### 19.3. Rootless Docker và Docker Desktop

- Rootless daemon/socket có đường và quyền khác rootful Docker; cần xác định Docker context.
- Docker Desktop chạy engine trong VM/backend, file sharing tạo đường dữ liệu riêng tới macOS/Windows.
- Host PID và filesystem paths có thể thuộc VM chứ không phải OS giao diện developer.
- Docker context từ xa làm **source=...** của bind mount thuộc daemon host, không mặc định laptop.
- Không thu chứng cứ từ nhầm daemon/VM/context, và không đọc user home để “xác nhận” biến môi trường.

### 19.4. Managed Kubernetes và quyền node hạn chế

Ở managed Kubernetes, người điều tra có thể chỉ có Kubernetes API, audit logs của cloud provider và CNI observability. Không có quyền root node là một ranh giới vận hành hợp lệ; tránh bypass bằng privileged DaemonSet hoặc hostPath debug Pod. Escalate tới provider/platform IR với evidence IDs và time window thay vì cố truy cập filesystem host ngoài phạm vi.

### 19.5. Storage consistency và forensic snapshots

- **CSI VolumeSnapshot** không bảo đảm mọi database được application-consistent theo mặc định.
- Dữ liệu trong flight/cache/transactions có thể thay đổi trong khi snapshot.
- Snapshot có thể lưu PII/Secret; encryption, retention và RBAC phải được bảo vệ.
- Cần phối hợp storage/app owner nếu muốn quiesce, freeze hoặc restore rehearsal.
- Hash của snapshot/backup là integrity của artifact đã thu, không chứng minh không có ứng dụng viết đồng thời.
- PVC cùng tên sau restore có thể có UID/content khác; ghi identity/timestamp rõ ràng.

## 20. Troubleshooting khi thu thập evidence

| Triệu chứng | Nguyên nhân có thể | Cách xử lý an toàn |
| --- | --- | --- |
| Docker container name không tồn tại | Container đã rm hoặc Docker context nhầm | Xác minh context; tra central logs/registry/audit |
| docker top trống | Container đã stop hoặc PID namespace khác | Kiểm state, collector history, không khẳng định không có process |
| docker diff không thấy file mới | File thuộc bind/named volume hoặc container đã recreate | Kiểm Mounts, volume snapshots/FIM, container ID |
| Docker inspect image ID khác registry digest | Khác đối tượng content hash/index/manifest | Lưu cả hai trường, verify đúng subject |
| Không thấy TCP session trong ss | Connection kết thúc trước snapshot, sai netns | CNI/flow/audit, ghi capture time và scope |
| /proc/net/tcp không có cổng dự kiến | Server không nghe, runtime/namespace khác hoặc process đã thoát | Kiểm logs, correct port/backend, không giả kết quả |
| Lệnh ps/ss không có | Image distroless/scratch | Dùng runtime/CRI/agent; không cài tool vào Pod production tùy tiện |
| kubectl logs --previous lỗi | Không có previous container hoặc log bị GC | Central logging và CRI/kubelet logs |
| kubectl get events ít dữ liệu | Events TTL/retention/aggregation | API audit/central logs, không dựa Events làm full history |
| ResourceVersion thay đổi giữa lần get | API object có update hoặc các lần đọc không atomic | Ghi từng thời điểm, dùng audit history |
| File mtime khác expected | Timezone, clock skew, copy/atime/overlayfs | Phân biệt time fields, xác minh node clocks |
| SHA-256 verification FAIL | File đổi sau hash, transfer lỗi hoặc manifest không đúng | Giữ original, tạo incident record, không sửa file gốc |
| Metadata thiếu containerID | Pod Pending hoặc chưa có runtime status | Kiểm phase/Events; ghi unknown, không suy đoán |
| Debug/exec làm log thêm process | Responder tự tạo process | Ghi investigator action vào timeline |
| Volumesnapshot có nhưng app restore lỗi | Snapshot không application-consistent | Làm việc với storage/app owner và recovery plan |
| Runtime agent không thấy syscall ở gVisor | Syscalls được mediation trong Sentry | Bổ sung runtime-specific telemetry |
| Full inspect/log chứa credential | App đã lưu secret vào env/args/log | Bảo vệ raw, redact derivative, incident handling |
| Host/node access bị từ chối | RBAC/provider boundary | Escalate tới platform IR, không bypass chính sách |

### 20.1. Trình tự gỡ lỗi thu thập

1. Xác nhận **đúng cluster/Docker context và quyền**.
2. Xác nhận **Pod UID/container ID** chưa thay giữa lúc lấy dữ liệu.
3. Chọn nguồn API/agent read-only phù hợp và ghi UTC/time window.
4. Nếu data thiếu, phân loại: **không phát sinh, không capture, đã hết retention, không đủ quyền, đã bị xóa hay sai runtime**.
5. Kiểm tool/agent version, clock skew và event drops.
6. So mount inventory với filesystem location để hiểu khả năng của docker diff/snapshot.
7. Giữ bản raw và ghi redaction/derivation rõ ràng.
8. Chỉ chạy intrusive tools nếu được IR cho phép; ghi process/kết nối được tạo bởi responder.
9. Chuyển evidence sang kho được bảo vệ, kiểm hash và custody.
10. Đưa **collection gaps** vào incident report, không tô thành PASS.

## 21. Checklist thu thập tại hiện trường

### Định danh và bảo toàn

- [ ] Incident ID, owner, detection source, timestamp UTC và priority rõ ràng.
- [ ] Xác nhận Docker context/Kubernetes context, namespace/Pod UID/container ID/node.
- [ ] Ghi nguy cơ active exfiltration và decision containment trước khi xóa/kill/restart.
- [ ] Thu nhanh volatile data khi an toàn; ghi nguyên nhân nếu containment làm mất dữ liệu.
- [ ] Không tự cấp privileged/hostPath/host socket để điều tra.
- [ ] Log hành động của responder và tác động lên process/volume/network.

### Tiến trình

- [ ] Thu process snapshot hoặc runtime exec history nếu có.
- [ ] Có PID/PPID, UID/GID, executable, image/container identity và thời điểm.
- [ ] Phân biệt PID host/container/guest và khả năng PID reuse.
- [ ] Redact command lines có thể chứa credential/PII.
- [ ] Không kết luận process chưa từng tồn tại chỉ vì không còn trong ps.

### Kết nối

- [ ] Thu snapshot listen/established/UDP/Unix theo đúng netns.
- [ ] Thu CNI/firewall/DNS/mesh flow logs theo time window.
- [ ] Ghi source/destination, protocol, node/Pod UID và NAT context.
- [ ] Phân biệt DNS lookup, connection attempt, success và data transfer.
- [ ] Không dùng kết nối thử do responder tạo làm bằng chứng attacker egress.

### Filesystem

- [ ] Phân biệt image layers, container writable layer, bind/named volumes, PVC, emptyDir và projected volumes.
- [ ] Thu docker diff chỉ khi có ý nghĩa với runtime/container instance.
- [ ] Thu metadata/hash và volume snapshot đúng scope/owner khi được phép.
- [ ] Không coi file A/C/D là chứng minh malware, không coi atime là bằng chứng đọc tuyệt đối.
- [ ] Không hash/đọc bí mật production ngoài quy trình IR phê duyệt.
- [ ] Ghi khả năng snapshot không app-consistent.

### Metadata và audit

- [ ] Thu Pod UID/resourceVersion/ownerReferences, node, SA, runtimeClass.
- [ ] Thu containerID/imageID/restartCount/startedAt/lastState, init containers/sidecars.
- [ ] Đối chiếu image ref với registry manifest digest, signature/provenance và CI/GitOps.
- [ ] Thu Kubernetes audit/Events/logs --previous nếu còn.
- [ ] Thu registry, cloud, runtime, API và CNI logs có liên quan.
- [ ] Không dump raw Env/Secret data vào ticket không bảo vệ.

### Integrity, phân tích và bàn giao

- [ ] Dữ liệu có source/time/tool/version/collector và provenance of acquisition.
- [ ] Mỗi file/bản raw có SHA-256; verify sau chuyển giao vào kho IR được bảo vệ.
- [ ] Redacted derivative có hash và liên kết raw riêng.
- [ ] Ghi clock skew, event drops, missing sources, Pod recreation và confidence.
- [ ] Timeline phân biệt observation, hypothesis, responder action và confirmed impact.
- [ ] Có owner/case ID, custody log, access control và retention policy.
- [ ] Không gán STATUS=COMPLETE cho một nhánh evidence chưa thu được.

## 22. Bài tập tình huống: Pod bất thường và dữ liệu dễ mất

**Bối cảnh:** Một Deployment thanh toán đang có Pod **payment-api-7abc** trên node **node-a**. Cảnh báo eBPF ghi một process **python** được spawn từ web worker và socket connection ra ngoài chính sách. Registry ghi một image tag được cập nhật gần đó; ứng dụng vẫn hiển thị tag cũ trong Deployment. Trong vòng 10 phút, Pod restart hai lần; một app log cho thấy tạo file dưới **/tmp/export.csv**. Pod có một PVC cho upload data và một projected ServiceAccount token. Một responder đề nghị xóa Pod ngay, người khác muốn copy toàn bộ **/var/lib/kubelet** từ node bằng privileged debug Pod.

### 22.1. Nhiệm vụ

1. Viết bảng **assets/trust boundaries**: container process, Pod, node, ServiceAccount, registry, PVC và cloud IAM.
2. Chọn bộ bằng chứng volatile ưu tiên và giải thích vì sao có thể mất khi restart.
3. Xác định đủ identifiers: cluster, namespace, Pod UID, container ID trước/sau restart, imageID, node.
4. Phân biệt **image tag** với OCI digest và kiểm signature/provenance đúng subject.
5. Thiết kế cách thu process lineage từ agent và state khi process còn chạy.
6. Thiết kế cách thu TCP/Unix/CNI flows, phân biệt attempts, LISTEN, ESTABLISHED và egress success.
7. Giải thích vì sao **docker diff** không đủ để đánh giá thay đổi của PVC.
8. Đề xuất metadata/hash/snapshot cho file **/tmp/export.csv** nếu còn, và cách xác định nó thuộc writable layer hay volume.
9. Giải thích giới hạn **kubectl logs --previous** và Events TTL khi Pod restart.
10. Lập timeline kết hợp runtime events, registry audit, GitOps, Kubernetes audit và actions của responder.
11. Đề xuất quyết định containment khi có exfil đang diễn ra; ghi tradeoff pháp chứng.
12. Phản biện đề xuất tạo privileged Pod đọc node filesystem nếu chưa có IR authorization.
13. Chọn credential nào có thể phải thu hồi và cách xác minh phạm vi ServiceAccount/cloud IAM.
14. Viết chain-of-custody manifest cho bốn file evidence và một redacted derivative.
15. Thiết kế kiểm thử dương/âm Labs A–C để đào tạo on-call mà không dùng production secrets.
16. Viết danh sách collection gaps nếu Pod đã bị xóa, node bị reprovision hoặc image distroless không có ps/ss.

### 22.2. Rubric nghiệm thu

| Tiêu chí | Bằng chứng phải có |
| --- | --- |
| Incident scope | Đúng cluster, Pod UID, container ID, node, owner và image digest |
| Volatile evidence | Thu process/socket snapshots có thời điểm; ghi mất dữ liệu khi restart |
| Network | Correlation socket, DNS/CNI flows và NAT/netns context |
| Filesystem | Tách writable layer và volume; hash/snapshot có giới hạn rõ |
| Metadata | Kubernetes/Docker fields được chọn an toàn, không dump Secret |
| Integrity | SHA-256, verify after transfer, custody và protected storage |
| Containment | Quyết định dựa risk, ghi thời điểm/tác động, không tự phá chứng cứ |
| Incident analysis | Timeline phân biệt observation/inference/responder actions |
| Prevention | Kết nối IR với PSA/RBAC/NetworkPolicy/image provenance |
| Validation | Positive/negative labs dùng dữ liệu giả, có BLOCKED khi thiếu nguồn |

### 22.3. Câu hỏi tự kiểm tra

1. Vì sao restart/xóa Pod có thể làm mất thông tin điều tra?
2. Container name, Pod name, Pod UID và container ID có vai trò khác nhau như thế nào?
3. Kubernetes API có cung cấp lệnh đọc trực tiếp mọi process trong container không?
4. Vì sao **docker top** thường ít xâm lấn hơn **docker exec ps**?
5. PID trong container có nhất thiết bằng host PID không?
6. Vì sao command line nên được redact trước khi ghi vào ticket?
7. LISTEN socket có chứng minh kết nối ngoài đã xảy ra không?
8. Vì sao một TCP connection snapshot không phải network history?
9. Tại sao network namespace và CNI NAT phải được xem xét?
10. Docker diff A/C/D mô tả thay đổi ở lớp filesystem nào?
11. Bind mount/PVC changes có nhất thiết xuất hiện trong docker diff không?
12. mtime, ctime và atime có nghĩa và giới hạn gì?
13. Image ID của Docker có luôn là manifest digest đã được ký không?
14. Secret projected volume khác writable image layer như thế nào?
15. **kubectl logs --previous** có lấy được lịch sử mọi lần restart không?
16. Kubernetes Events có thể thay thế API audit đầy đủ không?
17. SHA-256 của file evidence chứng minh được và không chứng minh được điều gì?
18. Vì sao phải ghi UTC/clock skew/time of collection?
19. Ephemeral debug container tác động tới chứng cứ như thế nào?
20. Nếu node bị nghi compromise, xóa một Pod có đủ phục hồi node trust không?
21. Vì sao phải phân biệt test traffic của responder và egress của attacker?
22. Với gVisor, tại sao host eBPF không luôn thấy mọi syscall logic của app?
23. Khi hệ thống managed không cho node root access, cần làm gì?
24. Vì sao báo cáo cần nêu rõ evidence chưa thu được thay vì đoán?

## 23. Tài liệu đối chiếu và ghi nhớ

**Nguồn chính thức nên kiểm theo version của Docker, Kubernetes, container runtime và logging stack đang vận hành:**

- Docker CLI — docker inspect: https://docs.docker.com/reference/cli/docker/inspect/
- Docker CLI — docker container top: https://docs.docker.com/reference/cli/docker/container/top/
- Docker CLI — docker container diff: https://docs.docker.com/reference/cli/docker/container/diff/
- Docker CLI — docker container logs: https://docs.docker.com/reference/cli/docker/container/logs/
- Docker Engine — Storage drivers and volumes: https://docs.docker.com/engine/storage/
- Kubernetes — Debug running Pods: https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/
- Kubernetes — Ephemeral Containers: https://kubernetes.io/docs/concepts/workloads/pods/ephemeral-containers/
- Kubernetes — Logging Architecture: https://kubernetes.io/docs/concepts/cluster-administration/logging/
- Kubernetes — Cluster Audit: https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/
- Kubernetes — Pod lifecycle: https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/
- Kubernetes — Volumes: https://kubernetes.io/docs/concepts/storage/volumes/
- Kubernetes — VolumeSnapshots: https://kubernetes.io/docs/concepts/storage/volume-snapshots/
- Kubernetes — Pod Security Standards: https://kubernetes.io/docs/concepts/security/pod-security-standards/
- Falco — Runtime Security Rules: https://falco.org/docs/concepts/rules/
- Tetragon — eBPF observability: https://tetragon.io/docs/
- gVisor — Architecture: https://gvisor.dev/docs/

### Tóm tắt trọng tâm

- **Ưu tiên volatile evidence**, nhưng không trì hoãn containment khi thiệt hại đang tiếp diễn; luôn ghi quyết định và sự đánh đổi.
- **Thu đúng identity:** cluster/context, Pod UID, container ID, node và image ID/digest; tên Pod/tag không đủ.
- **Process snapshot khác process history**, socket snapshot khác network flow history; thiếu event chưa chắc không có hành vi.
- **Docker diff chỉ phản ánh những thay đổi mà engine báo trong container writable layer**, không phải danh sách mọi thay đổi PVC/named/bind volume.
- **Metadata và logs có thể chứa secrets**, dùng field-level collection/redaction, không dump raw credentials vào ticket.
- **exec/debug làm thay đổi đối tượng đang điều tra**; chỉ dùng có kiểm soát, ghi lại trong timeline.
- **Hash + custody + protected storage** bảo vệ bản chứng cứ sau khi thu, không tự chứng minh hệ thống gốc chưa bị xâm nhập.
- **Cùng một Pod có nhiều container và nhiều vòng đời**, nên phải theo dõi containerIDs/restartCount/previous logs và time windows.
- **Kết luận tốt phải nêu nguồn, độ tin cậy và collection gaps**, liên kết process/network/filesystem/metadata với CI, registry, API audit và runtime monitoring.


