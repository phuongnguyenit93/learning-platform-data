# Xử lý reboot, đường dẫn và khác biệt mã hóa ký tự

Khi dùng Ansible để tự động hóa cấu hình nhiều máy Windows, ba nhóm lỗi rất dễ làm gián đoạn quy trình: **máy phải khởi động lại sau khi cài tính năng hoặc bản vá**, **đường dẫn Windows bị hiểu sai trong YAML/PowerShell**, và **văn bản tiếng Việt hoặc dữ liệu từ chương trình cũ bị sai mã hóa**. Những vấn đề này thường không xuất hiện rõ khi chỉ chạy thử trên một máy, nhưng trở thành lỗi khó chẩn đoán khi cùng playbook vận hành qua WinRM/PSRP trên nhiều môi trường.

Bài học thuộc chương **Windows** của module quản lý cấu hình hạ tầng bằng Ansible. Chúng ta sẽ phối hợp inventory, kết nối, playbook, module thuộc collection `ansible.windows`, biến Jinja2, Vault và các thao tác kiểm tra trước khi chạy để xử lý ba vấn đề trên một cách có hệ thống.

Sau bài học, bạn sẽ biết khi nào cần `ansible.windows.win_reboot`, cách thực thi reboot có điều kiện và chờ máy kết nối lại, cách khai báo đường dẫn ổ đĩa hoặc UNC an toàn, và cách phân biệt mã hóa nội dung tệp với mã hóa output từ PowerShell hay một chương trình Windows cũ.

## 1. Những khác biệt quan trọng khi điều khiển Windows

Ansible thường chạy trên **controller Linux/Unix** (hoặc môi trường hỗ trợ tương ứng) và quản lý Windows qua **WinRM hoặc PSRP**. Đây là mô hình điều khiển từ xa khác với SSH tới máy Linux. Không nên áp dụng máy móc tên module, câu lệnh shell và giả định đường dẫn của Linux cho Windows.

| Nhu cầu | Linux thường gặp | Windows với Ansible |
| --- | --- | --- |
| Kết nối | SSH | WinRM hoặc PSRP được cấu hình đúng |
| Chạy lệnh | `ansible.builtin.command`, shell Unix | `ansible.windows.win_command`, `win_shell`, `win_powershell` |
| Tạo thư mục | `ansible.builtin.file` | `ansible.windows.win_file` |
| Chép tệp | `ansible.builtin.copy` | `ansible.windows.win_copy` |
| Render template | `ansible.builtin.template` | `ansible.windows.win_template` |
| Kiểm tra tệp | `ansible.builtin.stat` | `ansible.windows.win_stat` |
| Khởi động lại host | `ansible.builtin.reboot` | `ansible.windows.win_reboot` |
| Quản lý dịch vụ | `ansible.builtin.systemd_service` trên máy có systemd | `ansible.windows.win_service` |
| Tác vụ điều khiển hệ thống | Tiến trình và service theo distro | Tính năng Windows, Windows Update, service, registry, pending reboot |

Collection `ansible.windows` cung cấp các module chuyên dùng cho Windows. Cần cài phiên bản collection tương thích với Ansible Core và môi trường thực tế; nhiều bộ cài Ansible tối giản không tự chứa toàn bộ module collection.

**Không coi Windows chỉ là Linux có đường dẫn khác**: lệnh `sudo`, `systemctl`, quyền `chmod`, biến môi trường kiểu `$HOME` và shell POSIX không tương đương trực tiếp với Windows PowerShell, NTFS ACL hoặc Windows Service Control Manager.

## 2. Ví dụ inventory và điều kiện kết nối

Giả sử một Windows Server thử nghiệm có dịch vụ WinRM qua HTTPS và chứng chỉ hợp lệ. Đây là inventory YAML minh họa:

**`inventories/lab/hosts.yml`**

```yaml
---
all:
  children:
    windows:
      hosts:
        win-lab-01:
          ansible_host: 192.0.2.40
      vars:
        ansible_connection: winrm
        ansible_port: 5986
        ansible_winrm_scheme: https
        ansible_winrm_transport: ntlm
        ansible_winrm_server_cert_validation: validate
        ansible_user: 'LAB\automation'
```

Địa chỉ thuộc dải dành cho tài liệu và tài khoản chỉ là ví dụ; phải thay theo hệ thống lab của bạn. Giá trị `ansible_password` nên được lấy từ biến Vault hoặc secret manager, không ghi mật khẩu dạng rõ vào inventory. Nếu môi trường dùng Kerberos hoặc PSRP, hãy cấu hình đúng phương thức xác thực, gói phụ thuộc trên controller và chính sách mạng.

Trước khi thử reboot, kiểm tra kết nối với module dành cho Windows:

```bash
ansible -i inventories/lab/hosts.yml windows \
  -m ansible.windows.win_ping --ask-vault-pass
```

Dùng `--ask-vault-pass` khi mật khẩu được lưu trong Vault và bộ biến được nạp phù hợp; nếu tổ chức dùng `--vault-id` hoặc secret manager, thay bằng cơ chế đó. `win_ping` chỉ xác nhận Ansible thực thi được tác vụ Windows cơ bản, **không phải phép thử ICMP ping và cũng chưa chứng minh ứng dụng đã sẵn sàng**.

Điều kiện tối thiểu trước các bài thực hành có thay đổi máy:

- Host thực sự chạy phiên bản Windows được bộ công cụ hỗ trợ và đã cấu hình WinRM/PSRP theo chính sách tổ chức.
- Controller có Ansible Core, collection `ansible.windows` và các thư viện kết nối tương ứng.
- Tài khoản có quyền cần thiết cho tính năng, file hoặc reboot đang thử nghiệm.
- Môi trường lab có quyền quản lý, có phương án khôi phục và không phục vụ tải production.

## 3. Vì sao reboot là một bước đặc biệt?

