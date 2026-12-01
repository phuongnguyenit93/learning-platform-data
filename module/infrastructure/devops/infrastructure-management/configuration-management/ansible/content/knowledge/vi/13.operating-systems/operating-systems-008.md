# Sử dụng command với argv, creates và removes trong Ansible

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích cách module `ansible.builtin.command` chạy chương trình trên managed node và khác `ansible.builtin.shell` như thế nào.
- Dùng `argv` để truyền chương trình và từng tham số riêng biệt, xử lý đường dẫn có khoảng trắng mà không tự ghép chuỗi shell.
- Dùng `creates` và `removes` để đặt điều kiện thực thi theo sự tồn tại của đường dẫn trên máy đích.
- Kết hợp `chdir`, `stdin`, `register`, `changed_when` và `failed_when` để quản lý kết quả và mã thoát.
- Hiểu giới hạn của check mode, xác minh đường dẫn và thử nghiệm lệnh trên các hệ điều hành phù hợp.
- Biết khi nào nên thay command bằng module chuyên biệt để cấu hình có thể lặp lại và dễ bảo trì.

## 1. Vì sao cần command trong Ansible?

Ansible có module chuyên biệt để quản lý package, file, user, group và service. Nhưng trong vận hành hệ điều hành, đôi khi vẫn cần gọi một công cụ sẵn có trên máy đích: kiểm tra kernel, xác minh cấu hình bằng CLI của ứng dụng, chạy tiện ích quản trị hoặc gọi một chương trình nội bộ.

`ansible.builtin.command` cho phép thực thi một chương trình trên **managed node** với các tham số chỉ định. Ví dụ:

```yaml
- name: Đọc phiên bản kernel
  ansible.builtin.command:
    argv:
      - /usr/bin/uname
      - -r
  changed_when: false
```

Lệnh trên chạy trên máy đích, không phải control node. Nếu play chọn nhiều host, Ansible thực thi task trên từng host theo strategy và mức song song đang cấu hình.

Điểm quan trọng: `command` **không chạy qua shell**. Nó gọi chương trình và chuyển các đối số tới chương trình đó. Vì vậy, module không diễn giải pipeline `cmd1 | cmd2`, chuyển hướng `> file`, nối lệnh `cmd1 && cmd2`, shell variable expansion `$HOME` hay command substitution `$(...)`. Shell glob như `*.log` cũng không tự được mở rộng.

Nếu cần cú pháp shell, cân nhắc `ansible.builtin.shell`. Nếu mục tiêu là quản lý package, file hoặc service, ưu tiên module tương ứng vì module thường hiểu trạng thái mong muốn tốt hơn một lệnh tùy ý.

## 2. Cú pháp cơ bản và argv

Module có thể nhận lệnh dưới dạng chuỗi qua tham số `cmd`:

```yaml
- name: Xem kernel release
  ansible.builtin.command:
    cmd: uname -r
  changed_when: false
```

Hoặc danh sách chương trình và đối số qua `argv`:

```yaml
- name: Xem kernel release bằng argv
  ansible.builtin.command:
    argv:
      - uname
      - -r
  changed_when: false
```

Với `argv`, phần tử đầu tiên là chương trình; các phần tử còn lại là đối số theo đúng thứ tự. Mỗi phần tử được chuyển riêng, không phải tự tách một chuỗi bằng khoảng trắng.

### 2.1. Các tham số thường dùng

| Tham số | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `cmd` | Chuỗi lệnh cần thực thi | Có thể dùng dạng free-form; cần cẩn thận với quoting |
| `argv` | Danh sách chương trình và đối số | Rõ ràng khi tham số có khoảng trắng hoặc đến từ biến |
| `chdir` | Đổi working directory trước khi chạy | Thư mục trên managed node |
| `creates` | Điều kiện chạy khi đường dẫn/glob chưa tồn tại | Có kết quả khớp thì bỏ qua task |
| `removes` | Điều kiện chạy khi đường dẫn/glob tồn tại | Không có kết quả khớp thì bỏ qua task |
| `stdin` | Nội dung gửi vào standard input | Tránh đưa bí mật nếu output/log có thể làm lộ |
| `stdin_add_newline` | Thêm newline vào cuối stdin | Mặc định true |
| `strip_empty_ends` | Loại dòng rỗng cuối stdout/stderr | Mặc định true trong các phiên bản hỗ trợ |
| `expand_argument_vars` | Mở rộng một số biến môi trường theo cơ chế Python trong từng đối số | Có từ ansible-core 2.16; không phải shell expansion |

