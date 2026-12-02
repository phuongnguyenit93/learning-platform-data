# Sử dụng tests để kiểm tra kiểu, trạng thái và giá trị

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích **Jinja2 test** là gì, cách viết `is` / `is not` và điểm khác biệt với filter `|` trong Ansible.
- Kiểm tra biến đã khai báo hay chưa, có phải `null` hay không, và thuộc kiểu dữ liệu nào (chuỗi, số nguyên, Boolean, mapping, sequence).
- Viết điều kiện kiểm tra giá trị: chuỗi đúng định dạng, phần tử thuộc tập cho phép, phiên bản đủ yêu cầu và các tập con/tập cha.
- Dùng các test trạng thái `succeeded`, `failed`, `changed`, `skipped`, `unreachable` trên **kết quả task đã `register`**.
- Áp dụng tests vào `when`, `ansible.builtin.assert` và template Jinja2 để tránh cấu hình sai khi quản lý nhiều host.
- Nhận biết các bẫy về chuỗi `"false"`, kiểu `sequence`, biến chưa định nghĩa, so sánh phiên bản và việc hiểu nhầm kết quả task.

## 1. Jinja2 test giải quyết vấn đề gì?

Ansible dùng Jinja2 để diễn đạt logic với biến lấy từ inventory, `group_vars`, `host_vars`, facts, role, playbook và kết quả chạy task. Khi tự động hóa cấu hình, các biến đó có thể thay đổi theo môi trường hoặc từng máy.

Giả sử triển khai cùng một playbook trên nhóm `web`:

- `web01` dùng `app_port: 8080` (số nguyên), còn `web02` bị khai báo `app_port: "8080"` (chuỗi).
- `enable_tls: false` có nghĩa là tắt TLS, nhưng `enable_tls: "false"` là chuỗi không rỗng.
- `app_version: "2.10.0"` cần được so sánh với phiên bản tối thiểu theo quy tắc phiên bản, không phải so chữ theo thứ tự từ điển.
- Một task trước đã `failed` hoặc `skipped`; task tiếp theo cần biết nó có nên chạy hay không.

**Jinja2 test** trả lời một câu hỏi có/không về một giá trị hoặc đối tượng. Ví dụ:

```jinja2
{{ app_port is integer }}
{{ enable_tls is boolean }}
{{ app_version is version('2.9.0', '>=') }}
```

Mỗi biểu thức cho kết quả logic `true` hoặc `false` (khi được render thành văn bản trong template, hình thức hiển thị có thể là `True`/`False`).

Trong Ansible, test được **đánh giá trên control node** trong quá trình templating. Test không tự mở kết nối SSH, không tự đọc tệp từ managed node và không tự thay đổi cấu hình. Muốn kiểm tra trạng thái tài nguyên trên host, trước tiên cần module như `ansible.builtin.stat`, `ansible.builtin.uri` hoặc `ansible.builtin.command` lấy dữ liệu, rồi mới dùng test để đánh giá kết quả.

## 2. Phân biệt test, filter và phép so sánh

Ba công cụ này thường xuất hiện cạnh nhau nhưng có ý nghĩa khác nhau.

| Cú pháp | Loại | Kết quả | Ví dụ |
| --- | --- | --- | --- |
| `value is test_name` | **Test** | Boolean xác định có thỏa tính chất không | `app_port is integer` |
| `value is not test_name` | Test phủ định | Boolean phủ định điều kiện test | `region is not none` |
| `value is test_name(arg)` | Test có tham số | Boolean theo điều kiện truyền vào | `version_text is version('2.0.0', '>=')` |
| `value | filter_name` | **Filter** | Giá trị được biến đổi hoặc chọn lọc | `name | lower`, `items | length` |
| `x == y`, `x > y`, `x in values` | Toán tử biểu thức | Boolean từ phép so sánh | `1 <= app_port <= 65535` |

Ví dụ kết hợp:

```yaml
- name: Validate the port input
  ansible.builtin.assert:
    that:
      - "app_port is integer"
      - "1 <= app_port <= 65535"
    fail_msg: "app_port phai la so nguyen trong khoang 1..65535."
```

Dòng đầu là **test kiểm tra kiểu**, dòng sau là **biểu thức so sánh giá trị**. Cả hai đều trả Boolean, nên dùng chung trong `that` hoặc `when`.

Cách dùng test đúng là `is`; **không viết `value | integer` để kiểm tra kiểu**. Dấu `|` dành cho filter. Việc dùng tên test bằng cú pháp filter từng được hỗ trợ trong Ansible cũ nhưng không còn là cách viết đúng trong các phiên bản hiện đại.

### Viết test trong `when` và trong template

Ở `when`, hãy viết biểu thức Jinja2 trực tiếp:

```yaml
- name: Only run when the port is an integer
  ansible.builtin.debug:
    msg: "Port has the required type"
  when: app_port is integer
```

