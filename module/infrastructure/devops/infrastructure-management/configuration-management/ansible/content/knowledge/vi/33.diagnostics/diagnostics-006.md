# Tìm nguồn ghi đè biến và đọc giá trị hiệu lực

Trong Ansible, cùng một biến có thể xuất hiện ở `group_vars`, `host_vars`, inventory động, `vars` của play, role defaults, role vars, file nạp bằng `include_vars`, kết quả `set_fact` và tham số `--extra-vars`. Khi playbook sử dụng một giá trị khác điều người vận hành mong đợi, lỗi đôi khi không nằm ở module hay Jinja2: **Ansible đã chọn một định nghĩa khác của chính biến đó**.

Ví dụ bạn sửa `app_port: 8080` thành `8081` trong `group_vars/web.yml` nhưng template vẫn ghi cổng `9090`. Nếu một `host_vars`, `set_fact` hoặc extra var ghi đè `app_port`, sửa đi sửa lại file nhóm sẽ không có tác dụng. Chẩn đoán đúng đòi hỏi trả lời hai câu hỏi riêng biệt: **giá trị hiệu lực là gì tại task/host đang xét?** và **định nghĩa có độ ưu tiên cao nhất nào đã tạo ra giá trị đó?**

Bài thuộc chương **Chẩn đoán** của lộ trình quản lý cấu hình hạ tầng bằng Ansible. Kiến thức này liên kết inventory, kết nối SSH/WinRM, playbook, module, Jinja2, roles, collections, Ansible Vault và kiểm tra thay đổi trước khi chạy nhiều máy nhất quán. Các ví dụ thực hành chỉ quan sát biến trên máy điều khiển, không cần kết nối hoặc thay đổi máy production.

> **Nguyên tắc:** Ansible có thể cho bạn xem **giá trị đang có**, nhưng thông thường không tự trả kèm một trường “file đã thắng” cho từng biến. Muốn xác định nguồn ghi đè, cần kết hợp mô hình precedence, inventory hiệu lực, vị trí task, thứ tự thực thi và việc dò tìm các định nghĩa.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **config setting**, **command-line option**, **playbook keyword** và **Ansible variable**.
- Đọc thứ tự ưu tiên biến từ `role/defaults/main.yml` đến `--extra-vars`.
- Hiểu cách Ansible gộp `all`, nhóm cha/con, nhóm ngang cấp và biến của host.
- Dùng `ansible-inventory --graph`, `--host` và `--list` để kiểm tra lớp inventory.
- Đọc giá trị hiệu lực tại task bằng `ansible.builtin.debug` và kiểm tra bằng `ansible.builtin.assert`.
- Truy nguyên các nguồn `vars_files`, `role/vars`, `include_vars`, `set_fact`, `register` và extra vars.
- Giải thích vì sao `ansible_user` có thể vượt lên `remote_user` hoặc tham số `-u`.
- Nhận diện hiệu ứng của dictionary replacement, Jinja2 templating, fact caching và biến theo từng host.
- Chẩn đoán an toàn, không in mật khẩu Vault, token hoặc các giá trị nhạy cảm ra log.

## 2. Bắt đầu từ triệu chứng, đừng chỉnh biến vội

Lỗi liên quan tới biến thường xuất hiện dưới nhiều dạng:

| Triệu chứng | Có thể đang xảy ra |
| --- | --- |
| Sửa `group_vars` nhưng giá trị không đổi | Host var, play var, role var, `set_fact` hoặc `-e` đang ưu tiên hơn |
| Hai host cùng nhóm nhận hai giá trị khác nhau | Một host có `host_vars` riêng, thuộc nhóm khác hoặc có fact khác |
| `ansible-inventory --host` in 8083 nhưng task thấy 8084 | `--host` chỉ phản ánh lớp inventory, play var có thể ghi đè |
| Biến đúng ở đầu play nhưng khác ở cuối play | `include_vars`, `set_fact`, `register` hoặc task có phạm vi biến riêng |
| `ansible_user` khác giá trị `-u` | Connection variable có thể ghi đè tùy chọn CLI |
| Một dictionary mất vài khóa sau khi thêm host var | Mặc định Ansible **thay thế cả dictionary** thay vì deep merge |
| Lỗi `'app_port' is undefined` | Biến không ở scope hiện tại, chưa được load hoặc task đặt biến đã bị skip |
| Một host trong CI có giá trị khác laptop | Inventory, `ansible.cfg`, extra vars, môi trường và thứ tự nguồn nạp khác |
| Trong role biến trùng tên được đọc khác ngoài role | `role vars`, role parameters và phạm vi role |
| Sau chạy lại thấy giá trị cũ dù YAML đã sửa | Fact cache, inventory plugin cache, runtime khác hoặc job dùng revision cũ |

**Trước khi bắt đầu**, ghi lại **hostname**, **nhóm inventory**, **tên play**, **task bị ảnh hưởng**, **tên biến**, **giá trị mong đợi**, **giá trị thực tế**, **lệnh hoặc AWX Job ID**, và **phiên bản mã nguồn**. Nếu chỉ biết “biến bị sai” mà không biết *đúng ở task nào*, bạn dễ điều tra nhầm một lớp khác.

## 3. Mô hình ưu tiên tổng quát: không phải mọi thứ đều là biến

Tài liệu Ansible phân biệt các nhóm nguồn cấu hình theo độ ưu tiên, từ thấp đến cao:

```text
Configuration settings
    < Command-line options (ví dụ -u, -b)
    < Playbook keywords (ví dụ remote_user, become)
    < Variables (ví dụ ansible_user, ansible_become_user)
    < Direct assignment trong phạm vi được hỗ trợ
```

Ở đây dấu `<` nghĩa là nguồn bên phải có thể ghi đè nguồn bên trái khi chúng điều khiển **cùng một hành vi**. Mục `Direct assignment` là nhóm đặc thù trong tài liệu precedence, chẳng hạn đối số truyền trực tiếp cho một plugin/module; **không nên diễn giải rằng một biến tùy ý có thể ghi đè mọi đối số module đã truyền một cách trực tiếp**.

Ví dụ:

```yaml
- name: Ví dụ về playbook keyword
  hosts: web
  remote_user: operator
  tasks:
    - name: Kiểm tra kết nối
      ansible.builtin.ping:
```

Nếu inventory có `ansible_user: deployment_bot` cho một host, **connection variable `ansible_user` thường ưu tiên hơn keyword `remote_user`**, dù keyword nằm ngay trong playbook. Điều này cũng giải thích vì sao `ansible-playbook -u operator ...` không phải cách chắc chắn ghi đè `ansible_user` từ inventory; nếu được phép, một extra var `-e '{"ansible_user":"operator"}'` có độ ưu tiên của extra vars.

Phải phân biệt:

- `-u operator` là **CLI option**.
- `remote_user: operator` là **playbook keyword**.
- `ansible_user: operator` là **variable**.
- `-e '{"ansible_user":"operator"}'` là **extra variable**, thuộc nhóm biến có độ ưu tiên cao nhất.

