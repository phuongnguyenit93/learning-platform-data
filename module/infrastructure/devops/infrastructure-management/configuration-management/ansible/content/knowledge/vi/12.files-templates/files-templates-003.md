# Sinh cấu hình theo host bằng `ansible.builtin.template` và Jinja2

## 1. Bài toán: một mẫu cấu hình cho nhiều máy

Giả sử nhóm vận hành quản lý hai máy web, `web01` và `web02`. Chúng cùng chạy Nginx, cùng có cấu trúc file cấu hình, nhưng phải lắng nghe cổng hoặc tên miền khác nhau. Nếu sao chép thủ công từng bản cấu hình, việc cập nhật về sau dễ sinh sai lệch: một máy bị quên sửa, một máy giữ tham số cũ hoặc sai quyền file.

**Ansible template** giải quyết bài toán bằng cách giữ **một mẫu nguồn (template)** và cung cấp **bộ biến riêng cho mỗi host**. Khi thực thi, Ansible kết hợp template với biến của host được chọn để tạo nội dung cuối cùng, rồi chuyển file đến managed node.

Trong module học Ansible, kỹ thuật này kết nối nhiều mảng kiến thức:

- **Inventory, `group_vars` và `host_vars`:** xác định máy nào cần nhận cấu hình nào.
- **Kết nối và phân quyền:** dùng SSH/connection plugin, tài khoản phù hợp và `become` nếu ghi vào thư mục hệ thống.
- **Playbook và module:** triển khai file bằng `ansible.builtin.template`, kiểm soát trạng thái file và gọi handler khi thay đổi.
- **Biến Jinja2:** nội suy giá trị, điều kiện, vòng lặp, filter và kiểm tra biến bắt buộc.
- **Roles/collections, Vault, kiểm tra trước thay đổi:** tổ chức mẫu dùng lại, bảo vệ bí mật, dùng `--check --diff` và hậu kiểm trên nhiều máy.

> **Nguyên tắc:** Mẫu mô tả cấu trúc chung; inventory/vars mô tả điểm khác nhau giữa các host. Không tạo nhiều bản sao file cấu hình chỉ vì khác một vài tham số.

## 2. Phân biệt `template` và `copy`

Hai module thường dùng khi quản lý file:

| Nhu cầu | Lựa chọn thường phù hợp | Lý do |
|---|---|---|
| Chuyển một file tĩnh giống hệt đến các máy | `ansible.builtin.copy` | Không cần xử lý cú pháp Jinja2 trong file nguồn |
| Tạo cấu hình với tên host, cổng, domain khác nhau | `ansible.builtin.template` | Kết xuất nội dung dựa trên biến của mỗi host |
| Bảo đảm đường dẫn/thư mục, owner, group và mode | `ansible.builtin.file` | Quản lý thuộc tính filesystem, không phải kết xuất nội dung |
| Thay vài dòng trong một file đang được quản lý bên ngoài | Cân nhắc `lineinfile` / `blockinfile` nếu thích hợp | Sửa phần được kiểm soát thay vì sở hữu toàn bộ file |

`template` phù hợp khi đội vận hành **sở hữu cấu hình đầu ra** và muốn Ansible duy trì nó như một đơn vị. Nếu một phần mềm khác cũng chỉnh cùng file, quản lý cả file bằng template có thể ghi đè thay đổi từ phần mềm đó. Cần xác định rõ **nguồn sự thật (source of truth)** trước khi chọn module.

Về luồng xử lý:

~~~mermaid
flowchart LR
    A["Inventory<br/>group_vars / host_vars"] --> R["Ansible control node<br/>kết xuất Jinja2"]
    B["templates/nginx.conf.j2<br/>mẫu chung"] --> R
    R -->|"SSH / connection plugin"| H1["web01<br/>nginx.conf riêng"]
    R -->|"SSH / connection plugin"| H2["web02<br/>nginx.conf riêng"]
    H1 --> V["Kiểm tra cấu hình<br/>và hậu kiểm dịch vụ"]
    H2 --> V
~~~

`src` của `ansible.builtin.template` thông thường là đường dẫn **trên control node** (tương đối với playbook hoặc vai trò role theo quy tắc tìm kiếm của Ansible). `dest` là đường dẫn **trên managed node**. Jinja2 được kết xuất ở phía control node với ngữ cảnh biến của host đang được xử lý, rồi nội dung kết quả được quản lý ở máy đích.

## 3. Cấu trúc thư mục mẫu

Để dễ học, sử dụng một project Ansible nhỏ:

~~~text
ansible-demo/
├── inventory.ini
├── group_vars/
│   └── web.yml
├── host_vars/
│   ├── web01.example.internal.yml
│   └── web02.example.internal.yml
├── templates/
│   └── nginx.conf.j2
└── deploy-nginx.yml
~~~

Các đường dẫn và tên miền dưới đây chỉ là ví dụ. Khi thực hành cần tạo các file minh họa trong project của bạn và sử dụng máy đã được cấp phép quản trị. Các IP thuộc dải dành cho tài liệu, không phải hạ tầng production thực tế.

