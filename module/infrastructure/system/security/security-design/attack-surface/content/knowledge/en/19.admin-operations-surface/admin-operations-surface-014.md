# Remote command interface

Remote command interface là giao diện cho phép quản trị viên hoặc automation gửi lệnh tới máy chủ, container, cluster, thiết bị mạng hoặc tài nguyên cloud từ xa. Các kênh thường gặp gồm SSH, RDP, WinRM/PowerShell Remoting, Kubernetes exec, cloud session manager, bastion host và agent quản trị. Những giao diện này hỗ trợ vận hành, xử lý sự cố và triển khai thay đổi, nhưng cũng có thể cung cấp quyền thực thi mã trực tiếp trên tài sản quan trọng.

**Remote command interface** là cơ chế xác thực, ủy quyền, truyền và thực thi lệnh trên một hệ thống ở xa. Nó bao gồm điểm vào mạng, giao thức, danh tính người dùng hoặc workload, policy quyền, phiên làm việc, command runner, truyền tệp, logging và hệ thống phê duyệt.

Nếu một remote command interface bị lộ credential hoặc cấp quyền quá rộng, attacker có thể thực thi lệnh, đọc secret, thay đổi cấu hình, cài persistence, di chuyển ngang hoặc tác động tới nhiều máy. Một tài khoản vận hành có quyền truy cập hàng trăm máy có thể tạo blast radius lớn hơn nhiều so với một endpoint ứng dụng thông thường.

Thiết kế an toàn cần biết ai được kết nối, từ đâu, tới tài sản nào, trong thời gian bao lâu, được chạy loại lệnh gì và hoạt động được ghi nhận ra sao. Remote access phải gắn với danh tính cá nhân hoặc workload riêng, quyền tối thiểu, xác thực mạnh, phê duyệt khi cần, mạng quản trị có kiểm soát và audit có thể truy vết.

## 1. Remote command interface trong attack surface

Remote command interface tạo một đường quản trị trực tiếp vào hệ thống. Khác với API nghiệp vụ, một shell hoặc command endpoint có thể cho phép người dùng thực hiện nhiều hành động tùy ý trong phạm vi quyền của tài khoản.

Các thành phần thường có:

- **Entry point:** SSH daemon, RDP gateway, WinRM listener, Kubernetes API, cloud session service hoặc bastion.
- **Identity provider:** SSO, directory, certificate authority, workload identity hoặc cloud IAM.
- **Authorization policy:** nhóm quản trị, role, sudoers, JEA endpoint, RBAC hoặc session policy.
- **Session broker:** bastion, privileged access management (PAM), remote access gateway hoặc cloud control plane.
- **Command execution:** shell, PowerShell, exec API, remote script runner hoặc agent.
- **File transfer:** SCP, SFTP, RDP drive redirection, clipboard, object storage hoặc artifact repository.
- **Audit:** authentication log, session metadata, command log, session recording và cloud audit.
- **Target:** server, database host, node, container, network appliance hoặc cloud resource.

Mỗi thành phần có thể trở thành điểm vào hoặc điểm kiểm soát. Bảo vệ SSH nhưng để bastion có quyền quản trị rộng và không có audit vẫn tạo ra rủi ro đáng kể.

### 1.1. Các loại giao diện phổ biến

| Giao diện | Mục đích | Rủi ro cần xem xét |
|---|---|---|
| SSH | Shell và file transfer trên Unix/Linux | Private key bị lộ, root login, agent forwarding, port forwarding |
| RDP | Desktop từ xa trên Windows | Credential theft, clipboard/drive redirection, session hijack |
| WinRM / PowerShell Remoting | Quản trị Windows và chạy script | Quyền endpoint quá rộng, delegation và credential exposure |
| Kubernetes exec | Mở shell hoặc chạy lệnh trong container | Đọc token/secret, truy cập workload, leo thang qua service account |
| Cloud session manager | Kết nối tới VM qua control plane | IAM role quá rộng, session logging thiếu, quyền target không giới hạn |
| Bastion / jump host | Điểm trung gian vào mạng quản trị | Compromise bastion tạo đường tới nhiều tài sản |
| Remote agent / orchestration | Chạy lệnh hàng loạt | Agent credential, script supply chain và blast radius |
| Network appliance CLI | Quản trị router, firewall, switch | Thay đổi routing, ACL hoặc cấu hình bảo mật |

### 1.2. Phân biệt interactive và non-interactive

Interactive session cho phép người vận hành nhập lệnh theo thời gian thực. Non-interactive execution chạy một lệnh hoặc script qua API, pipeline hoặc orchestration.

Interactive session cần kiểm soát đăng nhập, idle timeout, session recording và quyền terminal. Non-interactive execution cần kiểm soát source code, script approval, identity của runner, tham số, output, retry và quyền target.

Không nên coi automation là an toàn hơn chỉ vì không có người gõ lệnh. Một pipeline bị xâm phạm có thể chạy lệnh trên hàng trăm máy với tốc độ cao.

## 2. Trust boundary và luồng quản trị

Một luồng remote access thường đi qua nhiều hệ thống:

~~~mermaid
flowchart LR
  operator["Operator / automation"] --> idp["Identity provider + MFA"]
  idp --> access["Access gateway / bastion"]
  access --> policy["Authorization + approval"]
  policy --> session["Session broker"]
  session --> target["Target host / cluster / device"]
  target --> audit["Central audit and recording"]
  session --> audit
  policy --> deny["Deny / expire"]
~~~

Ở mỗi ranh giới cần xác định:

- Ai xác thực danh tính?
- Ai quyết định quyền truy cập target?
- Credential nào được chuyển tiếp?
- Ai có thể sửa policy hoặc cấu hình gateway?
- Session có thể truy cập tài sản nào khác?
- Log được gửi tới đâu và ai có quyền xóa?
- Có đường truy cập trực tiếp bỏ qua bastion hoặc gateway không?

