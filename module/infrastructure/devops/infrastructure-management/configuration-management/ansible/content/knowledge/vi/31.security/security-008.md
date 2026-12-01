# Kiểm soát shell injection và dữ liệu không tin cậy trong Ansible

Ansible giúp tự động hóa cấu hình hạ tầng bằng inventory, kết nối SSH/WinRM, playbook, module, Jinja2, roles, collections và Vault. Tuy nhiên, **dữ liệu được đưa vào playbook không phải lúc nào cũng đáng tin**. Một tên file từ inventory, giá trị `--extra-vars`, kết quả API, output từ máy được quản lý hoặc thông tin pull request có thể bị biến thành **cú pháp lệnh** nếu được nối thẳng vào một câu lệnh shell.

Ví dụ, task có vẻ đơn giản:

~~~yaml
# VÍ DỤ KHÔNG AN TOÀN — không sử dụng trong môi trường thực.
- name: Tìm chuỗi trong log bằng shell
  ansible.builtin.shell: "grep {{ search_term }} /var/log/example-app/app.log"
~~~

Nếu `search_term` do người khác nhập và có ký tự đặc biệt của shell, nội dung này không còn là một đối số tìm kiếm thuần túy. Shell có thể phân tách nó thành lệnh, chuyển hướng output hoặc thực hiện biểu thức khác. Nếu task dùng `become: true`, lệnh ngoài dự kiến còn có thể chạy với đặc quyền cao trên managed node.

**Hướng phòng vệ ưu tiên:** không cần shell thì **không gọi shell**; dùng module chuyên dụng hoặc `ansible.builtin.command` với `argv`. Nếu thật sự cần shell, giới hạn cấu trúc lệnh ở phần code đáng tin, dùng `ansible.builtin.quote` cho **từng đối số POSIX**, kiểm tra schema/allowlist và rà soát quyền thực thi. Đừng xem `no_log`, Ansible Vault hoặc `--check` là biện pháp ngăn shell injection.