Khi cài Windows Feature, cập nhật hệ thống, thay driver hoặc hoàn tất một số bộ cài MSI, Windows có thể yêu cầu reboot trước khi thay đổi có hiệu lực. Trong lúc reboot, kết nối WinRM/PSRP sẽ bị ngắt; nếu chỉ gọi lệnh restart tùy tiện rồi chạy tác vụ tiếp theo, playbook có thể báo mất kết nối.

`ansible.windows.win_reboot` được thiết kế để **yêu cầu restart và chờ kết nối/khả năng chạy tác vụ Windows quay trở lại** theo các timeout đã định.

```mermaid
flowchart TD
    A["Task cài đặt / thay đổi hệ thống"] --> B{"Kết quả báo cần reboot?"}
    B -- "Không" --> F["Tiếp tục cấu hình"]
    B -- "Có" --> C["ansible.windows.win_reboot"]
    C --> D["Windows restart, kết nối tạm ngắt"]
    D --> E["Ansible thử kết nối lại và xác minh"]
    E --> G{"Sẵn sàng trước timeout?"}
    G -- "Có" --> F
    G -- "Không" --> H["Task thất bại: kiểm tra WinRM, boot và log"]
```

Ví dụ đơn giản:

```yaml
- name: Khởi động lại host Windows được phép bảo trì
  ansible.windows.win_reboot:
    reboot_timeout: 1800
    post_reboot_delay: 30
```

Đoạn trên **thực hiện reboot thật khi task được chạy**. Nó phù hợp ở một điểm điều phối đã xác định; tránh đặt trong playbook chạy định kỳ nếu không có điều kiện. `reboot_timeout` và `post_reboot_delay` tính bằng giây; chọn theo thời gian khởi động, tốc độ cập nhật và yêu cầu vận hành của host.

Khác với `win_ping`, `win_reboot` tự phối hợp yêu cầu reboot và kiểm tra sau restart. Trong trường hợp thông thường, không cần tự viết vòng lặp `sleep` hay gọi `Restart-Computer` rồi hy vọng kết nối còn hoạt động.

## 4. Hiểu các tham số và giới hạn của `win_reboot`

| Tham số | Tác dụng | Cách cân nhắc |
| --- | --- | --- |
| `reboot_timeout` | Giới hạn thời gian chờ các giai đoạn xác nhận reboot/kết nối lại | Tăng cho máy cập nhật lâu, nhưng cần theo dõi lỗi |
| `connect_timeout` | Timeout cho một lần thử kết nối | Phối hợp với độ trễ WinRM và mạng |
| `post_reboot_delay` | Đợi thêm sau khi máy được nhận diện là đã reboot | Dùng nếu dịch vụ hệ thống cần thời gian ổn định |
| `pre_reboot_delay` | Khoảng trễ trước khi reboot được yêu cầu | Kiểm tra hành vi thực tế của Windows và module trước khi dựa vào độ chính xác theo giây |
| `test_command` | Lệnh kiểm tra sau khi kết nối lại | Chọn phép thử phù hợp thay vì chỉ dựa vào việc mở được phiên |
| `boot_time_command` | Cách xác định thời điểm khởi động hệ thống | Chỉ tùy chỉnh nếu mặc định không phù hợp |

Tên và khả năng hỗ trợ tham số cần được đối chiếu với phiên bản `ansible.windows` đang cài. Không đặt một timeout rất lớn để che giấu sự cố như hệ thống mắc kẹt lúc startup hoặc WinRM không được bật lại.

### Kết nối lại chưa chắc đồng nghĩa ứng dụng đã sẵn sàng

Sau reboot, Ansible có thể kết nối và chạy PowerShell trước khi các thành phần như IIS, SQL Server hoặc dịch vụ nội bộ hoàn tất việc khởi động. Vì vậy, nên tách:

1. **Host trở lại:** `win_reboot` xử lý.
2. **Dịch vụ hệ thống đạt trạng thái mong muốn:** kiểm tra bằng `ansible.windows.win_service_info` hoặc mô-đun phù hợp.
3. **Ứng dụng đã sẵn sàng nghiệp vụ:** chạy health check HTTP/TCP, truy vấn API hoặc kiểm tra chuyên biệt.

Chỉ khi các điều kiện cần thiết đạt, mới cho phép host nhận lại traffic hoặc tiếp tục bước phụ thuộc.

## 5. Reboot có điều kiện sau cài Windows Feature

Một ví dụ hữu ích trên **Windows Server** là cài tính năng IIS Web Server. Module `ansible.windows.win_feature` có thể trả về cờ `reboot_required` khi hệ thống cần khởi động lại.

**`playbooks/prepare-iis.yml`**

```yaml
---
- name: Cài tính năng IIS trên Windows Server lab
  hosts: windows
  gather_facts: false
  serial: 1

  tasks:
    - name: Bảo đảm IIS Web Server có mặt
      ansible.windows.win_feature:
        name: Web-Server
        state: present
        include_management_tools: true
      register: iis_feature

    - name: Reboot khi hệ thống yêu cầu
      ansible.windows.win_reboot:
        reboot_timeout: 1800
        post_reboot_delay: 30
      when: iis_feature.reboot_required | default(false) | bool

    - name: Xác nhận phiên điều khiển Windows hoạt động
      ansible.windows.win_ping:

    - name: Đọc thông tin dịch vụ IIS
      ansible.windows.win_service_info:
        name: W3SVC
      register: iis_service

    - name: Xác nhận dịch vụ IIS tồn tại
      ansible.builtin.assert:
        that:
          - iis_service.exists
        fail_msg: "Không tìm thấy dịch vụ W3SVC sau khi cài IIS"
```

**Cách hoạt động:**

