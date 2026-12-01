# Truyền tham số bằng mapping và phân biệt keyword với tham số module

## 1. Mục tiêu bài học

Trong playbook Ansible, một task thường gồm **module cần chạy**, **tham số module** và **keyword điều khiển cách Ansible chạy task**. Tất cả đều được viết bằng YAML nên rất dễ nhầm cấp thụt lề: cùng một tên khóa như `name` có thể mang ý nghĩa khác nhau tùy vị trí, còn `when` hoặc `become` sẽ không có tác dụng đúng nếu đặt vào mapping tham số module.

Sau bài học, bạn có thể:

1. Viết tham số module theo kiểu **YAML mapping** rõ ràng, dễ kiểm tra và dễ đưa biến Jinja2 vào.
2. Phân biệt **play keyword**, **task keyword**, **tên module** và **tham số riêng của module** thông qua cấp cấu trúc.
3. Hiểu `args:` là **task keyword** chứa một mapping tham số module, và biết khi nào nên dùng cách này.
4. Nhận diện lỗi cấu trúc thường gặp liên quan đến `name`, `state`, `path`, `loop`, `when`, `become`, `register` và `vars`.
5. Kiểm tra playbook bằng `--syntax-check`, `--list-tasks` và bài lab trên `localhost` trước khi áp dụng cho nhiều máy.

Nội dung này thuộc chương **Playbook** của module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE**. Nắm đúng cấu trúc task giúp kết hợp inventory, connection, biến Jinja2, roles/collections, Ansible Vault và các bước kiểm tra thay đổi một cách nhất quán.

## 2. Một playbook có nhiều cấp mapping khác nhau

YAML mapping là cấu trúc **`key: value`**. Một mapping có thể chứa mapping con, danh sách hoặc chuỗi. Playbook thường là danh sách các **play**, mỗi play có danh sách các **task**, và mỗi task gọi module/action plugin.

Ví dụ hoàn chỉnh, không thay đổi máy:

```yaml
---
- name: Giải thích các cấp cấu trúc của playbook
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    greeting: "Xin chào từ Ansible"

  tasks:
    - name: Hiển thị thông điệp
      ansible.builtin.debug:
        msg: "{{ greeting }}"
      when: greeting | length > 0
      tags:
        - demo
```

Đọc theo cấp:

| Cấp | Khóa trong ví dụ | Vai trò |
| --- | --- | --- |
| **Play** | `name`, `hosts`, `connection`, `gather_facts`, `vars`, `tasks` | Quy định chơi trên tập host nào, kết nối và chạy những task nào |
| **Task** | `name`, `ansible.builtin.debug`, `when`, `tags` | Mô tả một thao tác và điều kiện/đặc điểm của thao tác |
| **Lệnh gọi module** | `ansible.builtin.debug:` | Chọn module `debug` thuộc collection `ansible.builtin` |
| **Mapping tham số module** | `msg: "{{ greeting }}"` | Chỉ định dữ liệu mà module `debug` nhận |
| **Danh sách** | `tasks: - ...`, `tags: - demo` | Tập phần tử có thứ tự; không phải mapping tham số module |

Ở đây `msg` thuộc **module `debug`** vì được đặt **bên dưới** `ansible.builtin.debug:`. Ngược lại, `when` và `tags` là **task keywords** vì nằm **ngang cấp** `ansible.builtin.debug:`.

```text
Play
├── hosts: localhost                    <- play keyword
├── vars: {...}                        <- play keyword
└── tasks:
    └── Task
        ├── name: Hiển thị thông điệp    <- task keyword
        ├── ansible.builtin.debug:      <- module/action
        │   └── msg: "{{ greeting }}"  <- tham số module
        ├── when: ...                   <- task keyword
        └── tags: [demo]                <- task keyword
```

**Nguyên tắc quan trọng:** Thụt lề YAML quyết định một khóa nằm ở **đối tượng nào**. Tên khóa giống nhau không đảm bảo ý nghĩa giống nhau. Hãy xác định đúng cấp trước khi tìm lỗi.

## 3. Truyền tham số module bằng YAML mapping

Cách thường nên dùng là viết tên module với dấu `:`, xuống dòng và đặt **một tham số trên một khóa riêng**.

Ví dụ tạo thư mục trên Linux:

```yaml
- name: Tạo thư mục cấu hình ứng dụng
  ansible.builtin.file:
    path: /opt/myapp/config
    state: directory
    owner: root
    group: root
    mode: '0755'
  become: true
```

Đọc ví dụ:

- `ansible.builtin.file` là tên module đầy đủ (FQCN).
- `path`, `state`, `owner`, `group`, `mode` là **tham số mà `ansible.builtin.file` hỗ trợ**. Chúng tạo thành mapping nằm dưới tên module.
- `become: true` là **task keyword** bật nâng quyền. Nó nằm ngang cấp với tên module, không nằm bên trong tham số `file`.
- `name: Tạo thư mục cấu hình ứng dụng` ở cấp task là mô tả cho người vận hành, không phải đường dẫn.

