# Tổ chức handlers và đường dẫn tài nguyên bên trong role Ansible

## 1. Bức tranh tổng thể

Khi tự động hóa cấu hình hạ tầng bằng Ansible, một **role** gói các công việc liên quan thành một đơn vị có cấu trúc thống nhất. Role giúp dùng lại cùng logic cấu hình trên nhiều máy và môi trường mà không phải sao chép toàn bộ playbook. Hai chi tiết tưởng nhỏ nhưng quyết định tính ổn định của role là **handlers** và **cách tham chiếu tài nguyên**:

- *Handler* nhận thông báo từ task đã tạo thay đổi và thực hiện hành động cần thiết, chẳng hạn tải lại Nginx sau khi file cấu hình đổi.
- *Đường dẫn tài nguyên* cho Ansible biết lấy template, file tĩnh, file task hoặc file biến ở đâu trên máy điều khiển (controller), đồng thời phân biệt rõ chúng với đường dẫn đích trên máy được quản lý (managed host).

Tổ chức tốt hai phần này giúp role rõ ràng, chạy lại ít thay đổi không cần thiết, giảm khởi động lại dịch vụ và dễ chia sẻ qua repository hoặc collection. Trong phạm vi module quản lý cấu hình Ansible, bạn sẽ kết hợp cấu trúc role, inventory, biến Jinja2, các module cấu hình và bước kiểm tra trước khi chạy trên nhiều host.

**Mục tiêu học tập:** Sau bài này, bạn có thể giải thích vòng đời `notify` → `handler`, dùng `listen` để gom thông báo, tổ chức `handlers/main.yml`, xác định đúng `src` của `copy`/`template`, dùng `role_path` khi cần đường dẫn chính xác, nhận diện lỗi đụng tên handler và kiểm tra một role trước khi triển khai.

## 2. Cấu trúc thư mục chuẩn của role

Một role ví dụ có tên `demo_web`:

```text
ansible-project/
├── inventory.ini
├── site.yml
└── roles/
    └── demo_web/
        ├── defaults/
        │   └── main.yml
        ├── vars/
        │   └── main.yml                 # Tùy chọn
        ├── tasks/
        │   ├── main.yml
        │   ├── prepare.yml
        │   └── deploy.yml
        ├── handlers/
        │   ├── main.yml
        │   └── service.yml              # Tùy chọn
        ├── templates/
        │   └── demo.conf.j2
        ├── files/
        │   └── static/
        │       └── index.html
        └── meta/
            └── main.yml                 # Tùy chọn
```

| Thư mục | Chứa gì? | Cách Ansible thường sử dụng |
| --- | --- | --- |
| `tasks/` | Danh sách task của role | Tự nạp `tasks/main.yml`; dùng `import_tasks`/`include_tasks` cho file phụ. |
| `handlers/` | Task chỉ chạy khi được thông báo thay đổi | Tự nạp `handlers/main.yml`; có thể tách thêm file handler. |
| `templates/` | Template xử lý bằng Jinja2 | Module `ansible.builtin.template` thường tìm `src` tại đây. |
| `files/` | Tập tin tĩnh, script, dữ liệu đi kèm | Module `ansible.builtin.copy` hoặc `ansible.builtin.script` có thể tìm tài nguyên tại đây. |
| `defaults/` | Biến mặc định dễ ghi đè | Tự nạp `defaults/main.yml`, độ ưu tiên biến thấp. |
| `vars/` | Biến nội bộ có độ ưu tiên cao hơn defaults | Tự nạp `vars/main.yml`; file khác phải nạp rõ ràng khi cần. |
| `meta/` | Metadata và phụ thuộc role | `meta/main.yml` có thể khai báo dependencies. |

Không nhất thiết phải có tất cả thư mục. Một role tối giản thường chỉ cần `tasks/main.yml`; khi role phát triển, tách template, file tĩnh và handler ra đúng vị trí. **Chỉ đặt file vào `handlers/` không có nghĩa Ansible tự thực thi file đó.** Ansible tự đọc entry point `handlers/main.yml`; các file handler khác cần được liên kết từ entry point bằng cơ chế phù hợp.

Trong playbook, gọi role theo cấu trúc chuẩn:

```yaml
# site.yml
---
- name: Cấu hình các máy web
  hosts: webservers
  become: true
  roles:
    - demo_web
```

