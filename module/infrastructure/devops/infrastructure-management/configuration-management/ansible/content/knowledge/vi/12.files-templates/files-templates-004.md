# Chọn lineinfile, blockinfile hoặc template theo quyền sở hữu tệp

## 1. Vì sao không nên chọn module chỉ dựa vào số dòng cần sửa?

Ansible có nhiều module để quản lý tệp trên managed node. Ba lựa chọn thường gặp là `ansible.builtin.lineinfile`, `ansible.builtin.blockinfile` và `ansible.builtin.template`. Nhìn bề ngoài, chúng lần lượt xử lý **một dòng**, **một vùng nhiều dòng** và **toàn bộ nội dung sinh từ Jinja2**. Nhưng nếu chỉ đếm số dòng mà không xét **ai chịu trách nhiệm đối với tệp**, playbook có thể làm mất cấu hình của ứng dụng, xung đột với công cụ khác hoặc không còn idempotent.

Ví dụ: tệp `/etc/example-app/agent.conf` do nhà cung cấp ứng dụng tạo, nhóm vận hành chỉ được phép chỉnh tham số `MaxConnections`. Dùng `template` ghi đè toàn bộ tệp có thể xóa các tùy chọn của vendor. Ngược lại, nếu tổ chức sở hữu **toàn bộ** tệp cấu hình, dùng hàng chục task `lineinfile` để lắp ghép từng dòng sẽ khiến trạng thái cuối khó review, khó kiểm soát thứ tự và khó loại bỏ cấu hình không còn cần thiết.

Sau bài học, người học có thể:

- Phân biệt **quyền sở hữu về mặt quản lý cấu hình** với quyền `owner`, `group`, `mode` của hệ điều hành.
- Chọn `lineinfile`, `blockinfile` hoặc `template` theo phạm vi mình được phép quản lý.
- Dùng `regexp`, `marker` và Jinja2 đúng cách để tránh trùng cấu hình.
- Kiểm tra thay đổi bằng `--check --diff`, thực hiện validate trước khi ghi và thông báo handler khi cần.
- Thiết kế playbook tránh xung đột với package manager, cloud-init, ứng dụng và nhóm vận hành khác.

**Nguyên tắc chính:** *Quyền sở hữu và hợp đồng chỉnh sửa tệp quyết định phương pháp; số dòng chỉ là một dấu hiệu phụ.*

## 2. Hai nghĩa của “quyền sở hữu tệp”

Trước khi viết task, cần tách hai khái niệm:

1. **Quyền sở hữu quản lý (management ownership):** ai được phép quyết định nội dung nào của tệp? Ansible có quản lý toàn bộ tệp, một block đánh dấu riêng, đúng một khóa, hay không được chạm trực tiếp?
2. **Quyền sở hữu hệ điều hành (filesystem ownership):** tệp thuộc UID/GID nào, có mode và quyền truy cập ra sao? Trong module Ansible, thường biểu diễn bằng `owner`, `group` và `mode`.

Một tệp có `owner: root` **không đồng nghĩa** nhóm Ansible được quyền thay thế toàn bộ tệp đó. Có thể root sở hữu tệp nhưng ứng dụng, gói cài đặt hoặc tác nhân cấu hình khác mới là nguồn sự thật của phần lớn nội dung.

| Tình huống | Phạm vi Ansible được quản lý | Lựa chọn nên ưu tiên |
| --- | --- | --- |
| Toàn bộ tệp do repository của nhóm định nghĩa, có biến Jinja2 | Toàn tệp | `template` |
| Toàn bộ tệp có nội dung tĩnh | Toàn tệp | `copy` thường đơn giản hơn `template` |
| Một tham số dạng một dòng trong tệp còn do hệ thống khác giữ | Một dòng/khóa duy nhất | `lineinfile`, nếu chỉnh trực tiếp là phương thức được hỗ trợ |
| Một vùng nhiều dòng có thể đánh dấu riêng | Một block có ranh giới ổn định | `blockinfile` |
| Tệp do chương trình sinh lại mỗi lần khởi động | Không sở hữu tệp đầu ra | Chỉnh nguồn sinh, API hoặc drop-in được hỗ trợ; tránh sửa trực tiếp |
| Định dạng có cấu trúc nghiêm ngặt như JSON | Thường phải quản lý toàn tài liệu | `template`/`copy` hoặc module chuyên dụng; marker của `blockinfile` có thể làm JSON không hợp lệ |
| Dịch vụ hỗ trợ thư mục `conf.d` hay drop-in | Có thể sở hữu **một tệp con riêng** | Dùng `template`/`copy` cho tệp con thay vì sửa tệp chính |

