# Chạy ma trận kiểm thử và canary trước khi đổi môi trường thực thi chung

Một nhóm vận hành dùng Ansible Execution Environment (EE) chung cho nhiều Job Template. Khi cập nhật image này để vá thư viện Python hoặc nâng phiên bản collection, playbook quản lý Linux có thể vẫn chạy tốt, nhưng job Windows lại lỗi WinRM, job thiết bị mạng không nhận đúng module, hoặc workflow production bắt đầu thất bại vì dependency không còn tương thích. **Đổi môi trường thực thi chung là một thay đổi nền tảng có phạm vi ảnh hưởng lớn**, dù không sửa một dòng playbook nào.

Bài thuộc chương **Nâng cấp** của module tự động hóa cấu hình hạ tầng bằng Ansible. Bạn sẽ kết hợp inventory, kết nối, playbook, module, biến Jinja2, roles, collections, Ansible Vault, kiểm tra thay đổi trước khi chạy và quy trình vận hành nhiều máy để thiết kế **ma trận kiểm thử đại diện, triển khai canary có kiểm soát và điều kiện go/no-go trước khi chuyển EE mặc định hoặc EE được dùng chung**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vì sao nâng cấp **EE dùng chung** có thể ảnh hưởng đồng thời nhiều loại automation và nhiều môi trường.
- Liệt kê những thành phần cần khóa khi so sánh **baseline EE** và **candidate EE**: base image, ansible-core, collections, Python packages, system packages, plugin và registry digest.
- Lập **ma trận kiểm thử theo workload**, bao phủ Linux/SSH, Windows/WinRM hoặc PSRP, network CLI/API, Vault, roles/collections, delegated tasks, workflow và lịch chạy.
- Thiết kế kiểm tra từ static validation, smoke test tới integration/post-check ở staging, cùng tiêu chí so sánh trước–sau.
- Chạy **canary trên một tập Job Template và host thực sự đại diện**, thu bằng chứng rồi quyết định mở rộng hay dừng.
- Đổi EE được dùng chung một cách có thể kiểm toán, có đường rollback, tránh ảnh hưởng các job đang chạy và các lịch tự động.
- Nhận biết những «kết quả xanh giả» như chỉ kiểm tra version, chỉ chạy `--syntax-check` hoặc chỉ thử một máy Linux.

## 2. «Môi trường thực thi chung» là gì?

Trong Ansible, **Execution Environment** thường là một container image chứa runtime chạy automation. Tùy mô hình triển khai, image có thể chứa:

- Phiên bản **ansible-core** và công cụ thực thi liên quan.
- **Collections** và các plugin/module/connection plugin mà playbook sử dụng.
- **Python interpreter** trong image và các Python libraries cần cho module hoặc API client chạy ở phía controller/EE.
- **Thư viện hệ thống, công cụ dòng lệnh và chứng chỉ CA** phục vụ các tác vụ đặc thù.
- Cấu hình và dependency nền được kiểm soát trong quá trình build.

Trong AWX hoặc Automation Controller, một EE có thể được chọn tại Job Template, Project, Organization hoặc theo thiết lập/luồng kế thừa tùy phiên bản sản phẩm. **«EE chung»** trong bài là image hoặc cấu hình EE mà **nhiều job cùng phụ thuộc**, không nhất thiết là một container đang chạy duy nhất.

~~~text
                EE: automation-standard:v1
                           |
            +--------------+---------------+
            |              |               |
            v              v               v
       Linux Jobs      Windows Jobs      Network Jobs
       SSH/sudo        WinRM/PSRP         network_cli
            |              |               |
            +--------------+---------------+
                           |
                       Workflows
                   Staging / Production

             Đề xuất đổi v1 -> v2
                           |
                  Phải kiểm tra tác động
              trên các loại workload liên quan
~~~

Đổi tag `automation-standard:v1` thành `v2` không đảm bảo nội dung hai image được định danh hoặc lưu giữ bất biến. Khi có thể, hãy **ghi digest image** cùng với tên repository/tag để phân biệt chính xác bản được kiểm chứng. Khả năng sử dụng image digest, cách kéo image và cấu hình EE cụ thể phụ thuộc runner/Controller/registry đang dùng.

### 2.1. Không đồng nhất EE với toàn bộ nền tảng Ansible

| Thành phần | Được thay trực tiếp khi đổi EE? | Lưu ý |
| --- | --- | --- |
| ansible-core trong container | Thường có | Có thể thay đổi module/plugin behavior |
| Collections trong container | Có nếu image đóng gói chúng | FQCN và dependency cần tương thích |
| Python và Python packages trong EE | Có | Ảnh hưởng lookup/filter/API client chạy tại controller |
| System packages/CLI trong EE | Có | Ví dụ SSH client, git, library xác thực |
| Python trên managed Linux host | **Không tự động** | Module chạy trên host còn phụ thuộc interpreter của host |
| Windows PowerShell/WinRM service | **Không tự động** | Transport và module phía EE có thể thay đổi |
| Firmware/router OS | **Không tự động** | Collection mới có thể đổi hỗ trợ và hành vi |
| Inventory/host vars | **Không tự động** | Vẫn là đầu vào cần giữ khi so sánh |
| Credentials/Vault IDs | **Không tự động** | EE mới phải còn sử dụng được cơ chế cấp secret |
| Git playbooks/roles | **Không tự động** | Không đổi code giữa baseline và candidate khi benchmark |
| Controller/AWX server version | **Không tự động** | EE compatibility với platform phải được kiểm tra |

Khi một job thất bại sau đổi EE, không được kết luận ngay «ansible-core mới bị lỗi». Thay đổi có thể nằm ở collection, Python library, bản OpenSSH, chứng chỉ CA, policy image, hoặc cách EE mới được runner khởi tạo.

## 3. Vì sao không đổi EE mặc định ngay?

Việc thay EE dùng chung có **blast radius** rộng vì nó tác động gián tiếp đến những job vốn không thuộc thay đổi hiện tại.

| Tình huống | Hệ quả có thể xảy ra |
| --- | --- |
| Collection network bị nâng major version | Module/resource behavior, kết nối CLI hoặc facts khác |
| Thư viện Python bị thay đổi | Cloud/API lookup và plugin tùy biến không import được |
| Python mới không tương thích filter tự viết | Template Jinja2 trả kết quả khác hoặc lỗi |
| SSH client/cipher/CA trong image đổi | Host key/authentication hoặc HTTPS requests thất bại |
| EE thiếu package hệ thống trước đây có | Một task chạy CLI bên trong EE báo `command not found` |
| Chọn image mới làm EE mặc định cho nhiều job | Các lịch chạy production có thể đổi runtime bất ngờ |
| Registry không cho execution node kéo image | Job chưa tới bước thực thi playbook đã thất bại |
| Nhiều automation cùng thử canary vào một hệ thống | Tạo tải, lock, race condition hoặc drift |

Mục tiêu không chỉ là **image mới có chạy được hay không**. Ta cần chứng minh **các hành vi quan trọng của tập automation bị ảnh hưởng vẫn đúng**, trong điều kiện đủ tương đương với vận hành thật.

