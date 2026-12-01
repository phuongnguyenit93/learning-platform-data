# Quản lý tệp, dịch vụ, tính năng Windows và phần mềm bằng Ansible

Khi tự động hóa Windows Server, công việc không dừng ở việc đăng nhập từ xa và chạy một lệnh PowerShell. Người vận hành cần tạo thư mục, phân phối tệp cấu hình, bảo đảm dịch vụ chạy đúng trạng thái, bật Windows Features và cài phần mềm có phiên bản rõ ràng. Ansible cung cấp các **module dành riêng cho Windows** để mô tả những trạng thái mong muốn này và áp dụng nhất quán trên nhiều máy.

Bài học thuộc chương **Windows** của lộ trình làm chủ quản lý cấu hình hạ tầng bằng Ansible. Kiến thức về inventory, kết nối, playbook, module, biến Jinja2, roles, collections, Ansible Vault và kiểm tra thay đổi trước khi chạy sẽ được dùng để xây dựng một quy trình Windows có thể lặp lại, dễ kiểm tra và hạn chế thay đổi ngoài dự kiến.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

- Chọn đúng module để quản lý **tệp/thư mục**, **Windows Services**, **Windows Features** và **phần mềm MSI/EXE**.
- Phân biệt yêu cầu ở **Ansible control node** và **Windows managed node**, thiết lập inventory dùng WinRM/PSRP phù hợp.
- Sử dụng `ansible.windows.win_file`, `win_copy`, `win_template`, `win_service`, `win_feature`, `win_package` và `win_reboot` trong playbook.
- Sử dụng `register`, điều kiện `when`, handler, checksum và kiểm tra trạng thái để tránh thao tác thừa.
- Lập kế hoạch thay đổi cho nhiều máy Windows, xử lý trường hợp cần khởi động lại, kiểm tra kết quả và khắc phục lỗi thường gặp.

## 2. Chuẩn bị môi trường điều khiển Windows bằng Ansible

### 2.1. Điều kiện cần có

Ansible thường chạy từ **control node** Linux/Unix hoặc Execution Environment; các module Windows phổ biến được thực thi trên máy Windows qua **WinRM** hoặc **PSRP**, chủ yếu bằng PowerShell. Không mặc định rằng managed node Windows cần cài Python giống các máy Linux dùng module Python qua SSH.

Trước khi dùng các module trong bài, cần chuẩn bị:

1. Máy Windows có quyền quản trị phù hợp, PowerShell và phiên bản hệ điều hành được các module hỗ trợ.
2. Kết nối WinRM/PSRP đã được cấu hình và kiểm thử; dùng HTTPS với chứng chỉ được xác thực khi triển khai trong mạng thực.
3. Tài khoản vận hành có quyền cần thiết đối với package, service, Windows Feature, tệp và thư mục mục tiêu.
4. Control node có `ansible-core`, collection `ansible.windows` và thư viện kết nối tương ứng, ví dụ `pywinrm` cho WinRM hoặc `pypsrp` cho PSRP.
5. Tài khoản, mật khẩu và dữ liệu cấu hình nhạy cảm được cấp qua cơ chế bí mật phù hợp; không lưu mật khẩu dưới dạng plaintext trong Git.

Ví dụ chuẩn bị phía control node có Python environment phù hợp:

~~~bash
# Cài collection chứa module Windows
ansible-galaxy collection install ansible.windows

# Khi chọn WinRM, cài dependency kết nối trong môi trường Python chạy Ansible
python -m pip install pywinrm

# Kiểm tra module có được tìm thấy hay không
ansible-doc -t module ansible.windows.win_service
ansible-doc -t module ansible.windows.win_package
~~~

Trong dự án thực tế, khai báo phiên bản collection qua `requirements.yml` và dùng virtual environment/Execution Environment được quản lý. Nếu dùng PSRP thay WinRM plugin, chuẩn bị và kiểm thử thư viện kết nối tương ứng. Bản thân lệnh cài collection không tạo WinRM listener hay cấp quyền trên Windows.

### 2.2. Inventory ví dụ

~~~yaml
# inventories/staging/hosts.yml
---
all:
  children:
    windows_web:
      hosts:
        winweb01.example.invalid:
        winweb02.example.invalid:
      vars:
        ansible_connection: winrm
        ansible_port: 5986
        ansible_winrm_scheme: https
        ansible_winrm_transport: ntlm
        ansible_user: 'EXAMPLE\svc_ansible'
        # ansible_password được cấp từ Vault/secret manager
~~~

Đây là inventory minh họa. Các hostname `.invalid` không truy cập được và phải thay bằng địa chỉ thật; WinRM HTTPS phải được thiết lập đúng ở host và được control node tin cậy. Trong môi trường domain, cân nhắc Kerberos cùng DNS/SPN phù hợp. Tránh tắt xác thực chứng chỉ để xử lý lỗi kết nối trong sản xuất.

