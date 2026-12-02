# Phân biệt chuỗi, số, boolean, null, list và dictionary trong Ansible

Biến là thành phần giúp một playbook Ansible có thể sử dụng lại cho nhiều máy và môi trường. Thay vì ghi cố định tên gói, cổng dịch vụ, danh sách máy hay cấu hình ứng dụng trong từng task, ta đưa những dữ liệu đó vào biến, sau đó tham chiếu bằng Jinja2. Tuy nhiên, **giá trị trông giống nhau khi in ra chưa chắc cùng kiểu dữ liệu**: `8080` khác `"8080"`, `false` khác `"false"`, và `null` khác một biến chưa được định nghĩa.

Trong chương **Biến** của module Ansible, bài này tập trung vào sáu nhóm kiểu dữ liệu thường gặp khi khai báo inventory, playbook, group vars, host vars và truyền tham số cho module: **string (chuỗi), number (số), boolean, null, list và dictionary**. Hiểu kiểu dữ liệu là điều kiện quan trọng để dùng bộ lọc Jinja2, vòng lặp, điều kiện `when`, template cấu hình và các module một cách nhất quán.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Nhận diện sáu nhóm kiểu dữ liệu qua cú pháp YAML và kết quả Ansible.
- Phân biệt `8080` với `"8080"`, `false` với `"false"`, `null` với `""` và biến chưa định nghĩa.
- Khai báo và truy cập phần tử trong list, dictionary, kể cả cấu trúc lồng nhau.
- Kiểm tra kiểu thực tế bằng bộ lọc `ansible.builtin.type_debug`.
- Ép kiểu có chủ đích khi dữ liệu đến từ extra vars, inventory hoặc API.
- Tránh các lỗi điều kiện, so sánh và truyền tham số do hiểu nhầm kiểu.

## 1. Tổng quan: YAML biểu diễn dữ liệu, Ansible sử dụng dữ liệu

Playbook và nhiều tệp biến của Ansible được viết bằng YAML. YAML có **scalar** (giá trị đơn như chuỗi, số, boolean, null), **sequence** (danh sách) và **mapping** (tập cặp khóa–giá trị).

```yaml
vars:
  app_name: "payment-api"       # string
  app_port: 8080               # integer
  retry_ratio: 0.75            # float
  enable_tls: true             # boolean
  optional_note: null          # null
  allowed_ports:               # list
    - 8080
    - 8443
  database:                    # dictionary
    host: "db.internal"
    port: 5432
```

| Kiểu | Ví dụ YAML | Ý nghĩa | Cách dùng thường gặp |
| --- | --- | --- | --- |
| **String** | `"payment-api"`, `'8080'` | Dãy ký tự, kể cả các ký tự là chữ số. | Tên ứng dụng, phiên bản, đường dẫn, địa chỉ DNS, template. |
| **Integer / float** | `8080`, `0.75` | Số nguyên hoặc số thực. | Cổng, số lần thử, ngưỡng, thời gian chờ. |
| **Boolean** | `true`, `false` | Giá trị logic bật/tắt. | Điều kiện `when`, cờ cấu hình module. |
| **Null** | `null`, `~` | Có khóa nhưng giá trị rỗng theo nghĩa không có dữ liệu. | Trường tùy chọn chưa có giá trị. |
| **List** | `[80, 443]` | Dãy phần tử có thứ tự; mỗi phần tử có thể có kiểu khác. | Danh sách gói, users, máy, cổng. |
| **Dictionary** | `{host: db, port: 5432}` | Các cặp khóa–giá trị, cho phép cấu trúc lồng nhau. | Cấu hình ứng dụng, thông số service, ánh xạ môi trường. |

Ansible phân tích YAML thành các kiểu dữ liệu nội bộ thường tương ứng với kiểu Python, rồi sử dụng Jinja2 để tham chiếu và chuyển đổi khi xử lý task. Khi hiển thị hoặc truyền dữ liệu qua template, kết quả có thể được biểu diễn thành văn bản; vì vậy **nhìn đầu ra `debug` thôi chưa đủ kết luận một biến là string hay number**.

## 2. Chuỗi (string): thông tin dạng văn bản

Chuỗi biểu diễn tên, định danh, nhãn, địa chỉ hoặc một giá trị cần giữ nguyên các ký tự.

