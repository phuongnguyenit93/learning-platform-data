# Kết hợp dữ liệu bằng `combine` và xử lý cấu trúc lồng nhau trong Ansible

Khi quản lý nhiều máy bằng Ansible, một cấu hình hiếm khi chỉ đến từ một nguồn. Có thể có **giá trị mặc định của ứng dụng**, **giá trị riêng cho môi trường staging/production** và **ngoại lệ dành cho một host**. Những giá trị này thường là dictionary YAML chứa các dictionary và list lồng nhau. Nếu ghi đè toàn bộ một dictionary chỉ để thay một trường nhỏ, bạn có thể vô tình làm mất cấu hình mặc định đang cần.

Filter **`ansible.builtin.combine`** giúp kết hợp nhiều dictionary thành một dictionary kết quả, với quy tắc rõ ràng về **giá trị nào thắng khi trùng khóa**, **có hợp nhất dictionary con hay không** và **danh sách được xử lý thế nào**. Filter này được Ansible cung cấp trong môi trường biểu thức Jinja2; nó không phải filter mặc định có sẵn trong mọi chương trình sử dụng Jinja2 thuần.

Bài học thuộc chương **Jinja2** của lộ trình làm chủ Ansible. Bạn sẽ học cách kết hợp dữ liệu theo lớp, xử lý dictionary lồng nhau và danh sách, sử dụng kết quả trong playbook/template, tránh xung đột với cơ chế ưu tiên biến của Ansible và kiểm chứng thay đổi trước khi triển khai cấu hình lên nhiều máy.

## 1. Bài toán thực tế: cấu hình mặc định và phần ghi đè

Giả sử một ứng dụng có cấu hình chuẩn:

```yaml
app_defaults:
  name: catalog-api
  web:
    host: 127.0.0.1
    port: 8080
    tls:
      enabled: false
      cert_path: /etc/catalog/tls.crt
  logging:
    level: info
    format: json
```

Trên môi trường production, bạn chỉ cần đổi cổng và bật TLS:

```yaml
prod_overrides:
  web:
    port: 8443
    tls:
      enabled: true
  logging:
    level: warning
```

Bạn muốn nhận được cấu hình cuối:

```yaml
name: catalog-api
web:
  host: 127.0.0.1
  port: 8443
  tls:
    enabled: true
    cert_path: /etc/catalog/tls.crt
logging:
  level: warning
  format: json
```

Phần ghi đè chỉ định **những trường thay đổi**. Những trường còn lại vẫn được giữ từ mặc định. Đây là nhu cầu **hợp nhất sâu** (*deep/recursive merge*). Nếu chỉ dùng phép ghi đè dictionary nông, nội dung con như `web.host` và `web.tls.cert_path` có thể mất đi.

Hãy xem `combine` như một thao tác tạo **dictionary kết quả** từ những lớp đầu vào theo thứ tự được chỉ rõ:

```text
Mặc định (app_defaults)
        │
        ▼
Ghi đè môi trường (prod_overrides)
        │
        ▼
Ghi đè host (nếu có)
        │
        ▼
Cấu hình hiệu lực (app_effective)
        │
        ▼
Template Jinja2 / module / role
```

Khi áp dụng lên máy thật, **chỉ cấu hình hiệu lực** mới được dùng làm đầu vào để render template hoặc gọi module. Từ đó playbook mới bảo đảm trạng thái mong muốn trên hệ thống.

## 2. Cú pháp và quy tắc ưu tiên của `combine`

Cú pháp cơ bản:

```jinja2
{{ dictionary_trai | combine(dictionary_phai) }}
```

Khi hai dictionary cùng chứa một khóa ở cùng mức, **giá trị phía bên phải thắng** (mặc định). Những khóa chỉ có ở một phía được giữ lại.

Ví dụ:

```yaml
left:
  color: blue
  retries: 2

right:
  retries: 5
  enabled: true
```

Biểu thức:

```jinja2
{{ left | combine(right) }}
```

Kết quả:

```yaml
color: blue
retries: 5
enabled: true
```

`combine` trả về một **dictionary mới** cho biểu thức được tính. Nó không có nghĩa là dữ liệu trong `left` hoặc `right` ở inventory đã được ghi đè vĩnh viễn; muốn sử dụng kết quả cho những task về sau, hãy gán kết quả vào một biến như `app_effective` hoặc dùng trực tiếp ở tham số module.

### Hợp nhất nhiều lớp theo thứ tự

Có thể truyền nhiều dictionary:

```jinja2
{{ app_defaults | combine(env_overrides, host_overrides) }}
```

Hoặc dùng một list dictionary:

```jinja2
{{ [app_defaults, env_overrides, host_overrides] | combine }}
```

Với khóa trùng nhau, thứ tự ưu tiên của ví dụ là:

```text
app_defaults  <  env_overrides  <  host_overrides
  (thấp)           (cao hơn)         (cao nhất)
```

**Đây là thứ tự ghi đè do chính biểu thức `combine` quyết định.** Nó không tự động đồng nhất với thứ tự ưu tiên biến (*variable precedence*) khi Ansible tải inventory, playbook, role và extra vars. Hai cơ chế được phân biệt kỹ ở phần sau.

