# Giám sát thay đổi bất thường, kết nối ngoài và tiến trình còn sót

## Vì sao cần quan sát runner trong suốt vòng đời job

Runner CI/CD là nơi mã nguồn, dependency, script build và công cụ kiểm thử được thực thi. Trong lúc chạy, runner có thể đọc token, tải package, tạo process con, mở kết nối mạng, ghi file, khởi chạy container và tạo artifact. Một job hoàn tất không có nghĩa mọi hoạt động liên quan đã dừng. Process nền có thể tiếp tục chạy, credential có thể còn trong bộ nhớ hoặc filesystem, cấu hình host có thể đã bị thay đổi và kết nối ngoài có thể đã đưa dữ liệu ra khỏi môi trường.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, giám sát runner cần phát hiện ba nhóm hành vi có liên quan trực tiếp đến ranh giới tin cậy:

- **Thay đổi bất thường:** file hệ thống, agent, toolchain, cấu hình bảo mật, service, scheduled task, user, quyền, runner label hoặc network policy thay đổi ngoài quy trình.
- **Kết nối ngoài:** runner liên lạc với domain, IP, port, protocol hoặc dịch vụ không nằm trong nhu cầu của job; có dấu hiệu DNS tunneling, tải payload, upload dữ liệu hoặc truy cập metadata/private network.
- **Tiến trình còn sót:** process, child process, container, daemon, listener hoặc scheduled task tiếp tục tồn tại sau khi job kết thúc và có thể tác động đến job kế tiếp.

Mục tiêu không phải ghi lại mọi lệnh để tạo thật nhiều log. Mục tiêu là biết runner nào đã chạy mã nào, dưới danh tính nào, đã thay đổi gì, kết nối đến đâu, tiến trình nào còn tồn tại và trạng thái có an toàn để nhận job tiếp theo hay không. Khi không thể chứng minh runner sạch, cần cách ly hoặc tái tạo từ image tin cậy trước khi tiếp tục sử dụng.

Sau bài học này, người đọc có thể:

- Xây dựng baseline cho runner image, agent, host, filesystem, process và network.
- Thu thập telemetry có thể liên kết với repository, workflow, job và runner identity.
- Phát hiện thay đổi file, service, user, quyền, startup item và cấu hình ngoài policy.
- Phân tích kết nối DNS, proxy, firewall và network flow để tìm egress bất thường.
- Phát hiện process, container, listener và tác vụ còn tồn tại sau job.
- Thiết kế cảnh báo có ngữ cảnh, xử lý false positive và điều tra theo run ID.
- Tự động quarantine runner, thu hồi credential và rebuild khi phát hiện dấu hiệu xâm nhập.
- Kiểm thử detection rule và lưu bằng chứng phục vụ audit.

## 1. Phạm vi giám sát và ranh giới tin cậy

Runner có nhiều lớp cần quan sát. Chỉ giám sát process bên trong container có thể bỏ sót thay đổi trên host; chỉ giám sát host có thể không biết process thuộc job nào; chỉ đọc log CI có thể bỏ sót kết nối mạng hoặc persistence.

| Lớp | Đối tượng cần quan sát | Ví dụ dấu hiệu |
|---|---|---|
| CI control plane | Runner registration, labels, group, job assignment, permissions | Runner mới xuất hiện, job được gán sai pool |
| Runner agent | Agent binary, service config, heartbeat, version | Binary bị thay, agent reconnect bất thường |
| Hệ điều hành | User, group, service, scheduled task, kernel, firewall | User mới, service lạ, quyền sudo thay đổi |
| Filesystem | Workspace, home, temp, toolchain, config, credential store | File ngoài allowlist, startup script mới |
| Process | Parent-child tree, command line, owner, lifetime | Shell/daemon tồn tại sau job |
| Container/runtime | Container, image, volume, socket, pod, namespace | Container không thuộc job còn chạy |
| Network | DNS, proxy, firewall, flow, TLS metadata | Domain mới, upload lớn, metadata endpoint |
| Credential | Token issuance/use, cloud session, registry access | Token được dùng sau khi job kết thúc |
| Artifact/cache | Writer, reader, digest, provenance | Untrusted job ghi cache dùng bởi release |
| Teardown | Deregistration, instance deletion, cleanup result | Runner đã kết thúc job nhưng vẫn online |

### Gắn telemetry với một job cụ thể

Mỗi event nên có đủ trường để liên kết với ngữ cảnh thực thi:

- Runner ID và instance/VM/pod ID.
- Runner pool, group, label và trust class.
- Repository/project ID.
- Workflow/pipeline ID, job ID và run ID.
- Commit SHA, branch/ref và event type.
- Actor hoặc workload principal.
- Thời điểm bắt đầu/kết thúc job.
- Image digest, agent version và OS baseline.
- Credential principal, audience, scope hoặc token ID nếu có.
- Process ID, parent process ID, user và executable digest.
- DNS query, destination, port, protocol và network policy decision.
- Teardown status và cleanup result.

Không ghi raw token, secret hoặc toàn bộ environment vào telemetry. Dùng token ID/fingerprint không nhạy cảm, principal, scope, thời hạn và kết quả authorization nếu nền tảng hỗ trợ. Log phải được gửi ra nơi job không có quyền sửa hoặc xóa.

### Quan sát control plane và data plane

Control plane cho biết ai yêu cầu job, runner nào được chọn và quyền nào được cấp. Data plane cho biết host/process/network thực sự đã làm gì. Cần đối chiếu hai phía.

