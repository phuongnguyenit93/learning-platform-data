# Quản lý kiểu dữ liệu gốc và tránh nội suy Jinja lồng trong biểu thức

## 1. Mục tiêu: dữ liệu đúng kiểu, biểu thức Jinja2 đúng một lớp

Ansible kết hợp inventory, biến YAML, playbook, roles, collections và Jinja2 để tạo cấu hình cho từng máy đích. Trong quy trình đó, một giá trị có thể bắt đầu là **số nguyên**, **boolean**, **danh sách** hoặc **dictionary**, rồi được đưa qua biểu thức Jinja2 trước khi đến module. Nếu viết sai kiểu dữ liệu, task có thể hoạt động khác dự kiến: chuỗi `"false"` được hiểu khác boolean `false`, một danh sách biến thành chuỗi hiển thị, hoặc bộ lọc số nguyên nhận giá trị không hợp lệ.

Một lỗi khác là **nội suy Jinja lồng trong biểu thức**: đặt `{{ ... }}` bên trong một biểu thức `{{ ... }}` khác, hoặc chèn dấu nội suy vào điều kiện `when` vốn đã là biểu thức. Cách viết này gây lỗi cú pháp, cảnh báo, kết quả khó đoán hoặc khiến người đọc tưởng Ansible cần hai lượt render.

Sau bài học, người học có thể:

- Nhận biết giá trị gốc trong YAML và phân biệt nó với chuỗi văn bản sau khi dựng template.
- Chọn đúng cú pháp cho **giá trị module**, **điều kiện `when`**, **vòng lặp `loop`** và **tệp template `.j2`**.
- Truy cập dictionary, danh sách và `hostvars` bằng một biểu thức Jinja2, không lồng `{{ }}`.
- Dùng `type_debug`, `assert` và các bộ lọc ép kiểu để kiểm soát input trước khi thực thi.
- Nhận diện rủi ro khi sử dụng biến từ inventory, role, Vault và dữ liệu bên ngoài có kiểu không như mong đợi.

**Quy tắc xuyên suốt:** khai báo dữ liệu theo kiểu tự nhiên của YAML, biểu diễn một phép tính Jinja2 trong **một biểu thức**, và chỉ chuyển sang chuỗi khi đích thực sự cần văn bản.

## 2. Ba giai đoạn khác nhau: YAML → Jinja2 → module

```mermaid
flowchart LR
    A["Nguồn dữ liệu: inventory, vars, role defaults, facts"]
    B["YAML parse: bool, int, list, dict, string"]
    C["Ansible/Jinja2: tính toán theo host và task"]
    D["Module nhận tham số và kiểm tra kiểu"]
    E["Trạng thái máy đích / kết quả task"]
    F["template .j2: xuất văn bản cho tệp cấu hình"]
    A --> B --> C
    C --> D --> E
    C --> F
```

Các bước này liên quan nhưng không giống nhau:

1. **YAML parser** đọc `true` thành boolean, `8080` thành số, `[80, 443]` thành danh sách và `{host: web01}` thành mapping.
2. **Ansible/Jinja2** giải quyết biến và thực hiện biểu thức trong ngữ cảnh của host/task; ví dụ chọn `ports[environment]` hoặc lọc `app_port | int`. Cách bảo toàn kiểu sau khi render có thể phụ thuộc phiên bản `ansible-core`, nơi dùng biểu thức và plugin/module.
3. **Module** tiếp nhận tham số theo đặc tả riêng, có thể kiểm tra/chuyển đổi kiểu; còn module `ansible.builtin.template` tạo ra **tệp văn bản**, nên cuối cùng nội dung bên trong file là chuỗi ký tự.

Không thể suy ra kiểu cuối cùng **chỉ từ việc có dấu nháy** ở đoạn YAML chứa Jinja2. Chẳng hạn `port: "{{ requested_port | int }}"` phải có dấu nháy để YAML phân tích đúng ký tự `{{`, nhưng điều đó không đủ để kết luận module nhận một chuỗi hay một số trong mọi phiên bản/ngữ cảnh. Khi kiểu thực sự quan trọng, hãy kiểm tra bằng `type_debug` và xác minh interface của module đang dùng.

### 2.1. Bảng kiểu dữ liệu YAML

