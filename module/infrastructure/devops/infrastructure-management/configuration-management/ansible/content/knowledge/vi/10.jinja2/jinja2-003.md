# Sử dụng filters để chuyển đổi kiểu và định dạng dữ liệu

## 1. Mục tiêu học tập

Trong Ansible, giá trị từ inventory, biến môi trường, kết quả command, API hoặc file JSON/YAML không phải lúc nào cũng có **kiểu dữ liệu** mà module cần. Chẳng hạn cổng ứng dụng được nhập là chuỗi `"8080"` nhưng cần so sánh như số; cờ `"false"` từ cấu hình không thể được kiểm tra giống chuỗi có nội dung; danh sách host dạng `"web01,web02"` chưa thể dùng trực tiếp như danh sách để lặp. **Jinja2 filters** giúp chuyển đổi, chuẩn hóa và định dạng các giá trị ấy.

Trong chương **Jinja2** của module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE**, bài này giúp bạn sử dụng filters khi kết hợp inventory, kết nối, playbook, module, biến Jinja2, roles và collections để tự động hóa cấu hình trên nhiều máy nhất quán. Ví dụ sử dụng dữ liệu minh họa, không yêu cầu Ansible Vault hoặc máy đích thật.

Sau bài học, bạn có thể:

1. Đọc cú pháp `{{ value | filter(args) | another_filter }}` và xác định dữ liệu đi qua các bước chuyển đổi.
2. Dùng `int`, `float`, `bool`, `string` và `type_debug` để xử lý kiểu dữ liệu một cách có kiểm tra.
3. Chuyển qua lại giữa chuỗi và danh sách, giữa dictionary và danh sách cặp khóa–giá trị.
4. Chuyển dữ liệu giữa cấu trúc Ansible với chuỗi JSON/YAML, và định dạng chuỗi, số dung lượng hoặc thời điểm.
5. Xử lý biến chưa có, dữ liệu sai định dạng và tránh đưa secrets hoặc giá trị chưa xác minh vào template.
6. Áp dụng các filters trong playbook chạy được trên `localhost`, xác minh kết quả bằng `assert` và `debug`.

## 2. Filter là gì và thực thi ở đâu?

**Filter** nhận một giá trị đầu vào, trả một giá trị đã biến đổi. Biểu thức Jinja2 được viết với dấu gạch đứng `|`:

```jinja2
{{ raw_port | int }}
{{ service_name | trim | lower | replace(' ', '-') }}
{{ host_csv | split(',') | map('trim') | list }}
```

Ở biểu thức thứ ba, dữ liệu được xử lý **từ trái sang phải**:

```text
"web01, web02 "
     |
     | split(',')
     v
["web01", " web02 "]
     |
     | map('trim')
     v
iterator của các chuỗi đã bỏ khoảng trắng
     |
     | list
     v
["web01", "web02"]
```

Filters trong template Ansible được đánh giá trên **control node**, nơi chạy Ansible. Filter **không tự kết nối** tới managed node; việc đọc dữ liệu remote, cài package hay ghi file vẫn do module và connection plugin phụ trách. Filter có thể xử lý một fact đã được thu thập hoặc một biến từ inventory, nhưng không tự thu thập fact đó.

### Ba khái niệm thường bị nhầm

| Khái niệm | Ví dụ | Công dụng |
| --- | --- | --- |
| **Filter** | `port_text \| int` | Biến đổi giá trị, trả kết quả |
| **Test** | `port_value is number` | Kiểm tra điều kiện, trả đúng/sai |
| **Module** | `ansible.builtin.copy` | Thực hiện một công việc trong task, có thể tác động máy đích |

Trong `when` hoặc `assert.that`, viết **biểu thức Jinja2 thuần**, không bọc thêm `{{ ... }}`:

```yaml
- name: Chỉ chạy khi số cổng hợp lệ
  ansible.builtin.debug:
    msg: "Cổng đã kiểm tra: {{ raw_port | int }}"
  when: (raw_port | int) >= 1024
```

Đoạn này chỉ minh họa cú pháp. Trong hệ thống thực, nếu `raw_port` có thể là chữ hoặc giá trị không hợp lệ, hãy **kiểm tra nguồn trước khi ép kiểu**; `int` có thể dùng giá trị mặc định khi không parse được, tạo kết quả sai mà không báo lỗi theo kỳ vọng.

## 3. Kiểm tra kiểu trước và sau khi chuyển đổi

YAML hỗ trợ giá trị chuỗi, số, boolean, list và mapping. Tuy nhiên dữ liệu đọc từ environment, CLI, API hoặc `stdout` thường đến dưới dạng chuỗi. Trước khi chuyển, cần biết mình đang có kiểu gì.

```yaml
---
- name: Quan sát kiểu dữ liệu qua Jinja2
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    port_as_text: "8080"
    port_as_number: 8080
    enabled_as_text: "false"
    enabled_as_bool: false

  tasks:
    - name: In kiểu dữ liệu quan sát được
      ansible.builtin.debug:
        msg:
          - "port_as_text={{ port_as_text | type_debug }}"
          - "port_as_number={{ port_as_number | type_debug }}"
          - "enabled_as_text={{ enabled_as_text | type_debug }}"
          - "enabled_as_bool={{ enabled_as_bool | type_debug }}"
```

