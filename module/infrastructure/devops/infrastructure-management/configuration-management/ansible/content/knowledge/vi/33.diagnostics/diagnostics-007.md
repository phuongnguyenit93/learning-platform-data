# Xử lý undefined variable, biểu thức điều kiện và lỗi template trong Ansible

## 1. Vì sao lỗi biến và Jinja2 thường khó chẩn đoán?

Trong quản lý cấu hình hạ tầng bằng Ansible, **inventory** quyết định host và biến theo môi trường; **playbook/role** dùng các biến đó để chọn task và mô tả trạng thái mong muốn; **Jinja2** biến dữ liệu thành tham số module hoặc nội dung file. Một tên biến sai, dữ liệu có kiểu không mong đợi, hoặc biểu thức điều kiện viết sai có thể làm task bị bỏ qua, gửi cấu hình sai đến nhiều máy hoặc khiến playbook thất bại trước khi kịp kết nối.

Ví dụ trong inventory, người vận hành khai báo `app_enabled: "false"` (chuỗi), nhưng playbook dùng điều kiện không chuyển kiểu. Một task có thể chạy ngoài ý muốn. Hoặc template dùng `database['password']` dù biến được khai báo thực tế là `db_credentials`, khiến Ansible báo biến chưa được định nghĩa và không tạo file. Các lỗi tương tự xuất hiện khi role được tái sử dụng giữa staging, production và những host có cấu trúc biến khác nhau.

Bài học thuộc chương **Chẩn đoán** trong lộ trình Ansible; mục tiêu là:

- Đọc đúng thông báo lỗi `'variable' is undefined` và tìm **nguồn biến cần có**.
- Phân biệt **undefined**, `null`, chuỗi rỗng, số `0`, `false` và một khóa dictionary không tồn tại.
- Sử dụng `is defined`, `is undefined`, `default`, `mandatory`, `omit`, `assert` để xác định rõ dữ liệu tùy chọn và bắt buộc.
- Viết điều kiện `when`, `failed_when`, `changed_when` an toàn, phân biệt chuỗi với boolean và số.
- Chẩn đoán lỗi cú pháp YAML, render template, sai kiểu dữ liệu, sai đường dẫn template và lỗi `validate`.
- Dùng `ansible-inventory`, `ansible-doc`, `debug`, `type_debug`, `--syntax-check`, `--check --diff` mà không làm lộ secret.
- Xây dựng một lab trên `localhost` để tái hiện, giải thích và sửa lỗi.

Các ví dụ giả định controller Linux có `ansible-core`, Python 3 và quyền tạo file trong `/tmp`. Không cần kết nối cloud hoặc sửa production.

## 2. Nhìn lỗi theo đúng tầng: parser, biến, điều kiện hay module

Khi Ansible báo task failed, bước đầu tiên là xác định **lỗi ở tầng nào**, vì mỗi tầng cần cách kiểm tra khác nhau.

| Triệu chứng | Tầng có thể lỗi | Ví dụ | Cách kiểm chứng đầu tiên |
| --- | --- | --- | --- |
| `Syntax Error while loading YAML` | YAML parser | Bỏ dấu quote quanh `{{ app_path }}` ở đầu giá trị YAML. | `ansible-playbook --syntax-check`, kiểm tra dòng và thụt lề. |
| `'app_port' is undefined` | Biến / Jinja rendering | Template dùng biến không có trong scope của host. | `debug: var`, inventory hostvars, role defaults/vars. |
| `dict object has no attribute 'port'` | Dữ liệu lồng nhau | `app_config.port` nhưng dictionary không có key `port`. | `debug: var=app_config` (chỉ khi không có secret), `is defined`. |
| `The conditional check ... failed` | Biểu thức điều kiện | Sai toán tử, sai type, dùng tên biến không tồn tại. | Tách điều kiện và thử bằng `debug: var` hoặc `assert`. |
| Task bị `skipping` | `when` trả false / scope | Dữ liệu là `"false"` và cách ép kiểu chưa đúng. | Kiểm tra giá trị và kiểu dữ liệu, `--list-hosts`, tag. |
| `template error while templating string` | Jinja syntax/filter/test | Đóng/mở `{% if %}` sai hoặc filter không tồn tại. | Đọc file `.j2` và kiểm tra phần template được báo. |
| `Could not find or access '...j2'` | Đường dẫn source trên controller | `src` sai hoặc template không nằm trong role. | Kiểm tra layout role và đường dẫn `src`. |
| `validation failed` | Công cụ kiểm tra nội dung render | File tạm được tạo nhưng lệnh `validate` báo JSON/Nginx sai. | Kiểm tra nội dung dự kiến trong lab và lệnh validation. |
| `Permission denied` | Host/remote file/module | User không có quyền ghi `dest`. | Kiểm tra owner/mode và `become`, không sửa biến mù quáng. |
| `UNREACHABLE` | Kết nối SSH/WinRM | Sai host, khóa, cổng hoặc firewall. | Kiểm tra inventory connection, mạng và auth trước Jinja. |

Một lỗi template có thể xuất hiện khi Ansible đang xử lý tham số **trên controller**, trước khi module được gửi xuống host. Vì vậy không nên mặc định mọi lỗi có task name là lỗi của máy đích.

```mermaid
flowchart TD
    A["Playbook lỗi hoặc task bị skip bất thường"] --> B{"YAML parse được?"}
    B -->|"Không"| C["Sửa YAML, quote và indent"]
    B -->|"Có"| D{"Host/inventory và biến đúng?"}
    D -->|"Không"| E["Kiểm tra scope, precedence, defined/default"]
    D -->|"Có"| F{"when / failed_when đúng type?"}
    F -->|"Không"| G["Chuyển kiểu, tách điều kiện, debug an toàn"]
    F -->|"Có"| H{"Jinja render được?"}
    H -->|"Không"| I["Sửa biểu thức/filter/template path"]
    H -->|"Có"| J{"Module/validate/target chạy được?"}
    J -->|"Không"| K["Kiểm tra quyền, dependency, nội dung file"]
    J -->|"Có"| L["Assert hậu điều kiện và idempotency"]
```

**Quy tắc chẩn đoán:** sửa lỗi từ **đầu vào và logic** trước khi tăng quyền, tắt validation hoặc bỏ qua kết quả thất bại. Một `default` đặt bừa bãi có thể làm playbook chạy “xanh” nhưng cấu hình sai production.

## 3. Undefined khác null, empty, false và zero

Một biến **undefined** nghĩa là Ansible/Jinja không tìm thấy tên biến/thuộc tính được yêu cầu trong scope. Nó **không** tương đương với biến đã có nhưng chứa `null`, `""`, `false`, `0`, `[]` hoặc `{}`.

```yaml
---
vars:
  app_name: ""         # Defined, chuỗi rỗng
  app_enabled: false    # Defined, boolean false
  app_count: 0         # Defined, integer 0
  app_options: {}      # Defined, dictionary rỗng
  optional_value: null # Defined, giá trị None/null
  # app_port chưa được khai báo: undefined
```

Dùng Jinja2 tests:

```yaml
- name: Phân biệt các trạng thái
  ansible.builtin.debug:
    msg:
      - "app_name defined={{ app_name is defined }}"
      - "app_name length={{ app_name | length }}"
      - "app_enabled false={{ app_enabled is false }}"
      - "app_count zero={{ app_count == 0 }}"
      - "optional_value none={{ optional_value is none }}"
      - "app_port undefined={{ app_port is undefined }}"
```

Bảng quyết định:

| Giá trị thực tế | `is defined` | `is none` | `default('x')` | `default('x', true)` |
| --- | --- | --- | --- | --- |
| Không tồn tại | false | Không nên truy cập trực tiếp nếu chưa guard | `x` | `x` |
| `null` | true | true | Giữ `None` | `x` |
| `""` | true | false | Giữ `""` | `x` |
| `false` | true | false | Giữ `false` | `x` |
| `0` | true | false | Giữ `0` | `x` |
| `[]` hoặc `{}` | true | false | Giữ list/dict rỗng | `x` |
| `"hello"` | true | false | Giữ `hello` | Giữ `hello` |

Tham số thứ hai của filter `default` được minh họa bằng `true` để sử dụng fallback cả khi giá trị đã định nghĩa nhưng *falsey*. Đừng đặt nó một cách máy móc: số `0` có thể là giá trị hợp lệ, và `false` có thể biểu thị yêu cầu tắt tính năng.

## 4. Tìm xem biến phải được khai báo từ đâu

Một câu báo `'service_port' is undefined` mới chỉ nói **giá trị thiếu tại điểm được sử dụng**. Nó chưa cho biết vì sao thiếu. Biến có thể đến từ:

