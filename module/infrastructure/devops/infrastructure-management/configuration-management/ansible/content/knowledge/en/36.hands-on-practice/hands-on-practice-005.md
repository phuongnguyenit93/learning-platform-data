# Bảo vệ cấu hình nhạy cảm bằng Vault và kiểm tra nguy cơ lộ log

Trong Ansible, việc lưu một mật khẩu trong **Ansible Vault** giúp tránh ghi bản rõ vào Git, nhưng **không tự bảo đảm mật khẩu sẽ không xuất hiện trong log** khi playbook chạy. Giá trị được giải mã có thể đi vào Jinja2 template, module arguments, kết quả `register`, phần `--diff`, callback của AWX/Automation Controller hoặc log của một công cụ bên ngoài. Một bài thực hành bảo mật tốt phải kiểm tra cả **dữ liệu lúc lưu trữ**, **cách Ansible sử dụng dữ liệu** và **những nơi có thể ghi lại dữ liệu**.

Bài thuộc chương **Thực hành** của mô-đun tự động hóa cấu hình hạ tầng bằng Ansible. Người học sẽ xây dựng một lab nhỏ, không cần máy production, với ba mục tiêu có thể kiểm chứng:

1. Tạo tệp biến chứa **token giả** được mã hóa bằng Vault, không đưa bản rõ vào repository.
2. Dùng playbook và template để tạo file cấu hình có token, đặt quyền file `0600`, dùng `no_log: true` và `diff: false` đúng vị trí.
3. Đọc lại trạng thái mà **không in bí mật**, sau đó quét log của những lượt chạy có `--check --diff` để phát hiện sự xuất hiện ngoài ý muốn của chuỗi giả.

Bài còn giải thích giới hạn của các biện pháp, cách tích hợp với inventory, execution environment (EE), CI/CD và AWX/Controller, cũng như cách xử lý khi một secret thật đã bị lộ.

> **Phạm vi an toàn:** Chỉ thực hiện với **token giả**, trên thư mục lab thuộc quyền người học. Không thử cố tình làm lộ credential production, không bật debug mức sâu trên hệ thống thật. Mọi lệnh chạy trong ví dụ là **hướng dẫn thực hành**, không phải kết quả đã thực thi sẵn.

## 1. Xác định mô hình đe dọa: secret có thể xuất hiện ở đâu?

Hãy giả sử ứng dụng cần cấu hình:

```ini
[service]
token=<gia_tri_bi_mat>
```

Bản thân token có thể được Ansible sử dụng ở nhiều nơi:

```mermaid
flowchart TD
    A["Git: vault.yml đã mã hóa"] --> B["Ansible control node / EE<br/>nạp và giải mã Vault"]
    B --> C["Template nhận token bản rõ"]
    C --> D["File cấu hình tại nơi chạy module"]
    C --> E["Task result / diff / stdout / stderr"]
    E --> F["Terminal / CI log / AWX job events"]
    D --> G["Ứng dụng / backup / filesystem logs"]
    H["no_log: true"] -. "Giảm rủi ro task output" .-> E
    I["diff: false"] -. "Chặn diff của task" .-> E
    J["mode 0600, quyền truy cập, IAM"] --> D
```

Cùng một chuỗi có thể bị lộ qua những đường hoàn toàn khác nhau. Vì thế, cần hiểu rõ các biện pháp:

| Biện pháp | Bảo vệ chủ yếu | Điều **không** được bảo đảm |
| --- | --- | --- |
| **Ansible Vault** | Mã hóa dữ liệu nhạy cảm khi lưu trong file/biến được Vault quản lý. | Khi module cần dùng, giá trị không còn là ciphertext; Vault không tự che mọi log hoặc bảo vệ file đích. |
| **`no_log: true`** | Che kết quả thông thường của task mà keyword này áp dụng. | Không xóa secret khỏi RAM, `register`, file đích; task khác vẫn có thể in lại giá trị. |
| **`diff: false`** | Ngăn Ansible hiển thị diff trước/sau của task. | Không che `stdout`, `stderr`, log ứng dụng, debug hay dữ liệu lưu trên host. |
| **`mode: "0600"`** | Giới hạn quyền đọc/ghi của file trên filesystem Unix theo owner. | Không ngăn root, backup có quyền, tiến trình cùng owner hoặc API bên ngoài đọc dữ liệu. |
| **`--check`** | Yêu cầu các module có hỗ trợ dự báo thay đổi. | Không ngăn việc giải mã/đọc secret, không chứng minh mọi thao tác an toàn. |
| **Secret masking của Ansible 2.22+** | Che một số giá trị đã đăng ký là secret ở điểm xuất output Ansible kiểm soát. | Không bao phủ mọi bản biến đổi, plugin tùy chỉnh, log ngoài Ansible hoặc dữ liệu đã ghi trên target. |

**Nguyên tắc học tập:** Không đặt mục tiêu “log có chữ `$REDACTED$` là xong”. Mục tiêu là giảm tối đa việc tạo đầu ra chứa secret, bảo vệ mọi đường lưu trữ và có phép thử kiểm tra những kênh log được sử dụng thực tế.

## 2. Điều kiện và tiêu chí hoàn thành lab

### Môi trường cần có

- Control node Linux, WSL hoặc một execution environment phù hợp, đã cài `ansible-core` và Python hỗ trợ.
- Bash hoặc shell tương đương để chạy lệnh kiểm tra; các đoạn `grep`, `umask` và `tee` sử dụng cú pháp Bash/POSIX.
- Quyền tạo thư mục dưới working directory của người học.
- **Không cần SSH, sudo, become hoặc kết nối mạng đến production**: inventory dùng `localhost` và `ansible_connection: local`.
- Một mật khẩu **chỉ dùng để mở Vault của lab**, được nhập qua prompt; có thể dùng mật khẩu thử nghiệm riêng, không trùng mật khẩu tổ chức.

