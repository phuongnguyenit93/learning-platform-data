# Kiểm soát quyền tệp cấu hình, inventory và thư mục dự án

Một playbook Ansible có thể chạy thành công, dùng Ansible Vault để mã hóa mật khẩu và triển khai cùng một cấu hình trên nhiều máy, nhưng hệ thống vẫn thiếu an toàn nếu **thư mục chứa inventory cho phép người không liên quan sửa host đích**, **private key bị đọc bởi người dùng khác**, hoặc **file cấu hình có chứa credential được triển khai với mode 0644**. Ngược lại, siết quyền quá mức cũng có thể làm Ansible không đọc được inventory, người dùng dịch vụ không mở được file cấu hình hoặc pipeline CI/CD không thể truy cập project.

Trong chương **Bảo mật** thuộc module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE**, bài học này tập trung vào việc kiểm soát quyền của ba nhóm tài nguyên:

1. **Tệp và thư mục trên control node:** repository, inventory, group_vars, host_vars, Vault ciphertext, SSH key, file tạm và artifact.
2. **Tệp và thư mục trên managed node:** file cấu hình được tạo bởi **copy**, **template** hoặc **file**, các thư mục cha và dữ liệu backup.
3. **Môi trường chạy tự động hóa:** tài khoản Ansible, **become**, quyền của CI runner hoặc Execution Environment, và cơ chế xác minh sau khi triển khai.

Mục tiêu không phải đặt mọi tệp thành 0600, mà là áp dụng **nguyên tắc đặc quyền tối thiểu**: chỉ đúng người dùng, nhóm, dịch vụ hoặc tiến trình được phép đọc, ghi hoặc thực thi những gì cần thiết.

## 1. Hiểu bản chất quyền trên hệ thống POSIX

Các ví dụ trong bài dùng Linux/POSIX. Nếu quản lý Windows, cần dùng cơ chế ACL của Windows và module phù hợp; không chuyển máy móc các mode POSIX sang NTFS.

Một file hoặc thư mục thường có **owner**, **group** và ba lớp quyền:

| Lớp | Ký hiệu | Ý nghĩa |
| --- | --- | --- |
| Owner | u | Người sở hữu |
| Group | g | Thành viên của nhóm được gán |
| Others | o | Các người dùng còn lại |

Ba quyền cơ bản là **r** (read), **w** (write) và **x** (execute/traverse). Với tệp, **r** cho phép đọc nội dung, **w** cho phép thay đổi nội dung, **x** cho phép thực thi (khi định dạng và cơ chế thực thi phù hợp). Với **thư mục**, ý nghĩa khác:

- **r**: đọc danh sách tên entry trong thư mục.
- **w**: tạo, xóa hoặc đổi tên entry khi đồng thời có quyền đi vào thư mục và đáp ứng các kiểm soát khác.
- **x**: đi xuyên (*traverse/search*) thư mục để truy cập entry đã biết tên.

Một người có quyền đọc file nhưng không có quyền **x** trên thư mục cha có thể vẫn không mở được file. Ngược lại, quyền ghi vào **thư mục chứa** có thể cho phép thay thế hoặc xóa entry dù bản thân file không có quyền ghi, tùy sticky bit và các kiểm soát khác.

### Octal mode thường gặp

| Mode | Dạng ký hiệu | Cách dùng điển hình |
| --- | --- | --- |
| **0700** | rwx------ | Thư mục cá nhân chứa khóa, artifact nhạy cảm |
| **0750** | rwxr-x--- | Thư mục service do root quản lý, nhóm service cần traverse |
| **0755** | rwxr-xr-x | Thư mục chứa dữ liệu công khai cần nhiều tài khoản đi vào |
| **0600** | rw------- | Private key hoặc file bí mật chỉ owner đọc/ghi |
| **0640** | rw-r----- | File cấu hình root sở hữu, nhóm dịch vụ cần đọc |
| **0644** | rw-r--r-- | File không nhạy cảm và được phép mọi người đọc |
| **0770** | rwxrwx--- | Thư mục nhóm cộng tác được phép cùng ghi, nếu thực sự cần |

**Nguyên tắc:** Chọn quyền dựa trên chức năng và dữ liệu. File cấu hình có password không nên vô tình đặt 0644; nhưng file non-secret có thể cần được service account hoặc automation khác đọc, nên 0600 do root sở hữu không phải lúc nào cũng phù hợp.

### Phân biệt mode của file và thư mục

Cấu hình ví dụ:

~~~text
/etc/example-app/             root:example-app  0750
/etc/example-app/app.conf     root:example-app  0640
~~~

Với điều kiện tiến trình dịch vụ chạy dưới tài khoản thuộc group **example-app**, nó có thể traverse thư mục và đọc **app.conf**, nhưng không được ghi lại file. Root giữ quyền cập nhật file bằng Ansible khi triển khai. Nếu service thuộc group khác, mode 0640 có thể khiến ứng dụng **Permission denied** ngay sau khi deploy.

**Không đặt quyền x (execute) cho file cấu hình thông thường chỉ để dịch vụ đọc được file.** Đọc file cần r; quyền x là ý nghĩa riêng.

## 2. Phân loại dữ liệu trước khi chọn quyền

Bảng dưới đây là **baseline minh họa**, phải điều chỉnh theo người dùng, filesystem, tổ chức và yêu cầu của ứng dụng:

| Tài nguyên | Nơi lưu | Quyền khởi điểm đề xuất | Lưu ý |
| --- | --- | --- | --- |
| Thư mục project private | Control node | 0750 hoặc 0700 | Tùy nhóm cộng tác và runner |
| Inventory prod | Control node | 0640 hoặc 0600 | Chỉ nhóm vận hành được xem/sửa |
| group_vars/host_vars | Control node | 0640 hoặc 0600 | Phân biệt non-secret và secret |
| Vault ciphertext | Control node/repository | Quyền theo phân loại dữ liệu | Vault không thay thế phân quyền |
| SSH private key | Control node/runner | 0600; thư mục .ssh 0700 | Không commit key vào Git |
| ansible.cfg không chứa secret | Control node | Quyền phù hợp môi trường | Bảo vệ cả thư mục và nguồn cấu hình |
| File app.conf chứa credential | Managed node | 0640 hoặc 0600 | Chọn owner/group theo tài khoản dịch vụ |
| Thư mục /etc/example-app | Managed node | 0750 | Phải cho phép nhóm dịch vụ traverse |
| File log/artifact chứa secrets | Control node hoặc managed node | Quyền hạn chế, mã hóa và retention | no_log không tự đặt quyền cho artifact |

