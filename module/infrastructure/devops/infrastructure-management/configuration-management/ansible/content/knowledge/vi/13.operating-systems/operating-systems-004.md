# Quản lý tài khoản, nhóm và SSH authorized key

## Mục tiêu bài học

Trong chương **Hệ điều hành** của module Ansible, việc tạo tài khoản dịch vụ, gán nhóm và cấp quyền đăng nhập SSH là những thao tác nền tảng để vận hành máy chủ nhất quán. Sau bài học, bạn có thể:

- Quản lý tài khoản trên managed node bằng module `ansible.builtin.user`: tạo, điều chỉnh thuộc tính, khóa hoặc xóa tài khoản theo yêu cầu.
- Tạo và quản lý nhóm bằng `ansible.builtin.group`, hiểu quan hệ giữa nhóm chính và nhóm bổ sung.
- Cấp, cập nhật và thu hồi SSH public key bằng `ansible.posix.authorized_key`.
- Phân biệt `groups`, `append`, `primary`, `remove`, `state` và `exclusive` để tránh thay đổi quyền ngoài dự kiến.
- Quản lý thư mục home, shell, UID/GID, quyền file và khóa SSH theo nguyên tắc quyền tối thiểu.
- Xác minh trạng thái bằng `id`, `getent`, `stat`, `sshd` và kiểm tra idempotence trước khi triển khai hàng loạt.
- Xử lý khác biệt giữa các hệ điều hành Linux/Unix và xây dựng quy trình thu hồi quyền truy cập có kiểm soát.

Trong hệ thống tự động hóa cấu hình hạ tầng, Ansible cần bảo đảm các máy có tài khoản, nhóm và phương thức đăng nhập đúng chính sách. Những cấu hình này tác động trực tiếp tới khả năng truy cập hệ thống; một lỗi về nhóm chính hoặc danh sách authorized key có thể khiến người dùng mất quyền làm việc hoặc một tài khoản không mong muốn vẫn đăng nhập được.

## 1. Mô hình tài khoản, nhóm và SSH key

Trên Linux/Unix, một tài khoản người dùng thường có các thuộc tính:

- **Tên tài khoản**: định danh dùng khi đăng nhập, ví dụ `deploy`, `appsvc`.
- **UID**: số định danh người dùng; hệ điều hành dùng UID để gắn quyền sở hữu file và tiến trình.
- **Primary group**: nhóm chính của tài khoản, thường được xác định qua GID trong cơ sở dữ liệu tài khoản.
- **Supplementary groups**: các nhóm bổ sung cấp quyền truy cập tài nguyên.
- **Home directory**: thư mục cá nhân, thường là `/home/deploy`.
- **Login shell**: shell được dùng khi đăng nhập tương tác, ví dụ `/bin/bash`; tài khoản dịch vụ có thể dùng `/usr/sbin/nologin`.
- **Authentication**: cơ chế xác thực, có thể là password, SSH public key, certificate hoặc tích hợp danh tính khác.

SSH public key authentication sử dụng một cặp khóa:



```text
Máy người dùng / CI (SSH client)
  Private key: giữ bí mật, không gửi lên server
          |
          | SSH public-key authentication
          v
Managed node (SSH server)
  ~/.ssh/authorized_keys
  Public key được phép đăng nhập
```

Private key phải được giữ ở phía client hoặc secret manager được phê duyệt. Ansible chỉ cần cài **public key** vào tệp `authorized_keys` của tài khoản đích. Không gửi private key lên managed node hoặc lưu private key dạng rõ trong repository.

| Thành phần | Nơi thường quản lý | Mục đích |
| --- | --- | --- |
| User account | Managed node, qua module `user` | Danh tính của tiến trình và phiên đăng nhập |
| Primary group | Managed node, qua module `group` và thuộc tính `group` của user | Nhóm chính của tài khoản |
| Supplementary groups | Managed node, qua thuộc tính `groups` của user | Quyền bổ sung đối với tài nguyên |
| Public key | `~/.ssh/authorized_keys` trên managed node | Cho phép client tương ứng xác thực SSH |
| Private key | Client/agent/secret manager | Chứng minh client sở hữu khóa; giữ bí mật |

Ansible quản lý **trạng thái mong muốn**. Nếu tài khoản đã tồn tại, module có thể điều chỉnh thuộc tính để đạt cấu hình đã khai báo; nếu cấu hình đã đúng, lần chạy tiếp theo thường không báo thay đổi.

## 2. Chuẩn bị inventory và quyền quản trị

Ví dụ inventory cho hai máy Linux trong phòng lab:

```ini
[linux]
app01 ansible_host=192.0.2.10 ansible_user=automation
app02 ansible_host=192.0.2.11 ansible_user=automation
```

