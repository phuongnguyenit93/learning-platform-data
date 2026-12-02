# Hiểu phạm vi biến ở play, host và role trong Ansible

## 1. Vì sao phạm vi biến quyết định kết quả playbook?

Ansible dùng biến để cấu hình máy đích một cách linh hoạt: cùng một playbook có thể cài gói, dựng template Jinja2, lựa chọn cổng ứng dụng và thay đổi chính sách triển khai cho nhiều nhóm máy. Khi dự án lớn dần, một tên biến như `app_port` có thể xuất hiện trong inventory, `group_vars`, `host_vars`, một play, role hoặc một task. Muốn biết giá trị cuối cùng, cần trả lời **hai câu hỏi khác nhau**:

1. **Phạm vi (scope):** Biến có thể được dùng ở đâu, dành cho host hoặc play nào, và tồn tại đến lúc nào?
2. **Mức ưu tiên (precedence):** Nếu nhiều nguồn định nghĩa cùng một tên biến trong ngữ cảnh đang xét, giá trị của nguồn nào thắng?

Nhầm lẫn giữa hai khái niệm gây ra những lỗi khó phát hiện: giá trị đã đặt ở play trước không còn ở play sau; một host lấy nhầm cổng của group; biến nội bộ của role vô tình thay thế cấu hình người dùng; hoặc task đọc biến từ host khác trước khi host đó tạo ra dữ liệu.

Bài học tập trung vào **phạm vi biến ở play, host và role**, trong bối cảnh quản lý cấu hình Ansible bằng inventory, playbook, roles và template Jinja2. Sau bài này, người học có thể:

- Phân biệt **play scope**, **host scope** và phạm vi dữ liệu bên trong role.
- Đặt biến tại `vars`, `vars_files`, `group_vars`, `host_vars`, `defaults/main.yml` và `vars/main.yml` đúng mục đích.
- Hiểu giá trị của `register`, `set_fact`, `include_vars` và cách truy cập `hostvars` giữa các play.
- Đọc kết quả ghi đè biến theo từng host và giải thích vì sao role defaults khác role vars.
- Thiết kế giao diện biến cho role rõ ràng, tránh dựa vào việc lộ biến nội bộ, đồng thời hạn chế tiết lộ secrets.

## 2. Bản đồ các phạm vi biến

Trong mô hình Ansible, các nhóm phạm vi hữu ích nhất là **global**, **play** và **host**. Role là một **đơn vị tái sử dụng có cơ chế nạp và công bố biến riêng**, nên cần xem cả cách role được gọi.

| Phạm vi / nguồn | Ví dụ | Có hiệu lực ở đâu? | Sau khi chuyển play? |
| --- | --- | --- | --- |
| **Global / đầu vào chung** | `--extra-vars`, tùy chọn CLI, cấu hình Ansible | Liên quan đến toàn bộ lần chạy theo quy tắc của từng loại đầu vào | `--extra-vars` có thể dùng trong các play; tùy chọn CLI và config không phải lúc nào cũng là biến Jinja2 |
| **Play scope** | `vars`, `vars_files`, `vars_prompt` của một play | Các task và role nằm trong **play đó** | Không nên coi là biến tồn tại trong play kế tiếp |
| **Block/task scope** | `vars` của block hoặc task | Các task thuộc block hoặc riêng task | Hết hiệu lực khi ra khỏi phạm vi tương ứng |
| **Host scope** | Inventory host/group vars, facts, `set_fact`, `register`, `include_vars` | Dữ liệu gắn với **từng inventory host**; tra cứu qua `hostvars` khi thích hợp | Có thể được dùng ở các play sau **trong cùng lần chạy**, nếu đã được tạo/nạp |
| **Role defaults** | `roles/my_role/defaults/main.yml` | Giá trị mặc định của role, chịu cơ chế công bố biến của cách nạp role | Không nên dựa vào việc role default tự động xuất hiện ở mọi play |
| **Role vars** | `roles/my_role/vars/main.yml` | Biến thuộc role, thường có độ ưu tiên cao và chịu cơ chế công bố biến | Không phải API chung ổn định cho play khác |
| **Role parameters** | Biến truyền khi gọi role hoặc `include_role` | Giá trị cấu hình cho lần gọi role; có ưu tiên riêng | Không mặc nhiên là biến của các play sau |

