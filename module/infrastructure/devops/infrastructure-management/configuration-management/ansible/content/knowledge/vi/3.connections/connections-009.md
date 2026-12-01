# Phân biệt SSH, local connection và plugin kết nối theo nền tảng

## Mục tiêu bài học

Ansible điều phối cấu hình hạ tầng từ **máy điều khiển** (control node), nhưng không phải mọi máy đích đều được quản lý theo cùng một cách. Máy Linux thường nhận lệnh qua SSH; một tác vụ gọi API cloud có thể chạy ngay trên control node; Windows hay thiết bị mạng lại cần giao thức và **connection plugin** thích hợp. Chọn nhầm kết nối có thể khiến playbook không chạy được, hoặc nguy hiểm hơn là thay đổi nhầm máy.

Sau bài học, bạn có thể:

- Phân biệt **connection plugin**, **module/action**, **become** và **nơi thực thi** tác vụ.
- Giải thích trường hợp dùng `ansible.builtin.ssh`, `ansible.builtin.local` và các plugin dành cho Windows, thiết bị mạng.
- Khai báo `ansible_connection` trong inventory hoặc `connection:` trong playbook và xác minh lựa chọn đó.
- Nhận diện lỗi thường gặp khi dùng `local` cho host ở xa, khi chọn sai plugin, sai interpreter hoặc thiếu collection.

## 1. Connection plugin giải quyết việc gì?

Luồng xử lý cơ bản của một tác vụ Ansible:

```text
Control node (ansible-playbook)
   │
   ├─ Đọc inventory và chọn host
   │
   ├─ Đọc connection plugin cần dùng cho host/tác vụ
   │
   └─ Thực hiện tác vụ
        ├─ SSH ──────────────> Linux/Unix managed node
        ├─ local ────────────> Ngay trên control node
        ├─ WinRM / PSRP ────> Windows managed node
        └─ network_cli / NETCONF / httpapi
                              > Thiết bị mạng hoặc API quản trị
```

**Connection plugin** xác định *cách Ansible giao tiếp và chạy công việc đối với một host*. **Module** xác định *công việc thực hiện* (quản lý gói, thay đổi file, gọi API, chạy lệnh...). **Privilege escalation** như `become: true` quyết định có cần nâng quyền trong quá trình thực hiện hay không; nó không tự thay đổi loại kết nối.

Ví dụ, trong cùng một playbook, `ansible.builtin.command` có thể gửi lệnh tới máy Linux qua SSH, hoặc thực thi trên control node khi dùng `local`. Module `ansible.windows.win_ping` yêu cầu ngữ cảnh Windows thích hợp; `ansible.builtin.ping` thông thường dùng để kiểm tra khả năng thực thi module Python trên host Linux/Unix, không phải gói ICMP.

Các tên plugin dưới đây là **FQCN** (Fully Qualified Collection Name). Cách viết này giúp người đọc nhận ra plugin nằm trong `ansible.builtin` hay collection bên ngoài.

## 2. So sánh các loại kết nối phổ biến

| Connection plugin | Đích và cơ chế thường gặp | Nơi công việc chạy | Khi nên dùng |
| --- | --- | --- | --- |
| `ansible.builtin.ssh` | OpenSSH client tới Linux/Unix; có thể dùng SSH config, ProxyJump, SSH key | Trên managed node | Quản lý máy Linux/Unix qua SSH |
| `ansible.builtin.local` | Không mở kết nối mạng tới host trong inventory | Trên control node | Thao tác cục bộ, kiểm thử localhost, module làm việc với API từ controller |
| `ansible.builtin.paramiko_ssh` | Thư viện SSH Paramiko phía Python | Trên managed node | Trường hợp cần SSH qua Paramiko thay cho OpenSSH |
| `ansible.builtin.winrm` | Windows Remote Management (WinRM/WS-Man) | Trên Windows managed node | Quản lý Windows qua WinRM với thư viện controller tương thích |
| `ansible.builtin.psrp` | PowerShell Remoting Protocol (PSRP), thường qua WinRM | Trên Windows managed node | Quản lý Windows qua PowerShell Remoting |
| `ansible.netcommon.network_cli` | Phiên CLI bền vững qua SSH tới thiết bị mạng | Trên thiết bị mạng, qua câu lệnh CLI | Router/switch không chạy module Python thông thường |
| `ansible.netcommon.netconf` | NETCONF, thường chạy trên SSH | Trên thiết bị mạng qua giao thức NETCONF | Thiết bị có NETCONF server |
| `ansible.netcommon.httpapi` | HTTP(S) API của nền tảng quản trị | Trên hệ thống/API đích theo lệnh gọi từ controller | Thiết bị/hệ thống được quản lý qua HTTP API |