- `roles/<role>/defaults/main.yml`: giá trị tùy chọn với độ ưu tiên thấp, phù hợp đặt default có ý nghĩa.
- `roles/<role>/vars/main.yml`: cấu hình role ưu tiên cao hơn defaults, ít phù hợp cho tham số người dùng cần ghi đè dễ dàng.
- `inventories/staging/group_vars/all.yml`, `group_vars/webservers.yml`: biến cho nhóm/môi trường.
- `host_vars/<inventory_hostname>.yml`: dữ liệu riêng từng host, có thể ghi đè nhóm.
- `vars` trong play, block, task hoặc `vars_files`: biến trong phạm vi khai báo tương ứng.
- `set_fact`: biến được tính khi play chạy, có mặt **sau** task đã đặt fact.
- `register`: kết quả task, có thể mang `rc`, `stdout`, `results`, `failed` hoặc `skipped` tùy tác vụ.
- Facts từ `gather_facts: true` hoặc `ansible.builtin.setup`: trạng thái hệ thống.
- Extra vars `-e`: độ ưu tiên rất cao; hữu ích khi thử nghiệm nhưng có thể che thiếu biến trong inventory thật.

Một cấu trúc rõ ràng cho lab:

```text
diagnostics-lab/
├── inventory/
│   ├── hosts.yml
│   ├── group_vars/
│   │   └── all.yml
│   └── host_vars/
│       └── web01.yml
├── playbooks/
│   └── inspect.yml
└── templates/
    └── app.json.j2
```

`inventory/hosts.yml`:

```yaml
---
all:
  children:
    webservers:
      hosts:
        web01:
          ansible_host: 192.0.2.21
```

`inventory/group_vars/all.yml`:

```yaml
---
app_name: catalog
app_port: 8080
app_enabled: true
```

`inventory/host_vars/web01.yml`:

```yaml
---
app_port: 8081
```

Khi dùng inventory trên, host `web01` có `app_port=8081` do host var ghi đè group var tương ứng. Đây là IP tài liệu, không phải máy có thể SSH thật.

Để nhìn biến hiệu lực theo một host:

```bash
ansible-inventory -i inventory/hosts.yml --graph

# Có thể xuất dữ liệu nhạy cảm: chỉ dùng trong môi trường được phép.
ansible-inventory -i inventory/hosts.yml \
  --host web01
```

**Chú ý:** `ansible-inventory --host` chỉ hiển thị dữ liệu inventory mà công cụ tải được, không có mọi biến được sinh thêm trong khi playbook đang thực thi như `set_fact` hoặc kết quả `register`. Một số giá trị cần kiểm tra bên trong play. Đừng xuất toàn bộ hostvars của production ra log chung.

### 4.1. Variable precedence không phải lỗi của Jinja2

Nếu biến **có khai báo nhưng không đúng giá trị**, hãy kiểm tra precedence. Ví dụ một play viết:

```yaml
vars:
  app_port: 9000
```

Thì nó có thể ghi đè `app_port` của `group_vars` theo thứ tự ưu tiên của Ansible. Extra vars `-e app_port=9999` thường ghi đè tất cả những nơi này. Không suy đoán giá trị cuối chỉ vì tìm thấy một dòng trong `group_vars/all.yml`.

Trong role dùng nhiều lần, `vars` có thể được truyền vào lúc gọi role và ghi đè defaults:

```yaml
roles:
  - role: myorg.web_app
    vars:
      app_port: 8082
```

Hãy định nghĩa **một nơi ưu tiên** cho mỗi biến cấu hình quan trọng, sử dụng namespace/tên rõ và chỉ override khi có chủ đích. Nếu có nhiều nguồn, ghi nhận nơi cuối cùng thắng theo chính sách biến của project.

### 4.2. Lỗi do host context

`inventory_hostname` là tên host trong inventory; `ansible_host` có thể là địa chỉ kết nối. Đường dẫn `host_vars` cần khớp tên host inventory, không mặc định khớp IP hoặc FQDN thật nếu hai giá trị khác nhau.

Biến host khác có thể được truy cập qua `hostvars`:

```yaml
- name: Đọc biến của một host khác khi đã tồn tại
  ansible.builtin.debug:
    msg: "{{ hostvars['web01']['app_port'] }}"
  when:
    - "'web01' in hostvars"
    - hostvars['web01']['app_port'] is defined
```

Không giả định facts của host khác đã có: khi `gather_facts: false`, facts như OS family có thể chưa được thu thập, trừ khi có cache hợp lệ hoặc task `setup` chạy trước. Khi play có nhiều nhóm, kiểm tra thật sự host đang tồn tại trong inventory.

## 5. Required variable phải thất bại rõ, optional variable mới nên dùng default

Một chiến lược tốt là phân loại đầu vào:

- **Bắt buộc:** thông tin phải đến từ người triển khai/secret manager/inventory; thiếu phải fail trước khi sửa host.
- **Tùy chọn:** có giá trị mặc định an toàn và phù hợp mọi môi trường role được dùng.
- **Tính toán:** chỉ xuất hiện sau task/fact hoặc logic parse; cần kiểm tra thời điểm dùng.

Ví dụ `db_host` bắt buộc và `db_port` tùy chọn:

```yaml
- name: Kiểm tra dữ liệu đầu vào trước khi áp dụng cấu hình
  ansible.builtin.assert:
    that:
      - db_host is defined
      - db_host | default('', true) | string | trim | length > 0
      - db_port | default(5432) | int > 0
      - db_port | default(5432) | int < 65536
    fail_msg: "Thiếu db_host hoặc db_port không hợp lệ."
```

Task này dùng `default('')` **chỉ để làm phép kiểm tra an toàn**, không tự điền hostname thật. Khi thiếu `db_host`, Ansible dừng sớm thay vì ghi một file database trỏ tới endpoint sai. Nếu `db_host` có giá trị secret (chẳng hạn URL nhúng mật khẩu), tránh in ra log.

Filter `mandatory` có thể dùng ở nơi cần fail ngay nếu một biến undefined, nhất là khi dự án có cấu hình không fail với undefined:

```yaml
- name: Yêu cầu biến bắt buộc có mặt
  ansible.builtin.debug:
    msg: "Đã khai báo DB host={{ db_host | mandatory }}"
```

**Không dùng mẫu `debug` ở trên cho mật khẩu hoặc secret**; nó chỉ minh họa filter với giá trị không nhạy cảm. `mandatory` kiểm tra **có định nghĩa** chứ không thay thế kiểm tra chuỗi rỗng, giá trị null hoặc format hợp lệ. `assert` rõ ràng phù hợp hơn cho việc kiểm tra schema/điều kiện phức tạp.

### 5.1. Role defaults

Khi một role có giá trị mặc định hợp lý, đặt trong `roles/myorg.web_app/defaults/main.yml` (nếu dùng role directory tên đúng theo quy ước project):

```yaml
---
web_listen_port: 8080
web_tls_enabled: false
web_allowed_hosts: []
```

Nếu người dùng không khai báo `web_listen_port`, role có giá trị an toàn có thể dự đoán. Không mặc định credentials production, tên database production hoặc token vào `defaults/main.yml`. Với secret bắt buộc, dùng `assert` và Vault/secret manager.

## 6. `default`: bảo vệ đầu vào mà không che lỗi

Filter `default` của Jinja2 là công cụ hữu ích nhất khi một biến **thật sự tùy chọn**:

```yaml
- name: Sử dụng default cho tùy chọn log level
  ansible.builtin.debug:
    msg: "{{ app_log_level | default('info') }}"
```

Nếu `app_log_level` undefined, kết quả là `info`; nếu biến có giá trị `"debug"`, kết quả là `debug`.

Trường hợp hay gây lỗi:

```yaml
# Đúng khi false là một giá trị hợp lệ.
enabled: "{{ requested_enabled | default(false) | bool }}"

# Cẩn thận: true có nghĩa dùng fallback cả khi false/0/chuỗi rỗng.
port: "{{ requested_port | default(8080, true) | int }}"
```

Nếu `requested_port=0` có ý nghĩa riêng như “chọn port động”, mẫu thứ hai âm thầm thay bằng 8080. Hãy thiết kế giá trị thiếu và giá trị đặc biệt khác nhau.

### 6.1. Dictionary lồng nhau

Với dữ liệu:

```yaml
app_config:
  database:
    host: db.internal.example
```

Có thể đọc một key tùy chọn an toàn:

```yaml
- name: Lấy port DB tùy chọn
  ansible.builtin.debug:
    msg: >-
      {{ (app_config | default({})).get('database', {}).get('port', 5432) }}
```

Cách này giả định `app_config` và `database` (nếu có) đều là dictionary. Nếu một bên chứa `null` hoặc chuỗi, `.get` có thể lỗi; cần validate schema trước khi thao tác. Trên Ansible/Jinja hiện đại, chuỗi truy cập lồng nhau như `app_config.database.port | default(5432)` thường có thể fallback khi thuộc tính chưa có, nhưng **đừng dựa vào default để biến dữ liệu sai kiểu thành hợp lệ**.

Một cách rõ hơn cho schema chặt:

```yaml
- name: Kiểm tra cấu trúc app_config
  ansible.builtin.assert:
    that:
      - app_config is defined
      - app_config is mapping
      - app_config['database'] is defined
      - app_config['database'] is mapping
      - app_config['database']['host'] is defined
```