Sơ đồ bên dưới biểu diễn một play có hai host và một role. Mỗi host có dữ liệu riêng, trong khi biến đặt ở play được dùng chung trong ngữ cảnh các task/role của play đó:

```mermaid
flowchart TD
    G["Playbook: nhiều play"]
    P1["Play 1: vars / vars_files"]
    P2["Play 2: vars khác, nếu có"]
    H1["Host web01: inventory + facts + set_fact"]
    H2["Host web02: inventory + facts + set_fact"]
    R["Role: defaults + vars + tasks"]
    T["Task / Jinja2: giải quyết biến theo host và task"]
    G --> P1
    G --> P2
    P1 --> T
    H1 --> T
    H2 --> T
    R --> T
    T --> O["Giá trị cuối cùng theo quy tắc precedence"]
```

Sơ đồ thể hiện nguồn và phạm vi, **không phải đồ thị thứ tự ưu tiên**. Một giá trị trong host scope có thể bị biến play hoặc biến role ghi đè nếu các nguồn này có ưu tiên cao hơn.

## 3. Play scope: dữ liệu của một play

### 3.1. Khai báo bằng `vars` và `vars_files`

Ví dụ hai play hoạt động trên cùng nhóm host:

```yaml
---
- name: Play cấu hình web
  hosts: web
  gather_facts: false
  vars:
    release_channel: stable
    maintenance_mode: false
  tasks:
    - name: Hiển thị biến của play thứ nhất
      ansible.builtin.debug:
        msg: "{{ inventory_hostname }} chạy nhánh {{ release_channel }}"

- name: Play kiểm tra trạng thái sau cấu hình
  hosts: web
  gather_facts: false
  tasks:
    - name: Kiểm tra không phụ thuộc ngầm vào vars của play trước
      ansible.builtin.debug:
        msg: "release_channel={{ release_channel | default('chưa khai báo ở play này') }}"
```

Ở play đầu, các task và role được gọi trong play có thể dùng `release_channel` và `maintenance_mode`. Khi chuyển sang play thứ hai, **không được mặc định rằng các giá trị từ `vars` của play đầu vẫn còn**. Giá trị thực tế ở play hai có thể đến từ nguồn khác, chẳng hạn inventory hoặc `--extra-vars`, nên ví dụ sử dụng filter `default` để xử lý trường hợp không có biến.

Nếu dữ liệu cấu hình của một play dài, có thể dùng:

```yaml
- name: Triển khai ứng dụng
  hosts: web
  vars_files:
    - vars/release.yml
  tasks:
    - name: Hiển thị kênh phát hành
      ansible.builtin.debug:
        var: release_channel
```

Tệp `vars/release.yml` chứa dữ liệu YAML như `release_channel: stable`. **`vars_files` được khai báo cho play**; đường dẫn là tệp dữ liệu ở control node. Chỉ việc đặt tệp này trong dự án không khiến nó tự nạp thành host vars của mọi play.

### 3.2. Biến ở block và task có phạm vi hẹp hơn

```yaml
- name: Minh họa biến cục bộ của task
  hosts: web
  gather_facts: false
  vars:
    greeting: "xin chào từ play"
  tasks:
    - name: Task ghi đè biến greeting
      ansible.builtin.debug:
        msg: "{{ greeting }}"
      vars:
        greeting: "xin chào từ task"

    - name: Task kế tiếp dùng giá trị ở play
      ansible.builtin.debug:
        msg: "{{ greeting }}"
```

Task đầu dùng `greeting` của task nên in “xin chào từ task”; task sau dùng `greeting` của play nên in “xin chào từ play”. Biến khai báo bằng `vars` trong một block cũng được dùng bởi các task bên trong block theo quy tắc ưu tiên, nhưng không nên coi là một giá trị host tồn tại vĩnh viễn.

**Khi dùng:** đặt thông tin điều phối của một play, phiên bản phát hành cho một đợt triển khai hoặc cờ kiểm soát giai đoạn vào play scope. Nếu cùng một dữ liệu cần dùng xuyên nhiều play và có ý nghĩa theo từng host, cân nhắc inventory host vars hoặc tạo host-scoped variable bằng một task phù hợp.