## 4. Khóa và ghi dấu baseline trước khi nâng cấp

Trước khi build candidate, ghi lại **bản đã biết tốt** của EE hiện tại và các đầu vào công việc.

~~~yaml
# Ví dụ hồ sơ thay đổi; đây là dữ liệu minh họa, không phải cú pháp AWX/AAP import
upgrade_release:
  change_id: CHG-EXAMPLE-204
  source_commit: "<git-commit-duoc-duyet>"
  baseline:
    ee_image: "registry.example.invalid/ansible/standard@sha256:<digest-cu>"
    ansible_core: "<phien-ban-cu>"
    collections_lock: "<checksum-file-khoa-phu-thuoc-cu>"
  candidate:
    ee_image: "registry.example.invalid/ansible/standard@sha256:<digest-moi>"
    ansible_core: "<phien-ban-moi>"
    collections_lock: "<checksum-file-khoa-phu-thuoc-moi>"
  target_scope:
    environment: staging
    job_templates:
      - "Configure Linux - Staging"
      - "Verify Windows - Staging"
      - "Network Audit - Staging"
~~~

Đường dẫn image với `<digest-cu>` và `<digest-moi>` là **placeholder**; hãy dùng digest thực đã xác minh từ registry. Không nhập nguyên chuỗi ví dụ này để chạy production. Bản ghi phải có người phụ trách, ngày kiểm thử, điều kiện go/no-go và kế hoạch phục hồi.

### 4.1. Thu thập phiên bản từ chính EE

Một bộ lệnh chỉ đọc khi đã vào đúng EE/runner được phép:

~~~bash
ansible --version
ansible-galaxy collection list
python -V
python -m pip list --format=freeze
~~~

Với image dùng Python interpreter khác tên `python`, phải chọn interpreter đã được xác minh trong EE. Danh sách package chỉ cho thấy **trạng thái hiện tại của container**, không chứng minh image đã được build tái hiện đầy đủ. Nên kết hợp build manifest, registry digest và dependency lock/test evidence.

### 4.2. Khoanh vùng những job đang dùng EE cũ

Kiểm kê trong AWX/Automation Controller hoặc nền tảng chạy job:

- Những **Job Template** nào trỏ trực tiếp tới EE cũ?
- Có Project/Organization/template nào **kế thừa** EE mặc định từ cấu hình khác?
- Các **Workflow Job Template** nối job nào với nhau?
- Có **Schedules**, webhooks, CI triggers hoặc rulebook nào có thể tự khởi chạy trong cửa sổ đổi EE?
- Có **execution node/instance group** nào khác vùng mạng, OS hoặc chính sách pull registry?
- Các job nào cần **Secret/Vault ID**, custom plugin, chứng chỉ hoặc proxy?
- Có job nào **đang chạy** hay nằm trong queue khi định đổi cấu hình chung?

Một bảng phụ thuộc giúp tránh bỏ sót:

| Job/Workflow | Môi trường | EE hiện tại | Kết nối | Quyền & bí mật | Mức rủi ro |
| --- | --- | --- | --- | --- | --- |
| Configure Linux | Staging/Prod | Shared EE | SSH + `become` | Machine Credential, Vault | Cao khi thay production |
| Patch Windows | Staging/Prod | Shared EE | WinRM/PSRP | Windows Credential | Cao |
| Network Audit | Staging/Prod | Shared EE | network_cli/API | Network Credential | Trung bình/cao |
| Cloud Inventory Sync | Chung | Shared EE hoặc process riêng | Cloud API | Cloud Credential | Có thể ảnh hưởng host scope |
| Daily Read-only Verify | Chung | Shared EE | SSH/HTTPS | Quyền đọc | Ảnh hưởng monitoring |

**Không được giả định inventory sync dùng cùng EE với playbook**, vì cơ chế chạy các công việc nội bộ hoặc plugin có thể khác theo phiên bản Controller/AWX. Phải xác minh job execution path thực tế.

## 5. Xây ma trận kiểm thử theo loại workload

Ma trận kiểm thử (*test matrix*) không phải chạy cùng một lệnh ping trên nhiều host. Nó phải chọn **những tổ hợp đại diện về loại công việc, kết nối, dependency, quyền và đường thực thi**.

### 5.1. Ma trận kiểm thử tối thiểu

| Nhóm kiểm thử | Điều kiện đại diện | Phép thử chính | Điều kiện PASS |
| --- | --- | --- | --- |
| **Linux SSH** | Ít nhất một distro/OS version điển hình, sudo/no-sudo | `ping` Ansible, facts cần dùng, `become`, template/copy | Kết nối và module tương thích, hậu kiểm đạt |
| **Windows** | WinRM hoặc PSRP, account/quyền thực | `win_ping`, facts/registry/service phù hợp | Không lỗi transport/PowerShell/module |
| **Network** | Các platform được vận hành, network_cli/HTTPAPI/NETCONF | Lệnh `show` và structured facts đọc-only | Kết nối ổn định, dữ liệu parse đúng |
| **Cloud/API** | Credential/region/API version đại diện | Một API read-only và plugin lookup/inventory | Không lỗi TLS/import/rate-limit, schema đúng |
| **Jinja2/filter/lookup** | Template và custom plugin quan trọng | Render với bộ biến cố định và so output | Không sai biệt ngoài thay đổi được duyệt |
| **Roles/Collections** | Role có dependency, modules FQCN | Load role, module resolution, run chức năng | Không lỗi import/parameters/deprecation chặn |
| **Vault/Secrets** | Vault ID và credential thật ở môi trường test | Giải mã biến và thực hiện task không lộ secret | Đúng quyền, không lộ dữ liệu vào log |
| **Delegated tasks** | `delegate_to: localhost`, HTTP/API từ EE | Probe qua CA/proxy/registry phù hợp | API/TLS đạt từ đúng execution node |
| **Workflow & approvals** | Staging apply → verify → approval | Chạy nhánh PASS/FAIL và quyền | Dừng đúng khi lỗi; không bỏ qua gate |
| **Schedules & API launch** | Một schedule hoặc CI trigger lab | Launch, poll Job ID, đối chiếu kết quả | Không thay đổi hành vi quyền/API |
| **Concurrency/scale** | Nhiều host, forks/serial/strategy đại diện | Benchmark nhỏ có kiểm soát | Không tăng lỗi; thời gian trong ngưỡng |
| **Failure/rollback** | Một job gây lỗi có kiểm soát trong lab | Xác nhận fail/stop/recovery | Không tiếp tục production ngoài ý muốn |

**Tối thiểu phải chọn từng nhánh có rủi ro cao**, không nhất thiết chạy tích Descartes mọi tổ hợp. Nếu hệ thống có hàng trăm job, dùng phân nhóm theo **kiểu runtime/connection/plugin và tác động nghiệp vụ** để chọn tập đại diện, rồi bao phủ thêm các ngoại lệ có dependency hiếm.

