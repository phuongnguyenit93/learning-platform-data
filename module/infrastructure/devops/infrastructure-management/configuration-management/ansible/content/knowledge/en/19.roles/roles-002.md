# Khởi tạo role và đặt tên theo trách nhiệm cấu hình

Trong Ansible, **role** gom các tác vụ, biến, mẫu cấu hình và handler phục vụ **một trách nhiệm quản trị rõ ràng** vào một cấu trúc thư mục thống nhất. Ví dụ, thay vì chép nhóm tác vụ cài Nginx, tạo website và quản lý dịch vụ vào nhiều playbook, ta đóng gói chúng thành role `nginx_static_site` rồi sử dụng lại trên các nhóm máy phù hợp.

Bài này tập trung vào hai quyết định có ảnh hưởng lâu dài: **xác định ranh giới trách nhiệm của role** và **khởi tạo role với tên, cấu trúc dễ hiểu**. Ví dụ thực hành dùng máy được quản lý chạy Ubuntu/Debian, có quyền `sudo`, và máy điều khiển đã cài Ansible.

## 1. Đặt tên từ kết quả cấu hình mong muốn

Trước khi chạy lệnh tạo role, hãy trả lời ba câu hỏi:

1. **Máy sẽ đạt trạng thái nào sau khi role chạy?** Ví dụ: “Máy chạy Nginx để phục vụ một trang tĩnh trên cổng cấu hình được”.
2. **Đầu vào nào có thể thay đổi giữa các môi trường?** Ví dụ: cổng lắng nghe, tiêu đề trang và thư mục chứa nội dung.
3. **Khi nào cần tách role?** Khi hai nhóm tác vụ phục vụ hai mục đích có thể triển khai, kiểm thử hoặc tái sử dụng độc lập.

Tên role nên mô tả **trách nhiệm cấu hình**, dùng chữ thường và dấu gạch dưới (`snake_case`), đủ cụ thể để người đọc playbook đoán được phạm vi. Đừng đặt tên chỉ theo máy chủ, người thực hiện hay bước thao tác.

| Tên khó bảo trì | Tên gợi ý | Lý do |
| --- | --- | --- |
| `setup`, `config`, `misc` | `linux_baseline` | Nêu mục tiêu cấu hình nền tảng của hệ điều hành. |
| `web01` | `nginx_reverse_proxy` | Role có thể áp dụng cho nhiều máy; tên không phụ thuộc hostname. |
| `install_stuff` | `postgresql_server` | Nêu hệ thống mà role chịu trách nhiệm quản lý. |
| `nginx_and_database` | `nginx_reverse_proxy` và `postgresql_server` | Hai trách nhiệm độc lập nên được tách để tái sử dụng. |
| `nginx-role-final` | `nginx_static_site` | Tên ổn định, thống nhất quy ước `snake_case`. |

**Nguyên tắc chọn phạm vi:** một role có thể bao gồm nhiều tác vụ như cài gói, sinh cấu hình, mở dịch vụ và khai báo handler, miễn tất cả cùng tạo ra một **năng lực vận hành nhất quán**. Không cần tách mỗi tác vụ thành một role; cũng không nên gộp máy chủ web, cơ sở dữ liệu và giám sát vào một role “làm tất cả”.

Trong ví dụ này, tên `nginx_static_site` nói rõ role quản lý một website tĩnh bằng Nginx. Các biến công khai cũng dùng tiền tố `nginx_static_site_` để giảm nguy cơ trùng với biến của role khác.

## 2. Khởi tạo skeleton bằng ansible-galaxy

Tại thư mục dự án Ansible, tạo thư mục chứa role và sinh bộ khung:

```bash
mkdir -p roles
ansible-galaxy role init nginx_static_site --init-path roles
```

Lệnh `ansible-galaxy role init` tạo cấu trúc role mới; `--init-path roles` chỉ định thư mục cha. Vì vậy đường dẫn role là `roles/nginx_static_site/`. Nếu role đã tồn tại, **không chạy tùy chọn ghi đè** chỉ để tạo lại skeleton.

Các thành phần quan trọng trong một role:

```text
ansible-project/
├── inventory.ini
├── site.yml
└── roles/
    └── nginx_static_site/
        ├── README.md
        ├── defaults/
        │   └── main.yml
        ├── tasks/
        │   └── main.yml
        ├── handlers/
        │   └── main.yml
        ├── templates/
        │   ├── index.html.j2
        │   └── site.conf.j2
        ├── files/
        ├── vars/
        │   └── main.yml
        ├── meta/
        │   └── main.yml
        └── tests/
```

