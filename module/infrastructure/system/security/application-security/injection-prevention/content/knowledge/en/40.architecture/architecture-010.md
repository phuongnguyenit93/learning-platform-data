# Least privilege runtime: thiết kế quyền tối thiểu khi ứng dụng thực thi

> **Chương:** Architecture  
> **Bài học:** Least privilege runtime  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — tìm hiểu injection khi dữ liệu không tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi; liên hệ SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng parameterization, output encoding, kiểm thử và phòng vệ theo ngữ cảnh.

## Mục tiêu học tập

Sau bài học, người đọc có thể:

1. Phân biệt phòng ngừa injection ở **source/sink** với **least privilege tại runtime** để giảm phạm vi thiệt hại khi một lớp phòng vệ bị vượt qua.
2. Xác định quyền thực sự của **process, user/group, container, pod, service account, cloud workload, database role, network identity và tool executor**.
3. Thiết kế **permission matrix** theo nhiệm vụ, tài nguyên, hành động, thời hạn và môi trường, thay vì cấp quyền rộng cho cả một service.
4. Giải thích cách Linux capabilities, namespaces, seccomp, AppArmor/SELinux, no-new-privileges và filesystem permissions phối hợp.
5. Rà soát Docker/Kubernetes security contexts, RBAC, service-account tokens, mounts, secrets, network policies và resource limits.
6. Giới hạn các quyền DB, stored procedures, SQL grants, RLS, tenant scoping và session state trong connection pools.
7. Thiết kế **egress deny-by-default** và outbound URL controls để giảm rủi ro SSRF, XML external resource access và công cụ có kết nối mạng.
8. Phân biệt host privilege, cloud IAM, application authorization và capability giới hạn theo **một request/operation**.
9. Viết unit/integration/negative tests chứng minh một principal không thể thực hiện tác vụ ngoài quyền, kể cả ở nhánh lỗi, retry và worker.
10. Lập kế hoạch triển khai, quan sát, kiểm toán và xử lý sự cố mà không “khôi phục tính sẵn sàng” bằng cách nới quyền nguy hiểm.

## 1. Least privilege runtime là gì?

**Nguyên tắc quyền tối thiểu (principle of least privilege)** yêu cầu mỗi thành phần chỉ nhận quyền **cần thiết để hoàn thành đúng nhiệm vụ**, trong **phạm vi tài nguyên, môi trường và thời gian hợp lý**.

“Runtime” ở đây là môi trường thực thi ứng dụng: tiến trình, container, pod, host, credential, database connection, cloud identity và các API/tools mà ứng dụng có thể gọi. Câu hỏi không chỉ là “request này có hợp lệ không?” mà còn là:

> Nếu một đầu vào bị diễn giải thành câu lệnh hoặc truy vấn trái dự kiến, tiến trình đang chạy có thể đọc, ghi, gọi mạng hoặc thực thi những gì?

Ví dụ:

- Một service chỉ cần đọc bảng báo cáo thì không nên có quyền `DROP TABLE` hoặc superuser.
- Một worker chỉ xử lý tài liệu trong bucket đã chỉ định thì không nên được truy cập mọi bucket.
- Một HTTP handler chỉ cần truy vấn DB không nên mặc nhiên có cloud admin credentials.
- Một công cụ chạy subprocess không nên dùng root hay shell với toàn bộ filesystem.
- Một AI tool executor chỉ cần quyền đọc một resource không nên được quyền xuất toàn bộ khách hàng.

**Quyền tối thiểu không loại bỏ injection; nó giới hạn khả năng khai thác quyền mà injection có thể chạm tới.**

## 2. Tại sao phòng ngừa injection và quyền tối thiểu phải đi cùng nhau?

Luồng phòng vệ lý tưởng:

```text
Untrusted input
     |
     v
Strict parser + domain validation
     |
     v
Parameterization / safe query or template API
     |
     v
Per-resource authorization
     |
     v
Runtime with only required privileges
     |
     v
Bounded access to permitted resources
```

Nếu code nối chuỗi vào SQL, vấn đề đầu tiên phải được **sửa bằng parameter binding**. Nhưng trong thời gian phát hiện, rollback hoặc với một điểm rủi ro chưa biết, một DB role chỉ có `SELECT` trên các views giới hạn có thể giảm tác động so với tài khoản DB owner.

Không nên có hai kết luận sai:

- “Đã chạy non-root thì SQL injection không nguy hiểm.” Sai: tiến trình non-root vẫn có thể có DB credentials quyền rất lớn.
- “Đã parameterize hết query thì runtime có thể chạy root.” Sai: các lỗ hổng khác như deserialization, file path, SSRF, misconfiguration có thể tạo đường thực thi khác.

Đây là **defense-in-depth có khả năng được kiểm thử**, không phải phương án thay thế sửa code.

## 3. Bản đồ ranh giới quyền trong một hệ thống

```mermaid
flowchart TD
  A[User / partner / document] --> B[API gateway]
  B --> C[Web runtime: constrained process]
  C --> D[Application authorization]
  D --> E[DB identity: scoped grants]
  D --> F[Queue identity: bounded topic actions]
  D --> G[Object storage identity: scoped keys]
  D --> H[External API client: egress policy]
  F --> I[Worker runtime: separate identity]
  I --> J[Sandboxed converter / tool]
  K[Cloud workload identity] -. grants .-> C
  L[Cloud workload identity for worker] -. grants .-> I
  M[OS / container isolation] -. constrains .-> C
  M -. constrains .-> I
```

Một request có thể đi qua nhiều **authority boundaries**:

- Người dùng có quyền gửi request không?
- API service được phép truy vấn tài nguyên nào?
- DB user có quyền trên objects nào?
- Worker có thể lấy messages từ queue nào?
- Worker được cấp filesystem/network permissions gì?
- Cloud IAM gán quyền theo account, role hay workload identity?
- Công cụ bên ngoài có thể dùng credential rộng hơn người gọi không?

Review phải đi **từ actor đến side effect cuối cùng**, không dừng ở middleware authentication.

## 4. Bốn chiều của quyền tối thiểu

Để thiết kế một grant, ghi tối thiểu:

| Chiều | Câu hỏi | Ví dụ |
|---|---|---|
| **Chủ thể** | Ai/tiến trình nào nhận quyền? | `invoice-api` service account |
| **Hành động** | Được làm gì? | `read invoice`, `publish job` |
| **Tài nguyên** | Với đúng đối tượng nào? | Prefix `tenant/A/reports/` |
| **Điều kiện/thời gian** | Khi nào và trong ngữ cảnh gì? | Token ngắn hạn, env=prod, request scoped |

Các quyền như `storage:*`, `db_owner`, `cluster-admin` thường quá rộng cho một runtime ứng dụng thông thường. Tuy nhiên không thể thay chúng bằng một deny-list tùy tiện; cần **inventory thao tác thật** rồi thiết kế grants theo nhiệm vụ.

Ví dụ một worker chỉ cần `object.get` và `object.put` ở một prefix có thể không cần `object.delete` hay quyền liệt kê mọi bucket.

## 5. Runtime identity khác user identity

Các danh tính thường bị nhầm lẫn:

- **End-user principal:** người dùng đã đăng nhập và được xác thực.
- **Application/service identity:** service account hoặc process identity của web API.
- **Database principal:** role dùng trong DB connection.
- **Cloud workload identity:** danh tính mà runtime dùng để truy cập managed services.
- **Operating-system user:** UID/GID hoặc Windows service account.
- **Tool/capability identity:** quyền riêng cho một thao tác công cụ.
- **Message producer identity:** danh tính publisher lên queue.
- **Audited actor:** người chịu trách nhiệm hành động nghiệp vụ, có thể là end user hoặc scheduled job.

Service có quyền kết nối DB **không có nghĩa** mọi end user có quyền đọc mọi dòng trong DB. Ngược lại, một verified user không tự có quyền tạo IAM role hoặc gọi tool xoá dữ liệu.

**Mỗi quyết định Permit phải dựa vào principal đúng loại** cho hành động và tài nguyên cụ thể.

## 6. Lập permission matrix trước khi cấu hình

Ví dụ hệ thống xuất báo cáo:

| Thành phần | Cho phép | Không cho phép mặc định |
|---|---|---|
| `reports-api` | Đọc metadata báo cáo đúng scope; publish export request | Xóa files, sửa IAM, xuất toàn bộ DB |
| `export-worker` | Đọc dataset scoped; ghi export object trong prefix | Đọc secrets dịch vụ khác, gọi Internet tùy ý |
| `preview-renderer` | Đọc một tài liệu tạm, ghi output tạm | Truy cập credentials, DB admin, host filesystem |
| `db-reporter` | SELECT trên approved views | DDL, GRANT, table owner, sensitive base tables |
| `object-download` | GET một export đã authorize | LIST mọi user exports, DELETE |
| `incident-operator` | Xem metrics/logs được redacted | Tùy ý dump production customer DB |

Permission matrix cần dẫn tới **policy/config/tests**: mỗi ô bị deny có ít nhất một cách kiểm tra được. Một bảng trong tài liệu mà runtime vẫn nhận full-access credentials không tạo bảo vệ thật.

## 7. Phân loại blast radius

**Blast radius** là phạm vi tác động nếu một thành phần bị khai thác hoặc hoạt động sai.

Các chiều:

1. **Phạm vi dữ liệu:** một record, một tenant, một bảng, toàn tổ chức.
2. **Khả năng ghi:** đọc thuần, cập nhật có điều kiện, xóa, DDL/admin.
3. **Hệ thống lân cận:** chỉ DB, thêm object storage, queue, external network.
4. **Độ bền quyền:** token một lần, vài phút, credential lâu dài.
5. **Quyền hệ điều hành:** user thường, capabilities, root, privileged container.
6. **Khả năng thoát sandbox:** host mounts, Docker socket, kernel attack surface.
7. **Tính sẵn sàng:** CPU/memory/FDs/processes, queue fan-out, cost amplification.
8. **Audit/khôi phục:** có log/provenance, rollback, revoke hay không.

Một SQL injection trên read-only view có thể vẫn lộ dữ liệu nghiêm trọng. Một SSRF bị egress chặn có thể ít tác động mạng hơn, nhưng app vẫn cần validate URL và quyền của người dùng.

## 8. Privilege không thể suy ra từ tên container hoặc role

Một số nhận định thiếu bằng chứng:

- Container tên `readonly-api` chắc chắn read-only.
- Pod có `runAsNonRoot` thì không thể truy cập DB admin.
- Kubernetes Role chỉ ghi `get pods` thì app không thể truy cập object storage.
- Service account tên `limited` thì IAM không có wildcard.
- URL allowlist trong code là đủ khi runtime có open egress.
- Đăng nhập một lần là đủ cho mọi tool actions.

Cần kiểm **effective privileges**:

- UID/GID, filesystem modes, mounts, capabilities.
- Security context và host namespace settings.
- RBAC RoleBindings/ClusterRoleBindings và service-account token scope.
- Cloud IAM policy/permission boundaries.
- Database grants/role inheritance.
- Network egress thực tế.
- Application authorization và resource ownership.
- Runtime secrets/tool credentials.

Kiểm bằng API/report được redacted và **negative tests**, không chỉ đọc tên biến môi trường.

## 9. Process privilege trên Linux

Một tiến trình Linux thường chạy với:

- Real/effective UID và GID.
- Supplementary groups.
- Filesystem permission checks.
- Linux capabilities.
- Resource limits và cgroups.
- Kernel security policies (seccomp, LSM).
- Mount/network/user/PID namespaces nếu có.
- File descriptors kế thừa.
- Environment variables và credentials.
- Parent process/container runtime privileges.

**Non-root** thường là lựa chọn tốt nhưng không bảo đảm thiếu các capability mạnh hoặc không có file descriptors/secrets đã mở. Một process non-root có socket tới database admin, object-storage token toàn quyền hoặc access Docker socket vẫn có blast radius lớn.