Bài thuộc chương **Bảo mật** của module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`. Mục tiêu là giúp bạn thiết kế playbook và CI/CD an toàn khi tự động hóa cấu hình nhiều máy nhất quán, đặc biệt tại ranh giới giữa **dữ liệu không tin cậy, quyền thực thi trên control node và quyền trên managed nodes**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích đường đi của dữ liệu từ inventory, variables, CI, API và kết quả module tới shell hoặc ứng dụng đích.
2. Phân biệt **shell injection**, **argument/option injection**, **path traversal**, **template/config injection** và **SSRF**; hiểu tại sao các biện pháp phòng vệ khác nhau.
3. Chọn `ansible.builtin.command` với `argv` thay cho `ansible.builtin.shell`, `raw`, `script` hoặc `lookup('pipe')` khi không cần shell.
4. Áp dụng `ansible.builtin.quote` đúng phạm vi **một đối số shell POSIX** và hiểu giới hạn của nó.
5. Kiểm tra kiểu, allowlist, đường dẫn, lệnh được phép và quyền của runtime trước khi dùng input.
6. Hiểu việc lookup, filter, action/callback plugins có thể chạy **trên control node**, không phải trên máy đích.
7. Dùng `assert`, `stat`, module declarative, `no_log` và kiểm thử dữ liệu đối kháng trên môi trường lab.
8. Phân biệt hướng xử lý trên Windows PowerShell/CMD với shell POSIX.
9. Tạo checklist an toàn cho code review và triển khai qua CI/CD.

## 2. Hiểu ranh giới tin cậy của dữ liệu

Một giá trị là **không tin cậy** nếu người hoặc hệ thống khác có thể tác động tới nó mà không có cùng quyền/trách nhiệm như tác giả playbook. Đừng đánh giá mức tin cậy chỉ dựa vào đuôi `.yml` hoặc việc dữ liệu đã đi qua Ansible.

| Nguồn dữ liệu | Ví dụ | Vì sao cần kiểm tra? |
|---|---|---|
| Inventory hoặc `group_vars` | `archive_name`, `target_path`, `hostname` | Có thể bị sửa qua PR, dynamic inventory hoặc nguồn quản trị khác |
| `--extra-vars` | `release_id`, `user_filter` | Có độ ưu tiên cao và có thể ghi đè biến dự án nếu không kiểm soát |
| Survey từ Controller | Tên user, nhãn triển khai, path | Input người dùng không mặc nhiên là cú pháp lệnh an toàn |
| CI variables/webhook/PR metadata | Branch name, file name, release tag | Contributor có thể điều khiển các trường này |
| API/HTTP response | Path, URL, JSON field | Phản hồi từ hệ thống bên ngoài có thể sai hoặc bị thay đổi |
| `register.stdout` / `set_fact` | Output của lệnh, ứng dụng, host facts | Managed node có thể bị xâm nhập hoặc trả dữ liệu ngoài dự kiến |
| Lookup plugins | `env`, `file`, `pipe`, custom lookups | Nhiều lookup chạy trên control node với quyền của runner |
| Collections/roles/plugins bên ngoài | Tên lệnh, callback, action plugin | Code được tải về có thể thực thi trên controller hoặc managed node |

Ví dụ: `release_id` được build pipeline tự sinh không phải lúc nào cũng an toàn. Nếu PR có thể sửa script sinh release ID, giá trị cuối cùng vẫn bắt nguồn từ một vùng ít tin cậy.

### Sơ đồ đường đi của dữ liệu

~~~mermaid
flowchart LR
    A["Inventory, extra-vars, PR<br/>API / stdout / lookup"] --> B["Jinja2 đánh giá biểu thức"]
    B --> C{"Dữ liệu đi đến đâu?"}
    C --> D["Module declarative<br/>copy, file, uri..."]
    C --> E["command argv<br/>không gọi shell"]
    C --> F["shell / raw / pipe lookup<br/>thực thi chuỗi lệnh"]
    D --> G["Còn rủi ro về path, URL,<br/>format, quyền, target semantics"]
    E --> H["Không có shell injection<br/>vẫn có option/argument injection"]
    F --> I["Có nguy cơ shell injection<br/>nếu nối input chưa bảo vệ"]
~~~

**Điểm mấu chốt:** Cùng một chuỗi `foo; bar` là dữ liệu vô hại khi truyền như một đối số literal, nhưng có thể mang nghĩa cú pháp khi đi qua shell. Dữ liệu không “tự biến thành lệnh”; rủi ro phát sinh tại **nơi diễn giải dữ liệu thành cú pháp của một ngôn ngữ khác**.

## 3. Shell injection khác argument injection như thế nào?

### Shell injection

Shell trên Linux/POSIX nhận một chuỗi lệnh rồi xử lý các ký hiệu như:

- `;`, `&&`, `||`: nối hoặc quyết định có chạy lệnh khác.
- `|`: tạo pipeline.
- `>`, `>>`, `<`: chuyển hướng input/output.
- `$()`, dấu backtick: thực hiện command substitution.
- `*`, `?`: glob trên các tên file.
- Khoảng trắng, quote, xuống dòng: ảnh hưởng tới cách tách và phân tích cú pháp.

Giả sử một giá trị minh họa:

~~~yaml
search_term: "ERROR; printf DEMO"
~~~

Khi được nối vào shell không qua quoting, ký tự `;` có thể chuyển phần `printf DEMO` thành một lệnh riêng. Đây là ví dụ *chỉ để học*; không chèn payload vào hệ thống production để thử.

### Argument/option injection

Ngay cả khi **không sử dụng shell**, một chương trình vẫn có thể diễn giải input như option hoặc subcommand:

~~~yaml
# Có thể gây sai hành vi nếu user_value bắt đầu bằng dấu -
- name: Gọi chương trình không qua shell nhưng chưa tách option
  ansible.builtin.command:
    argv:
      - /usr/bin/grep
      - "{{ user_value }}"
      - /var/log/example-app/app.log
~~~

Nếu `user_value` là `-R`, chương trình có thể xem đó là một flag thay vì mẫu cần tìm. `argv` bảo vệ khỏi **shell parsing**, nhưng không thay đổi parser của `grep`.

Giải pháp khi chương trình hỗ trợ dấu phân tách `--`:

~~~yaml
- name: Xem input như một chuỗi tìm kiếm literal
  ansible.builtin.command:
    argv:
      - /usr/bin/grep
      - -F
      - -- 
      - "{{ user_value }}"
      - /var/log/example-app/app.log
    expand_argument_vars: false
  register: grep_result
  changed_when: false
  failed_when: grep_result.rc not in [0, 1]
  no_log: true
~~~

Ở đây:

- `-F`: tìm chuỗi cố định, không hiểu pattern như regular expression.
- `--`: báo hết option; chuỗi sau đó là operand, kể cả bắt đầu bằng `-`.
- `argv`: Ansible gửi một danh sách đối số, không chạy qua shell.
- `expand_argument_vars: false`: giữ các chuỗi kiểu `$HOME` nguyên văn; tùy chọn này có từ **ansible-core 2.16**. Với phiên bản cũ cần kiểm tra khả năng tương thích và chọn thiết kế phù hợp.
- `grep` trả `0` khi có kết quả và `1` khi không có kết quả; `2` trở lên thường là lỗi. `failed_when` cho phép coi không tìm thấy là kết quả thông thường.
- `no_log: true` tránh in nội dung log và chuỗi tìm kiếm nếu chúng có thể nhạy cảm.

**Không phải mọi chương trình đều hỗ trợ `--`.** Một số command-line tools hoặc subcommands diễn giải tham số khác nhau. Cần đọc tài liệu ứng dụng và kiểm tra cả những trường hợp input bắt đầu bằng `-`, `@`, dấu gạch chéo hoặc tên subcommand đặc biệt.

## 4. Lựa chọn đầu tiên: module chuyên dụng thay vì shell

| Nhiệm vụ | Cách rủi ro hơn | Cách ưu tiên |
|---|---|---|
| Tạo thư mục/tệp | `shell: mkdir ...` | `ansible.builtin.file` |
| Copy/ghi file | `shell: echo ... > ...` | `ansible.builtin.copy` hoặc `template` |
| Quản lý package | `shell: apt/yum ...` với chuỗi tự ghép | `ansible.builtin.apt`, `dnf` hoặc package module phù hợp |
| Quản lý service | `shell: systemctl ...` | `ansible.builtin.service` hoặc `systemd_service` |
| Gọi API HTTP | `shell: curl ...` | `ansible.builtin.uri` |
| Tải file từ URL tin cậy | `shell: wget ...` | `ansible.builtin.get_url` |
| Đọc metadata file | `shell: stat ...` | `ansible.builtin.stat` |
| Tìm file | `shell: find ...` | `ansible.builtin.find` |
| Sửa một dòng config | `shell: sed -i ...` | `ansible.builtin.lineinfile`/`replace` với pattern rõ |
| Tạo user | `shell: useradd ...` | `ansible.builtin.user` |
| Chạy executable không cần pipe/glob | `ansible.builtin.shell` | **`ansible.builtin.command` với `argv`** |

Lợi ích của module chuyên dụng không chỉ là giảm injection: chúng thường có logic idempotence, check mode, diff, kiểm soát owner/mode và kiểu dữ liệu rõ hơn.

**Giới hạn:** module chuyên dụng cũng có thể nhận một **URL, path hoặc nội dung file nguy hiểm**. Chuyển từ `curl` sang `uri` xử lý rủi ro shell parsing, nhưng nếu URL do user kiểm soát, vẫn phải ngăn yêu cầu truy cập endpoint nội bộ không được phép.

## 5. `ansible.builtin.command` và `argv`

### 5.1. Hai cách gọi khác nhau

Kém bền vững khi đối số có khoảng trắng:

~~~yaml
- name: Dùng cmd dạng chuỗi
  ansible.builtin.command:
    cmd: "/usr/bin/grep -F {{ user_value }} /var/log/example-app/app.log"
~~~

Chương trình vẫn **không chạy qua shell**, nhưng cách Ansible tách chuỗi command thành argument có thể không phản ánh operand người viết mong muốn. Dùng `argv` để biểu đạt ranh giới từng đối số:

~~~yaml
- name: Dùng argv cho từng tham số riêng biệt
  ansible.builtin.command:
    argv:
      - /usr/bin/grep
      - -F
      - --
      - "{{ user_value }}"
      - /var/log/example-app/app.log
    expand_argument_vars: false
  changed_when: false
~~~

Không ghép tất cả thành một chuỗi rồi cho vào `argv[1]`:

~~~yaml
# KHÔNG ĐÚNG: đây là một đối số duy nhất, không phải ba đối số.
argv:
  - /usr/bin/grep
  - "-F -- {{ user_value }}"
  - /var/log/example-app/app.log
~~~

### 5.2. Khi nào `argv` vẫn chưa đủ?

`argv` không thể tự bảo vệ nếu:

- Bạn gọi **shell interpreter** như `/bin/sh -c` hoặc `bash -c` với nội dung do user kiểm soát. Lúc này shell vẫn diễn giải input.
- Chương trình thực thi đối số như **code**: `python -c`, `node -e`, `awk`, `sed` script, SQL query, Terraform expression.
- Chương trình hiểu operand như **option, subcommand hoặc đường dẫn đặc biệt**.
- Chương trình thực hiện network request, ghi file hoặc thay đổi quyền theo dữ liệu đầu vào.
- Bản thân executable được lấy từ biến không tin cậy, ví dụ `argv[0] = {{ user_executable }}`.
- Đường dẫn được nhận là symlink trỏ ra ngoài vùng cho phép.

Vì vậy, ngoài `argv`, cần kiểm tra **executable cố định, option allowlist, operand schema và quyền tài khoản chạy**.

## 6. Nếu bắt buộc dùng shell: `quote` đúng phạm vi

Một số công việc cần pipeline, redirect hoặc cú pháp shell. Ansible có filter `ansible.builtin.quote` sử dụng cơ chế quoting tương ứng `shlex.quote` của Python, dành cho **POSIX shell**.

~~~yaml
- name: Đếm số dòng chứa một chuỗi literal
  ansible.builtin.shell: >-
    /usr/bin/grep -F -- {{ search_term | ansible.builtin.quote }}
    /var/log/example-app/app.log | /usr/bin/wc -l
  register: line_count
  changed_when: false
  no_log: true
~~~

Ở đây `search_term` được quote thành **một token shell POSIX**. Cấu trúc pipeline và đường dẫn cố định do playbook tin cậy quyết định. Tuy nhiên, đây vẫn là pipeline: exit status mặc định thường là status của lệnh cuối `wc`, nên lỗi của `grep` có thể không làm task thất bại.

Nếu thật sự cần `bash` cùng `pipefail` trên một host có Bash:

~~~yaml
- name: Đếm kết quả và không bỏ qua lỗi pipeline
  ansible.builtin.shell: |
    set -o pipefail
    /usr/bin/grep -F -- {{ search_term | ansible.builtin.quote }} /var/log/example-app/app.log |
      /usr/bin/wc -l
  args:
    executable: /bin/bash
  register: count_result
  changed_when: false
  no_log: true
~~~

Với `pipefail`, `grep` trả `1` khi không khớp vẫn khiến task thất bại; nếu đó là trạng thái bình thường, phải xử lý return code có chủ đích. Vì thế **phương án `command/argv` và kiểm tra `rc` riêng thường đơn giản hơn**.

### Ba giới hạn quan trọng của `quote`

1. Nó bảo vệ **một đối số shell POSIX**, không làm sạch toàn bộ câu lệnh. Nếu gọi `quote` lên nguyên script có sẵn shell metacharacters, bạn có thể làm script mất ý nghĩa hoặc vẫn giữ lỗi ở chỗ nối khác.
2. Nó **không** ngăn chương trình diễn giải một operand như `--delete`, tùy ứng dụng. Dùng `--` hoặc allowlist khi chương trình có parser option.
3. Nó **không** phải bộ lọc dành cho PowerShell, Windows `cmd.exe`, SQL, JSON, YAML, regex, URL, HTML hay DSL cấu hình dịch vụ. Mỗi ngữ cảnh cần cách tạo dữ liệu an toàn riêng.

### Vì sao tự bọc nháy đôi chưa đủ?

~~~yaml
# KHÔNG AN TOÀN nếu search_term có cú pháp shell phù hợp
ansible.builtin.shell: 'grep "{{ search_term }}" /var/log/example-app/app.log'
~~~

Dấu nháy kép của shell POSIX vẫn cho phép một số phép mở rộng như command substitution. Do đó, **đừng dùng “thêm một cặp nháy” như bằng chứng ngăn injection**. Dùng `argv` nếu không cần shell; nếu cần, quote đúng từng argument.

## 7. Dữ liệu không tin cậy và đường dẫn: tránh path traversal

Nếu input người dùng xác định nơi ghi, xóa hoặc giải nén file, vấn đề có thể là **ghi ra ngoài thư mục được phép** chứ không phải shell injection.

~~~yaml
# KHÔNG AN TOÀN nếu release_name có chứa ../ hoặc đường dẫn tuyệt đối
- name: Ghi theo tên bản phát hành không kiểm soát
  ansible.builtin.copy:
    src: artifact.txt
    dest: "/srv/releases/{{ release_name }}/artifact.txt"
~~~

Một giá trị chứa `../` có thể thay đổi nơi ghi thực tế. Ngoài ra, đường dẫn dưới `/srv/releases` có thể chứa **symlink** dẫn ra ngoài thư mục tin cậy. `copy` không phải sandbox bảo vệ file system.

### Cách tổ chức tốt hơn

1. Đặt **thư mục gốc cố định** trong playbook hoặc chính sách đã duyệt.
2. Nhận input như **mã định danh**, không phải đường dẫn tùy ý.
3. Áp dụng **allowlist ký tự** và độ dài theo yêu cầu nghiệp vụ.
4. Xác minh loại đối tượng và symlink hiện có bằng `stat follow: false`.
5. Không cho user input quyết định `state: absent`, thao tác xóa đệ quy hoặc file root-owned mà không có xác nhận.
6. Giới hạn user của task, quyền directory, mount/ACL; nhớ rằng check trước/sau riêng rẽ vẫn có thể gặp race nếu đối tượng bị thay giữa hai thao tác.

Ví dụ preflight:

~~~yaml
- name: Kiểm tra release ID như một định danh ngắn
  ansible.builtin.assert:
    that:
      - release_id is match('^[a-z][a-z0-9_-]{0,31}$')
    fail_msg: "release_id chỉ được có chữ thường, số, _ hoặc -; tối đa 32 ký tự."

- name: Kiểm tra thư mục release chưa bị symlink chiếm chỗ
  ansible.builtin.stat:
    path: "/srv/releases/{{ release_id }}"
    follow: false
  register: release_stat

- name: Chặn đường dẫn đã tồn tại nhưng không phải thư mục thật
  ansible.builtin.assert:
    that:
      - >-
        not release_stat.stat.exists or
        (release_stat.stat.isdir | default(false))
    fail_msg: "Đường dẫn release đã tồn tại dưới loại không được phép."
~~~

**Lưu ý:** Regex là một lớp kiểm soát cho chính `release_id`, không kiểm soát toàn bộ filesystem. Nếu `/srv/releases` hoặc thư mục cha do người khác có quyền ghi, attacker có thể thay symlink giữa check và ghi. Dùng owner/mode phù hợp, tránh thư mục cha world-writable và cân nhắc triển khai trên nơi lưu trữ đáng tin.

### Trường hợp xóa file

~~~yaml
# NGUY HIỂM: không dùng khi đường dẫn đến từ nguồn chưa được xác thực.
- name: Không xóa đường dẫn tự do
  ansible.builtin.file:
    path: "{{ arbitrary_target_path }}"
    state: absent
~~~

`state: absent` với directory có thể xóa đệ quy. **Chỉ nhận resource ID thuộc danh sách đã duyệt**, xây path từ root cố định, rà soát symlink và có chính sách rollback/backup. Việc biến input thành `argv` **không liên quan** đến an toàn của thao tác `file state: absent`.

## 8. URL, endpoint và SSRF: không có shell vẫn có rủi ro

Một URL do input quyết định có thể khiến Ansible truy cập địa chỉ nội bộ hoặc endpoint nhạy cảm mà người nhập không được phép gọi. Đây có thể là **server-side request forgery (SSRF)** hoặc sử dụng sai credential, không phải shell injection.

~~~yaml
# Chưa an toàn nếu URL từ người dùng chưa được kiểm tra.
- name: Gọi URL tùy ý từ managed node
  ansible.builtin.uri:
    url: "{{ user_supplied_url }}"
    method: GET
~~~

Để kiểm soát, ánh xạ **tên thao tác** sang các URL đã được phê duyệt:

~~~yaml
---
- name: Kiểm tra một endpoint thuộc allowlist
  hosts: app_servers
  gather_facts: false

  vars:
    api_action: health
    allowed_api_endpoints:
      health: https://api.example.internal/v1/health
      status: https://api.example.internal/v1/status

  tasks:
    - name: Chỉ cho phép thao tác đã khai báo
      ansible.builtin.assert:
        that:
          - api_action in allowed_api_endpoints

    - name: Gọi endpoint đã được chọn sẵn
      ansible.builtin.uri:
        url: "{{ allowed_api_endpoints[api_action] }}"
        method: GET
        validate_certs: true
        follow_redirects: none
        use_proxy: false
        status_code: 200
      register: api_result
      changed_when: false
~~~

`api.example.internal` là địa chỉ minh họa, không phải một dịch vụ được triển khai sẵn. `follow_redirects: none` giúp không tự chạy theo redirect tới host khác; `use_proxy: false` chỉ phù hợp khi policy mạng quy định kết nối trực tiếp. Vẫn phải kiểm soát DNS, firewall, proxy được dùng ở các tác vụ khác và quyền của managed node.

**Không dùng regex kiểu `^https://` làm biện pháp allowlist duy nhất:** HTTPS xác minh mã hóa/kết nối nhưng không chứng minh endpoint đúng phạm vi tổ chức.

