# Giới hạn truy cập quản trị, SSH và tài khoản đặc quyền

> **Học phần:** `DEVSECOPS_CONTAINER_SECURITY` — Xây dựng tư duy bảo mật container xuyên suốt quá trình build, phân phối và chạy workload, từ thiết kế image, quét lỗ hổng, SBOM đến bảo vệ registry. Người học thực hành giới hạn đặc quyền Linux, secrets, chính sách Pod/Kubernetes, giám sát runtime và ứng phó sự cố.  
> **Chương:** Bảo vệ host.  
> **Trọng tâm:** Thiết kế và vận hành quyền truy cập quản trị vào Linux host/node, bảo vệ SSH, giới hạn tài khoản đặc quyền và tạo khả năng kiểm toán cho mọi hoạt động có quyền cao.

## 1. Bối cảnh: một tài khoản quản trị có thể ảnh hưởng tới mọi container trên node

Một worker node Kubernetes đang chạy nhiều workload: API thanh toán, worker xử lý báo cáo và agent giám sát. Đội vận hành cần SSH vào node để kiểm tra kernel, container runtime và dung lượng đĩa. Một tài khoản tự động hóa cũng cần thực hiện cập nhật hệ thống. Trong khi đó, nhà phát triển muốn có quyền truy cập thuận tiện để debug container.

Nếu các nhu cầu này được giải quyết bằng một tài khoản dùng chung có quyền root, một private key được sao chép tới nhiều máy và SSH mở từ mọi mạng, ranh giới giữa người vận hành, ứng dụng và hạ tầng sẽ rất khó kiểm soát. Khi một máy trạm hoặc credential bị xâm nhập, đối phương có thể tìm cách sử dụng lại danh tính đó trên nhiều node.

**Truy cập quản trị host là một đường quyền lực cao.** Người có root hoặc quyền tương đương trên node thường có thể ảnh hưởng tới container runtime, file hệ thống, cấu hình kubelet, dữ liệu volume gắn trên node và tiến trình workload. Vì vậy, bảo vệ host phải bắt đầu từ việc xác định ai được truy cập, xác thực bằng gì, được làm hành động nào và mọi thao tác có thể được truy vết ra sao.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt truy cập quản trị host, truy cập container, truy cập Kubernetes API và truy cập cloud control plane.
2. Xây dựng mô hình tài khoản cá nhân, tài khoản dịch vụ và tài khoản khẩn cấp; tránh dùng chung danh tính quản trị.
3. Thiết kế SSH với xác thực mạnh, MFA hoặc chứng chỉ ngắn hạn, giới hạn nguồn truy cập và cấu hình daemon an toàn.
4. Quản lý SSH user keys, host keys, `authorized_keys`, agent forwarding và trust giữa client/server.
5. Cấp quyền `sudo` theo nhiệm vụ, command scope và thời hạn; kiểm tra quyền hiệu lực bằng công cụ phù hợp.
6. Đọc nhật ký SSH, PAM, sudo, audit và system journal để điều tra đăng nhập/quyền cao.
7. Tổ chức bastion/access gateway, mạng quản trị và quy trình break-glass.
8. Áp dụng thay đổi SSH/sudo an toàn, có kiểm tra cú pháp, phiên dự phòng, rollback và bằng chứng nghiệm thu.
9. Liên kết quyền quản trị node với bảo mật container, Kubernetes, secrets, registry và ứng phó sự cố.

## 2. Mô hình bảo vệ quyền quản trị host

Một mô hình truy cập quản trị nên trả lời sáu câu hỏi độc lập:

- **Ai?** Người dùng, nhóm, service account, automation identity hay tài khoản khẩn cấp?
- **Đến đâu?** Host/node nào, môi trường nào, cluster nào và qua điểm trung gian nào?
- **Xác thực thế nào?** SSH key, MFA, chứng chỉ SSH, identity provider hay phương thức khác?
- **Được làm gì?** Chỉ xem trạng thái, đọc log, restart một dịch vụ, quản trị package hay có toàn quyền root?
- **Trong bao lâu?** Quyền thường trực, cấp theo yêu cầu, chứng chỉ ngắn hạn hay quyền khẩn cấp có thời hạn?
- **Có bằng chứng gì?** Authentication logs, sudo command logs, audit trail, session recording và change ticket?

```mermaid
flowchart TB
    PERSON["Người vận hành / automation"]
    IDP["Identity provider<br/>MFA / SSH CA"]
    GATE["VPN / bastion / access gateway"]
    SSH["sshd trên host hoặc node"]
    AUTH["Xác thực + PAM + account policy"]
    AUTHZ["Nhóm được phép + sudo policy"]
    HOST["Linux host / Kubernetes node"]
    AUDIT["Auth logs / sudo logs / audit / SIEM"]
    PERSON --> IDP --> GATE --> SSH
    SSH --> AUTH --> AUTHZ --> HOST
    SSH -. "authentication/session events" .-> AUDIT
    AUTHZ -. "privileged command events" .-> AUDIT
    HOST -. "host audit and system events" .-> AUDIT
```

Sơ đồ là kiến trúc tham khảo. Không phải môi trường nào cũng dùng cùng một identity provider, bastion hoặc SSH CA. Điểm quan trọng là **đường truy cập có chủ thể rõ, có kiểm soát và có thể kiểm toán**.

### 2.1. Phân biệt bốn mặt phẳng truy cập

| Mặt phẳng | Ví dụ | Quyền cần quản trị |
|---|---|---|
| **Linux host/node** | SSH vào worker node để xem kernel/runtime | Linux users/groups, sudo, PAM, SSH, host policy |
| **Container/workload** | `kubectl exec`, `docker exec`, runtime debug | Kubernetes RBAC, runtime API, quyền trong container |
| **Kubernetes control plane** | Gọi API tạo Deployment, đọc Secret, thay policy | Kubernetes authentication, RBAC, admission, audit |
| **Cloud control plane** | Quản trị VM, IAM, storage, network, KMS | Cloud IAM, MFA, role/session, cloud audit |

Một người có quyền `kubectl get pods` không mặc nhiên có quyền SSH vào node. Ngược lại, người có root trên node có thể có khả năng tác động dữ liệu container hoặc credential trên node mà Kubernetes RBAC không thể ngăn trực tiếp. Phải thiết kế và review từng mặt phẳng.

## 3. Threat model: truy cập quản trị có thể bị lạm dụng như thế nào?

Tài khoản quản trị là mục tiêu có giá trị cao vì quyền của nó có thể vượt qua nhiều ranh giới ứng dụng.

Các kịch bản cần xem xét:

- Private key bị lấy từ laptop, CI runner hoặc thư mục backup.
- Mật khẩu quản trị bị tái sử dụng hoặc bị lộ qua phishing.
- Tài khoản cũ của nhân viên vẫn còn trong nhóm SSH/sudo.
- Một service account được phép SSH tương tác và có quyền root rộng.
- `authorized_keys` chứa key không còn owner hoặc không rõ nguồn gốc.
- SSH agent forwarding cho phép sử dụng agent từ phiên remote theo cách ngoài dự kiến.
- Bastion bị xâm nhập và trở thành điểm pivot sang nhiều node.
- Một người có quyền sửa file `sudoers` hoặc thêm key vào tài khoản đặc quyền.
- Nhật ký bị xóa hoặc không đủ thông tin để nối thao tác sudo với phiên đăng nhập.
- Tài khoản break-glass không được kiểm tra, hoặc bị dùng như tài khoản hàng ngày.

```mermaid
flowchart LR
    KEY["Private key / mật khẩu bị lộ"]
    LOGIN["SSH login vào bastion hoặc node"]
    SUDO["Sử dụng quyền sudo/root"]
    HOST["Thay đổi host, runtime, kubelet"]
    DATA["Ảnh hưởng container, volume, secrets"]
    PERSIST["Tạo key/tài khoản/đường truy cập duy trì"]
    KEY --> LOGIN --> SUDO --> HOST --> DATA
    HOST --> PERSIST
```

Đây là đường rủi ro minh họa. Mỗi mũi tên đều cần điều kiện: credential còn hợp lệ, tài khoản được phép đăng nhập, mạng tới đích thông suốt, quyền sudo phù hợp và host chưa có biện pháp ngăn chặn khác.

### 3.1. Tài sản cần bảo vệ

- Private keys, SSH certificates, MFA authenticators và recovery codes.
- Tài khoản root, sudoers, nhóm quản trị, PAM/SSSD và cấu hình sshd.
- Host keys dùng để client xác minh máy chủ.
- Bastion, VPN, access proxy và máy trạm quản trị.
- Kubernetes node, kubelet, container runtime, kernel và host filesystem.
- Logs của authentication, sudo, audit, systemd và cloud control plane.
- Secrets, volume data, registry credentials và service identity có thể hiện diện trên node.

## 4. Phân loại tài khoản: người dùng, dịch vụ và khẩn cấp

Không nên gom mọi danh tính vào nhóm “admin”. Mỗi loại tài khoản cần mục đích và quy tắc khác nhau.

| Loại tài khoản | Mục đích | Quy tắc nên áp dụng |
|---|---|---|
| **Tài khoản cá nhân** | Người vận hành đăng nhập và thực hiện nhiệm vụ | Một người một danh tính, MFA, audit, quyền theo nhóm/vai trò |
| **Tài khoản quản trị** | Nhiệm vụ cần sudo hoặc quyền host cao | Tách khỏi tài khoản dùng hàng ngày khi phù hợp; cấp quyền theo nhiệm vụ |
| **Service account** | Dịch vụ/agent chạy tự động | Không đăng nhập SSH tương tác; shell bị hạn chế; credential riêng và vòng đời rõ |
| **Automation identity** | CI/CD hoặc hệ thống quản trị chạy lệnh | Ưu tiên chứng chỉ/token ngắn hạn, command scope và môi trường riêng |
| **Break-glass account** | Khôi phục khi IdP/bastion/MFA gặp sự cố | Cất giữ có kiểm soát, dùng có phê duyệt, cảnh báo tức thời và review sau sử dụng |
| **Tài khoản root** | Danh tính quản trị hệ thống | Không dùng đăng nhập SSH hàng ngày; hạn chế và kiểm soát mọi đường chuyển sang root |

