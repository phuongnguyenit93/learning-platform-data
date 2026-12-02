# Khai báo biến đầu vào và giá trị mặc định trong Ansible Roles

Trong Ansible, **role** đóng gói tasks, handlers, templates và các biến thành một đơn vị cấu hình có thể tái sử dụng. Muốn dùng cùng một role cho nhiều máy hoặc môi trường, ta cần phân biệt rõ **giá trị mặc định mà role cung cấp** với **giá trị đầu vào do nơi gọi role truyền vào**. Ví dụ, role cấu hình Nginx có thể dùng cổng `8080` theo mặc định, nhưng máy production cần cổng `80` mà không phải sửa code của role.

Bài học thuộc phần **Roles** của module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`. Đây là một kỹ năng nền tảng để tự động hóa cấu hình hạ tầng nhất quán bằng Ansible: kết hợp inventory, playbook, module, biến Jinja2 và role trước khi mở rộng sang collections, Vault và quy trình kiểm tra thay đổi.

## 1. Sau bài học, bạn làm được gì?

- Khai báo các tham số tùy chỉnh được trong `roles/<ten_role>/defaults/main.yml`.
- Biết khi nào nên dùng `defaults/main.yml`, `vars/main.yml` hoặc biến từ inventory/playbook.
- Truyền biến vào role qua `roles:`, `include_role`, `group_vars` và `host_vars`.
- Hiểu nguồn nào thắng khi cùng một tên biến xuất hiện ở nhiều nơi.
- Mô tả và kiểm tra hợp đồng đầu vào của role bằng `meta/argument_specs.yml`.
- Tránh các lỗi thường gặp với kiểu dữ liệu, giá trị rỗng, biến bí mật và cấu trúc dictionary.

## 2. Role nhận đầu vào như thế nào?

Hãy coi role là một thành phần cấu hình có **giao diện đầu vào**. Role khai báo các biến có tên rõ ràng; tasks và templates đọc những biến đó. Khi sử dụng role, playbook hoặc inventory có thể cung cấp giá trị thích hợp cho từng nhóm máy.

```mermaid
flowchart LR
    A[defaults/main.yml<br/>Giá trị mặc định] --> D[Biến có hiệu lực trong role]
    B[group_vars, host_vars<br/>Cấu hình theo máy] --> D
    C[Playbook / tham số role<br/>Giá trị khi gọi] --> D
    D --> E[tasks/main.yml]
    D --> F[templates/*.j2]
    E --> G[Trạng thái máy đích]
    F --> G
```

Sơ đồ thể hiện các **nguồn cung cấp giá trị**, không hàm ý tất cả nguồn có mức ưu tiên như nhau. Ansible xác định giá trị cuối cùng dựa trên quy tắc *variable precedence*, được trình bày ở mục 5.

Cấu trúc thường gặp của một role:

```text
roles/
└── nginx_site/
    ├── defaults/
    │   └── main.yml          # Giá trị công khai có thể ghi đè
    ├── vars/
    │   └── main.yml          # Biến nội bộ ưu tiên cao, nếu cần
    ├── tasks/
    │   └── main.yml          # Các bước cấu hình
    ├── templates/
    │   └── site.conf.j2      # Mẫu cấu hình sử dụng biến
    ├── handlers/
    │   └── main.yml          # Xử lý khi cấu hình thay đổi
    └── meta/
        └── argument_specs.yml # Đặc tả và kiểm tra đầu vào (tùy chọn)
```

Không bắt buộc role phải có đủ mọi thư mục. Ansible tự nạp `main.yml` ở các thư mục role thông dụng khi role được sử dụng.

### `defaults/main.yml` và `vars/main.yml` khác nhau thế nào?

| Tiêu chí | `defaults/main.yml` | `vars/main.yml` |
|---|---|---|
| Mục đích chính | Khai báo cấu hình mặc định cho người dùng role tùy chỉnh | Khai báo biến role có độ ưu tiên cao |
| Độ ưu tiên | Rất thấp; inventory, play và phần lớn nguồn biến khác ghi đè được | Cao hơn inventory và play vars; việc ghi đè thường khó hơn |
| Giá trị nên đặt | Cổng, đường dẫn triển khai, tên service, tùy chọn tính năng | Hằng số hoặc chi tiết nội bộ thực sự cần mức ưu tiên cao |
| Khuyến nghị | Nơi mặc định cho các tham số đầu vào công khai | Dùng có chủ đích; không đặt cấu hình muốn tùy chỉnh tại đây |

Ví dụ, nếu đặt `nginx_site_port: 8080` trong `vars/main.yml`, việc khai báo `nginx_site_port: 80` ở `group_vars` **không ghi đè được** giá trị đó. Đây là nguyên nhân phổ biến khiến role dường như “không nhận biến”.

> **Nguyên tắc thiết kế:** Biến nào là lựa chọn cấu hình của người gọi thì nên khai báo trong `defaults/main.yml`. Đặt tiền tố theo tên role, chẳng hạn `nginx_site_port` thay cho `port`, để giảm xung đột tên giữa các role.

## 3. Ví dụ xuyên suốt: role triển khai một website Nginx

Giả sử quản trị một nhóm máy Linux đã kết nối được từ Ansible. Ta xây role `nginx_site` để cài Nginx, tạo trang tĩnh và xuất cấu hình máy chủ HTTP. Ví dụ giả định bản phân phối có service `nginx` và tải cấu hình từ `/etc/nginx/conf.d/*.conf`; cần điều chỉnh nếu môi trường dùng layout khác.

### Bước 1 — Khai báo giá trị mặc định

Tệp `roles/nginx_site/defaults/main.yml`:

```yaml
---
nginx_site_server_name: "example.internal"
nginx_site_port: 8080
nginx_site_document_root: "/srv/nginx-site"
nginx_site_index_message: "Trang được quản lý bằng Ansible"
```

Ở đây `nginx_site_port` là số nguyên; `nginx_site_server_name`, `nginx_site_document_root` và `nginx_site_index_message` là chuỗi. Người dùng có thể chỉ thay cổng hoặc thay cả bộ thông số mà không sửa role.

### Bước 2 — Đọc biến trong tasks

Tệp `roles/nginx_site/tasks/main.yml`:

```yaml
---
- name: Kiểm tra cổng HTTP hợp lệ
  ansible.builtin.assert:
    that:
      - "nginx_site_port | int >= 1"
      - "nginx_site_port | int <= 65535"
    fail_msg: "nginx_site_port phải nằm trong khoảng 1..65535"

- name: Cài đặt Nginx
  ansible.builtin.package:
    name: nginx
    state: present

- name: Tạo thư mục chứa website
  ansible.builtin.file:
    path: "{{ nginx_site_document_root }}"
    state: directory
    owner: root
    group: root
    mode: "0755"

- name: Tạo trang index
  ansible.builtin.copy:
    content: "{{ nginx_site_index_message }}\n"
    dest: "{{ nginx_site_document_root }}/index.html"
    owner: root
    group: root
    mode: "0644"

- name: Triển khai cấu hình virtual host
  ansible.builtin.template:
    src: site.conf.j2
    dest: "/etc/nginx/conf.d/{{ nginx_site_server_name }}.conf"
    owner: root
    group: root
    mode: "0644"
  notify: Reload nginx

- name: Bật và khởi động Nginx
  ansible.builtin.service:
    name: nginx
    enabled: true
    state: started
```

Biểu thức `{{ ... }}` lấy giá trị biến theo cú pháp Jinja2. Task `assert` giúp chặn cổng ngoài khoảng cho phép ngay trong role. `package`, `file`, `copy`, `template` và `service` là các module Ansible bảo đảm trạng thái mong muốn; khi dữ liệu không đổi, các task được thiết kế để tránh báo thay đổi không cần thiết.

### Bước 3 — Tham chiếu biến trong template và handler

Tệp `roles/nginx_site/templates/site.conf.j2`:

```nginx
server {
    listen {{ nginx_site_port }};
    server_name {{ nginx_site_server_name }};
    root {{ nginx_site_document_root }};
    index index.html;

    location / {
        try_files $uri $uri/ =404;
    }
}
```

Tệp `roles/nginx_site/handlers/main.yml`:

```yaml
---
- name: Reload nginx
  ansible.builtin.service:
    name: nginx
    state: reloaded
```

Khi giá trị `nginx_site_port` hoặc `nginx_site_server_name` làm template thay đổi, task `template` sẽ thông báo cho handler. Handler thường chạy ở cuối phần xử lý tương ứng và chỉ được kích hoạt khi task báo `changed`.

### Bước 4 — Gọi role với các nguồn biến khác nhau

Để dùng toàn bộ giá trị mặc định, tệp `site.yml` chỉ cần:

```yaml
---
- name: Triển khai website
  hosts: webservers
  become: true
  roles:
    - nginx_site
```

Nếu toàn bộ nhóm `webservers` dùng cổng khác, khai báo ở `group_vars/webservers.yml` cạnh playbook hoặc trong vị trí inventory phù hợp:

```yaml
---
nginx_site_port: 8081
nginx_site_server_name: "staging.example.internal"
```

Lúc này role lấy cổng `8081` thay cho mặc định `8080`. Những biến chưa được ghi đè, như `nginx_site_document_root`, vẫn dùng giá trị trong `defaults/main.yml`. Có thể dùng `host_vars/<ten_host>.yml` để tùy chỉnh riêng từng máy.

Nếu chỉ muốn truyền giá trị ngay tại nơi gọi role, có hai cách thường gặp:

```yaml
# site.yml: khai báo trực tiếp như tham số role
---
- name: Website production
  hosts: webservers
  become: true
  roles:
    - role: nginx_site
      nginx_site_port: 80
      nginx_site_server_name: "www.example.internal"
```

```yaml
# site.yml: gọi role động trong danh sách tasks
---
- name: Website staging
  hosts: webservers
  become: true
  tasks:
    - name: Dùng role với tham số cho lần gọi này
      ansible.builtin.include_role:
        name: nginx_site
      vars:
        nginx_site_port: 9090
        nginx_site_server_name: "preview.example.internal"
```

Ngoài `include_role` (nạp role động khi chạy), Ansible còn có `import_role` (nạp tĩnh khi phân tích playbook). Cả hai đều có thể nhận các biến gắn với task gọi role; chọn cách phù hợp với thứ tự thực thi và nhu cầu điều kiện của playbook.

## 4. Phân biệt “đầu vào bắt buộc” và “đầu vào có mặc định”

Không phải tham số nào cũng có giá trị an toàn để tự đoán. Ví dụ, role dùng để sao lưu cần biết thư mục đích từ người gọi. Nếu không có nơi nhận dữ liệu, role nên dừng với lỗi rõ ràng.

| Loại đầu vào | Cách khai báo | Ví dụ |
|---|---|---|
| Có mặc định | Đặt biến trong `defaults/main.yml` | `nginx_site_port: 8080` |
| Bắt buộc người gọi cung cấp | Không tạo mặc định cho biến; đánh dấu `required: true` trong argument spec, hoặc kiểm tra bằng `assert` | `backup_destination` |
| Tùy chọn có thể bỏ qua | Dùng giá trị mặc định thích hợp hoặc `default(omit)` ở tham số module khi cần | `owner: "{{ file_owner | default(omit) }}"` |

Với role viết để chia sẻ trong đội, nên mô tả hợp đồng đầu vào bằng tệp `meta/argument_specs.yml` (được hỗ trợ từ **ansible-core 2.11**):

```yaml
# roles/nginx_site/meta/argument_specs.yml
---
argument_specs:
  main:
    short_description: Triển khai website tĩnh với Nginx
    options:
      nginx_site_server_name:
        type: str
        required: false
        default: "example.internal"
        description: Tên host trong virtual host Nginx.
      nginx_site_port:
        type: int
        required: false
        default: 8080
        description: Cổng TCP mà virtual host lắng nghe.
      nginx_site_document_root:
        type: str
        required: false
        default: "/srv/nginx-site"
        description: Đường dẫn thư mục nội dung website.
      nginx_site_index_message:
        type: str
        required: false
        default: "Trang được quản lý bằng Ansible"
        description: Nội dung hiển thị trên trang index.
```

Ansible tự chèn bước kiểm tra các đối số theo đặc tả khi role chạy. Với tham số bắt buộc, có thể dùng:

```yaml
# Ví dụ bên trong argument_specs cho một role sao lưu khác
backup_destination:
  type: str
  required: true
  description: Đường dẫn đích do người gọi phải cung cấp.
```

**Hai điểm cần nhớ:**

1. `default:` trong argument spec là thông tin mô tả/kiểm tra; **giá trị mặc định thực tế của biến role vẫn phải khai báo trong `defaults/main.yml`**. Giữ hai nơi đồng nhất để tránh tài liệu nói một đằng, role chạy một nẻo.
2. Kiểm tra `type` có thể chấp nhận giá trị chuyển đổi được, nhưng **không bảo đảm ép kiểu biến gốc khi tasks sử dụng**. Vì vậy vẫn cần xác thực các điều kiện nghiệp vụ như khoảng cổng hợp lệ và dùng filter `| int`, `| bool` có chủ đích.

Nếu một biến đã có giá trị trong `defaults/main.yml`, `required: true` không thể ép người gọi phải truyền giá trị riêng: biến đã được định nghĩa sẵn. Muốn buộc caller cung cấp, hãy bỏ default và quy định đầu vào rõ ràng.

## 5. Khi nhiều nơi cùng khai báo một biến: nguồn nào thắng?

Ansible có quy tắc ưu tiên biến (*variable precedence*). Có thể nhớ thứ tự **rút gọn, từ thấp lên cao** như sau:

```text
role defaults
    ↓
inventory group_vars / host_vars
    ↓
play vars / vars_files
    ↓
role vars
    ↓
block vars, task vars, include_vars, set_fact ...
    ↓
role parameters / include parameters
    ↓
extra vars (-e)
```

Đây là sơ đồ để hiểu các nguồn thường gặp; thứ tự đầy đủ còn phân biệt inventory với playbook, `group_vars` với `host_vars`, facts và các kiểu include. Không nên suy ra rằng các biến luôn được “trộn” với nhau: nếu hai nguồn khai báo cùng một **tên biến**, nguồn ưu tiên cao hơn thông thường sẽ thay thế giá trị của nguồn thấp hơn.

Xét biến `nginx_site_port` trong ví dụ:

| Nguồn | Giá trị | Kết quả nếu đây là nguồn cao nhất có khai báo |
|---|---:|---:|
| `roles/nginx_site/defaults/main.yml` | `8080` | `8080` |
| `group_vars/webservers.yml` | `8081` | `8081` |
| Tham số role tại `roles:` | `80` | `80` |
| Extra vars khi gọi playbook | `7070` | `7070` |

Ví dụ lệnh ghi đè cuối cùng:

```bash
ansible-playbook -i inventory.ini site.yml -e 'nginx_site_port=7070'
```

Lưu ý cú pháp extra vars dạng `key=value` có thể đưa giá trị vào như chuỗi; nếu cần giữ chính xác kiểu số, boolean hoặc cấu trúc YAML, hãy dùng tệp biến YAML (`-e @override.yml`) hoặc JSON. Dù đặt ở đâu, tránh dùng `-e` làm cách cấu hình thường nhật cho cả đội vì nó có mức ưu tiên rất cao và dễ khiến giá trị trong inventory bị che khuất.

### Vì sao ghi đè dictionary đôi khi mất khóa?

Giả sử role khai báo:

```yaml
# defaults/main.yml
app_options:
  timeout: 30
  retries: 3
```

Nhưng inventory chỉ đặt:

```yaml
# group_vars/webservers.yml
app_options:
  timeout: 60
```

Với hành vi ghi đè biến mặc định, `app_options` từ inventory thay thế toàn bộ dictionary của role; khóa `retries` không còn. Khi cần gộp có kiểm soát, nên tách hai tên biến rồi dùng filter `combine`:

```yaml
# defaults/main.yml
app_default_options:
  timeout: 30
  retries: 3
app_options_override: {}
```

```yaml
# group_vars/webservers.yml
app_options_override:
  timeout: 60
```

```yaml
# Dùng tại nơi cần cấu hình hợp nhất
app_effective_options: >-
  {{ app_default_options | combine(app_options_override, recursive=True) }}
```

Kết quả là `timeout: 60`, `retries: 3`. Cách đặt hai tên biến giúp hợp đồng đầu vào rõ ràng và không phụ thuộc vào tùy chọn trộn dictionary toàn cục.

## 6. Giá trị mặc định trong Jinja2 có khác role defaults không?

**Có.** `defaults/main.yml` khai báo biến đầu vào mặc định của toàn role; filter Jinja2 `default(...)` chỉ chọn giá trị thay thế ngay tại vị trí một biểu thức được đánh giá.

```jinja2
{{ nginx_site_port | default(8080) }}
```

Biểu thức trên dùng `8080` nếu `nginx_site_port` **chưa được định nghĩa**. Nó không thay thế cổng `0` hay một chuỗi rỗng đã được truyền vào.

```jinja2
{{ nginx_site_port | default(8080, true) }}
```

Tham số thứ hai `true` yêu cầu dùng giá trị thay thế cả khi giá trị hiện tại là *falsy* (`0`, `false`, `''`, ...). Điều này có thể che giấu dữ liệu đầu vào sai: chẳng hạn `0` là cổng không hợp lệ và nên bị báo lỗi, không được âm thầm đổi thành `8080`.

Với một module có tham số thật sự không bắt buộc, có thể dùng `omit` để Ansible **không truyền** tham số ấy:

```yaml
- name: Tạo thư mục với owner tùy chọn
  ansible.builtin.file:
    path: /srv/app
    state: directory
    owner: "{{ app_file_owner | default(omit) }}"
```

Đối với các tham số công khai sử dụng ở nhiều tasks/templates, ưu tiên khai báo tập trung trong `defaults/main.yml`; dùng filter `default` cho tình huống cục bộ có lý do cụ thể.

## 7. Quy tắc thiết kế role dễ tái sử dụng và an toàn

1. **Đặt tên theo namespace của role.** `nginx_site_port` thể hiện rõ nguồn gốc hơn `port`; cách này giảm lỗi khi nhiều role cùng có biến đặt tên giống nhau.
2. **Mặc định phải hợp lý và vô hại.** Các giá trị thực sự phụ thuộc môi trường production nên do inventory cung cấp. Không tự tạo mặc định cho dữ liệu mà role không thể đoán đúng.
3. **Giữ đúng kiểu YAML.** Dùng `true`/`false` cho boolean, `[]` cho list, `{}` cho dictionary; đặt dấu nháy cho chuỗi dễ bị YAML diễn giải nhầm hoặc khi chứa ký tự đặc biệt. Đặt permission dạng chuỗi như `"0644"`.
4. **Xác thực sớm.** Dùng `meta/argument_specs.yml` cho kiểu dữ liệu và tính bắt buộc; dùng `assert` cho các điều kiện cụ thể như cổng, độ dài, tổ hợp tham số hoặc đường dẫn hợp lệ.
5. **Không để bí mật trong defaults dạng văn bản thuần.** Mật khẩu, token, private key nên nằm ở nguồn bảo mật phù hợp, thường là biến được mã hóa bằng Ansible Vault và cung cấp từ inventory/biến được quản lý. Khi task có thể in bí mật ra log, dùng `no_log: true` một cách có chọn lọc.
6. **Đừng lạm dụng `vars/main.yml` hoặc `set_fact` để “khóa” đầu vào.** Hai nguồn này có mức ưu tiên cao hơn nhiều cấu hình inventory. Nếu người dùng cần tùy chỉnh, hãy để biến ở `defaults/main.yml`.
7. **Tài liệu hóa mỗi input.** Nêu chức năng, kiểu, default, phạm vi cho phép và ví dụ giá trị. Nếu có `argument_specs.yml`, cập nhật nó cùng lúc với defaults và tasks.

## 8. Kiểm tra trước khi áp dụng và xác minh kết quả

Với ví dụ trên, giả sử bạn tạo inventory `inventory.ini`:

```ini
[webservers]
web01 ansible_host=192.0.2.10
```

Địa chỉ `192.0.2.10` chỉ dùng để minh họa; thay bằng máy thực tế và bảo đảm quyền truy cập SSH, quyền `become` cùng các gói cần thiết trước khi thực hành.

Chạy lần lượt:

```bash
# Phát hiện lỗi cấu trúc playbook/role trước khi thực thi
ansible-playbook -i inventory.ini site.yml --syntax-check

# Dự đoán tác động và xem khác biệt cấu hình (nếu module hỗ trợ)
ansible-playbook -i inventory.ini site.yml --check --diff

# Triển khai lên các máy trong inventory
ansible-playbook -i inventory.ini site.yml
```

Trong check mode, một số task hoặc module không mô phỏng đầy đủ thay đổi, nhất là khi một bước phụ thuộc vào file/gói do bước trước tạo ra. Vì vậy, kết quả `--check` là tín hiệu đánh giá tác động, không phải bảo đảm tuyệt đối rằng chạy thật sẽ thành công.

Khi kiểm tra một role nhận biến, nên xác nhận tối thiểu các trường hợp: không truyền tham số thì nhận giá trị trong `defaults`; truyền qua `group_vars` thì ghi đè default; tham số trực tiếp khi gọi role ghi đè giá trị inventory; đầu vào không hợp lệ bị từ chối; chạy lại với cùng dữ liệu không gây thay đổi ngoài dự kiến. Với role có bí mật, không bật `--diff` cho task có thể để lộ dữ liệu nhạy cảm.

### Bài thực hành tự kiểm tra

1. Từ role `nginx_site`, tạo hai nhóm inventory `staging` và `production`, đặt `nginx_site_port` lần lượt là `8081` và `80`. Giữ nguyên role; dự đoán cổng của từng nhóm trước khi chạy.
2. Chuyển `nginx_site_port` từ `defaults/main.yml` sang `vars/main.yml`, giữ giá trị inventory `8081`. Quan sát vì sao inventory không ghi đè được nữa; sau đó chuyển biến về `defaults`.
3. Truyền `nginx_site_port: 70000` vào role. Kiểm tra lỗi của `assert`, sửa về cổng hợp lệ rồi chạy lại `--check --diff`.

**Kết luận:** Thiết kế role tốt bắt đầu từ một hợp đồng đầu vào nhỏ, dễ hiểu: biến công khai có default ở `defaults/main.yml`, đầu vào bắt buộc được mô tả và xác thực, inventory quyết định khác biệt giữa các máy, còn playbook có thể ghi đè cho một lần gọi cụ thể. Nhờ vậy, cùng một role có thể vận hành nhiều môi trường mà không sao chép hoặc sửa trực tiếp tasks.

## Tài liệu tham khảo

- [Ansible Community Documentation — Roles](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_reuse_roles.html): cấu trúc role, truyền biến và `meta/argument_specs.yml`.
- [Ansible Community Documentation — Using variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html): quy tắc ưu tiên biến, khai báo và sử dụng biến trong playbook.
- [Ansible Community Documentation — Ansible Vault](https://docs.ansible.com/projects/ansible/latest/vault_guide/index.html): quản lý dữ liệu nhạy cảm khi tự động hóa cấu hình.
