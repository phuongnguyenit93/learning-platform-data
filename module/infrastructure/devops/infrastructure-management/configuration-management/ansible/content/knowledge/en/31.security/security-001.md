# Áp dụng quyền tối thiểu trên control node và managed node khi sử dụng Ansible

## 1. Vì sao quyền tối thiểu đặc biệt quan trọng với Ansible?

Ansible có thể tạo người dùng, sửa file hệ thống, cài package, thay đổi firewall, điều khiển dịch vụ và truy cập API cloud. Cùng một playbook có thể chạy trên hàng chục hoặc hàng trăm máy. Nếu tài khoản điều khiển, khóa SSH hoặc credential bị lộ, kẻ tấn công có thể lợi dụng chính khả năng tự động hóa này để mở rộng tác động rất nhanh.

**Nguyên tắc quyền tối thiểu (least privilege)** yêu cầu mỗi danh tính, chương trình và tác vụ chỉ được cấp **những quyền cần thiết**, với **phạm vi tài nguyên, thời gian và mục đích** phù hợp. Áp dụng nguyên tắc này không chỉ là thêm `become: false` vào playbook. Cần xem toàn bộ đường đi: người chạy job, control node, kho mã nguồn, execution environment, đường kết nối, tài khoản trên managed node, cơ chế nâng quyền, secrets, log và những API mà module gọi tới.

Bài học thuộc chương **Bảo mật** trong lộ trình làm chủ tự động hóa cấu hình hạ tầng bằng Ansible. Các kiến thức inventory, kết nối, playbook, module, Jinja2, roles, collections, Vault và kiểm tra thay đổi trước khi chạy được đặt trong một mô hình phân quyền nhất quán.

Sau khi học, bạn có thể:

1. Xác định **các danh tính và ranh giới tin cậy** từ người vận hành đến managed node.
2. Tách tài khoản SSH/WinRM, quyền `become`, Vault password và quyền sử dụng cloud API.
3. Thiết kế inventory và playbook chỉ nâng quyền ở những task thật sự cần.
4. Hiểu giới hạn của sudoers và vì sao `become: true` không phải một hàng rào bảo mật.
5. Giảm quyền của control node, runner CI và Automation Controller/AWX.
6. Kiểm tra quyền truy cập, chống rò rỉ bí mật và xử lý những lỗi phân quyền thường gặp.

> **Môi trường minh họa:** Các ví dụ Linux sử dụng host thử nghiệm Debian/Ubuntu có SSH và `sudo`; địa chỉ, hostname, tài khoản và đường dẫn khóa riêng là giả định. Không chạy các ví dụ có thể thay đổi hệ thống trên production khi chưa được cấp phép và kiểm thử.

## 2. Mô hình quyền và những điểm cần bảo vệ

```mermaid
flowchart TD
    U[Người dùng / CI / Controller] -->|Quyền chạy job| C[Control node / Execution Environment]
    R[Repository + collections + playbook] -->|Mã được phép thực thi| C
    S[Secret store / Ansible Vault] -->|Credential theo phạm vi| C
    C -->|SSH / WinRM với user riêng| H[Managed node]
    H -->|sudo / runas khi cần| P[Thao tác đặc quyền]
    C -->|Task local hoặc delegated| A[Cloud / Kubernetes / registry API]
    C --> L[Job output / cache / artifacts]
```

Trong sơ đồ có nhiều loại quyền **không được đánh đồng**:

| Quyền / danh tính | Mục tiêu | Nếu bị cấp quá rộng |
|---|---|---|
| Người được chạy job | Chọn playbook, inventory, branch và credentials | Có thể kích hoạt thao tác nguy hiểm trên nhiều máy |
| Tài khoản hệ điều hành của control node | Đọc mã, chạy Ansible, lưu khóa và log | Có thể đọc secrets, sửa playbook hoặc chiếm SSH agent |
| Tài khoản SSH/WinRM trên managed node | Kết nối và chạy module | Có thể đọc/sửa dữ liệu ngoài phạm vi ứng dụng |
| Quyền nâng cao `become` / sudo / runas | Thao tác được phép ở cấp quản trị | Có thể trở thành quyền root/Administrator rộng |
| Vault password | Giải mã dữ liệu Ansible Vault | Có thể đọc mọi secret được mã hóa bằng khóa tương ứng |
| Registry/cloud/API credential | Truy cập image, object storage, cloud hoặc cluster | Có thể thao tác lên tài nguyên không liên quan |
| Quyền xem job log và artifact | Quan sát và chẩn đoán job | Có thể đọc dữ liệu nhạy cảm đã vô tình được in ra |

**Ansible Vault mã hóa nội dung lưu trữ, không giới hạn quyền sử dụng secret sau giải mã.** Đồng thời, dùng SSH key không làm giảm quyền OS của tài khoản mà key cho phép đăng nhập; phải kiểm soát cả danh tính kết nối lẫn quyền trên host.

### Ba câu hỏi phải trả lời trước mỗi thay đổi

1. **Ai** được phép thực hiện? Ví dụ: một đội vận hành được phê duyệt, không phải mọi contributor có quyền mở pull request.
2. **Được làm gì trên tài nguyên nào?** Ví dụ: cấu hình `demo-app` trên staging, không phải sửa tài khoản root trên mọi host.
3. **Trong bao lâu và bằng cách nào kiểm chứng?** Ví dụ: credential ngắn hạn dùng trong job đã duyệt, có audit trail, thu hồi sau khi hoàn tất.

Đây là ba chiều của least privilege: danh tính, phạm vi và vòng đời quyền.

## 3. Phân quyền ở control node

Control node là nơi Ansible đọc inventory, giải quyết biến Jinja2, nạp roles/collections, gọi lookup plugins, giữ kết nối SSH và thường sử dụng credential để truy cập cloud API. Người có thể thay đổi mã chạy tại control node có thể tác động đến các nguồn bí mật mà job được cấp. Vì vậy phải **bảo vệ chính máy điều khiển trước khi bảo vệ từng managed node**.

### 3.1. Dùng tài khoản vận hành riêng, không mặc định chạy bằng root

- Tạo danh tính riêng cho automation trên control node hoặc chạy job trong môi trường đã cô lập. Không dùng tài khoản root cho mọi thao tác hàng ngày.
- Cấp quyền đọc project, khóa SSH, file cấu hình và cache cần thiết; không cho user khác tùy ý sửa thư mục mã mà job dùng.
- Giới hạn ai có quyền sửa playbook, inventory, roles, collection requirements và pipeline definition: những tệp này quyết định tác vụ được thực thi trên host đích.
- Chạy môi trường dùng chung với user/runner cô lập theo nhóm ứng dụng hoặc mức tin cậy; không dùng một workspace ghi được bởi tất cả project.

Ví dụ tạo quyền bảo vệ **một khóa SSH đã được cấp sẵn** trên Linux control node:

```bash
# Duong dan vi du; khong dua private key vao repository.
chmod 700 "$HOME/.ssh"
chmod 600 "$HOME/.ssh/ansible_deploy_ed25519"
```

Lệnh trên chỉ thiết lập quyền file ở control node; cần bảo vệ cả bản sao lưu, SSH agent, ổ đĩa và quyền quản trị của máy. Không ghi private key vào `group_vars`, `host_vars` hay secret trong workflow YAML. Nếu dùng SSH agent, giới hạn socket, thời gian sống của key và người có quyền sử dụng agent.

### 3.2. Xác thực danh tính máy đích

SSH mã hóa đường truyền nhưng cần xác minh đang kết nối **đúng máy**. Trong môi trường đã quản lý, chuẩn bị `known_hosts` hoặc SSH host CA đã được xác thực qua kênh tin cậy:

```ini
# ~/.ssh/config -- minh hoa tren control node
Host *.managed.example.test
    User ansible_deploy
    IdentityFile ~/.ssh/ansible_deploy_ed25519
    IdentitiesOnly yes
    StrictHostKeyChecking yes
    UserKnownHostsFile ~/.ssh/known_hosts
```

Đừng giải quyết lỗi host key bằng `StrictHostKeyChecking=no`, `ANSIBLE_HOST_KEY_CHECKING=False` hay tự động chấp nhận mọi key. `ssh-keyscan` chỉ thu thập public host key qua mạng; **bản thân kết quả chưa được xác thực**. Phải đối chiếu fingerprint với inventory hoặc nguồn quản trị đáng tin cậy trước khi đưa vào `known_hosts`.

### 3.3. Khóa các đường phụ thuộc và nội dung chạy

Playbook có thể chạy mã từ collection, lookup plugin, custom module hoặc `delegate_to: localhost`. Trên control node:

- Chỉ nạp dependency từ registry hoặc mirror được phép; ghim phiên bản và kiểm tra nội dung image Execution Environment.
- Giới hạn quyền sửa `ansible.cfg`, đường dẫn plugin/collection, script được gọi và CI workflow.
- Không chạy playbook từ pull request chưa được tin cậy trong job được cấp credential production.
- Hạn chế network egress của runner và không mount Docker socket, thư mục SSH hoặc cloud credentials vào job không cần.
- Theo dõi quyền đọc `ANSIBLE_CONFIG`, thư mục tạm và callback/log output.

Một container EE giúp ổn định dependencies, nhưng **không tự tạo ranh giới bảo mật** nếu container chạy privileged, có mount credential nhạy cảm hoặc người dùng có thể sửa image/entrypoint.

## 4. Managed node: danh tính đăng nhập khác quyền quản trị

Với Linux, mô hình phổ biến là một tài khoản kỹ thuật như `ansible_deploy` có SSH key riêng, còn thao tác hệ thống cần đặc quyền sử dụng sudo được cấp theo chính sách.

| Tác vụ | Quyền thông thường cần | Có nên dùng `become`? |
|---|---|---|
| Kiểm tra kết nối, đọc thông tin công khai | User SSH thông thường | Không |
| Ghi file trong thư mục user sở hữu | User SSH thông thường | Không |
| Tạo/sửa `/etc/demo-app` do root sở hữu | Root hoặc quyền quản trị được cấp phù hợp | Thường có |
| Cài package qua apt/dnf | Quyền quản trị package | Thường có |
| Điều khiển systemd system service | Quyền quản lý service theo policy | Thường có hoặc dùng cơ chế ủy quyền hẹp |
| Đọc private key hay file secret không thuộc ứng dụng | Không thuộc phạm vi triển khai thông thường | **Không cấp** |
| Thay đổi user, sudoers, firewall toàn máy | Quyền quản trị nhạy cảm | Chỉ qua quy trình được phê duyệt riêng |

Không bật `PermitRootLogin yes` chỉ vì Ansible cần sửa file root. Hãy dùng user kết nối riêng và cơ chế nâng quyền đã đánh giá. Không nên chia sẻ cùng một khóa SSH toàn bộ production và staging nếu ranh giới bảo mật yêu cầu tách.

### Tạo user triển khai và cấp quyền đúng cách

Việc tạo tài khoản kỹ thuật ban đầu là một **bước bootstrap được quản trị viên thực hiện** hoặc một role provisioning chạy bằng credential riêng. Ví dụ sau minh họa các thuộc tính cần hướng tới, **không phải lời khuyên chạy dưới chính user chưa tồn tại**:

```yaml
# Doan task bootstrap tren Linux lab, thuc thi boi admin duoc uy quyen.
- name: Create automation account without local password
  ansible.builtin.user:
    name: ansible_deploy
    shell: /bin/bash
    create_home: true
    password_lock: true
    state: present

- name: Install approved deployment public key
  ansible.posix.authorized_key:
    user: ansible_deploy
    key: "{{ approved_deploy_public_key }}"
    state: present
    manage_dir: true
```

Module `ansible.posix.authorized_key` thuộc collection **`ansible.posix`**, cần cài đúng phiên bản trên control node/EE. Biến `approved_deploy_public_key` chỉ chứa **public key** đã được xác nhận; private key không được chuyển lên host này. `password_lock: true` khóa xác thực mật khẩu Unix của tài khoản nhưng không thay thế cấu hình SSHD/chính sách cho phép đăng nhập bằng key, hay kiểm tra nền tảng PAM/identity provider.

Quản trị viên vẫn phải cấu hình giới hạn nhóm máy, user access, logging, account lifecycle và quyền sudo riêng. Không tự động tạo một user có mật khẩu rỗng rồi cho sudo toàn phần.

## 5. Inventory an toàn: khai báo kết nối, không khai bí mật

Ví dụ inventory YAML chứa tên nhóm và tham số kết nối, **không chứa password hoặc private key material**:

```yaml
# inventory/staging.yml
---
all:
  children:
    appservers:
      hosts:
        app01.managed.example.test:
          ansible_host: 192.0.2.10
        app02.managed.example.test:
          ansible_host: 192.0.2.11
      vars:
        ansible_connection: ssh
        ansible_user: ansible_deploy
        ansible_ssh_private_key_file: /secure/keys/staging-ansible-deploy
        ansible_become_method: sudo
```

Hai IP trên là địa chỉ dành cho tài liệu; đường dẫn khóa chỉ là **placeholder** phải thay bằng đường dẫn đã cấp quyền trong môi trường chạy Ansible. Khi dùng Controller/AWX hoặc CI runner, khóa có thể được cấp qua **Machine Credential** hoặc secret injection; không giả định đường dẫn khóa có sẵn trong container EE.

Không đặt `ansible_become: true` mặc định ở nhóm rộng nếu không cần. Một biến inventory `ansible_become` còn có thể ảnh hưởng thứ tự ưu tiên so với keyword của play; cần kiểm tra precedence của Ansible và tránh cấu hình mâu thuẫn. Đối với role có nhiệm vụ đặc quyền, cấu hình `become` minh bạch tại phạm vi task/block/play theo nhu cầu và kiểm tra kết quả chạy thực tế.

**Phân vùng inventory:** Tách staging/production, Linux/Windows, vùng mạng và nhóm có quyền đặc biệt. Không dùng một group `all` để cấp credential admin cho mọi máy nếu không thật sự cần. Inventory động từ cloud vẫn phải kiểm soát nguồn metadata, grouping, nhãn tài nguyên và danh tính cloud đang dùng để liệt kê hosts.

## 6. Quyền `become`: chỉ nâng đúng task cần quản trị

`become` là cơ chế **privilege escalation** của Ansible. Trên Linux thường dùng `sudo`, trên Windows có thể dùng `runas` nếu được môi trường hỗ trợ và cấu hình đúng. Các mức áp dụng gồm:

- `become: true` ở **play**: áp dụng làm mặc định cho tất cả task trong play, kể cả task không cần root.
- `become: true` ở **block**: áp dụng cho những task trong block, trừ khi bị ghi đè phù hợp với precedence.
- `become: true` ở **task**: làm rõ việc nâng quyền chỉ cho thao tác cụ thể; thường dễ review nhất khi số task đặc quyền ít.
- `become: false`: thể hiện rõ tác vụ không yêu cầu nâng quyền, đặc biệt khi chạy `delegate_to: localhost` hoặc task đọc metadata.

Ví dụ một play chạy bằng user SSH bình thường và chỉ dùng sudo để ghi file hệ thống:

```yaml
# security-baseline.yml
---
- name: Manage a small application configuration with scoped escalation
  hosts: appservers
  gather_facts: false
  become: false
  serial: 1

  tasks:
    - name: Verify connection as unprivileged account
      ansible.builtin.ping:

    - name: Read current login account without escalation
      ansible.builtin.command: id -un
      register: login_user
      changed_when: false

    - name: Verify expected connection identity
      ansible.builtin.assert:
        that:
          - login_user.stdout == 'ansible_deploy'

    - name: Create root-owned application configuration directory
      ansible.builtin.file:
        path: /etc/demo-app
        state: directory
        owner: root
        group: root
        mode: '0755'
      become: true

    - name: Write public non-secret application configuration
      ansible.builtin.copy:
        dest: /etc/demo-app/app.conf
        content: |
          managed_by=ansible
          environment=staging
        owner: root
        group: root
        mode: '0644'
      become: true

    - name: Inspect configuration without root privileges
      ansible.builtin.stat:
        path: /etc/demo-app/app.conf
      register: deployed_config

    - name: Confirm expected owner and permissions
      ansible.builtin.assert:
        that:
          - deployed_config.stat.exists
          - deployed_config.stat.isreg
          - deployed_config.stat.pw_name == 'root'
          - deployed_config.stat.mode == '0644'
```

Điều kiện để ví dụ hoạt động: managed node dùng Linux có Python và sudo phù hợp; user `ansible_deploy` đã tồn tại, xác thực SSH thành công và được **quản trị viên cấp quyền nâng cao cần thiết**. Các giá trị tài nguyên không chứa bí mật, nên `0644` chỉ được dùng để minh họa tệp cấu hình công khai; không áp dụng cho tệp password, token hoặc private key.

Mỗi task có `become: true` đều được Ansible thực hiện với danh tính có quyền cao theo cấu hình được cấp. Việc đặt `become: false` ở play và bật tại hai task giúp tránh **vô tình** chạy task kiểm tra hay plugin bằng root, nhưng tự nó không giới hạn quyền của một tài khoản nếu sudoers vốn đã cho phép root toàn phần.

### 6.1. Tránh cấp quyền root cho toàn play chỉ để làm một việc nhỏ

```yaml
# Mau de nham lan khi moi task ke thua dac quyen:
- name: Run unrelated tasks with global privilege
  hosts: appservers
  become: true
  tasks:
    - name: Query a public service endpoint
      ansible.builtin.uri:
        url: https://status.example.test/health
        method: GET
        status_code: 200
      delegate_to: localhost
      become: false
      changed_when: false
```

Tác vụ `uri` được ủy quyền chạy trên control node; cần `become: false` để không vô tình thử nâng quyền tại đây. Tuy vậy, tốt hơn vẫn là **không bật `become: true` toàn play** nếu chỉ có vài task cần quyền admin. Một play chuyên biệt trên `localhost` là cách rõ ràng hơn nếu API chỉ cần gọi một lần, vì task delegate trong play nhiều host có thể gọi lặp lại.

### 6.2. `become_user` không tạo security sandbox

`become_user: root` hay `become_user: appsvc` xác định danh tính sau khi nâng/chuyển quyền, nhưng **không tự cấp quyền**. Chính sách sudo/runas và quyền OS vẫn quyết định việc thao tác có hợp lệ hay không. Không nên dùng `become_user: root` như một cách giải quyết tất cả lỗi permission: mỗi lần nâng quyền cần được giải thích bằng tác vụ cụ thể.

Khi Ansible chuyển từ một user **không đặc quyền** sang một user không đặc quyền khác, việc phân phối module tạm và quyền đọc của user thứ hai có thể phức tạp. Đừng mở thư mục tạm toàn quyền `0777` chỉ để sửa lỗi; đọc tài liệu `become`, ACL và remote temporary directory của phiên bản đang dùng.

## 7. Hiểu đúng giới hạn của sudoers và khả năng thực thi module

Trên Linux, quyền `sudo` được cấu hình bởi quản trị viên qua `sudoers` hoặc nhóm/policy tập trung. Nguyên tắc chung là **chỉ cấp những lệnh hoặc quyền mà nhiệm vụ thực tế cần**. Nhưng Ansible có một đặc điểm dễ gây hiểu nhầm: nhiều module được chuyển thành **mã Python/PowerShell thực thi từ xa**, không phải lúc nào cũng gọi trực tiếp một lệnh cố định.

Ví dụ policy cho một tác vụ vận hành cực hẹp có thể là:

```sudoers
# Vi du CHO QUAN TRI VIEN xet duyet: chi reload mot service.
# Duong dan /usr/bin/systemctl va ten unit phai dung tren may dich.
ansible_deploy ALL=(root) NOPASSWD: /usr/bin/systemctl reload demo-app.service
```

Policy này giả định user `ansible_deploy` **không thể sửa** systemd unit file, binary, scripts hoặc cấu hình khác có thể được service thực thi dưới quyền root. Nếu user tự sửa được unit/script rồi reload, quyền tưởng như hẹp có thể thành quyền lớn hơn.

**Giới hạn quan trọng:** Dòng sudoers trên **không có nghĩa** `ansible.builtin.systemd_service` với `become: true` chắc chắn chạy được. Ansible thường yêu cầu sudo cho tiến trình module hoặc wrapper, nên sudoers chỉ cho phép đúng lệnh `/usr/bin/systemctl ...` có thể từ chối. Ngược lại, cấp NOPASSWD cho `/usr/bin/python3`, shell, một wrapper chấp nhận tham số tùy ý hoặc `ALL` thường tương đương khả năng chạy mã tùy ý dưới quyền root.

Do đó, lựa chọn thực tế cần dựa trên thiết kế kiểm soát rủi ro:

1. **Tác vụ chỉ đọc:** không cấp sudo; dùng user kỹ thuật đọc được đúng dữ liệu cần thiết.
2. **Một lệnh đặc quyền cố định:** cân nhắc một cơ chế ủy quyền OS hẹp và đã audit; kiểm thử command path, tham số, chính sách chống sửa lệnh và cách gọi thực tế.
3. **Quản lý package/config/service qua module Ansible cần root:** công nhận đây là quyền mạnh; chỉ trao cho **identity triển khai được bảo vệ**, giới hạn hosts, thời gian, người kích hoạt, mã được phép chạy và audit.
4. **Thay đổi cực nhạy cảm:** tách thành workflow/credential quản trị riêng, yêu cầu phê duyệt và kiểm tra trên một nhóm canary trước.

Tuyệt đối không sao chép `ansible_deploy ALL=(ALL) NOPASSWD: ALL` vào production như công thức “least privilege”. Nếu một tổ chức buộc dùng sudo rộng cho công việc cấu hình hệ thống, phải mô tả rõ **quyền còn lại**, kiểm soát truy cập đến credential đó và hạn chế blast radius bằng các lớp khác.

### 7.1. Vì sao `NOPASSWD` không tự tốt hay xấu?

Không nhập password mỗi task có thể là yêu cầu kỹ thuật của automation không tương tác. Nhưng một key SSH bị đánh cắp kết hợp `NOPASSWD: ALL` có thể dẫn đến quyền root ngay lập tức. Có hai câu hỏi khác nhau:

- Danh tính này được phép thực hiện **những hành động nào**?
- Khi thực hiện, nó có cần cung cấp thêm một **yếu tố/điều kiện xác nhận** hay không?

Thiết kế an toàn hơn có thể dùng credential tồn tại ngắn, môi trường chạy được kiểm soát, approval bắt buộc, sudo policy đúng phạm vi và ghi nhật ký truy cập. Lựa chọn phụ thuộc threat model và khả năng nền tảng, không chỉ một dòng `NOPASSWD`.