### 4.1. Không dùng chung tài khoản quản trị

Tài khoản dùng chung làm mất khả năng trả lời:

- Ai thực hiện lệnh?
- Ai đã cấp quyền?
- Credential nào bị lộ?
- Người nào cần bị thu hồi quyền khi rời tổ chức?
- Lệnh nào thuộc phiên hoặc change ticket nào?

Dùng tài khoản cá nhân, sau đó nâng quyền bằng `sudo`, giúp giữ lại danh tính người thực hiện trong audit. Nếu một công cụ bắt buộc dùng service identity, phải có owner, mục đích, quyền và log riêng; không chia sẻ private key giữa nhiều người.

### 4.2. Tài khoản dịch vụ không phải tài khoản nhân viên

Ví dụ `container-monitor` cần đọc một số metrics trên host. Tài khoản này không cần shell tương tác hoặc đăng nhập SSH. Nên:

- Chọn UID/GID riêng, không dùng UID 0 trừ khi có yêu cầu hệ thống đã được xác minh.
- Đặt shell không đăng nhập như `/usr/sbin/nologin` hoặc đường dẫn tương ứng trên distro.
- Không thêm vào nhóm `sudo`, `wheel` hoặc nhóm SSH quản trị.
- Cấp quyền file/device tối thiểu cần cho agent.
- Dùng credential riêng, lưu trong secret manager khi phù hợp.
- Theo dõi process, service unit và quyền truy cập của agent.

**Lưu ý:** `nologin` là một lớp kiểm soát shell, không thay thế việc quản trị service, credential, systemd unit, socket và quyền file. Một service account có quyền đọc dữ liệu nhạy cảm vẫn có thể bị lạm dụng qua chính dịch vụ đó.

### 4.3. Tài khoản break-glass

Break-glass phục vụ trường hợp đường truy cập bình thường không khả dụng, chẳng hạn IdP hoặc access gateway gặp sự cố. Một thiết kế tốt có:

- Một số lượng rất nhỏ tài khoản/credential khẩn cấp.
- Người chịu trách nhiệm giữ và phê duyệt truy cập.
- Credential được cất trong vault hoặc cơ chế lưu trữ có kiểm soát.
- Cảnh báo ngay khi tài khoản được dùng.
- Quy trình xác minh danh tính, lý do, thời gian và host đích.
- Đổi credential hoặc đánh giá lại sau sử dụng.
- Diễn tập định kỳ để chắc chắn cơ chế khôi phục hoạt động.

Không dùng break-glass để tránh MFA hoặc bỏ qua quy trình change thông thường.

## 5. Vòng đời danh tính và quyền truy cập

Quyền quản trị cần được quản lý từ lúc tạo đến khi thu hồi.

```mermaid
flowchart LR
    REQ["Yêu cầu truy cập<br/>owner + lý do + thời hạn"]
    APPROVE["Phê duyệt<br/>manager + system owner"]
    PROVISION["Cấp account / group / key / MFA"]
    VERIFY["Kiểm chứng quyền hiệu lực"]
    USE["Sử dụng và audit"]
    REVIEW["Review định kỳ / hết hạn"]
    REVOKE["Thu hồi key, group, session, credential"]
    REQ --> APPROVE --> PROVISION --> VERIFY --> USE --> REVIEW
    REVIEW -->|"Còn nhu cầu"| USE
    REVIEW -->|"Hết nhu cầu"| REVOKE
```

### 5.1. Khi tạo quyền

Một yêu cầu nên ghi:

- Người/automation identity nhận quyền.
- Host, node pool, cluster và môi trường được phép.
- Nhóm SSH và lệnh sudo cần thiết.
- Mục đích, owner hệ thống, approver.
- Phương thức MFA/key/certificate.
- Ngày bắt đầu, ngày hết hạn hoặc chu kỳ review.
- Log nào sẽ chứng minh quyền đã được áp dụng.

### 5.2. Khi thay đổi vai trò

Chuyển nhóm công việc có thể khiến một người không còn cần quyền cũ. Cần rà soát:

- Nhóm SSH/admin và nhóm sudo.
- Các file `authorized_keys` cá nhân và tài khoản dùng chung.
- SSH certificates/principals và quyền trong IdP.
- Sudoers drop-ins, automation roles và cloud IAM.
- Bastion/access gateway entitlements.
- Quyền Kubernetes và quyền node độc lập.

### 5.3. Khi nhân sự hoặc automation rời hệ thống

Thu hồi theo thứ tự phù hợp với kiến trúc:

1. Vô hiệu hóa danh tính tại nguồn quản lý tập trung.
2. Thu hồi SSH certificates, user keys, token và quyền bastion.
3. Xóa membership khỏi nhóm quản trị/SSH/sudo.
4. Thu hồi key được cài trực tiếp trên host nếu có.
5. Đóng hoặc chờ hết hạn các session còn hoạt động theo quy trình.
6. Rà soát hoạt động gần thời điểm thu hồi và các credential dùng chung có thể đã bị lộ.
7. Lưu bằng chứng và cập nhật inventory.

Xóa một tài khoản khỏi IdP không nhất thiết tự xóa public key đã chép vào `authorized_keys` trên một máy độc lập. Cần kiểm tra cả **nguồn tập trung lẫn trạng thái host**.

## 6. SSH là gì và SSH bảo vệ những gì?

**Secure Shell (SSH)** cung cấp kênh kết nối được xác thực và mã hóa giữa client và server. Trên Linux host, server thường là `sshd`.

SSH có thể cung cấp:

- Xác thực máy chủ qua host key.
- Xác thực người dùng qua public key, password, keyboard-interactive/PAM hoặc chứng chỉ.
- Mã hóa và kiểm tra toàn vẹn dữ liệu phiên.
- Chuyển tiếp cổng, agent hoặc X11 nếu được cho phép.
- Kênh quản trị từ xa và thực thi command.

SSH **không tự quyết định** người dùng được phép làm gì sau khi đăng nhập. Việc đó phụ thuộc tài khoản Linux, nhóm, PAM, sudoers, file permissions và policy host.

### 6.1. Hai loại key thường bị nhầm

| Loại | Nằm ở đâu? | Mục đích |
|---|---|---|
| **User key** | Private key ở client; public key/CA trust ở server | Chứng minh người dùng/automation sở hữu credential hợp lệ |
| **Host key** | Private host key trên SSH server; public host key được client tin cậy | Giúp client xác minh đang kết nối đúng máy chủ |

Private key không được gửi nguyên vẹn qua mạng trong quá trình xác thực public-key thông thường. Người dùng phải bảo vệ private key, passphrase, agent và thiết bị lưu trữ.

### 6.2. Xác thực máy chủ quan trọng ngang xác thực người dùng

Nếu client chấp nhận host key mới một cách mù quáng, người dùng có thể kết nối tới máy chủ giả mạo. `known_hosts`, SSH host certificates hoặc một hệ thống phân phối host keys đáng tin giúp phát hiện thay đổi không mong đợi.

Không bỏ qua cảnh báo “REMOTE HOST IDENTIFICATION HAS CHANGED” bằng cách xóa `known_hosts` ngay. Trước tiên xác minh host đã được rebuild/rotate hợp lệ hay có khả năng DNS/routing/MITM bị can thiệp.

## 7. Thiết kế đường truy cập: quản trị trực tiếp hay qua bastion?

Đối với môi trường container/Kubernetes, node thường nằm trong mạng quản trị riêng. Không nên phơi SSH của mọi node ra Internet nếu không có nhu cầu và kiểm soát đặc biệt.

### 7.1. Mô hình bastion/access gateway

```mermaid
flowchart TB
    OP["Operator workstation"]
    MFA["SSO / MFA / device posture"]
    BASTION["Bastion / access gateway"]
    N1["Kubernetes node A"]
    N2["Kubernetes node B"]
    LOG["Central audit / SIEM"]
    OP --> MFA --> BASTION
    BASTION --> N1
    BASTION --> N2
    MFA -. "identity + approval" .-> LOG
    BASTION -. "session/auth logs" .-> LOG
    N1 -. "sshd/sudo/audit" .-> LOG
    N2 -. "sshd/sudo/audit" .-> LOG
```

Bastion giúp tập trung điểm vào, xác thực và ghi nhận phiên. Nhưng nó cũng là tài sản có giá trị cao. Nếu bastion bị chiếm, đường truy cập tới nhiều node có thể bị ảnh hưởng. Vì vậy:

- Hardening, vá và giám sát bastion như host quản trị trọng yếu.
- Tách tài khoản và credential; không dùng key dùng chung trên mọi node.
- Giới hạn đích/port mà bastion được phép truy cập.
- Bảo vệ audit logs khỏi sửa/xóa bởi tài khoản đang được giám sát.
- Có HA và break-glass được kiểm soát để không biến bastion thành điểm lỗi duy nhất.

### 7.2. Mạng quản trị

Nên giới hạn SSH theo một hoặc nhiều lớp:

- Private network/VPN hoặc access gateway.
- Firewall/security group chỉ cho phép nguồn quản trị cần thiết.
- Host firewall với policy phù hợp.
- Phân đoạn management plane khỏi workload ingress.
- Kiểm soát egress của bastion và node.

Giới hạn theo IP là một lớp hữu ích, nhưng **không thay thế danh tính/MFA**: IP hợp lệ vẫn có thể thuộc một máy đã bị xâm nhập.

### 7.3. Không coi đổi port SSH là biện pháp bảo mật chính

Đổi port mặc định có thể giảm một số kết nối dò quét tự động đơn giản, nhưng không thay thế MFA, key management, firewall, patching hoặc account controls. Nếu thay port, phải đồng bộ firewall, monitoring, bastion và inventory để không làm mất khả năng truy cập hợp lệ.

## 8. Xác thực SSH: chọn phương thức phù hợp

### 8.1. Public-key authentication

Public-key authentication thường phù hợp cho quản trị máy chủ. Người dùng giữ private key, server kiểm tra public key hoặc chứng chỉ được tin cậy.

Thực hành tốt:

- Private key có passphrase, lưu trong agent/hardware-backed authenticator khi phù hợp.
- Một người/một automation identity có credential riêng.
- Key có owner, mục đích, ngày cấp và ngày hết hạn/review.
- Không gửi private key qua chat, email hoặc repository.
- Không chép một private key dùng chung cho nhiều người hoặc nhiều môi trường.
- Thu hồi public key/CA principal khi người dùng rời hệ thống hoặc credential có nguy cơ lộ.

### 8.2. MFA

MFA bổ sung yếu tố độc lập với private key/mật khẩu. Với quản trị hạ tầng, ưu tiên phương thức chống phishing như hardware security key/FIDO2 khi hệ thống hỗ trợ.

MFA có thể được triển khai qua PAM/keyboard-interactive, SSH certificates được cấp sau SSO/MFA hoặc access gateway. Cần kiểm tra toàn bộ luồng login để không vô tình tạo đường dự phòng yếu hơn, ví dụ password authentication vẫn bật ngoài ý muốn.

**MFA không thay thế** phân quyền sudo, kiểm soát host key, bảo vệ endpoint hoặc audit.

### 8.3. SSH certificates và CA

Trong môi trường nhiều node/người dùng, SSH certificate có thể giúp quản lý tập trung:

- Một SSH CA ký certificate cho principal phù hợp.
- Certificate có thời hạn ngắn.
- Server tin CA thay vì quản lý từng public key dài hạn.
- Principal được ánh xạ vào nhóm/quyền theo policy.
- Có thể thu hồi hoặc ngừng tin CA/certificate theo quy trình.

Cần bảo vệ private key của CA đặc biệt nghiêm ngặt. Nếu CA bị lộ, phạm vi ảnh hưởng có thể lớn hơn một user key đơn lẻ.

### 8.4. Password authentication

Nếu không cần, có thể tắt password authentication và dùng public-key/certificate + MFA theo kiến trúc. Nếu tổ chức dùng password/PAM làm một phần MFA, cần cấu hình nhất quán và giám sát.

Không bật/tắt tùy tiện `KbdInteractiveAuthentication`: trên một số cấu hình, đây là kênh dùng cho PAM/MFA. Tắt nó có thể làm MFA ngừng hoạt động; bật mà không cấu hình đúng có thể tạo phương thức xác thực ngoài ý muốn.

## 9. Quản lý user key và `authorized_keys`

Public key thường được cài trong `~/.ssh/authorized_keys`, nhưng file này cũng là **điểm cấp quyền đăng nhập**. Ai có thể sửa file đó có thể thêm một danh tính mới.

### 9.1. Quyền filesystem

Trên Linux, thư mục và file SSH của người dùng thường cần quyền chặt chẽ; cấu hình phổ biến:

```bash
# Quan sát quyền và owner, không thay đổi:
stat -c '%A %a %U:%G %n' ~/.ssh ~/.ssh/authorized_keys
```

OpenSSH có thể từ chối dùng file key nếu ownership hoặc permission không an toàn, tùy cấu hình `StrictModes`. Các mode cụ thể phải phù hợp với owner/group và policy của hệ thống; không áp một lệnh chmod/chown hàng loạt khi chưa biết ai sở hữu file.

### 9.2. Hạn chế một key theo chức năng

Một dòng `authorized_keys` có thể có options, ví dụ:

```text
from="192.0.2.10",no-agent-forwarding,no-port-forwarding,no-X11-forwarding,no-pty ssh-ed25519 AAAA... automation-report
```

Đây là **ví dụ cấu trúc**, không phải public key dùng được. `from=` giới hạn nguồn theo điều kiện OpenSSH hỗ trợ; các option forwarding/PTY hạn chế chức năng của key.

Với key tự động hóa, có thể cân nhắc `command="..."` hoặc `restrict` theo phiên bản OpenSSH và yêu cầu. Cần kiểm thử command wrapper để tránh nhận tham số tùy ý hoặc mở đường thực thi rộng hơn dự kiến.

### 9.3. Tránh key không rõ nguồn gốc

Review định kỳ:

- Fingerprint và comment của từng key.
- Chủ sở hữu, ticket cấp quyền, nguồn cài đặt.
- Key cũ, key trùng, key của nhân sự đã rời tổ chức.
- Các options hạn chế của key automation.
- File `authorized_keys` trên node độc lập và cấu hình CA/central identity.

Comment trong key chỉ là nhãn do người tạo ghi, **không phải bằng chứng danh tính**. Dùng fingerprint và hồ sơ cấp phát để xác minh.

## 10. Bảo vệ SSH client: private key, agent và host verification

### 10.1. Private key

- Lưu private key trong thư mục người dùng với quyền phù hợp.
- Dùng passphrase; cân nhắc hardware-backed key.
- Không đồng bộ private key vào kho source hoặc backup không kiểm soát.
- Không copy key sang bastion chỉ để kết nối node tiếp theo.
- Có quy trình thu hồi/rotate và inventory.

### 10.2. SSH agent forwarding

Agent forwarding giúp server trung gian sử dụng SSH agent từ client để xác thực tiếp tới server khác. Điều này tiện nhưng tạo rủi ro: nếu bastion/host trung gian bị chiếm, tiến trình trên đó có thể yêu cầu agent thực hiện thao tác ký trong thời gian agent forwarding còn hiệu lực, tùy cấu hình và xác nhận của agent.

Mặc định nên **tắt agent forwarding** nếu không cần. Nếu cần, dùng access proxy/SSH certificates hoặc cách chuyển tiếp được kiểm soát; không để agent forwarding mở rộng vô thời hạn qua nhiều hop.

### 10.3. Host key và `known_hosts`

Client nên xác minh host key qua kênh đáng tin: inventory, cloud metadata được xác thực, SSH CA hoặc quy trình provisioning. Khi key thay đổi:

1. Xác minh node đã rebuild/rotate hay có thay đổi được phê duyệt.
2. Lấy fingerprint mới từ nguồn quản trị đáng tin.
3. Cập nhật trust store theo quy trình.
4. Điều tra nếu thay đổi không có lý do hợp lệ.

Không dùng `StrictHostKeyChecking no` như giải pháp thường trực; nó làm suy yếu khả năng phát hiện server giả mạo.

## 11. Cấu hình `sshd` theo nguyên tắc an toàn

File cấu hình thường là `/etc/ssh/sshd_config`, có thể include thêm file trong `sshd_config.d/`. Đường dẫn và tên service systemd khác nhau theo distro.

Ví dụ baseline cho môi trường **key-only**, không dùng keyboard-interactive MFA trong chính sshd:

```text
# Ví dụ minh họa. Kiểm tra version và policy trước khi áp dụng.
PermitRootLogin no
PubkeyAuthentication yes
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitEmptyPasswords no

AllowGroups ssh-admins
MaxAuthTries 3
LoginGraceTime 30

X11Forwarding no
AllowAgentForwarding no
AllowTcpForwarding no
PermitTunnel no
GatewayPorts no

PermitUserEnvironment no
PermitUserRC no
UsePAM yes
```

Đây không phải cấu hình “copy rồi áp ngay” cho mọi distro. Nếu tổ chức dùng MFA qua PAM/keyboard-interactive, phải thiết kế `AuthenticationMethods` và `KbdInteractiveAuthentication` phù hợp, sau đó test bằng tài khoản thử nghiệm.

### 11.1. Ý nghĩa các chỉ thị chính

| Chỉ thị | Mục đích | Lưu ý |
|---|---|---|
| `PermitRootLogin no` | Cấm root đăng nhập SSH trực tiếp | Vẫn có thể quản trị qua tài khoản cá nhân + sudo |
| `PubkeyAuthentication yes` | Bật public-key auth | Cần key/CA trust được quản lý |
| `PasswordAuthentication no` | Tắt password auth | Không thay thế cấu hình MFA nếu dùng keyboard-interactive |
| `KbdInteractiveAuthentication no` | Tắt kênh keyboard-interactive | Có thể làm MFA qua PAM ngừng hoạt động |
| `PermitEmptyPasswords no` | Không chấp nhận password rỗng | Nên giữ |
| `AllowGroups ssh-admins` | Chỉ nhóm được phép đăng nhập | Cần kiểm tra membership và nhóm hiệu lực |
| `MaxAuthTries 3` | Hạn số lần thử xác thực mỗi kết nối | Cân nhắc trải nghiệm và policy |
| `LoginGraceTime 30` | Hạn thời gian hoàn tất xác thực | Giá trị cần phù hợp client/access gateway |
| `X11Forwarding no` | Tắt X11 forwarding nếu không cần | Giảm tính năng không sử dụng |
| `AllowAgentForwarding no` | Tắt agent forwarding | Dùng cách khác nếu có nhu cầu được phê duyệt |
| `AllowTcpForwarding no` | Tắt TCP forwarding nếu không cần | Có thể ảnh hưởng tunnel hợp lệ |
| `PermitTunnel no` | Tắt tunnel interface forwarding | Bật riêng nếu có use case |
| `PermitUserEnvironment no` | Không cho user tùy ý nạp environment qua cơ chế SSH | Tránh một số đường tác động môi trường |
| `PermitUserRC no` | Không chạy user rc file theo SSH | Đánh giá tương thích |
| `UsePAM yes` | Tích hợp PAM trên cấu hình hỗ trợ | Chính sách PAM có thể chứa MFA/account/session rules |

### 11.2. Giới hạn user/group

`AllowGroups ssh-admins` là một cách chỉ cho phép nhóm cụ thể đăng nhập. Trước khi bật, phải chắc chắn tài khoản quản trị dự phòng hợp lệ nằm trong nhóm và nhóm được quản lý đúng.

`AllowUsers` và `AllowGroups` có thể kết hợp với `DenyUsers`/`DenyGroups` tùy chính sách. Cẩn thận khi có nhiều `Match` block hoặc file `Include`; cần xem **effective configuration** cho user, host và source address cụ thể.

### 11.3. Khi tổ chức dùng MFA qua PAM

Một luồng ví dụ có thể yêu cầu cả public key và keyboard-interactive PAM:

```text
PubkeyAuthentication yes
KbdInteractiveAuthentication yes
PasswordAuthentication no
UsePAM yes
AuthenticationMethods publickey,keyboard-interactive:pam
```