Không dùng `cmd` và `argv` đồng thời trong một task. Nếu dùng tham số mới như `expand_argument_vars`, cần xác nhận phiên bản `ansible-core` trên control node có hỗ trợ.

### 2.2. Đường dẫn có khoảng trắng

Giả sử cần đọc file `/var/lib/my app/state.json`.

Với chuỗi lệnh, người viết phải tự xử lý dấu nháy:

```yaml
- name: Đọc file có khoảng trắng
  ansible.builtin.command:
    cmd: "cat '/var/lib/my app/state.json'"
  changed_when: false
```

Với `argv`, đường dẫn là một phần tử riêng:

```yaml
- name: Đọc file có khoảng trắng bằng argv
  ansible.builtin.command:
    argv:
      - /usr/bin/cat
      - /var/lib/my app/state.json
  changed_when: false
```

Khoảng trắng bên trong phần tử không bị tách thành các đối số khác nhau. Cách này thường dễ review hơn khi giá trị đến từ inventory hoặc biến Jinja2.

Tuy vậy, `argv` **không xác thực dữ liệu**. Nếu biến đường dẫn do người dùng cung cấp, hãy kiểm tra kiểu, thư mục cho phép và phạm vi bằng `assert` trước khi truyền cho chương trình.

### 2.3. Đối số bắt đầu bằng dấu gạch ngang

Chương trình đích có thể hiểu một giá trị bắt đầu bằng `-` là option. `argv` chỉ bảo toàn ranh giới đối số, không thay đổi quy tắc phân tích option của chương trình. Nếu tiện ích hỗ trợ dấu kết thúc option `--`, hãy dùng nó phù hợp với cú pháp của tiện ích; cũng có thể dùng option như `grep -e` để nói rõ giá trị tiếp theo là pattern. Luôn đọc tài liệu chương trình và xác thực input.

## 3. Phân biệt command với shell

| Nhu cầu | Lựa chọn thường phù hợp | Giải thích |
| --- | --- | --- |
| Chạy `uname -r` hoặc `python3 --version` | `command` | Chương trình đơn, tham số rõ ràng |
| Chạy pipeline `journalctl ... \| grep ...` | `shell` hoặc module chuyên biệt | Cần shell diễn giải pipe |
| Chuyển hướng `program > output.txt` | `copy`/`template` hoặc `shell` | `command` không xử lý redirection |
| Quản lý package | `apt`/`dnf`/`package` | Có trạng thái package và kết quả cấu trúc |
| Quản lý service | `service`/`systemd_service` | Hiểu trạng thái started/stopped/enabled |
| Tạo hoặc sửa file | `file`/`copy`/`template` | Có thể khai báo metadata và trạng thái đích |

Ví dụ sau **không** tạo file như shell:

```yaml
- name: Ví dụ không thực hiện redirection
  ansible.builtin.command:
    cmd: echo hello > /tmp/hello.txt
```

Module có thể truyền ký hiệu `>` như một đối số cho chương trình `echo`; không có shell tạo file. Dùng `copy` khi nội dung cố định, `template` khi cần biến, hoặc `shell` nếu thật sự cần chuyển hướng.

`command` là lựa chọn mặc định tốt hơn `shell` cho lệnh đơn giản vì tránh diễn giải shell không cần thiết. Khi phải dùng shell, đừng ghép trực tiếp chuỗi từ dữ liệu không đáng tin cậy; ưu tiên module có tham số cấu trúc.

## 4. Dùng argv với biến và đường dẫn

Ví dụ kiểm tra file cấu hình theo đường dẫn trong inventory:

```yaml
- name: Kiểm tra file cấu hình có tồn tại không
  ansible.builtin.command:
    argv:
      - /usr/bin/test
      - -f
      - "{{ app_config_path }}"
  register: config_file_test
  changed_when: false
  failed_when: false

- name: Xác nhận file cấu hình tồn tại
  ansible.builtin.assert:
    that:
      - config_file_test.rc == 0
    fail_msg: "Không tìm thấy file cấu hình hợp lệ"
```

`test -f` trả `rc=0` nếu đường dẫn là file thường; mã khác 0 biểu thị điều kiện không đạt hoặc không kiểm tra được. `failed_when: false` giữ result để task assert phía sau đánh giá. Không nên dùng nó nếu không có nhánh kiểm soát lỗi tiếp theo.

Nếu task assert chỉ cần phân biệt file tồn tại và không tồn tại, module `ansible.builtin.stat` thường phù hợp hơn command:

```yaml
- name: Đọc metadata file cấu hình
  ansible.builtin.stat:
    path: "{{ app_config_path }}"
  register: config_stat

- name: Yêu cầu file cấu hình tồn tại
  ansible.builtin.assert:
    that:
      - config_stat.stat.exists
      - config_stat.stat.isreg
```

Đây là ví dụ về cách ưu tiên module chuyên biệt cho trạng thái file, thay vì gọi chương trình hệ điều hành.

## 5. creates và removes

Một lệnh tự thân có thể không idempotent. Ví dụ, chạy lại lệnh cài đặt hoặc giải nén có thể ghi đè file hoặc tạo thay đổi không cần thiết. `creates` và `removes` cho phép đặt điều kiện chạy dựa trên sự tồn tại của đường dẫn trên **managed node**.

### 5.1. creates — chỉ chạy khi đường dẫn chưa tồn tại

`creates` nói với Ansible: chạy command khi file/đường dẫn hoặc glob chưa có kết quả khớp; nếu đã có, bỏ qua.

```yaml
- name: Tạo chỉ mục ứng dụng nếu chưa có
  ansible.builtin.command:
    argv:
      - /usr/local/bin/myappctl
      - build-index
      - --output
      - /var/lib/myapp/index.db
    creates: /var/lib/myapp/index.db
```

Lần đầu nếu `index.db` chưa tồn tại, lệnh chạy. Khi file đã tồn tại, lệnh bị bỏ qua. Nhưng nếu file tồn tại mà rỗng hoặc bị hỏng, `creates` vẫn xem điều kiện là đã thỏa. Nó không kiểm tra nội dung, checksum hay phiên bản.

Một cách khác là tạo marker:

```yaml
- name: Cài release khi chưa có marker hoàn tất
  ansible.builtin.command:
    argv:
      - /usr/local/sbin/install-myapp-release
      - --archive
      - /tmp/myapp-release.tar
      - --destination
      - /opt/myapp
    creates: /opt/myapp/.release-installed
```

Script phải chỉ tạo marker **sau khi** cài đặt và xác minh thành công. Nếu marker được tạo sớm rồi script lỗi, lần chạy tiếp theo sẽ bị bỏ qua dù hệ thống chưa hoàn chỉnh. Lệnh `tar` đơn giản thường không tự tạo marker này; đừng dùng marker không bao giờ được tạo vì command sẽ chạy lại mỗi lần.

### 5.2. removes — chỉ chạy khi đường dẫn tồn tại

`removes` quy định lệnh chỉ chạy khi đường dẫn/glob đã có kết quả khớp:

```yaml
- name: Dọn thư mục build tạm khi nó còn tồn tại
  ansible.builtin.command:
    argv:
      - /usr/local/sbin/remove-build-temporary
      - --directory
      - /var/tmp/myapp-build
    removes: /var/tmp/myapp-build
```

Nếu `/var/tmp/myapp-build` không tồn tại, task được bỏ qua. Nếu tồn tại, script chạy. Chương trình phải giới hạn phạm vi xóa và xác thực đường dẫn; không truyền đường dẫn do người dùng điều khiển mà chưa kiểm tra.