### Cây quyết định

```mermaid
flowchart TD
    A["Cần thay đổi cấu hình trong một tệp"]
    B{"Có được quản lý toàn bộ tệp này?"}
    C{"Nội dung có biến động theo host/môi trường?"}
    D["template: sinh toàn bộ tệp từ .j2"]
    E["copy: quản lý toàn bộ tệp tĩnh"]
    F{"Có cơ chế drop-in/API chính thức?"}
    G["Dùng drop-in hoặc API; sở hữu phần riêng"]
    H{"Hợp đồng cho phép sửa trực tiếp?"}
    I["Không sửa tệp đích; thay đổi nguồn quản lý"]
    J{"Phạm vi thay đổi?"}
    K["lineinfile: một dòng/khóa"]
    L["blockinfile: một block với marker hợp lệ"]
    A --> B
    B -- "Có" --> C
    C -- "Có" --> D
    C -- "Không" --> E
    B -- "Không" --> F
    F -- "Có" --> G
    F -- "Không" --> H
    H -- "Không" --> I
    H -- "Có" --> J
    J -- "Một dòng" --> K
    J -- "Một vùng nhiều dòng" --> L
```

Lưu ý: ngay cả khi ứng dụng hỗ trợ drop-in, cần hiểu **thứ tự nạp và mức ưu tiên cấu hình** của nó. Sở hữu tệp drop-in không bảo đảm giá trị được dùng nếu tệp khác có ưu tiên cao hơn.

## 3. `lineinfile`: sở hữu một dòng hoặc một khóa

### 3.1. Mục đích và mô hình idempotent

`ansible.builtin.lineinfile` bảo đảm một dòng hiện diện/không hiện diện, hoặc thay dòng khớp biểu thức chính quy bằng một dòng đích. Nó phù hợp khi:

- Một tệp hiện có phải được giữ nguyên các phần khác.
- Ứng dụng lưu mỗi tham số trên một dòng và chỉ có **một khóa có ý nghĩa**.
- Nhóm vận hành có quyền sửa khóa đó, nhưng không có quyền tái tạo toàn bộ tệp.

Giả sử tệp `/etc/example-app/agent.conf` **đã tồn tại** và định dạng cho phép cấu hình:

```ini
# Tham số do hệ thống tạo và vận hành cùng quản lý
LogLevel = info
MaxConnections = 100
Timeout = 30
```

Ansible chỉ quản lý `MaxConnections`:

```yaml
---
- name: Điều chỉnh một khóa trong tệp hiện có
  hosts: app
  become: true
  vars:
    agent_max_connections: 250
  tasks:
    - name: Đặt MaxConnections mà giữ nguyên các dòng khác
      ansible.builtin.lineinfile:
        path: /etc/example-app/agent.conf
        regexp: '^\s*#?\s*MaxConnections\s*='
        line: "MaxConnections = {{ agent_max_connections }}"
        state: present
        create: false
        backup: true
      notify: Restart example agent

  handlers:
    - name: Restart example agent
      ansible.builtin.service:
        name: example-agent
        state: restarted
```

**Đây là ứng dụng và dịch vụ giả định**, không phải cấu hình có thể chạy trên mọi Linux. Muốn thử thật phải có tệp, định dạng, handler và quyền phù hợp trên một máy lab. `create: false` giúp báo lỗi nếu tệp cần chỉnh không tồn tại, thay vì âm thầm tạo một tệp thiếu các phần cấu hình do ứng dụng quản lý.

Nếu trước đó có `MaxConnections = 100`, Ansible thay bằng `MaxConnections = 250`. Lần chạy lại với cùng dữ liệu không cần báo `changed` nếu trạng thái đã đúng. Những dòng không khớp `regexp` về nguyên tắc được giữ lại.

### 3.2. Viết `regexp` khớp cả trạng thái cũ và mới

Trong ví dụ trên:

- `^` neo đầu dòng, tránh bắt nhầm khóa nằm giữa chuỗi khác.
- `\s*` cho phép khoảng trắng đầu dòng và quanh tên khóa.
- `#?` chấp nhận một dấu comment trước tên khóa, nếu cú pháp file cho phép.
- `MaxConnections\s*=` nhận diện khóa, không phụ thuộc giá trị hiện tại.

