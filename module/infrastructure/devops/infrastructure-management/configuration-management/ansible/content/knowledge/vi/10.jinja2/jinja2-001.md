# Vai trò của Jinja2 trong biểu thức và mẫu cấu hình Ansible

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao Ansible cần **Jinja2** để biến cùng một playbook thành cấu hình phù hợp cho từng host và môi trường.
- Phân biệt **biểu thức Jinja2** dùng trong giá trị biến, tham số module và điều kiện với **tệp template `.j2`** dùng để tạo nội dung tệp hoàn chỉnh.
- Đọc và sử dụng ba loại dấu phân cách `{{ ... }}`, `{% ... %}` và `{# ... #}`; áp dụng filter, test, điều kiện và vòng lặp ở mức phù hợp.
- Hiểu dữ liệu template lấy từ inventory, `group_vars`, `host_vars`, role và facts; hiểu việc render template thường xảy ra ở **control node**.
- Tạo một ví dụ có thể thực hành: cùng một template tạo cấu hình JSON khác nhau cho hai máy nhưng vẫn giữ kết quả ổn định khi chạy lại.
- Kiểm tra trước thay đổi, phát hiện lỗi biến/kiểu dữ liệu, tránh làm lộ bí mật và phân biệt kết xuất đúng cú pháp với cấu hình ứng dụng đúng ngữ nghĩa.

## 1. Vì sao Jinja2 xuất hiện trong Ansible?

Một nhóm DevOps quản lý nhiều máy chủ thường cần giống nhau về **cách cấu hình**, nhưng khác nhau ở **giá trị cấu hình**. Chẳng hạn:

| Thuộc tính | Máy `web01` | Máy `web02` |
| --- | --- | --- |
| Môi trường | `dev` | `dev` |
| Tên logic | `web01` | `web02` |
| Cổng ứng dụng | `8080` | `8080` |
| Danh sách backend | Lấy từ biến của nhóm `web` | Lấy từ cùng biến của nhóm `web` |
| Tên node hiển thị trong cấu hình | `web01` | `web02` |

Nếu tạo riêng một file cấu hình cho từng máy, nội dung sẽ bị sao chép và dễ sai lệch. Nếu ghi cứng các giá trị này trong playbook, việc đổi môi trường từ `dev` sang `production` có thể kéo theo sửa nhiều task.

**Jinja2 là công cụ kết xuất biểu thức và template** giúp Ansible lấy dữ liệu từ biến rồi tạo ra giá trị hoặc tệp cấu hình phù hợp với từng host. Phần “cách làm” nằm trong playbook, role hoặc template; phần “dữ liệu” có thể nằm trong inventory, biến theo nhóm/máy hoặc các nguồn được Ansible cung cấp.

Ví dụ đơn giản:

```jinja2
Máy đang quản lý: {{ inventory_hostname }}
```

Trên `web01`, kết quả có thể là:

```text
Máy đang quản lý: web01
```

Cùng một câu biểu thức khi áp dụng cho `web02` sẽ thành `Máy đang quản lý: web02`. `inventory_hostname` là biến đặc biệt của Ansible đại diện cho **tên host trong inventory**; nó không nhất thiết trùng DNS hoặc địa chỉ `ansible_host` dùng để kết nối.

### 1.1. Vai trò của Jinja2 trong luồng tự động hóa

```mermaid
flowchart LR
    A["Inventory và group_vars/host_vars"] --> C["Biến của host hiện tại"]
    B["Playbook / role / .j2"] --> D["Bộ kết xuất Jinja2 trên control node"]
    C --> D
    D --> E["Giá trị tham số module hoặc nội dung tệp"]
    E --> F["Module Ansible áp dụng lên managed node"]
    F --> G["Trạng thái cấu hình mong muốn"]
```

Ansible thường kết xuất Jinja2 ở **control node** trước khi truyền tham số hoặc nội dung cần thiết sang managed node. Với module `ansible.builtin.template`, file `.j2` được xử lý từ phía Ansible, sau đó nội dung kết xuất được chuyển và áp dụng trên máy đích.

Điều này quan trọng vì:

- Máy đích **không cần cài Jinja2** chỉ để nhận tệp từ module `template`. Trong mô hình Linux thông thường, các module Ansible vẫn có thể cần **Python** trên managed node.
- Một biểu thức dùng `lookup(...)` hoặc đọc biến môi trường thông qua lookup có thể chạy trên **control node**, không phải tự động đọc tệp hay biến môi trường ở managed node.
- Cùng một template được render **theo ngữ cảnh từng host**: giá trị `group_vars`, `host_vars`, facts và biến đặc biệt có thể khác nhau.

## 2. Ba dấu phân cách cơ bản của Jinja2

