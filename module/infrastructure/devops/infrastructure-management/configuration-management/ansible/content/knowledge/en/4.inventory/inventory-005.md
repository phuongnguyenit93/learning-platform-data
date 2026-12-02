# Khai báo biến kết nối ở host hoặc group trong Ansible

## 1. Vì sao cần biến kết nối trong inventory?

Khi tự động hóa cấu hình bằng Ansible, playbook cho biết **cần làm gì**, còn inventory giúp xác định **làm trên máy nào và kết nối bằng cách nào**. Các máy trong cùng hệ thống thường khác địa chỉ, cổng SSH, tài khoản đăng nhập, phương thức nâng quyền hoặc loại kết nối. Nếu ghi các giá trị này lặp lại trong mọi playbook, việc đổi môi trường từ development sang staging hoặc production trở nên khó kiểm soát.

Ansible cho phép khai báo **biến kết nối (connection variables)** cho từng host hoặc nhóm host. Trong một lần chạy, Ansible tổng hợp các giá trị có hiệu lực với từng host và đưa chúng vào cơ chế kết nối, nâng quyền hoặc thực thi module. Cùng một playbook vì vậy có thể quản lý nhiều máy một cách nhất quán trong khi vẫn tôn trọng khác biệt về kết nối.

Sau bài học này, người học có thể:

- Phân biệt tên host trong inventory với địa chỉ kết nối thực tế.
- Chọn đúng vị trí đặt `ansible_host`, `ansible_user`, `ansible_port`, khóa SSH và biến nâng quyền.
- Tổ chức `group_vars/`, `host_vars/` để tái sử dụng cấu hình chung và ghi đè ngoại lệ của từng máy.
- Giải thích thứ tự ưu tiên biến khi một host thuộc nhiều group hoặc có giá trị được khai báo ở nhiều nơi.
- Xác minh biến đã được Ansible giải quyết, thử kết nối và chẩn đoán lỗi mà không tiết lộ thông tin nhạy cảm.

## 2. Khái niệm: host, group và biến kết nối

Giả sử inventory chứa:

```ini
[web]
web01
web02
```

`web01` và `web02` là **tên host trong inventory**. Chúng không bắt buộc là tên DNS có thể phân giải được. Nếu một host khai báo `ansible_host: 192.0.2.11`, Ansible dùng địa chỉ `192.0.2.11` khi tạo kết nối nhưng vẫn nhận diện host là `web01` khi chọn bằng pattern, sử dụng `host_vars` và hiển thị kết quả.

**Host variables** là các biến áp dụng cho một host cụ thể; **group variables** là các biến chung mà thành viên group được thừa hưởng. Group `all` chứa mọi host trong inventory; một host có thể thuộc nhiều group. Các biến được tổng hợp thành ngữ cảnh riêng cho từng host trước hoặc trong quá trình xử lý play và task.

```mermaid
flowchart TD
    I["Inventory: tên host và nhóm"]
    A["group_vars/all.yml: giá trị chung"]
    G["group_vars/web.yml: giá trị của nhóm web"]
    H["host_vars/web01.yml: ngoại lệ máy web01"]
    R["Biến đã giải quyết cho web01"]
    C["Connection plugin: SSH, WinRM, network_cli..."]
    M["Máy đích"]
    I --> R
    A --> R
    G --> R
    H --> R
    R --> C --> M
```

Với các biến ở cùng phạm vi inventory và không có nguồn ưu tiên cao hơn, **host variables được ưu tiên hơn group variables**, còn biến của group con thường được ưu tiên hơn group cha. Tuy nhiên, hệ thống ưu tiên biến của Ansible rộng hơn inventory: biến play, role, task và `--extra-vars` có thể làm giá trị cuối cùng khác dự kiến. Vì vậy, phải xem cả **phạm vi khai báo** lẫn **nguồn biến**.

## 3. Các biến kết nối thường dùng

