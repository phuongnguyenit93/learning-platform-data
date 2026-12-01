# Bảo vệ thông tin xác thực và chẩn đoán giới hạn xác thực nhiều chặng trên Windows với Ansible

Khi Ansible cấu hình Windows, **kết nối thành công vào máy Windows không đồng nghĩa tiến trình trên máy đó được phép dùng cùng danh tính để truy cập máy thứ ba**. Ví dụ, control node đăng nhập `WINAPP01` bằng WinRM nhưng task cài đặt từ `\\files01.corp.example\packages` báo *Access is denied*. Lỗi này có thể liên quan đến **double-hop authentication** (xác thực nhiều chặng), chứ không nhất thiết do mật khẩu sai hoặc thư mục chia sẻ không tồn tại.

Mặt khác, cách giải quyết thiếu thận trọng — bật chuyển tiếp credential rộng khắp, lưu `ansible_password` dạng plaintext hoặc tắt xác minh chứng chỉ WinRM — lại làm tăng rủi ro lộ thông tin xác thực. Bài học này hướng dẫn **bảo vệ credential, nhận diện đúng giới hạn đăng nhập từ xa và chẩn đoán từng chặng** trước khi quyết định sử dụng Kerberos delegation, CredSSP, `become` hoặc một thiết kế triển khai không cần chuyển tiếp danh tính.