### 2.1. Không tin mạng nội bộ mặc định

Một máy nằm trong private subnet không tự động là đáng tin cậy. Workload có thể bị xâm phạm, VPN endpoint có thể bị chiếm quyền và một máy quản trị có thể trở thành điểm pivot. Dùng identity, device posture, network segmentation và policy theo target thay vì chỉ dựa vào địa chỉ IP nội bộ.

### 2.2. Tách control plane và data plane

Control plane quản lý identity, policy, approval, session broker và audit. Data plane là đường kết nối tới target và lệnh được thực thi. Nếu cùng một credential hoặc cùng một host vừa quản lý policy vừa thực thi lệnh, compromise một thành phần có thể ảnh hưởng cả hai lớp.

Tách quyền quản trị gateway, identity provider, logging và target. Bảo vệ control plane bằng MFA, role riêng và quy trình thay đổi có kiểm soát.

### 2.3. Tránh đường truy cập bypass

Nếu chính sách yêu cầu mọi kết nối đi qua bastion nhưng SSH/RDP vẫn mở trực tiếp từ nhiều subnet, attacker có thể bỏ qua audit và approval. Dùng firewall/security group, host firewall và network policy để chỉ cho phép đường truy cập đã phê duyệt.

Kiểm tra cả IPv4, IPv6, private interface, public interface, alternate port và management agent endpoint.

## 3. Authentication và danh tính quản trị

Remote command interface có thể cấp quyền rất cao nên danh tính phải được xác minh mạnh và có thể truy vết tới một cá nhân hoặc workload cụ thể.

### 3.1. Ưu tiên danh tính cá nhân

Không dùng tài khoản quản trị dùng chung cho nhiều người. Tài khoản cá nhân giúp gắn hoạt động với người thực hiện, hỗ trợ thu hồi quyền và điều tra sự cố.

Với automation, tạo service identity riêng cho từng pipeline hoặc nhiệm vụ. Không dùng tài khoản cá nhân của nhân viên làm credential dài hạn cho script.

### 3.2. MFA và xác thực chống phishing

Với truy cập quản trị, ưu tiên MFA chống phishing như security key hoặc passkey khi hệ thống hỗ trợ. MFA dựa trên OTP vẫn tốt hơn chỉ dùng password nhưng có thể dễ bị phishing hoặc relay hơn.

Yêu cầu re-authentication cho hành động nhạy cảm như cấp quyền mới, mở phiên root, truy cập production hoặc thay đổi policy.

### 3.3. SSH key và certificate

SSH public key xác định credential được phép đăng nhập; private key phải được bảo vệ ở endpoint người dùng hoặc HSM/agent phù hợp. SSH certificate do CA tin cậy phát hành có thể có principal, thời hạn và policy, giúp giảm nhu cầu quản lý authorized_keys tĩnh.

Nên:

- Dùng key/certificate riêng cho từng người hoặc workload.
- Đặt passphrase và bảo vệ private key.
- Dùng certificate ngắn hạn nếu hạ tầng hỗ trợ.
- Thu hồi key/certificate khi mất thiết bị hoặc thay đổi nhân sự.
- Không gửi private key qua chat, email hoặc repository.
- Không chia sẻ cùng một private key cho nhiều host hoặc người dùng.

### 3.4. Host key verification

Client cần xác minh host key để tránh kết nối tới máy chủ giả mạo. Quản lý known_hosts hoặc SSH host certificates qua nguồn tin cậy; không tắt host key checking trong production chỉ để tránh lỗi kết nối.

Khi host key thay đổi, xác minh thay đổi qua kênh quản trị độc lập trước khi cập nhật trust. Cảnh báo host key mismatch không nên bị bỏ qua tự động.

### 3.5. Credential delegation

Agent forwarding, credential delegation hoặc token forwarding có thể cho phép target sử dụng credential của operator để truy cập hệ thống khác. Chỉ bật khi cần, giới hạn theo host và thời gian, và ưu tiên cấp credential ngắn hạn cho đúng mục đích.

Không để credential của operator có thể được dùng từ mọi host mà họ đăng nhập.

## 4. Authorization và quyền thực thi lệnh

Xác thực cho biết ai đang kết nối; authorization quyết định họ được làm gì trên target. Quyền mở shell thường rộng hơn quyền thực hiện một thao tác vận hành cụ thể.

### 4.1. Least privilege

Tách quyền theo:

- Môi trường: development, staging và production.
- Vai trò: viewer, operator, deployer, database operator và security administrator.
- Nhóm tài sản: application host, database host, cluster node và network device.
- Nhiệm vụ: xem trạng thái, restart service, rotate certificate hoặc triển khai release.
- Thời gian: quyền thường trực hoặc quyền just-in-time.

Không cấp root, local administrator hoặc cluster-admin chỉ vì người dùng cần restart một service.

### 4.2. Command allowlist

Với tác vụ lặp lại, ưu tiên cung cấp command hoặc workflow được định nghĩa sẵn thay vì shell tùy ý. Mỗi action cần có:

- Tên action và mô tả nghiệp vụ.
- Target được phép.
- Tham số có kiểu và giới hạn rõ.
- Kiểm tra trạng thái trước và sau.
- Quyền cần thiết.
- Timeout và giới hạn tài nguyên.
- Audit event và kết quả.

Allowlist cần kiểm tra cả tham số, đường dẫn, tên service và target. Một lệnh được phép nhưng nhận tham số tùy ý vẫn có thể trở thành đường thực thi lệnh khác.

### 4.3. Sudo và privilege elevation

Trên Linux, sudoers có thể giới hạn user chạy một số chương trình bằng quyền cao hơn. Cấu hình cần dùng đường dẫn tuyệt đối, command argument policy phù hợp, không cho phép chỉnh sửa file hoặc shell tùy ý nếu mục tiêu chỉ là một tác vụ hẹp.

