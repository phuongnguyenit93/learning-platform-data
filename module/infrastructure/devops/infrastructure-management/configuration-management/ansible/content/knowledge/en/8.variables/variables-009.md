# Quản lý giá trị mặc định, biến bắt buộc và dữ liệu chưa được định nghĩa trong Ansible

## 1. Vì sao cần phân biệt ba kiểu giá trị?

Trong Ansible, cùng một playbook hoặc role có thể chạy trên hàng chục máy qua inventory, kết nối SSH, module và template Jinja2. Các biến giúp tái sử dụng một cấu hình cho nhiều host, nhóm và môi trường. Tuy nhiên, việc sử dụng biến cũng dẫn đến ba câu hỏi phải trả lời rõ trước khi triển khai:

1. **Có giá trị mặc định hợp lý không?** Ví dụ ứng dụng lắng nghe cổng `8080` nếu không có cấu hình khác.
2. **Biến có bắt buộc phải được khai báo không?** Ví dụ tên miền production hoặc thông tin định danh của cơ sở dữ liệu không thể tự suy đoán.
3. **Nếu một biến chưa tồn tại, hệ thống phải làm gì?** Có thể chọn giá trị dự phòng, bỏ qua một tham số tùy chọn, không chạy tác vụ hoặc dừng với thông báo lỗi rõ ràng.

Đây là nội dung thuộc phần **Biến** của module Ansible. Việc xử lý đúng biến góp phần giữ cấu hình nhất quán khi tổ chức inventory, roles, collections và môi trường dev/staging/production. Với biến nhạy cảm, người vận hành còn phải kết hợp cơ chế như Ansible Vault hoặc secret manager, thay vì tạo ra một giá trị bí mật mặc định không an toàn.

Xét ví dụ:

~~~yaml
app_port: 8080
app_debug: false
app_domain: app.example.internal
~~~

`app_port` có thể có mặc định dùng chung; `app_debug` cần giữ giá trị `false` khi đã được chỉ định; còn `app_domain` trong production thường cần khai báo chính xác. Nếu lẫn lộn ba trường hợp này, playbook có thể chạy thành công nhưng tạo cấu hình sai mà người vận hành khó nhận ra.

## 2. Khái niệm cần nắm: undefined, null, rỗng và false

Jinja2/Ansible phân biệt **biến chưa được định nghĩa** với biến đã định nghĩa nhưng mang một giá trị cụ thể. Cần phân biệt ít nhất:

| Tình trạng | Ví dụ YAML/biểu thức | Ý nghĩa |
|---|---|---|
| Chưa được định nghĩa (*undefined*) | Không có khai báo `app_port` trong ngữ cảnh đang sử dụng | Không thể đọc giá trị hợp lệ nếu không xử lý |
| Đã định nghĩa với `null`/`None` | `app_port: null` | Tên biến tồn tại nhưng giá trị là null |
| Chuỗi rỗng | `app_domain: ""` | Giá trị tồn tại, độ dài chuỗi bằng 0 |
| Boolean false | `app_debug: false` | Cờ được đặt tường minh thành false |
| Số 0 | `retry_count: 0` | Một số hợp lệ; đôi khi mang nghĩa “không thử lại” |
| Danh sách rỗng | `allowed_ips: []` | Danh sách tồn tại nhưng không có phần tử |
| Dictionary rỗng | `labels: {}` | Mapping tồn tại nhưng không có khóa |

**Undefined không đồng nghĩa với false, null hay rỗng.** Đây là nguồn gốc của rất nhiều lỗi khi dùng bộ lọc `default`.

Ví dụ:

~~~yaml
vars:
  enabled: false
  retries: 0
  aliases: []
  description: ""
  optional_value: null
  # unknown_value hoàn toàn không được khai báo
~~~

`enabled`, `retries`, `aliases`, `description` và `optional_value` đều **đã được định nghĩa**. Chỉ có `unknown_value` là chưa được định nghĩa trong ví dụ. Giá trị tường minh có thể có ý nghĩa nghiệp vụ quan trọng và không nên bị tự động thay thế.

Lưu ý kiểu dữ liệu YAML: `enabled: false` là boolean; `enabled: "false"` là chuỗi. Khi dùng điều kiện, kiểm tra đúng **kiểu** và **ý nghĩa** của dữ liệu thay vì giả định chuỗi `"false"` sẽ ứng xử như boolean `false`. Trong ví dụ thực hành, người học nên khai báo số, boolean, danh sách và mapping bằng đúng kiểu.

