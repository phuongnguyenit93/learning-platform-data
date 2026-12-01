# Diễn tập lỗi kết nối, lỗi cấu hình và phục hồi có bằng chứng bằng Ansible

Một playbook Ansible trả về `changed: true` không chứng minh dịch vụ hoạt động đúng; một task rollback báo `ok` cũng không chứng minh hệ thống đã trở về trạng thái an toàn. Trong vận hành thực tế, điều quan trọng là **phát hiện đúng loại lỗi, dừng tác động lan rộng, phục hồi trạng thái đã biết tốt và cung cấp bằng chứng có thể kiểm tra độc lập**.

Bài thực hành thuộc chương **Thực hành** của module tự động hóa cấu hình hạ tầng bằng Ansible. Bạn sẽ sử dụng inventory, kết nối SSH, playbook, module, Jinja2, cơ chế `block/rescue/always`, kiểm tra trạng thái trước–sau và nguyên tắc bảo vệ bí mật để tổ chức một buổi diễn tập có kiểm soát. Phương pháp tương tự có thể mở rộng sang roles, collections, Vault, CI/CD và môi trường nhiều máy, nhưng toàn bộ thao tác gây lỗi trong bài phải được giới hạn trong **lab được phép**.

## 1. Mục tiêu và kết quả cần nộp

Sau bài này, bạn có thể:

- Chuẩn bị một lab với **trạng thái ban đầu đã được xác minh** và phạm vi host rõ ràng.
- Tạo lỗi kết nối SSH theo cách **không thay đổi cấu hình SSH trên máy đích**.
- Tạo lỗi cấu hình **sai cú pháp** để kiểm tra cơ chế chặn thay đổi trước khi áp dụng.
- Tạo cấu hình **hợp cú pháp nhưng sai hành vi**, quan sát hậu kiểm thất bại và diễn tập rollback.
- Phân biệt lỗi `UNREACHABLE` với lỗi task `FAILED` và hiểu vì sao `rescue` không phải cơ chế cứu hộ khi mất kết nối.
- Ghi bằng chứng gồm thời điểm, Git revision, inventory/host scope, cấu hình trước, nội dung dự kiến, trạng thái sau, kết quả phục hồi và người chịu trách nhiệm.
- Đánh giá một lần diễn tập là **PASS/FAIL** dựa trên kiểm tra chức năng và tính toàn vẹn, không dựa vào màu xanh của một task.

**Sản phẩm cuối buổi diễn tập** là một bộ bằng chứng có thể trả lời: *Ta định thay cái gì? Lỗi nào đã được tiêm? Lỗi được phát hiện ở giai đoạn nào? Hệ thống cuối cùng ra sao? Có thể tái hiện kết quả không?*

## 2. Quy tắc an toàn trước khi bắt đầu

Bài có các tình huống cố ý gây lỗi. Hãy xác định rõ:

| Quy tắc | Cách áp dụng |
| --- | --- |
| **Chỉ chạy lab được phép** | VM/container thử nghiệm hoặc máy test cô lập, không chứa dữ liệu thật |
| **Không cắt đường quản trị** | Giả lập sai SSH port từ phía Ansible, không sửa `sshd_config` hoặc firewall thật |
| **Không tác động dịch vụ sản xuất** | Cấu hình thử nghiệm là một script vô hại dưới `/opt/ansible-drill` |
| **Có bản chuẩn trước thay đổi** | Kiểm tra script hiện tại hoạt động và ghi SHA-256 trước khi ghi phiên bản mới |
| **Phạm vi nhỏ** | Ban đầu chỉ một host với `--limit`; mở rộng sau khi hiểu toàn bộ kết quả |
| **Không lộ bí mật** | Credential SSH từ Vault/secret manager hoặc runner, không viết mật khẩu trong inventory |
| **Có đường cứu hộ** | Với bài học nâng cao về firewall/SSH, chỉ thực hiện khi có console/OOB hoặc snapshot đã kiểm thử |
| **Có người quan sát** | Ghi lại phiên bản playbook, command, output, điều kiện dừng và kết quả cuối |

Ví dụ trong bài dùng địa chỉ thuộc dải tài liệu `192.0.2.0/24` và tên `.invalid`; chúng **không phải endpoint thực**. Người học phải thay bằng địa chỉ VM lab đã được cấp quyền.

**Điểm cần nhớ:** diễn tập kiểm tra **quy trình ứng cứu**, không phải tạo một sự cố thật để xem hệ thống chịu đựng được đến đâu. Không làm bài trên máy quan trọng chỉ vì các câu lệnh trông đơn giản.

## 3. Thiết kế ba kịch bản lỗi

Ta dùng cùng một đối tượng thử nghiệm: script `/opt/ansible-drill/status.sh` trên Linux trả về chuỗi `ready`. Ansible triển khai script này như một tệp cấu hình/health probe đơn giản, nên có thể quan sát tác động mà không cần restart dịch vụ thật.

| Kịch bản | Cách tiêm lỗi | Điểm dự kiến phát hiện | Hành vi mong muốn |
| --- | --- | --- | --- |
| **A – Lỗi kết nối** | Override `ansible_port` thành cổng đóng trong lệnh lab | Preflight `wait_for_connection` | Không ghi gì lên host; báo unreachable/timeout rõ |
| **B – Sai cú pháp** | Render script có câu lệnh `if` chưa hoàn chỉnh | `template.validate` dùng `/bin/sh -n` | Không đưa nội dung lỗi vào tệp đích; giữ trạng thái chuẩn |
| **C – Sai hành vi** | Render script hợp cú pháp nhưng in `not-ready` | Hậu kiểm `assert` yêu cầu `ready` | Phát hiện lỗi, khôi phục snapshot và kiểm chứng SHA + hành vi |

Một lượt chạy **không tiêm lỗi** cũng cần có:

| Kịch bản | Thao tác | Kết quả kỳ vọng |
| --- | --- | --- |
| **D – Đối chứng** | Render script hợp lệ và in `ready` | Post-check đạt, không cần rollback |

Việc có kịch bản D giúp chứng minh playbook **có thể thành công trong điều kiện đúng**, thay vì luôn báo lỗi do cấu hình test sai.

### 3.1. Phân loại lỗi trước khi thiết kế rollback

~~~text
Trước khi ghi cấu hình
    |
    +-- DNS/TCP/SSH không kết nối được --> UNREACHABLE
    |                                    Không có kênh rollback qua SSH
    |
    +-- Baseline không khớp ------------> FAILED / no-go
    |                                    Dừng, không áp dụng
    |
Sau khi đã có kết nối
    |
    +-- Candidate sai cú pháp ----------> FAILED khi validate
    |                                    Giữ file cũ
    |
    +-- Candidate sai hành vi ----------> FAILED ở post-check
                                         Thử phục hồi rồi kiểm chứng