- `win_feature` thực hiện thay đổi và trả về kết quả trong `iis_feature`.
- `when` chỉ kích hoạt `win_reboot` nếu cờ `reboot_required` là true. Nếu không cần reboot, task bị skip.
- `win_reboot` chờ host khởi động lại và có thể tiếp tục thực thi module.
- `win_ping` xác nhận phiên Ansible sau reboot; `win_service_info` xác nhận service `W3SVC` tồn tại. Nếu muốn kiểm tra IIS phục vụ trang, cần thêm HTTP probe và cấu hình website phù hợp.

`serial: 1` giới hạn mỗi batch của play ở **một host**. Trong production, đây chỉ là một thành phần của kế hoạch bảo trì: vẫn phải phối hợp drain kết nối, cluster, load balancer, thời gian cho phép gián đoạn và việc chạy song song với các hệ thống khác.

**Lưu ý môi trường:** `win_feature` dành cho Windows Server; không dùng ví dụ này để kết luận có thể cài cùng feature trên mọi bản Windows client.

### Vì sao không kiểm tra `changed` rồi luôn reboot?

Không phải mọi thay đổi đều yêu cầu restart. Khi module cung cấp cờ `reboot_required`, đó là tín hiệu phù hợp hơn:

```yaml
when: iis_feature.reboot_required | default(false) | bool
```

Một tác vụ có thể báo `changed: true` nhưng hệ thống không cần reboot. Ngược lại, host có thể đã ở trạng thái pending reboot do thay đổi xảy ra trước playbook. Hãy xác định rõ playbook có trách nhiệm xử lý **reboot do tác vụ hiện tại** hay cả **pending reboot từ trước**, và đặt chính sách phù hợp.

## 6. Windows Update: tránh hai nguồn điều khiển reboot chồng nhau

Khi dùng module cập nhật Windows, `ansible.windows.win_updates` có thể tự thực hiện reboot nếu được cấu hình:

```yaml
- name: Áp dụng bản vá bảo mật trong khung bảo trì
  ansible.windows.win_updates:
    category_names:
      - SecurityUpdates
    reboot: true
    reboot_timeout: 3600
```

Đoạn này **cài bản cập nhật và có thể reboot nhiều lần**, nên chỉ phù hợp với lịch bảo trì và inventory được phê duyệt. Khi dùng `reboot: true`, module cập nhật đã đảm nhiệm phần reboot cần thiết cho chu trình cập nhật của nó. Không thêm một `win_reboot` vô điều kiện ngay sau đó chỉ vì nghĩ mọi bản vá đều cần restart thêm lần nữa.

Nếu có tác vụ cài phần mềm khác sau Windows Update, hãy xét cờ reboot của tác vụ đó riêng; không mặc định một lần reboot giải quyết mọi yêu cầu pending restart về sau.

Một số trình cài MSI trả mã thành công kèm yêu cầu reboot như `3010`. Module cài đặt có thể chuyển thông tin đó thành trường trả về riêng (tùy module). Hãy đọc giá trị kết quả được tài liệu hóa của module đang dùng thay vì suy luận reboot chỉ từ exit code hoặc `changed`.

## 7. Thứ tự, downtime và tình huống thất bại

Khi quản lý nhiều Windows Server trong một cụm, điểm khó không phải gọi được reboot mà là **chọn đúng lúc và xác nhận host thật sự trở lại trước khi tiếp tục**.

Ví dụ phương án triển khai theo đợt:

```yaml
- name: Bảo trì từng Windows Server
  hosts: windows
  serial: 1
  gather_facts: false

  pre_tasks:
    - name: Hiển thị host đang được xử lý
      ansible.builtin.debug:
        msg: "Đang bảo trì {{ inventory_hostname }}"

  tasks:
    - name: Cài IIS khi cần
      ansible.windows.win_feature:
        name: Web-Server
        state: present
      register: feature_result

    - name: Khởi động lại nếu feature yêu cầu
      ansible.windows.win_reboot:
        reboot_timeout: 1800
      when: feature_result.reboot_required | default(false) | bool

  post_tasks:
    - name: Kiểm tra kết nối sau giai đoạn bảo trì
      ansible.windows.win_ping:
```

Trong hệ thống có khách hàng sử dụng thật, cần bổ sung các bước đưa host ra khỏi vòng cân bằng tải, kiểm tra host dự phòng, chờ readiness và chỉ đưa host vào lại khi đạt kiểm tra. `serial: 1` **không tự drain request**, không bảo đảm đủ số node hoạt động và không thay thế phương án rollback.

Nếu một task timeout ở `win_reboot`, hãy kiểm tra theo thứ tự:

1. Host có thực sự reboot hay đang chờ xử lý cập nhật?
2. Máy đã có mạng và DNS hoạt động trở lại chưa?
3. WinRM/PSRP listener và firewall có được duy trì sau reboot?
4. Credential và chứng chỉ kết nối có còn hợp lệ không?
5. Module đang chờ lỗi ứng dụng hoặc `test_command` thay vì lỗi khởi động hệ điều hành?
6. Có sự cố boot hoặc trạng thái Windows Update cần xử lý tại console/qua công cụ quản trị độc lập không?

Không tự tăng `reboot_timeout` đến vô hạn: phân biệt **khởi động chậm hợp lệ** với **host không thể khởi động hoặc kết nối lại**.

## 8. Đường dẫn Windows trong YAML: quy tắc phải nhớ

Windows sử dụng dấu gạch chéo ngược `\` làm dấu phân cách thư mục trong đường dẫn phổ biến, ví dụ:

```text
C:\Program Files\ExampleApp\app.exe
C:\ProgramData\ExampleApp\config.json
D:\Deploy\packages\agent.msi
\\fileserver\share\packages\agent.msi
```

Trong YAML, **dấu nháy đơn** thường là cách dễ đọc để giữ nguyên dấu `\`:

```yaml
app_dir: 'C:\Program Files\ExampleApp'
config_path: 'C:\ProgramData\ExampleApp\config.json'
installer_path: 'D:\Deploy\packages\agent.msi'
share_path: '\\fileserver\share\packages\agent.msi'
```

**Không viết tùy tiện đường dẫn Windows trong chuỗi nháy kép YAML**, vì `\` có ý nghĩa mở đầu escape sequence:

```yaml
# Sai: \P không phải escape hợp lệ trong chuỗi YAML nháy kép
bad_path: "C:\Program Files\ExampleApp"