Ví dụ: control plane ghi job đã hoàn tất; agent log ghi runner offline; nhưng cloud audit vẫn thấy instance role được dùng sau thời điểm kết thúc. Đây là tín hiệu credential hoặc process có thể còn tồn tại. Tương tự, job log có thể chỉ ghi bước build thành công, trong khi proxy log cho thấy runner gửi dữ liệu lớn đến domain chưa từng được sử dụng.

## 2. Baseline runner và xác định trạng thái bình thường

Detection cần baseline để phân biệt hoạt động bình thường với thay đổi đáng ngờ. Baseline phải gắn với loại runner, image version, trust class và workload. Một runner build Linux không nên có cùng baseline với runner deploy Windows hoặc Kubernetes worker.

Baseline tối thiểu gồm:

- OS distribution/version, kernel hoặc Windows build.
- Image ID/digest và thời điểm build image.
- Runner agent version, binary hash và service configuration.
- User/group, quyền quản trị, sudoers hoặc local security policy.
- Package/toolchain inventory và version.
- Service, daemon, scheduled task, startup item và listener hợp lệ.
- File/dir quan trọng, owner, permission, hash và signature.
- Firewall, route, DNS, proxy và egress policy.
- Container runtime, Kubernetes service account và namespace.
- Runner group, labels, repository access và autoscaler configuration.
- Cache location, artifact endpoint và credential source.

### Baseline không phải ảnh chụp bất biến

Một số file thay đổi hợp lệ theo mỗi job: workspace, temp, package cache, build output và log. Không nên cảnh báo mọi lần ghi file. Chia đường dẫn thành nhóm:

| Nhóm | Ví dụ | Cách xử lý |
|---|---|---|
| Immutable system | Agent binary, OS binary, security policy | Chỉ cho thay đổi qua image rollout đã duyệt |
| Managed configuration | Proxy, firewall, service config, runner labels | So sánh với version/config được phê duyệt |
| Per-job ephemeral | Workspace, temp, process, container | Gắn với job ID và xác minh đã dọn |
| Shared cache | Package/compiler cache | Theo dõi writer/reader và trust domain |
| Output | Artifact, report, SBOM | Kiểm tra digest, provenance và vị trí lưu |
| Sensitive state | Credential, key, cloud profile | Không cho job tùy ý ghi; phát hiện truy cập bất thường |

Baseline cần được version hóa cùng image/config. Khi thay đổi hợp lệ được phê duyệt, tạo baseline mới và ghi owner, ticket/change ID, thời điểm hiệu lực và phạm vi runner áp dụng. Không tự động chấp nhận thay đổi chỉ vì nó xuất hiện nhiều lần; persistence độc hại cũng có thể lặp lại.

## 3. Giám sát tính toàn vẹn filesystem

File Integrity Monitoring (FIM) theo dõi tạo, sửa, xóa, đổi owner, permission hoặc hash của file. Trên runner, cần tập trung vào file có thể duy trì persistence hoặc thay đổi hành vi job tiếp theo.

### Vị trí cần theo dõi

- Runner agent binary, config, hook và service unit.
- Shell profile, startup script, PATH và toolchain directory.
- System service, scheduled task, cron và autorun location.
- Trusted CA store, proxy config, DNS resolver và host file.
- SSH configuration, credential helper, cloud CLI profile và certificate store.
- Docker/container runtime config, socket permission và daemon settings.
- Sudoers, local group membership, Windows service account và local policy.
- Script bootstrap, image metadata và package manager configuration.

Không nhất thiết giám sát mọi file trong workspace với cùng mức độ. Workspace có thể chứa nhiều file thay đổi hợp lệ; thay vào đó, ghi nhận file manifest, executable mới, file có quyền thực thi, script startup và thay đổi đường dẫn nhạy cảm.

### Các thuộc tính cần ghi

- Đường dẫn canonical và loại file.
- Hash/digest, size và timestamp.
- Owner, group, permission/ACL.
- File type, symlink target và extended attributes nếu phù hợp.
- Chữ ký publisher hoặc code signing status khi có.
- Process/user tạo hoặc sửa file.
- Job/run ID và runner instance.
- Policy/baseline version tại thời điểm thay đổi.

### Phân loại thay đổi

| Thay đổi | Mức quan tâm | Hành động |
|---|---|---|
| File output trong workspace của job | Theo policy | Gắn job và dọn sau job |
| Package cache thay đổi từ registry đã duyệt | Theo dõi nguồn và digest | Ghi cache writer, kiểm tra integrity |
| Agent binary thay đổi ngoài image rollout | Cao | Cách ly runner và xác minh nguồn |
| Service/startup item mới do job tạo | Cao | Dừng process, quarantine và điều tra |
| SSH/cloud credential file mới | Rất cao | Thu hồi credential, kiểm tra nguồn tạo |
| Firewall/DNS/proxy config đổi ngoài change | Cao | Chặn nhận job, khôi phục baseline |
| File thực thi trong thư mục hệ thống không rõ nguồn | Cao | Bảo toàn bằng chứng và điều tra |

FIM cần được cấu hình để phát hiện cả file mới lẫn file bị thay thế. Chỉ so sánh timestamp là chưa đủ; attacker có thể giữ timestamp hoặc đổi metadata. Hash, signature, owner và process attribution giúp đánh giá chính xác hơn.

## 4. Phát hiện thay đổi cấu hình và persistence

Mã chạy trong job có thể cố gắng tồn tại sau khi job kết thúc. Persistence có thể được tạo bằng service, scheduled task, cron, shell startup, systemd unit, Windows service, launch agent, container restart policy hoặc thay đổi runner agent.

### Linux

Theo dõi các khu vực và đối tượng như:

- systemd service/unit và timer.
- cron, anacron và user crontab.
- shell profile, shell rc và environment initialization.
- SSH authorized keys và sshd config.
- sudoers, group membership và capability.
- udev rules, module/kernel settings nếu runner có quyền.
- executable trong thư mục system và PATH dùng chung.
- iptables/nftables, route, resolver và proxy config.
- Docker/containerd daemon config, socket và runtime service.

Không cảnh báo mọi thay đổi trong thư mục tạm hoặc workspace. Ưu tiên đối tượng có thể tự khởi chạy, nâng quyền, mở cổng hoặc thay đổi đường đi mạng.

### Windows

Theo dõi:

- Windows services và service binary path.
- Scheduled Tasks và task triggers.
- Registry Run/RunOnce và startup folder.
- Local Administrators group và user account mới.
- PowerShell profile, execution policy và script startup.
- Windows Defender exclusions và firewall rules.
- Certificate store, proxy settings và WinHTTP config.
- Agent service configuration, executable và update channel.
- RDP/WinRM settings và remote management policy.

PowerShell logging và process telemetry cần được bảo vệ khỏi job. Nếu job được phép cài tool, dùng vùng cài đặt riêng và không cho phép sửa service hệ thống hoặc security exclusions.

### Container và Kubernetes

Theo dõi:

- Privileged container, hostPath, hostNetwork và hostPID.
- Container chạy ngoài job scope hoặc không có owner label.
- Image được kéo từ registry ngoài allowlist.
- Service account token mount và quyền RBAC.
- Pod/DaemonSet/Deployment mới trong namespace runner.
- PVC, host mount, secret volume và ephemeral storage.
- Container restart policy và process còn tồn tại sau job.
- Node-level daemon, runtime socket và admission policy.

Pod kết thúc không đảm bảo mọi tài nguyên đã bị xóa. Kiểm tra pod, PVC, volume, service account, secret reference và node process theo lifecycle của executor.

## 5. Giám sát process và cây tiến trình

Process telemetry cho biết tiến trình nào chạy, ai tạo nó và nó tồn tại bao lâu. Cần thu thập tối thiểu:

- PID và parent PID.
- User/SID, group và integrity level.
- Executable path, hash/signature và file owner.
- Command line đã được lọc dữ liệu nhạy cảm.
- Start/end time, exit code và process lifetime.
- Working directory và environment metadata đã lọc.
- Network socket hoặc file handle liên quan khi nền tảng hỗ trợ.
- Job ID, runner ID và step name.

### Cây tiến trình kỳ vọng

Một job có thể tạo chuỗi process hợp lệ như agent → shell → package manager → compiler → test runner. Baseline theo loại job giúp nhận diện process bất thường như shell mới chạy từ thư mục temp, binary không nằm trong toolchain, hoặc process con không thuộc cây job.

Không chỉ dùng tên process. Một binary có tên hợp lệ có thể được thay thế hoặc chạy từ đường dẫn khác. Kết hợp executable path, hash, signer, parent process, user và network behavior.

### Process còn tồn tại sau job

Khi job kết thúc, hệ thống nên:

1. Ghi nhận thời điểm job kết thúc và process tree cuối.
2. Dừng toàn bộ process thuộc job scope, kể cả child process và daemon.
3. Kiểm tra process không còn owner job hoặc cgroup/job object tương ứng.
4. Kiểm tra listener, socket và container còn tồn tại.
5. Thu hồi credential/session được cấp cho job.
6. Chạy integrity check đối với runner persistent.
7. Cách ly runner nếu process không thể dừng hoặc nguồn gốc không rõ.
8. Với ephemeral runner, xác minh instance/pod đã bị hủy và deregister.

Không gửi tín hiệu dừng mù quáng đến process hệ thống. Process cần được phân loại theo job scope và ownership. Nếu một process lạ có thể đang thu thập bằng chứng, áp dụng quy trình incident response để bảo toàn telemetry trước khi xóa.

## 6. Phát hiện process bất thường bằng hành vi

Một process đáng chú ý khi hành vi lệch khỏi mục đích của job hoặc xuất hiện trong ngữ cảnh không phù hợp.

Các tín hiệu:

- Shell hoặc interpreter chạy từ workspace/temp mà không thuộc bước dự kiến.
- Process tạo process con sâu hoặc số lượng bất thường.
- Compiler/build tool khởi chạy network utility hoặc credential CLI.
- Process chạy dưới user/root/admin không đúng baseline.
- Binary mới chạy ngay sau khi được tải từ domain lạ.
- Process tồn tại sau job hoặc tự tạo startup item.
- Process mở listener trên interface không cần.
- Process đọc credential store, SSH key, cloud profile hoặc agent socket.
- Process gọi metadata endpoint hoặc API quản trị.
- Process bị đổi executable path, parent hoặc signer bất thường.
- Process chạy ngoài thời gian job và không có maintenance window.

Một số hoạt động hợp lệ có thể trông bất thường, ví dụ browser test mở nhiều socket hoặc integration test khởi chạy database container. Cần dùng job type, step, image và allowlist để giảm false positive. Nếu process không có parent job hoặc vượt thời gian cleanup, tăng mức ưu tiên.

### Phân tích theo chuỗi hành vi

Một event riêng lẻ có thể ít ý nghĩa. Chuỗi sau đáng quan tâm hơn:

1. Job fork PR chạy package install.
2. Package manager tạo script interpreter.
3. Interpreter đọc credential directory.
4. Process mở kết nối DNS/HTTPS đến domain mới.
5. Job hoàn tất nhưng child process còn chạy.
6. Token hoặc cloud session tiếp tục được dùng.

