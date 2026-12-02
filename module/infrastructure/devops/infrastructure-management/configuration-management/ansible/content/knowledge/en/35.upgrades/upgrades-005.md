# Xử lý thay đổi kiểu dữ liệu gốc, điều kiện boolean và độ tin cậy của template

> **Chương:** Nâng cấp  
> **Phạm vi module:** `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE` — làm chủ tự động hóa cấu hình hạ tầng bằng Ansible thông qua inventory, kết nối, playbook, module, biến Jinja2, roles, collections, bảo vệ bí mật với Vault, kiểm tra thay đổi trước khi chạy và vận hành nhiều máy nhất quán.

## 1. Tình huống: playbook cũ vẫn là YAML hợp lệ nhưng chạy khác sau nâng cấp

Một nhóm DevOps có role tạo file cấu hình ứng dụng Java và cập nhật nhiều máy Linux. Role chạy ổn định với một execution environment (EE) cũ. Khi nhóm thay EE bằng image có `ansible-core 2.19`, một số task bắt đầu thất bại:

- Biến số lượng instance lấy từ inventory là chuỗi `"3"` nhưng role từng mặc định nó sẽ tự được biến thành số.
- Biểu thức `when: deployment_environment` trả về chuỗi `"prod"` thay vì kiểu `bool`.
- Điều kiện cũ chèn `{{ variable }}` vào một biểu thức Jinja2 vốn đã là expression.
- Một lookup hoặc plugin inventory lấy chuỗi chứa `{{ ... }}` từ API và mong Ansible xử lý thêm một lượt.
- Một filter biến cả danh sách thành chuỗi, trong khi phần sau lại kỳ vọng dữ liệu kiểu list.

Những lỗi này có thể không bị phát hiện khi chạy bản cũ, nhưng khi tăng phiên bản engine, cách đánh giá dữ liệu chặt hơn sẽ làm lộ **giả định về kiểu và độ tin cậy**. Đó là một thay đổi tích cực về an toàn và khả năng dự đoán; vấn đề nằm ở playbook đã phụ thuộc vào phép chuyển kiểu ngầm hoặc cấu trúc template không rõ nghĩa.

### Phạm vi và kết quả học tập

Bài này tập trung vào thay đổi lớn được giới thiệu trong **`ansible-core 2.19`** (cơ sở của gói Ansible 12). Với các bản cao hơn, phải đọc thêm porting guide riêng của phiên bản đích; không suy ra mọi thay đổi ở bản mới đều do 2.19.

Sau bài học, bạn có thể:

1. Phân biệt YAML string, integer, boolean, list, dict, `None` và kết quả expression Jinja2.
2. Giải thích vì sao **Native Jinja Mode bắt buộc** và bước chuyển Python literal ngầm đã bị loại bỏ.
3. Chuyển các điều kiện `when`, `failed_when`, `changed_when`, `until` và `assert.that` sang biểu thức **trả về boolean rõ ràng**.
4. Loại bỏ template lồng nhau hoặc biểu thức được ghép động từ dữ liệu bên ngoài.
5. Hiểu **template trust model**: giá trị untrusted có thể là **dữ liệu** của template, nhưng không được tự trở thành **mã template** để thực thi.
6. Kiểm tra vars plugins, inventory plugins, lookup/filter/action plugins tùy biến khi nâng phiên bản.
7. Viết bộ kiểm thử regression chạy localhost, test idempotence và đưa lên CI/EE trước canary.
8. Sử dụng cơ chế tương thích tạm thời có thời hạn nếu thực sự cần, không để nó thay thế việc sửa logic.

## 2. Thay đổi nào thuộc phiên bản nào?

| Chủ đề | Trước `ansible-core 2.19` | Từ `ansible-core 2.19` | Ảnh hưởng |
|---|---|---|---|
| **Native Jinja Mode** | Có chế độ chuỗi và chế độ native; cấu hình cho phép lựa chọn | Chỉ sử dụng native mode; tùy chọn lựa chọn mode bị deprecate và không còn tác dụng | Kiểu của expression được giữ nhất quán hơn |
| **Ép kiểu theo Python literal** | Kết quả chuỗi cuối có thể bị phân tích lại như literal | Bỏ bước literal-evaluation ngầm | Không được dựa vào chuỗi trông giống `[1, 2]` để tự thành list |
| **Boolean condition** | Nhiều giá trị truthy/falsy khác kiểu bool có thể qua được | Điều kiện không ra bool thường là lỗi | Phải viết predicate rõ, tránh chuỗi luôn truthy |
| **Template trust** | Cơ chế tin cậy chuỗi ngầm, kèm wrapper “unsafe” | Chỉ chuỗi được đánh dấu trusted mới được parse như template | Hạn chế template injection từ dữ liệu không tin cậy |
| **Multi-pass templating** | Một số lối dùng template lồng nhau vẫn chạy | Cách lồng biểu thức không an toàn không còn được hỗ trợ | Loại `{{ ... }}` lồng trong condition/expression |
| **Lazy templating** | Cấu trúc lồng nhau thường đánh giá sớm, sâu | Trì hoãn đánh giá tới khi giá trị cần được dùng | Thời điểm lộ lỗi undefined có thể thay đổi |
| **`range()`** | Kết quả có thể bị ép thành list/chuỗi tùy ngữ cảnh | Được duy trì là range object đến khi chuyển rõ | Dùng `| list` nơi cần collection |
| **`omit` trong loop** | Có thể rò placeholder vào bước templating task | Không còn rò placeholder từ loop | Dùng `default(omit)` tại vị trí module arg |

**Tác động không chỉ ở playbook:** controller, CI, AWX/Automation Controller và EE có thể đang dùng các bản `ansible-core` khác nhau. Cần so sánh phiên bản **trong runtime thực thi job**, không chỉ lệnh `ansible --version` trên laptop.

### 2.1. Sơ đồ xác định nguyên nhân sau nâng cấp

~~~mermaid
flowchart TD
    A["Role lỗi sau khi thay EE/ansible-core"] --> B{"Lỗi do kiểu của giá trị?"}
    B -->|Có| C["Kiểm tra native types, chuyển kiểu tường minh"]
    B -->|Không| D{"Lỗi trong when/assert/until?"}
    D -->|Có| E["Predicate bool và cú pháp expression"]
    D -->|Không| F{"Chuỗi chứa {{ ... }} không được render?"}
    F -->|Có| G["Xác định nguồn untrusted và ranh giới trust"]
    F -->|Không| H["Kiểm tra undefined, range, omit, plugin/collection"]
    C --> I["Regression tests trên EE mới"]
    E --> I
    G --> I
    H --> I
    I --> J["Canary và rollout có kiểm soát"]
~~~

Không sửa ngay bằng cách tắt kiểm tra mới. Trước tiên hãy xác định **giá trị đang là kiểu gì, xuất xứ từ đâu, biểu thức nào đang đánh giá và task chạy trên runtime nào**.

