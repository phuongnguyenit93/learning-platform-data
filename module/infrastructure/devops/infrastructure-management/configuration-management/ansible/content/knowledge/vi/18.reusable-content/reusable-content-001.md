# Tách playbook lớn theo ranh giới trách nhiệm

## Mục tiêu bài học

Khi Ansible được dùng để quản lý nhiều dịch vụ và nhiều nhóm máy, một playbook ban đầu thường bắt đầu bằng vài task đơn giản. Theo thời gian, nó có thể phát triển thành hàng trăm task: kiểm tra đầu vào, chuẩn bị hệ điều hành, cài package, tạo user, dựng cấu hình, quản lý secret, khởi động dịch vụ, chạy health check và triển khai theo từng môi trường.

Nếu tất cả logic nằm trong một file, người vận hành khó tìm được nơi cần sửa, khó tái sử dụng một phần quy trình và dễ tạo ra những phụ thuộc ngầm giữa các task. Một thay đổi nhỏ ở giai đoạn cài đặt cũng có thể ảnh hưởng đến phần kiểm tra hoặc rollback.

Trong Ansible, có nhiều cơ chế để chia công việc theo **ranh giới trách nhiệm**:

- Tách nhiều **playbook** để biểu diễn các giai đoạn hoặc luồng điều phối độc lập.
- Tách **task file** để gom các thao tác liên quan và gọi bằng `import_tasks` hoặc `include_tasks`.
- Đóng gói một trách nhiệm có thể tái sử dụng thành **role**, với cấu trúc chuẩn gồm tasks, handlers, defaults, vars, templates, files và metadata.
- Dùng `import_playbook` để ghép nhiều playbook ở cấp entrypoint.

Bài học thuộc chương **Tái sử dụng**, trong module học tự động hóa cấu hình hạ tầng bằng Ansible qua inventory, kết nối, playbook, module, biến và Jinja2. Trọng tâm là lựa chọn ranh giới phù hợp để playbook lớn dễ đọc, dễ kiểm tra, có thể chạy lại và có phạm vi thay đổi rõ ràng.

Sau bài học, bạn có thể:

- Phân biệt playbook, play, task file và role.
- Chia một quy trình triển khai thành các phase có đầu vào, đầu ra và điều kiện rõ ràng.
- Dùng `import_playbook`, `import_tasks`, `include_tasks` đúng ngữ cảnh.
- Hiểu ảnh hưởng của static/dynamic reuse tới `when`, `loop`, tags, variables và lỗi khi parse.
- Quyết định khi nào nên tạo role, khi nào chỉ cần task file.
- Tổ chức entrypoint, inventory, vars, templates và roles thành một dự án có thể vận hành trong CI/CD.
- Kiểm tra luồng sau khi tách mà không thay đổi hành vi mong muốn.

## 1. Vì sao cần ranh giới trách nhiệm?

Hãy hình dung một playbook đơn giản đang triển khai dịch vụ `order-api`:

```yaml
---
- name: Triển khai order API
  hosts: app
  become: true

  tasks:
    - name: Kiểm tra hệ điều hành
      ansible.builtin.assert:
        that:
          - ansible_facts['os_family'] in ['Debian', 'RedHat']

    - name: Cài package
      ansible.builtin.package:
        name: python3
        state: present

    - name: Tạo user dịch vụ
      ansible.builtin.user:
        name: order-api
        system: true
        state: present

    - name: Tạo thư mục ứng dụng
      ansible.builtin.file:
        path: /opt/order-api
        state: directory
        owner: order-api
        group: order-api
        mode: "0750"

    - name: Triển khai cấu hình
      ansible.builtin.template:
        src: templates/order-api.conf.j2
        dest: /etc/order-api.conf
      notify: Restart order-api

    - name: Cài đặt ứng dụng
      ansible.builtin.copy:
        src: files/order-api.tar.gz
        dest: /opt/order-api/order-api.tar.gz
        owner: order-api
        group: order-api
        mode: "0640"

    - name: Kiểm tra endpoint
      ansible.builtin.uri:
        url: http://127.0.0.1:8080/health
        status_code: 200

  handlers:
    - name: Restart order-api
      ansible.builtin.service:
        name: order-api
        state: restarted
```

Khi chỉ có một dịch vụ và ít task, cấu trúc này vẫn dễ hiểu. Nhưng khi thêm database, reverse proxy, user vận hành, TLS certificate, backup và các môi trường staging/production, file có thể trở nên dài và khó xác định:

- Task nào là tiền kiểm?
- Task nào thay đổi máy?
- Task nào chỉ xác minh trạng thái?
- Handler nào thuộc dịch vụ nào?
- Biến nào là mặc định của thành phần, biến nào do môi trường quyết định?
- Có thể chạy lại riêng giai đoạn nào khi một bước thất bại?

Tách theo ranh giới trách nhiệm làm cho mỗi phần có **một mục đích dễ mô tả**. Người đọc có thể tìm đúng phần cần sửa và hiểu thứ tự điều phối mà không phải đọc toàn bộ file.

### Nguyên tắc chia phần

Một cách phân chia thực tế:

