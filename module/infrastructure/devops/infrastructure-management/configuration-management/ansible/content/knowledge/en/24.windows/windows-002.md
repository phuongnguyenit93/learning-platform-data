# Lựa chọn kết nối WinRM, PSRP hoặc SSH theo hỗ trợ hiện hành trong Ansible

## 1. Vì sao cần lựa chọn kết nối Windows theo từng môi trường?

Trong quản lý cấu hình hạ tầng bằng Ansible, inventory không chỉ liệt kê địa chỉ máy mà còn xác định giao thức kết nối, danh tính xác thực và kiểu shell. Một tổ chức có thể cùng lúc vận hành Windows Server trong Active Directory, Windows Server độc lập, máy đã dùng WinRM lâu năm và máy mới được triển khai với OpenSSH. Việc chọn cách kết nối không phù hợp dễ tạo lỗi xác thực, chứng chỉ, shell hoặc khiến một cấu hình chỉ chạy tốt trong phòng lab.

Ansible hiện có ba connection plugin thường dùng để quản lý Windows:

- **`ansible.builtin.winrm`**: kết nối qua Windows Remote Management (WinRM), hoạt động qua WSMan trên HTTP(S).
- **`ansible.builtin.psrp`**: dùng PowerShell Remoting Protocol (PSRP), thông thường chạy trên cùng hạ tầng WinRM/WSMan; phù hợp với các tác vụ PowerShell.
- **`ansible.builtin.ssh`**: dùng OpenSSH Server của Windows, kết nối SSH và yêu cầu khai báo kiểu shell thực tế.

Bài học này thuộc chương **Windows** trong lộ trình tự động hóa cấu hình Ansible. Sau khi học, bạn có thể đọc ma trận hỗ trợ, chọn plugin theo hệ điều hành/phiên bản, chuẩn bị controller và host, cấu hình inventory, kiểm tra bằng module Windows, vận dụng Ansible Vault cho mật khẩu và phân tích các trường hợp lỗi thường gặp.

> Không có một lựa chọn tối ưu cho mọi máy. Khả năng kết nối được trong phòng lab không đồng nghĩa cấu hình đó được Ansible hỗ trợ chính thức. Quyết định cần xét tới phiên bản `ansible-core`, Windows, bản OpenSSH, cơ chế xác thực, mạng và chính sách vận hành.

## 2. Phân biệt connection plugin, transport và xác thực

Các thuật ngữ thường bị nhầm lẫn vì cùng xuất hiện trong tài liệu kết nối:

| Lớp | Thành phần | Câu hỏi cần trả lời |
| --- | --- | --- |
| Connection plugin | `winrm`, `psrp`, `ssh` | Ansible mở phiên và gửi module bằng cách nào? |
| Transport | WSMan/WinRM qua HTTP(S), SSH | Dữ liệu truyền qua giao thức/cổng nào? |
| Authentication | Kerberos, NTLM, certificate, CredSSP, SSH key, SSH GSSAPI | Máy đích kiểm chứng danh tính tài khoản bằng gì? |
| Mã hóa/xác minh endpoint | TLS certificate, message encryption, SSH host key | Lưu lượng có được bảo vệ và endpoint có được nhận diện đúng không? |
| Authorization | Windows ACL, WinRM endpoint, quyền admin, UAC | Tài khoản đã kết nối được phép làm gì? |

**PSRP và WinRM không phải hai cổng bắt buộc khác nhau.** Hai plugin có thể cùng dùng listener WinRM ở `5985` (HTTP) hoặc `5986` (HTTPS); sự khác nhau nằm ở cơ chế plugin và cách tương tác với PowerShell. SSH dùng dịch vụ `sshd` và cổng mặc định `22`.

```mermaid
flowchart LR
    A["Ansible controller"] --> B{"ansible_connection?"}
    B -->|"psrp"| C["PSRP plugin"]
    B -->|"winrm"| D["WinRM plugin"]
    B -->|"ssh"| E["SSH plugin"]
    C --> F["WinRM / WSMan: 5985 hoặc 5986"]
    D --> F
    E --> G["OpenSSH Server: 22"]
    F --> H["Windows host"]
    G --> H
    H --> I["Module Windows / PowerShell / Windows ACL"]
```

Một kết nối thành công chưa đảm bảo các tác vụ ghi registry, cài service, sử dụng DPAPI hoặc đọc SMB share sẽ thành công. Vấn đề quyền, session logon và credential delegation cần được kiểm tra riêng.

## 3. Đối chiếu hỗ trợ hiện hành trước khi chuẩn hóa inventory

Theo **Ansible Community Documentation – latest** tại thời điểm soạn bài:

