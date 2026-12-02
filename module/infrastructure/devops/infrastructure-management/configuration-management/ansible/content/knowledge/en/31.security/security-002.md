# Bảo vệ SSH key, become credential và khóa giải mã Vault

Trong tự động hóa cấu hình hạ tầng bằng Ansible, một playbook không chỉ quyết định **thay đổi gì** mà còn cần xác định **ai được phép kết nối, ai có quyền thực hiện thay đổi đặc quyền và ai được giải mã bí mật**. Ba loại bí mật thường gặp là **SSH private key**, **become credential** (mật khẩu hoặc cơ chế nâng quyền) và **Ansible Vault password/key**. Chúng có mục đích khác nhau, phạm vi cấp quyền khác nhau và phải được bảo vệ ở nhiều thời điểm: khi lưu trữ, khi truyền tới controller, trong lúc job chạy, trong log, trong artifact và khi xoay vòng hoặc thu hồi.

Bài học thuộc chương **Bảo mật** của module Ansible. Nội dung liên kết inventory, SSH, playbook, roles, biến Jinja2, Vault, kiểm tra thay đổi trước khi chạy, CI/CD và vận hành nhiều host nhất quán. Mục tiêu là thiết lập quy trình mà **playbook có thể tái lập nhưng không cần để lộ private key, sudo password hay Vault password trong Git, command line hoặc log**.

Sau bài học, bạn có thể:

- Phân biệt ba loại credential và thiết lập mô hình quyền tối thiểu cho từng loại.
- Bảo vệ SSH private key, xác thực danh tính máy chủ và kiểm soát SSH agent trong controller/CI.
- Quy định rõ thời điểm dùng `become`, cách cung cấp mật khẩu nâng quyền an toàn và cách tránh lạm dụng root.
- Mã hóa dữ liệu bằng Vault, bảo vệ khóa giải mã, sử dụng `--vault-id` và tách khóa theo môi trường.
- Thiết kế inventory/role/playbook và quy trình chạy thử không vô tình đưa bí mật vào log, `--diff` hay artifact.
- Lập kế hoạch luân chuyển khóa, thu hồi quyền và ứng phó sự cố lộ credential.

## 1. Ba loại credential không thể thay thế cho nhau

| Loại | Được dùng ở đâu? | Dùng để làm gì? | Nếu bị lộ |
| --- | --- | --- | --- |
| **SSH private key** | Controller hoặc môi trường job khi mở kết nối SSH | Chứng minh danh tính tài khoản SSH với host đích | Kẻ khác có thể đăng nhập tới những host tin khóa đó, tùy các biện pháp kiểm soát còn lại |
| **Become credential** | Lúc Ansible thực hiện privilege escalation trên host đã kết nối | Cho phép dùng `sudo`, `su` hoặc cơ chế nâng quyền phù hợp | Kẻ có quyền kết nối có thể tăng đặc quyền ngoài phạm vi dự kiến |
| **Vault password/key** | Controller hoặc job dùng để giải mã nội dung Ansible Vault | Mở file/biến bí mật được mã hóa ở trạng thái lưu trữ | Những file Vault được bảo vệ bằng khóa đó có thể bị giải mã |

Ví dụ: người dùng `automation` dùng SSH key để vào máy Linux với quyền thường; task cần ghi `/etc/example-app` dùng `become: true`; file Vault chứa token ứng dụng và, nếu chính sách yêu cầu, một biến mật khẩu sudo. **SSH key không tự động cho phép trở thành root; Vault password không phải là mật khẩu SSH hoặc mật khẩu sudo.**

```mermaid
flowchart TD
    G["Git: playbook + file Vault đã mã hóa"] --> C["Ansible controller / CI / AWX"]
    K["SSH key từ kho credential"] --> C
    V["Vault key từ secret store"] --> C
    C --> D["Giải mã biến cần thiết trong runtime"]
    C --> S["SSH tới user automation"]
    S --> B{"Task có cần đặc quyền?"}
    B -- "Không" --> T["Chạy tác vụ với quyền user"]
    B -- "Có" --> P["become / sudo theo chính sách"]
    D --> T
    D --> P
    P --> R["Thay đổi file, package, service"]
    T --> R
```

Sơ đồ là mô hình luồng quyền, không có nghĩa mọi secret sau khi giải mã đều phải được truyền lên host. Một số secret chỉ được controller dùng (chẳng hạn Vault password), còn secret ứng dụng có thể cần được đặt trong file trên host với quyền truy cập hạn chế.

### Quy tắc cốt lõi

1. **Tách credential theo mục đích**: Git/SCM, SSH tới host, sudo/become, Vault và token ứng dụng là những quyền khác nhau.
2. **Tách theo môi trường**: development, staging và production không dùng chung credential chỉ để tiện vận hành.
3. **Tách người sở hữu và phạm vi**: credential của CI không mặc nhiên có cùng quyền như credential của quản trị viên con người.
4. **Không lưu dạng rõ trong mã nguồn**: đặc biệt trong `inventory`, `group_vars`, `host_vars`, `ansible.cfg` hoặc các commit cũ.
5. **Giảm tối đa khả năng quan sát secret**: không đặt vào command line, log, diff, screenshot, output debug hoặc artifact CI.
6. **Có khả năng thu hồi**: mỗi credential phải có chủ sở hữu, phạm vi, quy trình xoay vòng và điểm hủy bỏ.

## 2. Bảo vệ SSH private key: từ khi sinh đến khi thu hồi

SSH key pair có hai thành phần:

- **Public key**: được đưa vào `authorized_keys` hoặc cơ chế quản lý định danh host để cho phép đăng nhập.
- **Private key**: phải ở phía người dùng/controller/runner được ủy quyền. Không chép private key lên host chỉ để host “biết mình là ai”.

Với controller Linux/Unix, ví dụ tạo key dành riêng cho môi trường lab:

```bash
ssh-keygen -t ed25519 -a 100 \
  -f "$HOME/.ssh/ansible_lab_ed25519" \
  -C "ansible-lab-automation"
```

Hãy đặt **passphrase phù hợp** khi được hỏi và bảo vệ passphrase riêng. Tùy yêu cầu FIPS hoặc chính sách mật mã của tổ chức, loại key được phép có thể khác; không tự ép Ed25519 trên môi trường không hỗ trợ.

Sau khi tạo:

```bash
chmod 700 "$HOME/.ssh"
chmod 600 "$HOME/.ssh/ansible_lab_ed25519"
ssh-keygen -y -f "$HOME/.ssh/ansible_lab_ed25519" \
  > "$HOME/.ssh/ansible_lab_ed25519.pub"
```