Kiểm tra phiên bản:

```bash
ansible --version
ansible-vault --version
ansible-playbook --version
```

Với `ansible-core` 2.22 trở lên, cơ chế secret masking tự động được cải thiện. Với những phiên bản cũ hơn, cần thận trọng hơn khi xem log; **mẫu `no_log`/`diff: false` của bài vẫn cần thiết ở mọi phiên bản tương thích**.

### Tiêu chí nghiệm thu

| Mục | Điều kiện đạt |
| --- | --- |
| File Vault | `vars/vault.yml` có header `$ANSIBLE_VAULT;...`, không chứa bản rõ khi xem trực tiếp. |
| Mã nguồn | Template và playbook không hardcode token dùng để triển khai; Git không chứa plaintext/secret file sinh ra. |
| File đích | `.lab-output/private/credentials.ini` tồn tại, là file thường và có mode `0600`. |
| Nội dung | File đích chứa đúng token thử nghiệm, được so sánh qua task `assert` có `no_log`, không in bản rõ. |
| Diff | Task tạo file nhạy cảm không in diff khi chạy `--check --diff`. |
| Log | Chuỗi token giả không xuất hiện trong những log lab đã thu thập và kiểm tra. |
| Idempotency | Chạy lại với cùng đầu vào không cập nhật file khi nó đã đúng. |
| Giới hạn được ghi nhận | Không tuyên bố “an toàn tuyệt đối”: vẫn cần kiểm soát quyền, cache, callback và log ứng dụng. |

## 3. Cấu trúc dự án thực hành

Tạo một workspace lab độc lập, chẳng hạn `ansible-vault-log-lab/`:

```text
ansible-vault-log-lab/
├── inventory.yml
├── deploy.yml
├── verify.yml
├── vars/
│   └── vault.yml                # Tạo bằng ansible-vault, luôn là ciphertext
├── templates/
│   └── credentials.ini.j2      # Chỉ chứa biến Jinja2
├── .gitignore
├── .lab-output/               # Được tạo trong lúc chạy, không commit
│   └── private/
│       └── credentials.ini    # File bản rõ chỉ tồn tại trong lab
└── .logs/                     # Log lab có quyền hạn chế, không commit
```

Đây là cấu trúc **sẽ được người học tạo trong lab**, không phải yêu cầu thêm file vào repository đang được giao bài học.

**`.gitignore`** nên chứa:

```gitignore
.lab-output/
.logs/
*.retry
*.log
```

Các quy tắc này tránh vô tình commit **file đích có bản rõ** và log. Tệp `vars/vault.yml` là ciphertext nên có thể được quản lý phiên bản theo chính sách nhóm; **không ignore nó chỉ để quên kiểm soát mã hóa**. Không dùng `.gitignore` thay cho quyền filesystem, kiểm soát artifact CI hoặc review.

Tạo những thư mục ban đầu với quyền lab phù hợp:

```bash
umask 077
mkdir -p vars templates
```

`umask 077` giúp các tệp mới tạo trong phiên shell không mặc định mở quyền cho group/others. Lệnh này áp dụng cho shell hiện tại, không tự sửa quyền file đã tồn tại từ trước.

## 4. Bước 1 — Tạo biến được mã hóa bằng Vault

### 4.1. Dùng `ansible-vault create` với prompt

Trong thư mục gốc của lab:

```bash
ansible-vault create --vault-id lab@prompt vars/vault.yml
```

Ansible hỏi mật khẩu Vault, sau đó mở trình soạn thảo. **Bên trong editor**, nhập nội dung chỉ chứa token thử nghiệm:

```yaml
---
app_api_token: "LAB_TOKEN_ONLY_ABC_2026"
```

Lưu và đóng editor. Giá trị `LAB_TOKEN_ONLY_ABC_2026` được cố ý chọn làm **chuỗi giả, không có quyền truy cập hệ thống thật** và có độ dài đủ để không dễ trùng vào log thông thường. Các ví dụ kiểm tra log phía sau dùng đúng chuỗi này; nếu đổi token giả, phải đổi chuỗi tìm kiếm tương ứng.

**Quan trọng:**

- Mật khẩu dùng để **mở Vault** khác với giá trị `app_api_token` được mã hóa bên trong.
- `lab` là **Vault ID label**, giúp Ansible chọn nguồn mật khẩu; nó **không phải phân quyền truy cập** và không tự ngăn người có mật khẩu phù hợp giải mã file.
- Không ghi mật khẩu mở Vault vào `ansible.cfg` trong Git, tên file log, lệnh `-e` hoặc shell history.
- Không tạo file YAML plaintext rồi commit trước khi mã hóa; dùng `ansible-vault create` để file trên đĩa đích sau khi lưu là ciphertext.
- Editor có thể sinh swap/backup/temp file; trong môi trường thật phải cấu hình editor và thư mục tạm an toàn. `umask` chỉ là một lớp giảm rủi ro.

### 4.2. Xác nhận định dạng đã mã hóa mà không xem bản rõ

```bash
# Chỉ in dòng header của ciphertext, không in giá trị thật
head -n 1 vars/vault.yml
```

Dòng đầu có dạng:

```text
$ANSIBLE_VAULT;1.2;AES256;lab
```

Phiên bản format trong header có thể khác tùy cách tạo. Điều cần kiểm tra là **file được lưu ở định dạng Vault**, không phải dòng `app_api_token: ...` ở dạng rõ. Không dùng `cat`/`ansible-vault view` để in secret thật vào terminal rồi chụp ảnh hoặc dán log.

### 4.3. Khi nào dùng `encrypt_string`?

Ngoài mã hóa cả file, Ansible cho phép mã hóa riêng một giá trị bằng `ansible-vault encrypt_string`. Điều này hữu ích khi muốn giữ những biến không nhạy cảm ở dạng YAML đọc được, chỉ mã hóa một hoặc vài giá trị.

