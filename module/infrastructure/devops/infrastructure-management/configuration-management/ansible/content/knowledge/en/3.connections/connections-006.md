# Thiết lập become, become_user và cơ chế nâng quyền

## Mục tiêu bài học

Sau khi học xong, bạn có thể:

- Giải thích cơ chế nâng quyền trong Ansible và phân biệt **tài khoản kết nối** với **tài khoản thực thi tác vụ**.
- Sử dụng đúng `become`, `become_user`, `become_method` ở cấp play, block, task và command line.
- Thiết lập quyền `sudo` phù hợp cho máy Linux, xác minh bằng lệnh chẩn đoán trước khi chạy playbook.
- Cấu hình tham số nâng quyền theo từng host/nhóm host trong inventory và hiểu thứ tự ưu tiên của keyword, CLI, biến.
- Xử lý mật khẩu nâng quyền bằng prompt hoặc Ansible Vault; nhận biết lỗi về `sudoers`, quyền truy cập và tệp tạm.
- Chọn cơ chế nâng quyền riêng cho Linux, Windows hoặc thiết bị mạng khi triển khai tự động hóa cấu hình trên nhiều máy.

Trong module **Ansible**, inventory cho biết máy nào cần quản lý, SSH hoặc một connection plugin tạo đường kết nối, còn **become** quyết định Ansible sẽ dùng quyền của ai để thực thi tác vụ. Đây là bước quan trọng khi tự động hóa quản lý package, service, tệp cấu hình, roles, collections và triển khai ứng dụng: thao tác cần quyền quản trị phải có quyền thích hợp, nhưng không phải mọi bước trong playbook đều cần chạy dưới quyền `root`.

## 1. Become giải quyết vấn đề gì?

Một tài khoản `deploy` thường được cho phép kết nối SSH vào managed node, nhưng không có quyền sửa các tệp thuộc `/etc` hoặc cài package. Hệ điều hành Linux có sẵn cơ chế `sudo`, `su` hoặc công cụ tương đương để chuyển ngữ cảnh quyền. Ansible sử dụng các công cụ này thông qua **become plugin**.

```text
Control node                              Managed node Linux
ansible-playbook
      |
      | Kết nối SSH bằng tài khoản deploy
      v
  SSH session -------------------------> deploy
                                            |
                                            | become: true
                                            | become_method: sudo
                                            | become_user: root
                                            v
                                      Chạy module với quyền root
                                            |
                                            v
                                       Trả kết quả về Ansible
```

Ansible **không cần đăng nhập SSH trực tiếp dưới quyền root** để có thể thực hiện tác vụ quản trị, miễn là tài khoản đã đăng nhập được hệ thống cho phép chuyển quyền. Bật `become` không tự tạo quyền mới: phía managed node vẫn thực thi chính sách `sudoers`, PAM và cơ chế xác thực của hệ điều hành.

Phân biệt ba danh tính quan trọng:

| Khái niệm | Cấu hình thường gặp | Vai trò |
| --- | --- | --- |
| Tài khoản kết nối | `ansible_user=deploy` trong inventory hoặc `remote_user: deploy` | Đăng nhập managed node qua SSH |
| Tài khoản sau nâng quyền | `become_user: root` hoặc `become_user: appsvc` | Danh tính thực thi module/task sau khi chuyển quyền |
| Tài khoản vận hành Ansible | Người chạy `ansible-playbook` trên control node | Điều khiển Ansible; không tự quyết định quyền trên máy đích |

Ví dụ: `ansible_user=deploy`, `become: true` và `become_user: root` có nghĩa là **SSH bằng `deploy`, rồi dùng cơ chế nâng quyền để chạy tác vụ với danh tính `root`**. Nếu `become_user: appsvc`, tác vụ chạy dưới quyền `appsvc`, với điều kiện tài khoản đó tồn tại và cơ chế chuyển quyền cho phép.

## 2. Các tham số become cần nhớ

