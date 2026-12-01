# Nội suy biến và phân biệt biểu thức với văn bản mẫu trong Ansible Jinja2

## 1. Từ giá trị cố định đến cấu hình phụ thuộc từng máy

Một playbook thường được dùng cho nhiều host nhưng mỗi host có tên miền, cổng dịch vụ, đường dẫn hoặc môi trường khác nhau. Nếu viết cứng từng giá trị vào task, người vận hành phải sao chép hoặc sửa playbook mỗi khi thêm máy. **Jinja2** giúp Ansible lấy dữ liệu từ các biến đã biết, đánh giá biểu thức và tạo nội dung phù hợp với từng host.

Ví dụ, một task có thông báo:

```yaml
msg: "Đang cấu hình {{ inventory_hostname }} trên cổng {{ app_port }}"
```

Nếu `inventory_hostname=web01` và `app_port=8080`, thông báo sẽ trở thành:

```text
Đang cấu hình web01 trên cổng 8080
```

Ở đây, các đoạn chữ **"Đang cấu hình"**, **"trên cổng"** là **văn bản mẫu (literal text)** được giữ nguyên, còn phần trong `{{ ... }}` là **biểu thức** được đánh giá rồi chèn giá trị vào vị trí tương ứng.

Bài học thuộc chương **Jinja2** của mô-đun `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`. Kiến thức nội suy này được dùng xuyên suốt khi viết inventory, biến, playbook, module, roles/collections, dựng file cấu hình, bảo vệ dữ liệu bằng Vault và kiểm tra thay đổi trước khi vận hành nhiều máy.

Sau bài này, bạn có thể:

1. Phân biệt văn bản cố định, biến và biểu thức Jinja2.
2. Biết lúc nào phải dùng `{{ ... }}`, lúc nào phải viết biểu thức trực tiếp.
3. Dùng bộ lọc, phép so sánh, phép chọn điều kiện và cú pháp truy cập dữ liệu một cách rõ ràng.
4. Viết file `.j2` chứa văn bản, nội suy biến, nhánh `if` và vòng lặp `for`.
5. Giữ nguyên các dấu `{{ ... }}` khi file đầu ra cũng có cú pháp tương tự Jinja2.
6. Tránh lỗi YAML, biến chưa được định nghĩa và rò rỉ bí mật trong output.

## 2. Ansible diễn giải YAML và Jinja2 ở những giai đoạn nào?

Ansible nhận một playbook YAML để biết sẽ chạy task nào, trên host nào. Trong các trường hỗ trợ templating, Ansible đánh giá biểu thức Jinja2 **ở control node**, dùng biến của host đang được xử lý và chỉ gửi tham số hoặc nội dung đã được chuẩn bị tới managed node.

```mermaid
flowchart LR
    A["Playbook YAML<br/>và file .j2"] --> B["Phân tích cấu trúc YAML<br/>và xác định ngữ cảnh"]
    C["Inventory / host_vars / group_vars<br/>facts, vars, register"] --> D["Đánh giá Jinja2<br/>trên control node"]
    B --> D
    D --> E["Tham số task hoặc<br/>file cấu hình đã render"]
    E --> F["Module làm việc với<br/>managed node"]
```

Điều này kéo theo ba hệ quả:

- Máy được quản lý thường **không cần cài Jinja2** để nhận một file do `ansible.builtin.template` dựng. Jinja2 nằm phía control node.
- Biến `inventory_hostname` và các biến thuộc host được dùng để render **theo ngữ cảnh từng host**. Hai máy có thể nhận hai file đầu ra khác nhau từ cùng một file mẫu.
- File mẫu chỉ có thể dùng những giá trị đã sẵn có ở thời điểm render. Nếu cần `ansible_facts` từ managed node, phải bảo đảm facts đã được thu thập hoặc có sẵn; nếu task đặt `gather_facts: false` mà không có dữ liệu tương ứng, truy cập facts có thể lỗi.

Đừng hiểu Jinja2 như một cơ chế phát sinh tự động các task mới từ văn bản. **Playbook là cấu trúc YAML mà Ansible phân tích**; các vòng lặp và nhánh ở cấp task dùng keyword của Ansible như `loop` và `when`, trong khi khối Jinja2 `{% for %}` hoặc `{% if %}` phù hợp để điều khiển **nội dung của file template**.

## 3. Bốn loại thành phần trong một file mẫu

Jinja2 có các dấu phân cách mang ý nghĩa khác nhau:

| Cú pháp | Vai trò | Ví dụ | Kết quả |
| --- | --- | --- | --- |
| Văn bản thường | Giữ nguyên chữ và ký tự, trừ các phần được đánh dấu để Jinja2 xử lý | `server=web01` | Dòng chữ tương ứng |
| `{{ ... }}` | **Biểu thức xuất giá trị** vào vị trí đang viết | `port={{ app_port }}` | `port=8080` |
| `{% ... %}` | **Câu lệnh điều khiển template** như `if`, `for`, `set` | `{% if enabled %}...{% endif %}` | Quyết định đoạn văn bản nào xuất hiện |
| `{# ... #}` | **Chú thích của Jinja2**, không xuất ra file sau render | `{# lý do chọn cổng #}` | Không có chữ tương ứng trong output |

Ví dụ một file template nhỏ:

```jinja2
{# File cấu hình dựng riêng cho mỗi máy #}
server_name = {{ app_name }}
port = {{ app_port }}
{% if enable_metrics %}
metrics = on
{% else %}
metrics = off
{% endif %}
```

Giả sử:

```yaml
app_name: payment-api
app_port: 8080
enable_metrics: true
```

Văn bản kết quả có dạng:

```ini
server_name = payment-api
port = 8080
metrics = on
```

Lưu ý: chú thích `{# ... #}` bị loại khỏi file cuối, nhưng chú thích bắt đầu bằng `#` theo định dạng file cấu hình đích **không tự động là chú thích Jinja2**. Chẳng hạn `# Managed by Ansible` trong template vẫn là một dòng văn bản được ghi vào file.

## 4. Nội suy biến khác biểu thức như thế nào?

**Biến** là một tên trỏ đến giá trị, chẳng hạn `app_port`. **Biểu thức** có thể chỉ là tên biến hoặc kết hợp toán tử, truy cập key, bộ lọc và điều kiện.

Ví dụ dữ liệu:

```yaml
vars:
  app_name: api
  app_port: 8080
  environment: production
  app:
    owner: deploy
    domains:
      - api.example.invalid
      - admin.example.invalid
```

Các biểu thức minh họa:

| Viết trong `{{ ... }}` | Ý nghĩa | Kết quả minh họa |
| --- | --- | --- |
| `app_name` | Lấy giá trị biến | `api` |
| `app_port` | Lấy số cổng | `8080` |
| `app_port + 1` | Tính toán với biến số | `8081` |
| `app.owner` | Truy cập key trong mapping | `deploy` |
| `app['owner']` | Truy cập key bằng ngoặc vuông | `deploy` |
| `app.domains[0]` | Phần tử đầu của danh sách | `api.example.invalid` |
| `environment == 'production'` | So sánh, trả boolean | `True` |
| `'safe' if environment == 'production' else 'test'` | Biểu thức chọn một trong hai giá trị | `safe` |
| `app_name ~ '-service'` | Nối chuỗi | `api-service` |

Ví dụ nội suy một biểu thức tính toán:

```yaml
- name: In cổng phụ trợ của ứng dụng
  ansible.builtin.debug:
    msg: "Cổng phụ trợ: {{ app_port + 1 }}"
```

Với `app_port: 8080` là **số nguyên YAML**, phép cộng cho kết quả `8081`. Nếu cổng đến từ biến môi trường hoặc nguồn khác dưới dạng chuỗi `"8080"`, cần chuyển kiểu trước khi tính:

```yaml
msg: "Cổng phụ trợ: {{ (app_port | int) + 1 }}"
```

Đây là lý do phải phân biệt **giá trị**, **kiểu dữ liệu** và **cách hiển thị giá trị thành văn bản**.

### Lúc nào biến chỉ là chữ?

So sánh:

```yaml
# Không nội suy: giá trị là chữ app_name
msg: "Tên ứng dụng là app_name"

# Có nội suy: đọc giá trị của biến app_name
msg: "Tên ứng dụng là {{ app_name }}"
```

Ansible **không tự thay mọi từ giống tên biến** bằng giá trị. Phải có dấu nội suy đúng tại trường hỗ trợ templating hoặc phải ở trong một ngữ cảnh vốn đã yêu cầu biểu thức thuần.

## 5. Hai ngữ cảnh quan trọng: trường cần {{ }} và trường không cần

Trong Ansible, không thể áp dụng máy móc quy tắc “ở đâu cũng bao `{{ ... }}`”.