Dùng dấu ngoặc vuông để truy cập dictionary, nhất là khi tên key trùng method/attribute như `items`, `keys`, `values`, `update`. Ví dụ `data['items']` rõ ràng hơn `data.items`, vì biểu thức sau có thể trỏ tới method của dictionary.

## 7. `omit`: bỏ tham số module, không phải giá trị cấu hình chung

Khi module có tùy chọn và bạn không muốn gửi tham số đó nếu biến không tồn tại, dùng `default(omit)`:

```yaml
- name: Tạo user với shell tùy chọn
  ansible.builtin.user:
    name: "{{ service_user_name }}"
    shell: "{{ service_user_shell | default(omit) }}"
    state: present
```

Nếu `service_user_shell` không khai báo, Ansible bỏ hẳn tham số `shell`, để module/hệ thống áp dụng hành vi mặc định. Điều này **khác** gửi chuỗi `""` hoặc giá trị `null`.

Không dùng `omit` làm chuỗi để ghi vào file JSON/template. `omit` là marker đặc biệt cho tham số module. Nếu phải kết hợp filter sau default, Ansible khuyến nghị dùng mẫu như `default(None) | some_filter or omit` trong những tình huống cụ thể, nhưng mẫu đó có thể bỏ nhầm những giá trị falsey hợp lệ. Hãy giữ logic đơn giản hoặc dùng hai task/`when` riêng khi ý nghĩa “bỏ” thật sự quan trọng.

**Ví dụ nguy hiểm:** đặt `password: "{{ secret | default('changeme') }}"` cho tài khoản production để tránh lỗi undefined. Khi secret manager không cấp biến, playbook có thể tạo password yếu thay vì dừng. Bắt buộc phải fail và khắc phục nguồn secret.

## 8. `undef()`: chủ động vô hiệu hóa giá trị kế thừa

Ansible có hàm Jinja2 `undef()` (được thêm từ ansible-core 2.12) để biểu thị một biến undefined, đặc biệt khi muốn vô hiệu hóa một giá trị từ scope có độ ưu tiên thấp hơn.

Ví dụ minh họa:

```yaml
- name: Chạy với biến credential bị vô hiệu hóa trong block
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    api_credential: "PLACEHOLDER_LAB_ONLY"

  tasks:
    - name: Ví dụ biến trong block
      block:
        - name: Chứng minh biến đã undefined
          ansible.builtin.assert:
            that:
              - api_credential is undefined
      vars:
        api_credential: "{{ undef('Credential khối này không được kế thừa') }}"
```

Mẫu này chỉ minh họa **semantics của `undef()`**, không phải cơ chế xoay hoặc xóa secret đã bị lộ. Khi tổ chức thay đổi credential, vẫn cần thu hồi, xoay token và xem quyền truy cập thực.

Không dùng `undef()` như cách sửa phổ biến cho lỗi typo hoặc source inventory sai. Nó dành cho các trường hợp có chủ đích về scope và precedence. Nếu muốn biết một biến đến từ đâu, hãy kiểm tra role defaults, host/group vars, play vars và extra vars thay vì xóa nó.

## 9. `when` là biểu thức Jinja2, không dùng thêm `{{ }}`

Trong Ansible, tham số `when` được đánh giá như **biểu thức Jinja2 thô**. Đây là khác biệt quan trọng so với chuỗi template trong `msg` hoặc `dest`.

Viết đúng:

```yaml
- name: Chạy cấu hình khi feature được bật
  ansible.builtin.debug:
    msg: "Feature đã bật"
  when: feature_enabled | bool
```

Không nên viết:

```yaml
# Sai thông lệ: không đặt {{ }} bên trong when.
- name: Mẫu cần sửa
  ansible.builtin.debug:
    msg: "Feature đã bật"
  when: "{{ feature_enabled }}"
```

Cách thứ hai có thể gây cảnh báo về conditional chứa templating delimiter hoặc lỗi tùy giá trị/version. Hãy viết điều kiện trực tiếp, sử dụng ngoặc nếu cần nhóm phép toán.

Với `changed_when` và `failed_when` cũng tương tự: viết biểu thức, **không** bọc trong `{{ }}`.

### 9.1. Biểu thức đơn, and/or/not và danh sách điều kiện

```yaml
- name: Chỉ chạy khi đã bật và cổng hợp lệ
  ansible.builtin.debug:
    msg: "Cho phép cấu hình dịch vụ"
  when:
    - app_enabled | default(false) | bool
    - (app_port | default(0) | int) >= 1024
    - (app_port | default(0) | int) <= 65535
```

Một **list** ở `when` có ý nghĩa tất cả điều kiện đều phải đúng, tương đương logical `and`. Nếu muốn `or`, dùng biểu thức:

```yaml
- name: Chạy cho hai môi trường được phép
  ansible.builtin.debug:
    msg: "Có thể chạy tác vụ"
  when: environment_name in ['staging', 'lab']
```

Hoặc kết hợp:

```yaml
- name: Chỉ cho phép bảo trì khi được phê duyệt
  ansible.builtin.debug:
    msg: "Maintenance gate passed"
  when: >
    (environment_name == 'lab' or environment_name == 'staging')
    and (maintenance_approved | default(false) | bool)
```

`when: >` là YAML folded scalar; Ansible nhận biểu thức Jinja2 sau khi YAML xử lý, không có double curly braces. Tránh diễn đạt dài, khó review với nhiều `and`/`or` không có ngoặc.

### 9.2. Bảo vệ trường hợp undefined trước khi so sánh

Một điều kiện có thể fail ngay nếu tham chiếu tới biến không có:

```yaml
# Lỗi khi app_enabled không tồn tại (tùy version/cấu hình strict undefined).
when: app_enabled

# An toàn khi đây là biến tùy chọn.
when: app_enabled | default(false) | bool

# Chỉ dùng nếu biến bắt buộc phải có (không nên thay bằng skip).
when: app_enabled is defined and (app_enabled | bool)
```

Nếu `app_enabled` là **bắt buộc**, nên chạy `ansible.builtin.assert` trước và báo lỗi rõ ràng, thay vì dùng default false làm task âm thầm skip.

### 9.3. Chuỗi `"false"` không phải boolean false

Dữ liệu từ extra vars dạng `-e flag=false` hoặc hệ thống CI thường là **chuỗi**. Với logic boolean, dùng kiểu YAML đúng (`true`/`false` không quote) hoặc filter `bool`.

```yaml
vars:
  service_enabled: "false"  # Chuỗi
  service_paused: false     # Boolean YAML

tasks:
  - name: Diễn giải đúng biến dạng chuỗi
    ansible.builtin.debug:
      msg: "Chỉ chạy khi enabled thật"
    when: service_enabled | bool

  - name: Chạy khi dịch vụ không bị paused
    ansible.builtin.debug:
      msg: "Dịch vụ không bị paused"
    when: not service_paused
```

Task đầu **bị skip** vì `"false" | bool` là false. Task sau chạy vì `service_paused` là boolean false. Không dùng `when: service_enabled == "true"` nếu nguồn có thể gửi `"True"`, `"yes"` hoặc kiểu boolean; xác định contract dữ liệu trước.

Filter `bool` chỉ nên dùng cho dạng giá trị boolean được Ansible hỗ trợ. Chuỗi lạ như `"enabled-for-sure"` không nên coi là true; hãy validate input thuộc danh sách giá trị được phép rồi mới chuyển kiểu:

```yaml
- name: Xác nhận biến bật tắt thuộc tập cho phép
  ansible.builtin.assert:
    that:
      - service_enabled | string | lower in ['true', 'false', 'yes', 'no', '1', '0']
    fail_msg: "service_enabled phải là giá trị boolean hợp lệ."
```

Chính sách ngặt về kiểu dữ liệu đôi khi yêu cầu `service_enabled is boolean` nếu đầu vào phải là YAML boolean thật. Chọn **một quy ước đầu vào** nhất quán, tránh đổi giữa chuỗi và boolean tùy người chạy.

### 9.4. So sánh số phải chuyển kiểu

```yaml
vars:
  app_port: "8080"

tasks:
  - name: Kiểm tra port thuộc khoảng TCP hợp lệ
    ansible.builtin.assert:
      that:
        - (app_port | int) >= 1
        - (app_port | int) <= 65535
```

Không dùng phép so sánh string như `"100" > "20"` để suy ra giá trị số lớn hơn; so sánh từ điển có thể cho kết quả khác. Với dữ liệu quan trọng, nên validate là số nguyên hợp lệ trước khi dùng `int`, vì ép kiểu có thể trả giá trị fallback không như mong đợi.

## 10. Các điều kiện phụ thuộc facts, register và loop

### 10.1. `gather_facts: false` khiến facts chưa chắc tồn tại

Ví dụ:

```yaml
- name: Sai giả định rằng facts luôn có
  hosts: all
  gather_facts: false

  tasks:
    - name: Task phụ thuộc OS
      ansible.builtin.debug:
        msg: "Debian family"
      when: ansible_facts['os_family'] == 'Debian'
```

Với host chưa có fact cache và play chưa chạy `setup`, `ansible_facts['os_family']` không tồn tại. Thay vì dùng `default('Debian')` khiến mọi host bị coi là Debian, hãy bật fact gathering hoặc thu thập rõ ràng:

```yaml
- name: Thu thập facts rồi chọn module phù hợp
  hosts: all
  gather_facts: true

  tasks:
    - name: Kiểm tra hệ điều hành
      ansible.builtin.assert:
        that:
          - ansible_facts['os_family'] is defined
        fail_msg: "Không lấy được thông tin os_family."

    - name: Chỉ chạy task cho Debian family
      ansible.builtin.debug:
        msg: "Host dùng Debian family"
      when: ansible_facts['os_family'] == 'Debian'
```

Đối với bootstrap host chưa có Python, có thể cần `gather_facts: false` lúc đầu và dùng `raw` để chuẩn bị interpreter, **sau đó** chạy `ansible.builtin.setup` trong play riêng. Đừng giải quyết thiếu facts bằng cách đoán hệ điều hành production.

### 10.2. `register` có thể tồn tại khi task skipped

Một task `register` ghi kết quả, nhưng cấu trúc phụ thuộc loại module và việc task có thực sự chạy hay không. Với task bị skip, có thể có `skipped: true` nhưng không có `rc` hoặc `stdout`. Vì thế:

```yaml
- name: Chạy kiểm tra chỉ khi có phép thử
  ansible.builtin.command:
    argv:
      - /usr/bin/test
      - -f
      - /tmp/diagnostics-lab-marker
  register: marker_check
  changed_when: false
  failed_when: false
  when: perform_marker_check | default(false) | bool

- name: In khi phép thử thực sự chạy và tìm thấy file
  ansible.builtin.debug:
    msg: "Marker file có tồn tại"
  when:
    - marker_check is defined
    - marker_check is not skipped
    - (marker_check.rc | default(1) | int) == 0
```

Ở đây `failed_when: false` chỉ phù hợp vì `test -f` trả mã khác 0 để **biểu thị file không tồn tại**, một nhánh trạng thái được dự kiến. Đừng áp dụng `failed_when: false` lên các task cài gói hoặc cập nhật cấu hình để che lỗi thật.

### 10.3. `when` trong loop được đánh giá riêng cho từng phần tử

```yaml
- name: Chỉ xử lý service đã enabled
  ansible.builtin.debug:
    msg: "Triển khai {{ item['name'] }}"
  loop: "{{ services | default([]) }}"
  when: item['enabled'] | default(false) | bool
```

Ví dụ data:

```yaml
services:
  - name: api
    enabled: true
  - name: batch
    enabled: false
```

Chỉ phần tử `api` chạy. Nếu danh sách `services` undefined, `default([])` khiến toàn loop bỏ qua; đây là lựa chọn hợp lý **nếu services là tham số tùy chọn**. Nếu bắt buộc có ít nhất một service, dùng `assert` trước:

```yaml
- name: Bắt buộc có danh sách dịch vụ
  ansible.builtin.assert:
    that:
      - services is defined
      - services is sequence
      - services is not string
      - services | default([]) | length > 0
    fail_msg: "services phải là list không rỗng."
```

### 10.4. Static import và dynamic include có thể khiến `when` khác dự đoán

Với `ansible.builtin.import_tasks` (tĩnh), điều kiện được áp cho các task import và có thể được **đánh giá lại ở từng task**. Với `ansible.builtin.include_tasks` (động), điều kiện quyết định **có include file tại thời điểm đó không**; không tự động áp cho mọi task bên trong theo cùng cách.

Ví dụ:

```yaml
- name: Import task file khi feature chưa sẵn sàng
  ansible.builtin.import_tasks: prepare.yml
  when: feature_ready is not defined
```

Nếu task đầu trong `prepare.yml` tạo `feature_ready`, những task import tiếp theo có thể bị skip vì điều kiện không còn đúng. Đây là vấn đề **thời điểm đánh giá**, không phải Ansible bỏ qua thứ tự task.

Khi muốn quyết định **có chạy toàn bộ file task hay không**, có thể dùng:

```yaml
- name: Include một lần theo điều kiện
  ansible.builtin.include_tasks: prepare.yml
  when: feature_ready is not defined
```

Cần đọc đúng behavior của include/import đang dùng, nhất là khi điều kiện nằm ở role hoặc playbook tái sử dụng.

## 11. `failed_when` và `changed_when` dùng biểu thức thô

Không chỉ `when`, hai trường này cũng là expression, không bọc thêm `{{ }}`.

```yaml
- name: Chạy lệnh kiểm tra cấu hình
  ansible.builtin.command:
    argv:
      - /usr/local/bin/my-app
      - --verify-config
  register: verify_result
  changed_when: false
  failed_when: verify_result.rc != 0
```

`/usr/local/bin/my-app` chỉ là đường dẫn ví dụ cho công cụ kiểm tra thực tế mà người triển khai phải cung cấp. Với task chỉ kiểm tra, `changed_when: false` làm recap phản ánh đúng bản chất không thay đổi cấu hình.

Một list điều kiện dưới `failed_when` được kết hợp theo `and`. Nếu cần lỗi khi **một trong nhiều điều kiện** đúng, dùng `or` tường minh:

```yaml
- name: Kiểm tra output hợp lệ
  ansible.builtin.command:
    argv:
      - /usr/bin/printf
      - '%s\n'
      - READY
  register: app_status
  changed_when: false
  failed_when: >
    app_status.rc != 0
    or 'READY' not in app_status.stdout
```

Không viết `failed_when: "{{ app_status.rc != 0 }}"`. Nếu expression gây lỗi undefined, cần kiểm tra lại kết quả task và tên trường, không biến mọi thất bại thành `failed_when: false`.

## 12. Jinja2 render ở controller, file đích ở managed host

Module `ansible.builtin.template` lấy source `.j2` **ở controller** (thường từ thư mục `templates/` của role hoặc đường dẫn gần playbook), render Jinja2 rồi chuyển nội dung tới `dest` trên host đích. Một số filter/lookup và biến đều được xử lý trước khi file đến target.

Luồng dữ liệu:

```mermaid
flowchart LR
    A["Inventory, play vars, facts, registered values"] --> B["Jinja2 context trên controller"]
    C["templates/app.conf.j2 trên controller"] --> B
    B --> D{"Render hợp lệ?"}
    D -->|Không| E["Task fail: undefined / syntax / filter"]
    D -->|Có| F["Nội dung render"]
    F --> G{"Validate / quyền ghi dest đạt?"}
    G -->|Không| H["Task fail: không thay đích"]
    G -->|Có| I["Host nhận file cấu hình"]
    I --> J["Health check / handler nếu cần"]
```

Vì Jinja render trên controller, lỗi thiếu biến không được khắc phục bằng cách cài Jinja2 thêm trên target. Tuy nhiên module `template` vẫn cần cơ chế kết nối và khả năng thực thi module trên managed host phù hợp. File template phải được lưu dưới dạng UTF-8.

### 12.1. Jinja delimiters và vị trí dùng

| Cú pháp | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `{{ expression }}` | Xuất kết quả biểu thức ra nội dung template/chuỗi. | `port={{ app_port }}` |
| `{% if condition %}` | Điều khiển nhánh trong file template. | `{% if app_enabled %}...{% endif %}` |
| `{% for item in items %}` | Lặp khi render nội dung template. | `{% for host in backends %}...{% endfor %}` |
| `{# comment #}` | Comment Jinja không được render ra output. | `{# generated file #}` |
| `{% raw %} ... {% endraw %}` | Giữ nguyên đoạn cú pháp Jinja trong file kết quả. | Dùng khi cần xuất chính `{{ another_engine }}`. |

**Phân biệt:** `when` ở playbook là biểu thức thô, không bọc `{{ }}`; còn nội dung file `.j2` thường cần `{{ }}` để **in giá trị**. Không đưa cấu trúc Jinja block `{% for %}` như một vòng lặp YAML task bên trong playbook; dùng `loop`/`with_...` đúng cách.

### 12.2. YAML cần quote khi giá trị bắt đầu bằng Jinja expression

Sai cú pháp:

```yaml
vars:
  rendered_path: {{ app_root }}/config.json
```

Đúng:

```yaml
vars:
  rendered_path: "{{ app_root }}/config.json"
```

YAML parser có thể hiểu cặp ngoặc nhọn đầu chuỗi là biểu thức mapping/flow, gây lỗi trước khi Jinja2 được render. Với tham số module, nếu giá trị bắt đầu bằng `{{ ... }}`, nên quote toàn bộ scalar.

### 12.3. Thụt lề, whitespace và output là dữ liệu cấu hình thật

Ví dụ template Nginx:

```jinja2
upstream backend {
{% for node in backend_nodes %}
    server {{ node['host'] }}:{{ node['port'] | int }};
{% endfor %}
}
```

Nếu `backend_nodes` undefined hoặc là chuỗi thay cho list dictionary, render có thể fail hoặc tạo cấu hình sai. Với output phụ thuộc whitespace như YAML, Python hoặc Nginx, chèn thêm dòng trống/tab có thể gây lỗi validation. Dùng template test, filter đúng kiểu và công cụ kiểm tra syntax của ứng dụng.