## 9. Input độc hại trong template, cấu hình và dữ liệu có cấu trúc

Jinja2 tạo chuỗi output cho nhiều loại file. Dữ liệu đầu vào có thể làm thay đổi **ngữ nghĩa của định dạng đích** ngay cả khi không có shell.

Ví dụ template có một dòng:

~~~text
server_name = {{ server_name }}
~~~

Nếu `server_name` chứa ký tự xuống dòng hoặc cú pháp riêng của ứng dụng, file kết quả có thể thêm directive không mong đợi. **Quoting của shell không giải quyết được vấn đề định dạng config**.

Cách phòng vệ:

- Kiểm tra schema: hostname, port, user, list, enum, path theo ngữ cảnh cụ thể.
- Khi sinh JSON/YAML, dùng serialization filter phù hợp như `to_json`, `to_nice_yaml` thay vì ghép chuỗi cấu trúc tùy ý.
- Với ngôn ngữ config đặc thù (Nginx, systemd, HAProxy, SQL), sử dụng template đã duyệt và validation bằng công cụ của ứng dụng.
- Không biến một input thành tên lệnh/directive tùy ý; ánh xạ input đã duyệt sang một cấu trúc cố định.
- Chỉ dùng template/role/plugin từ nguồn tin cậy khi chạy với quyền cao trên Controller.

