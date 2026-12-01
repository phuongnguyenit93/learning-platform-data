# Viết inventory tĩnh bằng YAML hoặc INI trong Ansible

Trong Ansible, **inventory** là nơi xác định *máy nào* sẽ được quản lý, *máy thuộc nhóm nào* và những biến kết nối hoặc cấu hình nào gắn với từng máy, nhóm. Một playbook có thể mô tả việc cài đặt ứng dụng rất chính xác, nhưng nếu inventory chọn sai máy thì kết quả vẫn có thể tác động sai môi trường.

Bài này thuộc chương **Inventory** của module tự động hóa cấu hình hạ tầng bằng Ansible. Mục tiêu là tự viết được **inventory tĩnh** (*static inventory*) bằng **INI** hoặc **YAML**, hiểu cách khai báo host, group, group con và biến, rồi kiểm tra chính xác danh sách máy trước khi chạy playbook. Kiến thức này là nền tảng để kết hợp inventory với kết nối SSH, playbook, module, biến Jinja2, roles, collections và Ansible Vault khi quản trị nhiều máy nhất quán.

## 1. Inventory tĩnh là gì và khi nào nên dùng?

Inventory tĩnh là danh sách các máy hoặc nhóm máy được khai báo trong tệp do người quản trị duy trì. Thông thường danh sách này ít thay đổi hoặc được cập nhật có chủ đích thông qua Git.

Ví dụ, một dự án có ba máy:

| Tên trong inventory | Địa chỉ kết nối | Nhóm | Vai trò |
| --- | --- | --- | --- |
| `web01` | `192.0.2.11` | `webservers` | Máy web thứ nhất |
| `web02` | `192.0.2.12` | `webservers` | Máy web thứ hai |
| `db01` | `192.0.2.21` | `dbservers` | Máy cơ sở dữ liệu |

Các địa chỉ thuộc dải `192.0.2.0/24` chỉ dành cho ví dụ tài liệu; cần thay bằng địa chỉ thật của môi trường do bạn quản lý.

Với danh sách trên, bạn có thể yêu cầu Ansible:

- Chạy task trên cả ba máy bằng mẫu host `all`.
- Chỉ cập nhật máy web bằng mẫu `webservers`.
- Chỉ chọn `web01` để thử một thay đổi trước khi triển khai rộng.
- Áp dụng biến chung cho mọi máy và biến riêng cho từng nhóm hoặc từng host.

Inventory trả lời câu hỏi **“thực thi ở đâu và với thông tin nào?”**. Playbook trả lời **“thực thi những công việc gì?”**. Inventory không tự cài phần mềm, không tự kiểm tra kết nối và cũng không tạo ra máy chủ.

Inventory tĩnh phù hợp với lab, hệ thống on-premises, nhóm máy ít biến động hoặc danh sách endpoint được quản lý bằng quy trình rõ ràng. Khi máy được tạo/hủy liên tục trên cloud hay hệ thống điều phối, có thể cân nhắc *dynamic inventory* và inventory plugin; đó là cơ chế khác với tệp tĩnh đang học.

## 2. Các khái niệm cần biết trước khi viết file

### Host: tên định danh của máy

Một **host** là một mục tiêu trong inventory. Host có thể khai báo bằng tên DNS:

```ini
[webservers]
web01.example.net
web02.example.net
```

Hoặc bằng **alias** ổn định và một địa chỉ kết nối thực tế:

```ini
[webservers]
web01 ansible_host=192.0.2.11
web02 ansible_host=192.0.2.12
```

`web01` là `inventory_hostname`, tên được dùng trong host pattern, log và các biến liên quan. `ansible_host` cho biết địa chỉ đích mà connection plugin sẽ dùng để kết nối. Hai giá trị không bắt buộc giống nhau.

### Group: tập hợp host theo chức năng hoặc môi trường

**Group** giúp áp dụng cùng playbook hoặc biến cho nhiều host. Một máy có thể thuộc **nhiều group** cùng lúc, chẳng hạn `webservers` và `staging`. Các group được dùng để tổ chức phạm vi triển khai; chúng không tự tạo ra sự cách ly mạng hay bảo mật.

Ansible có hai group đặc biệt:

- `all`: chứa tất cả các host có trong inventory.
- `ungrouped`: chứa các host không được đặt trong group do người dùng định nghĩa.