### 7.2. Kiểm tra sudo policy mà không tự thử leo thang

Quản trị viên có quyền phù hợp có thể kiểm tra cú pháp policy với `visudo` và danh sách quyền của tài khoản qua công cụ quản trị của hệ thống:

```bash
# Lenh tham khao cho quan tri vien trong moi truong duoc cap phep.
sudo visudo -cf /etc/sudoers.d/ansible-deploy
sudo -l -U ansible_deploy
```

Không tự tạo `/etc/sudoers.d/ansible-deploy` trong bài học hoặc ghi đè file policy của máy hiện có. Tùy nhà phân phối Linux và cấu hình sudo, cú pháp, đường dẫn lệnh hoặc chính sách PAM có thể khác nhau. Cần có phiên đăng nhập khôi phục nếu thay đổi sudoers trên hệ thống thật, tránh tự khóa quyền quản trị.

## 8. Quyền đối với file cấu hình, templates và secrets trên managed node

Một playbook có quyền root có thể vô tình tạo file với quyền đọc quá rộng, nhất là khi dùng template chứa token hoặc password. Nguyên tắc: **file chỉ chứa cấu hình công khai** có thể đọc bởi nhiều user nếu ứng dụng cần; **file chứa bí mật** phải có owner, group và quyền đọc đúng tài khoản dịch vụ.

| Loại tệp | Quyền minh họa | Ghi chú |
|---|---|---|
| Thư mục cấu hình không chứa secret | `root:root 0755` | Các user có thể đọc/list; không dùng nếu tên file nhạy cảm |
| File cấu hình công khai | `root:root 0644` | Chỉ khi nội dung không có password/token |
| Private key chỉ root cần đọc | `root:root 0600` | Không cho user dịch vụ khác đọc |
| Secret của dịch vụ riêng | `root:demoapp 0640` | Group `demoapp` phải tồn tại, dịch vụ thật sự chạy với nhóm phù hợp |
| SSH private key trên control node | `0600` dưới thư mục `0700` | Không đưa vào repository hoặc image |

Ví dụ tạo file chứa secret từ biến đã được mã hóa bằng Vault, dưới điều kiện **chỉ root đọc**:

```yaml
- name: Store application secret with restricted permissions
  ansible.builtin.copy:
    dest: /etc/demo-app/secret.env
    content: "APP_API_TOKEN={{ vault_demo_app_token }}\n"
    owner: root
    group: root
    mode: '0600'
  become: true
  no_log: true
```

Task này giả định `/etc/demo-app` đã tồn tại và `vault_demo_app_token` được giải mã an toàn. Nếu ứng dụng chạy dưới user không phải root và cần đọc file, **không thể** giữ `root:root 0600` rồi kỳ vọng nó tự đọc được. Khi đó phải thiết kế group được cấp phép và mode thích hợp, hoặc dùng secret delivery mechanism khác; không sửa bằng `chmod 777`.

Khi tệp chứa secret được tạo trên host, Vault **không còn mã hóa nội dung tệp đích**: module đã giải mã rồi ghi plaintext cho ứng dụng. Cần xét quyền filesystem, backup, log và các bản sao tạm, đồng thời kiểm soát quyền ai có thể đọc dữ liệu ứng dụng.

### 8.1. Cẩn trọng với `copy`, `template` và quyền mặc định

Nên khai báo tường minh `owner`, `group`, `mode` cho file/thư mục nhạy cảm. Đừng dựa vào `umask` mặc định của hệ điều hành hoặc cách module bảo toàn mode từ file nguồn. Nếu tệp tồn tại trước đó, kiểm tra quyền đang có và khả năng chính sách SELinux/ACL ảnh hưởng đến quyền truy cập.

```yaml
- name: Check secret-file permissions without printing its contents
  ansible.builtin.stat:
    path: /etc/demo-app/secret.env
    get_checksum: false
  become: true
  register: secret_file

- name: Verify secret file is private
  ansible.builtin.assert:
    that:
      - secret_file.stat.exists
      - secret_file.stat.isreg
      - secret_file.stat.pw_name == 'root'
      - secret_file.stat.mode == '0600'
```

Ở đây `stat` kiểm tra metadata, **không đọc nội dung secret**. Dù vậy, kết quả register có thể gồm đường dẫn, owner và metadata nhạy cảm; log và quyền xem kết quả vẫn phải được cân nhắc. Nếu task sau xử lý nội dung secret, dùng `no_log` và kiểm tra cơ chế lưu trữ kết quả của pipeline.

## 9. Quản lý secret: Ansible Vault và nguồn cấp credential

**Ansible Vault** giúp mã hóa một tệp biến hoặc một giá trị để lưu cùng mã nguồn được kiểm soát. Mật khẩu Vault phải tách khỏi ciphertext. Trên máy cá nhân có thể nhập mật khẩu tương tác; trong CI/Controller nên lấy từ secret store hoặc Vault Credential theo chính sách.

Một bố cục minh họa:

```text
ansible-project/
├── inventory/
│   ├── staging.yml
│   └── group_vars/
│       └── appservers/
│           └── vault.yml        # Da ma hoa bang Ansible Vault
├── security-baseline.yml
└── roles/
```

Tạo tệp `inventory/group_vars/appservers/vault.yml` bằng trình soạn thảo của Vault:

```bash
ansible-vault create \
  --vault-id staging@prompt \
  inventory/group_vars/appservers/vault.yml
```

Trong editor của Vault, nhập biến theo dạng YAML:

```yaml
# Noi dung logic de nhap VAO editor Vault, KHONG commit plaintext.
vault_demo_app_token: '<gia-tri-bi-mat-duoc-cap-hop-le>'
```

Chạy playbook cần sử dụng biến Vault:

```bash
ansible-playbook -i inventory/staging.yml security-baseline.yml \
  --vault-id staging@prompt
```

File `security-baseline.yml` ở mục 6 không tham chiếu `vault_demo_app_token`; muốn thực hành phần secret này, thêm task tạo file từ mục 8 vào playbook **sau** khi thư mục đã được tạo và bảo đảm có secret thử nghiệm hợp lệ. Không nhầm mật khẩu Vault (dùng giải mã) với token ứng dụng nằm trong Vault hoặc mật khẩu SSH/sudo.

### Giới hạn của `no_log: true`

- Ngăn Ansible in chi tiết task/giá trị trong log bình thường; không kiểm soát toàn bộ log do callback plugin tùy biến, module bị lỗi bảo mật hoặc dịch vụ bên ngoài tự ghi.
- Không mã hóa file đã được module tạo trên managed node.
- Không bảo vệ secret bị in ra bởi task `debug` khác, `set_fact` được ghi vào fact cache hoặc truyền sang job khác.
- Có thể che chi tiết cần điều tra khi lỗi; nên xuất **mã lỗi và trạng thái đã loại bỏ dữ liệu nhạy cảm** qua task riêng.

Với tác vụ nhạy cảm, tránh bật `--diff` tùy tiện. Khi cần xác nhận thay đổi file secret, ưu tiên kiểm tra metadata/trạng thái hoặc checksum được xử lý theo chính sách; đừng in nội dung template/secret để so sánh.

### 9.1. Phạm vi khóa và luân chuyển

- Tách Vault ID/mật khẩu **staging** và **production**; không cấp password production cho job staging nếu không cần.
- Ghi ai có quyền giải mã, thời hạn và nơi backup/khôi phục đã bảo vệ.
- Khi thay mật khẩu Vault, dùng `ansible-vault rekey` với credential cũ và mới theo quy trình đã phối hợp; cập nhật CI/Controller đồng bộ.
- **Rekey Vault không thay đổi token bên trong.** Nếu token ứng dụng hoặc mật khẩu DB đã lộ, phải luân chuyển chính secret đó.
- Secret có thời hạn hoặc được cấp động từ identity provider thường giảm rủi ro hơn mật khẩu dùng vô thời hạn; nhưng cần cơ chế tự động cấp/thu hồi và audit thích hợp.

