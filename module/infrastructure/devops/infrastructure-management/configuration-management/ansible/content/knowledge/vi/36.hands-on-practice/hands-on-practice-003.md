# Viết playbook cấu hình máy chủ web với template và handler

Một công việc thực tế của kỹ sư DevOps là đưa nhiều máy chủ web về cùng một cấu hình: cài web server, tạo thư mục nội dung, sinh file cấu hình từ biến môi trường, khởi động dịch vụ và chỉ nạp lại cấu hình khi có thay đổi. Làm thủ công trên từng máy dễ dẫn đến sai cổng, sai đường dẫn, quên khởi động dịch vụ hoặc restart không cần thiết. **Ansible** giúp mô tả trạng thái mong muốn bằng playbook, tái sử dụng biến từ inventory, kết xuất file bằng **Jinja2 template** và dùng **handler** để áp dụng thay đổi có kiểm soát.

Đây là bài **Thực hành** thuộc lộ trình quản lý cấu hình hạ tầng bằng Ansible. Bạn sẽ xây dựng một dự án nhỏ nhưng tương đối hoàn chỉnh để cấu hình **Nginx trên máy Linux Debian/Ubuntu**. Bài thực hành nối các kỹ năng inventory, SSH, privilege escalation, playbook, các module `apt`/`file`/`template`/`systemd_service`, Jinja2, handlers, kiểm tra trước khi chạy và xác minh tính idempotent.

**Kết quả cần đạt:** sau khi chạy playbook trên một VM lab được phép quản lý, Nginx phục vụ trang HTML sinh từ template tại `http://127.0.0.1:8081/` ngay trên VM. Chạy lại cùng cấu hình sẽ không cần thay đổi file hoặc reload dịch vụ. Nếu file virtual host thay đổi, handler sẽ kiểm tra cú pháp Nginx trước khi reload; nếu chỉ nội dung HTML thay đổi, Nginx không cần reload.

> Địa chỉ VM và tên miền trong bài chỉ mang tính minh họa. Cần thay bằng tài nguyên lab/staging bạn có quyền quản trị. Bài học chủ động bind Nginx trên `127.0.0.1` để không tự ý mở một dịch vụ mới ra mạng ngoài.

## 1. Mục tiêu và tiêu chí nghiệm thu

Sau bài thực hành, bạn cần làm được:

1. Tạo inventory có nhóm `web` và đặt biến theo môi trường trong `group_vars`.
2. Viết playbook cài Nginx và bảo đảm service `enabled`, `started`.
3. Dùng `ansible.builtin.template` để sinh cả file virtual host Nginx và trang HTML từ Jinja2.
4. Dùng `notify` để thông báo **chỉ khi file cấu hình Nginx thay đổi**.
5. Dùng hai handler có chung `listen` topic: kiểm tra `nginx -t` rồi reload dịch vụ.
6. Gọi `meta: flush_handlers` tại điểm cần kiểm tra HTTP sau khi cấu hình đã được áp dụng.
7. Thực hiện `--list-hosts`, `--syntax-check`, `--check --diff` trong phạm vi phù hợp và chạy canary trước.
8. Chạy hai lượt với cùng input để kiểm chứng idempotence; mô phỏng thay đổi HTML và thay đổi cổng để quan sát handler.
9. Giải thích nguyên nhân khi Nginx không start, template không được tìm thấy, handler không chạy hoặc health check thất bại.

Tiêu chí nghiệm thu có thể kiểm tra cụ thể:

| Tiêu chí | Bằng chứng |
| --- | --- |
| Inventory chọn đúng VM | Output `--list-hosts` có host dự kiến, không chứa host ngoài phạm vi |
| Nginx đã cài | Task `apt` thành công, package thực sự hiện diện |
| Nginx được quản lý bởi systemd | Service đang `active` và `enabled` |
| File cấu hình và HTML đúng | File được tạo dưới `/etc/nginx/conf.d` và `/var/www/ansible-demo` |
| Port chỉ bind loopback | Nginx lắng nghe `127.0.0.1:8081`, không tự mở trên public interface |
| Handler đúng | Virtual host thay đổi → validate rồi reload; HTML-only → không reload |
| Trang web phản hồi | HTTP GET loopback trả 200 và chứa tiêu đề mong đợi |
| Chạy lại không đổi | Lượt hai ổn định có `failed=0` và về nguyên tắc `changed=0` |
| Biến môi trường hoạt động | Thay biến group vars tạo đúng khác biệt ở file template |

## 2. Sơ đồ công việc từ inventory tới dịch vụ

```mermaid
flowchart TD
    A["Inventory: nhóm web và địa chỉ SSH"] --> B["group_vars/web.yml: cổng, tên site, đường dẫn"]
    B --> C["Playbook cấu hình Nginx"]
    C --> D["apt: Nginx được cài"]
    D --> E["file: document root tồn tại"]
    E --> F["template: index.html và virtual host"]
    F --> G{"Virtual host changed?"}
    G -- "Không" --> H["Không notify handler"]
    G -- "Có" --> I["Notify topic nginx_config_changed"]
    I --> J["Handler: nginx -t"]
    J --> K["Handler: reload Nginx"]
    H --> L["Bảo đảm service started/enabled"]
    K --> M["GET localhost và assert"]
    L --> M
```

Điểm quan trọng: **template tạo nội dung trên đĩa**, còn **handler yêu cầu dịch vụ áp dụng cấu hình**. Hai hoạt động có thể được điều phối riêng. Việc một file thay đổi không mặc nhiên làm Nginx reload; Ansible chỉ gửi notification khi task có `notify` và báo `changed`.

Bài lab dùng port `8081` thay vì port 80 để giảm nguy cơ xung đột với site mặc định của Nginx. Cổng này chỉ được bind vào loopback, vì vậy không thể truy cập trực tiếp từ máy ngoài bằng public IP. Muốn truy cập từ máy quản trị, bạn có thể dùng SSH port forwarding sau khi xác thực host.

## 3. Điều kiện tiên quyết và giới hạn

Bạn cần:

- Một hoặc hai **VM Debian/Ubuntu** trong môi trường thử nghiệm có thể kết nối qua SSH từ Ansible controller.
- Trên controller có **Ansible Core**, OpenSSH client và quyền truy cập repository bài lab.
- Managed node có Python phù hợp để chạy module Ansible trên Linux, package manager `apt` và systemd.
- Tài khoản SSH riêng, ví dụ `automation`, có quyền `sudo/become` phù hợp để cài package và ghi `/etc/nginx`.
- Nguồn package Nginx hợp lệ và đường mạng tới repository package khi cần.
- Người học được phép tạo file trong `/etc/nginx/conf.d`, `/var/www` và thao tác dịch vụ Nginx trên **VM lab**, không phải máy production.

