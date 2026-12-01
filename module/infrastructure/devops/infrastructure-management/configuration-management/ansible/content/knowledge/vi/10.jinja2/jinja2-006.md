# Biến đổi list hoặc dictionary bằng map, selectattr và dict2items

## Mục tiêu bài học

Trong dự án Ansible, inventory và các tệp biến thường chứa danh sách máy, danh sách dịch vụ, cấu hình cổng, tags hoặc một dictionary ánh xạ tên dịch vụ tới tham số. Playbook không phải lúc nào cũng cần toàn bộ dữ liệu: đôi khi chỉ cần tên những dịch vụ đang bật, cổng của các dịch vụ thuộc môi trường production, hoặc danh sách cặp khóa/giá trị để lặp qua cấu hình.

Jinja2 cho phép **biến đổi dữ liệu ngay tại nơi sử dụng** thay vì viết nhiều task chỉ để sao chép hoặc lọc biến. Ba filter quan trọng trong tình huống này là:

- `map`: lấy một thuộc tính từ mỗi phần tử hoặc áp dụng cùng một filter cho từng phần tử.
- `selectattr`: giữ lại phần tử thỏa một điều kiện trên thuộc tính.
- `dict2items`: đổi một dictionary thành danh sách các phần tử mang `key` và `value`, phù hợp để lọc hoặc lặp.

Sau bài học, bạn có thể đọc và viết chuỗi filter, dự đoán kiểu dữ liệu sau từng bước, xử lý thuộc tính thiếu, kiểm tra dữ liệu trước khi cấu hình hạ tầng và dùng kết quả trong `debug`, `assert`, `loop` hoặc template.

## 1. Nhận biết kiểu dữ liệu đầu vào và đầu ra

Bắt đầu với hai cấu trúc YAML thường gặp:

```yaml
# List: các phần tử là dictionary
services:
  - name: api
    port: 8080
    enabled: true
  - name: worker
    port: 9090
    enabled: false
  - name: frontend
    port: 8081
    enabled: true

# Dictionary: tên dịch vụ là key, cấu hình là value
service_catalog:
  web:
    port: 8080
    enabled: true
  api:
    port: 9000
    enabled: true
  old_worker:
    port: 9010
    enabled: false
```

Hai cấu trúc có thể biểu diễn dữ liệu tương tự, nhưng cách duyệt khác nhau. Trong list, các phần tử đã là những bản ghi; trong dictionary, tên dịch vụ nằm ở **key của mapping**, nên phải lưu ý khi cần lọc theo giá trị.

| Biểu thức | Dạng đầu vào | Kết quả logic |
| --- | --- | --- |
| `services | map(attribute='name')` | List các dictionary | Dãy tên `api, worker, frontend` |
| `services | selectattr('enabled', 'equalto', true)` | List các dictionary | Dãy hai bản ghi `api` và `frontend` |
| `service_catalog | dict2items` | Dictionary | List các bản ghi `{'key': ..., 'value': ...}` |
| `service_catalog | dict2items | selectattr('value.enabled', 'equalto', true)` | Dictionary được chuyển thành list | Hai bản ghi ứng với `web` và `api` |
| `... | list` | Iterable/generator | List cụ thể để in, đếm hoặc truyền cho tác vụ |

Sơ đồ chuyển đổi:

```text
List các bản ghi
   |
   +-- selectattr(...) --> các bản ghi được chọn
   |                          |
   |                          +-- map(attribute='name') --> dãy tên --> list
   |
   +-- map(attribute='port') --> dãy cổng --> list

Dictionary tên -> cấu hình
   |
   +-- dict2items --> list [{key: tên, value: cấu hình}, ...]
                            |
                            +-- selectattr('value.enabled', ...) --> list được lọc
                            |                                       |
                            |                                       +-- items2dict --> dictionary
                            |
                            +-- loop trong task Ansible
```

**Điểm cần nhớ:** `map` và `selectattr` trong Jinja2 thường trả về một đối tượng có thể duyệt (iterator/generator), chứ không nhất thiết là list đã được tạo sẵn. Khi cần một list thực để lưu biến, xem kết quả hoặc tính chiều dài, hãy thêm `| list`. Filter `dict2items` trả về list các dictionary ngay sau khi chuyển đổi.

