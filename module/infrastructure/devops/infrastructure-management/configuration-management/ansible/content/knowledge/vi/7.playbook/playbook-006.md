# Chạy playbook bằng ansible-playbook

## 1. `ansible-playbook` dùng để làm gì?

`ansible-playbook` là lệnh thực thi **playbook Ansible** trên các host được chọn từ inventory. Một playbook là tệp YAML gồm một hay nhiều *play*; mỗi play xác định nhóm host cần quản lý, ngữ cảnh thực thi và các task/role phải chạy. Task gọi module hoặc action để đưa hệ thống về trạng thái mong muốn, ví dụ cài gói, tạo tệp, quản lý dịch vụ hoặc triển khai cấu hình.

Trong hoạt động quản lý cấu hình hạ tầng, cùng một playbook có thể được dùng nhiều lần cho các môi trường khác nhau, với inventory và biến tương ứng. Vì vậy, ngoài việc biết cú pháp lệnh, người vận hành cần biết **lệnh đang chọn host nào, nạp biến từ đâu, dùng tài khoản nào, sẽ thay đổi những gì và đọc kết quả ra sao**.

Lệnh thường gặp nhất:

~~~bash
ansible-playbook -i inventory.yml site.yml
~~~

Trong đó:

- `ansible-playbook`: chương trình chạy playbook trên **control node** (máy có cài Ansible).
- `-i inventory.yml`: chọn nguồn inventory chứa host, nhóm và biến. Inventory có thể là tệp tĩnh, thư mục inventory, script hoặc cấu hình inventory plugin.
- `site.yml`: tệp playbook cần chạy; có thể thay bằng tên phù hợp với dự án.

Đây là cách **thực thi thực tế**: nếu các play/task phù hợp và môi trường sẵn sàng, Ansible có thể kết nối máy đích và thực hiện thay đổi. Các lệnh `--syntax-check`, `--list-hosts`, `--check` được trình bày sau giúp kiểm tra từng phần trước khi thay đổi cấu hình.

### Các thành phần phối hợp khi chạy

~~~mermaid
flowchart TD
    CMD["ansible-playbook -i inventory.yml site.yml"] --> LOAD["Nạp inventory, playbook, cấu hình và biến"]
    LOAD --> SELECT["Chọn host khớp hosts và --limit"]
    SELECT --> CONTEXT["Thiết lập connection, become, facts"]
    CONTEXT --> TASKS["Thực thi task và role theo play"]
    TASKS --> MODULES["Module / action plugin tác động lên host"]
    MODULES --> RESULT["Ghi nhận ok, changed, skipped, failed, unreachable"]
    RESULT --> RECAP["PLAY RECAP theo từng host"]
~~~

Sơ đồ mô tả các bước ở mức khái niệm. Thực tế, Ansible có thể làm việc song song trên nhiều host và một số plugin, callback, handler tham gia ở các giai đoạn khác nhau.

## 2. Chuẩn bị môi trường trước khi chạy

Để chạy playbook quản lý các máy Linux qua SSH, thường cần:

1. Một **control node** đã cài phiên bản `ansible-core` phù hợp, có thể chạy lệnh `ansible-playbook`.
2. Một inventory chỉ đúng các máy cần quản lý; các host có địa chỉ hoặc DNS có thể truy cập từ control node.
3. Thông tin xác thực SSH và tài khoản được phép thực hiện tác vụ. Nếu playbook cần thay đổi tệp hệ thống, cần thiết lập nâng quyền (`become`) phù hợp.
4. Máy được quản lý hỗ trợ kết nối, interpreter và các điều kiện của module được dùng. Phần lớn module Linux truyền thống cần Python phù hợp ở máy đích; có ngoại lệ như `raw`.
5. Những collection, role và plugin cần thiết đã có trong môi trường điều khiển; các biến, template và tệp được playbook tham chiếu cũng cần tồn tại.

Kiểm tra Ansible trên control node:

~~~bash
ansible --version
ansible-playbook --version
~~~

Đầu ra cho biết phiên bản, môi trường Python, đường dẫn cấu hình và các thông tin cài đặt. Khi không nhận được lệnh, cần cài Ansible trong môi trường điều khiển thích hợp trước khi tiếp tục. Cách cài có thể khác nhau giữa máy Linux, WSL, container và môi trường CI.

