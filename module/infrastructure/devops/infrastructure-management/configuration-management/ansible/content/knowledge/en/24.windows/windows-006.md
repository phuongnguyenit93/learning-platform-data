# Thực hiện `become` trên Windows với cơ chế phù hợp

## 1. Mục tiêu và bối cảnh

Trên Linux, người quản trị Ansible thường dùng `become: true` cùng `sudo` để chạy tác vụ cần quyền cao hơn. **Windows không có cơ chế `sudo` tương đương cho Ansible**: khi kết nối Windows qua WinRM, phương thức `become` phù hợp là **`runas`** (`ansible.builtin.runas`). Ansible tạo một tiến trình Windows với token của tài khoản được chỉ định thông qua API hệ thống. Hành vi này chịu ảnh hưởng bởi User Account Control (UAC), quyền đăng nhập, loại token và các giới hạn của phiên WinRM.

Ví dụ, Ansible kết nối thành công tới máy Windows bằng tài khoản thuộc nhóm `Administrators`, nhưng một lệnh quản trị chạy trong phiên WinRM vẫn gặp `Access is denied`. Trên Windows, **thuộc nhóm Administrators không bảo đảm mọi tiến trình tự động có token quản trị đầy đủ**. Trong trường hợp thích hợp, chạy task dưới ngữ cảnh `runas` có thể tạo token `High` hoặc cho phép sử dụng API mà phiên WinRM thông thường bị hạn chế. Ngược lại, nếu tài khoản kết nối chỉ là người dùng thường, `become` không phải cơ chế vượt quyền để biến họ thành Administrator.

Sau bài học, bạn sẽ có thể:

- Cấu hình `become: true`, `become_method: runas`, `become_user` và mật khẩu riêng khi cần.
- Phân biệt tài khoản kết nối WinRM, tài khoản chạy task, UAC và mức đặc quyền của token.
- Dùng `ansible.windows.win_whoami` xác minh token trước khi làm thay đổi hệ thống.
- Chọn `runas` thông thường, `SYSTEM`, `batch` hoặc `new_credentials` theo đúng mục đích.
- Xử lý lỗi `Access is denied`, thiếu quyền logon, `seclogon` và vấn đề truy cập file share mà không làm suy yếu bảo mật Windows.

Các ví dụ dùng một **Windows lab đã được quản trị viên cho phép**, controller Ansible chạy trên Linux và kết nối `ansible_connection: winrm`. Mật khẩu trong bài được **tham chiếu qua biến Vault**, không có bí mật thật được nhúng trong playbook. Các ví dụ chỉnh sửa trạng thái máy chỉ nên chạy sau khi đã xác nhận quyền và tập host đích.

## 2. `become` trên Windows khác gì Linux?

| Tiêu chí | Linux/Unix thông dụng | Windows qua WinRM |
|---|---|---|
| Plugin thường dùng | `sudo` | `runas` |
| Tài khoản mặc định khi become | Thường là `root` | **Phải chỉ định `become_user`** |
| Tài khoản kết nối có thể là user thường? | Có thể, nếu chính sách `sudo` cho phép | Với `runas` trên Windows, tài khoản kết nối **phải đã là Administrator** |
| Cơ chế cấp quyền | `sudoers`, UID/GID, PAM... | Windows access token, group membership, UAC, logon rights |
| Ngữ cảnh thực thi | Tiến trình dưới UID khác hoặc quyền root | Tiến trình dưới token/logon session do `runas` tạo |
| Tác dụng khác của become | Đổi user hoặc nâng quyền | Đổi user, lấy token đầy đủ và tránh một số hạn chế phiên WinRM |
| Kiểm chứng quyền | `id`, `whoami`, kiểm tra UID | `ansible.windows.win_whoami`, integrity label, group/privileges |

Ở Windows, ba directive thường gặp là:

```yaml
become: true
become_method: runas
become_user: 'LAB\ansible_ops'
```

`become: true` là công tắc bật; **chỉ đặt `become_user` không tự bật become**. `runas` là tên become plugin của Ansible, không phải lời gọi trực tiếp tới lệnh `runas.exe`; plugin sử dụng Windows API trong module handler và không dùng tùy chọn `become_exe`.