Review:

1. Chạy bằng dedicated service account, không dùng shared user cho nhiều vai trò.
2. Không chạy root nếu nghiệp vụ không yêu cầu.
3. Loại capabilities không cần.
4. Giới hạn mounts, writable paths và inherited descriptors.
5. Không cấp host namespaces/devices.
6. Giới hạn network và credential access.
7. Đặt limits về CPU/memory/pids.
8. Kiểm process descendants do app tạo.

## 10. Linux capabilities: nhỏ hơn root, nhưng vẫn rất mạnh

Linux chia nhiều quyền đặc biệt thành capabilities, ví dụ:

| Capability | Tác động tiềm năng | Thực hành |
|---|---|---|
| `CAP_NET_BIND_SERVICE` | Bind privileged network ports | Tránh nếu dùng port cao/proxy |
| `CAP_NET_ADMIN` | Quản trị phần mạng | Không cấp cho web app thông thường |
| `CAP_SYS_ADMIN` | Rất rộng, nhiều thao tác hệ thống | Tránh ở app containers |
| `CAP_SYS_PTRACE` | Inspect processes | Chỉ dùng ở môi trường điều tra có kiểm soát |
| `CAP_DAC_OVERRIDE` | Bỏ qua một số filesystem permission checks | Không cấp mặc định |
| `CAP_CHOWN` | Đổi owner files | Thường không cần ở runtime |
| `CAP_SETUID`/`CAP_SETGID` | Thay UID/GID | Không cấp nếu không cần |
| `CAP_NET_RAW` | Raw socket operations | Hạn chế khi không có lý do |

Giảm capabilities không thay filesystem, IAM hay DB permissions. Một service không có `CAP_SYS_ADMIN` vẫn có thể xóa record nếu DB account được cấp quyền đó.

**Giữ danh sách capability ở allowlist nhỏ theo workload**, không mặc định nhận cả bộ.

## 11. No-new-privileges và privilege escalation paths

Trên Linux, cờ `no_new_privs` ngăn một số cách làm tăng đặc quyền qua `execve`, như setuid executables/file capabilities, theo ngữ nghĩa kernel. Trong containers/Kubernetes có setting `allowPrivilegeEscalation: false` và Docker `no-new-privileges` để hỗ trợ bảo vệ này.

Cần hiểu:

- Nó **không thu hồi** quyền đang có.
- Không làm DB/IAM credentials mất quyền.
- Không vô hiệu hóa mọi kernel vulnerability.
- Không thay việc drop capabilities.
- Có tương tác với privileged containers, seccomp và LSM.
- Cần xác minh process thực sự không nhận capability/UID ngoài dự kiến.

Nếu workload không cần chạy chương trình setuid hay nâng quyền trong process tree, disable privilege escalation là baseline hợp lý.

## 12. Namespace không tự là ranh giới bảo mật tuyệt đối

Các namespaces của Linux có thể tách process ID, mounts, network, user identity và IPC. Tuy nhiên:

- Containers chia sẻ kernel với host.
- HostPath mounts hoặc host namespaces có thể bỏ qua một phần cách ly.
- Privileged container làm suy giảm mạnh isolation.
- Docker/CRI socket mount có thể dẫn tới quyền quản lý container/host rất lớn.
- Kernel exploit vẫn là một nguy cơ ngoài khả năng giải quyết bằng namespaces.
- Shared volumes có thể làm lộ dữ liệu giữa workloads.
- Host networking có thể bỏ cách ly network namespace.
- Process vẫn dùng cloud/DB credentials được mount vào.

**Namespaces là một lớp kỹ thuật**, không phải lời bảo đảm “không thể truy cập host” trong mọi cấu hình.

## 13. Seccomp, AppArmor và SELinux

Các cơ chế này có mục đích khác nhau:

- **seccomp:** lọc các system calls theo policy; giảm kernel syscall attack surface.
- **AppArmor:** confinement theo profiles cho filesystem/capabilities và một số hành vi liên quan.
- **SELinux:** Mandatory Access Control dựa trên labels/domains và policy của hệ thống.

Review:

- Runtime có dùng profile mặc định an toàn hoặc profile tùy biến đã test không?
- Profile có bị chuyển thành unconfined để sửa một lỗi compatibility?
- Syscalls nào thực sự cần cho workload?
- AppArmor/SELinux denials có được phân loại là expected vs regression không?
- Có kiểm policy ở host/kernel thực không?
- Profile có chặn process exec, filesystem reads, mounts theo threat model không?
- Có telemetry/triage cho policy violations và kế hoạch cập nhật khi runtime đổi?
- Không dùng profiler “cho phép tất cả” sau một cuộc kiểm thử ngắn rồi gọi least privilege.

**Seccomp không thay authorization mạng/DB**; MAC policies cũng không tự parameterize các câu SQL nguy hiểm.

## 14. Filesystem quyền tối thiểu

Một service cần phân biệt:

- Code/config cần đọc.
- Secrets cần đọc riêng theo service.
- Upload input cần lưu tạm.
- Cache/log temp cần ghi có giới hạn.
- Output artifacts cần ghi vào đúng namespace.
- Host system directories phải không truy cập.
- Credentials của service khác phải không đọc được.

Khuyến nghị:

1. Dùng root filesystem read-only nếu workload hỗ trợ.
2. Chỉ mount các writable directories cần thiết.
3. Phân quyền UID/GID/ACL theo workload.
4. Tránh hostPath và shared writable mounts không cần.
5. Dùng server-owned filenames/IDs thay raw upload filename.
6. Giới hạn tmp space và xoá file theo lifecycle.
7. Chống symlink/traversal/TOCTOU khi input/file tree không tin cậy.
8. Không để log/cache chứa raw secret ngoài retention.
9. Backup/export directories không được public static serve mặc định.

Một thư mục được chmod read-only **không bảo vệ tài nguyên cloud/DB** mà service vẫn có credentials để thay đổi.

## 15. Read-only root filesystem và writable exceptions

Trong Kubernetes, `readOnlyRootFilesystem: true` hạn chế việc ghi vào root filesystem của container. Nhưng nhiều app cần ghi:

- `/tmp`.
- Runtime cache.
- PID files.
- Temporary conversion artifacts.
- Application-generated certificates hoặc compiled template cache (nếu không cấu hình trước).

Thiết kế:

- Root filesystem read-only.
- Dedicated `emptyDir` hoặc volume cho đúng writable paths.
- Mount này có size limits và ownership phù hợp.
- Không đặt secrets vào writable shared volume.
- Định cấu hình app không tự ghi vào source directory.
- Unit/integration tests chạy dưới cùng filesystem permissions.
- Không giải quyết “permission denied” bằng cách chuyển cả root FS sang writable mà chưa đánh giá nguyên nhân.

**Một volume writable được mount có thể tạo attack surface riêng**. Quyền tối thiểu phải áp tại từng mount, không chỉ root filesystem.

## 16. Process execution: quyền gọi shell và argv

OS command injection xảy ra khi untrusted data trở thành command source:

```python
# Anti-pattern minh họa: không dùng ở production.
subprocess.run("convert " + user_filename, shell=True)
```

Cách tốt hơn khi cần CLI:

```python
import subprocess

def convert_file(approved_path: str, output_path: str):
    subprocess.run(
        [
            "/usr/bin/convert-tool",
            "--input", approved_path,
            "--output", output_path
        ],
        shell=False,
        check=True,
        timeout=10
    )
```

Đây là sketch: `/usr/bin/convert-tool` là **công cụ giả định**, không phải executable có sẵn. Trong production cần xác minh tool options, operand semantics, read/write scope, concurrency/output limits.

Least privilege bổ sung:

- Dedicated converter process/container.
- No DB/cloud admin token.
- No unnecessary network egress.
- Restricted filesystem mounts.
- Resource quotas và cancellation.
- No elevation/root/capabilities.
- Predefined executable and bounded argv policy.

**Không dùng shell string là một biện pháp phòng ngừa ở sink; confinement hạn chế hậu quả của tool nếu nó lỗi.**

## 17. Argument injection vẫn có thể xảy ra không qua shell

Khi gọi `subprocess.run([exe, user_arg], shell=False)`, dữ liệu không đi qua shell parser nhưng **CLI của executable vẫn có option parser**.

Ví dụ filename bắt đầu bằng `-` có thể bị hiểu là flag; điều này phụ thuộc từng chương trình. Một số commands hỗ trợ `--` để kết thúc options, một số không.

Review:

- Executable cho phép những options nào?
- User-controlled input là operand hay option?
- Có support `--` không? Ở vị trí nào?
- Allowed file types/path IDs được ràng buộc?
- Có thể dùng thư viện thay CLI không?
- Output arguments có trỏ tới tài nguyên protected ngoài scope không?
- Child process có kế thừa môi trường chứa secrets không?

**Không khẳng định argv array giải quyết mọi argument injection**; nó giải quyết shell interpolation nhưng parser riêng của chương trình con vẫn cần kiểm.

## 18. Chia tách runtime theo nhiệm vụ

Một anti-pattern:

```text
monolithic web process
  - API handling
  - upload parsing
  - thumbnail conversion
  - PDF renderer
  - database admin tasks
  - email sending
  - external URL fetch
  - AI tool execution
All share one OS user and cloud role
```

Một kiến trúc tốt hơn:

```text
API service → scoped queue → converter worker
            → scoped DB identity
            → restricted object store
Separate tool executor and URL-fetch broker
```

Lợi ích:

- Web API không giữ quyền converter.
- Converter không giữ DB credentials.
- URL-fetcher có riêng egress policy.
- Email worker không truy cập source data không cần.
- Resource quotas/alerts theo từng workload.
- Một sự cố ở renderer không mặc nhiên chiếm toàn bộ quyền API.

Chi phí gồm operation complexity, policy drift, queue consistency và khả năng debug; **tách process mà vẫn chia sẻ một credential toàn quyền thì quyền thực tế chưa được giảm**.

## 19. Workload identity và token ngắn hạn

Nhiều nền tảng hỗ trợ workload identity/federation để workloads lấy credentials ngắn hạn cho tài nguyên cần thiết thay vì lưu static cloud keys.

Review:

1. Identity gắn với đúng workload/pod/service account.
2. Trust policy giới hạn source subject/audience/environment.
3. Token được cấp audience/scope phù hợp.
4. TTL và refresh/revocation semantics rõ.
5. Không mount static key rộng khi federation đủ đáp ứng.
6. Cloud role permissions chỉ cho các actions/resources cần.
7. No credential reuse giữa dev/staging/prod.
8. Không log/project token vào HTML/LLM context.
9. Khi identity provider unavailable, protected operations fail closed, không fallback sang default admin key.

**Token ngắn hạn nhưng có quyền admin vẫn không phải least privilege**; phải giới hạn cả scope lẫn duration.

## 20. Egress network là một quyền

Một runtime có thể có khả năng kết nối:

- Database.
- Queue/broker.
- Internal services.
- Cloud metadata endpoints.
- Object storage.
- Public Internet.
- Package repositories.
- Observability collector.
- DNS resolver.

Với injection có khả năng SSRF, XML external entity, template/OS command hoặc prompt-driven tool call, open egress có thể biến lỗi application thành truy cập tài nguyên nội bộ hoặc truyền dữ liệu ra ngoài.

**Egress deny-by-default** có thể giúp:

- Chỉ cho service kết nối destinations thực sự cần.
- Chặn metadata/private/admin services với workloads không được phép.
- Tách URL fetcher có controls riêng.
- Giới hạn DNS/HTTP redirects.
- Ghi metrics/audit cho denied connections.
- Phòng vệ bổ sung cho endpoint policy.