## 3. Bộ lọc Jinja2 `default`: cung cấp giá trị dự phòng

### 3.1. Dùng mặc định khi biến chưa được định nghĩa

Cú pháp:

~~~jinja2
{{ variable_name | default(fallback_value) }}
~~~

Ví dụ trong task:

~~~yaml
- name: Hiển thị cổng ứng dụng
  ansible.builtin.debug:
    msg: "Cổng ứng dụng: {{ app_port | default(8080) }}"
~~~

Nếu `app_port` chưa được định nghĩa, `default(8080)` trả về `8080`. Nếu `app_port: 9090`, kết quả là `9090`.

Trong playbook có nhiều môi trường:

~~~yaml
---
- name: Minh họa mặc định cho ứng dụng
  hosts: web
  gather_facts: false
  tasks:
    - name: Hiển thị các lựa chọn
      ansible.builtin.debug:
        msg:
          - "Cổng: {{ app_port | default(8080) }}"
          - "Tên ứng dụng: {{ app_name | default('catalog') }}"
          - "Số lần thử lại: {{ retry_count | default(3) }}"
~~~

Kỹ thuật này hữu ích cho các lựa chọn **tùy chọn và có giá trị dự phòng hợp lệ**. Không nên dùng một domain hay thông tin xác thực giả làm mặc định nếu thiếu chúng phải khiến quá trình triển khai dừng.

### 3.2. Tham số thứ hai: thay cả giá trị “falsy”

`default(value)` thông thường chỉ thay thế biến **undefined**. Có thể bật tham số thứ hai để thay cả những giá trị có tính “falsy”:

~~~jinja2
{{ app_domain | default('app.example.internal', true) }}
~~~

Ở đây, nếu `app_domain` là chuỗi rỗng, kết quả sẽ chuyển sang tên miền dự phòng. Tuy nhiên, cách này cũng thay cả `false`, `0` hoặc danh sách rỗng khi chúng xuất hiện trong ngữ cảnh tương ứng.

| Giá trị của `retry_count` | `retry_count \| default(3)` | `retry_count \| default(3, true)` |
|---|---|---|
| Không được định nghĩa | `3` | `3` |
| `0` | `0` | `3` |
| `2` | `2` | `2` |
| `null` | `null` | `3` |

Nếu `retry_count: 0` nghĩa là “không thử lại”, dùng `default(3, true)` sẽ **thay đổi ý định của người cấu hình**. Tương tự, khi `feature_enabled: false` là chủ đích, `default(true, true)` có thể bật tính năng ngoài ý muốn.

**Quy tắc:** ưu tiên `default(value)` cho trường hợp *chưa được định nghĩa*. Chỉ dùng `default(value, true)` khi yêu cầu nghiệp vụ nêu rõ những giá trị rỗng/falsy cũng phải được xem như thiếu.

### 3.3. Khi null cần xử lý khác undefined

Giả sử:

~~~yaml
vars:
  app_port: null
~~~

Biểu thức `app_port | default(8080)` sẽ không tự biến `null` thành `8080` theo cách xử lý mặc định. Nếu null bị cấm, cách đúng thường là **báo lỗi rõ ràng** thay vì biến nó thành một giá trị khác âm thầm:

~~~yaml
- name: Kiểm tra app_port khi đã được khai báo
  ansible.builtin.assert:
    that:
      - app_port is defined
      - app_port is not none
    fail_msg: "app_port phải được khai báo với một giá trị khác null"
~~~

Đối với biến thật sự tùy chọn, có thể chọn hành vi bỏ qua tham số bằng `default(omit)` như mục 6. Tuy nhiên, nếu người vận hành cố tình đặt `null` thì cần quyết định cụ thể null có nghĩa là “không cấu hình” hay dữ liệu không hợp lệ.

## 4. Đặt mặc định đúng chỗ: role defaults, vars và inventory

### 4.1. Mặc định của role

Khi xây dựng role tái sử dụng, thường đặt các **giá trị cho phép ghi đè** trong `roles/<role_name>/defaults/main.yml`:

~~~text
roles/
  web_app/
    defaults/
      main.yml
    tasks/
      main.yml
    templates/
      app.conf.j2
~~~

Ví dụ nội dung `roles/web_app/defaults/main.yml`:

~~~yaml
---
web_app_port: 8080
web_app_user: www-data
web_app_debug: false
web_app_log_level: info
~~~

Các role defaults có mức ưu tiên thấp trong hệ thống variable precedence của Ansible, phù hợp để inventory hoặc biến ở cấp triển khai ghi đè theo môi trường. Ví dụ môi trường staging:

~~~yaml
# group_vars/staging.yml
web_app_port: 8081
web_app_log_level: debug
~~~

Và môi trường production:

~~~yaml
# group_vars/production.yml
web_app_port: 80
web_app_debug: false
~~~

Ví dụ yêu cầu inventory thực sự có các nhóm `staging` và `production` tương ứng, và người học cần xác minh biến được nạp từ đúng nguồn. Đặt role defaults giúp người sử dụng role có thể xem các lựa chọn hỗ trợ mà không phải suy đoán. Các tên biến có tiền tố `web_app_` cũng giảm nguy cơ va chạm với biến của role khác.

### 4.2. Biến tùy chỉnh và precedence

Khi một tên biến xuất hiện tại nhiều nơi, giá trị cuối cùng phụ thuộc **variable precedence**. Một số nguồn thông dụng:

| Nguồn | Mục đích thường gặp | Lưu ý |
|---|---|---|
| `roles/web_app/defaults/main.yml` | Giá trị dự phòng mà người dùng role có thể thay đổi | Thường ở mức ưu tiên thấp |
| `group_vars/...` | Cấu hình chung cho nhóm host | Các nhóm giao nhau cần được quản lý cẩn thận |
| `host_vars/...` | Giá trị riêng cho một host | Thường ghi đè giá trị được cung cấp qua group vars |
| `vars:` trong play, `vars_files`, role vars | Biến theo phạm vi play/role | Có thứ tự ưu tiên riêng, cần đối chiếu tài liệu cho tình huống cụ thể |
| `--extra-vars` / `-e` | Ghi đè ở thời điểm gọi Ansible | Có độ ưu tiên rất cao đối với biến |

Đây là bản mô tả **các nguồn**, không phải toàn bộ bảng thứ tự precedence của Ansible. Chẳng hạn `role vars` có mức ưu tiên khác `role defaults` và nhìn chung phù hợp với những giá trị không được thiết kế để dễ ghi đè. Ngoài ra, có nhiều trường hợp phụ thuộc vào phạm vi và thời điểm đánh giá biến.

Ví dụ chạy:

~~~bash
ansible-playbook -i inventory.ini deploy.yml \
  --limit web01.example.internal \
  -e 'web_app_port=9090'
~~~

Giá trị `9090` từ extra vars có thể ghi đè `8080` trong role defaults và giá trị trùng tên ở inventory. Vì thế cần ghi nhận các `-e` được sử dụng khi vận hành, đặc biệt với production.

**Không dùng `-e 'password=...'` để truyền bí mật nếu làm lộ nó trong shell history, log hoặc danh sách tiến trình.** Nên dùng cơ chế cung cấp bí mật được quản trị phù hợp, kết hợp Vault hoặc secret manager và giới hạn đầu ra.

### 4.3. Mặc định trong role và `default` trong template khác nhau thế nào?

Giả sử role đã khai báo `web_app_port: 8080` trong `defaults/main.yml`. Khi đọc `{{ web_app_port }}` trong template, Ansible đã có giá trị hợp lệ. Bộ lọc `default(8080)` không còn cần thiết chỉ để bù cho biến chưa khai báo.

Hai cơ chế có vai trò khác nhau:

- **Role defaults:** công bố các tùy chọn mặc định dùng chung, dễ tìm và dễ ghi đè.
- **Bộ lọc `default`:** xử lý một giá trị cụ thể tại **điểm sử dụng**, đặc biệt khi đầu vào thực sự tùy chọn.

Nếu mọi nơi trong template đều viết `| default(8080)`, người bảo trì sẽ khó tìm được nguồn giá trị chính và khó biết role kỳ vọng đầu vào nào. Với biến cần thiết, hãy yêu cầu đầu vào và xác minh rõ ràng.

## 5. Biến bắt buộc: `mandatory` và `assert`

### 5.1. Dùng bộ lọc `mandatory`

Khi một biến **phải được cung cấp** và không có mặc định hợp lý:

~~~jinja2
{{ deployment_domain | mandatory }}
~~~

Nếu `deployment_domain` chưa được định nghĩa, bộ lọc `mandatory` của Ansible gây lỗi thay vì cho phép dùng một giá trị dự phòng. Ví dụ một tác vụ dùng biến đó:

~~~yaml
- name: Hiển thị domain được chọn
  ansible.builtin.debug:
    msg: "Domain: {{ deployment_domain | mandatory }}"
~~~