Tài liệu của từng module quy định tên tham số, kiểu dữ liệu, giá trị hợp lệ, tham số bắt buộc và cách xử lý mặc định. Ví dụ với `ansible.builtin.file`, `path` là đường dẫn (có alias `dest` và `name`), còn `state: directory` yêu cầu một thư mục tồn tại. Các module khác có thể sử dụng `name` hoặc `state` với ý nghĩa hoàn toàn khác.

### 3.1. Vì sao mapping dễ bảo trì?

Ví dụ cùng một task có thể viết dạng rút gọn `key=value`:

```yaml
- name: Tạo thư mục theo cú pháp key=value
  ansible.builtin.file: path=/opt/myapp/config state=directory mode=0755
  become: true
```

Với các giá trị đơn giản, lối viết rút gọn có thể hoạt động. Nhưng khi có biến, danh sách, đối tượng lồng nhau, dấu cách, chuỗi đa dòng hoặc kiểu boolean, mapping thường giúp kiểm tra dễ hơn:

```yaml
- name: Ghi nội dung cấu hình nhiều dòng
  ansible.builtin.copy:
    dest: /tmp/myapp-example.ini
    content: |
      [application]
      name=demo
      enabled=true
    mode: '0644'
```

Mapping giúp tránh phải tự xử lý cách tách các cặp `key=value` trong một chuỗi; các kiểu dữ liệu được thể hiện bằng cú pháp YAML và công cụ lint cũng dễ phân tích.

**Không phải mọi module đều nhận cùng tham số.** Ví dụ `dest` là tham số chính của `ansible.builtin.copy`; `ansible.builtin.file` có thể dùng `path` (và chấp nhận `dest` như alias), còn module khác có tên hoàn toàn khác. Luôn kiểm tra tài liệu module thay vì dùng một “mapping chung” cho mọi task.

### 3.2. Chú ý kiểu dữ liệu trong mapping

```yaml
- name: Tạo thư mục và đặt mode rõ ràng
  ansible.builtin.file:
    path: /tmp/example-settings
    state: directory
    mode: '0750'
  become: false
```

| Cú pháp | Ý nghĩa | Khuyến nghị |
| --- | --- | --- |
| `mode: '0750'` | Chuỗi biểu diễn quyền Unix | **Đặt trong nháy** để giữ chính xác tiền tố 0 và tránh parse số ngoài ý muốn |
| `become: false` | Giá trị boolean của task keyword | Viết `true`/`false` rõ ràng |
| `state: directory` | Chuỗi giá trị thuộc tập lựa chọn của module `file` | Tra tài liệu module để biết các lựa chọn hợp lệ |
| `path: "{{ base_path }}/config"` | Chuỗi sau khi Jinja2 render biến | Trích dẫn toàn giá trị khi bắt đầu bằng `{{ ... }}` |
| `vars: { base_path: /tmp/myapp }` | Mapping biến của play hoặc task | Biến là dữ liệu, không phải tham số module |
| `tags: [setup, config]` | Danh sách nhãn của task | Đặt ngang cấp module |

YAML có thể diễn giải giá trị không trích dẫn thành số, boolean hoặc null theo quy tắc parser. Việc dùng `mode` dạng chuỗi là đặc biệt quan trọng để tránh nhầm quyền Unix. Khi dùng Jinja2 làm đầu giá trị, viết `path: "{{ base_path }}/config"`; không viết `path: {{ base_path }}/config` vì cú pháp này không phải YAML hợp lệ.

## 4. Phân biệt keyword với tham số module

Một **keyword** là khóa mà **engine Ansible** xử lý ở một cấp đối tượng cụ thể (play, block hoặc task). Một **tham số module** là dữ liệu truyền cho module/action plugin để module thực hiện công việc.