| Thành phần | Phạm vi được tài liệu nêu | Hệ quả |
| --- | --- | --- |
| Windows managed host | Tài liệu hướng dẫn Windows Server 2016, Windows 10 trở lên; hỗ trợ thực tế phụ thuộc vòng đời phiên bản Windows. | Kiểm tra Windows đã hết thời hạn hỗ trợ hay chưa trước khi đưa vào production. |
| `ansible.builtin.winrm` | Connection plugin trong `ansible-core`, cần thư viện `pywinrm` trên controller. | Có thể tiếp tục dùng nơi WinRM đã triển khai và kiểm thử ổn định. |
| `ansible.builtin.psrp` | Connection plugin trong `ansible-core`, cần `pypsrp` trên controller. | Cùng hạ tầng WinRM nhưng có thể có lợi thế proxy, hiệu năng hoặc timeout. |
| SSH cho Windows | **Hỗ trợ chính thức từ `ansible-core 2.18`**. Các bản trước từng có khả năng kết nối nhưng chưa được công nhận hỗ trợ chính thức. | Cần xác minh phiên bản Ansible trên controller. |
| OpenSSH cho Windows | Chỉ bản OpenSSH **do Windows cung cấp** và phiên bản **tối thiểu `7.9.0.0`** được hướng dẫn xác nhận hỗ trợ. | Điều này khiến Windows Server 2022 trở thành mốc hỗ trợ chính thức thực tế cho các bản OpenSSH server mặc định; Server 2019 đi kèm `7.7.2.1` không đạt yêu cầu. |
| Shell của SSH Windows | `cmd` hoặc `powershell`, bắt buộc khớp `DefaultShell` trên host. | Dùng `ansible_shell_type` phù hợp, thường ưu tiên PowerShell. |

