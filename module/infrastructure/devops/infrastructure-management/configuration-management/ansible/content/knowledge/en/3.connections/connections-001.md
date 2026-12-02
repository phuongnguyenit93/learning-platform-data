# Thiết lập SSH key, tài khoản kết nối và kiểm tra host key trong Ansible

## 1. Kết nối SSH nằm ở đâu trong quy trình Ansible?

Trong một hệ thống tự động hóa cấu hình, **Ansible control node** (máy điều khiển) đọc inventory và playbook, rồi kết nối đến **managed nodes** (máy được quản lý) để thực thi tác vụ. Đối với phần lớn máy Linux/Unix, Ansible dùng SSH làm phương thức kết nối phổ biến. Trên Windows, thiết bị mạng hoặc hệ thống dùng API, Ansible có thể dùng các connection plugin khác; bài này tập trung vào **SSH đến máy Linux/Unix**.

Ví dụ, một nhóm vận hành muốn cấu hình Nginx trên 30 máy web. Trước khi chạy module cài gói, Ansible cần trả lời được những câu hỏi:

1. Máy điều khiển sẽ kết nối tới **địa chỉ và cổng** nào?
2. Ansible đăng nhập bằng **tài khoản SSH** nào trên máy đích?
3. Máy đích sẽ xác thực tài khoản đó bằng **public key** tương ứng với private key nào?
4. Máy điều khiển xác minh đang nói chuyện với **đúng máy chủ SSH** bằng cách nào?
5. Sau khi đăng nhập, tác vụ nào cần **nâng quyền** để thay đổi hệ thống?

Các lớp này khác nhau, dù đều có chữ “key” hoặc “user”:

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| **SSH user** | Tài khoản mà Ansible đăng nhập trên máy đích | `deploy` |
| **User private key / public key** | Chứng minh người dùng có quyền đăng nhập; private key giữ ở control node, public key được cấp phép ở máy đích | `id_ed25519_ansible` và `id_ed25519_ansible.pub` |
| **SSH host key** | Cho phép SSH client kiểm tra danh tính **máy chủ**, chống kết nối nhầm hoặc bị giả mạo | Khóa công khai `ssh_host_ed25519_key.pub` của máy đích |
| **Privilege escalation (`become`)** | Chạy một số tác vụ với quyền cao hơn **sau khi SSH đã thành công** | `sudo` để cài package |

> **Nguyên tắc cốt lõi:** User key trả lời “Tôi là ai và được phép đăng nhập không?”; host key trả lời “Máy chủ tôi đang kết nối có đúng là máy chủ đã được xác minh không?”. Hai cơ chế không thay thế nhau.

Sơ đồ luồng kết nối:

~~~mermaid
flowchart LR
    A["Ansible control node<br/>private key + known_hosts"] -->|"SSH đến host:port"| B["sshd trên managed node<br/>host private key"]
    B -->|"Trình bày host key"| A
    A -->|"Kiểm tra danh tính host"| C{"Host key khớp<br/>nguồn tin cậy?"}
    C -->|"Không"| D["Dừng và xác minh"]
    C -->|"Có"| E["Xác thực user key<br/>qua authorized_keys"]
    E --> F["Thực thi task bằng SSH user"]
    F -->|"Task cần quyền cao"| G["sudo / become"]
~~~

## 2. Điều kiện cần trước khi cấu hình

Ví dụ trong bài giả định:

- Control node chạy Linux, macOS hoặc môi trường shell tương thích như WSL; có OpenSSH client và Ansible.
- Hai máy đích `web01.example.internal` và `web02.example.internal` có dịch vụ `sshd` hoạt động.
- Control node có thể phân giải tên host, đi qua tường lửa đến cổng SSH (thông thường TCP 22), hoặc có đường đi qua bastion được cho phép.
- Người vận hành **đã được cấp quyền quản trị phù hợp** để tạo tài khoản và cài public key; có kênh tin cậy để xác minh fingerprint host key.
- Các tên host và tên tài khoản trong ví dụ là giá trị minh họa, cần thay bằng môi trường thực tế.

Kiểm tra DNS và khả năng kết nối mạng là bước đầu, nhưng **mở được cổng 22 chưa chứng minh SSH an toàn hoặc đăng nhập thành công**. Các bước xác minh host key và xác thực người dùng vẫn phải diễn ra sau đó.