`type_debug` (có tên đầy đủ `ansible.builtin.type_debug`) giúp xem tên kiểu Python/Ansible mà template đang nhận, ví dụ `str`, `int`, `bool`. Trong một số phiên bản hoặc nguồn dữ liệu, chuỗi có thể có kiểu wrapper riêng; hãy đọc output thực tế.

Đối với logic quan trọng, **ưu tiên test kiểu** thay vì so sánh chuỗi được in ra bởi `type_debug`:

```yaml
- name: Xác nhận kiểu trước khi sử dụng
  ansible.builtin.assert:
    that:
      - port_as_number is number
      - port_as_text is string
      - enabled_as_bool is boolean
```

Những test như `is string`, `is number`, `is mapping`, `is sequence` thuộc Jinja2; kết quả của chúng là boolean. `is sequence` cũng có thể đúng với chuỗi, nên khi cần chắc chắn một **danh sách host**, nên kiểm tra thêm `is not string` hoặc ràng buộc dữ liệu rõ ràng.

> **Cần phân biệt:** dấu nháy trong YAML thường biểu thị giá trị chuỗi `"8080"`; còn `8080` không có nháy là số. Nhưng khi một chuỗi Jinja2 được render trong playbook, Ansible có thể bảo toàn kiểu dữ liệu nhờ cơ chế templating của phiên bản hiện tại. Đừng suy luận kiểu chỉ từ cách giá trị xuất hiện khi `debug` in ra; hãy dùng test hoặc `type_debug`.

## 4. Chuyển thành số: `int` và `float`

Hai filters thường gặp nhất để chuyển chuỗi số thành dạng dùng cho tính toán hoặc so sánh là:

| Biểu thức | Kết quả dự kiến | Mục đích |
| --- | --- | --- |
| `"8080" \| int` | Số nguyên `8080` | So sánh số cổng, tính số lượng |
| `"0.75" \| float` | Số thực `0.75` | Tính tỷ lệ hoặc ngưỡng |
| `"12" \| int + 3` | Số nguyên `15` | Tính toán sau chuyển đổi |
| `"3.9" \| float` | Số thực `3.9` | Giữ phần thập phân |
| `"3.9" \| int` | Không phải cách làm tròn phù hợp | Không chuyển số thực sang nguyên khi ý nghĩa đòi giữ phần lẻ |

Với biểu thức có phép toán, **đặt ngoặc** để thể hiện rõ phạm vi ép kiểu:

```jinja2
{{ (workers_text | int) + 2 }}
{{ (ratio_text | float) * 100 }}
```

### 4.1. Phải kiểm tra dữ liệu đầu vào

Đối với Jinja2 `int`/`float`, khi không chuyển được dữ liệu, filter có thể trả về một **giá trị mặc định** (thường là `0` hoặc `0.0`). Kết quả `0` đôi khi nhìn hợp lý nhưng có thể che lỗi nhập liệu như `"eight"`.

Với dữ liệu số nguyên thập phân dương như cổng ứng dụng, kiểm tra cấu trúc chuỗi rồi mới chuyển:

```yaml
- name: Kiểm tra chuỗi cổng
  ansible.builtin.assert:
    that:
      - raw_port is string
      - raw_port is match('^[0-9]+$')
      - (raw_port | int) >= 1024
      - (raw_port | int) <= 65535
    fail_msg: "raw_port phải là chuỗi số nguyên thập phân trong dải 1024-65535"

- name: Sử dụng số cổng đã được kiểm tra
  ansible.builtin.debug:
    msg: "Cổng số nguyên: {{ raw_port | int }}"
```

`match` là **test** dựa trên regular expression. Dải cổng và định dạng chuỗi trong ví dụ là yêu cầu của bài lab; một phần mềm cụ thể có thể chấp nhận dải khác. Nếu ứng dụng cần độ chính xác tiền tệ hoặc tính toán khoa học, `float` dạng nhị phân có thể gây sai số; hãy chọn dạng dữ liệu chính xác và xác minh ràng buộc phù hợp.

### 4.2. Tránh nhầm thứ tự toán tử

Hai biểu thức sau khác nhau:

```jinja2
{{ (raw_count | int) + 5 }}
{{ (raw_count + '5') | int }}
```

Nếu `raw_count` là chuỗi `"10"`, biểu thức đầu trả `15`, biểu thức sau ghép chuỗi `"105"` rồi chuyển thành số `105`. Chỉ thao tác trực tiếp trên giá trị đã ép kiểu khi mục tiêu là tính toán số học.

## 5. Chuyển thành boolean: `bool` và các trường hợp dễ nhầm

Dữ liệu cấu hình thường có các giá trị `"true"`, `"false"`, `"yes"` hoặc `"off"` ở dạng **chuỗi**. Một chuỗi không rỗng trong biểu thức điều kiện thông thường có thể được xem là truthy, ngay cả khi nội dung của nó là `"false"`.

```yaml
vars:
  restart_as_text: "false"

tasks:
  - name: Chỉ chạy nếu giá trị thực sự là true
    ansible.builtin.debug:
      msg: "Có yêu cầu restart"
    when: restart_as_text | bool
```