Bạn thường không cần khai báo thủ công `ungrouped`; Ansible sẽ tự xác định.

### Biến host và biến group

**Host variables** (*host vars*) gắn với một máy, ví dụ `ansible_host` hoặc `ansible_user`. **Group variables** (*group vars*) gắn với một nhóm, ví dụ `app_env`, `http_port` hoặc giá trị kết nối chung.

Các biến kết nối hay gặp:

| Biến | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `ansible_host` | DNS/IP đích thực sự cần kết nối | `192.0.2.11` |
| `ansible_user` | Tài khoản đăng nhập trên máy đích | `deploy` |
| `ansible_port` | Cổng kết nối (SSH thường là 22) | `22` |
| `ansible_connection` | Loại connection plugin | `ssh`, `local` |
| `ansible_ssh_private_key_file` | Đường dẫn khóa SSH ở control node | `~/.ssh/ansible_deploy` |

Nên sử dụng tài khoản có quyền tối thiểu phù hợp; khi task cần quyền quản trị, dùng `become` theo yêu cầu. Không đưa mật khẩu hoặc private key dạng văn bản thuần vào inventory được commit lên Git.

## 3. Viết inventory tĩnh bằng INI

INI dễ đọc với danh sách máy nhỏ. Tạo tệp `inventories/dev/hosts.ini`:

```ini
[webservers]
web01 ansible_host=192.0.2.11
web02 ansible_host=192.0.2.12

[dbservers]
db01 ansible_host=192.0.2.21 ansible_user=dbadmin

[webservers:vars]
app_env=dev
http_port=8080

[all:vars]
ansible_user=deploy
ansible_port=22
```

Giải thích:

1. `[webservers]` khai báo group hai máy web. Mỗi dòng tiếp theo khai báo một host cùng biến gắn với host đó.
2. `[dbservers]` khai báo group cơ sở dữ liệu. Host `db01` có `ansible_user=dbadmin` nên có thể dùng tài khoản khác với mặc định chung.
3. `[webservers:vars]` đặt biến cho tất cả host thuộc `webservers`. `app_env=dev` và `http_port=8080` là các biến do dự án đặt, không phải từ khóa đặc biệt của Ansible.
4. `[all:vars]` đặt biến mặc định cho mọi host; trong ví dụ này là tài khoản `deploy` và cổng kết nối 22.

Nếu `web01` không có giá trị riêng cho `ansible_user` thì nó nhận `deploy` từ `all`. Host `db01` có giá trị riêng `dbadmin` nên thông thường biến host đó được ưu tiên hơn biến group `all`. Nên để ý các nguồn khác như `host_vars`, biến playbook và tùy chọn chạy vì chúng có thể tiếp tục ảnh hưởng giá trị cuối cùng.

### INI có hai cách khai báo biến và cách diễn giải khác nhau

Trong inventory INI, **biến viết trên dòng host** có thể được parser diễn giải bằng cú pháp literal của Python. Ví dụ:

```ini
[webservers]
web01 ansible_host=192.0.2.11 max_connections=100 enabled=True
```

`max_connections=100` thường thành số nguyên, `enabled=True` thường thành boolean. Ngược lại, các giá trị đặt trong section `:vars` được coi là **chuỗi**:

```ini
[webservers:vars]
max_connections=100
enabled=True
```

Ở đây hai giá trị trên được đọc dưới dạng chuỗi. Sự khác nhau này có thể tạo lỗi khi đem biến đi so sánh, tính toán hoặc dùng trong template Jinja2. Nếu cần kiểm soát kiểu dữ liệu rõ ràng, **ưu tiên inventory YAML** hoặc chuyển đổi kiểu có chủ đích, chẳng hạn `http_port | int` khi thực sự cần số nguyên.

Không nên phụ thuộc vào một chuỗi như `False` trong `:vars` để đại diện boolean; chuỗi không rỗng có thể được coi là đúng ở các ngữ cảnh kiểm tra truthiness. Hãy dùng kiểu YAML chuẩn hoặc chuyển đổi phù hợp.

### Cú pháp rút gọn khi có nhiều host tuần tự

INI inventory hỗ trợ host range để giảm lặp lại:

```ini
[workers]
worker[01:05].example.net
```

