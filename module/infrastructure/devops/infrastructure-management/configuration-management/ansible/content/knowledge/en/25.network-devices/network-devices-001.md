# Phân biệt tự động hóa thiết bị mạng với quản lý máy chủ bằng Ansible

Ansible có thể tự động hóa cả máy chủ Linux/Windows lẫn router, switch và firewall. Tuy nhiên, hai loại đích này có cách quản lý khác nhau. Máy chủ thường cho phép chạy module trên hệ điều hành và thay đổi từng tài nguyên như gói phần mềm, file hay dịch vụ. Thiết bị mạng thường cung cấp **giao diện điều khiển chuyên biệt** như CLI qua SSH, NETCONF hoặc HTTP API; cấu hình của thiết bị có thể gồm nhiều lớp trạng thái như running configuration và startup configuration. Một lệnh mạng sai còn có thể cắt đứt chính đường kết nối mà Ansible đang sử dụng.

Bài học thuộc chương **Thiết bị mạng** của mô-đun `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`. Sau khi nắm inventory, kết nối, playbook, module, Jinja2, roles và collections, bạn cần hiểu các điểm khác biệt để lựa chọn đúng phương thức kết nối, collection, cơ chế xác minh và quy trình thay đổi khi vận hành nhiều thiết bị.

Kết thúc bài, bạn có thể:

- Giải thích khác biệt giữa mô hình thực thi task trên máy chủ và trên thiết bị mạng.
- Nhận biết khi nào dùng `ansible.builtin.ssh`, `ansible.netcommon.network_cli`, `ansible.netcommon.netconf` hoặc `ansible.netcommon.httpapi`.
- Hiểu vai trò của `ansible_network_os`, collection theo nhà cung cấp và module chuyên biệt.
- Phân biệt thu thập trạng thái, cấu hình chạy, cấu hình lưu và khả năng commit/rollback.
- Viết playbook đọc thông tin thiết bị an toàn và thiết kế quy trình đổi cấu hình có kiểm tra trước/sau.

## 1. Cùng là Ansible, nhưng đối tượng điều khiển khác nhau

Giả sử tổ chức có 20 máy ứng dụng, hai máy load balancer và 10 switch. Có thể dùng Ansible cho cả ba nhóm, nhưng cách chọn module rất khác nhau:

| Tiêu chí | Quản lý máy chủ | Tự động hóa thiết bị mạng |
| --- | --- | --- |
| Đích điển hình | Linux, Windows, Unix | Router, switch, firewall, thiết bị mạng ảo |
| Giao diện điều khiển | SSH và module trên máy, WinRM/PSRP với Windows | CLI qua SSH, NETCONF, HTTP API và giao thức nhà sản xuất |
| Nơi thực thi logic module | Nhiều module được chuyển tới và thực thi trên managed host | Phần lớn network module xử lý ở controller, trao đổi với thiết bị qua connection plugin |
| Yêu cầu Python trên đích | Thường cần Python cho nhiều module Linux | Nhiều thiết bị mạng không cài hoặc không cho chạy Python; không giả định có Python |
| Tài nguyên quản lý | Package, user, file, service, process | Interface, VLAN, routing, ACL, BGP, trạng thái cổng, cấu hình thiết bị |
| Cấu hình | File và trạng thái dịch vụ/hệ điều hành | Dòng lệnh, cây cấu hình, running/startup config, candidate datastore tùy nền tảng |
| Khả năng thử trước | `--check`, `--diff` tùy module | Phụ thuộc mạnh vào network module, loại thiết bị và khả năng giao dịch cấu hình |
| Lỗi nguy hiểm | Dịch vụ lỗi, file sai, máy mất truy cập | Mất route/SSH, cắt lưu lượng nhiều máy, thay đổi ACL/port ảnh hưởng cả mạng |

Điểm giống nhau là Ansible vẫn sử dụng inventory, playbook YAML, biến, Jinja2, collections và cơ chế chọn host/task. Khác biệt nằm ở **giao thức điều khiển, ngữ nghĩa tài nguyên và hậu quả của một thay đổi**.

### Sơ đồ thực thi

```mermaid
flowchart LR
    C["Ansible controller"] -->|SSH + Python/module| L["Máy chủ Linux"]
    C -->|WinRM/PSRP + module| W["Máy chủ Windows"]
    C -->|SSH CLI với network_cli| R["Router / Switch CLI"]
    C -->|NETCONF over SSH| N["Thiết bị NETCONF"]
    C -->|HTTPS API với httpapi| H["Thiết bị có API"]
```

Đối với Linux, playbook sau thường phù hợp:

```yaml
- name: Cài gói trên Linux
  hosts: linux_servers
  become: true
  tasks:
    - name: Cài công cụ kiểm tra kết nối
      ansible.builtin.package:
        name: curl
        state: present
```

