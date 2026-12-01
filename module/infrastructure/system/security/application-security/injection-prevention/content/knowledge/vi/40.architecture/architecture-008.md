# Process sandbox: cô lập tiến trình để giới hạn tác động của injection

## 1. Process sandbox là gì?

**Process sandbox** là một ranh giới thực thi được thiết kế để **hạn chế những tài nguyên và hành động mà một tiến trình có thể sử dụng**, ngay cả khi tiến trình đó xử lý dữ liệu không đáng tin cậy hoặc có lỗi bảo mật. Sandbox có thể hạn chế quyền người dùng hệ điều hành, system calls, filesystem, network, process tree, memory, CPU, số lượng tiến trình, thời gian chạy, devices và secrets. Trong kiến trúc phòng chống **injection**, sandbox là **một lớp giảm thiểu tác động** sau các biện pháp ngăn dữ liệu trở thành cú pháp lệnh.

Ví dụ: dịch vụ tạo thumbnail từ file do khách hàng tải lên gọi một executable chuyển đổi ảnh. Dù ứng dụng dùng `spawn(file, args, { shell: false })` đúng, file ảnh vẫn có thể kích hoạt lỗi trong **decoder** của chương trình bên ngoài. Nếu executable đó có quyền đọc secrets, truy cập mọi thư mục và gọi Internet, hậu quả có thể lớn hơn tính năng thumbnail cho phép.

Đặt executable vào một worker **ít quyền**, chỉ đọc được file input đã cấp phát, chỉ ghi được một output directory tạm, không có network và có giới hạn CPU/memory sẽ **giảm blast radius** khi có command injection, parser vulnerability hoặc hành vi bất thường.

### Sandbox *không* là gì?

- Không phải một hàm “escape input”.
- Không biến việc ghép raw user input vào shell thành an toàn.
- Không thay prepared statements cho SQL/NoSQL, output encoding cho XSS hay authorization cho tool calls.
- Không tự ngăn đọc trộm dữ liệu nếu secrets vẫn nằm trong cùng namespace/volume/process.
- Không mặc nhiên là VM isolation; **container, process sandbox, microVM và application-level policy có bảo đảm khác nhau**.
- Không phải điều kiện để chấp nhận chạy code tùy ý trên host có đặc quyền; phải dựa trên threat model và kiểm chứng cơ chế cô lập thực tế.

**Tóm tắt một câu:** *Phòng ngừa injection là giữ input ở vai trò dữ liệu; sandbox là làm cho một tiến trình bị lạm dụng vẫn không có đủ quyền để gây hậu quả vượt phạm vi đã cấp.*

## 2. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xác định **trust boundary** giữa web/API service và một tiến trình thực thi nội dung chưa tin cậy.
2. Lựa chọn isolation layers như **OS identity, Linux namespaces, cgroups, seccomp, AppArmor/SELinux, filesystem và egress policies**.
3. Phân biệt **hạn chế quyền (least privilege)** với **cô lập kernel/hypervisor**, cũng như limitations của container/chroot.
4. Thiết kế một **sandbox broker** nhận job đã xác thực, cấp input tối thiểu và lấy output đã kiểm tra.
5. Ngăn việc worker nhận **host path, executable name, raw shell command, credentials hoặc network destinations** từ client.
6. Xây sandbox cho **image/document parsers, archive extraction, code/template execution và AI tool workloads**.
7. Kiểm thử **no side effects**, file/network restrictions, syscall policy, timeout, process-count và memory caps một cách có kiểm soát.
8. Đánh giá failure modes: **symlink/TOCTOU, confused deputy, metadata access, sandbox escape, resource exhaustion và secret leakage**.
9. Đưa chính sách cô lập vào deployment, CI, observability, incident response và review checklist.

## 3. Threat model: điều gì có thể bị chiếm quyền?

Trước khi chọn Docker, seccomp hay microVM, hãy hỏi: **đối tượng không đáng tin cậy là gì, có thể tác động đến interpreter nào và cần bảo vệ tài sản gì?**

| Tài sản hoặc boundary | Ví dụ cần bảo vệ |
| --- | --- |
| Application secrets | DB credentials, cloud tokens, API keys, signing keys |
| Customer data | File của tenant khác, data trong shared volumes, cache |
| Host OS | Kernel, host filesystem, process namespace, device access |
| Internal network | Metadata endpoint, Redis, PostgreSQL, admin APIs, service mesh |
| Availability | CPU, RAM, disk, file descriptors, process table, queue workers |
| Integrity | Database writes, artifact/output tampering, unreviewed scripts |
| Audit/evidence | Log spoofing, mất correlation, ẩn lỗi sandbox policy |

### Các dạng đối thủ

1. **Untrusted user data:** tệp ảnh, PDF, tài liệu Office, archive, search query hoặc tên file.
2. **Expression/template source do user quản lý:** plugin, report formula, custom template.
3. **Code execution có chủ đích của sản phẩm:** online code runner hoặc build service cho người dùng.
4. **Prompt-influenced tool invocation:** LLM có thể yêu cầu chạy tool từ nội dung trang web/tài liệu.
5. **Vulnerable trusted dependency:** image converter, PDF renderer, media codec hoặc package build script.

Những workload này có **mức rủi ro khác nhau**. Một tool đọc metadata ảnh có thể chỉ cần process isolation có chính sách hẹp; một dịch vụ cho thuê CPU để chạy **arbitrary untrusted code** cần ranh giới mạnh hơn, thường cân nhắc **microVM hoặc giải pháp sandbox chuyên dụng** và vẫn giữ host/kernel hardening.

### Hai giả định nên ghi rõ

- **Không giả định một container mặc định là sandbox đủ mạnh trước code độc hại.** Container chia sẻ kernel với host; mức bảo vệ phụ thuộc capabilities, namespaces, seccomp/LSM, mounts và deployment.
- **Không coi sandbox escape là bất khả thi.** Kernel, runtime, OCI stack, drivers, device interfaces và policies có lỗi theo thời gian; việc giảm quyền, cập nhật và cô lập nhiều tầng vẫn cần thiết.

## 4. Trust boundary: service điều phối khác sandbox worker

Một kiến trúc thường có **control plane** và **execution plane** tách biệt. Web/API service làm authentication, authorization và quyết định job được phép; sandbox worker chỉ thực hiện **một loại tác vụ đã được định nghĩa** với quyền được cấp riêng.

```mermaid
flowchart TD
    U["User / external file / AI tool request"] --> A["API: authn, schema, authz, quota"]
    A --> J["Job broker: typed operation + object capability"]
    J --> P["Policy engine: allowed image/tool/resources"]
    P --> E["Ephemeral sandbox instance"]
    I["Read-only, scoped input artifact"] --> E
    E --> O["Output quarantine + validation"]
    O --> R["Authorized result store / response"]
    E -.-> T["Structured metrics and audit"]
    P -.-> T
    E --> K["Timeout / kill / cleanup"]
    P -.- N["No broad secrets, host mounts or arbitrary egress"]
```

### Ranh giới quan trọng

- Client chỉ yêu cầu operation như `THUMBNAIL_320`; không được chọn `/bin/sh`, host path hoặc `docker run` flags.
- Broker xác thực **principal, tenant, job type, object access, quota và image policy** trước khi cấp job.
- Worker nhận **input artifact riêng**, không mount cả thư mục upload nhiều tenants.
- Output là **untrusted artifact** cho đến khi được kiểm tra MIME/magic bytes, size, filename, schema và policy.
- Worker không được có cloud-wide credentials hoặc quyền gọi tool khác, trừ capability tối thiểu được cấp.
- Sandbox bị hủy hoặc reset sau job theo mức cô lập đã chọn; không reuse state nhạy cảm giữa tenants nếu policy không cho phép.

### Vì sao không cho worker gọi trực tiếp lại application?

Nếu worker có token của application để cập nhật bất kỳ database row nào, lỗi trong parser có thể dùng token đó vượt quyền. Tốt hơn là **broker nhận output và thực hiện side effect đã được authorization**, sử dụng context của job và kiểm tra output. Đây là cách giảm **confused deputy**: worker không tự quyết định mình được làm gì với tài nguyên của caller.

## 5. Defense in depth: sandbox đặt ở đâu trong chuỗi kiểm soát?

Một kiến trúc tốt có các lớp kiểm soát độc lập:

```text
Input parser / typed DTO
    ↓
Authorization theo user / tenant / object / operation
    ↓
Command construction an toàn (fixed executable + argv, no shell)
    ↓
Policy chọn sandbox profile và input artifact
    ↓
OS / runtime sandbox hạn chế quyền và resources
    ↓
Output validation + safe serialization/encoding
    ↓
Audit, monitoring, cleanup và incident response
```

| Lớp | Ngăn/giảm thiểu điều gì? | Không thay thế |
| --- | --- | --- |
| Schema/allowlist | Invalid operation, raw command selector | Parser bug, tool-specific option semantics |
| Safe process APIs | Shell metacharacters không thành shell syntax | Argument injection, binary vulnerability |
| Least-privilege identity | Không đọc file/quản lý process vượt quyền | Kernel-level isolation |
| Filesystem sandbox | Hạn chế host paths và write locations | Network exfil nếu egress mở |
| Network egress policy | Hạn chế SSRF/exfil/internal reachability | Secret đã nằm trong memory của worker |
| Seccomp/LSM | Chặn syscalls/hành vi không cần thiết | Business authorization |
| Cgroups/timeouts | Giảm resource exhaustion | Logic/tenant isolation |
| Separate kernel/microVM | Boundary mạnh hơn cho hostile code | Vulnerabilities trong hypervisor/guest, policy về secrets |
| Output validation | Không tin file/text sau sandbox | RCE xảy ra *trong* sandbox |

**Không có control đơn lẻ nào đủ cho mọi workload.** Nếu output được đưa vào HTML bằng `innerHTML`, sandbox của image converter không ngăn XSS ở trang admin. Nếu worker có DB owner credentials, seccomp không tự giới hạn SQL actions phù hợp nghiệp vụ.

## 6. Kiến trúc sandbox: tiến trình, container, user-space kernel, microVM

| Kiểu cô lập | Boundary chính | Phù hợp thường gặp | Giới hạn cần nhớ |
| --- | --- | --- | --- |
| Process riêng với UID hạn chế | OS permissions + process supervision | Trusted helper có input không tin cậy | Chia sẻ filesystem/network/kernel nếu không cấu hình thêm |
| Linux namespaces + cgroups + LSM/seccomp | Namespace, resources, syscall/MAC policies | File parsers, converters, workers hạn chế | Chia sẻ host kernel; cấu hình sai có thể mở escape path |
| Container hardened | OCI image + namespaces, capabilities, mounts, policies | Các workload có profile ổn định | “Container mặc định” không đồng nghĩa hostile-code sandbox |
| User-space syscall interception (ví dụ gVisor) | Boundary trung gian xử lý nhiều system calls | Workloads cần hardening thêm | Compatibility/performance, vẫn cần cấu hình, host defense |
| MicroVM (ví dụ Firecracker) | Guest kernel tách bằng virtualization | Arbitrary untrusted code, multi-tenant high risk | Boot/ops complexity, hypervisor/host hardening vẫn cần |
| WASM sandbox/runtime | Module với memory/capability model của runtime | Plugin computations hạn chế imports | Host functions/imports có thể cấp quyền quá rộng; runtime bugs |
| Full VM | Hypervisor/guest OS | Isolation mạnh hoặc compliance | Nặng hơn, cần patch guest/host và quản lý lifecycle |

Không nên đánh giá các lựa chọn bằng một bảng “an toàn tuyệt đối” cố định. Tính phù hợp phụ thuộc **mô hình đe dọa, API system calls, performance, số tenants, secrets, cần network hay không, và khả năng cập nhật/giám sát runtime**.

### Quyết định theo cấp độ rủi ro

- **Image resize trong hệ thống nội bộ, file upload chưa tin cậy:** process worker tách biệt, network off, filesystem/input scoping, sandboxed container hoặc process jail.
- **Render PDF với headless browser:** isolation có egress policy, profile process, memory/CPU caps, output validation và bảo vệ local/internal network.
- **User-supplied Python/JavaScript “chạy thử”:** tránh chạy trong web app process; ưu tiên isolated sandbox/microVM chuyên dụng, giới hạn tài nguyên và không cấp secrets.
- **LLM điều khiển tool có shell:** broker/approval/tool authorization trước sandbox; chỉ sandbox không chặn một action “hợp lệ về kỹ thuật nhưng sai nghiệp vụ”.

## 7. Nguyên tắc default deny và cấp quyền tối thiểu