Jinja2 có cú pháp `{%-` và `-%}` để cắt whitespace. Chúng rất hữu ích trong một số template nhưng cũng có thể **dồn hai dòng cấu hình thành một dòng**, khiến file đích không hợp lệ. Không dùng các ký tự cắt whitespace tràn lan để “làm output đẹp” trước khi xác minh cấu trúc.

## 13. Các lỗi filter và kiểu dữ liệu khi render

Một số lỗi Jinja nhìn giống undefined nhưng thực chất là **dữ liệu sai kiểu**:

| Biểu thức | Lỗi/điểm bất ngờ | Hướng sửa |
| --- | --- | --- |
| `app['port']` | `app` chưa có hoặc thiếu key. | Kiểm tra `app is mapping`, key tồn tại, dùng `assert`. |
| `app.items` | Trỏ tới method của dict thay vì key `items`. | Dùng `app['items']`. |
| `"8080" > 1024` | String và integer không so sánh theo nghĩa số. | Dùng `app_port | int` sau khi validate. |
| `"false"` trong điều kiện | Chuỗi có nội dung, không phải boolean false. | Dùng `bool` với input hợp lệ hoặc YAML boolean không quote. |
| `service_list | join(',')` | `service_list` chưa có hoặc là object không mong đợi. | Kiểm tra `is sequence`, `is not string` trước khi join. |
| `undefined_val | int` | Không thể suy ra số từ biến không tồn tại. | Required → `assert`; optional → `default(0) | int` nếu có ý nghĩa. |
| `data | from_json` | Data có thể không phải JSON hợp lệ. | Xác minh nguồn và format; không che lỗi parse. |
| `some_filter` không có | Filter thuộc collection khác hoặc sai tên FQCN. | `ansible-doc -t filter <name>`, cài collection phù hợp. |
| `lookup('env', 'KEY')` trả rỗng | Biến môi trường không được export vào tiến trình Ansible. | Kiểm tra môi trường controller/runner và policy secret. |
| `lookup('file', '/path')` không thấy file | Lookup chạy ở controller, không phải managed host. | Dùng đường dẫn trên controller hoặc `slurp` khi cần file remote. |

Khi cần giữ kiểu native, tránh chuyển mọi giá trị thành chuỗi quá sớm. Ví dụ `to_json` giúp render đúng boolean, integer và chuỗi đã được escape trong file JSON. Không xây JSON bằng cách nối chuỗi tùy ý nếu dữ liệu có quote, backslash hoặc ký tự Unicode.

### 13.1. Cẩn thận với secret trong filter và lookup

`lookup('ansible.builtin.env', 'APP_TOKEN')` thường đọc môi trường **controller**, không phải môi trường target. Trên AWX/Automation Controller, đó là environment của job/Execution Environment, và cơ chế cấp secret phải được quản lý bởi platform. Khi biến thiếu, không dùng `default('dummy-password')` rồi cho playbook tiếp tục.

Với credentials, nên dùng Ansible Vault hoặc secret manager và kiểm tra biến bắt buộc trước khi chạy. `no_log: true` giảm rủi ro lộ qua task output, nhưng không tự ngăn lộ trong file đích, debug khác, logs hệ thống hoặc chương trình nhận secret.

## 14. Dùng `template.validate` để chặn cấu hình render sai

Một template không báo lỗi Jinja **chưa chắc** tạo ra cấu hình mà ứng dụng chấp nhận. Có thể Jinja render thành công nhưng JSON/YAML/Nginx syntax sai, hoặc một giá trị tuy có mặt nhưng ngoài phạm vi cho phép. Module `ansible.builtin.template` có tham số `validate` để chạy công cụ kiểm tra trên **file tạm ở host đích** trước khi thay thế file `dest`.

Ví dụ tạo file JSON và nhờ Python kiểm tra cú pháp:

```yaml
- name: Render JSON và chỉ cập nhật khi hợp lệ
  ansible.builtin.template:
    src: ../templates/app.json.j2
    dest: /tmp/ansible-diagnostics/app.json
    mode: "0600"
    validate: "/usr/bin/python3 -m json.tool %s"
```

Ý nghĩa:

- `src` là file template ở controller, được tìm tương đối theo playbook/role phù hợp; `dest` là file trên host chạy task.
- Ansible render nội dung trước, gửi nó vào file tạm, sau đó chạy lệnh validation trên host đích. Nếu validation thất bại, module không thay thế `dest` bằng candidate sai.
- `%s` là placeholder để module thay bằng đường dẫn file tạm. Lệnh `validate` **không** được thực hiện bằng shell; không đặt pipeline, redirect hoặc shell expansion vào đây.
- `/usr/bin/python3` giả định có Python tại đường dẫn đó trên host lab. Với một máy khác, kiểm tra đường dẫn interpreter/công cụ thật.
- `validate` chỉ xác minh điều kiện mà lệnh kiểm tra thực sự đo được. `python3 -m json.tool` kiểm tra **cú pháp JSON**, không chứng minh service sẽ khởi động, schema nghiệp vụ đúng hoặc secret an toàn.

Đối với file cấu hình của Nginx/HAProxy, thay validation bằng công cụ syntax test tương ứng đã được cài trên host và kiểm tra việc dùng **file tạm** có hợp lệ với chương trình đó không. Một số công cụ yêu cầu toàn bộ cây include/config và không thể validate một file đơn lẻ; phải thiết kế phép kiểm phù hợp, không lạm dụng lệnh test “pass” giả.

### 14.1. Dự phòng và cập nhật an toàn

Với file quan trọng, có thể dùng `backup: true` trong module `template` để tạo bản backup của file `dest` cũ nếu cần:

```yaml
- name: Render cấu hình lab có bản sao cũ
  ansible.builtin.template:
    src: ../templates/app.json.j2
    dest: /tmp/ansible-diagnostics/app.json
    mode: "0600"
    backup: true
    validate: "/usr/bin/python3 -m json.tool %s"
```

Lưu backup có thể hỗ trợ điều tra hoặc rollback file, nhưng **không đồng nghĩa** rollback toàn bộ dịch vụ. Khi thay đổi ảnh hưởng service thật, còn phải kiểm tra reload/restart, health endpoint, dependency và cách khôi phục nếu lỗi sau khi áp dụng.

## 15. Lab thực hành: tái hiện undefined và sửa bằng assert, convert type, validate

Lab này được thiết kế để chạy **trên controller Linux**, không chạm inventory production và không cần Ansible Vault hay quyền root. Một thư mục giả định:

```text
diagnostics-lab/
├── playbooks/
│   └── render.yml
└── templates/
    └── app.json.j2
```

### 15.1. Viết playbook với một biến bắt buộc còn thiếu

File `playbooks/render.yml`:

```yaml
---
- name: Lab chẩn đoán biến, điều kiện và template
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    app_name: diagnostics-demo
    app_enabled: "false"

  tasks:
    - name: Kiểm tra cổng app bắt buộc phải được cung cấp
      ansible.builtin.assert:
        that:
          - app_port is defined
          - (app_port | default(0) | int) >= 1
          - (app_port | default(0) | int) <= 65535
        fail_msg: "Hãy cung cấp app_port trong khoảng 1..65535."

    - name: Xác nhận app_enabled được hiểu là false
      ansible.builtin.assert:
        that:
          - not (app_enabled | bool)

    - name: Tạo thư mục dành riêng cho lab
      ansible.builtin.file:
        path: /tmp/ansible-diagnostics
        state: directory
        mode: "0700"

    - name: Render cấu hình JSON có validation
      ansible.builtin.template:
        src: ../templates/app.json.j2
        dest: /tmp/ansible-diagnostics/app.json
        mode: "0600"
        backup: true
        validate: "/usr/bin/python3 -m json.tool %s"

    - name: Đọc file sau khi render
      ansible.builtin.slurp:
        src: /tmp/ansible-diagnostics/app.json
      register: config_file

    - name: Xác nhận dữ liệu render sau khi chuyển kiểu
      ansible.builtin.assert:
        that:
          - (config_file.content | b64decode | from_json)['name'] == app_name
          - (config_file.content | b64decode | from_json)['enabled'] == false
          - (config_file.content | b64decode | from_json)['port'] == (app_port | int)
        success_msg: "JSON hợp lệ và giá trị đã được kiểm chứng."
```

Trong Ansible, biểu thức `app_port is defined` chỉ kiểm tra có giá trị trong scope, còn phép `int` giúp so sánh và render theo kiểu số. `app_enabled: "false"` cố ý là **chuỗi**, để bạn thấy vì sao cần chuyển kiểu trước khi đưa vào điều kiện và JSON.

### 15.2. Viết template JSON đúng kiểu

File `templates/app.json.j2`:

```jinja2
{
  "name": {{ app_name | to_json }},
  "enabled": {{ (app_enabled | bool) | to_json }},
  "port": {{ (app_port | int) | to_json }}
}
```