**Điều này không có nghĩa nên dùng `-e` để sửa mọi lỗi.** Làm vậy có thể che nguồn biến sai và thay đổi danh tính kết nối ngoài dự tính. Trong môi trường production, cần kiểm tra quyền, inventory và nguồn credential trước khi quyết định.

## 4. Thứ tự ưu tiên của các nguồn biến

Bảng dưới là thứ tự **từ ưu tiên thấp đến cao** theo tài liệu Ansible cho các loại nguồn thường gặp; nguồn phía sau có thể ghi đè nguồn phía trước khi cùng tên và có phạm vi phù hợp:

| Mức | Nguồn định nghĩa | Ví dụ |
| --- | --- | --- |
| 1 | Role defaults | `roles/my_role/defaults/main.yml` |
| 2 | Group vars trong inventory file/script | `all.children.web.vars` trong YAML inventory |
| 3 | Inventory `group_vars/all` | `inventories/lab/group_vars/all.yml` |
| 4 | Playbook `group_vars/all` | `group_vars/all.yml` ở vị trí được vars plugin nhận diện |
| 5 | Inventory `group_vars/<group>` | `inventories/lab/group_vars/web.yml` |
| 6 | Playbook `group_vars/<group>` | `group_vars/web.yml` cạnh playbook |
| 7 | Host vars trong inventory file/script | `all.hosts.web01.vars` |
| 8 | Inventory `host_vars/<host>` | `inventories/lab/host_vars/web01.yml` |
| 9 | Playbook `host_vars/<host>` | `host_vars/web01.yml` cạnh playbook |
| 10 | Host facts và cached `set_fact` | Fact cache hoặc `gather_facts` |
| 11 | Play vars | `vars:` tại play |
| 12 | Play `vars_prompt` | Biến được hỏi khi launch |
| 13 | Play `vars_files` | `vars_files: [vars/env.yml]` |
| 14 | Role vars | `roles/my_role/vars/main.yml` |
| 15 | Block vars | `vars:` trên block |
| 16 | Task vars | `vars:` trên task |
| 17 | `include_vars` | Module nạp file YAML lúc chạy |
| 18 | `register` và `set_fact` hiện hành | Kết quả task hoặc biến gán khi chạy |
| 19 | Role parameters | Giá trị truyền vào role |
| 20 | Include parameters | Giá trị truyền vào include khi áp dụng |
| 21 | Extra vars | `-e`, `--extra-vars @file.yml` |

Tham chiếu bảng này như **bản đồ điều tra**, không phải phép cộng số học. Một số thứ tự còn phụ thuộc phạm vi task/role, biến được nạp vào lúc nào, source inventory hay playbook, và phiên bản Ansible. Tài liệu chính thức cho phiên bản đang chạy luôn là nguồn quyết định.

### Kết luận thực dụng

- `role defaults` phù hợp để cung cấp giá trị tùy biến vì **rất dễ bị ghi đè**.
- `group_vars` thường dùng để mô tả môi trường/nhóm; `host_vars` dùng cho khác biệt của host.
- `vars` trong play và `vars/main.yml` của role có thể vô tình làm khó việc tùy biến.
- `include_vars`, `set_fact`, `register` có thể tạo giá trị mới **trong khi play đang chạy**.
- `-e` là nguồn thắng cuối cùng trong hệ thống precedence biến; đặc biệt cần rà soát ở pipeline AWX/CI.

## 5. Phân biệt biến theo scope và thời điểm

Có ba phạm vi cần nghĩ tới:

1. **Global / run:** cấu hình, environment và extra vars của một lần thực thi.
2. **Playbook-object scope:** `vars` trên play, block, task hoặc role; có thể không tồn tại khi ra ngoài phạm vi đó.
3. **Host scope:** biến gắn với host, như inventory, facts, kết quả `set_fact`, `register` và `include_vars`; có thể truy cập qua `hostvars` theo phạm vi Ansible cung cấp.

Ví dụ `vars:` trong task chỉ dành cho task đó:

```yaml
- name: Chỉ task này dùng cổng khác
  ansible.builtin.debug:
    var: app_port
  vars:
    app_port: 9091

- name: Sau task, giá trị có thể quay về từ nguồn khác
  ansible.builtin.debug:
    var: app_port
```

Trong ví dụ trên, nếu **không có nguồn mạnh hơn** như `set_fact` hoặc `-e`, task đầu có thể thấy `9091`, task sau đọc lại giá trị của play/inventory. Không được kết luận biến tồn tại ở mọi nơi chỉ vì một task đã dùng được.

**Thời điểm quan trọng:** `set_fact` chỉ có tác dụng sau khi task của nó thực thi. Nếu một task chạy trước `set_fact`, nó không nhìn thấy giá trị vừa gán trong tương lai. Với `include_vars` điều tương tự áp dụng: file được nạp khi tới action, không phải chỉ vì file tồn tại trong repository.

## 6. Inventory đã được gộp như thế nào?

Đối với inventory, Ansible có quy tắc làm phẳng biến tới **từng host** trước khi chạy play. Trong một quan hệ cha/con, thứ tự ưu tiên từ thấp đến cao thường là:

```text
all → parent group → child group → host
```

Vì vậy nếu `web01` thuộc nhóm `web` và có `host_vars/web01.yml`, biến `app_port` ở host thường thắng biến cùng tên ở `group_vars/web.yml`.

**Nhóm ngang cấp:** nếu một host cùng thuộc hai nhóm cùng mức và cả hai đặt `app_port`, thứ tự gộp mặc định dùng tên nhóm theo thứ tự alphabet; nhóm được nạp sau thắng cho khóa trùng. Có thể điều chỉnh bằng `ansible_group_priority` nhưng biến này **phải được đặt trong nguồn inventory**, không phải trong `group_vars/`, vì Ansible cần biết độ ưu tiên trước khi nạp group vars.

Ví dụ minh họa:

```yaml
---
all:
  children:
    web:
      hosts:
        web01: {}
      vars:
        app_port: 8080
        ansible_group_priority: 20
    z_lab:
      hosts:
        web01: {}
      vars:
        app_port: 8082
        ansible_group_priority: 10
```

Cả hai nhóm ở cùng cấp. Mặc dù tên `z_lab` đứng sau `web`, nhóm `web` có priority **20** nên được gộp sau nhóm có priority 10; `web01` nhận `app_port: 8080` từ `web` nếu không có nguồn khác mạnh hơn. Không nên lạm dụng `ansible_group_priority` như cách xử lý thiếu cấu trúc inventory: tốt hơn là phân nhóm không gây xung đột hoặc đặt ngoại lệ đúng tại host.

Khi dùng **nhiều inventory sources**, thứ tự truyền `-i` và cách plugin nạp nguồn cũng ảnh hưởng đến các giá trị trùng. Vì vậy một lệnh dùng `-i staging -i production` không nhất thiết có cùng kết quả như `-i production -i staging`; trong môi trường thật phải tách inventory tránh vô tình trộn host production và staging.