Các thuộc tính có thể được khai báo tại play, task hoặc bằng biến inventory:

| Directive tại play/task | Biến tương ứng | Ý nghĩa |
|---|---|---|
| `become: true` | `ansible_become: true` | Bật become |
| `become_method: runas` | `ansible_become_method: runas` | Chọn plugin Windows |
| `become_user: ...` | `ansible_become_user: ...` | Tài khoản chạy task |
| `become_flags: ...` | `ansible_become_flags: ...` | Kiểu logon, cách tải profile, credentials mạng |
| — | `ansible_become_password` | Mật khẩu tài khoản đích, nếu phương thức cần |

Biến kết nối có thể có độ ưu tiên khác directive trong play; nên kiểm tra cấu hình hiệu lực khi kết quả bất ngờ. Đừng đặt `become: true` cho mọi task nếu chỉ một số task cần đặc quyền.

## 3. Điều kiện để `runas` hoạt động

Ansible không tự tạo quyền quản trị. Với kết nối WinRM và `become_method: runas`, cần hiểu các điều kiện sau:

1. **Tài khoản dùng để kết nối đã là thành viên nhóm Administrators trên host.** Việc kết nối WinRM thành công bằng một tài khoản không có đặc quyền không cho phép Ansible dùng `runas` để tự nâng tài khoản đó lên Administrator.
2. **Dịch vụ Secondary Logon (`seclogon`) phải đang chạy** để cơ chế `runas` hoạt động. Chính sách bảo mật hoặc cấu hình máy có thể vô hiệu hóa dịch vụ này.
3. **Tài khoản `become_user` phải có quyền đăng nhập phù hợp** với `logon_type` được dùng và không bị policy chặn. Ví dụ, `interactive` yêu cầu quyền logon tương ứng; account bị `Deny log on locally` có thể thất bại.
4. **Để lấy token đầy đủ, tài khoản kết nối cần quyền `SeDebugPrivilege`.** Mặc định, các thành viên Administrators thường có quyền này; nếu bị GPO hoặc chính sách bảo mật loại bỏ, `runas` có thể không tạo được token quản trị đầy đủ.
5. **Controller phải có các collection, thư viện và phương thức kết nối đúng.** `ansible.builtin.runas` thuộc `ansible-core`; module `ansible.windows.win_whoami` thuộc collection `ansible.windows` và cần cài nếu môi trường chưa có.

```bash
# Trên Ansible controller (Linux), kiểm tra môi trường
ansible --version
ansible-doc -t become ansible.builtin.runas
ansible-galaxy collection list

# Chỉ khi chưa có ansible.windows trong môi trường được quản lý
ansible-galaxy collection install ansible.windows
```

Trong CI/CD nên **ghim phiên bản collection** trong `requirements.yml`, sau đó cài đúng phiên bản đã kiểm thử; lệnh cài trực tiếp ở trên chỉ minh họa khâu chuẩn bị ban đầu. Không nên sửa UAC hoặc cấp quyền hệ thống rất mạnh chỉ để cho một bài thử chạy được. Trước tiên cần xác minh tài khoản, token, `seclogon` và quyền logon.

## 4. Kết nối Windows lab và giữ credentials ngoài mã

Giả sử tổ chức có một máy Windows dành cho lab:

```text
windows-lab/
├── inventory.yml
├── group_vars/
│   └── windows/
│       ├── main.yml
│       └── vault.yml          # được mã hóa bằng Ansible Vault
└── check_become.yml
```

Inventory chọn nhóm Windows rõ ràng:

```yaml
# inventory.yml
---
all:
  children:
    windows:
      hosts:
        win-lab-01:
          ansible_host: 192.0.2.50
```

`192.0.2.50` thuộc dải IP dùng cho ví dụ tài liệu, phải thay bằng địa chỉ host thật. Ví dụ kết nối dùng WinRM qua HTTPS và xác thực NTLM cho môi trường lab không triển khai Kerberos:

```yaml
# group_vars/windows/main.yml
---
ansible_connection: winrm
ansible_port: 5986
ansible_winrm_scheme: https
ansible_winrm_transport: ntlm
ansible_user: 'LAB\ansible_ops'
ansible_password: '{{ vault_winrm_password }}'

# Chỉ chọn plugin và danh tính; bật become cho từng task cần thiết.
ansible_become_method: runas
ansible_become_user: '{{ ansible_user }}'
ansible_become_password: '{{ vault_winrm_password }}'
```