| Tham số | Ý nghĩa | Mặc định/ghi chú |
| --- | --- | --- |
| `become: true` | Bật chuyển quyền cho phạm vi play, block hoặc task | Thông thường không bật nếu chưa cấu hình |
| `become: false` | Tắt chuyển quyền tại phạm vi keyword tương ứng | Có thể bị biến kết nối `ansible_become` có ưu tiên cao hơn ghi đè |
| `become_user: root` | Chọn người dùng đích | Mặc định là `root` trên các plugin phù hợp với Linux; **không tự bật become** |
| `become_method: sudo` | Chọn cơ chế chuyển quyền | `sudo` là phương thức mặc định phổ biến trên Linux |
| `become_flags` | Truyền cờ riêng cho công cụ nâng quyền | Chỉ dùng khi thật sự cần, tùy từng plugin |
| `ansible_become` | Biến kết nối bật/tắt nâng quyền theo host hoặc nhóm | Có thể ghi đè keyword `become` |
| `ansible_become_user` | Biến kết nối chọn danh tính đích | Có thể ghi đè keyword `become_user` |
| `ansible_become_method` | Biến kết nối chọn phương thức nâng quyền | Có thể ghi đè keyword `become_method` |
| `ansible_become_password` | Biến chứa mật khẩu nâng quyền khi phương thức yêu cầu | Không lưu mật khẩu dạng rõ trong Git hoặc inventory |

**Hai điểm dễ nhầm nhất:**

1. `become_user: root` **không có tác dụng nâng quyền nếu `become` chưa được bật**.
2. `--ask-become-pass` hoặc `-K` chỉ yêu cầu nhập mật khẩu cho cơ chế chuyển quyền; **không tự bật `become`**.

Với Linux, có thể lược bỏ `become_user: root` nếu đang sử dụng mặc định là root, nhưng viết rõ thường giúp người mới hiểu tác vụ được chạy dưới quyền nào.

## 3. Chuẩn bị quyền trên managed node Linux

Ví dụ một inventory phục vụ thực hành:

```ini
# inventory.ini
[web]
web01 ansible_host=192.0.2.10 ansible_user=deploy
web02 ansible_host=192.0.2.11 ansible_user=deploy
```

Các địa chỉ trên thuộc dải IP dành cho tài liệu. Thay bằng máy thử nghiệm mà bạn có quyền quản lý.

Trên managed node, cần bảo đảm:

- Tài khoản `deploy` đăng nhập được thông qua cơ chế kết nối đã chọn, chẳng hạn SSH với khóa công khai.
- Công cụ nâng quyền cần dùng (ví dụ `sudo`) có sẵn.
- Quy tắc `sudoers` cho phép `deploy` chạy module dưới quyền người dùng đích.
- Nếu chính sách yêu cầu mật khẩu, có phương thức cung cấp mật khẩu trong lúc Ansible chạy.
- Với tác vụ cần chuyển sang `appsvc`, người dùng `appsvc` phải tồn tại và `deploy` được phép chuyển sang người dùng này.

Có thể kiểm tra bằng SSH thủ công:

```bash
ssh deploy@192.0.2.10 'id -un'
ssh deploy@192.0.2.10 'command -v sudo'
ssh -t deploy@192.0.2.10 'sudo -l'
```

`sudo -l` cho biết chính sách `sudo` hiện áp dụng cho tài khoản. Tùy hệ thống, lệnh có thể yêu cầu mật khẩu. Nếu đang dùng khóa SSH nhưng `sudo` yêu cầu mật khẩu, Ansible vẫn có thể cần mật khẩu nâng quyền: **SSH authentication và sudo authentication là hai bước độc lập**.

Với trường hợp được cấp `NOPASSWD` một cách có chủ đích, có thể kiểm tra việc nâng quyền không tương tác:

```bash
ssh deploy@192.0.2.10 'sudo -n id -un'
```

Nếu kết quả là `root`, câu lệnh này được phép chuyển sang root mà không cần nhập mật khẩu; nếu không, hãy xem thông báo lỗi và chính sách `sudoers`. `sudo -n` cố tình không yêu cầu tương tác nên có thể thất bại khi sudo yêu cầu mật khẩu; điều đó **không tự chứng minh** người dùng không có quyền sudo.