Nhưng đưa `ansible.builtin.package` lên một switch Cisco IOS thông qua SSH CLI thông thường sẽ không có ý nghĩa: switch không phải máy Linux với package manager mà module có thể điều khiển theo cách trên. Ta cần **network modules** làm việc với API/CLI của hệ điều hành mạng.

## 2. Kết nối: SSH tới shell máy chủ khác SSH tới CLI thiết bị

### 2.1. Kết nối SSH thông thường cho máy chủ

Đối với nhiều máy Linux, Ansible dùng plugin kết nối `ansible.builtin.ssh` hoặc giá trị ngắn `ssh`. Controller mở kết nối SSH tới máy đích, truyền và chạy module phù hợp với hệ điều hành, đọc kết quả, rồi cập nhật trạng thái task.

Ví dụ inventory:

```ini
[linux_servers]
app01 ansible_host=192.0.2.10 ansible_user=automation

[linux_servers:vars]
ansible_connection=ansible.builtin.ssh
```

Máy chủ có thể cần Python tại managed node; một số module như `raw` là ngoại lệ. Với Windows, `ansible.windows.win_*` và các connection plugin thích hợp (WinRM/PSRP) thay cho mô hình SSH + Python truyền thống.

### 2.2. `network_cli`: SSH vào CLI thiết bị

Trên các thiết bị có CLI dạng router/switch, SSH thường mở **phiên dòng lệnh thiết bị** thay vì một shell Unix. Ansible cần xử lý prompt, chế độ cấu hình, phân trang output, privilege level và thông báo phản hồi từ thiết bị.

Plugin `ansible.netcommon.network_cli` cung cấp cơ chế này. Nó thường kết hợp với `ansible_network_os` và module dành riêng cho nền tảng, ví dụ `cisco.ios.ios_command` hoặc `cisco.ios.ios_config`.

```yaml
ansible_connection: ansible.netcommon.network_cli
ansible_network_os: cisco.ios.ios
```

`ansible_network_os` cho Ansible biết hệ điều hành mạng/terminal plugin thích hợp; **không thể tùy ý thay bằng tên họ hệ điều hành Linux** như `RedHat` hay `Debian`. Cần xác định giá trị được collection của thiết bị hỗ trợ.

Với các network connection plugin, việc điều khiển thiết bị thường diễn ra từ controller, và module không cần chạy Python trên router/switch như nhiều module Linux. Controller vẫn phải có phiên bản `ansible-core`, Python và collections tương thích.

### 2.3. `netconf`: mô hình quản lý cấu hình có cấu trúc

NETCONF là giao thức quản lý thiết bị mạng thường chạy qua SSH. Nó sử dụng thao tác và datastore có cấu trúc, thay vì gửi một chuỗi CLI tùy ý. Trên thiết bị và collection hỗ trợ, có thể đọc trạng thái, chỉnh sửa candidate/running datastore, validate hoặc commit.

Ví dụ inventory cho Junos (chỉ áp dụng khi đã bật và cấu hình NETCONF):

```yaml
ansible_connection: ansible.netcommon.netconf
ansible_network_os: junipernetworks.junos.junos
```

Không nên suy ra rằng mọi thiết bị NETCONF đều hỗ trợ **candidate, confirmed commit hoặc rollback giống nhau**. Các capability và quy trình giao dịch cấu hình phụ thuộc vào nền tảng. Ngay cả khi có cùng connection plugin, module và thao tác commit vẫn cần chọn theo collection phù hợp.

### 2.4. `httpapi`: API HTTP(S) của thiết bị

Một số thiết bị cung cấp API quản trị, thường là HTTPS; Ansible có thể dùng `ansible.netcommon.httpapi` và HTTP API plugin của collection tương ứng. Điều này khác với module `ansible.builtin.uri` dùng để gọi một URL bất kỳ: HTTPAPI connection plugin quản lý ngữ nghĩa kết nối và xác thực theo nền tảng mạng.

Các thiết bị có thể yêu cầu bật API, chọn cổng, xác thực chứng chỉ TLS và khai báo biến kết nối riêng. Không tự tắt kiểm tra chứng chỉ ở production để “chạy được nhanh”; việc kiểm soát máy đích và mật khẩu quan trọng đặc biệt với giao diện quản trị mạng.

### Bảng chọn kết nối

| Tình huống | Connection plugin thường dùng | Cách tương tác |
| --- | --- | --- |
| Linux qua SSH | `ansible.builtin.ssh` | Module hệ điều hành, shell |
| Windows qua WinRM | `ansible.builtin.winrm` | Module Windows/PowerShell |
| Cisco IOS CLI qua SSH | `ansible.netcommon.network_cli` | `cisco.ios.*` |
| Junos qua NETCONF | `ansible.netcommon.netconf` | `junipernetworks.junos.*` |
| Thiết bị có HTTP API tương thích | `ansible.netcommon.httpapi` | Module và HTTP API plugin theo nhà cung cấp |

**Lựa chọn kết nối theo thiết bị và collection**, không dựa vào việc “cổng 22 đang mở nên dùng SSH của Linux”. 

