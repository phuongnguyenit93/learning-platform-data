# Sử dụng role bằng `roles:`, `import_role` và `include_role`

## Mục tiêu bài học

Khi quản lý nhiều máy chủ bằng Ansible, chúng ta thường đóng gói các tác vụ lặp lại thành **role**: cài đặt gói, tạo tệp cấu hình, render template Jinja2, đăng ký handler, đặt giá trị mặc định và khai báo phụ thuộc. Sau khi tạo role, điều quan trọng tiếp theo là **gọi role đúng cách**. Ba hình thức phổ biến là khai báo trong `roles:` của một play, dùng `ansible.builtin.import_role`, hoặc dùng `ansible.builtin.include_role`.

Sau bài học, bạn có thể:

- Phân biệt việc nạp role **tĩnh** (khi phân tích playbook) và **động** (khi chạy đến tác vụ).
- Chọn đúng hình thức gọi role theo vị trí thực thi, `when`, `tags`, vòng lặp và phạm vi biến.
- Gọi một role từ bên trong role khác và nhận biết sự khác nhau với role dependencies.
- Kiểm tra trước khi áp dụng cấu hình trên nhiều máy và tránh các lỗi thường gặp.

> **Phạm vi:** Ví dụ sử dụng các plugin `ansible.builtin.*` thuộc Ansible Core. Hình thức `public` của `import_role` yêu cầu `ansible-core` từ **2.17**; các tính năng khác có thể thay đổi theo phiên bản, vì vậy hãy kiểm tra phiên bản thực tế bằng `ansible --version`.

## 1. Bối cảnh: Một role được dùng lại ở nhiều playbook

Giả sử đội vận hành muốn đặt thông báo đăng nhập (`/etc/motd`) nhất quán cho nhóm máy web. Để không sao chép cùng một `copy` task vào nhiều playbook, ta tạo role `banner`:

```text
ansible-project/
├── inventory.ini
├── site.yml
└── roles/
    └── banner/
        ├── defaults/
        │   └── main.yml
        └── tasks/
            └── main.yml
```

```ini
# inventory.ini — địa chỉ ví dụ, thay bằng inventory thật khi thực hành
[web]
web01 ansible_host=192.0.2.11
web02 ansible_host=192.0.2.12
```

```yaml
# roles/banner/defaults/main.yml
---
banner_message: "Máy chủ này được quản lý bằng Ansible"
```

```yaml
# roles/banner/tasks/main.yml
---
- name: Đặt thông báo đăng nhập thống nhất
  ansible.builtin.copy:
    dest: /etc/motd
    content: "{{ banner_message }}\n"
    owner: root
    group: root
    mode: '0644'
```

`banner_message` là biến đầu vào với giá trị mặc định. Playbook có thể truyền giá trị khác mà không cần sửa role. Module `copy` có tính **idempotent**: nếu nội dung và thuộc tính tệp đã đúng, Ansible không cần ghi lại tệp. Các ví dụ dùng `become: true` vì `/etc/motd` thường cần quyền quản trị; tài khoản SSH và phương thức nâng quyền được cấu hình qua inventory hoặc môi trường thực hành.

## 2. Cách thứ nhất: Khai báo role trong `roles:`

Đây là cách trực tiếp nhất khi role là một **bước cấu hình cố định của play**.

```yaml
# site.yml
---
- name: Cấu hình nền tảng máy web
  hosts: web
  gather_facts: false
  become: true

  pre_tasks:
    - name: Thông báo bắt đầu
      ansible.builtin.debug:
        msg: "Chuẩn bị cấu hình nhóm web"

  roles:
    - role: banner
      vars:
        banner_message: "Máy web thuộc hệ thống được quản lý tập trung"
      tags:
        - banner

  tasks:
    - name: Thông báo hoàn tất các role
      ansible.builtin.debug:
        msg: "Đã chạy xong phần roles của play"
```

