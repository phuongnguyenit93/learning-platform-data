# Quản lý dịch vụ ứng dụng bằng systemd và handlers

Sau khi Ansible cài đặt mã ứng dụng, thư viện và tệp cấu hình, hệ thống còn phải **khởi động đúng tiến trình, tự chạy lại khi máy khởi động và áp dụng các thay đổi một cách có kiểm soát**. Trên nhiều máy Linux hiện đại, thành phần quản lý vòng đời dịch vụ là **systemd**. Trong Ansible, các module `ansible.builtin.systemd_service` và cơ chế **handlers** giúp quản lý systemd theo cách khai báo và hạn chế những lần restart không cần thiết.

Bài học thuộc chương **Triển khai ứng dụng**, trong lộ trình tự động hóa cấu hình hạ tầng bằng Ansible. Nội dung liên kết inventory, playbook, role, template Jinja2, privilege escalation và kiểm tra thay đổi để vận hành nhất quán trên nhiều máy.

Sau bài học, bạn có thể tạo tệp unit cho ứng dụng, bảo đảm dịch vụ chạy và được bật lúc khởi động, phân biệt restart với reload, thông báo handler khi cấu hình thay đổi, kiểm tra độ sẵn sàng của dịch vụ và xử lý các lỗi systemd phổ biến.

## 1. Systemd và Ansible đảm nhiệm phần việc nào?

**systemd** là hệ thống khởi tạo và quản lý dịch vụ trên các bản phân phối Linux sử dụng systemd. Nó đọc các định nghĩa **unit** như `.service`, giám sát trạng thái tiến trình, xử lý phụ thuộc khởi động và ghi log qua journal. Một `.service` unit thường khai báo chương trình được chạy, người dùng thực thi, chính sách restart và quan hệ với các unit khác.

**Ansible** kết nối đến host qua inventory và thực hiện các thay đổi mong muốn: cài ứng dụng, đưa file unit xuống đích, yêu cầu systemd đọc lại định nghĩa unit và quản lý trạng thái dịch vụ.

```mermaid
flowchart TD
    A["Inventory chọn host"] --> B["Playbook / role triển khai"]
    B --> C["Template unit và cấu hình"]
    C --> D{"File có thay đổi?"}
    D -- "Có" --> E["Notify handler"]
    D -- "Không" --> F["Không cần restart do file"]
    E --> G["systemd reload unit / restart service"]
    F --> H["Bảo đảm enabled + started"]
    G --> H
    H --> I["Kiểm tra readiness / health"]
```

**Khác biệt cần nhớ:** `enabled: true` quản lý việc **tự khởi động cùng hệ thống**, trong khi `state: started` quản lý **trạng thái đang chạy tại thời điểm thực thi**. Một dịch vụ có thể đang chạy nhưng không được enable, hoặc đã enable nhưng đang dừng vì gặp lỗi.

## 2. Các thao tác hệ thống: `systemctl` và module Ansible

Khi thao tác bằng tay trên máy Linux có systemd, bạn thường gặp:

| Mục tiêu | Lệnh systemctl | Cách diễn đạt trong Ansible |
| --- | --- | --- |
| Bật tự khởi động | `systemctl enable demo-webapp.service` | `enabled: true` |
| Bảo đảm đang chạy | `systemctl start demo-webapp.service` | `state: started` |
| Bảo đảm đã dừng | `systemctl stop demo-webapp.service` | `state: stopped` |
| Khởi động lại | `systemctl restart demo-webapp.service` | `state: restarted` |
| Yêu cầu dịch vụ đọc lại cấu hình | `systemctl reload demo-webapp.service` | `state: reloaded` |
| Nạp lại định nghĩa unit | `systemctl daemon-reload` | `daemon_reload: true` |

Trong playbook, nên sử dụng module chuyên dụng:

```yaml
- name: Bảo đảm ứng dụng được bật và đang chạy
  ansible.builtin.systemd_service:
    name: demo-webapp.service
    enabled: true
    state: started
```

Điểm khác biệt quan trọng:

- `state: started` và `state: stopped` có tính **idempotent** về trạng thái: nếu dịch vụ đã ở trạng thái mong muốn, Ansible không cố khởi động hoặc dừng lại.
- `state: restarted` chủ động yêu cầu restart **mỗi khi task được thực thi**. Nếu đặt trực tiếp trong chuỗi task luôn chạy, dịch vụ sẽ bị restart dù không có file nào đổi.
- `state: reloaded` chủ động yêu cầu reload và cần ứng dụng hỗ trợ thao tác đó. Trên các phiên bản module hiện hành, thao tác reload cũng có thể khởi động dịch vụ đang dừng; đừng dùng nó để thay thế một kiểm tra chính sách start/stop.
- `daemon_reload: true` yêu cầu systemd **đọc lại tệp định nghĩa unit**. Nó **không đồng nghĩa** dịch vụ đã tự đọc lại cấu hình ứng dụng hoặc đã restart.
- `enabled: true` và `state: started` là hai thuộc tính độc lập; thường khai báo cả hai khi mong muốn dịch vụ vừa chạy hiện tại vừa chạy sau reboot.

Tên module đầy đủ là `ansible.builtin.systemd_service`. Trong nhiều tài liệu cũ bạn sẽ gặp `ansible.builtin.systemd`; đây là tên tương thích/alias của module. Khi xây dựng dự án, hãy đối chiếu phiên bản Ansible Core trên controller và sử dụng FQCN rõ ràng.

### Khi nào dùng `service` thay vì `systemd_service`?