Ansible mở rộng biểu thức này thành năm host từ `worker01.example.net` đến `worker05.example.net`. Cách viết hữu ích khi DNS đã theo quy luật cố định. Không dùng range nếu danh sách host thực tế có khoảng trống hoặc nếu mỗi host cần alias hay thông tin kết nối riêng.

## 4. Viết inventory tĩnh bằng YAML

YAML thể hiện rõ cấu trúc lồng nhau, kiểu dữ liệu và các nhóm con. Tạo tệp `inventories/dev/hosts.yml`:

```yaml
all:
  vars:
    ansible_user: deploy
    ansible_port: 22
  children:
    webservers:
      vars:
        app_env: dev
        http_port: 8080
      hosts:
        web01:
          ansible_host: 192.0.2.11
        web02:
          ansible_host: 192.0.2.12
    dbservers:
      hosts:
        db01:
          ansible_host: 192.0.2.21
          ansible_user: dbadmin
```

Hai ví dụ INI và YAML ở các phần 3–4 mô tả **cùng ba host, group và giá trị nghiệp vụ**, nhưng cần chú ý kiểu dữ liệu: YAML diễn giải `8080` là số nguyên, còn giá trị `http_port=8080` trong `[webservers:vars]` của INI là chuỗi. Vì vậy, chúng tương đương về ý nghĩa triển khai dự kiến nhưng chưa chắc hoàn toàn giống nhau về kiểu dữ liệu sau khi parse.

Trong cấu trúc YAML:

- `all` là gốc của inventory.
- `vars` bên dưới `all` chứa biến chung của mọi host.
- `children` khai báo các group con của `all`.
- `webservers` và `dbservers` là tên group.
- `hosts` của mỗi group chứa tên host và các biến dành riêng cho host.
- `vars` của `webservers` chỉ áp dụng cho các host thuộc group web.

Nếu một host chưa có biến nào, dùng đối tượng rỗng để làm rõ ý định:

```yaml
all:
  hosts:
    localhost:
      ansible_connection: local
    node01: {}
```

**Lưu ý về YAML:** dùng khoảng trắng thay cho tab để thụt lề; giữ đúng cấp `children`, `hosts` và `vars`. Một khóa sai mức lồng nhau có thể khiến Ansible bỏ sót host hoặc hiểu nhầm biến. Những tên file `.yml` và `.yaml` đều thường được dùng cho inventory YAML; đừng gắn đuôi `.yml` cho nội dung thực chất là INI.

### Những lỗi YAML rất dễ gặp

**Sai: thiếu lớp `hosts` dưới group**

```yaml
all:
  children:
    webservers:
      web01:
        ansible_host: 192.0.2.11
```

**Đúng: host đặt dưới `hosts`**

```yaml
all:
  children:
    webservers:
      hosts:
        web01:
          ansible_host: 192.0.2.11
```

Một lỗi khác là viết lẫn kiểu dữ liệu hoặc biến thành chuỗi vô ý:

```yaml
webservers:
  vars:
    http_port: "8080"  # chuỗi
    enabled: "false"   # chuỗi, không phải boolean
```

Khi bạn cần số và boolean, nên khai báo:

```yaml
webservers:
  vars:
    http_port: 8080
    enabled: false
```

Hai đoạn vừa rồi chỉ minh họa phần nội dung của **một group**; muốn dùng làm inventory hoàn chỉnh, phải đặt group dưới `all.children` hoặc một cấu trúc group YAML hợp lệ khác.

## 5. Tạo group cha, group con và dùng host nhiều nhóm

Nhóm có thể lồng nhau. Ví dụ, dự án có group cha `application`, bao gồm nhóm máy web và nhóm cơ sở dữ liệu:

**INI:**

```ini
[webservers]
web01 ansible_host=192.0.2.11
web02 ansible_host=192.0.2.12

[dbservers]
db01 ansible_host=192.0.2.21

[application:children]
webservers
dbservers

[application:vars]
managed_by=ansible
```

**YAML:**

```yaml
all:
  children:
    application:
      vars:
        managed_by: ansible
      children:
        webservers:
          hosts:
            web01:
              ansible_host: 192.0.2.11
            web02:
              ansible_host: 192.0.2.12
        dbservers:
          hosts:
            db01:
              ansible_host: 192.0.2.21
```