## 4. Host scope: dữ liệu gắn với từng máy

### 4.1. Inventory, `group_vars` và `host_vars`

Ví dụ inventory:

```ini
[web]
web01 ansible_host=192.0.2.11
web02 ansible_host=192.0.2.12
```

`192.0.2.x` là địa chỉ tài liệu, chưa phải máy thực tế. Thư mục biến đặt cạnh tệp inventory:

```text
inventory.ini
group_vars/
  web.yml
host_vars/
  web02.yml
```

Nội dung:

```yaml
# group_vars/web.yml
app_port: 8081
app_environment: staging
```

```yaml
# host_vars/web02.yml
app_port: 9090
```

Vì cả hai host đều thuộc group `web`, `web01` nhận `app_port=8081`. `web02` có giá trị riêng ở `host_vars`, nên `app_port=9090` khi chỉ xét các biến inventory và không có nguồn ưu tiên cao hơn. Đây là dữ liệu **host-scoped**: cùng một task dùng `{{ app_port }}` nhưng kết quả khác nhau trên hai host.

Các biến ở `group_vars/all.yml` cũng được chuyển thành ngữ cảnh của **mỗi host**, chứ không phải một object toàn cục bất biến dùng chung. Khi một host thuộc nhiều group, Ansible hợp nhất group vars theo quy tắc về group cha/con, thứ tự group và `ansible_group_priority`; có thể cần kiểm tra nguồn xung đột.

### 4.2. `register` và `set_fact` tạo dữ liệu theo host

Kết quả task có thể được lưu bằng `register`:

```yaml
- name: Đọc user thực thi trên mỗi máy
  ansible.builtin.command: id -un
  register: whoami_result
  changed_when: false

- name: Hiển thị user của máy đang xử lý
  ansible.builtin.debug:
    msg: "{{ inventory_hostname }}: {{ whoami_result.stdout }}"
```

`whoami_result` là kết quả **riêng của từng host**, không phải kết quả dùng chung giữa các host. Nó chỉ có nội dung mong đợi sau khi task đã chạy thành công; nếu task bị bỏ qua, thất bại hoặc host không truy cập được thì phải kiểm tra trạng thái kết quả trước khi đọc các field như `stdout`.

`set_fact` tạo biến host trong lúc chạy:

```yaml
- name: Tạo endpoint theo cổng của từng host
  ansible.builtin.set_fact:
    app_endpoint: >-
      http://{{ ansible_host | default(inventory_hostname) }}:{{ app_port }}/health

- name: Kiểm tra endpoint vừa tạo
  ansible.builtin.debug:
    var: app_endpoint
```

Khi task đã chạy, `app_endpoint` được gắn vào host tương ứng và có thể được dùng ở **play sau trong cùng lần chạy**. Khác với `vars` của play, việc tạo bằng `set_fact` làm thay đổi dữ liệu gắn với host. Nó **không tự lưu qua những lần chạy `ansible-playbook` độc lập**, trừ khi bạn cấu hình fact caching và sử dụng khả năng cache tương ứng.

`include_vars` cũng có thể nạp biến từ tệp vào ngữ cảnh của host trong runtime. Đừng nhầm nó với `vars_files`: hai cơ chế có thời điểm nạp và quy tắc scope/precedence khác nhau.

### 4.3. `hostvars`: truy cập biến của host khác

Ansible cung cấp magic variable `hostvars` như một bảng tra cứu các host và biến mà Ansible biết:

```yaml
- name: In cổng của web02 từ task trên web01
  ansible.builtin.debug:
    msg: "web02 port={{ hostvars['web02']['app_port'] }}"
  when: inventory_hostname == 'web01'
```

Ở ví dụ inventory phía trên, `hostvars['web02']['app_port']` là `9090` nếu không có biến ưu tiên cao hơn. Tuy nhiên, truy cập **biến động** do `register` hoặc `set_fact` của host khác chỉ an toàn sau khi host đó đã thực hiện task tạo ra biến; không được mặc định mọi host đều đã chạy xong trong môi trường song song hoặc khi `serial` chia batch.