`ansible.builtin.service` tạo giao diện tổng quát trên nhiều hệ thống quản lý dịch vụ. Nếu hạ tầng của bạn **chắc chắn sử dụng systemd** và cần `daemon_reload`, `masked`, `scope` hoặc các tính năng đặc thù, hãy dùng `ansible.builtin.systemd_service`. Nếu phải hỗ trợ nhiều hệ init khác nhau, `ansible.builtin.service` có thể phù hợp hơn cho các thao tác cơ bản.

## 3. Hiểu tệp `.service` unit

Một unit systemd do quản trị viên triển khai thường được đặt tại:

```text
/etc/systemd/system/demo-webapp.service
```

Ví dụ tối giản:

```ini
[Unit]
Description=Demo web application
After=network.target

[Service]
Type=simple
User=demoapp
Group=demoapp
WorkingDirectory=/srv/demo-webapp/public
ExecStart=/usr/bin/python3 -m http.server 8088 --bind 127.0.0.1 --directory /srv/demo-webapp/public
Restart=on-failure
RestartSec=3

[Install]
WantedBy=multi-user.target
```

Các phần chính:

| Trường | Ý nghĩa | Ghi chú |
| --- | --- | --- |
| `Description` | Tên mô tả unit | Giúp đọc trạng thái và log |
| `After=network.target` | Quan hệ **thứ tự** khởi động sau unit mạng | Không khẳng định mạng bên ngoài hay DNS đã sẵn sàng |
| `Type=simple` | systemd coi tiến trình từ `ExecStart` là tiến trình chính | Phù hợp khi ứng dụng chạy foreground |
| `User`, `Group` | Tài khoản ít quyền chạy ứng dụng | Không chạy mọi ứng dụng dưới root |
| `WorkingDirectory` | Thư mục làm việc của tiến trình | Phải tồn tại và có quyền truy cập |
| `ExecStart` | Chương trình và tham số cần thực thi | Dùng đường dẫn executable đúng trên host |
| `Restart=on-failure` | systemd tự khởi động lại nếu tiến trình lỗi theo chính sách | Không phải bảo đảm ứng dụng đã phục hồi hoàn toàn |
| `WantedBy=multi-user.target` | Đích liên kết khi unit được enable | Chỉ có tác dụng khi enable unit |

Đoạn trên dùng máy chủ HTTP tích hợp trong Python để **minh họa việc quản lý một tiến trình**. Nó chỉ bind vào `127.0.0.1` và **không phải máy chủ web dành cho production**. Ứng dụng thật nên có executable, cách quản lý secret, logging, readiness và giới hạn tài nguyên phù hợp.

**Một số điểm dễ hiểu sai:**

- `After=` chỉ định thứ tự tương đối; nếu cần kéo một unit khác vào transaction, hệ thống còn có các phụ thuộc như `Wants=` và `Requires=`. Không gán `Requires=network.target` rồi cho rằng mọi kết nối mạng đã sẵn sàng.
- `Restart=on-failure` do **systemd** xử lý khi tiến trình lỗi trong quá trình vận hành. **Handler restart** do **Ansible** kích hoạt khi task báo có thay đổi. Hai cơ chế phục vụ hai mục đích khác nhau.
- `ExecStart` không phải một dòng lệnh shell tùy ý; systemd tự phân tích executable và tham số theo cú pháp riêng. Đừng dựa vào toán tử shell như `&&` hoặc mở rộng shell tùy tiện trừ khi bạn chủ động gọi shell và hiểu rủi ro.
- Khi thay nội dung unit trên đĩa, systemd cần `daemon-reload` để nhận bản định nghĩa mới; khi thay file cấu hình mà ứng dụng đọc, cần reload/restart theo cách ứng dụng hỗ trợ.

## 4. Tổ chức role Ansible cho dịch vụ ứng dụng

Ví dụ sau được thiết kế cho **một máy Linux thử nghiệm có systemd và quyền sudo**, như một VM Debian/Ubuntu do bạn kiểm soát. Role sử dụng Python HTTP server để người học có thể quan sát systemd mà không phải đóng gói một ứng dụng lớn.

Cấu trúc dự án:

```text
deployment-demo/
├── ansible.cfg
├── inventory.ini
├── deploy.yml
└── roles/
    └── demo_webapp/
        ├── defaults/
        │   └── main.yml
        ├── tasks/
        │   └── main.yml
        ├── handlers/
        │   └── main.yml
        └── templates/
            ├── demo-webapp.service.j2
            └── index.html.j2
```

**`ansible.cfg`**

```ini
[defaults]
roles_path = ./roles
```

**`inventory.ini`**, khi chạy trực tiếp trên một VM lab có systemd:

```ini
[web]
localhost ansible_connection=local
```

Với máy lab kết nối qua SSH, bạn có thể thay `localhost` bằng tên host và `ansible_host` phù hợp, cấu hình tài khoản/SSH trong inventory. **Không chạy thử role này trên máy cá nhân hoặc production khi chưa rà soát đơn vị dịch vụ và đường dẫn mà nó sẽ tạo.**

**`roles/demo_webapp/defaults/main.yml`**

```yaml
---
demo_webapp_name: demo-webapp
demo_webapp_unit: demo-webapp.service
demo_webapp_user: demoapp
demo_webapp_directory: /srv/demo-webapp/public
demo_webapp_port: 8088
demo_webapp_title: Managed by Ansible
```

Các biến trên là **hợp đồng cấu hình dùng chung**. Môi trường khác có thể thay `demo_webapp_port` hoặc `demo_webapp_title` qua `group_vars`, `host_vars` hoặc tham số role. Trong một hệ thống có nhiều instance trên cùng host, cần dùng unit name, thư mục và cổng riêng cho từng instance; ví dụ này cố ý chỉ triển khai một dịch vụ.