### 5.3. Kết hợp creates và removes

Có thể dùng cả hai điều kiện:

```yaml
- name: Chạy migration khi marker cũ còn và marker mới chưa có
  ansible.builtin.command:
    argv:
      - /usr/local/bin/migrate-state
      - --target
      - /var/lib/myapp
    creates: /var/lib/myapp/migration-v2.done
    removes: /var/lib/myapp/migration-v1.pending
```

Về mặt nghiệp vụ, task cần chạy khi marker mới chưa tồn tại và marker cũ vẫn còn. Nếu `creates` đã khớp thì task được bỏ qua; `removes` bổ sung điều kiện đường dẫn cũ phải hiện diện. Hãy thiết kế hai điều kiện nhất quán, không xem chúng như cơ chế kiểm tra trạng thái ứng dụng hoàn chỉnh.

### 5.4. Glob patterns

`creates` và `removes` hỗ trợ glob pattern. Ví dụ:

```yaml
- name: Dọn cache khi còn build cũ
  ansible.builtin.command:
    argv:
      - /usr/local/bin/cleanup-old-builds
    removes: /var/cache/myapp/build-*
```

Giới hạn glob ở thư mục và tên file dự kiến. Pattern quá rộng như `/var/*` hoặc `/tmp/*` có thể khiến task chạy vì file không liên quan.

## 6. chdir và stdin

### 6.1. Chọn thư mục làm việc

`chdir` thay đổi working directory trước khi thực thi:

```yaml
- name: Kiểm tra cấu hình trong thư mục ứng dụng
  ansible.builtin.command:
    argv:
      - /usr/local/bin/myappctl
      - validate
      - --config
      - config.yml
    chdir: /opt/myapp
  changed_when: false
```

`chdir` là đường dẫn trên managed node, không phải thư mục chứa playbook ở control node. Nếu thư mục không tồn tại hoặc user không có quyền traverse, task có thể thất bại. Hãy tạo và xác minh thư mục trước.

### 6.2. Gửi dữ liệu qua stdin

Một số chương trình nhận dữ liệu từ standard input. Có thể khai báo:

```yaml
- name: Gửi nội dung kiểm thử không nhạy cảm cho công cụ
  ansible.builtin.command:
    argv:
      - /usr/local/bin/myappctl
      - validate-input
    stdin: "mode=staging"
    stdin_add_newline: true
  changed_when: false
```

`stdin` phù hợp với dữ liệu nhỏ, không nhạy cảm mà chương trình có hợp đồng nhận rõ ràng. Không mặc định truyền password/token qua stdin là an toàn tuyệt đối: chương trình có thể ghi lại input, đưa nó vào output hoặc lưu vào file. Ưu tiên cơ chế secret chuyên biệt và giới hạn log.

## 7. register, rc và trạng thái changed

Kết quả của command thường chứa:

| Trường | Ý nghĩa |
| --- | --- |
| `rc` | Mã thoát của chương trình; theo quy ước phổ biến `0` là thành công |
| `stdout` | Nội dung standard output |
| `stderr` | Nội dung standard error |
| `cmd` | Lệnh/đối số Ansible ghi nhận |
| `start`, `end`, `delta` | Thông tin thời gian khi được cung cấp |
| `changed` | Ansible đánh giá task có thay đổi |
| `failed`, `skipped` | Trạng thái thất bại hoặc bị bỏ qua |

### 7.1. Lệnh chỉ đọc: changed_when: false

```yaml
- name: Đọc phiên bản kernel
  ansible.builtin.command:
    argv:
      - /usr/bin/uname
      - -r
  register: kernel_result
  changed_when: false

- name: Hiển thị kernel của host
  ansible.builtin.debug:
    msg: "{{ inventory_hostname }} đang chạy kernel {{ kernel_result.stdout }}"
```

Lệnh chỉ đọc không làm thay đổi hệ thống, vì vậy khai báo `changed_when: false` để output không báo thay đổi chỉ vì đã gọi chương trình. Đây là cách mô tả ngữ nghĩa task, không thay đổi chương trình.