**Lưu ý về sudoers:** Ansible thường thực thi một module từ đường dẫn tệp tạm thay đổi theo từng lần chạy. Chính sách sudo chỉ cho phép một vài binary cố định như `/bin/chmod` hoặc `/usr/bin/systemctl` có thể khiến module Ansible thất bại, dù chạy cùng lệnh thủ công bằng sudo thành công. Thiết kế quyền cho tài khoản automation cần xét đến cách Ansible thực thi module và được quản trị theo chính sách bảo mật của tổ chức; tránh mở `NOPASSWD: ALL` hàng loạt chỉ để bỏ qua vấn đề xác thực.

## 4. Thử nâng quyền từ command line

Trước tiên, kiểm tra tài khoản đang thực thi lệnh trên máy từ xa:

```bash
ansible -i inventory.ini web \
  -m ansible.builtin.command \
  -a 'id -un'
```

Khi chưa bật become và không có biến khác can thiệp, kết quả thường là `deploy`.

Sau đó chạy cùng phép kiểm tra nhưng bật chuyển quyền sang `root`:

```bash
ansible -i inventory.ini web \
  -m ansible.builtin.command \
  -a 'id -un' \
  --become \
  --become-user root \
  --ask-become-pass
```

Trong ví dụ này:

- `--become` (viết tắt `-b`) bật nâng quyền.
- `--become-user root` chọn người dùng đích, mặc định trên Linux là root.
- `--ask-become-pass` (viết tắt `-K`) hỏi mật khẩu nâng quyền nếu cần; với sudo không yêu cầu mật khẩu, có thể bỏ cờ này.

Để kiểm tra một tài khoản ứng dụng có sẵn:

```bash
ansible -i inventory.ini web \
  -m ansible.builtin.command \
  -a 'id -un' \
  -b --become-user appsvc -K
```

Kết quả mong đợi là `appsvc`, với điều kiện sudoers cho phép chuyển sang `appsvc`. Nếu SSH chưa kết nối được, cần xử lý kết nối trước khi xác minh quyền.

`-k`/`--ask-pass` (mật khẩu kết nối SSH) và `-K`/`--ask-become-pass` (mật khẩu nâng quyền) **không thay thế cho nhau**. Trên môi trường chỉ dùng SSH key, thường không cần `-k`.

## 5. Dùng become ở task, block và play

### 5.1. Bật đúng tác vụ cần quyền cao

Ví dụ playbook có thể chạy để phân biệt quyền trước và sau `sudo`:

```yaml
---
- name: Quan sat quyen thuc thi tren managed node
  hosts: web
  gather_facts: false

  tasks:
    - name: Xac nhan tai khoan SSH
      ansible.builtin.command: id -un
      register: login_identity
      changed_when: false

    - name: Xac nhan tai khoan sau sudo
      ansible.builtin.command: id -un
      become: true
      become_user: root
      register: root_identity
      changed_when: false

    - name: In hai danh tinh quan sat duoc
      ansible.builtin.debug:
        msg:
          - "SSH user: {{ login_identity.stdout }}"
          - "Become user: {{ root_identity.stdout }}"
```

Chạy:

```bash
ansible-playbook -i inventory.ini check-become.yml -K
```

Với quyền được cấu hình đúng, phép kiểm tra đầu thường trả `deploy` và phép kiểm tra thứ hai trả `root`. `changed_when: false` được dùng vì `id -un` chỉ đọc thông tin, không làm thay đổi hệ thống.

Trong playbook cấu hình thực tế, chỉ bật `become: true` cho các task quản lý package, service hoặc tệp hệ thống khi chúng cần quyền cao. Ví dụ:

```yaml
- name: Dam bao thu muc cau hinh mau ton tai
  ansible.builtin.file:
    path: /etc/ansible-learning-example
    state: directory
    owner: root
    group: root
    mode: "0755"
  become: true
```

Tác vụ này minh họa module idempotent: chạy nhiều lần vẫn hướng hệ thống về cùng một trạng thái. Nó tạo thư mục trên máy đích khi được chạy thật; chỉ dùng trên máy thử nghiệm có quyền quản lý.