**Thứ tự thực thi** trong một play thường là: `pre_tasks` → những role ở `roles:` theo thứ tự khai báo → `tasks` → `post_tasks`. Handler đã được notify sẽ được xử lý tại các điểm flush tương ứng; ví dụ, các handler từ `pre_tasks` được chạy trước phần roles. Nếu role khai báo `dependencies` trong `meta/main.yml`, Ansible xử lý các role phụ thuộc trước role đó.

`roles:` có tính chất **static**: Ansible biết trước các role khi phân tích playbook. Một `tags` khai báo ở mục role được áp dụng cho **các task bên trong role**. Điều kiện `when` ở mục role cũng áp dụng xuống các task của role, thay vì tạo một bước kiểm tra duy nhất bao quanh cả role.

```yaml
roles:
  - role: banner
    when: inventory_hostname in groups['web']
    tags: [banner]
```

Trong ví dụ trên, điều kiện được xét khi những task của `banner` thực thi. Với play đã dùng `hosts: web`, điều kiện này chỉ nhằm minh họa cách đặt `when`; thông thường bạn chỉ cần chọn đúng nhóm máy bằng `hosts`.

**Chọn `roles:` khi** danh sách vai trò tương đối cố định, chẳng hạn `baseline`, `users`, `monitoring`, `webserver` cần áp dụng tuần tự cho cùng nhóm host. Vì `roles:` nằm ở cấp play, bạn không thể đặt nó như một action bên trong một task.

## 3. Cách thứ hai: `ansible.builtin.import_role` — nạp tĩnh tại vị trí mong muốn

`import_role` cũng là **static**, nhưng được viết trong danh sách tác vụ. Bạn có thể đặt role giữa hai task để thể hiện rõ một quy trình vận hành.

```yaml
---
- name: Cấu hình banner ở giữa các bước kiểm tra
  hosts: web
  gather_facts: false
  become: true

  tasks:
    - name: Thông báo trước khi áp dụng role
      ansible.builtin.debug:
        msg: "Bắt đầu cấu hình"

    - name: Nạp tĩnh role banner
      ansible.builtin.import_role:
        name: banner
      vars:
        banner_message: "Được triển khai qua import_role"
      tags: [banner]

    - name: Kiểm tra tệp thông báo đã tồn tại
      ansible.builtin.stat:
        path: /etc/motd
      register: motd_info

    - name: Hiển thị kết quả
      ansible.builtin.debug:
        msg: "motd exists = {{ motd_info.stat.exists }}"
```

Mặc dù trông như một task, `import_role` được Ansible **mở rộng thành các task của role khi phân tích playbook**. Vì thế:

- Những task bên trong role có thể xuất hiện trong `--list-tasks`.
- `tags` đặt tại `import_role` được kế thừa bởi các task được import.
- `when` đặt tại `import_role` được gắn vào **từng task** của role và có thể được đánh giá lại trước mỗi task. Nếu một task thay đổi biến liên quan đến điều kiện, các task phía sau có thể có kết quả điều kiện khác.
- Không dùng `loop` trên `import_role` để lặp cả role; nếu cần lặp một role nhiều lần theo danh sách dữ liệu, dùng `include_role`.

Ví dụ áp dụng một điều kiện lên các task được import:

```yaml
- name: Chỉ cấu hình khi được phép
  ansible.builtin.import_role:
    name: banner
  when: enable_banner | default(false) | bool
```

Nếu biến `enable_banner` được thay đổi **bên trong role**, bạn cần cân nhắc tác động của việc điều kiện được đánh giá lại. Khi yêu cầu là quyết định một lần có chạy toàn bộ role hay không, `include_role` thường dễ diễn đạt ý định hơn.

**Chọn `import_role` khi** bạn biết chắc role cần chạy từ lúc viết playbook, cần xen role giữa các task khác, muốn tags kế thừa rõ ràng và muốn Ansible nhìn thấy các task ngay ở giai đoạn phân tích.