Sau khi hoàn tất thông tin đăng nhập và kết nối, kiểm tra:

~~~bash
ansible -i inventories/staging/hosts.yml windows_web \
  -m ansible.windows.win_ping
~~~

`win_ping` xác nhận Ansible có thể chạy module Windows thông qua kết nối đã thiết lập; nó không phải ICMP ping và chưa bảo đảm tài khoản có mọi quyền cần cho cài đặt hoặc cấu hình dịch vụ.

## 3. Bản đồ các module Windows cần nhớ

| Yêu cầu | Module thường dùng | Vai trò chính |
| --- | --- | --- |
| Tạo thư mục, xóa đường dẫn | `ansible.windows.win_file` | Bảo đảm trạng thái tệp/thư mục |
| Sao chép tệp tĩnh | `ansible.windows.win_copy` | Chuyển nội dung từ controller hoặc dùng nguồn trên host theo tùy chọn |
| Render tệp có biến Jinja2 | `ansible.windows.win_template` | Tạo tệp theo template trên controller, phân phối tới Windows |
| Xem metadata tệp | `ansible.windows.win_stat` | Kiểm tra tồn tại, kích thước, thuộc tính, checksum |
| Tìm tệp theo tiêu chí | `ansible.windows.win_find` | Liệt kê đối tượng phù hợp trên máy đích |
| Quản lý quyền NTFS | `ansible.windows.win_acl` | Thiết lập access control entry khi cần |
| Quản lý Windows Service | `ansible.windows.win_service` | Bảo đảm start mode và trạng thái chạy/dừng |
| Đọc thông tin service | `ansible.windows.win_service_info` | Xem service có tồn tại và thông tin trả về |
| Cài/gỡ Windows Server Feature | `ansible.windows.win_feature` | Bật/tắt role/feature cấp Windows Server |
| Cài/gỡ Windows Optional Feature | `ansible.windows.win_optional_feature` | Quản lý optional feature phù hợp với OS |
| Cài/gỡ gói MSI, MSP, EXE được hỗ trợ | `ansible.windows.win_package` | Cài phần mềm theo package metadata |
| Tải tệp từ URL đến Windows | `ansible.windows.win_get_url` | Tải installer/artifact và kiểm tra checksum |
| Khởi động lại Windows có kiểm soát | `ansible.windows.win_reboot` | Reboot rồi chờ kết nối và hệ thống sẵn sàng |

Các module trong bảng thuộc collection `ansible.windows`; một số cách cài bằng package manager khác, chẳng hạn Chocolatey, nằm trong collection riêng và cần dependency tương ứng. Tên đầy đủ (FQCN) giúp playbook rõ nguồn module và ít gây nhầm lẫn.

## 4. Quản lý tệp và thư mục Windows

### 4.1. Tạo thư mục bằng `win_file`

~~~yaml
- name: Tạo thư mục chứa dữ liệu Widget
  ansible.windows.win_file:
    path: 'C:\ProgramData\Widget'
    state: directory
~~~

`state: directory` đảm bảo thư mục tồn tại; chạy lại khi trạng thái đã đúng thường không tạo thay đổi. Để xóa một đường dẫn, `state: absent` có thể xóa dữ liệu tương ứng và cần kiểm soát chặt. Đặc biệt tránh sử dụng đường dẫn tính động chưa được xác thực.

Điểm khác với module `ansible.builtin.file` trên Linux: hãy đọc tham số của **`win_file`**. Ví dụ `state: file` dành cho việc xác minh tệp đã tồn tại và **không phải cách tạo nội dung tệp trống mới**; để tạo nội dung, sử dụng `win_copy` hoặc `win_template`.

### 4.2. Phân phối tệp tĩnh bằng `win_copy`

~~~yaml
- name: Chép tệp cấu hình tĩnh lên Windows
  ansible.windows.win_copy:
    src: files/widget-logging.ini
    dest: 'C:\ProgramData\Widget\logging.ini'
    backup: true
~~~

Thông thường `src` là tệp ở controller, còn `dest` là đường dẫn trên máy Windows. `backup: true` có thể giữ bản sao nội dung trước khi thay đổi để hỗ trợ điều tra hoặc khôi phục. Tùy tình huống, khi nguồn nằm sẵn trên Windows host, xem tùy chọn `remote_src` trong tài liệu của module.

### 4.3. Render cấu hình động bằng `win_template`

Giả sử mỗi nhóm máy có cổng khác nhau. Tạo template trong thư mục role/playbook tương ứng:

~~~ini
; templates/widget.ini.j2
[server]
port={{ widget_port }}
environment={{ widget_environment }}
~~~

Task render:

~~~yaml
- name: Render cấu hình ứng dụng theo môi trường
  ansible.windows.win_template:
    src: templates/widget.ini.j2
    dest: 'C:\ProgramData\Widget\widget.ini'
    backup: true
    newline_sequence: '\r\n'
~~~