**Ngữ cảnh nội suy giá trị**: `msg`, `path`, `dest`, `url` và nhiều tham số module nhận giá trị có template. Muốn lấy biến để ghép nội dung, thông thường dùng `{{ ... }}`.

```yaml
- name: Hiển thị đường dẫn log theo ứng dụng
  ansible.builtin.debug:
    msg: "Log của {{ app_name }}: /var/log/{{ app_name }}/"
```

**Ngữ cảnh biểu thức trực tiếp**: `when`, `failed_when`, `changed_when`, `until` đã yêu cầu Ansible đánh giá điều kiện Jinja2. Vì vậy **không** thêm `{{ ... }}`:

```yaml
- name: Kiểm tra điều kiện chỉ áp dụng cho production
  ansible.builtin.debug:
    msg: "Host này thuộc production"
  when: environment == 'production'
```

Viết `when: "{{ environment == 'production' }}"` là dạng nên tránh: Ansible có thể cảnh báo về dấu templating trong một biểu thức điều kiện, và có thể phát sinh cách diễn giải gây nhầm lẫn.

| Trường hoặc ngữ cảnh | Viết đúng | Giải thích |
| --- | --- | --- |
| `debug.msg` | `msg: "Cổng {{ app_port }}"` | Nội suy thành nội dung thông báo |
| `template.dest` | `dest: "/etc/{{ app_name }}/app.ini"` | Nội suy trong đường dẫn |
| `when` | `when: environment == 'production'` | Biểu thức điều kiện trực tiếp |
| `changed_when` | `changed_when: result.rc == 3` | Biểu thức điều kiện trực tiếp |
| `failed_when` | `failed_when: result.rc != 0` | Biểu thức điều kiện trực tiếp |
| `until` | `until: health_result.status == 200` | Biểu thức điều kiện được đánh giá khi thử lại |
| `loop` | `loop: "{{ package_names }}"` | Truyền giá trị danh sách vào keyword loop |
| `register` | `register: health_result` | Đặt **tên biến** sẽ được tạo, không nội suy tên |
| `assert.that` | `- app_port \| int > 0` | Một điều kiện, không cần bọc `{{ }}` |

Ví dụ ghép nội suy và điều kiện trong cùng một task:

```yaml
- name: Chỉ in cổng khi host thuộc production
  ansible.builtin.debug:
    msg: "Cổng đang dùng: {{ app_port }}"
  when:
    - environment == 'production'
    - (app_port | int) > 0
```

Để kiểm tra chính xác một keyword có hỗ trợ templating không, dùng:

```bash
ansible-doc -t keyword when
ansible-doc -t keyword loop
ansible-doc -t keyword register
```

Theo tài liệu Ansible, thông tin của keyword có thể cho biết nó dùng **explicit templating** (cần dấu nội suy), **implicit templating** (đã nhận biểu thức) hay thuộc loại **static** (giữ nguyên văn bản). Đây là cách tra cứu an toàn khi gặp keyword ít dùng.

## 6. Dấu nháy của YAML không phải dấu thoát Jinja2

Trước khi được Ansible xử lý, playbook phải là **YAML hợp lệ**. Khi giá trị YAML bắt đầu bằng `{{ ... }}`, nên đặt **toàn bộ giá trị** trong dấu nháy:

```yaml
# Sai: YAML có thể hiểu {{ là cú pháp mapping và báo lỗi
app_path: {{ base_dir }}/myapp

# Đúng: YAML đọc đây là một chuỗi, Ansible sẽ nội suy sau
app_path: "{{ base_dir }}/myapp"
```

Phân biệt hai tầng:

1. Dấu nháy `"..."` hoặc `'...'` là cú pháp **YAML** để đóng gói một scalar.
2. `{{ ... }}` là cú pháp **Jinja2** bên trong scalar đã đọc.

Vì vậy **đặt dấu nháy không có nghĩa là khóa nội suy**. Ví dụ:

```yaml
msg: "{{ app_name }}"
```

vẫn tham chiếu tới biến `app_name`. Nếu muốn thật sự xuất chữ `{{ app_name }}`, phải dùng kỹ thuật giữ nguyên dấu trong phần sau.

Khi nội suy có so sánh chuỗi, chọn cách nháy sao cho dễ đọc:

```yaml
msg: "{{ 'production' if environment == 'production' else 'non-production' }}"
```

Với YAML dạng `|` hoặc `>`, đó là **kiểu biểu diễn chuỗi nhiều dòng của YAML**, không phải dấu mở/đóng khối Jinja2:

```yaml
- name: Hiển thị thông báo nhiều dòng
  ansible.builtin.debug:
    msg: |
      Ứng dụng: {{ app_name }}
      Môi trường: {{ environment }}
      Cổng: {{ app_port }}
```

Trong `|`, các dấu xuống dòng được giữ lại; trong `>`, nhiều lần xuống dòng đơn được gộp thành khoảng trắng theo quy tắc YAML. Phần `{{ ... }}` trong hai loại chuỗi vẫn được Ansible nội suy.

### Kiểu dữ liệu không đồng nghĩa cách chuỗi được hiển thị

`app_port: 8080` là số; `app_port: "8080"` là chuỗi YAML. Khi nhúng vào file văn bản, cả hai đều có thể hiện thành chữ `8080`. Nhưng khi so sánh số, phải dùng đúng kiểu:

```yaml
when: (app_port | int) >= 1024
```

Trong những chỗ cần trả về danh sách hoặc mapping cho module/keyword, cần giữ giá trị có kiểu tương ứng. `ansible.builtin.template` được thiết kế để **tạo file văn bản**; kết quả file sau render không phải một biến Python giữ nguyên kiểu dữ liệu. Cách bảo toàn kiểu trong biểu thức Ansible còn phụ thuộc ngữ cảnh và phiên bản; hãy xem dữ liệu thực tế thay vì dựa vào hình thức dấu nháy.

## 7. Bộ lọc và kiểm tra điều kiện trong biểu thức

Jinja2 hỗ trợ **filters** qua dấu `|` và **tests** qua từ `is`. Ansible bổ sung nhiều filter/test phục vụ tự động hóa.

| Biểu thức | Công dụng | Ví dụ kết quả |
| --- | --- | --- |
| `app_name \| upper` | Chuyển thành chữ hoa | `API` |
| `app_name \| lower` | Chuyển thành chữ thường | `api` |
| `app_name \| default('unknown')` | Giá trị thay thế nếu biến chưa định nghĩa | `api` nếu đã có biến |
| `missing_var \| default('unknown')` | Giữ playbook xử lý được biến thiếu | `unknown` |
| `app_port \| int` | Chuyển sang số nguyên | `8080` |
| `app.domains \| join(', ')` | Nối danh sách thành chuỗi | `api.example.invalid, admin.example.invalid` |
| `app.domains \| length` | Đếm phần tử | `2` |
| `app_name is defined` | Kiểm tra biến có tồn tại | `true` |
| `app_port is number` | Kiểm tra giá trị là số | Phụ thuộc kiểu đầu vào |

Ví dụ:

```yaml
- name: Hiển thị tên ứng dụng dạng chuẩn hóa
  ansible.builtin.debug:
    msg: "service-{{ app_name | lower }}"

- name: Chỉ chạy khi đã khai báo cổng
  ansible.builtin.debug:
    msg: "Cổng hợp lệ: {{ app_port }}"
  when:
    - app_port is defined
    - (app_port | int) > 0
```

Hãy phân biệt `default('unknown')` và `default('unknown', true)`:

- Dạng thứ nhất thay giá trị **khi biến không được định nghĩa**.
- Dạng thứ hai còn thay khi giá trị được coi là **falsy**, chẳng hạn chuỗi rỗng, `false` hoặc `0`.

Điều này có thể gây sai nghiệp vụ: nếu `max_connections: 0` là giá trị được phép và có ý nghĩa, dùng `default(100, true)` sẽ vô tình đổi nó thành `100`.

### Tránh việc lồng dấu {{ }} bên trong dấu {{ }}

Ví dụ sau **sai**:

```jinja2
{{ app_{{ environment }} }}
```

Để chọn giá trị động, ưu tiên dùng một mapping:

```yaml
vars:
  ports_by_environment:
    production: 8080
    staging: 8081
  environment: production
```

```jinja2
{{ ports_by_environment[environment] }}
```

Biểu thức trong ví dụ trả về `8080`. Nếu thật sự cần đọc tên biến được ghép động, dùng cơ chế truy cập biến phù hợp và có kiểm soát, chẳng hạn `lookup('ansible.builtin.vars', 'port_' ~ environment)`, nhưng cấu trúc mapping thường rõ ràng và dễ kiểm chứng hơn.

## 8. File .j2: nơi văn bản mẫu và biểu thức cùng tồn tại

Giả sử cần tạo file cấu hình `/etc/myapp/app.ini` trên hai web server. Mỗi host có tên miền riêng nhưng dùng cùng cấu trúc file. Ví dụ hoàn chỉnh gồm ba tệp trong **một thư mục thực hành** trên control node:

```text
ansible-lab/
├── inventory.yml
├── site.yml
└── templates/
    └── app.ini.j2
```

### 8.1. Inventory cung cấp dữ liệu theo host

File `inventory.yml`:

```yaml
---
all:
  children:
    web:
      hosts:
        web01:
          ansible_host: 192.0.2.11
          app_domain: web01.example.invalid
        web02:
          ansible_host: 192.0.2.12
          app_domain: web02.example.invalid
```

Các IP `192.0.2.x` và domain `example.invalid` được dùng cho tài liệu. Hãy thay bằng địa chỉ và tên miền của môi trường thử nghiệm được phép quản lý khi chạy thật.

### 8.2. File template giữ phần chữ và nội suy phần động

File `templates/app.ini.j2`:

```jinja2
# Managed by Ansible
[server]
name = {{ inventory_hostname }}
domain = {{ app_domain }}
port = {{ app_port }}
mode = {{ 'safe' if environment == 'production' else 'test' }}

[features]
{% for feature in enabled_features %}
{{ feature }} = true
{% endfor %}
```

Đọc như sau:

- `# Managed by Ansible`, `[server]` và các dấu `=` là **văn bản mẫu**.
- `{{ inventory_hostname }}`, `{{ app_domain }}` và `{{ app_port }}` chèn giá trị của host hiện tại.
- `{{ 'safe' if ... else 'test' }}` là **một biểu thức chọn** và xuất một giá trị, không phải khối điều khiển.
- `{% for feature in enabled_features %}` và `{% endfor %}` điều khiển việc lặp **dòng văn bản** trong file đầu ra. Chúng không tạo vòng lặp task Ansible.

### 8.3. Playbook render file trên control node rồi chuyển tới host

File `site.yml`:

```yaml
---
- name: Triển khai cấu hình myapp theo từng máy web
  hosts: web
  gather_facts: false
  become: true
  vars:
    environment: production
    app_port: 8080
    enabled_features:
      - audit
      - metrics

  tasks:
    - name: Bảo đảm thư mục cấu hình myapp tồn tại
      ansible.builtin.file:
        path: /etc/myapp
        state: directory
        owner: root
        group: root
        mode: '0755'

    - name: Dựng file app.ini theo biến riêng của từng host
      ansible.builtin.template:
        src: templates/app.ini.j2
        dest: /etc/myapp/app.ini
        owner: root
        group: root
        mode: '0644'
```

Ở đây, module `ansible.builtin.template` sử dụng file `.j2` trên **control node**, render bằng Jinja2, rồi chuyển file văn bản đã tạo sang managed node. Các task thao tác file đích yêu cầu máy Linux/Unix có quyền phù hợp. Lệnh `become: true` cần chính sách nâng quyền được cấu hình sẵn.

Đầu ra mong đợi của `web01`, trình bày giản lược (số dòng trống thực tế phụ thuộc quy tắc whitespace):

```ini
# Managed by Ansible
[server]
name = web01
domain = web01.example.invalid
port = 8080
mode = safe

[features]
audit = true
metrics = true
```

Với `web02`, hai dòng `name` và `domain` sẽ thay đổi theo host, trong khi các phần văn bản chung vẫn giữ nguyên.

### Khi nào cần template, khi nào chỉ cần copy?

| Công cụ | Mục đích | Ví dụ |
| --- | --- | --- |
| `ansible.builtin.template` | Dựng nội dung file **có cấu trúc Jinja2** hoặc biến phụ thuộc host | `app.ini.j2` chứa `{{ app_domain }}` |
| `ansible.builtin.copy` | Sao chép nội dung file hay file nguồn; thích hợp với file cố định | Một chứng chỉ công khai hoặc file tĩnh đã được chuẩn bị |
| `ansible.builtin.debug` | Quan sát giá trị hoặc thông báo đã nội suy khi học và gỡ lỗi | `msg: "Host {{ inventory_hostname }}"` |

`copy` có tham số `content` nhận một giá trị có thể được Ansible templating, nhưng khi xây file cấu hình có nhiều biến, câu lệnh điều kiện và vòng lặp, `template` là lựa chọn rõ ràng hơn và dễ bảo trì.

## 9. Khối if và for trong file mẫu khác khi và loop của playbook

Trong file `.j2`, dùng khối Jinja2 để quyết định **văn bản sẽ được render**:

```jinja2
{% if environment == 'production' %}
level = warning
{% else %}
level = debug
{% endif %}
```

Trong playbook YAML, dùng `when` để quyết định **task nào được chạy**:

```yaml
- name: Chỉ hiển thị cảnh báo ở production
  ansible.builtin.debug:
    msg: "Cần duyệt thay đổi production"
  when: environment == 'production'
```

Trong file `.j2`, dùng `for` để tạo nhiều **dòng cấu hình**:

```jinja2
{% for address in backend_addresses %}
server = {{ address }}
{% endfor %}
```

Trong playbook YAML, dùng `loop` để gọi module nhiều lần:

```yaml
- name: Bảo đảm các gói công cụ đã được cài đặt
  ansible.builtin.package:
    name: "{{ item }}"
    state: present
  loop:
    - curl
    - git
```

Không đặt `{% for %}` hoặc `{% if %}` ở ngoài các task YAML như cách viết template để mong tự động sinh danh sách task. Những keyword `when`, `loop`, `block` và `include_tasks` là cơ chế điều phối phù hợp của Ansible.

## 10. Khi muốn giữ nguyên dấu {{ }} ở file đầu ra

Không phải mọi chuỗi trông giống Jinja2 đều là biểu thức cần nội suy. Một số file cấu hình của hệ thống khác cũng dùng cặp `{{ ... }}` làm placeholder. Khi Ansible render file đó, nếu không xử lý, Jinja2 có thể cố đọc placeholder như tên biến rồi báo lỗi hoặc tạo nội dung sai.

Ví dụ muốn file đích chứa nguyên văn:

```text
upstream_label = {{ downstream_label }}
```

Trong file `.j2`, dùng khối **`raw`**:

```jinja2
{% raw %}
upstream_label = {{ downstream_label }}
{% endraw %}
```

Sau render, output sẽ giữ nguyên `{{ downstream_label }}`. Bạn cũng có thể dùng `raw` chỉ cho một đoạn ngắn:

```jinja2
upstream_label = {% raw %}{{ downstream_label }}{% endraw %}
```

**Lưu ý:** `raw` thuộc cú pháp **của file Jinja2 đang render**, không phải cách đánh dấu toàn bộ playbook YAML là literal. Với dữ liệu biến Ansible cần giữ nguyên ký tự templating, có thể dùng tag YAML `!unsafe`:

```yaml
vars:
  downstream_placeholder: !unsafe "{{ downstream_label }}"
```

`!unsafe` đánh dấu giá trị không được Ansible tiếp tục templating, thích hợp khi nội dung nhận từ hệ thống khác là dữ liệu thuần hoặc chứa ký tự giống template. Nó có ý nghĩa bảo vệ rộng hơn việc chỉ thoát một đoạn Jinja2 trong một file mẫu. Cần phân biệt rõ **nơi dữ liệu được khai báo**, **nơi file `.j2` được render** và **giá trị literal cần giữ lại**.

Một lựa chọn khác khi toàn bộ file cấu hình đích dùng nhiều ký hiệu `{{ }}` là đổi dấu phân cách của module `ansible.builtin.template`, ví dụ cấu hình `variable_start_string` và `variable_end_string`. Nếu thay cặp dấu thành `[[ ... ]]` theo tham số module, file `.j2` sẽ dùng ký hiệu mới cho biến Ansible và có thể giữ nguyên những đoạn `{{ ... }}` của hệ thống đích. Cần kiểm tra phiên bản và cả các khối `{% ... %}` khi áp dụng cách này.

## 11. Khoảng trắng và xuống dòng cũng là một phần của template

Văn bản mẫu không chỉ có từ và số, mà còn có khoảng trắng, tab và dấu xuống dòng. Điều này đặc biệt quan trọng với file cấu hình có định dạng cố định, script hoặc file YAML được dựng từ template.

Ví dụ:

```jinja2
{% for backend in backend_addresses %}
server {{ backend }}
{% endfor %}
```

Jinja2 có các quy tắc xử lý newline cho khối `{% ... %}`. Trong `ansible.builtin.template`, `trim_blocks` mặc định được bật, nên một số dòng trống ngay sau khối có thể bị lược bỏ. Dấu `-%}` hoặc `{{-` dùng để yêu cầu cắt khoảng trắng trong các trường hợp cụ thể:

```jinja2
{% for backend in backend_addresses -%}
server {{ backend }}
{% endfor %}
```

