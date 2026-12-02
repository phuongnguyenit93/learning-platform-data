# Viết mẫu Jinja2 có vòng lặp, điều kiện và kiểm soát khoảng trắng trong Ansible

## 1. Vì sao mẫu cấu hình cần cả logic và định dạng?

Trong Ansible, **Jinja2** là công cụ dựng nội dung từ biến để tạo tệp cấu hình, thông báo, đường dẫn hoặc tham số task. Khi hạ tầng có nhiều host, role và môi trường, cùng một mẫu có thể sinh nội dung khác nhau theo inventory, facts và biến được cung cấp tại thời điểm chạy.

Giả sử một nhóm máy chạy reverse proxy cần cấu hình các backend. Ở môi trường thử nghiệm có hai backend, ở production có nhiều backend hơn; một số backend cần tạm ngừng nhận lưu lượng. Ta muốn dùng một mẫu duy nhất để:

- **Lặp** qua danh sách máy đang được phép sử dụng.
- **Rẽ nhánh** theo thuộc tính như `enabled`, `backup` hoặc `weight`.
- **Kiểm soát xuống dòng, thụt lề và khoảng trắng**, để tệp sinh ra vẫn là cấu hình hợp lệ và dễ xem diff.

Nhiệm vụ quan trọng của người viết Jinja2 là tạo ra **nội dung đầu ra chính xác**. Một mẫu có logic đúng nhưng thừa hoặc thiếu ký tự xuống dòng có thể khiến cấu hình không hợp lệ, nhiều dòng bị nối liền, hoặc diff thay đổi lớn dù chỉ chỉnh một biến.

Trong Ansible, module `ansible.builtin.template` thường đọc mẫu `.j2` trên **control node**, dựng Jinja2 với ngữ cảnh biến của từng host đích, rồi chuyển nội dung kết quả đến máy được quản lý. Điều này giúp playbook và role áp dụng cấu hình nhất quán trên nhiều máy.

## 2. Cú pháp Jinja2 cần nắm trước

| Cú pháp | Vai trò | Ví dụ |
|---|---|---|
| `{{ expression }}` | Đánh giá biểu thức và đưa giá trị vào đầu ra | `{{ app_name }}` |
| `{% statement %}` | Điều khiển luồng, khai báo hoặc vòng lặp | `{% if enabled %}` |
| `{# comment #}` | Ghi chú chỉ dành cho tác giả mẫu | `{# Đừng sửa tay #}` |
| `variable \| filter` | Biến đổi dữ liệu trước khi hiển thị | `{{ servers \| length }}` |
| `value is test` | Kiểm tra điều kiện hoặc trạng thái của giá trị | `node.weight is defined` |
| `{%- ... %}` và `{{- ... }}` | Xóa khoảng trắng **phía trước** tag | Áp dụng khi cần nối nội dung |
| `{% ... -%}` và `{{ ... -}}` | Xóa khoảng trắng **phía sau** tag | Tránh xuống dòng thừa, cần dùng cẩn thận |

Ví dụ đơn giản:

~~~jinja2
# config for {{ app_name }}
{% if service_enabled %}
enabled=true
{% else %}
enabled=false
{% endif %}
~~~

Giả sử `app_name: api` và `service_enabled: true`, nội dung mong muốn là:

~~~ini
# config for api
enabled=true
~~~

Các dấu `{% ... %}` chỉ điều khiển việc dựng nội dung; chính chúng không xuất hiện trong tệp cấu hình sau khi render. Ghi chú `{# ... #}` cũng không xuất hiện, khác với một dòng comment thật như `# config for api`.

> **Phân biệt hai lớp:** YAML của playbook chứa dữ liệu và các task; mẫu `.j2` là nơi Jinja2 dựng ra tệp văn bản. Đối với `ansible.builtin.template`, nội dung sau khi dựng mới là tệp đích; Ansible không tự hiểu cú pháp của ứng dụng nhận tệp đó.

## 3. Vòng lặp `for`: từ danh sách đến nhiều dòng cấu hình

### 3.1. Lặp qua danh sách

Cho dữ liệu:

~~~yaml
backend_hosts:
  - api-01
  - api-02
  - api-03
~~~

Mẫu:

~~~jinja2
{% for host in backend_hosts %}
server={{ host }}
{% endfor %}
~~~