Lưu ý: `ansible-core` cung cấp các plugin lõi; những plugin thuộc `ansible.netcommon` phải có **collection `ansible.netcommon`** phù hợp. Mỗi nền tảng có thể cần thêm collection, module và thư viện Python phía controller. Phiên bản Ansible/collection quyết định danh sách plugin và tùy chọn khả dụng thực tế.

Để tra cứu trên máy đang dùng:

```bash
ansible-doc -t connection -l
ansible-doc -t connection ansible.builtin.ssh
ansible-doc -t connection ansible.builtin.local
ansible --version
```

Danh sách từ `ansible-doc` phản ánh các plugin thực sự có trong môi trường. Đừng suy từ tên hệ điều hành rằng Ansible tự chọn đúng plugin cho mọi trường hợp: phải xem inventory và cấu hình kết nối.

## 3. SSH: lựa chọn thường gặp cho máy Linux

`ansible.builtin.ssh` sử dụng OpenSSH từ control node. Đây là kết nối phổ biến cho Linux và Unix; tùy cấu hình, Ansible chuyển module hoặc dữ liệu cần thiết đến máy đích rồi thực thi từ xa. Những module Python thông thường cần Python tương thích trên managed node; mô-đun `ansible.builtin.raw` có thể dùng để thực thi lệnh thô khi chưa có Python trên máy đích.

Ví dụ, tệp `inventory-linux.yml`:

```yaml
---
all:
  children:
    linux:
      hosts:
        app01:
          ansible_host: 192.0.2.10
          ansible_user: deploy
          ansible_connection: ansible.builtin.ssh
          ansible_ssh_private_key_file: ~/.ssh/id_ed25519_ansible
```

Địa chỉ `192.0.2.10` thuộc dải IP dành cho tài liệu minh họa. Hãy thay bằng địa chỉ máy mà bạn được phép quản lý.

Kiểm tra:

```bash
ansible-inventory -i inventory-linux.yml --host app01
ansible -i inventory-linux.yml linux -m ansible.builtin.ping
```

Nếu thành công, module trả về giá trị `pong`. Kết quả này xác nhận cơ chế kết nối và Python dùng cho module hoạt động, **không** kiểm tra ICMP ping.

Các điểm cần nhớ với SSH:

- OpenSSH dùng cấu hình ở `~/.ssh/config`, bao gồm alias, `IdentityFile`, `ProxyJump` hoặc bastion; đây vẫn là **plugin SSH**, chỉ có đường đi mạng khác.
- Cần cấu hình đúng người dùng, khóa và kiểm tra host key bằng nguồn tin cậy. Đừng vô hiệu hóa `StrictHostKeyChecking` để xử lý lỗi kết nối.
- Khi cần quyền quản trị, thêm `become: true` theo yêu cầu tác vụ. `become` không thay thế SSH, cũng không mặc nhiên cấp quyền root nếu tài khoản không được phép nâng quyền.
- Khi máy đích không có Python phù hợp, xem thông báo về interpreter và cấu hình `ansible_python_interpreter` nếu cần; tránh đặt đường dẫn Python của control node làm interpreter trên máy ở xa.

### Ví dụ playbook SSH