Tuy nhiên, với bài lab này, dùng **file-level encryption** để dễ xác nhận biến không nằm rõ trong Git. Tránh cung cấp giá trị mật khẩu qua shell arguments; nếu cần encrypt string, ưu tiên nhập qua stdin/prompt theo tài liệu chính thức và kiểm tra editor/log policy.

**Lưu ý:** Vault được giải mã khi Ansible nạp biến cần sử dụng. Việc file trên đĩa controller là ciphertext không có nghĩa nội dung file được triển khai trên target cũng vẫn mã hóa.

## 5. Bước 2 — Inventory localhost và template

### 5.1. Inventory chỉ nhắm vào môi trường lab

**`inventory.yml`**:

```yaml
---
all:
  children:
    lab:
      hosts:
        localhost:
          ansible_connection: local
          ansible_python_interpreter: "{{ ansible_playbook_python }}"
```

Với inventory này, module chạy trực tiếp trên **máy/namespace thực thi Ansible**; nếu dùng EE dạng container, đó là filesystem **bên trong container hoặc các thư mục được mount**, không mặc nhiên là host chạy Docker/Podman. Đối với bài kiểm tra này, nên dùng một thư mục lab cục bộ đã được phép ghi.

### 5.2. Template không hardcode token

**`templates/credentials.ini.j2`**:

```ini
[service]
token={{ app_api_token }}
```

Template chỉ có biến `app_api_token`. Khi Ansible render, nội dung kết quả sẽ chứa giá trị token thật **ở file đích**. Đây chính là lý do phải:

- Không cho phép diff của task template.
- Không ghi output chứa token vào log.
- Bảo vệ quyền đọc file trên filesystem.
- Kiểm soát backup, snapshot và quy trình xóa file lab.

**Không đưa `{{ app_api_token }}` vào tên task, tên job, message debug hoặc đường dẫn URL chứa query string.** Các metadata và log ngoài task có thể có chính sách che khác với nội dung module.

## 6. Bước 3 — Playbook triển khai với `no_log` và `diff: false`

**`deploy.yml`**:

```yaml
---
- name: Triển khai cấu hình nhạy cảm trong lab cô lập
  hosts: lab
  gather_facts: false

  vars_files:
    - vars/vault.yml

  vars:
    private_dir: "{{ playbook_dir }}/.lab-output/private"
    private_file: "{{ private_dir }}/credentials.ini"

  pre_tasks:
    - name: Kiểm tra token tồn tại và có kiểu hợp lệ
      ansible.builtin.assert:
        that:
          - app_api_token is defined
          - app_api_token is string
          - (app_api_token | length) >= 16
        fail_msg: "Token lab không hợp lệ"
      no_log: true

  tasks:
    - name: Tạo thư mục riêng cho bản cấu hình đã render
      ansible.builtin.file:
        path: "{{ private_dir }}"
        state: directory
        mode: "0700"

    - name: Render file chứa token nhưng che output và diff
      ansible.builtin.template:
        src: templates/credentials.ini.j2
        dest: "{{ private_file }}"
        mode: "0600"
      no_log: true
      diff: false

    - name: Chỉ đọc metadata file kết quả
      ansible.builtin.stat:
        path: "{{ private_file }}"
        get_checksum: false
      register: secret_file_metadata

    - name: Xác nhận file riêng tư đã được tạo
      ansible.builtin.assert:
        that:
          - secret_file_metadata.stat.exists | default(false)
          - secret_file_metadata.stat.isreg | default(false)
          - secret_file_metadata.stat.mode | default('') == '0600'
        fail_msg: "File đã render chưa tồn tại hoặc quyền không đạt"
```

### Những điểm quan trọng trong playbook

**`vars_files` giải mã Vault:** Ansible dùng mật khẩu đã được cung cấp qua `--vault-id` để tải `app_api_token`. Không cần đưa token vào `-e` hay inventory dạng rõ.

**`no_log: true` nằm ở task nhạy cảm:** Trong `pre_tasks`, `assert` không được in giá trị token vào lỗi. Trong task `template`, kết quả từ module được che bởi callback Ansible thông thường. Đặt keyword này **cùng cấp với `ansible.builtin.template`**, không phải bên trong tham số của module.

**`diff: false` chặn phần so sánh nội dung:** Nếu chạy toàn playbook bằng `--diff`, task template vẫn không xuất diff của file chứa token. Nó **không tự chặn stdout/stderr** hoặc dữ liệu mà tiến trình ngoài ghi log, vì vậy cần cả `no_log` và thiết kế tác vụ phù hợp.

**Quyền file:** `mode: "0600"` chỉ cho owner đọc và ghi theo quyền Unix thông thường. `mode: "0700"` trên thư mục ngăn tài khoản khác duyệt vào; root và những tiến trình có quyền cao hơn vẫn có thể đọc. Tác vụ local không có `become` nên file thuộc tài khoản đang chạy Ansible.

**Không dùng `debug` để in kết quả template:** Với file nhạy cảm, chỉ kiểm tra các hậu điều kiện không tiết lộ token, như `exists`, `isreg` và `mode`. Lệnh `stat` có thể trả thêm metadata; chỉ lưu/hiển thị những trường cần thiết và tránh đưa toàn bộ hostvars vào log.

**Không giả định task thành công đồng nghĩa bảo mật hoàn chỉnh:** Cần tiếp tục kiểm tra file không lọt vào Git, backup, artifact của CI hoặc log ứng dụng.

## 7. Bước 4 — Kiểm chứng nội dung mà không hiển thị bản rõ

Kiểm tra quyền file là cần thiết nhưng chưa đủ: file `credentials.ini` có thể có mode `0600` mà lại chứa nội dung sai. Cần đọc lại dữ liệu thực **và so sánh kín**, không hiển thị nó.