Giá trị `widget_port` và `widget_environment` có thể đến từ `group_vars` hoặc role vars. Jinja2 thường được render phía controller, sau đó nội dung kết quả được truyền sang Windows. Với tệp có secret, đánh giá `no_log: true`, ACL trên tệp đích và rủi ro khi bật `--diff`.

### 4.4. Kiểm tra tệp trước/sau thao tác

~~~yaml
- name: Kiểm tra tệp cấu hình đã tồn tại
  ansible.windows.win_stat:
    path: 'C:\ProgramData\Widget\widget.ini'
  register: widget_file_info

- name: Xác minh tệp cấu hình tồn tại
  ansible.builtin.assert:
    that:
      - widget_file_info.stat.exists
    fail_msg: "Chưa tìm thấy widget.ini trên host Windows"
~~~

`win_stat` giúp kiểm tra tồn tại hoặc lấy metadata; `win_find` dùng khi cần tìm nhiều tệp. Muốn xử lý quyền NTFS, dùng `win_acl` và kiểm tra quyền kế thừa/owner, nhất là thư mục chứa credential. Việc tệp tồn tại chưa chứng minh ứng dụng đọc được nó bằng tài khoản service.

**Lưu ý đường dẫn YAML:** ưu tiên chuỗi nháy đơn như `'C:\ProgramData\Widget'` để dấu gạch chéo ngược không bị diễn giải thành escape sequence của chuỗi nháy kép. Cẩn thận với dấu cách, đường dẫn UNC và chính sách quyền khi truy cập network share.

## 5. Quản lý Windows Services

Windows Service là tiến trình được Service Control Manager quản lý. Đây là lớp khác với **Windows Feature** và **gói cài đặt**: service thường chỉ tồn tại sau khi feature hoặc phần mềm liên quan được cài.

Ví dụ quản lý dịch vụ web của IIS:

~~~yaml
- name: Bảo đảm dịch vụ IIS đang chạy và tự khởi động
  ansible.windows.win_service:
    name: W3SVC
    start_mode: auto
    state: started
~~~

`W3SVC` là **service name** của World Wide Web Publishing Service, không phải tên hiển thị thân thiện trong giao diện Services. Chỉ chạy task này sau khi IIS đã được cài qua Windows Server Feature thích hợp.

Các giá trị trạng thái phổ biến:

| Tham số | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `state: started` | Bảo đảm service đang chạy | Không ép restart nếu service đã chạy |
| `state: stopped` | Bảo đảm service dừng | Có thể ảnh hưởng các dịch vụ phụ thuộc |
| `state: restarted` | Yêu cầu khởi động lại service | Dùng có điều kiện, chẳng hạn thông qua handler |
| `start_mode: auto` | Tự khởi động cùng hệ thống | Khác với trạng thái đang chạy tại thời điểm kiểm tra |
| `start_mode: disabled` | Không cho service khởi động | Cần đánh giá tác động phụ thuộc |

### 5.1. Dùng handler khi cấu hình thay đổi

~~~yaml
tasks:
  - name: Cập nhật cấu hình dịch vụ Widget
    ansible.windows.win_template:
      src: templates/widget.ini.j2
      dest: 'C:\ProgramData\Widget\widget.ini'
    notify: Restart WidgetService

handlers:
  - name: Restart WidgetService
    ansible.windows.win_service:
      name: WidgetService
      state: restarted
~~~

Đây là **đoạn cấu trúc task/handler trong một play hoặc role**, không phải playbook hoàn chỉnh. `WidgetService` là tên service giả định do installer tạo ra; phải xác minh tên thật trước khi dùng. Handler chỉ chạy khi task thông báo thay đổi, giúp tránh restart vô điều kiện trên mọi lần chạy.

### 5.2. Kiểm tra dịch vụ có tồn tại

~~~yaml
- name: Đọc thông tin service IIS
  ansible.windows.win_service_info:
    name: W3SVC
  register: iis_service_info

- name: Bảo đảm service IIS tồn tại
  ansible.builtin.assert:
    that:
      - iis_service_info.exists
    fail_msg: "W3SVC chưa được cài trên Windows host"
~~~

Nếu service không tồn tại, tìm cách cài feature/package tương ứng thay vì chỉ lặp lại `win_service`. Nếu service chạy nhưng ứng dụng không đáp ứng, kiểm tra log, cấu hình, port, firewall và dependency; trạng thái `Running` chưa đủ để chứng minh health check ứng dụng đạt.

## 6. Quản lý Windows Features

Windows Features là thành phần tùy chọn của hệ điều hành, ví dụ role Web Server (IIS) trên Windows Server. Cần phân biệt:

- **Windows Server Feature/Role:** quản lý bằng `ansible.windows.win_feature`, thường dùng các feature name kiểu `Web-Server`, `Web-Mgmt-Tools`.
- **Windows Optional Feature:** quản lý bằng `ansible.windows.win_optional_feature` trên những phiên bản Windows hỗ trợ; tên feature và cách phân phối khác nhau theo hệ điều hành.
- **Phần mềm ứng dụng:** quản lý bằng `win_package`, package manager hoặc công cụ triển khai phù hợp.