Điểm cần nhớ: `mandatory` nhằm **bắt lỗi undefined**, không thay thế hoàn toàn việc kiểm tra chuỗi rỗng, null, kiểu dữ liệu hoặc giá trị hợp lệ. Một biến có thể “đã được định nghĩa” nhưng vẫn chứa giá trị sai yêu cầu.

Với các dữ liệu bí mật, không in giá trị trong `debug` như ví dụ domain ở trên. Hãy kiểm tra điều kiện tồn tại/định dạng mà không tiết lộ nội dung.

### 5.2. Dùng `ansible.builtin.assert` để kiểm tra điều kiện nghiệp vụ

Giả sử một ứng dụng production cần:

- `deployment_domain` phải là chuỗi không rỗng.
- `web_app_port` phải là một số nguyên trong phạm vi cổng hợp lệ.

Ví dụ playbook:

~~~yaml
---
- name: Xác minh đầu vào trước khi cấu hình
  hosts: web
  gather_facts: false
  tasks:
    - name: Bảo đảm các biến quan trọng đã được khai báo
      ansible.builtin.assert:
        that:
          - deployment_domain is defined
          - web_app_port is defined
        fail_msg: "Cần khai báo deployment_domain và web_app_port"

    - name: Xác minh domain có nội dung
      ansible.builtin.assert:
        that:
          - deployment_domain is string
          - deployment_domain | length > 0
        fail_msg: "deployment_domain phải là chuỗi không rỗng"

    - name: Xác minh cổng là số nguyên hợp lệ
      ansible.builtin.assert:
        that:
          - web_app_port is integer
          - web_app_port >= 1
          - web_app_port <= 65535
        fail_msg: "web_app_port phải là số nguyên từ 1 đến 65535"
~~~

Ví dụ dùng **biến YAML được khai báo đúng kiểu**, như `web_app_port: 8080`. Nếu đầu vào đến từ CLI `-e 'web_app_port=8080'` hoặc hệ thống bên ngoài, biến có thể được cung cấp dưới dạng chuỗi; lúc ấy cần quy định rõ cách ép kiểu và cách xử lý dữ liệu sai. Với Ansible, `-e '{"web_app_port": 8080}'` thường giúp giữ kiểu số trong extra vars dạng JSON.

Nhờ kiểm tra đầu vào sớm, playbook báo lỗi dễ hiểu trước khi chạy các task sửa package, file hoặc service. Về mặt vận hành, đây là một phần của quy trình kiểm tra thay đổi trước khi áp dụng diện rộng.

### 5.3. Kiểm tra biến bí mật mà không hiển thị giá trị

Giả sử ứng dụng yêu cầu `app_api_token` phải được cung cấp qua Vault hoặc secret manager:

~~~yaml
- name: Bảo đảm token đã được cung cấp
  ansible.builtin.assert:
    that:
      - app_api_token is defined
      - app_api_token is string
      - app_api_token | length > 0
    fail_msg: "Thiếu app_api_token hoặc giá trị không hợp lệ"
    quiet: true
  no_log: true
~~~

Ví dụ giả định token là chuỗi. `no_log: true` giúp hạn chế lộ dữ liệu trong output của task; nó không thay thế kiểm soát quyền, bảo vệ các nguồn biến hoặc xử lý log ở thành phần bên ngoài Ansible. Không tạo token mặc định như `changeme` cho môi trường thật và không dùng `default('placeholder')` khiến thiếu cấu hình bí mật bị che giấu.

## 6. `default(omit)`: bỏ qua tham số tùy chọn

Một số module có tham số **không bắt buộc**. Khi biến tương ứng chưa được khai báo, có thể để module tự xử lý giá trị mặc định bằng cách bỏ hẳn tham số:

~~~yaml
- name: Tạo tài khoản ứng dụng
  ansible.builtin.user:
    name: "{{ app_user | mandatory }}"
    state: present
    shell: "{{ app_shell | default(omit) }}"
  become: true
~~~

Nếu `app_shell` chưa được định nghĩa, biểu thức `default(omit)` báo Ansible **không truyền đối số `shell` vào module**. Khi đó module/hệ điều hành áp dụng hành vi tương ứng với việc bỏ qua tham số. Nếu `app_shell` có giá trị, module nhận giá trị đó.

Sự khác biệt:

| Cách viết | Khi `app_shell` chưa được định nghĩa |
|---|---|
| `app_shell \| default('/bin/bash')` | Truyền `/bin/bash` vào tham số `shell` |
| `app_shell \| default(omit)` | **Không truyền** tham số `shell` |
| `app_shell \| mandatory` | Dừng với lỗi do thiếu biến |