Facts của host khác cũng chỉ sẵn sàng khi chúng đã được thu thập, nạp từ fact cache hoặc nguồn tương ứng. Với biến có thể thiếu, kiểm tra sự tồn tại hoặc dùng `default` thích hợp trước khi dựng template. Tránh xuất toàn bộ `hostvars` vào log, vì có thể chứa biến nhạy cảm.

## 5. Role scope: giao diện cấu hình và biến nội bộ của role

Role tổ chức nhiều task, handler, template và biến thành một đơn vị tái sử dụng. Hai vị trí khai báo quan trọng:

```text
roles/
  web_app/
    defaults/
      main.yml
    vars/
      main.yml
    tasks/
      main.yml
    templates/
      ...
```

### 5.1. Role defaults: giá trị mặc định để người gọi tùy chỉnh

`roles/web_app/defaults/main.yml`:

```yaml
---
app_port: 8080
app_health_path: /health
```

Biến trong `defaults/main.yml` có **độ ưu tiên rất thấp**. Vì vậy role có thể cung cấp giá trị mặc định cho người dùng, nhưng inventory, play hoặc tham số được truyền khi gọi role thường có thể ghi đè. Đây là lựa chọn tốt cho các tùy chọn public như cổng dịch vụ, đường dẫn cấu hình hay cờ bật/tắt tính năng.

Ví dụ một host có `app_port: 9090` trong `host_vars` thì role sẽ dùng `9090` thay cho mặc định `8080`, trừ khi nguồn khác ưu tiên cao hơn lại thay đổi nó.

### 5.2. Role vars: cấu hình nội bộ ít nên bị ghi đè

`roles/web_app/vars/main.yml`:

```yaml
---
web_service_package: nginx
```

`vars/main.yml` có **độ ưu tiên cao hơn play vars và đa số inventory vars**. Do đó, dùng nó cho các hằng số hoặc chi tiết triển khai tương đối cố định của role. Nếu đặt `app_port` vào `vars/main.yml` thì người dùng có thể bất ngờ không ghi đè được cổng bằng `host_vars` hay `vars` của play. Không dùng role vars để chứa tất cả các tùy chọn mà người gọi cần cấu hình.

Không phải biến trong role tuyệt đối “private” hay không thể ghi đè. Cơ chế công bố biến ra ngoài role phụ thuộc **cách nạp role và cấu hình phiên bản Ansible**. Đồng thời, một số nguồn ưu tiên cao hơn role vars vẫn có thể ghi đè giá trị của chúng. Hãy phân biệt “biến bên trong role” theo thiết kế API với mức ưu tiên biến theo cơ chế Ansible.

### 5.3. Role nhận biến từ play và host

Một role được gọi cho nhiều host có thể tham chiếu đồng thời:

- `app_port` từ role defaults hoặc từ inventory host/group vars.
- `release_channel` từ `vars` trong play hiện tại.
- `inventory_hostname` để nhận biết host đang xử lý.
- `web_service_package` từ `vars/main.yml` của chính role.

Khi Jinja2 render `{{ app_port }}`, Ansible giải quyết biến trong **ngữ cảnh của host và task đang thực hiện**. Vì vậy cùng một role có thể tạo cấu hình khác nhau trên `web01` và `web02` dù định nghĩa role chỉ có một bản.

### 5.4. `include_role`, `import_role` và việc công bố biến

Đối với role được gọi động:

```yaml
- name: Chạy role mà không công bố defaults/vars ra ngoài
  ansible.builtin.include_role:
    name: web_app
    public: false
```

Với `ansible.builtin.include_role`, `public: false` là mặc định: các giá trị từ `defaults` và `vars` của role **không tự trở thành biến công khai cho các task phía sau**. Nếu chủ ý muốn các giá trị này hiện diện cho task sau khi include hoàn tất, có thể sử dụng `public: true`:

```yaml
- name: Chạy role và cho phép task sau đọc defaults/vars
  ansible.builtin.include_role:
    name: web_app
    public: true
```