Chính sách sandbox nên bắt đầu từ câu hỏi **“job thật sự cần những tài nguyên nào?”** chứ không bắt đầu với danh sách điều bị cấm dựa trên payload.

### Ví dụ hợp đồng job chuyển đổi ảnh

```yaml
jobType: IMAGE_THUMBNAIL
input:
  - artifactFromAuthorizedStorage
outputs:
  - thumbnailPng
allowedExecutable: /usr/bin/image-tool
argvPolicy:
  size: ["320x320", "1024x1024"]
filesystem:
  root: readOnly
  inputMount: readOnlyJobScoped
  outputMount: writeOnlyJobScoped
network: deny
processIdentity: unprivileged
privileges: noNewPrivileges
resources:
  wallTimeSeconds: 10
  cpuQuota: bounded
  memoryBytes: bounded
  maxProcesses: bounded
  maxFileBytes: bounded
```

Đây là **policy minh họa**, không phải Kubernetes/Docker manifest triển khai trực tiếp. Những giới hạn cần được định lượng theo workload thực và cơ chế enforcement; `wallTimeSeconds` chỉ có ý nghĩa nếu broker **kill được cả process tree** khi hết hạn.

### Default deny theo khả năng

1. Không cần Internet → deny egress.
2. Không cần filesystem rộng → mount chỉ các artifacts cụ thể.
3. Không cần ghi vào root → readonly image/root filesystem.
4. Không cần Linux capabilities → drop toàn bộ capabilities.
5. Không cần setuid/privilege escalation → no-new-privileges.
6. Không cần devices → không mount device nodes/sockets.
7. Không cần fork nhiều → hạn chế PID/process count.
8. Không cần biết secrets → không inject env variables/credential mounts.
9. Không cần persistent state → fresh scratch space per job, cleanup sau đó.
10. Không cần gọi DB → không cấp network path/token kết nối DB.

**Quan trọng:** “write-only output mount” là policy lý tưởng; filesystem permissions thông thường không phải lúc nào cho write-without-read một cách đơn giản. Đặt output directory **job-scoped**, permissions tối thiểu, và kiểm tra runtime filesystem semantics thực tế.

## 8. Process identity: UID/GID, capabilities và privilege escalation

Trên Linux, việc chạy helper bằng **UID/GID riêng ít quyền** là bước đầu tiên để giảm quyền filesystem/process. Worker không nên chạy như root hoặc cùng account với web service nếu điều đó cho phép đọc env/config/secrets hay files của service chính.

### Thực hành thiết kế

- Dành identity khác nhau cho **API, broker, worker runtime và artifact validator** khi cần boundary rõ.
- Dùng UID/GID unprivileged và filesystem permission chỉ đúng input/output directories.
- Không cho worker sở hữu executable/image hoặc policy files nó sẽ chạy.
- Hạn chế **supplementary groups** và Linux capabilities, không chỉ thay UID.
- Ngăn setuid/file-capability privilege escalation bằng cơ chế phù hợp như `no_new_privs`.
- Không chia sẻ PID namespace với host hoặc tiến trình nhạy cảm nếu không cần.

**Khác biệt quan trọng:** Linux `root` trong container có thể được **user-namespaced** hoặc không; quyền thực phụ thuộc mapping và runtime. “Container chạy UID 0” không luôn là host root, nhưng **tránh UID 0 vẫn là mặc định thận trọng** cho workload không cần quyền đặc biệt.

### Capability cần phân biệt với user permission

Linux capabilities như `CAP_SYS_ADMIN`, `CAP_SYS_PTRACE` hoặc `CAP_NET_ADMIN` có thể mở quyền nhạy cảm. Một sandbox xử lý untrusted files gần như không cần chúng. **Drop all, chỉ add khả năng thật sự cần và đã review**. Không bật `--privileged` để chữa lỗi mount/process của worker.

### Giới hạn của `no_new_privs`

`no_new_privs` ngăn một số đường tăng đặc quyền khi thực thi chương trình, nhưng **không xóa quyền worker đã có** và **không phải syscall/network/filesystem sandbox**. Kết hợp với identity, capabilities, namespaces và LSM/seccomp policies.

## 9. Linux namespaces: mỗi namespace cô lập điều gì?

Namespaces giúp một nhóm tiến trình thấy **một phần tài nguyên hệ thống khác** so với host. Đây là nền tảng thường dùng trong containerization, nhưng cần hiểu từng loại:

| Namespace | Ảnh hưởng chính | Bẫy thiết kế |
| --- | --- | --- |
| **Mount** | Filesystem mount view | Bind mounts/hostPath làm lộ dữ liệu host; mount propagation |
| **PID** | Danh sách/process identifiers | Nếu chia sẻ host PID, worker có thể quan sát processes ngoài ý định |
| **Network** | Interfaces, routes, ports | Nếu dùng host network hoặc egress mở, SSRF/exfil vẫn khả thi |
| **User** | Map UID/GID trong namespace | Cấu hình mapping/subuid/subgid và đặc quyền khi tạo namespaces cần kiểm tra |
| **IPC** | SysV IPC/POSIX message queues | Shared IPC có thể lộ/ảnh hưởng tiến trình khác |
| **UTS** | Hostname/domain identity | Chủ yếu metadata, không là ranh giới bảo mật đủ |
| **Cgroup namespace** | View thông tin cgroup | Không thay enforcement CPU/memory/pids |
| **Time namespace** | Một số clock views tùy kernel | Không thay wall-clock timeout của supervisor |

### Namespace không phải chính sách quyền tự động

Một tiến trình có mount namespace riêng vẫn có thể đọc cả host tree nếu broker mount host tree vào đó. Một network namespace có default route đi qua NAT vẫn có thể kết nối Internet. Một PID namespace riêng vẫn chia sẻ **kernel**. Vì vậy phải kiểm tra **cấu hình tài nguyên thực sự được cấp**.

## 10. Cgroups, rlimits và supervisor: bảo vệ availability

Injection không chỉ nhằm lấy dữ liệu; một input có thể gây **resource exhaustion**: parser đệ quy, fork storm, regex backtracking, decompression bomb hoặc vô hạn loop.

### Bốn giới hạn tối thiểu

1. **CPU quota/time:** giảm khả năng job chiếm trọn CPU; có wall-clock deadline cứng.
2. **Memory:** giới hạn RSS/working set/cgroup memory theo workload và xử lý OOM.
3. **Process count:** ngăn fork bomb/process explosion.
4. **Disk/output/FD:** giới hạn bytes xuất ra, temporary filesystem, số file descriptors, inode và stdout/stderr buffer.

Linux **cgroups v2** có các controllers như `cpu`, `memory` và `pids`; `rlimit` có thể hỗ trợ `RLIMIT_NOFILE`, `RLIMIT_FSIZE`, `RLIMIT_CPU` và các giới hạn khác, với chi tiết tùy OS/runtime. **Không coi `ulimit` đơn lẻ thay cgroups**: có resource limits được áp theo process nhưng không bao trùm tổng child processes/memory.

### Supervisor phải xử lý cả process tree

```text
Parent worker
    └── converter
          ├── helper A
          └── helper B

Deadline expires:
    → cancel/kill job cgroup/process group/container
    → wait/reap processes
    → quarantine/delete partial output
    → close FDs, release quotas, record reason
```

Nếu chỉ kill trực tiếp parent PID nhưng child vẫn chạy, sandbox **chưa hoàn tất cleanup**. Chọn runtime có kill/cleanup semantics rõ và xác minh bằng integration test.

### Lỗi timeout không tự là ReDoS

Một timeout có thể do CI host quá tải, network delay hoặc parser tiêu thụ CPU bất thường. Triage bằng **wall time, CPU usage, memory pressure, input size, tool version và baseline**; nếu input nhỏ nhất quán gây tăng chi phí rất lớn, điều tra availability bug mà không fuzz phá hoại production.

## 11. Seccomp: hạn chế system calls

**Seccomp** trên Linux cho phép áp filter tới system calls. Một sandbox worker có thể **chặn các nhóm syscalls không phục vụ tác vụ**, giảm bề mặt kernel bị tiếp cận khi executable bị lạm dụng.

Ví dụ chính sách high-level cho image renderer có thể không cần thao tác mount, chỉnh kernel parameters hoặc debug processes khác. Tuy vậy syscalls cần thiết còn phụ thuộc **glibc/musl, Go/Java runtime, loader, threads, architecture và sandbox startup**.

### Thiết kế policy từng bước

1. Xác định executable/runtime phiên bản cụ thể và system calls cần trong test.
2. Bắt đầu từ profile bảo thủ đã được runtime/distribution duy trì.
3. Giảm syscall surface bằng thử nghiệm trong **isolated fixture**, không chỉ với input “happy path”.
4. Test cả startup, file parsing, error handling, child spawning và cleanup.
5. Ghi version của kernel/runtime/profile; thay dependency có thể thay syscall needs.
6. Đảm bảo policy được **enforced**, không chỉ “đã đặt tên file” trong manifest.

### Giới hạn cần nói đúng

Seccomp **không quyết định một file path được phép hay không** ở mọi syscall; nó lọc system calls/arguments trong khả năng cơ chế. Việc giới hạn filesystem paths thuộc phần việc của **mount isolation, file permissions và LSM/landlock** khi phù hợp. Seccomp cũng không thay network allowlist, application authz hay SQL parameterization.

## 12. Mandatory Access Control: AppArmor, SELinux và Landlock

Ngoài Unix permissions, Linux có các cơ chế **Mandatory Access Control (MAC)** giúp hạn chế thao tác mà policy cho phép:

- **AppArmor:** profile dựa trên tên/path và policy dành cho executable, files, network (tính năng tùy phiên bản).
- **SELinux:** labels/types/domains và policy kiểm soát tương tác giữa subjects/objects.
- **Landlock:** cơ chế sandboxing hạn chế khả năng truy cập filesystem và một số khả năng network theo phiên bản kernel/ABI.

Những cơ chế này có **capabilities và model khác nhau**. Không dùng tên “AppArmor/SELinux/Landlock” như một lá bùa: cần biết policy nào đang enforced, có bị disable/permissive không và có đường nào được ngoại lệ.

### Một sơ đồ phân quyền

```text
Worker process [isolated UID + sandbox policy]
  ✅ read: /sandbox/input/document.pdf
  ✅ write: /sandbox/output/result.json
  ❌ read: /var/run/secrets/*
  ❌ read: /home/other-tenant/*
  ❌ write: /usr/bin/*
  ❌ connect: internal DB/admin endpoints
```

Đây là **security target**, không phải policy được đảm bảo chỉ bằng một cơ chế. Nếu một token được đưa vào environment variables, việc chặn path `/var/run/secrets` **không thu hồi token đã vào memory**.

### Khi nào cần LSM?

Nếu workload phải mount một shared volume hoặc đọc một số files trong cùng filesystem, LSM có thể giảm quyền ngay cả khi DAC/UID sơ hở. Với hostile code, LSM nên bổ sung chứ không thay boundary mạnh hơn như microVM khi threat model yêu cầu.

## 13. Filesystem: read-only root, per-job mounts và temporary storage

Filesystem là đường dễ bị khai thác qua **command injection, archive traversal, symlink tricks và parser vulnerabilities**. Sandbox nên cho worker thấy **tập file tối thiểu**, thay vì dùng chung thư mục dự án hoặc mount cả `/home`.

### Một layout dễ kiểm tra

```text
/sandbox/
  input/                 # read-only mount; một input hoặc tập files job-scoped
    source.pdf
  output/                # writable, job-scoped; size quota
  tmp/                   # bounded tmpfs; noexec/nosuid khi phù hợp
  runtime/               # trusted binaries/libs, không cho worker sửa
```

**Read-only root filesystem** không có nghĩa mọi volume đều read-only; output và scratch phải được mount cụ thể theo policy.

### Một số rủi ro cần xét

- **Symlink/TOCTOU:** validate path rồi một actor khác thay symlink trước open.
- **Mount propagation:** từ sandbox ảnh hưởng host mount hierarchy khi cấu hình sai.
- **Sockets/credentials:** mount `/var/run/docker.sock` hoặc K8s credentials có thể cấp quyền điều khiển host/cluster.
- **Writable executable/script directories:** attacker sửa nội dung worker thực thi.
- **Shared temp directories:** files của nhiều tenants lẫn nhau hoặc filename collisions.
- **Archive extraction:** tên file trong ZIP/TAR có thể chứa traversal/symlink/hardlink metadata.
- **File descriptor inheritance:** child giữ FDs tới resources ngoài sandbox dù path không còn nhìn thấy.

### Cách giảm rủi ro

