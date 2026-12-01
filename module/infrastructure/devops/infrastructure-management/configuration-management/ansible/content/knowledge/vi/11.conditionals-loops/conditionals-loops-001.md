# Viết `when` bằng biểu thức trả về boolean trong Ansible

## 1. Vì sao điều kiện `when` quan trọng?

Ansible tự động hóa cấu hình nhiều máy từ inventory, kết nối, playbook, module và các biến Jinja2. Khi cùng một playbook chạy trên nhiều hệ điều hành, môi trường hoặc phiên bản ứng dụng, không phải task nào cũng nên thực hiện trên mọi host. Từ khóa **`when`** giúp quyết định **có chạy một task cho host hoặc phần tử vòng lặp hiện tại hay không**.

Ví dụ: chỉ cài gói bằng APT trên máy thuộc họ Debian; chỉ tạo file cấu hình của một tính năng khi tính năng đó bật; chỉ xử lý một phần tử danh sách nếu phần tử có trạng thái phù hợp.

Để dùng `when` an toàn, phải hiểu một nguyên tắc:

> **Biểu thức của `when` cần được đánh giá thành giá trị đúng/sai (boolean) trong ngữ cảnh của task.** Khi đúng, Ansible thực thi task; khi sai, task bị bỏ qua (`skipped`).

`when` **không phải** lệnh shell `if` và không trực tiếp sửa hệ thống. Nó quyết định có gọi module hay không. Module sau đó vẫn phải được thiết kế đúng trạng thái mong muốn (*idempotence*), có quyền phù hợp và được kiểm tra khi chạy trên nhiều host.

### Ba phạm vi thường gặp

| Phạm vi | Câu hỏi mà điều kiện trả lời | Ví dụ |
|---|---|---|
| Theo host | Host này có đặc điểm phù hợp không? | Họ OS là `Debian` |
| Theo cấu hình | Biến/feature flag có cho phép task chạy không? | `web_feature_enabled` là true |
| Theo phần tử loop | Phần tử hiện tại có cần xử lý không? | `item.enabled` là true |

Bài này tập trung vào **viết biểu thức boolean** cho `when`, kể cả so sánh, toán tử logic, biến thiếu, kiểu dữ liệu, facts và điều kiện trong vòng lặp. Đây là nền tảng để tổ chức playbook/roles có thể tái sử dụng mà không tùy tiện thay đổi các máy không thuộc phạm vi nghiệp vụ.

## 2. Cú pháp cơ bản: viết biểu thức trực tiếp, không bọc `{{ }}`

Một task minh họa:

~~~yaml
---
- name: Minh họa điều kiện boolean
  hosts: web
  gather_facts: false
  vars:
    maintenance_enabled: true
  tasks:
    - name: Thông báo khi bảo trì được bật
      ansible.builtin.debug:
        msg: "Host {{ inventory_hostname }} đang ở chế độ bảo trì"
      when: maintenance_enabled
~~~

`when: maintenance_enabled` là một **biểu thức điều kiện**. Do biến được khai báo boolean `true`, task `debug` chạy. Nếu đổi thành `false`, task bị bỏ qua.

Cần phân biệt vị trí dùng Jinja2:

~~~yaml
- name: Cú pháp đúng
  ansible.builtin.debug:
    msg: "Môi trường hiện tại: {{ environment_name }}"
  when: environment_name == 'production'
~~~

- Trong `msg`, `{{ environment_name }}` là **nội suy giá trị vào chuỗi**.
- Trong `when`, viết **trực tiếp** `environment_name == 'production'` vì Ansible tự đánh giá biểu thức.

Tránh cách viết:

~~~yaml
# Không nên: bọc toàn bộ biểu thức trong {{ }}
when: "{{ environment_name == 'production' }}"
~~~

Cách viết này có thể dẫn đến cảnh báo về điều kiện có dấu Jinja2 template và gây nhập nhằng kiểu dữ liệu. Với `when`, hãy viết biểu thức, **không render biểu thức thành chuỗi rồi đưa lại vào điều kiện**.

Một phép so sánh như `environment_name == 'production'` tự cho kết quả boolean. Không cần thêm `== true` để “biến nó thành boolean”.

## 3. Các kiểu giá trị: true, false, chuỗi, số và dữ liệu rỗng

Một trong những lỗi phổ biến nhất là nhầm giá trị có tính *truthy/falsy* với boolean khai báo tường minh.

~~~yaml
vars:
  feature_enabled: false
  verbose_enabled: true
  retry_count: 0
  allowed_hosts: []
  environment_name: production
  feature_text: "false"