Biểu thức tốt nên **khớp cả dòng cũ và dòng do Ansible đã ghi**. Nếu chỉ khớp `MaxConnections = 100` thì sau khi thay thành `250`, lần chạy tiếp theo có thể không thấy dòng phù hợp và thêm một dòng mới.

Có một giới hạn đáng nhớ: với `regexp` khớp **nhiều dòng**, `lineinfile` thông thường chỉ thay **dòng khớp cuối cùng**, chứ không tự dọn mọi cấu hình trùng lặp. Ví dụ tệp có ba dòng `MaxConnections = ...` có thể vẫn còn hai dòng khác sau task. Muốn bảo đảm cấu hình chỉ có một định nghĩa, cần kiểm tra trạng thái đầu vào, có quy tắc dọn trùng rõ ràng hoặc quản lý toàn tệp bằng công cụ phù hợp.

### 3.3. `search_string`, `insertafter`, `insertbefore` và `backrefs`

| Tham số | Khi dùng | Điểm cần chú ý |
| --- | --- | --- |
| `regexp` | Xác định dòng theo biểu thức chính quy | Nên khớp cả trạng thái trước và sau khi thay |
| `search_string` | Tìm chuỗi literal trong dòng | Không kết hợp với `regexp` hoặc `backrefs` |
| `insertafter` | Quy định vị trí chèn nếu không tìm thấy dòng thay thế | Có thể dùng `EOF`; chú ý anchor và khả năng lặp |
| `insertbefore` | Chèn trước mốc phù hợp nếu không có dòng thay thế | Không được dùng đồng thời với `insertafter` |
| `state: absent` | Xóa các dòng khớp yêu cầu | Có thể xóa nhiều dòng; cần viết pattern đủ chặt |
| `backrefs: true` | Cho phép tham chiếu nhóm regex trong `line` | Nếu không khớp, tệp được giữ nguyên; `insertbefore`/`insertafter` bị bỏ qua |

Ví dụ chèn một dòng trước marker có sẵn:

```yaml
- name: Đảm bảo chỉ thị tồn tại trước mốc phần mở rộng
  ansible.builtin.lineinfile:
    path: /etc/example-app/agent.conf
    regexp: '^\s*Timeout\s*='
    line: "Timeout = 45"
    insertbefore: '^# BEGIN EXTENSIONS$'
    create: false
```

Nếu dòng đã tồn tại và khớp `regexp`, module sẽ sửa dòng đó; `insertbefore` chủ yếu có ý nghĩa khi phải **chèn dòng mới**. Với định dạng mà thứ tự tham số có ý nghĩa, hãy xác nhận vị trí đúng trong tài liệu ứng dụng, không suy từ hành vi mặc định của module.

**Không nên dùng `lineinfile`** để duy trì một tệp cấu hình dài gồm nhiều khóa phụ thuộc nhau, hoặc khi cấu trúc là JSON, XML/YAML phức tạp và cần sửa theo cây dữ liệu. Regex thao tác trên dòng văn bản, không hiểu đầy đủ ngữ nghĩa của định dạng.

## 4. `blockinfile`: sở hữu một vùng nhiều dòng có ranh giới

### 4.1. Cách module xác định vùng được quản lý

`ansible.builtin.blockinfile` thêm, thay hoặc xóa một **block văn bản** giữa hai dòng marker. Module phù hợp khi một tệp lớn được chia trách nhiệm: nhóm A quản lý phần chung, nhóm B được phép duy trì một đoạn cấu hình riêng.

Ví dụ một tệp dạng văn bản cho phép comment bằng `#`, và nhóm ứng dụng chỉ sở hữu đoạn routes của mình:

```text
# Những dòng khác do hệ thống và nhóm vận hành duy trì
LogLevel = info

# BEGIN ANSIBLE MANAGED APP_ROUTES
Route = payments.internal
Route = search.internal
# END ANSIBLE MANAGED APP_ROUTES
```

Task:

```yaml
- name: Duy trì riêng danh sách routes được giao
  ansible.builtin.blockinfile:
    path: /etc/example-app/routes.conf
    marker: "# {mark} ANSIBLE MANAGED APP_ROUTES"
    insertafter: EOF
    block: |
      Route = payments.internal
      Route = search.internal
    state: present
    create: false
    backup: true
  notify: Restart example agent
```

Giả định `routes.conf` tồn tại và ứng dụng chấp nhận syntax này. Khi markers có sẵn, Ansible sẽ chỉ thay vùng giữa chúng và giữ phần ngoài vùng. Khi chưa có markers, module sẽ chèn một block mới theo vị trí đã chỉ định.