Các biểu thức bên dưới dùng tên ngắn của filter để dễ đọc. Chúng tương ứng với các filter có thể tra cứu dưới tên `ansible.builtin.map`, `ansible.builtin.selectattr` và `ansible.builtin.dict2items` trong Ansible.

## 2. Dùng map để trích xuất thuộc tính

Với biến `services` ở trên, bạn muốn lấy tên các dịch vụ:

```jinja2
{{ services | map(attribute='name') | list }}
```

Giá trị mong đợi:

```yaml
- api
- worker
- frontend
```

`map(attribute='name')` không thay đổi các bản ghi gốc. Nó duyệt từng dictionary và lấy giá trị của key/thuộc tính `name`, giống việc lấy lần lượt `services[0]['name']`, `services[1]['name']`, v.v.

Trích xuất cổng:

```jinja2
{{ services | map(attribute='port') | list }}
```

Kết quả tương đương list `[8080, 9090, 8081]`. Vì dữ liệu gốc lưu cổng dưới dạng số, kết quả vẫn là các giá trị số, chưa được biến thành chuỗi chỉ vì có filter `map`.

### Áp dụng một filter cho từng phần tử bằng map

`map` còn có dạng `map('tên_filter', đối_số...)`. Chẳng hạn đổi danh sách tên thành chữ hoa:

```jinja2
{{ services | map(attribute='name') | map('upper') | list }}
```

Kết quả:

```yaml
- API
- WORKER
- FRONTEND
```

Bạn cũng có thể nối các tên thành chuỗi phục vụ thông báo:

```jinja2
{{ services | map(attribute='name') | join(', ') }}
```

Kết quả `api, worker, frontend`. Trong ví dụ này, `join` đã tiêu thụ dãy phần tử, nên không cần thêm `| list` ở giữa.

**Tránh nhầm hai cú pháp:**

- `map(attribute='name')` lấy thuộc tính/key tên `name` của từng phần tử.
- `map('upper')` gọi filter `upper` lên mỗi phần tử trong dãy hiện tại.

Nếu áp dụng `map('upper')` trực tiếp cho list các dictionary, dữ liệu không có dạng chuỗi mong đợi. Thông thường phải lấy tên trước, rồi mới đổi chữ hoa.

### Khi thuộc tính có thể thiếu

Giả sử một bản ghi không có `name`. Truy cập thuộc tính thiếu có thể khiến tác vụ lỗi khi bạn tiêu thụ kết quả. Với những phiên bản Jinja2 được Ansible hỗ trợ hiện đại, có thể chọn giá trị mặc định cho thuộc tính:

```jinja2
{{ services | map(attribute='name', default='unknown') | list }}
```

Tuy nhiên, dùng `unknown` có thể che giấu dữ liệu inventory sai. Đối với định danh host, tên tài nguyên hoặc cổng phục vụ triển khai, nên **kiểm tra đủ trường bắt buộc bằng `assert`** thay vì âm thầm tạo giá trị thay thế.

## 3. Dùng selectattr để lọc theo điều kiện

`selectattr` đi qua một dãy bản ghi, kiểm tra một thuộc tính của mỗi bản ghi và chỉ giữ bản ghi thỏa điều kiện.

Ví dụ chọn dịch vụ bật:

```jinja2
{{ services | selectattr('enabled', 'equalto', true) | list }}
```

Kết quả tương đương:

```yaml
- name: api
  port: 8080
  enabled: true
- name: frontend
  port: 8081
  enabled: true
```

Trong biểu thức:

- `'enabled'` là tên thuộc tính/key cần kiểm tra.
- `'equalto'` là tên phép thử (test) của Jinja2.
- `true` là giá trị boolean cần so sánh, không phải chuỗi `'true'`.
- `| list` biến kết quả lọc thành list để có thể xem và tái sử dụng.

Một số phép thử hay gặp:

| Biểu thức | Giữ lại phần tử có |
| --- | --- |
| `selectattr('enabled', 'equalto', true)` | `enabled` bằng boolean `true` |
| `selectattr('environment', 'equalto', 'staging')` | `environment` bằng chuỗi `staging` |
| `selectattr('port', 'defined')` | Thuộc tính `port` được khai báo |
| `selectattr('name', 'in', ['api', 'frontend'])` | `name` thuộc danh sách đã cho |
| `rejectattr('enabled', 'equalto', true)` | Loại những phần tử có `enabled` bằng `true` |

Nếu chỉ viết `selectattr('enabled')` mà bỏ phép thử, Jinja2 kiểm tra **truthiness** của giá trị. Cách này ngắn nhưng dễ gây nhầm khi nguồn YAML/API chứa chuỗi `"false"` (chuỗi không rỗng được coi là truthy). Với dữ liệu kiểm soát phạm vi triển khai, hãy dùng boolean thực và điều kiện `equalto` rõ ràng.

### Kết hợp lọc rồi lấy tên

Đây là chuỗi rất thường gặp:

```jinja2
{{ services
   | selectattr('enabled', 'equalto', true)
   | map(attribute='name')
   | list }}
```

Dữ liệu đi qua ba bước:

1. `selectattr` giữ bản ghi của `api` và `frontend`.
2. `map` lấy mỗi giá trị `name`.
3. `list` thu kết quả thành `['api', 'frontend']`.

Nếu chỉ cần danh sách cổng đang dùng:

```jinja2
{{ services
   | selectattr('enabled', 'equalto', true)
   | map(attribute='port')
   | list }}
```

Kết quả `[8080, 8081]`.

**Thứ tự filter quyết định ý nghĩa.** Nếu dùng `map(attribute='name')` trước rồi `selectattr('enabled', ...)` sau, các phần tử lúc đó chỉ còn là chuỗi tên, không còn trường `enabled` để lọc. Hãy lọc các bản ghi trong khi còn đủ thuộc tính, rồi trích xuất trường cần dùng.

### Phòng trường hợp thiếu thuộc tính dùng để lọc

Nếu `enabled` là tùy chọn, trước tiên có thể giữ những bản ghi có trường này:

```jinja2
{{ services
   | selectattr('enabled', 'defined')
   | selectattr('enabled', 'equalto', true)
   | map(attribute='name')
   | list }}
```

Đây là cách bỏ qua bản ghi thiếu trường `enabled`. Nếu quy tắc nghiệp vụ yêu cầu **mọi dịch vụ phải khai báo `enabled`**, hãy dùng `assert` để báo lỗi đầu vào thay vì bỏ qua âm thầm.

## 4. Dùng dict2items để biến dictionary thành danh sách bản ghi

Nhiều bộ biến hạ tầng được tổ chức theo tên làm key:

```yaml
service_catalog:
  web:
    port: 8080
    enabled: true
  api:
    port: 9000
    enabled: true
  old_worker:
    port: 9010
    enabled: false
```

Ở dạng này, `service_catalog` là dictionary, không phải list các bản ghi có trường `name`. Khi cần lặp từng cặp tên–cấu hình hoặc lọc theo trường bên trong giá trị, hãy đổi cấu trúc bằng `dict2items`:

```jinja2
{{ service_catalog | dict2items }}
```

Kết quả có dạng:

```yaml
- key: web
  value:
    port: 8080
    enabled: true
- key: api
  value:
    port: 9000
    enabled: true
- key: old_worker
  value:
    port: 9010
    enabled: false
```

Như vậy, `key` chứa tên dịch vụ, còn `value` giữ nguyên dictionary cấu hình tương ứng. `dict2items` **không tự lọc, không thay đổi cổng hay trạng thái**.

### Lọc dictionary dựa trên thuộc tính bên trong value

Bây giờ có thể lọc các dịch vụ đang bật:

```jinja2
{{ service_catalog
   | dict2items
   | selectattr('value.enabled', 'equalto', true)
   | list }}
```

Dấu chấm trong `value.enabled` biểu diễn truy cập lồng nhau: kiểm tra `enabled` nằm bên trong dictionary `value`. Kết quả chỉ có hai bản ghi mang `key: web` và `key: api`.

Lấy tên những dịch vụ đó:

```jinja2
{{ service_catalog
   | dict2items
   | selectattr('value.enabled', 'equalto', true)
   | map(attribute='key')
   | list }}
```