**Không đồng nhất quyền đọc với quyền sửa.** Một thành viên đội vận hành có thể cần đọc inventory để review nhưng không được tự sửa host production; quyền sửa nên theo Git review và quyền filesystem tương ứng trên runner.

### Mô hình đe dọa cần lưu ý

- **Lộ dữ liệu (confidentiality):** người ngoài nhóm đọc key, Vault password, rendered config hoặc inventory topology.
- **Sửa trái phép (integrity):** người có quyền ghi project thay playbook, inventory, role hoặc **ansible.cfg** rồi chờ tài khoản CI quyền cao chạy.
- **Gián đoạn (availability):** mode quá chặt khiến application không đọc được config, Ansible không thể tải file, hoặc backup không được tạo.
- **Mở rộng quyền qua runner:** người sửa được source dùng bởi pipeline production có thể tác động lớn hơn quyền cá nhân nếu không có review/approval.

Vì vậy, bảo vệ cấu hình hạ tầng là kết hợp **filesystem permissions + Git controls + Ansible privilege model + secret management + kiểm tra thực tế**.

## 3. Phân biệt control node, runner và managed node

Ansible có các ranh giới thực thi quan trọng:

~~~mermaid
flowchart LR
    A[Git repository và inventory] --> B[Control node / CI runner / EE]
    B -->|SSH/WinRM/API| C[Managed node]
    B -->|Template/copy| D[File trên managed node]
    B -->|Logs/artifacts| E[Kho bằng chứng CI]
    F[Vault/secret manager] -->|Cấp secret lúc chạy| B
~~~

Một task như sau:

~~~yaml
- name: Tạo file cấu hình trên host được quản lý
  ansible.builtin.template:
    src: app.conf.j2
    dest: /etc/example-app/app.conf
    owner: root
    group: example-app
    mode: '0640'
  become: true
~~~

Module **template** lấy Jinja2 từ project trên control node, render dựa trên biến được cấp, rồi truyền nội dung tới **managed node**. **owner/group/mode** ở đây áp dụng cho file **đích trên managed node**; nó **không sửa quyền của file .j2 trong repository**.

Nếu muốn kiểm tra hoặc tạo thư mục **trên control node**, cần một play chạy **hosts: localhost** hoặc dùng **delegate_to: localhost** trong task phù hợp. Không suy luận rằng file path **/etc/example-app** luôn chỉ cùng một filesystem khi chạy trong Execution Environment: nó là path thuộc đích mà module đang thao tác.

### Vì sao cần thiết kế hai bộ quyền?

Một template không chứa secrets trên Git có thể chỉ cần nhóm developer đọc, nhưng file đã render ra mật khẩu trên managed node phải được bảo vệ chặt hơn. Ngược lại, một inventory có thể không chứa password nhưng tiết lộ hệ thống sản xuất, địa chỉ nội bộ và nhóm máy quan trọng, nên vẫn cần giới hạn quyền đọc/sửa.

Khi chạy bằng **Ansible Execution Environment**, account trên host, user bên trong container, mount volume và file ownership trên mount đều ảnh hưởng khả năng truy cập; quyền trong container **không tự khắc phục** quyền thiếu trên host hoặc share filesystem.

## 4. Bảo vệ thư mục dự án và inventory trên control node

Giả sử repository mẫu:

~~~text
ansible-project/
├── ansible.cfg
├── inventories/
│   └── prod/
│       ├── hosts.yml
│       ├── group_vars/
│       │   └── app/
│       │       ├── vars.yml
│       │       └── vault.yml
│       └── host_vars/
│           └── app-prod-01.yml
├── roles/
│   └── app_config/
│       └── templates/
│           └── app.conf.j2
└── playbooks/
    ├── harden-app-config.yml
    └── audit-config-perms.yml
~~~

**Ví dụ host inventory**:

~~~yaml
# inventories/prod/hosts.yml
---
all:
  children:
    app:
      hosts:
        app-prod-01:
          ansible_host: 192.0.2.21
          ansible_user: deploy
~~~

**Ví dụ biến không nhạy cảm**:

~~~yaml
# inventories/prod/group_vars/app/vars.yml
---
app_bind_port: 8443
app_log_level: warn
~~~

**vault.yml** chứa các biến mã hóa bằng Ansible Vault như **vault_app_db_password**. Bài học không cung cấp giá trị plaintext thực; trong môi trường production, phải tạo và mã hóa bằng **ansible-vault** hoặc cấp từ secret manager trước khi đưa vào repository.

IP **192.0.2.21** thuộc dải dành cho ví dụ, không đại diện cho host thật.

### Kiểm tra quyền trước khi thay đổi

Trên control node Linux:

~~~bash
# Xem quyền của thư mục project và inventory
ls -ld ansible-project
ls -ld ansible-project/inventories
ls -ld ansible-project/inventories/prod

# Xem owner/group/mode của một file
stat -c '%U:%G %a %n' \
  ansible-project/inventories/prod/hosts.yml

# Xem quyền trên toàn bộ đường dẫn (gồm thư mục cha)
namei -l ansible-project/inventories/prod/hosts.yml
~~~

**namei -l** giúp chẩn đoán trường hợp file có quyền đọc nhưng một thư mục cha thiếu **x**. Nếu hệ điều hành không cài **namei**, dùng công cụ tương đương; không cài package một cách tùy tiện lên production chỉ để debug.

### Áp dụng quyền vào một project đã được phân quyền

Giả sử tổ chức có nhóm hệ thống **ansible-ops**, account CI là thành viên của nhóm đó và repository nằm ở path riêng không phải shared/public directory:

~~~bash
# Lệnh minh họa, thực hiện bởi chủ sở hữu hoặc admin được ủy quyền
chgrp ansible-ops ansible-project
chmod 0750 ansible-project

chgrp ansible-ops ansible-project/inventories/prod
chmod 0750 ansible-project/inventories/prod

chgrp ansible-ops ansible-project/inventories/prod/hosts.yml
chmod 0640 ansible-project/inventories/prod/hosts.yml
~~~

Các lệnh trên **giả định group tồn tại và người chạy có quyền chgrp/chmod**. Chúng không cấp quyền đi xuyên **mọi thư mục cha**, nên phải kiểm tra toàn bộ đường dẫn. Với project có subdirectory đa dạng, áp dụng policy theo từng nhóm, **không chạy chmod -R 777** để sửa lỗi Permission denied.

