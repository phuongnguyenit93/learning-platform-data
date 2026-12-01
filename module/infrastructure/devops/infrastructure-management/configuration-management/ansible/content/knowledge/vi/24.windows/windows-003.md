# Chuẩn bị PowerShell, kết nối và cơ chế xác thực

> **Chương:** Windows  
> **Phạm vi module:** `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE` — làm chủ tự động hóa cấu hình hạ tầng bằng Ansible thông qua inventory, kết nối, playbook, module và biến Jinja2; kết hợp roles, collections, Ansible Vault, kiểm tra thay đổi và vận hành nhất quán trên nhiều máy.

## 1. Vì sao cần chuẩn bị riêng cho Windows?

Trước khi Ansible cài tính năng Windows Server, tạo thư mục, thay đổi Registry hoặc quản lý Windows Service, máy điều khiển (controller) phải **kết nối, xác thực và thực thi được tác vụ trên máy Windows**. Khác với mô hình Linux thường dùng SSH, hệ thống Windows hay được quản trị từ xa bằng **Windows Remote Management (WinRM)** và **PowerShell**.

Một lệnh `ansible.windows.win_ping` chỉ thành công khi các lớp phụ thuộc phối hợp đúng:

1. Controller có Ansible, collection `ansible.windows` và thư viện hỗ trợ kết nối.
2. Inventory trỏ đến đúng hostname/FQDN, cổng và connection plugin.
3. WinRM service/listener trên máy Windows đang hoạt động, firewall cho phép nguồn truy cập.
4. TLS certificate hợp lệ nếu kết nối bằng HTTPS.
5. Windows xác thực danh tính được khai báo qua NTLM, Kerberos hoặc phương thức cho phép khác.
6. Tài khoản có quyền sử dụng endpoint remoting và chạy module PowerShell.

Bài học tập trung vào **chuẩn bị PowerShell, kết nối và cơ chế xác thực**. Chúng ta sẽ tạo một cấu hình lab có thể kiểm chứng, rồi phân tích những tình huống phát sinh trong production. Bài này chưa thực hiện thay đổi cấu hình ứng dụng trên Windows.

### Kết quả học tập

Sau bài học, bạn có thể:

- Phân biệt PowerShell, WinRM, PSRP, SSH và các loại plugin/module Ansible liên quan.
- Kiểm tra PowerShell và WinRM trên Windows, chuẩn bị listener HTTPS và phạm vi firewall.
- Chọn NTLM hoặc Kerberos có căn cứ, hiểu giới hạn của Basic, CredSSP và certificate authentication.
- Cấu hình inventory, secrets bằng Ansible Vault và collection `ansible.windows` trên controller.
- Kiểm chứng `win_ping` và các tác vụ PowerShell chỉ đọc mà không sửa cấu hình máy.
- Phân loại lỗi mạng, TLS, xác thực, quyền và runtime, tránh thay đổi bảo mật tràn lan.
- Thiết lập quy trình kiểm tra trước khi triển khai trên nhiều Windows host.

## 2. Các lớp trong kiến trúc Ansible quản lý Windows

~~~mermaid
flowchart LR
    A["Ansible controller (Linux)\nansible-core + ansible.windows"] --> B["Connection plugin\nwinrm / psrp / ssh"]
    B -->|"HTTPS, thường TCP 5986"| C["WinRM listener trên Windows"]
    C --> D["Xác thực NTLM / Kerberos"]
    D --> E["PowerShell chạy module Windows"]
    E --> F["Service, file, Registry, feature"]
    G["Inventory + Vault"] --> A
~~~

Trong mô hình chính của bài, controller Linux chạy Ansible, mở kết nối tới máy Windows qua WinRM HTTPS, sau đó thực thi module Windows. Inventory chứa danh sách host và thông số kết nối; Ansible Vault bảo vệ dữ liệu nhạy cảm ở trạng thái lưu trữ.

| Thành phần | Nhiệm vụ | Ví dụ |
|---|---|---|
| Inventory | Chọn máy, connection, user, cổng | `hosts.yml` và `group_vars/windows` |
| Connection plugin | Thiết lập phiên từ controller tới máy đích | `ansible_connection: winrm` |
| Authentication | Chứng minh danh tính tài khoản Windows | NTLM, Kerberos |
| PowerShell | Thực thi phần lớn module Windows | Windows PowerShell 5.1 trên Windows Server hiện đại |
| Collection | Cung cấp module Windows cho playbook | `ansible.windows.win_ping` |
| Ansible Vault | Mã hóa dữ liệu như password trong repository | `vault_windows_password` |

