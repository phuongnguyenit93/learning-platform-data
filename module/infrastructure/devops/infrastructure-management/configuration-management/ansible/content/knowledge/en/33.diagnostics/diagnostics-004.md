# Xử lý lỗi `become`, `sudo` và quyền truy cập tệp tạm

## 1. Vấn đề thực tế và mục tiêu chẩn đoán

Một playbook Ansible có thể SSH vào máy Linux thành công nhưng thất bại ngay khi chạy tác vụ cần `become`. Ví dụ, kết nối dưới tài khoản `opslab` hoạt động, nhưng task dùng `become_user: root` báo `sudo: a password is required`; hoặc task chạy dưới tài khoản ứng dụng `appsvc` báo không thể đặt quyền truy cập cho file tạm của Ansible. Cả hai đều liên quan quyền, nhưng **nguyên nhân và cách sửa hoàn toàn khác nhau**.

Trong quản lý cấu hình hạ tầng bằng Ansible, đặc biệt khi dùng roles, inventory nhiều môi trường, Vault và CI/CD, cần chẩn đoán lỗi **theo đúng lớp** trước khi sửa cấu hình. Việc sửa vội bằng cách tắt host-key checking, cấp sudo không giới hạn hoặc `chmod 777` một thư mục tạm có thể biến một lỗi vận hành thành lỗ hổng bảo mật.

Bài học tập trung vào Linux/Unix qua `ansible.builtin.ssh` với phương thức nâng quyền `ansible.builtin.sudo`. Sau bài học, bạn sẽ:

- Phân biệt **user kết nối**, **user sau `become`** và **tài khoản Ansible controller**.
- Nhận diện lỗi SSH, sudo authentication, sudoers policy, shell, Python và tệp module tạm.
- Chẩn đoán lỗi đặc trưng khi kết nối bằng một user thường rồi `become` sang **user thường khác**.
- Hiểu thứ tự Ansible thử `setfacl`, `chown`, ACL kiểu macOS, `chgrp` và tùy chọn world-readable temp.
- Kiểm tra `remote_tmp`, `ansible_common_remote_group`, `pipelining` và `keep_remote_files` mà không làm lộ secrets.
- Xây dựng playbook kiểm chứng chỉ đọc, giới hạn một host lab trước khi áp dụng cách sửa cho nhiều máy.

> **Phạm vi:** Ví dụ chỉ dùng **host Linux lab đã được phép quản trị**. `192.0.2.40` là địa chỉ dành cho tài liệu, không phải host thật. Windows dùng `runas`, thiết bị mạng có thể dùng `enable`, còn container/local connection có cơ chế quyền khác; không áp dụng máy móc lệnh `sudo` của bài này cho các nền tảng đó.

## 2. Phân biệt ba danh tính và hai tầng quyền

Để hiểu lỗi, trước tiên xác định **Ansible đang chạy ở đâu và dưới quyền ai**:

| Danh tính / ngữ cảnh | Ví dụ | Vai trò |
|---|---|---|
| **Controller user** | `ci-runner` | Chạy `ansible-playbook`, đọc inventory, Vault, SSH key, collections và `ansible.cfg` trên máy điều khiển |
| **Connection user (`ansible_user`)** | `opslab` | SSH tới managed node và thường tạo file module tạm trong home của chính user này |
| **Become user (`become_user`)** | `root` hoặc `appsvc` | Danh tính dùng để thực thi task sau khi Ansible gọi cơ chế nâng/chuyển quyền |
| **Managed node** | `linux-lab-01` | Máy Linux mà các module thực sự chạy |
| **Filesystem security context** | User/group, ACL, SELinux/AppArmor | Quyết định việc một tiến trình có thể đọc/ghi/chạy module hoặc file hay không |

Hai nhầm lẫn phổ biến:

1. **`become_user` không phải `ansible_user`.** Đặt `become_user: appsvc` không khiến SSH tự kết nối bằng `appsvc`; SSH vẫn dùng user kết nối đã cấu hình.
2. **Đặt `become_user` không tự bật become.** Phải có `become: true` ở play/task/block hoặc `ansible_become: true` từ biến cấu hình có hiệu lực. Mặc định, phương thức `sudo` trên Linux trở thành `root` nếu không khai báo user đích.

```mermaid
flowchart TD
  A[Controller chạy ansible-playbook] --> B[SSH bằng ansible_user = opslab]
  B --> C{Task có become: true?}
  C -->|Không| D[Chạy module dưới opslab]
  C -->|Có| E[Plugin sudo chuyển sang become_user]
  E --> F{Tài khoản đích là root?}
  F -->|Có| G[Module chạy dưới root nếu sudo policy cho phép]
  F -->|Không, appsvc| H[Module cần được appsvc đọc và thực thi]
  H --> I[Kiểm tra ACL / nhóm / tệp tạm]
```

`become` dùng **quyền hệ điều hành đã cấp**, không tự vượt qua policy. Thành viên một nhóm quản trị, người có SSH key hợp lệ hoặc người dùng có quyền thực thi một lệnh nhất định **không đương nhiên** được sudo thành mọi tài khoản.

## 3. Phân loại lỗi theo bước xảy ra

Trước khi thêm cờ debug hoặc sửa `sudoers`, hãy đọc **thông báo lỗi đầu tiên có ý nghĩa** và xác định giai đoạn của luồng:

| Nhóm lỗi | Dấu hiệu minh họa | Cần điều tra trước |
|---|---|---|
| SSH / transport | `UNREACHABLE!`, `Permission denied (publickey)`, `Connection timed out` | Inventory, IP, DNS, user SSH, SSH key, firewall, known_hosts |
| Authentication khi become | `Missing sudo password`, `sudo: a password is required` | Có bật become? Đã cung cấp mật khẩu sudo đúng cho host chưa? |
| Sudoers / logon policy | `opslab is not in the sudoers file`, `user is not allowed to execute ...` | Quy tắc sudo cho connection user, target user và lệnh thực thi module |
| Sudo / TTY | `sudo: sorry, you must have a tty to run sudo` | `requiretty`, pipelining, SSH TTY và chính sách môi trường |
| Module staging | `Failed to create temporary directory`, không tạo/ghi được `~/.ansible/tmp` | Home của remote user, filesystem read-only/full, ACL, quyền path, `remote_tmp` |
| Chia sẻ file tạm giữa hai user thường | `Failed to set permissions on the temporary files Ansible needs to create when becoming an unprivileged user` | `setfacl`, POSIX ACL, `ansible_common_remote_group`, quyền truy cập của become user |
| Python / shell | `/usr/bin/python3: not found`, shell không hỗ trợ, `Permission denied` khi execute | `ansible_python_interpreter`, shell plugin, quyền execute/noexec, loại module |
| File đích / service | Module được chạy nhưng lỗi `Permission denied` trên `/etc/...` | File mode/owner/group, SELinux/AppArmor, quyền riêng của ứng dụng |