Inventory `inventory.ini`:

~~~ini
[web]
web01.example.internal ansible_host=192.0.2.11
web02.example.internal ansible_host=192.0.2.12

[web:vars]
ansible_user=deploy
~~~

`web01.example.internal` và `web02.example.internal` là **inventory hostname**. Biến `ansible_host` cung cấp IP/địa chỉ dùng để kết nối. Không mặc định chúng là cùng một giá trị.

### 3.1. Giá trị chung trong `group_vars`

Tệp `group_vars/web.yml`:

~~~yaml
---
web_listen_port: 8080
web_environment: staging
web_server_name: default.example.internal
~~~

Đây là cấu hình chung cho nhóm `web`. Giá trị `web_server_name` chỉ là mặc định minh họa; khi triển khai thực tế, nếu domain phải được chỉ định chính xác cho từng host, nên kiểm tra và yêu cầu khai báo rõ ràng thay vì cho phép fallback không phù hợp.

### 3.2. Ghi đè theo `host_vars`

Tệp `host_vars/web01.example.internal.yml`:

~~~yaml
---
web_listen_port: 8081
web_server_name: web01.example.internal
~~~

Tệp `host_vars/web02.example.internal.yml`:

~~~yaml
---
web_listen_port: 8082
web_server_name: web02.example.internal
~~~

Khi Ansible giải quyết biến cho một host, host vars thường ghi đè group vars cùng tên theo quy tắc variable precedence. Do đó, với ví dụ này:

| Biến | `web01.example.internal` | `web02.example.internal` |
|---|---|---|
| `web_listen_port` | `8081` | `8082` |
| `web_server_name` | `web01.example.internal` | `web02.example.internal` |
| `web_environment` | `staging` | `staging` |

Tệp `host_vars` phải được đặt ở vị trí mà Ansible nạp và có tên khớp **inventory hostname**, không phải mặc định khớp địa chỉ `ansible_host`. Nếu host thuộc nhiều nhóm có biến trùng tên, hoặc có `--extra-vars`, giá trị cuối có thể khác ví dụ. Kiểm tra kỹ nguồn biến và các override dùng trong lệnh chạy.

## 4. Viết template Jinja2 cho cấu hình Nginx

Tệp `templates/nginx.conf.j2`:

~~~jinja2
# Managed by Ansible. Do not edit this file directly.
worker_processes auto;

events {
    worker_connections 1024;
}

http {
    server {
        listen {{ web_listen_port }};
        server_name {{ web_server_name }};

        location = /health {
            default_type text/plain;
            return 200 "ok";
        }
    }
}
~~~

Ký hiệu `{{ variable }}` yêu cầu Jinja2 nội suy giá trị của biến vào vị trí đó. Khi được áp dụng cho hai host, cùng một file `.j2` tạo nội dung khác nhau.

Ví dụ phần khác nhau trên `web01`:

~~~nginx
server {
    listen 8081;
    server_name web01.example.internal;
    location = /health {
        default_type text/plain;
        return 200 "ok";
    }
}
~~~

Trên `web02`:

~~~nginx
server {
    listen 8082;
    server_name web02.example.internal;
    location = /health {
        default_type text/plain;
        return 200 "ok";
    }
}
~~~

Hai đoạn trên chỉ trích **khối `server`** để minh họa; file kết xuất hoàn chỉnh vẫn có `worker_processes`, `events` và `http` theo mẫu. Việc các host có nội dung khác nhau đến từ **giá trị biến** chứ không phải Ansible tự sửa template gốc.

### Ba loại cú pháp Jinja2 cần nhận biết

| Cú pháp | Vai trò | Ví dụ |
|---|---|---|
| `{{ ... }}` | In giá trị/biểu thức ra nội dung file | `{{ web_listen_port }}` |
| `{% ... %}` | Điều khiển luồng khi kết xuất | `{% if enable_metrics %}`, `{% for item in items %}` |
| `{# ... #}` | Comment chỉ dành cho template, không xuất hiện trong file kết quả | `{# Chú thích cho người viết role #}` |

Khác với `when` trong task (viết biểu thức trực tiếp), template văn bản dùng `{{ }}` để **in ra nội dung**. Đây là hai ngữ cảnh Jinja2 khác nhau, không nên hoán đổi cú pháp.

## 5. Viết playbook triển khai template an toàn

Một playbook mẫu `deploy-nginx.yml`:

~~~yaml
---
- name: Sinh cấu hình Nginx theo từng máy web
  hosts: web
  gather_facts: false
  become: true

  pre_tasks:
    - name: Kiểm tra các biến quan trọng đã được định nghĩa
      ansible.builtin.assert:
        that:
          - web_listen_port is defined
          - web_server_name is defined
        fail_msg: "Thiếu web_listen_port hoặc web_server_name"

    - name: Kiểm tra kiểu dữ liệu và giá trị đầu vào
      ansible.builtin.assert:
        that:
          - web_listen_port is integer
          - web_listen_port >= 1024
          - web_listen_port <= 65535
          - web_server_name is string
          - web_server_name is match('^[A-Za-z0-9.-]+$')
        fail_msg: "Cổng hoặc server_name không hợp lệ"

  tasks:
    - name: Cài Nginx trên Ubuntu hoặc Debian đã được cấp quyền
      ansible.builtin.apt:
        name: nginx
        state: present

    - name: Kết xuất và cài đặt cấu hình Nginx
      ansible.builtin.template:
        src: templates/nginx.conf.j2
        dest: /etc/nginx/nginx.conf
        owner: root
        group: root
        mode: "0644"
        backup: true
        validate: "/usr/sbin/nginx -t -c %s"
      notify: Reload Nginx

    - name: Chạy các handler đang chờ trước bước hậu kiểm
      ansible.builtin.meta: flush_handlers

    - name: Xác minh HTTP trên chính managed node
      ansible.builtin.uri:
        url: "http://127.0.0.1:{{ web_listen_port }}/health"
        status_code: 200
        return_content: true
      register: health_result
      changed_when: false
      become: false
      retries: 5
      delay: 2
      until:
        - health_result.status | default(0) == 200
        - health_result.content | default('') == 'ok'

  handlers:
    - name: Reload Nginx
      ansible.builtin.service:
        name: nginx
        state: reloaded
~~~

**Giả định rõ của ví dụ:** Máy đích chạy Ubuntu/Debian và có APT, Nginx tại `/usr/sbin/nginx`, hệ thống dịch vụ hỗ trợ `service` và tài khoản SSH được cấp `sudo` cần thiết. Nếu hệ điều hành khác, package/service name hoặc đường dẫn Nginx khác, phải điều chỉnh. Máy cũng cần môi trường Python phù hợp cho các module sử dụng.

Các bước của playbook:

1. **Kiểm tra đầu vào:** dùng `assert` để tránh đưa cổng hoặc tên server chưa hợp lệ vào tệp cấu hình.
2. **Đảm bảo package có mặt:** nếu chưa có Nginx, module `apt` cài đặt nó. Không giả định mọi OS sử dụng APT.
3. **Kết xuất template:** module `template` tạo nội dung với biến **của từng host**.
4. **Kiểm tra trước khi thay thế file:** `validate` chạy công cụ kiểm tra cấu hình trên tệp tạm.
5. **Chỉ reload khi file thay đổi:** `notify` đánh thức handler khi kết quả task là `changed`.
6. **Xác minh sau reload:** `meta: flush_handlers` thực thi handler đang chờ trước khi `uri` kiểm tra endpoint HTTP.

Biểu thức kiểm tra `web_server_name is match(...)` là **một allowlist đơn giản** để ngăn khoảng trắng và ký tự điều khiển trong ví dụ. Nó không thay thế quy trình xác thực tên miền chuẩn, cấp chứng chỉ, DNS hay các ràng buộc nghiệp vụ khác. Các giá trị như `web_listen_port` và `web_server_name` cần đến từ nguồn cấu hình đã được xét duyệt.

### Chú ý về handler và hậu kiểm

Handler thông thường chạy ở các điểm xử lý handler của Ansible (thường ở cuối phần task hoặc cuối play); nếu kiểm tra ngay sau task template mà không flush, dịch vụ có thể **chưa reload cấu hình mới**. Ví dụ gọi `flush_handlers` rõ ràng nhằm tránh hậu kiểm dựa trên trạng thái trước reload.

Handler `Reload Nginx` được kích hoạt khi task template báo `changed=true`, chẳng hạn vì nội dung hoặc metadata của file cần thay đổi. Nếu file đã giống trạng thái mong muốn, task thường báo `ok` và không gọi reload thừa. Tuy nhiên, điều đó không chứng minh dịch vụ sẽ hoạt động mãi: cần kết hợp giám sát sức khỏe ứng dụng sau triển khai.

## 6. Hiểu kỹ các tham số của `ansible.builtin.template`

| Tham số | Vai trò | Lưu ý |
|---|---|---|
| `src` | File template trên control node | Ví dụ `templates/nginx.conf.j2` |
| `dest` | File kết quả trên managed node | Ví dụ `/etc/nginx/nginx.conf` |
| `owner`, `group` | Chủ sở hữu và nhóm của file đích | Cần quyền phù hợp để đặt giá trị |
| `mode` | Quyền truy cập file đích | Nên viết dạng chuỗi như `"0644"`; không để quyền quá rộng |
| `backup` | Tạo bản sao lưu file cũ khi có thay đổi | Có thể lưu nội dung nhạy cảm; cần chính sách lưu trữ |
| `validate` | Lệnh kiểm tra file tạm trước khi đặt vào `dest` | Cần placeholder `%s`, không dùng shell pipeline |
| `force` | Kiểm soát hành vi ghi đè file đích theo module | Chỉ đổi khi hiểu lý do và hậu quả |
| `newline_sequence` | Kiểu xuống dòng trong file kết xuất | Hữu ích khi hệ thống đích yêu cầu CRLF/LF cụ thể |
| `block_start_string` / `variable_start_string` | Cấu hình delimiter Jinja2 trong trường hợp cần | Chỉ đổi khi template có cú pháp xung đột |