## 7. Lab tự chứa: năm nguồn định nghĩa cùng biến

Ta tạo một repository nhỏ chỉ để **quan sát biến**, không mở kết nối tới máy thật. Tất cả tasks của ví dụ dùng `ansible_connection: local` và không sửa hệ thống; tên host `web01` chỉ là đối tượng inventory.

```text
ansible-vars-lab/
├── ansible.cfg
├── inventories/
│   └── lab/
│       ├── hosts.yml
│       ├── group_vars/
│       │   ├── all.yml
│       │   └── web.yml
│       └── host_vars/
│           └── web01.yml
├── roles/
│   └── demo_app/
│       ├── defaults/main.yml
│       └── tasks/main.yml
└── playbooks/
    ├── inspect.yml
    └── inspect-set-fact.yml
```

Các file sau là **nội dung minh họa để người học tự dựng lab**, không phải file bên ngoài được sửa bởi bài học này.

### `ansible.cfg`

```ini
[defaults]
inventory = ./inventories/lab/hosts.yml
roles_path = ./roles
interpreter_python = auto_silent
```

Chạy các lệnh từ **thư mục gốc `ansible-vars-lab/`** để đường dẫn tương đối dễ hiểu. Ansible chỉ chọn một file `ansible.cfg` theo thứ tự tìm kiếm; nếu `ANSIBLE_CONFIG` hoặc thư mục hiện tại khác dự tính, kiểm tra `ansible --version` để biết config file nào đang được nạp.

### `inventories/lab/hosts.yml`

```yaml
---
all:
  children:
    web:
      hosts:
        web01:
          ansible_connection: local
```

`ansible_connection: local` khiến `web01` dùng connection plugin cục bộ trong lab. Điều này **không phải mẫu kết nối tới web server production**: máy thật thường có địa chỉ SSH/WinRM hoặc phương thức tương ứng.

### `inventories/lab/group_vars/all.yml`

```yaml
---
app_port: 8081
deployment_tier: lab
```

### `inventories/lab/group_vars/web.yml`

```yaml
---
app_port: 8082
app_name: demo_web
```

### `inventories/lab/host_vars/web01.yml`

```yaml
---
app_port: 8083
```

### `roles/demo_app/defaults/main.yml`

```yaml
---
app_port: 8080
```

### `roles/demo_app/tasks/main.yml`

```yaml
---
- name: Xem app_port bên trong role
  ansible.builtin.debug:
    var: app_port

- name: Đọc tên ứng dụng từ inventory
  ansible.builtin.debug:
    msg: "Ứng dụng {{ app_name }} đang dùng app_port={{ app_port }}"
```

Role chỉ **đọc/hiển thị** biến, không cài package hay sửa file. Từ đây ta có thể khảo sát vì sao role defaults 8080 không thắng các nguồn inventory.

## 8. Bước 1: đọc inventory hiệu lực trước khi chạy playbook

Tại thư mục gốc lab:

```bash
ansible --version
ansible-inventory -i inventories/lab/hosts.yml --graph
ansible-inventory -i inventories/lab/hosts.yml --host web01 --yaml
```

**Kết quả dự kiến ở `--host web01`:**

```yaml
ansible_connection: local
app_name: demo_web
app_port: 8083
deployment_tier: lab
```

Thứ tự giải thích:

1. `role/defaults/main.yml` có `8080` nhưng **không thuộc lớp inventory**.
2. `group_vars/all.yml` đặt `8081`.
3. `group_vars/web.yml` mạnh hơn ở cấp nhóm, đặt `8082`.
4. `host_vars/web01.yml` mạnh hơn biến nhóm, đặt `8083`.
5. `ansible-inventory --host` nhìn thấy **giá trị 8083 đã được inventory làm phẳng cho web01**.

**Giới hạn rất quan trọng:** `ansible-inventory --host` không chạy playbook, role hoặc task. Nó **không chứng minh** 8083 sẽ là giá trị hiệu lực sau khi `play vars`, `include_vars`, `set_fact` hay extra vars tham gia. Trong một số cấu hình, vars plugins, playbook directory hoặc inventory plugin cũng làm kết quả khác; nếu cần, dùng `--playbook-dir` theo tài liệu để kiểm tra đường dẫn vars tương ứng.

Không dùng `ansible-inventory --export` làm nguồn điều tra giá trị đã xử lý: tùy chọn `--export` tối ưu cho xuất inventory, không nhất thiết phản ánh chính xác cách Ansible đã xử lý biến.

## 9. Bước 2: đọc giá trị hiệu lực khi playbook đang chạy

File `playbooks/inspect.yml`:

```yaml
---
- name: Chẩn đoán app_port tại scope của play
  hosts: web
  gather_facts: false

  vars:
    app_port: 8084

  tasks:
    - name: Giá trị trước khi vào role
      ansible.builtin.debug:
        var: app_port

    - name: Thử gọi role có default thấp hơn
      ansible.builtin.include_role:
        name: demo_app

    - name: Xem giá trị sau khi ra khỏi role
      ansible.builtin.debug:
        msg:
          - "Host={{ inventory_hostname }}"
          - "app_port={{ app_port }}"
          - "type={{ app_port | type_debug }}"
```

Chạy:

```bash
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/inspect.yml
```

**Giá trị dự kiến ở ba debug:** `8084`. Tại sao?

- Inventory đưa ra `8083`.
- Playbook có `vars: app_port: 8084`; **play vars mạnh hơn inventory/role defaults**.
- Role `demo_app` chỉ định `app_port: 8080` trong `defaults`, là nguồn yếu hơn, nên không lấy lại 8080.

Lúc này người học thấy hai kết quả hợp lệ nhưng khác nhau:

| Cách quan sát | Giá trị | Phạm vi đang xem |
| --- | --- | --- |
| `ansible-inventory --host web01` | `8083` | Inventory sau khi gộp |
| `ansible.builtin.debug var=app_port` trong `inspect.yml` | `8084` | Giá trị tại task/play hiện tại |

**Đây không phải mâu thuẫn của Ansible**. Hai công cụ quan sát ở hai lớp khác nhau.

## 10. Sử dụng `debug` đúng cách

Trong Ansible, `ansible.builtin.debug` có hai cách thường dùng:

```yaml
- name: In một biến theo tên
  ansible.builtin.debug:
    var: app_port

- name: In biểu thức Jinja2 đã render
  ansible.builtin.debug:
    msg: "app_port={{ app_port }}, type={{ app_port | type_debug }}"
```

**Không viết `var: "{{ app_port }}"` chỉ để xem biến.** Tham số `var` đã hoạt động trong ngữ cảnh Jinja2, tự xử lý tên biến/biểu thức. Thêm `{{ }}` không cần thiết có thể dẫn đến double interpolation và kết quả khó hiểu.

Để chỉ in debug khi người vận hành yêu cầu mức chi tiết phù hợp:

```yaml
- name: Chỉ in trace khi chạy -vv
  ansible.builtin.debug:
    msg: "web01 app_port={{ app_port }}"
    verbosity: 2
```