| Cú pháp | Vai trò | Ví dụ |
| --- | --- | --- |
| `{{ expression }}` | Đánh giá biểu thức và chèn giá trị vào kết quả | `{{ app_port }}` |
| `{% statement %}` | Câu lệnh điều khiển template như `if`, `for` | `{% if app_enabled %}` |
| `{# comment #}` | Chú thích trong template, không xuất hiện trong kết quả | `{# Chú thích của tác giả #}` |

Ví dụ:

```jinja2
{# Tạo thông tin cho từng máy #}
Node: {{ inventory_hostname }}
{% if app_enabled %}
Application: enabled
{% else %}
Application: disabled
{% endif %}
```

Nếu `app_enabled` là boolean `true` và tên host là `web01`, phần nội dung quan trọng được tạo sẽ tương đương:

```text
Node: web01
Application: enabled
```

Jinja2 còn hỗ trợ truy cập thuộc tính, khóa dictionary, toán tử và các bộ lọc. Tuy nhiên, khả năng được dùng ở một vị trí cụ thể còn phụ thuộc **ngữ cảnh Ansible**: biểu thức đặt trong `when` có quy tắc viết khác với biểu thức nằm giữa một đoạn văn bản template.

### 2.1. Truy cập dictionary và list

Giả sử có biến:

```yaml
app:
  name: edge-api
  http:
    port: 8080
  backends:
    - api01
    - api02
```

Một số biểu thức thường gặp:

```jinja2
{{ app.name }}
{{ app['http']['port'] }}
{{ app.backends[0] }}
{{ app.backends | length }}
```

Kết quả theo thứ tự là `edge-api`, `8080`, `api01` và `2`. Với khóa có tên đặc biệt, trùng tên phương thức của dictionary hoặc do dữ liệu bên ngoài cung cấp, cách truy cập `dict['key']` thường rõ ràng hơn `dict.key`.

Không nên truy cập một khóa có thể thiếu mà không có chính sách dự phòng. Nếu dữ liệu cần thiết để chạy dịch vụ, nên **báo lỗi và kiểm tra schema** thay vì im lặng thay bằng giá trị bất kỳ.

## 3. Biểu thức Jinja2 trong playbook khác gì tệp template?

Jinja2 được dùng ở hai mức thường gặp.

### 3.1. Mức biểu thức: tạo giá trị cho tham số task

Ví dụ playbook có biến:

```yaml
---
- name: Minh họa giá trị động trong task
  hosts: web
  gather_facts: false
  vars:
    deployment_environment: dev
  tasks:
    - name: Tạo thư mục theo môi trường
      ansible.builtin.file:
        path: "/srv/apps/{{ deployment_environment }}"
        state: directory
        mode: "0755"
      become: true

    - name: Hiển thị tên node
      ansible.builtin.debug:
        msg: "Đang xử lý {{ inventory_hostname }}"
```

Ở đây, `path` và `msg` là **tham số của module**, được Ansible kết xuất thành chuỗi chứa giá trị của host hiện tại. Không cần tạo file `.j2` cho một vài giá trị như thế này.

Đặt giá trị YAML bắt đầu bằng `{{ ... }}` trong dấu nháy:

```yaml
# Đúng, YAML phân tích được:
dest: "{{ app_directory }}/config.yml"
```

Nếu để nguyên biểu thức ở đầu giá trị không có dấu nháy, parser YAML có thể diễn giải các ký tự `{` như cấu trúc YAML và báo lỗi. Bên trong tên tệp hay chuỗi phức tạp, dùng dấu nháy cũng giúp người đọc nhận diện ranh giới của giá trị.

### 3.2. Mức template: tạo cả nội dung tệp cấu hình

Với file cấu hình dài, module phù hợp là `ansible.builtin.template`:

```yaml
- name: Kết xuất cấu hình ứng dụng
  ansible.builtin.template:
    src: app-config.json.j2
    dest: /etc/myapp/config.json
    owner: root
    group: root
    mode: "0644"
```

Trong ví dụ, `src` là nguồn template mà Ansible tìm trên **control node** theo quy tắc đường dẫn của playbook/role; `dest` là đường dẫn tệp được tạo trên **managed node**.

So sánh:

| Nhu cầu | Cách thường dùng |
| --- | --- |
| Giá trị đường dẫn, tên gói, thông điệp, điều kiện của task | Biểu thức Jinja2 trong playbook |
| Tệp nội dung giống nhau trên mọi host, không cần thay biến | `ansible.builtin.copy` |
| Tệp dài có giá trị khác theo host/môi trường, có `if` hoặc `for` | `ansible.builtin.template` với file `.j2` |
| Cần sinh dữ liệu cấu trúc YAML/JSON từ dictionary | Template kết hợp các filter serialize như `to_json`/`to_nice_yaml` |

