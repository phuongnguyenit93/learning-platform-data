# Xử lý `undefined`, `default`, `mandatory` và `omit` trong Jinja2 của Ansible

Một playbook Ansible thường được dùng cho nhiều nhóm máy, môi trường và vai trò. Trong môi trường thử nghiệm, một số biến có thể không được cấu hình; trong production, một số biến lại bắt buộc phải có. Nếu mọi biến thiếu đều khiến playbook thất bại, việc tái sử dụng trở nên khó khăn. Nếu âm thầm thay thế tất cả bằng giá trị dự phòng, playbook có thể áp dụng cấu hình không đúng ý định.

Jinja2 và Ansible cung cấp bốn khái niệm cần phân biệt: **giá trị chưa được định nghĩa (`undefined`)**, bộ lọc **`default`** để sử dụng giá trị dự phòng, bộ lọc **`mandatory`** để yêu cầu khai báo biến và giá trị đặc biệt **`omit`** để không truyền một tham số tùy chọn cho module. Chọn đúng cơ chế giúp playbook, role và template rõ ràng, giảm lỗi khi tự động hóa nhiều máy và hạn chế việc truyền giá trị không hợp lệ cho module.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt biến `undefined`, giá trị `null`, chuỗi rỗng, `false` và số `0`.
- Kiểm tra biến bằng Jinja2 tests `is defined`, `is undefined` và `is none`.
- Dùng `default(value)` và `default(value, true)` đúng ngữ nghĩa.
- Dùng `mandatory` để báo lỗi khi biến bắt buộc chưa được cung cấp, đồng thời kiểm tra thêm tính hợp lệ của giá trị.
- Dùng `default(omit)` để bỏ tham số module không được khai báo, giữ nguyên những giá trị hợp lệ như `false` hoặc `0`.
- Vận dụng các cơ chế trên trong inventory, playbook, role, biến Jinja2 và một bài thực hành trên localhost.

## 1. Hiểu chính xác `undefined`: biến không có giá trị được định nghĩa

Giả sử một play có các biến:

```yaml
vars:
  app_name: "catalog"
  replicas: 0
  enabled: false
  description: ""
  service_owner: null
```

Nếu không có nguồn biến nào khai báo `deploy_region`, thì `deploy_region` là **undefined**. Trái lại, năm biến ở ví dụ đều **được định nghĩa**, dù có giá trị `0`, `false`, `""` hoặc `null`.

| Trạng thái | Ví dụ | `is defined` | `is none` | Ý nghĩa |
| --- | --- | --- | --- | --- |
| Undefined | `deploy_region` chưa xuất hiện ở nguồn biến nào | `false` | Không nên kiểm tra trực tiếp nếu chưa xác nhận tồn tại | Không có giá trị được định nghĩa. |
| Null | `service_owner: null` | `true` | `true` | Biến tồn tại nhưng mang giá trị null. |
| Chuỗi rỗng | `description: ""` | `true` | `false` | Biến tồn tại và là chuỗi có độ dài 0. |
| Boolean false | `enabled: false` | `true` | `false` | Biến tồn tại và chứa giá trị boolean `false`. |
| Số 0 | `replicas: 0` | `true` | `false` | Biến tồn tại và chứa số `0`. |
| Chuỗi bình thường | `app_name: "catalog"` | `true` | `false` | Biến tồn tại và có nội dung. |

Trong cấu hình Ansible thông thường, việc dùng một biến chưa định nghĩa trong biểu thức cần giá trị sẽ dẫn đến lỗi dựng template. Tuy nhiên, những phép kiểm tra như `is defined` hoặc bộ lọc `default` được thiết kế để xử lý chính tình huống này. Cách Ansible xử lý undefined còn chịu ảnh hưởng của thiết lập và phiên bản `ansible-core`; không nên dựa vào một cấu hình cho phép bỏ qua undefined để che lỗi logic.

### 1.1. Dùng tests trước khi đọc dữ liệu tùy chọn

```yaml
tasks:
  - name: Kiem tra bien co ton tai
    ansible.builtin.debug:
      msg:
        - "deploy_region duoc khai bao: {{ deploy_region is defined }}"
        - "service_owner la null: {{ service_owner is none }}"
        - "description rong: {{ description == '' }}"
```

`is defined` là test Jinja2 trả về boolean. Khi kiểm tra biến tùy chọn có thể là null, hãy dùng điều kiện kết hợp:

```yaml
- name: In owner neu da khai bao va khong null
  ansible.builtin.debug:
    msg: "Owner: {{ service_owner }}"
  when:
    - service_owner is defined
    - service_owner is not none
```

Trong `when`, biểu thức điều kiện được viết **không cần bọc toàn bộ bằng `{{ ... }}`**. Khi một biến chưa chắc tồn tại, tránh truy cập trực tiếp `variable.attribute` mà không có `default` hoặc kiểm tra phù hợp.

### 1.2. Undefined có thể xuất hiện ở nhiều cấp

```yaml
vars:
  application:
    name: catalog
    database:
      host: db.internal
```

`application` có tồn tại, nhưng `application.database.port` vẫn có thể undefined. Ngoài ra, `application.metrics` có thể chưa tồn tại, và bản thân `application` cũng có thể vắng mặt trong playbook khác.

Với Ansible hiện đại, có thể đặt `default` ở cuối chuỗi truy cập các thuộc tính chưa được định nghĩa:

```yaml
- name: Lay cong database neu chua co
  ansible.builtin.debug:
    msg: "{{ application.database.port | default(5432) }}"
```

Kết quả là `5432` nếu `port` chưa được khai báo. Tuy nhiên, nếu một cấp trung gian được gán **null hoặc kiểu không phù hợp**, cách truy cập lồng nhau có thể không hoạt động như mong muốn. Với dữ liệu từ API hoặc biến tùy chọn phức tạp, kiểm tra kiểu mapping và dùng biểu thức truy cập an toàn có thể dễ bảo trì hơn.

## 2. `default`: cung cấp giá trị thay thế cho biến undefined

Bộ lọc `default` trong Jinja2 nhận một giá trị dự phòng. Khi đầu vào undefined, nó trả về giá trị này; khi đầu vào đã được định nghĩa, nó giữ nguyên đầu vào.

```yaml
vars:
  app_name: "catalog"
  app_port: 8080
tasks:
  - name: Su dung gia tri mac dinh
    ansible.builtin.debug:
      msg:
        - "{{ app_name | default('unnamed-app') }}"
        - "{{ app_port | default(80) }}"
        - "{{ deploy_region | default('lab') }}"
```

Ở đây, `app_name` vẫn là `catalog`, `app_port` vẫn là `8080`, còn `deploy_region` lấy `lab` nếu chưa được định nghĩa. Một số kiểu dữ liệu có thể được chuyển thành chuỗi khi đưa vào trường `msg`; hãy phân biệt giá trị trong biến và cách hiển thị.

Trong Ansible, có thể viết tên ngắn `default` hoặc FQCN `ansible.builtin.default`. Ví dụ:

```yaml
msg: "{{ deploy_region | ansible.builtin.default('lab') }}"
```

Đối với các giá trị cấu hình mặc định dùng chung trong nhiều task của một role, có thể khai báo chúng ở **role defaults** rồi ghi đè khi cần; dùng `default` trực tiếp trong biểu thức phù hợp hơn với phương án dự phòng cục bộ.

### 2.1. `default(value)` giữ nguyên `false`, `0`, `""`, `null`

```yaml
vars:
  feature_enabled: false
  replica_count: 0
  suffix: ""
  selected_owner: null
tasks:
  - name: Kiem tra mac dinh thong thuong
    ansible.builtin.debug:
      msg:
        - "enabled={{ feature_enabled | default(true) }}"
        - "replicas={{ replica_count | default(3) }}"
        - "suffix={{ suffix | default('-default') }}"
        - "owner-is-none={{ (selected_owner | default('deploy')) is none }}"
```

Kết quả dự kiến: `feature_enabled` vẫn `false`, `replica_count` vẫn `0`, `suffix` vẫn rỗng và `selected_owner` vẫn null. **Giá trị null không phải undefined.** Đây là điểm khác biệt quan trọng khi truyền cấu hình máy chủ hoặc các cờ bật/tắt dịch vụ.

### 2.2. Đối số thứ hai `true`: thay cả các giá trị falsey

```jinja2
{{ suffix | default('-default', true) }}
{{ feature_enabled | default(true, true) }}
{{ replica_count | default(3, true) }}
```

Khi đối số thứ hai bằng `true`, `default` cũng thay các giá trị được coi là falsey, bao gồm `false`, `0`, chuỗi rỗng, null và những collection rỗng. Đây là hành vi **có chủ đích**, hữu ích khi chuỗi rỗng thực sự cần được xem như không có dữ liệu (ví dụ giá trị lấy từ một biến môi trường).