Chỉ định `mode` dưới dạng chuỗi đặc biệt quan trọng với các quyền có số 0 đầu. Nếu viết `mode: 644` mà không có dấu nháy, YAML có thể hiểu là số thập phân và kết quả quyền không như mong muốn. Với dữ liệu bí mật như cấu hình chứa token, nên chọn mode hạn chế hơn (chẳng hạn `"0600"`) và cân nhắc cả ownership, backup, log và xử lý diff.

### Vì sao `validate` quan trọng?

Ví dụ:

~~~yaml
validate: "/usr/sbin/nginx -t -c %s"
~~~

Với `template`, Ansible có thể ghi nội dung mới vào một file tạm và thay `%s` bằng đường dẫn file tạm đó để **chạy kiểm tra trước khi thay thế file chính**. Nếu validation thất bại, task không nên áp cấu hình lỗi vào đường dẫn đích.

Đây là kiểm tra cú pháp/ngữ nghĩa mà **công cụ validation** hỗ trợ, không phải bảo đảm tuyệt đối rằng dịch vụ sẽ reload thành công hoặc ứng dụng hoạt động đúng. Nếu file kết quả là **fragment** của một cấu hình lớn, lệnh validation cần biết cách kiểm tra fragment trong bối cảnh đầy đủ. Chẳng hạn, `nginx -t -c %s` phù hợp với **file cấu hình Nginx hoàn chỉnh** của ví dụ, không tự nhiên phù hợp với một file chỉ chứa `server { ... }` trong thư mục `conf.d`.

`validate` không chạy qua shell để diễn giải pipe/redirect như một lệnh `shell` thông thường; hãy dùng trực tiếp executable và tham số. Với quy trình kiểm tra phức tạp, tạo script kiểm tra được quản lý và chỉ định executable đó, sau khi đã xác minh quyền và nội dung script.

### Vì sao cần `backup`?

`backup: true` cho phép giữ một bản cũ của file được thay thế, hữu ích khi điều tra thay đổi hoặc rollback theo quy trình. Tuy nhiên:

- Bản backup có thể vẫn nằm trên máy đích và tốn dung lượng theo thời gian.
- Nếu file chứa password/token, bản backup cũng có thể chứa **secret cũ**.
- Có backup file không có nghĩa là rollback ứng dụng hoặc database sẽ an toàn; mọi thay đổi liên quan cần kế hoạch riêng.

Do đó, `backup` phải phù hợp với chính sách dữ liệu và quy trình vận hành, không nên bật mặc định cho mọi file nhạy cảm.

## 7. Dùng điều kiện và vòng lặp Jinja2 trong template

Ngoài nội suy đơn giản, template có thể tạo nội dung tùy theo biến hoặc danh sách.

Ví dụ `templates/app.conf.j2` có tính chất minh họa:

~~~jinja2
# Managed by Ansible
[application]
name = {{ app_name }}
node = {{ inventory_hostname }}
port = {{ app_port }}
debug = {{ 'true' if (app_debug | default(false) | bool) else 'false' }}

{% if monitoring_enabled | default(false) | bool %}
[monitoring]
enabled = true
endpoint = {{ monitoring_endpoint }}
{% endif %}

{% for cidr in allowed_cidrs | default([]) | sort %}
[allow_{{ loop.index }}]
cidr = {{ cidr }}
{% endfor %}
~~~

Tệp `app.conf.j2` giả định ứng dụng đọc được định dạng INI này, có các key và section phù hợp. Với dữ liệu nguồn đã xác thực:

~~~yaml
app_name: catalog
app_port: 9090
app_debug: false
monitoring_enabled: true
monitoring_endpoint: http://127.0.0.1:9100/metrics
allowed_cidrs:
  - 192.0.2.0/24
  - 198.51.100.0/24
~~~

Nội dung kết xuất có các phần tương ứng với biến, còn `{% if %}` và `{% for %}` không xuất hiện trong file đích. Filter `sort` giúp thứ tự các phần tử ổn định giữa các lần chạy nếu đầu vào không có thứ tự bảo đảm.

**Đừng lạm dụng template để thực hiện tính toán phức tạp.** Điều kiện kinh doanh, chuẩn hóa danh sách, xác thực kiểu dữ liệu hoặc giá trị bắt buộc nên được giải quyết trước bằng biến cấu hình, tasks kiểm tra hoặc filters thích hợp. Template sẽ dễ kiểm thử hơn nếu chủ yếu lo **định dạng đầu ra**.

### Biến bắt buộc và biến tùy chọn

Một số quy tắc:

~~~jinja2
{{ app_port | default(8080) }}
{{ app_domain | mandatory }}
{{ app_debug | default(false) | bool }}
~~~