Kết quả `['web', 'api']`. Muốn lấy các cổng của chúng:

```jinja2
{{ service_catalog
   | dict2items
   | selectattr('value.enabled', 'equalto', true)
   | map(attribute='value.port')
   | list }}
```

Kết quả `[8080, 9000]`.

### Đổi tên key/value cho dễ hiểu

`dict2items` hỗ trợ `key_name` và `value_name`:

```jinja2
{{ service_catalog
   | dict2items(key_name='service', value_name='config') }}
```

Kết quả giờ là những phần tử có trường `service` và `config` thay cho `key` và `value`. Do tên trường thay đổi, chuỗi filter cũng phải đổi:

```jinja2
{{ service_catalog
   | dict2items(key_name='service', value_name='config')
   | selectattr('config.enabled', 'equalto', true)
   | map(attribute='service')
   | list }}
```

Kết quả vẫn là `['web', 'api']`. Cách đổi tên hữu ích khi biến có nhiều tầng và người đọc dễ nhầm giữa `item.value.port` với tên nghiệp vụ của cấu hình.

## 5. Dùng kết quả dict2items trong Ansible loop

Trong một task Ansible, có thể lặp trực tiếp qua danh sách do `dict2items` trả về:

```yaml
tasks:
  - name: In từng dịch vụ và cổng cấu hình
    ansible.builtin.debug:
      msg: "service={{ item.key }}, port={{ item.value.port }}"
    loop: "{{ service_catalog | dict2items }}"
    loop_control:
      label: "{{ item.key }}"
```

Đây là một đoạn `tasks:` cần đặt dưới play có biến `service_catalog`; ví dụ hoàn chỉnh nằm ở phần thực hành bên dưới. `loop_control.label` giúp đầu ra ngắn hơn, hiển thị tên dịch vụ thay vì toàn bộ cấu hình mỗi lần lặp.

Muốn lặp **chỉ những dịch vụ được bật**:

```yaml
tasks:
  - name: In dịch vụ đang hoạt động
    ansible.builtin.debug:
      msg: "{{ item.key }} lắng nghe trên cổng {{ item.value.port }}"
    loop: >-
      {{
        service_catalog
        | dict2items
        | selectattr('value.enabled', 'equalto', true)
        | list
      }}
    loop_control:
      label: "{{ item.key }}"
```

`loop` nhận list phần tử sau khi lọc. Hãy dùng module chuyên dụng như `template`, `service` hoặc `package` khi cần quản lý trạng thái máy thật; `debug` ở ví dụ này chỉ giúp quan sát dữ liệu.

### Chuyển trở lại dictionary bằng items2dict

Nếu bạn muốn dictionary chỉ chứa những dịch vụ được bật, hãy lọc rồi dùng filter ngược là `items2dict`:

```jinja2
{{ service_catalog
   | dict2items
   | selectattr('value.enabled', 'equalto', true)
   | list
   | items2dict }}
```

Kết quả:

```yaml
web:
  port: 8080
  enabled: true
api:
  port: 9000
  enabled: true
```

`items2dict` mặc định mong phần tử có trường `key` và `value`. Nếu trước đó bạn đổi tên bằng `key_name='service'`, `value_name='config'`, phải truyền lại tên tương ứng:

```jinja2
{{ service_catalog
   | dict2items(key_name='service', value_name='config')
   | selectattr('config.enabled', 'equalto', true)
   | list
   | items2dict(key_name='service', value_name='config') }}
```

Nếu một phần tử thiếu tên trường mong đợi, `items2dict` có thể báo lỗi `KeyError`. Khi nhiều phần tử có cùng key sau chuyển đổi, mapping không thể chứa hai key trùng nhau; cần phát hiện dữ liệu trùng trước khi dựng cấu hình để tránh mất giá trị.

## 6. Playbook thực hành hoàn chỉnh trên localhost

Ví dụ `filters-lab.yml` dưới đây tự chứa đầy đủ dữ liệu mẫu, chỉ dùng `debug` và `assert` để xem và xác minh kết quả. Không cần inventory mạng, tài khoản SSH hay quyền sudo.