`ssh-keygen -y` trích public key từ private key (có thể yêu cầu passphrase). Nó **không phải bước bắt buộc** vì `ssh-keygen` thông thường đã tạo file `.pub` khi sinh cặp khóa. Chỉ dùng khi cần tái tạo public key một cách có chủ đích.

Quyền `0600` ngăn các user khác đọc private key qua quyền POSIX thông thường, nhưng **không chống được root, malware, backup không bảo vệ hoặc việc nội dung bị chép vào log**. Với runner trên Windows, quyền truy cập được kiểm soát bằng ACL phù hợp chứ không sao chép các lệnh `chmod` máy Linux theo máy móc.

### Nơi nên và không nên lưu private key

| Vị trí | Đánh giá | Ghi chú |
| --- | --- | --- |
| Secret manager/KMS + cơ chế cấp ngắn hạn | Ưu tiên cho automation | Giới hạn danh tính runner và log truy cập |
| Credential store của AWX/Controller | Phù hợp khi quản lý job tập trung | Phân quyền Machine Credential và Organization |
| Private key file trên máy quản trị được kiểm soát | Có thể chấp nhận cho lab/vận hành | Passphrase, quyền file và quản lý thiết bị |
| SSH agent có thời hạn sống | Hữu ích để dùng khóa mà không nhập lại passphrase nhiều lần | Bảo vệ socket và không forward bừa bãi |
| Repository Git, kể cả private repo | Không nên | Lịch sử commit, fork và clone mở rộng phạm vi rò rỉ |
| Docker image/CI artifact/log | Không nên | Có thể lưu dài hạn, nhân bản và khó thu hồi |
| Shared filesystem không phân quyền | Không | Nhiều tiến trình/user có thể đọc khóa |

**Mã hóa một SSH private key bằng Vault rồi commit lên Git** không phải lựa chọn mặc định tốt hơn secret manager. Ngay cả khi mã hóa lúc lưu, job vẫn cần giải mã key để sử dụng và phải xử lý vòng đời file tạm, quyền, log và truy cập. Nếu tổ chức chủ động cho phép mô hình này, phải có quy trình review và phân quyền riêng.

### Không dùng chung một SSH key cho mọi host và môi trường

Tốt hơn là có cặp khóa riêng hoặc identity có quyền tương đương được phân phạm vi cho các nhóm host. Nếu cùng một key có thể đăng nhập vào cả development và production, một sự cố ở môi trường dev có thể làm tăng mức độ ảnh hưởng tới production.

Đối với user `automation` trên host, nên giới hạn quyền đăng nhập, chỉ cho phép mạng/controller cần thiết, thiết lập cơ chế thu hồi và ghi log theo chính sách. Khi có nền tảng SSH certificate ngắn hạn hoặc identity tập trung, có thể dùng thay cho key tĩnh dài hạn.

## 3. Xác thực host key: tránh kết nối nhầm máy

Bảo vệ private key chưa đủ. Ansible cũng phải **xác minh danh tính máy SSH đích**, để tránh cấp credential hoặc chạy tác vụ trên máy giả mạo.

OpenSSH thường lưu danh tính host đã tin tại `~/.ssh/known_hosts`. Trong `ansible.cfg` có thể bật kiểm tra:

```ini
[defaults]
host_key_checking = True
```

Ở controller Linux, có thể kiểm tra một mục đã lưu:

```bash
ssh-keygen -F 192.0.2.71 -f "$HOME/.ssh/known_hosts"
```

Địa chỉ `192.0.2.71` ở đây chỉ là IP minh họa. Với hệ thống thật, phải xác nhận hostname/IP đúng và **đối chiếu fingerprint host key qua một kênh đáng tin cậy**, ví dụ inventory quản trị được kiểm soát, console/metadata đã xác thực hoặc quy trình cấp máy. Lệnh `ssh-keyscan` chỉ lấy khóa mà một endpoint mạng cung cấp; bản thân nó **không chứng minh endpoint là máy đúng**.

Không dùng các cách sau như giải pháp lâu dài:

```ini
# Cấu hình thiếu an toàn: không áp dụng cho production
[defaults]
host_key_checking = False
```

Khi host được cài lại và host key thay đổi, hãy xác nhận nguyên nhân trước khi cập nhật `known_hosts`. Việc tự xóa khóa cũ và nhận khóa mới mà không kiểm chứng có thể che giấu tình huống kết nối tới host không đúng.

### SSH agent và agent forwarding

Trong phiên shell tương tác được phép, có thể nạp key vào agent:

```bash
eval "$(ssh-agent -s)"
ssh-add "$HOME/.ssh/ansible_lab_ed25519"
ssh-add -l
```

`ssh-add -l` hiển thị các identity được agent quản lý, không in private key. SSH agent giữ khả năng ký với khóa trong ngữ cảnh tiến trình; **bất kỳ tiến trình không đáng tin nào truy cập được socket của agent có thể lạm dụng khả năng xác thực**, dù không đọc được trực tiếp byte private key.

Bởi vậy, nên dùng agent/session ngắn hạn, tránh chia sẻ `SSH_AUTH_SOCK` với container hoặc job không đáng tin, tắt agent sau khi hoàn tất và **không bật SSH agent forwarding nếu không thật sự cần**. Agent forwarding làm tăng phạm vi tiến trình có thể yêu cầu agent ký; hãy ưu tiên thiết kế đường kết nối/bastion riêng được tổ chức cho phép.

## 4. Inventory nên tham chiếu identity, không nhúng bí mật

Một inventory cơ bản cho staging:

**`inventories/staging/hosts.yml`**

```yaml
---
all:
  children:
    app:
      hosts:
        stg-app-01:
          ansible_host: 192.0.2.71
      vars:
        ansible_connection: ssh
        ansible_user: automation
        ansible_become_method: sudo
```

Ví dụ chưa khai báo password hoặc private key. Controller có thể sử dụng identity đã được cung cấp bởi SSH agent/Machine Credential của AWX hoặc cấu hình kết nối được phê duyệt.

Nếu cần chỉ định file key trên controller, Ansible có tùy chọn:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/security-lab.yml \
  --private-key "$HOME/.ssh/ansible_lab_ed25519"