**Phân biệt ba cơ chế thường bị nhầm:** xác thực (authentication) xác định bạn là ai; phân quyền (authorization) quyết định bạn làm được gì; mã hóa kênh truyền (TLS) bảo vệ kết nối và giúp xác minh danh tính server. Bật HTTPS không tự cấp quyền Administrator, còn nhập đúng mật khẩu không tự sửa lỗi chứng chỉ TLS.

### 2.1. WinRM, PSRP và SSH

| Lựa chọn | Connection plugin | Yêu cầu chính | Khi nào xem xét |
|---|---|---|---|
| **WinRM** | `winrm` | Windows WinRM service/listener; `pywinrm` trên controller | Lựa chọn thông dụng khi quản lý Windows từ Ansible |
| **PSRP** | `psrp` | PowerShell Remoting; thường dùng `pypsrp` | Khi cần dùng connection plugin dựa trên PowerShell Remoting Protocol |
| **SSH** | `ssh` | OpenSSH Server trên Windows; shell tương thích | Hạ tầng đã tiêu chuẩn hóa truy cập Windows qua SSH |

**WinRM** triển khai WS-Management cho quản lý từ xa. **PSRP** là giao thức PowerShell Remoting có thể hoạt động qua hạ tầng WinRM; hai connection plugin có biến cấu hình và dependency riêng. **SSH** là phương án khác, không dùng WinRM listener 5986. Không trộn các phương án chỉ để vượt qua một lỗi chưa được chẩn đoán.

Cổng thường dùng:

- `5985/TCP`: WinRM HTTP.
- `5986/TCP`: WinRM HTTPS.
- `22/TCP`: SSH.

Đây là giá trị mặc định thông dụng, có thể được thay đổi theo chính sách mạng. Dùng cổng 5986 không tự đảm bảo TLS được xác minh hoặc tài khoản đã có quyền truy cập.

## 3. Chuẩn bị PowerShell trên Windows

### 3.1. Kiểm tra phiên bản và môi trường thực thi

Windows Server hiện đại thường có **Windows PowerShell 5.1**. Máy có thể đồng thời cài **PowerShell 7** (lệnh `pwsh.exe`); hai môi trường này không đồng nhất. Nếu cài PowerShell 7, không thể suy ra ngay rằng mọi phiên WinRM của Ansible chuyển sang chạy PowerShell 7.

Trên máy Windows lab, mở **Windows PowerShell với quyền Administrator** và chạy lệnh chỉ đọc:

~~~powershell
# Thông tin PowerShell đang sử dụng
$PSVersionTable
$PSVersionTable.PSVersion.ToString()
$PSVersionTable.PSEdition
(Get-Process -Id $PID).Path

# Hệ điều hành Windows
Get-CimInstance Win32_OperatingSystem |
  Select-Object Caption, Version, BuildNumber

# WinRM service và listener hiện có
Get-Service WinRM
Get-ChildItem WSMan:\localhost\Listener
~~~

Kiểm tra thêm trạng thái dịch vụ:

~~~powershell
Get-Service WinRM | Format-List Name, Status, StartType
~~~

Nếu WinRM chưa chạy hoặc chưa có listener phù hợp, chỉ chạy các bước cấu hình thay đổi ở mục sau khi đã xác định chính sách của môi trường. Một máy có thể bị quản lý bởi Group Policy, cấu hình tập trung hoặc các giải pháp bảo mật như AppLocker/WDAC.

Phiên bản PowerShell tối thiểu và Windows được hỗ trợ phụ thuộc vào **phiên bản `ansible-core` và collection `ansible.windows` cụ thể**. Chốt và kiểm tra bộ phiên bản trước khi triển khai production; một giá trị `$PSVersionTable` hợp lệ không chứng minh mọi module của collection hoạt động.

### 3.2. Execution Policy

Dùng lệnh chỉ đọc:

~~~powershell
Get-ExecutionPolicy -List
~~~

Execution Policy kiểm soát một số điều kiện chạy script PowerShell; đây **không phải biên giới bảo mật thay thế cho phân quyền Windows hoặc chính sách thực thi ứng dụng**. Không đặt `Unrestricted` cho toàn máy chỉ để xử lý lỗi Ansible. Cần đọc lỗi thực tế rồi xác định nó liên quan PowerShell, WinRM, Group Policy, AppLocker hay WDAC.

### 3.3. Quyền tài khoản được quản trị từ xa

Tài khoản Ansible dùng để mở phiên Windows có thể là domain service account hoặc local account. Phải có quyền sử dụng endpoint remoting; các thao tác như quản lý Windows Service, cài Windows Feature hoặc sửa Registry thường cần quyền cao hơn một user thông thường.

Lập bảng phân quyền theo task trước khi cấp Administrator:

| Nhu cầu | Quyền cần xét | Lưu ý |
|---|---|---|
| Kết nối và chạy lệnh đọc thông tin | Quyền dùng endpoint PowerShell Remoting | Thành công ở đây chưa chứng minh quyền quản trị |
| Quản lý Windows Service | Quyền quản lý service liên quan | Có thể cần Administrator hoặc ACL được ủy quyền |
| Cài Windows Feature | Quyền quản trị hệ điều hành | Chạy trên Windows Server hỗ trợ |
| Ghi thư mục riêng của ứng dụng | ACL của thư mục đích | Có thể cấp quyền hẹp hơn quyền quản trị máy |
| Truy cập network share từ host đích | Danh tính và quyền trên máy thứ hai | Có thể gặp vấn đề double hop |

**UAC remote restrictions** có thể khiến local account được xác thực nhưng bị giảm quyền token khi truy cập từ xa. Phải phân tích chính sách UAC/token và nhu cầu task; không tắt UAC hoặc cấp quyền rộng tùy tiện. Khi cần nâng quyền trên Windows, phương thức `runas` trong Ansible khác với `sudo` trên Linux.

## 4. Cấu hình WinRM qua HTTPS

Chỉ thực hiện thay đổi trên host lab hoặc host được phép cấu hình, bằng quyền quản trị và theo chính sách tổ chức. Trong Active Directory, việc cấu hình WinRM, chứng chỉ và firewall có thể thuộc quản trị bằng GPO.

### 4.1. Khởi tạo remoting khi chưa được cấu hình

Trong Windows PowerShell Administrator:

~~~powershell
# Kích hoạt cơ chế remoting trong lab khi đã được phép
Enable-PSRemoting -Force

# Đọc lại service và listener
Get-Service WinRM
Get-ChildItem WSMan:\localhost\Listener
~~~

`Enable-PSRemoting` có thể tạo hoặc cập nhật **HTTP listener**, service và rule firewall tùy phiên bản Windows, network profile và GPO. **Lệnh này chưa thiết lập đầy đủ WinRM HTTPS production**. Đừng tắt toàn bộ firewall nếu profile Public hoặc GPO không cho phép thao tác.

### 4.2. Chuẩn bị chứng chỉ server

Đối với WinRM HTTPS, dùng certificate được CA mà controller tin cậy cấp, với:

- Tên DNS trong subject alternative name (SAN) phù hợp FQDN kết nối.
- Private key có thể sử dụng trên máy Windows.
- Mục đích sử dụng phù hợp **Server Authentication**.
- Thời hạn hiệu lực, chuỗi CA và kế hoạch gia hạn hợp lệ.

Kiểm tra các certificate trong computer store:

~~~powershell
Get-ChildItem Cert:\LocalMachine\My |
  Select-Object Subject, Thumbprint, NotAfter, HasPrivateKey
~~~

Nếu hệ thống chưa có listener HTTPS, người quản trị có thể gắn certificate đã được kiểm tra vào listener mới. Ví dụ **chỉ dành cho lab được phép**:

~~~powershell
# Thay chuỗi minh họa bằng thumbprint của certificate được phê duyệt
$thumbprint = "<APPROVED_CERTIFICATE_THUMBPRINT>"

# Chỉ chạy khi chưa có listener HTTPS và PKI/hostname đã đúng
New-Item -Path WSMan:\localhost\Listener -Transport HTTPS -Address * -CertificateThumbprint $thumbprint

# Xác minh listener được gắn
Get-ChildItem WSMan:\localhost\Listener
~~~

Không chạy lệnh tạo listener lặp lại trên máy đã có listener do GPO quản lý. Trong production, nên triển khai PKI và binding qua quy trình cấu hình tập trung. Nếu certificate được thay thế, kiểm tra lại listener sau gia hạn; một certificate mới tồn tại trong store chưa bảo đảm WinRM đã sử dụng nó.

**Không coi `ansible_winrm_server_cert_validation: ignore` là cấu hình chuẩn.** Nếu controller báo lỗi certificate, hãy kiểm tra FQDN, CA trust, chain và certificate binding. Tắt validation khiến controller không xác thực đúng danh tính máy chủ như mong muốn.

### 4.3. Firewall có giới hạn nguồn

Controller cần truy cập được TCP 5986. Ví dụ tạo rule inbound chỉ cho IP controller trong lab:

~~~powershell
New-NetFirewallRule -DisplayName "WinRM HTTPS for Ansible Controller" -Direction Inbound -Action Allow -Protocol TCP -LocalPort 5986 -RemoteAddress 10.20.0.10
~~~