```yaml
---
- name: Thực hành map, selectattr và dict2items
  hosts: localhost
  connection: ansible.builtin.local
  gather_facts: false

  vars:
    services:
      - name: api
        port: 8080
        enabled: true
      - name: worker
        port: 9090
        enabled: false
      - name: frontend
        port: 8081
        enabled: true

    service_catalog:
      web:
        port: 8080
        enabled: true
      api:
        port: 9000
        enabled: true
      old_worker:
        port: 9010
        enabled: false

  tasks:
    - name: Lấy tên tất cả dịch vụ trong list
      ansible.builtin.set_fact:
        all_names: "{{ services | map(attribute='name') | list }}"

    - name: Chọn tên các dịch vụ được bật
      ansible.builtin.set_fact:
        enabled_names: >-
          {{
            services
            | selectattr('enabled', 'equalto', true)
            | map(attribute='name')
            | list
          }}

    - name: Lấy tên các dịch vụ đang bật trong dictionary
      ansible.builtin.set_fact:
        enabled_catalog_names: >-
          {{
            service_catalog
            | dict2items
            | selectattr('value.enabled', 'equalto', true)
            | map(attribute='key')
            | list
          }}

    - name: Lọc dictionary để chỉ giữ dịch vụ được bật
      ansible.builtin.set_fact:
        enabled_catalog: >-
          {{
            service_catalog
            | dict2items
            | selectattr('value.enabled', 'equalto', true)
            | list
            | items2dict
          }}

    - name: Hiển thị kết quả
      ansible.builtin.debug:
        msg:
          - "All names: {{ all_names }}"
          - "Enabled names: {{ enabled_names }}"
          - "Enabled catalog names: {{ enabled_catalog_names }}"
          - "Filtered catalog: {{ enabled_catalog }}"

    - name: Kiểm tra chuỗi filter cho kết quả đúng
      ansible.builtin.assert:
        that:
          - all_names == ['api', 'worker', 'frontend']
          - enabled_names == ['api', 'frontend']
          - enabled_catalog_names == ['web', 'api']
          - enabled_catalog | length == 2
          - enabled_catalog['web']['port'] == 8080
          - "'old_worker' not in enabled_catalog"
        success_msg: Các phép biến đổi cho kết quả dự kiến

    - name: Duyệt dictionary bằng dict2items
      ansible.builtin.debug:
        msg: "{{ item.key }} -> {{ item.value.port }}"
      loop: "{{ service_catalog | dict2items }}"
      loop_control:
        label: "{{ item.key }}"
```

Chạy từ thư mục chứa tệp:

```bash
ansible-playbook --version
ansible-playbook filters-lab.yml --syntax-check
ansible-playbook filters-lab.yml
```

Khi chạy thành công, tác vụ `assert` xác nhận ba tên gốc là `api, worker, frontend`; danh sách được bật là `api, frontend`; và dictionary sau lọc chỉ còn `web`, `api`. Các tác vụ trên localhost chỉ tạo biến trong lượt chạy và hiển thị đầu ra, không cấu hình dịch vụ thực tế.

**Cách đọc kết quả:** quan sát từng biến `all_names`, `enabled_names`, `enabled_catalog_names` và `enabled_catalog`. Đừng đánh giá chỉ bằng việc playbook kết thúc thành công; hãy kiểm chứng cả kiểu dữ liệu lẫn các phần tử đã bị loại.

## 7. Viết chuỗi filter dễ đọc và dễ bảo trì

Khi chuỗi filter dài, đặt mỗi bước trên một dòng trong biểu thức Jinja2 hoặc ghi kết quả trung gian có tên rõ ràng.

Ví dụ chọn rồi sắp xếp tên:

```jinja2
{{ services
   | selectattr('enabled', 'equalto', true)
   | sort(attribute='name')
   | map(attribute='name')
   | list }}
```

Ở đây thứ tự thực hiện là lọc → sắp xếp bản ghi theo `name` → trích tên → tạo list. Nếu sort sau khi map, bạn đang sắp xếp chuỗi tên; có thể vẫn cho kết quả tương tự nhưng ý nghĩa đã thay đổi.

Bảng chọn cách viết:

| Mục tiêu | Chuỗi filter phù hợp |
| --- | --- |
| Lấy mọi tên từ list | `list_of_records | map(attribute='name') | list` |
| Chọn bản ghi enabled | `list_of_records | selectattr('enabled', 'equalto', true) | list` |
| Chọn tên của bản ghi enabled | `list_of_records | selectattr(...) | map(attribute='name') | list` |
| Duyệt dictionary qua loop | `config_dict | dict2items` |
| Chọn các key có value.enabled bằng true | `config_dict | dict2items | selectattr('value.enabled', 'equalto', true) | map(attribute='key') | list` |
| Lọc dictionary theo value.enabled | `config_dict | dict2items | selectattr('value.enabled', 'equalto', true) | list | items2dict` |

**Không giả định thứ tự của dictionary là giao kèo nghiệp vụ.** Các công cụ hiện đại thường giữ thứ tự chèn nhưng inventory được ghép từ nhiều nguồn hoặc dữ liệu API có thể cho thứ tự khác nhau. Nếu thứ tự kết quả ảnh hưởng file cấu hình, hãy sắp xếp rõ ràng bằng `sort` hoặc quy tắc cụ thể trước khi render template.

### Ưu tiên biểu thức thuần dữ liệu

Trong playbook, các filter của bài này tạo ra một giá trị mới để dùng; chúng không phải lệnh chỉnh sửa máy. Vì vậy, cùng nguồn dữ liệu và cùng điều kiện thường cho cùng kết quả, thuận lợi cho kiểm thử. Tránh gắn thao tác có tác dụng phụ vào quá trình dựng chuỗi hoặc dùng `shell` để xử lý dữ liệu YAML khi có thể giải quyết bằng các filter rõ ràng.

Khi chuỗi trở nên khó đọc, có thể:

1. Đặt biến trung gian như `enabled_services` trong `vars:` hoặc `set_fact:` nếu thật sự cần dùng nhiều lần.
2. Dùng `assert:` để ràng buộc dữ liệu đầu vào và đầu ra.
3. Tách template cấu hình phức tạp vào tệp `.j2` phù hợp thay vì nhồi nhiều phép biến đổi trong tham số module.
4. Đặt tên biến mô tả kiểu dữ liệu, ví dụ `service_catalog` (dictionary), `enabled_service_names` (list).

## 8. Kiểm tra đầu vào trước khi áp dụng lên hạ tầng

Các phép biến đổi phụ thuộc vào **kiểu dữ liệu thật**. Inventory động, nguồn API hoặc file `group_vars` có thể thay đổi schema; vì thế cần kiểm tra đầu vào, đặc biệt khi kết quả sẽ xác định host hoặc dịch vụ nào được thao tác.

Ví dụ với list các dịch vụ:

```yaml
- name: Mọi bản ghi phải khai báo name, port và enabled
  ansible.builtin.assert:
    that:
      - item is mapping
      - item.name is defined
      - item.port is defined
      - item.enabled is defined
      - item.enabled is boolean
    fail_msg: "Sai cấu trúc service: {{ item | to_nice_yaml }}"
  loop: "{{ services }}"
  loop_control:
    label: "{{ item.name | default('chưa có name') }}"
```

Đây là đoạn task phải đặt trong play có biến `services`. Sau khi kiểm tra schema, bạn mới có thể tự tin dùng `selectattr('enabled', 'equalto', true)` để lọc.

Với dictionary, có thể kiểm tra mọi value:

```yaml
- name: Mỗi dịch vụ trong catalog phải có port và enabled
  ansible.builtin.assert:
    that:
      - item.value is mapping
      - item.value.port is defined
      - item.value.enabled is defined
      - item.value.enabled is boolean
    fail_msg: "Catalog không hợp lệ tại {{ item.key }}"
  loop: "{{ service_catalog | dict2items }}"
  loop_control:
    label: "{{ item.key }}"
```

Để tránh một playbook cấu hình nhầm máy, hãy tách hai kiểm tra: **danh sách host từ inventory** (dùng `ansible-inventory --graph` hoặc `ansible-playbook --list-hosts`) và **dữ liệu lọc bằng Jinja2** (dùng `debug`, `assert`). Kết quả có thể đúng cú pháp nhưng vẫn sai nghiệp vụ nếu tags, môi trường hoặc tên host bị đặt nhầm.