- `default(8080)` phù hợp khi chưa khai báo cổng thì dùng cổng 8080 là một chính sách hợp lệ.
- `mandatory` thích hợp với đầu vào bắt buộc, nhưng **không tự xác nhận** chuỗi rỗng, null, kiểu dữ liệu hoặc domain có đúng hay không.
- Với cờ `app_debug: false`, `default(false)` bảo toàn giá trị tường minh. Tránh `default(true, true)` nếu nó có thể ghi đè false/0/rỗng ngoài ý muốn.

Ví dụ trên không phải lời khuyên đặt default cho mọi biến; phải quyết định rõ **undefined**, `null` và giá trị rỗng có ý nghĩa gì với ứng dụng. Nếu thiếu dữ liệu quan trọng, nên dừng playbook sớm bằng `ansible.builtin.assert` thay vì tự sinh cấu hình có placeholder.

## 8. Khác biệt giữa `inventory_hostname`, `ansible_host` và facts

Khi sinh cấu hình theo host, hãy chọn đúng loại danh tính/địa chỉ:

| Biến | Nguồn | Khi nào dùng |
|---|---|---|
| `inventory_hostname` | Tên host trong inventory | Nhãn định danh logic, đặt tên node |
| `ansible_host` | Biến kết nối được khai báo trong inventory hoặc cấu hình | Địa chỉ Ansible dùng để kết nối; có thể là IP quản trị |
| `ansible_facts['hostname']` | Dữ liệu thu thập trên managed node | Hostname thực tế mà OS báo |
| `ansible_facts['default_ipv4']['address']` | Facts mạng nếu được thu thập và có route phù hợp | Địa chỉ mạng được nhận diện theo thông tin hệ thống |
| `hostvars[...]` | Ngữ cảnh biến của host khác trong inventory | Tham chiếu dữ liệu host khác, cần biết nguồn và độ mới |

Một số máy có IP quản trị riêng với IP phục vụ ứng dụng. Do đó, đưa `ansible_host` vào cấu hình `listen` hoặc upstream có thể sai ý nghĩa. Chọn một biến nghiệp vụ riêng, ví dụ `web_bind_address` hoặc `backend_service_address`, nếu đó là thông tin mà ứng dụng cần.

Ví dụ template yêu cầu địa chỉ bind:

~~~jinja2
listen {{ web_bind_address }}:{{ web_listen_port }};
~~~

Muốn dùng dữ liệu hệ điều hành, playbook phải bảo đảm facts được thu thập:

~~~yaml
- name: Xác minh facts cần dùng trong template
  ansible.builtin.assert:
    that:
      - "'default_ipv4' in (ansible_facts | default({}))"
      - "'address' in (ansible_facts['default_ipv4'] | default({}))"
    fail_msg: "Thiếu IPv4 fact phù hợp; kiểm tra gather_facts và cấu hình mạng"
~~~

Nếu `gather_facts: false`, những facts này có thể không tồn tại hoặc còn từ cache cũ. Nếu dùng `gather_facts: true`, một host không có default IPv4 vẫn có thể thiếu khóa. Đặc biệt với tác vụ thay đổi mạng hoặc dùng cache, cần thu thập lại thông tin đủ mới trước khi quyết định.

### Cần dữ liệu từ host khác?

Ví dụ `hostvars['db01.example.internal']` có thể chứa các biến inventory cho máy DB. Nhưng **OS/network facts** của DB không bảo đảm đã có nếu playbook chỉ chạy trên nhóm web. Nếu chỉ cần endpoint dịch vụ DB, thường tốt hơn là khai báo một biến như `db_endpoint` hoặc dùng service discovery, thay vì phụ thuộc vào một fact của host khác có thể chưa được gather.

## 9. Dữ liệu cấu trúc: an toàn khi sinh JSON/YAML

Khi template tạo ra JSON, YAML hoặc một ngôn ngữ cấu hình có quy tắc escape riêng, **không nên nối chuỗi một cách tùy tiện**.

Ví dụ template JSON:

~~~jinja2
{
  "node": {{ inventory_hostname | to_json }},
  "port": {{ web_listen_port | to_json }},
  "debug": {{ (web_debug | default(false) | bool) | to_json }}
}
~~~

Filter `to_json` kết xuất giá trị với cách quote/escape phù hợp JSON, giúp tránh lỗi nếu chuỗi có ký tự đặc biệt. Với YAML, có thể dùng `to_nice_yaml` hoặc filter phù hợp để tuần tự hóa cấu trúc dữ liệu, thay vì tự ghép indentation cho đối tượng lồng nhau.

Các filter này **chỉ bảo đảm cách biểu diễn dữ liệu**, không tự kiểm tra schema, miền giá trị hay ngữ nghĩa ứng dụng. Ví dụ cổng JSON vẫn cần là số nguyên hợp lệ, và một địa chỉ mạng vẫn phải thuộc phạm vi chấp nhận.