## 3. Tạo cặp khóa SSH dành cho Ansible

### 3.1. Tạo khóa trên control node

Trên máy điều khiển, chạy:

~~~bash
mkdir -p ~/.ssh
chmod 700 ~/.ssh

ssh-keygen -t ed25519 -a 100 \
  -C "ansible-control" \
  -f ~/.ssh/id_ed25519_ansible
~~~

Ý nghĩa:

- `-t ed25519`: tạo khóa Ed25519, phù hợp với nhiều môi trường OpenSSH hiện đại.
- `-a 100`: đặt số vòng KDF bảo vệ private key khi mã hóa bằng passphrase.
- `-C`: thêm nhãn nhận diện vào public key; **không** quyết định quyền truy cập.
- `-f`: chỉ định hai tệp `id_ed25519_ansible` (private key) và `id_ed25519_ansible.pub` (public key).

Nên đặt **passphrase** đủ mạnh cho private key. Nếu tổ chức có chính sách mật mã riêng (ví dụ môi trường yêu cầu thuật toán tuân thủ FIPS), hãy dùng loại khóa và cấu hình OpenSSH được tổ chức chấp thuận.

Kiểm tra sự tồn tại và quyền trên control node:

~~~bash
chmod 600 ~/.ssh/id_ed25519_ansible
chmod 644 ~/.ssh/id_ed25519_ansible.pub

ssh-keygen -lf ~/.ssh/id_ed25519_ansible.pub -E sha256
~~~

Chỉ chia sẻ nội dung `.pub` khi cấp quyền đăng nhập. **Không gửi, dán lên ticket, đưa vào repository hoặc ghi vào log** nội dung private key `id_ed25519_ansible`. Bất kỳ ai có private key cùng khả năng mở khóa nó đều có thể thử xác thực vào các máy đã cấp quyền cho public key tương ứng.

### 3.2. Dùng ssh-agent khi private key có passphrase

Khi cần chạy nhiều lần, có thể nạp khóa vào `ssh-agent`:

~~~bash
eval "$(ssh-agent -s)"
ssh-add ~/.ssh/id_ed25519_ansible
ssh-add -l
~~~

`ssh-add` sẽ yêu cầu passphrase theo chính sách khóa. Sau đó SSH và Ansible có thể sử dụng khóa đã nạp qua agent mà không phải nhập passphrase cho mỗi lần kết nối. Đây là phiên thao tác mẫu; trong môi trường CI hoặc máy chủ dùng chung, cần quản lý vòng đời agent, quyền truy cập socket và thời hạn lưu khóa phù hợp. Tránh bật SSH agent forwarding khi không có yêu cầu cụ thể và đánh giá rủi ro rõ ràng.

## 4. Tạo tài khoản kết nối trên máy đích và cấp public key

### 4.1. Chuẩn bị một tài khoản dành cho tự động hóa

Tài khoản SSH đăng nhập thường nên là **tài khoản riêng, có quyền tối thiểu**, thay vì mặc định đăng nhập trực tiếp bằng `root`. Ví dụ, trên Ubuntu/Debian, người quản trị đang có quyền hợp lệ có thể tạo tài khoản:

~~~bash
sudo adduser --disabled-password --gecos "" deploy
~~~

Lệnh này là ví dụ theo một họ hệ điều hành; cách quản lý user/group khác nhau giữa các bản phân phối. `--disabled-password` không tự động cài SSH public key và không có nghĩa mọi phương thức đăng nhập đều bị vô hiệu hóa: tài khoản vẫn có thể đăng nhập bằng khóa nếu `sshd` và chính sách tài khoản cho phép.

Nếu một số playbook cần quản trị hệ thống, cấp quyền `sudo` theo chính sách **least privilege** của tổ chức. Không tự động đặt `NOPASSWD: ALL` chỉ để làm cho Ansible dễ chạy. Đăng nhập SSH và nâng quyền `sudo` là hai bước xác thực/phân quyền riêng biệt.

### 4.2. Cài public key vào authorized_keys

Trước khi kết nối SSH lần đầu, hãy **xác minh host key** theo mục 5. Khi máy chủ đã được xác minh và tài khoản `deploy` có phương thức đăng nhập ban đầu được cấp phép, có thể dùng:

~~~bash
ssh-copy-id -i ~/.ssh/id_ed25519_ansible.pub \
  deploy@web01.example.internal
~~~

`ssh-copy-id` thêm public key vào `~deploy/.ssh/authorized_keys` trên máy đích. Công cụ này thường cần một cách đăng nhập đã hoạt động trước đó, chẳng hạn mật khẩu được cho phép hoặc một khóa quản trị đã được ủy quyền. Nếu chính sách tắt password authentication từ đầu, người quản trị có thể cài public key qua console, cloud-init, image provisioning hoặc kênh quản trị tin cậy tương ứng.

Các quyền thường cần đúng trên máy đích:

~~~bash
# Chạy trong phiên của tài khoản deploy trên máy đích:
chmod 700 ~/.ssh
chmod 600 ~/.ssh/authorized_keys
~~~

Thư mục home, `.ssh` và `authorized_keys` cũng phải thuộc đúng chủ sở hữu, và không được có quyền ghi không an toàn cho các tài khoản khác. `sshd` có thể từ chối xác thực key nếu quyền hoặc ownership vi phạm chính sách `StrictModes`. Nếu chưa có tệp `authorized_keys`, hãy tạo qua công cụ quản trị đáng tin cậy, bảo đảm giữ nguyên các khóa đang được cấp quyền.

**Không nhầm địa điểm:** private key nằm ở control node; public key của người dùng nằm trong `authorized_keys` của máy đích; private key máy chủ nằm trong cấu hình `sshd` trên chính máy đích. Sao chép user private key sang mọi managed node sẽ làm tăng đáng kể rủi ro lộ khóa.

## 5. Xác minh SSH host key trước khi tin cậy máy chủ

### 5.1. Host key chống lại rủi ro nào?

Khi kết nối đến `web01.example.internal`, client phải biết máy chủ đang trả lời có thực sự là `web01` mong muốn không. Nếu chỉ xác thực user key mà không kiểm tra host key, một máy trung gian giả mạo có thể khiến bạn kết nối sai đích.

OpenSSH lưu các host key đã tin cậy trong `~/.ssh/known_hosts` (hoặc nguồn cấu hình khác theo `ssh_config`). Ở lần kết nối đầu tiên, client có thể hiện fingerprint và hỏi có chấp nhận host key hay không. **Chỉ gõ `yes` khi fingerprint đã được đối chiếu qua một kênh đáng tin cậy**; “vì địa chỉ đúng” là chưa đủ.

Có hai khái niệm fingerprint cần phân biệt:

| Loại fingerprint | Thuộc khóa nào? | Công dụng |
|---|---|---|
| User public key fingerprint | `~/.ssh/id_ed25519_ansible.pub` trên control node | Quản trị danh tính khóa dùng để đăng nhập |
| SSH host key fingerprint | `/etc/ssh/ssh_host_ed25519_key.pub` trên máy đích | Kiểm tra danh tính của máy chủ SSH |

Fingerprint host key nên được cung cấp qua console quản trị, quy trình cấp phát máy hoặc nguồn khóa được quản trị độc lập với chính kết nối SSH đang cần xác minh.

### 5.2. Đọc fingerprint từ kênh tin cậy

Người quản trị có thể mở console tin cậy trực tiếp tới máy đích rồi chạy:

~~~bash
ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub -E sha256
~~~

Ví dụ kết quả có dạng `256 SHA256:... root@web01 (ED25519)`. Cần ghi nhận **đúng fingerprint thực tế** và thuật toán tương ứng; ký hiệu `...` trong bài chỉ là minh họa, không phải fingerprint để sử dụng.

Tại control node, có thể **thu thập** khóa công khai mà server đang công bố và xem fingerprint của nó:

~~~bash
ssh-keyscan -H -t ed25519 web01.example.internal \
  > /tmp/web01_hostkey.scan

ssh-keygen -lf /tmp/web01_hostkey.scan -E sha256
~~~

So sánh kết quả với fingerprint đã nhận qua console/kênh tin cậy. **`ssh-keyscan` chỉ lấy khóa qua mạng, không tự xác minh rằng khóa ấy thuộc máy chủ thật.** Nếu hai fingerprint khác nhau, phải dừng, kiểm tra nguồn thông tin, DNS/đường truyền và tình trạng cấp phát máy.