| Khóa | Đặt ở cấp nào? | Tác dụng | Ví dụ |
| --- | --- | --- | --- |
| `hosts` | Play | Chọn host pattern trong inventory | `hosts: web` |
| `gather_facts` | Play | Quyết định thu thập facts ban đầu | `gather_facts: false` |
| `vars` | Play/block/task | Khai báo biến cho ngữ cảnh tương ứng | `vars: { app_port: 8080 }` |
| `name` | Play/task; **cũng có thể là tham số module** | Ở cấp task: mô tả; trong module: phụ thuộc module | `ansible.builtin.user: { name: deploy }` |
| `ansible.builtin.file` | Task, tên module | Chọn module cần chạy | `ansible.builtin.file:` |
| `path`, `mode`, `state` | Bên trong mapping `file` | Chỉ định đường dẫn, quyền và trạng thái cần đạt | `state: directory` |
| `dest`, `content` | Bên trong mapping `copy` | Đích và nội dung copy | `dest: /tmp/app.ini` |
| `msg` | Bên trong mapping `debug` | Thông điệp đầu ra | `msg: "done"` |
| `when` | Task/block hoặc phạm vi phù hợp | Kiểm tra điều kiện chạy, **không đặt bên trong module** | `when: enable_config` |
| `loop` | Task | Lặp task qua danh sách | `loop: "{{ dirs }}"` |
| `register` | Task | Lưu kết quả thực thi task vào biến | `register: task_result` |
| `become`, `become_user` | Play/block/task | Điều khiển nâng quyền | `become: true` |
| `tags` | Play/block/task hoặc phạm vi tương ứng | Gắn nhãn để chọn task khi chạy | `tags: [config]` |
| `notify` | Task | Thông báo handler khi task báo thay đổi | `notify: Restart myapp` |
| `delegate_to` | Task | Thực thi task thông qua host khác | `delegate_to: localhost` |
| `environment` | Play/block/task | Thiết lập biến môi trường cho task/action liên quan | `environment: { HTTP_PROXY: ... }` |
| `args` | **Task** | Mapping thứ cấp chứa **tham số module** | `args: { chdir: /tmp }` |
| `module_defaults` | Play/block/task | Đặt giá trị mặc định cho tham số module tương ứng | `module_defaults: { ... }` |

Các khóa như `name` có thể **xuất hiện ở nhiều cấp** với ý nghĩa khác nhau. Phần cần ghi nhớ là **vị trí trong YAML** mới xác định nó thuộc loại nào.

### 4.1. Cùng một từ `name`, hai ý nghĩa

```yaml
- name: Tạo tài khoản vận hành
  ansible.builtin.user:
    name: deploy
    state: present
  become: true
```

- `name` đầu tiên là **task keyword**: tiêu đề “Tạo tài khoản vận hành”.
- `name` thứ hai là **tham số của module `ansible.builtin.user`**: tên tài khoản cần quản lý.
- `state` trong `user` là trạng thái tài khoản, khác với `state: directory` trong `file`.
- `become` là task keyword để cấp quyền thực thi phù hợp.

**Lưu ý:** đây là ví dụ quản lý tài khoản Linux, có thể làm thay đổi hệ thống và cần quyền phù hợp. Bài lab `localhost` ở phần sau dùng các thao tác trong `/tmp` thay cho ví dụ này.

### 4.2. `state` thuộc về module, không phải task

**Đúng:**

```yaml
- name: Bảo đảm thư mục tồn tại
  ansible.builtin.file:
    path: /tmp/demo-data
    state: directory
```

**Sai cấp:**

```yaml
- name: Đặt state nhầm ra ngoài module
  ansible.builtin.file:
    path: /tmp/demo-data
  state: directory
```

Trong ví dụ sai, `state` được thụt lề ngang với `ansible.builtin.file` nên Ansible sẽ hiểu đó là một trường của task, trong khi task không có keyword phổ thông `state` mang ý nghĩa “tạo thư mục”. Tùy parser, task sẽ báo lỗi keyword không hợp lệ thay vì thực hiện ý định.

### 4.3. `become` và `when` ở cấp task

**Đúng:**

```yaml
- name: Tạo thư mục khi tính năng được bật
  ansible.builtin.file:
    path: /tmp/demo-data
    state: directory
    mode: '0755'
  become: false
  when: enable_demo | bool
```

**Sai:**

```yaml
- name: Đặt when và become nhầm vào module
  ansible.builtin.file:
    path: /tmp/demo-data
    state: directory
    when: enable_demo | bool
    become: false
```

Ở đoạn sai, `file` sẽ nhận `when` và `become` như thể chúng là **tham số của chính module**, nhưng module không hỗ trợ chúng. Kết quả có thể là lỗi dạng `Unsupported parameters for (ansible.builtin.file) module`. Đưa hai khóa ra ngang cấp tên module để engine Ansible xử lý.

### 4.4. `loop` và `register` cũng là task keywords

```yaml
- name: Tạo hai thư mục
  ansible.builtin.file:
    path: "/tmp/{{ item }}"
    state: directory
    mode: '0755'
  loop:
    - app_logs
    - app_cache
  register: directory_result
```

- `loop` yêu cầu Ansible chạy task theo từng `item`.
- `path` nhận giá trị Jinja2 thay đổi ở mỗi lần lặp.
- `register` lưu kết quả vào `directory_result`. Với vòng lặp, biến kết quả có danh sách `results` tương ứng các lần lặp.

Cả `loop` và `register` nằm **ngang cấp** tên module. Chúng không phải tham số của module `file`.

## 5. `args:` là task keyword đặc biệt

`args` thường gây nhầm vì **bản thân nó là task keyword**, nhưng **các khóa con bên trong lại trở thành tham số module**.