`hosts` nằm ở play nên role chạy trên các host thuộc nhóm `webservers` trong inventory. `become: true` cấp quyền cao hơn cho các task cần sửa file hệ thống hoặc điều khiển service. Nếu dùng đường dẫn role không tiêu chuẩn, có thể cấu hình `roles_path` trong `ansible.cfg` hoặc phân phối role dưới dạng collection.

## 3. Handler là gì, lúc nào chạy?

Một task cấu hình thường cần phát hiện thay đổi bằng `changed` và chỉ khởi động lại/tải lại dịch vụ khi thực sự cần. Handler giải quyết yêu cầu này:

```yaml
# roles/demo_web/tasks/deploy.yml
---
- name: Cập nhật file cấu hình Nginx
  ansible.builtin.template:
    src: demo.conf.j2
    dest: /etc/nginx/conf.d/ansible_demo.conf
    owner: root
    group: root
    mode: "0644"
  notify: Reload Nginx
```

```yaml
# roles/demo_web/handlers/main.yml
---
- name: Reload Nginx
  ansible.builtin.service:
    name: nginx
    state: reloaded
```

Nếu template đã giống file đích, task trả trạng thái `ok`; handler **không được thông báo**. Nếu nội dung hoặc thuộc tính file khác, task trả `changed`, tên `Reload Nginx` được đưa vào hàng đợi handler cho host đó. Ansible không nhất thiết chạy handler ngay tại task `notify`.

Các quy tắc quan trọng:

1. `notify` dùng tên handler (`name`) hoặc chủ đề mà handler đăng ký qua `listen`. Tên phải khớp chính xác, bao gồm hoa/thường và dấu cách.
2. Handler chỉ được kích hoạt khi task thông báo có trạng thái `changed`. Nhiều task có thể thông báo cùng một handler.
3. Nếu cùng handler được thông báo nhiều lần trước một thời điểm xử lý, Ansible **gộp** lại và chạy tối đa một lần cho mỗi host trong lượt xử lý đó. Khi handler được thông báo lại sau một lần flush, nó có thể chạy thêm lần nữa.
4. Handler chạy **theo thứ tự được định nghĩa/nạp**, không dựa trên thứ tự các tên trong danh sách `notify`.
5. Ansible thường xử lý handler sau các phần `pre_tasks`, `roles`/`tasks` và `post_tasks`. Vì thế handler được thông báo trong role thường chạy sau phần role và task của play, trước khi chuyển sang `post_tasks`.
6. Một host bị lỗi trước thời điểm flush có thể không chạy handler chờ sẵn. Cờ `--force-handlers` có thể giúp chạy handler đã thông báo trên host bị lỗi tác vụ, nhưng không giải quyết host mất kết nối.

Nếu viết `state: restarted` dưới dạng task thông thường, service có thể restart trong mọi lần chạy. Đặt tác vụ đó trong handler và kích hoạt bằng thay đổi cấu hình giúp đáp ứng mục tiêu **idempotency**: chạy lại playbook mà không thay đổi đầu vào thì không gây thêm thao tác không cần thiết.

### `listen`: đặt một tên sự kiện cho nhiều handler

Khi cần kiểm tra cú pháp rồi tải lại dịch vụ, thay vì thông báo hai tên handler riêng lẻ, hãy phát ra một chủ đề:

```yaml
# tasks/deploy.yml — một task trong role
- name: Cập nhật cấu hình
  ansible.builtin.template:
    src: demo.conf.j2
    dest: /etc/nginx/conf.d/ansible_demo.conf
  notify: apply demo_web configuration
```

```yaml
# handlers/main.yml — hai handler cùng lắng nghe một sự kiện
---
- name: demo_web | Validate Nginx configuration
  ansible.builtin.command: /usr/sbin/nginx -t
  changed_when: false
  listen: apply demo_web configuration

- name: demo_web | Reload Nginx
  ansible.builtin.service:
    name: nginx
    state: reloaded
  listen: apply demo_web configuration
```

`notify: apply demo_web configuration` thông báo **cả hai** handler có `listen` trùng chủ đề. Ansible chạy lần lượt theo thứ tự đã khai báo: kiểm tra cấu hình trước, reload sau. Task kiểm tra dùng `changed_when: false` vì `nginx -t` là phép kiểm tra và không nên tạo thay đổi. Nếu lệnh kiểm tra trả mã lỗi, tác vụ handler thất bại; cần sửa cấu hình trước khi cho phép reload an toàn.