**Phạm vi ví dụ:** các ví dụ thay đổi hệ thống trong bài dành cho máy Ubuntu/Debian dùng SSH và `sudo`. Với Windows thường cần WinRM/PSRP và module Windows; với thiết bị mạng có connection plugin/module riêng. Không áp một playbook Linux cho mọi loại host.

## 3. Tạo inventory và playbook đầu tiên

Giả sử cần bảo đảm Nginx được cài và chạy trên hai máy web Ubuntu/Debian. Có thể tổ chức thư mục thực hành như sau:

~~~text
ansible-demo/
├── inventory.yml
└── site.yml
~~~

### Tệp `inventory.yml`

~~~yaml
all:
  children:
    web:
      hosts:
        web01:
          ansible_host: 192.0.2.11
        web02:
          ansible_host: 192.0.2.12
      vars:
        ansible_user: deploy
        ansible_connection: ssh
~~~

`web01` và `web02` là **tên host trong inventory**. `ansible_host` chỉ địa chỉ kết nối. `ansible_user` chọn tài khoản SSH mặc định cho các host trong nhóm `web`; tài khoản `deploy` cần tồn tại trên máy thật và có cơ chế xác thực phù hợp.

Các IP `192.0.2.x` dành cho tài liệu, không phải máy chủ được cấp để truy cập. Khi thực hành thực tế, phải thay bằng địa chỉ của máy được phép quản lý.

### Tệp `site.yml`

~~~yaml
---
- name: Chuẩn hóa dịch vụ web
  hosts: web
  become: true
  gather_facts: true

  tasks:
    - name: Bảo đảm gói Nginx được cài đặt
      ansible.builtin.apt:
        name: nginx
        state: present
        update_cache: true
        cache_valid_time: 3600
      tags:
        - packages

    - name: Bảo đảm Nginx khởi động cùng hệ thống và đang chạy
      ansible.builtin.service:
        name: nginx
        enabled: true
        state: started
      tags:
        - services

    - name: Thông báo host vừa được xử lý
      ansible.builtin.debug:
        msg: "Hoàn tất task trên {{ inventory_hostname }}"
      tags:
        - report
~~~

Giải thích những khóa chính:

| Khóa | Vai trò |
|---|---|
| `name` ở cấp play/task | Đặt tên dễ hiểu cho log và công cụ vận hành |
| `hosts: web` | Chọn toàn bộ host thuộc nhóm `web` trong inventory |
| `become: true` | Yêu cầu nâng quyền khi thực hiện task thích hợp |
| `gather_facts: true` | Thu thập thông tin máy đích trước các task thông thường |
| `tasks` | Danh sách bước cần thực hiện |
| `ansible.builtin.apt` | Quản lý gói trên hệ Debian/Ubuntu |
| `ansible.builtin.service` | Quản lý trạng thái dịch vụ |
| `tags` | Gán nhãn cho task để chọn hoặc bỏ qua khi chạy |
| `inventory_hostname` | Biến đặc biệt chứa tên host logic trong inventory |

Hai task đầu khai báo **trạng thái mong muốn**: gói phải có; dịch vụ phải được bật và đang chạy. Khi hệ thống đã đúng trạng thái, các module phù hợp thường báo `ok` thay vì thay đổi lại. Đây là ý nghĩa thực hành của tính *idempotence*, dù không phải mọi module hoặc tập lệnh tùy ý đều có tính chất này.

### Chạy playbook

Từ thư mục `ansible-demo` có thể chạy:

~~~bash
ansible-playbook -i inventory.yml site.yml
~~~

Theo inventory ví dụ, play chọn `web01` và `web02`. Tùy cấu hình kết nối, Ansible dùng SSH tới địa chỉ tương ứng, thu thập facts, rồi xử lý các task. Nếu host có cấu hình giống nhau, kết quả của từng task vẫn có thể khác: máy đã cài Nginx nhận `ok`, máy chưa cài nhận `changed`.

## 4. Thực hành an toàn không cần kết nối máy từ xa

Nếu muốn học cách gọi lệnh mà chưa có hai máy thật, bạn có thể tạo một playbook chỉ dùng `debug` và chạy trên control node.

**Tệp `hello.yml`:**