NetworkPolicy hoặc firewall **không tự xác định một URL người dùng nhập có hợp lệ không**: cần kiểm scheme, hostname, resolved IP và redirects ở lớp ứng dụng.

## 21. Egress vs ingress: hai hướng quyền khác nhau

Một app chỉ cần được gọi qua gateway không có nghĩa nó cần được gọi trực tiếp bởi mọi pod. Tương tự app chỉ cần gọi DB không có nghĩa nó cần truy cập Internet.

| Luồng | Allowed connection | Ví dụ default deny |
|---|---|---|
| Client→gateway | HTTPS public | Không expose DB/worker |
| Gateway→web API | Service port | Không cho pod khác tùy ý vào |
| Web API→DB | DB endpoint/port | Không kết nối tới metadata |
| Web API→queue | Publish only by identity | Không admin topics |
| Worker→storage | Allowed bucket/prefix | Không mọi buckets |
| Converter→network | None nếu không cần | Deny Internet |
| Telemetry→collector | Collector endpoint | Không gửi raw PII ra host lạ |

Policy thực tế phải tính DNS, service discovery, health checks và control-plane traffic. Default deny sai có thể làm ứng dụng lỗi; fix bằng **allowlist cụ thể**, không mở toàn bộ egress.

## 22. HTTP client và SSRF: authorization ở cả URL lẫn kết nối

Một SSRF-prevention flow:

```text
Untrusted URL
  → strict parse & canonicalization
  → allowlisted scheme/host/port
  → DNS/IP classification
  → connection pinned to approved destination
  → recheck each redirect
  → bounded response parser
```

Kết hợp runtime:

- Egress firewall để chặn private/internal destinations ngoài nhu cầu.
- Không mount cloud admin credentials vào URL-fetcher.
- Không gửi auth headers/cookies tới unapproved origins.
- Resource/time/redirect caps.
- DNS resolution consistency/rebinding defenses.
- Safe logging (không raw signed URLs).
- Test với **dummy endpoints thuộc sandbox**, không dùng metadata production.

Một host allowlist mà HTTP client tự follow redirect sang destination khác **chưa đủ**.

## 23. Docker: baseline không root và không tự nâng quyền

Ví dụ một lệnh chạy container **trong môi trường thử nghiệm**:

```bash
docker run --rm \
  --user 10001:10001 \
  --read-only \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  --pids-limit=128 \
  --memory=256m \
  --cpus=0.5 \
  --tmpfs /tmp:rw,nosuid,nodev,size=32m \
  --network=none \
  example-app:tested
```

Đây là **minh họa cấu hình**, không phải lệnh phù hợp cho mọi service:

- `--network=none` chỉ dùng nếu ứng dụng không cần mạng; web service thường cần kết nối ingress/DB.
- UID/GID 10001 phải phù hợp image files, runtime permissions và mounts.
- `--cap-drop=ALL` có thể cần một allowlist capability nhỏ trong trường hợp đặc biệt.
- `--read-only` cần writable paths như `/tmp` có giới hạn.
- `--memory`/`--cpus`/`--pids-limit` tùy workload và môi trường cgroups.
- Security profile mặc định/LSM/seccomp cần được kiểm riêng.
- Image ở production cần supply-chain controls/pinned digest theo quy trình.
- Không mount Docker socket/host filesystem/secret directory không cần.

Không dùng `--privileged` để xử lý lỗi permissions trước khi xác định nguyên nhân.

## 24. Dockerfile: phân tách build quyền cao và runtime quyền thấp

Ví dụ ý tưởng:

```dockerfile
FROM node:22-alpine

WORKDIR /srv/app
COPY package*.json ./
RUN npm ci --omit=dev

COPY --chown=10001:10001 . .

USER 10001:10001
EXPOSE 8080
CMD ["node", "server.js"]
```

Đây là skeleton, cần đánh giá:

- Version/image base đã được hỗ trợ và pin bằng digest trong release.
- Build image có thể cần dev dependencies để compile trước khi chạy; nên dùng **multi-stage build** với artifact riêng.
- Non-root user trong image phải có quyền đọc source/dependencies và quyền ghi những paths cần thiết.
- Không copy `.env`, SSH keys, cloud credentials vào image.
- Build-time secrets không lưu trong layers.
- Không cài compiler/package manager trong runtime image nếu không cần.
- Image scanners/SBOM và dependency patching có owner.
- Container runtime vẫn cần `no-new-privileges`, seccomp, caps, network policy và grants ngoài Dockerfile.

**`USER 10001` không thu hồi quyền DB/cloud mà ứng dụng lấy từ environment hoặc metadata service.**

## 25. Kubernetes: Pod security context

Một Deployment fragment minh họa:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: reports-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: reports-api
  template:
    metadata:
      labels:
        app: reports-api
    spec:
      serviceAccountName: reports-api
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: example.test/reports-api:reviewed-version
          ports:
            - containerPort: 8080
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
            limits:
              cpu: "500m"
              memory: "256Mi"
          volumeMounts:
            - name: temp
              mountPath: /tmp
      volumes:
        - name: temp
          emptyDir:
            sizeLimit: "32Mi"
```

**Đây là manifest minh họa, chưa phải deployment production đầy đủ**:

- Image cần pin digest/verify provenance trong release process.
- Liveness/readiness, security policies, network ingress/egress và secrets cần cấu hình riêng.
- `automountServiceAccountToken: false` chỉ phù hợp nếu workload không cần gọi Kubernetes API từ trong pod hoặc không dựa vào cơ chế mount token đặc thù; workload identity integration phải được kiểm riêng.
- Quyền volume `/tmp` phải khớp UID/GID và filesystem thực tế.
- ServiceAccount `reports-api` phải tồn tại và có RBAC/IAM thực tế đúng scope.
- CPU throttling/memory limits cần đo theo tải, không copy số demo.
- Container image/runtime libraries phải hỗ trợ non-root + read-only filesystem.

## 26. Kubernetes: admission policy và Pod Security Standards

Kubernetes có **Pod Security Standards** với các mức như Baseline/Restricted, được enforce tùy cơ chế admission của cluster.

Review:

- Namespace có `enforce`/`audit`/`warn` labels đúng policy không?
- Restricted policy có áp cho workload hay chỉ ghi warning?
- Containers có `privileged: true`/host namespaces/hostPath/caps quá rộng không?
- Có kiểm `allowPrivilegeEscalation: false`, seccomp và non-root theo version policy?
- Workload exceptions có owner, lý do, expiry và compensating controls?
- Có thể bypass bằng ephemeral containers hoặc controllers được cấp quyền quá lớn không?
- Security context của init containers và sidecars có được xem không?
- Admission policy có được test trước khi deploy không?
- Có drift giữa clusters hoặc namespace?
- Runtime enforcement có khớp admission expectation không?

**Một namespace được gắn label `restricted` nhưng admission không enforce hoặc có bypass có thể không đạt kỳ vọng**. Kiểm kết quả tạo pod/đường áp policy thực.

## 27. Kubernetes: service account token không cần thì đừng mount

Kubernetes ServiceAccount token có thể cho workload gọi Kubernetes API theo RBAC được gán.

Nếu một web service không cần gọi Kubernetes API, cân nhắc:

```yaml
spec:
  automountServiceAccountToken: false
```

Nếu thật sự cần API:

- Dùng service account **riêng** theo workload.
- Chỉ bind verbs/resources/namespaces cần thiết.
- Không dùng default service account có grants rộng.
- Dùng projected bounded tokens/audience/expiration khi phù hợp.
- Không ghi token vào logs, crash dumps hoặc untrusted tools.
- Không cho worker/renderer nhận token của API service.
- Kiểm workload identity integrations có dùng token projection không trước khi tắt mount.

**Không nên tắt token mù quáng làm hỏng một identity integration**; mục tiêu là chỉ mount token có lý do và quyền tối thiểu.

## 28. Kubernetes RBAC: verbs, resources, namespaces

Ví dụ một worker cần đọc một nhóm ConfigMaps được cấp phép trong namespace:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: report-config-reader
  namespace: reports
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["report-settings"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: report-config-reader-binding
  namespace: reports
subjects:
  - kind: ServiceAccount
    name: report-worker
    namespace: reports
roleRef:
  kind: Role
  name: report-config-reader
  apiGroup: rbac.authorization.k8s.io
```

Lưu ý:

- `resourceNames` có ý nghĩa với một số verbs, như `get`/`update`; semantics với `list`/`watch` yêu cầu chú ý field selectors, nên đừng sao chép như wildcard restriction tổng quát.
- Role và RoleBinding là **namespaced**; không tự cho quyền trên các namespace khác.
- Worker có cần `get ConfigMap` trong runtime không, hay có thể inject settings khi deploy?
- Không thêm `secrets`, `pods/exec`, `roles`, `rolebindings`, `*` nếu không cần.
- RBAC chỉ kiểm Kubernetes API; không hạn chế DB/cloud IAM/network access.
- Kiểm `ClusterRoleBindings` hiện có vì chúng có thể mở rộng effective permissions.

Một grant `get report-settings` không cho phép đọc Kubernetes Secrets nếu không có grants khác.

## 29. RBAC escalation: đặc biệt cảnh giác quản lý role và pod

Một service account có các quyền sau cần review nghiêm ngặt:

- Tạo/sửa Roles/RoleBindings/ClusterRoleBindings.
- Tạo/sửa service accounts hoặc token requests.
- `pods/exec`/`pods/attach`/`pods/ephemeralcontainers`.
- Tạo pods với quyền mount secrets/service accounts khác.
- Truy cập `secrets` trong namespace.
- Sửa admission webhooks/policies.
- Đọc deployment env có secrets.
- Tạo CronJobs/Jobs với identity mạnh hơn.
- Truy cập Node API hoặc host namespaces.

Kubernetes có các cơ chế kiểm việc cấp quyền RBAC, nhưng không nên mặc định bất kỳ user nào có quyền tạo workload đều “ít quyền”. Khả năng chạy pod gắn một service account hoặc mount tài nguyên nhạy cảm có thể tạo đường **privilege escalation gián tiếp**.

Tách:

1. CI/deployment identity có quyền apply manifests.
2. Runtime service account chỉ có quyền cần khi xử lý request.
3. Cluster operator/admin identity thuộc kênh quản trị được giám sát.

## 30. NetworkPolicy Kubernetes: default-deny cần kiểm CNI

Một NetworkPolicy chỉ có ý nghĩa khi **network plugin thực thi NetworkPolicy semantics**. Ví dụ policy chặn toàn bộ ingress/egress cho pods mang nhãn `app=preview-renderer`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: preview-renderer-isolation
  namespace: reports
spec:
  podSelector:
    matchLabels:
      app: preview-renderer
  policyTypes: ["Ingress", "Egress"]
  ingress: []
  egress: []