Kết quả logic:

```text
all
└── application
    ├── webservers
    │   ├── web01
    │   └── web02
    └── dbservers
        └── db01
```

Biến `managed_by` của `application` được các host thuộc các group con kế thừa, trừ khi nguồn biến có độ ưu tiên cao hơn ghi đè. Group cha hữu ích để chia sẻ cấu hình liên quan đến một ứng dụng hoặc một môi trường.

**Một host có thể nằm trong nhiều group**. Ví dụ:

```ini
[webservers]
web01
web02

[monitoring_targets]
web01
db01
```

`web01` là một host duy nhất thuộc cả `webservers` và `monitoring_targets`. Nếu hai group cùng cấp cùng đặt một biến với giá trị khác nhau, kết quả phụ thuộc quy tắc độ ưu tiên và thứ tự xử lý của Ansible. Tránh tạo biến trùng tên mâu thuẫn nếu không có chủ đích; với giá trị riêng cho một máy, đặt ở host vars.

### Biến nên đặt ở đâu?

| Nhu cầu | Nơi đặt gợi ý |
| --- | --- |
| Chung cho tất cả máy | `all:vars` hoặc `group_vars/all.yml` |
| Chung cho nhóm máy web | `webservers:vars` hoặc `group_vars/webservers.yml` |
| Riêng cho một máy | Inline dưới host hoặc `host_vars/web01.yml` |
| Cùng cấu hình cho nhóm con | Group cha chứa nhóm con |
| Giá trị theo môi trường triển khai | Inventory và `group_vars` của từng môi trường |
| Mật khẩu hoặc token | File biến mã hóa bằng Ansible Vault hoặc hệ thống quản lý secret |

Inventory có thể **gắn biến trực tiếp trong cùng file** như các ví dụ trên. Khi số lượng biến tăng lên, tách ra `group_vars` và `host_vars` sẽ dễ bảo trì hơn. Cần giữ cách bố trí nhất quán với cách Ansible tải biến theo inventory hoặc playbook, tránh cùng một biến được khai báo ở nhiều nơi mà không rõ mục đích.

## 6. Chọn đúng inventory khi chạy lệnh

Giả sử cấu trúc dự án như sau:

```text
ansible-project/
├── ansible.cfg
├── inventories/
│   ├── dev/
│   │   ├── hosts.ini
│   │   └── hosts.yml
│   └── prod/
│       └── hosts.yml
└── playbooks/
    └── site.yml
```

Hai tệp `hosts.ini` và `hosts.yml` trong `dev` chỉ là **hai cách viết tương đương để thực hành**. Khi chạy, hãy chỉ định **một tệp** để tránh nạp trùng nguồn inventory. Với dự án thật, nên chọn một định dạng chính và dùng nó nhất quán.

Truyền đường dẫn cụ thể bằng `-i`:

```bash
ansible-inventory -i inventories/dev/hosts.ini --graph
ansible-inventory -i inventories/dev/hosts.yml --graph
```

Nếu `ansible.cfg` của dự án có:

```ini
[defaults]
inventory = ./inventories/dev/hosts.yml
```

thì Ansible có thể dùng inventory phát triển mặc định khi bạn không truyền `-i`, miễn là nó thực sự nạp đúng `ansible.cfg`. Dùng `ansible --version` để xem đường dẫn cấu hình đang hoạt động và `ansible-config dump --only-changed` để đối chiếu các thiết lập hiệu lực.

**Quy tắc an toàn:** với môi trường production, chỉ định rõ đường dẫn inventory và phạm vi host, chẳng hạn:

```bash
ansible-inventory -i inventories/prod/hosts.yml --graph
ansible-playbook -i inventories/prod/hosts.yml playbooks/site.yml --limit webservers --check --diff
```

`--check` giúp dự đoán thay đổi ở các module có hỗ trợ, `--diff` giúp xem chênh lệch khi module hỗ trợ; không phải một bảo đảm rằng chạy thật sẽ thành công. Nếu cấu hình có bí mật, tránh để chế độ diff làm lộ thông tin trong console hoặc log CI.

### Nhận biết host pattern

Host pattern xác định tập host mà Ansible sẽ chọn trong inventory:

| Host pattern | Ý nghĩa |
| --- | --- |
| `all` | Tất cả host |
| `webservers` | Tất cả host trong group `webservers` |
| `web01` | Chỉ host có tên `web01` |
| `webservers:dbservers` | Hợp của hai group |
| `webservers:&staging` | Các host vừa thuộc `webservers` vừa thuộc `staging` |
| `webservers:!maintenance` | Host của `webservers` nhưng không thuộc `maintenance` |

Các mẫu có dấu `:`, `&`, `!` nên được đặt trong dấu nháy khi truyền cho shell. Nếu một group trong ví dụ chưa được khai báo, pattern liên quan sẽ không tìm thấy host; bạn cần bổ sung group tương ứng trước khi sử dụng.

**`hosts:` trong playbook cũng dùng host pattern**, còn `--limit` thu hẹp tập host được phép chạy khi invocation diễn ra. Một lỗi thường gặp là playbook có `hosts: all` và inventory mặc định trỏ sang production; do đó phải xác nhận cả file inventory lẫn giá trị `--limit` khi triển khai.

## 7. Kiểm tra inventory trước khi kết nối thật

Sau khi tạo file, ưu tiên bước **đọc và kiểm tra cấu trúc mà không SSH tới host**.

### Kiểm tra cây group

```bash
ansible-inventory -i inventories/dev/hosts.yml --graph
```

Với ví dụ ở phần 4, output sẽ biểu thị các group `all`, `webservers`, `dbservers` và các host tương ứng. Định dạng trình bày có thể thay đổi theo phiên bản Ansible.

### Xem toàn bộ inventory sau khi parse

```bash
ansible-inventory -i inventories/dev/hosts.yml --list
```

Lệnh xuất cấu trúc inventory (thường dạng JSON) để bạn kiểm tra host, group và biến có được đọc đúng hay không.

### Xem biến đã tổng hợp của một host

```bash
ansible-inventory -i inventories/dev/hosts.yml --host web01
```

Bạn có thể tìm `ansible_host`, `ansible_user`, `ansible_port`, `app_env` và `http_port`. Đây là cách phát hiện host nhận nhầm biến của group khác hoặc sai kiểu dữ liệu.

### Xem trước tập host phù hợp

```bash
ansible -i inventories/dev/hosts.yml webservers --list-hosts
ansible -i inventories/dev/hosts.yml web01 --list-hosts
```

`--list-hosts` giúp kiểm tra phạm vi, **không thực thi module trên host**. Khi đã xác minh inventory và sẵn sàng thử kết nối SSH, có thể chạy:

```bash
ansible -i inventories/dev/hosts.yml webservers -m ansible.builtin.ping
```

`ansible.builtin.ping` là **module kiểm tra việc Ansible kết nối và chạy Python trên máy đích**, không phải lệnh ICMP `ping`. Kết nối SSH, thông tin xác thực và Python trên máy đích phải hoạt động; một inventory hợp lệ chưa đủ để bảo đảm tác vụ này thành công.

## 8. Sử dụng biến inventory trong playbook và Jinja2

Inventory không chỉ xác định tập host; các biến có thể được tham chiếu trong playbook hoặc template Jinja2.

Ví dụ `playbooks/show-inventory.yml`:

```yaml
---
- name: Xem thông tin host lấy từ inventory
  hosts: webservers
  gather_facts: false
  tasks:
    - name: In các giá trị được chọn
      ansible.builtin.debug:
        msg:
          - "Tên inventory: {{ inventory_hostname }}"
          - "Địa chỉ kết nối: {{ ansible_host | default(inventory_hostname) }}"
          - "Môi trường: {{ app_env | default('unspecified') }}"
          - "Cổng HTTP: {{ http_port | int }}"
```

Chạy:

```bash
ansible-playbook -i inventories/dev/hosts.yml playbooks/show-inventory.yml
```

Task `debug` minh họa cách Ansible kết hợp dữ liệu inventory với biểu thức Jinja2. `gather_facts: false` tránh thu thập facts từ host trước khi chạy ví dụ. `inventory_hostname` luôn là tên được định nghĩa trong inventory; địa chỉ kết nối có thể khác thông qua `ansible_host`.

