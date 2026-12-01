# Tách tài khoản kết nối khỏi tài khoản thực thi tác vụ trong Ansible

Trong tự động hóa cấu hình hạ tầng bằng Ansible, **tài khoản đăng nhập vào máy được quản lý** và **tài khoản thực thi từng tác vụ** có thể là hai danh tính khác nhau. Chẳng hạn, Ansible đăng nhập SSH bằng tài khoản `deploy` nhưng chỉ sử dụng quyền `root` khi cần cài gói hệ thống, quản lý dịch vụ hoặc chỉnh file cấu hình thuộc hệ thống.

Việc tách hai tài khoản giúp kiểm soát cách truy cập máy chủ, giảm thói quen đăng nhập trực tiếp bằng `root`, xác định rõ khi nào cần nâng quyền và hỗ trợ kiểm tra hoạt động tự động hóa. Cơ chế thực hiện trong Ansible thường là **`remote_user`/`ansible_user`** cho bước kết nối và **`become`/`become_user`** cho bước đổi danh tính khi chạy tác vụ.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt tài khoản SSH với danh tính thực thi module trên máy đích.
- Cấu hình `ansible_user`, `remote_user`, `become`, `become_user` và `become_method` đúng mục đích.
- Chọn nâng quyền ở cấp play hoặc từng tác vụ, tránh cấp quyền cao hơn phạm vi cần thiết.
- Sử dụng SSH key, mật khẩu nâng quyền và Ansible Vault theo tình huống.
- Kiểm tra danh tính thực tế, hiểu thứ tự ưu tiên và chẩn đoán lỗi quyền truy cập.

## 1. Hai giai đoạn: kết nối trước, thực thi sau

Xét một máy Linux `web01` cần quản lý. Trước tiên, máy điều khiển (control node) mở kết nối SSH với `web01` bằng tài khoản `deploy`. Khi phải chỉnh file `/etc` hoặc quản lý gói, Ansible có thể dùng `sudo` để chạy module với danh tính `root`. Các tác vụ không cần quyền quản trị vẫn có thể chạy bằng `deploy`.

```text
Máy điều khiển Ansible
         |
         | SSH: đăng nhập dưới tên deploy
         v
web01: phiên kết nối của deploy
         |
         +--> Tác vụ thường: chạy dưới tên deploy
         |
         +--> become: true, become_user: root
                         |
                         v
                  sudo -> tác vụ chạy dưới tên root
```

**`become` không tạo ra một lần đăng nhập SSH mới bằng `root`.** Nó yêu cầu cơ chế nâng/đổi quyền trên máy đích sau khi đã thiết lập kết nối. Trên Linux, phương thức mặc định phổ biến là `sudo`; các hệ thống khác có thể dùng plugin khác như `su` hoặc `doas`.

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Tài khoản kết nối (*connection user*) | Danh tính được SSH hoặc plugin kết nối dùng để vào máy đích. | `deploy` |
| Tài khoản thực thi (*effective user*) | Danh tính mà tiến trình tác vụ/module thực tế chạy dưới quyền của nó. | `deploy` hoặc `root` |
| `remote_user` | Từ khóa trong playbook để chọn tài khoản kết nối. | `remote_user: deploy` |
| `ansible_user` | Biến kết nối thường đặt trong inventory/group vars/host vars. | `ansible_user: deploy` |
| `become` | Bật hoặc tắt nâng/đổi quyền cho tác vụ. | `become: true` |
| `become_user` | Tài khoản đích sau khi đổi quyền, thường mặc định là `root` trên POSIX. | `become_user: root` |
| `become_method` | Plugin thực hiện đổi quyền. | `become_method: sudo` |

Hai điểm cần nhớ:

1. **`become_user: root` không tự bật `become`.** Muốn đổi quyền, phải kích hoạt `become: true` (hoặc `ansible_become: true`).
2. **`become: true` không quyết định tài khoản SSH.** Nếu không khai báo `remote_user` hoặc `ansible_user`, tài khoản kết nối được xác định theo các thiết lập kết nối còn lại của môi trường.