~~~yaml
---
- name: Kiểm tra cú pháp chạy playbook trên máy hiện tại
  hosts: localhost
  gather_facts: false
  connection: local
  tasks:
    - name: In thông báo
      ansible.builtin.debug:
        msg: "Đang chạy Ansible trên {{ inventory_hostname }}"
~~~

**Lệnh chạy trên Linux/WSL có Ansible:**

~~~bash
ansible-playbook -i 'localhost,' -c local hello.yml
~~~

Dấu phẩy trong `'localhost,'` khiến Ansible hiểu tham số `-i` là **danh sách host trực tiếp**, không phải đường dẫn tệp. Tùy chọn `-c local` yêu cầu kết nối local; playbook cũng đã khai báo `connection: local` cho sự rõ ràng. Task `debug` không sửa cấu hình hệ thống và không cần SSH tới host từ xa.

Phân biệt hai ví dụ:

- `hello.yml` giúp kiểm tra Ansible có thể nạp và thực thi một playbook đơn giản ở local.
- `site.yml` thật sự quản lý Nginx trên máy từ xa, cần mạng, SSH, Python, quyền sudo và các điều kiện hệ thống tương ứng.

## 5. Tiền kiểm trước khi áp dụng thay đổi

Một trình tự hữu ích trong vận hành là kiểm tra đối tượng, cú pháp và mức thay đổi rồi mới chạy:

~~~bash
# 1. Xem danh sách host/group sau khi nạp inventory
ansible-inventory -i inventory.yml --graph

# 2. Kiểm tra cú pháp playbook và những thành phần có thể phân tích tĩnh
ansible-playbook -i inventory.yml site.yml --syntax-check

# 3. Kiểm tra mỗi play nhắm tới những host nào
ansible-playbook -i inventory.yml site.yml --list-hosts

# 4. Liệt kê các task mà Ansible có thể xác định trước
ansible-playbook -i inventory.yml site.yml --list-tasks

# 5. Xem các tag đã khai báo
ansible-playbook -i inventory.yml site.yml --list-tags

# 6. Dự đoán thay đổi trên một host, kèm diff khi được hỗ trợ
ansible-playbook -i inventory.yml site.yml \
  --limit web01 --check --diff
~~~

| Kiểm tra | Giúp xác nhận | Không bảo đảm |
|---|---|---|
| `ansible-inventory --graph` | Inventory có nhóm/host mong muốn | Máy có kết nối được hay không |
| `--syntax-check` | Cấu trúc playbook và cú pháp có thể phân tích | Task sẽ thành công khi chạy |
| `--list-hosts` | Phạm vi host mà play sẽ chọn | Xác thực SSH hoặc quyền sudo |
| `--list-tasks` | Những task được biết ở thời điểm liệt kê | Có đầy đủ các task nạp động tại runtime |
| `--list-tags` | Những tag có thể liệt kê trước | Mọi nhánh động sẽ chạy hay không |
| `--check` | Dự đoán thay đổi theo hỗ trợ của module | Kết quả thực thi thật trong mọi tình huống |
| `--diff` | Diff với những module/action có hỗ trợ | Hiển thị được mọi thay đổi, hoặc an toàn cho bí mật |

`--check` **không đồng nghĩa với một môi trường mô phỏng hoàn chỉnh**. Một số module không hỗ trợ check mode đầy đủ, một số task bị bỏ qua, còn task phụ thuộc đầu ra của thao tác trước đó có thể cho kết quả khác khi chạy thật. `--diff` đôi khi in nội dung tệp cấu hình có dữ liệu nhạy cảm; phải bảo vệ log và dùng `no_log: true` cho các task thực sự cần che dữ liệu.

Đối với triển khai có nhiều host, hãy xác minh một host đại diện trước khi mở rộng sang cả nhóm; các host khác có thể có hệ điều hành hoặc trạng thái ban đầu khác.

## 6. Các tùy chọn quan trọng của `ansible-playbook`

### 6.1. Chọn inventory và giới hạn host

~~~bash
# Chỉ định inventory tĩnh
ansible-playbook -i inventory.yml site.yml

# Chỉ chạy trên web01 (nếu host đó đã khớp play)
ansible-playbook -i inventory.yml site.yml --limit web01

