# Phân biệt control node và máy Windows được quản lý

Trong Ansible, **control node** là nơi người vận hành chạy lệnh Ansible, đọc playbook, inventory và điều phối công việc. **Managed node** là máy được Ansible kết nối tới để đọc trạng thái hoặc thay đổi cấu hình. Khi managed node là **Windows**, hai vai trò này khác nhau đặc biệt rõ: control node thường chạy Ansible trong môi trường Linux/macOS, còn Windows thực hiện các tác vụ được gửi đến qua kết nối từ xa, thường là **WinRM** hoặc **PSRP**.

Thuộc chương **Windows** trong lộ trình tự động hóa cấu hình hạ tầng, bài học này giúp bạn tránh nhầm lẫn giữa máy chạy công cụ Ansible và máy chịu tác động của playbook. Phân biệt đúng hai phía sẽ giúp thiết kế inventory, cấu hình kết nối, chọn module, quản lý biến và Vault, thử thay đổi trước khi chạy, cũng như vận hành đồng nhất nhiều máy Linux và Windows.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Nêu được nhiệm vụ của **control node** và của **Windows managed node**.
- Giải thích tại sao Ansible không cần cài đầy đủ trên mỗi máy Windows được quản lý.
- Chỉ ra vai trò của Python trên control node, PowerShell trên Windows và các giao thức WinRM/PSRP.
- Phân biệt module dành cho Windows với module dành cho máy Linux/Unix.
- Đọc một inventory Windows, xác định phần kết nối và phần thông tin xác thực.
- Chạy ví dụ kiểm tra kết nối an toàn bằng `ansible.windows.win_ping`.
- Xử lý các lỗi cơ bản về đường mạng, xác thực, chứng chỉ và module.

## 2. Hai vai trò cốt lõi trong kiến trúc Ansible

Ansible hoạt động chủ yếu theo mô hình **agentless**: control node điều phối, còn máy đích thường không phải chạy một tiến trình Ansible agent thường trú.

```mermaid
flowchart LR
    U["Người vận hành / CI"] --> C["Control node<br/>Ansible + Python<br/>playbook, inventory, Vault"]
    C -->|"WinRM / PSRP<br/>thường HTTPS 5986"| W1["Windows managed node 01<br/>WinRM + PowerShell"]
    C -->|"WinRM / PSRP"| W2["Windows managed node 02<br/>WinRM + PowerShell"]
    C -->|"SSH (ví dụ)"| L["Linux managed node<br/>SSH + Python"]
    W1 --> R1["Dịch vụ, registry,<br/>file và packages"]
    W2 --> R2["Dịch vụ, registry,<br/>file và packages"]
```

Control node và managed node có thể nằm ở hai hệ điều hành khác nhau, hai vùng mạng khác nhau hoặc thuộc các môi trường khác nhau. Ansible dùng **inventory** để biết cần kết nối máy nào và dùng **connection plugin** phù hợp cho từng nhóm máy.

| Tiêu chí | Control node | Windows managed node |
| --- | --- | --- |
| Vai trò | Điều phối tự động hóa | Nhận và thực hiện tác vụ trên Windows |
| Hệ điều hành thường gặp | Linux/macOS hoặc môi trường POSIX được hỗ trợ | Windows Server, Windows client phù hợp với phiên bản Ansible |
| Thành phần chính | `ansible-core`, Python, collections và công cụ kết nối | PowerShell, cơ chế remoting và quyền hệ điều hành |
| Chứa playbook/inventory? | Thường có, hoặc lấy từ Git/CI | Thông thường không cần |
| Phát lệnh kết nối | Có | Nhận kết nối theo chính sách |
| Tác động trực tiếp tới file/dịch vụ nào? | File cục bộ hoặc hành động được ủy quyền cho controller | File, registry, service và cấu hình Windows đích |
| Có cần cài Ansible agent? | Không áp dụng; đây là nơi chạy Ansible | Thông thường **không** |
| Có cần cài Python để chạy Windows modules? | **Có Python** cho Ansible và dependencies | Phần lớn Windows modules chạy qua PowerShell, **không yêu cầu Python trên Windows đích** |

### Control node thực sự làm gì?

Control node thực hiện các việc như:

1. Đọc `ansible.cfg`, inventory, `group_vars`, `host_vars` và các biến được truyền vào.
2. Tải playbook, roles, collections, plugins, templates Jinja2 và dữ liệu Vault.
3. Quyết định task nào áp dụng cho host nào, theo `hosts`, `when`, tags, `serial` và các quy tắc khác.
4. Lựa chọn connection plugin và kết nối tới máy đích.
5. Chuyển dữ liệu và logic cần thiết để Windows thực thi task, thu kết quả, hiển thị `ok`/`changed`/`failed` và tổng hợp báo cáo.

Với tác vụ cần mã hóa/giải mã biến Ansible Vault, **Ansible xử lý dữ liệu Vault từ phía controller**, sau đó cung cấp những giá trị cần thiết cho task. Vì vậy, quyền đọc repository, Vault password client và hệ thống CI trên control node đều là phần quan trọng của mô hình bảo mật.

### Windows managed node thực sự làm gì?

Máy Windows đích cung cấp khả năng kết nối từ xa và thực hiện tác vụ, chẳng hạn:

- Tạo thư mục và chép file bằng `ansible.windows.win_file`, `ansible.windows.win_copy`.
- Render template cấu hình đến Windows bằng `ansible.windows.win_template`.
- Quản lý dịch vụ qua `ansible.windows.win_service`.
- Thay đổi registry bằng `ansible.windows.win_regedit`.
- Cài gói phù hợp qua `ansible.windows.win_package`.
- Chạy lệnh Windows bằng `ansible.windows.win_command`, `ansible.windows.win_shell` hoặc xử lý PowerShell bằng `ansible.windows.win_powershell`.

Quyền hạn mà các task có được phụ thuộc tài khoản kết nối, phương thức xác thực, chính sách remoting và cơ chế nâng quyền phù hợp. **Control node không tự có quyền quản trị Windows** chỉ vì đã cài Ansible.

## 3. Ansible chạy ở đâu khi cần quản lý Windows?

Một nhầm lẫn phổ biến là cho rằng vì mục tiêu là Windows nên phải cài Ansible trên Windows rồi chạy `ansible-playbook` tại đó.

Thực tế:

- **Ansible control node** nên là một môi trường mà phiên bản `ansible-core` của bạn hỗ trợ, thường là Linux hoặc macOS. Ansible không chạy **native** trên Windows theo cách cài và dùng như một ứng dụng Windows thông thường.
- Một máy vật lý chạy Windows có thể cung cấp **môi trường Linux**, ví dụ WSL, để thực hành với Ansible. Khi đó Ansible thực sự chạy **bên trong Linux**, không biến Windows thành một native Ansible control node. Cần xem mức hỗ trợ WSL và giới hạn của phiên bản Ansible đang dùng; với sản xuất nên dùng môi trường controller được tài liệu chính thức hỗ trợ.
- **Windows managed node** là một máy Windows riêng có remoting, PowerShell và quyền phù hợp; không phải máy chủ điều phối Ansible.
- Control node có thể chạy trong VM, container hoặc CI runner, miễn môi trường đó đáp ứng yêu cầu Ansible và có thể kết nối tới các managed nodes.

Ví dụ tình huống thực tế: một nhóm vận hành dùng Linux CI runner để chạy playbook từ Git, quản lý 20 Windows Server qua WinRM và 40 Linux server qua SSH. Có **một nơi điều phối**, nhưng các host sử dụng **connection plugin và module khác nhau**.

## 4. Giao thức: WinRM, PSRP và SSH

Ansible cần một cách giao tiếp với Windows. Hai lựa chọn thường gặp là **WinRM** và **PSRP**:

| Cách kết nối | Vai trò | Dependency thường cần trên control node | Lưu ý |
| --- | --- | --- | --- |
| `ansible.builtin.winrm` | Kết nối WinRM để thực thi Windows modules | Thư viện Python `pywinrm` | Phổ biến, có nhiều lựa chọn authentication |
| `ansible.builtin.psrp` | Kết nối dựa trên PowerShell Remoting Protocol | Thư viện Python `pypsrp` | Cấu hình authentication và options theo plugin PSRP |
| `ansible.builtin.ssh` | SSH tới Windows có OpenSSH Server được cấu hình | SSH client và phiên bản Ansible hỗ trợ đường kết nối này | Khác biệt về shell, cấu hình host, requirements; không tự chuyển một Windows host sang SSH |

Trong bài này, ta dùng **WinRM qua HTTPS** vì dễ làm rõ ranh giới hai phía. Một số thông số thông dụng:

| Thông số | Ý nghĩa |
| --- | --- |
| TCP **5985** | Cổng WinRM HTTP thường dùng, chỉ dùng nếu phương án bảo mật và chính sách tổ chức cho phép |
| TCP **5986** | Cổng WinRM HTTPS thường dùng |
| `ansible_connection` | Chọn connection plugin cho host |
| `ansible_winrm_transport` | Chọn cơ chế xác thực dành cho WinRM, ví dụ `ntlm` hoặc `kerberos` khi được hỗ trợ |
| `ansible_winrm_scheme` | Chọn `http` hoặc `https` |
| `ansible_winrm_server_cert_validation` | Cấu hình kiểm tra chứng chỉ TLS khi dùng HTTPS |

**HTTPS bảo vệ kênh truyền** và cần một chứng chỉ server có thể xác minh; các cơ chế xác thực như NTLM, Kerberos hoặc chứng chỉ client có yêu cầu riêng. Không nên chọn Basic over HTTP hoặc vô hiệu hóa kiểm tra TLS chỉ để làm cho ví dụ chạy được. Khi dùng HTTPS thực tế, cấu hình chứng chỉ đúng tên máy và trust chain phù hợp.

### Phân tách tầng kết nối và tầng thực thi

Một lời gọi như:

```bash
ansible -i inventories/windows/hosts.yml windows -m ansible.windows.win_ping
```

được hiểu theo trình tự:

1. **Controller** đọc inventory và chọn nhóm `windows`.
2. **Controller** dùng connection plugin cấu hình cho nhóm (ví dụ `winrm`) và thông tin xác thực tương ứng.
3. **Máy Windows** nhận tác vụ qua dịch vụ remoting; PowerShell thực hiện module.
4. **Controller** nhận kết quả module và tổng hợp trạng thái.

Lệnh `ansible.windows.win_ping` **không gửi gói ICMP ping** như lệnh `ping` của hệ điều hành. Nó là bài kiểm tra khả năng Ansible kết nối và chạy module trên Windows.

## 5. Yêu cầu tối thiểu ở mỗi phía

### Tại control node

Cần chuẩn bị:

- Python và `ansible-core` hoặc bản phân phối Ansible tương thích.
- Collection `ansible.windows` khi dùng các module `ansible.windows.*`; nếu cài `ansible-core` đơn thuần, collection này thường cần cài riêng.
- Dependency Python của connection plugin: `pywinrm` cho WinRM, `pypsrp` cho PSRP.
- Truy cập mạng tới Windows remoting endpoint và cơ chế xác thực được cho phép.
- Playbook, inventory, credentials có thể truy cập an toàn, cùng version roles/collections thích hợp.

Ví dụ lệnh trên **control node Linux/macOS** (minh họa môi trường học tập):

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install ansible-core pywinrm
ansible-galaxy collection install ansible.windows

ansible --version
ansible-galaxy collection list
```

Trong dự án thực tế, cần khóa phiên bản các dependencies và dùng execution environment phù hợp để CI và máy của người vận hành có kết quả nhất quán. Ví dụ này tập trung vào luồng kiến trúc nên không cố định một version Ansible duy nhất.

### Tại Windows managed node

Máy đích cần:

- Phiên bản Windows và PowerShell nằm trong danh sách được Ansible/collection hỗ trợ.
- WinRM/PowerShell Remoting hoặc Windows OpenSSH được thiết lập đúng theo connection plugin đã chọn.
- Network listener, firewall và định tuyến cho phép controller truy cập.
- Tài khoản có quyền đăng nhập từ xa và quyền thực hiện các thay đổi được yêu cầu.
- Chứng chỉ máy chủ và cấu hình TLS hợp lệ nếu dùng WinRM HTTPS.

**Windows không cần cài `ansible-playbook`, `ansible-galaxy` hoặc một agent Ansible thường trú** để nhận những task Windows thông thường. Không cần cài Python trên Windows chỉ để dùng `win_ping`, `win_service` hay `win_copy`.

Quản trị viên có thể kiểm tra trạng thái sẵn có của Windows Remoting trên chính máy đích bằng PowerShell:

```powershell
Get-Service -Name WinRM
winrm enumerate winrm/config/listener
```

Hai lệnh này **chỉ xem trạng thái**. Chúng không tự tạo listener HTTPS. Nếu không có listener HTTPS, chứng chỉ thích hợp hoặc rule firewall phù hợp, phải cấu hình theo hướng dẫn quản trị Windows của tổ chức trước khi dùng ví dụ cổng 5986. Lệnh `Enable-PSRemoting -Force` thường thiết lập remoting cơ bản, **không đồng nghĩa tự tạo một HTTPS listener chuẩn có chứng chỉ tin cậy**.

## 6. Inventory mẫu: Windows là đích, Linux là controller

Giả sử repository trên control node có:

```text
windows-lab/
├── ansible.cfg
├── inventories/
│   └── windows/
│       ├── hosts.yml
│       └── group_vars/
│           └── windows/
│               └── vault.yml    # được Ansible Vault mã hóa
└── playbooks/
    └── windows-check.yml