Đây là mẫu khái niệm; cấu hình PAM và OpenSSH phải hỗ trợ phương thức đó. Phải test luồng login thực tế, kể cả trường hợp MFA provider lỗi và quy trình break-glass. Không sao chép hai mẫu key-only và MFA vào cùng file mà không hiểu thứ tự/hiệu lực cấu hình.

### 11.4. Không hard-code thuật toán cũ

OpenSSH và hệ điều hành cập nhật có danh sách thuật toán an toàn theo phiên bản. Không tự thêm thuật toán lỗi thời để tương thích một client cũ mà chưa đánh giá. Ưu tiên nâng client/server; chỉ điều chỉnh `KexAlgorithms`, `Ciphers`, `MACs` hoặc `HostKeyAlgorithms` theo tiêu chuẩn tổ chức và tài liệu đúng phiên bản.

## 12. Kiểm tra cấu hình SSH trước khi áp dụng

Sai cú pháp `sshd_config` có thể khiến daemon không reload hoặc làm gián đoạn quản trị. Quy trình an toàn:

```bash
# Kiểm tra cú pháp cấu hình:
sudo sshd -t

# Xem cấu hình hiệu lực tổng quát:
sudo sshd -T

# Xem cấu hình hiệu lực cho một ngữ cảnh cụ thể (thay giá trị):
sudo sshd -T -C user=operator,addr=192.0.2.10,host=node01.example.internal
```

`sshd -t` kiểm tra cấu hình; `sshd -T` in cấu hình hiệu lực theo các điều kiện áp dụng. `-C` giúp đánh giá `Match` context cụ thể, nhưng các tham số phải phản ánh tình huống thực tế.

### 12.1. Trình tự thay đổi an toàn

1. Xác nhận quyền console/cloud serial hoặc đường break-glass hoạt động.
2. Giữ phiên SSH quản trị hiện tại mở.
3. Sao lưu cấu hình theo quy trình thay đổi được phê duyệt.
4. Sửa file chính hoặc drop-in có owner và change record.
5. Chạy `sshd -t`; nếu lỗi, không reload.
6. Dùng `sshd -T -C ...` để xác nhận giá trị hiệu lực.
7. Reload đúng service theo distro; thường tên unit là `sshd` hoặc `ssh`.
8. Mở **một phiên SSH mới** bằng tài khoản thử nghiệm và xác minh MFA/sudo.
9. Chỉ đóng phiên cũ sau khi phiên mới hoạt động và audit ghi nhận đúng.
10. Nếu thất bại, dùng phiên còn mở/console để rollback theo runbook.

Không restart/reload SSH từ xa theo kiểu “thử xem sao” khi không có đường khôi phục. Một lỗi cấu hình nhỏ có thể khóa đội vận hành khỏi node.

## 13. `sudo`: nâng quyền có kiểm soát

`sudo` cho phép một danh tính được phê duyệt thực hiện một số lệnh với quyền của người dùng khác, thường là root. Nó là cơ chế quan trọng để tránh đăng nhập root trực tiếp và tạo dấu vết người thực hiện.

### 13.1. Nguyên tắc cấp quyền

- Mỗi người dùng dùng danh tính cá nhân.
- Cấp quyền qua nhóm/vai trò được quản lý.
- Chỉ cho phép lệnh và đối số cần thiết.
- Ưu tiên quyền đọc/quan sát trước quyền sửa.
- Hạn chế shell root tổng quát và `NOPASSWD`.
- Ghi lại command, user, thời điểm, TTY/session và kết quả theo khả năng.
- Review và thu hồi quyền khi đổi vai trò/hết hạn.

### 13.2. Xem quyền hiện tại

```bash
# Người dùng tự xem các quyền sudo của mình:
sudo -l

# Người có quyền quản trị sudoers có thể xem quyền của user khác:
sudo -l -U operator
```

Kết quả phụ thuộc cấu hình sudoers, group membership, LDAP/SSSD và host policy. Một người có thể nhận quyền từ nhiều file/nhóm; phải đánh giá **quyền tổng hợp**, không chỉ một dòng trong `/etc/sudoers`.

### 13.3. Tạo drop-in bằng `visudo`

Thay vì sửa file chính bằng editor tùy ý, dùng công cụ kiểm tra cú pháp:

```bash
sudo visudo -f /etc/sudoers.d/platform-ops
```

Ví dụ policy khái niệm:

```text
# Tên user/group và đường dẫn command phải khớp host thực tế.
%platform-ops ALL=(root) /usr/bin/systemctl status containerd, /usr/bin/journalctl -u containerd
```

Ví dụ này chỉ cho phép hai command được liệt kê, với đường dẫn cụ thể. Cần kiểm tra hành vi của command và đối số; `journalctl` hoặc một chương trình hỗ trợ editor/pager/plugin có thể mở đường thực thi khác nếu không giới hạn cấu hình và môi trường phù hợp.

Không cấp `ALL=(ALL) ALL` cho nhóm rộng chỉ vì người dùng cần xem log hoặc restart một dịch vụ.

### 13.4. `NOPASSWD` không nên là mặc định

Automation có thể cần lệnh không tương tác. Nếu dùng `NOPASSWD`, hãy giới hạn command, đối số, user đích, host và thời hạn; ưu tiên wrapper cố định đã được review. Một rule cho phép chạy editor, shell, package manager hoặc chương trình có khả năng gọi shell thường tương đương quyền root rộng.

### 13.5. Wildcard trong sudoers cần đặc biệt cẩn trọng

Một rule có wildcard ở command arguments có thể cho phép tham số ngoài dự kiến. Đừng cho phép dạng “mọi lệnh dưới thư mục X” nếu các file trong thư mục có thể bị user sửa hoặc nếu chương trình nhận command/script tùy ý.

Khi cần automation, viết wrapper:

- Đường dẫn cố định.
- Đầu vào được validate theo allowlist.
- Không ghép chuỗi shell tùy ý.
- Không cho người dùng thay executable/config.
- Có log và test với input hợp lệ/không hợp lệ.

### 13.6. Một số Defaults hữu ích

Tùy phiên bản sudo và chính sách tổ chức, có thể xem xét:

```text
Defaults use_pty
Defaults env_reset
Defaults logfile="/var/log/sudo.log"
```

- `use_pty` giúp chạy command qua pseudo-terminal trong những cấu hình hỗ trợ.
- `env_reset` hạn môi trường được truyền vào command.
- `logfile` gửi log sudo tới file được chỉ định nếu cấu hình và quyền filesystem phù hợp.

Các tùy chọn logging nâng cao như log input/output phụ thuộc phiên bản, plugin và cách cấu hình; cần test dung lượng, dữ liệu nhạy cảm và retention trước khi bật. `sudo` logs có thể chứa tham số nhạy cảm nếu người vận hành truyền secret trên command line; tránh đưa secret vào arguments.

## 14. Quản lý tài khoản root

### 14.1. Hạn chế đăng nhập SSH trực tiếp bằng root

`PermitRootLogin no` là baseline phổ biến khi tổ chức có tài khoản cá nhân + sudo hoặc access gateway. Điều này giúp mọi thao tác quản trị có danh tính người thực hiện.

Nếu nền tảng cần root qua console/break-glass, giữ đường khôi phục theo chính sách. Không vô hiệu hóa tài khoản root hoặc thay shell/mật khẩu một cách tùy tiện mà chưa hiểu cơ chế recovery của distro/cloud image.

### 14.2. Khóa mật khẩu root không đồng nghĩa mọi đường root đều biến mất

Trên Linux, trạng thái password account và khả năng dùng `sudo`, SSH public key, PAM hoặc console là các khía cạnh khác nhau. Khóa password hash có thể chặn password login theo cấu hình, nhưng không thay thế review `authorized_keys`, sudoers, PAM và access provider.

### 14.3. Không dùng root cho ứng dụng

Ứng dụng trong container không nên cần quyền root host. Nếu cần thao tác đặc quyền trên host, tách thành thành phần quản trị riêng có API hẹp, owner, audit và policy; tránh đưa SSH private key hoặc sudo capability vào image/workload.

## 15. Quản lý nhóm quản trị và membership

Nhóm như `ssh-admins`, `platform-ops`, `container-runtime-operators` giúp cấp quyền theo vai trò. Nhưng nhóm càng rộng thì blast radius càng lớn.

### 15.1. Rà soát membership

```bash
getent group ssh-admins
getent group sudo
getent group wheel
id operator
getent passwd operator
```

Tên nhóm thay đổi theo distro và cấu hình directory service. Trên một số hệ thống `sudo`, trên hệ thống khác `wheel`; quyền còn có thể đến từ SSSD/LDAP/IdP. Dùng `getent` để quan sát nguồn NSS đang được cấu hình, không chỉ đọc `/etc/group`.

### 15.2. Nhóm không thay thế phê duyệt

Một membership tồn tại từ lâu không có nghĩa vẫn hợp lệ. Review định kỳ cần đối chiếu:

- Danh sách nhân sự/on-call.
- Vai trò và hệ thống được phụ trách.
- Ticket/approver.
- Ngày hết hạn.
- Hoạt động thực tế và nhu cầu gần đây.
- Quyền gián tiếp từ group nesting hoặc directory mapping.

### 15.3. Tránh nhóm quản trị toàn cục không cần thiết

Một người chỉ quản lý node staging không nên mặc nhiên có quyền SSH/sudo vào production. Phân tách theo môi trường, node pool hoặc nhóm host; áp dụng quyền just-in-time khi hệ thống hỗ trợ.

## 16. PAM, SSSD và identity provider

**PAM (Pluggable Authentication Modules)** là cơ chế Linux để tích hợp xác thực và account/session policy cho nhiều dịch vụ. SSH thường có thể dùng PAM theo cấu hình `UsePAM`.

**SSSD** có thể tích hợp host với LDAP/Active Directory hoặc identity provider tương thích, quản lý danh tính và nhóm tập trung.

### 16.1. Những lớp cần phân biệt

- **Authentication:** người dùng chứng minh danh tính.
- **Account authorization:** tài khoản có được phép truy cập host vào thời điểm đó không.
- **Session:** thiết lập môi trường và chính sách phiên.
- **Password/MFA policy:** yêu cầu yếu tố và điều kiện xác thực.
- **Sudo authorization:** quyết định command nào được phép chạy với quyền cao.