| Ranh giới | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| Playbook | Luồng công việc hoặc giai đoạn nào được điều phối? | `site.yml`, `deploy.yml`, `verify.yml` |
| Play | Nhóm host nào thực hiện một giai đoạn? | `hosts: web`, `hosts: database` |
| Task file | Những thao tác nào thuộc cùng một bước? | `tasks/install.yml`, `tasks/configure.yml` |
| Role | Thành phần nào có thể được gọi như một đơn vị độc lập? | `roles/nginx`, `roles/order_api` |
| Inventory/vars | Giá trị nào thay đổi theo host hoặc môi trường? | `group_vars/production.yml` |
| Template/file | Nội dung tài nguyên nào được quản lý? | `templates/app.conf.j2`, `files/ca.pem` |

Không nên chia file chỉ dựa trên số dòng. Một task file dài 100 dòng nhưng có một trách nhiệm rõ ràng có thể dễ hiểu hơn năm file nhỏ chỉ chứa một vài task rời rạc. Mục đích là giảm liên kết ngầm và đặt tên đúng với công việc.

## 2. Chọn cấp tổ chức phù hợp

Bốn khái niệm thường gặp:

**Playbook** là file YAML mô tả một hoặc nhiều play, hoặc một entrypoint ghép các playbook khác. Đây thường là điểm bắt đầu của lệnh `ansible-playbook`.

**Play** gắn một nhóm host với một chuỗi task, handlers, vars và các thiết lập điều phối. Một play thường đại diện cho một giai đoạn trên một phạm vi máy nhất định.

**Task file** là file YAML chứa danh sách task có thể được nạp vào play bằng `import_tasks` hoặc `include_tasks`. Nó giúp phân đoạn task nhưng không tự tạo namespace riêng như role.

**Role** là đơn vị tái sử dụng có cấu trúc chuẩn. Role có thể chứa tasks, handlers, defaults, vars, templates, files và metadata. Role phù hợp khi một trách nhiệm cần được dùng lại, có giao diện biến đầu vào rõ ràng và có thể được kiểm tra độc lập.

| Tiêu chí | Playbook/play | Task file | Role |
| --- | --- | --- | --- |
| Mục tiêu | Điều phối luồng và host | Gom một nhóm task | Đóng gói một trách nhiệm |
| Chứa nhiều play? | Có | Không | Không |
| Có handlers riêng? | Có thể khai báo trong play | Không có namespace handlers riêng | Có thư mục handlers |
| Có defaults/vars chuẩn? | Có vars theo play | Dùng ngữ cảnh gọi | Có defaults và vars của role |
| Templates/files theo cấu trúc chuẩn? | Có thể để ở thư mục dự án | Dùng đường dẫn theo dự án/ngữ cảnh | Có thư mục templates/files |
| Dễ gọi ở nhiều playbook? | Import playbook khác | Import/include file | Gọi role bằng roles/import_role/include_role |
| Dùng khi nào? | Luồng triển khai | Tách đoạn logic nội bộ | Thành phần có thể tái sử dụng |

Một quy tắc quyết định nhanh:

- Nếu phần việc có vòng đời và host scope riêng, hãy cân nhắc một **play** hoặc playbook riêng.
- Nếu chỉ muốn tách nhóm task để file chính ngắn hơn, hãy dùng **task file**.
- Nếu phần việc có cấu hình, handlers, template và giao diện biến riêng, hãy cân nhắc **role**.
- Nếu cần ghép nhiều playbook thành một quy trình, hãy dùng **import_playbook** ở entrypoint.

## 3. Thiết kế ranh giới theo phase triển khai

Một dịch vụ web có thể được chia thành các phase sau:

```text
site.yml (entrypoint)
   |
   +--> 00_preflight.yml
   |       |
   |       +--> kiểm tra inventory, OS, biến đầu vào
   |
   +--> 10_prepare.yml
   |       |
   |       +--> chuẩn bị user, thư mục, package nền
   |
   +--> 20_deploy.yml
   |       |
   |       +--> triển khai artifact và cấu hình
   |       +--> notify handlers
   |
   +--> 30_verify.yml
   |       |
   |       +--> health check, service state
   |
   +--> 90_finalize.yml
           |
           +--> ghi nhận kết quả, dọn dữ liệu tạm
```

Các phase này được biểu diễn bằng playbook riêng để có thể điều khiển theo host/vars khác nhau. Tên có tiền tố số giúp nhìn thứ tự trong thư mục, nhưng thứ tự thực tế phải được khai báo ở entrypoint, không dựa vào thứ tự hệ điều hành trả về khi liệt kê file.

### Giao diện của từng phase

Trước khi tách file, xác định rõ:

| Thuộc tính | Preflight | Prepare | Deploy | Verify |
| --- | --- | --- | --- | --- |
| Đầu vào | Inventory, facts, cấu hình môi trường | Kết quả tiền kiểm | Artifact, vars, đường dẫn | Dịch vụ đã triển khai |
| Thực hiện | Chủ yếu read-only/assert | Tạo nền tảng hệ thống | Thay đổi file/package/service | Kiểm tra trạng thái |
| Đầu ra | Host đủ điều kiện hoặc fail | User, thư mục, package sẵn sàng | Cấu hình và bản phát hành mới | Kết quả health check |
| Ranh giới lỗi | Dừng trước thay đổi | Dừng nếu nền tảng chưa đủ | Không tiếp tục nếu validate fail | Dừng rollout nếu không khỏe |