| Giá trị đầu vào | `default('X')` | `default('X', true)` |
| --- | --- | --- |
| Undefined | `'X'` | `'X'` |
| `null` | `null` | `'X'` |
| `""` | `""` | `'X'` |
| `false` | `false` | `'X'` |
| `0` | `0` | `'X'` |
| `[]` | `[]` | `'X'` |
| `'false'` (string không rỗng) | `'false'` | `'false'` |
| `'lab'` | `'lab'` | `'lab'` |

**Không dùng `default(..., true)` tràn lan.** Nếu `replica_count: 0` có nghĩa chủ động tắt toàn bộ replica hoặc `feature_enabled: false` có nghĩa vô hiệu hóa tính năng, cách thay thế falsey sẽ biến cấu hình hợp lệ thành giá trị khác.

Khi chỉ muốn thay **null nhưng vẫn giữ** `0` và `false`, dùng biểu thức tường minh:

```jinja2
{{ selected_owner if (selected_owner is defined and selected_owner is not none) else 'deploy' }}
```

Hoặc khi một dictionary chắc chắn tồn tại, có thể dùng phương thức `get` để xử lý khóa thiếu:

```jinja2
{{ application.get('port', 8080) }}
```

Lưu ý `dict.get('port', 8080)` trả về `null` nếu khóa `port` **có mặt với giá trị null**; giá trị dự phòng của `get` chỉ áp dụng khi khóa thiếu.

### 2.3. `default` không thay thế kiểm tra kiểu dữ liệu

Một số giá trị lấy từ `--extra-vars` dạng `key=value` là chuỗi:

```bash
ansible-playbook -i 'localhost,' demo.yml -e 'replica_count=0'
```

Nếu playbook dự kiến số nguyên, dùng kiểm tra kiểu hoặc chuyển kiểu ở nơi xử lý (ví dụ `replica_count | int` sau khi xác minh đầu vào). `default(3)` không tự biến chuỗi `"0"` thành số `0`. Ngược lại, truyền `-e '{"replica_count":0}'` cho phép biểu diễn đúng kiểu JSON trên các shell hỗ trợ cú pháp trích dẫn này.

## 3. `mandatory`: biến bắt buộc phải được khai báo

Trong một số workflow, thiếu cấu hình nên là **lỗi rõ ràng**. Chẳng hạn pipeline triển khai cần biết `deployment_region`; tự đoán một region mặc định có thể khiến playbook chọn nhầm môi trường.

```yaml
- name: Xac nhan region bat buoc
  ansible.builtin.debug:
    msg: "Region: {{ deployment_region | mandatory }}"
```

Nếu `deployment_region` undefined, bộ lọc `mandatory` gây lỗi dựng template. Nếu biến đã được định nghĩa, `mandatory` trả về **chính giá trị đó**.

Các phiên bản Ansible hiện hành cũng hỗ trợ thông báo lỗi tùy chỉnh:

```yaml
- name: Yeu cau chon region
  ansible.builtin.debug:
    msg: "{{ deployment_region | ansible.builtin.mandatory(msg='Can khai bao deployment_region truoc khi chay') }}"
```

Hãy dùng `mandatory` khi việc thiếu biến là một sai sót cấu hình cần được phát hiện sớm. Mặc định, Ansible đã thường báo lỗi cho những biến undefined được truy cập trực tiếp; `mandatory` còn thể hiện rõ **ý định bắt buộc** và giúp giữ kiểm tra này khi chính sách xử lý undefined của môi trường được điều chỉnh.

### 3.1. `mandatory` chỉ kiểm tra undefined, chưa bảo đảm hợp lệ

Điều đáng lưu ý: các khai báo sau vẫn được coi là **đã định nghĩa**:

```yaml
deployment_region: ""
optional_uid: 0
feature_enabled: false
service_owner: null
```

Nếu dùng `deployment_region | mandatory`, chuỗi rỗng vẫn được chấp nhận bởi riêng bộ lọc này; `service_owner: null` cũng không phải là biến undefined. Khi giá trị phải là chuỗi không rỗng, danh sách có phần tử hoặc số trong giới hạn nhất định, hãy thêm kiểm tra nghiệp vụ bằng `ansible.builtin.assert`:

```yaml
- name: Kiem tra region co gia tri hop le
  ansible.builtin.assert:
    that:
      - deployment_region is defined
      - deployment_region is string
      - deployment_region | length > 0
    fail_msg: "deployment_region phai la chuoi khong rong"
```