## 3. YAML có kiểu dữ liệu, Jinja2 cũng có kiểu kết quả

Trong YAML, cùng nội dung nhìn giống nhau có thể là kiểu dữ liệu khác nhau:

~~~yaml
# vars/sample.yml (dữ liệu minh họa)
app_replicas_string: "3"
app_replicas_number: 3
app_enabled_boolean: false
app_enabled_string: "false"
app_ports:
  - 8080
  - 9090
app_config:
  scheme: https
  timeout: 10
app_optional: null
~~~

| Biến | Kiểu thường nhận được | Ý nghĩa |
|---|---|---|
| `app_replicas_string` | String | Chữ `"3"`, không phải số nguyên |
| `app_replicas_number` | Integer | Số `3` |
| `app_enabled_boolean` | Boolean | Giá trị `false` |
| `app_enabled_string` | String | Chuỗi `"false"` có nội dung không rỗng |
| `app_ports` | List of integers | Tập cổng có thứ tự |
| `app_config` | Dictionary/mapping | Cấu hình có khóa và giá trị |
| `app_optional` | Null/None | Không có giá trị |

**Đừng dùng dấu ngoặc kép trong YAML như một phép chuyển kiểu boolean.** Với giá trị nhập từ environment, CLI, CI Survey hoặc external API, trước hết phải biết **nguồn trả về chuỗi hay kiểu native**.

### 3.1. Kết quả expression native nên được giữ nguyên kiểu

~~~yaml
- name: Thử kiểu dữ liệu native trong Jinja2
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    replicas_raw: "3"
    enabled_raw: "false"

  tasks:
    - name: Chuẩn hóa kiểu để các task dùng sau
      ansible.builtin.set_fact:
        replicas: "{{ replicas_raw | int }}"
        enabled: "{{ enabled_raw | bool }}"
        ports: "{{ [8080, 9090] }}"

    - name: Xác minh kiểu và giá trị
      ansible.builtin.assert:
        that:
          - replicas is number
          - replicas == 3
          - enabled is boolean
          - enabled == false
          - ports is sequence
          - ports is not string
          - ports | length == 2
~~~

Bước `set_fact` được thực hiện trong môi trường controller `localhost`; không kết nối máy production. Với dữ liệu người dùng, **phải validate chuỗi đầu vào trước khi dùng `| bool` hoặc `| int`**, vì một phép chuyển kiểu tự động có thể cho giá trị mặc định hoặc cảnh báo mà người viết không ngờ.

Filter `type_debug` hữu ích để hiểu loại dữ liệu, nhưng chỉ dùng cho **giá trị thử không nhạy cảm**:

~~~yaml
- name: Quan sát kiểu trong môi trường lab
  ansible.builtin.debug:
    msg:
      - "replicas type: {{ replicas | type_debug }}"
      - "enabled type: {{ enabled | type_debug }}"
      - "ports type: {{ ports | type_debug }}"
~~~

Không viết `debug: var=hostvars` hoặc in toàn bộ dữ liệu từ Vault chỉ để xem kiểu.

### 3.2. Native mode không có nghĩa mọi chuỗi nhìn như số đều tự đổi thành số

~~~yaml
- name: Minh họa phân biệt chuỗi và số
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    actual_string: "42"
    converted_number: "{{ actual_string | int }}"

  tasks:
    - name: Kiểm tra rõ kiểu
      ansible.builtin.assert:
        that:
          - actual_string is string
          - converted_number is number
          - converted_number == 42
~~~

Cùng một chuỗi có ký tự `4` và `2` không tương đương số nguyên trong mọi thao tác. Đối với phép tính giới hạn số connection, timeout hoặc port, hãy kiểm tra range, kiểu và tính hợp lệ ngay ở đầu vào.

## 4. Native Jinja Mode bắt buộc: xử lý list, string và `None`

Từ `ansible-core 2.19`, engine sử dụng **Jinja native templating**; tùy chọn cấu hình `jinja2_native` không còn được dùng để chọn chế độ cũ. Đồng thời, Ansible loại bỏ lần phân tích kết quả cuối thành literal Python. Hai thay đổi này loại bỏ những chuyển đổi khó dự đoán.

### 4.1. Sai: dùng string filter cho list rồi kỳ vọng vẫn là list

Ví dụ tương tự trường hợp trong porting guide:

~~~yaml
# SAI với kỳ vọng kiểu list: replace() đang xử lý một chuỗi.
- name: Minh họa dùng replace sai kiểu
  ansible.builtin.debug:
    msg: "{{ ['test1', 'test2'] | replace('test', 'prod') }}"
~~~

Kết quả có thể là **một chuỗi mô tả list**, ví dụ `"['prod1', 'prod2']"`, chứ không phải list chứa hai phần tử mới. Đừng ghi logic tiếp theo theo giả định output sẽ được parse lại thành list.

Sửa bằng cách biến đổi **từng phần tử**:

~~~yaml
- name: Dùng map để thay thế trên từng phần tử
  ansible.builtin.set_fact:
    new_names: >-
      {{ ['test1', 'test2'] | map('replace', 'test', 'prod') | list }}

- name: Kiểm chứng kết quả vẫn là danh sách
  ansible.builtin.assert:
    that:
      - new_names == ['prod1', 'prod2']
      - new_names is sequence
      - new_names is not string
~~~

`map` biểu đạt ý định xử lý từng phần tử, `| list` cho đầu ra dạng list cụ thể.

### 4.2. Sai: dùng kết quả chuỗi để thay thế cấu trúc dữ liệu

Đừng:

~~~yaml
# Không nên dựa vào chuỗi này tự được parse thành list:
- name: Sai nếu consumer cần một danh sách
  ansible.builtin.set_fact:
    ports_as_text: "[8080, 9090]"
~~~

Nếu nguồn là JSON hợp lệ và **chủ động** muốn giải mã, dùng `from_json` và kiểm tra kiểu; nếu nguồn là YAML đã được cấu hình, giữ list native ngay từ đầu.

~~~yaml
- name: Chuyển JSON string thành cấu trúc theo chủ đích
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    ports_json: "[8080, 9090]"

  tasks:
    - name: Parse dữ liệu đã được xác nhận là JSON
      ansible.builtin.set_fact:
        ports_native: "{{ ports_json | from_json }}"

    - name: Kiểm chứng kiểu sau parse
      ansible.builtin.assert:
        that:
          - ports_native is sequence
          - ports_native is not string
          - ports_native == [8080, 9090]
~~~

**Bảo mật:** không dùng `eval` hoặc dựng mã Jinja/Python từ dữ liệu JSON/YAML ngoài để “giải mã”. JSON parsing là chuyển dữ liệu theo định dạng; nó không phải cơ chế chạy code.

### 4.3. `None` khác chuỗi rỗng

