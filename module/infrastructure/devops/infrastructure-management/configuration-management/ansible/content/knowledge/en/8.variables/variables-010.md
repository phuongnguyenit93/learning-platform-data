# Kết hợp dictionary hoặc list có chủ đích thay vì dựa vào ghi đè ngầm trong Ansible

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích sự khác biệt giữa **độ ưu tiên của biến** (variable precedence) và **hợp nhất dữ liệu** (data merging) trong Ansible.
- Nhận biết trường hợp một dictionary ở `group_vars` hoặc `host_vars` ghi đè toàn bộ dictionary cùng tên từ nơi khác, làm mất các khóa con quan trọng.
- Dùng bộ lọc `ansible.builtin.combine` để kết hợp nhiều dictionary, chọn rõ `recursive=true` và cách xử lý list bằng `list_merge`.
- Phân biệt hợp nhất list theo **phần tử bằng nhau** với hợp nhất list các object theo **khóa định danh**.
- Thiết kế biến mặc định, biến môi trường và biến ngoại lệ của host thành các lớp riêng, dễ review và kiểm thử.
- Xác minh kết quả cấu hình trước khi áp dụng playbook/role trên nhiều máy, hạn chế rò rỉ bí mật qua log và diff.

## 1. Tình huống: thay một cổng làm mất cấu hình TLS

Một đội DevOps dùng Ansible để cấu hình dịch vụ trên các máy `web`. Trong tệp biến chung có dictionary:

```yaml
# inventories/production/group_vars/all.yml
app_config:
  http:
    port: 8080
    tls:
      enabled: false
      certificate: ""
  logging:
    level: info
    format: json
```

Người vận hành muốn đổi cổng cho nhóm `web`, nên bổ sung:

```yaml
# inventories/production/group_vars/web.yml
app_config:
  http:
    port: 8443
```

Nếu dùng thiết lập mặc định `hash_behaviour=replace` của Ansible, biến `app_config` ở nguồn có độ ưu tiên cao hơn sẽ **ghi đè toàn bộ dictionary** cùng tên. Trên host thuộc nhóm `web`, dữ liệu cuối có thể chỉ còn:

```yaml
app_config:
  http:
    port: 8443
```

Các khóa `http.tls` và `logging` từ định nghĩa trước **không được tự động giữ lại**. Một template truy cập `app_config.http.tls.enabled` vì thế có thể thất bại với lỗi biến/thuộc tính không tồn tại; cũng có thể tạo cấu hình thiếu nếu template tự đặt giá trị dự phòng không phù hợp.

Ví dụ giả định nhóm `web` thuộc `all` và không có nguồn biến khác đang ghi đè `app_config`. Trong dự án thật, các nguồn `vars`, `include_vars`, role variables hoặc extra vars cũng ảnh hưởng giá trị cuối. Điều cần học ở đây là **không được dựa vào suy đoán rằng mọi dictionary sẽ được ghép sâu**.

### 1.1. Hai phép toán khác nhau

| Vấn đề | Ý nghĩa | Cơ chế |
| --- | --- | --- |
| **Variable precedence** | Khi cùng tên biến được định nghĩa nhiều lần, nguồn nào quyết định giá trị đang nhìn thấy? | Quy tắc ưu tiên biến của Ansible |
| **Dictionary merge** | Với hai dictionary riêng biệt, cần giữ, thay hay thêm từng khóa nào? | Bộ lọc `combine` và tham số `recursive` |
| **List merge** | Khi hai dictionary có trường kiểu list, cần thay toàn bộ, nối, giữ hay xử lý phần tử trùng thế nào? | Tham số `list_merge` |
| **Merge theo khóa định danh** | Với list các object có trường `name`/`id`, object cùng định danh được xử lý thế nào? | Cấu trúc dictionary theo khóa hoặc bộ lọc chuyên dụng |

**Độ ưu tiên biến không phải một thuật toán deep merge.** Việc ghi đè cùng tên biến xảy ra trước khi bạn có thể dùng bộ lọc để ghép dữ liệu: nếu dictionary trước đó đã bị thay thế, bộ lọc không thể tự khôi phục những khóa đã mất.

## 2. Hiểu variable precedence trước khi ghép dữ liệu

Ansible có nhiều nguồn biến: role defaults, inventory, `group_vars`, `host_vars`, play vars, role vars, `set_fact`, `include_vars` và extra vars (được truyền qua `-e`). Nguồn có độ ưu tiên cao hơn có thể ghi đè giá trị của cùng tên biến từ nguồn thấp hơn.

Một số quan hệ dễ gặp trong thực hành:

| Nguồn | Đặc điểm sử dụng | Ghi chú |
| --- | --- | --- |
| `roles/<role>/defaults/main.yml` | Giá trị mặc định cho role, dễ ghi đè | Độ ưu tiên thấp, phù hợp public configuration |
| `group_vars/all.yml` | Biến chung cho tất cả host thuộc inventory | Hợp lý cho giá trị chung theo môi trường |
| `group_vars/<group>.yml` | Biến của nhóm host | Với cùng tên, biến nhóm cụ thể thường ưu tiên hơn nhóm `all` |
| `host_vars/<host>.yml` | Ngoại lệ cho một host | Thường ưu tiên hơn group vars |
| Play vars / role vars / `set_fact` | Biến trong quá trình thực thi | Có các mức ưu tiên riêng, không xem như một nhóm duy nhất |
| `-e` / `--extra-vars` | Ghi đè tường minh từ lần chạy | Độ ưu tiên rất cao, cần kiểm soát trong CI |

Bảng trên **không phải toàn bộ thứ tự ưu tiên**; Ansible có nhiều lớp, kể cả nhóm cha/con, biến lấy từ inventory động, `include_vars` và fact cache. Khi có xung đột, cần kiểm tra tài liệu precedence ứng với phiên bản Ansible thực tế và đánh giá nguồn biến của host đó.

Nếu nhiều nhóm định nghĩa cùng một biến, không nên dựa vào thứ tự nạp ngầm như một “quy tắc kinh doanh”. Trong hạ tầng lớn, việc thêm nhóm máy mới có thể thay đổi giá trị cuối mà không làm ai sửa trực tiếp playbook. Hãy tách **các phần dữ liệu cần hợp nhất** ra thành những biến có tên riêng.

### 2.1. Vì sao không nên bật `hash_behaviour=merge` toàn cục?

Có thể thấy cấu hình sau trong các dự án cũ:

```ini
# ansible.cfg — ví dụ để nhận biết, không khuyến khích áp dụng
[defaults]
hash_behaviour = merge
```

Chế độ này thay đổi cách Ansible xử lý một số dictionary trùng tên ở nhiều nguồn. Tuy nhiên, không phải mọi nguồn hoặc cách nạp biến đều tuân theo hành vi merge giống nhau; nội dung trở nên khó tái sử dụng, khó dự đoán khi nâng cấp và khó debug. Tài liệu chính thức của Ansible khuyến nghị **tránh bật chế độ merge toàn cục trong dự án mới**.

Giữ hành vi mặc định `replace`, đặt tên dữ liệu rõ ràng và dùng `ansible.builtin.combine` tại vị trí muốn ghép sẽ cho biết chính xác **bên nào có quyền ghi đè**, **ghép đến mức nào** và **list được xử lý ra sao**.

## 3. Hợp nhất dictionary bằng `ansible.builtin.combine`

`combine` là filter plugin thuộc `ansible-core`; cách gọi thường gặp:

```jinja2
{{ base_config | ansible.builtin.combine(override_config) }}
```

Filter nhận dictionary bên trái và một hoặc nhiều dictionary bên phải. Khi khóa trùng nhau, **dictionary nằm bên phải** được ưu tiên. Tên ngắn `combine` cũng được hỗ trợ, nhưng FQCN `ansible.builtin.combine` làm rõ nguồn filter.

### 3.1. Hợp nhất nông: `recursive=false` (mặc định)

Giả sử:

```yaml
base:
  server:
    port: 8080
    tls: false
  logging:
    level: info

patch:
  server:
    port: 8443
```

Dùng:

```jinja2
{{ base | ansible.builtin.combine(patch) }}
```

Kết quả:

```yaml
server:
  port: 8443
logging:
  level: info
```

Khóa cấp cao `logging` không trùng nên được giữ; nhưng cả dictionary `server` bên trái bị thay bằng `server` bên phải, dẫn tới mất `server.tls`. Đây là **shallow merge**.

### 3.2. Hợp nhất sâu: `recursive=true`

Với đúng hai biến trên:

```jinja2
{{ base | ansible.builtin.combine(patch, recursive=true) }}
```

Kết quả:

```yaml
server:
  port: 8443
  tls: false
logging:
  level: info
```

`recursive=true` giúp đi sâu qua các dictionary lồng nhau và chỉ thay những khóa đụng nhau. Nếu một bên cung cấp scalar còn bên kia cung cấp dictionary tại cùng khóa, cấu trúc không thể ghép kiểu dictionary với nhau; giá trị bên phải sẽ thay vị trí tương ứng. Vì vậy, **hợp nhất không tự động sửa lỗi thiết kế schema hoặc sai kiểu dữ liệu**.

