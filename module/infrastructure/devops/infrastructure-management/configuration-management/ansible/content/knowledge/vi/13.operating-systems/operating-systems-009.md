# Chỉ dùng shell khi cần cơ chế shell và kiểm soát dữ liệu đầu vào

Trong tự động hóa hệ điều hành với Ansible, nhiều tác vụ có thể thực hiện bằng module chuyên biệt như `package`, `service`, `file`, `user` hoặc `copy`. Khi cần gọi một chương trình có sẵn trên máy đích, ta có thể dùng `ansible.builtin.command`. Chỉ khi công việc thật sự cần tính năng của shell như pipe, chuyển hướng, biến môi trường theo cú pháp shell, globbing hoặc ghép lệnh, mới nên cân nhắc `ansible.builtin.shell`.

Khác biệt này ảnh hưởng trực tiếp đến độ an toàn. Shell diễn giải chuỗi lệnh trước khi chạy; nếu dữ liệu đầu vào không đáng tin được ghép vào chuỗi, ký tự đặc biệt có thể làm thay đổi câu lệnh và dẫn đến thực thi ngoài ý muốn. Vì vậy, nguyên tắc là **ưu tiên module chuyên biệt, sau đó là command với danh sách tham số, và chỉ dùng shell khi có lý do rõ ràng**.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt module `command` và `shell` trong cách xử lý lệnh trên máy POSIX.
- Chọn module chuyên biệt hoặc `command`/`argv` trước khi viết shell command.
- Nhận diện shell metacharacters, rủi ro chèn lệnh và cách quote dữ liệu bằng Jinja2 `quote`.
- Sử dụng `stdin`, `chdir`, `executable`, `creates`, `removes`, `changed_when` và `failed_when` đúng mục đích.
- Hiểu giới hạn idempotency và check mode đối với lệnh tùy ý.
- Thực hành trên localhost để quan sát khác biệt mà không thay đổi hệ thống.

## 1. Thứ tự lựa chọn khi cần thực thi trên hệ điều hành

Ansible cung cấp nhiều module mô tả trạng thái mong muốn. Hãy chọn theo thứ tự ưu tiên:

1. **Module chuyên biệt:** dùng `ansible.builtin.package` để quản lý gói, `service` để quản lý dịch vụ, `file` để quản lý tệp/thư mục, `user` để quản lý người dùng. Các module này hiểu trạng thái mong muốn và thường hỗ trợ idempotency tốt hơn.
2. **`ansible.builtin.command`:** dùng khi phải gọi một chương trình cụ thể nhưng không cần shell diễn giải biểu thức.
3. **`ansible.builtin.shell`:** chỉ dùng khi công việc cần cú pháp hoặc tính năng của shell.

| Nhu cầu | Lựa chọn phù hợp | Vì sao |
| --- | --- | --- |
| Đảm bảo gói `nginx` đã cài | `ansible.builtin.package` | Module quản lý trạng thái gói, không phải tự viết lệnh cài đặt theo distro. |
| Đảm bảo dịch vụ đang chạy | `ansible.builtin.service` | Khai báo trạng thái dịch vụ mong muốn. |
| Tạo thư mục và đặt mode | `ansible.builtin.file` | Quản lý thuộc tính tệp trực tiếp. |
| Chạy `id -un` hoặc `uname -s` | `ansible.builtin.command` | Chỉ cần chạy chương trình với các đối số tường minh. |
| Chạy `printf ... | grep ...` | `ansible.builtin.shell` | Cần pipe do shell xử lý. |
| Chuyển hướng output `>` hoặc dùng command substitution | Cân nhắc module chuyên biệt; nếu không thể thì `shell` | Đây là cú pháp của shell. |

Ví dụ quản lý dịch vụ:

```yaml
- name: Dam bao nginx dang chay
  ansible.builtin.service:
    name: nginx
    state: started
  become: true
```