Nên đặt tên handler riêng biệt và ổn định, ví dụ `demo_web | Reload Nginx`; tên `listen` biểu diễn sự kiện nghiệp vụ, ví dụ `apply demo_web configuration`. **Không đưa biến Jinja2 vào chuỗi `listen`:** đây là tên chủ đề tĩnh. Biến có thể sử dụng trong tham số module của handler.

### Minh họa dòng sự kiện

```mermaid
flowchart TD
    A["Task template trong role"] --> B{"Nội dung đích thay đổi?"}
    B -->|Không| C["ok: không notify"]
    B -->|Có| D["changed: notify chủ đề"]
    D --> E["Hàng đợi handler của host"]
    E --> F["Validate Nginx"]
    F -->|Hợp lệ| G["Reload Nginx"]
    F -->|Lỗi| H["Báo thất bại để điều tra"]
```

## 4. Ví dụ xuyên suốt: role cấu hình Nginx trên Ubuntu

Ví dụ dưới đây dùng máy Ubuntu thử nghiệm có Nginx và quyền `become`. File `demo.conf.j2` cấu hình một site trên cổng `8080`; file `index.html` minh họa tài nguyên tĩnh. **Chỉ chạy trên máy lab hoặc môi trường được phép cấu hình**, vì các task sẽ cài package, tạo file dưới `/etc/nginx/` và thay đổi trạng thái service. Địa chỉ IP minh họa cần được thay bằng địa chỉ thật của máy test.

### 4.1. Inventory và playbook gọi role

`inventory.ini`:

```ini
[webservers]
ubuntu-lab ansible_host=192.0.2.10 ansible_user=ubuntu
```

`site.yml`:

```yaml
---
- name: Cấu hình website minh họa
  hosts: webservers
  become: true
  roles:
    - role: demo_web
```

### 4.2. Biến mặc định trong role

`roles/demo_web/defaults/main.yml`:

```yaml
---
demo_web_port: 8080
demo_web_root: /srv/ansible-demo-web
demo_web_service: nginx
```

Các biến này có độ ưu tiên thấp, phù hợp để `group_vars`, `host_vars` hoặc tham số của playbook tùy biến cho staging/production. Với cấu hình cần cho phép người dùng role ghi đè, đặt trong `defaults` thường dễ bảo trì hơn `vars/main.yml` (độ ưu tiên cao hơn).

### 4.3. Chia nhỏ `tasks/main.yml`

`roles/demo_web/tasks/main.yml`:

```yaml
---
- name: Chuẩn bị Nginx và thư mục website
  ansible.builtin.import_tasks: prepare.yml

- name: Đưa nội dung website lên máy đích
  ansible.builtin.import_tasks: deploy.yml
```

Vì đang ở trong role, `prepare.yml` và `deploy.yml` được tìm trong ngữ cảnh `tasks/` của role. `import_tasks` nạp tĩnh nên thuận lợi cho lệnh `--list-tasks`; nếu cần chọn file theo điều kiện chạy trên từng host thì `include_tasks` có thể thích hợp hơn.

`roles/demo_web/tasks/prepare.yml`:

```yaml
---
- name: Cài Nginx từ kho gói Ubuntu
  ansible.builtin.apt:
    name: nginx
    state: present
    update_cache: true

- name: Tạo thư mục chứa website
  ansible.builtin.file:
    path: "{{ demo_web_root }}"
    state: directory
    owner: root
    group: root
    mode: "0755"

- name: Bảo đảm Nginx đang chạy và được bật khi khởi động
  ansible.builtin.service:
    name: "{{ demo_web_service }}"
    state: started
    enabled: true
```

`roles/demo_web/tasks/deploy.yml`:

```yaml
---
- name: Chép trang HTML tĩnh
  ansible.builtin.copy:
    src: static/index.html
    dest: "{{ demo_web_root }}/index.html"
    owner: root
    group: root
    mode: "0644"

- name: Render cấu hình site từ Jinja2
  ansible.builtin.template:
    src: demo.conf.j2
    dest: /etc/nginx/conf.d/ansible_demo.conf
    owner: root
    group: root
    mode: "0644"
  notify: apply demo_web configuration
```

Điểm cần quan sát: `copy.src` là `static/index.html`, tương ứng `roles/demo_web/files/static/index.html`. `template.src` là `demo.conf.j2`, tương ứng `roles/demo_web/templates/demo.conf.j2`. Không cần viết chuỗi `roles/demo_web/files/` hay `roles/demo_web/templates/` trong `src` vì Ansible dùng ngữ cảnh hiện tại của role để tìm chúng.

