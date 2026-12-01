# Sử dụng `ansible.windows` và các collections bổ sung

## 1. Vai trò của collections khi tự động hóa Windows

Ansible có thể quản lý máy Windows từ một **control node** chạy Ansible, qua WinRM, PowerShell Remoting Protocol (PSRP) hoặc SSH đã cấu hình phù hợp. Playbook vẫn dùng YAML, inventory, biến Jinja2 và nguyên tắc mô tả trạng thái mong muốn như khi quản lý Linux, nhưng **module thao tác trên Windows phải phù hợp với Windows**: dịch vụ do Service Control Manager quản lý, tệp sử dụng đường dẫn Windows và ACL, registry thay cho nhiều tệp cấu hình, và việc cài tính năng hệ thống có cơ chế riêng.

Trong chương **Windows** của lộ trình tự động hóa cấu hình hạ tầng bằng Ansible, `ansible.windows` là collection chủ đạo cho tác vụ Windows phổ biến. Các collection bổ sung cung cấp chức năng sâu hơn như đồng bộ thư mục bằng Robocopy, cài phần mềm với Chocolatey hoặc quản trị đối tượng Active Directory. Chọn đúng collection giúp triển khai cùng cấu hình lên nhiều máy một cách nhất quán, có thể kiểm tra và tái sử dụng qua roles.

Sau bài này, bạn sẽ biết cách:

1. Phân biệt `ansible-core`, `ansible.windows` và những collection liên quan.
2. Tìm, cài, khóa phiên bản và tra cứu module theo **Fully Qualified Collection Name (FQCN)**.
3. Kết nối inventory Windows bằng WinRM HTTPS, kiểm chứng kết nối và giữ bí mật bằng Ansible Vault.
4. Viết một playbook cấu hình Windows Server bằng `win_feature`, `win_file`, `win_template`, `win_service` và `win_reboot`.
5. Chọn `community.windows`, `chocolatey.chocolatey`, `microsoft.ad` khi nhu cầu vượt ra ngoài module lõi.
6. Nhận diện rủi ro tương thích, reboot, xác thực, check mode và xử lý lỗi khi vận hành hàng loạt.

## 2. Phân biệt Ansible core, kết nối và collection

Một luồng chạy với Windows có ba lớp khác nhau:

```mermaid
flowchart TD
    A[Control node: ansible-core + Python] --> B[Inventory, playbook, variables, Vault]
    B --> C[Connection plugin: winrm / psrp / ssh]
    C --> D[Windows managed node: PowerShell + quyền phù hợp]
    E[Collections: ansible.windows, community.windows, chocolatey.chocolatey, microsoft.ad] --> A
    D --> F[Windows features, files, services, registry, AD]
```

- **`ansible-core`** cung cấp trình thực thi playbook, inventory, template engine và các connection plugin như `ansible.builtin.winrm` hoặc `ansible.builtin.psrp`. Control node cần thư viện Python tương ứng cho từng kết nối.
- **`ansible.windows`** chứa nhiều module và plugin quản lý Windows. Đây là collection riêng, không được phân phối bên trong gói `ansible-core` tối giản; gói Ansible cộng đồng đầy đủ có thể đã kèm collection này.
- **Managed Windows node** xử lý task bằng PowerShell và API của Windows; các Windows module tiêu chuẩn không đòi cài Python trên host như nhiều module Linux. Từng module có thể có yêu cầu thêm về PowerShell, Windows feature hoặc thư viện.
- **Collection bổ sung** có namespace riêng, vòng đời phiên bản và điều kiện hỗ trợ riêng. Cần cài collection trên **môi trường thực sự chạy `ansible-playbook`**, bao gồm execution environment khi sử dụng Controller/AWX.

Ví dụ một task cài tính năng IIS dùng FQCN `ansible.windows.win_feature`:

```yaml
- name: Bao dam IIS duoc cai tren Windows Server
  ansible.windows.win_feature:
    name: Web-Server
    state: present
```

Trong đó `ansible` là namespace, `windows` là tên collection, `win_feature` là module. Viết tên đầy đủ giúp xác định chính xác module khi nhiều collection cung cấp module tương tự hoặc khi nội dung được chuyển collection giữa các phiên bản.

## 3. Bản đồ các collection Windows thường dùng

| Collection | Tác vụ phù hợp | Module tiêu biểu | Điều kiện đáng chú ý |
|---|---|---|---|
| `ansible.windows` | Quản lý Windows file, dịch vụ, tính năng, registry, cập nhật, PowerShell | `win_file`, `win_copy`, `win_template`, `win_feature`, `win_service`, `win_regedit`, `win_updates`, `win_reboot` | Phiên bản collection phải tương thích `ansible-core` và phiên bản Windows |
| `community.windows` | Tính năng cộng đồng hoặc công cụ hệ thống đặc thù | `win_robocopy`, `win_psmodule`, `win_unzip`, `win_pester` | Kiểm tra tài liệu của từng module, trạng thái duy trì và dependencies |
| `chocolatey.chocolatey` | Quản lý phần mềm qua Chocolatey | `win_chocolatey`, `win_chocolatey_source`, `win_chocolatey_config` | Phụ thuộc Chocolatey, nguồn package, chính sách phần mềm và quyền cài đặt |
| `microsoft.ad` | Quản lý đối tượng và cấu hình Active Directory | `user`, `group`, `computer`, `domain`, `domain_controller` | Cần môi trường AD, PowerShell module `ActiveDirectory` và quyền phù hợp |

**Một số module trùng tên xuất hiện ở nhiều collection.** Chẳng hạn trang tài liệu của các phiên bản hiện hành có thể liệt kê `win_firewall_rule` hoặc `win_scheduled_task` ở những namespace khác nhau. Khi bảo trì playbook cũ, không mặc định rằng tên ngắn luôn trỏ đến nơi bạn tưởng: hãy tra `ansible-doc` theo FQCN và đối chiếu migration guide của phiên bản đang sử dụng.

### Chọn theo bài toán

