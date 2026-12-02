# Cấu hình `ansible_host`, `ansible_user` và cổng kết nối

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **tên host trong inventory** với **địa chỉ thực tế Ansible kết nối**.
- Cấu hình chính xác `ansible_host`, `ansible_user`, `ansible_port` khi điều khiển các máy Linux qua SSH.
- Khai báo biến kết nối trong inventory INI, YAML, `group_vars` và `host_vars` mà vẫn dễ bảo trì khi có nhiều máy.
- Giải thích thứ tự ưu tiên giữa biến trong inventory, `remote_user`, tùy chọn `-u` và `--extra-vars`.
- Kiểm tra cấu hình hiệu lực, nhận biết lỗi kết nối và sử dụng thông tin xác thực an toàn.

## 1. Ba thông số quyết định Ansible kết nối đến đâu và bằng ai

Trong bài học về kết nối, cần tách bốn câu hỏi:

1. **Đang nhắm tới máy nào trong inventory?** Đó là tên định danh như `web01`; Ansible dùng tên này để chọn host và hiển thị kết quả.
2. **Thực sự liên lạc đến địa chỉ nào?** `ansible_host` là hostname hoặc địa chỉ IP của đích kết nối.
3. **Đăng nhập bằng tài khoản nào?** `ansible_user` xác định tên người dùng kết nối đến máy đích.
4. **Đến cổng dịch vụ nào?** `ansible_port` xác định cổng của giao thức kết nối.

Ví dụ một máy Linux có tên dễ nhớ `web01` trong inventory nhưng SSH thực tế chạy ở `192.0.2.21:2222` và chỉ cho tài khoản `deploy` đăng nhập:

```ini
[web]
web01 ansible_host=192.0.2.21 ansible_user=deploy ansible_port=2222
```

Cách đọc:

```text
Tên trong inventory: web01
            │
            ├── ansible_host = 192.0.2.21  → địa chỉ đích
            ├── ansible_port = 2222        → cổng SSH trên đích
            └── ansible_user = deploy      → tài khoản đăng nhập
                                              │
                                              ▼
                                  SSH → deploy@192.0.2.21:2222
```

Tương đương về ý nghĩa kết nối với lệnh SSH thủ công:

```bash
ssh -p 2222 deploy@192.0.2.21
```

Điều kiện tiên quyết: máy điều khiển (control node) phải đi được qua mạng đến đích, máy đích phải có dịch vụ SSH lắng nghe trên cổng đó và tài khoản phải được phép xác thực. **Đặt `ansible_port: 2222` chỉ thay đổi cổng Ansible dùng để kết nối; nó không tự đổi cấu hình `sshd` hoặc mở cổng trên firewall.**

Các địa chỉ thuộc dải `192.0.2.0/24`, `198.51.100.0/24` và `203.0.113.0/24` ở bài này chỉ dùng để minh họa. Hãy thay bằng địa chỉ thực tế trong môi trường thực hành.

## 2. Ý nghĩa chính xác của từng biến

| Thành phần | Chức năng | Ví dụ | Giá trị khi không khai báo |
| --- | --- | --- | --- |
| `inventory_hostname` | Tên định danh của host trong inventory (biến đặc biệt, không phải thiết lập kết nối) | `web01` | Chính là tên host bạn đặt trong inventory |
| `ansible_host` | Địa chỉ IP hoặc DNS mà connection plugin dùng để kết nối | `192.0.2.21` | Thường dùng tên host trong inventory |
| `ansible_user` | Username đăng nhập theo connection plugin | `deploy` | Thường là người dùng chạy Ansible hoặc giá trị do cấu hình/plug-in quy định |
| `ansible_port` | Cổng đích theo connection plugin | `2222` | Với SSH thông thường là `22` |
| `ansible_connection` | Chọn cơ chế kết nối | `ssh`, `winrm`, `network_cli`, `local` | Với máy kiểu Unix thông thường là `ssh` |

### `ansible_host`: địa chỉ đích, không nhất thiết là tên inventory