Khi fingerprint đã khớp, có thể đưa chính dòng khóa đã kiểm tra vào `known_hosts`:

~~~bash
mkdir -p ~/.ssh
chmod 700 ~/.ssh
cat /tmp/web01_hostkey.scan >> ~/.ssh/known_hosts
chmod 600 ~/.ssh/known_hosts
~~~

Tệp quét chứa **public host key**, không phải private key của máy chủ. `ssh-keyscan -H` ghi hostname dưới dạng băm trong tệp đích. Trên hệ thống thật, dùng quy trình và công cụ được tổ chức quản lý để tránh thêm bản ghi trùng lặp và xử lý thay đổi host key đúng chuẩn.

Trường hợp kết nối qua cổng khác mặc định, ví dụ `2222`, cả lệnh quét và xác minh phải dùng cùng cổng:

~~~bash
ssh-keyscan -H -p 2222 -t ed25519 web01.example.internal \
  > /tmp/web01_port2222.scan
ssh-keygen -lf /tmp/web01_port2222.scan -E sha256
~~~

`known_hosts` phân biệt kết nối trên cổng tùy chỉnh bằng định dạng nhận diện host/cổng tương ứng, ví dụ `[web01.example.internal]:2222` trước khi băm.

### 5.3. Host key thay đổi thì xử lý thế nào?

Lỗi `REMOTE HOST IDENTIFICATION HAS CHANGED!` có thể xuất hiện sau khi rebuild VM, xoay khóa máy chủ, thay đổi DNS hoặc có hành vi giả mạo. **Không tự động xóa và chấp nhận khóa mới** khi chưa xác minh nguyên nhân.

Sau khi người quản trị xác nhận máy được thay thế và đối chiếu fingerprint mới bằng kênh tin cậy, có thể loại bản ghi cũ trên control node:

~~~bash
ssh-keygen -R web01.example.internal
~~~

Tiếp theo, đăng ký lại host key **đã xác minh**. Với cổng khác mặc định, dùng danh tính dạng `[web01.example.internal]:2222` khi xóa bản ghi tương ứng. Lệnh `ssh-keygen -R` chỉ xử lý dữ liệu trong known_hosts ở phía client, không xoay khóa trên server.

Trong môi trường host được cấp phát liên tục, tổ chức có thể cân nhắc **SSH host certificates/host CA** hoặc cơ chế phân phối known_hosts có xác minh từ nguồn quản trị thay cho việc kiểm tra từng máy thủ công. Cơ chế ấy vẫn cần một gốc tin cậy và quy trình quản lý khóa rõ ràng.

### 5.4. Giữ nguyên kiểm tra host key trong Ansible

Ansible dùng cơ chế SSH host key checking đối với kết nối SSH thông thường. Cấu hình minh họa:

~~~ini
# ansible.cfg
[defaults]
host_key_checking = True
~~~

Khi triển khai tự động, cần chủ động phân phối host key đáng tin cậy trước khi chạy playbook. Không dùng `StrictHostKeyChecking=no` hoặc `ANSIBLE_HOST_KEY_CHECKING=False` như giải pháp lâu dài cho lỗi xác minh host; việc tắt kiểm tra làm mất cơ chế phát hiện máy chủ giả mạo.

## 6. Cấu hình tài khoản và khóa SSH trong Ansible inventory

Giả sử đã cài public key của user `deploy` lên hai máy và đã xác minh host key của cả hai. Tạo inventory `inventory.ini`:

~~~ini
[web]
web01.example.internal
web02.example.internal

[web:vars]
ansible_connection=ssh
ansible_user=deploy
ansible_port=22
ansible_ssh_private_key_file=~/.ssh/id_ed25519_ansible
~~~

Các tham số chính:

| Tham số | Ý nghĩa | Cách sử dụng |
|---|---|---|
| `ansible_host` | Địa chỉ thực tế dùng để kết nối nếu khác tên host trong inventory | `web1 ansible_host=192.0.2.10` |
| `ansible_user` | User SSH trên managed node | `deploy` |
| `ansible_port` | Cổng SSH trên managed node | `22` hoặc cổng do quản trị quy định |
| `ansible_connection` | Connection plugin | `ssh` đối với OpenSSH |
| `ansible_ssh_private_key_file` | Đường dẫn tới private key **trên control node** | `~/.ssh/id_ed25519_ansible` |
| `ansible_become` | Cho phép nâng quyền khi thực thi task | `true` cho những trường hợp có nhu cầu |
| `ansible_become_method` | Phương thức nâng quyền | `sudo` |