### 7.2. Command có thay đổi: changed_when theo output

```yaml
- name: Đồng bộ chỉ mục ứng dụng
  ansible.builtin.command:
    argv:
      - /usr/local/bin/myappctl
      - refresh-index
  register: refresh_result
  changed_when: refresh_result.rc == 0 and 'updated' in refresh_result.stdout
```

Điều kiện này giả định công cụ trả chuỗi `updated` theo hợp đồng ổn định. Nếu output thay đổi theo phiên bản hoặc ngôn ngữ, điều kiện có thể đánh giá sai. Hãy kiểm thử và dựa vào kết quả có ý nghĩa; không đặt `changed_when: true` cho mọi command chỉ để tô trạng thái changed.

### 7.3. Mã thoát khác 0 không phải lúc nào cũng là lỗi nghiệp vụ

Ví dụ kiểm tra tiến trình bằng `pgrep` trên Linux:

```yaml
- name: Kiểm tra tiến trình demo
  ansible.builtin.command:
    argv:
      - /usr/bin/pgrep
      - -x
      - myapp
  register: process_probe
  changed_when: false
  failed_when: false

- name: Diễn giải kết quả
  ansible.builtin.debug:
    msg: >-
      {% if process_probe.rc == 0 %}
      Tiến trình myapp đang tồn tại
      {% elif process_probe.rc == 1 %}
      Không tìm thấy tiến trình myapp
      {% else %}
      Không thể kiểm tra tiến trình, rc={{ process_probe.rc }}
      {% endif %}
```

Trên Linux, `pgrep` thường trả `rc=0` khi tìm thấy, `rc=1` khi không tìm thấy và mã khác cho lỗi. Cần kiểm tra tài liệu của hệ điều hành mục tiêu. `failed_when: false` giữ result để đọc; nó không biến mọi mã thoát thành thành công về mặt nghiệp vụ. Nếu trạng thái bắt buộc phải có, thêm `assert` hoặc `fail` để chặn rollout.

## 8. Tính lặp lại và giới hạn của creates/removes

`creates` và `removes` hỗ trợ idempotence ở mức **điều kiện tồn tại đường dẫn**. Chúng không chứng minh file có nội dung đúng, đúng phiên bản hay ứng dụng đã sẵn sàng.

Ví dụ `creates: /var/lib/myapp/index.db` sẽ bỏ qua lệnh nếu file đã tồn tại, ngay cả khi nội dung database không hợp lệ. Với yêu cầu chặt hơn, kiểm tra checksum, phiên bản, schema hoặc trạng thái ứng dụng sau command. Nếu có module chuyên biệt quản lý trạng thái đó, ưu tiên dùng module.

Một lệnh có thể thay đổi nhiều tài nguyên nhưng chỉ có một marker. Marker phải biểu diễn chính xác điều kiện hoàn tất; nếu không, lần chạy sau có thể bỏ qua một trạng thái dang dở. Chỉ đặt marker sau khi chương trình đã xác minh bước cài/di chuyển thành công.

## 9. Check mode và giới hạn mô phỏng

`ansible-playbook --check` yêu cầu Ansible mô phỏng thay đổi. `command` chỉ hỗ trợ một phần check mode qua `creates` và `removes`:

- Không khai báo hai điều kiện này: command thường bị bỏ qua vì Ansible không thể biết tác dụng phụ nếu không chạy chương trình.
- Có điều kiện: Ansible có thể dự đoán task có chạy hay bỏ qua dựa trên filesystem.
- Check mode **không chạy chương trình thật** để xác nhận rc, stdout, dữ liệu được tạo hay tác dụng phụ.

Ví dụ:

```bash
ansible-playbook -i inventories/dev/hosts.yml \
  playbooks/prepare.yml --check --diff
```

Nếu task đọc `uname -r` không có điều kiện, nó có thể bị skip trong check mode. Nếu task dùng `creates`, Ansible có thể đánh giá marker đã tồn tại hay chưa, nhưng không thực hiện lệnh cài đặt. Vì vậy, task sau phụ thuộc output của command có thể không có result như khi chạy thật.