Tài khoản `LAB\ansible_ops` là tên minh họa; cần thay theo domain và tài khoản được cấp quyền ở lab. Cấu hình WinRM HTTPS **phải dùng certificate được controller tin cậy**; không tắt xác minh chứng chỉ chỉ để vượt lỗi TLS. Trong domain, Kerberos thường phù hợp hơn NTLM khi môi trường hỗ trợ; chọn transport theo chính sách của tổ chức. Không dùng `ansible_connection: ssh` hoặc mặc định plugin Linux rồi kỳ vọng ví dụ `runas` WinRM hoạt động y hệt; support còn phụ thuộc connection plugin và phiên bản Ansible.

Tạo tệp Vault chứa `vault_winrm_password` mà không viết mật khẩu vào Git ở dạng rõ:

```bash
# Tạo file mã hóa, nhập biến qua editor do Vault mở
ansible-vault create group_vars/windows/vault.yml
```

Nội dung **bên trong trình soạn thảo Vault** có dạng `vault_winrm_password: <mật khẩu thực>`; tệp lưu xuống đĩa là bản mã. Cấp quyền Vault password qua prompt hoặc nguồn secret an toàn trong CI. Không tạo file plaintext chứa password rồi mới đưa vào repository. Nếu dùng tài khoản `become_user` khác tài khoản kết nối, khai báo **biến secret khác** cho `ansible_become_password` và giới hạn quyền giải mã tương ứng.

Kiểm tra tập host trước khi kết nối:

```bash
ansible-inventory -i inventory.yml --graph
ansible-playbook -i inventory.yml check_become.yml --list-hosts
```

## 5. Kiểm tra token trước và sau `become` bằng `win_whoami`

`ansible.windows.win_whoami` trả về tên account, loại phiên đăng nhập, integrity label, nhóm và privileges của **tiến trình đang chạy**. Đây là phương pháp quan sát tốt hơn việc chỉ nhìn xem tác vụ trả `ok` hay `failed`.

```yaml
# check_become.yml
---
- name: Kiểm tra token Windows trước khi đổi cấu hình
  hosts: windows
  gather_facts: false

  tasks:
    - name: Xem token của phiên WinRM ban đầu
      ansible.windows.win_whoami:
      become: false
      register: before_token

    - name: Xem token khi dùng runas với tài khoản kết nối
      ansible.windows.win_whoami:
      become: true
      become_method: runas
      become_user: '{{ ansible_user }}'
      register: after_token

    - name: So sánh tên tài khoản, loại đăng nhập và integrity label
      ansible.builtin.debug:
        msg:
          - 'Trước: {{ before_token.account.account_name }} | {{ before_token.label.account_name }} | {{ before_token.logon_type }}'
          - 'Sau: {{ after_token.account.account_name }} | {{ after_token.label.account_name }} | {{ after_token.logon_type }}'
```

Chạy với inventory lab và Vault password được cấp phép:

```bash
ansible-playbook -i inventory.yml check_become.yml --syntax-check
ansible-playbook -i inventory.yml check_become.yml --ask-vault-pass
```

Mẫu trên **chỉ đọc thông tin token**, không thay đổi cấu hình Windows. Nếu muốn xem chi tiết, kiểm tra các trường của kết quả `win_whoami` như `groups`, `privileges`, `rights`, `logon_type` và `token_type`; cần hạn chế lưu output chi tiết ở môi trường nhạy cảm vì nó tiết lộ thông tin về tài khoản và quyền.

| Giá trị thường thấy trong `label.account_name` | Diễn giải |
|---|---|
| `Medium Mandatory Level` | Token mức Medium, thường chưa có quyền quản trị đầy đủ |
| `High Mandatory Level` | Token mức High, có thể dùng quyền quản trị đã được cấp |
| `System Mandatory Level` | Token của ngữ cảnh SYSTEM (mức đặc quyền hệ thống rất cao) |

