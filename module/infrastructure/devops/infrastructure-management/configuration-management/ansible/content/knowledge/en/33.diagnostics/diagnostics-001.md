# Chọn mức verbosity và thu thập đầu ra có kiểm soát

> **Chương:** Chẩn đoán  
> **Phạm vi module:** `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE` — tự động hóa cấu hình hạ tầng bằng Ansible qua inventory, kết nối, playbook, module và Jinja2; tổ chức roles, collections, bảo vệ bí mật bằng Vault, kiểm tra thay đổi và vận hành nhiều máy nhất quán.

## 1. Tại sao chẩn đoán Ansible cần kiểm soát đầu ra?

Một playbook quản lý Linux chạy trên laptop nhưng thất bại ở AWX với `UNREACHABLE`. Một người đề xuất thêm `-vvvv` và gửi nguyên log lên kênh chat. Điều này có thể thu được dữ liệu hữu ích về SSH, nhưng cũng có thể phát tán hostname nội bộ, đường dẫn SSH key, biến, request body hoặc thông tin nhạy cảm qua hệ thống lưu trữ log.

Mục tiêu của chẩn đoán không phải **in càng nhiều càng tốt**, mà là **thu thập bằng chứng đủ để xác định nguyên nhân với ít tác động và ít dữ liệu nhạy cảm nhất**.

Ansible có nhiều nguồn thông tin để chẩn đoán:

- **Verbosity** qua `-v`, `-vv`, `-vvv`, `-vvvv` làm tăng mức chi tiết thông tin được hiển thị.
- **Task result** và recap: `ok`, `changed`, `failed`, `unreachable`, `skipped`.
- **Inventory và cấu hình có hiệu lực:** host, group, connection plugin, biến và runtime.
- **Callback plugins:** hiển thị stdout, ghi log hoặc chuyển dữ liệu sang hệ thống ngoài.
- **Check/diff mode:** xem trước những thay đổi được module hỗ trợ, đôi khi kèm nội dung nhạy cảm.
- **Hệ thống xung quanh:** SSH/WinRM, cloud API, AWX Job Events, CI logs, service logs và execution environment (EE).

Bài này hướng dẫn chọn verbosity, ghi nhận đầu ra, giữ bí mật và lập **quy trình điều tra có thể tái hiện**.

### Mục tiêu học tập

Sau khi học xong, bạn có thể:

1. Lựa chọn mức verbosity phù hợp với loại lỗi, không bật mức cao nhất theo thói quen.
2. Phân biệt `ansible.builtin.debug`, `ANSIBLE_DEBUG`, verbosity và callback.
3. Đọc recap đúng ý nghĩa, phân biệt lỗi kết nối với lỗi thực thi và task bị bỏ qua.
4. Xác nhận inventory, cú pháp, collection và cấu hình có hiệu lực trước khi chạy thử trên host.
5. Viết playbook chẩn đoán chỉ đọc, giới hạn host và chỉ xuất trường không nhạy cảm.
6. Thu thập log trong vùng lưu trữ hạn chế quyền, không đưa secret vào CI/AWX hoặc ticket.
7. Kết hợp `no_log`, `diff: false`, callback review, Vault và RBAC.
8. Lập báo cáo incident đủ bằng chứng, kiểm thử sau sửa và dọn log đúng retention.

## 2. Chọn mức verbosity từ thấp lên cao

Cờ `-v` hay `--verbose` làm Ansible xuất thêm thông tin. Nhiều chữ `v` tăng mức độ chi tiết; `-vvv` là verbosity level 3.

| Mức | Thông tin thường thấy | Nên dùng khi | Rủi ro/giới hạn |
|---|---|---|---|
| Mặc định | Tên play/task, kết quả và recap | Job thường ngày, lần đầu kiểm tra lỗi | Có thể chưa đủ thông tin về connection |
| `-v` | Một phần task result và diễn giải chi tiết hơn | Lỗi module, biến, trạng thái task | Có thể in metadata hoặc output module |
| `-vv` | Thêm thông tin điều phối/thực thi | Khó hiểu lý do task skip hoặc kết quả | Log nhiều hơn, phải giới hạn phạm vi |
| `-vvv` | Thường cho thêm chi tiết transport, module execution, Python interpreter | SSH, privilege escalation, Python/module transport | Có thể lộ đường dẫn, hostname và dữ liệu runtime |
| `-vvvv` | Chi tiết connection sâu hơn, thường hữu ích với SSH | Lỗi transport khó tái hiện ở lab/canary | Rất nhiều log, không phù hợp bật đại trà |
| Cao hơn `-vvvv` | Mức chuyên sâu tùy bản Ansible và plugin | Chỉ theo yêu cầu điều tra có căn cứ | Không bảo đảm thêm thông tin hữu ích |

**Lưu ý:** không có quy ước bất biến rằng mỗi mức sẽ in đúng cùng loại trường ở mọi bản `ansible-core`. Nội dung còn phụ thuộc connection plugin, callback, module và execution environment.