```yaml
---
- name: Xác minh máy Linux qua SSH
  hosts: linux
  gather_facts: false

  tasks:
    - name: Kiểm tra module Python có thực thi được
      ansible.builtin.ping:

    - name: Lấy tên máy đích
      ansible.builtin.command: hostname
      register: remote_hostname
      changed_when: false

    - name: In tên máy
      ansible.builtin.debug:
        var: remote_hostname.stdout
```

Lưu tệp thành `verify-linux.yml` và chạy với inventory đã thay địa chỉ, user và khóa đúng quyền:

```bash
ansible-playbook -i inventory-linux.yml verify-linux.yml --syntax-check
ansible-playbook -i inventory-linux.yml verify-linux.yml
```

Lệnh `hostname` trong tác vụ `command` được thực thi trên **app01**, trong khi `debug` là action hiển thị thông tin trong đầu ra điều khiển của Ansible. Đây là lý do phải phân biệt *tác vụ sử dụng kết nối nào* với *nơi Ansible in kết quả*.

## 4. Local connection: chạy trên chính control node

`ansible.builtin.local` không thiết lập một phiên SSH tới host. Khi một tác vụ sử dụng connection plugin này, phần thực thi của module diễn ra trên **máy điều khiển Ansible**.

Trường hợp phù hợp gồm:

- Kiểm thử playbook hoặc thao tác file/thư mục trên localhost.
- Chạy lệnh chuẩn bị dữ liệu ở controller trước khi triển khai.
- Một số module dùng thư viện Python và thông tin xác thực tại controller để gọi API cloud hoặc hệ thống quản trị.

**Cạm bẫy quan trọng:** `ansible_connection: local` không biến máy ở xa thành localhost. Nó giữ tên host trong inventory để Ansible lựa chọn tác vụ nhưng chạy phần thực thi cục bộ. Ví dụ nếu gán `ansible_connection: local` cho `app01` rồi dùng module `file` với `path: /etc/example.conf`, thao tác sẽ nhắm đến **filesystem của control node** (phụ thuộc quyền), không phải `app01`. Vì vậy, phải tránh đặt kết nối local cho nhóm máy từ xa chỉ để giải quyết vấn đề SSH.

### Bài thử local tự chứa

Tạo `smoke-local.yml`:

```yaml
---
- name: Chạy thử connection local
  hosts: localhost
  connection: ansible.builtin.local
  gather_facts: false

  vars:
    # Đảm bảo các module Python local dùng đúng Python chạy Ansible
    ansible_python_interpreter: "{{ ansible_playbook_python }}"

  tasks:
    - name: In đường dẫn Python của controller
      ansible.builtin.debug:
        var: ansible_playbook_python

    - name: Lấy hostname cục bộ
      ansible.builtin.command: hostname
      register: local_hostname
      changed_when: false

    - name: In hostname cục bộ
      ansible.builtin.debug:
        var: local_hostname.stdout
```

Chạy:

```bash
ansible-playbook smoke-local.yml --syntax-check
ansible-playbook smoke-local.yml
```

Không cần inventory từ xa hoặc khóa SSH cho bài thử này. `localhost` ngầm định của Ansible có các quy tắc riêng; khi khai báo localhost tường minh trong inventory, hãy chú ý đường dẫn Python do interpreter discovery chọn. Dùng `ansible_python_interpreter: "{{ ansible_playbook_python }}"` trong ví dụ để module Python chạy cục bộ sử dụng đúng Python đang chạy `ansible-playbook`, đặc biệt khi bộ điều khiển cài trong môi trường ảo.

### Phân biệt `connection: local` và `delegate_to: localhost`

Hai cách này có phạm vi khác nhau:

```yaml
---
- name: So sánh SSH và ủy quyền một tác vụ cho controller
  hosts: linux
  gather_facts: false

  tasks:
    - name: Đọc hostname trên máy Linux đích
      ansible.builtin.command: hostname
      register: remote_result
      changed_when: false

    - name: Đọc hostname trên máy điều khiển
      ansible.builtin.command: hostname
      delegate_to: localhost
      register: local_result
      changed_when: false

    - name: In cả hai kết quả
      ansible.builtin.debug:
        msg:
          - "Remote: {{ remote_result.stdout }}"
          - "Controller: {{ local_result.stdout }}"
```