~~~

`feature_enabled` có kiểu boolean và bằng false. `feature_text` lại là **chuỗi văn bản** gồm các ký tự `f-a-l-s-e`, không phải boolean false. `retry_count` là số 0, còn `allowed_hosts` là danh sách rỗng.

| Giá trị YAML | Kiểu thường nhận được | Điều nên làm |
|---|---|---|
| `enabled: true` | Boolean | Dùng trực tiếp `when: enabled` |
| `enabled: false` | Boolean | `when: enabled` sẽ không chạy |
| `enabled: "false"` | String | Chuẩn hóa/kiểm tra kiểu; không dựa vào truthiness chuỗi |
| `retries: 0` | Integer | So sánh theo ý nghĩa, ví dụ `retries > 0` |
| `items: []` | List | Kiểm tra độ dài hoặc nội dung trước khi dùng |
| `setting: null` | None/null | Xác định null hợp lệ hay phải báo lỗi |
| Không có khai báo `setting` | Undefined | Dùng `is defined`, `default` hoặc `assert` |

### Khi nào dùng filter `bool`?

Nếu nguồn đầu vào có thể biểu diễn một cờ dưới dạng chuỗi, có thể viết:

~~~yaml
- name: Bật tính năng khi cấu hình yêu cầu
  ansible.builtin.debug:
    msg: "Đã bật tính năng"
  when: feature_enabled | default(false) | bool
~~~

`default(false)` bảo đảm trường hợp **chưa khai báo** được hiểu là tắt; `bool` chuyển những giá trị boolean hoặc cách biểu diễn mà filter hỗ trợ về kiểu boolean. Tuy nhiên, không phải chuỗi tùy ý nào cũng có cách diễn giải rõ ràng. Với biến quan trọng, nên chuẩn hóa và **xác thực đầu vào** ở đầu play/role thay vì chấp nhận mọi chuỗi.

Đặc biệt:

- Đừng dùng `default(true, true)` cho cờ bảo mật nếu giá trị false cần được tôn trọng.
- Đừng gán `"false"` rồi mặc định mọi phép kiểm tra sẽ hiểu chính xác như YAML `false`.
- Đừng biến một cấu hình bắt buộc thành `false` chỉ để playbook chạy qua bước thiếu biến; hãy báo lỗi nếu thiếu dữ liệu phải có.

## 4. Phép so sánh trả về boolean

Một biểu thức so sánh là lựa chọn trực tiếp và dễ đọc nhất khi có hai giá trị cụ thể:

| Toán tử / test | Ví dụ trong `when` | Ý nghĩa |
|---|---|---|
| `==` | `environment_name == 'production'` | Hai giá trị bằng nhau |
| `!=` | `environment_name != 'production'` | Hai giá trị khác nhau |
| `>` / `>=` | `replica_count >= 2` | Giá trị lớn hơn / lớn hơn hoặc bằng |
| `<` / `<=` | `retry_count < 5` | Giá trị nhỏ hơn / nhỏ hơn hoặc bằng |
| `in` | `environment_name in ['staging', 'production']` | Giá trị thuộc tập cho phép |
| `not in` | `environment_name not in ['development', 'test']` | Giá trị không thuộc tập |
| `is defined` | `db_host is defined` | Biến tồn tại trong ngữ cảnh |
| `is undefined` | `db_host is undefined` | Biến chưa tồn tại |
| `is none` | `db_host is none` | Biến đã có giá trị null/None |
| `is string` | `environment_name is string` | Giá trị là chuỗi |
| `is integer` | `replica_count is integer` | Giá trị là số nguyên theo test |

Ví dụ chọn task theo môi trường:

~~~yaml
- name: In thông báo chỉ khi ở staging hoặc production
  ansible.builtin.debug:
    msg: "Đây là môi trường có quy trình phát hành"
  when: environment_name in ['staging', 'production']
~~~

Ví dụ so sánh số:

~~~yaml
- name: Kiểm tra số lượng bản sao
  ansible.builtin.debug:
    msg: "Ứng dụng chạy nhiều hơn một bản sao"
  when: replica_count > 1
~~~

So sánh số chỉ đúng khi `replica_count` có kiểu phù hợp. Một biến CLI khai báo bằng `-e 'replica_count=3'` có thể là chuỗi; so sánh `'3' > 1` không phải phép so sánh số hợp lệ. Đối với dữ liệu cấu hình quan trọng, nên yêu cầu đúng kiểu bằng `assert`, hoặc có bước chuẩn hóa kèm kiểm tra hợp lệ.