~~~

**Không gom mọi lỗi thành một nhánh «retry thêm rồi bỏ qua».** Lỗi mạng, lỗi cú pháp và lỗi nghiệp vụ cần hành động khác nhau.

## 4. Chuẩn bị lab và tiêu chí hoàn thành

Giả định:

- Có một VM Linux thử nghiệm được quyền quản trị qua SSH, hỗ trợ Python cho Ansible.
- Có `/bin/sh`, `/usr/bin/sha256sum` hoặc tính toán checksum qua module `stat`; bài sẽ dùng `stat` nên không yêu cầu chạy tiện ích SHA trực tiếp.
- Tài khoản Ansible có quyền `become` để tạo tệp dưới `/opt`.
- Controller hoặc Ansible Execution Environment có ansible-core và các builtin modules.
- Đã cấu hình và **xác minh SSH host key** của VM theo chính sách; không tắt host key checking.
- SSH credentials được cấp từ nơi bí mật an toàn, không đặt mật khẩu plaintext vào ví dụ.

**Sơ đồ lab:**

~~~text
                Ansible Controller / EE
                          |
                  SSH đến Linux VM
                          |
                          v
                  lab01.example.invalid
                          |
             /opt/ansible-drill/status.sh
                          |
               /bin/sh status.sh
                          |
                  stdout = "ready"
                          |
             Pre-check / Change / Post-check
                          |
                  Evidence + Rollback
~~~

### 4.1. Các điều kiện PASS của buổi thực hành

1. Lần đối chứng trả `ready` và không ghi nhận rollback.
2. Lỗi SSH diễn ra **trước** khi ghi tệp; sau khi bỏ override sai, host vẫn truy cập bình thường.
3. Lỗi cú pháp bị `validate` chặn, tệp đích giữ nguyên checksum và hành vi.
4. Lỗi hành vi được post-check phát hiện, rollback khôi phục **đúng nội dung trước thay đổi**.
5. Job diễn tập lỗi trả trạng thái thất bại có chủ đích, **không** được báo thành công chỉ vì rollback đã chạy.
6. Có bằng chứng về host, thời điểm, phiên bản mã, lỗi, các bước phục hồi và trạng thái cuối.

## 5. Cấu trúc thư mục thực hành

~~~text
ansible-drill/
├── inventories/
│   └── lab/
│       └── hosts.yml
├── playbooks/
│   ├── prepare.yml
│   ├── drill.yml
│   └── templates/
│       └── status.sh.j2
└── docs/
    └── evidence-schema.md      # Mô tả cách ghi bằng chứng, tùy chọn
~~~

Đây là **cấu trúc minh họa** để người học tự tạo trong repository lab. Bài học không tự tạo những file thực hành này; các đoạn mã bên dưới là nội dung để sao chép có chọn lọc và chạy ở môi trường được phép.

### 5.1. Inventory

~~~yaml
# inventories/lab/hosts.yml
---
all:
  children:
    drill_targets:
      hosts:
        lab01.example.invalid:
          ansible_host: 192.0.2.81
      vars:
        ansible_connection: ansible.builtin.ssh
        ansible_user: automation
        ansible_port: 22
        drill_environment: lab
~~~

Không đặt `ansible_password`, private key hoặc Vault password trực tiếp vào inventory. Nếu dùng AWX/Automation Controller, chọn đúng lab Inventory, Machine Credential và Execution Environment đã kiểm chứng. Nếu dùng CLI, chuẩn bị ssh-agent, private key được phép hoặc cơ chế Vault phù hợp.

### 5.2. Xác minh phạm vi và kết nối trước khi tiêm lỗi

~~~bash
ansible-inventory -i inventories/lab/hosts.yml --graph

ansible -i inventories/lab/hosts.yml \
  lab01.example.invalid -m ansible.builtin.ping
~~~

`ansible.builtin.ping` không gửi ICMP echo: nó xác nhận khả năng kết nối và thực thi module Python trên Linux. Nếu bước này chưa đạt, **đừng bắt đầu tiêm lỗi cấu hình**. Trước tiên giải quyết inventory, SSH host key, user, become và kết nối lab.

## 6. Chuẩn bị trạng thái chuẩn (*known-good baseline*)

Tạo `playbooks/prepare.yml` để tạo một script an toàn:

~~~yaml
---
- name: Chuẩn bị baseline cho diễn tập
  hosts: drill_targets
  gather_facts: false
  become: true
  serial: 1

  vars:
    drill_allow_change: false

  pre_tasks:
    - name: Chỉ cho phép ghi trên môi trường lab
      ansible.builtin.assert:
        that:
          - drill_environment == 'lab'
          - drill_allow_change | bool
        fail_msg: "Chưa xác nhận lab hoặc chưa bật quyền thay đổi thử nghiệm"

  tasks:
    - name: Tạo thư mục lab
      ansible.builtin.file:
        path: /opt/ansible-drill
        state: directory
        owner: root
        group: root
        mode: "0755"

    - name: Tạo script baseline không có tác dụng phụ
      ansible.builtin.copy:
        dest: /opt/ansible-drill/status.sh
        content: |
          #!/bin/sh
          printf '%s\n' 'ready'
        owner: root
        group: root
        mode: "0755"

    - name: Chạy script và thu kết quả baseline
      ansible.builtin.command:
        argv:
          - /bin/sh
          - /opt/ansible-drill/status.sh
      register: baseline_response
      changed_when: false

    - name: Xác minh trạng thái chuẩn
      ansible.builtin.assert:
        that:
          - (baseline_response.stdout | trim) == 'ready'
        fail_msg: "Không tạo được baseline hợp lệ"

    - name: Đọc SHA-256 của baseline
      ansible.builtin.stat:
        path: /opt/ansible-drill/status.sh
        checksum_algorithm: sha256
      register: baseline_stat

    - name: Hiển thị bằng chứng không nhạy cảm
      ansible.builtin.debug:
        msg:
          host: "{{ inventory_hostname }}"
          baseline_sha256: "{{ baseline_stat.stat.checksum }}"
          baseline_output: "{{ baseline_response.stdout | trim }}"
~~~

Chạy **chỉ một host lab đã xác minh**:

~~~bash
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/prepare.yml --list-hosts

ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/prepare.yml --syntax-check

ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/prepare.yml --limit lab01.example.invalid \
  -e drill_allow_change=true
~~~

**Chú ý quan trọng:** `prepare.yml` sẽ **đặt lại** script baseline thành `ready`. Chỉ dùng trong lab để dựng/trả về trạng thái gốc trước lượt diễn tập, không sử dụng trên máy thật có file cấu hình cần bảo tồn. `drill_allow_change=true` là bước xác nhận thao tác; nó **không phải hàng rào bảo mật** nếu người chạy có thể đổi inventory/extra-vars tùy ý. Ranh giới thật phải đến từ quyền truy cập, inventory được duyệt và host scope.