### 3.3. Ghép nhiều lớp theo thứ tự rõ ràng

Khi cần áp dụng mặc định → môi trường → host:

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

Thứ tự ở đây có ý nghĩa: `app_host_overrides` là lớp cuối, thắng khi trùng khóa với môi trường; `app_environment_overrides` thắng phần tương ứng trong mặc định. Biểu thức thể hiện một **quy tắc cấu hình có chủ đích** có thể review bằng Git.

Dạng nhiều đối số này không yêu cầu thay đổi `hash_behaviour`. Khi dùng cả đối số vị trí và keyword, đặt các dictionary cần ghép trước `recursive`/`list_merge`.

## 4. Xử lý list: chọn quy tắc thay vì kỳ vọng tự nối

Khi dictionary chứa list, kết quả còn phụ thuộc `list_merge`. Xem ví dụ:

```yaml
base:
  listeners:
    - http
    - metrics

patch:
  listeners:
    - metrics
    - https
```

Áp dụng:

```jinja2
{{ base | ansible.builtin.combine(patch, list_merge='replace') }}
```

Từng giá trị `list_merge` cho kết quả khác nhau:

| `list_merge` | `listeners` sau hợp nhất | Ý nghĩa |
| --- | --- | --- |
| `replace` | `[metrics, https]` | List bên phải **thay toàn bộ** list bên trái; mặc định |
| `keep` | `[http, metrics]` | Giữ list bên trái, bỏ list tương ứng bên phải |
| `append` | `[http, metrics, metrics, https]` | Nối list bên phải vào cuối, có thể trùng |
| `prepend` | `[metrics, https, http, metrics]` | Đưa list bên phải lên đầu, có thể trùng |
| `append_rp` | `[http, metrics, https]` | Bỏ phần tử bên trái có mặt ở list bên phải rồi nối list mới |
| `prepend_rp` | `[metrics, https, http]` | Bỏ phần tử bên trái có mặt ở list bên phải rồi đặt list mới lên đầu |

Hậu tố `_rp` là “remove present”. Nó **không** có nghĩa “loại mọi phần tử trùng trong toàn bộ kết quả” hay “merge object theo id”. Ví dụ nếu base là `[a, a, b]` và patch là `[b, c, c]`, `append_rp` vẫn có thể tạo `[a, a, b, c, c]`: các phần tử trùng chỉ xuất hiện riêng trong một phía vẫn có thể được giữ.

Đối với list cấu hình, **chọn `replace` nếu mỗi môi trường sở hữu trọn danh sách** thường dễ đọc và dễ kiểm soát hơn nối ngầm. Chỉ chọn `append`/`append_rp` khi định nghĩa nghiệp vụ nói rõ các lớp bổ sung phần tử, và đã kiểm tra thứ tự, trùng lặp cũng như tác dụng của việc đổi danh sách.

### 4.1. Kết hợp `recursive` và `list_merge`

Hai tham số có thể dùng cùng nhau:

```yaml
base:
  server:
    host: 0.0.0.0
    allowed_networks:
      - 10.0.0.0/8

patch:
  server:
    allowed_networks:
      - 192.168.0.0/16
```

```jinja2
{{ base | ansible.builtin.combine(
    patch,
    recursive=true,
    list_merge='append'
) }}
```

Kết quả:

```yaml
server:
  host: 0.0.0.0
  allowed_networks:
    - 10.0.0.0/8
    - 192.168.0.0/16
```

Lưu ý tính chất của dữ liệu: “thêm mạng được phép” có thể **mở rộng quyền truy cập**. Với cấu hình an ninh, cần xác định rõ liệu danh sách phải thay toàn bộ hay được phép kế thừa. Không nên tự dùng `append` chỉ vì muốn giữ tất cả giá trị cũ.

### 4.2. List các dictionary: không tự ghép theo `name`

Xem một danh sách người dùng:

```yaml
users_default:
  - name: deploy
    role: reader
  - name: audit
    role: reader

users_override:
  - name: deploy
    role: admin
```

Nếu sử dụng:

```jinja2
{{ {'users': users_default}
   | ansible.builtin.combine(
       {'users': users_override},
       list_merge='append_rp'
     )
}}
```

Phần tử `{name: deploy, role: reader}` và `{name: deploy, role: admin}` là **hai dictionary khác nhau**, nên không tự được hiểu là cùng một người dùng. Kết quả có thể chứa **hai bản ghi tên `deploy`**, dẫn tới cấu hình không hợp lệ hoặc khó dự đoán.