Trong ví dụ, `restart_as_text | bool` trả `false` nên task được **skip**. Không viết `when: restart_as_text` nếu nguồn dữ liệu có thể là chuỗi `"false"`.

Theo tài liệu `ansible.builtin.bool`, các giá trị được nhận diện là:

| Dữ liệu đầu vào | Kết quả |
| --- | --- |
| `true`, `"true"`, `"yes"`, `"on"`, `1`, `"1"` | `true` |
| `false`, `"false"`, `"no"`, `"off"`, `0`, `"0"` | `false` |
| `"TRUE"`, `"FALSE"`, các biến thể chữ hoa/thường | Được hiểu không phân biệt hoa/thường |
| `"enabled"`, `"disabled"`, `[]`, `null`, cấu trúc không hợp lệ | **Không nằm trong bộ giá trị chuẩn; có thể phát cảnh báo deprecation** |

**Không dùng `bool` như phép kiểm tra “có nội dung hay không” cho mọi kiểu.** Với chuỗi bất kỳ, dùng `value | length > 0` sau khi bảo đảm nó được định nghĩa và có kiểu phù hợp. Với danh sách, dùng `items | length > 0`. Nếu cần logic “truthy/falsy” tổng quát, hãy xem các **tests** `is truthy` và `is falsy`, đồng thời đánh giá rõ ngữ nghĩa đầu vào.

Đối với cấu hình quan trọng, nên **xác minh tập giá trị chấp nhận** rồi mới gọi `bool`:

```yaml
- name: Chỉ chấp nhận true hoặc false dạng chuỗi
  ansible.builtin.assert:
    that:
      - raw_enabled is string
      - (raw_enabled | lower) in ['true', 'false']
    fail_msg: "raw_enabled phải là 'true' hoặc 'false'"

- name: Dùng boolean đúng kiểu
  ansible.builtin.debug:
    msg: "Bật tính năng: {{ raw_enabled | bool }}"
```

Điều này giảm nguy cơ nhập nhầm `"flase"` rồi nhận kết quả ngầm không mong muốn. Cú pháp `| bool` là filter Ansible; trong biểu thức `when` không cần `{{ }}`.

## 6. Chuỗi, danh sách và phép biến đổi trên nhiều phần tử

### 6.1. Chuyển chuỗi phân cách thành danh sách với `split`

Đầu vào:

```yaml
vars:
  host_csv: "web01, web02, web03"
```

Biểu thức:

```jinja2
{{ host_csv | split(',') | map('trim') | list }}
```

Kết quả mong đợi: `["web01", "web02", "web03"]`. Ý nghĩa từng filter:

- `split(',')` tách một chuỗi theo dấu phẩy, trả danh sách chuỗi.
- `map('trim')` áp dụng `trim` cho từng phần tử, loại khoảng trắng đầu/cuối.
- `list` hiện thực hóa kết quả `map` thành một danh sách để dùng cho `loop` hoặc truy cập nhiều lần.

**Bẫy phổ biến:** `host_csv | list` **không phải** cách chuyển chuỗi CSV thành danh sách host; filter `list` trên chuỗi có thể tạo danh sách **ký tự**. Cần dùng `split` theo đúng ký tự phân cách.

Nếu chuỗi có `",,"` hoặc khoảng trắng dư, thêm filter lọc phần tử rỗng:

```jinja2
{{ host_csv | split(',') | map('trim') | reject('equalto', '') | list }}
```

`reject` là filter chọn những phần tử **không thỏa** test được truyền vào; kết quả cuối vẫn cần `list` khi bạn muốn lưu một danh sách thật.

### 6.2. Chuyển danh sách về chuỗi với `join`

```yaml
vars:
  web_hosts:
    - web01
    - web02
    - web03

tasks:
  - name: In danh sách các host
    ansible.builtin.debug:
      msg: "{{ web_hosts | join(', ') }}"
```

Kết quả: `web01, web02, web03`.

`join` trả chuỗi; nó **không bảo toàn ranh giới phần tử** nếu chính phần tử cũng chứa dấu phân cách. Khi gửi cấu trúc qua API hoặc lưu file cấu hình máy đọc, thường nên dùng JSON/YAML thay vì nối chuỗi thủ công.

### 6.3. Chuyển đổi kiểu hàng loạt với `map`

```yaml
vars:
  ports_as_text:
    - "8001"
    - "8002"
    - "8003"

tasks:
  - name: In các cổng dưới dạng số
    ansible.builtin.debug:
      msg: "{{ ports_as_text | map('int') | list }}"
```

Kết quả là danh sách các số nguyên `[8001, 8002, 8003]`. Hãy kiểm tra đầu vào trước nếu có thể chứa chữ hoặc giá trị không hợp lệ, vì `int` có thể biến phần tử sai thành `0`.

## 7. Chuyển dictionary thành list và ngược lại

Đây là thao tác hữu ích khi phải lặp qua một mapping để tạo nhiều dòng cấu hình, hoặc khi API/CMDB gửi danh sách các cặp `key`/`value`.

### 7.1. `dict2items`: dictionary → list

Nguồn:

```yaml
vars:
  service_ports:
    web: 8080
    metrics: 9090
```