```yaml
vars:
  app_name: "inventory-service"
  version: "2.10"
  region: "ap-southeast-1"
  port_as_text: "8080"
  truth_as_text: "false"
  empty_text: ""
```

Trong ví dụ này, **tất cả đều là chuỗi**, kể cả `"8080"` và `"false"`. Dữ liệu dạng chuỗi không tự động phù hợp với các phép tính hoặc phép kiểm tra logic.

### 2.1. Khi nào phải đặt dấu nháy?

Bạn có thể viết một chuỗi đơn giản không nháy:

```yaml
app_name: inventory-service
```

Tuy nhiên, nên đặt nháy khi cần giữ chính xác kiểu string hoặc tránh cú pháp YAML gây nhầm lẫn:

```yaml
vars:
  release: "1.0"                  # Không muốn YAML hiểu là số thực
  zip_code: "00123"               # Giữ số 0 ở đầu
  enabled_label: "yes"            # Không muốn hiểu là boolean
  disabled_label: "off"
  note: "Lỗi: cần xác nhận"        # Chuỗi có dấu hai chấm và khoảng trắng
  comment_text: "mã #42"          # Giữ dấu # trong giá trị
  folder: "/opt/{{ app_name }}"   # Toàn biểu thức chứa Jinja2 được đặt nháy
```

Trong cách phân tích YAML mà Ansible đang sử dụng, các giá trị không nháy như `yes`, `no`, `on`, `off` có thể được hiểu là boolean theo quy ước YAML 1.1. Để tránh lệ thuộc vào cách phân tích, **dùng `true`/`false` cho boolean và dùng dấu nháy khi chủ đích là chuỗi**. Cũng nên đặt nháy quanh chuỗi số phiên bản vì `1.0` không nháy có thể được hiểu là float.

### 2.2. Chuỗi nhiều dòng

YAML hỗ trợ chuỗi nhiều dòng với `|` (giữ xuống dòng) hoặc `>` (gộp nhiều dòng thông thường thành khoảng trắng):

```yaml
vars:
  message_multiline: |
    Dòng thứ nhất
    Dòng thứ hai
  message_folded: >
    Thông báo được viết
    trên hai dòng trong YAML.
```

`message_multiline` chứa dấu xuống dòng giữa hai dòng; `message_folded` thường trở thành một chuỗi với dấu cách thay cho ngắt dòng. Dấu chấm xuống dòng ở cuối giá trị còn chịu quy tắc *chomping* của YAML (`|-`, `>-`...), nên khi nội dung chính xác từng byte có ý nghĩa (template, certificate, script), cần kiểm tra đầu ra.

## 3. Số (integer và float): dữ liệu cho phép tính

Số nguyên và số thực có ý nghĩa khác nhau, đồng thời khác với chuỗi chỉ chứa chữ số.

```yaml
vars:
  port: 8080
  retry_count: 3
  warning_ratio: 0.75
  port_string: "8080"
```

| Biểu thức / dữ liệu | Kiểu mong đợi | Giải thích |
| --- | --- | --- |
| `port: 8080` | Integer | Dùng trong so sánh hoặc tính toán số học. |
| `warning_ratio: 0.75` | Float | Có phần thập phân. |
| `port_string: "8080"` | String | Cần chuyển thành số nếu muốn phép tính. |
| `"3" + "2"` | String khi nối chuỗi | Kết quả logic là `"32"`, không phải phép cộng `5`. |
| `3 + 2` | Number | Kết quả là `5`. |

Ví dụ dùng bộ lọc chuyển kiểu khi dữ liệu nguồn là chuỗi:

```yaml
- name: In gia tri cong va cong them mot
  ansible.builtin.debug:
    msg: "Cong ke tiep: {{ (port_string | int) + 1 }}"
```

Kết quả minh họa là `Cong ke tiep: 8081`. Bộ lọc `int` chuyển dữ liệu sang số nguyên để phép cộng hoạt động theo ý nghĩa số học. Với dữ liệu thập phân có thể dùng `float`; cần kiểm tra giá trị nguồn hợp lệ trước khi phụ thuộc vào phép chuyển đổi.