Có hai hướng an toàn hơn:

**Hướng A — Biểu diễn dữ liệu bằng dictionary có khóa ổn định.**

```yaml
users_default:
  deploy:
    role: reader
  audit:
    role: reader

users_override:
  deploy:
    role: admin
```

```jinja2
{{ users_default
   | ansible.builtin.combine(users_override, recursive=true)
}}
```

Kết quả:

```yaml
deploy:
  role: admin
audit:
  role: reader
```

Khi mỗi người dùng có khóa duy nhất, việc ghép trở thành hợp nhất dictionary theo định danh. Nếu module đích cần list, có thể chuyển dữ liệu phù hợp trong template hoặc dùng filter chuyển đổi cấu trúc, đồng thời xác nhận định dạng mà module mong đợi.

**Hướng B — Dùng filter chuyên ghép list các dictionary theo một thuộc tính.** Collection `community.general` cung cấp `community.general.lists_mergeby` để hợp nhất object theo khóa như `name`:

```jinja2
{{ users_default
   | community.general.lists_mergeby(users_override, 'name')
}}
```

Ví dụ hướng B dùng lại **cấu trúc list** của phần đầu. Nó cần collection `community.general` tương thích đã được cài trên control node; nên khai báo phiên bản trong `requirements.yml` và kiểm tra thứ tự/kết quả trả về. Không thể thay `lists_mergeby` bằng `list_merge='append_rp'` rồi mong có ý nghĩa “merge theo name”.

## 5. Tổ chức cấu hình nhiều môi trường bằng các lớp biến riêng

Một mẫu áp dụng thực tế là tách ba nguồn dữ liệu:

1. **Base defaults:** toàn bộ schema và giá trị dự phòng dùng chung của role.
2. **Environment overrides:** chỉ những khóa môi trường muốn điều chỉnh.
3. **Host overrides:** những ngoại lệ thật sự của máy riêng lẻ.

Mỗi lớp có **tên biến khác nhau**. Chỉ tại một điểm rõ ràng trong role, Ansible mới tổng hợp chúng thành `app_effective_config`.

### 5.1. Cấu trúc dự án minh họa

```text
ansible-config-demo/
├── ansible.cfg
├── inventories/
│   └── production/
│       ├── hosts.yml
│       ├── group_vars/
│       │   └── web.yml
│       └── host_vars/
│           └── web-prod-02.yml
├── playbooks/
│   └── site.yml
└── roles/
    └── app_config/
        ├── defaults/
        │   └── main.yml
        ├── tasks/
        │   └── main.yml
        └── templates/
            └── config.yml.j2
```

Ví dụ này ghi một tệp **cấu hình demo** tại `/etc/ansible-vars-demo/config.yml`, không tự khởi động dịch vụ ứng dụng thật. Mục đích là làm rõ đầu ra sau khi ghép biến và cách kiểm chứng trước khi vận hành nhiều máy.

### 5.2. Inventory của máy đích

`inventories/production/hosts.yml`:

```yaml
---
all:
  children:
    web:
      hosts:
        web-prod-01:
          ansible_host: 192.0.2.61
          ansible_user: deploy
        web-prod-02:
          ansible_host: 192.0.2.62
          ansible_user: deploy
```

Hai IP thuộc dải địa chỉ tài liệu và phải thay bằng máy thử nghiệm được phép quản lý. Để chạy playbook thật, cần Ansible trên control node, kết nối SSH hợp lệ, Python tương thích trên host và quyền nâng cao cho các thao tác dưới `/etc`.

### 5.3. Role defaults: toàn bộ schema nền tảng

`roles/app_config/defaults/main.yml`:

```yaml
---
app_default_config:
  http:
    port: 8080
    tls:
      enabled: false
      certificate: ""
  logging:
    level: info
    format: json
  allowed_cidrs:
    - "10.0.0.0/8"

app_environment_overrides: {}
app_host_overrides: {}
```

Đây là nơi mô tả **schema đầy đủ**, kể cả khóa lồng nhau. Hai dictionary override rỗng giúp các task vẫn chạy được trên môi trường chưa cần tùy biến. Khi inventory bổ sung `app_environment_overrides` hoặc `app_host_overrides`, mục đích là thay từng **lớp override riêng**; chúng không phải các bản sao cùng tên `app_default_config`.

### 5.4. Group vars: lớp thay đổi theo môi trường

`inventories/production/group_vars/web.yml`:

```yaml
---
app_environment_overrides:
  http:
    port: 8443
    tls:
      enabled: true
      certificate: /etc/app/certs/site.crt
  logging:
    level: warning
  allowed_cidrs:
    - "10.20.0.0/16"
```

