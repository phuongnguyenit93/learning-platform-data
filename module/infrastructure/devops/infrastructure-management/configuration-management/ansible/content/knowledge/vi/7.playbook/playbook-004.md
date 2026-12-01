# Gọi module bằng tên đầy đủ có namespace (FQCN)

Khi viết Ansible playbook, mỗi task thường gọi một **module** để kiểm tra hoặc thay đổi trạng thái của máy được quản lý. Thay vì viết tên ngắn như `copy`, `service` hoặc `ping`, bạn có thể gọi module bằng **tên đầy đủ có namespace** (*Fully Qualified Collection Name*, viết tắt **FQCN**), chẳng hạn `ansible.builtin.copy`.

FQCN cho biết module thuộc **namespace** và **collection** nào. Điều này giúp người đọc nhận biết chính xác thành phần được sử dụng, hạn chế nhầm lẫn giữa các module trùng tên và thuận tiện khi playbook, roles được chia sẻ giữa nhiều dự án hoặc môi trường.

Bài học thuộc chương **Playbook** của module tự động hóa cấu hình hạ tầng bằng Ansible. Sau khi hiểu cách chọn host trong inventory và kết nối SSH, bạn sẽ dùng FQCN để gọi các module một cách tường minh; đây là nền tảng cho việc sử dụng collections, roles, biến Jinja2, Vault và triển khai có kiểm tra trước khi thay đổi.

**Mục tiêu:** Bạn có thể đọc cấu trúc `namespace.collection.module`, viết playbook dùng FQCN cho module tích hợp và module trong collection bên ngoài, kiểm tra khả năng phân giải module, chẩn đoán lỗi và hiểu vì sao FQCN cần đi kèm quản lý phiên bản collection.

## 1. FQCN là gì?

Trong hệ sinh thái Ansible, module được tổ chức thành **collections**. Một FQCN module thường gồm ba phần:

```text
ansible.builtin.copy
   |      |     |
   |      |     +-- ten module
   |      +-------- ten collection
   +--------------- namespace
```

**Công thức:** `namespace.collection.module_name`.

Ví dụ phổ biến:

| FQCN | Nguồn | Công dụng tiêu biểu |
| --- | --- | --- |
| `ansible.builtin.ping` | Collection tích hợp trong `ansible-core` | Kiểm tra kết nối và khả năng chạy module trên host |
| `ansible.builtin.copy` | `ansible-core` | Chép nội dung hoặc file từ control node lên máy đích |
| `ansible.builtin.template` | `ansible-core` | Render template Jinja2 rồi đưa kết quả lên máy đích |
| `ansible.builtin.file` | `ansible-core` | Quản lý trạng thái và quyền của file, thư mục, symlink |
| `ansible.builtin.package` | `ansible-core` | Quản lý gói bằng trình quản lý gói phù hợp |
| `ansible.builtin.service` | `ansible-core` | Quản lý trạng thái dịch vụ |
| `ansible.builtin.debug` | `ansible-core` | Hiển thị thông tin khi kiểm tra playbook |
| `ansible.posix.authorized_key` | Collection `ansible.posix` | Quản lý public key trong `authorized_keys` |
| `community.general.ufw` | Collection `community.general` | Quản lý quy tắc UFW trên hệ thống phù hợp |

Hai dòng cuối đến từ **collections ngoài `ansible-core`**; chúng không mặc nhiên có sẵn trong mọi môi trường Ansible. Trước khi dùng, cần xác nhận collection và các phụ thuộc tương ứng đã được cài đúng phiên bản.

### 1.1. Ba thành phần trong một tên

- **Namespace** là vùng tên của tổ chức hoặc nhà phát hành, ví dụ `ansible` hay `community`. Không nên hiểu đó là group máy trong inventory hoặc namespace của hệ điều hành.
- **Collection** là đơn vị đóng gói nội dung Ansible, có thể chứa modules, plugins, roles và tài liệu; ví dụ `builtin`, `posix`, `general`.
- **Module name** là tên module cụ thể như `copy`, `ping`, `authorized_key`.

Các thành phần được nối bằng dấu chấm, không dùng dấu `/` hoặc `:` để phân tách chúng. Trong YAML task, dấu `:` đặt **sau toàn bộ FQCN** vì FQCN là khóa ánh xạ.

### 1.2. FQCN khác gì tên ngắn?