Chạy với `-vv` mới kích hoạt task debug này theo cấu hình verbosity. **Không coi verbosity là biện pháp bảo mật**: nếu một người có quyền chạy job với mức verbosity cao thì dữ liệu vẫn có thể bị in. Với biến bí mật, không dùng debug để in giá trị dù đang ở lab chia sẻ.

### Xác minh giá trị bằng `assert`

```yaml
- name: Dừng khi app_port không hợp lệ
  ansible.builtin.assert:
    that:
      - app_port is defined
      - (app_port | int) >= 1
      - (app_port | int) <= 65535
    fail_msg: "app_port không phải cổng TCP hợp lệ"
```

Task này kiểm tra **quy tắc nghiệp vụ tại thời điểm chạy**, không chỉ in log. Với yêu cầu chặt về kiểu, bạn có thể kiểm tra thêm `app_port | type_debug`. Filter `int` chỉ chuyển đổi dữ liệu phục vụ so sánh; nó không chứng minh biến ban đầu đã được khai báo đúng kiểu.

## 11. Bước 3: chứng minh extra vars ghi đè giá trị

Chạy lại chính playbook:

```bash
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/inspect.yml \
  -e '{"app_port": 8090}'
```

**Kết quả dự kiến:** các task thấy `8090`.

Vì `-e` thuộc **extra vars**, giá trị của nó cao hơn play vars `8084`, host vars `8083`, group vars `8082` và role defaults `8080`.

### Tại sao nên dùng JSON/YAML khi cần giữ kiểu?

```bash
# Dạng key=value: app_port thường được hiểu là chuỗi.
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/inspect.yml -e 'app_port=8090'

# JSON: app_port là số nguyên.
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/inspect.yml -e '{"app_port": 8090}'
```

Một chuỗi `"8090"` và số nguyên `8090` có thể render giống nhau, nhưng khác khi được so sánh trực tiếp hoặc dùng trong filter/module yêu cầu kiểu. Vì vậy `type_debug` hữu ích để phát hiện lỗi nhìn bằng mắt không thấy.

Với nhiều biến không nhạy cảm, có thể dùng file YAML:

```yaml
---
app_port: 8090
debug_mode: true
```

Giả sử lưu thành `overrides/lab.yml`, có thể nạp bằng:

```bash
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/inspect.yml -e @overrides/lab.yml
```

**Không dùng `-e` để đưa password/token thật trực tiếp lên command line**, nhất là môi trường có shell history, process list hoặc CI log. Dùng Vault/secret manager và cấu hình launcher theo chính sách.

## 12. Bước 4: `set_fact` thay đổi giá trị trong lúc chạy

File `playbooks/inspect-set-fact.yml`:

```yaml
---
- name: Quan sát set_fact và extra vars
  hosts: web
  gather_facts: false

  vars:
    app_port: 8084

  tasks:
    - name: Trước khi set_fact
      ansible.builtin.debug:
        var: app_port

    - name: Gán giá trị mới gắn với host
      ansible.builtin.set_fact:
        app_port: 8086

    - name: Sau khi set_fact
      ansible.builtin.debug:
        msg: "app_port={{ app_port }} (type={{ app_port | type_debug }})"
```

Chạy thông thường:

```bash
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/inspect-set-fact.yml
```

**Giá trị dự kiến:** trước `set_fact` là `8084`, sau `set_fact` là `8086`. `set_fact` là host-level variable có độ ưu tiên cao trong lượt chạy và được đánh giá **khi task thực thi**.

Sau đó thử chạy:

```bash
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/inspect-set-fact.yml \
  -e '{"app_port": 8090}'
```

**Giá trị hiệu lực tại cả hai debug:** `8090`. Mặc dù task `set_fact` được thực thi và gán `8086` vào host, **extra var 8090 vẫn ưu tiên cao hơn**. Không nên kết luận `set_fact` “không chạy” chỉ vì debug vẫn hiển thị giá trị extra var.

### Tại sao `cacheable: true` gây nhầm?

Khi `set_fact` có `cacheable: true`, Ansible tạo thông tin để lưu vào fact cache **nếu fact caching được cấu hình**. Trong **lượt chạy hiện tại**, giá trị host-level vẫn có precedence cao; ở lượt chạy sau, giá trị được nạp từ **fact cache** có precedence thấp hơn `set_fact` hiện hành.

Một tình huống khó chẩn đoán:

- Job A gọi `set_fact: cacheable: true` và lưu `app_port: 8086`.
- Job B không còn gọi `set_fact` nhưng nạp fact cache cũ.
- Người vận hành chỉ sửa `group_vars/all.yml` rồi thấy kết quả không như dự kiến vì có **fact cached ở host scope**.

Đọc cấu hình fact cache và cách định danh host; đừng xóa toàn bộ cache production chỉ để “thử cho sạch” khi chưa có phê duyệt. `meta: clear_facts` xóa bản `ansible_fact` nhưng **không nhất thiết xóa bản host-level `set_fact` trong lượt chạy hiện tại**.

## 13. Bước 5: phân biệt `role/defaults` và `role/vars`

Trong role, vị trí đặt biến có ý nghĩa rất khác:

```text
roles/demo_app/
├── defaults/main.yml  ← app_port: 8080, ưu tiên thấp
├── vars/main.yml      ← app_port: 8085, ưu tiên cao hơn play vars
└── tasks/main.yml
```

Nếu bạn **bổ sung** `roles/demo_app/vars/main.yml`:

```yaml
---
app_port: 8085
```

và chạy lại `inspect.yml` không truyền extra vars, các task **bên trong role** có thể thấy `8085` do role vars có precedence cao hơn play vars `8084`. Ở các task ngoài role, mức độ hiển thị của role vars phụ thuộc cách role được include/import và thiết lập public/private của role trong phiên bản Ansible; **không tự giả định** role vars luôn tràn ra phạm vi toàn play.

Vì vậy:

- Dùng `defaults/main.yml` cho giá trị mà inventory hoặc người dùng role **được phép tùy biến**.
- Dùng `vars/main.yml` cho biến nội bộ/hằng số thật sự không nên ghi đè thông thường.
- Tránh khai báo trùng tên biến cấu hình ứng dụng ở `defaults` và `vars` mà không có chủ đích.
- Dùng tên biến có namespace (ví dụ `demo_app_port` thay `port`) để giảm xung đột giữa các roles.

Nếu một role nhận parameters:

```yaml
- name: Gọi role với tham số tường minh
  ansible.builtin.include_role:
    name: demo_app
  vars:
    demo_app_port: 8092
```

Hãy kiểm tra xem role đang sử dụng `demo_app_port` hay `app_port`. **Truyền biến khác tên không tự ghi đè biến mà task thực sự đọc.** Đồng thời role/include parameters có quy tắc precedence riêng: không nên suy ra chỉ dựa trên vị trí gần task hơn.

## 14. `vars_files` và `include_vars` không tương đương