### 4.1. Template unit systemd bằng Jinja2

**`roles/demo_webapp/templates/demo-webapp.service.j2`**

```ini
[Unit]
Description={{ demo_webapp_name }} managed by Ansible
After=network.target

[Service]
Type=simple
User={{ demo_webapp_user }}
Group={{ demo_webapp_user }}
WorkingDirectory={{ demo_webapp_directory }}
ExecStart=/usr/bin/python3 -m http.server {{ demo_webapp_port }} --bind 127.0.0.1 --directory {{ demo_webapp_directory }}
Restart=on-failure
RestartSec=3
NoNewPrivileges=true
PrivateTmp=true
ProtectHome=true
ProtectSystem=full

[Install]
WantedBy=multi-user.target
```

Template sử dụng biến cho tên ứng dụng, user, đường dẫn và cổng. Ví dụ `ExecStart` yêu cầu `/usr/bin/python3` tồn tại. Với ứng dụng thật, thay bằng lệnh chạy sản phẩm thực tế và kiểm thử đường dẫn trên các bản phân phối Linux được hỗ trợ.

Các tùy chọn `NoNewPrivileges`, `PrivateTmp`, `ProtectHome` và `ProtectSystem` thể hiện một số biện pháp cô lập tiến trình của systemd. Chúng cần được đánh giá cùng nhu cầu đọc/ghi thư mục, khả năng tương thích và đường dẫn dữ liệu của ứng dụng thật; không sao chép mù quáng cấu hình bảo vệ từ dịch vụ này sang dịch vụ khác.

### 4.2. Template dữ liệu tĩnh

**`roles/demo_webapp/templates/index.html.j2`**

```html
<!doctype html>
<html lang="vi">
<head><meta charset="utf-8"><title>Demo Webapp</title></head>
<body>
  <h1>{{ demo_webapp_title | e }}</h1>
  <p>Ứng dụng được triển khai bằng Ansible.</p>
</body>
</html>
```

Dữ liệu HTML được render tại đích. Trong ví dụ Python HTTP server, thay đổi `index.html` **không cần restart dịch vụ**, vì mỗi request sẽ đọc file hiện có. Đây là lý do ta chỉ thông báo handler khi **định nghĩa unit** thay đổi; với ứng dụng thật, hãy xác định file cấu hình nào cần restart, file nào hỗ trợ reload và file nào được đọc ngay khi request.

## 5. Các tác vụ triển khai trong role

**`roles/demo_webapp/tasks/main.yml`**

```yaml
---
- name: Kiểm tra cổng dịch vụ hợp lệ
  ansible.builtin.assert:
    that:
      - demo_webapp_port | int >= 1
      - demo_webapp_port | int <= 65535
    fail_msg: "demo_webapp_port phải nằm trong khoảng 1..65535"

- name: Bảo đảm Python 3 có mặt trên máy thử nghiệm
  ansible.builtin.package:
    name: python3
    state: present

- name: Tạo group chạy dịch vụ
  ansible.builtin.group:
    name: "{{ demo_webapp_user }}"
    system: true

- name: Tạo user không đăng nhập cho dịch vụ
  ansible.builtin.user:
    name: "{{ demo_webapp_user }}"
    group: "{{ demo_webapp_user }}"
    system: true
    create_home: false
    shell: /usr/sbin/nologin

- name: Tạo thư mục nội dung
  ansible.builtin.file:
    path: "{{ demo_webapp_directory }}"
    state: directory
    owner: root
    group: root
    mode: "0755"

- name: Render trang demo
  ansible.builtin.template:
    src: index.html.j2
    dest: "{{ demo_webapp_directory }}/index.html"
    owner: root
    group: root
    mode: "0644"

- name: Render unit systemd
  ansible.builtin.template:
    src: demo-webapp.service.j2
    dest: "/etc/systemd/system/{{ demo_webapp_unit }}"
    owner: root
    group: root
    mode: "0644"
  register: demo_webapp_unit_result
  notify: Restart demo webapp

- name: Yêu cầu systemd đọc lại unit khi file thay đổi
  ansible.builtin.systemd_service:
    daemon_reload: true
  when: demo_webapp_unit_result.changed

- name: Bảo đảm dịch vụ tự khởi động và đang chạy
  ansible.builtin.systemd_service:
    name: "{{ demo_webapp_unit }}"
    enabled: true
    state: started
```

Thứ tự trên có chủ đích:

1. **Kiểm tra dữ liệu đầu vào** trước khi tạo tài nguyên.
2. **Chuẩn bị runtime, group và user ít quyền** cho dịch vụ.
3. **Đặt nội dung ứng dụng và file unit** tại đường dẫn đã định.
4. **Chạy `daemon_reload` khi unit đổi**, bảo đảm systemd nhìn thấy định nghĩa mới trước khi yêu cầu start/enable.
5. **Bảo đảm dịch vụ chạy và được enable** bằng thao tác idempotent.

`register: demo_webapp_unit_result` lưu kết quả tác vụ template. Thuộc tính `changed` cho biết nội dung unit trên host khác với kết quả render hay không. Vì vậy ta không reload systemd manager ở mỗi lượt chạy chỉ vì playbook có task đó.

Lần chạy đầu tiên, unit mới xuất hiện nên task template phát `notify` và handler sẽ được thực thi sau đó. Lệnh `state: started` có thể đã khởi động dịch vụ trước thời điểm handler chạy; handler restart thêm một lần ở lần cài đặt đầu là tác động có thể chấp nhận trong ví dụ minh họa. Với dịch vụ cần tối ưu gián đoạn, có thể thiết kế điều phối để tránh restart thừa khi cài mới.