## 3. Inventory mạng: thêm thông tin nền tảng và quyền

Inventory của máy chủ thường đủ dùng với `ansible_host`, `ansible_user` và nhóm máy. Với thiết bị mạng, ngoài địa chỉ quản trị, cần biết **connection plugin, network OS, phương thức xác thực và quyền cấu hình**.

Ví dụ inventory YAML cho một switch lab giả định chạy Cisco IOS/IOS XE có CLI tương thích:

**`inventory.yml`**

```yaml
---
all:
  children:
    ios_switches:
      hosts:
        sw-lab-01:
          ansible_host: 192.0.2.40
        sw-lab-02:
          ansible_host: 192.0.2.41
      vars:
        ansible_connection: ansible.netcommon.network_cli
        ansible_network_os: cisco.ios.ios
        ansible_user: net_automation
```

Hai địa chỉ IP thuộc dải dành cho tài liệu. Chỉ thay bằng địa chỉ thiết bị bạn quản lý hợp pháp và đã được cấp quyền; ví dụ không có thiết bị mạng thật để kết nối.

Các biến có vai trò khác nhau:

- `ansible_host`: địa chỉ hoặc tên DNS của giao diện quản trị.
- `ansible_user`: danh tính đăng nhập đã được cấp quyền.
- `ansible_connection`: chọn cơ chế kết nối tới thiết bị.
- `ansible_network_os`: chọn xử lý CLI/OS theo collection.
- `ansible_password`, `ansible_become_password`: các bí mật kết nối/nâng quyền nếu cơ chế thiết bị yêu cầu.
- `ansible_become` và `ansible_become_method`: có thể dùng khi cần vào chế độ privileged, ví dụ `enable` trên IOS; không phải thiết bị nào cũng có khái niệm `sudo` như Linux.

Đừng đưa mật khẩu thật vào inventory plaintext hoặc Git. Có thể sử dụng Ansible Vault để mã hóa biến, hoặc secret manager của nền tảng tự động hóa. Vault bảo vệ secret **khi lưu trữ**, còn log, quá trình giải mã, kênh mạng và quyền trên thiết bị vẫn cần được kiểm soát.

### Phân tách inventory và quyền theo môi trường

Các thiết bị tại lab, staging và production nên có inventory, danh tính quản trị và bí mật riêng. `--limit` chỉ giúp **chọn host**, không phải cơ chế phân quyền: một người có quyền đăng nhập vào thiết bị production vẫn có thể gây thay đổi nếu dùng sai inventory. Hãy áp dụng RBAC, AAA, TACACS+/RADIUS hoặc cơ chế quyền của thiết bị/nhà cung cấp theo mô hình đang triển khai.

## 4. Module mạng và collections: đọc trạng thái khác sửa cấu hình

Ansible có hai nhóm hoạt động:

1. **Operational/read-only**: xem version, trạng thái interface, bảng định tuyến, thông tin phần cứng và health của thiết bị.
2. **Configuration/change**: tạo VLAN, cấu hình interface, cập nhật ACL, thay đổi route hoặc lưu cấu hình.

Trên máy chủ, có thể dùng `ansible.builtin.service` hoặc `ansible.builtin.template` cho nhiều distro. Với thiết bị mạng, module **đặc thù nền tảng** quan trọng hơn vì các câu lệnh, dữ liệu và phương thức commit khác nhau.

| Công việc | Máy chủ Linux | Ví dụ thiết bị Cisco IOS |
| --- | --- | --- |
| Đọc thông tin hệ thống | `ansible.builtin.setup` | `cisco.ios.ios_facts` |
| Chạy lệnh quan sát | `ansible.builtin.command` | `cisco.ios.ios_command` |
| Sửa cấu hình hệ thống | `ansible.builtin.template` hoặc module resource | `cisco.ios.ios_config` hoặc network resource module |
| Quản lý interface | File/module mạng của OS | `cisco.ios.ios_interfaces` |
| Quản lý VLAN | Phụ thuộc OS/phần mềm | `cisco.ios.ios_vlans` |
| Lưu cấu hình qua reboot | Cơ chế config/service của OS | Quy trình save running → startup của thiết bị, nếu có |

Module như `cisco.ios.ios_interfaces` được cung cấp bởi **collection `cisco.ios`**. Trên controller, cần cài các collection phù hợp:

```bash
ansible-galaxy collection install ansible.netcommon cisco.ios
```

Khi vận hành thật, nên quản lý versions trong `collections/requirements.yml`, rồi cài chính xác phiên bản đã kiểm thử trong CI. Phần lớn module mạng bên ngoài `ansible.builtin`, vì vậy câu lệnh `ansible-galaxy collection install` là bước chuẩn bị quan trọng.

### Thu thập facts trên thiết bị mạng

Playbook Linux thường đặt `gather_facts: true`; Ansible chạy `setup` để lấy facts hệ điều hành. Với thiết bị mạng, không nên giả định module thu thập facts của Linux hoạt động. Mẫu phổ biến là `gather_facts: false` và gọi module facts chuyên biệt:

```yaml
- name: Lấy facts của IOS
  hosts: ios_switches
  gather_facts: false
  tasks:
    - name: Thu thập facts thiết bị
      cisco.ios.ios_facts:
        gather_subset:
          - min

    - name: Hiển thị tên thiết bị theo inventory
      ansible.builtin.debug:
        var: inventory_hostname
```

Việc thực sự hỗ trợ subset và trường facts nào còn phụ thuộc phiên bản collection và nền tảng. Các giá trị dạng CLI như bảng route, interface counters hay inventory chi tiết có thể cần module `ios_command` hoặc resource facts chuyên dụng.

## 5. Ví dụ an toàn trước tiên: chỉ đọc thông tin switch

Trước khi triển khai tự động hóa cấu hình, hãy xác nhận controller kết nối được, quyền đủ để đọc, và output được xử lý đúng. Bài lab sau **không thay đổi cấu hình thiết bị**.

Tạo cấu trúc:

```text
network-lab/
├── inventory.yml
├── vault.yml        # Tệp đã mã hóa bằng Ansible Vault
└── show.yml
```

Sử dụng `inventory.yml` ở mục 3, thay host bằng switch lab thực. Tạo `vault.yml` qua editor do Vault quản lý:

```bash
ansible-vault create --vault-id netlab@prompt vault.yml
```

Nhập nội dung **bí mật của tài khoản lab** vào editor; đây là cấu trúc minh họa trước khi mã hóa:

```yaml
ansible_password: "REPLACE_WITH_LAB_PASSWORD"
```

Khi lưu, tệp được mã hóa. Không commit plaintext, không dùng mật khẩu production để thực hành. Nếu bạn chỉ dùng SSH key phù hợp với thiết bị, có thể không cần `ansible_password`.

**`show.yml`**

```yaml
---
- name: Khám phá trạng thái switch IOS ở chế độ đọc
  hosts: ios_switches
  gather_facts: false
  vars_files:
    - vault.yml

  tasks:
    - name: Đọc phiên bản và trạng thái interface
      cisco.ios.ios_command:
        commands:
          - show version
          - show interfaces status
      register: ios_show
      changed_when: false

    - name: In thông tin phiên bản từ lệnh đầu
      ansible.builtin.debug:
        var: ios_show.stdout[0]
```

Trước khi chạy, kiểm tra phạm vi và cú pháp:

```bash
ansible-playbook -i inventory.yml show.yml --vault-id netlab@prompt --syntax-check
ansible-playbook -i inventory.yml show.yml --vault-id netlab@prompt --list-hosts
ansible-playbook -i inventory.yml show.yml --vault-id netlab@prompt --limit sw-lab-01
```

Kết quả trả về phụ thuộc phiên bản IOS/IOS XE và quyền của user. Nếu `show interfaces status` không có trên thiết bị hoặc hệ điều hành mạng đang dùng, cần thay bằng lệnh đọc tương đương của nền tảng ấy, không cố áp dụng một câu lệnh Cisco cho Junos hoặc firewall hãng khác.

**Giới hạn của ví dụ:** `changed_when: false` đánh dấu task hiển thị là không thay đổi trong báo cáo Ansible. Nó không biến một lệnh cấu hình thành thao tác an toàn. Vì vậy chỉ dùng những lệnh quan sát thật sự không thay đổi trạng thái, với quyền tài khoản chỉ đọc khi có thể. Output của `show` có thể chứa thông tin topology hoặc metadata nhạy cảm; kiểm soát log và người xem.

## 6. Thay đổi cấu hình: khác biệt lớn nhất là vòng đời cấu hình

### 6.1. Running configuration và startup configuration

Trên nhiều thiết bị có CLI cấu hình, ví dụ Cisco IOS, tồn tại khái niệm:

- **Running configuration:** cấu hình đang có hiệu lực trong thiết bị.
- **Startup configuration:** cấu hình đã lưu để nạp lại khi khởi động.

Nếu chỉ thay đổi running config, thiết bị có thể hoạt động đúng ngay sau playbook nhưng **mất thay đổi sau reboot** nếu chưa lưu theo cơ chế của nền tảng. Đây là khác biệt đáng chú ý so với việc ghi file cấu hình bền vững của máy chủ Linux.

Không phải mọi OS mạng đều dùng mô hình running/startup giống IOS. Một số nền tảng có **candidate configuration**, cơ chế **commit**, **confirmed commit**, cấu hình transactional hoặc tự lưu theo API. Người viết playbook phải xác định vòng đời cấu hình của **thiết bị đích**, không dựa vào cách hoạt động của một hãng để áp dụng cho tất cả.

```mermaid
flowchart LR
    A["Đề xuất thay đổi"] --> B["Kiểm tra cú pháp, diff, phạm vi"]
    B --> C["Áp dụng lên running/candidate"]
    C --> D["Xác minh trạng thái và đường quản trị"]
    D --> E["Commit/save khi nền tảng yêu cầu"]
    E --> F["Kiểm tra sau thay đổi + lưu bằng chứng"]
```