```

Tùy chọn `--private-key` chỉ tham chiếu **đường dẫn file trên controller**, không đưa nội dung khóa vào command line. Nhưng lệnh này vẫn có thể bị lưu trong lịch sử shell cùng đường dẫn; cần xem đường dẫn có tiết lộ thông tin nhạy cảm hay không.

Có thể đặt `ansible_ssh_private_key_file` trong inventory nếu tất cả controller có cùng đường dẫn được quản lý phù hợp, nhưng **đừng biến đường dẫn cá nhân của laptop thành hợp đồng bất biến của repository**. Với pipeline, tốt hơn là cung cấp SSH identity từ credential store, runner hoặc agent đã chuẩn bị.

Những thứ không nên làm:

```yaml
# Ví dụ sai: không nhúng secret trong inventory
ansible_password: "REAL_PASSWORD_HERE"
ansible_become_password: "REAL_SUDO_PASSWORD_HERE"
```

Trong thực tế, **ngay cả giá trị “mẫu” cũng không nên được thay bằng mật khẩu thật trong file không mã hóa**. Với mật khẩu cần thiết, dùng Vault/secret manager hoặc prompt tương tác theo mục 6–8.

## 5. Become không phải một kiểu kết nối mới

Ansible trước hết phải **kết nối được** tới host bằng account SSH/WinRM hoặc phương thức đã cấu hình. Sau đó, một số task có thể **nâng quyền** qua `become`.

Ví dụ role tạo file chỉ đọc ở `/etc/example-app`:

```yaml
- name: Bảo đảm thư mục ứng dụng tồn tại
  become: true
  become_user: root
  ansible.builtin.file:
    path: /etc/example-app
    state: directory
    owner: root
    group: root
    mode: "0755"
```

Tài khoản `automation` là danh tính SSH. `become_user: root` là danh tính chạy tác vụ đặc quyền. Việc kết nối thành công bằng SSH key **không có nghĩa** account đó có quyền sudo, và mật khẩu sudo **không dùng để đăng nhập SSH**.

### Ba cách điều khiển become

| Cách | Ví dụ | Khi nào phù hợp? |
| --- | --- | --- |
| Khai báo theo play | `become: true` ở play | Hầu hết task của play cần quyền nâng cao |
| Khai báo theo task/block | `become: true` chỉ với task tạo file ở `/etc` | Muốn giới hạn đặc quyền đúng nơi cần |
| Tham số dòng lệnh | `--become` hoặc `-b` | Chạy một playbook đã thiết kế cho cơ chế này từ CLI |

Ví dụ tránh nâng quyền không cần thiết:

```yaml
---
- name: Kiểm tra và cấu hình host bằng quyền phù hợp
  hosts: app
  gather_facts: false
  become: false

  tasks:
    - name: Kiểm tra kết nối thông thường
      ansible.builtin.ping:

    - name: Tạo thư mục chỉ root được phép quản lý
      become: true
      ansible.builtin.file:
        path: /etc/example-app
        state: directory
        owner: root
        group: root
        mode: "0755"
```

Một số module và thao tác cần nâng quyền để truy cập dữ liệu nhạy cảm hoặc sửa cấu hình. Đừng bật `become: true` ở toàn bộ play chỉ theo thói quen nếu nhiều task có thể chạy dưới user ít quyền.

**Lưu ý về sudoers:** các module Ansible có thể thực thi thông qua Python, temporary files hoặc cơ chế plugin; viết allowlist sudo chỉ cho một vài lệnh shell rồi giả định mọi module vẫn chạy có thể gây lỗi hoặc mở quyền không như dự kiến. Hãy thiết kế tài khoản triển khai và chính sách privilege escalation cùng đội hệ thống, kiểm thử chính xác các thao tác được phép và giới hạn inventory/host phù hợp.

## 6. Become password: prompt, Vault hay secret store?

Có ba hướng thường gặp:

### 6.1. Prompt tương tác với `--ask-become-pass`

Trên máy quản trị được phép, chạy:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/security-lab.yml \
  --ask-become-pass
```

Tùy chọn `--ask-become-pass` (viết ngắn `-K`) yêu cầu người vận hành nhập mật khẩu nâng quyền; không phải đưa mật khẩu vào lệnh. Điều này phù hợp cho lab và tác vụ tương tác, nhưng không phù hợp với job CI không có người nhập.

**Phân biệt:** `--ask-pass`/`-k` hỏi mật khẩu **kết nối SSH**, trong khi `--ask-become-pass`/`-K` hỏi mật khẩu **nâng quyền** sau kết nối. `--ask-vault-pass` hoặc `--vault-id ...@prompt` lại hỏi **khóa giải mã Vault**. Không dùng một loại prompt thay thế loại còn lại.

### 6.2. Biến `ansible_become_password` được giải mã từ Vault

Ansible có biến kết nối `ansible_become_password`, có thể lấy từ một secret Vault khác tên.

**`inventories/staging/group_vars/all/vars.yml`** — file không nhạy cảm:

```yaml
---
ansible_become_password: "{{ vault_staging_become_password }}"
```

**`inventories/staging/group_vars/all/vault.yml`** — file **phải được tạo bằng Vault và mã hóa trên đĩa**, trước khi commit:

```yaml
---
vault_staging_become_password: "<mật khẩu sudo do secret owner cấp>"
vault_staging_api_token: "<token thử nghiệm do secret owner cấp>"
```

Đoạn YAML thứ hai **chỉ minh họa nội dung logic trước khi mã hóa**; không tạo file plaintext chứa secret thật rồi commit. Ở mục 8 sẽ có lệnh tạo file mã hóa trực tiếp.

Khi inventory được nạp và Vault được mở khóa, biểu thức Jinja2 cung cấp giá trị cho `ansible_become_password` mà không cần nhập mật khẩu sudo riêng. Điều này yêu cầu khóa Vault ở phía controller và phải bảo vệ cả credential giải mã.

Không nên dùng đồng thời `--ask-become-pass` và biến `ansible_become_password` mà không hiểu mức ưu tiên: **biến Ansible có thể ghi đè lựa chọn CLI**, khiến mật khẩu thực tế khác giá trị vừa nhập.

### 6.3. Credential store/AWX hoặc identity không cần lưu password tĩnh

Trong pipeline và AWX/Automation Controller, ưu tiên cấp credential theo job qua hệ thống bí mật được phê duyệt. Nhiều môi trường dùng Machine Credential có thông tin become; một số hệ thống hỗ trợ cấp credential động/secret manager.

Với sudo không yêu cầu mật khẩu, vẫn phải tuân thủ **quyền tối thiểu**: nếu cho phép account `automation` chạy mọi lệnh như root trên mọi host, việc lộ SSH key đồng nghĩa rủi ro đặc quyền rất lớn. Một chính sách `NOPASSWD` quá rộng không phải cách “giải quyết bí mật” an toàn. Chỉ áp dụng cơ chế không mật khẩu khi đã đánh giá đặc quyền, phạm vi host, khả năng audit và biện pháp giảm thiểu khác.

## 7. Ansible Vault bảo vệ thứ gì và không bảo vệ thứ gì?

**Ansible Vault** giúp mã hóa file biến hoặc một giá trị bí mật để nội dung có thể được lưu trong repository/nguồn triển khai mà không xuất hiện ở dạng rõ.