Phạm vi bài:

- Cấu hình **Nginx trên Debian/Ubuntu**. CentOS/RHEL, Alpine và Windows dùng module/path/khái niệm dịch vụ khác; không chạy ví dụ nguyên xi ở những nền tảng này.
- Triển khai một trang HTML tĩnh, không có backend ứng dụng, HTTPS hoặc database.
- Không cấp phát VM, DNS, firewall hoặc load balancer. Những lớp đó phải được quản lý riêng nếu muốn phục vụ người dùng thật.
- Không lưu secret nào trong template; phần mở rộng HTTPS có chứng chỉ/khóa riêng cần quản lý bằng Vault hoặc secret manager.

**Lưu ý:** `ansible.builtin.apt` có thể cập nhật metadata package từ repository. Nếu đang thử nghiệm trên host không có Internet hoặc repo nội bộ, phải cấu hình nguồn package trước. Đừng tự thay đổi mirror hoặc tắt xác minh chữ ký package chỉ để bài lab chạy được.

## 4. Cấu trúc dự án thực hành

Tạo thư mục làm việc `ansible-web-lab` và tổ chức các tệp như sau:

```text
ansible-web-lab/
├── ansible.cfg
├── inventories/
│   └── staging/
│       ├── hosts.yml
│       └── group_vars/
│           └── web.yml
└── playbooks/
    ├── configure-web.yml
    └── templates/
        ├── nginx-site.conf.j2
        └── index.html.j2
```

Ý nghĩa:

- `ansible.cfg`: cấu hình tối thiểu của controller cho bài lab.
- `hosts.yml`: định nghĩa host thuộc nhóm `web`.
- `group_vars/web.yml`: dữ liệu được dùng chung cho nhóm `web` ở staging.
- `configure-web.yml`: playbook chính chạy các module trạng thái và định nghĩa handler.
- `nginx-site.conf.j2`: template cấu hình virtual host.
- `index.html.j2`: template trang HTML.

Thư mục `templates/` nằm cạnh playbook để có thể dùng `src: nginx-site.conf.j2` và `src: index.html.j2`; Ansible tìm template qua các đường dẫn liên quan tới playbook/role. Nếu sau này chuyển thành role, đường dẫn template sẽ thuộc `roles/<role>/templates/`.

Trong thực tế, commit các file cấu hình và template **không nhạy cảm** vào Git để review, xem diff và truy vết. Không commit SSH private key, Vault password, token hoặc file log có thông tin nội bộ.

## 5. Cấu hình Ansible controller

**`ansible.cfg`**

```ini
[defaults]
inventory = ./inventories/staging/hosts.yml
host_key_checking = True
timeout = 30
```

- `inventory` chọn nguồn host mặc định khi chạy từ thư mục dự án.
- `host_key_checking = True` yêu cầu kiểm tra danh tính SSH host; không tắt tính năng này để vượt qua lỗi kết nối.
- `timeout` đặt thời hạn kết nối tương đối phù hợp cho bài lab; không bảo đảm mọi module đều bị giới hạn thời gian theo giá trị này.

Khi chạy từ thư mục khác, đường dẫn cấu hình mặc định có thể không được nạp như bạn mong đợi; hãy xác định file `ansible.cfg` đang có hiệu lực và truyền `-i` tường minh khi cần.

**Xác minh SSH host key:** trước lần kết nối đầu, đối chiếu fingerprint host qua kênh đáng tin cậy (console VM hoặc quy trình cấp máy). Chỉ tin host key sau khi xác minh; không dùng `StrictHostKeyChecking=no` như một giải pháp production.

## 6. Viết inventory nhóm `web`

**`inventories/staging/hosts.yml`**

```yaml
---
all:
  children:
    web:
      hosts:
        web-lab-01:
          ansible_host: 192.0.2.31
        web-lab-02:
          ansible_host: 192.0.2.32
      vars:
        ansible_user: automation
        ansible_connection: ssh
```

`web-lab-01` và `web-lab-02` là alias của hai host. `ansible_host` chỉ nơi kết nối SSH. Hai IP `192.0.2.31`/`192.0.2.32` thuộc dải dành cho tài liệu và **không phải địa chỉ của VM thực**. Để thực hành, thay chúng bằng IP hoặc DNS của máy staging được phép quản lý.

Không nhúng mật khẩu SSH hay sudo vào YAML dạng rõ. Nên cấp SSH key từ agent/credential store, và cấp thông tin nâng quyền theo chính sách, ví dụ prompt `--ask-become-pass` trong lab nếu sudo cần password.

Để kiểm tra nhóm mà chưa áp cấu hình:

```bash
ansible-inventory -i inventories/staging/hosts.yml --graph
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure-web.yml --list-hosts
```

Lệnh thứ hai chỉ hoạt động sau khi bạn đã tạo file playbook ở mục 9.

## 7. Đặt biến theo môi trường với `group_vars`

**`inventories/staging/group_vars/web.yml`**

```yaml
---
nginx_listen_address: 127.0.0.1
nginx_listen_port: 8081
nginx_document_root: /var/www/ansible-demo
nginx_site_title: "Ansible Web Lab"
nginx_environment: staging
```

Các biến này được dùng bởi playbook và template:

| Biến | Giá trị lab | Tác dụng |
| --- | --- | --- |
| `nginx_listen_address` | `127.0.0.1` | Chỉ phục vụ trên loopback của VM |
| `nginx_listen_port` | `8081` | Cổng HTTP Nginx dành cho site lab |
| `nginx_document_root` | `/var/www/ansible-demo` | Nơi chứa HTML |
| `nginx_site_title` | `Ansible Web Lab` | Tiêu đề trang sinh từ template |
| `nginx_environment` | `staging` | Nhãn môi trường hiển thị trên HTML |

Ansible sẽ nạp `group_vars/web.yml` từ cấu trúc gắn với inventory khi dùng inventory này. Nếu chuyển sang inventory production, hãy cung cấp dữ liệu production ở nguồn biến riêng thay vì sửa trực tiếp mặc định staging hoặc trộn hai môi trường vào một file.

**Lưu ý về bảo mật mạng:** bind `127.0.0.1` là lựa chọn an toàn cho lab. Nếu muốn cho Nginx phục vụ từ interface bên ngoài, phải có quyết định riêng về IP bind, ingress, network ACL, firewall, HTTPS và quyền truy cập. Không chỉ đổi `127.0.0.1` thành `0.0.0.0` rồi mặc định ứng dụng đã được bảo vệ.

## 8. Viết hai file Jinja2 template

### 8.1. Template virtual host Nginx

**`playbooks/templates/nginx-site.conf.j2`**