| Biến | Chức năng | Ví dụ |
| --- | --- | --- |
| `ansible_host` | Địa chỉ hoặc tên DNS của máy cần kết nối, có thể khác tên host trong inventory. | `192.0.2.11`, `web.internal.example` |
| `ansible_user` | Tài khoản đăng nhập trên máy đích. | `deployer` |
| `ansible_port` | Cổng của kết nối đến máy đích, không phải cổng ứng dụng web. | `22`, `2222` |
| `ansible_connection` | Chọn connection plugin. Với Linux thông thường là `ssh`; các mục tiêu khác có thể dùng `winrm`, `local` hoặc plugin của thiết bị mạng. | `ssh` |
| `ansible_ssh_private_key_file` | Đường dẫn tệp khóa SSH riêng **trên control node**. | `~/.ssh/staging_ed25519` |
| `ansible_ssh_common_args` | Tham số bổ sung khi SSH, ví dụ đi qua jump host. | `-o ProxyJump=bastion.example` |
| `ansible_python_interpreter` | Interpreter Python dùng để chạy các module Python trên managed node khi áp dụng. | `/usr/bin/python3` |
| `ansible_become` | Yêu cầu thực hiện nâng quyền cho task, khi kết nối và cơ chế nâng quyền hỗ trợ. | `true` |
| `ansible_become_user` | Tài khoản đích sau khi nâng quyền. | `root` |
| `ansible_become_method` | Phương thức nâng quyền. | `sudo` |

**Hai lớp xác thực khác nhau:** `ansible_user` xác định **đăng nhập bằng ai**, còn `ansible_become_user` xác định **task chạy với quyền của ai** sau khi kết nối. Đặt `ansible_become: true` không tự cấp quyền sudo; máy đích vẫn phải cho phép nâng quyền phù hợp. Nếu một môi trường yêu cầu mật khẩu, các biến như `ansible_password` hoặc `ansible_become_password` là **bí mật**, cần được cấp an toàn thay vì viết thẳng trong inventory.

Biến `ansible_python_interpreter` chỉ định nơi chạy module Python trên máy đích; nó không tự cài đặt Python và không điều khiển interpreter đang chạy chương trình `ansible-playbook` trên control node.

## 4. Ví dụ hoàn chỉnh: nhóm web dùng SSH, một host có ngoại lệ

Ví dụ dưới đây dùng Linux và khóa SSH trên control node. Các địa chỉ trong dải `192.0.2.0/24` là địa chỉ **dành cho tài liệu**; cần thay bằng DNS/IP thật khi thực hành. Giả sử tài khoản và khóa SSH đã được cấp quyền, còn những host dùng `become` đã có chính sách sudo thích hợp.

Một dự án có thể tổ chức tệp như sau:

```text
ansible-project/
├── inventories/
│   └── staging/
│       ├── hosts.ini
│       ├── group_vars/
│       │   ├── all.yml
│       │   ├── web.yml
│       │   └── db.yml
│       └── host_vars/
│           ├── web01.yml
│           ├── web02.yml
│           └── db01.yml
└── site.yml
```

### 4.1. Khai báo thành viên của các group

**`inventories/staging/hosts.ini`**

```ini
[web]
web01
web02

[db]
db01
```

Inventory này chứa hai nhóm `web` và `db`. Tên host phải khớp đúng tên file trong `host_vars` để Ansible tự nạp biến tương ứng. Trong cấu trúc này, thư mục `group_vars` và `host_vars` đặt cạnh tệp inventory được chọn bằng `-i`, nên Ansible có thể tự phát hiện các tệp biến theo tên group và host.

### 4.2. Khai báo giá trị chung cho mọi host

**`inventories/staging/group_vars/all.yml`**

```yaml
---
ansible_connection: ssh
ansible_user: deployer
ansible_port: 22
ansible_ssh_private_key_file: "~/.ssh/staging_ed25519"
ansible_become: false
```

Các thiết lập chung được viết một lần. Đường dẫn khóa trong ví dụ dành cho control node kiểu Linux/macOS; cần chỉnh theo hệ điều hành, thư mục người dùng và cách cấp khóa thực tế. Không lưu **nội dung private key** trong tệp YAML hoặc Git.

### 4.3. Ghi đè theo chức năng của từng group

**`inventories/staging/group_vars/web.yml`**

```yaml
---
ansible_user: webdeploy
ansible_port: 2222
ansible_become: true
ansible_become_method: sudo
ansible_become_user: root
```

Cả `web01` và `web02` nhận tài khoản `webdeploy`, cổng `2222` và quyền nâng quyền từ group `web`, trừ khi có nguồn biến ưu tiên cao hơn. Những giá trị của `group_vars/all.yml` không bị ghi đè vẫn được sử dụng, chẳng hạn `ansible_connection: ssh` và đường dẫn khóa SSH.

**`inventories/staging/group_vars/db.yml`**

```yaml
---
ansible_user: dbops
```

