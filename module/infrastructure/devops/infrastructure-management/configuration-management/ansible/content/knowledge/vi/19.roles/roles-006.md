# Quản lý phạm vi biến và tùy chọn `public` theo phiên bản

## 1. Vì sao cần kiểm soát phạm vi biến của role?

Trong lộ trình `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`, Ansible được dùng để tự động hóa cấu hình hạ tầng qua inventory, kết nối đến máy đích, playbook, module, biến và biểu thức Jinja2. Khi hệ thống lớn lên, ta đóng gói tác vụ thành **roles** để áp dụng cùng quy trình cho nhiều máy. Vấn đề xuất hiện khi một role định nghĩa biến trùng tên với play hoặc role khác: cấu hình có thể bị ghi đè, thay đổi theo thứ tự nạp role, hoặc hoạt động khác sau khi nâng cấp `ansible-core`.

Ví dụ, hai roles `web_server` và `reverse_proxy` đều đặt biến `listen_port`. Nếu giá trị trong `vars/main.yml` của một role được đưa ra phạm vi play, tác vụ ở nơi khác có thể đọc giá trị ngoài dự kiến. Việc tách biến theo phạm vi, chọn cách nạp role và hiểu tùy chọn `public` giúp playbook dễ dự đoán, tái sử dụng và kiểm tra trước khi triển khai lên nhiều máy.

Sau bài này, bạn có thể:

- Phân biệt biến mặc định của role, biến nội bộ, biến truyền vào role và biến thuộc play/host.
- Giải thích cách `roles:`, `ansible.builtin.import_role` và `ansible.builtin.include_role` công bố biến, kể cả khác biệt **thời điểm** biến bắt đầu khả dụng.
- Chọn `public: true` hoặc `public: false` đúng với phiên bản `ansible-core`, đồng thời kiểm tra ảnh hưởng của `private_role_vars`.
- Thiết kế giao diện biến rõ ràng giữa các roles, phát hiện xung đột biến và xác minh thay đổi bằng `--syntax-check`, `--check`, `--diff`.

## 2. Biến trong role nằm ở đâu?

Một role minh họa có cấu trúc:

```text
roles/
└── demo_scope/
    ├── defaults/
    │   └── main.yml
    ├── vars/
    │   └── main.yml
    └── tasks/
        └── main.yml
```

`roles/demo_scope/defaults/main.yml`:

```yaml
---
demo_http_port: 8080
demo_server_name: demo.internal
```

`roles/demo_scope/vars/main.yml`:

```yaml
---
demo_config_path: /etc/demo-web/app.conf
```

`roles/demo_scope/tasks/main.yml`:

```yaml
---
- name: Hiển thị cấu hình mà role đang dùng
  ansible.builtin.debug:
    msg: >-
      Server={{ demo_server_name }},
      port={{ demo_http_port }},
      config={{ demo_config_path }}
```

Trong role trên:

| Nguồn biến | Ý nghĩa | Cách sử dụng nên ưu tiên |
| --- | --- | --- |
| `defaults/main.yml` | Giá trị mặc định của role, có độ ưu tiên thấp | Đặt các tham số để inventory, play hoặc lời gọi role dễ ghi đè, như cổng dịch vụ |
| `vars/main.yml` | Biến của role có độ ưu tiên cao hơn phần lớn biến inventory/play | Đặt giá trị ít thay đổi và mang tính triển khai nội bộ; tránh đặt tham số cần được tùy chỉnh thường xuyên |
| `vars:` tại play hoặc lời gọi role | Giá trị do nơi sử dụng role cung cấp | Truyền đầu vào có chủ đích, ví dụ `demo_http_port: 9090` |
| `group_vars/`, `host_vars/`, inventory | Biến gắn với nhóm máy hoặc máy cụ thể | Chứa cấu hình khác nhau giữa môi trường, cụm máy và host |
| `register`, `set_fact` | Giá trị được tạo khi thực thi tác vụ, gắn với host | Dùng cho kết quả thực thi; **không** coi đây là biến được cách ly bởi `public: false` |

**Hai câu hỏi khác nhau cần được tách biệt:**