Bộ lọc `| int` ở biến `http_port` giúp xử lý cả trường hợp INI khai báo chuỗi và YAML khai báo số. Khi đưa các biến kết nối vào playbook thật, nên kiểm soát rõ ràng kiểu dữ liệu và giới hạn giá trị để tránh tạo cấu hình sai.

Nếu biến tồn tại ở nhiều nguồn, giá trị playbook nhìn thấy là kết quả sau quy tắc tổng hợp và ưu tiên biến của Ansible. **Không nên suy ra rằng một biến ở `ansible.cfg` luôn thắng inventory:** những biến kết nối như `ansible_user` có thể ưu tiên hơn thiết lập cùng mục đích ở lớp cấu hình.

## 9. Quy tắc đặt tên, bảo mật và quản lý nhiều môi trường

### Đặt tên ổn định

Chọn một quy tắc tên host và group dễ hiểu: `web01`, `db01`, `webservers`, `dbservers`, `staging`, `production`. Với group, nên ưu tiên chữ cái, số và dấu gạch dưới để tránh nhầm lẫn khi dùng `groups` trong Jinja2. Tránh thay đổi tên inventory vô cớ vì `inventory_hostname` có thể được dùng trong template, log và cơ chế nhắm mục tiêu.

### Tách inventory theo môi trường

Nếu công ty có dev, staging, production, một bố cục dễ kiểm soát là:

```text
inventories/
├── dev/
│   ├── hosts.yml
│   └── group_vars/
│       └── all.yml
├── staging/
│   ├── hosts.yml
│   └── group_vars/
│       └── all.yml
└── prod/
    ├── hosts.yml
    └── group_vars/
        └── all.yml
```

Các playbook/roles có thể dùng chung nhưng inventory và biến theo môi trường phải được chọn có chủ đích. Thao tác trực tiếp lên production nên có bước `ansible-inventory --graph` và `--list-hosts` để xác minh đích.

### Dùng Vault đúng mục đích

Inventory thường lưu metadata không nhạy cảm như host, group, port và tên tài khoản. Đối với mật khẩu hoặc token, dùng Ansible Vault để mã hóa file biến khi lưu trữ hoặc hệ thống secret được tổ chức phê duyệt. Không ghi private key SSH trong nội dung inventory; nếu cần, chỉ tham chiếu **đường dẫn** đến khóa được cấp quyền phù hợp trên control node.

Ansible Vault mã hóa **dữ liệu lưu trên đĩa**, không tự động ngăn secret xuất hiện trong log hoặc output task. Khi dùng biến nhạy cảm trong playbook, áp dụng `no_log: true` ở những task cần bảo vệ kết quả và tránh hiển thị diff chứa bí mật.

### Phân biệt nguồn inventory với thực tế kết nối

Một host được khai báo trong file không có nghĩa là nó còn hoạt động. Với inventory tĩnh, đội vận hành phải cập nhật tệp khi IP đổi, hostname đổi hoặc máy bị loại bỏ. Dùng Git để review mọi thay đổi inventory; ưu tiên sửa từ nguồn chuẩn và triển khai có kiểm soát thay vì mỗi thành viên duy trì một bản danh sách riêng.

## 10. Những lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xác minh |
| --- | --- | --- |
| Ansible báo không có host phù hợp | Sai tên group/host hoặc dùng sai `-i` | Chạy `ansible-inventory --graph` và `--list-hosts` |
| YAML không nhận group/host | Thụt lề sai, thiếu `children`/`hosts`, dùng tab | Kiểm tra cấu trúc và chạy `ansible-inventory --list` |
| INI báo lỗi khi parse | Sai tên section `:vars`/`:children` hoặc khai báo host sai nhóm | Xem output parse, so lại cú pháp INI |
| Host có tên đúng nhưng SSH tới IP sai | Chưa khai báo hoặc khai báo nhầm `ansible_host` | Chạy `ansible-inventory --host <host>` |
| Host dùng sai tài khoản | `ansible_user` bị ghi đè bởi biến host/group hoặc nguồn khác | Xem biến đã tổng hợp và các tùy chọn kết nối |
| Boolean/số hoạt động khác nhau giữa INI và YAML | INI `:vars` đọc giá trị dưới dạng chuỗi | Xem `--host`, chuyển đổi kiểu có chủ đích |
| Máy có mặt ở nhiều nhóm, biến bị thay giá trị | Xung đột group vars hoặc thứ tự ưu tiên | Xem `--host`, chuyển biến riêng về host vars |
| Chạy nhầm production | Inventory mặc định hoặc đường dẫn `-i` không đúng | Kiểm tra `ansible --version`, `ansible-config dump`, `--graph` và `--list-hosts` |
| `ansible.builtin.ping` thất bại nhưng `--graph` đúng | Sai SSH, quyền truy cập, key hoặc Python trên host | Kiểm tra kết nối và thông tin xác thực độc lập với cấu trúc inventory |