### 5.2. Bật cho cả play và tắt ở task

Khi hầu hết tác vụ trong play cần quyền quản trị, có thể khai báo `become: true` tại play:

```yaml
---
- name: Quan ly may Linux
  hosts: web
  become: true
  gather_facts: false

  tasks:
    - name: Tac vu mac dinh chay voi quyen root
      ansible.builtin.command: id -un
      changed_when: false

    - name: Tac vu nay chay voi quyen SSH user
      ansible.builtin.command: id -un
      become: false
      changed_when: false
```

Trong trường hợp **chỉ dùng keyword** để điều khiển become, task `become: false` ghi đè giá trị ở cấp play. Tuy nhiên, nếu inventory hoặc `group_vars` đã đặt biến `ansible_become: true`, biến đó có ưu tiên cao hơn keyword và tác vụ có thể vẫn bị nâng quyền. Quy tắc này được phân tích ở mục 7.

Một lưu ý khi dùng `gather_facts: true`: bước thu thập facts diễn ra đầu play, trước các task. Nếu play bật become và sudo có vấn đề, lỗi có thể xuất hiện ngay lúc gathering facts. Dùng `gather_facts: false` trong playbook chẩn đoán để nhìn rõ từng bước.

### 5.3. Bật cho một nhóm task với block

```yaml
- name: Nhom thao tac can quyen root
  become: true
  become_user: root
  block:
    - name: Xac minh danh tinh trong block
      ansible.builtin.command: id -un
      changed_when: false

    - name: Xac minh danh tinh lan hai
      ansible.builtin.command: id -un
      changed_when: false
```

Các task bên trong block kế thừa keyword `become`, trừ khi có cấu hình ưu tiên cao hơn hoặc ghi đè ở task. Cách này giảm lặp lại khi tổ chức nhiều task cấu hình liên tiếp, kể cả những tác vụ được gọi từ role.

### 5.4. Chạy với quyền tài khoản ứng dụng

Nhiều hệ thống không muốn chạy thao tác của ứng dụng như root. Khi tài khoản `appsvc` đã tồn tại:

```yaml
- name: Kiem tra tac vu duoi danh tinh appsvc
  ansible.builtin.command: id -un
  become: true
  become_user: appsvc
  register: service_identity
  changed_when: false

- name: Hien thi tai khoan thuc thi
  ansible.builtin.debug:
    var: service_identity.stdout
```

`become_user` **không đồng nghĩa với nâng lên root**. Nó chỉ chọn tài khoản đích của cơ chế chuyển quyền, có thể là tài khoản có đặc quyền thấp hơn. Nếu chuyển từ một người dùng không đặc quyền sang một người dùng không đặc quyền khác, Ansible còn phải xử lý quyền đọc module tạm; xem mục 9.

## 6. Thiết lập theo inventory, group_vars và ansible.cfg

Việc cấu hình nhiều host sẽ thuận tiện hơn nếu tránh lặp tham số trong từng playbook. Ví dụ, toàn bộ nhóm `web` có quyền sudo:

```yaml
# group_vars/web.yml
ansible_become: true
ansible_become_method: sudo
```

Hai biến trên áp dụng cho các host thuộc nhóm `web` khi Ansible tải `group_vars`. Nếu mỗi host có yêu cầu khác nhau, cấu hình trong `host_vars` tương ứng:

```yaml
# host_vars/web02.yml
ansible_become_user: root
```

Đặt `ansible_become_user: root` tại host này sẽ **ưu tiên hơn** keyword `become_user: appsvc` ở task đối với host đó. Vì vậy, khi playbook cần linh hoạt chuyển sang nhiều tài khoản ứng dụng, nên cân nhắc **không ghim `ansible_become_user` ở host/group**, hoặc chủ động cấu hình biến ở phạm vi có ưu tiên phù hợp.

Một cách khác là đặt mặc định trong `ansible.cfg` của dự án:

```ini
[privilege_escalation]
become = False
become_method = sudo
become_user = root
become_ask_pass = False
```