Phase cần được đặt tên bằng động từ hoặc kết quả rõ ràng. Tránh tên chung như `misc.yml`, `common2.yml`, `other_tasks.yml`; chúng không giúp người đọc biết trách nhiệm.

## 4. Ghép playbook với import_playbook

`ansible.builtin.import_playbook` cho phép ghép nội dung của một playbook khác ở **cấp playbook**, không phải nằm trong `tasks:`. Đây là static reuse: Ansible đọc cấu trúc được import khi xử lý playbook.

Cấu trúc dự án:

```text
ansible-project/
├── ansible.cfg
├── inventory/
│   └── staging.ini
├── site.yml
├── playbooks/
│   ├── preflight.yml
│   ├── prepare.yml
│   ├── deploy.yml
│   └── verify.yml
├── group_vars/
│   └── all.yml
├── templates/
│   └── order-api.conf.j2
└── files/
    └── order-api.tar.gz
```

File `site.yml`:

```yaml
---
- name: Kiểm tra trước khi triển khai
  ansible.builtin.import_playbook: playbooks/preflight.yml

- name: Chuẩn bị host ứng dụng
  ansible.builtin.import_playbook: playbooks/prepare.yml

- name: Triển khai ứng dụng
  ansible.builtin.import_playbook: playbooks/deploy.yml

- name: Xác minh sau triển khai
  ansible.builtin.import_playbook: playbooks/verify.yml
```

Các file được import cần chứa một danh sách play. Ví dụ `playbooks/preflight.yml`:

```yaml
---
- name: Tiền kiểm các máy ứng dụng
  hosts: app
  gather_facts: true

  tasks:
    - name: Chỉ chấp nhận các họ hệ điều hành được hỗ trợ
      ansible.builtin.assert:
        that:
          - ansible_facts['os_family'] in ['Debian', 'RedHat']
        fail_msg: Hệ điều hành chưa được hỗ trợ
```

File `playbooks/prepare.yml`:

```yaml
---
- name: Chuẩn bị nền tảng máy ứng dụng
  hosts: app
  become: true

  tasks:
    - name: Đảm bảo user ứng dụng tồn tại
      ansible.builtin.user:
        name: order-api
        system: true
        state: present

    - name: Tạo thư mục ứng dụng
      ansible.builtin.file:
        path: /opt/order-api
        state: directory
        owner: order-api
        group: order-api
        mode: "0750"
```

File `playbooks/deploy.yml`:

```yaml
---
- name: Triển khai artifact và cấu hình
  hosts: app
  become: true

  tasks:
    - name: Triển khai artifact
      ansible.builtin.copy:
        src: ../files/order-api.tar.gz
        dest: /opt/order-api/order-api.tar.gz
        owner: order-api
        group: order-api
        mode: "0640"

    - name: Cập nhật cấu hình
      ansible.builtin.template:
        src: ../templates/order-api.conf.j2
        dest: /etc/order-api.conf
        owner: root
        group: root
        mode: "0640"
      notify: Restart order-api

  handlers:
    - name: Restart order-api
      ansible.builtin.service:
        name: order-api
        state: restarted
```

File `playbooks/verify.yml`:

```yaml
---
- name: Xác minh ứng dụng sau triển khai
  hosts: app
  gather_facts: false

  tasks:
    - name: Kiểm tra endpoint nội bộ
      ansible.builtin.uri:
        url: http://127.0.0.1:8080/health
        status_code: 200
        return_content: false
      register: health_result
      retries: 5
      delay: 2
      until: health_result.status == 200
```

Các ví dụ là cấu trúc học tập; trước khi chạy cần thay tên dịch vụ, user, đường dẫn, artifact và endpoint theo môi trường thực. `import_playbook` ghép các play vào cùng một lượt chạy, giúp thứ tự phase nhìn thấy ngay trong entrypoint.

### Điểm cần lưu ý với đường dẫn

Đường dẫn tương đối của task file, template và file nguồn có thể được phân giải theo ngữ cảnh của playbook/role đang chạy. Khi tách cấu trúc, hãy giữ layout rõ và kiểm tra bằng `--syntax-check`, `--list-hosts` cùng lần chạy lab. Trong role, dùng cấu trúc chuẩn của role và các biến đường dẫn phù hợp thay vì sao chép đường dẫn tương đối dài từ root.

## 5. Tách task bằng import_tasks

`ansible.builtin.import_tasks` là static import cho danh sách task. Ansible nạp task file khi parse playbook. Cú pháp:

```yaml
tasks:
  - name: Nạp nhóm task cài đặt
    ansible.builtin.import_tasks: tasks/install.yml

  - name: Nạp nhóm task cấu hình
    ansible.builtin.import_tasks: tasks/configure.yml
```

File được import phải chứa danh sách task, không phải một play có `hosts:`. Ví dụ:

```text
deploy.yml
tasks/
├── install.yml
├── configure.yml
└── verify.yml
```

`tasks/install.yml`:

```yaml
---
- name: Cài package nền
  ansible.builtin.package:
    name:
      - python3
      - curl
    state: present

- name: Tạo user ứng dụng
  ansible.builtin.user:
    name: order-api
    system: true
    state: present
```

`tasks/configure.yml`:

```yaml
---
- name: Đảm bảo thư mục cấu hình tồn tại
  ansible.builtin.file:
    path: /etc/order-api
    state: directory
    owner: root
    group: root
    mode: "0755"

- name: Sinh file cấu hình
  ansible.builtin.template:
    src: order-api.conf.j2
    dest: /etc/order-api/order-api.conf
    mode: "0640"
```

Trong playbook cha:

```yaml
---
- name: Cấu hình order API
  hosts: app
  become: true

  tasks:
    - name: Cài đặt
      ansible.builtin.import_tasks: tasks/install.yml
      tags:
        - install

    - name: Cấu hình
      ansible.builtin.import_tasks: tasks/configure.yml
      tags:
        - configure
```

Với import tĩnh, task được nhập vào cấu trúc play như thể khai báo trực tiếp. Các keyword như `when`, `tags`, `become` được kế thừa xuống các task được import theo quy tắc của Ansible. Nếu gắn `when` trên import, điều kiện có thể được đánh giá trên từng task được import, không chỉ một lần ở thời điểm import. Điều này đặc biệt quan trọng nếu một task trong file thay đổi giá trị biến được dùng trong điều kiện.

Ví dụ:

```yaml
- name: Nhập nhóm task chỉ khi cần cài
  ansible.builtin.import_tasks: tasks/install.yml
  when: install_runtime | bool
```

Điều kiện áp dụng cho các task được import. Nếu task đầu thay đổi một biến bằng `set_fact`, task sau có thể được đánh giá với giá trị mới và bị skip. Đừng coi `when` ở import như một điều kiện bao trọn file chỉ kiểm tra duy nhất một lần.

## 6. Dùng include_tasks cho nạp động

`ansible.builtin.include_tasks` là dynamic reuse: file task được nạp trong lúc playbook đang thực thi. Nó phù hợp khi tên file hoặc nội dung cần nạp phụ thuộc vào biến/điều kiện runtime hoặc khi muốn lặp một nhóm task.

Ví dụ chọn file cài đặt theo OS family:

```yaml
---
- name: Cài runtime theo hệ điều hành
  hosts: app
  gather_facts: true
  become: true

  tasks:
    - name: Nạp task cho Debian family
      ansible.builtin.include_tasks: tasks/install-debian.yml
      when: ansible_facts['os_family'] == 'Debian'

    - name: Nạp task cho RedHat family
      ansible.builtin.include_tasks: tasks/install-redhat.yml
      when: ansible_facts['os_family'] == 'RedHat'
```

Với include động, điều kiện trên include quyết định có nạp file hay không. Các task trong file không tự động nhận điều kiện `when` của include giống cách import tĩnh; nếu cần một điều kiện áp dụng cho mọi task được nạp, có thể dùng `apply:` hoặc đặt điều kiện rõ trên các task tùy mục tiêu và phiên bản.

### Kết hợp include_tasks với loop

Một danh sách database có thể cần cùng một tập task kiểm tra:

```yaml
- name: Kiểm tra từng database endpoint
  ansible.builtin.include_tasks: tasks/check-database.yml
  loop: "{{ database_targets }}"
  loop_control:
    loop_var: database
    label: "{{ database.name }}"
```

Trong file `tasks/check-database.yml`:

```yaml
---
- name: Kiểm tra endpoint database hiện tại
  ansible.builtin.debug:
    msg: "Kiểm tra {{ database.name }} tại {{ database.host }}:{{ database.port }}"
```

Biến `database` do vòng lặp bên ngoài cung cấp có thể được dùng trong task file được include. Dùng `loop_var` tường minh để tránh xung đột với `item` của loop bên trong.

### So sánh import_tasks và include_tasks

| Tiêu chí | `import_tasks` | `include_tasks` |
| --- | --- | --- |
| Nạp lúc nào? | Static, khi parse playbook | Dynamic, lúc thực thi |
| Tên file phụ thuộc biến runtime? | Không phù hợp với giá trị chỉ biết lúc chạy | Có thể dùng biến runtime |
| Dùng loop trên chính lời gọi? | Không hỗ trợ loop theo cách dynamic include | Có |
| `when` ở lời gọi | Được áp dụng lên từng task được import | Quyết định include có được nạp không |
| Task hiển thị trong list/parse | Thường hiển thị ngay trong cấu trúc | Chỉ xuất hiện khi include được thực thi; có thể dùng `--list-tasks` nhưng không phản ánh hết dynamic path |
| Phù hợp | Các bước cố định, cấu trúc tĩnh | Nhánh runtime, loop qua nhóm task |

Chọn cơ chế dựa vào nhu cầu thực tế. Không dùng `include_tasks` chỉ vì nó mới hơn; static import thường giúp người đọc và công cụ phân tích nhìn thấy cấu trúc rõ hơn. Ngược lại, không dùng `import_tasks` khi tên file thật sự phụ thuộc vào kết quả chỉ có trong runtime.

## 7. Tác động tới tags, when và variables

Việc chia file không chỉ là thao tác di chuyển YAML. Một số keyword thay đổi phạm vi theo cách file được nạp.

### Tags

Với static import, tag gắn trên import được kế thừa xuống task được nhập:

```yaml
- name: Nhóm task cài đặt
  ansible.builtin.import_tasks: tasks/install.yml
  tags:
    - install
```