## 10. CI runner và Automation Controller: kiểm soát quyền chạy job

Trong CI/CD, một người có thể không có SSH key nhưng vẫn **gián tiếp sử dụng SSH key** bằng cách kích hoạt một job được cấp credential. Tương tự, trong Automation Controller/AWX, người có quyền chạy Job Template có thể sử dụng credential đã gắn mà không nhìn thấy giá trị rõ. Quyền được **sử dụng** credential quan trọng không kém quyền được **xem** credential.

| Đối tượng | Phạm vi nên quản lý |
|---|---|
| Source repository/branch | Ai sửa được playbook, roles, collection requirements và pipeline |
| Job Template / workflow | Ai chạy, sửa, chọn inventory, thay credential hoặc tăng verbosity |
| Inventory | Những host/cloud resources nào job có thể tác động |
| Machine Credential | SSH/WinRM identity cụ thể, không dùng chung toàn hệ thống nếu tránh được |
| Vault Credential | Chỉ giải mã secrets của môi trường/job được cấp |
| Cloud Credential | Quyền IAM/RBAC theo tài nguyên và hành động cần thiết |
| Execution Environment | Image/collection/plugin được phê duyệt; tránh mã chưa tin cậy |
| Job output/artifacts | Ai đọc log, kết quả, cache và báo cáo có thể chứa dữ liệu nhạy cảm |

### 10.1. Phân tầng quyền theo loại job

1. **Lint, syntax và kiểm thử tĩnh:** không cấp credential production; dùng inventory fixture không chứa secrets.
2. **Molecule/lab:** dùng container/VM thử nghiệm và credential riêng nếu driver yêu cầu; không gắn Docker socket đặc quyền cho mã từ nguồn không tin cậy.
3. **Integration staging:** cho quyền giới hạn tới inventory staging và secret của staging, thông qua review/approval và runner có mạng thích hợp.
4. **Production deployment:** chỉ chạy với commit/ref đã được phê duyệt, workflow có kiểm soát, identity riêng, tài nguyên/host list giới hạn, logging và kế hoạch rollback.

**Không đặt credential production vào mọi pull request.** Mã nguồn chưa tin cậy có thể thêm `delegate_to: localhost`, `lookup`, `command` hoặc collection độc hại để thu thập dữ liệu. Một job có khả năng đọc secret và chạy code tùy ý phải được coi là ranh giới đặc quyền cao.

### 10.2. Secrets không được ghi vào shell history hay process arguments

Khi CI cần Vault password, một cách giảm rủi ro là cấp biến từ secret store cho job được phép, tạo file tạm riêng tư và hủy sau khi chạy:

```bash
# VAULT_PASSWORD_FROM_CI phai duoc CI secret store cap cho job.
set -euo pipefail
test -n "$VAULT_PASSWORD_FROM_CI"
umask 077
secret_dir="$(mktemp -d)"
trap 'rm -rf "$secret_dir"' EXIT
printf '%s' "$VAULT_PASSWORD_FROM_CI" > "$secret_dir/vault-password"

ansible-playbook -i inventory/staging.yml security-baseline.yml \
  --vault-id "staging@$secret_dir/vault-password"
```

Tệp tạm có quyền hạn chế; `trap` dọn khi shell kết thúc thông thường. Đây không phải cam kết xóa an toàn ở mức lưu trữ vật lý: cần runner cô lập, vòng đời ngắn và cơ chế bảo vệ disk/artifacts. Tránh `set -x`, `echo` mật khẩu, `--extra-vars password=...` hoặc `curl -H 'Authorization: ...'` ghi nguyên secret vào lịch sử/lệnh được log.

### 10.3. Control node trong Execution Environment

Khi dùng Automation Controller/AWX, `localhost` trong task được ủy quyền thường là **container thực thi job**, không phải host có giao diện Controller hoặc laptop của người kích hoạt. Không gắn sẵn private key hoặc token vào image. Cấu hình registry credential chỉ dùng để **pull image**, còn SSH credential, Vault credential và cloud credential được cấp theo phạm vi job.

Chỉ cho phép những người có quyền phù hợp cập nhật EE image/tag, project SCM hoặc Job Template. Tag image có thể bị ghi đè; khi cần bảo đảm nội dung đã duyệt, ghi lại digest, nguồn build, phiên bản collections và kết quả kiểm tra image.

## 11. `delegate_to`, cloud API và quyền ngoài managed node

Một task nằm trong play `hosts: appservers` nhưng có `delegate_to: localhost` sẽ chạy module tại control node. Nếu module dùng `boto3`, kubeconfig hoặc API token, chúng cần được cung cấp tại **nơi thực thi task**. Quyền của token này có thể lớn hơn quyền SSH của từng appserver.

```yaml
- name: Read a cloud API without changing managed nodes
  ansible.builtin.uri:
    url: https://api.example.test/v1/status
    method: GET
    headers:
      Authorization: "Bearer {{ scoped_api_token }}"
    status_code: 200
    validate_certs: true
  delegate_to: localhost
  become: false
  no_log: true
  changed_when: false
```

Đoạn này minh họa task đọc API trên control node; `scoped_api_token` phải lấy từ kho secrets được phép, URL là ví dụ không thể dùng trực tiếp. Nếu play có nhiều hosts, task có thể gọi API **một lần cho mỗi host** dù đã delegate. Khi thực sự chỉ cần một lời gọi, tách thành play `hosts: localhost` riêng hoặc dùng `run_once` sau khi xem xét `serial` và concurrency.

Nguyên tắc phân quyền cho cloud/container:

- **AWS/Azure/GCP IAM:** cấp quyền thao tác những resource, region, subscription/project và action cần thiết; ưu tiên credential ngắn hạn/identity của workload.
- **Kubernetes RBAC:** dùng ServiceAccount/role có verbs và resources cần thiết trong namespace phù hợp; không gắn `cluster-admin` cho job chỉ cần đọc Pods.
- **Docker/container registry:** giới hạn quyền pull/push image, không dùng token có quyền xóa repository nếu chỉ cần pull; không phơi Docker daemon socket cho job không tin cậy.
- **Delegated gateway:** nếu task chạy trên `api_runner`, SDK, network và secrets phải được cấp ở gateway, không mặc định lấy từ laptop; tránh lưu token dài hạn ở ổ đĩa gateway.

Ansible `become` trên Linux **không làm hẹp IAM policy** của cloud credential. Phải kiểm soát riêng cả hai chiều quyền: quyền OS nơi module chạy và quyền API đối với tài nguyên bên ngoài.

## 12. Trường hợp Windows: WinRM, quyền Administrator và runas

Với managed node Windows, nguyên tắc least privilege vẫn giữ nguyên nhưng cơ chế thực thi khác:

- Dùng tài khoản dịch vụ **riêng** cho WinRM/PSRP theo chính sách domain hoặc local identity; giới hạn máy có thể đăng nhập và phiên remote.
- Kết nối bằng HTTPS/TLS với chứng chỉ được tin cậy; không tắt certificate validation chỉ để làm job thành công.
- Không giả định mọi module `ansible.windows` đều cần Administrator. Kiểm tra yêu cầu từng module (quản lý service, registry, packages hoặc feature thường cần quyền cao).
- Với module cần privilege escalation, xem `become_method: runas`, `become_user` và điều kiện Windows logon token/UAC theo tài liệu của phiên bản đang dùng.
- Dùng **NTFS ACL** để cấp quyền cho tệp/thư mục, thay vì bê `mode: 0644` của Linux sang Windows.
- Nếu dùng Active Directory, tách quyền quản trị domain khỏi quyền sửa tệp cục bộ; một credential Domain Admin cho toàn bộ automation thường vượt xa nhu cầu.