Ví dụ cài IIS trên Windows Server:

~~~yaml
- name: Bảo đảm IIS được cài
  ansible.windows.win_feature:
    name: Web-Server
    state: present
    include_management_tools: true
  register: iis_feature_result
~~~

Tên `Web-Server` có ý nghĩa đối với Windows Server có Server Manager. Kiểm tra tính khả dụng bằng PowerShell trên host Windows Server:

~~~powershell
Get-WindowsFeature -Name Web-Server
~~~

Không áp dụng máy móc `win_feature: name: Web-Server` cho Windows client; khi cần bật một optional component trên client, tra đúng tên feature và dùng module/giải pháp thích hợp với phiên bản hệ điều hành đó.

### 6.1. Khởi động lại sau khi bật feature

Một số thay đổi Windows trả về `reboot_required`. Cần kiểm soát khởi động lại trước những task phụ thuộc vào feature mới:

~~~yaml
- name: Khởi động lại nếu cài feature yêu cầu
  ansible.windows.win_reboot:
    reboot_timeout: 1800
  when: iis_feature_result.reboot_required | default(false)
~~~

`win_reboot` yêu cầu reboot và chờ host kết nối lại theo cơ chế của Ansible; `reboot_timeout` phải phù hợp với môi trường và thời gian Windows hoàn tất khởi động. Việc restart gây gián đoạn dịch vụ, nên dùng `serial`, khung bảo trì và cơ chế chuyển traffic nếu host đang phục vụ người dùng.

### 6.2. Không nhầm Windows Feature với Windows Update

`win_feature` bật/tắt thành phần có sẵn trong khả năng quản lý feature của Windows Server. Nó không phải công cụ tổng quát để cập nhật bảo mật Windows. Việc vá OS thường cần quy trình riêng với `ansible.windows.win_updates`, chính sách nguồn cập nhật, lịch reboot và kiểm soát rủi ro tương ứng.

## 7. Cài và gỡ phần mềm bằng `win_package`

Trong Windows, phần mềm có thể được phân phối bằng MSI, MSP, EXE hoặc cơ chế đóng gói khác. `ansible.windows.win_package` hỗ trợ nhiều định dạng installer Windows phổ biến, nhưng **điều kiện nhận diện đã cài, tham số silent và mã thoát phụ thuộc loại installer**.

### 7.1. Tải gói đã xác thực checksum

~~~yaml
- name: Tạo thư mục staging cho installer
  ansible.windows.win_file:
    path: 'C:\Staging'
    state: directory

- name: Tải MSI từ artifact repository
  ansible.windows.win_get_url:
    url: "{{ widget_agent_url }}"
    dest: 'C:\Staging\widget-agent.msi'
    checksum: "{{ widget_agent_sha256 }}"
    checksum_algorithm: sha256
~~~

Hai biến phải được lấy từ manifest phát hành đáng tin cậy. **Checksum giúp phát hiện nội dung không khớp**, nhưng nếu checksum cũng lấy từ một nguồn bị giả mạo thì không đủ chứng minh nhà phát hành đáng tin. Trong môi trường cần kiểm soát cao, kiểm tra thêm chữ ký số, nguồn tải và chính sách phê duyệt phần mềm.

### 7.2. Cài MSI qua `win_package`

~~~yaml
- name: Bảo đảm Widget Agent MSI đã được cài
  ansible.windows.win_package:
    path: 'C:\Staging\widget-agent.msi'
    state: present
  register: widget_package_result

- name: Reboot nếu installer yêu cầu
  ansible.windows.win_reboot:
    reboot_timeout: 1800
  when: widget_package_result.reboot_required | default(false)
~~~

Với MSI hợp lệ, Windows Installer có metadata như ProductCode để giúp xác định trạng thái đã cài; module có thể dùng thông tin từ MSI khi thích hợp. Một số installer trả mã cần reboot, ví dụ `3010`; không nên tự coi lệnh cài hoàn tất là máy đã sẵn sàng nếu module báo `reboot_required`.

**Với EXE**, đặc biệt installer tùy biến, cần đọc tài liệu nhà phát hành về **silent arguments**, cách phát hiện đã cài và mã thoát. Thường phải cung cấp `product_id` hoặc cơ chế phát hiện bằng `creates_path`/`creates_service` phù hợp, nếu không playbook có nguy cơ cài lại ở mỗi lần chạy.

Ví dụ hình thức cho EXE (chỉ dùng sau khi xác minh các tham số từ nhà phát hành):

~~~yaml
- name: Cài ứng dụng từ installer EXE có silent mode
  ansible.windows.win_package:
    path: 'C:\Staging\vendor-setup.exe'
    arguments: /quiet /norestart
    product_id: '{11111111-2222-3333-4444-555555555555}'
    state: present