`app_environment_overrides` chỉ chứa các giá trị production muốn thay. Nó không cần chép lại `logging.format` từ defaults vì `recursive=true` sẽ giữ khóa chưa bị đổi. Trường `allowed_cidrs` trong ví dụ thuộc loại danh sách cần **thay toàn bộ**, nên chọn `list_merge='replace'` rõ ràng.

### 5.5. Host vars: lớp ngoại lệ có lý do

`inventories/production/host_vars/web-prod-02.yml`:

```yaml
---
app_host_overrides:
  http:
    tls:
      certificate: /etc/app/certs/web-prod-02.crt
```

Chỉ `web-prod-02` dùng đường dẫn chứng chỉ khác. Máy `web-prod-01` không có file `host_vars` nên dùng dictionary `app_host_overrides: {}` từ role defaults.

### 5.6. Task: hợp nhất và kiểm tra kết quả

`roles/app_config/tasks/main.yml`:

```yaml
---
- name: Hợp nhất cấu hình theo thứ tự base, environment, host
  ansible.builtin.set_fact:
    app_effective_config: >-
      {{
        app_default_config
        | ansible.builtin.combine(
            app_environment_overrides,
            app_host_overrides,
            recursive=true,
            list_merge='replace'
          )
      }}

- name: Kiểm tra các trường cấu hình tối thiểu
  ansible.builtin.assert:
    that:
      - app_effective_config.http.port is number
      - app_effective_config.http.port >= 1
      - app_effective_config.http.port <= 65535
      - app_effective_config.http.tls.enabled is boolean
      - app_effective_config.allowed_cidrs is sequence
      - app_effective_config.logging.level in ['debug', 'info', 'warning', 'error']
    fail_msg: "Cấu hình hiệu lực không đáp ứng schema tối thiểu"

- name: Tạo thư mục dành cho cấu hình demo
  ansible.builtin.file:
    path: /etc/ansible-vars-demo
    state: directory
    owner: root
    group: root
    mode: "0755"

- name: Ghi cấu hình demo từ dictionary đã hợp nhất
  ansible.builtin.template:
    src: config.yml.j2
    dest: /etc/ansible-vars-demo/config.yml
    owner: root
    group: root
    mode: "0644"
```

`set_fact` tạo biến kết quả **mang tên khác**. Đừng viết `set_fact: app_default_config=...` rồi ghi đè lên chính dữ liệu đầu vào: nó khiến khó lần ngược nguồn và có thể gây bất ngờ về variable precedence trong những task sau.

`assert` kiểm tra schema tối thiểu trước khi ghi file; các điều kiện có thể được mở rộng để kiểm tra kiểu list chi tiết, đường dẫn hoặc business rule. Với dữ liệu chứa bí mật, không debug nguyên dictionary và xem xét `no_log` để tránh lộ giá trị trong thông báo thất bại.

### 5.7. Template và playbook

`roles/app_config/templates/config.yml.j2`:

```jinja2
# Generated by Ansible. Do not edit manually.
{{ app_effective_config | to_nice_yaml(indent=2) }}
```

`to_nice_yaml` kết xuất cấu trúc dữ liệu thành YAML có thể đọc được; đây là ví dụ tệp cấu hình thuần dữ liệu, không phụ thuộc cú pháp riêng của Nginx hay một ứng dụng cụ thể.

`playbooks/site.yml`:

```yaml
---
- name: Quản lý cấu hình demo trên các máy web
  hosts: web
  become: true
  gather_facts: false
  roles:
    - app_config
```

`ansible.cfg` ở gốc dự án:

```ini
[defaults]
roles_path = ./roles
```

Chạy lệnh từ **thư mục gốc dự án** để Ansible tìm đúng role. Hệ thống có thể dùng cấu hình Ansible khác tùy môi trường và thứ tự tìm kiếm, nên trong CI cần cố định working directory hoặc thiết lập đường dẫn rõ ràng.

### 5.8. Kết quả mong đợi của hai máy

Với `web-prod-01`, dictionary hiệu lực là:

```yaml
http:
  port: 8443
  tls:
    enabled: true
    certificate: /etc/app/certs/site.crt
logging:
  level: warning
  format: json
allowed_cidrs:
  - "10.20.0.0/16"
```

Với `web-prod-02`, toàn bộ nội dung trên giữ nguyên **ngoại trừ**:

```yaml
http:
  tls:
    certificate: /etc/app/certs/web-prod-02.crt
```

