# Thiết lập owner, group, mode và biểu diễn quyền tệp rõ ràng trong Ansible

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích **owner**, **group** và **mode** trong mô hình quyền UNIX/Linux, bao gồm sự khác biệt giữa quyền trên tệp và thư mục.
- Đọc, chuyển đổi và lựa chọn giá trị quyền phổ biến như `0644`, `0640`, `0600`, `0755` và `0750`.
- Khai báo `owner`, `group` và `mode` đúng trong các module `ansible.builtin.file`, `ansible.builtin.copy` và `ansible.builtin.template`; tránh lỗi diễn giải số bát phân của YAML.
- Hiểu tác động của quyền nâng cao `become`, tài khoản/nhóm phải tồn tại, `umask`, quyền trên thư mục cha và những cơ chế bổ sung như ACL/SELinux.
- Tạo một role ví dụ quản lý tệp cấu hình theo nguyên tắc quyền tối thiểu, rồi dùng `stat` và `assert` xác minh trạng thái thực tế.
- Kiểm tra thay đổi trước khi chạy hàng loạt, hạn chế rò rỉ bí mật và tránh thay quyền đệ quy sai phạm vi.

## 1. Vì sao quyền tệp là một phần của cấu hình hạ tầng?

Trong DevOps, một hệ thống không chỉ cần **đúng nội dung tệp** mà còn cần **đúng người sở hữu và quyền truy cập**. Cùng một file cấu hình có thể hoạt động trên máy thử nghiệm nhưng thất bại trên production nếu service account không đọc được; ngược lại, một file chứa thông tin đăng nhập đặt ở chế độ quá rộng có thể làm lộ bí mật cho những tài khoản khác.

Ví dụ:

- `/etc/myapp/config.json` cần cho phép tiến trình ứng dụng đọc cấu hình nhưng không cho phép tài khoản ứng dụng tự ý sửa file.
- `/etc/myapp/private.env` chứa token; nếu chỉ chủ sở hữu cần đọc, quyền có thể là `0600`. Nếu tiến trình chạy với nhóm dịch vụ riêng cần đọc tệp thuộc `root`, phải thiết kế nhóm và quyền truy cập phù hợp thay vì chỉ chọn `0600` theo thói quen.
- `/var/lib/myapp` là thư mục dữ liệu: tiến trình cần có quyền truy cập và, khi được phép ghi, quyền tạo tệp bên trong.
- `/usr/local/bin/my-tool` là chương trình thực thi: mode cần có bit `x` cho đúng đối tượng được phép chạy, khác với file JSON hoặc YAML thông thường.

Ansible giúp mô tả các mục tiêu này bằng các module theo **trạng thái mong muốn** thay vì chạy `chown`/`chmod` thủ công trên từng máy. Khi có configuration drift, playbook có thể đưa owner/group/mode về quy ước đã phê duyệt, dù nội dung file chưa đổi.

Câu hỏi quan trọng không chỉ là “file có tồn tại không?” mà là:

> **Ai được sở hữu, ai được đọc, ai được sửa và tiến trình nào cần đi qua những thư mục cha để sử dụng file đó?**

## 2. Mô hình owner, group, others và các bit `rwx`

Trên Linux/Unix với quyền POSIX truyền thống, một đối tượng hệ thống tệp có:

- **Owner (user):** tài khoản sở hữu file/thư mục, biểu diễn nội bộ bằng UID.
- **Group:** nhóm sở hữu, biểu diễn nội bộ bằng GID.
- **Mode:** tập bit quyền dành cho **user sở hữu**, **group sở hữu** và **others**; ngoài ra còn có các bit đặc biệt trong những tình huống nhất định.

Ví dụ kết quả từ `ls -l`:

```text
-rw-r----- 1 root appsvc 1780 Nov 20 10:00 config.json
```

Đây là đầu ra minh họa. Ta đọc được:

| Phần | Giá trị | Ý nghĩa |
| --- | --- | --- |
| Ký tự đầu | `-` | Đây là tệp thường; nếu `d` thì là thư mục |
| Ba ký tự quyền owner | `rw-` | `root` có thể đọc và sửa |
| Ba ký tự quyền group | `r--` | Thành viên `appsvc` được đọc |
| Ba ký tự quyền others | `---` | Những đối tượng còn lại không có quyền theo ba bit cơ bản |
| Owner | `root` | Tài khoản sở hữu |
| Group | `appsvc` | Nhóm sở hữu |

Ở mức mode, ví dụ trên tương ứng `0640`.

### 2.1. Ý nghĩa `r`, `w` và `x` trên tệp

| Bit | Trên **tệp thông thường** |
| --- | --- |
| `r` (read) | Cho phép đọc nội dung theo cơ chế quyền file |
| `w` (write) | Cho phép sửa nội dung file khi có thể truy cập và các kiểm soát khác cho phép |
| `x` (execute) | Cho phép thực thi file nếu định dạng và môi trường hỗ trợ |

Một tệp cấu hình JSON thường **không cần quyền thực thi**, nên các mode như `0644`, `0640`, `0600` phù hợp hơn `0755`. Tự đặt `0755` cho mọi file chỉ vì muốn “tránh lỗi permission” là cách làm thiếu nguyên tắc quyền tối thiểu.

### 2.2. Ý nghĩa `r`, `w` và `x` trên thư mục

| Bit | Trên **thư mục** |
| --- | --- |
| `r` | Cho phép đọc/danh sách các tên entry trong thư mục, tùy quyền và cơ chế kiểm soát khác |
| `w` | Cho phép thay đổi các entry của thư mục, như tạo/xóa/đổi tên, khi đi cùng những quyền cần thiết |
| `x` | Cho phép **đi qua/truy cập (traverse/search)** đường dẫn trong thư mục |

Điểm rất dễ nhầm: **đọc được tệp không chỉ phụ thuộc mode của chính tệp**. Tiến trình cần có quyền `x` trên **tất cả thư mục cha** cần đi qua. Ví dụ file `/etc/myapp/config.json` có mode `0640` và group `appsvc`, nhưng thư mục `/etc/myapp` đặt `0700` thuộc `root` thì user `appsvc` thường không thể mở file bằng đường dẫn đó, vì không đi qua được thư mục.