Một số chương trình như editor, pager, interpreter hoặc package manager có thể mở shell hoặc thực thi command phụ. Vì vậy, chỉ allowlist tên binary mà không xem xét hành vi và tham số có thể không giới hạn được quyền thực tế.

### 4.4. Windows JEA và constrained endpoints

PowerShell Just Enough Administration (JEA) cho phép tạo endpoint chỉ phơi bày một tập command/function được kiểm soát. Dùng role capability và virtual account/group phù hợp; tránh cấp full administrator cho mọi người cần chạy một vài thao tác.

Kiểm tra command có thể gọi chương trình khác, truy cập file hoặc thay đổi cấu hình ngoài dự kiến không. Endpoint cần được test bằng đúng identity và role thực tế.

### 4.5. Kubernetes RBAC

Quyền pods/exec, pods/attach, pods/portforward và ephemeralcontainers có thể cho phép tương tác trực tiếp với workload. Quyền tạo hoặc sửa Pod/Deployment cũng có thể cho phép chọn ServiceAccount và image khác.

Không cấp quyền exec rộng cho mọi namespace. Tách quyền đọc log, restart workload, exec vào container và quản trị cluster. Dùng admission policy để giới hạn workload nhạy cảm.

## 5. Network exposure và access gateway

Remote command service không nên được mở rộng ra Internet nếu không có nhu cầu và biện pháp kiểm soát phù hợp.

### 5.1. Bastion và jump host

Bastion tạo điểm vào được kiểm soát để operator truy cập mạng quản trị. Bastion cần:

- Nằm trong subnet quản trị được phân đoạn.
- Chỉ nhận kết nối từ nguồn đã được phê duyệt.
- Dùng identity riêng và MFA.
- Không lưu private key hoặc credential lâu dài không cần thiết.
- Không chạy ứng dụng nghiệp vụ không liên quan.
- Được harden, cập nhật và giám sát.
- Ghi session metadata và audit tập trung.
- Không cho phép pivot tùy ý sang mọi subnet.

Bastion là tài sản đặc quyền. Nếu bastion bị xâm phạm, attacker có thể có đường tới nhiều target; do đó cần quản trị như một control plane nhạy cảm.

### 5.2. VPN và Zero Trust Network Access

VPN hoặc ZTNA có thể cung cấp kết nối từ xa, nhưng kết nối vào mạng không đồng nghĩa được quyền quản trị mọi máy. Tiếp tục áp dụng identity, device posture, MFA và authorization theo target.

Không dùng một VPN group duy nhất có quyền SSH/RDP tới toàn bộ production.

### 5.3. Private endpoint và firewall

Chỉ mở port quản trị từ gateway hoặc subnet quản trị. Dùng host firewall và network ACL để hạn chế đường đi. Kiểm tra cả rule inbound và outbound, vì remote command session có thể được dùng để truy cập dịch vụ nội bộ hoặc tải công cụ từ Internet.

### 5.4. Source IP không phải identity

Địa chỉ IP có thể thay đổi, bị chia sẻ qua NAT hoặc bị giả mạo trong một số lớp mạng. Dùng IP làm điều kiện phụ trợ, không dùng làm bằng chứng danh tính hay quyền.

## 6. SSH hardening

SSH cung cấp shell và file transfer, vì vậy cần bảo vệ cả authentication, session và các tính năng mở rộng.

### 6.1. Cấu hình cơ bản

Ví dụ định hướng cho OpenSSH server:

~~~text
PermitRootLogin no
PubkeyAuthentication yes
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitEmptyPasswords no
X11Forwarding no
AllowAgentForwarding no
AllowTcpForwarding no
PermitTunnel no
MaxAuthTries 4
LoginGraceTime 30
ClientAliveInterval 300
ClientAliveCountMax 2
~~~

Đây là ví dụ cần điều chỉnh theo hệ điều hành, phiên bản OpenSSH, phương thức MFA/certificate và yêu cầu vận hành. Không tắt password hoặc keyboard-interactive nếu hệ thống chưa có phương thức thay thế đã kiểm thử; thay đổi authentication có thể khóa người quản trị khỏi máy. Kiểm tra cú pháp và thử trong môi trường staging trước khi triển khai diện rộng.

### 6.2. Giới hạn user và group

Dùng AllowUsers, AllowGroups hoặc Match block khi phù hợp để giới hạn nhóm được phép kết nối. Không cấp login cho service account không cần shell. Tách tài khoản vận hành và tài khoản chạy ứng dụng.

### 6.3. Forwarding và tunneling

Agent forwarding, TCP forwarding, X11 forwarding và tunnel có thể mở đường truy cập dịch vụ nội bộ hoặc sử dụng credential từ target. Tắt mặc định; chỉ bật cho nhóm và host cụ thể khi có use case được phê duyệt.

### 6.4. Authorized keys

Kiểm soát quyền file và owner của authorized_keys. Nếu cần, dùng key options để giới hạn source, command, forwarding và PTY theo use case. Tránh quản lý key bằng cách copy thủ công không có inventory hoặc expiry.

### 6.5. SSH host certificate

Host certificate do CA quản lý giúp client xác minh máy chủ theo principal thay vì duy trì danh sách host key tĩnh. Bảo vệ CA signing key, giới hạn principal, rotation và audit việc phát hành certificate.

## 7. RDP và Windows remote administration

RDP cung cấp desktop tương tác và có thể chuyển clipboard, drive, printer hoặc thiết bị giữa client và server. Các tính năng này tạo thêm đường dữ liệu hai chiều.

### 7.1. Network Level Authentication