# Đúng: escape dấu backslash nếu chủ động dùng nháy kép
good_path: "C:\\Program Files\\ExampleApp"

# Thường dễ đọc hơn: dùng nháy đơn
preferred_path: 'C:\Program Files\ExampleApp'
```

Trong scalar **không đặt trong nháy** như `path: C:\Temp\file.txt`, YAML thường giữ dấu gạch chéo ngược như ký tự thông thường. Tuy nhiên, dấu cách, dấu hai chấm theo sau bởi khoảng trắng, dấu `#` và ký tự đặc biệt có thể tạo ra trường hợp khó đọc. Vì vậy, với đường dẫn Windows trong cấu hình Ansible, nên dùng nháy đơn nhất quán.

### 8.1. Phân biệt đường dẫn trên controller và host Windows

Khi dùng `win_copy` hoặc `win_template`:

```yaml
- name: Chép gói từ controller xuống Windows
  ansible.windows.win_copy:
    src: files/agent.zip
    dest: 'C:\Deploy\agent.zip'

- name: Render cấu hình trên Windows
  ansible.windows.win_template:
    src: templates/agent.json.j2
    dest: 'C:\ProgramData\ExampleApp\agent.json'
```

- `src` mặc định chỉ đến **file trên controller**, nên nếu controller chạy Linux, hãy dùng cách viết đường dẫn phù hợp với controller và cấu trúc repository.
- `dest` là **đường dẫn trên host Windows**, thường có ổ đĩa `C:\` hoặc `D:\`.
- Với các module có tùy chọn `remote_src`, phải đọc đúng ý nghĩa của tùy chọn trước khi dùng: nó có thể chuyển cách hiểu nguồn từ controller sang máy đích.

Đừng ghép đường dẫn source controller bằng cú pháp Windows chỉ vì file đích nằm trên Windows.

### 8.2. Tạo thư mục và kiểm tra file đích

```yaml
- name: Bảo đảm thư mục cấu hình tồn tại
  ansible.windows.win_file:
    path: 'C:\ProgramData\ExampleApp'
    state: directory

- name: Kiểm tra file cấu hình hiện có
  ansible.windows.win_stat:
    path: 'C:\ProgramData\ExampleApp\agent.json'
  register: config_stat

- name: Hiển thị trạng thái file
  ansible.builtin.debug:
    msg: "File tồn tại: {{ config_stat.stat.exists }}"
```

`win_file` và `win_stat` xử lý đường dẫn theo ngữ nghĩa Windows. Không sử dụng `ansible.builtin.file` trên Windows như thể host đích chạy Linux.

## 9. Đường dẫn UNC, quyền mạng và vấn đề double-hop

Một UNC path bắt đầu bằng **hai dấu backslash**, ví dụ:

```text
\\fileserver\deploy\packages\agent.msi
```

Khai báo an toàn trong YAML:

```yaml
package_share: '\\fileserver\deploy\packages\agent.msi'
```

Khi điều khiển Windows qua WinRM, thao tác truy cập SMB/UNC trên **một máy thứ ba** có thể thất bại dù cùng tài khoản truy cập được khi đăng nhập tương tác. Nguyên nhân thường gặp là **ủy quyền credential qua hai chặng (double-hop)**: controller xác thực tới Windows đích, rồi Windows đích phải truy cập file server.

Các hướng xử lý cần lựa chọn theo chính sách tổ chức:

- Dùng `win_copy` truyền file từ controller xuống host Windows trước khi cài.
- Cấp quyền và cấu hình phương thức ủy quyền xác thực được tổ chức cho phép, nếu thật sự cần host Windows trực tiếp truy cập UNC.
- Đưa artifact vào kho được host tải bằng HTTPS với cơ chế xác thực dành riêng, thay vì phụ thuộc vào credential phiên đăng nhập.
- Kiểm tra quyền share **và** NTFS ACL, DNS, firewall và danh tính đang chạy task.

Không bật ủy quyền credential rộng hoặc tắt xác thực TLS chỉ để vượt qua một lỗi UNC. Với dữ liệu nhạy cảm, log của Ansible và đường dẫn artifact cũng cần được kiểm soát.

## 10. Ghép đường dẫn trong PowerShell và Jinja2

Trong PowerShell, có thể sử dụng `Join-Path` để ghép các thành phần theo quy tắc của filesystem provider:

```powershell
$root = 'C:\ProgramData\ExampleApp'
$configPath = Join-Path -Path $root -ChildPath 'agent.json'
Write-Output $configPath
```

Kết quả:

```text
C:\ProgramData\ExampleApp\agent.json
```

Khi cần thao tác trên đường dẫn có các ký tự đặc biệt như `[`, `]` hoặc `*`, nên dùng các tham số **`-LiteralPath`** của PowerShell nếu cmdlet hỗ trợ, để tránh diễn giải chúng như wildcard.

Ví dụ với `win_powershell`:

```yaml
- name: Kiểm tra file bằng LiteralPath
  ansible.windows.win_powershell:
    script: |
      $Ansible.Changed = $false
      $path = 'C:\ProgramData\ExampleApp\agent.json'
      if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
          throw "Thiếu file cấu hình: $path"
      }
```

`$Ansible.Changed = $false` cho biết script trên chỉ đọc/kiểm tra, giúp kết quả Ansible không bị đánh dấu là thay đổi nếu không có tác động thực tế.

Nếu truyền đường dẫn qua biến Jinja2:

```yaml
vars:
  app_config_dir: 'C:\ProgramData\ExampleApp'
  app_config_path: '{{ app_config_dir }}\agent.json'