Biểu thức:

```jinja2
{{ service_ports | dict2items }}
```

Kết quả có dạng:

```yaml
- key: web
  value: 8080
- key: metrics
  value: 9090
```

Một task áp dụng:

```yaml
- name: Hiển thị từng cổng theo dịch vụ
  ansible.builtin.debug:
    msg: "Dịch vụ {{ item.key }} dùng cổng {{ item.value }}"
  loop: "{{ service_ports | dict2items }}"
```

`dict2items` biến mapping thành danh sách để dùng cùng `loop`. Nó **không đọc file inventory hoặc quét network**.

Có thể đổi tên hai trường nếu người đọc hoặc API dùng tên khác:

```jinja2
{{ service_ports | dict2items(key_name='service', value_name='port') }}
```

Lúc này mỗi phần tử là mapping có khóa `service` và `port`.

### 7.2. `items2dict`: list → dictionary

```yaml
vars:
  service_entries:
    - key: web
      value: 8080
    - key: metrics
      value: 9090
```

Biểu thức:

```jinja2
{{ service_entries | items2dict }}
```

Trả về mapping tương đương:

```yaml
web: 8080
metrics: 9090
```

Với tên trường riêng:

```yaml
vars:
  app_entries:
    - service: web
      port: 8080
    - service: metrics
      port: 9090

tasks:
  - name: Trở lại dạng dictionary
    ansible.builtin.debug:
      msg: "{{ app_entries | items2dict(key_name='service', value_name='port') }}"
```

Mỗi phần tử phải có đúng những khóa được định nghĩa bởi `key_name` và `value_name`; nếu không, filter có thể phát sinh lỗi `KeyError`. Nếu nhiều phần tử có cùng khóa, việc chuyển sang dictionary có thể **làm mất thông tin trùng khóa**; phát hiện trùng lặp trước khi xây cấu trúc dùng cho triển khai.

## 8. Chuyển giữa cấu trúc dữ liệu và chuỗi JSON/YAML

### 8.1. `to_json`, `to_yaml` và dạng dễ đọc

Đầu vào là mapping Ansible:

```yaml
vars:
  app_config:
    name: demo
    enabled: true
    ports:
      - 8080
      - 9090
```

Các biểu thức thường dùng:

```jinja2
{{ app_config | to_json }}
{{ app_config | to_nice_json(indent=2) }}
{{ app_config | to_yaml }}
{{ app_config | to_nice_yaml(indent=2) }}
```

Các filters trên tạo **chuỗi được tuần tự hóa**; `to_json`/`to_yaml` phục vụ trao đổi dữ liệu với định dạng máy đọc, còn `to_nice_json`/`to_nice_yaml` định dạng cho con người dễ nhìn. Nếu bạn đặt đầu ra trong `ansible.builtin.copy.content` hoặc file `.j2` thì nội dung file là chuỗi JSON/YAML đó.

Lưu ý quan trọng:

- `to_json` và `to_nice_json` mặc định có thể escape ký tự Unicode thành các chuỗi `\u....`. Dùng `ensure_ascii=False` khi định dạng cần giữ tiếng Việt trực tiếp.
- `indent` điều chỉnh thụt lề; `sort_keys` (nơi hỗ trợ) quyết định sắp xếp khóa.
- `to_yaml` và `to_nice_yaml` sử dụng PyYAML, có thể tự xuống dòng khi văn bản dài. Tùy chọn `width` giúp điều chỉnh độ rộng dòng, chẳng hạn `to_nice_yaml(width=1337)`.
- Chuyển sang chuỗi để hiển thị **không thay đổi** biến gốc. Đừng tưởng dữ liệu đã biến thành dictionary chỉ vì bản in trông giống YAML.

Ví dụ lưu cấu hình JSON bằng `copy` trên control node trong lab:

```yaml
- name: Lưu cấu hình thành JSON
  ansible.builtin.copy:
    dest: /tmp/jinja-filters-config.json
    content: "{{ app_config | to_nice_json(indent=2, ensure_ascii=False) }}\n"
    mode: '0600'
```

`mode: '0600'` là minh họa quyền file local trên hệ Unix. Nếu nội dung là bí mật thực, còn phải quản lý nơi lưu, quyền truy cập và log; **serialize không phải mã hóa**.

### 8.2. `from_json` và `from_yaml`: chuỗi → cấu trúc

Giả sử bạn nhận dữ liệu dưới dạng **chuỗi**:

```yaml
vars:
  api_json: |
    {"name":"demo","port":8080,"enabled":true}
  settings_yaml: |
    name: demo
    port: 8080
    enabled: true
```

Có thể giải mã:

```jinja2
{{ api_json | from_json }}
{{ settings_yaml | from_yaml }}
```

Kết quả là một cấu trúc có thể truy cập bằng `data['port']`, `data['enabled']`. Trong Ansible, một số ngữ cảnh có thể **tự chuyển** chuỗi JSON/YAML sang cấu trúc, nên các filters này chủ yếu cần khi bạn thực sự có dữ liệu dạng **string**, chẳng hạn `stdout` của command/API.

Ví dụ khi dữ liệu từ một command đã nằm ở `register_result.stdout`:

```yaml
- name: Chuyển chuỗi JSON thành dictionary
  ansible.builtin.set_fact:
    parsed_payload: "{{ register_result.stdout | from_json }}"
```

Đây là **đoạn task minh họa**, giả định `register_result` đã có `stdout` chứa JSON hợp lệ. `from_json` lỗi nếu đầu vào không phải JSON hợp lệ; hãy xác minh nguồn, schema và xử lý lỗi theo quy trình. Với `from_yaml`, đầu vào cũng phải là **chuỗi**. Truyền trực tiếp list/dict đã được parse qua `from_yaml` là cách dùng không đúng và bị cảnh báo deprecated trong các phiên bản mới.

> **An toàn dữ liệu:** parse YAML/JSON chỉ diễn giải dữ liệu, không có tác dụng kiểm soát quyền hay đảm bảo tính tin cậy của nội dung. Sau khi parse, cần xác minh các trường bắt buộc, kiểu và giá trị trước khi sử dụng trong lệnh, template, URL hoặc file cấu hình.

## 9. Chuẩn hóa văn bản và định dạng cho con người

### 9.1. Các filters chuỗi thông dụng

| Đầu vào / filter | Kết quả dự kiến | Ứng dụng |
| --- | --- | --- |
| `" Web API " \| trim` | `"Web API"` | Bỏ khoảng trắng thừa |
| `"Production" \| lower` | `"production"` | Chuẩn hóa nhãn môi trường |
| `"web" \| upper` | `"WEB"` | In header và mã ký hiệu |
| `"app server" \| replace(' ', '-')` | `"app-server"` | Tạo slug đơn giản |
| `"api01" \| capitalize` | `"Api01"` | Định dạng nhãn hiển thị |
| `"web01,web02" \| split(',')` | `["web01", "web02"]` | Tách chuỗi thành list |
| `['web01', 'web02'] \| join(',')` | `"web01,web02"` | Ghép phần tử thành chuỗi |

Ví dụ tạo tên file log từ nhãn ứng dụng:

```yaml
vars:
  application_name: " Inventory Service "
tasks:
  - name: Xem tên chuẩn hóa
    ansible.builtin.debug:
      msg: "{{ application_name | trim | lower | replace(' ', '-') }}.log"
```

Kết quả: `inventory-service.log`. Đây là ví dụ đơn giản; trong production, tên file nhận từ input bên ngoài cần quy tắc kiểm tra ký tự hợp lệ, dấu `/`, `..` và các ký tự đặc biệt. `lower`/`replace` **không phải** một bộ kiểm tra an toàn cho đường dẫn.

### 9.2. Định dạng số dung lượng

Một số cấu hình trả dung lượng theo byte, nhưng báo cáo vận hành cần chuỗi dễ đọc:

```jinja2
{{ 10240 | human_readable }}
{{ '10 KB' | human_to_bytes }}
```

Theo các ví dụ trong tài liệu Ansible, `10240 | human_readable` cho kết quả dạng `10.00 KB`; `human_to_bytes` chuyển chuỗi dung lượng hợp lệ sang số byte. Cần đọc rõ đơn vị, quy tắc làm tròn và `isbits` khi xử lý bit/byte; không mặc định `GB` trong mọi phần mềm đều có cùng quy ước với `GiB`.

`human_readable` hữu ích để **hiển thị**; khi so sánh giá trị với ngưỡng, dùng dữ liệu số byte đã được kiểm tra.

### 9.3. Định dạng thời gian với `strftime`

`strftime` nhận chuỗi mẫu định dạng và có thể nhận epoch (giây):

```jinja2
{{ '%Y-%m-%d' | strftime(seconds=1441357287, utc=true) }}
```

Kết quả cho epoch minh họa là `2015-09-04` ở UTC. Nếu không nêu `utc=true`, kết quả có thể phụ thuộc múi giờ của control node. Đối với logs hoặc artifact audit, ghi rõ múi giờ và không dùng giá trị `ansible_date_time` đã thu thập từ đầu play làm thời gian hiện tại nếu playbook chạy kéo dài.

Khi nguồn là một chuỗi ngày giờ chứ không phải epoch, filter `to_datetime` có thể parse theo format được khai báo. Việc tính chênh lệch thời gian cần tính tới timezone, độ chính xác và cách nhập dữ liệu; tránh tự cắt chuỗi để suy ra timestamp.

## 10. Xử lý biến undefined và giá trị mặc định

Một filter khác hay kết hợp với ép kiểu là `default`:

```jinja2
{{ app_port | default('8080') | int }}
{{ service_name | default('web') | trim | lower }}
```

Khi `app_port` **không được định nghĩa**, biểu thức đầu dùng chuỗi `"8080"` rồi chuyển thành số. Tuy nhiên:

- `default('8080')` mặc định chỉ thay khi biến **undefined**, không thay mọi giá trị `0`, `false` hoặc chuỗi rỗng.
- `default('8080', true)` còn thay khi giá trị **falsy**. Dùng tùy chọn này phải có chủ đích vì `0` hoặc `false` có thể là giá trị cấu hình hợp lệ.
- Nếu người dùng **đã cung cấp giá trị sai** như `"not-a-port"`, `default` không tự sửa và `int` có thể trả `0`. Cần có bước `assert`.

