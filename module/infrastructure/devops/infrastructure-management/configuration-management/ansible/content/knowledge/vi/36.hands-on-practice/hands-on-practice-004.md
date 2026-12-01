# Chuyển playbook thành role có đầu vào được kiểm tra

Khi mới dùng Ansible, nhiều người viết mọi task, biến và template trong một playbook duy nhất. Cách này phù hợp để thử nghiệm nhanh, nhưng khó tái sử dụng khi phải cấu hình nhiều máy, nhiều môi trường hoặc nhiều ứng dụng tương tự nhau. Một bước phát triển quan trọng là **tách phần cấu hình có thể tái sử dụng thành role**, xác định rõ những biến mà người dùng role được phép truyền vào và **từ chối dữ liệu đầu vào không hợp lệ trước khi gây thay đổi**.

Trong bài thực hành này, chúng ta chuyển một playbook tạo file thông báo thành role `practice_notice`, sau đó kiểm tra đầu vào ở **hai tầng**: khai báo kiểu, trường bắt buộc và lựa chọn hợp lệ trong `meta/argument_specs.yml`; dùng `ansible.builtin.assert` cho các điều kiện liên quan đến đường dẫn, nội dung và chính sách riêng của role. Toàn bộ ví dụ chạy trên **localhost trong một thư mục lab dưới `/tmp`**, không cần SSH, tài khoản đặc quyền hay máy production.

Bài thuộc chương **Thực hành** của lộ trình quản lý cấu hình hạ tầng bằng Ansible. Mặc dù ví dụ nhỏ, nó sử dụng đúng các thành phần mà một project thực tế cần: inventory, playbook, module, biến Jinja2, role, role defaults, kiểm tra thay đổi, khả năng chạy lại nhất quán và quy trình Git/PR. Phần mở rộng giải thích cách áp dụng cùng kỹ thuật với collections và bảo vệ bí mật bằng Ansible Vault.

> **Mục tiêu thực hành:** Role chạy được với đầu vào hợp lệ; thiếu trường bắt buộc, mode không được phép, đường dẫn ngoài phạm vi lab hoặc thông điệp rỗng đều phải **thất bại rõ ràng trước khi tạo/sửa file**.

## 1. Sau bài học bạn làm được gì?

- Nhận ra đâu là phần của playbook nên chuyển thành role, và đâu vẫn thuộc playbook điều phối.
- Tạo các file chuẩn `tasks/main.yml`, `defaults/main.yml`, `templates/notice.j2` và `meta/argument_specs.yml`.
- Giải thích khác nhau giữa **role defaults**, **role vars**, biến truyền khi gọi role và **extra vars**.
- Khai báo đầu vào `required`, `type`, `choices` trong role argument specification.
- Kiểm tra ràng buộc phức tạp bằng `ansible.builtin.assert` ngay đầu role.
- Gọi role qua `ansible.builtin.include_role` và truyền biến có prefix rõ ràng.
- Dùng `--syntax-check`, `--check --diff`, `stat`, `slurp` và `assert` để kiểm tra kết quả.
- Thử các tình huống đầu vào sai và hiểu thứ tự lỗi được phát hiện.
- Kiểm tra **idempotence** bằng việc chạy lại mà không thay đổi input.
- Thiết kế vai trò và kiểm thử phù hợp hơn khi đưa vào môi trường staging/production.

## 2. Bối cảnh: một playbook đang làm quá nhiều việc

Giả sử nhóm vận hành muốn tạo một file văn bản có nội dung tùy theo môi trường. Ban đầu họ viết một playbook:

```yaml
---
- name: Tao thong bao cho moi truong lab
  hosts: lab
  gather_facts: false

  vars:
    notice_directory: /tmp/ansible-role-lab/demo
    notice_filename: notice.txt
    notice_message: "Xin chào từ playbook"
    notice_mode: "0644"

  tasks:
    - name: Tạo thư mục chứa thông báo
      ansible.builtin.file:
        path: "{{ notice_directory }}"
        state: directory
        mode: "0755"

    - name: Render file thông báo
      ansible.builtin.template:
        src: templates/notice.j2
        dest: "{{ notice_directory }}/{{ notice_filename }}"
        mode: "{{ notice_mode }}"
```

File template `templates/notice.j2`:

```jinja2
{{ notice_message }}
```

Với quy mô nhỏ, playbook trên có thể hoạt động. Nhưng khi nhiều nhóm muốn dùng lại logic này, những vấn đề bắt đầu xuất hiện:

1. Task tạo thư mục và render file bị sao chép ở nhiều playbook.
2. Tên biến `notice_directory` có thể xung đột với role/play khác.
3. Không có hợp đồng cho các biến: có được truyền thư mục `/etc` hoặc đường dẫn chứa `../` không?
4. Người dùng có thể truyền file mode `0777` mà tác giả chưa chủ định cho phép.
5. Nếu thiếu `notice_message`, lỗi có thể chỉ xuất hiện khi tới task render template.
6. Việc kiểm thử và review thay đổi khó tách khỏi logic điều phối nhiều host.

Chuyển thành role giải quyết **cấu trúc và khả năng tái sử dụng**; thêm kiểm tra đầu vào giải quyết **hợp đồng sử dụng role**. Hai việc phải làm cùng nhau. Chỉ di chuyển task sang thư mục `roles/` mà không thiết kế interface thì role vẫn có thể khó dùng và khó bảo trì.

## 3. Playbook và role chịu trách nhiệm khác nhau

| Thành phần | Trách nhiệm phù hợp | Ví dụ trong bài |
| --- | --- | --- |
| **Playbook** | Chọn hosts, inventory, thứ tự các công việc, môi trường | Chạy trên nhóm `lab`, gọi role `practice_notice` |
| **Role** | Đóng gói một hành vi tái sử dụng | Tạo thư mục và render thông báo |
| **Role defaults** | Giá trị mặc định mà người dùng có thể tùy biến | Tên file `notice.txt`, mode `0644` |
| **Role argument specs** | Mô tả và kiểm tra kiểu/trường bắt buộc/choices | `practice_notice_message` bắt buộc |
| **Role tasks** | Logic thực thi và ràng buộc nghiệp vụ | Kiểm tra đường dẫn rồi tạo file |
| **Role templates** | Nội dung Jinja2 được render tại runtime | `notice.j2` |
| **Inventory/vars** | Cấu hình khác nhau theo môi trường/host | Thông điệp staging/production |
| **Kiểm thử** | Chứng minh kết quả và phát hiện input sai | `assert`, `slurp`, negative tests |

Một role tốt không nhất thiết có hàng trăm file. Role chỉ cần các thư mục liên quan đến hành vi nó thực sự cung cấp. Ví dụ này không dùng handler hay file static, vì việc tạo file thông báo **không cần restart service**.

### Sơ đồ luồng sau khi tách

```mermaid
flowchart LR
    P["site.yml<br/>Chọn nhóm lab"] --> I["include_role<br/>practice_notice"]
    D["defaults/main.yml"] --> V["Argument validation"]
    M["meta/argument_specs.yml"] --> V
    I --> V
    V --> A["assert<br/>Ràng buộc bổ sung"]
    A --> T["file + template<br/>Tạo đầu ra"]
    T --> Q["stat + slurp + assert<br/>Kiểm tra kết quả"]
```

## 4. Chuẩn bị môi trường thực hành an toàn

**Môi trường phù hợp:** Linux hoặc môi trường POSIX có `/tmp`, Python và `ansible-core` được cài đặt; người chạy có quyền ghi trong `/tmp`. Bài không yêu cầu `become: true`, không kết nối tới máy thật và không cần thêm collection bên ngoài `ansible.builtin`.