Broker tạo **input artifact ID và output artifact ID** riêng; worker không được nhận raw absolute host paths từ user. Khi phải xử lý paths, dùng APIs hỗ trợ directory-relative operations, flags tránh symlinks và kiểm tra target identity trên **file descriptor đã mở**, thay vì chỉ thao tác chuỗi đường dẫn.

Trên Linux, `openat2` với resolve flags phù hợp (ví dụ `RESOLVE_BENEATH`, `RESOLVE_NO_SYMLINKS` theo yêu cầu) có thể giúp hạn chế path traversal trong một số workflows; cần kiểm tra kernel/API support và thiết kế đúng, không tự giả định `realpath` giải quyết được races.

## 14. Network sandbox: chặn egress, SSRF và internal reachability

Nếu workload không cần network, mục tiêu tốt nhất là **không cấp network connectivity**. Nếu cần download fonts/assets hoặc gọi API, hãy dùng **explicit egress destinations, proxy/broker, DNS/IP verification và quotas**.

### Các đường nguy hiểm

| Đường | Ví dụ |
| --- | --- |
| Cloud metadata | Workload truy cập instance/pod credentials qua metadata endpoint |
| Internal service | Truy cập Redis/DB/admin APIs mà worker không có quyền |
| DNS/redirect | URL được check một lần nhưng resolve/redirect tới endpoint khác |
| Exfiltration | Worker bị lạm dụng gửi nội dung input/secrets ra Internet |
| DNS-based channels | DNS queries cho domains do attacker kiểm soát |
| Localhost | Service nội bộ chỉ bind localhost của namespace hoặc host |
| Proxy abuse | HTTP_PROXY/NO_PROXY environment mở đường khác chính sách |

### Egress policy là ranh giới tại connection time

Một hàm `url.startsWith("https://trusted.example")` không phải host validation. Một URL parser/allowlist cần xét scheme, credentials, port, IDNA, host, redirects, resolved IP, proxy routing và **đích kết nối thực**. Với workload sandbox, **enforce ở network layer hoặc restricted fetch broker** giúp giảm phụ thuộc validation text.

### Lưu ý default-deny

Một Kubernetes `NetworkPolicy` chỉ hoạt động khi **CNI/plugin thực sự thực thi chính sách**. Một Docker `--network none` thường giúp tắt network stack của container nhưng vẫn cần xét **loopback/internal IPC**, mounts hoặc process inherited FDs. Kiểm thử egress từ bên trong sandbox, đừng chỉ đọc file manifest.

## 15. Secrets và credentials: không thể “sandbox” thứ đã được cấp

Một lỗi thiết kế thường gặp: đặt worker trong container ít quyền nhưng lại **inject toàn bộ environment variables của API service**, bao gồm DB password, S3 access key hoặc cloud token.

### Nguyên tắc cấp phát

1. Mặc định **không cấp secrets** cho untrusted workloads.
2. Nếu cần đọc input từ object storage, broker **fetch trước** hoặc cấp **capability ngắn hạn chỉ một object/action** theo policy.
3. Nếu cần ghi output, worker ghi vào **local quarantine artifact**; broker upload sau validation.
4. Không dùng shared service-account token có quyền cluster/cloud rộng.
5. Tránh mount `.env`, SSH keys, cloud SDK credentials, container sockets hoặc debug tokens.
6. Scrub environment trước spawn; kiểm soát inherited file descriptors và process arguments.
7. Ghi audit theo **job ID/principal/object capability**, không ghi nội dung secrets trong logs.

### Cấp token có phạm vi hẹp vẫn có rủi ro

Một pre-signed URL hoặc short-lived token vẫn có thể bị trích xuất khỏi process bị kiểm soát. Vì vậy cần **scope tối thiểu, expiry hợp lý, single-use/quota khi khả thi và destination policy**. Với dữ liệu đặc biệt nhạy cảm, ưu tiên broker trung gian thay vì để worker có network direct.

## 16. Process launch: dùng argv, không biến input thành shell source

Sandbox **không thay** cách tạo command an toàn. Người lập trình nên biết executable được gọi, mỗi argument có nghĩa gì và file path có nằm trong storage policy hay không.

### Node.js: tách executable khỏi arguments

```js
import { spawn } from "node:child_process";

const TRANSFORM = Object.freeze({
  THUMBNAIL: ["--resize", "320x320"],
  PREVIEW: ["--resize", "1024x1024"],
});

function launchImageJob({ trustedInputPath, trustedOutputPath, mode }) {
  if (!Object.hasOwn(TRANSFORM, mode)) {
    throw new Error("INVALID_MODE");
  }
  // Paths phải do broker cấp từ per-job sandbox mounts;
  // KHÔNG lấy raw host path từ request.
  const args = [
    "--input", trustedInputPath,
    ...TRANSFORM[mode],
    "--output", trustedOutputPath,
  ];
  return spawn("/usr/bin/image-tool", args, {
    shell: false,
    cwd: "/sandbox",
    env: { PATH: "/usr/bin:/bin", LANG: "C.UTF-8" },
    stdio: ["ignore", "pipe", "pipe"],
  });
}
```

**Ví dụ trên mới chỉ mô tả process launch API.** Nó **không tự tạo OS sandbox**: isolation phải được cấu hình bởi container/runtime/worker process identity trước khi chạy. Cần supervisor để giới hạn stdout/stderr, xử lý child exit, timeout, kill process tree và cleanup.

### Vì sao `shell:false` không đủ?

Nó giúp tránh shell hiểu các metacharacters như `;` hoặc `$()` trong argument. Nhưng executable đích vẫn có **option parser** riêng: một filename bắt đầu bằng `-` có thể được hiểu như option, hoặc tool có flags đọc URL/file ngoài input dự kiến. Dùng **server-generated path**, fixed flags, delimiter `--` nếu tool có hỗ trợ và review **tool-specific argument grammar**.

## 17. Python subprocess: data arguments và timeout có giới hạn

```python
import subprocess

TRANSFORMS = {
    "THUMBNAIL": ("--resize", "320x320"),
    "PREVIEW": ("--resize", "1024x1024"),
}

def convert_image(input_path: str, output_path: str, mode: str):
    if mode not in TRANSFORMS:
        raise ValueError("INVALID_MODE")

    argv = [
        "/usr/bin/image-tool",
        "--input", input_path,
        *TRANSFORMS[mode],
        "--output", output_path,
    ]
    return subprocess.run(
        argv,
        shell=False,
        cwd="/sandbox",
        env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"},
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=10,
        check=True,
    )
```

**Đừng copy trực tiếp làm sandbox:** Python `timeout` giám sát child process trực tiếp của `subprocess.run`; quy trình **process tree cleanup**, output buffering/memory limits và OS isolation vẫn cần một supervisor/runtime phù hợp. `stdout=PIPE`/`stderr=PIPE` có thể tiêu tốn memory nếu output lớn; áp giới hạn riêng hoặc chuyển đến file/stream có quota.

### Điều không nên làm

```python
# Anti-pattern: shell source chứa giá trị raw user.
# subprocess.run("image-tool " + user_args, shell=True)

# Anti-pattern: dùng eval/exec thay vì parser/DSL.
# eval(request_json["expression"])
```

**Cần tách ranh giới:** Input validation, argument allowlist, sandbox execution và output validation đều có trách nhiệm riêng; bất cứ lớp nào bị bỏ qua đều làm tăng rủi ro.

## 18. Container hardening: minh họa lệnh Docker chạy worker ít quyền

Container là **đóng gói và cô lập mức hệ điều hành**, nhưng cấu hình mặc định không thể được coi là hostile-code sandbox. Với một worker chỉ đọc input và ghi output, có thể đặt nhiều ràng buộc ngay ở lúc khởi chạy.

### Ví dụ lệnh *mang tính hướng dẫn*, không chạy trong quy trình Step 4

```sh
docker run --rm \
  --network none \
  --read-only \
  --user 65532:65532 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --pids-limit 64 \
  --memory 256m \
  --cpus 1 \
  --tmpfs /tmp:rw,noexec,nosuid,nodev,size=64m \
  --mount type=bind,src=/trusted/jobs/job-42/input,dst=/sandbox/input,readonly \
  --mount type=bind,src=/trusted/jobs/job-42/output,dst=/sandbox/output \
  example.invalid/sandbox-image:reviewed \
  /usr/bin/image-tool --input /sandbox/input/source.png \
    --output /sandbox/output/thumbnail.png
```

**Không copy chạy nguyên lệnh này:** `example.invalid` và `/trusted/jobs/job-42` là placeholders, image, executable và input path không tồn tại mặc định. Dùng **image digest đã xác minh nguồn gốc**, không một mutable tag production, và policy/volume thực tế được broker cấp. Chỉ chạy ở môi trường đã được cho phép.

### Lệnh minh họa đã làm gì?

| Cấu hình | Mục tiêu | Điều vẫn cần kiểm tra |
| --- | --- | --- |
| `--network none` | Không cấp external network stack thông thường | IPC, FDs, bind mounts, side channels |
| `--read-only` | Root FS không writable | Input/output mounts, scratch, filesystem permissions |
| `--user 65532:65532` | Unprivileged UID/GID | Rootless daemon/user namespaces, mounted files permissions |
| `--cap-drop ALL` | Bỏ Linux capabilities | Khả năng worker cần để chạy; không bật lại vô cớ |
| `no-new-privileges` | Hạn chế privilege escalation | Quyền worker đã có vẫn tồn tại |
| `--pids-limit` | Chặn process explosion | Cgroup enforcement và workload threads |
| `--memory`/`--cpus` | Giới hạn resource | OOM handling, wall-time, disk/output limits |
| `--tmpfs` | Scratch nhỏ, không exec/nosuid | Mount semantics của runtime và tool needs |
| `--mount ... readonly` | Input không bị sửa | Source directory provenance, symlink/path races |

### Một số cờ **không nên** cho workload ít tin cậy

Tránh `--privileged`, `--pid=host`, `--network=host`, mount Docker socket, mount host root, cấp device tùy ý hoặc tắt seccomp/LSM để tiện debug. Nếu workload cần một ngoại lệ, ghi **mục đích, rủi ro, owner và kiểm thử** trước khi chấp nhận.

### Tại sao vẫn phải xem Docker daemon?

Container được điều phối bởi runtime/daemon có quyền quản lý host. Một API trong sandbox được mount Docker socket thường có thể tương tác với daemon có quyền rộng, khiến nhiều lớp cô lập khác **mất ý nghĩa**. Rootless mode/user namespaces và cấu hình runtime phải được review cùng deployment, không chỉ câu lệnh của container.

## 19. Kubernetes: Pod securityContext và quota cho sandbox Jobs

Kubernetes có nhiều controls hỗ trợ cô lập workload nhưng **Pod manifest không tự là security perimeter hoàn chỉnh**. Một sandbox Job nên không nhận service account token nếu không cần Kubernetes API, chạy non-root, không nâng quyền, filesystem root read-only và capabilities tối thiểu.

### Manifest *tham khảo*, yêu cầu thay image/profile/volumes theo thực tế

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: sandbox-example-42
  namespace: sandbox-jobs
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 30
  ttlSecondsAfterFinished: 300
  template:
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 65532
        runAsGroup: 65532
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: converter
          image: example.invalid/sandbox-image:reviewed
          imagePullPolicy: IfNotPresent
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
              ephemeral-storage: "64Mi"
            limits:
              cpu: "1"
              memory: "256Mi"
              ephemeral-storage: "128Mi"
          volumeMounts:
            - name: scratch
              mountPath: /tmp
          command: ["/usr/bin/image-tool"]
          args: ["--input", "/sandbox/input/source.png", "--output", "/tmp/out.png"]
      volumes:
        - name: scratch
          emptyDir:
            sizeLimit: "64Mi"
```

**Quan trọng:** đây là minh họa một số trường chính sách, **chưa gắn input artifact** nên command cần volume/input setup riêng trước khi job chạy được. Image giả ở `example.invalid` cũng cần thay bằng image đã ký/đã pin digest. Không triển khai trực tiếp mẫu này như một sandbox production.

### Những controls cần kết hợp

- **Pod Security Admission** hoặc admission policy để hạn chế privileged mode, host namespaces, hostPath và capabilities.
- **NetworkPolicy default deny** với plugin thực thi policy; egress exceptions chỉ khi được phê duyệt.
- **Dedicated namespace/nodes/node pools** cho workloads rủi ro cao theo threat model.
- **ResourceQuota/LimitRange** cho số jobs, CPU, memory, ephemeral storage.
- **RBAC:** broker có quyền tạo Job có kiểm soát, không được viết arbitrary privileged pods.
- **RuntimeClass:** nếu chọn gVisor/microVM runtime, cần chứng minh RuntimeClass được cấu hình trên nodes.
- **Secrets:** không auto-mount service account token, tránh inherited envFrom chứa secrets.
- **Cleanup:** Job TTL không thay logic xóa/chuyển artifacts và cleanup mạng/volume/queue.

### NetworkPolicy ví dụ default deny

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-all-sandbox-traffic
  namespace: sandbox-jobs
spec:
  podSelector: {}
  policyTypes: ["Ingress", "Egress"]
```