Ví dụ trong playbook:

```yaml
- name: Kiểm tra phải có mã ứng dụng
  ansible.builtin.assert:
    that:
      - app_name is defined
      - app_name is string
      - (app_name | trim | length) > 0

- name: Chuẩn hóa tên ứng dụng
  ansible.builtin.debug:
    msg: "{{ app_name | trim | lower }}"
```

Trong module Ansible có nhiều biến từ `group_vars`, `host_vars`, roles và Vault, nên biến còn thiếu đôi khi là **lỗi cấu hình** cần dừng sớm thay vì âm thầm chọn mặc định. Lựa chọn giữa `default` và `mandatory`/`assert` phụ thuộc giá trị đó thực sự tùy chọn hay bắt buộc.

## 11. Lab hoàn chỉnh: chuẩn hóa cấu hình dịch vụ trên `localhost`

Lab này dùng các biến đầu vào dạng chuỗi mô phỏng dữ liệu API hoặc cấu hình bên ngoài. Nó **không kết nối** máy khác và **không chỉnh sửa** file hay service; các task chỉ kiểm tra và hiển thị. Cần một control node Linux/macOS có phiên bản Ansible hỗ trợ các filters đang dùng.

Tạo file `filters-lab.yml`:

```yaml
---
- name: Thực hành Jinja2 filters và kiểm tra kiểu dữ liệu
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    raw_port: "8080"
    raw_enabled: "false"
    raw_backends: "web01, web02, web03"

    raw_api_json: |
      {"retries": 3, "owner": "platform", "secure": true}

    service_info:
      name: " Inventory API "
      environment: "Production"

  tasks:
    - name: Kiểm tra đầu vào trước khi ép kiểu
      ansible.builtin.assert:
        that:
          - raw_port is string
          - raw_port is match('^[0-9]+$')
          - (raw_port | int) >= 1024
          - (raw_port | int) <= 65535
          - raw_enabled is string
          - (raw_enabled | lower) in ['true', 'false']
          - (raw_backends | trim | length) > 0
        fail_msg: "Cấu hình đầu vào không đáp ứng hợp đồng dữ liệu"

    - name: Chuyển dữ liệu đầu vào sang dạng sử dụng được
      ansible.builtin.set_fact:
        port_number: "{{ raw_port | int }}"
        is_enabled: "{{ raw_enabled | bool }}"
        backend_hosts: "{{ raw_backends | split(',') | map('trim') | list }}"
        api_options: "{{ raw_api_json | from_json }}"
        service_id: "{{ service_info.name | trim | lower | replace(' ', '-') }}"

    - name: Kiểm tra kết quả có kiểu và giá trị đúng
      ansible.builtin.assert:
        that:
          - port_number is number
          - port_number == 8080
          - is_enabled is boolean
          - not is_enabled
          - backend_hosts is sequence
          - backend_hosts is not string
          - backend_hosts | length == 3
          - backend_hosts[0] == 'web01'
          - api_options is mapping
          - api_options.retries == 3
          - api_options.secure is boolean
          - service_id == 'inventory-api'

    - name: Hiển thị các giá trị đã chuyển
      ansible.builtin.debug:
        msg:
          - "port={{ port_number }} ({{ port_number | type_debug }})"
          - "enabled={{ is_enabled }} ({{ is_enabled | type_debug }})"
          - "backends={{ backend_hosts | join(';') }}"
          - "retries={{ api_options.retries }}"
          - "service_id={{ service_id }}"

    - name: Định dạng báo cáo JSON chỉ để hiển thị
      ansible.builtin.debug:
        msg: >-
          {{ {'port': port_number,
              'enabled': is_enabled,
              'backends': backend_hosts,
              'service': service_id}
             | to_nice_json(indent=2, ensure_ascii=False) }}
```

### 11.1. Kiểm tra trước khi thực thi

```bash
ansible --version

ansible-playbook -i 'localhost,' filters-lab.yml --syntax-check
ansible-playbook -i 'localhost,' filters-lab.yml --list-hosts
ansible-playbook -i 'localhost,' filters-lab.yml --list-tasks
```

Các lệnh `--syntax-check`, `--list-hosts` và `--list-tasks` chỉ kiểm tra cú pháp và phạm vi chạy, **không thực thi assert hoặc đánh giá mọi dữ liệu lúc chạy**. Tiếp tục:

```bash
ansible-playbook -i 'localhost,' filters-lab.yml
```

Kỳ vọng hai task `assert` thành công và `debug` hiện cổng `8080`, `enabled=False`, ba backend, `retries=3` và `service_id=inventory-api`. Đầu ra có thể khác về cách Ansible hiển thị chữ hoa/thường của boolean hoặc wrapper kiểu; điều cần kiểm tra là **giá trị và kiểu đúng trong `assert`**.

### 11.2. Thử dữ liệu lỗi một cách có chủ đích

Sửa `raw_port: "8080"` thành `raw_port: "eight-thousand"` rồi chạy lại playbook. Task `assert` đầu tiên sẽ **không đạt**, trước khi `int` được dùng để tạo cấu hình thật.