IP trên chỉ là ví dụ. **Một rule hẹp không vô hiệu hóa các rule rộng đã tồn tại**; cần kiểm tra toàn bộ chính sách Windows Firewall, network firewall và GPO. Không công khai listener WinRM ra Internet.

Kiểm tra cổng và listener trên host:

~~~powershell
Get-NetTCPConnection -LocalPort 5986 -State Listen
Get-ChildItem WSMan:\localhost\Listener
~~~

Trên máy quản trị Windows có đường mạng đến host:

~~~powershell
Test-NetConnection -ComputerName win-app-01.example.net -Port 5986
Test-WSMan -ComputerName win-app-01.example.net -UseSSL
~~~

`Test-NetConnection` chủ yếu xác minh TCP; `Test-WSMan` thăm dò WS-Management. Chúng chưa chứng minh user của Ansible được xác thực hay có quyền chạy module. Kiểm tra trên controller thật có ý nghĩa hơn kiểm tra từ một máy ở mạng khác.

## 5. Chuẩn bị controller và thư viện kết nối

Ví dụ dùng controller Linux/WSL đã được quản trị và cài Ansible trong Python environment phù hợp.

### 5.1. Ansible và collection Windows

~~~bash
ansible --version
ansible-galaxy collection list

# Collection cung cấp các module win_ping, win_file, win_service...
ansible-galaxy collection install ansible.windows
~~~

`ansible-core` và `ansible.windows` được phát hành phiên bản độc lập. Trong dự án thật, nên khóa các phiên bản đã kiểm thử vào cấu hình phụ thuộc, ví dụ `requirements.yml`:

~~~yaml
---
collections:
  - name: ansible.windows
    # Đặt version cụ thể đã kiểm thử trong môi trường production.
~~~

Khóa phiên bản giúp CI và môi trường của các thành viên dùng cùng bộ API. Đừng tự lấy bản mới nhất mà chưa đối chiếu compatibility matrix với controller và phiên bản Windows.

### 5.2. Thư viện cho connection plugin

Với `ansible_connection: winrm`, controller cần `pywinrm` cài trong **cùng Python environment** mà Ansible thực sự chạy:

~~~bash
python3 -m pip install pywinrm
~~~

Nếu xác thực Kerberos, có thể cần cài thêm dependency Kerberos:

~~~bash
python3 -m pip install 'pywinrm[kerberos]'
~~~

Tùy hệ điều hành, Kerberos client packages, realm, DNS và cấu hình KDC cũng cần được chuẩn bị. Không cài các Python dependency này lên Windows managed node chỉ vì controller dùng WinRM.

Nếu dùng `ansible_connection: psrp` thì cần thư viện tương ứng, thường là `pypsrp`, thay vì giả định `pywinrm` đủ cho tất cả connection plugin.

### 5.3. Kiểm tra hạ tầng trước khi đăng nhập

Từ controller hoặc máy kiểm tra nằm cùng vùng mạng:

- Hostname/FQDN phân giải đúng và khớp certificate.
- Controller đi được cổng 5986.
- CA ký server certificate đã được controller tin cậy.
- Đồng hồ controller, domain controller và Windows host đồng bộ, đặc biệt khi dùng Kerberos.
- Không có proxy, NAT hoặc quy tắc firewall làm sai tuyến kết nối.

**Mở được TCP không đồng nghĩa xác thực thành công**. Vẫn phải kiểm tra TLS và thực thi Ansible module.

## 6. Chọn xác thực NTLM, Kerberos và các phương thức khác

| Phương thức | Tình huống thường phù hợp | Cần kiểm soát |
|---|---|---|
| **Kerberos** | Active Directory có DNS/SPN, KDC và thời gian chuẩn | Ticket, realm, SPN, quyền endpoint, delegation khi thật sự cần |
| **NTLM** | Local/domain account trong mạng cho phép NTLM, khi chưa có Kerberos | Chính sách NTLM, HTTPS, quyền user, không phụ thuộc double hop |
| **CredSSP** | Nhu cầu ủy quyền credential qua máy trung gian đã được xem xét | Credential được ủy quyền tới host đích; yêu cầu tin cậy và quyền tối thiểu |
| **Basic** | Trường hợp ngoại lệ được quản trị chặt chẽ | Không dùng qua HTTP không mã hóa, ưu tiên phương thức mạnh hơn |
| **Certificate authentication** | Môi trường có cơ chế ánh xạ chứng chỉ client tới tài khoản Windows | Không nhầm certificate client authentication với certificate TLS server |

**Khuyến nghị cho bài lab:** NTLM qua WinRM HTTPS với certificate được xác minh và tài khoản có quyền tối thiểu. Đối với môi trường domain có Kerberos đã chuẩn hóa, ưu tiên Kerberos theo chính sách tổ chức.