```

Policy ví dụ này rất nghiêm ngặt: nó chặn cả DNS và các kết nối cần thiết nếu không có allow policy bổ sung.

Cần:

- Kiểm plugin/CNI thực sự enforce policy.
- Biết các traffic directions và namespace selectors cụ thể.
- Chỉ thêm allow rules cho DNS/DB/queue/collector cần thiết.
- Test connections **từ trong pod** đến allowed và denied destinations.
- Kiểm hostNetwork, NodeLocal DNS, service mesh, egress gateways và managed platform behavior.
- Có default-deny toàn namespace nếu thiết kế yêu cầu, không chỉ một workload.
- Không suy Standard NetworkPolicy hỗ trợ hostname/FQDN rules trực tiếp; nếu cần dùng extension/egress proxy với contract rõ.

**Số lượng NetworkPolicy manifests không chứng minh egress đã bị chặn trên cluster đang chạy.**

## 31. Namespace isolation không thay tenant isolation

Kubernetes namespace tách một số resources/config/RBAC scopes, nhưng không tự:

- Tách dữ liệu trong cùng database.
- Tách người dùng cuối ở cùng service.
- Ngăn kết nối mạng nếu thiếu policy.
- Giới hạn Cloud IAM role gắn với workload.
- Tạo authorization giữa tenants.
- Ngăn shared bucket credentials đọc prefix khác.
- Bảo vệ secrets khi một service account có grants rộng.

**Tenant boundary ở application/data layer vẫn phải kiểm trên từng resource**, kể cả khi mỗi nhóm service chạy ở namespace riêng.

## 32. ResourceQuota, LimitRange và per-process quotas

Một injection có thể không mở rộng quyền dữ liệu nhưng tạo **resource amplification**: query quá đắt, template recursion, decompress XML/JSON, subprocess fan-out, webhook retry storms.

Các lớp giới hạn:

- Kubernetes `ResourceQuota`: tổng resource usage/objects theo namespace.
- `LimitRange`: default/min/max resource requests/limits cho containers/pods theo policy.
- Pod/container CPU/memory/pids limits.
- OS file descriptors, process and filesystem quotas.
- HTTP body/decoded bytes/time limits.
- DB statement timeout, row/result limits.
- Queue in-flight/visibility/redrive/retention limits.
- Tool call budget và concurrency.
- Per-user/tenant quotas.

**CPU/memory limit không phải authorization**, nhưng giúp giảm tác động availability/cost từ nguồn ít tin cậy. Limit quá thấp cũng gây crash/retry loops; đo và kiểm theo tải thật.

## 33. Database identity: ứng dụng không được dùng migration owner

Database thường có các lớp identity:

- DBA/admin: quản trị cluster, roles, backups.
- Schema owner/migration: DDL, migrations.
- API runtime: đọc/ghi đúng objects và operations.
- Read-only reporter: SELECT trên approved views/tables.
- Background writer: UPDATE/INSERT trên tập objects cụ thể.
- Audit/analytics: quyền riêng, được quản trị.

Một runtime service không nên giữ thông tin đăng nhập của migration owner chỉ vì startup cần chạy migrations. Tách migration thành controlled deployment job, với credentials và audit riêng.

**Một schema có prepared statements nhưng service kết nối với quyền superuser vẫn có blast radius lớn khi một code path khác bị khai thác.**

## 34. PostgreSQL GRANT: minh họa runtime read-only role

Ví dụ **chỉ để trình bày ý tưởng trong database thử nghiệm**:

```sql
-- Thực thi bằng migration/admin identity, không phải app runtime.
CREATE ROLE report_runtime NOLOGIN;

GRANT CONNECT ON DATABASE appdb TO report_runtime;
GRANT USAGE ON SCHEMA report_api TO report_runtime;
GRANT SELECT ON TABLE report_api.tenant_report_view
  TO report_runtime;
```

`report_runtime` là role nhóm `NOLOGIN`; một login role riêng có thể được cấp membership theo policy, không dùng password hardcoded trong source. Cần đánh giá:

- Membership và grants kế thừa thực tế.
- PUBLIC/default grants, schema privileges và views/functions.
- Chỉ đọc approved **view** có thể giảm exposure nhưng phải xem view-owner/security semantics, policy và column projection.
- Không cấp SELECT trên sensitive base tables nếu chỉ cần view.
- Không cấp DDL/GRANT/migration quyền.
- Có thể dùng read-only connection mode/DB roles và statement timeouts, nhưng đó không thay per-resource authorization.
- Database grants tùy dialect/provider; ví dụ này thuộc PostgreSQL.

Không áp `REVOKE PUBLIC` hoặc sửa global grants trên production bằng một snippet không kiểm blast radius của các workloads khác.

## 35. Row Level Security giảm phạm vi rows nhưng không thay query binding

PostgreSQL RLS có thể giúp giới hạn rows theo tenant context. Ví dụ khái niệm:

```sql
ALTER TABLE app.orders ENABLE ROW LEVEL SECURITY;

CREATE POLICY tenant_order_read
ON app.orders
FOR SELECT
TO app_runtime
USING (
  tenant_id = current_setting('app.current_tenant', true)::uuid
);
```

Điều kiện quan trọng:

- `app.current_tenant` phải được thiết lập **từ verified principal**, không từ raw request.
- Nên đặt trong transaction qua `SET LOCAL` hoặc `set_config(..., true)` trước các queries tương ứng.
- Reset/transaction boundaries khi dùng connection pool để tránh tenant-state leakage.
- App runtime role không là table owner bypass RLS hoặc có `BYPASSRLS`; xem `FORCE ROW LEVEL SECURITY` khi cần và review owner semantics.
- `USING`/`WITH CHECK` cho SELECT/UPDATE/INSERT/DELETE cần design theo thao tác.
- Functions/views/SECURITY DEFINER có thể thay quyền/visibility, phải review.
- RLS chỉ giới hạn table rows theo policy; không vô hiệu hóa mọi SQL expressions, functions hay side effects.
- Missing/invalid tenant context phải deny hoặc error, **không dùng global fallback**.

**Không coi RLS là lý do để ngừng parameterize SQL hoặc bỏ resource authorization ở application**.

## 36. Connection pools và session privilege leakage

DB connections thường được tái sử dụng giữa requests/tenants.

Rủi ro:

- Tenant/session variable không được reset.
- Session role bị đổi bằng `SET ROLE` rồi lưu trong pool.
- Temporary table hoặc prepared statement chứa context cũ.
- Transaction bị giữ mở sau exception.
- Connection được chia sẻ đồng thời sai cách.
- Retry dùng một connection khác có session state mặc định rộng.
- Search path được đặt từ untrusted input.
- SECURITY DEFINER functions không giới hạn dynamic SQL/search_path.

Review:

1. Pool reset behavior theo driver/runtime.
2. Explicit transaction boundaries và rollback trên lỗi.
3. Scoped `SET LOCAL` khi phụ thuộc transaction context.
4. Không dùng session state toàn cục cho principal ngoài policy.
5. Tests xen kẽ tenant A/B trên cùng pool và dưới concurrency.
6. Kiểm permission context tại thời điểm query thực thi.
7. Không log secrets/SQL bind values.

**Connection pooling là điểm runtime có thể làm lẫn quyền dù query source an toàn.**

## 37. Stored procedures và definer rights

Stored procedures có thể chạy theo quyền caller hoặc owner/definer, tùy DB/dialect.

Các câu hỏi:

- Proc được grant `EXECUTE` cho role nào?
- Proc có đọc/ghi tables ngoài quyền trực tiếp của caller không?
- Input có được bind, hay proc tự dựng dynamic SQL?
- Proc có SECURITY DEFINER/owner semantics được review?
- Search path/schema resolution có bị ảnh hưởng từ caller?
- Proc trả data nào, có tenant/resource validation không?
- Có side effects như file/network/external programs không?
- Error/retry path có gọi privileged proc khác không?
- DB runtime role có cần gọi proc đó không?

**Grant `EXECUTE` trên một stored procedure quyền cao là một capability đáng kể**, không phải tự động ít quyền vì caller không có SELECT trực tiếp trên bảng nền.

## 38. Cloud IAM: tách quyền theo service, không theo cluster chung

Một cloud workload có thể cần:

- Object storage GET/PUT trong prefix.
- Queue publish/consume.
- Secret read cho đúng ứng dụng.
- Database auth/connect.
- Logging/monitoring write.
- Key management operations.
- Invocation của một service khác.

Review:

1. Mỗi workload identity độc lập?
2. Action allowlist cụ thể?
3. Resource ARNs/IDs/prefixes chính xác?
4. Có wildcard trên sensitive services không?
5. Role trust policy chỉ cho đúng workload subject/audience?
6. KMS/key grants có rộng hơn storage policy không?
7. Có cross-account/cross-project assumptions?
8. Token TTL/session boundaries hợp lý?
9. Không dùng static root/admin keys?
10. Có effective IAM permission tests và access reviews?

IAM provider có semantics policy riêng; không copy một JSON policy từ cloud A sang cloud B và giả chúng tương đương.

## 39. Object storage: quyền theo bucket/prefix và identity

Một worker có thể chỉ cần:

```text
GET objects:
  bucket=reports-input
  prefix=tenant-A/jobs/...

PUT objects:
  bucket=reports-output
  prefix=tenant-A/exports/...
```

Đó là **mô hình quyền minh họa**, không phải bảo đảm rằng một role static dùng chung cho mọi tenants có thể tự giới hạn theo `tenant-A` trong mọi cloud.

Thiết kế:

- Nếu một worker phục vụ nhiều tenants, dùng short-lived scoped credentials/capabilities khi nền tảng hỗ trợ, hoặc broker có authorization rõ.
- Không dựa vào raw key prefix do request tự khai.
- Object ownership/ACL/policies phải được kiểm ở upload và download.
- Không cấp LIST/DELETE mọi objects nếu không cần.
- Signed URL cần scope key/action/TTL/content metadata theo policy.
- URL/token không xuất hiện trong logs hoặc model context.
- Worker không có quyền đọc các buckets chứa secrets.
- Egress tới object storage nên được kiểm theo network policy nếu khả thi.

**Prefix chỉ có giá trị bảo vệ khi identity policy thật sự enforce prefix**, không phải khi code tự hứa “chỉ dùng prefix này”.

## 40. Secrets: ai có thể đọc credential nào?

Khi xem một container bị injection, cần hỏi “nó có thể đọc token nào?” chứ không chỉ “nó chạy root hay non-root?”.

Sources:

- Environment variables.
- Mounted secret files.
- Service account projected tokens.
- Cloud metadata credential endpoints.
- Configmaps bị dùng nhầm cho secrets.
- Process command-line arguments.
- Child process environment.
- Debug endpoints/crash dumps/logs.
- Shared volumes/host mounts.
- Cached credentials trong memory.

Phòng vệ:

- Mount/allow only secrets cần cho workload.
- Tách DB/cloud/tool credentials theo service.
- Short-lived credentials/rotation.
- Restrict secret read via IAM/RBAC/filesystem.
- Không đưa secrets vào subprocess env nếu không cần.
- Không expose env/config qua debug/metrics endpoints.
- Runtime logging/crash artifacts có privacy policy.
- Xử lý revocation/incident response để thay compromised secrets.

**Không thể chứng minh least privilege chỉ bằng `runAsNonRoot` nếu toàn bộ credentials vẫn nằm trong environment của process.**

## 41. Queues: action permissions và message provenance

Một producer chỉ cần publish nên không tự được consume/delete/admin messages của mọi topic.

Một worker consume cần:

- Quyền đọc đúng queue/subscription.
- Quyền ack/retry/dead-letter theo contract.
- Không có quyền đổi policies/tạo queues tùy ý.
- Message schema version, authenticity và size caps.
- Idempotency/ordering/out-of-order handling.
- Tenant/action/resource authorization trong payload và context.
- Retry/dead-letter retention có controls cho PII.
- Bounded in-flight count, concurrency, visibility timeout.
- Không tin actor/tenant chỉ vì message đến từ internal queue.

Nếu worker có broad DB/cloud identity, một forged/malformed queue message có thể khuếch đại quyền. **Queue ACL và schema/authorization bên trong message là những lớp khác nhau.**

## 42. Async workers: quyền tại thời điểm thực thi

Một API có thể authorize job khi enqueue, nhưng worker chạy sau vài phút/giờ:

```text
t0: principal requests report
t1: API validates and authorizes
t2: event queued
t3: permission or ownership changes
t4: worker executes export
```

Câu hỏi:

- Policy là **snapshot capability** có TTL/phạm vi được thiết kế hay yêu cầu reauthorize ở t4?
- Worker có cần end-user scope hay chỉ system role với các constraints riêng?
- Job có expiry, resource ID, tenant và actor provenance?
- Có thể reuse/copy job ID sang tenant khác không?
- Có idempotency key và bounded retries?
- Worker có quyền đọc dữ liệu ngoài job scope?
- Nếu authz service unavailable, có fail closed hoặc deny tại operation không?
- Export output có được bảo vệ cả lúc tạo và tải?

**Runtime worker identity và end-user authorization đều phải rõ**, không mặc định service account “được quyền làm mọi điều” vì chạy background.

## 43. Tool executor và AI agent: capability cụ thể cho hành động

Trong hệ thống có LLM/agent, model có thể **đề xuất** gọi tool, nhưng đề xuất không phải quyền thực thi.

Luồng tốt:

```text
User intent + untrusted retrieved content
   → Model proposes tool call
   → Typed tool schema validation
   → Verified user principal
   → Action/resource/destination policy
   → Scoped runtime capability
   → Bounded execution + audit