`omit` có ý nghĩa đặc biệt ở **tham số module**. Không nên dùng nó như một chuỗi hiển thị trong template cấu hình hoặc coi nó là một giá trị thông thường để ghi ra file.

Một bẫy nữa là kết hợp `omit` với các filter chạy sau, ví dụ `{{ app_shell | default(omit) | lower }}`. Filter tiếp theo có thể xử lý giá trị sentinel theo cách không mong muốn. Khi cần nhiều bước biến đổi, nên tách điều kiện hoặc dùng biểu thức với phương án fallback thích hợp thay vì áp filter tùy ý lên `omit`.

## 7. Dùng `is defined`, `is undefined` và `when`

Trong task có điều kiện, có thể kiểm tra biến tồn tại trước khi sử dụng:

~~~yaml
- name: Chỉ bật tính năng nếu đã yêu cầu
  ansible.builtin.debug:
    msg: "Đã bật chức năng báo cáo"
  when:
    - reporting_enabled is defined
    - reporting_enabled | bool
~~~

`when` dùng biểu thức điều kiện, **không cần** bọc toàn bộ bằng `{{ ... }}`. Trong ví dụ này, Ansible chỉ chạy task khi `reporting_enabled` được xác định và chuyển thành true.

Hai phép kiểm tra cơ bản:

~~~jinja2
variable_name is defined
variable_name is undefined
~~~

Ví dụ chỉ cấu hình URL khi biến được khai báo và không rỗng:

~~~yaml
- name: Hiển thị webhook khi có cấu hình
  ansible.builtin.debug:
    msg: "Webhook đã được cấu hình"
  when: webhook_url is defined and (webhook_url | length > 0)
~~~

Đây là ví dụ dùng chuỗi, không nên đưa trực tiếp URL nhạy cảm vào `debug`. Điều kiện có thể cần kiểm tra kiểu nếu dữ liệu được cấp từ nhiều nguồn.

### Một lỗi logic thường gặp

Sai ý định:

~~~yaml
- name: Lệnh kiểm tra tính năng
  ansible.builtin.debug:
    msg: "Đã cấu hình"
  when: feature_enabled is defined
~~~

Task vẫn chạy khi `feature_enabled: false` vì biến **có tồn tại**. Nếu mục tiêu là chỉ chạy khi bật tính năng, dùng:

~~~yaml
- name: Lệnh kiểm tra tính năng
  ansible.builtin.debug:
    msg: "Đã bật"
  when: feature_enabled | default(false) | bool
~~~

Ở đây, chưa khai báo thì xem như không bật; nếu đã khai báo boolean `false`, kết quả vẫn là không bật. Cần tránh các chuỗi không rõ kiểu để cơ chế ép boolean không gây bất ngờ.

### Undefined trong kết quả `register` và task bị bỏ qua

Sau một task có `register`, có thể có kết quả bị bỏ qua do `when`. Đừng suy luận “biến được định nghĩa” đồng nghĩa “tác vụ đã thật sự chạy thành công”:

~~~yaml
- name: Kiểm tra dịch vụ khi được yêu cầu
  ansible.builtin.command: systemctl is-active nginx
  register: nginx_probe
  changed_when: false
  when: run_nginx_probe | default(false) | bool

- name: Hiển thị kết quả khi đã chạy kiểm tra
  ansible.builtin.debug:
    msg: "Nginx: {{ nginx_probe.stdout }}"
  when:
    - nginx_probe is defined
    - nginx_probe is not skipped
    - nginx_probe is succeeded
~~~

Khi task bị skipped, `register` có thể chứa một đối tượng kết quả với `skipped: true` thay vì đầu ra `stdout` như khi lệnh chạy. Cần kiểm tra cả trạng thái `is skipped`/`is succeeded` và các trường thực sự có trong kết quả. Ví dụ này giả định host có systemd và lệnh `systemctl`; một host không có systemd cần cách kiểm tra dịch vụ khác.

## 8. Truy cập dữ liệu lồng nhau mà không làm hỏng template

Inventory hoặc vars có thể chứa dictionary:

~~~yaml
app_config:
  name: catalog
  http:
    port: 8080
    tls: false
~~~