```yaml
---
app_enabled: true             # boolean
maintenance_enabled: false    # boolean
app_port: 8080                # integer
ratio: 0.75                   # số thực
app_name: "catalog"           # chuỗi
port_as_text: "8080"          # chuỗi, khác integer 8080
disabled_as_text: "false"     # chuỗi, khác boolean false
allowed_ports: [8080, 8081]  # danh sách số nguyên
endpoints:                   # dictionary/map
  staging:
    host: "web.internal"
    port: 8080
  production:
    host: "web.example"
    port: 8443
optional_value: null         # null/None
```

| Nhu cầu | Nên khai báo | Tránh nhầm với |
| --- | --- | --- |
| Bật/tắt một tính năng | `app_enabled: false` | `app_enabled: "false"` là chuỗi |
| Cổng mạng | `app_port: 8080` | `app_port: "8080"` là chuỗi |
| Nhiều cổng | `allowed_ports: [8080, 8081]` | `"8080,8081"` là một chuỗi |
| Cấu hình theo môi trường | `endpoints: {staging: {port: 8080}}` | Chuỗi chứa cú pháp dictionary |
| Không có giá trị | `optional_value: null` | Chuỗi `"null"` |

Đặc biệt, **YAML inventory và tệp biến YAML** giúp duy trì kiểu rõ ràng. Trong inventory **INI**, cách phân tích giá trị ở dòng host có thể khác cách phân tích giá trị trong mục `[group:vars]`; nên tránh giả định một chuỗi như `false` luôn chuyển thành boolean giống YAML. Đối với biến cấu hình phức tạp, ưu tiên `group_vars/*.yml` hoặc `host_vars/*.yml`.

### 2.2. Sự thật về chuỗi `"false"`

Trong logic Jinja2 thông thường, một chuỗi không rỗng là giá trị **truthy** dù nội dung chữ của nó là `"false"`. Ansible có các cơ chế đánh giá điều kiện và ép kiểu riêng theo phiên bản, nhưng không nên dựa vào các chuyển đổi ngầm. Nếu ý định là boolean, hãy truyền boolean thật:

```yaml
vars:
  feature_enabled: false

tasks:
  - name: Chỉ chạy nếu tính năng được bật
    ansible.builtin.debug:
      msg: "Tính năng đã bật"
    when: feature_enabled
```

Nếu input bắt buộc đến từ chuỗi, kiểm tra tập giá trị hợp lệ trước khi dùng `| bool`. Ép kiểu tùy tiện không thay thế việc kiểm soát input, vì các giá trị khác thường có thể gây cảnh báo, lỗi hoặc chuyển đổi ngoài ý muốn.

## 3. `{{ ... }}` dùng ở đâu và không dùng ở đâu?

Hai dấu `{{` và `}}` là dấu **in một giá trị từ biểu thức** trong template Jinja2. Bên trong biểu thức, dùng trực tiếp tên biến, toán tử và filter. Một số trường trong playbook, đặc biệt các điều kiện, **đã được Ansible đánh giá như biểu thức Jinja2**, nên không cần và không nên thêm dấu `{{ }}`.

### 3.1. Giá trị module: dùng một cặp nội suy

```yaml
---
- name: Hiển thị endpoint đã chọn
  hosts: localhost
  connection: local
  gather_facts: false
  vars:
    environment: staging
    endpoints:
      staging:
        host: "127.0.0.1"
        port: 8080
  tasks:
    - name: In địa chỉ đích
      ansible.builtin.debug:
        msg: "http://{{ endpoints[environment]['host'] }}:{{ endpoints[environment]['port'] }}/health"
```

Ở đây có **hai biểu thức độc lập** đặt trong một chuỗi văn bản; bên trong mỗi biểu thức không có cặp `{{ }}` thứ hai. Kết quả của `msg` là chuỗi URL vì đích là thông báo hiển thị.

Khi giá trị YAML bắt đầu bằng `{{`, cần đặt nội dung trong dấu nháy để YAML không hiểu dấu ngoặc nhọn thành cấu trúc flow mapping:

```yaml
# Đúng: YAML bao quanh một biểu thức bằng dấu nháy
message: "{{ app_name }}"

# Sai: YAML parser có thể báo lỗi trước cả khi Jinja2 chạy
# message: {{ app_name }}
```