1. *Role có đọc được biến không?* Các tác vụ bên trong `demo_scope` đọc được `demo_http_port` và `demo_config_path` của chính role, kể cả khi role được nạp với `public: false`.
2. *Tác vụ bên ngoài role có đọc được các biến đó không?* Điều này phụ thuộc cách gọi role, `public`, cấu hình Ansible, phiên bản và các nguồn biến khác trong play.

`public` điều khiển **việc công bố biến từ `defaults/` và `vars/` của role ra phạm vi play**. Nó không tạo một sandbox và cũng không thay đổi thứ tự ưu tiên biến của Ansible.

## 3. Ba cách gọi role và thời điểm công bố biến

| Cách gọi | Cách tải role | Thời điểm có thể công bố `defaults/` và `vars/` ra play | Hành vi mặc định cần nhớ |
| --- | --- | --- | --- |
| `roles:` ở cấp play | Tĩnh, xử lý khi phân tích playbook | Ngay khi phân tích playbook nếu cấu hình cho phép công bố | Chịu ảnh hưởng của `DEFAULT_PRIVATE_ROLE_VARS`; thứ tự chạy của role đứng trước phần `tasks:` |
| `ansible.builtin.import_role` | Tĩnh, được mở rộng khi phân tích playbook | Khi phân tích playbook; có thể thấy **trước cả vị trí câu lệnh import** | Từ `ansible-core 2.17` có thể đặt `public`; mặc định phụ thuộc `DEFAULT_PRIVATE_ROLE_VARS` |
| `ansible.builtin.include_role` | Động, được nạp khi đến tác vụ | **Sau khi** tác vụ include thực sự chạy, nếu `public: true` | `public: false` theo mặc định; chỉ các tác vụ phía sau mới hưởng biến vừa được công bố |

Điểm dễ nhầm: **thứ tự thực thi không đồng nghĩa thời điểm biến được nạp**. Với `import_role`, các tác vụ role vẫn chạy tại vị trí import, nhưng biến công bố của role có thể được nhìn thấy từ những tác vụ xuất hiện trước import trong cùng play. Với `include_role`, chỉ khi tác vụ include chạy thì biến được công bố mới xuất hiện ở các tác vụ sau.

### Các mốc phiên bản cần ghi nhớ

| Phiên bản | Thay đổi quan trọng | Hệ quả khi bảo trì |
| --- | --- | --- |
| Ansible 2.7 | `include_role` có tùy chọn `public`, mặc định `false` | Có thể công bố `defaults/` và `vars/` cho những tác vụ phía sau một lời gọi động |
| Trước `ansible-core 2.15` | `vars:` truyền trực tiếp cho một mục trong danh sách `roles:` có thể bị đưa vào phạm vi play, kể cả trước và sau role, tùy cấu hình | Playbook cũ có thể vô tình dựa vào biến truyền cho role như một biến dùng chung |
| Từ `ansible-core 2.15` | `vars:` của từng mục `roles:` không còn tự rò rỉ ra play theo cách cũ | Khi nâng cấp, các tác vụ bên ngoài role không nên phụ thuộc vào tham số chỉ truyền cho role đó |
| Từ `ansible-core 2.17` | `import_role` bổ sung tùy chọn `public`; mặc định theo `DEFAULT_PRIVATE_ROLE_VARS` | Có thể đặt `public: true/false` ngay tại mỗi lần import, độc lập với cấu hình mặc định |

**Lưu ý:** Mốc 2.15 nói về **`vars:` gắn với một mục `roles:`**, không có nghĩa tất cả giá trị trong `defaults/main.yml` và `vars/main.yml` đều trở thành riêng tư. Đó là hai cơ chế khác nhau. Ở phiên bản cũ hơn 2.17, không thêm `public` vào `import_role` vì tham số này chưa được hỗ trợ; hãy dùng cấu hình `private_role_vars` hoặc thay đổi cách tổ chức biến sau khi kiểm tra phiên bản.

## 4. Thí nghiệm 1: `include_role` với `public: false` và `public: true`

Giữ nguyên role `demo_scope` ở mục 2. Tạo playbook thử nghiệm `probe_include.yml`:

```yaml
---
- name: Quan sát phạm vi biến khi include động
  hosts: localhost
  gather_facts: false

  tasks:
    - name: Trước khi include
      ansible.builtin.debug:
        msg: "{{ demo_config_path | default('CHUA_CO') }}"

    - name: Nạp role nhưng không công bố biến role
      ansible.builtin.include_role:
        name: demo_scope
        public: false

    - name: Sau include riêng tư
      ansible.builtin.debug:
        msg: "{{ demo_config_path | default('CHUA_CO') }}"

    - name: Nạp role và công bố biến
      ansible.builtin.include_role:
        name: demo_scope
        public: true

    - name: Sau include công khai
      ansible.builtin.debug:
        msg: "{{ demo_config_path | default('CHUA_CO') }}"
```

Chạy trên máy điều khiển đã cài Ansible (không cần SSH đến máy khác):

```bash
ansible-playbook -i 'localhost,' -c local probe_include.yml
```

**Kết quả kỳ vọng** khi không có nguồn nào khác định nghĩa `demo_config_path`:

| Tác vụ `debug` | Nội dung nhận được | Giải thích |
| --- | --- | --- |
| Trước include | `CHUA_CO` | Role chưa được nạp động |
| Sau `public: false` | `CHUA_CO` | Role vẫn dùng được biến bên trong nhưng không công bố ra play |
| Sau `public: true` | `/etc/demo-web/app.conf` | Biến từ `vars/main.yml` được công bố kể từ lúc include chạy |

Nếu bỏ `public` khỏi `include_role`, mặc định của tham số này là `false`. Nếu thêm `when: false` làm tác vụ include bị bỏ qua, `public: true` cũng không khiến biến xuất hiện: role chưa thực sự được include.

Thí nghiệm cố ý dùng bộ lọc Jinja2 `default('CHUA_CO')` để quan sát biến chưa xác định mà không làm playbook thất bại với lỗi “undefined variable”.

## 5. Thí nghiệm 2: `import_role` công bố biến từ lúc phân tích playbook

Trên **`ansible-core 2.17` trở lên**, tạo `probe_import.yml`:

```yaml
---
- name: Quan sát phạm vi biến của import tĩnh
  hosts: localhost
  gather_facts: false

  tasks:
    - name: Đọc biến trước vị trí import
      ansible.builtin.debug:
        msg: "{{ demo_config_path | default('CHUA_CO') }}"

    - name: Import role, công bố biến ra play
      ansible.builtin.import_role:
        name: demo_scope
        public: true

    - name: Đọc biến sau vị trí import
      ansible.builtin.debug:
        msg: "{{ demo_config_path | default('CHUA_CO') }}"
```

Chạy:

```bash
ansible-playbook -i 'localhost,' -c local probe_import.yml
```

Khi role được công bố và không có biến trùng tên từ nơi khác, **cả tác vụ trước và sau import** đều đọc được `/etc/demo-web/app.conf`. Role được nạp tĩnh ở bước phân tích playbook, dù các task trong role vẫn chạy tại vị trí import. Đây là khác biệt về phạm vi rất quan trọng so với `include_role`.

Đổi `public: true` thành `public: false` rồi chạy lại trong một play độc lập: hai tác vụ `debug` sẽ nhận `CHUA_CO`, còn task bên trong role vẫn đọc được `demo_config_path`. Không nên đặt hai lần import có giá trị `public` khác nhau trong cùng một play để kiểm tra phạm vi: một import công khai có thể làm biến hiện diện trong toàn play và che khuất kết quả của import riêng tư.

### `roles:` ở cấp play thì sao?

```yaml
---
- name: Gọi role ở cấp play
  hosts: localhost
  gather_facts: false
  pre_tasks:
    - name: Có thể quan sát biến của role tĩnh
      ansible.builtin.debug:
        msg: "{{ demo_config_path | default('CHUA_CO') }}"
  roles:
    - demo_scope
  tasks:
    - name: Tác vụ sau role
      ansible.builtin.debug:
        msg: "{{ demo_http_port }}"
```

Với `private_role_vars = false` (mặc định của cấu hình Ansible hiện đại), các biến từ `defaults/` và `vars/` của role tĩnh thường được công bố ngay ở giai đoạn phân tích playbook, nên `pre_tasks` có thể nhìn thấy chúng. Nếu bật `private_role_vars = true`, không được dựa vào việc biến của role tự xuất hiện bên ngoài.

## 6. Cấu hình `DEFAULT_PRIVATE_ROLE_VARS` và quan hệ với `public`