Hai cách viết sau đều có thể gọi cùng module tích hợp trong môi trường Ansible thông thường:

```yaml
# Cach viet ngan
- name: Kiem tra ket noi
  ping:

# Cach viet FQCN
- name: Kiem tra ket noi
  ansible.builtin.ping:
```

Tên ngắn `ping` cần được Ansible phân giải qua cơ chế tìm kiếm plugin/collection. Tên `ansible.builtin.ping` xác định rõ module của `ansible.builtin`. Khi đọc playbook, bạn thấy ngay nó đến từ bộ module tích hợp.

**Điều FQCN không làm:** Nó không tự chọn host, không tự thiết lập SSH, không nâng quyền và không tự làm một module trở nên idempotent. Những hành vi đó vẫn được quyết định bởi inventory, play, cấu hình kết nối và đặc tính của chính module.

## 2. Cú pháp gọi module bằng FQCN trong playbook

Đây là một playbook tối thiểu:

```yaml
---
- name: Kiem tra ket noi va file he thong
  hosts: web
  gather_facts: false

  tasks:
    - name: Kiem tra host co chay duoc module Ansible
      ansible.builtin.ping:

    - name: Doc trang thai file /etc/os-release
      ansible.builtin.stat:
        path: /etc/os-release
      register: os_release_info

    - name: In ket qua kiem tra
      ansible.builtin.debug:
        msg:
          inventory_host: "{{ inventory_hostname }}"
          os_release_exists: "{{ os_release_info.stat.exists }}"
```

Hãy nhận diện cấu trúc:

```text
Play (hosts: web)
  |
  +-- tasks
       |
       +-- Task 1: ansible.builtin.ping
       |           (khong can tham so)
       |
       +-- Task 2: ansible.builtin.stat
       |           path: /etc/os-release
       |           register: os_release_info
       |
       +-- Task 3: ansible.builtin.debug
                   msg: ...
```

Phần `tasks` là **danh sách** các task. Trong mỗi task, `name` là mô tả, còn `ansible.builtin.ping`, `ansible.builtin.stat`, `ansible.builtin.debug` là những **khóa gọi module**. Các tham số được thụt lề bên dưới khóa module tương ứng.

`register` là **task keyword** của Ansible, dùng để lưu kết quả module vào biến `os_release_info`; nó không phải tham số của module `stat`. Tương tự, `when`, `become`, `tags` và `changed_when` là task keywords, không đặt bên trong các tham số module.

Với một module không có tham số bắt buộc như `ansible.builtin.ping`, bạn có thể dùng:

```yaml
- name: Kiem tra ket noi
  ansible.builtin.ping:
```

Không cần viết `module:` bao quanh tên. Việc đặt dấu `:` sau tên đầy đủ đã khai báo task gọi module đó.

### 2.1. Module và tham số là hai lớp khác nhau

Một task tạo thư mục lab:

```yaml
- name: Tao thu muc thuc hanh
  ansible.builtin.file:
    path: /tmp/ansible-fqcn-demo
    state: directory
    mode: "0755"
```

Ở đây:

| Thành phần | Vai trò |
| --- | --- |
| `ansible.builtin.file` | **FQCN module** |
| `path` | Tham số của module `file`: vị trí tài nguyên |
| `state` | Tham số của module `file`: trạng thái mong muốn |
| `mode` | Tham số của module `file`: quyền tệp/thư mục |
| `name` của task | Nhãn mô tả, không phải tên module |

Việc dùng FQCN **không thay đổi tên hoặc ý nghĩa của các tham số**. Ví dụ `ansible.builtin.copy` vẫn dùng `src`, `dest`, `content`, `owner`, `group`, `mode` theo tài liệu module. Đừng suy đoán tham số chỉ dựa trên tên FQCN; hãy kiểm tra tài liệu riêng của module.

### 2.2. Nhiều task có nhiều FQCN

```yaml
---
- name: Cau hinh file lab tren Linux
  hosts: web
  gather_facts: false

  tasks:
    - name: Dam bao thu muc lab ton tai
      ansible.builtin.file:
        path: /tmp/ansible-fqcn-demo
        state: directory
        mode: "0755"

    - name: Ghi file cau hinh mau
      ansible.builtin.copy:
        dest: /tmp/ansible-fqcn-demo/app.conf
        content: |
          app_name=demo
          environment=lab
        mode: "0644"

    - name: Xem thuoc tinh file da cau hinh
      ansible.builtin.stat:
        path: /tmp/ansible-fqcn-demo/app.conf
      register: demo_config

    - name: In trang thai file
      ansible.builtin.debug:
        msg: "File ton tai: {{ demo_config.stat.exists }}"
```