Trong ví dụ, kết nối SSH vẫn áp dụng cho host nhóm `linux`; chỉ tác vụ có `delegate_to: localhost` được thực thi trên controller. Nếu play có nhiều host, tác vụ được delegate có thể được thực thi **mỗi lần cho từng host**, trừ khi bạn chủ động thiết kế cơ chế chạy một lần. Kết quả đăng ký (`register`) vẫn liên hệ với host gốc của tác vụ.

Với nhu cầu cục bộ cho toàn bộ play, `hosts: localhost` và `connection: local` là biểu đạt dễ hiểu hơn. Với nhu cầu làm một việc trên controller giữa các thao tác từ xa, `delegate_to: localhost` thường phù hợp hơn.

## 5. Windows: WinRM hoặc PSRP

Máy Windows thường được Ansible quản lý từ controller qua **WinRM** (Windows Remote Management) hoặc **PSRP** (PowerShell Remoting Protocol) thay cho kết nối SSH dành cho Linux. Hai connection plugin thường dùng là:

- `ansible.builtin.winrm`: giao tiếp qua WinRM, cần thư viện `pywinrm` tương thích trên controller.
- `ansible.builtin.psrp`: giao tiếp PowerShell Remoting, cần thư viện `pypsrp` tương thích trên controller.

Ví dụ inventory cho WinRM qua HTTPS:

```yaml
---
all:
  children:
    windows:
      hosts:
        win01:
          ansible_host: 192.0.2.20
          ansible_user: automation_user
          ansible_connection: ansible.builtin.winrm
          ansible_port: 5986
          ansible_winrm_scheme: https
          ansible_winrm_transport: ntlm
```

Thông tin trên giả định máy chủ đã bật WinRM HTTPS và tài khoản được cấp quyền. Cấu hình xác thực (NTLM, Kerberos, certificate, CredSSP...) phụ thuộc chính sách và khả năng tương thích của hệ thống. Đừng ghi mật khẩu thật trong inventory; dùng Ansible Vault hoặc hệ thống quản lý bí mật phù hợp.

Trên controller, để dùng WinRM, có thể cần:

```bash
python -m pip install pywinrm
ansible-galaxy collection install ansible.windows
```

Khi đã cấu hình và cấp quyền, kiểm tra kết nối:

```bash
ansible -i inventory-windows.yml windows -m ansible.windows.win_ping
```

`ansible.windows.win_ping` thuộc collection `ansible.windows` và là phép thử phù hợp với Windows. Không sử dụng `ansible.builtin.ping` để đánh giá Windows vì module này hướng tới Python trên managed node Unix/Linux. Nếu chọn PSRP, cấu hình `ansible_connection: ansible.builtin.psrp` cùng các tùy chọn PSRP phù hợp, cài `pypsrp` và kiểm tra yêu cầu xác thực/kênh truyền theo tài liệu của plugin.

Trong các triển khai đặc thù, Windows cũng có thể hỗ trợ OpenSSH và Ansible qua SSH nếu được cấu hình tương ứng; điều đó cần thêm cấu hình shell/interpreter theo nền tảng. Hãy xác định **giao thức được máy đích hỗ trợ và plugin khớp với giao thức đó**, thay vì mặc định mọi Windows luôn chỉ có một phương thức.

**Bảo mật:** ưu tiên kết nối WinRM qua HTTPS với chứng chỉ hợp lệ và xác minh chứng chỉ. Không dùng tùy chọn bỏ kiểm tra TLS để chữa lỗi kết nối lâu dài; sửa chứng chỉ, CA, tên máy hoặc cấu hình xác thực.

## 6. Thiết bị mạng: network_cli, NETCONF và httpapi