Biểu thức `app_config.http.port` truy cập đến cổng nếu các cấp dữ liệu thực sự tồn tại. Nếu `app_config` hoặc `http` không có, việc truy cập sâu có thể tạo lỗi undefined tùy ngữ cảnh phiên bản và cấu hình template. Đừng dựa vào việc thêm một `default` ở cuối chuỗi mà không hiểu dữ liệu đầu vào.

Một cách an toàn với **dictionary tùy chọn** là chuẩn hóa các cấp trước khi dùng:

~~~yaml
- name: Chọn cổng từ cấu hình tùy chọn
  ansible.builtin.debug:
    msg: >-
      Cổng HTTP:
      {{
        ((app_config | default({})).get('http', {}) | default({}, true))
        .get('port', 8080)
      }}
~~~

Ví dụ trên **giả định** `app_config` và `http` (nếu tồn tại) đều là mappings/dictionaries. Nếu có người cấu hình `app_config: "invalid"` hoặc `http: 123`, thao tác `.get` vẫn không phù hợp. Đối với đầu vào quan trọng, ưu tiên kiểm tra cấu trúc bằng `assert` thay vì che mọi giá trị sai bằng mặc định.

Với YAML có nested structures phức tạp, có thể khai báo giá trị mặc định tập trung:

~~~yaml
app_config_defaults:
  http:
    port: 8080
    tls: false
~~~

Sau đó sử dụng filter `combine(recursive=True)` để hợp nhất với cấu hình override là dictionary nếu yêu cầu cho phép:

~~~yaml
- name: Kết hợp cấu hình mặc định và override
  ansible.builtin.set_fact:
    effective_config: >-
      {{
        app_config_defaults
        | combine(app_config_override | default({}), recursive=True)
      }}
~~~

`combine(recursive=True)` hợp nhất các dictionary lồng nhau. Nó **không phải bộ xác thực schema** và không kiểm tra tự động xem cổng HTTP có hợp lệ, TLS có đúng kiểu hay thông tin bắt buộc có mặt hay chưa. Nếu cần hợp nhất danh sách, còn phải hiểu chính sách kết hợp danh sách tương ứng với phiên bản/module, tránh giả định mọi list sẽ tự nối.

## 9. Trình tự thực tế: chọn mặc định, xác minh bắt buộc, thực thi

Giả sử nhóm triển khai một ứng dụng lên nhiều máy web. Họ muốn:

- `web_app_port` có mặc định hợp lý, có thể ghi đè cho mỗi môi trường.
- `web_app_debug` mặc định tắt và phải giữ `false` khi được đặt rõ.
- `deployment_domain` là biến bắt buộc.
- `app_shell` không bắt buộc; thiếu thì không đặt shell của tài khoản.

Có thể tổ chức đầu vào:

~~~yaml
# roles/web_app/defaults/main.yml
web_app_port: 8080
web_app_debug: false
~~~

~~~yaml
# group_vars/production.yml
web_app_port: 80
deployment_domain: shop.example.com
~~~

Playbook mẫu xác minh trước khi dùng:

~~~yaml
---
- name: Xác minh biến trước khi cấu hình
  hosts: web
  gather_facts: false
  roles:
    - web_app
  pre_tasks:
    - name: Yêu cầu tên miền được cấu hình
      ansible.builtin.assert:
        that:
          - deployment_domain is defined
          - deployment_domain is string
          - deployment_domain | length > 0
        fail_msg: "Thiếu deployment_domain hợp lệ"

    - name: Kiểm tra cổng hợp lệ
      ansible.builtin.assert:
        that:
          - web_app_port is integer
          - web_app_port >= 1
          - web_app_port <= 65535
        fail_msg: "web_app_port phải là số nguyên trong khoảng 1..65535"
~~~

Trong ví dụ, playbook cần role `web_app` thực sự tồn tại và inventory phải định nghĩa nhóm `web`; cấu hình thực tế của role nằm ngoài phạm vi ví dụ. Với cấu trúc playbook như trên, `pre_tasks` chạy trước các task của role (với các cấu hình thực thi thông thường), nên giúp phát hiện đầu vào thiếu trước khi role thay đổi hệ thống.

**Lưu ý quan trọng về nơi đặt giá trị mặc định:** Vì role defaults là biến thuộc role, Ansible nạp chúng theo cơ chế xử lý role. Trước khi áp dụng pattern này rộng rãi, cần bảo đảm biến mặc định của role có mặt trong ngữ cảnh các `pre_tasks` ở phiên bản/cách khai báo role đang dùng. Nếu muốn tách rời hoàn toàn khỏi thời điểm nạp role, có thể đưa bước kiểm tra đầu vào vào chính `tasks/main.yml` của role hoặc đặt giá trị mặc định ở nơi được tải rõ ràng trước bước kiểm tra.