Một template block không tạo output có thể cho kết quả `None` dưới native mode, thay vì chuỗi `""` như một số luồng cũ. Khi module thực sự cần string, hãy định nghĩa **hợp đồng kiểu** rõ.

~~~yaml
# Ví dụ thể hiện ý đồ có giá trị chuỗi rỗng thay vì None:
- name: Chọn nhãn optional bằng logic rõ ràng
  ansible.builtin.set_fact:
    optional_label: "{{ candidate_label if candidate_label is defined and candidate_label is not none else '' }}"
~~~

Với module option kiểu string, behavior chuyển `None` có thể phụ thuộc patch version (porting guide ghi nhận thay đổi từ `2.19.1`). Vì vậy không viết playbook dựa vào mặc định chuyển `None` mà phải kiểm chứng kết quả theo version đang nâng cấp.

### 4.4. `range()` và các container lồng nhau

~~~yaml
# Sai trong trường hợp dùng trực tiếp range làm dữ liệu lưu trữ/loop:
# loop: "{{ range(0, 3) }}"

# Đúng: yêu cầu rõ list.
- name: Lặp trên danh sách số nguyên
  ansible.builtin.debug:
    msg: "Index={{ item }}"
  loop: "{{ range(0, 3) | list }}"
~~~

Engine mới giữ `range()` thành đối tượng range cho đến khi bạn chuyển nó sang dữ liệu có thể lưu/trả về. Nếu cần list, dùng `| list`; nếu cần string, chuyển có chủ đích và kiểm tra người tiêu thụ.

## 5. Điều kiện phải trả về boolean thực sự

Trước đây nhiều biểu thức trả về string/dict/list không rỗng vẫn được xem là truthy. Từ `ansible-core 2.19`, nhiều trường hợp như vậy **bị báo lỗi theo mặc định**: Ansible yêu cầu kết quả conditional là boolean.

Các vị trí cần rà soát gồm:

- `when` và `until` của task.
- `failed_when`, `changed_when`.
- `ansible.builtin.assert` với danh sách `that`.
- Các biểu thức điều kiện trong playbook, role hoặc plugin liên quan.

### 5.1. Sai: dùng tên host làm điều kiện

~~~yaml
# SAI: inventory_hostname là chuỗi, không phải điều kiện boolean.
- name: Ví dụ điều kiện sai
  ansible.builtin.debug:
    msg: "Đã chọn host"
  when: inventory_hostname
~~~

Sửa bằng một **predicate có ý nghĩa nghiệp vụ**:

~~~yaml
- name: Chỉ chạy khi tên host có giá trị
  ansible.builtin.debug:
    msg: "Hostname hợp lệ"
  when: inventory_hostname | length > 0
~~~

Nếu ý định là chỉ chạy localhost:

~~~yaml
- name: Chỉ chạy trên host cụ thể
  ansible.builtin.debug:
    msg: "Target localhost"
  when: inventory_hostname == 'localhost'
~~~

`| bool` không phải thuốc chữa cho mọi điều kiện: `"prod" | bool` không thể biểu đạt chính xác ý định “môi trường là production”. Viết so sánh rõ như `deployment_environment == 'production'`.

### 5.2. Sai: chuỗi so sánh bị đặt trong dấu nháy

~~~yaml
# SAI: phần bên phải '...' là chuỗi truthy, không được thực thi thành predicate.
- name: Không nên dùng điều kiện này
  ansible.builtin.debug:
    msg: "Điều kiện sai cấu trúc"
  when: inventory_hostname is defined and 'inventory_hostname | length > 0'
~~~

Sửa:

~~~yaml
- name: Kiểm tra định nghĩa và độ dài đúng cách
  ansible.builtin.debug:
    msg: "Có hostname hợp lệ"
  when:
    - inventory_hostname is defined
    - inventory_hostname | length > 0
~~~

### 5.3. Sai: YAML tự parse điều kiện thành mapping

Khi phần tử list có `colon + space` nhưng không được quote, YAML có thể coi nó là mapping thay vì chuỗi biểu thức.

~~~yaml
# SAI do YAML parser có thể hiểu một phần là mapping:
# - ansible.builtin.assert:
#     that:
#       - response.msg == "key: value"

# ĐÚNG: quote cả expression.
- name: So sánh chuỗi chứa dấu hai chấm
  ansible.builtin.assert:
    that:
      - 'response.msg == "key: value"'
  vars:
    response:
      msg: "key: value"
~~~

**Quy tắc:** với `assert.that`, mỗi phần tử phải là một **biểu thức string hợp lệ**, và khi được đánh giá phải trả boolean. Đừng dựa vào type truthiness của YAML mapping.

### 5.4. Sai: thứ tự toán tử Jinja2

~~~yaml
# Không rõ ý định và có thể cho chuỗi truthy:
# when: inventory_hostname is contains "local" ~ "host"

# Diễn đạt chính xác:
- name: Kiểm tra tên host chứa localhost
  ansible.builtin.debug:
    msg: "Tên host có chuỗi localhost"
  when: inventory_hostname is contains('local' ~ 'host')
~~~

Ngoặc tách rõ phép nối string bên trong phép kiểm tra; kết quả predicate là bool. Nếu trong dự án có cách viết đơn giản hơn như `'localhost' in inventory_hostname`, ưu tiên dùng để tránh phụ thuộc thứ tự toán tử.

### 5.5. Không lạm dụng tương thích cũ

Cấu hình `ALLOW_BROKEN_CONDITIONALS` / `ANSIBLE_ALLOW_BROKEN_CONDITIONALS` được bổ sung trong 2.19 để **tạm giảm lỗi non-boolean thành cảnh báo deprecation**. Đây là van hỗ trợ di chuyển, **không phải cách thiết kế điều kiện bền vững**.

Không bật nó như mặc định production để bỏ qua hàng loạt lỗi, vì một chuỗi luôn truthy có thể khiến task chạy ngoài dự kiến hoặc làm `assert` báo đúng giả.

## 6. Nhập boolean từ CI, inventory, Survey và environment

Nguồn dữ liệu quyết định độ tin cậy của phép chuyển kiểu. Đặc biệt, **string `"false"` không phải boolean `false`**.

### 6.1. YAML native khi có thể

~~~yaml
# ĐÚNG: biến Boolean và số nguyên trong inventory vars.
deploy_enabled: false
rolling_batch_size: 2
~~~

Trong playbook:

~~~yaml
- name: Chỉ chạy nếu cờ triển khai thực sự bật
  ansible.builtin.debug:
    msg: "Đã cho phép triển khai ở lab"
  when: deploy_enabled
~~~

Với dữ liệu chưa chắc kiểu, nên kiểm tra trước:

~~~yaml
- name: Xác nhận schema của biến trước khi dùng
  ansible.builtin.assert:
    that:
      - deploy_enabled is boolean
      - rolling_batch_size is number
      - rolling_batch_size | int > 0