## 7. Template để tiêm lỗi cấu hình có kiểm soát

Tạo `playbooks/templates/status.sh.j2`:

~~~jinja2
#!/bin/sh
{% if drill_fault == 'syntax' %}
if true
{% elif drill_fault == 'runtime' %}
printf '%s\n' 'not-ready'
{% else %}
printf '%s\n' 'ready'
{% endif %}
~~~

Ba giá trị của biến `drill_fault`:

| Giá trị | Nội dung script sau render | Kỳ vọng |
| --- | --- | --- |
| `none` | In `ready` | Cấu hình và hành vi đều hợp lệ |
| `syntax` | Chứa `if true` chưa có `then/fi` | `/bin/sh -n` từ chối |
| `runtime` | In `not-ready` | Qua cú pháp, nhưng post-check từ chối |

Template có chủ đích **không chạy lệnh phá hoại**. Khác biệt ở đây là nội dung giả lập của một probe; trong hệ thống thật, lỗi tương ứng có thể là Nginx config invalid, sai upstream, sai listen port hoặc sai phiên bản ứng dụng. Việc diễn tập bằng script giúp kiểm chứng **quy trình** mà không làm gián đoạn service.

### 7.1. Vì sao cần cả syntax và runtime fault?

Một bộ kiểm thử chỉ dùng `nginx -t`, `bash -n` hoặc kiểm tra YAML hợp lệ có thể bỏ sót lỗi ngữ nghĩa. Tệp cấu hình hoàn toàn đúng cú pháp vẫn có thể trỏ sai endpoint, mở sai port, trả kết quả không đúng hoặc làm mất một luồng người dùng. Vì vậy, bài thực hành tách:

- **Validation gate:** kiểm tra cú pháp/kiểu dữ liệu trước ghi.
- **Post-check gate:** kiểm tra hành vi thật sau khi ứng viên được áp dụng.
- **Recovery verification:** kiểm tra trạng thái cuối sau khi thử phục hồi.

## 8. Playbook diễn tập hoàn chỉnh: pre-check → thay đổi → hậu kiểm → phục hồi

Tạo `playbooks/drill.yml`. Playbook dưới đây tự giữ một **snapshot nội dung trước khi ghi**, dùng cho **tệp văn bản nhỏ không chứa bí mật của lab**. Sau đó nó phát hiện lỗi, thử phục hồi và kiểm tra lại bằng SHA-256 lẫn hành vi.

~~~yaml
---
- name: Diễn tập lỗi cấu hình và phục hồi trên Linux lab
  hosts: drill_targets
  gather_facts: false
  become: true
  serial: 1
  any_errors_fatal: true

  vars:
    drill_allow_change: false
    drill_fault: none
    drill_path: /opt/ansible-drill/status.sh

  pre_tasks:
    - name: Kiểm tra phạm vi và kiểu lỗi được cho phép
      ansible.builtin.assert:
        that:
          - drill_environment == 'lab'
          - drill_allow_change | bool
          - drill_fault in ['none', 'syntax', 'runtime']
        fail_msg: "Sai phạm vi lab hoặc lỗi yêu cầu không hợp lệ"

    - name: Chờ Ansible kết nối và chạy được module
      ansible.builtin.wait_for_connection:
        connect_timeout: 5
        sleep: 3
        timeout: 20

    - name: Khởi tạo cờ bằng chứng
      ansible.builtin.set_fact:
        recovery_attempted: false
        recovery_verified: false

    - name: Xác định trạng thái file trước thay đổi
      ansible.builtin.stat:
        path: "{{ drill_path }}"
        checksum_algorithm: sha256
      register: before_stat

    - name: Dừng nếu chưa có baseline
      ansible.builtin.assert:
        that:
          - before_stat.stat.exists
          - before_stat.stat.isreg
        fail_msg: "Thiếu baseline, phải chạy prepare.yml trong lab trước"

    - name: Đọc snapshot nội dung baseline
      ansible.builtin.slurp:
        src: "{{ drill_path }}"
      register: before_content
      no_log: true

    - name: Thử hành vi trước thay đổi
      ansible.builtin.command:
        argv:
          - /bin/sh
          - "{{ drill_path }}"
      register: before_probe
      changed_when: false

    - name: Chỉ áp dụng khi baseline đã biết tốt
      ansible.builtin.assert:
        that:
          - (before_probe.stdout | trim) == 'ready'
        fail_msg: "Baseline đang lỗi hoặc bị drift, dừng trước apply"

  tasks:
    - name: Cài ứng viên, hậu kiểm và xử lý lỗi
      block:
        - name: Render ứng viên và kiểm tra cú pháp trước ghi
          ansible.builtin.template:
            src: templates/status.sh.j2
            dest: "{{ drill_path }}"
            owner: root
            group: root
            mode: "0755"
            backup: true
            validate: "/bin/sh -n %s"
          register: candidate_write

        - name: Chạy probe sau áp dụng
          ansible.builtin.command:
            argv:
              - /bin/sh
              - "{{ drill_path }}"
          register: after_probe
          changed_when: false

        - name: Xác nhận hành vi mong muốn
          ansible.builtin.assert:
            that:
              - (after_probe.stdout | trim) == 'ready'
            fail_msg: "Hậu kiểm FAIL: script không trả ready"

      rescue:
        - name: Ghi nhận bắt đầu phục hồi
          ansible.builtin.set_fact:
            recovery_attempted: true

        - name: Khôi phục snapshot văn bản đã lưu trong lab
          ansible.builtin.copy:
            dest: "{{ drill_path }}"
            content: "{{ before_content.content | b64decode }}"
            owner: root
            group: root
            mode: "0755"
          no_log: true

        - name: Đọc checksum sau khi khôi phục
          ansible.builtin.stat:
            path: "{{ drill_path }}"
            checksum_algorithm: sha256
          register: restored_stat

        - name: Chạy lại probe sau phục hồi
          ansible.builtin.command:
            argv:
              - /bin/sh
              - "{{ drill_path }}"
          register: restored_probe
          changed_when: false

        - name: Xác minh cả checksum và hành vi
          ansible.builtin.assert:
            that:
              - restored_stat.stat.checksum == before_stat.stat.checksum
              - (restored_probe.stdout | trim) == 'ready'
            fail_msg: "Phục hồi chưa được xác nhận, cần can thiệp theo runbook"

        - name: Đánh dấu phục hồi đã được kiểm chứng
          ansible.builtin.set_fact:
            recovery_verified: true

        - name: Giữ kết quả job là thất bại dù đã phục hồi
          ansible.builtin.fail:
            msg: "Lỗi đã được phát hiện; thử phục hồi đạt, dừng rollout"

      always:
        - name: Ghi checksum trạng thái cuối của host lab
          ansible.builtin.stat:
            path: "{{ drill_path }}"
            checksum_algorithm: sha256
          register: final_stat

        - name: Xuất bằng chứng tóm tắt không chứa secret
          ansible.builtin.debug:
            msg:
              host: "{{ inventory_hostname }}"
              scenario: "{{ drill_fault }}"
              baseline_sha256: "{{ before_stat.stat.checksum }}"
              final_sha256: "{{ final_stat.stat.checksum | default('unavailable') }}"
              candidate_changed: "{{ candidate_write.changed | default(false) }}"
              recovery_attempted: "{{ recovery_attempted | bool }}"
              recovery_verified: "{{ recovery_verified | bool }}"