Ví dụ một file `vault.yml` trong `group_vars` có thể chứa:

- `vault_staging_become_password`
- `vault_staging_api_token`
- Mật khẩu database hoặc thông số nhạy cảm khác cần cho role

**Vault mã hóa dữ liệu khi lưu trữ**. Nó không tự động bảo vệ:

- Password Vault dùng để mở file.
- Dữ liệu sau khi được giải mã trong memory của controller/job.
- File cấu hình chứa bí mật được render lên host đích.
- Thông tin secret bị lộ do task `debug`, `--diff`, log exception hoặc shell command.
- Bản sao plaintext đã từng commit vào Git trước khi mã hóa.

```mermaid
flowchart LR
    A["Git: file Vault encrypted"] --> B["Controller có Vault key"]
    B --> C["Giải mã biến trong runtime"]
    C --> D["Module / Jinja2 dùng secret"]
    D --> E["Host nhận cấu hình theo quyền file"]
    F["Secret store: Vault key"] --> B
    G["Job log / artifact"] -. "Không được chứa plaintext secret" .-> E
```

Vault password nên là **bí mật riêng** có độ mạnh và vòng đời quản lý độc lập. Dùng chính mật khẩu của tài khoản sudo làm Vault password tạo sự liên kết không cần thiết giữa hai lớp bảo vệ.

### File Vault và biến `!vault`

Ansible hỗ trợ nhiều cách mã hóa:

| Cách | Đặc điểm | Phù hợp |
| --- | --- | --- |
| **File mã hóa toàn bộ** | Nội dung file `vault.yml` trên đĩa không đọc được nếu chưa mở khóa | Tập hợp nhiều secret trong một môi trường |
| **Giá trị được mã hóa** (inline encrypted variable) | File YAML còn các biến thường, riêng giá trị nhạy cảm là block `!vault` | Chỉ một số field nhạy cảm giữa nhiều biến |
| **Secret manager bên ngoài** | Bí mật được truy xuất/cấp theo cơ chế của nền tảng | Nhu cầu truy cập động, audit và rotation tập trung |

Ví dụ khi muốn mã hóa một biến đơn lẻ, có thể dùng lệnh tương tác thay vì truyền secret làm tham số:

```bash
ansible-vault encrypt_string \
  --vault-id staging@prompt \
  --stdin-name vault_staging_api_token
```

Lệnh sẽ cần nhận secret từ **stdin** và mật khẩu Vault qua prompt; cách cung cấp stdin phải được thực hiện trên terminal/đường truyền được kiểm soát, tránh lưu secret vào shell history hoặc CI log. Output là cấu trúc YAML chứa `!vault` để đưa vào tệp biến phù hợp. Không dùng kiểu `ansible-vault encrypt_string 'REAL_SECRET'`, vì đối số có thể xuất hiện trong lịch sử shell hoặc danh sách tiến trình.

## 8. Tạo, kiểm tra và chỉnh sửa một file Vault đúng cách

Trong cấu trúc ví dụ, tạo file bí mật staging **trực tiếp dưới dạng được mã hóa**:

```bash
ansible-vault create \
  --vault-id staging@prompt \
  inventories/staging/group_vars/all/vault.yml
```

Khi editor được mở, nhập các biến bí mật được chủ sở hữu cấp:

```yaml
---
vault_staging_become_password: "<giá trị bí mật staging>"
vault_staging_api_token: "<giá trị token staging>"
```

**Các giá trị trong code block là placeholder.** Đừng dùng chính chúng làm credential. Sau khi lưu đúng cách qua Vault, nội dung file trên đĩa phải ở dạng mã hóa (thường có header `$ANSIBLE_VAULT;...`), không chứa YAML plaintext.

Để xem hoặc sửa, dùng:

```bash
# Chỉ xem khi có quyền và không ghi output vào log
ansible-vault view \
  --vault-id staging@prompt \
  inventories/staging/group_vars/all/vault.yml

# Chỉnh sửa nội dung với quy trình giải mã/tái mã hóa của Vault
ansible-vault edit \
  --vault-id staging@prompt \
  inventories/staging/group_vars/all/vault.yml
```

`ansible-vault view` sẽ **hiển thị plaintext vào terminal**, vì thế không dùng lệnh này trong CI job có log được giữ hoặc trong buổi chia sẻ màn hình không được kiểm soát. `edit` có thể tạo dữ liệu tạm theo editor hoặc môi trường hệ điều hành; lựa chọn editor đáng tin, đảm bảo quyền thư mục tạm và loại bỏ swap/backup plaintext theo chính sách.

Kiểm tra thông tin nhận dạng file ở mức tối thiểu (không giải mã):

```bash
head -n 1 inventories/staging/group_vars/all/vault.yml
```

Header giúp nhận diện định dạng Vault nhưng **không chứng minh secret đang được bảo vệ đúng key** hoặc người khác không thể giải mã nó. Cần kiểm soát password, file permission, lịch sử Git và quyền repository.

### Đừng chuyển plaintext sang Vault sau khi đã đẩy Git

Nếu mật khẩu từng tồn tại trong một commit, việc mã hóa ở commit mới **không xóa secret khỏi lịch sử, các clone hay artifact cũ**. Khi phát hiện, cần thu hồi/rotate mật khẩu, kiểm tra phạm vi lộ và xử lý repository history theo quy trình sự cố. Không tuyên bố an toàn chỉ vì file ở HEAD hiện đã được mã hóa.

## 9. `--vault-id` và tách khóa theo môi trường

`--vault-id` có dạng `label@source`, ví dụ:

```bash
# Nhập mật khẩu Vault của staging khi được hỏi
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/security-lab.yml \
  --vault-id staging@prompt

# Khi job cần mở file của hai miền bí mật riêng biệt
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/security-lab.yml \
  --vault-id staging@prompt \
  --vault-id shared@prompt
```

Trong đó:

- `staging` và `shared` là **nhãn vault ID** dùng để định danh nguồn khóa.
- `@prompt` yêu cầu nhập password từ terminal.
- Có thể dùng nguồn khóa khác được Ansible hỗ trợ, như đường dẫn file hoặc script client, khi được tổ chức cho phép.
- **Nhãn Vault ID không thay thế một chính sách cấp quyền**. Điều quan trọng là dùng **password khác nhau**, kiểm soát ai được cấp nguồn khóa, và kiểm tra chính sách khớp Vault ID của Ansible/controller nếu cần cách ly nghiêm ngặt.

Ví dụ sử dụng script lấy password qua hệ thống bí mật trong runner:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/security-lab.yml \
  --vault-id staging@/usr/local/bin/get-staging-vault-password