**`UNREACHABLE` không giống `FAILED`:** `UNREACHABLE` thường xảy ra trước khi task có thể chạy đầy đủ, còn lỗi sudo, file tạm hoặc chính bản thân module thường xảy ra sau khi transport đã hoạt động. Dù vậy, từng connection plugin có thể trình bày lỗi khác nhau; cần đọc toàn bộ ngữ cảnh, không chỉ một từ khóa.

Một cách chẩn đoán an toàn là **đi từ ít quyền nhất tới nhiều quyền hơn**, dùng lệnh chỉ đọc và dừng ở bước đầu tiên thất bại.

## 4. Chuẩn bị inventory lab, không nhúng mật khẩu

Một cấu trúc tối thiểu:

```text
ansible-diagnostics/
├── ansible.cfg
├── inventories/
│   └── lab/
│       ├── hosts.yml
│       └── group_vars/
│           └── linux_lab.yml
└── playbooks/
    ├── verify-sudo.yml
    └── verify-appsvc.yml
```

Inventory định nghĩa **một host Linux** để giới hạn phạm vi:

```yaml
# inventories/lab/hosts.yml
---
all:
  children:
    linux_lab:
      hosts:
        linux-lab-01:
          ansible_host: 192.0.2.40
```

Biến kết nối được tách khỏi chính playbook:

```yaml
# inventories/lab/group_vars/linux_lab.yml
---
ansible_connection: ansible.builtin.ssh
ansible_user: opslab
ansible_become_method: sudo
ansible_python_interpreter: /usr/bin/python3
```

Đường dẫn `/usr/bin/python3` là ví dụ trên Linux phổ biến; nếu managed node sử dụng interpreter khác, điều chỉnh sau khi xác minh. **Không khai báo `ansible_become: true` toàn cục trong lab này**: mục tiêu là cố ý bật become cho từng phép thử để phân biệt lỗi kết nối và lỗi nâng quyền.

Tệp cấu hình Ansible bắt đầu với các mặc định bảo mật:

```ini
# ansible.cfg
[defaults]
inventory = inventories/lab/hosts.yml
host_key_checking = True

[ssh_connection]
pipelining = False
```

Đặt `pipelining = False` trong bài kiểm chứng đầu tiên vì muốn quan sát rõ cơ chế tạo file module tạm; điều này **không phải khuyến nghị tắt pipelining vĩnh viễn**. Khi triển khai nhiều máy, cấu hình này cần được review theo môi trường và không được mặc định trỏ đến inventory production khi phát triển.

Nếu sudo yêu cầu password, dùng **`--ask-become-pass` (`-K`)** trong một phiên lab tương tác hoặc cung cấp `ansible_become_password` qua **Ansible Vault/secret manager** cho CI. Không ghi mật khẩu trong YAML plaintext, lệnh `-e ...`, log pipeline hay script có thể bị lưu lịch sử.

## 5. Quy trình cô lập lỗi theo năm bước

### Bước 1 — Xác định file cấu hình, host và phương thức kết nối

```bash
# Chạy từ thư mục gốc ansible-diagnostics/
ansible --version
ansible-config dump --only-changed
ansible-inventory -i inventories/lab/hosts.yml --graph
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/verify-sudo.yml --list-hosts
```

Xem `ansible --version` để biết `ansible.cfg` nào được nạp, phiên bản `ansible-core` và Python trên controller. `ansible-config dump --only-changed` chỉ hiển thị cấu hình thay đổi so với mặc định; **biến host/group trong inventory có thể ghi đè config** và không nhất thiết xuất hiện trong lệnh dump này.

Đảm bảo `--graph` chỉ có `linux-lab-01` trong nhóm `linux_lab`. Nếu thấy máy ngoài lab, **dừng chẩn đoán** trước khi có task nào chạy thật.

### Bước 2 — Kiểm tra SSH và shell mà không cần Python hoặc sudo

```bash
# ansible.builtin.raw chạy lệnh trực tiếp qua SSH, không cần stage Python module
ansible -i inventories/lab/hosts.yml linux_lab \
  -m ansible.builtin.raw -a 'id -un' --limit linux-lab-01
```

Kết quả mong đợi là `opslab` (nếu inventory đã được thay bằng tài khoản lab thực). `raw` phù hợp để phân biệt **SSH/shell hoạt động** với **module staging/Python chưa hoạt động**, nhưng vẫn là lệnh từ xa: chỉ chạy các lệnh chỉ đọc đã được phép. Nếu bước này lỗi kết nối, chưa có cơ sở để sửa sudoers hoặc ACL của Ansible.

### Bước 3 — Kiểm tra module Python không bật become

```bash
ansible -i inventories/lab/hosts.yml linux_lab \
  -m ansible.builtin.ping --limit linux-lab-01
```

`ansible.builtin.ping` **không phải ICMP ping**; nó xác nhận controller có thể gọi module Ansible và thực thi Python trên managed node. Nếu `raw id -un` thành công nhưng `ping` thất bại, ưu tiên xem Python interpreter, `remote_tmp`, quyền tạo file tạm, transfer method hoặc shell. Đừng vội điều tra sudo, vì phép thử này **không có become**.

### Bước 4 — Kiểm tra sudo lên root bằng task vô hại

```bash
# -b bật become; -K hỏi password khi sudo policy yêu cầu
ansible -i inventories/lab/hosts.yml linux_lab \
  -m ansible.builtin.command -a 'id -u' \
  -b -K --limit linux-lab-01
```