Ngược lại, quyền `r` trên một thư mục không phải điều kiện đủ để truy cập mọi file bên trong nếu thiếu `x`. Quyền xóa/đổi tên một file cũng liên quan quyền của **thư mục chứa file**, không đơn thuần là bit `w` trên chính file; các cơ chế như sticky bit có thể bổ sung hạn chế.

## 3. Đọc và chuyển đổi mode bát phân (octal)

Mỗi nhóm quyền `rwx` có ba bit:

| Bit | Giá trị |
| --- | --- |
| `r` | 4 |
| `w` | 2 |
| `x` | 1 |
| Không cấp quyền | 0 |

Cộng các giá trị của từng nhóm, ví dụ:

- `rw-` = 4 + 2 = **6**.
- `r--` = **4**.
- `r-x` = 4 + 1 = **5**.
- `---` = **0**.

Do đó, `rw-r-----` → owner `6`, group `4`, others `0` → `0640`. Chữ số `0` phía trước là phần thể hiện các bit đặc biệt không được bật trong cách viết bốn chữ số phổ biến.

| Mode | Ký hiệu quyền | Cách dùng phổ biến |
| --- | --- | --- |
| `0644` | `rw-r--r--` | File cấu hình **không nhạy cảm**, owner được sửa; group/others đọc |
| `0640` | `rw-r-----` | File do root quản lý, group dịch vụ được đọc; others không được đọc |
| `0600` | `rw-------` | File chỉ owner đọc/ghi, thường dùng cho bí mật chỉ owner cần |
| `0755` | `rwxr-xr-x` | Thư mục hoặc chương trình cần được group/others truy cập/thực thi |
| `0750` | `rwxr-x---` | Thư mục chỉ owner và group được đi qua, others không có quyền |
| `0700` | `rwx------` | Thư mục chỉ owner được truy cập |
| `0444` | `r--r--r--` | File không cấp bit ghi cho các đối tượng thông thường; **không thay thế cơ chế bảo vệ khỏi root** |

Không tồn tại một mode “an toàn nhất” cho mọi đối tượng. `0600` có thể bảo vệ file bí mật nhưng cũng khiến tiến trình ứng dụng chạy dưới user khác không đọc được. `0755` thường phù hợp cho thư mục công khai nhưng có thể để lộ tên file cho nhiều tài khoản hơn cần thiết.

### 3.1. Vì sao nên viết đủ bốn chữ số?

Trong Ansible, nên dùng dạng:

```yaml
mode: "0640"
```

hoặc:

```yaml
mode: '0750'
```

Việc dùng **chuỗi trong dấu nháy** thể hiện rõ đây là mode bát phân, tránh phụ thuộc cách YAML, parser hoặc dữ liệu đầu vào diễn giải giá trị số.

Tránh các ví dụ mơ hồ:

```yaml
# Không nên: số không có dấu nháy dễ gây nhầm kiểu dữ liệu
mode: 644

# Không nên dựa vào parser của môi trường để hiểu đúng số này
mode: 0644

# Khuyến nghị cho file thông thường
mode: "0644"

# Khuyến nghị cho thư mục dịch vụ có quyền hạn chế
mode: "0750"
```

Nếu `644` bị hiểu là **số thập phân**, nó không tương đương permission octal `0644`; dẫn tới quyền thực tế khác mong muốn. Sự khác biệt còn đáng ngại khi mode được tính trong một vòng lặp hoặc truyền dưới dạng biến. Vì vậy, hãy **đặt mode trong dấu nháy nhất quán** trong YAML, kể cả ở `group_vars` và `defaults`.

### 3.2. Mode dạng ký hiệu (symbolic)

Ansible còn hỗ trợ chế độ ký hiệu tương tự `chmod`:

```yaml
- name: Đặt quyền file cấu hình theo ký hiệu
  ansible.builtin.file:
    path: /etc/myapp/config.json
    owner: root
    group: appsvc
    mode: "u=rw,g=r,o="
```

Trong đó:

- `u` là owner/user;
- `g` là group;
- `o` là others;
- `=` gán đúng bộ quyền cho lớp đó; `+` và `-` tăng/giảm quyền tương ứng.

`u=rw,g=r,o=` có ý nghĩa tương đương `0640` cho ba nhóm bit truyền thống. Nếu muốn đạt một **trạng thái cố định, dễ so sánh giữa các máy**, cách khai báo đầy đủ bằng `=` hoặc số octal là lựa chọn rõ hơn các thay đổi tương đối như `u+rw` vì kết quả của phép `+` còn phụ thuộc quyền ban đầu.

## 4. Owner và group: tên tài khoản quan trọng hơn con số tùy tiện

Trong Ansible, các module quản lý tệp thường có tham số:

```yaml
owner: root
group: appsvc
mode: "0640"
```

Ansible yêu cầu tài khoản/nhóm tương ứng tồn tại và được hệ thống đích nhận diện khi thực hiện thay đổi. Nếu nhóm `appsvc` không có trên host, task đặt group có thể thất bại.

### 4.1. Khai báo user/group theo thứ tự

Trên một máy Ubuntu/Debian thử nghiệm, có thể chuẩn bị tài khoản dịch vụ chuyên biệt:

```yaml
- name: Bảo đảm nhóm hệ thống appsvc tồn tại
  ansible.builtin.group:
    name: appsvc
    system: true
    state: present

- name: Bảo đảm tài khoản dịch vụ appsvc tồn tại
  ansible.builtin.user:
    name: appsvc
    group: appsvc
    system: true
    create_home: false
    shell: /usr/sbin/nologin
    state: present
```

Giá trị `/usr/sbin/nologin` là ví dụ trên hệ Linux tương thích; cần xác nhận đường dẫn trên image cụ thể. Các task tạo user/group thường cần `become: true`. Việc tạo user không tự tạo hoặc đổi chủ tất cả các file ứng dụng; phải khai báo chủ sở hữu cho file/thư mục cần quản lý.

Nếu service chạy với user `appsvc`, nó có thể truy cập file thuộc group `appsvc` theo quyền group, **miễn là** account thực sự có group này, các thư mục cha cho phép đi qua, và không có chính sách bổ sung chặn truy cập.

### 4.2. Dùng tên thay vì số khi có thể