MFA thành công không tự cấp sudo. Người đăng nhập được phép qua SSH vẫn có thể không có quyền quản trị.

### 16.2. Cấu hình PAM cần review theo thứ tự

Một PAM stack có thể chứa nhiều module và điều kiện. Thay đổi sai có thể khóa tất cả người dùng hoặc bỏ qua MFA. Trước khi sửa:

- Xác định dịch vụ nào dùng file PAM (ví dụ sshd, sudo).
- Kiểm tra nguồn danh tính và fallback.
- Có console/break-glass đã thử.
- Test với user thử nghiệm, cả login thành công và thất bại.
- Xem log PAM/SSSD và thời gian phản hồi của IdP.
- Không copy một stack PAM từ distro khác mà không hiểu thứ tự module.

### 16.3. Fail-closed và availability

Đối với quyền quản trị production, khi IdP không khả dụng, tổ chức cần quyết định rõ hành vi. Fail-closed giúp không mở quyền khi không thể xác thực, nhưng có thể khóa vận hành; break-glass có kiểm soát giải quyết nhu cầu khôi phục. Fail-open không được bật tùy tiện vì có thể cho phép đăng nhập khi policy trung tâm không hoạt động.

## 17. MFA và quản lý phiên quản trị

MFA tăng độ tin cậy xác thực, đặc biệt với tài khoản có quyền root/sudo.

### 17.1. Phương thức và mức bảo vệ

- Hardware security key/FIDO2: có thể chống phishing tốt khi triển khai đúng.
- TOTP: dễ triển khai rộng, nhưng có thể bị phishing/relay.
- Push approval: cần chống fatigue/prompt bombing và có context.
- SSH certificates: có thể được cấp sau SSO/MFA, với thời hạn ngắn và principal hạn chế.

Không coi mọi phương thức MFA có mức bảo vệ như nhau. Phải quản lý recovery codes, thiết bị dự phòng và quá trình thay thiết bị.

### 17.2. Giới hạn thời gian và session

SSH keepalive giúp phát hiện kết nối chết hoặc client không phản hồi, nhưng không đồng nghĩa với “tự logout khi người dùng không gõ phím”. Nếu cần giới hạn phiên nhàn rỗi, dùng cơ chế session management phù hợp và test rõ hành vi.

Với phiên quản trị:

- Ghi nhận thời điểm bắt đầu/kết thúc và chủ thể.
- Dùng `sudo` thay vì shell root dài hạn khi có thể.
- Hạn chế forwarding và tunnel không cần.
- Có timeout/reauthentication phù hợp với độ nhạy.
- Không để terminal chứa secret hoặc dữ liệu nhạy cảm bị ghi vào log phiên ngoài chính sách.
- Dùng session recording cho môi trường có yêu cầu, đồng thời bảo vệ dữ liệu ghi lại.

## 18. SSH host keys và vòng đời máy chủ

Host key xác minh máy chủ. Nếu node được rebuild, host key có thể thay đổi; client cần biết thay đổi nào hợp lệ.

### 18.1. Host key inventory

Nên ghi nhận:

- Hostname/instance ID/node identity.
- Fingerprint từng host key.
- Thuật toán và ngày tạo/rotate.
- Nguồn provisioning hoặc SSH CA.
- Trạng thái tin cậy và thời điểm hết hạn theo quy trình.
- Liên hệ owner của host/node pool.

### 18.2. Khi thấy cảnh báo host key thay đổi

Không xóa cảnh báo ngay. Kiểm tra:

1. Node vừa được thay/rebuild hay không?
2. Có change record hoặc autoscaling event tương ứng?
3. DNS/IP có trỏ tới máy khác không?
4. Fingerprint mới lấy từ cloud console/provisioning đáng tin có khớp không?
5. Có dấu hiệu thay đổi ngoài kế hoạch hoặc giả mạo đường kết nối không?

Sau khi xác minh, cập nhật `known_hosts`/CA trust theo cơ chế quản lý tập trung.

### 18.3. Host certificates

Trong fleet lớn, SSH host certificates do CA ký giúp client xác minh danh tính theo principal/hostname. Phải bảo vệ CA signing key, quản lý validity và quy trình revoke/rotate. Host certificate hết hạn hoặc sai principal có thể làm login thất bại; cần monitoring trước ngày hết hạn.

## 19. Bảo vệ SSH trên Kubernetes node

Kubernetes node có quyền hệ thống đặc biệt vì nó chạy kubelet và container runtime.

### 19.1. SSH vào node không phải là `kubectl exec`

- `kubectl exec` đi qua Kubernetes API và cơ chế RBAC.
- SSH vào node là truy cập Linux host qua sshd/PAM/SSH keys.
- Runtime socket hoặc quyền root trên node có thể tác động workload đang chạy.
- Kubernetes API audit và Linux SSH audit là hai nguồn log khác nhau.

Không cấp `pods/exec` chỉ để thay thế SSH nếu nhiệm vụ là quản trị kernel; cũng không cấp SSH root cho developer chỉ để debug một container.

### 19.2. Hạn chế truy cập node

- Ưu tiên private management network và bastion/access gateway.
- Giới hạn nhóm SSH theo node pool/môi trường.
- Không cho workload tự chứa SSH private key để truy cập node.
- Hạn chế sudo tới kubelet/runtime và file cấu hình nhạy cảm.
- Theo dõi truy cập tới `/var/lib/kubelet`, runtime sockets, host logs và cấu hình mạng.
- Tách node system workloads khỏi workload ít tin cậy nếu threat model yêu cầu.
- Dùng cơ chế quản trị cloud/OS được tổ chức phê duyệt thay vì duy trì SSH thủ công nếu nền tảng hỗ trợ.

### 19.3. Không cài SSH server trong mọi container

Container ứng dụng thông thường nên chạy tiến trình dịch vụ chính và được quản trị qua orchestration/observability. Cài `sshd` vào mỗi image tạo thêm daemon, port, account, keys và attack surface; đồng thời làm mờ ranh giới giữa quản trị host và vận hành workload.

Nếu một use case thật sự cần SSH trong container (ví dụ hệ thống legacy), phải có lý do, identity riêng, network boundary, key rotation và policy rõ ràng; không biến thành mặc định cho mọi workload.

## 20. Không để CI/CD trở thành tài khoản root dùng chung

Pipeline có thể cần deploy hoặc cập nhật host, nhưng không nên giữ private key root dài hạn trong biến môi trường của runner.

Ưu tiên:

- Identity federation hoặc credential ngắn hạn.
- SSH certificate có principal và thời hạn rõ.
- Command wrapper cố định.
- Runner riêng cho môi trường nhạy cảm, cô lập job không tin cậy.
- Quyền theo host group/môi trường.
- Không dùng lại credential giữa staging và production.
- Secret store có audit và rotation.
- Ghi lại artifact/release/job ID liên quan lệnh quản trị.

Nếu pipeline cần restart container runtime, hãy xác định có thể dùng automation/controller chuyên biệt hoặc API quản trị hạn quyền không. Nếu phải dùng `sudo`, giới hạn đúng command và đối số; không cho pipeline shell root tổng quát.

## 21. Nhật ký SSH: xác thực và phiên đăng nhập

Nguồn log tùy distro và cấu hình:

- systemd journal: unit thường là `sshd` hoặc `ssh`.
- Debian/Ubuntu thường có `/var/log/auth.log`.
- Một số hệ thống RHEL-family thường có `/var/log/secure`.
- Audit subsystem có thể ghi loại sự kiện liên quan user authentication/session.
- Identity provider/bastion có log riêng.

### 21.1. Lệnh xem log chỉ đọc

```bash
# Tên unit tùy distro:
sudo journalctl -u sshd --since "1 hour ago" --no-pager
sudo journalctl -u ssh --since "1 hour ago" --no-pager

# Nếu hệ thống ghi auth log vào file:
sudo grep -Ei 'sshd|sudo|pam' /var/log/auth.log
sudo grep -Ei 'sshd|sudo|pam' /var/log/secure
```

Không phải mọi file đều tồn tại; chọn nguồn phù hợp với distro. Khi đọc log production, tránh xuất dữ liệu rộng không liên quan hoặc secrets vào ticket công khai.

### 21.2. Ví dụ bản ghi SSH

```text
Dec 14 08:15:02 node-01 sshd[2841]: Accepted publickey for operator from 192.0.2.25 port 53122 ssh2: ED25519 SHA256:...
Dec 14 08:15:03 node-01 sshd[2841]: pam_unix(sshd:session): session opened for user operator
Dec 14 08:41:18 node-01 sshd[2841]: pam_unix(sshd:session): session closed for user operator
```

Cách đọc:

- `Accepted publickey`: xác thực public key được chấp nhận.
- `operator`: tài khoản đăng nhập.
- IP/port: nguồn kết nối được server ghi nhận.
- Fingerprint: định danh public key ở dạng fingerprint; so với inventory.
- Session opened/closed: dấu mốc vòng đời phiên, nếu PAM/session logging được cấu hình.

Một dòng Accepted **không chứng minh** người dùng đã thực hiện hành động quản trị nào; cần ghép với sudo/audit/session records.

### 21.3. Ví dụ đăng nhập thất bại

```text
Dec 14 08:18:44 node-01 sshd[2910]: Failed publickey for invalid user deploy from 198.51.100.44 port 42010 ssh2
```

Đây là ví dụ minh họa. Cần xác định nguồn có phải scanner hợp lệ, IP NAT của bastion, máy quản trị hay nguồn không mong muốn. Nhiều lần thất bại có thể là dò quét, nhưng một lần thất bại chưa đủ kết luận đã có xâm nhập.

### 21.4. Trường cần nối khi điều tra

- Hostname/instance ID/node.
- Timestamp, timezone và clock sync.
- Username, source IP/port, authentication method.
- Key fingerprint hoặc certificate principal/serial khi log có.
- PID/session ID/TTY nếu được ghi.
- PAM result, account state và MFA provider event.
- Sudo command, working directory và exit status nếu có.
- Change ticket, on-call record hoặc automation job ID.

## 22. Nhật ký sudo và hoạt động đặc quyền

Một đăng nhập SSH thành công chỉ mở phiên. Các hành động đặc quyền thường được thực hiện sau đó qua `sudo`.