Nếu tài khoản được phép sudo root, kết quả `stdout` mong đợi là `0`. `-K` **chỉ yêu cầu mật khẩu**, không tự bật become; đó là lý do lệnh có thêm `-b`. Với tài khoản có cấu hình `NOPASSWD` được phê duyệt, có thể bỏ `-K` khi kiểm thử; không sửa sudoers thành `NOPASSWD: ALL` chỉ để tránh nhập mật khẩu.

Nếu kết quả là `Missing sudo password`/`a password is required`, kiểm tra credential. Nếu là `not allowed to execute` hay lỗi sudoers, đó là vấn đề quyền/policy — cung cấp đúng password vẫn không tạo được quyền không được cấp.

### Bước 5 — Kiểm tra việc chuyển sang một user thường khác

```bash
# Chỉ dùng nếu sudo policy CHO PHÉP opslab trở thành appsvc.
ansible -i inventories/lab/hosts.yml linux_lab \
  -m ansible.builtin.command -a 'id -un' \
  -b -K --become-user appsvc --limit linux-lab-01
```

Nếu bước 4 thành công nhưng bước 5 báo lỗi **quyền tệp module tạm**, đây thường là tình huống `remote_user` và `become_user` **đều không phải root**. Trước khi chỉnh ACL hoặc nhóm, vẫn cần xác nhận user `appsvc` thực sự tồn tại và sudo policy cho phép chuyển sang user đó.

## 6. Playbook chẩn đoán chỉ đọc có thể lưu trong Git

### 6.1. Kiểm tra sudo sang root

```yaml
# playbooks/verify-sudo.yml
---
- name: Kiểm tra danh tính SSH và sudo trên Linux lab
  hosts: linux_lab
  gather_facts: false

  tasks:
    - name: Đọc tên user kết nối không qua become
      ansible.builtin.command: id -un
      changed_when: false
      register: ssh_identity

    - name: Đọc UID sau khi sudo lên root
      ansible.builtin.command: id -u
      become: true
      become_method: sudo
      become_user: root
      changed_when: false
      register: root_identity

    - name: Kiểm chứng đúng danh tính mong đợi
      ansible.builtin.assert:
        that:
          - ssh_identity.stdout == 'opslab'
          - root_identity.stdout == '0'
        fail_msg: 'Kết nối hoặc sudo không dùng tài khoản dự kiến'
```

```bash
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/verify-sudo.yml --syntax-check

# Khi đã xác minh đúng host và sudo policy
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/verify-sudo.yml --ask-become-pass --limit linux-lab-01
```

Task `command` có `changed_when: false` vì chỉ đọc `id` và không thay đổi trạng thái máy. **Không dùng `--check` làm phép thử duy nhất ở đây**: một số action/module chạy lệnh có thể bị skip trong check mode, khiến kết quả không còn chẩn đoán đúng khả năng sudo thực tế.

### 6.2. Kiểm tra quyền trở thành user ứng dụng

```yaml
# playbooks/verify-appsvc.yml
---
- name: Kiểm tra sudo sang service account không đặc quyền
  hosts: linux_lab
  gather_facts: false

  tasks:
    - name: Đọc danh tính khi trở thành appsvc
      ansible.builtin.command: id -un
      become: true
      become_method: sudo
      become_user: appsvc
      changed_when: false
      register: app_identity

    - name: Kiểm chứng danh tính sau become
      ansible.builtin.assert:
        that:
          - app_identity.stdout == 'appsvc'
```

```bash
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/verify-appsvc.yml --ask-become-pass --limit linux-lab-01
```

Kết quả thành công chứng minh module này đã chạy dưới `appsvc` trong điều kiện lab, không chứng minh `appsvc` có quyền đọc mọi file ứng dụng hoặc dùng mọi secret. Nếu task thất bại trước khi tới `register`, cần xem thông báo lỗi **module staging/chia sẻ tệp tạm** thay vì thay đổi logic `assert`.

## 7. Nhận diện nguyên nhân lỗi `sudo`

`ansible.builtin.sudo` là **become plugin** gọi tiện ích sudo có sẵn trên host, không tự cấp quyền qua Ansible. Các yếu tố chi phối gồm quy tắc `/etc/sudoers`, file trong `/etc/sudoers.d/`, LDAP/SSSD hoặc cơ chế quản lý policy tương ứng.

### 7.1. Sai password hoặc chưa cung cấp password

Ví dụ người dùng thấy:

```text
Missing sudo password
sudo: a password is required
```

Đây là dấu hiệu sudo yêu cầu xác thực. Có thể chạy `-K` trên phiên tương tác đã được phép. Với CI/CD, lưu mật khẩu trong secret manager hoặc Ansible Vault, ví dụ **bên trong file Vault đã mã hóa**:

```yaml
# Giá trị sẽ được nhập trong trình soạn thảo Ansible Vault, KHÔNG commit plaintext
vault_sudo_password: '<mật khẩu thực do bộ phận quản trị cấp>'
```

Sau đó ánh xạ bằng tên biến trong `group_vars` được kiểm soát:

```yaml
# Minh họa cách tham chiếu, không chứa secret thật
ansible_become_password: '{{ vault_sudo_password }}'
```

Khi dùng một nguồn Vault theo môi trường, cấu hình Vault ID/credential trong CI phải được cấp riêng cho môi trường tương ứng. Nếu password sai hoặc tài khoản bị khóa, `-K` không tự sửa được vấn đề. **Mật khẩu sudo và mật khẩu SSH là hai dữ liệu khác nhau**, dù cùng tổ chức có thể chủ đích dùng chung trong lab.

### 7.2. Không được phép sudo sang user mục tiêu

Nếu lỗi có dạng:

```text
opslab is not in the sudoers file
Sorry, user opslab is not allowed to execute ... as appsvc
```

Người quản trị có thể kiểm tra quyền đã cấp trên host **bằng chính account đang chẩn đoán**:

```bash
# Qua SSH shell đã được cấp quyền hoặc bằng raw khi phù hợp
sudo -n -l
```