**`verify.yml`**:

```yaml
---
- name: Kiểm chứng nội dung và quyền file có secret giả
  hosts: lab
  gather_facts: false

  vars_files:
    - vars/vault.yml

  vars:
    private_file: "{{ playbook_dir }}/.lab-output/private/credentials.ini"

  tasks:
    - name: Đọc metadata nhưng không tạo checksum
      ansible.builtin.stat:
        path: "{{ private_file }}"
        get_checksum: false
      register: file_metadata

    - name: Xác minh file tồn tại và chỉ owner có quyền đọc/ghi
      ansible.builtin.assert:
        that:
          - file_metadata.stat.exists | default(false)
          - file_metadata.stat.isreg | default(false)
          - file_metadata.stat.mode | default('') == '0600'
        fail_msg: "Metadata của file nhạy cảm không đạt"

    - name: Đọc nội dung file đích vào bộ nhớ để so sánh kín
      ansible.builtin.slurp:
        src: "{{ private_file }}"
      register: secret_readback
      no_log: true

    - name: Đối chiếu bản rõ chỉ trong điều kiện assert
      ansible.builtin.assert:
        that:
          - >-
            (secret_readback.content | b64decode)
            == ('[service]\ntoken=' ~ app_api_token ~ '\n')
        fail_msg: "Nội dung cấu hình không đúng mong muốn"
      no_log: true

    - name: Đảm bảo task template không cần thay đổi sau khi đã hội tụ
      ansible.builtin.template:
        src: templates/credentials.ini.j2
        dest: "{{ private_file }}"
        mode: "0600"
      check_mode: true
      diff: false
      no_log: true
      register: no_change_expected

    - name: Xác nhận dự báo idempotency
      ansible.builtin.assert:
        that:
          - not no_change_expected.changed
        fail_msg: "File có thể chưa hội tụ hoặc đã bị sửa ngoài ý muốn"
```

**Cách đọc:**

- `slurp` đọc bytes file và trả `content` dạng base64. **Base64 không phải mã hóa bảo mật**; nếu in `secret_readback` ra log thì người khác có thể giải mã để đọc token. Vì vậy task `slurp` và phép đối chiếu chứa secret đều có `no_log: true`.
- `assert` kiểm tra nội dung chính xác với chuỗi bắt đầu bằng `[service]`, tiếp theo là token và newline. Thông báo lỗi được thiết kế tổng quát, không chứa giá trị token.
- `template` với `check_mode: true` dự báo file đã đúng, không cần thay đổi. Nó vẫn phải đọc và render secret để so sánh, nên **giữ `no_log` và `diff: false`** ngay cả ở bước kiểm thử.
- `register` vẫn giữ kết quả trong bộ nhớ trong thời gian chạy. `no_log` chỉ che kết quả của task, **không xóa secret khỏi RAM**, không tự đánh dấu mọi giá trị trong `register` là secret vĩnh viễn.

**Đây là phép kiểm chứng theo yêu cầu đã khai báo**, không chứng minh mọi chính sách bảo mật của hệ điều hành đã đúng. Trong dự án thực tế, còn phải đánh giá quyền của process ứng dụng, danh sách ACL, backup, log ứng dụng, container mounts và chính sách quản lý secret.

## 8. Bước 5 — Chạy tuần tự và xem phạm vi trước

Từ thư mục `ansible-vault-log-lab/`:

```bash
# Preflight: phân tích playbook và xác nhận đúng host lab
ansible-playbook -i inventory.yml deploy.yml \
  --vault-id lab@prompt --syntax-check

ansible-playbook -i inventory.yml deploy.yml \
  --vault-id lab@prompt --list-hosts

# Triển khai thật, chỉ vào localhost của lab
ansible-playbook -i inventory.yml deploy.yml \
  --vault-id lab@prompt --limit localhost

# Đọc lại trạng thái mà không in secret
ansible-playbook -i inventory.yml verify.yml \
  --vault-id lab@prompt --limit localhost

# Chạy lại cùng đầu vào để quan sát idempotency
ansible-playbook -i inventory.yml deploy.yml \
  --vault-id lab@prompt --limit localhost
```

**Trình tự có chủ đích:** chạy thật trong lab trước, rồi mới chạy `--check --diff` ở bước sau. Nếu thư mục đích chưa tồn tại, task tạo thư mục trong check mode có thể chỉ dự báo thay đổi mà không tạo thực, khiến task template kế tiếp khó mô phỏng đầy đủ. Đó là giới hạn của check mode, không phải lỗi bảo vệ secret.

Sau lượt triển khai, người học có thể kiểm tra quyền file mà không mở nội dung:

```bash
# Linux: chỉ hiện mode và đường dẫn; không cat credentials.ini
stat -c '%a %n' .lab-output/private/credentials.ini
```

Kết quả mode dự kiến là `600`. Nếu dùng macOS hoặc một biến thể `stat` khác, cú pháp lệnh có thể khác; `verify.yml` vẫn kiểm tra metadata bằng module Ansible.

### Phép kiểm idempotency không thay cho phép kiểm log

Lượt chạy thứ hai thường không cần thay đổi task `template` nếu input và file không đổi. Tuy vậy, `changed=0` không có nghĩa Ansible không từng giải mã token, không có log nhạy cảm hoặc file bản rõ được bảo vệ trên mọi backup. Cần kiểm riêng **đường đi của dữ liệu**.

## 9. Bước 6 — Chạy với `--check --diff` và thu log an toàn

Đây là phần chính của bài thực hành: xác nhận rằng chế độ xem thay đổi không làm xuất token giả vào các kênh log đã chọn.

**Chỉ thực hiện với token giả và thư mục lab.** Trong một môi trường production, bản thân terminal, CI log và AWX events có thể do bên thứ ba lưu lại; không dùng credential thật để “thử xem nó có lộ không”.