# Chỉ chọn nhóm web (nếu play cũng khớp)
ansible-playbook -i inventory.yml site.yml --limit web

# Xem phạm vi trước khi thực thi
ansible-playbook -i inventory.yml site.yml \
  --limit web01 --list-hosts
~~~

`--limit` chỉ **thu hẹp** host đã khớp `hosts` trong từng play; nó không thêm một host không thuộc phạm vi play. Ví dụ, nếu play khai báo `hosts: database`, dùng `--limit web01` không ép play đó chạy trên `web01`.

Có thể dùng host pattern gồm giao, hợp và phủ định, ví dụ `'web:&prod'` để chọn host đồng thời thuộc hai nhóm `web` và `prod`. Cần đặt dấu nháy phù hợp để shell không xử lý các ký tự đặc biệt.

### 6.2. Chỉ định tài khoản, khóa SSH và nâng quyền

~~~bash
# Tài khoản SSH của phiên chạy, khi không có nguồn ưu tiên cao hơn
ansible-playbook -i inventory.yml site.yml -u deploy

# Chỉ định tệp khóa riêng dùng cho SSH
ansible-playbook -i inventory.yml site.yml \
  --private-key ~/.ssh/ansible_deploy

# Yêu cầu nâng quyền và hỏi mật khẩu sudo khi thực sự cần
ansible-playbook -i inventory.yml site.yml \
  --become --ask-become-pass
~~~

Tương ứng, `-u` là cách viết ngắn của `--user`; `-b` của `--become`; `-K` của `--ask-become-pass`. Nếu đang dùng SSH agent hoặc phương thức xác thực khác, có thể không cần chỉ định tệp khóa riêng trên dòng lệnh. Đừng đưa mật khẩu SSH hay sudo trực tiếp thành chuỗi rõ trên CLI.

**Điểm cần nhớ về thứ tự ưu tiên:** một hostvar như `ansible_user` trong inventory có thể ghi đè lựa chọn `-u`. Keyword `remote_user` trong playbook và biến kết nối có thứ tự ưu tiên riêng. Khi lệnh có `-u` mà vẫn kết nối bằng tài khoản khác, hãy kiểm tra inventory và biến của host trước.

### 6.3. Thay đổi số tiến trình song song

~~~bash
# Chạy tối đa 10 worker fork theo cấu hình Ansible
ansible-playbook -i inventory.yml site.yml --forks 10
~~~

`-f` là dạng ngắn của `--forks`. Nó điều khiển mức song song của Ansible, còn thứ tự task, chiến lược thực thi và các giới hạn `serial` trong playbook có thể tiếp tục ảnh hưởng số host được xử lý ở từng giai đoạn. Tăng số fork không làm mọi tác vụ trở nên an toàn khi chạy đồng thời.

### 6.4. Chọn task theo tag

Vì `site.yml` có các tag `packages`, `services` và `report`, có thể chạy:

~~~bash
# Chỉ chọn những task có tag packages
ansible-playbook -i inventory.yml site.yml --tags packages

# Bỏ qua các task có tag report
ansible-playbook -i inventory.yml site.yml --skip-tags report
~~~

Tag dùng để **chọn task**, không phải chọn host. Khi playbook có role, include/import hoặc các task động, cách kế thừa và lựa chọn tag có thể phức tạp hơn; luôn xem `--list-tags` và `--list-tasks`, đồng thời kiểm tra kết quả thật khi cần.

Chạy chỉ tag `services` trên một host chưa cài gói Nginx có thể thất bại vì thiếu điều kiện tiên quyết. Vì vậy, tag nên được thiết kế theo nhóm thao tác có ý nghĩa, tránh giả định các task tách rời hoàn toàn.

### 6.5. Truyền biến cho phiên chạy

Trong playbook có thể dùng biến thay vì ghi cứng mọi tham số:

~~~yaml
---
- name: Hiển thị mục tiêu triển khai
  hosts: web
  gather_facts: false
  vars:
    release_channel: stable
  tasks:
    - name: In kênh phát hành
      ansible.builtin.debug:
        msg: "Release channel: {{ release_channel }}"
~~~

Lưu đoạn playbook trên vào `release.yml`, rồi chạy với extra vars:

~~~bash
ansible-playbook -i inventory.yml release.yml \
  -e release_channel=canary