```

File `inventories/windows/hosts.yml`:

```yaml
---
all:
  children:
    windows:
      hosts:
        win-lab.example.test:
          ansible_host: win-lab.example.test
      vars:
        ansible_connection: ansible.builtin.winrm
        ansible_port: 5986
        ansible_winrm_scheme: https
        ansible_winrm_transport: ntlm
        ansible_winrm_server_cert_validation: validate
        ansible_user: 'LAB\ansible_runner'
```

**Giải thích các trường:**

- `windows` là **tên nhóm inventory** do ta đặt, không phải cấu hình đặc biệt tự bật chế độ Windows.
- `win-lab.example.test` là tên host **minh họa**; đổi thành DNS name có thể phân giải và phù hợp chứng chỉ HTTPS trong hệ thống thật.
- `ansible_connection: ansible.builtin.winrm` nói với **controller** cách kết nối đến host này.
- `ansible_port: 5986` và `ansible_winrm_scheme: https` chỉ rõ endpoint HTTPS; endpoint phải có sẵn trên Windows và firewall phải cho phép.
- `ansible_winrm_transport: ntlm` minh họa một phương thức authentication; hệ thống dùng domain và Kerberos có thể chọn phương thức khác khi đã chuẩn bị đúng.
- `ansible_winrm_server_cert_validation: validate` yêu cầu kiểm tra chứng chỉ; không nên tắt chỉ để bỏ qua lỗi trust.
- `ansible_user` là tài khoản Windows đích. Ví dụ sử dụng `LAB\ansible_runner` giả định tài khoản trong domain tương ứng.

**Không đặt mật khẩu Windows dưới dạng rõ trong inventory.** Ví dụ tiếp theo dùng Ansible Vault để cung cấp `ansible_password`.

### Tách mật khẩu khỏi file inventory

Trên controller, tạo trước thư mục `inventories/windows/group_vars/windows/`, sau đó tạo file Vault:

```bash
ansible-vault create --vault-id lab@prompt \
  inventories/windows/group_vars/windows/vault.yml
```

Trong trình soạn thảo Vault, nhập nội dung YAML có **mật khẩu Windows thật của môi trường thử nghiệm**, chẳng hạn:

```yaml
---
ansible_password: "MAT_KHAU_WINDOWS_CUA_BAN"
```

Chuỗi trên chỉ là **placeholder**, không phải mật khẩu hợp lệ. Khi lưu và thoát trình soạn thảo, Ansible Vault mã hóa nội dung file; không commit file mật khẩu Vault, không lưu mật khẩu rõ vào playbook, terminal log hoặc CI artifact.

Ở đây có **hai loại mật khẩu**:

1. Mật khẩu **Vault** được nhập tại `lab@prompt` để Ansible đọc file biến mã hóa trên controller.
2. Giá trị **`ansible_password`** bên trong file sau giải mã để đăng nhập Windows qua WinRM.

Hai mật khẩu có vai trò hoàn toàn khác nhau; việc biết mật khẩu Vault không tự tạo được tài khoản Windows.

Nếu không muốn nhập thủ công trong CI, có thể lấy mật khẩu Vault từ password client/secret manager được cấp quyền; đồng thời phải bảo vệ thông tin đăng nhập Windows và giới hạn phạm vi máy mà CI được phép quản lý.

## 7. Playbook kiểm tra Windows: chạy trên controller, tác động tới host Windows

Tạo file `playbooks/windows-check.yml` trên controller:

```yaml
---
- name: Kiểm tra kết nối và thông tin Windows
  hosts: windows
  gather_facts: false

  tasks:
    - name: Kiểm tra module Ansible chạy được trên Windows
      ansible.windows.win_ping:

    - name: Đọc tên máy bằng lệnh Windows
      ansible.windows.win_command: hostname
      register: windows_hostname
      changed_when: false

    - name: Hiển thị tên máy, không in mật khẩu
      ansible.builtin.debug:
        msg: "Máy Windows trả về: {{ windows_hostname.stdout | trim }}"
