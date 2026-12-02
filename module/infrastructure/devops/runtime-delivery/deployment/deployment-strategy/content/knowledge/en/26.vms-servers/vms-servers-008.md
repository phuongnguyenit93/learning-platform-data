# Xử lý máy không liên lạc được và trạng thái triển khai không đồng nhất

> **Chương:** Máy ảo và máy chủ  
> **Học phần:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` — so sánh Recreate, Rolling Update, Blue-Green và Canary theo yêu cầu downtime, tài nguyên và mức rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

Một máy ảo (VM) có thể được ghi nhận là `Running` trên cloud hoặc hypervisor nhưng vẫn không SSH/RDP được. Một máy chủ có thể ping được nhưng deployment agent đã mất kết nối, ứng dụng không nhận traffic hoặc đang chạy phiên bản cũ. Trong một đợt phát hành nhiều máy, một số máy có thể cập nhật thành công, một số máy đang xử lý, một số máy mất liên lạc và số còn lại báo trạng thái không rõ. Nếu coi trạng thái điều phối là bằng chứng đầy đủ về runtime, đội vận hành có thể vô tình đưa máy lỗi trở lại load balancer hoặc chạy lại thao tác phá hủy trên máy vẫn đang hoạt động.

Bài học này trình bày cách phân loại sự cố theo từng lớp, thu thập bằng chứng ngoài băng (out-of-band), xác định trạng thái thực của từng máy và khôi phục một fleet đang ở nhiều phiên bản khác nhau. Quy trình ưu tiên xác định phạm vi, cô lập máy không đáng tin cậy, bảo vệ dữ liệu và chỉ tiếp tục rollout khi có bằng chứng sức khỏe rõ ràng.

Sau bài học, người học có thể:

- Phân biệt trạng thái power/instance, host health, guest OS, management agent và application health.
- Chẩn đoán máy không liên lạc được theo lớp mạng, hệ điều hành, agent và ứng dụng.
- Dùng console/serial console và công cụ quản trị cloud/hypervisor khi SSH/RDP thất bại.
- Phân biệt lỗi một máy với lỗi subnet, zone, region hoặc toàn bộ control plane.
- Xác định máy nào đã nhận release, máy nào đang chạy, máy nào chưa xác minh được.
- Tạm dừng rollout, drain hoặc quarantine máy lỗi và bảo vệ quorum/stateful workload.
- Chọn rollback, roll-forward hoặc rebuild dựa trên bằng chứng và khả năng tương thích.
- Đồng bộ lại trạng thái desired/runtime sau khi máy kết nối trở lại.
- Xây dựng runbook, telemetry và diễn tập sự cố fleet không đồng nhất.

## 1. Phân biệt các lớp trạng thái của một máy

Không có một tín hiệu duy nhất đủ để kết luận máy khỏe. Một VM có thể đang chạy ở lớp hypervisor nhưng guest OS bị treo; guest OS hoạt động nhưng management agent không gửi heartbeat; agent kết nối tốt nhưng ứng dụng bị lỗi. Cần xem các lớp độc lập.

| Lớp | Câu hỏi cần trả lời | Ví dụ bằng chứng | Điều chưa thể kết luận |
|---|---|---|---|
| Cloud/control plane | VM tồn tại, đúng NIC/disk và power state nào? | Instance state, operation history, scheduled event | Guest OS đã boot hoặc ứng dụng khỏe |
| Host/hypervisor | Hạ tầng vật lý và virtual network có vấn đề không? | Provider host check, hypervisor event, host maintenance | Ứng dụng bên trong guest nhận traffic |
| Guest OS | Kernel/Windows có hoạt động và có route không? | Serial console, boot log, OS event log, process | Deployment agent và ứng dụng đã sẵn sàng |
| Network access | Đường từ client/bastion tới cổng quản trị có thông không? | DNS, route, firewall, flow log, TCP probe | Máy không ping được chắc chắn đã tắt |
| Management/deployment agent | Agent có heartbeat và thực thi job không? | Last check-in, agent service, job execution log | Artifact đã chạy đúng hoặc app đã healthy |
| Application | Service có nhận traffic và đáp ứng nghiệp vụ không? | Health endpoint, load balancer backend, SLI, synthetic test | Tất cả máy trong fleet đều cùng phiên bản |
| Release inventory | Máy đang chạy artifact/config revision nào? | Runtime-reported version, process metadata, deployment record | Một job báo success đồng nghĩa mọi máy đã được xác minh |

### 1.1. Các trạng thái thường bị nhầm

- **Running/Started:** nền tảng báo VM đã được bật hoặc đang hoạt động.
- **Reachable:** một đường mạng cụ thể tới máy hoặc cổng cụ thể hoạt động.
- **Managed:** management agent có thể nhận lệnh hoặc gửi heartbeat.
- **Ready:** máy/ứng dụng đạt điều kiện nhận traffic theo health check.
- **Healthy:** tập hợp các kiểm tra kỹ thuật và nghiệp vụ đang đạt ngưỡng.
- **Deployed:** artifact/release đã được cài hoặc process đã nạp phiên bản đó.
- **Verified:** có bằng chứng runtime cho thấy máy đang chạy đúng release/config cần thiết.

Một VM có thể `Running` nhưng `Unreachable`; một VM `Reachable` nhưng `NotReady`; một deployment job có thể `Succeeded` trong khi một số target không gửi kết quả xác minh. Trong báo cáo, ghi đúng từng trạng thái thay vì gộp tất cả thành “server up”.

### 1.2. Không dùng ping làm health check duy nhất

ICMP có thể bị chặn bởi network policy, firewall hoặc provider. Ping thất bại chỉ cho biết ICMP echo không nhận được phản hồi theo đường kiểm tra đó. Máy vẫn có thể phục vụ HTTPS hoặc SSH. Ngược lại, ping thành công chỉ chứng minh ICMP phản hồi, không chứng minh port ứng dụng mở hoặc request nghiệp vụ thành công.

Kiểm tra đúng giao thức và port cần thiết: TCP 22 cho SSH, 3389 cho RDP, 5985/5986 cho WinRM, hoặc port ứng dụng/load balancer. Với service HTTP, kiểm tra endpoint và response semantics; một HTTP 200 từ trang tĩnh không chứng minh luồng nghiệp vụ chính hoạt động.

## 2. Xác định phạm vi trước khi sửa

Khi có cảnh báo máy không liên lạc được hoặc release không đồng nhất, bắt đầu bằng việc xác định phạm vi. Một máy lỗi đơn lẻ có thể là guest OS; hàng loạt máy trong cùng subnet có thể là route, firewall hoặc NAT; nhiều zone cùng lỗi có thể liên quan control plane hoặc một dependency dùng chung.

### 2.1. Câu hỏi phân loại ban đầu

1. Có bao nhiêu máy bị ảnh hưởng và tỷ lệ trong fleet là bao nhiêu?
2. Máy thuộc cùng subnet, security group, VLAN, zone, region hay image family không?
3. Sự cố bắt đầu trước, trong hay sau một release/infra change?
4. Cloud console/hypervisor báo power state và health check gì?
5. Máy còn phục vụ qua load balancer hoặc kết nối hiện hữu không?
6. Chỉ management agent mất heartbeat hay cả SSH/RDP và application port đều mất?
7. Máy có dữ liệu local, volume attach, quorum membership hoặc vai trò stateful không?
8. Có thay đổi route, DNS, firewall, certificate, IAM, image, kernel hoặc agent gần đây không?

### 2.2. Chia nhóm target theo bằng chứng

| Nhóm | Dấu hiệu | Hành động ban đầu |
|---|---|---|
| A — Healthy và verified | Quản trị được, app health đạt, release ID đúng | Tiếp tục phục vụ nếu SLO và policy cho phép |
| B — Reachable nhưng unhealthy | SSH/RDP được, OS chạy nhưng app/probe lỗi | Drain traffic, điều tra guest/app, giữ bằng chứng |
| C — Agent-only failure | App/OS vẫn hoạt động nhưng deployment agent mất heartbeat | Không coi máy là đã deploy; dùng kênh quản trị khác để xác minh |
| D — Network unreachable | Không kết nối được qua các port dự kiến | Kiểm tra network path và out-of-band console |
| E — OS/instance unhealthy | Boot failure, kernel panic, disk error hoặc provider host check fail | Cô lập; thu thập boot/serial/provider evidence; lập phương án phục hồi |
| F — Unknown state | Telemetry thiếu, kết quả job mâu thuẫn hoặc máy có thể vẫn chạy | Đưa ra khỏi traffic/rollout target cho tới khi xác minh |

Không gán nhóm chỉ từ một tín hiệu. Ghi thời điểm, nguồn dữ liệu và mức tin cậy của mỗi kết luận.

### 2.3. Xác định thay đổi tương quan

Đối chiếu timeline của deployment với:

- Thay đổi image/AMI/template hoặc bản vá OS.
- Thay đổi network route, firewall, security group, NACL, VLAN hoặc DNS.
- Certificate, SSH key, IAM role, service account hoặc secret rotation.
- Agent upgrade, policy update, endpoint protection hoặc EDR.
- Kernel/driver update, disk resize, filesystem change.
- Autoscaling, host maintenance, zone event hoặc quota exhaustion.

Tương quan thời gian giúp ưu tiên giả thuyết, nhưng chưa chứng minh nguyên nhân. Kiểm tra log/event và so sánh máy cùng cấu hình nhưng không bị ảnh hưởng.

## 3. Kiểm tra từ ngoài vào trong

Đi từ lớp quan sát được mà không cần truy cập guest tới lớp bên trong. Cách này giúp tránh thay đổi máy khi chưa biết sự cố nằm ở đâu.

### 3.1. Cloud hoặc hypervisor control plane

Xác minh:

- Instance ID, project/account, region/zone và trạng thái power.
- NIC, private/public IP, subnet, route table và attached security policy.
- Boot disk/data disk có attach đúng và trạng thái volume ra sao.
- Operation gần nhất: start, stop, resize, redeploy, snapshot, migration.
- Provider health check, host maintenance, scheduled event hoặc quota error.
- Serial/boot diagnostics và guest agent status nếu nền tảng cung cấp.

Nếu control plane đang xử lý một operation dài, không gửi lệnh start/stop/rebuild trùng lặp khi chưa xác nhận operation trước đã hoàn tất. Ghi operation ID và trạng thái cuối cùng.

### 3.2. DNS và định tuyến

Kiểm tra tên máy có phân giải về IP dự kiến không, TTL có khiến client giữ IP cũ không, route từ client/bastion tới subnet có tồn tại không và return route có đúng không. Với kết nối qua VPN, peering hoặc transit gateway, kiểm tra cả hai chiều.

Các câu hỏi hữu ích:

- DNS record có vừa đổi trong release không?
- Private DNS zone có được liên kết với đúng VPC/VNet không?
- Route tới subnet/peer có bị thay thế hoặc mất propagation không?
- NAT gateway, VPN tunnel hoặc gateway có lỗi không?
- Network ACL có cho phép cả chiều đi và chiều về không?

### 3.3. Firewall và security policy

Kiểm tra rule ở mọi lớp có thể áp dụng:

- Cloud security group/firewall policy.
- Subnet ACL hoặc network policy.
- Host firewall trong Linux/Windows.
- Bastion, VPN, proxy hoặc endpoint security agent.
- Load balancer listener và backend health policy.

Một rule ingress mở port nhưng egress/return path bị chặn vẫn có thể làm kết nối timeout. Phân biệt `connection refused` (thường có phản hồi từ host nhưng không có listener hoặc bị reject) với timeout (có thể bị drop, route lỗi hoặc host không phản hồi). Đây là dấu hiệu định hướng, không phải kết luận tuyệt đối.

### 3.4. TCP và application endpoint

Kiểm tra port từ đúng network vantage point. Probe từ laptop bên ngoài có thể khác kết quả từ bastion hoặc cùng subnet với load balancer. So sánh ít nhất một nguồn đang hoạt động và một nguồn bị lỗi.

Với HTTP(S), kiểm tra DNS, TCP handshake, TLS handshake, certificate validity/SAN, HTTP status và response body/contract. Nếu TLS lỗi, không vô hiệu hóa xác minh certificate trong production để “làm cho probe xanh”; tìm nguyên nhân chain, hostname, expiry hoặc clock.

## 4. Chẩn đoán Linux guest OS

Khi có SSH, serial console hoặc kênh quản trị khác, thu thập dữ liệu trước khi restart service hoặc reboot. Nếu máy không có console access, chuyển sang phần out-of-band và provider diagnostics.

### 4.1. Tình trạng boot và kernel

```bash
uptime
who -b
uname -a
systemctl --failed
journalctl -b -p warning..alert --no-pager
dmesg -T | tail -n 100
```

Tìm dấu hiệu boot loop, kernel panic, OOM kill, filesystem error, driver failure hoặc service phụ thuộc không khởi động. `uptime` cao không chứng minh hệ thống khỏe; nó chỉ cho biết thời gian chạy và load average.

### 4.2. CPU, memory, disk và inode

```bash
free -h
df -h
df -i
top -b -n 1 | head -n 30
ps -eo pid,comm,%cpu,%mem --sort=-%cpu | head
```

Disk hoặc inode đầy có thể khiến SSH login, logging, package manager, agent và ứng dụng cùng lỗi. Memory pressure có thể kích hoạt OOM killer; CPU saturation có thể làm SSH/agent timeout dù network vẫn thông. Đối chiếu metric theo thời gian với lúc bắt đầu sự cố.

### 4.3. Interface, route và listener

```bash
ip addr
ip route
ip rule
ss -lntp
ss -s
```

Xác minh NIC có đúng địa chỉ, default route có tồn tại, route policy không đổi và service đang listen trên địa chỉ/port cần thiết. Một daemon chỉ bind `127.0.0.1` sẽ không nhận kết nối từ mạng dù process đang chạy.

### 4.4. SSH và management agent

```bash
systemctl status sshd --no-pager
journalctl -u sshd -b --no-pager | tail -n 100
systemctl --type=service --state=running | grep -Ei 'agent|guest|cloud|deploy|config'
```

Tên service agent phụ thuộc image và nền tảng. Xác định đúng tên service từ inventory/image documentation hoặc package list của máy. Kiểm tra agent có chạy, có lỗi certificate/credential, DNS, clock skew, proxy hoặc endpoint outbound bị chặn không.

Không copy private key, token hoặc nội dung secret vào ticket/log. Khi cần xác minh credential, dùng metadata, fingerprint an toàn hoặc quy trình secret manager.

### 4.5. Clock và certificate

```bash
timedatectl status
date -u
```

Clock lệch có thể làm TLS, Kerberos, signed request, token expiry và log correlation lỗi. Kiểm tra NTP/time sync và certificate chain, expiry, SAN. Không sửa đồng hồ thủ công khi chưa biết cơ chế time sync của nền tảng.

### 4.6. Cloud-init và boot configuration

```bash
cloud-init status --long
journalctl -u cloud-init -b --no-pager
```

Nếu image khởi tạo bằng cloud-init, kiểm tra user-data, package install, network config và script boot. Một script lỗi có thể làm agent hoặc service chưa được cài. Không chạy lại toàn bộ user-data một cách mù quáng: script có thể không idempotent và lặp thao tác tạo user, disk, credential hoặc data migration.

## 5. Chẩn đoán Windows guest OS

Khi có RDP, WinRM hoặc console, thu thập trạng thái trước khi restart. Nếu RDP không vào được, kiểm tra WinRM/serial/console và provider diagnostics theo quyền được cấp.

### 5.1. Network và route

```powershell
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4
Get-NetFirewallProfile
Test-NetConnection -ComputerName <target-host> -Port 3389
Test-NetConnection -ComputerName <target-host> -Port 5986
```

Thay `<target-host>` bằng hostname/IP thực tế. Kiểm tra địa chỉ, gateway, DNS, route và profile firewall. Port 3389 thường dùng cho RDP; 5986 thường dùng cho WinRM qua HTTPS. Kết quả `TcpTestSucceeded` chỉ xác nhận kết nối TCP tới port đó từ máy chạy lệnh.

### 5.2. Service và event log

```powershell
Get-Service | Where-Object {$_.Status -ne 'Running'}
Get-WinEvent -FilterHashtable @{LogName='System'; Level=1,2,3} -MaxEvents 100
Get-WinEvent -FilterHashtable @{LogName='Application'; Level=1,2,3} -MaxEvents 100
```

Tìm service startup failure, disk/NTFS error, service control timeout, driver failure, reboot bất thường và application exception. Không giả định mọi service không chạy đều là lỗi; một số service được cấu hình Manual hoặc Trigger Start.

### 5.3. Disk, memory và OS details

```powershell
Get-Volume
Get-CimInstance Win32_OperatingSystem | Select-Object Caption,Version,LastBootUpTime,FreePhysicalMemory
Get-Process | Sort-Object CPU -Descending | Select-Object -First 15
```

Kiểm tra volume gần đầy, boot time thay đổi, process chiếm CPU/memory và event liên quan paging/OOM. Với hệ thống có nhiều volume hoặc mount point, xác minh đúng volume chứa log, temp, pagefile và application data.

### 5.4. RDP/WinRM và deployment agent

Kiểm tra service tương ứng, listener, certificate và firewall. Nếu RDP lỗi nhưng WinRM còn hoạt động, có thể dùng kênh quản trị được phê duyệt để thu thập dữ liệu. Nếu cả hai lỗi, dùng console hoặc công cụ quản lý ngoài băng.

Không bật RDP/WinRM rộng ra Internet để khắc phục nhanh. Dùng bastion/VPN, giới hạn source IP, xác thực mạnh và audit session.

## 6. Khi không SSH/RDP được: out-of-band recovery

Out-of-band là kênh quản trị không phụ thuộc đường truy cập ứng dụng thông thường. Tùy cloud/hypervisor, kênh có thể là serial console, boot diagnostics, VM screenshot, hypervisor console, rescue mode hoặc management service dùng control plane.

### 6.1. Quy trình an toàn

1. Xác minh đúng instance ID, environment, zone và owner.
2. Ghi lại power state, NIC, disk attachment, provider health và operation đang chạy.
3. Kiểm tra scheduled maintenance/host event hoặc platform incident.
4. Mở console/serial log và xác định boot state.
5. Chụp/ghi nhận lỗi màn hình, kernel, bootloader hoặc Windows recovery.
6. Nếu cần rescue disk, xác minh volume snapshot/backup policy và bảo toàn original disk.
7. Chỉ thay đổi boot/network/disk sau khi đã có phương án khôi phục và owner phê duyệt theo runbook.
8. Sau khi guest hoạt động, xác minh network, agent, application và release ID độc lập.

### 6.2. Những hành động cần tránh khi trạng thái chưa rõ

- Không reboot hàng loạt chỉ vì ping/SSH timeout.
- Không detach data disk khi chưa xác minh máy cũ đã dừng ghi.
- Không attach cùng một filesystem read-write vào hai VM trừ khi storage/application được thiết kế rõ cho multi-attach và fencing.
- Không restore snapshot lên cùng địa chỉ dịch vụ trong khi instance cũ có thể vẫn ghi dữ liệu.
- Không xóa/recreate instance trước khi xác định dữ liệu local, ephemeral disk, identity và network dependency.
- Không đổi firewall/security group rộng cho toàn fleet để sửa một máy.

### 6.3. Fencing và split-brain

Với database, broker hoặc clustered service, một VM mất liên lạc không có nghĩa process đã dừng. Nếu node cũ vẫn chạy nhưng bị partition khỏi cluster, tạo một node thay thế cùng identity có thể gây split-brain hoặc ghi đồng thời.

Trước khi failover:

- Xác định node còn quyền ghi hay không.
- Dùng fencing mechanism được hệ thống hỗ trợ: revoke lease, power fence, storage reservation, cluster membership hoặc cloud instance isolation.
- Kiểm tra quorum và replication lag.
- Xác minh node cũ đã bị cô lập khỏi write path trước khi promote node thay thế.
- Ghi epoch/term/leader identity theo cơ chế của ứng dụng nếu có.

Không dùng “đã timeout” làm bằng chứng fencing. Với stateful workload, tuân theo runbook của database/cluster cụ thể.

## 7. Kiểm tra deployment agent và trạng thái release

Deployment agent là một lớp trung gian. Agent offline có thể khiến orchestrator không nhận được kết quả, trong khi application vẫn chạy. Agent online cũng không chứng minh artifact đã được kích hoạt thành công.

### 7.1. Các trạng thái cần lưu riêng

Một target inventory nên theo dõi tối thiểu:

| Trường | Ý nghĩa |
|---|---|
| Target ID | ID ổn định của VM/server, không chỉ hostname có thể đổi |
| Desired release | Release ID/artifact digest dự kiến |
| Observed release | Release ID/artifact digest được runtime xác nhận |
| Config revision | Cấu hình thực tế mà service đã nạp |
| Agent heartbeat | Thời điểm check-in gần nhất và agent version |
| Job state | Queued/running/succeeded/failed/timed out/unknown |
| OS/instance state | Power, boot và guest health |
| App health | Probe, load balancer và SLI |
| Traffic state | In service, draining, quarantined hoặc disabled |
| Verification time | Lúc xác minh cuối và nguồn bằng chứng |

Không ghi `deployed=true` nếu chỉ biết job đã được gửi. Tách `command accepted`, `job executed`, `process restarted`, `runtime version verified` và `application healthy`.

### 7.2. Phân biệt timeout với failure

Nếu agent không trả lời trong timeout, trạng thái đúng thường là `unknown` hoặc `timed_out`, không tự động là `failed` hay `succeeded`. Agent có thể mất mạng sau khi đã thực hiện một phần thao tác. Trước khi retry, cần kiểm tra idempotency và runtime state để tránh chạy lại migration, rotate key, delete directory hoặc restart không cần thiết.

### 7.3. Kiểm tra runtime version

Ưu tiên version metadata do process cung cấp, chẳng hạn:

- Release ID và image/package digest.
- Build/source commit.
- Config revision.
- Startup timestamp/process start time.
- Deployment campaign ID.

So sánh với orchestrator desired state và artifact registry. Không chỉ dựa vào file version text nếu file đó có thể được cập nhật trước khi process nạp binary mới.

### 7.4. Agent version và compatibility

Agent có thể mất khả năng tương thích với control plane sau một lần nâng cấp. Kiểm tra protocol/API version, certificate, token expiry, endpoint, proxy và policy. Duy trì kênh out-of-band để quản trị khi agent upgrade lỗi.

## 8. Xử lý fleet ở trạng thái triển khai không đồng nhất

Giả sử một release cập nhật 20 máy: 12 máy đã xác minh v2, 3 máy báo job timeout, 2 máy đang chạy v1 nhưng app vẫn healthy, 2 máy Pending do network và 1 máy không boot được. Không nên báo toàn bộ fleet đã thành công hoặc chạy lại cùng một lệnh trên cả 20 máy.

### 8.1. Dừng mở rộng blast radius

- Pause rollout và ngăn promotion sang batch/zone tiếp theo.
- Giữ target inventory tại thời điểm pause.
- Tắt auto-retry với thao tác chưa được chứng minh idempotent.
- Giữ các máy đã verified phục vụ nếu SLO và compatibility cho phép.
- Drain/quarantine máy unhealthy hoặc unknown khỏi load balancer.
- Xác định release/config/schema có thể chạy đồng thời hay không.

### 8.2. Chia nhóm theo observed state

| Nhóm | Trạng thái | Xử lý |
|---|---|---|
| Verified new | Đang chạy v2 và app health đạt | Giữ phục vụ, theo dõi metric và dependency |
| Verified old | Đang chạy v1, vẫn healthy | Giữ hoặc drain tùy compatibility/security và release policy |
| Partial/unknown | Job timeout, agent mất liên lạc, chưa biết process version | Quarantine nếu không chứng minh được health/version; xác minh runtime trước retry |
| Failed but reachable | Máy truy cập được nhưng install/startup lỗi | Giữ ngoài traffic, thu thập logs, sửa hoặc rollback theo runbook |
| Unreachable | Không quản trị được, runtime state chưa rõ | Không đánh dấu hoàn tất; dùng out-of-band, giữ traffic disabled nếu health không xác nhận |
| Fenced/rebuild candidate | OS/hardware/disk corruption hoặc state không an toàn | Chỉ rebuild/failover sau khi xác minh fencing và data recovery plan |

### 8.3. Xác định có thể chạy nhiều version cùng lúc không

Rolling deployment trên VM thường có giai đoạn v1 và v2 chạy song song. Điều này chỉ an toàn khi:

- API/message contract tương thích ngược trong khoảng rollout.
- Database schema hỗ trợ cả hai version.
- Session/cache format và encryption key tương thích.
- Shared file/config không bị ghi đè theo kiểu phá hủy.
- Job/worker không xử lý cùng một message hoặc schedule trùng lặp ngoài ý muốn.
- Load balancer có thể phân biệt health và version.

Nếu không tương thích, pause toàn bộ rollout và chọn maintenance/cutover hoặc migration theo expand-contract. Không ép fleet hội tụ bằng cách xóa ngay phiên bản cũ khi dữ liệu hoặc schema đã đổi.

### 8.4. Máy unreachable có thể vẫn đang nhận traffic

Một máy có thể mất SSH do port quản trị bị chặn nhưng vẫn nhận traffic từ load balancer. Trước khi kết luận unreachable đồng nghĩa out of service, kiểm tra backend health và request telemetry. Nếu không thể xác minh app health, chủ động drain/quarantine bằng control plane của load balancer theo policy và ghi lại thời điểm.

Không xóa target khỏi inventory: cần giữ ID, release mong muốn và trạng thái chưa xác minh để khi máy trở lại có thể reconcile đúng.

## 9. Drain, quarantine và khôi phục traffic

### 9.1. Drain trước khi sửa máy

Với stateless service, drain máy lỗi khỏi load balancer để ngừng request mới và cho request hiện tại hoàn tất trong giới hạn. Kiểm tra connection draining, sticky session, WebSocket/gRPC và background job. Một backend `unhealthy` theo probe có thể tự bị loại, nhưng cần xác nhận chính sách health check thực tế.

### 9.2. Quarantine

Quarantine nghĩa là máy không được tham gia traffic hoặc rollout cho tới khi đáp ứng điều kiện xác minh. Có thể dùng target group disable, maintenance flag, network isolation hoặc inventory state. Với stateful workload, quarantine phải phối hợp fencing và cluster membership; không cắt network tùy tiện nếu cluster cần quorum để phục hồi.

### 9.3. Điều kiện đưa máy trở lại

Chỉ rejoin khi:

- Instance/guest OS ổn định và không có boot/storage error.
- Network path và management agent được xác minh.
- Artifact digest/release ID và config revision đúng mục tiêu.
- Secret/certificate còn hợp lệ và không bị revoke.
- Database/schema/message contract tương thích.
- Application readiness, synthetic test và business SLI đạt.
- Máy không còn bị fencing/quarantine theo trạng thái control plane.
- Health check/load balancer đã cập nhật đúng target.

Không chỉ bật lại instance rồi tự động cho nhận traffic. Dùng một bước admission/rejoin có kiểm soát.

## 10. Chọn rollback, roll-forward hay rebuild

### 10.1. Rollback application

Rollback về artifact trước nếu:

- Phiên bản trước vẫn tương thích schema/data/config hiện tại.
- Artifact và config cũ còn được giữ và xác minh nguồn.
- Secret/certificate cũ chưa bị revoke hoặc compromise.
- Side effect của version mới có thể được xử lý.
- Tất cả máy được rollback có thể được điều phối và xác minh.

Nếu một số máy unreachable, đừng ghi nhận rollback hoàn tất trên toàn fleet. Đánh dấu chúng unknown/quarantined và reconcile khi kết nối trở lại.

### 10.2. Roll-forward

Roll-forward phù hợp khi phiên bản cũ không còn tương thích với schema hoặc dữ liệu mới, hoặc khi sửa lỗi bằng release mới ít rủi ro hơn việc đảo ngược. Cần kiểm tra binary mới có tương thích với máy đã cập nhật và máy còn ở version cũ trong thời gian chuyển tiếp.

### 10.3. Rebuild VM

Rebuild khi OS/image bị hỏng, drift nghiêm trọng hoặc không thể phục hồi đáng tin cậy. Trước khi thay instance:

- Xác định disk nào ephemeral và disk nào chứa dữ liệu cần giữ.
- Lưu log/forensic evidence nếu cần điều tra.
- Xác minh instance cũ đã dừng hoặc bị fencing.
- Bảo toàn identity, DNS, IP, IAM role, certificates và attached storage theo policy.
- Tạo từ image đã được kiểm chứng và cấu hình declarative.
- Restore/mount data theo runbook.
- Đăng ký target mới và xác minh release trước khi nhận traffic.

Rebuild VM không thay thế database restore. Snapshot VM cũng không nhất thiết là backup ứng dụng nhất quán; dữ liệu database cần backup/PITR và kiểm tra khả năng phục hồi riêng.

### 10.4. Ma trận quyết định

| Bằng chứng | Hướng xử lý ưu tiên | Điều kiện |
|---|---|---|
| App lỗi sau release, OS và agent khỏe | Rollback hoặc roll-forward | Đã xác minh compatibility và side effects |
| Agent offline nhưng app healthy/version đúng | Khôi phục agent sau khi giữ service an toàn | Có out-of-band access và agent trust hợp lệ |
| Network policy chặn cổng quản trị | Sửa rule đúng scope | Xác nhận app path và return route; review security |
| OS boot/disk corruption | Rescue/rebuild | Data preserved, old writer fenced |
| Instance state unknown, có thể còn ghi | Fencing trước failover | Quorum/storage policy được tuân thủ |
| Secret/certificate compromise | Rotate/revoke và roll-forward nếu cần | Không rollback về credential bị lộ |
| Schema không tương thích version cũ | Roll-forward/compatibility migration | Có plan cho toàn bộ mixed fleet |

## 11. Runbook sự cố: VM không liên lạc được trong rollout

Runbook mẫu cho on-call/release owner. Điều chỉnh theo cloud, hypervisor, OS và service thực tế.

### 11.1. Containment

1. Ghi incident ID, release ID, target ID, thời điểm và người điều phối.
2. Pause rollout; chặn promotion tới batch tiếp theo.
3. Xác định target bị ảnh hưởng và trạng thái traffic hiện tại.
4. Drain/quarantine target không chứng minh được app health.
5. Giữ lại deployment job/log/agent heartbeat và provider operation history.
6. Nếu stateful, xác định fencing/quorum trước mọi thao tác stop/start/failover.

### 11.2. Triage theo lớp

1. Kiểm tra instance/power/host health và scheduled event.
2. Kiểm tra DNS, route, security policy, firewall và TCP port từ đúng vantage point.
3. Kiểm tra load balancer backend health và application telemetry.
4. Dùng serial/console/rescue để kiểm tra guest OS nếu cần.
5. Kiểm tra disk, memory, CPU, boot log, OS service và clock.
6. Kiểm tra deployment agent, heartbeat, job state và credential expiry.
7. Đọc runtime release/config metadata và so với desired state.

### 11.3. Quyết định phục hồi

- **Network-only:** sửa đúng route/rule, kiểm tra hai chiều, xác nhận không mở rộng quyền quá mức.
- **Agent-only:** khôi phục agent qua kênh an toàn; xác minh job/runtime state trước khi retry.
- **Application failure:** giữ máy ngoài traffic, rollback/roll-forward theo compatibility.
- **OS failure:** dùng console/rescue, bảo toàn dữ liệu và quyết định rebuild.
- **Stateful unknown:** fence trước khi promote node thay thế hoặc attach volume.

### 11.4. Verification và đóng sự cố

1. Kiểm tra guest OS, network và agent heartbeat.
2. Xác minh release ID/artifact digest/config revision tại runtime.
3. Kiểm tra application readiness và synthetic transaction.
4. Kiểm tra load balancer backend và traffic distribution.
5. Theo dõi error/latency, queue lag, database connection và business outcome.
6. Chỉ đưa target trở lại fleet sau admission/rejoin gate.
7. Đối chiếu inventory: target verified, failed, unknown và quarantined.
8. Ghi root cause, timeline, action, evidence và follow-up.

## 12. Ví dụ: fleet có nhiều version sau khi agent mất kết nối

Một release `orders-api-v18` triển khai tới 30 VM theo batch 5. Sau batch thứ ba, 10 máy đã xác minh v18, 5 máy chạy v17 và healthy, 5 máy agent timeout, 5 máy báo startup failure, 5 máy chưa nhận lệnh. Cùng lúc, dashboard orchestrator chỉ hiển thị `Deploying`.

Quy trình xử lý:

1. Pause release để không đưa thêm target vào trạng thái không đồng nhất.
2. Đối chiếu target inventory theo VM ID, không chỉ hostname.
3. Kiểm tra app health/load balancer của 10 máy v18 và 5 máy v17.
4. Drain 5 máy startup failure; thu thập service logs và disk/CPU evidence.
5. Với 5 máy agent timeout, kiểm tra SSH/console và runtime version. Nếu v18 đã chạy và app healthy, ghi nhận verified sau khi agent được phục hồi; nếu chưa rõ, giữ unknown/quarantine.
6. Với 5 máy chưa nhận lệnh, giữ v17 nếu v17 còn tương thích và policy cho phép.
7. Kiểm tra schema/message compatibility giữa v17 và v18. Nếu tương thích, có thể phục hồi theo batch nhỏ; nếu không, chọn migration/cutover có kiểm soát.
8. Sửa nguyên nhân agent/startup, thử trên một máy canary.
9. Tiếp tục rollout theo batch khi health gate đạt; hoặc rollback v18 nếu có lỗi release và compatibility cho phép.
10. Sau cùng, đối chiếu cả 30 target: release, config, agent, OS, app health và traffic state.

Không kết luận deployment thành công chỉ vì 10 máy v18 khỏe hoặc pipeline kết thúc. Trạng thái fleet chỉ hoàn tất khi tất cả target nằm trong một trạng thái được chấp nhận và có bằng chứng rõ ràng; target unknown phải được xử lý hoặc ghi nhận ngoại lệ có owner.

## 13. Observability và inventory cho fleet

### 13.1. Heartbeat không thay thế health

Agent heartbeat nên chứa target ID, agent version, timestamp, last job ID và trạng thái kết nối. Nhưng heartbeat chỉ cho biết agent có thể gửi tín hiệu; app health cần được thu thập riêng từ load balancer, process hoặc synthetic test.

### 13.2. Telemetry tối thiểu

- Số target theo desired/observed release.
- Tỷ lệ `verified`, `failed`, `unknown`, `quarantined`.
- Agent heartbeat age và job timeout rate.
- OS boot failure, reboot count, disk pressure và resource saturation.
- Backend health và traffic share theo version/zone.
- Application error rate, latency, throughput và business success.
- Deployment batch duration và thời gian phục hồi target.
- Release/config revision và change correlation.

### 13.3. Cardinality và dữ liệu nhạy cảm

Không đưa mọi target ID/hostname vào metric label nếu fleet lớn, vì cardinality cao có thể làm hệ thống monitoring quá tải. Dùng aggregate metric cho dashboard; truy vấn chi tiết bằng inventory/log/tracing có quyền truy cập. Không ghi private key, token, password, full environment hoặc secret value trong log agent.

### 13.4. Alert có hành động

Alert nên nêu scope và hành động rõ:

- Tỷ lệ agent heartbeat stale vượt ngưỡng theo zone.
- Nhiều target cùng subnet mất SSH/RDP.
- Deployment batch có target `unknown` quá thời hạn.
- Backend healthy count xuống dưới capacity tối thiểu.
- Fleet đang có version mix ngoài compatibility window.
- VM không boot hoặc disk pressure vượt ngưỡng.

Tránh alert chỉ ghi “server down” mà không nêu target, source, port, last-known-good và release correlation.

## 14. Phòng ngừa sự cố tái diễn

### 14.1. Out-of-band access luôn sẵn sàng

- Duy trì serial/console hoặc rescue path theo nền tảng.
- Kiểm thử quyền truy cập và quy trình break-glass định kỳ.
- Có bastion/VPN và quản lý certificate/SSH key có vòng đời rõ.
- Lưu boot diagnostics và provider operation log đủ lâu.

### 14.2. Agent và OS baseline

- Pin và kiểm tra agent version tương thích control plane.
- Theo dõi heartbeat, certificate expiry và outbound dependency.
- Test upgrade agent trên canary trước fleet.
- Duy trì disk/log headroom và patch window.
- Kiểm tra cloud-init/configuration script có idempotency.
- Quản lý image, driver và kernel update bằng staged rollout.

### 14.3. Release control

- Triển khai theo batch/zone và giới hạn blast radius.
- Có preflight network, disk, OS, agent và application check.
- Pin artifact digest và config revision.
- Tách job accepted, job executed, runtime verified và app healthy.
- Có timeout policy phân biệt transient, failed và unknown.
- Dừng rollout tự động khi tỷ lệ unknown/failure vượt ngưỡng.
- Giữ release trước và compatibility window đủ cho rollback.

### 14.4. Data protection

- Backup database bằng cơ chế application-consistent/PITR phù hợp.
- Kiểm thử restore, không chỉ kiểm tra backup job thành công.
- Có fencing cho stateful failover.
- Phân biệt ephemeral disk và persistent data disk.
- Không dùng VM snapshot như bằng chứng duy nhất về khả năng phục hồi database.

## 15. Bài thực hành: điều tra một fleet không đồng nhất

Thực hiện trên lab cloud/hypervisor hoặc tập máy ảo giả lập. Không thao tác production. Chuẩn bị tối thiểu 4 VM/target có quyền quản trị riêng.

1. **Baseline.** Ghi VM ID, IP, zone, OS, agent version, app version và health state.
2. **Network failure.** Chặn có kiểm soát một cổng quản trị từ subnet lab; kiểm tra ping, TCP probe, app port và load balancer backend.
3. **Agent failure.** Dừng deployment agent trên một VM nhưng giữ application chạy; quan sát sự khác nhau giữa heartbeat và app health.
4. **Application failure.** Làm service không listen hoặc readiness fail trên một VM; giữ OS/agent reachable.
5. **OS/resource failure.** Làm đầy filesystem thử nghiệm hoặc giới hạn resource trong lab; đọc log và phân loại nguyên nhân.
6. **Partial release.** Triển khai v2 cho một phần target; cố ý để một target unknown và một target startup failure.
7. **Containment.** Pause rollout, drain/quarantine target không verified và giữ inventory.
8. **Triage.** Thu thập control-plane, network, OS, agent và application evidence theo từng target.
9. **Recovery.** Sửa network/agent/app hoặc rebuild target lab; xác minh runtime release/config.
10. **Rejoin.** Đưa từng target trở lại load balancer sau health/admission gate.
11. **Reconcile.** Đối chiếu desired release với observed release cho mọi target.
12. **Report.** Viết timeline, nguyên nhân, bằng chứng, quyết định rollback/roll-forward/rebuild và kết quả SLI.

Bảng ghi nhận:

| Target ID | VM/OS state | Network/port | Agent heartbeat | Observed release | App health | Traffic state | Action/evidence |
|---|---|---|---|---|---|---|---|
| vm-a | … | … | … | … | … | … | … |
| vm-b | … | … | … | … | … | … | … |
| vm-c | … | … | … | … | … | … | … |
| vm-d | … | … | … | … | … | … | … |

**Tiêu chí hoàn thành:** người học phân biệt được ít nhất bốn kiểu lỗi khác nhau dù cùng biểu hiện “không liên lạc được”; xác định target đã deploy/unknown bằng runtime evidence; ngăn target unhealthy nhận traffic; phục hồi agent/OS/app theo đúng lớp; và đưa fleet về trạng thái được chấp nhận mà không làm mất dữ liệu hoặc tạo split-brain.

## 16. Checklist khi VM mất liên lạc hoặc rollout không đồng nhất

- [ ] Xác định incident ID, target ID, release ID, scope và timeline.
- [ ] Kiểm tra power/instance state, host health và provider operation.
- [ ] Kiểm tra DNS, route hai chiều, firewall/security policy và TCP port từ đúng network vantage point.
- [ ] Không dùng ping làm health check duy nhất.
- [ ] Kiểm tra load balancer/backend health và application SLI riêng.
- [ ] Dùng serial/console/rescue khi SSH/RDP không hoạt động.
- [ ] Thu thập boot, OS, disk, memory, CPU và clock evidence.
- [ ] Kiểm tra deployment agent heartbeat/job state và credential/certificate.
- [ ] Xác minh runtime artifact digest, release ID và config revision.
- [ ] Pause rollout khi blast radius hoặc trạng thái target chưa rõ.
- [ ] Drain/quarantine target unhealthy/unknown theo policy.
- [ ] Xác định compatibility giữa các version, schema, message và secret.
- [ ] Fencing node cũ trước failover/attach storage cho stateful workload.
- [ ] Chọn rollback, roll-forward hoặc rebuild dựa trên bằng chứng.
- [ ] Không retry thao tác không idempotent khi chưa xác minh trạng thái thực tế.
- [ ] Chỉ rejoin sau khi OS, agent, release và application health được xác nhận.
- [ ] Đối chiếu inventory và lưu audit/evidence trước khi đóng incident.

**Nguyên tắc vận hành:** trạng thái `Running`, heartbeat của agent, kết nối SSH/RDP và health của ứng dụng là những tín hiệu khác nhau. Khi fleet ở nhiều phiên bản hoặc một số máy mất liên lạc, hãy pause rollout, phân loại từng target, giữ máy không xác minh được ngoài traffic, bảo vệ stateful data bằng fencing và chỉ đánh dấu hoàn tất khi runtime release cùng application health đã được kiểm chứng.