Chạy playbook hai lần trên VM thử nghiệm sẽ giúp bạn quan sát sự khác nhau giữa task **thay đổi trạng thái** (`file`, `copy`) và task **chỉ đọc/hiển thị** (`stat`, `debug`). Khi file và thư mục đã đúng, những module quản lý trạng thái thường báo `changed: false` ở lần chạy tiếp theo.

### 2.3. Module FQCN không phải mọi khóa YAML trong task

Ví dụ:

```yaml
- name: Bao cao trang thai
  become: false
  when: inventory_hostname in groups['web']
  ansible.builtin.debug:
    msg: "Dang kiem tra {{ inventory_hostname }}"
```

`become` và `when` là task keywords; chúng không có dạng `ansible.builtin.become` hay `ansible.builtin.when` trong task. Một lỗi phổ biến là cố thêm namespace cho **mọi** khóa YAML, thay vì chỉ những tên plugin/module mà Ansible hỗ trợ định danh bằng FQCN.

## 3. Vì sao nên ưu tiên FQCN khi viết playbook?

### 3.1. Giảm nhầm lẫn khi nhiều collections có tên module giống nhau

Một môi trường có thể cài nhiều collections. Các collection có thể định nghĩa module hoặc plugin mang tên ngắn trùng nhau. Việc chỉ viết `copy:` không cho người đọc biết chính xác bạn định gọi bản nào nếu ngữ cảnh phân giải bị thay đổi.

Viết `ansible.builtin.copy:` làm rõ module đến từ `ansible.builtin`. Viết `ansible.posix.authorized_key:` cho biết bạn phụ thuộc collection `ansible.posix`.

### 3.2. Dễ đọc và tra cứu tài liệu

Khi một task báo lỗi ở `community.general.ufw`, người bảo trì có thể tìm ngay tài liệu của collection `community.general` và module `ufw`. Với tên ngắn, trước tiên họ phải xác minh module được phân giải từ nguồn nào.

### 3.3. Hạn chế phụ thuộc vào cơ chế tìm kiếm tên ngắn

Trong một số playbook hoặc role, từ khóa `collections:` có thể ảnh hưởng cách Ansible tìm plugin **khi bạn dùng tên ngắn**. FQCN giúp nêu trực tiếp collection cần dùng và tránh nhiều thay đổi ngầm theo search path.

### 3.4. Thuận tiện khi chia sẻ roles và kiểm tra tự động

Một role có thể được dùng ở nhiều dự án có inventory hoặc collections khác nhau. Viết FQCN giúp mối phụ thuộc của task rõ ràng ngay trong mã. Công cụ lint và quá trình review cũng dễ phát hiện việc gọi tên module không tường minh.

**Giới hạn quan trọng:** FQCN chỉ định **tên nội dung Ansible**, không khóa **phiên bản** của nội dung đó. Nếu hai máy điều khiển cài khác phiên bản `ansible.posix` hoặc `community.general`, cùng một FQCN vẫn có thể chạy với hành vi hoặc yêu cầu tương thích khác nhau. Tính tái lập đòi hỏi quản lý phiên bản `ansible-core` và các collections.

## 4. Phân biệt module tích hợp và collection bên ngoài

### 4.1. Module thuộc `ansible.builtin`

Module trong namespace/collection `ansible.builtin` được phân phối cùng `ansible-core` tương thích. Ví dụ:

```yaml
- name: Kiem tra ket noi
  ansible.builtin.ping:

- name: Xem bien
  ansible.builtin.debug:
    var: inventory_hostname
```

Với những module này, thông thường không cần chạy `ansible-galaxy collection install ansible.builtin`. Chúng đi cùng môi trường `ansible-core`.

Tuy nhiên, việc có module trong `ansible-core` không có nghĩa host đích thỏa mãn mọi điều kiện. Chẳng hạn, `ansible.builtin.ping` thường cần Python phù hợp trên Linux đích. Các module quản lý gói hoặc dịch vụ cần hệ điều hành, công cụ và quyền phù hợp.

### 4.2. Module thuộc collection bên ngoài

Ví dụ bạn cần quản lý public key SSH bằng `ansible.posix.authorized_key`:

```yaml
---
- name: Cap public key cho tai khoan lab
  hosts: web
  become: true

  tasks:
    - name: Dam bao public key duoc phep dang nhap
      ansible.posix.authorized_key:
        user: deploy
        state: present
        key: "{{ deploy_public_key }}"
```

Trong ví dụ:

- Module có FQCN **`ansible.posix.authorized_key`**.
- Collection **`ansible.posix`** phải có sẵn ở control node hoặc execution environment đang chạy Ansible.
- Biến `deploy_public_key` phải được khai báo và chứa public key hợp lệ theo quy trình quản lý truy cập của lab.
- Tài khoản `deploy` phải tồn tại ở máy đích, và quyền nâng quyền `become` phải được cấp hợp lệ.

Không chạy playbook này trên môi trường thật nếu chưa có phê duyệt thay đổi quyền truy cập. Ví dụ nhằm minh họa FQCN ngoài `ansible.builtin`, không yêu cầu bạn sửa SSH trong bài thực hành chính.

Có thể cài collection `ansible.posix` bằng:

```bash
ansible-galaxy collection install ansible.posix
```

Kiểm tra:

```bash
ansible-galaxy collection list
ansible-doc -t module ansible.posix.authorized_key
```

Lệnh cài và danh sách collection tác động tới **môi trường Ansible đang sử dụng**, không tự cài Python hay gói hệ điều hành trên các managed nodes.

### 4.3. `ansible` và `ansible-core` không hoàn toàn giống nhau

`ansible-core` là các thành phần lõi và bộ module/plugin tích hợp. Gói cộng đồng `ansible` thường phân phối `ansible-core` cùng nhiều collections bổ sung theo tập phiên bản phát hành. Không được mặc định mọi môi trường cài `ansible-core` đều có sẵn `community.general` hoặc `ansible.posix`.

Vì vậy, thay vì hỏi “Ansible đã cài chưa?”, khi playbook gọi FQCN bên ngoài bạn cần hỏi thêm “**Collection tương ứng đã được cài và có phiên bản đúng chưa?**”.

## 5. Cơ chế tìm module và từ khóa collections

### 5.1. Khi dùng tên ngắn

Trong Ansible có các cơ chế chọn và phân giải tên plugin dựa trên ngữ cảnh, collection search path và thành phần đã cài. Ví dụ:

```yaml
---
- name: Vi du voi ten ngan
  hosts: web
  collections:
    - ansible.posix

  tasks:
    - name: Quan ly public key
      authorized_key:
        user: deploy
        key: "{{ deploy_public_key }}"
        state: present
```

Tại play này, `collections:` cung cấp ngữ cảnh tìm tên ngắn của plugin/module. Tuy nhiên, từ khóa đó **không cài đặt collection**, không tạo biến `deploy_public_key` và không đảm bảo mọi role gọi từ play đều dùng chung search path.

Với cùng mục đích, viết rõ:

```yaml
- name: Quan ly public key
  ansible.posix.authorized_key:
    user: deploy
    key: "{{ deploy_public_key }}"
    state: present
```

thường dễ đọc và kiểm chứng hơn. Trong dự án nhiều collections hoặc nhiều người bảo trì, ưu tiên FQCN thay vì phải suy luận ngữ cảnh phân giải tên ngắn.

### 5.2. FQCN không bỏ qua quy tắc nạp collection

Giả sử task ghi `community.general.ufw` nhưng môi trường chưa có collection `community.general`. Viết tên đầy đủ **không tự tải module từ mạng**. Ansible vẫn phải tìm được collection tương thích trong các đường dẫn cài đặt/collection path của môi trường đang chạy.

Một task cũng có thể thất bại dù module được tìm thấy: thiếu thư viện Python hoặc công cụ hệ điều hành trên máy đích, dùng sai tham số, thiếu quyền sudo, hoặc hệ điều hành không hỗ trợ. Do đó phải phân biệt **lỗi phân giải module** với **lỗi thực thi module**.

### 5.3. FQCN còn xuất hiện ở các loại plugin khác

Collections có thể chứa không chỉ modules mà còn filter, lookup, connection, callback và các plugin khác. Chúng cũng có quy tắc định danh riêng và nhiều loại hỗ trợ tên đầy đủ.

Ví dụ với task module:

```yaml
- name: Tao file tren may dich
  ansible.builtin.copy:
    dest: /tmp/example.txt
    content: "hello\n"
```