Nhóm `db` sử dụng `dbops` nhưng vẫn nhận cổng `22` và `ansible_become: false` từ `all`.

### 4.4. Ghi ngoại lệ theo từng host

**`inventories/staging/host_vars/web01.yml`**

```yaml
---
ansible_host: 192.0.2.11
ansible_port: 22
```

**`inventories/staging/host_vars/web02.yml`**

```yaml
---
ansible_host: 192.0.2.12
```

**`inventories/staging/host_vars/db01.yml`**

```yaml
---
ansible_host: 192.0.2.21
```

Đối với `web01`, giá trị cổng `22` ở host ghi đè giá trị `2222` của group `web`. Đối với `web02`, không có khai báo cổng ở host nên giá trị `2222` được kế thừa từ group. `db01` nhận cổng `22` của group `all`.

| Host inventory | Địa chỉ dùng kết nối | User có hiệu lực | Cổng SSH | Become |
| --- | --- | --- | --- | --- |
| `web01` | `192.0.2.11` | `webdeploy` | `22` | `true`, sudo thành root |
| `web02` | `192.0.2.12` | `webdeploy` | `2222` | `true`, sudo thành root |
| `db01` | `192.0.2.21` | `dbops` | `22` | `false` |

**Đây là kết quả dự kiến của đúng ví dụ trên**, giả sử không có nguồn cấu hình/biến nào khác ghi đè các giá trị này. Cách kiểm chứng trên môi trường thật nằm ở phần tiếp theo.

## 5. Xác minh Ansible đang chọn giá trị nào

Từ thư mục gốc `ansible-project/`, trước tiên kiểm tra cấu trúc inventory:

```bash
ansible-inventory -i inventories/staging/hosts.ini --graph
ansible-inventory -i inventories/staging/hosts.ini --list
```

`--graph` giúp nhìn mối quan hệ group–host, còn `--list` hiển thị dữ liệu inventory đã giải quyết. Muốn tập trung vào từng host, dùng:

```bash
ansible-inventory -i inventories/staging/hosts.ini --host web01
ansible-inventory -i inventories/staging/hosts.ini --host web02
ansible-inventory -i inventories/staging/hosts.ini --host db01
```

Trong đầu ra của `web01`, cần thấy `ansible_host` là `192.0.2.11`, `ansible_user` là `webdeploy` và `ansible_port` là `22`. Với `web02`, cổng dự kiến là `2222`. Các giá trị đã nạp này giúp kiểm tra sự kết hợp giữa `all`, group và host **trước khi mở kết nối đến máy đích**.

**Lưu ý về bí mật:** `ansible-inventory --list` và `--host` có thể xuất các biến inventory, kể cả dữ liệu nhạy cảm nếu bạn đã nạp chúng. Chỉ chạy hoặc lưu output ở nơi được bảo vệ, không dán toàn bộ kết quả lên ticket hay hệ thống log công khai.

Tiếp theo, kiểm tra playbook chọn đúng host:

```bash
ansible-playbook -i inventories/staging/hosts.ini site.yml --list-hosts
```

Ví dụ `site.yml` tối giản để thấy sự phân chia host/group:

```yaml
---
- name: Kiểm tra thông tin kết nối của nhóm web
  hosts: web
  gather_facts: false
  tasks:
    - name: Hiển thị tên inventory, địa chỉ và cổng dự kiến
      ansible.builtin.debug:
        msg: >-
          {{ inventory_hostname }} ->
          {{ ansible_host | default(inventory_hostname) }}:
          {{ ansible_port | default(22) }}
          (user={{ ansible_user | default('không khai báo') }})
```

Task `debug` chỉ minh họa cách biến được cung cấp cho từng host; nó không chứng minh rằng SSH, khóa hoặc quyền sudo hợp lệ.

Sau khi đã thay địa chỉ minh họa bằng máy thật và cấu hình xác thực đúng, kiểm tra khả năng chạy module Python qua Ansible:

```bash
# Vô hiệu hóa become tạm thời cho riêng lượt thử đăng nhập SSH
ansible -i inventories/staging/hosts.ini web \
  -m ansible.builtin.ping -e ansible_become=false

# Thử thực thi bằng các quyền nâng cấp được khai báo cho nhóm web
ansible -i inventories/staging/hosts.ini web \
  -m ansible.builtin.command -a "id -un"
```