Sửa lại cổng hợp lệ, sau đó thử `raw_enabled: "flase"`. Kiểm tra điều kiện tập giá trị `['true', 'false']` sẽ phát hiện lỗi gõ. Đây là lợi ích của **validate → convert → use**: xử lý dữ liệu sai tại ranh giới đầu vào, tránh chuyển sai thành một giá trị có vẻ hợp lệ.

### 11.3. Nếu cần viết template cấu hình

Trong thực tế, module `ansible.builtin.template` có thể render một file `.j2` từ các giá trị đã kiểm tra. Ví dụ nội dung `service.conf.j2`:

```jinja2
[service]
name={{ service_id }}
port={{ port_number }}
enabled={{ 'true' if is_enabled else 'false' }}
backends={{ backend_hosts | join(',') }}
```

Dòng `enabled` ở đây định dạng boolean thành **chuỗi chữ thường** theo hợp đồng của file cấu hình minh họa. Nếu ứng dụng yêu cầu `yes/no`, `1/0` hoặc JSON boolean, cần chọn định dạng theo **schema của ứng dụng**, không mặc định `True/False` của Python luôn hợp lệ.

Đối với JSON cấu hình, ưu tiên `to_json` trên một mapping đầy đủ thay vì tự ghép từng ký tự `{`, dấu nháy và dấu phẩy. Cách đó giữ kiểu của số, boolean và danh sách ổn định hơn.

## 12. Những lỗi thường gặp khi dùng filters

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| `when: raw_flag` vẫn chạy khi `raw_flag="false"` | Chuỗi không rỗng có thể truthy | Kiểm tra giá trị hợp lệ rồi dùng `raw_flag \| bool` |
| `"abc" \| int` tạo ra số không mong muốn | Chuyển kiểu thất bại và dùng mặc định | Validate chuỗi số bằng `assert`/test trước |
| `"a,b" \| list` cho các ký tự | Dùng `list` trên chuỗi chưa tách | Dùng `split(',')` rồi `list` |
| `map('trim')` chưa có list thật | `map` có thể trả iterator | Thêm `\| list` khi cần materialize |
| `items2dict` báo `KeyError` | Phần tử không có trường `key/value` như kỳ vọng | Chỉ định `key_name`/`value_name` hoặc sửa dữ liệu |
| `from_json` không parse được | Đầu vào JSON không hợp lệ hoặc đã là object | Kiểm tra chuỗi raw và schema; không gọi parse lên object |
| `from_yaml` nhận dictionary đã parse | Đầu vào không phải string, hành vi bị deprecated | Chỉ dùng `from_yaml` với chuỗi YAML |
| `default(..., true)` thay cả số `0` | Tham số thứ hai thay cả giá trị falsy | Chỉ bật khi mọi giá trị falsy đều được xem như thiếu |
| Kết quả `to_yaml`/`to_json` bị dùng như mapping | Serialize đã tạo chuỗi | Sử dụng mapping gốc hoặc parse string khi thực sự cần |
| Cùng filter chạy khác sau nâng cấp | Phiên bản Ansible/Jinja2 thay đổi quy tắc hoặc cảnh báo | Khóa phiên bản core/collections, đọc porting guide và kiểm thử lại |
| Dữ liệu tiếng Việt thành `\u....` trong JSON | Mặc định escape Unicode của serializer | Dùng `ensure_ascii=False` khi consumer cho phép Unicode |
| `debug` để lộ secret sau khi `to_nice_yaml` | Format không có chức năng bảo mật | Không in secrets; dùng Vault, phân quyền và `no_log` phù hợp |

Một số tình huống cần phân biệt thêm:

- **Giá trị null, rỗng và undefined**: `null` là giá trị đã có, `''` là chuỗi rỗng, còn **undefined** là biến không tồn tại. `default` hành xử khác nhau giữa các trạng thái này.
- **Ép kiểu và định dạng**: `to_json` tạo **chuỗi JSON**; `bool` tạo **boolean**; `join` tạo **chuỗi** từ danh sách; `dict2items` tạo **danh sách** từ dictionary. Đọc tên filter chưa đủ, hãy kiểm tra **kiểu đầu ra**.
- **Filter và quyền thực thi**: filters được chạy trên control node, nhưng tham số sau render có thể chuyển vào task có `become` trên host đích. Chuyển đổi kiểu chính xác không thay thế kiểm tra quyền và phạm vi host.
- **An toàn template**: khi dùng dữ liệu từ nguồn ngoài để tạo đường dẫn, câu lệnh shell hoặc tên tài nguyên, phải kiểm tra dữ liệu theo hợp đồng và dùng module phù hợp. `quote` dành cho đối số shell giúp giảm một lớp rủi ro nhưng không tự biến một thao tác shell thành an toàn trong mọi tình huống.

## 13. Bài tập vận dụng

### Bài 1. Cổng là chuỗi

Đầu vào `raw_port: "9090"`. Viết biểu thức tính cổng cộng `10`.

**Đáp án:** `{{ (raw_port | int) + 10 }}`, cho `9100`. Trong playbook thực, kiểm tra đầu vào và giới hạn cổng trước khi cộng.

### Bài 2. Boolean bị hiểu sai