`ansible.builtin.copy` ở đây là **tên module được gọi làm action của task**. Không vì có dấu chấm mà mọi chuỗi trong Jinja2 đều trở thành module. Khi tra cứu tài liệu bằng `ansible-doc`, phải xác định đúng loại plugin (`-t module`, `-t lookup`...) nếu cần.

## 6. Dùng FQCN với roles, tasks và Jinja2

### 6.1. Module vẫn được gọi bằng FQCN khi tách task vào role

Một role tên `web` có thể có file `roles/web/tasks/main.yml`:

```yaml
---
- name: Dam bao thu muc cau hinh web ton tai
  ansible.builtin.file:
    path: /tmp/ansible-fqcn-web
    state: directory
    mode: "0755"

- name: Ghi thong bao tu bien Jinja2
  ansible.builtin.copy:
    dest: /tmp/ansible-fqcn-web/notice.txt
    content: "Ung dung: {{ app_name }}\n"
    mode: "0644"
```

Task đầu quản lý thư mục; task sau dùng biến Jinja2 `{{ app_name }}` để tạo nội dung. FQCN **chỉ định module**, còn giá trị `app_name` có thể đến từ role defaults, `group_vars`, `host_vars` hay nguồn biến khác.

Nếu muốn gọi role từ playbook, đây là cú pháp riêng:

```yaml
---
- name: Cau hinh cac host web
  hosts: web
  roles:
    - role: web
```

Tên role trong `roles:` và FQCN module trong `tasks` là hai khái niệm khác nhau. Một role được đóng gói trong collection cũng có thể có tên đầy đủ riêng, nhưng bài này tập trung vào **FQCN module**.

### 6.2. Dùng module `template` với Jinja2

```yaml
- name: Tao file cau hinh tu Jinja2
  ansible.builtin.template:
    src: templates/app.conf.j2
    dest: /tmp/ansible-fqcn-demo/app.conf
    mode: "0644"
```

Ở đây `ansible.builtin.template` là module, còn `templates/app.conf.j2` là template cần có trên control node theo cơ chế tìm kiếm file của Ansible. Việc dùng FQCN không tự tạo file template hoặc biến cần thiết trong nó. Khi triển khai thực tế, phải đảm bảo template, thư mục đích và quyền đều phù hợp.

### 6.3. FQCN giúp truy vết khi nhiều role dùng module giống nhau

Ví dụ nhiều role đều cần tạo file, chạy dịch vụ hoặc kiểm tra cấu hình. Việc các task ghi rõ `ansible.builtin.copy`, `ansible.builtin.service`, `ansible.builtin.stat` tạo sự thống nhất khi review. Khi nâng cấp Ansible hoặc thêm collection, bạn có thể tìm theo chuỗi FQCN để đánh giá tác động và tài liệu tương thích.

## 7. Xác minh module và tài liệu trước khi chạy

Trước khi viết hoặc chỉnh sửa task, kiểm tra module có tồn tại trong môi trường Ansible đang sử dụng và hiểu tham số của nó.

### 7.1. Kiểm tra công cụ

```bash
ansible --version
ansible-galaxy collection list
```

`ansible --version` cho biết phiên bản `ansible-core`, tệp cấu hình được sử dụng và một số đường dẫn tìm module/collection. `ansible-galaxy collection list` hiển thị collections mà công cụ tìm thấy tại thời điểm chạy.

### 7.2. Tra cứu theo FQCN

```bash
ansible-doc -t module ansible.builtin.copy
ansible-doc -t module ansible.builtin.stat
ansible-doc -t module ansible.posix.authorized_key
```

Tài liệu module cho biết cách dùng, các tham số, default, yêu cầu hệ thống, mức hỗ trợ check/diff mode và ví dụ. Nếu `ansible-doc` báo không tìm thấy `ansible.posix.authorized_key`, hãy kiểm tra việc cài `ansible.posix`, môi trường đang kích hoạt và collection path.

Để liệt kê các module mà `ansible-doc` thấy:

```bash
ansible-doc -t module -l
```

Danh sách có thể dài; trong dự án lớn, tìm theo FQCN cụ thể thường nhanh hơn.

### 7.3. Kiểm tra cú pháp playbook

```bash
ansible-playbook -i inventory.ini site.yml --syntax-check
ansible-playbook -i inventory.ini site.yml --list-hosts
```