```

Ansible render `{{ app_config_dir }}` rồi giữ phần `\agent.json` trong chuỗi YAML nháy đơn. Khi biến đến từ inventory hoặc người dùng, cần xác thực đường dẫn hợp lệ và cân nhắc giới hạn vùng thư mục được phép thao tác để tránh ghi nhầm lên tài nguyên quan trọng.

## 11. Ba lớp mã hóa phải phân biệt

Lỗi hiển thị tiếng Việt có dấu không phải lúc nào cũng nằm ở cùng một lớp.

| Lớp | Ví dụ | Tác động |
| --- | --- | --- |
| **Mã hóa file trong repository** | YAML, Jinja2 template lưu UTF-8 | Ansible/Jinja2 đọc đúng tên biến và nội dung |
| **Mã hóa file được ghi trên Windows** | JSON, INI, XML, script cho ứng dụng Windows | Ứng dụng đích phải giải mã đúng |
| **Mã hóa đầu ra của tiến trình** | PowerShell, `cmd.exe` hoặc công cụ legacy | Ansible phải giải mã stdout/stderr đúng code page |

Còn có yếu tố **BOM** (*Byte Order Mark*) và **ký tự xuống dòng** (LF hoặc CRLF). Hai file hiển thị cùng một dòng chữ trong editor có thể có byte khác nhau, và một ứng dụng legacy có thể chỉ chấp nhận một cách ghi nhất định.

Để xử lý đúng, hãy xác định:

1. Nội dung nguồn được lưu ở encoding nào?
2. Ứng dụng sẽ đọc file đích và kỳ vọng encoding nào?
3. Lệnh tạo output đang phát ra byte theo code page nào?
4. Vấn đề chỉ nằm ở hiển thị stdout hay dữ liệu trong file đã thật sự bị biến dạng?

Không sửa cùng lúc cả code page, encoding file và dữ liệu nguồn khi chưa xác định tầng gây lỗi.

## 12. UTF-8, BOM và hành vi PowerShell 5.1 so với PowerShell 7

Windows PowerShell 5.1 và PowerShell 7 có **mặc định encoding khác nhau** ở một số thao tác ghi file:

| Trường hợp | Windows PowerShell 5.1 thường gặp | PowerShell 7 thường gặp |
| --- | --- | --- |
| `Out-File` hoặc toán tử redirect `>` mặc định | UTF-16 LE có BOM | UTF-8 không BOM |
| `Set-Content -Encoding UTF8` | UTF-8 có BOM | UTF-8 không BOM |
| Các thao tác ghi text mặc định nói chung | Có thể phụ thuộc cmdlet và code page hệ thống | Ưu tiên UTF-8, thường không BOM |
| Chương trình native/legacy | Có thể dùng OEM/ANSI code page riêng | Vẫn tùy chương trình và môi trường |

Bảng chỉ nêu **hành vi thường gặp**, không áp dụng cho mọi cmdlet, ứng dụng hoặc cách gọi. Đừng dựa vào lệnh PowerShell tạo file mà không nêu encoding, nhất là khi pipeline và máy Windows khác phiên bản PowerShell.

Ví dụ PowerShell viết text UTF-8 **không BOM** theo cách tường minh:

```powershell
$path = 'C:\ProgramData\ExampleApp\message.txt'
$text = 'Kiểm tra tiếng Việt: Hà Nội, Đà Nẵng, Cần Thơ'
$utf8NoBom = [System.Text.UTF8Encoding]::new($false)
[System.IO.File]::WriteAllText($path, $text, $utf8NoBom)
```

Lệnh yêu cầu thư mục đích đã tồn tại và tài khoản có quyền ghi. Đối với Ansible, nên ưu tiên module quản lý file hoặc template để duy trì tính idempotent; đoạn PowerShell ở đây chỉ minh họa cách quy định encoding ở tầng .NET khi ứng dụng đích có yêu cầu cụ thể.

**Không nhầm với `powershell.exe -EncodedCommand`:** đối số của cơ chế đó được mã hóa UTF-16 LE trước khi base64 theo giao thức gọi lệnh, không có nghĩa mọi file PowerShell tạo ra hoặc stdout trả về đều phải ghi UTF-16 LE.

## 13. Dùng `win_template` để tạo file Unicode có dấu

Giả sử hệ thống cần một JSON cấu hình có tên hiển thị tiếng Việt. Hãy tạo file nguồn UTF-8 và render trên Windows bằng `ansible.windows.win_template`.

**`templates/agent.json.j2`**

```jinja2
{
  "display_name": {{ agent_display_name | to_json(ensure_ascii=False) }},
  "listen_port": {{ agent_listen_port | int }},
  "environment": {{ environment_name | to_json(ensure_ascii=False) }}
}
```

Bộ lọc `to_json(ensure_ascii=False)` giữ ký tự Unicode dễ đọc và escape các ký tự đặc biệt theo JSON; tránh lắp chuỗi JSON thủ công bằng dấu ngoặc kép vì tên ứng dụng có thể chứa dấu `"`, xuống dòng hoặc ký tự khác cần escape.

**`playbooks/write-agent-config.yml`**

```yaml
---
- name: Render cấu hình Unicode trên Windows
  hosts: windows
  gather_facts: false

  vars:
    agent_config_dir: 'C:\ProgramData\ExampleApp'
    agent_display_name: 'Ứng dụng Hà Nội'
    agent_listen_port: 9090
    environment_name: 'staging'

  tasks:
    - name: Tạo thư mục cấu hình
      ansible.windows.win_file:
        path: "{{ agent_config_dir }}"
        state: directory

    - name: Render JSON theo UTF-8
      ansible.windows.win_template:
        src: templates/agent.json.j2
        dest: '{{ agent_config_dir }}\agent.json'
        output_encoding: utf-8
```