**`{mark}` là thành phần bắt buộc trong marker tùy biến** để Ansible phân biệt marker `BEGIN` và `END`. Tránh bỏ `{mark}` khỏi marker: Ansible có thể không nhận diện đúng block ở lần chạy sau và liên tục chèn thêm. Dùng marker riêng cho từng trách nhiệm:

```yaml
# Task quản lý routes
marker: "# {mark} ANSIBLE MANAGED APP_ROUTES"

# Task khác quản lý audit settings
marker: "# {mark} ANSIBLE MANAGED APP_AUDIT"
```

Nếu nhiều task `blockinfile` cùng dùng marker mặc định trên **một file**, task sau có thể ghi đè block của task trước. Marker theo namespace rõ ràng là một phần của hợp đồng sở hữu cấu hình, không chỉ là chi tiết trang trí.

### 4.2. Khi không nên dùng `blockinfile`

- **JSON** không hỗ trợ comment kiểu `# BEGIN ...`; chèn markers thường tạo JSON không hợp lệ.
- **XML/YAML/INI có quy tắc riêng** về comment, indentation và vị trí khối; cần kiểm tra marker hợp lệ và block nằm đúng ngữ cảnh. Với một số định dạng cấu trúc, nên dùng module chuyên dụng hoặc quản lý cả tài liệu.
- **Phần không có ranh giới ổn định:** nếu người khác tự ý xóa/đổi marker, Ansible có thể thêm block mới, khiến vùng cũ trở thành cấu hình trùng.
- **Nhiều công cụ cùng sửa cùng vùng:** markers chỉ giúp Ansible nhận ra đoạn của mình, không khóa được các writer khác. Nếu công cụ khác cũng thay nội dung giữa markers, hai bên vẫn có thể giằng co mỗi lần chạy.
- **Cấu hình cần đặt ở vị trí cú pháp đặc biệt:** nếu lệnh phải nằm trong một scope/section cụ thể mà `insertafter` không xác định tin cậy, không nên chèn vào cuối file một cách mặc định.

Khi chỉ sở hữu một vùng nhưng ứng dụng có **cơ chế include/drop-in**, lựa chọn tốt hơn thường là tạo một tệp riêng bằng `template` và để ứng dụng nạp nó. Khi đó Ansible sở hữu **toàn bộ tệp con** mà không cần markers chen vào tệp chính.

### 4.3. Xóa một block đã được quản lý

Khi không còn cần đoạn cấu hình:

```yaml
- name: Gỡ riêng block routes do nhóm mình quản lý
  ansible.builtin.blockinfile:
    path: /etc/example-app/routes.conf
    marker: "# {mark} ANSIBLE MANAGED APP_ROUTES"
    state: absent
    backup: true
```

Task dùng **đúng marker cũ** để tìm block. Không đổi marker rồi `state: absent` với kỳ vọng module sẽ tự tìm nội dung cũ. Việc xóa chỉ là thao tác trên nội dung file; dịch vụ có thể cần reload/restart theo tài liệu ứng dụng.

## 5. `template`: sở hữu toàn bộ nội dung file

### 5.1. Khi nào `template` là lựa chọn đúng?

`ansible.builtin.template` đọc một tệp nguồn Jinja2 từ control node, render với biến trong ngữ cảnh host/task, rồi quản lý **toàn bộ nội dung file đích** trên managed node. Nó phù hợp khi:

- Repository của nhóm là **nguồn sự thật** cho toàn bộ nội dung cấu hình.
- Cấu hình thay đổi theo `group_vars`, `host_vars`, facts hoặc role defaults.
- Cần review trạng thái cuối cùng như một tài liệu duy nhất thay vì một tập regex chắp vá.
- Có thể chấp nhận việc các chỉnh sửa ngoài Ansible trong file đích sẽ bị thay thế khi Ansible chạy lại.

Nếu nội dung hoàn toàn tĩnh, `ansible.builtin.copy` thường đơn giản hơn. Cả `copy` và `template` đều nên dùng khi nhóm có quyền quản lý **toàn bộ tệp**; khác biệt chính là `template` render Jinja2.

### 5.2. Ví dụ tạo tệp JSON do Ansible sở hữu

Giả sử ứng dụng `example-app` đọc `/etc/example-app/config.json`, và tệp này được quy định là **do Ansible quản lý toàn bộ**. Cấu trúc dự án:

```text
ansible-project/
├── inventory.ini
├── group_vars/
│   └── app.yml
├── templates/
│   └── config.json.j2
└── site.yml
```