Đầu vào `feature_enabled: "false"`. Vì sao `when: feature_enabled` có thể vẫn chạy? Cách viết đúng?

**Đáp án:** `"false"` là chuỗi không rỗng, có thể được xem là truthy. Sau khi kiểm tra nó thuộc tập giá trị được hỗ trợ, dùng `when: feature_enabled | bool`.

### Bài 3. Danh sách từ CSV

Đầu vào `raw_hosts: "api01, api02, api03"`. Hãy tạo list bỏ khoảng trắng và nối lại bằng dấu chấm phẩy.

**Đáp án:**

```jinja2
{{ raw_hosts | split(',') | map('trim') | list }}
{{ raw_hosts | split(',') | map('trim') | join(';') }}
```

Dòng đầu trả danh sách `["api01", "api02", "api03"]`; dòng sau trả chuỗi `api01;api02;api03`.

### Bài 4. Định dạng JSON mà vẫn giữ boolean

Cho mapping `{'enabled': false, 'port': 8080}`. Cần nội dung file JSON để API đọc.

**Đáp án:** `{{ {'enabled': false, 'port': 8080} | to_nice_json(indent=2) }}`. Không tự ghép `"false"` bằng cách in chuỗi nếu schema đòi JSON boolean; serialize mapping sẽ giữ kiểu dữ liệu đúng.

### Bài 5. Tạo list để lặp qua dictionary

Mapping:

```yaml
services:
  web: 8080
  metrics: 9090
```

**Yêu cầu:** viết task lặp qua hai dịch vụ.

**Đáp án:**

```yaml
- name: Duyệt tên và cổng dịch vụ
  ansible.builtin.debug:
    msg: "{{ item.key }}: {{ item.value }}"
  loop: "{{ services | dict2items }}"
```

### Bài 6. Ngăn lỗi mất dữ liệu từ `default`

Một dịch vụ cho phép cổng `0` để yêu cầu hệ điều hành cấp phát cổng ngẫu nhiên. Cách chọn nào giữ nguyên `0` khi biến đã tồn tại: `service_port | default(8080)` hay `service_port | default(8080, true)`?

**Đáp án:** dùng `service_port | default(8080)` nếu chỉ muốn thay khi **undefined**. Dạng thêm tham số `true` còn thay giá trị falsy như `0` và làm sai ý nghĩa của cấu hình.

### Tự kiểm tra kiến thức

- [ ] Tôi biết filters đánh giá trên control node và không tự chạy module trên máy đích.
- [ ] Tôi phân biệt được filter, test và module; đặt `when` đúng cú pháp.
- [ ] Tôi biết `bool` có tập đầu vào hợp lệ và không dùng bừa cho list/dict.
- [ ] Tôi có thể dùng `type_debug`/test kiểu để kiểm tra dữ liệu, rồi `int`/`float`/`bool` cho chuyển đổi.
- [ ] Tôi dùng `split`/`join`/`map` đúng khi thao tác danh sách.
- [ ] Tôi biết `dict2items`/`items2dict` và giới hạn khi khóa bị trùng.
- [ ] Tôi hiểu `to_json`/`to_yaml` tạo string, còn `from_json`/`from_yaml` đọc string.
- [ ] Tôi kiểm tra dữ liệu trước khi dùng trong template, module và output nhạy cảm.

## 14. Tài liệu tham khảo chính thức

1. [Ansible — Using filters to manipulate data](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_filters.html): quản lý kiểu, `default`, list/map, YAML/JSON, định dạng và thời gian.
2. [`ansible.builtin.bool` filter](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/bool_filter.html): các giá trị true/false được hỗ trợ và cảnh báo đối với đầu vào không hợp lệ.
3. [`ansible.builtin.type_debug` filter](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/type_debug_filter.html): xem kiểu dữ liệu tại bước render.
4. [`ansible.builtin.dict2items` filter](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/dict2items_filter.html): mapping thành danh sách cặp khóa và giá trị.
5. [`ansible.builtin.items2dict` filter](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/items2dict_filter.html): danh sách cặp khóa và giá trị thành mapping.
6. [`ansible.builtin.to_json` filter](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/to_json_filter.html): serializing và tùy chọn `ensure_ascii`.
7. [`ansible.builtin.from_yaml` filter](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/from_yaml_filter.html): parse YAML **string** về cấu trúc biến.
8. [`ansible.builtin.human_readable` filter](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/human_readable_filter.html): trình bày dung lượng ở dạng dễ đọc.
9. [`ansible.builtin.strftime` filter](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/strftime_filter.html): định dạng ngày giờ và tùy chọn UTC.
10. [Ansible Core 2.18 Porting Guide](https://docs.ansible.com/projects/ansible/latest/porting_guides/porting_guide_core_2.18.html): thay đổi cảnh báo khi đưa giá trị không hợp lệ vào `bool` và `from_yaml`.

**Nguyên tắc áp dụng:** xác minh kiểu và phạm vi giá trị đầu vào, chuyển đổi bằng filter thích hợp, kiểm tra kết quả sau chuyển đổi, rồi mới truyền cho module hoặc đưa vào template. Khi nhiều máy cùng chạy một playbook, hợp đồng dữ liệu nhất quán giúp giảm lỗi cấu hình khó phát hiện.