`src` được tính từ nơi Ansible tìm template trên controller; khi đặt playbook trong thư mục `playbooks/` như ví dụ, hãy tổ chức thư mục `templates/` ở vị trí được Ansible tra cứu (ví dụ `playbooks/templates/`), hoặc cung cấp đường dẫn nguồn tương ứng với cấu trúc dự án. Đừng mặc định `src` là đường dẫn Windows.

Kết quả logic dự kiến:

```json
{
  "display_name": "Ứng dụng Hà Nội",
  "listen_port": 9090,
  "environment": "staging"
}
```

Trong triển khai thực tế, **ứng dụng nhận file mới là nơi quyết định encoding phù hợp**. Nếu phần mềm cũ chỉ đọc UTF-16 hoặc code page cụ thể, chọn `output_encoding` theo định dạng được tài liệu hóa rồi kiểm tra byte thực tế. Không cố chuyển mọi file sang UTF-8 nếu ứng dụng đích không hỗ trợ.

### Kiểm chứng UTF-8 với `win_powershell`

Sau khi render, có thể đọc file và kiểm tra JSON/Unicode bằng script PowerShell chạy trên Windows:

```yaml
- name: Xác thực file JSON có thể đọc như UTF-8 nghiêm ngặt
  ansible.windows.win_powershell:
    script: |
      $Ansible.Changed = $false
      $path = 'C:\ProgramData\ExampleApp\agent.json'
      $bytes = [System.IO.File]::ReadAllBytes($path)
      $decoder = [System.Text.UTF8Encoding]::new($false, $true)
      $text = $decoder.GetString($bytes).TrimStart([char]0xFEFF)
      $config = $text | ConvertFrom-Json
      if ($config.display_name -ne 'Ứng dụng Hà Nội') {
          throw 'Tên ứng dụng không khớp: kiểm tra encoding và dữ liệu nguồn'
      }
```

`UTF8Encoding(..., $true)` yêu cầu báo lỗi khi gặp chuỗi byte UTF-8 không hợp lệ. `TrimStart` xử lý BOM UTF-8 nếu có. Task này kiểm tra một giá trị cụ thể; với hệ thống thật, bổ sung kiểm tra schema hoặc các trường bắt buộc.

**Lưu ý:** Nếu file JSON chứa secret, không in toàn bộ nội dung vào log để debug. Dùng dữ liệu thử nghiệm không nhạy cảm khi học xử lý encoding.

## 14. Khi công cụ legacy phát stdout theo code page khác UTF-8

Một executable Windows cũ có thể phát stdout theo một code page nhất định, độc lập với encoding của file cấu hình. Kết quả có thể bị hiển thị sai dấu dù chính file trên đĩa không hỏng.

Các module như `ansible.windows.win_command` có tùy chọn `output_encoding_override` để chỉ định cách giải mã output của **chương trình phát ra byte**.

Ví dụ giả định tổ chức xác nhận một công cụ legacy phát stdout theo Windows-1258:

```yaml
- name: Đọc báo cáo từ công cụ legacy có output Windows-1258
  ansible.windows.win_command:
    cmd: 'C:\Tools\legacy-report.exe'
    output_encoding_override: windows-1258
  register: legacy_report

- name: Hiển thị báo cáo sau khi giải mã
  ansible.builtin.debug:
    var: legacy_report.stdout
```

Đường dẫn executable và mã hóa Windows-1258 chỉ là **giả định minh họa**. Phải xác nhận code page thực của chương trình; nhiều chương trình Windows cũ sử dụng code page OEM khác, kể cả khi giao diện hệ điều hành đặt ngôn ngữ tiếng Việt.

Tùy chọn trên **không sửa encoding của file** và không thay đổi logic ứng dụng. Nó điều chỉnh cách đọc stdout/stderr của chương trình. Nếu file nguồn đã lưu sai byte thì thay đổi `output_encoding_override` không cứu được nội dung.

### Khi nào cần thay đổi console code page?

Một số chương trình có thể thay đổi encoding đầu ra theo console code page (ví dụ kiểm tra với `chcp`), nhưng không phải chương trình nào cũng làm vậy. Việc ép `chcp 65001` không phải giải pháp phổ quát và có thể tạo khác biệt không mong muốn với công cụ cũ.

Nếu ứng dụng có tham số xuất UTF-8 riêng, hãy ưu tiên dùng tùy chọn chính thức đó. Nếu không, xác định code page hiện tại và chọn decoder thích hợp. Không dùng việc chuyển đổi encoding theo nhiều vòng để che giấu dữ liệu nguồn bị hỏng.

## 15. Ngắt dòng CRLF, đường dẫn có dấu cách và dấu ngoặc

Với file text, Windows truyền thống dùng **CRLF** (`\r\n`), còn nhiều repository Linux dùng **LF** (`\n`). Phần lớn công cụ hiện đại chấp nhận cả hai, nhưng một số chương trình cũ hoặc định dạng script có thể yêu cầu kiểu xuống dòng riêng.

Khi một ứng dụng yêu cầu CRLF/BOM hoặc encoding cụ thể, hãy kiểm tra khả năng cấu hình của module `win_template` trong phiên bản collection đang dùng (ví dụ các tham số xuất text/encoding mà module hỗ trợ) và kiểm tra **byte file thực tế** sau khi deploy. Đừng đặt chính sách chuyển LF/CRLF cho toàn repo nếu chỉ một chương trình đích cần.

**Đường dẫn có dấu cách** như `C:\Program Files\ExampleApp\app.exe` cũng có hai lớp escape:

- YAML phải đọc đúng chuỗi path; nháy đơn là đủ trong giá trị biến.
- PowerShell/cmd hoặc chương trình nhận path phải xử lý đúng tham số có dấu cách.

Ví dụ trong PowerShell:

```powershell
$exe = 'C:\Program Files\ExampleApp\app.exe'
& $exe --version
```