### Dữ liệu thiếu, rỗng và kiểu boolean

| Dữ liệu đầu vào | Điều có thể xảy ra | Cách xử lý |
| --- | --- | --- |
| Phần tử thiếu `name` | `map(attribute='name')` cho giá trị undefined, lỗi khi dùng | Dùng `assert` hoặc giá trị `default` có chủ đích |
| Phần tử thiếu `enabled` | Kết quả lọc có thể không đúng hoặc khó đoán khi kiểm tra thuộc tính | Dùng `selectattr('enabled', 'defined')` hoặc validate schema |
| `enabled: "false"` (chuỗi) | Kiểm tra truthiness dễ coi là bật | Dùng boolean YAML `false`, kiểm tra kiểu |
| `service_catalog` là list | `dict2items` đòi dictionary nên sẽ báo lỗi | Kiểm tra bằng test `is mapping` hoặc bỏ `dict2items` |
| Cần giữ mapping sau lọc | `dict2items | selectattr(...)` vẫn là dãy item | Kết thúc bằng `items2dict` |
| Thiếu key/value khi dùng `items2dict` | Có thể gặp `KeyError` | Bảo đảm item có đúng tên trường, truyền `key_name`/`value_name` |

**Thông tin nhạy cảm:** không dùng `debug` để in dictionary có token, mật khẩu hoặc private key. Sử dụng Ansible Vault/secret manager theo chính sách và `no_log: true` cho các task xử lý bí mật khi phù hợp. `no_log` không mã hóa dữ liệu gốc và cũng không thay thế kiểm soát quyền truy cập.

## 9. Ứng dụng trong template và playbook quản lý cấu hình

Giả sử một ứng dụng cần cấu hình các dịch vụ được bật. Trong file template Jinja2 `templates/services.conf.j2` (minh họa), ta có thể viết:

```jinja2
# Generated by Ansible
{% for svc in services | selectattr('enabled', 'equalto', true) | sort(attribute='name') %}
service {{ svc.name }} port={{ svc.port }}
{% endfor %}
```

Với dữ liệu mẫu ban đầu, kết quả mong đợi sẽ có hai dòng dịch vụ, tương ứng `api` và `frontend`. Đây là format ví dụ; cấu hình thực tế phải theo cú pháp ứng dụng đang quản lý.

Khi triển khai tới máy Linux bằng module `ansible.builtin.template`:

```yaml
- name: Cập nhật cấu hình dịch vụ sau khi xác nhận dữ liệu
  ansible.builtin.template:
    src: templates/services.conf.j2
    dest: /etc/example/services.conf
    owner: root
    group: root
    mode: "0644"
  become: true
```

Đoạn này chỉ dùng trong playbook đã có inventory, quyền truy cập và tệp template tương ứng. Trước khi chạy lên hệ thống thật, xác minh scope máy, cú pháp cấu hình, quyền `become`, rồi xem `--check --diff` khi module hỗ trợ. Chế độ check/diff giúp quan sát thay đổi dự kiến nhưng không đảm bảo mọi module hoặc hiệu ứng bên ngoài đều mô phỏng hoàn toàn.

Cũng có thể lọc host theo nhãn từ dynamic inventory rồi sử dụng tên hoặc thuộc tính đó trong template. Tuy nhiên, **filter dữ liệu trong template không thay thế host pattern hoặc `--limit`**: host được Ansible chọn từ inventory trước, còn filter chỉ quyết định nội dung được tạo cho mỗi host. Đây là hai cơ chế kiểm soát phạm vi riêng biệt.