`sudo -n -l` liệt kê những quyền sudo có thể xem **mà không mở prompt xác thực**. Nếu policy yêu cầu password, lệnh có thể báo lỗi dù người dùng có quyền khi xác thực; khi đó kiểm tra theo quy trình được quản trị viên cho phép. Danh sách sudo rules cũng có thể nhạy cảm với mô hình quyền nội bộ; không đưa nguyên kết quả vào log công khai.

Không thêm `opslab ALL=(ALL) NOPASSWD: ALL` vào sudoers chỉ để một playbook chạy qua. Ansible thực thi module từ các đường dẫn tạm thay đổi; **sudoers chỉ cho một lệnh cố định** như `/bin/mkdir` đôi khi không đủ cho Ansible module Python, nhưng điều đó không có nghĩa phải cấp quyền root vô hạn cho mọi job. Hãy dùng account/role được phê duyệt, phân tách môi trường và nếu cần áp dụng điều phối credential qua AWX/Controller.

### 7.3. Phương thức become hoặc cờ sudo sai

```yaml
---
- name: Chạy một lệnh quản trị đã được cho phép
  hosts: linux_lab
  gather_facts: false
  tasks:
    - name: Kiểm tra UID root
      ansible.builtin.command: id -u
      become: true
      become_method: sudo
      become_user: root
      changed_when: false
```

Trong `ansible.builtin.sudo`, `become_user` mặc định là `root` và bộ cờ mặc định thường là `-H -S -n`, theo tài liệu plugin hiện hành. Nếu repository hoặc CI ghi đè `ansible_become_flags`/`ansible_sudo_flags`, cần kiểm tra **giá trị hiệu lực** trước khi tùy tiện thêm `-i`, `-s` hoặc yêu cầu TTY. Một số tổ chức đặt shell `nologin` cho service account; chuyển sang account này cần policy và cách thực thi phù hợp, không nhất thiết do Ansible bị lỗi.

## 8. Hiểu cơ chế tạo tệp module tạm

Một số task Ansible trên Unix thực thi bằng cách **chuẩn bị module** trên controller, đặt nó trong một thư mục tạm trên host, rồi gọi Python/shell tại host để chạy. Đường dẫn mặc định do shell plugin POSIX quản lý thường là:

```text
~/.ansible/tmp
```

Tùy biến bằng `ansible_remote_tmp` hoặc `remote_tmp` trong `[defaults]`:

```ini
# ansible.cfg — chỉ thay khi có lý do thực tế
[defaults]
remote_tmp = ~/.ansible/tmp
```

```yaml
# Inventory variable có thể override config theo host/group
ansible_remote_tmp: ~/.ansible/tmp
```

Trong đường dẫn trên, `~` được hiểu theo bối cảnh user/shell trên managed node, **không phải đường dẫn home của người ngồi tại controller**. Nếu kết nối dưới `opslab`, thư mục tạm thường nằm trong vùng mà `opslab` có quyền tạo/ghi. Đừng tự đặt nó vào `/root` rồi mong user thường có thể tạo file.

Những nguyên nhân khiến tạo/ghi file tạm thất bại:

- Home directory hoặc thư mục cha không tồn tại, không có quyền traverse (`x`) hay write (`w`) cho user kết nối.
- Filesystem read-only, đầy dung lượng hoặc hết inode/quota.
- Mount option/security policy ngăn thao tác được yêu cầu; một số môi trường hardened dùng `noexec` hoặc MAC policy.
- Temp path bị thay trong config/inventory không phù hợp với quyền kết nối.
- Transfer method (SFTP/SCP) bị chặn; Ansible không chuyển module đến host như dự kiến.
- Một user tạo thư mục tạm bằng quyền root, làm user SSH thường không thể quản lý nó ở lượt sau.

### Các phép đọc kiểm tra an toàn

Chạy qua SSH tới **đúng lab host** sau khi xác nhận owner và quyền truy cập:

```bash
# Trên managed node, dưới danh tính user kết nối opslab
id -un
printf 'HOME=%s\n' "$HOME"
ls -ld "$HOME" "$HOME/.ansible" "$HOME/.ansible/tmp"
df -h "$HOME"
df -i "$HOME"
```

Lệnh `ls` sẽ báo file không tồn tại nếu Ansible chưa tạo thư mục đó; riêng việc chưa có thư mục không mặc nhiên là lỗi. Kiểm tra xem user **có thể tạo nó khi cần hay không** bằng quyền được cấp; không chạy ngay `sudo chmod -R 777 ~/.ansible` hoặc đổi owner toàn bộ home vì làm suy yếu bảo mật và có thể gây lỗi khác.

Nếu cần xem quyền từng thư mục cha và command có sẵn:

```bash
# Các tiện ích này có thể không cài sẵn trên mọi distribution
namei -l "$HOME/.ansible/tmp"
stat -c '%A %U:%G %n' "$HOME" "$HOME/.ansible"
```

Với hệ thống có SELinux/AppArmor, quyền POSIX hiển thị bằng `ls -l` chỉ là **một lớp**. Dù mode có vẻ cho phép, MAC policy có thể ngăn quyền. Xem audit log hoặc SELinux context với quyền được cấp; **không tắt SELinux/AppArmor để lách lỗi**.

## 9. Trường hợp khó nhất: SSH bằng user thường, `become` sang user thường khác

Với hai tài khoản không đặc quyền `opslab` và `appsvc`:

```text
SSH connection user: opslab
  └── tạo file module tạm do opslab sở hữu
        └── task cần được thực thi dưới appsvc
              └── appsvc có thể KHÔNG đọc được file module tạm của opslab
```

Khi become là `root`, root thường có thể đọc file mà `opslab` tạo, nên không gặp đúng bài toán chia sẻ giữa hai user thường này. Khi cả hai đều không phải root, Ansible phải tìm cách **cho user đích đọc file module tạm** trong phạm vi vừa đủ.

Theo tài liệu Ansible, trên POSIX, thứ tự fallback có thể gồm:

1. Thử **`setfacl`** nếu công cụ tồn tại và filesystem hỗ trợ POSIX.1e ACL để cấp quyền đọc module cho user đích.
2. Nếu không được, thử **`chown`** trên những hệ thống cho phép user kết nối chuyển owner theo cách này.
3. Trên macOS, Ansible có thể thử **`chmod +a`** cho ACL kiểu macOS.
4. Nếu đã cấu hình **`ansible_common_remote_group`**, thử `chgrp` file sang một nhóm mà hai user thực sự cùng là thành viên, kèm quyền group cần thiết.
5. Nếu không có cách bảo vệ phù hợp, một số cấu hình cho phép **world-readable temp** như phương án cuối, nhưng mặc định tính năng này tắt do rủi ro bảo mật.

Đặc biệt, khi `chgrp` thành công, Ansible có thể **giả định** user đích đã đọc được file và không thử bước fallback tiếp theo, **dù chưa kiểm tra** user đó có thật thuộc nhóm hay không. Vì vậy, đặt `ansible_common_remote_group` với một nhóm không thực sự chung có thể biến lỗi 'không set được quyền temp' thành lỗi `Permission denied` khó hiểu sau đó.

### 9.1. `setfacl` và ACL là hướng ưu tiên

Trên Linux, kiểm tra tiện ích đọc/đặt ACL:

```bash
# Chỉ kiểm tra, không chỉnh permission
command -v setfacl
command -v getfacl
id -nG opslab
id -nG appsvc
```

Nếu thiếu `setfacl`, quản trị viên có thể cài package thường có tên `acl` (tên chính xác theo distribution), sau khi được phê duyệt. Nhưng **cài công cụ chưa đủ** nếu filesystem hoặc mount không hỗ trợ POSIX ACL. Kiểm tra với người quản trị filesystem và thử quyền trên thư mục lab riêng, không thử trực tiếp trên file nhạy cảm production.

Ví dụ dưới đây là **phép thử quyền trên một file vô hại**, chỉ khi admin đã cho phép và hai account thực sự tồn tại. Nó không thay đổi chính sách trên các file ứng dụng:

```bash
# Chạy trên managed node dưới opslab, chỉ tại thư mục lab riêng
mkdir -p "$HOME/ansible-acl-lab"
chmod 700 "$HOME/ansible-acl-lab"
printf 'acl test\n' > "$HOME/ansible-acl-lab/probe.txt"
chmod 600 "$HOME/ansible-acl-lab/probe.txt"

# Chỉ admin lab được phép chạy bước setfacl này nếu policy hỗ trợ.
setfacl -m u:appsvc:rx "$HOME/ansible-acl-lab"
setfacl -m u:appsvc:r "$HOME/ansible-acl-lab/probe.txt"
getfacl "$HOME/ansible-acl-lab/probe.txt"
```

Nếu `setfacl` báo `Operation not supported`, `Invalid argument` hoặc `Permission denied`, cần kiểm tra filesystem/mount, ownership, khả năng thực thi `setfacl` và quyền account trước khi áp dụng Ansible. **Không chuyển sang `chmod 644` file module** chỉ để thử đọc: module arguments có thể chứa dữ liệu nhạy cảm.

Thí nghiệm trên có thể làm được khi user sở hữu file và filesystem cho phép ACL. `appsvc` cần quyền traverse (`x`) trên các thư mục cha; nếu home `opslab` có quyền `0700`, `appsvc` vẫn có thể không đi tới `probe.txt` ngay cả khi ACL trên `ansible-acl-lab` đúng. Trong lab, điều chỉnh ACL trên path cha **chỉ khi thật sự cần và được phê duyệt**, hoặc chọn một thư mục thử riêng được thiết kế cho hai account. Không mở quyền home của user production một cách rộng rãi.

### 9.2. Dùng `ansible_common_remote_group` khi chắc chắn có nhóm chung

Một phương án fallback khác là nhóm POSIX chung, ví dụ `appshared`. Trước khi sử dụng, kiểm tra:

```bash
id -nG opslab
id -nG appsvc
getent group appshared
```

Chỉ khi cả hai user **thực sự có quyền thành viên** trong cùng nhóm và policy cho phép, mới cân nhắc:

```yaml
# inventories/lab/group_vars/linux_lab.yml — tùy chọn, không bật mặc định
ansible_common_remote_group: appshared
```

Tùy chọn này **không tự tạo nhóm** và không cấp membership. Khi `chgrp` trả kết quả thành công, Ansible không xác nhận thêm rằng `appsvc` thực sự truy cập được file; vì thế cần thử `verify-appsvc.yml` sau khi cấu hình. Trước khi đặt một nhóm chung, còn phải đánh giá việc chia sẻ module tạm với **những user khác có cùng nhóm** và chính sách bảo mật của hệ thống. Nếu POSIX ACL hoạt động tốt, nó thường cho phép giới hạn chính xác hơn theo user.

### 9.3. Vì sao `world_readable_temp` thường không phải cách sửa?

Tài liệu shell plugin cho phép một lựa chọn cuối cùng:

```ini
# Đây là mặc định an toàn cần giữ; không bật true để 'chữa nhanh'.
[defaults]
allow_world_readable_tmpfiles = false
```

Một biến tương ứng là `ansible_shell_allow_world_readable_temp`, mặc định `false`. Bật `true` có thể khiến Ansible tạo tệp module tạm **đọc được bởi mọi user trên managed node**; những tham số module nhạy cảm có nguy cơ bị lộ. `no_log: true` **chỉ hạn chế output/log Ansible**, không ngăn user trên hệ thống đọc file tạm có permission rộng.

Vì vậy, **không** khuyến nghị `world_readable_temp` cho máy nhiều user, production hoặc các task xử lý secrets. Trước tiên, ưu tiên ACL, phân quyền tài khoản chính xác, thay mô hình kết nối một cách có phê duyệt hoặc pipelining cho module hỗ trợ. Nếu một hệ thống bất khả kháng buộc dùng fallback world-readable, đó phải là quyết định đánh giá rủi ro riêng của tổ chức, không phải cấu hình tiêu chuẩn cho project.

## 10. Pipelining có thể giúp nhưng không giải quyết mọi lỗi temp

Pipelining cho SSH có thể chuyển **module Python được hỗ trợ** qua stdin thay vì lưu file module tạm trên host. Nhờ vậy, nó tránh một phần bài toán chia sẻ file module giữa hai user thường và giảm overhead kết nối. Tuy nhiên:

- Pipelining không áp dụng cho **mọi module**, đặc biệt các module hoặc action liên quan truyền file như `copy`, `fetch`, `template` vẫn cần xử lý dữ liệu/file.
- Pipelining có thể xung đột với `sudo requiretty` và một số chính sách nâng quyền.
- Khi `ANSIBLE_KEEP_REMOTE_FILES`/`keep_remote_files` bật, Ansible **vô hiệu hóa pipelining**.
- File đích, quyền ứng dụng, SELinux/AppArmor, thư mục làm việc và các lệnh bên trong task vẫn phải đúng.

Ví dụ lab, tạm bật cho một phép thử chỉ đọc:

```bash
# Ghi đè tại lần chạy thử, chỉ một host Linux lab
ANSIBLE_SSH_PIPELINING=true \
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/verify-appsvc.yml --ask-become-pass --limit linux-lab-01
```

Nếu inventory có `ansible_ssh_pipelining` hoặc `ansible_pipelining`, biến có thể **ghi đè** cấu hình môi trường tùy precedence. Dùng `ansible-config dump`, thông tin host/group vars và log verbose có kiểm soát để xác định trạng thái thật; không kết luận pipelining đang bật chỉ vì một biến môi trường đã được đặt.

Để kiểm tra tương tác `requiretty`, so sánh kết quả cùng một playbook với pipelining tắt/bật **trên cùng host và account**. Nếu chỉ bật pipelining mới thất bại, kiểm tra sudoers; không tự tắt `requiretty` toàn hệ thống. Việc thay đổi sudo policy phải do đội quản trị phê duyệt và áp dụng theo account/host cần thiết.

## 11. `remote_tmp`, filesystem, quyền thực thi và Python interpreter

Một số lỗi có thông điệp `Permission denied` nhưng **không liên quan trực tiếp đến sudo**:

| Tình huống | Dấu hiệu kiểm tra | Cách xử lý hợp lý |
|---|---|---|
| Remote home bị sở hữu sai | `ls -ld ~` cho thấy user kết nối không có quyền ghi/traverse | Quản trị viên sửa ownership/path đúng, không `chmod 777` |
| `remote_tmp` trỏ thư mục root-owned | `ansible-config dump`/inventory vars trỏ path sai | Đặt đường dẫn phù hợp remote user, giữ quyền riêng |
| Filesystem đầy hoặc hết inode | `df -h`, `df -i`, quota | Giải phóng/tăng tài nguyên theo quy trình, không đổi permission vô căn cứ |
| Filesystem read-only | `mount`, thông báo `Read-only file system` | Xử lý trạng thái mount/storage trước khi chạy lại |
| `noexec` trên volume dùng làm temp | Có thể tạo file nhưng không thực thi được | Xác minh mount/policy; chọn đường dẫn tạm phù hợp đã được phê duyệt nếu module cần execute |
| SELinux/AppArmor deny | POSIX mode đúng nhưng audit cho thấy MAC deny | Phân tích context và policy; không tắt cơ chế bảo vệ |
| Python interpreter sai | `raw id` chạy, `ping` báo thiếu Python | Kiểm tra `command -v python3`, sửa `ansible_python_interpreter` phù hợp |
| SFTP/SCP bị hạn chế | `raw` chạy nhưng module staging/transfer fail | Xem log SSH transfer và `ansible_ssh_transfer_method`; phối hợp quản trị server |

**`system_tmpdirs` không phải danh sách thư mục tùy ý để thêm path rộng quyền.** Shell plugin POSIX có default `/var/tmp`, `/tmp` và có thể dùng chúng khi yêu cầu một thư mục tạm thuộc nhóm system. Tài liệu nêu những đường dẫn này phải tồn tại với quyền và owner phù hợp do quản trị viên chuẩn bị; đừng thêm một thư mục world-writable không có sticky bit vào list. Cần phân biệt **quyền thư mục dùng chung** với **quyền riêng của các file module bên trong**.

Khi tệp tạm bị lỗi sau một lần task bị hủy đột ngột, có thể còn tệp rác. **Không xóa hàng loạt `~/.ansible/tmp` khi các job Ansible khác đang chạy**, nhất là trên một controller/host chia sẻ. Chỉ dọn các file hoặc thư mục đã xác định thuộc run của bạn và chắc chắn không còn được sử dụng.

## 12. Dùng log chi tiết để xác nhận giả thuyết, không lộ secrets

Nếu các phép kiểm tra cơ bản chưa đủ, chạy một host lab với verbose vừa phải:

```bash
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/verify-appsvc.yml --ask-become-pass \
  --limit linux-lab-01 -vvv
```

Trong output, tìm **bước cuối cùng trước lỗi**: câu lệnh SSH, lệnh sudo, thông điệp tạo remote temp, `setfacl`, `chown`, `chmod`, `chgrp`, kết quả transfer hoặc Python traceback. **Không cần in toàn bộ log** để giải quyết; chỉ trích đoạn đã che hostname, key path và dữ liệu nhạy cảm.

Một số lưu ý:

- `-vvv` có thể cho biết đường dẫn tạm, tên user, module arguments và đường dẫn controller. Không bật mặc định trong CI có dữ liệu production.
- `no_log: true` có thể che kết quả task nhạy cảm, nhưng không được phép xem là một cơ chế mã hóa logs hoặc filesystem.
- `ansible_become_password`, `ansible_password` và Vault keys không nên xuất hiện trong lệnh `-e ...` hay debug variables.
- Lệnh `ansible-inventory --list` hoặc `--host` có thể in hostvars chứa bí mật; dùng `--graph` khi chỉ cần xác nhận nhóm/host.
- Không bật `keep_remote_files` trong hệ thống production chỉ để giữ module tạm điều tra; nó làm tăng rủi ro còn lại dữ liệu module và ảnh hưởng pipelining.

Khi tổ chức cần lưu log để kiểm toán, chỉ lưu phần đã loại dữ liệu nhạy cảm vào kho có phân quyền và retention. Với môi trường staging/production, một lệnh kiểm tra chỉ đọc vẫn cần quyền truy cập hợp lệ đến host.

## 13. Ba kịch bản chẩn đoán có lời giải

### Kịch bản A — SSH thành công, sudo root báo thiếu password