Các IP thuộc dải dành cho tài liệu. Khi thực hành với máy thật, thay bằng host bạn được phép quản lý và cấu hình kết nối SSH thích hợp.

Tạo user, group, thư mục home và authorized key thường cần quyền quản trị. Nếu tài khoản kết nối có quyền sudo, play có thể dùng:

```yaml
---
- name: Quan ly tai khoan tren Linux
  hosts: linux
  become: true
  gather_facts: true
  tasks:
    - name: Kiem tra he dieu hanh
      ansible.builtin.debug:
        msg: "{{ ansible_facts['distribution'] }} {{ ansible_facts['distribution_version'] }}"
```

Chạy thử trên một host trước:

```bash
ansible -i inventory.ini linux --list-hosts
ansible -i inventory.ini linux --limit app01 -m ansible.builtin.ping
```

`--list-hosts` chỉ xác nhận tập máy được chọn; `ping` của Ansible kiểm tra kết nối và khả năng chạy module Python, không phải phép ping ICMP.

Không bật `become` bằng cách truyền một cờ mà chưa kiểm tra quyền trên managed node. Tài khoản kết nối cần được cấp quyền theo chính sách sudoers; private key SSH và mật khẩu become được quản lý riêng.

## 3. Quản lý nhóm với ansible.builtin.group

Module `ansible.builtin.group` tạo, điều chỉnh hoặc xóa một nhóm trên managed node.

Ví dụ tạo nhóm cho ứng dụng và nhóm vận hành:

```yaml
- name: Tao nhom ung dung
  ansible.builtin.group:
    name: appteam
    state: present
    system: false

- name: Tao nhom van hanh
  ansible.builtin.group:
    name: ops
    state: present
```

Các tham số thường dùng:

| Tham số | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `name` | Tên nhóm | Bắt buộc |
| `state: present` | Đảm bảo nhóm tồn tại | Là lựa chọn thường dùng |
| `state: absent` | Xóa nhóm | Chỉ dùng khi chắc chắn không còn phụ thuộc |
| `gid` | GID mong muốn | Kiểm soát khi cần nhất quán giữa máy |
| `system: true` | Tạo system group | Dành cho tài khoản/dịch vụ hệ thống |
| `force` | Cho phép xóa group theo điều kiện hệ điều hành | Có thể gây hậu quả; không bật tùy tiện |

Nếu cần GID cố định cho một ứng dụng trên nhiều máy, hãy chọn giá trị theo quy hoạch UID/GID toàn tổ chức và kiểm tra trước khi áp dụng. GID trùng một nhóm khác có thể gây sở hữu file hoặc quyền truy cập không như mong muốn.

Kiểm tra nhóm sau khi tạo:

```bash
getent group appteam
getent group ops
```

Đầu ra có dạng `group_name:x:GID:member1,member2`. Danh sách thành viên supplementary group có thể không liệt kê người dùng nếu họ chỉ dùng nhóm đó làm primary group.

Tài liệu: [ansible.builtin.group](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/group_module.html).

## 4. Tạo tài khoản bằng ansible.builtin.user

Ví dụ tạo tài khoản dịch vụ `appsvc`:

```yaml
- name: Tao tai khoan dich vu
  ansible.builtin.user:
    name: appsvc
    comment: "Service account for orders application"
    group: appteam
    groups: ops
    append: true
    home: /var/lib/appsvc
    create_home: true
    shell: /usr/sbin/nologin
    system: true
    state: present
```

Ý nghĩa các tham số:

| Tham số | Ý nghĩa | Cần lưu ý |
| --- | --- | --- |
| `name` | Tên tài khoản | Bắt buộc |
| `comment` | Mô tả/GECOS | Nên mô tả vai trò, không nhúng bí mật |
| `uid` | UID mong muốn | Cần kiểm tra xung đột UID |
| `group` | Primary group | Nhóm phải tồn tại hoặc được quản lý trước |
| `groups` | Danh sách supplementary groups | Có thể ảnh hưởng các nhóm đã có |
| `append` | Giữ nhóm bổ sung hiện tại và thêm nhóm yêu cầu | Mặc định không phải hành vi append |
| `home` | Đường dẫn home | Tùy hệ điều hành và chính sách thư mục |
| `create_home` | Tạo home khi tạo user | Không đồng nghĩa mọi đường dẫn tùy chỉnh đều đã có quyền đúng |
| `shell` | Login shell | Tài khoản dịch vụ nên dùng shell phù hợp chính sách |
| `system` | Tạo system account | Không phải mọi hệ điều hành xử lý UID system giống nhau |
| `state` | `present` hoặc `absent` | Xóa tài khoản cần đánh giá dữ liệu và tiến trình liên quan |
| `expires` | Thời điểm hết hạn tài khoản trên nền tảng hỗ trợ | Cách biểu diễn/khả năng hỗ trợ phụ thuộc OS |
| `password_lock` | Khóa trường mật khẩu đăng nhập theo nền tảng hỗ trợ | Không đồng nghĩa vô hiệu hóa mọi cơ chế SSH/public key |
| `remove` | Xóa home/mail spool khi xóa user trên nền tảng hỗ trợ | Có thể mất dữ liệu; cân nhắc trước khi dùng |