## 10. Xử lý lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| `'str object' has no attribute 'enabled'` hoặc lỗi thuộc tính | `map(attribute='name')` làm phần tử thành chuỗi trước khi `selectattr('enabled')` | Lọc bản ghi trước, trích tên sau |
| `dict2items requires a dictionary` | Đưa list hoặc chuỗi vào `dict2items` | Kiểm tra dữ liệu và dùng đúng loại đầu vào |
| `'dict object' has no attribute 'port'` | Một record thiếu key `port` hoặc truy cập sai độ sâu | In cấu trúc thử nghiệm không nhạy cảm, dùng `assert` hoặc `default` |
| Lọc `enabled` trả kết quả sai | Boolean bị lưu thành chuỗi hoặc điều kiện chỉ kiểm truthiness | Kiểm tra schema YAML và dùng `equalto, true` |
| `items2dict` báo `KeyError: key` | Phần tử list không có `key`/`value` mặc định | Truyền đúng `key_name` và `value_name` hoặc sửa schema |
| Đầu ra giống generator thay vì list | Thiếu `| list` sau `map`/`selectattr` khi cần hiện thực hóa dãy | Thêm `| list` trước khi lưu/đếm/hiển thị |
| Dictionary sau lọc chỉ còn item list | Chưa chuyển ngược bằng `items2dict` | Thêm `| items2dict` sau khi lọc đủ trường |
| Hai nguồn inventory cho kết quả thứ tự khác nhau | Thứ tự input từ API/nguồn biến không ổn định | Dùng `sort` trước khi tạo đầu ra yêu cầu thứ tự |
| Dữ liệu đúng nhưng playbook chạy nhầm host | Host pattern, group hoặc `--limit` khác với tập dữ liệu đang lọc | Chạy `--list-hosts`, đối chiếu inventory trước khi thay đổi |

Khi gặp lỗi, nên kiểm tra theo trình tự: **kiểu đầu vào → một bản ghi mẫu → filter đầu tiên → kết quả trung gian → filter tiếp theo → kiểu đầu ra**. Việc tách chuỗi filter thành các task `debug` nhỏ trong localhost thường giúp tìm ra bước sai nhanh hơn so với đọc một lỗi Jinja2 dài.

## 11. Bài tập tự kiểm tra

Sử dụng `filters-lab.yml` ở phần 6 và giải quyết các bài tập sau:

1. Lấy danh sách tên tất cả dịch vụ ở dạng chữ hoa. Kết quả mong đợi: `['API', 'WORKER', 'FRONTEND']`.
2. Lấy danh sách cổng của những dịch vụ có `enabled: true`. Kết quả: `[8080, 8081]`.
3. Với `service_catalog`, lấy danh sách tên dịch vụ **đang tắt**. Kết quả: `['old_worker']`.
4. Chuyển `service_catalog` bằng `dict2items(key_name='service', value_name='config')` rồi viết chuỗi filter để lọc theo `config.enabled`.
5. Tạo dictionary `enabled_catalog` từ catalog gốc bằng chuỗi `dict2items → selectattr → items2dict`; giải thích tại sao bản ghi `old_worker` không còn.
6. Thêm một phần tử vào `services` thiếu `enabled`; so sánh cách xử lý bằng `selectattr('enabled', 'defined')` với một task `assert`.
7. Tạo một template liệt kê tên và cổng của các dịch vụ được bật theo thứ tự tên. Giải thích cách kiểm tra kết quả trước khi dùng `template` để ghi file lên server.

**Tiêu chí hoàn thành:** bạn có thể xác định loại đầu vào của mỗi filter, dùng `map` để trích trường, dùng `selectattr` để chọn bản ghi, đổi dictionary qua `dict2items` và về lại bằng `items2dict`, viết được một chuỗi filter dễ đọc và kiểm tra dữ liệu bằng `assert` trước khi sử dụng trong tác vụ thay đổi cấu hình.

## Tài liệu tham khảo

- [Ansible — Using filters to manipulate data](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_filters.html): các phép biến đổi dữ liệu trong playbook và template.
- [Ansible — ansible.builtin.map](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/map_filter.html): áp dụng filter hoặc lấy thuộc tính của từng phần tử.
- [Ansible — ansible.builtin.selectattr](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/selectattr_filter.html): lọc dãy theo điều kiện trên thuộc tính.
- [Ansible — ansible.builtin.dict2items](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/dict2items_filter.html): đổi dictionary thành list chứa key/value.
- [Ansible — ansible.builtin.items2dict](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/items2dict_filter.html): dựng dictionary từ list key/value.
- [Jinja — Template Designer Documentation](https://jinja.palletsprojects.com/en/stable/templates/): cú pháp và hành vi của map, selectattr, sort, join, list.