### 3.2. `when`, `failed_when` và `changed_when`: viết biểu thức trực tiếp

```yaml
---
- name: Minh họa điều kiện
  hosts: localhost
  connection: local
  gather_facts: false
  vars:
    app_enabled: true
    app_port: 8080
  tasks:
    - name: Chỉ chạy khi app được bật và cổng hợp lệ
      ansible.builtin.debug:
        msg: "Điều kiện thỏa"
      when:
        - app_enabled
        - app_port > 1024
```

Trong `when`, `app_enabled` và `app_port > 1024` **đã là các biểu thức**. Viết `when: "{{ app_enabled }}"` hay `when: "{{ app_port }} > 1024"` là anti-pattern, có thể tạo cảnh báo về Jinja delimiters, sai đánh giá hoặc lỗi trong các phiên bản Ansible.

Tương tự, ở một task chạy lệnh kiểm tra:

```yaml
- name: Kiểm tra cấu hình Nginx
  ansible.builtin.command: nginx -t
  register: nginx_validation
  changed_when: false
  failed_when: nginx_validation.rc != 0
```

`changed_when: false` và `failed_when: nginx_validation.rc != 0` là điều kiện, **không** bọc thêm `{{ ... }}`. Đây là ví dụ minh họa cho máy có Nginx; không chạy nếu môi trường thử nghiệm chưa cài dịch vụ.

### 3.3. `assert.that`: danh sách các điều kiện trực tiếp

```yaml
- name: Kiểm tra đầu vào
  ansible.builtin.assert:
    that:
      - app_enabled is boolean
      - app_port is integer
      - app_port >= 1
      - app_port <= 65535
    fail_msg: "Biến app_enabled/app_port có kiểu hoặc miền giá trị không hợp lệ"
```

Các phần tử của `that` được đánh giá giống biểu thức điều kiện; không cần `{{ }}`. Nếu đầu vào có thể không tồn tại, kiểm tra `is defined` trước khi truy cập các trường phía sau. Dùng `assert` giúp báo lỗi sớm hơn so với để một module tự chuyển đổi giá trị sai.

### 3.4. `loop`: nhận danh sách thật

```yaml
vars:
  packages:
    - curl
    - git

tasks:
  - name: Hiển thị từng gói
    ansible.builtin.debug:
      msg: "Gói {{ item }}"
    loop: "{{ packages }}"
```

`loop` cần một danh sách/iterable phù hợp. Mẫu `loop: "{{ packages }}"` là cách thường dùng để lấy biến danh sách cho tham số task; bên trong `{{ }}` chỉ có `packages`, không có một nội suy lồng thêm. Nếu biến chứa chuỗi `"curl,git"`, đó không phải danh sách hai phần tử mong muốn; nên sửa dữ liệu đầu vào, thay vì hi vọng Ansible tự hiểu chuỗi phân tách bằng dấu phẩy.

## 4. Các anti-pattern nội suy Jinja lồng và cách sửa

### 4.1. Truy cập dictionary bằng khóa động

Giả sử:

```yaml
vars:
  environment: staging
  ports:
    staging: 8080
    production: 8443
```

**Sai ý tưởng: nội suy một lần để tạo khóa rồi nội suy thêm lần nữa.**

```jinja2
{{ ports['{{ environment }}'] }}
```

Ở đây dấu nháy làm `'{{ environment }}'` thành **chuỗi khóa theo nghĩa đen**; nó không nhất thiết được chạy như một template mới. Dictionary `ports` không có khóa với những ký tự này, vì vậy biểu thức sai.

**Đúng:**

```jinja2
{{ ports[environment] }}
```

`environment` đã là biến trong ngữ cảnh Jinja2, không cần nội suy để đưa vào phép truy cập mapping. Kết quả là `8080` với dữ liệu ví dụ.

### 4.2. Truy cập host khác qua `hostvars`

Giả sử play đang cần IP của `web02`:

```yaml
vars:
  target_host: web02
```

**Sai:**

```jinja2
{{ hostvars['{{ target_host }}']['ansible_host'] }}
```

**Đúng:**

```jinja2
{{ hostvars[target_host]['ansible_host'] }}
```

Nếu host có thể thiếu `ansible_host`, có thể dùng fallback phù hợp:

```jinja2
{{ hostvars[target_host]['ansible_host'] | default(target_host) }}
```

Ví dụ này yêu cầu `target_host` thực sự tồn tại trong inventory. `default` trên thuộc tính `ansible_host` không biến một hostname vắng mặt trong `hostvars` thành host hợp lệ.

### 4.3. Tạo tên biến động bằng chuỗi nội suy

Cách viết khó bảo trì:

```jinja2
{{ '{{ app_' ~ environment ~ '_port }}' }}
```

Biểu thức này tạo ra **chuỗi trông giống template**, thay vì trực tiếp đọc biến cuối cùng. Đừng dựa vào việc render nhiều lần để biến chuỗi đó thành một giá trị.

Thiết kế dễ đọc và kiểm soát kiểu hơn là một mapping:

```yaml
vars:
  environment: staging
  app_ports:
    staging: 8080
    production: 8443
```

Sau đó:

```jinja2
{{ app_ports[environment] }}
```

Nếu thực sự phải tra cứu tên biến động do API bên ngoài quy định, có thể dùng `lookup('ansible.builtin.vars', variable_name)` với tên đã được kiểm tra. Tuy nhiên, mapping rõ ràng thường là lựa chọn tốt hơn vì dễ xác minh danh sách khóa hợp lệ và tránh xung đột tên biến.

### 4.4. Đặt delimiters trong điều kiện

| Cách viết dễ sai | Cách viết đúng | Vì sao? |
| --- | --- | --- |
| `when: "{{ app_enabled }}"` | `when: app_enabled` | `when` đã là biểu thức. |
| `when: "{{ app_port | int }} > 1024"` | `when: (app_port \| int) > 1024` | Dùng phép so sánh trong một biểu thức; không tạo chuỗi rồi parse lại. |
| `failed_when: "{{ result.rc }} != 0"` | `failed_when: result.rc != 0` | Điều kiện nhận trực tiếp dữ liệu `register`. |
| `msg: "{{ ports['{{ environment }}'] }}"` | `msg: "{{ ports[environment] }}"` | Biến khóa được đánh giá bên trong biểu thức hiện tại. |
| `loop: "{{ '{{ packages }}' }}"` | `loop: "{{ packages }}"` | `loop` cần giá trị danh sách, không phải chuỗi chứa Jinja. |

Trong bảng, dấu `\|` được escape để Markdown không hiểu thành dấu phân chia cột. Biểu thức thực tế viết với `|`, chẳng hạn `when: (app_port | int) > 1024`.

## 5. Giữ đúng kiểu khi xử lý dữ liệu biến động

### 5.1. Phân biệt một giá trị có kiểu và chuỗi để hiển thị

Giả sử:

```yaml
vars:
  app_port: 8080
  allowed_ports: [8080, 8081]
```

Ba cách dùng sau có mục đích khác nhau:

```yaml
tasks:
  - name: Kiểm tra số cổng trong danh sách
    ansible.builtin.assert:
      that:
        - app_port in allowed_ports

  - name: In thông báo là chuỗi văn bản
    ansible.builtin.debug:
      msg: "Cổng hiện tại: {{ app_port }}"

  - name: Xem kiểu giá trị thật
    ansible.builtin.debug:
      msg: "app_port={{ app_port | type_debug }}, allowed_ports={{ allowed_ports | type_debug }}"
```

`app_port in allowed_ports` là phép kiểm tra giữa **số nguyên và danh sách số nguyên**; còn `"Cổng hiện tại: {{ app_port }}"` là một chuỗi hiển thị. Kết quả của `type_debug` giúp phát hiện liệu một giá trị do inventory hoặc plugin trả về là `int`, `str`, `list` hay kiểu khác.

Với các biến được dựng hoàn toàn từ biểu thức, Ansible có hỗ trợ giữ kiểu gốc tùy phiên bản và đường xử lý. Đặc biệt, tệp tạo ra từ `ansible.builtin.template` luôn là **văn bản**; đừng nhầm nó với giá trị dictionary/list trong task.

### 5.2. Ép kiểu có chủ đích và kiểm tra dữ liệu

Các bộ lọc thường gặp:

| Bộ lọc | Công dụng | Lưu ý |
| --- | --- | --- |
| `| int` | Chuyển giá trị sang số nguyên | Input sai có thể bị chuyển thành giá trị mặc định (ví dụ 0), che mất lỗi; cần kiểm tra hợp lệ trước |
| `| float` | Chuyển sang số thực | Không thay thế kiểm tra miền giá trị |
| `| bool` | Chuẩn hóa các giá trị boolean được hỗ trợ | Không tùy tiện dùng cho mọi chuỗi từ người dùng; cần hiểu giá trị được chấp nhận |
| `| string` | Chuyển giá trị sang chuỗi | Hữu ích khi module/tệp yêu cầu văn bản; mất phân biệt kiểu gốc |
| `| default(...)` | Cấp giá trị nếu biến không xác định | Tham số thứ hai `true` còn coi giá trị falsey là thiếu |
| `| type_debug` | Xem kiểu dữ liệu | Dùng để chẩn đoán, không thay thế validate input |
| `| to_json` / `| to_nice_yaml` | Serialize mapping/list thành văn bản | Chỉ cần khi đầu ra là JSON/YAML text |
| `| from_json` / `| from_yaml` | Parse văn bản có định dạng thành dữ liệu có cấu trúc | Chỉ dùng với nguồn đáng tin/đầu vào đã được kiểm tra; lỗi nếu cú pháp sai |

Ví dụ: hai biểu thức dưới đây **khác nhau**:

```jinja2
{{ feature_enabled | default(true) }}
{{ feature_enabled | default(true, true) }}
```

Biểu thức thứ nhất chỉ dùng mặc định khi biến không được định nghĩa. Biểu thức thứ hai còn dùng mặc định khi giá trị là falsey (chẳng hạn `false`, `0`, chuỗi rỗng, list rỗng). Nếu `false` mang ý nghĩa “tắt tính năng”, chọn mặc định với đối số thứ hai `true` có thể **bật lại tính năng ngoài ý muốn**.

Với cổng lấy từ một nguồn nhập dạng chuỗi, nên xác minh kiểu đầu vào và miền giá trị trước khi chuyển đổi:

```yaml
- name: Xác nhận cổng nhập theo chuỗi chữ số
  ansible.builtin.assert:
    that:
      - raw_port is defined
      - (raw_port | string) is match('^[0-9]+$')
      - (raw_port | int) >= 1
      - (raw_port | int) <= 65535

- name: Dùng giá trị số cổng sau khi kiểm tra
  ansible.builtin.debug:
    msg: "Cổng hợp lệ: {{ raw_port | int }}"
```

Nếu dữ liệu đầu vào vốn đã là integer, có thể xác minh trực tiếp bằng `raw_port is integer`. Khi một module yêu cầu kiểu số, cần tham khảo tài liệu module về kiểm tra/thay đổi kiểu của tham số; thông báo bằng `debug.msg` tự nó vẫn là chuỗi.

### 5.3. Dictionary và list nên được truyền theo cấu trúc

Giả sử danh sách gói:

```yaml
vars:
  packages:
    - curl
    - git
```

Module `ansible.builtin.apt` có thể nhận danh sách tên gói qua `name`:

```yaml
- name: Cài danh sách gói trên Debian/Ubuntu
  ansible.builtin.apt:
    name: "{{ packages }}"
    state: present
```

Đây là một **biểu thức lấy danh sách** cho tham số của module hỗ trợ list. Không nên tự ghép thành chuỗi `"curl,git"` rồi hy vọng mọi module đều hiểu; kiểu tham số tùy module. Nếu đích là tệp cấu hình cần JSON, hãy serialize một lần, ví dụ `{{ app_config | to_nice_json }}` hoặc `{{ app_config | to_nice_yaml }}` trong tệp template, thay vì cố biến cấu trúc thành chuỗi sớm.

## 6. Bài thực hành tự chứa: nhìn thấy kiểu và tránh lồng Jinja

Ví dụ sau chỉ dùng `localhost` và các module `assert`, `set_fact`, `debug`; không yêu cầu kết nối tới máy thật. Mục tiêu là cho thấy **truy cập dictionary bằng khóa động**, giá trị boolean gốc, kiểm tra kiểu và phân biệt chuỗi hiển thị.

**Tệp `native-types.yml`**:

```yaml
---
- name: Thực hành native types và Jinja2 một lớp
  hosts: localhost
  connection: local
  gather_facts: false
  vars:
    environment: staging
    feature_enabled: false
    allowed_ports:
      - 8080
      - 8443
    endpoints:
      staging:
        host: 127.0.0.1
        port: 8080
      production:
        host: api.example.test
        port: 8443

  tasks:
    - name: Kiểm tra dữ liệu YAML đúng kiểu trước khi dùng
      ansible.builtin.assert:
        that:
          - environment in endpoints
          - feature_enabled is boolean
          - allowed_ports is sequence
          - allowed_ports is not string
          - endpoints[environment] is mapping
          - endpoints[environment]['port'] is integer
          - endpoints[environment]['port'] in allowed_ports
        fail_msg: "Sai kiểu hoặc cấu hình của môi trường được chọn"

    - name: Chọn mapping của môi trường bằng một biểu thức
      ansible.builtin.set_fact:
        selected_endpoint: "{{ endpoints[environment] }}"

    - name: Kiểm tra kết quả vẫn có cấu trúc mapping
      ansible.builtin.assert:
        that:
          - selected_endpoint is mapping
          - selected_endpoint['port'] is integer

    - name: Hiển thị kiểu và giá trị
      ansible.builtin.debug:
        msg:
          - "feature_enabled: {{ feature_enabled | type_debug }}"
          - "allowed_ports: {{ allowed_ports | type_debug }}"
          - "selected_endpoint: {{ selected_endpoint | type_debug }}"
          - >-
            URL=http://{{ selected_endpoint['host'] }}:{{ selected_endpoint['port'] }}/health

    - name: Chỉ chạy khi feature đã bật
      ansible.builtin.debug:
        msg: "Tính năng đang bật"
      when: feature_enabled

    - name: Thông báo khi cổng đã được phép
      ansible.builtin.debug:
        msg: "Cổng {{ selected_endpoint['port'] }} nằm trong danh sách"
      when: selected_endpoint['port'] in allowed_ports
```

**Lệnh chạy** (khi đã cài Ansible phù hợp):

```bash
ansible-playbook -i 'localhost,' native-types.yml --syntax-check
ansible-playbook -i 'localhost,' native-types.yml
```

Kết quả kỳ vọng: task kiểm tra đầu vào thành công; `selected_endpoint` là mapping của `staging`, với `host=127.0.0.1` và `port=8080`; task phụ thuộc `feature_enabled` bị skip vì boolean `false`; task cuối chạy vì `8080` có trong `allowed_ports`. `type_debug` giúp đối chiếu kiểu thực tế trên bản Ansible đang dùng.

**Thử thay đổi một biến mỗi lần** để xem khác biệt:

| Thay đổi trong `vars` | Kết quả mong đợi | Bài học |
| --- | --- | --- |
| `feature_enabled: true` | Task bật feature được chạy | Boolean là dữ liệu, không phải chữ `"true"` |
| `feature_enabled: "false"` | `assert` kiểm tra boolean thất bại | Chuỗi `"false"` không phải boolean |
| `environment: production` | Chọn mapping production/cổng `8443` | Khóa động không cần lồng `{{ }}` |
| `environment: unknown` | `assert` đầu vào thất bại | Phải kiểm tra khóa trước khi truy cập mapping |
| `allowed_ports: "8080,8443"` | `assert` kiểm tra sequence không hợp lệ | Một chuỗi không thay thế danh sách |
| `port: "8080"` trong staging | `assert` kiểm tra integer thất bại | Tránh biến số thành chuỗi |

Ví dụ này là mô hình kiểm chứng kiểu và biểu thức. Trong hệ thống thực, các biến còn có thể đến từ `group_vars`, `host_vars`, role defaults, `--extra-vars`, facts và secrets được giải mã bằng Vault; vì vậy cần quan sát **giá trị và kiểu sau khi các nguồn đã được hợp nhất**.

## 7. Trong file `.j2`, xuất văn bản có chủ đích

Giả sử cần tạo cấu hình đơn giản cho một ứng dụng. File `templates/app.conf.j2` có thể là:

```jinja2
# Generated by Ansible
listen_port={{ selected_endpoint['port'] }}
endpoint_host={{ selected_endpoint['host'] }}
{% if feature_enabled %}
feature_mode=enabled
{% else %}
feature_mode=disabled
{% endif %}
allowed_ports={{ allowed_ports | join(',') }}
```

