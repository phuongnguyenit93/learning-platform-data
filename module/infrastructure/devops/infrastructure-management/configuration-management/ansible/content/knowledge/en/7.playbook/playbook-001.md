# Cấu trúc YAML của playbook, play và danh sách task trong Ansible

Ansible tự động hóa cấu hình hạ tầng thông qua các **playbook**: tệp YAML mô tả máy nào cần quản lý và những tác vụ nào cần thực hiện trên các máy đó. Thay vì đăng nhập từng máy để cài phần mềm, sửa tệp hay khởi động dịch vụ, người vận hành khai báo trạng thái mong muốn trong playbook, sau đó dùng Ansible để áp dụng cho nhóm máy được chọn từ inventory.

Để đọc, viết và kiểm tra playbook đúng, trước hết cần phân biệt ba cấp cấu trúc: **playbook → play → task**. Đây là nền tảng để tiếp tục học module, biến Jinja2, inventory, roles, collections, handlers và các cơ chế kiểm tra thay đổi trước khi chạy.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích playbook, play và task khác nhau thế nào và quan hệ giữa chúng.
- Đọc đúng cấu trúc YAML gồm danh sách (sequence), đối tượng ánh xạ (mapping), lồng cấp và thụt dòng.
- Viết một playbook có `hosts`, `gather_facts`, `vars` và `tasks`.
- Nhận biết tác vụ gọi module Ansible qua tên đầy đủ của collection (FQCN).
- Hiểu khi nào cần nhiều play, và vị trí của `handlers`, `pre_tasks`, `post_tasks` cùng các điều kiện ở cấp task.
- Dùng `ansible-playbook --syntax-check`, `--list-hosts` và `--list-tasks` để kiểm tra trước khi thực thi.

## 1. Ba cấp cấu trúc: playbook, play và task

Một playbook là **tài liệu YAML có phần tử gốc là một danh sách các play**. Mỗi play chỉ ra tập host mục tiêu và những công việc cần chạy trên tập host đó. Trong một play, `tasks` là danh sách tác vụ theo trình tự khai báo.

```text
playbook.yml                     # Một tệp playbook
|
+-- Play 1                      # Một phần tử của danh sách YAML gốc
|   +-- name
|   +-- hosts                   # Nhóm/host được chọn từ inventory
|   +-- gather_facts, vars, ...
|   +-- tasks                   # Danh sách các task
|       +-- Task 1             # Gọi một module/action
|       +-- Task 2
|       +-- Task 3
|
+-- Play 2                      # Có thể chọn nhóm host khác
    +-- hosts
    +-- tasks
        +-- Task 1
        +-- Task 2
```

| Cấp | Hình dạng dữ liệu YAML | Trách nhiệm |
| --- | --- | --- |
| **Playbook** | Danh sách (`- ...`) ở cấp gốc. | Gom một hay nhiều play thành quy trình tự động hóa. |
| **Play** | Một mapping nằm trong danh sách playbook. | Khai báo tập host và ngữ cảnh thực thi: quyền, biến, facts, tasks, handlers... |
| **Task** | Một mapping nằm trong danh sách `tasks`. | Gọi một module/action với tham số, có thể có điều kiện, vòng lặp, đăng ký kết quả... |

Ví dụ tối giản:

```yaml
---
- name: Kiem tra web servers
  hosts: web
  gather_facts: false
  tasks:
    - name: Hien thi ten host hien tai
      ansible.builtin.debug:
        msg: "Dang xu ly {{ inventory_hostname }}"
```

Hãy đọc ví dụ **từ ngoài vào trong**:

1. `---` đánh dấu bắt đầu tài liệu YAML; có thể bỏ trong nhiều trường hợp, nhưng thường nên giữ để dễ đọc.
2. Dấu `-` ở trước `name: Kiem tra web servers` bắt đầu **play thứ nhất** của playbook.
3. `hosts: web` yêu cầu Ansible chọn các máy thuộc nhóm `web` từ inventory.
4. `gather_facts: false` tắt bước thu thập thông tin máy đích tự động cho play này.
5. `tasks:` mở ra **một danh sách**; dấu `-` ở dưới nó mở đầu một task.
6. `ansible.builtin.debug` là tên module; `msg` là tham số của module.
7. `{{ inventory_hostname }}` là biểu thức Jinja2 tham chiếu tên host hiện tại trong inventory.