Ansible có tùy chọn cấu hình `DEFAULT_PRIVATE_ROLE_VARS`, được khai báo trong `ansible.cfg` dưới tên `private_role_vars`:

```ini
[defaults]
private_role_vars = True
```

Cũng có thể dùng biến môi trường `ANSIBLE_PRIVATE_ROLE_VARS`. Mặc định của thiết lập này là `False`. Khi đặt `True`, bạn yêu cầu Ansible hạn chế việc các roles tĩnh đưa biến của chúng ra play. Từ `ansible-core 2.17`, tham số `public` của `import_role` cho phép ghi đè hành vi mặc định tại từng lần import. Với `include_role`, hãy chỉ rõ `public` khi muốn thay đổi mặc định `false`.

Các lệnh kiểm tra thiết lập đang có hiệu lực:

```bash
ansible --version
ansible-config dump | grep DEFAULT_PRIVATE_ROLE_VARS
ansible-config dump --only-changed
```

`ansible --version` xác nhận phiên bản `ansible-core` và vị trí tệp cấu hình được sử dụng. `ansible-config dump` giúp kiểm tra giá trị thực tế, thay vì chỉ nhìn vào một bản `ansible.cfg` có thể không được nạp. Đối với môi trường nhiều máy, cần thống nhất phiên bản và cấu hình trên các máy điều khiển Ansible hoặc trong execution environment của pipeline.

| Tình huống | Cách diễn giải đúng |
| --- | --- |
| `include_role` không ghi `public` | Biến `defaults/vars` của role không được công bố ra play theo mặc định |
| `include_role: {name: demo_scope, public: true}` | Biến có thể dùng ở các tác vụ phía sau **sau khi include chạy** |
| `import_role` trên `ansible-core >= 2.17` với `public: false` | Giữ `defaults/vars` trong phạm vi role, không công bố qua lần import đó |
| `import_role` trên `ansible-core >= 2.17` với `public: true` | Công bố biến khi phân tích playbook, kể cả đối với tác vụ ở phía trước |
| `import_role` không ghi `public` | Theo `DEFAULT_PRIVATE_ROLE_VARS`; không giả định giống `include_role` |
| `roles:` ở cấp play | Cơ chế tĩnh; chịu ảnh hưởng của `DEFAULT_PRIVATE_ROLE_VARS` và quy tắc riêng của `vars:` theo phiên bản |

**Phạm vi và độ ưu tiên là hai trục độc lập.** `public: true` quyết định liệu một biến role có được nhìn thấy ngoài role hay không; khi có nhiều giá trị cùng tên, quy tắc variable precedence vẫn quyết định giá trị cuối cùng được sử dụng. Giá trị trong `defaults/` có ưu tiên thấp, còn giá trị trong `vars/` của role có ưu tiên cao hơn nhiều biến ở inventory và play. Chẳng hạn, nếu `demo_http_port` chỉ nằm trong `defaults/main.yml`, bạn có thể cấu hình lại bằng `host_vars`. Nếu đặt cùng tên trong `vars/main.yml`, tùy chỉnh từ `host_vars` thường không thể ghi đè giá trị đó.

## 7. Tránh phụ thuộc ngầm giữa các roles

Giả sử playbook cấu hình ứng dụng và health check trên cùng tập máy. Cách dễ gây lỗi là để role `configure_healthcheck` ngầm đọc biến `app_http_port` do role `deploy_app` tình cờ công bố. Khi đổi từ `import_role` sang `include_role` (mặc định `public: false`), hoặc bật `private_role_vars`, health check có thể mất biến.

Hãy đưa giá trị dùng chung vào một nguồn có chủ đích và truyền rõ cho từng role:

```yaml
---
- name: Cấu hình ứng dụng và health check nhất quán
  hosts: app_servers
  become: true
  vars:
    service_listen_port: 8443
  tasks:
    - name: Triển khai ứng dụng
      ansible.builtin.include_role:
        name: deploy_app
        public: false
      vars:
        app_http_port: "{{ service_listen_port }}"

    - name: Cấu hình kiểm tra sức khỏe
      ansible.builtin.include_role:
        name: configure_healthcheck
        public: false
      vars:
        healthcheck_port: "{{ service_listen_port }}"
```