~~~

GUID và tên tệp ở trên là **placeholder minh họa cú pháp**, không phải ProductCode thật. `/quiet /norestart` cũng không phải tham số chung cho mọi installer EXE. Cần thay bằng giá trị phù hợp với đúng sản phẩm; một installer không hỗ trợ silent mode có thể mở UI hoặc treo tác vụ.

### 7.3. Gỡ cài đặt

Để gỡ phần mềm, `win_package` dùng `state: absent` với định danh phù hợp. Hãy kiểm tra mã sản phẩm và cơ chế gỡ trên host thử nghiệm trước khi áp dụng rộng:

~~~yaml
- name: Gỡ gói theo ProductCode được xác minh
  ansible.windows.win_package:
    product_id: "{{ widget_product_code }}"
    state: absent
~~~

Biến `widget_product_code` ở đây phải đến từ metadata hợp lệ của phần mềm cần gỡ. Không dùng GUID giả ở ví dụ trên để gỡ bất kỳ gói nào.

### 7.4. Package manager như Chocolatey

Nếu doanh nghiệp dùng Chocolatey, module quản lý package tương ứng nằm trong **collection `chocolatey.chocolatey`**, chẳng hạn `chocolatey.chocolatey.win_chocolatey`; các điều kiện về Chocolatey client, source, chứng thực và phiên bản module cần được đáp ứng riêng.

~~~yaml
- name: Bảo đảm package được cài qua Chocolatey
  chocolatey.chocolatey.win_chocolatey:
    name: git
    state: present
~~~

Lệnh trên là một **phương án thay thế khi tổ chức đã chuẩn hóa Chocolatey**. Không trộn không kiểm soát cùng một sản phẩm giữa MSI thủ công và nhiều package manager, vì có thể gây xung đột nhận diện version, nâng cấp hoặc gỡ cài đặt.

## 8. Ví dụ playbook tích hợp: chuẩn bị hai máy Windows Web Server

Giả sử nhóm vận hành cần cài IIS, tạo thư mục cấu hình, cài Widget Agent từ MSI và bảo đảm dịch vụ IIS hoạt động. Máy được cấu hình qua inventory `windows_web` đã có WinRM HTTPS và credentials an toàn.

Phần cấu hình phát hành **không chứa secret** có thể nằm ở `group_vars` hoặc pipeline:

~~~yaml
# Ví dụ biến; thay URL và SHA-256 bằng manifest thực sự
widget_agent_url: 'https://artifacts.example.invalid/widget-agent/2.4.1/widget-agent.msi'
widget_agent_sha256: 'THAY_BANG_SHA256_64_KY_TU_HEX'
widget_environment: staging
widget_port: 8080
~~~

Trong ví dụ YAML này, digest chỉ là placeholder **không hợp lệ** để tránh tạo cảm giác gói mẫu có thể xác thực. Chỉ chạy sau khi thay URL/digest bằng nguồn artifact tin cậy và xác minh các yêu cầu của nhà phát hành.

Tạo `playbooks/windows-web.yml`:

~~~yaml
---
- name: Cấu hình IIS và Widget Agent cho Windows Web Server
  hosts: windows_web
  gather_facts: false
  serial: 1

  tasks:
    - name: Xác thực thông tin artifact trước khi áp dụng
      ansible.builtin.assert:
        that:
          - (widget_agent_url | default('')) | length > 0
          - (widget_agent_sha256 | default('')) is match('^[0-9a-fA-F]{64}$')
        fail_msg: "Cần URL và SHA-256 hợp lệ của Widget Agent"

    - name: Tạo thư mục ứng dụng
      ansible.windows.win_file:
        path: 'C:\ProgramData\Widget'
        state: directory

    - name: Tạo thư mục staging
      ansible.windows.win_file:
        path: 'C:\Staging'
        state: directory

    - name: Render cấu hình bằng template
      ansible.windows.win_template:
        src: templates/widget.ini.j2
        dest: 'C:\ProgramData\Widget\widget.ini'
        backup: true

    - name: Cài IIS
      ansible.windows.win_feature:
        name: Web-Server
        state: present
        include_management_tools: true
      register: iis_feature

    - name: Khởi động lại nếu IIS yêu cầu
      ansible.windows.win_reboot:
        reboot_timeout: 1800
      when: iis_feature.reboot_required | default(false)

    - name: Tải Widget Agent MSI và kiểm tra checksum
      ansible.windows.win_get_url:
        url: "{{ widget_agent_url }}"
        dest: 'C:\Staging\widget-agent.msi'
        checksum: "{{ widget_agent_sha256 }}"
        checksum_algorithm: sha256

    - name: Cài Widget Agent
      ansible.windows.win_package:
        path: 'C:\Staging\widget-agent.msi'
        state: present
      register: widget_install

    - name: Khởi động lại nếu Widget Agent yêu cầu
      ansible.windows.win_reboot:
        reboot_timeout: 1800
      when: widget_install.reboot_required | default(false)

    - name: Bảo đảm IIS service chạy
      ansible.windows.win_service:
        name: W3SVC
        state: started
        start_mode: auto

    - name: Đọc trạng thái IIS service
      ansible.windows.win_service_info:
        name: W3SVC
      register: iis_service

    - name: Xác nhận IIS service tồn tại
      ansible.builtin.assert:
        that:
          - iis_service.exists
        fail_msg: "Không tìm thấy W3SVC sau khi cài IIS"
