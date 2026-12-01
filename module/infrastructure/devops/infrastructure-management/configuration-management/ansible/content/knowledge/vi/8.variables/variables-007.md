# Áp dụng thứ tự ưu tiên giữa các nguồn biến

## Mục tiêu bài học

Trong chương **Biến** của Ansible, cùng một tên biến có thể được khai báo ở nhiều nơi: inventory, `group_vars`, `host_vars`, playbook, role, task hoặc dòng lệnh. Sau bài học, bạn có thể:

- Phân biệt **giá trị biến cuối cùng** với nơi khai báo biến và **phạm vi tồn tại** của biến.
- Áp dụng thứ tự ưu tiên từ role defaults, biến inventory, biến play/task, `set_fact` cho đến `--extra-vars`.
- Giải thích việc host nằm trong nhiều group, nhiều inventory source hoặc nhiều play ảnh hưởng đến giá trị thế nào.
- Tái hiện xung đột bằng một ví dụ đầy đủ, có thể chạy **trên control node** để quan sát kết quả mà không cần kết nối máy từ xa.
- Kiểm tra giá trị, kiểu dữ liệu và nguồn ghi đè trước khi đưa biến vào module, template Jinja2 hoặc role triển khai.
- Tránh lỗi ghi đè dictionary ngoài ý muốn, nhầm kiểu dữ liệu và sử dụng extra vars để vượt qua cấu hình kết nối/nâng quyền.

Trong tự động hóa cấu hình hạ tầng, việc chọn đúng giá trị biến quyết định Ansible cài gói nào, triển khai phiên bản nào, kết nối máy nào và render cấu hình gì. Ví dụ, một role mặc định dùng port `8080`, group production định nghĩa `9090`, còn host ngoại lệ dùng `9091`: Ansible phải xác định giá trị hiệu lực **cho từng host, ở đúng task đang thực thi**.

## 1. Vì sao nhiều nguồn có cùng một biến?

Một dự án Ansible thường chia dữ liệu theo vai trò sử dụng:

| Nguồn | Mục đích điển hình | Ví dụ |
| --- | --- | --- |
| `roles/web/defaults/main.yml` | Giá trị mặc định dễ ghi đè của role | `app_port: 8080` |
| `group_vars/all.yml` | Giá trị chung toàn inventory | `timezone: Asia/Ho_Chi_Minh` |
| `group_vars/web.yml` | Biến chung của nhóm máy web | `app_port: 8081` |
| `host_vars/web01.yml` | Ngoại lệ dành riêng một host | `app_port: 8082` |
| `vars:` trong play | Tham số chung của một play | `app_port: 9090` |
| `vars:` trong task hoặc block | Giá trị chỉ áp dụng trong một phạm vi thực thi | `app_port: 9091` |
| `set_fact` | Gán biến trong khi playbook đang chạy | `app_port: 9092` |
| `-e` / `--extra-vars` | Giá trị đầu vào có ưu tiên cao nhất | `app_port=10080` |

Các nguồn này có mục đích khác nhau. **Không nên bắt mọi biến phải được khai báo ở một nơi duy nhất**, nhưng cần có quy tắc rõ ràng về nơi sở hữu giá trị và cách xử lý khi trùng tên.

Giả sử cấu hình module dùng `{{ app_port }}` trong template:

```jinja2
server {
    listen {{ app_port }};
    server_name {{ inventory_hostname }};
}
```

Nếu `app_port` bị ghi đè ngoài dự kiến, template có thể tạo một cấu hình khác dù file template không thay đổi. Bởi vậy, đọc một file `group_vars` riêng lẻ chưa đủ để biết kết quả render cuối cùng.

## 2. Phân biệt phạm vi, thời điểm và mức ưu tiên

Ba khái niệm có quan hệ nhưng không đồng nhất:

- **Phạm vi (scope)**: biến xuất hiện ở play, task, role hay được gắn với host. Biến chỉ có hiệu lực ở nơi mà Ansible cho phép truy cập.
- **Thời điểm (lifecycle)**: biến tồn tại từ lúc inventory được tải, lúc play bắt đầu hay khi một task thực thi như `set_fact` hoặc `register`.
- **Độ ưu tiên (precedence)**: khi cùng một tên có nhiều giá trị đang áp dụng tại task, giá trị nào sẽ thắng.

Ví dụ `vars:` ở một task chỉ có hiệu lực trong task đó; nó không tự biến thành giá trị chung cho toàn bộ play. Ngược lại, `set_fact` thiết lập giá trị gắn với host, có thể được đọc ở task tiếp theo, kể cả play sau trong cùng lượt chạy (nếu host đó còn trong phạm vi).

```text
Tập biến khả dụng tại một task
          │
          ├── Biến từ inventory của host và group
          ├── Biến của play / role / block / task
          ├── Facts, register, set_fact đã có
          └── Extra vars từ dòng lệnh
          │
          ▼
Xác định biến nào đang trong phạm vi
          │
          ▼
Áp dụng variable precedence nếu trùng tên
          │
          ▼
Biểu thức {{ app_port }} nhận giá trị hiệu lực
```

Đặc biệt: một biến có mức ưu tiên cao **chỉ ghi đè khi nó có mặt và có hiệu lực**. Một biến chưa được tạo bởi `set_fact` không thể ảnh hưởng đến các task đã chạy trước nó.