Kiểm tra công cụ trước:

```bash
ansible --version
ansible-playbook --version
python3 --version
```

Ví dụ sử dụng **role argument validation** vốn được Ansible hỗ trợ từ `ansible-core 2.11` trở đi. Nếu runtime cũ hơn, hãy nâng trên **môi trường lab/venv/EE mới** theo quy trình riêng, không nâng trực tiếp môi trường production chỉ để chạy ví dụ.

Đường dẫn `/tmp/ansible-role-lab/demo` được chọn để giảm nguy cơ tác động tới file hệ thống. Với macOS/Linux, `/tmp` có thể khác về liên kết vật lý nhưng logic lab vẫn phù hợp nếu account có quyền và không có ràng buộc hệ thống đặc biệt. Bài **không dành để chạy nguyên xi trên Windows control node**.

**Vấn đề bảo mật quan trọng:** `/tmp` là khu vực chia sẻ của hệ thống. Trong lab dùng chung, không đặt secrets vào file thử nghiệm; chọn tên thư mục riêng và quyền phù hợp. Khi triển khai production, không dùng một regex `/tmp` như chính sách cho toàn tổ chức mà cần xác định đường dẫn, ownership, SELinux và quyền riêng.

## 5. Dựng playbook gốc để có baseline

Trước khi refactor, ta dựng bộ file tối thiểu:

```text
ansible-role-lab/
├── ansible.cfg
├── inventory.ini
├── original.yml
└── templates/
    └── notice.j2
```

File `inventory.ini`:

```ini
[lab]
localhost ansible_connection=local
```

File `ansible.cfg`:

```ini
[defaults]
inventory = ./inventory.ini
roles_path = ./roles
interpreter_python = auto_silent
```

Lưu playbook ở mục 2 thành `original.yml`, lưu template như đã nêu vào `templates/notice.j2`. Chạy từ thư mục `ansible-role-lab/`:

```bash
ansible-playbook -i inventory.ini original.yml --syntax-check
ansible-playbook -i inventory.ini original.yml --list-hosts
ansible-playbook -i inventory.ini original.yml
```

Sau lần chạy bình thường, trên chính máy lab kiểm tra:

```bash
cat /tmp/ansible-role-lab/demo/notice.txt
```

Nội dung mong đợi:

```text
Xin chào từ playbook
```

Chạy lại `original.yml` khi **không đổi input**. Thông thường cả task tạo thư mục và render template đều báo `ok`, không cần thay đổi file nữa. Hãy ghi lại kết quả trước khi chuyển đổi: đường dẫn, nội dung, mode và trạng thái `changed`.

### Tại sao cần baseline?

Khi refactor, ta muốn thay **cách tổ chức code**, không tự ý thay hành vi. Nếu role mới tạo file khác tên, thay đổi quyền hoặc thêm một dòng nội dung ngoài ý muốn, đó là sai lệch cần giải thích. Một phép đối chiếu đầu ra là cách kiểm chứng mạnh hơn chỉ nhìn playbook mới đã pass syntax.

## 6. Thiết kế public interface của role

Đặt tên role là `practice_notice` và dùng prefix này cho **mọi input công khai**. Không dùng tên quá chung như `message`, `file` hoặc `path`, vì các biến đó dễ va chạm với role khác hoặc các play vars sẵn có.

| Biến public | Kiểu mong muốn | Bắt buộc? | Ý nghĩa |
| --- | --- | --- | --- |
| `practice_notice_directory` | String | Có | Thư mục dưới phạm vi lab để ghi file |
| `practice_notice_message` | String | Có | Nội dung thông báo |
| `practice_notice_filename` | String | Không | Tên file; mặc định `notice.txt` |
| `practice_notice_mode` | String | Không | Quyền file; mặc định `0644`, chỉ cho `0644` hoặc `0640` |

Ta chọn **không có default** cho `practice_notice_directory` và `practice_notice_message`, để người gọi **buộc phải cung cấp rõ** mục đích và phạm vi ghi. Với tên file/mode, role có defaults an toàn tương đối cho lab.

### Hợp đồng chấp nhận đầu vào

Ngoài kiểu và trường bắt buộc, bài lab đặt các giới hạn:

- Thư mục phải khớp mẫu `/tmp/ansible-role-lab/<ten-khong-gach-cheo>`.
- Tên thư mục con chỉ chứa chữ thường, số, `_` hoặc `-`.
- Tên file phải bắt đầu bằng chữ thường, tiếp theo chỉ là chữ thường/số/`_`/`-`, kết thúc `.txt`.
- Thông điệp sau khi bỏ khoảng trắng đầu/cuối phải còn ít nhất một ký tự.
- Chiều dài thông điệp không quá 200 ký tự.
- Mode chỉ có thể là chuỗi `"0644"` hoặc `"0640"`.

Đây là **chính sách mẫu cho role lab**, không phải tiêu chuẩn chung của mọi Ansible role. Điểm quan trọng là **hợp đồng có thể kiểm tra tự động** và xuất hiện trong tài liệu role.

## 7. Cấu trúc sau khi chuyển sang role

Bổ sung các file sau vào cùng project:

```text
ansible-role-lab/
├── ansible.cfg
├── inventory.ini
├── original.yml
├── site.yml
├── tests/
│   └── missing-message.yml
├── templates/
│   └── notice.j2                 # Template cũ, giữ để so baseline
└── roles/
    └── practice_notice/
        ├── defaults/
        │   └── main.yml
        ├── meta/
        │   └── argument_specs.yml
        ├── tasks/
        │   └── main.yml
        └── templates/
            └── notice.j2
```

**Vai trò của các vị trí:**

- `tasks/main.yml` là entry point mặc định của role.
- `defaults/main.yml` chứa các biến mặc định có độ ưu tiên thấp.
- `meta/argument_specs.yml` khai báo schema input của role.
- `templates/notice.j2` được `ansible.builtin.template` tìm theo **đường dẫn tương đối trong role**.
- `site.yml` chỉ điều phối host và truyền input cho role.
- `tests/missing-message.yml` dùng để kiểm tra case thiếu input bắt buộc.

`original.yml` và template cũ chỉ giữ trong lab để so sánh. Sau khi chuyển đổi và review, production project có thể bỏ playbook/template cũ nếu không còn được sử dụng; bài thực hành này không cần xóa chúng.

## 8. Tách giá trị mặc định vào `defaults/main.yml`

File `roles/practice_notice/defaults/main.yml`:

```yaml
---
practice_notice_filename: "notice.txt"
practice_notice_mode: "0644"
```

Không đặt `practice_notice_directory` và `practice_notice_message` tại đây, vì hai biến đó **phải được cung cấp khi gọi role**.

### Vì sao dùng defaults, không dùng `vars/main.yml`?

Theo quy tắc precedence của Ansible, **role defaults có độ ưu tiên thấp** để inventory, play hoặc người gọi role có thể tùy biến. `vars/main.yml` của role có độ ưu tiên cao hơn đáng kể và phù hợp với những giá trị nội bộ ít cần thay đổi.

Ví dụ nếu `practice_notice_mode` được đặt ở `roles/practice_notice/vars/main.yml`, người dùng có thể gặp khó khi muốn đổi sang `0640` qua `group_vars`. Đặt trong defaults là một cách tuyên bố rõ: “đây là tùy chọn public và được phép override”.

### Lưu ý kiểu dữ liệu