Khi `deployment_region` không tồn tại, nhóm điều kiện sẽ thất bại; để tránh báo lỗi từ điều kiện phía sau trong những playbook phức tạp, có thể chủ động kiểm tra `is defined` trước, hoặc viết điều kiện kết hợp có short-circuit phù hợp.

Đối với thông tin bí mật như token hoặc mật khẩu, có thể cần bắt buộc khai báo, nhưng không in giá trị ra `debug` hoặc thông báo lỗi. Quản lý chúng qua Ansible Vault hoặc nguồn secrets của tổ chức và dùng `no_log: true` tại những task có nguy cơ lộ thông tin.

### 3.2. `undef(hint=...)` cho cấu hình cố ý bắt buộc

Từ Ansible Core 2.12, hàm `undef()` cho phép biểu diễn một giá trị **cố ý chưa được định nghĩa**, kèm gợi ý trong thông báo lỗi khi việc sử dụng undefined bị cấu hình là lỗi:

```yaml
vars:
  deployment_region: "{{ undef(hint='Phai cung cap deployment_region cho moi truong nay') }}"
```

Đây là kỹ thuật có thể hữu ích khi thiết kế mặc định cho role và muốn yêu cầu nguồn có mức ưu tiên phù hợp cung cấp giá trị. Tuy nhiên, phạm vi và thứ tự ưu tiên biến Ansible rất quan trọng: một khai báo mới phải thực sự có đủ ưu tiên để thay giá trị undefined đó. **Không dùng `undef()` như một chuỗi văn bản** hoặc thay cho việc kiểm tra tính hợp lệ của dữ liệu.

## 4. `omit`: bỏ hẳn tham số module khi không có dữ liệu

Trong nhiều module Ansible, **không truyền một tham số** có thể mang nghĩa khác với việc truyền `null`, `false`, `0` hoặc chuỗi rỗng. Tham số bị bỏ qua thường cho phép module hoặc hệ thống áp dụng giá trị mặc định của riêng nó.

Ansible cung cấp biến đặc biệt `omit` để diễn đạt điều này. Cách dùng phổ biến nhất là **`default(omit)` trong một tham số module tùy chọn**.

```yaml
- name: Tao thu muc ung dung voi mode tuy chon
  ansible.builtin.file:
    path: /opt/example-app
    state: directory
    mode: "{{ directory_mode | default(omit) }}"
```

Nếu `directory_mode` chưa được định nghĩa, Ansible **không gửi tham số `mode`** cho module `file`. Module sẽ áp dụng quy tắc mặc định của nó và hệ thống đối với trường hợp tham số bị bỏ. Nếu khai báo `directory_mode: "0750"`, tham số `mode` được truyền với giá trị đó.

Ví dụ này có thể tạo thư mục hoặc thay đổi thuộc tính trên máy thật; chỉ dùng trong môi trường được phép triển khai. Không nên dựa vào cơ chế bỏ `mode` khi chính sách vận hành yêu cầu quyền file chính xác: khi đó, nên khai báo một giá trị rõ ràng.

### 4.1. `omit` khác `null` và `default` có giá trị cố định

| Biểu thức cho tham số `mode` | Nếu `directory_mode` undefined | Ý nghĩa |
| --- | --- | --- |
| `"{{ directory_mode | default('0755') }}"` | Truyền `mode='0755'` | Áp dụng giá trị dự phòng do playbook chọn. |
| `"{{ directory_mode | default(omit) }}"` | Không truyền `mode` | Để module quyết định theo quy tắc của nó. |
| `"{{ directory_mode | default(None) }}"` | Truyền giá trị null/None nếu được module chấp nhận | Khác với bỏ tham số; có thể gây lỗi hoặc được module hiểu theo cách riêng. |
| `mode: null` | Truyền null theo khai báo | Không phải cách diễn đạt chung cho “bỏ tham số”. |

Hệ quả thực tế: nếu một tham số module có giá trị mặc định theo module hoặc thiết bị, `omit` có thể giữ hành vi mặc định đó. Ngược lại, `default('value')` áp một lựa chọn ngay tại playbook, kể cả khi module có thể đã chọn giá trị khác.

### 4.2. Khi `false`, `0` và chuỗi rỗng là giá trị hợp lệ

```yaml
- name: Chay module voi tham so boolean tuy chon
  ansible.builtin.copy:
    src: files/app.conf
    dest: /etc/example-app/app.conf
    force: "{{ overwrite_enabled | default(omit) }}"
```