## 3. Thứ tự ưu tiên biến: mô hình tổng quát

Sơ đồ từ thấp đến cao dưới đây cho thấy những nhóm nguồn được dùng nhiều nhất:

```text
              ƯU TIÊN CAO
      ┌────────────────────────────┐
      │ Extra vars (-e)            │
      ├────────────────────────────┤
      │ Tham số include/role       │
      │ set_fact, register         │
      │ include_vars               │
      ├────────────────────────────┤
      │ Biến task và block         │
      │ Role vars                  │
      │ Play vars / vars_files     │
      ├────────────────────────────┤
      │ Host facts                 │
      │ Host vars                  │
      │ Group vars                 │
      ├────────────────────────────┤
      │ Role defaults              │
      └────────────────────────────┘
              ƯU TIÊN THẤP
```

Đây là **sơ đồ rút gọn**, không phải danh sách toàn bộ các mức. Trong mỗi khối còn có quy tắc riêng: `group_vars` tại inventory và tại thư mục playbook, `vars_prompt`, biến của các lần `include`, tham số role và nhiều nguồn khác. Khi hai nguồn sát nhau cùng xuất hiện, phải đối chiếu bảng chính thức thay vì đoán theo sơ đồ.

Một số quan hệ đặc biệt quan trọng:

| Khi trùng tên biến | Giá trị thường có hiệu lực | Vì sao |
| --- | --- | --- |
| Role default và group var | Group var | Role defaults được thiết kế dễ ghi đè |
| Group var và host var | Host var | Biến dành cho host cụ thể ưu tiên hơn group |
| Host var và play `vars` | Play var | Play vars có ưu tiên cao hơn inventory vars |
| Play `vars` và task `vars` | Task var, trong task đó | Biến task áp dụng riêng và có độ ưu tiên cao hơn |
| Play `vars` và `set_fact` đã chạy | Giá trị từ `set_fact` | Biến do `set_fact` tạo có độ ưu tiên cao hơn play vars thông thường |
| `set_fact` và `-e` trùng tên | Extra var | `--extra-vars` đứng cao nhất |
| Biến trong role defaults và role vars cùng tên | Role vars | `vars/main.yml` có ưu tiên cao hơn `defaults/main.yml` |

Một quy tắc học nhanh: **dữ liệu càng cụ thể theo host hoặc càng gần thực thi thường càng có ưu tiên cao**, nhưng đừng thay thế bảng chính thức bằng quy tắc này. Ví dụ role vars có ưu tiên cao hơn play vars thông thường, và extra vars có thể ghi đè cả giá trị do `set_fact` vừa tạo.