Tài liệu có thể thay đổi qua phiên bản. Trước khi áp dụng thực tế, đối chiếu [Managing Windows hosts with Ansible](https://docs.ansible.com/projects/ansible/latest/os_guide/intro_windows.html) và [Windows SSH](https://docs.ansible.com/projects/ansible/latest/os_guide/windows_ssh.html), nhất là khi dùng Ansible phiên bản cũ hoặc bản Windows không còn được Microsoft hỗ trợ.

**Một trường hợp dễ nhầm:** Windows Server 2019 có thể có OpenSSH Server và người vận hành có thể thử dùng SSH thành công. Tuy nhiên bản OpenSSH tích hợp mặc định thấp hơn ngưỡng của hướng dẫn hỗ trợ; không kết luận cấu hình đó được Ansible hỗ trợ chính thức chỉ vì kết nối đã thông.

## 4. Cây quyết định: chọn PSRP, WinRM hay SSH

```mermaid
flowchart TD
    A["Cần quản lý Windows bằng Ansible"] --> B{"WinRM/WSMan được tổ chức cho phép và đã cấu hình?"}
    B -->|"Có"| C{"Có nhu cầu PowerShell/proxy hoặc tối ưu timeout?"}
    C -->|"Có"| D["Đánh giá PSRP trên canary"]
    C -->|"Đã dùng WinRM ổn định"| E["Duy trì WinRM và kiểm tra policy"]
    B -->|"Không hoặc chọn hướng SSH"| F{"Ansible-core ≥ 2.18 và OpenSSH/Windows thuộc phạm vi hỗ trợ?"}
    F -->|"Có"| G["Đánh giá SSH với shell phù hợp"]
    F -->|"Không"| H["Cân nhắc WinRM/PSRP hoặc cập nhật nền tảng"]
    D --> I["Kiểm tra xác thực, chứng chỉ và quyền"]
    E --> I
    G --> J["Kiểm tra SSH host key, key auth và double-hop"]
    I --> K["win_ping → canary → rollout theo lô"]
    J --> K
```

| Môi trường | Điểm xuất phát phù hợp | Kiểm chứng thêm |
| --- | --- | --- |
| Windows trong Active Directory, quản lý WinRM tập trung | `psrp` hoặc `winrm` + Kerberos. | DNS, SPN, đồng bộ thời gian, tài khoản và quyền endpoint. |
| Windows workgroup với WinRM HTTPS và chứng chỉ hợp lệ | `psrp` hoặc `winrm` + NTLM/HTTPS. | Certificate CA, ACL tài khoản local và giới hạn firewall. |
| Hệ thống đang dùng WinRM ổn định | Giữ `winrm` trừ khi có bằng chứng cần đổi. | Tính tương thích playbook, tốc độ, timeout và vận hành. |
| Nhiều thao tác PowerShell, truy cập qua proxy, timeout khi host tải cao | Thử `psrp`. | Phiên bản thư viện và kết quả đo trên workload thực tế. |
| Windows Server 2022 trở lên và Microsoft OpenSSH đạt yêu cầu, tổ chức dùng SSH key | `ssh` với `ansible_shell_type: powershell` khi shell tương ứng. | `ansible-core`, phiên bản OpenSSH, SSH host key, quyền truy cập. |
| Windows Server 2019 với OpenSSH mặc định | `winrm` hoặc `psrp`. | SSH mặc định không thuộc ngưỡng hỗ trợ chính thức nêu trên. |
| Task cần đọc SMB/SQL trên máy thứ ba | Tùy yêu cầu delegation và phiên đăng nhập. | WinRM/SSH thành công không bảo đảm có credentials cho lần truy cập tiếp theo. |

## 5. Chuẩn bị controller và thư viện

Ansible thường chạy trên **Linux control node** được hỗ trợ; Windows là managed node. Tài liệu Ansible không coi Windows chạy Ansible native là production controller được hỗ trợ. Với Windows cá nhân, có thể thử môi trường container/WSL nhưng cần xem giới hạn chính thức trước khi vận hành.

Trên controller Linux:

```bash
ansible --version
ansible-doc -t connection ansible.builtin.winrm
ansible-doc -t connection ansible.builtin.psrp
ansible-doc -t connection ansible.builtin.ssh
ansible-galaxy collection list ansible.windows
```

`ansible-core` cung cấp connection plugin nhưng **không mặc định bao gồm thư viện Python phụ trợ WinRM/PSRP**. Nếu cài Ansible qua `pipx`, ví dụ:

```bash
pipx inject ansible "pywinrm>=0.4.0"
pipx inject ansible "pypsrp>=0.4.0,<1.0.0"
ansible-galaxy collection install ansible.windows
```

Phạm vi phụ thuộc ở đây dựa trên hướng dẫn hiện hành; hãy kiểm tra phiên bản cần thiết của plugin thực tế bằng `ansible-doc` hoặc tài liệu phiên bản đang dùng. Nếu cài bằng `pip`/virtualenv, phải cài thư viện vào **đúng Python environment chạy Ansible**, không phải một interpreter bất kỳ trên máy.

Module kiểm tra kết nối Windows là **`ansible.windows.win_ping`**, không phải `ansible.builtin.ping` dùng chủ yếu cho Linux/Unix có Python. Việc có `ansible.windows` collection cũng không tự cấu hình được listener hay xác thực trên host Windows.

## 6. Kiểm tra WinRM/OpenSSH trên host trước khi chỉnh cấu hình

Trên host Windows, người quản trị có thể chạy các lệnh PowerShell **chỉ đọc**:

```powershell
Get-ComputerInfo | Select-Object WindowsProductName, WindowsVersion, OsBuildNumber
$PSVersionTable.PSVersion

Get-Service -Name WinRM
winrm enumerate winrm/config/Listener

Get-Service -Name sshd -ErrorAction SilentlyContinue
Get-WindowsCapability -Online -Name OpenSSH.Server*
```

Với WinRM, listener mặc định thường là **5985/HTTP**, **5986/HTTPS**. `Enable-PSRemoting -Force` có thể cấu hình PowerShell Remoting và HTTP listener, nhưng **không tự tạo HTTPS listener với chứng chỉ CA đáng tin cậy**. HTTPS cần certificate phù hợp, trùng FQDN và firewall cho phép traffic từ controller. Nếu host do Group Policy/MDM quản lý, để nền tảng đó cấu hình listener theo chính sách thay vì viết script thay đổi ngẫu nhiên.

Với SSH, phải có OpenSSH Server capability được hỗ trợ, dịch vụ `sshd` hoạt động và rule mạng cho TCP 22. Chỉ cho phép nguồn điều khiển được phê duyệt; không mở các cổng quản trị trực tiếp ra internet hoặc cho mọi profile khi không cần thiết.

Trên controller Linux có thể xác nhận TCP trước khi xác thực:

```bash
nc -vz win-lab.example.test 5986
nc -vz win-lab.example.test 22
```

Tên host dùng miền mẫu `example.test`, cần thay bằng DNS thật. **TCP thông không chứng minh đăng nhập thành công**, chứng chỉ đúng hoặc có đủ quyền chạy module.

## 7. Cấu hình PSRP: PowerShell Remoting qua WinRM

`ansible.builtin.psrp` dùng `pypsrp` và một số đặc điểm thực thi có lợi cho PowerShell, proxy và kiểm soát timeout. Theo hướng dẫn hiện hành, PSRP có thể nhanh hơn đôi chút và ít nhạy với lỗi timeout khi Windows host tải cao; cần đo trên tác vụ thật để kết luận.

### 7.1. Ví dụ domain + Kerberos trên HTTPS

Tạo `inventories/psrp.yml`:

```yaml
---
all:
  children:
    windows:
      hosts:
        win-psrp.example.test:
          ansible_host: win-psrp.example.test
          ansible_user: automation@EXAMPLE.TEST
          ansible_connection: ansible.builtin.psrp
          ansible_psrp_auth: kerberos
          ansible_psrp_protocol: https
          ansible_port: 5986
          ansible_psrp_cert_validation: validate
```

Trong hạ tầng thật, thay FQDN/domain và cấu hình Kerberos/ticket hợp lệ. Để Kerberos hoạt động cần DNS/SPN đúng, đồng hồ đồng bộ, tài khoản domain và bộ thư viện Kerberos trên controller phù hợp. Có thể cung cấp password qua prompt hoặc cơ chế ticket; không hardcode mật khẩu trong inventory.

```bash
ansible windows -i inventories/psrp.yml \
  -m ansible.windows.win_ping --ask-pass
```

Ví dụ dùng `--ask-pass` để nhập mật khẩu kết nối tương tác. Khi controller đã có ticket Kerberos được quản lý đúng cách, cơ chế cấp credential có thể không cần prompt này.

### 7.2. Ví dụ PSRP với tài khoản local

Với máy không thuộc domain, có thể dùng NTLM cùng HTTPS:

```yaml
# Trích đoạn biến kết nối của một host Windows độc lập.
ansible_connection: ansible.builtin.psrp
ansible_psrp_auth: ntlm
ansible_psrp_protocol: https
ansible_port: 5986
ansible_psrp_cert_validation: validate
ansible_user: 'WIN-LAB\automation'
```

Giá trị `ansible_user`, chứng chỉ, quyền local admin/WinRM endpoint và credential phải khớp host. Với HTTPS, nên dùng chứng chỉ CA đáng tin và kiểm tra tên máy, không tắt certificate validation để chữa lỗi tiện tay.

## 8. Cấu hình WinRM: tương thích với hệ thống đã vận hành

`ansible.builtin.winrm` dùng `pywinrm`, rất phù hợp khi hệ thống Windows đã dùng WinRM và playbook hoạt động ổn định. Nó có tiền tố biến cấu hình riêng `ansible_winrm_*`; đừng dùng `ansible_psrp_auth` với plugin này.

`inventories/winrm.yml`, ví dụ tài khoản local + NTLM qua HTTPS:

```yaml
---
all:
  children:
    windows:
      hosts:
        win-winrm.example.test:
          ansible_host: win-winrm.example.test
          ansible_user: 'WIN-WINRM\automation'
          ansible_connection: ansible.builtin.winrm
          ansible_winrm_transport: ntlm
          ansible_winrm_scheme: https
          ansible_port: 5986
          ansible_winrm_server_cert_validation: validate
```

Thử kết nối:

```bash
ansible windows -i inventories/winrm.yml \
  -m ansible.windows.win_ping --ask-pass
```

Mặc định ví dụ yêu cầu listener HTTPS đã cấu hình đúng và controller tin cậy CA. Nếu dùng CA nội bộ, có thể cấu hình `ansible_winrm_ca_trust_path` trỏ đến bộ CA hợp lệ theo hướng dẫn plugin. Không đặt `ansible_winrm_server_cert_validation: ignore` trên production vì sẽ bỏ qua xác minh danh tính máy chủ.

Trong domain có thể chuyển sang Kerberos:

```yaml
ansible_connection: ansible.builtin.winrm
ansible_winrm_transport: kerberos
ansible_winrm_scheme: https
ansible_port: 5986
ansible_winrm_server_cert_validation: validate
ansible_user: automation@EXAMPLE.TEST
```

Plugin `psrp` có lựa chọn `ansible_psrp_auth: negotiate` ưu tiên Kerberos rồi fallback NTLM; không nên cho rằng `winrm` có tham số `negotiate` cùng hành vi. Khi cần xác thực rõ ràng, khai báo `kerberos` hoặc `ntlm` phù hợp.

## 9. SSH trên Windows: điều kiện hỗ trợ và cấu hình đúng shell

### 9.1. Điều kiện tiên quyết

SSH là lựa chọn hấp dẫn nếu đội vận hành đã chuẩn hóa SSH key, SSH host key và luồng truy cập mạng. Tuy nhiên với Windows, phải đồng thời thỏa điều kiện **Ansible, Windows và OpenSSH**:

1. Controller chạy `ansible-core 2.18` hoặc bản mới hơn có hỗ trợ SSH trên Windows.
2. Host dùng bản **OpenSSH Server tích hợp với Windows** có phiên bản tối thiểu `7.9.0.0` theo hướng dẫn Ansible; mặc định Windows Server 2022 là mốc hỗ trợ chính thức thực tế.
3. Dịch vụ `sshd` đã cấu hình và được phép truy cập từ controller qua TCP 22.
4. Đã có tài khoản và phương thức xác thực được phê duyệt (SSH key, GSSAPI hoặc password khi chính sách cho phép).
5. Kiểu shell trong inventory trùng `DefaultShell` được cấu hình trên host.

Kiểm tra capability và service bằng PowerShell trên host:

```powershell
Get-WindowsCapability -Online -Name OpenSSH.Server*
Get-Service -Name sshd -ErrorAction SilentlyContinue
Get-Command sshd.exe -ErrorAction SilentlyContinue | Select-Object Source
```

Trên một máy chủ lab thuộc phiên bản được hỗ trợ, người quản trị có thể cài capability, khởi động và đặt service tự chạy bằng các lệnh sau **sau khi kiểm tra chính sách thay đổi**:

```powershell
# Minh họa cho máy lab đủ điều kiện, cần quyền quản trị.
Add-WindowsCapability -Online -Name OpenSSH.Server~~~~0.0.1.0
Set-Service -Name sshd -StartupType Automatic
Start-Service -Name sshd
```

Không chạy lại thao tác cài đặt nếu feature đã tồn tại. Cấu hình firewall có thể triển khai bằng Group Policy hoặc cơ chế quản lý hạ tầng, chỉ cho phép controller hoặc subnet quản trị cụ thể thay vì mở cho toàn mạng.

### 9.2. Cấu hình DefaultShell và ansible_shell_type

Windows OpenSSH thường dùng `cmd.exe` khi chưa đặt `DefaultShell`, nhưng tài liệu Ansible khuyến nghị chuyển sang `powershell.exe` để tương thích và hiệu năng tốt hơn với tác vụ Ansible. Trên host, **đọc** cấu hình hiện tại:

```powershell
Get-ItemProperty -Path 'HKLM:\SOFTWARE\OpenSSH' -Name DefaultShell -ErrorAction SilentlyContinue
```

Nếu chính sách cho phép dùng PowerShell và đã xác nhận quyền quản trị, cấu hình shell mặc định:

```powershell
New-ItemProperty -Path 'HKLM:\SOFTWARE\OpenSSH' -Name DefaultShell -Value 'C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe' -PropertyType String -Force
```

Thiết lập trên áp dụng cho kết nối SSH mới. Khi đổi shell bằng Ansible trong cùng playbook, gọi `ansible.builtin.meta: reset_connection` trước khi tiếp tục task để Ansible không dùng lại kết nối cũ. Nếu host giữ nguyên `cmd.exe` thì inventory phải khai báo `ansible_shell_type: cmd`.

**Không đặt `ansible_shell_type: powershell` chỉ vì Windows có PowerShell.** Giá trị này phải phản ánh shell OpenSSH thật sự khởi chạy, nếu không các lệnh module có thể thất bại dù SSH authentication thành công.

### 9.3. Inventory SSH dùng khóa đã được cấp

`inventories/ssh.yml`:

```yaml
---
all:
  children:
    windows:
      hosts:
        win-ssh.example.test:
          ansible_host: win-ssh.example.test
          ansible_connection: ansible.builtin.ssh
          ansible_user: automation
          ansible_port: 22
          ansible_shell_type: powershell
          ansible_ssh_private_key_file: /secure/ansible/keys/windows_lab
```

Đường dẫn khóa trên chỉ mang tính minh họa; private key thật phải nằm ở vị trí bảo mật của controller và được cấp quyền đúng. Dùng `ansible_shell_type: powershell` vì ví dụ giả định `DefaultShell` đã đổi sang PowerShell. Nếu môi trường dùng `cmd`, đổi inventory tương ứng.

Lệnh thử:

```bash
# Xác minh host key và xác thực của SSH trước khi gọi Ansible.
ssh -i /secure/ansible/keys/windows_lab automation@win-ssh.example.test

# Khi SSH đã hoạt động và shell khớp, thử module Windows.
ansible windows -i inventories/ssh.yml \
  -m ansible.windows.win_ping
```

Hãy xác minh SSH host key fingerprint từ một nguồn đáng tin trước khi chấp nhận trên controller. Không cấu hình `StrictHostKeyChecking=no` chỉ để tránh thông báo cảnh báo; cách này làm mất khả năng kiểm tra danh tính host.

**Tài khoản Administrators và authorized_keys:** trên Windows OpenSSH, file dùng cho các tài khoản thuộc nhóm Administrators có thể là `C:\ProgramData\ssh\administrators_authorized_keys`, không phải `.ssh\authorized_keys` trong profile. Phải kiểm tra `C:\ProgramData\ssh\sshd_config` và quyền ACL của file. SSH key authentication không tự cấp quyền SMB hoặc quyền truy cập máy khác trong một bước xác thực tiếp theo.

## 10. Chọn phương thức xác thực an toàn

| Phương thức | WinRM/PSRP | SSH Windows | Lưu ý |
| --- | --- | --- | --- |
| Kerberos | Phù hợp với tài khoản Active Directory; có thể cấu hình delegation. | GSSAPI với ticket và server hỗ trợ. | Cần DNS, SPN, thời gian đồng bộ, ticket hợp lệ và chính sách AD. |
| NTLM | Có thể dùng local/domain; nên triển khai với HTTPS được xác thực. | Không phải cơ chế SSH login thông thường. | Cơ chế cũ và không cung cấp delegation bình thường. |
| Basic | Có trong WinRM, nhưng chỉ nên dùng qua HTTPS, thường cho tài khoản local. | Xác thực mật khẩu SSH là cơ chế khác. | Basic qua HTTP không mã hóa mật khẩu ở mức tương đương và có nguy cơ bị đọc. |
| Certificate | X.509 trên WinRM/PSRP, có yêu cầu ánh xạ tài khoản riêng. | SSH key pair, khác với X.509 của WinRM. | Không nhầm chứng chỉ HTTPS listener với chứng chỉ xác thực người dùng. |
| CredSSP | Hỗ trợ chuyển thông tin xác thực cho double-hop trong một số tình huống. | Không phải kiểu đăng nhập SSH chuẩn. | Có rủi ro lộ credentials cho host trung gian; chỉ dùng khi thực sự cần. |
| SSH key | Không dùng SSH key để đăng nhập WinRM/PSRP. | Phù hợp với quản trị tự động qua SSH. | Cần bảo vệ private key, xác minh host key và đánh giá double-hop. |

**HTTP WinRM và tính bí mật:** Với Kerberos/NTLM/CredSSP, cơ chế message encryption có thể bảo vệ payload ngay khi dùng HTTP, tùy plugin và chính sách. Nhưng Basic qua HTTP không có bảo vệ tương ứng. Khi thiết kế hệ thống quản trị mới, HTTPS có chứng chỉ được kiểm chứng thường là lựa chọn dễ kiểm soát hơn. Không bật `AllowUnencrypted` để khắc phục lỗi cấu hình.

**Double-hop:** Ansible có thể đăng nhập vào Windows host A nhưng tác vụ trên A cần truy cập share mạng/SQL host B. Tài khoản trong network logon không mặc nhiên có credentials hợp lệ để đi thêm bước đó. Với SSH key thường không có delegation; WinRM NTLM cũng không tự giải quyết. Có thể nghiên cứu Kerberos/GSSAPI delegation được phép hoặc `become` với tài khoản đã cấp quyền cụ thể. Không bật CredSSP/delegation rộng khi chưa hiểu phạm vi và rủi ro.

## 11. Một playbook thử nghiệm dùng chung cho ba loại kết nối

Lợi ích của việc đặt connection variables trong inventory là **playbook xử lý Windows có thể dùng chung** cho nhiều kiểu kết nối. Tạo `playbooks/test_connection.yml`:

```yaml
---
- name: Kiểm tra kết nối và phiên PowerShell trên Windows
  hosts: windows
  gather_facts: false

  tasks:
    - name: Đảm bảo module Windows có thể thực thi
      ansible.windows.win_ping:

    - name: Đọc phiên bản PowerShell
      ansible.windows.win_powershell:
        script: |
          $PSVersionTable.PSVersion.ToString()
      register: ps_version
      changed_when: false

    - name: Báo kết quả chỉ chứa dữ liệu không nhạy cảm
      ansible.builtin.debug:
        msg: >-
          Host {{ inventory_hostname }}:
          PowerShell={{ ps_version.output | first }},
          kết nối thành công.
```

Task `win_ping` thử Ansible có thể thực thi module Windows; đây **không phải ICMP ping**. Task `win_powershell` là phép đo chỉ đọc nên đặt `changed_when: false`.

Từ thư mục dự án:

```bash
# Xem phạm vi trước khi chạy.
ansible-playbook -i inventories/psrp.yml \
  playbooks/test_connection.yml --list-hosts

# PSRP với mật khẩu kết nối được nhập tương tác.
ansible-playbook -i inventories/psrp.yml \
  playbooks/test_connection.yml --ask-pass

# WinRM với local account qua NTLM/HTTPS.
ansible-playbook -i inventories/winrm.yml \
  playbooks/test_connection.yml --ask-pass

# SSH key (đường dẫn private key đã được cấu hình).
ansible-playbook -i inventories/ssh.yml \
  playbooks/test_connection.yml
```

Lựa chọn `--ask-pass` dùng cho các ví dụ muốn nhập mật khẩu trong terminal. Khi tổ chức dùng Kerberos ticket hoặc secret store, phương án cấp credentials có thể khác. `--syntax-check` xác nhận playbook hợp lệ nhưng **không** bảo đảm listener, certificate, mật khẩu hay quyền Windows đúng; phải chạy task thật trên máy canary để kiểm chứng kết nối.

Không dùng `ansible.builtin.ping` để thử Windows như trên Linux; module `ansible.windows.win_ping` mới phù hợp. Các module POSIX như `ansible.builtin.apt` không tự chạy được trên Windows chỉ vì đổi plugin sang SSH.

## 12. Những biến inventory quan trọng và sự khác biệt

| Cấu hình | PSRP | WinRM | SSH |
| --- | --- | --- | --- |
| Plugin | `ansible_connection: psrp` | `ansible_connection: winrm` | `ansible_connection: ssh` |
| Cổng | HTTP 5985, HTTPS 5986 | HTTP 5985, HTTPS 5986 | 22 |
| HTTPS/giao thức | `ansible_psrp_protocol: https` | `ansible_winrm_scheme: https` | Dùng SSH, không dùng biến WinRM |
| Xác thực | `ansible_psrp_auth: kerberos/ntlm/...` | `ansible_winrm_transport: kerberos/ntlm/...` | SSH key, SSH GSSAPI hoặc password |
| Kiểm chứng TLS | `ansible_psrp_cert_validation: validate` | `ansible_winrm_server_cert_validation: validate` | SSH host key/known_hosts |
| CA tùy chỉnh | `ansible_psrp_ca_cert` | `ansible_winrm_ca_trust_path` | Không áp dụng cùng cơ chế |
| Timeout điều khiển | `ansible_psrp_operation_timeout`, `ansible_psrp_read_timeout` | `ansible_winrm_operation_timeout_sec`, `ansible_winrm_read_timeout_sec` | Các biến timeout SSH |
| Shell | PowerShell Remoting | Windows qua WinRM | **`ansible_shell_type: powershell`** hoặc `cmd` |
| Python dependency controller | `pypsrp` | `pywinrm` | OpenSSH client |
| Kiểm tra module | `ansible.windows.win_ping` | `ansible.windows.win_ping` | `ansible.windows.win_ping` |

Đừng chỉnh timeout theo cảm tính. Các cặp operation/read timeout có quan hệ, thời gian đọc thường phải lớn hơn thời gian operation; đặt giá trị theo tài liệu đúng plugin. Khi thay `psrp` bằng `winrm`, **thay cả tên biến**, vì plugin không tự hiểu mọi tùy chọn của plugin kia.

## 13. Mật khẩu và khóa phải được quản lý độc lập với playbook

Trong hệ thống tự động hóa, `ansible_user` có thể là tên tài khoản cấu hình được phép chia sẻ, nhưng `ansible_password`, private key SSH, keytab Kerberos và mật khẩu nâng quyền phải được kiểm soát.

Ansible Vault có thể lưu file YAML bí mật dưới dạng mã hóa:

```yaml
# Chỉ minh họa nội dung khi đang được chỉnh trong Vault editor:
vault_windows_password: "REPLACE_IN_PRIVATE_VAULT_EDITOR"
```

Inventory (hoặc `group_vars`) tham chiếu:

```yaml
ansible_password: "{{ vault_windows_password }}"
```

Khi chạy, sử dụng vault password bằng `--vault-id` hoặc nguồn khóa của pipeline đã được cấu hình. Không commit plaintext password/SSH private key, không đưa secret vào tham số lệnh có thể bị shell history ghi lại, và không bật `-vvvv` hoặc xuất `debug` chứa giá trị secret trên pipeline chia sẻ.

Với SSH key, file private key nằm trên **controller** trong vùng bảo vệ, public key được cài vào `authorized_keys` phù hợp trên Windows. Quyền SSH không đồng nghĩa quyền administrator; tài khoản Ansible chỉ nên được cấp các quyền cần thiết cho role và playbook.

## 14. Khi kết nối thất bại: chẩn đoán theo lớp

| Lỗi/biểu hiện | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Timeout port 5986 hoặc `UNREACHABLE` | Chưa có listener HTTPS, firewall chặn, host/DNS sai. | Kiểm tra `Get-Service WinRM`, `winrm enumerate winrm/config/Listener` và TCP từ controller. |
| `CERTIFICATE_VERIFY_FAILED` | CA không tin cậy, certificate sai FQDN hoặc hết hạn. | Cấp CA/certificate đúng và giữ `validate`; không tắt kiểm chứng danh tính server. |
| Kerberos báo lỗi SPN/realm | Dùng IP thay hostname, DNS/SPN sai, clock lệch hoặc ticket thiếu. | Kiểm tra FQDN, domain controller, thời gian, ticket bằng công cụ Kerberos. |
| `401 Unauthorized` hoặc `Access denied` | Mật khẩu sai, tài khoản khóa, chính sách UAC/network logon/WinRM endpoint. | Kiểm tra user, event log Windows và quyền của tài khoản thực tế. |
| `No module named winrm` hoặc `pypsrp` | Thiếu dependency ở đúng môi trường Ansible. | Cài `pywinrm`/`pypsrp` vào virtualenv/pipx đang chạy `ansible`. |
| PSRP không xác thực như cấu hình | Dùng `ansible_winrm_transport` thay `ansible_psrp_auth`. | So lại bảng biến theo đúng plugin. |
| SSH đăng nhập được nhưng module Windows lỗi | `ansible_shell_type` khác `DefaultShell`, hoặc phiên bản OpenSSH không hỗ trợ. | Đọc registry shell, kiểm tra `sshd` và mốc hỗ trợ Ansible/Windows. |
| SSH key hợp lệ nhưng Windows từ chối | `authorized_keys` sai vị trí/ACL, nhất là user thuộc Administrators. | Kiểm tra `sshd_config`, `C:\ProgramData\ssh\administrators_authorized_keys`, quyền NTFS. |
| `win_ping` thành công nhưng đọc SMB/DPAPI thất bại | Double-hop, network logon hoặc quyền service khác. | Thiết kế delegation hoặc `become` theo least privilege; kiểm tra danh tính task. |
| `ansible.builtin.ping` báo lỗi trên Windows | Dùng module Linux/Python không phù hợp. | Dùng `ansible.windows.win_ping`. |
| Playbook chạy ổn trên canary nhưng lỗi trên host khác | Firewall, proxy, OS build, CA hoặc shell không đồng nhất. | Tách inventory theo đặc điểm kết nối; kiểm chứng từng nhóm. |

Muốn điều tra sâu, có thể dùng `-vvv` hoặc `-vvvv` trên một canary nhưng phải bảo vệ log vì verbosity có thể để lộ metadata kết nối và giá trị nhạy cảm. Cần kiểm tra đúng Windows Event Log/WinRM Operational log và log của `sshd` theo phương án được nhóm quản trị phê duyệt.

## 15. Chuyển đổi kết nối theo từng đợt

Một môi trường đã chạy `winrm` có thể muốn chuyển sang `psrp` để đánh giá hiệu năng hoặc SSH để hợp nhất cách quản trị. Phương án chuyển đổi đáng tin cậy gồm:

1. **Ghi nhận baseline:** phiên bản Ansible, Windows/OpenSSH, thư viện controller, loại xác thực, listener và những playbook đại diện.
2. **Tạo inventory thử nghiệm độc lập:** chuyển đúng các biến `ansible_winrm_*` sang `ansible_psrp_*`, hoặc chuẩn bị SSH key/host key và `ansible_shell_type`. Giới hạn một host canary.
3. **Thử kết nối và tác vụ thực:** `win_ping`, PowerShell, copy file, service, registry, thao tác tài nguyên mạng nếu có.
4. **Đo kết quả:** so sánh thời gian, tỷ lệ timeout, quyền và hành vi log; phân biệt lỗi plugin với lỗi certificate hoặc AD.
5. **Triển khai theo nhóm:** cập nhật inventory có review; khi phát hiện sai khác, dừng rollout và sử dụng lại phương án kết nối đã được kiểm chứng cho các host chưa chuyển.

Dùng nhóm inventory rõ ràng để tránh biến kết nối xung đột:

```yaml
# Trích đoạn minh họa: cần bổ sung xác thực/certificate/port khi dùng thật.
all:
  children:
    windows_psrp:
      vars:
        ansible_connection: ansible.builtin.psrp
        ansible_psrp_protocol: https
      hosts:
        win-ad-01.example.test: {}
    windows_ssh:
      vars:
        ansible_connection: ansible.builtin.ssh
        ansible_shell_type: powershell
      hosts:
        win-ssh-01.example.test: {}
```

Không đặt cùng một host vào hai nhóm có `ansible_connection` đối nghịch khi chưa kiểm soát rõ precedence/merge inventory. Nhiều host dùng cùng playbook Windows nhưng có connection plugin khác nhau là chuyện bình thường, miễn mỗi host nhận đúng biến.

## 16. Bài tập và câu hỏi tự kiểm tra

**Bài A — Đối chiếu hỗ trợ.** Ghi phiên bản `ansible --version`, hệ điều hành và OpenSSH của một Windows Server lab. Xác định SSH có nằm trong phạm vi hỗ trợ chính thức không. Giải thích vì sao OpenSSH có sẵn trên Server 2019 chưa đủ để mặc định chọn SSH.

**Bài B — WinRM/PSRP với cùng host.** Dùng listener HTTPS và chứng chỉ CA đáng tin trên một host lab. Tạo inventory `winrm` và `psrp` theo ví dụ, dùng cùng tài khoản và một playbook kiểm tra. Ghi lại thời gian và lỗi nếu có; không tự kết luận một plugin luôn nhanh hơn plugin kia.

**Bài C — Shell của SSH Windows.** Trên host đáp ứng hỗ trợ, đọc `DefaultShell`. Khai báo `ansible_shell_type` chính xác rồi chạy `win_ping`. Trong lab, thử thay biến shell bằng loại không khớp để quan sát lỗi và khôi phục giá trị đúng.

**Bài D — Quyền và double-hop.** Mô tả kịch bản playbook cần đọc share SMB trên máy thứ ba. Phân tích vì sao SSH key và WinRM NTLM có thể kết nối thành công nhưng vẫn không có credentials cho SMB. Đề xuất thiết kế least privilege mà không mở rộng delegation vô điều kiện.

**Bài E — Mã hóa mật khẩu kết nối.** Tạo file Ansible Vault chứa mật khẩu giả lập, tham chiếu từ inventory, thử `win_ping` với khóa Vault. Kiểm tra rằng Git không chứa phiên bản plaintext hoặc file private key.

Câu hỏi tự đánh giá:

1. Vì sao `psrp` và `winrm` có thể dùng chung cổng 5986 nhưng không phải cùng connection plugin?
2. Điều kiện tối thiểu nào cần đạt để tuyên bố SSH trên Windows được Ansible hỗ trợ chính thức?
3. Giá trị `ansible_shell_type` phụ thuộc vào Windows có PowerShell hay phụ thuộc `DefaultShell` của OpenSSH?
4. Những điều kiện nào ngoài mật khẩu quyết định Kerberos hoạt động?
5. Vì sao không giải quyết lỗi TLS bằng `cert_validation: ignore` trong production?
6. Vì sao `win_ping` thành công nhưng task truy cập SMB/DPAPI vẫn có thể thất bại?
7. Khi đổi từ WinRM sang PSRP, cần thay những biến inventory nào?

## 17. Tài liệu tham khảo

- [Ansible — Managing Windows hosts](https://docs.ansible.com/projects/ansible/latest/os_guide/intro_windows.html): giới thiệu phạm vi host và ba connection plugin.
- [Ansible — Windows Remote Management](https://docs.ansible.com/projects/ansible/latest/os_guide/windows_winrm.html): listener, xác thực, HTTPS và hạn chế của WinRM.
- [Ansible — Windows SSH](https://docs.ansible.com/projects/ansible/latest/os_guide/windows_ssh.html): hỗ trợ chính thức từ Ansible 2.18, bản OpenSSH yêu cầu và cấu hình shell.
- [Ansible — `ansible.builtin.psrp` connection](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/psrp_connection.html): tùy chọn và phụ thuộc của PSRP.
- [Ansible — `ansible.builtin.winrm` connection](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/winrm_connection.html): cấu hình WinRM và biến `ansible_winrm_*`.
- [Ansible — `ansible.builtin.ssh` connection](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/ssh_connection.html): các tùy chọn SSH.
- [Ansible — `ansible.windows.win_ping`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/windows/win_ping_module.html): kiểm tra hoạt động module trên host Windows.
- [Ansible — Ansible Vault](https://docs.ansible.com/projects/ansible/latest/vault_guide/vault.html): mã hóa thông tin xác thực.

**Ghi nhớ:** Chọn kết nối Windows dựa vào **phiên bản được hỗ trợ, hạ tầng quản trị hiện có, xác thực và yêu cầu vận hành**. PSRP và WinRM dùng chung nền tảng WSMan nhưng có plugin/biến riêng; SSH đòi hỏi Windows/OpenSSH và Ansible phù hợp với hỗ trợ chính thức, đồng thời phải đặt `ansible_shell_type` khớp shell thật. Một inventory rõ ràng và phép thử `win_ping` trên canary giúp triển khai role và playbook an toàn trên nhiều máy.