~~~

### 8.1. Tại sao phải chụp baseline và kiểm tra trước thay đổi?

`stat` thu checksum SHA-256, `slurp` đọc nội dung gốc và một lệnh `/bin/sh` xác nhận script trả `ready`. Nếu baseline đã sai, playbook **dừng trước khi ghi**: không nên vô tình «khắc phục» trạng thái mà đội vận hành chưa hiểu hoặc không có quyền thay.

Ví dụ chọn `slurp` chỉ phù hợp vì file lab nhỏ, là văn bản và **không có secret**. Khi thực hành thật với cấu hình nhạy cảm hoặc file lớn, cần snapshot/backup phù hợp từng nền tảng, mã hóa/phân quyền backup, kiểm tra khả năng restore và tránh đưa toàn bộ file vào bộ nhớ/job artifacts. `no_log: true` chỉ giảm rủi ro ghi log, không tự bảo đảm bí mật tuyệt đối.

### 8.2. Validation gate hoạt động thế nào?

Module `ansible.builtin.template` render ra một tệp tạm trên managed host, gọi lệnh `/bin/sh -n %s` để kiểm tra cú pháp. Khi command validation trả lỗi, template **không thay thế tệp đích bằng ứng viên sai cú pháp**. `backup: true` bổ sung cơ chế lưu bản trước trong trường hợp file đã tồn tại và có thay đổi, nhưng mẫu rollback **chủ động** dùng snapshot đã kiểm chứng trước đó.

Không áp dụng tùy tiện `/bin/sh -n` cho file cấu hình Nginx, JSON hoặc YAML: đó là validator **cho shell script**. Với dịch vụ thật, chọn validator hiểu **đúng định dạng**, rồi kiểm tra chức năng sau apply.

### 8.3. Post-check và rollback thực sự xác minh gì?

Kịch bản `runtime` tạo script hợp cú pháp in `not-ready`, nên `template.validate` cho qua. Task `assert` sau chạy phát hiện body sai và đi vào `rescue`:

1. Ghi nhận **đã thử phục hồi**.
2. Ghi lại snapshot gốc bằng `copy` vào đúng đường dẫn lab.
3. Đọc checksum file sau phục hồi.
4. Chạy lại script để xác nhận đầu ra `ready`.
5. Chỉ khi **cả SHA-256 và hành vi** đúng, đánh dấu `recovery_verified: true`.
6. Chủ động `fail` để giữ kết quả Job là thất bại, ngăn triển khai tiếp.

Đây là bằng chứng phục hồi **cho đúng một file và một phép thử chức năng của lab**; không chứng minh toàn bộ hệ thống production đã an toàn. Nếu task khôi phục hoặc hậu kiểm thất bại, trạng thái phục hồi **chưa xác nhận** và phải xử lý theo runbook.

### 8.4. Giới hạn quan trọng của `block/rescue/always`

- `rescue` xử lý lỗi của task được Ansible phân loại `failed`, **không bảo đảm bắt được lỗi `unreachable`** khi SSH mất kết nối.
- `always` cũng cần kênh kết nối để chạy các task đọc file từ host. Nếu host unreachable, bằng chứng cuối có thể **không được thu**, không được tự bịa «rollback thành công».
- Snapshot `slurp` nằm trong bộ nhớ của lượt chạy. Nếu controller/EE/job crash, không thể mặc định có snapshot để khôi phục; production cần backup bền vững có quản lý.
- `copy content` có thể không thích hợp để khôi phục quyền ACL, symlink, SELinux context, binary file hoặc config có secret phức tạp. Dùng phương pháp khôi phục phù hợp từng loại tài nguyên.
- `serial: 1` và `any_errors_fatal: true` hạn chế ảnh hưởng khi lỗi, nhưng không thay thế topology/HA, canary và phê duyệt production.
- Không dùng `--check` để đánh giá kịch bản runtime rollback: check mode không thực sự ghi và chạy mọi bước như lúc apply thật; cần VM lab có thể phục hồi.

## 9. Chạy kịch bản D: đối chứng không tiêm lỗi

Trước tiên chạy cú pháp và xác minh host:

~~~bash
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/drill.yml --syntax-check

ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/drill.yml --list-hosts
~~~

Chạy lần đối chứng:

~~~bash
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/drill.yml --limit lab01.example.invalid \
  -e "drill_allow_change=true drill_fault=none"
~~~

**Kỳ vọng:**

- Pre-check xác minh baseline trả `ready`.
- `template` có thể trả `ok` nếu file hiện tại đã đúng nội dung; có thể `changed` nếu định dạng tệp ban đầu khác. Cả hai đều phải được giải thích theo diff.
- Post-check trả `ready`, không vào `rescue`.
- Evidence: `recovery_attempted=false`, `recovery_verified=false`, checksum cuối khớp nội dung hợp lệ.
- Playbook hoàn thành thành công.

Không coi `changed=0` là tiêu chí bắt buộc nếu bản chuẩn ban đầu khác ứng viên hợp lệ. Tính idempotent nên được đánh giá bằng lượt chạy lại khi trạng thái đã hội tụ.

## 10. Chạy kịch bản A: lỗi kết nối SSH có kiểm soát

**Không sửa `sshd_config`, không tắt sshd, không khóa firewall.** Thay cổng **chỉ cho lần chạy của Ansible**:

~~~bash
# Chỉ dùng sau khi xác minh cổng 22222 không có SSH listener của lab
ansible -i inventories/lab/hosts.yml \
  lab01.example.invalid -m ansible.builtin.ping \
  -e "ansible_port=22222 ansible_ssh_timeout=5" -vvvv
~~~

Hoặc thử bằng playbook diễn tập:

~~~bash
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/drill.yml --limit lab01.example.invalid \
  -e "drill_allow_change=true drill_fault=none ansible_port=22222 ansible_ssh_timeout=5"
~~~

**Kỳ vọng:**