Lệnh `ansible.builtin.ping` là kiểm tra khả năng chạy module Ansible qua kết nối (thường cần Python trên Linux), **không phải ICMP ping**. Giá trị thêm bằng `-e` có mức ưu tiên biến rất cao, nên ở đây chỉ dùng để kiểm tra **kết nối SSH mà không nâng quyền**. Lệnh thứ hai dùng `ansible_become: true` của group `web` và dự kiến trả về `root` nếu sudo được phép. Không nên để giá trị kiểm tra `-e ansible_become=false` thành một phần của lệnh vận hành thật nếu tác vụ cần đặc quyền.

## 6. Các cách khai báo khác và lựa chọn phù hợp

Ngoài tệp `group_vars`/`host_vars`, Ansible cho phép khai báo biến ngay trong inventory INI:

```ini
[web]
web01 ansible_host=192.0.2.11 ansible_port=22
web02 ansible_host=192.0.2.12

[web:vars]
ansible_connection=ssh
ansible_user=webdeploy
ansible_port=2222
```

Đoạn này minh họa **một cách viết khác** để đạt hành vi host/group tương tự, không phải tệp nên đặt đồng thời với cấu trúc của phần 4. Với dự án nhỏ, cách viết trong inventory có thể đủ. Với nhiều host và group, tách riêng các tệp biến thường giúp review, tái sử dụng và kiểm tra thay đổi dễ hơn.

Một inventory cũng có thể khai báo bằng YAML:

```yaml
---
all:
  children:
    web:
      vars:
        ansible_user: webdeploy
        ansible_port: 2222
      hosts:
        web01:
          ansible_host: 192.0.2.11
          ansible_port: 22
        web02:
          ansible_host: 192.0.2.12
```

Trong cú pháp YAML, biến của group đặt dưới `vars`, các host đặt dưới `hosts`. Định dạng YAML phù hợp khi cấu trúc dữ liệu phức tạp và khi cần biểu diễn rõ kiểu boolean hoặc danh sách. Cần bảo đảm extension, cú pháp và inventory plugin phù hợp với cách Ansible đọc tệp.

**Quy tắc chọn nơi đặt biến:** dữ liệu dùng chung cho mọi host đặt ở `all`; một nhóm máy có cùng cấu hình kết nối đặt ở group; các ngoại lệ như cổng đặc biệt hoặc địa chỉ thực của từng host đặt ở `host_vars`. Tránh sao chép cùng một thông số vào hàng chục host nếu nó thực sự là thuộc tính chung của group.

## 7. Ưu tiên và xung đột khi host thuộc nhiều group

Khi một host thuộc nhiều group, cần phân biệt hai kiểu quan hệ:

1. **Cha–con:** group con có thể thừa hưởng biến group cha; với cùng tên biến ở lớp inventory, giá trị ở group con thường được ưu tiên.
2. **Các group ngang hàng:** nếu cả hai cùng đặt một tên biến, Ansible có quy tắc thứ tự hợp nhất theo tên group ở cùng mức và có tùy chọn `ansible_group_priority` để điều chỉnh thứ tự khi cần.

Ví dụ:

```ini
[production:children]
web

[web]
web01
```

Nếu `group_vars/production.yml` khai báo `ansible_user: deployer` còn `group_vars/web.yml` khai báo `ansible_user: webdeploy`, `web01` thường dùng `webdeploy` từ group con `web`. Giá trị riêng của `host_vars/web01.yml` sẽ tiếp tục được ưu tiên trong **cùng lớp các biến inventory/host**.

Đối với host nằm đồng thời trong hai group ngang hàng có giá trị xung đột, nên **tránh thiết kế mơ hồ**. Nếu cần `ansible_group_priority`, khai báo nó ở **nguồn inventory** vì Ansible cần thông tin đó trong quá trình tải và hợp nhất group; đặt nó trong `group_vars` không có tác dụng ở thời điểm này.

Ngoài quy tắc hợp nhất group, một số nguồn có thể có ưu tiên cao hơn, chẳng hạn:

- Biến trong play/task/role có thể ghi đè giá trị đến từ inventory tùy loại và mức ưu tiên.
- `--extra-vars` có mức ưu tiên rất cao; nếu truyền `-e ansible_user=other`, đây là một cách chủ ý ghi đè tài khoản đã khai báo trong inventory.
- **Connection variables là variables**: chẳng hạn `ansible_user` khai báo trong inventory có thể được ưu tiên hơn tùy chọn dòng lệnh `-u` khi Ansible giải quyết cấu hình.