Ví dụ:

```yaml
all:
  hosts:
    app_blue:
      ansible_host: app01.internal.example
    app_green:
      ansible_host: 192.0.2.31
```

Ở đây `app_blue` và `app_green` là các tên để chọn host (ví dụ `ansible -i inventory.yml app_blue ...`). Ansible phân giải `app01.internal.example` hoặc kết nối đến `192.0.2.31` khi thực thi.

Sự tách biệt này hữu ích khi bạn muốn duy trì tên inventory ổn định trong playbook dù IP hoặc DNS đích thay đổi, hoặc khi dùng dynamic inventory. Không nên tạo hai tên khác nhau trỏ vào cùng một máy rồi chạy cả hai đồng thời nếu việc chạy trùng có thể gây xung đột thay đổi.

### `ansible_user`: tài khoản kết nối

Với SSH, `ansible_user: deploy` có nghĩa là Ansible yêu cầu đăng nhập tài khoản `deploy` trên máy đích. Nó **không có nghĩa** mọi task đều chạy dưới quyền `root`.

- `ansible_user` hoặc `remote_user` liên quan đến **tài khoản đăng nhập**.
- `become: true` cùng `become_user: root` liên quan đến **nâng quyền sau khi kết nối**.
- Khóa SSH phải được phía đích chấp nhận cho đúng tài khoản. Một khóa hợp lệ với `admin` chưa chắc hợp lệ với `deploy`.

Ví dụ phân tách đăng nhập và nâng quyền:

```yaml
---
- name: Quan ly cau hinh voi quyen sudo
  hosts: web
  remote_user: deploy
  become: true
  become_user: root
  tasks:
    - name: Dam bao thu muc ung dung ton tai
      ansible.builtin.file:
        path: /opt/demo-app
        state: directory
        mode: "0755"
```

Nếu host có `ansible_user` trong inventory, biến đó có thể ghi đè `remote_user` trong playbook theo quy tắc ưu tiên của Ansible. Tài khoản `deploy` vẫn phải có quyền sử dụng cơ chế nâng quyền phù hợp trên máy đích.

### `ansible_port`: cổng của giao thức kết nối

Ví dụ:

```yaml
web01:
  ansible_host: 192.0.2.21
  ansible_user: deploy
  ansible_port: 2222
```

Cổng `2222` được Ansible dùng thay cổng SSH mặc định `22`. Thực tế một máy có thể lắng nghe SSH ở `22`, `2222` hoặc cổng khác do quản trị viên cấu hình. Không nên dùng `ansible_port` để biểu thị cổng HTTP của ứng dụng (như 8080) khi Ansible vẫn quản lý host qua SSH ở cổng 22.

Cả ba biến `ansible_host`, `ansible_user`, `ansible_port` là **connection variables**. Giá trị cụ thể và mặc định cần được hiểu theo connection plugin đang được dùng. Ví dụ Windows qua WinRM không dùng cùng giả định về giao thức và cổng với Linux qua SSH.

## 3. Khai báo bằng inventory INI hoặc YAML

Ansible hỗ trợ nhiều định dạng inventory. Hai cách sau tạo một cấu hình tương đương.

### Ví dụ INI

Tạo `inventory.ini`:

```ini
[web]
web01 ansible_host=192.0.2.21 ansible_user=deploy ansible_port=2222
web02 ansible_host=192.0.2.22 ansible_user=deploy ansible_port=22

[db]
db01 ansible_host=db01.internal.example ansible_user=dba ansible_port=22
```

Trong cú pháp INI, các giá trị nằm ngay sau mỗi host là host variables. Nếu nhiều máy có cấu hình chung, có thể chuyển chúng xuống nhóm `[web:vars]`:

```ini
[web]
web01 ansible_host=192.0.2.21
web02 ansible_host=192.0.2.22 ansible_port=22

[web:vars]
ansible_connection=ssh
ansible_user=deploy
ansible_port=2222
```