Một quy trình kiểm tra trước chạy:

~~~bash
# Kiểm tra cấu trúc và cú pháp có thể đánh giá trước thực thi
ansible-playbook -i inventory.ini deploy.yml --syntax-check

# Xem host được chọn
ansible-playbook -i inventory.ini deploy.yml \
  --limit 'web01.example.internal' --list-hosts

# Ước lượng thay đổi, hiểu rằng check mode không mô phỏng mọi module
ansible-playbook -i inventory.ini deploy.yml \
  --limit 'web01.example.internal' --check --diff
~~~

`--syntax-check` không chứng minh mọi biến sẽ được định nghĩa tại runtime. `--check` không thay thế kiểm tra đầu vào; một số task có thể bị skipped hoặc không thể đánh giá chính xác trong chế độ này. Khi triển khai thật, kiểm tra đúng inventory, điều kiện đầu vào và hậu kiểm trạng thái ứng dụng sau khi playbook chạy.

## 10. Chẩn đoán lỗi về biến

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| `'variable_name' is undefined` | Đánh sai tên biến, không nạp group_vars/host_vars, thiếu `vars_files` hoặc không đúng phạm vi | Kiểm tra đúng tên, nguồn khai báo và host đang chạy; dùng `mandatory`/`assert` cho biến bắt buộc |
| Template xuất ra giá trị mặc định ngoài ý muốn | `default(value, true)` đã thay `false`, `0` hoặc chuỗi rỗng | Dùng `default(value)` khi chỉ muốn xử lý undefined |
| Điều kiện chạy dù cờ là false | Dùng `when: flag is defined` | Dùng `when: flag \| default(false) \| bool` nếu ý định là kiểm tra cờ bật |
| `default(omit)` không hoạt động như mong đợi | Áp filter tiếp theo lên sentinel `omit` hoặc dùng nó trong text | Chỉ dùng `omit` phù hợp với tham số module, tách bước biến đổi |
| Biến nested dictionary bị lỗi | Đường dẫn như `config.http.port` thiếu một cấp hoặc sai kiểu | Kiểm tra schema, dùng mapping defaults và `combine` khi phù hợp |
| Kiểu boolean/số không đúng | Biến được đưa vào dưới dạng chuỗi từ YAML/CLI/API | Chuẩn hóa kiểu, kiểm tra bằng `assert` và dùng định dạng extra vars có kiểu rõ |
| Role dùng giá trị không phải mong muốn | Biến trùng tên ở nguồn có precedence cao hơn | Kiểm tra host_vars, group_vars, role vars, extra vars và chính sách biến |
| Task sau register báo thiếu trường `stdout` | Task có thể bị skipped hoặc result không cùng schema | Kiểm tra `is defined`, `is skipped`, `is succeeded` và trường có sẵn |
| Secret hiện trong log | Debug biến nhạy cảm, in tham số/lệnh shell hoặc không kiểm soát output | Không in secret; dùng Vault/secret manager, `no_log` và quyền truy cập phù hợp |
| Check mode không thấy lỗi biến nhưng run thật lỗi | Task chỉ được đánh giá khi chạy thật hoặc bị skipped trong check mode | Đặt kiểm tra bắt buộc sớm bằng `assert`; thử trên phạm vi nhỏ và hậu kiểm |

Trong Ansible, `ansible-inventory -i inventory.ini --host web01.example.internal` có thể giúp quan sát biến inventory hiệu lực cho host, nhưng nó không mô tả toàn bộ biến được tạo trong thời điểm thực thi playbook. Đầu ra inventory có thể mang thông tin nhạy cảm; chỉ xem và chia sẻ trong phạm vi được phép.

## 11. Checklist trước khi dùng biến trong production