Ở đây `service_listen_port` là **hợp đồng cấu hình tại play**, còn `app_http_port` và `healthcheck_port` là đầu vào của hai roles. Đổi cách nạp một role sẽ không làm role kia mất đầu vào. Trong dự án thực tế, có thể đặt `service_listen_port` ở `group_vars/app_servers.yml` để cấu hình theo nhóm máy trong inventory.

Nên quy ước:

- Đặt tiền tố theo role hoặc ứng dụng, ví dụ `nginx_listen_port`, `postgres_data_dir`, thay vì tên chung chung như `port` hoặc `path`.
- Đặt tham số cho người dùng role tùy chỉnh trong `defaults/main.yml`; dành `vars/main.yml` cho giá trị nội bộ ít cần thay đổi.
- Truyền các tham số cần thiết ngay tại `roles:`/`include_role`/`import_role` hoặc qua biến ở play và inventory, thay vì dựa vào biến vô tình được công bố.
- Chỉ dùng `public: true` khi có nhu cầu chia sẻ `defaults/vars` ra play một cách có chủ ý và có tài liệu về giao diện đó.

### `public: false` không cô lập mọi dữ liệu

`public` chỉ điều khiển việc công bố các biến trong `defaults/` và `vars/` của role. Ví dụ, nếu bên trong role có:

```yaml
- name: Lưu địa chỉ dịch vụ cho host
  ansible.builtin.set_fact:
    demo_service_endpoint: "{{ inventory_hostname }}:{{ demo_http_port }}"
```

thì `demo_service_endpoint` là một biến kết quả gắn với host và vẫn có thể được đọc bởi tác vụ ngoài role sau khi `set_fact` chạy, kể cả khi gọi role bằng `public: false`. Tương tự, các kết quả `register` và facts không tự động trở thành riêng tư nhờ `public`. Hãy coi chúng là dữ liệu có tác động tới phạm vi host; chọn tên đủ đặc trưng để tránh đụng nhau.

**Bảo mật:** `public: false` không phải cơ chế bảo vệ bí mật. Mật khẩu hoặc token vẫn cần Ansible Vault hay nguồn quản lý bí mật phù hợp; dùng `no_log: true` cho tác vụ có nguy cơ ghi bí mật vào log và quản lý quyền truy cập inventory, CI/CD. Không nên xem biến bị ẩn khỏi play là đã được mã hóa.

## 8. Những lỗi hay gặp khi nâng cấp Ansible

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Tác vụ sau `include_role` báo undefined variable | `include_role` mặc định `public: false`, hoặc include bị bỏ qua do `when` | Khai báo đầu vào ở play/inventory; chỉ dùng `public: true` nếu thực sự cần biến role được công bố sau include |
| Tác vụ **trước** `import_role` vẫn thấy biến của role | Import tĩnh công bố `defaults/vars` ngay lúc phân tích playbook | Đổi sang `public: false` (nếu >= 2.17), hoặc điều chỉnh `private_role_vars`; tránh phụ thuộc vào trình tự đọc biến ngầm |
| `ERROR! Invalid options for import_role: public` | Máy điều khiển dùng `ansible-core` trước 2.17 | Kiểm tra phiên bản; bỏ tham số không được hỗ trợ hoặc nâng cấp theo kế hoạch |
| Playbook sau nâng cấp 2.15 không còn đọc được biến truyền cho một mục `roles:` | Quy tắc không rò rỉ `vars:` của mục role được áp dụng từ 2.15 | Di chuyển giá trị chia sẻ thành biến play/inventory và truyền riêng cho nơi cần dùng |
| Giá trị trong inventory không ghi đè được cấu hình role | Role đặt giá trị tại `vars/main.yml`, ưu tiên cao hơn biến inventory | Đưa tham số có thể cấu hình xuống `defaults/main.yml` và kiểm tra các nguồn biến trùng tên |
| Vai trò chạy tốt khi đứng riêng nhưng sai khi ghép với role khác | Tên biến không có namespace, role tĩnh công bố biến chung | Đặt tiền tố tên biến, khai báo rõ đầu vào, cân nhắc `public: false` |

Khi chẩn đoán, nên hỏi lần lượt: **Biến được khai báo ở đâu? Role được tải tĩnh hay động? `public` và `private_role_vars` là gì? Biến được đọc trước hay sau thời điểm role chạy? Có nguồn biến nào khác cùng tên hoặc có độ ưu tiên cao hơn không?**