Đoạn play trên khai báo trạng thái dịch vụ. Không cần gọi `systemctl start nginx` bằng `shell` để có cùng mục tiêu. Module `service` có thể làm việc với hệ thống init được hỗ trợ và báo thay đổi theo trạng thái thực tế.

## 2. Khác biệt giữa `command` và `shell`

### 2.1. `command`: chạy chương trình, không diễn giải shell

`ansible.builtin.command` chạy chương trình trên máy đích, truyền tham số trực tiếp. Module không dùng shell để diễn giải pipe, chuyển hướng, phép thay thế lệnh hoặc globbing.

```yaml
- name: Xem kernel tren may dich
  ansible.builtin.command:
    argv:
      - uname
      - -r
  register: kernel_version
  changed_when: false

- name: In kernel version
  ansible.builtin.debug:
    msg: "{{ kernel_version.stdout }}"
```

`argv` là list các đối số. Ví dụ trên truyền `-r` như một tham số của chương trình `uname`, không cần shell tách chuỗi. Đây là cách nên ưu tiên khi dữ liệu đầu vào được đưa vào lệnh.

### 2.2. `shell`: dùng khi cần shell diễn giải cú pháp

`ansible.builtin.shell` chạy câu lệnh thông qua shell trên máy đích; mặc định thường là `/bin/sh`. Vì vậy, pipe, redirect, variable expansion, command substitution và một số glob pattern được shell diễn giải:

```yaml
- name: Dem so dong cua cac file log bang pipe
  ansible.builtin.shell: "find /var/log -type f -name '*.log' | wc -l"
  register: log_file_count
  changed_when: false
```

Lý do dùng `shell` ở đây là cần nối output của `find` vào `wc` bằng pipe. Tuy nhiên, nếu có module chuyên biệt hoặc chương trình có thể nhận đối số trực tiếp để làm việc tương tự, hãy đánh giá lựa chọn đó trước.

### 2.3. So sánh nhanh

| Đặc điểm | `command` | `shell` |
| --- | --- | --- |
| Shell interpretation | Không | Có |
| Pipe `|` | Không được xử lý như pipe | Có |
| Redirect `>`, `2>` | Không | Có |
| Variable expansion | Không theo shell | Có |
| Command substitution | Không | Có |
| Globbing `*.log` | Không tự mở rộng như shell | Có |
| Dạng tham số | Ưu tiên `argv` hoặc `cmd` | Chuỗi lệnh, có thể có `cmd` |
| Rủi ro chèn lệnh do dữ liệu ghép chuỗi | Thấp hơn nếu truyền `argv` đúng cách | Cao hơn vì shell phân tích chuỗi |
| Idempotency | Không tự đảm bảo với lệnh tùy ý | Không tự đảm bảo với chuỗi shell tùy ý |

**Không có nghĩa `command` luôn an toàn với mọi đầu vào.** Nếu tham số được ghép sai, chương trình vẫn có thể nhận đường dẫn hoặc option ngoài dự kiến. Tuy nhiên, bỏ qua lớp diễn giải shell giúp giảm một nhóm rủi ro quan trọng.

## 3. Ưu tiên `argv` để tách lệnh và tham số

Khi dùng `command`, dạng `argv` thường rõ ràng và ít phụ thuộc việc tách chuỗi:

```yaml
- name: Tim tep theo duong dan
  ansible.builtin.command:
    argv:
      - stat
      - --format=%s
      - "{{ target_file }}"
  register: file_size
  changed_when: false
```

Ở đây `target_file` được truyền thành **một đối số riêng**, kể cả khi đường dẫn có khoảng trắng. Không cần tự ghép dấu nháy shell cho đường dẫn.

Với dạng chuỗi `cmd`, module có quy tắc tách lệnh và hỗ trợ một số tùy chọn như `expand_argument_vars` ở các phiên bản hiện hành. Nếu cần truyền dữ liệu phức tạp hoặc bảo đảm ranh giới tham số chính xác, dùng `argv` giúp ý định rõ hơn. Kiểm tra tài liệu phiên bản `ansible-core` đang cài vì tham số module có thể thay đổi theo phiên bản.