Windows có thể hỗ trợ cơ chế **Just Enough Administration (JEA)** hoặc endpoint PowerShell hạn quyền cho một số trường hợp, nhưng cần đánh giá khả năng tương thích thực tế với Ansible WinRM/PSRP/module và cách tạo remote session. Không giả định JEA sẽ hoạt động với mọi module mà không thử nghiệm. Khi cần thay đổi domain controller hoặc chính sách bảo mật quan trọng, tách workflow và phê duyệt như một tác vụ rủi ro cao.

## 13. Kiểm tra quyền tối thiểu trước khi triển khai

Một policy chỉ có ý nghĩa khi kiểm thử **cả điều được phép và điều phải bị từ chối**. Không nên kết luận an toàn chỉ vì playbook đã chạy thành công bằng một tài khoản root hoặc Administrator toàn phần.

### 13.1. Các bước quan sát trước khi thay đổi

Thực hiện trên môi trường được cấp quyền:

```bash
# Xem danh sach nhom host va inventory scope (khong in secrets).
ansible-inventory -i inventory/staging.yml --graph

# Xem cac host ma playbook du kien tac dong.
ansible-playbook -i inventory/staging.yml security-baseline.yml --list-hosts

# Xem danh sach task theo playbook.
ansible-playbook -i inventory/staging.yml security-baseline.yml --list-tasks

# Kiem tra cau truc playbook.
ansible-playbook -i inventory/staging.yml security-baseline.yml --syntax-check
```

Nếu cần quan sát tác động, chạy `--check` trước trên staging:

```bash
ansible-playbook -i inventory/staging.yml security-baseline.yml \
  --check --limit app01.managed.example.test
```

`--check` chỉ là **dự báo theo mức module hỗ trợ**, không phải sandbox. Một số module hoặc tác vụ API ngoài có thể có giới hạn check mode, hoặc tác vụ được cấu hình ép chạy trong check mode. Cần xem tài liệu từng module và kết quả thực tế. Tránh dùng `--diff` khi playbook có secret hoặc template nhạy cảm vì diff có thể tiết lộ nội dung.

Đối với quyền môi trường, dùng `--limit` để giảm số host tác động và `serial` để phân đợt; đây là biện pháp kiểm soát blast radius, **không phải** cơ chế OS từ chối quyền nếu người dùng vẫn giữ credential có thể truy cập tất cả host. Hạn chế quyền trong credential/inventory và firewall/network cũng phải được kiểm soát riêng.

### 13.2. Ma trận kiểm thử tích cực và tiêu cực

| Kiểm thử trong lab | Kỳ vọng | Bằng chứng nên lưu |
|---|---|---|
| SSH user `ansible_deploy` vào host được phép | Thành công với host key hợp lệ | SSH/auth audit, danh tính kết nối |
| SSH vào host không thuộc phạm vi credential | Bị từ chối theo policy | Kết quả xác thực, phạm vi key/certificate |
| Task đọc thông tin công khai, `become: false` | Chạy dưới user kết nối | `id -un`, task log đã lọc |
| Task tạo `/etc/demo-app` đúng quyền | Chỉ thành công khi có quyền quản trị được cấp | Kết quả task, owner/mode cuối |
| User không đặc quyền đọc `secret.env` root `0600` | Bị từ chối | Kết quả kiểm thử từ identity không được phép, không in secret |
| Credential Vault staging mở ciphertext staging | Thành công | Trạng thái giải mã và job ID, không lộ plaintext |
| Credential staging thử mở ciphertext production | Thất bại nếu secrets/key tách riêng | Kết quả negative test đã loại bí mật |
| CI lint từ PR không đáng tin | Không được cấp production credential | Workflow/environment policy |
| Job production từ nhánh chưa duyệt | Bị chặn trước khi cấp credential | Approval và branch protection |

Các kiểm thử từ chối cũng cần được **ủy quyền trước**; không thử truy cập host ngoài phạm vi hoặc đọc dữ liệu không được cấp quyền. Nếu cần chứng minh một user không đọc được secret, dùng file dữ liệu giả trong lab và tài khoản test, không cố truy cập secret thật của hệ thống khác.

### 13.3. Kiểm tra idempotency và quyền sau triển khai

Sau lượt áp dụng đã được phê duyệt, chạy lại playbook để quan sát `changed`, kiểm tra owner/mode, service state và log xác thực. Sử dụng `ansible.builtin.stat` cho permission và `ansible.builtin.assert` cho kỳ vọng. Tuy nhiên, task chạy hai lần đều `ok` không chứng minh least privilege; vẫn cần kiểm thử quyền của các user không được phép.

## 14. Quyền trên mạng, log và artifacts

Least privilege không dừng ở sudo hoặc ACL. Dữ liệu của Ansible đi qua mạng, cache và các hệ thống lưu trữ:

### 14.1. Phân đoạn mạng

- Chỉ cho control node hoặc gateway được phê duyệt truy cập cổng SSH/WinRM trên những nhóm host cần quản lý.
- Hạn chế managed node gọi trực tiếp Internet nếu không cần; với artifact registry có thể dùng proxy/mirror được phép.
- Tách mạng quản trị khỏi mạng ứng dụng; xem xét bastion host hoặc endpoint quản trị chuyên dụng.
- Nếu Ansible dùng `delegate_to: api_runner`, cấp network egress ở gateway đến **đúng API**, không tự mở toàn bộ mạng production.
- Ghi lại nơi task thực thi và loại credential được gửi đến endpoint nào để tránh tạo đường ra dữ liệu ngoài dự kiến.

### 14.2. Thông tin kiểm toán có ích

Nên có khả năng trả lời: **ai** chạy job, từ **revision mã** nào, với **inventory** nào, **credential identity** nào, trên **những host** nào, thay đổi **gì** và kết quả ra sao. Không cần — và không nên — lưu mật khẩu, private key hay toàn bộ nội dung các biến nhạy cảm để đạt mục tiêu audit.

Nguồn chứng cứ có thể gồm:

- Git commit/tag đã được duyệt và lịch sử review.
- Job ID, trạng thái, người kích hoạt và approval trên CI/Controller.
- Danh sách host bị ảnh hưởng, kết quả task, changed/failed, health check sau triển khai.
- SSH/WinRM authentication log và sudo audit log trên managed node, với chính sách lưu giữ hợp lý.
- Inventory revision, Execution Environment image digest và collection versions đã dùng.

Trong Ansible, facts, registered variables, callback plugins, `debug` hoặc `--diff` có thể đưa dữ liệu nhạy cảm vào log. Hạn chế log verbosity, kiểm soát fact caching, artifacts và thời hạn giữ thông tin. Người chỉ cần xem trạng thái job không nhất thiết được xem mọi chi tiết stdout nếu kết quả có thể chứa secrets.

### 14.3. Luân chuyển và thu hồi quyền

Khi nhân sự chuyển nhóm, job bị vô hiệu hóa hoặc khóa SSH/API token nghi lộ, phải thu hồi cả:

1. Quyền chạy hoặc sửa Job Template/workflow.
2. SSH certificate/key hoặc quyền kết nối managed hosts.
3. Vault credential nếu đã có quyền giải mã.
4. Cloud/IAM token, Kubernetes token hoặc registry credential được cấp.
5. Quyền đọc job logs, cache/artifacts và bản backup có thể chứa dữ liệu nhạy cảm.