Lệnh `debug` trong ví dụ chỉ in thông báo. Playbook này không cần SSH để chạy module trên máy đích cho tác vụ `debug` đơn thuần, nhưng Ansible vẫn cần phân giải host từ inventory và có thể cần kết nối đối với các module khác hoặc bước thu thập facts nếu được bật.

## 2. Những quy tắc YAML quyết định cấu trúc

Ansible đọc playbook theo quy tắc YAML. **Thụt dòng là cú pháp**, không phải trang trí. Đặt sai một cấp có thể khiến task trở thành thuộc tính của play, khiến biến được hiểu sai hoặc làm parser báo lỗi.

### 2.1. Mapping và sequence

**Mapping** dùng các cặp khóa và giá trị `key: value`, chẳng hạn:

```yaml
hosts: web
gather_facts: false
become: true
```

**Sequence** dùng các dấu `-` ở cùng cấp:

```yaml
- nginx
- curl
- git
```

Một playbook kết hợp cả hai: phần gốc là sequence của play; mỗi play là mapping; trường `tasks` chứa sequence các mapping task.

```yaml
---
- name: Play dau tien
  hosts: web
  tasks:
    - name: Task A
      ansible.builtin.debug:
        msg: A
    - name: Task B
      ansible.builtin.debug:
        msg: B
```

Trong ví dụ trên có **một play và hai task**, vì chỉ có một dấu `-` ở cấp gốc, nhưng có hai dấu `-` nằm dưới `tasks:`.

### 2.2. Thụt dòng và dấu hai chấm

Nên dùng **hai dấu cách cho mỗi cấp**, giữ nhất quán trong cả tệp. Không dùng tab để thụt dòng YAML.

```yaml
---
- name: Vi du thut dong dung
  hosts: all
  tasks:
    - name: In thong bao
      ansible.builtin.debug:
        msg: "Xin chao"
```

Quan hệ cấp bậc ở đây là:

- `name`, `hosts`, `tasks` cùng cấp bên trong play.
- `- name: In thong bao` nằm trong danh sách `tasks`.
- `ansible.builtin.debug` là một khóa của task, ngang cấp với `name`.
- `msg` là tham số bên trong module `ansible.builtin.debug`.

Với mapping, thông thường cần dấu cách sau `:`. Dùng dấu nháy khi một chuỗi có ký tự đặc biệt dễ gây hiểu nhầm (như `:` theo sau bởi dấu cách hoặc `#`), hoặc khi muốn biểu diễn rõ một giá trị là chuỗi. Giá trị `true`/`false` dạng boolean phải được phân biệt với chuỗi `"true"`/`"false"`.

### 2.3. Comment, chuỗi và biểu thức Jinja2

```yaml
---
- name: Vi du YAML va Jinja2
  hosts: all
  gather_facts: false  # Khong thu thap facts o dau play
  vars:
    app_name: "website"
    app_port: 8080
  tasks:
    - name: In cau hinh ung dung
      ansible.builtin.debug:
        msg: "{{ app_name }} su dung cong {{ app_port }}"
```

Ở đây, `vars` là **mapping** đặt tên biến; `tasks` là **sequence** các tác vụ. `{{ ... }}` được Ansible dựng thành giá trị bằng Jinja2 tại thời điểm thích hợp. Khi một giá trị YAML bắt đầu trực tiếp bằng `{{`, nên đặt toàn bộ giá trị trong dấu nháy như ví dụ để YAML parser không hiểu nhầm dấu ngoặc nhọn.

Không nên đặt mật khẩu, token hoặc khóa bí mật dạng văn bản rõ trong `vars` của playbook được lưu vào Git. Có thể quản lý thông tin nhạy cảm qua Ansible Vault hoặc cơ chế bí mật phù hợp của tổ chức.

## 3. Cấu trúc đầy đủ của một play

Trong một play, `hosts` là từ khóa trung tâm xác định tập máy. Các khóa khác điều chỉnh cách Ansible xử lý những máy đó.