## 4. Cách thứ ba: `ansible.builtin.include_role` — nạp động lúc chạy

`include_role` được xử lý **khi playbook thực thi đến task include**. Điều này hữu ích nếu việc gọi role phụ thuộc vào kết quả hoặc dữ liệu tại thời điểm chạy.

```yaml
---
- name: Quyết định có chạy role ở thời điểm thực thi
  hosts: web
  gather_facts: false
  become: true
  vars:
    enable_banner: true

  tasks:
    - name: Chỉ nạp banner nếu cấu hình cho phép
      ansible.builtin.include_role:
        name: banner
      vars:
        banner_message: "Được triển khai qua include_role"
      when: enable_banner | bool
```

Ở đây `when` kiểm tra **task include**. Nếu biểu thức sai, role không được nạp cho lần gọi đó. Khi điều kiện đúng, các task bên trong role thực thi theo logic riêng của chúng; `when` của include không tự động được gắn lên từng task con.

### 4.1. Lặp role theo nhiều đối tượng

`include_role` hỗ trợ `loop`, rất phù hợp khi một role cấu hình **nhiều đối tượng độc lập**. Giả sử role `site_config` nhận `site_name`, `site_port` và tạo một tệp cấu hình riêng cho từng site:

```yaml
- name: Cấu hình từng site bằng cùng một role
  ansible.builtin.include_role:
    name: site_config
  vars:
    site_name: "{{ current_site.name }}"
    site_port: "{{ current_site.port }}"
  loop:
    - { name: alpha, port: 8081 }
    - { name: beta, port: 8082 }
  loop_control:
    loop_var: current_site
```

Đây là ví dụ về **cách gọi**; trước khi chạy cần triển khai role `site_config` có xử lý `site_name` và `site_port`. Role phải ghi ra các tài nguyên phân biệt theo `site_name`, nếu không mỗi vòng có thể ghi đè kết quả của vòng trước. Đặt `loop_var` riêng còn giúp giảm xung đột với biến `item` mà task bên trong role có thể đang sử dụng.

### 4.2. Lưu ý đặc biệt với `tags` và `apply`

Với dynamic include, `tags` gắn vào task `include_role` **không tự động truyền cho toàn bộ task con**. Để chạy một role động bằng `--tags banner`, có thể viết:

```yaml
- name: Nạp role banner cho lượt chạy có tag banner
  ansible.builtin.include_role:
    name: banner
    apply:
      tags:
        - banner
  tags:
    - always
```

Khi gọi `ansible-playbook -i inventory.ini site.yml --tags banner`, tag `always` cho phép task include được xét đến, còn `apply.tags` gắn tag `banner` cho các task **bên trong** role. Nếu chỉ gắn `tags: banner` lên task include và bỏ `apply`, phần nạp có thể được chọn nhưng các task con không mặc nhiên được gắn tag đó. Có thể thay `apply` bằng cách khai báo tags trực tiếp trong role khi phù hợp.

### 4.3. Chọn file tác vụ khác `main.yml`

Một role có thể chứa `tasks/install.yml`, `tasks/configure.yml` và `tasks/main.yml`. Hai cú pháp sau đều cho phép chọn file tác vụ cụ thể:

```yaml
- name: Import các tác vụ cài đặt
  ansible.builtin.import_role:
    name: webserver
    tasks_from: install

- name: Include các tác vụ cấu hình
  ansible.builtin.include_role:
    name: webserver
    tasks_from: configure
```

Chỉ chạy ví dụ này khi role `webserver` thật sự có hai file tương ứng. Ngoài `tasks_from`, hai module còn hỗ trợ chọn các entry point khác như `defaults_from`, `vars_from` và `handlers_from`. Tính năng này giúp tái sử dụng role nhưng cần giữ các entry point rõ ràng để người vận hành biết bước nào sẽ được thực thi.

## 5. Bảng so sánh và quy tắc chọn cách gọi