**Lưu ý về quyền tệp Unix:** Nhiều module có tham số `mode` cần giữ ý nghĩa bát phân, vì vậy dùng `mode: "0644"` hoặc cú pháp số bát phân được module hỗ trợ. Không tùy tiện viết `mode: 0644` rồi mặc định YAML sẽ diễn giải đúng như chuỗi `"0644"`; cách phân tích số có số 0 đầu có thể khác mong đợi.

## 4. Boolean: `true` và `false` khác chuỗi `"true"` và `"false"`

Boolean là kiểu biểu diễn giá trị logic, thường dùng để bật/tắt cấu hình hoặc quyết định task có chạy hay không.

```yaml
vars:
  service_enabled: true
  maintenance_mode: false
  maintenance_text: "false"
```

Ba biến có hai kiểu: `service_enabled` và `maintenance_mode` là boolean; `maintenance_text` là **string**. Chúng có thể trông giống nhau nếu chỉ in ra trong một thông báo, nhưng cách đánh giá điều kiện khác nhau.

```yaml
tasks:
  - name: Chi hien thi khi service duoc bat
    ansible.builtin.debug:
      msg: "Service enabled"
    when: service_enabled

  - name: Kiem tra co chu dich gia tri chuoi
    ansible.builtin.debug:
      msg: "Da bat che do bao tri"
    when: maintenance_text | bool
```

Đặt `when: maintenance_text` mà không kiểm tra kiểu có thể dẫn tới quyết định sai: **một chuỗi không rỗng như `"false"` là giá trị truthy trong nhiều phép kiểm tra Jinja2**. Bộ lọc `bool` của Ansible nhận một số cách viết thường gặp như `true`/`false`, `yes`/`no`, `on`/`off` và `1`/`0`, nhưng không nên dựa vào chuyển đổi âm thầm khi nguồn dữ liệu không được kiểm soát.

Mẫu dễ đọc và an toàn hơn là khai báo biến có kiểu boolean đúng ngay từ đầu:

```yaml
vars:
  restart_required: false
tasks:
  - name: Restart khi can thiet
    ansible.builtin.debug:
      msg: "Thuc hien restart"
    when: restart_required
```

Khi đối chiếu module, cần nhớ một số **tham số module** có kiểu boolean và module có thể tự chuyển giá trị đầu vào theo khai báo tham số. Điều đó **không** có nghĩa mọi giá trị string ở cấp biến tự trở thành boolean trong tất cả các phép `when` hoặc biểu thức Jinja2.

## 5. Null, chuỗi rỗng và biến chưa định nghĩa là ba tình huống khác nhau

Trong YAML, `null` mô tả một giá trị *không có dữ liệu*, nhưng khóa vẫn tồn tại:

```yaml
vars:
  optional_owner: null
  alternative_null: ~
  empty_owner: ""
  literal_null: "null"
```

| Trường hợp | Có khóa/biến? | Giá trị | Ý nghĩa |
| --- | --- | --- | --- |
| `optional_owner: null` | Có | Null (thường hiển thị kiểu `NoneType`) | Có trường nhưng không có giá trị cụ thể. |
| `empty_owner: ""` | Có | Chuỗi rỗng | Giá trị tồn tại và là một chuỗi dài 0 ký tự. |
| `literal_null: "null"` | Có | Chuỗi bốn ký tự `null` | Văn bản thông thường. |
| Không khai báo `missing_owner` | Không, trừ khi được định nghĩa ở nguồn khác | Undefined | Tham chiếu trực tiếp có thể gây lỗi biến chưa định nghĩa. |

Kiểm tra sự khác biệt bằng Jinja2:

```yaml
tasks:
  - name: Kiem tra gia tri null
    ansible.builtin.debug:
      msg: "optional_owner la null: {{ optional_owner is none }}"

  - name: Kiem tra chuoi rong
    ansible.builtin.debug:
      msg: "empty_owner rong: {{ empty_owner == '' }}"

  - name: Kiem tra bien chua khai bao
    ansible.builtin.debug:
      msg: "missing_owner da khai bao: {{ missing_owner is defined }}"
```

Biểu thức `is none` kiểm tra null; `is defined` kiểm tra biến có được định nghĩa hay không. **Null vẫn là biến đã định nghĩa**, nên `optional_owner is defined` đúng trong ví dụ.

### 5.1. Bộ lọc `default` và giá trị dự phòng

```yaml
tasks:
  - name: Chon owner khi bien chua duoc dinh nghia
    ansible.builtin.debug:
      msg: "{{ missing_owner | default('deploy') }}"
```