```yaml
---
- name: Quan ly cac may chu web
  hosts: web
  become: true
  gather_facts: true
  vars:
    package_name: nginx
  tasks:
    - name: Dam bao goi web server da duoc cai
      ansible.builtin.package:
        name: "{{ package_name }}"
        state: present
```

Đây là ví dụ có thể **thay đổi hệ thống** khi chạy trên máy thật: `package` cài gói nếu còn thiếu và `become` yêu cầu nâng quyền. Không sử dụng ví dụ này trên production nếu chưa xác định inventory, quyền thực thi và quy trình triển khai.

| Từ khóa trong play | Vai trò | Giá trị minh họa |
| --- | --- | --- |
| `name` | Tên mô tả play trong log. Khuyến nghị đặt rõ ý định. | `Quan ly cac may chu web` |
| `hosts` | Host pattern chọn đối tượng từ inventory. | `web`, `all`, `web:&production` |
| `gather_facts` | Có tự chạy bước lấy facts đầu play hay không. | `true`/`false` |
| `remote_user` | Tên tài khoản kết nối khi không bị biến có ưu tiên cao hơn ghi đè. | `deploy` |
| `become` | Bật cơ chế đổi/nâng quyền cho các task thuộc play. | `true` |
| `become_user` | Danh tính đích khi nâng quyền. | `root` |
| `vars` | Khai báo biến trong phạm vi play. | `package_name: nginx` |
| `tasks` | Danh sách tác vụ chính của play. | `- name: ...` |
| `handlers` | Danh sách tác vụ nhận thông báo từ `notify`. | `- name: Restart nginx` |
| `pre_tasks`, `post_tasks` | Danh sách tác vụ chạy trước/sau các tác vụ chính theo quy tắc của Ansible. | `- name: ...` |
| `roles` | Danh sách role được áp dụng trong play. | `- company.webserver` |
| `serial` | Giới hạn số lượng hoặc tỷ lệ host được xử lý theo từng đợt. | `serial: 2` |

Không phải mọi play đều cần khai báo tất cả từ khóa. Một play đơn giản có `hosts` và `tasks` có thể đã đủ. `name` không bắt buộc trong mọi trường hợp nhưng **nên có** ở cả play và task vì log dễ theo dõi hơn.

### 3.1. `hosts` và inventory phối hợp thế nào?

Một play không tự tạo danh sách máy. Nó dùng `hosts:` để chọn các tên host và nhóm từ inventory được Ansible nạp.

```ini
# inventory/hosts.ini
[web]
web01 ansible_host=192.0.2.11
web02 ansible_host=192.0.2.12

[db]
db01 ansible_host=192.0.2.21
```

Với `hosts: web`, play chỉ nhắm tới `web01` và `web02`. `db01` có trong inventory nhưng không được chọn cho play đó. Nếu chạy thêm `--limit web01`, tập host được thu hẹp còn `web01`.

Việc được chọn **không đảm bảo kết nối sẽ thành công**: Ansible vẫn cần đúng giao thức, thông tin xác thực và các điều kiện thực thi module. Những IP trên thuộc dải tài liệu; hãy thay bằng địa chỉ thật khi dựng phòng lab.

### 3.2. Thu thập facts khi bắt đầu play

Mặc định, Ansible có thể thu thập facts về các host mục tiêu trước khi xử lý danh sách `tasks`. Facts cung cấp thông tin về hệ điều hành, mạng và một số thuộc tính khác cho điều kiện hoặc template.

```yaml
- name: Lay thong tin he thong
  hosts: web
  gather_facts: true
  tasks:
    - name: Hien thi he dieu hanh
      ansible.builtin.debug:
        msg: "OS family: {{ ansible_facts['os_family'] }}"
```

Khi chỉ cần thao tác độc lập với facts hoặc muốn làm ví dụ trên controller nhanh gọn, có thể đặt `gather_facts: false`. Nếu tắt thu thập facts, không nên tự giả định `ansible_facts['os_family']` đã tồn tại: một số facts có thể chỉ xuất hiện khi được thu thập riêng hoặc nạp từ cache.

### 3.3. Ngữ cảnh play áp dụng cho nhiều task

Các từ khóa như `become`, `remote_user` hoặc `vars` ở cấp play thường xác lập ngữ cảnh chung. Có thể ghi đè các **từ khóa** tương ứng tại cấp task:

```yaml
- name: Vi du quyen thuc thi
  hosts: web
  become: true
  tasks:
    - name: Doc ten tai khoan khong nang quyen
      ansible.builtin.command: id -un
      become: false
      changed_when: false

    - name: Doc ten tai khoan nang quyen
      ansible.builtin.command: id -un
      become: true
      changed_when: false
```

**Giới hạn cần nhớ:** Biến Ansible có tên như `ansible_become` có thể có ưu tiên cao hơn từ khóa `become` trong task. Do đó, khi cần chắc chắn task chạy với quyền nào, phải xét cả inventory/host vars và biến được truyền lúc chạy.

## 4. Một task được viết như thế nào?

Một task thường gồm `name` và **một hành động Ansible chính** (module hoặc action plugin), kèm tham số và các từ khóa điều khiển tùy chọn.

```yaml
tasks:
  - name: Kiem tra tep cau hinh
    ansible.builtin.stat:
      path: /etc/hosts
    register: hosts_file

  - name: In ket qua kiem tra
    ansible.builtin.debug:
      msg: "Ton tai: {{ hosts_file.stat.exists }}"
```

`ansible.builtin.stat` đọc thông tin tệp và lưu kết quả vào biến `hosts_file` qua `register`. Task thứ hai sử dụng biến đã đăng ký để in trạng thái. Cả hai đều nằm trong danh sách `tasks`, nhưng mỗi task gọi một module chính khác nhau.

### 4.1. Ưu tiên tên module đầy đủ (FQCN)

Tên `ansible.builtin.stat` có dạng:

```text
ansible.builtin.stat
|-----| |-----|
 namespace collection  module
```

FQCN (*Fully Qualified Collection Name*) chỉ rõ module thuộc collection nào. Với module có trong Ansible builtins, dùng tiền tố `ansible.builtin`; với module trong collections khác, tên có thể có dạng `vendor.collection.module`. Cách viết này giúp mã dễ đọc, dễ tra tài liệu và giảm nhầm lẫn khi các collection có module trùng tên.

Ví dụ:

```yaml
- name: Bao dam thu muc ung dung ton tai
  ansible.builtin.file:
    path: /opt/example-app
    state: directory
    mode: "0755"
```

Trong ví dụ này, `name`, `ansible.builtin.file` cùng là **các khóa của task**; còn `path`, `state`, `mode` là tham số của module `file`. Đặt `mode` trong nháy để giữ định dạng số quyền Unix; module trên có thể tạo hoặc sửa quyền thư mục khi chạy thật.

### 4.2. Các từ khóa điều khiển thường gặp ở cấp task

| Từ khóa | Dùng khi | Ví dụ |
| --- | --- | --- |
| `when` | Chạy task khi biểu thức điều kiện đúng. | `when: enable_service` |
| `loop` | Lặp task trên danh sách phần tử. | `loop: ["nginx", "curl"]` |
| `register` | Giữ kết quả task cho task sau. | `register: command_result` |
| `changed_when` | Điều chỉnh cách Ansible kết luận trạng thái changed. | `changed_when: false` |
| `failed_when` | Xác định điều kiện báo task thất bại. | `failed_when: result.rc != 0` |
| `notify` | Phát thông báo tới một handler khi task báo changed. | `notify: Restart nginx` |
| `tags` | Gắn nhãn task để chọn hoặc bỏ qua bằng CLI. | `tags: [config]` |
| `become` | Điều chỉnh nâng quyền cho task. | `become: true` |

Ví dụ vòng lặp chỉ in thông báo, không thay đổi máy:

```yaml
tasks:
  - name: In ten tung dich vu
    ansible.builtin.debug:
      msg: "Dich vu: {{ item }}"
    loop:
      - nginx
      - ssh
```

Ví dụ điều kiện:

```yaml
vars:
  enable_report: true
tasks:
  - name: Bao cao khi duoc bat
    ansible.builtin.debug:
      msg: "Da bat bao cao"
    when: enable_report | bool
```

`when` được viết bằng **biểu thức điều kiện trực tiếp**, thông thường không bọc toàn bộ trong `{{ ... }}`. Ngược lại, khi chèn giá trị của biến vào chuỗi `msg`, dùng `{{ ... }}` như các ví dụ trên.