**Không bọc `when` bằng `{{ ... }}`.** Với cú pháp template dùng để render văn bản, cần `{{ ... }}`:

```jinja2
App port valid: {{ app_port is integer }}
```

Tương tự, trong danh sách `that` của `ansible.builtin.assert` hãy đưa điều kiện trực tiếp, có thể đặt trong dấu nháy YAML nếu chứa ký tự đặc biệt:

```yaml
- name: Confirm variables
  ansible.builtin.assert:
    that:
      - "app_name is defined"
      - "app_name is string"
```

## 3. Kiểm tra biến tồn tại, `null` và giá trị mặc định

Đây là nhóm test đầu tiên nên dùng trước khi truy cập một biến hoặc một khóa có thể bị thiếu.

| Test | Câu hỏi | Ví dụ |
| --- | --- | --- |
| `x is defined` | Biến có được định nghĩa không? | `app_name is defined` |
| `x is undefined` / `x is not defined` | Biến chưa được khai báo? | `app_name is not defined` |
| `x is none` | Giá trị chính là `null` / `None`? | `tls_cert_path is none` |
| `x is not none` | Giá trị khác `null`? | `tls_cert_path is not none` |

Hai trạng thái sau **khác nhau**:

```yaml
# (A) Khong co dong khai bao backup_path
# (B) Co khai bao:
backup_path: null
```

Ở (A), `backup_path is defined` là false. Ở (B), `backup_path is defined` là true nhưng `backup_path is none` cũng true.

Ví dụ kiểm tra một biến bắt buộc:

```yaml
- name: Require a non-empty deployment environment
  ansible.builtin.assert:
    that:
      - "deploy_env is defined and deploy_env is not none"
      - "deploy_env is string and (deploy_env | trim | length) > 0"
    fail_msg: "Can cung cap deploy_env la chuoi khong rong."
```

Với các biến do người dùng có thể bỏ trống, biểu thức `is defined` giúp ngăn việc truy cập vào giá trị chưa có. Khi nhiều điều kiện phụ thuộc nhau, **tách task kiểm tra cấu trúc trước rồi mới đọc sâu** thường dễ chẩn đoán hơn.

### `default` không thay thế kiểm tra biến bắt buộc

Filter `default` phù hợp với tham số tùy chọn:

```jinja2
{{ app_port | default(8080) }}
```

Nhưng nếu `app_port` là tham số **bắt buộc**, thêm mặc định có thể che lỗi thiếu cấu hình. Khi đó dùng `is defined` cùng `assert`, thay vì tự bù giá trị.

Một bẫy khác: `default(8080)` mặc định chỉ thay thế giá trị **undefined**, không tự thay thế mọi giá trị sai như `0`, `false` hay chuỗi rỗng. Filter cũng có cách dùng với tham số để xử lý giá trị falsy; chỉ chọn cách đó khi đã xác định rõ ý nghĩa nghiệp vụ.

## 4. Kiểm tra kiểu dữ liệu bằng các test Jinja2

Ansible xử lý YAML và biến từ nhiều nguồn. Giá trị có dạng hiển thị giống nhau có thể thuộc kiểu khác nhau.

### 4.1. Bảng test kiểu thông dụng

| Test | Ví dụ true | Ví dụ false | Ghi chú |
| --- | --- | --- | --- |
| `x is string` | `"web01"` | `8080` | Chuỗi `"8080"` vẫn là string |
| `x is integer` | `8080` | `"8080"`, `true` | Phù hợp cổng, số lượng |
| `x is number` | `3.5`, `8080` | `"3.5"` | Rộng hơn integer |
| `x is boolean` | `true`, `false` | `"true"` | Kiểm tra kiểu Boolean, không xét nội dung chuỗi |
| `x is mapping` | `{host: db01}` | `[db01]` | Dùng cho dictionary |
| `x is sequence` | `[web01, web02]` | `42` | **Chuỗi cũng có thể là sequence** |
| `x is iterable` | `[a, b]`, `"ab"` | `42` | Một số mapping cũng iterable |

Ví dụ giá trị YAML:

```yaml
app_name: demo-api
app_port: 8080
port_as_text: "8080"
replicas: 3
enable_tls: false
text_false: "false"
regions:
  - ap-southeast-1
  - ap-southeast-2
database:
  host: db01.example.internal
  port: 5432
```

Kiểm tra:

```yaml
- name: Validate typed inputs
  ansible.builtin.assert:
    that:
      - "app_name is string"
      - "app_port is integer"
      - "port_as_text is string"
      - "replicas is integer"
      - "enable_tls is boolean"
      - "text_false is string"
      - "database is mapping"
      - "regions is sequence"
      - "regions is not string"
      - "regions is not mapping"
```

### 4.2. Bẫy `sequence`: chuỗi cũng có thể qua kiểm tra

Nếu đầu vào được yêu cầu là danh sách vùng nhưng ai đó ghi:

```yaml
regions: "ap-southeast-1"
```