Nếu `overwrite_enabled: false`, `default(omit)` **giữ nguyên `false`**, nên module nhận tùy chọn `force: false`. Nếu thay bằng `default(omit, true)`, nó sẽ xem `false` là falsey và bỏ tham số, có thể khiến module sử dụng giá trị mặc định khác ý định.

Ví dụ `copy` có thể thay đổi máy đích và yêu cầu tệp `files/app.conf`; nó minh họa ngữ nghĩa truyền tham số, không phải tác vụ để chạy trong bài lab không thay đổi hệ thống.

### 4.3. Muốn bỏ tham số khi biến bằng `null`

`default(omit)` chỉ bỏ tham số khi đầu vào undefined. Nếu biến được định nghĩa bằng `null`, nó **không tự biến thành `omit`**. Với cấu hình cho phép null mang nghĩa “không cấu hình”, dùng một điều kiện tường minh:

```yaml
- name: Tao thu muc voi mode tuy chon hoac null
  ansible.builtin.file:
    path: /opt/example-app
    state: directory
    mode: "{{ directory_mode if (directory_mode is defined and directory_mode is not none) else omit }}"
```

Cách này giữ nguyên giá trị hợp lệ như `"0750"` và không dùng quy tắc falsey rộng. Nếu tham số cần một chuỗi quyền file nhất định, nên kiểm tra hợp lệ trước khi sử dụng; một `0` hay `false` không phải giá trị phù hợp với mọi module.

### 4.4. Tránh nối thêm bộ lọc không phù hợp sau `omit`

Mẫu dễ gây lỗi:

```jinja2
{{ raw_uid | default(omit) | int }}
```

Khi `raw_uid` undefined, `omit` là giá trị đặc biệt của Ansible, không phải số nguyên bình thường để đem đi ép kiểu. Tùy chuỗi filter, giá trị này có thể bị chuyển đổi không mong muốn hoặc làm nhiệm vụ thất bại.

Thay vì ép kiểu sau `omit`, nên **chỉ chuyển đổi khi biến thật sự tồn tại**:

```jinja2
{{ (raw_uid | int) if (raw_uid is defined and raw_uid is not none) else omit }}
```

Nếu `raw_uid=0` là số UID hợp lệ, biểu thức vẫn giữ `0`. Khi dữ liệu đầu vào có thể là chuỗi không hợp lệ, cần kiểm tra định dạng hoặc kiểu trước khi ép sang số để tránh chuyển đổi sai.

Tài liệu Ansible cũng đề cập mẫu `default(None) | some_filter or omit` trong **một số** chuỗi lọc, nhưng kết quả phụ thuộc vào filter cụ thể và cách nó xử lý null hoặc giá trị falsey. Không mặc định coi đây là quy tắc chung: một số filter trả về `0`, `false` hoặc `""` hợp lệ có thể bị `or omit` bỏ đi. Biểu thức `if ... else omit` thường dễ kiểm tra hơn.

### 4.5. Phạm vi hoạt động của `omit`

`omit` được Ansible xử lý đặc biệt khi xây dựng **đối số cho module/action**. Nó không phải là lệnh Jinja2 chung có thể tự xóa một dòng trong mọi tài liệu.

Ví dụ, đặt `{{ something | default(omit) }}` vào nội dung một file template không có nghĩa Jinja2 sẽ tự loại bỏ dòng đó. Muốn bỏ một dòng trong template, dùng `{% if something is defined %}...{% endif %}` hoặc xây dựng nội dung thích hợp. Cũng không nên in `omit` ra `debug` để kiểm chứng; giá trị có thể hiển thị dưới dạng marker nội bộ không có ý nghĩa vận hành.

## 5. Chọn `default`, `mandatory` hay `omit` trong tình huống thật

Ba cơ chế giải quyết những quyết định khác nhau:

| Tình huống | Cách viết đề xuất | Lý do |
| --- | --- | --- |
| Tên môi trường được phép mặc định `lab` | `environment | default('lab')` | Dùng giá trị do playbook lựa chọn khi thiếu. |
| Số bản sao hợp lệ có thể bằng `0` | `replicas | default(1)` | Không ghi đè `0` hợp lệ. |
| Chuỗi môi trường rỗng phải thay bằng `lab` | `environment | default('lab', true)` | Cố ý xem chuỗi rỗng/falsey là thiếu. |
| Tên vùng triển khai không được phép suy đoán | `deployment_region | mandatory` | Báo lỗi khi chưa khai báo. |
| Vùng phải là chuỗi không rỗng, thuộc danh sách cho phép | `mandatory` kết hợp `assert` | Kiểm tra cả sự hiện diện và giá trị. |
| Module chấp nhận tham số `owner` tùy chọn | `owner: "{{ selected_owner | default(omit) }}"` | Không gửi tham số khi không được khai báo. |
| `selected_owner: null` nghĩa là bỏ tham số | `selected_owner if ... else omit` | Tách rõ null với undefined. |
| Muốn ẩn dòng tùy chọn trong template cấu hình | `{% if ... %}` | `omit` không tự xóa nội dung template. |

Một cách thiết kế role rõ ràng là khai báo **giá trị mặc định ổn định** trong `defaults/main.yml`; dùng `mandatory` cho những biến ảnh hưởng đến việc chọn môi trường hoặc danh tính triển khai; dùng `omit` với tham số thực sự tùy chọn của từng module. Trường hợp một biến có nhiều nguồn (inventory, `group_vars`, `host_vars`, `vars`, `-e`), cần xét thứ tự ưu tiên vì một biến có thể đã được định nghĩa bởi nguồn khác dù bạn không thấy nó trong play hiện tại.

### 5.1. Đừng dùng giá trị dự phòng để che sai sót cấu hình

Ví dụ một playbook dùng `inventory_region | default('ap-southeast-1')` để truy vấn inventory động. Nếu một pipeline production quên khai báo region, playbook vẫn có thể chạy với region mặc định và nhắm sai máy. Trong trường hợp này, `mandatory` hoặc một bước `assert` có thể phù hợp hơn.

Ngược lại, một tham số hiển thị log hoặc tên tác vụ mang tính mô tả có thể dùng `default` mà không phát sinh rủi ro phạm vi. Điều quan trọng là **giá trị thiếu có được phép thay thế hay không**; nếu có, cần quyết định thay bằng một giá trị cụ thể hay để module tự lựa chọn.

### 5.2. Tối thiểu hóa thông tin nhạy cảm trong thông báo lỗi

```yaml
- name: Xac minh da cung cap token
  ansible.builtin.assert:
    that:
      - app_api_token is defined
      - app_api_token is not none
    fail_msg: "Chua cau hinh app_api_token cho moi truong nay"
  no_log: true
```

Đây là minh họa kiểm tra **sự hiện diện**; để xác minh token không rỗng hoặc đúng định dạng, cần bổ sung kiểm tra phù hợp với nguồn dữ liệu. Không ghi token thật vào YAML, CLI `-e token=...`, `debug` hoặc thông báo lỗi. Sử dụng Ansible Vault hoặc hệ thống cấp phát secrets được cho phép và cân nhắc `no_log` khi xử lý dữ liệu nhạy cảm.

## 6. Thực hành trên localhost: quan sát undefined và giá trị dự phòng

Phòng lab sau chỉ dùng `debug`, `assert` và lệnh kiểm tra danh tính `id -un`. Nó chạy trên **máy điều khiển Linux/macOS hoặc môi trường POSIX** có `ansible-core`; không yêu cầu SSH đến máy khác và không cố ý thay đổi cấu hình máy. Ví dụ vẫn cần môi trường Python và lệnh `id` hoạt động.

### Bước 1 — Tạo một playbook tự chứa

```bash
mkdir -p ~/ansible-undefined-lab
cd ~/ansible-undefined-lab

cat > undefined-lab.yml <<'EOF'
---
- name: Quan sat undefined default mandatory va omit
  hosts: localhost
  connection: local
  gather_facts: false
  vars:
    app_name: "catalog"
    replicas: 0
    feature_enabled: false
    description: ""
    optional_owner: null
    deployment_region: "lab"
  tasks:
    - name: Quan sat default thong thuong
      ansible.builtin.debug:
        msg:
          - "name={{ app_name | default('no-name') }}"
          - "missing={{ missing_label | default('fallback') }}"
          - "replicas={{ replicas | default(3) }}"
          - "enabled={{ feature_enabled | default(true) }}"
          - "description={{ description | default('fallback') }}"

    - name: Quan sat thay the gia tri falsey
      ansible.builtin.debug:
        msg:
          - "replicas-falsey={{ replicas | default(3, true) }}"
          - "enabled-falsey={{ feature_enabled | default(true, true) }}"
          - "description-falsey={{ description | default('fallback', true) }}"

    - name: Kiem tra khac biet undefined va null
      ansible.builtin.assert:
        that:
          - missing_label is undefined
          - optional_owner is defined
          - optional_owner is none
          - replicas == 0
          - feature_enabled is sameas false
          - (description | default('fallback')) == ''
          - (description | default('fallback', true)) == 'fallback'

    - name: Kiem tra bien region bat buoc
      ansible.builtin.debug:
        msg: "Region={{ deployment_region | mandatory }}"

    - name: Chay lenh chi doc voi thu muc lam viec tuy chon
      ansible.builtin.command:
        argv:
          - id
          - -un
        chdir: "{{ optional_workdir | default(omit) }}"
      register: current_account
      changed_when: false

    - name: Hien thi danh tinh thuc thi
      ansible.builtin.debug:
        msg: "Run as={{ current_account.stdout }}"
EOF
```