### 2.1. Quy tắc tăng mức chẩn đoán

~~~mermaid
flowchart TD
    A["Job lỗi: đọc recap mặc định"] --> B{"Đủ biết lớp lỗi?"}
    B -->|Có| C["Sửa nguyên nhân và xác minh"]
    B -->|Chưa| D["Chạy trên lab/canary với -v hoặc -vv"]
    D --> E{"Lỗi transport/kết nối?"}
    E -->|Có| F["Tăng -vvv; cần thiết mới -vvvv"]
    E -->|Không| G["Kiểm tra task/vars/runtime được chọn lọc"]
    F --> H["Lưu bằng chứng tối thiểu, kiểm soát log"]
    G --> H
    H --> C
~~~

Một lượt `-vvv` trên **một** canary phù hợp hơn `-vvvv` trên 500 máy production. Khi đã xác định nguyên nhân, giảm mức verbosity về bình thường.

### 2.2. Ví dụ lệnh giới hạn phạm vi

~~~bash
ansible-playbook \
  -i inventory/lab.yml \
  playbooks/verify.yml \
  --limit lab-app-01.example.net \
  -v

# Chỉ tăng khi cần kiểm tra transport, sau khi đã kiểm soát nơi lưu log.
ansible-playbook \
  -i inventory/lab.yml \
  playbooks/verify.yml \
  --limit lab-app-01.example.net \
  -vvv
~~~

Các hostname ở đây là ví dụ. Nếu `--limit` không khớp host trong inventory hoặc pattern `hosts` của play, playbook không chạy host nào; điều này **khác với SSH thất bại**.

## 3. Phân biệt verbosity, debug task, debug mode và callback

| Cơ chế | Bản chất | Cách dùng đúng |
|---|---|---|
| `-vvv` | Yêu cầu CLI hiển thị nhiều thông tin hơn trong lần chạy | Chỉ bật khi cần chẩn đoán cụ thể |
| `ansible.builtin.debug` | Module trong playbook chủ động in giá trị/thông điệp | Chỉ in allowlist trường được phép công bố |
| `ANSIBLE_DEBUG=1` hoặc `debug = True` | Debug cấp runtime của Ansible | Tránh production: có thể lộ dữ liệu dù có `no_log` |
| `stdout_callback` | Quy định cách xuất kết quả chính | Dùng callback đã kiểm tra bảo mật |
| `callbacks_enabled` | Kích hoạt các callback bổ sung | Review nơi nhận, dữ liệu được gửi và retention |
| `log_path` hoặc `ANSIBLE_LOG_PATH` | Ghi đầu ra Ansible vào file | Chỉ bật với quyền file, vòng đời log được quản lý |

### 3.1. Một task `debug` có thể lộ nhiều hơn `-vvvv`

Đúng khi in dữ liệu đã được phân loại:

~~~yaml
- name: Thông báo chẩn đoán an toàn
  ansible.builtin.debug:
    msg:
      - "Host: {{ inventory_hostname }}"
      - "Kiểm tra kết nối đã hoàn thành."
~~~

Sai trong môi trường có credential:

~~~yaml
# SAI: không sử dụng với biến chứa credential hoặc metadata hạn chế.
- name: In toàn bộ biến trên máy
  ansible.builtin.debug:
    var: hostvars[inventory_hostname]
~~~

`hostvars` có thể có mật khẩu, token, private data, biến đã giải mã từ Vault hoặc thông tin hạ tầng nội bộ. Không in `vars`, `hostvars`, `ansible_facts` hoặc `register` thô lên kênh chung nếu chưa xác định nội dung.

### 3.2. `ANSIBLE_DEBUG` nguy hiểm hơn một mức `-v`

Debug mode ở cấp controller có thể xuất thông tin chi tiết vượt ngoài bảo vệ đầu ra thông thường. Tài liệu Ansible cảnh báo debug mode có thể làm rò rỉ dữ liệu nhạy cảm ngay cả với `no_log`. Đừng bật `ANSIBLE_DEBUG=1` trong production chỉ để lấy thêm dòng.

Nếu buộc phải điều tra sâu, sử dụng dữ liệu giả trong lab cô lập, có người phê duyệt, giới hạn thời gian, bảo vệ log và dọn bản sao theo quy định.

### 3.3. Callback điều khiển kênh phát tán

Stdout callback biến task results thành dòng terminal. Callback bổ sung có thể gửi dữ liệu vào hệ thống chat, monitoring, file JSON hoặc ứng dụng quản lý Job Events. Một playbook có callback khác nhau trên developer, CI và AWX có thể tạo **các bản log khác nhau**.

Xem cấu hình có hiệu lực trên controller/EE:

~~~bash
ansible --version
ansible-config dump --only-changed
ansible-doc -t callback -l
~~~