Đây là ví dụ **cấu hình mặc định**, không yêu cầu người học phải bật `become` trên tất cả host. Kiểm tra tệp cấu hình Ansible thực sự đang đọc bằng `ansible --version`; Ansible không nhất thiết dùng `ansible.cfg` nằm cạnh playbook nếu có biến môi trường hoặc tệp cấu hình khác được ưu tiên.

Phân biệt nơi khai báo:

| Nơi cấu hình | Ví dụ | Phạm vi sử dụng |
| --- | --- | --- |
| `ansible.cfg` | `become_method = sudo` | Mặc định cho môi trường chạy Ansible |
| Inventory, `group_vars`, `host_vars` | `ansible_become: true` | Host hoặc nhóm host |
| Play | `become: true` | Các task của play, nếu không bị ghi đè |
| Block | `become_user: root` | Các task trong block |
| Task | `become: true` | Tác vụ cụ thể |
| CLI | `-b`, `--become-user`, `-K` | Lần thực thi hiện tại, theo quy tắc ưu tiên |

## 7. Thứ tự ưu tiên: vì sao khai báo ở task vẫn không có tác dụng?

Ansible có thứ tự ưu tiên giữa **các nhóm nguồn cấu hình**. Với các thiết lập privilege escalation thông thường, nhìn từ thấp lên cao:

1. Cấu hình `ansible.cfg` (và thiết lập môi trường thuộc nhóm cấu hình).
2. Tùy chọn CLI như `-b` và `--become-user`.
3. Keyword trong playbook, với task cụ thể ưu tiên hơn block và play.
4. Biến Ansible như `ansible_become`, `ansible_become_user` trong inventory, `group_vars`, `host_vars` và `vars`; thứ tự chi tiết giữa các biến tuân theo quy tắc variable precedence.

Ví dụ trong inventory:

```ini
[web]
web01 ansible_host=192.0.2.10 ansible_user=deploy ansible_become_user=root
```

Nhưng task lại khai báo:

```yaml
- name: Muon chay voi appsvc
  ansible.builtin.command: id -un
  become: true
  become_user: appsvc
  changed_when: false
```

Vì `ansible_become_user` là **biến kết nối**, nó có thể ghi đè keyword `become_user: appsvc`. Kết quả trên `web01` có thể vẫn là `root`. Khi phân tích lỗi, hãy tìm đồng thời cả hai kiểu tên: `become_user` và `ansible_become_user`.

Tương tự, nếu `ansible_become: false` được đặt trong inventory, chạy với `-b` hoặc đặt `become: true` trong task vẫn có thể không bật được quyền. Cách khắc phục là thống nhất nguồn cấu hình và phạm vi biến, không nên liên tục thêm cờ CLI mà chưa biết biến nào đang ghi đè.

**Trường hợp cần ghi đè một biến ở dòng lệnh:** `-e`/`--extra-vars` tạo biến có độ ưu tiên rất cao. Chỉ dùng khi có chủ đích, chẳng hạn thử `-e ansible_become=true`; không truyền mật khẩu dạng rõ qua `-e` vì dễ rò rỉ trong lịch sử lệnh và danh sách tiến trình.

Tham khảo: [Ansible — Controlling how Ansible behaves: precedence rules](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html).

## 8. Mật khẩu nâng quyền và Ansible Vault

### 8.1. Dùng prompt khi thao tác thủ công

Với sudo yêu cầu mật khẩu, dùng:

```bash
ansible-playbook -i inventory.ini manage.yml --ask-become-pass
```

Ansible sẽ hỏi mật khẩu nâng quyền khi bắt đầu. Tùy chọn này cung cấp **một mật khẩu cho lần chạy**, do đó có thể không phù hợp nếu các managed node dùng mật khẩu khác nhau. Nó không tự bật become: playbook hoặc biến/cờ khác vẫn phải yêu cầu chuyển quyền.

Nếu SSH cũng yêu cầu mật khẩu:

```bash
ansible-playbook -i inventory.ini manage.yml \
  --ask-pass \
  --ask-become-pass
```