### Tên đầy đủ của filter

Trong Ansible có thể dùng dạng ngắn:

```jinja2
{{ app_defaults | combine(prod_overrides, recursive=true) }}
```

Hoặc tên collection đầy đủ (*FQCN*), dễ tra cứu plugin:

```jinja2
{{ app_defaults | ansible.builtin.combine(prod_overrides, recursive=true) }}
```

Các ví dụ trong bài chủ yếu viết `combine` để dễ đọc; chúng sử dụng filter của Ansible.

## 3. Hợp nhất nông và hợp nhất sâu với `recursive`

Điểm quan trọng nhất của `combine` là tham số `recursive`:

- `recursive=false` là **mặc định**: dictionary lồng nhau ở bên phải sẽ **thay toàn bộ** giá trị cùng khóa ở bên trái.
- `recursive=true`: nếu cả hai phía của một khóa đều là dictionary, Ansible **đi sâu vào các khóa con** và hợp nhất chúng theo cùng nguyên tắc ưu tiên.

### 3.1. Mặc định: hợp nhất nông

Với `app_defaults` và `prod_overrides` ở phần 1:

```jinja2
{{ app_defaults | combine(prod_overrides) }}
```

Phần `web` của kết quả trở thành:

```yaml
web:
  port: 8443
  tls:
    enabled: true
```

Hai khóa `host` và `cert_path` **không còn trong nhánh `web`**, bởi vì cả giá trị của `web` ở phía trái đã bị thay bằng dictionary `web` ở phía phải. Nhánh `logging` tương tự: `format: json` bị mất.

Điều đó **không phải lỗi của Ansible**. Đây là hành vi đúng của phép hợp nhất nông. Nó chỉ không đúng với ý định “giữ mặc định, thay vài trường con”.

### 3.2. Bật `recursive=true` để giữ những nhánh không ghi đè

```jinja2
{{ app_defaults | combine(prod_overrides, recursive=true) }}
```

Kết quả:

```yaml
name: catalog-api
web:
  host: 127.0.0.1
  port: 8443
  tls:
    enabled: true
    cert_path: /etc/catalog/tls.crt
logging:
  level: warning
  format: json
```

Có thể hiểu quá trình như sau:

| Đường dẫn | Mặc định | Override | Kết quả với `recursive=true` |
| --- | --- | --- | --- |
| `name` | `catalog-api` | Không có | `catalog-api` |
| `web.host` | `127.0.0.1` | Không có | `127.0.0.1` |
| `web.port` | `8080` | `8443` | `8443` |
| `web.tls.enabled` | `false` | `true` | `true` |
| `web.tls.cert_path` | Đường dẫn chứng chỉ | Không có | Giữ đường dẫn |
| `logging.level` | `info` | `warning` | `warning` |
| `logging.format` | `json` | Không có | `json` |

Quy tắc hợp nhất sâu chỉ có ý nghĩa khi hai phía là dictionary tại nhánh đang xét. Nếu bên phải thay một dictionary bằng chuỗi, số, `null` hoặc list, giá trị ở bên phải có thể **thay cả nhánh**. `recursive=true` không chuyển kiểu dữ liệu và không tự sửa cấu hình sai schema.

### 3.3. Hiểu rõ dữ liệu có giá trị `null`

Ví dụ:

```yaml
defaults:
  tls:
    enabled: true
    certificate: /etc/app/tls.crt

override:
  tls: null
```

Biểu thức `defaults | combine(override, recursive=true)` sẽ cho `tls: null`: giá trị `null` bên phải **không có nghĩa là “không khai báo”**. Tương tự, một list rỗng hoặc chuỗi rỗng cũng có thể là giá trị ghi đè có chủ đích.

Nếu nghiệp vụ xem `null` là “dùng mặc định”, bạn cần **thiết kế quy tắc chuẩn hóa dữ liệu riêng** trước khi merge. Không nên mặc nhiên loại bỏ mọi giá trị `false`, `0`, `[]` hoặc `null` vì có những trường hợp chúng đại diện trạng thái mong muốn hợp lệ.

## 4. Sáu chế độ `list_merge` khi dữ liệu có list

Với dictionary chứa list, chỉ bật `recursive=true` **chưa đủ** để quyết định cách kết hợp list. Filter `combine` có tham số `list_merge`, với sáu giá trị:

- `replace` (mặc định): list mới thay list cũ.
- `keep`: giữ list cũ nếu cả hai phía có list cùng khóa.
- `append`: nối các phần tử list mới vào **cuối** list cũ.
- `prepend`: đặt các phần tử list mới ở **đầu** list cũ.
- `append_rp`: bỏ khỏi list cũ những phần tử cũng xuất hiện trong list mới, rồi nối list mới vào cuối.
- `prepend_rp`: bỏ khỏi list cũ những phần tử cũng xuất hiện trong list mới, rồi đặt list mới ở đầu.

Đây là chính sách áp dụng khi filter gặp các **giá trị kiểu list tương ứng**; nó không tự so khớp các dictionary trong list theo một khóa nghiệp vụ.