Một file có đuôi `.j2` là **quy ước đặt tên** dễ hiểu, không phải bắt buộc về mặt cú pháp để module `template` hoạt động. Đặt đuôi này giúp người review nhận ra file sẽ được render trước khi chép tới máy.

## 4. Filters, tests và phép biến đổi dữ liệu

Một **filter** nhận giá trị ở bên trái dấu `|` rồi biến đổi, định dạng hoặc chọn lọc. Một **test** kiểm tra điều kiện bằng cú pháp `is` hoặc `is not`.

| Biểu thức | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `{{ app_name | upper }}` | Chuyển chuỗi thành chữ hoa | Phù hợp nhãn hiển thị, hiếm khi dùng tùy tiện cho tên dịch vụ |
| `{{ app_port | int }}` | Chuyển giá trị thành số nguyên | Cần kiểm tra miền giá trị hợp lệ, không dùng làm validate toàn diện |
| `{{ backends | length }}` | Đếm số phần tử | Đảm bảo đầu vào là list hoặc kiểu có độ dài phù hợp |
| `{{ labels | join(',') }}` | Ghép các phần tử thành một chuỗi | Thứ tự các phần tử có ý nghĩa |
| `{{ timeout | default(30) }}` | Dùng `30` khi biến chưa được định nghĩa | Không tự thay `0` hoặc `false` đã định nghĩa |
| `{{ app_enabled | bool }}` | Chuyển sang boolean theo cơ chế Ansible | Hữu ích nếu biến đến từ nguồn chuỗi, cần nguồn dữ liệu nhất quán |
| `{{ app_config | to_nice_yaml }}` | Kết xuất dữ liệu dưới dạng YAML | Chú ý quyền đọc file đích và thông tin nhạy cảm |
| `{{ app_name | to_json }}` | Serialize thành chuỗi JSON có nháy/escape hợp lệ | Thích hợp tạo JSON, hạn chế lỗi khi tên có dấu nháy |
| `app_port is defined` | Kiểm tra biến đã có giá trị được định nghĩa hay chưa | Dùng trong `when` hoặc `assert` |
| `app_enabled is boolean` | Kiểm tra kiểu dữ liệu có phải boolean | Phù hợp kiểm tra schema trước khi ghi file |

Ví dụ:

```yaml
vars:
  app_name: edge-api
  app_port: 8080
  app_enabled: true

tasks:
  - name: In thông điệp dùng filter
    ansible.builtin.debug:
      msg: "{{ app_name | upper }}:{{ app_port | int }}"

  - name: Kiểm tra cổng nằm trong khoảng hợp lệ
    ansible.builtin.assert:
      that:
        - app_port is number
        - app_port >= 1
        - app_port <= 65535
```

Đoạn trên minh họa phần `vars`/`tasks` thuộc một play; muốn chạy thực tế phải đặt trong play có `hosts`. Filter chuyển kiểu **không thay thế kiểm tra kiểu và miền giá trị**. Ví dụ, `int` có thể nhận đầu vào không mong đợi; dùng `assert` khi cấu hình phải tuân thủ schema nghiêm ngặt.

### 4.1. `default` và giá trị rỗng không giống nhau

```jinja2
{{ optional_timeout | default(30) }}
{{ optional_timeout | default(30, true) }}
```

- Với mặc định `default(30)`, giá trị dự phòng được dùng nếu biến **không được định nghĩa**.
- Với `default(30, true)`, các giá trị *falsy* như `0`, `false` hoặc chuỗi rỗng cũng có thể bị thay bằng `30`.

Trong cấu hình hạ tầng, `0` hoặc `false` đôi khi có ý nghĩa rất cụ thể, ví dụ **tắt** một chức năng. Vì thế không nên chọn tham số thứ hai `true` nếu muốn giữ nguyên giá trị hợp lệ đã khai báo.

### 4.2. Điều kiện `when` không cần cặp `{{ }}`

Trong playbook, điều kiện được đánh giá trực tiếp là biểu thức Jinja2:

```yaml
- name: Chỉ chạy khi chức năng được bật
  ansible.builtin.debug:
    msg: "Ứng dụng đang bật"
  when: app_enabled | bool
```

Tránh viết:

```yaml
# Không khuyến khích: đặt dấu {{ }} bên trong when
when: "{{ app_enabled }}"
```

`when` là trường diễn giải điều kiện, vì vậy cách viết trực tiếp `when: app_enabled | bool` rõ nghĩa hơn và tránh cảnh báo kiểu “conditional statements should not include jinja2 templating delimiters”.