### 4.4. File template và nội dung tĩnh

`roles/demo_web/templates/demo.conf.j2`:

```nginx
server {
    listen {{ demo_web_port }};
    server_name _;
    root {{ demo_web_root }};
    index index.html;

    location / {
        try_files $uri $uri/ =404;
    }
}
```

`roles/demo_web/files/static/index.html`:

```html
<!doctype html>
<html lang="vi">
  <head><meta charset="utf-8"><title>Ansible role demo</title></head>
  <body><h1>Role demo_web hoạt động</h1></body>
</html>
```

Ở task `template`, Jinja2 thay `{{ demo_web_port }}` và `{{ demo_web_root }}` theo biến hiện có đối với từng host. Task `copy` chuyển nguyên nội dung file HTML, không xử lý Jinja2. Nếu HTML cần biến động, hãy đặt nó trong `templates/` và sử dụng `template`.

### 4.5. Định nghĩa handlers trong role

`roles/demo_web/handlers/main.yml`:

```yaml
---
- name: demo_web | Validate Nginx configuration
  ansible.builtin.command: /usr/sbin/nginx -t
  changed_when: false
  listen: apply demo_web configuration

- name: demo_web | Reload Nginx
  ansible.builtin.service:
    name: "{{ demo_web_service }}"
    state: reloaded
  listen: apply demo_web configuration
```

Khi file cấu hình site thay đổi, cả hai handler được xếp lịch cho từng host bị thay đổi. Nếu chỉ thay `index.html`, ví dụ này **không reload Nginx** bởi vì việc cập nhật nội dung tĩnh không đòi hỏi reload cấu hình. Lần chạy tiếp theo với đầu vào không đổi sẽ không phát `notify` từ task template.

### 4.6. Kiểm tra và chạy trong lab

Từ thư mục `ansible-project`, sau khi thay IP và thông tin SSH:

```bash
# Kiểm tra cú pháp và khả năng tìm role, task, handler.
ansible-playbook -i inventory.ini site.yml --syntax-check

# Xem host đích và task được nạp tĩnh.
ansible-playbook -i inventory.ini site.yml --list-hosts
ansible-playbook -i inventory.ini site.yml --list-tasks

# Mô phỏng các thay đổi; --diff hiển thị khác biệt khi module hỗ trợ.
ansible-playbook -i inventory.ini site.yml --check --diff

# Sau khi xác minh môi trường thử nghiệm, thực hiện thay đổi.
ansible-playbook -i inventory.ini site.yml

# Trên máy đích, kiểm tra Nginx và site thử nghiệm.
sudo nginx -t
curl -I http://127.0.0.1:8080/
```

`--check` không bảo đảm sẽ mô phỏng đầy đủ chuỗi cài package rồi kích hoạt service: module có mức hỗ trợ check mode khác nhau. Một máy chưa cài Nginx có thể yêu cầu chạy thử thật trên VM dùng một lần để kiểm chứng. Lệnh `curl` cuối chạy **trên máy được quản lý**, hoặc qua SSH đến máy đó; nếu truy cập từ máy điều khiển, cần sử dụng địa chỉ mạng có thể kết nối đến cổng `8080`.

## 5. Đường dẫn tài nguyên: máy điều khiển và máy đích

Trong task Ansible có hai loại đường dẫn, rất dễ nhầm khi mới dùng role:

| Module/tham số | Đường dẫn đó nằm ở đâu? | Ví dụ trong `demo_web` |
| --- | --- | --- |
| `ansible.builtin.copy: src` (mặc định) | File trên **controller**, được tìm theo ngữ cảnh `files/` | `static/index.html` → `roles/demo_web/files/static/index.html` |
| `ansible.builtin.template: src` | Template trên **controller**, được tìm theo ngữ cảnh `templates/` | `demo.conf.j2` → `roles/demo_web/templates/demo.conf.j2` |
| `ansible.builtin.import_tasks: file` | File task trên **controller**, thường trong `tasks/` | `prepare.yml` → `roles/demo_web/tasks/prepare.yml` |
| `ansible.builtin.include_vars: file` | File biến trên **controller**, có thể ở `vars/` trong role | `tuning.yml` → `roles/demo_web/vars/tuning.yml` |
| `copy.dest`, `template.dest`, `file.path` | Đường dẫn trên **managed host** | `/etc/nginx/conf.d/ansible_demo.conf` |
| `ansible.builtin.copy: remote_src: true` | `src` lúc này nằm trên **managed host** | Chép một file đã có sẵn từ vị trí này sang vị trí khác trên host đó |