Trong YAML, permission modes nên dùng chuỗi `"0644"` thay vì số không có dấu ngoặc kép. Dữ liệu quyền có thể bị diễn giải theo kiểu số/octal không mong muốn giữa các định dạng và module. Với input đã được xác nhận là string và choices rõ ràng, role tránh được nhiều lỗi ngầm.

## 9. Khai báo schema trong `meta/argument_specs.yml`

File `roles/practice_notice/meta/argument_specs.yml`:

```yaml
---
argument_specs:
  main:
    short_description: Render một file thông báo trong thư mục lab
    description:
      - Role tạo thư mục và file thông báo trên managed host.
      - Chỉ dùng với phạm vi được kiểm tra bởi tasks/main.yml.
    options:
      practice_notice_directory:
        type: str
        required: true
        description:
          - Thư mục đích do người gọi cung cấp.

      practice_notice_message:
        type: str
        required: true
        description:
          - Nội dung văn bản cần ghi.

      practice_notice_filename:
        type: str
        default: notice.txt
        description:
          - Tên file đầu ra, mặc định notice.txt.

      practice_notice_mode:
        type: str
        default: "0644"
        choices:
          - "0644"
          - "0640"
        description:
          - Quyền file được chấp nhận cho lab.
```

**Đây là phần kiểm tra đầu vào của role** theo cơ chế **Role Argument Specification**. Khi role được gọi bằng những cơ chế chuẩn như `roles:`, `ansible.builtin.import_role` hoặc `ansible.builtin.include_role`, Ansible kiểm tra spec cho entry point `main` trước khi thực hiện các task thường của role.

Các khóa có ý nghĩa:

| Khóa | Cách hiểu |
| --- | --- |
| `argument_specs` | Danh sách entry points có schema |
| `main` | Entry point tương ứng `tasks/main.yml` |
| `options` | Các input mà role công bố |
| `required: true` | Biến phải hiện diện theo schema |
| `type: str` | Chấp nhận/kiểm tra kiểu chuỗi theo logic validator |
| `default` | Ghi nhận giá trị mặc định trong interface; nên đồng bộ với `defaults/main.yml` |
| `choices` | Chỉ các giá trị nằm trong tập hợp hợp lệ |
| `description` | Giải thích cách dùng trong tài liệu được sinh |

**Cơ chế này cần Ansible đủ mới**, tối thiểu `ansible-core 2.11`. Với nhiều entry points như `tasks/configure.yml` hoặc `tasks/remove.yml`, có thể tạo thêm khóa tương ứng trong `argument_specs` và xác định `tasks_from` khi gọi role. Bài này chỉ sử dụng `main`.

### Role argument specs không phải bộ kiểm tra bảo mật tuyệt đối

Kiểm tra `type: str` có thể có hành vi **chuyển đổi kiểu** theo validator/Ansible runtime. Vì vậy không nên giả định cứ đưa số nguyên vào là luôn bị từ chối. Cũng không nên kỳ vọng spec tự biết một đường dẫn có nằm trong vùng được phép hay không.

Với các điều kiện nghiệp vụ như định dạng đường dẫn, độ dài chuỗi hoặc mối quan hệ giữa hai biến, hãy kiểm tra thêm bằng `ansible.builtin.assert`. Đặc biệt, việc kiểm tra chỉ một chuỗi đường dẫn **không thay thế kiểm soát filesystem ownership, symlink, quyền và chính sách bảo mật host** nếu role thực thi với đặc quyền.

## 10. Kiểm tra ràng buộc nghiệp vụ bằng `assert`

File `roles/practice_notice/tasks/main.yml` bắt đầu bằng một task **chỉ kiểm tra input**:

```yaml
---
- name: Xác minh input thuộc phạm vi được phép của lab
  ansible.builtin.assert:
    that:
      - practice_notice_directory is match('^/tmp/ansible-role-lab/[a-z0-9_-]+$')
      - practice_notice_filename is match('^[a-z][a-z0-9_-]*[.]txt$')
      - (practice_notice_message | trim | length) > 0
      - (practice_notice_message | length) <= 200
    fail_msg: >-
      Input không hợp lệ: thư mục phải nằm dưới
      /tmp/ansible-role-lab/<ten-lab>, tên file là <ten>.txt,
      và thông điệp không được rỗng hoặc dài quá 200 ký tự.

- name: Tạo thư mục chứa thông báo
  ansible.builtin.file:
    path: "{{ practice_notice_directory }}"
    state: directory
    mode: "0755"

- name: Render file thông báo
  ansible.builtin.template:
    src: notice.j2
    dest: "{{ practice_notice_directory }}/{{ practice_notice_filename }}"
    mode: "{{ practice_notice_mode }}"
```

Đây là **toàn bộ nội dung `tasks/main.yml`** của role mẫu; không phải ba snippet tách rời.

Vì sao thứ tự quan trọng:

1. Khi Ansible gọi role, **argument spec** được áp dụng để kiểm tra các biến bắt buộc/kiểu/choices.
2. Task `assert` kiểm tra ràng buộc riêng của lab.
3. **Chỉ sau khi cả hai phần kiểm tra pass**, role mới tạo thư mục và render template.

Nếu người dùng truyền `practice_notice_directory: /etc`, giá trị có kiểu string và có thể pass argument spec, nhưng **fail tại assert** trước khi task `file` ghi thay đổi.

Nếu người dùng truyền `practice_notice_mode: "0777"`, nó không thuộc `choices` và sẽ bị role argument validation từ chối trước khi tới `assert`.

### Vì sao không chỉ dùng `failed_when` trên task ghi file?

`failed_when` là công cụ điều chỉnh cách xác định task thất bại, nhưng nó có thể được tính **sau khi module đã chạy**. Với input có thể gây tác động ngoài phạm vi, tốt hơn là dùng **validation tasks đứng trước** thao tác thay đổi. Một role production còn có thể dùng `pre_tasks` ở play, quyền tối thiểu và kiểm soát runbook để giảm rủi ro.

### Hạn chế của regex trong ví dụ

Regex kiểm tra rằng **chuỗi** thuộc dạng hợp lệ; nó không tự ngăn một symlink sẵn có dưới `/tmp/ansible-role-lab` trỏ sang nơi khác. Để thực thi trên hệ thống không tin cậy, cần dùng đường dẫn được kiểm soát bởi account phù hợp, chính sách sở hữu, kiểm tra symlink và tài khoản không có quyền thay đổi ngoài phạm vi. Lab an toàn vì không dùng root và không chứa dữ liệu nhạy cảm; không sao chép quy tắc này thành cơ chế bảo mật duy nhất của production.

## 11. Chuyển template vào đúng thư mục role

File `roles/practice_notice/templates/notice.j2`:

```jinja2
{{ practice_notice_message }}
```

So với template cũ, chúng ta đổi `notice_message` thành `practice_notice_message` để dùng interface đã thiết kế.

Trong role:

```yaml
- name: Render file thông báo
  ansible.builtin.template:
    src: notice.j2
    dest: "{{ practice_notice_directory }}/{{ practice_notice_filename }}"
    mode: "{{ practice_notice_mode }}"
```

Khi task nằm trong role, Ansible tự tìm `notice.j2` trong thư mục `templates/` của role; không cần dùng đường dẫn `../templates/notice.j2` tương đối với playbook. Điều này giúp role mang theo dependencies của mình khi được gọi từ nhiều playbook khác nhau.

**Lưu ý Jinja2:** dấu `{{ ... }}` khiến giá trị input được render. Không tự dùng `lookup('file', ...)` trên một đường dẫn do input điều khiển nếu role không có chính sách về nguồn file; lookup chạy ở phía controller và có thể mở rộng phạm vi đọc ngoài dự tính.