Correlation giữa process, file, network và identity giúp phát hiện chuỗi này tốt hơn một rule chỉ tìm lệnh cụ thể.

## 7. Giám sát DNS và kết nối mạng ra ngoài

Network telemetry cần trả lời runner kết nối tới đâu, khi nào, bằng process nào và vì sao. Nguồn dữ liệu có thể gồm DNS resolver, egress firewall, NAT flow logs, proxy, endpoint detection agent, cloud flow logs và CI job context.

### Trường dữ liệu hữu ích

- Runner/instance ID và trust pool.
- Job/run ID và step nếu có thể ánh xạ.
- Process ID, executable và user.
- DNS query, response, CNAME chain và resolver.
- Destination IP, port, protocol và ASN/geo metadata nếu được phép.
- TLS SNI/certificate metadata khi khả dụng.
- Proxy request host, method, status và bytes sent/received.
- Firewall allow/deny decision.
- Connection duration, byte count và timing.
- Policy version và destination category.

TLS mã hóa nội dung truyền, vì vậy không nên giả định có thể đọc payload. Có thể dùng DNS, SNI, certificate, proxy metadata, process attribution và flow volume để phát hiện hành vi đáng ngờ mà không cần giải mã toàn bộ lưu lượng.

### Dấu hiệu egress bất thường

- Domain chưa từng được sử dụng bởi runner pool hoặc job type.
- Domain mới đăng ký, domain có entropy cao hoặc subdomain thay đổi liên tục.
- DNS query dày đặc hoặc kích thước/chuỗi truy vấn bất thường.
- Kết nối trực tiếp đến IP thay vì host được phê duyệt.
- Redirect từ registry/proxy đến host ngoài allowlist.
- Upload bytes tăng đột biến so với download.
- Kết nối đến storage/file-sharing hoặc paste service không phục vụ build.
- Kết nối đến cloud metadata endpoint hoặc private management API.
- Kết nối kéo dài sau khi job đã kết thúc.
- Process như shell, interpreter hoặc package script mở kết nối ngoài nhu cầu.
- Egress qua proxy bị bypass hoặc dùng DNS resolver không được quản lý.

Một domain mới không mặc định là độc hại. Dependency mới có thể cần endpoint mới; hãy so sánh với PR diff, registry config, toolchain và change approval. Nếu không có thay đổi hợp lệ giải thích kết nối, runner cần được đánh giá hoặc quarantine.

## 8. Phát hiện DNS tunneling, beaconing và exfiltration

### DNS tunneling

DNS tunneling có thể mã hóa dữ liệu vào subdomain hoặc query để đưa dữ liệu ra ngoài. Dấu hiệu thường gồm:

- Subdomain dài hoặc entropy cao.
- Nhiều query duy nhất đến cùng domain.
- Tần suất query ổn định hoặc theo chu kỳ.
- TXT query bất thường nếu không có nhu cầu hợp lệ.
- Query có độ dài gần giới hạn DNS.
- Domain không liên quan đến package, source control hoặc CI service.
- Query xuất hiện từ process không thường dùng DNS.

Cần phân biệt với service discovery, telemetry và hệ thống CDN. Detection nên tính theo runner pool/job type và domain reputation, không chỉ dựa trên một ngưỡng độ dài.

### Beaconing

Beaconing là kết nối lặp lại theo chu kỳ đến một endpoint. Phân tích:

- Khoảng cách giữa các lần kết nối.
- Thời gian hoạt động trước/sau job.
- Số byte mỗi lần.
- Process mở kết nối.
- Domain/certificate và lần xuất hiện đầu tiên.
- Tính liên tục qua nhiều job hoặc runner instance.

Một process còn sống sau job và tiếp tục beacon là dấu hiệu persistence đáng chú ý.

### Exfiltration

Tìm upload lớn, nhiều kết nối nhỏ, archive/compression trước upload, đọc credential rồi mở network connection, hoặc process gửi dữ liệu từ workspace/home. Không chỉ dựa trên tổng byte; một token hoặc key nhỏ cũng có thể có giá trị cao. Correlate file access, process ancestry, identity use và destination.

Không thu thập nội dung bí mật vào log để chứng minh exfiltration. Ghi metadata, hash/fingerprint an toàn và luồng sự kiện; giữ bằng chứng theo quy trình điều tra.

## 9. Kiểm soát truy cập cloud metadata và endpoint nội bộ

Runner trên cloud có thể có metadata service cấp credential theo instance role. Nếu job không tin cậy truy cập được endpoint này, nó có thể nhận credential của VM. Runner cũng có thể nằm trong subnet có route đến database, control plane hoặc service quản trị.

Kiểm soát:

- Chặn metadata endpoint khỏi job/container không cần.
- Nếu cần metadata cho agent bootstrap, tách network namespace hoặc proxy có policy để job không dùng được.
- Dùng role riêng, quyền tối thiểu và session ngắn hạn cho runner.
- Không gắn role deploy production vào pool chạy PR.
- Chặn private subnet, control plane và admin API khỏi untrusted runner.
- Dùng egress firewall/network policy theo trust class.
- Theo dõi DNS và flow đến RFC1918/private ranges, link-local và metadata endpoints.
- Cảnh báo khi runner có kết nối đến service chưa nằm trong dependency map.
- Xác minh redirect và DNS resolution để ngăn allowlist bị bypass.

Không chỉ dựa vào việc metadata endpoint có token yêu cầu header hoặc hop limit. Kiểm tra từ bên trong đúng container/executor và job context. Một runner có thể có đường truy cập khác qua host network, proxy hoặc agent service.