Với cấu hình Nginx, shell hoặc INI, **escape của JSON không mặc nhiên thích hợp**. Filter `quote` được thiết kế cho ngữ cảnh trích dẫn shell, không phải “bộ lọc chống mọi loại injection”. Hãy dùng ràng buộc đầu vào phù hợp với cú pháp đích và validation thực sự của công cụ.

### Khoảng trắng, thứ tự và newline

Jinja2 tạo văn bản, nên khoảng trắng và dấu xuống dòng cũng là nội dung. Một số parser chấp nhận whitespace tự do; một số định dạng như YAML hoặc Python lại nhạy với indentation.

Các yếu tố cần kiểm soát:

- `trim_blocks` và `lstrip_blocks` nếu cần điều chỉnh whitespace của template theo cách module hỗ trợ.
- Các dấu `-{% ... %}`/`{% ... -%}` hoặc cú pháp trim Jinja2 khi cần tránh dòng trống thừa; sử dụng cẩn thận để không vô tình nối các dòng cấu hình.
- Thứ tự phần tử: khi sinh file từ collection, cố gắng bảo đảm thứ tự ổn định để không tạo diff không cần thiết.
- `newline_sequence` và encoding nếu dịch vụ đọc file yêu cầu chuẩn xuống dòng/encoding cụ thể.

Nên xem **nội dung file kết xuất** ở cả hai host mẫu, không chỉ nhìn template gốc.

## 10. Bảo vệ secrets và tránh rò rỉ qua diff, backup

Template có thể chứa thông tin như password DB, token, private key hoặc khóa API. Đây là nhóm dữ liệu cần quy trình riêng.

Ví dụ một task chứa cấu hình bí mật:

~~~yaml
- name: Sinh file credentials chỉ dành cho dịch vụ
  ansible.builtin.template:
    src: templates/credentials.ini.j2
    dest: /etc/myapp/credentials.ini
    owner: root
    group: root
    mode: "0600"
    backup: false
  no_log: true
  become: true
~~~

Đây là minh họa cú pháp; `credentials.ini.j2` phải do người quản trị tạo và chứa các trường ứng dụng thật sự cần. Bí mật nên được lấy từ **Ansible Vault hoặc secret manager phù hợp**, với phân quyền rõ ràng cho người/máy có quyền giải mã.

Các điểm quan trọng:

1. **`no_log: true` giảm rủi ro hiện secret trong output của task**, nhưng không bảo vệ secret khỏi mọi nơi khác: file đích, các bản backup trước đó, nhật ký ứng dụng hay người có quyền root vẫn cần được quản lý.
2. **`--diff` có thể hiển thị nội dung cấu hình** nếu không có kiểm soát phù hợp. Với file chứa secret, cần chính sách ghi log và cách chạy check/diff riêng.
3. **`backup: true` có thể giữ lại secret cũ** trong file backup trên managed node. Đừng mặc định bật backup cho file chứa mật khẩu.
4. Template có thể được kết xuất ở control node, nên quyền truy cập máy điều khiển, bộ nhớ, workspace và đầu ra công cụ cũng quan trọng.
5. Không lưu secret thật trực tiếp trong file `group_vars`/`host_vars` dạng plaintext trong Git. Vault mã hóa dữ liệu khi lưu, nhưng không thay thế vòng đời khóa và cơ chế cấp quyền.

Nếu template lấy dữ liệu không đáng tin cậy từ API, biến pipeline hoặc nguồn bên ngoài, phải kiểm tra giá trị trước khi nhúng vào ngôn ngữ cấu hình. Mặc định Jinja2 trong `ansible.builtin.template` dành cho cấu hình văn bản, **không phải cơ chế HTML auto-escape** hoặc công cụ chống injection cho mọi định dạng.

## 11. Xem trước, triển khai canary và xác minh thực tế

Một trình tự vận hành thường dùng:

1. **Xác nhận phạm vi:** inventory, group, host vars và `--limit` có đúng mục tiêu không?
2. **Xác nhận biến:** tên server, cổng, trạng thái feature flag và các biến bắt buộc có giá trị hợp lệ không?
3. **Kiểm tra cú pháp playbook:** chạy `--syntax-check`, hiểu rằng bước này không render đầy đủ mọi template theo host.
4. **Xem thay đổi dự kiến:** dùng `--check --diff` trên một host được phép, đọc cả nội dung được kết xuất và metadata.
5. **Triển khai thử:** áp dụng trên canary; kiểm tra việc validate, handler reload và endpoint.
6. **Mở rộng có kiểm soát:** sau khi canary đạt tiêu chí, cập nhật các host còn lại và kiểm tra trạng thái hệ thống.

Lệnh minh họa:

~~~bash
# Xem đúng những host trong đợt triển khai
ansible-playbook -i inventory.ini deploy-nginx.yml \
  --limit 'web01.example.internal' --list-hosts

# Kiểm tra cú pháp ở mức playbook
ansible-playbook -i inventory.ini deploy-nginx.yml \
  --syntax-check

# Đánh giá thay đổi dự kiến trên máy canary
ansible-playbook -i inventory.ini deploy-nginx.yml \
  --limit 'web01.example.internal' --check --diff