## 12. Playbook sau refactor chỉ còn điều phối

File `site.yml` ở gốc project:

```yaml
---
- name: Dùng role để tạo thông báo đã được kiểm tra đầu vào
  hosts: lab
  gather_facts: false
  connection: local

  tasks:
    - name: Gọi role với input minh bạch
      ansible.builtin.include_role:
        name: practice_notice
      vars:
        practice_notice_directory: /tmp/ansible-role-lab/demo
        practice_notice_message: "Xin chào từ playbook"

    - name: Đọc metadata của file kết quả
      ansible.builtin.stat:
        path: /tmp/ansible-role-lab/demo/notice.txt
      register: rendered_notice_stat
      when: not ansible_check_mode

    - name: Khẳng định file và mode đúng
      ansible.builtin.assert:
        that:
          - rendered_notice_stat.stat.exists
          - rendered_notice_stat.stat.isreg
          - rendered_notice_stat.stat.mode == "0644"
        fail_msg: "File thông báo hoặc quyền file không đúng"
      when: not ansible_check_mode

    - name: Đọc nội dung file kết quả
      ansible.builtin.slurp:
        src: /tmp/ansible-role-lab/demo/notice.txt
      register: rendered_notice_content
      when: not ansible_check_mode

    - name: Khẳng định nội dung đúng baseline
      ansible.builtin.assert:
        that:
          - (rendered_notice_content.content | b64decode | trim) == "Xin chào từ playbook"
      when: not ansible_check_mode
```

### Hai điểm đáng chú ý

- Các tác vụ `stat`/`slurp`/`assert` sau role là **bài kiểm tra thực hành**, không bắt buộc đặt vào playbook production. Trong project lớn, có thể chuyển chúng sang test riêng, Molecule scenario hoặc pipeline integration test.
- Các task đọc file được **bỏ qua khi `ansible_check_mode` là true**, vì `--check` trên thư mục chưa tồn tại chỉ dự đoán thay đổi, không thực sự tạo file để `slurp` đọc. Không nên để một test đọc file ở bước check mode làm người học tưởng role bị lỗi khi mới chạy lần đầu.

Role đã có validation tập trung, còn playbook xác định **host** và **đầu vào**. Đây là ranh giới chủ động giữa orchestration và reusable content.

## 13. Kiểm tra cú pháp và phạm vi host trước khi chạy

Từ gốc `ansible-role-lab/`:

```bash
ansible --version
ansible-playbook -i inventory.ini site.yml --syntax-check
ansible-playbook -i inventory.ini site.yml --list-hosts
```

Mong đợi:

- `--syntax-check` không báo lỗi cú pháp playbook.
- `--list-hosts` chỉ liệt kê `localhost` từ nhóm `lab`.
- Runtime có thể phân giải `practice_notice` theo `roles_path` hoặc đường dẫn project.

**Nhưng syntax-check không phải kiểm thử validation đầy đủ.** Nó không bảo đảm `practice_notice_directory` hợp lệ trong mọi lần launch, không mô phỏng việc tạo file, và không khẳng định file template sẽ render thành nội dung đúng khi chạy thật.

### Nếu role không được tìm thấy

Kiểm tra:

1. Bạn đang ở đúng thư mục gốc có `ansible.cfg`.
2. `ansible --version` đang dùng file config nào.
3. `roles_path = ./roles` trỏ đúng thư mục chứa `practice_notice`.
4. Tên trong `include_role: name: practice_notice` khớp folder.
5. Nếu chạy qua EE/AWX, project và role có được mount/đóng gói trong môi trường thực thi không.

Không cần cài role vào global Ansible path chỉ vì nó là role; khi phát triển, `roles/` trong repository là lựa chọn đơn giản và có thể kiểm soát qua Git.

## 14. Chạy ở check mode rồi chạy thật

Đầu tiên có thể dùng check mode:

```bash
ansible-playbook -i inventory.ini site.yml --check --diff
```

Kết quả dự kiến: argument validation và `assert` xử lý đầu vào, các module hỗ trợ check mode báo thay đổi *có thể xảy ra*, nhưng không tạo file mới. Do các task hậu kiểm có điều kiện `not ansible_check_mode`, chúng được bỏ qua khi mô phỏng.

Sau đó chạy thật trên localhost:

```bash
ansible-playbook -i inventory.ini site.yml
```

Đầu ra mong đợi:

- Role argument validation thành công.
- Role assert chấp nhận thư mục, tên file, nội dung và mode.
- Thư mục `/tmp/ansible-role-lab/demo` tồn tại, file `notice.txt` được tạo.
- Các task kiểm tra `stat`/`slurp`/`assert` pass.

Kiểm tra bằng lệnh shell đọc nội dung:

```bash
cat /tmp/ansible-role-lab/demo/notice.txt
```

Kết quả:

```text
Xin chào từ playbook
```

**Giới hạn của `--diff`:** template diff có thể hiển thị toàn bộ nội dung file thay đổi. Trong bài lab nội dung không nhạy cảm; trong production phải bảo vệ dữ liệu, có thể dùng `diff: false`, `no_log: true` hoặc tránh lưu diff vào CI artifact nếu file chứa bí mật.

## 15. Kiểm tra idempotence: chạy lần thứ hai

Không thay các biến đầu vào và chạy lại:

```bash
ansible-playbook -i inventory.ini site.yml
```

Nếu host và filesystem không có thay đổi từ bên ngoài, task `ansible.builtin.file` và `ansible.builtin.template` thường sẽ không cần ghi lại, nên tổng kết `PLAY RECAP` thường cho thấy `changed=0`. Các task kiểm tra `stat`, `slurp` và `assert` chỉ đọc/đánh giá, không cần thay đổi trạng thái.

**Đây là kiểm tra idempotence cơ bản, không phải bằng chứng tuyệt đối**:

- Nếu một tiến trình khác thay nội dung/mode của file giữa hai lượt chạy, role có thể ghi lại file và báo `changed`; đó là hành vi đưa trạng thái về mong muốn.
- Nếu input mới thay đổi message, file phải được cập nhật và báo `changed`.
- Các task có `changed_when` hoặc command không idempotent trong role thực tế có thể làm kết quả khác.
- Tính idempotent của role không đồng nghĩa file có nội dung đúng; cần cả assertions về hậu điều kiện.

Kiểm tra idempotence trong CI có thể tự động so sánh changed count hoặc dùng Molecule `idempotence`. Tuy vậy **Molecule test chỉ có ý nghĩa nếu verify cũng kiểm tra kết quả đúng**, chứ không chỉ mong `changed=0`.

## 16. Negative test 1: thiếu input bắt buộc

Tạo `tests/missing-message.yml`:

```yaml
---
- name: Kiểm tra role từ chối input thiếu
  hosts: lab
  gather_facts: false
  connection: local

  tasks:
    - name: Gọi role nhưng cố ý không cung cấp message
      ansible.builtin.include_role:
        name: practice_notice
      vars:
        practice_notice_directory: /tmp/ansible-role-lab/negative
```

Chạy trong **lab**:

```bash
ansible-playbook -i inventory.ini tests/missing-message.yml
```

**Kết quả mong đợi là FAIL**, vì `practice_notice_message` được khai báo `required: true` nhưng không có giá trị trong role defaults hay lời gọi. Trên những phiên bản Ansible có role argument validation, lỗi xuất hiện trong bước xác thực tham số, **trước các task tạo thư mục và render file**.

Điểm quan trọng về kiểm thử:

- Negative test **thành công về mặt mục tiêu kiểm thử** khi Ansible trả lỗi dự kiến.
- Trên shell/CI, lệnh vẫn trả **exit code khác 0**. Nếu tự động hóa negative tests, phải ghi nhận và kiểm tra đúng lỗi dự kiến, không dùng cách “bỏ qua mọi lỗi”.
- `--syntax-check` có thể pass dù thiếu giá trị runtime; không lấy syntax-check thay cho negative test.

### Nếu không thấy lỗi required

Đầu tiên kiểm tra có nguồn khác vô tình định nghĩa `practice_notice_message` không: `group_vars`, `host_vars`, play vars, extra vars hoặc defaults do người khác thêm. Role argument validation kiểm tra **giá trị hiệu lực**, không chỉ file `site.yml`. Một input được supply qua `-e` vẫn làm required pass.

## 17. Negative test 2: mode nằm ngoài `choices`

Playbook `site.yml` đã cung cấp message hợp lệ. Bây giờ truyền một extra var có mode không được cho phép:

```bash
ansible-playbook -i inventory.ini site.yml \
  -e '{"practice_notice_mode":"0777"}'
```

**Kết quả mong đợi:** argument validation báo lỗi vì `"0777"` không thuộc `choices: ["0644", "0640"]`. Role không được chạy tới bước cập nhật file.

Tại sao extra var có tác dụng? Theo variable precedence, `--extra-vars` có độ ưu tiên cao, nên nó có thể ghi đè `practice_notice_mode: "0644"` trong role defaults. Đó cũng là lý do validation phải kiểm tra **giá trị hiệu lực của role**, không chỉ kiểm tra file defaults.

Không nên coi việc dùng `-e` để ghi đè cấu hình production là thao tác vô hại. Nó có thể thay người dùng SSH, inventory vars, đường dẫn file và các giá trị ảnh hưởng tới nhiều hosts; luôn giới hạn môi trường và kiểm soát nguồn extra vars.

## 18. Negative test 3: đường dẫn ngoài phạm vi

Thử một input có kiểu hợp lệ nhưng **không được chính sách lab cho phép**:

```bash
ansible-playbook -i inventory.ini site.yml \
  -e '{"practice_notice_directory":"/etc"}'
```

**Kết quả mong đợi:** argument spec chấp nhận một chuỗi; `ansible.builtin.assert` trong `tasks/main.yml` kiểm tra regex và trả **FAILED** trước khi tạo/sửa file.

Đây là ví dụ cho thấy hai tầng validation khác nhau:

| Lỗi đầu vào | Phát hiện bởi |
| --- | --- |
| Thiếu `practice_notice_message` | `meta/argument_specs.yml` → `required` |
| `practice_notice_mode: "0777"` | `meta/argument_specs.yml` → `choices` |
| `practice_notice_directory: /etc` | `ansible.builtin.assert` → regex phạm vi |
| `practice_notice_filename: ../../bad.txt` | `ansible.builtin.assert` → regex tên file |
| `practice_notice_message: ""` | `ansible.builtin.assert` → độ dài sau trim |

Với một tên file không hợp lệ:

```bash
ansible-playbook -i inventory.ini site.yml \
  -e '{"practice_notice_filename":"../../bad.txt"}'
```

Với thông điệp rỗng:

```bash
ansible-playbook -i inventory.ini site.yml \
  -e '{"practice_notice_message":""}'
```

Các bài test này cũng phải thất bại trước thao tác ghi file. Hãy kiểm tra `PLAY RECAP` và thứ tự task: không nên có task `Tạo thư mục` hoặc `Render file` đã thay đổi trạng thái trong một case bị validator từ chối.

## 19. Phân biệt “required”, “đúng kiểu” và “đúng ngữ nghĩa”

Một biến có thể:

- **Được định nghĩa** nhưng là chuỗi rỗng.
- **Có kiểu string** nhưng là đường dẫn ngoài phạm vi cho phép.
- **Có mode hợp lệ** nhưng vi phạm chính sách khác của ứng dụng.
- **Có danh sách đúng kiểu** nhưng rỗng trong khi nghiệp vụ cần ít nhất một phần tử.
- **Có giá trị hợp lệ khi kiểm tra** nhưng môi trường đích đã thay đổi trước khi tác vụ ghi.

Vì vậy:

1. **`required`** kiểm tra sự hiện diện theo specification.
2. **`type`** kiểm tra/chuyển kiểu theo hệ thống argument validator.
3. **`choices`** giới hạn tập giá trị hợp lệ.
4. **`assert`** kiểm tra ràng buộc nghiệp vụ/quan hệ/giá trị cụ thể.
5. **Kiểm thử sau thực thi** xác nhận tài nguyên cuối cùng thật sự đúng.

Không dùng `debug` để in giá trị mật khẩu nhằm “kiểm tra role nhận input hay chưa”. Với secret, có thể dùng `assert` kiểm tra biến tồn tại, độ dài tối thiểu hoặc định dạng phù hợp mà không lộ giá trị; đặt `no_log: true` nếu task có nguy cơ chứa thông tin nhạy cảm.

## 20. Cách gọi role: `roles`, `import_role` và `include_role`

Ansible hỗ trợ nhiều cách gọi role. Với ví dụ học tập:

### Cách 1 — `roles:` trong play

```yaml
---
- name: Cấu hình notice bằng vai trò tĩnh trong play
  hosts: lab
  gather_facts: false
  roles:
    - role: practice_notice
      vars:
        practice_notice_directory: /tmp/ansible-role-lab/from_roles
        practice_notice_message: "Được gọi qua roles"
```

Đây là cách gọn khi role cần chạy như thành phần chính của play, trước các `tasks` thường (sau `pre_tasks`).

### Cách 2 — `ansible.builtin.import_role`

```yaml
- name: Import role bằng tên tường minh
  ansible.builtin.import_role:
    name: practice_notice
  vars:
    practice_notice_directory: /tmp/ansible-role-lab/from_import
    practice_notice_message: "Được gọi qua import_role"
```

Import là kiểu **tĩnh**: những task của role được xử lý từ giai đoạn parse, hữu ích khi muốn thứ tự và tag behavior theo cách đó. Tuy nhiên việc lộ biến/handlers của role có thể phụ thuộc phiên bản và lựa chọn public/private. Đừng suy rằng import và include có scope hoàn toàn giống nhau.

### Cách 3 — `ansible.builtin.include_role`

```yaml
- name: Gọi role động
  ansible.builtin.include_role:
    name: practice_notice
  vars:
    practice_notice_directory: /tmp/ansible-role-lab/from_include
    practice_notice_message: "Được gọi qua include_role"
```

Include là kiểu **động**: phù hợp khi logic runtime quyết định có gọi role hay không, hoặc cần lặp lại role với bộ input khác nhau. Các chi tiết về tags, conditionals, biến công khai và handler scope khác với import; tham khảo tài liệu chính thức nếu sử dụng phức tạp.

**Cả ba cơ chế** đều có thể kích hoạt role argument validation khi role có `meta/argument_specs.yml` và Ansible hỗ trợ. Trong bài ta dùng `include_role` để dễ đặt validation cạnh một lời gọi có đầu vào rõ ràng.

## 21. Biến truyền vào role và vấn đề precedence

Trong lab, `practice_notice_filename` và `practice_notice_mode` nằm trong role defaults; người gọi role có thể thay chúng:

```yaml
- name: Gọi role với mode khác được phép
  ansible.builtin.include_role:
    name: practice_notice
  vars:
    practice_notice_directory: /tmp/ansible-role-lab/restricted
    practice_notice_message: "Nội dung giới hạn quyền đọc"
    practice_notice_filename: restricted.txt
    practice_notice_mode: "0640"
```

Với các playbook production, một thiết kế phổ biến là đặt default ở role, đặt khác biệt môi trường trong `group_vars`/`host_vars`, và truyền các input đặc biệt khi gọi role nếu cần. Tuy vậy, **extra vars `-e` có precedence rất cao** và có thể ghi đè cả input mà bạn nghĩ đã cố định trong playbook.

Không nên tạo cùng một public input trong `vars/main.yml` rồi cố “sửa” bằng group vars. Role vars có precedence cao hơn và tạo bất ngờ cho người sử dụng. Hãy dùng:

- **`defaults/main.yml`**: các input có default và cho phép cấu hình.
- **`meta/argument_specs.yml`**: schema và mô tả hợp đồng.
- **`tasks/main.yml`**: assertions về giá trị và quan hệ.
- **`vars/main.yml`** (khi cần): các hằng số nội bộ mà người dùng không thường override.

Đặt tên có prefix như `practice_notice_*` giúp giảm nguy cơ va chạm, nhưng **prefix không tự ngăn ghi đè**. Khả năng ghi đè là một phần cơ chế biến của Ansible, cần được thiết kế và kiểm thử.

## 22. Role với input danh sách hoặc cấu trúc phức tạp

Khi mở rộng, một role có thể cần danh sách users, ports, mount points hoặc dictionary cấu hình. Role argument specs còn hỗ trợ kiểu `list`, `dict` và `elements`. Ví dụ **chỉ minh họa schema cho role khác**:

```yaml
---
argument_specs:
  main:
    short_description: Ví dụ role với input có cấu trúc
    options:
      app_listen_ports:
        type: list
        elements: int
        required: true
      app_settings:
        type: dict
        options:
          environment:
            type: str
            choices:
              - staging
              - production
            required: true
```

Đây **không phải file cần chép đè** vào `practice_notice/meta/argument_specs.yml`, vì role `practice_notice` không có `app_listen_ports` hay `app_settings`. Nó cho thấy cấu trúc contract có thể mở rộng khi role quản lý nhiều input.

Với các yêu cầu như “các port phải không trùng”, “port phải nằm trong 1–65535”, “ở production không được bật debug” hoặc “hai trường phải xuất hiện cùng nhau”, dùng thêm `assert`/custom validation phù hợp. Kiểm tra kiểu list `int` **không tự áp dụng kiểm tra phạm vi cổng**.

### Chọn thời điểm để tạo thêm entry point

Role phức tạp có thể có `tasks/install.yml`, `tasks/configure.yml` hoặc `tasks/remove.yml` và argument spec riêng cho từng entry point. Không cần tách nhiều entry points chỉ vì role có nhiều tasks; làm vậy có thể tăng số interface phải duy trì. Khi chọn `tasks_from`, tên khóa trong `argument_specs` phải tương ứng, và cần kiểm thử đúng entry point.

## 23. Di chuyển handlers, files và dependencies khi role lớn hơn

Ví dụ lab không cần handler. Nhưng nếu playbook gốc có handler restart dịch vụ, một bản chuyển đổi hoàn chỉnh thường cần:

| Từ playbook cũ | Vị trí trong role mới |
| --- | --- |
| Tasks cấu hình ứng dụng | `roles/<role>/tasks/main.yml` hoặc files được include |
| Biến tùy chọn | `roles/<role>/defaults/main.yml` |
| Biến nội bộ | `roles/<role>/vars/main.yml` |
| File template | `roles/<role>/templates/` |
| File tĩnh | `roles/<role>/files/` |
| Handler | `roles/<role>/handlers/main.yml` |
| Role dependencies | `roles/<role>/meta/main.yml` khi phù hợp |
| Input schema | `roles/<role>/meta/argument_specs.yml` |

Ví dụ handler chỉ minh họa cho một role quản lý dịch vụ Linux có systemd:

```yaml
# roles/example_service/handlers/main.yml
---
- name: Restart example service
  ansible.builtin.service:
    name: example-service
    state: restarted
```

Task template có thể dùng `notify: Restart example service` để chỉ restart khi cấu hình thực sự thay đổi. **Không thêm handler này vào role `practice_notice`**: bài lab chỉ tạo file text và không có `example-service` nào được cài.

Khi role thực sự quản lý service, input validation cần chặt hơn: tên package/service, đường dẫn cấu hình, port, credentials, restart policy và compatibility theo OS phải được kiểm thử. Chuyển mã thành role **không tự làm module trở nên idempotent hoặc an toàn**.

## 24. Dùng Git và pull request để review lần refactor

Một pull request chuyển playbook sang role nên cho reviewer thấy **hai loại thay đổi**:

1. **Tổ chức code**: task/template được chuyển sang role; hành vi kết quả dự kiến giữ nguyên.
2. **Hợp đồng input**: tên biến mới, required/defaults/choices, các giá trị trước đây được chấp nhận nay bị từ chối (nếu có).

Checklist cho PR:

- Tên role và prefix biến đã rõ ràng chưa?
- Có input nào trước đây nằm trong play vars nhưng hiện bị bỏ sót khi gọi role không?
- Template có giữ đúng nội dung, newline, ownership/mode không?
- Validation có thực sự chạy **trước** các task thay đổi không?
- Negative tests đã kiểm tra missing required, invalid choices và invalid paths chưa?
- Check mode có chạy được không; các task hậu kiểm có xử lý check mode đúng không?
- Role có dùng biến/secret từ inventory, AWX hoặc CI ngoài những input được công bố không?
- Có đường nâng cấp cho các playbook hiện đang gọi biến cũ không?
- Có thể quay lại commit trước nếu phát hiện regression trên staging không?

Không coi `git diff --check` hay `--syntax-check` là bằng chứng đủ rằng chức năng đã tương đương. Phải so sánh **đầu ra của playbook cũ và role mới**, kiểm tra lỗi input và hành vi idempotent.

## 25. Cách kiểm thử role trong CI và Molecule

Với một role nhỏ, có thể dùng pipeline theo các lớp:

```mermaid
flowchart LR
    A["PR: playbook → role"] --> B["YAML lint / syntax"]
    B --> C["Valid input<br/>localhost smoke"]
    C --> D["Invalid input<br/>negative tests"]
    D --> E["Idempotence<br/>chạy lại"]
    E --> F["Review + staging"]
```

### Các lớp kiểm tra

| Kiểm tra | Mục tiêu | Chưa bảo đảm |
| --- | --- | --- |
| YAML lint | File hợp lệ và theo quy tắc style | Role tạo kết quả đúng |
| `--syntax-check` | Phân tích playbook/role cơ bản | Schema/regex đúng với mọi giá trị runtime |
| Valid input test | Role tạo file đúng, mode đúng, assertions pass | Mọi nền tảng/OS đều tương thích |
| Negative test | Input sai bị từ chối trước side effects | Không còn mọi đường tấn công ngoài ý định |
| Idempotence | Chạy lại cùng input không thay đổi ngoài ý muốn | Giá trị cuối cùng đã đúng nghiệp vụ |
| Staging/integration | Hành vi trong môi trường đại diện | Không còn khác biệt production |

Khi phát triển role phức tạp, có thể tạo **Molecule scenario** chứa `converge.yml` gọi role với input hợp lệ, `verify.yml` xác minh file/service và những scenario riêng thử input sai. Dùng các biến/credential test, không lấy secret production làm dữ liệu kiểm thử.