### Ví dụ kiểm tra file cấu hình trước khi thay thế

Với **một file sudoers hợp lệ** được quản lý theo chính sách:

~~~yaml
- name: Cài file sudoers đã được duyệt và kiểm tra cú pháp
  ansible.builtin.template:
    src: templates/ops-sudoers.j2
    dest: /etc/sudoers.d/ops-automation
    owner: root
    group: root
    mode: "0440"
    validate: "/usr/sbin/visudo -cf %s"
  become: true
  diff: false
~~~

`template.validate` gọi trình kiểm tra với đường dẫn tệp tạm qua `%s` trước khi thay file chính thức. Theo tài liệu module, lệnh validate được chạy **không qua shell**, nên không dùng pipe hoặc expansion trong `validate`. Bản thân template vẫn phải có schema và phạm vi dữ liệu đáng tin. Với cấu hình sudoers, hãy thử trên lab và có đường phục hồi độc lập trước khi thay đổi production.

## 10. Lookup và plugin có thể chạy trên control node

Rất nhiều hành động trong Ansible **không chỉ diễn ra trên managed node**:

- Lookup như `ansible.builtin.env`, `ansible.builtin.file`, `ansible.builtin.pipe` thường hoạt động trên **controller**.
- Filter plugins và một số action plugins có thể chạy Python bên trong tiến trình điều khiển.
- `delegate_to: localhost` khiến task chạy trên control node.
- Dynamic inventory và scripts của CI có thể chạy **trước khi** playbook kết nối tới host.

Đây là vấn đề lớn trong CI: nếu runner có Vault password/SSH key production, mã PR chưa được tin cậy có thể tác động ngay trên control node.

### `lookup('pipe')` là một điểm đặc biệt nguy hiểm

Lookup `ansible.builtin.pipe` **chạy lệnh thông qua shell trên control node**. Dùng dữ liệu không tin cậy trong chuỗi lệnh có thể gây shell injection trên **máy chạy Ansible**, không phải managed node.

~~~yaml
# VÍ DỤ KHÔNG AN TOÀN: lookup('pipe') gọi shell ở controller
- name: Không ghép user input vào pipe lookup
  ansible.builtin.debug:
    msg: "{{ lookup('ansible.builtin.pipe', 'printf ' ~ user_value) }}"
~~~

Trong trường hợp cần đọc một file trên controller, **ưu tiên `lookup('ansible.builtin.file', path)`** nếu `path` đã được allowlist. Nếu cần thực thi chương trình để lấy dữ liệu, ưu tiên một task `ansible.builtin.command` với `argv`, `delegate_to: localhost`, `become: false`, và `register`; vẫn phải kiểm soát nội dung argv và quyền của runner.

~~~yaml
- name: Chạy executable cố định ở controller mà không qua shell
  ansible.builtin.command:
    argv:
      - /usr/bin/id
      - -un
  delegate_to: localhost
  become: false
  register: controller_identity
  changed_when: false

- name: Chỉ xem tên tài khoản thực thi
  ansible.builtin.debug:
    msg: "Controller account: {{ controller_identity.stdout | trim }}"
~~~