### 9.1. Chuẩn bị nơi lưu log có quyền hạn chế

```bash
umask 077
mkdir -p .logs
```

`umask 077` giúp file `.logs/preview.log` mới tạo không bị mở quyền đọc cho group/others theo mặc định. Nó không thay thế kiểm soát người có quyền xem build logs hoặc đọc filesystem.

### 9.2. Chạy preview và thu stdout/stderr

Các lệnh sau dùng Bash:

```bash
set -o pipefail

ANSIBLE_NOCOLOR=1 ansible-playbook -i inventory.yml deploy.yml \
  --vault-id lab@prompt --limit localhost \
  --check --diff 2>&1 | tee .logs/preview.log
```

Ý nghĩa:

- `--check` chỉ yêu cầu module mô phỏng thay đổi khi được hỗ trợ.
- `--diff` yêu cầu xuất phần khác biệt khi module có thể cung cấp.
- Task `template` có `diff: false` nên nội dung token không được xuất dưới dạng diff của task.
- Task xử lý secret có `no_log: true` nên kết quả chi tiết được che ở callback Ansible thông thường.
- `2>&1` đưa cả stderr vào cùng luồng để quét một log dễ kiểm soát.
- `tee` ghi log ra `.logs/preview.log` và đồng thời hiển thị trên terminal. Vì thế, **chỉ dùng token giả**; nếu cơ chế che bị lỗi, token vẫn có thể xuất trên màn hình/terminal recorder.
- `set -o pipefail` giúp lệnh pipeline trả trạng thái lỗi nếu `ansible-playbook` thất bại, thay vì chỉ nhìn exit status thành công của `tee`.

Nếu có callback hoặc job wrapper ghi thêm log vào đường khác, phải **kiểm tra cả đường đó**; tập tin `preview.log` chỉ là một trong nhiều nơi dữ liệu có thể xuất hiện.

### 9.3. Thu log của lượt chạy thật

```bash
set -o pipefail

ANSIBLE_NOCOLOR=1 ansible-playbook -i inventory.yml deploy.yml \
  --vault-id lab@prompt --limit localhost \
  2>&1 | tee .logs/deploy.log

ANSIBLE_NOCOLOR=1 ansible-playbook -i inventory.yml verify.yml \
  --vault-id lab@prompt --limit localhost \
  2>&1 | tee .logs/verify.log
```

Mục đích là xem cả luồng **triển khai thực** và **kiểm chứng bằng `slurp`**. Không dựa vào mỗi log của `--check`, vì các module có thể tạo loại kết quả khác nhau giữa check mode và lượt chạy thật.

### 9.4. Quét log tìm dấu hiệu lộ token giả

Sau khi chắc chắn ba file log đã được tạo, dùng lệnh sau:

```bash
# Tự xác nhận mẫu phát hiện hoạt động; không ghi token vào file
printf '%s\n' 'LAB_TOKEN_ONLY_ABC_2026' |
  grep -Fq 'LAB_TOKEN_ONLY_ABC_2026'

# Phân biệt không tìm thấy (grep trả 1) với lỗi đọc log (mã khác)
set +e
grep -Fq -- 'LAB_TOKEN_ONLY_ABC_2026' .logs/*.log
scan_rc=$?
set -e

if [ "$scan_rc" -eq 0 ]; then
  echo 'FAIL: synthetic token found in a lab log'
  exit 1
elif [ "$scan_rc" -eq 1 ]; then
  echo 'PASS: synthetic token absent from checked lab logs'
else
  echo 'ERROR: log scan could not complete'
  exit 2
fi
```

**Kỳ vọng:** `PASS` trong một lab đã cấu hình đúng. Nếu `FAIL`, **không chia sẻ file log**, kể cả khi token chỉ là giả, cho tới khi đã xác định đường đi và xử lý nguyên nhân. Trong thực tế, token giả không có giá trị sử dụng, nhưng quy trình điều tra vẫn nên giống cách xử lý một sự cố bảo mật.

**Lưu ý kỹ thuật:** bài quét chỉ phát hiện **chuỗi nguyên văn** `LAB_TOKEN_ONLY_ABC_2026` trong các file `.logs/*.log` mà shell có thể đọc. Nếu token bị biến thành base64, URL-encoding, cắt nhỏ, hash hoặc xuất trong một nguồn log khác, phép tìm này có thể không phát hiện. Không kết luận “không thể lộ secret” chỉ vì `grep` trả `PASS`.

### 9.5. Nên kiểm tra thêm những kênh nào?

| Kênh | Cách kiểm tra trong lab/staging | Giới hạn |
| --- | --- | --- |
| Terminal/stdout/stderr | `tee` vào log quyền hạn chế rồi quét chuỗi giả. | Không thấy các nguồn ngoài pipeline. |
| `log_path` của Ansible | Nếu dự án bật logging, thu file riêng với quyền hạn chế và quét. | Có thể nhận thông điệp từ thư viện Python ngoài cơ chế che. |
| AWX/Automation Controller job events | Chạy job staging với credential giả, kiểm tra event/log bằng quyền test. | Cần phân quyền, retention và kiểm tra callback của phiên bản đang dùng. |
| Callback plugin riêng | Test callback với kết quả có token giả và xác minh nơi xuất. | Plugin có thể ghi HTTP/file mà Ansible không tự kiểm soát. |
| Managed node / application logs | Xem file đích, log ứng dụng/proxy/agent chỉ với quyền phù hợp. | `no_log` không ngăn ứng dụng tự log request/config. |
| CI artifacts | Kiểm tra file log và artifact được upload/giữ lại. | UI CI có thể sao chép stdout và giữ nhiều bản. |
| Fact cache, inventory cache | Xem chính sách cache và hạn chế lưu secret. | Không phải output được `no_log` bảo vệ vĩnh viễn. |