Các cặp `{{ ... }}` ở đây là **đúng**, vì chúng nằm trong file Jinja2 template và phải xuất giá trị ra JSON. `to_json` đảm bảo string được quote/escape và boolean thành `true` hoặc `false` của JSON, còn port là số nguyên chứ không phải chuỗi chứa chữ số.

### 15.3. Chạy kiểm tra cú pháp rồi cố ý gặp lỗi thiếu biến

Từ thư mục `diagnostics-lab`:

```bash
ansible-playbook -i localhost, playbooks/render.yml --syntax-check

# Dự kiến FAIL với thông báo cần app_port.
ansible-playbook -i localhost, playbooks/render.yml
```

`--syntax-check` có thể thành công dù `app_port` chưa được khai báo, vì nó kiểm tra cú pháp/khả năng phân tích playbook chứ **không** thực thi tất cả logic Jinja/giá trị trên host. Lần chạy thật dừng ở task `assert` đầu tiên, trước khi tạo file cấu hình.

Điều này minh họa lợi ích của validation trước thao tác: thay vì một lỗi undefined sâu bên trong file template, người vận hành nhận thông báo “cần app_port” có chủ đích.

### 15.4. Cấp đúng biến và đọc kết quả

```bash
# -e app_port=8080 truyền một giá trị từ CLI.
ansible-playbook -i localhost, playbooks/render.yml \
  -e app_port=8080

# Trên controller lab, kiểm tra file được tạo.
cat /tmp/ansible-diagnostics/app.json
```

Kết quả mong đợi:

```json
{
  "name": "diagnostics-demo",
  "enabled": false,
  "port": 8080
}
```

Khi chạy `-e app_port=8080` theo dạng `key=value`, Ansible thường nhận `app_port` là chuỗi và filter `int` chuyển thành số; kết quả JSON có số `8080`. Bạn có thể dùng `type_debug` trong lab để xác nhận kiểu đầu vào.

Chạy lại cùng lệnh và quan sát task `template`: với cùng dữ liệu và file chưa bị sửa, module nên báo không thay đổi, minh họa idempotency.

### 15.5. Tạo một lỗi template khác và quan sát hậu điều kiện

Trên bản sao lab, tạm sửa một dòng của `templates/app.json.j2` thành:

```jinja2
"name": {{ app_name }},
```

Do `app_name=diagnostics-demo` không được quote thành chuỗi JSON, nội dung render sẽ là JSON **không hợp lệ**. Chạy lại lệnh có `-e app_port=8080`. Jinja render có thể thành công, nhưng `validate: "/usr/bin/python3 -m json.tool %s"` sẽ thất bại. File `dest` cũ hợp lệ cần được giữ nguyên nếu tồn tại.

Kiểm tra:

```bash
cat /tmp/ansible-diagnostics/app.json
/usr/bin/python3 -m json.tool /tmp/ansible-diagnostics/app.json
```

Sau khi quan sát, khôi phục template về `"name": {{ app_name | to_json }}` rồi chạy lại. **Đừng cố tình làm hỏng file của dịch vụ thật để tái hiện tình huống này.**

Thử thêm lỗi undefined trong template bằng `{{ variable_does_not_exist }}` ở một dòng mới. Lần này Ansible phải thất bại ở bước **render** trước validation; hai lỗi có điểm kiểm tra khác nhau. Xóa dòng thử nghiệm sau khi học.

### 15.6. Phân tích một điều kiện bị skip bất thường

Thêm vào playbook lab:

```yaml
    - name: Chỉ debug khi tính năng bật
      ansible.builtin.debug:
        msg: "Service enabled"
      when: app_enabled | bool
```

Vì `app_enabled` là `"false"`, task phải `skipped`. Đổi giá trị thành YAML boolean `true` hoặc truyền input kiểu có kiểm soát, rồi quan sát kết quả. Tránh dùng `when: app_enabled` với chuỗi tùy ý vì semantics boolean có thể không đúng như tác giả mong đợi.

## 16. Bộ lệnh chẩn đoán thực tế và ý nghĩa của từng lệnh

| Lệnh/công cụ | Dùng khi | Không chứng minh được |
| --- | --- | --- |
| `ansible --version` | Xác định ansible-core, Python, config file, collection paths. | Không chứng minh role hoặc inventory đúng. |
| `ansible-inventory -i ... --graph` | Kiểm tra host/group thực sự được load. | Không biết mọi biến runtime hoặc một task có chạy không. |
| `ansible-inventory -i ... --host HOST` | Xem biến inventory hiệu lực của một host. | Không nên xuất ra log nếu hostvars có secret; thiếu set_fact runtime. |
| `ansible-playbook ... --syntax-check` | Phát hiện YAML/task definition/syntax cơ bản. | Không chạy task, không đảm bảo template render đúng với mọi input. |
| `ansible-playbook ... --list-hosts` | Biết playbook nhắm vào host nào. | Không xác minh condition per host hoặc quyền kết nối. |
| `ansible-playbook ... --list-tasks` | Kiểm tra danh sách task có thể liệt kê tĩnh. | Dynamic include/loop có thể không hiện đầy đủ. |
| `ansible-playbook ... --check --diff` | Dự đoán thay đổi khi module hỗ trợ check/diff. | Không thay cho thực thi thật, có thể lộ nội dung diff nhạy cảm. |
| `ansible-doc -t filter ...` | Tra filter collection và options. | Không xác minh input của bạn phù hợp filter. |
| `ansible-playbook ... -v/-vv` | Xem thêm thông tin failure trên lab. | Có nguy cơ lộ mật khẩu/host vars/response. |
| `ansible.builtin.debug` / `assert` | In dữ liệu *không nhạy cảm*, kiểm tra type và điều kiện. | Không cho phép log biến chứa password/token. |
| `ansible-lint` | Cảnh báo anti-pattern và quy tắc dự án. | Không tự chứng minh logic nghiệp vụ đúng. |

Lệnh ví dụ theo thứ tự tăng dần mức ảnh hưởng:

```bash
ansible --version

ansible-inventory -i inventory/hosts.yml --graph

ansible-playbook -i inventory/hosts.yml \
  playbooks/site.yml --syntax-check

ansible-playbook -i inventory/hosts.yml \
  playbooks/site.yml --list-hosts

# Chỉ dùng khi output không chứa secret nhạy cảm.
ansible-playbook -i inventory/hosts.yml \
  playbooks/site.yml --check --diff --limit web01
```

Các đường dẫn `inventory/hosts.yml`, `playbooks/site.yml` và `web01` là ví dụ; phải thay theo project thật và phê duyệt phạm vi trước khi chạy. Với môi trường có nhiều máy, bắt đầu từ canary hoặc lab.

### 16.1. `debug: var` và `type_debug`

`debug.var` nhận **tên biến hoặc biểu thức** và tự đánh giá Jinja, không cần bọc `{{ }}`:

```yaml
- name: Kiểm tra biến và kiểu ở lab
  ansible.builtin.debug:
    msg:
      - "app_port={{ app_port | default('UNDEFINED') }}"
      - "type={{ (app_port | default('UNDEFINED')) | type_debug }}"
      - "is_defined={{ app_port is defined }}"
```

Hoặc:

```yaml
- name: Debug một điều kiện cụ thể
  ansible.builtin.debug:
    var: "(app_port | default(0) | int) > 1024"
```

Cách này đặc biệt hữu ích khi `when` bất ngờ skip: đánh giá chính điều kiện với dữ liệu trên host. Không dùng `debug: var=hostvars` trong production nếu tập biến có secrets; cần tối thiểu hóa biến in ra.

### 16.2. Mở rộng verbosity có kiểm soát

`-vvv` hoặc `-vvvv` có thể giúp chẩn đoán plugin kết nối hoặc template, nhưng cũng có thể đưa tên host, thông tin endpoint và dữ liệu ứng dụng vào output. Khi lỗi chứa mật khẩu/token, dùng cơ chế log bí mật của controller, `no_log` ở task liên quan, lọc/masking theo quy trình tổ chức và không chia sẻ nguyên log ra kênh công khai.

**Không** đặt `DEFAULT_UNDEFINED_VAR_BEHAVIOR = false` trong ansible.cfg chỉ để tránh mọi lỗi missing variable. Điều này có thể khiến lỗi cấu hình bị che và output bất thường; nên sửa contract biến, role defaults và `assert`.

## 17. Xây dựng role chống lỗi undefined theo hợp đồng dữ liệu

Đối với role tái sử dụng ở nhiều môi trường, nên tách **default hợp lý** và **validation bắt buộc**:

```text
roles/
└── web_config/
    ├── defaults/
    │   └── main.yml
    ├── tasks/
    │   └── main.yml
    └── templates/
        └── web.json.j2
```

`roles/web_config/defaults/main.yml`:

```yaml
---
web_log_level: info
web_tls_enabled: false
web_listen_port: 8080
```

`roles/web_config/tasks/main.yml`:

```yaml
---
- name: Kiểm tra biến bắt buộc của web_config
  ansible.builtin.assert:
    that:
      - web_service_name is defined
      - web_service_name | default('', true) | string | trim | length > 0
      - (web_listen_port | int) >= 1
      - (web_listen_port | int) <= 65535
      - web_tls_enabled is boolean
    fail_msg: "Thiếu web_service_name hoặc cấu hình role không hợp lệ."

- name: Tạo thư mục cấu hình ứng dụng
  ansible.builtin.file:
    path: /srv/web-config
    state: directory
    mode: "0750"

- name: Ghi file JSON của dịch vụ
  ansible.builtin.template:
    src: web.json.j2
    dest: /srv/web-config/web.json
    mode: "0640"
    validate: "/usr/bin/python3 -m json.tool %s"
```

Ở đây `web_service_name` **không có default**, nên phải được khai báo từ inventory hoặc lúc gọi role. `web_tls_enabled` phải là boolean YAML thật; người dùng truyền `-e web_tls_enabled=false` dạng string có thể thất bại theo contract, thay vì âm thầm ép kiểu. Nếu cần hỗ trợ extra vars kiểu string, hãy công bố chính sách nhận chuỗi và dùng `bool` + validation tương ứng.

`roles/web_config/templates/web.json.j2`:

```jinja2
{
  "name": {{ web_service_name | to_json }},
  "port": {{ (web_listen_port | int) | to_json }},
  "tls": {{ web_tls_enabled | to_json }},
  "log_level": {{ web_log_level | to_json }}
}
```

Đặt task `assert` ở **đầu role** để mọi lỗi required/type xuất hiện trước khi tạo thư mục hoặc thay file. Nếu role có dữ liệu từ secret manager, xác minh secret tồn tại nhưng không in nội dung. Tách rõ permission và owner của file khi role chạy trên production; ví dụ này minh họa schema, chưa phải baseline bảo mật hoàn chỉnh.

## 18. Bảng xử lý nhanh: từ thông báo lỗi tới thay đổi cần làm

| Lỗi hoặc biểu hiện | Nguyên nhân hay gặp | Cách giải quyết đúng |
| --- | --- | --- |
| `'app_port' is undefined` | Không khai báo tại đúng scope hoặc typo. | Tra inventory/role defaults/hostvars, thêm `assert` required hoặc default có ý nghĩa. |
| `dict object has no attribute 'host'` | Key thiếu hoặc là dữ liệu lồng nhau sai dạng. | Kiểm tra `is mapping` và key bằng `['host']`, validate schema. |
| `'ansible_facts' has no attribute 'os_family'` | `gather_facts: false`, bootstrap chưa có Python hoặc thiếu fact. | Bật gather_facts hoặc chạy `setup` sau bootstrap. |
| `when` báo lỗi templating delimiter | Dùng `when: "{{ flag }}"`. | Đổi thành `when: flag | bool` hoặc expression đúng. |
| `when` chạy dù input là `"false"` | Chuỗi được hiểu khác boolean. | Dùng YAML bool thật hoặc `| bool` và validate input. |
| Task bị skip dù tưởng đã có biến | Biến khác scope, bị override hoặc điều kiện sai kiểu. | `debug: var`, `type_debug`, kiểm tra effective vars. |
| `register.rc` undefined | Task skipped hoặc output module không có `rc`. | Guard `is not skipped` và `rc | default(...)`, hiểu contract module. |
| `'item' is undefined` | Dùng `item` ngoài loop hoặc loop var đổi tên. | Kiểm tra `loop`/`loop_control.loop_var` và scope task. |
| `Invalid data passed to loop` | Biến loop là chuỗi/dict thay vì list. | Validate input list, không chỉ dùng `default([])` để che kiểu sai. |
| YAML parser lỗi ở `{{ ... }}` | Giá trị bắt đầu Jinja expression nhưng không quote. | Bọc giá trị trong `"..."`. |
| Jinja2 `unexpected 'endif'` hoặc `unknown tag` | Cặp `if/for/endif/endfor` sai. | Kiểm tra file `.j2`, indent và delimiter. |
| `No filter named ...` | Sai filter, thiếu collection hoặc version không tương thích. | `ansible-doc -t filter`, kiểm tra dependency/collection path. |
| `Could not find or access template` | Sai `src` trên controller/đường dẫn role. | Xem layout role và path tương đối. |
| `validate failed` | File đã render nhưng ứng dụng không chấp nhận syntax. | Kiểm tra file tạm/lệnh validate trên lab, sửa dữ liệu hoặc template. |
| JSON/YAML render có sai quote | Nối chuỗi thay vì dùng serializer. | `to_json`/`to_nice_yaml` phù hợp, kiểm tra format. |
| Một host thành công, host khác failed | Biến/fact khác nhau theo group/host. | So sánh hostvars và fact có lọc, hạn chế `--limit`. |
| `debug` làm lộ password/SSH key | In toàn bộ vars hoặc log output chứa secret. | Thu hồi log, dùng `no_log`, giảm phạm vi và xoay secret nếu lộ. |
| `--check` pass nhưng chạy thật lỗi | Module không mô phỏng đầy đủ, dependency chưa tồn tại. | Dùng staging/canary thật và hậu điều kiện; không suy luận quá check mode. |

Không gộp mọi lỗi vào `ignore_errors: true`. Với chẩn đoán, một lỗi rõ ràng và dừng sớm thường an toàn hơn job “xanh” nhưng cấu hình thiếu dữ liệu quan trọng.

## 19. Chẩn đoán biến và template trong AWX/Automation Controller hoặc CI

Trong môi trường AWX/Automation Controller, cùng một playbook có thể hoạt động khi chạy CLI nhưng thất bại trong job template. Đừng vội cho rằng Jinja2 thay đổi. Hãy so sánh **dữ liệu đầu vào và bối cảnh thực thi**:

| Khía cạnh | Chạy CLI trên laptop | Chạy AWX/Controller/CI | Lỗi có thể phát sinh |
| --- | --- | --- | --- |
| Inventory | File inventory cục bộ. | Inventory/sync source và nhóm host của job. | `host_vars`/`group_vars` không giống, sai tên host. |
| Extra vars | `-e` do người vận hành truyền. | Job template extra vars, survey, workflow node hoặc CI input. | Biến không được truyền; boolean đổi thành chuỗi. |
| Playbook revision | Workspace Git local. | SCM revision đã sync hoặc job project update. | Code và template khác phiên bản. |
| Collections/filter | Python/Ansible local. | Execution Environment image cụ thể. | Thiếu filter plugin hoặc behavior khác phiên bản. |
| Facts | Facts collect ở lần chạy hiện tại. | Có/không có fact cache, task chọn phạm vi khác. | `ansible_facts` không đủ hoặc không có. |
| Secret | Môi trường shell/Vault prompt. | Credential plugin, secret manager, controller injection. | Lookup env thiếu hoặc biến mật khẩu không được inject. |
| Connection | User/SSH/WinRM và quyền cá nhân. | Machine credential/instance group/network của job. | Lỗi kết nối hoặc `become`, không phải undefined. |
| Runtime | Controller do người dùng chọn. | EE + runner + cấu hình callback/logging. | Đường dẫn local cho lookup/template sai. |

Quy trình điều tra đề xuất:

1. Ghi **job ID, tên template, SCM revision, EE image/version, inventory và danh sách host đã chọn**, tránh ghi giá trị secret.
2. Xem task nào đầu tiên failed/skipped, đọc phần lỗi có tên biến hoặc điều kiện cụ thể.
3. Kiểm tra tên biến đầu vào ở survey/template, nhóm inventory, role defaults và `set_fact`/`register` trước task lỗi.
4. Nếu loại dữ liệu do survey/CI cung cấp thay đổi, ghi nhận `type_debug` của **biến không nhạy cảm**, so sánh với contract playbook.
5. Nếu lỗi template/lookup, kiểm tra file nằm ở **project revision** của job, plugin/filter có trong EE, source path và runtime environment.
6. Tái hiện trên canary/lab với cùng EE, SCM revision và input không nhạy cảm. Không đưa secret vào tài liệu tái hiện.
7. Thay đúng nguồn lỗi, bổ sung `assert` và test có đầu vào hỏng, chạy lại sau khi được phê duyệt.
8. Ghi kết quả cuối cùng và cập nhật runbook để lỗi lặp lại dễ nhận diện.

**Một ví dụ:** Job template staging dùng survey nhập `app_enabled=false`. Nếu survey xuất chuỗi `"false"`, task có `when: app_enabled | bool` sẽ skip theo mong muốn, nhưng role dùng `app_enabled is boolean` lại fail vì nhận string. Hai thiết kế không thể đồng thời đúng nếu chưa thống nhất schema. Giải pháp là chọn loại đầu vào được hỗ trợ, chuyển kiểu ở một điểm xác định, rồi test cả input dạng boolean và chuỗi.

Không in toàn bộ `hostvars`, `environment` hoặc `ansible_failed_result` để debug trong job production khi chúng có thể chứa dữ liệu nhạy cảm. Ngay cả thông tin lỗi template cũng có thể tiết lộ đường dẫn hoặc một phần giá trị. Hãy tuân thủ phân quyền logs và kiểm tra nội dung trước khi chia sẻ.

## 20. Bài tập thực hành và các kịch bản lỗi có chủ đích