~~~

Trong trường hợp này, extra vars ghi đè giá trị `release_channel: stable` khai báo tại cấp play. Lệnh sẽ in giá trị `canary` trên những host được chọn.

Đối với nhiều biến hoặc kiểu dữ liệu cần rõ ràng, dùng tệp:

~~~yaml
# vars/staging.yml
release_channel: canary
max_connections: 200
feature_enabled: true
~~~

~~~bash
ansible-playbook -i inventory.yml release.yml \
  --extra-vars "@vars/staging.yml"
~~~

`-e` và `--extra-vars` cung cấp biến có **độ ưu tiên rất cao**, khác với phần lớn tùy chọn CLI thông thường. Dạng `-e key=value` thường xử lý giá trị thành chuỗi; dùng YAML/JSON khi cần số, boolean, danh sách hoặc đối tượng đúng kiểu.

### 6.6. Tăng mức chi tiết và kiểm tra theo từng task

~~~bash
# Thêm chi tiết phục vụ chẩn đoán lỗi
ansible-playbook -i inventory.yml site.yml -vvv

# Yêu cầu xác nhận để tiếp tục trước mỗi task
ansible-playbook -i inventory.yml site.yml --step

# Bắt đầu tại task có tên tương ứng
ansible-playbook -i inventory.yml site.yml \
  --start-at-task "Bảo đảm Nginx khởi động cùng hệ thống và đang chạy"
~~~

`-v`, `-vv`, `-vvv` tăng mức chi tiết log; dùng quá nhiều verbosity có thể lộ thông tin nhạy cảm trong môi trường không được bảo vệ. `--step` thích hợp cho chạy tương tác, không phù hợp với pipeline tự động không có người trả lời. `--start-at-task` có giới hạn đối với task được include động; việc bỏ qua các task trước cũng có thể khiến điều kiện tiên quyết chưa được chuẩn bị.

## 7. Đọc kết quả sau khi chạy

Ansible thường in từng task cùng kết quả trên các host. Một bản rút gọn để minh họa:

~~~text
PLAY [Chuẩn hóa dịch vụ web] ******************************************

TASK [Gathering Facts] ***********************************************
ok: [web01]
ok: [web02]

TASK [Bảo đảm gói Nginx được cài đặt] *******************************
ok: [web01]
changed: [web02]

TASK [Bảo đảm Nginx khởi động cùng hệ thống và đang chạy] ************
ok: [web01]
changed: [web02]

PLAY RECAP ***********************************************************
web01 : ok=4 changed=0 unreachable=0 failed=0 skipped=0 rescued=0 ignored=0
web02 : ok=4 changed=2 unreachable=0 failed=0 skipped=0 rescued=0 ignored=0
~~~

Các trạng thái chính:

| Trạng thái | Ý nghĩa khi phân tích |
|---|---|
| `ok` | Task thành công; thường không báo thay đổi đối với task quản lý trạng thái |
| `changed` | Task báo có thay đổi trạng thái; không nhất thiết là lỗi |
| `skipped` | Task không được thực hiện, có thể do điều kiện `when`, tags hoặc ngữ cảnh khác |
| `failed` | Task đã chạy và báo thất bại |
| `unreachable` | Không thể kết nối/thiết lập phiên cần thiết với host |
| `rescued` | Lỗi được xử lý qua phần `rescue` của block |
| `ignored` | Lỗi được bỏ qua theo cấu hình, ví dụ `ignore_errors` |

Con số `ok` trong `PLAY RECAP` là số task thành công theo cách đếm của Ansible; có thể gồm các task được đánh dấu thay đổi. Không nên hiểu `ok=4 changed=2` nghĩa là tổng cộng sáu task riêng. Đầu ra trên chỉ là ví dụ minh họa; số task/counter thực tế thay đổi theo facts, các tag, điều kiện, handler và phiên bản Ansible.

**Khi lệnh báo thất bại, cần kiểm tra cả thông báo cụ thể lẫn `PLAY RECAP`.** Trong pipeline, mã thoát của tiến trình cũng quan trọng; không nên suy đoán một mã khác 0 có nghĩa duy nhất là lỗi kết nối vì Ansible có nhiều loại lỗi khác nhau.