Đoạn thứ hai chỉ minh họa **khóa khác biệt**, không phải toàn bộ kết quả cuối của `web-prod-02`. Dù host override chỉ ghi một đường dẫn, `recursive=true` giữ lại cổng, cờ TLS, logging và allowed CIDRs từ hai lớp trước.

Không có bước nào trong ví dụ kiểm tra tệp chứng chỉ được trỏ tới có tồn tại hoặc được ứng dụng thật sử dụng; đây là trách nhiệm của role triển khai ứng dụng ở bước tiếp theo.

## 6. Chọn chính sách hợp nhất list theo loại dữ liệu

Không có một giá trị `list_merge` tốt cho mọi trường hợp. Cần quyết định từ **ý nghĩa nghiệp vụ**:

| Loại dữ liệu | Cách bắt đầu nên cân nhắc | Vì sao |
| --- | --- | --- |
| Firewall allowlist, CIDR truy cập, quyền người dùng | `replace` | Mỗi môi trường xác định trọn danh sách, tránh vô tình giữ quyền cũ |
| Danh sách cổng lắng nghe của một dịch vụ | Thường `replace` | Thứ tự và giá trị ảnh hưởng trực tiếp trạng thái mạng |
| Danh sách plugin bổ sung độc lập | `append` hoặc `append_rp` nếu phù hợp | Cho phép môi trường bổ sung phần tử, cần kiểm tra trùng |
| Dãy bước xử lý yêu cầu thứ tự cụ thể | `prepend`/`append` theo đặc tả | Thứ tự phần tử mang ý nghĩa; phải có phép kiểm thử |
| List object có `name`/`id` duy nhất | Dictionary keyed by id hoặc `lists_mergeby` | Các chiến lược list của `combine` không ghép object theo định danh |

Nếu bạn muốn **xóa** một phần tử mặc định, `append` không phải cơ chế xóa. `replace` thường dễ thể hiện một danh sách cuối cùng mới; nếu cần logic “thêm/bớt một số phần tử”, nên thiết kế biến `add_items`/`remove_items` riêng và xây dựng phép biến đổi có kiểm tra, thay vì trông chờ tự suy ra ý định.

**Lưu ý về `null` và dữ liệu thiếu:** một khóa có giá trị `null` ở dictionary ưu tiên cao hơn có thể ghi đè giá trị có ý nghĩa ở bên trái. `combine` không tự coi `null` là “bỏ qua”. Nếu ứng dụng không chấp nhận `null`, cần kiểm tra schema và quyết định rõ liệu người dùng muốn xóa giá trị hay lấy mặc định.

## 7. Cách kiểm tra trước khi áp dụng lên nhiều máy

Bài học về kết hợp biến gắn trực tiếp với mục tiêu vận hành Ansible nhất quán: trước khi thay đổi file, service hay cấu hình hạ tầng, cần biết **giá trị hiệu lực trên từng host**.

### 7.1. Kiểm tra inventory và playbook

Từ thư mục gốc `ansible-config-demo/`:

```bash
# Nhìn thấy nhóm web và danh sách host.
ansible-inventory -i inventories/production/hosts.yml --graph

# Kiểm tra cấu trúc playbook và các nội dung tĩnh liên quan.
ansible-playbook -i inventories/production/hosts.yml \
  playbooks/site.yml --syntax-check

# Xác nhận host được chọn và task mà Ansible có thể liệt kê.
ansible-playbook -i inventories/production/hosts.yml \
  playbooks/site.yml --list-hosts

ansible-playbook -i inventories/production/hosts.yml \
  playbooks/site.yml --list-tasks
```

`--syntax-check` không đánh giá toàn bộ dữ liệu runtime hoặc khẳng định schema cuối hợp lệ. `--list-hosts` không cho biết giá trị dictionary sau hợp nhất. Muốn biết kết quả, cần cho phần tính biến chạy với dữ liệu đúng trên host mục tiêu, chẳng hạn kiểm tra bằng task `assert`/`debug` trên staging.

### 7.2. Xem trước thay đổi và giới hạn host

```bash
ansible-playbook -i inventories/production/hosts.yml \
  playbooks/site.yml \
  --limit web-prod-02 \
  --check --diff
```

`--check` đề nghị module mô phỏng thay đổi; `--diff` có thể cho thấy cấu hình đích khác như thế nào. Ở máy mới, nếu `/etc/ansible-vars-demo` chưa có thì task `file` trong check mode có thể chưa tạo thư mục thật, khiến task `template` sau đó không mô phỏng đầy đủ. Khi gặp trường hợp này, hãy thử trên máy staging có thể khôi phục và kiểm tra nguyên nhân thay vì mặc định kết quả check mode là bảo đảm của lần chạy thật.