> Ví dụ giả định host Linux thử nghiệm có systemd, Python 3 và đường dẫn `/usr/sbin/nologin` theo kiểu Debian/Ubuntu. Trên bản phân phối khác, cần xác minh đường dẫn shell, tên gói và khả năng dùng systemd trước khi chạy.

## 6. Tạo handler restart theo thay đổi

**`roles/demo_webapp/handlers/main.yml`**

```yaml
---
- name: Restart demo webapp
  ansible.builtin.systemd_service:
    name: "{{ demo_webapp_unit }}"
    daemon_reload: true
    state: restarted
```

Trong file task, dòng:

```yaml
notify: Restart demo webapp
```

gửi thông báo tới handler **khi tác vụ template báo `changed: true`**. Ansible không thực thi handler ngay lập tức tại dòng notify; nó **xếp handler vào hàng chờ** và chạy ở điểm xử lý handler thích hợp của play.

### Vì sao handler phù hợp cho restart?

So sánh hai cách:

**Cách gây restart ở mỗi lần chạy:**

```yaml
- name: Restart ứng dụng mọi lần
  ansible.builtin.systemd_service:
    name: demo-webapp.service
    state: restarted
```

**Cách chỉ restart sau thay đổi liên quan:**

```yaml
- name: Render unit ứng dụng
  ansible.builtin.template:
    src: demo-webapp.service.j2
    dest: /etc/systemd/system/demo-webapp.service
    mode: "0644"
  notify: Restart demo webapp
```

Với cách thứ hai, nếu unit không thay đổi, template thường báo `ok` và handler **không được thông báo**. Điều này giúp playbook chạy lại ổn định, giảm gián đoạn và tránh việc reload/restart lan ra nhiều host.

Cũng cần nhớ một handler được thông báo nhiều lần trước cùng một điểm xử lý thường **chỉ chạy một lần cho mỗi host trong lần flush đó**. Đây là cơ chế gộp thông báo, giúp nhiều tệp cấu hình thay đổi nhưng dịch vụ chỉ cần một đợt restart.

### Những điều dễ bị nhầm trong cơ chế handler

- Handler chỉ được kích hoạt nếu task thông báo nó thực sự báo `changed`. Một task thất bại hoặc bị skip sẽ không thông báo theo cách này.
- Một handler có thể được nhiều task `notify`; Ansible gộp thông báo trong cùng đợt xử lý.
- **Thứ tự thực thi handler** dựa vào thứ tự **định nghĩa handler**, không dựa vào thứ tự các dòng `notify` trong task.
- Handler chạy trên phạm vi host của play và tuân theo kết quả/thất bại của host đó. Nếu một host lỗi trước điểm flush, handler của host có thể không chạy; `force_handlers: true` là tùy chọn cần đánh giá trong trường hợp này, nhưng nó không thể khắc phục kết nối đã mất hoặc lỗi khiến handler không thể chạy.
- Nếu một role bị include/import nhiều lần, hãy tránh trùng tên handler không rõ ngữ cảnh. Có thể dùng tên rõ nghĩa hoặc cơ chế `listen` khi cần tách tên sự kiện khỏi tên tác vụ.

## 7. Dùng `listen` để gom nhiều handler theo sự kiện

Khi thay đổi cấu hình cần **nhiều hành động khác nhau**, bạn có thể thông báo một chủ đề logic. Ví dụ giả định dịch vụ có cơ chế reload cấu hình độc lập:

```yaml
# tasks/main.yml
- name: Render cấu hình ứng dụng
  ansible.builtin.template:
    src: app.yml.j2
    dest: /etc/example-app/app.yml
    mode: "0640"
  notify: Apply example app config
```

```yaml
# handlers/main.yml
- name: Kiểm tra cú pháp cấu hình
  ansible.builtin.command:
    cmd: /usr/local/bin/example-app --check-config /etc/example-app/app.yml
  changed_when: false
  listen: Apply example app config

- name: Reload example app
  ansible.builtin.systemd_service:
    name: example-app.service
    state: reloaded
  listen: Apply example app config
```

Trong tình huống này, notification `Apply example app config` sẽ yêu cầu cả hai handler có `listen` tương ứng. Thứ tự thực tế theo thứ tự định nghĩa handler trong file/role, do đó tác vụ kiểm tra cú pháp được đặt trước reload.

**Điều kiện của ví dụ:** `/usr/local/bin/example-app --check-config` và khả năng `systemctl reload example-app.service` phải thực sự được ứng dụng hỗ trợ. Đoạn này mô tả cấu trúc điều phối, không phải một lệnh có sẵn cho mọi ứng dụng. Handler thứ hai chỉ nên được dùng khi unit có hỗ trợ reload phù hợp (thường qua `ExecReload` hoặc cách systemd hỗ trợ cho loại unit đó).

Nếu kiểm tra cú pháp thất bại, handler reload sẽ không thể mặc nhiên được xem là đã chạy thành công. Trong production, nên kiểm tra cú pháp **trước khi cập nhật file đang dùng** (ví dụ với tùy chọn `validate` của module template khi phù hợp), để tránh đưa cấu hình lỗi xuống máy dù reload chưa xảy ra.

### Kiểm tra trước khi ghi bằng `template.validate`

Với ứng dụng cung cấp lệnh kiểm tra cấu hình từ một tệp ở đường dẫn bất kỳ, có thể dùng:

```yaml
- name: Render và xác thực cấu hình trước khi thay thế
  ansible.builtin.template:
    src: app.yml.j2
    dest: /etc/example-app/app.yml
    mode: "0640"
    validate: "/usr/local/bin/example-app --check-config %s"
  notify: Apply example app config
```