### Lưu ý với negative test trong CI

Vì lệnh negative test **cố ý trả exit code lỗi**, pipeline phải đối chiếu lỗi kỳ vọng. Ví dụ một test runner có thể khẳng định lỗi chứa tên `practice_notice_message` và không có thay đổi file trước đó. **Không biến bất kỳ exit code khác 0 nào thành PASS**: lỗi kết nối, thiếu role hoặc syntax cũng có thể tạo exit code khác 0, nhưng không chứng minh validator đúng.

## 26. Thêm kiểm soát an toàn trước khi dùng role trên nhiều máy

Trong lab, `localhost` là an toàn tương đối vì người học kiểm soát đường dẫn và không cần `become`. Trong hạ tầng thật, một role có khả năng ghi file có thể cần:

- **Scope đúng:** chọn nhóm inventory, môi trường và `--limit` chính xác.
- **Privilege tối thiểu:** không bật `become: true` nếu role không cần.
- **Đường dẫn được quản trị:** file chỉ được ghi trong thư mục thuộc ứng dụng/OS phù hợp, có owner/group và mode rõ ràng.
- **Secrets:** nếu có mật khẩu/token trong template, dùng Ansible Vault hoặc secret manager; `no_log: true` và `diff: false` ở những task nhạy cảm.
- **Version control:** role và collections được kiểm tra/pin version trong repo hoặc EE.
- **Change verification:** `--syntax-check`, `--list-hosts`, `--check --diff` khi thích hợp, thử canary, health checks và rollback.
- **Audit:** Git commit, PR, người phê duyệt, AWX Job ID, inventory/host coverage và kết quả sau triển khai.

### Vai trò của Ansible Vault

Vault **mã hóa dữ liệu nhạy cảm ở trạng thái lưu trữ** và có thể cung cấp input cho role. Nhưng:

- Role không nên in secret qua `debug` hoặc failure message.
- `meta/argument_specs.yml` mô tả tên/kiểu input, **không chứa mật khẩu thật**.
- `no_log: true` giúp giảm lộ secret trong output, nhưng không thay thế quyền filesystem, CI artifacts và secret manager.
- Nếu khóa Vault bị lộ, `ansible-vault rekey` chỉ đổi khóa mã hóa file; secret thật của database/API vẫn cần rotate riêng nếu có nguy cơ lộ.

Ví dụ lab không dùng Vault vì input là nội dung công khai. Không đưa secrets thật vào `practice_notice_message`, vì template sẽ ghi thông điệp ra file với mode `0644` mặc định.

## 27. Các lỗi thường gặp khi chuyển playbook thành role

| Lỗi hoặc biểu hiện | Nguyên nhân khả dĩ | Hướng xử lý |
| --- | --- | --- |
| `role 'practice_notice' was not found` | Sai `roles_path`, tên folder hoặc runtime | Kiểm tra config path, project mount và cấu trúc `roles/` |
| `practice_notice_message is undefined` | Thiếu biến hoặc đặt tên cũ `notice_message` | Truyền đúng input trong `include_role.vars` |
| Validation không bắt thiếu input | Không có `meta/argument_specs.yml` đúng chỗ, Ansible quá cũ hoặc input đến từ nguồn khác | Kiểm tra version, file và giá trị hiệu lực |
| Mode `0777` vẫn được nhận | `choices` sai hoặc role không nạp specs | Xem spec của `main` và kiểm thử trên runtime thực |
| Role báo lỗi path nhưng không tìm ra giá trị | Extra vars, inventory hoặc play variables ghi đè | Xem precedence và launch inputs, không in secret |
| Không tìm thấy `notice.j2` | Template chưa chuyển vào `roles/practice_notice/templates/` | Kiểm tra đường dẫn src tương đối với role |
| `--check` báo lỗi khi `slurp` file mới | Check mode không tạo file | Bỏ qua hậu kiểm trong check mode, chạy test thật trên lab |
| File đúng nhưng mode khác | Chuỗi mode, umask hoặc quyền host | Dùng `mode: "0644"` và kiểm tra `stat.mode` |
| Lần hai vẫn báo `changed` | Input không ổn định, template thay đổi, file bị bên ngoài sửa | So diff và task nào changed, không tắt changed_when tùy tiện |
| Role chạy được trên laptop nhưng không trên AWX | EE thiếu role, config/path khác, variables khác | Xác minh Project revision, EE image và Job ID |
| Include role bỏ qua task khi dùng tags | Tag behavior khác import, role validation có thể mang tag `always` | Xem `--list-tags`/docs và test trong execution context thật |
| Role không thể ghi vào `/tmp` | Quyền, symlink, sandbox policy hoặc OS khác | Kiểm tra quyền và chọn lab path đã được phép, không bật sudo vô điều kiện |

### Gỡ lỗi có trình tự

1. **Không tìm thấy role:** kiểm tra cấu trúc, role path và version Ansible trước.
2. **Không tìm thấy biến:** xem nguồn variable và đúng prefix, rồi `meta/argument_specs.yml`.
3. **Validator từ chối input:** phân biệt `required/type/choices` với `assert`.
4. **Template thất bại:** xem biến Jinja2, file nguồn, quyền đích và path.
5. **Hậu kiểm thất bại:** so file thực với baseline về nội dung và mode.
6. **CI khác laptop:** kiểm tra runtime/EE, inventory, extra vars, commit và plugin versions.

## 28. Bài tập nâng cao

### Bài A — Thêm input `practice_notice_enabled`

Thêm biến Boolean `practice_notice_enabled` với default `true`. Khi `false`, role vẫn kiểm tra input cần thiết theo chính sách nhưng không tạo hoặc cập nhật file.

**Gợi ý:** bổ sung `type: bool` trong argument specs, `practice_notice_enabled: true` ở defaults, và điều kiện `when: practice_notice_enabled | bool` trên các task thay đổi. Kiểm tra lại ý nghĩa của `required`: nếu người dùng muốn “disabled không cần message” thì đó là hợp đồng **có điều kiện**, không nên giữ `required: true` rồi kỳ vọng validation tự bỏ qua.

### Bài B — Thử mode hợp lệ khác

Gọi role với:

```yaml
practice_notice_directory: /tmp/ansible-role-lab/restricted
practice_notice_message: "Thông báo được giới hạn quyền"
practice_notice_filename: restricted.txt
practice_notice_mode: "0640"
```

**Yêu cầu:** role pass, file đúng nội dung và `stat.mode == '0640'`. Chạy lại không đổi input phải không phát sinh thay đổi ngoài ý muốn. Thảo luận vì sao một quyền file hợp lệ về mặt schema vẫn có thể quá rộng với thông tin mật.

### Bài C — Thêm ràng buộc độ dài tên file

Regex hiện tại cho phép phần tên rất dài. Hãy giới hạn tổng độ dài file name và test hai case: tên hợp lệ và tên vượt giới hạn.

**Gợi ý:** thêm `practice_notice_filename | length <= 64` vào `assert` hoặc một kiểm tra riêng. Lưu ý giới hạn độ dài tên file thực tế còn phụ thuộc filesystem; không nên xem `64` là chuẩn chung.

### Bài D — Chỉ định biến từ `group_vars`

Thay vì truyền toàn bộ input trong `site.yml`, đặt thông điệp và đường dẫn vào `group_vars/lab.yml` rồi gọi role.

**Câu hỏi:** khi người chạy truyền `-e '{"practice_notice_message":"override"}'`, nội dung file nào được render?