Dấu `&` là **call operator** của PowerShell, chạy file executable có đường dẫn chứa dấu cách. Không dùng kiểu nối chuỗi `"C:\Program Files\ExampleApp\app.exe --version"` rồi cho rằng PowerShell tự biết tách executable và tham số.

Trong Ansible, `win_command` phù hợp khi không cần shell pipeline. `win_shell` hoặc `win_powershell` phù hợp khi cần cú pháp PowerShell, biến môi trường hoặc pipeline; hãy chọn module theo yêu cầu thay vì phụ thuộc mặc định của shell.

## 16. Mẫu playbook kết hợp đường dẫn, cấu hình Unicode và reboot

Ví dụ sau minh họa một luồng dùng chung, **không tự reboot vô điều kiện**:

```yaml
---
- name: Chuẩn bị cấu hình Windows lab
  hosts: windows
  gather_facts: false
  serial: 1

  vars:
    app_config_dir: 'C:\ProgramData\ExampleApp'
    app_display_name: 'Dịch vụ thử nghiệm Đà Nẵng'

  tasks:
    - name: Tạo thư mục cấu hình
      ansible.windows.win_file:
        path: "{{ app_config_dir }}"
        state: directory

    - name: Ghi cấu hình Unicode từ template
      ansible.windows.win_template:
        src: templates/app.json.j2
        dest: '{{ app_config_dir }}\app.json'
        output_encoding: utf-8
      register: app_config_result

    - name: Thông báo khi cấu hình thực sự đổi
      ansible.builtin.debug:
        msg: "File cấu hình đã thay đổi trên {{ inventory_hostname }}"
      when: app_config_result.changed

    - name: Kiểm tra Windows còn nhận tác vụ
      ansible.windows.win_ping:
```

**`templates/app.json.j2`** tại vị trí template mà Ansible tra cứu:

```jinja2
{
  "name": {{ app_display_name | to_json(ensure_ascii=False) }},
  "config_version": 1
}
```

Cần xác định app.json thuộc ứng dụng nào và **ứng dụng đó có cần restart hay không**. Ví dụ không tự reboot hoặc restart vì thay file JSON thông thường không có nghĩa Windows cần khởi động lại. Nếu một tác vụ cài tính năng ở trước trả về `reboot_required`, chèn `win_reboot` có điều kiện tại điểm phù hợp như mục 5.

Để quy trình tái sử dụng được giữa dev/staging/production, đưa `app_display_name`, đường dẫn, port hoặc feature flags vào role defaults/group vars riêng theo môi trường và giữ task logic trong một role. Bảo vệ các giá trị nhạy cảm bằng Vault hoặc secret manager, đồng thời kiểm tra biến bắt buộc trước khi ghi file.

## 17. Kiểm tra thay đổi trước khi vận hành nhiều host

Một playbook có reboot phải được xem như hoạt động **có thể gây gián đoạn dịch vụ**. Trước khi chạy thật:

```bash
# Chỉ liệt kê host, không kết nối hay reboot
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/prepare-iis.yml --list-hosts

# Kiểm tra cấu trúc playbook
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/prepare-iis.yml --syntax-check

# Mô phỏng trong phạm vi module hỗ trợ
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/prepare-iis.yml --check --diff --limit win-lab-01
```

Khả năng `--check` của module Windows khác nhau; kết quả mô phỏng không thể bảo đảm đầy đủ chuyện reboot, kết nối lại hoặc trạng thái dịch vụ sau khi khởi động. Khi cần chạy thật trên lab:

```bash
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/prepare-iis.yml --limit win-lab-01
```

Đây là **lệnh thay đổi hệ thống và có thể reboot**. Chỉ chạy trong khung bảo trì được cho phép. Bản thân `serial: 1` không thay thế việc bảo đảm có console/đường truy cập cứu hộ nếu WinRM không trở lại.

Với template chứa secret, `--diff` có thể tiết lộ nội dung cấu hình. Hãy cấu hình `no_log`, phân quyền, Vault và chính sách lưu log/artifact trước khi cho pipeline chạy với bí mật thật.

### Checklist trước khi thực thi production

1. Inventory có đúng host và đúng môi trường không? Đã kiểm tra `--list-hosts` và `--limit` chưa?
2. Kết nối WinRM/PSRP, TLS, tài khoản và quyền reboot đã được xác nhận chưa?
3. Tác vụ nào **thật sự yêu cầu reboot**, tín hiệu nào chứng minh điều đó?
4. Có quy trình drain/health check/giám sát cụm và khung bảo trì phù hợp không?
5. Timeout reboot có phản ánh thời gian restart thực tế trên server không?
6. Đường dẫn trên controller và Windows đã tách đúng chưa? YAML có dùng nháy hợp lý?
7. File đích cần UTF-8, UTF-16 hay code page legacy? Có kiểm tra byte, BOM và ngắt dòng chưa?
8. Có nguy cơ log chứa secret hoặc diff file chứa token không?
9. Sau reboot, bước nào xác nhận **ứng dụng** sẵn sàng ngoài `win_ping`?
10. Nếu host không kết nối lại, ai có quyền truy cập console và phương án khôi phục?