### 5.2. Các chiều cần kết hợp

~~~text
Test cases
  = Kiểu kết nối / nền tảng
  × Phiên bản host/API đại diện
  × Loại công việc và module đặc thù
  × Runtime/EE và credential path
  × Môi trường và mức độ rủi ro
~~~

Trong thực tế, dùng **risk-based coverage** thay cho chạy hết mọi tổ hợp. Ví dụ, một job mạng đọc cấu hình có thể cần ít thao tác hơn một playbook thay ACL hoặc routing, nhưng vẫn phải kiểm tra transport, collection và parser với đúng platform.

## 6. Phân tầng kiểm thử: từ tĩnh đến chức năng

Ma trận nên chạy theo nhiều tầng, giúp lỗi rẻ được phát hiện trước khi đến môi trường rủi ro cao.

| Tầng | Mục tiêu | Ví dụ | Chưa chứng minh được |
| --- | --- | --- | --- |
| **T0 – Build & provenance** | Image build và truy xuất được, dependency được nhận dạng | Digest, scan, danh sách collections | Playbook tương thích runtime |
| **T1 – Static** | Parsing/import/cấu trúc hợp lệ | YAML lint, `ansible-lint`, `--syntax-check` | SSH/WinRM/network và nghiệp vụ |
| **T2 – Unit-ish / render** | Custom filter/lookup và template chạy đúng | Render với biến fixture, `assert` | Các máy đích hoạt động |
| **T3 – Connectivity & smoke** | Transport và module cốt lõi hoạt động | `ping`, `win_ping`, `ios_command` | Thay cấu hình thật và dịch vụ khỏe |
| **T4 – Staging apply** | Cấu hình được áp dụng trên môi trường thử nghiệm | Role/playbook thật, handler, restart được kiểm soát | Production không có drift/khác biệt |
| **T5 – Post-check** | Hành vi dịch vụ/network đúng | Service, port, API, TLS, version, routes | Mọi workload chưa được chọn test |
| **T6 – Canary production** | Kiểm tra tại một phạm vi production giới hạn | One template/host/batch được phép | Tất cả template/môi trường đã an toàn |
| **T7 – Gradual rollout** | Mở rộng theo từng nhóm, giám sát | Thêm template/team/site, so dashboard | Không có lỗi tương lai |

Các tầng T4–T7 **phải được triển khai thật trong phạm vi được phép**, không thể thay bằng một lượt `--check`. Check mode có thể không dự báo đúng module thay đổi package, khởi động dịch vụ, công cụ mạng hoặc plugin tùy biến.

### 6.1. T1: kiểm tra tĩnh với candidate EE

Ví dụ lệnh chạy **bên trong candidate EE** hoặc runner đã gắn candidate image:

~~~bash
ansible --version
ansible-galaxy collection list
ansible-doc -t module ansible.builtin.ping
ansible-doc -t module ansible.windows.win_ping
ansible-doc -t module cisco.ios.ios_command

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --syntax-check
~~~

Nếu dùng `ansible-lint`, công cụ phải được cài trong môi trường kiểm thử đã khóa, hoặc dùng một job lint riêng với version và dependency được kiểm soát. Việc `ansible-doc` tìm thấy module chỉ chứng minh module **được phân giải**, không xác nhận runtime trên đích.

### 6.2. T2: kiểm tra compatibility của template/Jinja2

Khi EE nâng Python/Jinja2 hoặc collection có custom filters, một template có thể render khác dù không lỗi cú pháp.

~~~jinja2
# templates/widget.ini.j2
[service]
port={{ widget_port | int }}
upstream={{ widget_upstream }}
environment={{ deploy_environment }}
~~~

Trong test, chuẩn bị **cùng bộ biến fixture** ở baseline và candidate rồi so:

- Kết quả render có đúng key và value không?
- Có thay thứ tự cấu hình/whitespace ngoài dự kiến không?
- Custom lookup/filter có load được trên Python mới không?
- Giá trị secret có được che khi ghi log/diff không?

Không thay biến production vào template rồi in toàn bộ kết quả lên artifact công khai. Nếu output chứa secret, so checksum/thuộc tính có kiểm soát hoặc làm kiểm thử trong vùng log được bảo vệ.

## 7. Ví dụ playbook smoke test theo ba nhóm nền tảng

Các ví dụ dưới đây **chỉ đọc/kiểm tra**, dành cho lab hoặc staging được cho phép. Không chạy trên hostname ví dụ vì chúng không phải máy thật.

### 7.1. Inventory mẫu

~~~yaml
# inventories/staging/hosts.yml
---
all:
  children:
    ee_linux_probe:
      hosts:
        linux01.example.invalid:
          ansible_host: 192.0.2.61
      vars:
        ansible_connection: ansible.builtin.ssh
        ansible_user: automation

    ee_windows_probe:
      hosts:
        win01.example.invalid:
          ansible_host: 192.0.2.62
      vars:
        ansible_connection: ansible.builtin.psrp
        ansible_user: test_automation
        ansible_psrp_protocol: https
        # TLS, credential và cert validation theo chính sách lab.

    ee_network_probe:
      hosts:
        ios01.example.invalid:
          ansible_host: 192.0.2.63
      vars:
        ansible_connection: ansible.netcommon.network_cli
        ansible_network_os: cisco.ios.ios
        ansible_user: network_audit
~~~

Các địa chỉ `192.0.2.0/24` và domain `.invalid` chỉ là placeholder của tài liệu. `psrp` cần kết nối PowerShell Remoting/PSRP đã được cấu hình và thư viện controller phù hợp; nếu tổ chức dùng `winrm`, phải thử đúng transport thực tế thay vì giả định `psrp` có thể thay thế không khác biệt.

**Không lưu** `ansible_password`, `ansible_become_password` hoặc token Vault plaintext trong repo. Trong AWX/Controller, gắn credential staging được cấp bởi cơ chế của nền tảng; trong CLI, lấy secret từ Vault/secret manager phù hợp.

### 7.2. Playbook Linux: SSH và Python

~~~yaml
# playbooks/ee-smoke-linux.yml
---
- name: EE Linux smoke test
  hosts: ee_linux_probe
  gather_facts: false

  tasks:
    - name: Xác nhận Ansible module chạy qua SSH
      ansible.builtin.ping:
      changed_when: false

    - name: Đọc facts nhỏ cần thiết
      ansible.builtin.setup:
        gather_subset:
          - min

    - name: Xác nhận thông tin hệ điều hành có mặt
      ansible.builtin.assert:
        that:
          - ansible_facts.distribution is defined
          - (ansible_facts.distribution | length) > 0
~~~

`ansible.builtin.ping` không phải ICMP; nó kiểm tra khả năng chạy Python module trên managed Linux host qua connection. Nếu nâng Python trong EE mà Linux host không có interpreter phù hợp thì việc lỗi module cần được phân tích ở đúng phía controller/managed node.

### 7.3. Playbook Windows: PSRP/WinRM và module Windows