```

Trên **control node**, tại thư mục gốc repository:

```bash
ansible-inventory -i inventories/windows/hosts.yml --graph
ansible-playbook -i inventories/windows/hosts.yml \
  playbooks/windows-check.yml --syntax-check

ansible-playbook -i inventories/windows/hosts.yml \
  playbooks/windows-check.yml --vault-id lab@prompt
```

Kết quả mong đợi khi mạng, remoting, credential và modules đều phù hợp:

- `win_ping` trả về thông tin thành công (thường có `ping: pong`), chứng minh kết nối và chạy Windows module.
- `win_command: hostname` chạy **trên máy Windows đích**, không chạy trên controller.
- Task `debug` trình bày tên máy cho người vận hành và không in bí mật đăng nhập.

**Ví dụ không thể tự chạy trong một lab trống**: cần có một Windows host hoạt động, listener HTTPS, chứng chỉ tin cậy, đúng tài khoản và quyền kết nối. Đây là ví dụ để đọc và áp dụng trong môi trường đã chuẩn bị, không phải script tự dựng WinRM.

### Lưu ý về vị trí thực thi của các task

Tên `ansible.builtin.debug` có tiền tố `ansible.builtin` nhưng **không** có nghĩa task đó được gửi như module Linux Python sang Windows. Đây là action xử lý thông điệp ở phía Ansible; nó có thể đọc kết quả của task Windows và hiển thị trên controller.

Ngược lại, `ansible.windows.win_command: hostname` thực thi lệnh ở máy Windows. Nếu ghi `ansible.builtin.command: hostname` và mong nó chạy như trên Linux, bạn có thể gặp lỗi vì module đó không phải module thực thi dành cho Windows.

## 8. So sánh module và đường dẫn: Linux khác Windows

| Công việc | Linux/Unix managed node (điển hình) | Windows managed node (điển hình) |
| --- | --- | --- |
| Kiểm tra chạy module | `ansible.builtin.ping` | `ansible.windows.win_ping` |
| Thực thi lệnh | `ansible.builtin.command` | `ansible.windows.win_command` |
| Thực thi shell script | `ansible.builtin.shell` | `ansible.windows.win_shell` hoặc `win_powershell` |
| Tạo thư mục/file | `ansible.builtin.file` | `ansible.windows.win_file` |
| Chép file | `ansible.builtin.copy` | `ansible.windows.win_copy` |
| Dùng template | `ansible.builtin.template` | `ansible.windows.win_template` |
| Quản lý dịch vụ | `ansible.builtin.service` | `ansible.windows.win_service` |
| Quản lý package | `ansible.builtin.package` | `ansible.windows.win_package` hoặc bộ công cụ Windows phù hợp |
| Đường dẫn đích thường gặp | `/etc/example/app.conf` | `C:\ProgramData\ExampleApp\app.ini` |

Ví dụ task tạo thư mục trên Windows:

```yaml
- name: Tạo thư mục dữ liệu trên Windows
  ansible.windows.win_file:
    path: 'C:\ProgramData\ExampleApp'
    state: directory
```

Nội dung sau dấu `path:` là đường dẫn **trên Windows đích**, không phải đường dẫn trên control node.

### Template chạy ở đâu?

Ví dụ dưới đây thường nằm trong một role:

```yaml
- name: Render cấu hình ứng dụng lên Windows
  ansible.windows.win_template:
    src: app.ini.j2
    dest: 'C:\ProgramData\ExampleApp\app.ini'
```

- `src: app.ini.j2` là template được tìm từ **project/role trên controller**.
- Jinja2 và các biến Ansible được xử lý trong luồng điều phối của Ansible.
- `dest: 'C:\ProgramData\ExampleApp\app.ini'` là đường dẫn **file đầu ra trên Windows**.
- Nếu template chứa token, cần thiết kế quyền file đích, `no_log: true`/`diff: false` khi phù hợp để tránh lộ dữ liệu.

Việc phân biệt **nguồn trên controller** và **đích trên managed node** còn áp dụng cho nhiều module khác. Tuy nhiên, một số module có tùy chọn `remote_src` cho phép nguồn nằm trên máy đích; luôn đọc tham số của module cụ thể thay vì mặc định mọi `src` đều ở controller.

## 9. Một control node quản lý đồng thời Linux và Windows

Ansible không yêu cầu tạo một controller riêng cho mỗi hệ điều hành. Có thể phân nhóm inventory và chia play cho các loại host:

```yaml
---
- name: Kiểm tra máy Linux
  hosts: linux
  gather_facts: false
  tasks:
    - name: Kiểm tra SSH và Python trên Linux
      ansible.builtin.ping:

- name: Kiểm tra máy Windows
  hosts: windows
  gather_facts: false
  tasks:
    - name: Kiểm tra WinRM và PowerShell trên Windows
      ansible.windows.win_ping:
```

Điều kiện là inventory đã có nhóm `linux` và `windows`, mỗi nhóm có connection/authentication đúng. Ví dụ máy Linux thường có `ansible_connection: ansible.builtin.ssh` (có thể là mặc định), máy Windows của bài dùng `ansible_connection: ansible.builtin.winrm`.

Khi quản lý nhiều môi trường, nên phân lớp thông số:

- Inventory/`group_vars`: giao thức, host, port, tài khoản và các biến liên quan.
- Roles/collections: nội dung task tương ứng với hệ điều hành.
- Vault/secret manager: mật khẩu WinRM, SSH keys, tokens; không commit mật khẩu rõ.
- Playbook: lựa chọn nhóm host và tác vụ cần áp dụng.
- Pipeline: công cụ thực thi trên controller, quyền triển khai, log và quy trình phê duyệt.

Một playbook có thể tái sử dụng logic nghiệp vụ ở mức cao, nhưng không nên ép dùng cùng module quản lý service hoặc file cho hai hệ điều hành nếu hành vi không tương thích.

## 10. Phần bảo mật nằm ở cả hai phía

### Bảo mật phía controller

- Giới hạn quyền đọc inventory, Vault files và secret backend; ưu tiên tài khoản CI chuyên dụng.
- Khóa phiên bản `ansible-core`, collections và các Python dependencies của connection plugin.
- Dùng Git/PR để kiểm tra logic thay đổi; rà soát các task có `delegate_to: localhost` hoặc `connection: local` vì chúng có thể tác động trực tiếp trên controller.
- Tránh xuất `ansible_password`, kết quả giải mã Vault và diff có secret ra logs, ticket hoặc artifact.

### Bảo mật phía Windows

- Dùng HTTPS đúng cách hoặc phương thức remoting được bảo mật theo chính sách; quản lý chứng chỉ, firewall và danh tính xác thực.
- Chỉ cấp quyền Windows đủ để hoàn thành công việc, tách quyền lab, staging và production.
- Giới hạn máy nào được phép kết nối vào listener WinRM, kiểm tra audit log và sự kiện remoting.
- Hiểu rằng `become: true` trên Windows có hành vi và yêu cầu khác Unix; không mặc định mọi tài khoản Windows đều có đặc quyền như `sudo` trên Linux.
- Với thay đổi registry, service hay package, chạy thử và đánh giá khả năng phục hồi trước rollout diện rộng.

Vì đây là mô hình agentless, **không cài agent** không có nghĩa là **không có bề mặt tấn công**. WinRM/PSRP, tài khoản kết nối và quyền trên controller vẫn phải được quản trị.

## 11. Kiểm tra trước khi thay đổi cấu hình Windows

Trước khi chạy các task có thể làm thay đổi máy, nên kiểm tra theo tầng:

1. **Kiểm tra inventory:** dùng `ansible-inventory --graph` và `--list-hosts` để biết sẽ chọn những host nào.
2. **Kiểm tra cấu trúc:** dùng `--syntax-check` với playbook và collection đúng phiên bản; kiểm tra riêng các yêu cầu của Windows modules.
3. **Kiểm tra kết nối:** chạy `ansible.windows.win_ping` trên một host thử nghiệm với đúng credential.
4. **Chạy thử:** áp dụng `--check --diff` cho những module hỗ trợ, trên staging hoặc phạm vi nhỏ; đọc tài liệu về check mode của từng module.
5. **Giới hạn rollout:** dùng `--limit` và cân nhắc `serial` khi cập nhật nhiều Windows servers.
6. **Xác nhận sau chạy:** kiểm tra trạng thái dịch vụ, registry, file cấu hình và ứng dụng trên máy đích; ghi nhận phiên bản playbook đã triển khai.

Ví dụ:

```bash
ansible-playbook -i inventories/windows/hosts.yml \
  playbooks/windows-check.yml --list-hosts