### Ví dụ thống nhất

```yaml
base:
  allowed_ports:
    - 22
    - 443

patch:
  allowed_ports:
    - 443
    - 8443
```

Các kết quả theo chế độ:

| `list_merge` | Kết quả `allowed_ports` | Ý nghĩa |
| --- | --- | --- |
| `replace` | `[443, 8443]` | Chỉ giữ danh sách ở `patch` |
| `keep` | `[22, 443]` | Giữ danh sách ở `base` |
| `append` | `[22, 443, 443, 8443]` | Nối, có thể có phần tử trùng |
| `prepend` | `[443, 8443, 22, 443]` | Đưa list mới lên trước |
| `append_rp` | `[22, 443, 8443]` | Loại phần tử cũ trùng với list mới, nối list mới |
| `prepend_rp` | `[443, 8443, 22]` | Loại phần tử cũ trùng, ưu tiên list mới ở đầu |

Dùng như sau:

```jinja2
{{ base | combine(patch, recursive=true, list_merge='replace') }}
{{ base | combine(patch, recursive=true, list_merge='append_rp') }}
```

Hãy lựa chọn chính sách theo ý nghĩa dữ liệu. Ví dụ, với **địa chỉ upstream của một ứng dụng**, `replace` thường dễ dự đoán vì môi trường quyết định cả danh sách endpoint. Với **danh sách nhóm chức năng mang tính bổ sung**, `append_rp` có thể hữu ích nếu bạn chấp nhận quy tắc so sánh phần tử của Ansible.

### `_rp` có xóa mọi phần tử lặp lại không?

**Không.** Các chế độ `append_rp` và `prepend_rp` loại khỏi list **bên trái** những phần tử cũng hiện diện ở list bên phải; chúng không phải thuật toán “unique” toàn cục.

Ví dụ:

```yaml
base:
  labels: [a, a, b, c]

patch:
  labels: [c, d, d]
```

`base | combine(patch, list_merge='append_rp')` cho:

```yaml
labels: [a, a, b, c, d, d]
```

Hai phần tử `a` lặp lại vốn đã ở list cũ được giữ; hai phần tử `d` lặp lại trong list mới cũng được giữ. Vì vậy, khi cần **tập phần tử duy nhất**, bạn phải xác định quy tắc chuẩn hóa riêng, cân nhắc filter `unique` nếu kiểu dữ liệu và thứ tự đáp ứng yêu cầu.

**Không nên dùng kết quả trên để tự động tạo firewall rule hoặc danh sách cho phép truy cập** mà chưa xác nhận schema và tác động. Đó là ví dụ về phép gộp list, không phải một chính sách bảo mật hoàn chỉnh.

## 5. Kết hợp dictionary và list lồng nhau

Xét cấu hình nhiều tầng:

```yaml
default_service:
  web:
    port: 8080
    tls:
      enabled: false
      protocols:
        - TLSv1.2
    upstreams:
      - app01.internal
      - app02.internal
  telemetry:
    enabled: true
    tags:
      - common

environment_override:
  web:
    tls:
      enabled: true
      protocols:
        - TLSv1.3
    upstreams:
      - app02.internal
      - app03.internal
  telemetry:
    tags:
      - production
```

Áp dụng:

```jinja2
{{ default_service |
   combine(environment_override, recursive=true, list_merge='append_rp') }}
```

Kết quả:

```yaml
web:
  port: 8080
  tls:
    enabled: true
    protocols:
      - TLSv1.2
      - TLSv1.3
  upstreams:
    - app01.internal
    - app02.internal
    - app03.internal
telemetry:
  enabled: true
  tags:
    - common
    - production
```

Ở đây cả dictionary `web.tls` và `telemetry` được hợp nhất **theo chiều sâu**, còn các list được kết hợp theo `append_rp`. Chú ý rằng danh sách protocol có thêm `TLSv1.3` thay vì thay `TLSv1.2`. Điều đó chỉ đúng nếu bạn chủ đích **giữ** protocol cũ; đối với cấu hình an toàn hoặc danh sách cần thay thế hoàn toàn, `list_merge='replace'` phù hợp hơn.

**Một tham số `list_merge` áp dụng chung cho những list được gộp trong biểu thức.** Nếu mỗi trường cần chính sách khác nhau (ví dụ `tls.protocols` phải thay toàn bộ, `telemetry.tags` được nối thêm), hãy chia dữ liệu thành các bước kết hợp rõ ràng hoặc chuẩn bị riêng từng nhánh. Không nên chọn `append_rp` cho toàn bộ cấu hình rồi ngầm kỳ vọng mọi list đều đúng nghiệp vụ.

## 6. Ví dụ playbook hoàn chỉnh: defaults → môi trường → host

Một cách dễ kiểm tra là định nghĩa ba dictionary **có tên khác nhau** rồi dùng `combine` để tạo biến hiệu lực.

Tệp `merge-config-demo.yml` chạy trên localhost để quan sát dữ liệu, không cần SSH sang máy khác:

```yaml
---
- name: Thực hành hợp nhất cấu hình nhiều lớp
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    base_config:
      app:
        name: catalog-api
        replicas: 2
      web:
        listen_port: 8080
        tls:
          enabled: false
          cert_path: /etc/catalog/tls.crt
        upstreams:
          - app01.internal
          - app02.internal
      logging:
        level: info
        format: json

    environment_config:
      web:
        listen_port: 8443
        tls:
          enabled: true
        upstreams:
          - app02.internal
          - app03.internal
      logging:
        level: warning

    host_config:
      app:
        replicas: 3
      logging:
        format: text

    effective_config: >-
      {{
        base_config |
        ansible.builtin.combine(
          environment_config,
          host_config,
          recursive=true,
          list_merge='replace'
        )
      }}

  tasks:
    - name: In cấu hình sau khi merge
      ansible.builtin.debug:
        msg: "{{ effective_config | to_nice_yaml(indent=2) }}"

    - name: Kiểm tra giá trị phải có sau khi merge
      ansible.builtin.assert:
        that:
          - effective_config['app']['name'] == 'catalog-api'
          - effective_config['app']['replicas'] == 3
          - effective_config['web']['listen_port'] == 8443
          - effective_config['web']['tls']['enabled'] | bool
          - effective_config['web']['tls']['cert_path'] == '/etc/catalog/tls.crt'
          - effective_config['web']['upstreams'] == ['app02.internal', 'app03.internal']
          - effective_config['logging']['level'] == 'warning'
          - effective_config['logging']['format'] == 'text'
```

Chạy từ thư mục chứa file:

```bash
ansible-playbook -i localhost, -c local merge-config-demo.yml
```

Kỳ vọng: task `assert` thành công, các giá trị ghi đè theo môi trường và host được áp dụng, còn `app.name` và `web.tls.cert_path` từ mặc định vẫn còn. `upstreams` lấy list của môi trường vì ví dụ sử dụng `list_merge='replace'`.

Tham số `localhost,` là inventory inline; dấu phẩy giúp Ansible nhận diện đây là một danh sách host, không phải đường dẫn file. Cùng với `connection: local`, ví dụ này chạy trên control node và chủ yếu phục vụ việc hiểu biểu thức, **chưa cấu hình máy chủ từ xa**.

### Vì sao nên dùng `assert`?

Một lệnh `debug` cho biết “dữ liệu trông thế nào”, nhưng `assert` kiểm tra **hợp đồng dữ liệu**: danh sách upstream đã được thay, port đúng, chứng chỉ không biến mất và giá trị host override có độ ưu tiên dự kiến. Kiểm thử những điều kiện này giảm rủi ro thay cấu hình thật bằng kết quả merge sai.

Bạn có thể thử đổi `recursive=true` thành `recursive=false`; sau đó thấy một số assert thất bại vì các nhánh mặc định bị mất. Thử đổi `list_merge='replace'` thành `append_rp` để xem danh sách upstream trở thành `[app01.internal, app02.internal, app03.internal]`, và lý giải vì sao đó là thay đổi hành vi có ý nghĩa.

## 7. Dùng cấu hình hiệu lực trong template và task Ansible

Sau khi có `effective_config`, một playbook thực tế có thể dùng nó để render template Jinja2. Ví dụ file `templates/catalog.env.j2`:

```jinja2
APP_NAME={{ effective_config['app']['name'] }}
APP_PORT={{ effective_config['web']['listen_port'] }}
TLS_ENABLED={{ effective_config['web']['tls']['enabled'] | ternary('true', 'false') }}
LOG_LEVEL={{ effective_config['logging']['level'] }}
```

Task tương ứng trong một playbook quản lý host được phép:

```yaml
- name: Render cấu hình ứng dụng từ dữ liệu đã hợp nhất
  ansible.builtin.template:
    src: templates/catalog.env.j2
    dest: /etc/catalog/catalog.env
    owner: root
    group: root
    mode: '0644'
  notify: Nạp lại dịch vụ catalog
```

Khi nội dung template không đổi, module `template` thường báo `ok` và không cần kích hoạt handler. Khi dữ liệu từ inventory/vars thay đổi, kết quả render có thể thay đổi và task báo `changed`. Cách này hỗ trợ **idempotence** và **hội tụ** của Ansible.

Task trên chỉ là một đoạn nằm trong playbook thực tế; bạn phải bảo đảm thư mục đích tồn tại, dịch vụ có handler phù hợp và tài khoản có đủ quyền. Nếu file chứa **secret**, `mode: '0644'` sẽ không phù hợp. Với dữ liệu nhạy cảm, hãy thiết kế quyền chặt hơn, dùng Vault hoặc secret manager để bảo vệ dữ liệu lưu trữ và hạn chế log bằng `no_log: true` ở những task liên quan.

### Dùng biến theo từng host

Có thể đặt `base_config` trong role defaults, `environment_config` trong `group_vars` của môi trường và `host_config` trong `host_vars` khi thiết kế rõ cách tải biến. Sau đó cùng biểu thức `combine` cho ra **cấu hình riêng cho từng host**.