Bật Network Level Authentication khi hệ điều hành và client hỗ trợ. NLA yêu cầu xác thực trước khi tạo desktop session, giúp giảm một số rủi ro từ kết nối chưa xác thực. NLA không thay thế MFA, patching hoặc authorization.

### 7.2. Giới hạn nhóm truy cập

Chỉ thành viên Remote Desktop Users hoặc nhóm được phê duyệt mới được đăng nhập. Local Administrators không nên là nhóm mặc định cho mọi operator.

### 7.3. Clipboard và drive redirection

Tắt hoặc giới hạn clipboard, drive, printer, USB và device redirection nếu nghiệp vụ không cần. Những kênh này có thể đưa dữ liệu ra khỏi server hoặc đưa file không tin cậy vào môi trường quản trị.

### 7.4. Session policy

Đặt idle timeout, session limit, reconnect policy và giới hạn concurrent sessions. Khi operator rời nhiệm vụ, session cần bị disconnect/logoff theo policy thay vì tồn tại vô thời hạn.

### 7.5. Remote PowerShell

Dùng PowerShell Remoting qua kênh bảo mật, xác thực server và client phù hợp. Ưu tiên JEA endpoint, giới hạn module và command, tắt delegation không cần thiết và audit script execution.

## 8. Kubernetes exec và container administration

Kubernetes exec cho phép chạy lệnh trong container đang chạy. Nó hữu ích khi chẩn đoán nhưng có thể cho phép đọc file, token, environment variable và dữ liệu mà container truy cập được.

### 8.1. Quyền nhạy cảm

Rà soát riêng các quyền:

- pods/exec và pods/attach.
- pods/portforward.
- pods/ephemeralcontainers.
- get/list secrets.
- create/patch deployments, jobs và daemonsets.
- serviceaccounts/token.
- impersonate, bind và escalate.

Một principal có quyền tạo Pod trong namespace nhạy cảm có thể chọn ServiceAccount đặc quyền nếu admission policy không ngăn chặn. Vì vậy, kiểm soát exec cần đi cùng kiểm soát workload creation và RBAC.

### 8.2. Debug container

Ưu tiên ephemeral debug container có image được phê duyệt, thời hạn ngắn và audit thay vì thêm công cụ vĩnh viễn vào production image. Giới hạn ai được thêm ephemeral container và không cấp host access nếu không cần.

### 8.3. Audit Kubernetes

Ghi actor, verb, resource, namespace, Pod, container và thời điểm của exec/attach/portforward. Tránh ghi nội dung secret hoặc command output nhạy cảm nếu không có kiểm soát. Kết hợp audit với workload owner và change ticket để điều tra.

## 9. Cloud session manager và remote command service

Cloud provider có thể cung cấp session manager, serial console, run-command hoặc agent để quản trị VM mà không cần mở SSH/RDP công khai.

Mô hình này giảm một số điểm vào mạng nhưng tạo dependency vào cloud IAM, control plane, agent và logging service.

Rà soát:

- Principal nào được start session hoặc run command?
- Có giới hạn theo account, subscription/project, tag, resource ID và environment không?
- Có thể truy cập metadata hoặc instance credential không?
- Ai được sửa document/script được chạy?
- Session có được log tới storage riêng tư và được bảo vệ không?
- Agent có được cập nhật và xác thực với control plane không?
- Có thể dùng command service để chạy lệnh trên hàng loạt target không?
- Có đường fallback trực tiếp qua SSH/RDP không?

Không cấp quyền run-command trên toàn bộ fleet cho một developer role chỉ để tiện debug. Tách quyền session interactive, command execution, file transfer và quản trị agent.

## 10. Just-in-time access và approval

Quyền quản trị thường trực làm tăng thời gian attacker có thể sử dụng credential bị lộ. Just-in-time (JIT) access cấp quyền trong khoảng thời gian và phạm vi cụ thể.

### 10.1. Quy trình JIT

Một yêu cầu có thể gồm:

1. Người vận hành chọn target và nhiệm vụ.
2. Hệ thống xác minh identity, MFA và device posture.
3. Người yêu cầu cung cấp lý do, ticket hoặc incident ID.
4. Policy xác định role, command scope và thời hạn.
5. Người phê duyệt xác nhận nếu yêu cầu nhạy cảm.
6. Hệ thống cấp credential hoặc session ngắn hạn.
7. Session được audit và có thể ghi hình theo policy.
8. Quyền tự hết hạn và credential được thu hồi.

### 10.2. Approval theo rủi ro

Không cần approval thủ công cho mọi thao tác đọc trạng thái. Nhưng truy cập production, thay đổi firewall, xóa dữ liệu, sửa IAM hoặc chạy command hàng loạt có thể cần approval kép hoặc change window.

Approval phải gắn với target, action, người thực hiện và thời gian cụ thể. Không dùng một ticket chung làm quyền không giới hạn cho nhiều thao tác.

### 10.3. Break-glass access

Break-glass dành cho tình huống khẩn cấp khi quy trình thường không khả dụng. Cần credential được bảo vệ, người chịu trách nhiệm, alert tức thời, audit đầy đủ, thời hạn ngắn và review sau sự kiện.

Không dùng break-glass cho công việc thường ngày. Kiểm thử định kỳ để bảo đảm hoạt động khi cần, đồng thời kiểm tra việc thu hồi và thay credential sau khi sử dụng.

## 11. Session lifecycle và quản lý phiên

Một session remote có thể tồn tại lâu hơn nhu cầu ban đầu hoặc giữ quyền sau khi user bị thu hồi.

### 11.1. Session controls

- Idle timeout và maximum session duration.
- Giới hạn concurrent session.
- Re-authentication khi elevation hoặc action nhạy cảm.
- Thu hồi session khi user bị disable hoặc role bị thu hồi.
- Chấm dứt session khi target hoặc gateway có dấu hiệu compromise.
- Gắn session ID với user, target, approval và ticket.
- Không cho phép session tự nâng quyền mà không có policy.