`group` chọn **primary group**, còn `groups` chọn **supplementary groups`. Đây là hai cấu hình khác nhau. Ví dụ trên đặt primary group là `appteam` và bổ sung `ops`.

### 4.1. Cẩn trọng với append và groups

Nếu bạn viết:

```yaml
groups:
  - ops
append: false
```

Ansible có thể làm cho danh sách supplementary groups của user chỉ còn nhóm được khai báo, loại bỏ các nhóm bổ sung khác mà tài khoản đang có. Điều này có thể làm mất quyền truy cập vào thư mục hoặc dịch vụ.

Khi muốn **thêm** một nhóm mà vẫn giữ những nhóm hiện có, dùng:

```yaml
groups:
  - ops
append: true
```

Nếu mục tiêu là quản lý toàn bộ danh sách nhóm theo policy, `append: false` có thể phù hợp, nhưng cần xác định rõ nhóm nào sẽ bị loại và kiểm tra trước khi triển khai. Đừng sử dụng `append: false` chỉ vì muốn thêm một nhóm mới.

### 4.2. Tạo tài khoản người vận hành có home và shell

```yaml
- name: Tao tai khoan deploy
  ansible.builtin.user:
    name: deploy
    comment: "Automation deployment user"
    group: deploy
    groups:
      - appteam
      - ops
    append: true
    home: /home/deploy
    create_home: true
    shell: /bin/bash
    state: present
```

Nhóm primary `deploy` cần được tạo trước, hoặc được tạo bởi quy trình phù hợp. Đối với người dùng tương tác, shell đăng nhập và home directory phải phù hợp chính sách của tổ chức. Không dùng shell `/bin/bash` cho tài khoản dịch vụ nếu không có nhu cầu.

### 4.3. Khóa và mở khóa tài khoản

Có thể dùng `password_lock` để khóa trường password trên các nền tảng được hỗ trợ:

```yaml
- name: Khoa password cua tai khoan
  ansible.builtin.user:
    name: deploy
    password_lock: true
    state: present
```

Mở lại khi có phê duyệt:

```yaml
- name: Mo khoa password cua tai khoan
  ansible.builtin.user:
    name: deploy
    password_lock: false
    state: present
```

**Khóa password không nhất thiết chặn mọi dạng SSH public key hoặc mọi cơ chế xác thực.** Hành vi đăng nhập còn phụ thuộc SSH daemon, PAM, shell, trạng thái tài khoản và chính sách của hệ điều hành. Muốn thu hồi quyền đăng nhập SSH bằng public key, phải xử lý authorized key riêng.

### 4.4. Xóa user

```yaml
- name: Xoa tai khoan khi da duoc phe duyet
  ansible.builtin.user:
    name: olddeploy
    state: absent
    remove: false
```

Ví dụ đặt `remove: false` để không yêu cầu xóa home/mail spool qua tham số này. Nếu đặt `remove: true`, module có thể xóa thư mục home/mail spool trên nền tảng hỗ trợ. Dữ liệu ứng dụng hoặc file do người dùng sở hữu có thể nằm ngoài home; việc xóa account không thay thế kế hoạch lưu trữ, chuyển quyền sở hữu và lưu giữ audit.

Trước khi xóa user:

1. Xác minh danh tính, host và phê duyệt.
2. Kiểm tra tiến trình, cron, service và file do user sở hữu.
3. Thu hồi key và quyền truy cập từ hệ thống liên quan.
4. Xác định cách giữ lại dữ liệu theo chính sách.
5. Chỉ sau đó mới thực hiện thao tác xóa.

Tài liệu: [ansible.builtin.user](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/user_module.html).

## 5. Cấp SSH public key bằng ansible.posix.authorized_key

Module quản lý authorized key thuộc collection **ansible.posix**, không nằm trong namespace builtin của ansible-core. Trước khi dùng, cài collection theo môi trường đã được quản lý:

```bash
ansible-galaxy collection install ansible.posix
```

Ví dụ cấu hình key cho user `deploy`:

```yaml
- name: Cai public key cho deploy
  ansible.posix.authorized_key:
    user: deploy
    state: present
    key: "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAA... deploy@laptop"
    path: /home/deploy/.ssh/authorized_keys
    manage_dir: true