## 8. Các lỗi thường gặp khi chạy `ansible-playbook`

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| `No inventory was parsed` hoặc danh sách host ngoài dự kiến | Sai đường dẫn inventory, plugin không nạp hoặc định dạng không đúng | Xác nhận `-i`, chạy `ansible-inventory --graph` |
| `Could not match supplied host pattern`, `skipping: no hosts matched` | `hosts`/`--limit` không khớp tên host hoặc nhóm | So với `--list-hosts`; dùng inventory hostname thay vì suy từ IP |
| `UNREACHABLE` hoặc SSH timeout | IP/DNS, route, firewall, port hoặc connection plugin không phù hợp | Xem `ansible_host`, `ansible_port`, SSH và phân quyền mạng |
| `Permission denied` | Sai tài khoản, khóa hoặc cách xác thực | Kiểm tra `ansible_user`, SSH agent, tệp khóa, chính sách đăng nhập |
| `Missing sudo password`, `become` thất bại | Thiếu quyền nâng cấp hoặc thiếu thông tin xác thực | Kiểm tra `become`, quyền sudo; dùng `-K` khi đúng chính sách |
| Module báo thiếu Python trên Linux | Máy đích không có interpreter tương thích | Kiểm tra Python và `ansible_python_interpreter`; xem nhu cầu bootstrap |
| `couldn't resolve module/action` | Sai FQCN, collection/role thiếu hoặc cú pháp gọi sai | Xem tên module, collection đã cài và phụ thuộc của playbook |
| Task chạy trên cả host ngoài dự kiến | `hosts: all` quá rộng hoặc thiếu `--limit` | Luôn dùng `--list-hosts` trước khi triển khai |
| `--check` thành công nhưng chạy thật lỗi | Check mode không mô phỏng đủ thay đổi hoặc điều kiện runtime | Thử trên một host thật/nhóm nhỏ và kiểm tra phụ thuộc |
| `--tags` chỉ chạy một phần gây lỗi | Bỏ qua task thiết lập điều kiện ban đầu | Kiểm tra thứ tự và phụ thuộc giữa các task |
| `-u` không đổi được user kết nối | `ansible_user` hoặc nguồn biến ưu tiên cao hơn | Xem hostvars đã nạp và quy tắc precedence |

Có thể kiểm tra kết nối riêng trước khi chạy playbook Linux, nếu host thật có SSH và Python:

~~~bash
ansible -i inventory.yml web01 -m ansible.builtin.ping
~~~

`ansible.builtin.ping` là kiểm tra kết nối và khả năng chạy module của Ansible, **không phải ICMP ping**. Nếu cần kiểm tra Windows, thiết bị mạng hoặc kết nối đặc thù thì dùng module và plugin phù hợp.

## 9. Thực thi playbook có role, collection và Vault

Khi dự án lớn lên, playbook thường chỉ gọi các role, còn cấu hình được tổ chức trong role/collection:

~~~yaml
---
- name: Cấu hình các máy chủ ứng dụng
  hosts: app
  become: true
  roles:
    - company.platform.web
~~~

Trong ví dụ này, `company.platform.web` là tên role giả định theo dạng collection-qualified role name; cần thay bằng role có thật đã được cài. Inventory vẫn quyết định host `app` gồm máy nào, còn role tổ chức task, handler, biến và các tài nguyên liên quan. Các tùy chọn `-i`, `--limit`, `--check` và `--diff` vẫn có vai trò tương tự.

Nếu playbook dùng dữ liệu được mã hóa bằng **Ansible Vault**, cần cung cấp phương thức giải mã phù hợp. Ví dụ:

~~~bash
ansible-playbook -i inventory.yml site.yml \
  --vault-id prod@prompt
~~~

Lệnh yêu cầu thông tin bí mật để giải mã nội dung Vault có danh tính `prod`, theo cấu hình và cách mã hóa dữ liệu đang dùng. `--vault-id` có nhiều kiểu nguồn mật khẩu, không phải lúc nào cũng dùng `@prompt`. Với pipeline tự động, cần cấp bí mật qua cơ chế quản lý an toàn và hạn chế in chúng ra log.

Vault giúp bảo vệ dữ liệu **khi lưu trữ**; sau khi được giải mã để chạy, dữ liệu vẫn phải được xử lý cẩn thận. Dùng `no_log: true` ở những task có thể đưa mật khẩu/token ra đầu ra; tránh truyền mật khẩu rõ trực tiếp qua `-e`.