ansible-playbook -i inventories/windows/hosts.yml \
  playbooks/windows-check.yml --check --diff --limit win-lab.example.test \
  --vault-id lab@prompt
```

**Lưu ý:** `--check` không phải mô phỏng hoàn hảo tất cả Windows modules; module không hỗ trợ có thể bị bỏ qua hoặc không cho đủ dữ liệu dự đoán. Task được đặt `check_mode: false` có thể thực thi thật ngay cả khi gọi `--check`. `--diff` cũng có thể chứa bí mật nếu playbook render dữ liệu nhạy cảm. Đọc logic playbook trước khi dùng các tùy chọn này trên máy quan trọng.

## 12. Các lỗi thường gặp và cách xác định lỗi ở phía nào

| Triệu chứng | Phía cần kiểm tra trước | Nguyên nhân phổ biến |
| --- | --- | --- |
| `ansible-playbook` không tồn tại | **Control node** | Chưa cài Ansible, chưa kích hoạt virtualenv, sai PATH |
| `No module named winrm` hoặc lỗi Python dependency | **Control node** | Chưa cài `pywinrm` vào đúng Python environment |
| `couldn't resolve module/action 'ansible.windows.win_ping'` | **Control node** | Chưa cài collection `ansible.windows` hoặc sai FQCN/collection path |
| Không phân giải tên Windows host | Controller / DNS / inventory | `ansible_host` sai hoặc DNS không truy cập được |
| `Connection timeout` tới 5986 | Mạng và **Windows managed node** | WinRM listener chưa hoạt động, firewall chặn, sai port hoặc không có route |
| TLS certificate verify failed | Windows TLS và trust store phía controller | Chứng chỉ tự ký chưa được tin cậy, sai hostname hoặc CA |
| HTTP 401 / authentication failed | Windows identity và WinRM | Sai tài khoản/mật khẩu, thiếu quyền hoặc transport không phù hợp |
| `win_ping` thành công nhưng `win_service` thất bại | **Windows managed node** | Không đủ quyền, service không tồn tại, policy hoặc tham số không hợp lệ |
| Module `ansible.builtin.command` không chạy trên Windows | Playbook/module selection | Dùng nhầm module Unix thay cho `ansible.windows.win_command` |
| `--syntax-check` qua nhưng chạy thật lỗi | Runtime Windows hoặc dữ liệu lúc chạy | Cú pháp hợp lệ không bảo đảm listener, quyền, đường dẫn và service |

Một cách tìm nguyên nhân hiệu quả là xác định **bước lỗi xảy ra**:

1. Không khởi động được Ansible → xem controller và môi trường Python.
2. Không tìm được module → xem collection và cách gọi FQCN.
3. Không kết nối được máy → xem inventory, tên host, cổng, firewall và listener.
4. Kết nối được nhưng không xác thực → xem credential, transport, TLS và policy.
5. Chạy được `win_ping` nhưng task cấu hình lỗi → xem module, quyền, giá trị biến và trạng thái Windows.

Trong quá trình chẩn đoán, có thể tăng mức thông tin bằng `-v`/`-vv` khi cần, nhưng tránh ghi hoặc chia sẻ output chứa thông tin nhạy cảm. Không đăng mật khẩu, secret Vault hay log authentication đầy đủ lên issue công khai.

## 13. Bài thực hành: đọc một mô hình và dự đoán nơi thực thi

Giả sử người vận hành đang ở máy Linux tên `automation-runner`, có Ansible và inventory cấu hình Windows host `win-lab.example.test`. Với mỗi bước, xác định **controller** hay **Windows managed node** chịu trách nhiệm.

| Bước | Thực hiện ở đâu? | Giải thích |
| --- | --- | --- |
| Chạy `ansible-playbook -i ...` | Controller | Người vận hành/CI khởi động Ansible |
| Đọc `inventories/windows/hosts.yml` | Controller | Ansible xác định máy đích và transport |
| Đọc/mở khóa file biến Vault | Controller | Cung cấp dữ liệu cần thiết cho task |
| Dùng `pywinrm` để tạo kết nối | Controller | Python library cung cấp giao tiếp WinRM |
| Nhận yêu cầu WinRM | Windows đích | Dịch vụ remoting xử lý yêu cầu |
| Chạy `win_command: hostname` | Windows đích | Module chạy lệnh Windows |
| Tạo `C:\ProgramData\ExampleApp` | Windows đích | Là thay đổi file system của host đích |
| Tổng hợp kết quả `ok`/`changed`/`failed` | Controller | Ansible hiển thị kết quả toàn play |