Cần lưu **dấu vết thử nghiệm** như Ansible version, Git commit, danh sách log đã kiểm tra và kết quả pass/fail, nhưng không lưu token thật hoặc bản rõ file cấu hình của production.

## 10. Thử tình huống âm: khi một lớp bảo vệ bị thiếu

Phần này là **phân tích hoặc thử bằng token giả trong lab**, không được áp dụng lên secret thật.

### Trường hợp A — Có Vault nhưng quên `diff: false`

Một task `template` có thể vẫn render secret từ biến mã hóa, rồi khi chạy `--diff` đưa các dòng secret trước/sau vào log **nếu không có những lớp che khác bảo vệ được nó**.

**Bài học:** Vault bảo vệ file nguồn trong Git; `diff: false` kiểm soát phần so sánh của task. Trong dự án thật, nên dùng **cả `no_log: true` và `diff: false`** trên task ghi file bí mật thay vì chỉ dựa vào một cơ chế.

### Trường hợp B — Có `diff: false` nhưng quên `no_log`

Nếu một lệnh, module hoặc API trả về token trong `stdout`, `stderr` hoặc `msg`, `diff: false` **không chặn những trường đó**.

Mẫu phản ví dụ (không đưa vào playbook production):

```yaml
# PHẢN VÍ DỤ - KHÔNG CHẠY VỚI SECRET THẬT
- name: Không nên debug nội dung biến mật khẩu
  ansible.builtin.debug:
    var: app_api_token
```

`debug` có thể in giá trị ra console; những phiên bản có masking có thể che một số secret đã được đăng ký, nhưng đó không phải lý do để cho phép task debug như trên. **Xóa task** thay vì cố dựa vào một placeholder trong log.

### Trường hợp C — Đã dùng `no_log` nhưng task sau in `register`

`no_log: true` ở task A không biến mọi giá trị được tạo thành secret vĩnh viễn trong task B. Ví dụ một task sinh token và lưu `register` vẫn có thể bị task khác in ra.

Tài liệu `ansible-core` 2.22 nói rõ cơ chế **secret masking** là lớp khác với task keyword `no_log`. Nó tự nhận diện một số giá trị như dữ liệu Vault đã giải mã, tùy cách nạp và phiên bản, nhưng **không tự đánh dấu mọi nội dung của task có `no_log`**. Với secret được tạo động, có thể cần dùng filter `ansible.builtin.register_secret` khi phiên bản hỗ trợ và vẫn giữ `no_log` cho task nhạy cảm.

Ví dụ khái niệm, chỉ dành cho `ansible-core` 2.22+:

```yaml
- name: Đăng ký token đã có thành secret cho cơ chế masking
  ansible.builtin.set_fact:
    runtime_token: "{{ app_api_token | ansible.builtin.register_secret }}"
  no_log: true
```

Filter này không mã hóa token trong RAM. Nó giúp Ansible che những bản sao trùng khớp tại các điểm xuất output Ansible quản lý. Với biến Vault đã được nạp theo cơ chế tự đăng ký, bước này có thể không cần; **không xem nó là thay thế cho thiết kế không ghi log**.

### Trường hợp D — Log bị che nhưng file đích mở quyền quá rộng

Giả sử task ghi file `credentials.ini` với `mode: "0644"`. Job output có thể không hiển thị token, nhưng những user có quyền đọc file theo chính sách Unix vẫn có thể truy cập nó.

**Bài học:** bảo vệ output và bảo vệ file đích là **hai biện pháp độc lập**. Dùng `mode: "0600"` hoặc ACL/ownership phù hợp với người cần đọc secret, kiểm soát backup và tài khoản chạy ứng dụng. Với file chứa private key, thông thường nên kiểm soát nghiêm hơn nữa theo chính sách platform.

### Trường hợp E — Bật chế độ debug rất sâu

`ANSIBLE_DEBUG`, một số đường kết nối persistent, callback bên thứ ba hoặc thư viện Python có thể đưa raw dữ liệu ra ngoài lớp masking thông thường. **Không bật `ANSIBLE_DEBUG=1` để thử phát hiện lộ secret với credential thật**.

Nếu cần điều tra sâu, tái hiện trên lab với token giả, giới hạn quyền truy cập, không dùng production secrets và bảo đảm có kế hoạch xóa log/thu hồi credential theo quy định.

## 11. Giới hạn thực tế của secret masking từ `ansible-core` 2.22

Từ `ansible-core` 2.22, Ansible cung cấp cơ chế masking cho **những giá trị đã được đăng ký là secret**, ví dụ một số dữ liệu Vault đã giải mã, tham số module được tác giả đánh dấu bí mật, password prompt và giá trị đăng ký qua filter chuyên dụng. Trong output do Ansible kiểm soát, những giá trị phù hợp có thể được thay bằng `$REDACTED$`.

Nhưng **masking chỉ mang tính best effort**:

- Secret được base64-encode, URL-encode, chuyển chữ hoa, hash hoặc biến đổi khác sẽ không tự được che nếu nó không còn trùng giá trị đã đăng ký.
- Plugin/ứng dụng viết trực tiếp ra log hoặc HTTP ngoài đường xuất output được Ansible kiểm soát có thể bỏ qua lớp masking.
- Fact cache, inventory cache và file trên target không tự được masking.
- Persistent connection logging và một số log của thư viện Python có những giới hạn riêng.
- Secret quá ngắn có thể bị che nhầm các chuỗi bình thường, thậm chí làm lộ cấu trúc mẫu qua vị trí placeholder.
- Các tiến trình worker đồng thời không nhất thiết chia sẻ đầy đủ giá trị secret vừa được đăng ký; raw output trong đường debug có thể xuất trước khi secret được nhận diện.

Điểm quan trọng nhất cho bài thực hành: **`no_log: true` và `diff: false` vẫn cần thiết khi task xử lý dữ liệu nhạy cảm**, ngay cả khi runtime đã có masking mới. Không bao giờ dùng sự xuất hiện của `$REDACTED$` làm bằng chứng rằng file hoặc thông tin đăng nhập đã an toàn ở mọi nơi.