Chỉ thay mật khẩu trên một hệ thống có thể chưa đủ nếu các bản sao hoặc identity khác vẫn còn hoạt động.

## 15. Những lỗi phân quyền và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra an toàn |
|---|---|---|
| `UNREACHABLE` vì SSH bị từ chối | Sai key/user, tài khoản bị khóa, không có quyền host, sai network | Kiểm tra inventory, key identity, auth log và phạm vi host |
| SSH báo host key mismatch | Host được cài lại, DNS sai hoặc có rủi ro MITM | Dừng kết nối và xác minh fingerprint bằng kênh đáng tin cậy; không tắt host-key checking |
| `Missing sudo password` | Task cần `become` nhưng chưa có cách cấp credential | Kiểm tra policy sudo và phương thức cấp `become` credential; không ghi password vào YAML |
| `sudo: a password is required` | Policy không cho NOPASSWD hoặc credential thiếu | Kiểm tra danh sách lệnh được phép, tài khoản đích và config sudo |
| `not in sudoers` | Account không có quyền nâng cao | Xác minh tác vụ có thực sự cần root; yêu cầu quyền qua quy trình thay đổi |
| `permission denied` khi ghi file | Thiếu `become`, owner/group sai, ACL/SELinux từ chối | Kiểm tra `stat`, ACL, SELinux context, user thực tế chạy module |
| Task root thành công nhưng file lộ secret | Mode quá rộng hoặc template in giá trị rõ | Thu hẹp quyền file, xử lý dữ liệu đã lộ, rà soát backup/log |
| Lỗi `Decryption failed` | Sai Vault ID/password hoặc tệp mã hóa bị thay đổi | Kiểm tra nguồn Vault credential và ID, không in mật khẩu |
| Lỗi cloud API `403` | IAM/RBAC không cho phép hành động hoặc resource | Kiểm tra policy/identity thực thi API, đừng cấp admin toàn phần để thử |
| Task `delegate_to: localhost` lỗi quyền | `become` kế thừa, thiếu SDK/credential trong EE, đường dẫn khác | Xác định đúng runtime localhost và tắt nâng quyền nếu không cần |
| Playbook hoạt động local nhưng CI thất bại | Runner dùng khác user, SSH agent, image, CA hoặc credential | So sánh identity, EE và nguồn secret; không tắt các kiểm soát bảo mật |
| Module Windows lỗi UAC/runas | Logon token, quyền WinRM hoặc method không phù hợp | Đối chiếu tài liệu module, connection/runas và Windows security policy |
| `become: false` nhưng vẫn có quyền root | User SSH thực tế đã là root hoặc inventory precedence khác | Xem kết quả `id`, inventory vars và cấu hình privilege escalation |

**Nguyên tắc chẩn đoán:** phân biệt **xác thực** (bạn là ai), **ủy quyền** (bạn được làm gì) và **thực thi** (module chạy ở đâu, bằng process nào). Không nên dùng `become: true` hoặc tắt TLS như câu trả lời mặc định cho mọi lỗi.

## 16. Ứng phó khi credential automation bị lộ

Vì một credential Ansible có thể truy cập nhiều host, rủi ro cần được xử lý ở quy mô **toàn bộ phạm vi credential**, không chỉ máy đầu tiên phát hiện sự cố.

1. **Khoanh vùng:** xác định loại credential đã lộ (SSH, Vault, cloud API, CI secret), jobs, hosts và khoảng thời gian có thể bị ảnh hưởng.
2. **Giảm khả năng tiếp tục lạm dụng:** thu hồi key/token hoặc vô hiệu hóa credential theo quy trình ứng phó sự cố, bảo đảm giữ quyền truy cập khôi phục hợp lệ.
3. **Bảo toàn chứng cứ:** giữ log đăng nhập, sudo/WinRM, Job Template, Git revisions và registry image digests trong kho có quyền hạn chế; không lan truyền secrets trong báo cáo.
4. **Đánh giá dữ liệu đã có thể truy cập:** mật khẩu Vault bị lộ có thể cho phép giải mã toàn bộ ciphertext dùng cùng khóa; một token cloud có thể ảnh hưởng các resources ngoài managed nodes.
5. **Luân chuyển:** thay SSH credentials, Vault password và **bí mật bên trong Vault** nếu cần; kiểm tra và thu hồi các user/role/token được tạo trái phép.
6. **Khôi phục và phòng ngừa:** so sánh desired state với thực tế, xem xét rebuild host bị ảnh hưởng, thu hẹp quyền, thêm monitoring và xác minh chính sách mới.

Không chỉ mã hóa lại một file Vault rồi coi sự cố đã kết thúc nếu nội dung mật khẩu API/DB đã có thể bị xem. Ngược lại, khi thay key/credential khẩn cấp, cần phối hợp để không vô tình khóa toàn bộ kênh quản trị hợp pháp.

## 17. Tình huống thực hành và gợi ý giải

### Bài tập A — Một user dùng chung cho mọi môi trường

**Đề:** CI đang sử dụng một SSH key `ansible_deploy` có sudo toàn phần trên cả staging và production. Pipeline lint và Molecule cũng nhận key này để “cho tiện”. Có những rủi ro nào?

**Gợi ý:** Key bị lộ ở job cấp thấp có thể ảnh hưởng toàn bộ production. Tách credentials theo môi trường và cấp độ nhiệm vụ; bỏ secrets khỏi lint/Molecule không cần network thật; dùng approval và giới hạn quyền chạy job production. Xem cả việc user SSH có sudo rộng chứ không chỉ việc key được mã hóa khi lưu.

### Bài tập B — Chỉ một task cần ghi vào `/etc`

**Đề:** Một play có 12 task, trong đó 11 task đọc metadata công khai, chỉ một task cập nhật file trong `/etc/demo-app`. Có nên khai báo `become: true` cho toàn play?

**Gợi ý:** Không cần. Đặt mặc định không nâng quyền và bật `become: true` tại task hoặc block đặc quyền. Dù vậy, vẫn phải xem sudoers và credentials: task-level become giúp giới hạn **phạm vi thực thi dự kiến**, chứ không thay thế việc thu hẹp quyền OS thực tế.

### Bài tập C — Một dòng sudoers nhìn có vẻ rất hẹp

**Đề:** Quản trị viên cho phép `ansible_deploy` chạy `sudo /usr/bin/systemctl reload demo-app.service` không cần password. Nhóm triển khai cho rằng từ đó mọi module Ansible có `become: true` sẽ hoạt động và tài khoản không thể chiếm quyền root. Nhận định này đúng không?

**Gợi ý:** Không. Module Ansible thường được nâng quyền qua tiến trình wrapper/Python, không nhất thiết gọi đúng lệnh sudoers đã whitelist. Ngoài ra, nếu user kiểm soát nội dung script/unit chạy dưới root, lệnh reload có thể dẫn đến quyền lớn hơn. Cần audit toàn bộ đường thực thi và thử trong môi trường có kiểm soát.

### Bài tập D — Vault đã mã hóa nhưng file cấu hình lộ secret

**Đề:** File `vault.yml` được mã hóa. Playbook giải mã rồi render API key vào `/etc/demo-app/secret.env` với mode `0644`. Như vậy đã đủ an toàn chưa?

**Gợi ý:** Chưa. Vault bảo vệ ciphertext ở nơi lưu, không tự bảo vệ file plaintext trên managed node. Thiết kế owner/group/mode theo tài khoản dịch vụ, có thể dùng `0600` hoặc `0640` với nhóm chính xác và `no_log: true`. Kiểm tra cả backup, log và người có quyền root.

### Bài tập E — Job chạy được nhưng không nhìn thấy secret