Không nên thêm dấu `-` cho mọi khối một cách máy móc: cắt khoảng trắng quá mạnh có thể nối hai dòng hoặc làm hỏng cú pháp file đích. Hãy so sánh file sau render với định dạng mà ứng dụng thực sự chấp nhận.

Với các file có cú pháp nhạy cảm (Nginx, YAML, INI, JSON...), nên:

- Tách điều kiện và vòng lặp thành các đoạn template dễ đọc.
- Dùng filter phù hợp để định dạng dữ liệu trước khi nội suy.
- Kiểm tra nội dung diff và dùng validator của phần mềm đích nếu có.

## 12. Lỗi thường gặp: nguyên nhân và cách sửa

| Biểu hiện | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| YAML báo lỗi ngay tại dòng bắt đầu bằng `{{` | Giá trị Jinja2 không được bọc dấu nháy | Viết `path: "{{ base_dir }}/app"` |
| File đầu ra có chữ `app_name` thay vì giá trị biến | Đó chỉ là văn bản thường | Dùng `{{ app_name }}` khi muốn nội suy |
| Cảnh báo về templating delimiters trong `when` | Đã dùng `{{ ... }}` trong biểu thức điều kiện trực tiếp | Dùng `when: environment == 'production'` |
| `'variable' is undefined` | Biến chưa khai báo, scope sai hoặc key sai tên | Kiểm tra inventory, `vars`, `register` và `is defined` |
| Lỗi nối số và chuỗi hoặc so sánh sai | Dữ liệu có kiểu khác mong đợi | Dùng `\| int` hoặc phép chuyển kiểu phù hợp |
| `default(...)` che mất giá trị `0` hợp lệ | Dùng `default(x, true)` khi `0`/`false` có ý nghĩa | Dùng `default(x)` hoặc điều kiện cụ thể |
| File cấu hình đích cần literal `{{ token }}` nhưng Ansible cố render | Cú pháp trùng với Jinja2 | Dùng `raw`, `!unsafe` hoặc đổi delimiters theo ngữ cảnh |
| Dùng `{% for %}` để tạo task trong playbook YAML | Nhầm template văn bản với cơ chế lặp task | Dùng `loop`, `include_tasks` hoặc cơ chế Ansible phù hợp |
| File render có dòng trống hoặc dính dòng | Quy tắc `trim_blocks`/`-%}` hoặc YAML scalar | Kiểm tra output thực và điều chỉnh whitespace |
| Tham chiếu `ansible_facts` báo thiếu | Facts chưa được gather hoặc thiếu trong cache | Bật `gather_facts` khi cần, hoặc lấy facts tại bước thích hợp |
| In lộ token qua `debug.msg` | Nội suy trực tiếp dữ liệu bí mật vào output | Giữ bí mật trong Vault/secret store; dùng `no_log` và hạn chế debug |

### Ba lỗi rất dễ trộn lẫn

**Lỗi YAML** xảy ra trước khi Ansible đánh giá đúng một task. Ví dụ giá trị bắt đầu bằng `{{` mà không có dấu nháy có thể bị parser đọc như mapping.

**Lỗi Jinja2** xảy ra khi biểu thức không hợp lệ, biến chưa có hoặc kiểu dữ liệu không phù hợp. Ví dụ `{{ app_{{ env }} }}` sai vì không thể xếp chồng cặp dấu nội suy.

**Lỗi ứng dụng đích** xảy ra khi file đã render thành công nhưng phần mềm không chấp nhận nội dung. Ví dụ render ra cấu hình Nginx có cú pháp sai vẫn có thể được ghi nếu không có bước kiểm tra phù hợp. Ba tầng lỗi cần được chẩn đoán riêng.

## 13. Kiểm tra trước khi áp dụng thay đổi trên nhiều máy

Với bộ tệp ví dụ ở phần 8, bạn có thể bắt đầu bằng:

```bash
# Xác nhận playbook là YAML hợp lệ và cú pháp playbook đọc được
ansible-playbook -i inventory.yml site.yml --syntax-check

# Xác nhận host nào được chọn, chưa cần kết nối máy đích
ansible-playbook -i inventory.yml site.yml --list-hosts

# Dự báo những thay đổi mà module hỗ trợ và quan sát nội dung diff
ansible-playbook -i inventory.yml site.yml --check --diff

# Triển khai thử trên một máy trước khi mở rộng phạm vi
ansible-playbook -i inventory.yml site.yml --limit web01
```