```text
raw: id -un          -> opslab
ansible.builtin.ping -> pong
command id -u -b     -> Missing sudo password
```

**Suy luận:** SSH, Python và module staging không phải nút thắt chính. Task chỉ lỗi sau khi bật become. Kiểm tra sudo rules và credential tương ứng, chạy thử với `-K` trong lab nếu được cho phép. Nếu `-K` vẫn trả `not allowed to execute`, đó là chính sách sudo, không phải lỗi mật khẩu. Không thay inventory user sang root chỉ để bỏ qua policy.

### Kịch bản B — Root được, appsvc báo lỗi file tạm

```text
raw: id -un                  -> opslab
ping không become            -> pong
command id -u -b             -> 0
command id -un -b -U appsvc  -> Failed to set permissions on temporary files ...
```

**Suy luận:** user kết nối có quyền sudo root, nhưng module file do `opslab` tạo chưa được chia sẻ an toàn cho `appsvc`. Kiểm tra `setfacl`, filesystem hỗ trợ POSIX ACL, nhóm thật sự chung và `ansible_common_remote_group`; thử pipelining cho module Python nếu sudo policy cho phép. Không đổi thành `world_readable_temp: true` như một phép chữa nhanh.

### Kịch bản C — `raw` hoạt động, `ping` không become bị lỗi temp

```text
raw: id -un             -> opslab
ping không become       -> Failed to create temporary directory
```

**Suy luận:** chưa đến giai đoạn sudo. Kiểm tra `HOME`, quyền ghi/traverse, `remote_tmp`, dung lượng filesystem, Python và transfer method. Một đường dẫn temp tùy biến trong `ansible.cfg` có thể đang trỏ tới thư mục không tồn tại hoặc root-owned. Sửa đúng đường dẫn/quyền trước khi thử `-b`.

## 14. Bảng tra cứu lỗi và thao tác đầu tiên

| Thông báo / triệu chứng | Nguyên nhân đáng kiểm tra | Hành động đầu tiên nên làm |
|---|---|---|
| `UNREACHABLE` | SSH user/key, DNS, firewall, host key | Dùng `raw id -un` và kiểm tra `-i`, `ansible_user`, kết nối |
| `Missing sudo password` | Chưa truyền secret sudo hoặc config yêu cầu password | Thử `-K` ở lab, kiểm tra nguồn `ansible_become_password` |
| `sudo: a password is required` | Sudo cần authentication | Xác minh credential; không thêm `NOPASSWD ALL` vô điều kiện |
| `not in sudoers` | User thiếu quyền sudo | Yêu cầu admin xem policy; không tự nâng quyền |
| `Sorry, user ... not allowed ... as appsvc` | Sudoers không cho phép target user | Kiểm tra mục tiêu `become_user` và policy được duyệt |
| `sudo: sorry, you must have a tty` | `requiretty`/TTY, có thể tương tác với pipelining | Thử tắt pipelining trong lab, review sudoers với admin |
| `Failed to create temporary directory` | `remote_tmp`, home quyền sai, storage full/RO | Kiểm tra quyền path, `df`, mount, `ansible_remote_tmp` |
| `Failed to set permissions on the temporary files...` | Hai user thường không chia sẻ được file module tạm | Xác minh `setfacl`, POSIX ACL, nhóm chung; không bật world-readable |
| `Operation not supported` khi setfacl | Filesystem/mount không hỗ trợ ACL kiểu cần thiết | Phối hợp admin filesystem, thử nơi lưu tạm tương thích |
| `Permission denied` khi chạy module | Quyền execute/path, MAC, target user không đọc được file | Kiểm tra owner/group/ACL của toàn bộ đường dẫn và context bảo mật |
| `python3: not found` | Interpreter sai hoặc Python chưa cài trên managed node | Dùng `raw` và `command -v python3`; chỉnh interpreter phù hợp |
| SFTP transfer fail | SSH server/transport policy, subsystem SFTP | Đọc log transfer; kiểm tra plugin và `ansible_ssh_transfer_method` |
| Chỉ lỗi khi pipelining bật | Sudo requiretty hoặc plugin không tương thích | So sánh trên cùng host; không nới policy tùy tiện |
| Lỗi chỉ ở CI, không ở laptop | Khác config, inventory variables, key, EE, sudo account | Đối chiếu `ansible --version`, config, host và credentials |

## 15. Quy trình xử lý khi có nhiều host hoặc nhiều môi trường

```mermaid
flowchart TD
  A[Nhận lỗi từ CI hoặc playbook] --> B[Chọn đúng inventory và một host bị lỗi]
  B --> C[Kiểm tra raw SSH / shell]
  C --> D{SSH/shell đạt?}
  D -->|Không| E[Sửa kết nối hoặc quyền SSH]
  D -->|Có| F[Kiểm tra ping không become]
  F --> G{Module Python đạt?}
  G -->|Không| H[Kiểm tra Python, remote_tmp và transfer]
  G -->|Có| I[Kiểm tra sudo root]
  I --> J{Sudo root đạt?}
  J -->|Không| K[Kiểm tra password, sudoers, TTY]
  J -->|Có| L[Thử become_user cần thiết]
  L --> M{Target user là root hay appsvc?}
  M -->|appsvc và lỗi temp| N[Kiểm tra ACL, common group, pipelining]
  M -->|Đạt| O[Xác minh task ứng dụng và file đích]
  N --> O
  O --> P[Thử staging, rollout theo batch và hậu kiểm]
```

Quy trình nên được áp dụng **độc lập theo host group** vì chính sách sudo, ACL, filesystem, container base image và tài khoản ứng dụng có thể khác giữa development, staging, production. Với nhiều host, chỉ sửa nguyên nhân đã xác nhận, không áp dụng một giá trị `ansible_remote_tmp` hay `ansible_common_remote_group` toàn cục khi máy không cùng chính sách.

**Ví dụ phân cấp môi trường**: nếu chỉ nhóm `linux_appsvc` có nhu cầu chuyển sang `appsvc` và filesystem hỗ trợ ACL, định nghĩa host vào đúng nhóm, thử `verify-appsvc.yml` trên 1 host staging, sau đó tăng `--limit` hoặc `serial` từ từ. Nếu một host có SELinux policy riêng, ghi nhận ngoại lệ và xem xét theo security team trước khi rollout.