Không suy ra mọi quyền chỉ từ một label: kiểm tra cả `groups`, `privileges`, trạng thái `SeDebugPrivilege` và hành vi task thực tế. Một privilege có giá trị `disabled` trong token có thể là quyền **đã được cấp nhưng chưa bật** tại thời điểm đo; không đồng nghĩa quyền đó bị xóa khỏi tài khoản.

## 6. Cách phổ biến: `runas` với chính tài khoản đăng nhập

Một tình huống điển hình là tài khoản kết nối đã thuộc nhóm Administrators nhưng phiên WinRM gặp hạn chế UAC hoặc những API không cho phép trong network logon. Khi đó `become_user` **có thể bằng chính `ansible_user`**.

```yaml
- name: Tạo thư mục quản trị trong Windows lab
  ansible.windows.win_file:
    path: 'C:\ProgramData\AnsibleLab'
    state: directory
  become: true
  become_method: runas
  become_user: '{{ ansible_user }}'
```

Task tạo thư mục là ví dụ idempotent: nếu thư mục đã tồn tại đúng trạng thái, chạy lại thường không gây thay đổi. Hãy chỉ dùng lab cho phép ghi vào `C:\ProgramData`. Cũng có thể gắn `become` ở mức `block` khi có vài tác vụ quản trị liên tiếp:

```yaml
tasks:
  - name: Xác minh quyền truy cập thông thường
    ansible.windows.win_whoami:
    register: ordinary_token

  - name: Các thao tác cần runas
    become: true
    become_method: runas
    become_user: '{{ ansible_user }}'
    block:
      - name: Kiểm tra token đặc quyền
        ansible.windows.win_whoami:

      - name: Đảm bảo có thư mục của bài lab
        ansible.windows.win_file:
          path: 'C:\ProgramData\AnsibleLab'
          state: directory
```

`block` là cách nhóm các tác vụ dùng chung đặc quyền; những task nằm ngoài block vẫn chạy theo ngữ cảnh kết nối mặc định. Phạm vi nhỏ giúp dễ review, vì chạy tất cả task với quyền quá cao khiến lỗi cấu hình có ảnh hưởng lớn hơn.

## 7. Dùng một tài khoản khác để chạy tác vụ

`become_user` không bắt buộc trùng `ansible_user`. Khi cần chạy lệnh dưới một **tài khoản ứng dụng hoặc domain account đã được cấp quyền**, có thể khai báo:

```yaml
- name: Quan sát token của tài khoản vận hành được ủy quyền
  ansible.windows.win_whoami:
  become: true
  become_method: runas
  become_user: 'LAB\app_operator'
  vars:
    ansible_become_password: '{{ vault_app_operator_password }}'
  register: operator_token
  no_log: true
```

`vault_app_operator_password` phải được cấp qua Vault hoặc secret manager. `no_log: true` giúp tránh đưa thông tin tài khoản và token vào log playbook; vẫn phải bảo vệ file Vault, biến môi trường, callback plugins và các kết quả bị debug ở task khác. Tài khoản kết nối WinRM **vẫn cần thuộc Administrators** để cơ chế `runas` hoạt động, dù tài khoản đích `app_operator` có thể có quyền khác nhau tùy tác vụ. Cấp quyền tối thiểu cho tài khoản đích theo nhu cầu thực tế.

### Trường hợp không khai báo mật khẩu `become_user`

Trong một số điều kiện, Ansible có thể tạo token mà **không cần password của tài khoản đích** bằng cách nhân bản một logon session sẵn có hoặc dùng cơ chế Windows **S4U**. Điều này không có nghĩa tài khoản đích là tài khoản đặt mật khẩu rỗng.

Các điều kiện chủ yếu: tài khoản kết nối thuộc `BUILTIN\Administrators`, có `SeDebugPrivilege`; tài khoản đích có `SeBatchLogonRight` hoặc `SeNetworkLogonRight`. Khi Ansible phải sử dụng S4U, token thường chỉ dùng được tài nguyên **trên máy cục bộ**, không có credentials để truy cập tài nguyên mạng khác. Vì vậy, với tác vụ cần SMB/UNC hoặc tài nguyên domain, ưu tiên cung cấp credentials hợp lệ theo cơ chế được phép thay vì kỳ vọng session không password truy cập mạng được.