Ví dụ này không truyền dữ liệu không tin cậy; nó minh họa **nơi thực thi**. Khi thêm input, kiểm tra cùng các lớp schema/option/path như với managed node.

### Dữ liệu giống Jinja2 và `!unsafe`

Ansible hỗ trợ kiểu YAML `!unsafe` để giữ một chuỗi **không được đánh giá lại như template Jinja2**:

~~~yaml
---
# Đây là dữ liệu literal, không phải yêu cầu chạy lookup.
incoming_literal: !unsafe '{{ lookup("ansible.builtin.env", "SECRET_NAME") }}'
~~~

`!unsafe` có ích khi nguồn dữ liệu cần giữ nguyên ký tự `{{ ... }}`, nhưng **không phải một bộ lọc shell**. Nếu sau đó nối `incoming_literal` vào `ansible.builtin.shell` không qua quoting, nguy cơ injection ở shell vẫn tồn tại.

Ngoài ra, một người có thể sửa chính playbook hoặc plugin đã có quyền chạy code không phải “input cần escape” nữa: **đó là mã chưa tin cậy**. Chạy test PR trong runner cô lập, không có production credential hoặc mạng quản trị; không hy vọng `!unsafe` giải quyết mọi rủi ro từ code PR.

## 11. Windows: PowerShell/CMD không dùng quy tắc POSIX

Trên Windows, dùng `ansible.windows.win_command` nếu chỉ cần chạy executable; dùng `ansible.windows.win_shell` khi thật sự cần PowerShell hoặc CMD syntax. Filter `ansible.builtin.quote` được thiết kế cho POSIX shell, **không được dùng làm cách escape chuẩn cho PowerShell hoặc `cmd.exe`**.

### Cách 1 — `ansible.windows.win_command` với `argv`

~~~yaml
- name: Chạy executable Windows với các argument tách biệt
  ansible.windows.win_command:
    argv:
      - C:\Windows\System32\whoami.exe
      - /all
  changed_when: false
~~~

`win_command.argv` được hỗ trợ từ **ansible.windows 1.11.0**. Nó escape đối số theo quy tắc ứng dụng Win32 C thông thường; **một số chương trình có parser riêng** nên vẫn cần kiểm tra option và hành vi thực tế. Không phải mọi Windows utility hiểu `--` như công cụ POSIX.

### Cách 2 — `win_powershell` truyền parameters thay vì ghép code

~~~yaml
- name: Kiểm tra file Windows bằng tham số riêng
  ansible.windows.win_powershell:
    script: |
      param(
        [string]$RequestedPath
      )
      [bool](Test-Path -LiteralPath $RequestedPath -PathType Leaf)
    parameters:
      RequestedPath: "{{ requested_windows_file }}"
  register: windows_probe
  changed_when: false
~~~

Phần `script` là code **cố định từ nguồn tin cậy**; giá trị `requested_windows_file` được đưa qua `parameters`. `-LiteralPath` tránh PowerShell hiểu wildcard như pattern. Vẫn cần allowlist path và quyền để tránh người dùng yêu cầu đọc một file bất kỳ trên Windows.

Với credential, `ansible.windows.win_powershell` có `sensitive_parameters`, nhưng vẫn phải cấp từ Vault/secret manager và hạn chế nơi script xuất dữ liệu. Không in giá trị secret trong `Write-Output` hoặc log.

**Không viết:**

~~~yaml
# KHÔNG AN TOÀN: input được nhúng vào source code PowerShell.
ansible.windows.win_shell: "Get-Content '{{ requested_windows_file }}'"
~~~

Một chuỗi trông như quote đơn vẫn có thể bị phá bởi ký tự đặc biệt của PowerShell, hoặc mang ý nghĩa glob/path khác. Dùng module phù hợp và tham số tách biệt.

## 12. Bảo vệ quyền thực thi và giới hạn tác động

Ngay cả khi input được escape đúng, chương trình vẫn có thể làm việc nguy hiểm **theo đúng yêu cầu** nếu quyền quá rộng. Ví dụ: đưa một đường dẫn bất kỳ tới lệnh xóa file chạy bằng root không cần injection vẫn có thể xóa dữ liệu ngoài phạm vi.

| Quyền/bối cảnh | Rủi ro | Biện pháp |
|---|---|---|
| `become: true` trên mọi task | Thao tác sai input chạy với đặc quyền cao | Chỉ nâng quyền ở task cần thiết, dùng user/ACL tối thiểu |
| Runner CI có credential prod | Lookup/PR code có thể đọc hoặc sử dụng bí mật | Tách PR runner và trusted deployment runner |
| Inventory chọn được host tùy ý | Task hợp lệ chạy trên host sai | Kiểm soát `hosts`, `--limit`, inventory source, RBAC |
| `delegate_to: localhost` với input PR | Thao tác xảy ra trên control node | Đảm bảo runner ít quyền và code đã được review |
| Directory writable bởi user không tin cậy | Bị thay symlink hoặc file giữa kiểm tra và ghi | Chặn quyền ghi và kiểm tra loại đối tượng |
| Arbitrary file deletion | Xóa dữ liệu ngoài scope dù không qua shell | Path allowlist, thay quyền, phê duyệt và backup |
| API token có quyền rộng | Lệnh `uri` hợp lệ vẫn thao tác quá phạm vi | Token theo scope, allowlist endpoint và kiểm tra hành động |

### Vì sao `no_log` không phải lớp chống injection?

`no_log: true` yêu cầu Ansible không in kết quả task qua callback thông thường. Nó **không** làm cho chuỗi lệnh được quote, không chặn interpreter thực thi lệnh và không thu hồi quyền root. Tương tự, Ansible Vault **mã hóa khi lưu trữ**, không ngăn code đang có Vault password sử dụng plaintext.

Đặt `no_log` cho task thao tác secret và kiểm soát diff/log, **nhưng phải ngăn input trở thành lệnh ngay từ thiết kế**.

## 13. Bài thực hành hoàn chỉnh: kiểm tra log an toàn bằng `argv`

Tình huống: nhóm vận hành muốn cho phép người dùng chọn **một trong hai file log** và một từ khóa tìm kiếm đã hợp lệ, rồi báo **có/không có từ khóa**. Không cho input quyết định executable, tham số có tác động ghi/xóa hoặc path tự do. Ví dụ chạy trên lab Linux có `/usr/bin/grep` và hai file log tương ứng.

### 13.1. Inventory minh họa

~~~ini
[log_targets]
lab01 ansible_host=192.0.2.31
~~~

`192.0.2.31` chỉ là địa chỉ dành cho tài liệu. Thay bằng host lab có quyền truy cập.

### 13.2. Playbook `safe-search.yml`