**Cách Ansible tìm file tương đối:** Với tài nguyên local được tham chiếu từ task, Ansible tìm trong thư mục phù hợp của role hiện tại (`files/`, `templates/`, `tasks/`, `vars/` tùy loại), xét ngữ cảnh role cha nếu có, rồi đến thư mục chứa task và playbook. Nó có thể thử nhiều vị trí theo một *search stack*. Thư mục bạn đang đứng trong terminal khi chạy `ansible-playbook` **không phải** nguồn tìm file tương đối mặc định cho những tham số này.

Ví dụ với role vừa xây dựng:

```yaml
# ĐÚNG: các src được phân giải theo role
- name: Chép một file từ files/
  ansible.builtin.copy:
    src: static/index.html
    dest: /tmp/ansible-index.html

- name: Tạo file cấu hình từ templates/
  ansible.builtin.template:
    src: demo.conf.j2
    dest: /tmp/ansible-demo.conf
```

Tránh viết `src: files/static/index.html` khi tệp đã nằm tại `roles/demo_web/files/static/index.html`: phần `files/` không cần nhắc lại và có thể dẫn tới việc Ansible tìm ở vị trí ngoài dự kiến. Cũng tránh chuỗi như `../../../../../shared/config` vì chúng dễ hỏng khi đóng gói role hoặc thay đổi cấu trúc repository.

### 5.1. Khi nào cần `role_path`?

`role_path` là magic variable chứa đường dẫn tuyệt đối đến thư mục role của task đang chạy. Trong phần lớn lệnh `copy`, `template` và import file task, **không cần** sử dụng `role_path` vì Ansible đã có cơ chế tìm file. Biến này hữu ích khi dùng lookup plugin hoặc một công cụ cần đường dẫn tường minh:

```yaml
# Task nằm trong role demo_web.
- name: Đọc file banner của role trên controller
  ansible.builtin.debug:
    msg: "{{ lookup('ansible.builtin.file', role_path ~ '/files/banner.txt') }}"
```

Task này chỉ đúng nếu role có file `files/banner.txt`. `lookup('file', ...)` đọc nội dung trên **controller**, không đọc file trên remote. Không dùng ví dụ này để in hoặc log secret; với thông tin nhạy cảm, dùng Ansible Vault/secret manager và cấu hình `no_log` khi cần.

Các biến đường dẫn cần phân biệt:

- `role_path`: thư mục role hiện tại trong ngữ cảnh thực thi task của role.
- `playbook_dir`: thư mục của playbook tương ứng, hữu ích với tài nguyên gắn chặt vào entry point.
- `inventory_dir`: thư mục của nguồn inventory, khi phù hợp với loại inventory đang dùng.
- `ansible_search_path`: danh sách đường dẫn Ansible xem xét khi tìm tài nguyên local tương đối; hữu ích để debug.

Ví dụ kiểm tra search path từ một task đang chạy trong role:

```yaml
- name: Xem các thư mục Ansible tra cứu tài nguyên local
  ansible.builtin.debug:
    var: ansible_search_path
```

Có thể tăng mức log bằng `-vvvvv` khi điều tra lỗi tìm file. Không đồng nhất đường dẫn `src` với `dest`, và không mặc định lấy đường dẫn từ thư mục hiện hành của shell.

## 6. Tách nhỏ handlers, tasks và biến mà không mất ngữ cảnh

Khi role lớn, bạn có thể chia `handlers/main.yml` thành nhiều file. Một cách tĩnh và dễ theo dõi là import các danh sách handler:

```yaml
# roles/demo_web/handlers/main.yml
---
- name: Nạp các handler cho service web
  ansible.builtin.import_tasks: service.yml
```

```yaml
# roles/demo_web/handlers/service.yml
---
- name: demo_web | Reload Nginx
  ansible.builtin.service:
    name: "{{ demo_web_service }}"
    state: reloaded
  listen: apply demo_web configuration
```

Trong trường hợp này, Ansible nạp handler có tên `demo_web | Reload Nginx` từ file phụ và bạn có thể thông báo tên đó hoặc chủ đề `apply demo_web configuration`. **Không `notify` tên dòng `import_tasks`** vì chính dòng import tĩnh không phải handler độc lập để gọi; các handler được import mới là đích thông báo.