`--syntax-check` giúp phát hiện nhiều lỗi YAML, cách viết task và vấn đề phân giải module/collection tại thời điểm phân tích. Tuy nhiên nó **không đảm bảo** kết nối SSH, quyền thực thi hoặc kết quả module ở máy đích sẽ thành công. `--list-hosts` xác nhận tập host từ inventory mà playbook dự định chọn.

Khi cần chạy thử thay đổi cấu hình và module hỗ trợ:

```bash
ansible-playbook -i inventory.ini site.yml \
  --limit web01 --check --diff
```

`--check` chỉ mô phỏng theo khả năng hỗ trợ của module; `--diff` có thể hiển thị khác biệt cho một số module. Chúng không phải là bảo đảm mọi thay đổi được mô phỏng hoàn chỉnh. Chỉ chạy thật sau khi xác minh phạm vi và tính phù hợp của tác vụ.

## 8. Quản lý phiên bản collection để FQCN có thể tái lập

Dùng FQCN giúp xác định tên module, nhưng **tên không gắn với một phiên bản cố định**. Ví dụ `ansible.posix.authorized_key` ở hai môi trường khác nhau có thể đến từ hai phiên bản collection.

Với dự án cần kiểm soát phụ thuộc, có thể khai báo tập collection trong `collections/requirements.yml`:

```yaml
---
collections:
  - name: ansible.posix
    version: "==2.1.0"
  - name: community.general
    version: "==9.5.0"
```

Các số phiên bản ở trên chỉ là **ví dụ minh họa cú pháp pin version**, không phải khuyến nghị dùng các phiên bản này cho mọi dự án. Hãy chọn phiên bản **thực sự tồn tại và tương thích** với phiên bản `ansible-core` đang dùng, theo chính sách kiểm thử của dự án.

Sau khi chọn được phiên bản phù hợp, cài bằng:

```bash
ansible-galaxy collection install -r collections/requirements.yml
```

Kiểm tra lại:

```bash
ansible-galaxy collection list
ansible-doc -t module ansible.posix.authorized_key
```

Một số môi trường chạy Ansible trong **Execution Environment (EE)** hoặc container; collection cần được đóng gói **trong chính môi trường thực thi** đó. Cài trên máy cá nhân sẽ không tự làm collection xuất hiện trong EE khác.

Những yếu tố cần kiểm soát khi cần tái lập:

| Thành phần | Vấn đề nếu không kiểm soát |
| --- | --- |
| Phiên bản `ansible-core` | Module tích hợp, tham số và hành vi có thể thay đổi qua phiên bản |
| Phiên bản collection | FQCN giống nhau vẫn có thể dẫn đến implementation khác |
| Collection path / EE | Máy chạy playbook không tìm thấy collection đã cài ở nơi khác |
| Phụ thuộc của module | Có module cần thêm công cụ, thư viện hoặc hệ điều hành phù hợp |
| Inventory và biến | Cùng module nhưng host/giá trị tham số khác nhau sẽ tạo trạng thái khác nhau |

Không cần thêm collection vào `requirements.yml` chỉ vì playbook dùng `ansible.builtin.ping` hay `ansible.builtin.copy`; các module này thuộc `ansible-core` được kiểm soát qua phiên bản Ansible cài đặt.

## 9. Lỗi thường gặp khi gọi FQCN

| Triệu chứng | Nguyên nhân khả dĩ | Hướng kiểm tra |
| --- | --- | --- |
| `couldn't resolve module/action 'ansible.posix.authorized_key'` | Chưa cài collection, sai tên FQCN hoặc Ansible tìm ở collection path khác | `ansible-galaxy collection list`, `ansible-doc -t module ansible.posix.authorized_key` |
| `couldn't resolve module/action` với module tích hợp | Sai chính tả FQCN, môi trường Ansible không đúng hoặc cú pháp task có vấn đề | So sánh tên với `ansible-doc`, kiểm tra `ansible --version` |
| `conflicting action statements` | Một task khai báo hai module/action trực tiếp | Mỗi task chỉ gọi một action chính; tách thành các task |
| `unsupported parameters` | Viết nhầm tên hoặc truyền tham số không được module hỗ trợ | Tra tham số đúng theo FQCN và phiên bản module |
| `UNREACHABLE!` | Kết nối tới host thất bại, không phải do FQCN | Kiểm tra inventory, IP/DNS, SSH, user, key, port |
| `FAILED!` do quyền | Module đã được phân giải nhưng tài khoản thiếu quyền | Xem `become`, sudo, quyền file/dịch vụ |
| Chạy ở máy này được nhưng máy khác thiếu module | Collection/EE/ansible-core khác nhau | So sánh phiên bản và đường dẫn collection của môi trường thực thi |
| Task bị `SKIPPED` ở `--check` | Module không hỗ trợ hoặc chỉ hỗ trợ một phần check mode | Xem tài liệu module, không kết luận chạy thật sẽ thành công |
| Lệnh dùng tên ngắn gọi nhầm implementation | Search path hoặc danh sách collection thay đổi | Chuyển sang FQCN cụ thể; kiểm tra code đang sử dụng module nào |
| `ansible-doc` tìm thấy nhưng task vẫn lỗi | Phụ thuộc ở managed node thiếu, biến undefined, sai đường dẫn hoặc quyền | Đọc thông báo module thực tế, kiểm tra các điều kiện ở host đích |