```nginx
# File do Ansible quản lý - không sửa trực tiếp trên host.
server {
    listen {{ nginx_listen_address }}:{{ nginx_listen_port }};
    server_name _;

    root {{ nginx_document_root }};
    index index.html;

    access_log /var/log/nginx/ansible-demo.access.log;
    error_log  /var/log/nginx/ansible-demo.error.log warn;

    location / {
        try_files $uri $uri/ =404;
    }
}
```

Khi render với các biến ở mục 7, dòng `listen` thành:

```nginx
listen 127.0.0.1:8081;
```

Và `root` trỏ tới `/var/www/ansible-demo`. Chú ý hai cú pháp khác nhau:

- `{{ nginx_listen_port }}` thuộc **Jinja2**, do controller xử lý trước khi ghi file.
- `$uri` là **biến của Nginx**, được giữ nguyên trong file cấu hình; không phải biến Ansible.

Trên Debian/Ubuntu khi cài Nginx từ package thông dụng, file `/etc/nginx/nginx.conf` bao gồm các file `/etc/nginx/conf.d/*.conf` trong khối `http`. Bài lab dựa vào cấu trúc package đó. Nếu image/ứng dụng đang dùng cấu hình Nginx tùy chỉnh không include thư mục này, cần xem lại thiết kế; không tự chỉnh sửa file hệ thống mà không có kiểm soát.

**Tại sao dùng `conf.d` thay vì `sites-available/sites-enabled`?** Cả hai là lựa chọn thực tế. Bài này dùng một file `conf.d/ansible-demo.conf` để tập trung vào template và handler, không cần thêm task symlink. Site mặc định (nếu có) thường lắng nghe port 80; site lab dùng port 8081 để hạn chế xung đột.

### 8.2. Template trang HTML

**`playbooks/templates/index.html.j2`**

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>{{ nginx_site_title | e }}</title>
  </head>
  <body>
    <main>
      <h1>{{ nginx_site_title | e }}</h1>
      <p>Máy chủ web được cấu hình tự động bằng Ansible.</p>
      <p>Môi trường: {{ nginx_environment | e }}</p>
    </main>
  </body>
</html>
```

Filter Jinja2 `e` (escape) giúp mã hóa những ký tự có ý nghĩa đặc biệt trong HTML khi chèn các biến text. Đây là phòng vệ hữu ích cho template HTML; nó **không có nghĩa mọi dữ liệu HTML từ bên ngoài đều được phép tin tưởng**.

Khi thay `nginx_site_title` hoặc `nginx_environment`, task tạo HTML sẽ báo `changed` nếu nội dung khác. **Không cần reload Nginx** chỉ vì trang HTML tĩnh thay đổi: Nginx đọc file nội dung để phục vụ request. Đây là ví dụ để học đặt notification đúng đối tượng.

## 9. Viết playbook cấu hình web server hoàn chỉnh

**`playbooks/configure-web.yml`**

```yaml
---
- name: Cấu hình Nginx web lab theo trạng thái mong muốn
  hosts: web
  become: true
  gather_facts: true
  serial: 1

  tasks:
    - name: Kiểm tra hệ điều hành và tham số triển khai
      ansible.builtin.assert:
        that:
          - ansible_facts['os_family'] == 'Debian'
          - nginx_listen_port | int >= 1024
          - nginx_listen_port | int <= 65535
          - nginx_listen_address == '127.0.0.1'
          - nginx_document_root is string
          - nginx_document_root | length > 1
        fail_msg: >-
          Bài lab chỉ hỗ trợ Debian/Ubuntu, cổng từ 1024
          và địa chỉ listen loopback 127.0.0.1.

    - name: Bảo đảm package Nginx được cài đặt
      ansible.builtin.apt:
        name: nginx
        state: present
        update_cache: true
        cache_valid_time: 3600

    - name: Tạo document root của website
      ansible.builtin.file:
        path: "{{ nginx_document_root }}"
        state: directory
        owner: root
        group: root
        mode: "0755"

    - name: Sinh trang HTML từ template
      ansible.builtin.template:
        src: index.html.j2
        dest: "{{ nginx_document_root }}/index.html"
        owner: root
        group: root
        mode: "0644"

    - name: Sinh virtual host Nginx từ template
      ansible.builtin.template:
        src: nginx-site.conf.j2
        dest: /etc/nginx/conf.d/ansible-demo.conf
        owner: root
        group: root
        mode: "0644"
      notify: nginx_config_changed

    - name: Bảo đảm Nginx khởi động cùng hệ thống và đang chạy
      ansible.builtin.systemd_service:
        name: nginx
        enabled: true
        state: started

    - name: Áp dụng các handler đã được notify trước hậu kiểm
      ansible.builtin.meta: flush_handlers

    - name: Kiểm tra HTTP của site lab
      ansible.builtin.uri:
        url: "http://127.0.0.1:{{ nginx_listen_port }}/"
        method: GET
        status_code: 200
        return_content: true
      register: nginx_http
      retries: 5
      delay: 2
      until: (nginx_http.status | default(0)) == 200

    - name: Xác nhận HTML mang đúng tên môi trường
      ansible.builtin.assert:
        that:
          - nginx_site_title in (nginx_http.content | default(''))
          - nginx_environment in (nginx_http.content | default(''))
        fail_msg: "HTTP phản hồi nhưng không có nội dung dự kiến."

  handlers:
    - name: Kiểm tra cú pháp cấu hình Nginx
      ansible.builtin.command:
        argv:
          - /usr/sbin/nginx
          - -t
      changed_when: false
      listen: nginx_config_changed

    - name: Reload Nginx sau khi cấu hình đã hợp lệ
      ansible.builtin.systemd_service:
        name: nginx
        state: reloaded
      listen: nginx_config_changed