## 18. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `win_reboot` timeout dù host đã bật | WinRM chưa khởi động, firewall/TLS lỗi, hoặc phép thử hậu reboot chưa đạt | Kiểm tra listener, mạng, event log và timeout; xác minh qua console |
| Reboot lặp sau mọi lần chạy | Đặt `win_reboot` vô điều kiện | Dùng cờ `reboot_required` hoặc điều kiện có căn cứ |
| Module báo sai YAML khi ghi `C:\Program Files` | Dùng chuỗi nháy kép có `\P` không hợp lệ | Dùng nháy đơn hoặc escape `\\` trong nháy kép |
| Chép file thất bại vì nhầm đường dẫn | `src` được hiểu trên controller thay vì Windows | Xác định ý nghĩa `src`, `dest` và `remote_src` của module |
| Truy cập UNC thất bại khi chạy qua WinRM | Double-hop hoặc thiếu quyền share/NTFS | Sao chép từ controller hoặc dùng phương thức ủy quyền được phê duyệt |
| Đường dẫn có `[`/`]` không khớp | PowerShell diễn giải wildcard | Dùng `-LiteralPath` nếu cmdlet hỗ trợ |
| File JSON có tiếng Việt bị lỗi | Template xuất encoding khác ứng dụng cần, hoặc source đã lưu sai | Kiểm tra source UTF-8, `output_encoding` và byte thực tế |
| PowerShell 5.1 ghi file khác PowerShell 7 | Mặc định BOM/UTF-16/UTF-8 khác nhau | Nêu encoding khi ghi file; kiểm chứng kết quả |
| Log native tool sai dấu nhưng file vẫn đúng | stdout dùng OEM/ANSI code page | Xác nhận code page và dùng `output_encoding_override` đúng giá trị |
| Lỗi vẫn còn sau khi `chcp 65001` | Ứng dụng không phụ thuộc console code page hoặc dữ liệu nguồn đã hỏng | Chẩn đoán lớp encoding, không ép code page mù quáng |
| `win_ping` thành công nhưng web chưa lên | Host sẵn sàng nhận tác vụ nhưng ứng dụng chưa ready | Thêm health check nghiệp vụ |
| `--check` đạt nhưng chạy thật thất bại | Check mode không mô phỏng đầy đủ reboot/tài nguyên mới | Thử trên VM/staging có quyền, kiểm tra hồi phục |

## 19. Bài tập thực hành

**Bài 1 — Nhận diện đường dẫn.** Viết ba biến YAML chứa `C:\Program Files\Demo App`, `D:\Config\settings.json` và `\\server\share\file.txt` bằng nháy đơn. Giải thích vì sao chuỗi `"C:\Program Files\Demo App"` có thể không hợp lệ trong YAML.

**Bài 2 — Phân biệt nguồn và đích.** Tạo một file nhỏ UTF-8 trên controller; dùng `ansible.windows.win_copy` đưa vào `C:\Temp\AnsibleLab\` trên host lab. Kiểm tra bằng `win_stat`. Xác định chính xác bên nào đọc `src` và bên nào ghi `dest`.

**Bài 3 — Reboot có điều kiện.** Trên Windows Server lab, cài feature được phép bằng `win_feature` và đăng ký kết quả. Chỉ dùng `win_reboot` khi `reboot_required` là true. Chạy `win_ping` sau tác vụ để kiểm tra kết nối.

**Bài 4 — Encoding Unicode.** Tạo template JSON có `"Máy chủ Hà Nội"` và render bằng `win_template output_encoding: utf-8`. Dùng `win_powershell` đọc file bằng decoder UTF-8 nghiêm ngặt, parse JSON và xác minh tên có dấu.

**Bài 5 — So sánh PowerShell.** Trong hai máy/phiên bản PowerShell được phép thử, ghi cùng một chuỗi bằng `Out-File` mặc định và bằng .NET `UTF8Encoding` tường minh. So sánh byte đầu (BOM nếu có) và đọc lại tên tiếng Việt.

**Bài 6 — Chẩn đoán output cũ.** Với một công cụ có code page đã được xác nhận, thử `win_command` cùng `output_encoding_override` phù hợp. Chứng minh thay đổi này chỉ ảnh hưởng cách giải mã output, không sửa byte của file nguồn.

**Bài 7 — Quy trình nhiều máy.** Tạo inventory gồm hai Windows VM lab; dùng `serial: 1`, lệnh kiểm tra kết nối, điều kiện reboot và hậu kiểm. Giải thích tại sao vẫn cần quy trình drain traffic và xác nhận ứng dụng thật.

### Câu hỏi tự đánh giá

1. `win_reboot` khác `win_shell: Restart-Computer` ở điểm nào?
2. Vì sao không nên reboot chỉ dựa vào `changed: true`?
3. Sau reboot, `win_ping` và HTTP health check kiểm tra những điều gì khác nhau?
4. Vì sao `'C:\Program Files\App'` trong YAML thường an toàn hơn `"C:\Program Files\App"`?
5. Cách phân biệt đường dẫn trên controller với đường dẫn đích Windows trong `win_template` là gì?
6. Double-hop ảnh hưởng thế nào khi Windows host cần đọc gói từ UNC share?
7. File output bị lỗi Unicode và stdout bị lỗi Unicode có nhất thiết cùng nguyên nhân không?
8. Những điểm khác biệt encoding nào cần kiểm tra khi chuyển từ Windows PowerShell 5.1 sang PowerShell 7?
9. `output_encoding_override` có thể sửa dữ liệu đã lưu sai trong file không?
10. Vì sao `serial: 1` không tự bảo đảm ứng dụng không gián đoạn khi reboot?

## Ghi nhớ

- **Reboot là một phần của quy trình triển khai Windows:** dùng `ansible.windows.win_reboot` ở điểm có chủ đích và dựa vào tín hiệu `reboot_required` khi module hỗ trợ.
- **Kết nối lại chưa đủ:** xác minh WinRM/PSRP, dịch vụ và readiness ứng dụng theo từng lớp.
- **Đường dẫn Windows:** ưu tiên chuỗi YAML nháy đơn cho ký tự `\`; nhớ phân biệt `src` trên controller với `dest` trên máy Windows và lưu ý UNC/double-hop.
- **Mã hóa ký tự:** phân biệt encoding file nguồn, file đích và stdout; kiểm tra UTF-8/BOM/UTF-16, CRLF và khác biệt giữa PowerShell 5.1 với PowerShell 7.
- **Tự động hóa nhiều máy:** kiểm tra inventory, syntax, check/diff trong phạm vi hỗ trợ, phân quyền Vault và chiến lược reboot từng đợt trước khi vận hành thật.