Đây là cây thư mục sau khi bổ sung hai template của bài thực hành; nội dung khung sinh tự động có thể khác đôi chút theo phiên bản Ansible.

| Thành phần | Vai trò |
| --- | --- |
| `tasks/main.yml` | Điểm vào mặc định, khai báo các tác vụ cần thực hiện. |
| `defaults/main.yml` | Giá trị mặc định để người dùng role dễ ghi đè theo môi trường. |
| `handlers/main.yml` | Thao tác chỉ chạy khi nhận `notify` từ một tác vụ có thay đổi. |
| `templates/` | Chứa file mẫu Jinja2, thường có đuôi `.j2`. |
| `files/` | Chứa file tĩnh để sao chép, không cần kết xuất Jinja2. |
| `vars/main.yml` | Biến của role có độ ưu tiên cao hơn `defaults`; chỉ dùng khi thật sự cần ràng buộc giá trị. |
| `meta/main.yml` | Metadata và khai báo phụ thuộc role khi cần. |
| `README.md` | Mô tả mục đích, hệ điều hành hỗ trợ, đầu vào, ví dụ sử dụng và giới hạn. |

Không phải role nào cũng cần tất cả các thư mục trên. Ansible dựa vào tên thư mục chuẩn để tự tìm `tasks/main.yml`, `defaults/main.yml`, `handlers/main.yml` và các tài nguyên liên quan. Với cấu trúc dự án trên, `site.yml` có thể gọi role trong thư mục `roles/` nằm cùng cấp mà không phải khai báo đường dẫn tuyệt đối.

## 3. Xây dựng role `nginx_static_site` tối thiểu

Mục tiêu: cài Nginx, khởi động dịch vụ và phục vụ trang HTML qua cổng **8081**. Dùng cổng này để tránh xung đột với website mặc định thường dùng cổng 80. Đây là ví dụ dành cho **Ubuntu/Debian** vì tác vụ cài đặt sử dụng module `ansible.builtin.apt`.

### Bước 1: Định nghĩa tham số mặc định

**`roles/nginx_static_site/defaults/main.yml`**

```yaml
---
nginx_static_site_port: 8081
nginx_static_site_root: /var/www/ansible_site
nginx_static_site_title: "Website do Ansible quản lý"
```

Các giá trị này là giao diện cấu hình của role: người gọi có thể thay đổi chúng mà không cần sửa tác vụ bên trong. Với dữ liệu nhạy cảm như mật khẩu, token hoặc khóa riêng, lưu trong cơ chế quản lý bí mật phù hợp (chẳng hạn Ansible Vault), không đặt trực tiếp vào `defaults/main.yml` rồi đưa lên Git.

### Bước 2: Viết các tác vụ

**`roles/nginx_static_site/tasks/main.yml`**

```yaml
---
- name: Cài Nginx
  ansible.builtin.apt:
    name: nginx
    state: present
    update_cache: true
    cache_valid_time: 3600
  become: true

- name: Bật và khởi động Nginx
  ansible.builtin.service:
    name: nginx
    enabled: true
    state: started
  become: true

- name: Tạo thư mục website
  ansible.builtin.file:
    path: "{{ nginx_static_site_root }}"
    state: directory
    owner: root
    group: root
    mode: "0755"
  become: true

- name: Xuất bản trang HTML
  ansible.builtin.template:
    src: index.html.j2
    dest: "{{ nginx_static_site_root }}/index.html"
    owner: root
    group: root
    mode: "0644"
  become: true

- name: Triển khai cấu hình website Nginx
  ansible.builtin.template:
    src: site.conf.j2
    dest: /etc/nginx/conf.d/ansible_static_site.conf
    owner: root
    group: root
    mode: "0644"
  notify: Kiem tra va nap lai Nginx
  become: true
```

`state: present` bảo đảm Nginx được cài; `state: started` và `enabled: true` bảo đảm dịch vụ chạy và khởi động theo máy. Module `template` so sánh nội dung đích với bản được kết xuất để chỉ báo thay đổi khi cần. Tác vụ cập nhật cấu hình Nginx gửi `notify`; việc thay đổi riêng nội dung HTML không cần nạp lại dịch vụ.