## 10. Quy trình triển khai nhiều máy có kiểm soát

Giả sử playbook đã được kiểm tra trên môi trường thử nghiệm và muốn triển khai lần lượt lên máy web:

~~~bash
# Kiểm tra trước
ansible-playbook -i inventory.yml site.yml --syntax-check
ansible-playbook -i inventory.yml site.yml --list-hosts

# Kiểm tra thay đổi trên một host
ansible-playbook -i inventory.yml site.yml \
  --limit web01 --check --diff

# Thực thi thật trên host đầu tiên khi đã xác nhận phạm vi
ansible-playbook -i inventory.yml site.yml --limit web01

# Mở rộng sang nhóm web nếu kết quả kiểm tra đạt
ansible-playbook -i inventory.yml site.yml
~~~

Lệnh cuối cùng có thể chọn cả `web01` lẫn `web02`; dù `web01` đã được xử lý trước, việc chạy lại các module quản lý trạng thái đúng cách thường không tạo ra thay đổi không cần thiết.

Trong hệ thống lớn, nếu cần hạn chế số host bị ảnh hưởng đồng thời, có thể cấu hình `serial` trong play:

~~~yaml
---
- name: Cấu hình web theo từng đợt
  hosts: web
  serial: 1
  become: true
  tasks:
    - name: Bảo đảm Nginx đang chạy
      ansible.builtin.service:
        name: nginx
        state: started
~~~

`serial: 1` xử lý các host được chọn theo từng đợt một host trong play này. Nó hữu ích cho quá trình triển khai có kiểm soát, nhưng **không tự kiểm tra sức khỏe ứng dụng** hoặc khôi phục dịch vụ nếu tác vụ làm ứng dụng lỗi; những kiểm tra đó cần được thiết kế riêng.

Với cấu hình quan trọng, nên thống nhất cách quản lý inventory, biến Jinja2, quyền SSH/sudo, Vault, role/collection và lưu kết quả chạy. Một lần triển khai có thể được xem là đã kiểm tra tốt khi biết rõ **đã chọn host nào, lệnh gọi playbook nào, các task báo trạng thái gì và hành vi thực tế sau triển khai ra sao**.

## 11. Bài tập tự kiểm tra

Hãy dùng `hello.yml` ở mục 4 để làm quen với cách chạy lệnh trước, sau đó xem xét `inventory.yml` và `site.yml` ở mục 3:

1. Chạy `ansible-playbook -i 'localhost,' -c local hello.yml`. Xác định `PLAY`, `TASK` và `PLAY RECAP` trong đầu ra.
2. Chạy `ansible-inventory -i inventory.yml --graph` rồi xác định hai alias `web01`, `web02` có thuộc nhóm `web` không.
3. Chạy `ansible-playbook -i inventory.yml site.yml --list-hosts` và so sánh với `--limit web01 --list-hosts`. Giải thích vì sao không cần kết nối máy thật để biết phạm vi.
4. Chạy `--syntax-check` và `--list-tags`; xác định tag `packages`, `services` và `report` dùng để chọn task nào.
5. Khi có máy thực hành được phép quản lý, dùng `--limit web01 --check --diff` rồi mới chạy thật trên `web01`. So sánh kết quả `changed` và `ok` qua hai lần chạy liên tiếp.
6. Thử dùng `--tags packages` trên máy đã có các điều kiện cần thiết. Giải thích vì sao chỉ chọn một tag có thể bỏ sót bước phụ thuộc.
7. Nếu kết nối sai user, đối chiếu `-u` với `ansible_user` của inventory và giải thích vì sao một lựa chọn trên CLI không nhất thiết thắng một biến kết nối.

Khi vận hành playbook, hãy theo trình tự **chọn inventory → xác nhận host → kiểm tra cú pháp/task → xem trước thay đổi → chạy trên phạm vi nhỏ → đọc recap và xác minh trạng thái thực tế → mở rộng phạm vi**. Nắm được trình tự này là nền tảng để áp dụng Ansible nhất quán cho nhiều máy, từ những playbook nhỏ đến các hệ thống dùng role, collection, biến Jinja2 và Vault.