## 10. Giám sát thay đổi runner agent và registration

Runner agent là thành phần kết nối control plane và thực thi job. Nếu agent bị thay đổi, attacker có thể kiểm soát job dispatch, log hoặc dữ liệu trước khi CI ghi nhận.

Theo dõi:

- Agent binary hash, version, signer và update channel.
- Service path, arguments, user và startup behavior.
- Runner ID, labels, group và repository access.
- Registration/deregistration event.
- Agent token issuance, renewal và revocation.
- Heartbeat, reconnect, offline duration và job concurrency.
- Thay đổi autoscaler, image template hoặc bootstrap script.
- Runner instance được tạo ngoài controller được phê duyệt.
- Agent báo job hoàn tất nhưng process hoặc instance còn hoạt động.

Runner registration token cần được cấp ngắn hạn và không nằm trong image. Nếu phát hiện runner lạ, thu hồi registration token, gỡ runner khỏi control plane và điều tra autoscaler/API audit. Không chỉ đổi label để che runner bất thường.

## 11. Thu thập telemetry trên Linux, Windows và Kubernetes

### Linux

Các nguồn có thể dùng:

- audit subsystem hoặc endpoint agent cho process execution, file access và permission change.
- systemd journal và service state.
- FIM cho file cấu hình và binary quan trọng.
- cgroup/process accounting để gắn process với job.
- DNS resolver, proxy, nftables/iptables và flow logs.
- container runtime events.
- SSH/sudo/auth logs và user/group change.
- runner agent logs và autoscaler events.

Giữ log ngoài quyền ghi của job. Không cấp sudo cho build script; nếu công cụ cần cài package hệ thống, thực hiện trong image build hoặc bootstrap được kiểm soát.

### Windows

Nguồn dữ liệu có thể gồm:

- Windows Event Logs và PowerShell logging.
- Sysmon hoặc EDR cho process, network và file events.
- Service Control Manager và Scheduled Task logs.
- Windows Defender/endpoint security events.
- Firewall, DNS Client và proxy logs.
- Local group/user changes, registry autorun và certificate store.
- Agent service logs và runner registration events.

Giới hạn quyền service account. Job không nên có quyền thay đổi Defender exclusions, cài service hoặc sửa security policy. Nếu cần quản trị host, thực hiện ngoài job bằng automation có approval.

### Kubernetes

Thu thập:

- Kubernetes audit logs cho pod, service account, RBAC, secret reference và workload change.
- Pod/container lifecycle và termination reason.
- Node-level process/network telemetry.
- NetworkPolicy decision và flow logs.
- Image digest, registry source và admission result.
- Volume/PVC create/delete và mount.
- Runner controller/autoscaler events.
- Service account token usage và API request.

Kubernetes audit log không thay thế node telemetry. Một process có thể chạy bên trong container mà không tạo API event mới; cần kết hợp runtime/EDR telemetry.

## 12. Detection rule cần ngữ cảnh và mức độ tin cậy

Một detection rule hữu ích nên định nghĩa:

- Tài sản và trust class áp dụng.
- Event/telemetry source.
- Điều kiện kích hoạt và cửa sổ thời gian.
- Baseline hoặc allowlist được tham chiếu.
- Severity và confidence.
- Runbook xử lý.
- Owner và thời hạn review rule.
- Cách kiểm thử false positive/false negative.

### Ví dụ logic phát hiện

Các đoạn dưới đây là pseudocode để mô tả điều kiện; cần chuyển thành query phù hợp với hệ thống SIEM/EDR của tổ chức.

Phát hiện process tồn tại sau job:

```text
IF process.runner_id = job.runner_id
AND process.start_time <= job.end_time
AND process.end_time IS NULL
AND process.job_scope = job.job_scope
AFTER cleanup_grace_period
THEN alert("runner_process_residue")
```

Phát hiện egress từ process không thuộc baseline:

```text
IF network.runner_pool = "untrusted-pr"
AND network.destination NOT IN approved_destinations
AND network.decision = "allow"
THEN alert("untrusted_runner_unapproved_egress")
```

Phát hiện thay đổi agent binary:

```text
IF file.path IN protected_runner_paths
AND file.hash != approved_baseline.hash
AND change.change_id IS NULL
THEN quarantine_runner()
```

Không triển khai các biểu thức trên nguyên trạng nếu schema log không có trường tương ứng. Cần xác minh nguồn telemetry, độ trễ, clock synchronization và cách liên kết job scope.

### Tăng độ chính xác bằng correlation

Một cảnh báo có confidence cao hơn khi nhiều nguồn cùng chỉ về một chuỗi:

- Job kết thúc.
- Child process vẫn chạy.
- Process đọc credential hoặc file nhạy cảm.
- Process kết nối domain chưa được duyệt.
- Token được sử dụng sau thời điểm job kết thúc.
- Runner thay đổi service hoặc startup configuration.

Tạo correlation ID theo run/job và runner instance. Nếu event không thể liên kết chắc chắn, đánh dấu độ tin cậy thấp và yêu cầu triage thay vì tự động xóa process hợp lệ.

## 13. Phân loại cảnh báo và hành động tự động

Không phải mọi bất thường đều cần tự động tắt runner. Hành động cần dựa trên severity, confidence và tác động nếu tiếp tục nhận job.