Không coi check mode là sandbox. Trước thay đổi quan trọng, kết hợp `--syntax-check`, `--list-hosts`, check mode khi được hỗ trợ, thử trên staging và xác minh kết quả chạy thật.

## 10. Thực hành: chuẩn bị thư mục ứng dụng trên hai máy Linux

### 10.1. Cấu trúc dự án

```text
ansible-command-demo/
├── inventories/
│   └── dev/
│       └── hosts.yml
└── playbooks/
    └── prepare.yml
```

Tệp `inventories/dev/hosts.yml`:

```yaml
---
all:
  children:
    app:
      hosts:
        app-dev-01:
          ansible_host: 192.0.2.81
          ansible_user: deploy
        app-dev-02:
          ansible_host: 192.0.2.82
          ansible_user: deploy
```

Các IP trên thuộc dải dùng cho tài liệu; hãy thay bằng máy Linux thử nghiệm có SSH, tài khoản hợp lệ và Python tương thích.

### 10.2. Playbook

Tạo `playbooks/prepare.yml`:

```yaml
---
- name: Kiểm tra công cụ và chuẩn bị ứng dụng demo
  hosts: app
  gather_facts: true
  become: true

  vars:
    app_dir: /opt/command-demo
    app_marker: /opt/command-demo/.prepared

  tasks:
    - name: Đọc phiên bản kernel
      ansible.builtin.command:
        argv:
          - /usr/bin/uname
          - -r
      register: kernel_result
      changed_when: false

    - name: Hiển thị kernel đang dùng
      ansible.builtin.debug:
        msg: "{{ inventory_hostname }}: {{ kernel_result.stdout }}"

    - name: Tạo thư mục ứng dụng
      ansible.builtin.file:
        path: "{{ app_dir }}"
        state: directory
        owner: root
        group: root
        mode: "0755"

    - name: Tạo marker lần chuẩn bị đầu tiên
      ansible.builtin.command:
        argv:
          - /usr/bin/touch
          - "{{ app_marker }}"
        creates: "{{ app_marker }}"

    - name: Kiểm tra marker đã tồn tại
      ansible.builtin.stat:
        path: "{{ app_marker }}"
      register: marker_stat

    - name: Xác nhận marker đã được tạo
      ansible.builtin.assert:
        that:
          - marker_stat.stat.exists
          - marker_stat.stat.isreg
```

Task `touch` chỉ chạy khi marker chưa có. Dùng module `ansible.builtin.file` với `state: touch` cũng là lựa chọn chuyên biệt hơn nếu mục tiêu chỉ là bảo đảm một file rỗng tồn tại. Ví dụ gọi command để minh họa `argv`/`creates`.

### 10.3. Kiểm tra và chạy

Từ thư mục gốc dự án:

```bash
# Xem nhóm và máy đích.
ansible-inventory -i inventories/dev/hosts.yml --graph

# Kiểm tra cú pháp.
ansible-playbook -i inventories/dev/hosts.yml \
  playbooks/prepare.yml --syntax-check

# Xem host được chọn.
ansible-playbook -i inventories/dev/hosts.yml \
  playbooks/prepare.yml --list-hosts

# Mô phỏng trên một máy.
ansible-playbook -i inventories/dev/hosts.yml \
  playbooks/prepare.yml --limit app-dev-01 --check --diff

# Chạy thật trên host thử nghiệm.
ansible-playbook -i inventories/dev/hosts.yml \
  playbooks/prepare.yml --limit app-dev-01

# Chạy lại để quan sát command được bỏ qua khi marker tồn tại.
ansible-playbook -i inventories/dev/hosts.yml \
  playbooks/prepare.yml --limit app-dev-01
```

Lần đầu, `touch` có thể báo changed và marker xuất hiện. Lần chạy sau, `creates` thấy marker tồn tại nên bỏ qua command. `file` quản lý thư mục theo trạng thái; `stat`/`assert` xác nhận marker. Nếu người khác xóa marker nhưng thư mục vẫn còn, command chạy lại. Đây là hợp đồng của marker, không phải xác nhận toàn bộ ứng dụng đã sẵn sàng.