Kiểm tra `regions is sequence` **chưa đủ**, vì chuỗi cũng là một sequence trong Jinja2. Dùng tổ hợp:

```yaml
- name: Require regions to be a non-empty list-like value
  ansible.builtin.assert:
    that:
      - "regions is sequence"
      - "regions is not string"
      - "regions is not mapping"
      - "(regions | length) > 0"
```

Tổ hợp này phù hợp với những giá trị list thông thường trong YAML. Nếu hệ thống cần một schema cụ thể hơn (ví dụ chỉ chấp nhận array thực sự trong JSON), hãy bổ sung kiểm tra theo hợp đồng dữ liệu của dự án.

### 4.3. `type_debug` là filter chẩn đoán, không phải test kiểu

Khi xử lý lỗi nhập liệu, bạn có thể hiển thị kiểu dữ liệu:

```yaml
- name: Show the input type for troubleshooting
  ansible.builtin.debug:
    msg: "port type={{ app_port | ansible.builtin.type_debug }}"
```

`ansible.builtin.type_debug` trả về tên kiểu mà runtime đang thấy. Tuy vậy, **không nên so sánh tên kiểu bằng chuỗi cứng** như `(app_port | type_debug) == 'int'` để làm kiểm tra chính thức: tên kiểu có thể thay đổi theo cách dữ liệu được nạp hoặc phiên bản runtime. Hãy ưu tiên `app_port is integer`.

Không in biến nhạy cảm trong debug hoặc trong thông báo assertion. Các secret phải được quản lý qua Vault/credential store và log cần được bảo vệ.

## 5. Kiểm tra tính đúng/sai: `boolean`, `true`, `truthy` và `falsy`

Kiểu Boolean và tính chất truthy/falsy **không tương đương**.

Xét ba khai báo:

```yaml
tls_enabled: false
tls_enabled_text: "false"
empty_text: ""
```

| Biểu thức | Kết quả mong đợi | Lý do |
| --- | --- | --- |
| `tls_enabled is boolean` | true | Là giá trị Boolean |
| `tls_enabled is false` | true | Giá trị là Boolean false |
| `tls_enabled_text is boolean` | false | Đây là chuỗi |
| `tls_enabled_text is truthy` | true | Chuỗi `"false"` không rỗng |
| `empty_text is falsy` | true | Chuỗi rỗng là falsy |
| `tls_enabled_text is falsy(convert_bool=True)` | true | Có yêu cầu chuyển biểu diễn `"false"` thành Boolean |

Ansible bổ sung `truthy` và `falsy` để kiểm tra tính đúng/sai theo quy tắc phù hợp; tham số `convert_bool=True` cho phép thử chuyển một số biểu diễn dạng chuỗi như `"yes"` hoặc `"off"` sang Boolean.

**Quy tắc an toàn cho tham số cấu hình bắt buộc:** nếu hợp đồng đầu vào nói rằng `enable_tls` phải là Boolean thật, hãy dùng `enable_tls is boolean` trước, rồi dùng giá trị đó trong điều kiện. Không coi mọi chuỗi có chữ `false` là Boolean false.

Ví dụ kiểm tra:

```yaml
- name: Validate TLS switch
  ansible.builtin.assert:
    that:
      - "enable_tls is defined and enable_tls is boolean"
    fail_msg: "enable_tls phai la true/false cua YAML, khong phai chuoi."
```

Sau khi kiểm tra kiểu:

```yaml
- name: Deploy certificate only when TLS is enabled
  ansible.builtin.debug:
    msg: "TLS is enabled; the real role would install a certificate"
  when: enable_tls
```

Ví dụ này chỉ in thông báo, chưa cài chứng chỉ. Khi triển khai thật, cần kiểm tra thêm đường dẫn, chứng chỉ, quyền truy cập và khả năng của máy đích.

## 6. Kiểm tra giá trị chuỗi và biểu thức chính quy

Nhóm test `match`, `search` và `regex` giúp xác nhận văn bản có phù hợp khuôn dạng hoặc chứa thông tin cần tìm.

| Test | Cách kiểm tra | Ví dụ sử dụng |
| --- | --- | --- |
| `text is match(pattern)` | Khớp regex **từ đầu** chuỗi | Tên host bắt đầu theo quy ước |
| `text is search(pattern)` | Tìm vị trí khớp regex **bất kỳ** trong chuỗi | Log chứa mã sự kiện |
| `text is regex(pattern)` | Kiểm tra regex; mặc định hành vi tìm kiếm tương tự search, có tùy chọn điều chỉnh kiểu khớp | Kiểm tra mẫu linh hoạt |

Ví dụ:

```yaml
- name: Check node naming convention
  ansible.builtin.assert:
    that:
      - "node_name is string"
      - "node_name is match('^web-[0-9]{2}$')"
    fail_msg: "node_name phai co dang web-01, web-02, ..."
```