Các tham số kết nối có thể được khai báo bằng inventory, group_vars, host_vars, tùy chọn dòng lệnh hoặc playbook theo quy tắc precedence của Ansible. Khi một giá trị bị ghi đè ngoài ý muốn, hãy kiểm tra các nguồn cấu hình cùng đặt biến đó.

Nếu mỗi host dùng một cổng khác nhau:

~~~ini
[web]
web01.example.internal ansible_port=22
web02.example.internal ansible_port=2222

[web:vars]
ansible_user=deploy
ansible_ssh_private_key_file=~/.ssh/id_ed25519_ansible
~~~

Khi đặt tài khoản và khóa chung cho cả nhóm, việc thay đổi quyền truy cập có thể được quản lý tập trung. Trong môi trường lớn, inventory động lấy danh sách máy từ cloud/CMDB giúp giảm sai lệch so với việc ghi host thủ công.

**Không điền password, token hoặc private key vào inventory lưu trong Git.** Những dữ liệu bí mật thực sự cần cho tác vụ nên được quản lý bằng cơ chế thích hợp, ví dụ Ansible Vault đối với biến bí mật hoặc secret manager của hệ thống. Vault mã hóa nội dung khi lưu trữ nhưng không thay thế phân quyền, quản lý vòng đời khóa và bảo vệ đầu ra tác vụ.

## 7. Kiểm tra kết nối trước khi chạy playbook lớn

### 7.1. Thử SSH trực tiếp

Từ control node:

~~~bash
ssh -i ~/.ssh/id_ed25519_ansible \
  -o IdentitiesOnly=yes \
  deploy@web01.example.internal 'id -un'
~~~

Nếu kết nối thành công, kết quả thường là `deploy`. `IdentitiesOnly=yes` giúp SSH chỉ thử các danh tính cấu hình/chỉ định thích hợp khi agent có nhiều khóa. Nếu máy đích có cổng tùy chỉnh, thêm `-p 2222`. Nếu hiện cảnh báo host key, xử lý theo mục 5 trước khi chạy tự động.

### 7.2. Kiểm tra inventory và module ping

~~~bash
ansible-inventory -i inventory.ini --graph

ansible -i inventory.ini web -m ansible.builtin.ping
~~~

Module `ansible.builtin.ping` **không phải ICMP ping**. Nó kiểm tra xem Ansible có thể kết nối, thực thi module qua môi trường Python phù hợp trên managed node và trả kết quả `pong` hay không. Vì vậy, module báo lỗi có thể do kết nối SSH, quyền chạy hoặc Python, chứ không nhất thiết do mạng.

Nếu muốn kiểm tra bằng lệnh đơn giản trên host thiếu Python:

~~~bash
ansible -i inventory.ini web \
  -m ansible.builtin.raw -a 'id -un'
~~~

`raw` gửi lệnh qua connection plugin mà không yêu cầu Python trên host cho bản thân module này. Đây là bước chẩn đoán; các module Python thông thường vẫn cần runtime phù hợp.

### 7.3. Phân biệt SSH user với become user

Playbook sau kiểm tra user kết nối và user sau nâng quyền:

~~~yaml
---
- name: Xác minh SSH và sudo
  hosts: web
  gather_facts: false
  tasks:
    - name: Đọc tài khoản đăng nhập SSH
      ansible.builtin.command: id -un
      register: ssh_identity
      changed_when: false

    - name: Hiển thị tài khoản SSH
      ansible.builtin.debug:
        var: ssh_identity.stdout

    - name: Đọc tài khoản sau khi nâng quyền
      ansible.builtin.command: id -un
      become: true
      register: elevated_identity
      changed_when: false

    - name: Hiển thị tài khoản sau nâng quyền
      ansible.builtin.debug:
        var: elevated_identity.stdout
~~~

Chạy (nếu cấu hình `sudo` yêu cầu mật khẩu):

~~~bash
ansible-playbook -i inventory.ini check-identity.yml \
  --ask-become-pass
~~~