| Mức | Ví dụ | Hành động đề xuất |
|---|---|---|
| Informational | Package cache thay đổi theo job đã biết | Ghi nhận và kiểm tra nguồn |
| Low | Domain mới trong build thử nghiệm nhưng đã có change request | Gắn owner, xác minh và cập nhật allowlist nếu hợp lệ |
| Medium | Process tồn tại sau job nhưng thuộc test daemon được khai báo | Dừng process, xác nhận cleanup và theo dõi |
| High | Process không rõ nguồn mở kết nối ngoài allowlist | Dừng nhận job, quarantine runner, điều tra |
| Critical | Agent binary bị thay, credential bị dùng sau job hoặc process persistence có quyền cao | Cách ly instance/pool, revoke credential và kích hoạt incident response |

### Fail closed

Nếu không xác định được runner có sạch hay không, không cho runner nhận workload có quyền cao. Với ephemeral runner, hủy instance và tạo mới từ image tin cậy. Với persistent runner, quarantine và rebuild nếu có dấu hiệu host compromise. Không tự động bỏ qua cảnh báo để giữ throughput.

### Hành động tự động cần kiểm soát

- Ngừng nhận job mới.
- Đánh dấu runner unavailable/quarantined trong control plane.
- Chặn egress hoặc cô lập network.
- Thu hồi runner/job token và session có thể bị ảnh hưởng.
- Lưu snapshot/log theo chính sách evidence.
- Hủy process thuộc job scope.
- Xóa runner registration và hủy instance sau khi bảo toàn bằng chứng.
- Tạo incident ticket với run ID, asset ID và owner.

Không xóa runner ngay khi có cảnh báo nếu việc đó sẽ làm mất bằng chứng cần điều tra. Runbook cần quy định trường hợp nào snapshot trước, trường hợp nào isolate ngay và ai phê duyệt hành động.

## 14. Vận hành teardown và kiểm tra sau job

Teardown là một phần của security control, không chỉ là tối ưu tài nguyên.

### Checklist sau mỗi job

1. Ghi nhận job end time và exit status.
2. Dừng toàn bộ process thuộc job scope.
3. Xác nhận không còn child process, daemon hoặc listener.
4. Dừng và xóa container, pod, volume và network tạm.
5. Thu hồi token, cloud session và credential helper.
6. Xóa workspace/temp theo đường dẫn an toàn.
7. Quarantine cache do workload không tin cậy ghi.
8. Kiểm tra FIM, service, user, scheduled task và network config.
9. Xác nhận runner agent ở trạng thái đúng.
10. Với ephemeral runner, deregister và hủy instance.
11. Ghi teardown result, cleanup duration và lỗi.
12. Nếu bất kỳ kiểm tra bắt buộc nào fail, đánh dấu runner không được tái sử dụng.

### Cửa sổ cleanup

Một số process hợp lệ có thể cần thời gian kết thúc hoặc flush log. Định nghĩa cleanup grace period theo job type. Khi quá hạn, process còn lại phải được xử lý. Không dùng một thời gian chờ dài chung cho mọi pool; runner có quyền production cần cửa sổ cleanup ngắn và kiểm soát nghiêm hơn.

### Không chỉ dựa vào exit code

Job exit code bằng 0 chỉ cho biết tiến trình chính hoàn tất theo trạng thái báo cáo. Nó không chứng minh process con đã dừng, token đã bị thu hồi, runner đã deregister hoặc network connection đã đóng. Teardown cần trạng thái riêng và required check trước khi runner được đưa lại vào pool.

## 15. Ví dụ quy tắc lifecycle cho runner

Ví dụ dưới đây là policy minh họa, không phải schema của một nền tảng cụ thể:

```yaml
runner_monitoring:
  baseline:
    version: approved-image-and-agent-baseline
    protected_paths:
      - runner_agent
      - system_service_config
      - security_policy
      - credential_store
    require_signed_agent: true

  job_context:
    record:
      - runner_id
      - instance_id
      - repository_id
      - workflow_run_id
      - job_id
      - commit_sha
      - trust_class
      - image_digest

  process:
    track_parent_child_tree: true
    cleanup_grace_period_seconds: 60
    alert_on_process_after_job: true
    alert_on_unowned_listener: true

  network:
    enforce_egress_policy: true
    record_dns_and_flow: true
    alert_on_unapproved_destination: true
    block_metadata_for_untrusted_jobs: true

  teardown:
    revoke_job_credentials: true
    verify_workspace_cleanup: true
    verify_process_cleanup: true
    quarantine_on_integrity_failure: true
    destroy_ephemeral_instance: true

  response:
    preserve_evidence_before_destroy: true
    revoke_exposed_credentials: true
    require_incident_record: true
```

Policy cần được chuyển thành agent configuration, firewall rule, CI control plane setting và runbook thực thi. Các giá trị như cleanup grace period cần được đo và điều chỉnh theo workload; không sao chép máy móc.

## 16. Điều tra một kết nối ngoài bất thường

Khi phát hiện runner kết nối tới domain không được duyệt:

1. Xác định runner ID, instance ID, pool và trust class.
2. Tìm job/run ID, repository, commit SHA, event và step đang chạy.
3. Xác định process, user và parent process mở kết nối.
4. Tra DNS query, CNAME, IP, ASN, TLS certificate/SNI và proxy record.
5. Kiểm tra destination có xuất hiện trong manifest, lockfile, action, toolchain hoặc change request không.
6. So sánh byte sent/received, số lần kết nối và thời điểm với job baseline.
7. Tìm file read/write và credential access trước/sau kết nối.
8. Kiểm tra token/cloud audit để biết có credential được sử dụng tiếp không.
9. Nếu không có giải thích hợp lệ, quarantine runner và revoke credential liên quan.
10. Lưu bằng chứng, xác định artifact và các job khác có cùng nguồn tải.