### Quyền file trong Git không giống quyền checkout

Git chủ yếu theo dõi **nội dung file và bit executable**, không lưu/khôi phục chính xác toàn bộ mode POSIX như 0640 hay 0600 cho mọi file. Một file inventory có quyền 0640 trong thư mục làm việc hôm nay vẫn có thể được checkout với quyền khác trên CI runner, tùy **umask** và hệ thống file.

Vì vậy, chính sách quyền của project trên runner phải được áp dụng bởi quy trình provisioning/checkout/umask và xác minh sau checkout. **Pull request approval** kiểm soát thay đổi nội dung, còn **filesystem permissions** kiểm soát truy cập cục bộ; cần cả hai.

## 5. Quản lý quyền thư mục: traverse, setgid, umask và ACL

### Chọn quyền thư mục khác quyền file

Cấu trúc phổ biến cho một nhóm vận hành:

~~~text
/home/automation/ansible-project/     automation:ansible-ops  0750
/home/automation/ansible-project/inventories/  automation:ansible-ops  0750
/home/automation/ansible-project/inventories/prod/  automation:ansible-ops  0750
/home/automation/ansible-project/inventories/prod/hosts.yml  automation:ansible-ops  0640
~~~

Nếu một tài khoản cần đọc inventory, nó phải có quyền traverse trên tất cả thư mục liên quan. Nếu team chỉ cần review thông qua Git server, **không nhất thiết** phải cấp quyền đọc trực tiếp trên filesystem production runner.

### Umask đặt mặc định khi tạo file mới

**umask** là tập bit bị loại khỏi mode mặc định khi process tạo file/thư mục. Ví dụ:

~~~bash
umask 027

# Với các lệnh tạo file thông thường, quyền khởi điểm thường không mở
# quyền cho others; quyền thực tế còn phụ thuộc chương trình và ACL.
umask
~~~

Umask **027** thường dẫn tới các file thông thường ban đầu có mode tối đa **0640**, thư mục tối đa **0750** trong trường hợp mặc định quen thuộc; nhưng **ứng dụng có thể yêu cầu mode riêng** và default ACL có thể ảnh hưởng kết quả. Không dựa hoàn toàn vào umask để bảo vệ private key hay file chứa secrets.

Khi cần mức riêng tư cao hơn cho artifact cục bộ:

~~~bash
umask 077
~~~

Tuy nhiên, umask 077 có thể khiến các thành viên nhóm hoặc runner khác không đọc được file cần chia sẻ. Hãy thiết kế policy theo từng quy trình, không áp dụng mù quáng toàn hệ thống.

### Thư mục cộng tác và setgid

Trong thư mục dành riêng cho một nhóm được phép cùng ghi, **setgid trên directory** có thể khiến file/thư mục mới kế thừa group của thư mục cha:

~~~bash
# Chỉ áp dụng cho thư mục cộng tác có phân quyền đã được phê duyệt
chmod 2770 /srv/ansible-shared
~~~

Mode **2770** gồm bit setgid và quyền **rwx** cho owner/group, không cấp quyền cho others. Nhưng mọi thành viên có quyền ghi ở đây có thể thay entry trong thư mục, nên **không dùng nó cho repository mà CI production thực thi nếu bất kỳ thành viên không được kiểm duyệt nào có thể ghi**.

Với yêu cầu quyền tinh hơn, **POSIX ACL** có thể cấp quyền cho user/group cụ thể hoặc tạo default ACL cho file mới. Kiểm tra bằng **getfacl**, **setfacl** khi được phép, đồng thời hiểu ảnh hưởng của ACL mask và filesystem. ACL không thay thế việc kiểm soát chủ thể nào được phép sửa playbook.

### Tránh thay đổi quyền đệ quy một cách thiếu kiểm soát

Lệnh như:

~~~bash
chmod -R 777 ansible-project
~~~

là một **anti-pattern**: cho phép mọi người đọc/ghi và có thể làm thay đổi nhiều file không liên quan. Ngay cả **chmod -R 750** cũng có thể đặt execute bit lên file dữ liệu không cần thực thi. Dùng chính sách riêng cho **directory** và **regular file**, áp dụng theo phạm vi rõ ràng và kiểm tra trước khi thay đổi.

## 6. Khai báo quyền file đích trong Ansible

Ansible cung cấp các module chính để quản lý quyền:

| Module | Công dụng | Thuộc tính liên quan |
| --- | --- | --- |
| **ansible.builtin.file** | Tạo thư mục, sửa owner/group/mode của file, link | **path, state, owner, group, mode, recurse** |
| **ansible.builtin.copy** | Chép nội dung hoặc file từ nguồn vào đích | **src/content, dest, owner, group, mode** |
| **ansible.builtin.template** | Render Jinja2 thành file đích | **src, dest, owner, group, mode, validate** |
| **ansible.builtin.stat** | Đọc metadata của file đích | **path, follow, get_checksum** |
| **ansible.builtin.assert** | Xác thực policy và làm job FAIL khi sai | **that, fail_msg** |
| **ansible.posix.acl** | Quản lý POSIX ACL khi hệ thống hỗ trợ | **path, entity, etype, permissions** |

Khi muốn module thực sự **đặt quyền ổn định**, nên khai báo **owner/group/mode rõ ràng**, thay vì dựa vào quyền file có sẵn hoặc default umask.

### Vì sao phải quote mode trong YAML?

Dùng:

~~~yaml
mode: '0640'
~~~

Không nên dựa vào:

~~~yaml
mode: 0640
~~~

YAML có các quy tắc phân tích số khác nhau giữa phiên bản/parser và ngữ cảnh. Mode dạng **chuỗi có dấu nháy** giúp Ansible hiểu octal theo ý muốn và tránh chuyển thành một số nguyên thập phân ngoài dự kiến. Với một số trường hợp, cú pháp octal như **0o640** có thể được dùng, nhưng cách biểu diễn chuỗi **'0640'** là rõ ràng, dễ review và nhất quán trong playbook.

### Phân biệt quyền trên file được copy và nguồn trên control node

~~~yaml
- name: Chép file không chứa secret lên host
  ansible.builtin.copy:
    src: files/app-banner.txt
    dest: /etc/example-app/banner.txt
    owner: root
    group: example-app
    mode: '0644'
  become: true
~~~

Mode ở đây áp dụng cho **/etc/example-app/banner.txt** trên managed node. File **files/app-banner.txt** trong repository vẫn có quyền theo filesystem của control node. Nếu file là private key hoặc config chứa secret, 0644 không phù hợp.