Tương tự, file `tasks/main.yml` có thể dùng `import_tasks` để luôn nạp phần việc cố định hoặc `include_tasks` để chọn phần việc ở runtime:

```yaml
# roles/demo_web/tasks/main.yml
---
- name: Nạp phần chuẩn bị cố định
  ansible.builtin.import_tasks: prepare.yml

- name: Nạp tác vụ theo họ hệ điều hành
  ansible.builtin.include_tasks: "{{ ansible_facts['os_family'] | lower }}.yml"
```

Với cách nạp theo hệ điều hành, role phải có các file tương ứng trong `tasks/` và play phải thu thập fact (`gather_facts: true`) hoặc cung cấp fact hợp lệ trước khi include. Việc phân loại theo distro có thể cần quy tắc riêng vì tên `os_family` không trùng tên distribution.

File `vars/main.yml` được Ansible nạp theo cấu trúc role. Nếu có biến phụ `vars/tuning.yml`, nạp nó ở task có nhu cầu:

```yaml
- name: Nạp cấu hình tinh chỉnh của role
  ansible.builtin.include_vars:
    file: tuning.yml
```

Biến từ `include_vars` có thể ghi đè các giá trị khác theo thứ tự ưu tiên biến của Ansible, nên chỉ dùng khi thực sự muốn thêm nguồn biến. Các cấu hình mà người dùng role cần điều chỉnh thường nên đặt ở `defaults/main.yml`; còn file `vars` phù hợp cho các hằng số ít muốn cho ghi đè.

## 7. Phạm vi handler giữa các role và va chạm tên

Điểm dễ gây hiểu nhầm: handler được khai báo trong role **không bị cô lập tuyệt đối trong role**. Ansible đưa chúng vào phạm vi handler chung của *play*. Vì vậy task ở role hoặc ở play khác có thể thông báo một handler đã được nạp, và hai role cùng đặt handler `Restart service` có thể đụng tên nhau.

Khi nhiều handler có **cùng `name`**, handler được nạp sau có thể che handler trước; thông báo theo tên thông thường sẽ không chọn được handler bị che. Để tránh lỗi khó phát hiện:

- Đặt tên đủ cụ thể, chẳng hạn `demo_web | Reload Nginx` thay cho `Restart service`.
- Dùng `listen` có tên sự kiện rõ ràng như `apply demo_web configuration` khi nhiều handler phục vụ cùng một thay đổi.
- Nếu cần chọn chính xác handler của role khi có tên trùng, Ansible hỗ trợ gọi dưới dạng `role_name : handler_name`, ví dụ `notify: "demo_web : Reload Nginx"` khi role `demo_web` có handler tên `Reload Nginx`.

Thời điểm nạp handler còn tùy cách dùng role:

| Cách gọi role | Thời điểm handler của role có mặt trong play | Hệ quả |
| --- | --- | --- |
| `roles:` | Khi Ansible chuẩn bị play | Task có thể thông báo handler đã nạp. |
| `ansible.builtin.import_role` | Khi phân tích playbook (tĩnh) | Handler sẵn có từ cấu trúc được import. |
| `ansible.builtin.include_role` | Khi task include thực sự chạy (động) | Task chạy trước include không thể giả định handler của role đã tồn tại. |

Thứ tự nạp handler trong cùng play về nguyên tắc là: từ `roles:`, rồi các handler trực tiếp trong `handlers:` của play, tiếp theo là role `import_role`, cuối cùng là role `include_role` khi được thực thi. Vì vậy, nếu một tên handler xuất hiện ở nhiều nơi, hãy kiểm tra cách nạp trước khi lý giải handler nào được gọi.

## 8. Điều khiển thời điểm chạy handler

Đôi khi bạn cần reload cấu hình **trước** task health check thay vì chờ đến cuối nhóm `roles`/`tasks`. Khi ấy dùng `ansible.builtin.meta: flush_handlers` để thực thi những handler đang chờ:

```yaml
---
- name: Triển khai website và xác minh HTTP
  hosts: webservers
  become: true
  tasks:
    - name: Nạp role demo_web
      ansible.builtin.import_role:
        name: demo_web

    - name: Áp dụng các handler đã được thông báo
      ansible.builtin.meta: flush_handlers

    - name: Kiểm tra HTTP trên chính máy đích
      ansible.builtin.uri:
        url: "http://127.0.0.1:{{ demo_web_port }}/"
        status_code: 200
```