Cần phân biệt **lỗi parse inventory** (Ansible không đọc đúng danh sách host) với **lỗi kết nối** (đã đọc đúng danh sách nhưng không thể truy cập máy). Hai lỗi này cần hướng điều tra khác nhau.

## 11. Bài thực hành và câu hỏi tự kiểm tra

### Bài thực hành

1. Tạo `inventories/lab/hosts.ini` gồm một nhóm `webservers` với hai host và một nhóm `dbservers` với một host. Dùng địa chỉ máy thật bạn quản lý, không dùng IP ví dụ.
2. Tạo `inventories/lab/hosts.yml` có cùng danh sách host, tên group, `ansible_user` và `ansible_port`.
3. Chạy `ansible-inventory -i inventories/lab/hosts.ini --graph` và cùng lệnh với `hosts.yml`. So sánh tên group và host.
4. Thêm `app_env=lab` cho group web, rồi dùng `ansible-inventory --host web01` để xác nhận biến đã tới host.
5. Thêm biến riêng `ansible_user` cho `db01`, kiểm tra giá trị cuối cùng của từng host.
6. Dùng `ansible -i inventories/lab/hosts.yml webservers --list-hosts` để xác định phạm vi. Chỉ thử `ansible.builtin.ping` sau khi đã cấu hình SSH trên lab.
7. Thử thêm một host vào group thứ hai và đặt biến khác nhau ở hai group để quan sát quy tắc ưu tiên; sửa cấu hình để không còn xung đột mơ hồ.

### Câu hỏi tự kiểm tra

**1. `web01 ansible_host=192.0.2.11` có hai tên nào?**  
`web01` là tên host trong inventory; `192.0.2.11` là địa chỉ Ansible sẽ kết nối theo biến `ansible_host`.

**2. Trong INI, `[app:children]` dùng để khai báo gì?**  
Danh sách các **group con** của `app`. Các dòng bên dưới là tên group, không phải tên host riêng lẻ.

**3. Tại sao `http_port=8080` trong `[webservers:vars]` có thể khác `http_port: 8080` của YAML?**  
Vì giá trị trong INI section `:vars` được xem là chuỗi, còn YAML ở ví dụ trên phân tích `8080` thành số nguyên.

**4. Lệnh nào kiểm tra group/host mà không SSH tới máy đích?**  
`ansible-inventory -i path/to/hosts.yml --graph`, `--list` hoặc `ansible ... --list-hosts`.

**5. Có nên đưa mật khẩu SSH vào inventory Git không?**  
Không. Sử dụng cơ chế secret phù hợp, chẳng hạn file biến mã hóa bằng Ansible Vault, đồng thời quản lý quyền truy cập và output khi chạy.

**6. Inventory tĩnh có tự phát hiện máy mới trong cloud không?**  
Không. Bạn cần cập nhật tệp tĩnh hoặc chuyển sang một nguồn inventory động phù hợp.

Kỹ năng quan trọng nhất khi viết inventory tĩnh là **diễn đạt rõ host và group, hiểu biến nào được thừa kế, chọn chính xác inventory lúc chạy và kiểm chứng danh sách máy trước khi tác động tới hạ tầng**. Khi làm được điều đó, các playbook, roles, collections và template Jinja2 mới có nền tảng đầu vào ổn định để vận hành nhiều máy một cách nhất quán.

## Tài liệu tham khảo

- [Ansible — How to build your inventory](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_inventory.html)
- [Ansible — Working with patterns](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_patterns.html)
- [Ansible — ansible-inventory CLI](https://docs.ansible.com/projects/ansible/latest/cli/ansible-inventory.html)
- [Ansible — Variable precedence](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html#understanding-variable-precedence)