### 11.2. Session recording

Recording có thể hỗ trợ điều tra nhưng chứa dữ liệu nhạy cảm. Đặt access control, encryption, retention và audit cho bản ghi. Thông báo và tuân thủ policy về quyền riêng tư, nhân sự và pháp lý áp dụng.

Không ghi secret nguyên văn vào recording nếu có thể tránh; dùng secret broker hoặc cơ chế nhập secret được che. Nếu recording không phù hợp, vẫn cần audit metadata và command event đủ để điều tra.

### 11.3. Session termination

Khi hết thời hạn hoặc quyền bị thu hồi, gateway cần chấm dứt session và ngăn reconnect bằng credential cũ. Kiểm tra cả session process còn chạy trên target, detached process và tunnel được tạo trong phiên.

## 12. Command execution an toàn

Lỗi command injection có thể xảy ra khi ứng dụng hoặc automation ghép dữ liệu không tin cậy vào lệnh shell. Một remote command API có thể trở thành điểm thực thi lệnh tùy ý nếu không giới hạn action và tham số.

### 12.1. Tránh shell string concatenation

Không ghép input người dùng trực tiếp vào chuỗi command. Nếu cần gọi process từ ứng dụng, ưu tiên API truyền executable và arguments dưới dạng mảng riêng, không qua shell. Validate từng argument theo kiểu dữ liệu và allowlist.

Ví dụ tư duy an toàn:

- Action cố định: restart-service.
- Service name lấy từ allowlist.
- Target lấy từ inventory đã xác minh.
- Timeout có giới hạn.
- Output được xử lý như dữ liệu không tin cậy.

Tránh thiết kế API nhận một trường command tùy ý rồi chuyển nguyên văn tới shell.

### 12.2. Path và file arguments

Đường dẫn cần được chuẩn hóa và giới hạn trong thư mục được phép. Kiểm tra path traversal, symbolic link, alternate data stream trên Windows và file overwrite. Không tin tên file do client gửi.

### 12.3. Environment và PATH

Sanitize environment variables trước khi chạy lệnh. Dùng PATH cố định, executable path rõ ràng và working directory xác định. Không thừa hưởng biến môi trường từ session không tin cậy nếu chúng có thể thay đổi library loading, proxy hoặc command resolution.

### 12.4. Output và exit code

Command output cũng là input không tin cậy. Escape khi hiển thị trên web hoặc ghi log; giới hạn dung lượng output; không để terminal control sequence làm giả nội dung. Ghi exit code và trạng thái timeout riêng.

### 12.5. Timeout và resource limits

Đặt timeout, CPU, memory, process count và output size. Ngăn command tạo process nền vô hạn hoặc giữ session sau khi job hoàn tất. Có cơ chế hủy process tree theo nền tảng.

## 13. File transfer và clipboard

Remote command interface thường đi kèm chức năng truyền tệp. Đây là đường vào/ra khác với command execution.

### 13.1. SCP và SFTP

- Giới hạn user và thư mục được phép.
- Dùng chroot hoặc subsystem phù hợp khi cần.
- Tách quyền upload và download.
- Kiểm tra filename, path và symbolic link.
- Giới hạn dung lượng và loại file.
- Quét malware hoặc kiểm tra artifact theo policy.
- Xác minh checksum/signature khi chuyển binary triển khai.
- Không để upload directory được thực thi tự động.

### 13.2. RDP clipboard và drive mapping

Clipboard và drive redirection có thể sao chép dữ liệu từ target về endpoint hoặc ngược lại. Tắt mặc định cho nhóm nhạy cảm; nếu cần, giới hạn theo device posture và ghi nhận việc bật.

### 13.3. Script và artifact

Script chạy trên production cần có source repository, owner, review, version và hash. Không tải script từ URL tùy ý trong phiên quản trị rồi chạy trực tiếp. Dùng artifact repository được phê duyệt và xác minh integrity.

## 14. Secret trong remote session

Remote session có thể truy cập database password, API token, private key, kubeconfig và cloud credential.

Không:

- Gõ secret vào command line nếu process list hoặc history có thể ghi lại.
- Đặt secret trong shell history, PowerShell transcript hoặc command output.
- Lưu secret trong script hoặc temp file không mã hóa.
- Copy credential production sang máy cá nhân.
- In toàn bộ environment để debug.
- Ghi token hoặc password vào session recording.

Ưu tiên secret manager hoặc credential broker cấp secret ngắn hạn đúng target. Hạn chế ai có thể đọc secret, rotate sau khi nghi lộ và audit việc cấp phát.

## 15. Automation và remote orchestration

Ansible, orchestration platform, CI/CD runner, configuration management agent hoặc cloud automation có thể chạy lệnh trên nhiều máy cùng lúc. Đây là bề mặt quản trị có blast radius lớn.

### 15.1. Tách identity theo job

Dùng identity riêng theo pipeline, environment và nhiệm vụ. Không dùng một private key hoặc token quản trị toàn bộ fleet cho mọi automation.

### 15.2. Script supply chain

Script, module, plugin và action có thể thay đổi hành vi remote command. Pin version, review thay đổi, xác minh source, kiểm tra dependency và lưu artifact immutable.

### 15.3. Target inventory

Không nhận danh sách host tùy ý từ user rồi chạy lệnh với quyền rộng. Target phải được phân giải từ inventory có owner, environment, classification và policy.

### 15.4. Blast radius và canary

Triển khai theo batch nhỏ, canary và giới hạn concurrency. Dừng rollout khi lỗi hoặc chỉ số bất thường vượt ngưỡng. Với thao tác phá hủy hoặc thay đổi lớn, cần approval và rollback plan.

### 15.5. Idempotency và retry