`flush_handlers` kích hoạt **tất cả handler đang chờ trong play**, không chỉ handler của role vừa gọi. Vì vậy, chỉ đặt nó tại ranh giới mà bạn chấp nhận mọi thay đổi đã thông báo trước đó được áp dụng. Nếu sau flush lại có task mới `changed` và `notify`, handler có thể chạy thêm một lần ở flush tiếp theo.

Lưu ý khác: mặc định handler không nhất thiết chạy trên host đã bị đánh dấu failed trước khi flush. `--force-handlers` là lựa chọn vận hành cần đánh giá theo rủi ro; nó không làm host `unreachable` trở nên truy cập được. Đừng coi handler là cơ chế rollback hoặc giao dịch bảo đảm mọi máy đều nhất quán ngay khi có lỗi.

Với nhiều máy, mỗi host nhận notify theo trạng thái thay đổi của chính host đó; một host thay đổi cấu hình không có nghĩa mọi host đều phải reload. Khi cần rollout từng đợt, hãy kết hợp `serial`, giới hạn inventory/`--limit` và kiểm tra sức khỏe phù hợp với dịch vụ.

## 9. Các lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
| --- | --- | --- |
| `The requested handler ... was not found` | `notify` sai tên/chủ đề; handler nằm trong file phụ nhưng chưa import; `include_role` chưa thực thi. | So khớp chính xác `notify` với `name` hoặc `listen`; kiểm tra cách nạp role và `handlers/main.yml`. |
| Chạy lại playbook vẫn reload/restart | Task thông báo luôn trả `changed`; dùng `shell`/`command` không đặt `changed_when` phù hợp; template thay đổi không ổn định. | Xem kết quả task, so sánh diff, sửa logic idempotent và chỉ notify nơi cần. |
| Handler có tên đúng nhưng thao tác nhầm dịch vụ | Handler trùng tên giữa nhiều role, handler sau che handler trước. | Đặt tên có tiền tố role, kiểm tra thứ tự nạp hoặc dùng cú pháp tên role. |
| Task báo `Could not find or access ...` | `src` trỏ sai thư mục; viết thừa `files/`/`templates/`; file không được đưa vào role. | Kiểm tra `src` tương đối với thư mục chuẩn, in `ansible_search_path`, dùng log chi tiết. |
| Template có biến nhưng `copy` tạo ra nguyên văn `{{ variable }}` | Dùng `copy` cho nội dung cần Jinja2. | Chuyển tệp sang `templates/` và dùng `template`. |
| File nằm trên managed host nhưng `copy.src` báo không tìm thấy | `src` mặc định được đọc trên controller. | Dùng `remote_src: true` khi file nguồn đã nằm trên remote và không cần xử lý template. |
| Task health check chạy trước reload | Handler đang chờ đến cuối phần task. | Chèn `meta: flush_handlers` ở ranh giới thích hợp và hiểu rằng nó flush toàn bộ hàng đợi của play. |
| Role chạy tốt ở máy của tác giả nhưng lỗi khi chuyển repository | Dùng đường dẫn tuyệt đối riêng máy hoặc nhiều `../`; phụ thuộc CWD. | Đặt tài nguyên dưới thư mục chuẩn của role; dùng đường dẫn rõ ràng theo `role_path` nếu plugin thực sự cần. |
| `--check` có kết quả khác lúc chạy thật | Module/package/service hỗ trợ check mode khác nhau; tài nguyên cài đặt chưa tồn tại. | Xác nhận cú pháp, `--check --diff`, sau đó thử trên VM/sandbox trước production. |
| Handler không chạy khi task sau đó fail | Host thất bại trước thời điểm xử lý handler. | Điều tra lỗi task, đánh giá `--force-handlers` và thử trên môi trường kiểm soát. |

## 10. Quy tắc thực hành khi phát triển role dùng chung