`--syntax-check` không chứng minh biến template có đủ ở mọi host và cũng không bảo đảm file đích hợp lệ với ứng dụng. `--list-hosts` chỉ xác nhận phạm vi. `--check` và `--diff` phụ thuộc mức hỗ trợ của module, môi trường và điều kiện của host. Cần kiểm tra riêng nội dung file và tính hợp lệ của cấu hình ứng dụng trước khi rollout hàng loạt.

Lệnh `--diff` có thể xuất nội dung file cấu hình lên terminal hoặc log CI. Nếu template chứa dữ liệu nhạy cảm, phải kiểm soát log, thiết kế chế độ xem thay đổi phù hợp và dùng `no_log: true` với task cần bảo vệ.

Đối với các công cụ có hỗ trợ kiểm tra file, tham số `validate` của `ansible.builtin.template` có thể dùng để chạy trình kiểm tra với một đường dẫn file tạm thông qua placeholder `%s` trước khi ghi đè file đích. Chỉ dùng validator thực sự có sẵn trên managed node và kiểm tra đúng định dạng ứng dụng.

## 14. Bài thực hành tự kiểm chứng

Thực hành trên một control node có Ansible và hai managed node thử nghiệm, hoặc chỉ soạn/đối chiếu nội dung nếu chưa có môi trường chạy:

1. **Phân biệt literal và nội suy:** tạo hai thông báo `"Host inventory_hostname"` và `"Host {{ inventory_hostname }}"`. Dự đoán chuỗi nào bị thay bằng tên host.
2. **Đọc biểu thức:** với `app_port: 8080`, giải thích vì sao `{{ (app_port | int) + 1 }}` cho ra `8081`, còn `app_port + 1` viết như văn bản thuần sẽ không tự tính.
3. **Kiểm tra YAML:** thử hai cách khai báo `app_path` ở phần 6; giải thích vì sao phải đặt dấu nháy cho giá trị mở đầu bằng `{{`.
4. **Điều kiện:** viết một task chỉ chạy trên `environment=production`, dùng `when` mà không thêm `{{ ... }}`.
5. **Dựng file:** sử dụng `inventory.yml`, `site.yml` và `templates/app.ini.j2` ở phần 8. So sánh file đầu ra của `web01` và `web02`, chỉ ra phần giữ nguyên và phần được nội suy.
6. **Khối điều khiển:** bổ sung feature `tracing` vào `enabled_features` rồi dự đoán dòng mới mà vòng lặp `{% for %}` tạo ra.
7. **Văn bản literal:** thêm một dòng đích cần giữ nguyên `{{ downstream_label }}`; dùng khối `raw` trong template và xác minh dấu vẫn xuất hiện.
8. **Xử lý biến thiếu:** xóa `app_domain` ở một host trong bản sao inventory, ghi nhận loại lỗi rồi chọn cách xử lý phù hợp: bắt buộc có biến hoặc dùng `default('unknown.example.invalid')` cho môi trường thử nghiệm.
9. **An toàn:** thảo luận vì sao không đưa token/Vault secrets vào `debug` và output `--diff` dù biểu thức Jinja2 có thể nội suy được chúng.

**Tiêu chí đạt:** bạn giải thích được sự khác nhau giữa văn bản mẫu và biểu thức, biết khi nào cần dấu `{{ ... }}`, đọc được `when` không có dấu nội suy, và tự tạo được file `.j2` có biến cùng điều kiện/vòng lặp mà không làm hỏng cú pháp YAML hoặc file đích.

## 15. Tài liệu tham khảo chính thức

- [Ansible — Templating (Jinja2)](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_templating.html): môi trường render và cách dùng template trên control node.
- [Ansible — Using variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html): tham chiếu biến và dấu nháy khi YAML bắt đầu bằng `{{ ... }}`.
- [Ansible — Conditionals](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_conditionals.html): điều kiện `when` là biểu thức Jinja2 trực tiếp.
- [Ansible — FAQ: when to use Jinja2 braces](https://docs.ansible.com/projects/ansible/latest/reference_appendices/faq.html): trường cần dấu nội suy, trường không cần và lỗi lồng dấu.
- [Ansible — ansible.builtin.template](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/template_module.html): file `.j2`, tùy chọn delimiters, whitespace và `validate`.
- [Ansible — Advanced playbook syntax](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_advanced_syntax.html): tag `!unsafe` cho dữ liệu cần giữ nguyên.
- [Jinja — Template Designer Documentation](https://jinja.palletsprojects.com/en/stable/templates/): biểu thức, cú pháp `if`, `for`, `raw`, comments và whitespace.
