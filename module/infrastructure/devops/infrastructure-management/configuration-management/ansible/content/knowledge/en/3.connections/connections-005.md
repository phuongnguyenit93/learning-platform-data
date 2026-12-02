# Sử dụng SSH config, bastion và ProxyJump

## Mục tiêu bài học

Trong hệ thống hạ tầng, máy chủ ứng dụng và cơ sở dữ liệu thường nằm trong mạng riêng, không mở SSH trực tiếp từ Internet. Để Ansible quản lý các máy này một cách nhất quán, máy điều khiển cần đi qua **bastion host** (máy trung chuyển được kiểm soát) và vẫn xác thực đúng máy đích. OpenSSH cung cấp tệp cấu hình `~/.ssh/config` và tùy chọn `ProxyJump` để mô tả đường kết nối đó một lần rồi tái sử dụng cho lệnh SSH và Ansible.

Sau bài học, bạn sẽ có thể:

- Giải thích luồng kết nối từ **Ansible control node → bastion → managed node** và phân biệt xác thực với trung chuyển kết nối.
- Khai báo SSH host alias, người dùng, cổng, khóa và `ProxyJump` trong `~/.ssh/config`.
- Tích hợp SSH config hoặc `ansible_ssh_common_args` với Ansible inventory.
- Kiểm tra khóa máy chủ, chẩn đoán lỗi kết nối và áp dụng nguyên tắc bảo vệ bastion.

## 1. Bài toán: máy đích chỉ nhận SSH từ mạng nội bộ

Giả sử hệ thống gồm ba máy:

| Thành phần | Địa chỉ minh họa | Khả năng kết nối |
| --- | --- | --- |
| **Control node** (máy chạy Ansible) | Máy của người vận hành/CI | Được phép mở SSH tới bastion |
| **Bastion** | `bastion.example.net` | Có SSH từ control node và được phép kết nối tới máy nội bộ trên cổng 22 |
| **Máy ứng dụng** | `10.10.10.20` | Chỉ mở SSH cho bastion, không có đường SSH trực tiếp từ control node |

`example.net` và địa chỉ IP trong bài chỉ dùng làm ví dụ; khi thực hành cần thay bằng các máy do bạn quản lý và được phép truy cập.

Luồng kết nối:

```text
Control node chạy Ansible
          │
          │ (1) SSH tới bastion.example.net
          ▼
    Bastion / jump host
          │
          │ (2) Chuyển tiếp luồng TCP tới 10.10.10.20:22
          ▼
    Máy đích app-prod-01
          ▲
          │ (3) Control node xác thực SSH với máy đích
          │     qua luồng được chuyển tiếp
```

Với `ProxyJump`, bastion chuyển tiếp dữ liệu qua SSH tới máy đích. **Bastion không cần giữ private key đăng nhập vào máy đích**: SSH client trên control node thực hiện xác thực với máy đích qua kênh chuyển tiếp. Tuy nhiên, bastion là điểm truy cập quan trọng và phải được quản lý quyền, ghi log và giới hạn mạng phù hợp.

Phân biệt ba khái niệm:

- **Host alias:** tên ngắn đặt trong SSH config, chẳng hạn `app-prod-01`, giúp gọi đúng máy mà không cần lặp IP, user và key.
- **Bastion host/jump host:** máy trung chuyển SSH có quyền truy cập mạng đến máy đích.
- **`ProxyJump` / `ssh -J`:** cách yêu cầu SSH client tự động kết nối qua một hoặc nhiều jump host.

## 2. Điều kiện trước khi cấu hình

Ví dụ dùng OpenSSH client trên Linux/macOS hoặc WSL và Ansible chạy với plugin kết nối SSH mặc định. `ProxyJump` là tính năng của OpenSSH hiện đại; hãy kiểm tra phiên bản SSH client và tài liệu nền tảng nếu môi trường quá cũ.

Trên **control node**, cần có:

1. Khả năng kết nối tới `bastion.example.net:22` qua mạng và quyền đăng nhập SSH vào bastion.
2. Một tài khoản được phép SSH trên máy đích, ví dụ `deploy`, cùng khóa xác thực thích hợp.
3. SSH client và Ansible đã được cài và kiểm tra. Các lệnh sau giả định Ansible có sẵn trong môi trường làm việc.
4. Bastion được quản trị cho phép **TCP forwarding** tới địa chỉ và cổng cần thiết; tường lửa từ bastion tới máy đích cũng phải cho phép kết nối.

Kiểm tra công cụ:

```bash
ssh -V
ansible --version
```

Trong ví dụ này, hai khóa được dùng riêng:

- `~/.ssh/id_ed25519_bastion`: xác thực **control node → bastion** bằng user `jumpuser`.
- `~/.ssh/id_ed25519_targets`: xác thực **control node → máy đích** bằng user `deploy`.

Bạn có thể dùng khóa hiện có theo quy trình cấp quyền của tổ chức. Public key tương ứng phải được cấp cho đúng tài khoản trên từng máy. **Không chép private key của máy đích lên bastion**.

Với OpenSSH trên hệ Unix, giới hạn quyền đọc thư mục và các private key:

```bash
chmod 700 ~/.ssh
chmod 600 ~/.ssh/id_ed25519_bastion ~/.ssh/id_ed25519_targets
```

## 3. Khai báo kết nối bằng `~/.ssh/config`

Tạo hoặc chỉnh sửa tệp `~/.ssh/config` trên **control node**, thêm hai nhóm cấu hình:

```sshconfig
Host bastion-prod
    HostName bastion.example.net
    Port 22
    User jumpuser
    IdentityFile ~/.ssh/id_ed25519_bastion
    IdentitiesOnly yes
    StrictHostKeyChecking yes

Host app-prod-01
    HostName 10.10.10.20
    Port 22
    User deploy
    IdentityFile ~/.ssh/id_ed25519_targets
    IdentitiesOnly yes
    ProxyJump bastion-prod
    ForwardAgent no
    StrictHostKeyChecking yes
```

Nên đặt quyền truy cập của SSH config phù hợp:

```bash
chmod 600 ~/.ssh/config
```

Ý nghĩa từng chỉ thị:

| Chỉ thị | Ý nghĩa |
| --- | --- |
| `Host bastion-prod` | Định nghĩa alias mà SSH client nhận khi gõ `ssh bastion-prod`. |
| `HostName` | Tên DNS hoặc IP thực sự của máy kết nối. |
| `User`, `Port` | Tài khoản và cổng SSH của máy tương ứng. |
| `IdentityFile` | Khóa riêng dùng để xác thực với host tương ứng; hai host có thể dùng hai khóa khác nhau. |
| `IdentitiesOnly yes` | Yêu cầu SSH chỉ thử các danh tính đã cấu hình/chỉ định, tránh thử quá nhiều key từ agent. |
| `ProxyJump bastion-prod` | Tạo kết nối tới host đích thông qua alias bastion. |
| `StrictHostKeyChecking yes` | Không tự tin tưởng khóa máy chủ chưa được xác nhận hoặc khóa đã thay đổi. |
| `ForwardAgent no` | Tắt chuyển tiếp SSH agent; `ProxyJump` không cần tính năng này để xác thực với máy đích. |

Đặt alias có ý nghĩa về môi trường, ví dụ `bastion-staging`, `bastion-prod`, `app-staging-01`. Khi có nhiều dải mạng, có thể nhóm các host bằng mẫu `Host app-prod-*`; chú ý quy tắc áp dụng nhiều khối của SSH config: **giá trị được thiết lập đầu tiên thường được dùng**. Các khối cụ thể nên đặt trước những khối `Host *` chung nếu chúng đặt cùng tùy chọn.

### Kiểm tra riêng từng chặng

Kiểm tra SSH client đã hiểu cấu hình như mong muốn:

```bash
ssh -G bastion-prod
ssh -G app-prod-01
```

`ssh -G` in cấu hình sau khi xử lý alias và không tự đăng nhập vào máy. Kiểm tra giá trị `hostname`, `user`, `identityfile` và `proxyjump` trong kết quả.

Sau khi đã xác minh khóa máy chủ đúng cách (phần 6), thử:

```bash
# Chặng 1: kết nối tới bastion
ssh bastion-prod

# Thoát shell bastion, rồi kiểm tra kết nối tới máy đích
ssh app-prod-01 'hostname'
```

Lệnh cuối sẽ khiến SSH client tự đi qua bastion rồi chạy `hostname` trên **máy đích**. Cần phân biệt rõ shell đang ở bastion hay máy đích khi thực hiện các lệnh quản trị.

## 4. Dùng `ssh -J` khi không muốn tạo alias cố định

Tùy chọn dòng lệnh `-J` là cách viết ngắn của `ProxyJump`. Nếu đã khai báo alias `bastion-prod` với khóa riêng cho bastion, có thể kết nối thẳng tới địa chỉ máy đích:

```bash
ssh -J bastion-prod \
    -i ~/.ssh/id_ed25519_targets \
    deploy@10.10.10.20
```