Tương tự, các điều kiện của `failed_when`, `changed_when` và nhiều trường điều kiện khác nhận biểu thức trực tiếp; hãy kiểm tra ngữ cảnh của từng keyword thay vì cố gắng thêm `{{ }}` khắp nơi.

## 5. Câu lệnh `if` và `for` trong template

Một file template có thể chọn nhánh hoặc tạo nhiều dòng từ list.

Giả sử dữ liệu:

```yaml
web_enabled: true
web_backends:
  - host: 10.10.1.11
    port: 8080
  - host: 10.10.1.12
    port: 8080
```

Template minh họa `upstream.conf.j2`:

```jinja2
{% if web_enabled %}
upstream app_backend {
{% for backend in web_backends %}
    server {{ backend.host }}:{{ backend.port }};
{% endfor %}
}
{% else %}
# Backend đã tắt theo cấu hình của môi trường
{% endif %}
```

Kết quả khi `web_enabled=true`:

```nginx
upstream app_backend {
    server 10.10.1.11:8080;
    server 10.10.1.12:8080;
}
```

Đây là **đoạn cấu hình Nginx minh họa**, chưa phải file Nginx hoàn chỉnh hoặc cấu hình site có thể chạy độc lập. Khi đưa vào ứng dụng thật phải xác nhận vị trí include, syntax, tên upstream, cổng, DNS và yêu cầu reload dịch vụ.

Không nên đẩy quá nhiều logic nghiệp vụ vào `if`/`for` trong template. Nếu điều kiện lồng nhau dày đặc hoặc cần ghép dữ liệu phức tạp, hãy chuẩn hóa và kiểm tra dữ liệu trong biến/task, rồi để template thực hiện vai trò chính là **kết xuất**.

### 5.1. Kiểm soát khoảng trắng và dòng trống

Jinja2 hỗ trợ các dấu `-` ở ranh giới block, ví dụ:

```jinja2
{% for item in items -%}
name={{ item }}
{% endfor -%}
```

Dấu `-` dùng để loại bớt khoảng trắng/dòng mới ở các vị trí liên quan. Module `template` của Ansible thông thường có các tùy chọn `trim_blocks` và `lstrip_blocks`; cách xử lý khoảng trắng có thể ảnh hưởng nội dung thực của cấu hình.

Với YAML, JSON, Nginx hoặc các định dạng nhạy cảm dấu cách, **không dùng whitespace control bằng cảm tính**: nó có thể nối hai dòng lại với nhau hoặc phá indentation. Hãy xem file đã render, dùng `--diff` với dữ liệu không nhạy cảm và kiểm tra cú pháp bằng công cụ của ứng dụng.

## 6. Bài thực hành: một template JSON cho nhiều máy web

Mục tiêu: dùng một file `app-config.json.j2` để tạo cấu hình JSON cho hai máy Ubuntu, trong đó `node` lấy từ inventory và các trường khác được lấy từ biến của nhóm `web`. Ví dụ chỉ tạo tệp demo, không thay đổi cấu hình hệ thống của một ứng dụng đang chạy.

### 6.1. Cấu trúc dự án

```text
ansible-jinja-demo/
├── inventories/
│   └── dev/
│       ├── hosts.yml
│       └── group_vars/
│           └── web.yml
└── playbooks/
    ├── site.yml
    └── templates/
        └── app-config.json.j2
```

Bạn cần một control node đã cài Ansible; hai máy Ubuntu/Debian thử nghiệm có kết nối SSH, Python 3 tương thích và tài khoản `deploy` có thể dùng `sudo`. Dùng các địa chỉ thực tế thay cho IP tài liệu ở ví dụ.

Tệp `inventories/dev/hosts.yml`:

```yaml
---
all:
  children:
    web:
      hosts:
        web01:
          ansible_host: 192.0.2.31
          ansible_user: deploy
        web02:
          ansible_host: 192.0.2.32
          ansible_user: deploy
```

Địa chỉ `192.0.2.31` và `192.0.2.32` thuộc dải dành cho tài liệu, không đại diện máy có thể kết nối ngoài thực tế.

Tệp `inventories/dev/group_vars/web.yml`:

```yaml
---
deployment_environment: dev
app_name: edge-api
app_port: 8080
app_enabled: true
app_backends:
  - name: primary
    address: 10.20.0.11
  - name: secondary
    address: 10.20.0.12
```

Các biến áp dụng cho cả nhóm `web`, nhưng biến đặc biệt `inventory_hostname` sẽ khác giữa `web01` và `web02`.

### 6.2. Viết file template

Tạo `playbooks/templates/app-config.json.j2`:

```jinja2
{
  "app": {{ app_name | to_json }},
  "environment": {{ deployment_environment | to_json }},
  "listen_port": {{ app_port | int }},
  "enabled": {{ app_enabled | bool | to_json }},
  "node": {{ inventory_hostname | to_json }},
  "backends": {{ app_backends | to_json }}
}
```