## 7. Ví dụ thực hành: triển khai cấu hình chứa secret với quyền đúng

Giả sử service Linux **example-app** chạy dưới tài khoản có primary/supplementary group **example-app**, và cấu hình được đọc từ **/etc/example-app/app.conf**. Nhóm vận hành muốn:

- Chỉ root được chỉnh file.
- Nhóm dịch vụ có quyền đọc file và traverse thư mục.
- Người dùng ngoài nhóm không có quyền truy cập.
- Mật khẩu database được lấy từ biến Vault, không hiển thị ra log/diff.
- Playbook có thể chạy lại mà không vô tình đổi quyền.

### 7.1. File template

**roles/app_config/templates/app.conf.j2**:

~~~jinja2
# Managed by Ansible. Do not edit directly.
listen_port={{ app_bind_port }}
log_level={{ app_log_level }}
db_password={{ vault_app_db_password }}
~~~

Template có tham chiếu đến secret, dù file source **.j2** không chứa giá trị thực. Sau render, file đích **có password plaintext** theo yêu cầu của ứng dụng; phải kiểm soát cả quyền file, quyền thư mục và bản sao lưu.

**Đầu vào có thể được mã hóa bằng Vault** trong group_vars/app/vault.yml. Lệnh tạo file mã hóa ví dụ:

~~~bash
ansible-vault create \
  inventories/prod/group_vars/app/vault.yml \
  --vault-id prod@prompt
~~~

Khi trình soạn thảo được mở, khai báo biến **vault_app_db_password** với giá trị thử phù hợp trong môi trường lab; dùng nguồn secret được quản lý trong production. Không thêm mật khẩu thực vào CLI argument hay source không mã hóa. Nếu dùng Git, bảo đảm file mới được mã hóa trước commit.

### 7.2. Playbook quản lý file và thư mục

Tạo **playbooks/harden-app-config.yml**:

~~~yaml
---
- name: Triển khai cấu hình example-app với quyền được kiểm soát
  hosts: app
  become: true
  gather_facts: false

  tasks:
    - name: Xác nhận các biến không nhạy cảm đã được nạp
      ansible.builtin.assert:
        that:
          - app_bind_port is integer
          - app_bind_port >= 1
          - app_bind_port <= 65535
          - app_log_level in ['info', 'warn', 'error']
        fail_msg: Biến cấu hình không hợp lệ.

    - name: Xác nhận biến bí mật có mặt
      ansible.builtin.assert:
        that:
          - vault_app_db_password is defined
          - vault_app_db_password is string
          - vault_app_db_password | length > 0
        quiet: true
        fail_msg: Chưa cấp credential hợp lệ.
      no_log: true

    - name: Tạo thư mục cấu hình có quyền traverse cho nhóm dịch vụ
      ansible.builtin.file:
        path: /etc/example-app
        state: directory
        owner: root
        group: example-app
        mode: '0750'

    - name: Render file cấu hình và giới hạn quyền đọc
      ansible.builtin.template:
        src: ../roles/app_config/templates/app.conf.j2
        dest: /etc/example-app/app.conf
        owner: root
        group: example-app
        mode: '0640'
      no_log: true
      diff: false

    - name: Đọc metadata của file đích sau khi triển khai
      ansible.builtin.stat:
        path: /etc/example-app/app.conf
        follow: false
        get_checksum: false
      register: deployed_config

    - name: Xác nhận quyền file đúng policy
      ansible.builtin.assert:
        that:
          - deployed_config.stat.exists
          - deployed_config.stat.isreg
          - deployed_config.stat.pw_name == 'root'
          - deployed_config.stat.gr_name == 'example-app'
          - deployed_config.stat.mode == '0640'
        fail_msg: File app.conf chưa đạt owner/group/mode yêu cầu.

    - name: Đọc metadata của thư mục chứa file
      ansible.builtin.stat:
        path: /etc/example-app
        follow: false
      register: config_dir

    - name: Xác nhận quyền thư mục đúng policy
      ansible.builtin.assert:
        that:
          - config_dir.stat.isdir
          - config_dir.stat.pw_name == 'root'
          - config_dir.stat.gr_name == 'example-app'
          - config_dir.stat.mode == '0750'
        fail_msg: Thư mục /etc/example-app chưa đạt quyền truy cập yêu cầu.
~~~

**Điều kiện sử dụng:** group **example-app** và account service tương ứng phải được tạo trước đó. Nếu group không tồn tại, task **file** có thể lỗi; không nên tự thay bằng group không phù hợp chỉ để playbook PASS.