`default('deploy')` chủ yếu xử lý trường hợp biến **chưa định nghĩa**. Nếu một biến được khai báo bằng `null`, `false`, `0` hoặc `""`, không nên giả định bộ lọc mặc định sẽ thay thế chúng. Khi dùng đối số thứ hai `default('deploy', true)`, bộ lọc cũng thay thế những giá trị falsey, bao gồm `false`, `0` và chuỗi rỗng; điều đó có thể vô tình loại bỏ một giá trị hợp lệ.

Khi cần phân biệt null và undefined, hãy viết điều kiện tường minh, ví dụ `optional_owner is none` hoặc `missing_owner is not defined`. Với tham số module tùy chọn, Ansible còn có `omit` để **không truyền** tham số; bỏ tham số khác với gửi giá trị null, vì mỗi module có thể xử lý null theo cách riêng.

## 6. List: tập giá trị có thứ tự

List là một dãy có thứ tự, thường dùng cho danh sách gói, user, vùng triển khai hoặc cổng. Cách viết kiểu block dễ đọc khi có nhiều phần tử:

```yaml
vars:
  packages:
    - nginx
    - curl
    - git
  ports: [80, 443]
  empty_list: []
```

`packages` có ba phần tử kiểu string; `ports` có hai phần tử kiểu integer; `empty_list` là list không có phần tử. YAML cũng cho phép list có phần tử thuộc nhiều kiểu, nhưng nên dùng cấu trúc nhất quán khi một module mong đợi các giá trị cùng loại.

### 6.1. Truy cập bằng chỉ số

```yaml
tasks:
  - name: In goi dau tien
    ansible.builtin.debug:
      msg: "Goi dau tien: {{ packages[0] }}"
```

Chỉ số bắt đầu từ `0`: `packages[0]` là `nginx`, `packages[1]` là `curl`, `packages[2]` là `git`. Truy cập phần tử ngoài phạm vi có thể gây lỗi; trước khi truy cập, cần bảo đảm list không rỗng và chỉ số hợp lệ.

### 6.2. Dùng list với `loop`

```yaml
tasks:
  - name: Hien thi tung goi se quan ly
    ansible.builtin.debug:
      msg: "Package: {{ item }}"
    loop: "{{ packages }}"
```

Trong ví dụ này, `loop` nhận một **list** và lặp qua từng phần tử. Khi vận hành thật, có thể dùng list đó làm giá trị `name:` cho một module quản lý gói phù hợp, sau khi xác nhận phạm vi máy và quyền thay đổi.

Để kiểm tra số phần tử, dùng `packages | length`. Khi cần thêm phần tử, `packages + ['htop']` tạo một danh sách mới trong biểu thức; không nên nhầm thao tác nối list với nối chuỗi.

## 7. Dictionary: tập cặp khóa–giá trị

Dictionary (còn gọi là *mapping* hoặc *dict*) lưu dữ liệu theo tên khóa. Mỗi khóa trỏ đến một giá trị; giá trị đó có thể là string, số, boolean, null, list hoặc một dictionary khác.

```yaml
vars:
  database:
    host: "db.internal"
    port: 5432
    tls: true
  empty_dict: {}
```

Truy cập dữ liệu bằng cú pháp ngoặc vuông:

```yaml
tasks:
  - name: In thong tin ket noi database
    ansible.builtin.debug:
      msg: "Host={{ database['host'] }}, port={{ database['port'] }}"
```

Cú pháp `database.host` cũng thường hoạt động với các khóa đơn giản, nhưng `database['host']` rõ ràng hơn. Với các khóa trùng tên phương thức/thuộc tính của đối tượng (như `items`, `keys`) hoặc có dấu gạch ngang, **nên dùng dấu `[...]`** để tránh đọc nhầm.

### 7.1. Dictionary có list và dictionary lồng nhau

```yaml
vars:
  application:
    name: "orders"
    enabled: true
    endpoints:
      - "/health"
      - "/metrics"
    database:
      host: "db.internal"
      port: 5432
      ssl: false
```

Truy cập các mức lồng nhau:

```yaml
tasks:
  - name: In cau hinh da chon
    ansible.builtin.debug:
      msg:
        - "App: {{ application['name'] }}"
        - "Endpoint dau: {{ application['endpoints'][0] }}"
        - "DB port: {{ application['database']['port'] }}"
        - "Bat SSL: {{ application['database']['ssl'] }}"
```

Ở đây, `application` là dict, `application['endpoints']` là list, `application['database']` là dict khác và giá trị `ssl` là boolean. Đây là mô hình thường gặp trong các tệp `group_vars`, `host_vars` hoặc biến cho role.

### 7.2. Khác biệt giữa list và dict

| Câu hỏi | List | Dictionary |
| --- | --- | --- |
| Lấy phần tử bằng gì? | Chỉ số: `ports[0]` | Khóa: `database['host']` |
| Có thứ tự phần tử? | Có, thứ tự thường quan trọng. | Các khóa biểu diễn thuộc tính; không nên dựa vào thứ tự để xác định ý nghĩa. |
| Phần tử được biểu diễn ra sao? | `- 80`, `- 443` | `host: db`, `port: 5432` |
| Thường dùng cho | Các phần tử cần lặp hoặc một tập mục. | Một đối tượng với nhiều thuộc tính có tên. |

Một list có thể chứa các dict:

```yaml
vars:
  service_ports:
    - name: http
      port: 80
    - name: https
      port: 443
```

`service_ports[0]['port']` là số `80`. Khi `loop` qua `service_ports`, mỗi `item` là một dict nên có thể dùng `item.name` hoặc `item['port']`. Nếu cần lặp theo khóa–giá trị của dict, Ansible có bộ lọc `dict2items` để chuyển sang list các bản ghi có `key` và `value`.

## 8. Quan sát kiểu thực tế bằng `type_debug`

Bộ lọc `ansible.builtin.type_debug` giúp xem kiểu dữ liệu nội bộ của một giá trị. Có thể dùng tên ngắn `type_debug` trong các playbook thông thường hoặc dùng FQCN để biểu đạt rõ nguồn bộ lọc.

```yaml
---
- name: Kiem tra kieu bien tren controller
  hosts: localhost
  connection: local
  gather_facts: false
  vars:
    greeting: "hello"
    port_number: 8080
    ratio: 0.75
    service_enabled: true
    optional_label: null
    packages:
      - curl
      - git
    database:
      host: db.internal
      port: 5432
  tasks:
    - name: In kieu cua tung bien
      ansible.builtin.debug:
        msg:
          - "greeting: {{ greeting | ansible.builtin.type_debug }}"
          - "port_number: {{ port_number | ansible.builtin.type_debug }}"
          - "ratio: {{ ratio | ansible.builtin.type_debug }}"
          - "service_enabled: {{ service_enabled | ansible.builtin.type_debug }}"
          - "optional_label: {{ optional_label | ansible.builtin.type_debug }}"
          - "packages: {{ packages | ansible.builtin.type_debug }}"
          - "database: {{ database | ansible.builtin.type_debug }}"
```

Các kiểu thường xuất hiện gồm `str` (hoặc một biến thể chuỗi của Ansible như `AnsibleUnicode`), `int`, `float`, `bool`, `NoneType`, `list` và `dict`. Tên cụ thể có thể thay đổi theo phiên bản Ansible và lớp bao dữ liệu, nên đừng phụ thuộc vào so sánh tên kiểu dạng chuỗi trong logic nghiệp vụ nếu đã có cách kiểm tra bằng Jinja2 tests.

Chẳng hạn:

```yaml
- name: Kiem tra kieu truoc khi su dung
  ansible.builtin.assert:
    that:
      - port_number is number
      - service_enabled is boolean
      - database is mapping
    fail_msg: "Gia tri bien khong dung kieu mong doi"
```

Các phép thử `is number`, `is boolean`, `is mapping` phù hợp để xác minh kiểu dữ liệu **đang dùng**; `type_debug` phù hợp để khám phá nguyên nhân lỗi. Với dữ liệu đầu vào cần tuân thủ schema chặt chẽ, có thể cần thêm kiểm tra phạm vi giá trị, tính hợp lệ của trường và kiểu phần tử bên trong list/dictionary.

## 9. Kiểu dữ liệu có thể thay đổi theo nguồn khai báo biến

