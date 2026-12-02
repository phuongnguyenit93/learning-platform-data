# Kiến thức Linux, mạng, SSH, Python và YAML cần chuẩn bị

Ansible giúp quản lý cấu hình nhiều máy bằng cách mô tả trạng thái mong muốn trong inventory và playbook, sau đó kết nối tới các máy để thực thi module. Trước khi học sâu về roles, collections, Jinja2, Vault hoặc triển khai nhiều môi trường, bạn cần nắm năm nhóm kiến thức nền: **Linux, mạng, SSH, Python và YAML**. Chúng quyết định Ansible có thể kết nối, đọc trạng thái, thay đổi cấu hình và báo kết quả một cách nhất quán hay không.

Bài này tập trung vào việc **chuẩn bị môi trường Linux do Ansible quản lý qua SSH**. Với thiết bị mạng, Windows hoặc nền tảng đám mây, cơ chế kết nối và yêu cầu trên máy đích có thể khác.

## 1. Hiểu vai trò từng thành phần

Trong tình huống phổ biến, Ansible chạy trên một **control node** (máy điều khiển). Máy này đọc inventory và playbook, kết nối tới **managed nodes** (máy được quản lý) qua SSH, rồi thực thi module. Ansible thường không yêu cầu cài đặt một agent chạy nền riêng trên các máy Linux đích.

```text
                    Control node (Linux / WSL / macOS)
                    - Ansible, Python
                    - Inventory, playbook, SSH client
                                   |
                        SSH + xác thực + quyền
                                   |
                    +--------------+--------------+
                    |                             |
              Linux web-01                  Linux db-01
              - SSH server                 - SSH server
              - Python cho module          - Python cho module
              - Tài khoản thực thi         - Tài khoản thực thi
              - sudo nếu cần               - sudo nếu cần
```

Để một lệnh Ansible chạy được, các điều kiện phải khớp nhau:

| Nhóm kiến thức | Câu hỏi cần trả lời | Ảnh hưởng đến Ansible |
| --- | --- | --- |
| Linux | Đăng nhập bằng tài khoản nào? Tệp và dịch vụ nằm ở đâu? Quyền nào cần thiết? | Module thao tác trên tệp, gói, người dùng và dịch vụ; một số tác vụ cần nâng quyền. |
| Mạng | Máy điều khiển tìm và đi tới máy đích bằng cách nào? | DNS/IP, định tuyến và tường lửa quyết định kết nối SSH có tới đích không. |
| SSH | Máy đích xác minh người dùng và máy điều khiển xác minh máy đích ra sao? | Ansible thường tái sử dụng SSH để đăng nhập và truyền lệnh. |
| Python | Python nằm ở máy điều khiển và máy đích như thế nào? | Ansible chạy bằng Python; phần lớn module Linux cần Python phù hợp trên máy đích. |
| YAML | Làm sao biểu diễn danh sách máy, biến và các bước cấu hình? | Playbook dùng YAML; sai thụt lề hoặc kiểu dữ liệu có thể khiến chạy sai hoặc không phân tích cú pháp được. |

**Mục tiêu sau bài học:** Bạn có thể kiểm tra đường mạng, đăng nhập SSH bằng khóa, xác định quyền của tài khoản, kiểm tra Python, đọc/viết YAML cơ bản và chạy một playbook kiểm tra kết nối không thay đổi cấu hình.

## 2. Linux: hệ điều hành, shell, tệp và quyền

### 2.1. Làm quen terminal và cấu trúc thư mục

Bạn không cần trở thành quản trị viên Linux trước khi học Ansible, nhưng phải hiểu ý nghĩa các lệnh phổ biến vì module Ansible sẽ tác động lên cùng tài nguyên.

| Lệnh / khái niệm | Điều cần hiểu hoặc kiểm tra |
| --- | --- |
| `pwd`, `cd`, `ls -la` | Thư mục hiện hành, đường dẫn tuyệt đối/tương đối, tệp ẩn và thông tin quyền. |
| `whoami`, `id` | Tên tài khoản, UID, GID và các nhóm mà tiến trình sử dụng. |
| `cat`, `less`, `grep` | Xem và tìm thông tin trong tệp cấu hình hoặc log. |
| `stat <duong-dan>` | Chủ sở hữu, quyền, kích thước và mốc thời gian của tệp. |
| `ps`, `systemctl status <dich-vu>` | Tiến trình hoặc trạng thái dịch vụ trên hệ thống dùng systemd. |
| `journalctl -u <dich-vu>` | Nhật ký dịch vụ trên hệ thống dùng systemd. |
| `sudo -l` | Xem tài khoản hiện tại được phép chạy những lệnh nào qua sudo, nếu có quyền sử dụng sudo. |