| Yêu cầu | Lựa chọn ban đầu | Vì sao? |
|---|---|---|
| Tạo thư mục `C:\ProgramData\Demo`, copy cấu hình | `ansible.windows.win_file`, `ansible.windows.win_copy` | Module hiểu ngữ nghĩa filesystem Windows |
| Dựng tệp cấu hình có biến Jinja2 | `ansible.windows.win_template` | Kết xuất template từ control node sang Windows |
| Cài IIS trên Windows Server | `ansible.windows.win_feature` | Quản lý Windows Server Roles/Features |
| Cài một MSI có sẵn | `ansible.windows.win_package` | Tương tác với trình cài Windows; cần định danh package đúng |
| Cài công cụ từ feed Chocolatey được phép | `chocolatey.chocolatey.win_chocolatey` | Quản lý package thông qua Chocolatey |
| Đồng bộ hai thư mục ngay trên Windows | `community.windows.win_robocopy` | Dùng Robocopy ở máy đích |
| Tạo, sửa user trong Active Directory | `microsoft.ad.user` | Quản trị đối tượng AD, khác user cục bộ |
| Tạo user cục bộ trên máy Windows | `ansible.windows.win_user` | Không tạo tài khoản miền AD |

## 4. Chuẩn bị control node và cài collections

Giả sử control node Linux hoặc một môi trường chạy Ansible được hỗ trợ, có Python và kết nối mạng đến nguồn cung cấp collections. Máy Windows đích phải thuộc phiên bản Windows được hỗ trợ, có PowerShell phù hợp, đã cấu hình listener WinRM/PSRP hoặc SSH, firewall và quyền truy cập. Ví dụ trong bài sử dụng **WinRM qua HTTPS**, cổng 5986.

### 4.1. Xem phiên bản và module sẵn có

```bash
# Xem Ansible va phien ban ansible-core tren control node.
ansible --version

# Liet ke collections da cai o cac duong dan co the tim thay.
ansible-galaxy collection list

# Kiem tra tai lieu module; neu thieu collection se bao loi.
ansible-doc -t module ansible.windows.win_feature

# Xem plugin ket noi WinRM va cac tuy chon cua no.
ansible-doc -t connection ansible.builtin.winrm
```