Ví dụ: `web01` nhận `host_config.app.replicas=3`, còn `web02` không có override riêng. Nếu `host_config` là tùy chọn, dùng giá trị mặc định khi không có biến — nhưng phải xác minh mọi override khi có đều là dictionary.

Giữ cấu hình logic chung trong role và dữ liệu thay đổi theo môi trường/host trong inventory sẽ giúp một playbook quản lý nhiều máy nhất quán. Để tái sử dụng ở nhiều repository, có thể đóng gói role hoặc plugin liên quan trong collection và quản lý phiên bản có chủ đích.

## 8. Cấu trúc danh sách dictionary: giới hạn quan trọng của `combine`

Không phải mọi list đều là list chuỗi hoặc số. Trong cấu hình hạ tầng, list thường chứa những **đối tượng có tên**:

```yaml
base:
  users:
    - name: deploy
      shell: /bin/bash
    - name: auditor
      shell: /bin/sh

patch:
  users:
    - name: deploy
      groups:
        - ops
```

Nếu chạy:

```jinja2
{{ base | combine(patch, recursive=true, list_merge='append_rp') }}
```

thì Ansible **không tự tìm phần tử có `name: deploy` để hợp nhất hai dictionary cùng user**. Những phần tử dictionary được so sánh như đối tượng đầy đủ; phần tử `{name: deploy, shell: /bin/bash}` khác `{name: deploy, groups: [ops]}`. Kết quả có thể có **hai mục `deploy`**, dẫn tới lỗi hoặc thực thi trùng trong vòng lặp.

### Cách 1: Thiết kế dictionary theo khóa định danh

Khi tên là khóa duy nhất, một mô hình ổn định hơn là:

```yaml
base:
  users:
    deploy:
      shell: /bin/bash
      groups:
        - deploy
    auditor:
      shell: /bin/sh

patch:
  users:
    deploy:
      groups:
        - ops
```

Biểu thức:

```jinja2
{{ base | combine(patch, recursive=true, list_merge='replace') }}
```

Cho kết quả:

```yaml
users:
  deploy:
    shell: /bin/bash
    groups:
      - ops
  auditor:
    shell: /bin/sh
```

`deploy.shell` được giữ; `deploy.groups` được thay theo override. Khi cần đưa vào `loop` có cấu trúc `key`/`value`, có thể chuyển mapping sang danh sách:

```yaml
- name: Xem tên và cấu hình user từ mapping
  ansible.builtin.debug:
    msg: "{{ item.key }} có shell {{ item.value['shell'] }}"
  loop: "{{ merged_config['users'] | dict2items }}"
```

Ở đây `merged_config` là dictionary nhận từ `base | combine(patch, recursive=true)` đã được gán trước. Việc sử dụng mapping giúp tránh phải đoán danh tính dựa trên vị trí phần tử trong list.

### Cách 2: Dùng filter chuyên dụng cho list of dictionaries

Nếu không thể thay schema và cần merge list theo `name`, collection `community.general` có filter **`community.general.lists_mergeby`** để hợp nhất các phần tử theo thuộc tính định danh:

```jinja2
{{ base['users'] | community.general.lists_mergeby(patch['users'], 'name', recursive=true) }}
```

Đây là **một filter khác**, không thuộc `ansible.builtin.combine`. Cần cài đúng collection và xác nhận phiên bản hỗ trợ trước khi dùng. Chỉ định chính xác khóa định danh dùng để ghép và cách xử lý trường trùng, đồng thời kiểm tra đầu vào có khóa `name` hợp lệ ở tất cả phần tử.

Trong nhiều dự án, **chuẩn hóa dữ liệu thành mapping theo ID/name trước khi merge** là cách dễ kiểm tra và bảo trì nhất.

## 9. Phân biệt `combine` với cơ chế ưu tiên biến của Ansible

Đây là lỗi thiết kế rất phổ biến: hai file biến định nghĩa **cùng một tên dictionary**, sau đó người viết nghĩ Ansible sẽ tự thực hiện deep merge cho các nhánh.

Ví dụ:

```yaml
# Mặc định của role hoặc group
app_settings:
  web:
    port: 8080
    tls:
      enabled: false
```

Ở nguồn biến có độ ưu tiên cao hơn:

```yaml
app_settings:
  web:
    port: 8443
```

Với cấu hình mặc định thông thường, **định nghĩa của biến `app_settings` có độ ưu tiên cao hơn sẽ thay định nghĩa trước đó**, không tự giữ `web.tls.enabled`. Đó là **variable precedence** khi Ansible giải quyết biến.

`combine` hoạt động **sau khi đã có các dictionary đầu vào**. Vì vậy, nếu muốn hợp nhất có chủ đích, hãy khai báo các biến **khác tên**:

```yaml
app_defaults:
  web:
    port: 8080
    tls:
      enabled: false

app_env_override:
  web:
    port: 8443
```

Và tạo biến hiệu lực:

```jinja2
{{ app_defaults | combine(app_env_override, recursive=true) }}
```

Hai cơ chế có vai trò khác nhau:

| Cơ chế | Lúc áp dụng | Ai quyết định thứ tự |
| --- | --- | --- |
| Variable precedence | Khi Ansible giải quyết biến từ nhiều nguồn | Quy tắc ưu tiên của Ansible (inventory, play, role, extra vars...) |
| `combine` | Khi đánh giá biểu thức trên các dictionary đã có | Thứ tự toán hạng và tham số `recursive` / `list_merge` |

Ansible có tùy chọn `hash_behaviour=merge` trong `ansible.cfg`, nhưng tài liệu chính thức **không khuyến nghị** dựa vào cách này ở dự án mới vì có thể gây hành vi khó dự đoán và giảm tính di động. `combine(recursive=true)` hoạt động độc lập với lựa chọn `hash_behaviour` và thể hiện rõ ngay tại nơi hợp nhất.

## 10. Dữ liệu thiếu, sai kiểu và lỗi khi merge

Một biểu thức merge đúng cú pháp chưa bảo đảm đầu vào hợp lệ. Hãy xác định mỗi lớp phải thuộc kiểu nào:

- `app_defaults`: dictionary **bắt buộc**, chứa schema chuẩn.
- `environment_config`: dictionary **tùy chọn**, có thể rỗng.
- `host_config`: dictionary **tùy chọn**, có thể rỗng.
- Một số trường con như `web.port` hoặc `logging.level`: phải có kiểu và miền giá trị hợp lệ.

### Dùng `default({})` khi lớp ghi đè là tùy chọn

Nếu `host_config` chưa định nghĩa:

```jinja2
{{ app_defaults | combine(host_config | default({}), recursive=true) }}
```

`default({})` cung cấp dictionary rỗng **khi biến không được định nghĩa**. Nó không tự chuyển `host_config: null` hoặc một chuỗi thành dictionary. Dùng `default({}, true)` có thể thay cả những giá trị falsy, nhưng cũng dễ **che đi lỗi dữ liệu** không đúng schema; nên kiểm tra kiểu dữ liệu trước.

### Kiểm tra kiểu thay vì đoán

Một playbook có thể dùng `assert` trước khi thực hiện merge:

```yaml
- name: Xác minh đầu vào của combine
  ansible.builtin.assert:
    that:
      - app_defaults is mapping
      - (environment_config | default({})) is mapping
      - (host_config | default({})) is mapping
    fail_msg: "Các lớp cấu hình phải là YAML mapping"
```

Test Jinja2 `is mapping` giúp nhận diện dictionary/mapping. Nó có ích khi dữ liệu đến từ inventory động, file JSON/YAML của nhóm khác hoặc secret manager.

Nếu một dictionary con có thể là `null` hoặc list khi lẽ ra phải là mapping, cần validate thêm đúng nhánh, ví dụ:

```yaml
- name: Xác minh nhánh web của cấu hình mặc định
  ansible.builtin.assert:
    that:
      - app_defaults['web'] is defined
      - app_defaults['web'] is mapping
      - app_defaults['web']['port'] is number
      - app_defaults['web']['port'] | int > 0
      - app_defaults['web']['port'] | int <= 65535
```

Đoạn trên giả định `app_defaults` đã được xác nhận là mapping ở task trước. Những cấu hình thực tế có thể cho phép port dưới dạng chuỗi số; khi đó phải quyết định rõ có chuyển đổi kiểu hay từ chối dữ liệu sai schema.

### Xử lý trường không tồn tại

Thay vì truy cập sâu mà chưa biết dữ liệu có đủ không:

```jinja2
{{ effective_config['web']['tls']['cert_path'] }}
```

hãy kiểm tra tiền điều kiện hoặc dùng `default` **khi giá trị là tùy chọn**:

```jinja2
{{ effective_config['logging']['format'] | default('json') }}
```

Nếu giá trị bắt buộc để chạy ứng dụng an toàn, một task `assert` thất bại sớm tốt hơn việc im lặng lấy một giá trị không phù hợp.

### Đọc khóa bằng ngoặc vuông

Một khóa trong dictionary có thể tên là `items`, `keys` hoặc `values`, trùng phương thức của dictionary. Với dữ liệu lồng nhau từ API, cloud tags hoặc inventory động, khóa còn có thể chứa dấu gạch ngang hoặc dấu chấm.

Ưu tiên:

```jinja2
{{ effective_config['metadata']['owner-team'] }}
{{ effective_config['metadata']['items'] }}
```

So với `effective_config.metadata.items`, cú pháp ngoặc vuông rõ nghĩa khi cần lấy **giá trị từ khóa dữ liệu**.

## 11. Quan sát kết quả hợp nhất và kiểm tra trước triển khai

Một quy trình phù hợp trong phát triển hoặc staging:

1. **Xác định đầu vào**: những file `group_vars`, `host_vars`, role defaults và biến playbook nào đóng góp vào từng lớp cấu hình?
2. **Kiểm tra kiểu dữ liệu**: xác nhận từng lớp là mapping, các trường bắt buộc có giá trị và schema phù hợp.
3. **In dữ liệu đã merge ở môi trường thử nghiệm**: dùng `debug` với `to_nice_yaml` để xem cấu trúc.
4. **Đặt điều kiện `assert`**: kiểm tra các giá trị cốt lõi, nhất là nhánh sâu và list có chính sách merge riêng.
5. **Kiểm tra inventory và phạm vi host**: xác nhận playbook không vô tình chạy ngoài môi trường dự kiến.
6. **Xem trước thay đổi**: dùng `--check --diff` với những module hỗ trợ.
7. **Chạy trên một số host thử nghiệm**, sau đó chạy lại với đầu vào không đổi để quan sát idempotence và xác minh dịch vụ thật.

Ví dụ:

```yaml
- name: In cấu hình web đã merge
  ansible.builtin.debug:
    msg: "{{ effective_config['web'] | to_nice_yaml(indent=2) }}"
```

Lệnh kiểm tra playbook theo inventory phù hợp:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --syntax-check

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --list-hosts

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --limit web01 --check --diff
```

`--check` mô phỏng thay đổi trong phạm vi hỗ trợ của module; không thay thế kiểm thử chạy thật. `--diff` có thể làm lộ mật khẩu hoặc token nếu template chứa secret. Chỉ in dữ liệu không nhạy cảm trong `debug`, bảo vệ log CI và sử dụng `no_log: true` ở các task bí mật khi cần. **Ansible Vault** giúp mã hóa dữ liệu nhạy cảm khi lưu, nhưng không tự ngăn chúng lộ trong output của các task.

### Checklist diễn giải kết quả của `combine`

| Câu hỏi | Cần kiểm tra |
| --- | --- |
| Lớp nào có quyền ghi đè cuối cùng? | Thứ tự `combine(base, env, host)` |
| Có dữ liệu lồng nhau không? | `recursive=true` nếu cần giữ khóa con |
| Các list là tập bổ sung hay tập thay thế? | Chọn `list_merge` có chủ đích |
| List chứa đối tượng có khóa định danh? | `combine` không tự merge phần tử theo `name` |
| Một lớp override có thể thiếu? | `default({})` và `assert` kiểm tra kiểu |
| Có giá trị `false`/`0`/`null` mang ý nghĩa? | Không xóa hoặc thay chúng tùy tiện |
| Kết quả có được validate trước khi render? | `assert` và các điều kiện nghiệp vụ |
| Có tài khoản, token, khóa trong dữ liệu? | Bảo vệ nguồn, quyền file và log |
| Có nhiều host và nhiều môi trường? | Kiểm tra inventory, group/host vars, `--limit` |

## 12. Những lỗi thường gặp và cách sửa

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Sau merge mất `web.tls.cert_path` | Đang dùng shallow merge, `recursive=false` | Dùng `recursive=true` nếu muốn giữ khóa con |
| List cũ biến mất | `list_merge='replace'` mặc định | Chọn `append` hoặc `append_rp` nếu nghiệp vụ cần nối |
| List có phần tử lặp | Dùng `append` hoặc dữ liệu đã lặp | Chọn chính sách phù hợp, không giả định `_rp` là unique toàn cục |
| Có hai mục `name: deploy` | Merge list dictionary không dựa theo khóa `name` | Chuyển thành mapping theo tên hoặc dùng filter merge theo ID |
| Host override không có hiệu lực | Thứ tự combine sai | Đặt override có ưu tiên cao hơn ở phía sau |
| Biến mất nhánh khi định nghĩa ở `group_vars`/`host_vars` | Cơ chế variable precedence thay toàn bộ dictionary trùng tên | Dùng biến khác tên và explicit `combine` |
| `combine` báo lỗi kiểu dữ liệu | Đầu vào là list/chuỗi/null thay vì mapping | `assert: is mapping` trước khi merge |
| `default({})` không giải quyết lỗi | Override được định nghĩa là `null` hoặc sai kiểu | Làm sạch nguồn hoặc từ chối dữ liệu sai schema |
| `false` bị thay ngoài ý muốn | Sử dụng `default(value, true)` không phù hợp | Phân biệt undefined với falsy |
| Cấu hình thực tế khác output debug | Variable precedence, template khác, hostvars khác, cache cũ | Kiểm tra đầu vào thực tế ở từng host và output render |
| Thay đổi cấu hình nhưng dịch vụ không phản ánh | Chưa dùng handler hoặc validate/health check thiếu | Gắn `notify` và xác minh dịch vụ |
| Output debug để lộ bí mật | In cả dictionary chứa secret | Giới hạn trường, dùng Vault/no_log và bảo vệ log |

Gỡ lỗi theo trình tự: **nguồn dictionary → kiểu dữ liệu → thứ tự lớp → recursive/list_merge → giá trị hiệu lực → template/module → trạng thái hệ thống**. Phân chia các bước giúp xác định vấn đề là ở dữ liệu đầu vào, phép merge hay quá trình áp dụng cấu hình lên máy.

## 13. Thực hành và câu hỏi tự kiểm tra

### Bài thực hành 1: thay một khóa sâu

Tạo hai dictionary:

```yaml
base:
  database:
    host: db.internal
    port: 5432
    options:
      ssl: false
      timeout: 30