Có thể viết owner/group theo UID/GID, nhưng điều đó thường khó kiểm soát khi cùng một số trên hai máy thuộc hai tài khoản khác nhau. Tên như `root`, `appsvc` thể hiện **ý định quản trị** tốt hơn, miễn image đã chuẩn hóa cách ánh xạ tên sang ID.

Ngoài ra, khi một **chuỗi tên owner chỉ toàn chữ số**, một số module có thể hiểu đó là UID thay vì username. Tránh đặt tên tài khoản dễ nhầm với số hoặc khai báo UID theo cách bất nhất giữa các môi trường.

### 4.3. Nâng quyền với `become`

Task sửa file hệ thống có thể cần đặc quyền:

```yaml
- name: Tạo thư mục cấu hình dưới /etc
  ansible.builtin.file:
    path: /etc/ansible-files-demo
    state: directory
    owner: root
    group: appsvc
    mode: "0750"
  become: true
```

`become: true` chỉ yêu cầu Ansible dùng phương thức nâng quyền đã được cấu hình, **không tự cấp quyền root**. User kết nối phải có cơ chế `sudo`/become hợp lệ. Với playbook chuyên quản lý file hệ thống, có thể đặt `become: true` ở cấp play để tránh lặp, nhưng vẫn cần kiểm soát credential và phạm vi quyền.

**Không đồng nhất người chạy Ansible với owner của file đích.** Người kết nối qua SSH có thể là `deploy`; task nâng quyền để tạo tệp thuộc `root:appsvc`. Owner/group là trạng thái cuối cùng trên managed node, không phải tên tài khoản trên control node.

## 5. Ba module quan trọng và trách nhiệm của từng module

| Module | Mục đích chính | Hỗ trợ owner/group/mode? | Chú ý |
| --- | --- | --- | --- |
| `ansible.builtin.file` | Quản lý đường dẫn, loại đối tượng, owner, group, mode, symlink | Có | Không dùng để ghi nội dung file thông thường |
| `ansible.builtin.copy` | Chuyển nội dung từ control node (mặc định) hoặc copy từ host khi `remote_src: true` | Có | Khai báo mode rõ, nhất là khi file chứa cấu hình nhạy cảm |
| `ansible.builtin.template` | Kết xuất Jinja2 từ file nguồn rồi đưa nội dung lên host | Có | Cần quản lý biến, template và thay đổi nội dung an toàn |
| `ansible.builtin.stat` | Đọc metadata của file/thư mục đang có | Chỉ đọc | Dùng để xác minh owner/group/mode thực tế |
| `ansible.builtin.lineinfile` | Đảm bảo một dòng trong tệp | Có với các tình huống hỗ trợ | Cần quản lý nội dung/regexp và metadata có chủ đích |

### 5.1. `file`: tập trung vào trạng thái đường dẫn

Ví dụ cho một thư mục:

```yaml
- name: Tạo thư mục dành cho cấu hình dịch vụ
  ansible.builtin.file:
    path: /etc/ansible-files-demo
    state: directory
    owner: root
    group: appsvc
    mode: "0750"
```

`state: directory` yêu cầu thư mục tồn tại, và module có thể tạo các thư mục cha cần thiết khi phù hợp. Nếu muốn các thư mục cha có quyền riêng, hãy quản lý chúng rõ ràng thay vì giả định chúng sẽ tự nhận cùng owner/group/mode.

Đối với **file đã tồn tại**, `file` có thể đặt lại thuộc tính:

```yaml
- name: Chuẩn hóa quyền file cấu hình hiện có
  ansible.builtin.file:
    path: /etc/ansible-files-demo/config.json
    state: file
    owner: root
    group: appsvc
    mode: "0640"
```

Chú ý: `state: file` **không tự tạo tệp mới nếu đường dẫn chưa tồn tại**. Nếu mục tiêu là tạo tệp có nội dung, dùng `copy`/`template`; nếu muốn tạo file rỗng theo chủ đích có thể dùng `state: touch`, nhưng hãy cân nhắc sự thay đổi timestamp và tính lặp lại của task.

### 5.2. `copy`: file cố định và metadata

Từ tệp `files/NOTICE.txt` trên control node:

```yaml
- name: Phân phối file hướng dẫn vận hành
  ansible.builtin.copy:
    src: NOTICE.txt
    dest: /etc/ansible-files-demo/NOTICE.txt
    owner: root
    group: appsvc
    mode: "0640"
    backup: true
```

Khi chạy trong role, `src` có thể tham chiếu tới file trong thư mục `files/` của role; trong playbook thuần, quy tắc tìm đường dẫn liên quan đến vị trí playbook. `dest` là đường dẫn **trên managed node**.

`backup: true` giúp giữ bản sao của file đích khi thích hợp trước lúc module cập nhật. Đây không phải hệ thống quản lý version đầy đủ hoặc bảo đảm rollback ứng dụng.

Nếu không khai báo `mode`, quyền của file mới có thể phụ thuộc `umask` hoặc ngữ cảnh tạo file; với file đã tồn tại, Ansible có thể giữ mode cũ. **Đừng phụ thuộc vào mặc định này** khi quyền là một phần của yêu cầu bảo mật. Dùng `mode: "0640"` hay `"0600"` theo nhu cầu truy cập thực tế.

### 5.3. `template`: nội dung động, quyền phải độc lập với dữ liệu

Ví dụ file Jinja2 khác nhau theo host, nhưng có owner/group/mode thống nhất:

```yaml
- name: Kết xuất cấu hình ứng dụng
  ansible.builtin.template:
    src: config.json.j2
    dest: /etc/ansible-files-demo/config.json
    owner: root
    group: appsvc
    mode: "0640"
```

Template có thể lấy dữ liệu từ inventory, `group_vars`, `host_vars` và role defaults. Nội dung được render theo host; quyền truy cập **được kiểm soát riêng** bởi `owner`, `group` và `mode`. Không nên chèn ngẫu nhiên các giá trị quyền vào Jinja2 theo tên môi trường nếu chính sách truy cập cần thống nhất.

Cả `copy` và `template` thường hỗ trợ trạng thái idempotent: nếu nội dung và thuộc tính đã phù hợp, lần chạy sau không cần ghi lại file. Một người sửa mode bằng tay có thể khiến module báo `changed` và đưa quyền về chuẩn.