- [ ] **Phân loại rõ:** biến tùy chọn có mặc định hợp lệ, biến bắt buộc, biến bí mật, biến được tính từ runtime.
- [ ] **Khai báo mặc định một chỗ:** dùng role defaults hoặc nguồn cấu hình chung phù hợp; đặt tên có tiền tố để tránh trùng.
- [ ] **Giữ nguyên giá trị tường minh:** không dùng `default(..., true)` khi `false`, `0` hoặc danh sách rỗng là giá trị được phép.
- [ ] **Báo lỗi sớm:** dùng `mandatory` để bắt undefined và `assert` để kiểm tra loại dữ liệu/phạm vi/độ dài.
- [ ] **Bỏ qua tham số khi hợp lý:** dùng `default(omit)` cho tham số module thật sự tùy chọn.
- [ ] **Kiểm tra nguồn override:** biết nhóm, host, role và extra vars nào đang quyết định giá trị cuối cùng.
- [ ] **Không làm lộ bí mật:** tránh debug/echo secret và lựa chọn cơ chế lưu trữ, phân quyền, mã hóa phù hợp.
- [ ] **Kiểm tra đúng host:** chạy `--list-hosts`, đánh giá `--check --diff` có hiểu giới hạn, thử trước trên môi trường nhỏ.
- [ ] **Xác minh kết quả:** kiểm tra cấu hình được sinh ra và hành vi ứng dụng, không chỉ nhìn recap có `failed=0`.

## 12. Câu hỏi và bài tập thực hành

### Bài tập A — Xác định kết quả của `default`

Cho dữ liệu:

~~~yaml
vars:
  retries: 0
  enabled: false
  tags: []
  label: ""
  optional_endpoint: null
  # timeout chưa được khai báo
~~~

Hãy xác định kết quả:

1. `{{ retries | default(3) }}`
2. `{{ retries | default(3, true) }}`
3. `{{ enabled | default(true) }}`
4. `{{ label | default('unnamed', true) }}`
5. `{{ timeout | default(30) }}`
6. `{{ optional_endpoint | default('https://example.com') }}`

**Gợi ý:** lần lượt là `0`, `3`, `false`, `unnamed`, `30` và `null`. Câu 2 nhắc rằng số 0 có thể bị thay khi bật tham số thứ hai; câu 6 nhắc rằng null đã được định nghĩa.

### Bài tập B — Chọn cách xử lý biến

Đối với từng yêu cầu, chọn `default`, `mandatory`, `assert`, `default(omit)` hoặc `when`:

1. Ứng dụng có cổng mặc định 8080 nhưng mỗi môi trường được đổi.
2. Production bắt buộc khai báo tên miền khác chuỗi rỗng.
3. Tạo user: thiếu lựa chọn shell thì để module dùng hành vi mặc định của hệ thống.
4. Chỉ bật cấu hình debug khi cờ `debug_enabled` là true; không khai báo thì xem như false.
5. Danh sách IP được phép có thể rỗng; không được tự ý thay bằng một giá trị cho phép truy cập rộng.
6. Token ứng dụng được cung cấp từ Vault, phải tồn tại và không được hiển thị trong log.

**Gợi ý:** (1) role defaults/`default(8080)`; (2) `assert` kiểm tra `is defined`, kiểu chuỗi và độ dài; (3) `default(omit)`; (4) `when: debug_enabled | default(false) | bool`; (5) giữ nguyên danh sách rỗng, tránh `default(..., true)`; (6) kiểm tra bằng `assert`, dùng `no_log` và quản lý bí mật phù hợp.

### Bài tập C — Tìm lỗi trong playbook

Đoạn sau có nguy cơ ghi đè giá trị đã đặt tường minh:

~~~yaml
- name: In giá trị cấu hình
  ansible.builtin.debug:
    msg:
      - "Debug: {{ web_app_debug | default(true, true) }}"
      - "Retries: {{ retry_count | default(5, true) }}"
~~~

Nếu inventory có `web_app_debug: false` và `retry_count: 0`, hai giá trị sẽ biến thành `true` và `5` khi dựng thông báo. Sửa thành:

~~~yaml
- name: In giá trị cấu hình
  ansible.builtin.debug:
    msg:
      - "Debug: {{ web_app_debug | default(false) }}"
      - "Retries: {{ retry_count | default(5) }}"
~~~

Trong thực tế, nên ưu tiên kiểm tra kiểu và tính hợp lệ của các biến ở đầu play/role nếu chúng ảnh hưởng đến hệ thống. `debug` phù hợp với dữ liệu không nhạy cảm; không sử dụng để in token hoặc mật khẩu.

**Kết luận vận hành:** Giá trị mặc định giúp tái sử dụng cấu hình; `mandatory` và `assert` giúp thất bại sớm khi thiếu đầu vào quan trọng; `is defined`/`when` và `default(omit)` giúp xử lý dữ liệu tùy chọn rõ ràng. Điều cốt lõi là xác định ý nghĩa nghiệp vụ của **undefined**, **null**, **false**, **0** và **rỗng** trước khi viết biểu thức Jinja2, từ đó bảo đảm playbook cấu hình đúng host và đúng trạng thái mong muốn.