Cùng tên biến có thể được khai báo tại nhiều nơi: inventory, `group_vars`/`host_vars`, play `vars`, vars files, role defaults, `set_fact`, output của task hoặc CLI `-e`. Đối với Ansible, **nguồn khai báo và cách truyền dữ liệu ảnh hưởng đến kiểu thực tế**, ngoài thứ tự ưu tiên biến.

### 9.1. Phân biệt hai cách truyền `--extra-vars`

Theo cú pháp `key=value`, giá trị được truyền thành **chuỗi**:

```bash
ansible-playbook -i 'localhost,' types.yml -e 'retry_count=5'
```

Lúc này, `retry_count` từ CLI là string `"5"`, dù ban đầu playbook có `retry_count: 3` kiểu integer. Nếu cần truyền dữ liệu có kiểu, dùng biểu diễn JSON:

```bash
ansible-playbook -i 'localhost,' types.yml -e '{"retry_count":5,"service_enabled":false,"ports":[80,443]}'
```

Ví dụ trên dùng cú pháp trích dẫn phù hợp với Bash/Zsh; PowerShell hoặc Windows CMD có quy tắc dấu nháy khác. Khi cấu hình nhiều biến, nên đặt dữ liệu trong file YAML/JSON được quản lý rồi truyền `-e @path/to/vars.yml` để tránh lỗi trích dẫn trên shell.

**Với biến bí mật:** mật khẩu, token và khóa riêng vẫn có thể có kiểu string, nhưng phải được bảo vệ riêng. Không ghi giá trị thật vào playbook, inventory hay ví dụ `-e password=...` vì có thể lộ trong lịch sử lệnh hoặc log; cũng tránh in chúng bằng task `debug`. Nên sử dụng Ansible Vault hoặc hệ thống quản lý bí mật được tổ chức phê duyệt, kết hợp `no_log: true` cho các task có khả năng để lộ giá trị nhạy cảm. Cơ chế mã hóa không thay thế việc kiểm soát quyền truy cập vào môi trường giải mã.

### 9.2. Đầu ra module, API và template

Trong một task `register`, kết quả thường là dictionary có các khóa như `stdout`, `rc`, `changed`; mỗi khóa có kiểu riêng:

```yaml
tasks:
  - name: Lay chuoi phien ban minh hoa
    ansible.builtin.command: printf 123
    register: command_result
    changed_when: false

  - name: Kiem tra stdout va return code
    ansible.builtin.debug:
      msg:
        - "stdout={{ command_result.stdout }} ({{ command_result.stdout | type_debug }})"
        - "rc={{ command_result.rc }} ({{ command_result.rc | type_debug }})"
```

`stdout` là **chuỗi** `"123"`, trong khi `rc` là một **số** biểu thị mã trả về. Không suy ra kiểu từ cách dữ liệu được in. Khi nhận dữ liệu từ plugin cloud, CMDB hoặc kết quả API, cần xem cấu trúc thực tế trước khi đưa vào `loop`, `when` hoặc module.

Các giá trị được nội suy vào template văn bản có thể được chuyển thành chuỗi cho đầu ra. Ngược lại, một giá trị Jinja2 thuần có thể được Ansible giữ kiểu gốc trong một số ngữ cảnh dựng template. Vì vậy, hãy kiểm tra kiểu ở **đúng vị trí tiêu thụ**, thay vì giả định rằng cứ có `{{ ... }}` thì tất cả đều trở thành string.

### 9.3. Kết hợp dictionary và ưu tiên biến

Dictionary định nghĩa cho cùng một biến ở nhiều nguồn có thể được **thay thế toàn bộ** theo quy tắc ưu tiên biến và cấu hình mặc định, không mặc nhiên gộp từng khóa.

```yaml
# Nguon A
service:
  host: app.internal
  port: 8080

# Nguon B co uu tien cao hon
service:
  port: 9090
```

Không nên mặc định `service.host` sẽ còn tồn tại sau khi nguồn B ghi đè. Nếu muốn ghép hai dictionary có chủ đích, xem bộ lọc `combine`; đồng thời phân biệt cách ghép với việc ghi đè biến do Ansible tự thực hiện. Đừng tạo nhiều khóa cùng tên trong một YAML mapping vì có thể gây mất dữ liệu hoặc phụ thuộc parser.