## 6. Thực hành: role quản lý file cấu hình với quyền tối thiểu

Ta tạo một dự án mô phỏng ứng dụng chạy với tài khoản `appsvc`. Mục tiêu:

- Tạo group và account hệ thống `appsvc`.
- Tạo thư mục cấu hình `/etc/ansible-files-demo` thuộc `root:appsvc` với mode `0750`.
- Kết xuất `config.json` thuộc `root:appsvc`, mode `0640`.
- Chép tệp hướng dẫn `NOTICE.txt` cùng owner/group/mode.
- Xác minh metadata bằng `stat`/`assert`, không phải chỉ đọc output task `copy` hay `template`.
- Có thể áp dụng cùng role cho nhiều máy thông qua inventory.

**Môi trường:** các máy Ubuntu/Debian thử nghiệm với SSH, Python 3 tương thích, quyền `sudo` đã được cấu hình. Các ví dụ chỉ quản lý file demo, không khởi chạy ứng dụng thật hoặc tạo thông tin bí mật có giá trị.

### 6.1. Cấu trúc thư mục

```text
ansible-files-demo/
├── ansible.cfg
├── inventories/
│   └── dev/
│       ├── hosts.yml
│       └── group_vars/
│           └── web.yml
├── playbooks/
│   └── site.yml
└── roles/
    └── app_files/
        ├── defaults/
        │   └── main.yml
        ├── tasks/
        │   └── main.yml
        ├── files/
        │   └── NOTICE.txt
        └── templates/
            └── config.json.j2
```

Cấu trúc phân tách inventory, playbook, role, file tĩnh và template Jinja2. Khi tổ chức lớn hơn, role có thể được đóng gói trong collection; điều này không thay đổi ý nghĩa của `owner`, `group` và `mode` trên máy đích.

### 6.2. Inventory và biến

`inventories/dev/hosts.yml`:

```yaml
---
all:
  children:
    web:
      hosts:
        web-dev-01:
          ansible_host: 192.0.2.71
          ansible_user: deploy
        web-dev-02:
          ansible_host: 192.0.2.72
          ansible_user: deploy
```

Địa chỉ `192.0.2.71`/`192.0.2.72` là IP minh họa, phải thay bằng địa chỉ máy được phép quản lý.

`inventories/dev/group_vars/web.yml`:

```yaml
---
app_name: example-web
app_port: 8080
```

`roles/app_files/defaults/main.yml`:

```yaml
---
app_config_dir: /etc/ansible-files-demo
app_service_user: appsvc
app_service_group: appsvc
app_config_dir_mode: "0750"
app_config_file_mode: "0640"
```

Đặt mode trong **chuỗi được nháy** ngay cả khi lưu ở defaults. Các tên biến role có tiền tố `app_` để giảm xung đột với các role khác.

### 6.3. File tĩnh và template

`roles/app_files/files/NOTICE.txt`:

```text
This directory is managed by Ansible.
Do not change files manually; update the project and deploy again.
```

`roles/app_files/templates/config.json.j2`:

```jinja2
{
  "application": {{ app_name | to_json }},
  "node": {{ inventory_hostname | to_json }},
  "port": {{ app_port | to_json }},
  "environment": "dev"
}
```

Filter `to_json` giữ chuỗi và số ở dạng JSON tương ứng nếu dữ liệu đầu vào có kiểu đúng. Khi mở rộng dự án, nên đưa `environment` thành biến thay vì hardcode; bài này tập trung vào **metadata quyền truy cập**, không phải thiết kế cấu hình ứng dụng phức tạp.

### 6.4. Các task của role

`roles/app_files/tasks/main.yml`:

```yaml
---
- name: Bảo đảm nhóm dịch vụ tồn tại
  ansible.builtin.group:
    name: "{{ app_service_group }}"
    system: true
    state: present

- name: Bảo đảm tài khoản dịch vụ tồn tại
  ansible.builtin.user:
    name: "{{ app_service_user }}"
    group: "{{ app_service_group }}"
    system: true
    create_home: false
    shell: /usr/sbin/nologin
    state: present

- name: Tạo thư mục cấu hình với quyền hạn chế
  ansible.builtin.file:
    path: "{{ app_config_dir }}"
    state: directory
    owner: root
    group: "{{ app_service_group }}"
    mode: "{{ app_config_dir_mode }}"

- name: Kết xuất JSON với quyền cho nhóm dịch vụ đọc
  ansible.builtin.template:
    src: config.json.j2
    dest: "{{ app_config_dir }}/config.json"
    owner: root
    group: "{{ app_service_group }}"
    mode: "{{ app_config_file_mode }}"
    validate: "/usr/bin/python3 -m json.tool %s"

- name: Chép file hướng dẫn với quyền tương ứng
  ansible.builtin.copy:
    src: NOTICE.txt
    dest: "{{ app_config_dir }}/NOTICE.txt"
    owner: root
    group: "{{ app_service_group }}"
    mode: "{{ app_config_file_mode }}"

- name: Đọc metadata thư mục
  ansible.builtin.stat:
    path: "{{ app_config_dir }}"
  register: app_dir_stat

- name: Đọc metadata file JSON
  ansible.builtin.stat:
    path: "{{ app_config_dir }}/config.json"
  register: app_file_stat

- name: Kiểm tra owner, group và mode thực tế
  ansible.builtin.assert:
    that:
      - app_dir_stat.stat.exists
      - app_dir_stat.stat.isdir
      - app_dir_stat.stat.pw_name == 'root'
      - app_dir_stat.stat.gr_name == app_service_group
      - app_dir_stat.stat.mode == app_config_dir_mode
      - app_file_stat.stat.exists
      - app_file_stat.stat.isreg
      - app_file_stat.stat.pw_name == 'root'
      - app_file_stat.stat.gr_name == app_service_group
      - app_file_stat.stat.mode == app_config_file_mode
    fail_msg: "Quyền owner/group/mode không khớp chính sách đã định"
```