- Có thể gặp `Connection refused`, `Connection timed out` hoặc lỗi khác tùy network/firewall; không bắt buộc chính xác một chuỗi.
- Không kết nối được ở bước preflight; file đích **không bị ghi**.
- `rescue` của block cấu hình không được chạy, vì lỗi xảy ra **trước** block và vì unreachable không phải task failure thông thường có thể xử lý qua SSH.
- Lượt chạy phải được đánh dấu không thành công; đây là **PASS của kịch bản thử lỗi**, không phải thành công của Job.

Sau đó **bỏ override cổng sai** và chạy lại phép thử bình thường:

~~~bash
ansible -i inventories/lab/hosts.yml \
  lab01.example.invalid -m ansible.builtin.ping
~~~

**Bằng chứng cần có:** lệnh thử, host/port đích, SSH error và thời điểm; sau đó output kết nối lại thành công qua cổng đúng. Vì lỗi này không thay đổi máy đích, không được ghi «rollback thành công» khi thực tế chỉ **sửa đầu vào kết nối**.

### 10.1. Nếu lỗi thật là host key

Host key verification failed không nên được mô phỏng bằng cách **tắt** `host_key_checking`. Nếu muốn diễn tập việc VM được reimage hoặc rotate host key, chỉ làm trên VM lab có console/OOB, nguồn fingerprint tin cậy và kế hoạch phục hồi trust store. Quy trình đúng:

1. Dừng job khi host key thay đổi.
2. Xác minh hostname/IP, sự kiện thay VM và fingerprint mới **qua kênh độc lập**.
3. Cập nhật đúng entry known_hosts/trust store của **runner/EE** sau khi đã xác minh.
4. Thử kết nối lại và lưu bằng chứng nguồn fingerprint.

Lệnh `ssh-keyscan` có thể thu thập public host key để đối chiếu, nhưng **không tự xác minh danh tính** của server. Không xóa toàn bộ known_hosts hoặc tự động chấp nhận khóa lạ chỉ để playbook chạy được.

## 11. Chạy kịch bản B: cấu hình sai cú pháp

Từ baseline đã chuẩn bị:

~~~bash
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/drill.yml --limit lab01.example.invalid \
  -e "drill_allow_change=true drill_fault=syntax"
~~~

**Diễn biến kỳ vọng:**

1. Pre-check kết nối được và xác nhận file trước thay đổi đang in `ready`.
2. Jinja2 render nội dung `if true` chưa hoàn chỉnh.
3. `template.validate: "/bin/sh -n %s"` trả non-zero và chặn việc thay thế file.
4. Task `template` thất bại; `rescue` có thể chạy, ghi lại snapshot đã lưu, dù thực chất file đích chưa bị thay.
5. Phép kiểm tra checksum và `ready` sau phục hồi đạt.
6. Task `fail` cuối `rescue` làm Job thất bại có chủ đích.

**Bằng chứng quan trọng** không phải chỉ là dòng «failed» mà là:

- Lỗi syntax validator (đã che thông tin nhạy cảm).
- SHA-256 **trước và sau** giống nhau.
- Hành vi cuối cùng vẫn trả `ready`.
- `recovery_attempted=true` nhưng **không đồng nghĩa file từng bị ghi lỗi**.

Nếu validator có lỗi do công cụ `/bin/sh` không tồn tại trên host, đó là **lỗi môi trường kiểm thử**, không phải chứng minh candidate sai cú pháp. Cần phân biệt bằng log và tiền điều kiện.

## 12. Chạy kịch bản C: cú pháp hợp lệ nhưng sai hành vi

Từ baseline đã chuẩn bị:

~~~bash
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/drill.yml --limit lab01.example.invalid \
  -e "drill_allow_change=true drill_fault=runtime"
~~~

**Diễn biến kỳ vọng:**

1. Baseline `ready` và SHA-256 ban đầu được ghi nhận.
2. Candidate in `not-ready` là shell script **hợp cú pháp**; bước `validate` cho qua.
3. `template` ghi ứng viên lên tệp lab; `candidate_write.changed` thường là `true`.
4. Task chạy probe trả exit code 0 nhưng stdout `not-ready`. Điều này minh họa vì sao **lệnh chạy thành công chưa chứng minh chức năng đúng**.
5. `assert` yêu cầu `ready` thất bại.
6. `rescue` khôi phục nội dung đã lưu, kiểm tra SHA-256 và chạy probe lại.
7. `recovery_verified=true` chỉ được ghi khi cả hai kiểm tra sau phục hồi đạt.
8. Job vẫn thất bại với thông điệp đã phát hiện lỗi và dừng rollout.

**Đây là kịch bản chính để chứng minh rollback có bằng chứng.** Tệp thực sự bị thay đổi trước khi post-check lỗi, nên không đủ để nói «rollback đã chạy». Phải chứng minh trạng thái cuối khớp baseline.

### 12.1. Kiểm tra độc lập sau Job thất bại

Trong hệ thống thật, đừng chỉ dựa vào biến `recovery_verified` do cùng playbook tạo. Sau một lỗi, người giám sát có thể chạy một **verify-only** đơn giản trong lab:

~~~yaml
# playbooks/verify.yml
---
- name: Xác minh trạng thái cuối sau diễn tập
  hosts: drill_targets
  gather_facts: false
  become: true

  tasks:
    - name: Đọc checksum của script
      ansible.builtin.stat:
        path: /opt/ansible-drill/status.sh
        checksum_algorithm: sha256
      register: verify_stat

    - name: Đọc hành vi hiện tại
      ansible.builtin.command:
        argv:
          - /bin/sh
          - /opt/ansible-drill/status.sh
      register: verify_probe
      changed_when: false

    - name: Xác nhận baseline chức năng
      ansible.builtin.assert:
        that:
          - verify_stat.stat.exists
          - (verify_probe.stdout | trim) == 'ready'
        fail_msg: "File không tồn tại hoặc probe không đạt"

    - name: Ghi checksum cho hồ sơ diễn tập
      ansible.builtin.debug:
        msg:
          host: "{{ inventory_hostname }}"
          final_sha256: "{{ verify_stat.stat.checksum }}"
          final_output: "{{ verify_probe.stdout | trim }}"
~~~

Chạy sau khi lỗi được xử lý:

~~~bash
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/verify.yml --limit lab01.example.invalid
~~~

Đối chiếu SHA-256 từ verify-only với **giá trị baseline đã ghi trước lần diễn tập**. Vì bài lab chỉ có script in `ready`, một probe đọc được `ready` mà checksum khác vẫn **chưa chứng minh đã phục hồi đúng nội dung**. Ngược lại, checksum giống nhau nhưng dịch vụ thật chưa restart cũng chưa đủ — cần cả tính toàn vẹn và trạng thái hoạt động.

## 13. Ghi bằng chứng đúng cách

«Có bằng chứng» nghĩa là một người **không trực tiếp chạy playbook** vẫn có thể đối chiếu yêu cầu, trạng thái ban đầu, hành động, kết quả kiểm tra và tình trạng sau phục hồi.