1. **Giữ entry point rõ ràng:** `tasks/main.yml` và `handlers/main.yml` có trách nhiệm kết nối những file phụ; người đọc có thể lần theo toàn bộ luồng chạy từ hai file này.
2. **Dùng sự kiện mô tả ý định:** `notify: apply demo_web configuration` giúp task không phải biết cụ thể có bao nhiêu handler đang lắng nghe.
3. **Hạn chế thao tác service:** Chỉ notify khi cấu hình thay đổi và ưu tiên reload khi dịch vụ hỗ trợ tải lại an toàn; dùng restart khi thay đổi thật sự bắt buộc.
4. **Phân biệt local và remote:** File `src` của `template`/`copy` mặc định ở controller, còn `dest` ở managed host. Không phỏng đoán dựa vào CWD.
5. **Tách giá trị có thể tùy biến:** Đưa cổng dịch vụ, đường dẫn đích và tên service vào `defaults/main.yml`, tham chiếu chúng qua Jinja2 ở task/handler/template.
6. **Giữ secret ra khỏi tài nguyên công khai:** Không đặt token/mật khẩu dạng thuần trong `files/`, `templates/` hoặc thông báo debug; nếu cần, dùng Ansible Vault hay secret manager, hạn chế log bằng `no_log` có chọn lọc.
7. **Kiểm tra trước khi thay đổi hàng loạt:** Chạy `--syntax-check`, `--list-hosts`, `--list-tasks`, `--check --diff`; triển khai trên host thử nghiệm rồi mới mở rộng phạm vi qua inventory và `serial`.

## 11. Bài tập thực hành

**Bài 1 — Khảo sát tài nguyên.** Với role `demo_web`, tạo thêm `files/static/robots.txt` và một task `copy` đưa nó đến `{{ demo_web_root }}/robots.txt`. Giải thích vì sao giá trị `src: static/robots.txt` đủ để Ansible tìm file. Đổi `src` sang một tên không tồn tại để quan sát thông báo lỗi và kiểm tra `ansible_search_path`.

**Bài 2 — Theo dõi handler.** Thay `demo_web_port` từ `8080` thành `8081` trên một máy thử nghiệm. Dự đoán task nào có trạng thái `changed` và các handler nào được gọi. Chạy lại không đổi đầu vào và so sánh số lần reload. Giải thích vì sao `copy` của HTML không cần thông báo reload.

**Bài 3 — Điều khiển thời điểm flush.** Thêm health check HTTP sau role. Quan sát kết quả khi bỏ `meta: flush_handlers` và khi thêm nó, trong tình huống template thay đổi. Trình bày lý do cần áp dụng cấu hình trước khi kiểm tra cổng mới.

**Bài 4 — Chia handler ra file phụ.** Chuyển handler `demo_web | Reload Nginx` sang `handlers/service.yml` và thêm `import_tasks` ở `handlers/main.yml`. Dùng `notify` cùng chủ đề `apply demo_web configuration`; kiểm tra handler có được nạp đúng không. Nếu giữ cả handler validate, hãy bảo đảm hai handler cùng được nạp theo thứ tự mong muốn.

**Câu hỏi tự đánh giá:**

1. Khi một task `copy` trả `ok`, câu lệnh `notify` có làm handler chạy không? Vì sao?
2. Handler trong role có thể được task bên ngoài role thông báo không? Hai handler trùng tên gây rủi ro gì?
3. Tại sao `src: demo.conf.j2` của module `template` tìm được file trong `templates/` dù task nằm trong `tasks/deploy.yml`?
4. Khác biệt giữa `role_path`, `playbook_dir` và `dest` trên managed host là gì?
5. Vì sao gọi `meta: flush_handlers` có thể ảnh hưởng đến nhiều role trong cùng play?

## Tài liệu tham khảo

- [Ansible Community Documentation — Roles](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_reuse_roles.html): cấu trúc thư mục, cách nạp role và các file entry point.
- [Ansible Community Documentation — Handlers: running operations on change](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_handlers.html): `notify`, `listen`, phạm vi, thứ tự và thời điểm chạy handler.
- [Ansible Community Documentation — Search paths in Ansible](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbook_pathing.html): cơ chế phân giải file local tương đối và `ansible_search_path`.
- [Ansible Lint — no-relative-paths](https://docs.ansible.com/projects/lint/rules/no-relative-paths/): khuyến nghị đặt file trong `files/`, template trong `templates/`.

**Ghi nhớ:** Cấu trúc role giúp Ansible nạp đúng task, handler và tài nguyên; `notify`/`listen` bảo đảm thao tác dịch vụ chỉ được lên lịch khi có thay đổi thực sự. Khi luôn xác định được file nằm trên controller hay host được quản lý, và chủ động kiểm soát thời điểm flush handler, role sẽ dễ tái sử dụng hơn trong quy trình cấu hình nhiều máy.