## 10. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân | Cách kiểm tra và sửa |
| --- | --- | --- |
| Điều kiện `when` hoạt động dù biến có chữ `"false"` | Biến là chuỗi không rỗng thay vì boolean. | Kiểm tra `type_debug`; khai báo `false` không nháy hoặc chuyển `| bool` đúng chủ đích. |
| `"8080"` không dùng được cho phép tính | Biến là string. | Dùng kiểu số ngay từ đầu hoặc `| int` sau khi kiểm tra đầu vào. |
| Giá trị `yes` hoặc `off` bị đổi kiểu | YAML phân tích thành boolean theo quy tắc áp dụng. | Đặt nháy `"yes"`/`"off"` nếu đó là văn bản. |
| Mất số 0 ở đầu mã định danh | Định danh được hiểu thành số. | Đặt trong dấu nháy, ví dụ `"00123"`. |
| Truy cập `my_list['name']` lỗi | List được truy cập như dictionary. | Dùng chỉ số `my_list[0]`, hoặc chuyển cấu trúc sang dict nếu phù hợp. |
| Truy cập `my_dict[0]` lỗi | Dict được truy cập như list hoặc thiếu khóa số. | Dùng `my_dict['name']` và xác nhận có khóa. |
| Biến có `null` nhưng `default()` không trả giá trị dự phòng | Null là giá trị đã được định nghĩa. | Dùng kiểm tra `is none`; cân nhắc `default(value, true)` khi cả các giá trị falsey đều cần được thay. |
| Báo `undefined variable` | Tên biến chưa được định nghĩa trong phạm vi hiện tại. | Kiểm tra chính tả, nguồn `vars`/`host_vars`, sử dụng `is defined` hoặc `default` thích hợp. |
| Dùng `-e retry_count=5` làm thay đổi kiểu | `key=value` từ CLI được nhận là string. | Truyền `-e` dạng JSON hoặc `-e @vars.yml`; kiểm tra kiểu tại task. |
| Lặp qua dict không được cấu trúc mong đợi | `loop` cần dữ liệu dạng list; dict chứa các cặp khóa–giá trị. | Chuyển dict bằng `dict2items` hoặc lặp qua một list xác định. |
| `mode: 0644` cho kết quả quyền lạ | Giá trị số và quy ước bát phân của YAML/module bị hiểu khác ý định. | Dùng `mode: "0644"` theo hướng dẫn module. |

Khi xử lý lỗi kiểu dữ liệu, nên điều tra theo thứ tự: **nguồn khai báo → giá trị thực → kiểu thực bằng `type_debug` → biểu thức Jinja2 → kiểu mà module yêu cầu**. Quy trình này giúp tránh cách sửa tạm bằng ép kiểu tràn lan, vốn có thể che lỗi dữ liệu nhập.

## 11. Thực hành: phân biệt sáu kiểu trên localhost

Phòng lab này **không cần máy đích bên ngoài**. Chỉ dùng `ansible.builtin.debug` và `assert`, không thực hiện thay đổi hệ thống. Giả sử Ansible đã được cài đặt và đang chạy trong Bash/Zsh trên máy điều khiển có hỗ trợ `ansible-playbook`.

### Bước 1 — Tạo file `types.yml`

```bash
mkdir -p ~/ansible-types-lab
cd ~/ansible-types-lab
cat > types.yml <<'EOF'
---
- name: Phan biet kieu du lieu bien trong Ansible
  hosts: localhost
  connection: local
  gather_facts: false
  vars:
    app_name: "web-api"
    retry_count: 3
    max_ratio: 0.75
    service_enabled: true
    optional_owner: null
    packages:
      - nginx
      - curl
    database:
      host: "db.internal"
      port: 5432
      ssl: false
  tasks:
    - name: Xem kieu cua cac bien
      ansible.builtin.debug:
        msg:
          - "app_name={{ app_name | type_debug }}"
          - "retry_count={{ retry_count | type_debug }}"
          - "max_ratio={{ max_ratio | type_debug }}"
          - "service_enabled={{ service_enabled | type_debug }}"
          - "optional_owner={{ optional_owner | type_debug }}"
          - "packages={{ packages | type_debug }}"
          - "database={{ database | type_debug }}"

    - name: Truy cap list va dictionary
      ansible.builtin.debug:
        msg: "First package={{ packages[0] }}; DB port={{ database['port'] }}"

    - name: Xac minh cac kieu can thiet
      ansible.builtin.assert:
        that:
          - retry_count is number
          - service_enabled is boolean
          - database is mapping
          - optional_owner is none
EOF
```