### 3.1. Khi dữ liệu đầu vào có khoảng trắng

Giả sử `target_file` là `/var/tmp/report final.txt`:

```yaml
- name: Doc metadata cua tep co khoang trang
  ansible.builtin.command:
    argv:
      - stat
      - "{{ target_file }}"
  changed_when: false
```

Với `argv`, đường dẫn là một đối số. Nếu nối chuỗi như `stat {{ target_file }}` trong một câu lệnh shell, khoảng trắng có thể tách thành nhiều từ; shell metacharacters có thể làm thay đổi ý nghĩa lệnh.

### 3.2. Không ghép option tùy tiện từ dữ liệu không tin cậy

Ngay cả với `argv`, cần xem chương trình đích có xử lý một chuỗi bắt đầu bằng dấu gạch ngang như option hay không. Nếu truyền đường dẫn có thể bắt đầu bằng `-`, hãy dùng tùy chọn `--` của chương trình khi nó hỗ trợ:

```yaml
- name: Truyen duong dan nhu mot doi so
  ansible.builtin.command:
    argv:
      - rm
      - -f
      - --
      - "{{ target_file }}"
```

Ví dụ trên **có thể xóa tệp** và chỉ minh họa cách ngăn tên tệp bị hiểu là option; không dùng cho bài lab hoặc môi trường thật nếu chưa có kiểm soát phạm vi. Hãy ưu tiên module `file: state=absent` cho tác vụ xóa theo trạng thái, đồng thời xác thực đường dẫn trong danh sách được phép.

## 4. Rủi ro shell injection và kiểm soát dữ liệu đầu vào

Shell nhận một chuỗi lệnh rồi phân tích các ký tự có ý nghĩa như:

| Ký tự / cấu trúc | Ý nghĩa trong shell |
| --- | --- |
| `;` | Phân tách lệnh. |
| `&&`, `||` | Nối lệnh theo điều kiện mã thoát. |
| `|` | Chuyển output qua chương trình khác. |
| `>`, `>>`, `2>` | Chuyển hướng output hoặc lỗi. |
| `$VAR` | Mở rộng biến môi trường. |
| `$(...)` | Thực thi lệnh con và thay thế bằng output. |
| `*`, `?`, `[...]` | Mẫu mở rộng tên tệp (globbing). |
| `'`, `"`, `\\` | Điều khiển cách shell phân tích chuỗi. |

Nếu dữ liệu đầu vào là tên gói, tên người dùng hoặc đường dẫn lấy từ API, inventory, extra vars hay form bên ngoài, **không nối thẳng vào câu lệnh shell**:

```yaml
# KHONG NEN: du lieu co the thay doi cau truc shell.
- name: Tim file theo ten do nguoi dung cung cap
  ansible.builtin.shell: "grep {{ search_text }} /var/log/app.log"
```

Nếu `search_text` chứa dấu nháy, dấu chấm phẩy hoặc command substitution, shell có thể diễn giải nội dung ngoài dự kiến. Đây là rủi ro injection ngay cả khi mục tiêu ban đầu chỉ là tìm kiếm.

### 4.1. Giải pháp ưu tiên: bỏ shell

Nếu chương trình nhận đối số trực tiếp, dùng `command.argv`:

```yaml
- name: Tim van ban trong file log ma khong qua shell
  ansible.builtin.command:
    argv:
      - grep
      - -F
      - --
      - "{{ search_text }}"
      - /var/log/app.log
  register: grep_result
  changed_when: false
  failed_when: grep_result.rc not in [0, 1]
```

`grep -F` tìm chuỗi cố định thay vì biểu thức chính quy; `--` kết thúc các option để chuỗi tìm kiếm bắt đầu bằng dấu gạch ngang không bị hiểu là option. Mã trả về `0` là tìm thấy, `1` là không tìm thấy, lớn hơn `1` thường biểu thị lỗi. Điều kiện `failed_when` minh họa việc chấp nhận hai trường hợp nghiệp vụ đã định nghĩa; hãy kiểm tra đúng contract của chương trình đích.