### 13.1. Danh mục bằng chứng

| Thời điểm | Bằng chứng cần lưu | Mục đích |
| --- | --- | --- |
| **Trước** | Change/drill ID, người chạy, thời gian, host scope, inventory version | Xác định mục tiêu và trách nhiệm |
| **Trước** | Git SHA/playbook revision, EE/ansible-core/collections | Chứng minh chính xác mã và runtime |
| **Trước** | SSH identity đã xác thực, kết quả preflight | Chứng minh kết nối đến đúng lab host |
| **Trước** | Baseline SHA-256, trạng thái `ready` | Có mốc để phục hồi |
| **Trong** | Loại fault injection, input, expected outcome | Phân biệt phép thử với sự cố không mong đợi |
| **Trong** | Validator status, diff đã lọc secret, task/host kết quả | Xác định gate phát hiện lỗi |
| **Sau** | Trạng thái job, task lỗi, bước recovery đã chạy | Biết có thử phục hồi hay không |
| **Sau** | Final SHA-256 và chức năng sau phục hồi | Xác nhận được trạng thái cuối |
| **Đóng** | Quyết định PASS/FAIL, reviewer, sự cố mở và hành động tiếp | Tạo accountability và bài học |

Với Job AWX/Automation Controller, có thể liên kết **Job ID, job events và output đã được bảo vệ**. Với CLI, có thể lưu terminal transcript theo chính sách tổ chức. Cả hai trường hợp phải bảo vệ log khỏi secret và dữ liệu nội bộ không cần thiết.

### 13.2. Một bản ghi kết quả minh họa

~~~json
{
  "drill_id": "DRILL-EXAMPLE-010",
  "environment": "lab",
  "host": "lab01.example.invalid",
  "scenario": "runtime",
  "git_revision": "<verified-git-sha>",
  "ee_digest": "<verified-image-digest>",
  "baseline_sha256": "<sha256-before>",
  "candidate_validation": "passed",
  "post_check": "failed-as-expected",
  "rollback_attempted": true,
  "rollback_verified": true,
  "final_sha256": "<same-as-baseline>",
  "final_functional_check": "ready",
  "job_result": "failed-as-designed",
  "reviewer": "lab-reviewer"
}
~~~

Đây là **schema bản ghi minh họa**, không phải output tự động sinh ra bởi playbook hoặc API của AWX. Các giá trị placeholder phải được thay bằng kết quả thật trước khi lưu vào hồ sơ diễn tập. Trạng thái `job_result: failed-as-designed` có ý nghĩa trong **báo cáo bài tập**, chứ không yêu cầu job Ansible phải trả thành công.

### 13.3. Quy tắc chất lượng bằng chứng

- Đính kèm **command hoặc Job Template/Job ID** đủ để tái hiện.
- Ghi **expected** và **actual**, không chỉ ghi «đã test».
- Không thay số đo sau khi chạy để khớp kỳ vọng.
- Không sử dụng screenshot một mình nếu cần dữ liệu so sánh checksum.
- Ghi rõ test được chạy **trên host nào**; không dùng kết quả của một host đại diện cho cả fleet.
- Nếu rollback chưa xác minh được, ghi **UNKNOWN / NEEDS_MANUAL_RECOVERY**, không ghi PASS.
- Bảo vệ log, snapshot và secret theo retention/chính sách truy cập.

## 14. Kết quả Job thất bại nhưng buổi diễn tập vẫn PASS?

Có hai tầng kết quả cần phân biệt:

| Tầng | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Job outcome** | Lần chạy Ansible thành công hay thất bại? | Kịch bản `runtime` có chủ đích trả failed |
| **Drill evaluation** | Bộ kiểm soát có phát hiện và phục hồi đúng như thiết kế không? | Detect đạt, rollback/verification đạt, evidence đầy đủ |

Một diễn tập có thể được reviewer chấm **PASS** khi job thất bại **như dự kiến** và rollback được xác minh. Ngược lại, một job báo xanh khi được yêu cầu tiêm lỗi runtime mà không phát hiện `not-ready` là **FAIL của bài diễn tập**.

Ma trận nghiệm thu:

| Kịch bản | Job dự kiến | Baseline cuối | Rollback | Đánh giá diễn tập |
| --- | --- | --- | --- | --- |
| `none` | Success | `ready` | Không cần | PASS nếu bằng chứng đầy đủ |
| SSH port sai | Unreachable/failed | Không thay file | Không qua SSH | PASS nếu khoanh vùng đúng và kết nối lại |
| `syntax` | Failed | SHA và `ready` giữ nguyên | Có thể thử ghi lại snapshot | PASS nếu validator chặn và trạng thái cuối đúng |
| `runtime` | Failed | SHA và `ready` được khôi phục | Được thực thi và xác minh | PASS nếu detect/rollback/hậu kiểm đạt |
| Bất kỳ lỗi nào | Không rõ/false green | Chưa xác minh | Không rõ | **FAIL hoặc INCOMPLETE** |

Trạng thái «rollback attempted» không tự suy ra «rollback verified». Đây là hai trường phải tách rời trong báo cáo.

## 15. Phục hồi thực tế cần hơn một bản sao tệp

Lab chọn script nhỏ để người học thấy rõ luồng. Trên hạ tầng thật, phục hồi có thể gồm nhiều loại tài nguyên:

| Loại thay đổi | Bằng chứng trước | Phương án phục hồi phù hợp | Hậu kiểm |
| --- | --- | --- | --- |
| File cấu hình ứng dụng | Checksum, phiên bản, backup | Restore file đã xác minh, validate, reload/restart có kiểm soát | API/readiness, version, log |
| Linux service | Unit, enabled/active, config | Khôi phục config và service state theo runbook | Port/TCP và luồng nghiệp vụ |
| Package/binary | Version/digest, dependencies | Dùng artifact/version cũ có tương thích | App health và tính toàn vẹn |
| Firewall/SSH | Ruleset, đường OOB, quản trị còn sống | Rollback timer, console/OOB hoặc snapshot đã thử | Kết nối từ đúng controller/EE |
| Network device | Running config, route, neighbors | Lệnh đảo ngược/rollback bản địa, có OOB | Neighbor, route, traffic từ điểm phù hợp |
| Database/schema | Schema state, backup và transaction boundary | Restore/migration tương thích với dữ liệu | Kiểm tra dữ liệu và chức năng nghiệp vụ |
| Secrets/AAA | Policy, nguồn secret, quyền, TTL | Quy trình rotate/revoke, khôi phục truy cập được duyệt | Auth và kiểm tra không lộ bí mật |

**Đừng chạy rollback tự động nếu nó có thể gây hỏng dữ liệu hơn tình trạng hiện tại.** Với migration cơ sở dữ liệu, thay đổi ACL hoặc security credential, cần chính sách rollback riêng và người có thẩm quyền quyết định. Đôi khi hành động an toàn nhất là **dừng rollout, cô lập phạm vi và xử lý thủ công**.