**`group_vars/app.yml`**:

```yaml
---
agent_port: 8080
agent_enabled: true
agent_allowed_hosts:
  - "127.0.0.1"
  - "web.internal"
```

**`templates/config.json.j2`**:

```jinja2
{{ {
  'port': agent_port,
  'enabled': agent_enabled,
  'allowed_hosts': agent_allowed_hosts
} | to_nice_json }}
```

Dùng `to_nice_json` để serialize một dictionary thành JSON hợp lệ, thay vì nối chuỗi thủ công như `"enabled": "{{ agent_enabled }}"` (cách đó có thể tạo **chuỗi** thay vì boolean JSON). Đối với tên host chứa ký tự đặc biệt, bộ serialize cũng xử lý việc escape chuỗi thay vì phải tự ghép dấu nháy.

**`site.yml`**:

```yaml
---
- name: Quản lý tệp JSON do Ansible sở hữu
  hosts: app
  become: true
  gather_facts: false

  pre_tasks:
    - name: Bảo đảm thư mục cấu hình tồn tại
      ansible.builtin.file:
        path: /etc/example-app
        state: directory
        owner: root
        group: root
        mode: "0755"

    - name: Xác minh dữ liệu trước khi render
      ansible.builtin.assert:
        that:
          - agent_port is integer
          - agent_port >= 1
          - agent_port <= 65535
          - agent_enabled is boolean
          - agent_allowed_hosts is sequence
          - agent_allowed_hosts is not string

  tasks:
    - name: Render và kiểm tra JSON trước khi cập nhật
      ansible.builtin.template:
        src: templates/config.json.j2
        dest: /etc/example-app/config.json
        owner: root
        group: root
        mode: "0640"
        backup: true
        validate: "/usr/bin/python3 -m json.tool %s"
      notify: Restart example agent

  handlers:
    - name: Restart example agent
      ansible.builtin.service:
        name: example-agent
        state: restarted
```

Đây là **mô hình**: trên máy đích phải có `/usr/bin/python3` và dịch vụ `example-agent` thực tế thì bước validate/handler mới chạy được. `validate` sử dụng đường dẫn file tạm qua `%s`, cho phép từ chối nội dung JSON sai trước khi thay thế file đích. Kiểm tra JSON đúng cú pháp **chưa chứng minh** cấu hình được ứng dụng chấp nhận về mặt nghiệp vụ; nên dùng trình kiểm tra cấu hình chuyên dụng của ứng dụng nếu có.

Giả sử `group_vars/app.yml` khai báo như trên, JSON được tạo dự kiến tương đương:

```json
{
  "allowed_hosts": [
    "127.0.0.1",
    "web.internal"
  ],
  "enabled": true,
  "port": 8080
}
```

Thứ tự khóa và cách trình bày phụ thuộc bộ serialize; điều quan trọng là `enabled` vẫn là boolean JSON, `port` là number và `allowed_hosts` là array.

### 5.3. Hệ quả quản lý toàn tệp

Nếu một người sửa trực tiếp `/etc/example-app/config.json` trên máy đích, lần chạy Ansible sau có thể ghi đè thay đổi đó để đưa tệp trở về nội dung từ repository. Đây là **đặc điểm mong muốn** nếu Git là nguồn sự thật, nhưng là lỗi nghiêm trọng nếu quyền quản lý file chưa được thỏa thuận.

Để giảm xung đột, cần thống nhất: thay đổi cấu hình thông qua Git/review, ai được quyền sửa ngoài Ansible trong tình huống khẩn, cách đưa thay đổi khẩn trở lại repository, quy trình backup/rollback, và cơ chế ngăn ứng dụng tự ghi đè file đang được template quản lý.

## 6. `owner`, `group` và `mode` là yêu cầu riêng của cả ba cách

Ba module đều có các thuộc tính quản lý metadata file như `owner`, `group`, `mode`. Chúng liên quan đến **quyền truy cập trên hệ điều hành**, không quyết định Ansible được phép sửa toàn bộ hay một đoạn nội dung.

| Thuộc tính | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `owner` | Chủ sở hữu file trên managed node | Thường cần `become: true` để đặt owner khác user kết nối |
| `group` | Nhóm sở hữu file | Phải tồn tại trên máy đích và tuân theo chính sách truy cập |
| `mode` | Quyền đọc/ghi/thực thi kiểu Unix | Dùng chuỗi có dấu nháy như `"0644"`, `"0640"` để tránh diễn giải YAML/số ngoài ý muốn |
| `backup` | Tạo bản sao lưu file trước khi sửa nếu có thay đổi | Không thay thế hệ thống quản lý phiên bản hoặc quy trình rollback đầy đủ |
| `validate` | Kiểm tra nội dung qua lệnh trước khi thay tệp đích | `%s` là đường dẫn tệp tạm; validator chạy trên managed node với môi trường phù hợp |