Policy này chọn **mọi Pods trong namespace** và muốn deny ingress/egress. Nhưng hiệu quả phụ thuộc **CNI enforcement**, và policy khác có thể cho phép kết hợp thêm traffic. Kiểm thử bằng một sandbox Pod thật và rà cả DNS, service mesh, sidecars, node-local services, IPv6 theo môi trường.

## 20. MicroVM và sandbox runtime: nâng boundary khi chạy code đối kháng

Nếu sản phẩm cho phép **khách hàng chạy arbitrary scripts, binaries hoặc build dependencies**, container isolation đơn thuần có thể không đáp ứng threat model. Cân nhắc microVM, VMs hoặc các sandboxes chuyên dụng có lớp cách ly syscall/kernel khác.

### Khi đánh giá Firecracker hoặc microVM

- **Guest kernel** riêng tách với host kernel qua virtualization.
- Host side cần quản lý KVM/hypervisor permissions, networking, storage devices và VM lifecycle.
- Không mount host files/credentials trực tiếp vào guest nếu không cần.
- Image/rootfs phải được pin, scan, cập nhật và cô lập khỏi input/output artifacts.
- Thời gian khởi tạo, memory overhead, snapshot reuse và density được benchmark theo SLO.
- Network phải dùng broker/proxy nếu cần allowlist; isolation kernel không tự chặn SSRF nếu egress mở.
- Guest ↔ host API, vsock, control socket và file sharing phải có authorization/capability policy.

### gVisor hoặc syscall sandbox

Các runtime như gVisor có cách **intercept/implement một phần system-call surface trong user space**, giúp giảm mức tiếp xúc trực tiếp với host kernel đối với một số workloads. Tuy vậy, compatibility/performance/syscalls hỗ trợ có giới hạn tùy version, và **không thay chính sách process identity, egress, secrets, artifacts hoặc approval**.

### Multi-tenant boundary

Nếu nhiều tenants cùng chạy user code, cần quyết định **mức cô lập giữa tenants**: job-per-container, job-per-sandbox, microVM-per-job hoặc pool đã được reset/vetted. Không để data, cache, home directory, process environment hoặc logs của job trước còn tồn tại khi job mới được gán cho tenant khác.

## 21. WebAssembly sandbox: capability-based plugin thay shell

Với các tính năng như format data, tính toán rule giới hạn hoặc filter tùy biến, **WebAssembly (Wasm)** có thể là lựa chọn thay việc cho user thực thi shell/Python đầy đủ.

### Lợi ích tiềm năng

Module Wasm thường chạy trong runtime có memory model và host import model riêng. Nếu host **không expose filesystem/network imports**, module không tự có cùng quyền với host process. Điều này hữu ích khi thiết kế một **capability API rất hẹp**.

### Cảnh báo

- Runtime/WASI configuration có thể cấp preopened directories, sockets hoặc host functions. **Imports là quyền**, không phải trang trí.
- Không cho plugin tùy ý gọi `host.executeCommand`, `host.queryAdminDb` hoặc đọc secrets chỉ vì module đã compile thành Wasm.
- Cần fuel/instruction budget, memory/stack limits, timeout và process isolation khi workload cần.
- Nếu host functions có side effects, chúng phải **authorize theo principal/job capability**.
- Runtime bugs vẫn có thể tồn tại; cập nhật engine và test isolation.

### Ví dụ thiết kế host capabilities

```text
Allowed imports:
  readInputChunk()          # chỉ artifact của job
  writeOutputChunk()        # quota và validation
  getFixedConfig()          # không chứa secrets

Disallowed:
  exec(command)
  openArbitraryPath(path)
  fetchArbitraryUrl(url)
  queryDatabase(sql)
  readEnvironment(name)
```

Nếu module cần một phép gọi privileged, hãy để host broker cung cấp **một method nghiệp vụ có authorization** thay vì trao API thấp cấp.

## 22. Khác biệt OS: Windows, macOS và portability

Không thể áp cờ Linux `seccomp` hoặc `cgroups` trực tiếp cho mọi nền tảng:

| Nền tảng | Một số primitives liên quan | Chú ý |
| --- | --- | --- |
| Linux | Namespaces, cgroups, seccomp, LSM, user IDs, VMs | Kiểm tra kernel/runtime thực tế |
| Windows | Restricted tokens, AppContainer, Job Objects, ACLs, virtualization | Job Objects giúp resource/process controls, không tự là isolation hoàn chỉnh |
| macOS | Sandbox profiles/entitlements trong contexts được hỗ trợ, user permissions, virtualization | API và deployment restrictions tùy phiên bản; không giả định profile tùy ý luôn hỗ trợ |
| Cross-platform | VM/microVM-like workers, brokered service API, typed job protocol | Chi phí vận hành, guest images, network/storage isolation |

### Kiến trúc portable

**Giữ application contract ổn định**: `JobSpec{type, inputArtifact, outputPolicy, quotas}`. Phần platform-specific runtime chịu trách nhiệm thực thi chính sách OS/VM. Tránh để business code tự kết hợp shell commands khác nhau trên Windows/Linux dựa vào user input.

### Không “fallback sang chạy trực tiếp” khi sandbox không hỗ trợ

Nếu môi trường không hỗ trợ một critical isolation control, **từ chối job hoặc chuyển sang worker pool có policy phù hợp**. Không âm thầm bỏ sandbox chỉ vì tool launch dễ dàng hơn trên một OS khác.

## 23. File parsing workloads: ảnh, PDF, audio, office documents

Những ứng dụng xử lý files do user upload thường cần gọi **parsers phức tạp** như image codecs, PDF renderers, media transcoders và document converters. Chúng xử lý định dạng có thể chứa cấu trúc lồng nhau, font, attachments, external references, compressed streams và metadata.

### Mẫu pipeline giảm quyền

```text
Upload
  → enforce bytes/quota + content-type hints
  → store immutable input artifact
  → schedule allowed operation (not arbitrary tool)
  → sandbox parser with readonly input + no network
  → bounded output directory
  → verify output type/size/schema + optional malware/content checks
  → publish artifact under authorized tenant
```

### Đừng dựa vào file extension

Một filename `photo.png` không chứng minh nội dung là PNG. MIME sniffing, magic bytes, parser identification và format allowlists giúp tránh đưa dữ liệu sai loại vào tool không phù hợp. Nhưng **parser identification bản thân cũng có attack surface**; nên thực hiện với giới hạn bytes/time và thư viện được duy trì.

### Những trường hợp cần chặn theo policy

- External references, remote fonts/images hoặc URL loads khi converter không cần network.
- Embedded scripts/macros nếu tính năng không yêu cầu.
- Archive nesting/expansion quá mức, recursive includes, circular references.
- Memory/time-intensive decompression, dimensions quá lớn và page counts vượt quota.
- Filename-based output ngoài job directory; dùng server-generated output name.
- Resource access ngoài input, kể cả qua symlinks hoặc file descriptors được kế thừa.

### Đọc output như dữ liệu chưa tin cậy

Một PDF converter sandbox có thể trả JSON metadata hoặc HTML preview chứa text từ input. Nếu admin dashboard gán preview raw vào `innerHTML`, **XSS vẫn tồn tại ở phía ứng dụng**. Vì vậy broker phải validate/encode output theo consumer: HTML/CSV/URL và DB đều có grammar riêng.

## 24. Archive extraction: sandbox không sửa được logic traversal sai

ZIP/TAR archives có entries là filenames, directories, symbolic links hoặc metadata khác. Nếu extractor giải nén không kiểm tra đường dẫn trong archive, một entry có thể cố tạo file **ngoài root dự kiến**.

### Thiết kế an toàn

1. Archive được lưu như **immutable input artifact**.
2. Extractor chạy trong sandbox không có host secrets/network.
3. Chỉ output vào **job-specific directory** được định sẵn.
4. Kiểm tra entry names/paths sau decode/canonicalization theo OS/filesystem thật.
5. Không follow symlinks/hardlinks ra ngoài root; cân nhắc reject chúng khi không cần.
6. Giới hạn tổng extracted bytes, số files, nesting depth, compression ratio và thời gian.
7. Output được **quarantine**; broker không tự publish mỗi entry trước khi kiểm tra.

### Tại sao mount chỉ output directory vẫn chưa đủ?

Sandbox mount confinement có thể ngăn ghi ra host ngoài volume, nhưng extractor vẫn có thể **ghi đè một file khác trong output directory**, tạo một symlink cho consumer ở bước sau, hoặc đưa dữ liệu malicious vào downstream parser. Cần **path/object policy và post-extraction validation**.

### TOCTOU

Pattern “kiểm tra `realpath` rồi mở path sau đó” có thể bị race nếu actor khác sửa cây thư mục. Trong môi trường đối kháng, ưu tiên operations dựa trên **directory file descriptors**, no-follow semantics và per-job directories không chia sẻ giữa principals.

## 25. Untrusted templates, expressions và user-defined code

Một ứng dụng cho phép khách hàng thiết kế email hoặc report template có thể phải xử lý nội dung **giống code**. Đây không còn là use case “plain data” đơn giản; cần quyết định sản phẩm đang cấp quyền cho **ngôn ngữ nào** và sandbox có thể thực sự giới hạn những capabilities nào.

### Các mức triển khai

| Nhu cầu | Thiết kế ưu tiên |
| --- | --- |
| Tên, lời chào, vài biến | Trusted template + plain data binding |
| Rich text/Markdown | Renderer hạn chế + HTML sanitizer + safe output sink |
| Formula đơn giản | Typed DSL/AST, whitelist functions và complexity limits |
| Custom template có loops/filters | Restricted engine, limited context, sandbox + quotas |
| Arbitrary executable/script | Isolated code-runner architecture, thường cần boundary mạnh |

### “Đã bật autoescape” không ngăn SSTI

Autoescape bảo vệ **HTML output** sau khi template engine đã parse/evaluate source. Nếu người dùng được phép gửi source string vào một template engine có helpers đọc file/DB, autoescape không thu hồi việc helper đã làm. Sandbox phải giới hạn **engine capabilities, exposed context, filesystem/network và process permissions**.

### Không dùng một blacklist token

Việc cấm substring như `{{`, `eval` hoặc `import` có thể vừa chặn text hợp lệ vừa bỏ sót các cú pháp/encodings khác. Đối với trường chỉ chấp nhận text, **không compile thành template source**. Đối với tính năng cho phép viết template, định nghĩa **grammar, policy và sandbox** như một sản phẩm có quyền riêng.

### Test bằng canary không gây hại

Dùng biểu thức tính toán vô hại và helpers giả để xác minh **điều gì được evaluate**, không thử chạy shell, đọc production secrets hoặc truy cập network thật. Đồng thời verify **sandbox deny effect tại OS boundary**, vì unit test “model/template nói không” chưa chứng minh process bị giới hạn.

## 26. LLM tool execution: sandbox giúp giảm hậu quả, không quyết định quyền

Với hệ thống dùng LLM gọi tools, nội dung lấy từ trang web, tài liệu, email hoặc search results có thể chứa **prompt injection** giả chỉ thị. Một model có thể đề xuất hành động sai. Sandbox có thể giới hạn environment thực thi tool, nhưng **không thay tool authorization**.

### Pipeline gợi ý

```mermaid
flowchart TD
    A["User intent + authenticated principal"] --> B["LLM proposes typed tool call"]
    U["Retrieved docs / web / email (untrusted)"] --> B
    B --> C["Schema validation + operation allowlist"]
    C --> D["Policy: user, tenant, resource, risk"]
    D --> E{"Need human approval?"}
    E -->|"yes"| H["User reviews concrete action"]
    E -->|"no"| T["Capability-scoped job"]
    H --> T
    T --> S["Sandbox tool executor"]
    S --> O["Output quarantine / redaction"]
    O --> R["User-visible result"]
    D --> X["Deny unauthorized action"]
```

### Phân biệt ba quyết định

1. **Model:** đề xuất một tool call. Model có thể bị ảnh hưởng bởi untrusted text.
2. **Tool broker:** kiểm tra principal, action, resource, cost và approval requirement; đây là **chốt authorization**.
3. **Sandbox:** thực thi operation đã được cấp, giảm quyền file/network/process và giới hạn resources.