Ở đây:

- `{{ ... }}` đặt **giá trị** vào tệp văn bản.
- `{% if ... %}` là **khối điều khiển Jinja2**; điều kiện bên trong không dùng `{{ }}`.
- `| join(',')` cố ý đổi danh sách thành văn bản có dấu phẩy vì định dạng cấu hình ví dụ yêu cầu như vậy.
- File kết quả là văn bản; việc khai báo `selected_endpoint['port']` là integer trong Ansible không làm cho ký tự `8080` trong file trở thành một object integer.

Task dùng module:

```yaml
- name: Sinh tệp cấu hình từ Jinja2
  ansible.builtin.template:
    src: templates/app.conf.j2
    dest: /etc/example-app/app.conf
    owner: root
    group: root
    mode: "0644"
```

Đây là ví dụ cho máy có ứng dụng phù hợp và quyền ghi thư mục đích. Cần cân nhắc `become: true` khi viết vào `/etc`. Nội dung template có thể được render riêng cho từng host theo biến `group_vars`/`host_vars` và role, nhưng module `template` vẫn sinh tệp dạng text.

### 7.1. Nếu cần in ký tự Jinja2 nguyên văn

Đôi khi tệp đích lại là một template cho **một hệ thống khác**, chẳng hạn Helm. Khi cần giữ nguyên ký hiệu `{{ ... }}` để xử lý ở hệ thống sau, dùng khối `raw`:

```jinja2
{% raw %}
imageTag: "{{ .Values.image.tag }}"
{% endraw %}
```

`{% raw %}` báo cho Jinja2 giữ nguyên nội dung bên trong, tránh cố giải mã cú pháp của một template engine khác. Đây là trường hợp xuất **ký tự literal**, khác với việc lồng `{{ }}` để tính biến Ansible.

### 7.2. Bảo mật và tính ổn định của template

Không nên đưa dữ liệu người dùng vào một chuỗi Jinja mới rồi **render lần thứ hai** để giải quyết biến động; việc đó gây khó kiểm soát và có thể làm lộ biến mà người dùng không nên truy cập. Với các giá trị cấu hình chịu kiểm soát từ nguồn bên ngoài, nên truyền chúng dưới dạng dữ liệu, kiểm tra whitelist/kiểu và serialize/escape theo định dạng đích. Khi tác vụ tạo file chứa mật khẩu, khóa hoặc token, áp dụng Ansible Vault/secret manager và giảm lộ dữ liệu qua output/`--diff` bằng `no_log: true` hoặc `diff: false` theo nhu cầu.

## 8. Kiểm tra và chẩn đoán lỗi

### 8.1. Công cụ kiểm chứng

```bash
# Kiểm tra cú pháp playbook và YAML ở mức Ansible
ansible-playbook -i 'localhost,' native-types.yml --syntax-check

# Chạy bài ví dụ với dữ liệu local để kiểm chứng giá trị thực tế
ansible-playbook -i 'localhost,' native-types.yml

# Playbook thật: xem host được chọn trước khi thay đổi
ansible-playbook -i inventory.ini site.yml --list-hosts

# Mô phỏng thay đổi nếu các module hỗ trợ; kiểm soát output diff
ansible-playbook -i inventory.ini site.yml --limit web01 --check --diff
```

`--syntax-check` phát hiện nhiều lỗi cú pháp/cấu trúc nhưng **không thể chứng minh** các biểu thức Jinja sẽ có đủ biến hoặc đúng kiểu khi chạy trên một host cụ thể. Bài ví dụ dùng `assert` và `type_debug` vì những kiểm tra này được thực hiện trong ngữ cảnh runtime. Trong môi trường vận hành, không in biến nhạy cảm bằng `debug` hoặc dùng `--diff` không kiểm soát.