Trong project thật, nên đưa task/template vào role **app_config** thay vì dùng đường dẫn template tương đối như ví dụ. Cách đặt đường dẫn trong **playbooks/** ở đây giúp thấy rõ file được đọc từ project; khi chuyển sang role, **src: app.conf.j2** sẽ được phân giải theo thư mục **templates/** của role.

**Lưu ý về bí mật:** **no_log: true** trên task render giúp che phần lớn kết quả task trong log Ansible, còn **diff: false** ngăn xuất diff của task đó. Chúng **không thay thế** bảo vệ file cuối cùng, temporary files, backup, log ứng dụng hoặc quyền của người có quyền root trên managed node.

### 7.3. Vì sao file và thư mục cần hai task riêng?

**ansible.builtin.file state: directory** tạo thư mục hoặc sửa metadata của thư mục. **ansible.builtin.template** tạo hoặc cập nhật file đích và đặt quyền theo chính sách. Nếu chỉ đặt **mode: '0640'** trên file mà thư mục cha là 0777 do lỗi trước đó, người dùng khác có thể có cơ hội thay thế hoặc thao tác với entry theo quyền directory.

Ngược lại, nếu thư mục bị đặt **0700 root:root**, tiến trình example-app không có quyền traverse, dù file là **0640 root:example-app**. Vì vậy cả hai điều kiện đều cần kiểm tra.

### 7.4. Kiểm tra theo phạm vi nhỏ

Trên control node/runner đã chuẩn bị Ansible và quyền truy cập:

~~~bash
# 1. Xác nhận host đích
ansible-playbook -i inventories/prod/hosts.yml \
  playbooks/harden-app-config.yml \
  --list-hosts --vault-id prod@prompt

# 2. Kiểm tra cú pháp
ansible-playbook -i inventories/prod/hosts.yml \
  playbooks/harden-app-config.yml \
  --syntax-check --vault-id prod@prompt

# 3. Check mode có giới hạn; không coi đây là bằng chứng đã ghi file
ansible-playbook -i inventories/prod/hosts.yml \
  playbooks/harden-app-config.yml \
  --limit app-prod-01 \
  --check --vault-id prod@prompt

# 4. Áp dụng thật khi được phê duyệt
ansible-playbook -i inventories/prod/hosts.yml \
  playbooks/harden-app-config.yml \
  --limit app-prod-01 \
  --vault-id prod@prompt
~~~

Tập lệnh giả định đã có host thật, SSH/become credential, group và cấu trúc project. IP trong inventory chỉ là ví dụ; **không chạy lên production nếu chưa có quyền và kế hoạch thay đổi**. Những task **stat/assert** chạy sau task tạo file có thể cần điều chỉnh trong **check mode**: khi file chưa tồn tại, check mode không tạo nó nhưng assert vẫn có thể FAIL. Đó là hạn chế mô phỏng, không phải bằng chứng module tạo file đã lỗi khi áp dụng thật.

Với file chứa password, **không bật --diff một cách tổng quát** nếu chưa kiểm soát mọi task nhạy cảm. Khi cần so sánh trạng thái, chỉ log metadata quyền và kết quả PASS/FAIL, không log nội dung file.

## 8. Kiểm toán quyền bằng stat và assert mà không đổi cấu hình

Sau triển khai hoặc trong pipeline định kỳ, nên có **audit playbook chỉ đọc**. Khi cần kiểm tra drift, không nên sửa quyền trước rồi mới báo PASS; nếu task audit tự sửa, đội vận hành không biết host đã từng sai quyền.

Ví dụ **playbooks/audit-config-perms.yml**:

~~~yaml
---
- name: Audit quyền của cấu hình example-app
  hosts: app
  become: true
  gather_facts: false

  tasks:
    - name: Đọc metadata thư mục
      ansible.builtin.stat:
        path: /etc/example-app
        follow: false
      register: directory_state

    - name: Đọc metadata tệp cấu hình
      ansible.builtin.stat:
        path: /etc/example-app/app.conf
        follow: false
        get_checksum: false
      register: file_state

    - name: So sánh metadata với baseline độc lập
      ansible.builtin.assert:
        that:
          - directory_state.stat.exists
          - directory_state.stat.isdir
          - directory_state.stat.mode == '0750'
          - directory_state.stat.pw_name == 'root'
          - directory_state.stat.gr_name == 'example-app'
          - file_state.stat.exists
          - file_state.stat.isreg
          - file_state.stat.mode == '0640'
          - file_state.stat.pw_name == 'root'
          - file_state.stat.gr_name == 'example-app'
        fail_msg: Phát hiện drift owner/group/mode trên host.
        success_msg: Quyền config đạt baseline.
~~~

Lệnh chạy:

~~~bash
ansible-playbook -i inventories/prod/hosts.yml \
  playbooks/audit-config-perms.yml \
  --limit app-prod-01
~~~

Audit này chỉ đọc metadata, nhưng vẫn cần quyền truy cập để **stat** file đích. Nó phù hợp làm **gating check** của CI/CD; một host có quyền sai khiến job trả FAIL. **Không có nghĩa tất cả cơ chế truy cập đã được chứng minh an toàn**: POSIX ACL, symlinks, bind mounts, SELinux/AppArmor, quyền thư mục cha và tài khoản service đều có thể ảnh hưởng kết quả.

### Kiểm tra người dùng ứng dụng có thật sự đọc được file

Đạt owner/group/mode không hoàn toàn chứng minh service account truy cập được, vì còn group membership, ACL và chính sách MAC (SELinux/AppArmor). Khi áp dụng trên lab, có thể bổ sung kiểm tra **không tiết lộ nội dung** bằng cách chạy một phép thử chỉ trả trạng thái:

~~~yaml
- name: Xác nhận tài khoản service có thể đọc config
  ansible.builtin.command:
    argv:
      - /usr/bin/test
      - -r
      - /etc/example-app/app.conf
  become: true
  become_user: example-app
  changed_when: false
~~~

Task giả định user **example-app** tồn tại và đường dẫn **/usr/bin/test** có trên host. **test -r** dùng quyền truy cập của tiến trình thực thi lệnh, nên có giá trị bổ sung cho phép thử thực tế, nhưng **không thay thế** test dịch vụ ứng dụng (vốn có thể hoạt động dưới sandbox, SELinux domain hoặc filesystem view khác).

Nếu account dịch vụ không được phép shell/login, cần thực hiện kiểm tra bằng cách phù hợp với mô hình security của host, không thay đổi chính sách đăng nhập chỉ để chạy phép thử.

## 9. Quyền của inventory, ansible.cfg và mã Ansible

### Inventory không nhất thiết chứa password nhưng vẫn nhạy cảm

Inventory có thể tiết lộ:

- IP nội bộ, tên máy và phân nhóm production.
- Thông tin kết nối, tên user dùng automation.
- Mối quan hệ giữa app, database, bastion hoặc service.
- Biến cấu hình có thể tiết lộ endpoint và chính sách.

Hơn nữa, **quyền ghi inventory** có thể nguy hiểm hơn quyền đọc: một người thay **ansible_host** có thể hướng playbook đến địa chỉ sai; thay group membership hoặc host vars có thể làm nhiều máy nhận cấu hình không mong muốn. Do đó:

1. Chỉ cho nhóm được phê duyệt sửa inventory production.
2. Review thay đổi inventory như thay đổi code.
3. Dùng branch protection/CODEOWNERS và kiểm tra host scope trước deploy.
4. Kiểm tra **--list-hosts**, giá trị hiệu lực và allowlist trong preflight.
5. Trên runner, checkout phải thuộc chủ thể tin cậy, không world-writable.

### ansible.cfg cũng cần được kiểm soát tính toàn vẹn

Một file **ansible.cfg** có thể ảnh hưởng đường dẫn inventory, collection paths, callback plugin, privilege escalation, remote temporary directory và nhiều hành vi thực thi. Người sửa được file này có thể thay cách Ansible kết nối và chạy code, ngay cả khi playbook chính không thay đổi.

Vì vậy, **ansible.cfg phải được review và không được cho tài khoản không tin cậy ghi**. Không coi một project world-writable là nơi an toàn để chạy job có credential production.

Ansible có cơ chế tránh tự nạp **ansible.cfg** từ **thư mục làm việc hiện tại nếu thư mục đó world-writable** trong tình huống kiểm tra bảo mật của Ansible, nhưng **không dựa vào cơ chế này để thay thế phân quyền hợp lý**, đặc biệt nếu user chỉ định file cấu hình theo đường dẫn rõ ràng.