Đối với biến nhạy cảm như mật khẩu và token, **không bật diff hoặc debug nguyên cấu hình**. Vault mã hóa biến khi lưu trữ nhưng không tự che dữ liệu nếu template, debug hay module in giá trị ra đầu ra. Cần quản lý khóa giải mã, quyền log và dùng `no_log: true` khi phù hợp.

### 7.3. Xác minh giá trị cuối mà không đoán

Trong môi trường thử nghiệm **không chứa bí mật**, có thể tạm bổ sung vào role một task debug sau `set_fact`:

```yaml
- name: Quan sát cấu hình đã hợp nhất trong môi trường thử nghiệm
  ansible.builtin.debug:
    var: app_effective_config
```

Đoạn này là **hướng dẫn bổ sung khi thử nghiệm**, không tự được thêm vào role ở ví dụ gốc. Khi triển khai thực tế, kiểm tra theo schema/hậu điều kiện thường phù hợp hơn việc lưu toàn bộ dữ liệu vào pipeline log. Có thể kiểm tra cổng, tên khóa hoặc fingerprint của bản cấu hình không nhạy cảm, và xác minh dịch vụ phản hồi đúng sau áp dụng.

### 7.4. Kiểm tra độ lặp lại

Sau lần chạy thật thành công trên một máy thử nghiệm, chạy lại cùng cấu hình. Task `template` thường báo không đổi nếu file đã khớp nội dung và metadata. Nếu lần nào cũng báo `changed`, cần điều tra nguồn dữ liệu có không ổn định, thứ tự danh sách biến động, template kết xuất timestamp ngẫu nhiên hoặc file bị sửa ngoài Ansible. Đó là các nguyên nhân **configuration drift** hoặc build cấu hình thiếu tính xác định.

## 8. Những lỗi thiết kế và cách khắc phục

| Hiện tượng | Nguyên nhân có thể | Cách khắc phục |
| --- | --- | --- |
| Override cổng làm mất khóa TLS hoặc logging | Cùng tên dictionary được ghi đè theo variable precedence | Tách tên `base`/`overrides` và dùng `combine(recursive=true)` |
| Dùng `combine` nhưng mất khóa con | Quên `recursive=true` nên chỉ ghép nông | Bổ sung `recursive=true`, kiểm tra kiểu dữ liệu hai phía |
| List được nối thêm dù chỉ muốn thay toàn bộ | Dùng `list_merge='append'`/`append_rp` | Chọn `replace` theo đặc tả và so sánh output |
| List có hai user cùng `name` nhưng khác `role` | Tưởng `append_rp` hợp nhất object theo định danh | Chuyển sang dictionary keyed by `name` hoặc dùng filter chuyên dụng |
| Đặt `hash_behaviour=merge` rồi hành vi khác giữa dự án | Phụ thuộc vào cơ chế merge toàn cục và cách nguồn biến được nạp | Trả về mặc định `replace`, ghép rõ tại một biểu thức |
| Host có cấu hình khác dù cùng role | Có override ở `host_vars`, play vars, `set_fact` hoặc extra vars | Kiểm tra các nguồn biến của host, bỏ khai báo trùng/khó theo dõi |
| Dictionary cuối chứa `null` hoặc sai kiểu list/scalar | Dữ liệu đầu vào không đúng schema; merge không tự sửa kiểu | Kiểm tra bằng `assert`, phân biệt thiếu dữ liệu với ý định xóa |
| Template lúc nào cũng `changed` | Kết xuất không ổn định hoặc có nguồn dữ liệu thay đổi | So sánh diff có kiểm soát, bỏ giá trị ngẫu nhiên, chuẩn hóa thứ tự |
| Task debug/diff làm lộ bí mật | In toàn bộ dictionary hoặc template nhạy cảm | Giới hạn log, dùng Vault/secret manager và `no_log` theo yêu cầu |
| Chạy production nhưng thấy giá trị dev | Chọn nhầm inventory, biến môi trường hoặc extra vars | Xem `--list-hosts` và kiểm tra giá trị hiệu lực trên máy thử nghiệm |

Một biểu thức merge đúng về kỹ thuật vẫn có thể sai về **chính sách cấu hình**. Ví dụ, giữ lại subnet cũ trong allowlist khi chuyển môi trường là kết quả đúng của `append` nhưng có thể trái yêu cầu bảo mật. Vì thế đội ngũ nên ghi rõ tại nơi khai báo biến: loại list đó được phép **thay**, **nối** hay **ghép theo khóa định danh**.

## 9. Bài tập tự kiểm tra