Lúc này `web01` kế thừa cổng 2222 từ nhóm `web`, còn `web02` có giá trị riêng 22. **Biến của host có ưu tiên hơn biến được gán trực tiếp cho nhóm trong inventory** khi có xung đột.

### Ví dụ YAML

Tạo `inventory.yml` với giá trị hiệu lực tương đương:

```yaml
---
all:
  children:
    web:
      vars:
        ansible_connection: ssh
        ansible_user: deploy
        ansible_port: 2222
      hosts:
        web01:
          ansible_host: 192.0.2.21
        web02:
          ansible_host: 192.0.2.22
          ansible_port: 22
    db:
      hosts:
        db01:
          ansible_host: db01.internal.example
          ansible_user: dba
          ansible_port: 22
```

Cách đọc cây YAML:

- `all.children` chứa các nhóm `web` và `db`.
- `web.vars` định nghĩa cấu hình dùng chung của nhóm `web`.
- `web.hosts.web01` và `web.hosts.web02` là các máy trong nhóm.
- `web.hosts.web02.ansible_port: 22` ghi đè giá trị cổng 2222 được thừa hưởng từ `web.vars`.

YAML thuận tiện hơn khi cấu hình có nhiều biến và cấu trúc lồng nhau. Với INI, nhiều giá trị ở phần host line có thể được suy diễn thành kiểu dữ liệu khác so với mục `:vars`. Vì vậy, với cấu hình phức tạp, nên dùng YAML và nhất quán kiểu giá trị.

## 4. Tách cấu hình dùng chung vào `group_vars` và `host_vars`

Khi vận hành hàng chục hay hàng trăm máy, việc lặp `ansible_user` và `ansible_port` trên từng dòng dễ gây sai lệch. Ansible cho phép tách biến nhóm và biến host thành các file có tên tương ứng với tên nhóm/host.

Ví dụ bố cục:

```text
inventory/
├── hosts.yml
├── group_vars/
│   └── web.yml
└── host_vars/
    └── web02.yml
```

`inventory/hosts.yml`:

```yaml
---
all:
  children:
    web:
      hosts:
        web01:
          ansible_host: 192.0.2.21
        web02:
          ansible_host: 192.0.2.22
```

`inventory/group_vars/web.yml`:

```yaml
---
ansible_connection: ssh
ansible_user: deploy
ansible_port: 2222
```

`inventory/host_vars/web02.yml`:

```yaml
---
ansible_port: 22
```

Khi dùng `inventory/hosts.yml` làm inventory source, Ansible có thể nạp các file `group_vars` và `host_vars` đặt cạnh inventory như trên. Tên file `web.yml` và `web02.yml` phải khớp với tên nhóm hoặc tên host.

**Quy tắc thực hành:** đặt `ansible_user` và cổng chung ở mức nhóm; chỉ ghi ngoại lệ ở mức host. Giữ `ansible_host` ở host hoặc lấy từ dynamic inventory, vì mỗi máy thường có địa chỉ riêng. Với nhiều môi trường như dev/staging/production, cần thiết kế inventory và quy tắc ghi đè rõ ràng để tránh chạy nhầm đích.

## 5. Kiểm tra cấu hình trước khi kết nối

Sau khi tạo `inventory.yml`, thực hiện theo thứ tự dưới đây. Các lệnh ví dụ chạy từ thư mục chứa inventory.

### Bước 1: Liệt kê nhóm và kiểm tra biến hiệu lực

```bash
ansible-inventory -i inventory.yml --graph
ansible-inventory -i inventory.yml --host web01
ansible-inventory -i inventory.yml --host web02
```

Lệnh `--graph` cho thấy host thuộc nhóm nào. Lệnh `--host` hiển thị biến đã được Ansible kết hợp cho host đó. Với ví dụ, bạn cần thấy:

| Host | `ansible_host` | `ansible_user` | `ansible_port` |
| --- | --- | --- | --- |
| `web01` | `192.0.2.21` | `deploy` | `2222` |
| `web02` | `192.0.2.22` | `deploy` | `22` |
| `db01` | `db01.internal.example` | `dba` | `22` |