~~~yaml
# playbooks/ee-smoke-windows.yml
---
- name: EE Windows smoke test
  hosts: ee_windows_probe
  gather_facts: false

  tasks:
    - name: Kiểm tra khả năng chạy module Windows
      ansible.windows.win_ping:

    - name: Đọc thông tin dịch vụ WinRM
      ansible.windows.win_service_info:
        name: WinRM
      register: winrm_info

    - name: Xác nhận service WinRM tồn tại
      ansible.builtin.assert:
        that:
          - winrm_info.exists | bool
        fail_msg: "Không thể xác minh WinRM service"
~~~

Không cần chạy `ansible.builtin.ping` Python dành cho Linux để đánh giá Windows. Job này thử connection plugin và module `ansible.windows`; còn production có thể dùng các task registry, package hoặc DSC riêng nên phải có test chức năng khác đại diện.

### 7.4. Playbook network: CLI read-only

~~~yaml
# playbooks/ee-smoke-network.yml
---
- name: EE Network smoke test - Cisco IOS lab
  hosts: ee_network_probe
  gather_facts: false

  tasks:
    - name: Đọc phiên bản IOS theo CLI được thiết bị hỗ trợ
      cisco.ios.ios_command:
        commands:
          - show version
      register: version_output

    - name: Xác nhận CLI trả dữ liệu
      ansible.builtin.assert:
        that:
          - (version_output.stdout | length) > 0
          - (version_output.stdout[0] | length) > 0
~~~

Mẫu dành cho Cisco IOS/IOS XE với `cisco.ios` và transport đã cấu hình. Nó **không** xác nhận mọi resource module, routing protocol hoặc cấu hình ghi hoạt động; các workload mạng thực tế phải có test đại diện theo vendor và phiên bản OS đang dùng.

### 7.5. Tại sao ba smoke test chưa đủ?

Chúng xác nhận một phần các **đường thực thi quan trọng** nhưng chưa thử:

- `become`/sudo hoặc quyền trên các host thực sự cần privilege escalation.
- Windows authentication dùng certificate/Kerberos/NTLM theo môi trường thực.
- Playbook Linux cần package manager và handler thay đổi service.
- Network resource modules ghi cấu hình, commit/rollback và parser/facts đặc thù.
- Cloud plugins, secret integrations, external API, custom filters/callbacks.
- Workflows và schedules chạy qua AWX/Controller từ execution nodes ở từng site.

Vì vậy phải mở rộng T3/T4 từ **danh sách workload thực tế**, không chọn ba ví dụ mẫu làm dấu xác nhận toàn bộ hệ thống.

## 8. Kiểm tra roles, collections và dependency trước khi thay runtime

### 8.1. Lock collection versions

~~~yaml
# requirements.yml - ví dụ version có chủ đích cho một dự án lab
---
collections:
  - name: ansible.posix
    version: ">=1.5.0,<3.0.0"
  - name: ansible.windows
    version: ">=2.0.0,<4.0.0"
  - name: ansible.netcommon
    version: ">=5.0.0,<9.0.0"
  - name: cisco.ios
    version: ">=6.0.0,<11.0.0"
~~~

Đây là **ví dụ về ràng buộc phạm vi**, không phải một bộ phiên bản đã được xác nhận tương thích với nhau hoặc với release hiện tại. Với EE dùng chung cần **chọn phiên bản cụ thể đã kiểm thử** và lưu danh sách phiên bản/digest thực tế. Ràng buộc dạng khoảng có thể resolve sang release mới giữa hai lần build, nên không được coi là lock tuyệt đối.

Nội dung cần đối chiếu khi nâng:

1. Mức tương thích **ansible-core ↔ collection** theo tài liệu của từng collection.
2. Python version và thư viện phụ thuộc ở phía **controller/EE**; Python trên host Linux cũng cần đáp ứng yêu cầu module.
3. Các tham số module đã bị deprecated/removed, tên plugin và output fields có thay đổi không.
4. Custom role, filters, lookup, connection plugins và callback của tổ chức có dùng API nội bộ không ổn định hay không.
5. Thay đổi return schema có thể khiến `when`, `until` hoặc `assert` đánh giá khác.

### 8.2. Không chỉ dựa vào warning

Không phải mọi thay đổi hành vi đều báo warning, và warning có thể chỉ xuất hiện khi chạy nhánh task đặc thù. Vì vậy:

- Kiểm tra changelog/porting guide phù hợp với **phiên bản thực tế đã chọn**.
- Chạy test với đầu vào và điều kiện tạo ra những nhánh code quan trọng, không chỉ syntax.
- So sánh output từ baseline/candidate ở các trường **có ý nghĩa**, không diff toàn bộ log theo byte (timestamp và thứ tự có thể khác).

## 9. Xây candidate EE mà không làm thay đổi shared EE hiện tại

Mẫu `execution-environment.yml` của **ansible-builder 3** ở mức tối thiểu:

~~~yaml
# execution-environment.yml - minh họa, phải chọn base image được hỗ trợ
---
version: 3
images:
  base_image:
    name: registry.example.invalid/ee/base:<version-or-digest>
dependencies:
  galaxy: requirements.yml
  python: requirements.txt
  system: bindep.txt
~~~

Các file dependency trên là **đầu vào cần có của quy trình build thực**, không phải file đã được tạo trong bài học này. Đường dẫn image base là placeholder. Mẫu chỉ minh họa cách gom dependency; muốn build có tính tái hiện, phải khóa base image/digest, version `ansible-builder`, các collection và package được resolve. Một số tổ chức dùng base image đã có ansible-core, những tổ chức khác cài riêng; xác nhận **phiên bản ansible-core cuối cùng trong image** thay vì suy từ tên tag base.

~~~bash
# Ví dụ build trên runner/lab đã được cấp quyền và có đầy đủ file dependency
ansible-builder build -f execution-environment.yml \
  -t registry.example.invalid/ee/automation-candidate:test
~~~

Sau build:

1. Kiểm tra `ansible --version`, collections và Python dependencies **bên trong image mới**.
2. Quét lỗ hổng, nguồn gốc và chính sách ký/registry theo tiêu chuẩn tổ chức.
3. Push image vào registry thử nghiệm được phép; kiểm tra execution nodes có quyền pull.
4. Ghi **image digest** của candidate làm định danh kiểm thử.
5. **Không push đè tag/digest hiện đang được dùng cho production** và không đổi EE mặc định ở bước này.

**Quan trọng:** thay image không tương đương thay một process đang chạy tại chỗ. Các job mới có thể chạy bằng image khác; job đang chạy, job đã queue và lịch scheduled cần được xác minh hành vi theo platform. Không suy đoán job sẽ tự chuyển sang EE mới ngay lập tức hay tự động rollback.

## 10. So sánh baseline và candidate một cách công bằng

Để kết luận EE mới tương thích, hai lượt chạy phải dùng **cùng automation content và trạng thái test được kiểm soát**.