Trong lệnh này, SSH dùng cấu hình của `bastion-prod` cho chặng đầu và dùng `-i` cùng user `deploy` cho máy đích. Đây là cách hữu ích khi kiểm tra nhanh, còn `~/.ssh/config` phù hợp hơn khi có nhiều máy và cần chia sẻ cách đặt tên ổn định.

Nhiều jump host có thể được liệt kê theo thứ tự:

```sshconfig
Host app-deep-private
    HostName 10.20.30.40
    User deploy
    ProxyJump bastion-edge,bastion-internal
```

Chỉ dùng cách này khi cả hai jump host thực sự có đường mạng và quyền chuyển tiếp tới chặng tiếp theo. Mỗi jump host có thể cần một khối `Host` riêng để cung cấp user, key và cổng.

Với OpenSSH đời cũ hoặc trường hợp cần điều khiển nâng cao, người ta có thể dùng `ProxyCommand ssh bastion-prod -W %h:%p`. `ProxyCommand` và `ProxyJump` là hai cơ chế thay thế cho cùng mục đích trung chuyển; **không thiết lập cả hai trong cùng một khối host** rồi kỳ vọng chúng tự kết hợp, vì tùy chọn được xử lý trước sẽ ảnh hưởng việc lựa chọn cơ chế.

## 5. Tích hợp với Ansible inventory

Ansible chạy trên control node và có thể sử dụng OpenSSH như lệnh `ssh`. Có hai cách tổ chức thường gặp. Chọn một cách rõ ràng cho dự án để tránh nhầm nơi điều khiển user, key và jump host.

### Cách A: để SSH config quản lý toàn bộ kết nối

Với cấu hình trong phần 3, tạo `inventory.ini`:

```ini
[app]
app-prod-01
```

Kiểm tra inventory và kết nối:

```bash
ansible-inventory -i inventory.ini --list
ansible -i inventory.ini app -m ansible.builtin.ping
```

Khi Ansible dùng kết nối SSH mặc định và gọi host `app-prod-01`, OpenSSH có thể áp dụng đầy đủ khối `Host app-prod-01`: tự chọn IP, user, key và jump host. `ansible.builtin.ping` kiểm tra kết nối và khả năng thực thi module Python trên máy đích; đây không phải gói ICMP ping.

**Lưu ý về alias:** nếu viết thêm `ansible_host=10.10.10.20`, Ansible thường chuyển IP đó cho SSH client làm tên máy kết nối. Khi ấy khối `Host app-prod-01` có thể **không khớp** vì SSH được gọi với `10.10.10.20`. Vì vậy, muốn tận dụng alias, hãy kiểm tra lệnh SSH thực tế bằng `-vvv` và giữ tên host trong inventory nhất quán với alias.

### Cách B: khai báo đích và ProxyJump trong inventory

Khi inventory lấy IP từ hệ thống quản lý hạ tầng hoặc dự án muốn đặt tham số kết nối tại inventory, có thể dùng:

```ini
[app]
app-prod-01 ansible_host=10.10.10.20 ansible_user=deploy ansible_ssh_private_key_file=~/.ssh/id_ed25519_targets

[app:vars]
ansible_ssh_common_args='-o ProxyJump=bastion-prod -o IdentitiesOnly=yes'
```

Ở cách này, `ansible_host` chỉ rõ IP của đích; `ansible_user` và `ansible_ssh_private_key_file` chỉ rõ danh tính SSH tới máy đích. Tùy chọn `ansible_ssh_common_args` được thêm vào các lệnh SSH/SFTP/SCP do plugin SSH sử dụng. Alias `bastion-prod` vẫn được OpenSSH tra trong `~/.ssh/config` để có user, khóa và địa chỉ của bastion.

Kiểm tra:

```bash
ansible-inventory -i inventory.ini --host app-prod-01
ansible -i inventory.ini app -m ansible.builtin.ping -vvv
```

`-vvv` cho phép xem Ansible gọi SSH với các tham số nào. Không đăng công khai log chẩn đoán có chứa thông tin hạ tầng nhạy cảm.

Đối với các nhóm có nhiều máy cùng đi qua bastion, nên cấu hình `ansible_ssh_common_args` ở biến nhóm. Khi các máy cần jump host khác nhau, đặt biến ở nhóm tương ứng hoặc từng host. Nếu dự án quản lý thông tin kết nối qua `group_vars`/`host_vars`, giữ cùng một quy ước tránh khai báo chồng chéo giữa inventory, SSH config và dòng lệnh.

### Chạy playbook qua bastion

Ví dụ `verify.yml`:

```yaml
---
- name: Xác nhận kết nối qua bastion
  hosts: app
  gather_facts: false

  tasks:
    - name: Kiểm tra SSH và Python trên máy đích
      ansible.builtin.ping:

    - name: Đọc hostname của máy đích
      ansible.builtin.command: hostname
      register: remote_hostname
      changed_when: false

    - name: Hiển thị hostname
      ansible.builtin.debug:
        var: remote_hostname.stdout
```

Chạy:

```bash
ansible-playbook -i inventory.ini verify.yml --syntax-check
ansible-playbook -i inventory.ini verify.yml
```

Kết quả mong đợi: tác vụ `ping` trả về `pong` và hostname thuộc **máy đích nội bộ**, không phải bastion. Với playbook thay đổi cấu hình, hãy kiểm tra inventory, phạm vi host, cú pháp, và sử dụng `--check --diff` khi module hỗ trợ trước khi áp dụng vào sản xuất. `--check` không thể mô phỏng hoàn toàn mọi module nên cần xem xét kết quả theo từng tác vụ.

## 6. Bảo mật khi dùng bastion

### Xác minh khóa máy chủ (host key)

Khóa **host** dùng để xác định danh tính của máy SSH server; nó khác với private key của người dùng. Khi kết nối qua `ProxyJump`, SSH client cần xác minh khóa của cả **bastion** lẫn **máy đích**. Các khóa máy chủ đã được tin cậy thường được lưu trong `~/.ssh/known_hosts` trên control node.

Với `StrictHostKeyChecking yes`, lần đầu kết nối có thể dừng lại vì khóa của host chưa có trong `known_hosts`. Trước khi thêm khóa, cần lấy **fingerprint đáng tin cậy** qua kênh độc lập, chẳng hạn từ hệ thống cấp phát máy hoặc quản trị viên hạ tầng, rồi so sánh với khóa được công bố. Không coi kết quả `ssh-keyscan` đơn lẻ là bằng chứng máy chủ đúng vì lệnh đó chỉ thu thập khóa qua mạng.

Nếu có khóa máy chủ ở tệp đã được xác minh:

```bash
# Ví dụ kiểm tra fingerprint của một public host key đã nhận tin cậy
ssh-keygen -lf trusted_host_key.pub
```

Không tắt `StrictHostKeyChecking` hoặc gán `UserKnownHostsFile=/dev/null` chỉ để vượt lỗi. Khi khóa máy chủ thay đổi, cần xác minh nguyên nhân thay đổi trước khi cập nhật `known_hosts`.

### Giảm quyền truy cập của bastion

Bastion là điểm truy cập có ảnh hưởng lớn tới toàn mạng nội bộ. Các biện pháp cần phối hợp với đội vận hành hạ tầng gồm:

- Chỉ cho phép những người dùng hoặc hệ thống CI được cấp quyền SSH vào bastion; bảo vệ khóa riêng và cân nhắc MFA/cơ chế xác thực theo chính sách.
- Chỉ cho bastion kết nối tới **đúng các subnet, host và cổng** phục vụ quản trị; giới hạn `AllowTcpForwarding` và `PermitOpen` theo nhu cầu tại máy chủ SSH khi có thể.
- Ghi log, theo dõi và thu hồi quyền định kỳ; tài khoản bastion không mặc nhiên có quyền `sudo` trên máy đích.
- Ưu tiên tách khóa giữa bastion và máy đích, tránh lưu private key trên bastion, và không bật agent forwarding khi không cần.
- Giữ chính sách kiểm tra host key. Ansible Vault giúp mã hóa dữ liệu bí mật trong dự án nhưng không thay thế cơ chế quản trị SSH key, host key hoặc quyền vào bastion.

**Điểm mấu chốt:** `ProxyJump` tạo tuyến kết nối; quyền thao tác trên máy đích vẫn do SSH user, khóa xác thực và cấu hình quyền của **chính máy đích** quyết định.

## 7. Chẩn đoán lỗi theo từng lớp

Nên bắt đầu bằng SSH trước, sau đó mới kiểm tra Ansible. Cách này giúp tách sự cố mạng/SSH khỏi sự cố module hoặc Python.