## 2. Chọn tài khoản kết nối

Trong inventory, có thể xác định riêng tài khoản cho từng máy hoặc nhóm máy. Ví dụ dưới đây giả định Linux, kết nối SSH và tài khoản `deploy` đã được tạo trên máy đích.

```ini
# inventory/hosts.ini
[web]
web01 ansible_host=192.0.2.10 ansible_user=deploy
web02 ansible_host=192.0.2.11 ansible_user=deploy

[web:vars]
ansible_ssh_private_key_file=~/.ssh/ansible_deploy
```

Các IP thuộc dải tài liệu `192.0.2.0/24`; hãy thay bằng địa chỉ máy thử nghiệm thật. Private key `~/.ssh/ansible_deploy` nằm trên máy điều khiển và phải được bảo vệ bằng quyền truy cập phù hợp. Public key tương ứng cần được cấu hình cho người dùng `deploy` trên các máy đích.

Nếu muốn đặt tài khoản ở cấp play, có thể viết:

```yaml
- name: Chay cong viec bang tai khoan ket noi
  hosts: web
  remote_user: deploy
  gather_facts: false
  tasks:
    - name: Xac nhan tai khoan dang chay tac vu
      ansible.builtin.command: id -un
      register: current_user
      changed_when: false

    - name: In tai khoan
      ansible.builtin.debug:
        var: current_user.stdout
```

Trong ví dụ này, chưa bật `become`, nên lệnh `id -un` trên máy Linux dự kiến trả về `deploy`.

Có thể chọn tài khoản kết nối trên dòng lệnh:

```bash
ansible -i inventory/hosts.ini web -m ansible.builtin.ping -u deploy
```

Cờ `-u` (hoặc `--user`) là tùy chọn tài khoản kết nối. Tuy nhiên, `ansible_user` là **biến Ansible** và có thể có mức ưu tiên cao hơn `-u`. Khi điều tra kết nối khác mong đợi, phải xem biến trong inventory và playbook, không chỉ xem tham số dòng lệnh.

**Lưu ý:** Module `ansible.builtin.ping` kiểm tra việc Ansible có thể kết nối và thực thi module Python trên máy đích; nó không phải lệnh ICMP `ping`.

## 3. Chọn tài khoản thực thi bằng `become`

### 3.1. Chỉ nâng quyền ở tác vụ cần thiết

Đây là cách dễ kiểm soát nhất khi phần lớn tác vụ chạy được bằng tài khoản kết nối:

```yaml
# playbooks/accounts-demo.yml
- name: Tach danh tinh dang nhap va thuc thi
  hosts: web
  gather_facts: false
  tasks:
    - name: Xac nhan nguoi dung khi khong nang quyen
      ansible.builtin.command: id -un
      become: false
      register: login_identity
      changed_when: false

    - name: Xac nhan nguoi dung sau khi nang quyen
      ansible.builtin.command: id -un
      become: true
      become_method: sudo
      become_user: root
      register: elevated_identity
      changed_when: false

    - name: So sanh hai danh tinh
      ansible.builtin.debug:
        msg: "Ket noi={{ login_identity.stdout }}, thuc thi nang quyen={{ elevated_identity.stdout }}"
```

Với SSH đăng nhập thành công bằng `deploy` và `sudo` được cấu hình cho phép, kết quả mong đợi:

```text
Ket noi=deploy, thuc thi nang quyen=root
```

`changed_when: false` đánh dấu các tác vụ `id -un` là chỉ đọc. Tác vụ `debug` hiển thị biến đã thu thập; việc in thông báo tại máy điều khiển không phải bằng chứng rằng `debug` đã chạy trực tiếp trên máy đích.

Khi triển khai thực tế, chỉ cần áp dụng `become: true` cho tác vụ thực sự đòi hỏi quyền cao:

```yaml
- name: Dam bao nginx duoc cai dat
  ansible.builtin.package:
    name: nginx
    state: present
  become: true
  become_user: root
```

Module `package` cần môi trường có trình quản lý gói phù hợp; ví dụ này minh họa phạm vi nâng quyền và có thể thay đổi máy đích nếu chạy thật.

### 3.2. Nâng quyền ở cấp play

Khi đa số tác vụ đều cần một danh tính khác, có thể bật `become` cho toàn bộ play rồi tắt ở các tác vụ riêng:

```yaml
- name: Quan ly dich vu he thong
  hosts: web
  become: true
  become_user: root
  tasks:
    - name: Dam bao nginx dang chay
      ansible.builtin.service:
        name: nginx
        state: started

    - name: Xem danh tinh SSH khong nang quyen
      ansible.builtin.command: id -un
      become: false
      changed_when: false
```

Từ khóa `become` ở cấp task ghi đè từ khóa cùng loại ở cấp play. **Ngoại lệ quan trọng:** nếu inventory hoặc `vars` định nghĩa `ansible_become: true`, biến này có thể ghi đè cả `become: false` trong task do cơ chế ưu tiên biến của Ansible. Vì vậy, khi cần tách rõ từng tác vụ có và không có nâng quyền, nên tránh đặt `ansible_become: true` bao trùm cả nhóm mà không có chủ đích.

### 3.3. Chạy dưới tài khoản dịch vụ, không nhất thiết là root

`become_user` có thể là tài khoản dịch vụ như `appsvc` nếu cơ chế nâng quyền cho phép:

```yaml
- name: Doc thu muc cua ung dung bang appsvc
  ansible.builtin.command: id -un
  become: true
  become_method: sudo
  become_user: appsvc
  register: app_identity
  changed_when: false
```

Điều kiện là tài khoản SSH có quyền đổi sang `appsvc`. Khi cả tài khoản kết nối và `become_user` đều không phải `root`, Ansible có thể cần ACL để tài khoản đích đọc tệp module tạm thời; lỗi “Failed to set permissions on the temporary files” thường liên quan đến tình huống này. Kiểm tra hỗ trợ `setfacl`/ACL của hệ thống, hạn chế giải pháp làm tệp tạm có thể đọc công khai vì nguy cơ lộ dữ liệu.

## 4. Ba nơi thường đặt cấu hình

Bạn có thể chọn một cách cấu hình thống nhất hoặc phối hợp theo nhu cầu. Các tên thuộc hai nhóm **từ khóa playbook** và **biến kết nối** không có mức ưu tiên giống nhau.

| Nơi khai báo | Tài khoản kết nối | Bật nâng quyền | Tài khoản thực thi đích |
| --- | --- | --- | --- |
| Play/task YAML (từ khóa) | `remote_user: deploy` | `become: true` | `become_user: root` |
| Inventory / host vars / group vars (biến) | `ansible_user: deploy` | `ansible_become: true` | `ansible_become_user: root` |
| Dòng lệnh `ansible-playbook` | `-u deploy` | `-b` hoặc `--become` | `--become-user root` |

Ví dụ khi muốn đặt nâng quyền theo từng máy trong inventory:

```ini
[web]
web01 ansible_host=192.0.2.10 ansible_user=deploy ansible_become=true ansible_become_user=root
```

Khi dùng `ansible_become=true`, các tác vụ trên host này sẽ nhận giá trị bật nâng quyền từ biến, kể cả khi một số task có từ khóa `become: false` với ưu tiên thấp hơn. Cách cấu hình này phù hợp khi **toàn bộ** thao tác có cùng chính sách quyền; cách bật theo từng task phù hợp hơn nếu cần phân tách thao tác thường và thao tác đặc quyền.

Thứ tự ưu tiên *theo nhóm nguồn cấu hình*, từ thấp đến cao, là:

```text
ansible.cfg / môi trường
        <
tham số dòng lệnh (ví dụ -u, -b)
        <
từ khóa playbook (remote_user, become, become_user)
        <
biến Ansible (ansible_user, ansible_become, ansible_become_user)
```