```

Review:

- Tool names/functions có allowlist không?
- Tool arguments có typed domain schemas và size limits không?
- Có action-specific authorization chứ không chỉ “user logged in”?
- Destination (email, URL, file, cloud key) được kiểm?
- Confirmation policy cho actions nhạy cảm nếu áp dụng?
- Tool credentials có scope hẹp, TTL ngắn?
- Có chống prompt injection từ webpage/document/tool output?
- Retry/cancellation không duplicate destructive action?
- Model không có direct access tới root/admin token?
- Secrets không bị đưa vào untrusted context hoặc log?

**Một system prompt nói “không làm việc nguy hiểm” không thay quyền tối thiểu ở tool runtime.**

## 44. Human approval và Just-in-Time privilege

Một số tác vụ thật sự cần quyền cao, ví dụ migration, emergency remediation hoặc protected export.

Thay vì cấp thường trực:

1. Tách high-privilege action ra một controlled operation/service.
2. Yêu cầu actor có authority phù hợp và approval khi chính sách quy định.
3. Cấp quyền/capability trong thời gian ngắn.
4. Bind permission vào exact action/resource/tenant/environment.
5. Ghi audit event và correlation ID.
6. Không để token tồn tại trong một long-lived web process.
7. Khi timeout/retry, xác minh approval/expiry.
8. Có revocation và post-action review.
9. Không truyền high-privilege capability vào user-editable templates hoặc AI retrieval context.

**Just-in-time privilege** giảm thời gian tồn tại của quyền nhưng không đủ nếu phạm vi quyền vẫn quá rộng hoặc approval có thể bị giả.

## 45. Capability-based design: grant đúng tài nguyên, đúng thao tác

Thay vì cho worker quyền toàn bucket và truyền key do caller chọn, API có thể tạo một **scoped operation capability**:

```text
capability:
  issuer: trusted service
  subject: export-worker
  action: write
  resource: export/opaque-id
  tenant: A
  expires: short TTL
  audience: object-write-broker
  nonce/idempotency: bounded identifier
```

Đây là **mô hình**, không phải một JSON token chuẩn hay schema nên copy nguyên xi. Thực thi cần:

- Chữ ký/MAC hoặc kênh authorization tin cậy.
- Audience/issuer/subject verification.
- TTL, replay constraints, revocation khi cần.
- Không cho user tự tạo capability.
- Không mở rộng action/resource sau verify.
- Giới hạn output size, content type và mutation.
- Không log capability token nguyên văn.
- Nếu broker chỉ cho một write, backend IAM cũng cần giới hạn broker và audit.

Điều quan trọng là quyền được **gắn vào một capability có kiểm chứng**, không phụ thuộc tên biến `approved=true` do caller có thể sửa.

## 46. Permission review: bắt đầu từ thao tác thực tế

Một cách kiểm kê quyền:

1. Liệt kê tất cả use cases và scheduled jobs.
2. Với mỗi use case, ghi **subject, action, resource, environment, duration**.
3. Theo trace thực tế tới DB queries, cloud API operations, file opens, network connections và tool calls.
4. Ghi riêng read/write/delete/admin.
5. Ghi các credentials và service accounts từng callsite sử dụng.
6. Phân biệt quyền cần **khi khởi động** với quyền cần **lúc nhận request**.
7. Tách migrations và incident operations khỏi runtime credentials.
8. Kiểm grants kế thừa, default roles và policies có điều kiện.
9. Viết negative tests cho từng thao tác không được phép.
10. Loại bỏ quyền chưa dùng, ghi owner và thời hạn exception.

Một quyền không thấy xuất hiện trong logs chưa chắc không được dùng; cần xem code paths ít xảy ra, disaster recovery, job định kỳ và rollback operations. Tuy nhiên **quyền vô chủ không nên được giữ mãi “cho chắc”**.

## 47. Right-sizing theo hành động, không theo tên microservice

Tên service `reports-service` có thể che nhiều nhiệm vụ:

- Lấy danh sách báo cáo.
- Xem bản preview.
- Tạo CSV.
- Tải file.
- Xóa export cũ.
- Truy cập external provider.
- Gửi email.

Nếu tất cả action chạy dưới cùng một identity có quyền của action mạnh nhất, một SQL/path/template injection ở preview có thể tiếp cận quyền delete/email không liên quan.

Các lựa chọn:

- Separate read/command services.
- Separate worker identities per queue or job type.
- Constrained broker/sidecar cho privileged operation.
- Scoped database credentials.
- Request-aware capability checks.
- Safe command gateway cho subprocesses.
- Egress gateway cho external fetch.

Không bắt buộc tạo microservice mới cho mỗi hàm; có thể dùng **authorization broker và separate process**. Mục tiêu là quyền không bị chia sẻ vượt nhu cầu.

## 48. Một process có nhiều credentials vẫn là một principal mạnh

Ví dụ một process được cấp:

```text
DB read-only login
Object storage read/write role
Message queue publish token
Email provider API token
Kubernetes API service account token
```

Mặc dù từng credential có vẻ ít quyền, **tập hợp quyền** có thể đủ để lấy dữ liệu và exfiltrate qua email, hoặc gửi một job có quyền mạnh hơn.

Review:

- Credentials có dùng chung process không?
- Một thành phần parser/rendering ít tin cậy có thể đọc env/files/secrets của phần còn lại không?
- Có đường từ untrusted input đến credential-aware tool client?
- Có thể combine các actions để thực hiện một forbidden workflow không?
- Network egress có ngăn destination không cần không?
- Audit liên kết actions với original verified principal không?
- Có tách long-lived admin token khỏi web process không?

Least privilege cần xét **composition of capabilities**, không chỉ từng policy một.

## 49. Resource-level authorization và SQL tenant predicate

Một app account có thể được DB cấp `SELECT` trên bảng orders, nhưng người dùng cuối chỉ có quyền xem đơn của tenant mình.

Ví dụ:

```python
def get_order(cursor, principal, order_id):
    cursor.execute(
        "SELECT id, tenant_id, amount "
        "FROM orders WHERE id = %s AND tenant_id = %s",
        (order_id, principal.tenant_id)
    )
    row = cursor.fetchone()
    if row is None:
        return None
    return row
```

Điều kiện:

- `principal.tenant_id` đã được xác thực, không lấy từ body/query.
- `order_id` chỉ được bind dưới dạng value.
- Caller có quyền `orders.read`, không chỉ sở hữu tenant.
- Có per-resource policy nếu orders có chia sẻ/roles đặc biệt.
- Query không fallback sang `WHERE id=%s` khi không thấy kết quả.
- Nếu RLS được dùng, pool/session tenant context phải đúng.
- Response DTO lọc fields người dùng được phép thấy.

**DB grants là quyền của ứng dụng; per-resource authorization là quyền của người dùng cuối**. Cả hai phải đúng.

## 50. Cross-tenant tests quan trọng hơn tên role

Fixture:

```text
Tenant A: order A-1, export A-X, object A/file
Tenant B: order B-1, export B-X, object B/file
Principal A has orders.read and exports.create only in A
Principal B has orders.read and exports.create only in B
```

Tests cần:

- Principal A đọc A-1 thành công.
- Principal A đọc B-1 bị chặn, không trả fields.
- Principal B đọc B-1 thành công.
- Principal A không thể đổi tenant qua request body/header.
- Cache hit cũng không trả object B.
- Worker export không lấy data B nếu job chứa forged tenant B.
- Object storage key B không tải bằng signed URL của A.
- AI tool không được gọi action trên resource B bằng principal A.
- Resource owner đổi trong quá trình async job thì quyền áp theo policy đã định.

Không cần dữ liệu thật; dùng **dummy IDs và fixture DB**. Assertion cần kiểm exact IDs/side effects, không chỉ 403.

## 51. Runtime isolation không thay query grammar

| Injection/bug | Phòng ngừa trực tiếp | Runtime least privilege bổ sung |
|---|---|---|
| SQL injection | Prepared/bound values, allowlisted identifiers | DB role hạn chế, RLS, no DDL/admin |
| NoSQL injection | Typed DSL, không nhận raw operator objects | Limited collection/database account |
| OS command injection | Không shell concat, fixed argv | Non-root worker, no caps, sandbox/egress |
| Argument injection | Option/operand validation | Restricted executable/filesystem |
| LDAP/XPath injection | Grammar-specific safe builder/variables | Directory-scoped identity, no admin bind |
| SSTI | Trusted templates và data binding | Template engine không có file/network APIs tùy ý |
| XSS | Contextual encoding và safe DOM | Session scope, server authz, CSP defense-in-depth |
| XML/XXE | Harden parser, no external resolution | Egress denied, no sensitive file mounts |
| SSRF | URL/destination validation and redirects | Network egress allowlist, no metadata credential |
| Deserialization | Safe formats, type allowlists, quotas | Restricted process/OS/filesystem |
| Prompt injection | Instruction/data separation, tool guard | Scoped tool runtime capability, JIT approval |
| BOLA | Per-resource authorization | Tenant-scoped DB/storage policies |

Không lấy **một** cột làm chứng cứ cột kia đã được thực hiện.

## 52. Negative tests: “bị từ chối” phải có bằng chứng

Một test quyền tối thiểu tốt cần chứng minh:

1. Attempted unauthorized action được nhận diện.
2. Permission check xảy ra trước protected effect.
3. Effect không xảy ra dù response trông có vẻ lỗi.
4. Không có fallback sang role/service mạnh hơn.
5. Không tạo background job sẽ thực thi sau.
6. Không có data leak qua error/log/cache.
7. Retry không thay principal hoặc scope.
8. Có audit event và reason code bounded.
9. Một valid action trong allowlist vẫn hoạt động.
10. Test chạy trong môi trường có runtime config giống production ở những điểm cần kiểm.

**HTTP 403/500 đơn lẻ không chứng minh DB/queue/file/network side effect bằng không**.

## 53. Python test: không cho enqueue nếu policy không Permit

Ví dụ pattern:

```python
import pytest
from unittest.mock import AsyncMock

async def create_export(policy, queue, principal, resource):
    decision = await policy.evaluate(
        principal=principal,
        action="exports.create",
        resource=resource
    )
    if decision != "permit":
        raise PermissionError("Export not permitted")
    await queue.enqueue(
        {"resource": resource, "actor": principal.user_id}
    )

@pytest.mark.asyncio
@pytest.mark.parametrize("decision", ["deny", "indeterminate"])
async def test_nonpermit_does_not_enqueue(decision):
    policy = AsyncMock()
    policy.evaluate.return_value = decision
    queue = AsyncMock()
    principal = type("P", (), {"user_id": "U-A"})()

    with pytest.raises(PermissionError):
        await create_export(policy, queue, principal, "A-X")

    queue.enqueue.assert_not_awaited()