Khi render với cấu hình Jinja2 của `ansible.builtin.template` có `trim_blocks: true`, đầu ra:

~~~ini
server=api-01
server=api-02
server=api-03
~~~

Biến `host` chỉ có ý nghĩa bên trong lần lặp. Không nên kỳ vọng một biến được gán trong vòng lặp tự động còn giá trị sử dụng được bên ngoài vòng lặp.

### 3.2. Truy cập phần tử dạng dictionary

Trong cấu hình thật, một backend thường có nhiều thuộc tính:

~~~yaml
backends:
  - host: 10.10.1.11
    port: 8080
    enabled: true
  - host: 10.10.1.12
    port: 8081
    enabled: true
~~~

Mẫu:

~~~jinja2
{% for backend in backends %}
server {{ backend.host }}:{{ backend.port }};
{% endfor %}
~~~

Đầu ra:

~~~nginx
server 10.10.1.11:8080;
server 10.10.1.12:8081;
~~~

`backend.host` tương đương cách truy cập khóa khi cấu trúc là dictionary với khóa hợp lệ. Có thể dùng `backend['host']` nếu cần chỉ rõ truy cập khóa. Dữ liệu kiểu số như `port: 8080` sẽ được biểu diễn thành chữ khi xuất ra tệp.

### 3.3. Những biến có sẵn trong vòng lặp

Jinja2 cung cấp đối tượng `loop` trong khối `for`:

| Biến | Ý nghĩa |
|---|---|
| `loop.index` | Vị trí lặp, bắt đầu từ **1** |
| `loop.index0` | Vị trí lặp, bắt đầu từ **0** |
| `loop.first` | `true` ở phần tử đầu tiên |
| `loop.last` | `true` ở phần tử cuối cùng |
| `loop.length` | Số phần tử của vòng lặp |
| `loop.revindex` | Số thứ tự đếm ngược, bắt đầu từ 1 |

Ví dụ:

~~~jinja2
{% for host in backend_hosts %}
{{ loop.index }}. {{ host }}{% if not loop.last %},{% endif %}
{% endfor %}
~~~

Đầu ra:

~~~text
1. api-01,
2. api-02,
3. api-03
~~~

`loop.last` hữu ích khi chỉ muốn thêm dấu phân cách giữa các phần tử. Nếu chỉ cần nối một danh sách đơn giản, `{{ backend_hosts | join(', ') }}` thường ngắn hơn và ít lỗi xuống dòng hơn.

### 3.4. `for ... else` khi không có phần tử

Jinja2 cho phép nhánh `else` trên vòng lặp:

~~~jinja2
{% for server in backends if server.enabled %}
server={{ server.host }}
{% else %}
# Không có backend đang bật
{% endfor %}
~~~

Nhánh `else` chạy khi **không có phần tử nào được lặp**, kể cả sau khi lọc ngay trong biểu thức `for`. Jinja2 thông thường không có lệnh `break` trong vòng lặp, nên không nên suy luận về `for ... else` theo một ngôn ngữ có `break` như Python.

Với ứng dụng yêu cầu ít nhất một backend, việc chỉ in comment có thể tạo cấu hình không hợp lệ. Cần **kiểm tra biến bằng `ansible.builtin.assert` trước khi render**, thay vì coi `else` là cơ chế xác minh đủ điều kiện triển khai.

## 4. Điều kiện `if`, `elif`, `else` và phép kiểm tra biến

Một mẫu có thể chọn nội dung theo môi trường:

~~~jinja2
{% if deployment_env == 'prod' %}
log_level=warn
{% elif deployment_env == 'staging' %}
log_level=info
{% else %}
log_level=debug
{% endif %}
~~~

Biến đầu vào:

~~~yaml
deployment_env: staging
~~~

Tạo ra:

~~~ini
log_level=info
~~~

Điều kiện có thể kết hợp `and`, `or`, `not`, `in` và các phép so sánh. Ví dụ:

~~~jinja2
{% if backend.enabled and deployment_env in ['staging', 'prod'] %}
server={{ backend.host }}
{% endif %}
~~~

### 4.1. Kiểm tra biến có tồn tại hay không

Với dữ liệu không đồng nhất, nên xác định giá trị mặc định rõ ràng:

~~~jinja2
{% if backend.weight is defined %}
weight={{ backend.weight }}
{% endif %}
~~~

Hoặc:

~~~jinja2
port={{ backend.port | default(8080) }}
~~~

`default(8080)` thay giá trị khi biến **chưa được định nghĩa**. Mặc định, filter này không tự thay mọi giá trị `false`, chuỗi rỗng, `0` hoặc `None`. Nếu dùng `default(8080, true)` thì những giá trị *falsey* cũng bị thay; điều này có thể che mất dữ liệu sai hoặc biến boolean `false` có ý nghĩa.

### 4.2. Boolean thực và chuỗi nhìn giống boolean

Trong YAML:

~~~yaml
feature_enabled: false
feature_as_text: "false"
~~~

`feature_enabled` là boolean false; `feature_as_text` là chuỗi không rỗng. Trong biểu thức Jinja2, kiểm tra trực tiếp chuỗi `"false"` có thể được coi là giá trị đúng (*truthy*).

Do đó, nên lưu và truyền dữ liệu đúng kiểu ngay từ inventory/`group_vars`/role defaults. Nếu cần nhận dữ liệu dạng chuỗi từ nguồn ngoài, hãy chuyển đổi và kiểm tra giá trị theo quy tắc rõ ràng trước khi đưa vào template.

### 4.3. Kết hợp `if` ngay trong dòng

Với Nginx upstream:

~~~jinja2
server {{ backend.host }}:{{ backend.port }}{% if backend.backup | default(false) %} backup{% endif %};
~~~

Nếu `backup: true`, dòng tạo ra:

~~~nginx
server 10.10.1.12:8081 backup;
~~~

Nếu `backup: false`, dòng tạo ra:

~~~nginx
server 10.10.1.12:8081;
~~~

Vì điều kiện nằm **cùng dòng**, ta không cần thêm dấu trừ để xóa xuống dòng. Cách viết này cũng tránh để lại một dòng trống khi nhánh điều kiện không được chọn.

## 5. Kiểm soát khoảng trắng: lý do tệp sinh ra khác điều bạn nhìn thấy

Khoảng trắng trong mẫu gồm dấu cách, tab và dấu xuống dòng. Jinja2 xử lý khoảng trắng theo cấu hình môi trường render và các dấu điều khiển đặt trong tag.

### 5.1. `trim_blocks` và `lstrip_blocks`

Hai tùy chọn quan trọng:

| Tùy chọn | Khi `true` | Khi `false` |
|---|---|---|
| `trim_blocks` | Loại bỏ dấu xuống dòng đầu tiên ngay sau một **block tag** | Giữ dấu xuống dòng đó, có thể tạo dòng trống |
| `lstrip_blocks` | Loại bỏ dấu cách/tab đứng trước một **block tag** ở đầu dòng, nếu đủ điều kiện | Giữ phần thụt lề đó |

Trong module `ansible.builtin.template`, mặc định thường dùng `trim_blocks: true` và `lstrip_blocks: false`. Đây là điểm quan trọng khi so sánh với tài liệu Jinja2 thuần, vì một môi trường Jinja2 khác có thể đặt giá trị mặc định khác.

Giả sử mẫu:

~~~jinja2
start
{% if enabled %}
line=on
{% endif %}
end
~~~

Với `enabled: true` và `trim_blocks: true`, đầu ra thường là:

~~~text
start
line=on
end
~~~

Nếu `trim_blocks: false`, dấu xuống dòng sau các block tag được giữ và có thể sinh ra dòng trắng:

~~~text
start

line=on

end
~~~

**Cách hiểu:** `trim_blocks` xử lý newline ngay sau block tag; `lstrip_blocks` xử lý dấu cách/tab **trước** block tag. Chúng không phải hai tên khác nhau của cùng một thao tác.

### 5.2. Đặt quy tắc whitespace ngay trong mẫu Ansible

Có thể cấu hình ở dòng đầu tiên của tệp `.j2`:

~~~jinja2
#jinja2: trim_blocks: True, lstrip_blocks: False
upstream {{ upstream_name }} {
{% for backend in backends %}
    server {{ backend.host }}:{{ backend.port }};
{% endfor %}
}
~~~