Giữa các biến còn có thứ tự ưu tiên riêng (biến nhóm, host, play, task, `-e`...). **Không giả định `-u` hoặc `-b` luôn thắng inventory.** Chẳng hạn, `-u admin` có thể không thay được `ansible_user=deploy` đã gán trong host vars. Nếu cần giải quyết một giá trị bị ghi đè, kiểm tra nguồn khai báo và phạm vi biến trước.

## 5. Xác thực SSH khác xác thực nâng quyền

| Thành phần | Dùng ở đâu? | Cách khai báo thường gặp |
| --- | --- | --- |
| SSH private key | Máy điều khiển xác thực tài khoản kết nối. | `ansible_ssh_private_key_file` hoặc `--private-key` |
| SSH password | Xác thực khi kết nối nếu máy không dùng SSH key. | `--ask-pass` (`-k`) hoặc biến `ansible_password` |
| Become password | Xác thực cho `sudo`/`su`/plugin nâng quyền nếu cần. | `--ask-become-pass` (`-K`) hoặc `ansible_become_password` |

Ví dụ chạy playbook với kết nối SSH key và yêu cầu nhập mật khẩu `sudo`:

```bash
ansible-playbook -i inventory/hosts.ini playbooks/accounts-demo.yml --ask-become-pass
```

Với `sudo`, mật khẩu được hỏi thông thường là mật khẩu của **tài khoản đang yêu cầu sudo** (ví dụ `deploy`), tùy chính sách sudo/PAM. `become_user: root` **không đồng nghĩa** với việc nhập mật khẩu đăng nhập của `root`.

Ngoài ra:

- `-K` chỉ yêu cầu nhập mật khẩu nâng quyền; **nó không tự bật `become`**.
- `-b` bật nâng quyền; **nó không tự cung cấp mật khẩu**.
- `-k` là mật khẩu kết nối SSH, khác mục đích với `-K`.
- Cờ `-K` nhập **một mật khẩu cho lần gọi lệnh**, có thể không phù hợp nếu nhiều máy cần mật khẩu sudo khác nhau.

Trong môi trường không tương tác như CI/CD, nếu cần dùng `ansible_become_password`, không ghi trực tiếp mật khẩu trong inventory hoặc commit lên Git. Có thể quản lý biến bí mật qua Ansible Vault hoặc hệ thống cấp phát bí mật của tổ chức và chỉ giải mã trong phạm vi công việc được ủy quyền.

Ví dụ tham chiếu biến đã được lưu trong một tệp Vault được quản lý riêng:

```yaml
# group_vars/web.yml
ansible_user: deploy
ansible_become_user: root
ansible_become_password: "{{ vault_web_become_password }}"
```

`vault_web_become_password` phải được cung cấp an toàn từ tệp Vault hoặc nguồn bí mật được phép sử dụng. Đoạn trên chỉ minh họa **tham chiếu** biến, không chứa mật khẩu. Tránh bật `debug` hoặc `-vvv` rồi chia sẻ log khi đang xử lý dữ liệu đăng nhập nhạy cảm.

## 6. Vận hành an toàn với quyền cần thiết

Tách tài khoản đem lại giá trị rõ nhất khi chính sách SSH, `sudo` và cách viết playbook cùng hỗ trợ:

1. **Sử dụng tài khoản kết nối riêng cho tự động hóa.** Quản lý SSH key theo nhóm công việc, phân quyền thư mục `~/.ssh` và luân chuyển hoặc thu hồi khóa khi cần.
2. **Quản lý quyền đổi danh tính trên máy đích.** Tài khoản `deploy` phải được phép `sudo` (hoặc phương thức được chọn) sang người dùng đích; Ansible không thể tự cấp đặc quyền chỉ bằng `become: true`.
3. **Nâng quyền theo phạm vi tác vụ.** Các bước đọc trạng thái không cần quyền quản trị nên chạy với quyền thường. Chỉ tác vụ thay đổi hệ thống mới bật `become` khi có nhu cầu.
4. **Kiểm soát quyền của tài khoản có thể become.** Đổi sang `root` vẫn trao quyền rất lớn cho module chạy; cần giới hạn máy đích, người được sửa playbook, secrets và luồng phê duyệt vận hành.
5. **Theo dõi và kiểm chứng.** Giữ nhật ký SSH/`sudo` phù hợp chính sách hệ thống, đồng thời ghi rõ vai trò của tài khoản kết nối và tài khoản thực thi trong tài liệu vận hành.