Trong regex `^web-[0-9]{2}$`, `^` bắt đầu chuỗi, `$` kết thúc chuỗi và `{2}` yêu cầu chính xác hai chữ số. Nếu chuỗi `node_name` là `"web-01-extra"`, test thất bại.

Ví dụ đọc log từ một kết quả đã lấy trước đó:

```yaml
- name: Decide whether the log contains a warning
  ansible.builtin.debug:
    msg: "A warning was detected"
  when:
    - "log_text is string"
    - "log_text is search('WARN|WARNING')"
```

Hai test này chỉ phân tích **chuỗi đã có trong biến `log_text`**. Chúng không tự mở log ở máy từ xa. Trong dự án thật, dữ liệu log có thể lấy bằng module phù hợp hoặc từ hệ thống quan sát, sau đó được gán vào biến.

### Dùng `in` và so sánh thông thường khi không cần regex

Đừng lạm dụng regex. Khi chỉ cần xác nhận một giá trị thuộc tập cho phép:

```yaml
- name: Validate deployment environment
  ansible.builtin.assert:
    that:
      - "deploy_env is string"
      - "deploy_env in ['dev', 'staging', 'production']"
```

Phép `in` là toán tử biểu thức, **không phải một regex test**. Nó phù hợp hơn khi danh sách giá trị cố định. Với phép so sánh số học, dùng `>=`, `<=` sau khi xác minh kiểu thay vì ép chuỗi tùy tiện.

## 7. Kiểm tra phiên bản đúng quy tắc

So sánh phiên bản bằng toán tử chuỗi dễ cho kết quả sai: khi so theo chữ, `"2.10"` có thể bị coi nhỏ hơn `"2.9"`. Ansible cung cấp test `version` để so phiên bản theo một sơ đồ xác định.

```yaml
vars:
  installed_version: "2.10.1"
tasks:
  - name: Require a minimum application version
    ansible.builtin.assert:
      that:
        - "installed_version is version('2.9.0', '>=')"
      fail_msg: "Phien ban ung dung chua dat muc toi thieu."
```

Các toán tử thường dùng: `==`, `!=`, `<`, `<=`, `>`, `>=`. Test này hiểu chuỗi theo quy tắc phiên bản, có thể chọn thêm `version_type`:

```yaml
- name: Check strict semantic version constraints
  ansible.builtin.assert:
    that:
      - "app_version is version('2.4.0', '>=', version_type='semver')"
```

Chỉ dùng `version_type='semver'` khi dữ liệu thực sự tuân thủ Semantic Versioning. Với phiên bản gói Python có định dạng theo PEP 440, có thể dùng `version_type='pep440'` ở phiên bản Ansible hỗ trợ. Kiểu so sánh mặc định không phải lúc nào cũng khớp quy tắc phiên bản của nhà cung cấp.

**Không thể dùng test phiên bản để bảo đảm gói đã cài có nội dung đúng** nếu `app_version` chỉ là chuỗi do người dùng nhập. Khi kiểm tra runtime thật, phải thu thập phiên bản từ hệ thống hoặc metadata đáng tin cậy rồi mới đánh giá.

## 8. Kiểm tra tập hợp, phần tử và danh sách

Với danh sách host, vùng triển khai hoặc tính năng, Ansible có thêm test theo tập hợp.

Giả sử:

```yaml
required_features:
  - logging
  - metrics
enabled_features:
  - logging
  - metrics
  - tracing
```

Ta có thể kiểm tra:

```yaml
- name: Confirm mandatory features are enabled
  ansible.builtin.assert:
    that:
      - "required_features is subset(enabled_features)"
      - "enabled_features is superset(required_features)"
```

Hai điều kiện trên là hai cách diễn đạt cùng quan hệ: mọi phần tử bắt buộc đều có trong danh sách đã bật. Các test này xét quan hệ tập hợp, không thay thế kiểm tra kiểu dữ liệu và không nhằm so thứ tự phần tử.

Nếu chỉ cần một phần tử:

```yaml
- name: Require logging
  ansible.builtin.assert:
    that:
      - "'logging' in enabled_features"
```

Trong những biểu thức dài, có thể dùng các filter `select`/`selectattr` để lọc theo test và tiếp tục xử lý danh sách:

```yaml
vars:
  workers:
    - name: web01
      enabled: true
    - name: web02
      enabled: false
    - name: web03
      enabled: true

tasks:
  - name: Show enabled workers
    ansible.builtin.debug:
      msg: "{{ workers | selectattr('enabled', 'equalto', true) | map(attribute='name') | list }}"
```

Ở đây `selectattr('enabled', 'equalto', true)` dùng test `equalto` để chọn các mục có `enabled=true`. Đây là ví dụ một **filter sử dụng test làm điều kiện lọc**; cú pháp khác với việc gọi test trực tiếp qua `is`.

## 9. Test trạng thái của kết quả task đã `register`