Với cấu hình thông dụng, task đầu chạy bằng `deploy`, còn task đặt `become: true` dùng `sudo` để chạy bằng `root` nếu được cấp quyền. `--ask-become-pass` nhập mật khẩu nâng quyền, **khác** với passphrase mở SSH private key. Không phải mọi môi trường đều cho phép nâng lên root; nếu sudo policy từ chối, playbook cần báo lỗi và người vận hành phải điều chỉnh quyền theo quy trình phê duyệt.

Với thay đổi cấu hình có ảnh hưởng lớn, có thể kết hợp giới hạn host bằng `--limit web01.example.internal`, kiểm tra syntax và chế độ `--check --diff`. Các chế độ này phụ thuộc khả năng hỗ trợ của từng module và không bảo đảm mọi tác động được mô phỏng chính xác.

## 8. Kết nối qua bastion và quản lý nhiều môi trường

Một số máy đích nằm trong mạng riêng nên control node không thể SSH trực tiếp. Nếu tổ chức cung cấp bastion có kiểm soát, OpenSSH có thể dùng `ProxyJump`:

~~~ini
[private_web]
web01.internal.example
web02.internal.example

[private_web:vars]
ansible_connection=ssh
ansible_user=deploy
ansible_ssh_private_key_file=~/.ssh/id_ed25519_ansible
ansible_ssh_common_args='-o ProxyJump=ops@bastion.example.internal'
~~~

Ví dụ giả định control node được phép SSH đến bastion, bastion có đường đi đến các host đích, và phương thức xác thực đến cả hai chặng đã được cấu hình. **Host key của bastion và host key của đích đều phải được xác minh**; việc dùng jump host không miễn trừ xác minh danh tính máy đích. Việc giữ private key ở control node và dùng ProxyJump thường tránh phải sao chép private key sang bastion.

Trong thực tế, một nhóm quản trị có thể dùng nhiều inventory cho `dev`, `staging` và `production`; mỗi môi trường có tài khoản, cổng, chính sách nâng quyền và host keys khác nhau. Trước khi chạy, cần xác định rõ inventory và giới hạn host để tránh áp cấu hình nhầm môi trường.

## 9. Chẩn đoán lỗi kết nối thường gặp

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng xử lý |
|---|---|---|
| `Permission denied (publickey)` | Sai `ansible_user`, sai private key, public key chưa được cấp phép, quyền `.ssh`/`authorized_keys` không đúng, key bị từ chối bởi chính sách SSH | Thử `ssh -i ...` trực tiếp, kiểm tra public key đúng tài khoản và log `sshd` qua kênh quản trị |
| `Host key verification failed` | Host chưa có key đáng tin cậy trong `known_hosts`, hoặc key đang công bố không khớp | Xác minh fingerprint bằng kênh tin cậy, rồi cập nhật `known_hosts` đúng cách |
| `REMOTE HOST IDENTIFICATION HAS CHANGED!` | Máy được dựng lại/đổi khóa, DNS trỏ khác đích hoặc có nguy cơ giả mạo | Dừng tự động hóa, xác minh thay đổi và fingerprint mới trước khi thay bản ghi |
| `Connection timed out` / `No route to host` | DNS, routing, firewall, bastion, VPN hoặc cổng chưa truy cập được | Kiểm tra đường mạng và cổng SSH từ control node đến đúng đích |
| `Connection refused` | `sshd` chưa chạy hoặc không lắng nghe ở cổng đang dùng | Xác minh dịch vụ và cổng qua console quản trị của máy đích |
| `sudo: a password is required` hoặc lỗi become | SSH đã thành công nhưng quyền nâng cấp/mật khẩu sudo chưa phù hợp | Xác minh sudo policy, chạy `--ask-become-pass` nếu được phép |
| `MODULE FAILURE` / không tìm thấy Python | SSH thông suốt nhưng runtime cho module không phù hợp | Kiểm tra interpreter; dùng `raw` để chẩn đoán và cài Python theo chính sách hệ điều hành |
| Ansible dùng nhầm user/key | Inventory hoặc connection vars đặt chồng chéo, `ssh_config`/agent có cấu hình khác | Xem lại biến, chạy SSH trực tiếp với key chỉ định, kiểm tra cấu hình thực tế của kết nối |