Với dynamic include, tag đặt trên `include_tasks` chủ yếu gắn vào chính include task; các task bên trong không tự nhận tag đó như static import. Nếu muốn truyền tag xuống nội dung được include, dùng `apply:`:

```yaml
- name: Nhóm task cài đặt động
  ansible.builtin.include_tasks:
    file: tasks/install.yml
    apply:
      tags:
        - install
  tags:
    - always
```

`always` giúp include task được xét khi người dùng chọn tag khác; tuy nhiên phải kiểm thử hành vi tag theo playbook thực. Tránh lạm dụng vì nó có thể làm task được chạy trong những lượt người vận hành tưởng đã loại trừ.

### Variables

Task file không có namespace biến riêng như role. Biến trong play, inventory hoặc hostvars vẫn được dùng theo phạm vi và precedence Ansible bình thường. Khi truyền dữ liệu cho nhóm task, có thể dùng biến play hoặc tham số rõ ràng qua cấu trúc dữ liệu.

Ví dụ:

```yaml
vars:
  app_config:
    name: order-api
    port: 8080

tasks:
  - name: Import task sử dụng app_config
    ansible.builtin.import_tasks: tasks/configure-app.yml
```

Trong file được import:

```yaml
- name: In cấu hình ứng dụng
  ansible.builtin.debug:
    msg: "{{ app_config.name }} listens on {{ app_config.port }}"
```

Khi tách thành role, cân nhắc đặt giá trị có thể tùy chỉnh trong `defaults/main.yml` và dùng tên biến có namespace của role, ví dụ `order_api_port`, để hạn chế va chạm với biến của dự án khác.

### When và điều kiện runtime

Nếu nhánh phụ thuộc OS, facts phải được thu thập trước. Nếu điều kiện phụ thuộc kết quả task, dynamic include có thể phù hợp hơn vì include được đánh giá khi chạy.

Ví dụ dùng biến runtime:

```yaml
tasks:
  - name: Đọc trạng thái thành phần
    ansible.builtin.command: /usr/local/bin/detect-runtime
    register: runtime_detection
    changed_when: false

  - name: Nạp nhóm task theo kết quả phát hiện
    ansible.builtin.include_tasks: "tasks/runtime-{{ runtime_detection.stdout | trim }}.yml"
```

Đây là ví dụ cần validate output trước khi dùng làm tên file. Không ghép trực tiếp dữ liệu không tin cậy vào đường dẫn include; hãy kiểm tra bằng allowlist:

```yaml
- name: Chỉ cho phép runtime được hỗ trợ
  ansible.builtin.assert:
    that:
      - runtime_detection.stdout | trim in ['python', 'node']
```

## 8. Khi nào nên đóng gói thành role?

Task file là công cụ tổ chức nội bộ đơn giản. Khi một thành phần có nhiều loại tài nguyên, biến, handler và template, role thường là ranh giới tốt hơn.

Ví dụ role `order_api`:

```text
roles/
└── order_api/
    ├── defaults/
    │   └── main.yml
    ├── vars/
    │   └── main.yml
    ├── tasks/
    │   └── main.yml
    ├── handlers/
    │   └── main.yml
    ├── templates/
    │   └── order-api.conf.j2
    ├── files/
    │   └── order-api.tar.gz
    ├── meta/
    │   └── main.yml
    └── README.md
```

Vai trò các thư mục:

| Thư mục | Mục đích |
| --- | --- |
| `defaults/main.yml` | Giá trị mặc định dễ override từ inventory/play |
| `vars/main.yml` | Biến nội bộ của role, precedence cao hơn defaults; không đặt cấu hình môi trường dễ override ở đây nếu không cần |
| `tasks/main.yml` | Điểm vào task của role |
| `handlers/main.yml` | Handler do role sở hữu |
| `templates/` | Template Jinja2 |
| `files/` | File tĩnh được copy |
| `meta/main.yml` | Metadata, dependency và thông tin role |

Ví dụ `roles/order_api/defaults/main.yml`:

```yaml
---
order_api_user: order-api
order_api_port: 8080
order_api_install_dir: /opt/order-api
order_api_service_name: order-api
```

`roles/order_api/tasks/main.yml`:

```yaml
---
- name: Tạo user ứng dụng
  ansible.builtin.user:
    name: "{{ order_api_user }}"
    system: true
    state: present

- name: Tạo thư mục cài đặt
  ansible.builtin.file:
    path: "{{ order_api_install_dir }}"
    state: directory
    owner: "{{ order_api_user }}"
    group: "{{ order_api_user }}"
    mode: "0750"

- name: Triển khai cấu hình
  ansible.builtin.template:
    src: order-api.conf.j2
    dest: /etc/order-api.conf
    owner: root
    group: root
    mode: "0640"
  notify: Restart order API
```

`roles/order_api/handlers/main.yml`:

```yaml
---
- name: Restart order API
  ansible.builtin.service:
    name: "{{ order_api_service_name }}"
    state: restarted
```

Playbook gọi role:

```yaml
---
- name: Triển khai order API
  hosts: app
  become: true

  roles:
    - role: order_api
      tags:
        - order_api
```