`ansible-config dump --only-changed` giúp tìm cài đặt khác mặc định, nhưng kết quả có thể chứa đường dẫn và metadata nội bộ; chỉ lưu ở nơi được phép. Không giả định rằng chỉ vì terminal không in bí mật thì callback tùy biến hoặc hệ thống ngoài cũng không nhận bí mật.

## 4. Hiểu recap trước khi sửa playbook

Ví dụ một lần chạy:

~~~text
PLAY RECAP **********************************************************
lab-app-01.example.net : ok=5 changed=0 unreachable=0 failed=0 skipped=1
lab-app-02.example.net : ok=1 changed=0 unreachable=1 failed=0 skipped=0
~~~

| Trạng thái | Nghĩa chính | Hướng điều tra |
|---|---|---|
| `ok` | Task hoàn thành, không báo thay đổi | Xác nhận desired state bằng `verify` |
| `changed` | Task báo có thay đổi | Kiểm tra input, idempotence, drift và handler |
| `failed` | Task chạy/đánh giá nhưng không đáp ứng điều kiện | Đọc `msg`, `rc`, stderr được phép |
| `unreachable` | Controller không thể kết nối/duy trì kết nối tới host | Kiểm tra DNS, SSH, WinRM, auth, firewall |
| `skipped` | Task không thực thi bởi `when`, tags hoặc điều kiện | Kiểm tra biểu thức và precedence của biến |
| `ignored` hoặc `rescued` | Lỗi đã bỏ qua/xử lý bằng cơ chế playbook | Không mặc định coi kết quả là đúng |

Một Job báo `Successful` nhưng không chọn được host hoặc bỏ qua tất cả task cần thiết **không chứng minh ứng dụng đã được cấu hình đúng**. Cần đọc Host Summary, từng task và kiểm tra trạng thái cuối.

### 4.1. Hai lỗi nhìn giống nhưng có nguyên nhân khác

**Lỗi kết nối:**

~~~text
fatal: [lab-app-01.example.net]: UNREACHABLE!
    => SSH authentication failed
~~~

**Lỗi module sau khi kết nối:**

~~~text
fatal: [lab-app-01.example.net]: FAILED!
    => Permission denied writing /etc/demo-app/app.conf
~~~

Đối với `UNREACHABLE`, kiểm tra transport, hostname, SSH key, WinRM endpoint và permission truy cập. Với `FAILED`, xem module, file permission, `become`, biến và trạng thái hệ điều hành; tăng lên `-vvvv` không nhất thiết có giá trị.

### 4.2. Bảng chọn phép thử theo loại lỗi

| Triệu chứng | Bước đọc trước | Khi cần verbosity |
|---|---|---|
| YAML lỗi parse | `--syntax-check` | Hiếm khi cần hơn `-v` |
| `no hosts matched` | `--list-hosts`, inventory graph | Kiểm tra inventory plugin nếu còn mơ hồ |
| `couldn't resolve module/action` | FQCN, collection path trong EE | `-v`/`-vv` sau khi xác minh version |
| SSH timeout/auth lỗi | DNS, port, user/credential, host key | `-vvv` trên một host |
| WinRM 401 hoặc TLS lỗi | WinRM listener, cert, NTLM/Kerberos policy | `-vvv` kèm log được kiểm soát |
| `ModuleNotFoundError` | Python nơi module thực sự chạy | `-vv` để biết interpreter, EE |
| API `AccessDenied` | IAM/RBAC, account, role, region | Cloud audit log quan trọng hơn thêm `v` |
| Task bị skip | `when`, tags, host/group vars | `-vv` nếu cần xem điều kiện |
| Service restart lặp | changed result và notify/handler | `-v` rồi diff an toàn |
| CI chạy khác developer | Git commit, EE digest, config, credentials | `-v` sau khi đối chiếu môi trường |

## 5. Quy trình điều tra từ ít tác động đến nhiều thông tin

Nên thực hiện lần lượt:

### Bước 1: inventory và tập host

~~~bash
ansible-inventory -i inventory/lab.yml --graph

ansible-playbook \
  -i inventory/lab.yml \
  playbooks/verify.yml \
  --list-hosts \
  --limit lab-app-01.example.net
~~~

`--list-hosts` không chạy task cấu hình trên managed node, nhưng **dynamic inventory plugin vẫn có thể gọi API cloud** để lấy danh sách host. Cấp quyền API đọc phù hợp, không coi bước này hoàn toàn không có tương tác ngoài.

Tránh đưa nguyên `ansible-inventory --list` hay `--host` vào ticket công khai: host vars có thể chứa dữ liệu nội bộ hoặc bí mật.

### Bước 2: cú pháp và khả năng phân giải module

~~~bash
ansible-playbook \
  -i inventory/lab.yml \
  playbooks/verify.yml \
  --syntax-check

ansible-doc -t module ansible.builtin.ping
ansible-galaxy collection list
~~~