### Tính toàn vẹn của playbook, role và template

Bảo vệ repository không chỉ vì file có thể chứa secret. Nếu một người trái phép sửa:

- **roles/.../tasks/main.yml**: có thể thêm task chạy với **become**.
- **templates/app.conf.j2**: có thể thay endpoint, mở cổng hoặc ghi bí mật vào nơi khác.
- **group_vars/host_vars**: có thể ghi đè biến quan trọng.
- **ansible.cfg**: có thể thay plugin/connection behavior.
- **requirements.yml**: có thể đổi collection/dependency được cài trong CI.

Các tệp này cần **code review**, nguồn dependency được pin và runner được bảo vệ. File mode 0644 không tự xấu nếu chỉ owner đáng tin có quyền ghi và others chỉ đọc; điều quan trọng hơn là **ai có quyền thay đổi nội dung được thực thi**.

## 10. Quản lý secrets, Vault, private key và temporary files

### Vault mã hóa nội dung, không cấp quyền filesystem

Với Ansible Vault:

~~~bash
# Chỉnh secret đã mã hóa mà không tạo file plaintext cố định bằng tay
ansible-vault edit \
  inventories/prod/group_vars/app/vault.yml \
  --vault-id prod@prompt
~~~

Vault giúp bảo vệ nội dung bí mật khi lưu trữ. Tuy nhiên:

- Người có khóa Vault và quyền đọc ciphertext có thể giải mã dữ liệu.
- Người có quyền sửa ciphertext/playbook có thể ảnh hưởng cách secret được sử dụng.
- Secret được giải mã trong bộ nhớ khi chạy; có thể được render ra file hoặc trả về từ module.
- Các file tạm của editor, artifact backup, log và stdout phải được quản lý riêng.

**Không lưu mật khẩu Vault trong thư mục project với mode 0644**, không commit tệp password vào Git và không đưa password vào command-line argument. Với CI, cấp khóa từ secret store/credential manager ở runtime và giới hạn quyền đọc của process.

### SSH private key

Private key nên nằm ở nơi được kiểm soát, với quyền thường như:

~~~bash
chmod 0700 "$HOME/.ssh"
chmod 0600 "$HOME/.ssh/ansible_deploy"
~~~

Đây là ví dụ kiểm soát quyền trên control node Linux. Cần bảo đảm **owner** phù hợp và tất cả thư mục cha cho phép truy cập đúng cách. Trên CI runner dạng ephemeral, nên cấp private key tạm trong phạm vi job được ủy quyền, hạn chế persistence và xóa sau job theo khả năng của nền tảng. Một SSH key có mode 0600 vẫn có thể bị lộ nếu tài khoản chạy job bị chiếm quyền hoặc key bị in vào log.

### Temporary files, become và file backups

Một số task cần tạo file tạm hoặc truyền module qua đường kết nối. Khi có tổ hợp **remote_user** và **become_user** đều là tài khoản không đặc quyền, Ansible có thể cần các cơ chế đặc biệt để user thực thi module đọc được dữ liệu tạm. Cần kiểm tra phiên bản Ansible, cơ chế **pipelining**, ACL và cách Ansible quản lý remote temp.

**Không bật các tùy chọn cho phép world-readable temporary files chỉ để né Permission denied**. Nếu buộc phải dùng, cần đánh giá rủi ro và giới hạn dữ liệu nhạy cảm; tốt hơn là sửa phương án privilege escalation, ACL hoặc runner theo chính sách.

Các module **template/copy** có thể hỗ trợ tạo backup khi được yêu cầu. Nếu backup chứa credential trước đó, bản backup cũng cần owner/group/mode, retention và chính sách xóa/mã hóa phù hợp. Bật **backup: true** không tự bảo đảm bản sao được bảo vệ theo policy của file mới.

### no_log và diff

Ví dụ:

~~~yaml
- name: Áp dụng một file chứa secret
  ansible.builtin.template:
    src: app.conf.j2
    dest: /etc/example-app/app.conf
    owner: root
    group: example-app
    mode: '0640'
  no_log: true
  diff: false
  become: true
~~~

**no_log** giúp hạn chế Ansible hiển thị dữ liệu nhạy cảm của task; **diff: false** tránh phát tán nội dung file khi job dùng diff mode. Chúng không xóa nội dung đã được ứng dụng log, không thay file permissions và không bảo vệ mọi plugin/callback tùy chỉnh nếu plugin đó xử lý dữ liệu sai.

## 11. Symlink, ACL, mount và SELinux: vượt ra ngoài mode cơ bản

Một file đích có đúng **mode: '0640'** chưa đủ để kết luận an toàn trong mọi tình huống.

### Symlink và đường dẫn đích

Nếu **/etc/example-app/app.conf** là symlink trỏ đến nơi khác, việc đọc metadata của link hay nội dung đích tùy **follow** và module. Vì vậy, khi file cấu hình bắt buộc là file thông thường, audit nên dùng:

~~~yaml
- name: Kiểm tra file không phải symlink
  ansible.builtin.stat:
    path: /etc/example-app/app.conf
    follow: false
  register: config_link_check

- name: File phải là file thường
  ansible.builtin.assert:
    that:
      - config_link_check.stat.exists
      - config_link_check.stat.isreg
      - not (config_link_check.stat.islnk | default(false))
~~~

Kết quả **stat.isreg** không chỉ chứng minh file tồn tại mà còn giúp phát hiện symlink/đích sai loại khi dùng **follow: false**. Tuy nhiên, còn có thể có symlink trên **thư mục cha**; các path quan trọng cần kiểm soát quyền sở hữu và khả năng ghi của toàn bộ chain.

### POSIX ACL

ACL cho phép cấp quyền ngoài ba lớp owner/group/others. Một file có mode 0640 vẫn có thể có ACL phức tạp khiến một user cụ thể đọc được hoặc không đọc được theo ACL mask. Để kiểm tra tại máy:

~~~bash
getfacl /etc/example-app/app.conf
getfacl /etc/example-app
~~~

Ansible có collection **ansible.posix** với module ACL trên hệ hỗ trợ. Khi dùng, cần bảo đảm collection và công cụ hệ thống cần thiết có trong môi trường thực thi; không tự áp dụng ACL cho toàn bộ hệ thống nếu chưa xác định tác động.

### SELinux và AppArmor