Role có giao diện rõ: biến bắt đầu bằng `order_api_` là đầu vào có thể tùy chỉnh; task và handler nội bộ thực hiện trách nhiệm triển khai dịch vụ. Với dự án dùng Ansible Galaxy collections, role có thể nằm trong collection namespace và được gọi bằng tên đầy đủ tùy cấu trúc phân phối.

### Defaults hay vars?

- Đặt biến cấu hình mà người gọi được phép thay đổi trong `defaults/main.yml`.
- Dùng `vars/main.yml` cho hằng số nội bộ thật sự cần precedence cao; hạn chế đặt cổng, đường dẫn môi trường hoặc thông số thường override tại đây.
- Không lưu secrets dạng rõ trong defaults hoặc vars. Dùng Vault/secret manager.
- Đặt biến có prefix của role để tránh xung đột với biến cùng tên từ inventory hoặc role khác.

Không biến role thành một "playbook lớn khác" bằng cách đưa mọi thứ vào một role duy nhất. Role nên đại diện cho một thành phần hoặc trách nhiệm có giao diện ổn định, không phải một thư mục để chứa toàn bộ dự án.

## 9. Dùng import_role và include_role

Role có thể được gọi theo nhiều cách.

### roles keyword

```yaml
- name: Triển khai các role cơ bản
  hosts: app
  become: true

  roles:
    - common
    - order_api
```

Đây là cách khai báo role theo cấu trúc play. Role được xử lý như các role ở cấp play; thứ tự khai báo giúp nhìn thấy các thành phần được sử dụng.

### import_role

Static import role:

```yaml
tasks:
  - name: Nhập task của role order_api
    ansible.builtin.import_role:
      name: order_api
```

Phù hợp khi muốn role xuất hiện như một phần cấu trúc tĩnh của play. Các keyword và tags có thể được áp dụng theo quy tắc static import.

### include_role

Dynamic include role:

```yaml
tasks:
  - name: Gọi role theo môi trường đã kiểm tra
    ansible.builtin.include_role:
      name: order_api
    when: deploy_order_api | bool
```

Dùng khi muốn role được gọi có điều kiện runtime hoặc lặp theo dữ liệu. Ví dụ:

```yaml
- name: Cấu hình nhiều instance của cùng thành phần
  ansible.builtin.include_role:
    name: order_api
    public: false
  vars:
    order_api_port: "{{ instance.port }}"
  loop: "{{ order_api_instances }}"
  loop_control:
    loop_var: instance
    label: "{{ instance.name }}"
```

Đây là mẫu cần xem xét kỹ nếu role có tasks tạo tài nguyên dùng chung hoặc handler giống nhau. Không phải role nào cũng được thiết kế để gọi nhiều lần với các cấu hình song song; hãy kiểm tra tính idempotent và tác động tới cùng file/service.

### So sánh

| Cách gọi | Loại | Tình huống |
| --- | --- | --- |
| `roles:` | Role ở cấp play | Danh sách role cố định |
| `import_role` | Static | Cấu trúc tĩnh, tags/tasks dễ nhìn khi parse |
| `include_role` | Dynamic | Điều kiện/loop phụ thuộc runtime |

Cũng giống task file, chọn static hay dynamic theo nhu cầu runtime và khả năng phân tích. Đừng chọn chỉ theo thói quen.

## 10. Tổ chức thư mục dự án hoàn chỉnh

Một layout có thể phát triển theo quy mô:

```text
ansible-project/
├── ansible.cfg
├── requirements.yml
├── inventories/
│   ├── staging/
│   │   ├── hosts.yml
│   │   └── group_vars/
│   │       └── all.yml
│   └── production/
│       ├── hosts.yml
│       └── group_vars/
│           └── all.yml
├── site.yml
├── playbooks/
│   ├── preflight.yml
│   ├── deploy.yml
│   ├── verify.yml
│   └── maintenance.yml
├── roles/
│   ├── common/
│   ├── nginx/
│   └── order_api/
├── tasks/
│   ├── checks.yml
│   └── cleanup.yml
├── templates/
│   └── monitoring-agent.conf.j2
└── README.md
```

Một số nguyên tắc tổ chức:

1. **Entrypoint rõ:** `site.yml` thể hiện các phase quan trọng, không nhồi mọi thao tác.
2. **Inventory theo môi trường:** staging và production tách biệt để giảm khả năng nhắm sai host.
3. **Role theo thành phần:** common, nginx, order_api là những trách nhiệm có thể tái sử dụng.
4. **Task file cho logic nội bộ:** checks/cleanup có thể dùng lại trong nhiều play mà chưa cần role đầy đủ.
5. **Collections/requirements được quản lý:** ghi nhận dependency và phiên bản để CI/controller nhất quán.
6. **Secrets tách khỏi văn bản thường:** dùng Vault/secret manager, kiểm soát quyền và log.
7. **README mô tả giao diện:** mục đích, biến đầu vào, handlers, dependency, lệnh chạy và giới hạn.

Không có một layout bắt buộc cho mọi repo. Hãy bắt đầu nhỏ, chỉ thêm lớp tổ chức khi có ranh giới trách nhiệm thực sự.

## 11. Kiểm tra sau khi tách

Việc chuyển task sang file mới có thể vô tình làm thay đổi đường dẫn tương đối, tags, biến hoặc thứ tự handler. Sau khi tách, cần so sánh hành vi.