~~~yaml
---
- name: Tìm từ khóa trong log mà không gọi shell
  hosts: log_targets
  gather_facts: false
  become: false

  vars:
    log_key: app
    search_term: ERROR
    allowed_log_files:
      app: /var/log/example-app/app.log
      audit: /var/log/example-app/audit.log

  pre_tasks:
    - name: Đảm bảo các biến đầu vào được khai báo
      ansible.builtin.assert:
        that:
          - log_key is defined
          - search_term is defined
        fail_msg: "Thiếu log_key hoặc search_term."

    - name: Kiểm tra schema và lựa chọn file
      ansible.builtin.assert:
        that:
          - log_key is string
          - log_key in allowed_log_files
          - search_term is string
          - search_term is match('^[A-Za-z0-9 _.:/-]{1,80}$')
        fail_msg: "Tên log hoặc từ khóa không thuộc allowlist."
        quiet: true

    - name: Kiểm tra file log thật trước khi sử dụng
      ansible.builtin.stat:
        path: "{{ allowed_log_files[log_key] }}"
        follow: false
      register: log_stat

    - name: Yêu cầu file log là regular file, không phải symlink
      ansible.builtin.assert:
        that:
          - log_stat.stat.isreg | default(false)
        fail_msg: "Log được chọn không tồn tại hoặc không phải file thường."

  tasks:
    - name: Tìm chuỗi cố định và chỉ chấp nhận return code hợp lệ
      ansible.builtin.command:
        argv:
          - /usr/bin/grep
          - -F
          - -q
          - --
          - "{{ search_term }}"
          - "{{ allowed_log_files[log_key] }}"
        expand_argument_vars: false
      register: grep_result
      changed_when: false
      failed_when: grep_result.rc not in [0, 1]
      no_log: true

    - name: Chỉ xuất boolean, không in nội dung log
      ansible.builtin.debug:
        msg:
          - "Log category: {{ log_key }}"
          - "Match found: {{ grep_result.rc == 0 }}"
~~~

**Điều kiện môi trường:** Nếu file log thuộc root và người dùng Ansible không có quyền đọc, task sẽ thất bại. Không chữa bằng `become: true` vô điều kiện; tạo tài khoản/nhóm được phép đọc log theo chính sách. Hai log path ở trên là ví dụ và cần tồn tại trước khi chạy.

### 13.3. Phân tích các lớp bảo vệ

1. **Preflight kiểm tra có biến và kiểu.** Không giả định `is defined` đồng nghĩa kiểu/nội dung hợp lệ.
2. **Allowlist lựa chọn file.** Input `log_key` là `app` hoặc `audit`, không phải path người dùng tùy ý.
3. **`stat follow: false`.** Từ chối nếu target là symlink; quyền thư mục cha vẫn cần quản lý để chống race.
4. **Executable cố định.** Người dùng không được cung cấp tên binary hoặc script để thực thi.
5. **`argv`.** Từ khóa không đi qua POSIX shell, dù trong nó có ký tự shell.
6. **`-F` + `--`.** Từ khóa là literal, không trở thành regex hoặc option.
7. **`expand_argument_vars: false`.** Giữ giá trị kiểu `$HOME` nguyên văn; yêu cầu ansible-core 2.16 trở lên.
8. **`-q` và `no_log`.** Hạn chế đưa nội dung log nhạy cảm vào output; thông báo cuối chỉ có boolean.
9. **`changed_when: false`.** Đây là tác vụ kiểm tra chỉ đọc, không nên báo đã cấu hình host.
10. **`failed_when`.** Phân biệt không khớp (rc 1) với lỗi thực thi (rc khác 0/1).

### 13.4. Các trường hợp kiểm thử

| Đầu vào | Kết quả kỳ vọng | Lý do |
|---|---|---|
| `log_key=app`, `search_term=ERROR` | Chạy grep và báo boolean | Schema và allowlist hợp lệ |
| `log_key=audit` | Chỉ chọn file audit | Chỉ một trong hai path cố định |
| `log_key=../../etc` | Fail ở preflight | Không phải key trong allowlist |
| `search_term="--help"` | Fail theo regex bài lab | Không thuộc schema của nghiệp vụ |
| `search_term="ERROR; printf DEMO"` | Fail theo regex bài lab | Không cho dấu `;` qua input, dù `argv` vốn không chạy shell |
| File path là symlink | Fail ở `stat` | Không chấp nhận symlink làm nguồn log |
| File không tồn tại | Fail ở `stat` | Chặn kiểm tra trên nguồn sai |
| Không tìm thấy pattern | Return code 1 được chấp nhận | Kết quả boolean false |
| Binary thiếu hoặc file không đọc được | Task fail | Không biến lỗi thật thành “không tìm thấy” |

Đối với sản phẩm thực tế, có thể mở rộng tập ký tự đầu vào nếu nhu cầu nghiệp vụ yêu cầu. **Allowlist của bài là quyết định nghiệp vụ, không phải điều kiện bắt buộc để `argv` an toàn khỏi shell injection.** Dù chấp nhận dấu `;` làm dữ liệu, `argv` vẫn giữ nó là một argument; cần bảo đảm các lớp option, path và output như đã phân tích.

### 13.5. Chạy trên lab

~~~bash
# Kiểm tra cấu trúc
ansible-playbook -i inventory.ini safe-search.yml --syntax-check

# Chạy bằng input lab bình thường
ansible-playbook -i inventory.ini safe-search.yml \
  -e '{"log_key":"app","search_term":"ERROR"}'

# Kiểm tra từ khóa không được phép; kỳ vọng FAIL ở preflight
ansible-playbook -i inventory.ini safe-search.yml \
  -e '{"log_key":"app","search_term":"ERROR; printf DEMO"}'
~~~

Không dùng mẫu thử trên production; chỉ dùng log giả, không có credential thật. `--check` không thay thế kiểm thử thực tế và thường không chạy `command` nếu không có `creates`/`removes`; các module khác nhau có mức hỗ trợ check mode khác nhau.

## 14. Kiểm thử âm tính thay vì chỉ thử dữ liệu “đẹp”

Một playbook có thể chạy đúng với `search_term=ERROR` nhưng vẫn không an toàn với input khác. Bộ kiểm thử bảo mật nên bao gồm:

- **Dấu phân tách shell:** `;`, `|`, `&&`, dấu xuống dòng.
- **Command substitution:** chuỗi chứa cú pháp kiểu `$()`, nhưng chỉ dùng dữ liệu giả, không chạy mã nguy hiểm.
- **Option injection:** chuỗi bắt đầu bằng `-`, `--` hoặc option đặc biệt của chương trình.
- **Path traversal:** `../`, đường dẫn tuyệt đối, symlink, path rất dài.
- **Wildcard/regex:** `*`, `?`, `[]`, pattern có chi phí xử lý cao.
- **Kiểu không mong đợi:** `null`, boolean, list, dict thay vì string.
- **Encoding:** ký tự Unicode, control characters, CR/LF, chuỗi rỗng và whitespace.
- **Biên phạm vi:** string dài bất thường, quá nhiều phần tử, số âm hoặc ngoài giới hạn.
- **Nguồn biến:** extra-vars có override giá trị bảo vệ hay không, CI runner có cấp secret cho PR hay không.