Lệnh `ansible-inventory` chỉ đọc và trình bày inventory, **chưa chứng minh máy đích có thể truy cập**. Nếu inventory có biến chứa secret, đầu ra này có thể làm lộ giá trị cho người xem terminal/log; hạn chế in toàn bộ inventory trong CI hoặc hệ thống thu thập log.

### Bước 2: Thử kết nối SSH trực tiếp

Trên máy điều khiển:

```bash
ssh -p 2222 deploy@192.0.2.21
```

Nếu máy yêu cầu một private key cụ thể:

```bash
ssh -i ~/.ssh/id_ed25519 -p 2222 deploy@192.0.2.21
```

Thử SSH trực tiếp giúp tách vấn đề mạng/SSH khỏi cấu hình Ansible. Đăng nhập thành công chỉ xác nhận lớp SSH và xác thực; tác vụ Ansible còn có thể cần Python hoặc phụ thuộc phù hợp trên máy đích.

### Bước 3: Chạy thử module `ansible.builtin.ping`

```bash
ansible -i inventory.yml web01 -m ansible.builtin.ping
ansible -i inventory.yml web -m ansible.builtin.ping
```

Với Linux qua SSH, kết quả thành công thường có `"ping": "pong"`. Đây là **module kiểm tra khả năng kết nối và thực thi lệnh Python của Ansible**, không phải ICMP ping của hệ điều hành.

Khi cần chẩn đoán sâu hơn:

```bash
ansible -i inventory.yml web01 -m ansible.builtin.ping -vvv
```

Tùy chọn `-vvv` hiển thị nhiều chi tiết kết nối. Chỉ dùng trong môi trường và log phù hợp, vì thông tin hạ tầng hoặc tham số kết nối có thể xuất hiện trong đầu ra.

### Bước 4: Kiểm tra bằng playbook ngắn

Tạo `check-connection.yml`:

```yaml
---
- name: Kiem tra ket noi den nhom web
  hosts: web
  gather_facts: false
  tasks:
    - name: Kiem tra module Python phia may dich
      ansible.builtin.ping:

    - name: Hien thi ten dinh danh va tham so inventory
      ansible.builtin.debug:
        msg: >-
          {{ inventory_hostname }} ->
          {{ ansible_host | default(inventory_hostname) }}:
          {{ ansible_port | default(22) }},
          user={{ ansible_user | default('tu cau hinh SSH') }}
```

Chạy:

```bash
ansible-playbook -i inventory.yml check-connection.yml
```

Trong ví dụ này, bộ lọc `default(22)` chỉ nhằm minh họa **mặc định của SSH**, không biểu diễn mặc định của tất cả connection plugin. Biến `inventory_hostname` luôn đại diện cho tên logic đã chọn; `ansible_host` chỉ ra địa chỉ mà Ansible cố gắng kết nối nếu được khai báo.

## 6. Cấu hình xác thực và nâng quyền đi kèm

Ba biến chính chưa đủ nếu máy đích yêu cầu khóa SSH, mật khẩu hoặc nâng quyền.

| Tình huống | Cấu hình hoặc cách làm | Lưu ý |
| --- | --- | --- |
| Đăng nhập bằng khóa mặc định đã nạp vào SSH agent | Giữ `ansible_user`; SSH chọn khóa theo cấu hình | Phù hợp khi tổ chức đã quản lý khóa/agent |
| Chọn file khóa riêng cho host | `ansible_ssh_private_key_file` | File khóa nằm **trên máy điều khiển / môi trường chạy job** |
| Cần nhập mật khẩu SSH tương tác | `--ask-pass` hoặc `-k` | Hữu ích khi thực hành; không nhúng mật khẩu vào nguồn |
| Cần mật khẩu nâng quyền | `--ask-become-pass` hoặc `-K` | Khác với mật khẩu đăng nhập SSH |
| Chạy task với quyền cao hơn | `become: true`, `become_user` | Không thay đổi username dùng cho kết nối đầu tiên |
| Lưu bí mật dùng lại trong automation | Ansible Vault hoặc kho credential được bảo vệ | Không commit mật khẩu ở dạng rõ vào Git |