Trên host bật **SELinux** hoặc **AppArmor**, quyền POSIX có thể cho phép đọc nhưng chính sách MAC vẫn từ chối. Một file được tạo sai **SELinux context** cũng có thể khiến service lỗi sau deploy. Ansible **file/template/copy** hỗ trợ các lựa chọn SELinux liên quan trên hệ tương thích, nhưng cần căn cứ policy của OS và ứng dụng thực tế, không đặt context tùy tiện.

Tương tự, **NFS, CIFS, bind mount, container volumes** và hệ thống file đặc thù có thể có cách ánh xạ owner/UID/GID, ACL hoặc mode khác so với filesystem Linux thông thường. Trên host có container, cần xem cả UID/GID mapping giữa host và container.

## 12. Kiểm soát quyền trong CI/CD và Automation Controller

Một playbook chạy từ laptop có thể dùng file quyền riêng của developer, nhưng job CI/CD có thể dùng:

- **Ephemeral runner:** checkout project vào thư mục tạm, nhận credentials ngắn hạn.
- **Self-hosted runner:** có dữ liệu tích lũy giữa nhiều job, cần tách quyền và dọn workspace.
- **Execution Environment:** container có UID/GID và mount path khác host.
- **AWX/Automation Controller:** Project, Inventory, Credential, Execution Environment và Job Template có RBAC riêng.

### Nguyên tắc ranh giới tin cậy

1. **PR job từ mã chưa được tin cậy**: lint, syntax, test bằng dữ liệu giả; không có quyền đọc Vault password/SSH private key production.
2. **Deploy job sau review/approval**: dùng revision đã được duyệt, runner tin cậy và credential đúng môi trường.
3. **Inventory/host limit**: cố định hoặc kiểm tra allowlist trước khi apply, tránh cho workflow dùng extra vars tùy ý ghi đè chính sách.
4. **Workspace**: không dùng một thư mục có thể bị job thấp quyền sửa để chạy job production quyền cao tiếp theo.
5. **Artifacts/logs**: giới hạn quyền đọc và thời gian lưu, không thu thập full hostvars hoặc file đã render chứa mật khẩu.
6. **Runtime secrets**: cấp bởi secret store, AWX credential hoặc Vault password source theo job, không build vào image EE.

Trong AWX/Controller, quyền **được launch Job Template** không nên đồng nghĩa quyền sửa inventory, project, credentials hoặc approve production. Nếu một người có thể chạy trực tiếp JT production để bỏ qua workflow approval, filesystem permissions của project alone không thể bảo vệ quy trình.

### Preflight trước khi dùng credential production

Một pipeline thực tế nên xác nhận:

| Kiểm tra | Điều kiện cần |
| --- | --- |
| Repository revision | Git SHA đã review, working tree phù hợp policy |
| Project filesystem | Không world-writable; files/dirs đúng owner/group |
| Inventory | Đúng môi trường, host list và vars được phê duyệt |
| SSH/Vault credentials | Chỉ job được phép mới có quyền đọc |
| Execution Environment | Image/collection đúng bản đã kiểm thử |
| Remote config policy | Owner/group/mode của từng path quan trọng |
| Health hậu triển khai | Dịch vụ có thể đọc config và chạy đúng |
| Audit | Không lộ secrets, có bằng chứng PASS/FAIL |

**Không coi chmod thành công là deploy thành công.** Một service không đọc được file hoặc phản hồi HTTP lỗi vẫn phải được phát hiện qua hậu kiểm.

## 13. Sai lầm thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| Ansible báo Permission denied khi đọc inventory | User chạy job thiếu quyền trên file hoặc thư mục cha | Xem **namei -l**, owner/group, ACL và user runner |
| File cấu hình có mode 0644 dù chứa password | Module không đặt mode rõ hoặc dùng default không phù hợp | Chỉ định **mode: '0640'** hoặc 0600 phù hợp |
| Service không đọc được app.conf dù file là 0640 | Service account không thuộc group, thiếu traverse hoặc MAC policy | Kiểm tra group membership, thư mục cha, SELinux/AppArmor |
| Chạy chmod -R 777 để sửa lỗi | Mở quyền quá rộng, tạo rủi ro sửa/tải code trái phép | Quản lý từng loại path, owner/group và ACL |
| File YAML dùng mode không quote | Parser có thể hiểu sai số và Ansible đặt quyền ngoài ý muốn | Dùng **mode: '0640'** |
| Git checkout không giữ mode 0640 | Git không lưu toàn bộ quyền POSIX | Đặt umask/provision quyền trên runner và audit lại |
| Vault file mã hóa nhưng backup plaintext lộ | Secret được giải mã/render ra file khác | Bảo vệ file đích, backup, logs và artifact |
| CI fail vì không mở được SSH key | Key owner/mode không khớp runner user | Cấp key theo job và kiểm tra user, mode 0600 |
| File có quyền hợp lý nhưng vẫn bị deny | ACL mask, SELinux/AppArmor hoặc mount policy | Kiểm tra getfacl, security context và mount |
| File đích hóa ra là symlink | Path bị thay thế hoặc template xử lý link không như mong muốn | Audit **follow: false**, bảo vệ thư mục cha |
| Audit PASS dù task trước đã tự sửa drift | Không tách audit với remediation | Chạy playbook audit read-only trước apply |
| Tài khoản ngoài nhóm sửa được inventory | Project/parent dir có quyền ghi quá rộng | Giảm quyền ghi, branch protection, review |
| Chỉ có Vault nhưng private key vẫn lộ | Vault không mã hóa key cấp riêng | Secret manager, 0600, runner tách biệt |
| Ansible no_log nhưng secret vẫn trong log ứng dụng | no_log chỉ hạn chế logging của Ansible task | Phân loại output ở mọi lớp, bảo vệ log |
| Chạy **--check** PASS nhưng apply thật lỗi | Check mode không mô phỏng hết hoặc path chưa tồn tại | Staging/canary thật, hậu kiểm và rollback |

## 14. Quy trình áp dụng và kiểm chứng trước triển khai hàng loạt

Một quy trình thực tế có thể theo các cổng:

~~~mermaid
flowchart TD
    A[Review thay đổi quyền và inventory] --> B[Kiểm tra project/runner ACL và Vault]
    B --> C[Xem host đích, cú pháp và biến hiệu lực]
    C --> D[Audit quyền hiện có - read only]
    D --> E{Drift có được hiểu và phê duyệt?}
    E -- Không --> F[Dừng, điều tra]
    E -- Có --> G[Check mode trên canary]
    G --> H[Apply owner/group/mode có giới hạn]
    H --> I[Audit lại và test service đọc config]
    I --> J{PASS?}
    J -- Không --> K[Khoanh vùng, rollback có kiểm soát]
    J -- Có --> L[Mở rộng theo batch]
    L --> M[Hậu kiểm và lưu bằng chứng đã lọc secrets]