~~~

### 6.2. Dữ liệu từ environment là string: validate rồi convert

~~~yaml
- name: Chuẩn hóa cờ từ environment ở controller
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    deploy_enabled_raw: >-
      {{ lookup('ansible.builtin.env', 'DEPLOY_ENABLED', default='false') }}

  tasks:
    - name: Chỉ chấp nhận giá trị được khai báo
      ansible.builtin.assert:
        that:
          - deploy_enabled_raw | lower in ['true', 'false']
        fail_msg: "DEPLOY_ENABLED chỉ được nhận true hoặc false."

    - name: Chuyển string hợp lệ thành boolean native
      ansible.builtin.set_fact:
        deploy_enabled: "{{ deploy_enabled_raw | bool }}"

    - name: Xác minh kiểu sau chuyển
      ansible.builtin.assert:
        that:
          - deploy_enabled is boolean
          - deploy_enabled == false or deploy_enabled == true
~~~

Không dùng `when: deploy_enabled_raw` vì nó vẫn là string. Dùng `when: deploy_enabled_raw | length > 0` cũng **không** kiểm tra người vận hành muốn bật/tắt: cả `"true"` và `"false"` đều là chuỗi không rỗng.

`is truthy` chuyển một giá trị theo nghĩa truthiness, nhưng **không phải parser cho string boolean**. Với chuỗi `"false"`, truthiness của Python/Jinja có thể là true vì chuỗi không rỗng. Hãy validate danh sách giá trị cho phép trước rồi dùng conversion nhất quán.

### 6.3. Cẩn thận với `default`

~~~yaml
vars:
  max_retries: "{{ requested_retries | default(3) | int }}"
~~~

`default(3)` dùng khi biến undefined, không tự thay thế mọi giá trị kiểu false, `0` hoặc chuỗi rỗng. Tùy hợp đồng của role:

- Nếu `0` nghĩa là “không retry”, cần giữ `0`.
- Nếu giá trị không hợp lệ cần báo lỗi, nên validate thay vì im lặng thay bằng `3`.
- Nếu `None` có ý nghĩa riêng, cần phân biệt `is none` và `is defined`.
- Không lạm dụng `default(..., true)` nếu `false`/`0` là dữ liệu hợp lệ.

## 7. Template lồng nhau trong biểu thức: bỏ cơ chế multi-pass

Một lỗi đặc biệt sau nâng cấp là **đưa `{{ ... }}` vào bên trong một biểu thức đã được đánh giá như Jinja2**.

### 7.1. Ví dụ không hợp lệ

~~~yaml
# SAI: when đã là Jinja2 expression.
- name: Điều kiện lồng template
  ansible.builtin.debug:
    msg: "Đã đạt"
  when: 1 + {{ step_value }} == 2
~~~

Bộ phân tích expression không cần, và trong hệ mới không chấp nhận, cú pháp delimiters như vậy.

Sửa trực tiếp:

~~~yaml
- name: Điều kiện tính toán rõ ràng
  ansible.builtin.debug:
    msg: "Đã đạt"
  when: 1 + step_value == 2
  vars:
    step_value: 1
~~~

**Chú ý:** delimiters `{{ ... }}` vẫn là cú pháp bình thường để render dữ liệu trong `msg`, `dest`, `content` và những chỗ chấp nhận template. Vấn đề nằm ở việc **lồng delimiters vào expression** như `when`/`assert.that`.

### 7.2. Không xây điều kiện động bằng cách ghép mã

~~~yaml
# SAI: ghép một toán tử Jinja từ biến khác.
- name: Không nên dựng logic từ text
  ansible.builtin.debug:
    msg: "Điều kiện động"
  when: inventory_hostname {{ comparison_operator }} 'localhost'
  vars:
    comparison_operator: "=="
~~~

Thay bằng **chọn giá trị**, không chọn “mã lệnh”:

~~~yaml
- name: So sánh với target được phép
  ansible.builtin.debug:
    msg: "Đang ở đúng host"
  when: inventory_hostname == expected_host
  vars:
    expected_host: localhost
~~~

Nếu người dùng phải chọn nhiều chế độ, validate enum rồi dùng các phép so sánh rõ:

~~~yaml
- name: Kiểm tra loại tác vụ được phép
  ansible.builtin.assert:
    that:
      - requested_action in ['verify', 'configure']
      - requested_environment in ['lab', 'staging']
~~~

Để an toàn, cần phân quyền và scope inventory/API thực sự, không chỉ validate string trong playbook.

### 7.3. Tùy chọn tương thích cho embedded templates

`ALLOW_EMBEDDED_TEMPLATES` / `ANSIBLE_ALLOW_EMBEDDED_TEMPLATES` ở `ansible-core 2.19` còn hỗ trợ **một số trường hợp tương thích cụ thể** như expression bao trọn trong delimiters hoặc template nằm trong một constant/lookup argument, kèm deprecation warning. Điều này **không có nghĩa multi-pass templating tùy ý được hỗ trợ trở lại**.

Hãy refactor expression thay vì phụ thuộc vào cấu hình có thể thay đổi mặc định ở tương lai.

## 8. Độ tin cậy của template: dữ liệu không được trở thành mã thực thi

Sự thay đổi lớn khác của `ansible-core 2.19` là **đảo chiều mô hình tin cậy (template trust model inversion)**.

### 8.1. Mô hình cũ và mới

Trước đó, Ansible thường coi string là ứng viên có thể render template, rồi cố ngăn giá trị “unsafe” từ kết quả module hoặc nguồn ngoài bị đánh giá như mã. Việc truyền và giữ wrapper “unsafe” không đúng có thể dẫn tới rủi ro **template injection**, thậm chí mã độc chạy trên controller.

Mô hình mới:

- **Biểu thức/template tin cậy** đến từ nguồn đã được xác định (playbook, role, biến file và nhiều built-in inventory sources) có thể được render theo quy tắc engine.
- **Dữ liệu không đáng tin cậy** từ module result, API, output lệnh hoặc nguồn ngoài vẫn được phép **tham chiếu như giá trị** trong một template đã trusted.
- Một string không trusted chỉ vì chứa ký tự `{{ ... }}` **không được tự biến thành một template có thể thực thi**.
- Plugin tự tạo string có template muốn được đánh giá phải đánh dấu trust đúng bằng API được Ansible cung cấp, **chỉ khi nguồn thực sự đáng tin**.

**Trust nói về quyền được thực thi như mã template, không phải tính đúng đắn của dữ liệu hay quyền truy cập secret.** Một biến được trusted không có nghĩa an toàn để in ra log hoặc gửi qua mạng.

### 8.2. Ví dụ: chuỗi từ API là dữ liệu, không phải template thứ hai

Giả sử API trả về:

~~~json
{
  "message": "status: {{ lookup('ansible.builtin.env', 'HOME') }}"
}
~~~