`--syntax-check` phát hiện nhiều lỗi cú pháp/cấu trúc nhưng không chứng minh tài khoản SSH có quyền, thư viện cloud SDK tồn tại hoặc host đang hoạt động. Nếu job chạy trong EE, phải kiểm tra **collection và Python bên trong EE**, không chỉ laptop.

### Bước 3: cấu hình runtime

~~~bash
ansible --version
ansible-config dump --only-changed
~~~

So sánh Ansible version, Python interpreter, `ansible.cfg`, collections path, inventory, connection plugin, environment variables và EE digest. Cùng một commit có thể chạy khác nhau khi môi trường thực thi không giống nhau.

### Bước 4: connection trên canary

~~~bash
ansible \
  -i inventory/lab.yml \
  lab-app-01.example.net \
  -m ansible.builtin.ping \
  -v
~~~

`ansible.builtin.ping` không phải ICMP ping; nó kiểm tra Ansible thực thi được module Python trên máy Linux. Đối với Windows có thể dùng `ansible.windows.win_ping` cùng kết nối WinRM/PSRP phù hợp. Nếu ping Ansible thất bại, xem error class trước khi tăng mức verbosity.

### Bước 5: kiểm tra thay đổi sau khi thu đủ dữ kiện

~~~bash
# playbooks/configure.yml là ví dụ một playbook cấu hình chưa tạo trong bài.
ansible-playbook \
  -i inventory/lab.yml \
  playbooks/configure.yml \
  --limit lab-app-01.example.net \
  --check --diff -v
~~~

`--check` chỉ mô phỏng các module hỗ trợ; `--diff` có thể hiển thị nội dung cấu hình, password hoặc token. Với task xử lý secret, nên dùng `no_log: true` và `diff: false` đúng nơi, hạn chế log và chạy thật trên canary theo quy trình thay đổi sau khi đã review.

## 6. Playbook chẩn đoán chỉ đọc, có thể chạy lại

Thiết kế một playbook riêng giúp tách **kiểm tra điều kiện** khỏi **thao tác sửa hạ tầng**. Ví dụ các host Linux lab có kết nối SSH hợp lệ.

### 6.1. Cấu trúc

~~~text
ansible-diagnostics/
├── inventory/
│   └── lab.yml
└── playbooks/
    └── verify.yml
~~~

~~~yaml
# inventory/lab.yml
---
all:
  children:
    lab_linux:
      hosts:
        lab-app-01.example.net:
        lab-app-02.example.net:
~~~

Hostname chỉ để minh họa. Kết nối, SSH key và secret phải được cấp từ inventory quản lý/credential store, không hardcode.

### 6.2. Kiểm tra connection, identity và metadata file

~~~yaml
# playbooks/verify.yml
---
- name: Kiểm tra read-only trên Linux lab
  hosts: lab_linux
  gather_facts: false

  vars:
    diagnostic_config_path: /etc/demo-app/app.conf

  tasks:
    - name: Xác minh khả năng thực thi Ansible module
      ansible.builtin.ping:

    - name: Đọc user đang thực thi task
      ansible.builtin.command:
        argv:
          - /usr/bin/id
          - -un
      register: diagnostic_identity
      changed_when: false

    - name: Kiểm tra metadata file, không đọc nội dung
      ansible.builtin.stat:
        path: "{{ diagnostic_config_path }}"
        get_checksum: false
        get_mime: false
      register: diagnostic_config_stat

    - name: Tóm tắt những trường đã cho phép hiển thị
      ansible.builtin.debug:
        msg:
          - "Host: {{ inventory_hostname }}"
          - "Identity: {{ diagnostic_identity.stdout | trim }}"
          - "Config exists: {{ diagnostic_config_stat.stat.exists | bool }}"
          - >-
            Config mode:
            {{ diagnostic_config_stat.stat.mode | default('not-present') }}
~~~

`changed_when: false` ở task `command` hợp lý vì `id -un` chỉ đọc user; không đặt `changed_when: false` để che task thực sự tạo/thay đổi cấu hình. `stat` kiểm tra tồn tại/mode mà không đọc nội dung cấu hình. `debug` không in toàn bộ `diagnostic_config_stat` hoặc `hostvars`.

Dữ liệu về hostname, username và mode cũng có thể là thông tin nội bộ. **Tính “an toàn” của allowlist phải được quyết định theo chính sách tổ chức**, không chỉ vì chúng không phải mật khẩu.

Chạy:

~~~bash
ansible-playbook \
  -i inventory/lab.yml \
  playbooks/verify.yml \
  --limit lab-app-01.example.net \
  -v
~~~

Với Windows, không sao chép `/usr/bin/id` hoặc Python ping; dùng `ansible.windows.win_ping`, `win_command: whoami` và metadata Windows phù hợp.

## 7. Thu thập stdout/stderr vào nơi có quyền hạn chế

Trong CI và AWX, log thường được lưu lại mặc định. Trên controller CLI, có thể cần chủ động ghi kết quả để phân tích; phải quản lý **nơi lưu, quyền file, thời hạn và người xem**.