```

Đây là playbook **có tác động thực** lên VM: cài package, tạo file, bật và khởi động service. Chỉ thực thi trên máy được phép. Với môi trường có Nginx cấu hình sẵn cho dịch vụ khác, hãy kiểm tra trước để tránh tên file, port hoặc service policy xung đột.

### 9.1. Luồng thực hiện của playbook

- `assert` xác minh họ OS Debian và giới hạn lab (port cao, địa chỉ loopback), tránh dùng nhầm trên host không phù hợp.
- `apt` bảo đảm Nginx tồn tại; `state: present` không tự yêu cầu nâng cấp package ở mọi lượt.
- `file` bảo đảm document root tồn tại với owner/mode đúng.
- `template` tạo trang HTML theo `nginx_site_title` và `nginx_environment`; task này **không notify reload**.
- `template` tiếp theo sinh file virtual host; task này **notify topic `nginx_config_changed` nếu file hoặc thuộc tính được quản lý có thay đổi**.
- `systemd_service` bảo đảm service `nginx` đang chạy và tự khởi động sau boot. `state: started` không yêu cầu restart nếu Nginx đã chạy.
- `meta: flush_handlers` xử lý handler đã được notify trước bước GET/health.
- `uri` gọi HTTP tới **loopback của từng VM** (vì task chạy trên managed node, không delegate sang controller).
- `assert` cuối xác nhận response chứa tiêu đề và môi trường mong đợi.

`serial: 1` giúp play xử lý từng host theo đợt, phù hợp để học cách hạn chế phạm vi ảnh hưởng. **Nó không tự tháo host khỏi load balancer, không tự bảo đảm HA hoặc tự rollback**. Những bước đó phải được bổ sung trong bài toán production.

### 9.2. Vì sao handler có cùng `listen`?

Có **hai handler** nghe topic `nginx_config_changed`:

1. **Kiểm tra cú pháp cấu hình:** chạy `/usr/sbin/nginx -t`, báo `changed: false` vì đây là lệnh kiểm tra.
2. **Reload dịch vụ:** chỉ được thực hiện sau khi handler kiểm tra thành công theo thứ tự định nghĩa.

Một task `notify: nginx_config_changed` sẽ yêu cầu các handler có `listen` trùng topic. Ở mỗi điểm flush, các handler được thực thi theo **thứ tự định nghĩa**, không phải thứ tự task gửi notify. Một topic có thể được notify nhiều lần nhưng mỗi handler thông thường chỉ cần chạy một lần cho mỗi host trong cùng đợt flush.

Nếu `nginx -t` thất bại trên host, bước reload sẽ không được xem là triển khai thành công; cần sửa file/nguyên nhân cú pháp và chạy lại. **Một file Nginx không hợp lệ có thể vẫn nằm trên đĩa dù reload chưa được áp dụng**; không coi việc handler từ chối reload là rollback file.

### 9.3. Vì sao không dùng `state: restarted` trong tasks chính?

Ví dụ không nên dùng trong playbook chạy định kỳ:

```yaml
- name: Restart Nginx ở mọi lần chạy
  ansible.builtin.systemd_service:
    name: nginx
    state: restarted
```

Lệnh trên chủ động restart mỗi khi task được chạy, kể cả khi cấu hình không đổi. Điều đó gây downtime không cần thiết và khiến báo cáo luôn có `changed`.

Trong ví dụ chính:

- `state: started` đặt trạng thái nền cho dịch vụ.
- `state: reloaded` chỉ xuất hiện ở handler.
- Handler chỉ được notify khi **virtual host** thay đổi.

Đây là cách kết hợp **idempotence + notification** phù hợp cho nhiều loại dịch vụ có khả năng reload cấu hình. Không thay reload bằng restart một cách máy móc; cần dựa vào tài liệu dịch vụ và kiểm tra hành vi thực tế.

## 10. Chuẩn bị kết nối tới host lab

Trước khi chạy playbook, hãy chắc chắn controller nhìn thấy đúng VM và có quyền quản lý.

Kiểm tra danh sách:

```bash
cd ansible-web-lab

ansible-inventory -i inventories/staging/hosts.yml --graph

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure-web.yml --list-hosts
```

Dữ liệu `web-lab-01` và `web-lab-02` phải được ánh xạ tới địa chỉ thực do bạn quản lý. Không dùng IP dành cho tài liệu ở trên rồi diễn giải lỗi `UNREACHABLE` là lỗi playbook.

Kiểm tra kết nối SSH và Python:

```bash
ansible -i inventories/staging/hosts.yml \
  web -m ansible.builtin.ping --limit web-lab-01
```

`ansible.builtin.ping` không phải ICMP ping; đó là module Ansible kiểm tra kết nối và khả năng thực thi Python trên host. Kết quả `pong` là tín hiệu tốt về kết nối, **chưa chứng minh quyền sudo hoạt động hoặc apt repository sẵn sàng**.

Nếu sudo yêu cầu mật khẩu, dùng tham số tương tác ở lượt chạy thực:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure-web.yml \
  --limit web-lab-01 \
  --ask-become-pass
```

Đây là lệnh **thực thi thật**; chỉ dùng khi đã kiểm tra host, file và quyền. Không đặt `ansible_become_password` dạng rõ trong Git. Trong CI/AWX, lấy secret từ credential store hoặc Ansible Vault theo chính sách.

## 11. Kiểm tra trước khi thay đổi VM

Trên repository đã có đầy đủ file mẫu, thực hiện:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure-web.yml --syntax-check

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure-web.yml --limit web-lab-01 --list-hosts

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure-web.yml --limit web-lab-01 --check --diff
```

**Hiểu đúng ba kết quả:**

| Công cụ | Có thể xác minh | Không bảo đảm |
| --- | --- | --- |
| `--syntax-check` | Cấu trúc playbook và một số lỗi phân tích | Module có chạy được, Nginx có cài đúng không |
| `--list-hosts` | Phạm vi host được chọn | Kết nối/sudo hay ứng dụng sẵn sàng |
| `--check` | Mô phỏng thay đổi ở các module hỗ trợ | Không đảm bảo mọi task thực thi chính xác như chạy thật |
| `--diff` | Hiển thị file/thuộc tính khác nhau ở task hỗ trợ | Không xác nhận health và có thể làm lộ bí mật |

**Điểm đặc biệt trên máy mới:** nếu Nginx chưa cài, `--check` có thể chỉ dự đoán package sẽ được cài mà **không thực sự tạo `/etc/nginx/conf.d`**. Những task template phụ thuộc đường dẫn chưa có có thể fail/skip, và `uri` trong check mode cũng không chứng minh Nginx đang phục vụ. Do đó, kết quả dry run trên máy hoàn toàn mới chỉ mang tính gợi ý. Hãy chạy thật trên VM lab được cấp quyền, xác minh kết quả rồi mới dùng check/diff để chuẩn bị những thay đổi tiếp theo.

Với bài lab không chứa secret, `--diff` giúp học cách template thay đổi. Khi chuyển sang file cấu hình chứa token/chứng chỉ, **không lưu diff có plaintext secret**; cần `no_log` và chính sách artifact phù hợp.

## 12. Chạy lần đầu trên một host (canary)

Chỉ khi đã thay địa chỉ inventory bằng host lab thật, xác nhận SSH host key và quyền sudo:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure-web.yml --limit web-lab-01
```

Nếu sudo cần prompt, thêm `--ask-become-pass`. Nếu sử dụng SSH key cụ thể, có thể dùng `--private-key /duong-dan-key` hoặc cơ chế SSH agent/Machine Credential được phê duyệt. Không đưa nội dung private key vào dòng lệnh.