Trong thiết kế an toàn, phần `{{ lookup(...) }}` bên trong `message` **chỉ là nội dung** do nguồn ngoài gửi. Playbook có thể so sánh hoặc lưu chuỗi ấy dưới dạng data; không được tùy tiện render lại nó như Jinja2.

~~~yaml
- name: Xác minh output không được dựng lại thành template
  ansible.builtin.assert:
    that:
      - api_result.json.message is string
      - "'status:' in api_result.json.message"
~~~

Đoạn `assert` giả định `api_result` đã được tạo bởi một task trước đó; không thể chạy độc lập. Tuyệt đối không chuyển nội dung response sang biểu thức được ghép động để “cho nó hoạt động như template”.

Nếu dữ liệu ngoài phải được kiểm tra, dùng **schema validation, allowlist hoặc phép so sánh**. Nếu cần dùng giá trị cho template được viết trong repository, tham chiếu biến như dữ liệu:

~~~jinja2
# app.conf.j2 - template do đội vận hành quản lý
external_message={{ external_message }}
~~~

Template file được nhóm quản trị kiểm soát; `external_message` đến từ nguồn khác. Dù vậy, khi ghi chuỗi ra cấu hình ứng dụng, vẫn cần escape/validate theo **định dạng đích** (INI/JSON/SQL/shell); template trust **không tự chống injection trong ứng dụng đích**.

### 8.3. Sai lầm khi “gỡ trust” bằng một filter hoặc ép kiểu

Không dùng `| string`, `| safe` hoặc nối chuỗi với mục tiêu **biến dữ liệu ngoài thành mã template đáng tin**. Điều này có thể phá ranh giới bảo mật hoặc đơn giản không hoạt động với cơ chế mới.

Trường hợp người viết cho rằng giá trị lẽ ra được render nhưng Ansible giữ nguyên `{{ ... }}`, hãy hỏi:

1. Chuỗi đó xuất phát từ playbook/vars file được review hay từ API/module/lookup bên ngoài?
2. Có plugin inventory/vars tự tạo chuỗi có template và làm mất metadata trust?
3. Có đang thiết kế nhiều lượt templating không cần thiết?
4. Có thể diễn đạt logic bằng expression ở nguồn trusted mà không render data lần hai không?
5. Nếu plugin thật sự cần tạo trusted template, ai kiểm soát code/value đó và bằng chứng trust là gì?

**Không đánh dấu trusted cho dữ liệu do người dùng hoặc API không đáng tin tùy ý kiểm soát.** Rủi ro là cho phép template injection chạy mã ở controller với quyền Job/EE.

### 8.4. Plugin tùy biến và API `trust_as_template`

Các plugin inventory, vars hoặc lookup tự viết có thể tạo string từ nhiều nguồn. Trong `ansible-core 2.19`, API `trust_as_template` trong `ansible.template` cho phép plugin đánh dấu các **chuỗi template thực sự đáng tin** do chính plugin sinh ra từ nguồn được review.

Điều kiện trước khi dùng:

- Tập string có template phải có nguồn gốc được xác minh, không do API bên ngoài hoặc input tùy ý kiểm soát.
- Nên review giới hạn biến, Jinja globals và khả năng plugin mang template đi qua nhiều tầng.
- Cần test với phiên bản `ansible-core` cụ thể vì public API liên quan còn được bổ sung và thay đổi.
- Có thể chọn thiết kế tốt hơn: **trả dữ liệu thường**, để playbook/template trusted chủ động xử lý.

Bài này không cung cấp mã tự “trust mọi chuỗi”, vì đó là anti-pattern bảo mật.

## 9. Kiểm tra template không đáng tin cậy trong giai đoạn chuyển đổi

Ansible 2.19 cung cấp biến môi trường thực nghiệm:

~~~bash
# Chỉ dùng trong môi trường lab/CI được kiểm soát:
_ANSIBLE_TEMPLAR_UNTRUSTED_TEMPLATE_BEHAVIOR=warning \
  ansible-playbook -i localhost, -c local playbooks/regression.yml

# Nếu muốn phát hiện nghiêm ngặt trong lab:
_ANSIBLE_TEMPLAR_UNTRUSTED_TEMPLATE_BEHAVIOR=error \
  ansible-playbook -i localhost, -c local playbooks/regression.yml
~~~

Các giá trị được tài liệu hóa: `ignore` (mặc định), `warning` và `error`. **Đây là tùy chọn thực nghiệm**, có thể thay đổi ở các phiên bản tiếp theo. Chỉ dùng cho chẩn đoán migration; không mặc định bật trên mọi Job production mà chưa kiểm chứng compatibility và phạm vi log.

### 9.1. Vì sao “lỗi template không render” có thể im lặng?

Vì từ Ansible 2.19, khi cố render một **string untrusted**, engine có thể **trả nguyên văn string** mà không báo lỗi theo mặc định. Điều này là một guardrail, nhưng dễ bị hiểu nhầm là “Ansible bỏ qua biến”.

Bằng chứng cần thu:

- Nơi khai báo string ban đầu và provenance/nguồn plugin.
- Kết quả mong đợi: dữ liệu literal hay template cần chạy?
- Cách biểu thức đó được dùng trong task.
- Version controller/EE và plugin cung cấp dữ liệu.
- Kiểm tra với `warning/error` trong môi trường thử và log có quyền hạn chế.

Đừng dùng `debug: var=hostvars` khi có Vault/secret; trích xuất **một giá trị giả hoặc type/nguồn đã được duyệt**.

## 10. Lazy templating, undefined và những lỗi ở biên

Nâng cấp engine còn làm thay đổi thời điểm đánh giá cấu trúc lồng nhau. **Lazy templating** giúp giảm tính toán thừa, nhưng có thể khiến một lỗi chỉ xuất hiện khi truy cập đến trường cụ thể.

### 10.1. Giá trị lồng nhau chỉ được evaluate khi cần

~~~yaml
- name: Ví dụ biến nested được đánh giá khi truy cập
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    complex_data:
      good: 10
      nested: "{{ missing_value }}"

  tasks:
    - name: Dùng trường chắc chắn có dữ liệu
      ansible.builtin.assert:
        that:
          - complex_data.good == 10
~~~

Task trên không nhất thiết lỗi chỉ vì có một field `nested` chứa biến undefined chưa được dùng. Nếu task sau truy cập `complex_data.nested`, lỗi undefined có thể xuất hiện tại đó. **Không dùng việc task đầu pass làm bằng chứng toàn bộ dictionary hợp lệ**.

Với schema bắt buộc, cần chủ động kiểm tra những trường mà hệ thống thực sự cần và dùng input validation/argument specs ở role/module.

### 10.2. `default` trên container không tự sửa lỗi ở mọi field

~~~yaml
vars:
  complex_data:
    nested: "{{ missing_value }}"
  fallback_data:
    nested: "fallback"