`vars_files` là thành phần khai báo trên play, ví dụ:

```yaml
- name: Nạp biến từ file trước khi chạy tasks
  hosts: web
  gather_facts: false
  vars_files:
    - ../vars/staging.yml
  tasks:
    - name: Xem giá trị trong play
      ansible.builtin.debug:
        var: app_port
```

File `../vars/staging.yml` chỉ là đường dẫn minh họa tương đối với playbook; muốn chạy thật phải tạo đúng file và xác minh đường dẫn. `vars_files` có precedence riêng trong bảng biến.

Ngược lại `ansible.builtin.include_vars` nạp file **khi action được chạy**:

```yaml
- name: Trước khi nạp biến động
  ansible.builtin.debug:
    var: app_port

- name: Nạp thông số triển khai từ file
  ansible.builtin.include_vars:
    file: ../vars/staging.yml

- name: Sau khi nạp biến động
  ansible.builtin.debug:
    var: app_port
```

Nếu file chứa `app_port: 8093`, task sau `include_vars` có thể thấy `8093` do precedence cao hơn play vars, trừ khi có `set_fact`/parameters/extra vars mạnh hơn trong phạm vi đang xét. Task trước vẫn sử dụng nguồn biến có hiệu lực tại thời điểm đó.

### Tránh đè namespace bằng `name:`

```yaml
- name: Nạp cả file vào namespace riêng
  ansible.builtin.include_vars:
    file: ../vars/staging.yml
    name: staging_settings

- name: Chỉ lấy app_port trong namespace đã nạp
  ansible.builtin.debug:
    msg: "Port từ file = {{ staging_settings.app_port }}"
```

Cách này giảm khả năng file `staging.yml` vô tình ghi đè `app_port` trực tiếp từ inventory hoặc play. Để biến có ý nghĩa rõ ràng, ưu tiên tách namespace và dùng giá trị `staging_settings.app_port` tại nơi cần thiết thay vì nạp hàng trăm tên biến vào global-ish host scope.

## 15. `register` là một nguồn biến mạnh tại runtime

Một task có `register: result` tạo một biến có tên `result` chứa kết quả module:

```yaml
- name: Đọc trạng thái ứng dụng
  ansible.builtin.command: /usr/bin/true
  register: status_probe
  changed_when: false

- name: Xem một trường không nhạy cảm của kết quả
  ansible.builtin.debug:
    var: status_probe.rc
```

Đây là **ví dụ tổng quát trên máy Linux** (không phải lab local), lệnh `/usr/bin/true` phải có tại host. `register` có precedence cao, tương tự nhóm `set_fact`. Đặt tên `register` trùng với biến nghiệp vụ như `app_port` là nguyên nhân phổ biến khiến biểu thức sau đó nhận một **dictionary kết quả task** thay vì số cổng.

**Hãy dành tên chuyên biệt** như `package_result`, `service_check`, `api_response` cho `register`. Đừng dùng một biến vốn mô tả cấu hình để lưu kết quả thực thi.

Nếu task bị skip, biến đã `register` có thể có trạng thái `skipped`; kiểm tra bằng điều kiện phù hợp trước khi truy cập `stdout`/`rc`. Không mặc định mọi registered result đều chứa cùng schema.

## 16. Dictionary và list: mặc định **thay thế**, không deep merge

Giả sử `group_vars/all.yml` khai báo:

```yaml
---
app_settings:
  port: 8080
  logging:
    level: info
    format: json
```

Nhưng `host_vars/web01.yml` có:

```yaml
---
app_settings:
  port: 9090
```

Với `hash_behaviour=replace` mặc định của Ansible, giá trị hiệu lực `app_settings` trên `web01` là:

```yaml
app_settings:
  port: 9090
```

Hai khóa `logging.level` và `logging.format` không được bảo toàn tự động. Đây là một trong các lý do biến “biến mất” dù chỉ thay một khóa ở host.

### Ghép dictionary một cách tường minh bằng `combine`

Thay vì để hai nguồn tranh nhau một biến cùng tên, có thể đặt tên riêng:

```yaml
# group_vars/all.yml
app_settings_defaults:
  port: 8080
  logging:
    level: info
    format: json
```

```yaml
# host_vars/web01.yml
app_settings_overrides:
  port: 9090
  logging:
    level: debug
```

Rồi tạo kết quả theo ý định:

```yaml
- name: Ghép app settings, ưu tiên phần override
  ansible.builtin.set_fact:
    effective_app_settings: >-
      {{
        app_settings_defaults
        | combine(app_settings_overrides | default({}), recursive=True)
      }}

- name: Xác minh kết quả ghép
  ansible.builtin.assert:
    that:
      - effective_app_settings.port == 9090
      - effective_app_settings.logging.level == 'debug'
      - effective_app_settings.logging.format == 'json'
```

Việc merge ở đây là **có chủ đích qua filter**, không phải hệ quả mặc định của variable precedence. `recursive=True` ghép dictionary lồng nhau, nhưng cách ghép list cần lựa chọn riêng theo tham số của filter. Không bật `hash_behaviour=merge` toàn hệ thống chỉ để chữa một bài cấu hình: điều đó có thể ảnh hưởng nhiều roles và khó tái hiện.

## 17. Jinja2: biến nguồn khác với giá trị đã render

Xét:

```yaml
app_host: internal.example.test
app_port: 8083
app_url: "https://{{ app_host }}:{{ app_port }}"
```

`app_url` là một biểu thức Jinja2, không nhất thiết là chuỗi đã render vĩnh viễn ngay khi Ansible đọc YAML. Khi một source mạnh hơn ghi đè `app_port` thành `8090`, kết quả render của `app_url` **có thể phản ánh 8090 tại nơi được sử dụng**.

Điều này khác với `set_fact`:

```yaml
- name: Chốt URL ở thời điểm hiện tại
  ansible.builtin.set_fact:
    recorded_url: "https://{{ app_host }}:{{ app_port }}"

- name: Dùng URL đã chốt
  ansible.builtin.debug:
    var: recorded_url
```

`set_fact` đánh giá và lưu giá trị tại thời điểm task chạy, nên `recorded_url` không tự đổi theo những lần ghi đè `app_port` về sau. Một debug của `app_url` có thể khác debug `recorded_url` nếu bối cảnh biến thay đổi sau lúc chốt.

Để chẩn đoán, cần đọc **cả biến nguồn và biểu thức phụ thuộc**. Nếu template dùng `service.port` nhưng người vận hành sửa `app_port`, có thể đơn giản là hai tên khác nhau; không phải precedence.

## 18. `hostvars`: kiểm tra một host khác mà không nhầm scope

`hostvars` là dictionary giúp truy cập các biến gắn với host:

```yaml
- name: Xem app_port của host được chỉ định
  ansible.builtin.debug:
    msg: >-
      app_port ở web01 =
      {{ hostvars['web01'].app_port | default('chưa có') }}
```

Biểu thức này hữu ích khi một template được render cho nhiều host hoặc một task trên controller cần so sánh hai máy. Nhưng:

- `hostvars['web01']` phản ánh biến gắn với **web01**, không phải mọi task-local variable hiện diện ở task đang chạy trên host khác.
- Nếu một task trên host A gọi `set_fact`, nó thường gắn biến cho A; muốn kiểm tra ở host B phải hiểu delegation/`delegate_facts`.
- Một số facts chỉ tồn tại khi đã gather, đã được cache hoặc đã được set.
- Trong các play chạy tuần tự, trạng thái `hostvars` có thể thay đổi theo thứ tự thực thi.

Không coi việc `hostvars` không chứa một play/task var là bằng chứng biến đó **không tồn tại ở scope của task**. Muốn xác nhận giá trị đang được module sử dụng, debug trực tiếp trong scope của chính task đó.

### `inventory_hostname` và `ansible_host` khác nhau

Nếu inventory đặt:

```yaml
web01:
  ansible_host: 192.0.2.10
```

`inventory_hostname` là **web01** (tên định danh trong inventory), còn `ansible_host` là địa chỉ kết nối. `host_vars`, `hostvars` và các điều kiện nhắm tới inventory host thường dùng **inventory_hostname**, không phải chuỗi IP được truyền vào `ansible_host`.

Khi một biến không được nạp vì đặt file `host_vars/192.0.2.10.yml` nhưng host thật có tên `web01`, cần kiểm tra quy tắc nhận diện host thay vì thay độ ưu tiên.

## 19. Biến kết nối: trường hợp cần kiểm tra nhiều tầng

Các biến đặc biệt như `ansible_user`, `ansible_connection`, `ansible_port`, `ansible_python_interpreter`, `ansible_become` và `ansible_become_user` có thể thay đổi cách Ansible kết nối hoặc nâng quyền.

Ví dụ inventory:

```yaml
all:
  children:
    linux:
      hosts:
        app01:
          ansible_host: 192.0.2.20
      vars:
        ansible_connection: ansible.builtin.ssh
        ansible_user: deploy_bot
        ansible_become: true
        ansible_become_user: root
```

Playbook:

```yaml
- name: Chẩn đoán user kết nối
  hosts: linux
  remote_user: operator
  gather_facts: false
  tasks:
    - name: Hiển thị account dự kiến trong inventory
      ansible.builtin.debug:
        msg:
          - "inventory_hostname={{ inventory_hostname }}"
          - "ansible_user={{ ansible_user | default('unset') }}"
          - "become_user={{ ansible_become_user | default('unset') }}"
```

Ở đây `ansible_user: deploy_bot` là biến kết nối và có thể thắng `remote_user: operator`. Cần xem **giá trị hiệu lực của connection variables** và log kết nối nếu có lỗi xác thực. Task `debug` xử lý tại controller nên **không chứng minh** SSH đến host đã thành công; muốn kiểm tra thật cần dùng module/kết nối phù hợp với sự cho phép của tổ chức.

Phân biệt `ansible_become_user` với `ansible_user`: một biến là tài khoản **đăng nhập từ xa**, biến còn lại là tài khoản **sau nâng quyền**. Một task chạy sai user có thể do `become` hoặc role keyword, không phải chỉ `ansible_user`.

## 20. Khi chạy qua AWX/Controller hoặc CI

Trong AWX, sự khác biệt giữa giá trị người viết thấy trong Git và giá trị thực thi thường đến từ:

- Inventory được đồng bộ từ nguồn khác hoặc đang ở phiên bản cũ.
- `extra_vars` của Job Template, Workflow hoặc giá trị được nhập qua Survey/Prompt on Launch.
- Biến host/group cấu hình trong AWX hoặc được inventory source tạo ra.
- Mã playbook ở **Project revision** khác commit trên laptop.
- Execution Environment có phiên bản Ansible/collection/vars plugin khác.
- Credentials liên quan tới kết nối, Vault hoặc môi trường chạy job.
- Một job được launch bằng API kèm các tham số khác với việc bấm Launch thủ công.

Để truy nguyên, ghi lại **Job ID**, **Project/SCM revision**, **Inventory ID**, **Job Template**, **Execution Environment**, các launch inputs đã được phép xem và task đang đọc giá trị. Không nên in toàn bộ `extra_vars` hoặc inventory dump vào logs để điều tra, vì chúng có thể chứa dữ liệu nhạy cảm.

**Cờ `-e` của Ansible khác với lựa chọn UI của AWX nhưng cùng bài toán precedence:** giá trị được cung cấp như extra vars có ưu tiên rất cao. Nếu muốn host_vars luôn quyết định `app_port`, đừng tùy tiện cho phép một survey thay đổi `app_port` mà không quy định rõ cơ chế override.

## 21. Quy trình chẩn đoán sáu bước

```mermaid
flowchart TD
    A["1. Xác định host + play + task<br/>và giá trị kỳ vọng"] --> B["2. Kiểm tra config và<br/>inventory đã nạp"]
    B --> C["3. Đọc biến tại đúng task<br/>debug/assert an toàn"]
    C --> D["4. Dò các định nghĩa trùng tên<br/>theo precedence và scope"]
    D --> E{"5. Có nguồn mạnh hơn<br/>hoặc ghi đè runtime?"}
    E -->|Có| F["Sửa tại nguồn đúng;<br/>tránh -e che lỗi"]
    E -->|Không| G["Kiểm tra Jinja, fact cache,<br/>inventory plugin, revision"]
    F --> H["6. Chạy lại staging và<br/>kiểm tra output/health"]
    G --> H
```

### Bước 1 — Cố định đối tượng điều tra

Ghi `inventory_hostname`, tên play/task, Jinja expression mà module sử dụng và giá trị mong đợi. Nếu nhiều host khác nhau, chọn **một host đại diện** thay vì khởi chạy trên toàn production.

### Bước 2 — Xác minh môi trường đã nạp

```bash
ansible --version
ansible-config dump --only-changed
ansible-inventory -i inventories/lab/hosts.yml --graph
ansible-inventory -i inventories/lab/hosts.yml --host web01 --yaml
```

`ansible-config dump --only-changed` hiển thị **cấu hình Ansible đã thay đổi**, không phải bảng truy vết nguồn của `app_port`. Nó hữu ích khi nghi ngờ `ANSIBLE_CONFIG`, inventory path, vars plugins, hash behaviour, fact cache, interpreter và các options kết nối.

### Bước 3 — Đọc giá trị tại task đang lỗi

Đặt một `debug` ngắn trước task nghi ngờ trong lab/staging; chỉ in tên biến, kiểu và giá trị **không nhạy cảm**. Với secrets, in kiểm tra dạng Boolean hoặc dùng `assert` mà không đưa giá trị ra màn hình.

### Bước 4 — Tìm các định nghĩa cùng tên

Trong repository Git của chính bạn:

```bash
git grep -n 'app_port' -- .
git grep -n 'set_fact\|include_vars\|vars_files' -- .
git grep -n 'extra_vars\|ansible_user' -- .
```