Ngoài test kiểu và giá trị, Ansible có các test để hỏi kết quả thực thi của một task. Đây là trường hợp quan trọng khi cần rẽ nhánh, xử lý lỗi hoặc kiểm tra thay đổi.

Đầu tiên, lưu kết quả task bằng `register`:

```yaml
- name: Read an application setting
  ansible.builtin.command: /usr/bin/id -un
  register: command_result
  changed_when: false
```

Biến `command_result` là **đối tượng kết quả task**, thường là dictionary có những khóa như `rc`, `stdout`, `stderr`, `changed`, `failed`. Cấu trúc cụ thể phụ thuộc module và trạng thái task. Các test trạng thái được áp dụng lên **đối tượng kết quả**, không phải lên `stdout` hoặc một Boolean bất kỳ.

| Test kết quả | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `result is succeeded` | Task không bị đánh dấu failed theo kết quả được ghi nhận | `command_result is succeeded` |
| `result is failed` | Task có kết quả failed | `command_result is failed` |
| `result is changed` | Task báo `changed=true` | `file_result is changed` |
| `result is skipped` | Task bị bỏ qua | `skipped_result is skipped` |
| `result is unreachable` | Task báo không thể kết nối host | `probe_result is unreachable` |
| `result is reachable` | Kết quả không báo unreachable | `probe_result is reachable` |

Các test trên kiểm tra **cờ trạng thái trong kết quả task**; không chứng minh nội dung nghiệp vụ đúng, và không biến một task thất bại thành thành công.

### 9.1. Rẽ nhánh khi task thành công hoặc thất bại

```yaml
- name: Run a harmless failing command
  ansible.builtin.command: /bin/false
  register: probe_result
  changed_when: false
  ignore_errors: true

- name: Explain the failure
  ansible.builtin.debug:
    msg: "Previous task failed; investigate the error"
  when: probe_result is failed
```

`/bin/false` trả mã thoát khác 0 trên Linux/macOS, giúp tạo lỗi có kiểm soát. `ignore_errors: true` cho phép play tiếp tục để task sau đánh giá `probe_result is failed`. Trong vận hành thật, chỉ dùng `ignore_errors` khi có kế hoạch xử lý tiếp và không che lỗi quan trọng.

Nếu không có cơ chế xử lý lỗi, host bị `failed` thường dừng các task tiếp theo theo mặc định; vì vậy, một ví dụ chỉ viết `when: result is failed` ở task sau **chưa đủ** để đảm bảo task đó được chạy.

### 9.2. Kiểm tra `changed` để quyết định bước tiếp theo

```yaml
- name: Ensure a local directory exists
  ansible.builtin.file:
    path: /tmp/ansible-jinja-tests-demo
    state: directory
    mode: "0755"
  register: directory_result

- name: Report a configuration change
  ansible.builtin.debug:
    msg: "The directory was created or adjusted"
  when: directory_result is changed
```

Lần đầu, nếu thư mục chưa tồn tại hoặc quyền khác mong muốn, module `file` có thể báo thay đổi. Lần chạy lại khi trạng thái đã đúng thường báo `ok` và test `is changed` là false.

Đọc `changed` theo ý nghĩa module **báo cáo**; một lệnh `command`/`shell` có thể mặc định báo changed dù chỉ đọc dữ liệu. Khi kiểm tra một task chỉ đọc, dùng `changed_when: false` nếu đã xác minh không có side effect.

### 9.3. Kiểm tra `skipped`

```yaml
- name: Conditional probe
  ansible.builtin.debug:
    msg: "Only production runs this"
  when: deploy_env == 'production'
  register: conditional_result

- name: Explain why a task was skipped
  ansible.builtin.debug:
    msg: "Previous task was skipped on this host"
  when: conditional_result is skipped
```

Khi điều kiện `when` không thỏa, Ansible vẫn có thể lưu kết quả `skipped` vào biến `register`, để các task sau dựa vào trạng thái đó.

### 9.4. Kiểm tra `unreachable` và giới hạn xử lý

Nếu host không thể kết nối, kết quả có thể báo `unreachable`. Ansible có test `is unreachable`, nhưng theo mặc định Ansible có thể loại host không kết nối được khỏi tập host đang hoạt động, khiến task theo sau **không tự chạy**.

Một ví dụ khái niệm dành cho playbook quản lý từ xa:

```yaml
- name: Probe a remote host
  ansible.builtin.ping:
  register: ping_result
  ignore_unreachable: true

- name: Report a connection problem
  ansible.builtin.debug:
    msg: "This host could not be reached"
  when: ping_result is unreachable
```

`ignore_unreachable: true` chỉ thay đổi **cách Ansible tiếp tục xử lý**, không tự sửa mạng, DNS, SSH, credential hay cổng kết nối. Không nên sử dụng để che thất bại hàng loạt; cần ghi nhận và xử lý host không thể truy cập. Ví dụ này không dùng trong bài thực hành localhost.

### 9.5. `failed` khác `unreachable`