### Dùng `groups` và `group_names` đúng ý nghĩa

`group_names` là danh sách nhóm của host hiện tại từ inventory:

~~~yaml
- name: Chỉ thông báo trên host thuộc nhóm canary
  ansible.builtin.debug:
    msg: "Máy canary: {{ inventory_hostname }}"
  when: "'canary' in group_names"
~~~

Biểu thức có cặp nháy kép bên ngoài vì **toàn bộ giá trị YAML bắt đầu bằng dấu nháy đơn của chuỗi `'canary'`**; Ansible sau đó đánh giá biểu thức `'canary' in group_names`. Có thể viết điều kiện theo cách này để tránh parser YAML hiểu nhầm các ký tự đầu câu.

Nếu muốn kiểm tra host có nằm trong danh sách thành viên của nhóm:

~~~yaml
- name: Kiểm tra thành viên nhóm canary
  ansible.builtin.debug:
    msg: "Đã chọn máy thuộc nhóm canary"
  when: inventory_hostname in (groups.get('canary', []))
~~~

`groups.get('canary', [])` giúp tránh lỗi khi nhóm canary không được định nghĩa trong inventory. Nhưng nếu nhóm phải tồn tại theo hợp đồng triển khai, nên kiểm tra và báo lỗi rõ ràng thay vì chỉ bỏ qua tác vụ.

## 5. Ghép điều kiện bằng `and`, `or`, `not`

Khi một tác vụ chỉ nên chạy nếu **nhiều tiêu chí** đồng thời đúng:

~~~yaml
- name: Bật bước triển khai cho production đã được phê duyệt
  ansible.builtin.debug:
    msg: "Có thể tiếp tục bước triển khai"
  when: environment_name == 'production' and deployment_approved | bool
~~~

Điều kiện trên chỉ đúng khi đang ở production **và** `deployment_approved` là true. Trong hệ thống thật, điều kiện phê duyệt phải lấy từ nguồn kiểm soát đáng tin cậy; một biến tự đặt không thay thế cơ chế cấp quyền hoặc phê duyệt vận hành.

### Dạng danh sách `when`: các mục được kết hợp bằng AND

~~~yaml
- name: Chỉ chạy với cấu hình production hợp lệ
  ansible.builtin.debug:
    msg: "Các điều kiện đều đúng"
  when:
    - environment_name == 'production'
    - deployment_approved | default(false) | bool
    - maintenance_window_open | default(false) | bool
~~~

**Tất cả** các mục của danh sách `when` phải đúng. Cách viết nhiều dòng dễ đọc, dễ bảo trì, thích hợp cho điều kiện đơn giản và có thể dùng chung trong role.

### Dùng OR khi chỉ cần một trong các điều kiện đúng

~~~yaml
- name: Hiển thị nếu đang ở staging hoặc production
  ansible.builtin.debug:
    msg: "Môi trường được kiểm soát"
  when: environment_name == 'staging' or environment_name == 'production'
~~~

Hoặc ngắn hơn:

~~~yaml
when: environment_name in ['staging', 'production']
~~~

**Lưu ý:** Hai mục riêng trong danh sách `when` không có nghĩa là OR:

~~~yaml
# Sai ý định nếu muốn staging HOẶC production
when:
  - environment_name == 'staging'
  - environment_name == 'production'
~~~

Một biến `environment_name` không thể đồng thời bằng cả hai chuỗi này, nên task luôn bị bỏ qua.

### `not` và dấu ngoặc

~~~yaml
- name: Bỏ qua thao tác trong chế độ bảo trì
  ansible.builtin.debug:
    msg: "Máy đang sẵn sàng để nhận tác vụ"
  when: not (maintenance_enabled | default(false) | bool)
~~~

Khi kết hợp phức tạp, dùng dấu ngoặc để người đọc không phải đoán thứ tự ưu tiên:

~~~yaml
- name: Điều kiện có nhóm OR và AND
  ansible.builtin.debug:
    msg: "Môi trường và tính năng phù hợp"
  when: (environment_name in ['staging', 'production']) and (feature_enabled | default(false) | bool)
~~~

Đây là cách tốt để tránh biểu thức đổi ý nghĩa khi thêm `and`/`or` về sau.

## 6. Biến chưa được định nghĩa: tránh lỗi hoặc bỏ qua âm thầm

Một tình huống phổ biến khi dùng Jinja2 là biến chưa có giá trị ở inventory, group_vars, host_vars hoặc role defaults.

### 6.1. Biến tùy chọn: đặt mặc định tường minh