Nguồn chính thức: [Using variables — Understanding variable precedence](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html#understanding-variable-precedence).

## 4. Thực hành có thể chạy: group_vars → host_vars → play → task → set_fact

Chúng ta sẽ xây dựng một ví dụ cho hai host **logic** `web01` và `web02`. Để tập trung vào thứ tự ưu tiên, inventory dùng kết nối `local`, không SSH tới máy thật và không yêu cầu có server trùng tên. Đây chỉ là cấu hình dành cho phòng lab, không nên sao chép `ansible_connection: local` cho host production.

### 4.1. Cấu trúc thư mục

```text
ansible-variable-lab/
├── inventory.yml
├── precedence.yml
├── group_vars/
│   ├── all.yml
│   └── web.yml
└── host_vars/
    └── web01.yml
```

Tạo `inventory.yml`:

```yaml
all:
  children:
    web:
      hosts:
        web01:
          ansible_connection: local
        web02:
          ansible_connection: local
```

Tạo `group_vars/all.yml`:

```yaml
app_port: 8000
deploy_env: dev
```

Tạo `group_vars/web.yml`:

```yaml
app_port: 8080
```

Tạo `host_vars/web01.yml`:

```yaml
app_port: 8081
```

Như vậy, mỗi nguồn chỉ chứa dữ liệu cho đúng phạm vi của nó:

- `all.yml` đặt port mặc định chung là `8000`.
- `web.yml` đổi port của nhóm web thành `8080`.
- `web01.yml` đặt ngoại lệ `8081` riêng cho `web01`.
- `web02` không có host var riêng nên kế thừa port từ group `web`.

### 4.2. Playbook kiểm tra

Tạo `precedence.yml`:

```yaml
---
- name: Quan sat gia tri duoc hop nhat tu inventory
  hosts: web
  gather_facts: false

  tasks:
    - name: In bien nhan duoc tu group_va_host
      ansible.builtin.debug:
        msg:
          - "Host={{ inventory_hostname }}"
          - "Environment={{ deploy_env }}"
          - "Inventory app_port={{ app_port }}"
          - "Type={{ app_port | type_debug }}"

- name: Quan sat play vars, task vars va set_fact
  hosts: web
  gather_facts: false

  vars:
    app_port: 9090

  tasks:
    - name: Play vars ghi de bien inventory
      ansible.builtin.debug:
        msg: "Gia tri tai play: {{ app_port }}"

    - name: Bien task chi ghi de trong task nay
      ansible.builtin.debug:
        msg: "Gia tri rieng trong task: {{ app_port }}"
      vars:
        app_port: 9200

    - name: Sau task tren play vars van con
      ansible.builtin.debug:
        msg: "Gia tri tiep theo: {{ app_port }}"

    - name: Gan bien cho host bang set_fact
      ansible.builtin.set_fact:
        app_port: 9091

    - name: Quan sat bien set_fact co hieu luc
      ansible.builtin.debug:
        msg:
          - "Sau set_fact: {{ app_port }}"
          - "Type={{ app_port | type_debug }}"
```

Chạy trong thư mục `ansible-variable-lab`:

```bash
ansible-playbook -i inventory.yml precedence.yml
```

Vì chỉ sử dụng `debug` và `set_fact`, playbook này minh họa quy tắc phân giải biến mà không chỉnh sửa cấu hình managed node. Dù `set_fact` làm thay đổi dữ liệu trong phiên Ansible, nó không tự ghi cấu hình ứng dụng lên máy.

### 4.3. Dự đoán giá trị trước khi chạy

| Vị trí quan sát | web01 | web02 | Giải thích |
| --- | ---: | ---: | --- |
| Play thứ nhất: biến inventory | `8081` | `8080` | Host var của `web01` thắng group; `web02` nhận group var |
| Đầu play thứ hai: play `vars` | `9090` | `9090` | Play var thắng inventory vars |
| Chỉ trong task có `vars: app_port: 9200` | `9200` | `9200` | Task var có hiệu lực tại task đó |
| Task ngay sau task override | `9090` | `9090` | Task var trước không lan sang task khác |
| Task sau `set_fact: app_port: 9091` | `9091` | `9091` | `set_fact` đặt biến gắn với từng host |

Để tự kiểm tra: trước khi chạy, che cột “Giá trị” và tự viết kết quả. Sau khi chạy, so sánh các dòng `debug` trên cả hai host.

**Điểm dễ nhầm:** `set_fact` không chỉ là biến task. Nó thiết lập biến host-level tồn tại cho những task tiếp theo trong cùng lượt chạy. Tuy nhiên, `set_fact` vẫn có thể bị một biến extra vars cùng tên ghi đè, như phần kế tiếp.

## 5. Thêm --extra-vars để kiểm tra ưu tiên cao nhất

Chạy lại cùng playbook, nhưng truyền `app_port` từ CLI:

```bash
ansible-playbook -i inventory.yml precedence.yml \
  -e '{"app_port":10001}'
```

Lần này, **cả hai play đều nhìn thấy `app_port=10001`** trong các task sử dụng biểu thức `{{ app_port }}`:

- Giá trị từ inventory `8000`/`8080`/`8081` bị ghi đè.
- Giá trị từ play `9090` và task `9200` cũng bị ghi đè.
- Task `set_fact` vẫn chạy và cố gán `9091`, nhưng biểu thức `{{ app_port }}` tại task sau vẫn đọc giá trị extra var `10001`.

Kết quả này minh họa quy tắc **extra vars có mức ưu tiên cao nhất**, kể cả khi một tác vụ sau đó gọi `set_fact`. Đừng dựa vào `set_fact` để “khóa” một biến trước giá trị `-e` từ người vận hành hoặc pipeline.

### 5.1. Phân biệt chuỗi và số

Hai câu lệnh sau không hoàn toàn tương đương:

```bash
# Dạng key=value: giá trị là chuỗi
ansible-playbook -i inventory.yml precedence.yml \
  -e 'app_port=10001'

# JSON: giá trị là số nguyên
ansible-playbook -i inventory.yml precedence.yml \
  -e '{"app_port":10001}'
```

Trong trường hợp đầu, `type_debug` thường hiển thị `str`; trường hợp JSON hiển thị `int`. Khi cần đưa port vào phép tính hoặc module có validation kiểu, hãy dùng dữ liệu typed JSON/YAML hoặc chuyển kiểu rõ ràng (`app_port | int`).

### 5.2. Truyền biến từ tệp

Một tệp biến đầu vào có thể dùng cho từng môi trường, ví dụ `vars/release.yml`:

```yaml
deploy_env: staging
app_port: 10080
feature_enabled: false
```

Dùng:

```bash
ansible-playbook -i inventory.yml precedence.yml \
  -e @vars/release.yml
```

`@` yêu cầu Ansible đọc dữ liệu từ tệp. Khi tệp ở dạng YAML hoặc JSON, kiểu số, boolean, list và dictionary được giữ theo cách diễn giải của định dạng đó. Đường dẫn được giải quyết theo ngữ cảnh chạy lệnh; trong CI, nên xác định rõ thư mục làm việc.

Nếu cung cấp nhiều `-e` và có khóa trùng nhau, thứ tự cung cấp **trong cùng nhóm extra vars** cũng ảnh hưởng đến giá trị cuối. Ví dụ:

```bash
ansible-playbook -i inventory.yml precedence.yml \
  -e @vars/release.yml \
  -e '{"app_port":10081}'
```

`10081` ghi đè `10080` trong tệp. Với các biến không trùng tên, Ansible vẫn nạp các giá trị còn lại từ tệp.

## 6. Thứ tự ưu tiên riêng trong inventory

Trong inventory, một host có thể thuộc nhiều group. Khi hợp nhất group và host vars, quan hệ thường gặp từ thấp lên cao là:

```text
group all
   <
group cha
   <
group con
   <
host
```

Ví dụ: `all` có `app_port=8000`, group `web` có `8080`, `web01` có `8081`. Dù `host_vars/web01.yml` được đọc trước hay sau một số group vars trong quá trình tải inventory, **biến host có ưu tiên cao hơn biến group** khi phân giải cùng tên.

### 6.1. Hai group ngang cấp cùng khai báo một biến

Giả sử `web01` vừa thuộc `app`, vừa thuộc `monitoring`, và cả hai group đều đặt `log_level`. Nếu các group có cùng mức ưu tiên, Ansible thường hợp nhất theo **thứ tự tên group**; group được xử lý sau có thể ghi đè biến cùng tên.

Có thể quy định rõ group nào ưu tiên hơn bằng `ansible_group_priority`. Ví dụ một nguồn inventory riêng:

```yaml
all:
  children:
    app:
      vars:
        log_level: info
      hosts:
        web01:
          ansible_connection: local
    monitoring:
      vars:
        ansible_group_priority: 20
        log_level: warning
      hosts:
        web01:
```

Ở đây `monitoring` có priority cao hơn mặc định `1`, nên `log_level` của `monitoring` sẽ thắng khi xung đột với `app`. `ansible_group_priority` phải được định nghĩa trong **inventory source** để Ansible dùng khi đang tải group; đặt nó vào `group_vars/` có thể quá muộn cho việc quyết định thứ tự nạp biến group.

Khi một host thuộc nhiều group, đừng dựa vào sự trùng hợp theo tên để quyết định cấu hình bảo mật hoặc production. Nên tổ chức group rõ ràng, hạn chế cùng một biến quan trọng xuất hiện ở các group ngang cấp, và xác thực giá trị cuối trên từng host.

### 6.2. Nhiều inventory source có cùng host

Ansible có thể nhận nhiều `-i`:

```bash
ansible-inventory \
  -i inventory/base.yml \
  -i inventory/overrides.yml \
  --host web01 --yaml
```

Nếu hai nguồn cùng đặt `web01.app_port` **ở cùng cấp host**, nguồn được nạp sau thường cung cấp giá trị có hiệu lực. Tuy nhiên, nếu một nguồn đặt `web01.app_port` ở cấp host và nguồn kia chỉ đặt `web.app_port` ở cấp group, **host var vẫn thắng** dù nguồn group được nạp sau.

Cần phân biệt:

| Yếu tố | Ý nghĩa |
| --- | --- |
| **Độ ưu tiên của nguồn biến** | Host vars cao hơn group vars; play vars cao hơn inventory |
| **Thứ tự nạp trong cùng cấp** | Có thể quyết định giá trị cuối nếu hai nguồn ngang cấp cùng đặt một khóa |
| **Tên host inventory** | Dùng để hợp nhất định nghĩa host; khác `ansible_host` là địa chỉ kết nối |
| **Nguồn biến ngoài inventory** | Play/role/task/extra vars có thể ghi đè kết quả đã thấy từ inventory |

Đọc kết quả bằng `ansible-inventory --host` là bước hữu ích, nhưng nó chỉ phản ánh các biến mà quá trình tải inventory/vars tương ứng đã biết. Nó **không mô phỏng** mọi biến cấp play, task, `set_fact` sau này hoặc `--extra-vars` trong một lượt chạy playbook thực tế.

## 7. Role defaults và role vars: thiết kế role có thể tái sử dụng

Một role thường có hai nơi khai báo biến quan trọng:

```text
roles/
└── webserver/
    ├── defaults/
    │   └── main.yml
    ├── vars/
    │   └── main.yml
    └── tasks/
        └── main.yml
```

Với `roles/webserver/defaults/main.yml`:

```yaml
web_listen_port: 8080
web_document_root: /srv/www
```

Các giá trị trong `defaults/main.yml` có độ ưu tiên **thấp**. Người dùng role có thể ghi đè `web_listen_port` bằng inventory, play vars hoặc extra vars mà không sửa mã nguồn role.

Ngược lại, `roles/webserver/vars/main.yml`:

```yaml
web_package_name: nginx
```

Biến role trong `vars/main.yml` có độ ưu tiên **cao hơn play vars thông thường và nhiều nguồn inventory**. Vì thế:

- Dùng **defaults** cho tham số mà người gọi role nên được phép cấu hình.
- Dùng **vars** cho giá trị nội bộ ít cần người dùng thay đổi, nhưng vẫn hiểu rằng extra vars hoặc nguồn cao hơn có thể ghi đè khi trùng tên.
- Dùng tên biến có namespace (`web_listen_port`, `web_package_name`) để giảm va chạm giữa các roles/collections.

Nếu một role dự định cho người dùng thay đổi `web_package_name` tùy hệ điều hành nhưng lại khóa nó trong role vars, người gọi có thể thấy biến từ `group_vars` không có tác dụng. Giải pháp hợp lý thường là chuyển tham số ra role defaults hoặc thiết kế một giao diện biến rõ ràng, thay vì buộc mọi người dùng phải thêm `-e` để thắng biến role.

Lưu ý về **tham số truyền khi gọi role**: khi truyền biến trực tiếp cho một lần gọi role hoặc `include_role`, các tham số ấy cũng có thứ tự ưu tiên riêng; cần phân biệt chúng với `defaults/main.yml` và `vars/main.yml`. Chỉ nên tham chiếu bảng precedence chính thức nếu thiết kế có nhiều lớp role/include.

## 8. Biến của play, block và task: hiệu lực theo ngữ cảnh

Một playbook có thể cần giá trị mặc định cho toàn bộ play, nhưng một task riêng cần ngoại lệ.

```yaml
---
- name: Pham vi cua bien
  hosts: web
  gather_facts: false

  vars:
    log_level: info

  tasks:
    - name: Gia tri trong play
      ansible.builtin.debug:
        msg: "Play log_level={{ log_level }}"

    - name: Gia tri chi trong block
      vars:
        log_level: warning
      block:
        - name: Task thuoc block
          ansible.builtin.debug:
            msg: "Block log_level={{ log_level }}"

    - name: Gia tri sau block
      ansible.builtin.debug:
        msg: "Play log_level={{ log_level }}"
```

Nếu không có nguồn cao hơn cùng tên, kết quả tương ứng là `info` → `warning` → `info`. Biến khai báo ở block chỉ áp dụng cho các task thuộc block đó, và không tự thay đổi giá trị play var sau khi ra khỏi block.

Một task riêng có thể thêm:

```yaml
- name: Gia tri rieng cho task
  ansible.builtin.debug:
    msg: "Task log_level={{ log_level }}"
  vars:
    log_level: debug
```

Khi một extra var `log_level=critical` được truyền qua `-e`, cả play, block và task trong ví dụ sẽ đọc `critical` nếu đang tham chiếu cùng tên biến: extra vars luôn có ưu tiên cao nhất.

**Lưu ý cú pháp:** `vars` dưới một task/block là nơi khai báo biến theo ngữ cảnh, còn `vars` dưới play khai báo biến dùng trong play. Đừng nhầm vị trí thụt dòng YAML: cấu trúc sai có thể làm task không hợp lệ hoặc đặt biến ở phạm vi không mong muốn.

## 9. Facts, register, set_fact và thời điểm tồn tại

Ansible còn tạo biến trong lúc thực thi:

- `ansible.builtin.setup` hoặc `gather_facts: true` thu thập facts hệ thống.
- `register` lưu kết quả của một task (ví dụ `stdout`, `rc`, `changed`).
- `ansible.builtin.set_fact` tính một giá trị và gắn nó với host cho các task tiếp theo.

Ví dụ:

```yaml
---
- name: Quan sat register va set_fact
  hosts: web
  gather_facts: false

  tasks:
    - name: Lay mot chuoi minh hoa
      ansible.builtin.command:
        argv: ["/usr/bin/printf", "hello"]
      register: greeting_result
      changed_when: false

    - name: Tao bien tu output
      ansible.builtin.set_fact:
        greeting: "{{ greeting_result.stdout }}"

    - name: Hien thi bien da tao
      ansible.builtin.debug:
        msg: "Greeting={{ greeting }}"
```

Các host trong lab dùng `ansible_connection: local` nên lệnh `/usr/bin/printf` được thực thi trên control node POSIX, **chỉ khi đường dẫn này tồn tại**. Nếu đang sử dụng môi trường khác, hãy dùng lệnh tương ứng. Ví dụ này được đưa ra để minh họa thời điểm `register`/`set_fact` được tạo; đối với bài thực hành precedence chính ở mục 4, bạn không cần chạy lệnh hệ thống.

Một task chạy trước `set_fact` không thể đọc biến `greeting` từ task `set_fact` tương lai, trừ khi có nguồn khác đã định nghĩa nó. Giá trị được gắn với từng host nên không nên giả định `web01` và `web02` luôn cùng giá trị khi các task thực tế trả kết quả khác nhau.

### Vì sao cacheable thay đổi cách suy luận giữa các lượt chạy?

Nếu dùng:

```yaml
- name: Tao fact co the luu cache
  ansible.builtin.set_fact:
    cacheable: true
    deployment_id: "release-42"
```

Ansible có thể tạo cả biến `set_fact` có ưu tiên cao cho lượt chạy hiện tại và bản dữ liệu `ansible_facts` phục vụ fact cache có mức ưu tiên thấp hơn khi được nạp lại. Muốn persist sang lượt chạy khác còn cần cấu hình fact cache phù hợp; `cacheable: true` một mình không đảm bảo dữ liệu được giữ qua mọi lần chạy.

Vì vậy, nếu giá trị `deployment_id` bất ngờ khác nhau giữa hai lượt chạy, cần kiểm tra: liệu có extra vars, host vars, facts lưu cache, task `set_fact` hay bước thu thập facts ghi đè hay không. Đừng mặc định kết quả từ phiên trước sẽ có cùng độ ưu tiên trong phiên hiện tại.

## 10. Dictionary: trùng tên thường là thay thế, không hợp nhất sâu

Một lỗi phổ biến là kỳ vọng Ansible tự gộp các khóa con của một dictionary ở nhiều nguồn.

Giả sử role defaults có:

```yaml
app_config:
  port: 8080
  timeout: 10
  tls:
    enabled: false
    verify_peer: true
```

Trong `group_vars/production.yml` có:

```yaml
app_config:
  tls:
    enabled: true
```

Với hành vi mặc định **thay thế dictionary** khi trùng tên (`hash_behaviour=replace`), biến `app_config` từ nguồn có ưu tiên cao hơn có thể chỉ còn:

```yaml
app_config:
  tls:
    enabled: true
```

Những khóa `port`, `timeout` và `tls.verify_peer` có thể bị mất. Nếu template sau đó dùng `app_config.port`, tác vụ có thể thất bại vì khóa không còn tồn tại.

Không nên phụ thuộc vào cấu hình `hash_behaviour=merge` toàn cục để thiết kế role. Một cách rõ ràng hơn là đặt tên hai dictionary khác nhau rồi gộp **có chủ đích** bằng Jinja2 filter `combine`:

```yaml
---
- name: Gop cau hinh co chu dich
  hosts: web
  gather_facts: false

  vars:
    app_config_defaults:
      port: 8080
      timeout: 10
      tls:
        enabled: false
        verify_peer: true

    app_config_override:
      tls:
        enabled: true

  tasks:
    - name: Hien thi dictionary sau khi combine
      ansible.builtin.debug:
        msg: >-
          {{
            app_config_defaults
            | combine(app_config_override, recursive=True)
          }}
```

Với `recursive=True`, kết quả dự kiến giữ `port: 8080`, `timeout: 10` và `tls.verify_peer: true` đồng thời dùng `tls.enabled: true`. Các list bên trong dictionary có quy tắc xử lý riêng; nếu cần gộp list, xem tham số `list_merge` của `combine` và xác định rõ hành vi mong muốn.

Cách này làm ranh giới giữa **mặc định** và **ghi đè** dễ đọc, dễ kiểm thử trong roles, template Jinja2 và pipeline.

Tài liệu: [Ansible — Combining dictionaries](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_filters.html#combining-and-selecting-data).

## 11. Phân biệt variable precedence với cấu hình và keyword

Không phải mọi thứ trong Ansible đều là **biến**. Ví dụ:

- `ansible.cfg` chứa các giá trị cấu hình mặc định của Ansible.
- Tùy chọn CLI như `-u`, `-i`, `-b` quyết định tham số cho lần chạy.
- Keyword playbook như `remote_user:`, `become:`, `connection:` áp dụng trong play.
- Biến kết nối như `ansible_user`, `ansible_become`, `ansible_connection` có thể ghi đè thiết lập tương ứng ở các mức khác.

Với các thiết lập kết nối và nâng quyền, thứ tự nhóm nguồn nói chung thường là:

```text
Configuration settings < CLI options < Playbook keywords < Variables
```

Điều này có nghĩa truyền một biến đặc biệt như `ansible_user` qua extra vars có thể ảnh hưởng người dùng SSH mà Ansible chọn, ngay cả khi playbook có keyword `remote_user` hoặc CLI có `-u`.

Ví dụ (minh họa, chỉ dùng với host hợp lệ):

```bash
ansible-playbook -i inventory.yml deploy.yml \
  -u deploy \
  -e 'ansible_user=automation'
```

Biến `ansible_user` được truyền qua `-e` có thể làm Ansible kết nối bằng `automation` thay vì giá trị của `-u deploy`. Đây là **ưu tiên biến kết nối**, không phải tất cả tham số CLI đều có thể được thay bằng một biến tùy ý.

Một trường hợp dễ gây lỗi vận hành là đặt `ansible_become: false` trong extra vars trong khi play yêu cầu `become: true`. Dựa trên variable precedence, biến có thể tắt cơ chế nâng quyền và dẫn tới lỗi quyền truy cập. Không cho đầu vào tùy ý ghi đè những tên `ansible_*` quan trọng nếu pipeline chỉ cần nhận tham số nghiệp vụ.

Nguồn: [Ansible — Controlling how Ansible behaves: precedence rules](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html).

## 12. Cách xác minh giá trị hiệu lực trên từng host

### 12.1. Kiểm tra dữ liệu đã hợp nhất từ inventory

```bash
ansible-inventory -i inventory.yml --graph

ansible-inventory -i inventory.yml \
  --host web01 --yaml

ansible-inventory -i inventory.yml \
  --host web02 --yaml
```

Với các tệp `group_vars` và `host_vars` ở mục 4, kết quả kiểm tra theo host phải cho thấy:

- `web01.app_port=8081`.
- `web02.app_port=8080`.
- Cả hai nhận `deploy_env=dev`.

`ansible-inventory --host` rất hữu ích để xem giá trị **sau khi tải inventory và các biến liên quan**. Nhưng nó không biết task vars, play vars hay một `set_fact` chưa chạy, nên không thể dùng làm bằng chứng duy nhất cho giá trị **ở thời điểm task thực thi**.

### 12.2. Kiểm tra ngay tại task bằng debug

```yaml
- name: Kiem tra bien truoc khi su dung
  ansible.builtin.debug:
    msg:
      - "Host={{ inventory_hostname }}"
      - "app_port={{ app_port }}"
      - "Type={{ app_port | type_debug }}"
```

Dùng `debug` có kiểm soát khi cần biết giá trị được giải quyết ở thời điểm chạy. `type_debug` giúp phân biệt port là số nguyên hay chuỗi khi đến từ `-e 'app_port=8080'`, JSON/YAML hoặc inventory INI.

Với biến bắt buộc, nên xác thực trước tác vụ cấu hình:

```yaml
- name: Xac thuc cong ket noi
  ansible.builtin.assert:
    that:
      - app_port is defined
      - (app_port | string) is match('^[0-9]+$')
      - (app_port | int) >= 1
      - (app_port | int) <= 65535
    fail_msg: "app_port phai la so nguyen hop le trong khoang 1-65535."
```

Ví dụ trên sử dụng điều kiện phù hợp với nhiều kiểu đầu vào, nhưng nếu module cuối yêu cầu kiểu `int`, vẫn cần chuyển kiểu có chủ đích. Đối với tham số boolean, nên truyền JSON/YAML với kiểu boolean thật; chuỗi `"false"` từ `key=value` có thể dẫn tới điều kiện sai nếu dùng trực tiếp như một truthy string.

### 12.3. Kiểm tra trước khi thực hiện thay đổi

```bash
# Kiểm tra tập host sẽ được chọn
ansible-playbook -i inventory.yml precedence.yml --list-hosts

# Kiểm tra cú pháp playbook
ansible-playbook -i inventory.yml precedence.yml --syntax-check

# Chạy thử logic giải quyết biến ở một host
ansible-playbook -i inventory.yml precedence.yml \
  --limit web01 \
  -e '{"app_port":10001}'
```

Khi chuyển từ lab sang playbook thay đổi hệ thống, chạy `--check` và `--diff` ở nơi module hỗ trợ:

```bash
ansible-playbook -i production-inventory.yml deploy.yml \
  --limit web01 \
  -e @vars/staging.yml \
  --check --diff
```

Đường dẫn production và staging trong lệnh trên là **chỗ minh họa**, không phải file đã tạo ở bài này. Chỉ chạy khi thực sự có các file, quyền quản lý và tập host phù hợp. `--check` không thực thi mọi module theo cách mô phỏng; `--diff` cũng có thể hiển thị dữ liệu bí mật. Thực hành tốt là kiểm tra đúng tập host, đúng biến và đúng quyền trước khi chạy thật.

## 13. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| Sửa `group_vars/web.yml` nhưng port trên `web01` không đổi | `host_vars/web01.yml` khai báo cùng tên, có ưu tiên cao hơn | Xem `ansible-inventory --host web01`, thống nhất nơi đặt port |
| Sửa `host_vars` nhưng play vẫn dùng giá trị khác | Play vars, role vars hoặc nguồn cao hơn ghi đè | Dùng `debug` ở task để xem giá trị hiệu lực, tìm các khai báo cùng tên |
| `set_fact` gán port mới nhưng `debug` vẫn hiện port cũ | `-e` đã truyền biến cùng tên | Kiểm tra extra vars và bỏ nguồn ghi đè không mong muốn |
| Biến task thay đổi ở task đầu nhưng task sau không giữ | `vars` cấp task chỉ có phạm vi task | Dùng `set_fact` nếu thực sự cần lưu biến cho các task sau |
| Trùng biến giữa hai group ngang cấp | Thứ tự nạp group hoặc `ansible_group_priority` | Đặt quy tắc rõ ràng và kiểm tra trên host |
| Trùng biến trong hai nguồn inventory | Thứ tự `-i` khác nhau; host và group có precedence khác | Kiểm tra `-i`, `--host` và mức định nghĩa biến |
| `app_config.port` đột nhiên undefined | Dictionary bị thay thế bởi nguồn ưu tiên cao hơn | Xem toàn bộ dictionary và chủ động `combine(recursive=True)` |
| `app_port` là chuỗi khi cần số | `-e 'app_port=8080'` truyền chuỗi | Sử dụng typed JSON/YAML hoặc `| int` khi cần |
| `when: feature_enabled` chạy dù khai báo `feature_enabled=false` | Biến là chuỗi `"false"` không rỗng | Dùng boolean thật, xác thực kiểu |
| `ansible_user` khác tài khoản mong đợi | Biến kết nối ghi đè keyword hoặc CLI | Kiểm tra `ansible_user` từ inventory/extra vars |
| Debug vô tình hiện secret | In biến nhạy cảm hoặc cả `hostvars` | Hạn chế debug; dùng Vault, `no_log` và kiểm soát log |
| `ansible-inventory` đúng nhưng playbook sai | Nguồn ở play, task, role, set_fact hoặc extra vars ghi đè | Kiểm tra tại task đang chạy và thứ tự các nguồn |

**Nguyên tắc chẩn đoán:** Hỏi *“Biến nào được dùng ở task này trên host này, và nguồn có ưu tiên cao nhất đang cung cấp giá trị là gì?”* thay vì chỉ hỏi *“File nào định nghĩa biến?”*

## 14. Bảo mật và khả năng tái lập khi làm việc với biến

Trong một hệ thống có roles, collections, nhiều inventory và pipeline, thứ tự ưu tiên biến cần được thiết kế để **có thể dự đoán và kiểm toán**:

1. Giữ **role defaults** cho tham số cho phép người dùng tùy chỉnh, và đặt tên biến riêng theo role.
2. Dùng **group_vars/host_vars** cho giá trị môi trường và ngoại lệ host; hạn chế định nghĩa cùng tên tràn lan.
3. Chỉ dùng **play/task vars** khi phạm vi áp dụng thực sự ngắn và rõ ràng.
4. Dùng **set_fact** cho giá trị được tính trong lúc chạy, thay vì cố ghi đè một extra var đã được cấp từ đầu.
5. Hạn chế **extra vars** vào các tham số đầu vào được cho phép, có validation, đặc biệt đối với tên group, tên host, port và phiên bản triển khai.
6. Dùng **Ansible Vault** hoặc hệ quản lý bí mật phù hợp cho mật khẩu/token; không đưa giá trị nhạy cảm trực tiếp lên `-e 'password=...'`, vì có thể lộ trong lịch sử shell, danh sách tiến trình hoặc log CI/CD.
7. Trước khi triển khai, ghi nhận **inventory, phiên bản role/collection, bộ biến không nhạy cảm và tập host** đã được xác minh để tái lập và chẩn đoán khi cần.

Thứ tự ưu tiên là một phần của cơ chế thiết kế cấu hình, không phải công cụ để vượt qua giới hạn truy cập. Khi extra vars có thể thay đổi `ansible_connection`, `ansible_user` hoặc `ansible_become`, cần hạn chế ai được phép cấp các biến này.

## 15. Bài thực hành và câu hỏi tự kiểm tra

### Bài thực hành 1: dự đoán kết quả

Từ cấu trúc ở mục 4, không dùng `-e`, hãy dự đoán:

| Ngữ cảnh | Giá trị `app_port` dự kiến |
| --- | --- |
| `web01` ở play đọc inventory | `8081` |
| `web02` ở play đọc inventory | `8080` |
| Cả hai ở đầu play có `vars: app_port: 9090` | `9090` |
| Cả hai trong task `vars: app_port: 9200` | `9200` |
| Task sau task override, trước `set_fact` | `9090` |
| Task sau `set_fact: app_port: 9091` | `9091` |

Chạy playbook và đối chiếu kết quả thực tế với từng hàng.

### Bài thực hành 2: thay nguồn có độ ưu tiên cao

Thực hiện các lượt chạy:

```bash
# Không có extra vars
ansible-playbook -i inventory.yml precedence.yml

# Extra vars kiểu chuỗi
ansible-playbook -i inventory.yml precedence.yml -e 'app_port=10001'

# Extra vars kiểu số nguyên
ansible-playbook -i inventory.yml precedence.yml -e '{"app_port":10001}'
```

Ghi lại tại mỗi task: giá trị `app_port`, kiểu dữ liệu của nó và nguồn nào có hiệu lực. Giải thích tại sao `set_fact` vẫn được thực thi nhưng không thể thắng `-e`.

### Bài thực hành 3: kiểm tra dictionary

Tạo hai dictionary `app_config_defaults` và `app_config_override` trong play, thử in kết quả của:

```jinja2
{{ app_config_defaults | combine(app_config_override, recursive=True) }}
```

Thay đổi `tls.enabled` trong override, kiểm tra `tls.verify_peer` và `port` vẫn còn. Sau đó thử thay cả hai dictionary bằng **cùng một tên biến** ở hai mức ưu tiên để quan sát hiện tượng thay thế.

### Câu hỏi tự kiểm tra

1. Tại sao `role defaults` thường là nơi thích hợp cho tham số của role mà người dùng cần thay đổi?
2. Khi group `web` đặt `app_port: 8080` và `host_vars/web01.yml` đặt `8081`, host `web01` nhận giá trị nào?
3. Nếu play có `vars: app_port: 9090`, tại sao port từ inventory có thể không còn hiệu lực?
4. Task vars khác `set_fact` về phạm vi và vòng đời như thế nào?
5. Điều gì xảy ra khi `set_fact` và `--extra-vars` cùng đặt `app_port`?
6. `ansible_group_priority` cần đặt ở đâu, và nó giải quyết xung đột nào?
7. Vì sao có thể thấy `app_config.tls.enabled` nhưng mất `app_config.port` khi ghi đè dictionary?
8. Khi nào `ansible-inventory --host` là đủ, và khi nào cần `debug` ngay tại task?
9. Tại sao truyền `-e 'enabled=false'` có thể gây sai điều kiện boolean?
10. Vì sao phải cẩn trọng khi người dùng pipeline có quyền truyền tùy ý các biến `ansible_*`?

**Tiêu chí hoàn thành:** Bạn dự đoán đúng giá trị và kiểu dữ liệu của biến trong từng ngữ cảnh, tái hiện được ít nhất một trường hợp bị ghi đè và biết cách xác thực kết quả trước khi playbook thay đổi cấu hình thực tế.

## Tài liệu tham khảo

- [Ansible — Using variables và variable precedence](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html)
- [Ansible — How to build your inventory; how variables are merged](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_inventory.html)
- [Ansible — General precedence rules](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html)
- [Ansible — The set_fact module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/set_fact_module.html)
- [Ansible — Jinja2 filters, combine và data types](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_filters.html)
- [Ansible — Debug module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/debug_module.html)
- [Ansible — Check mode và diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)