Ví dụ cách chẩn đoán:

```text
Báo couldn't resolve module/action
               |
               v
Soát đúng namespace.collection.module?
               |
               v
Tra ansible-doc -t module <FQCN>
               |
        +------+------+
        |             |
   Không tìm thấy   Tìm thấy
        |             |
        v             v
Kiểm tra collection  Kiểm tra tham số,
đã cài/đường dẫn      biến, quyền, kết nối
và phiên bản          và phụ thuộc máy đích
```

Bắt đầu bằng **lỗi cụ thể** thay vì thay module từ tên đầy đủ về tên ngắn một cách tùy ý. Tên ngắn có thể che giấu vấn đề tìm collection hoặc khiến Ansible phân giải sang một implementation khác.

## 10. Bài thực hành: chuyển từ tên ngắn sang FQCN

**Bối cảnh:** Bạn có một control node chạy Ansible và một máy Linux lab được phép quản lý. Lệnh SSH và Python trên máy đích đã hoạt động. Để minh họa cú pháp, tạo inventory `inventory.ini`:

```ini
[web]
web01 ansible_host=192.0.2.11 ansible_user=deploy
```

IP này chỉ là ví dụ; hãy thay bằng IP hoặc DNS **thật của VM lab** khi muốn kết nối.

### Bước 1 — Nhận diện các module tên ngắn

Giả sử playbook ban đầu được viết:

```yaml
---
- name: Kiem tra host web
  hosts: web
  gather_facts: false
  tasks:
    - name: Ping Ansible
      ping:

    - name: Kiem tra file cau hinh
      stat:
        path: /etc/os-release
      register: file_status

    - name: In ket qua
      debug:
        msg: "{{ file_status.stat.exists }}"
```

Hãy tìm ba module: `ping`, `stat`, `debug`. Đó là tên ngắn của các module tích hợp có FQCN tương ứng.

### Bước 2 — Viết lại bằng FQCN

Lưu thành file `site.yml`:

```yaml
---
- name: Kiem tra host web bang FQCN
  hosts: web
  gather_facts: false

  tasks:
    - name: Xac minh Ansible chay module duoc
      ansible.builtin.ping:

    - name: Kiem tra file /etc/os-release
      ansible.builtin.stat:
        path: /etc/os-release
      register: file_status

    - name: In ket qua theo inventory host
      ansible.builtin.debug:
        msg:
          host: "{{ inventory_hostname }}"
          file_exists: "{{ file_status.stat.exists }}"
```

Trong bản này, bạn chỉ đổi **cách xác định module** và trình bày kết quả rõ hơn; nhiệm vụ vẫn là kiểm tra kết nối, kiểm tra file và in thông tin.

### Bước 3 — Kiểm tra môi trường và cú pháp

```bash
ansible --version
ansible-doc -t module ansible.builtin.ping
ansible-doc -t module ansible.builtin.stat
ansible-playbook -i inventory.ini site.yml --syntax-check
ansible-playbook -i inventory.ini site.yml --list-hosts
```

Đọc đầu ra `--list-hosts` để xác nhận chỉ có `web01`. Nếu inventory có thêm host hoặc không khớp group, sửa inventory của lab trước khi chạy.

### Bước 4 — Chạy trên máy lab

```bash
ansible-playbook -i inventory.ini site.yml --limit web01
```