Router, switch, firewall thường không chạy được module Python giống Linux server. Ansible có nhóm plugin kết nối mạng, được đóng gói trong collection như `ansible.netcommon`:

| Plugin | Cách trao đổi | Ví dụ tác vụ phù hợp |
| --- | --- | --- |
| `ansible.netcommon.network_cli` | Gửi lệnh CLI qua phiên SSH liên tục | Chạy `show version` hoặc cấu hình CLI trên switch |
| `ansible.netcommon.netconf` | Giao tiếp bằng RPC theo giao thức NETCONF | Đọc/chỉnh cấu hình có cấu trúc trên thiết bị hỗ trợ NETCONF |
| `ansible.netcommon.httpapi` | Gọi HTTP(S) API theo cơ chế do plugin nền tảng quy định | Cấu hình thiết bị cung cấp REST/HTTP API |

Cần có thêm các collection dành cho hãng/nền tảng, cùng giá trị `ansible_network_os` và module phù hợp. Ví dụ khi quản lý thiết bị Cisco IOS bằng CLI:

```bash
ansible-galaxy collection install ansible.netcommon cisco.ios
```

Ví dụ inventory `inventory-network.yml`:

```yaml
---
all:
  children:
    switches:
      hosts:
        sw01:
          ansible_host: 192.0.2.30
      vars:
        ansible_connection: ansible.netcommon.network_cli
        ansible_network_os: cisco.ios.ios
        ansible_user: netops
```

Ví dụ playbook `verify-network.yml`:

```yaml
---
- name: Đọc trạng thái thiết bị mạng qua CLI
  hosts: switches
  gather_facts: false

  tasks:
    - name: Đọc thông tin phiên bản
      cisco.ios.ios_command:
        commands:
          - show version
      register: device_version

    - name: Hiển thị kết quả
      ansible.builtin.debug:
        var: device_version.stdout_lines
```

Sau khi cấu hình quyền truy cập và xác thực theo môi trường thực tế:

```bash
ansible-inventory -i inventory-network.yml --host sw01
ansible-playbook -i inventory-network.yml verify-network.yml
```

Ở ví dụ này, lệnh `show version` được thiết bị xử lý qua CLI. Không yêu cầu cài Python lên switch như đối với nhiều module Ansible của Linux. `ansible_connection: ansible.builtin.ssh` thông thường **không đủ** để thay thế `network_cli` trong playbook dùng module đặc thù của thiết bị; hai plugin có cơ chế thực thi và cách tương tác khác nhau dù cùng dựa trên SSH.

Không phải thiết bị Cisco nào cũng hỗ trợ giống nhau, và mỗi dòng thiết bị có thể cần collection, `ansible_network_os`, phương thức xác thực hay module riêng. Hãy xác minh đặc tả plugin/collection của nền tảng trước khi áp dụng.

## 7. Chọn kết nối ở đâu: inventory, playbook hay lệnh chạy?

Ansible cho phép chỉ định connection plugin theo nhiều cách, tùy phạm vi:

| Phạm vi | Ví dụ | Ứng dụng |
| --- | --- | --- |
| Host/group vars trong inventory | `ansible_connection: ansible.builtin.ssh` | Nêu rõ phương thức theo nhóm máy; thuận tiện cho quản trị nhiều host |
| Trong playbook | `connection: ansible.builtin.local` | Chọn phương thức cho play cụ thể |
| Dòng lệnh | `ansible -c local ...` | Thử nhanh trong trường hợp kiểm soát được mục tiêu |
| Từng task | `delegate_to: localhost` | Đổi nơi thực thi một tác vụ, không đổi toàn bộ play |

Đặc biệt, **biến kết nối** như `ansible_connection` trong inventory có mức ưu tiên của biến Ansible, có thể ghi đè keyword `connection:` trong playbook và tùy chọn dòng lệnh. Vì thế khi chẩn đoán hành vi không mong đợi, hãy xem *giá trị đã giải quyết thực tế* của host, chứ không chỉ xem một dòng trong playbook.