**Gợi ý đáp án:** extra vars có precedence rất cao, nên thông điệp hiệu lực là `override`. Đừng sửa `group_vars` nhiều lần nếu một launcher/AWX vẫn đang truyền extra vars ghi đè.

### Bài E — Chuyển role sang collection

Một đội muốn phân phối role này cho nhiều repository. Hãy phác thảo tên collection `acme.infrastructure` với role `practice_notice`.

**Gợi ý:** khi đóng gói thành collection, người gọi có thể dùng FQCN `acme.infrastructure.practice_notice`. Cần đảm bảo collection artifact bao gồm role tasks/defaults/meta/templates và yêu cầu phiên bản Ansible phù hợp. Việc phân phối qua collection là bước tiếp theo, không bắt buộc để hoàn thành lab standalone.

## 29. Câu hỏi tự kiểm tra

**1.** Tại sao chuyển task sang `roles/practice_notice/tasks/main.yml` chưa đủ để role được xem là có interface tốt?

**Đáp án:** Vì chưa có hợp đồng input, giá trị mặc định, kiểm tra required/type/choices và ràng buộc nghiệp vụ. Role có thể vẫn nhận biến ngầm từ playbook hoặc hành xử sai khi caller truyền giá trị không hợp lệ.

**2.** `defaults/main.yml` và `meta/argument_specs.yml` khác nhau thế nào?

**Đáp án:** Defaults cung cấp giá trị mặc định có precedence thấp; argument specs mô tả và kiểm tra input của role. Chúng bổ sung cho nhau nhưng không thay thế việc kiểm tra hậu điều kiện.

**3.** Vì sao `practice_notice_directory: /etc` không bị loại ngay ở argument spec?

**Đáp án:** Nó là string, đúng kiểu đã khai báo. Chính sách giới hạn đường dẫn thuộc tầng `assert`, nơi kiểm tra giá trị chứ không chỉ kiểu dữ liệu.

**4.** Vì sao thử `practice_notice_mode: "0777"` có thể phát hiện lỗi sớm hơn thử render template?

**Đáp án:** Nó vi phạm `choices` trong schema; khi validator hoạt động, lỗi xuất hiện trước các task tạo tài nguyên.

**5.** Vai trò của `--syntax-check`, `--check` và một lần chạy thật là gì?

**Đáp án:** Syntax-check kiểm tra cấu trúc; check mode dự đoán những thay đổi mà module hỗ trợ; lần chạy thật ở lab/staging cùng hậu kiểm mới chứng minh file được tạo đúng.

**6.** Tại sao `changed=0` ở lần chạy thứ hai chưa đủ chứng minh role đúng?

**Đáp án:** Một cấu hình sai nhưng ổn định cũng có thể báo không thay đổi; cần xác minh nội dung, mode, đường dẫn và yêu cầu nghiệp vụ.

**7.** Vì sao không nên dùng `vars/main.yml` cho mọi input mà người dùng được phép đổi?

**Đáp án:** Role vars có precedence cao, có thể ghi đè cấu hình inventory ngoài ý định; defaults phù hợp hơn cho các input public có thể tùy biến.

**8.** Nếu gọi role trong AWX mà role không tìm thấy, cần kiểm tra gì?

**Đáp án:** Repository/Project revision, EE/runtime và role path/collection dependencies của job thực tế, không chỉ Python/Ansible ở laptop.

## 30. Checklist hoàn thành bài thực hành

- [ ] Playbook gốc được lưu và có baseline về file, nội dung, mode, trạng thái changed.
- [ ] Role `practice_notice` có tên và prefix biến dễ hiểu.
- [ ] `tasks/main.yml` chỉ chứa hành vi tái sử dụng và kiểm tra đầu vào liên quan.
- [ ] `defaults/main.yml` chỉ cung cấp defaults cho input không bắt buộc.
- [ ] `meta/argument_specs.yml` có entry point `main` và các options đúng.
- [ ] Hai input cần thiết được đánh dấu `required: true` và không bị defaults che mất.
- [ ] `practice_notice_mode` có `choices` được kiểm chứng bằng negative test.
- [ ] Regex/độ dài thông điệp được kiểm tra **trước** task tạo thư mục và render file.
- [ ] Template nằm trong `roles/practice_notice/templates/notice.j2`.
- [ ] `site.yml` chọn đúng nhóm `lab` và gọi role với input tường minh.
- [ ] `--syntax-check` và `--list-hosts` pass.
- [ ] `--check --diff` được sử dụng có hiểu giới hạn và không làm lộ bí mật.
- [ ] Lần chạy thật tạo file đúng nội dung, quyền và đường dẫn.
- [ ] Lần chạy thứ hai không thay đổi khi đầu vào và trạng thái đã ổn định.
- [ ] Missing required, invalid mode, invalid directory, invalid filename và empty message đều bị từ chối.
- [ ] Không có case input sai làm ghi file trước khi validation hoàn tất.
- [ ] Đã xem xét variable precedence, tags, môi trường EE/AWX và compatibility.
- [ ] Không dùng secret production, không dùng tài khoản root và không trỏ tới máy production.
- [ ] Đã có PR hoặc ghi chú về những thay đổi interface so với playbook cũ.

## Ghi nhớ

- **Playbook chọn nơi và thứ tự chạy; role đóng gói hành vi có thể tái sử dụng**.
- **Role defaults xác định giá trị tùy chọn; argument specs xác định hợp đồng; assert kiểm tra quy tắc nghiệp vụ**.
- **Validation phải xảy ra trước khi ghi thay đổi**, nhất là khi input ảnh hưởng đến đường dẫn, quyền và tài nguyên.
- **Kiểm tra hợp lệ chỉ là bước đầu**: cần kiểm thử hậu điều kiện và khả năng chạy lại không đổi trạng thái.
- **Tiền tố tên biến rõ ràng, FQCN cho modules và đường dẫn chuẩn của role** giúp giảm xung đột và dễ bảo trì.
- **Môi trường chạy quan trọng**: role trong Git có thể khác role/collection thực được EE hoặc AWX nạp; luôn xác minh runtime khi triển khai.
- **Refactor thành công là giữ hành vi đúng và làm interface an toàn hơn**, không đơn thuần đổi vị trí file.

### Tài liệu tham khảo

- [Ansible — Roles](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_reuse_roles.html): cấu trúc role, defaults, tasks, handlers, arguments và tái sử dụng.
- [Ansible — Role argument specification](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_reuse_roles.html#role-argument-validation): `meta/argument_specs.yml`, validation và entry points.
- [Ansible — ansible.builtin.validate_argument_spec](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/validate_argument_spec_module.html): các kiểu, kiểm tra tham số và cơ chế validation.
- [Ansible — ansible.builtin.assert](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/assert_module.html): kiểm tra điều kiện nghiệp vụ.
- [Ansible — ansible.builtin.include_role](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/include_role_module.html): cách nạp role động.
- [Ansible — ansible.builtin.import_role](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/import_role_module.html): cách nạp role tĩnh.
- [Ansible — ansible.builtin.template](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/template_module.html): template Jinja2, chế độ check/diff, quyền file.
- [Ansible — ansible.builtin.stat](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/stat_module.html): xác minh file/mode.
- [Ansible — ansible.builtin.slurp](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/slurp_module.html): đọc nội dung file để so sánh.
- [Ansible — Variable precedence](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html): defaults, role vars, task vars và extra vars.
- [Ansible — Check and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): mô phỏng thay đổi và giới hạn.
- [Ansible — Molecule test a role](https://docs.ansible.com/projects/molecule/getting-started-roles/): kiểm thử role bằng scenario, converge, verify và idempotence.