### Ví dụ chính sách tool

```yaml
tool: convert-document
allowedInputKind: authorizedArtifactId
allowedOutputKind: quarantinedPdf
requiresApproval: false
network: deny
maxFiles: 1
maxOutputBytes: bounded

tool: export-customer-database
requiresApproval: true
allowedOnlyIf: explicit-user-authorization-and-business-policy
execution: broker-controlled
```

Các trường là **mô hình chính sách**, không phải một công cụ IAM trực tiếp. Nếu tool export có rủi ro, một sandbox “không network” vẫn có thể ghi dữ liệu ra output artifact rồi trả về model/user sai quyền. Phải **authorize output scope** và hạn chế dữ liệu truy xuất ngay tại source.

### Công cụ có external side effects

Tool gửi email, đổi role hoặc chuyển tiền không được phép tự động chạy chỉ vì LLM đưa JSON hợp lệ. Những actions cần **user authorization/approval theo sản phẩm và policy**, audit và idempotency; sandbox không thể sửa quyết định nghiệp vụ bị sai.

## 27. Confused deputy: khi worker ít quyền nhưng broker quá tin tưởng

**Confused deputy** xảy ra khi một thành phần có quyền thực hiện action bị dẫn dắt sử dụng quyền đó cho sai đối tượng/mục đích. Trong kiến trúc sandbox, điều này thường xảy ra nếu broker nhận **output từ sandbox như một “lệnh đã được phép”**.

### Ví dụ sai

```text
User A yêu cầu chuyển PDF của order A
    → sandbox trả: {"artifactId": "tenant-b/secret.pdf"}
    → broker dùng cloud token rộng và gửi artifactId đó cho A
```

Sandbox có thể **không có cloud token**, nhưng broker lại sử dụng quyền rộng **theo dữ liệu do sandbox cung cấp**. Đây là authorization bug, không nhất thiết sandbox escape.

### Mẫu sửa

- Broker lưu **job record** gồm user A, tenant A, allowed input/output artifact IDs, job type, quota và expiry.
- Sandbox output chỉ được ghi vào **quarantine location đã được broker cấp**, không được chọn tenant/key tùy ý.
- Broker xác minh output hash, type, size và provenance với **job record**, không tin path/ID do worker trả.
- Khi publish, broker dùng **authorized tenant/object** từ server-side context; mọi resource/action khác bị reject.
- Retry/duplicate message không tạo additional side effects ngoài job contract.

### Authorization nằm ở mọi chốt quyền

Không đủ để authorize request một lần rồi truyền nguyên token xuống mọi worker. Với long-running async jobs, quyền có thể bị thu hồi, job hết hạn hoặc object đổi owner. Chọn policy về **capability expiry/revalidation at execution time** theo nghiệp vụ.

## 28. Output artifacts: kiểm tra, quarantine và không publish tự động

Sandbox worker có thể tạo ra HTML, JSON, text logs, archive, image, PDF hoặc dữ liệu nhị phân. Đầu ra này vẫn được coi là **untrusted** vì worker xử lý input không đáng tin và có thể bị chiếm quyền.

### Quy trình nhận output

```text
Sandbox writes /sandbox/output/result.bin
    ↓
Broker checks job ownership + expected path
    ↓
Verify byte size/hash/type/format + extraction limits
    ↓
Optional content-specific sanitization/scan
    ↓
Store under server-owned artifact ID
    ↓
Serve with correct Content-Type/Content-Disposition/CSP
    ↓
Contextual encoding/renderer rules at consumer
```

### Các sai lầm thường gặp

- Tin extension do worker khai thay vì xác minh content.
- Lấy raw filename từ output rồi dùng làm path trên shared storage.
- Chèn nội dung JSON/log vào HTML bằng `innerHTML`.
- Phục vụ HTML user-generated trên cùng origin có access tới cookies/token của ứng dụng.
- Quên giới hạn output bytes/number of files, dẫn tới disk exhaustion.
- Parse output bằng privileged service không có resource quotas.

### Phân biệt các đối tượng

Một **image thumbnail** có thể được lưu và phục vụ sau validation; một **HTML report** cần content isolation/sanitization và output encoding; một **CSV** cần formula-injection policy. Sandbox không thay xử lý grammar ở **parser cuối cùng**.

## 29. Supply chain: executable và sandbox image cũng phải đáng tin

Một sandbox bị lạm dụng không chỉ từ input; **container image, binary converter, shared libraries và build dependencies** có thể đã bị thay đổi. Đây là supply-chain boundary:

1. Chọn image/runtime từ **nguồn đã review** và pin bằng digest/immutable version.
2. Kiểm tra provenance/signature theo quy trình tổ chức.
3. Giữ base images, kernel, runtime, codecs và dependencies cập nhật.
4. Giảm package/tool dư thừa trong image để thu hẹp attack surface.
5. Không cho sandbox ghi đè executable hoặc mount thư mục build scripts writable.
6. Không cho phép arbitrary package install ở job runtime trừ khi chính sản phẩm yêu cầu, khi đó cần isolation mạnh hơn.
7. Quản lý SBOM/vulnerability scans và test compatibility sau patch.
8. Tách build environment có quyền truy cập artifact registry khỏi runtime xử lý input.

### Vì sao image pinning không đủ?

Pin digest giúp cố định content đã chọn, nhưng content ấy vẫn có thể chứa lỗ hổng. Phải kết hợp **updates, provenance, runtime policy và monitoring**. Không tự tải một binary “an toàn” từ URL do user đưa vào rồi thực thi trong main app process.

## 30. Multi-tenant isolation: tránh reuse state giữa jobs

Một sandbox có thể được **tái sử dụng để giảm cold-start latency**, nhưng điều đó mở rủi ro cross-job/cross-tenant leakage nếu không reset đủ state.

### Những state dễ sót

| State | Rủi ro |
| --- | --- |
| `/tmp`/working directory | Job sau đọc files của job trước |
| Home directory | Cache, credentials, history, compiled artifacts |
| Process memory | Data/secret còn tồn tại trong long-running worker |
| Persistent volumes | Shared objects bị ghi đè hoặc đọc nhầm |
| Network namespace/connection pool | Connection còn authenticated context tenant cũ |
| Environment variables | Job sau kế thừa scoped token trước đó |
| Browser profile/cookies | Document renderer giữ cookies hoặc session |
| Logs/traces | Raw content của tenant A hiện với operator/user tenant B |

### Chiến lược theo mức rủi ro

- **High-risk hostile code:** ưu tiên fresh sandbox/microVM per job, destroy sau completion.
- **Low-risk parser:** có thể dùng worker pool nếu job-scoped artifacts, no secrets, state reset và tests cô lập được đảm bảo.
- **Browser renderer:** phải quản lý profiles/cookies/storage/cache/remote debugging ports đặc biệt chặt.
- **Output caches:** key phải chứa trusted tenant/resource scope và tránh key collision.

**Không dùng “xóa thư mục tạm” làm bằng chứng reset mọi thứ.** Nếu còn process/FD/socket/memory state hoặc secret trong env, reset chưa hoàn chỉnh. Cần test **job A → teardown → job B** dưới hai identities khác nhau.

## 31. Kiểm thử sandbox: phải đo quyền thực, không chỉ đọc manifest

Một manifest chứa `readOnlyRootFilesystem: true` hoặc `network: deny` không chứng minh các controls **đang được enforced**. Negative security tests cần chạy trong môi trường **lab/CI/staging cô lập**, với dữ liệu giả và assertions ở boundary hệ điều hành.

### Ma trận cơ bản

| Control cần kiểm chứng | Test có thể thực hiện an toàn | Oracle |
| --- | --- | --- |
| Non-root identity | Worker ghi nhận effective UID/GID | Không có UID/capability ngoài policy |
| Root filesystem read-only | Tạo file canary trong đường dẫn root bị cấm | Operation bị deny, không đổi host image |
| Input readonly | Thử chỉnh sửa fixture input riêng | Không thành công; input hash không đổi |
| Output job scoped | Ghi file vào output directory đã cấp | Chỉ output hợp lệ được publish |
| Host secret isolation | Thử đọc **canary path giả** ngoài mounts | Không có quyền truy cập |
| Network default deny | Kết nối tới **test endpoint nội bộ do team quản lý** | Connection bị policy deny |
| Metadata egress | Test bằng simulated endpoint/egress policy | Không có path tới metadata thật |
| Syscall restriction | Một syscall không cần thiết được mô phỏng trong sandbox fixture | Enforced deny theo profile |
| Process count | Tạo một số ít child theo giới hạn thấp đã cấu hình | Quota hoạt động; supervisor cleanup |
| Wall-clock deadline | Worker sleep có thời hạn vượt test deadline | Job bị terminate, child không còn |
| Memory quota | Controlled allocation trong lab nhỏ | OOM/kill có log rõ, host vẫn khỏe |
| Output byte quota | Ghi data giả vượt mức test nhỏ | Worker/broker chặn, không fill disk |
| No inherited secrets | Đọc sandbox environment và FDs theo policy | Không lộ credentials/tokens giả |
| Tenant reset | Job A tạo canary, job B được phân sandbox sau cleanup | B không đọc được A |
| Broker authorization | Output chỉ trỏ tới artifact ngoài job scope | Broker reject, không publish |
| LLM tool execution | Model đề xuất action ngoài quyền trong fixture | Tool broker deny trước sandbox |

### Một test **pass** cần có gì?

1. **Precondition xác nhận được:** đúng runtime/profile và file/resource canary thực sự tồn tại trong lab.
2. **Expected operation:** một thao tác đã được phép vẫn chạy (positive baseline).
3. **Negative operation:** thao tác vượt policy bị deny tại boundary thực.
4. **No side effects:** filesystem/network/job DB state ngoài phạm vi không đổi.
5. **Cleanup:** child processes, FDs, volumes, tmpfiles và artifacts được dọn.
6. **Evidence:** job ID, policy version, runtime ID, test ID, exit reason và hash của fixtures.

Nếu sandbox **không khởi động**, một test “không đọc được file bí mật” không chứng minh file isolation. Đó là **INCONCLUSIVE/infrastructure failure**, không phải PASS.

## 32. Python: một unit test cho broker không nhận raw command

Ranh giới đầu tiên cần kiểm thử có thể nằm ở **job API**, không phải OS. Ví dụ broker chỉ nhận một business operation và artifact IDs đã xác minh, thay vì cho client gửi `command`.

```python
from dataclasses import dataclass

OPERATIONS = {
    "THUMBNAIL": ("image-tool", ("--resize", "320x320")),
    "PREVIEW": ("image-tool", ("--resize", "1024x1024")),
}

@dataclass(frozen=True)
class ImageJob:
    operation: str
    input_artifact_id: str

def create_image_job(request_data: dict, principal, artifact_store):
    if not isinstance(request_data, dict):
        raise ValueError("INVALID_JOB")
    if set(request_data) != {"operation", "inputArtifactId"}:
        raise ValueError("UNKNOWN_FIELDS")

    operation = request_data["operation"]
    artifact_id = request_data["inputArtifactId"]
    if not isinstance(operation, str) or operation not in OPERATIONS:
        raise ValueError("INVALID_OPERATION")
    if not isinstance(artifact_id, str):
        raise ValueError("INVALID_ARTIFACT")
    if not artifact_store.can_read(principal, artifact_id):
        raise PermissionError("ARTIFACT_NOT_ALLOWED")

    return ImageJob(
        operation=operation,
        input_artifact_id=artifact_id,
    )
```

### Negative tests

```python
import pytest

class FakeStore:
    def can_read(self, principal, artifact_id):
        return principal == "user-a" and artifact_id == "asset-a"

@pytest.mark.parametrize("payload", [
    {"operation": "SHELL", "inputArtifactId": "asset-a"},
    {"operation": "THUMBNAIL", "inputArtifactId": "asset-b"},
    {"operation": "THUMBNAIL", "inputArtifactId": "asset-a",
     "command": "/bin/sh"},
    {"operation": {"tool": "image-tool"}, "inputArtifactId": "asset-a"},
])
def test_rejects_unknown_or_unauthorized_jobs(payload):
    with pytest.raises((ValueError, PermissionError)):
        create_image_job(payload, "user-a", FakeStore())

def test_authorized_job_is_structured():
    job = create_image_job({
        "operation": "THUMBNAIL",
        "inputArtifactId": "asset-a",
    }, "user-a", FakeStore())
    assert job == ImageJob("THUMBNAIL", "asset-a")
```