Ví dụ chính sách:

- Cấu hình công khai thường là `"0644"` nếu người dùng khác được phép đọc.
- Tệp cấu hình chứa mật khẩu có thể yêu cầu `"0600"` hoặc `"0640"` tùy người dùng/nhóm chạy dịch vụ.
- Không chọn mode chỉ theo thói quen; phải dựa trên tài liệu ứng dụng, quyền thực thi và chính sách bảo mật.

**Chú ý:** Không phải mọi hệ thống đích đều hỗ trợ semantics owner/group/mode kiểu Unix. Các managed node Windows và một số thiết bị mạng cần module và cơ chế phân quyền riêng.

## 7. Kiểm tra thay đổi và tính an toàn trước khi ghi

### 7.1. `--check --diff`, backup và validate có vai trò khác nhau

```bash
# Xem danh sách host được chọn
ansible-playbook -i inventory.ini site.yml --list-hosts

# Kiểm tra cấu trúc playbook
ansible-playbook -i inventory.ini site.yml --syntax-check

# Dự đoán thay đổi trên một host đại diện
ansible-playbook -i inventory.ini site.yml --limit app01 --check --diff

# Chạy thật sau khi đã xác nhận phạm vi, quyền và phương án khôi phục
ansible-playbook -i inventory.ini site.yml --limit app01
```

Trong đó:

- **`--check`** cho phép module hỗ trợ dự đoán thay đổi mà không áp dụng thực tế; không phải mọi module hoặc validator đều mô phỏng được hoàn hảo.
- **`--diff`** giúp quan sát nội dung cũ/mới khi module hỗ trợ. Với tệp chứa secrets, diff có thể làm lộ thông tin; cần `diff: false` hoặc `no_log: true` tại task phù hợp.
- **`backup: true`** tạo bản sao file cũ trên managed node khi module cần thay đổi file; vẫn phải biết chỗ lưu, thời hạn, quyền và cách khôi phục.
- **`validate`** kiểm tra nội dung file tạm trước khi ghi; không phải “test integration” hay cam kết dịch vụ sẽ khởi động thành công.
- **Handler** chỉ được notify khi task thông báo `changed`. Kiểm tra và reload/restart cần thiết kế phù hợp với dịch vụ; thay file thành công không có nghĩa dịch vụ đã nạp cấu hình mới.

Với các file cấu hình quan trọng như SSH, sudoers hay reverse proxy, cần kiểm tra khả năng **khôi phục đường truy cập** nếu cấu hình mới làm mất kết nối. Không nên chạy thử tùy tiện trên toàn bộ production chỉ vì `--syntax-check` đã thành công.

### 7.2. Đặc tính atomic write và xung đột writer

Các module file của Ansible thường cố gắng cập nhật theo cơ chế an toàn, hạn chế việc file đích bị ghi dở trong quá trình thay thế. Nhưng điều đó **không tạo transaction chung** giữa nhiều task, nhiều host hoặc nhiều công cụ cùng sửa một file.

Nếu cả Ansible và một agent cấu hình khác cùng liên tục viết `/etc/example-app/agent.conf`, kết quả có thể dao động dù mỗi lần chạy riêng lẻ đều báo thành công. Với hệ thống file/mount đặc biệt, một số thao tác atomic có thể không hoạt động; tham số `unsafe_writes` tồn tại cho các trường hợp hạn chế nhưng **không nên bật mặc định** vì tăng rủi ro race/corruption.

Một quy tắc vận hành hữu ích là thiết lập **một nguồn sự thật cho mỗi vùng cấu hình**. Nếu không thể tách trách nhiệm bằng tệp con hoặc marker ổn định, hãy giải quyết xung đột giữa các nhóm/công cụ trước khi tự động hóa.

## 8. Tình huống chọn module theo hợp đồng quản lý