Automation nên có hành vi idempotent khi có thể. Retry phải có giới hạn và backoff; tránh thực hiện lại thao tác không thể đảo ngược như xóa dữ liệu hoặc rotate key mà không kiểm tra trạng thái.

## 16. Audit, logging và monitoring

Remote command interface cần tạo bằng chứng để biết ai truy cập, target nào, dùng quyền gì và kết quả ra sao.

### 16.1. Sự kiện cần ghi

- Authentication success/failure và MFA result.
- Session start, end, disconnect và timeout.
- Actor, identity provider, device và source context.
- Target ID, hostname, cluster, namespace hoặc resource.
- Role, elevation, approval và ticket.
- Command/action name, script version và argument metadata theo policy.
- Exit code, duration, timeout và result status.
- File upload/download, checksum và destination.
- Port forwarding, tunnel, clipboard hoặc drive redirection nếu có.
- Policy change, key issue/revoke và agent update.
- Break-glass activation và post-incident review.

### 16.2. Không ghi secret

Command logging không được làm lộ password, token, private key hoặc dữ liệu khách hàng. Dùng redaction và structured audit event. Với command có thể chứa dữ liệu nhạy cảm, lưu action ID và parameter classification thay vì raw argument nếu phù hợp.

### 16.3. Bảo vệ log

Gửi audit tới hệ thống tập trung mà target operator không thể tự xóa hoặc sửa. Hạn chế quyền truy cập, dùng retention phù hợp và giám sát việc mất log hoặc agent ngừng gửi log.

### 16.4. Phát hiện bất thường

Theo dõi:

- Đăng nhập ngoài giờ hoặc từ device mới.
- Nhiều lần MFA failure hoặc authentication failure.
- Truy cập target ngoài nhóm công việc.
- Nâng quyền hoặc break-glass không có ticket.
- Lệnh hoặc script chưa từng xuất hiện.
- Session kéo dài bất thường.
- Port forwarding hoặc file transfer không được phê duyệt.
- Command hàng loạt trên nhiều host.
- Thay đổi authorized_keys, sudoers, local admin group hoặc remote access policy.
- Audit agent mất kết nối hoặc log bị gián đoạn.

## 17. Remote command inventory

Inventory cần kết nối entry point, identity, policy, target và audit. Danh sách port đơn thuần không cho biết ai có thể thực thi lệnh.

### 17.1. Trường thông tin nên có

| Trường | Mục đích |
|---|---|
| Interface ID | Định danh remote command interface |
| Protocol | SSH, RDP, WinRM, Kubernetes exec hoặc cloud session |
| Entry point | Hostname, endpoint, gateway hoặc API |
| Owner | Nhóm vận hành |
| Target scope | Host, cluster, namespace hoặc device |
| Exposure | Public, private, VPN, ZTNA hoặc bastion-only |
| Identity provider | SSO, directory, certificate CA hoặc cloud IAM |
| Authentication | MFA, key, certificate hoặc workload identity |
| Authorization | Role, group, sudoers, JEA hoặc RBAC |
| Privilege level | Viewer, operator, admin hoặc root |
| Session policy | Timeout, recording và concurrency |
| File transfer | SCP/SFTP, clipboard, drive mapping |
| Forwarding | Agent, TCP, X11 hoặc tunnel |
| Approval | JIT, ticket, dual approval hoặc break-glass |
| Audit destination | Log platform và retention |
| Credential lifecycle | Issue, rotation, revocation và expiry |
| Agent/version | Phiên bản server, broker hoặc agent |
| Last reviewed | Ngày rà soát |

### 17.2. Ví dụ inventory

~~~yaml
remote_interface:
  id: prod-linux-ssh
  protocol: ssh
  entry_point: admin-bastion-prod
  owner: platform-operations
  target_scope:
    environment: production
    group: invoice-api-hosts
  exposure: bastion_only
  authentication:
    provider: corporate_sso
    mfa: phishing_resistant
    credential: short_lived_ssh_certificate
  authorization:
    role: service_operator
    privilege: scoped_sudo
    root_login: disabled
  session:
    idle_timeout_minutes: 10
    maximum_minutes: 60
    recording: enabled
  forwarding:
    agent: disabled
    tcp: disabled
    x11: disabled
  approval:
    production_access: just_in_time
  audit:
    destination: central_security_logging
    tamper_protection: enabled
~~~

Các giá trị chỉ minh họa. Inventory thực tế cần phản ánh cấu hình và khả năng của nền tảng đang vận hành.

## 18. Quy trình thiết kế remote access an toàn

### Bước 1: Xác định use case

Ghi rõ người dùng cần làm gì, trên tài sản nào và vì sao cần shell hoặc remote command. Nếu một workflow cố định đáp ứng được, ưu tiên action hẹp thay cho shell tổng quát.

### Bước 2: Chọn entry point

Chọn bastion, ZTNA, cloud session manager hoặc private endpoint theo kiến trúc. Loại bỏ các đường truy cập không cần thiết và kiểm tra đường bypass.

### Bước 3: Xác thực danh tính

Dùng danh tính cá nhân hoặc workload riêng, MFA, certificate/token ngắn hạn và host verification.

### Bước 4: Cấp quyền tối thiểu

Giới hạn target, command, thời gian và privilege. Dùng JIT hoặc approval cho production và action nhạy cảm.

### Bước 5: Bảo vệ session

Đặt timeout, concurrency, re-authentication, forwarding policy, file transfer và session termination.

### Bước 6: Bảo vệ command và artifact

Dùng typed arguments, allowlist, script đã review, artifact integrity và secret broker. Không nối input tùy ý vào shell.

### Bước 7: Audit và giám sát

Ghi session lifecycle, actor, target, action, approval và kết quả. Bảo vệ log khỏi người vận hành target.

### Bước 8: Kiểm thử và review

Kiểm tra allow/deny, đường bypass, privilege escalation, file transfer, session expiry và khả năng thu hồi credential.