`failed` thường chỉ task đã được xử lý nhưng không đạt tiêu chí thành công; `unreachable` là lỗi kết nối/transport. Theo tài liệu test `failed`, những tình huống bị bỏ qua hoặc không thể tới host **không tự trở thành failed**. Vì vậy, nếu cần phân loại sự cố, hãy kiểm tra riêng:

```yaml
- name: Show the outcome category
  ansible.builtin.debug:
    msg: >-
      failed={{ ping_result is failed }},
      unreachable={{ ping_result is unreachable }},
      skipped={{ ping_result is skipped }}
```

Đoạn trên giả định `ping_result` đã được `register` trong tình huống mà play vẫn tiếp tục được; nó chỉ diễn giải cờ kết quả.

## 10. Bài thực hành hoàn chỉnh trên `localhost`

Bài này cho phép quan sát tests về **kiểu**, **giá trị** và **trạng thái kết quả** trên một máy Linux/macOS có Ansible và Python. Nó không yêu cầu SSH tới máy chủ khác và không tạo tài nguyên bên ngoài. Các task dùng `debug`/`fail` để mô phỏng trạng thái, vì vậy không thay đổi cấu hình máy.

Tạo file `jinja-tests-demo.yml`:

```yaml
---
- name: Practice Jinja2 tests in Ansible
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    app_name: web-01
    app_port: 8080
    enable_tls: false
    deploy_env: staging
    app_version: "2.10.1"
    allowed_regions:
      - ap-southeast-1
      - ap-southeast-2
    config:
      retries: 3
    optional_certificate: null

  tasks:
    - name: Check existence, types and values
      ansible.builtin.assert:
        that:
          - "app_name is defined and app_name is string"
          - "app_name is match('^web-[0-9]{2}$')"
          - "app_port is integer and 1 <= app_port <= 65535"
          - "enable_tls is boolean"
          - "deploy_env in ['dev', 'staging', 'production']"
          - "app_version is version('2.9.0', '>=')"
          - "allowed_regions is sequence"
          - "allowed_regions is not string"
          - "allowed_regions is not mapping"
          - "(allowed_regions | length) > 0"
          - "config is mapping"
          - "optional_certificate is none"
        fail_msg: "The input variables did not pass validation."
        success_msg: "The input variables passed validation."

    - name: Record a successful task
      ansible.builtin.debug:
        msg: "Success example"
      register: success_result

    - name: Record a simulated change
      ansible.builtin.debug:
        msg: "Only simulating a changed result"
      changed_when: true
      register: changed_result

    - name: Record a skipped task
      ansible.builtin.debug:
        msg: "This message is intentionally skipped"
      when: false
      register: skipped_result

    - name: Record an optional failure
      ansible.builtin.fail:
        msg: "Intentional failure for studying result tests"
      when: simulate_failure | default(false) | bool
      ignore_errors: true
      register: failure_result

    - name: Check the recorded result states
      ansible.builtin.assert:
        that:
          - "success_result is succeeded"
          - "changed_result is changed"
          - "skipped_result is skipped"
          - >-
            (failure_result is failed)
            if (simulate_failure | default(false) | bool)
            else (failure_result is skipped)
        fail_msg: "One registered task did not have its expected state."

    - name: Print the observed states
      ansible.builtin.debug:
        msg:
          - "success={{ success_result is succeeded }}"
          - "changed={{ changed_result is changed }}"
          - "skipped={{ skipped_result is skipped }}"
          - "failed={{ failure_result is failed }}"
```

### 10.1. Kiểm tra cú pháp và chạy trường hợp hợp lệ

```bash
ansible-playbook -i 'localhost,' jinja-tests-demo.yml --syntax-check
ansible-playbook -i 'localhost,' jinja-tests-demo.yml
```

Dấu phẩy trong `'localhost,'` chỉ ra inventory inline; `connection: local` không cần SSH. Với biến mặc định, task xác thực đầu vào thành công. Task `Record a simulated change` sẽ báo `changed` vì ta **cố ý đặt `changed_when: true`**, mặc dù `debug` không sửa cấu hình. Task failure bị bỏ qua bởi `when: false`.

Kết quả test trạng thái dự kiến:

| Test | Giá trị |
| --- | --- |
| `success_result is succeeded` | true |
| `changed_result is changed` | true |
| `skipped_result is skipped` | true |
| `failure_result is failed` | false |
| `failure_result is skipped` | true |

Đây là ví dụ để hiểu **cờ trạng thái**, không phải mẫu triển khai thật. Trong playbook production, không đặt `changed_when: true` lên task chỉ để tạo báo cáo trông có thay đổi.

### 10.2. Tạo lỗi có kiểm soát để quan sát `failed`

Chạy:

```bash
ansible-playbook -i 'localhost,' jinja-tests-demo.yml \
  -e simulate_failure=true
```

