# Kiểm tra diff, phạm vi thay đổi và nguy cơ mất kết nối quản trị khi tự động hóa thiết bị mạng bằng Ansible

Khi Ansible thay đổi cấu hình máy chủ, một lỗi thường khiến một dịch vụ hoạt động sai. Với **router, switch hoặc firewall**, một lệnh cấu hình còn có thể làm **mất chính đường kết nối mà Ansible đang dùng để quản trị thiết bị**: đổi địa chỉ management IP, shutdown interface uplink, xóa route về control node, thay ACL trên VTY hoặc thay cơ chế AAA. Khi SSH/NETCONF/HTTP API bị cắt, Ansible có thể không còn khả năng thực hiện lệnh khôi phục qua cùng phiên quản trị đó.

Do vậy, trước khi áp dụng cấu hình, người vận hành cần trả lời ba câu hỏi: **thực tế sẽ thay đổi dòng hoặc resource nào; phạm vi tác động tới đâu; nếu mất kết nối quản trị thì còn đường khôi phục nào?** Các bước `--check`, `--diff` và backup rất hữu ích, nhưng chỉ là một phần của quá trình đánh giá.

Bài học thuộc chương **Thiết bị mạng** của module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`. Đây là bước vận dụng inventory, kết nối, playbook, module, biến Jinja2, roles, collections và Vault để tự động hóa cấu hình hạ tầng trên nhiều thiết bị **nhất quán, có đánh giá tác động, kiểm tra trước khi chạy và có kế hoạch phục hồi**.

> **Phạm vi ví dụ:** Bài sử dụng Cisco IOS/IOS XE và collection `cisco.ios` để minh họa. Tên interface, câu lệnh, cơ chế commit/rollback và hỗ trợ check/diff khác nhau theo hệ điều hành mạng, model thiết bị và phiên bản collection. Chỉ thử lệnh ghi cấu hình trên lab hoặc hệ thống đã được cấp quyền.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **running configuration**, **startup configuration**, **intended configuration** và **candidate commands**.
- Dùng `ansible-playbook --check --diff` đúng kỳ vọng, hiểu vì sao kết quả mô phỏng có giới hạn.
- Tận dụng các trạng thái `gathered`, `rendered`, `parsed` của network resource modules để xem cấu hình mà chưa thay đổi thiết bị.
- So sánh `merged`, `replaced`, `overridden` và `deleted` về phạm vi ảnh hưởng; nhận biết khi nào dùng `ios_config` cho từng block cấu hình.
- Đánh giá **blast radius** ở cấp câu lệnh, interface, VLAN, VRF, thiết bị và cả cụm mạng.
- Dùng assertion để chặn thay đổi nhầm cổng quản trị, xác minh kết nối trước/sau và thử thay đổi từng thiết bị.
- Tổ chức backup, kế hoạch rollback, truy cập out-of-band (OOB) và thời điểm lưu cấu hình xuống startup.
- Rà soát nguy cơ lộ secret khi xuất diff, running-config, log hoặc backup.

## 2. Phân biệt các trạng thái cấu hình

| Thuật ngữ | Ý nghĩa | Câu hỏi cần trả lời |
|---|---|---|
| **Running configuration** | Trạng thái cấu hình đang có hiệu lực trên thiết bị | Thiết bị đang chạy thế nào **ngay lúc này**? |
| **Startup configuration** | Cấu hình sẽ được tải khi thiết bị khởi động (tùy nền tảng) | Sau reboot, cấu hình nào có thể được áp dụng? |
| **Intended configuration** | Trạng thái mong muốn được mô tả trong Git, inventory, template hoặc policy | Đội vận hành **muốn** cấu hình là gì? |
| **Candidate configuration** | Thay đổi được đề xuất nhưng chưa được commit/áp dụng, nếu nền tảng hỗ trợ | Đề xuất thay đổi có gì so với trạng thái hiện tại? |
| **Rendered commands** | Các câu lệnh CLI được tạo từ dữ liệu cấu hình có cấu trúc | Module dự định sinh ra những lệnh nào? |
| **Diff** | Phần khác biệt giữa hai ảnh chụp/trạng thái cấu hình | Khác biệt nằm ở scope nào? |

Một diff chỉ có ý nghĩa khi biết rõ **đang so sánh hai trạng thái nào**.

~~~text
Intended (Git) ---- so sánh với ----> Running (thiết bị)
                                           |
                                           | chưa lưu?
                                           v
                                        Startup
                                           |
                                 trước/sau thao tác ghi
                                           |
                                           v
                                     Applied / After
~~~

Ví dụ:

- **Running ↔ Startup:** phát hiện cấu hình đang chạy nhưng chưa được lưu hoặc khác với cấu hình lúc khởi động.
- **Intended ↔ Running:** tìm sai lệch so với chuẩn quản lý cấu hình (drift).
- **Before ↔ After:** ghi lại điều gì thực sự thay đổi khi một task đã chạy.
- **Candidate ↔ Running:** nếu module/hệ điều hành hỗ trợ, xem thay đổi dự kiến trước khi áp dụng.

**Sai lầm thường gặp:** thấy `changed: true` rồi kết luận chắc chắn một cấu hình sẽ thay đổi đúng như mong muốn. `changed` chỉ là trạng thái do module báo; nó không thay thế kiểm tra lệnh cụ thể, ảnh hưởng tới traffic hoặc xác nhận kết nối quản trị.

## 3. Vì sao một thay đổi nhỏ có thể khóa đường quản trị?

Giả sử control node SSH đến switch `sw01` qua mạng quản trị:

~~~text
Control node 192.0.2.100
         |
         | SSH / network_cli
         v
    [Router / Firewall] ---- đường route + ACL quản trị
         |
         v
  sw01: GigabitEthernet1 (management)
         |
         +--> uplink / trunk / SVI / VRF
~~~

Các ví dụ có thể gây gián đoạn quản trị:

| Phần cấu hình thay đổi | Nguy cơ trực tiếp | Nguy cơ gián tiếp |
|---|---|---|
| IP/mask trên interface quản trị | Mất địa chỉ đang SSH/NETCONF | Route control node và source IP thay đổi |
| `shutdown` trên management interface/uplink | Rớt interface, phiên SSH đứt | Mất nhiều dịch vụ đi cùng link |
| Default route hoặc route tới control node | Mất đường trả lời gói tin | Routing hội tụ lại hoặc blackhole |
| VRF của management interface | Thay đổi bảng định tuyến | Không còn tuyến tới jump host/AAA |
| ACL của VTY hoặc control plane | Chặn SSH/SNMP/NETCONF | Khóa cả truy cập từ jump host dự phòng |
| AAA/RADIUS/TACACS+ | Không thể xác thực hoặc vào enable mode | Mất đường đăng nhập khi server AAA lỗi |
| VLAN/trunk/native VLAN | Thay đổi lớp 2 trên uplink | Mất đường tới management SVI và hàng loạt mạng khác |
| BGP/OSPF/BFD | Láng giềng/routing thay đổi | Mất đường quản trị dù interface vẫn up |
| Firmware/reload | Khởi động lại hoặc thay hành vi CLI | Mất phiên và trạng thái trong quá trình nâng cấp |

**Không phải cứ không sửa interface mang tên `Management` thì an toàn.** Một thay đổi ở ACL, default route, STP, BGP hoặc uplink vẫn có thể làm mất kết nối tới địa chỉ `ansible_host`.

### Đường điều khiển và đường dữ liệu

- **Management plane:** SSH, NETCONF, API, TACACS+/RADIUS, SNMP và đường truy cập vận hành.
- **Control plane:** giao thức định tuyến, neighbor, các cơ chế điều khiển.
- **Data plane:** lưu lượng ứng dụng đi qua router/switch/firewall.

Một thay đổi giao diện người dùng tưởng là “chỉ trên data port” đôi khi tác động gián tiếp lên control/management plane. Rà soát cả **các phụ thuộc về topology**, không chỉ tên interface xuất hiện trong diff.

## 4. Preflight: cố định scope, nguồn và kết nối

Trước khi chạy playbook ghi cấu hình, cần xác định:

1. **Danh sách host được phép thay đổi:** địa chỉ, hostname, địa điểm, vai trò, phần cứng/OS và thời gian bảo trì.
2. **Nguồn kết nối quản trị:** control node hoặc jump host nào truy cập tới từng thiết bị, đang đi qua interface/route/ACL nào.
3. **Phạm vi thay đổi:** interface/VLAN/VRF/ACL cụ thể; cấu hình nào phải giữ nguyên; thiết bị nào là canary đầu tiên.
4. **Bản sao cấu hình hiện tại:** thông tin version, running/startup, backup bảo mật và cách kiểm tra checksum/timestamp.
5. **Kế hoạch fallback:** OOB console, đường quản trị thứ hai hoặc rollback được thiết bị hỗ trợ và đã thử trong lab.
6. **Phụ thuộc phần mềm:** phiên bản `ansible-core`, `ansible.netcommon`, collection nền tảng và plugin phù hợp với thiết bị.

### Ví dụ inventory YAML cho Cisco IOS trong lab

Tệp `inventory.yml`:

~~~yaml
---
all:
  children:
    ios_lab:
      hosts:
        sw01:
          ansible_host: 192.0.2.11
          management_interface: GigabitEthernet1
          change_interface: GigabitEthernet2
      vars:
        ansible_connection: ansible.netcommon.network_cli
        ansible_network_os: cisco.ios.ios
        ansible_user: netops
        ansible_password: "{{ vault_ios_password }}"
        ansible_become: true
        ansible_become_method: enable
        ansible_become_password: "{{ vault_ios_enable_password }}"
~~~

Các giá trị `192.0.2.11` và `192.0.2.100` là IP dành cho tài liệu, không phải địa chỉ thiết bị đang hoạt động; thay bằng IP đã được phê duyệt. Ví dụ giả định `GigabitEthernet1` thực sự là interface dùng quản trị và `GigabitEthernet2` là interface lab được phép chỉnh. Xác minh điều này từ topology và cấu hình thiết bị.

Đặt các secret `vault_ios_password` và `vault_ios_enable_password` trong `group_vars/ios_lab/vault.yml` đã mã hóa bằng **Ansible Vault** hoặc lấy qua secret manager. Không commit `ansible_password` plaintext. Backup và diff cũng có thể chứa password/hash, key hoặc community string; không in nguyên running-config vào log dùng chung.

Các module `cisco.ios.ios_*` thuộc collection `cisco.ios`, không được bảo đảm có trong `ansible-core` thuần. Trước khi chạy, xem:

~~~bash
ansible --version
ansible-galaxy collection list cisco.ios
ansible-galaxy collection list ansible.netcommon
ansible-doc -t module cisco.ios.ios_interfaces
~~~

Trong dự án dài hạn, ghim phiên bản collection đã kiểm thử bằng `requirements.yml`, tương thích với thiết bị và `ansible-core`. Không dùng cấu hình hoặc snippet dành cho phiên bản khác mà chưa kiểm tra.

## 5. Thu thập hiện trạng mà không thay đổi thiết bị

Bắt đầu bằng những lệnh **chỉ đọc**:

~~~yaml
---
- name: Khảo sát trạng thái network device trước change
  hosts: ios_lab
  gather_facts: false
  serial: 1

  tasks:
    - name: Kiểm tra cấu hình các interface liên quan
      cisco.ios.ios_command:
        commands:
          - show ip interface brief
          - show running-config | section ^interface
      register: baseline_show
      changed_when: false
      no_log: true

    - name: Gather thông số interface thành cấu trúc
      cisco.ios.ios_interfaces:
        state: gathered
      register: baseline_interfaces
      changed_when: false

    - name: Hiển thị chỉ tên interface được dự định thay đổi
      ansible.builtin.debug:
        msg:
          - "Host: {{ inventory_hostname }}"
          - "Management interface: {{ management_interface }}"
          - "Change interface: {{ change_interface }}"
~~~

**Tại sao không in `baseline_show.stdout`?** `show running-config`, kể cả khi lọc theo section, vẫn có thể chứa thông tin hạ tầng nhạy cảm. Task trên dùng `no_log: true` để tránh vô tình ghi nội dung đầy đủ trong callback. `baseline_interfaces.gathered` cũng cần giới hạn người đọc khi lưu kết quả.

`state: gathered` của network resource module **đọc dữ liệu từ thiết bị và trả cấu trúc**, không áp dụng thay đổi. `gather_facts: false` tránh phụ thuộc vào Linux/Python fact-gathering trên thiết bị mạng; connection plugin `network_cli` sử dụng cách hoạt động riêng cho thiết bị.

**Lưu ý:** Không phải mọi platform hỗ trợ cùng cú pháp lệnh `show` hoặc cùng resource modules. Với Junos/Arista/NX-OS, dùng module và câu lệnh của nền tảng tương ứng.

### Backup trước change

Với Cisco IOS, `cisco.ios.ios_config` hỗ trợ lưu bản sao `running-config` lên **control node**:

~~~yaml
- name: Sao lưu running-config trước thay đổi
  cisco.ios.ios_config:
    backup: true
  register: config_backup

- name: Chỉ hiển thị đường dẫn bản sao đã lưu
  ansible.builtin.debug:
    msg: "Backup path: {{ config_backup.backup_path }}"
~~~

Khi `backup: true`, module lấy cấu hình hiện có trước khi thực hiện thay đổi của task. Trong ví dụ này **không truyền `lines`**, nên tác vụ hướng tới backup, không cấu hình thiết bị.

Việc backup có thể tạo file trên control node **ngay cả khi đang xem trước một playbook**; hãy tách bước backup ra khỏi mô phỏng nếu quy trình yêu cầu môi trường kiểm tra không có side effect trên máy điều khiển. Bảo vệ thư mục backup, thời gian lưu, mã hóa và quyền truy cập vì cấu hình đầy đủ có thể chứa secret hoặc thông tin topology nhạy cảm.

**Đã có backup không đồng nghĩa có thể rollback từ xa nếu mất SSH.** Phải biết khôi phục bằng kênh nào và các lệnh restore có phù hợp với thiết bị/phiên bản hay không.

## 6. Đọc diff đúng cách: so sánh cái gì với cái gì?

### 6.1. `--syntax-check` không đọc hiện trạng thiết bị

~~~bash
ansible-playbook -i inventory.yml change.yml --syntax-check
~~~

Cờ này giúp kiểm tra cú pháp playbook/module ở mức có thể phân tích; **không chứng minh** cấu hình phù hợp với thiết bị thật, route quản trị có an toàn hay thay đổi sẽ chạy thành công.

### 6.2. `--check --diff` mô phỏng trong phạm vi module hỗ trợ

~~~bash
ansible-playbook -i inventory.yml change.yml --check --diff --limit sw01
~~~

- `--check` yêu cầu module **dự đoán** các thay đổi mà không áp dụng chúng trên managed node khi module có hỗ trợ check mode.
- `--diff` yêu cầu hiển thị before/after hoặc diff, **chỉ khi module và connection plugin hỗ trợ**.
- `--limit sw01` giới hạn phạm vi một host. Đây là cách giảm tác động của lần xem thử; khi chạy thật phải tiếp tục kiểm soát scope.
- Một số module chỉ dự báo `changed` hoặc tập lệnh, một số không hỗ trợ mô phỏng đầy đủ; không xem output thiếu diff là bằng chứng an toàn.
- Đặc biệt, nếu phiên quản trị sẽ bị cắt ngay sau một lệnh thật, check mode không thể kiểm chứng được khả năng khôi phục sau khi bị mất kết nối.

Theo tài liệu Ansible, các module không hỗ trợ check mode có thể bỏ qua tác vụ; hành vi cụ thể cũng phụ thuộc phiên bản collection và plugin của thiết bị. Đọc hướng dẫn module đang dùng trước khi dựa vào dự báo.

### 6.3. Resource module có ba trạng thái đọc/biên dịch hữu ích

| State | Có kết nối thiết bị? | Có thay đổi thiết bị? | Kết quả chính |
|---|---|---|---|
| `rendered` | **Không cần** kết nối thiết bị | Không | `rendered`: danh sách câu lệnh native do module dựng từ input |
| `parsed` | **Không cần** kết nối để parse chuỗi cấu hình đầu vào | Không | `parsed`: dữ liệu có cấu trúc từ `running_config` được cung cấp |
| `gathered` | **Có**: lấy cấu hình từ thiết bị | Không | `gathered`: cấu hình resource hiện tại trên thiết bị |

Ví dụ render lệnh thay đổi **description** của một interface lab:

~~~yaml
- name: Sinh CLI dự kiến, chưa cấu hình thiết bị
  cisco.ios.ios_interfaces:
    config:
      - name: GigabitEthernet2
        description: "Uplink to lab switch - CHG-1042"
    state: rendered
  register: rendered_plan

- name: Xem CLI do module tạo
  ansible.builtin.debug:
    var: rendered_plan.rendered
~~~

`rendered` chỉ trả CLI được dựng từ dữ liệu cung cấp, **không phải diff với running-config**. Để dự đoán lệnh thực sự cần thay đổi, phải đối chiếu với hiện trạng (`gathered`/`parsed`) hoặc dùng module có check/diff phù hợp. Đừng nhầm kết quả `rendered` với bảo đảm rằng đúng các lệnh ấy sẽ được gửi khi apply.

### 6.4. `ios_config diff_against` có ba ý nghĩa khác nhau

Module `cisco.ios.ios_config` hỗ trợ:

| `diff_against` | Nội dung so sánh | Ý nghĩa thực tế |
|---|---|---|
| `startup` | `running-config` và `startup-config` | Kiểm tra khác biệt giữa đang chạy và đã lưu |
| `intended` | `running-config` và `intended_config` | So sánh với cấu hình chuẩn; **không tự sửa thiết bị** chỉ vì khai báo intended |
| `running` | Trạng thái trước/sau khi module thực sự thao tác running config | Hữu ích để xem diff khi apply; không phải bảo đảm có preflight diff ở check mode |

Các tùy chọn này chỉ có tác dụng diff theo cơ chế của module khi yêu cầu `--diff`. Ví dụ chỉ kiểm tra sai lệch running và startup:

~~~yaml
- name: So sánh running với startup, không ghi cấu hình
  cisco.ios.ios_config:
    diff_against: startup
~~~

Chạy với `--diff` để nhận output so sánh, rồi **đọc lại hướng dấu cộng/trừ và thứ tự before/after của module** trước khi ra quyết định. Việc có khác biệt running/startup không nhất thiết do change sắp triển khai; có thể đã có những thay đổi tồn tại từ trước.

Ví dụ kiểm tra tuân thủ với cấu hình dự kiến:

~~~yaml
- name: Đối chiếu running với cấu hình chuẩn đã duyệt
  cisco.ios.ios_config:
    diff_against: intended
    intended_config: "{{ lookup('ansible.builtin.file', 'approved.cfg') }}"
~~~

`approved.cfg` là tệp đã được duyệt trên control node; ví dụ không yêu cầu tạo tệp này trong bài. Diff loại này có thể lớn hoặc chứa secret. Không bật xuất kết quả trên pipeline công khai và không diễn giải mọi khác biệt thành lệnh cần xóa.

**Cảnh báo:** `ios_config diff_against: running` trong check mode có giới hạn được tài liệu/module chỉ rõ; có thể cảnh báo không thể xây dựng diff before/after vì lệnh không thực sự chạy. Không dùng riêng lựa chọn đó làm bằng chứng đủ cho phê duyệt thay đổi.

### 6.5. `diff_ignore_lines` chỉ lọc nhiễu

Một số dòng `running-config` tự cập nhật theo thời gian, gây diff không liên quan. Ví dụ `cisco.ios.ios_config` có `diff_ignore_lines` để bỏ qua một tập dòng/regex:

~~~yaml
- name: Kiểm tra khác biệt running và startup có lọc nhiễu
  cisco.ios.ios_config:
    diff_against: startup
    diff_ignore_lines:
      - '^ntp clock .*'
~~~

Chỉ dùng mẫu đã hiểu rõ trong phiên bản cụ thể. **Không dùng bộ lọc rộng để che các thay đổi khó giải thích** và không giả định mọi module/vendor hỗ trợ cách bỏ qua giống nhau. `diff_ignore_lines` không thay thế rà soát đầy đủ và bảo vệ bí mật trong log.

## 7. Phạm vi thay đổi: từ `merged` đến `overridden`

Resource modules quản lý một **loại tài nguyên** (ví dụ interface, VLAN, L3 interface hoặc ACL). Các state thường gặp:

| State | Mức can thiệp | Tình huống sử dụng | Mức cần thận trọng |
|---|---|---|---|
| `gathered` | Chỉ đọc từ thiết bị | Chụp hiện trạng | Thấp |
| `rendered` | Chỉ dựng CLI từ input | Review dự kiến | Thấp |
| `parsed` | Chỉ chuyển config thành dữ liệu có cấu trúc | Audit offline | Thấp |
| `merged` | Bổ sung/cập nhật các thuộc tính được khai báo | Thêm description/thuộc tính một resource | Thường nhỏ hơn, nhưng vẫn có thể nguy hiểm |
| `replaced` | Thay cấu hình **subsection/resource được liệt kê** bằng dữ liệu đầu vào | Chuẩn hóa một số interface đã chỉ định | Cao hơn nếu bỏ sót thuộc tính cần giữ |
| `overridden` | Đồng bộ **toàn bộ resource cùng loại** theo tập khai báo, có thể loại bỏ cấu hình của resource không liệt kê | Quản lý đầy đủ tập resource khi đã kiểm soát inventory | **Rất cao**, có thể xóa cấu hình management |
| `deleted` | Xóa/reset thuộc tính được quản lý trong phạm vi chỉ định (tùy module) | Gỡ cấu hình có chủ đích | Cao khi chạm quản trị/routing |

Ví dụ chỉ cập nhật description của interface được chọn:

~~~yaml
- name: Chỉ quản lý description của GigabitEthernet2
  cisco.ios.ios_interfaces:
    config:
      - name: GigabitEthernet2
        description: "Uplink to lab switch - CHG-1042"
    state: merged
~~~

`state: merged` chỉ biểu đạt phạm vi **thuộc tính trong input**, nhưng không phải “safe mode”: nếu bạn đặt `enabled: false` cho management interface trong input, `merged` vẫn có thể phát sinh `shutdown` và làm mất kết nối.

### Vì sao `overridden` có thể gây mất đường quản trị?

Giả sử thiết bị đang có:

~~~text
interface GigabitEthernet1
 description MANAGEMENT - DO NOT CHANGE
!
interface GigabitEthernet2
 description Uplink to lab
!
interface GigabitEthernet3
 description Production transit
~~~

Nếu dùng `cisco.ios.ios_interfaces` với `state: overridden` và chỉ cung cấp `GigabitEthernet2`, module có thể loại bỏ/cài về mặc định các thuộc tính interface khác mà resource này quản lý, kể cả trên `GigabitEthernet1` hoặc `GigabitEthernet3`. Các module tương ứng có phạm vi thuộc tính khác nhau, nhưng **điểm chung** là `overridden` có thể tác động tới các resource **không có trong danh sách input**.

~~~yaml
# KHÔNG CHẠY trên thiết bị thật nếu không có kế hoạch thay toàn bộ resource
- name: Ví dụ rủi ro do overridden
  cisco.ios.ios_interfaces:
    config:
      - name: GigabitEthernet2
        description: "Uplink to lab switch - CHG-1042"
    state: overridden
~~~

Tài liệu Ansible cảnh báo rõ rằng `overridden` có thể làm mất quyền truy cập thiết bị khi cấu hình management interface bị thay đổi.

Một số collection còn hỗ trợ `purged` để xóa **các interface logic được chỉ định**. Không suy luận `deleted` và `purged` tương đương; luôn đọc đặc tả của module/phiên bản hiện hành.

### Với module text config: `parents`, `match`, `replace`

`cisco.ios.ios_config` có thể định phạm vi một section:

~~~yaml
- name: Đặt description trong đúng interface
  cisco.ios.ios_config:
    parents:
      - interface GigabitEthernet2
    lines:
      - description Uplink to lab switch - CHG-1042
    match: line
    replace: line
    save_when: never
~~~

- `parents` xác định block cấu hình cần xử lý.
- `lines` là các dòng muốn xuất hiện trong block.
- `match: line` so từng dòng; `strict`/`exact` có cách đối chiếu chặt hơn.
- `replace: line` gửi các dòng thay đổi; `replace: block` có thể gửi lại toàn block nếu có sai khác.
- `save_when: never` tránh tự động copy running sang startup trong task áp dụng; phải có bước lưu riêng sau kiểm thử.

Các câu lệnh nên **viết đầy đủ và có định dạng giống running-config**, kể cả indentation khi dùng block/template. Viết tắt lệnh CLI có thể làm module liên tục báo `changed` vì không khớp nội dung chạy thực tế.

Đối với thiết bị có resource modules ổn định và mô hình cấu trúc phù hợp, thường dễ đánh giá scope hơn khi dùng resource module thay vì gửi lệnh text lớn.

## 8. Ví dụ triển khai có guard và chỉ sửa interface lab

Ví dụ này thiết kế để **không được phép thao tác vào interface quản trị được khai báo trong inventory**. Nó cố định một interface đích và một thuộc tính `description`. Cần xem lại topology thực tế: chỉ so tên interface là **guard tối thiểu**, không chứng minh một thay đổi ở interface khác không ảnh hưởng đường quản trị.

Giả sử inventory ở mục 4 và bạn đã có OOB/rollback được phê duyệt. Tệp `change.yml`:

~~~yaml
---
- name: Thay description của interface lab có kiểm soát
  hosts: ios_lab
  gather_facts: false
  serial: 1
  any_errors_fatal: true

  vars:
    new_description: "Uplink to lab switch - CHG-1042"

  tasks:
    - name: Guard phạm vi interface trước khi chạy
      ansible.builtin.assert:
        that:
          - change_interface is defined
          - management_interface is defined
          - change_interface != management_interface
          - change_interface is match('^GigabitEthernet[0-9/]+$')
          - new_description | length <= 80
        fail_msg: "Interface thay đổi không hợp lệ hoặc trùng cổng quản trị."

    - name: Gather trạng thái interface hiện tại
      cisco.ios.ios_interfaces:
        state: gathered
      register: before_interfaces
      changed_when: false

    - name: Render câu lệnh dự kiến để review
      cisco.ios.ios_interfaces:
        config:
          - name: "{{ change_interface }}"
            description: "{{ new_description }}"
        state: rendered
      register: native_preview
      changed_when: false

    - name: Hiển thị lệnh được render
      ansible.builtin.debug:
        var: native_preview.rendered

    - name: Áp dụng description trong phạm vi một interface
      cisco.ios.ios_interfaces:
        config:
          - name: "{{ change_interface }}"
            description: "{{ new_description }}"
        state: merged
      register: interface_change

    - name: Đọc lại cấu hình các interface sau thao tác
      cisco.ios.ios_interfaces:
        state: gathered
      register: after_interfaces
      changed_when: false
      when: not ansible_check_mode

    - name: Xác minh description thực tế đã đúng
      ansible.builtin.assert:
        that:
          - >-
            (
              after_interfaces.gathered
              | selectattr('name', 'equalto', change_interface)
              | map(attribute='description')
              | first
              | default('')
            ) == new_description
        fail_msg: "Description sau thay đổi không trùng yêu cầu."
      when: not ansible_check_mode

    - name: Kiểm tra kênh quản trị vẫn phản hồi
      cisco.ios.ios_command:
        commands:
          - show ip interface brief
      register: post_change_probe
      changed_when: false
      when: not ansible_check_mode
~~~

**Điều kiện và giới hạn của playbook:**

- `serial: 1` thay đổi mỗi lần một thiết bị; `any_errors_fatal: true` giúp ngừng triển khai các thiết bị tiếp theo khi có lỗi nghiêm trọng.
- `assert` không tạo thay đổi; nó chặn thao tác nếu trùng tên interface quản trị hoặc tên đích bất thường. Chỉ là **một lớp phòng vệ**, không thay thế xem sơ đồ đường quản trị.
- `rendered` chạy không thay đổi thiết bị, cho phép review CLI dự kiến.
- `state: merged` chỉ đặt một thuộc tính. Cần đọc diff/CLI và phê duyệt trước khi chạy thật.
- `gathered` + `assert` chỉ xác minh thuộc tính `description`; chưa chứng minh traffic/route/ACL hoạt động bình thường.
- `ios_command` sau thay đổi là kiểm tra từ xa, **không chứng minh** control node dự phòng/OOB hoặc các user khác vẫn truy cập được.
- Nếu phiên bị cắt giữa task apply, các task xác minh sau sẽ không chạy qua kênh đó. `any_errors_fatal` cũng **không tự phục hồi** đường quản trị bị mất.
- Playbook không lưu sang `startup-config`; việc đó là một quyết định vận hành tách riêng sau khi kiểm tra.

**Điểm dễ bỏ sót:** Trong check mode, `state: gathered` có thể đọc được hiện trạng, nhưng task apply chỉ mô phỏng; bước xác minh post-change được bỏ qua có chủ ý. Check mode báo `changed` không có nghĩa giá trị trong `after_interfaces` đã tồn tại thật.

### Các bước chạy đề xuất

~~~bash
# 1. Kiểm tra cấu trúc, chưa kết nối thiết bị để sửa cấu hình
ansible-playbook -i inventory.yml change.yml --syntax-check

# 2. Kiểm tra trước một thiết bị được phép
ansible-playbook -i inventory.yml change.yml --check --diff --limit sw01

# 3. Chỉ sau khi xác minh OOB, backup, change window: áp dụng một thiết bị
ansible-playbook -i inventory.yml change.yml --limit sw01

# 4. Sau khi đo tác động và xác nhận canary đạt: mới mở rộng scope
ansible-playbook -i inventory.yml change.yml
~~~

Đây là **các lệnh minh họa quy trình**, không phải yêu cầu chạy trên thiết bị đang khai thác. Bước 4 chỉ thực hiện khi việc thay đổi đã được phê duyệt, các host đã được kiểm tra và giới hạn tác động được chấp nhận.

## 9. Đánh giá diff bằng một checklist cụ thể

Khi xem diff hoặc danh sách `commands`, đừng chỉ đếm số dòng thêm/bớt. Hãy gắn mỗi thay đổi vào **tác động mạng thực tế**:

| Câu hỏi review | Ví dụ dấu hiệu đáng chú ý |
|---|---|
| Host nào sẽ thay đổi? | `--limit` không đúng, inventory group chứa cả production |
| Module đang quản lý phạm vi nào? | `state: overridden`, `replace: block`, gửi cả template lớn |
| Lệnh có đảo trạng thái interface? | `shutdown`, `no shutdown`, thay duplex/MTU/uplink |
| Có tác động địa chỉ/routing? | `ip address`, default route, BGP neighbor, VRF |
| Có thay đổi security plane? | ACL trên interface/VTY, AAA, SSH keys, policy control plane |
| Có lệnh xóa hoặc reset? | `no ...`, `deleted`, `purged` |
| Có lệnh ghi bền vững? | `save_when: always/changed/modified` hoặc copy running startup |
| Có tham số nhạy cảm trong diff? | User secret, pre-shared key, SNMP community, certificate |
| Có bằng chứng interface/route này là đường quản trị? | Topology, traceroute, routing table, NMS, OOB mapping |
| Có thể rollback khi mất session? | OOB có hoạt động, commit-confirmed nền tảng hỗ trợ, kế hoạch console |

### Ví dụ diff cần từ chối

~~~diff
 interface GigabitEthernet1
  description MANAGEMENT
+ shutdown
~~~

Một dòng `shutdown` ở interface quản trị cần **dừng thay đổi** cho đến khi có phương án duy trì/quay lại đường quản trị. Diff đẹp, ít dòng hay task có `changed: true` không làm thay đổi này an toàn.

### Ví dụ diff nhỏ nhưng có thể gián tiếp gây mất kết nối

~~~diff
-ip route 0.0.0.0 0.0.0.0 192.0.2.1
+ip route 0.0.0.0 0.0.0.0 192.0.2.254
~~~

Thay default route có thể làm mất đường trả lời về control node. Muốn duyệt, cần chứng minh route mới đúng, cách quản trị đi/về và cơ chế khôi phục. Không tự suy ra vì interface `up/up` nên SSH vẫn sẽ hoạt động.

### Đặc biệt với ACL

ACL có thể áp vào quản trị, traffic hoặc cả hai. Đừng chỉ nhìn tên ACL (như `DATA_ONLY`) để kết luận. Phải xác định **ACL gắn ở đâu**, chiều `in/out`, thứ tự rule và trường hợp traffic control node bị deny ngầm. Một sửa đổi một rule có thể chặn toàn bộ các kết nối quản trị mới.

## 10. Phạm vi thay đổi trên nhiều thiết bị

Trong một cụm mạng, cùng một playbook có thể an toàn trên lab switch nhưng rất rủi ro trên distribution/core switch. Inventory group cần được thiết kế theo **vai trò và vùng rủi ro**, không chỉ theo vendor.

~~~text
network_devices
├── lab
│   └── sw01
├── campus_access
│   ├── sw-access-01
│   └── sw-access-02
└── core
    ├── core-a
    └── core-b
~~~

Cách giới hạn phạm vi:

- `--limit sw01`: chọn đúng canary.
- `serial: 1`: từng thiết bị trong play; không đổi đồng loạt cả cụm.
- `any_errors_fatal: true`: dừng các host/batch tiếp theo nếu có failure.
- `assert`: kiểm tra device role, interface nằm trong allowlist, trạng thái OOB và change ID.
- Chọn khung giờ thay đổi, cảnh báo NOC/đội mạng, xác định giao thức định tuyến và đường dự phòng cần quan sát.

`serial: 1` **không chứng minh hệ thống đã an toàn sau canary**. Một số vấn đề chỉ xuất hiện khi đổi thiết bị thứ hai, ví dụ hai thành viên HA, gateway dự phòng, STP root hoặc uplink redundancies. Rà soát tương quan topology trước mỗi đợt.

**Không mặc định `ignore_errors: true`, `ignore_unreachable: true` hoặc `force_handlers` để “tiếp tục cho xong”.** Với cấu hình mạng, mất kết nối là một tín hiệu để dừng và kiểm tra, không phải một lỗi có thể bỏ qua vô điều kiện.

## 11. Kế hoạch giữ đường quản trị và khôi phục

### Trước khi apply

1. Kiểm tra kênh **out-of-band console** hoạt động và có người/quy trình truy cập.
2. Ghi lại **management IP, VRF, gateway, route về control node**, ACL và AAA áp dụng.
3. Sao lưu chạy thực tế, xác định nơi lưu và cách bảo vệ backup.
4. Thử phương án khôi phục trong lab cùng model/firmware hoặc mô hình càng gần production càng tốt.
5. Tách thay đổi có nguy cơ rớt kết nối thành đợt riêng với giám sát và phê duyệt rõ ràng.
6. Biết cách kiểm tra từ **ngoài phiên SSH hiện tại**, ví dụ một hệ thống quản lý độc lập hoặc console.

### Khi áp dụng

- Bắt đầu từ thiết bị ít rủi ro, sau đó chờ hệ thống ổn định và đánh giá kiểm tra sức khỏe.
- Nếu đang thay đổi đường quản trị, phải có phương án truy cập khác trước khi gửi lệnh có thể cắt kết nối.
- Không dựa vào `block/rescue` hay handlers để tự rollback nếu SSH bị đứt: rescue cũng cần một kết nối để gửi lệnh tới thiết bị.
- Nếu thiết bị hỗ trợ **candidate/commit-confirmed/automatic rollback timer**, cân nhắc dùng cơ chế **gốc của nền tảng** theo quy trình đã kiểm thử. Không giả định mọi router/switch đều có cú pháp hoặc bảo đảm commit-confirmed giống nhau.

### Sau khi áp dụng

1. Xác minh Ansible có thể kết nối lại bằng **phiên mới**, không chỉ phiên đã tồn tại.
2. Kiểm tra từ NMS/jump host thứ hai, đường route và giao thức định tuyến liên quan.
3. Kiểm tra traffic nghiệp vụ hoặc healthcheck được xác định trong change request.
4. Đối chiếu running configuration với intended configuration.
5. Chỉ sau khi kết quả đạt yêu cầu mới quyết định lưu startup theo chính sách và thiết bị.

**Quan trọng:** Trên IOS, thay running-config mà **chưa save** không đồng nghĩa có cơ chế rollback an toàn. Lệnh thay đổi có thể có hiệu lực ngay và làm mất SSH, trong khi thiết bị vẫn tiếp tục chạy cấu hình đó. Reboot để “trở lại startup” có thể gây tác động lớn hơn và không phải fallback được chấp nhận nếu chưa có OOB/kế hoạch.

## 12. Phân biệt áp dụng cấu hình và lưu bền vững

Với `cisco.ios.ios_config`:

| `save_when` | Hành vi dự kiến |
|---|---|
| `never` | Không tự copy running-config vào startup-config |
| `changed` | Save nếu task hiện tại đã thay đổi cấu hình |
| `modified` | Save nếu running khác startup, kể cả do thay đổi trước đó |
| `always` | Luôn save |

Ví dụ task ghi cấu hình ở mục 7 đặt `save_when: never`. Nếu đội vận hành đã kiểm tra và có chủ ý lưu trạng thái, có thể dùng task riêng:

~~~yaml
- name: Lưu running-config sau khi đã kiểm tra mọi thay đổi
  cisco.ios.ios_config:
    save_when: modified
~~~

**Cần cân nhắc:** `modified` có thể lưu **cả những thay đổi của người khác** đã tồn tại trong running-config trước đợt triển khai. Vì vậy trước khi save phải xem diff running-startup, xác minh mọi khác biệt là hợp lệ, tránh tự động lưu những thay đổi chưa được phê duyệt. Chế độ lưu hoặc commit trên nền tảng khác có thể không giống IOS; dùng module tương ứng.

Một số thiết bị hỗ trợ **commit confirmed** với timeout tự hoàn tác nếu không xác nhận. Đây là khả năng **phụ thuộc nền tảng**, không phải cờ `--check` hoặc `--diff` chung của Ansible. Đọc tài liệu vendor/module để chọn chính xác và kiểm tra khôi phục trước khi dựa vào nó.

## 13. Khi kết nối quản trị mất giữa playbook

Ví dụ log có thể xuất hiện:

~~~text
FAILED! => network_cli connection lost
socket closed / timeout / unreachable
~~~

Không nên kết luận ngay đó là lỗi timeout thông thường. Phân loại:

| Tình trạng | Khả năng cần kiểm tra | Cách xử lý ban đầu |
|---|---|---|
| Mất SSH ngay sau task đổi interface/route/ACL | Lệnh vừa áp dụng cắt đường quản trị | Dừng rollout; dùng OOB hoặc kênh dự phòng để kiểm tra |
| Chỉ một thiết bị bị mất, các thiết bị khác bình thường | Topology riêng, ACL, sai interface, thiếu route | Không tiếp tục áp dụng cùng thay đổi trên toàn cụm |
| Timeout nhưng phiên quản trị khác vẫn vào được | Session/connection plugin, CPU cao hoặc lệnh chậm | Xác minh trạng thái rồi mới điều chỉnh timeout |
| Thiết bị reboot hoặc control plane bận | Reload, failover, thay routing | Quan sát console/NMS, kiểm tra boot và logs |
| Có SSH nhưng login/enable thất bại | AAA, local user, TACACS/RADIUS, privilege | Dùng tài khoản recovery được phép, xem policy |
| Ping OK nhưng NETCONF/SSH không vào | ACL port, dịch vụ quản trị, certificate/host key | Kiểm tra riêng từng protocol |
| Cấu hình chạy đúng nhưng traffic nghiệp vụ lỗi | Routing, VLAN, ACL, MTU, STP, NAT | Kiểm tra data plane và rollback theo kế hoạch |

Ansible hỗ trợ điều chỉnh timeout của persistent connection như `ansible_command_timeout` và `ANSIBLE_PERSISTENT_CONNECT_TIMEOUT`. Chỉ tăng timeout sau khi đã xác định thiết bị vẫn reachable và lệnh thực sự cần thêm thời gian. **Tăng timeout không sửa được route, ACL hoặc interface đã làm mất đường quản trị.**

### Vì sao rescue không đủ?

~~~yaml
# Chỉ để minh họa giới hạn; KHÔNG xem đây là cơ chế rollback bảo đảm
- block:
    - name: Thực hiện thay đổi
      cisco.ios.ios_config:
        parents:
          - interface GigabitEthernet2
        lines:
          - description Updated in change window
  rescue:
    - name: Ghi nhận lỗi trong playbook
      ansible.builtin.debug:
        msg: "Thay đổi thất bại; kiểm tra OOB và trạng thái thiết bị."
~~~

`rescue` có thể xử lý task báo failed, nhưng không tạo ra đường SSH mới nếu cấu hình đã làm mạng quản trị bị ngắt; host unreachable còn có cách xử lý khác so với failure thông thường. Cơ chế rollback đáng tin cậy phải xét **tình huống mất chính kênh mà Ansible cần để gửi lệnh**.

## 14. Bảo vệ bí mật và kiểm soát output của diff

Running-config, startup-config hoặc diff có thể chứa:

- Credential/hash của local user, AAA shared secret, SNMP community.
- Khóa VPN, PSK, credential của các dịch vụ tích hợp.
- IP quản trị, thiết kế ACL, topology hoặc đường dự phòng.
- Tên host/đường đi/hệ thống nội bộ nhạy cảm.

Do đó:

1. Dùng Ansible Vault/secret manager để cấp `ansible_password`, enable password, API token.
2. Kiểm soát quyền truy cập thư mục backup và artifact; định kỳ xóa/rotate theo chính sách.
3. Chỉ bật `--diff` trên thiết bị phù hợp, tránh publish nguyên diff lên log CI hoặc issue tracker công khai.
4. Với task nhạy cảm, đặt `no_log: true` và/hoặc `diff: false` khi cần. Điều này làm giảm khả năng review output, nên kết hợp với kiểm tra được phê duyệt riêng.
5. Hạn chế `-vvv`/`-vvvv` trên pipeline có secret; không bật debug transport ngoài phạm vi chẩn đoán có kiểm soát.
6. Với tập lệnh cấu hình chứa password, không in `register.commands`, `stdout` hoặc `running-config` tự do.
7. Nếu phát hiện secret đã vào log, xử lý như sự cố rò rỉ: giới hạn truy cập, thu hồi/rotate và rà soát artifact; xóa dòng debug khỏi Git không xóa log đã lưu.

`diff_ignore_lines` dùng để giảm nhiễu cấu hình, **không phải giải pháp bảo mật thay cho `no_log`**; một output diff đầy đủ có thể vẫn chứa các giá trị nhạy cảm khác.

## 15. Checklist review trước change window

| Hạng mục | Câu hỏi bắt buộc |
|---|---|
| **Đúng thiết bị** | Đã xác nhận host group, IP, model/OS và phiên bản? |
| **Đúng quyền** | Credential được bảo vệ, chỉ có quyền cần thiết? |
| **Đúng scope** | Chỉ thay tài nguyên đã duyệt, không dùng `overridden` vô ý? |
| **Diff rõ nguồn** | Biết diff so running/startup/intended hay before/after? |
| **Diff đã được duyệt** | Không có route/management/AAA/ACL/interface quan trọng ngoài phạm vi? |
| **Ứng phó sự cố** | OOB console hoặc kênh thay thế đã được thử? |
| **Backup** | Có snapshot hiện trạng, nơi lưu an toàn và cách restore phù hợp? |
| **Khôi phục** | Có lệnh, người chịu trách nhiệm và điều kiện rollback? |
| **Xác minh sau change** | Có reconnect từ phiên mới và phép thử traffic/route? |
| **Lưu startup** | Biết khi nào save, các thay đổi chạy tồn đọng đã được duyệt? |
| **Giảm tác động** | Có canary, `--limit`, `serial` và stop-on-failure? |
| **Bảo vệ output** | Diff/backup/log không làm lộ secret và topology? |

Nếu không thể trả lời các câu hỏi liên quan **đường quản trị và phương án khôi phục**, không nên áp dụng những thay đổi có thể làm đứt phiên quản trị.

## 16. Bài thực hành và tình huống ôn tập

### Bài 1 — Đọc và phân loại diff

Với diff sau, chỉ ra những dòng nào có thể làm mất kết nối quản trị:

~~~diff
 interface GigabitEthernet1
- description MANAGEMENT
+ description MANAGEMENT - CHANGE 123
!
 interface GigabitEthernet2
+ shutdown
!
-no ip access-list standard MGMT-SOURCES
+ip access-list standard MGMT-SOURCES
+ deny 192.0.2.100
~~~

Gợi ý: `description` thường ít ảnh hưởng tới kết nối; `shutdown` có rủi ro nếu cổng liên quan tới path; ACL từ chối control node có rủi ro trực tiếp nếu nó áp trên VTY hoặc control-plane. Cần kiểm tra **nơi ACL được áp dụng** trước khi kết luận.

### Bài 2 — Phân biệt các trạng thái resource

Giả sử thiết bị có ba interface, trong đó một là management. Bạn chỉ muốn thêm description cho interface thứ ba.

1. Bạn chọn `merged`, `replaced` hay `overridden`? Vì sao?
2. `rendered` chứng minh được những gì?
3. `gathered` cung cấp những gì?
4. Khi nào `--check --diff` vẫn không đủ để bảo đảm an toàn?

### Bài 3 — Thiết kế guard trong playbook

Dựa trên inventory có `management_interface` và `change_interface`, tạo assertion để dừng nếu chúng trùng nhau; bổ sung allowlist cho các interface được phép thay đổi trên từng host. Giải thích vì sao chỉ kiểm tra tên interface chưa đủ khi path quản trị còn phụ thuộc route/ACL/uplink.

### Bài 4 — Lập kế hoạch canary và rollback

Bạn cần sửa ACL trên 12 switch ở ba khu vực. Hãy đề xuất:

- Thiết bị canary đầu tiên và tiêu chí lựa chọn.
- Kênh OOB và trạng thái backup phải có trước change.
- Các phép thử từ control node và NMS sau mỗi đợt.
- Cách dừng khi một host mất SSH hoặc một nhóm thiết bị mất traffic.
- Khi nào được phép save running xuống startup.

### Bài 5 — Giải thích diff running/startup

Một switch có `running-config` khác `startup-config` trước khi Ansible chạy. Task mới chỉ thay `description` của một port. Vì sao `save_when: modified` có thể lưu nhiều thay đổi hơn dự kiến? Bạn sẽ kiểm tra những gì trước khi save?

### Câu hỏi tự kiểm tra

1. `--syntax-check` có xác định được lệnh nào làm mất SSH không?
2. `state: rendered` có tự đọc running-config trên thiết bị không?
3. Vì sao `state: overridden` có thể gây nguy hiểm khi chỉ truyền một interface?
4. `diff_against: startup` giúp so sánh hai cấu hình nào?
5. Lý do `--check --diff` không thể bảo đảm đầy đủ rằng một thay đổi route là an toàn?
6. Nếu đang SSH thì link bị cắt, liệu `rescue` có chắc gửi được lệnh khôi phục?
7. `serial: 1` giải quyết được vấn đề gì và không giải quyết được vấn đề gì?
8. Tại sao bản backup chưa đủ khi không có OOB?
9. `save_when: modified` khác `changed` ra sao?
10. Vì sao không nên ghi running-config/diff đầy đủ ra log CI?

**Gợi ý đáp án:** (1) Không; (2) không, nó dựng CLI từ input; (3) có thể reset/xóa thuộc tính của resource không liệt kê; (4) running với startup; (5) mô phỏng không kiểm chứng được sự mất kết nối thật hoặc hiệu ứng routing; (6) không; (7) giảm phạm vi mỗi đợt nhưng không đảm bảo HA và rollback; (8) không có đường gửi lệnh phục hồi; (9) `modified` so running/startup, `changed` chỉ save khi task đó thay đổi; (10) có thể lộ secret và topology.

## 17. Kết luận

Kiểm tra thay đổi trên network device đòi hỏi nhiều hơn việc chạy `ansible-playbook --check --diff`. Người vận hành phải xác định rõ **nguồn so sánh của diff**, đánh giá **phạm vi thay đổi** của module/state, hiểu topology để tìm các thay đổi có thể ảnh hưởng management plane, và chuẩn bị đường **khôi phục độc lập** khi kênh quản trị bị cắt.

Một quy trình vận hành đáng tin cậy là: **chụp hiện trạng → giới hạn scope → render/diff → review → backup/OOB → chạy canary → xác minh reconnect và traffic → save có kiểm soát → mở rộng triển khai**. Kết hợp Ansible Vault và kiểm soát output để quy trình review không làm rò rỉ dữ liệu hạ tầng nhạy cảm.

## Tài liệu chính thức để đọc thêm

- [Ansible — Network Resource Modules](https://docs.ansible.com/projects/ansible/latest/network/user_guide/network_resource_modules.html): các state `merged`, `replaced`, `overridden`, `deleted`, `rendered`, `parsed`, `gathered` và cảnh báo management connectivity.
- [Ansible — `cisco.ios.ios_interfaces`](https://docs.ansible.com/projects/ansible/latest/collections/cisco/ios/ios_interfaces_module.html): schema, state và các ví dụ quản lý interface IOS.
- [Ansible — `cisco.ios.ios_config`](https://docs.ansible.com/projects/ansible/latest/collections/cisco/ios/ios_config_module.html): `parents`, `match`, `replace`, `backup`, `save_when` và `diff_against`.
- [Ansible — `ansible.netcommon.cli_config`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/netcommon/cli_config_module.html): diff và hỗ trợ check mode khác nhau theo platform/cliconf.
- [Ansible — Check Mode và Diff Mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): cách dùng và giới hạn của `--check`, `--diff`.
- [Ansible — Network Connection Options](https://docs.ansible.com/projects/ansible/latest/network/getting_started/network_connection_options.html): `network_cli`, `netconf`, `httpapi` và timeout.
- [Ansible — Network Debug and Troubleshooting](https://docs.ansible.com/projects/ansible/latest/network/user_guide/network_debug_troubleshooting.html): kiểm tra lỗi persistent connection, timeout và khuyến nghị chẩn đoán.
- [Ansible — Network Best Practices](https://docs.ansible.com/projects/ansible/latest/network/user_guide/network_best_practices_2.5.html): cấu trúc inventory, network OS, `become: enable`, lưu backup và cách vận hành.