```

Các tham số:

| Tham số | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `user` | Tài khoản sở hữu authorized_keys | Tài khoản phải tồn tại |
| `key` | Public key hoặc nội dung khóa cần xử lý | Không phải private key |
| `state: present` | Đảm bảo key có mặt | Idempotent nếu key đã tồn tại |
| `state: absent` | Thu hồi key tương ứng | Cần đưa đúng khóa cần xóa |
| `path` | Đường dẫn tệp authorized_keys | Mặc định dựa trên home của user, nếu không chỉ định |
| `manage_dir` | Cho phép module quản lý thư mục `.ssh` | Mặc định true; cần cân nhắc quyền và ownership |
| `key_options` | Tùy chọn giới hạn trước public key | Dùng khi cần restrict source/command/forwarding |
| `exclusive` | Chỉ giữ các key được chỉ định trong task | Có tác dụng thay thế danh sách, không phải append |
| `validate_certs` | Xác thực TLS với nguồn tải key qua URL trong tình huống hỗ trợ | Không tắt xác minh chứng chỉ tùy tiện |

Ví dụ public key ở trên là chuỗi minh họa rút gọn, không phải khóa có thể đăng nhập. Khi triển khai, thay bằng **public key hợp lệ đã được xác minh**.

### 5.1. Đọc public key từ file trên control node

Một cách quản lý public key rõ ràng là đặt file trong dự án:

```text
files/
└── ssh/
    └── deploy_ed25519.pub
```

Trong playbook, dùng lookup để đọc public key:

```yaml
- name: Cai public key tu repository
  ansible.posix.authorized_key:
    user: deploy
    state: present
    key: "{{ lookup('ansible.builtin.file', 'files/ssh/deploy_ed25519.pub') }}"
    manage_dir: true
```

File `.pub` chứa public key; không đặt private key trong thư mục này. Để người review xác minh key, quản lý file công khai cùng thông tin owner/team/comment và quy trình thu hồi.

### 5.2. Hạn chế quyền của public key bằng key_options

Có thể thêm các tùy chọn trước key, ví dụ giới hạn nguồn IP hoặc vô hiệu hóa forwarding khi phù hợp:

```yaml
- name: Cai key chi cho phep tu mang van phong
  ansible.posix.authorized_key:
    user: deploy
    state: present
    key: "{{ lookup('ansible.builtin.file', 'files/ssh/deploy_ed25519.pub') }}"
    key_options: 'from="192.0.2.0/24",no-agent-forwarding,no-port-forwarding'
    manage_dir: true
```

Dải IP trong ví dụ chỉ minh họa cú pháp. Tùy chọn `from` được áp dụng ở phía SSH server và cần khớp nguồn địa chỉ mà server thực tế nhìn thấy. Các tùy chọn `no-agent-forwarding`, `no-port-forwarding` có thể làm hỏng workflow cần forwarding; chỉ bật khi đã xác nhận nhu cầu.

Một chính sách restrict khác có thể dùng `command="..."` để giới hạn lệnh, nhưng lệnh forced-command phải được thiết kế an toàn, kiểm tra biến môi trường và không tạo đường thoát sang shell tùy ý.

### 5.3. Thu hồi key

Dùng cùng public key và `state: absent`:

```yaml
- name: Thu hoi public key cu
  ansible.posix.authorized_key:
    user: deploy
    state: absent
    key: "{{ lookup('ansible.builtin.file', 'files/ssh/old_deploy_ed25519.pub') }}"
```

Module đối chiếu key trong authorized_keys để xóa mục tương ứng. Cần đảm bảo file chứa đúng public key đã được cấp trước đó; không dùng một key gần giống hoặc file đã bị thay thế nội dung.

Tài liệu: [ansible.posix.authorized_key](https://docs.ansible.com/projects/ansible/latest/collections/ansible/posix/authorized_key_module.html).

## 6. exclusive: quản lý một hay nhiều authorized key

Đây là tùy chọn dễ gây mất quyền truy cập nhất.

Mặc định, module thêm key mà không xóa các key khác. Nhưng nếu đặt:

```yaml
- name: Chi giu key khai bao
  ansible.posix.authorized_key:
    user: deploy
    state: present
    key: "{{ lookup('ansible.builtin.file', 'files/ssh/deploy_ed25519.pub') }}"
    exclusive: true
```

module có thể xóa những key khác khỏi tệp và chỉ giữ key được truyền trong task. Điều đó có thể loại bỏ key break-glass hoặc key của một đội khác, khiến người dùng mất quyền đăng nhập.

**Quan trọng: `exclusive: true` không xử lý nhiều item của loop theo kiểu tích lũy.** Mỗi lần lặp có thể thay thế danh sách được quản lý ở lần đó. Nếu cần quản lý nhiều key như một tập hợp, đưa toàn bộ nội dung key vào một tham số `key` dạng nhiều dòng, thay vì loop từng key với `exclusive: true`.

Ví dụ:

```yaml
- name: Quan ly tap key duoc phep
  ansible.posix.authorized_key:
    user: deploy
    state: present
    key: "{{ lookup('ansible.builtin.file', 'files/ssh/deploy_authorized_keys') }}"
    exclusive: true
    manage_dir: true