### 22.1. Ví dụ sudo log

```text
Dec 14 08:22:10 node-01 sudo[3012]: operator : TTY=pts/2 ; PWD=/home/operator ; USER=root ; COMMAND=/usr/bin/systemctl status containerd
```

Các trường thường thấy:

- Người gọi: `operator`.
- TTY và thư mục làm việc.
- User đích: `root`.
- Command được gọi.

Định dạng cụ thể phụ thuộc phiên bản sudo, syslog/journald và cấu hình. Log command không nhất thiết ghi toàn bộ output hoặc mọi hành vi của tiến trình con.

### 22.2. Lệnh đọc lịch sử phiên

```bash
last -ai
who
w
sudo -l
```

`last` đọc dữ liệu login accounting nếu được duy trì; `who`/`w` hiển thị session hiện tại theo nguồn hệ thống. Không có dữ liệu không đồng nghĩa chưa từng đăng nhập nếu accounting không được bật, file đã rotate hoặc retention hết.

### 22.3. Auditd và sudo

Nếu host dùng Linux Audit, có thể tra các loại event được cấu hình thu thập:

```bash
sudo ausearch -m USER_AUTH,USER_LOGIN,USER_START,USER_END,USER_CMD,EXECVE -ts recent -i
```

Các record liên quan một audit event có thể được chia thành nhiều dòng và chia sẻ timestamp/serial. Cần ghép event theo ID thay vì đọc một dòng đơn lẻ. Loại record có mặt tùy audit rules, PAM, sudo plugin, kernel và distro.

**Không có `EXECVE` event không chứng minh không có command**, nếu audit rules không ghi loại đó. Muốn audit command đáng tin cậy, phải thiết kế policy, test và bảo vệ audit pipeline.

## 23. Theo dõi tài khoản và nhóm đặc quyền

Kiểm kê định kỳ giúp phát hiện quyền tồn dư hoặc tài khoản không rõ owner.

### 23.1. Các lệnh quan sát

```bash
# Tài khoản và shell từ NSS:
getent passwd

# Các nhóm cần xem xét; tên tùy distro:
getent group sudo
getent group wheel
getent group ssh-admins

# Chi tiết một user:
id operator
getent passwd operator

# Quyền sudo của chính user:
sudo -l
```

Danh sách toàn bộ user có thể lớn và chứa thông tin nội bộ. Chỉ xuất phạm vi cần thiết và lưu ở nơi có kiểm soát.

### 23.2. Tìm tài khoản có UID 0

Trong Linux, có thể tồn tại nhiều entry có UID 0 dù tên không phải `root`. Kiểm tra các tài khoản UID 0 là một bước rà soát:

```bash
getent passwd | awk -F: '$3 == 0 {print $1 ":" $3 ":" $7}'
```

Không xóa entry ngay khi phát hiện. Xác minh nguồn quản lý, chức năng hệ thống và owner trước. UID 0 ngoài `root` có thể là cấu hình sai hoặc ngoại lệ legacy cần điều tra.

### 23.3. Tài khoản không tương tác

Service accounts nên được phân loại dựa trên shell, owner, process/service unit và nhu cầu đăng nhập. `nologin`/`false` hữu ích nhưng không đủ; còn phải xem SSH authorized keys, sudoers, group membership, PAM và quyền file.

### 23.4. Tài khoản không hoạt động

Một tài khoản không đăng nhập trong thời gian dài có thể là tài khoản service hoặc tài khoản cũ. Không xóa dựa trên “last login” duy nhất. Đối chiếu inventory, owner, dependency, automation và change process; sau đó thu hồi theo quy trình có rollback.

## 24. Giới hạn mạng và chống dò quét SSH

SSH nên chỉ lắng nghe trên interface cần thiết và được firewall giới hạn tới nguồn quản trị.

### 24.1. Quan sát listener

```bash
ss -tlnp
```

Lệnh này cho thấy socket TCP đang lắng nghe theo quyền và namespace quan sát. Cần xác định sshd đang bind vào địa chỉ nào và có nhiều instance/port không.

### 24.2. Firewall và security group

Các cơ chế có thể gồm:

- Cloud security groups/NSG chỉ cho nguồn quản trị.
- Host firewall `nftables`/`iptables`/`firewalld`/`ufw`.
- VPN hoặc zero-trust access gateway.
- Bastion chỉ cho phép kết nối tới node cần thiết.
- Segmentation giữa mạng workload và management plane.

Kiểm tra bằng lệnh phù hợp với hệ thống; không tự flush firewall hoặc thêm rule mở rộng khi đang remote.

### 24.3. Rate limiting và công cụ chống brute-force

Công cụ như Fail2ban có thể đọc log và tạm chặn nguồn có hành vi đăng nhập thất bại theo rule. Đây là **lớp bổ sung**, không thay MFA, key management, firewall và patching. NAT/shared egress có thể khiến chặn IP ảnh hưởng người dùng hợp lệ; lockout theo tài khoản cũng có thể bị lạm dụng để gây từ chối dịch vụ.

## 25. Bảo vệ SSH configuration và file quyền cao

Các file nhạy cảm thường gồm:

- `/etc/ssh/sshd_config` và các file được include.
- `/etc/sudoers` và `/etc/sudoers.d/*`.
- `/etc/passwd`, `/etc/shadow`, `/etc/group`, `/etc/gshadow`.
- PAM stack trong `/etc/pam.d/`.
- SSH host private keys trong `/etc/ssh/`.
- `authorized_keys`, user SSH config và CA trust.
- Cấu hình SSSD/identity agent và secret provider.

Cần:

- Owner/group/mode phù hợp với distro và dịch vụ.
- Chỉ quản trị viên được phê duyệt mới sửa.
- Theo dõi thay đổi bằng configuration management và audit.
- Không commit private key, password hash hoặc recovery secret vào repository.
- Backup bảo vệ quyền truy cập; backup file nhạy cảm cũng phải được mã hóa và giới hạn owner.
- Review diff trước khi deploy và có rollback.

### 25.1. Kiểm tra quyền file chỉ đọc

```bash
stat -c '%A %a %U:%G %n' \
  /etc/ssh/sshd_config \
  /etc/sudoers \
  /etc/passwd \
  /etc/shadow
```

Đường dẫn và quyền mong đợi phụ thuộc distro; `/etc/shadow` phải được bảo vệ chặt hơn file tài khoản công khai. Không tự thay mode chỉ để khớp một ví dụ trên Internet.

## 26. Host access và Kubernetes/container: tránh nhập nhằng

Một môi trường Kubernetes có nhiều cách thao tác workload. Cần dùng đúng đường quản trị:

| Nhu cầu | Công cụ/đường truy cập | Kiểm soát |
|---|---|---|
| Xem Pod, Deployment, Events | Kubernetes API / `kubectl get`, `describe` | Kubernetes RBAC |
| Xem stdout/stderr container | `kubectl logs` | `pods/log` RBAC, central logging |
| Chạy lệnh trong container | `kubectl exec` | `pods/exec` RBAC, audit |
| Quản trị kernel, kubelet, runtime | Host management/SSH hoặc cloud/OS access | SSH, IAM, sudo, host audit |
| Quản trị VM/node lifecycle | Cloud console/API | Cloud IAM, MFA, audit |
| Quản trị image/registry | Registry API/CI identity | Registry IAM, token scope, provenance |

Không đưa SSH private key của node vào Pod để developer có thể “ssh vào container”. Không cấp root host chỉ để chạy một lệnh ứng dụng. Nếu cần debug node, dùng quy trình platform được phê duyệt, có giới hạn node/namespace và ghi audit.

### 26.1. Quyền root trên node có thể ảnh hưởng workload

Root trên host có thể có khả năng đọc hoặc thay đổi file, cấu hình runtime, volume mount hoặc tiến trình theo điều kiện hệ thống. Do đó SSH/sudo policy của node là một phần của **container security boundary**, không chỉ là quản trị Linux chung.

### 26.2. `kubectl exec` không phải SSH và không cấp root host

`kubectl exec` tạo command trong container theo cấu hình/runtime và quyền API. UID trong container có thể là non-root hoặc root trong user namespace. Quyền đó không tự biến thành quyền SSH/sudo trên node.

## 27. Bảo vệ automation và secrets quản trị

Credential quản trị thường xuất hiện trong CI/CD, configuration management, backup và script vận hành. Đây là nguồn rủi ro lớn nếu credential tồn tại lâu dài.

### 27.1. Tránh static private key dài hạn

Ưu tiên:

- Identity federation hoặc credential ngắn hạn.
- SSH certificate có principal và thời hạn rõ.
- Hardware-backed credentials cho người vận hành.
- Secret manager có audit và rotation.
- Tài khoản automation riêng, scope theo host group.
- Runner/job được cô lập và chỉ nhận credential khi cần.

### 27.2. Không đặt secret trên command line

Command line có thể xuất hiện trong process listings, audit logs hoặc CI logs. Tránh truyền password/token dưới dạng argument. Dùng secret manager, file descriptor hoặc cơ chế credential được công cụ hỗ trợ và bảo vệ.

### 27.3. Quản lý secret cho `sudo` và SSH

- Không dùng chung private key của admin.
- Không lưu passphrase trong file plain text.
- Không ghi token vào `authorized_keys` comment hoặc shell history.
- Không đặt private key trong Docker build context/image.
- Rotate credential nếu log/artifact có nguy cơ chứa dữ liệu nhạy cảm.
- Kiểm tra backup, cache, runner workspace và artifact retention.

## 28. Break-glass: khôi phục mà vẫn có kiểm soát

Khi IdP, bastion hoặc MFA provider không khả dụng, đội vận hành có thể cần truy cập trực tiếp để khôi phục. Cơ chế khẩn cấp phải được thiết kế **trước sự cố**.

### 28.1. Quy trình mẫu

1. Người yêu cầu mở incident/change khẩn cấp và nêu host/phạm vi.
2. Người phê duyệt xác minh nhu cầu và người sử dụng.
3. Credential được lấy từ vault hoặc cơ chế bảo quản có kiểm soát.
4. Truy cập qua console/serial hoặc SSH hạn chế theo playbook.
5. Mọi lệnh đặc quyền được ghi lại bằng audit/session logging nếu khả thi.
6. Sau khi hoàn tất, kết thúc session, rotate credential nếu cần và thu hồi quyền tạm.
7. Security/platform review log, thay đổi host và các hoạt động trong thời gian khẩn cấp.