Trong một số cách dùng role tĩnh, như khóa `roles` hoặc `ansible.builtin.import_role`, hành vi công bố biến có thể khác, và các mặc định liên quan còn thay đổi theo phiên bản `ansible-core`/cấu hình `DEFAULT_PRIVATE_ROLE_VARS`. Tránh xây dựng playbook phụ thuộc vào việc biến “rò rỉ” giữa role và play. Nếu task khác cần dữ liệu đầu ra của role, thiết kế một biến kết quả rõ ràng, chẳng hạn qua `set_fact`, hoặc cung cấp interface bằng những biến public được tài liệu hóa.

**Vai trò của `public`:** điều khiển việc công bố **role defaults/role vars** từ lời gọi role; nó không ngăn một task bên trong role chủ động tạo host-scoped data bằng `set_fact`.

## 6. Ví dụ xuyên suốt: cùng một role, hai host, hai play

Ví dụ này dùng task `debug` và `set_fact` để giải thích phạm vi biến trước khi thực hiện thay đổi hạ tầng thật. Các IP chỉ là địa chỉ mẫu dùng trong tài liệu.

### 6.1. Cấu trúc dự án

```text
ansible-demo/
├── inventory.ini
├── group_vars/
│   └── web.yml
├── host_vars/
│   └── web02.yml
├── roles/
│   └── web_app/
│       ├── defaults/
│       │   └── main.yml
│       ├── vars/
│       │   └── main.yml
│       └── tasks/
│           └── main.yml
└── site.yml
```

**`inventory.ini`:**

```ini
[web]
web01 ansible_host=192.0.2.11
web02 ansible_host=192.0.2.12
```

**`group_vars/web.yml`:**

```yaml
---
app_port: 8081
```

**`host_vars/web02.yml`:**

```yaml
---
app_port: 9090
```

**`roles/web_app/defaults/main.yml`:**

```yaml
---
app_port: 8080
app_health_path: /health
```

**`roles/web_app/vars/main.yml`:**

```yaml
---
web_service_package: nginx
```

**`roles/web_app/tasks/main.yml`:**

```yaml
---
- name: Hiển thị biến role nhận được trong ngữ cảnh host
  ansible.builtin.debug:
    msg: >-
      host={{ inventory_hostname }},
      app_port={{ app_port }},
      release_channel={{ release_channel }},
      package={{ web_service_package }}

- name: Tạo dữ liệu đầu ra gắn với host hiện tại
  ansible.builtin.set_fact:
    generated_endpoint: >-
      http://{{ ansible_host | default(inventory_hostname) }}:{{ app_port }}{{ app_health_path }}
```

**`site.yml`:**

```yaml
---
- name: Play 1 - Đưa thông tin triển khai vào role
  hosts: web
  gather_facts: false
  vars:
    release_channel: stable
  tasks:
    - name: Xem cổng của host trước khi gọi role
      ansible.builtin.debug:
        msg: "{{ inventory_hostname }} có app_port={{ app_port }}"

    - name: Chạy role web_app
      ansible.builtin.include_role:
        name: web_app
        public: false

    - name: Đọc kết quả host-scoped do role vừa tạo
      ansible.builtin.debug:
        msg: "{{ inventory_hostname }} endpoint={{ generated_endpoint }}"

- name: Play 2 - Đọc lại dữ liệu host-scoped
  hosts: web
  gather_facts: false
  tasks:
    - name: Xác nhận dữ liệu đã được tạo trong Play 1
      ansible.builtin.assert:
        that:
          - generated_endpoint is defined

    - name: So sánh dữ liệu host với biến chỉ khai báo ở Play 1
      ansible.builtin.debug:
        msg: >-
          {{ inventory_hostname }}:
          endpoint={{ generated_endpoint }},
          release_channel={{ release_channel | default('không có trong Play 2') }}
```

### 6.2. Dự đoán kết quả

Giả định không có nguồn biến ưu tiên cao hơn từ môi trường chạy:

| Nơi đọc biến | `web01` | `web02` | Vì sao? |
| --- | --- | --- | --- |
| `app_port` trong role | `8081` | `9090` | Group/host vars ghi đè role default `8080`; host var riêng của `web02` thắng group var |
| `release_channel` trong Play 1 và role | `stable` | `stable` | Được khai báo ở play scope của Play 1 |
| `web_service_package` trong role | `nginx` | `nginx` | Role vars khai báo chi tiết nội bộ |
| `generated_endpoint` sau `set_fact` | `http://192.0.2.11:8081/health` | `http://192.0.2.12:9090/health` | Được tạo theo ngữ cảnh từng host |
| `generated_endpoint` trong Play 2 | Vẫn có | Vẫn có | Host-scoped data được tạo trong cùng lần chạy |
| `release_channel` trong Play 2 | Không được kế thừa từ Play 1 | Không được kế thừa từ Play 1 | Biến play không có vòng đời xuyên play |

Do role được gọi với `public: false`, không nên đọc `web_service_package` như một biến công khai ở task sau lời gọi role. Ngược lại, `generated_endpoint` vẫn được dùng ở task sau và Play 2 vì role đã **chủ động tạo biến host** qua `set_fact`.

Với ví dụ này, các task chủ yếu hoạt động qua action plugin và không cần thay đổi cấu hình máy đích. Việc dùng địa chỉ mẫu để minh họa URL không tạo ra HTTP endpoint thật; không nên suy ra ứng dụng đã chạy chỉ từ giá trị `generated_endpoint`.

### 6.3. Cách chạy và quan sát

```bash
# Kiểm tra danh sách host/biến inventory, không cần SSH
ansible-inventory -i inventory.ini --graph
ansible-inventory -i inventory.ini --host web02

# Kiểm tra cấu trúc playbook
ansible-playbook -i inventory.ini site.yml --syntax-check
ansible-playbook -i inventory.ini site.yml --list-hosts

# Chạy ví dụ để thấy biến và đầu ra theo host
ansible-playbook -i inventory.ini site.yml
```

Nếu muốn quan sát cách role và task đang đọc biến ở một host, giới hạn bằng `--limit web01` hoặc `--limit web02`. Khi dùng `--limit`, các task tạo `generated_endpoint` chỉ chạy cho host được chọn; không nên đọc biến tạo ở host bị loại khỏi play.

## 7. Precedence: có phạm vi phù hợp vẫn chưa chắc thắng

Trong trường hợp **cùng một tên** được khai báo ở nhiều nguồn, Ansible dùng quy tắc độ ưu tiên. Bảng sau chỉ nêu một **chuỗi điển hình rút gọn từ thấp đến cao**, không thay thế toàn bộ tài liệu precedence:

| Nguồn | Mức độ tương đối | Ý nghĩa khi cùng định nghĩa `app_port` |
| --- | --- | --- |
| Role defaults | Thấp | Đưa ra giá trị mặc định để nguồn khác dễ ghi đè |
| Inventory group vars | Cao hơn role defaults | Dùng giá trị chung theo group |
| Inventory host vars | Cao hơn group vars cùng lớp | Host đặc thù có thể ghi đè group |
| Play vars / `vars_files` | Cao hơn nhiều inventory vars | Giá trị tại play có thể ghi đè inventory của host |
| Role vars | Cao hơn play vars thông thường | Giá trị nội bộ của role có thể ghi đè cấu hình mà caller tưởng được tùy chỉnh |
| Block/task vars, `include_vars`, `set_fact` và role/include params | Các mức cao hơn, có thứ tự riêng | Cần kiểm tra loại biến và lúc được nạp |
| `--extra-vars` / `-e` | Rất cao | Ghi đè nhiều nguồn khác trong lần chạy |

Ví dụ nếu thêm `vars: {app_port: 7070}` vào Play 1 thì giá trị từ play thường được dùng thay cho `group_vars/web.yml` và `host_vars/web02.yml`, **nhưng vẫn có thể bị role vars với cùng tên ghi đè**. Nếu truyền `-e app_port=6060` trong lệnh chạy, giá trị extra var thường thắng tất cả các khai báo trên.

Lưu ý biến trong inventory có tính **host scope** không có nghĩa luôn cao ưu tiên hơn biến của play hay role; ngược lại, biến `vars` ở play không tự biến thành dữ liệu host persist ở các play sau chỉ vì nó thắng tại thời điểm thực thi.