patch:
  database:
    options:
      ssl: true
```

Thử `base | combine(patch)` và `base | combine(patch, recursive=true)`. Xác nhận **chỉ** biểu thức thứ hai giữ được `database.host`, `database.port` và `database.options.timeout`.

### Bài thực hành 2: quan sát sáu chế độ list

Dùng ví dụ `allowed_ports` ở phần 4. Chạy lần lượt sáu giá trị của `list_merge` trong playbook localhost, in bằng `debug` và đối chiếu bảng kết quả. Sau đó thêm phần tử trùng ở cả list trái lẫn list phải để nhận biết giới hạn của `append_rp`.

### Bài thực hành 3: ba lớp cấu hình trong một role

1. Tạo `app_defaults` với `web.port`, `web.tls` và `logging`.
2. Tạo `app_env_override` chỉ đổi `web.port`.
3. Tạo `app_host_override` chỉ đổi `logging.level`.
4. Tính `app_effective` bằng `combine` với `recursive=true`.
5. Dùng `assert` xác nhận các trường không bị ghi đè vẫn được giữ.
6. Render một file cấu hình không nhạy cảm trên môi trường lab bằng `ansible.builtin.template`.
7. Chạy lại playbook mà không thay đổi đầu vào; kiểm tra file không bị ghi thêm và task template không báo thay đổi thừa.

### Bài thực hành 4: list of dictionaries

Dùng `users` ở phần 8. Thử `append_rp` để quan sát hai mục `deploy`, sau đó chuyển cấu trúc sang dictionary theo username và sử dụng `recursive=true`. Giải thích vì sao cách thứ hai phù hợp hơn khi mỗi username cần một cấu hình duy nhất.

### Câu hỏi tự kiểm tra

**1. Mặc định `combine` có deep merge không?**  
Không. `recursive=false` là mặc định, vì vậy một dictionary con của bên phải có thể thay toàn bộ dictionary con của bên trái.

**2. Biểu thức `base | combine(env, host, recursive=true)` ưu tiên lớp nào nhất khi trùng khóa?**  
`host`, bởi vì nó được đưa vào sau `env` và `base`.

**3. `list_merge='append_rp'` có đảm bảo danh sách kết quả không lặp phần tử nào không?**  
Không. Nó loại khỏi list trái những phần tử có mặt trong list phải rồi nối list phải; các phần tử đã lặp trong từng list có thể vẫn lặp.

**4. Có thể dùng `combine` để tự merge list người dùng theo trường `name` không?**  
Không theo mặc định. `combine` merge dictionary theo **khóa dictionary**; với list of dictionaries cần chuẩn hóa thành mapping hoặc sử dụng filter chuyên dụng.

**5. Vì sao không nên định nghĩa cùng biến `app_settings` ở nhiều nguồn rồi mong deep merge?**  
Vì variable precedence của Ansible thông thường chọn định nghĩa ưu tiên cao hơn và có thể thay cả dictionary. Muốn merge rõ ràng, dùng các biến đầu vào khác tên và `combine`.

**6. Khi `host_config` không được định nghĩa, viết gì để xem nó như dictionary rỗng?**  
`host_config | default({})`. Nếu biến có giá trị sai kiểu hoặc `null`, cần kiểm tra schema riêng.

**7. `list_merge='replace'` có luôn là lựa chọn kém an toàn không?**  
Không. Với những list đại diện một tập endpoint hoặc phiên bản protocol được quản lý như một cấu hình trọn vẹn, thay list cũ bằng list mới thường dễ dự đoán và có thể là lựa chọn đúng.

**8. Vì sao cần kiểm tra cấu hình hiệu lực trước khi chạy trên nhiều host?**  
Vì kết quả merge phụ thuộc thứ tự lớp, dữ liệu của từng host và chính sách xử lý list; sai một nhánh có thể làm template tạo cấu hình không mong muốn trên cả nhóm máy.

Khi kết hợp cấu hình bằng Jinja2 trong Ansible, hãy coi mỗi dictionary là **một lớp dữ liệu có schema và mức ưu tiên rõ ràng**. `combine` giúp thể hiện quy tắc ghép lớp một cách chủ động; `recursive` kiểm soát dictionary con, còn `list_merge` kiểm soát list. Thiết kế dữ liệu phù hợp, xác minh kết quả bằng `assert` và kiểm tra thay đổi trước khi triển khai là những bước giúp playbook, roles và collections duy trì hạ tầng nhất quán giữa nhiều môi trường.

## Tài liệu tham khảo

- [Ansible — ansible.builtin.combine filter](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/combine_filter.html)
- [Ansible — Combining hashes and manipulating data](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_filters.html)
- [Ansible — Variable precedence](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html#understanding-variable-precedence)
- [Ansible — Configuration settings (`hash_behaviour`)](https://docs.ansible.com/projects/ansible/latest/reference_appendices/config.html)
- [Ansible community.general.lists_mergeby filter](https://docs.ansible.com/projects/ansible/latest/collections/community/general/lists_mergeby_filter.html)