### 7.1. Thu bằng shell trong lab, không dùng credential thật

~~~bash
# Ví dụ Bash trên controller lab. Không dùng cho job production chứa secret thật.
umask 077
LOG_DIR="$(mktemp -d /tmp/ansible-diag.XXXXXX)"
printf 'Log directory: %s\n' "$LOG_DIR"

ansible-playbook \
  -i inventory/lab.yml \
  playbooks/verify.yml \
  --limit lab-app-01.example.net \
  -vv \
  > "$LOG_DIR/playbook-output.log" 2>&1

rc=$?
printf 'Ansible exit code: %s\n' "$rc"
~~~

`umask 077` hạn chế quyền file mới; `mktemp -d` tạo thư mục mới khó đoán, thường có mode `0700`. Vẫn phải kiểm tra quyền filesystem, mount, backup và nơi log được chuyển tiếp.

**Redirect không tự che bí mật.** `> logfile 2>&1` chỉ ghi toàn bộ stdout và stderr sang file. Nếu task/callback có dữ liệu nhạy cảm, chúng vẫn nằm trong file ấy.

### 7.2. Một gói bằng chứng tối thiểu

| Thành phần | Cần có | Tránh thu thập |
|---|---|---|
| Phạm vi | Môi trường, canary, host/group và Limit | Toàn bộ inventory không liên quan |
| Mã và runtime | Git revision, playbook path, EE digest, Ansible/collection version | Toàn bộ workspace hoặc credential file |
| Triệu chứng | Lỗi đầu tiên, task, `rc`, thời gian, recap | Full request/response có secret |
| Cấu hình liên quan | Connection plugin, Python, tài liệu config đã lọc | `hostvars`, raw `register`, Vault plaintext |
| Kết quả | Điều kiện đã kiểm chứng, lần chạy sau khi sửa | Các dòng debug không liên quan |
| Quản trị log | Người sở hữu, quyền đọc, retention, vị trí lưu | Public link hoặc file gửi chat rộng |

Mẫu biên bản:

~~~text
Incident: INC-EXAMPLE-001 (minh họa)
Environment: lab
Target: lab-app-01.example.net
Playbook: playbooks/verify.yml
Git revision: <commit thực tế>
EE digest: <digest thực tế>
Verbosity: -vv
Failure class: UNREACHABLE
Observation: SSH authentication rejected before any application task.
Evidence: sanitized transport error; no credential included.
Owner: Platform on-call
Next action: kiểm tra SSH account/key/host policy trên kênh được ủy quyền.
~~~

Đây là mẫu, **không phải kết quả thật** đã được chạy trong bài. Khi chia sẻ bằng chứng, ưu tiên **trích những trường được phép công bố** thay vì đưa raw log cho mọi người rồi dùng regex che từ “password”.

### 7.3. Tránh có nhiều bản log không quản lý

Một lần chạy có thể đồng thời xuất hiện ở:

- Terminal hoặc file do shell redirect.
- `log_path` hoặc `ANSIBLE_LOG_PATH` của Ansible.
- CI stdout/stderr, artifacts và build archives.
- AWX/Automation Controller Job Events.
- Callback JSON/HTTP/syslog hoặc collector bên ngoài.
- Log của SSH/WinRM/ứng dụng trên managed node.

Nếu bật `log_path` và redirect terminal, bạn có thể có **hai bản log**. Callback thêm bên thứ ba lại nhân bản dữ liệu. Trước khi bật, xác định rõ retention, quyền truy cập, encryption, chuyển tiếp và quy trình xóa/rotate.

Cấu hình minh họa:

~~~ini
# ansible.cfg - không yêu cầu bật log_path trong mọi môi trường
[defaults]
stdout_callback = default
display_args_to_stdout = False

# Chỉ bật nếu filesystem/retention đã được quản lý.
# log_path = /var/log/ansible/diagnostics.log
~~~

Đừng đặt log vào repository Git, thư mục dễ đọc công khai hoặc hệ thống chia sẻ không giới hạn người xem.

## 8. Bảo vệ bí mật khi tăng verbosity

Vault mã hóa secret trong file; khi task chạy, Ansible giải mã để sử dụng. Secret có thể đi qua biến, module arguments, response, `register`, `debug`, callback, diff, command line, log hoặc script trên host.

### 8.1. Task có secret phải được che đúng nơi

~~~yaml
- name: Kiểm tra API qua token từ nguồn bảo mật
  ansible.builtin.uri:
    url: https://api.example.invalid/v1/health
    method: GET
    headers:
      Authorization: "Bearer {{ service_api_token }}"
    status_code: 200
    return_content: false
  delegate_to: localhost
  register: api_result
  no_log: true
  changed_when: false

- name: Chỉ kiểm tra status mà không in response
  ansible.builtin.assert:
    that:
      - api_result.status | default(0) | int == 200
    fail_msg: "API chưa đạt trạng thái mong đợi."