Ví dụ đúng từ cách dùng module `ansible.builtin.command`:

```yaml
- name: In nội dung file từ thư mục /etc
  ansible.builtin.command: /usr/bin/cat hostname
  args:
    chdir: /etc
  register: host_name_command
```

Giải thích:

- `ansible.builtin.command: /usr/bin/cat hostname` là lời gọi module với **free-form command**.
- `args:` là task keyword bổ sung các tham số module.
- `chdir: /etc` là **tham số của module `ansible.builtin.command`**, nằm trong mapping `args`.
- `register` là task keyword và **không phải** tham số của module `command`.

Có thể viết tương đương theo mapping trực tiếp, thường dễ đọc hơn:

```yaml
- name: In nội dung file từ thư mục /etc
  ansible.builtin.command:
    cmd: /usr/bin/cat hostname
    chdir: /etc
  register: host_name_command
```

Ở dạng này, `cmd` và `chdir` cùng là **tham số module** trực tiếp bên dưới `ansible.builtin.command:`; không cần `args`.

Một dạng thứ ba dành cho những chương trình nhận các tham số chứa khoảng trắng:

```yaml
- name: Truyền danh sách argv rõ ràng
  ansible.builtin.command:
    argv:
      - /usr/bin/printf
      - '%s\n'
      - 'Giá trị có khoảng trắng'
```

`argv` là tham số kiểu danh sách được `command` hỗ trợ. Không truyền đồng thời free-form command và `argv` trong cùng lời gọi. Module `command` không chạy lệnh qua shell; các ký tự `|`, `>`, `&&` không được diễn giải như shell operators. Khi cần shell thật, cân nhắc `ansible.builtin.shell` và quản lý đầu vào cẩn thận.

### Khi nào nên dùng `args`?

- Khi module có **cú pháp free-form** nhưng bạn muốn bổ sung tham số khác, ví dụ `command` với `chdir`, `creates`.
- Khi đang đọc code cũ đã tách tham số ở cấp `args:`.
- Khi có lý do tương thích với một cách khai báo nhất định của module/action plugin.

Đối với module có mapping tham số rõ ràng như `file`, `copy`, `template`, **ưu tiên viết trực tiếp dưới tên module**. Không cần tạo thêm `args` nếu nội dung tương đương đã có ở mapping của module.

**Quy tắc dùng:** `args:` **không phải** một module tên `args`; `args` cũng **không phải** cấu trúc bắt buộc để gọi mọi module. Đừng ghi trùng một tham số ở cả mapping trực tiếp và `args` vì sẽ gây mơ hồ và khó bảo trì.

## 6. Cách kiểm tra tài liệu module để biết khóa nào là tham số

Bạn không thể biết một khóa như `name` hay `state` có được module hỗ trợ chỉ bằng cách nhìn nó giống YAML hợp lệ. Hãy xem danh sách tham số của module cụ thể.

```bash
# Xem tài liệu module file
ansible-doc ansible.builtin.file

# Xem tài liệu module copy
ansible-doc ansible.builtin.copy

# Xem các tham số của command, bao gồm cmd, argv, chdir, creates
ansible-doc ansible.builtin.command
```

Trong tài liệu module, tìm mục **Parameters**; ở đó liệt kê những option có thể đặt **trong mapping dưới tên module** hoặc trong `args`. Tìm thêm kiểu dữ liệu, tham số bắt buộc, giá trị mặc định, ví dụ và mức hỗ trợ `check_mode`/`diff_mode`.