Đây là hai lời nhắc tách biệt. Không phải mọi tổ hợp connection plugin và become plugin đều xác thực cùng cách; khi chuyển từ Linux SSH sang Windows hay network device, phải đọc tài liệu của plugin tương ứng.

### 8.2. Dùng biến đã mã hóa cho môi trường tự động

Trong các lượt chạy CI/CD hoặc nhiều host, có thể lưu mật khẩu qua Ansible Vault. Ví dụ cấu hình tham chiếu:

```yaml
# group_vars/web/vars.yml
ansible_become: true
ansible_become_method: sudo
ansible_become_password: "{{ vault_become_password }}"
```

Biến `vault_become_password` phải được định nghĩa trong tệp **đã mã hóa bằng Ansible Vault** (chẳng hạn `group_vars/web/vault.yml`). Có thể dùng:

```bash
ansible-vault encrypt_string --ask-vault-pass \
  --stdin-name vault_become_password
```

Lệnh hỏi mật khẩu Vault và nhận giá trị bí mật cần mã hóa qua standard input; đặt phần YAML mã hóa được sinh ra vào vị trí biến phù hợp. Khi chạy playbook, cung cấp mật khẩu hoặc nguồn khóa Vault đã được bảo vệ:

```bash
ansible-playbook -i inventory.ini manage.yml --ask-vault-pass
```

**Không** đưa mật khẩu sudo dạng rõ vào inventory, ví dụ `ansible_become_password: "mat-khau-that"`, cũng không đẩy khóa giải mã Vault cùng kho mã nguồn. Hạn chế in biến bí mật bằng `debug`; dùng `no_log: true` cho những task có thể lộ dữ liệu nhạy cảm. Vault giúp bảo vệ bí mật **khi lưu trữ**, nhưng cần tiếp tục kiểm soát quyền đọc, log và môi trường thực thi.

Có thể tích hợp Vault với hệ thống quản lý bí mật phù hợp để tránh nhập mật khẩu thủ công ở pipeline. Việc có sử dụng `NOPASSWD` hay không là quyết định thiết kế quyền trên managed node, cần cân nhắc chính sách và khả năng kiểm soát truy cập của tổ chức.

## 9. Các phương thức nâng quyền và giới hạn cần biết

### 9.1. Sudo, su, doas và các plugin khác

`sudo` thường là lựa chọn đầu tiên trên Linux. Với môi trường dùng `su`, cần khai báo riêng:

```yaml
- name: Kiem tra quyen bang su
  ansible.builtin.command: id -un
  become: true
  become_method: su
  become_user: root
  changed_when: false
```

Khác với sudo, `su` thường dùng cơ chế xác thực của tài khoản đích và có thể cần một mật khẩu khác. Ansible còn hỗ trợ các become plugin khác như `doas`, `pfexec`, `runas`, `machinectl`; lựa chọn phụ thuộc hệ điều hành và connection plugin đang dùng.

Các giới hạn đáng nhớ:

- **Chỉ một phương thức nâng quyền cho một host tại một thời điểm; không xâu chuỗi thành `sudo su` trong cấu hình become.**
- Không phải connection plugin nào cũng hỗ trợ mọi phương thức nâng quyền.
- Một số quy tắc sudoers giới hạn một vài binary cố định không tương thích với cách Ansible thực thi module tạm.
- Chuyển quyền không nhất thiết tạo một phiên đăng nhập systemd/PAM hoàn chỉnh, do đó các tác vụ `systemctl --user` có thể thiếu `XDG_RUNTIME_DIR`. Nếu bài toán yêu cầu session systemd mới, có thể nghiên cứu plugin `machinectl` trong tài liệu chính thức.

### 9.2. Chuyển giữa hai tài khoản không đặc quyền

Giả sử SSH bằng `deploy` và `become_user: appsvc`, cả hai đều không phải root. Ansible cần chuyển module qua máy đích và bảo đảm `appsvc` đọc được module được tạo bởi `deploy`. Điều này có thể phát sinh lỗi quyền tệp tạm, dù sudo chuyển người dùng thành công.

Các hướng giải quyết tùy môi trường:

- Cài gói cung cấp `setfacl` (thường là `acl`) để hỗ trợ quyền POSIX ACL trên máy đích.
- Cân nhắc `pipelining` cho những module Python phù hợp: Ansible truyền module qua stdin thay vì ghi module vào tệp tạm. Cách này không áp dụng cho mọi module, nhất là những trường hợp cần truyền tệp như `copy`/`template`.
- Nếu không cần chuyển giữa hai tài khoản thường, có thể tổ chức lại bước thực thi dưới quyền phù hợp để tránh tình huống này.
- **Không bật giải pháp tệp tạm world-readable để chữa lỗi một cách tùy tiện**, vì có thể khiến nội dung module hoặc tham số lộ cho các tài khoản khác trên máy.

### 9.3. Windows và thiết bị mạng khác với Linux

Trên **Windows**, cơ chế thường dùng là `become_method: runas`; cần xác định `become_user`, quyền tài khoản kết nối, UAC và Windows token. Không thể áp dụng nguyên xi cấu hình `sudo` của Linux. Với Windows WinRM, tài khoản kết nối thường đã phải có quyền quản trị để `runas` hoạt động theo mô hình Ansible.

Trên **thiết bị mạng**, `become_method: enable` có thể đưa phiên CLI vào chế độ privileged EXEC/enable, kết hợp với connection plugin phù hợp như `ansible.netcommon.network_cli`. Quyền enable là cơ chế riêng của thiết bị mạng, không phải chạy lệnh `sudo` trên Linux. Trước khi áp dụng, đọc tài liệu collection theo hãng và phiên bản thiết bị.

## 10. Chẩn đoán lỗi become thường gặp

| Triệu chứng | Nguyên nhân có khả năng | Hướng kiểm tra |
| --- | --- | --- |
| `UNREACHABLE` trước khi vào task | Lỗi SSH/WinRM hoặc connection plugin | Kiểm tra IP/DNS, khóa, tài khoản và kết nối; chưa kết luận sudo hỏng |
| `Missing sudo password`, `sudo: a password is required` | Chính sách sudo yêu cầu mật khẩu nhưng Ansible chưa được cung cấp | Thử `-K` hoặc cấu hình `ansible_become_password` đã mã hóa |
| `Incorrect sudo password` | Mật khẩu được gửi không đúng hoặc không đúng loại | Phân biệt mật khẩu SSH và mật khẩu become; kiểm tra tài khoản và Vault |
| `user is not in the sudoers file` hoặc `not allowed to execute` | Tài khoản kết nối chưa được cấp quyền cần thiết | Kiểm tra `sudo -l`, chính sách sudoers và người dùng đích |
| `sudo: command not found` | Managed node thiếu công cụ sudo hoặc đường dẫn không phù hợp | Xác định công cụ nâng quyền đang cài; chỉnh `become_method` |
| `unknown user appsvc` hoặc `user appsvc does not exist` | Người dùng đích chưa tồn tại | Kiểm tra tài khoản trên host; tạo bằng bước quản trị phù hợp nếu cần |
| `Failed to set permissions on the temporary files...` | Chuyển giữa hai tài khoản không đặc quyền, quyền đọc module tạm không đáp ứng | Kiểm tra ACL/`setfacl`, pipelining và cấu hình temp dir |
| `Timeout waiting for privilege escalation prompt` hoặc lỗi TTY | Prompt nâng quyền, sudoers hoặc môi trường terminal không đáp ứng | Kiểm tra `sudo -l`, mật khẩu, yêu cầu TTY; thử kiểm tra trực tiếp trên host |
| `systemctl --user` báo lỗi bus hoặc `XDG_RUNTIME_DIR` | Become không tạo session systemd/PAM đúng như phiên đăng nhập tương tác | Kiểm tra ngữ cảnh session, tài liệu `machinectl` hoặc tổ chức lại cách chạy service user |

Quy trình gỡ lỗi nên đi từ kết nối đến quyền:

1. Xác minh SSH/connection hoạt động bằng tác vụ không dùng become, trừ khi biến inventory đã bật become.
2. Chạy `id -un` không nâng quyền, ghi nhận tài khoản kết nối thực tế.
3. Kiểm tra `sudo -l` trên managed node dưới tài khoản đó.
4. Chạy `id -un` với `-b`, `--become-user` và `-K` khi cần.
5. Nếu vẫn lỗi, xem biến `ansible_become*`, phương thức được chọn và output chi tiết của `ansible-playbook -vvv`; tránh xuất log có chứa bí mật.

Khi dùng `--check` hoặc `--diff` để xem trước thay đổi cấu hình, Ansible vẫn có thể cần quyền truy cập để đọc trạng thái hệ thống. **Check mode không bỏ qua yêu cầu sudo**. Với tài liệu có nội dung nhạy cảm, cân nhắc rủi ro lộ dữ liệu khi dùng `--diff`.

## 11. Bài thực hành: tách quyền đăng nhập và quyền quản trị

**Bối cảnh:** Nhóm `web` có hai máy Linux, SSH bằng `deploy` và được phép sử dụng sudo. Bạn cần chứng minh rằng playbook đọc trạng thái bằng `deploy` nhưng thực hiện công việc quản trị với quyền `root`.

Sử dụng inventory mục 3 và playbook mục 5.1 để thực hiện:

1. Chạy không bật become toàn cục, xác minh tài khoản kết nối bằng `id -un`.
2. Chạy task `become: true` và ghi nhận danh tính thực thi.
3. Thử thay `become_user: root` bằng một tài khoản dịch vụ có sẵn mà sudoers cho phép chuyển sang, rồi so sánh kết quả.
4. Tại một môi trường thử riêng, đặt `ansible_become_user: root` trong inventory và quan sát vì sao keyword `become_user: appsvc` có thể bị ghi đè; bỏ xung đột và thử lại.
5. Cuối cùng, dùng `--check --diff` trên một tác vụ cấu hình idempotent phù hợp với máy thử nghiệm; xác minh quyền cần thiết trước khi chạy thật.

Ghi nhận kết quả vào bảng:

| Trường hợp | `ansible_user` | `become` | `become_user` | Dự kiến từ `id -un` |
| --- | --- | --- | --- | --- |
| Không chuyển quyền | `deploy` | `false` | Không áp dụng | `deploy` |
| Nâng quyền quản trị | `deploy` | `true` | `root` | `root` |
| Chuyển sang service user | `deploy` | `true` | `appsvc` | `appsvc`, nếu được phép |

Bài thực hành đạt yêu cầu khi bạn phân biệt được **ai đăng nhập**, **ai thực thi module**, **cơ chế nào cho phép chuyển danh tính**, và **nguồn cấu hình nào thực sự có hiệu lực**. Đây là nền tảng để sau này tổ chức playbook, roles, collections, Vault và quy trình kiểm tra thay đổi trước khi vận hành nhiều máy nhất quán.

## Câu hỏi tự kiểm tra

1. Tại sao khai báo `become_user: root` mà thiếu `become: true` thường không nâng quyền?
2. Điều gì khác nhau giữa `ansible_user` và `ansible_become_user`?
3. Tại sao `--ask-become-pass` không tương đương với `--ask-pass`?
4. Khi inventory đặt `ansible_become_user: root` nhưng task đặt `become_user: appsvc`, cấu hình nào có thể được áp dụng? Vì sao?
5. Khi có lỗi quyền tệp tạm lúc chuyển từ `deploy` sang `appsvc`, bạn sẽ kiểm tra thành phần nào trước?
6. Vì sao không thể sử dụng nguyên xi `become_method: sudo` cho máy Windows và thiết bị mạng?

## Tài liệu tham khảo

- [Ansible — Understanding privilege escalation: become](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_privilege_escalation.html)
- [Ansible — Controlling how Ansible behaves: precedence rules](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html)
- [Ansible — Become plugins](https://docs.ansible.com/projects/ansible/latest/plugins/become.html)
- [Ansible — Encrypting content with Ansible Vault](https://docs.ansible.com/projects/ansible/latest/vault_guide/vault_encrypting_content.html)
- [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)