Một account **thật sự không có password** là tình huống khác, thường yêu cầu sửa policy Windows và tạo rủi ro không cần thiết; không dùng account mật khẩu rỗng để giải quyết lỗi become.

## 8. `become_user: SYSTEM`: khi nào thực sự cần?

Windows có những **service accounts** nội bộ như `System`, `NetworkService` và `LocalService`. Ansible hỗ trợ chúng trong `runas`; không cần cung cấp mật khẩu cho các account đặc biệt này. Ví dụ kiểm tra ngữ cảnh SYSTEM trên máy thử nghiệm:

```yaml
- name: Xem token dưới tài khoản SYSTEM của Windows lab
  ansible.windows.win_whoami:
  become: true
  become_method: runas
  become_user: SYSTEM
  register: system_token
```

`SYSTEM` (`NT AUTHORITY\SYSTEM`) có đặc quyền cực cao trên máy cục bộ. Nó chỉ nên dùng cho tác vụ đã xác minh thực sự cần service-account token; nhiều tác vụ quản trị thông thường có thể dùng tài khoản Administrator với token High. Chạy một role cấu hình không được kiểm thử dưới SYSTEM có thể thay đổi các vùng hệ thống nằm ngoài dự kiến.

Không áp dụng `logon_type=new_credentials` hoặc các `become_flags` dành cho tài khoản người dùng thông thường lên `SYSTEM`/`LocalService`/`NetworkService`. Khi truy cập tài nguyên mạng, các service account có mô hình định danh và quyền khác người dùng domain; SYSTEM trên domain-joined host thường sử dụng danh tính tài khoản máy tính đối với dịch vụ mạng phù hợp, **không mặc nhiên dùng được tài nguyên của một người dùng khác**.

## 9. `become_flags` và các loại đăng nhập Windows

`runas` cho phép chỉ rõ `become_flags` dưới dạng những cặp `key=value` cách nhau bởi khoảng trắng. Hai key quan trọng là `logon_type` và `logon_flags`.

| `logon_type` | Ý nghĩa | Khi cân nhắc |
|---|---|---|
| `interactive` (mặc định) | Tạo phiên tương tự đăng nhập cục bộ, vượt nhiều giới hạn network logon của WinRM | Tác vụ cài đặt, Windows Update API, DPAPI hoặc cần token người dùng |
| `batch` | Tạo phiên kiểu batch như scheduled task | Account không được phép interactive logon nhưng được cấp quyền batch phù hợp |
| `new_credentials` | Giữ danh tính/quyền local của caller nhưng dùng credentials được chỉ định khi truy cập mạng | Kết nối SMB/UNC bằng account mạng khác; dùng thêm `logon_flags=netcredentials_only` |
| `network` | Phiên kiểu network logon, thiếu cached credentials | Trường hợp riêng cần giữ mô hình network logon, không thường dùng để tránh giới hạn WinRM |
| `network_cleartext` | Network logon có credentials dùng cho tài nguyên mạng | Chỉ khi mô hình bảo mật và nhu cầu đã được đánh giá |

Các cờ `logon_flags` gồm `with_profile` (mặc định: tải user profile) và `netcredentials_only` (dùng credentials đích cho kết nối ra mạng). Mỗi loại logon đòi hỏi quyền thích hợp; ví dụ account bị policy từ chối interactive logon có thể dùng `logon_type=batch` **nếu** đã có quyền batch, không phải bằng cách bỏ qua policy.

### Ví dụ: chỉ đổi sang batch cho task phù hợp

```yaml
- name: Kiểm tra token dưới batch logon đã được cấp quyền
  ansible.windows.win_whoami:
  become: true
  become_method: runas
  become_user: 'LAB\batch_operator'
  become_flags: logon_type=batch
  vars:
    ansible_become_password: '{{ vault_batch_operator_password }}'
  no_log: true
```

Nếu user không có `SeBatchLogonRight` hoặc bị deny batch logon theo GPO, tác vụ vẫn có thể thất bại. Không sửa quyền hệ thống một cách tùy tiện trước khi hỏi người quản trị chính sách Windows.

### Ví dụ: đọc file SMB bằng credentials mạng khác