### 4.2. Nếu thực sự phải dùng shell, dùng filter `quote`

Trong trường hợp không có cách thực hiện tương đương bằng module hoặc `command`, dùng bộ lọc Jinja2 `quote` cho **từng giá trị dữ liệu được đưa vào vị trí shell word**:

```yaml
- name: Tim van ban co quote du lieu dau vao
  ansible.builtin.shell: "grep -F -- {{ search_text | quote }} /var/log/app.log"
  register: grep_result
  changed_when: false
  failed_when: grep_result.rc not in [0, 1]
```

`quote` dùng cơ chế trích dẫn kiểu shell để một giá trị được truyền như một từ đơn thay vì trở thành cú pháp lệnh. Hãy đặt filter ở **giá trị dữ liệu**, không dùng nó để quote toàn bộ câu lệnh hoặc biến nó thành một biểu thức shell tùy ý.

**Quote không thay thế xác thực nghiệp vụ.** Vẫn cần kiểm tra đường dẫn nằm trong thư mục được phép, giới hạn độ dài và tập ký tự nếu hệ thống yêu cầu, kiểm soát quyền truy cập tệp, và sử dụng quyền thấp nhất phù hợp. Nếu có thể, hãy thiết kế đầu vào bằng danh sách lựa chọn có kiểm soát thay vì nhận bất kỳ chuỗi nào.

### 4.3. Tránh dữ liệu không đáng tin ở vị trí shell syntax

Không cho dữ liệu bên ngoài quyết định tên chương trình/interpreter, tên script được thực thi, toán tử/pipe/redirect hoặc đường dẫn đích ngoài thư mục đã cho phép. Nếu cần chọn một thao tác, dùng mapping tên thao tác sang lệnh cố định do playbook kiểm soát; không nhận nguyên một câu lệnh shell do người dùng/API gửi lên rồi chuyển trực tiếp cho module.

## 5. Các tham số quan trọng của `command` và `shell`

| Tham số | Module | Ý nghĩa |
| --- | --- | --- |
| `cmd` | Cả hai | Chuỗi lệnh được thực thi. |
| `argv` | `command` | Danh sách đối số riêng biệt, không qua shell. |
| `chdir` | Cả hai | Chuyển tới thư mục làm việc trước khi chạy. |
| `creates` | Cả hai | Bỏ qua lệnh nếu đường dẫn đã tồn tại. |
| `removes` | Cả hai | Chỉ chạy lệnh nếu đường dẫn đã tồn tại. |
| `stdin` | Cả hai | Truyền dữ liệu vào standard input của lệnh. |
| `stdin_add_newline` | Cả hai | Có thêm newline ở cuối stdin hay không; mặc định `true`. |
| `strip_empty_ends` | Cả hai | Loại bỏ newline ở cuối stdout/stderr; mặc định `true`. |
| `executable` | `shell` | Chỉ định shell executable, ví dụ `/bin/bash`. |
| `expand_argument_vars` | `command` | Mở rộng biến môi trường trong argument theo hỗ trợ của phiên bản hiện hành; không phải shell expansion đầy đủ. |
| `timeout` | Tùy phiên bản module | Giới hạn thời gian thực thi của tiến trình. |

### 5.1. Dùng `chdir` thay vì tự ghép `cd`

Không cần viết `cd /opt/app && ./check.sh` nếu có thể khai báo:

```yaml
- name: Chay script kiem tra trong thu muc ung dung
  ansible.builtin.command:
    argv:
      - ./check.sh
    chdir: /opt/app
  register: check_result
  changed_when: false
```

`chdir` áp dụng trước khi thực thi. Mẫu này không cần shell chỉ để chuyển thư mục.

### 5.2. Dùng `stdin` thay vì nối dữ liệu vào câu lệnh

Nếu chương trình đọc dữ liệu từ standard input, truyền qua `stdin`:

```yaml
- name: Gui du lieu cho chuong trinh phan tich
  ansible.builtin.command:
    argv:
      - /usr/local/bin/parse-config
      - --stdin
    stdin: "{{ config_text }}"
    stdin_add_newline: false
  register: parse_result
  changed_when: false
```

Cách này giúp nội dung dữ liệu không trở thành một phần của cú pháp shell. Tuy vậy, dữ liệu vẫn có thể xuất hiện trong bộ nhớ, log hoặc output; nếu là bí mật, bảo vệ biến và dùng `no_log: true` phù hợp.

### 5.3. Khi cần shell khác

`shell` mặc định dùng `/bin/sh` trên POSIX. Nếu cú pháp thực sự cần Bash, khai báo tường minh:

```yaml
- name: Dung Bash cho tinh nang shell dac thu
  ansible.builtin.shell:
    cmd: "set -o pipefail; printf '%s\\n' alpha beta | grep beta"
    executable: /bin/bash
  register: bash_result
  changed_when: false
```

Không giả định `/bin/sh` là Bash. Những tính năng riêng như `[[ ... ]]`, array, process substitution hoặc `pipefail` có thể không hoạt động trên shell khác. Nếu cần Bash, bảo đảm Bash có mặt trên host và chỉ định rõ executable.

## 6. Kiểm soát idempotency và trạng thái changed

`command` và `shell` thực thi chương trình tùy ý nên Ansible thường **không thể tự suy ra** lệnh có thay đổi trạng thái hệ thống hay không. Nếu mỗi lần chạy đều gọi lệnh thay đổi, task có thể báo `changed` mỗi lần hoặc tạo tác động lặp ngoài ý muốn.

### 6.1. Dùng `creates` và `removes` khi phù hợp

```yaml
- name: Tao marker mot lan
  ansible.builtin.command:
    argv:
      - touch
      - /var/lib/example/setup.done
    creates: /var/lib/example/setup.done
  become: true
```

Nếu file marker đã tồn tại, Ansible bỏ qua lệnh. Cách này hữu ích với một số script chạy một lần, nhưng marker chỉ phản ánh sự tồn tại của file; nó không chứng minh toàn bộ trạng thái ứng dụng còn đúng. Hãy thiết kế marker có ý nghĩa và có quy trình phục hồi.

`removes` làm ngược lại: chỉ chạy lệnh khi đường dẫn tồn tại. Cả hai tham số hỗ trợ kiểm tra điều kiện thay đổi và giúp module có khả năng check mode tốt hơn trong phạm vi đã khai báo.

### 6.2. Dùng `changed_when` cho lệnh chỉ đọc

```yaml
- name: Kiem tra kernel
  ansible.builtin.command:
    argv:
      - uname
      - -r
  register: kernel_info
  changed_when: false
```

Task chỉ đọc thông tin nên có thể đặt `changed_when: false`. Nếu dùng một lệnh thay đổi hệ thống, không đặt `changed_when: false` chỉ để làm output đẹp hơn; phải phản ánh đúng trạng thái thay đổi.

### 6.3. Dùng `failed_when` khi có nhiều mã thoát hợp lệ

Một số chương trình dùng mã thoát khác 0 cho tình huống nghiệp vụ bình thường. Ví dụ `grep`: `0` tìm thấy, `1` không tìm thấy, `2` trở lên báo lỗi. Có thể mô tả rõ:

```yaml
- name: Kiem tra chuoi trong file
  ansible.builtin.command:
    argv:
      - grep
      - -F
      - --
      - READY
      - /var/tmp/status.txt
  register: ready_check
  changed_when: false
  failed_when: ready_check.rc not in [0, 1]
```

Sau đó có thể dùng `when: ready_check.rc == 0` để quyết định task tiếp theo. Không hạ thấp mọi mã lỗi thành thành công: phải phân biệt rõ "không tìm thấy" với lỗi quyền, lỗi đọc tệp hoặc lỗi thực thi chương trình.