Lý do chọn cách viết này:

1. `to_json` serialize chuỗi, list và dictionary sang JSON hợp lệ, tự xử lý dấu nháy/escape bên trong giá trị.
2. `app_port | int` xuất cổng dạng số, không đặt trong dấu nháy JSON.
3. `app_enabled | bool | to_json` tạo literal boolean JSON như `true` hoặc `false`, không tạo chuỗi `"True"`.
4. `inventory_hostname` tạo khác biệt theo host ngay cả khi biến nhóm giống nhau.
5. `app_backends | to_json` serialize toàn bộ list một cách ổn định, tránh lỗi dấu phẩy thừa khi tự viết vòng lặp sinh JSON.

**Không tự viết `"app": "{{ app_name }}"` khi giá trị có thể chứa dấu nháy hoặc ký tự escape JSON**. Jinja2 không tự làm cho mọi chuỗi trở thành JSON an toàn; dùng filter serialize có chủ đích giúp tệp đích đúng định dạng.

### 6.3. Playbook render và kiểm tra JSON

Tạo `playbooks/site.yml`:

```yaml
---
- name: Tạo cấu hình JSON demo theo từng máy
  hosts: web
  gather_facts: false
  become: true

  tasks:
    - name: Kiểm tra dữ liệu bắt buộc trước khi render
      ansible.builtin.assert:
        that:
          - app_name is string
          - app_port is number
          - app_port >= 1
          - app_port <= 65535
          - app_enabled is boolean
          - app_backends is sequence
          - app_backends is not string
        fail_msg: "Biến cấu hình không đạt yêu cầu"

    - name: Tạo thư mục chứa cấu hình demo
      ansible.builtin.file:
        path: /etc/ansible-jinja-demo
        state: directory
        owner: root
        group: root
        mode: "0755"

    - name: Kết xuất template thành cấu hình JSON
      ansible.builtin.template:
        src: app-config.json.j2
        dest: /etc/ansible-jinja-demo/config.json
        owner: root
        group: root
        mode: "0644"
        validate: "/usr/bin/python3 -m json.tool %s"
```

`assert` kiểm tra các điều kiện tối thiểu trước khi tạo tệp. Nó chưa kiểm tra cấu trúc từng phần tử của `app_backends`; khi triển khai thực tế nên bổ sung kiểm tra khóa `name`, `address`, tính hợp lệ của địa chỉ và những ràng buộc nghiệp vụ khác.

`validate` yêu cầu module `template` gọi lệnh kiểm tra trên **managed node** bằng một tệp tạm thời thay cho `%s` trước khi đưa nội dung vào `dest`. Trong ví dụ, `python3 -m json.tool` chỉ xác nhận JSON parse được; nó **không kiểm tra** các trường có được ứng dụng thật hỗ trợ hay không. Đường dẫn `/usr/bin/python3` phải tồn tại trên máy đích; nếu Python nằm vị trí khác, hãy điều chỉnh lệnh xác minh theo thực tế. Module `template` quản lý tệp theo trạng thái nên thường không ghi lại khi nội dung và metadata đã khớp.

### 6.4. Xác định máy đích, kiểm tra và chạy

Từ gốc `ansible-jinja-demo/`:

```bash
# Kiểm tra nhóm máy trong inventory.
ansible-inventory -i inventories/dev/hosts.yml --graph

# Kiểm tra syntax playbook (chưa render mọi giá trị runtime).
ansible-playbook -i inventories/dev/hosts.yml \
  playbooks/site.yml --syntax-check

# Xem playbook sẽ nhắm tới những host nào.
ansible-playbook -i inventories/dev/hosts.yml \
  playbooks/site.yml --list-hosts

# Xem trước thay đổi trên web01 khi module hỗ trợ.
ansible-playbook -i inventories/dev/hosts.yml \
  playbooks/site.yml --limit web01 --check --diff

# Áp dụng thật trên máy thử nghiệm đã được phép quản lý.
ansible-playbook -i inventories/dev/hosts.yml \
  playbooks/site.yml --limit web01

# Sau khi xác minh, áp dụng cho cả nhóm web.
ansible-playbook -i inventories/dev/hosts.yml \
  playbooks/site.yml
```

Nếu thư mục đích chưa tồn tại, `--check` có thể không tạo thư mục thật và task `template` phía sau không mô phỏng đầy đủ. Đó là giới hạn của check mode khi task sau phụ thuộc trạng thái do task trước tạo; cần chạy thử thực tế trên máy thử nghiệm có thể khôi phục.

### 6.5. Kết quả dự kiến