**Bài 1 — Ghi đè ngầm.** Cho `group_vars/all.yml` khai báo `site_config: {server: {port: 80, tls: false}, log: info}` và `group_vars/web.yml` khai báo `site_config: {server: {port: 443}}`. Khi dùng hành vi mặc định, các khóa `tls` và `log` có được tự giữ lại không? Hãy giải thích cơ chế.

**Bài 2 — Shallow và deep merge.** Với `base = {'a': {'x': 1, 'y': 2}, 'b': 3}` và `patch = {'a': {'y': 9}}`, hãy viết kết quả của `base | combine(patch)` và `base | combine(patch, recursive=true)`.

**Bài 3 — Chọn chính sách list.** Có `base = [web, metrics]` và `patch = [metrics, admin]`. Tính kết quả theo `replace`, `append` và `append_rp`. Nếu danh sách là allowlist truy cập production, bạn ưu tiên chiến lược nào? Vì sao?

**Bài 4 — List object theo ID.** Một list chứa `{name: deploy, role: reader}`; lớp override chứa `{name: deploy, role: admin}`. Vì sao `append_rp` không tự cập nhật role? Hãy đề xuất cấu trúc dữ liệu khác.

**Bài 5 — Ghép ba lớp.** Sử dụng `app_default_config`, `app_environment_overrides` và `app_host_overrides` ở ví dụ. Hãy viết biểu thức cho ra cấu hình cuối, giải thích thứ tự ưu tiên và chỉ ra các trường của `web-prod-02`.

**Bài 6 — Kiểm soát trước khi chạy.** Bạn chuẩn bị triển khai 50 host qua inventory động. Nêu cách xác nhận host đích, kiểm tra schema/giá trị hiệu lực, thử trên một host và tránh in secrets trong diff/log. Tại sao `--syntax-check` chưa đủ?

**Gợi ý đối chiếu:** (1) không, dictionary cùng tên bị thay toàn bộ bởi nguồn ưu tiên cao theo mặc định. (2) merge nông cho `a: {y: 9}` và `b: 3`; merge sâu giữ `a.x=1`, đổi `a.y=9`. (3) lần lượt `[metrics, admin]`, `[web, metrics, metrics, admin]`, `[web, metrics, admin]`; allowlist thường nên `replace` nếu muốn quyền được xác định trọn vẹn. (4) hai object khác nhau nên không loại bỏ nhau; dùng dictionary keyed by `name` hoặc `lists_mergeby`. (5) `base | combine(env, host, recursive=true, list_merge='replace')`; host `web-prod-02` khác ở đường dẫn certificate, các trường khác giữ đúng môi trường. (6) kiểm tra inventory, `--list-hosts`, dùng `assert` trên dữ liệu cuối, hạn chế `--limit`, chạy thử và bảo vệ secret; cú pháp không đánh giá đầy đủ trạng thái runtime.

## Tài liệu tham khảo

- [Ansible builtin combine filter](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/combine_filter.html): các tham số `recursive` và `list_merge`.
- [Using filters to manipulate data](https://docs.ansible.com/projects/ansible-core/2.19/playbook_guide/playbooks_filters.html): ví dụ kết hợp dictionary và list.
- [Ansible configuration: hash_behaviour](https://docs.ansible.com/projects/ansible/latest/reference_appendices/config.html): lý do nên tránh merge toàn cục trong dự án mới.
- [community.general.lists_mergeby](https://docs.ansible.com/projects/ansible/latest/collections/community/general/lists_mergeby_filter.html): ghép list các dictionary theo khóa định danh.
- [Ansible variable precedence](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html): quy tắc ưu tiên cấu hình và biến.

## Tổng kết

Trong Ansible, **ghi đè biến** và **hợp nhất dữ liệu** là hai hành vi khác nhau. Mặc định, định nghĩa dictionary cùng tên từ nguồn có độ ưu tiên cao có thể làm mất cả những khóa con của định nghĩa trước. Để cấu hình nhiều môi trường nhất quán, hãy giữ **default**, **environment override** và **host override** ở các biến riêng, rồi ghép chúng tại một vị trí rõ ràng với `ansible.builtin.combine`. Chỉ định `recursive` và `list_merge` theo ý nghĩa của dữ liệu, đặc biệt với danh sách quyền truy cập và list các object. Kiểm tra cấu trúc dữ liệu cuối, giới hạn host, dùng check mode có hiểu biết và xác minh hậu điều kiện sẽ biến việc kết hợp biến thành thao tác có chủ đích, dễ review và an toàn hơn khi vận hành hạ tầng ở quy mô lớn.