### 15.1. Khi nào `rescue` không đủ?

Một số trường hợp:

- Mất SSH/WinRM/network API, không còn kênh chạy task từ xa.
- Controller/EE job bị dừng cứng, mất session hoặc snapshot chỉ lưu trong memory.
- File backup đã lỗi trước thay đổi hoặc không tương thích phiên bản mới.
- Dịch vụ yêu cầu restart nhưng restart có thể phá quorum/availability.
- Schema hoặc dữ liệu đã chuyển đổi theo chiều không thể đảo ngược.
- Kết quả hậu kiểm chưa rõ; job không được phép tự tuyên bố hồi phục.

Phục hồi hệ thống phải được thiết kế theo **threat model và failure mode** của công nghệ cụ thể, không mặc định một mẫu `block/rescue` hoạt động cho mọi tầng.

## 16. Mở rộng từ một host lab sang nhiều máy

Khi đã diễn tập đạt trên một host, có thể thiết kế mở rộng theo batch **trong lab**, thay vì áp dụng cùng lúc:

~~~yaml
- name: Diễn tập có giới hạn phạm vi
  hosts: drill_targets
  serial: 1
  any_errors_fatal: true
  gather_facts: false

  tasks:
    - name: Minh họa bước kiểm tra không thay đổi hệ thống
      ansible.builtin.ping:
~~~

`serial: 1` giới hạn số host trong mỗi batch; `any_errors_fatal` giúp ngừng tiến tới các batch còn lại theo cơ chế Ansible khi gặp lỗi phù hợp. Nó **không hiểu topology/HA** và không tự tạo chính sách dừng khi một lỗi đã được `rescue` xử lý thành công. Trong mẫu `drill.yml`, `fail` cuối nhánh `rescue` cố ý giữ Job failed để biểu thị sự cố và ngừng rollout.

### 16.1. Các gate trước khi tăng phạm vi

1. **Canary:** một host có đường console/OOB và người theo dõi.
2. **Baseline:** mọi host mục tiêu có pre-check tương ứng, không có drift chưa giải thích.
3. **Input:** inventory, biến Jinja2 và loại fault injection được review.
4. **Rollback:** snapshot/đường khôi phục của từng host, không dùng một backup chung cho tất cả.
5. **Post-check:** xác nhận trạng thái chức năng trên từng host, không chỉ tổng Job.
6. **Stop:** một host không đạt thì dừng batch tiếp theo, có người nhận incident.
7. **Evidence:** Job IDs/hostnames/timestamps/checksums và kết quả riêng cho từng host.

Với môi trường production, thực hiện diễn tập lỗi có chủ đích chỉ khi có kế hoạch change, kiểm soát tác động, phương án phục hồi và phê duyệt phù hợp. Bài lab không cấp quyền tạo sự cố trên sản xuất.

## 17. Tích hợp bài diễn tập với CI/CD, AWX và Controller

Trong pipeline, nên tách **apply**, **verify** và **drill evaluation**:

~~~text
Git change + review
        |
        v
Syntax/lint/inventory scope
        |
        v
Lab baseline setup + verify
        |
        v
Fault injection trên đúng host lab
        |
        v
Thu Job status + các bằng chứng pre/post
        |
        v
Đánh giá expected vs actual
       /                      \
    Khớp                    Không khớp
      |                          |
      v                          v
Drill PASS                 Drill FAIL / incident
      |
      v
Ghi báo cáo và reset lab cho lượt tiếp
~~~

**Lưu ý:** job lỗi có chủ đích thường trả exit code khác 0. CI có thể cần một bước **evaluator riêng** đọc Job status, test case ID và bằng chứng để quyết định bài diễn tập đạt, thay vì dùng `ignore_errors: true` nhằm ép mọi playbook xanh. Không nới quy tắc CI production để cho phép một lỗi chưa được đánh giá trôi qua.

Trong AWX/Automation Controller:

- Dùng **Inventory lab** và **Credential lab** riêng; hạn chế quyền Execute của drill template.
- Dùng Project có Git revision đã review, EE có ansible-core/collection phù hợp.
- Gắn Job Template `Prepare Lab`, `Run Drill`, `Verify Recovery` với input/survey được giới hạn.
- Giữ lịch sử Job, event/task, thời điểm và host scope; không đưa secret vào extra vars hoặc stdout.
- Workflow chỉ đi tiếp khi evaluator xác nhận **đúng điều kiện**, không dựa riêng vào success/failure của job tiêm lỗi.

Tùy phiên bản AWX/AAP, vị trí UI, cách gắn EE và API launch khác nhau; cần đối chiếu tài liệu đúng release. **Không dùng quyền System Administrator cho tất cả người tham gia diễn tập.**

## 18. Chẩn đoán nếu kết quả thực tế khác kỳ vọng

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| `prepare.yml` không tạo được thư mục | Thiếu quyền `become`, host không phải Linux, đường dẫn bị policy chặn | Kiểm tra tài khoản lab và quyền trên VM |
| `wait_for_connection` báo unreachable cả khi không tiêm lỗi | Inventory/SSH/key/known_hosts/route sai | Kiểm tra đúng controller/EE, không tắt xác minh host key |
| Cổng 22222 vẫn kết nối được | Lab có SSH listener trên cổng đó hoặc proxy chuyển hướng | Chọn cổng thử đã xác minh đóng, không sửa sshd |
| `template.validate` lỗi cả ở `none` | Thiếu `/bin/sh` hoặc template có vấn đề khác | Kiểm tra candidate render và validator trên VM lab |
| `syntax` không tạo failure mong đợi | Validator không chạy, template không được dùng hoặc input override sai | Xem Job task, `drill_fault`, đường template và message |
| `runtime` không vào `rescue` | Post-check không phát hiện output sai hoặc branch task không chạy | Kiểm tra `after_probe.stdout` và điều kiện `assert` |
| Rollback task báo `ok` nhưng SHA khác | Snapshot sai, tệp bị task khác sửa, metadata/content khác | So snapshot và phạm vi tác động, đánh dấu chưa phục hồi |
| Rollback SHA giống nhưng probe lỗi | Dependency, shell/permission hoặc trạng thái runtime khác | Giữ incident mở, kiểm tra chức năng độc lập |
| Job failed dù recovery verified | Có `ansible.builtin.fail` cố ý trong `rescue` | Đúng cho kịch bản lỗi; evaluator quyết định Drill PASS |
| Không có bằng chứng `always` | Host mất kết nối, job bị kill hoặc task trong always lỗi | Không giả định phục hồi; thu bằng chứng ngoài băng |
| Chạy lại `prepare.yml` làm mất trạng thái cần điều tra | Baseline script bị đặt lại | Chỉ reset lab **sau khi** lưu evidence và kết thúc incident |
| AWX chạy khác CLI | EE, inventory, credential, host key và network khác | Đối chiếu execution node, Git SHA, runtime và input |