Các đường dẫn thường gặp:

- `/etc`: cấu hình hệ thống và nhiều dịch vụ.
- `/var/log`: nơi chứa nhiều loại nhật ký, tùy cách hệ thống cấu hình ghi log.
- `/home/<user>`: thư mục cá nhân của người dùng thông thường.
- `/usr/bin`: nhiều chương trình và trình thông dịch, chẳng hạn `/usr/bin/python3` trên một số hệ thống.
- `/tmp`: tệp tạm; không dùng làm nơi lưu bí mật hoặc dữ liệu cần tồn tại lâu dài.

Thử các lệnh **chỉ đọc** dưới đây trong một máy Linux thực hành:

```bash
whoami
id
pwd
ls -ld /etc /var/log "$HOME"
cat /etc/os-release
command -v python3
```

Khi đọc kết quả, hãy phân biệt tên đăng nhập, nhóm của tài khoản, đường dẫn thực tế và bản phân phối Linux. Đừng mặc định mọi máy có cùng user, cùng shell hoặc cùng vị trí chương trình.

### 2.2. Quyền tệp và nâng quyền

Linux kiểm soát truy cập theo **user**, **group** và **other**, với các quyền đọc (`r`), ghi (`w`), thực thi (`x`). Ví dụ:

```text
-rw-r----- 1 root app 2048 ... /etc/example.conf
 ^^^ ^^^ ^^^
 user group other
```

Trong ví dụ, `root` có quyền đọc/ghi; nhóm `app` có quyền đọc; người dùng khác không có quyền. Đối với thư mục, quyền `x` còn liên quan đến khả năng đi qua đường dẫn.

Ansible thường đăng nhập bằng tài khoản riêng, ví dụ `deploy`, và chỉ nâng quyền khi tác vụ yêu cầu. Trong playbook, `become: true` thường dùng cơ chế sudo trên Linux:

```yaml
- name: Minh hoa tac vu can quyen quan tri
  hosts: linux
  become: true
  tasks:
    - name: Doc thong tin he thong
      ansible.builtin.command: id
      changed_when: false
```

Đoạn trên chỉ minh họa cơ chế nâng quyền; nó chưa phải playbook thực hành chính của bài. `become: true` không tự tạo quyền sudo: tài khoản trên máy đích phải được cấp quyền phù hợp. Nếu sudo yêu cầu mật khẩu, có thể dùng `ansible-playbook --ask-become-pass` (viết tắt `-K`). Cấp quyền tối thiểu cần thiết cho tài khoản tự động hóa và tránh đặt mật khẩu vào playbook.

### 2.3. Gói và dịch vụ phụ thuộc bản phân phối

Một số máy dùng `apt` (ví dụ Debian/Ubuntu); số khác dùng `dnf` (ví dụ nhiều hệ Fedora/RHEL). Tương tự, dịch vụ SSH có thể mang tên `ssh` hoặc `sshd`.

```bash
cat /etc/os-release
command -v apt
command -v dnf
systemctl status sshd
```

Nếu `systemctl status sshd` báo không thấy unit, cần kiểm tra tên dịch vụ và hệ thống quản lý dịch vụ của bản phân phối; không nên suy ra ngay rằng SSH hỏng. Khi viết playbook sau này, ưu tiên các module thích hợp như `ansible.builtin.package`, `ansible.builtin.apt`, `ansible.builtin.dnf` hoặc `ansible.builtin.service` thay vì ghép các lệnh shell thủ công.

**Khái niệm quan trọng: trạng thái mong muốn và tính idempotent.** Nếu một playbook yêu cầu gói đã được cài hoặc dịch vụ đang chạy, lần chạy tiếp theo nên giữ nguyên kết quả khi trạng thái đó đã đúng. Đây là lý do cần hiểu cách hệ điều hành quản lý gói, tệp và dịch vụ; chỉ chạy lệnh shell thành công chưa bảo đảm tính idempotent.