~~~

Các bước thao tác cần nhớ:

- **Phạm vi:** chọn inventory, **--list-hosts**, **--limit**, xác nhận nhóm canary.
- **Preflight:** kiểm tra các giá trị biến và đường dẫn trước khi dùng quyền **become**.
- **Audit read-only:** phát hiện quyền cũ đang lệch baseline trước khi sửa.
- **Preview:** dùng **--check** và có thể **--diff** cho task không nhạy cảm; không giả định check mode xử lý mọi tình huống.
- **Apply:** khai báo owner/group/mode rõ ràng, không dùng chmod đệ quy không kiểm soát.
- **Post-check:** dùng **stat/assert**, test quyền đọc dưới service user, kiểm tra service/health.
- **Bằng chứng:** lưu host, mode, owner, group, revision cấu hình, kết quả PASS/FAIL và thời điểm; **không log plaintext secret**.
- **Rollback:** biết cấu hình và owner/group/mode trước đó, bản backup an toàn và cách phục hồi service nếu thay quyền gây gián đoạn.

Khi đổi quyền các file quan trọng như SSH config, sudoers, firewall, private keys hoặc config database, cần kế hoạch truy cập khẩn cấp và canary. Thay quyền sai có thể tự khóa đường điều khiển Ansible.

## 15. Bài tập thực hành

**Bài 1 — Giải thích mode.** Phân tích sự khác nhau giữa 0640, 0600, 0750 và 0700. Vì sao file app.conf thường không cần execute bit, còn thư mục /etc/example-app cần traverse bit?

**Bài 2 — Permission denied trên thư mục cha.** File **/srv/project/inventories/prod/hosts.yml** có mode 0640 và group ansible-ops, runner là thành viên nhóm đó, nhưng Ansible không đọc được. Xác định các bước dùng **namei -l**, **stat** và **getfacl** để tìm nguyên nhân.

**Bài 3 — Bảo vệ rendered secret.** Một template sử dụng **vault_app_db_password**. Hãy viết task **template** tạo file root:example-app mode 0640, đặt no_log và diff false; mô tả lý do phải kiểm tra cả thư mục cha.

**Bài 4 — Audit không sửa.** Viết playbook chỉ dùng **stat** và **assert** để làm FAIL nếu file app.conf có owner/group/mode khác policy, kể cả khi Ansible vẫn có thể đọc file. Tại sao không dùng task file sửa mode ngay trước assert trong job audit?

**Bài 5 — Git và CI.** Một developer đặt inventory mode 0600 trên laptop, nhưng CI checkout vẫn tạo file có quyền rộng hơn. Giải thích lý do và đề xuất quyền project/umask/runner cùng quy tắc branch protection.

**Bài 6 — Quyền ghi project.** Tài khoản A không được sudo lên production, nhưng có thể sửa **ansible.cfg** và playbook mà CI production sẽ chạy với quyền cao. Phân tích cơ chế leo thang quyền gián tiếp và cách giảm rủi ro bằng review, RBAC và quyền ghi.

**Bài 7 — Symlink và MAC.** **stat.mode** cho file được báo đúng, nhưng service không đọc được; hoặc đường dẫn config là symlink. Hãy nêu cách kiểm tra follow=false, group membership, ACL, SELinux/AppArmor và thư mục cha.

**Bài 8 — Vault và backup.** File vault.yml đã được mã hóa, nhưng **template backup: true** tạo bản app.conf cũ chứa mật khẩu dạng rõ. Hãy đề xuất chính sách backup, phân quyền, retention và cách chứng minh không đưa dữ liệu vào log/CI artifact.

**Bài 9 — Kiểm tra trên nhiều host.** Viết kế hoạch triển khai sửa quyền cho 50 host: audit, phân tích drift, canary, check mode, apply theo batch, hậu kiểm bằng stat và health, rồi lưu manifest đã lọc secrets. Nêu điều kiện phải dừng rollout.

**Bài 10 — Lựa chọn quyền theo dịch vụ.** Nếu service chạy với user **example-app** nhưng không thuộc group được gán cho file, hãy chọn một trong các cách: đổi group file, sửa membership có kiểm soát, ACL cụ thể hoặc chạy service dưới user khác. Giải thích đánh đổi và bước hậu kiểm cần làm.

## 16. Ghi nhớ

- **Quyền file và quyền thư mục là hai lớp khác nhau**: cần đọc file và traverse mọi thư mục cha; quyền ghi thư mục có thể ảnh hưởng tính toàn vẹn của entry.
- **Đặt owner, group, mode rõ ràng trong Ansible** bằng **file**, **copy** hoặc **template**; dùng mode octal có quote như **'0640'**.
- **Bảo vệ cả control node và managed node**: mode của file đích không tự bảo vệ inventory, project, private key hoặc log trên runner.
- **Inventory và code là tài sản cần bảo vệ tính toàn vẹn**, kể cả khi không chứa password. Quyền ghi có thể nguy hiểm như quyền đọc secret.
- **Vault bảo vệ dữ liệu mã hóa khi lưu**, không tự bảo vệ file sau render, temporary files, backup, stdout hoặc secrets lúc chạy.
- **Tách audit read-only và remediation**: đo drift bằng **stat/assert** trước khi sửa, rồi xác nhận lại quyền và khả năng service đọc file.
- **Không sửa Permission denied bằng 777 hoặc world-readable temp**. Xác định đúng owner, group, ACL, umask, interpreter, account runner và chính sách MAC.
- **Kiểm soát CI/CD, AWX và Execution Environment**: branch review, runner identity, credential scope, inventory limit, mô hình phân quyền và artifact retention.
- **Canary và hậu kiểm là bắt buộc cho thay đổi quyền quan trọng**: mode đúng trên giấy chưa chứng minh dịch vụ hoạt động đúng.

Kiểm soát quyền tệp cấu hình, inventory và thư mục dự án giúp Ansible duy trì **bí mật, tính toàn vẹn và khả năng vận hành** của hạ tầng ở mọi môi trường. Một chính sách quyền tốt là chính sách được **khai báo rõ, kiểm tra được trên từng host, tương thích với tài khoản dịch vụ và không tạo đường vòng cho người hoặc job không được ủy quyền**.