Cần hiểu một giới hạn thực tế: Ansible thường tải và chạy module có tên file tạm thay đổi, nên chỉ cho phép `sudo` một vài lệnh hệ thống cố định có thể không đủ để Ansible hoạt động. Chính sách quyền nên được thiết kế và thử nghiệm trên môi trường được quản lý, thay vì mặc định cấp `NOPASSWD: ALL` cho mọi tài khoản và mọi máy.

## 7. Kiểm tra và xử lý sự cố

Trước khi thay đổi cấu hình hệ thống, xác nhận ba điều: SSH đăng nhập được, tài khoản đó được phép đổi quyền và module thực sự chạy với danh tính mong muốn.

**Bước 1 — Thử kết nối mà chưa nâng quyền:**

```bash
ansible -i inventory/hosts.ini web -m ansible.builtin.ping
```

Nếu bước này thất bại, kiểm tra DNS/IP, SSH key, `ansible_user`, cổng SSH và Python trên máy đích. Lỗi xác thực SSH cần được xử lý trước khi điều tra `sudo`.

**Bước 2 — Xem danh tính đang thực thi không nâng quyền:**

```bash
ansible -i inventory/hosts.ini web -m ansible.builtin.command -a 'id -un'
```

**Bước 3 — Xem danh tính đang thực thi sau khi nâng quyền:**

```bash
ansible -i inventory/hosts.ini web -m ansible.builtin.command -a 'id -un' --become --become-user root --ask-become-pass
```

Các lệnh này là dạng *ad hoc*, không làm thay đổi trạng thái hệ thống đích. Tuy nhiên, nếu inventory đặt `ansible_become: true`, kể cả lệnh ở Bước 1 và Bước 2 cũng có thể chịu tác động của cấu hình nâng quyền. Trong trường hợp đó, nên thử trên inventory chuyên dùng hoặc playbook kiểm tra được cấu hình rõ ràng, và xem lại nguồn biến trước khi kết luận.

| Triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra |
| --- | --- | --- |
| `Permission denied (publickey)` | Sai SSH key, tài khoản kết nối hoặc chính sách SSH. | Xác minh `ansible_user`, private key, `authorized_keys` và kết nối SSH. |
| `Missing sudo password` | Tác vụ cần mật khẩu sudo nhưng chưa được cung cấp. | Dùng `-K` để thử tương tác; với automation, cung cấp secret phù hợp qua Vault. |
| `user is not in the sudoers file` / `not allowed to run sudo` | Tài khoản kết nối không được máy đích cho phép đổi quyền. | Kiểm tra chính sách `sudo` với quản trị viên; không giải quyết bằng cách chỉ sửa `become_user`. |
| Kết quả vẫn là `deploy` khi mong đợi `root` | Chưa bật `become`, task bị tắt nâng quyền hoặc cấu hình khác ghi đè. | Xem `become`, `ansible_become`, `become_user` và thực thi `id -un`. |
| Lệnh `-u admin` vẫn đăng nhập bằng `deploy` | Biến kết nối `ansible_user` có mức ưu tiên cao hơn tùy chọn CLI. | Kiểm tra inventory, host/group vars và biến bổ sung. |
| Lỗi quyền tệp module tạm khi chuyển từ `deploy` sang `appsvc` | Hai tài khoản đều không có đặc quyền, thiếu ACL hoặc chính sách thư mục tạm không phù hợp. | Kiểm tra `setfacl` và quyền truy cập tệp tạm, tránh cấu hình tệp tạm world-readable. |
| `sudo: a password is required` hoặc lệnh treo | Cơ chế nâng quyền cần mật khẩu/chưa có kênh nhập phù hợp. | Kiểm tra quyền sudo và dùng `--ask-become-pass` khi chạy tương tác. |