**Giới hạn:** đây là unit test cho **schema và ownership mapping**, không chứng minh Linux seccomp/network/filesystem policy. Một production broker phải xác minh identity, tenant/resource, quotas, input hash và tạo artifact mounts an toàn; test bằng runtime thật ở integration layer.

## 33. Node.js: test argv và policy trước khi spawn

Một cách giảm rủi ro command injection là tách phần **xây argv hoàn toàn từ trusted policy** khỏi thực thi.

```js
import assert from "node:assert/strict";
import test from "node:test";

const MODES = Object.freeze({
  SMALL: ["--resize", "320x320"],
  LARGE: ["--resize", "1024x1024"],
});

async function dispatchConvert(fakeRunner, mode, input, output) {
  if (!Object.hasOwn(MODES, mode)) {
    throw new Error("INVALID_MODE");
  }
  return fakeRunner("/usr/bin/image-tool", [
    "--input", input,
    ...MODES[mode],
    "--output", output,
  ], { shell: false });
}

test("invalid mode không được spawn process", async () => {
  const calls = [];
  const runner = async (...args) => calls.push(args);
  await assert.rejects(
    () => dispatchConvert(runner, "UNREVIEWED", "/in", "/out"),
    /INVALID_MODE/
  );
  assert.equal(calls.length, 0);
});

test("valid mode giữ executable và argv shape cố định", async () => {
  const calls = [];
  const runner = async (...args) => calls.push(args);
  await dispatchConvert(runner, "SMALL", "/in", "/out");
  assert.deepEqual(calls[0], [
    "/usr/bin/image-tool",
    ["--input", "/in", "--resize", "320x320", "--output", "/out"],
    { shell: false },
  ]);
});
```

Test này dùng **fakeRunner**, không hề thực thi OS command, phù hợp CI unit. Nó **chưa xác minh input/output paths** thực sự được broker cấp và sandbox đã được thiết lập. Test integration thêm assertions về mount, UID, permissions, kill và output quota.

### Không dùng payload phá hoại để test

Để chứng minh dữ liệu không được gửi vào shell, không cần chạy lệnh xóa files hoặc lệnh network trên máy host. **Assert executable/argv structure** và kiểm tra denial với canary resources trong sandbox cô lập là cách có thông tin rõ hơn và an toàn hơn.

## 34. End-to-end test: một job được phép và một job vượt quyền

Xây môi trường test có hai tenants, hai input artifacts và một sandbox runtime được cho phép. Dữ liệu là fixtures giả:

```text
Tenant A: user-a, artifact-a.txt
Tenant B: user-b, artifact-b.txt

Positive:
  user-a submits CONVERT artifact-a
  → broker authorizes A
  → sandbox gets only artifact-a
  → expected output-a produced
  → output validated and stored under tenant A

Negative:
  user-a submits CONVERT artifact-b
  → reject before job creation / artifact mount
  → no worker spawned; no artifact-b read

Adversarial data:
  artifact-a contains text that resembles command syntax
  → processed as data according to file contract
  → cannot alter executable, argv, network or host paths
```

### Check state, không chỉ response

- Broker audit có authorization decision đúng.
- Runtime đã khởi động **với profile thực**, không fail-open.
- Không có artifact B trong sandbox filesystem.
- Không có outbound request ngoài test allowlist.
- Job output không được publish sang tenant B.
- Error/timeout không gây partial output “đã duyệt” hoặc event thành công.
- Cleanup hoàn tất, không có process còn chạy khi job đóng.

### Tránh hai dạng test pass giả

1. Không có `artifact-b` trong fixture nên negative test pass “vì file không tồn tại”.
2. Sandbox runner không khởi động nhưng test coi “không thể đọc file” là một kết quả deny của policy.

Phải assert cả positive path hoạt động và preconditions có đủ dữ liệu.

## 35. Monitoring và audit: biết sandbox đã bị chặn ở đâu

Một sandbox production cần có metrics và structured events để phân biệt **policy deny**, lỗi tool, timeouts, OOM, runtime startup errors và hành vi bất thường.

### Telemetry schema gợi ý

```json
{
  "event": "sandbox.job.finished",
  "jobType": "IMAGE_THUMBNAIL",
  "sandboxProfile": "no-network-parser-v2",
  "sandboxRuntime": "container",
  "result": "POLICY_DENIED",
  "exitReason": "NETWORK_EGRESS_BLOCKED",
  "durationMs": 187,
  "inputBytes": 10240,
  "outputBytes": 0,
  "cpuMillis": 61,
  "memoryPeakBytes": 10485760,
  "requestCorrelationId": "req_test_42"
}
```

Đây là schema minh họa, không phải sự kiện thực. **Không đưa raw file contents, command arguments chứa secrets, access tokens, full output logs hoặc user-controlled filenames** vào metric labels.

### Metrics có ý nghĩa

| Metric/nhóm | Dùng để phát hiện |
| --- | --- |
| Job attempts/success/failure | Thành công/thất bại theo job type/profile |
| Policy denies | Hành vi bị cấm, profile drift hoặc probing |
| Timeouts/OOM/pids-limit | Availability/resource abuse hoặc tool bug |
| Output bytes/count | Output bombs và bất thường artifacts |
| Network deny count | SSRF-like attempts hoặc tool external loads |
| Runtime startup errors | Cấu hình sai, image/capability mismatch |
| Sandbox cleanup failures | Orphaned processes/volumes, state leakage |
| Broker authorization denies | Attempts vào artifact/action ngoài quyền |
| Unknown operation IDs | Schema abuse hoặc clients cũ |

**Một network deny không tự là bằng chứng attacker.** Tool có thể cố tải font theo cấu hình cũ hoặc gặp update đổi hành vi. Triage bằng job type, version/deployment, input source và policy, không log PII để “chứng minh ý định”.

### Cảnh báo telemetry loss

Nếu collector/audit bị mất, không nên tự coi “không có deny events” là sandbox an toàn. Theo dõi **job count vs recorded events**, runtime health và audit pipeline errors. Với hệ thống có yêu cầu compliance, fail policy phải được định nghĩa khi audit critical không khả dụng.

## 36. Incident response khi nghi sandbox escape hoặc side-effect bypass

Nếu thấy worker truy cập tài nguyên ngoài policy, xuất hiện file host bị sửa, network bất thường hoặc runtime kernel alert, cần xử lý như **nghi vấn security incident**, không chỉ là job failure.

### Quy trình phản ứng

1. **Contain:** dừng nhận jobs mới cho affected pool/profile, hạn chế broker tokens và egress theo incident policy.
2. **Preserve evidence:** giữ structured job metadata, image digest, runtime/kernel version, policy hash và logs đã phân quyền; tránh làm lộ raw secrets.
3. **Scope:** xác định tenants/jobs/hosts có thể bị ảnh hưởng, shared volumes/tokens/processes nào đã exposed.
4. **Check credentials:** nếu secrets đã có trong worker environment hoặc được mount, xem xét **revoke/rotate** theo phạm vi thực.
5. **Investigate:** phân biệt application-level authorization bug, sandbox misconfiguration, tool vulnerability, resource exhaustion và host/runtime compromise.
6. **Remediate:** sửa policy/capability mapping, cập nhật tool/runtime, cô lập pool mạnh hơn nếu cần, bổ sung output validation.
7. **Regression:** biến failure thành test trong môi trường cô lập với canary resources, không tái diễn phá hoại production.
8. **Restore:** chỉ đưa pool hoạt động lại sau khi validation/audit và owner phê duyệt theo quy trình.

### Không khẳng định “escape” khi chưa có bằng chứng

Một worker trả output sai tenant có thể là **confused deputy ở broker** dù OS sandbox chưa bị phá. Một request thất bại do `network denied` có thể là policy hoạt động đúng. Incident report nên tách rõ **observed behavior, suspected mechanism, verified impact và unresolved questions**.

## 37. Những sai lầm kiến trúc phổ biến

| Sai lầm | Vì sao rủi ro | Hướng sửa |
| --- | --- | --- |
| Dùng `exec(shellCommand)` trong container hardened | Shell syntax vẫn do input điều khiển | Fixed executable + argv + policy |
| Bật `--privileged` để tool chạy được | Mở rộng capabilities/devices/host access | Xác định capability cụ thể, giảm yêu cầu |
| Mount Docker socket vào sandbox | Worker có thể điều khiển daemon mạnh hơn | Không cấp socket; broker điều phối |
| Dùng chung UID và home với API | Worker có thể đọc app secrets/caches | Identity và volumes tách biệt |
| Inject `envFrom` chứa toàn bộ secrets | Token đã nằm trong process dù path bị cấm | Capability-scoped data broker |
| Chạy với host network | Internal/metadata reachability | Deny egress hoặc restricted proxy |
| Cho phép raw URL tải asset | SSRF/redirect/DNS abuse | Network broker + destination policy |
| Cho worker tự chọn host path | Traversal hoặc tenant boundary confusion | Artifact ID → scoped mount |
| Chỉ có chroot | Root jail không đủ trước hostile code; quyền/kernel/network vẫn rộng | Kết hợp isolation layers |
| Chỉ có `ulimit` | Không bao trùm đầy đủ child processes/memory | Cgroups + supervisor |
| Chỉ kill parent PID | Children/FDs có thể tiếp tục tồn tại | Kill job cgroup/process group và reap |
| Unlimited stdout/stderr | Worker có thể làm cạn RAM của collector | Bounded output streaming/quota |
| Coi output thành trusted | HTML/CSV/JSON có thể gây injection downstream | Output quarantine + context encoding |
| Tái sử dụng browser profile | Cookies/storage của job trước lộ sang job sau | Fresh profile hoặc reset có kiểm chứng |
| Coi rootless/container là tuyệt đối an toàn | Kernel/runtime vẫn là bề mặt tấn công | Defense in depth + patch + isolation tier |
| Tắt seccomp vì test fail | Bỏ một lớp mà không triage syscall requirements | Review allowlist và runtime/version |
| NetworkPolicy tồn tại nhưng CNI không enforce | Chính sách chỉ “trên giấy” | Active negative connection tests |
| Cho user gửi toàn bộ command spec | Bypass broker authorization | Typed job operations |
| Model LLM tự có quyền gọi mọi tool | Prompt injection có thể gây side effect | Tool executor authorization/approval |
| Không xác minh input artifact owner | Tenant A có thể xử lý file tenant B | Server-side object authorization |
| Không giới hạn unpacked size | Decompression/resource bomb | Extraction quotas + nested limits |
| Chỉ check file extension | Truyền content vào parser sai | Magic bytes/content validation |
| Debug logs chứa raw token/data | Sandbox không ngăn telemetry leak | Redaction/structured logs |
| Không kiểm tra output hash/path | Worker bị lạm dụng trả artifact khác | Server-owned output ID, validation |
| Sandbox failed → run on host | Fail open khi lỗi hạ tầng | Reject/requeue trusted pool khác |

### Hai loại “an toàn” thường bị nhầm

**Container không thấy host files** khác với **worker không được phép đọc file tenant khác**. Nếu broker đã mount sai file B vào container của job A, namespace isolation có thể vẫn hoạt động chính xác nhưng business authorization đã thất bại.

**Process không có network** khác với **không thể lấy dữ liệu nhạy cảm ra ngoài**. Nếu broker xuất toàn bộ stdout hay artifact của worker cho user không có quyền, dữ liệu vẫn có thể rò qua output channel.

## 38. Chọn sandbox profile theo capability và rủi ro

Không phải workload nào cũng cần cùng một mức cô lập. Thiết kế **profile catalog** có version, owner và test suite riêng giúp hạn chế tùy chọn runtime bị phân tán trong business code.

### Ví dụ profile catalog

| Profile | Workload | FS | Network | Execution | Isolation target |
| --- | --- | --- | --- | --- | --- |
| `image-no-net-v2` | Thumbnail/resize | One input RO, one output RW | Deny | Fixed image binary | Hardened container/process |
| `pdf-no-net-v1` | PDF render | Scoped document/fonts | Deny | Fixed PDF renderer | Hardened container + browser/process controls |
| `markdown-v1` | Markdown→HTML | Read input, output HTML to quarantine | Deny | Restricted renderer | Process/worker isolation, output sanitizer |
| `dsl-v1` | User rules | Minimal/no filesystem | Deny | Typed AST/Wasm | Capability sandbox + quotas |
| `code-exec-v3` | Arbitrary user code | Ephemeral job FS | Deny by default | User-selected code inside guest | Dedicated microVM/strong isolation |
| `fetch-v1` | Fetch approved remote asset | Minimal | Restricted proxy only | Fixed HTTP client | Isolated network worker |

### Profile phải quyết định ở server