### Bảng phân loại kết quả test

| Test | Đường đi mong muốn |
|---|---|
| Input hợp lệ | Được chấp nhận, thực thi đúng một thao tác được phép |
| Input sai schema | Fail sớm tại `assert`, không thay đổi hệ thống |
| Input chứa ký tự shell nhưng được phép theo nghiệp vụ | Vẫn là **dữ liệu literal**, không thành lệnh mới |
| Input bắt đầu bằng dấu `-` | Không bị biến thành option nếu chưa được allowlist |
| Path trỏ ra ngoài vùng được phép | Bị từ chối, không ghi/xóa ngoài scope |
| Endpoint khác allowlist | Không gửi request; không vô tình lộ token |
| Controller không có quyền production trong PR | Mọi nỗ lực từ code PR không thể dùng credential/network prod |

Không “kiểm thử injection” bằng lệnh phá hoại hoặc secret thật. Dùng chuỗi marker vô hại trong **lab cô lập** và kiểm tra các task bị từ chối đúng chỗ, không tạo file ngoài dự kiến.

## 15. CI/CD: mã PR không tin cậy khác với dữ liệu không tin cậy

Một PR có thể chứa **code thực thi được**, chẳng hạn:

~~~text
playbooks/site.yml
roles/example/tasks/main.yml
filter_plugins/custom.py
lookup_plugins/custom.py
action_plugins/custom.py
ansible.cfg
requirements.yml
.github/workflows/validate.yml
~~~

Nếu CI chạy `ansible-lint`, `ansible-playbook --syntax-check` hoặc cài dependency từ PR trên runner **có Vault password, SSH key và network production**, người gửi PR có thể có nhiều cách chạy mã hơn là shell injection qua một biến.

Ranh giới an toàn:

1. **PR validation:** runner cô lập, token tối thiểu, không production Vault/SSH/API credential, không truy cập mạng quản trị.
2. **Code review:** kiểm tra task `shell`/`raw`/`pipe`, plugin, executable, dynamic inventory, workflow và dependencies.
3. **Protected branch:** chỉ deploy mã đã hợp nhất theo policy, ghim toolchain/collections và image Execution Environment.
4. **Production deployment:** runner riêng được cấp quyền tối thiểu, secrets cấp khi chạy, canary, health gate, audit và rollback.
5. **Logs:** `no_log`/`diff: false` ở task nhạy cảm, giới hạn artifacts, không ghi command hoặc stdout chứa secret.

**Đừng giao cho `no_log` nhiệm vụ chống mã độc:** nó không cản kẻ có quyền chạy code sử dụng token trong bộ nhớ hoặc kết nối tới máy đích.

## 16. Lỗi thường gặp và cách sửa

| Vấn đề | Vì sao sai | Hướng xử lý |
|---|---|---|
| Nối `{{ input }}` vào `shell` | Input có thể thành cú pháp shell | Dùng module hoặc `command argv` |
| Bao input trong nháy kép thủ công | Không chặn mọi phép mở rộng shell | `quote` cho từng POSIX argument hoặc bỏ shell |
| Dùng `command` rồi cho input vào `bash -c` | Lớp shell vẫn được gọi | Không dùng `-c` với input chưa tin cậy |
| Dùng `argv` nhưng operand bắt đầu bằng `-` | Parser ứng dụng coi là option | `--` nếu hỗ trợ, allowlist |
| Gọi binary lấy từ input | Người dùng chọn chương trình chạy | Executable cố định/allowlist |
| Chuyển `curl` sang `uri` nhưng URL tự do | Vẫn có thể SSRF hoặc gửi token sai host | Endpoint allowlist, TLS, redirect policy |
| Cho user chọn `dest` bất kỳ | Có thể overwrite file nhạy cảm | Root cố định, ID allowlist, kiểm tra symlink |
| Kiểm tra `is defined` là đủ | Biến có thể null/sai kiểu/sai phạm vi | Schema, type, range, enum |
| Bật `become: true` cho mọi task | Lỗi input có đặc quyền cao | Nâng quyền từng task, RBAC |
| `lookup('pipe')` với input PR | Shell chạy trên controller | Tránh pipe; lookup chuyên dụng hoặc command argv ở localhost |
| Dùng `quote` POSIX cho PowerShell | Ngữ pháp khác nhau | `win_command argv`/`win_powershell parameters` |
| In cả `register` hoặc secret vào debug | Có thể lộ dữ liệu | `no_log`, in status không nhạy cảm |
| Chỉ dựa vào `--check` | Check mode có giới hạn | Test thật trên lab, kiểm tra postconditions |
| Chạy PR trên runner có prod credentials | Code PR có thể thực thi ở controller | Tách runner và trust boundary |

## 17. Checklist trước khi chạy playbook với dữ liệu ngoài

| Câu hỏi kiểm tra | Nếu chưa rõ |
|---|---|
| Input nào đến từ inventory/PR/survey/API và ai có thể sửa? | Truy vết nguồn dữ liệu và quyền sửa |
| Input có đi vào shell hoặc một ngôn ngữ khác không? | Xác định nơi parser diễn giải dữ liệu |
| Có thể thay `shell` bằng module hoặc `command argv`? | Ưu tiên bỏ shell |
| Có `--`/allowlist cho argument và option không? | Rà soát cú pháp ứng dụng đích |
| Có đang chạy `sh -c`, `python -c`, `eval` hoặc plugin tùy chỉnh? | Xem đó là thực thi code, không phải data |
| Path/URL có được giới hạn trong phạm vi phê duyệt? | Dùng mapping cố định và xác minh resource |
| Task có `become` hoặc `delegate_to: localhost` không? | Kiểm tra bề mặt đặc quyền |
| Có symlink, race, file ngoài thư mục gốc? | Đặt quyền thư mục, kiểm tra metadata |
| Template có thể nhận directive bất hợp lệ không? | Schema + validate cấu hình |
| Có task xuất input/secret vào log/diff không? | Kiểm soát `no_log` và `diff` |
| Test có bao gồm dấu shell, option, path, Unicode và sai kiểu? | Thêm negative tests trên lab |
| PR runner có thể thấy secret hoặc prod network không? | Cô lập trước khi chạy mã PR |