Ví dụ thêm đường dẫn khóa:

```yaml
web01:
  ansible_host: 192.0.2.21
  ansible_user: deploy
  ansible_port: 2222
  ansible_ssh_private_key_file: ~/.ssh/id_ed25519
```

Khóa riêng không được đặt trong inventory dưới dạng chuỗi. Trong môi trường điều phối có container, đường dẫn khóa và cách cấp credential phải phù hợp với **execution environment thực sự chạy Ansible**; một đường dẫn có trên laptop chưa chắc tồn tại trong container.

Ngoài ra, SSH host key checking giúp ngăn kết nối nhầm hoặc bị giả mạo máy đích. Nên quản lý `known_hosts` và host keys hợp lệ thay vì vô hiệu hóa kiểm tra khóa máy chủ chỉ để xử lý lỗi kết nối.

## 7. Thứ tự ưu tiên: vì sao `-u` có thể không ghi đè `ansible_user`?

Ansible nhận tham số kết nối từ nhiều nguồn. Theo thứ tự ưu tiên **khái quát từ thấp đến cao** đối với thiết lập có thể khai báo theo nhiều cách:

1. Cấu hình trong `ansible.cfg` hoặc biến môi trường.
2. Tùy chọn dòng lệnh thông thường, ví dụ `-u`.
3. Từ khóa playbook như `remote_user`.
4. Biến Ansible như `ansible_user`, `ansible_host`, `ansible_port`.
5. Trong số các biến, giá trị truyền bằng `-e`/`--extra-vars` thường có ưu tiên cao nhất.

**Không nên hiểu mọi biến luôn có cùng độ ưu tiên:** trong nhóm biến Ansible còn có thứ tự riêng giữa `group_vars`, `host_vars`, biến play/task và `extra-vars`.

Ví dụ inventory có:

```yaml
all:
  hosts:
    web01:
      ansible_host: 192.0.2.21
      ansible_user: deploy
      ansible_port: 2222
```

Chạy:

```bash
ansible -i inventory.yml web01 -u admin -m ansible.builtin.ping
```

Ansible vẫn có thể kết nối bằng `deploy`, vì `ansible_user` là **biến kết nối** có ưu tiên cao hơn tùy chọn thông thường `-u admin`.

Khi thật sự cần ghi đè biến cho một lần chạy, có thể dùng:

```bash
ansible -i inventory.yml web01 \
  -e 'ansible_user=admin ansible_port=22' \
  -m ansible.builtin.ping
```

Lệnh trên phù hợp với shell Linux/macOS; trên PowerShell cần điều chỉnh cách nối dòng. Chỉ dùng kiểu ghi đè này khi đã biết `admin` có quyền đăng nhập và SSH thực sự lắng nghe ở cổng 22. Tránh truyền mật khẩu hay secret trong `-e` ở dạng rõ, vì có thể bị ghi vào lịch sử shell hoặc log tiến trình.

Với host và group trong cùng inventory, có thể nhớ quy tắc tổng quát: `all` → nhóm cha → nhóm con → host (host cụ thể thắng nhóm). Khi một host thuộc nhiều nhóm ngang cấp, cần xem đầy đủ quy tắc nhóm, thứ tự gộp và biến có độ ưu tiên cao hơn. Lệnh `ansible-inventory --host` giúp kiểm tra giá trị sau khi gộp inventory.

## 8. Trường hợp không dùng SSH thông thường

Ba biến `ansible_host`, `ansible_user` và `ansible_port` không chỉ phục vụ SSH; connection plugin quyết định cách sử dụng chúng.