Một task `win_copy` với `remote_src: true` lấy tệp từ đường dẫn có thể truy cập **bởi host Windows**, không phải từ đường dẫn cục bộ của Ansible controller. Muốn xác thực tới share dưới một domain account khác, có thể dùng `new_credentials`:

```yaml
- name: Sao chép tệp đã được phê duyệt từ file share vào lab
  ansible.windows.win_copy:
    src: '\\fileserver.lab.local\packages\agent.msi'
    dest: 'C:\ProgramData\AnsibleLab\agent.msi'
    remote_src: true
  become: true
  become_method: runas
  become_user: 'LAB\share_reader'
  become_flags: logon_type=new_credentials logon_flags=netcredentials_only
  vars:
    ansible_become_password: '{{ vault_share_reader_password }}'
  no_log: true
```

Đoạn trên **chỉ có thể chạy** khi share, file và tài khoản thực tồn tại và đã được cấp quyền đọc; đây là ví dụ minh họa, không nên dùng nguyên địa chỉ. Với `new_credentials`, quyền truy cập **trên host cục bộ không được nâng thành quyền của `share_reader`**; đó là chế độ dùng credentials khác **chỉ cho kết nối outbound**. Thư mục đích phải được tạo trước bằng tác vụ có quyền phù hợp và mọi kết nối SMB phải đáp ứng chính sách bảo mật mạng. Không ghi mật khẩu SMB vào `vars` ở dạng chuỗi rõ.

Nếu đơn giản cần truy cập share bằng danh tính đăng nhập hiện tại, có thể xem xét Kerberos với delegation hoặc CredSSP trong phạm vi được phép; đây là quyết định xác thực kết nối, khác với `become` và có rủi ro ủy quyền thông tin xác thực cần được đánh giá riêng.

## 10. Vì sao lỗi quyền xuất hiện dù tài khoản đã là Administrator?

### UAC và token giới hạn

UAC có thể tạo token với integrity level thấp hơn cho một phiên đăng nhập quản trị. Khi chạy lệnh bằng phiên WinRM, module có thể thiếu quyền thực thi API quản trị hoặc không thể sử dụng một số cơ chế hệ thống. Kiểm tra `win_whoami` **trước và sau** `become` sẽ cho biết `High` có xuất hiện sau runas hay không.

### Giới hạn riêng của WinRM

WinRM tạo session không tương tác và có các giới hạn, ví dụ truy cập Windows Update API (WUA), DPAPI hoặc tài nguyên mạng mà không có credential delegation. Một số installer chạy bình thường trên console nhưng thất bại trong phiên WinRM. `become` với `runas` và logon type phù hợp có thể thay đổi ngữ cảnh để vượt các giới hạn **nếu** quyền và credentials đáp ứng điều kiện.

### Kiểm tra Secondary Logon service

Nếu `runas` báo lỗi liên quan dịch vụ Secondary Logon, kiểm tra dịch vụ `seclogon` trên host trước khi chạy lại. Qua Ansible có thể **đọc** thông tin dịch vụ bằng:

```yaml
- name: Xem trạng thái dịch vụ Secondary Logon
  ansible.windows.win_service_info:
    name: seclogon
  register: seclogon_status

- name: Báo trạng thái dịch vụ
  ansible.builtin.debug:
    msg: '{{ seclogon_status.services | default([]) }}'
```

Với môi trường sử dụng GPO hoặc hardening, hãy phối hợp đội quản trị để xác định trạng thái được phép của dịch vụ. Không tự đổi policy hoặc khởi chạy dịch vụ bị cấm chỉ để thử vượt lỗi quyền.

## 11. Chẩn đoán theo triệu chứng