Đây là một play có `vars` là dictionary, `packages` là list và `database` là dictionary lồng nhau. Để chạy các task `debug` và `assert`, Ansible chọn host `localhost` và sử dụng kết nối cục bộ.

### Bước 2 — Kiểm tra cú pháp và chạy

```bash
ansible-playbook -i 'localhost,' types.yml --syntax-check
ansible-playbook -i 'localhost,' types.yml
```

Kết quả mong đợi là nhóm kiểu tương ứng: `str` hoặc `AnsibleUnicode` cho `app_name`; `int` cho `retry_count`; `float` cho `max_ratio`; `bool` cho `service_enabled`; `NoneType` cho `optional_owner`; `list` cho `packages`; `dict` cho `database`. Task `assert` dự kiến thành công.

### Bước 3 — Thay đổi một biến thành string để thấy lỗi

Trong file, đổi `retry_count: 3` thành `retry_count: "3"`; chạy lại:

```bash
ansible-playbook -i 'localhost,' types.yml
```

Bộ lọc `type_debug` sẽ phản ánh kiểu string. Phép kiểm tra `retry_count is number` dự kiến thất bại dù nội dung chuỗi vẫn là `3`. Khôi phục `retry_count: 3` sau khi quan sát.

### Bước 4 — Quan sát biến từ CLI

```bash
# key=value duoc xem nhu chuoi, du file YAML da khai bao so.
ansible-playbook -i 'localhost,' types.yml -e 'retry_count=5'

# JSON giu nguyen kieu so.
ansible-playbook -i 'localhost,' types.yml -e '{"retry_count":5}'
```

Lệnh đầu dự kiến làm phép `assert` về số thất bại; lệnh thứ hai dự kiến thành công. Hai kết quả cho thấy **kiểu và độ ưu tiên của biến cần được xét cùng nhau**.

### Bước 5 — Kiểm tra boolean và null

Thử đổi `service_enabled: true` thành `service_enabled: "true"` hoặc `optional_owner: null` thành `optional_owner: ""`, rồi chạy lại. Sử dụng `type_debug` và `assert` để nhận biết khác biệt, sau đó khôi phục tệp. Không cần thử với hệ thống production vì bài lab chỉ chạy các task kiểm tra giá trị trong môi trường cục bộ.

## 12. Câu hỏi tự kiểm tra

1. `app_port: 8080` và `app_port: "8080"` khác nhau về kiểu nào?
2. Nếu muốn lưu mã bưu chính `00123`, vì sao nên khai báo `"00123"`?
3. Vì sao `enabled: "false"` có thể gây sai logic khi dùng trực tiếp trong `when`?
4. `null`, `""` và undefined khác nhau ra sao? Bộ lọc `default` mặc định xử lý trường hợp nào?
5. Làm sao truy cập phần tử thứ hai trong `packages` và khóa `port` trong `database`?
6. Khi nào bạn dùng `dict2items`?
7. Vì sao `ansible-playbook -e retry_count=5` có thể không đưa vào một số nguyên?
8. Bạn nên dùng công cụ nào để khám phá kiểu và cách nào để xác minh kiểu trong logic playbook?

**Gợi ý:** (1) số và chuỗi; (2) giữ nguyên số 0 ở đầu; (3) chuỗi không rỗng có thể được đánh giá là truthy; (4) null có giá trị, chuỗi rỗng có độ dài 0, undefined chưa có biến, và `default` mặc định xử lý undefined; (5) `packages[1]` và `database['port']`; (6) khi cần chuyển dict thành list các cặp khóa–giá trị; (7) cú pháp `key=value` truyền chuỗi; (8) `type_debug` để quan sát, các Jinja2 tests như `is number` hoặc `is mapping` để xác minh.

## Tài liệu tham khảo

- [Ansible — Using variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html)
- [Ansible — YAML Syntax](https://docs.ansible.com/projects/ansible/latest/reference_appendices/YAMLSyntax.html)
- [Ansible — Using filters to manipulate data](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_filters.html)
- [Ansible — Tests](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_tests.html)
- [Ansible — ansible.builtin.type_debug filter](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/type_debug_filter.html)