**Dòng chảy mong đợi ở lượt đầu trên VM sạch:**

1. Gather facts của host.
2. Assert họ Debian và các biến hợp lệ.
3. Cài Nginx (task `apt` có thể changed).
4. Tạo document root (changed nếu chưa có).
5. Tạo `index.html` (changed nếu chưa có).
6. Tạo `ansible-demo.conf` (changed nếu chưa có), phát `notify`.
7. Bật và khởi động service Nginx nếu cần.
8. Flush handlers: validate cấu hình rồi reload.
9. HTTP GET loopback thành công và kiểm tra nội dung.

Đầu ra recap **minh họa**:

```text
PLAY RECAP **************************************************************
web-lab-01 : ok=... changed=... unreachable=0 failed=0 skipped=...
```

Không cố định `ok`/`changed` ở lượt đầu: tùy host đã có Nginx, package index, file hoặc service từ trước, số task changed có thể khác nhau. Phải xem chi tiết từng task và kiểm tra trạng thái thực tế.

## 13. Xác minh Nginx và kết quả render trên máy đích

### 13.1. Kiểm tra qua Ansible

Playbook đã có task `uri` và `assert`, nhưng có thể thực hiện phép kiểm tra độc lập trên host staging:

```bash
ansible -i inventories/staging/hosts.yml \
  web -m ansible.builtin.command \
  -a "systemctl is-active nginx" \
  --limit web-lab-01 --become
```

Lệnh trên chỉ đọc trạng thái; do dùng `command`, recap của tác vụ ad hoc có thể báo changed mặc định dù không sửa hệ thống. Không dùng số `changed` của lệnh kiểm tra này để đánh giá idempotence playbook chính.

Muốn xem HTTP status và nội dung từ chính VM, có thể SSH tới host đã xác minh rồi gọi:

```bash
curl -fsS http://127.0.0.1:8081/
```

Kết quả HTML phải có:

```html
<h1>Ansible Web Lab</h1>
<p>Máy chủ web được cấu hình tự động bằng Ansible.</p>
<p>Môi trường: staging</p>
```

Đây là một **trích đoạn kết quả dự kiến**, không phải output từ VM đã chạy trong bài viết.

### 13.2. Tại sao controller truy cập IP:8081 có thể không được?

Playbook bind Nginx vào `127.0.0.1` **của từng VM**, không phải interface mạng ngoài. Vì vậy URL `http://192.0.2.31:8081/` từ controller không được kỳ vọng hoạt động, ngay cả khi playbook đã thành công. Điều đó là thiết kế an toàn của lab, **không phải lỗi handler**.

Nếu cần xem trang trong trình duyệt ở máy quản trị, sau khi xác minh host và SSH được cấp quyền, có thể sử dụng tunnel:

```bash
ssh -L 18081:127.0.0.1:8081 automation@TEN_HOST_LAB
```

Trong một terminal khác trên **máy quản trị**:

```bash
curl -fsS http://127.0.0.1:18081/
```

`TEN_HOST_LAB` phải là DNS/IP thật của VM được phép truy cập; không dùng nguyên chữ placeholder. Port forwarding đưa kết nối qua SSH, không yêu cầu mở trực tiếp port 8081 trên public interface.

## 14. Chạy lần thứ hai để kiểm chứng idempotence

Giữ nguyên:

- Git commit/playbook/templates và file `group_vars`.
- Inventory, host được chọn và quyền.
- Package repository và trạng thái service ngoài sự kiểm soát của Ansible.
- Không có công cụ khác ghi vào `/etc/nginx/conf.d/ansible-demo.conf` hoặc `index.html` giữa hai lượt.

Chạy lại đúng lệnh:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure-web.yml --limit web-lab-01
```

Khi host đã hội tụ:

- Thư mục và file có đúng nội dung/mode, task `file`/`template` báo `ok`.
- Virtual host không đổi → **không phát notification**, hai handler không chạy.
- Service đang hoạt động và enabled → `systemd_service: state=started` không cần restart.
- HTTP GET tiếp tục trả 200.
- Recap thông thường có `changed=0`, `failed=0`, `unreachable=0`.

Lưu ý: refresh metadata APT theo `cache_valid_time`, thay đổi package repository hoặc drift trên host có thể dẫn đến số changed khác. Khi xuất hiện `changed>0`, hãy xem task gây thay đổi, không mặc định kết luận playbook sai.

**Đây là hai lần chạy thật trên cùng host và cùng cấu hình**, không phải so sánh lượt một trên `web-lab-01` với lượt hai trên `web-lab-02`. Nếu một công cụ bên ngoài vừa sửa file, Ansible phục hồi trạng thái và báo changed là hợp lý; cần chạy thêm một lượt sau khi đã hội tụ.

## 15. Thử nghiệm A — chỉ đổi nội dung HTML

Sửa **duy nhất** trong `inventories/staging/group_vars/web.yml`:

```yaml
nginx_site_title: "Ansible Web Lab - Ban 2"
```

Giữ nguyên port, listen address và document root. Chạy playbook trên `web-lab-01`.

Kỳ vọng:

| Task | Kết quả khi title đổi | Lý do |
| --- | --- | --- |
| `Sinh trang HTML từ template` | `changed` | Nội dung HTML khác |
| `Sinh virtual host Nginx từ template` | `ok` | Template Nginx không tham chiếu title |
| `Kiểm tra cú pháp cấu hình Nginx` handler | Không chạy | Không có notification mới |
| `Reload Nginx...` handler | Không chạy | File virtual host không đổi |
| HTTP GET và assert | Thành công | Trang mới chứa title mới |

Điểm học được: **Không phải mọi file thay đổi đều cần restart/reload dịch vụ**. Nếu task tạo HTML cũng `notify: nginx_config_changed`, handler sẽ được gọi không cần thiết. Hãy gắn notification đúng với loại tài nguyên mà dịch vụ phải nạp lại.

Chạy tiếp một lượt không đổi để thấy task HTML trở lại `ok`.

## 16. Thử nghiệm B — đổi cổng Nginx để kích hoạt handler

Sau khi thử đổi title, sửa biến port staging từ `8081` sang `8082`:

```yaml
nginx_listen_port: 8082
```

**Chỉ dùng cổng lab đã được xác nhận không có service khác chiếm dụng.** Playbook giới hạn port từ 1024 tới 65535 và địa chỉ loopback; đây là rào chắn cơ bản, không thay thế kiểm tra xung đột thực tế.

Chạy:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure-web.yml --limit web-lab-01 --diff
```

Kỳ vọng:

- Virtual host được render lại từ `listen 127.0.0.1:8081` thành `listen 127.0.0.1:8082`.
- Task template báo `changed` và notify `nginx_config_changed`.
- `flush_handlers` xử lý validation `nginx -t` trước rồi mới reload.
- HTTP health check tự dùng port `8082` từ biến, không còn gọi `8081`.
- Sau khi cấu hình đã ổn, chạy lại lần nữa không có handler được gọi.

Nếu Nginx không reload hoặc health thất bại, **không ép `changed_when: true` để gọi handler**. Hãy kiểm tra thông báo lỗi validation, service, port xung đột, cấu hình file và trạng thái host.

Sau bài thử có thể quay về `nginx_listen_port: 8081` và chạy lại playbook để áp cấu hình trở lại. Việc quay về port cũ cũng là một **thay đổi hợp lệ**, do đó handler phải chạy một lần.

## 17. Vì sao handler đôi khi không chạy?

Trước khi sửa playbook, theo thứ tự:

1. **Task nguồn có chạy không?** Có bị skip bởi `when`, `tags` hoặc `--limit` không?
2. **Task nguồn có changed không?** Template đã thật sự có nội dung/thuộc tính mới chưa?
3. **Task có `notify` không?** Chỉ template virtual host mới notify trong lab.
4. **Tên notify và listen có khớp không?** `nginx_config_changed` phải giống hệt.
5. **Handler đã được nạp không?** Trong bài này nó nằm trong `handlers` của cùng play.
6. **Đã tới mốc xử lý chưa?** `meta: flush_handlers` xử lý handler pending trước HTTP GET.
7. **Có lỗi xảy ra trước mốc flush không?** Nếu host failed/unreachable, handler có thể không được thực thi.
8. **Handler có thất bại không?** `nginx -t` trả nonzero thì phải sửa cấu hình trước khi reload.
9. **Bạn đang chạy `--check` không?** Check mode có thể dự đoán thay đổi và bỏ qua các task command; không dùng làm bằng chứng hành vi handler thật.

Nếu task Nginx template báo `ok` ở lượt hai, việc handler **không chạy** là kết quả mong muốn, không phải lỗi.

### Handler được gọi nhiều lần có restart nhiều lần không?

Giả sử về sau role tạo ba file virtual host, mỗi task đều notify cùng topic. Trong cùng đợt flush của host, handler thường được **gộp và chỉ chạy một lần**, cho dù nhiều task thay đổi. Nếu có thêm notification sau một mốc `flush_handlers`, handler có thể được queue cho đợt tiếp theo.

Điều này giúp tránh reload nhiều lần trong cùng một giai đoạn nhưng **không thay thế thiết kế thứ tự thay đổi**. Hãy đặt flush ở mốc hợp lý, nhất là trước phép thử health.

## 18. Xử lý lỗi theo từng lớp

| Triệu chứng | Nguyên nhân khả dĩ | Bước kiểm tra |
| --- | --- | --- |
| `UNREACHABLE` | IP minh họa chưa thay, sai DNS/SSH key/port hoặc firewall | Inventory, routing, host key, Machine Credential |
| `Missing sudo password` | Account SSH không có cơ chế become hợp lệ | `--ask-become-pass`, sudoers hoặc credential store |
| `ansible_facts['os_family']` sai | Chạy lên host ngoài Debian/Ubuntu | Xác minh OS, đổi playbook/module theo distro |
| `apt` thất bại | Package repository, quyền, cache hoặc lock | APT errors, quyền sudo, mirror và lock |
| `template` không tìm thấy file | Sai `src` hoặc đặt `templates/` sai thư mục | Kiểm tra cây dự án và search path |
| `nginx -t` báo lỗi | Cú pháp config, port/listen, include hoặc file khác lỗi | Đọc stderr và file Nginx được tham chiếu |
| Handler không chạy dù bạn đổi title | Chỉ HTML changed, không virtual host | Đây là thiết kế đúng của lab |
| Handler chạy liên tục | Template không ổn định hoặc file bị công cụ khác sửa | `--diff` an toàn, rà soát biến/thay đổi ngoài Ansible |
| Nginx restart mọi lượt | Dùng `state: restarted` trong tasks chính | Chuyển sang `started` + handler `reloaded` |
| HTTP 404 | Root sai, thiếu index, server block không được chọn | File HTML, nginx conf include và request path |
| HTTP kết nối thất bại | Nginx chưa chạy/reload, cổng xung đột hoặc URL sai | `systemctl status`, `nginx -t` và `ss -ltn` |
| HTTP 200 nhưng nội dung không đúng | Template HTML/vars không khớp, virtual host khác | Đọc response, biến group_vars và config thực tế |
| Controller không truy cập port 8081 | Nginx bind loopback trên VM | Dùng SSH tunnel, không mở public port tùy tiện |
| `--check` trên VM mới báo lỗi template | Package và thư mục chưa được tạo thật | Dùng VM lab chạy thật để bootstrap rồi thử check mode |
| Chỉ một host trong nhóm khác kết quả | Hostvars, package version, cấu hình Nginx/drift khác | Xem recap theo host, hạn chế `--limit` |

### Kiểm tra hậu quả sau lỗi handler

Nếu task tạo `ansible-demo.conf` đã thành công nhưng handler `nginx -t` không đạt, file cấu hình mới có thể **đã nằm trên đĩa** mà dịch vụ chưa được reload. Lần sau khởi động/restart Nginx có thể gặp lỗi nếu file vẫn không hợp lệ. Quy trình sửa là:

1. Xác định chính xác file và dòng Nginx báo lỗi.
2. Sửa template/biến trong nguồn Ansible, không vá tay trên production rồi để Git khác hiện trạng.
3. Chạy lại kiểm tra cú pháp/diff trong phạm vi phù hợp.
4. Chạy thật trên host lab, để handler validate/reload.
5. Kiểm tra health và mức ảnh hưởng, sau đó mới mở rộng rollout.

Đây là lý do production nên kết hợp **kiểm tra trước triển khai, validation và phương án khôi phục**. Handler validation giảm rủi ro nạp cấu hình sai, nhưng không phải transaction rollback nguyên tử.

## 19. Bảo mật, Vault và quyền tối thiểu trong bài web server

Ví dụ chỉ phục vụ HTML tĩnh, không có bí mật. Dù vậy, khi chuyển thành ứng dụng thật sẽ có các mối quan tâm:

- **SSH key:** chỉ lưu trên controller/runner/credential store được bảo vệ; xác thực SSH host key.
- **Become:** tài khoản `automation` chỉ cần sudo cho những tác vụ cài package, ghi `/etc` và systemd. Nếu cần hạn chế hơn, tách những task không đặc quyền khỏi play có `become: true`.
- **File ownership:** `root:root` cho cấu hình Nginx; HTML có mode `0644` vì nội dung công khai.
- **Listening address:** lab chỉ bind `127.0.0.1`; nếu mở mạng ngoài phải xem xét firewall, ACL, TLS, auth và log.
- **Secrets:** password/key dùng cho HTTPS, upstream hoặc API không được đưa rõ vào `group_vars` và Git. Có thể dùng Ansible Vault hoặc secret manager với quyền riêng cho môi trường.
- **Diff/log:** `--diff` có thể in plaintext của file template; nếu template chứa secret, dùng `no_log: true` và không lưu nội dung diff trong CI artifact.
- **Supply chain:** chốt phiên bản Ansible Core/collection và base image/VM theo chính sách, lưu commit và kết quả job để điều tra.

Ví dụ một task **minh họa** cho file nhạy cảm khi sau này triển khai HTTPS:

```yaml
- name: Đặt file cấu hình có secret khi thực sự cần
  ansible.builtin.template:
    src: private-config.j2
    dest: /etc/demo-api/private.conf
    owner: root
    group: root
    mode: "0600"
  no_log: true
```

Đoạn này **không thuộc playbook Nginx lab chính**, vì không có `private-config.j2` và không cần credential cho trang tĩnh. Khi dùng thật, còn phải bảo vệ file tạm, backup, bộ nhớ tiến trình và quyền ứng dụng; Vault chỉ bảo vệ dữ liệu được mã hóa khi lưu trữ, không tự bảo vệ file plaintext sau khi render.

## 20. Tổ chức playbook thành role khi cần mở rộng

Khi nhiều playbook cùng cấu hình Nginx hoặc nhiều nhóm cần tái sử dụng, có thể chuyển logic thành role.

Cấu trúc tham khảo:

```text
roles/
└── nginx_web/
    ├── defaults/
    │   └── main.yml
    ├── tasks/
    │   └── main.yml
    ├── handlers/
    │   └── main.yml
    └── templates/
        ├── nginx-site.conf.j2
        └── index.html.j2
```

Khi đó:

- Giá trị mặc định như port/site title có thể nằm trong `roles/nginx_web/defaults/main.yml`.
- Khác biệt staging/production vẫn ở `group_vars` theo inventory.
- Task và handler được chuyển tương ứng sang `tasks/main.yml` và `handlers/main.yml`.
- Template được đặt dưới `roles/nginx_web/templates/`, dùng `src` theo tên file.
- Playbook gọi role bằng `roles:` hoặc `include_role` theo thiết kế.
- Test role có thể dùng Molecule hoặc một VM test với vòng chạy hai lượt và health check.

Ví dụ playbook sau refactor:

```yaml
---
- name: Cấu hình Nginx qua role dùng chung
  hosts: web
  become: true
  gather_facts: true
  serial: 1

  roles:
    - role: nginx_web
```

Đây là **hướng mở rộng**, không phải file cần viết thêm để hoàn thành lab cơ bản. Khi chuyển logic, phải giữ đúng điểm flush/health check: nếu `flush_handlers` trước nằm trong tasks, cần bảo đảm handler đã được định nghĩa, notification được phát và hậu kiểm diễn ra sau thời điểm áp dụng cấu hình.

Nếu đóng gói role vào collection nội bộ, dùng FQCN và quản lý version để CI/AWX/Controller chạy đúng bản đã kiểm thử. Dù dùng role hay playbook trực tiếp, mục tiêu chính vẫn là **trạng thái khai báo, handler đúng điều kiện và hậu kiểm thực tế**.

## 21. Quy trình áp dụng cho nhiều host và CI/CD

Một chuỗi triển khai có kiểm soát:

```mermaid
flowchart TD
    A["Commit/PR thay đổi template"] --> B["Review + syntax/lint"]
    B --> C["Inventory và --list-hosts"]
    C --> D["--check --diff trên staging đã chuẩn bị"]
    D --> E["Chạy thật một host canary"]
    E --> F["Flush handler + HTTP health"]
    F --> G{"Health đạt?"}
    G -- "Không" --> H["Dừng rollout, điều tra và phục hồi"]
    G -- "Có" --> I["Chạy các host staging còn lại"]
    I --> J["Chạy lại, kiểm tra changed"]
    J --> K["Phê duyệt rollout production"]
```

Với nhiều máy:

- Giữ `serial: 1` hoặc batch size phù hợp để hạn chế ảnh hưởng.
- Sử dụng `--limit` cho canary, nhưng đừng nghĩ `serial: 1` tự xử lý drain/undrain load balancer.
- Phân biệt **source code** và **dữ liệu môi trường**. Cùng một template có thể chạy trên nhiều host với group vars khác nhau, nhưng không được trộn secret/staging và production.
- Ghi nhận commit, phiên bản Ansible Core/collection, inventory/limit, task changed, handler đã chạy và health.
- Nếu job thất bại, CI phải báo trạng thái thất bại thật; không dùng `|| true` để che lỗi deploy.
- Bảo vệ log và artifact nếu có biến nội bộ hoặc thông tin nhạy cảm.

Một cơ chế CI tự động có thể chạy syntax-check và check-mode trên VM staging đã chuẩn bị, nhưng **không nên tự động áp production từ pull request không tin cậy**. Quyền SSH và Vault phải được cấp cho runner/job được phê duyệt theo phạm vi tối thiểu.

## 22. Các bài tập nâng cao

### Bài 1 — Chuẩn hóa một host

Tạo đầy đủ sáu tệp trong cấu trúc bài học, thay host minh họa bằng VM Debian/Ubuntu lab. Chạy `--list-hosts`, `--syntax-check` và kết nối `ansible.builtin.ping`. Sau khi được phép, chạy thật và xác minh HTTP 200.

**Cần nộp:** cây thư mục dự án, kết quả recap và một đoạn HTTP response không nhạy cảm.

### Bài 2 — Chứng minh handler không chạy ở lượt hai

Chạy playbook hai lần với cùng input. Đánh dấu task nào changed lần đầu, task nào ok lần sau, đồng thời chứng minh không có reload Nginx khi virtual host không đổi.

**Cần giải thích:** vì sao `service: started` trong tasks chính khác `service: reloaded` trong handler.

### Bài 3 — Nội dung HTML và reload

Sửa `nginx_site_title` nhưng giữ port. Chạy lại. Dùng output task để xác nhận HTML changed, virtual host ok và handler không chạy.

**Cần giải thích:** vì sao mọi file changed không nên notify cùng một handler.

### Bài 4 — Biến cổng và validation

Đổi `nginx_listen_port` sang 8082. Xem diff virtual host, quan sát validate/reload và kiểm tra health tại cổng mới. Chạy lại để xác nhận trạng thái hội tụ.