`optional_workdir` **không được khai báo** trong file này. Do `chdir: "{{ optional_workdir | default(omit) }}"`, Ansible bỏ tham số `chdir` khi gọi module `command`; lệnh `id -un` vẫn được thực thi. `changed_when: false` phù hợp vì lệnh chỉ đọc danh tính.

### Bước 2 — Kiểm tra cú pháp rồi chạy

```bash
ansible-playbook -i 'localhost,' undefined-lab.yml --syntax-check
ansible-playbook -i 'localhost,' undefined-lab.yml
```

Với ví dụ nguyên trạng, kết quả mong đợi:

- Biến `missing_label` được hiển thị bằng giá trị dự phòng `fallback`.
- `replicas | default(3)` giữ `0`, còn `default(3, true)` trả về `3`.
- `feature_enabled | default(true)` giữ `false`, còn `default(true, true)` trả về `true`.
- `description | default('fallback')` vẫn là chuỗi rỗng, còn đối số thứ hai `true` khiến nó thành `fallback`.
- Các điều kiện `assert` thành công và `deployment_region | mandatory` trả về `lab`.
- Task `command` thực thi mà không cần giá trị `optional_workdir`; trong `PLAY RECAP`, task này không báo `changed` vì đã có `changed_when: false`.

### Bước 3 — Thử cung cấp tham số module tùy chọn

```bash
ansible-playbook -i 'localhost,' undefined-lab.yml -e 'optional_workdir=/tmp'
```

Lần này `optional_workdir` đã được định nghĩa, nên module nhận `chdir: /tmp`. Trên hệ thống POSIX phù hợp, lệnh `id -un` vẫn chạy thành công. Phép thử này minh họa sự khác nhau giữa **bỏ tham số `chdir`** và **truyền một thư mục cụ thể**.

### Bước 4 — Quan sát `mandatory` khi thiếu biến

Trong file lab, tạm xóa dòng `deployment_region: "lab"` rồi chạy lại:

```bash
ansible-playbook -i 'localhost,' undefined-lab.yml
```

Task `Kiem tra bien region bat buoc` dự kiến thất bại vì `deployment_region` undefined; đây là thất bại có chủ đích. Thêm lại dòng `deployment_region: "lab"` để khôi phục bài lab. Nếu biến cùng tên được cung cấp từ nguồn khác có ưu tiên phù hợp, chẳng hạn `-e 'deployment_region=staging'`, `mandatory` sẽ xem biến là đã định nghĩa và không báo lỗi.

### Bước 5 — So sánh null với undefined

Thử đổi `optional_owner: null` thành một chuỗi, ví dụ `optional_owner: "deploy"`, và quan sát điều kiện `optional_owner is none` thất bại. Sau đó xóa hoàn toàn khóa `optional_owner`; `optional_owner is defined` sẽ thất bại. Khôi phục giá trị null sau khi thực hành.

**Không dùng task `debug` để in dữ liệu bí mật thật** hoặc dùng `default(omit)` trên một chuỗi thông báo để suy luận module có nhận tham số hay không; hai thao tác đó không kiểm chứng đúng ngữ nghĩa của `omit`.