Đối với cấu hình kết nối, các biến như `ansible_user`, `ansible_host` và `ansible_become` vẫn chịu quy tắc ưu tiên **variables**; chúng có thể ghi đè từ khóa playbook hoặc tùy chọn CLI trong những trường hợp được tài liệu Ansible quy định. Cần kiểm tra cả [general precedence](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html) thay vì suy theo “khai báo sau cùng”.

## 8. Những tình huống cần phân biệt kỹ

### 8.1. `set_fact cacheable: true` không đơn giản là một biến persist vĩnh viễn

```yaml
- name: Tạo dữ liệu có thể lưu qua fact cache nếu được cấu hình
  ansible.builtin.set_fact:
    app_revision: "2026.12"
    cacheable: true
```

Trong lần chạy hiện tại, `set_fact` tạo host-level variable với độ ưu tiên cao. Với `cacheable: true` và **fact cache backend được bật**, Ansible còn có thể lưu một bản dạng `ansible_fact` có độ ưu tiên thấp hơn để đọc lại ở lần chạy sau. Hai bản này có hành vi ưu tiên và xóa facts khác nhau. `meta: clear_facts` có thể xóa bản `ansible_fact` mà không xóa host variable có độ ưu tiên cao đã tạo trong cùng lần chạy. Không dựa vào `cacheable: true` như một cơ sở dữ liệu trạng thái bền vững nếu chưa cấu hình backend, thời hạn và cách xử lý xung đột.

### 8.2. Một host chưa thực thi task thì chưa có biến runtime

Giả sử Play 1 dùng `serial: 1` và có task:

```yaml
- name: Tạo token tham chiếu để điều phối trên từng host
  ansible.builtin.set_fact:
    deployment_marker: "{{ inventory_hostname }}-ready"
```

Trong batch đầu, `web01` có thể đã có `deployment_marker` trong khi `web02` chưa chạy task. Task trên `web01` đọc `hostvars['web02']['deployment_marker']` lúc này có thể gặp undefined. Tránh sử dụng hostvars để đồng bộ ngầm giữa các host trong cùng play; hãy thiết kế điểm tổng hợp sau khi dữ liệu của tất cả host cần thiết đã được tạo hoặc điều phối qua các play riêng.

### 8.3. Biến được đặt tên giống magic variable

`inventory_hostname`, `hostvars`, `groups`, `group_names`, `ansible_play_hosts` và các magic variables khác được Ansible cung cấp sẵn. Không đặt lại các tên này trong `vars`, `group_vars` hay role vars. Khi muốn truyền thông tin ứng dụng, dùng tiền tố rõ nghĩa như `app_port`, `app_environment`, `web_service_package` để tránh xung đột và giúp người đọc phân biệt biến của ứng dụng với ngữ cảnh vận hành.

### 8.4. Secrets đi theo scope nhưng vẫn cần bảo vệ

Ví dụ `database_password` có thể là host variable, group variable hoặc play variable; phạm vi chỉ giải thích **ai có thể truy cập khi chạy**, không tự mã hóa hay che nội dung đó. Sử dụng Ansible Vault hoặc secret manager để quản lý dữ liệu nhạy cảm, hạn chế quyền đọc inventory/role vars và dùng `no_log: true` cho task có thể làm lộ bí mật. Không in `hostvars` hoặc các object kết quả chứa token vào log; kết quả `ansible-inventory --host`/`--list` cũng có thể chứa biến nhạy cảm.

## 9. Chẩn đoán lỗi theo phạm vi và độ ưu tiên