~~~

Template `templates/widget.ini.j2` có thể sử dụng nội dung đã trình bày ở mục 4.3. Nếu chạy từ `playbooks/windows-web.yml`, hãy bảo đảm template được đặt ở vị trí Ansible thực sự tìm kiếm được, chẳng hạn `playbooks/templates/widget.ini.j2`, hoặc chuyển task vào role với layout `templates/` tương ứng.

**Ý nghĩa thứ tự:**

1. Bắt lỗi đầu vào release sớm, trước khi thay đổi máy.
2. Tạo thư mục, render cấu hình có thể chạy lại mà không sửa vô cớ.
3. Cài Windows Feature, reboot có điều kiện để máy sẵn sàng trước bước tiếp.
4. Tải và xác thực MSI; `win_package` cài phần mềm và báo reboot khi cần.
5. Kiểm tra service sau cùng; `serial: 1` hạn chế tác động đồng thời trên hai host.

Đây là ví dụ kiến trúc học tập. Nó không tự cấu hình IIS website, TLS binding, tường lửa, health check ứng dụng hay xác minh Agent đang hoạt động, vì các phần đó phụ thuộc yêu cầu sản phẩm và kiến trúc triển khai. Nếu Widget Agent thật cần service riêng, hãy kiểm tra tên service và dùng `win_service` cho chính service đó.

## 9. Kiểm tra trước và sau khi áp dụng

Chạy từ control node đã có kết nối và nguồn bí mật hợp lệ:

~~~bash
# Kiểm tra inventory
ansible-inventory -i inventories/staging/hosts.yml --graph

# Kiểm tra cú pháp và khả năng tìm module
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/windows-web.yml --syntax-check

# Mô phỏng thay đổi khi các module hỗ trợ check mode
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/windows-web.yml --check --diff

# Áp dụng thử trên môi trường staging đã được phê duyệt
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/windows-web.yml
~~~

`--syntax-check` không chứng minh WinRM thông hay các feature có sẵn trên Windows. `--check` có giới hạn: việc giả lập cài IIS/MSI không nhất thiết tạo ra trạng thái mà task sau cần, vì vậy một lượt check mode có thể không mô phỏng đầy đủ luồng cài đặt lần đầu. `--diff` cũng có thể làm lộ cấu hình nhạy cảm; tránh in secret trong template hoặc log.

Sau khi áp dụng, kiểm tra trên Windows host bằng PowerShell với quyền phù hợp:

~~~powershell
# Thư mục và nội dung cấu hình
Test-Path 'C:\ProgramData\Widget\widget.ini'

# IIS Feature (Windows Server)
Get-WindowsFeature -Name Web-Server

# Trạng thái service
Get-Service -Name W3SVC
~~~

Với phần mềm, ngoài việc xác nhận `win_package` đã thành công, cần kiểm tra **version thực tế**, file/binary/service do installer tạo, signature nếu được yêu cầu và health check nghiệp vụ. Tên package xuất hiện trong danh sách cài đặt chưa đủ bảo đảm dịch vụ hoạt động đúng.

## 10. Tính idempotent và xử lý restart

Một playbook Windows tốt phải mô tả trạng thái muốn đạt thay vì thực thi lệnh cài đặt hoặc restart vô điều kiện.

| Task | Kỳ vọng khi trạng thái đã đúng | Điểm cần kiểm tra |
| --- | --- | --- |
| `win_file state: directory` | Không tạo lại thư mục | Quyền/ACL phải được quản riêng nếu cần |
| `win_copy` hoặc `win_template` | Không chép/render lại khi nội dung tương đương | Newline, encoding, template variables và backup |
| `win_feature state: present` | Không cài lại feature đã có | Tình huống reboot pending |
| `win_package state: present` | Không cài lại phần mềm đã nhận diện | ProductCode/định danh của installer, EXE detection |
| `win_service state: started` | Không restart nếu đang chạy | Start mode và service dependencies |
| `win_service state: restarted` | Restart theo yêu cầu | Nên gắn với handler khi config thay đổi |
| `win_reboot` | Reboot khi được gọi | Chỉ gọi có điều kiện theo kết quả hoặc kế hoạch vận hành |

**Tính idempotent không đồng nghĩa không có downtime.** Một thay đổi nhỏ vào IIS feature, service config hoặc MSI có thể buộc restart/reboot. Với hệ thống nhiều host, phải phối hợp load balancer và health check để tránh làm tất cả máy ngừng phục vụ cùng lúc.