**Đề:** Một user không có quyền xem Vault Credential trên Controller nhưng có quyền chạy Job Template sử dụng credential đó. Có thể khẳng định user không có khả năng sử dụng secret không?

**Gợi ý:** Không. Quyền kích hoạt playbook với credential có thể đủ để thao tác hoặc cố tình đưa dữ liệu đã giải mã ra nơi khác nếu mã nguồn/extra vars được kiểm soát kém. Phải giới hạn quyền chạy, sửa project, thay inventory và gắn credential; xem toàn bộ đường sử dụng secret.

### Bài tập F — Lỗi host key

**Đề:** Khi CI kết nối đến một máy mới, SSH báo `Host key verification failed`. Đồng nghiệp đề xuất `StrictHostKeyChecking=no` trong inventory để pipeline chạy được. Bạn làm gì?

**Gợi ý:** Xác minh fingerprint qua kênh quản trị đáng tin cậy, cập nhật `known_hosts` hoặc host CA đã quản lý rồi chạy lại. Tắt xác minh host key làm giảm bảo vệ chống kết nối nhầm máy hoặc trung gian giả mạo.

### Bài tập G — Task gọi AWS API qua gateway

**Đề:** Playbook chạy trên nhóm webservers nhưng task `amazon.aws.ec2_instance_info` có `delegate_to: api_runner`. AWS role chỉ được cấu hình ở control node, module báo thiếu credential. Cần thay đổi gì?

**Gợi ý:** Module thực thi ở gateway; credential, SDK và đường mạng cần có ở đó. Hoặc chuyển task về `localhost` nếu môi trường chạy EE có quyền gọi API và phù hợp chính sách. Không đưa access key dài hạn vào playbook để xử lý tắt.

### Bài tập H — Kiểm tra negative test trên staging

**Đề:** Tài khoản `ansible_deploy` chạy playbook thành công. Trưởng nhóm hỏi bằng chứng user đó **không** đọc được file secret ngoài phạm vi ứng dụng. Bạn sẽ làm thế nào?

**Gợi ý:** Dùng một file giả không chứa dữ liệu thật trên lab, đặt owner/mode dự kiến, thực hiện negative test bằng user đúng phạm vi được cấp phép và thu lại bằng chứng `Permission denied` đã loại bỏ secrets. Không tự dò file nhạy cảm của hệ thống thật hoặc thử mở rộng quyền ngoài phạm vi.

### Bài tập I — Sự cố lộ mật khẩu Vault

**Đề:** Một nhân viên vô tình đưa mật khẩu Ansible Vault production vào CI log. Sau khi xóa log, người quản trị chỉ chạy `ansible-vault rekey`. Điều này đã xử lý đủ chưa?

**Gợi ý:** Chưa. Cần hạn chế người truy cập log/artifact, thu hồi khóa cũ, điều tra những ciphertext bị ảnh hưởng và **luân chuyển secrets bên trong** như API keys/DB passwords nếu có nguy cơ đã bị giải mã. Đồng thời chặn nguồn rò rỉ, rà soát job RBAC và bằng chứng truy cập.

## 18. Checklist triển khai quyền tối thiểu

- [ ] Đã lập danh sách người dùng, service accounts và credential từ CI/Controller đến managed hosts và cloud APIs.
- [ ] Tài khoản control node/CI runner có quyền filesystem và network phù hợp, không mặc định chạy root/privileged.
- [ ] Private keys, Vault passwords và API tokens không nằm trong Git, Docker image, task arguments, log hay artifacts.
- [ ] SSH/WinRM được xác thực đúng máy đích, kiểm tra TLS/host key và không tắt cơ chế bảo vệ để “sửa lỗi nhanh”.
- [ ] Inventory phân tách môi trường và nhóm host, không cấp một credential quản trị cho toàn bộ hệ thống nếu không cần.
- [ ] Task không cần đặc quyền không dùng `become`; các task đặc quyền có lý do và phạm vi rõ.
- [ ] Quyền sudo/runas đã được quản trị viên đánh giá thực tế; không coi `NOPASSWD: ALL` hoặc task-level `become` là least privilege.
- [ ] File kết quả trên managed node có owner/group/mode hoặc ACL phù hợp; secrets không bị lưu `0644` vô tình.
- [ ] Vault ID/khóa giải mã và chính secrets bên trong được tách theo môi trường, có quy trình luân chuyển/thu hồi.
- [ ] Quyền **chạy job** và **sửa mã/inventory/credential** được kiểm soát riêng trên CI/Controller.
- [ ] Execution Environment và collections được lấy từ nguồn phê duyệt; runtime không mount credential hoặc Docker socket vượt nhu cầu.
- [ ] Task `delegate_to`, lookup và module cloud có quyền, SDK và đường mạng phù hợp với **nơi thực thi**.
- [ ] Có bước `--list-hosts`, syntax check, check mode có kiểm soát, canary và health verification trước khi rollout nhiều máy.
- [ ] Đã kiểm tra cả thao tác được phép lẫn tình huống phải bị từ chối trên lab, không thử nghiệm trái phép trên host thật.
- [ ] Log/audit ghi được người kích hoạt, code revision, host scope và kết quả mà không làm lộ secret.
- [ ] Có owner chịu trách nhiệm cấp quyền, rà soát định kỳ, thu hồi credential và ứng phó sự cố.

## 19. Tài liệu chính thức để tiếp tục học

- [Ansible — Understanding privilege escalation: become](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_privilege_escalation.html): phạm vi `become`, `become_user`, phương thức nâng quyền và những giới hạn khi kết nối.
- [Ansible — Connection details](https://docs.ansible.com/projects/ansible/latest/inventory_guide/connection_details.html): tài khoản remote, SSH và cách lựa chọn kết nối.
- [Ansible — Controlling how Ansible behaves: precedence rules](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html): quan hệ giữa play keywords, inventory variables và CLI settings.
- [Ansible — Protecting sensitive data with Ansible Vault](https://docs.ansible.com/projects/ansible/latest/vault_guide/index.html): mã hóa biến, quản lý Vault IDs và sử dụng credential khi chạy.
- [Ansible — Delegation and local actions](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_delegation.html): task chạy trên control/delegated host và ngữ cảnh biến.
- [Ansible — Playbook keywords](https://docs.ansible.com/projects/ansible/latest/reference_appendices/playbooks_keywords.html): `become`, `no_log`, `delegate_to`, `serial` và các keyword.
- [Ansible — Windows: privilege escalation](https://docs.ansible.com/projects/ansible/latest/os_guide/windows_become.html): các đặc điểm của `runas` và Windows token.
- [Ansible — Risks of becoming an unprivileged user](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_privilege_escalation.html#risks-of-becoming-an-unprivileged-user): cách Ansible xử lý module tạm và quyền đọc khi chuyển giữa hai tài khoản không phải root.

Những tài liệu này có thể thay đổi giữa các phiên bản Ansible. Khi dự án đã khóa `ansible-core`, collections hoặc Execution Environment, hãy đối chiếu **tài liệu đúng phiên bản đang dùng** trước khi áp dụng một tham số hay phương thức xác thực mới.

**Kết luận:** Quyền tối thiểu trong Ansible là kết quả của nhiều lớp bảo vệ phối hợp: **người được chạy job, mã nguồn và EE được tin cậy, credential riêng theo môi trường, kết nối xác thực đúng host, task chỉ nâng quyền khi cần, quyền OS/IAM được giới hạn và log không làm lộ secrets**. `become: false`, file mode, Vault và RBAC đều hữu ích, nhưng không yếu tố đơn lẻ nào thay thế việc đánh giá **quyền thực tế của danh tính và toàn bộ phạm vi máy/tài nguyên mà nó có thể tác động**.