| Dấu hiệu | Giải thích có thể | Cách xác minh |
| --- | --- | --- |
| `'release_channel' is undefined` ở Play 2 | Chỉ khai báo ở `vars` của Play 1 | Chuyển dữ liệu cần chia sẻ sang nguồn phù hợp; dùng `default` hoặc `assert` |
| Hai host cùng dùng cổng dù muốn khác nhau | `host_vars` chưa nạp hoặc play/role có biến ưu tiên cao hơn | `ansible-inventory --host` và kiểm tra vars ở play/role |
| Role không nhận giá trị người dùng đưa trong inventory | Biến nằm ở `vars/main.yml` của role nên ghi đè inventory | Đổi biến tùy chỉnh sang role defaults nếu đó là public option |
| Task sau `include_role` không thấy role var | Role được include với `public: false` | Công bố interface đúng cách hoặc dùng dữ liệu do role tạo ra |
| `generated_endpoint` chưa có trên host khác | Host đó chưa thực thi `set_fact`, đã bị skip hoặc bị `--limit` loại | Kiểm tra thứ tự play, batch, điều kiện và tập host |
| Tưởng giá trị `set_fact` vẫn còn trong lần chạy mới | Không bật fact cache hoặc không đặt `cacheable` phù hợp | Kiểm tra cấu hình fact cache; không giả định biến tồn tại |
| Kết quả `register` không có `stdout` | Task bị skip/fail hoặc không dùng module trả về stdout | Kiểm tra `is defined`, trạng thái result, `default` |
| `-u deployer` không có hiệu lực như dự kiến | Biến kết nối ưu tiên cao hơn tùy chọn CLI | Kiểm tra `ansible_user` và quy tắc precedence |

Khi gỡ lỗi, kiểm tra theo trình tự: **biến được khai báo ở đâu → thuộc host/play/role nào → đã được nạp/tạo vào thời điểm task chạy chưa → nguồn nào có ưu tiên cao nhất → giá trị cuối cùng sử dụng ở task**. Chỉ tăng verbosity khi cần và phải bảo vệ output chứa secrets.

## 10. Bài tập tự kiểm tra

**Câu 1.** Role `web_app` có `defaults/main.yml` đặt `app_port: 8080`. `group_vars/web.yml` đặt `app_port: 8081`, còn `host_vars/web02.yml` đặt `app_port: 9090`. Khi Play 1 chạy trên `web01` và `web02`, cổng của từng host là bao nhiêu, nếu không có nguồn khác?

**Câu 2.** Play 1 có `vars: {release_channel: stable}`, Play 2 trên cùng host không khai báo biến đó. Có thể coi `release_channel` được truyền tự động sang Play 2 không? Nên làm gì nếu cả hai play cần cùng thông tin?

**Câu 3.** Role có `vars/main.yml` đặt `app_port: 7070`, trong khi host có `app_port: 9090`. Vì sao kết quả trong role có thể là `7070`, và nên thay đổi thiết kế role như thế nào nếu người dùng được quyền chọn cổng?

**Câu 4.** Một task trong role chạy `set_fact: {generated_endpoint: "..."}`. Biến đó có thể được dùng ở play sau không? Tại sao câu trả lời khác với biến chỉ nằm trong `vars` của play?

**Câu 5.** Một role được gọi qua `include_role` với `public: false`. Task sau role muốn đọc `web_service_package` trong `vars/main.yml` của role. Điều gì cần lưu ý? Có cách nào thiết kế interface rõ hơn?

**Câu 6.** Host `web01` đã chạy `set_fact` nhưng `web02` chưa chạy vì `serial: 1`. Task trên `web01` đọc `hostvars['web02']['deployment_marker']` có chắc thành công không?

**Gợi ý đáp án:** (1) `web01=8081`, `web02=9090`. (2) Không; đặt ở nguồn phù hợp dùng cho cả hai play, chẳng hạn inventory host/group vars, `--extra-vars` khi cần hoặc biến host chủ động tạo trong runtime. (3) Role vars có ưu tiên cao hơn host vars; chuyển tùy chọn public sang `defaults/main.yml` và tài liệu hóa giao diện. (4) Có trong cùng lần chạy nếu host đã tạo thành công, vì `set_fact` tạo host-scoped variable. (5) Role vars/defaults không được công bố ra ngoài theo cách include này; nên dùng output được tài liệu hóa hoặc công bố có chủ đích. (6) Không; biến của host thứ hai chưa chắc tồn tại.

## Tài liệu tham khảo

- [Ansible — Using variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html)
- [Ansible — Variable precedence and scope](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html)
- [Ansible — Using roles](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_reuse_roles.html)
- [Ansible — ansible.builtin.include_role](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/include_role_module.html)
- [Ansible — ansible.builtin.set_fact](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/set_fact_module.html)
- [Ansible — Discovering variables: facts and magic variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_vars_facts.html)