## 11. Sự cố thường gặp và hướng xử lý

| Triệu chứng | Nghi ngờ trước tiên | Hướng xử lý |
| --- | --- | --- |
| `win_ping` không kết nối | WinRM listener, DNS, firewall, TLS, credential | Kiểm tra cổng 5986, cert, authentication, reachability |
| Lỗi thiếu `winrm` hoặc `psrp` trên controller | Thiếu Python connection dependency | Cài `pywinrm`/`pypsrp` đúng môi trường Ansible |
| «couldn't resolve module» | Thiếu `ansible.windows` hoặc FQCN sai | Xem `ansible-galaxy collection list`, `ansible-doc`, EE |
| `win_file` chạy nhưng config không xuất hiện | Hiểu sai `state: file` hoặc chưa copy/template | Dùng `win_copy`/`win_template` để tạo nội dung |
| Template có ký tự xuống dòng/encoding sai | Newline, mã hóa hoặc cú pháp Jinja2 | Kiểm tra `newline_sequence`, encoding và app reader |
| Không thể sửa tệp hoặc service | Thiếu quyền/UAC, ACL, file lock | Kiểm tra account, permission, ownership, tác vụ đang giữ file |
| `win_service` báo không tìm thấy tên | Service chưa được cài hoặc sai service name | Cài package/feature trước, xem `Get-Service` |
| `win_feature` không tìm thấy feature | Sai Windows edition/feature name | Dùng `Get-WindowsFeature` trên Windows Server phù hợp |
| MSI báo success nhưng cần reboot | Mã installer yêu cầu restart | Đọc `reboot_required`, lên lịch và chạy `win_reboot` |
| EXE chạy lại mỗi lần | Thiếu cơ chế nhận diện đã cài | Xác minh `product_id` hoặc `creates_path`/`creates_service` |
| CI chạy được nhưng host thứ hai lỗi | Drift OS, runtime, policy hoặc package source | So sánh host, quyền, feature, TLS và nguồn installer |
| Service running nhưng ứng dụng lỗi | Dependency, config, mạng, port, certificate | Kiểm tra logs, health endpoint và trạng thái thực của app |

Trước khi sửa, hãy xác định **bước nào** thất bại và **máy nào** chạy bước đó. Với kết nối WinRM, vấn đề thường nằm giữa controller và Windows; với phần mềm hoặc dịch vụ, lỗi thường nằm trên managed node. Tránh giải quyết bằng cách mở rộng quyền quản trị hoặc tắt xác thực TLS một cách không kiểm soát.

## 12. Bảo mật và khả năng vận hành nhiều máy

### 12.1. Bảo vệ credentials và bí mật ứng dụng

Dùng Ansible Vault hoặc hệ thống quản lý bí mật để cung cấp `ansible_password` và các secret cần thiết. Không đặt plaintext vào inventory công khai, lệnh CLI có thể lưu lịch sử hoặc tệp cấu hình được phân phối rộng. Những task render secret nên xét `no_log: true`, quyền NTFS và việc output của `--diff` có thể tiết lộ nội dung.

### 12.2. Kiểm soát quyền thay đổi máy

Cài Windows Feature, Windows Service và phần mềm thường yêu cầu đặc quyền. Tài khoản automation nên được cấp đúng quyền cần và giám sát hành động. Phân nhóm host theo môi trường, kiểm soát `--limit`, rollout bằng `serial`, review thay đổi trước khi tác động môi trường production.

### 12.3. Khởi động lại có kế hoạch

Sau khi cài feature hoặc MSI, đọc kết quả trả về. Với máy có người dùng hoặc dịch vụ quan trọng, áp dụng tuần tự, drain traffic nếu có, reboot rồi xác minh kết nối, service và health check trước khi tiếp tục. `win_reboot` chỉ đảm bảo bước reboot/khả năng kết nối theo điều kiện module, chưa thay thế kiểm tra nghiệp vụ.

### 12.4. Đưa logic vào roles

Một dự án lớn có thể dùng:

~~~text
roles/
├── windows_baseline/          # Directories, ACL, monitoring, settings
├── windows_iis/               # Windows Features, IIS services
└── widget_agent/              # MSI version, config, service, health
~~~

Với mỗi role, nên mô tả rõ biến đầu vào (`meta/argument_specs.yml` khi phù hợp), thông tin phiên bản và điều kiện khởi động lại. Đóng gói module trong collection hoặc dùng FQCN khi cần chia sẻ giữa nhiều playbook/nhóm vận hành.

## 13. Tình huống áp dụng

Một đội vận hành 15 Windows Server chạy IIS. Trước đây, kỹ thuật viên truy cập Remote Desktop để tạo thư mục, bật IIS, copy tệp cấu hình rồi cài MSI. Sau vài tháng, có máy thiếu IIS Management Tools, có máy chạy bản Widget Agent cũ, còn máy khác dùng cấu hình khác biệt.