```

Đường dẫn này **chỉ minh họa interface của password client script**, không phải chương trình sẵn có. Script phải nhận quyền tối thiểu, lấy khóa qua secret store theo danh tính job, chỉ xuất mật khẩu cần thiết vào stdout, không ghi log hoặc echo thêm dữ liệu, và thất bại rõ ràng nếu không được cấp quyền. Không tạo script hardcode mật khẩu rồi commit vào Git.

### Vì sao không dùng một khóa Vault cho tất cả môi trường?

Một khóa dùng chung có thể giải mã secret của cả development và production. Khi runner dev hoặc người dùng dev bị lộ Vault key, rủi ro lan sang production.

Thiết kế tốt hơn:

```text
inventories/
├── development/
│   └── group_vars/
│       └── all/
│           └── vault.yml    # mã hóa bằng khóa dev
├── staging/
│   └── group_vars/
│       └── all/
│           └── vault.yml    # mã hóa bằng khóa staging
└── production/
    └── group_vars/
        └── all/
            └── vault.yml    # mã hóa bằng khóa production
```

Các file có thể nằm trong repo được phép, nhưng **password giải mã mỗi môi trường phải ở hệ thống bí mật riêng** và chỉ được cấp cho runner/Job Template tương ứng.

## 10. Playbook minh họa: dùng cả ba lớp quyền

Cấu trúc bài lab:

```text
ansible-security-lab/
├── ansible.cfg
├── playbooks/
│   ├── security-lab.yml
│   └── templates/
│       └── app-secret.json.j2
└── inventories/
    └── staging/
        ├── hosts.yml
        └── group_vars/
            └── all/
                ├── vars.yml
                └── vault.yml      # file được Ansible Vault mã hóa
```

**`ansible.cfg`**

```ini
[defaults]
host_key_checking = True
```

**`inventories/staging/hosts.yml`**

```yaml
---
all:
  children:
    app:
      hosts:
        stg-app-01:
          ansible_host: 192.0.2.71
      vars:
        ansible_connection: ssh
        ansible_user: automation
        ansible_become_method: sudo
```

**`inventories/staging/group_vars/all/vars.yml`**

```yaml
---
ansible_become_password: "{{ vault_staging_become_password }}"
```

**`inventories/staging/group_vars/all/vault.yml`** là file đã tạo bằng `ansible-vault create` ở mục 8, chứa hai biến bí mật minh họa.

**`playbooks/templates/app-secret.json.j2`**

```jinja2
{
  "environment": "staging",
  "api_token": {{ vault_staging_api_token | to_json }}
}
```

**`playbooks/security-lab.yml`**

```yaml
---
- name: Cấp cấu hình cho máy thử nghiệm an toàn
  hosts: app
  gather_facts: false
  become: false

  tasks:
    - name: Xác minh kết nối SSH với user không đặc quyền
      ansible.builtin.ping:

    - name: Tạo thư mục cấu hình bằng quyền root
      become: true
      ansible.builtin.file:
        path: /etc/example-app
        state: directory
        owner: root
        group: root
        mode: "0755"

    - name: Ghi file cấu hình chứa secret, không ghi vào job log
      become: true
      ansible.builtin.template:
        src: app-secret.json.j2
        dest: /etc/example-app/secret.json
        owner: root
        group: root
        mode: "0600"
      no_log: true
```

Ở đây:

1. **SSH private key** chứng thực account `automation` khi kết nối.
2. **Become credential** chỉ được sử dụng khi task cần ghi `/etc`.
3. **Vault password** ở controller giải mã `vault_staging_become_password` và `vault_staging_api_token`.
4. **`no_log: true`** hạn chế xuất nội dung của task chứa secret trong output Ansible.
5. **`mode: "0600"` và owner root** giảm số tiến trình/user có thể đọc secret sau khi file được tạo trên host.

**File đích là plaintext trên host.** Vault không tự mã hóa file `/etc/example-app/secret.json` sau khi render; nếu host bị truy cập đặc quyền hoặc backup không được bảo vệ, secret vẫn có thể bị đọc. Với ứng dụng thực tế, hãy xác định cơ chế nạp secret, quyền runtime, hệ thống secret manager và vòng đời file phù hợp.

Các IP và account chỉ là dữ liệu minh họa; không chạy lên production hoặc địa chỉ không thuộc quyền quản lý.

## 11. Chạy thử theo từng lớp bảo vệ

Từ thư mục gốc `ansible-security-lab/`, sau khi đã thay địa chỉ và cấu hình user/SSH key/host key bằng máy lab thật:

```bash
# Kiểm tra nhóm và phạm vi host
ansible-inventory -i inventories/staging/hosts.yml \
  --vault-id staging@prompt --graph

# Xem host nào được chọn mà chưa triển khai
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/security-lab.yml \
  --vault-id staging@prompt --limit stg-app-01 --list-hosts

# Kiểm tra cấu trúc playbook
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/security-lab.yml \
  --vault-id staging@prompt --syntax-check

# Mô phỏng trên đúng host thử nghiệm
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/security-lab.yml \
  --vault-id staging@prompt --limit stg-app-01 --check
```

Bài lab chứa template secret nên **không mặc định thêm `--diff`** vào toàn bộ job. Nếu cần xem diff của tác vụ không nhạy cảm, tách hoặc giới hạn diff theo thiết kế playbook; không đưa token vào artifact CI rồi hy vọng lọc lại sau.

Lệnh triển khai thật trên VM được phép:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/security-lab.yml \
  --vault-id staging@prompt \
  --limit stg-app-01 \
  --private-key "$HOME/.ssh/ansible_lab_ed25519"
```

Lệnh cuối **tạo/thay file ở `/etc/example-app` trên host đích**, nên chỉ dùng sau khi kiểm tra địa chỉ, fingerprint SSH, chính sách sudo và bí mật staging. Với agent/Controller cung cấp key, bỏ `--private-key` tương ứng.

### Vì sao hai lần prompt có thể xuất hiện?

Khi file SSH key được đặt passphrase, OpenSSH có thể cần hỏi **passphrase của private key**. Ansible đồng thời yêu cầu **Vault password** do `--vault-id staging@prompt`. Vì become password được lấy từ file Vault trong bài lab, không cần `--ask-become-pass`. Đó là hai loại bí mật khác nhau, do hai thành phần khác nhau sử dụng.

Nếu bạn bỏ cấu hình `ansible_become_password` từ inventory và muốn nhập sudo password bằng tay, có thể thêm `--ask-become-pass`. Khi đó sẽ có thêm prompt thứ ba, và cần bảo đảm không còn nguồn biến become password khác đang được ưu tiên.

### Hạn chế của check mode