### Kiểm tra cú pháp và host scope

```bash
ansible-inventory -i inventories/staging/hosts.yml --graph
ansible-playbook -i inventories/staging/hosts.yml site.yml --syntax-check
ansible-playbook -i inventories/staging/hosts.yml site.yml --list-hosts
ansible-playbook -i inventories/staging/hosts.yml site.yml --list-tasks
```

`--list-tasks` hữu ích với static import, nhưng có thể không hiển thị đầy đủ những task chỉ được nạp động từ `include_tasks`/role khi điều kiện runtime chưa được đánh giá.

### Kiểm tra tag

```bash
ansible-playbook -i inventories/staging/hosts.yml site.yml --list-tags
ansible-playbook -i inventories/staging/hosts.yml site.yml --tags deploy --list-tasks
```

Nếu đổi từ `import_tasks` sang `include_tasks`, hãy kiểm tra lại hành vi tag và cách include được chọn. Không giả định tag của include tự lan xuống các task con.

### Kiểm tra hành vi

Với thay đổi file cấu hình, có thể chạy staging với `--check --diff` nếu module hỗ trợ, nhưng không coi check mode là bằng chứng đầy đủ cho mọi tác vụ. Kiểm tra:

- Host được chọn có giống trước khi refactor?
- Các task chạy đúng thứ tự?
- Handler vẫn được notify và flush đúng lúc?
- Biến và đường dẫn template vẫn resolve như mong đợi?
- `when`, tags và loop có cùng phạm vi?
- Chạy lại playbook có idempotent?
- Nhánh lỗi/rescue có dừng hoặc phục hồi đúng?

Hãy so sánh trước/sau bằng output có kiểm soát trong lab/staging. Không chạy refactor lần đầu trực tiếp trên toàn bộ production.

## 12. Playbook lab hoàn chỉnh: tách task theo trách nhiệm

Bài lab sau chạy trên localhost, chỉ tạo thư mục và file trong thư mục con của project. Nó minh họa cách entrypoint import các phần việc nhỏ hơn.

Cấu trúc:

```text
reuse-lab/
├── site.yml
├── tasks/
│   ├── preflight.yml
│   ├── prepare.yml
│   └── verify.yml
└── templates/
    └── app.conf.j2
```

`site.yml`:

```yaml
---
- name: Thực hành tách task theo trách nhiệm
  hosts: localhost
  connection: ansible.builtin.local
  gather_facts: true

  vars:
    app_name: order-api
    app_port: 8080
    lab_output_dir: "{{ playbook_dir }}/output"

  tasks:
    - name: Tiền kiểm biến đầu vào
      ansible.builtin.import_tasks: tasks/preflight.yml
      tags:
        - preflight

    - name: Chuẩn bị thư mục lab
      ansible.builtin.import_tasks: tasks/prepare.yml
      tags:
        - prepare

    - name: Xác minh kết quả
      ansible.builtin.import_tasks: tasks/verify.yml
      tags:
        - verify
```

`tasks/preflight.yml`:

```yaml
---
- name: Kiểm tra tên và cổng
  ansible.builtin.assert:
    that:
      - app_name is match('^[a-z][a-z0-9-]*$')
      - app_port | int >= 1
      - app_port | int <= 65535
```

`tasks/prepare.yml`:

```yaml
---
- name: Tạo thư mục output của lab
  ansible.builtin.file:
    path: "{{ lab_output_dir }}"
    state: directory
    mode: "0700"

- name: Render file cấu hình lab
  ansible.builtin.template:
    src: "{{ playbook_dir }}/templates/app.conf.j2"
    dest: "{{ lab_output_dir }}/app.conf"
    mode: "0600"
```

`templates/app.conf.j2`:

```text
# Generated by Ansible
service={{ app_name }}
port={{ app_port }}
```

`tasks/verify.yml`:

```yaml
---
- name: Đọc file cấu hình được tạo
  ansible.builtin.slurp:
    src: "{{ lab_output_dir }}/app.conf"
  register: generated_config

- name: Xác nhận nội dung
  ansible.builtin.assert:
    that:
      - "'service=order-api' in (generated_config.content | b64decode)"
      - "'port=8080' in (generated_config.content | b64decode)"
    success_msg: Cấu hình lab đúng với biến đầu vào
```

Chạy trong thư mục `reuse-lab/`:

```bash
ansible-playbook site.yml --syntax-check
ansible-playbook site.yml --list-tasks
ansible-playbook site.yml
ansible-playbook site.yml
```

Lần chạy đầu tạo thư mục và file; lần sau thường trả `ok` nếu nội dung không đổi. Đây là bài lab idempotent và không thay đổi cấu hình hệ thống ngoài thư mục project.

### Thử chuyển static import thành dynamic include

Thay một lời gọi `import_tasks` bằng `include_tasks`, ví dụ:

```yaml
- name: Nạp bước verify động
  ansible.builtin.include_tasks: tasks/verify.yml
  when: run_verification | default(true) | bool
```

Khai báo `run_verification: false` trong vars để quan sát include bị bỏ qua. So sánh với static import có `when` được áp dụng trên từng task con. Kiểm tra lại tags bằng `--list-tags`/lệnh chạy thực tế để thấy sự khác biệt.