Không dùng `ansible-galaxy collection list` để tìm nội dung trên Internet: lệnh này liệt kê những collection **đã cài**. Để tìm bản phát hành và tài liệu, dùng [Ansible Galaxy](https://galaxy.ansible.com) hoặc Automation Hub được tổ chức chỉ định. Sau đó kiểm tra điều kiện tương thích từng phiên bản.

### 4.2. Cài các collection cần dùng

```bash
# Cai rieng collection neu moi truong chua co.
ansible-galaxy collection install ansible.windows
ansible-galaxy collection install community.windows
ansible-galaxy collection install chocolatey.chocolatey
ansible-galaxy collection install microsoft.ad
```

Các lệnh trên phù hợp để khám phá hoặc làm lab. Chúng không khóa phiên bản; khi triển khai doanh nghiệp, nên sử dụng `requirements.yml` do đội vận hành duyệt:

```yaml
# requirements.yml - cac so phien ban chi minh hoa mot bo da tra cuu.
---
collections:
  - name: ansible.windows
    version: '3.9.2'
  - name: community.windows
    version: '3.3.0'
  - name: chocolatey.chocolatey
    version: '1.6.0'
  - name: microsoft.ad
    version: '1.12.1'
```

Các phiên bản ví dụ được chọn từ trang tài liệu collection lúc biên soạn bài; **không mặc nhiên là bản mới nhất, tương thích với mọi `ansible-core`, hoặc được tổ chức phê duyệt**. Trong công việc thật, thay bằng bộ phiên bản đã kiểm tra cùng nhau và khóa đúng bản đó. Chỉ liệt kê collection dự án thực sự sử dụng để giảm phụ thuộc.

```bash
ansible-galaxy collection install -r requirements.yml
ansible-galaxy collection list

# Kiem tra duong dan va tai lieu cua cac module cu the.
ansible-doc -t module ansible.windows.win_template
ansible-doc -t module community.windows.win_robocopy
ansible-doc -t module chocolatey.chocolatey.win_chocolatey
ansible-doc -t module microsoft.ad.user
```

Nếu máy không có Internet, cài qua registry nội bộ, Automation Hub hoặc các artifact collection đã được phê duyệt. Một collection có thể được cài ở nhiều đường dẫn hoặc trong image execution environment khác nhau; phải kiểm tra **runtime thực sự nạp phiên bản nào**, không chỉ dựa vào bản vừa tải trên máy cá nhân.

### 4.3. Thư viện cho kết nối Windows

Connection plugin `winrm` chạy ở control node và cần thư viện **`pywinrm`**; `psrp` cần **`pypsrp`**. Những gói Python này khác với Ansible collection và không tự xuất hiện chỉ vì đã cài `ansible.windows`.

```bash
# Lenh minh hoa trong Python environment cua Ansible.
python -m pip install pywinrm

# Neu chon ket noi PSRP, cai dependency tuong ung thay vi dung pywinrm.
python -m pip install pypsrp
```

Trong môi trường chuẩn, nên khóa phiên bản Python dependencies, sử dụng virtual environment hoặc execution environment và đáp ứng phương thức authentication (ví dụ Kerberos) theo tài liệu hệ thống. Không nên cài tùy tiện vào Python môi trường toàn cục của máy điều khiển.

## 5. Inventory Windows và bảo vệ thông tin đăng nhập

Ví dụ dự án:

```text
windows-ansible/
├── inventory/
│   ├── hosts.yml
│   └── group_vars/
│       └── windows/
│           └── vault.yml       # Tep ma hoa bang Ansible Vault
├── templates/
│   └── banner.txt.j2
├── playbooks/
│   └── windows-baseline.yml
└── requirements.yml
```

Ví dụ inventory sử dụng tài khoản miền Windows qua NTLM trên HTTPS:

```yaml
# inventory/hosts.yml
---
all:
  children:
    windows:
      hosts:
        win01.example.test:
          ansible_host: 192.0.2.40
        win02.example.test:
          ansible_host: 192.0.2.41
      vars:
        ansible_connection: ansible.builtin.winrm
        ansible_port: 5986
        ansible_winrm_scheme: https
        ansible_winrm_transport: ntlm
        ansible_winrm_server_cert_validation: validate
        ansible_user: 'LAB\svc_ansible'
        ansible_password: '{{ vault_windows_password }}'
```

Tên máy, IP thuộc dải tài liệu và domain `LAB` đều là ví dụ; máy thực tế cần DNS/địa chỉ, user, chứng chỉ và chính sách WinRM hợp lệ. Biến `vault_windows_password` phải được nạp từ tệp đã mã hóa `inventory/group_vars/windows/vault.yml`, hoặc được cấp bằng cơ chế quản lý secrets tương đương. Không commit mật khẩu dạng rõ trong inventory.

Để tạo biến bí mật với Ansible Vault mà không tạo tệp plaintext trong repo:

```bash
ansible-vault create --vault-id windows@prompt inventory/group_vars/windows/vault.yml
```

Trong trình soạn thảo Vault, nhập YAML có cấu trúc như sau rồi lưu dưới dạng mã hóa:

```yaml
# Noi dung logic truoc khi ma hoa; khong luu rieng duoi dang plaintext.
vault_windows_password: '<mat-khau-duoc-cap-tu-kho-bi-mat>'
```

Sau đó kiểm tra kết nối:

```bash
ansible -i inventory/hosts.yml windows \
  -m ansible.windows.win_ping \
  --vault-id windows@prompt
```

`win_ping` kiểm tra kết nối và khả năng thực thi module Windows; nó **không phải gói ICMP ping**. Nếu thất bại, kiểm tra listener WinRM HTTPS, chứng chỉ máy chủ, mạng/firewall, authentication và thư viện Python ở control node theo đúng thứ tự. Không sửa lỗi chứng chỉ bằng cách tắt xác minh TLS trong production.

**Kerberos, NTLM, CredSSP và PSRP:** Với domain và chính sách phù hợp, Kerberos thường là lựa chọn tốt để xác thực; NTLM có thể dùng trong một số trường hợp nhưng cần kết nối được bảo vệ. CredSSP/ủy quyền credential chỉ nên cấp khi có nhu cầu truy cập tài nguyên qua bước nhảy thứ hai và đã cân nhắc rủi ro. Nếu dùng `psrp`, chuyển `ansible_connection` và các biến cấu hình theo plugin `ansible.builtin.psrp`; không sao chép nguyên tham số `ansible_winrm_*` sang PSRP mà chưa đọc tài liệu của plugin. SSH cũng là tùy chọn trong các phiên bản hỗ trợ, nhưng cần cấu hình OpenSSH và PowerShell shell phù hợp.

## 6. Bài thực hành: một playbook Windows Server hoàn chỉnh

**Mục tiêu lab:** Trên nhóm Windows Server đã được phép quản trị, tạo thư mục dữ liệu, sinh tệp trạng thái từ Jinja2, bảo đảm IIS Web Server được cài, khởi động dịch vụ IIS và xử lý reboot nếu Windows báo cần. Bài tập dùng `ansible.windows` và inventory ở mục 5. Không chạy nguyên playbook trên Windows 10/11 vì `win_feature` dành cho Windows Server.

### 6.1. Chuẩn bị template

```jinja2
{# templates/banner.txt.j2 #}
Managed by Ansible
Machine: {{ inventory_hostname }}
Environment: {{ windows_lab_environment }}
Release label: {{ windows_lab_release }}
```

Tệp mẫu nằm trên control node. Module `win_template` kết xuất biến Jinja2 trước khi chuyển tệp kết quả tới Windows. Các giá trị như release, cổng, tên dịch vụ có thể đến từ inventory hoặc role defaults; giá trị bí mật vẫn phải được bảo vệ bằng Vault hoặc kho secrets.

### 6.2. Playbook cấu hình và kiểm tra trạng thái

```yaml
# playbooks/windows-baseline.yml
---
- name: Cau hinh Windows Server theo nhom nho
  hosts: windows
  gather_facts: false
  serial: 1
  vars:
    windows_lab_environment: training
    windows_lab_release: '1.0.0'
    windows_lab_data_dir: 'C:\ProgramData\AnsibleLab'

  tasks:
    - name: Kiem tra ket noi Windows
      ansible.windows.win_ping:

    - name: Tao thu muc du lieu cua lab
      ansible.windows.win_file:
        path: '{{ windows_lab_data_dir }}'
        state: directory

    - name: Ket xuat tep trang thai qua Jinja2
      ansible.windows.win_template:
        src: ../templates/banner.txt.j2
        dest: '{{ windows_lab_data_dir }}\banner.txt'

    - name: Cai Windows Server feature IIS
      ansible.windows.win_feature:
        name: Web-Server
        state: present
      register: iis_feature_result

    - name: Khoi dong lai neu IIS yeu cau
      ansible.windows.win_reboot:
        reboot_timeout: 1800
      when: iis_feature_result.reboot_required | default(false)

    - name: Dam bao dich vu IIS dang chay va tu khoi dong
      ansible.windows.win_service:
        name: W3SVC
        state: started
        start_mode: auto

    - name: Doc thong tin dich vu IIS sau trien khai
      ansible.windows.win_service_info:
        name: W3SVC
      register: iis_service_info

    - name: Xac nhan IIS service dang hoat dong
      ansible.builtin.assert:
        that:
          - iis_service_info.exists
          - iis_service_info.services[0].state == 'started'
        fail_msg: 'Dich vu W3SVC khong o trang thai started'
```

Các phần trong playbook phối hợp như sau:

1. `win_ping` xác nhận Ansible có thể gọi module trên Windows. Nó không kiểm tra ICMP.
2. `win_file` bảo đảm thư mục tồn tại; `win_template` quản lý nội dung tệp theo các biến Jinja2. Đường dẫn Windows được đặt trong dấu nháy đơn YAML để ký tự `\` không bị diễn giải thành escape sequence của chuỗi dấu nháy kép.
3. `win_feature` cài role/feature `Web-Server` **chỉ dành cho Windows Server** và trả về cờ `reboot_required` khi Windows cần khởi động lại.
4. `win_reboot` được gọi khi cần và chờ máy có thể nhận lại kết nối. Đối với máy khởi động chậm, xem xét `post_reboot_delay` và kiểm tra dịch vụ phụ thuộc.
5. `win_service` đặt dịch vụ `W3SVC` ở trạng thái `started` và kiểu khởi động tự động. `win_service_info` + `assert` giúp xác nhận kết quả cuối.
6. `serial: 1` xử lý lần lượt mỗi máy, giảm tác động so với cấu hình đồng thời toàn bộ Windows Server. Trong triển khai thật có thể dùng nhóm canary, maintenance window và health check ứng dụng.

Playbook minh họa yêu cầu quyền quản trị để cài IIS và quản lý service. Nó không cấu hình site nội dung, chứng chỉ HTTPS hoặc firewall để công bố ứng dụng; những phần đó cần playbook/role riêng phù hợp chính sách.

### 6.3. Chạy thử và vận hành

```bash
# Kiem tra cu phap truoc khi dung credential va ket noi may dich.
ansible-playbook -i inventory/hosts.yml \
  playbooks/windows-baseline.yml --syntax-check

# Thu du bao thay doi; can nho mot so module Windows chi ho tro check mode mot phan.
ansible-playbook -i inventory/hosts.yml \
  playbooks/windows-baseline.yml --vault-id windows@prompt --check

# Chay tren Windows Server lab sau khi da xem xet thay doi.
ansible-playbook -i inventory/hosts.yml \
  playbooks/windows-baseline.yml --vault-id windows@prompt

# Chay lai de kiem tra tinh idempotent.
ansible-playbook -i inventory/hosts.yml \
  playbooks/windows-baseline.yml --vault-id windows@prompt
```

Mặc dù nhiều module trạng thái có tính **idempotent**, không nên suy luận rằng mọi task Windows đều hỗ trợ `--check` hoàn chỉnh. Những task chỉ chạy khi có file hoặc feature vừa được tạo cũng có thể không thành công ở lần chạy `--check` ban đầu. Sau lượt chạy thực hợp lệ, đối chiếu `changed`, các task reboot và trạng thái dịch vụ ở lần chạy lặp lại. Thực hiện trong lab hoặc cửa sổ bảo trì được phê duyệt trước khi mở rộng inventory.

## 7. Module Windows cơ bản và cách chọn đúng

| Nhu cầu | Module từ `ansible.windows` | Ghi chú |
|---|---|---|
| Kiểm tra kết nối | `win_ping` | Không phải ping mạng kiểu ICMP |
| Đọc thông tin Windows | `setup` | Có thể dùng khi bật `gather_facts`; chi phí phụ thuộc host |
| Tạo/xóa thư mục hoặc tệp | `win_file` | Không tương đương mọi tùy chọn của `ansible.builtin.file` |
| Sao chép tệp tĩnh từ controller | `win_copy` | Chọn `win_template` nếu nội dung cần Jinja2 |
| Sinh tệp cấu hình theo biến | `win_template` | Chú ý encoding, CRLF và đường dẫn Windows |
| Tải tệp HTTP(S) trực tiếp trên máy Windows | `win_get_url` | Host Windows cần kết nối được URL và có quyền truy cập |
| Cài MSI/EXE có cơ chế nhận diện | `win_package` | Cần xem yêu cầu silent install và product identifier |
| Cài Windows Server Features | `win_feature` | Không dùng thay cho optional features của Windows client |
| Quản lý dịch vụ | `win_service`, `win_service_info` | `started` khác `restarted`; tránh restart vô điều kiện |
| Thay đổi registry | `win_regedit`, `win_reg_stat` | Kiểm tra kiểu dữ liệu và hive trước khi ghi |
| Quản lý user hoặc group cục bộ | `win_user`, `win_group` | Không thay module quản trị Active Directory |
| Bản vá Windows | `win_updates` | Có thể mất nhiều thời gian và yêu cầu reboot |
| Khởi động lại | `win_reboot` | Quản lý chờ kết nối hồi phục sau reboot |
| Chạy PowerShell tùy biến | `win_powershell` | Cho kết quả có cấu trúc; tự khai báo `changed` nếu cần |
| Chạy chương trình/lệnh | `win_command`, `win_shell` | Chỉ dùng khi thiếu module trạng thái phù hợp |

### `win_copy` so với `win_template`

```yaml
- name: Chep tep tinh vao may Windows
  ansible.windows.win_copy:
    src: ../files/readme.txt
    dest: 'C:\ProgramData\AnsibleLab\readme.txt'

- name: Ket xuat cau hinh co bien Jinja2
  ansible.windows.win_template:
    src: ../templates/banner.txt.j2
    dest: 'C:\ProgramData\AnsibleLab\banner.txt'
```

Trong ví dụ, `src` là đường dẫn **tương đối so với playbook** (hoặc tệp được tìm theo cơ chế tìm kiếm của role nếu task nằm trong role). Cần chuẩn bị tệp `files/readme.txt` nếu chạy đoạn minh họa. `win_copy` thường sao chép từ control node sang Windows; với `remote_src: true`, nguồn được đọc ngay trên Windows. Đối với tệp lớn, cân nhắc tải trực tiếp bằng `win_get_url` để tránh truyền qua WinRM nếu mạng cho phép.

### `win_powershell` và thao tác chỉ đọc

```yaml
- name: Doc trang thai W3SVC ma khong bao thay doi
  ansible.windows.win_powershell:
    script: |
      $Ansible.Changed = $false
      Get-Service -Name W3SVC | Select-Object Name, Status
  register: powershell_service_result
```

`win_powershell` thích hợp khi cần logic PowerShell và dữ liệu có cấu trúc. Với script chỉ truy vấn, đặt `$Ansible.Changed = $false` để task không luôn bị coi là thay đổi. Nếu script có side effect, tự thiết kế điều kiện, xác thực đầu vào và xử lý `changed`/`failed` cho đúng; ưu tiên module chuyên dụng khi module đó đã hỗ trợ mục tiêu.

### Cập nhật Windows có thể cần reboot

```yaml
# Task minh hoa cho maintenance window rieng, KHONG mac dinh chay moi lan deploy.
- name: Cai cac ban va bao mat duoc Windows Update cung cap
  ansible.windows.win_updates:
    category_names:
      - SecurityUpdates
      - CriticalUpdates
    state: installed
    reboot: true
```

Module dùng dịch vụ cập nhật đang được máy cấu hình (Windows Update/Microsoft Update/WSUS...). `reboot: true` cho phép tự xử lý reboot theo khả năng module và có thể kéo dài thời gian job. Việc patch cần maintenance window, quy trình approval, nguồn update phù hợp và kiểm tra sức khỏe hệ thống sau reboot. WinRM có các giới hạn đối với một số API và installer; xem hướng dẫn Windows của Ansible khi thao tác bị chặn dù tài khoản có quyền admin.

## 8. `community.windows`: chức năng mở rộng và tình huống đồng bộ

Khi module chuẩn chưa hỗ trợ một nhu cầu, hãy tra cứu `community.windows`. Ví dụ **Robocopy** rất hữu ích nếu muốn đồng bộ giữa **hai đường dẫn trên chính máy Windows**:

```yaml
- name: Dong bo tep tu thu muc staging sang thu muc ung dung
  community.windows.win_robocopy:
    src: 'C:\AnsibleStaging\Content'
    dest: 'C:\App\Content'
    recurse: true
```

Module này thực thi Robocopy trên Windows target; nó **không tự truyền dữ liệu từ control node** giống `win_copy`. Tùy chọn `purge: true` có thể xóa những tệp ở đích không còn ở nguồn, nên chỉ dùng khi có yêu cầu rõ ràng và đã kiểm tra thư mục đích. Với nhu cầu PowerShell module, kiểm thử Pester hoặc xử lý ZIP, có thể tìm thêm `community.windows.win_psmodule`, `community.windows.win_pester`, `community.windows.win_unzip` theo tài liệu của bản collection đã cài.

**Lưu ý migration và tên trùng:** Không dựa vào tên ngắn `win_scheduled_task` hoặc `win_firewall_rule` mà bỏ qua namespace. Một số phiên bản/hệ sinh thái có module tương ứng ở cả `ansible.windows` và `community.windows`; hãy dùng FQCN được hỗ trợ trong tập phiên bản mà bạn đã khóa và kiểm tra các thay đổi khi nâng cấp.

## 9. `chocolatey.chocolatey`: quản lý phần mềm từ feed

Windows Server có thể cần công cụ hỗ trợ như 7-Zip hoặc Git. Nếu tổ chức dùng **Chocolatey**, module `chocolatey.chocolatey.win_chocolatey` có thể quản lý trạng thái gói và nguồn cung cấp gói qua feed đã được phê duyệt.

```yaml
# Giai doan nay gia dinh Chocolatey da duoc cai va source ten internal_repo da duoc cau hinh.
- name: Dam bao goi 7zip co mat tu Chocolatey feed noi bo
  chocolatey.chocolatey.win_chocolatey:
    name: 7zip
    state: present
    source: internal_repo
```

Ví dụ cố ý sử dụng nguồn `internal_repo` giả định đã được cấu hình trên host; phải thay bằng tên source được quản trị viên tạo. Module có thể hỗ trợ bootstrap Chocolatey nếu chưa cài, nhưng trong môi trường doanh nghiệp cần kiểm soát **nguồn bootstrap, quyền cài đặt, checksum, giấy phép và proxy** trước khi cho phép thực thi. Không tự động lấy package từ feed công khai nếu chính sách tổ chức yêu cầu kho nội bộ.

`state: present` bảo đảm gói đã được cài theo semantics của Chocolatey, nhưng không đồng nghĩa luôn cập nhật bản mới nhất; `state: latest` có thể thay đổi máy theo các bản phát hành mới và cần được kiểm soát riêng. Nếu chỉ có MSI/EXE và không sử dụng Chocolatey, ưu tiên `ansible.windows.win_package` cùng tham số và trạng thái thích hợp.

## 10. `microsoft.ad`: quản trị đối tượng trong Active Directory

`microsoft.ad` dành cho các thao tác Active Directory (user, group, computer, domain/controller). Đừng nhầm nó với `ansible.windows.win_user`, vốn quản lý **tài khoản cục bộ** của một máy Windows.

Ví dụ tạo tài khoản lab tại một OU có sẵn:

```yaml
# Chi chay trong domain lab duoc phep, va OU=Training phai ton tai.
- name: Dam bao tai khoan AD lab ton tai
  microsoft.ad.user:
    identity: svc_training_app
    path: 'OU=Training,DC=example,DC=test'
    password: '{{ vault_ad_lab_password }}'
    state: present
  no_log: true
```

Đoạn này có tác động lên directory thực: chỉ dùng trong môi trường đã cấp quyền và đã có biến `vault_ad_lab_password` được bảo vệ. `microsoft.ad.user` cần chạy trên Windows host có PowerShell module **`ActiveDirectory`** và quyền thao tác AD thích hợp. Nếu thực thi trên member server thay vì domain controller, có thể cần credential delegation hoặc khai báo thông tin xác thực AD riêng theo yêu cầu module. Mật khẩu kết nối WinRM, mật khẩu thao tác AD và bí mật trong Vault có thể là **ba credential khác nhau**.

Các module/role AD từng nằm trong những collection cũ có thể đã được chuyển namespace. Khi nâng cấp, xem migration guide chính thức, đối chiếu FQCN, tham số, hành vi idempotent và môi trường đích trước khi chạy thay đổi lên domain thật.

## 11. Đưa Windows collections vào roles và playbook dùng chung

Với nhiều máy và nhiều môi trường, nên nhóm cấu hình cùng trách nhiệm thành **role**. Ví dụ role `windows_baseline` chứa task cập nhật registry, bảo đảm thư mục, đặt thông số dịch vụ và xử lý reboot; role `iis_webserver` riêng quản lý tính năng IIS và nội dung site. Playbook chọn nhóm máy và tham số còn role thực hiện trạng thái mong muốn.

```text
windows-ansible/
├── inventory/
├── requirements.yml
├── playbooks/
│   └── site.yml
└── roles/
    └── windows_baseline/
        ├── tasks/
        │   └── main.yml
        ├── handlers/
        │   └── main.yml
        ├── templates/
        │   └── banner.txt.j2
        └── defaults/
            └── main.yml
```

Một playbook có thể gọi role như sau:

```yaml
---
- name: Quan ly cau hinh Windows
  hosts: windows
  serial: 1
  roles:
    - role: windows_baseline
      windows_baseline_environment: production
```

Trong role, bạn có thể giữ **FQCN** cho module, ví dụ `ansible.windows.win_file`. Có thể khai báo `collections:` tại play/role để rút ngắn tên module trong một số trường hợp, nhưng điều đó **không tự cài collection** và có thể làm việc giải quyết tên module khó theo dõi khi hệ thống lớn. FQCN giúp review rõ ràng hơn, nhất là khi tích hợp module từ nhiều namespace.

Các biến mà người triển khai cần tùy chỉnh, chẳng hạn thư mục ứng dụng, port hoặc feature bật/tắt, nên nằm ở `defaults/main.yml` của role. Giá trị theo môi trường có thể nằm ở inventory/group_vars. Biến nhạy cảm có thể nằm trong Vault hoặc secret manager, còn quyền kết nối phải được cấp riêng. Các task liên quan reboot/restart nên gắn điều kiện dựa trên kết quả thay đổi, tránh làm gián đoạn dịch vụ ở mỗi lần chạy.

### Handlers dành cho restart dịch vụ

```yaml
# roles/windows_baseline/tasks/main.yml (doan minh hoa)
- name: Trien khai tep cau hinh cho ung dung Windows
  ansible.windows.win_template:
    src: app.ini.j2
    dest: 'C:\ProgramData\DemoApp\app.ini'
  notify: Restart DemoApp service
```

```yaml
# roles/windows_baseline/handlers/main.yml
- name: Restart DemoApp service
  ansible.windows.win_service:
    name: DemoApp
    state: restarted
```

Ví dụ giả định `DemoApp` đã tồn tại và thư mục đích đã được tạo. Handler chỉ được thông báo khi task template có kết quả `changed`, nên tránh restart vô ích. Nếu nhiều task cùng `notify` một handler trong cùng chu kỳ, Ansible thường chạy handler đó một lần tại điểm xử lý handler. Đừng dùng `state: restarted` cho task thông thường ở mọi lần play nếu không có nhu cầu; khác với `state: started`, trạng thái `restarted` chủ động khởi động lại dịch vụ.

## 12. Khác biệt Windows phải nhớ khi dùng module

### 12.1. Đường dẫn, dấu nháy và template

Windows thường dùng đường dẫn như `C:\ProgramData\App\config.ini`. Trong YAML, viết đường dẫn này bằng **nháy đơn** thường dễ đọc và tránh việc `\` bị diễn giải như escape trong chuỗi nháy kép. Khi template chứa JSON/XML, dùng bộ lọc Jinja2 phù hợp (`to_json`, escape đúng định dạng), xem encoding/BOM và newline. Không phải nội dung tệp cấu hình của mọi chương trình Windows đều chấp nhận cùng kiểu dòng kết thúc.

### 12.2. Quyền truy cập là ACL, không phải Unix mode

Không áp dụng máy móc `owner`, `group`, `mode: '0644'` của Linux cho các module Windows. Windows có ACL và quyền kế thừa; dùng `ansible.windows.win_acl`, `win_acl_inheritance` và module liên quan khi thật sự cần quản lý quyền. Thay đổi ACL có thể khóa tài khoản dịch vụ hoặc người vận hành khỏi thư mục; kiểm tra SID, nhóm và inheritance trước khi triển khai rộng.

### 12.3. Cài phần mềm không giống cài Linux package

Windows Server Role/Feature (`win_feature`), Windows Optional Feature (`win_optional_feature`), MSI/EXE (`win_package`), Chocolatey package (`win_chocolatey`) là **những loại tài nguyên khác nhau**. Đừng thay mọi thao tác bằng `win_shell` chạy installer thủ công. Chọn module chuyên dụng để có nhận biết trạng thái, kiểm tra yêu cầu khởi động lại và xử lý lỗi tốt hơn. Một số installer chạy qua WinRM có thể bị giới hạn bởi session không tương tác, token, quyền mạng hoặc API Windows.

### 12.4. Remote session và bài toán double-hop

Ví dụ Ansible kết nối `win01` rồi một task trên `win01` truy cập `\\fileserver\packages`. Quyền mà phiên WinRM dùng để đăng nhập **không mặc nhiên được ủy quyền** cho máy thứ hai. Đây là vấn đề double-hop. Đọc tài liệu xác thực WinRM/PSRP để chọn credential delegation thích hợp, hoặc đổi thiết kế: tải/copy package qua control node hoặc registry HTTP(S) tin cậy. Không bật CredSSP hoặc chia sẻ tài khoản đặc quyền rộng chỉ để tránh một lỗi truy cập mạng.

### 12.5. Kiểm soát việc chạy lặp lại

Nhiều module như `win_file`, `win_feature`, `win_service` mô tả trạng thái mong muốn và có thể chạy lại mà không thay đổi nếu hệ thống đã đúng. Ngược lại, lệnh chạy qua `win_shell`/`win_command` có thể được coi là thay đổi mỗi lần nếu không có điều kiện cụ thể. Dùng module chuyên dụng, `when`, `changed_when`, `creates` nếu module có hỗ trợ, hoặc tự kiểm tra trạng thái trước khi chạy lệnh.

## 13. Kiểm chứng trước khi vận hành nhiều máy

Quy trình gợi ý cho một thay đổi Windows:

```mermaid
flowchart LR
    A[Khóa versions và tài liệu FQCN] --> B[Kiểm tra inventory, Vault, WinRM]
    B --> C[--syntax-check và --check]
    C --> D[Chạy trên một Windows Server lab]
    D --> E[Đọc changed, reboot, service state]
    E --> F[Rollout serial hoặc canary]
    F --> G[Theo dõi và xác nhận lần chạy lặp lại]
```

Các lệnh hữu ích:

```bash
# Xac dinh ket noi va collection truoc khi thay doi.
ansible -i inventory/hosts.yml windows \
  -m ansible.windows.win_ping --vault-id windows@prompt

# Xem playbook hop le ve mat cu phap.
ansible-playbook -i inventory/hosts.yml \
  playbooks/windows-baseline.yml --vault-id windows@prompt --syntax-check

# Xem truoc tac dong trong gioi han check mode.
ansible-playbook -i inventory/hosts.yml \
  playbooks/windows-baseline.yml --vault-id windows@prompt --check

# Trien khai thuc te sau khi duoc phe duyet.
ansible-playbook -i inventory/hosts.yml \
  playbooks/windows-baseline.yml --vault-id windows@prompt
```

`--syntax-check` chỉ kiểm tra phần cú pháp/phân tích playbook, không chứng minh có quyền điều khiển Windows. `--check` có giới hạn từng module và không đảm bảo mô phỏng reboot, installer hoặc Windows Update. `--diff` có thể hiển thị tệp cấu hình hoặc giá trị nhạy cảm, nên cân nhắc `no_log` và tránh thu thập secrets vào stdout/artifacts. Sau khi chạy thật, hãy kiểm tra **trạng thái cuối** bằng module thông tin như `win_service_info`, cũng như khả năng truy cập ứng dụng, chứ không chỉ đọc số task thành công.

Với playbook quản lý hàng chục Windows Server, nên bắt đầu từ một máy lab/canary, sau đó dùng `serial`, cửa sổ bảo trì, thời gian chờ reboot và health check. Nếu bản cài khiến dịch vụ không hoạt động, phải có kế hoạch rollback cho package/configuration và dữ liệu; một playbook báo `ok` chưa chắc ứng dụng đã phục vụ người dùng.

## 14. Chẩn đoán các lỗi thường gặp

| Dấu hiệu | Nguyên nhân thường gặp | Hướng xác minh |
|---|---|---|
| Không tìm thấy `ansible.windows.win_feature` | Chưa cài collection, runtime khác nơi cài, sai phiên bản | `ansible-galaxy collection list`, `ansible-doc -t module ansible.windows.win_feature` |
| `UNREACHABLE` với WinRM | Listener, firewall, DNS, port, TLS hoặc auth sai | Kiểm tra endpoint HTTPS:5986, chứng chỉ CA, network và credential |
| Lỗi import `winrm`/`psrp` | Thiếu Python dependency trên control node | Kiểm tra `pywinrm` hoặc `pypsrp` trong chính Python environment của Ansible |
| Lỗi xác thực Kerberos/NTLM | Sai user/domain, KDC, thời gian đồng bộ, phương thức transport | Kiểm tra tài khoản, chính sách, DNS và tài liệu connection plugin |
| `win_ping` thành công nhưng task installer thất bại | Quyền, UAC, non-interactive session, double-hop hoặc phụ thuộc | Kiểm tra quyền admin, log installer, yêu cầu `become` và nguồn package |
| `win_feature` báo không hỗ trợ | Máy đích là Windows client hoặc feature không có | Kiểm tra loại Windows, edition và tên feature |
| Module báo biến undefined | `group_vars` không khớp nhóm, Vault chưa được giải mã hoặc sai tên biến | Kiểm tra cấu trúc inventory, Vault ID và tên biến; không in secret |
| `win_template` tạo sai nội dung | Escape YAML/Jinja2, CRLF, encoding hoặc không đúng path | Kiểm tra tệp kết xuất và cú pháp đích; xem lại `src` và `dest` |
| Lệnh dùng module sai collection | Tên ngắn trùng nhau hoặc module đã được chuyển | Tra FQCN và migration guide; cập nhật dependency và task |
| Job dừng sau reboot | Hết thời gian chờ, WinRM chưa khởi động hoặc service chưa sẵn sàng | Chỉnh `reboot_timeout`, chờ dịch vụ ổn định, kiểm tra listener |
| Thất bại khi truy cập SMB share từ host | Double-hop hoặc không có credential delegation | Xem chính sách WinRM; dùng nguồn package khác hoặc delegation có kiểm soát |
| Run 2 vẫn `changed` toàn bộ | Lệnh `win_shell` không idempotent hoặc task restart vô điều kiện | Thay bằng module trạng thái; kiểm tra `changed_when` và handlers |

Không dùng `ansible.builtin.ping` để kiểm tra Windows: đó là module kiểm tra host theo cơ chế POSIX; hãy dùng `ansible.windows.win_ping`. Cũng không suy đoán lỗi Vault khi vấn đề thực sự nằm ở chứng chỉ TLS hoặc WinRM; chia chẩn đoán thành các lớp: **collection/runtime → kết nối → xác thực → quyền → module → trạng thái ứng dụng**.

## 15. Tình huống thực hành và gợi ý đáp án

### Tình huống A — Chọn module đúng hệ điều hành

**Đề:** Một playbook Linux đang dùng `ansible.builtin.service` và `ansible.builtin.copy`. Bạn cần triển khai dịch vụ và tệp cấu hình tương tự trên Windows Server. Hai lựa chọn module nào phù hợp hơn?

**Gợi ý:** `ansible.windows.win_service` và `ansible.windows.win_copy` (hoặc `win_template` nếu cần Jinja2). Kiểm tra Service Name, đường dẫn và ACL trên Windows thay vì sao chép nguyên tham số Linux.

### Tình huống B — FQCN và collection trùng tên

**Đề:** Một role cũ gọi `win_firewall_rule` không có namespace; sau khi nâng collection, task thay đổi hành vi hoặc không tìm thấy module. Làm sao xác định đường sửa?

**Gợi ý:** Kiểm tra `ansible-galaxy collection list`, đọc `ansible-doc` cho các FQCN ứng viên trong `ansible.windows` và `community.windows`, xem migration guide, sau đó cố định FQCN và phiên bản đã thử nghiệm.

### Tình huống C — Cài phần mềm nội bộ

**Đề:** Công ty có feed Chocolatey nội bộ đã duyệt. Bạn muốn cài 7-Zip, nhưng không được tải package từ feed công khai. Cần dùng gì?

**Gợi ý:** Sử dụng `chocolatey.chocolatey.win_chocolatey`, khai báo `source` đúng feed nội bộ đã cấu hình và dùng bộ phiên bản được phê duyệt. Bảo vệ credential truy cập feed bằng Vault hoặc cơ chế secrets của môi trường chạy.

### Tình huống D — Tài khoản domain và tài khoản local

**Đề:** Người quản trị dùng `win_user` để tạo account nhưng đồng nghiệp lại tìm account đó trong Active Directory. Vì sao không có?

**Gợi ý:** `ansible.windows.win_user` quản lý user **cục bộ**. Muốn quản lý user trong directory, dùng `microsoft.ad.user` trên Windows host có module AD PowerShell và đủ quyền, không nhầm hai phạm vi.

### Tình huống E — WinRM chạy được, share truy cập thất bại

**Đề:** `win_ping` trả thành công nhưng task trên `win01` không đọc được UNC share `\\fileserver\deploy`. Có phải collection `ansible.windows` đã hỏng?

**Gợi ý:** Không đủ cơ sở. Xem khả năng double-hop và credential delegation, quyền share/NTFS và chính sách authentication. Có thể phân phối file qua controller hoặc kho HTTP(S) được phép mà không mở rộng quyền WinRM.

### Tình huống F — Rollout và reboot

**Đề:** Một feature được cài xong và yêu cầu reboot. Playbook chạy đồng thời 40 Windows Server rồi mất kết nối hàng loạt. Thiết kế nên thay đổi thế nào?

**Gợi ý:** Dùng `register` kết quả `win_feature`, `win_reboot` có điều kiện, `serial` theo nhóm nhỏ, timeout phù hợp và kiểm thử sức khỏe sau reboot; triển khai trong maintenance window.

## 16. Checklist ứng dụng vào dự án thật

- [ ] Đã chọn đúng collection cho chức năng: Windows cơ bản, cộng đồng, Chocolatey hoặc Active Directory.
- [ ] Đã dùng FQCN và đối chiếu tài liệu của **đúng phiên bản** đang được nạp.
- [ ] Đã kiểm tra tương thích giữa `ansible-core`, collection, Windows và PowerShell.
- [ ] Đã cài Python dependencies của connection plugin trên control node/execution environment.
- [ ] Inventory dùng WinRM/PSRP/SSH được cấu hình đúng, chứng chỉ TLS tin cậy và tài khoản có quyền tối thiểu.
- [ ] Password, token và credential domain được bảo vệ bằng Vault hoặc kho secrets; tránh debug hay diff lộ dữ liệu.
- [ ] Đã chọn `win_file`, `win_template`, `win_service`, `win_feature` đúng thay cho thói quen copy module Linux.
- [ ] Đã kiểm tra yêu cầu reboot, khả năng idempotent và giới hạn check mode của từng module.
- [ ] Phần mềm được lấy từ nguồn/package feed đã phê duyệt, khóa phiên bản khi cần tái tạo môi trường.
- [ ] Đã thử trên lab/canary, rollout theo nhóm nhỏ và có kế hoạch quan sát, rollback sau thay đổi.

## 17. Tài liệu chính thức để tra cứu

- [Managing Windows hosts with Ansible](https://docs.ansible.com/projects/ansible/latest/os_guide/intro_windows.html) — yêu cầu managed node và cách kết nối Windows.
- [Windows Remote Management](https://docs.ansible.com/projects/ansible/latest/os_guide/windows_winrm.html) — WinRM, PSRP, xác thực và hạn chế phiên remote.
- [Collection `ansible.windows`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/windows/index.html) — danh mục module Windows và phiên bản được hỗ trợ.
- [Collection `community.windows`](https://docs.ansible.com/projects/ansible/latest/collections/community/windows/index.html) — các module Windows bổ sung.
- [`chocolatey.chocolatey.win_chocolatey`](https://docs.ansible.com/projects/ansible/latest/collections/chocolatey/chocolatey/win_chocolatey_module.html) — cài đặt phần mềm qua Chocolatey.
- [`microsoft.ad.user`](https://docs.ansible.com/projects/ansible/latest/collections/microsoft/ad/user_module.html) — quản lý tài khoản Active Directory, yêu cầu và điều kiện kết nối.
- [`ansible.windows.win_feature`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/windows/win_feature_module.html) và [`ansible.windows.win_reboot`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/windows/win_reboot_module.html) — cài Windows Server Features và xử lý reboot.

Các đường dẫn trên dùng trang tài liệu Ansible hiện hành; khi dự án khóa một bản collection cụ thể, hãy chọn tài liệu khớp với bản đó thay vì mặc định mọi tham số mới đều có trên môi trường cũ.

**Kết luận:** `ansible.windows` cung cấp phần lớn thao tác nền tảng để cấu hình Windows bằng Ansible, còn `community.windows`, `chocolatey.chocolatey` và `microsoft.ad` mở rộng công việc sang những nhu cầu chuyên biệt. Kết hợp **FQCN, phiên bản đã kiểm chứng, inventory kết nối an toàn, Vault, module idempotent và rollout có kiểm soát** giúp tự động hóa Windows nhất quán trên nhiều máy và giảm rủi ro khi nâng cấp hệ thống.