### 10.4. Mở rộng có kiểm soát

Sau khi xác minh host đầu tiên:

```bash
ansible-playbook -i inventories/dev/hosts.yml \
  playbooks/prepare.yml --limit app
```

Khi triển khai production, dùng inventory production riêng, xem `--list-hosts`, giới hạn canary hoặc nhóm nhỏ và xác minh hậu điều kiện. Marker không thay thế health check hay xác minh chức năng ứng dụng.

## 11. Khả năng tương thích hệ điều hành và bảo mật

Các executable như `/usr/bin/uname`, `/usr/bin/test`, `/usr/bin/stat` hoặc `/usr/bin/touch` có thể ở đường dẫn khác tùy distribution/image. Tùy chọn của GNU `stat` trên Linux không hoàn toàn giống BSD/macOS. Xác nhận đường dẫn và cú pháp trên hệ điều hành thật, hoặc dùng module Ansible portable hơn.

Không mặc định lệnh Linux chạy được trên Windows. Với Windows, cân nhắc `ansible.windows.win_command`, `win_shell` hoặc module quản lý Windows chuyên dụng; cơ chế kết nối/runtime khác với ví dụ SSH/Linux trong bài.

`argv` tránh shell diễn giải metacharacters nhưng không loại bỏ rủi ro từ chương trình đích. Hãy xác thực biến đầu vào, giới hạn đường dẫn, sử dụng dấu kết thúc option `--` khi chương trình hỗ trợ và không ghép dữ liệu không tin cậy thành chuỗi lệnh.

Không đưa token/password vào argv: danh sách argument có thể quan sát qua process inspection hoặc log. `stdin` cũng không tự bảo đảm an toàn nếu chương trình ghi input ra log. Dùng Vault/secret manager, quyền `become` tối thiểu, hạn chế output và bảo vệ log. Biến môi trường có thể khai báo bằng keyword `environment` của task:

```yaml
- name: Gọi công cụ với biến môi trường không nhạy cảm
  ansible.builtin.command:
    argv:
      - /usr/local/bin/myappctl
      - status
  environment:
    APP_ENV: staging
  changed_when: false
```

Biến môi trường này được đặt cho tiến trình trên managed node. Không dùng cách này cho secret nếu process hoặc công cụ có khả năng làm lộ giá trị.

## 12. Lỗi thường gặp

| Triệu chứng | Nguyên nhân | Hướng xử lý |
| --- | --- | --- |
| Không tìm thấy executable | Chương trình chưa cài hoặc sai đường dẫn | Kiểm tra package, PATH và đường dẫn trên host |
| Đối số có khoảng trắng bị tách | Chuỗi cmd được ghép/quote sai | Chuyển sang argv, mỗi đối số là một phần tử |
| Pipeline không chạy | command không qua shell | Dùng module chuyên biệt hoặc shell khi cần pipe |
| `> file` không tạo file | Không có shell xử lý redirection | Dùng copy/template hoặc shell có chủ đích |
| Command chạy lại mỗi lần | Không có guard, trạng thái hoặc changed semantics phù hợp | Dùng module chuyên biệt, creates/removes hoặc changed_when chính xác |
| Task bị skip ngoài dự kiến | creates đã tồn tại hoặc removes không tồn tại | Kiểm tra đường dẫn/glob trên managed node |
| Marker tồn tại nhưng trạng thái sai | Guard chỉ kiểm tra existence | Thêm checksum, validator hoặc kiểm tra ứng dụng |
| Mã thoát khác 0 | Chương trình báo lỗi hoặc trạng thái đặc biệt | Đọc rc/stdout/stderr, xử lý theo tài liệu chương trình |
| Check mode bỏ qua task | Không có creates/removes hoặc không đủ dữ liệu dự đoán | Hiểu giới hạn mô phỏng, thử thật trên staging |
| chdir thất bại | Thư mục không tồn tại hoặc thiếu quyền | Tạo và xác minh thư mục trước task |
| Chạy khác giữa Ubuntu và RHEL/BSD | Đường dẫn hoặc option khác nhau | Rẽ nhánh theo facts hoặc dùng module portable |
| Secret xuất hiện trong log | Đưa secret vào argv/output | Dùng secret manager và hạn chế log |