~~~

Nếu `complex_data` tồn tại, dùng `complex_data | default(fallback_data)` sẽ **không tự thay** `nested` undefined bằng fallback khi xét container. Thay vì trông chờ eager evaluation, hãy truy cập/validate đúng field và xử lý default ở vị trí cần dùng.

### 10.3. `omit` trong loop sau nâng cấp

Khi kết quả là placeholder `omit`, engine mới xử lý việc bỏ phần tử sớm hơn trong templating. Nếu một bước cần giá trị argument optional, có thể viết:

~~~yaml
- name: Ghi thông điệp mặc định khi item không có msg
  ansible.builtin.debug:
    msg: "{{ item.msg | default(omit) }}"
  loop:
    - msg: "hello"
    - {}
~~~

`default(omit)` giúp bỏ argument ở vị trí module nhận nó; với module `debug`, giá trị mặc định khi thiếu `msg` do module quyết định. Đây là ví dụ về **cách dùng placeholder**, không phải mẫu kiểm tra nội dung log. Với dự án thật, phần nào phải xuất thông điệp cần được quy định rõ và nên tránh phụ thuộc logic không mong muốn từ omit.

## 11. Quy trình nâng cấp có thể kiểm soát

Trong hệ thống hạ tầng nhiều máy, **thay EE hoặc controller Ansible có thể làm thay đổi hành vi của mọi playbook/role**. Cần phiên bản hóa và kiểm thử tương ứng.

### 11.1. Chụp lại đường cơ sở trước nâng cấp

Ghi nhận:

| Dữ kiện | Vì sao cần |
|---|---|
| Version `ansible-core` hiện tại và đích | Xác định porting guide cần đọc |
| Version collections/roles | Tính tương thích của plugin với engine mới |
| Python/controller/managed-node versions | Ansible có thể thay yêu cầu Python theo phiên bản |
| EE image digest | Tái hiện chính xác môi trường đã chạy |
| Git commit playbook/role và inventory logic | So sánh cùng một mã automation |
| Nguồn credential và quyền IAM/SSH/WinRM | Phân biệt lỗi auth với lỗi template |
| Các mẫu `when`, `assert`, `failed_when` và Jinja2 | Nhắm vào điểm dễ vỡ |
| Log/callback và bí mật Vault | Chẩn đoán an toàn khi regression phát hiện lỗi |

Không cần đọc toàn bộ bí mật để kiểm thử migration; nên dùng **fixtures giả** trong CI và credentials quyền tối thiểu cho canary.

### 11.2. Ma trận test đề xuất

| Cấp kiểm tra | Nội dung | Kết quả yêu cầu |
|---|---|---|
| Lint/review | Mẫu điều kiện không trả bool, embedded templates, implicit coercion | Các biểu thức có ý nghĩa rõ |
| Syntax check | Phân tích playbook/role và FQCN | Không lỗi cú pháp/loader |
| Type regression | String/int/bool/list/dict/None, conversion | Kiểu đúng theo hợp đồng |
| Conditional regression | `when`, `assert`, `until`, `failed_when` | Tất cả trả boolean |
| Trust regression | Giá trị API/module là data, không được render như code | Không template injection |
| Role integration | Template/copy/service với input thử | Desired state đúng |
| Molecule idempotence | Chạy lại với input không đổi | Không changed ngoài dự kiến |
| Check/diff | Xem trước thao tác có khả năng thay đổi | Không đưa secret vào diff |
| Canary Run | Một host/nhóm nhỏ ở môi trường cho phép | Không lỗi và verify trạng thái cuối |
| Production rollout | Tăng quy mô theo đợt, có rollback plan | Giám sát và đối chiếu output |

### 11.3. Không sửa nhiều lớp cùng lúc

Một đợt nâng cấp Ansible nên tách **mã nguồn**, **runtime**, **collection** và **credentials** để biết thay đổi nào tạo lỗi. Một hướng triển khai:

1. Giữ Git revision role/playbook ổn định, xây EE mới với phiên bản `ansible-core` đích.
2. Chạy smoke và regression với dữ liệu giả trên cả EE cũ/mới.
3. Ghi lại lỗi về kiểu dữ liệu, điều kiện boolean, untrusted strings.
4. Sửa mã có review; cập nhật tests để chặn hồi quy.
5. Chạy Molecule với các phiên bản collection tương thích.
6. Dùng canary với cùng Inventory/Limit và quyền tối thiểu.
7. Chuyển Job Template/CI sang image digest đã kiểm thử; giám sát.
8. Nếu có lỗi vận hành, rollback **EE và mã theo kế hoạch**; lưu ý rollback EE không tự hoàn tác thay đổi đã được apply trên host.

### 11.4. Các bước CLI an toàn trước khi gọi host thật

~~~bash
# Chạy từ môi trường controller / EE đã chọn
ansible --version
ansible-galaxy collection list
ansible-config dump --only-changed

# Kiểm tra cú pháp và phạm vi host (inventory động vẫn có thể gọi cloud API)
ansible-playbook -i inventory/lab.yml playbooks/configure.yml --syntax-check
ansible-playbook -i inventory/lab.yml playbooks/configure.yml --list-hosts

# Sau khi review các task có thể lộ secret:
ansible-playbook -i inventory/lab.yml playbooks/configure.yml \
  --limit lab-app-01.example.net --check --diff
~~~

Các đường dẫn `inventory/lab.yml`/`playbooks/configure.yml` là ví dụ của workflow, chưa được tạo bởi bài này. `--check` không mô phỏng toàn bộ module, `--diff` có thể lộ mật khẩu trong template; dùng `no_log` và `diff: false` ở task nhạy cảm.

## 12. Playbook regression tự chứa kiểm tra kiểu và boolean

Tạo `playbooks/regression.yml` trong **môi trường học tập riêng**. Playbook chỉ chạy localhost, không cần SSH tới host và không chứa credential.

~~~yaml
# playbooks/regression.yml
---
- name: Regression test native types và điều kiện bool
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    replicas_raw: "3"
    enabled_raw: "false"
    expected_names:
      - prod1
      - prod2
    current_hostname: localhost

  tasks:
    - name: Xác nhận string flag thuộc danh sách được phép
      ansible.builtin.assert:
        that:
          - enabled_raw | lower in ['true', 'false']

    - name: Chuẩn hóa đầu vào thành kiểu native
      ansible.builtin.set_fact:
        replicas: "{{ replicas_raw | int }}"
        enabled: "{{ enabled_raw | bool }}"
        names: "{{ ['test1', 'test2'] | map('replace', 'test', 'prod') | list }}"
        indexes: "{{ range(0, 3) | list }}"

    - name: Kiểm tra giá trị và kiểu
      ansible.builtin.assert:
        that:
          - replicas is number
          - replicas == 3
          - enabled is boolean
          - enabled == false
          - names is sequence
          - names is not string
          - names == expected_names
          - indexes == [0, 1, 2]

    - name: Predicate boolean trả về đúng
      ansible.builtin.assert:
        that:
          - current_hostname == 'localhost'
          - current_hostname | length > 0
          - not enabled

    - name: Chứng minh condition dùng dữ liệu native
      ansible.builtin.debug:
        msg: "Chưa bật deploy; test an toàn đã hoàn tất."
      when: not enabled