| Tiêu chí | `roles:` | `import_role` | `include_role` |
|---|---|---|---|
| Khai báo ở đâu? | Cấp play, mục `roles` | Một task trong `pre_tasks`, `tasks`, `post_tasks` hoặc task của role | Một task trong `pre_tasks`, `tasks`, `post_tasks` hoặc task của role |
| Thời điểm nạp | Tĩnh, khi phân tích playbook | Tĩnh, khi phân tích playbook | Động, khi thực thi đến include |
| Vị trí chạy | Sau `pre_tasks`, trước `tasks` của play | Tại vị trí import trong luồng task | Tại vị trí include trong luồng task |
| `when` đặt ở lời gọi | Áp dụng đến các task của role | Áp dụng đến từng task được import | Kiểm tra lời gọi include |
| `tags` đặt ở lời gọi | Kế thừa xuống task của role | Kế thừa xuống task được import | Chỉ gắn vào include; dùng `apply`/tags trong role để điều khiển task con |
| Lặp toàn bộ role bằng `loop` | Không phải cú pháp task có `loop` | Không hỗ trợ lặp lời gọi import | Hỗ trợ `loop` trên lời gọi include |
| `--list-tasks` | Hiển thị task tĩnh trong role | Hiển thị task tĩnh được import | Thường chỉ hiển thị task include; chưa mở rộng task động |
| Tình huống điển hình | Bộ role cố định cho nhóm máy | Xen role cố định vào quy trình có nhiều bước | Quyết định theo runtime, lặp theo đối tượng |

**Quy tắc thực hành:**

1. Mọi máy trong nhóm phải chạy các role nền tảng theo thứ tự cố định? Dùng `roles:`.
2. Cần chạy một role cố định giữa bước chuẩn bị và bước kiểm tra? Dùng `import_role`.
3. Cần quyết định sau khi có dữ liệu runtime hoặc lặp role theo danh sách site/tenant? Dùng `include_role`.
4. Cần một role dùng role khác như điều kiện tiên quyết cố định? Xem xét **role dependencies** trong `meta/main.yml`.

## 6. Gọi một role từ bên trong role khác

Giả sử role `application` cần đảm bảo role `banner` được áp dụng trước hoặc trong quy trình cấu hình ứng dụng. Có hai cách mang ý nghĩa khác nhau.

**Cách A — Gọi tại vị trí cụ thể trong `tasks/main.yml`:**

```yaml
# roles/application/tasks/main.yml
---
- name: Nạp role banner trong luồng cấu hình ứng dụng
  ansible.builtin.include_role:
    name: banner
  vars:
    banner_message: "Máy chạy application"

- name: Tiếp tục công việc của application
  ansible.builtin.debug:
    msg: "Đang cấu hình ứng dụng"
```

Bạn cũng có thể thay `include_role` bằng `import_role` khi không cần nạp động. Lưu ý không viết một khối `roles:` trong `roles/application/tasks/main.yml`, vì file `tasks/main.yml` phải chứa danh sách task hợp lệ.

**Cách B — Khai báo role tiên quyết trong metadata:**

```yaml
# roles/application/meta/main.yml
---
dependencies:
  - role: banner
    vars:
      banner_message: "Máy chạy application"
```

Khi `application` được dùng theo cơ chế role dependencies, Ansible chạy các role phụ thuộc trước các task của `application`. Đây là cách mô tả **phụ thuộc bắt buộc**, còn `include_role` / `import_role` thể hiện **một bước trong luồng tác vụ**. Không phải mọi quan hệ giữa hai role đều nên đưa thành dependency: nếu việc gọi tùy biến theo điều kiện runtime, để lời gọi trong `tasks` sẽ dễ kiểm soát hơn.

## 7. Phạm vi biến, handlers và những khác biệt ít thấy

### Biến của role có thể xuất hiện ở thời điểm khác nhau