Ansible thay `%s` bằng đường dẫn file tạm được render, chạy kiểm tra và chỉ thay thế file đích nếu kiểm tra đạt. Tùy chọn này yêu cầu chương trình kiểm tra hỗ trợ chính kiểu gọi đó và không phụ thuộc đường dẫn cấu hình cố định. Không thêm `validate` theo mẫu khi ứng dụng không có lệnh xác thực tương đương.

## 8. Khi nào dùng restart, reload và daemon-reload?

Đây là ba thao tác thường bị lẫn nhau:

| Thay đổi | Hành động có thể cần | Vì sao |
| --- | --- | --- |
| Sửa `/etc/systemd/system/example.service` | `daemon_reload`, sau đó restart nếu muốn thay đổi ảnh hưởng tiến trình đang chạy | systemd cần nạp unit mới; tiến trình cũ không tự đổi lệnh hoặc môi trường |
| Sửa file cấu hình ứng dụng và ứng dụng hỗ trợ reload | `state: reloaded` hoặc lệnh reload được hỗ trợ | Đọc lại cấu hình mà không nhất thiết dừng tiến trình |
| Sửa file cấu hình ứng dụng nhưng không hỗ trợ reload | `state: restarted` | Tiến trình mới cần đọc cấu hình mới |
| Sửa nội dung tĩnh được ứng dụng đọc mỗi request | Thường không cần restart | Nội dung được truy cập trực tiếp từ đĩa |
| Đảm bảo service vẫn chạy sau một lỗi tạm thời | `state: started` | Chỉ start nếu đang dừng |
| Muốn service tự khởi động sau reboot | `enabled: true` | Quản lý liên kết startup của systemd |

**Không tự suy đoán hỗ trợ reload.** Nhiều ứng dụng có lệnh reload riêng như gửi signal hoặc sử dụng CLI, nhưng không phải unit nào cũng định nghĩa `ExecReload`; phải đọc tài liệu ứng dụng và unit thực tế.

Ví dụ handler kết hợp reload unit database và restart:

```yaml
- name: Restart example app after unit change
  ansible.builtin.systemd_service:
    name: example-app.service
    daemon_reload: true
    state: restarted
```

Ví dụ này phù hợp khi **định nghĩa unit** thay đổi. Nếu chỉ file cấu hình của ứng dụng thay đổi, `daemon_reload` thường không cần thiết; handler nên tập trung vào restart hoặc reload dịch vụ tùy ứng dụng.

## 9. Hoàn thiện playbook và kiểm tra dịch vụ đã sẵn sàng

**`deploy.yml`** dưới đây gọi role demo rồi kiểm tra HTTP trên từng host:

```yaml
---
- name: Triển khai dịch vụ demo bằng systemd
  hosts: web
  become: true
  gather_facts: true

  roles:
    - role: demo_webapp

  post_tasks:
    - name: Chờ HTTP endpoint hoạt động
      ansible.builtin.uri:
        url: "http://127.0.0.1:{{ demo_webapp_port }}/"
        status_code: 200
        return_content: false
      register: demo_webapp_health
      retries: 8
      delay: 2
      until: demo_webapp_health.status == 200
```

Vì role được khai báo tĩnh trong `roles:`, defaults của role có thể được sử dụng trong cùng play theo cơ chế biến role thông thường. Nếu dự án chủ động thay đổi phạm vi công khai của role vars/defaults, hãy đưa cổng kiểm tra vào hợp đồng biến play hoặc một vị trí công khai phù hợp.

**Vì sao dùng `post_tasks`?** Ansible xử lý handler đã notify tại các điểm đồng bộ trong play, bao gồm sau giai đoạn `roles`/`tasks` trước `post_tasks`. Như vậy, HTTP probe ở `post_tasks` được thực hiện **sau khi handler restart của role hoàn tất** trong luồng bình thường.

Chạy từ thư mục `deployment-demo/` trên VM lab:

```bash
ansible-playbook -i inventory.ini deploy.yml --syntax-check
ansible-playbook -i inventory.ini deploy.yml --check --diff
ansible-playbook -i inventory.ini deploy.yml --ask-become-pass
```

Lệnh thứ ba là **triển khai thật**, tạo user/group, cài package, ghi file vào `/srv` và `/etc/systemd/system` và quản lý systemd trên host đích. Chỉ chạy khi đó là máy lab do bạn được phép thay đổi. Tùy cấu hình sudo, `--ask-become-pass` có thể cần hoặc không.

> Trong `--check`, những tài nguyên chưa tồn tại (user, thư mục, unit) có thể khiến các task sau không chạy hết như chạy thật. HTTP health check cũng có thể thất bại nếu dịch vụ chưa được cài. Vì vậy, với bài lab này, hãy kiểm tra cú pháp trước, chạy thử trên VM riêng và đánh giá kết quả từ từng task; check mode không thay thế kiểm thử tích hợp.

Sau khi role chạy thật, trạng thái dự kiến là:

- Unit `demo-webapp.service` tồn tại ở `/etc/systemd/system`.
- Dịch vụ đang chạy, được enable và chỉ lắng nghe trên loopback cổng `8088`.
- Truy cập `http://127.0.0.1:8088/` từ chính host trả về HTTP 200.
- Chạy lại playbook với cùng dữ liệu không gây restart do unit không thay đổi.

### Phân biệt đã chạy và đã sẵn sàng

`state: started` cho biết systemd đã xử lý yêu cầu khởi động và báo trạng thái tương ứng. Nó **không phải phép thử nghiệp vụ** rằng ứng dụng đã sẵn sàng phục vụ traffic. Một tiến trình có thể ở trạng thái active nhưng endpoint chưa sẵn sàng, không kết nối được database hoặc khởi tạo chưa hoàn tất.