### 4.3. Task và idempotency

Một yêu cầu quan trọng trong quản lý cấu hình là **idempotency**: chạy lại thao tác khai báo trạng thái mong muốn thường không nên tạo thêm thay đổi nếu trạng thái đã đúng.

```yaml
- name: Dam bao goi nginx co mat
  ansible.builtin.package:
    name: nginx
    state: present
```

Module `package` kiểm tra trạng thái gói và chỉ cài khi cần. Trong khi đó, `ansible.builtin.command` chạy một lệnh cụ thể và không tự biết lệnh ấy có làm thay đổi hệ thống hay không; vì vậy task `command` mặc định thường được báo `changed` nếu thực thi thành công, trừ khi có điều kiện hoặc hành vi điều chỉnh tương ứng.

Ví dụ, một lệnh chỉ đọc có thể khai báo:

```yaml
- name: Xem tai khoan hien tai
  ansible.builtin.command: id -un
  register: effective_user
  changed_when: false
```

Trạng thái `ok`/`changed`/`failed` trong kết quả task là một phần quan trọng khi xác định playbook có thay đổi tài nguyên hay không; tuy nhiên nó còn phụ thuộc vào cách module và task báo trạng thái.

## 5. Khi playbook có nhiều play

Một playbook có thể điều phối **nhiều nhóm máy theo từng giai đoạn**. Ví dụ play thứ nhất kiểm tra máy web, play thứ hai kiểm tra máy database:

```yaml
---
- name: Kiem tra web servers
  hosts: web
  gather_facts: false
  tasks:
    - name: In host web
      ansible.builtin.debug:
        msg: "WEB: {{ inventory_hostname }}"

- name: Kiem tra database servers
  hosts: db
  gather_facts: false
  tasks:
    - name: In host database
      ansible.builtin.debug:
        msg: "DB: {{ inventory_hostname }}"
```

Dấu `-` ở trước `name: Kiem tra database servers` **cùng cấp** với dấu `-` của play đầu, nên chúng là hai play độc lập. Mỗi play có `hosts` và danh sách `tasks` riêng.

Ansible xử lý các play theo **thứ tự khai báo**. Trong từng play, Ansible thường chạy các task theo thứ tự trên từng host, nhưng có thể xử lý nhiều host song song tùy strategy, số `forks`, `serial` và cấu hình khác. Đừng suy diễn rằng Ansible luôn chạy hết mọi task trên `web01` rồi mới chuyển sang `web02`.

Nếu một host xuất hiện trong nhiều nhóm, nó có thể tham gia nhiều play nếu khớp với `hosts` của từng play. Vì vậy, tên nhóm và pattern cần được kiểm tra rõ ràng, nhất là khi cùng playbook được dùng cho production và staging.

**Phân biệt:** một file YAML playbook chứa danh sách play; không thể biểu diễn nhiều play bằng cách viết nhiều khóa `hosts:` ở cùng một mapping rồi mong Ansible tự chạy từng phần. Muốn có nhiều play thì cần các phần tử `-` riêng ở cấp gốc.

## 6. Những danh sách khác liên quan đến `tasks`

Khi playbook lớn hơn, cấu trúc play có thể có nhiều danh sách tác vụ với mục đích riêng.

### 6.1. `pre_tasks` và `post_tasks`

`pre_tasks` khai báo các tác vụ chuẩn bị, `tasks` chứa phần xử lý chính, `post_tasks` chứa phần việc sau cùng theo trình tự play. Khi kết hợp với roles, thứ tự thực thi được Ansible quy định cụ thể; handlers có thể được kích hoạt tại các mốc trong play.

```yaml
- name: Quy trinh quan ly may web
  hosts: web
  gather_facts: false
  pre_tasks:
    - name: Kiem tra truoc khi xu ly
      ansible.builtin.debug:
        msg: "Bat dau {{ inventory_hostname }}"

  tasks:
    - name: Xu ly chinh
      ansible.builtin.debug:
        msg: "Dang ap dung cong viec chinh"

  post_tasks:
    - name: Thong bao sau khi xu ly
      ansible.builtin.debug:
        msg: "Hoan tat {{ inventory_hostname }}"
```

Ví dụ chỉ in thông báo để tập trung quan sát cấu trúc.