Trên `web01`, nội dung `/etc/ansible-jinja-demo/config.json` sẽ tương đương:

```json
{
  "app": "edge-api",
  "environment": "dev",
  "listen_port": 8080,
  "enabled": true,
  "node": "web01",
  "backends": [
    {"name": "primary", "address": "10.20.0.11"},
    {"name": "secondary", "address": "10.20.0.12"}
  ]
}
```

Trên `web02`, cấu hình tương tự nhưng khóa `node` là `"web02"`. Ansible có thể ghi JSON `backends` trên một dòng thay vì nhiều dòng như bản trình bày ở đây; **cấu trúc dữ liệu** tương đương mới là điều quan trọng.

Để kiểm tra sau khi tạo, có thể đọc file từ host bằng một task chuyên dụng hoặc kết nối SSH qua quy trình vận hành được phép; nếu dùng `ansible.builtin.slurp` để lấy file về control node, dữ liệu trả về được mã hóa base64 trong kết quả, **không phải mã hóa bảo mật**. Không in nội dung file bí mật vào log.

Khi chạy playbook lần nữa với cùng dữ liệu và file không bị thay đổi ngoài Ansible, task `template` thường báo `ok` vì kết quả render không thay đổi. Đây là biểu hiện của **idempotence** (tính lặp lại có kiểm soát).

## 7. Biến, precedence và dữ liệu hiệu lực

Template chỉ nhìn thấy biến theo **ngữ cảnh host và lần chạy**. Một giá trị như `app_port` có thể đến từ role defaults, `group_vars`, `host_vars`, play vars hoặc extra vars; Ansible giải quyết xung đột dựa trên quy tắc **variable precedence** rồi mới dùng giá trị hiệu lực để render.

Ví dụ trong `inventories/dev/host_vars/web02.yml`:

```yaml
---
app_port: 8081
```

Khi đó `web01` thường dùng `8080` từ biến nhóm, `web02` dùng `8081` từ biến riêng của host, giả sử không có nguồn ưu tiên cao hơn ghi đè. Template `app-config.json.j2` vẫn giữ nguyên.

### 7.1. Không dựa vào hợp nhất dictionary ngầm

Nếu biến là dictionary lồng nhau, ví dụ `app_config.http.port`, việc định nghĩa lại cùng tên dictionary ở `host_vars` có thể thay toàn bộ dictionary từ `group_vars` theo hành vi mặc định của Ansible. Jinja2 **không tự động khôi phục các khóa con đã mất**.

Khi muốn ghép có chủ đích, nên tách tên nguồn và dùng filter:

```jinja2
{{
  app_default_config
  | ansible.builtin.combine(
      app_environment_overrides,
      app_host_overrides,
      recursive=true,
      list_merge='replace'
    )
}}
```

Đây là ví dụ về **biểu thức tạo dữ liệu mới**, không phải lời khuyên bật merge toàn cục. Chọn `list_merge` theo ý nghĩa của danh sách: với allowlist bảo mật, `replace` có thể phù hợp hơn `append` vì nối thêm vô ý sẽ mở rộng phạm vi truy cập.

### 7.2. Facts, magic variables và lookup

- `inventory_hostname` lấy tên host trong inventory, có sẵn mà không cần `gather_facts`.
- `ansible_facts` thường chứa dữ liệu thu thập từ managed node; nếu `gather_facts: false` mà không có facts từ nguồn khác, truy cập dữ liệu OS có thể thất bại.
- Lookup plugin, chẳng hạn `lookup('ansible.builtin.env', 'MY_SETTING')`, đọc giá trị từ môi trường nơi lookup được thực thi trên **control node**. Nó không đọc trực tiếp biến môi trường của máy đích.

Nếu template cần biết OS hoặc package manager, hãy quyết định rõ có thu thập facts hay dùng biến inventory. Không dùng `default` để che mọi lỗi missing facts, vì có thể khiến cấu hình được render với giả định sai.

## 8. Các giới hạn và lỗi phổ biến

### 8.1. Biến chưa được định nghĩa

Ví dụ:

```jinja2
Port: {{ service_port }}
```

Nếu `service_port` chưa được khai báo, Ansible có thể báo lỗi undefined variable khi render. Nếu cổng là bắt buộc, hãy khai báo nguồn biến và dùng `assert`. Nếu cổng tùy chọn, dùng chính sách rõ:

```jinja2
Port: {{ service_port | default(8080) }}
```

Không áp dụng giá trị mặc định tùy tiện cho khóa bí mật hoặc cài đặt ảnh hưởng an ninh.

### 8.2. Sai kiểu dữ liệu khi render YAML hoặc JSON