Không kết luận chỉ dựa trên reputation của domain. Domain hợp lệ có thể bị chiếm quyền, CDN có thể dùng chung IP và một domain mới có thể là registry hợp pháp. Kết hợp nguồn package, process, certificate, run context và change approval.

## 17. Điều tra process còn sót

Khi cleanup báo còn process:

- Xác định process tree, executable path, hash, signer và owner.
- Xác định parent job/step và thời điểm tạo.
- Kiểm tra process có listener, network connection hoặc file handle không.
- Xác định process thuộc test daemon đã khai báo hay không.
- Tìm service, scheduled task, cron hoặc startup item được tạo cùng thời điểm.
- Kiểm tra process có đọc credential hoặc sửa agent/config không.
- Thu thập log và memory/process metadata theo chính sách evidence.
- Dừng process trong job scope; nếu có dấu hiệu persistence/privilege, quarantine host.
- Với runner persistent, rebuild nếu không thể chứng minh integrity.
- Với runner ephemeral, xác minh instance đã bị hủy và credential bị thu hồi.

Không dùng tên process hoặc PID đơn lẻ làm bằng chứng. PID có thể được tái sử dụng; cần kết hợp process start time, executable identity, parent chain và instance ID.

## 18. Giảm false positive mà không bỏ sót persistence

False positive thường xuất hiện khi runner có workload đa dạng. Ví dụ, test browser mở nhiều process; package manager tạo process con; build container chạy daemon; scanner truy cập nhiều domain; autoscaler thay runner image theo lịch.

Cách giảm nhiễu:

- Tách baseline theo job type, trust class, image và toolchain.
- Gắn change window và image rollout ID cho thay đổi hợp lệ.
- Allowlist theo process identity, signer, path và parent chain, không chỉ theo tên.
- Allowlist destination theo host/service purpose và owner, không chỉ theo IP tĩnh nếu dùng CDN.
- Định nghĩa cleanup grace period theo loại runner.
- Dùng severity/confidence và correlation nhiều nguồn.
- Review định kỳ mọi allowlist; có owner và expiry.
- Không loại trừ toàn bộ thư mục workspace hoặc mọi process của package manager.
- Kiểm thử rule với hành vi hợp lệ và giả lập persistence.
- Theo dõi số alert bị suppress và lý do.

Allowlist quá rộng có thể che dấu persistence. Ví dụ, cho phép mọi PowerShell process hoặc mọi kết nối HTTPS sẽ làm giảm giá trị detection. Hãy giới hạn theo ngữ cảnh và theo dõi thay đổi allowlist.

## 19. Kiểm thử detection và response

Một hệ thống giám sát cần được kiểm thử để chứng minh event được thu thập, liên kết và xử lý đúng. Dùng sandbox, file marker và destination giả; không tạo kết nối tới hạ tầng độc hại thực.

Các test nên có:

| Test | Hành vi mô phỏng | Kết quả mong đợi |
|---|---|---|
| Protected file change | Thay file agent/config trong sandbox | FIM cảnh báo và runner bị quarantine |
| New startup item | Tạo service/task thử nghiệm trong job | Persistence detection phát hiện |
| Residual child process | Để process test chạy sau job | Teardown fail và runner không nhận job mới |
| Unapproved DNS | Query domain fixture ngoài allowlist | DNS/egress alert |
| Unapproved upload | Gửi dữ liệu giả đến sink sandbox không allowlist | Egress control chặn và ghi event |
| Metadata access | Job untrusted thử truy cập metadata endpoint test | Network policy chặn |
| Runner agent drift | Thay binary bằng fixture khác hash | Integrity check fail |
| Container residue | Để container/volume test tồn tại | Cleanup detection phát hiện |
| Credential use after job | Dùng credential giả sau job trong test sink | Alert theo thời điểm và principal |
| Teardown failure | Mô phỏng lỗi deregistration hoặc destroy | Runner bị quarantine, không tái sử dụng |

Đánh giá:

- Event có được thu thập đầy đủ không?
- Có liên kết với runner và job đúng không?
- Detection có phát cảnh báo trong SLA không?
- Có action tự động đúng mức không?
- Evidence có được giữ lại không?
- Runner có bị chặn nhận job tiếp theo không?
- Credential có bị revoke theo policy không?
- Có thể khôi phục runner từ image sạch không?

## 20. Audit trail và báo cáo

Một sự kiện runner nên có chuỗi liên kết:

runner ID/instance ID → image digest/agent version → pool/trust class → repository → workflow/run/job ID → commit SHA → process/file/network events → credential principal → artifact digest → teardown status → incident/change ID

Báo cáo theo dõi:

- Tỷ lệ runner có baseline hiện hành.
- Tỷ lệ job có process/network attribution.
- Số thay đổi protected path ngoài change window.
- Số kết nối egress bị chặn và được cho phép theo ngoại lệ.
- Số process/container còn sót sau cleanup.
- Số runner bị quarantine và thời gian xử lý.
- Tỷ lệ teardown/deregistration thành công.
- Số credential còn được sử dụng sau job.
- Số cache/artifact cross-trust event.
- Thời gian từ detection đến isolate và revoke.
- Tỷ lệ detection rule được kiểm thử trong kỳ.

Log nên được tập trung ở hệ thống mà runner không thể sửa. Áp dụng retention theo yêu cầu điều tra và quyền riêng tư; lọc secret và dữ liệu cá nhân trước khi lưu. Không đưa command line đầy đủ vào log nếu nó có thể chứa token hoặc tham số bí mật.