Task `Record an optional failure` bây giờ thực thi `ansible.builtin.fail` và báo `FAILED!`, nhưng `ignore_errors: true` cho phép task sau kiểm tra `failure_result is failed`. Giá trị ở dòng cuối sẽ trở thành true.

Đặc biệt, playbook này minh họa sự khác nhau giữa **log một task có lỗi** và **quyết định có tiếp tục play hay không**. Việc bỏ qua lỗi là có chủ đích và chỉ phục vụ bài tập.

### 10.3. Thử thay đổi dữ liệu đầu vào

Vì `--extra-vars` có mức ưu tiên rất cao trong Ansible, có thể ghi đè một biến dùng trong bài:

```bash
ansible-playbook -i 'localhost,' jinja-tests-demo.yml \
  -e 'app_port=8080'
```

Dạng `key=value` truyền qua `-e` thường cho giá trị **chuỗi**, khiến `app_port is integer` thất bại dù terminal hiển thị `8080`. Đây là một ví dụ thực tế của việc kiểm tra kiểu bằng test.

Nếu cần giữ nguyên kiểu YAML, tạo file `demo-input.yml`:

```yaml
---
app_port: 8080
enable_tls: false
deploy_env: production
```

Chạy:

```bash
ansible-playbook -i 'localhost,' jinja-tests-demo.yml \
  -e @demo-input.yml
```

Sau khi xác thực kiểu và giá trị, task tiếp theo mới nên dùng các biến này để render cấu hình, quản lý role hoặc triển khai dịch vụ.

### 10.4. Mở rộng bài tập

Thay đổi **mỗi lần một giá trị** và dự đoán test nào thất bại:

| Thay đổi | Test bị ảnh hưởng |
| --- | --- |
| `app_port: "8080"` | `app_port is integer` |
| `app_port: 70000` | Phép so sánh `app_port <= 65535` |
| `app_name: web-100` | `app_name is match('^web-[0-9]{2}$')` |
| `enable_tls: "false"` | `enable_tls is boolean` |
| `allowed_regions: "ap-southeast-1"` | `allowed_regions is not string` |
| `app_version: "2.8.9"` | `app_version is version('2.9.0', '>=')` |

Nếu cần kiểm tra đầu vào của nhiều host, hãy đặt các assertion tương ứng ở `pre_tasks` của playbook hoặc trong một role để mọi môi trường áp dụng cùng tiêu chí.

## 11. Đưa Jinja2 tests vào `when`, `assert` và template

Ba vị trí sử dụng thông dụng có tác động khác nhau:

| Nơi dùng | Hành vi khi điều kiện false | Thường dùng để |
| --- | --- | --- |
| `when` trên task | Task bị **skipped** trên host đó | Chọn tác vụ theo OS/môi trường/trạng thái |
| `ansible.builtin.assert.that` | Task **failed**, theo cơ chế xử lý lỗi mặc định | Dừng sớm khi cấu hình hoặc dữ liệu sai |
| Jinja2 template `{% if ... %}` | Render nhánh văn bản thích hợp | Tạo nội dung cấu hình có điều kiện |
| `select` / `selectattr` | Lọc các phần tử theo test | Biến đổi danh sách để dùng tiếp |

Ví dụ `when`:

```yaml
- name: Show a warning for production
  ansible.builtin.debug:
    msg: "Production settings require review"
  when:
    - "deploy_env is defined"
    - "deploy_env == 'production'"
```

Ví dụ `assert` kiểm tra bắt buộc:

```yaml
- name: Require valid connection port
  ansible.builtin.assert:
    that:
      - "app_port is defined and app_port is integer"
      - "1 <= app_port <= 65535"
    fail_msg: "Port must be an integer between 1 and 65535."
```

Ví dụ trong file template `app.conf.j2`:

```jinja2
listen_port={{ app_port }}
{% if enable_tls is boolean and enable_tls %}
tls_enabled=true
{% else %}
tls_enabled=false
{% endif %}
```

Đoạn template trên chỉ minh họa cú pháp. Trước khi dùng thực tế, nên **xác thực biến bằng `assert`** thay vì để template tùy ý bỏ qua cấu hình sai kiểu. Khi đưa ra quyết định quan trọng như bật TLS, kiểm tra rõ nghĩa các biến giúp tránh sai lệch giữa các host và môi trường.

## 12. Các lỗi phổ biến và cách xử lý