~~~yaml
- name: Chỉ chạy nếu tùy chọn gửi thông báo được bật
  ansible.builtin.debug:
    msg: "Sẽ gửi thông báo"
  when: send_notification | default(false) | bool
~~~

Trong ví dụ này, thiếu `send_notification` có ý nghĩa **không bật**; `default(false)` là lựa chọn hợp lệ.

### 6.2. Biến bắt buộc: kiểm tra trước khi dùng

Giả sử `deployment_target` bắt buộc được khai báo chính xác. Không nên viết:

~~~yaml
# Không phù hợp nếu deployment_target là biến bắt buộc
when: deployment_target | default('production') == 'production'
~~~

Vì thiếu biến có thể khiến Ansible mặc định sang production, là hành vi rủi ro. Thay vào đó, kiểm tra ở đầu play:

~~~yaml
- name: Xác nhận đã cung cấp deployment_target
  ansible.builtin.assert:
    that:
      - deployment_target is defined
    fail_msg: "Thiếu deployment_target"

- name: Xác nhận môi trường nằm trong danh sách cho phép
  ansible.builtin.assert:
    that:
      - deployment_target in ['development', 'staging', 'production']
    fail_msg: "deployment_target không hợp lệ"
~~~

Khi hai task trên thành công, các task sau có thể dùng `deployment_target` với kỳ vọng kiểu/giá trị hợp lý. Nếu giá trị có thể là đối tượng thay vì chuỗi, cần kiểm tra kiểu trước khi so sánh.

### 6.3. `is defined` không đồng nghĩa “được bật”

~~~yaml
vars:
  feature_enabled: false
~~~

Với dữ liệu đó:

| Biểu thức | Kết quả | Giải thích |
|---|---|---|
| `feature_enabled is defined` | true | Biến đã tồn tại |
| `feature_enabled is undefined` | false | Biến không bị thiếu |
| `feature_enabled == false` | true | Giá trị là false |
| `feature_enabled \| default(false) \| bool` | false | Tính năng đang tắt |

Nếu cần bật tính năng, **không** dùng:

~~~yaml
when: feature_enabled is defined
~~~

Điều kiện này vẫn đúng khi `feature_enabled: false`. Dùng:

~~~yaml
when: feature_enabled | default(false) | bool
~~~

Với các giá trị `0`, danh sách rỗng, chuỗi rỗng hoặc `null`, hãy xác định rõ cách xử lý: **đã được khai báo** là một trạng thái khác với **có giá trị truthy**.

### 6.4. Dùng `is defined` trước khi truy cập biến tùy chọn

~~~yaml
- name: Chỉ thao tác nếu cấu hình app_domain đã có và hợp lệ
  ansible.builtin.debug:
    msg: "Ứng dụng có domain được cấu hình"
  when:
    - app_domain is defined
    - app_domain is string
    - app_domain | length > 0
~~~

Điều kiện dạng danh sách cho thấy các yêu cầu. Đối với dữ liệu không tin cậy hoặc bắt buộc, nên dùng `ansible.builtin.assert` để xác minh kiểu và nội dung rồi mới gọi các task sử dụng biến. Một điều kiện `when` sai chỉ làm task bị bỏ qua, không nhất thiết báo lỗi cấu hình.

## 7. Dùng facts trong `when`

Ansible có thể thu thập thông tin máy đích qua `gather_facts`. Khi cần rẽ nhánh theo hệ điều hành, điều kiện có thể viết:

~~~yaml
---
- name: Cài Nginx trên máy thuộc họ Debian
  hosts: web
  gather_facts: true
  become: true
  tasks:
    - name: Cài Nginx bằng APT
      ansible.builtin.apt:
        name: nginx
        state: present
      when: ansible_facts['os_family'] == 'Debian'
~~~

Ví dụ giả định máy đích có runtime Python và quyền quản trị phù hợp. `gather_facts: true` giúp thu thập OS facts khi quá trình gather hoạt động và đủ thông tin. Với máy thuộc họ khác, task APT bị `skipped` chứ không tự chuyển sang trình quản lý gói phù hợp.

**Điểm cần nhớ:** `when` theo facts chỉ đúng nếu fact tương ứng tồn tại và đủ tin cậy. Khi `gather_facts: false`, fact có thể thiếu hoặc còn trong cache từ lần chạy trước. Vì vậy, nếu phải phân biệt hệ điều hành, hãy đảm bảo thu thập và kiểm tra đủ dữ liệu trước.

### Cần một nhánh khác cho hệ điều hành khác