~~~

Chạy:

~~~bash
# Không thực thi trên production; chỉ localhost trong EE thử nghiệm.
ansible-playbook -i localhost, -c local playbooks/regression.yml

# Mỗi lần sửa điều kiện, chạy lại trên EE đích.
ansible-playbook -i localhost, -c local \
  playbooks/regression.yml --syntax-check
~~~

**Ý nghĩa:** những assertion đầu kiểm tra **kiểu dữ liệu** và giá trị, những assertion sau kiểm tra **boolean logic**. Không nên chỉ in `type_debug` rồi đoán đúng; test phải thất bại khi contract không được đáp ứng.

### 12.1. Thêm test âm tính trong lab

Tạo **một bản thử riêng** (không trộn vào CI production) có một task sai:

~~~yaml
# Cố tình sai: không đưa vào playbook production.
- name: Mong đợi báo lỗi non-boolean
  ansible.builtin.debug:
    msg: "Không chạy nếu condition bị từ chối"
  when: inventory_hostname
~~~

Khi dùng `ansible-core 2.19` với kiểm tra mặc định, nó sẽ báo lỗi vì giá trị hostname là string. Sau đó sửa bằng predicate `inventory_hostname | length > 0` hoặc so sánh với một hostname được phép.

Cũng có thể tạo chuỗi từ module result chứa `{{ ... }}` giả để chứng minh **không nên cho dữ liệu trở thành template**. Chỉ thử trên dữ liệu vô hại; không cố đưa payload thực thi mã hay đọc secret thật vào log.

### 12.2. Test kiểu boolean ở nơi vận hành thực sự

Nếu production sử dụng Survey, biến môi trường hoặc extra vars, fixture localhost chưa đủ. Phải test **cùng đường nạp biến**:

- AWX Survey có thể chuyển giá trị theo kiểu đã khai báo; kiểm tra chính kiểu mà job nhận được.
- `-e key=value` dạng CLI và `-e @vars.yml` không nên được giả định luôn mang cùng kiểu. Test hợp đồng ở đầu playbook.
- Dynamic inventory có thể trả dữ liệu kiểu khác inventory YAML tĩnh.
- Plugin lookup có thể trả string bất kể nội dung giống `true`/`false`.
- Một task `register` trả dict/list do module quyết định, không theo giả định từ tên biến.

Trong production, không dùng `debug: var=hostvars` để soi kiểu nếu inventory có secret. Kiểm chứng bằng `assert` trên schema và chỉ xuất kết luận an toàn.

## 13. Troubleshooting theo thông báo lỗi

| Triệu chứng sau nâng cấp | Nguyên nhân điển hình | Cách sửa bền vững |
|---|---|---|
| `Conditionals must have a boolean result` | `when`/`assert` trả string/list/dict/number | Viết predicate rõ: so sánh, `is defined`, `| length > 0` hoặc parser bool đã validate |
| `Conditional expressions must be strings` | YAML parse phần tử `assert.that` thành mapping | Quote toàn bộ expression chứa dấu `: ` |
| `Template delimiters are not supported in expressions` | `{{ ... }}` lồng trong `when`/`assert` | Dùng tên biến trực tiếp trong Jinja expression |
| Chuỗi `"false"` dẫn đến nhánh sai | Dữ liệu từ env/CLI chưa chuyển kiểu | Validate enum string rồi chuyển `| bool` |
| Biến danh sách trở thành string | Dùng filter string trên container | `map`/`list` hoặc parser dữ liệu tường minh |
| Một giá trị từ template thành `None` | Kết quả không tạo output dưới native mode | Xử lý `is none` và trả `''` rõ khi cần string |
| `Type 'range' is unsupported for variable storage` | `range()` được trả như đối tượng range | `range(...) | list` |
| String `{{...}}` trong module result không render | Giá trị không trusted hoặc kỳ vọng multi-pass | Xem provenance; dùng biểu thức trusted ở playbook, không render data lần hai |
| Lỗi undefined chỉ lộ ở bước sau | Lazy templating trì hoãn đánh giá nested field | Validate field thực sự cần, test cases với input thiếu |
| `omit` dẫn đến trường bị thiếu | Placeholder bị loại sớm trong loop | Dùng `default(omit)` tại nơi module argument phù hợp |
| Lỗi chỉ ở AWX, không ở laptop | EE/version/collection/plugin khác | So sánh EE digest, Git revision, `ansible --version` trong runtime |
| Test pass nhưng role ghi file mỗi lần | Idempotence bị che hoặc input biến động | Molecule, verify và sửa module/template |
| Task gây đổi ngoài phạm vi | Conditional/boolean sai, biến đầu vào không được validate | Chặn rollout, review allowlist, scope và RBAC |
| Mã plugin inventory bắt đầu không render var | Plugin tự tạo template string thiếu trust annotation | Xem API plugin và nguồn trusted; không gắn trust cho input API tùy ý |

### 13.1. Không phân loại lỗi chỉ theo số chữ `v`

Tăng `-vvvv` có thể hữu ích cho SSH, nhưng với lỗi template nên ưu tiên:

1. Đọc **message** có loại dữ liệu và vị trí biểu thức.
2. Xác định runtime Ansible/EE và version collection.
3. Kiểm tra loại biến ở fixture giả hoặc assertion, tránh in raw secret.
4. Xác định expression có trả bool không.
5. Đối chiếu trust/provenance của string không được render.
6. Viết test regression sau khi sửa; chỉ sau đó chạy canary.

## 14. Kiểm soát bảo mật và rủi ro trong lúc nâng cấp

Thay đổi trust model cải thiện ranh giới bảo mật, nhưng upgrade vẫn có rủi ro vận hành:

- Một conditional cũ bị từ chối có thể làm job dừng giữa quá trình rollout.
- Một conditional “luôn đúng” được sửa đúng có thể làm **giảm** phạm vi task chạy; cần verify desired state trên mọi nhóm host.
- Chuyển list thành string có thể thay cấu hình template, khiến service restart hoặc drift.
- Untrusted API data được dùng như literal có thể chứa ký tự đặc biệt; template của ứng dụng đích vẫn phải escape đầu ra.
- Sử dụng `trust_as_template` sai với input ngoài có thể mở cửa template injection.
- Verbosity cao, `--diff` và `debug` có thể phát tán dữ liệu đã giải mã từ Vault.
- Tùy chọn tương thích chỉ làm job “chạy tiếp”, không bảo đảm điều kiện có ý nghĩa đúng.