### 8.2. Bảng lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách sửa |
| --- | --- | --- |
| Lỗi YAML gần `{{` | Biểu thức bắt đầu tại vị trí YAML yêu cầu chuỗi có nháy | Viết `value: "{{ variable }}"` |
| Cảnh báo về Jinja delimiters trong `when` | Đưa `{{ }}` vào chỗ vốn đã là biểu thức | Viết `when: variable` hoặc `when: variable == expected` |
| `Undefined variable` khi dùng `ports['{{ env }}']` | Đang tìm khóa literal chứa ký tự Jinja | Viết `ports[env]`; kiểm tra `env in ports` |
| `expected list, got string` | Một danh sách đã bị khai báo thành chuỗi | Dùng YAML list và kiểm tra `type_debug` |
| Tính năng vô tình bật | Giá trị `"false"` là chuỗi hoặc `default(..., true)` ghi đè false | Dùng boolean thật; xem lại fallback |
| Task chạy sai cổng | `"8080"` so với `8080`, hoặc biến khác ưu tiên cao hơn | Kiểm tra `type_debug` và nguồn biến cuối cùng |
| Chuyển `| int` ra `0` ngoài ý muốn | Input không hợp lệ bị ép kiểu với giá trị mặc định | `assert` kiểu, pattern và miền giá trị trước |
| `hostvars[target_host]` không có dữ liệu | Host không trong inventory hoặc facts chưa gather | Kiểm tra host tồn tại, `--limit` và thời điểm dữ liệu sẵn có |
| Tệp template có ký tự lạ hoặc thiếu dòng | Whitespace control Jinja2, cấu trúc `if`/`for` hoặc serialize sai | Render trong môi trường thử, xem diff và kiểm tra file kết quả |
| Giá trị là list/dict trong task nhưng thành text ở file | `template` sinh văn bản; đã serialize để xuất cấu hình | Đây là chuyển đổi có chủ đích; đối chiếu định dạng file đích |

## 9. Bài tập tự kiểm tra

**Câu 1.** Phân biệt kiểu của `feature_enabled: false` và `feature_enabled: "false"`. Vì sao dùng chuỗi `"false"` trong điều kiện là rủi ro?

**Câu 2.** Với `environment: staging` và `ports: {staging: 8080}`, biểu thức nào đúng: `{{ ports['{{ environment }}'] }}` hay `{{ ports[environment] }}`? Giải thích.

**Câu 3.** Viết lại điều kiện sau để không lồng Jinja: `when: "{{ app_port | int }} > 1024"`.

**Câu 4.** Khi `loop` cần các gói `curl` và `git`, tại sao `packages: [curl, git]` tốt hơn `packages: "curl,git"`?

**Câu 5.** Một task cần áp dụng mặc định `true` nếu biến không được định nghĩa, nhưng phải giữ nguyên giá trị `false` được khai báo chủ ý. Nên dùng `default(true)` hay `default(true, true)`?

**Câu 6.** Khi nào `{{ selected_endpoint['port'] }}` mang ý nghĩa một phần văn bản? Khi nào ta phải kiểm tra kiểu số của `selected_endpoint['port']`?

**Câu 7.** Bạn đang sinh file Helm cần giữ nguyên `{{ .Values.image.tag }}`. Nên làm thế nào để Jinja2 của Ansible không thử đánh giá nó?

**Gợi ý đáp án:** (1) `false` là boolean, `"false"` là chuỗi, có thể tạo điều kiện sai hoặc chuyển kiểu ngoài dự kiến. (2) `{{ ports[environment] }}` dùng biến trực tiếp làm khóa dictionary. (3) `when: (app_port | int) > 1024`. (4) `loop` nhận danh sách các phần tử, không phải chuỗi phân tách bằng dấu phẩy. (5) `default(true)` vì chỉ thay biến không định nghĩa. (6) Trong `debug.msg` hoặc file template, ký tự cổng là văn bản; trước khi tính toán/so sánh hoặc truyền cho module yêu cầu số, phải xác minh kiểu thích hợp. (7) Dùng `{% raw %}...{% endraw %}` để giữ nguyên cú pháp của hệ thống sau.

## Tài liệu tham khảo

- [Ansible — Templating (Jinja2)](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_templating.html)
- [Ansible — Using filters to manipulate data](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_filters.html)
- [Ansible — Conditionals](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_conditionals.html)
- [Ansible — Using variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html)
- [Ansible — ansible.builtin.type_debug filter](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/type_debug_filter.html)
- [Ansible — ansible.builtin.template module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/template_module.html)
- [Ansible — ansible.builtin.assert module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/assert_module.html)