### 6.1. NTLM qua HTTPS

Cấu hình nhóm Windows trong Ansible:

~~~yaml
# inventory/group_vars/windows/connection.yml
---
ansible_connection: winrm
ansible_port: 5986
ansible_winrm_scheme: https
ansible_winrm_transport: ntlm
ansible_winrm_server_cert_validation: validate

# Dùng YAML single quotes cho tên domain\user để giữ dấu gạch ngược
ansible_user: 'EXAMPLE\svc_ansible'

# Dữ liệu thật nằm trong nguồn bí mật được bảo vệ
ansible_password: "{{ vault_windows_password }}"
~~~

Tài khoản `EXAMPLE\svc_ansible` và tên domain chỉ là ví dụ. Windows host phải cho phép NTLM và tài khoản đã được ủy quyền truy cập qua WinRM. Mật khẩu Windows không được đặt bản rõ trong `connection.yml`.

Nếu dùng local account, cách ghi username có thể là `HOSTNAME\svc_ansible` hoặc `.\svc_ansible` tùy bối cảnh và phương thức xác thực; phải thử trên môi trường thực tế và chú ý UAC remote filtering.

### 6.2. Kerberos trong Active Directory

Với domain account và hạ tầng Kerberos sẵn sàng, nhóm biến kết nối có thể chuyển thành:

~~~yaml
---
ansible_connection: winrm
ansible_port: 5986
ansible_winrm_scheme: https
ansible_winrm_transport: kerberos
ansible_winrm_server_cert_validation: validate
ansible_user: "svc_ansible@EXAMPLE.NET"
~~~

Controller cần ticket/nguồn xác thực Kerberos hợp lệ. Nếu tổ chức quản lý ticket thủ công, có thể kiểm tra:

~~~bash
kinit svc_ansible@EXAMPLE.NET
klist
~~~

`kinit` lấy ticket theo Kerberos client configuration; `klist` liệt kê ticket. Điều kiện để Kerberos hoạt động gồm: DNS và FQDN đúng, Service Principal Name (SPN) phù hợp, realm/KDC truy cập được, đồng hồ đồng bộ và tài khoản được Windows cho phép. Tùy cấu hình plugin, controller có thể quản lý ticket tự động hoặc sử dụng ticket có sẵn; tránh trộn hai cơ chế thiếu kiểm soát.

**Kerberos không tự cho phép mọi truy cập qua máy thứ hai.** Nếu task trên Windows cần đọc network share bằng danh tính người dùng, có thể xảy ra *double hop*. Cần thiết kế delegation/identity cụ thể hoặc thay đổi luồng chuyển artifact.

### 6.3. CredSSP, Basic và các lựa chọn nhạy cảm

CredSSP có thể gửi thông tin xác thực sang máy Windows đích để phục vụ một số tác vụ cần delegation. Điều đó tăng rủi ro nếu host đích bị xâm nhập. Chỉ cân nhắc CredSSP sau khi đã đánh giá giải pháp khác và thỏa điều kiện tin cậy, quyền tối thiểu, phạm vi mạng.

Basic authentication không phải là giải pháp mặc định, đặc biệt khi chỉ có HTTP không mã hóa. Không bật `AllowUnencrypted` hoặc tắt TLS validation để “cho qua” một lỗi 401/TLS. Phải xác định đúng lớp lỗi: thông tin xác thực, chính sách tài khoản, kênh TLS, SPN hay quyền remote management.

## 7. Thực hành đầy đủ: inventory, Vault và PowerShell

### 7.1. Cấu trúc project

~~~text
windows-automation/
├── inventory/
│   ├── hosts.yml
│   └── group_vars/
│       └── windows/
│           ├── connection.yml
│           └── vault.yml       # Toàn bộ tệp được mã hóa bằng Ansible Vault
└── playbooks/
    └── verify-windows.yml
~~~

Inventory:

~~~yaml
# inventory/hosts.yml
---
all:
  children:
    windows:
      hosts:
        win-app-01.example.net:
        win-app-02.example.net:
~~~

Ansible dùng tên inventory làm host kết nối nếu không đặt `ansible_host` riêng. Khi phải khai báo `ansible_host`, chọn FQDN mà chứng chỉ WinRM HTTPS xác thực; dùng IP có thể gây hostname mismatch nếu certificate chỉ có tên DNS.

Tệp `connection.yml` dùng mẫu NTLM HTTPS ở mục 6.1. Tệp `vault.yml` sau khi giải mã có cấu trúc tương tự:

~~~yaml
# Chỉ là sơ đồ minh họa, KHÔNG commit plaintext
vault_windows_password: "<PLACEHOLDER_ONLY>"
~~~

Tạo tệp Vault từ editor an toàn trên controller, nhập mật khẩu Windows thật vào vùng nội dung tệp, lưu bản **được mã hóa**:

~~~bash
ansible-vault create inventory/group_vars/windows/vault.yml
~~~

Lệnh này yêu cầu mật khẩu **Ansible Vault** để mã hóa `vault.yml`; nội dung YAML chứa mật khẩu **tài khoản Windows**. Đây là hai bí mật khác nhau, có vòng đời và chính sách cấp quyền khác nhau. Với hệ thống lớn, có thể dùng secret manager/Automation Controller để cấp credential khi chạy, thay vì lưu thông tin đăng nhập tài khoản Windows trong repository.

Không bật debug in mật khẩu, không truyền credential trong đối số shell, không lưu bản rõ vào Git hoặc log CI. Ngay cả luồng nhập editor cũng cần workstation và nơi chứa temporary files an toàn.

### 7.2. Kiểm tra inventory rồi chạy `win_ping`

~~~bash
# Từ thư mục windows-automation/
ansible-inventory -i inventory/hosts.yml --graph

# Nhập mật khẩu Vault tại prompt để đọc tệp vault.yml
ansible -i inventory/hosts.yml \
  windows \
  -m ansible.windows.win_ping \
  --ask-vault-pass
~~~

Khi kết nối thành công, output có dạng:

~~~text
win-app-01.example.net | SUCCESS => {
    "changed": false,
    "ping": "pong"
}
~~~

**`win_ping` không gửi gói ICMP**. Nó kiểm tra Ansible có thể thiết lập kết nối, xác thực, thực thi module Windows và nhận kết quả. Nếu máy trả lời ICMP nhưng `win_ping` lỗi, hãy kiểm tra WinRM, TLS, tài khoản, quyền và PowerShell.

### 7.3. Playbook xác minh không thay đổi cấu hình

~~~yaml
# playbooks/verify-windows.yml
---
- name: Kiểm tra PowerShell và danh tính trên Windows host
  hosts: windows
  gather_facts: false

  tasks:
    - name: Kiểm tra Ansible có thể chạy module Windows
      ansible.windows.win_ping:

    - name: Đọc phiên bản PowerShell
      ansible.windows.win_shell: |
        $PSVersionTable.PSVersion.ToString()
      register: windows_ps_version
      changed_when: false

    - name: Đọc identity của tiến trình
      ansible.windows.win_command: whoami
      register: windows_identity
      changed_when: false

    - name: Hiển thị kết quả không nhạy cảm
      ansible.builtin.debug:
        msg:
          - "PowerShell: {{ windows_ps_version.stdout | trim }}"
          - "Windows identity: {{ windows_identity.stdout | trim }}"
~~~

Chạy trên một host canary:

~~~bash
ansible-playbook -i inventory/hosts.yml \
  playbooks/verify-windows.yml \
  --limit win-app-01.example.net \
  --ask-vault-pass
~~~

`changed_when: false` thể hiện hai lệnh đọc thông tin không làm thay đổi trạng thái mong muốn. `ansible.builtin.debug` hiển thị phiên bản và user, không hiển thị password. `gather_facts: false` giúp bài thử tập trung vào connection và PowerShell; playbook quản trị thật có thể bật `gather_facts: true` và dùng module Windows tương ứng.

Kết nối thành công **chưa chứng minh** user có quyền cài Windows Feature hay sửa service. Phần đó phải thử bằng tác vụ có chủ đích trên host canary và quyền đã được phê duyệt.

## 8. Hai phương án khác: PSRP và SSH

### 8.1. PSRP

Nếu dùng `psrp`, controller cần `pypsrp` và cấu hình riêng theo plugin:

~~~yaml
---
ansible_connection: psrp
ansible_psrp_protocol: https
ansible_psrp_port: 5986
ansible_psrp_auth: negotiate
ansible_user: 'EXAMPLE\svc_ansible'
ansible_password: "{{ vault_windows_password }}"
~~~

`negotiate` cho phép lựa chọn phương thức phù hợp theo cấu hình môi trường. Khi sử dụng, phải kiểm tra đúng tên biến certificate validation và auth transport trong tài liệu plugin phiên bản đã chọn. Không chuyển toàn bộ các biến `ansible_winrm_*` sang `ansible_psrp_*` bằng cách chỉ đổi tiền tố, vì không phải biến nào cũng tương ứng.

### 8.2. SSH đến Windows

Máy Windows có OpenSSH Server và default shell tương thích có thể dùng:

~~~yaml
---
ansible_connection: ssh
ansible_port: 22
ansible_shell_type: powershell
ansible_user: "svc_ansible"
~~~

Cần cấu hình SSH service, host-key verification, quyền account, môi trường PowerShell và xác minh độ tương thích của bản Ansible. Đường SSH không sử dụng WinRM listener 5986, do đó nguyên tắc mở firewall và cấu hình xác thực khác với WinRM.

### 8.3. Double hop

Giả sử Ansible đã đăng nhập thành công trên `win-app-01`, rồi một task cố truy cập `\\fileserver\releases` bằng credential hiện tại. Máy thứ hai có thể từ chối vì thông tin xác thực không được ủy quyền qua hop tiếp theo.

Trước khi bật CredSSP hoặc cơ chế delegation rộng, xem xét các cách khác như đưa artifact từ controller tới máy đích, dùng repository/package endpoint với danh tính ứng dụng được cấp quyền, hoặc delegation Kerberos có phạm vi giới hạn nếu tổ chức cho phép. Việc xác thực thành công ở hop thứ nhất không đảm bảo truy cập được tài nguyên ở hop thứ hai.

## 9. Chẩn đoán lỗi theo từng lớp

| Triệu chứng | Nguyên nhân có thể | Kiểm tra ưu tiên |
|---|---|---|
| `UNREACHABLE` hoặc timeout | DNS, routing, firewall, WinRM service/listener | Kiểm tra FQDN, TCP 5986, service và listener |
| Không thấy listener HTTPS | Chưa cấu hình cert/binding hoặc bị GPO ghi đè | Kiểm tra `WSMan:\localhost\Listener` và cấu hình tập trung |
| TLS certificate verification failed | Sai FQDN, hết hạn, CA không tin cậy, chain thiếu | Kiểm tra SAN, thumbprint, CA store và cert listener |
| HTTP 401 / login failed | Sai password/user/domain hoặc auth bị policy chặn | Kiểm tra tài khoản, NTLM/Kerberos policy và Vault source |
| Kerberos SPN/realm lỗi | DNS, SPN, KDC hoặc clock skew | Kiểm tra FQDN, realm, ticket `klist`, time sync |
| Kết nối được nhưng `Access is denied` | Quyền endpoint, UAC, ACL hoặc token không đủ | Kiểm tra quyền user và tác vụ cụ thể |
| `couldn't resolve module/action` cho `win_ping` | Collection `ansible.windows` chưa có hoặc path sai | `ansible-galaxy collection list`, module FQCN |
| Python báo không import được `winrm` | Dependency trên controller thiếu | `ansible --version`, Python environment, `pywinrm` |
| PowerShell script chạy lỗi | Runtime/edition, policy, cú pháp hoặc environment | Kiểm tra `$PSVersionTable` và thông báo lỗi của task |
| Kết nối được nhưng không đọc được network share | Double hop hoặc thiếu ACL máy thứ hai | Xác định identity thực và cách phân phối artifact |
| CI chạy được nhưng máy developer lỗi | Khác phiên bản, CA trust, inventory, DNS, secrets | So sánh từng phần cấu hình controller |

Một quy trình chẩn đoán hiệu quả:

~~~mermaid
flowchart TD
  A["DNS và cổng đúng?"] -->|Không| N["Sửa DNS/firewall/network"]
  A -->|Có| B["TLS được xác minh?"]
  B -->|Không| C["Sửa cert/SAN/CA trust"]
  B -->|Có| D["WinRM cho phép xác thực?"]
  D -->|Không| E["Kiểm tra user, NTLM/Kerberos, Vault"]
  D -->|Có| F["PowerShell và endpoint có đủ quyền?"]
  F -->|Không| G["Kiểm tra policy/UAC/authorization"]
  F -->|Có| H["ansible.windows.win_ping trả pong"]
  H --> I["Thử task read-only trên canary"]
~~~

Đi từng lớp tránh việc bật Basic, tắt TLS verification hoặc cấp Administrator khi nguyên nhân thật chỉ là tên máy sai hay thiếu `pywinrm`.

### 9.1. Kiểm tra thay đổi trước khi chạy diện rộng

Sau khi bài kiểm tra chỉ đọc thành công, playbook cấu hình thực tế có thể được kiểm tra trên host canary:

~~~bash
# Tên playbook minh họa cho bước cấu hình sau này
ansible-playbook -i inventory/hosts.yml \
  playbooks/configure-windows.yml \
  --check --diff \
  --limit win-app-01.example.net \
  --ask-vault-pass
~~~