Đối với cơ chế có candidate và commit, thứ tự thực tế có thể là **edit candidate → validate → commit → verify**, cùng lựa chọn rollback/confirmed commit nếu thiết bị hỗ trợ. Sơ đồ minh họa một tư duy chung, không phải thứ tự API cố định cho mọi thiết bị.

### 6.2. Ví dụ cấu hình interface description trên IOS

Sau khi đã thử playbook đọc-only và xác nhận đúng giao diện, có thể sử dụng module cấu hình IOS. Ví dụ thay đổi nhỏ dưới đây chỉ nên chạy trên **switch lab** mà bạn được phép điều khiển:

```yaml
---
- name: Thay đổi mô tả một interface trên switch lab
  hosts: ios_switches
  gather_facts: false
  serial: 1
  become: true
  become_method: enable
  vars_files:
    - vault.yml

  tasks:
    - name: Gắn mô tả cho interface đã kiểm tra trước
      cisco.ios.ios_config:
        parents: "interface GigabitEthernet1/0/24"
        lines:
          - "description Managed-by-Ansible-lab"
        backup: true
      register: ios_change

    - name: Báo trạng thái task cấu hình
      ansible.builtin.debug:
        msg: "changed={{ ios_change.changed }}"
```

`parents` xác định ngữ cảnh interface; `lines` mô tả dòng cấu hình mong muốn. Module `ios_config` cố gắng so sánh cấu hình liên quan và chỉ áp dụng dòng cần thiết theo hành vi module/thiết bị. `backup: true` yêu cầu lưu một bản sao cấu hình theo cơ chế module; bản sao này có thể chứa **thông tin nhạy cảm** và cần được bảo vệ như dữ liệu cấu hình thật.

Tên interface là ví dụ; trên thiết bị thực, giao diện `GigabitEthernet1/0/24` có thể không tồn tại, có tên khác, hoặc đang là đường uplink/management quan trọng. Không tự thay interface chỉ vì tên trùng với ví dụ.

Trong mẫu chỉ thay running config; **không mặc định lưu startup config**. Nếu chính sách yêu cầu lưu cấu hình bền vững, thực hiện thao tác save phù hợp sau khi kiểm tra trạng thái và theo quy trình của IOS/collection. Việc lưu bền vững có thể biến một thay đổi lỗi thành trạng thái duy trì qua reboot, nên cần được phê duyệt phù hợp.

Với IOS, tài khoản có thể cần vào privileged EXEC mode qua `become_method: enable`. Trên router/switch hãng khác, nâng quyền có thể dùng cơ chế hoàn toàn khác hoặc không áp dụng. Nếu có `ansible_become_password`, quản lý nó bằng Vault hoặc secret manager; không viết trực tiếp vào YAML công khai.

### 6.3. Resource module và idempotency

Network resource modules hướng tới mô tả **trạng thái mong muốn** của một tài nguyên như interface, VLAN hoặc ACL thay vì gửi một chuỗi CLI tùy ý. Một số module hỗ trợ các trạng thái như `merged`, `replaced`, `overridden`, `deleted`, `gathered`, `rendered`, `parsed` (tập trạng thái chính xác khác nhau theo module).

Ví dụ, với `cisco.ios.ios_interfaces`, cách tiếp cận thường là quản lý thông số interface dưới dạng dữ liệu YAML có cấu trúc. Lợi ích là có thể phân tích diff và tái chạy theo hướng nhất quán hơn so với ghép chuỗi command thủ công.

Tuy nhiên, `overridden` có thể ảnh hưởng nhiều cấu hình hơn dự kiến, còn `deleted` có thể xóa phần tài nguyên đang tồn tại. Cần đọc **ngữ nghĩa từng state trong tài liệu module cụ thể**, hiểu phạm vi tài nguyên đang được quản lý và kiểm tra trên lab trước khi dùng.

**Idempotency không phải cam kết của mọi lệnh CLI.** Một lệnh quan sát thường có `changed: false`, trong khi một lệnh cấu hình tùy ý có thể gây thay đổi mỗi lần chạy hoặc phụ thuộc cách firmware chuẩn hóa cấu hình. Chỉ dựa vào `changed` trong output cũng chưa đủ; cần kiểm tra trạng thái thực tế và lưu lại diff khi phù hợp.

## 7. Check mode, diff, backup và rollback trên thiết bị mạng

Trên Linux, chúng ta thường dùng `--check --diff` để quan sát thay đổi dự kiến trước khi ghi file. Với thiết bị mạng, khả năng mô phỏng phụ thuộc vào module và giao thức; một số task có thể bỏ qua hoặc không tạo ra dự báo chính xác.