Vì vậy, sau khi xử lý handler, nên có phép thử readiness phù hợp: HTTP status, TCP port, truy vấn API hoặc lệnh kiểm tra ứng dụng. Ví dụ `uri` ở trên chạy **tại host đích** theo mặc định và kiểm tra loopback cục bộ; một health check từ load balancer hoặc từ mạng của người dùng có thể cho kết quả khác.

## 10. Kiểm tra trạng thái và log khi có sự cố

Trên host sử dụng systemd, các lệnh chỉ đọc thường hữu ích:

```bash
systemctl status demo-webapp.service
systemctl is-active demo-webapp.service
systemctl is-enabled demo-webapp.service
systemctl cat demo-webapp.service
systemctl show demo-webapp.service -p MainPID -p ActiveState -p SubState
journalctl -u demo-webapp.service -n 100 --no-pager
```

Các lệnh trả lời những câu hỏi khác nhau:

| Công cụ | Mục đích |
| --- | --- |
| `systemctl status` | Trạng thái tổng quan, PID, lỗi gần nhất |
| `systemctl is-active` | Unit đang active hay không |
| `systemctl is-enabled` | Unit có được bật theo cơ chế startup không |
| `systemctl cat` | Nội dung unit và drop-in đang được systemd tham chiếu |
| `systemctl show` | Trạng thái dạng thuộc tính phục vụ chẩn đoán/scripting |
| `journalctl -u` | Log ghi nhận theo unit |

Nếu thay unit mà service vẫn chạy lệnh cũ, kiểm tra systemd đã được `daemon-reload` và dịch vụ đã restart hay chưa. Nếu service không start được, kiểm tra executable, quyền user/group, `WorkingDirectory`, đường dẫn file cấu hình và cổng đã bị chiếm.

### Kiểm tra trạng thái qua Ansible

Có thể dùng module đọc thông tin dịch vụ:

```yaml
- name: Thu thập thông tin các dịch vụ
  ansible.builtin.service_facts:

- name: Kiểm tra service demo đang chạy
  ansible.builtin.assert:
    that:
      - "'demo-webapp.service' in ansible_facts.services"
      - "ansible_facts.services['demo-webapp.service'].state == 'running'"
    fail_msg: "demo-webapp.service chưa ở trạng thái running"
```

Dữ liệu trả về của `service_facts` còn tùy hệ thống init và trạng thái unit. Nếu role cần kiểm chứng ứng dụng **thật sự đáp ứng request**, tiếp tục dùng HTTP/readiness probe như mục 9.

### Thay unit: có thể kiểm tra cấu trúc trước

Với systemd có công cụ `systemd-analyze`, có thể xem xét kiểm tra unit sau khi đặt file:

```bash
systemd-analyze verify /etc/systemd/system/demo-webapp.service
```

Lệnh này giúp phát hiện một số lỗi cú pháp, tùy chọn không được hỗ trợ hoặc dependency chưa hợp lệ. Nó không xác thực ứng dụng bên trong có chạy thành công hay không. Khi dùng `template` với tùy chọn `validate` cho unit, cần cân nhắc công cụ kiểm tra có chấp nhận file tạm ở vị trí bất kỳ hay không.

## 11. Hiểu rõ điểm chạy handler và `flush_handlers`

Một play Ansible có thể chứa `pre_tasks`, `roles`, `tasks` và `post_tasks`. Các handler được thực thi ở những **điểm xử lý** nhất định, trong đó thường có:

1. Sau `pre_tasks`.
2. Sau nhóm `roles` và `tasks`.
3. Sau `post_tasks`.

Nếu cần bảo đảm các handler đang chờ đã hoàn thành **ngay tại một vị trí giữa luồng task**, dùng:

```yaml
- name: Áp dụng ngay các handler đang chờ
  ansible.builtin.meta: flush_handlers

- name: Kiểm tra dịch vụ sau các thay đổi
  ansible.builtin.uri:
    url: http://127.0.0.1:8088/
    status_code: 200
```

**Quan trọng:** `flush_handlers` xử lý **tất cả handler đã được notify và đang chờ tại thời điểm đó**, không chỉ handler của một role cụ thể. Trong playbook có nhiều role, quyết định flush giữa các giai đoạn phải được phối hợp để tránh restart các dịch vụ khác sớm hơn dự kiến.

Nếu không cần kiểm tra ngay trong cùng giai đoạn, đặt health check ở `post_tasks` như ví dụ giúp trình tự dễ hiểu hơn.

### Khi một host thất bại giữa play

Theo mặc định, nếu host thất bại tại một task sau khi handler được notify nhưng trước khi handler chạy, việc xử lý handler trên host đó có thể bị bỏ qua. Một play có thể khai báo:

```yaml
- name: Triển khai với handler cưỡng bức sau lỗi task
  hosts: web
  become: true
  force_handlers: true

  roles:
    - role: demo_webapp
```

`force_handlers: true` yêu cầu Ansible cố gắng chạy các handler đã được thông báo ngay cả khi host có task thất bại, miễn nó còn có thể thực thi được. Chỉ bật sau khi đánh giá kịch bản lỗi: restart một dịch vụ với file cấu hình chưa hoàn chỉnh cũng có thể làm tình hình xấu hơn. Với service quan trọng, tốt hơn là thiết kế task cập nhật file nguyên tử, kiểm tra cấu hình trước khi thay và chuẩn bị rollback.

## 12. Triển khai nhiều máy và giảm gián đoạn