**Cần giải thích:** ý nghĩa `listen` topic và lý do validate đứng trước reload.

### Bài 5 — Lỗi cú pháp có kiểm soát

Chỉ trên VM lab, thử tạo một lỗi cú pháp nhỏ trong template virtual host rồi chạy playbook. Quan sát handler `nginx -t` từ chối và xác định tác động với file đã render. Sau đó sửa template từ Git/source và chạy lại.

**Chú ý:** không thử trên production, không cố tình restart Nginx đang phục vụ người dùng. Hãy ghi lại lý do handler validation không tự rollback file.

### Bài 6 — Nhiều host và `serial`

Dùng hai VM staging. Chạy canary `--limit web-lab-01`, sau đó rollout cả nhóm `web` với `serial: 1`. Quan sát recap theo host và chứng minh notification của host này không tự buộc host kia reload.

### Bài 7 — Kiểm tra biến không hợp lệ

Thử đặt `nginx_listen_port: 80` hoặc `nginx_listen_address: 0.0.0.0`. Xác nhận task `assert` dừng play theo giới hạn an toàn của lab. Giải thích vì sao thay đổi chính sách mở mạng phải được xem xét riêng.

### Bài 8 — Chuyển logic thành role

Chuyển tasks, handlers và templates sang `roles/nginx_web`, tách defaults khỏi group vars. Viết playbook ngắn gọi role; giữ nguyên hành vi idempotence, validation và health check.

### Bài 9 — Soạn checklist kiểm thử CI

Thiết kế pipeline với các bước syntax-check, inventory scope, check/diff an toàn, canary, health, lượt chạy thứ hai kiểm idempotence và lưu bằng chứng phiên bản. Phân loại thao tác nào chỉ đọc, thao tác nào có thể sửa host.

### Bài 10 — Mô phỏng drift

Trên VM lab, sau khi đã hội tụ, cố ý sửa file `ansible-demo.conf` theo cách vẫn hợp lệ hoặc thay owner/mode của file được Ansible quản lý. Chạy lại playbook và xác định `changed` có phải lỗi idempotence không. Chạy tiếp một lượt để thấy không còn drift.

**Không** làm drift trên host production hoặc file dùng chung với ứng dụng khác.

## 23. Câu hỏi tự đánh giá

1. Vì sao nên đặt biến cổng và tên site ở `group_vars` thay vì hardcode trong playbook?
2. Trong ví dụ này, `ansible.builtin.template` thực hiện công việc gì khác với `ansible.builtin.copy`?
3. `{{ nginx_listen_port }}` được giải quyết ở đâu, còn `$uri` được giải quyết ở đâu?
4. Vì sao task template HTML không cần notify handler reload Nginx?
5. Một task có `notify` nhưng báo `changed: false` có kích hoạt handler không?
6. Hai handler cùng `listen: nginx_config_changed` được sử dụng để làm gì?
7. Vì sao phải gọi `meta: flush_handlers` trước task `uri` trong playbook này?
8. Nếu `nginx -t` fail, file template trên đĩa có tự được rollback không?
9. `state: started` và `state: restarted` khác nhau thế nào khi chạy lại?
10. Vì sao lab bind Nginx vào `127.0.0.1` nhưng `uri` trên managed host vẫn kiểm tra được trang?
11. Khi nào `--check --diff` trên máy Nginx chưa cài có thể cho kết quả không đầy đủ?
12. Lượt hai có `changed=1` luôn chứng minh playbook không idempotent không? Cần kiểm tra điều gì?
13. `serial: 1` giải quyết rủi ro gì và những rủi ro nào nó chưa tự giải quyết?
14. Vì sao nên xác minh SSH host key và không nhúng sudo password trong inventory?
15. Khi mở Nginx ra bên ngoài VM, còn cần xem xét những lớp bảo vệ nào?
16. Nếu muốn dùng lại logic này cho staging và production, cần tổ chức inventory/role/secret ra sao?

## 24. Checklist nghiệm thu cuối bài

Trước khi tuyên bố hoàn thành lab, kiểm tra:

- [ ] Inventory có đúng nhóm `web`; `--list-hosts` không chọn nhầm host.
- [ ] Controller có SSH key, host-key trust và quyền sudo hợp lệ.
- [ ] `group_vars/web.yml` chứa port, bind address, document root, site title và môi trường.
- [ ] Task `assert` dừng khi chạy ngoài phạm vi Debian/Ubuntu hoặc biến không an toàn.
- [ ] Nginx được cài và `systemd_service` bảo đảm `started`/`enabled`.
- [ ] `index.html` được render từ Jinja2 với dữ liệu đúng, có owner/mode phù hợp.
- [ ] Virtual host được render vào `/etc/nginx/conf.d/ansible-demo.conf`.
- [ ] Task virtual host có `notify`; task HTML không notify reload.
- [ ] Handler chạy `nginx -t` trước khi reload và không giả báo changed cho lệnh kiểm tra.
- [ ] `meta: flush_handlers` xuất hiện trước HTTP GET và kiểm tra nội dung.
- [ ] Lượt đầu hoạt động, HTTP phản hồi 200 trên loopback của từng VM.
- [ ] Lượt hai với cùng đầu vào không tạo thay đổi thừa.
- [ ] Đổi title chỉ thay HTML; đổi port làm handler validate/reload.
- [ ] Check/diff, log và artifact không chứa SSH key, password hoặc token.
- [ ] Có phương án điều tra khi validate/service/health thất bại.

## Ghi nhớ

- **Playbook mô tả trạng thái mong muốn**: package Nginx có mặt, document root tồn tại, file cấu hình/HTML được render và service đang chạy.
- **Jinja2 template** tách logic cấu hình khỏi dữ liệu theo môi trường; cùng một playbook có thể dùng cho nhiều host nhờ inventory và `group_vars`.
- **`notify` chỉ kích hoạt handler khi task báo changed**. Chỉ nên notify đối với file/thay đổi thực sự đòi hỏi reload hoặc restart.
- **Handler validate trước reload** giảm rủi ro nạp cấu hình Nginx không hợp lệ; `flush_handlers` giúp health check chạy sau thời điểm áp dụng thay đổi.
- **Chạy lại với cùng input** là phép thử quan trọng cho idempotence, nhưng phải điều tra drift và sự biến động của package/repository nếu vẫn thấy `changed`.
- **An toàn trước tốc độ**: giới hạn host bằng `--limit`, kiểm tra cú pháp và check/diff có ý thức, triển khai canary và xác minh HTTP thực tế trước khi mở rộng.
- **Lab bind loopback**, không tự mở public port hoặc dùng credential production; khi chuyển sang dịch vụ thật cần thêm TLS, firewall, auth, monitoring, secrets và quy trình rollback.