Dòng `#jinja2: ...` là **chỉ thị đặc biệt** được Ansible template xử lý, không phải dòng comment cấu hình được in nguyên vào tệp đích. Cũng có thể đặt các tùy chọn `trim_blocks` và `lstrip_blocks` trên task `ansible.builtin.template` khi cần.

Nếu chỉnh mặc định cho toàn bộ tệp, hãy kiểm tra lại những đoạn thụt lề sâu như YAML, Nginx hoặc cấu hình ứng dụng. Bật `lstrip_blocks` có thể làm mất indent vốn được dùng cho một trường hợp đặc biệt.

### 5.3. Dấu `-` bên trong delimiter

Trong `{{- expression }}` hoặc `{%- statement %}`, dấu trừ ngay **sau delimiter mở** cắt khoảng trắng ở bên trái của tag. Trong `{{ expression -}}` hoặc `{% statement -%}`, dấu trừ ngay **trước delimiter đóng** cắt khoảng trắng ở bên phải tag.

So sánh:

~~~jinja2
A {{ 'B' }} C
~~~

cho:

~~~text
A B C
~~~

Trong khi:

~~~jinja2
A {{- 'B' -}} C
~~~

cho:

~~~text
ABC
~~~

Dấu `-` có thể xóa **cả newline**, không chỉ một dấu cách. Đây là nguyên nhân thường gặp khiến hai dòng cấu hình vốn tách rời bị nối liền và trở nên không hợp lệ.

### 5.4. Khi nào nên dùng dấu trừ?

Một trường hợp hợp lý là sinh dòng duy nhất từ nhiều phần tử:

~~~jinja2
backends:{% for name in backend_hosts %} {{ name }}{% endfor %}
~~~

Đầu ra:

~~~text
backends: api-01 api-02 api-03
~~~

Đây là một cách dựng dòng ngắn, nhưng khi chỉ cần ghép danh sách, biểu thức `{{ backend_hosts | join(' ') }}` dễ đọc hơn.

Nếu cần loại bỏ khoảng trắng ở vị trí cụ thể, dùng dấu trừ một cách có chủ đích:

~~~jinja2
{% for host in backend_hosts -%}
{{ host }}{% if not loop.last %},{% endif %}
{%- endfor %}
~~~

Với danh sách ba host trong mục 3, khối này tạo:

~~~text
api-01,api-02,api-03
~~~

Không nên thêm `{%-` và `-%}` vào mọi tag theo thói quen; cách đó có thể làm tệp mất newline cần thiết. Với tệp cấu hình nhiều dòng, thường nên **đặt block tag ở đầu dòng và dùng `trim_blocks: true`**, sau đó chỉ thêm dấu trừ tại những nơi đã kiểm tra đầu ra.

## 6. Ví dụ hoàn chỉnh: tạo tệp Nginx upstream từ danh sách backend

Ta xây dựng một bài thực hành chỉ **render ra tệp local** trên control node. Ví dụ giúp quan sát vòng lặp, điều kiện và whitespace mà không cần triển khai vào Nginx thật.

### 6.1. Cấu trúc thư mục

~~~text
ansible-jinja-demo/
├── render.yml
└── templates/
    └── upstream.conf.j2
~~~

### 6.2. Playbook `render.yml`

~~~yaml
---
- name: Render cấu hình upstream trên control node
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    upstream_name: api_backend
    upstream_servers:
      - host: 10.10.1.11
        port: 8080
        enabled: true
        weight: 2
        backup: false
      - host: 10.10.1.12
        port: 8080
        enabled: true
        backup: true
      - host: 10.10.1.13
        port: 8080
        enabled: false
        backup: false

  tasks:
    - name: Xác minh có ít nhất một backend được bật
      ansible.builtin.assert:
        that:
          - (upstream_servers | selectattr('enabled', 'equalto', true) | list | length) > 0
        fail_msg: "Không có backend nào đang bật"

    - name: Dựng tệp upstream minh họa
      ansible.builtin.template:
        src: templates/upstream.conf.j2
        dest: "{{ playbook_dir }}/upstream-rendered.conf"
        mode: '0644'
~~~

Tất cả phần tử đều khai báo `enabled` là boolean thật, nên `selectattr('enabled', 'equalto', true)` có thể xác định những phần tử được phép đưa vào cấu hình. Trong dự án thật, cần kiểm tra thêm kiểu và miền giá trị của `host`, `port`, `weight` và tính hợp lệ của `upstream_name`.