| Loại máy / cách chạy | `ansible_connection` | Ý nghĩa cổng |
| --- | --- | --- |
| Linux/Unix thông thường qua OpenSSH | `ssh` | Thường mặc định 22, có thể thay bằng `ansible_port` |
| Windows qua WinRM | `winrm` | Phụ thuộc cấu hình WinRM, thường 5986 với HTTPS hoặc 5985 với HTTP |
| Thiết bị mạng qua SSH CLI | `ansible.netcommon.network_cli` | Phụ thuộc loại thiết bị, plugin và giao thức |
| Chạy trên chính máy điều khiển | `local` | Không thiết lập phiên SSH từ xa nên cổng SSH không có ý nghĩa tương tự |

Ví dụ khai báo kết nối WinRM:

```yaml
windows:
  hosts:
    win01:
      ansible_host: win01.internal.example
      ansible_connection: winrm
      ansible_user: automation-user
      ansible_port: 5986
      ansible_winrm_scheme: https
```

Đây chỉ là **các tham số kết nối minh họa**: để chạy WinRM thật, cần cấu hình listener HTTPS, chứng chỉ, cơ chế xác thực tương thích và các phụ thuộc Python cho connection plugin trên máy điều khiển. Windows dùng những module phù hợp như `ansible.windows.win_ping` thay cho `ansible.builtin.ping` của ví dụ Linux.

Với thiết bị mạng, plugin `network_cli` có thể yêu cầu collection, network OS và các biến bổ sung. Vì thế, đừng sao chép máy móc mặc định cổng SSH từ máy Linux sang mọi loại thiết bị.

## 9. Chẩn đoán khi kết nối thất bại

| Hiện tượng | Nguyên nhân thường gặp | Hướng kiểm tra |
| --- | --- | --- |
| `UNREACHABLE`, `Connection timed out` | IP/DNS sai, routing, ACL, firewall chặn cổng, server không phản hồi | In `ansible_host`/`ansible_port` hiệu lực; thử phân giải DNS và SSH từ control node; kiểm tra network/firewall |
| `Connection refused` | Đích có thể liên lạc nhưng không có dịch vụ lắng nghe ở cổng yêu cầu | Xác nhận SSH daemon đang chạy và cổng SSH đúng trên server |
| `Permission denied (publickey)` | Sai `ansible_user`, sai khóa, public key không có trong tài khoản đích, quyền file không phù hợp | Thử `ssh -i ... -p ... user@host`; kiểm tra khóa được cấp quyền |
| `Host key verification failed` | Host key chưa được tin cậy hoặc đã đổi | Xác minh danh tính máy chủ với quản trị viên và cập nhật `known_hosts` đúng cách |
| SSH thành công nhưng `ansible.builtin.ping` lỗi về Python | Thiếu Python tương thích trên đích hoặc chưa chọn đúng interpreter | Kiểm tra Python máy đích và cấu hình `ansible_python_interpreter` nếu cần |
| SSH thành công nhưng task yêu cầu root bị từ chối | Tài khoản kết nối chưa có quyền sudo, thiếu mật khẩu nâng quyền | Phân biệt `ansible_user` với `become_user`; kiểm tra `become` và chính sách sudo |
| `-u admin` nhưng log vẫn dùng `deploy` | `ansible_user` ở inventory/biến có ưu tiên cao hơn | Xem `ansible-inventory --host`, quy tắc ưu tiên; chỉ dùng `-e` khi có chủ đích |
| Playbook nhắm nhầm máy | Alias `inventory_hostname` khác địa chỉ của `ansible_host` hoặc gộp biến sai | Kiểm tra thông tin host được chọn, group và nguồn inventory |

Một trình tự chẩn đoán ít gây nhầm lẫn:

1. **Xem inventory hiệu lực** với `ansible-inventory -i inventory.yml --host web01`.
2. **Kiểm tra kết nối trực tiếp** đến đúng địa chỉ, cổng và tài khoản bằng SSH.
3. **Chạy module ping Ansible** để phân biệt lỗi xác thực/transport với lỗi chạy module.
4. **Xem chi tiết có kiểm soát** bằng `-vvv` và kiểm tra phiên bản/plugin, Python hoặc nâng quyền nếu cần.