Nếu dùng khóa SSH riêng, thêm `--private-key <duong-dan-key>` theo chính sách của môi trường. Kết quả thành công thường có `ping: pong` và `file_exists: true` nếu máy đích có `/etc/os-release`. Task `stat` và `debug` không thay đổi file.

**Không chạy thử chỉ vì cú pháp đúng:** Bạn còn cần một VM lab có kết nối hợp lệ. Nếu chưa có máy đích, phần `ansible-doc` và `--syntax-check` vẫn là các kiểm tra hữu ích trên control node.

### Bước 5 — Thử một module trong collection bên ngoài

Mở tài liệu FQCN `ansible.posix.authorized_key`:

```bash
ansible-doc -t module ansible.posix.authorized_key
```

Nếu công cụ không tìm thấy module, kiểm tra `ansible.posix` và cài phiên bản tương thích theo quy trình dự án. Không cần chỉnh sửa `authorized_keys` để hoàn thành bài lab; mục tiêu ở bước này là **phân biệt module tích hợp với module cần collection riêng**.

## 11. Câu hỏi tự kiểm tra

**Câu 1.** Trong `community.general.ufw`, phần nào là namespace, collection và module?

**Câu 2.** Khi viết task gọi module `ansible.builtin.copy`, cần đặt dấu `:` ở đâu?

**Câu 3.** Có thể đặt `ansible.builtin.when:` thay cho `when:` trong task không?

**Câu 4.** Vì sao `ansible.posix.authorized_key` có thể không chạy trên một control node chỉ cài `ansible-core`?

**Câu 5.** Nếu cùng FQCN ở hai môi trường nhưng hành vi khác nhau, bạn nên kiểm tra yếu tố nào trước?

**Câu 6.** `ansible-playbook --syntax-check` thành công có chứng minh SSH tới toàn bộ host sẽ thành công không?

**Câu 7.** Dùng từ khóa `collections:` trong play có tự cài collection còn thiếu không?

**Đáp án:**

1. Namespace = `community`; collection = `general`; module = `ufw`.
2. Sau **toàn bộ tên**: `ansible.builtin.copy:`, rồi thụt các tham số bên dưới.
3. **Không**; `when` là task keyword, không phải module.
4. Vì `ansible.posix` là collection ngoài `ansible-core` và có thể chưa được cài trong môi trường thực thi.
5. Phiên bản `ansible-core`, phiên bản collection, collection path/EE, tham số và phụ thuộc ở máy đích.
6. **Không.** Nó kiểm tra nhiều vấn đề cú pháp/phân giải module mà không thực thi toàn bộ tác vụ trên các host.
7. **Không.** `collections:` tác động đến tìm tên ngắn, không phải công cụ cài đặt.

## 12. Checklist khi review một playbook dùng FQCN

- [ ] Mỗi task gọi module bằng đúng `namespace.collection.module` nếu module hỗ trợ FQCN.
- [ ] `name`, `when`, `register`, `become`, `tags` vẫn được đặt đúng cấp task.
- [ ] Các tham số `path`, `src`, `dest`, `state`, `mode` được kiểm tra theo **đúng module và phiên bản**.
- [ ] Đã phân biệt module `ansible.builtin` với module thuộc collection bên ngoài.
- [ ] Các collections ngoài được cài trong **môi trường thực thi thật** và quản lý phiên bản theo yêu cầu dự án.
- [ ] Không dùng FQCN để suy ra rằng host, SSH, quyền sudo, biến hay phụ thuộc máy đích đã đúng.
- [ ] Đã chạy `ansible-doc`, `--syntax-check`, `--list-hosts` để xác nhận module và phạm vi áp dụng.
- [ ] Với task thay đổi trạng thái, đã thử trên host lab bằng `--check --diff` khi hỗ trợ, rồi xác minh kết quả trước khi triển khai rộng.
- [ ] Không hiển thị mật khẩu/token trong output hoặc diff; nếu module cần bí mật, quản lý bằng Vault/secret manager và kiểm soát log.

**Ghi nhớ:** Trong playbook, viết `ansible.builtin.copy` hay `ansible.posix.authorized_key` là cách nói rõ **module nào và từ collection nào** sẽ xử lý task. FQCN giúp playbook dễ đọc, dễ tra cứu, dễ mở rộng qua roles và collections; để triển khai nhất quán trên nhiều máy, vẫn cần kiểm soát inventory, biến, phiên bản phụ thuộc, quyền và kết quả kiểm tra thay đổi.