| Triệu chứng | Khả năng thường gặp | Cách xử lý đúng hướng |
|---|---|---|
| `Missing become_user` hoặc task cố dùng `root` | Quên đặt `become_user` cho Windows | Chỉ định Windows account rõ ràng và `become_method: runas` |
| Task kết nối được nhưng `become` thất bại | Account kết nối không thuộc Administrators; `seclogon` không chạy | Xác minh nhóm Administrators và Secondary Logon; không giả định `runas` nâng quyền tài khoản thường |
| Sau become vẫn không có quyền admin | Token vẫn Medium, thiếu `SeDebugPrivilege`, UAC/policy hạn chế | So sánh `win_whoami` trước/sau và kiểm tra group, privileges, policy |
| `The user has not been granted the requested logon type` | Tài khoản bị từ chối hoặc chưa có quyền interactive/batch phù hợp | Chọn loại logon được cấp phép; phối hợp quản trị GPO, tránh tắt các biện pháp bảo vệ |
| `Access is denied` khi truy cập share SMB | WinRM không ủy quyền credentials, token S4U chỉ dùng tài nguyên local | Dùng credentials mạng hợp lệ với `new_credentials` hoặc cấu hình delegation được cho phép |
| Lệnh console hoạt động, WinRM không hoạt động | Bị giới hạn network logon, API WUA/DPAPI, non-interactive session | Dùng `runas` với `interactive` đúng điều kiện; xác minh khả năng của ứng dụng/installer |
| `ansible.windows.win_whoami` không tìm thấy | Thiếu collection `ansible.windows` hoặc sai collection path | Kiểm tra `ansible-galaxy collection list`, requirements và môi trường controller |
| `new_credentials` không cho phép sửa file hệ thống | Cờ chỉ đổi network credentials, không nâng quyền local | Dùng admin token thích hợp cho sửa local; tách task truy cập share và task cài đặt |
| Thêm password vào inventory vẫn lỗi | Mật khẩu sai, account bị khóa, policy logon hoặc session quyền hạn không đúng | Kiểm tra event log được cấp quyền, tài khoản, transport, Vault và token |
| Chạy ổn ở lab nhưng CI thất bại | Cấu hình WinRM, Vault key, collection, GPO hoặc danh tính CI khác | Chuẩn hóa môi trường controller, inventory, credentials và kiểm tra task `win_whoami` trong job được phép |

Nếu lỗi thực sự phát sinh, tăng mức verbose Ansible có chọn lọc để xem thông báo kết nối và token, nhưng không in mật khẩu hoặc dữ liệu nhạy cảm vào log. Các thuộc tính `ansible_password`, `ansible_become_password` phải được quản lý qua Vault hay secret manager. `no_log: true` giúp bảo vệ output task có secrets, nhưng không thay thế chính sách lưu log và bảo mật máy controller.

## 12. Quy trình kiểm tra trước khi áp dụng cấu hình Windows trên nhiều máy

Hãy dùng chuỗi bước nhất quán dưới đây:

```mermaid
flowchart TD
    A[Chọn đúng inventory Windows] --> B[Kiểm tra host và WinRM TLS]
    B --> C[Kiểm tra tài khoản kết nối thuộc Administrators]
    C --> D[Kiểm tra seclogon và quyền logon]
    D --> E[Đọc token trước và sau runas]
    E --> F{Đạt quyền mong đợi?}
    F -->|Không| G[Phân tích GPO token và credentials]
    F -->|Có| H[Check mode và thử trên host lab]
    H --> I[Triển khai từng batch]
    I --> J[Kiểm tra kết quả và event logs]
```

Lệnh kiểm tra cơ bản trên controller:

```bash
# Bước chỉ đọc: kiểm tra host được chọn và cú pháp
ansible-inventory -i inventory.yml --graph
ansible-playbook -i inventory.yml check_become.yml --list-hosts
ansible-playbook -i inventory.yml check_become.yml --syntax-check

# Chạy bài kiểm tra token trên máy lab được phép
ansible-playbook -i inventory.yml check_become.yml --ask-vault-pass
```

Khi triển khai role thật, nên dùng `--limit win-lab-01` trước, rồi mở rộng tới nhóm Windows staging và production theo từng đợt. Có thể đặt `serial: 1` trong play quản trị để chỉ thay đổi một host mỗi batch. `--check` hữu ích khi module hỗ trợ check mode nhưng **không bảo đảm mô phỏng chính xác installer, reboot, token của mọi task và các tương tác Windows API**. Cần thử nghiệm trên máy lab tương đồng và có rollback phù hợp.

Hạn chế bật become cả play nếu hầu hết task chỉ đọc thông tin. Với các task cần thay đổi cài đặt hệ thống, đặt `become` theo task hoặc block và gắn `tags` rõ ràng; tách credential của production và chỉ cấp cho những pipeline đã được phê duyệt.

## 13. Bài tập thực hành có kiểm soát