### 6.3. Mẫu `templates/upstream.conf.j2`

~~~jinja2
#jinja2: trim_blocks: True, lstrip_blocks: False
# Generated by Ansible. Do not edit manually.
upstream {{ upstream_name }} {
{% for backend in upstream_servers if backend.enabled %}
    server {{ backend.host }}:{{ backend.port }}{% if backend.weight is defined %} weight={{ backend.weight }}{% endif %}{% if backend.backup | default(false) %} backup{% endif %};
{% endfor %}
}
~~~

Chú ý ba chi tiết:

1. Vòng lặp `for ... if backend.enabled` lọc phần tử trước khi xuất dòng. Backend thứ ba có `enabled: false` sẽ không được in.
2. Điều kiện `backend.weight is defined` chỉ thêm `weight=2` khi dữ liệu có trường `weight`. Không cần in một tùy chọn trọng số trống.
3. Điều kiện `backend.backup | default(false)` chỉ thêm chữ `backup` cho backend được đánh dấu dự phòng. Vì các nhánh `if` nằm cùng dòng, chúng không tạo dòng trống.

### 6.4. Nội dung mong đợi sau khi render

~~~nginx
# Generated by Ansible. Do not edit manually.
upstream api_backend {
    server 10.10.1.11:8080 weight=2;
    server 10.10.1.12:8080 backup;
}
~~~

Đầu ra không có backend `10.10.1.13`; các dòng `server` được thụt bốn dấu cách và giữ dấu `;` theo cú pháp Nginx. Không có dòng trắng không cần thiết giữa hai backend vì `trim_blocks: True` và cách bố trí block tag.

Các IP trên là ví dụ dữ liệu; tệp được render chỉ để học Jinja2. Muốn dùng với Nginx thật còn cần gắn đoạn upstream vào cấu hình phù hợp và kiểm tra toàn bộ cấu hình ứng dụng.

### 6.5. Chạy và kiểm tra tệp đầu ra

Chạy tại thư mục `ansible-jinja-demo` trên máy có Ansible:

~~~bash
# Xem các thay đổi có thể xảy ra mà chưa ghi tệp
ansible-playbook -i 'localhost,' -c local render.yml --check --diff

# Thực sự tạo tệp upstream-rendered.conf trong thư mục dự án
ansible-playbook -i 'localhost,' -c local render.yml

# Đọc đúng văn bản đã được render
cat upstream-rendered.conf
~~~

`--check` giúp xem trước trong phạm vi module hỗ trợ; `--diff` giúp quan sát sự khác nhau giữa tệp hiện tại và tệp muốn ghi. Lần chạy thứ hai với cùng biến và cùng template thường cho trạng thái không thay đổi đối với task `template`, vì nội dung đích đã khớp.

Nếu chỉ muốn so cú pháp YAML của playbook, dùng:

~~~bash
ansible-playbook -i 'localhost,' render.yml --syntax-check
~~~

Kiểm tra cú pháp playbook không thay thế việc render và kiểm tra nội dung cấu hình đã sinh ra.

## 7. Kết hợp vòng lặp và điều kiện trong các tình huống khác

### 7.1. In một dòng theo trạng thái của từng server

~~~yaml
servers:
  - name: alpha
    enabled: true
  - name: beta
    enabled: false
~~~

~~~jinja2
{% for server in servers %}
{% if server.enabled %}
active={{ server.name }}
{% else %}
disabled={{ server.name }}
{% endif %}
{% endfor %}
~~~

Đầu ra:

~~~ini
active=alpha
disabled=beta
~~~

Vì mỗi nhánh xuất một dòng, cách này phù hợp cho cấu hình mang tính báo cáo. Nếu chỉ cần các server đang bật, có thể lọc ngay ở `for` để mẫu gọn hơn.

### 7.2. Thứ tự ổn định để tránh diff không cần thiết

Nếu dữ liệu đến từ inventory động hoặc API, thứ tự phần tử có thể thay đổi giữa hai lần đọc dù thành viên không đổi. Với một danh sách dictionary có khóa `name`, có thể sắp xếp trước:

~~~jinja2
{% for service in services | sort(attribute='name') %}
service={{ service.name }}
{% endfor %}
~~~

Với dictionary có khóa chuỗi, có thể dùng `dictsort`:

~~~jinja2
{% for item in service_ports | dictsort %}
{{ item[0] }}={{ item[1] }}
{% endfor %}
~~~

Việc sắp xếp ổn định giúp tránh thay đổi tệp chỉ vì thứ tự trả về của nguồn dữ liệu khác đi. Tuy nhiên, nếu thứ tự trong ứng dụng **có ý nghĩa** (ví dụ danh sách rule được đánh giá tuần tự), không được sắp xếp tùy tiện.

### 7.3. Vòng lặp lồng nhau

Giả sử một ứng dụng có nhiều cụm, mỗi cụm có danh sách server:

~~~yaml
clusters:
  - name: east
    members: [east-01, east-02]
  - name: west
    members: [west-01]
~~~

~~~jinja2
{% for cluster in clusters %}
[{{ cluster.name }}]
{% for member in cluster.members %}
server={{ member }}
{% endfor %}
{% endfor %}
~~~

Đầu ra:

~~~ini
[east]
server=east-01
server=east-02
[west]
server=west-01
~~~

Trong vòng lặp bên trong, `loop` tham chiếu vòng lặp **trong cùng**. Nếu cần thông tin vòng lặp ngoài, có thể gán `{% set outer_loop = loop %}` trước vòng lặp con; đừng mặc định `loop.index` ở vòng trong là chỉ số của cụm.

## 8. Những lỗi khoảng trắng thường gây sự cố

| Triệu chứng sau render | Nguyên nhân có thể | Cách khắc phục |
|---|---|---|
| Có dòng trống giữa mọi dòng cấu hình | Giữ newline sau block tag khi `trim_blocks: false` | Dùng `trim_blocks: true` hoặc bố trí tag phù hợp |
| Dòng cấu hình có khoảng trắng ở đầu ngoài dự kiến | Dấu cách trước block tag được giữ khi `lstrip_blocks: false` | Đặt tag ở đầu dòng hoặc cấu hình `lstrip_blocks` phù hợp |
| Hai chỉ thị dính liền trên một dòng | `{%-` hoặc `-%}` đã xóa newline cần thiết | Bỏ dấu trừ tại ranh giới cần xuống dòng |
| Thiếu dấu cách giữa các tùy chọn | Nhánh `if`/`else` không chèn khoảng trắng rõ ràng | Đặt dấu cách bên trong nội dung của nhánh |
| Dòng có dấu phẩy thừa ở phần tử cuối | In dấu phân cách ở mọi vòng lặp | Dùng `loop.last` hoặc filter `join` |
| Template lỗi vì biến chưa định nghĩa | Dữ liệu đầu vào thiếu khóa | Kiểm tra với `is defined` hoặc `default` khi có lý do |
| Giá trị `"false"` vẫn đi vào nhánh `if` | Dữ liệu ở dạng chuỗi, không phải boolean | Chuẩn hóa kiểu dữ liệu từ inventory/vars |
| Không có backend nhưng vẫn render tệp | Vòng lặp bỏ qua mọi phần tử | Dùng `assert` để kiểm tra tiền điều kiện |
| Diff thay đổi chỉ vì thứ tự dòng | Dữ liệu nguồn trả về thứ tự không ổn định | Sắp xếp khi thứ tự không mang ý nghĩa |
| Dòng comment Jinja2 xuất hiện ngoài ý muốn | Nhầm `{# ... #}` với comment của định dạng đích | Phân biệt comment mẫu và comment ứng dụng |

### Kiểm tra khoảng trắng bằng cách quan sát byte/dòng

Trong nhiều trình soạn thảo, dấu cách ở cuối dòng, tab và dòng trống khó nhìn. Trên hệ Unix, bạn có thể dùng công cụ hiển thị ký tự điều khiển cho một tệp được phép kiểm tra:

~~~bash
sed -n 'l' upstream-rendered.conf
~~~

Lệnh trên giúp thấy vị trí cuối dòng và một số ký tự được escape. Có thể dùng `git diff --check` để phát hiện một số lỗi khoảng trắng trong tệp được Git quản lý. Tuy nhiên, việc không có cảnh báo khoảng trắng **không chứng minh** cú pháp Nginx hay ứng dụng đích hợp lệ.

## 9. Tách xử lý dữ liệu khỏi định dạng mẫu