Lệnh `validate` chạy trên **managed node**, dùng Python 3 tại `/usr/bin/python3` để phân tích JSON tạm trước khi chuyển thành file đích. Nó chỉ xác nhận JSON hợp lệ, không kiểm tra schema ứng dụng thật. Trên một image có Python ở đường dẫn khác, cần sửa câu lệnh này theo runtime có sẵn; ví dụ giả định Python đúng đường dẫn đó.

Task `stat` đọc metadata trên từng host, cho phép kiểm tra không chỉ việc file được tạo mà còn owner/group/mode thực tế. Các thuộc tính `pw_name` và `gr_name` phản ánh tên tài khoản/nhóm mà hệ thống đích có thể phân giải; trong môi trường nhận diện danh tính đặc biệt, cần kiểm tra khả năng trả về các trường này.

### 6.5. Playbook và cấu hình tìm role

`playbooks/site.yml`:

```yaml
---
- name: Triển khai file demo với quyền có chủ đích
  hosts: web
  gather_facts: false
  become: true
  roles:
    - app_files
```

`ansible.cfg` ở thư mục gốc:

```ini
[defaults]
roles_path = ./roles
```

Chạy từ thư mục gốc `ansible-files-demo` để Ansible tìm cấu hình và role đúng nơi. Biến môi trường và thứ tự tìm cấu hình Ansible có thể khiến một file `ansible.cfg` khác được chọn; runner CI nên cố định working directory và kiểm tra config đang dùng nếu kết quả không như dự kiến.

### 6.6. Trạng thái dự kiến

Sau lần chạy thành công, metadata kỳ vọng:

```text
drwxr-x--- root appsvc /etc/ansible-files-demo
-rw-r----- root appsvc /etc/ansible-files-demo/config.json
-rw-r----- root appsvc /etc/ansible-files-demo/NOTICE.txt
```

Các dòng trên là **kết quả minh họa dạng rút gọn**, không phải đầu ra thu được từ máy thật.

- User `root` quản lý quyền sửa nội dung file cấu hình.
- Account `appsvc` là thành viên group `appsvc`, có quyền đọc file và đi qua thư mục.
- Những đối tượng chỉ thuộc lớp `others` không được cấp quyền vào thư mục qua ba bit POSIX cơ bản.
- File JSON và NOTICE không có bit execute vì chúng là dữ liệu, không phải chương trình.

Quyền trên các thư mục **cha** (ví dụ `/etc`) và các cơ chế khác vẫn phải cho phép việc truy cập hợp lệ. Mode không thay thế chính sách SELinux, ACL hay ranh giới quyền của container.

## 7. Kiểm tra cú pháp, host đích và quyền trước khi chạy thật

Từ thư mục gốc dự án:

```bash
# 1. Xem nhóm web, số lượng và tên máy.
ansible-inventory -i inventories/dev/hosts.yml --graph

# 2. Kiểm tra cú pháp của playbook và nội dung tĩnh liên quan.
ansible-playbook -i inventories/dev/hosts.yml \
  playbooks/site.yml --syntax-check

# 3. Xác định host và các task được nhận diện trước thực thi.
ansible-playbook -i inventories/dev/hosts.yml \
  playbooks/site.yml --list-hosts

ansible-playbook -i inventories/dev/hosts.yml \
  playbooks/site.yml --list-tasks

# 4. Mô phỏng thay đổi trên một máy thử nghiệm.
ansible-playbook -i inventories/dev/hosts.yml \
  playbooks/site.yml --limit web-dev-01 --check --diff

# 5. Sau khi xem xét, chạy thật trên một máy thử nghiệm.
ansible-playbook -i inventories/dev/hosts.yml \
  playbooks/site.yml --limit web-dev-01

# 6. Khi đã xác minh, mới áp dụng cho nhóm web.
ansible-playbook -i inventories/dev/hosts.yml \
  playbooks/site.yml
```

**Hạn chế của check mode:** trên máy mới, `group`/`user`/`file` có thể dự đoán rằng chúng sẽ tạo tài khoản, nhóm hoặc thư mục, nhưng chưa tạo thật. Task `template` phía sau có thể lỗi vì thư mục đích hoặc nhóm vẫn chưa tồn tại. Khi đó, check mode **không thể mô phỏng đầy đủ chuỗi phụ thuộc**, không chứng minh lần chạy thật chắc chắn lỗi. Cần kiểm thử trên máy đại diện có thể khôi phục hoặc trên môi trường đã chuẩn bị các tiền đề phù hợp.

Sau khi chạy thật, kiểm tra `stat` và `assert` đều thành công. Có thể dùng `ls -ld` hoặc `stat` của hệ điều hành để kiểm tra độc lập nếu có quyền truy cập, nhưng tránh đồng nhất các lệnh kiểm tra cục bộ trên control node với trạng thái file trên managed node.

### 7.1. Khi thay quyền là thay đổi duy nhất

Giả sử nội dung `config.json` không thay đổi, nhưng ai đó chạy `chmod 666 /etc/ansible-files-demo/config.json` trên máy thử nghiệm. Lần chạy Ansible tiếp theo sẽ đưa mode về `0640`, nếu account/permission cho phép và task thực thi thành công. Module có thể trả `changed` vì **metadata đã thay đổi** dù nội dung JSON giữ nguyên.

Điều này cho thấy idempotence không có nghĩa “luôn `ok`”: task sẽ `changed` khi sửa configuration drift, sau đó thường `ok` khi trạng thái đã phù hợp. Nếu liên tục `changed` sau nhiều lần chạy không có lý do, cần điều tra công cụ khác đang sửa file, sự không ổn định của template hoặc việc gán owner/mode mâu thuẫn giữa các role.

## 8. Các bẫy thường gặp khi quản lý owner/group/mode

### 8.1. Không chỉ định `mode` và phụ thuộc `umask`

`umask` của tiến trình và các giá trị mặc định hệ thống ảnh hưởng quyền cấp cho file/thư mục mới khi module không được yêu cầu mode cụ thể. Với file đã tồn tại, việc không truyền mode có thể giữ quyền cũ. Hệ quả là hai máy cùng nhận nội dung giống nhau nhưng có mode khác nếu trạng thái ban đầu hoặc cách tạo file khác nhau.

**Quy tắc:** các tệp cấu hình và thư mục quan trọng nên khai báo `mode` tường minh. Không trông chờ `umask` của tài khoản `deploy` giống nhau giữa máy thử nghiệm và production.