Bài thuộc chương **Windows** của module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`. Kiến thức về inventory, kết nối, playbook, module, biến Jinja2, roles, collections và Ansible Vault được vận dụng để quản lý đồng nhất nhiều máy Windows, đồng thời kiểm tra thay đổi và kiểm soát quyền truy cập.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Nhận biết sự khác nhau giữa xác thực vào Windows qua WinRM/PSRP/SSH và xác thực tiếp tới SMB/SQL/HTTP ở máy thứ ba.
- Hiểu *logon session*, *access token*, Kerberos ticket và vì sao NTLM thường gặp giới hạn double-hop.
- So sánh Basic, NTLM, Kerberos, CredSSP và khả năng delegation của từng kiểu kết nối.
- Tổ chức biến `ansible_user`, `ansible_password`, `ansible_become_password` trong inventory và Vault mà không commit secret ở dạng plaintext.
- Chọn kết nối WinRM qua HTTPS với chứng chỉ được xác minh, hoặc cấu hình message encryption phù hợp theo chính sách hệ thống.
- Thực hiện các bước chẩn đoán DNS, port, Kerberos/SPN, tài khoản, quyền chia sẻ SMB/NTFS và chặng thứ hai.
- Đánh giá các phương án giảm nhu cầu delegation, cấu hình Kerberos delegation có kiểm soát, `runas` qua `become` và CredSSP.
- Thiết lập nguyên tắc ghi log, `no_log`, quyền truy cập và xử lý sự cố credential an toàn.

## 2. Double-hop là gì?

Giả sử hệ thống có ba thành phần:

~~~text
[Control node Linux/CI]  --(chặng 1: WinRM, Kerberos/NTLM)-->  [WINAPP01]
                                                              |
                                                              | (chặng 2: SMB)
                                                              v
                                                       [FILE01: \\FILE01\packages]
~~~

- **Chặng 1:** Ansible xác thực từ control node vào `WINAPP01`. Nếu tài khoản được chấp nhận và WinRM cho phép đăng nhập, module có thể chạy trên máy Windows này.
- **Chặng 2:** Module trên `WINAPP01` cần đọc `\\FILE01\packages\app.msi`. `FILE01` yêu cầu một danh tính có quyền đọc tài nguyên mạng.
- **Vấn đề:** Danh tính hoặc bằng chứng xác thực dùng trong chặng 1 có thể không được phép hoặc không có khả năng chuyển tiếp để thực hiện chặng 2.

Kết quả điển hình: lệnh thao tác file local trên `WINAPP01` chạy được, nhưng truy cập UNC share thất bại dù cùng tài khoản có thể mở share khi đăng nhập tương tác trực tiếp bằng Remote Desktop.

~~~mermaid
flowchart LR
    A["Ansible control node"] -->|"Chặng 1: WinRM/PSRP"| B["WINAPP01<br/>Remote logon"]
    B -->|"Chặng 2: SMB/HTTP/SQL"| C["FILE01 / dịch vụ nội bộ"]
    B -. "Không có delegated credentials?" .-> D["Access denied<br/>hoặc xác thực lại thất bại"]
    A -->|"Phương án thay thế:<br/>chuyển artifact trực tiếp"| B
~~~

**Điều cần phân biệt:** Lỗi double-hop là vấn đề *danh tính có được phép dùng ở chặng tiếp theo hay không*. Nó khác với việc port 5986 bị chặn, Kerberos ở chặng 1 không lấy được ticket, hoặc ACL của file share không cho tài khoản đọc ngay cả khi đã xác thực thành công.

## 3. Windows quản lý phiên đăng nhập từ xa như thế nào?

Khi kết nối từ xa, Windows tạo **logon session** và **access token** cho danh tính được xác thực. Token quyết định quyền local của tiến trình. Tuy nhiên, token local không đồng nghĩa có sẵn mật khẩu hay Kerberos ticket được phép dùng để chứng minh danh tính trước một máy khác.

Một vài khái niệm:

| Khái niệm | Ý nghĩa trong Ansible |
|---|---|
| **Remote/network logon** | Phiên điều khiển do WinRM/SSH tạo; có thể bị giới hạn khả năng tương tác, truy cập DPAPI và dùng credential ra mạng |
| **Access token** | Thể hiện danh tính/nhóm/quyền trong tiến trình Windows; có thể đủ quyền local mà vẫn thiếu quyền xác thực ra máy khác |
| **Kerberos TGT** | Ticket giúp yêu cầu service ticket; khả năng *forwardable* và chính sách AD liên quan đến delegation |
| **Service ticket / SPN** | Kerberos xác thực tới dịch vụ cụ thể, ví dụ `HTTP/winapp01.corp.example` hoặc `cifs/files01.corp.example` |
| **Credential delegation** | Cấp khả năng cho máy trung gian dùng danh tính phù hợp để kết nối dịch vụ ở chặng tiếp |
| **UAC và tài khoản local** | Có thể khiến token của tài khoản quản trị local bị lọc khi truy cập từ xa; không nên nhầm với double-hop |

**Một người dùng là local Administrator trên `WINAPP01` vẫn có thể bị từ chối trên `FILE01`.** Quyền quản trị của máy thứ hai không tự cấp quyền lên SMB share hoặc filesystem của máy thứ ba.

### Khi nào đây không phải double-hop?

Nếu `ansible.windows.win_ping` chưa chạy được, lỗi nhiều khả năng xảy ra **trước** chặng thứ hai: DNS, WinRM listener, firewall, TLS, Kerberos, mật khẩu hoặc quyền đăng nhập. Nếu chỉ một UNC path bị từ chối còn các đường dẫn UNC khác hoạt động, cần kiểm tra **ACL share và NTFS, cấu hình SMB hoặc tên tài nguyên** trước khi thay đổi cơ chế delegation.

## 4. So sánh các cơ chế xác thực WinRM/PSRP

Ansible dùng connection plugin `winrm` hoặc `psrp` để chạy trên Windows qua WinRM. Có thể dùng SSH trên Windows được hỗ trợ, nhưng cần xem xét riêng cơ chế đăng nhập và delegation.

| Cơ chế | Danh tính thường dùng | Delegation chặng hai? | Gợi ý sử dụng |
|---|---|---|---|
| **Basic** | Tài khoản local | Không | Chỉ cân nhắc khi có HTTPS hợp lệ; Basic tự thân không mã hóa password |
| **NTLM** | Tài khoản local hoặc domain | **Không** | Hợp cho kết nối đơn giản nhưng không giải quyết double-hop; ưu tiên HTTPS |
| **Kerberos** | Tài khoản AD/domain | **Có, nếu được cấu hình** | Thường là lựa chọn ưu tiên trong domain; phải có cấu hình delegation và Kerberos hợp lệ |
| **CredSSP** | Tài khoản local hoặc domain | **Có** | Chỉ dùng với host thực sự tin cậy và khi có lý do rõ ràng; thông tin xác thực được chuyển đến host trung gian |
| **Certificate** | Ánh xạ tới tài khoản local | Không | Giảm nhu cầu password ở chặng 1 nhưng không tự giải quyết double-hop |
| **PSRP Negotiate** | Ưu tiên Kerberos, có thể fallback NTLM | Tùy cơ chế thực tế | Cần kiểm tra có thật sự dùng Kerberos hay bị fallback |

Các tham số cấu hình khác nhau theo connection plugin:

~~~yaml
# Chọn một cặp tương ứng, không trộn hai plugin trong cùng host
# WinRM
ansible_connection: winrm
ansible_winrm_transport: kerberos

# Hoặc dùng PSRP
# ansible_connection: psrp
# ansible_psrp_auth: kerberos
~~~

**Không suy luận rằng dùng Kerberos đồng nghĩa tự động có quyền chặng hai.** Kerberos authentication có thể thành công nhưng delegation chưa được yêu cầu, user không được delegate, ticket không forwardable, SPN của tài nguyên đích không hợp lệ hoặc chính sách AD từ chối.

### Lựa chọn bảo vệ đường truyền

- **WinRM qua HTTPS** dùng TLS và cần kiểm tra đúng danh tính máy chủ qua chứng chỉ tin cậy. Port thông dụng là **5986**.
- **WinRM qua HTTP** thường dùng port **5985**; Kerberos và CredSSP có cơ chế mã hóa thông điệp, nhưng không đồng nghĩa bạn có thể bỏ qua chính sách bảo mật kết nối. NTLM qua HTTP không nên là lựa chọn ưu tiên vì cơ chế bảo vệ yếu hơn.
- **Basic qua HTTP** có thể làm lộ credential vì Basic chỉ dùng encoding Base64, không phải mã hóa.
- Không cấu hình `ansible_winrm_server_cert_validation: ignore` hoặc `ansible_psrp_cert_validation: ignore` trong production như cách sửa lỗi TLS mặc định.
- Không bật `AllowUnencrypted` trên máy Windows để chữa lỗi kết nối, vì có thể cho phép giao tiếp không được bảo vệ.

Với nội bộ doanh nghiệp, chứng chỉ cấp bởi CA nội bộ được control node tin cậy là hướng thông thường để triển khai HTTPS. Nếu cần chỉ định CA riêng, `winrm` dùng `ansible_winrm_ca_trust_path`; `psrp` dùng `ansible_psrp_ca_cert`.

## 5. Lưu thông tin xác thực trong inventory và Ansible Vault

**Đừng commit mật khẩu trong inventory plaintext hoặc trong task.** Tệp `inventory.ini` chỉ cần định danh host:

~~~ini
[windows]
winapp01.corp.example
winapp02.corp.example
~~~

Với nhóm `windows`, có thể dùng cấu trúc:

~~~text
ansible-project/
├── inventory.ini
├── group_vars/
│   └── windows/
│       ├── connection.yml       # Không chứa giá trị bí mật
│       └── vault.yml            # Toàn bộ file được Vault mã hóa
└── test-windows.yml
~~~

Nội dung `group_vars/windows/connection.yml`:

~~~yaml
---
ansible_connection: winrm
ansible_winrm_transport: kerberos
ansible_winrm_scheme: https
ansible_port: 5986

# Tên tài khoản/danh tính ví dụ thuộc AD giả định
ansible_user: "svc_ansible@CORP.EXAMPLE"
ansible_password: "{{ vault_windows_login_password }}"
~~~

Nội dung **trước khi mã hóa** `group_vars/windows/vault.yml`:

~~~yaml
---
# Chỉ minh họa cấu trúc; điền secret thực qua kênh an toàn
vault_windows_login_password: "MAT_KHAU_DUOC_CAP_AN_TOAN"
~~~

Để tạo trực tiếp dưới dạng Vault ciphertext:

~~~bash
mkdir -p group_vars/windows
ansible-vault create --vault-id prod@prompt group_vars/windows/vault.yml
~~~

Dán cấu trúc YAML vào editor do `ansible-vault` mở và nhập secret thật qua quy trình quản lý của đội. **Không tạo file plaintext rồi commit trước khi mã hóa.** Mật khẩu Vault dùng để giải mã cũng phải được cấp từ kênh riêng, không lưu chung trong Git với tệp ciphertext.

Playbook kết nối đơn giản:

~~~yaml
---
- name: Kiểm tra kết nối đến Windows
  hosts: windows
  gather_facts: false
  tasks:
    - name: Kiểm tra module Windows có thể chạy
      ansible.windows.win_ping:
~~~

Chạy trên control node có các thư viện kết nối/collection cần thiết:

~~~bash
ansible-playbook -i inventory.ini test-windows.yml --vault-id prod@prompt
~~~

**Lưu ý:** `ansible.windows.win_ping` kiểm tra thực thi module Windows qua Ansible, không phải ICMP ping; nó chỉ xác nhận kết nối và khả năng thực thi cơ bản ở **chặng một**.

### Những chỗ secret có thể bị lộ dù đã dùng Vault

Vault mã hóa **dữ liệu khi lưu trữ**. Khi Ansible giải mã để kết nối, giá trị có thể tồn tại trong bộ nhớ và được truyền tới plugin xác thực. Phải bảo vệ cả các vị trí khác:

| Điểm rủi ro | Biện pháp |
|---|---|
| `ansible_password`/`ansible_become_password` trong Git | Dùng Vault, secret manager hoặc credential store của CI |
| Vault password cùng repository | Lưu riêng; cấp khi chạy bằng prompt, nguồn mật khẩu được quản lý hoặc job credential |
| Output, callback, log CI | Không in secret, `no_log: true` ở task nhạy cảm, giới hạn quyền và thời gian lưu log |
| Script PowerShell/installer | Tránh echo tham số nhạy cảm, tránh truyền password trên command line |
| Extra-vars trong shell history | Không truyền `-e ansible_password=...` dạng literal |
| Tệp cấu hình Windows | Dùng NTFS ACL theo nguyên tắc ít quyền, tránh đặt plaintext lâu dài nếu không cần |
| Credential cache / phiên chạy CI | Giới hạn quyền runner, thời gian sống và quyền đọc artifact |

`no_log: true` là cơ chế bảo vệ output từ **task Ansible**; nó không xóa credential khỏi RAM và không ngăn script hoặc phần mềm bên ngoài Ansible tự ghi log.

## 6. Chẩn đoán theo từng chặng: bắt đầu từ nơi thất bại

Giả sử playbook kết nối `WINAPP01` thành công nhưng không thể đọc `\\files01.corp.example\packages\app.msi`. Nên kiểm tra có thứ tự, tránh bật CredSSP hoặc delegation ngay lập tức.

~~~mermaid
flowchart TD
    A["Ansible task thất bại"] --> B{"win_ping qua Ansible thành công?"}
    B -- Không --> C["Chặng 1: DNS, listener, TLS, xác thực, quyền WinRM"]
    B -- Có --> D{"Tài nguyên local trên WINAPP01 truy cập được?"}
    D -- Không --> E["Quyền local, phiên remote, ACL, UAC, DPAPI"]
    D -- Có --> F{"DNS và cổng dịch vụ chặng 2 thông?"}
    F -- Không --> G["DNS, firewall, SMB/HTTPS/SQL, routing"]
    F -- Có --> H{"Đã có khả năng xác thực tại chặng 2?"}
    H -- Không --> I["Double-hop: loại đăng nhập, ticket, delegation"]
    H -- Có --> J["Kiểm tra quyền share/NTFS và tài nguyên đích"]
~~~

### Bước 1 — Kiểm tra chặng 1 trên control node

~~~bash
# Các lệnh chỉ chạy trong môi trường được phép
ansible --version
ansible-galaxy collection list

# Kiểm tra có thể nói chuyện với WinRM/PSRP
ansible windows -i inventory.ini -m ansible.windows.win_ping \
  --vault-id prod@prompt
~~~

Nếu kết nối không thành công:

1. Xác minh tên `winapp01.corp.example` được DNS phân giải đúng, tránh dùng IP khi đang kỳ vọng Kerberos/SPN.
2. Xác minh Windows có WinRM listener phù hợp và firewall cho phép kết nối đến port đã chọn.
3. Với HTTPS, xem issuer/hostname/validity của certificate; cài CA tin cậy trên control node nếu cần.
4. Kiểm tra tài khoản tồn tại, đúng UPN/domain, chưa bị khóa, có quyền remote logon và được phép truy cập WinRM.
5. Kiểm tra Kerberos ticket và đồng bộ thời gian giữa client, KDC và máy đích.

Trên Windows đích, lệnh kiểm tra listener **chỉ đọc**:

~~~powershell
winrm enumerate winrm/config/Listener
Get-Service -Name WinRM
~~~

Trên control node Linux, có thể kiểm tra TCP 5986 (không chứng minh đăng nhập hợp lệ):

~~~bash
nc -zv winapp01.corp.example 5986
~~~

Không nhầm `Connection refused` hoặc timeout ở chặng một với double-hop.

### Bước 2 — Xác định phiên chạy và phép truy cập local

~~~yaml
---
- name: Đọc trạng thái danh tính trên Windows
  hosts: windows
  gather_facts: false
  tasks:
    - name: Danh tính đang thực thi task
      ansible.windows.win_command: whoami.exe
      register: identity_result
      changed_when: false

    - name: Chỉ hiển thị tên danh tính, không in credential
      ansible.builtin.debug:
        msg: "Process identity: {{ identity_result.stdout | trim }}"
~~~

`whoami.exe` hiển thị user tiến trình đang chạy; đây **không phải bằng chứng** rằng phiên có delegated credentials. Có thể dùng `whoami /all` trong phiên chẩn đoán được kiểm soát để xem nhóm và quyền, nhưng output có thể chứa thông tin tổ chức hoặc danh tính nhạy cảm.

### Bước 3 — Kiểm tra DNS và kết nối đến chặng 2 từ Windows

Lệnh PowerShell sau cần chạy **trên `WINAPP01`**, không phải trên control node:

~~~powershell
Resolve-DnsName files01.corp.example
Test-NetConnection -ComputerName files01.corp.example -Port 445
~~~

- Port 445 thông thường dùng cho SMB; nếu không thông, vấn đề có thể là firewall, routing, SMB service hoặc DNS.
- Port thông không chứng minh user có quyền đọc share.
- Nếu dùng HTTP/SQL thay SMB, kiểm tra DNS/port tương ứng với dịch vụ thật.

### Bước 4 — Thử chặng 2 bằng task chỉ đọc

~~~yaml
---
- name: Kiểm tra truy cập UNC từ Windows
  hosts: windows
  gather_facts: false
  tasks:
    - name: Kiểm tra có thấy artifact trên SMB hay không
      ansible.windows.win_powershell:
        script: |
          $artifact = '\\files01.corp.example\packages\app.msi'
          [bool](Test-Path -LiteralPath $artifact -PathType Leaf)
      register: smb_probe
      changed_when: false

    - name: Chỉ in kết quả true/false
      ansible.builtin.debug:
        msg: "UNC artifact accessible: {{ smb_probe.output | first | default(false) }}"
~~~

`Test-Path` trả `False` khi đường dẫn không thấy được, nhưng **không tự phân biệt** file không tồn tại, không có quyền, không có khả năng xác thực hoặc lỗi mạng. Nếu cần phân loại chi tiết, xem log thích hợp và thực hiện kiểm tra có kiểm soát bằng đúng danh tính; tránh in thông tin nhạy cảm của share vào log CI.

**Mốc chẩn đoán quan trọng:** Nếu `win_ping` thành công, một file local đọc được, port 445 thông nhưng UNC không đọc được, hãy kiểm tra cả **delegation** và **ACL tại `FILE01`**.

## 7. Kerberos: những điều kiện cần cho delegation

Kerberos là lựa chọn phổ biến trong hệ thống Windows có Active Directory, nhưng hoạt động chặng hai cần nhiều điều kiện đồng thời:

1. Control node và tài khoản kết nối được cấu hình Kerberos đúng domain/realm; DNS và thời gian phải phù hợp.
2. Xác thực chặng 1 thực sự dùng Kerberos, không fallback NTLM.
3. Ticket và cấu hình client/plugin cho phép yêu cầu delegation.
4. Chính sách AD cho user và máy nhận delegation cho phép điều đó. Một user đánh dấu *Account is sensitive and cannot be delegated* hoặc là thành viên **Protected Users** không được delegate theo cách này.
5. Máy/dịch vụ ở chặng hai được định danh chính xác bằng **SPN**, và cơ chế xác thực chặng hai có thể dùng Kerberos.
6. Cấu hình delegation của AD/KDC đáp ứng chính sách doanh nghiệp; không mở rộng quyền delegate chỉ để sửa một lỗi copy file.

### Kiểm tra Kerberos trên control node

Ví dụ trong domain giả định:

~~~bash
# Lấy TGT theo chính sách Kerberos hiện hành
kinit svc_ansible@CORP.EXAMPLE

# Kiểm tra đã nhận ticket và thời gian hết hạn
klist

# Kiểm tra khả năng lấy service ticket cho WinRM endpoint
kvno http/winapp01.corp.example
~~~

Các lệnh trên chỉ thích hợp khi control node đã có Kerberos client và cấu hình realm/KDC phù hợp. Không đưa mật khẩu vào command line. Giá trị SPN và cách đặt tên service phụ thuộc môi trường; phải so sánh với AD thực tế, không giả định mọi tổ chức dùng cùng tiền tố hoặc alias.

Nếu cần ticket có thể forward, Kerberos client có thể yêu cầu bằng `kinit -f` (tùy chính sách KDC). Có TGT dạng forwardable **chưa đủ** để delegation thành công: AD delegation policy và plugin cũng phải phù hợp.

### Cấu hình delegation tại Ansible

Chỉ bật sau khi đội quản trị AD/phòng bảo mật chấp thuận phạm vi:

~~~yaml
# Với connection plugin winrm và Kerberos
ansible_connection: winrm
ansible_winrm_transport: kerberos
ansible_winrm_kerberos_delegation: true
~~~

Hoặc nếu dùng PSRP:

~~~yaml
# Với connection plugin psrp và Kerberos
ansible_connection: psrp
ansible_psrp_auth: kerberos
ansible_psrp_negotiate_delegate: true
~~~

Trong các thiết lập trên, Ansible yêu cầu chuyển tiếp Kerberos credentials. **Chỉ thêm biến cấu hình không sửa được một SPN sai hoặc chính sách AD từ chối delegation.**

**Giới hạn bảo mật:** Delegation là khả năng nhạy cảm. Có nhiều mô hình và cơ chế kiểm soát ở cấp AD (ví dụ các kiểu *constrained delegation*), nhưng không nên tự bật **unconstrained delegation** toàn domain hoặc trên computer object chỉ vì một playbook cần SMB. Cần xác định dịch vụ đích cần thiết và kiểm tra chính sách phù hợp với hệ thống hiện hành.

### SPN và tên máy rất quan trọng

- Kerberos thường cần hostname/FQDN phù hợp với SPN đã đăng ký.
- Dùng `\\192.0.2.20\packages` thay vì `\\files01.corp.example\packages` có thể khiến truy cập không dùng Kerberos như mong đợi.
- Alias DNS có thể cần cấu hình SPN phù hợp với tên thực tế dùng để kết nối.
- Đối với SMB, thường liên quan SPN loại `cifs/<server>`; đối với WinRM là dịch vụ HTTP tương ứng endpoint.

Nếu chỉ chặng hai thất bại, kiểm tra cả **tài khoản** có quyền đọc `FILE01` và **tên dịch vụ** mà máy trung gian cố truy cập.

## 8. CredSSP: có thể vượt double-hop nhưng tăng bề mặt rủi ro

CredSSP cho phép máy Windows trung gian nhận credential để xác thực tiếp. Đây là một lựa chọn khi thực sự cần tương tác nhiều chặng, nhưng rủi ro cao hơn vì **máy trung gian được tin cậy giữ credential dùng cho chặng tiếp theo**.

Ví dụ cú pháp Ansible:

~~~yaml
# Chỉ sử dụng trong môi trường đã phê duyệt CredSSP
ansible_connection: winrm
ansible_winrm_transport: credssp
ansible_winrm_scheme: https
ansible_port: 5986
ansible_user: "svc_ansible@CORP.EXAMPLE"
ansible_password: "{{ vault_windows_login_password }}"
~~~

Hoặc với PSRP:

~~~yaml
ansible_connection: psrp
ansible_psrp_auth: credssp
~~~

**CredSSP không bật sẵn trên mọi Windows host**; cần cấu hình server/client và thư viện liên quan theo tài liệu kết nối. Đừng tự động bật toàn bộ môi trường để giải quyết một lần truy cập share.

Các yêu cầu đánh giá trước khi dùng CredSSP:

- Chỉ cấp credential cho các Windows host thực sự được quản lý và tin cậy, đã có chính sách vá lỗi và bảo vệ phù hợp.
- Không dùng tài khoản có đặc quyền domain rộng khi chỉ cần đọc một share.
- Dùng WinRM HTTPS với xác minh certificate; không đổi sang kết nối bỏ xác minh TLS để tránh lỗi cấu hình.
- Giới hạn hệ thống nào có thể truy cập, quyền SMB/NTFS, thời gian sống của credential và quyền truy cập log.
- Theo dõi mức độ truy cập của tài khoản, lập phương án thu hồi hoặc rotate khi máy trung gian bị xâm nhập.

CredSSP có thể giúp *double-hop* nhưng **không tự cấp ACL cho share**. Nếu tài khoản không được phép đọc `\\FILE01\packages`, vẫn bị từ chối.

## 9. `become` với `runas`: dùng credential tường minh cho tác vụ Windows

Một cách giải quyết khác là chạy **task cụ thể** dưới danh tính có credential tường minh bằng cơ chế `become` của Windows. Trong Ansible, phương thức dành cho Windows là **`runas`**.

Ví dụ giả định `CORP\svc_deploy` có quyền đọc share, mật khẩu được cấp bằng Vault/secret manager, và user kết nối ban đầu có đủ quyền quản trị trên Windows để dùng `runas`:

~~~yaml
---
- name: Kiểm tra SMB bằng danh tính triển khai riêng
  hosts: windows
  gather_facts: false

  tasks:
    - name: Đọc UNC share dưới danh tính được cấp quyền
      ansible.windows.win_powershell:
        script: |
          $p = '\\files01.corp.example\packages\app.msi'
          [bool](Test-Path -LiteralPath $p -PathType Leaf)
      become: true
      become_method: runas
      become_user: 'CORP\svc_deploy'
      vars:
        ansible_become_password: "{{ vault_win_become_password }}"
      register: share_probe
      changed_when: false
      no_log: true

    - name: Chỉ hiển thị trạng thái tổng quát
      ansible.builtin.debug:
        msg: "Đã hoàn tất phép thử UNC; xem kết quả trong môi trường được quản lý."
~~~

Mật khẩu `vault_win_become_password` phải được khai báo trong nguồn mã hóa được nạp cho play, tương tự biến Vault ở mục 5. Ví dụ đặt `no_log: true` cho task xử lý credential; điều này cũng che kết quả hữu ích để debug, nên khi thử nghiệm chỉ dùng dữ liệu giả hoặc thiết kế một bước chỉ trả boolean an toàn.

**Lợi ích:** `runas` có thể tạo phiên đăng nhập thích hợp để truy cập tài nguyên mạng khi có credential được cấp rõ ràng, thay vì phải chuyển tiếp credential của phiên WinRM ban đầu. Nó cũng có thể giúp một số chương trình bị giới hạn bởi remote network logon, như các thao tác phụ thuộc DPAPI hoặc Windows Update API.

**Giới hạn và điều kiện:**

- Tài khoản kết nối ban đầu thường phải là Administrator trên Windows host để sử dụng Windows `runas` của Ansible.
- Dịch vụ **Secondary Logon** (`seclogon`) cần hoạt động.
- Quyền đăng nhập của tài khoản `become_user` phải phù hợp với logon type; chính sách Windows có thể từ chối.
- Chỉ có credential đúng và đủ quyền trên chặng hai mới giúp vượt qua vấn đề; `become: true` đơn thuần không cấp quyền trên `FILE01`.
- Đây vẫn là cách trao credential cho task trên máy trung gian; phải giới hạn quyền và kiểm soát log.

### Đừng dùng `become` như “chìa khóa vạn năng”

Nếu lỗi là DNS, port 445 bị chặn, file không tồn tại hoặc share ACL từ chối tài khoản, `become` không sửa được nguyên nhân. Ngoài ra, nâng quyền quá rộng có thể mở thêm rủi ro. Hãy áp dụng ở **task cần dùng** thay vì bật vô điều kiện cho cả play.

## 10. Phương án thường đơn giản hơn: tránh chặng hai

Nhiều workflow không thật sự cần `WINAPP01` xác thực tới `FILE01`. Nếu artifact đã nằm trên control node hoặc build server, hãy cân nhắc chuyển file trực tiếp tới managed node:

~~~mermaid
flowchart LR
    A["Control node / CI<br/>artifact đã duyệt"] -->|"win_copy qua kết nối quản lý"| B["WINAPP01"]
    B --> C["Đường dẫn local<br/>C:\Deploy\app.msi"]
    C --> D["Cài đặt từ file local"]
~~~

Ví dụ, thay vì yêu cầu Windows đọc UNC share trong phiên WinRM:

~~~yaml
---
- name: Đưa gói MSI trực tiếp tới máy Windows
  hosts: windows
  gather_facts: false
  tasks:
    - name: Tạo thư mục nhận artifact
      ansible.windows.win_file:
        path: C:\Deploy
        state: directory

    - name: Chuyển gói từ control node sang managed node
      ansible.windows.win_copy:
        src: artifacts/app.msi
        dest: C:\Deploy\app.msi

    - name: Cài MSI từ đường dẫn local
      ansible.windows.win_package:
        path: C:\Deploy\app.msi
        state: present
~~~

Tệp `artifacts/app.msi` phải tồn tại trên **control node** và là gói MSI đã được kiểm tra. Ví dụ chỉ minh họa quy trình; trong production nên kiểm tra checksum/chữ ký, phiên bản, tùy chọn cài không tương tác và xử lý restart. `win_copy` chuyển nội dung từ control node, nên loại bỏ nhu cầu SMB outbound từ `WINAPP01` cho bước tải artifact này.

Lựa chọn khác:

- Đặt artifact trên HTTPS endpoint có certificate tin cậy rồi dùng `ansible.windows.win_get_url` với cơ chế xác thực riêng, quyền đọc tối thiểu.
- Dùng service account/gMSA, cơ chế cấp quyền hoặc identity được ứng dụng hỗ trợ; kiểm tra khả năng dùng trong phiên remoting cụ thể.
- Thực hiện bước tải artifact trên control node qua repository/API rồi chuyển đến Windows.
- Chạy tác vụ phụ thuộc tài nguyên mạng bằng một scheduled task đã được kiểm soát, khi phù hợp với chính sách và cần tách khỏi WinRM session.

Các cách này có thể giảm hoặc loại bỏ việc chuyển tiếp **danh tính đăng nhập Ansible** sang chặng hai. Vẫn phải bảo đảm kết nối, nguồn artifact và file đích được bảo vệ.

## 11. Vì sao SSH trên Windows cũng có thể gặp double-hop?

Một số hệ thống dùng connection plugin `ssh` với Windows thay WinRM/PSRP. Điều này thay đổi transport và cơ chế đăng nhập, **không loại bỏ tự động giới hạn credential ra mạng**.

Ví dụ inventory cơ bản:

~~~yaml
---
ansible_connection: ssh
ansible_shell_type: powershell
ansible_user: "svc_ansible@corp.example"
~~~

- SSH **public key authentication** thường không cung cấp thông tin xác thực Windows để truy cập tài nguyên mạng ở chặng hai.
- SSH **GSSAPI/Kerberos** có thể hỗ trợ delegation nếu phiên có ticket và được cấu hình phù hợp; tùy chính sách.
- SSH bằng **mật khẩu** có cách hành xử khác về credential, nhưng cần cân nhắc rủi ro và quy định của tổ chức.
- Chỉ kết nối qua SSH thành công không có nghĩa đã có quyền đọc SMB share.

Với SSH GSSAPI, Ansible có thể cấu hình ủy quyền Kerberos:

~~~yaml
# Chỉ dùng khi đã có Kerberos/GSSAPI và quyền delegation phù hợp
ansible_ssh_common_args: "-o GSSAPIDelegateCredentials=yes"
~~~

Không bật tùy chọn này mặc định trên mọi SSH connection: phạm vi delegation phải được xem xét. Nếu dùng SSH với Kerberos trên Windows, controller cần có ticket hợp lệ; riêng plugin `ssh` không tự lấy TGT từ `ansible_user`/`ansible_password` giống cách một số plugin WinRM thực hiện.

## 12. Chẩn đoán sâu các lỗi dễ nhầm

### Tình huống A — `win_ping` thất bại với HTTP 401 hoặc auth rejected

**Đây là lỗi chặng một.** Cần kiểm tra loại transport, tên user, password/ticket, KDC, quyền đăng nhập, chính sách tài khoản, WinRM listener và cách xác minh certificate. Không vội chuyển sang CredSSP.

Gợi ý kiểm tra phía Windows nếu có quyền truy cập hợp lệ:

~~~powershell
# Chỉ đọc sự kiện đăng nhập thất bại mới nhất
Get-WinEvent -FilterHashtable @{ LogName='Security'; Id=4625 } -MaxEvents 5 |
  Select-Object TimeCreated, Id, ProviderName
~~~

Dữ liệu event chi tiết có thể chứa danh tính, máy nguồn và thông tin tổ chức. Chỉ xem khi được phép và tránh đẩy nguyên log lên CI.

### Tình huống B — Có thể dùng `win_ping`, nhưng `Test-Path '\\FILE01\packages'` thất bại

Kiểm tra theo thứ tự: DNS `FILE01` → TCP 445 → file/share tồn tại → share ACL → NTFS ACL → danh tính hiện tại → khả năng delegated credentials. Phải xác định lỗi nằm ở **xác thực** hay **phân quyền** trước khi thay cấu hình AD.

### Tình huống C — Có Kerberos nhưng vẫn Access denied ở chặng hai

Hỏi: ticket forwardable chưa? Plugin đã yêu cầu delegation chưa? User có thuộc Protected Users hoặc bị đánh dấu không được delegate? Kerberos có thực sự được dùng thay vì NTLM? SPN và hostname chặng hai có đúng? Tài khoản có quyền tại tài nguyên đích không?

Không bật unconstrained delegation chỉ để thử nhanh; thay vào đó, kiểm tra log và chính sách AD cùng người quản trị có thẩm quyền.

### Tình huống D — Cài đặt chạy qua RDP nhưng lỗi qua WinRM

Có thể không chỉ là double-hop. Một số installer/API yêu cầu phiên đăng nhập tương tác, DPAPI hoặc Windows Update API mà WinRM network logon bị giới hạn. Xem xét `become`/`runas` hoặc scheduled task có kiểm soát và kiểm tra installer có hỗ trợ chạy silent/non-interactive hay không.

### Tình huống E — Thêm CredSSP vẫn không đọc được share

CredSSP đã cấp khả năng sử dụng credential trên host trung gian, nhưng tài khoản có thể chưa được phép truy cập share; cũng có thể DNS, SMB hoặc policy từ chối. Kiểm tra riêng share permission và NTFS permission. Không dùng credential mạnh hơn chỉ để vượt qua ACL sai.

### Tình huống F — TLS certificate thất bại

Tên certificate không khớp hostname hoặc control node không tin CA. Khắc phục bằng DNS/FQDN chính xác và certificate/CA chain hợp lệ, thay vì vô hiệu hóa certificate validation. Lỗi TLS xảy ra **trước khi** Ansible thử SMB ở chặng hai.

## 13. Lập bảng chẩn đoán theo lớp

| Triệu chứng | Lớp ưu tiên kiểm tra | Chứng cứ nên thu thập | Hành động hợp lý |
|---|---|---|---|
| Port 5986 không kết nối được | Network / firewall / listener | DNS, TCP test, WinRM listener | Khôi phục kết nối chặng 1 |
| TLS báo certificate verify failed | Trust / TLS | Hostname, issuer, CA chain | Dùng CA và cert được tin cậy |
| HTTP 401, `win_ping` thất bại | Xác thực chặng 1 | Domain, UPN, KDC, account status | Sửa identity/transport phù hợp |
| `win_ping` tốt, file local không đọc được | Quyền local / logon session | `whoami`, ACL, UAC, policies | Cấp đúng quyền local |
| SMB TCP 445 không thông | Network chặng 2 | DNS, firewall, SMB service | Sửa kết nối tới file server |
| SMB thông nhưng không đọc UNC | Authentication/authorization chặng 2 | Delegation, SPN, share/NTFS ACL | Phân biệt double-hop với ACL |
| Kerberos bị fallback sang NTLM | SPN/DNS/KDC/transport | Ticket/log chẩn đoán | Sửa Kerberos, tránh fallback ngoài ý muốn |
| Chạy từ RDP được, WinRM lỗi installer | Giới hạn remote session/DPAPI | Đặc điểm installer, logon type | Xem xét `runas`/scheduled task |
| Token xuất hiện trong CI log | Secret exposure | Callback, script, artifacts | Thu hồi/rotate và sửa luồng output |

**Lời khuyên khi thu thập log:** Chỉ ghi thông tin cần thiết cho việc phân loại lỗi: host, thời điểm, loại transport, trạng thái thành công/thất bại, mã lỗi được phép lưu. Tránh in nguyên `ansible_password`, ticket, token, HTTP Authorization header, `PSCredential` hoặc dữ liệu nhạy cảm.

## 14. Nguyên tắc thiết kế an toàn cho nhiều máy Windows

1. **Mỗi loại quyền có phạm vi rõ ràng.** Danh tính kết nối Ansible không nhất thiết phải có quyền đọc tất cả share hoặc làm domain administrator.
2. **Tách credential theo môi trường.** Development, staging và production nên có tài khoản, chính sách truy cập và nguồn secret phù hợp, không dùng một mật khẩu quản trị chung cho tất cả.
3. **Cố định transport và chính sách TLS.** Với domain, ưu tiên Kerberos đã cấu hình đúng; với kết nối khác, sử dụng HTTPS có kiểm tra chứng chỉ. Không tự fallback sang giao thức yếu khi gặp lỗi.
4. **Chỉ cấp delegation khi có nhu cầu và phê duyệt.** Kiểm soát host trung gian, dịch vụ đích, chính sách tài khoản và thời gian sử dụng credential.
5. **Ưu tiên loại bỏ chặng hai nếu có thể.** Dùng `win_copy` từ controller hoặc tải qua nguồn HTTPS phù hợp thay vì yêu cầu mọi Windows host tự xác thực vào share.
6. **Bảo vệ credential toàn vòng đời.** Vault chỉ bảo vệ lúc lưu; phần chạy cần kết nối an toàn, runner an toàn, quyền file, `no_log` và kiểm soát logs/artifacts.
7. **Chẩn đoán bằng phép thử tối thiểu, chỉ đọc.** `win_ping`, `whoami`, DNS, TCP, `Test-Path`, ticket/SPN và ACL trước khi thay policy.
8. **Ghi nhận kết quả theo từng host.** Khi vận hành nhiều máy, không suy kết luận từ một host: chúng có thể khác domain membership, SPN, firewall, share ACL hoặc ticket cache.

## 15. Quy trình thực hành trên lab được cấp quyền

### Lab 1 — Tách chặng một và chặng hai

Chuẩn bị một control node, `WINAPP01` và `FILE01` trong domain thử nghiệm. Cấu hình Ansible qua WinRM HTTPS/Kerberos; chỉ sử dụng tài khoản lab với quyền tối thiểu. Không dùng credential production.

Thực hiện:

1. Chạy `ansible.windows.win_ping` để xác nhận chặng một.
2. Trên `WINAPP01`, kiểm tra DNS của `FILE01` và TCP 445.
3. Dùng `Test-Path` với một file vô hại trên UNC share.
4. Nếu thất bại, xác định do port, tài khoản/ACL hay thiếu delegation trước khi thay đổi cấu hình.

### Lab 2 — Giảm nhu cầu double-hop

Sử dụng cùng artifact thử nghiệm. So sánh một workflow đọc `\\FILE01\packages\sample.msi` từ `WINAPP01` với workflow `win_copy` trực tiếp từ control node. Giải thích vì sao phương án thứ hai không cần credential của `WINAPP01` cho SMB chặng hai.

### Lab 3 — Khảo sát Kerberos

Dùng tài khoản lab được quản trị AD cho phép. Chạy `klist` và kiểm tra SPN/ticket ở phạm vi được phép. So sánh khi plugin **không yêu cầu delegation** và khi **được cấu hình theo chính sách lab**; không tự chỉnh delegated trust của domain sản xuất.

### Lab 4 — Đánh giá thiết kế bảo mật

Đội đang cân nhắc bật CredSSP cho tất cả server Windows vì một playbook cần đọc một file MSI ở share. Hãy lập hai phương án: giữ artifact trên controller và dùng `win_copy`; hoặc dùng tài khoản riêng với delegation được phê duyệt. So sánh mức quyền, bề mặt rủi ro và khả năng vận hành.

### Lab 5 — Chẩn đoán lỗi giả định

Một host cho kết quả:

~~~text
win_ping: SUCCESS
whoami: CORP\svc_ansible
Resolve-DnsName FILE01: SUCCESS
TCP 445: SUCCESS
Test-Path \\FILE01\packages\app.msi: FALSE
~~~

Hãy nêu **ít nhất bốn giả thuyết** cần kiểm tra tiếp, rồi sắp xếp theo thứ tự ít gây thay đổi nhất. Gợi ý: file có tồn tại không, share/NTFS ACL, danh tính được dùng chặng hai, Kerberos/SPN, plugin có bật delegation không.

### Câu hỏi tự kiểm tra

1. Vì sao `win_ping` thành công chưa đủ kết luận Windows có thể đọc SMB share trên máy thứ ba?
2. NTLM và Kerberos khác nhau ra sao về khả năng delegation?
3. Vì sao không nên bật CredSSP trên mọi host chỉ để khắc phục một task lỗi?
4. Cấu hình `ansible_winrm_kerberos_delegation: true` có tự động cấp quyền trên share không?
5. `become_method: runas` giúp thay đổi điều gì và có yêu cầu nào đối với user kết nối?
6. Nếu `Test-NetConnection` đến port 445 thành công nhưng `Test-Path` thất bại, còn những nguyên nhân nào?
7. Vì sao không nên lưu `ansible_password` plaintext vào `group_vars`?
8. Có thể dùng cách nào để loại bỏ double-hop trong bước triển khai MSI?
9. Vì sao không nên đặt `ansible_winrm_server_cert_validation: ignore` như cấu hình lâu dài?

**Gợi ý trả lời:** (1) Chặng hai đòi hỏi xác thực/quyền riêng; (2) NTLM không hỗ trợ delegation, Kerberos có thể hỗ trợ khi cấu hình đúng; (3) CredSSP chuyển credential tới máy trung gian, tăng rủi ro; (4) không, còn AD policy và ACL; (5) tạo phiên chạy với danh tính/credential được cấp, user kết nối thường phải có quyền quản trị local để dùng runas; (6) thiếu delegation, ACL/share/file không tồn tại, chính sách SMB hoặc tên dịch vụ; (7) lộ secret trong Git; (8) dùng `win_copy` từ controller hoặc nguồn HTTPS phù hợp; (9) làm mất kiểm tra danh tính máy chủ của TLS.

## 16. Kết luận

Trong quản lý Windows bằng Ansible, **xác thực chặng một và quyền xác thực chặng hai là hai bài toán riêng**. NTLM có thể kết nối WinRM thành công mà không cung cấp khả năng delegation; Kerberos chỉ hoạt động nhiều chặng khi ticket, SPN, cấu hình plugin và chính sách Active Directory cho phép; CredSSP và `runas` có thể giải quyết một số trường hợp nhưng cần đánh giá credential được giao cho máy trung gian.

Quy trình đáng tin cậy là **kiểm tra trước khi thay đổi quyền**: xác nhận kết nối Ansible, phân giải tên và cổng dịch vụ, xác định danh tính thực thi, phân biệt lỗi delegation với ACL, rồi chọn giải pháp nhỏ nhất. Kết hợp Ansible Vault, quản lý secret trong CI, kết nối an toàn, `no_log` và tài khoản ít quyền giúp việc tự động hóa cấu hình nhiều máy Windows nhất quán mà không đánh đổi việc bảo vệ thông tin xác thực.

## Tài liệu chính thức

- [Ansible — Managing Windows hosts](https://docs.ansible.com/projects/ansible/latest/os_guide/intro_windows.html): khác biệt giữa Windows và Linux, xử lý network logon và giới hạn xác thực nhiều chặng.
- [Ansible — Windows Remote Management](https://docs.ansible.com/projects/ansible/latest/os_guide/windows_winrm.html): giao thức Basic/NTLM/Kerberos/CredSSP, TLS, certificate validation, hạn chế WinRM và hướng chẩn đoán.
- [Ansible — Kerberos Authentication](https://docs.ansible.com/projects/ansible/latest/os_guide/windows_winrm_kerberos.html): ticket, SPN, delegation, điều kiện về tài khoản và chính sách AD.
- [Ansible — Windows SSH](https://docs.ansible.com/projects/ansible/latest/os_guide/windows_ssh.html): credential trong phiên SSH, GSSAPI delegation và giới hạn khi dùng SSH key.
- [Ansible — Understanding privilege escalation](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_privilege_escalation.html): Windows `become`/`runas`, quyền của user kết nối và yêu cầu dịch vụ Secondary Logon.
- [Ansible — AD Authentication in Modules](https://docs.ansible.com/projects/ansible/latest/collections/microsoft/ad/docsite/guide_ad_module_authentication.html): xác thực tới domain controller và nhu cầu credential delegation.
- [Ansible — Ansible Vault](https://docs.ansible.com/projects/ansible/latest/vault_guide/index.html): bảo vệ dữ liệu nhạy cảm khi lưu trữ.