Khi cần điều tra thêm, có thể chạy `ansible-playbook ... -v` và kiểm tra `ansible-inventory -i inventory/hosts.ini --host web01` để thấy biến inventory đã được hợp nhất. Không chia sẻ đầu ra inventory/log trước khi rà soát các trường có thể chứa bí mật; mức verbose cao có thể làm lộ thông tin nhạy cảm trong một số tác vụ.

## 8. Bài thực hành: chứng minh hai danh tính khác nhau

**Bối cảnh:** Một máy Linux thử nghiệm có tài khoản `deploy` đăng nhập được bằng SSH key. Người quản trị đã cho phép tài khoản này dùng `sudo` theo chính sách của phòng lab. Bạn muốn quản lý dịch vụ bằng Ansible nhưng không đăng nhập SSH trực tiếp bằng `root`.

1. Tạo `inventory/hosts.ini` như ví dụ ở mục 2 và thay IP, đường dẫn private key cho đúng máy thử nghiệm.
2. Tạo `playbooks/accounts-demo.yml` như mục 3.1.
3. Chạy playbook:

   ```bash
   ansible-playbook -i inventory/hosts.ini playbooks/accounts-demo.yml --ask-become-pass
   ```

4. Xác nhận đầu ra `Ket noi=deploy, thuc thi nang quyen=root`. Nếu không khớp, xem lại biến `ansible_user`, `ansible_become` và chính sách `sudo` trên máy đích.
5. Thử bỏ `become: true` trong **tác vụ thứ hai** (hoặc đổi thành `false` khi không có biến `ansible_become` mức ưu tiên cao hơn). Khi đó, `id -un` của hai tác vụ sẽ cùng trả về `deploy`.
6. Khôi phục `become: true`. Thử chỉ đặt `become_user: root` mà không bật `become`, rồi quan sát vì sao chỉ khai báo người dùng đích không đủ.

Nếu máy thử nghiệm có `sudo` cho phép nâng quyền không cần mật khẩu, bạn có thể bỏ `--ask-become-pass`. Ngược lại, thao tác sẽ thất bại nếu tài khoản `deploy` không có quyền cần thiết; đó là kết quả xác minh chính sách, không phải lỗi cú pháp Ansible.

### Câu hỏi tự kiểm tra

1. `ansible_user: deploy` và `become_user: root` đóng vai trò khác nhau thế nào?
2. Vì sao `become_user: root` không làm tác vụ tự nâng quyền?
3. `-k` và `-K` yêu cầu hai loại thông tin xác thực nào?
4. Trong trường hợp inventory chứa `ansible_become: true`, vì sao một task có `become: false` vẫn có thể chạy với quyền nâng cao?
5. Khi cả `deploy` và `appsvc` đều là người dùng không đặc quyền, vấn đề nào có thể xuất hiện khi Ansible cần chuyển sang `appsvc`?

**Gợi ý:** (1) Tài khoản đăng nhập và danh tính chạy tác vụ; (2) phải kích hoạt `become`; (3) mật khẩu kết nối SSH và mật khẩu nâng quyền; (4) biến kết nối ưu tiên hơn từ khóa playbook; (5) quyền truy cập tệp module tạm và yêu cầu ACL.

## Tài liệu tham khảo

- [Ansible — Understanding privilege escalation: become](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_privilege_escalation.html)
- [Ansible — Controlling how Ansible behaves: precedence rules](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html)
- [Ansible — How to build your inventory](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_inventory.html)
- [Ansible — Special variables](https://docs.ansible.com/projects/ansible/latest/reference_appendices/special_variables.html)