## 12. Kết hợp với Ansible Vault trong dự án nhiều host

Lab dùng localhost để dễ kiểm chứng, nhưng trong dự án thật dữ liệu có thể đến từ:

- `group_vars` và `host_vars` của nhiều nhóm/host.
- Role defaults/vars và templates Jinja2.
- Credential/vault password của AWX/Automation Controller.
- Secret manager, lookup plugin hoặc API.
- CI/CD inject biến môi trường/credential file.
- Execution environment với dependency và callback được đóng gói.

### 12.1. Tách theo môi trường và trách nhiệm

Ví dụ cách đặt biến đã mã hóa:

```text
inventory/
├── staging/
│   ├── hosts.yml
│   └── group_vars/
│       └── app/
│           └── vault.yml        # mã hóa, dùng Vault ID staging
└── production/
    ├── hosts.yml
    └── group_vars/
        └── app/
            └── vault.yml        # mã hóa, dùng Vault ID production
```

Đây là ví dụ tổ chức, không yêu cầu dùng cùng mật khẩu Vault cho nhiều môi trường. Với production, phải có quyền quản trị, nguồn mật khẩu và phân quyền secret riêng. **Vault ID label không kiểm soát ai được đọc file**, mà chỉ hỗ trợ phân biệt nguồn mật khẩu/metadata. Người có ciphertext và mật khẩu phù hợp có thể giải mã nội dung.

### 12.2. Secret trong AWX/Automation Controller

Nếu dùng Controller:

1. Dùng Credential hoặc cơ chế secret management được platform hỗ trợ để cấp vault password/SSH/API credential.
2. Giới hạn quyền Launch Job Template, xem Job Events và sử dụng Credentials theo RBAC.
3. Giữ Project và Execution Environment ở revision/digest đã review.
4. Không bật Prompt on Launch cho extra vars tùy ý nếu điều đó cho phép override dữ liệu nhạy cảm ngoài ý định.
5. Với task template có secret, giữ `no_log: true`/`diff: false` trong **mã playbook**; không dựa hoàn toàn vào cách UI che giá trị.
6. Chạy job staging với secret giả, kiểm tra job events/callback/exported log rồi mới chuyển quy trình tương ứng sang production.

**Cùng một image EE không có nghĩa cùng quyền truy cập secret.** Credentials phải được cấp cho đúng job và target. Khi mount file password hoặc SSH agent vào container, cần bảo vệ quyền và lifetime của mount/socket.

### 12.3. Quản lý file kết quả trên nhiều host

Trên Linux target, một file secret phải đặt đúng owner/group/mode, chỉ process thực sự cần dùng mới được đọc. Nếu role chạy `become: true`, quyền file và chính sách sudo phải được đánh giá cùng nhau. Khi dùng `serial` để rollout, token có thể xuất hiện ở nhiều host nhưng vẫn phải được bảo vệ trên **từng host**, không chỉ trên controller.

Sao lưu cấu hình, restore, snapshot và log ứng dụng có thể nhân bản secret ngoài phạm vi Vault. Có kế hoạch **rotation/revocation** khi secret không còn cần hoặc bị nghi lộ, thay vì coi mã hóa file YAML ban đầu là đủ.

## 13. Khi phát hiện lộ secret trong log thì xử lý thế nào?

Nếu phép quét lab tìm thấy token giả, mục tiêu là **tìm đường rò rỉ**, không phải chỉ xóa từ khóa khỏi log:

```mermaid
flowchart TD
    A["Phát hiện giá trị nhạy cảm trong log"] --> B{"Chỉ là token giả trong lab?"}
    B -->|Có| C["Ngừng chia sẻ log, giữ bản điều tra hạn chế"]
    B -->|Không / có thể là credential thật| D["Kích hoạt quy trình ứng cứu và hạn chế truy cập"]
    C --> E["Xác định task, callback, diff, stderr,<br/>file output và thời điểm xuất"]
    D --> F["Thu hồi/luân chuyển secret theo hệ thống liên quan"]
    F --> E
    E --> G["Sửa nguồn rò rỉ và kiểm tra phạm vi ảnh hưởng"]
    G --> H["Thử lại với token giả trên đúng runtime"]
    H --> I["Xác nhận các kênh log đã kiểm tra đạt"]
```

Với **credential thật**, các bước ưu tiên thường gồm:

1. **Hạn chế phát tán:** ngăn chia sẻ log/ticket/artifact, giới hạn quyền đọc và tạm dừng workflow gây lộ.
2. **Đánh giá phạm vi:** secret nào, thời gian nào, những hệ thống/job/artifact/bản sao log nào đã nhận được nó.
3. **Thu hồi hoặc luân chuyển:** đổi token/password, vô hiệu hóa credential cũ, cập nhật nơi phụ thuộc theo quy trình.
4. **Xử lý log theo chính sách:** kiểm soát hoặc xóa bản có secret khi được phép, nhưng giữ bằng chứng điều tra theo yêu cầu an toàn và tuân thủ; không che giấu sự cố.
5. **Sửa nguyên nhân:** thêm `no_log`/`diff: false` đúng nơi, loại `debug`, sửa callback, tránh command arguments và kiểm tra backup/cache.
6. **Thử lại bằng dữ liệu giả:** xác nhận không còn lộ qua những đường đã được nhận diện.
7. **Ghi bài học vận hành:** owner, phạm vi ảnh hưởng, quyết định khôi phục, yêu cầu cập nhật playbook/EE/Controller.

Đối với **token giả** của bài, không cần luân chuyển credential thực vì nó không có quyền. Nhưng bài tập tốt vẫn phải **nêu chính xác đường log nào lộ và vì sao**, thay vì chỉ xóa log rồi báo pass.