Ví dụ phần group vars trong inventory:

```yaml
all:
  children:
    linux:
      vars:
        ansible_connection: ansible.builtin.ssh
      hosts:
        web01:
          ansible_host: 192.0.2.11
        web02:
          ansible_host: 192.0.2.12
```

Trong dự án lớn, bạn có thể đặt các giá trị theo nền tảng trong `group_vars/linux.yml`, `group_vars/windows.yml`, `group_vars/switches.yml` và chỉ đặt ngoại lệ ở host vars. Một host ở nhiều nhóm có thể nhận các biến mâu thuẫn; luôn kiểm tra kết quả hợp nhất trước khi chạy.

Hai lệnh giúp kiểm tra cấu hình:

```bash
ansible-inventory -i inventory.yml --graph
ansible-inventory -i inventory.yml --host web01
```

Khi cần xem Ansible thực sự gọi lệnh kết nối nào:

```bash
ansible -i inventory.yml web01 -m ansible.builtin.ping -vvv
```

Với SSH, log `-vvv` thường cho biết lệnh OpenSSH và các tham số được sử dụng. Với WinRM/PSRP hoặc network CLI, thông tin chẩn đoán khác nhau theo plugin. **Log chi tiết có thể chứa tên host, tài khoản hoặc thông tin môi trường nhạy cảm**, nên không đăng nguyên log lên kênh công khai.

### Nên chọn plugin theo tiêu chí nào?

Quy trình lựa chọn:

1. **Máy/đích là gì?** Linux, localhost, Windows, router/switch hay dịch vụ API.
2. **Giao thức quản trị nào được bật và cho phép?** SSH, WinRM/PSRP, NETCONF, HTTP API, hoặc không cần kết nối từ xa.
3. **Module dự định chạy cần môi trường nào?** Python trên Linux đích, PowerShell trên Windows, CLI trên switch hay SDK/API trên controller.
4. **Plugin và collection đã được cài đúng phiên bản chưa?** Kiểm tra `ansible-doc -t connection -l` và tài liệu của collection.
5. **Đường kết nối và quyền truy cập đã được kiểm thử chưa?** Kiểm tra mạng, khóa/chứng chỉ và quyền trước khi vận hành hàng loạt.

## 8. Xử lý lỗi thường gặp

| Triệu chứng | Nguyên nhân có khả năng | Kiểm tra và cách xử lý |
| --- | --- | --- |
| Playbook với `connection: local` thay đổi file của controller thay vì server | Đã chỉ định local cho host ở xa | Xem `ansible_connection` đã giải quyết, đổi về plugin dành cho đích và chạy thử trong môi trường an toàn |
| Linux SSH thành công nhưng `ansible.builtin.ping` lỗi interpreter | Python trên host Linux thiếu/không tương thích hoặc interpreter sai | Kiểm tra Python trên managed node, dùng `raw` để quan sát khi cần, cấu hình `ansible_python_interpreter` đúng máy |
| `UNREACHABLE` hoặc SSH `Permission denied` | Sai user/key, mạng, firewall, host key hay bastion | Thử SSH thủ công, kiểm tra inventory và cấu hình SSH, dùng `-vvv` |
| Chạy module `win_ping` báo không tìm thấy | Chưa cài `ansible.windows` hoặc sai FQCN | Cài collection phù hợp và kiểm tra bằng `ansible-doc ansible.windows.win_ping` |
| Không thể kết nối WinRM hoặc lỗi xác thực/TLS | WinRM service, port 5986, chứng chỉ, user hoặc thư viện controller chưa sẵn sàng | Kiểm tra HTTPS/certificate/port, quyền và thư viện `pywinrm`; giữ xác minh TLS |
| Device báo thiếu `network_cli` hay `ios_command` | Thiếu collection `ansible.netcommon`/`cisco.ios` hoặc phiên bản không phù hợp | Kiểm tra `ansible-galaxy collection list`, `ansible-doc` và tài liệu platform |
| Module mạng thất bại dù SSH đến switch được | Chọn `ssh` thường thay vì `network_cli`, sai `ansible_network_os`, chế độ quyền chưa đúng | Dùng plugin và platform OS phù hợp, xem log kết nối và quyền thiết bị |
| Không có lỗi mạng nhưng API task trả `403` | API đã nhận yêu cầu nhưng tài khoản thiếu quyền | Kiểm tra token/quyền của API và vị trí thực thi module; không đổi sang SSH tùy tiện |
| Thay `connection:` trong playbook mà không có hiệu lực | `ansible_connection` từ biến host/group có ưu tiên cao hơn | Xem `ansible-inventory --host` và các nguồn biến cấu hình |