## 19. Kiểm thử bảo mật remote command interface

Chỉ kiểm thử tài sản, tài khoản và môi trường được phê duyệt. Dùng target thử nghiệm và thao tác vô hại; không chạy lệnh phá hủy hoặc kiểm thử credential trên production ngoài phạm vi.

### 19.1. Ma trận kiểm thử

| Hạng mục | Tình huống | Kết quả mong đợi |
|---|---|---|
| Authentication | Kết nối không có credential hợp lệ | Bị từ chối |
| MFA | Truy cập admin thiếu MFA | Bị từ chối |
| Host verification | Host key không khớp | Client cảnh báo và dừng theo policy |
| Shared account | Nhiều người dùng chung identity | Bị loại bỏ hoặc có kiểm soát chuyển đổi |
| Authorization | Operator truy cập target ngoài scope | Bị từ chối |
| Privilege elevation | User thường yêu cầu root/admin | Chỉ được cấp theo policy và approval |
| Command allowlist | Gửi action hoặc tham số ngoài allowlist | Bị từ chối |
| Shell injection | Tham số chứa metacharacter ngoài contract | Không tạo command ngoài dự kiến |
| Session timeout | Session idle hoặc quá thời hạn | Bị đóng |
| Revocation | User/role bị thu hồi khi session đang mở | Session bị chấm dứt theo policy |
| Bastion bypass | Kết nối trực tiếp tới target | Network policy chặn |
| Forwarding | Agent/TCP/X11 forwarding không được phép | Bị từ chối |
| File transfer | Upload/download ngoài thư mục hoặc quota | Bị chặn và audit |
| RDP redirection | Clipboard/drive không được phép | Không khả dụng |
| Kubernetes exec | User không có quyền exec | API server từ chối |
| JIT approval | Không có approval cho production | Không cấp session |
| Automation scope | Job nhắm target ngoài inventory | Bị từ chối |
| Script integrity | Script không đúng version/hash | Không thực thi |
| Audit | Session hoặc command event | Được ghi nhận tập trung |
| Log protection | Target operator thử xóa audit | Không thể xóa log trung tâm |
| Break-glass | Dùng emergency identity | Alert, audit và review sau sự kiện |
| Credential expiry | Key/certificate hết hạn | Không thể tạo session mới |

### 19.2. Kiểm tra quyền hiệu lực

Đánh giá cả quyền kết nối và quyền sau khi đăng nhập. Kiểm tra group membership, sudoers, local administrator, PowerShell endpoint, Kubernetes RBAC, cloud IAM và quyền truy cập file. Không chỉ xem cấu hình gateway.

### 19.3. Kiểm thử đường bypass

Từ các network zone được phép và không được phép, xác minh target chỉ nhận kết nối qua entry point đã định. Kiểm tra IPv4/IPv6, private/public interface, alternate port và agent command endpoint.

### 19.4. Kiểm thử thu hồi

Thu hồi role, certificate hoặc session trong môi trường thử nghiệm. Xác minh session mới bị chặn và session đang mở được kết thúc theo thời hạn policy.

## 20. Giám sát và ứng phó sự cố

### 20.1. Tín hiệu bất thường

- Đăng nhập thành công bằng key hoặc certificate không có trong inventory.
- Một operator truy cập nhiều target ngoài baseline.
- Có shell hoặc command session từ máy không thuộc mạng quản trị.
- Sudo/admin elevation ngoài ticket hoặc change window.
- Tạo user, thêm SSH key hoặc thay local admin group.
- Tắt audit agent, EDR hoặc session recording.
- Tạo port forward hoặc tunnel bất thường.
- Chạy script chưa được phê duyệt trên nhiều host.
- Cloud run-command hoặc session manager được gọi từ principal lạ.
- Kubernetes exec vào workload nhạy cảm ngoài giờ hoặc ngoài owner.

### 20.2. Khi nghi remote access bị xâm phạm

1. Xác định actor, identity, source device, gateway, target và session ID.
2. Chấm dứt session và thu hồi credential hoặc certificate liên quan.
3. Chặn đường truy cập hoặc principal bị xâm phạm theo quy trình.
4. Bảo toàn audit log, session recording, endpoint telemetry và command metadata.
5. Xác định lệnh, file transfer, tunnel và target đã bị tác động.
6. Kiểm tra persistence như key mới, account mới, scheduled task, service hoặc authorized_keys.
7. Đánh giá secret và credential có thể đã bị đọc; rotate khi cần.
8. Kiểm tra các target khác có thể bị truy cập từ session.
9. Khôi phục cấu hình từ nguồn đã xác minh.
10. Kiểm thử lại access policy, network path và audit.
11. Review approval và quyền đã cấp trong thời gian xảy ra sự cố.
12. Cập nhật inventory và lessons learned.

Không chỉ đổi password rồi kết luận đã khắc phục. Cần xác định credential, session, target và đường pivot đã bị ảnh hưởng.

## 21. Những sai lầm thường gặp

- **Mở SSH/RDP trực tiếp ra Internet:** tăng điểm dò quét và tấn công credential.
- **Dùng tài khoản admin chung:** mất khả năng quy trách nhiệm và thu hồi riêng.
- **Cấp shell khi chỉ cần một action:** tạo quyền rộng không cần thiết.
- **Bật agent forwarding mặc định:** credential có thể bị sử dụng từ target trung gian.
- **Cho phép port forwarding tùy ý:** tạo tunnel tới dịch vụ nội bộ.
- **Tin bastion là đủ:** bỏ qua IAM, host hardening và target authorization.
- **Không kiểm tra host key:** có thể kết nối tới máy giả mạo.
- **Cấp sudo toàn quyền cho operator:** một thao tác nhỏ có thể trở thành root shell.
- **Không kiểm soát pods/exec:** người dùng có thể đọc token và secret trong container.
- **Dùng credential dài hạn cho automation:** tăng thời gian lạm dụng khi lộ.
- **Không giới hạn target của run-command:** một pipeline có thể ảnh hưởng toàn fleet.
- **Không ghi audit ngoài target:** người có quyền root có thể xóa dấu vết cục bộ.
- **Ghi secret vào session recording:** tạo thêm kho credential nhạy cảm.
- **Không thu hồi session đang mở:** quyền có thể tồn tại sau khi user bị disable.
- **Không quản lý file transfer:** tạo đường đưa dữ liệu ra hoặc đưa mã vào.