```

File `deploy_authorized_keys` chứa các public key được tổ chức phê duyệt, mỗi key trên một dòng. Task trên có chủ đích tuyên bố rằng **danh sách trong file là danh sách đầy đủ được phép** cho tài khoản. Chỉ dùng khi đã có quy trình sở hữu toàn bộ key và có phương án truy cập dự phòng; không dùng trên tài khoản quản trị duy nhất trước khi xác nhận access path khác.

Nếu chỉ muốn thêm một key mới trong khi giữ key khác, để mặc định `exclusive: false`.

## 7. Quyền thư mục .ssh và authorized_keys

SSH thường từ chối sử dụng authorized_keys nếu quyền hoặc ownership không phù hợp với chính sách `StrictModes` của SSH daemon.

Ví dụ chuẩn hóa quyền cho home của deploy:

```yaml
- name: Tao thu muc .ssh
  ansible.builtin.file:
    path: /home/deploy/.ssh
    state: directory
    owner: deploy
    group: deploy
    mode: "0700"

- name: Dam bao quyen authorized_keys
  ansible.builtin.file:
    path: /home/deploy/.ssh/authorized_keys
    state: touch
    owner: deploy
    group: deploy
    mode: "0600"
```

Tuy nhiên, file thứ hai dùng `state: touch` có thể tạo file rỗng nếu chưa có; khi quản lý authorized key, module `ansible.posix.authorized_key` thường có thể tạo và quản lý file cần thiết. Bạn không bắt buộc phải tạo rỗng bằng task trên trước. Nếu dùng task file để chuẩn hóa quyền, cần đảm bảo task không vô tình xóa nội dung hoặc chạy sai thứ tự.

Một playbook kết hợp:

```yaml
- name: Quan ly key SSH cho deploy
  hosts: linux
  become: true
  gather_facts: false

  tasks:
    - name: Dam bao home va .ssh co quyen dung
      ansible.builtin.file:
        path: /home/deploy/.ssh
        state: directory
        owner: deploy
        group: deploy
        mode: "0700"

    - name: Cai public key
      ansible.posix.authorized_key:
        user: deploy
        key: "{{ lookup('ansible.builtin.file', 'files/ssh/deploy_ed25519.pub') }}"
        state: present
        manage_dir: true
```

Sau khi cài key, xác minh ownership/mode và thử SSH từ máy client tương ứng. Không nên kết luận public key hoạt động chỉ vì module báo `ok`: SSH daemon có thể có cấu hình `AuthorizedKeysFile` khác, user shell bị khóa, account expired, hoặc policy PAM/AllowUsers/AllowGroups chặn đăng nhập.

## 8. Ví dụ playbook tổng hợp: group, user và authorized key

Giả sử chính sách lab cần:

- Có nhóm `appteam`.
- Có tài khoản dịch vụ `appsvc`, primary group `appteam`, không cần shell tương tác.
- Có tài khoản vận hành `deploy`, thuộc nhóm chính `deploy` và bổ sung `appteam`, giữ nhóm bổ sung hiện có.
- Cài public key từ repository vào tài khoản `deploy`.

Ví dụ playbook:

```yaml
---
- name: Tao tai khoan va key cho he thong lab
  hosts: linux
  become: true
  gather_facts: false

  tasks:
    - name: Tao primary group
      ansible.builtin.group:
        name: deploy
        state: present

    - name: Tao nhom ung dung
      ansible.builtin.group:
        name: appteam
        state: present

    - name: Tao tai khoan ung dung
      ansible.builtin.user:
        name: appsvc
        comment: "Orders application service"
        group: appteam
        home: /var/lib/appsvc
        create_home: true
        shell: /usr/sbin/nologin
        system: true
        state: present

    - name: Tao tai khoan van hanh
      ansible.builtin.user:
        name: deploy
        comment: "Automation operator"
        group: deploy
        groups:
          - appteam
        append: true
        home: /home/deploy
        create_home: true
        shell: /bin/bash
        state: present

    - name: Dat quyen thu muc SSH
      ansible.builtin.file:
        path: /home/deploy/.ssh
        state: directory
        owner: deploy
        group: deploy
        mode: "0700"

    - name: Cai authorized public key
      ansible.posix.authorized_key:
        user: deploy
        state: present
        key: "{{ lookup('ansible.builtin.file', 'files/ssh/deploy_ed25519.pub') }}"
        manage_dir: true