`configure-windows.yml` là **tệp minh họa chưa được tạo trong bài**. `--check` chỉ mô phỏng các module hỗ trợ; `--diff` có thể hiển thị dữ liệu nhạy cảm trong bản khác biệt. Vì vậy cần bảo đảm task có bí mật được bảo vệ với `no_log` và chính sách logging phù hợp. Khi đã kiểm chứng ở lab, triển khai theo `--limit` hoặc `serial` để kiểm soát phạm vi nhiều máy.

## 10. Checklist triển khai trên nhiều máy

| Hạng mục | Điều kiện đạt |
|---|---|
| Inventory | Nhóm Windows và tên host/FQDN chính xác |
| Runtime | Windows PowerShell tương thích với `ansible-core`/collection |
| WinRM | Service, HTTPS listener và certificate binding đúng |
| Network | Chỉ controller/bastion được phép tới cổng cần thiết |
| TLS | Server cert còn hiệu lực, SAN khớp tên, CA được tin cậy |
| Authentication | NTLM/Kerberos được chính sách cho phép; user và password/ticket hợp lệ |
| Authorization | Account có đủ quyền task, tránh cấp Administrator rộng |
| Controller | `ansible.windows` và `pywinrm`/`pypsrp` đúng environment |
| Secrets | Password Windows không xuất hiện bản rõ trong Git/log |
| Thử nghiệm | `win_ping` và task PowerShell read-only thành công trên canary |
| Rollout | Có bước review, giám sát và giới hạn host theo đợt |

## 11. Bài tập thực hành

**Bối cảnh:** Đội DevOps cần quản trị hai Windows Server `win-app-01.example.net` và `win-app-02.example.net` trong domain `EXAMPLE.NET`. Ansible controller chạy Linux; chính sách mạng yêu cầu WinRM HTTPS với certificate do CA nội bộ cấp.

### Yêu cầu thực hiện

1. Kiểm tra PowerShell edition/version, WinRM service, listener và tình trạng certificate trên host lab bằng lệnh PowerShell chỉ đọc.
2. Lập danh sách FQDN của hai máy và giải thích vì sao dùng IP không có trong SAN có thể khiến xác minh TLS thất bại.
3. Xác định phạm vi firewall chỉ cho controller tới 5986; so sánh kết quả `Test-NetConnection` và `win_ping`.
4. Viết inventory với nhóm `windows`, cấu hình `winrm` qua HTTPS và xác minh certificate.
5. Tách tài khoản NTLM khỏi mật khẩu được bảo vệ bằng Ansible Vault; không commit plaintext.
6. Cài collection `ansible.windows` và `pywinrm` lên controller, rồi chạy `ansible.windows.win_ping` trên **một** host.
7. Dùng `win_shell` xem phiên bản PowerShell, `win_command` xem `whoami`, đánh dấu task chỉ đọc với `changed_when: false`.
8. Nếu chuyển sang Kerberos, nêu điều kiện DNS, SPN, KDC, time sync và nguồn ticket phải thay đổi.
9. Giả lập lỗi xác minh certificate và mô tả cách chẩn đoán; không dùng `ignore` để che giấu lỗi.
10. Nếu cần đọc file từ `\\fileserver\releases`, giải thích double hop và đề xuất một hướng triển khai artifact an toàn hơn.
11. Nêu những điều phải kiểm tra bổ sung trước khi chạy playbook cài service trên cả hai máy.

**Tiêu chí tự đánh giá:** Bạn phân biệt được kết nối, xác thực và phân quyền; cấu hình WinRM HTTPS với TLS được xác minh; bảo vệ password; chạy được `win_ping` và PowerShell read-only; xác định được điểm cần chẩn đoán khi có lỗi và biết cách thử trên canary trước khi mở rộng.

## 12. Ghi nhớ

Quản lý Windows bằng Ansible bắt đầu từ **PowerShell tương thích, kênh WinRM/PSRP hoặc SSH phù hợp, chứng chỉ TLS hợp lệ, xác thực đúng và quyền theo nhiệm vụ**. FQCN `ansible.windows.win_ping` cho phép kiểm chứng thực tế rằng controller đã chạy được module trên Windows; nó không đơn thuần là ICMP ping và cũng không chứng minh tài khoản có quyền quản trị mọi tài nguyên.

Khi tích hợp inventory, biến Jinja2, Ansible Vault, roles, collections và kiểm tra `--check --diff` đúng phạm vi, nhóm DevOps có thể triển khai cùng một quy trình quản trị trên nhiều Windows host nhất quán. Hãy giữ bí mật ở nguồn quản lý được kiểm soát, ưu tiên sửa đúng lỗi DNS/TLS/authentication và xác minh ở canary trước khi chạy diện rộng.