### Bài 1 — Phân biệt login token và token của runas

Tạo `inventory.yml`, `group_vars/windows/main.yml`, Vault và `check_become.yml` như ví dụ. Sử dụng một Windows lab có quyền quản trị hợp lệ và dịch vụ WinRM cấu hình an toàn. Chạy playbook kiểm tra token, ghi lại `account_name`, `label.account_name`, `logon_type` trước và sau become. Giải thích vì sao cùng tên tài khoản có thể có token khác nhau.

### Bài 2 — Bật become đúng phạm vi

Tạo một play có task `win_whoami` bình thường, một block `become: true` chứa `win_whoami` và `win_file` tạo `C:\ProgramData\AnsibleLab`. Chạy lần thứ nhất và lần thứ hai, quan sát việc task tạo thư mục có tiếp tục báo `changed` hay không. Không ghi vào đường dẫn hệ thống khác khi chưa được phép.

### Bài 3 — Đọc lỗi chính xác

Giả sử tài khoản WinRM chỉ thuộc nhóm `Users` nhưng playbook khai báo `become_user: Administrator`. Hãy dự đoán task `runas` có hoạt động hay không. **Đáp án:** không thể dùng `runas` để nâng một tài khoản kết nối Windows bình thường; phải dùng kết nối đã có quyền Administrator theo cơ chế được cấp phép.

### Bài 4 — Chọn phương thức cho tình huống cụ thể

Với ba yêu cầu sau, chọn phương thức và giải thích: (a) sửa registry cục bộ bằng admin token; (b) đọc tệp SMB qua một domain account riêng; (c) chạy tác vụ dịch vụ chỉ có thể thực hiện dưới SYSTEM. **Gợi ý:** (a) `runas` với admin account và kiểm tra token High; (b) `runas` với `new_credentials` + `netcredentials_only` và credentials được bảo vệ; (c) `become_user: SYSTEM` khi đúng là yêu cầu được phê duyệt.

## 14. Các điểm cần nhớ

- Windows sử dụng `runas` thay vì `sudo`; luôn đặt `become_user` khi bật become trên Windows.
- `runas` **không** biến tài khoản WinRM thường thành Administrator; tài khoản kết nối cần có quyền quản trị từ trước.
- Kiểm chứng kết quả bằng `ansible.windows.win_whoami`, đặc biệt các trường label, groups, privileges và logon type.
- `seclogon`, `SeDebugPrivilege` và quyền logon ảnh hưởng trực tiếp khả năng có token mong đợi.
- `new_credentials` dùng credentials khác cho **kết nối mạng outbound**, không tăng quyền local.
- SYSTEM có đặc quyền rất cao; chỉ dùng khi cần, không đặt mặc định cho cả playbook.
- Mật khẩu kết nối và become phải được bảo vệ bằng Vault/secret manager; không nhúng trực tiếp vào YAML plaintext.
- Chọn đúng inventory, kiểm tra `--list-hosts`, thử trên lab và triển khai theo batch trước khi vận hành nhiều máy Windows.

## Tài liệu tham khảo chính thức

- [Ansible — Understanding privilege escalation: become (Windows)](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_privilege_escalation.html#become-and-windows): điều kiện `runas`, kiểm tra token, service accounts, S4U và các logon flags.
- [Ansible — ansible.builtin.runas become plugin](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/runas_become.html): tham số, biến môi trường, quyền và dịch vụ `seclogon`.
- [Ansible — ansible.windows.win_whoami](https://docs.ansible.com/projects/ansible/latest/collections/ansible/windows/win_whoami_module.html): cấu trúc kết quả token, label, privileges và rights.
- [Ansible — Managing Windows hosts](https://docs.ansible.com/projects/ansible/latest/os_guide/intro_windows.html): WinRM, PSRP, module Windows và giới hạn network logon.
- [Ansible — Windows Remote Management](https://docs.ansible.com/projects/ansible/latest/os_guide/windows_winrm.html): TLS, NTLM/Kerberos, delegation và giới hạn WinRM.
- [Ansible — Protecting sensitive variables with Vault](https://docs.ansible.com/projects/ansible/latest/vault_guide/vault.html): tạo, chỉnh sửa và sử dụng secrets trong Ansible.