~~~yaml
- name: Cài Nginx trên Debian
  ansible.builtin.apt:
    name: nginx
    state: present
  when: ansible_facts['os_family'] == 'Debian'

- name: Cài Nginx trên hệ thống RedHat sử dụng DNF
  ansible.builtin.dnf:
    name: nginx
    state: present
  when: ansible_facts['os_family'] == 'RedHat'
~~~

Các ví dụ này không bảo đảm gói `nginx` có trong mọi repository hoặc mọi hệ điều hành; đó là trách nhiệm của cấu hình môi trường.

Nếu ứng dụng **chỉ** hỗ trợ Debian/RedHat, nên thêm một task kiểm tra các hệ điều hành được chấp nhận:

~~~yaml
- name: Xác minh họ hệ điều hành được hỗ trợ
  ansible.builtin.assert:
    that:
      - ansible_facts['os_family'] in ['Debian', 'RedHat']
    fail_msg: "Họ hệ điều hành không được hỗ trợ"
~~~

Không kiểm tra trường hợp không hỗ trợ có thể khiến cả hai task cài gói bị bỏ qua và playbook vẫn báo `failed=0`, trong khi mục tiêu cài dịch vụ chưa đạt.

## 8. `when` trong `loop`: đánh giá riêng cho từng phần tử

Trong một task có `loop`, Ansible đánh giá điều kiện `when` **đối với từng giá trị hiện tại của `item`**. Đây là cách phổ biến để lọc những phần tử cần thao tác mà không viết nhiều task giống nhau.

Ví dụ:

~~~yaml
---
- name: Chỉ thông báo những thành phần đang được bật
  hosts: web
  gather_facts: false
  vars:
    components:
      - name: frontend
        enabled: true
      - name: metrics
        enabled: false
      - name: worker
        enabled: true
  tasks:
    - name: Thông báo từng thành phần được bật
      ansible.builtin.debug:
        msg: "Thành phần {{ item.name }} được phép cấu hình"
      loop: "{{ components }}"
      when: item.enabled | bool
      loop_control:
        label: "{{ item.name }}"
~~~

Kết quả logic:

| Phần tử | Giá trị `item.enabled` | Task |
|---|---|---|
| frontend | true | Chạy |
| metrics | false | Bị bỏ qua |
| worker | true | Chạy |

`loop_control.label` giúp log dễ đọc hơn: thay vì in toàn bộ dictionary, hiển thị tên thành phần. Đây chủ yếu là thay đổi cách **trình bày output**, không phải cơ chế che dữ liệu bí mật. Nếu `item` chứa secret, hãy bảo vệ nội dung bằng phương thức phù hợp như `no_log`.

### Dữ liệu phần tử có trường tùy chọn

Nếu một phần tử không có khóa `enabled`, truy cập `item.enabled` trực tiếp có thể gây lỗi. Có thể cho phép mặc định không bật:

~~~yaml
- name: Chỉ xử lý thành phần có cờ enabled
  ansible.builtin.debug:
    msg: "Bật {{ item.name }}"
  loop: "{{ components }}"
  when: item.enabled | default(false) | bool
  loop_control:
    label: "{{ item.name }}"
~~~

Quy tắc “không có `enabled` thì tắt” phải phù hợp yêu cầu nghiệp vụ. Với một danh sách thành phần bắt buộc có metadata đầy đủ, tốt hơn là kiểm tra schema và báo lỗi nếu thiếu `enabled` thay vì âm thầm bỏ qua.

### `when` không loại phần tử khỏi chính danh sách

Khi chạy task trong loop, phần tử không thỏa điều kiện thường sinh kết quả `skipped`. Nó **không bị xóa khỏi danh sách đầu vào**.

Nếu muốn tạo một danh sách lọc để dùng lại ở nhiều task, có thể sử dụng biểu thức Jinja2 hoặc filter phù hợp:

~~~yaml
- name: Lấy danh sách những thành phần được bật
  ansible.builtin.set_fact:
    enabled_components: >-
      {{ components | selectattr('enabled', 'equalto', true) | list }}
~~~

Ví dụ dùng `selectattr` khi **mọi phần tử đều có khóa `enabled` dạng boolean**. Nếu một phần tử thiếu khóa hoặc dùng chuỗi `"true"`, cần chuẩn hóa dữ liệu trước. Tùy yêu cầu, dùng loop với `when` là đủ; đừng tạo thêm biến trung gian nếu không có lợi ích.

## 9. Đọc `skipped`, `register` và kết quả vòng lặp