### Bài A — Lỗi undefined ở hai thời điểm

Dùng lab `render.yml` tại phần 15, chạy lần đầu khi chưa có `app_port`. Ghi lại task fail, số task đã chạy và việc file `/tmp/ansible-diagnostics/app.json` có được tạo mới hay không. Sau đó cung cấp `-e app_port=8080` rồi chạy lại.

**Câu hỏi:** vì sao `--syntax-check` thành công nhưng `ansible.builtin.assert` dừng playbook? Nếu bỏ `assert`, lỗi sẽ xảy ra ở bước nào của template?

### Bài B — Undefined, None và giá trị falsey

Tạo một playbook lab có các biến:

```yaml
vars:
  max_workers: 0
  feature_enabled: false
  label: ""
  optional_value: null
```

Dự đoán kết quả của:

```jinja2
{{ max_workers | default(4) }}
{{ max_workers | default(4, true) }}
{{ feature_enabled | default(true) }}
{{ feature_enabled | default(true, true) }}
{{ label | default('default-name') }}
{{ optional_value | default('fallback', true) }}
```

**Yêu cầu:** giải thích trường hợp nào làm thay đổi giá trị `0` hoặc `false` hợp lệ; chọn default theo ý nghĩa nghiệp vụ thay vì chỉ để tránh lỗi.

### Bài C — Boolean và so sánh số

Sử dụng hai input `"false"` và `false` cho biến `feature_enabled`. So sánh kết quả của:

```yaml
- name: Kiểm tra boolean sau chuẩn hóa
  ansible.builtin.debug:
    msg: "Enabled"
  when: feature_enabled | bool
```

Tiếp theo, so sánh `"100"` với `"20"` dưới dạng chuỗi và sau `| int`. Giải thích tại sao không nên dùng toán tử so sánh số khi biến còn là chuỗi.

### Bài D — Lỗi dictionary lồng nhau

Với biến:

```yaml
app_config:
  database:
    host: db.lab.example
```

Hãy viết hai cách xử lý port:

1. `app_config['database']['port']` là biến **bắt buộc**: dùng `assert` để fail rõ ràng.
2. Port **tùy chọn**: dùng `default(5432)` hoặc `.get` sau khi xác nhận kiểu dictionary.

Thử thay `database` thành `null` để thấy `default` và `.get` có thể không giải quyết **sai kiểu dữ liệu**.

### Bài E — Lỗi template có và không có lỗi Jinja

Trên lab, tạo hai tình huống riêng:

- Dùng `{{ missing_key }}` để trigger lỗi undefined khi render.
- Bỏ `to_json` quanh tên ứng dụng để render thành công nhưng file JSON sai cú pháp, khiến `validate` fail.

**Kết quả mong đợi:** hiểu rằng lỗi thứ nhất thuộc bước Jinja, lỗi thứ hai thuộc bước xác minh định dạng. Sau cả hai tình huống, xác nhận file `dest` hợp lệ trước đó không bị thay bằng candidate không đạt.

### Bài F — Registered result bị skip

Tạo một task `command` có `register: result` và `when: false`, sau đó cố truy cập `result.rc` không có guard để quan sát lỗi. Sửa bằng `result is not skipped` và `result.rc | default(...)`.

**Câu hỏi:** tại sao `result is defined` chưa đủ để bảo đảm trường `rc` tồn tại? Vì sao không nên dùng `ignore_errors` cho toàn bộ play?

### Bài G — Precedence giữa inventory và extra vars

Với inventory `web01` trong phần 4, chạy một playbook chỉ đọc in `app_port` không nhạy cảm. Quan sát giá trị từ `host_vars` rồi thử `-e app_port=9090`. Đặt một `vars` ở cấp play với `app_port: 9000` và ghi lại nguồn biến nào thắng.

**Yêu cầu:** viết bảng precedence phù hợp cấu hình đang dùng. Sau khi thử xong, loại các override để tránh ảnh hưởng bài lab khác.

### Bài H — Chẩn đoán CI/AWX không tiết lộ secret

Giả định một job AWX fail với thông báo `'db_password' is undefined` nhưng cùng playbook chạy được trên laptop. Hãy lập kế hoạch kiểm tra **không in mật khẩu**, tập trung vào injection từ credential/secret manager, survey extra vars, Execution Environment, project revision và scope của role. Đề xuất `assert` phát hiện thiếu mật khẩu mà không đưa giá trị vào log, và mô tả cách cung cấp biến đúng từ nguồn được phép.

## 21. Checklist sửa lỗi và nghiệm thu trước khi triển khai

Một thay đổi khắc phục lỗi variable/template chỉ nên được coi là hoàn tất khi thỏa các tiêu chí phù hợp dưới đây:

| Kiểm tra | Điều kiện đạt | Nếu chưa đạt |
| --- | --- | --- |
| **Cú pháp** | Playbook pass `--syntax-check`, file YAML đúng quote/indent. | Sửa parser trước khi chạy module. |
| **Scope** | Biến có nguồn rõ ràng, tồn tại ở host/task được dùng. | Kiểm tra inventory, role vars/defaults, set_fact/register, -e. |
| **Schema dữ liệu** | Required vars được `assert`, optional vars có default hợp lý. | Không dùng fallback tùy tiện che thiếu dữ liệu. |
| **Boolean/số** | Có contract kiểu và chuyển kiểu tại vị trí xác định. | Xử lý `"false"`/`false`, `"8080"`/`8080`. |
| **Điều kiện** | `when`/`failed_when`/`changed_when` không bọc `{{ }}` và có test negative path. | Tách expression, debug có kiểm soát. |
| **Template render** | Jinja syntax/filter tồn tại; dữ liệu lồng nhau đúng schema. | Kiểm tra file `.j2`, dependencies của EE. |
| **Format validation** | Output qua công cụ kiểm tra cú pháp/ứng dụng thích hợp. | Bổ sung `validate` hoặc test riêng trong lab. |
| **An toàn dữ liệu** | Không in secret trong debug/diff/log; file có mode/owner hợp lý. | Dùng Vault/secret manager, `no_log`, phân quyền logs. |
| **Host targeting** | Inventory/`--limit`/job template chỉ chọn đúng host được duyệt. | Dừng trước khi thay production. |
| **Idempotency** | Chạy lại với cùng dữ liệu không thay đổi ngoài ý muốn. | Kiểm tra template whitespace, dữ liệu động và handlers. |
| **Runtime** | Test lab/canary với đúng ansible-core/collection/EE và quyền. | Không coi CLI local và AWX job là cùng context. |
| **Hậu điều kiện** | Dịch vụ chấp nhận cấu hình và health check đạt khi cần. | Không kết luận chỉ từ task template `ok`. |

**Quy trình ngắn gọn:** xác định task đầu tiên báo lỗi → phân loại parser/biến/điều kiện/template/module → kiểm chứng kiểu và nguồn biến → sửa đúng contract → chạy syntax/check/lab → kiểm tra file/health → thử trên canary → ghi bằng chứng thay đổi. Cách này thường hiệu quả hơn việc thêm hàng loạt `default` và `ignore_errors` để job ngừng báo đỏ.

## 22. Tài liệu tham khảo

- [Ansible — Using variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html): khai báo, truy cập dictionary, nguồn biến và precedence.
- [Ansible — Conditionals](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_conditionals.html): `when`, `defined`, boolean, loops, import/include và debug điều kiện.
- [Ansible — Templating (Jinja2)](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_templating.html): biểu thức, template context, lookup/filter và xử lý trên controller.
- [Ansible — Using filters to manipulate data](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_filters.html): `default`, `mandatory`, `omit`, xử lý kiểu và dữ liệu.
- [Ansible — The undef function](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_templating_undef.html): cố ý vô hiệu hóa biến precedence thấp hơn bằng `undef()`.
- [Ansible — Template module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/template_module.html): `src`, `dest`, `backup`, `validate` và render Jinja2.
- [Ansible — Assert module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/assert_module.html): ràng buộc dữ liệu trước khi thay đổi host.
- [Ansible — Debug module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/debug_module.html): `var`, `msg` và cách in kết quả để chẩn đoán.
- [Ansible — Error handling in playbooks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html): `failed_when`, `changed_when`, skip, unreachable và lựa chọn dừng lỗi.
- [Ansible — Controlling precedence](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html): precedence giữa configuration, command-line, playbook keywords và variables.
- [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): giới hạn kiểm thử mô phỏng.
- [Jinja — Template Designer Documentation](https://jinja.palletsprojects.com/en/stable/templates/): delimiter, filter, tests và cách kiểm soát whitespace.

**Ghi nhớ:** Lỗi `undefined variable` là tín hiệu cần làm rõ **nguồn và tính bắt buộc** của dữ liệu; `when` phải được viết như biểu thức Jinja2, còn file `.j2` phải render ra cấu hình có kiểu và cú pháp hợp lệ. Dùng `assert` để fail sớm cho biến bắt buộc, `default`/`omit` cho tùy chọn thật sự, kiểm tra precedence và type, rồi xác minh nội dung render/health trên môi trường lab trước khi triển khai nhiều máy.