## 18. Bài thực hành

### Bài 1 — Sửa lệnh không an toàn

Cho task:

~~~yaml
- name: Tìm tên người dùng trong file
  ansible.builtin.shell: "grep {{ username }} /etc/passwd"
~~~

Hãy viết lại bằng `ansible.builtin.command`, `argv`, `-F`, `--` và điều kiện xử lý rc 0/1. Giải thích vì sao với input bắt đầu bằng dấu `-` bạn vẫn cần kiểm tra option injection.

### Bài 2 — Nhận diện điểm chạy trên controller

Một playbook có:

~~~yaml
- name: Lấy output bằng pipe lookup
  ansible.builtin.debug:
    msg: "{{ lookup('ansible.builtin.pipe', dynamic_command) }}"
~~~

Giải thích shell được chạy ở đâu, tại sao `become: false` của managed node không phải biện pháp đủ, và cách thay bằng task ở controller với executable cố định + `argv`.

### Bài 3 — Tạo allowlist path

Một nhóm có ứng dụng với thư mục `/srv/releases`. Người dùng chỉ được cung cấp release ID dạng `build_123` hoặc `release-42`. Hãy viết `assert` kiểm tra kiểu, biểu thức chính quy, độ dài; sau đó dùng `stat follow: false` để từ chối symlink và file có sẵn sai loại.

### Bài 4 — Phân tích code trên Windows

Sửa:

~~~yaml
- name: Ví dụ PowerShell kém an toàn
  ansible.windows.win_shell: "Test-Path '{{ requested_path }}'"
~~~

Sang `ansible.windows.win_powershell` với `parameters` và `Test-Path -LiteralPath`. Vẫn phải kiểm tra điều gì khi giá trị path được cho là dữ liệu literal?

### Bài 5 — Kiểm tra SSRF

Bạn có API nội bộ cho phép hai thao tác `health` và `status`. Hãy cho người dùng chọn tên thao tác thay vì tự cung cấp URL. Kết hợp `assert`, ánh xạ URL cố định, `validate_certs: true` và `follow_redirects: none`; giải thích vì sao chỉ yêu cầu HTTPS không đủ.

### Bài 6 — Thiết kế pipeline an toàn

Dự án có PR thay role, filter plugins và `requirements.yml`. Hãy thiết kế job PR validation và job production deployment tách nhau. Job nào được quyền xem Vault password và kết nối host production? Vì sao `ansible-lint` trong job PR vẫn phải chạy ở runner không có secret?

### Câu hỏi ôn tập

1. `ansible.builtin.command` có sử dụng shell mặc định trên Linux không?
2. Vì sao `argv` an toàn hơn chuỗi `cmd` khi operand có khoảng trắng?
3. `argv` có ngăn program option injection không?
4. Filter `ansible.builtin.quote` dùng cho shell nào?
5. `no_log: true` có chặn shell injection không?
6. Vì sao `lookup('ansible.builtin.pipe')` đặc biệt rủi ro trong CI?
7. `!unsafe` có thể giữ nguyên chuỗi Jinja2; nó có chống injection vào shell không?
8. Vì sao `uri` với một URL do người dùng nhập vẫn có rủi ro dù không gọi shell?
9. Cách ngăn input viết file ra ngoài `/srv/releases` là gì?
10. Khác biệt giữa `win_command.argv` và `win_powershell.parameters`?
11. Vì sao `--check --diff` không thay thế negative tests trên lab?
12. Vì sao bảo vệ runner production quan trọng kể cả khi mọi task đều có `no_log`?

**Gợi ý đáp án:** (1) Không; (2) tách từng đối số rõ ràng; (3) không; (4) POSIX shell; (5) không; (6) chạy shell trên controller; (7) không; (8) URL tùy ý có thể trỏ tới endpoint trái phép/SSRF; (9) root cố định, ID allowlist, quyền thư mục, xử lý symlink; (10) cùng truyền dữ liệu không trộn vào source code nhưng quy tắc áp dụng khác; (11) check mode không phản ánh mọi hiệu ứng; (12) code có quyền truy cập secret vẫn có thể sử dụng nó dù output được che.

## 19. Tóm tắt

- **Dữ liệu không tin cậy có thể đến từ inventory, extra-vars, CI, API, stdout hoặc plugin**, không chỉ từ một form nhập liệu.
- **Ưu tiên module chuyên dụng hoặc `ansible.builtin.command argv`** để tách argument khỏi shell; `argv` vẫn phải kết hợp kiểm soát option/operand.
- Khi thật sự phải dùng POSIX shell, dùng **`ansible.builtin.quote` cho từng đối số**, không coi quoting là thay thế cho kiểm tra schema và quyền.
- Đừng quên các interpreter khác: PowerShell/CMD, Jinja2, SQL, config DSL, regex và URL cần quy tắc bảo vệ phù hợp.
- **Lookup, filter, action plugins và một số task chạy trên controller**; PR code chưa được tin cậy không được phép chạy với production credentials/network.
- Giới hạn path, URL, executable, quyền `become`, kiểm soát symlink, log và secret. Dùng negative tests trên lab cùng preflight/postconditions để tránh phát hành playbook chỉ “đúng với dữ liệu đẹp”.

## Tài liệu chính thức tham khảo

- [Ansible — `ansible.builtin.command`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/command_module.html): `argv`, `expand_argument_vars` và giới hạn check mode.
- [Ansible — `ansible.builtin.shell`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/shell_module.html): cú pháp shell, cách sử dụng `quote` và khuyến nghị ưu tiên `command`.
- [Ansible — `ansible.builtin.quote`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/quote_filter.html): POSIX shell quoting thông qua `shlex.quote`.
- [Ansible — `ansible.builtin.pipe lookup`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/pipe_lookup.html): shell chạy trên controller và yêu cầu bảo vệ input.
- [Ansible — Advanced playbook syntax](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_advanced_syntax.html): kiểu `!unsafe` và ngăn đánh giá lại dữ liệu như Jinja2.
- [Ansible — `ansible.builtin.template`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/template_module.html): `validate: ... %s`, quyền file và kiểm tra cấu hình trước thay thế.
- [Ansible — `ansible.builtin.uri`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/uri_module.html): URL, TLS, redirects và proxy.
- [Ansible — `ansible.windows.win_command`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/windows/win_command_module.html): `argv` và giới hạn escaping trên Windows.
- [Ansible — `ansible.windows.win_powershell`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/windows/win_powershell_module.html): `parameters`, `sensitive_parameters` và cách chạy script tin cậy.
- [Ansible — Security best practices for modules](https://docs.ansible.com/projects/ansible/latest/dev_guide/developing_modules_best_practices.html): hạn chế shell và xử lý dữ liệu đầu vào.