Do đó, không thể suy ra “cứ giá trị viết sau là thắng” khi các biến đến từ nhiều nguồn. Muốn hiểu kết quả thực chạy, xem quy tắc [Variable precedence](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html#understanding-variable-precedence) và [general precedence](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html), sau đó xác minh ngữ cảnh của host.

## 8. Kết nối khác SSH: Windows, thiết bị mạng và localhost

Biến kết nối có thể dùng để phân biệt nhiều loại managed node mà không phải đổi toàn bộ cách tổ chức playbook.

**Ví dụ group máy Windows sử dụng WinRM qua HTTPS** (chỉ minh họa cấu hình, cần có WinRM, xác thực và collection tương ứng):

```yaml
---
# inventories/staging/group_vars/windows.yml
ansible_connection: winrm
ansible_port: 5986
ansible_winrm_scheme: https
ansible_winrm_transport: kerberos
```

Với Windows, thao tác kiểm tra kết nối thường sử dụng `ansible.windows.win_ping` khi đã cài collection phù hợp; không nên dùng `ansible.builtin.ping` theo cách dành cho Linux có Python. Các thiết lập như tài khoản, xác thực Kerberos và chứng chỉ phải phù hợp với môi trường cụ thể.

**Ví dụ thao tác trên control node:**

```ini
[local]
controller ansible_connection=local
```

`ansible_connection: local` khiến task dành cho host đó được thực thi cục bộ theo cơ chế local connection. Không nên áp dụng nhầm cho nhóm máy từ xa; nếu làm vậy playbook có thể thay đổi chính control node thay vì managed node dự kiến.

Với thiết bị mạng, connection plugin có thể là `ansible.netcommon.network_cli` hoặc `ansible.netcommon.httpapi`, thường đi kèm `ansible_network_os` và phụ thuộc collection của nền tảng. Thông số kết nối phải được xác nhận theo tài liệu của plugin/thiết bị, vì không phải mọi máy đều dùng SSH shell và Python như máy chủ Linux.

## 9. Bảo vệ tài khoản, khóa và mật khẩu

Inventory là một phần của cấu hình vận hành và thường được đưa vào Git, nên cần thiết kế cách quản lý secrets ngay khi tổ chức `host_vars` và `group_vars`:

- **Khóa SSH:** chỉ khai báo **đường dẫn** tới private key trên control node hoặc môi trường chạy; quyền truy cập khóa phải được cấp qua cơ chế an toàn. Không commit private key vào repository.
- **Mật khẩu đăng nhập/nâng quyền:** nếu cần `ansible_password` hoặc `ansible_become_password`, dùng Ansible Vault để mã hóa tệp/giá trị hoặc secret manager thích hợp; không đặt mật khẩu thô trong YAML, command line hoặc log CI.
- **Vault:** bảo vệ nội dung khi lưu trữ; mật khẩu giải mã phải được cấp riêng qua phương thức an toàn. Không nhầm Vault với cơ chế mã hóa toàn bộ output sau khi giải mã.
- **Log và debug:** tránh hiển thị các biến bí mật qua `debug` hoặc `ansible-inventory --list` trong môi trường chia sẻ; dùng `no_log: true` cho task xử lý bí mật khi phù hợp.
- **Phân tách môi trường:** tổ chức inventory cho staging/production và quyền truy cập khác nhau để giảm nguy cơ chọn nhầm host hoặc tài khoản.

Ví dụ tổ chức tệp biến nhạy cảm có thể là `group_vars/web/vault.yml` được mã hóa bằng `ansible-vault encrypt`, còn các giá trị công khai được giữ ở tệp biến thường. Tệp được mã hóa có thể được commit theo chính sách dự án, trong khi mật khẩu/key để giải mã phải được quản lý riêng.

## 10. Khắc phục lỗi theo từng bước

| Triệu chứng | Nguyên nhân cần kiểm tra | Bước xác minh |
| --- | --- | --- |
| `No hosts matched` | Sai tên group hoặc `--limit`, inventory rỗng/khác file. | `ansible-inventory --graph`, `ansible-playbook --list-hosts`. |
| Host cố kết nối đến `web01` thay vì IP | Thiếu hoặc chưa nạp `ansible_host` trong `host_vars/web01.yml`. | `ansible-inventory --host web01` và đường dẫn inventory. |
| `Connection refused` hoặc timeout | Sai `ansible_port`, IP, firewall, SSH daemon hoặc jump host. | Đọc biến có hiệu lực; xác minh kết nối mạng với máy thật. |
| `Permission denied (publickey)` | Sai `ansible_user`, private key, đường dẫn khóa hoặc quyền tài khoản. | Đối chiếu `ansible_user`, `ansible_ssh_private_key_file` và cấu hình SSH. |
| `Missing sudo password` | Group bật `ansible_become` nhưng host chưa có quyền/nguồn xác thực phù hợp. | Kiểm tra sudo, become method và cách cấp credential. |
| `Python interpreter not found` | Sai đường dẫn interpreter hoặc chưa cài Python trên máy đích. | Kiểm tra `ansible_python_interpreter`, baseline OS và loại module. |
| Host dùng giá trị từ group không mong đợi | Host thuộc nhiều group; có `host_vars` hoặc nguồn biến ưu tiên cao hơn. | Xem cấu trúc group, nguồn biến và `--extra-vars`. |
| Task chạy ngay trên controller | `ansible_connection: local` hoặc task có `delegate_to`. | Xác minh connection plugin, cấu hình play và nơi task thực thi. |

Có thể dùng `-vvv` cho lệnh thử trong môi trường được kiểm soát để thấy thêm chi tiết plugin kết nối. Tuy nhiên output verbose có thể chứa thông tin nhạy cảm; cần xem nơi lưu và chia sẻ log trước khi bật. Nếu lỗi chỉ xảy ra ở một máy, hãy đối chiếu **biến có hiệu lực của host đó** với host đang chạy tốt để tìm ra khác biệt về cổng, địa chỉ, user hoặc quyền.

## 11. Bài tập tự kiểm tra

**Bài 1 — Dự đoán kết quả.** Giả sử `group_vars/all.yml` khai báo `ansible_port: 22`, `group_vars/web.yml` khai báo `ansible_port: 2222`, và `host_vars/web01.yml` khai báo `ansible_port: 2200`. Hai host `web01`, `web02` đều thuộc `web`. Hãy xác định cổng của từng host khi không có nguồn ưu tiên cao hơn.

**Bài 2 — Tìm lỗi.** Inventory có host `web-prod-01` nhưng tệp biến đặt tên `host_vars/web01.yml`. Vì sao `ansible_host` có thể không xuất hiện ở host mong đợi? Cần sửa tên tệp hoặc alias inventory thế nào?

**Bài 3 — Kết nối và nâng quyền.** Một host SSH thành công bằng tài khoản `deployer` nhưng task cài gói báo lỗi sudo. Những biến nào và những điều kiện thực tế trên managed node cần kiểm tra?

**Bài 4 — Bảo mật.** Nếu `group_vars/web.yml` chứa `ansible_become_password` dưới dạng văn bản thuần, cách tổ chức nào giúp vẫn tự động hóa được mà không để mật khẩu lộ trong Git?

**Bài 5 — Xác minh.** Viết hai lệnh: một lệnh xem group/host của staging, một lệnh xem tất cả biến inventory đã giải quyết cho riêng `web02`. Giải thích vì sao cần thận trọng khi lưu output.

**Gợi ý đáp án:** (1) `web01` dùng `2200`, `web02` dùng `2222`. (2) Tệp trong `host_vars` phải khớp đúng inventory hostname `web-prod-01`, trừ khi sử dụng một cơ chế nạp biến khác chủ ý. (3) Xem `ansible_become`, `ansible_become_user`, `ansible_become_method`, nguồn mật khẩu nếu cần, quyền sudo của tài khoản. (4) Dùng Vault hoặc secret manager; quản lý riêng khóa/mật khẩu giải mã và tránh log bí mật. (5) `ansible-inventory -i inventories/staging/hosts.ini --graph` và `ansible-inventory -i inventories/staging/hosts.ini --host web02`; kết quả có thể chứa biến nhạy cảm.

## Tài liệu tham khảo

- [Ansible — How to build your inventory](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_inventory.html)
- [Ansible — Connecting to remote hosts](https://docs.ansible.com/projects/ansible/latest/inventory_guide/connection_details.html)
- [Ansible — Using variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html)
- [Ansible — Controlling how Ansible behaves: precedence rules](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html)
- [Ansible — Privilege escalation](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_privilege_escalation.html)
- [Ansible — Protecting sensitive data with Vault](https://docs.ansible.com/projects/ansible/latest/vault_guide/index.html)