~~~text
              Git SHA / Inventories / Fixtures
                          |
                  +-------+-------+
                  |               |
                  v               v
             Baseline EE     Candidate EE
                  |               |
           Cùng test matrix / môi trường cho phép
                  |               |
                  v               v
             Kết quả A       Kết quả B
                  |               |
                  +-------+-------+
                          |
              So status / output / thời gian
                          |
                PASS / FAIL / INVESTIGATE
~~~

### 10.1. Những điều phải giữ ổn định

- **Cùng Git commit** của playbook/role/template và cùng định nghĩa test.
- **Cùng inventory và host scope**; tránh so một host Linux với một host Windows.
- **Cùng loại credential và quyền**, không tự đổi tài khoản sudo/Admin giữa hai run.
- **Cùng mục tiêu và dữ liệu kiểm thử**, hoặc reset snapshot trước mỗi lần apply ghi cấu hình.
- **Cùng concurrency, serial, timeout** nếu chúng không phải biến muốn đánh giá.
- **Cùng điểm quan sát** đối với HTTP/API, vì runner khác subnet có thể tạo kết quả khác.

Nếu thay cả image và playbook giữa hai lượt, bạn có thể không xác định được nguyên nhân sai khác. Nếu chỉ kiểm tra idempotent rerun trên host đã được baseline cấu hình xong, candidate có thể trả `ok` mà không thực hiện những nhánh package/service thực sự cần kiểm thử; bổ sung **fresh staging/snapshot reset** hoặc một thay đổi lab có tác động đã kiểm soát.

### 10.2. Bảng kết quả minh họa

| Test case | Baseline EE | Candidate EE | Quyết định |
| --- | --- | --- | --- |
| Linux SSH smoke | PASS | PASS | Tiếp tục |
| Linux template/handler | PASS | PASS | Tiếp tục |
| Windows PSRP smoke | PASS | FAIL: import dependency | **No-go** |
| Cisco IOS read-only | PASS | PASS | Tiếp tục |
| Vault ID staging | PASS | PASS | Tiếp tục |
| Production-like workflow staging | PASS | Chưa chạy | Chưa đủ bằng chứng |

Các giá trị đều là **giả định**. Trong tình huống này, **không cho đổi EE dùng chung** dù đa số test đã PASS: một đường thực thi Windows thất bại và một workflow quan trọng chưa được kiểm chứng.

## 11. Canary phải theo đúng phạm vi thay đổi

Một **canary EE** là gán **candidate EE** cho một tập job/workflow/host **nhỏ nhưng đại diện**, giám sát kết quả, rồi chỉ mở rộng nếu đạt tiêu chí.

Khác với canary ứng dụng chỉ trên một server, EE dùng chung có thể ảnh hưởng **nhiều loại Job Template**. Vì vậy canary cần có hai chiều:

1. **Canary theo job/workload:** chọn Linux, Windows, network, cloud/API và các template có custom dependencies.
2. **Canary theo host/site:** chọn một hoặc vài host, site, subnet/connection method đại diện trước khi rollout nhiều host.

~~~text
Baseline EE (đang phục vụ)
          |
          +--------------------------------+
          |                                |
          v                                v
Candidate EE cho staging jobs       Production jobs vẫn dùng baseline
          |
          v
Staging test matrix + post-check
          |
       PASS?
       /   \
     No     Yes
     |       |
     v       v
   Stop   Candidate cho một số Job Template canary
             |
             v
      Production canary đã duyệt
             |
             v
      So logs, service, metrics
             |
           PASS?
          /    \
        No      Yes
        |        |
        v        v
    Rollback   Mở rộng theo nhóm Template/
    template    Team / Site, không đổi ồ ạt
                   |
                   v
            Đổi shared/default EE
            khi toàn bộ gate đạt
~~~

### 11.1. Chọn canary như thế nào?

| Tiêu chí | Cách chọn |
| --- | --- |
| Đại diện kỹ thuật | Ít nhất một job của mỗi loại connection/plugin/dependency trọng yếu |
| Rủi ro thấp | Bắt đầu từ verify-only hoặc lab/staging |
| Khả năng quan sát | Có logs, metric, trace, post-check và người theo dõi |
| Phục hồi | Có thể trả Job Template về EE cũ và xử lý trạng thái host nếu đã thay đổi |
| Phạm vi | Số template và host giới hạn; không chạm đồng thời toàn bộ cluster |
| Cửa sổ vận hành | Không trùng giờ batch production hoặc lịch quan trọng |
| Quyền phê duyệt | Có owner cho template và người quyết định go/no-go |

**Canary không đạt** nếu chỉ chạy một task `debug` thành công trên localhost. Nó phải bao phủ **đường thực thi và dependency mà shared EE thực sự phục vụ**.

## 12. Quy trình canary trong AWX/Automation Controller

Các bước dưới đây mang tính **khái niệm**, vì vị trí menu, loại EE assignment và API có thể khác theo phiên bản AWX/AAP.

### 12.1. Giai đoạn chuẩn bị

1. **Đăng ký candidate EE** trong môi trường test, trỏ tới image đã push và ghi digest.
2. Xác định những execution node/instance group nào pull được candidate image; kiểm tra registry authentication, CA và policy.
3. Chọn các Job Template staging đại diện, bảo đảm project revision, inventory và credential không thay đổi ngoài mục tiêu test.
4. Sao lưu hoặc xuất **cấu hình assignment EE hiện tại** của các template trong phạm vi theo cơ chế được sản phẩm hỗ trợ.
5. Gắn owner, change ID, danh sách test cases, rollback plan và thời gian quan sát.

### 12.2. Chạy canary staging

1. Chuyển **chỉ các Job Template staging được chọn** sang candidate EE hoặc nhân bản template thử nghiệm nếu phù hợp.
2. Chạy test matrix từ read-only tới apply thật trong staging có snapshot/đường khôi phục.
3. Ghi Job ID, image/EE, Git SHA, inventory, credentials **theo loại** (không ghi secret), status, stdout đã lọc và thời gian.
4. So sánh baseline vs candidate ở cả thành công, warning quan trọng, kết quả module và hậu kiểm.
5. Nếu một gate không đạt, **dừng**, trả assignment về EE baseline theo kế hoạch và điều tra trước khi mở rộng.

### 12.3. Chạy canary production có phê duyệt

Chỉ sau khi staging đạt, chọn một số job/host production ít rủi ro nhưng có ý nghĩa đại diện:

- Ưu tiên read-only verification và các thay đổi có rollback đã kiểm thử.
- Kiểm tra đúng vùng mạng, credential, collection và dependency thực tế của production.
- Giới hạn host bằng inventory/limit đã review và batch/canary phù hợp topology.
- Có người theo dõi metrics, logs, tỷ lệ lỗi, thời gian chạy và kết quả chức năng.
- Không tự động áp dụng candidate cho **mọi template được kế thừa EE chung** khi mới bắt đầu canary.

**Trong nhiều mô hình, có thể gắn EE riêng cho Job Template canary mà không đổi EE mặc định**; xác minh điểm gán và kế thừa của phiên bản Controller/AWX đang dùng. Không gắn image candidate vào một cấu hình mặc định toàn hệ thống nếu mục tiêu mới chỉ là thử một template.