## 16. Bài tập thực hành

### Bài 1 — Đọc và phân loại lỗi

Cho ba thông báo:

```text
1. Permission denied (publickey)
2. sudo: a password is required
3. Failed to set permissions on the temporary files Ansible needs to create
   when becoming an unprivileged user
```

Xác định mỗi lỗi thuộc lớp SSH, sudo hay chia sẻ module tạm. Đề xuất một bước kiểm tra **chỉ đọc** cho từng lỗi mà không cần tăng quyền không được cấp.

**Đáp án:** (1) SSH authentication: kiểm tra `ansible_user`, key/agent, known_hosts; (2) xác thực sudo: `-K`/Vault và sudo policy; (3) hai user thường: kiểm tra `setfacl`, POSIX ACL, nhóm chung và quyền tạm.

### Bài 2 — Kiểm tra hai danh tính độc lập

Trong lab có `opslab` và `appsvc`, chạy `verify-sudo.yml` và `verify-appsvc.yml` khi đã được admin cho phép. Giải thích vì sao `verify-sudo.yml` đạt **không chứng minh** task thành `appsvc` cũng đạt. Nếu `verify-appsvc.yml` lỗi temp, liệt kê ít nhất ba giả thuyết cần kiểm tra trước khi thay đổi sudoers.

### Bài 3 — Đánh giá một đề xuất không an toàn

Một đồng nghiệp đề xuất:

```ini
[defaults]
allow_world_readable_tmpfiles = true
```

vì task `become_user: appsvc` bị lỗi. Hãy giải thích rủi ro và đề xuất lộ trình thay thế: kiểm tra ACL, thử `setfacl`, dùng nhóm chung **khi đã xác minh**, cân nhắc pipelining cho task Python và kiểm tra chính sách sudo.

### Bài 4 — Kiểm tra lỗi khi bật pipelining

Một host cho phép `sudo` ở trạng thái bình thường nhưng báo `must have a tty` khi `ANSIBLE_SSH_PIPELINING=true`. Lệnh nào cần chạy để xác minh rằng lỗi chỉ liên quan chế độ pipelining? Tại sao không nên sửa toàn bộ `/etc/sudoers` của production mà chưa có phê duyệt?

### Bài 5 — Chẩn đoán trên nhiều host

Bạn có 30 Linux host, nhưng chỉ 4 host báo lỗi tạo file tạm khi playbook cấu hình service. Hãy thiết kế trình tự điều tra: `--list-hosts`, `--limit` một host lỗi, `raw id -un`, `ping`, đọc quyền home/tmp và filesystem, so sánh group_vars/host_vars với các host khỏe, kiểm chứng cách sửa trên staging, sau đó rollout theo batch.

**Câu hỏi tự kiểm tra:** Vì sao câu lệnh `chmod -R 777 ~/.ansible` không phải giải pháp phù hợp?

**Trả lời:** Nó mở quyền cho các user khác truy cập hoặc sửa dữ liệu tạm có thể chứa tham số module nhạy cảm, không giải quyết được sudoers/ACL/SELinux và còn có thể phá chính sách phân quyền gốc. Phải sửa đúng quyền owner/ACL, đường dẫn và tài khoản đích theo nguyên tắc tối thiểu.

## 17. Checklist trước khi kết luận đã xử lý xong lỗi

- [ ] Xác nhận đúng inventory, host, connection plugin và user SSH.
- [ ] Dùng lệnh chỉ đọc tách biệt kết nối SSH, module Python, sudo root và become user đích.
- [ ] Không dùng `-K` thay cho `-b` và không hiểu nhầm `become_user` tự bật become.
- [ ] Đã kiểm tra sudoers/policy cho đúng connection user, target user và yêu cầu TTY.
- [ ] Đã xác minh `remote_tmp`, quyền thư mục cha, filesystem space/inodes, Python interpreter và transfer method khi cần.
- [ ] Với hai user thường, đã kiểm tra `setfacl`/POSIX ACL và nhóm chung có thật trước khi dùng `ansible_common_remote_group`.
- [ ] Không bật `world_readable_temp` hay `chmod 777` cho file module để vượt lỗi.
- [ ] Nếu dùng pipelining, đã kiểm tra tương thích `sudo requiretty`, loại task và `keep_remote_files`.
- [ ] Không tắt SELinux/AppArmor hoặc SSH host-key verification chỉ để làm lỗi biến mất.
- [ ] Vault/secret manager bảo vệ passwords; verbose/debug và output inventory không làm lộ dữ liệu.
- [ ] Kiểm chứng lỗi đã hết trên một host lab/staging, thử chạy lặp lại và rollout theo batch khi triển khai nhiều máy.
- [ ] Lưu nguyên nhân gốc, cách sửa được phê duyệt, phạm vi thay đổi và phương án rollback.

## Tài liệu tham khảo chính thức

- [Ansible — Understanding privilege escalation: become](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_privilege_escalation.html): `become`, `become_user`, giới hạn sudo, risks khi trở thành user thường và các phương án cấp quyền file module tạm.
- [Ansible — `ansible.builtin.sudo` become plugin](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/sudo_become.html): user đích, flags, mật khẩu và cấu hình sudo.
- [Ansible — `ansible.builtin.sh` shell plugin](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/sh_shell.html): `remote_tmp`, `system_tmpdirs`, `common_remote_group`, `world_readable_temp` và biến ghi đè.
- [Ansible — `ansible.builtin.ssh` connection plugin](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/ssh_connection.html): SSH args, transfer method, pipelining và host-key checking.
- [Ansible — Configuration settings](https://docs.ansible.com/projects/ansible/latest/reference_appendices/config.html): precedence, `ANSIBLE_PIPELINING`, `ANSIBLE_KEEP_REMOTE_FILES`, `allow_world_readable_tmpfiles` và debugging.
- [Ansible — Ansible Vault](https://docs.ansible.com/projects/ansible/latest/vault_guide/index.html): quản lý mật khẩu SSH/become và các biến nhạy cảm.
- [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): giới hạn của mô phỏng khi chẩn đoán các module và sự khác nhau với lần chạy thật.