## 7. Xử lý lỗi thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| `'variable' is undefined` | Biến chưa được khai báo hoặc sai tên, sai phạm vi. | Xem nguồn inventory/vars, dùng `is defined`; chọn `default` nếu thật sự có thể thay thế. |
| `default(...)` không thay giá trị `null` | Null là giá trị đã được định nghĩa. | Kiểm tra `is none` hoặc cân nhắc đối số thứ hai `true` nếu mọi falsey đều cần thay thế. |
| `replicas: 0` bị đổi thành `3` | Dùng `default(3, true)` trong khi `0` hợp lệ. | Dùng `default(3)` hoặc điều kiện chỉ xử lý trường hợp cụ thể. |
| `feature_enabled: false` bị thay thành `true` | Dùng mặc định cho falsey. | Không dùng `default(true, true)` khi `false` là lựa chọn hợp lệ. |
| `mandatory` không báo lỗi khi biến là `""` hoặc `null` | Bộ lọc kiểm tra undefined, không kiểm tra chuỗi không rỗng hay schema. | Dùng `assert` xác minh giá trị hợp lệ. |
| Tham số module vẫn nhận `null` thay vì bị bỏ | Biến đã được định nghĩa bằng `null`, `default(omit)` không kích hoạt. | Dùng biểu thức có kiểm tra `is none` rồi trả về `omit` khi phù hợp. |
| Tham số `false` hoặc `0` bị bỏ | Sử dụng `default(omit, true)` hoặc `or omit` thiếu kiểm soát. | Giữ `default(omit)`; dùng điều kiện `is defined` rõ ràng. |
| Lỗi khi thêm `| int` sau `default(omit)` | Giá trị đặc biệt `omit` bị chuyển đổi như dữ liệu thông thường. | Chuyển kiểu chỉ khi biến tồn tại, rồi dùng `else omit`. |
| `omit` xuất hiện trong nội dung template thay vì mất dòng | `omit` chỉ có ý nghĩa đặc biệt trong xây dựng tham số module. | Dùng khối `{% if ... %}` trong template để quyết định có sinh dòng hay không. |
| Biến nested thiếu khóa `port` | Dictionary hoặc một cấp trung gian chưa có giá trị. | Dùng `default`, kiểm tra `is mapping` hoặc truy cập có dự phòng phù hợp. |
| Kết quả khác nhau giữa staging và production | Biến được khai báo từ nhiều nguồn và có mức ưu tiên khác nhau. | Kiểm tra inventory, group/host vars, role defaults, `-e` và giá trị hiệu lực. |

Khi chẩn đoán, hãy đi từ **biến có được định nghĩa không → giá trị có null/falsey không → module có yêu cầu tham số không → giá trị cần thay thế hay cần bỏ đi**. Cách này giúp tránh đưa một `default` rộng vào playbook khiến dữ liệu hợp lệ bị thay thế.

## 8. Câu hỏi tự kiểm tra

1. Vì sao `missing_value` chưa được khai báo khác `missing_value: null`?
2. `replicas: 0` sẽ ra sao khi dùng `replicas | default(3)` và `replicas | default(3, true)`?
3. Khi một biến `enabled: false` được dùng làm cờ module, vì sao phải thận trọng với `default(omit, true)`?
4. `mandatory` có từ chối `deployment_region: ""` hay không? Nếu không thì cần thêm gì?
5. `owner: "{{ owner_name | default('root') }}"` và `owner: "{{ owner_name | default(omit) }}"` khác nhau thế nào khi `owner_name` undefined?
6. Nếu `owner_name: null`, `default(omit)` có bỏ tham số `owner` không?
7. Vì sao không nên viết `raw_uid | default(omit) | int`?
8. Nếu muốn dòng cấu hình không được xuất hiện trong một file `.j2`, nên dùng `omit` hay khối `if` của Jinja2?
9. Trường hợp nào dùng role defaults thuận tiện hơn việc lặp `default` trong nhiều task?

**Gợi ý:** (1) Undefined không có giá trị được định nghĩa, null là giá trị có khai báo; (2) giữ `0` và thay bằng `3`; (3) `false` có thể là cấu hình hợp lệ; (4) không, cần kiểm tra chuỗi không rỗng bằng `assert`; (5) truyền `root` so với không truyền `owner`; (6) không; (7) không được ép kiểu một marker `omit`; (8) dùng `{% if ... %}`; (9) khi một mặc định được dùng xuyên suốt role và cần được ghi đè rõ ràng.

## Tài liệu tham khảo

- [Ansible — Using filters to manipulate data: handling undefined variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_filters.html)
- [Ansible — `ansible.builtin.default` filter](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/default_filter.html)
- [Ansible — `ansible.builtin.mandatory` filter](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/mandatory_filter.html)
- [Ansible — The `undef()` function](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_templating_undef.html)
- [Ansible — Templating (Jinja2)](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_templating.html)
- [Ansible — Conditionals](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_conditionals.html)