`--check` không chứng minh một playbook hoàn toàn “không tác động”: khả năng mô phỏng phụ thuộc module, plugin và script tự viết; host vẫn có thể nhận kết nối và một số tác vụ đặc biệt được cấu hình chạy thật. Nếu thư mục đích chưa tồn tại, task template có thể bị skip/fail trong check mode. Vì thế phải thử thật trên máy lab đã được cho phép, sau đó chạy lại để kiểm tra idempotence và quyền file.

## 12. Giữ secret khỏi log, debug và artifact

### 12.1. `no_log: true` có phạm vi giới hạn

Ví dụ một task có secret:

```yaml
- name: Render cấu hình nhạy cảm
  ansible.builtin.template:
    src: secret.conf.j2
    dest: /etc/example-app/secret.conf
    owner: root
    group: root
    mode: "0600"
  become: true
  no_log: true
```

`no_log: true` giúp Ansible không in dữ liệu nhạy cảm của task vào output thông thường. Tuy nhiên nó **không che được** bí mật đã xuất hiện ở task khác, output của plugin ngoài, log của ứng dụng, file tạm do script tạo, command line hoặc artifact có quyền đọc quá rộng.

Không viết:

```yaml
# Sai: có thể làm lộ secret qua log
- name: In tất cả biến để kiểm tra
  ansible.builtin.debug:
    var: hostvars[inventory_hostname]
```

Không đưa mật khẩu trực tiếp vào CLI:

```bash
# Sai: không sử dụng mẫu này với secret thật
ansible-playbook site.yml -e 'ansible_become_password=REAL_PASSWORD'
```

Extra vars có mức ưu tiên cao và có thể vô tình ghi đè giá trị từ Vault. Command line có thể được ghi trong shell history hoặc quan sát qua cơ chế hệ thống. Dùng prompt/secret store/Vault thay vì biến bí mật dạng rõ trong `-e`.

### 12.2. Ansible Vault không tự xóa secret khỏi CI output

Nếu CI lưu `--diff`, `-vvv`, output callback, event artifacts hoặc file debug, dữ liệu nhạy cảm có thể bị phát tán. Những thao tác nên thực hiện trước khi bật lưu log:

- Rà soát task dùng `register`, `debug`, `failed_when` và output của module.
- Đặt `no_log` cho tác vụ thực sự xử lý plaintext secret.
- Không lưu bản dump toàn bộ inventory/hostvars.
- Chỉ lưu metadata cần thiết (commit, role/collection version, host scope, status) thay vì nội dung biến.
- Cấp quyền đọc artifact theo môi trường, đặt retention và kiểm tra các bản sao trên self-hosted runner.
- Xóa file tạm chứa secret đúng lúc; runner phải được dọn giữa các job.

Bất kỳ secret nào đã lọt vào log/artifact được chia sẻ phải được đánh giá là **có thể đã lộ**, không chỉ là một lỗi hiển thị.

## 13. Bảo vệ credential trong CI/CD và AWX/Controller

### 13.1. CI runner

Một pipeline triển khai thường cần ít nhất ba nguồn bí mật:

1. **Identity SSH** để kết nối host.
2. **Quyền sudo/become** tương ứng với tài khoản automation trên host.
3. **Vault password hoặc danh tính secret manager** để giải mã biến.

Không nên copy cả ba vào repository hoặc Docker image. Một mô hình tốt là runner/Job được cấp danh tính ngắn hạn, đọc những secret được phép, dùng trong runtime rồi thu hồi khi job kết thúc.

Ví dụ lệnh chạy khi runner đã được chuẩn bị một password-client script an toàn:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/security-lab.yml \
  --vault-id staging@/usr/local/bin/get-staging-vault-password \
  --limit stg-app-01
```

Ví dụ giả định **SSH identity đã được runner cấp riêng**. Script password-client cũng chỉ là interface minh họa, cần được triển khai trên runner đáng tin. Không commit script chứa mật khẩu hardcode, không in secret ra log và không đặt file khóa trong thư mục được upload làm artifact.

**Self-hosted runner** có rủi ro tích lũy credential, SSH agent socket hoặc file tạm từ job trước. Cần dọn workspace, cô lập job không tin cậy, kiểm soát quyền hệ điều hành và dùng runner tạm thời khi có thể. Không cho phép pull request từ nguồn không tin cậy tự ý thực thi mã trên runner có quyền vào production.

### 13.2. AWX/Automation Controller

Trong AWX/Automation Controller, có thể quản lý các loại credential qua giao diện và RBAC:

| Credential của Controller | Mục đích | Biện pháp |
| --- | --- | --- |
| **Machine** | SSH/WinRM tới host | Gắn đúng inventory/job, quyền chỉ cần thiết |
| **Vault** | Mở file Vault của môi trường | Khóa riêng cho staging/production, hạn chế quyền launch |
| **Source Control** | Lấy repository Git | Chỉ quyền đọc SCM, không dùng khóa deploy host |
| **Cloud/Custom Credential** | Lấy secret hoặc gọi API phù hợp | Phạm vi API nhỏ nhất, audit sử dụng |

**Không gộp quyền**: user có quyền sửa mã Git không nhất thiết được quyền launch Job Template production dùng Machine Credential có khả năng sudo. Quyền xem job output cũng cần được phân theo nhóm vì metadata host và lỗi module có thể chứa thông tin nhạy cảm.

Job template nên chọn đúng inventory, Execution Environment và các credential cần thiết; khi chạy production phải có bước kiểm tra phạm vi, phê duyệt và cơ chế audit phù hợp.

## 14. Quản lý quyền file, thời gian sống và đường truyền

Secret có nhiều điểm tiếp xúc trong vòng đời:

| Giai đoạn | Rủi ro | Cách giảm thiểu |
| --- | --- | --- |
| Tạo key | Key yếu hoặc key được sao lưu không kiểm soát | Thuật toán/policy được phê duyệt, passphrase và nơi lưu đúng |
| Lưu lâu dài | File bị copy vào Git hoặc backup | Secret manager, Vault, ACL và mã hóa backup |
| Cấp cho runner | Identity job có quyền quá rộng | Workload identity, thời hạn và quyền theo môi trường |
| Kết nối | SSH host giả mạo hoặc bị MITM | Xác minh host key, TLS và route đáng tin |
| Giải mã | Secret xuất hiện trong temp/memory | File tạm có quyền hạn chế, dọn sau job, không ghi log |
| Chạy tác vụ | Secret trong lệnh, env, diff hoặc stdout | Module/credential interface phù hợp, `no_log` khi cần |
| Ghi lên host | File plaintext bị đọc bởi user khác | Owner/mode/ACL, runtime identity, encrypted storage khi thích hợp |
| Lưu bằng chứng | Artifact chứa secret hoặc hostvars | Rà soát, RBAC, retention, không lưu raw secret |
| Thu hồi | Khóa cũ vẫn còn được tin | Xóa `authorized_keys`/quyền, rotate password và xác nhận chấm dứt quyền |

**Chuyển secret qua connection được mã hóa** không tự giải quyết mọi rủi ro. SSH/TLS bảo vệ dữ liệu trên đường truyền trong phạm vi cấu hình đúng, nhưng không bảo vệ secret khỏi controller đã bị chiếm quyền hoặc file plaintext đặt sai mode trên host đích.

## 15. Xoay vòng và thu hồi từng loại credential

### 15.1. SSH key

Một quy trình xoay key hạn chế gián đoạn:

1. Tạo identity mới theo chính sách, lưu private key ở kho an toàn.
2. Đưa public key mới vào tài khoản đích qua quy trình được phép, giữ khóa cũ hoạt động ngắn hạn.
3. Kiểm tra đăng nhập Ansible bằng identity mới trên host thử nghiệm.
4. Cập nhật CI/AWX Machine Credential và thử job.
5. Thu hồi public key cũ khỏi `authorized_keys` hoặc hệ thống SSH certificate/identity.
6. Kiểm tra key cũ không còn được chấp nhận; xóa bản sao và cập nhật audit theo chính sách.

Không xóa khóa cũ trước khi xác minh khóa mới, tránh khóa chính bạn khỏi các host. Với nhiều máy, triển khai theo từng đợt có kênh truy cập cứu hộ.

### 15.2. Become password/quyền sudo

Khi đổi mật khẩu sudo hoặc chính sách sudoers:

- Đồng bộ trước nguồn credential mới và thời điểm hiệu lực.
- Kiểm tra kết nối SSH riêng với thao tác nâng quyền.
- Xác nhận user automation có quyền thực hiện đúng những task đã được phê duyệt.
- Không nhầm đổi mật khẩu tài khoản với thay đổi `sudoers` hoặc khả năng dùng NOPASSWD.
- Rà soát audit và giới hạn phạm vi host khi quyền sudo thay đổi.

Khi phát hiện SSH key bị lộ, nếu tài khoản đó có sudo passwordless phạm vi rộng thì sự cố có thể đã vượt qua lớp SSH. Cần đánh giá lại cả đường nâng quyền và các credential khác có thể truy cập được sau khi đăng nhập.

### 15.3. Vault password

Khi cần thay khóa bảo vệ file Vault, Ansible hỗ trợ thao tác **rekey**. Ví dụ dạng lệnh tương tác:

```bash
ansible-vault rekey \
  --vault-id staging@prompt \
  --new-vault-id staging@prompt \
  inventories/staging/group_vars/all/vault.yml