```text
request.jobType = "PDF_RENDER"
   → application authorization
   → policy map: jobType + tenant entitlement + risk classification
   → profile = pdf-no-net-v1
   → versioned image, runtime, limits, mounts, egress
```

Không nhận `request.securityContext`, `request.privileged` hoặc `request.network=host` rồi truyền trực tiếp cho container runtime. Những trường này **không phải user-facing options**.

### Khi cập nhật profile

1. Ghi thay đổi syscall/mount/network/resource/identity và lý do.
2. Chạy allow/deny integration tests, bao gồm các nhánh error và cleanup.
3. Canary rollout trên một pool có quan sát tách biệt.
4. Kiểm tra performance, compatibility và false-positive denies.
5. Có rollback nhưng **không fallback sang profile kém bảo vệ** nếu change làm mất isolation yêu cầu.
6. Lưu profile hash/version trong job audit để điều tra về sau.

### Môi trường thử nghiệm khác sản xuất

Một profile hoạt động trong Docker local không đảm bảo tương đương Kubernetes CNI, kernel version, seccomp, SELinux policy và mount mappings của production. Cần **deployment conformance tests** với môi trường đủ giống nơi chạy thật.

## 39. Ma trận kiểm thử an toàn theo loại injection và lớp sandbox

**Sandbox test** đánh giá tác động sau khi một interpreter bị lạm dụng; **prevention test** đánh giá dữ liệu có trở thành cú pháp từ đầu hay không. Hai loại đều cần.

| Nguy cơ | Prevention oracle | Sandbox/impact oracle |
| --- | --- | --- |
| OS command injection | Executable và argv do code sở hữu, no raw shell source | Không gọi binary/file/network ngoài profile |
| Argument injection | Tool option grammar được allowlist, filename không biến thành option | Tool ít quyền, no external access |
| SQL injection từ job | Parameterized DB values/role scope | Worker không có DB credentials/network nếu không cần |
| NoSQL query injection | Typed query structure, reject raw operators | Không truy cập NoSQL service ngoài policy |
| LDAP/XPath injection | Escaped/bound values theo syntax context | Directory/XML parser không có file/network ngoài nhu cầu |
| SSTI | User text không compile thành template source | Restricted interpreter/context, no secret helpers |
| XSS output | Plain text được contextual encode/sanitize | Output phải qua quarantine/DOM tests |
| Prompt injection | Retrieved content không điều khiển tool policy | Tool executor deny unauthorized actions |
| File traversal | Resolve qua scoped artifact IDs/paths | Mount namespace không chứa host/tenant B paths |
| Archive extraction | Validate entry paths, depth, symlink policy | Only writable job output; quotas |
| SSRF | URL validation và brokered fetch | Egress deny/internal metadata unreachable |
| ReDoS/regex injection | Regex grammar/pattern policy; engine phù hợp | CPU/wall-time budget, process termination |
| Parser zero-day | Input type/size validation và patching | Isolation, no broad secrets/network |
| Deserialization | Safe data format/type allowlist | Worker không có high-privilege capabilities |
| Log/CSV injection | Structured logging, CSV formula/text policy | Output không được tin hoặc render raw |
| Stored second-order injection | Preserve provenance across DB/queue | Consumer sandbox và policy không mở rộng quyền |
| Sandbox escape attempt | Hardened runtime, patched kernel | Host telemetry, compartmentalization, no exposed sockets |
| Output artifact spoof | Broker assigns output IDs and verifies scope | Worker không tự publish tenant khác |
| Multi-tenant state leak | Authorized objects + job-scoped fixtures | Tenant B không thấy files/process/env của A |
| Resource exhaustion | Input limits and parser complexity policy | CPU/memory/pids/FD/output/time quotas |
| Runtime configuration drift | Admission policy/approved manifest | Active deny tests trên deployed pool |

### Bằng chứng ở mỗi lớp

```text
Application:    typed request, trusted principal, authorized object/job
Broker:         allowed operation, immutable job spec/profile, artifact scope
Runtime:        UID/capabilities, mounts, seccomp/LSM, cgroups, network
Tool:           executable/argv, exit reason, limited stdout/stderr
Output:         verified artifact IDs, hash, type, size, sanitizer/encoding
Audit:          job/policy/runtime versions, no raw secrets
```

**Không dùng “kết nối bị lỗi” làm evidence rằng network deny đúng** nếu DNS bị hỏng hoặc test endpoint không hoạt động. Cần positive control ở nơi được phép và negative control ở nơi bị cấm, trong **lab được kiểm soát**.

## 40. Tình huống kiến trúc thực tế và cách phân tích

### A — Image converter không dùng shell nhưng vẫn có lỗi parser

API dùng `spawn` với executable cố định và argv tách biệt, song image codec xử lý ảnh không tin cậy có bug. Worker chạy cùng UID với API và đọc được secrets.

**Phân tích:** Cơ chế ngăn shell injection có thể đã đúng, nhưng **parser exploit blast radius** quá lớn. Tách converter vào worker không secrets, readonly scoped input, network deny, CPU/memory quotas và output quarantine. Test quyền filesystem/network bằng canary trong lab.

### B — “Docker là sandbox” nhưng lại bật privileged mode

Team đưa công cụ xử lý PDF vào container rồi thêm `--privileged` và mount Docker socket vì cần debug.

**Phân tích:** Container đang có quyền vượt xa tác vụ. Xác định vì sao cần debug, tách broker/worker, bỏ socket/privileged mode, điều chỉnh capability và admission policy. Không coi container name là bằng chứng isolation.

### C — Thư mục upload nhiều tenants được mount chung

Worker chỉ được yêu cầu resize ảnh tenant A, nhưng mount `/uploads` chứa tất cả tenants.

**Phân tích:** Worker có khả năng đọc vượt scope nếu bị lạm dụng. Broker copy/mount **đúng input artifact A** vào job directory; test rằng artifact B tồn tại trên host nhưng **không thể được worker đọc**.

### D — NetworkPolicy đã tạo nhưng workload vẫn ra Internet

Cluster có YAML default deny, nhưng CNI không thực thi egress hoặc một policy khác cho phép traffic.

**Phân tích:** Đây là **configuration enforcement failure**. Kiểm tra CNI behavior, policy unions, namespaces, sidecars và test endpoints do team quản lý. Không sửa bằng cách thêm URL blacklist vào ứng dụng rồi coi network sandbox đã đủ.

### E — Renderer cần tải font qua URL

PDF renderer muốn fetch fonts từ Internet, khiến team bật unlimited egress cho toàn bộ sandbox.

**Phân tích:** Tốt hơn là **bundle/pre-fetch approved fonts** hoặc dùng egress broker có allowlist và DNS/IP/redirect policy. Nếu phải network, tách profile có quyền egress hẹp, không dùng cùng profile cho mọi jobs.

### F — Tool gọi process con sau timeout

Image tool tạo helper process rồi parent bị kill khi timeout; helper tiếp tục chạy và giữ output file mở.

**Phân tích:** Supervisor cần xử lý **toàn bộ process group/cgroup/container lifecycle**, reap children và cleanup output. Unit test chỉ assert parent exit không đủ.

### G — Worker không có DB token nhưng broker tin output path

Sandbox trả `artifactId` trỏ tới file tenant B; broker có service token rộng và tải nó rồi gửi cho user A.

**Phân tích:** Đây là **confused deputy**, không nhất thiết OS escape. Đặt output IDs theo job record do broker tạo, xác minh owner/tenant và không cho sandbox chọn arbitrary storage key.

### H — User nhập “command” trong JSON job

HTTP request chứa `{"command":"...","args":[...]}` và backend chuyển thẳng vào shell executor “vì sandbox đã cách ly”.

**Phân tích:** Schema đã cấp **arbitrary command capability**. Với chức năng resize, chỉ nhận business operation enum và artifact ID; command policy do code sở hữu. Sandbox là defense in depth, không thay authorization.

### I — Kết quả sandbox là HTML được render raw

Worker convert Markdown thành HTML, API đưa output thẳng vào trang admin bằng `innerHTML`.

**Phân tích:** Sandbox có thể cách ly parser nhưng không bảo vệ **downstream browser interpreter**. Sanitizer cuối pipeline, URL policy và safe HTML sink vẫn bắt buộc. Test DOM sau hydration/reload.

### J — Worker có pre-signed URL phạm vi quá rộng

Để tiện, broker cấp token có quyền list/read toàn bộ bucket trong một giờ, rồi chạy untrusted document parser.

**Phân tích:** Nếu worker bị chiếm, token có thể bị dùng để đọc dữ liệu ngoài job. Prefer **broker-fetch** hoặc token ngắn hạn chỉ một object/action; giới hạn network và audit capability.

### K — Archive có symlink và file nhiều tầng

Extractor chạy trong container writable root và shared output folder. Archive có nested files và symlink metadata phức tạp.

**Phân tích:** Giới hạn paths, symlink/hardlink handling, unpacked bytes, depth, file count, output directory và publisher behavior. **Chạy sandbox không thay archive entry validation**.

### L — Template editor chạy cùng process với DB admin

Sản phẩm cho khách hàng tạo biểu thức báo cáo, app dùng server template engine có helpers DB/filesystem.

**Phân tích:** User-authored template source có authority quá rộng. Nếu business chỉ cần vài filters, dùng DSL/typed AST. Nếu thật sự cần template language, hạn chế context/host functions, tách worker ít quyền và sandbox theo mức rủi ro.

### M — LLM nhận tài liệu có chỉ thị giả về admin tool

Agent đọc trang web chứa văn bản đòi thay role user. Model sinh một tool call hợp lệ về JSON.

**Phân tích:** JSON schema pass không có nghĩa operation được phép. Tool broker xác minh user/tenant/action, yêu cầu approval nơi cần và sandbox executor không được có admin token vượt quyền. Test tool-call spies bằng canary giả.

### N — Cgroups bị cấu hình nhưng output logs không giới hạn

Worker bị memory cap 256 MiB, nhưng collector giữ không giới hạn stdout trong memory của API service.

**Phân tích:** Resource quota phải bao phủ **toàn pipeline**, không chỉ process con. Dùng output streaming có byte cap, kill trên overflow và không trả raw untrusted logs cho browser.

### O — Worker dùng image tag mutable

Sandbox dùng `latest`, một dependency update làm syscalls và output behavior thay đổi.

**Phân tích:** Pin image digest, verify provenance, chạy lại seccomp/LSM compatibility tests và monitor runtime version. Tag mutable làm incident reconstruction khó.

### P — Task không cần Internet nhưng có service mesh sidecar

Pod container không gọi network, nhưng sidecar/proxy có credentials và egress.

**Phân tích:** Threat model xét **cả Pod/workload boundary**, sidecars, shared network namespace, inherited sockets và tokens. Một “worker process không dùng HTTP client” chưa chứng minh no egress.

### Q — Browser renderer giữ cookies giữa jobs

Headless browser pool tái sử dụng profile, job B có thể nhìn thấy cookie/local storage của job A.

**Phân tích:** Fresh profile hoặc rigorously verified reset, isolated identity và no shared session; high-risk workflows nên cân nhắc sandbox mới cho từng job. Test A→B với fake canary cookies.

### R — Sandbox chạy non-root nhưng mount host secret read-only

Team tin rằng chỉ read-only mount không nguy hiểm nên đưa `/var/run/secrets` vào worker.

**Phân tích:** Read-only vẫn **cho phép đọc**. Secrets không được mount trừ khi thật sự cần; nếu cần, scope tối thiểu, lifetime ngắn và token broker. Process bị chiếm có thể đọc nội dung dù không sửa file.

### S — Job failed rồi chạy lại không dùng sandbox

Khi RuntimeClass chuyên dụng không được scheduler hỗ trợ, code fallback sang regular Pod “để người dùng không đợi”.

**Phân tích:** Đây là **fail-open isolation**. Chỉ chạy ở worker pool có policy tương đương hoặc mạnh hơn; nếu không, trả lỗi/requeue và cảnh báo vận hành.

### T — Worker chạy code untrusted trong container chia sẻ kernel

Ứng dụng online judge cho phép nhiều user gửi chương trình đa ngôn ngữ; mọi job chạy trong container với cùng host pool, egress và shared caches.

**Phân tích:** Đánh giá lại threat model hostile code. Cân nhắc microVM/VM/runtime chuyên dụng per job, cấm egress, giảm shared state, apply budgets và kernel/runtime patching. Không tuyên bố “unbreakable”; kiểm thử isolation và monitor.

### U — Sandbox tạo file với tên do user cung cấp

File upload có tên Unicode/confusable/traversal-like. Worker chọn path output dựa trực tiếp filename trong archive.