## 7. Check mode không mô phỏng đầy đủ lệnh tùy ý

Cả `ansible.builtin.command` và `ansible.builtin.shell` hỗ trợ check mode **một phần**. Ansible có thể dự đoán trạng thái khi task khai báo `creates` hoặc `removes`; nếu không có các điều kiện này, lệnh tùy ý thường được bỏ qua trong check mode vì Ansible không biết chạy lệnh sẽ làm gì.

Ví dụ:

```yaml
- name: Kiem tra script khoi tao neu marker chua co
  ansible.builtin.command:
    argv:
      - /opt/app/bin/initialize
    creates: /var/lib/example/initialized
```

Khi `--check`, Ansible có thể dự đoán cần thay đổi dựa trên marker. Nó **không chạy script để chứng minh** script sẽ thành công hoặc tạo đúng marker. Nếu một task khác phụ thuộc vào `stdout` của lệnh bị skip trong check mode, giá trị đăng ký có thể không có như khi chạy thật.

Để xem tác động, kết hợp:

```bash
ansible-playbook -i inventory/hosts.ini site.yml --syntax-check
ansible-playbook -i inventory/hosts.ini site.yml --list-hosts
ansible-playbook -i inventory/hosts.ini site.yml --check --diff
```

Nhưng đừng xem check mode là sandbox bảo đảm an toàn. Với task `shell` có tác động, nên thử trong VM/container hoặc staging chuyên dụng và kiểm tra đầu vào trước khi chạy thật.

## 8. Lệnh trên Windows và các nền tảng khác

`ansible.builtin.command` và `ansible.builtin.shell` được dùng chủ yếu cho máy POSIX. Khi quản lý Windows, nên dùng các module Windows phù hợp:

| Nhu cầu trên Windows | Module thường dùng |
| --- | --- |
| Chạy chương trình với tham số | `ansible.windows.win_command` |
| Chạy lệnh qua PowerShell | `ansible.windows.win_shell` |
| Quản lý service Windows | `ansible.windows.win_service` |
| Sao chép hoặc quản lý tệp | `ansible.windows.win_copy`, `ansible.windows.win_file` |

Đối với network appliance hoặc thiết bị chuyên dụng, ưu tiên module thuộc collection của nhà cung cấp thay vì cố chạy shell Linux. Luôn xác minh module tương thích với hệ điều hành và môi trường Python của managed node.

## 9. Bài thực hành localhost: quan sát command và shell

Bài lab chỉ chạy trên **localhost POSIX**, dùng `printf`, `grep`, `id` và `uname` để quan sát output. Nó không cài đặt package, sửa file hệ thống hay yêu cầu quyền root.

### Bước 1 — Tạo playbook

```bash
mkdir -p ~/ansible-shell-lab
cd ~/ansible-shell-lab

cat > shell-choice.yml <<'EOF'
---
- name: So sanh command va shell
  hosts: localhost
  connection: local
  gather_facts: false
  vars:
    sample_text: "Ansible automation"
  tasks:
    - name: Chay command bang argv
      ansible.builtin.command:
        argv:
          - printf
          - "%s"
          - "{{ sample_text }}"
      register: command_result
      changed_when: false

    - name: Chay shell voi pipe
      ansible.builtin.shell:
        cmd: "printf '%s\\n' alpha beta | grep -F -- beta"
      register: shell_result
      changed_when: false

    - name: Chay command voi stdin
      ansible.builtin.command:
        argv:
          - grep
          - -F
          - --
          - automation
        stdin: "{{ sample_text }}"
        stdin_add_newline: false
      register: stdin_result
      changed_when: false

    - name: Xem ket qua
      ansible.builtin.debug:
        msg:
          - "command stdout={{ command_result.stdout }}"
          - "shell stdout={{ shell_result.stdout }}"
          - "stdin stdout={{ stdin_result.stdout }}"
EOF
```

### Bước 2 — Kiểm tra cú pháp và chạy

```bash
ansible-playbook -i 'localhost,' shell-choice.yml --syntax-check
ansible-playbook -i 'localhost,' shell-choice.yml
```