## 3. Mạng: địa chỉ, DNS, định tuyến và cổng

Để SSH hoạt động, control node phải tìm được địa chỉ máy đích, có tuyến mạng tới máy đó và được phép kết nối tới cổng SSH. Cổng mặc định là **TCP/22**, nhưng có thể được cấu hình khác.

### 3.1. Phân biệt các lớp kiểm tra

| Lớp | Câu hỏi | Cách kiểm tra ví dụ trên Linux |
| --- | --- | --- |
| Tên máy / DNS | `web01.example.com` có phân giải ra IP đúng không? | `getent hosts web01.example.com` |
| Giao diện / IP | Máy đang dùng những địa chỉ nào? | `ip -br addr` |
| Định tuyến | Gói tin đi tới máy đích qua đâu? | `ip route get 192.0.2.10` |
| TCP / firewall | Có mở kết nối tới cổng SSH được không? | `nc -vz -w 3 192.0.2.10 22` |
| SSH | Máy chủ có chấp nhận phiên đăng nhập không? | `ssh deploy@web01.example.com` |

`192.0.2.10` là địa chỉ dành cho tài liệu minh họa; khi thực hành hãy thay bằng IP thật của VM/lab. Lệnh `nc` có thể chưa được cài sẵn. Nếu ping ICMP không phản hồi, chưa thể kết luận SSH không hoạt động: ICMP và TCP/22 có thể bị lọc khác nhau.

Các điều kiện mạng thường phải phối hợp gồm địa chỉ IP đúng, DNS đúng, tuyến đi và tuyến trả về, firewall trên máy đích, firewall của hạ tầng/cloud, NAT/VPN nếu có, và SSH server đang lắng nghe đúng cổng.

### 3.2. Hiểu thông số tương ứng trong inventory

Một bản ghi inventory có thể nói rằng máy logic `web01` nằm ở IP nào, dùng tài khoản nào và kết nối SSH qua cổng nào:

```ini
[linux]
web01 ansible_host=192.0.2.10 ansible_user=deploy ansible_port=22
web02 ansible_host=192.0.2.11 ansible_user=deploy ansible_port=22
```

Ở đây:

- `web01`, `web02`: tên logic dùng trong inventory/playbook.
- `ansible_host`: IP hoặc hostname thực tế để kết nối.
- `ansible_user`: tài khoản SSH trên máy đích.
- `ansible_port`: cổng SSH, mặc định thường là 22 nếu không khai báo.
- `[linux]`: nhóm máy để playbook chọn bằng `hosts: linux`.

Chỉ cần một trong các giá trị này sai, lỗi có thể xuất hiện trước khi Ansible thực thi module nào.

## 4. SSH: xác thực người dùng và xác minh máy chủ

SSH cung cấp kênh kết nối được mã hóa. Với Ansible quản lý Linux, bạn nên có khả năng đăng nhập từ control node tới từng managed node bằng đúng user mà inventory sử dụng.

### 4.1. Chuẩn bị khóa SSH

Trên control node dùng Linux/macOS/WSL, có thể tạo cặp khóa riêng cho bài lab:

```bash
ssh-keygen -t ed25519 -f ~/.ssh/id_ed25519_ansible -C "ansible-lab"
```

Lệnh tạo:

- `~/.ssh/id_ed25519_ansible`: **private key**, chỉ được giữ trên máy điều khiển.
- `~/.ssh/id_ed25519_ansible.pub`: **public key**, có thể cài vào máy đích.

Nên dùng passphrase cho private key và SSH agent nếu cần tự động hóa việc nhập passphrase. Trên hệ điều hành hỗ trợ, sao chép public key tới tài khoản đã tồn tại trên máy đích bằng:

```bash
ssh-copy-id -i ~/.ssh/id_ed25519_ansible.pub deploy@web01.example.com
```

Lệnh này cần một phương thức đăng nhập đã được cho phép; `ssh-copy-id` không có mặt trên mọi môi trường. Có thể cấu hình `authorized_keys` theo quy trình quản trị SSH hiện có nếu công cụ không khả dụng. Thông thường `~/.ssh` trên máy đích nên có quyền `700`, `authorized_keys` có quyền `600` và thuộc đúng tài khoản. Private key trên control node cũng phải có quyền truy cập hạn chế.