Hãy ưu tiên truyền biến rõ ràng tại lời gọi role và khai báo giá trị mặc định trong `defaults/main.yml`, thay vì dựa vào biến của role khác vô tình xuất hiện ở phạm vi play.

- Với `include_role`, `public: false` là mặc định: biến trong `defaults/` và `vars/` của role không tự động được công bố cho các task theo sau. Đặt `public: true` nếu có nhu cầu rõ ràng để các task **sau include** sử dụng các biến này; biến chỉ xuất hiện khi include đã chạy.
- Với `import_role`, từ `ansible-core` **2.17** có tùy chọn `public` để quyết định công bố biến; thời điểm công bố là **lúc phân tích playbook**. Giá trị mặc định còn phụ thuộc cấu hình `DEFAULT_PRIVATE_ROLE_VARS` / `private_role_vars`.
- Với `roles:`, quy tắc phạm vi biến có khác biệt giữa các phiên bản và cấu hình. Đặc biệt, `vars:` gắn vào một phần tử của `roles:` không còn mặc nhiên rò sang toàn play trong những phiên bản mới như trước `ansible-core` 2.15.

Ví dụ công bố biến có chủ ý sau lời gọi động:

```yaml
- name: Nạp role và công bố defaults/vars sau khi nạp
  ansible.builtin.include_role:
    name: banner
    public: true

- name: Đọc biến mặc định do banner cung cấp
  ansible.builtin.debug:
    var: banner_message
```

`public: true` ở đây không phải công cụ để truyền đầu vào cho role. Để truyền đầu vào, dùng `vars` trên lời gọi như những ví dụ trước. Với dữ liệu bí mật, hãy dùng Ansible Vault hoặc nguồn secrets phù hợp và tránh hiển thị qua `debug` hay `--diff`.

### Handler có thể được định nghĩa trong role, nhưng không gọi role như handler

Một role có thể khai báo handler trong `handlers/main.yml` và các task của role có thể `notify` handler đó. Handler từ `roles:` và `import_role` được đăng ký theo cơ chế nạp tĩnh; handler từ `include_role` chỉ có sẵn sau khi lời gọi động tương ứng đã chạy. Điều này có ý nghĩa nếu các task khác muốn notify một handler của role.

Không đặt `import_role` hoặc `include_role` trực tiếp làm **handler**. Nếu cần một handler dùng logic tái sử dụng, hãy tổ chức handler trong role (hoặc dùng cơ chế task được hỗ trợ) và notify tên handler phù hợp. Tránh dùng trùng tên handler giữa các role, vì tên handler được quản lý trong phạm vi play và có thể gây nhầm lẫn.

## 8. Kiểm tra an toàn trước khi vận hành nhiều máy

Với file `site.yml` và `inventory.ini` ở ví dụ đầu, quy trình kiểm tra tối thiểu là:

```bash
# Xác minh cú pháp tĩnh của playbook
ansible-playbook -i inventory.ini site.yml --syntax-check

# Xem danh sách task mà Ansible biết tại thời điểm phân tích
ansible-playbook -i inventory.ini site.yml --list-tasks

# Dự đoán thay đổi và xem diff trên nhóm web
ansible-playbook -i inventory.ini site.yml --check --diff --limit web

# Khi đã đánh giá kết quả, chạy trên nhóm máy được chọn
ansible-playbook -i inventory.ini site.yml --limit web
```

Ở `--list-tasks`, Ansible có thể liệt kê các task được import tĩnh nhưng **chưa hiển thị nội dung của role được include động**. `--syntax-check` cũng không chứng minh rằng mọi nhánh include động và mọi giá trị runtime đều hợp lệ. `--check` chỉ mô phỏng theo mức hỗ trợ của từng module, nên không thay thế kiểm thử tích hợp. `--diff` có thể đưa nội dung cấu hình nhạy cảm vào đầu ra; không dùng bừa bãi với dữ liệu bí mật.