Kết quả dự kiến:

- `command_result.stdout` là `Ansible automation`.
- `shell_result.stdout` là `beta`, vì shell nối output của `printf` tới `grep` bằng pipe.
- `stdin_result.stdout` là `Ansible automation`, vì dữ liệu được chuyển vào standard input.
- Ba task chỉ đọc và đặt `changed_when: false`, nên recap dự kiến không có thay đổi.

### Bước 3 — Quan sát rủi ro ký tự đặc biệt mà không thực thi payload

Thay `sample_text` bằng chuỗi:

```text
alpha; printf INJECTION
```

Chạy lại playbook. Task `command` dùng `argv` sẽ truyền cả chuỗi như một tham số; task `shell` cố định trong lab không lấy `sample_text` để ghép vào câu lệnh nên không thực thi chuỗi đó. Nếu viết `shell: "printf '%s' {{ sample_text }}"`, dấu chấm phẩy có thể bị shell hiểu là ký tự phân tách lệnh. **Không chạy biến thể không quote này.**

Thử thay task shell bằng:

```yaml
- name: Dua du lieu vao shell word da quote
  ansible.builtin.shell: "printf '%s' {{ sample_text | quote }}"
  register: safe_shell_result
  changed_when: false
```

Lúc này chuỗi được quote như một shell word và được truyền cho `printf` như dữ liệu. Sau khi kiểm chứng, quay về ví dụ ban đầu hoặc kết thúc lab.

### Bước 4 — Kiểm tra khác biệt check mode

```bash
ansible-playbook -i 'localhost,' shell-choice.yml --check
```

Các task `command`/`shell` không có `creates` hoặc `removes` có thể bị bỏ qua trong check mode; những task debug sau đó không được giả định rằng các biến đăng ký đã có `stdout` như khi chạy thật. Đây là ví dụ cho thấy check mode không phải môi trường chạy mô phỏng mọi lệnh.

## 10. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân | Hướng xử lý |
| --- | --- | --- |
| Pipe không hoạt động trong `command` | `command` không dùng shell để diễn giải `|`. | Dùng module phù hợp hoặc `shell` nếu thực sự cần pipe. |
| `*.log` không mở rộng | `command` không thực hiện shell globbing. | Truyền đường dẫn cụ thể, dùng module tìm tệp, hoặc shell với kiểm soát đầu vào. |
| Đường dẫn có khoảng trắng bị tách | Ghép chuỗi lệnh thay vì truyền đối số riêng. | Dùng `command.argv`; nếu shell thật sự cần thì quote từng giá trị. |
| Lệnh chạy thêm nội dung ngoài dự kiến | Dữ liệu được ghép vào shell command và chứa metacharacters. | Bỏ shell, dùng argv hoặc filter `quote`; xác thực đầu vào và giới hạn quyền. |
| `changed` luôn true dù chỉ đọc | Lệnh tùy ý không tự mô tả trạng thái. | Dùng module đọc chuyên biệt hoặc `changed_when: false` cho tác vụ chắc chắn chỉ đọc. |
| Lệnh chạy lặp và thay đổi nhiều lần | Thiếu điều kiện idempotency. | Ưu tiên module chuyên biệt, hoặc dùng `creates`/`removes` với marker đúng nghĩa. |
| Check mode bỏ qua task | Lệnh không có cách dự đoán thay đổi hoặc module chỉ hỗ trợ check mode một phần. | Kiểm thử staging; khai báo creates/removes nếu phù hợp; không ép chạy task có side effect trong check mode. |
| `/bin/bash: not found` | Bash không được cài trên managed node hoặc đường dẫn sai. | Kiểm tra executable; dùng shell sẵn có hoặc triển khai dependency theo quy trình. |
| Mã thoát `1` làm play thất bại dù grep không tìm thấy | Chưa định nghĩa ý nghĩa nghiệp vụ của mã thoát. | Dùng `failed_when` chỉ chấp nhận mã hợp lệ đã xác định, không bỏ qua mọi lỗi. |
| Biến đầu ra không có `stdout` trong check mode | Task trước bị skip nên không tạo output như lần chạy thật. | Kiểm tra trạng thái skip, thiết kế luồng phụ thuộc phù hợp hoặc kiểm thử chạy thật ở staging. |
| Lệnh hoạt động trên Linux nhưng không trên Windows | Module hoặc cú pháp shell không phù hợp nền tảng. | Dùng `win_command`/`win_shell` và PowerShell phù hợp. |
| Log hiển thị dữ liệu nhạy cảm | Output hoặc tham số chứa token, mật khẩu hay metadata nội bộ. | Không ghi secrets vào lệnh, dùng Vault, `no_log` và giới hạn quyền xem log. |