~~~

`api.example.invalid` là endpoint giả. `no_log: true` giúp che output của **task gắn cờ**, nhưng **không xóa kết quả `register`**. Nếu task sau `debug: var=api_result`, dữ liệu vẫn có thể lộ. Giữ toàn bộ luồng biến nhạy cảm được kiểm soát.

Với task render file chứa mật khẩu, có thể giảm rủi ro diff:

~~~yaml
# Ví dụ thay đổi trạng thái - KHÔNG thuộc playbook verify.yml read-only.
- name: Ghi cấu hình bí mật vào máy đích
  ansible.builtin.template:
    src: app-secrets.conf.j2
    dest: /etc/demo-app/app-secrets.conf
    owner: root
    group: root
    mode: "0600"
  no_log: true
  diff: false
~~~

Cần quyền nâng đặc quyền, thư mục tồn tại, nguồn secret hợp lệ và quy trình triển khai thực tế. `no_log` và `diff: false` **không bảo vệ file trên host**; owner/mode, ACL, backup và quyền hệ điều hành vẫn phải được thiết kế.

### 8.2. Danh sách thao tác cần tránh

- `debug: var=hostvars` hoặc `debug: var=register_result` chứa dữ liệu chưa phân loại.
- In token hoặc password trong tên task, `loop_control.label`, URL, `fail_msg` hay log ứng dụng.
- Đưa password thật trực tiếp qua `-e 'password=...'` trên CLI.
- Bật `ANSIBLE_DEBUG=1` trong production rồi tin rằng `no_log` đủ bảo vệ.
- Dùng `--check --diff` trên secret template mà không có `diff: false` và kiểm soát output.
- Bật callback ghi full task result hoặc host variables lên service ngoài.
- Ghi bí mật qua `set_fact cacheable: true`: cache có thể tồn tại sau job.
- Tắt SSH host-key checking hoặc TLS certificate verification để né lỗi kết nối.

Ngay cả khi log không có mật khẩu, IP nội bộ, account name, repository URL và package version có thể là metadata hạn chế quyền truy cập. Phải phân loại output theo chính sách, không chỉ theo việc nó có chuỗi `password` hay không.

## 9. CI, AWX/Controller và Execution Environment

### 9.1. Khi CI lỗi mà máy developer chạy được

So sánh:

1. Git revision và playbook/role version thực tế.
2. EE image digest và version Ansible/collections/Python SDK.
3. `ansible.cfg`, environment variables, callback settings.
4. Inventory source, nhóm máy, Limit và variables.
5. Nguồn credential: SSH agent, Vault password client, cloud identity và CA trust.
6. Network route/proxy/DNS, quyền trên host hoặc API.
7. Cơ chế thu log và verbosity của runner.

Nếu module cloud chạy trên `localhost` trong EE, SDK như `boto3` có thể phải nằm **trong EE**. Nếu `ansible.builtin.ping` tới Linux host báo thiếu Python, cần kiểm tra **managed node**. Tăng verbosity giúp thấy interpreter/connection, nhưng không thay thế xác định module chạy ở đâu.

### 9.2. Trong AWX/Automation Controller

Một Job Template thường định nghĩa Project, Inventory, Credentials, EE, Playbook, Limit và Verbosity. Khi xem một Job thất bại:

| Trường Job | Điều cần xác minh |
|---|---|
| Template và Job Type | Run hay Check, Verbosity có bị tăng không? |
| Project / SCM revision | Đúng commit được review không? |
| Execution Environment | Image có đúng collection/SDK, digest được ghi lại không? |
| Inventory / Limit | Host có được chọn thật không? |
| Credentials | Đúng loại credential và quyền tối thiểu không? |
| Job Events / stdout | Task lỗi đầu tiên, recap và status là gì? |
| RBAC / retention | Ai có thể xem/tải log, chúng nằm trong kho nào? |

Thay verbosity của Template có thể tác động **các Job khởi chạy sau**, không thay đổi output đã lưu của Job cũ. Trong production, cân nhắc template chẩn đoán riêng, limit canary và permission tương ứng thay vì tăng mức cho mọi đợt deploy.

### 9.3. Callback và output trong EE

Stdout callback local và callback AWX/Runner có thể khác nhau. Nếu chỉ xem terminal trên laptop, bạn có thể bỏ sót đường xuất từ callback trên controller. Khi lỗi chỉ có trong AWX:

- Kiểm tra callback và event collection thực sự được bật.
- Review `no_log` trên task nhận hoặc tiêu thụ bí mật.
- Không yêu cầu mọi người chia sẻ “Download All Job Events” thô.
- Thu bằng chứng đã lọc và giới hạn người truy cập.
- Nếu EE cần sửa dependency, thay đổi image definition rồi rebuild/test, không `pip install` thủ công trong container đang chạy.