Khi mẫu có quá nhiều điều kiện lồng nhau, việc đọc và bảo trì trở nên khó khăn. Một cách thiết kế tốt là chuẩn hóa dữ liệu ở playbook/role trước rồi giữ template tập trung vào cách trình bày.

Ví dụ, có thể tạo danh sách backend được bật bằng filter Ansible:

~~~yaml
- name: Chọn các backend đang bật
  ansible.builtin.set_fact:
    enabled_backends: >-
      {{
        upstream_servers
        | selectattr('enabled', 'equalto', true)
        | list
      }}
~~~

Và mẫu đơn giản:

~~~jinja2
{% for backend in enabled_backends %}
server {{ backend.host }}:{{ backend.port }};
{% endfor %}
~~~

Nếu chỉ sử dụng danh sách một lần, lọc trực tiếp trong mẫu cũng hợp lý. Nếu nhiều template và task cùng dùng một tập backend, đặt phép biến đổi dữ liệu ở nơi tập trung sẽ giúp tránh lặp logic.

Không nên lạm dụng `set_fact` cho mọi phép biến đổi nhỏ: `set_fact` tạo biến trong ngữ cảnh host và có các quy tắc phạm vi/độ ưu tiên riêng. Hãy cân nhắc filter Jinja2 trực tiếp hoặc biến role được tính từ nguồn dữ liệu đã thống nhất.

### Dữ liệu của từng host vẫn là dữ liệu của host đó

Khi dùng `ansible.builtin.template` trong play `hosts: web`, cùng một `.j2` có thể được render nhiều lần với `hostvars`, `group_vars` và facts của từng host. Ví dụ:

~~~jinja2
# Config for inventory host {{ inventory_hostname }}
{% if ansible_facts['os_family'] == 'Debian' %}
package_name=nginx
{% else %}
package_name=requires-review
{% endif %}
~~~

Ví dụ này yêu cầu facts đã được thu thập. `inventory_hostname` là tên logic của host trong inventory, còn `ansible_facts['os_family']` là dữ liệu được thu thập từ host tương ứng. Jinja2 xử lý biểu thức ở control node nhưng không có nghĩa `ansible_facts` mô tả hệ điều hành của control node.

## 10. Ký tự đặc biệt, cấu trúc đích và bảo mật

### Không mọi đầu ra đều có cú pháp giống nhau

Một mẫu sinh Nginx, INI, JSON hoặc YAML phải tuân theo quy tắc của **định dạng đích**. Jinja2 không tự động escape mọi giá trị cho mọi ngôn ngữ cấu hình.

Ví dụ, khi tạo một giá trị JSON từ chuỗi có dấu ngoặc kép hoặc dấu xuống dòng, dùng filter phù hợp:

~~~jinja2
{"service": {{ service_name | to_json }}}
~~~

Nếu `service_name` chứa ký tự đặc biệt, `to_json` tạo biểu diễn JSON hợp lệ cho giá trị chuỗi. Không nên tự bao chuỗi trong dấu ngoặc kép rồi nối trực tiếp dữ liệu chưa được escape.

### Khi cần in nguyên ký hiệu Jinja2

Đôi khi đầu ra phải chứa literal `{{ variable }}` để một hệ thống khác xử lý sau. Có thể dùng `raw`:

~~~jinja2
{% raw %}
upstream_name={{ upstream_name }}
{% endraw %}
~~~

Khối này giữ nguyên biểu thức bên trong thay vì yêu cầu Ansible đánh giá nó. Chỉ dùng `raw` cho những đoạn thực sự cần giữ cú pháp Jinja2 literal.

### Bảo vệ dữ liệu nhạy cảm khi render

- Giữ mật khẩu, token và khóa trong Ansible Vault hoặc nguồn bí mật được kiểm soát; tránh đặt trực tiếp trong mẫu hoặc Git.
- Với tệp đích chứa bí mật, dùng quyền file phù hợp, thường hạn chế hơn `0644` của ví dụ cấu hình công khai.
- Hạn chế hiển thị `--diff`, `debug` hoặc log verbose khi nội dung được render có dữ liệu nhạy cảm; dùng `no_log: true` cho task phù hợp, đồng thời bảo vệ kết quả thực thi.
- Không để dữ liệu từ inventory hoặc API thiếu kiểm soát quyết định trực tiếp tên tệp hệ thống, cú pháp câu lệnh hay thông số bảo mật mà không xác minh.