```

Chạy syntax check và xem host trước:

```bash
ansible-playbook -i inventory.ini accounts.yml --syntax-check
ansible-playbook -i inventory.ini accounts.yml --list-hosts
ansible-playbook -i inventory.ini accounts.yml --limit app01 --check --diff
```

Đây là playbook **có thay đổi trạng thái hệ thống** khi chạy thật. `--check` có giới hạn: một số module có thể không mô phỏng được mọi hiệu ứng hoặc không có thông tin về tài khoản/nhóm sẽ được tạo trước trong cùng lượt chạy. Hãy thử trên host lab và giữ một phiên SSH dự phòng đang hoạt động khi thay đổi tài khoản quản trị.

## 9. Xác minh tài khoản, nhóm và authorized key sau khi chạy

Có thể dùng lệnh chỉ đọc trên managed node để kiểm tra kết quả:

```bash
id deploy
id appsvc
getent passwd deploy
getent passwd appsvc
getent group deploy
getent group appteam
stat -c '%U %G %a %n' /home/deploy/.ssh
stat -c '%U %G %a %n' /home/deploy/.ssh/authorized_keys
```

Các lệnh `stat -c` là ví dụ cho GNU/Linux; trên BSD/macOS cú pháp có thể khác. Có thể thay bằng module `ansible.builtin.stat` để thu thập metadata độc lập shell.

Kiểm tra authorized key bằng cách đọc metadata hoặc so sánh public key cụ thể. Tránh in toàn bộ authorized_keys lên log nếu file có comment, nội dung hoặc tùy chọn mà tổ chức xem là thông tin nhạy cảm.

Có thể dùng Ansible facts để ghi nhận account hiện tại, nhưng facts hệ thống không nhất thiết cung cấp đầy đủ danh sách authorized key. Đối với mục tiêu kiểm tra key, module và dữ liệu quản lý key phải được dùng một cách có kiểm soát.

### 9.1. Xác minh bằng module stat

```yaml
- name: Kiem tra metadata authorized_keys
  ansible.builtin.stat:
    path: /home/deploy/.ssh/authorized_keys
  register: authorized_keys_info

- name: Xac nhan file co ton tai va permission dung
  ansible.builtin.assert:
    that:
      - authorized_keys_info.stat.exists
      - authorized_keys_info.stat.isreg
      - authorized_keys_info.stat.mode == '0600'
    fail_msg: "authorized_keys khong ton tai hoac mode khong dung."