| Công cụ hoặc kỹ thuật | Cung cấp điều gì? | Giới hạn cần nhớ |
| --- | --- | --- |
| `--syntax-check` | Kiểm tra cấu trúc playbook | Không xác nhận lệnh CLI phù hợp với thiết bị thực. |
| `--list-hosts` / `--limit` | Xem/chọn thiết bị mục tiêu | Không xác nhận topology hay an toàn của thay đổi. |
| `--check` | Thử dự báo thay đổi ở module hỗ trợ | Không mọi network module đều mô phỏng trọn vẹn. |
| `--diff` | Hiển thị một số khác biệt cấu hình | Có thể làm lộ secret và chỉ có giá trị nếu module hỗ trợ. |
| `backup: true` của module thích hợp | Lưu trạng thái cấu hình làm đầu vào điều tra/phục hồi | Cần bảo vệ bản sao; không đồng nghĩa rollback tự động. |
| Commit confirmed/rollback của nền tảng | Có thể hạn chế hoặc đảo ngược thay đổi theo cơ chế thiết bị | Không phải mọi thiết bị đều hỗ trợ, cấu hình và thời hạn khác nhau. |
| Xác minh sau triển khai | Đo trạng thái interface, route, adjacency, reachability | Cần kết quả từ nhiều góc nhìn để phát hiện lỗi lan truyền. |

Ví dụ chuẩn bị một change set:

```bash
# Xác nhận nhóm và phạm vi
ansible-playbook -i inventory.yml change.yml --vault-id netlab@prompt --list-hosts

# Phân tích cú pháp
ansible-playbook -i inventory.yml change.yml --vault-id netlab@prompt --syntax-check

# Chỉ dùng check mode nếu module tương ứng hỗ trợ
ansible-playbook -i inventory.yml change.yml --vault-id netlab@prompt \
  --limit sw-lab-01 --check --diff
```

Vì module mạng có khác biệt theo phiên bản và thiết bị, luôn kiểm tra tài liệu module trước khi tin kết quả check mode. Bản backup từ thiết bị mạng có thể chứa SNMP communities, khóa hoặc mật khẩu được biểu diễn ở mức độ bảo vệ khác nhau; phải bảo vệ đầu ra như secret.

### Rollback cần được thiết kế trước khi triển khai

Thay đổi VLAN hoặc ACL có thể làm mất quyền quản trị thiết bị qua chính đường đang dùng. Khi SSH bị cắt, playbook **không thể tự tin thực hiện `rescue` để quay lại**, vì lệnh đảo ngược cũng cần một đường điều khiển còn hoạt động.

Trước thay đổi có rủi ro:

- Có đường **out-of-band** (console server hoặc management network) để truy cập khi mất SSH.
- Có bản backup cấu hình và runbook khôi phục đã được kiểm tra.
- Nếu nền tảng hỗ trợ commit confirmed hoặc cơ chế tự phục hồi theo thời gian, hãy cân nhắc sử dụng phù hợp.
- Biết thay đổi nào ảnh hưởng đến route, management ACL, trunk/uplink và các dịch vụ quản trị.
- Có maintenance window, người chịu trách nhiệm và cơ chế xác minh mạng từ bên ngoài thiết bị.

Không nên dựa vào `block`/`rescue` của Ansible như một cơ chế rollback hạ tầng mạng được bảo đảm.

## 8. Hậu quả và phạm vi tác động: thiết bị mạng khác máy chủ

Một thay đổi sai trên máy ứng dụng có thể làm hỏng ứng dụng chạy tại máy đó. Một thay đổi sai trên core switch, router hoặc firewall có thể **cắt đường đi của nhiều máy**, làm mất DNS, route hoặc kết nối đến controller, monitoring và hệ thống khôi phục.

Các nhóm thay đổi cần được đánh giá đặc biệt:

| Thay đổi | Rủi ro thường gặp | Kiểm tra cần ưu tiên |
| --- | --- | --- |
| `shutdown` interface | Gián đoạn link, port-channel, uplink | Topology, vai trò interface, đường dự phòng |
| Đổi VLAN/trunk | Máy bị đưa sang miền mạng khác hoặc mất kết nối | Access/trunk mode, allowed VLAN, STP |
| Sửa route/BGP | Blackhole, route leak, mất đường quản trị | Bảng route, peer state, reachability nhiều hướng |
| Sửa ACL/firewall | Chặn dịch vụ hoặc chính Ansible | Rule order, source/destination, test luồng thật |
| Thay SSH/AAA | Mất quyền quản trị, khóa tài khoản automation | Đường console, danh tính dự phòng, login test |
| Lưu cấu hình sai | Lỗi duy trì sau reboot | Phê duyệt và xác minh trước save/commit |

### `serial: 1` không đồng nghĩa an toàn tuyệt đối

Với playbook mạng, `serial: 1` giúp cập nhật từng thiết bị theo đợt, nhưng chưa biết các thiết bị có cùng vai trò trong topology không. Nếu có hai router dự phòng, cần xác định **router nào đang active**, liệu router còn lại đã khỏe và đủ tải, và liệu BGP/VRRP/HSRP có hoạt động đúng hay không.