### 28.2. Kiểm thử break-glass

Diễn tập định kỳ:

- IdP không khả dụng.
- Bastion mất kết nối.
- Host cần khôi phục ngoài giờ.
- Một SSH key bị lộ.
- Người giữ credential khẩn cấp vắng mặt.

Không lưu credential duy nhất trong một két mà không có người thay thế hoặc không có cách truy cập khi hệ thống quản lý vault gặp sự cố.

## 29. Giám sát và phát hiện truy cập quản trị bất thường

Một hệ thống tốt không chỉ ghi login thành công mà còn phát hiện **thay đổi quyền và hành vi sau login**.

| Tín hiệu | Vì sao đáng chú ý | Nguồn xác minh |
|---|---|---|
| Login từ nguồn/thiết bị mới | Có thể là hoạt động hợp lệ hoặc credential bị lạm dụng | IdP/MFA, VPN, SSH logs, asset inventory |
| Login root trực tiếp | Trái baseline nếu root SSH bị cấm | sshd effective config, auth logs |
| Nhiều lần auth thất bại | Dò quét, cấu hình client sai hoặc brute-force | SSH logs, firewall, access gateway |
| Public key mới trong `authorized_keys` | Có thể là cấp quyền hợp lệ hoặc persistence | File integrity/audit, change ticket, fingerprint |
| Thành viên mới trong `sudo`/`wheel`/`ssh-admins` | Tăng phạm vi quản trị | Directory audit, config management |
| Sudo command bất thường | Có thể thay host policy/runtime hoặc dữ liệu | sudo logs, audit EXECVE, session record |
| Sửa `sshd_config`, PAM hoặc sudoers | Thay đổi đường xác thực/quyền | File integrity, audit, configuration diff |
| Dừng audit/log agent | Có thể làm mất khả năng quan sát | systemd, host telemetry, SIEM health |
| SSH vào node ngoài giờ/không có change | Cần đối chiếu on-call và automation | Bastion, IdP, change system, node auth |
| Đăng nhập sau khi nhân sự rời tổ chức | Dấu hiệu quyền chưa thu hồi | HR/IdP lifecycle, host key inventory |

### 29.1. Baseline theo vai trò

Không phải mọi SSH login ngoài giờ đều là tấn công; on-call có thể cần truy cập. Hệ thống nên biết lịch trực, nhóm host, danh tính và change context để giảm false positive. Nhưng exception phải có owner và thời hạn, không nên tạo allowlist vô hạn.

### 29.2. Bảo vệ log

- Gửi auth/sudo/audit logs tới hệ thống tập trung.
- Tài khoản quản trị host không nên có quyền xóa/sửa bản sao log tập trung.
- Đồng bộ thời gian qua nguồn đáng tin.
- Cảnh báo khi log pipeline ngừng nhận event.
- Giới hạn quyền truy cập log vì có thể chứa IP, username, command và thông tin nhạy cảm.
- Có retention phù hợp và quy trình bảo toàn bằng chứng.

## 30. Ứng phó khi nghi ngờ tài khoản quản trị bị lộ

### Bước 1 — Xác định danh tính và phạm vi

- Username, UID, nhóm, sudoers và nguồn IdP.
- SSH key fingerprint/certificate serial/principal.
- Bastion/client/source IP và host đích.
- Session ID/PID/TTY, thời điểm login.
- Lệnh sudo, shell/session record và thay đổi file/service.

### Bước 2 — Hạn chế khả năng tiếp tục sử dụng

Tùy mức độ và playbook:

- Vô hiệu hóa hoặc tạm khóa danh tính tại nguồn quản lý.
- Thu hồi SSH certificate/key và quyền bastion.
- Xóa key không hợp lệ khỏi host sau khi bảo toàn bằng chứng.
- Thu hẹp group/sudo membership.
- Kết thúc session đang hoạt động theo quy trình được duyệt.
- Rotate credential có thể đã bị truy cập.

Không chỉ đổi password nếu private key/certificate hoặc session còn hiệu lực.

### Bước 3 — Bảo toàn bằng chứng

Thu thập:

- SSH auth logs, PAM/SSSD, IdP/MFA, bastion.
- sudo logs, Linux Audit, journal và file integrity events.
- `authorized_keys`, host key fingerprints, `sshd_config`, sudoers diff.
- systemd service/process/network changes.
- Kubernetes audit, kubelet/runtime events, cloud IAM, secrets/registry logs.
- Image digest/release/job IDs nếu hoạt động liên quan CI/CD.

Không xuất private key, token hoặc secret thô vào incident ticket.

### Bước 4 — Xác định hành động đã thực hiện

Đối chiếu sudo command, shell/session record, audit và thay đổi file/service. Tìm dấu hiệu:

- Tạo tài khoản hoặc thêm SSH key mới.
- Thay đổi sudoers/PAM/sshd.
- Thay đổi container runtime/kubelet.
- Truy cập secrets/volume hoặc registry credentials.
- Thay đổi firewall/network, audit agent hoặc log pipeline.
- Tạo persistence/service/cron job không được phê duyệt.

### Bước 5 — Khôi phục host tin cậy

Nếu có bằng chứng host compromise, cân nhắc rebuild/reprovision từ image/baseline tin cậy thay vì chỉ xóa một file đáng ngờ. Rotate credentials liên quan, kiểm tra workload trên node, xác minh kernel/runtime và triển khai lại theo quy trình chuẩn.

### Bước 6 — Hậu kiểm

Ghi timeline, nguyên nhân ban đầu, khoảng thời gian phơi bày, tài nguyên bị truy cập, quyền cần thu hồi, khoảng trống logging và biện pháp ngăn tái diễn.

## 31. Thực hành an toàn A — Kiểm kê cấu hình SSH hiện tại

> **Môi trường:** Linux host/lab mà bạn được phép quản trị. Các lệnh trong phần này dùng để quan sát. Không sửa cấu hình trên node production trong bài thực hành.

### 31.1. Xem effective configuration

```bash
sudo sshd -t
sudo sshd -T
sudo sshd -T -C user=operator,addr=192.0.2.25,host=node01.example.internal
```

Ghi lại các giá trị liên quan:

- `permitrootlogin`
- `pubkeyauthentication`
- `passwordauthentication`
- `kbdinteractiveauthentication`
- `authenticationmethods`
- `allowgroups`/`allowusers`
- `allowagentforwarding`
- `allowtcpforwarding`
- `x11forwarding`
- `permituserenvironment`
- `usepam`

Nếu `sshd -t` báo lỗi, không tiếp tục reload/restart. `sshd -T` phản ánh cấu hình mà daemon phân tích; phải dùng context phù hợp nếu có `Match` blocks.

### 31.2. Xem port/listener và service

```bash
ss -tlnp
systemctl status sshd
systemctl status ssh
```

Một trong hai service name có thể không tồn tại tùy distro. Không kết luận SSH không chạy chỉ vì kiểm tra nhầm tên unit.

## 32. Thực hành an toàn B — Kiểm kê tài khoản và quyền sudo

```bash
getent passwd operator
id operator
getent group ssh-admins
getent group sudo
getent group wheel

sudo -l -U operator
```

Ghi nhận:

- Tài khoản có shell đăng nhập hay không.
- Nhóm nào cho phép SSH/sudo.
- Các command được phép và user đích.
- Có `NOPASSWD`, wildcard hoặc quyền shell tổng quát không.
- Quyền đến từ local file hay directory service nếu có thông tin.

Không sửa group hoặc sudoers trong bài thực hành này. Nếu phát hiện quyền dư, ghi ticket với owner/approver và phạm vi thu hồi.

## 33. Thực hành an toàn C — Đọc log SSH và sudo

```bash
# Journal; chọn unit có trên hệ thống:
sudo journalctl -u sshd --since "30 minutes ago" --no-pager
sudo journalctl -u ssh --since "30 minutes ago" --no-pager

# Audit nếu subsystem và record types đã được cấu hình:
sudo ausearch -m USER_AUTH,USER_LOGIN,USER_START,USER_END,USER_CMD,EXECVE -ts recent -i
```

Chọn một sự kiện login thành công và một sudo event, nối theo timestamp, username, TTY/session/PID khi có. Đánh dấu các trường không có trong log thay vì tự điền bằng suy đoán.

### 33.1. Bảng kết quả thực hành

| Câu hỏi | Bằng chứng | Kết quả |
|---|---|---|
| SSH có cho root login không? | `sshd -T` trong context phù hợp | … |
| Password auth có bật không? | Effective config | … |
| MFA đang ở đâu trong luồng? | PAM/IdP/access gateway | … |
| Ai thuộc nhóm SSH? | `getent group`/IdP | … |
| Ai có sudo? | `sudo -l`, sudoers/group policy | … |
| Login gần nhất từ nguồn nào? | SSH/auth logs | … |
| Sudo command nào được thực hiện? | sudo/audit logs | … |
| Log có tập trung và bảo vệ không? | SIEM/agent health | … |
| Break-glass đã diễn tập chưa? | Runbook/test record | … |

## 34. Thực hành an toàn D — Quy trình thay đổi SSH trong staging

Bài này mô phỏng **quy trình kiểm soát**, không yêu cầu áp thay đổi vào production.

1. Tạo một host staging có console/serial access hoạt động.
2. Ghi cấu hình hiện tại và danh sách user được phép SSH.
3. Chuẩn bị tài khoản thử nghiệm có key/MFA và sudo tối thiểu.
4. Soạn drop-in SSH config theo policy của tổ chức.
5. Chạy `sshd -t` và `sshd -T -C ...`.
6. Giữ phiên SSH hiện tại mở, mở phiên mới bằng tài khoản thử nghiệm.
7. Xác minh MFA, source restriction, forwarding policy và sudo.
8. Kiểm tra log server và identity provider.
9. Diễn tập rollback qua console nếu phiên mới thất bại.
10. Ghi bằng chứng và owner trước khi đưa thay đổi qua change process.