```

Ví dụ này giả định đường dẫn home cố định `/home/deploy` và policy yêu cầu mode `0600`. Nếu home thay đổi theo host hoặc OS, nên lấy đường dẫn từ biến được quản lý thay vì hardcode.

### 9.2. Kiểm tra idempotence

Chạy cùng playbook lần thứ hai:

- Group/user/key đã đúng thì các task tương ứng thường báo `ok`.
- Nếu Ansible liên tục báo `changed`, kiểm tra giá trị đầu vào có ổn định, `append`/groups có xung đột, nội dung key có newline/format khác, và quyền file có bị tiến trình khác chỉnh sửa không.
- Không dùng `changed_when: false` để che giấu thay đổi của module user/group/key. Các module trạng thái đã biết cách báo thay đổi; cần tìm nguyên nhân thay vì làm sai kết quả.

Kiểm tra idempotence quan trọng với nhiều máy: cùng một policy cần tạo cùng kết quả mà không tạo thay đổi mới ở mỗi lượt chạy.

## 10. Khác biệt hệ điều hành và khả năng tương thích

Các module builtin cố gắng chuẩn hóa giao diện nhưng khả năng chi tiết phụ thuộc hệ điều hành và công cụ hệ thống.

| Hệ điều hành | Điểm cần chú ý |
| --- | --- |
| Debian/Ubuntu | User/group thường được quản lý qua cơ sở dữ liệu hệ thống; shell, home và nhóm cần tồn tại đúng |
| RHEL/Rocky/AlmaLinux | Có thể dùng công cụ useradd/usermod/groupadd; chính sách UID/GID và SELinux bổ sung cần được xem xét |
| SUSE | Một số hành vi account utility và default group khác distribution khác |
| Alpine Linux | BusyBox và cấu hình account có thể khác; cần xác nhận shell, home và package liên quan |
| FreeBSD | Cấu trúc user/group và đường dẫn home có thể khác; module hỗ trợ một số nền tảng, nhưng phải kiểm tra tham số cụ thể |
| Windows | Không dùng `ansible.builtin.user`/POSIX authorized_keys theo cách Linux; dùng module Windows account và cơ chế OpenSSH/Windows phù hợp |

Đối với SSH, không giả định mọi hệ thống đặt tệp tại `~/.ssh/authorized_keys`. OpenSSH server có cấu hình `AuthorizedKeysFile`, account home, quyền thư mục và policy riêng. Hãy kiểm tra cấu hình của daemon và tiêu chuẩn OS trước khi triển khai.

Với account dịch vụ, có thể lựa chọn UID system theo quy hoạch tổ chức. Đừng hardcode UID/GID dùng chung trên các máy có cấu trúc người dùng khác nhau nếu chưa kiểm tra trùng lặp.

## 11. Quản lý vòng đời khóa SSH và quyền truy cập

Public key thường gắn với một cá nhân, máy CI hoặc service principal. Một quy trình vận hành nên ghi nhận:

| Thông tin | Ví dụ | Mục đích |
| --- | --- | --- |
| Owner/key owner | Nhóm Platform hoặc tài khoản CI | Biết ai chịu trách nhiệm |
| Fingerprint | SHA256 fingerprint của public key | Đối chiếu khóa không cần công bố private key |
| Public key comment | `deploy@runner` | Gợi nhớ nguồn, không phải bằng chứng xác thực |
| Host/user scope | `deploy@app01,app02` | Giới hạn nơi khóa được cài |
| Ngày hiệu lực/thu hồi | Theo quy định nội bộ | Luân chuyển khóa có kế hoạch |
| Thu hồi | Task authorized_key state absent | Loại bỏ khóa khỏi tài khoản đích |

Quy trình rotation có thể thực hiện theo các bước:

1. Tạo key pair mới trên client hoặc hệ thống quản lý khóa; private key không rời nơi được phép lưu.
2. Xác minh fingerprint và owner của public key mới.
3. Cài key mới vào host đích, giữ key cũ trong giai đoạn chuyển tiếp có giới hạn.
4. Kiểm tra đăng nhập mới từ đúng client và phạm vi được phép.
5. Thu hồi key cũ bằng `state: absent`; nếu muốn quản lý toàn bộ tập key, dùng `exclusive` sau khi thống nhất danh sách đầy đủ.
6. Ghi nhận kết quả, thu hồi bản sao bí mật cũ trong secret manager theo chính sách.

Đừng xóa key cũ trước khi xác minh key mới và giữ đường truy cập quản trị dự phòng. Khi thu hồi quyền người dùng, cần kiểm tra cả key, group, sudoers, token, account trên hệ thống danh tính ngoài máy chủ và phiên SSH đang hoạt động. Loại bỏ một dòng authorized_keys không tự kết thúc các phiên đã đăng nhập.

## 12. Những lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| `Group ... does not exist` | Tạo user trước khi tạo primary group | Tạo group trước hoặc tổ chức thứ tự task phù hợp |
| User mất quyền vào thư mục sau khi playbook chạy | `groups` thay thế supplementary groups cũ vì `append: false` | Kiểm tra danh sách nhóm, thêm `append: true` khi mục tiêu là bổ sung |
| SSH báo permission denied dù key đã được thêm | Home, .ssh hoặc authorized_keys sai owner/mode; sshd policy chặn | Kiểm tra `StrictModes`, `AuthorizedKeysFile`, quyền và log sshd |
| Key đúng nhưng user không đăng nhập được | Shell nologin, account locked/expired, AllowUsers/AllowGroups, PAM | Kiểm tra trạng thái account và chính sách SSH toàn cục |
| Tài khoản vẫn đăng nhập bằng key sau khi khóa password | Password lock không nhất thiết vô hiệu hóa public key | Thu hồi authorized key và kiểm tra chính sách sshd nếu cần |
| Chạy authorized_key với loop làm mất key trước đó | `exclusive: true` được áp dụng cho từng item | Truyền toàn bộ key trong một lần gọi hoặc để exclusive false |
| `authorized_key` báo collection/module không tìm thấy | Chưa cài collection ansible.posix hoặc environment path sai | Cài collection vào execution environment được dùng |
| Key bị thêm trùng hoặc task luôn changed | Nội dung key/comment/format không ổn định hoặc tệp bị tác nhân khác cập nhật | Kiểm tra exact public key và trạng thái file |
| Xóa user nhưng dữ liệu vẫn còn | `remove: false` hoặc dữ liệu nằm ngoài home | Kiểm tra chính sách dữ liệu; backup/migrate trước khi xóa |
| UID/GID xung đột | ID đã được dùng cho account/group khác | Kiểm tra `getent passwd`, `getent group` và quy hoạch ID |
| SSH không nhận key trong đường dẫn mặc định | sshd cấu hình AuthorizedKeysFile khác hoặc home khác | Đọc cấu hình sshd và đặt `path` đúng cho authorized_key |
| Chạy bằng become thất bại | SSH user chưa được phép sudo, cần password hoặc sudoers hạn chế | Kiểm tra sudo policy và dùng become credentials được bảo vệ |

Một quy trình chẩn đoán gọn:

1. Xác minh inventory và host target bằng `--list-hosts`.
2. Xác minh user/group bằng `getent` hoặc task kiểm tra tương đương.
3. Xác minh home, .ssh, authorized_keys có tồn tại và đúng owner/mode.
4. So sánh public key/fingerprint được cấp với key quản lý.
5. Kiểm tra log SSH daemon, account shell, expiry, PAM và policy AllowUsers/AllowGroups.
6. Thử đăng nhập từ client thật, không suy luận chỉ từ kết quả Ansible task.

## 13. Bài thực hành tổng hợp

**Bối cảnh:** Bạn cần chuẩn hóa hai máy Linux lab cho ứng dụng nội bộ. Yêu cầu gồm:

- Nhóm `appteam` tồn tại.
- Tài khoản `appsvc` là system account, primary group `appteam`, không có shell tương tác.
- Tài khoản `deploy` tồn tại, có home `/home/deploy`, shell `/bin/bash`, primary group `deploy`.
- Tài khoản `deploy` được bổ sung vào nhóm `appteam` nhưng phải giữ supplementary groups đang có.
- Một public key đã được tổ chức phê duyệt được cài vào authorized_keys.
- Lần chạy tiếp theo không tạo thay đổi nếu hệ thống đã đạt đúng trạng thái.

Thực hiện:

1. Kiểm tra tập host và quyền sudo.
2. Tạo group cần thiết trước khi tạo user.
3. Tạo hai tài khoản với primary group, home, shell, system flag phù hợp.
4. Dùng `append: true` khi muốn bổ sung nhóm mà không xóa nhóm hiện tại.
5. Cài public key từ file `.pub` trong repository bằng lookup file.
6. Chuẩn hóa quyền `.ssh` và kiểm tra file authorized_keys.
7. Chạy lại playbook, ghi nhận task nào `ok`, task nào `changed`.
8. Trên một host lab riêng, thu hồi key cũ bằng `state: absent`; không áp dụng lệnh thu hồi trên tài khoản quản trị duy nhất.
9. Kiểm tra đăng nhập bằng key mới từ đúng client.

Bảng kết quả cần ghi nhận:

| Kiểm tra | Giá trị mong đợi |
| --- | --- |
| `getent group appteam` | Nhóm tồn tại |
| `id appsvc` | Primary group là appteam; shell là nologin theo OS |
| `id deploy` | Primary group deploy; supplementary group có appteam |
| Home deploy | `/home/deploy`, owner deploy |
| `.ssh` | Owner deploy, mode `0700` |
| authorized_keys | Owner deploy, mode theo policy (ví dụ `0600`) |
| SSH test | Đăng nhập bằng public-key tương ứng thành công |
| Lượt chạy thứ hai | Không phát sinh thay đổi ngoài dự kiến |

### Câu hỏi tự kiểm tra

1. Primary group khác supplementary groups như thế nào?
2. Nếu đặt `groups: [ops]` mà không bật `append: true`, điều gì có thể xảy ra với những nhóm khác?
3. `system: true` dùng để chỉ điều gì? Vì sao không nên giả định UID hệ thống giống nhau trên mọi distribution?
4. `password_lock: true` có chắc chắn chặn SSH public key không?
5. `authorized_key` nằm trong collection nào?
6. `remote_src` có ý nghĩa với module authorized_key không? Nguồn key thường được đọc ở đâu khi dùng lookup file?
7. Vì sao `exclusive: true` nguy hiểm khi chạy trong loop?
8. Khi muốn thu hồi một public key, cần cung cấp giá trị nào và dùng state nào?
9. Vì sao cần kiểm tra owner/mode của home, .ssh và authorized_keys?
10. Sau khi xóa key khỏi authorized_keys, các phiên SSH đang mở có tự bị kết thúc không?
11. Trước khi xóa tài khoản, cần rà soát dữ liệu, service và quyền nào?
12. Vì sao phải thử SSH từ client thật sau khi Ansible báo task authorized_key thành công?

**Tiêu chí hoàn thành:** Bạn có thể viết playbook tạo group, user và authorized key với quyền tối thiểu; giải thích tác động của append/exclusive; xác minh kết quả trên máy lab và xây dựng quy trình cấp/thu hồi key không làm mất đường quản trị ngoài dự kiến.

## Tài liệu tham khảo

- [Ansible — ansible.builtin.user](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/user_module.html)
- [Ansible — ansible.builtin.group](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/group_module.html)
- [Ansible — ansible.posix.authorized_key](https://docs.ansible.com/projects/ansible/latest/collections/ansible/posix/authorized_key_module.html)
- [Ansible — Installing collections](https://docs.ansible.com/projects/ansible/latest/collections_guide/collections_installing.html)
- [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)
- [OpenSSH — sshd authorized_keys file format](https://man.openbsd.org/sshd)