Khi cần thay đổi cả hai, đôi khi phải áp dụng theo vai trò **standby trước, active sau** thay vì theo thứ tự alphabet của inventory. Inventory nhóm thiết bị theo vị trí và vai trò mạng giúp xây dựng chiến lược này nhưng không thay thế trạng thái thực tế đo từ thiết bị.

### Controller mất kết nối không nói lên kết quả thực thi

Nếu Ansible báo timeout ngay sau một thay đổi ACL, có thể xảy ra ít nhất ba khả năng: lệnh chưa được áp dụng; đã áp dụng nhưng ngắt đường điều khiển; hoặc thiết bị vẫn chạy nhưng kết nối SSH không còn phản hồi đúng. Không lặp lại lệnh mù quáng. Hãy xác minh qua đường quản trị độc lập trước khi tiếp tục.

## 9. Tư duy thiết kế playbook cho thiết bị mạng

Một quy trình thực tế nên chia thành các pha:

```mermaid
flowchart TD
    A["Xác định change + phạm vi thiết bị"] --> B["Đọc trạng thái, topology, backup"]
    B --> C["Kiểm tra điều kiện tiên quyết và đường khôi phục"]
    C --> D{"An toàn để tiếp tục?"}
    D -->|Không| X["Dừng và xử lý điều kiện thiếu"]
    D -->|Có| E["Áp dụng trên lab/canary"]
    E --> F["Xác minh interface, route, reachability"]
    F --> G{"Đạt tiêu chí?"}
    G -->|Không| R["Rollback/khôi phục theo cơ chế nền tảng"]
    G -->|Có| H["Triển khai theo nhóm/đợt phù hợp topology"]
    H --> I["Xác minh nhiều chiều và lưu cấu hình nếu cần"]
```

### 9.1. Giai đoạn đọc trước thay đổi

Nên xác nhận version OS, model, interface đang UP, neighbor, trạng thái route, độ trễ và trạng thái HA phù hợp. Dùng module facts hoặc command chỉ đọc của nhà sản xuất. Backup có timestamp và change ID, lưu tại nơi an toàn.

### 9.2. Giai đoạn thiết kế thay đổi

Tránh dùng các chuỗi lệnh thô nếu có resource module được hỗ trợ cho tác vụ cụ thể. Dùng biến có tên rõ ràng trong inventory/role, ví dụ:

```yaml
network_uplink_description: "Uplink-to-dist01"
```

Jinja2 có thể tạo cấu hình từ dữ liệu nhưng **render được không đồng nghĩa hợp lệ**; cần kiểm tra format đầu ra, khả năng tương thích firmware, dòng lệnh và thứ tự cấu hình.

### 9.3. Giai đoạn xác minh

Sau thay đổi, kiểm tra:

1. Thiết bị còn có thể truy cập qua management path.
2. Trạng thái tài nguyên vừa thay đổi đúng như mong đợi.
3. Đường dữ liệu thực còn hoạt động: ping/traceroute hoặc test luồng ứng dụng phù hợp.
4. Peer, route, VLAN/trunk, failover và các chỉ số vận hành không suy giảm bất thường.
5. Cấu hình được lưu bền vững khi nền tảng đòi hỏi và đã có phê duyệt.

Với thay đổi ảnh hưởng người dùng, “playbook kết thúc xanh” chưa đủ. Cần theo dõi **tác động mạng thực** bằng công cụ đo từ bên ngoài và chỉ tiếp tục batch kế tiếp khi đạt các tiêu chí đã định.

## 10. Lỗi thường gặp khi chuyển từ server automation sang network automation

| Cách làm dễ nhầm | Vấn đề | Cách làm phù hợp |
| --- | --- | --- |
| Dùng `ansible.builtin.shell` để gửi lệnh switch | Thiết bị không có shell Linux hoặc không hỗ trợ cách gọi module đó | Dùng `network_cli`/`netconf`/`httpapi` và network module đúng nền tảng |
| Quên `ansible_network_os` | Ansible không biết driver/terminal behavior cần dùng | Khai báo giá trị từ collection tương thích |
| Mở SSH được nên tưởng `setup` sẽ chạy | Network OS không có Python/module runtime như Linux | Đặt `gather_facts: false`, dùng module network facts |
| Dùng một playbook CLI giống nhau cho mọi hãng | Cú pháp và cấu trúc cấu hình khác nhau | Tách module, dữ liệu và logic theo OS/collection |
| Chỉ kiểm tra dòng lệnh đã gửi | Thiết bị có thể không áp dụng hoặc tự chuẩn hóa cấu hình | Xác minh running state và dữ liệu operational |
| Chạy `--check` rồi coi như đã an toàn | Module mạng có thể hỗ trợ check mode không đầy đủ | Kiểm tra module/version và test trên lab/canary |
| Quên save running config | Sau reboot thay đổi có thể mất trên một số nền tảng | Xác minh và lưu khi quy trình yêu cầu |
| Tin `rescue` sẽ cứu khi sửa management ACL | Controller có thể đã mất đường điều khiển | Chuẩn bị console/OOB và cơ chế rollback nền tảng |
| `serial: 1` rồi chọn ngẫu nhiên hai router dự phòng | Không tính active/standby và topology | Kiểm tra HA và thứ tự triển khai theo vai trò |
| In `show running-config` vào log công khai | Có thể tiết lộ cấu hình, khóa và thông tin mạng | Phân quyền log, dùng `no_log` khi phù hợp và bảo vệ backup |