Đối với task keywords, tra mục [Playbook Keywords](https://docs.ansible.com/projects/ansible/latest/reference_appendices/playbooks_keywords.html). Không nên đoán rằng một keyword có thể đặt tùy ý: một số keyword tồn tại ở nhiều cấp (play/block/task), số khác chỉ có ý nghĩa ở một cấp.

### 6.1. Phân biệt FQCN với tham số module

```yaml
- name: Ghi thông điệp
  ansible.builtin.debug:
    msg: "Ansible đang chạy"
```

Tên `ansible.builtin.debug` có ba phần `namespace.collection.module`: `ansible` là namespace, `builtin` là collection và `debug` là module. FQCN giúp biết chính xác module nào được gọi, tránh trùng tên module giữa các collections.

Trong ví dụ, `msg` vẫn là **tham số module**; FQCN không làm thay đổi cấu trúc mapping hoặc cấp keyword.

## 7. Thực hành: playbook dùng mapping, loop, when và register

Bài lab này chạy trên **localhost** trong Linux/macOS hoặc control node Ansible tương thích. Nó tạo một thư mục tạm và file cấu hình minh họa trong `/tmp`; không yêu cầu SSH tới server khác, không quản lý tài khoản và không cài package.

Tạo file `mapping-lab.yml`:

```yaml
---
- name: Thực hành truyền tham số module bằng mapping
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    lab_root: /tmp/ansible-mapping-lab
    create_subdirs: true
    subdirs:
      - logs
      - cache

  tasks:
    - name: Tạo thư mục gốc
      ansible.builtin.file:
        path: "{{ lab_root }}"
        state: directory
        mode: '0755'
      register: root_creation
      tags:
        - prepare

    - name: Tạo các thư mục con khi được bật
      ansible.builtin.file:
        path: "{{ lab_root }}/{{ item }}"
        state: directory
        mode: '0755'
      loop: "{{ subdirs }}"
      when: create_subdirs | bool
      tags:
        - prepare

    - name: Ghi cấu hình minh họa vào thư mục gốc
      ansible.builtin.copy:
        dest: "{{ lab_root }}/application.ini"
        content: |
          app_name=mapping_lab
          log_dir={{ lab_root }}/logs
        mode: '0644'
      register: config_copy
      tags:
        - configure

    - name: In kết quả chạy
      ansible.builtin.debug:
        msg: >-
          root_changed={{ root_creation.changed }},
          config_changed={{ config_copy.changed }}
      tags:
        - verify
```

Phân tích theo từng task:

| Task | Tham số module | Task keyword | Ý nghĩa |
| --- | --- | --- | --- |
| Tạo thư mục gốc | `file.path`, `file.state`, `file.mode` | `name`, `register`, `tags` | Bảo đảm thư mục gốc tồn tại và lưu kết quả |
| Tạo thư mục con | `file.path`, `file.state`, `file.mode` | `loop`, `when`, `tags` | Tạo thư mục theo từng `item` khi điều kiện đúng |
| Ghi cấu hình | `copy.dest`, `copy.content`, `copy.mode` | `register`, `tags` | Đảm bảo file có đúng nội dung và quyền |
| In kết quả | `debug.msg` | `name`, `tags` | Hiển thị giá trị `changed` của các task đã chạy |

Chú ý cấu trúc:

- `vars` thuộc **play** và chứa dữ liệu như `lab_root`, `subdirs`.
- `loop` và `when` ở **cấp task**, nên Ansible lặp và kiểm tra điều kiện **trước khi gọi module** cho từng phần tử.
- `path` là chuỗi kết quả sau khi render Jinja2, được truyền **vào `file`**.
- `content: |` dùng chuỗi đa dòng của YAML; các dòng bên dưới là **nội dung file**, không phải các keyword Ansible.
- `register` trả kết quả để truy cập qua `root_creation.changed` và `config_copy.changed`.
- `mode` nên dùng chuỗi trích dẫn vì đây là quyền Unix dạng octal.

### 7.1. Kiểm tra cú pháp trước khi chạy task

```bash
ansible --version

ansible-playbook -i 'localhost,' mapping-lab.yml --syntax-check
ansible-playbook -i 'localhost,' mapping-lab.yml --list-tasks
ansible-playbook -i 'localhost,' mapping-lab.yml --list-hosts
```

Các tùy chọn này giúp phát hiện lỗi YAML, cấu trúc task và phạm vi host mà **chưa áp dụng thay đổi cấu hình**. `--syntax-check` không thể thay thế kiểm thử thực thi: thiếu quyền, đường dẫn không tồn tại hoặc hành vi bên trong module vẫn có thể gây lỗi khi chạy thật.

### 7.2. Chạy và giải thích kết quả

```bash
ansible-playbook -i 'localhost,' mapping-lab.yml
```

Lượt chạy đầu, nếu thư mục và file chưa tồn tại, các task `file`/`copy` có thể báo `changed`. Lượt chạy sau:

```bash
ansible-playbook -i 'localhost,' mapping-lab.yml
```

Nếu dữ liệu không bị sửa giữa hai lượt và `subdirs` không đổi, các task quản lý file/thư mục thường trả `ok` thay vì `changed`. Đây là minh họa cho tính **idempotent** của các module khai báo trạng thái mong muốn.

Sau khi môi trường lab đã có dữ liệu, bạn có thể kiểm tra chế độ dự đoán thay đổi:

```bash
ansible-playbook -i 'localhost,' mapping-lab.yml --check --diff
```

`--check` và `--diff` phụ thuộc mức hỗ trợ của từng module. Khi file hoặc thư mục chưa từng tồn tại, chạy `--check` trước lần tạo thật có thể thiếu trạng thái cần thiết cho các task sau; vì vậy bài lab hướng dẫn kiểm tra cú pháp trước, chạy trên `localhost` rồi mới thử check mode. Cũng cần nhớ `--diff` có thể lộ nội dung file; không dùng với dữ liệu bí mật khi chưa kiểm soát log.

### 7.3. Quan sát tags và điều kiện

Thử liệt kê task có tag `prepare`:

```bash
ansible-playbook -i 'localhost,' mapping-lab.yml --list-tasks --tags prepare
```

`tags` là **task keyword**, được sử dụng để chọn phạm vi task khi chạy playbook. Nó không phải tham số của `file` hoặc `copy`.

Nếu sửa `create_subdirs: false`, task tạo thư mục con sẽ bị `skipped` do điều kiện `when`, trong khi các task khác vẫn được xét theo thứ tự. `when` là biểu thức Jinja2 điều kiện, thường viết trực tiếp `when: create_subdirs | bool` chứ không cần bọc biểu thức trong `{{ ... }}`.

## 8. Biến Jinja2 trong mapping không biến thành keyword

Giá trị của một tham số module có thể được xây từ biến:

```yaml
---
- name: Truyền giá trị từ biến
  hosts: localhost
  connection: local
  gather_facts: false
  vars:
    base_dir: /tmp/ansible-mapping-lab
    file_name: status.txt
    file_mode: '0644'

  tasks:
    - name: Tạo file văn bản từ các biến
      ansible.builtin.copy:
        dest: "{{ base_dir }}/{{ file_name }}"
        content: "app_status=ready\n"
        mode: "{{ file_mode }}"
```

Ở đây:

- `base_dir`, `file_name` và `file_mode` là **biến** trong mapping `vars`.
- `dest`, `content` và `mode` vẫn là **tham số module**.
- Giá trị Jinja2 được render ở control node trước khi gửi tham số đến module.
- Dù tên biến là `file_mode`, đó **không phải keyword Ansible**.

Có thể dùng các biểu thức Jinja2 phức tạp hơn, nhưng phải giữ giá trị sau render đúng kiểu mà module chấp nhận. Với dữ liệu bí mật, dùng Ansible Vault hoặc cơ chế quản lý secrets phù hợp, hạn chế hiển thị giá trị trong log; có thể đặt `no_log: true` ở cấp task để giảm lộ đầu ra của task, đồng thời tránh in secrets ở các task khác.

## 9. `module_defaults`: keyword cấu hình tham số mặc định

Nếu nhiều task cùng gọi một module với một số tham số giống nhau, keyword `module_defaults` giúp đặt mặc định tại phạm vi play/block/task.

Ví dụ minh họa cho môi trường Linux cần quyền quản trị:

```yaml
---
- name: Quản lý thư mục ứng dụng
  hosts: app_servers
  become: true

  module_defaults:
    ansible.builtin.file:
      owner: root
      group: root
      mode: '0644'

  tasks:
    - name: Tạo thư mục ứng dụng với mode riêng
      ansible.builtin.file:
        path: /opt/myapp
        state: directory
        mode: '0755'

    - name: Cập nhật dấu thời gian của file đánh dấu
      ansible.builtin.file:
        path: /opt/myapp/marker.txt
        state: touch
```

Các cặp `owner`, `group`, `mode` dưới `module_defaults.ansible.builtin.file` là **mặc định tham số dành cho module `file`**. Trong task tạo thư mục, `mode: '0755'` được khai báo tường minh nên ghi đè mặc định `'0644'`. `become: true` vẫn là **play keyword**.

Đây là ví dụ giải thích cú pháp, không phải lab cần chạy trong môi trường không được cấp quyền. Với `state: touch`, module cập nhật thời gian truy cập/sửa đổi nên có thể báo `changed` ở mỗi lần chạy; không dùng dạng này khi mục tiêu là tác vụ không thay đổi nếu file đã tồn tại. Khi dùng thật, cần đánh giá tác động của defaults lên tất cả task/roles trong phạm vi áp dụng. Tránh đặt defaults quá rộng nếu các loại file/thư mục cần mode khác nhau.

**Phân biệt:** `module_defaults` là keyword điều chỉnh **giá trị mặc định của tham số module**; nó không làm `when`, `loop` hay `register` trở thành tham số của module.

## 10. Các lỗi phổ biến khi dùng mapping

| Biểu hiện hoặc lỗi | Nguyên nhân | Cách sửa |
| --- | --- | --- |
| `Unsupported parameters for ... module` | Đặt `when`, `become`, `loop` hoặc một tên không được module hỗ trợ vào mapping module | Đưa task keyword ra ngang cấp tên module; kiểm tra `ansible-doc` |
| `'state' is not a valid attribute for a Task` hoặc lỗi tương tự | Đặt `state` ra ngang cấp module thay vì bên trong `file`/`service` | Đặt `state` đúng trong mapping module tương ứng |
| `mapping values are not allowed here` / lỗi YAML | Thụt lề sai, thiếu dấu `:` hoặc biến Jinja2 bắt đầu bằng `{{` mà chưa đặt trong nháy | Kiểm tra thụt lề và quote cả chuỗi |
| `The task includes an option with an undefined variable` | Tham chiếu `{{ something }}` nhưng chưa khai báo biến | Xác định biến tại inventory, `vars`, role vars hoặc nguồn phù hợp |
| Tên task hiển thị đúng nhưng tác vụ sửa sai đối tượng | Nhầm `name` của task với `name`/`path` của module | Xem cấu trúc YAML và tham số module thực tế |
| File có quyền không như ý | `mode` bị parser hiểu sai hoặc mặc định module khác kỳ vọng | Dùng chuỗi `'0644'`, `'0755'`, kiểm tra `module_defaults` |
| Task chạy dù tưởng có điều kiện | `when` nằm sai cấp hoặc điều kiện luôn truthy | Kiểm tra boolean thực tế, dùng `| bool` khi phù hợp |
| Chỉ chạy một lần dù tưởng có lặp | `loop` không ở cấp task, bị bỏ sót hoặc sai kiểu | Đặt `loop` ngang cấp tên module; đảm bảo giá trị là danh sách |
| Kết quả `register` không có trường mong đợi | Task skipped/failed, module trả dữ liệu khác, hoặc có loop | Đọc output có kiểm soát; với loop kiểm tra `results` |
| `--syntax-check` qua nhưng chạy vẫn lỗi | Syntax hợp lệ không đồng nghĩa host, quyền, đường dẫn hay module behavior hợp lệ | Kiểm tra inventory, kết nối, quyền và chạy thử với `--check` nếu hỗ trợ |

### Lỗi 1: đặt `args` bên trong module

**Cách viết gây nhầm và không đúng cấu trúc:**

```yaml
- name: Chạy lệnh với args sai cấp
  ansible.builtin.command:
    args:
      chdir: /etc
    cmd: /usr/bin/cat hostname
```

Trong cấu trúc này `args` bị đẩy xuống làm một tham số của module `command`, trong khi module không có option `args`. Cần chọn một trong hai dạng đúng:

```yaml
# Dạng 1: mapping tham số trực tiếp
- name: Đọc hostname trong /etc
  ansible.builtin.command:
    cmd: /usr/bin/cat hostname
    chdir: /etc

# Dạng 2: free-form + task keyword args
- name: Đọc hostname trong /etc
  ansible.builtin.command: /usr/bin/cat hostname
  args:
    chdir: /etc
```

### Lỗi 2: tưởng keyword ở cấp task có thể thay đổi nghĩa tham số

```yaml
- name: Cấu hình quyền thư mục
  ansible.builtin.file:
    path: /tmp/myapp
    state: directory
    mode: '0755'
  tags:
    - filesystem
  when: enable_filesystem | bool
```

Thứ tự văn bản của `tags` và `when` trong task không làm chúng trở thành tham số module. Chỉ cần giữ đúng **cấp mapping** và phụ thuộc dữ liệu. Nếu điều kiện `enable_filesystem` chưa được khai báo, Ansible có thể lỗi biến undefined khi tới task.

### Lỗi 3: khai báo một khóa YAML nhiều lần

```yaml
# KHÔNG nên: lặp khóa ansible.builtin.file trong cùng một task
- name: Không dùng hai mapping module trùng khóa
  ansible.builtin.file:
    path: /tmp/a
  ansible.builtin.file:
    state: directory
```

YAML mapping **không có cơ chế “gộp hai khóa giống nhau thành một cấu hình”**. Parser có thể cảnh báo, lỗi hoặc giữ một giá trị làm mất phần còn lại. Hãy hợp nhất mọi tham số của module trong **một** mapping:

```yaml
- name: Tạo thư mục đúng cách
  ansible.builtin.file:
    path: /tmp/a
    state: directory
```

## 11. Checklist trước khi chạy playbook lên nhiều máy

Dùng checklist này khi review playbook hoặc role có nhiều task:

- [ ] Mỗi play có `hosts:` rõ ràng và inventory/host pattern đã được kiểm tra.
- [ ] Mỗi task gọi đúng **một module/action**, ưu tiên FQCN khi có thể.
- [ ] Mọi tham số module nằm **dưới tên module** hoặc bên trong **`args:` task keyword** theo cú pháp được hỗ trợ.
- [ ] Các keyword `when`, `loop`, `register`, `become`, `tags`, `notify`, `delegate_to` nằm đúng cấp.
- [ ] Không nhầm `name` mô tả task với `name` là tham số của một module như `user`.
- [ ] Giá trị `mode` có nháy; biểu thức Jinja2 mở đầu giá trị được quote toàn bộ.
- [ ] Các giá trị module và tác động lên hệ thống được đối chiếu với `ansible-doc`.
- [ ] Đã chạy `--syntax-check`, `--list-tasks` và `--list-hosts`.
- [ ] Có kế hoạch dùng `--check`/`--diff` khi module hỗ trợ, giới hạn host qua `--limit` và kiểm soát output nhạy cảm.
- [ ] Với playbook dùng Vault/role/collection, đã kiểm tra runtime, dependencies và quyền cần thiết trước khi triển khai.

## 12. Bài tập vận dụng

### Bài 1. Phân loại các khóa

Xét task:

```yaml
- name: Tạo tài khoản kiểm thử
  ansible.builtin.user:
    name: student
    state: present
  become: true
  register: user_result
  tags: [accounts]
```

**Câu hỏi:** Có bao nhiêu khóa `name` và mỗi khóa nghĩa gì? `become`, `register`, `tags` thuộc cấp nào?

**Gợi ý đáp án:** có **hai** khóa `name`, một là mô tả task, một là tên tài khoản của module `user`. `become`, `register`, `tags` là task keywords. `state` là tham số của module `user`.

### Bài 2. Sửa YAML sai cấp

Đoạn sau có lỗi:

```yaml
- name: Sai cấp keyword
  ansible.builtin.file:
    path: /tmp/project
    state: directory
    loop:
      - ignored
    when: true
```

**Đáp án tham khảo:** nếu thực sự chỉ muốn tạo `/tmp/project`, bỏ `loop` và chuyển `when` ra ngang cấp module:

```yaml
- name: Tạo thư mục project
  ansible.builtin.file:
    path: /tmp/project
    state: directory
  when: true
```

Nếu cần lặp nhiều tên thư mục, chuyển `loop` ra ngang cấp và dùng `{{ item }}` trong `path`. `loop` không phải tham số của `file`.

### Bài 3. Viết hai dạng đúng với `command`

**Yêu cầu:** chạy `/usr/bin/ls -1` trong thư mục `/tmp` và không dùng shell.

**Đáp án A, mapping trực tiếp:**

```yaml
- name: Liệt kê nội dung /tmp
  ansible.builtin.command:
    cmd: /usr/bin/ls -1
    chdir: /tmp
```

**Đáp án B, free-form và `args`:**

```yaml
- name: Liệt kê nội dung /tmp
  ansible.builtin.command: /usr/bin/ls -1
  args:
    chdir: /tmp
```

Cả hai đều truyền `chdir` cho module `command`. Trong dạng B, `args` là task keyword, không phải tên một module riêng.

### Bài 4. Khai báo biến cho module

**Yêu cầu:** đặt biến `target_dir` ở cấp play; dùng module `file` tạo thư mục với quyền `0755`, chỉ chạy khi `manage_dir` là true.

**Đáp án:**

```yaml
---
- name: Tạo thư mục theo điều kiện
  hosts: localhost
  connection: local
  gather_facts: false
  vars:
    target_dir: /tmp/ansible-mapping-exercise
    manage_dir: true

  tasks:
    - name: Bảo đảm thư mục tồn tại
      ansible.builtin.file:
        path: "{{ target_dir }}"
        state: directory
        mode: '0755'
      when: manage_dir | bool
```

Trong lời giải, `target_dir` là biến; `path`, `state`, `mode` là tham số module; `when` là keyword task.

### Câu hỏi tự đánh giá

1. Vì sao `state: directory` đứng ngang cấp tên module không làm Ansible tạo thư mục?
2. Khi nào bạn chọn `ansible.builtin.command: <lệnh>` kèm `args:` và khi nào dùng mapping `cmd/chdir`?
3. Vì sao `name` ở đầu task không phải lúc nào cũng là `name` mà module nhận?
4. Vì sao cần kiểm tra bằng `ansible-doc` ngay cả khi YAML đã qua `--syntax-check`?
5. `module_defaults`, `register` và `when` có vai trò gì khác với `mode` và `path`?

## 13. Nguồn tham khảo chính thức

1. [Ansible — Ansible playbooks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_intro.html): cấu trúc play/task/module và cách thực thi task.
2. [Ansible — Playbook Keywords](https://docs.ansible.com/projects/ansible/latest/reference_appendices/playbooks_keywords.html): các keyword hợp lệ ở cấp play, block và task; định nghĩa `args`.
3. [`ansible.builtin.file` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/file_module.html): `path`, `state`, `mode`, `owner`, các alias và ví dụ mapping.
4. [`ansible.builtin.command` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/command_module.html): free-form, `cmd`, `argv`, `chdir` và cách dùng `args`.
5. [Ansible — Using variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html): biến, Jinja2 và trích dẫn biểu thức trong YAML.
6. [Ansible — Module defaults](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_module_defaults.html): giá trị mặc định tham số và cách task ghi đè.
7. [Ansible — Validating tasks: check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): giới hạn của `--check`/`--diff`.

**Điểm cần ghi nhớ:** Trong một task, **module/action** xác định *việc gì được thực hiện*, **mapping tham số** xác định *module làm việc đó với dữ liệu nào*, còn **keyword** xác định *Ansible chạy task khi nào, trên host nào, với quyền gì và xử lý kết quả ra sao*. Chỉ cần đặt đúng cấp, playbook sẽ rõ ràng hơn, dễ kiểm tra và dễ bảo trì trên nhiều môi trường.