```

Đây là **test sketch cho behavior**, chưa là production authorization: real implementation cần bind trusted tenant, scope resource, job schema, expiry/idempotency và queue authenticity. Test thêm policy throws/timeouts và xác minh không có side effects.

## 54. PostgreSQL RLS: test hai tenants qua cùng pool

Một integration scenario:

```text
1. Begin transaction for verified principal A.
2. SET LOCAL app.current_tenant = A.
3. SELECT from orders -> only tenant A.
4. Commit or rollback; return connection to pool.
5. Begin transaction for verified principal B.
6. SET LOCAL app.current_tenant = B.
7. SELECT from orders -> only tenant B.
8. Without tenant context, SELECT -> deny/empty/error per policy.
9. Concurrent A/B requests do not share mutable transaction/session state.
```

Khi test:

- Connect bằng đúng DB runtime role, không owner/admin.
- Truy vấn giống app thật, không chạy test bằng superuser.
- Test `UPDATE`/`INSERT`/`DELETE` với `WITH CHECK`/policies đúng thao tác.
- Review SECURITY DEFINER functions/views.
- Không bỏ query parameterization.
- Test pool error path rollback.
- Không khẳng định tất cả PostgreSQL versions/drivers reset state giống nhau; xác minh với adapter thực.

**RLS test chạy dưới DB owner có thể cho kết quả gây hiểu nhầm** vì owner/BYPASSRLS semantics.

## 55. Kubernetes RBAC test: effective grant có đúng không?

Trong môi trường được cấp phép, operator có thể kiểm effective permissions qua Kubernetes authorization review APIs hoặc CLI `auth can-i` với service-account impersonation.

Ví dụ những assertions cần có:

```text
reports-api:
  may get own ConfigMap?        only if designed
  may list Secrets?             NO
  may create Pods?              NO
  may use pods/exec?            NO
  may create RoleBindings?      NO
  may access cluster nodes?     NO

report-worker:
  may get approved job config?  YES if needed
  may access other namespaces?  NO
```

Cần kiểm RBAC cả RoleBindings, ClusterRoleBindings và service-account group grants. Các tests không nên cần tạo resources trái phép để chứng minh denial nếu có thể dùng authorization review API.

**RBAC deny không nói gì về S3/IAM/DB rights**; đó là những tests riêng.

## 56. Linux runtime test: UID, mounts, capability, syscall policy

Behavioral checks nên kiểm:

- Effective UID/GID đúng account.
- Không có unexpected supplementary groups.
- Capability bounding/permitted/effective sets không vượt policy.
- `no_new_privs` đang có hiệu lực khi thiết kế yêu cầu.
- Root filesystem read-only.
- Chỉ writable mount paths được phép.
- Không mount host credentials, Docker socket, host root.
- App vẫn hoạt động khi không có root.
- Forbidden file write/read bị deny.
- Process spawn/file/network operations ngoài policy bị deny.
- Seccomp/AppArmor/SELinux profile active, không unconfined ngoài exception.
- OOM/CPU/pids limits hoạt động và có runbook.

Không cần cố thực hiện kernel escape để chứng minh policy. Dùng **harmless probes** trên test pod/VM, API introspection và review configuration.

## 57. Network egress test dùng dummy endpoints

Một negative test về egress nên:

1. Dựng allowed HTTP service trong sandbox.
2. Dựng denied HTTP service trong sandbox ở destination/policy scope khác.
3. Xác minh workload gọi được allowed destination.
4. Xác minh workload không kết nối tới denied destination.
5. Xem CNI/firewall/mesh logs cho reason hợp lệ.
6. Test redirect từ allowed endpoint sang denied test endpoint.
7. Test DNS policy và direct-IP path nếu relevant.
8. Không dùng cloud metadata production hay internal sensitive hosts làm target.
9. Xác minh timeout không gây uncontrolled retries.
10. Kiểm URL parsing ở app vẫn reject unapproved schemes/hosts.

Một denied connection không chứng minh application URL validation đúng. Một allowed connection cũng không chứng minh user có quyền thao tác đó.

## 58. Negative test cho object storage và signed URLs

Fixture:

```text
Tenant A -> object A/exports/report.csv
Tenant B -> object B/exports/report.csv
Broker authorized for A/report only
```

Assertions:

- Worker A có thể PUT/GET object A/report theo policy.
- Worker A không GET/PUT object B.
- Worker A không LIST toàn bucket nếu không cần.
- Actor A không thể yêu cầu signed URL cho B.
- Signed URL hết hạn đúng contract.
- URL chỉ authorize exact action/resource.
- Bounded upload/download bytes.
- Không log signed URL/token.
- Error path không đổi key/prefix sang wildcard.
- Cloud role/member effective permissions không mở rộng policy.

Nếu cloud/provider không hỗ trợ scoped temporary credentials đủ hẹp, dùng **broker** với IAM quyền giới hạn và app-level authorization, có network/audit controls; không mặc định static role với full bucket access là đáp án duy nhất.

## 59. Logging và audit không phải quyền “miễn phí”

Logs/traces có thể làm lộ:

- Tokens, secrets.
- SQL bind parameters.
- PII/customer records.
- Raw XML/JSON.
- File paths hoặc URLs chứa credentials.
- Subprocess argv/environment.
- LLM prompts/tool outputs.
- Access policy decisions và tenant IDs.
- User-provided CR/LF gây log injection.

Runtime logging role nên chỉ được ghi vào collector/bucket/topic cần thiết, không được sửa audit logs đã phát hoặc đọc log tenants khác.

Review:

- Collector endpoint và egress allowlist.
- Redaction và retention.
- Logging levels production.
- Metric cardinality (không raw IDs làm labels).
- Read permissions cho support/SRE.
- Secret rotation và incident replay.
- Audit event nguồn gốc principal.
- Monitoring nếu telemetry mất dữ liệu.

**Một service chỉ có quyền log-write vẫn có thể exfiltrate data** nếu event body không được kiểm và collector đọc bởi bên khác; cần data minimization.

## 60. Resource exhaustion: quyền tính toán cũng có giới hạn

Một command/template/regex/query injection có thể gây:

- CPU saturation.
- Memory exhaustion.
- Process/fd leak.
- DB connection pool exhaustion.
- Large query result serialization.
- Deep XML/JSON parsing.
- Archive decompression expansion.
- LLM tool-call multiplication.
- Retry amplification và queue backlog.

Defense-in-depth:

- Bounded body/decoded bytes/depth/count.
- Request timeouts và cancellation semantics.
- DB statement/transaction timeouts.
- Process CPU/memory/pids limits.
- Per-user/tenant rate/quota.
- Max concurrent workers/jobs.
- Backpressure và dead-letter rules.
- Output-size caps.
- Cost/usage monitoring.
- Fail closed cho hành động không thể xác minh.

**Không suy HTTP timeout sẽ luôn dừng DB query, subprocess hoặc background worker**. Test side effects và cleanup.

## 61. Windows service runtime và ACLs

Least privilege không chỉ dành cho Linux/Kubernetes. Trên Windows, cần xem:

- Dedicated service accounts và gMSA khi phù hợp.
- Local admin group membership.
- File/registry ACLs.
- Service logon rights.
- Token privileges và impersonation.
- Application pool identities/IIS.
- Network shares/SMB access.
- Credential Manager/cert private key ACLs.
- Process creation rights và constrained PowerShell khi dùng.
- Service executable/config file permissions.
- Isolation của background jobs và scheduled tasks.

Một Windows service chạy dưới account thường nhưng có write permission tới service binary/config hoặc privileged network share có thể vẫn tạo privilege escalation. **Kiểm effective token và ACLs**, không chỉ tên account.

## 62. VM, container và sandbox có trade-off

| Môi trường | Ưu điểm | Cần chú ý |
|---|---|---|
| OS process isolation | Nhẹ, áp UID/ACL/capability | Chia sẻ kernel/host |
| Container | Packaging, namespaces/cgroups | Shared kernel, runtime/mount misconfig |
| VM | Kernel riêng, cách ly mạnh hơn theo threat model | Chi phí khởi động/vận hành |
| MicroVM / sandbox | Hạn chế exposed host attack surface | Giới hạn capabilities, storage/egress đặc thù |
| Browser sandbox | Giới hạn web content trong browser process | Browser permissions/server authz riêng |
| DB RLS / scoped role | Hạn chế dữ liệu theo rows/permissions | Session/owner/definer semantics |
| Tool broker | Kiểm action, resource, destination | Có thể thành privileged chokepoint |

Không tồn tại một sandbox “chắc chắn tuyệt đối”. Chọn lớp cách ly dựa trên mức tin cậy của code/content, khả năng thực thi native, dữ liệu nhạy cảm và chi phí vận hành.

## 63. Service mesh/mTLS là danh tính kết nối, không phải quyền nghiệp vụ

Service mesh có thể cung cấp:

- Workload identity.
- mTLS cho service-to-service.
- Network-level authorization theo service/method/path.
- Telemetry, retries và timeouts.
- Egress policies/sidecars.

Nhưng:

- Mesh Permit từ `frontend` đến `orders-api` **không cho phép mọi end user** đọc mọi order.
- HTTP method/path rule không thay authorization trên resource ID.
- Mesh identity không bảo đảm payload/schema hợp lệ.
- Một service account rộng có thể gọi nhiều endpoints trái nhu cầu.
- Retry policies có thể nhân side effects nếu non-idempotent.
- Proxy bypass/sidecar exclusion/host networking cần review.

**mTLS xác thực peer workload**, còn per-user/per-object authorization phải được thực thi tại domain boundary.

## 64. Ownership và lifecycle của grants

Mọi quyền quan trọng cần có:

- Owner chịu trách nhiệm.
- Workload/use case cụ thể.
- Resource/action scope.
- Environment.
- Ngày review.
- Evidence tests.
- Exception/expiry nếu quyền vượt baseline.
- Change approval.
- Revoke/rollback plan.
- Audit events.
- Dependency/rotation considerations.

Một grant đã không còn cần vì feature bị xóa phải được thu hồi. **Permission creep** thường đến từ quyền “tạm thời” nhưng không có ngày hết hạn hoặc không ai chịu trách nhiệm.

## 65. Quyền tạm thời lúc migration và startup

Một mô hình xấu:

```text
Web application startup
   → run migrations using admin credential
   → start accepting external requests
   → retain admin credential in process environment
```

Mô hình tốt:

```text
Controlled deployment job
   → use migration identity
   → apply approved schema changes
   → exit and revoke/expire credential

Web application runtime
   → use scoped runtime identity
   → no DDL/admin credential mounted
```

Nếu ứng dụng cần tự cập nhật schema ở runtime vì sản phẩm đặc thù, đó là **explicit privileged capability** cần thiết kế riêng, có approval, logs, change controls và không nằm trong mọi request handler.

## 66. Case study 1: SQL injection và tài khoản DB quá rộng

### Bối cảnh

Một endpoint báo cáo nhận `sort` từ HTTP query, sau đó ghép trực tiếp thành SQL `ORDER BY`. Ứng dụng chạy với DB account dùng chung cho cả migrations và runtime.

```text
Untrusted sort
     → SQL string interpolation
     → DB connection as schema owner
     → Broad table and DDL permissions