### 6.2. `handlers` và `notify`

Handler là task đặc biệt được **thông báo** bởi một task khác và thường chỉ chạy khi task thông báo có trạng thái `changed`. Mẫu điển hình: khi file cấu hình dịch vụ thay đổi thì khởi động lại dịch vụ.

```yaml
- name: Cap nhat cau hinh web
  hosts: web
  become: true
  tasks:
    - name: Cap nhat file nginx
      ansible.builtin.template:
        src: templates/nginx.conf.j2
        dest: /etc/nginx/nginx.conf
        mode: "0644"
      notify: Restart nginx

  handlers:
    - name: Restart nginx
      ansible.builtin.service:
        name: nginx
        state: restarted
```

Đây là ví dụ triển khai **có thay đổi hệ thống**, cần sẵn template `templates/nginx.conf.j2`, quyền phù hợp và dịch vụ nginx trên máy đích. Trình tự `tasks` và `handlers` là hai danh sách riêng: handler thường được thực thi ở các điểm Ansible xử lý thông báo, không chạy ngay tại vị trí `notify` giống một task thông thường. Nhiều thông báo tới cùng handler trong một chu kỳ sẽ được gộp theo cơ chế handler.

### 6.3. `block`, `rescue`, `always`

Ở cấp task, `block` có thể chứa **một danh sách task con** để nhóm điều kiện, nâng quyền và cách xử lý lỗi. `rescue` và `always` cũng chứa danh sách task:

```yaml
tasks:
  - name: Vi du nhom task
    block:
      - name: Cong viec chinh
        ansible.builtin.debug:
          msg: "Xu ly"
    rescue:
      - name: Bao cao neu task trong block that bai
        ansible.builtin.debug:
          msg: "Can dieu tra loi"
    always:
      - name: Bao cao sau khoi
        ansible.builtin.debug:
          msg: "Ket thuc khoi"
```

`rescue` xử lý các task thất bại theo cơ chế block của Ansible, không thay thế mọi loại lỗi như host không thể kết nối hoặc sai cú pháp YAML. Ví dụ trên không tạo lỗi nên sẽ không chạy nhánh `rescue`.

## 7. Thực hành: viết và chạy playbook đầu tiên trên localhost

Phần thực hành này **không cần SSH tới máy khác** và không chỉnh sửa hệ thống. Điều kiện: máy điều khiển Linux/macOS hoặc môi trường hỗ trợ có `ansible-core`, Python phù hợp và terminal Bash/Zsh.

### Bước 1 — Tạo thư mục thực hành

```bash
mkdir -p ~/ansible-playbook-lab
cd ~/ansible-playbook-lab
```

### Bước 2 — Tạo tệp `intro.yml`

```bash
cat > intro.yml <<'EOF'
---
- name: Lam quen voi play, task va YAML
  hosts: localhost
  connection: local
  gather_facts: false
  vars:
    greeting: "Xin chao Ansible"
  tasks:
    - name: In ten host va thong diep
      ansible.builtin.debug:
        msg: "{{ greeting }} tu {{ inventory_hostname }}"

    - name: Xem tai khoan thuc thi
      ansible.builtin.command:
        argv:
          - id
          - -un
      register: active_account
      changed_when: false

    - name: In ten tai khoan vua kiem tra
      ansible.builtin.debug:
        msg: "Tai khoan: {{ active_account.stdout }}"
EOF
```

Ba task có vai trò khác nhau: task đầu in biến Jinja2; task thứ hai chạy lệnh `id -un` trên localhost rồi ghi kết quả vào `active_account`; task cuối dùng kết quả để in tên tài khoản. `changed_when: false` phù hợp với lệnh kiểm tra chỉ đọc. Vì `hosts: localhost`, `connection: local` và `gather_facts: false`, bài thực hành không yêu cầu máy đích bên ngoài.

### Bước 3 — Kiểm tra cú pháp và đối tượng trước khi chạy

```bash
# Dấu phẩy ở 'localhost,' tạo danh sách inventory inline gồm một host.
ansible-playbook -i 'localhost,' intro.yml --syntax-check

# Xem play sẽ chọn host nào.
ansible-playbook -i 'localhost,' intro.yml --list-hosts

# Xem danh sách task có thể liệt kê tĩnh.
ansible-playbook -i 'localhost,' intro.yml --list-tasks
```