**Giới hạn:** `git grep` chỉ thấy file Git đang được theo dõi. Nó **không thấy** inventory động trả từ cloud, biến cấp qua AWX UI, pipeline secret, file untracked, hoặc fact cache. Dùng kết quả này làm danh sách ứng viên, không phải bằng chứng không tồn tại một nguồn khác.

### Bước 5 — Đọc đúng quy tắc precedence

Kiểm tra lần lượt `-e`, role/include parameters, runtime `set_fact`/`register`, `include_vars`, role vars, play vars, host vars, group vars và role defaults. Với biến kết nối còn phải phân biệt config/CLI/keyword/connection var.

### Bước 6 — Sửa đúng nguồn và xác nhận

Thay đổi một nơi rõ ràng, đọc lại inventory, chạy test và xác nhận module hoặc template thật nhận giá trị mong đợi. Nếu giá trị liên quan tới service/port/credential, thêm assertion hoặc health check sau khi áp dụng thay đổi, thay vì chỉ tin vào output debug.

## 22. Bảo mật khi chẩn đoán biến

Biến Ansible thường chứa những giá trị nhạy cảm:

- `ansible_password`, `ansible_become_password`, Vault password hoặc secret được giải mã.
- API tokens, private keys, cloud credentials, database passwords.
- Inventory hostnames/IPs, địa chỉ nội bộ, endpoint sản phẩm và đường dẫn secret.

**Không làm thế này trong pipeline dùng chung:**

```yaml
- name: Ví dụ cần tránh trong môi trường thật
  ansible.builtin.debug:
    var: hostvars[inventory_hostname]
```

Nó có thể in toàn bộ các biến Ansible có thể truy cập ở host, bao gồm dữ liệu nhạy cảm. Thay vào đó, giới hạn chẩn đoán vào tên biến và trạng thái không tiết lộ bí mật:

```yaml
- name: Xác nhận token đã có mà không in giá trị
  ansible.builtin.assert:
    that:
      - service_token is defined
      - service_token is not none
      - (service_token | length) > 0
    fail_msg: "Thiếu service_token cho task này"
  no_log: true
```

`no_log: true` hạn chế logging của Ansible cho task nhạy cảm, nhưng không đảm bảo mọi callback plugin, debug bên ngoài hoặc hệ thống giám sát khác đều che dữ liệu. Với thông tin mật, dùng Ansible Vault/secret manager và cấp quyền đúng mức; tránh truyền password dưới dạng `-e key=value` vì nó có thể lộ qua lịch sử shell, process arguments hoặc log của runner.

Khi gửi báo cáo lỗi, ghi tên biến, nguồn nghi ngờ, kiểu, host/role/task, ID job và **giá trị được làm mờ**; tuyệt đối không đính kèm nguyên inventory dump chứa credentials.

## 23. Các ngộ nhận và cách sửa

| Ngộ nhận | Giải thích đúng |
| --- | --- |
| “Định nghĩa gần task nhất luôn thắng.” | Cần so precedence và scope; extra vars có thể thắng cả `set_fact`. |
| “`ansible-inventory --host` cho mọi biến của playbook.” | Nó cho lớp inventory đã xử lý, không chạy mọi task/play var/runtime vars. |
| “Chỉ cần thêm `-u` để ghi đè `ansible_user`.” | Connection variable thuộc nhóm biến có precedence cao hơn CLI options. |
| “Đặt trong `role/defaults` là khóa giá trị cho role.” | Defaults có precedence thấp để người dùng tùy biến. |
| “`role/vars` có cùng precedence với defaults.” | Role vars mạnh hơn đáng kể và dễ gây ghi đè khó thấy. |
| “`set_fact` luôn thắng tất cả.” | Extra vars và một số include/role parameters mạnh hơn. |
| “`include_vars` chạy ngay vì file có trong repo.” | Nó chỉ nạp khi task include được thực thi. |
| “Hai dictionary khác cấp sẽ tự gộp từng khóa.” | Mặc định Ansible thay cả dictionary, trừ khi chủ động merge. |
| “`hostvars` luôn bằng các biến của task đang chạy.” | Host scope khác task/play/role scope. |
| “Trong `debug.var` phải dùng `{{ }}`.” | `var` đã ở Jinja2 context; không cần double interpolation. |
| “Đã chạy `--syntax-check` là biết giá trị hiệu lực.” | Syntax check không thay thế chạy task và xem biến thực. |
| “`set_fact cacheable` luôn có cùng precedence giữa các job.” | Fact cache ở lượt sau có precedence thấp hơn biến `set_fact` hiện hành. |
| “Chạy `-vvv` là cách an toàn để xem hết biến.” | Log debug có thể lộ secrets; cần giới hạn và dùng `no_log`. |
| “Hai lần chạy cùng Git commit sẽ có biến giống nhau.” | Inventory, extra vars, fact cache, EE và runtime context vẫn có thể khác. |

## 24. Tình huống thực tế: sửa cổng nhưng cấu hình vẫn dùng giá trị cũ

Giả sử nhóm vận hành có role `web_server` dùng template:

```jinja2
listen {{ app_port }};
```

Trong `group_vars/production.yml` có:

```yaml
---
app_port: 8081
```

Nhưng Job Template AWX đang được launch với extra var:

```yaml
---
app_port: 9090
```

Sau khi merge PR, nhóm nghĩ máy sẽ đổi sang 8081, nhưng template vẫn render 9090.

### Điều tra theo bằng chứng

1. Xác định AWX Job ID đã chạy, Project revision và inventory production thật.
2. Đọc `ansible-inventory --host` ở môi trường tương ứng: nếu host vars không có override, có thể thấy 8081.
3. Thêm một `assert` tại staging trước task template để xác nhận `app_port` có giá trị phù hợp; không cần in mọi biến.
4. Xem extra vars/survey/launch variables được AWX truyền vào job; phát hiện `app_port: 9090`.
5. Đối chiếu precedence: extra vars mạnh hơn group vars, nên **9090 là giá trị hiệu lực** ở task template.
6. Sửa nguồn biến **đúng mục đích**: bỏ override cũ của AWX hoặc chỉnh chính sách survey/launch inputs, không tiếp tục tăng “độ ưu tiên” của group_vars.
7. Test lại trên staging, kiểm tra file cấu hình và listener/service health, sau đó mới rollout theo quy trình phê duyệt.

**Bài học:** bản thân `group_vars/production.yml` có thể hoàn toàn hợp lệ mà không có hiệu lực tại task. Cần đối chiếu cả môi trường điều phối AWX, không chỉ Git.

## 25. Thực hành mở rộng

### Bài tập A — Dự đoán giá trị ở từng lớp

Cho cùng một biến `app_port`:

| Nguồn | Giá trị |
| --- | --- |
| Role defaults | 8080 |
| `group_vars/all` | 8081 |
| `group_vars/web` | 8082 |
| `host_vars/web01` | 8083 |
| Play vars | 8084 |
| `set_fact` sau một task | 8086 |
| `-e` | 8090 |