Khi điều kiện sai, task không thực thi module; Ansible có thể hiển thị:

~~~text
skipping: [web01.example.internal]
~~~

Đối với loop, output có thể gồm từng phần tử được chạy hoặc bị skip. Phần `PLAY RECAP` có trường `skipped`, nhưng đây **không phải chứng nhận hệ thống đã đúng trạng thái mong muốn**. Task bị skip vì thiếu điều kiện cần vẫn có thể để ứng dụng chưa được cấu hình.

### Task có `register` nhưng bị skip

Ví dụ:

~~~yaml
- name: Kiểm tra trạng thái Nginx nếu được yêu cầu
  ansible.builtin.command: systemctl is-active nginx
  register: nginx_probe
  changed_when: false
  when: run_nginx_probe | default(false) | bool

- name: Hiển thị kết quả nếu thực sự đã kiểm tra thành công
  ansible.builtin.debug:
    msg: "Nginx: {{ nginx_probe.stdout }}"
  when:
    - nginx_probe is defined
    - nginx_probe is not skipped
    - nginx_probe is succeeded
~~~

Ngay cả khi task đầu bị skip, biến `register` có thể được tạo thành một kết quả **mang trạng thái skipped**, chứ không chứa đầy đủ `stdout` như một lệnh đã chạy. Đừng chỉ viết `nginx_probe is defined` rồi giả định lệnh đã hoàn thành. Ví dụ này chỉ phù hợp trên hệ thống dùng systemd và có công cụ `systemctl`.

### `register` với loop

~~~yaml
- name: Kiểm tra nhiều tên service minh họa
  ansible.builtin.debug:
    msg: "Cần kiểm tra {{ item }}"
  loop:
    - nginx
    - ssh
  when: item != 'ssh'
  register: service_debug
~~~

Với task dạng loop, `service_debug.results` chứa các kết quả theo phần tử, trong đó có thể có trạng thái `skipped`. Đây là tập dữ liệu khác với một `register` của task đơn. Khi viết điều kiện dùng kết quả loop, hãy xem cấu trúc thực tế, không tự giả định một trường `stdout` ở cấp ngoài luôn tồn tại.

## 10. `when` ở block, role và các tác vụ động

Ngoài task đơn, có thể đặt `when` ở một `block` để áp điều kiện chung cho các task bên trong:

~~~yaml
- name: Chỉ cấu hình ứng dụng khi đã bật
  block:
    - name: Tạo thư mục ứng dụng
      ansible.builtin.file:
        path: /opt/catalog
        state: directory
        mode: "0755"

    - name: Hiển thị thông báo
      ansible.builtin.debug:
        msg: "Đã chuẩn bị thư mục ứng dụng"
  when: app_enabled | default(false) | bool
  become: true
~~~

Điều kiện ở block được áp dụng cho các task của block; nó không tạo một câu lệnh `if` chạy trên máy đích. Trong Ansible, điều kiện gắn với block có thể được đánh giá cho các task riêng trong block, đặc biệt quan trọng nếu một task làm thay đổi biến mà task sau sử dụng.

Có thể gặp `when` ở role, `include_tasks` và `import_tasks`. Cần chú ý:

- `include_tasks` là cơ chế đưa task vào **động**; điều kiện trên include thường quyết định việc đưa nội dung vào tại thời điểm include.
- `import_tasks` là cơ chế **tĩnh**; điều kiện gắn trên import được áp vào các task được import và có thể được đánh giá khi các task đó thực thi.
- Với role và các lệnh include/import, cách truyền điều kiện có thể ảnh hưởng nhiều task, nên đọc kỹ cú pháp và kiểm tra kết quả thực tế khi tái sử dụng code.

Ví dụ tối giản minh họa include động:

~~~yaml
- name: Nạp nhóm task cấu hình tùy chọn
  ansible.builtin.include_tasks: optional-feature.yml
  when: optional_feature_enabled | default(false) | bool
~~~

Ở đây `optional-feature.yml` phải là tệp task có sẵn tại vị trí Ansible tìm kiếm; đây là minh họa cú pháp, không yêu cầu tạo tệp đó trong bài học.

**Lưu ý quan trọng:** `when` ở cấp task không ngăn mọi hoạt động của playbook. Nếu `gather_facts` đang bật, Ansible có thể đã kết nối và thu thập facts trước khi đi đến task. `when` cũng không thay thế giới hạn host bằng `hosts:` và `--limit`, hoặc quy tắc phân quyền SSH/`become`.

## 11. Những lỗi thường gặp khi viết điều kiện