Giá trị từ inventory có thể là string, number, boolean hoặc list; việc viết `"{{ app_enabled }}"` trong JSON thường tạo **chuỗi** thay vì boolean. Với JSON, dùng `to_json` cho giá trị cần serialize; với YAML, cân nhắc `to_nice_yaml` và kiểm tra schema của ứng dụng.

Trường hợp cần giữ kiểu số, nên validate đầu vào là number rồi serialize theo cấu trúc dữ liệu. Việc sử dụng `| int` không biến đầu vào không hợp lệ thành cấu hình đúng về ngữ nghĩa.

### 8.3. Nhầm điều kiện với chuỗi template

Viết `when: "{{ app_enabled }}"` là cách không khuyến khích. Đúng hơn là `when: app_enabled | bool`. Ngược lại, để đưa giá trị vào chuỗi `msg` hoặc nội dung file, dùng `{{ app_enabled }}` hay filter phù hợp.

### 8.4. Kết quả thay đổi mỗi lần chạy

Một template tự đưa timestamp hiện tại hoặc số ngẫu nhiên vào nội dung sẽ tạo khác biệt mỗi lần render, kể cả khi cấu hình nghiệp vụ không thay đổi. Ví dụ dùng `{{ lookup('ansible.builtin.pipe', 'date') }}` bên trong file quản lý có thể khiến task `template` liên tục báo `changed` và kích hoạt handler không cần thiết.

Với file cấu hình cần ổn định, không dùng dữ liệu thay đổi theo lần chạy trừ khi đó là yêu cầu thiết kế. Nếu cần metadata build, ghi giá trị version/commit được cố định cho đợt triển khai.

### 8.5. Khoảng trắng làm sai định dạng

Cú pháp `{%- ... -%}` có thể bỏ khoảng trắng quanh block. Với nội dung YAML, Python, Nginx hoặc các file yêu cầu indentation, một thay đổi nhỏ trong whitespace control có thể làm file không parse được. Kiểm tra file thực sau render hoặc dùng tùy chọn `validate` phù hợp.

### 8.6. Hai engine cùng dùng cú pháp `{{ }}`

Một template Jinja2 đôi khi cần chứa nguyên văn cú pháp của Helm, Go template hoặc hệ thống khác, ví dụ `{{ .Values.name }}`. Nếu Ansible cố render đoạn này như Jinja2, nó có thể báo lỗi.

Trong file `.j2`, dùng block `raw` để giữ cú pháp nguyên văn:

```jinja2
{% raw %}
{{ .Values.name }}
{% endraw %}
```

Kết quả giữ nguyên `{{ .Values.name }}` cho công cụ downstream xử lý. Chỉ dùng `raw` trên đoạn cần bảo toàn; biến Ansible nằm trong block này cũng sẽ **không được render**.

### 8.7. Bí mật và nội dung không đáng tin

Jinja2 **không tự động bảo vệ mọi định dạng đầu ra**. Trong HTML, có thể cần escape dữ liệu bằng filter `e` khi đưa nội dung do người dùng kiểm soát vào trang. Trong JSON, dùng `to_json`. Khi tạo shell command, tránh ghép chuỗi lệnh trực tiếp từ dữ liệu không tin cậy; ưu tiên module Ansible có tham số cấu trúc và kiểm soát input.

Nếu template chứa password, token, private key hay các bí mật khác, cần giới hạn quyền đọc file đích (ví dụ `mode: "0600"` khi phù hợp), quản lý nguồn bí mật bằng Ansible Vault hoặc secret manager, cân nhắc `no_log: true` và tránh `--diff`/`debug` khiến nội dung xuất hiện trong CI log. Vault bảo vệ dữ liệu lúc lưu trữ ở dạng mã hóa; một khi giá trị được giải mã để render, cần bảo vệ cả runtime và file đầu ra.

Cũng cần kiểm soát ai được sửa template: template có khả năng gọi filter/lookup trong môi trường Ansible, vì vậy không nên coi việc render template từ nguồn không đáng tin là một sandbox an toàn.

## 9. Kiểm tra thay đổi trước khi vận hành nhiều máy

Một quy trình phù hợp với DevOps là:

1. Xem đúng **inventory** và tập host sẽ nhận cấu hình, đặc biệt khi inventory động lấy host từ cloud/API.
2. Kiểm tra **cú pháp playbook**, biến bắt buộc và schema của dữ liệu.
3. Xem trước thay đổi bằng `--check --diff` khi module hỗ trợ và đầu ra không chứa bí mật.
4. Chạy thật trên **một host thử nghiệm**, xác minh file đã render có cú pháp đúng và ứng dụng đọc được cấu hình.
5. Sau khi kết quả đạt yêu cầu, áp dụng theo nhóm nhỏ rồi kiểm tra tính idempotent ở lần chạy sau.