## 22. Checklist thiết kế và vận hành

Trước khi đưa remote command interface vào production, hãy kiểm tra:

- [ ] Mỗi interface có owner, mục đích và target scope rõ ràng.
- [ ] Không có entry point hoặc port quản trị không cần thiết.
- [ ] Truy cập đi qua gateway hoặc network path được phê duyệt.
- [ ] Identity cá nhân/workload riêng, không dùng tài khoản chung.
- [ ] MFA chống phishing được bật cho quyền quản trị khi hỗ trợ.
- [ ] SSH host key hoặc server identity được xác minh.
- [ ] Credential ngắn hạn, có rotation và revocation.
- [ ] Root login và quyền admin mặc định bị giới hạn.
- [ ] Command/action được allowlist và tham số được validate.
- [ ] Sudo/JEA/RBAC chỉ cấp quyền cần thiết.
- [ ] Agent forwarding, tunneling và port forwarding bị tắt nếu không cần.
- [ ] RDP clipboard/drive redirection được giới hạn.
- [ ] Kubernetes exec/attach/portforward có quyền riêng và audit.
- [ ] Cloud session manager IAM được giới hạn theo target và action.
- [ ] JIT, approval và break-glass có owner, expiry và review.
- [ ] Session có idle timeout, maximum duration và revocation.
- [ ] File transfer có path, size, integrity và malware controls.
- [ ] Secret không xuất hiện trong command line, history hoặc log.
- [ ] Automation dùng identity, script và inventory đã phê duyệt.
- [ ] Audit được gửi tới hệ thống tập trung, chống sửa/xóa.
- [ ] Có cảnh báo cho elevation, session bất thường và command hàng loạt.
- [ ] Có kiểm thử bypass, authorization, revocation và incident response.

## 23. Ví dụ thực hành: truy cập production Linux qua bastion

Giả sử nhóm platform cần restart một service trên một nhóm máy production. Người vận hành không cần quyền root shell thường trực và chỉ cần thực hiện thao tác đã được phê duyệt.

### 23.1. Yêu cầu truy cập

1. Operator đăng nhập SSO và hoàn tất MFA.
2. Operator chọn service, target group và ticket change.
3. Policy xác minh membership, device posture và change window.
4. Approval cấp JIT role trong thời hạn ngắn.
5. SSH certificate được phát hành với principal và thời hạn phù hợp.

### 23.2. Kết nối và thực thi

1. Client xác minh host certificate của bastion.
2. Firewall chỉ cho phép SSH tới target từ bastion.
3. Bastion xác thực operator và tạo session ID.
4. Operator gọi action restart-service đã định nghĩa sẵn.
5. Action kiểm tra service name trong allowlist và target trong inventory.
6. Runner dùng quyền sudo hẹp để restart service.
7. Kết quả, exit code, target và ticket được ghi vào audit.

### 23.3. Kết thúc

1. Session đóng sau khi action hoàn tất hoặc timeout.
2. JIT role và certificate hết hạn.
3. Audit log được lưu tập trung.
4. Approval và kết quả được liên kết với change record.
5. Nếu có lỗi, rollback theo runbook đã được review.

### 23.4. Kiểm thử

- User không có role không thể nhận certificate.
- Certificate hết hạn không mở được session mới.
- Kết nối trực tiếp từ laptop tới target bị firewall chặn.
- Operator không thể chạy action ngoài allowlist.
- Tham số service không hợp lệ bị từ chối.
- Operator không thể đọc secret không liên quan.
- Session timeout đóng kết nối.
- Audit có actor, target, action, approval và exit status.

Ví dụ này cho thấy có thể cung cấp khả năng vận hành cần thiết mà vẫn giới hạn quyền theo action, target và thời gian. Shell tổng quát chỉ nên được cấp khi có nhu cầu được xác minh và kiểm soát tương xứng.

## 24. Tự kiểm tra

1. Vì sao remote command interface có blast radius lớn?
2. Bastion bảo vệ được ranh giới nào và không thay thế kiểm soát nào?
3. SSH agent forwarding và TCP forwarding tạo rủi ro gì?
4. Vì sao host key verification quan trọng?
5. JIT access khác quyền quản trị thường trực như thế nào?
6. Quyền Kubernetes pods/exec có thể dẫn tới truy cập dữ liệu nào?
7. Vì sao command allowlist vẫn cần validate tham số?
8. Cần kiểm soát những tính năng truyền dữ liệu nào trong RDP?
9. Làm thế nào để thu hồi quyền và session đang mở?
10. Audit cần ghi gì mà không làm lộ secret?

Remote command interface là một trong những đường truy cập đặc quyền quan trọng nhất của hạ tầng. Thiết kế an toàn bắt đầu từ inventory và trust boundary, xác thực mạnh, quyền tối thiểu theo target/action, JIT và session lifecycle, network segmentation, kiểm soát command và file transfer, cùng audit tập trung. Khi các kênh SSH, RDP, WinRM, Kubernetes exec, cloud session manager và automation được quản lý theo cùng một mô hình identity và policy, tổ chức có thể giảm nguy cơ chiếm quyền vận hành và giới hạn tác động khi credential hoặc endpoint bị xâm phạm.