| Triệu chứng | Nguyên nhân | Cách khắc phục |
|---|---|---|
| Cảnh báo về Jinja2 delimiters ở `when` | Viết `when: "{{ condition }}"` | Viết biểu thức trực tiếp `when: condition` |
| Task chạy khi cờ được đặt false | Kiểm tra `flag is defined` thay vì giá trị | Dùng `when: flag \| default(false) \| bool` |
| Task bị skip cả staging lẫn production | Viết hai mục trong danh sách `when` tưởng là OR | Dùng `or` hoặc phép `in` |
| Biểu thức báo undefined | Biến hoặc fact chưa tồn tại | Dùng `is defined`/`default` cho dữ liệu tùy chọn; `assert` cho dữ liệu bắt buộc |
| So sánh số báo lỗi kiểu dữ liệu | Dùng chuỗi từ CLI/vars thay vì số | Khai báo kiểu đúng và kiểm tra trước khi so sánh |
| Task chạy nhầm host | Đặt điều kiện nhưng chọn sai inventory/host group | Kiểm tra `ansible-inventory --graph`, `--limit` và `--list-hosts` |
| Task bị skip nhưng phải chạy | OS fact cũ/thiếu, biến sai giá trị, điều kiện AND quá chặt | Kiểm tra dữ liệu, làm mới facts và xem log skipped |
| Loop lỗi với `item.enabled` | Phần tử thiếu khóa `enabled` | Kiểm tra schema hoặc `default(false)` nếu hợp đồng cho phép |
| Dùng `register` sau một task skipped bị lỗi | Giả định result có `stdout` dù task không chạy | Kiểm tra `is defined` và `is not skipped` |
| `failed=0` nhưng thiếu cấu hình | Các task quan trọng bị skip hoặc điều kiện sai | Bổ sung `assert`/hậu kiểm trạng thái mong muốn |

### Trình tự chẩn đoán thực tế

1. Xác định đúng host/nhóm được chọn bằng inventory và `--list-hosts`.
2. Kiểm tra giá trị biến đầu vào hoặc facts, chỉ in dữ liệu **không nhạy cảm**.
3. Xem biểu thức cuối cùng trả true hay false trên **host cụ thể**.
4. Kiểm tra kiểu boolean/number/string, các giá trị null hoặc chưa định nghĩa.
5. Với loop, xác định `item` cụ thể nào đang bị skipped và tại sao.
6. Sau khi điều chỉnh, chạy lại trên phạm vi nhỏ và xác minh tài nguyên sau khi thực thi.

Một task debug giúp làm rõ điều kiện:

~~~yaml
- name: Giải thích lý do bật tính năng
  ansible.builtin.debug:
    msg:
      - "Host: {{ inventory_hostname }}"
      - "Feature enabled: {{ feature_enabled | default(false) | bool }}"
      - "Môi trường: {{ environment_name | default('chua_khai_bao') }}"
~~~

Đây chỉ là **chẩn đoán** các giá trị không bí mật. Không hiển thị password, token hoặc secret trong debug/log; dùng Vault hoặc secret manager phù hợp và hạn chế output nhạy cảm.

## 12. Thực hành kết hợp điều kiện, biến và vòng lặp

Giả sử nhóm vận hành quản lý ba thành phần ứng dụng trên hai máy web. Chỉ những thành phần có `enabled: true` mới được tạo thư mục, và riêng tác vụ cấu hình web chỉ chạy trên Debian. Playbook ví dụ:

~~~yaml
---
- name: Minh họa when theo host và loop
  hosts: web
  gather_facts: true
  become: true
  vars:
    components:
      - name: frontend
        enabled: true
      - name: metrics
        enabled: false
      - name: worker
        enabled: true
  tasks:
    - name: Xác minh OS facts cần thiết
      ansible.builtin.assert:
        that:
          - "'os_family' in (ansible_facts | default({}))"
        fail_msg: "Thiếu os_family, kiểm tra thu thập facts"

    - name: Tạo thư mục cho thành phần được bật
      ansible.builtin.file:
        path: "/opt/catalog/{{ item.name }}"
        state: directory
        mode: "0755"
      loop: "{{ components }}"
      when: item.enabled | bool
      loop_control:
        label: "{{ item.name }}"

    - name: Thông báo bước dành riêng cho Debian
      ansible.builtin.debug:
        msg: "Máy {{ inventory_hostname }} thuộc Debian family"
      when: ansible_facts['os_family'] == 'Debian'
~~~