## 13. Bài tập tự kiểm tra

**Bài 1 — command và shell.** Vì sao `command` không thực thi `echo hello > /tmp/hello.txt` như shell? Hãy viết lại bằng `copy` hoặc nêu trường hợp hợp lý để dùng `shell`.

**Bài 2 — argv và khoảng trắng.** Viết task dùng `argv` để gọi `/usr/bin/cat` đọc `/var/lib/my app/state.json`. Giải thích vì sao đường dẫn là một phần tử trong danh sách.

**Bài 3 — creates.** Một lệnh cài release chỉ chạy khi `/opt/myapp/.release-installed` chưa tồn tại. Viết task có `creates` và giải thích vì sao marker chỉ nên được tạo sau khi cài thành công.

**Bài 4 — removes.** Script dọn dữ liệu tạm chỉ chạy khi `/var/tmp/myapp-build` tồn tại. Viết task với `removes` và nêu rủi ro nếu đường dẫn lấy từ dữ liệu không xác thực.

**Bài 5 — register và rc.** Task command có `failed_when: false` và trả `rc=2`. Vì sao task vẫn có thể không bị đánh dấu failed? Viết `assert` để chặn bước sau khi mã thoát khác 0.

**Bài 6 — check mode.** Vì sao `uname -r` không có `creates`/`removes` có thể bị bỏ qua trong `--check`? Điều gì khác nếu command có marker `creates`?

**Bài 7 — tính lặp lại.** `creates` thấy marker tồn tại và bỏ qua lệnh, nhưng file output bị hỏng. Hãy đề xuất cách kiểm tra checksum, phiên bản hoặc validator.

**Bài 8 — tính portable.** Một lệnh `/usr/bin/stat --format` chạy trên Ubuntu nhưng thất bại trên BSD. Bạn sẽ xử lý khác biệt hệ điều hành thế nào? Vì sao module `stat` của Ansible có thể phù hợp hơn?

**Gợi ý đối chiếu:** (1) command không gọi shell nên `>` chỉ là đối số; dùng copy nếu nội dung cố định. (2) toàn bộ đường dẫn có khoảng trắng là một phần tử argv. (3) creates kiểm tra marker vắng mặt; script chỉ đánh dấu sau khi hoàn tất. (4) removes chạy khi đường dẫn tồn tại; xác thực path và giới hạn phạm vi xóa. (5) failed_when:false tắt quy tắc lỗi mặc định; assert kiểm tra `rc == 0`. (6) check mode không chạy lệnh chưa biết tác động; marker cho phép dự đoán dựa filesystem nhưng không thực thi chương trình. (7) kiểm tra nội dung/checksum/ứng dụng, không chỉ existence. (8) dùng facts để rẽ nhánh nếu cần lệnh OS-specific, hoặc dùng module portable.

## Tổng kết

`ansible.builtin.command` phù hợp khi cần gọi một chương trình có sẵn trên managed node và không cần shell diễn giải chuỗi lệnh. `argv` truyền chương trình và tham số thành các phần tử riêng; `creates` và `removes` giới hạn việc thực thi dựa trên sự tồn tại của đường dẫn; `chdir` xác định thư mục làm việc; `register` và `changed_when`/`failed_when` giúp diễn giải kết quả. Các cơ chế này hỗ trợ tính lặp lại nhưng không thay thế module chuyên biệt hoặc xác minh nội dung, phiên bản và hậu điều kiện ứng dụng. Khi kết hợp inventory đúng, rẽ nhánh theo facts, kiểm tra trước thay đổi và triển khai có giới hạn, command là công cụ bổ trợ hữu ích trong quản lý cấu hình Ansible trên nhiều hệ điều hành.