**Phân biệt lỗi kết nối với lỗi tác vụ:** `UNREACHABLE` thường liên quan transport/xác thực, còn một task báo `FAILED` sau khi đã kết nối có thể do module, quyền, cấu hình hoặc dữ liệu đầu vào. Không phải mọi lỗi `FAILED` đều cần đổi connection plugin.

## 9. Bài thực hành tổng hợp

Bạn đang tự động hóa bốn đối tượng: `web01` (Linux qua SSH), `localhost` (control node), `win01` (Windows qua WinRM) và `sw01` (thiết bị mạng qua CLI). Hãy xác định plugin trước khi viết playbook.

| Đối tượng | Connection gợi ý | Phép kiểm tra |
| --- | --- | --- |
| `web01` | `ansible.builtin.ssh` | `ansible.builtin.ping` |
| `localhost` | `ansible.builtin.local` | `ansible.builtin.command: hostname` |
| `win01` | `ansible.builtin.winrm` | `ansible.windows.win_ping` |
| `sw01` | `ansible.netcommon.network_cli` và network OS phù hợp | Module đọc lệnh `show version` của nền tảng |

Thực hiện theo mức quyền truy cập bạn đang có:

1. **Không cần máy từ xa:** chạy `smoke-local.yml`, ghi lại hostname và Python được sử dụng tại control node.
2. **Có máy Linux thử nghiệm:** tạo inventory cho `web01`, chạy `ansible.builtin.ping`, sau đó đọc hostname bằng playbook.
3. **Có Windows hoặc switch được phép quản lý:** kiểm tra collection và thư viện, chọn đúng plugin, chạy tác vụ kiểm tra tương ứng.
4. Giải thích hậu quả nếu đặt `ansible_connection: local` cho `web01`, và vì sao SSH vào switch thành công chưa bảo đảm module mạng chạy đúng.
5. Kiểm tra trước mọi thay đổi thật: xác thực host, kết nối, scope inventory và `--syntax-check`; với các module hỗ trợ, sử dụng `--check --diff` và tự đánh giá giới hạn của chế độ mô phỏng.

**Tiêu chí hoàn thành:** bạn xác định được plugin dựa trên giao thức/môi trường của đích, trình bày được tác vụ thực thi ở đâu, cấu hình đúng inventory, kiểm chứng được plugin bằng lệnh phù hợp và tách được lỗi kết nối khỏi lỗi module.

## Tài liệu tham khảo

- [Ansible — Connection plugins](https://docs.ansible.com/ansible/latest/plugins/connection.html): cơ chế lựa chọn và cấu hình connection plugins.
- [Ansible — Using variables / connection variables](https://docs.ansible.com/ansible/latest/reference_appendices/general_precedence.html): độ ưu tiên giữa keyword, tùy chọn dòng lệnh và biến kết nối.
- [Ansible — Windows connection options](https://docs.ansible.com/ansible/latest/os_guide/windows_winrm.html): các yêu cầu Windows/WinRM.
- [Ansible — Network Getting Started](https://docs.ansible.com/ansible/latest/network/getting_started/index.html): network CLI, NETCONF và platform plugins.
- [Ansible — Delegation](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_delegation.html): phân biệt `delegate_to` và thực thi theo host.
