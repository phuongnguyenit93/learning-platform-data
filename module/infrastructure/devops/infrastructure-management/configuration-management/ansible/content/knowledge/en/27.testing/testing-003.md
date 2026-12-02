# Viết assert cho điều kiện tiên quyết và kết quả quan trọng trong Ansible

Trong tự động hóa cấu hình hạ tầng, **playbook chạy xong mà không báo lỗi chưa chắc đã tạo được trạng thái mong muốn**. Ví dụ, playbook có thể ghi file đúng cú pháp nhưng vào nhầm máy, dùng sai cổng hoặc tạo file với quyền quá rộng. Nếu chỉ kiểm tra mã thoát của lệnh chạy, những lỗi này có thể bị phát hiện quá muộn.

Module **`ansible.builtin.assert`** cho phép mô tả các điều kiện phải đúng tại một thời điểm trong playbook. Đặt `assert` **trước khi thay đổi** để kiểm tra điều kiện tiên quyết (*preconditions*); đặt `assert` **sau khi thay đổi** để kiểm chứng các kết quả quan trọng (*postconditions*). Khi một điều kiện sai, task thất bại với thông báo có thể tùy chỉnh, giúp dừng quá trình vận hành trước khi phạm vi lỗi lan rộng.

Bài học thuộc chương **Kiểm thử** của module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`. Kiến thức này kết nối những gì bạn đã học về inventory, SSH/WinRM, playbook, module, biến Jinja2, roles, collections và Vault với quy trình **kiểm tra thay đổi trước khi chạy và xác minh trạng thái trên nhiều máy một cách nhất quán**.

> Bài tập chính sử dụng máy Linux họ Debian và file cấu hình minh họa không chứa mật khẩu. Các ví dụ không mặc định một ứng dụng thật đã được cài hoặc một dịch vụ đang chạy; kiểm tra dịch vụ được giới thiệu riêng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Viết `ansible.builtin.assert` với `that`, `fail_msg`, `success_msg` và `quiet`.
- Phân biệt assertion trên **biến đầu vào** với assertion trên **trạng thái quan sát được** sau khi chạy task.
- Kiểm tra biến bắt buộc, kiểu dữ liệu, phạm vi giá trị, thông tin hệ điều hành và cấu trúc inventory.
- Kết hợp `stat`, `register`, `command`, `service_facts` và `uri` để xác minh file, quyền, checksum, trạng thái tiến trình hoặc HTTP.
- Dùng `when`, `until`, `failed_when` đúng mục đích; hiểu giới hạn của `check_mode` và `--diff`.
- Tổ chức preflight, thay đổi và postcondition trong một playbook có thể đọc lại, kiểm tra và chạy lặp.
- Giảm nguy cơ lộ secret trong thông báo assertion và log CI.
- Thiết kế tiêu chí thành công rõ ràng trước khi đưa playbook vào production.

## 2. Vì sao phải viết điều kiện tiên quyết và điều kiện kết quả?

Giả sử bạn có role triển khai ứng dụng với biến `app_listen_port`. Người gọi có thể truyền sai:

~~~yaml
app_listen_port: 70000
~~~

Nếu chỉ đưa giá trị đó vào template, quá trình copy có thể báo thành công nhưng dịch vụ thất bại khi nạp cấu hình. Nên kiểm tra ngay **trước khi ghi file**:

~~~yaml
- name: Kiểm tra cổng nằm trong phạm vi hợp lệ
  ansible.builtin.assert:
    that:
      - app_listen_port is integer
      - app_listen_port >= 1
      - app_listen_port <= 65535
    fail_msg: "app_listen_port phải là số nguyên trong khoảng 1..65535."
~~~

Tương tự, một task `copy` báo `ok` hoặc `changed` không đủ xác nhận rằng file sau cùng có quyền `0644` và đúng nội dung. Sau khi copy, dùng `stat` đọc file thật rồi `assert`:

~~~yaml
- name: Đọc metadata của file đã triển khai
  ansible.builtin.stat:
    path: /etc/example-assert/app.conf
    checksum_algorithm: sha256
  register: deployed_file

- name: Kiểm tra file tồn tại và quyền đúng
  ansible.builtin.assert:
    that:
      - deployed_file.stat.isreg | default(false)
      - (deployed_file.stat.mode | default('')) == '0644'
    fail_msg: "File ứng dụng thiếu, sai loại hoặc sai quyền."
~~~

Hai assertion này xử lý **hai thời điểm khác nhau**:

| Loại kiểm tra | Thời điểm | Ví dụ câu hỏi | Giá trị mang lại |
|---|---|---|---|
| **Precondition** | Trước tác vụ thay đổi | Cổng có hợp lệ? Đang ở đúng OS? Đủ biến bắt buộc? | Chặn thao tác sai đầu vào hoặc sai đích |
| **Postcondition** | Sau tác vụ thay đổi | File đã tồn tại? Mode đúng? Service có chạy? | Xác nhận kết quả thực tế, không chỉ dựa vào trạng thái `changed` |
| **Invariant** | Trước và/hoặc sau khi thay đổi | Management IP không đổi? Thư mục bí mật vẫn thuộc root? | Giữ điều kiện luôn phải đúng trong quá trình vận hành |
| **Readiness/health** | Sau khi khởi động, có thể cần đợi | Endpoint đã trả HTTP 200? Port đã mở? | Chờ hệ thống thật sự sẵn sàng rồi mới chuyển bước |

### Vị trí của `assert` trong luồng tự động hóa

~~~mermaid
flowchart TD
    A["Input từ inventory, vars, CI"] --> B["Preflight: assert điều kiện tiên quyết"]
    B --> C{"Tất cả điều kiện đúng?"}
    C -- Không --> X["Fail sớm, báo lỗi có hành động khắc phục"]
    C -- Có --> D["Tasks: thay đổi trạng thái hạ tầng"]
    D --> E["Thu thập kết quả: stat, facts, uri, command"]
    E --> F["Postcondition: assert kết quả quan trọng"]
    F --> G{"Đạt kỳ vọng?"}
    G -- Không --> H["Dừng rollout, điều tra hoặc rollback có kiểm soát"]
    G -- Có --> I["Cho phép host/batch tiếp theo"]
~~~

Một assertion tốt phải **cụ thể, có thể quan sát và liên quan trực tiếp đến mức độ thành công của lần chạy**. Ví dụ “file phải tồn tại và checksum khớp” tốt hơn “playbook không có lỗi”; nhưng “dịch vụ hoạt động tốt ở production” là yêu cầu quá rộng nếu không định nghĩa một phép đo thực tế.

## 3. Cú pháp `ansible.builtin.assert`

Module `ansible.builtin.assert` nằm trong `ansible-core` và có thể dùng với nhiều hệ điều hành, bao gồm Windows. Đây là module kiểm tra biểu thức; bản thân assertion không ghi cấu hình vào máy đích.

~~~yaml
- name: Kiểm tra các điều kiện đầu vào
  ansible.builtin.assert:
    that:
      - app_environment in ['dev', 'staging', 'production']
      - app_replicas is integer
      - app_replicas > 0
    fail_msg: "Môi trường hoặc số replicas không hợp lệ."
    success_msg: "Các điều kiện đầu vào đạt yêu cầu."
    quiet: true
~~~

| Tham số | Ý nghĩa | Ghi chú |
|---|---|---|
| `that` | Một biểu thức hoặc danh sách biểu thức bắt buộc phải đúng | **Bắt buộc**; cú pháp giống điều kiện `when` |
| `fail_msg` | Thông báo hiển thị khi assertion thất bại | Nên chỉ rõ nguyên nhân/hướng xử lý mà không lộ secret |
| `success_msg` | Thông báo tùy chọn khi các điều kiện đúng | Hữu ích cho log CI rõ ràng |
| `quiet` | Giảm phần thông tin thành công được in ra | Không phải cơ chế che giấu secret |
| `msg` | Alias cũ của `fail_msg` | Ưu tiên `fail_msg` trong playbook mới |

Sử dụng **FQCN `ansible.builtin.assert`** để tránh xung đột tên module khi dự án có nhiều collections.

### Quy tắc kết hợp nhiều điều kiện

Danh sách bên trong `that` được hiểu theo logic **AND**: phải **tất cả** đúng.

~~~yaml
- name: Yêu cầu cả hostname và port hợp lệ
  ansible.builtin.assert:
    that:
      - app_hostname is string
      - app_hostname | length > 0
      - app_port >= 1
      - app_port <= 65535
~~~

Nếu yêu cầu logic **OR**, viết trong cùng một biểu thức:

~~~yaml
- name: Chỉ chấp nhận hai miền triển khai
  ansible.builtin.assert:
    that:
      - deployment_zone == 'zone-a' or deployment_zone == 'zone-b'
~~~

Hoặc kiểm tra membership:

~~~yaml
- name: Chỉ chấp nhận hai miền triển khai
  ansible.builtin.assert:
    that:
      - deployment_zone in ['zone-a', 'zone-b']
~~~

Trong biểu thức `that`, **không bọc tên biến bằng `{{ ... }}`**. Biểu thức đã được Ansible đánh giá theo ngữ cảnh Jinja2 giống `when`; lồng templating dễ tạo cảnh báo hoặc lỗi.

~~~yaml
# ĐÚNG
that:
  - app_port >= 1

# KHÔNG NÊN
that:
  - "{{ app_port >= 1 }}"
~~~

Với biểu thức phức tạp chứa dấu hai chấm hoặc ký tự YAML đặc biệt, hãy đặt toàn bộ biểu thức trong dấu nháy hoặc dùng scalar `>-`. Ví dụ:

~~~yaml
- name: Thông báo lỗi không được chứa chuỗi không mong muốn
  ansible.builtin.assert:
    that:
      - "'ERROR:' not in operation_result.stdout"
~~~

## 4. Kiểm tra biến bắt buộc, kiểu và phạm vi

### 4.1. Kiểm tra biến có được định nghĩa

Đầu vào `app_api_url` là bắt buộc, không nên tự đoán domain production:

~~~yaml
- name: Yêu cầu địa chỉ API đã được khai báo
  ansible.builtin.assert:
    that:
      - app_api_url is defined
    fail_msg: "Thiếu biến bắt buộc app_api_url trong inventory hoặc play vars."

- name: Kiểm tra nội dung địa chỉ API
  ansible.builtin.assert:
    that:
      - app_api_url is string
      - app_api_url | length > 8
      - app_api_url is match('^https://')
    fail_msg: "app_api_url phải là URL HTTPS không rỗng."
~~~

Tách kiểm tra `is defined` trước giúp task sau không đọc biến chưa tồn tại. Một giá trị được định nghĩa nhưng `''` hoặc `null` vẫn có thể không hợp lệ; `is defined` **không thay thế** xác thực nội dung.

### 4.2. Kiểm tra kiểu thật của biến

~~~yaml
- name: Kiểm tra kiểu tham số
  ansible.builtin.assert:
    that:
      - app_listen_port is integer
      - app_enabled is boolean
      - app_allowed_hosts is sequence
    fail_msg: "Kiểu tham số app_listen_port/app_enabled/app_allowed_hosts không đúng."
~~~

Lưu ý `sequence` cũng có thể chấp nhận chuỗi trong Jinja2; nếu biến **bắt buộc là list**, hãy kiểm tra đúng loại, ví dụ:

~~~yaml
- name: Bắt buộc allowed_hosts là list
  ansible.builtin.assert:
    that:
      - app_allowed_hosts is sequence
      - app_allowed_hosts is not string
      - app_allowed_hosts is not mapping
~~~

Các kiểu thường dùng:

| Kiểu mong muốn | Giá trị YAML nên cung cấp | Kiểm tra gợi ý |
|---|---|---|
| Số nguyên | `app_listen_port: 8080` | `app_listen_port is integer` |
| Boolean | `app_enabled: true` | `app_enabled is boolean` |
| Chuỗi | `app_name: "inventory-api"` | `app_name is string` |
| Danh sách | `app_allowed_hosts: ["a", "b"]` | `is sequence` cùng `is not string` và `is not mapping` |
| Dictionary | `app_metadata: {owner: platform}` | `app_metadata is mapping` |

Khi chạy:

~~~bash
ansible-playbook -i inventory.ini deploy.yml -e 'app_listen_port=8080'
~~~

cú pháp extra vars `key=value` thường tạo giá trị **chuỗi**. Assertion `app_listen_port is integer` vì vậy có thể thất bại. Nếu cần giữ kiểu số/boolean/list, dùng file YAML:

~~~yaml
# site-vars.yml
---
app_listen_port: 8080
app_enabled: true
app_allowed_hosts:
  - app1.example.internal
~~~

~~~bash
ansible-playbook -i inventory.ini deploy.yml -e @site-vars.yml
~~~

Tránh “chữa lỗi” bằng cách ép `| int` mọi biến rồi bỏ qua kiểu gốc: chuỗi sai như `"abc"` có thể chuyển thành giá trị mặc định của filter, che lỗi đầu vào. Nếu quyết định cho phép chuỗi số, hãy **quy định rõ** schema, kiểm tra có phải chuỗi số trước khi chuyển đổi.

### 4.3. Xác nhận đúng môi trường và đúng nhóm host

~~~yaml
- name: Không chạy cấu hình production trên môi trường khác
  ansible.builtin.assert:
    that:
      - deploy_environment in ['staging', 'production']
      - inventory_hostname in groups['app_servers']
    fail_msg: "Host hoặc môi trường không khớp phạm vi được duyệt."
~~~

Ví dụ trên giả định inventory định nghĩa nhóm `app_servers` và biến `deploy_environment`. Nếu play đã chạy với `hosts: app_servers`, điều kiện membership có thể dư về mặt logic, nhưng trong nhiều playbook nhiều nhóm nó là lớp kiểm tra dễ hiểu. Không dùng một giá trị biến tự khai báo trong chính playbook làm bằng chứng duy nhất rằng “đây đúng là production”; cần đối chiếu inventory, CI target, host identity và quyền triển khai.

## 5. Kiểm tra điều kiện tiên quyết từ facts và hệ thống tệp

Một số task cần thông tin thực tế trên host, không thể chỉ dùng biến trong Git. Ví dụ template cho Debian không nên chạy trên máy Windows hoặc FreeBSD.

~~~yaml
- name: Bảo đảm OS thuộc họ Debian
  ansible.builtin.assert:
    that:
      - ansible_facts['os_family'] == 'Debian'
    fail_msg: "Playbook này chỉ hỗ trợ máy Linux họ Debian."
~~~

**Điều kiện:** playbook phải bật `gather_facts: true` hoặc đã thu thập facts bằng `ansible.builtin.setup`. Nếu `gather_facts: false` và chưa có facts từ nguồn phù hợp, phép kiểm tra có thể lỗi do thiếu dữ liệu.

Với tài nguyên đã có trên máy, dùng `stat`:

~~~yaml
- name: Đọc thông tin thư mục cấu hình
  ansible.builtin.stat:
    path: /etc/example-assert
    follow: false
  register: pre_config_directory

- name: Từ chối nếu đường dẫn bị chiếm bởi file hoặc symlink
  ansible.builtin.assert:
    that:
      - >
        not pre_config_directory.stat.exists or
        (pre_config_directory.stat.isdir | default(false))
    fail_msg: "/etc/example-assert đã tồn tại nhưng không phải thư mục thật."
~~~

Khi một key trong `stat` không tồn tại (ví dụ chưa có file), sử dụng `| default(false)` hoặc kiểm tra `is defined`. `stat` của POSIX và `ansible.windows.win_stat` là hai module khác nhau; ví dụ Linux không áp dụng nguyên xi cho Windows.

### Cần kiểm tra khả năng truy cập dịch vụ?

Lệnh kiểm tra local cho Linux có thể dùng:

~~~yaml
- name: Kiểm tra port dịch vụ đã mở trước khi làm việc phụ thuộc
  ansible.builtin.wait_for:
    host: 127.0.0.1
    port: 5432
    timeout: 5
    state: started
  changed_when: false
~~~

Chỉ dùng khi đúng kiến trúc: chờ port 5432 local có ý nghĩa nếu dịch vụ thực sự chạy trên managed host. `wait_for` đã thực hiện chờ/kiểm tra điều kiện; không nhất thiết cần thêm `assert` nữa. Nếu bước kiểm tra trả về dữ liệu cần đánh giá (ví dụ số bản ghi, trạng thái HTTP), đó mới là lúc `assert` bổ sung giá trị.

## 6. Ví dụ hoàn chỉnh: kiểm tra trước và sau khi triển khai file cấu hình

Ta triển khai một tệp **không chứa secret** để minh họa cách xây dựng postcondition có thể đo được. Mục tiêu:

- Chỉ chạy trên Linux họ Debian.
- Cổng cấu hình phải là số nguyên trong khoảng 1..65535.
- `/etc/example-assert` được tạo thành thư mục thật.
- `/etc/example-assert/app.conf` có nội dung đúng, chủ sở hữu root và quyền `0644`.
- Nếu một host không đáp ứng điều kiện, dừng việc mở rộng sang host tiếp theo.

Giả sử inventory:

~~~ini
[app_servers]
app01 ansible_host=192.0.2.21
app02 ansible_host=192.0.2.22
~~~

Các IP `192.0.2.0/24` chỉ dành cho tài liệu; thay bằng máy lab được cấp quyền. Control node cần SSH, sudo/become và Python trên managed node. Ví dụ không cài hay khởi động ứng dụng thật.

### Tệp `deploy.yml`

~~~yaml
---
- name: Triển khai file cấu hình và xác minh kết quả
  hosts: app_servers
  gather_facts: true
  become: true
  serial: 1
  any_errors_fatal: true

  vars:
    app_listen_port: 8080
    app_config_directory: /etc/example-assert
    app_config_path: "{{ app_config_directory }}/app.conf"
    app_config_text: "listen_port={{ app_listen_port }}\n"

  pre_tasks:
    - name: Kiểm tra loại máy và cổng trước khi thay đổi
      ansible.builtin.assert:
        that:
          - ansible_facts['os_family'] == 'Debian'
          - app_listen_port is integer
          - app_listen_port >= 1
          - app_listen_port <= 65535
        fail_msg: "Chỉ hỗ trợ Debian với app_listen_port nguyên 1..65535."
        quiet: true

    - name: Kiểm tra đối tượng tại đường dẫn cấu hình
      ansible.builtin.stat:
        path: "{{ app_config_directory }}"
        follow: false
      register: config_directory_before

    - name: Ngăn ghi đè lên một file hoặc symlink không mong muốn
      ansible.builtin.assert:
        that:
          - >
            not config_directory_before.stat.exists or
            (config_directory_before.stat.isdir | default(false))
        fail_msg: "Đường dẫn cấu hình tồn tại nhưng không phải thư mục."

  tasks:
    - name: Bảo đảm thư mục cấu hình tồn tại
      ansible.builtin.file:
        path: "{{ app_config_directory }}"
        state: directory
        owner: root
        group: root
        mode: "0755"

    - name: Triển khai file cấu hình
      ansible.builtin.copy:
        content: "{{ app_config_text }}"
        dest: "{{ app_config_path }}"
        owner: root
        group: root
        mode: "0644"
      register: copy_result

    - name: Đọc file thực tế sau triển khai
      ansible.builtin.stat:
        path: "{{ app_config_path }}"
        follow: false
        checksum_algorithm: sha256
      register: config_after
      when: not ansible_check_mode

    - name: Xác nhận file đã được tạo
      ansible.builtin.assert:
        that:
          - config_after.stat.exists | default(false)
          - config_after.stat.isreg | default(false)
        fail_msg: "File app.conf không tồn tại hoặc sai loại."
      when: not ansible_check_mode

    - name: Xác nhận owner, quyền và checksum
      ansible.builtin.assert:
        that:
          - (config_after.stat.pw_name | default('')) == 'root'
          - (config_after.stat.gr_name | default('')) == 'root'
          - (config_after.stat.mode | default('')) == '0644'
          - (config_after.stat.checksum | default('')) == (app_config_text | hash('sha256'))
        fail_msg: "File app.conf không đúng nội dung, owner hoặc mode."
        success_msg: "File app.conf khớp toàn bộ postcondition."
        quiet: true
      when: not ansible_check_mode

    - name: Ghi nhận trạng thái mà không in toàn bộ nội dung file
      ansible.builtin.debug:
        msg: "Host {{ inventory_hostname }}: copy changed={{ copy_result.changed }}"
~~~

### Phân tích playbook

1. `gather_facts: true` cung cấp `ansible_facts['os_family']` để preflight chỉ chạy trên Debian và các bản phân phối tương thích.
2. `app_listen_port is integer` giữ yêu cầu về kiểu dữ liệu; khoảng `1..65535` chặn giá trị không hợp lệ.
3. `stat follow: false` kiểm tra đường dẫn cấu hình từ trước; playbook không cho vô tình sử dụng một symlink hoặc file thay vì thư mục.
4. `file` tạo thư mục với mode `0755`, `copy` ghi tệp rõ nội dung và đặt `0644`. Mode được đặt trong dấu nháy để YAML không diễn giải sai số bát phân.
5. `register: copy_result` ghi kết quả module. Giá trị `copy_result.changed` giúp quan sát idempotence nhưng **không được dùng làm bằng chứng duy nhất** rằng file đã đúng.
6. `stat checksum_algorithm: sha256` đọc file đã triển khai và lấy checksum trên managed node.
7. Assertion postcondition đối chiếu owner/group/mode và SHA-256 của **nội dung đầu vào**. Đây là xác minh sau thao tác, mạnh hơn chỉ đọc cờ `changed`.
8. `serial: 1` chạy từng host; `any_errors_fatal: true` dừng rollout khi một host có lỗi nghiêm trọng để tránh tiếp tục với các host sau.
9. Các task **postcondition được bỏ qua trong check mode** vì check mode không bảo đảm file đã được tạo hoặc nội dung sau thay đổi đã xuất hiện thật.

**Lưu ý:** Biến `app_config_text` được dùng cả khi copy và khi tính hash, nên phép kiểm tra bảo đảm nội dung file đúng với input đã render. Nếu cần chứng minh **input đã được phê duyệt** hoặc artifact không bị sửa trong pipeline, phải so sánh thêm checksum/hash với nguồn build đã được tin cậy, chứ không chỉ cùng một biến trong playbook.

### Chạy thử

~~~bash
# 1. Phân tích cú pháp
ansible-playbook -i inventory.ini deploy.yml --syntax-check

# 2. Mô phỏng thay đổi trên một máy
ansible-playbook -i inventory.ini deploy.yml --check --diff --limit app01

# 3. Áp dụng trên máy lab phù hợp
ansible-playbook -i inventory.ini deploy.yml --limit app01

# 4. Sau khi kiểm tra đạt, áp dụng cho nhóm
ansible-playbook -i inventory.ini deploy.yml
~~~

Các lệnh trên minh họa quy trình; `--check` có thể báo thiếu file do chưa thực sự tạo thư mục đích, nên các assertion kết quả thực tế được bỏ qua trong chế độ mô phỏng. Không cho rằng bước `--check --diff` đã chứng minh postcondition cuối cùng.

### Dự đoán các kết quả

| Tình huống | Precondition | Copy/file | Postcondition |
|---|---|---|---|
| Cổng `8080` kiểu số, Debian, lần đầu | Đạt | Tạo dir và file | Tồn tại, owner/mode/hash đúng |
| Chạy lại cùng input | Đạt | Thông thường `ok`, không thay đổi | Vẫn đúng |
| Cổng `70000` | **Thất bại** | Không được chạy | Không chạy |
| `app_listen_port: "8080"` là chuỗi | **Thất bại do kiểu** | Không được chạy | Không chạy |
| `/etc/example-assert` đang là file | **Thất bại preflight** | Không ghi đè | Không chạy |
| Có công cụ/tiến trình khác sửa file sau `copy` | Có thể đạt | Task chạy | Có thể phát hiện sai owner/mode/hash |
| Chỉ chạy `--check` khi file chưa tồn tại | Đạt input | Dự báo thay đổi | **Bỏ qua** xác minh trạng thái sau |

Các assertion không thể bảo đảm không có quá trình khác chỉnh file **sau** thời điểm `stat` chạy. Nếu cần bảo đảm liên tục, phải bổ sung giám sát drift hoặc hệ thống giám sát cấu hình và định kỳ đối chiếu lại.

## 7. Xác minh dịch vụ thay vì chỉ xác minh file

Một file đúng checksum chưa chứng minh ứng dụng nạp cấu hình thành công. Với một dịch vụ thực, có thể bổ sung các phép đo:

| Kết quả cần đạt | Nguồn dữ liệu nên đọc | Phép kiểm tra |
|---|---|---|
| Service đã tồn tại trong service manager | `ansible.builtin.service_facts` | Service key có mặt trong dictionary |
| Service đang chạy | `service_facts`, `systemctl is-active` | `state == 'running'` hoặc lệnh tương ứng |
| TCP port đã mở | `ansible.builtin.wait_for` | Port lắng nghe trong thời hạn |
| HTTP health đã sẵn sàng | `ansible.builtin.uri` + `until` | Status 200 và nội dung/field mong muốn |
| Config của daemon hợp lệ | Lệnh validate như `nginx -t` | Return code 0 |
| API trả đúng phiên bản | `uri` + `register` | `json.version == expected_version` |

### Ví dụ: service facts

~~~yaml
- name: Thu thập thông tin các service
  ansible.builtin.service_facts:

- name: Kiểm tra Nginx đang hoạt động trên systemd
  ansible.builtin.assert:
    that:
      - "'nginx.service' in ansible_facts.services"
      - ansible_facts.services['nginx.service'].state == 'running'
    fail_msg: "Nginx chưa ở trạng thái running."
~~~

Ví dụ này dành cho máy Linux dùng **systemd**, khi service thực sự mang tên `nginx.service`. Tên service và trường trả về khác nhau trên các hệ thống khác, nên phải kiểm tra dữ liệu thực tế. Tránh dùng trực tiếp `ansible_facts.services['nginx.service']` khi chưa xác nhận khóa có mặt; có thể tách thành hai task nếu muốn lỗi rõ hơn.

### Ví dụ: HTTP healthcheck có chờ

Giả định ứng dụng đã chạy trên managed node và expose endpoint `/health` tại cổng 8080:

~~~yaml
- name: Chờ ứng dụng phục vụ HTTP thành công
  ansible.builtin.uri:
    url: http://127.0.0.1:8080/health
    method: GET
    status_code: 200
    return_content: false
  register: health_result
  until: (health_result.status | default(0)) == 200
  retries: 5
  delay: 3
  changed_when: false
  when: not ansible_check_mode

- name: Xác nhận healthcheck cuối cùng đạt
  ansible.builtin.assert:
    that:
      - health_result.status == 200
    fail_msg: "HTTP healthcheck chưa đạt mã 200."
  when: not ansible_check_mode
~~~

`until` kết hợp `retries`/`delay` sẽ thử nhiều lần trước khi thất bại; `assert` cuối cùng mô tả rõ tiêu chí. Chỉ đưa `until` vào những phép đo có thể **chuyển từ chưa sẵn sàng sang sẵn sàng theo thời gian**. Một giá trị sai kiểu hoặc cổng ngoài phạm vi là lỗi đầu vào, không nên retry.

Địa chỉ `127.0.0.1` được gọi **từ chính managed node**, không từ load balancer hoặc người dùng cuối. Muốn đo từ control node, dùng `delegate_to: localhost` (khi endpoint có thể truy cập từ control node); muốn đo từ bên ngoài cụm, nên có phép kiểm tra riêng.

### Ví dụ: kiểm tra lệnh có lỗi nhưng muốn fail_msg rõ ràng

~~~yaml
- name: Chạy kiểm tra cú pháp Nginx
  ansible.builtin.command: /usr/sbin/nginx -t
  register: nginx_config_test
  changed_when: false
  failed_when: false
  when: not ansible_check_mode

- name: Nêu lỗi kiểm tra cấu hình qua assertion
  ansible.builtin.assert:
    that:
      - (nginx_config_test.rc | default(127)) == 0
    fail_msg: "Lệnh nginx -t không thành công; xem log bảo mật để chẩn đoán."
  when: not ansible_check_mode
~~~

Cách dùng `failed_when: false` ở trên là **có chủ đích**: giữ kết quả lệnh để bước `assert` quyết định failure với thông báo phù hợp. Nếu không có assertion theo sau, việc đặt `failed_when: false` có thể vô tình bỏ qua lỗi thật. Không in `stderr` của chương trình nếu có thể chứa credential hoặc cấu hình nhạy cảm.

## 8. `assert`, `fail`, `when`, `failed_when` và `until` khác nhau thế nào?

| Cơ chế | Mục đích | Ví dụ phù hợp |
|---|---|---|
| `ansible.builtin.assert` | Bắt buộc biểu thức phải đúng, nếu sai thì task thất bại | `port in range`, file `0644`, checksum đúng |
| `ansible.builtin.fail` | Cố ý dừng task với thông báo | Bắt một nhánh nghiệp vụ không được phép |
| `when` | Chỉ thực hiện task khi điều kiện đúng | Chỉ chạy postcondition khi không ở check mode |
| `failed_when` | Định nghĩa khi nào kết quả **một task** bị coi là thất bại | CLI trả mã 1 nhưng có ý nghĩa nghiệp vụ tùy chọn |
| `changed_when` | Định nghĩa khi nào task được coi là đã thay đổi | Task kiểm tra bằng command phải luôn `changed: false` |
| `until` + `retries`/`delay` | Thực hiện lại task cho đến khi điều kiện đạt | Chờ dịch vụ trả HTTP 200 |
| `wait_for` | Chờ một điều kiện như port/file/trạng thái kết nối | Chờ port TCP mở |
| `block`/`rescue` | Xử lý luồng khi có task thất bại | Ghi log, cô lập host hoặc rollback khi còn quyền/kênh kết nối |

Ví dụ `fail` thay cho `assert` khi muốn báo lỗi ở một nhánh:

~~~yaml
- name: Từ chối chạy ngoài thời gian cho phép
  ansible.builtin.fail:
    msg: "Change window chưa được phê duyệt."
  when: not change_window_approved | default(false) | bool
~~~

Ví dụ kiểm tra đầu ra của lệnh ngay tại chính task:

~~~yaml
- name: Chạy kiểm tra bằng chương trình đã cài
  ansible.builtin.command: /usr/local/bin/appctl validate
  register: validation_result
  changed_when: false
  failed_when: >
    (validation_result.rc != 0) or
    ('INVALID' in (validation_result.stdout | default('')))
~~~

**Quy tắc dễ nhầm:** Danh sách nhiều biểu thức trong `failed_when` cũng có logic **AND**. Nếu muốn fail khi **bất kỳ** biểu thức nào sai, dùng một biểu thức kết hợp `or` (như trên). Ngược lại, danh sách `that` của `assert` đòi hỏi **tất cả** điều kiện đúng.

Khi `block` có task assert thất bại, task trong `rescue` có thể được kích hoạt. Tuy nhiên, rescue không mặc nhiên trả hệ thống về trạng thái cũ; nếu cấu hình network device đã cắt SSH hoặc database migration không thể đảo, rescue cũng có thể không khôi phục được. Thiết kế rollback phải độc lập với khả năng “chạy thêm lệnh” khi hệ thống đã mất kết nối.

## 9. Cách dùng trong role: kiểm tra hợp đồng đầu vào

Một role có thể đặt kiểm tra đầu vào trong `tasks/main.yml` hoặc được gọi qua `pre_tasks` trước khi role thực thi. Để chia sẻ role cho nhiều team, còn nên mô tả tham số ở `meta/argument_specs.yml` (Ansible hỗ trợ kiểm tra argument spec cho role).

Ví dụ role `nginx_site` có default:

~~~yaml
# roles/nginx_site/defaults/main.yml
---
nginx_site_port: 8080
nginx_site_document_root: /srv/nginx-site
~~~

Đặc tả đầu vào:

~~~yaml
# roles/nginx_site/meta/argument_specs.yml
---
argument_specs:
  main:
    short_description: Cấu hình website Nginx
    options:
      nginx_site_port:
        type: int
        required: false
        default: 8080
        description: Cổng lắng nghe HTTP.
      nginx_site_document_root:
        type: str
        required: false
        default: /srv/nginx-site
        description: Thư mục phục vụ website.
~~~

Bổ sung assertion trong `tasks/main.yml` khi có **quy tắc nghiệp vụ** ngoài type:

~~~yaml
- name: Chặn cổng không hợp lệ theo chính sách role
  ansible.builtin.assert:
    that:
      - (nginx_site_port | int) >= 1024
      - (nginx_site_port | int) <= 65535
    fail_msg: "Role này chỉ cho phép cổng ứng dụng 1024..65535."
~~~

Ở đây `| int` minh họa cách role có thể chấp nhận giá trị được chuyển đổi từ input; nếu cần chính xác kiểu nguyên gốc, thêm assertion `nginx_site_port is integer`. Phần `argument_specs.yml` giúp mô tả/kiểm tra loại đầu vào, còn `assert` thể hiện chính sách hoặc điều kiện liên quan nhiều biến và trạng thái thực tế.

**Không nhầm `default` trong argument spec với nguồn giá trị mặc định thực tế của role**: đặt default sử dụng khi chạy trong `defaults/main.yml` và giữ tài liệu/argument spec đồng bộ.

## 10. Kiểm tra nhiều host: thất bại một máy có dừng cả đợt không?

Theo hành vi mặc định, task lỗi trên một host sẽ dừng các task tiếp theo **trên host đó**, nhưng Ansible có thể tiếp tục các host khác. Với cấu hình nhiều máy, điều này đôi khi phù hợp; với rolling deployment, lỗi ở canary nên khiến các host tiếp theo không được triển khai.

~~~yaml
- name: Chạy kiểm tra lần lượt trên các máy
  hosts: app_servers
  serial: 1
  any_errors_fatal: true
  tasks:
    - name: Kiểm tra host có đáp ứng yêu cầu
      ansible.builtin.assert:
        that:
          - app_host_ready | default(false) | bool
        fail_msg: "Host chưa đáp ứng preflight."
~~~

- `serial: 1`: chia thành batch một host, giúp quan sát từng máy.
- `any_errors_fatal: true`: yêu cầu dừng những host/batch còn lại khi có thất bại không được xử lý.
- `--limit app01`: lựa chọn một host cụ thể để kiểm thử canary.
- `ignore_errors: true`: thường **không nên** gắn vào assertion quan trọng, vì có thể làm mất ý nghĩa gate.
- `run_once: true`: chỉ chạy trên một host trong batch; với `serial` nó có thể chạy **mỗi batch**, không phải chỉ một lần trong toàn bộ play.

Khi assertion phụ thuộc biến theo host như `inventory_hostname` hay `ansible_facts`, hãy chạy kiểm tra **trên từng host**. Dùng `run_once` cho kiểu kiểm tra này có thể khiến các host còn lại không được xác nhận.

Một số lỗi như host `UNREACHABLE` xảy ra **trước khi assertion có dữ liệu để đánh giá**. Vì vậy vẫn cần kiểm tra kết nối, quyền và nguồn facts, đồng thời không coi assertion là thay thế cho giám sát hạ tầng.

## 11. `assert` trong check mode và diff mode

Cần tách ba mục đích:

| Công cụ/chế độ | Cho biết điều gì? | Không cho biết điều gì? |
|---|---|---|
| `--syntax-check` | Playbook phân tích được về mặt cú pháp và cấu trúc ở mức công cụ hỗ trợ | Không chứng minh điều kiện chạy trên host thật |
| `--check` | Mô phỏng tác động của module **có hỗ trợ check mode** | Không bảo đảm toàn bộ chuỗi task tạo được trạng thái sau cùng |
| `--diff` | Nội dung before/after của module **có hỗ trợ diff** | Không tự kiểm tra mọi invariant hoặc health |
| `ansible.builtin.assert` | Một biểu thức đúng hay sai với dữ liệu hiện có lúc đánh giá | Không tự tạo dữ liệu, không tự thu thập trạng thái tương lai |
| Postcondition từ `stat`/`uri` | Đọc một phần trạng thái thật tại thời điểm thực thi | Không bảo đảm trạng thái đó không thay đổi về sau |

`ansible.builtin.assert` hỗ trợ check mode và bản thân không sửa managed node. Nếu nó kiểm tra biến đầu vào, có thể chạy ngay trong `--check`. Nhưng nếu nó đọc **file mà task `copy` trước đó mới dự định tạo**, trong check mode file có thể **chưa tồn tại**. Assertion đó sẽ báo sai dù chạy thật có thể thành công.

Một cách tách rõ:

~~~yaml
# Luôn chạy: dùng biến đầu vào
- name: Kiểm tra thông số trước khi chạy
  ansible.builtin.assert:
    that:
      - app_listen_port is integer
      - app_listen_port >= 1
      - app_listen_port <= 65535

# Chỉ sau khi đã áp dụng thay đổi thật
- name: Kiểm tra trạng thái file cuối cùng
  ansible.builtin.assert:
    that:
      - post_file.stat.isreg | default(false)
  when: not ansible_check_mode
~~~

Task postcondition trên giả định `post_file` được tạo bởi `stat` sau khi apply và cũng được skip trong check mode.

**Đừng đặt `check_mode: false` cho tất cả task chỉ để buộc chúng chạy trong lần xem trước.** Điều này có thể khiến lệnh thật được thực thi ngay cả khi người vận hành nghĩ đang mô phỏng. Nếu cần phép đo chỉ đọc trong check mode, hãy xác định module/command thực sự chỉ đọc và có lý do rõ ràng cho lựa chọn đó.

### Bài kiểm tra idempotence

Sau khi triển khai lần đầu, chạy lại cùng playbook và kỳ vọng các task quản lý trạng thái đã ổn định trả `ok` thay vì `changed`. Assertion có thể xác nhận postcondition ở **cả hai lần chạy**, nhưng **không tự chứng minh idempotence**; cần xem recap, thay đổi file/module và trạng thái diff thực tế.

## 12. Viết thông báo assertion dễ chẩn đoán nhưng không lộ secret

Thông báo tốt nên nêu **điều kiện, phạm vi và bước cần kiểm tra**:

~~~yaml
- name: Kiểm tra dung lượng trống tối thiểu
  ansible.builtin.assert:
    that:
      - available_mb >= min_required_mb
    fail_msg: >-
      Host {{ inventory_hostname }} thiếu dung lượng trống cho bước triển khai;
      yêu cầu ít nhất {{ min_required_mb }} MB.
~~~

Ví dụ giả định `available_mb` đã được đọc từ một nguồn đáng tin cậy. Không chỉ viết `"Something went wrong"` vì người vận hành sẽ không biết phải kiểm tra gì.

**Không chèn plaintext mật khẩu, token hoặc private key vào `fail_msg`/`success_msg`.** Khi assertion đụng dữ liệu bí mật, hãy cân nhắc `no_log: true`:

~~~yaml
- name: Chỉ kiểm tra secret có được cấp hay chưa
  ansible.builtin.assert:
    that:
      - app_api_token is defined
    fail_msg: "Thiếu credential ứng dụng từ secret manager/Vault."
  no_log: true
~~~

Thậm chí khi `no_log` được đặt, secret vẫn có thể tồn tại trong bộ nhớ Ansible hoặc được module khác tiêu thụ. `quiet: true` **không phải cơ chế bảo mật**: nó chỉ giảm mức chi tiết kết quả thành công; phần output của callback, logs từ script hoặc công cụ khác vẫn cần kiểm soát.

Với dữ liệu nhạy cảm, nên xác nhận nguồn secret được cấp thay vì in ra để “kiểm tra có đúng chưa”. Nếu cần so sánh credential với một dịch vụ, dùng API/healthcheck trả **trạng thái xác thực** thay vì echo credential.

## 13. Một số lỗi assertion thường gặp

| Hiện tượng | Nguyên nhân | Cách sửa |
|---|---|---|
| `'variable' is undefined` | Dùng biến trước khi khai báo hoặc facts chưa được thu thập | Kiểm tra `is defined`, nạp vars hoặc dùng `gather_facts: true` |
| Assertion đúng khi copy nhưng file vẫn sai | Kiểm tra `copy_result.changed` thay cho trạng thái thật | Dùng `stat`/checksum/owner/mode và postcondition |
| `that` có `{{ ... }}` và warning | Viết lại templating của biểu thức điều kiện | Dùng `that: - port >= 1` |
| Cổng `8080` bị coi là sai kiểu | Nhập qua `-e port=8080` nên thành chuỗi | Dùng `-e @vars.yml` hoặc schema chuyển kiểu có kiểm soát |
| Check mode thất bại do file chưa tồn tại | Postcondition chạy trước khi thay đổi thật | Skip postcondition bằng `when: not ansible_check_mode` |
| File `stat.isreg` bị undefined | Path chưa tồn tại hoặc loại đối tượng khác | Dùng `| default(false)`, tách kiểm tra `exists` |
| Tất cả host không dừng khi một host sai | Mặc định các host có thể tiếp tục | Cân nhắc `serial` và `any_errors_fatal` |
| Danh sách `failed_when` không báo lỗi như mong đợi | Danh sách điều kiện dùng AND | Viết biểu thức kết hợp `or` |
| Log CI lộ token trong `fail_msg` | In nội dung bí mật khi assertion lỗi | Chỉ in thông báo an toàn, thêm `no_log` khi phù hợp |
| Assertion health chạy khi service chưa sẵn sàng | Thiếu thời gian khởi động/restart | Dùng `until` hoặc `wait_for` rồi kiểm tra |
| `service_facts` không có `nginx.service` | Khác service manager hoặc service chưa tồn tại | Kiểm tra key và OS/service manager; không suy tên mặc định |
| `assert` qua nhưng vẫn mất kết nối sau đó | Điều kiện chỉ đo một thời điểm, chưa đo toàn bộ hệ thống | Bổ sung kiểm tra reconnect, traffic, giám sát và rollback |

## 14. Quy trình đưa assertion vào CI/CD

Một pipeline Ansible có thể tổ chức theo các bước:

~~~mermaid
flowchart TD
    A["Commit playbook / role / inventory"] --> B["Lint + syntax-check"]
    B --> C["Validate input schema và preflight"]
    C --> D["Check mode + diff nơi module hỗ trợ"]
    D --> E["Triển khai tới môi trường thử nghiệm"]
    E --> F["Postconditions: file / service / HTTP"]
    F --> G{"Đạt?"}
    G -- Không --> H["Dừng pipeline và điều tra/rollback"]
    G -- Có --> I["Phê duyệt/triển khai từng batch production"]
    I --> J["Postconditions + quan sát hệ thống"]
~~~

Các mức xác minh nên đi từ **rẻ và không thay đổi trạng thái** tới **tốn kém và có tác động thật**:

1. **Kiểm tra tĩnh:** syntax check, lint, schema biến và naming conventions.
2. **Preflight:** `assert` trên input, facts, quyền truy cập và yêu cầu môi trường.
3. **Preview:** `--check --diff` trên một nhóm/host phù hợp, hiểu giới hạn mô phỏng.
4. **Apply staging:** thử thay đổi thật trên môi trường được phép và kiểm tra postcondition.
5. **Canary production:** dùng `--limit`/`serial`, đánh giá health và metric.
6. **Rollout:** chỉ tiếp tục khi đợt trước đã đạt assertion và phép đo vận hành.
7. **Quan sát sau deploy:** theo dõi drift, log, health và rollback nếu cần.

Nếu một task mất kết nối tới thiết bị hoặc một phần hạ tầng, assertion **không thể tự phục hồi đường quản trị**. Với router/switch/firewall và các thành phần nhạy cảm, cần kênh khôi phục độc lập; với hệ thống database cần đánh giá rollback migration, tính nhất quán dữ liệu và tác động ngoài playbook.

**Thiết kế test quan trọng hơn số lượng assert:** Hãy ưu tiên các điều kiện phản ánh cam kết thực tế với người dùng hoặc an toàn vận hành: phiên bản đúng, cấu hình có hiệu lực, service sẵn sàng, dữ liệu không bị xóa, secret không bị lộ, đường quản trị còn thông.

## 15. Bài thực hành

### Bài 1 — Chặn cấu hình sai cổng

Tạo playbook nhận `app_listen_port` từ `-e @vars.yml`. Viết assertions:

- Biến tồn tại.
- Giá trị là số nguyên.
- Giá trị thuộc khoảng 1024..65535 theo chính sách của bài lab.
- Khi sai, thông báo nêu biến và phạm vi hợp lệ.

**Gợi ý:** Tách `is defined` thành bước trước khi so sánh giá trị. Thử `8080`, `80`, `70000` và `"8080"` để thấy sự khác biệt giữa số và chuỗi.

### Bài 2 — Xác minh file thực tế

Dùng `file` tạo `/etc/example-assert` rồi `copy` tạo `app.conf`. Viết `stat` + `assert` kiểm tra:

- File tồn tại và là regular file.
- Owner/group là root.
- Mode đúng `0644`.
- Checksum SHA-256 bằng nội dung đầu vào.

Sau đó cố tình đổi mode trên máy lab thành `0666` và chạy lại playbook. Giải thích vì sao một task `copy` có thể sửa mode về đúng trạng thái và postcondition vẫn đạt.

### Bài 3 — So sánh `assert` với `changed_when`

Một task `command: /usr/bin/true` báo trạng thái thay đổi dù chỉ dùng để kiểm tra. Đặt `changed_when: false` rồi viết một assertion kiểm tra `rc == 0`. Trả lời: `changed_when` đã kiểm tra kết quả nghiệp vụ chưa, hay chỉ thay đổi cách ghi nhận trạng thái?

### Bài 4 — Phân biệt check mode và apply thật

Chạy `deploy.yml` ở mục 6 trên một máy lab sạch bằng `--check --diff`, rồi chạy thật. Quan sát vì sao các postcondition đọc file được skip trong check mode, và vì sao cần chạy lại sau apply. Nếu thay `when: not ansible_check_mode` bằng điều kiện luôn đúng, kết quả có thể gây hiểu lầm thế nào?

### Bài 5 — Điều kiện sức khỏe ứng dụng

Giả sử server trả `HTTP 503` trong 10 giây đầu khởi động và sau đó trả `200`. Dùng `ansible.builtin.uri` cùng `until`/`retries`/`delay` rồi `assert` trên status cuối cùng. Mô tả vì sao không nên thay bằng một assertion chạy ngay lập tức.

### Bài 6 — Kịch bản nhiều host

Nhóm `app_servers` có ba máy. Máy thứ hai thiếu dung lượng đĩa để cài app. Thiết kế `pre_tasks` và cấu hình play sao cho các máy còn lại không tiếp tục triển khai khi host canary thất bại. Nêu vai trò của `serial: 1`, `any_errors_fatal: true` và giới hạn của chúng.

### Câu hỏi ôn tập

1. Vì sao `assert` trên `copy_result.changed` không đủ để khẳng định file đúng?
2. Nhiều dòng trong `that` có logic AND hay OR?
3. Có dùng `{{ ... }}` bên trong một điều kiện `that` không?
4. Khi nào nên đặt `when: not ansible_check_mode` cho postcondition?
5. `register` + `stat` giải quyết bài toán gì?
6. `failed_when` khác `assert` ra sao?
7. Khi nào nên dùng `until` thay vì chỉ một assertion?
8. Vì sao `quiet: true` không phải cách bảo vệ secret?
9. `run_once` kết hợp `serial` có thể bỏ sót kiểm tra theo host không?
10. Assertion có thể thay thế healthcheck và rollback đã được kiểm thử không?

**Gợi ý đáp án:** (1) `changed` chỉ nói task có thay đổi; (2) AND; (3) không; (4) khi kết quả thực tế chỉ có sau apply; (5) đọc trạng thái thật để đánh giá; (6) `failed_when` đặt điều kiện thất bại của chính task, `assert` là task kiểm tra biểu thức độc lập; (7) điều kiện cần thời gian để ổn định; (8) chỉ giảm output thành công; (9) có, vì `run_once` theo batch; (10) không.

## 16. Kết luận

Một playbook đáng tin cậy cần thể hiện **điều kiện để được phép thay đổi** và **dấu hiệu chứng minh thay đổi đạt mục tiêu**. `ansible.builtin.assert` là công cụ ngắn gọn để biến những kỳ vọng này thành phép kiểm tra có thể chạy được, báo lỗi sớm và có thể quan sát trong CI.

Hãy đặt assertions trên **biến và facts trước khi thay đổi**, đọc **trạng thái thật bằng `stat`, facts hoặc healthcheck sau khi thay đổi**, và xử lý đúng ranh giới giữa check mode và apply thật. Trong môi trường nhiều máy, kết hợp `serial`, kiểm tra theo host, kênh khôi phục và tiêu chí dừng rollout. Đó là cách dùng Ansible để vận hành nhất quán và giảm các lỗi mà một lần chạy playbook “xanh” có thể bỏ sót.

## Tài liệu chính thức

- [Ansible — `ansible.builtin.assert`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/assert_module.html): `that`, `fail_msg`, `quiet` và hỗ trợ check mode.
- [Ansible — `ansible.builtin.stat`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/stat_module.html): kiểm tra file, loại đối tượng, checksum và mode.
- [Ansible — Error handling in playbooks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html): `failed_when`, `changed_when`, `any_errors_fatal` và rescue.
- [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): giới hạn của mô phỏng và xuất diff.
- [Ansible — `ansible.builtin.service_facts`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/service_facts_module.html): đọc trạng thái các service.
- [Ansible — `ansible.builtin.uri`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/uri_module.html): kiểm tra HTTP/API từ managed node.
- [Ansible — `ansible.builtin.wait_for`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/wait_for_module.html): chờ port/file/trạng thái trước khi tiếp tục.
- [Ansible — Playbooks: loops, conditionals, retries](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_loops.html): `until`, `retries` và `delay`.
- [Ansible — Validating role arguments](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_reuse_roles.html): `meta/argument_specs.yml` và hợp đồng đầu vào role.