Khi cần xem thêm thông tin, thử `ansible -i inventory.ini web01.example.internal -m ansible.builtin.ping -vvv`. Log mức verbose có thể chứa địa chỉ, đường dẫn, thông tin hệ thống và đôi khi dữ liệu nhạy cảm tùy tác vụ; chỉ chia sẻ với người có quyền truy cập và làm sạch thông tin trước khi đưa vào báo cáo.

**Không “sửa nhanh” lỗi xác thực bằng việc tắt host key checking, sao chép private key lên mọi máy hoặc cấp `sudo ALL` đại trà.** Cần xác định đúng tầng lỗi: đường mạng, xác minh server, đăng nhập user, runtime module hay nâng quyền.

## 10. Quy trình triển khai mẫu cho một nhóm máy web

Giả sử nhóm vận hành được giao cấu hình 20 máy Ubuntu mới tạo. Trình tự thực hiện có thể là:

1. **Lấy danh sách máy từ nguồn quản trị**: xác nhận tên DNS/IP, cổng SSH và quyền truy cập. Đảm bảo có đường kết nối được phép từ control node.
2. **Chuẩn bị danh tính người dùng**: tạo một cặp SSH key được quản lý riêng; tạo hoặc xác nhận user `deploy` trên máy đích; cấp quyền `sudo` ở mức công việc cần thiết.
3. **Thu thập và xác minh host key**: lấy fingerprint từ console hoặc quy trình provisioning đáng tin cậy, so sánh với khóa SSH máy chủ công bố, đăng ký những khóa đã được xác minh trong `known_hosts`.
4. **Cấp public key**: dùng `ssh-copy-id` qua phương thức đăng nhập ban đầu được cho phép, hoặc provisioning channel đã kiểm soát. Kiểm tra quyền và ownership trên máy đích.
5. **Tạo inventory**: nhóm `web`, `ansible_user`, `ansible_port`, `ansible_ssh_private_key_file` và biến theo môi trường.
6. **Kiểm tra từng lớp**: SSH trực tiếp một máy; chạy `ansible-inventory --graph`; chạy `ansible.builtin.ping` trên một máy rồi mở rộng ra nhóm.
7. **Xác nhận nâng quyền**: chỉ với task cần thiết, dùng `become: true` và kiểm tra sudo policy. Cuối cùng mới chạy playbook cấu hình thật trên nhóm máy.

Khi quyền kết nối đã ổn định, các bước tiếp theo của module Ansible có thể tập trung vào inventory, playbook, module, biến Jinja2, tổ chức roles/collections và xử lý bí mật với Vault. Những phần đó dựa trên một nền tảng kết nối SSH đã xác thực **cả máy chủ lẫn tài khoản**.

## 11. Câu hỏi tự kiểm tra

1. Ansible dùng user key và host key vào hai việc khác nhau nào? Vì sao một kết nối dùng public-key authentication vẫn cần kiểm tra host key?
2. Tại sao chỉ chạy `ssh-keyscan` rồi tự động thêm vào `known_hosts` là chưa đủ để xác minh host lần đầu?
3. Trong inventory có `ansible_user=deploy`, playbook có `become: true`. Hai thông tin này quyết định hai giai đoạn nào của quá trình thực thi?
4. Nếu `ansible.builtin.ping` thất bại do thiếu Python, điều đó có chứng minh SSH bị lỗi không? Lệnh nào giúp kiểm tra riêng việc chạy lệnh qua kết nối?
5. Một máy web vừa rebuild và hiện cảnh báo host key thay đổi. Bạn phải xác minh điều gì trước khi chỉnh sửa `known_hosts`?
6. Lý do nào khiến việc chuyển private key của control node vào repository hoặc lên mọi managed node là một thiết kế không an toàn?

**Gợi ý trả lời:** (1) User key xác thực quyền đăng nhập, host key xác minh danh tính máy chủ và giảm nguy cơ giả mạo. (2) `ssh-keyscan` không tự chứng thực nguồn; cần đối chiếu fingerprint qua kênh tin cậy. (3) `ansible_user` chọn tài khoản SSH; `become` nâng quyền cho task sau khi đăng nhập. (4) Không; thử `ansible.builtin.raw` hoặc SSH trực tiếp. (5) Xác nhận nguồn thay đổi và fingerprint mới bằng console/quy trình tin cậy. (6) Lộ một bản sao private key có thể ảnh hưởng nhiều máy và làm mất khả năng kiểm soát danh tính truy cập.