### Bước 3: Tạo template Jinja2

**`roles/nginx_static_site/templates/index.html.j2`**

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>{{ nginx_static_site_title }}</title>
</head>
<body>
  <h1>{{ nginx_static_site_title }}</h1>
  <p>Trang này được triển khai bằng Ansible role.</p>
</body>
</html>
```

**`roles/nginx_static_site/templates/site.conf.j2`**

```nginx
server {
    listen {{ nginx_static_site_port }};
    server_name _;
    root {{ nginx_static_site_root }};
    index index.html;
}
```

Ansible thay các biểu thức `{{ ... }}` bằng giá trị biến khi chạy module `ansible.builtin.template`. Hai file có đuôi `.j2` được đặt trong thư mục `templates/` của role, vì vậy trong tác vụ chỉ cần dùng `src: index.html.j2` và `src: site.conf.j2`.

### Bước 4: Kiểm tra cấu hình trước khi reload

**`roles/nginx_static_site/handlers/main.yml`**

```yaml
---
- name: Kiểm tra cú pháp cấu hình Nginx
  ansible.builtin.command: nginx -t
  changed_when: false
  become: true
  listen: Kiem tra va nap lai Nginx

- name: Nạp lại Nginx sau khi cấu hình hợp lệ
  ansible.builtin.service:
    name: nginx
    state: reloaded
  become: true
  listen: Kiem tra va nap lai Nginx
```

Khi file cấu hình thay đổi, cả hai handler cùng lắng nghe chủ đề `Kiem tra va nap lai Nginx`. Chúng được chạy theo **thứ tự khai báo**: kiểm tra với `nginx -t` trước, sau đó mới reload. Nếu kiểm tra thất bại, play báo lỗi để người vận hành sửa cấu hình trước khi nạp lại. `changed_when: false` ngăn tác vụ kiểm tra thuần túy bị tính là thay đổi.

Tên của chủ đề `notify`/`listen` phải khớp chính xác. Có thể dùng tiếng Việt có dấu, nhưng ví dụ dùng chuỗi ASCII để thuận tiện khi sao chép giữa các môi trường.

## 4. Gọi role từ playbook

**`inventory.ini`** (thay hostname và tài khoản bằng máy thử nghiệm thực tế):

```ini
[web]
web01.example.net ansible_user=deploy
```

**`site.yml`**:

```yaml
---
- name: Cấu hình các máy phục vụ website tĩnh
  hosts: web
  become: true
  roles:
    - role: nginx_static_site
      vars:
        nginx_static_site_port: 8081
        nginx_static_site_title: "Cổng thông tin nội bộ"
```

Ansible tìm role theo tên `nginx_static_site` trong `roles/` bên cạnh playbook. Phần `vars:` tại chỗ gọi role ghi đè các giá trị mặc định đã khai báo trong `defaults/main.yml`. Với hệ thống lớn, có thể lưu các giá trị khác nhau cho nhóm máy trong `group_vars` hoặc `host_vars`.

Quy trình kiểm tra và chạy từ thư mục `ansible-project/`:

```bash
# Kiểm tra cú pháp playbook và khả năng nạp role
ansible-playbook -i inventory.ini site.yml --syntax-check

# Xem nhóm máy sẽ được tác động
ansible-playbook -i inventory.ini site.yml --list-hosts

# Dự đoán thay đổi, xem khác biệt ở những module hỗ trợ
ansible-playbook -i inventory.ini site.yml --check --diff

# Chạy thật sau khi rà soát và xác nhận phạm vi
ansible-playbook -i inventory.ini site.yml