### 8.2. File `0640` nhưng thư mục cha `0700`

Nếu `config.json` thuộc `root:appsvc` và có mode `0640`, nhưng thư mục `/etc/ansible-files-demo` thuộc `root:root` mode `0700`, user `appsvc` vẫn không đọc được file bằng đường dẫn thông thường. Cần kiểm tra toàn bộ đường đi và cấp quyền traverse cho đúng đối tượng; ví dụ thư mục `root:appsvc` mode `0750`.

Cách sửa không phải tự động chuyển thư mục thành `0777`. Hãy xác định đúng nhóm và quyền cần thiết.

### 8.3. Đặt `0644` cho secrets

`0644` cho phép others đọc theo quyền POSIX cơ bản. Với file chứa token hoặc private key, điều này thường quá rộng. Hãy đặt chính sách dựa trên **danh tính thực tế của tiến trình cần đọc**: `0600` nếu chỉ owner, `0640` nếu nhóm dịch vụ riêng cần đọc, kết hợp directory traverse hạn chế và các kiểm soát khác.

Ansible Vault chỉ bảo vệ file/biến **khi lưu ở dạng mã hóa**. Sau khi được giải mã và render lên host, quyền file, quyền nhóm, log, sao lưu và vòng đời bí mật vẫn phải được thiết kế.

### 8.4. Dùng `recurse: true` không kiểm soát

Module `ansible.builtin.file` cho phép quản lý owner/group/mode đệ quy trên thư mục với `recurse: true` trong trường hợp thích hợp. Ví dụ sau **có rủi ro cao**, chỉ dùng để nhận biết:

```yaml
# Không dùng máy móc trên cây thư mục chứa cả script và dữ liệu.
- name: Ví dụ cần đánh giá rất kỹ
  ansible.builtin.file:
    path: /srv/application
    state: directory
    owner: root
    group: appsvc
    mode: "0640"
    recurse: true
```

Vấn đề: quyền `0640` không có bit `x`, nên việc áp cùng mode lên **thư mục con** có thể khiến không ai đi qua chúng bằng quyền thông thường. Nếu trong cây có executable, tệp có yêu cầu quyền khác hoặc dữ liệu nhiều chủ sở hữu, lệnh đệ quy có thể gây lỗi nghiêm trọng.

Cách tốt hơn: phân loại thư mục, file cấu hình, script, log và data rồi quản lý **từng nhóm đường dẫn có mode riêng**. Với cấu trúc phức tạp, role chia task rõ ràng thường dễ review hơn thay quyền cả cây.

### 8.5. Nhầm giữa quyền file và quyền thư mục chứa file

Quyền ghi trên file cho phép sửa nội dung file; quyền ghi và traverse trên thư mục có thể cho phép thay đổi entry trong thư mục, kể cả xóa hoặc thay thế file trong một số điều kiện. Sticky bit (như thường thấy ở `/tmp`) và các chính sách đặc biệt có thể hạn chế hành vi này.

Vì thế không thể chỉ dựa vào `0640` của file để khẳng định “user appsvc không thể thay thế file”. Cần kiểm tra cả owner/group/mode của **thư mục chứa file**. Trong ví dụ, thư mục do root sở hữu, group `appsvc` chỉ có `r-x`, giúp hạn chế khả năng thay đổi entry bởi group này theo ba bit POSIX cơ bản.

### 8.6. Tài khoản hoặc nhóm chưa tồn tại

`owner: appsvc` hoặc `group: appsvc` có thể thất bại nếu user/group chưa được tạo, bị đặt tên khác giữa các distribution hoặc chưa đồng bộ từ dịch vụ danh tính. Trong role, tạo user/group hoặc kiểm tra chúng trước khi đặt metadata, và không suy rằng UID/GID giống nhau giữa các máy chỉ vì dùng cùng một số.

### 8.7. Symlink và quyền truy cập tới đích

Với symlink, quyền và chủ sở hữu của **đường dẫn liên kết** khác với quyền và chủ sở hữu của **đối tượng mà liên kết trỏ tới**. Trên Linux, bit mode của symlink thường không mang cùng ý nghĩa với mode của file đích. Khi dùng `ansible.builtin.file` với `state: link`, cần kiểm tra tham số `follow`, quyền của đường dẫn thật và cách module áp dụng metadata; không mặc định việc đặt mode trên symlink sẽ khóa quyền đối với target.

### 8.8. ACL, SELinux và các lớp kiểm soát bổ sung

Owner/group/mode chỉ là một phần của quyết định truy cập:

- **POSIX ACL** có thể cấp hoặc hạn chế quyền chi tiết hơn cho một user/group cụ thể; mode truyền thống không mô tả toàn bộ chính sách.
- **SELinux** có context và policy có thể chặn thao tác dù ba bit mode nhìn có vẻ cho phép. Một số module Ansible có tham số như `setype`, `seuser`, `serole`, `selevel` khi cần quản lý nhãn phù hợp.
- **Mount options**, thuộc tính file system, immutable flag, container isolation và các cơ chế hệ thống khác cũng có thể tác động.

Nếu gặp `Permission denied` dù mode đúng, không nên mặc định chữa bằng `chmod 777`. Kiểm tra danh tính thực sự của process, group membership, thư mục cha, ACL và SELinux/audit logs theo chính sách vận hành.

### 8.9. Log và chế độ diff có thể làm lộ nội dung

`--diff` hữu ích để so sánh file đã render nhưng cũng có thể hiển thị nội dung cấu hình chứa bí mật. Với task nhạy cảm, cân nhắc `no_log: true`, hạn chế diff, đặt permission phù hợp và tránh debug toàn bộ biến. Việc sử dụng `no_log` không thay thế chính sách bảo vệ dữ liệu sau khi file được ghi trên managed node.

## 9. Xác minh quyền bằng Ansible và các điều kiện kiểm tra

### 9.1. `stat` là bằng chứng metadata, không chỉ là kết quả “changed”

Ví dụ kiểm tra một file đã tồn tại:

```yaml
- name: Kiểm tra metadata của file cấu hình
  ansible.builtin.stat:
    path: /etc/ansible-files-demo/config.json
  register: config_stat

- name: Xác minh quyền chỉ cho root ghi và appsvc đọc
  ansible.builtin.assert:
    that:
      - config_stat.stat.exists
      - config_stat.stat.isreg
      - config_stat.stat.pw_name == 'root'
      - config_stat.stat.gr_name == 'appsvc'
      - config_stat.stat.mode == '0640'
```

Task này kiểm tra trạng thái trên **managed node** trong lần chạy, chứ không chỉ suy luận từ YAML. Kết quả vẫn chỉ phản ánh metadata có thể quan sát tại thời điểm đọc, không tự kiểm thử mọi khả năng truy cập theo ACL, SELinux hoặc trạng thái của tiến trình ứng dụng.

### 9.2. Kiểm tra quyền theo danh sách file

Khi có nhiều file với mode khác nhau, mô tả bằng dữ liệu thay vì viết lặp những task gần giống nhau:

```yaml
vars:
  managed_files:
    - path: /etc/ansible-files-demo/config.json
      expected_mode: "0640"
    - path: /etc/ansible-files-demo/NOTICE.txt
      expected_mode: "0640"

tasks:
  - name: Đọc metadata của các file được quản lý
    ansible.builtin.stat:
      path: "{{ item.path }}"
    loop: "{{ managed_files }}"
    loop_control:
      label: "{{ item.path }}"
    register: file_scan

  - name: Xác minh mode của từng file
    ansible.builtin.assert:
      that:
        - item.stat.exists
        - item.stat.isreg
        - item.stat.mode == item.item.expected_mode
      fail_msg: "Mode không khớp: {{ item.item.path }}"
    loop: "{{ file_scan.results }}"
    loop_control:
      label: "{{ item.item.path }}"
```

Đây là ví dụ phần `vars`/`tasks` **nằm bên trong một play**, không phải một playbook độc lập. `register` lưu kết quả từng phần tử ở `file_scan.results`, còn `item.item` tại task kiểm tra trỏ tới dictionary nguồn của từng file.

Nếu file không tồn tại, phép đọc `item.stat.mode` có thể không có dữ liệu; trong môi trường yêu cầu báo lỗi rõ, nên phân tách bước kiểm tra tồn tại và bước kiểm tra metadata hoặc sử dụng cách truy cập an toàn phù hợp. Ví dụ trên được thiết kế cho các file mà role đã tạo thành công trước đó.

### 9.3. Kiểm tra khả năng đọc thực tế khi cần

Mode đúng chưa đảm bảo một tiến trình cụ thể mở được file. Nếu kiểm soát truy cập là yêu cầu quan trọng, bổ sung bài kiểm tra thực hiện **dưới đúng account dịch vụ** trong môi trường được cấp phép, ví dụ task đọc file không nhạy cảm với `become_user: appsvc`. Không in nội dung file bí mật để chứng minh quyền đọc; có thể kiểm tra một file test không chứa secret hoặc dùng phép kiểm tra được thiết kế để chỉ trả trạng thái thành công/thất bại.

Nếu một service chạy trong container, systemd sandbox hoặc với SELinux domain riêng, việc kiểm tra bằng shell của account có thể chưa hoàn toàn tương đương quyền thực của service. Khi đó cần kiểm tra cả process và policy tương ứng.

## 10. Cách quyết định mode theo yêu cầu, không theo thói quen

Dùng các câu hỏi sau cho mỗi đường dẫn:

1. **Đây là file hay thư mục?** Thư mục cần `x` để traverse; file dữ liệu thường không cần `x`.
2. **Tiến trình nào phải đọc nội dung?** Xác định user/group thực tế của process.
3. **Ai được sửa?** Với file cấu hình, thường nên giới hạn khả năng sửa cho role quản trị/owner và không cho service account tự sửa nếu không cần.
4. **Có bí mật không?** Nếu có, hạn chế others, cân nhắc quyền group thật sự cần thiết và bảo vệ log/bản sao lưu.
5. **Có quyền truy cập bổ sung không?** Kiểm tra tất cả thư mục cha, ACL, SELinux, mount và policy liên quan.
6. **Có thể chứng minh sau triển khai không?** Dùng `stat`, `assert` và kiểm tra hành vi ứng dụng.

Ví dụ:

| Đối tượng | Owner/group minh họa | Mode gợi ý trong bối cảnh nêu ra | Lý do |
| --- | --- | --- | --- |
| File JSON không chứa secret, mọi người cần đọc | `root:root` | `0644` | Owner sửa, những tài khoản khác đọc |
| File cấu hình chỉ dịch vụ appsvc cần đọc | `root:appsvc` | `0640` | Group dịch vụ đọc, others không có quyền |
| Private key chỉ root cần đọc | `root:root` | `0600` | Không cho group/others đọc |
| Thư mục public static assets | `root:root` | `0755` | Cho phép traverse và đọc danh sách theo yêu cầu |
| Thư mục cấu hình chỉ nhóm dịch vụ cần truy cập | `root:appsvc` | `0750` | Group traverse/read, others không được truy cập |
| Thư mục dữ liệu ứng dụng cần appsvc tự ghi | `appsvc:appsvc` | `0750` | Owner appsvc có `rwx`; phải kiểm soát nội dung bên trong riêng |

Đây là **các chính sách minh họa**, không phải đáp án bảo mật mặc định. Nếu một file không được phép lộ metadata hoặc service có cơ chế đọc dữ liệu khác, cần đánh giá cụ thể hơn trước khi áp mode.