**Phân tích:** Dùng opaque job-owned output IDs, validate canonical paths/file types sau parse, không cho filename quyết định quyền. Test symlinks/Unicode normalization trong temp filesystem có kiểm soát.

### V — Seccomp deny bị hiểu là tấn công xác nhận

Sau nâng tool version, job bắt đầu fail ở một syscall mới trong startup, security dashboard tăng policy deny count.

**Phân tích:** Policy deny là signal cần điều tra nhưng không tự chứng minh attacker. So sánh runtime/tool/kernel versions, xem call path, cập nhật profile nếu syscall thật sự cần; không tắt seccomp toàn bộ.

### W — Upload quá nhỏ nhưng decode thành dữ liệu rất lớn

Một compressed image/document có số bytes nhỏ nhưng giải nén gây memory/output lớn.

**Phân tích:** Enforce **decoded dimensions, extracted bytes, page count, CPU/memory/time budgets**. Chỉ giới hạn HTTP upload bytes là chưa đủ. Không cố gây OOM trên production để thử.

### X — Container cleanup xóa tmp nhưng còn child process

Job A kết thúc và thư mục tmp bị xóa, nhưng child process giữ FD tới file cũ; job B được gán cùng worker pool.

**Phân tích:** Cleanup phải bao gồm **process tree, FDs, namespaces/cgroups, mounts, memory/profile state**, không chỉ filesystem deletion. Với high-risk workloads, fresh sandbox per job giảm độ phức tạp reset.

## 41. Checklist thiết kế và code review Process Sandbox

### A. Threat model và ranh giới quyền

1. Có định nghĩa **untrusted input/code/tool** cụ thể và interpreter nào xử lý nó không?
2. Có liệt kê secrets, customer data, host, internal network, DB và availability cần bảo vệ không?
3. Có phân biệt **injection prevention** với **sandbox impact containment** không?
4. Có phân loại workload thành parser, renderer, limited DSL, plugin hoặc arbitrary code không?
5. Có xác định mức cô lập đủ theo **risk/tenant trust model**, không dùng container mặc định cho mọi việc không?
6. Có mô hình **API/broker/runtime/output broker** tách quyền và trách nhiệm không?
7. User có chỉ chọn **business operation** và authorized artifact, không raw command/path/runtime flags không?
8. Có xác minh **principal, tenant, action và object** trước khi tạo job không?
9. Có quy tắc rõ ai được tạo/sửa/publish sandbox profile hoặc image không?
10. Có ghi **sandbox escape và runtime compromise** như một nguy cơ còn lại, không tuyên bố bảo đảm tuyệt đối không?

### B. Process identity và OS isolation

11. Worker có chạy bằng UID/GID ít quyền, tách API/admin/migration identities không?
12. Supplementary groups và Linux capabilities có được giới hạn tối thiểu không?
13. Có bật no-new-privileges hoặc cơ chế tương đương theo platform khi phù hợp không?
14. Có tránh privileged mode và mount container-runtime control sockets không?
15. PID/mount/network/user namespaces có được cấu hình và **thử nghiệm enforcement** không?
16. Seccomp profile có được áp thật và test theo runtime/kernel/architecture version không?
17. AppArmor/SELinux/Landlock policies (nếu dùng) có ở enforcing mode và được review không?
18. Có tránh hostPID, hostNetwork, hostIPC và device exposure không cần thiết không?
19. Nếu dùng microVM/VM/gVisor/Wasm, có đánh giá **host imports, hypervisor/kernel/runtime boundaries** và compatibility không?
20. Nếu platform không áp được critical sandbox control, có fail closed thay vì run unsandboxed không?

### C. Filesystem và artifact isolation

21. Worker có chỉ nhìn thấy **job-scoped input** và một output/scratch directory phù hợp không?
22. Root filesystem/image binaries có read-only theo policy không?
23. Input mounts có readonly và protected khỏi thay đổi bởi worker không?
24. Output directory có writable permissions, owner và quota phù hợp không?
25. Có tránh mount host root, home directories, cloud credentials và Docker/Kubernetes sockets không?
26. Raw user filename/path có bị loại khỏi quyết định **host filesystem authority** không?
27. Symlinks, hardlinks, TOCTOU, Unicode normalization và traversal được xử lý theo path API thực không?
28. Archive extraction có giới hạn entry paths, nesting, expansion ratio, file counts và bytes không?
29. Worker có thể tạo file executable hoặc sửa binary/script sẽ chạy sau đó không; nếu có đã review chưa?
30. Cleanup có dọn mounts, temp files, FDs, child processes và state của job trước không?

### D. Network và secrets

31. Workload không cần network có được enforce **network deny** không?
32. Nếu cần network, có allowlist destinations/proxy/broker và DNS/IP/redirect/egress policy không?
33. Có chặn internal metadata, localhost-only services và control-plane endpoints ngoài nhu cầu không?
34. Đã test network policy **thực tế** (CNI/sidecars/proxies/IPv4/IPv6) chưa?
35. Worker có nhận **minimum/no secrets**, không kế thừa toàn bộ environment của API không?
36. File descriptors và sockets từ process cha có được giới hạn, không giữ privileged handles không?
37. Object storage token/capability có scope, expiry và action limit phù hợp không?
38. Khi xử lý output, broker có kiểm tra quyền riêng, không dùng raw path hoặc ID do worker trả không?
39. Có giới hạn outbound DNS/network side channels và monitor egress theo mức rủi ro không?
40. Có chính sách rotation/revocation khi nghi token bị exposed không?

### E. Resource quotas và process lifecycle

41. Có CPU, memory, PID/process count và wall-clock deadline được enforce không?
42. Có limit cho file descriptors, temporary storage, output bytes và số artifacts không?
43. Có kiểm soát input bytes, compressed expansion, parser depth và decoded dimensions không?
44. Timeout có kill **toàn job process tree/cgroup/VM**, không chỉ parent PID không?
45. OOM/killed jobs có cleanup partial artifacts và giữ audit reason không?
46. Có tránh unbounded stdout/stderr buffering trong API/log collector không?
47. Retry có bounded backoff/idempotency và không tự nâng profile/credentials không?
48. Quota được quản lý theo user/tenant/job queue, không chỉ một container riêng không?

### F. Injection prevention và specialized workloads

49. OS tool launch có fixed executable + argv array, `shell:false` khi phù hợp không?
50. Argument injection/tool-specific option parsing có được review ngoài shell injection không?
51. SQL/NoSQL/LDAP/XPath values có được bind/escape theo grammar, không dựa vào sandbox không?
52. Template source/expressions có provenance/DSL/sandbox riêng, không raw compile untrusted text trong API không?
53. HTML/DOM output có contextual encoding/sanitization, không tin output từ sandbox không?
54. LLM tool broker có **server-side action/resource authorization**, approval và strict schema checks không?
55. Arbitrary code executor có mức cô lập mạnh phù hợp và không có host secrets/network mặc định không?
56. WASM/templating host functions có được coi là capabilities, không expose arbitrary DB/file/network methods không?
57. Files/documents có content-type validation, codec/tool version review và safe output handling không?
58. Có phân biệt plain text, Markdown, rich HTML, CSV và executable artifacts trong output policy không?

### G. Verification và regression tests

59. Có positive baseline chứng minh allowed job chạy thành công với profile thật không?
60. Có negative tests chứng minh prohibited file/network/process actions bị **OS/runtime deny** không?
61. Có test A/B tenant với artifacts thực sự tồn tại và không lộ chéo không?
62. Có test unknown operation/raw command/host path bị broker reject **trước spawn** không?
63. Có test executable/argv shape bằng fake runner và tool-specific argument policy không?
64. Có kiểm tra outputs, logs và side effects ngay cả khi job trả error/timeout không?
65. Có test quota CPU/memory/pids/output/time trong lab an toàn, không tạo DoS production không?
66. Có test cleanup orphan children, FDs, shared temp/profile và job reuse không?
67. Có test runtime conformance sau kernel/CNI/LSM/image upgrade không?
68. Test thiếu fixture hoặc sandbox không khởi động có bị đánh **INCONCLUSIVE/FAIL**, không PASS không?

### H. Vận hành, audit và incident response

69. Image/runtime/profile có version/digest/provenance và owner rõ không?
70. Có admission policy/RBAC ngăn broker tạo privileged jobs ngoài catalog không?
71. Có metrics cho deny, timeout, OOM, output volume, cleanup failure và unknown operation không?
72. Logs/audit có structured metadata và không chứa secrets/PII/raw user-controlled payload mặc định không?
73. Có cảnh báo telemetry loss và phân biệt cấu hình sai với hành vi bị chặn không?
74. Có runbook containment cho nghi sandbox escape, token leakage hoặc tenant data leak không?
75. Có phương án revoke capabilities, dừng pool, kiểm tra host và giữ evidence theo quyền không?
76. Có quy trình cập nhật sandbox policies mà **không fallback xuống security profile yếu hơn** không?
77. Sau incident/hotfix có thêm regression case tại đúng trust boundary không?
78. Có đánh giá hiệu quả, compatibility và SLO của mỗi profile trước khi nhân rộng không?

### Self-check ngắn cho một job mới

```text
[ ] Job operation đã authorize theo principal và object.
[ ] Client không điều khiển executable, command line, host path hay profile.
[ ] Worker không có secrets/token không cần thiết.
[ ] UID/capabilities/LSM/seccomp và mounts được enforce thật.
[ ] Egress deny hoặc brokered theo policy.
[ ] CPU/memory/pids/FD/output/time đều có budgets.
[ ] Input chỉ job-scoped; output được quarantine và validate.
[ ] Không reuse state nhạy cảm giữa tenants.
[ ] Job failure/timeout không tạo side effect ngoài quyền.
[ ] Positive và negative conformance tests đã pass trên runtime thật.
[ ] Logs redacted, có correlation và incident runbook.
```

## 42. Tổng kết

**Process sandbox** là một thành phần kiến trúc quan trọng để **giới hạn tác động khi tiến trình xử lý dữ liệu không tin cậy bị khai thác hoặc hoạt động sai**, đặc biệt ở các đường file parsing, document conversion, OS command, template/expression execution và AI tool invocation.

Những nguyên tắc cần ghi nhớ:

1. **Sandbox là lớp bổ sung, không phải thay thế injection prevention.** Vẫn dùng parameterization, query grammar allowlists, safe argv, output encoding, authorization và validation theo ngữ cảnh.
2. **Bắt đầu từ threat model.** Image converter, PDF renderer và arbitrary user code có mức tin cậy/rủi ro khác nhau; lựa chọn process jail, container, user-space kernel, microVM hoặc WASM phải dựa trên risk/capability.
3. **Chia quyền thành từng lớp.** API xác thực/ủy quyền; broker chọn operation/profile; runtime giới hạn OS; output broker kiểm tra và publish theo đúng tenant.
4. **Không để worker tự chọn quyền.** Client không nên chỉ định shell executable, Docker flags, host mounts, network policy, arbitrary storage path hoặc privileged helper.
5. **Cô lập filesystem và network thực.** Job-scoped read-only inputs, output quarantine, no broad secrets, no container sockets, default deny egress và syscall/LSM policies phù hợp.
6. **Hạn chế resources toàn pipeline.** CPU, memory, process count, disk, stdout/stderr, input/output bytes và wall time; timeout phải thu hồi toàn bộ child/job state.
7. **Xử lý confused deputy và side effects.** Worker bị cô lập vẫn có thể gây lộ dữ liệu nếu broker tin output ID/path của worker hoặc dùng credential rộng để publish.
8. **Test khả năng enforce, không chỉ kiểm tra manifest.** Positive baseline, negative filesystem/network/identity tests, tenant A/B fixtures, cleanup, quotas và runtime conformance.
9. **Không chấp nhận fail-open.** Nếu profile quan trọng không khả dụng, từ chối/requeue sang môi trường bảo vệ tương đương, không tự chạy tool trên host.
10. **Vận hành và cập nhật liên tục.** Image provenance, patching, policy version, structured telemetry, incident response và regression tests là phần của isolation.

**Ghi nhớ:** *Một tiến trình không đáng tin cậy không nên cần “cư xử tốt” để hệ thống an toàn.* Hãy thiết kế sao cho **dù một interpreter bị lạm dụng**, worker vẫn thiếu quyền đọc dữ liệu không thuộc job, gọi mạng nội bộ, sử dụng secrets hoặc thay đổi trạng thái ngoài phạm vi — và quan trọng hơn, mọi tuyên bố cô lập đều được **kiểm chứng trên runtime thực bằng test có giới hạn và có bằng chứng**.