# Chạy thật sau khi được phép
ansible-playbook -i inventory.ini deploy-nginx.yml \
  --limit 'web01.example.internal'
~~~

`--check` mô phỏng thay đổi trong giới hạn module; không bảo đảm tất cả tác vụ hoặc ứng dụng sẽ hoạt động giống run thật. Ví dụ, nếu package Nginx chưa được cài, check mode có thể **dự đoán** cài package mà không có binary `nginx` để chạy `validate`, khiến dự đoán/validation không giống một lần chạy thật sau khi package đã cài. Cần phân biệt lỗi do giới hạn mô phỏng với lỗi thật của cấu hình.

Sau khi triển khai:

~~~bash
# Chạy từ control node, không tự động bảo đảm HTTP được truy cập từ bên ngoài
ansible -i inventory.ini 'web' \
  --limit 'web01.example.internal' \
  -m ansible.builtin.command \
  -a '/usr/sbin/nginx -t'
~~~

Lệnh trên có thể cần quyền đọc các file cấu hình và file log liên quan; thêm `-b` nếu chính sách vận hành yêu cầu và tài khoản được phép. Kết quả kiểm tra cú pháp không thay thế kiểm tra trạng thái dịch vụ và HTTP trên đường truy cập thật của người dùng.

### Ý nghĩa `PLAY RECAP`

Một lần chạy có thể báo:

~~~text
PLAY RECAP ************************************************************
web01.example.internal : ok=7 changed=2 unreachable=0 failed=0 skipped=0 rescued=0 ignored=0
~~~

Đây chỉ là **ví dụ minh họa**. `changed=2` không có nghĩa có hai host hay hai file đã được cập nhật; nó đếm kết quả task mà Ansible báo thay đổi. `failed=0` không chứng minh cấu hình đã thỏa mãn mọi yêu cầu nghiệp vụ. Bước hậu kiểm `uri`, điều kiện trạng thái ứng dụng và giám sát sau triển khai vẫn cần thiết.

Khi chạy lại với cùng biến và nội dung template, task `template` thường báo `ok` nếu file đích đã khớp về nội dung và thuộc tính được quản lý. Đó là một biểu hiện **idempotence**. Nếu mọi lần chạy đều `changed` dù không đổi yêu cầu, hãy kiểm tra biến có giá trị không ổn định, thứ tự danh sách, dấu xuống dòng hoặc những nội dung được sinh từ thời gian/ngẫu nhiên.

## 12. Những lỗi thường gặp

| Dấu hiệu | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| `Could not find or access ...` với `src` | Sai đường dẫn template, vai trò role hoặc cách Ansible tìm file trên controller | Kiểm tra vị trí `templates/` và đường dẫn `src` |
| Template lỗi `'variable' is undefined` | Biến chưa được khai báo hoặc sai tên | Kiểm tra group_vars/host_vars, dùng `assert`/`mandatory` |
| Hai host nhận cùng nội dung ngoài ý muốn | Host vars không nạp, cấu hình chung bị ghi đè bởi `-e`/nguồn khác | Xem inventory hostname và biến có hiệu lực |
| File đích có owner/mode sai | Thiếu quyền `become`, `mode` sai kiểu hoặc cấu hình bị chồng | Đặt owner/group/mode rõ, kiểm tra quyền |
| Nginx không nhận cấu hình | File sinh sai cú pháp hoặc `server_name`/`listen` không hợp lệ | Dùng `validate`, kiểm tra Nginx thật và hồi phục theo quy trình |
| File thay đổi nhưng ứng dụng dùng cấu hình cũ | Handler chưa được gọi, chưa flush hoặc reload thất bại | Kiểm tra `notify`, handler và hậu kiểm sau reload |
| Template luôn báo `changed` | Dữ liệu thay đổi mỗi lượt, thứ tự không ổn định, whitespace/dấu xuống dòng biến động | Tránh đưa timestamp ngẫu nhiên, chuẩn hóa đầu vào và xem diff |
| `--check` không cho kết quả giống run thật | Module hoặc công cụ validation cần tài nguyên được tạo khi chạy thật | Hiểu giới hạn check mode, thử canary thật theo quy trình |
| `--diff`/backup làm lộ secret | Nội dung file nhạy cảm bị in ra log hoặc lưu trong bản sao | Dùng `no_log`, quyền file, Vault và chính sách backup/log phù hợp |
| Template dùng `ansible_facts[...]` nhưng thiếu dữ liệu | Tắt gather, facts thiếu/cũ hoặc máy không có fact đó | Thu thập/kiểm tra facts cần thiết trước khi render |
| Endpoint vẫn lỗi dù `validate` báo OK | Kiểm tra cú pháp thành công nhưng service chưa reload hoặc ứng dụng phía sau lỗi | Hậu kiểm HTTP, service, phụ thuộc và đường truy cập thật |

### Template trong role