`--syntax-check` giúp phát hiện một số lỗi cấu trúc, YAML và khai báo Ansible trước khi thực thi, nhưng **không chứng minh** kết nối, quyền, module hoặc trạng thái hạ tầng sẽ hợp lệ lúc chạy. `--list-hosts` giúp kiểm tra phạm vi. `--list-tasks` liệt kê các task có thể xác định khi phân tích; các task được nạp động bằng `include_tasks` có thể chưa hiện đầy đủ trong danh sách tĩnh.

### Bước 4 — Chạy playbook

```bash
ansible-playbook -i 'localhost,' intro.yml
```

Kỳ vọng đầu ra hiển thị tên localhost và tài khoản hệ điều hành của quá trình Ansible. Cuối lần chạy, phần `PLAY RECAP` thông thường cho biết các bộ đếm như `ok`, `changed`, `unreachable`, `failed` và `skipped`. Với ví dụ này, ba task đều là thao tác quan sát, nên dự kiến `changed=0` nếu chạy thành công.

### Bước 5 — Thay đổi cấu trúc có kiểm soát

Lần lượt thực hiện ba biến thể và quan sát kết quả trước khi sửa trở lại:

1. Đổi `greeting` thành `"Hoc cau truc playbook"`; chạy lại để xem Jinja2 lấy giá trị mới mà không cần thay đổi task.
2. Thêm task `ansible.builtin.debug` ngay sau task đầu, giữ cùng cấp thụt dòng với các task khác; so sánh `--list-tasks` và `PLAY RECAP`.
3. Thêm **play thứ hai** ở cuối file với `- name:` ở cấp gốc, `hosts: localhost`, `connection: local` và một task `debug`. Chạy `--list-hosts` để thấy hai play độc lập.

## 8. Những lỗi thường gặp khi viết playbook

| Triệu chứng | Nguyên nhân thường gặp | Cách khắc phục |
| --- | --- | --- |
| `ERROR! Syntax Error while loading YAML` | Sai thụt dòng, dùng tab, thiếu dấu `:`, chuỗi có `:` chưa được nháy đúng. | Kiểm tra YAML theo cấp play → tasks → module → tham số, chạy `--syntax-check`. |
| `A playbook must be a list of plays` hoặc thông báo tương đương | File có mapping gốc thay cho danh sách play. | Thêm dấu `-` trước mapping của play đầu tiên. |
| `conflicting action statements` | Một task khai báo hai hành động/module chính không phù hợp. | Tách thành hai task độc lập trong danh sách `tasks`. |
| Task bị coi là khóa của play | Dấu `-` của task thụt dòng sai hoặc thiếu `tasks:`. | Đưa task vào dưới `tasks:` và cùng cấp với các task còn lại. |
| `couldn't resolve module/action` | Sai FQCN, thiếu collection, phiên bản không phù hợp hoặc tên module viết sai. | Kiểm tra `ansible-doc`, `ansible-galaxy collection list` và đường dẫn collection. |
| `Could not match supplied host pattern` | `hosts` không khớp tên host/group hoặc inventory sai. | Kiểm tra `-i`, `ansible-inventory --graph` và `--list-hosts`. |
| Biến chưa định nghĩa | Sai tên biến, sai scope hoặc dùng facts khi `gather_facts: false`. | Khai báo đúng biến hoặc chủ động thu thập facts cần thiết. |
| Task `command` luôn báo `changed` | Module không tự suy ra thay đổi từ lệnh tùy ý. | Ưu tiên module mô tả trạng thái; dùng `changed_when` đúng ý nghĩa nếu chỉ đọc. |
| Play chạy trên nhiều máy hơn dự kiến | `hosts: all`, nhóm quá rộng hoặc quên `--limit`. | Xác minh phạm vi bằng `--list-hosts` trước thao tác thay đổi. |
| Handler không chạy | Không có task nào `notify` handler với trạng thái `changed`, hoặc sai tên thông báo. | Kiểm tra quan hệ `notify`–`handlers` và trạng thái task. |

Một lỗi cấu trúc điển hình là viết:

```yaml
# SAI: tasks la mapping, khong phai danh sach task.
---
- hosts: localhost
  tasks:
    name: In thong bao
    ansible.builtin.debug:
      msg: "Xin chao"
```

Phiên bản đúng:

```yaml
---
- hosts: localhost
  connection: local
  gather_facts: false
  tasks:
    - name: In thong bao
      ansible.builtin.debug:
        msg: "Xin chao"
```

Khác biệt nằm ở dấu `-` trước `name` của task. Danh sách task là yêu cầu cấu trúc quan trọng; sửa giá trị `msg` không giúp khắc phục lỗi thiếu dấu `-`.

## 9. Kiểm tra playbook trước khi vận hành nhiều máy

Khi chuyển từ ví dụ localhost sang quản lý nhiều host, nên kiểm tra theo thứ tự từ cấu trúc đến tác động:

1. **Cú pháp và khả năng phân tích:** `ansible-playbook -i inventory/hosts.ini site.yml --syntax-check`.
2. **Phạm vi máy:** `ansible-playbook -i inventory/hosts.ini site.yml --limit staging --list-hosts`.
3. **Danh sách task:** `ansible-playbook -i inventory/hosts.ini site.yml --limit staging --list-tasks`.
4. **Mô phỏng thay đổi khi module hỗ trợ:** `ansible-playbook -i inventory/hosts.ini site.yml --limit staging --check --diff`.
5. **Thực thi trong môi trường thử nghiệm được phép:** chạy playbook thật, kiểm tra `PLAY RECAP` và kết quả dịch vụ.

`--check` là chế độ kiểm tra thay đổi dự kiến nhưng mức hỗ trợ phụ thuộc module; `--diff` có thể hiển thị nội dung cấu hình nhạy cảm. Một số task vẫn cần kết nối tới host, có thể phụ thuộc trạng thái hệ thống hoặc không hoạt động giống lần chạy thật. Do đó, cần kiểm tra module cụ thể và bảo vệ log. Nếu playbook dùng Ansible Vault hoặc secret manager, chỉ cung cấp bí mật thông qua cơ chế đã được phê duyệt.

Các bước trên giúp phát hiện nhầm inventory hoặc nhầm play/task sớm. Với triển khai production, còn cần cơ chế kiểm soát quyền SSH/`become`, giới hạn đợt triển khai bằng `serial` khi phù hợp, quy trình phê duyệt và phương án khôi phục.

## 10. Tự kiểm tra kiến thức

1. Vì sao phần tử gốc của một playbook là danh sách, dù file chỉ có một play?
2. Trong một play, `hosts` khác `tasks` ở điểm nào?
3. Dấu `-` trước `name` của play và dấu `-` trước `name` của task khác nhau thế nào về độ thụt dòng?
4. Trong `ansible.builtin.copy:`, các khóa `src` và `dest` thuộc module hay thuộc play?
5. Nếu cùng một playbook cần chạy riêng trên `web` và `db`, có thể thiết kế YAML ra sao?
6. `gather_facts: false` ảnh hưởng gì tới biểu thức dùng `ansible_facts`?
7. Vì sao `--syntax-check` thành công chưa bảo đảm playbook có thể chạy trên production?
8. Khi nào `notify` thường khiến handler được chạy?

**Gợi ý trả lời:** (1) Vì playbook được Ansible mô hình hóa là một sequence các play; (2) `hosts` chọn phạm vi, `tasks` liệt kê công việc; (3) play ở cấp gốc, task lồng dưới `tasks:`; (4) là tham số module; (5) hai play riêng hoặc pattern phù hợp tùy mục đích; (6) facts có thể chưa được thu thập; (7) còn kết nối, quyền và trạng thái hạ tầng; (8) khi task thông báo có trạng thái `changed` và đến điểm xử lý handler.

## Tài liệu tham khảo

- [Ansible — Intro to playbooks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_intro.html)
- [Ansible — Playbook syntax](https://docs.ansible.com/projects/ansible/latest/reference_appendices/playbooks_keywords.html)
- [Ansible — Working with playbooks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/index.html)
- [Ansible — Handlers: running operations on change](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_handlers.html)
- [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)
- [Ansible — ansible-playbook CLI](https://docs.ansible.com/projects/ansible/latest/cli/ansible-playbook.html)