## 10. Chọn mức thu thập theo triệu chứng

| Triệu chứng | Hành động ưu tiên | Verbosity nên thử | Không nên làm |
|---|---|---|---|
| YAML không parse | `--syntax-check` và dòng lỗi | Mặc định, có thể `-v` | Bật `-vvvv` để sửa dấu cách |
| Inventory không chọn host | `--list-hosts`, `--graph` | Thấp | Tự thay credential SSH |
| SSH authentication failed | Kiểm tra user/key/policy canary | `-vvv` nếu thiếu chi tiết | Tắt host key checking |
| Timeout kết nối | DNS, routing, firewall/port | `-vvv` trên một host | Mở firewall toàn mạng |
| WinRM 401/cert | Kiểm tra WinRM listener, TLS, NTLM/Kerberos | `-vv` tới `-vvv` | Tắt TLS verify để thử production |
| Missing module/collection | Kiểm tra FQCN và EE | `-v`/`-vv` | Cài nhầm SDK chỉ trên laptop |
| Task permission denied | Phân quyền trên host và `become` | `-v`/`-vv` | Chạy mọi task bằng root |
| Task luôn changed | Đọc `changed_when`, template, handler | `-v`/`-vv` | Ép mọi task `changed_when: false` |
| Cloud API AccessDenied | IAM/RBAC/role/account | Thấp, kèm cloud audit | Gắn quyền Administrator |
| Đã nghi ngờ lộ secret | Khoanh vùng/thu hồi và đánh giá | **Không tăng** trước xử lý | Chia sẻ raw log thêm |

## 11. SOP chia sẻ, bảo quản và xử lý log

~~~mermaid
flowchart TD
    A["Xác định câu hỏi chẩn đoán"] --> B["Xác nhận quyền + phạm vi canary"]
    B --> C["Thu output tối thiểu"]
    C --> D["Nếu chưa đủ, tăng verbosity có kiểm soát"]
    D --> E["Lọc và review bằng chứng"]
    E --> F["Lưu trong kho RBAC/retention"]
    F --> G["Sửa lỗi và xác minh lại"]
    G --> H["Trả cấu hình log về bình thường"]
~~~

### 11.1. Trước khi thu

- Xác định incident owner, host và môi trường được phép thao tác.
- Quyết định rõ câu hỏi: connection, module, variables, inventory, trạng thái thực hay tính idempotent?
- Xác minh Job có secret hay không, callback đang bật và `log_path` có được dùng không.
- Chọn verbosity nhỏ nhất đủ trả lời câu hỏi.
- Xác định nơi lưu, thời hạn, quyền truy cập và người review log.

### 11.2. Trong lúc thu

- Chỉ chạy `--limit` trên canary; với cloud API ở `localhost` phải giới hạn **resource scope tại module/IAM**, không chỉ host.
- Ưu tiên `ansible.builtin.ping`, `stat`, `command` read-only và assertion có đầu ra an toàn.
- Không chạy thay đổi thật nếu chưa được duyệt; `--check` không phải bảo đảm tuyệt đối.
- Tránh in raw result, hostvars, credential, request/response hoặc output script có dữ liệu không phân loại.
- Ghi Git revision, EE digest, version và loại lỗi để có thể tái hiện.

### 11.3. Sau khi thu

- Tạo bản tóm tắt sanitized thay vì chia sẻ raw logs.
- Kiểm tra callback, CI artifact, AWX Job Events và các bản sao đã chuyển tới hệ thống ngoài.
- Nếu phát hiện lộ credential thật, cô lập truy cập, rotate/vô hiệu hóa tại nguồn, đánh giá audit và phối hợp an ninh.
- Chạy lại verify sau sửa, đưa lỗi vào kiểm thử CI/Molecule nếu phù hợp.
- Trả verbosity và callback production về trạng thái chuẩn, xử lý log tạm đúng retention; không xóa bằng chứng đang giữ cho điều tra.

### 11.4. Checklist một báo cáo có chất lượng

| Câu hỏi | Kết quả cần có |
|---|---|
| Lỗi gì, ở lớp nào? | Nêu đúng `UNREACHABLE`/`FAILED`/`SKIPPED` và task |
| Host nào đã thực thi? | Inventory + playbook host pattern + Limit |
| Mã và runtime là bản nào? | Commit, EE digest, version collection |
| Bằng chứng có đủ không? | Có lỗi cụ thể, không đính kèm hàng nghìn dòng vô ích |
| Đã phân loại dữ liệu chưa? | Không lộ secret/metadata cấm chia sẻ |
| Log có bản sao ở đâu? | Terminal, CI, AWX, callback và retention |
| Cách xác minh sau sửa? | Kết quả read-only/canary mới nhất, không tạo drift |

## 12. Bài tập thực hành