```mermaid
flowchart LR
    A["Biến inventory / host"] --> B["Render Jinja2 theo từng host"]
    B --> C["Kiểm tra cú pháp dữ liệu"]
    C --> D["Áp dụng template"]
    D --> E["Kiểm tra chức năng và cấu hình thực"]
    E --> F["Mở rộng triển khai theo đợt"]
```

**Phân biệt ba lớp kiểm tra:**

| Lớp | Ví dụ công cụ | Chứng minh được gì? |
| --- | --- | --- |
| Phân tích playbook | `ansible-playbook --syntax-check` | Một phần lỗi cú pháp/cấu trúc và tham chiếu tĩnh |
| Kết xuất dữ liệu | `ansible.builtin.template`, `assert`, `validate` | Các biến có thể render, file đích đạt một số yêu cầu định dạng/schema |
| Hành vi hệ thống | Kiểm tra dịch vụ, API, log, health check | Ứng dụng có thực sự hoạt động theo mục tiêu vận hành hay không |

`--syntax-check` không render đầy đủ mọi file template theo giá trị runtime, và file JSON hợp lệ chưa chắc chứa cổng hoặc backend đúng. Với cấu hình production, ba lớp kiểm tra này bổ sung cho nhau.

## 10. Bài tập thực hành

**Bài 1 — Phân biệt cú pháp.** Trong file `.j2`, `{{ app_name }}`, `{% if app_enabled %}` và `{# ghi chú #}` khác nhau như thế nào? Phần nào được xuất ra nội dung kết quả?

**Bài 2 — Điều kiện.** Một playbook có biến `app_enabled: false`. Viết `when` để chỉ chạy task khi biến đó là true. Vì sao không cần đặt dấu `{{ }}` trong `when`?

**Bài 3 — Giá trị mặc định.** Với `retry_count: 0`, cho biết khác biệt giữa `retry_count | default(3)` và `retry_count | default(3, true)`. Trường hợp nào có thể làm sai ý nghĩa cấu hình?

**Bài 4 — Template theo host.** Với `web01` và `web02` cùng thuộc nhóm `web`, dùng `inventory_hostname` và `app_port` để tạo một đoạn JSON có các khóa `node` và `port`. Nếu `web02` có `host_vars` đặt cổng `8081`, output hai máy khác nhau thế nào?

**Bài 5 — Tạo file có vòng lặp.** Cho biến `app_backends` là list hai dictionary chứa `host` và `port`. Viết một vòng lặp Jinja2 tạo các dòng `server IP:PORT;`, sau đó nêu bước cần kiểm tra trước khi đưa đoạn này vào cấu hình Nginx thật.

**Bài 6 — Bảo vệ bí mật.** Một template tạo file chứa token API. Hãy nêu cách quản lý biến, quyền file đích và log khi review hoặc chạy `--diff`.

**Bài 7 — Idempotence.** Task `template` báo `changed` ở mọi lần chạy dù biến trong Git không đổi. Hãy chỉ ra các nguyên nhân có thể như dữ liệu runtime không ổn định, chỉnh file thủ công hoặc whitespace khác biệt; đề xuất cách xác minh.

**Gợi ý đối chiếu:** (1) expression chèn giá trị, statement điều khiển render, comment bị loại khỏi đầu ra. (2) `when: app_enabled | bool`. (3) biểu thức thứ nhất giữ `0`, biểu thức thứ hai đổi thành `3`; có thể sai nếu `0` mang ý nghĩa tắt retry. (4) `node` khác theo tên inventory, `port` khác nếu biến host ưu tiên hơn biến nhóm. (5) dùng `{% for ... %}` và `{{ ... }}`, kiểm tra cú pháp và reload/handler theo quy trình. (6) Vault/secret manager, file permission chặt, `no_log` và tránh diff bí mật. (7) kiểm tra giá trị đầu vào, file đã render và thay đổi thực tế trên host.

## Tổng kết

Jinja2 giúp Ansible kết hợp **logic cấu hình có thể tái sử dụng** với **dữ liệu khác nhau theo host và môi trường**. Biểu thức Jinja2 tạo giá trị cho tham số module và điều kiện, còn tệp `.j2` kết hợp với `ansible.builtin.template` giúp sinh nội dung cấu hình hoàn chỉnh. Sử dụng filter, test, `if` và `for` có chủ đích; serialize dữ liệu theo định dạng đầu ra, kiểm soát biến và khoảng trắng, xác minh file đã render cùng hậu điều kiện của ứng dụng. Khi tổ chức qua inventory, playbook, roles và collections, cách làm này giúp đội DevOps giảm sao chép cấu hình, kiểm soát thay đổi trước khi chạy và vận hành nhiều máy một cách nhất quán.