Điều kiện của task tạo thư mục được đánh giá cho **từng phần tử**: `frontend` và `worker` được xử lý, `metrics` bị skipped. Trong khi đó, điều kiện OS của task cuối được đánh giá theo **host hiện tại**. Task `file` có khả năng idempotent khi thư mục đã ở trạng thái khai báo, nhưng chỉ chạy khi điều kiện bật. Việc đặt `become: true` yêu cầu tài khoản có quyền phù hợp để tạo thư mục dưới `/opt`.

Playbook trên **không tự xác minh** rằng ứng dụng thực sự hoạt động hoặc rằng máy không được chọn không bị ảnh hưởng bởi thao tác bên ngoài; cần bổ sung kiểm tra trạng thái theo yêu cầu thực tế. Tên nhóm `web`, SSH user và inventory cần được cấu hình trước trong môi trường được phép.

### Xác minh trước khi chạy

~~~bash
# Xem phạm vi host được chọn, không chạy task
ansible-playbook -i inventory.ini components.yml \
  --limit 'web01.example.internal' --list-hosts

# Kiểm tra cấu trúc/cú pháp có thể đánh giá sớm
ansible-playbook -i inventory.ini components.yml --syntax-check

# Xem thay đổi dự kiến ở một host (theo khả năng module)
ansible-playbook -i inventory.ini components.yml \
  --limit 'web01.example.internal' --check --diff
~~~

`--list-hosts` cho biết host thuộc play, **không dự đoán task nào sẽ chạy qua `when`**. `--syntax-check` không bảo đảm các biến runtime đều tồn tại hoặc kiểu đúng. `--check` có giới hạn theo từng module và không phải chứng nhận rằng run thật an toàn. Sau khi chạy thật, cần đọc recap, chú ý các task `skipped` và kiểm tra thư mục/trạng thái ứng dụng.

## 13. Câu hỏi tự kiểm tra

1. Vì sao trong `when` thường viết `when: app_enabled` thay vì `when: "{{ app_enabled }}"`?
2. `when: feature_enabled is defined` có chạy khi `feature_enabled: false` không? Vì sao?
3. Hai cách dưới đây có giống nhau không?

   ~~~yaml
   when:
     - environment_name == 'staging'
     - environment_name == 'production'
   ~~~

   ~~~yaml
   when: environment_name in ['staging', 'production']
   ~~~

4. Tại sao `when: item.enabled | default(false) | bool` được dùng trong loop mà không phải chỉ đánh giá một lần cho toàn bộ danh sách?
5. Nếu `gather_facts: false` mà playbook dùng `ansible_facts['os_family']`, điều gì có thể xảy ra? Làm thế nào tránh dùng facts cũ?
6. Task bị skipped nhưng `PLAY RECAP` có `failed=0`. Điều này đã chứng minh trạng thái mong muốn được đáp ứng chưa?
7. Khi `retry_count` được truyền dưới dạng chuỗi `"3"`, tại sao cần kiểm tra/chuẩn hóa kiểu trước khi so sánh `retry_count > 1`?
8. `when` có thay thế được `--limit` hoặc phân quyền `sudo` không?

**Gợi ý trả lời:**

1. `when` được Ansible tự đánh giá như biểu thức điều kiện; không cần nội suy `{{ }}`.
2. Có; `is defined` chỉ kiểm tra biến tồn tại, không kiểm tra giá trị có true.
3. Không; danh sách `when` là AND, trong khi phép `in` ở ví dụ là điều kiện OR theo hai giá trị.
4. Vì `when` trong loop được đánh giá cho từng `item`, cho phép bỏ qua riêng những phần tử không bật.
5. Fact có thể thiếu hoặc được nạp từ cache cũ; cần thu thập/kiểm tra facts đủ mới trước khi ra quyết định.
6. Chưa; phải biết lý do skip và hậu kiểm yêu cầu thực.
7. So sánh chuỗi với số có thể sai hoặc báo lỗi; nên khai báo kiểu đúng và xác nhận dữ liệu.
8. Không; `when` chỉ quyết định có thực thi task theo điều kiện, không mở/đóng quyền truy cập hay thay thế kiểm soát phạm vi host.

**Ghi nhớ:** Viết `when` bằng một biểu thức logic rõ ràng, ưu tiên dữ liệu đúng kiểu và dùng `and`/`or`/`not` hoặc danh sách điều kiện đúng mục đích. Nếu một biến/fact bắt buộc bị thiếu, **báo lỗi sớm** thay vì làm task quan trọng bị skip âm thầm; luôn kiểm tra trạng thái hệ thống sau khi playbook chạy.