**Bối cảnh:** Role triển khai ứng dụng hoạt động trên developer, nhưng Job Template AWX thất bại với `UNREACHABLE` ở một trong hai máy Linux. Inventory production có nhiều host; một task dùng password từ Vault. Một thành viên đề xuất bật `-vvvv` toàn bộ production rồi gửi log cho vendor.

### Yêu cầu

1. Lập bảng các mức `-v`, `-vv`, `-vvv` và `-vvvv`, nêu tác dụng và rủi ro.
2. Phản biện đề xuất bật verbosity sâu trên toàn production; xác định phạm vi canary thích hợp.
3. Tạo inventory và playbook `verify.yml` từ mục 6. Dùng hostname/user lab đã được cho phép.
4. Chạy `ansible-inventory --graph`, `--list-hosts`, `--syntax-check`; ghi rõ mỗi lệnh chứng minh gì và không chứng minh gì.
5. Chạy `verify.yml` trên một host với `-v`; đọc `ok/changed/failed/skipped`.
6. Giả lập lỗi key hoặc username trong lab, chỉ tăng `-vvv` trên host đó và xác định auth failure so với network timeout.
7. Xem `ansible-config dump --only-changed` và callback; nêu vì sao log CI/AWX khác terminal developer.
8. Với task dùng token, áp dụng `no_log: true`, tránh `debug` raw `register`; đặt `diff: false` khi render secret template.
9. Dùng `umask 077` và `mktemp -d` thu output thử trong thư mục riêng. Kiểm tra quyền, metadata, retention.
10. Viết biên bản chỉ chứa class lỗi, host được phép, revision, EE digest và trích lỗi đã review.
11. Với trường hợp `changed=0` nhưng file sai, thêm `stat`/`assert` và giải thích vì sao recap chưa đủ.
12. Mô tả kiểm tra trước khi chạy `--check --diff` và canary Run cho playbook thay đổi.
13. Nếu thực sự cần debug mode sâu cấp Ansible, xác định thủ tục approval, lab cô lập và cách ngăn lộ.

### Câu hỏi kiểm tra

- Verbosity khác `ansible.builtin.debug` ở đâu?
- Vì sao `ANSIBLE_DEBUG=1` có rủi ro khác `-vv`?
- Lỗi `UNREACHABLE` có cùng nguyên nhân với `FAILED` không?
- `--list-hosts` có hoàn toàn không tương tác hệ thống ngoài khi inventory động lấy cloud API?
- `no_log: true` có xóa giá trị trong `register` không?
- Vì sao không in mọi biến trong `hostvars`?
- `--check --diff` có mặc nhiên an toàn với mật khẩu trong Jinja2 template?
- Khi CI và developer cùng mã nhưng khác output, cần so sánh những gì ngoài verbosity?
- Một file log mode `0600` có được chia sẻ không hạn chế hoặc giữ mãi mãi không?

**Tiêu chí đạt:** chọn mức verbosity phù hợp, khoanh vùng lỗi bằng lệnh ít tác động, có playbook read-only, lưu log an toàn và review trước khi chia sẻ, bảo vệ secret qua debug/register/callback/diff, đọc đúng recap và xác minh sửa lỗi trên canary.

## 13. Tổng kết và tài liệu tham khảo

**Verbosity giúp nhìn rõ hơn, nhưng không tự xác định đúng nguyên nhân và không bảo vệ dữ liệu.** Hãy đọc recap trước, xác minh inventory và cú pháp, chỉ sau đó tăng verbosity theo loại lỗi và trên phạm vi nhỏ nhất. Kết hợp output với kiến thức về connection plugin, EE, collection, Python, credential và trạng thái host.

Việc **thu thập đầu ra có kiểm soát** là một phần của vận hành Ansible an toàn: chỉ xuất dữ liệu cần thiết, bảo vệ bí mật bằng Vault/credential manager và `no_log`, review callback, hạn chế CI/AWX log, quản lý retention và chứng minh kết quả sau sửa. Cách làm này hỗ trợ cùng một quy trình chẩn đoán nhất quán trên nhiều máy mà không tạo thêm sự cố bảo mật.

**Tài liệu chính thức để đối chiếu theo phiên bản triển khai:**

- [Ansible — ansible-playbook CLI](https://docs.ansible.com/ansible/latest/cli/ansible-playbook.html): `-v`, `--limit`, `--list-hosts`, `--syntax-check`, `--check` và `--diff`.
- [Ansible — Logging Ansible output](https://docs.ansible.com/ansible/latest/reference_appendices/logging.html): `log_path`, `no_log` và bảo vệ output.
- [Ansible — Configuration Settings](https://docs.ansible.com/ansible/latest/reference_appendices/config.html): `ANSIBLE_DEBUG`, callbacks và `display_args_to_stdout`.
- [Ansible — Callback plugins](https://docs.ansible.com/ansible/latest/plugins/callback.html): stdout và callback bổ sung.
- [Ansible — Error handling in playbooks](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_error_handling.html): `changed_when`, `failed_when`, `ignore_errors` và `rescue`.