Đội chuyển sang quản lý bằng Ansible:

1. Inventory chia nhóm Windows staging và production; credentials được quản lý qua secret store.
2. Role nền tảng tạo thư mục, thiết lập ACL theo chính sách và cài IIS bằng `win_feature`.
3. Role ứng dụng phân phối template bằng `win_template`, lấy MSI từ artifact repository, đối chiếu SHA-256 và cài qua `win_package`.
4. Các tác vụ kiểm tra service và phiên bản được chạy sau reboot có điều kiện; rollout production theo `serial` và có kiểm tra trạng thái dịch vụ/nghiệp vụ.
5. Khi cần đổi cấu hình, đội chỉnh nguồn biến/template rồi chạy lại playbook thay vì sửa tay từng host.

Kết quả mong muốn là trạng thái cấu hình **có thể mô tả, kiểm tra và lặp lại**. Nếu một máy khác trạng thái, người vận hành xác định module/biến/installer liên quan và đưa máy về cấu hình chuẩn.

## 14. Bài tập thực hành

1. **Tệp và thư mục:** Tạo `C:\ProgramData\TrainingApp` bằng `win_file`; phân phối một file tĩnh và render một file INI bằng `win_template` từ hai biến khác nhau cho staging và production. Dùng `win_stat` kiểm tra.
2. **Dịch vụ:** Trên một Windows Server thử nghiệm có IIS, dùng `win_service_info` tìm tên service IIS rồi `win_service` bảo đảm service ở trạng thái mong muốn. Thêm handler restart chỉ khi tệp cấu hình mà service thật sự sử dụng thay đổi.
3. **Tính năng Windows:** Dùng `Get-WindowsFeature` để tìm feature khả dụng, cài qua `win_feature`, lưu `reboot_required` và khởi động lại có điều kiện. Giải thích tại sao không dùng cùng feature name trên mọi Windows client.
4. **MSI:** Với một installer thử nghiệm có nguồn và SHA-256 đáng tin cậy, dùng `win_get_url` rồi `win_package`; chạy lại và ghi nhận `ok`/`changed`. Kiểm tra version thực tế và yêu cầu reboot.
5. **Chẩn đoán:** Giả lập tình huống playbook truy cập được `win_ping` nhưng `win_service` báo không tồn tại. Xác định thứ tự kiểm tra: feature/package, service name, quyền và dependency.
6. **Vận hành nhiều host:** Viết playbook dùng `serial: 1` để cấu hình hai máy thử nghiệm. Xác định điểm cần health check, drain/rejoin traffic và điều kiện dừng khi cài đặt hoặc reboot thất bại.

## 15. Câu hỏi tự kiểm tra

**Hỏi:** Cài `ansible.windows` trên control node có đồng nghĩa phần mềm Windows được cài trên managed node không?

**Đáp:** Không. Collection cung cấp module Ansible. Tính năng và phần mềm trên máy đích cần được cài bằng `win_feature`, `win_package` hoặc cơ chế phù hợp.

**Hỏi:** Khi nào dùng `win_copy` và khi nào dùng `win_template`?

**Đáp:** `win_copy` phù hợp với tệp tĩnh. `win_template` dùng khi nội dung có biểu thức Jinja2 cần render từ biến theo host/môi trường.

**Hỏi:** `win_service state: started` có tự cài service chưa tồn tại không?

**Đáp:** Không nên xem đó là phương án cài phần mềm. Phải cài Windows Feature hoặc package tạo service trước; sau đó mới đảm bảo service hoạt động theo trạng thái mong muốn.

**Hỏi:** Vì sao sau `win_feature` hoặc `win_package` phải kiểm tra `reboot_required`?

**Đáp:** Một số thay đổi chỉ có hiệu lực đầy đủ sau reboot. Bỏ qua tín hiệu này có thể khiến task tiếp theo kiểm tra hệ thống ở trạng thái chưa hoàn tất.

**Hỏi:** Vì sao `--check` không đủ chứng minh playbook cài IIS và MSI sẽ thành công?

**Đáp:** Check mode mô phỏng những thay đổi được module hỗ trợ, không cài package hoặc tạo đủ trạng thái cho mọi task tiếp theo. Cần thử nghiệm có kiểm soát và xác minh Windows sau khi triển khai.

**Ghi nhớ:** Trong Ansible trên Windows, **`win_file`/`win_copy`/`win_template` quản lý tệp**, **`win_service` quản trạng thái dịch vụ**, **`win_feature` quản Windows Server Features**, **`win_package` quản installer** và **`win_reboot` xử lý reboot có điều kiện**. Chọn đúng module, cung cấp đúng quyền, kiểm tra checksum và thực hiện theo batch giúp cấu hình nhiều Windows Server nhất quán và dễ khôi phục khi xảy ra lỗi.