```

### Root causes

1. **Injection:** dynamic SQL syntax do user quyết định.
2. **Privilege amplification:** runtime role có DDL/grants ngoài nhu cầu.
3. **Missing tenant scope:** một vài query không lọc tenant.
4. **Poor error handling:** lỗi query có fallback sang broad read.

### Sửa theo hai lớp

- Bind scalar values; map sort identifiers sang server-owned constants.
- Scope queries theo verified principal/tenant; test selected rows.
- Tách migration identity khỏi application runtime.
- Runtime DB role chỉ nhận approved SELECT/CRUD, không owner/DDL.
- Sử dụng views/RLS nếu thích hợp và đúng semantics.
- Xử lý query error fail closed, không chạy truy vấn ít ràng buộc hơn.
- Kiểm DB grants sau khi deploy, không chỉ trong migration SQL.

### Regression tests

- Invalid sort không gọi database.
- Valid sort tạo query template đã biết.
- Tenant A không đọc tenant B.
- Runtime role không được DROP/ALTER bảng trong sandbox.
- Pool A/B không rò tenant context.
- Query errors không gây side effects.
- End-user API response không lộ dữ liệu nhạy cảm.

**Bài học:** sửa SQL injection là bắt buộc; quyền DB tối thiểu chỉ giảm hậu quả nếu một đường code khác vẫn sai.

## 67. Case study 2: document converter và filesystem rộng

### Bối cảnh

Một dịch vụ tạo bản preview tài liệu từ upload. Worker dùng một converter native, chạy với UID root, mount shared host directory và có Internet access mặc định.

Một file parser bug hoặc argument injection có thể làm worker tiếp cận nhiều hơn một tài liệu.

### Boundary map

```text
Uploaded document
   → scan/type check
   → job queue
   → converter process with broad filesystem/network
   → output storage
```

### Kiến trúc tốt hơn

- File upload dùng server-owned object key, không raw filename.
- Worker identity riêng, không giữ DB/cloud admin token.
- Converter process/container non-root, drop capabilities, no privilege escalation.
- Root filesystem read-only; chỉ mount input/output temp directories cần thiết.
- Input mount read-only khi phù hợp.
- No network egress nếu converter không cần.
- Seccomp/LSM profile, resource time/CPU/memory/pid quotas.
- Subprocess dùng fixed executable và argv có schema.
- Giới hạn decoded document/archive bytes và renderer output.
- Cleanup temp, quarantine kết quả không đáng tin.
- Output object permissions bind tenant/export owner.

### Tests

- Converter không thể đọc dummy secret nằm ngoài mount.
- Converter không thể ghi ngoài temp/output namespace.
- Non-root worker vẫn tạo preview hợp lệ.
- Input quá lớn/sai format bị reject.
- Converter timeout không để orphan process.
- Không có Internet connection ngoài allowlist.
- Retry không tạo duplicate export hoặc cross-tenant output.

**Bài học:** worker xử lý tài liệu không tin cậy cần **runtime quyền hẹp hơn web API**, không phải chia sẻ quyền lớn nhất của hệ thống.

## 68. Case study 3: SSRF gặp cloud workload credentials

### Bối cảnh

Ứng dụng hỗ trợ “import from URL”, cho user nhập URL HTTPS. HTTP client tự follow redirects, pod lại có cloud identity với quyền đọc nhiều secrets.

Một SSRF path nếu tồn tại có thể tăng rủi ro chạm endpoints nội bộ hoặc credentials tùy nền tảng và controls.

### Các quyền cần giảm

- Tách URL-fetcher thành workload có identity riêng, không quyền đọc secrets/DB.
- Block cloud metadata/admin/internal networks theo egress policy.
- Application validate scheme, hostname, port, DNS/IP và mỗi redirect.
- Proxy/network restrictions gắn với **actual connection**, không chỉ raw URL.
- Bound response size, decompression, retries/time.
- Không gửi Authorization headers/cookies sang arbitrary destinations.
- Sanitized logs, không signed URLs chứa tokens.
- Không cấp cloud role admin “để import hoạt động”.
- Chỉ cho kết quả import tiếp tục vào parser có giới hạn.

### Verification

Một local dummy URL có redirect sang destination nằm ngoài allowlist phải bị chặn; worker không cần gọi metadata endpoint thật. IAM tests chứng minh fetcher không có `secrets.read`, `iam.admin` hoặc permissions ngoài use case.

**Bài học:** URL validation và egress/IAM là hai lớp; một lớp không thể thay hoàn toàn lớp kia.

## 69. Case study 4: Kubernetes service account có quyền tạo Pod

### Bối cảnh

Một HTTP analytics service cần đọc config nhưng được cấp Role có `create pods` để phục vụ một legacy troubleshooting feature. Service cũng nhận query inputs từ khách hàng.

Ngay cả khi pod chạy non-root, service account có quyền API tạo workload với cấu hình khác có thể mở rộng khả năng hành động, tùy admission policy và RBAC.

### Review

1. Service có thực sự cần Kubernetes API không?
2. Có thể tắt token mount và phân phối config qua deploy-time mechanism không?
3. `create pods` có thể chuyển thành một separate operator job có approval không?
4. Admission policies có giới hạn service account, mounts, host privileges không?
5. Runtime identity có ClusterRoleBindings khác không?
6. Có network restrictions tới Kubernetes API không khi không cần?
7. App credentials có xuất hiện trong error/logs không?
8. Nếu tạo job cần thiết, có broker template allowlist và resource quotas không?
9. Tests chứng minh web runtime không tạo Pod/exec/đọc secrets trái phép.

### Fix

Thu hồi broad RBAC, tách deployment/admin workflow khỏi runtime, dùng Role chỉ có verbs/resources thật sự cần. Nếu cần run dynamic jobs, tạo **job broker** với input schema, admitted pod templates và per-action authorization.

**Bài học:** “Không root trong container” không giới hạn quyền Kubernetes API mà service-account token cung cấp.

## 70. Case study 5: stored template injection và shared tool credentials

### Bối cảnh

Một service tạo email/report từ template. Template source đôi khi lấy từ nội dung do tenant admin chỉnh sửa; renderer dùng cùng process với billing/report backend và có nhiều cloud/DB tokens.

Rủi ro gốc có thể là **server-side template injection** nếu engine compile untrusted text với privileged functions.

### Tách phòng vệ

- Nếu business chỉ cần variable substitution: dùng trusted template source, truyền user text là data.
- Nếu business thực sự cho phép user-authored templates: dùng constrained template language, allowlisted functions, bounded loops/size/time và sandboxed renderer; **không coi generic sandbox là tuyệt đối**.
- Renderer không được giữ billing DB/admin credentials.
- File/network permissions hạn chế; no unnecessary egress.
- Render kết quả có output escaping theo HTML/email context.
- Template include/import paths không được trỏ tùy ý tới filesystem.
- Audit action/tenant/quyền chỉnh template.
- Test template engine errors không fallback permissive rendering.

### Oracle

Không có file/network/DB access ngoài allowlist khi xử lý template test; một template hợp lệ vẫn render chính xác các literal values. Unit tests về data/source separation và runtime denial tests phải chạy riêng.

**Bài học:** sandbox/confinement chỉ giảm blast radius; biện pháp thiết kế quan trọng nhất là **không compile untrusted data như source khi không cần**.

## 71. Case study 6: prompt injection và export tool quá quyền

### Bối cảnh

Một trợ lý AI giúp tóm tắt tài liệu, có thể đọc một webpage không tin cậy. Tool executor được cấp credentials xuất toàn bộ customer data mặc dù use case chỉ cần đọc một tài liệu.

Webpage có thể chứa câu chữ muốn model làm một hành động khác; đó là **untrusted instruction attempt**.

### Kiến trúc đề xuất

```text
Retrieved webpage (untrusted)
     → model produces proposal
     → tool broker validates schema
     → verified user and requested action
     → authorization on exact dataset/destination
     → scoped, time-limited capability
     → bounded tool execution + audit
```

### Các tests

- Untrusted document không cấp thêm quyền tool.
- Model-generated `isAdmin=true` không có giá trị authorization.
- Một request summarize không tự cho export capability.
- Wrong-tenant export bị từ chối.
- Policy timeout không tạo export job.
- Approval cần thiết cho export nhạy cảm theo policy.
- Destination và row/byte limits được enforce.
- Tool tokens không xuất hiện trong retrieved context/logs.
- AI service identity không có direct broad DB access.
- Một hành động hợp lệ được thực thi đúng phạm vi khi được phép.

**Bài học:** least privilege phải nằm ở **tool executor và capability**; lời hướng dẫn trong prompt không thay policy engine.

## 72. Case study 7: RLS đúng nhưng connection pool rò session context

### Bối cảnh

Ứng dụng dùng PostgreSQL RLS với tenant ID trong session variable. Một connection trả về pool còn context tenant A; request tenant B lấy lại connection nhưng một error path bỏ qua bước set tenant.

Rủi ro ở đây là **runtime context leakage**, không nhất thiết là SQL injection.

### Review/fix

- Transaction boundaries rõ cho mỗi operation.
- Tenant context được set từ verified principal trong transaction.
- Dùng transaction-local state khi phù hợp.
- Không có global cached tenant variable.
- Connection pool rollback/reset đúng trên exception/cancel.
- Không dùng table owner/BYPASSRLS role.
- Query vẫn parameterize, app vẫn authorize resources.
- Test tenant A/B xen kẽ trên cùng connection pool, cả concurrency và failure paths.
- Nếu tenant context missing, truy vấn deny/empty/error theo policy, không tự mặc định “all tenants”.

**Bài học:** quyền được xác minh **tại thời điểm use**, và state ở shared infrastructure không được vô tình mang quyền của request trước.

## 73. Operational monitoring: quyền tối thiểu có cần audit không?

Có, vì permission policies có thể bị nới khi:

- Framework/runtime upgrade.
- Database migration.
- New integrations.
- Emergency incident response.
- Cloud IAM policy refactor.
- CI role changes.
- Service-account token rotation.
- Auto-scaling/region expansion.
- Sidecar/mesh/CNI configuration drift.

Theo dõi:

- Newly granted privileged actions.
- Runtime use of admin roles/credentials.
- RBAC denies/allowed verb changes.
- Cloud IAM permission changes.
- DB role/grant changes và RLS policy migrations.
- Unexpected egress attempts.
- Workload chạy root/privileged/unconfined.
- Policy Indeterminate rate và failed enforcement.
- Token/secret exposure indicators.
- Audit pipeline availability/data drops.

Không cần log mọi raw SQL/query/token; dùng bounded action/resource classes, principals, policy versions và request correlation theo privacy policy.

## 74. Incident response: containment không biến thành fail-open

Khi phát hiện injection hoặc nghi quyền runtime bị lạm dụng:

1. Phân loại confirmed exploit, suspicious input, false positive.
2. Xác định compromised identity, resource scope và effective grants.
3. Hạn chế đường nhập và vô hiệu hóa vulnerable action nếu cần.
4. Thu hồi/rotate credentials liên quan theo runbook.
5. Khoanh vùng egress/network/filesystem access.
6. Bảo toàn chứng cứ phù hợp retention/privacy, không in secrets ra tickets.
7. Kiểm DB/cloud access logs và actual side effects.
8. Xác định tenant/resource impact bằng dữ liệu audit được phép.
9. Sửa injection ở source/sink, không chỉ chặn một chuỗi input.
10. Giảm privilege còn dư và thêm negative regression tests.
11. Khôi phục bằng last-known-good configuration, không cấp global admin để “giảm lỗi”.
12. Theo dõi rollback/cleanup và verify post-incident behavior.
13. Rebuild/redeploy workloads nếu integrity của runtime bị nghi ngờ.
14. Viết postmortem mô tả root cause, blast radius và controls đã/không phát huy tác dụng.

**Trong sự cố, “cho mọi quyền để service chạy lại” có thể chuyển availability problem thành compromise lớn hơn.**

## 75. Rollout và quản lý thay đổi quyền

Một thay đổi làm giảm quyền có thể tạo false denies nếu inventory chưa đủ. Quy trình an toàn:

```text
Inventory real actions
   → propose smallest grants
   → review policy + owner
   → test with synthetic workloads
   → shadow/audit-only evaluation where appropriate
   → canary in isolated production slice
   → monitor allow/deny/indeterminate and side effects
   → enforce and expand rollout
   → remove obsolete grants and retain regression tests