Không khóa root/disable password trên máy duy nhất trước khi xác minh tài khoản quản trị mới và break-glass hoạt động.

## 35. Bảng phân tích tình huống

| Tình huống | Kết luận ban đầu | Việc cần xác minh |
|---|---|---|
| Root login bị từ chối qua SSH | Có thể `PermitRootLogin no` đang có hiệu lực | `sshd -T`, auth logs, đường sudo hợp lệ |
| Public key bị từ chối | Có thể key không được tin hoặc file permission không an toàn | Fingerprint, `authorized_keys`, `StrictModes`, account/PAM |
| Người dùng login được nhưng sudo bị từ chối | Authentication thành công, authorization sudo chưa cấp | `sudo -l`, group, sudoers và directory policy |
| Automation không đăng nhập được sau MFA update | Luồng auth hoặc phương thức không tương thích | `AuthenticationMethods`, PAM, certificate, expiry |
| Bastion login thành công nhưng node từ chối | Đường mạng/host authorization/host key có thể khác | Bastion logs, node logs, group/AllowGroups, firewall |
| Host key thay đổi | Có thể rebuild hợp lệ hoặc rủi ro giả mạo | Cloud instance identity, provisioning record, fingerprint |
| Service account có SSH key | Có thể tồn tại đường đăng nhập tương tác ngoài thiết kế | Owner, purpose, shell, sudo, key source, process |
| Login thành công nhưng không có sudo log | Có thể chưa chạy sudo hoặc log pipeline thiếu | Session record, audit config, retention |

## 36. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| “Tắt root SSH là không còn quyền root.” | Người dùng vẫn có thể có sudo hoặc đường quản trị khác; phải kiểm soát toàn bộ privilege path. |
| “Có SSH key là an toàn hơn mọi password.” | Key cần được bảo vệ, có thể bị đánh cắp; MFA/certificate/endpoint security vẫn quan trọng. |
| “Đổi port SSH là hardening đủ.” | Chỉ thay đổi bề mặt dò quét đơn giản; không thay MFA, firewall, patching, authorization. |
| “Một tài khoản admin dùng chung dễ quản lý.” | Mất attribution và khó thu hồi quyền từng người; tăng blast radius. |
| “Bastion làm mọi node an toàn.” | Bastion là điểm truy cập tập trung và cũng là tài sản trọng yếu cần hardening/audit. |
| “MFA đồng nghĩa có quyền sudo.” | MFA xác thực; sudoers quyết định command được phép. |
| “Tài khoản service có shell nologin là hết rủi ro.” | Còn key, group, sudo, file access, service API và credential. |
| “Không thấy SSH log là không có login.” | Có thể đọc sai node, log không bật, retention hết hoặc pipeline lỗi. |
| “SSH login thành công chứng minh người dùng đã thay đổi host.” | Cần sudo/audit/session evidence để biết hành động sau login. |
| “Khóa password root sẽ thu hồi mọi quyền root.” | SSH key, sudo, PAM, console và break-glass có thể là đường khác. |
| “`kubectl exec` tương đương SSH node.” | Một bên là quyền Kubernetes API vào container, bên kia là quyền Linux host. |
| “`NOPASSWD: ALL` chỉ tiện cho automation.” | Có thể tương đương quyền root rộng; phải giới hạn command và identity. |

## 37. Checklist nghiệm thu bảo vệ truy cập quản trị

### Danh tính và vòng đời

- [ ] Mỗi người vận hành có danh tính cá nhân; không dùng chung tài khoản admin.
- [ ] Service accounts không được dùng SSH tương tác nếu không có use case được duyệt.
- [ ] Nhóm SSH/sudo được quản lý tập trung và có owner.
- [ ] Quyền có lý do, approver, phạm vi host/môi trường và thời hạn review.
- [ ] Quy trình thu hồi account, keys, certificates, groups và active sessions đã được định nghĩa.
- [ ] Break-glass được lưu giữ, cảnh báo và diễn tập.

### SSH và host trust

- [ ] SSH chỉ mở trên interface/mạng quản trị cần thiết.
- [ ] Root SSH login bị hạn chế theo policy.
- [ ] Phương thức auth mạnh, MFA hoặc certificate ngắn hạn được áp dụng phù hợp.
- [ ] Password/keyboard-interactive được cấu hình đúng với MFA design, không có fallback yếu ngoài ý muốn.
- [ ] User keys có fingerprint, owner, mục đích, rotation/revocation.
- [ ] Host keys/certificates được xác minh qua nguồn tin cậy.
- [ ] Agent forwarding, TCP forwarding, X11 và tunnel bị tắt nếu không cần.
- [ ] OpenSSH/PAM được cập nhật bản vá.

### Sudo và quyền đặc quyền

- [ ] Sudoers được chỉnh qua `visudo`/công cụ kiểm tra tương ứng.
- [ ] Quyền cấp theo command/argument và user đích tối thiểu.
- [ ] Không có `NOPASSWD: ALL` hoặc wildcard rộng ngoài ngoại lệ được duyệt.
- [ ] Tài khoản root không dùng cho hoạt động hàng ngày.
- [ ] Tài khoản UID 0 ngoài root được kiểm kê và giải thích.
- [ ] Group membership và sudo rights được review định kỳ.
- [ ] Có audit command đặc quyền và bảo vệ log tập trung.

### Node/container/Kubernetes

- [ ] SSH node tách biệt với Kubernetes API và container exec permissions.
- [ ] Developer không cần root host để debug ứng dụng thông thường.
- [ ] Runtime socket, kubelet config, hostPath và secrets được bảo vệ.
- [ ] CI/CD không giữ static root private key dài hạn.
- [ ] Node management network được phân đoạn.
- [ ] Có telemetry để phát hiện key mới, sudoers/PAM/sshd changes và login bất thường.
- [ ] Có playbook điều tra host compromise và ảnh hưởng workload cùng node.

## 38. Mẫu yêu cầu cấp quyền quản trị

```text
ACCESS-REQUEST-ID:
Người yêu cầu / danh tính:
Loại: human / automation / break-glass
Mục đích nghiệp vụ:
Host / node pool / cluster / environment:
Thời gian bắt đầu:
Thời gian hết hạn hoặc ngày review:
Nhóm SSH cần thiết:
Phương thức xác thực: MFA / SSH certificate / key
Sudo commands cần thiết:
Có cần root shell không? Vì sao?
Nguồn truy cập: bastion / VPN / access gateway
Log cần có: auth / sudo / audit / session
Owner hệ thống:
Approver:
Kế hoạch thu hồi:
Bằng chứng nghiệm thu:
```

Không điền private key, passphrase, MFA seed hoặc recovery code vào biểu mẫu.

## 39. Thuật ngữ quan trọng

- **SSH:** giao thức truy cập shell từ xa có mã hóa và xác thực.
- **`sshd`:** SSH server daemon trên host.
- **User key:** public/private key pair dùng để xác thực người dùng.
- **Host key:** key giúp client xác minh SSH server.
- **`authorized_keys`:** danh sách public keys và tùy chọn được chấp nhận cho một tài khoản.
- **SSH certificate:** credential được CA ký, có principal và thời hạn.
- **SSH CA:** tổ chức/cơ chế ký certificate cho user hoặc host.
- **MFA:** xác thực đa yếu tố, kết hợp các yếu tố độc lập.
- **PAM:** framework tích hợp authentication/account/session policy trên Linux.
- **SSSD:** daemon tích hợp danh tính/nhóm từ directory services.
- **Bastion:** host/gateway trung gian cho truy cập quản trị.
- **`sudo`:** cơ chế chạy command với danh tính/quyền của user khác theo policy.
- **`sudoers`:** chính sách quyết định ai được chạy command nào và dưới danh tính nào.
- **Break-glass:** đường truy cập khẩn cấp có kiểm soát để khôi phục vận hành.
- **Agent forwarding:** chuyển tiếp khả năng sử dụng SSH agent qua kết nối remote.
- **Host key verification:** kiểm tra danh tính server trước khi tin cậy phiên SSH.
- **Just-in-time access:** cấp quyền gần thời điểm cần dùng và thu hồi/hết hạn sau đó.
- **Privileged account:** tài khoản có quyền cao như root hoặc sudo/admin.
- **Audit trail:** chuỗi sự kiện cho phép truy vết ai đã làm gì, khi nào, ở đâu.
- **Least privilege:** chỉ cấp quyền cần thiết cho nhiệm vụ, trong phạm vi và thời gian cần thiết.
- **Blast radius:** phạm vi hệ thống/dữ liệu có thể bị ảnh hưởng nếu danh tính bị xâm nhập.

## 40. Kết luận: quản trị host phải có danh tính, giới hạn và bằng chứng

Bảo vệ host trong môi trường container bắt đầu bằng việc **giảm số đường truy cập có quyền cao và kiểm soát chặt từng đường còn lại**. SSH phải xác thực cả người dùng lẫn máy chủ; tài khoản cần owner và vòng đời; `sudo` phải giới hạn theo nhiệm vụ; root và break-glass phải được bảo vệ; logs phải đủ để nối login với thao tác đặc quyền.

Hãy áp dụng năm nguyên tắc:

1. **Danh tính cá nhân, không chia sẻ:** mỗi người và mỗi automation có credential riêng, dễ thu hồi và kiểm toán.
2. **Xác thực mạnh và host trust:** MFA/certificate phù hợp, private key được bảo vệ, host key được xác minh.
3. **Nâng quyền có giới hạn:** dùng `sudo` theo command, argument, user đích và thời hạn; tránh root shell thường trực.
4. **Đường truy cập có kiểm soát:** management network, bastion/access gateway, firewall và chính sách forwarding.
5. **Có thể chứng minh và khôi phục:** tập trung auth/sudo/audit logs, diễn tập break-glass, thu hồi credential và rebuild host khi cần.

**Thông điệp cốt lõi:** SSH chỉ mở một phiên được xác thực; nó không nên trở thành quyền root vô điều kiện. Bằng cách quản lý danh tính, key, sudo, host trust, mạng quản trị và audit như một chuỗi kiểm soát thống nhất, đội DevSecOps có thể bảo vệ node chạy container, giảm blast radius của credential bị lộ và duy trì khả năng vận hành an toàn khi có sự cố.