Khi cùng role được áp dụng lên nhiều host, handler hoạt động theo từng host. Host có thay đổi unit mới được notify; host không đổi thì không bị restart vì cùng playbook được chạy.

Giả sử nhóm `web` có ba máy đặt sau load balancer. Không nên restart tất cả đồng thời nếu ứng dụng đang phục vụ người dùng. Ansible hỗ trợ triển khai từng đợt:

```yaml
---
- name: Triển khai tuần tự một máy mỗi đợt
  hosts: web
  become: true
  serial: 1

  roles:
    - role: demo_webapp

  post_tasks:
    - name: Kiểm tra endpoint trên host vừa cập nhật
      ansible.builtin.uri:
        url: "http://127.0.0.1:{{ demo_webapp_port }}/"
        status_code: 200
      register: probe_result
      retries: 8
      delay: 2
      until: probe_result.status == 200
```

`serial: 1` giới hạn số host đang xử lý trong mỗi batch. Kết hợp với readiness probe, Ansible có thể dừng trước khi tiếp tục sang host tiếp theo khi một batch gặp lỗi.

Đây vẫn **chưa đủ để khẳng định triển khai không gián đoạn**. Muốn bảo vệ người dùng trong production, còn phải tích hợp load balancer/drain connection, health checks bên ngoài, chiến lược giữ đủ số instance phục vụ, khả năng tương thích giữa phiên bản ứng dụng và quá trình quản lý dữ liệu.

Nếu có môi trường dev, staging, production, nên giữ role/playbook dùng chung và tách các giá trị như `demo_webapp_port`, tài nguyên, đường dẫn build, endpoint trong `group_vars`/`host_vars` của inventory từng môi trường.

**Với bí mật của ứng dụng**, ưu tiên Ansible Vault hoặc secret manager tương ứng. Không đặt token/mật khẩu vào `Description`, `ExecStart` có thể hiển thị hoặc template unit công khai chỉ để tiện truyền tham số. Khi phải đưa bí mật vào cấu hình, quản lý quyền file, masking log và chu kỳ xoay khóa; không dùng `--diff` cho task có thể lộ secret.

## 13. Phân biệt systemd system service và user service

Ví dụ chính tạo một **system service** dưới `/etc/systemd/system`. Đây là loại dịch vụ được quản lý bởi systemd manager ở cấp hệ thống; task thường cần `become: true` để ghi file và quản lý unit.

systemd còn có **user service**, thường đặt tại `~/.config/systemd/user/`, chạy dưới manager của một user. Ansible có thể thao tác bằng:

```yaml
- name: Quản lý unit thuộc user manager
  ansible.builtin.systemd_service:
    name: example-user-app.service
    scope: user
    state: started
```

Đoạn này **không phải playbook độc lập chạy được trên mọi host**. Để quản lý user service đúng cách, cần có manager/session của user, các biến runtime như `XDG_RUNTIME_DIR` trong ngữ cảnh phù hợp, unit file ở đúng vị trí, và có thể cần cấu hình lingering nếu muốn user service chạy sau khi logout. Đừng trộn `scope: user` với ví dụ system service mà không xác định rõ tài khoản và session.

## 14. Các lỗi phổ biến và cách xử lý

| Biểu hiện | Nguyên nhân có thể | Cách kiểm tra/khắc phục |
| --- | --- | --- |
| Báo `Unit ... not found` | File unit chưa ở đúng chỗ hoặc systemd chưa đọc lại | Kiểm tra `/etc/systemd/system`, `systemctl cat`, `daemon_reload` |
| File unit mới nhưng tiến trình chạy tham số cũ | Chỉ `daemon-reload` mà chưa restart service | Notify handler và xác nhận restart tại điểm phù hợp |
| Service không start được | `ExecStart` sai, thiếu executable, user không đủ quyền, thư mục không tồn tại | `systemctl status` và `journalctl -u` |
| Service active nhưng website không đáp ứng | Chưa sẵn sàng, bind sai IP/port, lỗi dependency | Probe bằng `uri`, kiểm tra socket và ứng dụng |
| Run lại playbook khiến mọi host restart | Dùng `state: restarted` trực tiếp trong task luôn chạy | Dời restart vào handler có `notify` |
| Thay đổi cấu hình nhưng handler không chạy | Task không báo changed, tên `notify` sai hoặc task bị skip | Xem kết quả task và tên handler / `listen` |
| Handler không chạy sau lỗi giữa play | Host đã failed trước lúc flush | Xem thứ tự task, khả năng xử lý lỗi và cân nhắc `force_handlers` |
| `reload` thất bại | Unit hoặc ứng dụng không hỗ trợ cơ chế reload | Kiểm tra `ExecReload` và tài liệu ứng dụng; chọn restart nếu cần |
| `enabled` đúng nhưng dịch vụ đang dừng | Enable chỉ liên quan boot, không bảo đảm active | Thêm `state: started` và readiness probe |
| Check mode có kết quả khác chạy thật | Module chỉ mô phỏng thay đổi; file và service mới chưa tồn tại | Kiểm tra syntax rồi chạy trên VM/staging có quyền |
| Host dùng init khác systemd | Module systemd không phù hợp nền tảng | Kiểm tra init thực tế; dùng module `service` nếu cần tính di động |
| Dịch vụ không thể ghi file khi bị hardening | Quyền filesystem hoặc tùy chọn `ProtectSystem`, `ReadWritePaths` | Phân tích quyền, path và các sandbox directive của unit |

Một cách chẩn đoán có hệ thống là hỏi lần lượt: **unit có tồn tại không → systemd có nhận định nghĩa mới không → service có đang chạy không → journal có lỗi không → endpoint đã sẵn sàng chưa?** Cách này tránh nhầm giữa lỗi file unit, lỗi thực thi và lỗi ứng dụng.