## 11. Bài tập tự kiểm tra

**Tình huống 1.** Một switch Cisco IOS SSH được từ controller nhưng `ansible.builtin.package` không hoạt động. Vì sao?

> **Đáp án:** Kết nối SSH tới thiết bị mạng đưa ta vào CLI hệ điều hành mạng, không phải một máy Linux có package manager/Python để chạy module đó. Cần network connection plugin và module dành cho IOS.

**Tình huống 2.** Vì sao `gather_facts: false` thường xuất hiện trong playbook mạng?

> **Đáp án:** Để tránh giả định bước thu thập facts mặc định của máy chủ phù hợp với thiết bị mạng. Ta gọi module chuyên biệt như `cisco.ios.ios_facts` khi cần.

**Tình huống 3.** Bạn đổi mô tả interface trong running config, kiểm tra thấy đúng nhưng sau reboot nó biến mất. Nguyên nhân có thể là gì?

> **Đáp án:** Trên nền tảng có running/startup configuration, thay đổi chưa được lưu bền vững sang startup config. Cần kiểm tra cơ chế save phù hợp và chỉ lưu sau xác minh.

**Tình huống 4.** Vì sao `serial: 1` không đủ để đổi cấu hình trên cặp router active/standby?

> **Đáp án:** Vì Ansible chỉ biết số host trong batch, không biết topology, router active hay khả năng failover. Cần trạng thái HA, kiểm tra capacity/route và chọn thứ tự triển khai phù hợp.

**Tình huống 5.** Playbook sửa management ACL rồi SSH bị ngắt. Có nên tin rằng `rescue` sẽ tự đảo ngược cấu hình không?

> **Đáp án:** Không. Nếu đã mất kết nối, Ansible có thể không gửi được lệnh rollback. Phải có out-of-band access hoặc cơ chế rollback/confirmed commit được thiết bị hỗ trợ.

**Tình huống 6.** Phân biệt `network_cli` với `netconf`.

> **Đáp án:** `network_cli` tương tác qua CLI thiết bị và xử lý prompt/chế độ lệnh; `netconf` giao tiếp bằng RPC và dữ liệu cấu hình có cấu trúc. Khả năng datastore, validate và commit phụ thuộc thiết bị hỗ trợ NETCONF.

**Tình huống 7.** Vì sao đọc `show version` trên switch lab thường là điểm bắt đầu tốt trước thay đổi VLAN?

> **Đáp án:** Nó kiểm tra rằng inventory, account, network plugin và collection phù hợp với thiết bị, đồng thời cung cấp thông tin phiên bản để chọn module/cú pháp. Nhưng phải bổ sung backup, trạng thái VLAN/uplink và kiểm tra topology trước khi đổi thật.

## 12. Ghi nhớ

- **Máy chủ và thiết bị mạng có cùng nền tảng điều phối Ansible, nhưng không có cùng mô hình thực thi.** Trên máy chủ ta thường chạy module trên OS; trên thiết bị mạng ta trao đổi qua CLI/NETCONF/API với module tương ứng.
- **Connection plugin và `ansible_network_os` là phần quan trọng của inventory thiết bị mạng.** Chọn sai có thể làm Ansible không hiểu prompt, lệnh hoặc giao thức.
- **Cấu hình mạng có vòng đời riêng.** Phân biệt running/startup, candidate/commit và tính bền vững sau reboot theo từng nền tảng.
- **Tự động hóa mạng đòi hỏi xác minh topology và đường khôi phục.** `serial`, `--check` và `rescue` đều hữu ích nhưng không thay thế kiểm tra tác động thực.
- **Làm từ thao tác đọc trước.** Xác minh kết nối và facts, thử trên lab/canary, sau đó mới tự động hóa thay đổi có kiểm soát trên nhiều thiết bị.

Tài liệu tham khảo: [Ansible — Network automation](https://docs.ansible.com/ansible/latest/network/index.html), [Ansible — Network getting started](https://docs.ansible.com/ansible/latest/network/getting_started/index.html), [Ansible — Network platform options](https://docs.ansible.com/ansible/latest/network/user_guide/platform_index.html), [Ansible — Cisco IOS collection](https://docs.ansible.com/ansible/latest/collections/cisco/ios/index.html), [Ansible — Network resource modules](https://docs.ansible.com/ansible/latest/network/user_guide/network_resource_modules.html).