## 11. Kiểm thử template trước khi triển khai diện rộng

Một quy trình có thể áp dụng trong dự án dùng role, inventory động và nhiều máy:

1. **Xác minh biến đầu vào:** bảo đảm danh sách đúng kiểu, có đủ trường, giá trị boolean chuẩn và ít nhất một phần tử khi ứng dụng yêu cầu.
2. **Render vào tệp thử:** dùng `localhost` hoặc môi trường kiểm thử để nhìn chính xác văn bản được tạo.
3. **Kiểm tra xuống dòng/indent:** đối chiếu với bản mẫu mong đợi và kiểm tra các dấu `{%-`, `-%}` tại những vị trí nguy cơ nối dòng.
4. **Kiểm tra cú pháp ứng dụng đích:** dùng bộ kiểm tra dành cho Nginx, YAML, JSON hoặc phần mềm nhận cấu hình, trên tệp/cấu trúc có thể kiểm tra phù hợp.
5. **Chạy `--check --diff` trên tập host nhỏ:** hiểu rằng kết quả phụ thuộc hỗ trợ của module, khả năng đọc tệp đích và chính sách bảo vệ bí mật.
6. **Triển khai và xác minh trạng thái thực tế:** kiểm tra handler, trạng thái dịch vụ và kết quả hoạt động sau thay đổi.

Với `ansible.builtin.template`, tùy chọn `validate` có thể giúp kiểm tra tệp tạm **trước khi thay tệp đích** khi bạn có lệnh xác minh nhận đường dẫn tệp và hỗ trợ placeholder `%s`. Lệnh kiểm tra phải phù hợp với **loại tệp được render**: một đoạn Nginx `upstream` rời không thể tùy tiện được kiểm tra như toàn bộ tệp cấu hình Nginx chính.

Trong quá trình thử, nên xác nhận hai lần render cùng đầu vào tạo kết quả như nhau. Nếu lần hai vẫn luôn báo `changed`, cần kiểm tra xem template có phụ thuộc thời gian hiện tại, dữ liệu không ổn định hoặc thứ tự phần tử thay đổi hay không.

## 12. Bài tập luyện vòng lặp, điều kiện và whitespace

Sử dụng dự án `ansible-jinja-demo` ở mục 6:

1. Chạy `ansible-playbook -i 'localhost,' -c local render.yml --check --diff` và xem nội dung được dự đoán.
2. Chạy thật để tạo `upstream-rendered.conf`; kiểm tra số dòng `server` và dấu chấm phẩy cuối mỗi dòng.
3. Đổi `enabled` của backend thứ ba thành `true`. Kiểm tra file có thêm một dòng và thứ tự backend còn đúng.
4. Đổi `backup` của backend thứ hai thành `false`; xác nhận chữ `backup` biến mất và không còn hai dấu cách liên tiếp không cần thiết.
5. Xóa trường `weight` của backend đầu tiên; kiểm tra điều kiện `is defined` giúp không sinh `weight=` rỗng.
6. Đổi tạm `trim_blocks: True` thành `False` trong chỉ thị đầu template rồi render lại. So sánh số dòng trống giữa các block và giải thích nguyên nhân.
7. Thử thêm dấu `-%}` tại cuối một block tag và quan sát dòng nào bị xóa hoặc bị nối. Khôi phục mẫu trước khi dùng thực tế.
8. Tắt `enabled` trên tất cả backend; xác nhận task `assert` chặn việc render cấu hình upstream rỗng.
9. Thêm hai backend theo thứ tự khác nhau, sau đó thử `sort(attribute='host')` nếu thứ tự không có ý nghĩa với ứng dụng; so sánh độ ổn định của diff.

Khi viết Jinja2 trong Ansible, hãy tách rõ **dữ liệu đầu vào**, **quy tắc lặp/điều kiện** và **định dạng đầu ra**. Dùng `for` và `if` để diễn đạt cấu hình cần sinh; dùng `trim_blocks`, `lstrip_blocks` và dấu `-` đúng chỗ để kiểm soát khoảng trắng; cuối cùng luôn quan sát **tệp đã render** và kiểm tra cú pháp ứng dụng trước khi triển khai nhiều máy.