| Hiện tượng | Nguyên nhân | Hướng khắc phục |
| --- | --- | --- |
| `is integer` trả false cho `"8080"` | Dữ liệu là chuỗi | Sửa YAML hoặc dùng file biến có kiểu đúng; kiểm tra `-e` |
| `is boolean` trả false với `"false"` | Chuỗi khác Boolean | Khai báo `false` không có dấu nháy nếu hợp đồng yêu cầu Boolean |
| `is truthy` trả true cho `"false"` | Chuỗi không rỗng được coi là truthy | Kiểm tra kiểu Boolean hoặc dùng chuyển đổi có chủ đích |
| `is sequence` trả true với chuỗi | Jinja2 coi chuỗi là sequence | Kết hợp `is not string` và `is not mapping` |
| `variable is none` nhưng lỗi undefined | Biến chưa được định nghĩa | Kiểm tra `is defined` trước khi truy cập |
| So sánh phiên bản kết quả bất ngờ | So bằng chuỗi hoặc chọn sai kiểu version | Dùng `is version(...)` và chọn sơ đồ phiên bản thích hợp |
| `result is failed` không chạy ở task tiếp theo | Host đã bị dừng do lỗi task trước | Xử lý có chủ đích bằng `ignore_errors` hoặc `rescue` |
| Không quan sát được `result is unreachable` | Host bị loại khỏi lượt chạy do lỗi kết nối | Kiểm tra kết nối; chỉ dùng `ignore_unreachable` khi có kế hoạch xử lý |
| `is skipped` được mong đợi nhưng biến thiếu | Task không được thực thi/khai báo theo ngữ cảnh mong đợi | Xem vị trí `register`, task condition, host và nhánh play |
| Test chạy nhưng không kiểm tra host thật | Test chạy ở control node trên dữ liệu đã có | Dùng module thu thập trạng thái thực trên managed node trước |

Cách chẩn đoán theo thứ tự: **xác nhận nguồn biến → xem kiểu thực tế nếu không nhạy cảm → kiểm tra điều kiện → thử trên localhost hoặc một host → mới chạy lên nhóm lớn**. Khi log có biến nhạy cảm, tránh `debug` trực tiếp giá trị và dùng Vault hoặc cơ chế quản trị credential của tổ chức.

## 13. Câu hỏi tự kiểm tra

**1. Khác nhau giữa `x | lower` và `x is string` là gì?**  
`lower` là filter biến đổi chuỗi thành chữ thường; `is string` là test trả Boolean xác nhận kiểu.

**2. Vì sao `app_port: "8080"` không thỏa `app_port is integer`?**  
Vì dấu nháy tạo chuỗi YAML, dù nội dung gồm chữ số.

**3. Biến `cert_path: null` thỏa `is defined` hay `is none`?**  
Cả hai đều true: biến đã được khai báo và giá trị là `null`.

**4. `"false" is truthy` cho kết quả gì, và tại sao?**  
True, vì chuỗi không rỗng; nó không phải Boolean false.

**5. Khi nào dùng `is version('2.9.0', '>=')` thay vì `>=` trực tiếp trên chuỗi phiên bản?**  
Khi cần so theo cấu trúc phiên bản, đặc biệt các thành phần số nhiều chữ số hoặc tiền phát hành.

**6. Vì sao cần `ignore_errors: true` trong ví dụ `register` một task cố ý failed?**  
Để các task sau vẫn được thực thi và có thể kiểm tra `result is failed`; trong production chỉ nên dùng khi có cách xử lý lỗi.

**7. Có thể kết luận `result is changed` rằng hệ thống chắc chắn đã đổi cấu hình không?**  
Không. Đây là cờ do module/Ansible báo, có thể do `changed_when` hoặc logic module; cần kiểm tra tác động thực tế.

**8. `result is unreachable` là test của đối tượng nào?**  
Kết quả task được `register`, không phải trực tiếp một chuỗi tên host.

**9. Khi cần từ chối cấu hình sai, nên dùng `when` hay `assert`?**  
Dùng `assert` để báo lỗi rõ ràng và dừng task theo cơ chế mặc định. `when` chỉ quyết định chạy hay bỏ qua task.

**10. Nếu cần kiểm tra một file có tồn tại trên managed node, có dùng `file_path is string` là đủ không?**  
Không. Test chỉ kiểm tra chuỗi đường dẫn; dùng `ansible.builtin.stat` hoặc module phù hợp để xác minh tài nguyên rồi kiểm tra kết quả trả về.

## Tài liệu chính thức

- [Tests — Ansible Community Documentation](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_tests.html): cú pháp test, tests về chuỗi, kiểu, trạng thái, tập hợp và phiên bản.
- [Conditionals — Ansible Community Documentation](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_conditionals.html): dùng `when` và `register` để rẽ nhánh theo kết quả.
- [ansible.builtin.assert module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/assert_module.html): kiểm tra điều kiện bắt buộc.
- [ansible.builtin.failed test](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/failed_test.html): kiểm tra kết quả task thất bại.
- [ansible.builtin.unreachable test](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/unreachable_test.html): kiểm tra kết quả host không thể kết nối.
- [ansible.builtin.version test](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/version_test.html): so sánh phiên bản với `version_type`.
- [Jinja2 builtin tests](https://jinja.palletsprojects.com/en/stable/templates/#builtin-tests): khái niệm và cách hoạt động của các test cơ bản.
- [Error handling in playbooks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html): `ignore_errors`, `ignore_unreachable` và định nghĩa trạng thái task.