| Hiện tượng | Vị trí/nguyên nhân có thể | Bước kiểm tra |
| --- | --- | --- |
| `ssh bastion-prod` bị timeout | Control node chưa tới được bastion, cổng/tường lửa/DNS sai | Kiểm tra DNS, cổng 22, tuyến mạng và rule cho phép đến bastion. |
| SSH vào bastion được nhưng tới máy đích timeout | Bastion không tới được `10.10.10.20:22` hoặc máy đích không chạy SSH | Kiểm tra firewall/route giữa bastion và đích, dịch vụ SSH và địa chỉ đích. |
| `channel 0: open failed: administratively prohibited` | SSH server bastion chặn TCP forwarding hoặc `PermitOpen` không cho đích/cổng này | Đề nghị quản trị viên bastion kiểm tra chính sách forward và phạm vi được cấp quyền. |
| `Permission denied (publickey)` | Sai user/key hoặc public key chưa được cấp trên bastion hay máy đích | Xác định lỗi xảy ra ở chặng nào bằng `ssh -vvv`, kiểm tra `User`, `IdentityFile` và authorized keys. |
| `Too many authentication failures` | SSH client thử quá nhiều khóa từ agent | Kiểm tra `IdentitiesOnly yes` và chỉ rõ đúng `IdentityFile`. |
| `Host key verification failed` | Chưa tin cậy host key hoặc khóa khác với bản đã lưu | Xác minh fingerprint bằng nguồn đáng tin trước khi sửa `known_hosts`. |
| `ssh app-prod-01` chạy nhưng Ansible không kết nối | Inventory dùng `ansible_host` khác alias, sai biến user/key hoặc plugin kết nối không đúng | Chạy Ansible `-vvv` và đối chiếu lệnh SSH với `ssh -G`/cấu hình đã kiểm thử. |
| SSH đăng nhập được nhưng `ansible.builtin.ping` thất bại | Python trên managed node thiếu/không tương thích hoặc interpreter sai | Dùng `ansible.builtin.raw` để kiểm tra lệnh không cần Python; cấu hình interpreter phù hợp nếu cần. |

Chuỗi chẩn đoán gợi ý:

```bash
# 1. Quan sát cấu hình OpenSSH đã áp dụng
ssh -G app-prod-01

# 2. Thử riêng bastion rồi đến máy đích
ssh bastion-prod 'hostname'
ssh -vvv app-prod-01 'hostname'

# 3. Kiểm tra inventory và lệnh SSH do Ansible tạo
ansible-inventory -i inventory.ini --list
ansible -i inventory.ini app -m ansible.builtin.ping -vvv

# 4. Nếu SSH đã thông nhưng Python trên đích có vấn đề:
ansible -i inventory.ini app -m ansible.builtin.raw -a 'command -v python3'
```

Module `ansible.builtin.raw` gửi lệnh thô qua kết nối và không yêu cầu Python trên máy đích; nhờ vậy có thể tách tình trạng SSH thông với lỗi môi trường thực thi module. Nếu bastion SSH được nhưng không thể chuyển tiếp, sửa phiên `venv` của Ansible trên control node sẽ không giải quyết nguyên nhân mạng.

## 8. Thực hành và tiêu chí đánh giá

Giả sử bạn có hai máy đích `app-prod-01` (`10.10.10.20`) và `app-prod-02` (`10.10.10.21`), chỉ bastion được phép SSH tới chúng.

1. Tạo SSH config cho bastion và cả hai máy đích; chọn user và key theo đúng quyền được cấp.
2. Dùng `ssh -G` xác nhận `proxyjump` được áp dụng. Sau khi xác minh host key, dùng `ssh app-prod-01 'hostname'` và tương tự với máy thứ hai.
3. Tạo inventory nhóm `app` với hai alias và chạy `ansible -i inventory.ini app -m ansible.builtin.ping`.
4. Chuyển sang cách khai báo IP bằng `ansible_host` và `ansible_ssh_common_args`; kiểm tra lại đường kết nối bằng `-vvv`.
5. Giải thích vì sao không nên chép private key máy đích lên bastion, vì sao `ssh-keyscan` cần xác minh fingerprint và vì sao `--check` chưa đủ để bảo đảm mọi playbook không thay đổi gì.

Bạn hoàn thành bài khi có thể kết nối từ control node tới máy nội bộ qua bastion bằng alias, chạy được `ansible.builtin.ping`, phân biệt lỗi SSH với lỗi Python/module, và mô tả được cách kiểm tra danh tính máy chủ cùng giới hạn quyền của bastion.

## Tài liệu tham khảo

- [OpenSSH ssh_config — ProxyJump và cấu hình host](https://man.openbsd.org/ssh_config): cú pháp và quy tắc chọn tùy chọn cấu hình.
- [OpenSSH ssh — tùy chọn -J](https://man.openbsd.org/ssh): cách SSH kết nối qua jump host.
- [Ansible — SSH connection plugin](https://docs.ansible.com/ansible/latest/collections/ansible/builtin/ssh_connection.html): `ansible_ssh_common_args`, các tùy chọn kết nối SSH.
- [Ansible — Inventory](https://docs.ansible.com/ansible/latest/inventory_guide/intro_inventory.html): tổ chức nhóm/host và biến inventory.