## 13. Gate go/no-go: ngưỡng quyết định trước khi chạy

Một gate tốt gồm điều kiện rõ, ai xác nhận và dữ liệu chứng minh.

| Gate | Điều kiện PASS gợi ý | NO-GO khi |
| --- | --- | --- |
| **G1 – Build provenance** | Candidate digest cố định, nguồn image/scan đạt policy | Không xác minh được image hoặc có rủi ro bảo mật chặn |
| **G2 – Dependency** | Module/collections/lookup thiết yếu resolve được | Thiếu hoặc không tương thích dependency |
| **G3 – Matrix** | Mọi test case bắt buộc PASS theo nền tảng | Một test bắt buộc FAIL hoặc chưa chạy |
| **G4 – Staging apply** | Có thay đổi thật trong lab/staging, post-check đạt | Playbook lỗi hoặc dịch vụ không sẵn sàng |
| **G5 – Vault/RBAC** | Secret hoạt động và không lộ qua log; đúng quyền | Không giải mã được hoặc cấp quyền sai |
| **G6 – Canary production** | Không có sự cố mới vượt ngưỡng; host/job hợp lệ đạt | Lỗi chức năng, auth, dependency hoặc job kéo sai image |
| **G7 – Operational readiness** | EE cũ còn pull được, rollback được tập dượt | Không có đường trả về baseline |

Ví dụ chính sách kiểm thử giả định:

~~~yaml
# Pseudocode tiêu chí nghiệm thu, không phải API schema của AWX/AAP
ee_upgrade_gates:
  required_test_pass_rate: "100% for mandatory cases"
  critical_secrets_exposed: 0
  unexpected_failed_or_unreachable_hosts: 0
  allowed_regression:
    execution_time_percent: 15
  production_canary_requires:
    - approved_change
    - staging_matrix_passed
    - verified_baseline_digest
    - working_rollback_procedure
~~~

Các ngưỡng thời gian/hiệu năng như **15%** ở đây chỉ là ví dụ để minh họa cách đặt chuẩn. Với hệ thống thực, cần thống nhất SLO theo đặc tính workload; có thể dùng median/p95 của các run tương đương và chừa biên dao động. Đừng lấy một lượt chạy nhanh hơn làm lý do bỏ qua lỗi auth/host key hoặc post-check.

## 14. So sánh hiệu năng và kết quả theo chuẩn

Một EE mới có thể chạy đúng nhưng chậm đáng kể do OpenSSH, Python, log callback, new execution engine hoặc network path; ngược lại, một job «nhanh» vì bỏ qua task cũng là lỗi.

Nên ghi các chỉ số:

- **Thời gian chờ queue/EE pull** và thời gian thực thi playbook.
- **Wall-clock time**, các task/role chậm và số host được xử lý.
- **Tỷ lệ job success, failed, unreachable, retry** và timeout.
- **Readiness/post-check**, version/config marker, route/API và log ứng dụng.
- **Số lỗi mới** và resource usage của execution nodes/registry.
- **Số job bị bỏ sót trong workflow/schedule** hoặc bị đổi input khi chuyển EE.

Một bảng benchmark:

| Run | EE digest | Workload | Host count | Wall time | Failed | Post-check |
| --- | --- | --- | ---: | ---: | ---: | --- |
| Baseline 1 | digest A | Linux verify | 20 | 65 s | 0 | PASS |
| Baseline 2 | digest A | Linux verify | 20 | 63 s | 0 | PASS |
| Candidate 1 | digest B | Linux verify | 20 | 68 s | 0 | PASS |
| Candidate 2 | digest B | Linux verify | 20 | 69 s | 0 | PASS |

Các số liệu **giả định**. Kết luận sơ bộ là candidate chậm hơn trong workload này nhưng có thể vẫn trong ngưỡng chấp nhận; cần thêm run và test các workload khác. Không dùng **duration tổng của CI** để so thời gian playbook nếu một bên bị chờ image pull còn bên kia dùng image đã cache mà không tách phase.

## 15. Phòng tránh canary tạo thay đổi ngoài ý muốn

Canary là phép thử thật; nó vẫn có thể tác động hệ thống nếu Job Template dùng credential mạnh và playbook có task ghi cấu hình.

### 15.1. Hạn chế phạm vi theo nhiều lớp

1. Chọn **Job Template/Workflow** đã được review, không cho nhập arbitrary playbook/extra vars.
2. Cố định Git SHA và candidate digest; không dùng branch mutable hoặc image `latest`.
3. Dùng inventory staging và **host limit** đã xác nhận; production canary chỉ dùng host được duyệt.
4. Kiểm tra privileges của credential trên máy đích, không dùng root/domain admin chung khi không cần.
5. Dùng `serial`/`throttle` theo topology; không đồng thời cập nhật hai nút active/standby.
6. Chạy `--check --diff` khi module hỗ trợ để review thay đổi, nhưng vẫn test apply thật trong staging.
7. Lưu baseline/backup/config snapshot và test rollback trước production.

### 15.2. Bảo vệ Vault và log

Nâng EE có thể làm lộ rủi ro ở custom callback, plugin mới hoặc chế độ debug. Vì thế:

- Vault secrets phải được cấp đúng môi trường, đúng Vault ID, không lưu plaintext trong Git.
- Job test không được in token/password/secret vào stdout hay CI artifacts.
- Các task nhạy cảm dùng `no_log: true` và hạn chế debugging, nhưng không coi đây là biện pháp duy nhất.
- Secrets và tài khoản staging không được dùng thay thế cho production nhằm «cho test chạy được».
- Chứng chỉ TLS/CA trong EE phải được kiểm tra qua kết nối HTTPS thật; không tắt `validate_certs` để che lỗi.

## 16. Rollback EE: trả runtime cũ chưa chắc khôi phục host

Rollback của nâng cấp EE gồm **hai lớp**:

| Lớp | Cần phục hồi | Điểm lưu ý |
| --- | --- | --- |
| **Control/Execution plane** | Gán Job Template/EE mặc định về image digest baseline | Cần image còn tồn tại, runner pull được, không đổi thêm dependency |
| **Managed systems** | Phục hồi cấu hình/package/trạng thái đã bị job candidate thay đổi | Đổi EE không tự đảo ngược task đã chạy |

Quy trình khi candidate thất bại:

~~~text
Candidate job FAIL / threshold breach
                |
                v
       Dừng mở rộng canary/rollout
                |
                v
   Xác định job, host, template và image digest
                |
                v
  Trả EE assignment có phạm vi về baseline
                |
                v
   Nếu candidate đã sửa host:
      restore theo runbook có kiểm chứng
                |
                v
     Chạy verify-only với baseline EE
                |
                v
        So service/route/API và incident
                |
                v
     Chỉ tiếp tục sau quyết định mới
~~~

**Không giả định rollback EE thay đổi những job đã bắt đầu**, hoặc việc thay default EE sẽ tác động ngay tới mọi job/worker. Cần hiểu cách Job Template/Runner ghi nhận EE ở thời điểm launch của phiên bản đang dùng; kiểm tra jobs đang queued/running và lịch scheduled trước khi thay.