### 18.1. Câu hỏi điều tra theo thứ tự

1. Đúng inventory/host và môi trường lab chưa?
2. Lỗi xảy ra **trước hay sau** khi chụp baseline?
3. Có thực sự ghi ứng viên lên tệp đích không, hay đã bị validator chặn?
4. Task nào phát hiện lỗi và điều kiện `assert` nào không đạt?
5. Có bước rollback nào **đã thử** nhưng chưa **được xác minh** không?
6. Final checksum và hành vi cuối là gì? Có kết quả kiểm tra độc lập không?
7. Có tác động ngoài phạm vi trên service, credential, host khác hoặc công việc đồng thời không?
8. Bằng chứng hiện có đủ để reviewer kết luận PASS/FAIL chưa?

## 19. Bài tập mở rộng

1. **Bài 1 — Đối chứng:** dựng VM lab, chạy `prepare.yml` rồi `drill_fault=none` hai lần. Giải thích khác biệt giữa lần đầu và idempotent rerun.
2. **Bài 2 — Lỗi kết nối:** tiêm `ansible_port` sai ở thời điểm launch, ghi message và chứng minh không có thay đổi trên VM; thử lại qua cổng đúng.
3. **Bài 3 — Sai cú pháp:** chạy `drill_fault=syntax` và xác định task validator, trạng thái tệp đích và checksum trước/sau.
4. **Bài 4 — Sai hành vi:** chạy `drill_fault=runtime`; giải thích tại sao `/bin/sh -n` PASS nhưng hậu kiểm FAIL và phục hồi được kích hoạt.
5. **Bài 5 — Lỗi phục hồi:** trong lab riêng, mô phỏng một điều kiện khiến restore không thực hiện được, rồi ghi `recovery_verified=false/unknown`. Không ép pipeline xanh hoặc tự sửa chứng cứ.
6. **Bài 6 — Verify-only:** xây job hậu kiểm riêng, xác nhận stdout `ready` và checksum khớp baseline đã lưu, không thay đổi tệp.
7. **Bài 7 — Evidence:** tạo mẫu hồ sơ gồm drill ID, Git SHA, EE digest, host, timestamp, fault, expected/actual, snapshot checksum, recovery và reviewer.
8. **Bài 8 — Canary:** thiết kế rollout cho bốn VM lab theo `serial: 1`, xác định vì sao phải dừng khi một host có lỗi khác loại.
9. **Bài 9 — Chuyển công nghệ:** mô tả cách chuyển bài diễn tập từ shell script sang Nginx, gồm validator phù hợp, backup và post-check HTTP từ phía người dùng. Không chạy thay đổi Nginx production.
10. **Bài 10 — Bảo mật:** kiểm tra playbook/log không hiển thị SSH private key, Vault password hoặc nội dung cấu hình nhạy cảm; giải thích giới hạn của `no_log`.

## 20. Câu hỏi tự kiểm tra

**Hỏi:** Vì sao diễn tập lỗi kết nối bằng cách override SSH port an toàn hơn việc tắt sshd?

**Đáp:** Vì nó chỉ thay cách controller **thử kết nối**, không làm thay đổi trạng thái SSH thật của máy đích. Bỏ override sẽ khôi phục đường kết nối ban đầu nếu hệ thống vốn khỏe, thay vì phải dùng console để cứu máy bị khóa.

**Hỏi:** Tại sao script hợp cú pháp vẫn cần hậu kiểm chức năng?

**Đáp:** Kiểm tra cú pháp chỉ đánh giá cấu trúc lệnh. Script có thể hợp lệ nhưng in `not-ready`; tương tự cấu hình reverse proxy hợp lệ vẫn có thể trỏ sai upstream hoặc phục vụ sai phiên bản.

**Hỏi:** Có phải `rescue` luôn chạy khi Ansible báo `UNREACHABLE!`?

**Đáp:** Không. `rescue` không bảo đảm xử lý được tình trạng mất kết nối; khi không thể gửi task đến host, rollback qua chính đường SSH đó cũng không khả thi. Cần console/OOB hoặc cơ chế phục hồi độc lập cho tình huống thật.

**Hỏi:** Vì sao cần kiểm tra cả SHA-256 và chức năng sau rollback?

**Đáp:** SHA-256 khớp giúp chứng minh nội dung tệp đã trở về baseline; kiểm tra chức năng cho thấy hành vi tại thời điểm đo đáp ứng yêu cầu. Chỉ một trong hai chưa đủ cho nhiều loại thay đổi thực.

**Hỏi:** `backup: true` có đồng nghĩa hệ thống tự phục hồi khi task thất bại?

**Đáp:** Không. Nó hỗ trợ tạo bản sao trước thay đổi trong những trường hợp phù hợp; việc chọn bản đúng, khôi phục và kiểm tra sau phục hồi cần logic/runbook riêng.

**Hỏi:** Một Job cố ý báo failed có thể tương ứng với diễn tập PASS không?

**Đáp:** Có. Nếu kịch bản yêu cầu phát hiện lỗi, dừng rollout và chứng minh phục hồi, Job thất bại **như thiết kế** có thể là bằng chứng cho thấy guardrail hoạt động. Reviewer phải đánh giá expected/actual thay vì chỉ đổi status thành success.

**Hỏi:** Điều gì cần làm khi task rollback chạy nhưng hậu kiểm không đạt?

**Đáp:** Đánh dấu **phục hồi chưa được xác minh**, giữ sự cố mở, dừng rollout và dùng runbook/đường cứu hộ phù hợp. Không ghi `recovery_verified=true` hoặc tiếp tục deploy.

**Hỏi:** Tại sao không chạy lại `prepare.yml` ngay sau khi thấy fault?

**Đáp:** Vì nó ghi lại baseline và có thể xóa dấu vết cần điều tra. Trước hết phải lưu bằng chứng, xác nhận trạng thái cuối và hoàn tất đánh giá; chỉ reset lab sau đó.

**Ghi nhớ:** Một lần diễn tập Ansible có giá trị không phải vì tạo ra lỗi, mà vì **chứng minh được chuỗi pre-check → phát hiện đúng loại lỗi → dừng tác động → phục hồi có kiểm soát → hậu kiểm độc lập → ghi bằng chứng**. Với lỗi SSH, đừng kỳ vọng `rescue` sửa được host unreachable; với lỗi cấu hình, phải phân biệt validation và chức năng; với rollback, chỉ tuyên bố thành công khi trạng thái cuối được xác minh. Luôn giới hạn fault injection trong lab được cấp phép và giữ credential, inventory, host key cùng dữ liệu bằng chứng an toàn.