## 11. Checklist trước khi dùng shell trên máy thật

1. Đã tìm module chuyên biệt để quản lý trạng thái chưa?
2. Lệnh có thể chạy bằng `command.argv` mà không cần shell không?
3. Nếu cần shell, tính năng cụ thể là gì (pipe, redirect, expansion, shell builtin)?
4. Mọi dữ liệu động có được quote đúng vị trí và xác thực theo quy tắc nghiệp vụ không?
5. Chương trình có hỗ trợ `--` để kết thúc option không; đường dẫn có bị giới hạn trong vùng cho phép không?
6. Đã dùng `chdir`, `stdin`, `creates`, `removes` thay cho ghép cú pháp shell khi phù hợp chưa?
7. Đã mô tả đúng trạng thái bằng `changed_when` và `failed_when` chưa?
8. Đã xác nhận tác động, quyền chạy và giới hạn check mode trên staging chưa?
9. Lệnh hoặc output có chứa token/mật khẩu không; có cần `no_log: true` hoặc Ansible Vault không?
10. Đã kiểm tra đúng inventory và danh sách host trước khi chạy nhiều máy chưa?

## 12. Câu hỏi tự kiểm tra

1. Khác biệt căn bản giữa `command` và `shell` là gì?
2. Tại sao nên dùng `argv` khi tham số có thể chứa khoảng trắng?
3. Nếu lệnh cần pipe, lựa chọn nào phù hợp? Có module chuyên biệt nào thay thế không?
4. Filter Jinja2 `quote` giúp gì khi phải đưa chuỗi động vào shell?
5. Vì sao quote không thay thế xác thực đường dẫn hoặc giới hạn quyền?
6. `creates` và `removes` giúp gì cho idempotency và check mode?
7. `changed_when: false` có phù hợp cho một lệnh đang cài package không?
8. Tại sao task kế tiếp không nên luôn giả định `register.stdout` có trong check mode?
9. Khi cần Bash-specific syntax, nên khai báo thế nào và kiểm tra điều gì?
10. Khi quản lý Windows, module nào thay thế `shell` POSIX?

**Gợi ý trả lời:** (1) `command` không diễn giải shell, `shell` có; (2) giữ ranh giới mỗi đối số; (3) dùng `shell` nếu không có giải pháp chuyên biệt; (4) quote dữ liệu thành một shell word; (5) quote chỉ bảo vệ cách phân tích chuỗi, không xác minh quyền hay ý nghĩa nghiệp vụ; (6) cung cấp điều kiện bỏ qua/chạy lệnh; (7) không nếu lệnh thực sự thay đổi; (8) command/shell có thể bị skip trong check mode; (9) chỉ định `executable: /bin/bash` và bảo đảm Bash có mặt; (10) `ansible.windows.win_command`/`win_shell`.

## Tài liệu tham khảo

- [Ansible — `ansible.builtin.command` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/command_module.html)
- [Ansible — `ansible.builtin.shell` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/shell_module.html)
- [Ansible — Using filters to manipulate data](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_filters.html)
- [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)
- [Ansible — Windows modules](https://docs.ansible.com/projects/ansible/latest/collections/ansible/windows/index.html)