**Không xóa image baseline ngay sau promotion.** Giữ nó trong registry với quyền pull còn hiệu lực và thời hạn lưu giữ đủ để phục hồi các job quan trọng. Với dữ liệu/DB/secret rotation, khôi phục runtime cũ có thể **không tương thích** với trạng thái mới; cần runbook riêng và đánh giá trước.

## 17. Quy trình nâng EE chung theo từng đợt

Một quy trình đầy đủ:

~~~text
 1. Inventory các job, workflow, site, credential, EE inheritance
 2. Chụp baseline runtime và kết quả job đại diện
 3. Build candidate EE có dependency/version được khóa
 4. Kiểm tra provenance, quyền registry, bảo mật image
 5. Static tests + render/lookup/filter tests
 6. Connectivity smoke tests cho Linux/Windows/Network/API
 7. Staging apply thật + post-check và bài test lỗi có chủ đích
 8. Đánh giá ma trận bắt buộc + hiệu năng + security
 9. Phê duyệt production và chọn Job Template canary
10. Chạy canary, giám sát và giữ EE baseline còn khả dụng
11. Mở rộng theo loại workload/team/site; kiểm tra từng đợt
12. Chỉ sau đó đổi EE được dùng chung/mặc định nếu cần
13. Theo dõi schedules, CI jobs, workflow và hiệu năng sau thay
14. Lưu artifact/evidence và phương án trở lại baseline
~~~

Trong từng đợt phải có chủ sở hữu, người phê duyệt, danh sách job/host, cửa sổ thay đổi, ngưỡng dừng và kênh thông báo. Các job sau đổi EE vẫn cần được monitor cho đến khi phủ hết **chu kỳ lịch chạy quan trọng**, thay vì tuyên bố kết thúc chỉ sau một lần canary xanh.

### 17.1. Mẫu hồ sơ rollout

~~~yaml
# Dữ liệu kế hoạch minh họa; không phải cú pháp role của AWX/AAP
rollout:
  old_image_digest: "<digest-baseline>"
  new_image_digest: "<digest-candidate>"
  waves:
    - stage: staging
      job_groups: [linux, windows, network, api, workflow]
      approval: automation_platform_owner
    - stage: production_canary
      job_groups: [read_only, low_risk_apply]
      approval: change_manager
    - stage: production_expand
      job_groups: [regional_batches, high_risk_after_review]
      approval: service_owners
  stop_conditions:
    - mandatory_test_failure
    - unexpected_host_unreachable
    - credential_or_secret_issue
    - functional_postcheck_failure
~~~

Mẫu là cách viết **kế hoạch có thể review**, không thể được Ansible/AWX tự chạy nếu không triển khai thành workflow, CI/CD jobs, permission và kiểm tra thực tế tương ứng.

## 18. Chẩn đoán khi candidate chỉ lỗi một nhóm job

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Linux thành công, Windows thất bại | Thiếu `ansible.windows`, Python deps PSRP/WinRM, TLS/Kerberos | Plugin docs, EE dependency, Windows credential/transport |
| Windows thành công, Network thất bại | `ansible.netcommon`/`cisco.ios` incompatibility, network CLI/SSH | FQCN, module version, network OS plugin, auth, CLI output |
| Chỉ job cloud/API thất bại | Thiếu SDK, CA/proxy, API schema | Python libs trong EE, delegated tasks, TLS, rate limit |
| Template sai output nhưng task xanh | Thay Jinja2/filter behavior hoặc biến đầu vào | Diff structured output và test fixture |
| Vault fail | Thiếu đúng Vault ID/credential, policy runner | Secret injection path, RBAC, không in password |
| EE kéo image thất bại | Registry auth, tag/digest, CA hoặc egress | Registry/execution node logs, image availability |
| Cùng job chạy được trên laptop nhưng lỗi Controller | EE/credential/DNS/SSH config khác | So runtime, execution node, inventory và secret path |
| `--syntax-check` qua nhưng task lỗi | Thay đổi runtime/module/dependency thực thi | Integration test thật, stack trace có kiểm soát |
| Canary nhanh nhưng production batch chậm | Concurrency, cache, remote API, host scale | Profiling theo host/batch và resource usage |
| Job success nhưng chức năng sai | Missing post-check, dữ liệu/route ứng dụng khác | Readiness/version/traffic/API, rollback nếu cần |
| Schedule fail sau đổi default EE | Template kế thừa EE mới hoặc image không pull được | Inventory schedules/EE assignment, job events |
| Rollback EE rồi host vẫn lỗi | Candidate đã thay đổi file/package/DB | Restore target state, post-check và incident |

Không sửa đồng thời EE, inventory, playbook, credentials và connection plugin chỉ để cho một job «xanh». Hãy tái hiện lỗi với **cùng Git SHA và input**, thay một yếu tố rồi đo lại để xác định nguyên nhân.

## 19. Tình huống thực tế: nâng runtime cho cả Linux, Windows và network

Một tổ chức dùng cùng EE cho 70 Job Template. Thành phần automation quản:

- 150 Linux host qua SSH, một số dùng `become` và custom Jinja2 filters.
- 80 Windows servers qua WinRM/PSRP với module `ansible.windows`.
- 45 switch/router qua `ansible.netcommon` và collection vendor.
- Một số workflow kích hoạt bởi CI/CD, gọi API HTTPS và Vault secrets.

Đội muốn nâng ansible-core và cập nhật các dependency để vá lỗi bảo mật. Nếu đổi EE mặc định ngay, 70 template có thể nhận runtime mới ở những thời điểm khác nhau, khó khoanh vùng nguyên nhân khi lịch chạy đêm bắt đầu thất bại.

Quy trình đúng:

1. **Kiểm kê** template, project, inventory, credential type, dependency và ảnh hưởng theo site.
2. **Chốt baseline** EE digest, kết quả chạy đại diện, quyền pull registry và cách quay về.
3. **Build candidate** riêng, dùng dependency có phiên bản xác định.
4. **Chạy matrix** ở lab/staging: SSH, PSRP/WinRM, network CLI, Vault, custom filters, delegated HTTPS/API, service restart/post-check.
5. **Phát hiện** một test Windows lỗi import library. Vì đây là test bắt buộc, đánh dấu **NO-GO** chứ không bỏ test để đủ phần trăm PASS.
6. **Sửa dependency**, build image candidate digest mới, chạy lại matrix; các kết quả trước của digest cũ không được xem là bằng chứng đủ cho digest mới.
7. **Canary staging rồi production** trên các template/host đại diện theo nhóm, bảo đảm các job còn lại vẫn dùng baseline EE.
8. **Mở rộng từng đợt**, theo dõi lịch chạy, dashboard, kết quả hậu kiểm và tình trạng registry/execution node.
9. **Chỉ đổi EE dùng chung** sau khi mọi gate bắt buộc đạt và người phê duyệt xác nhận.