### 14.1. Nguyên tắc an toàn

1. **Dùng dữ liệu giả** cho regression và CI; không in token/password để xác định kiểu.
2. **Bảo vệ task nhạy cảm** bằng `no_log: true` và `diff: false`; không in raw `register`.
3. **Hạn chế quyền** IAM/SSH/WinRM và giới hạn Inventory/Limit khi canary.
4. **Review vars plugins và inventory plugins** tạo string từ dữ liệu bên ngoài; không nâng trust vô điều kiện.
5. **Pin EE image digest**, version core/collections, Git commit và ghi lại test.
6. **Không dùng cấu hình tương thích kéo dài** để tắt lỗi boolean hoặc embedded template.
7. **Có rollback riêng** cho EE/playbook và kế hoạch khôi phục trạng thái máy nếu đã apply thay đổi.

## 15. Bài tập thực hành: sửa role sau khi chuyển EE

**Tình huống:** Đội Platform quản lý role triển khai ứng dụng Java. CI mới dùng `ansible-core 2.19` trong EE; các biến từ Survey/CI có `APP_ENABLED="false"` và `REPLICAS="3"`. Một số task dùng `when: app_enabled_raw`, `when: inventory_hostname {{ comparator }} 'localhost'` và filter `replace` trực tiếp lên danh sách tên ứng dụng.

### Nhiệm vụ

1. Giải thích vì sao role chạy ở EE cũ nhưng có thể fail ở bản nâng cấp dù YAML vẫn hợp lệ.
2. Tạo bảng phân biệt YAML `false` và `"false"`, `3` và `"3"`, list và chuỗi nhìn như list.
3. Viết assertion bắt `APP_ENABLED` phải thuộc `true/false` và `REPLICAS` phải là số nguyên dương trong khoảng được phê duyệt.
4. Dùng `| bool` và `| int` sau validation; kiểm tra kết quả bằng `is boolean`, `is number`.
5. Sửa `when: app_enabled_raw` thành điều kiện dựa trên biến boolean native đã chuẩn hóa.
6. Sửa điều kiện có `{{ comparator }}` lồng bên trong bằng phép so sánh tường minh; giải thích vì sao không xây mã Jinja từ string.
7. Sửa filter xử lý list bằng `map('replace', ...) | list`.
8. Tạo một trường hợp template có thể trả `None`; thay bằng hợp đồng string rõ nếu consumer cần chuỗi.
9. Tạo list từ `range(0, 3) | list` và xác minh bằng assertion.
10. Giả lập một API trả chuỗi chứa `{{ external_expression }}`; giải thích vì sao chuỗi ấy phải là data, không được chạy thêm một lượt template.
11. Nếu có plugin inventory tùy biến, xác định giá trị template trusted được tạo từ nguồn nào và có cần `trust_as_template` thật không.
12. Chạy `playbooks/regression.yml` trên EE thử nghiệm; thu kết quả không có credential thật.
13. Kiểm tra Molecule/idempotence cho role, dùng `--check --diff` khi an toàn, thử một canary và xác minh trạng thái.
14. Lập ma trận rollback gồm Git revision, EE digest, collection versions và phương án ứng dụng/hạ tầng nếu job đã thay máy.

### Câu hỏi tự kiểm tra

- Vì sao Native Jinja Mode không đồng nghĩa chuỗi `"3"` tự trở thành integer?
- `when: inventory_hostname` thất bại do YAML hay do conditional trả string?
- Lúc nào nên dùng `| bool`, lúc nào nên so sánh với `'production'`?
- Vì sao `is truthy` không phải parser an toàn cho chuỗi `"false"`?
- Tại sao template nằm trong một module result có thể không được evaluate?
- Một template được trusted có nghĩa là dữ liệu nó in ra không chứa secret không?
- Tùy chọn `ALLOW_BROKEN_CONDITIONALS` giải quyết nguyên nhân hay chỉ cho phép tương thích?
- `ALLOW_EMBEDDED_TEMPLATES` có làm multi-pass templates tùy ý được hỗ trợ không?
- Vì sao không nên đánh dấu trust cho mọi chuỗi trả về từ API hoặc Survey?
- Vì sao rollback EE không tự khôi phục file cấu hình đã được áp dụng trên host?

**Tiêu chí đạt:** Người học sửa được điều kiện non-boolean và nested template; các biến có đúng native type; API output chỉ là dữ liệu; regression chạy được trên EE đích; không rò rỉ secret; kế hoạch canary, rollback và quản lý version rõ ràng.

## 16. Tổng kết và tài liệu chính thức

**Nâng cấp Ansible không chỉ là đổi phiên bản package.** Với thay đổi lớn ở `ansible-core 2.19`, engine ngừng dựa vào các phép chuyển kiểu chuỗi ngầm, yêu cầu conditional trả boolean đúng nghĩa và chỉ cho phép các string có nguồn trusted làm template có thể thực thi. Những thay đổi này giúp giảm lỗi logic âm thầm và rủi ro template injection, nhưng cũng làm lộ các giả định chưa rõ trong playbook/role cũ.

Cách xử lý bền vững là **giữ đúng kiểu dữ liệu, viết predicate rõ, không lồng template, tách code trusted khỏi data untrusted, test trên EE mới và chạy canary trước production**. Duy trì compatibility flags chỉ như biện pháp chuyển tiếp được phê duyệt, có thời hạn và phải có test theo dõi việc loại bỏ.

Tài liệu tham khảo chính thức, nên đối chiếu theo bản đang triển khai:

- [Ansible-core 2.19 Porting Guide](https://docs.ansible.com/projects/ansible/latest/porting_guides/porting_guide_core_2.19.html): native types, điều kiện boolean, multi-pass, template trust, lazy templating, `range` và `omit`.
- [Ansible 12 Porting Guide](https://docs.ansible.com/projects/ansible/latest/porting_guides/porting_guide_12.html): bối cảnh phát hành Ansible dựa trên core 2.19.
- [Ansible-core 2.20 Porting Guide](https://docs.ansible.com/projects/ansible-core/2.20/porting_guides/porting_guide_core_2.20.html): kiểm tra các thay đổi khác khi đi tiếp từ 2.19 lên 2.20.
- [Ansible Configuration Settings](https://docs.ansible.com/projects/ansible/latest/reference_appendices/config.html): `ALLOW_BROKEN_CONDITIONALS`, `ALLOW_EMBEDDED_TEMPLATES` và cấu hình liên quan.
- [Ansible — Conditionals](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_conditionals.html): cách viết `when` và biểu thức kiểm thử.
- [Ansible — Filters](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_filters.html): chuyển kiểu dữ liệu và filter Jinja2.
- [Ansible — Variable precedence](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html): nguồn biến, kiểu dữ liệu và sự khác biệt giữa inventory và extra vars.