**Câu hỏi:** `ansible-inventory --host web01` thấy gì? Một task trước `set_fact` thấy gì? Task sau `set_fact` thấy gì? Khi có `-e`, các giá trị đó thay đổi thế nào?

**Gợi ý đáp án:** Inventory thường thấy 8083. Task trước `set_fact` thấy 8084, task sau thấy 8086. Khi truyền `-e '{"app_port": 8090}'`, cả hai task dùng 8090; việc inventory dump có include extra vars hay không phụ thuộc lệnh `ansible-inventory` đã truyền extra vars hay chưa.

### Bài tập B — Nhóm ngang cấp

`web01` thuộc hai nhóm `a_web` và `z_ops` cùng mức, cả hai đặt biến `service_mode` khác nhau. Không có host vars/play vars.

**Câu hỏi:** nguồn nào thắng mặc định? Nếu nâng `ansible_group_priority` của `a_web` cao hơn, kết quả thay đổi thế nào?

**Gợi ý đáp án:** Với priority bằng nhau, nhóm nạp sau theo thứ tự alphabet thường thắng (`z_ops`). Nếu `a_web` có priority cao hơn và đặt đúng trong inventory source, nó được nạp sau và thắng. Nên sửa cấu trúc biến để tránh xung đột nếu có thể.

### Bài tập C — Một dictionary mất khóa

`all` đặt `logging.level=info` và `logging.format=json`; host chỉ đặt `logging.level=debug` dưới cùng dictionary. Sau merge, `logging.format` biến mất.

**Câu hỏi:** vì sao? Khắc phục?

**Gợi ý đáp án:** `hash_behaviour=replace` mặc định làm host dictionary ghi đè toàn bộ. Dùng biến defaults/overrides tách tên và filter `combine(recursive=True)` khi thực sự cần deep merge, hoặc khai báo toàn bộ cấu trúc host mong muốn.

### Bài tập D — Connection user sai

CLI có `-u operator`, playbook có `remote_user: operator`, inventory có `ansible_user: deploy_bot`. SSH đăng nhập bằng `deploy_bot`.

**Câu hỏi:** đây là bug của SSH hay precedence?

**Gợi ý đáp án:** Trước hết là precedence: `ansible_user` là biến kết nối, mạnh hơn CLI option/keyword tương ứng. Cần xác minh inventory và nguồn extra vars trước khi sửa SSH config; điều chỉnh credential/connection var đúng chính sách.

### Bài tập E — Fact cache còn giá trị cũ

Lần chạy trước dùng `set_fact: cacheable: true`; lần sau bỏ task `set_fact` nhưng một giá trị cũ vẫn xuất hiện. 

**Câu hỏi:** điều tra thế nào?

**Gợi ý đáp án:** Kiểm tra cấu hình fact cache, key theo inventory host, thời hạn cache, `gather_facts` và các nguồn có precedence cao hơn; xác định nơi biến được nạp rồi mới làm sạch cache nếu được phép.

## 26. Checklist kiểm tra trước khi đóng sự cố

- [ ] Xác định được host, nhóm, play, task và tên biến bị ảnh hưởng.
- [ ] Ghi nhận môi trường chạy (máy điều khiển/EE, `ansible-core` và config file).
- [ ] Xem đúng inventory sources và chạy `ansible-inventory --host` cho host cụ thể.
- [ ] Đọc biến trong **scope của task thực sự dùng biến**, không chỉ inventory dump.
- [ ] Tìm được tất cả định nghĩa liên quan ở role defaults, group_vars, host_vars, play vars và role vars.
- [ ] Đã rà soát `include_vars`, `vars_files`, `set_fact`, `register` và role/include parameters.
- [ ] Đã kiểm tra `-e`, AWX survey/launch vars, CI inputs hoặc inventory plugin động.
- [ ] Với biến kết nối, đã phân biệt config/CLI/keyword/`ansible_*` variable.
- [ ] Với dictionary, đã kiểm tra replace vs merge; với Jinja, đã kiểm tra thời điểm render.
- [ ] Đã xét fact cache, namespace/hostvars, thứ tự nhóm và biến theo từng host.
- [ ] Không ghi secret, token, password, private key hoặc toàn inventory vào log.
- [ ] Đã sửa ở **nguồn sở hữu đúng** thay vì dùng extra vars che lỗi.
- [ ] Đã thử lại trên lab/staging và xác minh module/template/ứng dụng thực sự nhận giá trị mong đợi.
- [ ] Có PR/Job ID/commit SHA hoặc bản ghi đủ để người khác tái hiện và kiểm toán kết quả.

## Ghi nhớ

- **Giá trị hiệu lực phụ thuộc cả precedence, scope, host và thời điểm task thực thi.**
- **`ansible-inventory --host` cho lớp inventory**; `debug` và `assert` tại task mới cho thấy biến đang được sử dụng trong playbook.
- **Role defaults dễ bị ghi đè**, role vars mạnh hơn, runtime `set_fact`/`register` mạnh hơn nhiều nguồn, **extra vars thường thắng cuối cùng**.
- **`ansible_user` khác `remote_user` và `-u`**: connection variable có precedence riêng theo nhóm biến.
- **Ansible mặc định thay cả dictionary khi ghi đè**, không tự merge các khóa con; `combine` cho phép ghép có chủ đích.
- **Cần dò nguồn chứ không chỉ nhìn giá trị**: inventory, Git, variables động, AWX/CI và facts cache có thể tạo ra cùng một tên biến.
- **Chẩn đoán an toàn**: không debug secrets hay toàn `hostvars`; dùng assertions, mask dữ liệu và chạy trên host thử nghiệm trước.

### Tài liệu tham khảo

- [Ansible — Controlling how Ansible behaves: precedence rules](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html): phân biệt cấu hình, CLI, playbook keywords, variables và extra vars.
- [Ansible — Using variables: variable precedence](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html): bảng ưu tiên chi tiết, phạm vi biến và cách dùng Jinja2.
- [Ansible — How to build your inventory](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_inventory.html): cơ chế gộp nhóm/host, thứ tự inventory sources và `ansible_group_priority`.
- [Ansible — ansible-inventory CLI](https://docs.ansible.com/projects/ansible/latest/cli/ansible-inventory.html): `--graph`, `--host`, `--list`, `--playbook-dir` và giới hạn của `--export`.
- [Ansible — ansible.builtin.debug](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/debug_module.html): `var`, `msg` và verbosity.
- [Ansible — ansible.builtin.assert](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/assert_module.html): kiểm tra điều kiện theo biến thực thi.
- [Ansible — ansible.builtin.set_fact](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/set_fact_module.html): host-level values, fact cache và `cacheable`.
- [Ansible — ansible.builtin.include_vars](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/include_vars_module.html): nạp file ở runtime và namespace `name`.
- [Ansible — ansible.builtin.combine](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/combine_filter.html): merge dictionary và `recursive=True`.
- [Ansible — Variable precedence in reusable roles](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_reuse_roles.html): defaults, vars, role parameters và cách nạp role.