| Tình huống | Chọn | Lý do | Rủi ro nếu chọn sai |
| --- | --- | --- | --- |
| Nhóm chỉ được chỉnh `MaxConnections` trong file của ứng dụng | `lineinfile` | Bảo toàn nội dung ngoài khóa được giao | `template` có thể xóa cấu hình vendor |
| Nhóm sở hữu một cụm dòng có marker và file hỗ trợ comment | `blockinfile` | Có ranh giới trách nhiệm rõ | Marker trùng khiến các task ghi đè nhau |
| Nhóm quản lý mọi thuộc tính của file JSON | `template` | Cấu hình có cấu trúc, sinh một tài liệu thống nhất | `blockinfile` tạo marker làm hỏng JSON |
| Toàn file tĩnh được version-control | `copy` | Không cần Jinja2 | `lineinfile` tạo chuỗi thay đổi rời rạc khó review |
| Dịch vụ hỗ trợ `conf.d` do người dùng tạo | `template` cho một file drop-in | Tách cấu hình khỏi file của vendor | Sửa trực tiếp file chính có thể bị package update ghi đè |
| File do cloud-init hoặc ứng dụng tự tái tạo | Sửa nguồn cấu hình / API chuyên dụng | Tệp đầu ra không thuộc Ansible | Mọi thay đổi trực tiếp có thể bị mất |
| Muốn đổi một phần trong YAML/XML nhiều tầng | Module chuyên dụng hoặc quản lý toàn file được phép | Thao tác theo cấu trúc an toàn hơn regex dòng | `lineinfile` dễ làm sai indentation và cấu trúc |
| Nhiều nhóm cùng có quyền ghi một file | Ưu tiên tách file hoặc hợp đồng marker rõ ràng | Giảm xung đột quyền quản lý | Last writer wins, cấu hình dao động |

### Một ví dụ thiết kế tốt hơn: từ sửa tệp chính sang drop-in

Nếu dịch vụ hỗ trợ include:

```text
/etc/example-app/
├── agent.conf                  # vendor hoặc nhóm nền tảng sở hữu
└── conf.d/
    └── 40-team-payments.conf   # nhóm payments được sở hữu toàn bộ
```

Nhóm payments có thể quản lý `40-team-payments.conf` bằng `template` mặc dù chỉ được sở hữu một phần **cấu hình tổng thể của ứng dụng**. Khi đó phần cài đặt nền tảng vẫn ổn định; ranh giới sở hữu ở cấp **tệp con**, tránh phải chèn markers vào một file đang do nhiều người sửa. Tuy nhiên, cần xác minh ứng dụng thật sự nạp thư mục `conf.d`, thứ tự include và quy tắc override.

## 9. Các lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `lineinfile` thêm dòng mới mỗi lần chạy | `regexp` chỉ khớp giá trị cũ, không khớp dòng đã được sửa | Viết pattern khớp **cả trạng thái trước và sau** |
| Một khóa vẫn xuất hiện hai lần | Có nhiều dòng cũ cùng khớp regex, module chỉ thay dòng khớp cuối | Rà soát tệp, làm sạch trùng có kiểm soát, cân nhắc full-file ownership |
| `lineinfile` tạo file thiếu cấu hình | Dùng `create: true` khi lẽ ra file do ứng dụng tạo | Dùng `create: false` và kiểm tra điều kiện trước |
| `blockinfile` liên tục nhân bản block | Marker không có `{mark}`, marker bị thay hoặc bị xóa | Sử dụng marker duy nhất, ổn định; kiểm tra block hiện tại |
| Task B ghi đè đoạn Task A | Cùng marker mặc định trên một file | Đặt marker khác nhau cho từng vùng |
| JSON/XML không parse được sau `blockinfile` | Marker hoặc vị trí chèn không hợp lệ với định dạng | Chọn template/full-file ownership hoặc công cụ theo cấu trúc |
| `template` báo `changed` ngoài dự kiến | Dữ liệu đầu vào thay đổi, thứ tự không ổn định, whitespace Jinja, hoặc file bị công cụ khác sửa | So sánh diff, nguồn biến, chế độ ownership và cấu trúc render |
| Lỗi `Permission denied` | Quyền file/dir, user kết nối hoặc `become` không phù hợp | Kiểm tra owner/group/mode, quyền thư mục cha và chính sách sudo |
| `validate` thất bại | Nội dung render sai hoặc validator không có trên managed node | Đọc thông báo lỗi, kiểm tra cú pháp, đường dẫn validator và quyền |
| Task báo `ok` nhưng dịch vụ chưa áp dụng | Chưa reload/restart hoặc dịch vụ đọc một nguồn khác | Kiểm tra handler, log, cơ chế nạp cấu hình và precedence |
| `--diff` chứa mật khẩu/token | Module hiển thị thay đổi tệp nhạy cảm | Dùng `diff: false`/`no_log: true` và kiểm soát log/artifact |
| File thay đổi lại sau khi chạy Ansible | Gói cài đặt, cloud-init, app hoặc agent khác cũng ghi file | Chốt quyền sở hữu và chọn nguồn cấu hình chính thống |