Khi rollout nhiều máy, cần chọn `hosts`, `--limit` chính xác và có thể dùng `serial: 1` ở cấp play để xử lý từng máy; đảm bảo SSH, quyền `become`, inventory và biến Jinja2 đã đúng. Việc đóng gói thành role giúp các host nhận cùng cấu hình, nhưng **thứ tự và điều kiện gọi role** vẫn quyết định kết quả thực thi.

## 9. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân hay gặp | Cách sửa |
|---|---|---|
| Đặt `roles:` trong `tasks:` và bị lỗi cấu trúc | `roles` là khóa cấp play, không phải action của task | Chuyển `roles:` lên cấp play hoặc thay bằng `import_role`/`include_role` trong task |
| Dùng `loop` trên `import_role` nhưng không lặp như kỳ vọng | Lời gọi import là static | Dùng `include_role` với `loop` và đặt tên biến lặp rõ ràng |
| Chạy `--tags banner` nhưng task trong role động không chạy | Tag gắn trên include không tự động truyền xuống task con | Dùng `apply.tags` cùng tag để lời gọi include được chọn, hoặc khai báo tag tại các task trong role |
| `--list-tasks` không hiển thị các task của role động | `include_role` chưa được mở rộng ở thời điểm phân tích | Phân biệt static/dynamic và xác minh bằng chạy thử có giới hạn |
| Một `when` trên `import_role` tác động khác dự định | Điều kiện được áp dụng cho từng task và có thể được đánh giá lại | Dùng `include_role` để quyết định một lần tại lời gọi, hoặc thiết kế lại điều kiện |
| Biến của role không có sẵn sau `include_role` | Mặc định `public: false` | Truyền dữ liệu qua `vars`, hoặc công bố có chủ ý bằng `public: true` nếu phù hợp |
| `role '...' was not found` | Role chưa cài hoặc đường dẫn tìm role không đúng | Kiểm tra `roles/` cạnh playbook, `roles_path`, tên role hoặc tên collection đầy đủ (`namespace.collection.role`) |
| Role lặp nhiều lần ghi đè cùng một tệp | Mọi lượt gọi dùng chung đích đến | Thiết kế đường dẫn/tên tài nguyên phụ thuộc tham số mỗi lượt gọi |

## 10. Bài tập tự thực hành

1. Tạo role `banner` với `defaults/main.yml` và `tasks/main.yml` như ví dụ. Gọi role qua `roles:` trên nhóm `web`, ghi lại vị trí xuất hiện của task role so với `pre_tasks` và `tasks`.
2. Chuyển lời gọi sang `import_role`, đặt nó giữa hai task `debug`, rồi so sánh `--list-tasks`. Thêm `when: enable_banner | default(false) | bool` để quan sát cách role được chọn.
3. Chuyển sang `include_role`; dùng `when` để bỏ qua lời gọi; tiếp tục thử `--tags banner` với và không có `apply.tags` để hiểu cơ chế kế thừa tag.
4. Nếu có role `site_config` nhận `site_name` và `site_port`, dùng `include_role` với `loop` để tạo cấu hình cho hai site khác nhau mà không ghi đè lẫn nhau.

**Tự kiểm tra:** Nếu role phải chạy sau một bước kiểm tra kết nối và trước một bước xác minh, bạn chọn `roles:`, `import_role` hay `include_role`? Nếu role chạy cố định và cần thấy toàn bộ task trong `--list-tasks`, `import_role` phù hợp. Nếu chỉ quyết định có chạy role khi đến bước đó và dữ liệu runtime có thể thay đổi, `include_role` phù hợp hơn.

## Tài liệu tham khảo chính thức

- [Ansible — Roles: cấu trúc, thứ tự thực thi, dependencies](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_reuse_roles.html)
- [ansible.builtin.import_role — Static role reuse](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/import_role_module.html)
- [ansible.builtin.include_role — Dynamic role reuse](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/include_role_module.html)
- [Ansible — Handlers và thứ tự đăng ký](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_handlers.html)