## 15. Các bước kiểm tra trước khi chạy production

Khi thay đổi dịch vụ thật, cần xác nhận các điểm sau trước khi mở rộng phạm vi:

1. **Inventory và host:** chạy `--list-hosts`, kiểm tra nhóm sẽ chịu tác động, dùng `--limit` khi cần.
2. **Quyền thực thi:** xác minh user SSH, `become` và quyền thao tác `/etc/systemd/system`.
3. **Phiên bản, binary, unit:** bảo đảm đường dẫn `ExecStart` đúng, runtime đã được cài, unit phù hợp bản phân phối và phiên bản systemd.
4. **Tính idempotent:** xác nhận chạy lại playbook không khiến service restart khi cấu hình không đổi.
5. **Tách config và secret:** dùng template với biến rõ ràng; bảo vệ Vault/secret store và tránh log/diff bí mật.
6. **Thời điểm restart:** chỉ notify handler với file thật sự yêu cầu reload/restart, đảm bảo handler được flush trước health check.
7. **Giới hạn blast radius:** thử staging, sử dụng `serial`/`--limit`, phối hợp load balancer nếu có traffic.
8. **Hậu kiểm và rollback:** xác nhận health từ góc nhìn người dùng, lưu artifact/config phiên bản trước và có kế hoạch khôi phục.

Ví dụ các lệnh tiền kiểm trên inventory thật:

```bash
ansible-playbook -i inventories/staging/hosts.yml deploy.yml --list-hosts
ansible-playbook -i inventories/staging/hosts.yml deploy.yml --syntax-check
ansible-playbook -i inventories/staging/hosts.yml deploy.yml --check --diff
ansible-playbook -i inventories/staging/hosts.yml deploy.yml --limit stg-web-01
```

Lệnh cuối **chạy thật** trên host `stg-web-01` nếu các điều kiện triển khai đã được đáp ứng. Với môi trường production, thay inventory và giới hạn host theo quy trình triển khai được duyệt; không mặc định có thể rollback chỉ bằng cách chạy phiên bản role cũ nếu thay đổi đã tác động đến dữ liệu hoặc schema.

## 16. Bài tập thực hành

**Bài 1 — Trạng thái và enable.** Trên VM lab có systemd, dùng `ansible.builtin.systemd_service` để bảo đảm `demo-webapp.service` có `enabled: true` và `state: started`. Dùng `systemctl is-active` và `is-enabled` xác nhận hai thuộc tính.

**Bài 2 — Quan sát handler.** Chạy playbook hai lần với cùng tham số. So sánh kết quả task template và handler; giải thích vì sao lần thứ hai không cần restart nếu file unit không đổi.

**Bài 3 — Đổi cổng qua biến.** Truyền `demo_webapp_port: 8090` từ inventory lab. Quan sát template unit báo changed, task daemon-reload chạy và handler restart được thông báo. Kiểm tra HTTP ở cổng mới sau handler.

**Bài 4 — Nội dung tĩnh không cần restart.** Đổi `demo_webapp_title` và chạy lại. Kiểm tra trang được cập nhật và unit không đổi, nên handler restart không được gọi chỉ vì HTML đổi.

**Bài 5 — So sánh reload và restart.** Viết một unit thử nghiệm có hỗ trợ reload đúng cách; thay config qua template và gắn handler reload. Giải thích vì sao một unit không có cơ chế reload phù hợp không thể chỉ đổi `state: restarted` thành `state: reloaded`.

**Bài 6 — Hậu kiểm có điều kiện.** Thêm `uri` với `retries`, `delay` và `until`. Mô phỏng service chưa sẵn sàng trong vài giây; kiểm tra Ansible xử lý retry như thế nào.

**Bài 7 — Triển khai nhiều host.** Với các VM lab thuộc nhóm `web`, cấu hình `serial: 1` rồi thử thay biến cấu hình. Quan sát host được xử lý theo từng batch và handler chỉ chạy ở host có thay đổi.

### Câu hỏi tự đánh giá

1. `enabled: true` khác `state: started` như thế nào?
2. Vì sao cần `daemon_reload` sau khi thay `.service`, và tại sao thao tác này không thay cho restart ứng dụng?
3. Điều kiện nào khiến task `template` gửi notification tới handler?
4. Nếu ba task đều notify một handler trước cùng một điểm flush, handler thường chạy mấy lần trên mỗi host?
5. Tại sao `state: restarted` đặt trong task bình thường dễ tạo downtime không cần thiết?
6. Khi nào dùng `state: reloaded` thay cho `restarted`?
7. Vì sao HTTP readiness check nên diễn ra sau khi các handler liên quan đã chạy?
8. `Restart=on-failure` của unit và handler restart của Ansible khác nhau ở mục tiêu gì?

## Ghi nhớ

- **systemd** quản lý vòng đời tiến trình; **Ansible** khai báo unit, trạng thái dịch vụ và thứ tự thay đổi trên nhiều host.
- **`enabled: true`** bảo đảm autostart, còn **`state: started`** bảo đảm dịch vụ chạy tại thời điểm triển khai.
- **`daemon_reload`** nạp lại định nghĩa unit; **restart/reload** áp dụng thay đổi lên tiến trình theo cơ chế ứng dụng hỗ trợ.
- **`notify` và handlers** giúp chỉ restart khi tác vụ liên quan thực sự thay đổi, giảm gián đoạn và giữ playbook idempotent.
- **Health check, log journal, inventory, check mode và triển khai từng đợt** giúp vận hành dịch vụ một cách nhất quán, dễ chẩn đoán và an toàn hơn.