**Không** chép private key lên managed nodes, đưa key vào Git, lưu password dưới dạng văn bản thuần hoặc vô hiệu hóa kiểm tra host key để vượt lỗi kết nối. Khi đăng nhập SSH lần đầu, đối chiếu fingerprint/host key với nguồn đáng tin cậy trước khi chấp nhận.

### 4.2. Thử đúng tài khoản, đúng khóa và đúng cổng

```bash
ssh -i ~/.ssh/id_ed25519_ansible -p 22 deploy@web01.example.com
```

Sau khi đăng nhập, kiểm tra:

```bash
whoami
id
python3 --version
```

Có thể thử một lệnh từ xa mà không vào shell tương tác:

```bash
ssh -i ~/.ssh/id_ed25519_ansible deploy@web01.example.com 'whoami; python3 --version'
```

Nếu phiên SSH thất bại, dùng `ssh -v` hoặc `ssh -vv` để xem chi tiết quá trình kết nối và chọn khóa. Phân biệt ba tình huống:

1. **Connection timed out / No route to host**: thường cần kiểm tra IP, route, firewall, VPN hoặc cổng.
2. **Connection refused**: có thể SSH server không lắng nghe ở cổng đã chọn hoặc kết nối bị từ chối.
3. **Permission denied (publickey)**: đã liên hệ được SSH server nhưng cơ chế xác thực user/key không thành công.

Lỗi host key changed cần xác minh nguyên nhân thực tế (ví dụ máy được cài lại hoặc có nguy cơ bị giả mạo); không xóa bừa dữ liệu tin cậy để bỏ qua cảnh báo.

### 4.3. Liên hệ SSH với Ansible

Khi SSH thủ công bằng user và khóa được khai báo trong inventory vẫn chưa vào được máy, thường chưa nên sửa playbook. Hãy xác minh kết nối trước; Ansible không thể sửa địa chỉ mạng hoặc quyền SSH vốn chưa hoạt động.

Khi cần nâng quyền, việc đăng nhập SSH thành công cũng chưa có nghĩa là tài khoản có quyền sudo. Kiểm tra riêng bằng `sudo -l` trên máy đích và xác định chính sách sudo phù hợp với loại tác vụ.

## 5. Python: yêu cầu trên control node và managed nodes

### 5.1. Máy điều khiển

Ansible chạy bằng Python. Trên môi trường Linux/macOS/WSL, cách thực hành sạch là cài `ansible-core` trong **virtual environment** riêng để tránh xung đột với các thư viện Python hệ thống:

```bash
python3 --version
python3 -m venv ~/.venvs/ansible
source ~/.venvs/ansible/bin/activate
python -m pip install --upgrade pip
python -m pip install ansible-core
ansible --version
ansible-playbook --version
```

Nếu `python3 -m venv` không hoạt động, kiểm tra gói hỗ trợ venv trên bản phân phối. Các phiên bản Ansible có yêu cầu tương thích Python cụ thể; trước khi cài đặt trong môi trường thực tế, đối chiếu phiên bản control node/managed node với tài liệu của **phiên bản ansible-core đang chọn**. Không nên giả định mọi phiên bản Python đều tương thích.

`ansible-core` cung cấp công cụ dòng lệnh và các thành phần cốt lõi. Một số module/collection dùng sau này có thể yêu cầu thêm package Python hoặc collection tùy nền tảng.

### 5.2. Máy được quản lý

Phần lớn module Ansible thông thường cho Linux cần Python trên máy đích. Kiểm tra từ control node:

```bash
ssh -i ~/.ssh/id_ed25519_ansible deploy@web01.example.com 'command -v python3; python3 --version'
```

Một số ảnh hệ điều hành tối giản chưa có Python. Trong trường hợp cần bootstrap Python, module `ansible.builtin.raw` có thể thực thi lệnh qua SSH mà không yêu cầu Python trên máy đích; sau khi cài Python mới chạy các module cần Python. Cách cài phụ thuộc hệ điều hành và quyền của tài khoản.

Ansible có cơ chế **tự phát hiện Python interpreter** trên máy đích. Chỉ định tường minh khi cần, sau khi xác minh đường dẫn thực tế:

```ini
[linux]
web01 ansible_host=192.0.2.10 ansible_user=deploy ansible_python_interpreter=/usr/bin/python3
```