# Kiểm tra từ máy có thể kết nối đến web01.example.net
curl http://web01.example.net:8081/
```

**Giới hạn của check mode:** trên máy mới hoàn toàn chưa có Nginx, các tác vụ sau bước “cài gói” có thể không mô phỏng đầy đủ vì gói/dịch vụ chưa tồn tại. Do đó `--check --diff` là bước dự báo hữu ích, không thay thế lần chạy thử trên máy staging. `--syntax-check` cũng không kiểm tra được quyền `sudo`, kết nối SSH hoặc việc cổng 8081 có bị firewall chặn hay không.

Chạy lại playbook sau khi trạng thái mục tiêu đã đạt được để quan sát **idempotency**: các tác vụ quản lý file, package và service không nên liên tục thay đổi khi đầu vào giữ nguyên; handler không nên tự reload Nginx ở mọi lượt chạy. Kết quả cụ thể vẫn phụ thuộc trạng thái máy và việc làm mới cache gói.

## 5. Những quyết định cần giữ nhất quán khi phát triển role

**Đặt tên role và biến theo trách nhiệm.** Một role chỉ quản lý cấu hình reverse proxy nên đặt tên `nginx_reverse_proxy`; role quản lý website tĩnh như ví dụ mang tên `nginx_static_site`. Tiền tố biến `nginx_static_site_` giúp người dùng nhận biết ai sở hữu biến và tránh xung đột tên giữa nhiều role.

**Giữ mặc định dễ ghi đè.** Đặt các tham số cấu hình vào `defaults/main.yml`. Tránh nhét giá trị có thể thay đổi theo môi trường vào `vars/main.yml` vì biến role ở đó có độ ưu tiên cao, khiến việc ghi đè từ inventory khó hơn.

**Hạn chế phụ thuộc ngầm.** Role cần nêu rõ hệ điều hành, collection bổ sung, quyền cần thiết và cổng sử dụng trong `README.md`. Ví dụ này yêu cầu hệ Ubuntu/Debian, quyền nâng cao và gói Nginx. Nếu role đòi thêm role khác thì mô tả rõ sự phụ thuộc; chỉ dùng `meta/main.yml` để khai báo dependency khi thật sự cần tự động thực thi.

**Đừng gắn tên role với một máy hoặc một môi trường.** `nginx_static_site_prod` khiến role bị trói vào production. Hãy giữ tên `nginx_static_site`, rồi cung cấp tham số theo từng inventory. Chỉ tách role khi hành vi và trách nhiệm thực sự khác nhau.

**Đặt role tại vị trí Ansible tìm được.** Nếu chuyển playbook vào `playbooks/site.yml` nhưng giữ role ở `roles/` cùng cấp với `playbooks/`, cần cấu hình đường tìm kiếm role phù hợp, chẳng hạn `roles_path = ./roles` trong `ansible.cfg` ở thư mục dự án (được Ansible nạp theo quy tắc tìm file cấu hình). Khi phân phối role trong collection, tên tham chiếu thường ở dạng đầy đủ `namespace.collection.role_name`.

**Tránh thay đổi không cần thiết.** Nên dùng các module khai báo trạng thái (`apt`, `file`, `template`, `service`) thay cho các lệnh shell luôn chạy; chỉ `notify` khi cấu hình thực sự cần reload/restart. Trách nhiệm của role không chỉ là “chạy được một lần”, mà là đưa nhiều máy về trạng thái nhất quán qua những lần chạy tiếp theo.

## 6. Checklist nghiệm thu một role mới

- [ ] Tên role nói rõ trách nhiệm cấu hình và tuân thủ quy ước `snake_case`.
- [ ] Các tác vụ trong role cùng phục vụ một kết quả vận hành có thể mô tả bằng một câu.
- [ ] `tasks/main.yml` dùng module phù hợp; biến thay đổi được khai báo trong `defaults/main.yml` và có tiền tố dễ nhận biết.
- [ ] Template, handler, quyền file và yêu cầu hệ điều hành được xác định rõ.
- [ ] Playbook gọi được role theo tên; `--syntax-check` và `--list-hosts` trả kết quả mong đợi.
- [ ] Đã rà soát `--check --diff` và chạy thử trên máy an toàn trước khi mở rộng ra nhiều host.
- [ ] `README.md` ghi mục đích, đầu vào, ví dụ sử dụng và điều kiện tiên quyết.

Khi role có trách nhiệm rõ ràng và cấu trúc chuẩn, cùng một playbook có thể áp dụng cấu hình có kiểm soát lên nhiều máy mà không phải sao chép các khối tác vụ. Đây là nền tảng để tiếp tục học cách tổ chức nhiều role, phối hợp với collections, quản lý biến và bảo vệ bí mật bằng Ansible Vault.

### Tài liệu tham khảo

- [Ansible — Roles: cấu trúc, tìm kiếm và sử dụng role](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_reuse_roles.html)
- [Ansible — ansible-galaxy role init và --init-path](https://docs.ansible.com/projects/ansible/latest/cli/ansible-galaxy.html)
- [Ansible — Using variables: độ ưu tiên của defaults và vars](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html)