**Trình tự xử lý lỗi:** xác định ai quản lý file → kiểm tra định dạng và đường dẫn → xác định Ansible quản lý một dòng/block hay toàn file → đối chiếu diff và quyền trên máy đích → kiểm tra validate/handler → tìm writer khác nếu cấu hình lại đổi sau chạy.

## 10. Bài tập thực hành và kiểm tra hiểu biết

### 10.1. Chọn module

Cho năm yêu cầu dưới đây, chọn phương án phù hợp và giải thích lý do:

1. Nhóm bảo mật được phép thay đúng một dòng `PermitFeature = off` trong file dài do vendor quản lý; không được đụng các dòng khác.
2. Nhóm mạng được phép quản lý một danh sách route 20 dòng trong file text có hỗ trợ comment bằng `#`. Một nhóm khác cũng quản lý một block riêng trong file này.
3. Nhóm ứng dụng sở hữu toàn bộ file cấu hình JSON, với cổng và danh sách host thay đổi theo environment.
4. Một dịch vụ hỗ trợ `conf.d`; file gốc sẽ được package manager cập nhật định kỳ.
5. Một agent tự ghi lại file cấu hình mỗi khi khởi động, khiến thay đổi thủ công biến mất.

**Đáp án gợi ý:** (1) `lineinfile` với regexp kiểm soát chặt và validate nếu có. (2) `blockinfile` với markers khác nhau, kiểm tra định dạng và vị trí chèn. (3) `template` sinh toàn JSON và validate. (4) `template`/`copy` quản lý một drop-in riêng, xác minh include precedence. (5) Không chỉnh đầu ra trực tiếp; dùng API hoặc cấu hình nguồn của agent.

### 10.2. Tìm lỗi trong playbook

Task sau được hai nhóm sao chép để quản lý hai block khác nhau:

```yaml
- name: Đảm bảo một block hiện diện
  ansible.builtin.blockinfile:
    path: /etc/example-app/routes.conf
    marker: "# BEGIN MANAGED BLOCK"
    block: |
      Route = payments.internal
```

**Câu hỏi:** Vì sao không nên dùng marker này? Hãy sửa marker sao cho có một cặp BEGIN/END ổn định và phân biệt được vùng nhóm payments với những vùng khác.

**Gợi ý:** Sửa thành `marker: "# {mark} ANSIBLE MANAGED PAYMENTS_ROUTES"`. Phần `{mark}` được thay bằng BEGIN/END. Khi nhóm khác sở hữu một block khác, nhóm đó dùng tên marker riêng.

### 10.3. Lập kế hoạch thay đổi an toàn

Một playbook `template` sẽ cập nhật `/etc/example-app/config.json` trên 50 máy production và notify restart dịch vụ. Hãy mô tả:

- Cần xác nhận **quyền sở hữu quản lý** ở cấp file như thế nào?
- Vì sao nên kiểm tra `owner`, `group`, `mode` bên cạnh nội dung JSON?
- Sử dụng `--list-hosts`, `--syntax-check`, `--check --diff`, `backup` và `validate` theo trình tự nào?
- Khi file có secrets, cần thay đổi cách dùng `--diff` và quản lý backup/log ra sao?
- Vì sao việc task thành công không tự bảo đảm dịch vụ đã hoạt động sau restart?

**Gợi ý:** Kiểm tra hợp đồng nguồn sự thật và biến của 50 host; giới hạn host thử nghiệm rồi triển khai theo đợt (`serial` hoặc `--limit`), validate cấu hình và có phương án rollback; bảo vệ diff/backup chứa dữ liệu nhạy cảm; cuối cùng kiểm tra health check/log dịch vụ sau khi handler đã chạy.

## Tài liệu tham khảo

- [Ansible — ansible.builtin.lineinfile](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/lineinfile_module.html)
- [Ansible — ansible.builtin.blockinfile](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/blockinfile_module.html)
- [Ansible — ansible.builtin.template](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/template_module.html)
- [Ansible — ansible.builtin.copy](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/copy_module.html)
- [Ansible — ansible.builtin.file](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/file_module.html)
- [Ansible — Handlers](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_handlers.html)
- [Ansible — Validating tasks with check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)