## 9. Bài thực hành tự kiểm tra

Làm trên thư mục chứa role `demo_scope` và các playbook ví dụ:

1. Chạy `ansible --version` và ghi lại phiên bản `ansible-core`. Chạy `ansible-config dump | grep DEFAULT_PRIVATE_ROLE_VARS` và xác định thiết lập đang dùng.
2. Chạy `probe_include.yml`. Giải thích tại sao lần gọi với `public: false` vẫn đọc được biến **trong role** nhưng tác vụ `debug` bên ngoài không thấy `demo_config_path`.
3. Nếu `ansible-core >= 2.17`, chạy `probe_import.yml` với `public: true`, sau đó đổi thành `public: false`. Kiểm tra tác vụ debug **trước vị trí import**. Giải thích tại sao kết quả có thể thay đổi dù thứ tự chạy tác vụ không đổi.
4. Đặt `demo_http_port: 9090` trong biến play, chạy lại role và so sánh với mặc định 8080. Sau đó thử di chuyển `demo_http_port` từ `defaults/main.yml` sang `vars/main.yml` để quan sát tác động của ưu tiên biến; hoàn nguyên về `defaults/` sau thí nghiệm.
5. Mở rộng ví dụ `deploy_app` và `configure_healthcheck` để đọc cùng `service_listen_port` từ inventory. Bảo đảm kết quả không phụ thuộc vào việc role khác có `public` hay không.

Các lệnh kiểm tra playbook trước khi áp dụng vào hạ tầng thật:

```bash
ansible-playbook -i 'localhost,' -c local probe_include.yml --syntax-check
ansible-playbook -i 'localhost,' -c local probe_include.yml --check --diff
ansible-playbook -i 'localhost,' -c local probe_import.yml --syntax-check
```

`--syntax-check` kiểm tra cú pháp và khả năng phân tích playbook, **không** chứng minh toàn bộ giá trị biến sẽ đúng khi chạy. `--check` mô phỏng thay đổi ở những module hỗ trợ check mode; `--diff` hiển thị khác biệt ở những module hỗ trợ diff mode. Với ví dụ chỉ dùng `debug`, bạn có thể chạy trực tiếp trên `localhost` để quan sát kết quả mà không thay đổi cấu hình máy đích. Khi áp dụng vào máy thật, kết hợp giới hạn máy bằng `--limit` và kiểm tra kết quả chạy lại để bảo đảm tính nhất quán.

**Câu hỏi tự đánh giá:**

- Tại sao `include_role.public: true` chỉ giúp tác vụ phía sau đọc biến, còn `import_role.public: true` có thể khiến cả tác vụ phía trước đọc được biến?
- Việc nâng cấp từ `ansible-core 2.14` lên `2.15` có thể tác động tới biến truyền bằng `vars:` dưới `roles:` như thế nào?
- Vì sao `public: false` không thể thay thế Vault, và vì sao `set_fact` vẫn có thể đưa dữ liệu ra ngoài role?

## 10. Ghi nhớ khi vận hành

Nên dùng biến role để cấu hình công việc **bên trong role**, dùng biến play/inventory và các tham số truyền tường minh cho hợp đồng giữa roles, đồng thời đặt `public` có chủ đích khi muốn công bố `defaults/vars`. Luôn kiểm tra phiên bản `ansible-core`: `include_role.public` có từ 2.7, `import_role.public` có từ 2.17, và quy tắc về `vars:` dưới `roles:` thay đổi từ 2.15. Đó là các điểm kiểm tra quan trọng khi nâng cấp Ansible, tái sử dụng collections/roles hoặc chạy cùng playbook ở nhiều môi trường.

### Tài liệu tham khảo chính thức

- [Ansible: Roles và cách tái sử dụng role](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_reuse_roles.html)
- [`ansible.builtin.include_role`: tùy chọn `public`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/include_role_module.html)
- [`ansible.builtin.import_role`: tùy chọn `public` từ ansible-core 2.17](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/import_role_module.html)
- [Ansible configuration: `DEFAULT_PRIVATE_ROLE_VARS`](https://docs.ansible.com/projects/ansible/latest/reference_appendices/config.html)
- [Ansible: Variable precedence và phạm vi biến](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html)