Điểm quan trọng: thay đổi trong image phải được coi là **một release của runtime automation**, với cùng mức cẩn trọng như thay đổi package/OS trên hệ thống được quản lý.

## 20. Những sai lầm cần tránh

1. **Chỉ chạy một Job Template Linux:** bỏ sót Windows, network, API và custom plugin.
2. **Chỉ xem `ansible --version`:** có thể thiếu collection/SDK hoặc transport không tương thích.
3. **Dùng `--syntax-check` làm kiểm thử đủ:** không chứng minh module chạy, credentials và hậu kiểm thật.
4. **Test EE candidate nhưng code/vars khác baseline:** không thể phân biệt do EE hay do source/config.
5. **Không reset trạng thái staging giữa các run ghi cấu hình:** candidate có thể không đi qua nhánh thay đổi thực.
6. **Sử dụng image tag có thể ghi đè:** không chắc job chạy đúng bytes đã kiểm chứng.
7. **Đổi EE mặc định ngay để «canary»:** nhiều template/schedule bị đổi ngoài phạm vi.
8. **Chỉ canary một host, không canary theo template/dependency:** bỏ sót các loại workload bị ảnh hưởng.
9. **Bỏ qua jobs queued/running và schedules:** có thể tạo trạng thái hỗn hợp khó giải thích.
10. **Tắt kiểm tra TLS, host key hoặc làm lộ secrets để sửa lỗi runtime:** che lỗi bảo mật nghiêm trọng.
11. **Xóa baseline image sau khi candidate chạy xanh:** mất đường rollback.
12. **Tuyên bố rollback hoàn tất khi đổi EE trở lại:** những thay đổi đã gửi tới managed hosts vẫn còn.
13. **Chấp nhận tỷ lệ PASS cao nhưng một test bắt buộc FAIL:** production có thể gặp chính đường lỗi ấy.
14. **Không thử từ đúng execution node:** laptop, lab runner và production EE có thể khác DNS, CA, registry và tuyến mạng.

## 21. Bài tập thực hành

1. **Vẽ đồ thị phụ thuộc:** giả lập một AWX/Controller với 12 Job Template Linux, 4 Windows, 3 network và hai workflow; xác định template nào trỏ trực tiếp hoặc kế thừa shared EE.
2. **Tạo ma trận test:** thiết kế tối thiểu 10 test case có test ID, platform, connection, collection, credential type, expected result và mức bắt buộc.
3. **Đọc version trong EE:** từ một môi trường lab, ghi `ansible --version`, `ansible-galaxy collection list`, Python và dependency versions; giải thích tại sao cần thêm image digest.
4. **So source revision:** thực hiện cùng `--syntax-check` và smoke tests trên baseline/candidate giả định, bảo đảm cùng Git SHA và inventory.
5. **Test Jinja2:** render một template với bộ biến cố định ở hai EE, so kết quả và tìm sự khác biệt do filter/lookup nếu có.
6. **Thử Linux/Windows/network:** trong lab được phép, chạy các playbook smoke ở mục 7 với đúng transport; ghi rõ mỗi test **chưa** chứng minh điều gì.
7. **Tập rollback:** giả lập canary bị lỗi trên một Job Template; mô tả cách trả assignment EE về digest cũ, cách xử lý host đã bị đổi config và cách verify sau rollback.
8. **Thiết kế approval:** viết go/no-go matrix gồm điều kiện thiếu/FAIL, performance regression, secret issue và điều kiện không có baseline image.
9. **Đánh giá lịch chạy:** giả sử Job Template không chạy trong canary nhưng được schedule hằng tháng. Nêu cách đảm bảo workload này vẫn được kiểm thử trước khi đổi EE chung.
10. **Viết báo cáo nâng cấp:** tổng hợp Git SHA, baseline/candidate digest, test IDs, execution nodes, host scope, kết quả, warning, times, approval và link evidence đã che dữ liệu nhạy cảm.

## 22. Câu hỏi tự kiểm tra

**Hỏi:** Tại sao kiểm tra Linux SSH thành công không đủ để nâng EE dùng chung?

**Đáp:** Vì cùng image có thể phục vụ WinRM/PSRP, network_cli, cloud APIs, custom filters, Vault và workflows. Những đường này có dependency/transport riêng và cần test đại diện.

**Hỏi:** Vì sao image tag `latest` hoặc một tag có thể bị push đè không đủ làm định danh release?

**Đáp:** Vì tag có thể trỏ sang image khác theo thời gian. Registry digest giúp xác định chính xác bytes được dùng để kiểm thử và rollback, kết hợp với nguồn và build metadata.

**Hỏi:** Có thể chỉ chạy `ansible-playbook --check --diff` trước khi đổi EE không?

**Đáp:** Không. Check mode không chứng minh hoàn toàn runtime, connection, module execution hay behavior khi apply thật; staging integration/post-check và canary vẫn cần thiết.

**Hỏi:** Canary EE chỉ nên chọn một máy production hay một Job Template?

**Đáp:** Cần xét **cả hai**: tập Job Template đại diện theo connection/dependency và phạm vi host/site giới hạn. Một Linux host không đại diện cho Windows hoặc network jobs.

**Hỏi:** Nếu 11/12 test pass, nhưng test Vault ID production-like fail, có thể tiếp tục không?

**Đáp:** Không nếu test đó thuộc nhóm **bắt buộc**. Cần dừng, tìm nguyên nhân, sửa candidate và thử lại trước khi đổi runtime phục vụ công việc cần bí mật.

**Hỏi:** Đổi template về EE cũ có tự khôi phục cấu hình host sau khi candidate làm lỗi không?

**Đáp:** Không. Nó chỉ đổi runtime cho các lượt job liên quan theo cơ chế nền tảng; hệ thống đích phải được đánh giá và khôi phục riêng nếu đã bị thay đổi.

**Hỏi:** Tại sao cùng code nhưng candidate báo lỗi chỉ trên một execution node?

**Đáp:** Vì registry access, CA/proxy, network/DNS, resource limit, secret injection hoặc image cache có thể khác theo node. Cần so execution environment thực tế tại điểm chạy.

**Hỏi:** Vì sao phải theo dõi schedules sau khi đã đổi shared EE thành công?

**Đáp:** Một số template chỉ chạy theo ngày/tuần/tháng nên có thể chưa nằm trong canary và chưa được kích hoạt ngay sau đổi. Cần có coverage cho các job ấy trước khi chuyển và quan sát các lần chạy quan trọng sau đó.

**Ghi nhớ:** Đổi **Ansible Execution Environment dùng chung** là một thay đổi nền tảng có thể ảnh hưởng đồng thời nhiều job, nền tảng, credentials và workflow. Quy trình an toàn là **ghi dấu baseline → build candidate có digest bất biến → chạy ma trận kiểm thử theo workload → staging apply/post-check → canary theo template và host → mở rộng có gate → đổi EE chung khi đủ bằng chứng**, với bản cũ còn khả dụng và kế hoạch phục hồi cả runtime lẫn hệ thống đích.