Không tự gán `/usr/bin/python3` cho mọi máy vì đường dẫn có thể khác. Các thiết bị mạng, Windows hoặc kết nối chuyên biệt có thể không chạy module theo mô hình Python-trên-Linux này.

### 5.3. Phân biệt các lệnh kiểm tra

- `python3 --version` trên control node kiểm tra Python đang cài **tại máy điều khiển**.
- `ansible --version` cho biết phiên bản Ansible và Python mà Ansible sử dụng **tại control node**.
- `ssh ... 'python3 --version'` kiểm tra Python **tại máy đích**.
- `ansible.builtin.ping` kiểm tra Ansible có thể kết nối và chạy module, thường cần Python tương thích tại máy đích. Module này **không gửi gói ICMP ping** như lệnh `ping` của hệ điều hành.

## 6. YAML: cú pháp tối thiểu để đọc và viết playbook

Ansible playbook là tệp YAML, thường có đuôi `.yml` hoặc `.yaml`. YAML dùng **thụt lề bằng dấu cách** để mô tả cấu trúc. Dấu tab không được dùng cho indentation.

### 6.1. Mapping, sequence và scalar

```yaml
---
ten_ung_dung: "web-demo"      # String
so_ban_sao: 2                # Integer
bat_giam_sat: true           # Boolean
cong_dich_vu: 8080           # Integer

may_chu:                     # List
  - web01
  - web02

tai_nguyen:                  # Mapping
  cpu: 2
  bo_nho: "4GiB"
```

Một số quy tắc thiết yếu:

- Dùng nhất quán **2 dấu cách cho mỗi cấp** (thói quen phổ biến; YAML quan tâm tính nhất quán, không bắt buộc đúng 2).
- `key: value` là một cặp khóa–giá trị; dấu `-` mở một phần tử danh sách.
- `#` bắt đầu comment nếu không nằm trong chuỗi được quote.
- `true`/`false` là boolean; `"true"` là chuỗi. Chọn đúng kiểu mà module cần.
- Nên quote chuỗi có ký tự đặc biệt hoặc giá trị dễ bị hiểu sai, đặc biệt quyền tệp như `mode: "0644"`.
- Khi biểu thức Jinja2 đứng ở đầu giá trị, hãy quote toàn bộ giá trị, ví dụ `noi_dung: "{{ ten_ung_dung }}"`.
- `|` dùng cho chuỗi nhiều dòng giữ xuống dòng; `>` gộp nhiều dòng theo quy tắc YAML.

Ví dụ chuỗi nhiều dòng:

```yaml
thong_bao: |
  Ung dung da duoc cau hinh.
  Hay kiem tra dich vu va nhat ky.
```

### 6.2. Cấu trúc một playbook

```yaml
---
- name: Kiem tra moi truong Linux
  hosts: linux
  gather_facts: false

  tasks:
    - name: Kiem tra SSH va Python qua Ansible
      ansible.builtin.ping:

    - name: Thong bao ten may dang kiem tra
      ansible.builtin.debug:
        msg: "Da ket noi toi {{ inventory_hostname }}"
```

Cách đọc từng phần:

| Trường | Ý nghĩa |
| --- | --- |
| `-` đầu tiên | Một **play** trong danh sách các play. |
| `name` | Mô tả để người đọc và log biết mục đích. |
| `hosts: linux` | Chọn các máy thuộc nhóm `linux` trong inventory. |
| `gather_facts: false` | Bỏ bước thu thập facts tự động cho bài kiểm tra tối giản này. |
| `tasks` | Danh sách việc cần chạy trên các máy đã chọn. |
| `ansible.builtin.ping` | Module kiểm tra Ansible có thể thực thi trên máy đích. |
| `ansible.builtin.debug` | In một thông báo; `inventory_hostname` là tên máy trong inventory. |

Khóa `name` chỉ để mô tả; `hosts`, `tasks` và tên module có ý nghĩa trong cấu trúc playbook. Trong các bài sau, bạn sẽ gặp biến, điều kiện, vòng lặp, handlers và roles; ở đây chỉ cần nắm chính xác sự lồng nhau của danh sách, mapping và scalar.

### 6.3. Các lỗi YAML thường gặp

**Sai thụt lề:**

```yaml
# SAI: tasks va phan tu cua tasks khong dung cap
- name: Kiem tra
  hosts: linux
 tasks:
   - name: Ping
     ansible.builtin.ping:
```