Khi tổ chức lại thành role, có thể đặt template ở `roles/web_server/templates/nginx.conf.j2` và task ở `roles/web_server/tasks/main.yml`:

~~~yaml
- name: Kết xuất cấu hình Nginx từ role
  ansible.builtin.template:
    src: nginx.conf.j2
    dest: /etc/nginx/nginx.conf
    owner: root
    group: root
    mode: "0644"
    validate: "/usr/sbin/nginx -t -c %s"
  notify: Reload Nginx
~~~

Trong role, đường dẫn `src: nginx.conf.j2` thường được tìm trong thư mục `templates/` của role theo cơ chế tìm kiếm của Ansible. Các giá trị mặc định có thể đặt trong `roles/web_server/defaults/main.yml` để người dùng role ghi đè theo inventory. Nếu role có handler, handler phải tồn tại và được nạp để tên trong `notify` khớp.

## 13. Bài tập thực hành và tự kiểm tra

### Bài tập A — Dự đoán nội dung theo host

Cho template:

~~~jinja2
[server]
name = {{ inventory_hostname }}
port = {{ app_port }}
environment = {{ app_environment | default('development') }}
~~~

Inventory có hai host; `group_vars/web.yml` khai báo:

~~~yaml
app_port: 8080
app_environment: staging
~~~

`host_vars/web02.example.internal.yml` ghi đè:

~~~yaml
app_port: 8082
~~~

**Câu hỏi:** Hai host `web01.example.internal` và `web02.example.internal` nhận nội dung khác nhau ở đâu?

**Gợi ý:** `name` là inventory hostname tương ứng. `port` của `web01` là 8080, của `web02` là 8082. `environment` trên cả hai là staging do nhóm đã cung cấp biến, nên `default('development')` không được dùng.

### Bài tập B — Chọn cách quản lý file

Với từng mục tiêu, chọn một phương án và giải thích:

1. Chép file chứng chỉ CA công khai giống hệt đến 30 máy.
2. Tạo `nginx.conf` dùng `listen` và `server_name` riêng cho từng host.
3. Bảo đảm thư mục `/opt/catalog` có mode `0755`.
4. Bảo vệ file chứa API token, chỉ user root được đọc.
5. Nginx phải được reload khi nội dung cấu hình thực sự thay đổi.

**Gợi ý:** (1) `copy`; (2) `template`; (3) `file`; (4) template kết hợp nguồn bí mật được bảo vệ, mode `0600`, `no_log` và chính sách backup; (5) `template` với `notify` đến handler reload, kèm validation và hậu kiểm.

### Bài tập C — Tìm vấn đề trong playbook

~~~yaml
- name: Sinh file cấu hình ứng dụng
  ansible.builtin.template:
    src: templates/app.conf.j2
    dest: /etc/myapp/app.conf
    mode: 644
  notify: Reload myapp
~~~

**Câu hỏi:** Có những điểm nào nên kiểm tra trước khi áp dụng production?

**Gợi ý:** `mode: 644` không được quote theo cách khuyến nghị; cần xác minh owner/group, quyền nâng cấp, biến bắt buộc, nội dung đã được kiểm tra bởi công cụ ứng dụng nếu có, handler `Reload myapp` tồn tại và có hậu kiểm. Nếu cấu hình chứa secret, `mode "0644"` cũng có thể quá rộng; cần chính sách bảo mật riêng.

### Câu hỏi tổng hợp

1. `src` và `dest` của `ansible.builtin.template` nằm ở máy nào?
2. Vì sao `inventory_hostname` có thể khác `ansible_host` và hostname do OS báo?
3. Vì sao `validate: "/usr/sbin/nginx -t -c %s"` không phù hợp với mọi fragment Nginx?
4. Tại sao phải gọi `meta: flush_handlers` trước hậu kiểm trong ví dụ có handler?
5. Có thể kết luận file chứa secret an toàn chỉ vì task dùng `no_log` không? Vì sao?
6. Nếu `--check --diff` không báo lỗi, điều đó đã chứng minh run thật và ứng dụng sẽ hoạt động đúng chưa?

**Gợi ý trả lời:** (1) `src` trên control node, `dest` trên managed node. (2) Chúng có nguồn và chức năng khác nhau: định danh inventory, địa chỉ kết nối, thông tin OS. (3) Lệnh yêu cầu một config hoàn chỉnh; fragment có thể cần ngữ cảnh bao quanh. (4) Để áp reload trước khi gọi endpoint. (5) Không; quyền file, backup, logs, secret source và người có quyền truy cập vẫn quan trọng. (6) Chưa; check mode có giới hạn và phải hậu kiểm sau run thật.

**Ghi nhớ:** Dùng **một template chung với biến đúng cho từng host**, kiểm tra đầu vào trước khi kết xuất, quản lý owner/group/mode rõ ràng, validate cấu hình, chỉ reload khi có thay đổi và hậu kiểm trên đúng máy được chọn. Đây là cách biến template Jinja2 thành quy trình quản lý cấu hình có thể lặp lại và kiểm soát được bằng Ansible.