```

Lệnh sẽ yêu cầu **khóa cũ và khóa mới** phù hợp với cách gọi. Sau rekey cần kiểm tra có thể giải mã bằng khóa mới, cập nhật secret store/CI/AWX, đồng bộ lịch chuyển đổi và thu hồi khóa cũ khi các file được chuyển hết.

**Rekey Vault không thay mật khẩu của dịch vụ nằm bên trong.** Nếu file Vault chứa API token đã bị lộ, phải **rotate token ở hệ thống cấp token**, cập nhật giá trị trong Vault và kiểm tra token cũ đã bị thu hồi. Thay Vault password một mình không vô hiệu hóa token cũ.

Nên lập danh sách file thuộc từng Vault ID và owner, tránh sót file cũ dùng khóa đã thu hồi. Nếu nhiều phiên bản repository vẫn chứa file được mã hóa bằng khóa cũ, chính sách lưu bản cũ và quản lý key phải được xem xét riêng.

## 16. Mô hình tấn công thường gặp và cách phòng tránh

| Tình huống | Hậu quả | Biện pháp |
| --- | --- | --- |
| Commit SSH private key vào Git | Key có thể bị clone và dùng để đăng nhập | Thu hồi key, phát hành key mới, xử lý lịch sử/backup |
| SSH host key checking bị tắt | Rủi ro kết nối nhầm host, MITM | Xác thực fingerprint, bật checking |
| Một Machine Credential được dùng cho mọi môi trường | Phạm vi ảnh hưởng lớn khi lộ | Credential riêng theo môi trường/vai trò |
| `NOPASSWD: ALL` cho tài khoản deploy trên nhiều host | Lộ SSH key có thể kéo theo quyền root | Chính sách đặc quyền tối thiểu và giám sát |
| Lưu become password rõ trong inventory | Lộ qua Git, file share, CI | Vault, prompt hoặc credential store |
| Vault password nằm trong repo cạnh file Vault | Mã hóa không còn ý nghĩa bảo vệ | Tách khóa sang secret store có RBAC |
| Chạy `--diff` cho template có token | Token xuất hiện trong log/artifact | `no_log`, không ghi diff nội dung nhạy cảm |
| `debug: var=hostvars` | In biến/secret ngoài ý muốn | Chỉ in metadata không nhạy cảm cần thiết |
| Secret truyền qua `-e password=...` | Lộ qua CLI và lịch sử | Prompt/secret manager/Vault |
| Dùng cùng Vault key cho dev và production | Lộ dev có thể giải mã prod | Tách khóa và quyền theo môi trường |
| Runner giữ file/agent socket sau job | Job khác có thể dùng lại credential | Ephemeral runner, cleanup, cô lập workload |
| Chỉ đổi Vault password sau khi API token lộ | Token cũ vẫn dùng được | Thu hồi token tại hệ thống nguồn, cập nhật Vault |

### Khi nghi ngờ credential đã bị lộ

1. **Khoanh vùng** loại credential, hệ thống và môi trường chịu ảnh hưởng.
2. **Ngăn tiếp tục sử dụng** theo quy trình xử lý sự cố, có thể tạm dừng job hoặc thu hồi quyền.
3. **Rotate/revoke ở nguồn thực**: SSH key, sudo credential, Vault password và token ứng dụng theo đúng quan hệ.
4. **Rà soát log và phạm vi**: CI artifacts, repository history, SSH/sudo audit, AWX job events và bản sao backup.
5. **Kiểm tra hệ thống đích** để xác định đã có truy cập trái phép hoặc thay đổi ngoài mong đợi hay chưa.
6. **Khôi phục vận hành** với credential mới, test trên phạm vi nhỏ rồi triển khai rộng.
7. **Lưu bằng chứng sự cố và cải thiện kiểm soát** để tránh tái diễn, không phát tán lại plaintext secret trong báo cáo.

Nếu một khóa đã nằm trong lịch sử Git, đừng chỉ xóa dòng đó ở commit hiện tại rồi coi secret không còn lộ. **Thu hồi và thay khóa** là bước ưu tiên; việc viết lại lịch sử, dọn cache và bản sao cần phối hợp với các chủ sở hữu hệ thống.

## 17. Checklist trước khi chạy Ansible trên nhiều máy

Trước một job staging hoặc production, xác nhận:

1. **Inventory/phạm vi:** `--list-hosts` và `--limit` chọn đúng host; không ghép nhầm dev/prod.
2. **Danh tính SSH:** key/tài khoản riêng cho môi trường, có owner, quyền lưu an toàn.
3. **Host trust:** fingerprint SSH đã được kiểm chứng, host key checking bật, không chấp nhận host mới tùy tiện.
4. **Quyền become:** chỉ bật trên task cần thiết; account có quyền sudo phù hợp, không phải root toàn diện nếu không cần.
5. **Vault:** file mã hóa đúng môi trường, key không nằm cùng repo hoặc artifact, Vault ID được đặt đúng.
6. **Dependency:** Ansible Core, roles, collections và inventory vars đã được kiểm tra phiên bản/nguồn.
7. **Tác vụ nhạy cảm:** không `debug` secret, không truyền password qua `-e`, cấu hình `no_log` phù hợp.
8. **Diff/log:** xem `--check` trong phạm vi hỗ trợ; chỉ bật `--diff` khi chắc chắn không lộ secret.
9. **Quyền file đích:** file secret có owner/group/mode/ACL phù hợp; tránh để lộ trong backup không kiểm soát.
10. **Runner/controller:** identity của job ngắn hạn, không chia sẻ SSH agent socket hoặc file tạm với tác vụ không tin cậy.
11. **Hậu kiểm:** xác nhận quyền truy cập, service/health và kết quả thực tế; không chỉ dựa vào task `ok`.
12. **Recovery:** có đường truy cập cứu hộ, lịch xoay key và phương án thu hồi khi job thất bại hoặc bị lộ.

Đây là checklist giảm rủi ro, **không phải cam kết** rằng chạy check mode đã loại bỏ hoàn toàn tác động hoặc mọi credential đã được bảo vệ tuyệt đối.

## 18. Bài tập thực hành

**Bài 1 — Phân biệt bí mật.** Liệt kê ba credential SSH private key, sudo/become password và Vault password. Với từng loại, xác định nơi dùng, ai được cấp, secret nào nó có thể mở và cách thu hồi.

**Bài 2 — SSH identity an toàn.** Trên VM Linux lab được cấp quyền, tạo cặp key riêng có passphrase, đặt quyền file và cấu hình tài khoản automation. Xác minh host fingerprint qua kênh đáng tin, rồi chạy `ansible.builtin.ping`. Không commit private key.

**Bài 3 — Become theo task.** Viết playbook có task `ping` không nâng quyền, task `file` tạo thư mục ở `/etc` với `become: true`. Quan sát kết quả nếu tài khoản không có sudo và giải thích vì sao kết nối SSH thành công chưa đủ.

**Bài 4 — Ba kiểu prompt.** Giải thích chức năng `--ask-pass`, `--ask-become-pass` và `--vault-id staging@prompt`. Với một VM lab, thử cấp đúng hai/ba lớp credential theo thiết kế mà không truyền secret trên command line.

**Bài 5 — File Vault tách theo môi trường.** Tạo hai file Vault riêng cho staging và development với giá trị giả lập; thử giải mã bằng đúng và sai password. Nêu vì sao nhãn Vault ID không thể thay cho chính sách cấp quyền và khóa riêng.

**Bài 6 — Secret và template.** Dùng cấu trúc mục 10 để render một file JSON thử nghiệm dưới quyền root. Xác nhận file có mode `0600`, không để token giả lập xuất hiện trong output job, và chạy lại để xem trạng thái idempotence.

**Bài 7 — Tìm điểm rò rỉ log.** Xem một playbook có `debug: var=hostvars[inventory_hostname]` và task template chứa token. Xác định nguy cơ với `--diff`, verbosity và artifact; sửa playbook để chỉ lưu bằng chứng không nhạy cảm.

**Bài 8 — Kịch bản xoay vòng.** Lập kế hoạch thay SSH key, Vault password và API token cho một nhóm host staging. Với mỗi loại, xác định thứ tự cấp mới, thử nghiệm, thu hồi cũ, dọn log và cách tránh mất kết nối.

### Câu hỏi tự đánh giá

1. SSH private key, become password và Vault password có thể dùng thay nhau không? Vì sao?
2. Vì sao `chmod 600` quan trọng nhưng chưa đủ bảo vệ private key?
3. Lệnh `ssh-keyscan` có tự xác minh danh tính máy SSH không?
4. `--ask-pass`, `--ask-become-pass` và `--vault-id ...@prompt` hỏi những loại secret nào?
5. Nếu user SSH đã đăng nhập được nhưng task `become: true` thất bại, cần kiểm tra những gì?
6. Vì sao không đặt `ansible_become_password` dạng rõ trong `group_vars`?
7. Vault bảo vệ bí mật khi lưu ở Git nhưng có tự bảo vệ file secret được render lên host không?
8. Vì sao bật `--diff` có thể nguy hiểm với template nhạy cảm, dù file nguồn được Vault mã hóa?
9. Khi rekey một file Vault chứa API token bị lộ, token cũ có tự bị vô hiệu hóa không?
10. Nếu job dùng cùng một key cho staging và production, mức ảnh hưởng của sự cố có thể tăng thế nào?
11. Vì sao `no_log: true` không phải giải pháp cho mọi kênh rò rỉ secret?
12. Những bằng chứng không nhạy cảm nào nên lưu để audit mà không cần xuất password hoặc private key?

## Ghi nhớ

- **SSH key xác thực kết nối**, **become credential nâng quyền** và **Vault password giải mã dữ liệu được bảo vệ**. Ba lớp phải có owner, phạm vi và vòng đời riêng.
- **SSH private key phải được giữ kín**, bảo vệ bằng passphrase, quyền file/secret manager và host-key verification; không đặt khóa trong Git hoặc artifact.
- **Become chỉ nên dùng khi cần**, với sudo/đặc quyền được kiểm soát, không mặc định chạy toàn bộ playbook dưới root.
- **Vault chỉ bảo vệ dữ liệu được mã hóa khi lưu trữ**; plaintext trong runtime, log, diff và file trên host vẫn cần bảo vệ.
- **Tách credential và Vault key theo môi trường**, kiểm soát runner/AWX RBAC, rà soát output trước khi lưu, và có quy trình rotate/revoke khi có sự cố.
- **Kết hợp inventory, kiểm tra kết nối, syntax/check mode, phân quyền file và health check** để vận hành hạ tầng bằng Ansible nhất quán mà không hy sinh bảo mật.