**Đúng thụt lề:**

```yaml
- name: Kiem tra
  hosts: linux
  tasks:
    - name: Ping
      ansible.builtin.ping:
```

**Sai kiểu giá trị:** `mode: 0644` có thể bị YAML diễn giải thành số theo cách khác mong muốn; dùng `mode: "0644"` để truyền đúng dạng quyền. **Sai biến Jinja2:** `msg: {{ inventory_hostname }}` có thể khiến YAML parse lỗi; dùng `msg: "{{ inventory_hostname }}"`.

Trước khi chạy bất kỳ playbook nào, nên kiểm tra cú pháp bằng `ansible-playbook --syntax-check`. Lệnh này giúp phát hiện nhiều lỗi YAML/cấu trúc Ansible nhưng **không chứng minh** playbook sẽ chạy thành công trên máy đích.

## 7. Bài thực hành: kiểm tra đầy đủ năm nhóm kiến thức

**Bối cảnh:** Có một control node Linux/WSL đã cài Ansible và một VM Linux thử nghiệm. VM có IP có thể kết nối từ control node, SSH server đang chạy, tài khoản `deploy` được phép đăng nhập và Python 3 tương thích cho Ansible. Trong ví dụ, thay `192.0.2.10` và tên máy bằng thông tin lab của bạn; địa chỉ minh họa không phải máy có thể dùng trực tiếp trên Internet.

### Bước 1 — Xác nhận Linux, mạng và SSH

Trên control node:

```bash
ansible --version
getent hosts web01.example.com
ip route get 192.0.2.10
ssh -i ~/.ssh/id_ed25519_ansible deploy@192.0.2.10 'whoami; python3 --version'
```

Nếu lab không có DNS nội bộ, bỏ bước `getent hosts` hoặc sử dụng hostname đã cấu hình. Yêu cầu tối thiểu là phiên SSH đăng nhập được bằng đúng khóa và user, rồi hiển thị tên tài khoản cùng phiên bản Python trên VM.

### Bước 2 — Tạo inventory

Tạo một file `inventory.ini` trong thư mục lab:

```ini
[linux]
web01 ansible_host=192.0.2.10 ansible_user=deploy ansible_port=22
```

Giữ private key bên ngoài thư mục dự án. Bạn có thể truyền đường dẫn khóa khi gọi Ansible bằng tùy chọn `--private-key`.

### Bước 3 — Kiểm tra inventory và thực thi module ping

```bash
ansible-inventory -i inventory.ini --graph
ansible -i inventory.ini linux \
  -m ansible.builtin.ping \
  --private-key ~/.ssh/id_ed25519_ansible
```

Đầu ra thành công của module ping thường có `"ping": "pong"` cho từng host. Kết quả này chứng minh kết nối và việc thực thi module cơ bản; nó không chứng minh người dùng có sudo hay mọi module đều sẵn sàng.

### Bước 4 — Tạo và kiểm tra playbook

Lưu nội dung sau vào `check.yml`:

```yaml
---
- name: Kiem tra dieu kien ban dau cho Ansible
  hosts: linux
  gather_facts: false
  tasks:
    - name: Xac minh ket noi Ansible
      ansible.builtin.ping:

    - name: In ten host trong inventory
      ansible.builtin.debug:
        msg: "San sang quan ly {{ inventory_hostname }}"
```

Kiểm tra cấu trúc và chạy:

```bash
ansible-playbook -i inventory.ini check.yml --syntax-check
ansible-playbook -i inventory.ini check.yml \
  --private-key ~/.ssh/id_ed25519_ansible
```

Playbook này chỉ ping ở tầng Ansible và in thông báo. Khi chạy thành công, phần `PLAY RECAP` thường cho biết mỗi host có `unreachable=0`, `failed=0`, `changed=0`.

### Bước 5 — Thử kiểm tra thay đổi trước khi áp dụng

Khi chuyển sang playbook có cấu hình thực, hãy biết hai tùy chọn:

```bash
ansible-playbook -i inventory.ini check.yml \
  --private-key ~/.ssh/id_ed25519_ansible \
  --check --diff
```