## 11. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Mode thực tế khác dự định | `mode` viết dạng số không nháy hoặc nguồn biến sai kiểu | Dùng `"0640"`/`"0750"` và xác minh bằng `stat` |
| File tồn tại nhưng dịch vụ không đọc được | Group sai, directory thiếu `x`, ACL/SELinux hoặc process dùng user khác | Kiểm tra account, membership, thư mục cha và chính sách bổ sung |
| `chown failed` / `group not found` | User/group chưa tồn tại hoặc tên không khớp | Chuẩn hóa user/group trước task file/template |
| `Permission denied` khi ghi dưới `/etc` | SSH user không có quyền hoặc become chưa hợp lệ | Cấu hình `become` và quyền tối thiểu được phép, tránh cấp root rộng tùy tiện |
| File bị tạo với mode quá rộng | Không chỉ định `mode`, phụ thuộc `umask` hoặc file đích đã có mode sai | Khai báo owner/group/mode tường minh trong module |
| Task `file state=file` không tạo được file mới | `state=file` chỉ quản lý file đã có | Dùng `copy`, `template` hoặc `state=touch` theo mục đích |
| `--check` thất bại do group/thư mục chưa có | Các task trước ở check mode chưa tạo trạng thái thật | Kiểm thử trên máy đã bootstrap hoặc môi trường có thể khôi phục |
| `copy` không tìm thấy `src` | File nguồn không tồn tại trên control node hoặc sai vị trí role/playbook | Kiểm tra quy tắc tìm file nguồn và cấu trúc thư mục |
| `template` ghi được nhưng JSON sai | Jinja2 serialize không đúng hoặc validate thiếu | Dùng `to_json`/`validate`, kiểm tra schema và ứng dụng thực |
| Đặt `mode: 0640` đệ quy làm thư mục con không truy cập được | Trộn mode file và directory, dùng `recurse: true` không kiểm soát | Chia task theo loại đường dẫn, tránh chmod toàn cây |
| Có symlink và metadata khác kỳ vọng | Đường dẫn symlink trỏ nơi khác, `follow` và target khác nhau | Kiểm tra symlink/target và chế độ module |
| File tiếp tục `changed` mỗi lần chạy | Role khác sửa mode, template không ổn định, thay đổi ngoài Ansible | So sánh metadata/content có kiểm soát, truy nguồn thay đổi |
| `--diff` chứa private key/password | Ghi log nội dung file nhạy cảm | Không bật diff cho secret, dùng `no_log` và kiểm soát log |

## 12. Bài tập vận dụng

**Bài 1 — Đọc mode.** Giải thích ý nghĩa của `0644`, `0640`, `0600`, `0755` và `0750`. Trong những mode đó, lựa chọn nào phù hợp cho file JSON do root quản lý mà group `appsvc` được phép đọc còn others không được đọc?

**Bài 2 — Tệp và thư mục.** File `/etc/app/config.yml` có `root:appsvc` và `0640`, nhưng thư mục `/etc/app` là `root:root` và `0700`. User `appsvc` có đọc file được không? Hãy chỉ ra bước kiểm tra và cách thiết kế lại quyền đường dẫn.

**Bài 3 — YAML và octal.** Vì sao `mode: 644` không tương đương khai báo an toàn với `mode: "0644"`? Hãy sửa ba task file, copy và template sao cho mode được khai báo thống nhất.

**Bài 4 — Chủ sở hữu.** Một máy mới chưa có group `appsvc`, nhưng role đã cố tạo file `group: appsvc`. Vì sao task có thể thất bại? Hãy đề xuất thứ tự task chuẩn bị user/group, thư mục và file.

**Bài 5 — Kiểm tra metadata.** Viết `ansible.builtin.stat` và `ansible.builtin.assert` để xác minh `/etc/app/config.yml` tồn tại, là file thường, thuộc `root:appsvc` và có mode `0640`. Trong trường hợp nào kiểm tra này vẫn chưa chứng minh tiến trình ứng dụng mở được file?

**Bài 6 — Rủi ro đệ quy.** Đồng nghiệp đề xuất chạy `file` với `path=/srv/app`, `state=directory`, `mode="0640"`, `recurse=true` để “bảo mật toàn bộ app”. Nêu ít nhất ba rủi ro và cách thay bằng các task cụ thể cho directory, config, executable và data.

**Bài 7 — Secrets và quyền đọc.** Một file chứa token được đặt `root:root` mode `0600`, nhưng tiến trình ứng dụng chạy dưới `appsvc` cần đọc token. Vì sao cấu hình có thể làm ứng dụng lỗi? Nêu các lựa chọn quản lý quyền phù hợp hơn, kết hợp kiểm soát bí mật từ Vault/secret manager và log.

**Bài 8 — Check mode và drift.** Trong lần `--check --diff` trên máy mới, task template thất bại vì thư mục đích chưa tồn tại; trên máy đã cấu hình, thay đổi chỉ ở mode file. Giải thích hai hiện tượng và cách kiểm tra an toàn trước rollout production.

**Gợi ý đối chiếu:** (1) `0640` phù hợp cho file root:appsvc theo giả định nhóm có quyền đọc. (2) Không, thư mục thiếu quyền traverse cho appsvc; cần sửa group/mode thư mục cha theo chính sách. (3) Dạng số không nháy có thể bị diễn giải sai; dùng chuỗi `"0644"`. (4) Tạo group/user trước, rồi thư mục, copy/template. (5) `stat` trả `pw_name`/`gr_name`/`mode`; ACL, SELinux và đường đi còn có thể chặn quyền thực tế. (6) Thư mục mất `x`, executable mất bit chạy, file có chủ khác bị thay quyền; quản lý theo từng loại. (7) `0600` chỉ root đọc theo các bit cơ bản; cần thiết kế quyền group riêng hoặc cơ chế cấp secret khác, tránh `0644` tùy tiện. (8) Check mode không tạo mọi trạng thái trung gian; sửa mode trên máy đã có file là một thay đổi metadata được Ansible phát hiện.

## Tổng kết

**Owner, group và mode** là một phần của cấu hình mong muốn, có tác động trực tiếp tới khả năng chạy dịch vụ và an toàn thông tin. Với Ansible, hãy đặt quyền một cách **tường minh** trong `file`, `copy` và `template`, ưu tiên biểu diễn mode bằng chuỗi octal có bốn chữ số như `"0640"` hoặc `"0750"`, thay vì dựa vào cách parser hiểu số hay `umask`. Phân biệt file và thư mục, chuẩn bị đúng user/group, kiểm tra cả các thư mục cha và giới hạn tác động của thay đổi đệ quy. Dùng `stat`/`assert` để xác minh metadata, kết hợp kiểm tra chức năng thực tế cùng quy trình `--check --diff` có kiểm soát. Cách làm này giúp roles, templates và playbooks duy trì quyền truy cập nhất quán trên nhiều máy, giảm configuration drift và bảo vệ dữ liệu tốt hơn trong vận hành DevOps.