## 21. Ứng phó khi phát hiện runner có dấu hiệu bị xâm nhập

Khi phát hiện thay đổi hệ thống không được phê duyệt, egress đáng ngờ hoặc process tồn tại sau job, xử lý theo mức rủi ro:

1. **Ngừng nhận job:** chuyển runner sang trạng thái unavailable/quarantined trong control plane.
2. **Cô lập network:** chặn egress/inbound theo runbook, giữ kênh điều tra được phê duyệt.
3. **Bảo toàn bằng chứng:** thu thập agent log, process tree, FIM, DNS/proxy/flow, cloud audit và CI run metadata.
4. **Thu hồi credential:** revoke runner token, job token, OIDC session, registry credential hoặc cloud session có thể bị truy cập.
5. **Xác định phạm vi:** tìm job trước/sau trên cùng host, repository, artifact, cache và environment đã được truy cập.
6. **Đánh giá artifact:** quarantine output trong khoảng ảnh hưởng; xác minh digest, provenance và signature.
7. **Tái tạo runner:** dùng image đã xác minh; không tái sử dụng snapshot/disk nghi vấn.
8. **Kiểm thử lại:** xác nhận baseline, network policy, process cleanup và teardown hoạt động.
9. **Khôi phục có kiểm soát:** chỉ đưa runner pool trở lại sau approval của owner/security.
10. **Ghi nhận bài học:** cập nhật detection rule, allowlist, baseline và playbook.

Nếu runner ephemeral đã gửi dữ liệu ra ngoài, việc hủy instance không đảo ngược việc lộ dữ liệu. Cần truy vết credential, artifact và tài nguyên đích. Nếu runner persistent có thể đã bị chiếm, điều tra mọi job chạy trên cùng host từ thời điểm compromise có thể xảy ra.

## 22. Lộ trình triển khai

Có thể triển khai theo thứ tự:

1. **Kiểm kê runner:** loại runner, owner, pool, image, agent, trust class, repository access và lifecycle.
2. **Chuẩn hóa telemetry:** liên kết CI run/job với host, process, file, DNS, proxy và cloud audit.
3. **Xây baseline:** protected path, service, process, destination, identity và expected teardown.
4. **Bật FIM/agent integrity:** theo dõi agent, security config, startup item, credential store và system binary.
5. **Bật process/network monitoring:** ghi parent-child tree, destination, DNS, byte count và policy decision.
6. **Kiểm tra sau job:** process cleanup, credential revoke, cache isolation, deregistration và destroy.
7. **Tạo detection rule:** thay đổi bất thường, egress ngoài allowlist, metadata access và residual process.
8. **Tự động quarantine:** fail closed khi integrity hoặc teardown không đạt.
9. **Diễn tập:** giả lập file change, DNS bất thường, process persistence và credential use after job.
10. **Review định kỳ:** false positive, allowlist expiry, coverage, retention và thời gian phản ứng.

Ưu tiên trước cho runner có quyền cao, self-hosted runner, runner xử lý source không tin cậy và pool có đường đến registry/production. Sau khi các luồng đó có telemetry và teardown đáng tin, mở rộng sang pool còn lại.

## 23. Danh sách kiểm tra trước khi runner nhận job tiếp theo

- [ ] Runner có baseline đúng image, agent version, trust class và pool.
- [ ] Runner ID/instance ID được liên kết với repository, workflow, run và job.
- [ ] Protected path, agent binary và security configuration không bị thay đổi ngoài change đã duyệt.
- [ ] Không có user, group, service, scheduled task hoặc startup item mới ngoài policy.
- [ ] Process tree của job đã kết thúc; không còn child process hoặc daemon không được phép.
- [ ] Không còn listener, container, volume hoặc pod thuộc job trước.
- [ ] Credential/token/session đã được thu hồi hoặc hết hạn theo policy.
- [ ] Không có credential store hoặc cloud profile tồn dư.
- [ ] DNS, proxy, firewall và network flow không có egress chưa giải thích.
- [ ] Runner không truy cập metadata endpoint hoặc private service ngoài nhu cầu.
- [ ] Cache writer/reader thuộc đúng trust domain; cache nghi vấn đã quarantine.
- [ ] Artifact/report được ghi nhận bằng digest và liên kết với run ID.
- [ ] Cleanup, deregistration và teardown thành công.
- [ ] Integrity check pass; nếu fail, runner bị quarantine hoặc rebuild.
- [ ] Audit log đã được gửi ra hệ thống ngoài quyền sửa của job.
- [ ] Detection rule và response playbook đã được kiểm thử.
- [ ] Có owner xử lý cảnh báo và thời hạn review allowlist.

## Kết luận

Giám sát runner phải nối được thay đổi trên host, hành vi process, kết nối mạng, danh tính và vòng đời job. Baseline giúp nhận ra file hoặc cấu hình bị sửa; process telemetry cho biết mã nào tiếp tục chạy; DNS/proxy/flow logs cho thấy runner liên lạc với đâu; control plane xác định ai đã yêu cầu job và quyền nào được cấp. Chỉ khi các nguồn này được liên kết mới có thể phân biệt hoạt động build hợp lệ với persistence hoặc egress đáng ngờ.

Sau mỗi job, runner cần chứng minh process đã dừng, credential đã được thu hồi, cache và workspace đã được xử lý, cấu hình còn đúng baseline và instance đã được hủy nếu chạy ephemeral. Khi có dấu hiệu không thể giải thích, hãy quarantine và rebuild từ image tin cậy. Một runner chỉ nên nhận job tiếp theo khi trạng thái của nó được kiểm chứng và có audit record rõ ràng.