### Bài tập mở rộng

1. Dùng lệnh nào kiểm tra Ansible và Python environment ở controller?
2. Khi `ansible.windows.win_ping` thất bại vì TLS certificate, có nên chuyển sang `ansible.builtin.ping` không? Vì sao?
3. Vì sao có thể dùng cùng một control node để quản lý cả Windows và Linux?
4. Trong playbook dùng `ansible.windows.win_template`, `src` và `dest` thường nằm trên hai phía nào?
5. Khi `win_ping` đã thành công nhưng task quản lý Windows Service trả lỗi Access Denied, nên kiểm tra ở đâu?
6. Một Windows laptop cài WSL và chạy Ansible trong Ubuntu. Hệ điều hành nào đang thực thi `ansible-playbook`?

**Đáp án gợi ý:**

1. Trên controller, chạy `ansible --version` và kiểm tra môi trường Python/collection cần dùng.
2. Không. `ansible.builtin.ping` là module kiểm tra phù hợp kiểu managed node Unix; lỗi TLS là vấn đề kênh kết nối/CA/hostname, không phải lỗi lựa chọn module ping.
3. Controller quyết định connection plugin và module theo từng host/play; Windows có thể dùng WinRM/PSRP và Linux dùng SSH.
4. Thông thường `src` là file template trên controller; `dest` là đường dẫn Windows đích.
5. Kiểm tra quyền và policy của tài khoản Windows, quyền cần cho dịch vụ, cùng hành vi module `win_service` trên máy đích.
6. **Linux trong WSL** chạy Ansible. Máy chủ vật lý dùng Windows không có nghĩa tiến trình Ansible chạy như native Windows control node.

## 14. Ghi nhớ

- **Control node** chạy Ansible, nắm playbook/inventory, xử lý biến và điều phối kết nối; thông thường sử dụng môi trường Linux/macOS được hỗ trợ.
- **Windows managed node** nhận task qua WinRM/PSRP hoặc kết nối phù hợp, thực thi PowerShell và thay đổi cấu hình Windows; thường **không cần Ansible agent hoặc Python**.
- **WinRM/PSRP là tầng kết nối**, **`ansible.windows.*` là tầng module/tác vụ**. Module `win_ping` kiểm tra chạy module, không phải ICMP ping.
- **Đường dẫn và bí mật có vị trí rõ ràng:** template thường nằm trên controller, đường dẫn `C:\...` của `dest` nằm trên Windows, mật khẩu xác thực phải được bảo vệ.
- **Một controller có thể quản lý nhiều loại host** nếu inventory, collection, connection plugin và quyền được cấu hình đúng.
- **Kiểm tra theo tầng:** Ansible/Python → collections → mạng/remoting → xác thực → quyền/task Windows, sau đó kiểm tra thay đổi trên phạm vi nhỏ trước khi rollout.

### Tài liệu tham khảo

- [Ansible Documentation — Using Ansible and Windows](https://docs.ansible.com/ansible/latest/os_guide/intro_windows.html): tổng quan khả năng quản lý Windows và yêu cầu kiến trúc.
- [Ansible Documentation — Setting up a Windows host](https://docs.ansible.com/ansible/latest/os_guide/windows_setup.html): điều kiện Windows, PowerShell và remoting.
- [Ansible Documentation — Windows Remote Management](https://docs.ansible.com/ansible/latest/os_guide/windows_winrm.html): WinRM, authentication, HTTPS và options kết nối.
- [Ansible Documentation — Windows SSH](https://docs.ansible.com/ansible/latest/os_guide/windows_ssh.html): lựa chọn kết nối SSH với Windows.
- [Ansible Documentation — ansible.windows collection](https://docs.ansible.com/ansible/latest/collections/ansible/windows/index.html): các module chuyên dụng cho Windows.
- [Ansible Documentation — Control node and managed nodes](https://docs.ansible.com/ansible/latest/getting_started/basic_concepts.html): kiến thức nền về control node, managed node và inventory.