## 13. Lỗi thường gặp khi chia playbook

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `import_playbook` báo lỗi khi đặt trong tasks | Module chỉ dùng ở cấp playbook | Đưa import ra cấp cao nhất, bên cạnh các play |
| `import_tasks` không đọc được file | Đường dẫn sai hoặc file không phải danh sách task | Kiểm tra file, cấu trúc và ngữ cảnh đường dẫn |
| `include_tasks` không nạp file mong muốn | Biến runtime sai hoặc điều kiện include false | In/validate biến và xem task include có được chạy không |
| Task tag không chạy như trước sau refactor | Khác biệt inheritance giữa static import và dynamic include | Kiểm tra `apply.tags`, tag trên include và `--list-tags` |
| `when` bị đánh giá khác | Static import áp điều kiện trên từng task; dynamic include quyết định nạp file | Chọn cơ chế đúng với mục tiêu điều kiện |
| Biến không được tìm thấy sau khi tách | Thay đổi phạm vi/đường dẫn hoặc tên biến | Xác định nguồn biến inventory/play/role, dùng tên namespace |
| Template/file không tìm thấy | Đường dẫn tương đối thay đổi khi di chuyển task hoặc role | Dùng layout rõ; kiểm tra search path, dùng role path khi ở trong role |
| Handler không chạy | Notify sai tên, task không changed hoặc handler ở sai play | Kiểm tra tên, scope và thứ tự handler |
| Chạy role lặp gây cấu hình xung đột | Role không thiết kế cho nhiều instance hoặc biến dùng chung | Thiết kế input riêng và kiểm tra idempotence |
| `--list-tasks` thiếu task | Task được nạp động và chưa thực thi | Kiểm tra include condition và chạy staging với dữ liệu phù hợp |
| Entrypoint chạy phase sai thứ tự | Chỉ dựa vào thứ tự file trong thư mục | Khai báo thứ tự rõ trong entrypoint |
| File quá nhỏ và quá nhiều include | Chia theo số dòng thay vì trách nhiệm | Gộp các task liên quan vào ranh giới có ý nghĩa |

Khi debug, đi theo trình tự:

1. Xác định file entrypoint đã gọi đúng playbook/task file/role chưa.
2. Kiểm tra thứ tự và host scope của từng play.
3. Xác định reuse là static hay dynamic.
4. Kiểm tra đường dẫn file, template và search path.
5. Kiểm tra biến, điều kiện, loop, tags và handler.
6. Chạy syntax check, list hosts, list tasks/tags và thử trong staging.
7. Chạy lại để kiểm tra idempotence.

## 14. Bài tập tự kiểm tra

1. Lấy một playbook có ít nhất 10 task. Nhóm các task thành preflight, prepare, deploy và verify; giải thích ranh giới của từng nhóm.
2. Tách các nhóm thành task file rồi gọi bằng `import_tasks`. Xác định biến nào được chia sẻ và đường dẫn nào cần điều chỉnh.
3. Tách các phase có host scope riêng thành playbook riêng rồi ghép bằng `import_playbook`. Chứng minh thứ tự play qua output.
4. Thay một import tĩnh bằng `include_tasks` phụ thuộc biến runtime. So sánh `when`, tags và `--list-tasks`.
5. Chọn một thành phần có template, handler, defaults và tasks; thiết kế thành role. Viết giao diện biến đầu vào có prefix.
6. So sánh gọi role bằng `roles:`, `import_role` và `include_role`; chỉ rõ trường hợp cần điều kiện hoặc loop runtime.
7. Đổi vị trí file template sau refactor; kiểm tra search path và sửa tham chiếu mà không hard-code đường dẫn khó bảo trì.
8. Tạo một playbook entrypoint chỉ điều phối; người đọc phải hiểu quy trình triển khai mà không cần đọc chi tiết mọi task.
9. Thiết kế cách chạy riêng phase verify bằng tags hoặc playbook riêng. Nêu giới hạn của việc bỏ qua các phase phụ thuộc.
10. Lập checklist kiểm tra trước/sau refactor: host scope, variables, handlers, tags, failure behavior và idempotence.

**Tiêu chí hoàn thành:** bạn tổ chức được entrypoint gọn, phân tách playbook/task file/role theo trách nhiệm, chọn đúng static hoặc dynamic reuse, giữ nguyên hành vi host/vars/tags/handler và chứng minh được playbook sau refactor vẫn chạy đúng, có thể lặp lại.

## Tài liệu tham khảo

- [Ansible — Reusing playbooks](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_reuse.html): static và dynamic reuse, import/include playbook và task.
- [Ansible — Importing playbooks](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_reuse.html#-importing-playbooks): cách ghép playbook bằng `import_playbook`.
- [Ansible — Reusing files and roles](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_reuse.html): `import_tasks`, `include_tasks`, `import_role` và `include_role`.
- [Ansible — Roles](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_reuse_roles.html): cấu trúc role, defaults, vars, tasks, handlers, templates và files.
- [Ansible — Tags](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_tags.html): kế thừa tag và tag với dynamic include.
- [Ansible — Directory layout](https://docs.ansible.com/ansible/latest/tips_tricks/sample_setup.html): ví dụ tổ chức cấu trúc dự án.