`--check` yêu cầu chạy ở chế độ mô phỏng khi module hỗ trợ; `--diff` hiển thị khác biệt nếu module cung cấp. Một số module/tác vụ không hỗ trợ mô phỏng đầy đủ, nên **check mode không thay thế** việc thử trên môi trường phù hợp và xem xét các thay đổi có rủi ro. Với `check.yml` ở trên không có thay đổi cấu hình nào để so sánh.

## 8. Chẩn đoán lỗi theo lớp

Khi một playbook không chạy, hãy xác định nó thất bại ở **lớp nào** trước khi sửa.

| Triệu chứng | Khả năng thường gặp | Kiểm tra đầu tiên |
| --- | --- | --- |
| `UNREACHABLE`, `Connection timed out` | IP, định tuyến, VPN, firewall hoặc cổng SSH sai. | `ip route get <IP>`, `nc -vz <IP> 22`, thử SSH từ control node. |
| `Connection refused` | Không có SSH server lắng nghe ở địa chỉ/cổng được chỉ định, hoặc kết nối bị từ chối. | Kiểm tra cổng SSH đã cấu hình và dịch vụ SSH trên máy đích. |
| `Permission denied (publickey)` | Sai user, chưa cài public key, chọn sai private key hoặc quyền `.ssh` không phù hợp. | `ssh -vv -i <key> <user>@<host>` và xem `authorized_keys`. |
| `Host key verification failed` | Host key chưa được tin cậy hoặc đã thay đổi. | Đối chiếu host key với nguồn đáng tin cậy; xử lý cập nhật theo chính sách SSH. |
| Không tìm thấy Python hoặc module không khởi động được | Python ở máy đích thiếu, không tương thích hoặc interpreter path sai. | SSH vào máy đích, chạy `command -v python3`, `python3 --version`; kiểm tra `ansible_python_interpreter` nếu đặt. |
| `Missing sudo password` / `become` thất bại | Tài khoản không có quyền phù hợp hoặc sudo cần mật khẩu. | Kiểm tra `sudo -l`, chính sách quyền và tùy chọn `-K` nếu được phép. |
| YAML parser error / mapping values are not allowed | Sai thụt lề, dấu `:`, dấu quote hoặc cấu trúc mapping/list. | Xem dòng được báo và chạy `ansible-playbook --syntax-check`. |
| Có host chạy được, host khác thất bại | Khác bản phân phối, Python, user, SSH, firewall hoặc quyền giữa các máy. | So sánh biến inventory và kiểm tra từng host bằng SSH/Ansible. |

Một trình tự kiểm tra hiệu quả là **inventory → DNS/IP → TCP/SSH → xác thực và host key → Python → quyền sudo → YAML và logic tác vụ**. Lệnh `ansible -vvv` có thể cung cấp thêm chi tiết khi cần, nhưng phải cẩn trọng khi chia sẻ log chứa đường dẫn, tên host hoặc thông tin môi trường.

## 9. Danh sách tự đánh giá trước khi sang bài tiếp theo

Bạn đã sẵn sàng học inventory nâng cao, playbook, biến Jinja2, roles và vận hành nhiều máy khi tự thực hiện được các việc sau:

- [ ] Đọc được `whoami`, `id`, quyền tệp `rwx`; biết khi nào phải dùng sudo.
- [ ] Giải thích được hostname, IP, route, TCP/22 và sự khác biệt giữa ICMP ping với Ansible ping.
- [ ] Đăng nhập được bằng SSH key, kiểm tra đúng user/port và hiểu vai trò host key.
- [ ] Xác minh phiên bản Ansible/Python trên control node và Python trên managed node.
- [ ] Viết được YAML mapping, list, boolean, chuỗi được quote và playbook có `hosts`, `tasks`.
- [ ] Tạo inventory tối thiểu và chạy `ansible-inventory --graph`, `ansible.builtin.ping`, `ansible-playbook --syntax-check`.
- [ ] Nhận biết lỗi thuộc mạng, SSH, Python, quyền hay cú pháp; biết giới hạn của `--check`/`--diff`.

**Ghi nhớ:** Để tự động hóa cấu hình hạ tầng với Ansible một cách đáng tin cậy, phải hiểu hệ điều hành và quyền đang thay đổi, mạng và SSH đang kết nối, Python đang thực thi module, còn YAML đang mô tả ý định. Nắm chắc chuỗi này sẽ giúp bạn sửa lỗi nhanh và mở rộng cùng một playbook sang nhiều máy một cách có kiểm soát.