## 14. Các lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| `ansible-vault create` báo file tồn tại | File đã tạo từ trước hoặc không đúng vị trí. | Không ghi đè; dùng `ansible-vault edit` đúng Vault ID nếu là file hợp lệ. |
| `Decryption failed` | Vault password sai, thiếu `--vault-id` hoặc file không đúng ciphertext. | Kiểm tra nhãn Vault và nguồn mật khẩu; không in bản rõ. |
| Playbook báo `app_api_token is undefined` | Không nạp `vars/vault.yml`, sai key, nhầm project path. | Kiểm tra `vars_files`, key, inventory và nguồn biến. |
| `template` không tìm thấy `.j2` | File template nằm ngoài project/mount hoặc sai đường dẫn. | Kiểm tra source trên **control node/EE**, không sửa nhầm file đích. |
| Không ghi được `.lab-output/private` | Quyền filesystem hoặc user của EE/localhost không phù hợp. | Kiểm tra owner, mount và `playbook_dir` ở nơi Ansible thực thi. |
| Verify báo mode khác `0600` | File cũ, permission của user hoặc module không áp dụng như dự kiến. | Đọc metadata, kiểm tra ownership, chạy lại lab và xác minh. |
| `--check --diff` lỗi khi chưa có thư mục | Check mode không tạo thật thư mục phụ thuộc. | Hội tụ lab trước khi preview hoặc thiết kế preflight riêng. |
| `grep` phát hiện token giả | Có dữ liệu lộ ở một log được quét. | Xác định task/callback/diff; không chia sẻ log; sửa nguyên nhân. |
| `grep` không thấy token nhưng AWX log vẫn chứa | Job events/callback/artifact khác không nằm trong `.logs`. | Mở rộng phạm vi audit và kiểm soát log platform. |
| Có `no_log` nhưng task `debug` vẫn in giá trị | Keyword chỉ che task được áp dụng; masking có giới hạn. | Xóa debug, che task sau hoặc dùng xử lý secret theo phiên bản hỗ trợ. |
| Log an toàn nhưng target file bị đọc được bởi user khác | Mode/owner/ACL/backup không đạt. | Siết quyền file và quản trị filesystem/credential. |

## 15. Checklist nghiệm thu bài thực hành

- [ ] Lab chỉ sử dụng **token giả** và `localhost`/host test có quyền; không đưa credential production vào bài thử.
- [ ] Đã tạo `vars/vault.yml` bằng `ansible-vault create --vault-id lab@prompt`, file là ciphertext.
- [ ] Mật khẩu Vault không nằm trong Git, command-line, log, artifact hoặc file plaintext có quyền rộng.
- [ ] Template chỉ tham chiếu `app_api_token`, không hardcode token đã sử dụng.
- [ ] File kết quả nằm trong `.lab-output/` và thư mục này bị ignore khi commit.
- [ ] Thư mục bí mật có mode `0700` và file có mode `0600`.
- [ ] Task có thể xử lý token sử dụng `no_log: true` và task template có `diff: false`.
- [ ] Không có task `debug` in token, toàn bộ `hostvars`, `register` nhạy cảm hoặc dữ liệu `slurp`.
- [ ] `verify.yml` đọc metadata, so sánh nội dung kín và dự báo idempotency bằng `check_mode: true`.
- [ ] Đã kiểm tra `--syntax-check`, `--list-hosts` và thực hiện trên đúng môi trường lab.
- [ ] Đã chạy lượt thật và lượt `--check --diff` với token giả, thu log trong thư mục quyền hạn chế.
- [ ] Đã quét stdout/stderr và các file log được chọn, phân biệt `PASS`, `FAIL` và lỗi quét.
- [ ] Có thể giải thích vì sao `grep` không bảo đảm phát hiện biến thể base64, hash hoặc log nằm ở hệ thống khác.
- [ ] Biết giới hạn masking từ `ansible-core` 2.22 và vì sao nó không thay `no_log`.
- [ ] Có kế hoạch kiểm tra thêm AWX job events, callbacks, fact cache, target logs và CI artifacts nếu dùng các thành phần đó.
- [ ] Biết cần thu hồi/luân chuyển credential **thật** ngay khi có nguy cơ rò rỉ, không chỉ xóa log.
- [ ] Không dùng kết quả lab để khẳng định production an toàn nếu runtime, callback, connection và quyền khác nhau.

**Kết luận:** Vault bảo vệ **dữ liệu nhạy cảm đang được lưu**, `no_log: true` giảm lộ **kết quả task**, `diff: false` ngăn lộ **nội dung so sánh**, còn quyền file và kiểm soát log bảo vệ những nơi dữ liệu đi qua sau khi giải mã. Trong Ansible, không có một keyword đơn lẻ nào bảo đảm secret luôn được giữ kín. Kỹ năng quan trọng là **thiết kế luồng dữ liệu**, xác minh file đã triển khai mà không in bản rõ và chủ động kiểm tra các kênh log bằng dữ liệu giả trước khi vận hành nhiều máy thật.

### Tài liệu tham khảo chính thức

- [Ansible — Encrypting content with Ansible Vault](https://docs.ansible.com/projects/ansible/latest/vault_guide/vault_encrypting_content.html)
- [Ansible — Using encrypted variables and files](https://docs.ansible.com/projects/ansible/latest/vault_guide/vault_using_encrypted_content.html)
- [Ansible — Logging Ansible output and no_log](https://docs.ansible.com/projects/ansible/latest/reference_appendices/logging.html)
- [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)
- [Ansible — Masking secrets in Ansible output (ansible-core 2.22+)](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_secret_masking.html)
- [Ansible — ansible.builtin.template](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/template_module.html)
- [Ansible — ansible.builtin.slurp](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/slurp_module.html)
- [Ansible — ansible.builtin.stat](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/stat_module.html)