Trong các môi trường có bastion/jump host, `ansible_host` vẫn là đích cuối; cấu hình đường đi có thể dùng SSH config hoặc `ansible_ssh_common_args`. Cần kiểm tra riêng kết nối tới bastion và kết nối từ bastion tới máy đích. Cổng của bastion và `ansible_port` của máy đích không nhất thiết giống nhau.

## 10. Bài tập vận dụng

Giả sử ba máy Linux có thông số:

| Máy logic | Địa chỉ SSH | Tài khoản | Cổng SSH |
| --- | --- | --- | --- |
| `api01` | `198.51.100.11` | `ops` | `2222` |
| `api02` | `198.51.100.12` | `ops` | `2222` |
| `db01` | `198.51.100.21` | `dba` | `22` |

**Yêu cầu:** định nghĩa hai nhóm `api` và `db`; sử dụng biến nhóm để giảm lặp; có thể kiểm tra thông số từng máy mà chưa chạy tác vụ trên server.

Một đáp án tham khảo:

```yaml
---
all:
  children:
    api:
      vars:
        ansible_user: ops
        ansible_port: 2222
      hosts:
        api01:
          ansible_host: 198.51.100.11
        api02:
          ansible_host: 198.51.100.12
    db:
      hosts:
        db01:
          ansible_host: 198.51.100.21
          ansible_user: dba
          ansible_port: 22
```

Kiểm tra:

```bash
ansible-inventory -i inventory.yml --graph
ansible-inventory -i inventory.yml --host api01
ansible-inventory -i inventory.yml --host db01
```

Sau khi có hạ tầng thật và credential phù hợp, mới kiểm tra kết nối bằng `ansible -i inventory.yml api -m ansible.builtin.ping`.

**Tự kiểm tra:**

1. Nếu `api01` có `ansible_port: 22` ở host, còn nhóm `api` đặt `2222`, Ansible dùng cổng nào?  
   **Đáp án:** 22, vì biến host ghi đè biến nhóm trong inventory.
2. Nếu tên inventory là `api01` nhưng `ansible_host: 198.51.100.11`, thông báo kết quả thường gắn với tên nào?  
   **Đáp án:** `api01`; địa chỉ 198.51.100.11 là đích kết nối.
3. Nếu user đăng nhập là `ops` và tác vụ cần sudo thành `root`, nên đặt biến nào?  
   **Đáp án:** `ansible_user: ops` để đăng nhập; `become: true` và `become_user: root` khi cần nâng quyền.
4. Nếu đổi `ansible_port` từ 22 thành 2222 nhưng kết nối thất bại, điều đầu tiên cần xác minh là gì?  
   **Đáp án:** SSH server thực sự lắng nghe cổng 2222 và mạng/firewall cho phép đường đi đến cổng đó.
5. Có thể dùng `-u root` để luôn ghi đè `ansible_user: ops` trong inventory không?  
   **Đáp án:** không; inventory connection variable có thể thắng tùy chọn CLI `-u`. Cần hiểu đúng thứ tự ưu tiên và xác minh cấu hình hiệu lực.

## Tài liệu tham khảo chính thức

- [How to build your inventory — Ansible Community Documentation](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_inventory.html): inventory aliases, `ansible_host`, biến host/group và định dạng YAML/INI.
- [Connection methods and details](https://docs.ansible.com/projects/ansible/latest/inventory_guide/connection_details.html): tài khoản từ xa, SSH key và các tùy chọn kết nối.
- [Connection plugins](https://docs.ansible.com/projects/ansible/latest/plugins/connection.html): `ansible_connection`, `ansible_host`, `ansible_user`, `ansible_port` và mặc định theo plugin.
- [Controlling how Ansible behaves: precedence rules](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html): ưu tiên giữa config, CLI, playbook keywords và variables.
- [Protecting sensitive data with Ansible vault](https://docs.ansible.com/projects/ansible/latest/vault_guide/index.html): quản lý thông tin bí mật trong automation.