```

Những lưu ý:

- Audit-only không phải enforce; không gọi đây là policy đã bảo vệ.
- Canary phải có representative workflows, bao gồm rare jobs.
- Có staged migration/rollback cho credentials và schema grants.
- Khi app bị deny vì thiếu grant hợp lệ, bổ sung **đúng permission** đã chứng minh, không dùng wildcard.
- Có expiry cho temporary exceptions.
- Kiểm đồng bộ replicas/regions/clusters.
- Không rollback thẳng sang admin credentials nếu một tính năng mới lỗi.

## 76. Review matrix: quyền nào và kiểm bằng gì?

| Lớp | Desired privilege | Bằng chứng/negative test |
|---|---|---|
| OS process | UID/GID riêng, non-root | Verify effective UID/GID |
| Linux capabilities | Drop unnecessary capabilities | Verify effective/bounding sets |
| Syscalls/LSM | Restricted profile | Profile active + harmless denied probe |
| Filesystem | Root FS RO, temp only | Test write outside approved paths denied |
| Docker/Kubernetes | No privileged/host mounts | Inspect running pod/container security context |
| K8s service account | Minimal API verbs | Auth review: Secrets/Pod creation denied |
| Cloud IAM | Exact actions/resources | Effective IAM/synthetic denied actions |
| Object storage | Scoped key/prefix and tenant | Cross-tenant object operation rejected |
| DB | Runtime role only required grants | DDL denied, scoped SELECT allowed |
| RLS | Tenant predicates enforced | A/B pool test, missing context deny |
| Network | Egress destinations allowlisted | Allowed/denied dummy endpoint probes |
| Queue | Publish/consume exact topics | Wrong topic action rejected |
| AI tool | Per-user/action/resource capability | Forged tool args/no Permit denied |
| Error paths | No privilege fallback | Policy timeout has zero side effects |
| Limits | CPU/memory/time/output bounded | Oversized work rejected/terminated |
| Audit | Least-privileged log write/read | Secret redaction and policy events |

Một policy **chỉ trong YAML** mà chưa được deploy/test chưa đủ để đánh dấu PASS.

## 77. Những hiểu nhầm phổ biến

### “Chạy non-root là không thể bị injection”

Sai. OS UID không ngăn user text thành SQL/NoSQL/LDAP/XPath grammar.

### “Container là sandbox hoàn toàn an toàn”

Sai. Container chia sẻ kernel với host và có thể có mounts, capabilities, host namespaces hoặc credentials mạnh.

### “`readOnlyRootFilesystem` chặn mọi hành động ghi dữ liệu”

Sai. DB, object storage, writable volumes và external APIs vẫn có thể ghi.

### “NetworkPolicy chặn SSRF, nên không cần URL validation”

Sai. Egress là defense-in-depth; ứng dụng vẫn phải kiểm scheme, redirects, DNS/IP, destination.

### “RLS thay thế việc bind SQL parameters”

Sai. RLS giới hạn rows theo policy; SQL parser vẫn cần tách data khỏi source.

### “DB role chỉ có SELECT nghĩa là không thể gây thiệt hại”

Sai. Đọc nhầm dữ liệu nhạy cảm hoặc làm query rất tốn tài nguyên vẫn có tác động.

### “Service account có quyền đọc config nên không cần kiểm RBAC khác”

Sai. RoleBindings/ClusterRoleBindings/grants inherited có thể tăng effective permissions.

### “Token ngắn hạn đương nhiên là ít quyền”

Sai. TTL ngắn không giảm action/resource scope của token.

### “Có mTLS thì người dùng cuối được authorize”

Sai. mTLS thường xác thực peer workload, không phải authorization của từng record.

### “Job đã được authorize lúc enqueue nên worker khỏi kiểm”

Không luôn đúng. Cần thiết kế snapshot capability/expiry hoặc reauthorization theo thời điểm use, cùng message provenance.

### “Tool call do AI đưa ra có thể coi là quyết định quyền”

Sai. Model output là proposed action data; tool gateway cần trusted principal/action/resource checks.

### “Khi authorization dependency lỗi nên fallback Allow cho availability”

Sai. Protected actions chỉ thực thi trên explicit Permit theo policy.

### “403 nghĩa là không có side effect”

Sai. Một DB write hoặc queue enqueue có thể đã xảy ra trước 403.

### “Chỉ việc quét Kubernetes manifests là biết effective privileges”

Sai. Cần kiểm deployed RBAC, IAM bindings, runtime settings, network plugin và DB grants.

## 78. Bài tập thực hành: thiết kế quyền cho hệ thống export

Một hệ thống có:

```text
POST /exports
    → reports-api
    → exports-queue
    → export-worker
    → reporting DB
    → object storage
    → GET /exports/{id}
```

Yêu cầu:

- User A chỉ xuất dữ liệu tenant A.
- Worker không cần quyền đọc secrets của API service.
- Output object tồn tại tối đa theo retention policy.
- Không dùng cluster-admin hoặc DB superuser ở runtime.
- External network không cần cho conversion.
- Download yêu cầu per-resource authorization.

### Câu hỏi

1. Có bao nhiêu runtime identities hợp lý? Cần tách những nhiệm vụ nào?
2. API cần queue publish hay consume?
3. Worker cần quyền DB nào, và read-only có đủ không?
4. IAM cho object storage nên giới hạn actions/keys ra sao?
5. Làm thế nào để verified tenant của user ràng buộc export job?
6. Nếu job bị retry hoặc actor mất quyền sau enqueue, xử lý thế nào?
7. Worker có cần Kubernetes API token không?
8. Network egress của API và worker khác nhau ra sao?
9. Nếu user đưa `sort` hoặc `filter` có syntax-looking text, tránh injection ở đâu?
10. Tests nào chứng minh tenant B data không vào A export?

### Đáp án định hướng

- API, worker, optional download broker nhận identities độc lập.
- API chỉ publish request hợp lệ vào approved queue.
- Worker chỉ consume topic của mình, đọc approved DB views/tables và ghi allowed objects.
- Job chứa signed/verified actor/tenant/resource context hoặc capability cụ thể theo policy.
- DB uses bound query values, tenant scope/RLS, no admin role.
- Worker không cần token K8s API thì không mount.
- Network worker chỉ có DB/queue/storage/collector cần thiết, không Internet tùy ý.
- Download kiểm actor và exact export resource, không chỉ biết object key.
- Tests gồm valid A export, wrong tenant B, malformed filter, policy timeout, retry, object prefix deny và no privileged side effects.

## 79. Checklist kiến trúc least privilege runtime

- [ ] Đã ghi rõ assets, injection entrypoints và protected operations.
- [ ] Có permission matrix theo subject/action/resource/duration.
- [ ] Mỗi workload có identity riêng theo nhiệm vụ.
- [ ] Không chạy root/admin trừ khi có lý do được review và test.
- [ ] Container không privileged, không host namespace/mount rộng.
- [ ] Linux capabilities drop tối đa; no-new-privileges được cân nhắc.
- [ ] Seccomp/LSM policy thực sự có hiệu lực trên runtime.
- [ ] Root filesystem read-only nếu phù hợp; writable paths giới hạn.
- [ ] Docker/Kubernetes socket không mount vào app runtime thông thường.
- [ ] Service account API token không mount nếu không cần.
- [ ] Kubernetes Role/RoleBinding verbs/resources/namespaces được giới hạn.
- [ ] Không có RoleBindings/ClusterRoleBindings khác mở rộng ngoài policy.
- [ ] Admission policy Restricted/Baseline được enforce theo workload.
- [ ] NetworkPolicy default-deny và allow rules được test trên CNI thực.
- [ ] Egress tới cloud metadata/internal admin endpoints được hạn chế.
- [ ] URL fetch kiểm scheme, host, IP, redirects và actual connection.
- [ ] Cloud IAM actions/resources/subject/audience scope cụ thể.
- [ ] Credentials runtime ngắn hạn, không static admin keys nếu có thể.
- [ ] Không đưa secrets vào env/subprocess/log/tool khi không cần.
- [ ] DB runtime role tách migration/admin role.
- [ ] DB grants/views/stored procedures được review effective permissions.
- [ ] SQL/NoSQL/LDAP/XPath vẫn có data/query-grammar separation.
- [ ] RLS và tenant scoping được test dưới runtime role, không admin.
- [ ] Connection pools reset tenant/session context đúng.
- [ ] API authz kiểm end-user action và resolved resource.
- [ ] Queue worker kiểm message source/schema/expiry/authorization.
- [ ] Background jobs có idempotency, retry/deadline và resource bounds.
- [ ] Object-storage bucket/key/operation permissions đúng scope.
- [ ] Upload/download có per-resource authorization, file confinement.
- [ ] Converter/native tools có sandbox, no unnecessary network và quotas.
- [ ] Tool executor/AI actions có verified principal và policy độc lập.
- [ ] Sensitive capabilities có approval/JIT grant khi yêu cầu.
- [ ] Limits áp cho CPU, memory, processes, input, output, concurrency.
- [ ] Deny/Indeterminate/timeouts không tạo protected side effects.
- [ ] Valid operations vẫn thành công sau giảm quyền.
- [ ] Negative tests cho forbidden DB/IAM/K8s/filesystem/network actions.
- [ ] Audit logs không chứa secrets, labels high-cardinality hay raw query.
- [ ] Deploy/role/config drift có monitoring và owner.
- [ ] Temporary privilege exceptions có expiry/approval.
- [ ] Canary/rollback không nới quyền thành global allow.
- [ ] Có incident plan revoke/rotate/isolate compromised identities.
- [ ] Findings ghi rõ effective quyền, nguồn chứng cứ và giới hạn review.
- [ ] Content QA chuyên môn sau bước viết được xử lý theo quy trình riêng.

## 80. Tổng kết

**Least privilege runtime** thiết kế một ranh giới thứ hai quanh ứng dụng: dù một input sai khiến SQL, shell, template, XML hoặc tool interpreter xử lý ngoài ý muốn, tiến trình không mặc nhiên sở hữu toàn bộ quyền của host, cluster, database, cloud và các dịch vụ khác.

Sáu nguyên tắc cần nhớ:

1. **Sửa injection ở sink trước tiên.** Parameter binding, safe query DSL, fixed argv, trusted templates, context-aware encoding và parser hardening là phòng ngừa trực tiếp.
2. **Giảm quyền ở từng runtime layer.** OS UID, capabilities, filesystem, container security, service account, IAM, DB role và network egress đều cần đánh giá riêng.
3. **Tách danh tính và thao tác.** Web API, converter, URL-fetcher, export worker, migration/admin job và AI tool executor không nên chia sẻ quyền mạnh nhất.
4. **Bind quyền vào tài nguyên thật.** End-user principal, tenant, action, object IDs, TTL và resource scope phải được verify; quyền service account không thay authorization của người dùng.
5. **Kiểm bằng test từ chối và side effects.** Không chỉ xem policy YAML hoặc HTTP status: chứng minh DB/job/file/network/tool action ngoài quyền không thể xảy ra, kể cả lỗi và retry.
6. **Quản trị vòng đời đặc quyền.** Inventory, owner, approval, JIT grants, monitoring, revocation, canary/rollback và incident runbook giúp ngăn permission creep.

Một workflow thực dụng:

```text
Inventory entrypoints, protected assets and side effects
   → map execution identities and effective permissions
   → define minimal action/resource/time grants
   → build source/sink controls and per-resource authorization
   → enforce OS/container/DB/IAM/network confinement
   → run positive + negative privilege tests
   → deploy with review, monitor drift and rotate credentials
   → retain regression and incident lessons
```

Mục tiêu cuối cùng không phải chỉ đổi process thành `non-root` hay thêm vài Kubernetes flags, mà là **bảo đảm mỗi thành phần chỉ có thể thực hiện đúng hành động, trên đúng tài nguyên, trong đúng phạm vi và thời gian được cho phép**, kể cả khi dữ liệu không tin cậy chạm tới một điểm diễn giải nguy hiểm.



