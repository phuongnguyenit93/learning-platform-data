# Thiết kế kiểm tra trước, sau và phục hồi cấu hình mạng bằng Ansible

Thay một dòng cấu hình trên switch hoặc router có thể làm mất kết nối quản trị, ảnh hưởng định tuyến, gián đoạn VLAN hoặc khiến hàng loạt ứng dụng không truy cập được. Vì vậy, triển khai cấu hình mạng cần nhiều hơn một playbook chỉ gửi lệnh cấu hình: người vận hành phải biết **trạng thái trước thay đổi**, **điều kiện để được phép thay**, **kết quả cần đạt sau thay đổi** và **cách phục hồi khi kết quả không đạt**.

Bài học thuộc chương **Thiết bị mạng** của module tự động hóa cấu hình hạ tầng bằng Ansible. Các kỹ năng về inventory, kết nối, playbook, module, biến Jinja2, roles, collections, Ansible Vault và kiểm tra thay đổi trước khi chạy được kết hợp thành một quy trình thay đổi mạng an toàn, có thể kiểm chứng và vận hành nhất quán trên nhiều thiết bị.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Thiết kế **pre-check** để xác thực thiết bị, trạng thái mạng và điều kiện triển khai trước khi gửi cấu hình.
- Xác định **post-check** gồm cả xác nhận cấu hình và kiểm tra trạng thái hoạt động thực tế.
- Lưu baseline, bản sao lưu, diff, kết quả kiểm tra và thông tin thay đổi để phục vụ kiểm toán và khôi phục.
- Xây dựng một playbook Ansible có điều kiện dừng, áp dụng theo từng thiết bị và thử rollback khi post-check thất bại.
- Phân biệt **rollback tự động bằng lệnh đảo ngược**, **khôi phục từ backup** và **cơ chế commit-confirm/rollback bản địa** của thiết bị.
- Nhận biết giới hạn của `--check`, `--diff`, `block/rescue` và kết nối quản trị khi thay đổi mạng.

## 2. Ba giai đoạn của một lần thay đổi mạng

| Giai đoạn | Câu hỏi phải trả lời | Kết quả mong đợi |
| --- | --- | --- |
| **Pre-check** | Đúng thiết bị chưa? Baseline có đúng không? Mạng có đủ khỏe để thay không? Có đường phục hồi không? | Cho phép thay đổi hoặc dừng với lý do rõ ràng |
| **Apply** | Chính xác dòng/đối tượng cấu hình nào cần đổi? Thiết bị nào chạy trước? | Thay đổi nhỏ, có giới hạn phạm vi và bản ghi thao tác |
| **Post-check** | Cấu hình đã đúng mong muốn chưa? Kết nối, giao thức và luồng nghiệp vụ có bình thường không? | Xác nhận đạt; nếu không, ngừng rollout và kích hoạt phục hồi |

Luồng tổng thể:

~~~text
 Inventory + change request + biến đã duyệt
                      |
                      v
            Kiểm tra quyền/kết nối
                      |
                      v
            Thu thập baseline mạng
                      |
             +--------+--------+
             | Điều kiện đạt?  |
             +--------+--------+
                   /       \
                Không       Có
                 |          |
                 v          v
             Dừng      Sao lưu + diff
                            |
                            v
                    Thay đổi có giới hạn
                            |
                            v
                     Kiểm tra sau
                       /       \
                     Đạt       Không đạt
                      |            |
                      v            v
                Ghi kết quả     Dừng rollout
                và tiếp tục     Phục hồi/rollback
                                      |
                                      v
                               Kiểm tra phục hồi
                               + báo sự cố nếu cần
~~~

**Nguyên tắc:** Không dùng cùng một phép kiểm tra cho mọi thay đổi. Nếu sửa mô tả interface, cần xác nhận đúng interface và mô tả; nếu sửa BGP neighbor, phải kiểm tra neighbor, route, khả năng hội tụ và luồng dịch vụ qua tuyến đó. Một thay đổi được Ansible báo `changed: true` không đồng nghĩa mạng hoạt động tốt.

## 3. Thiết kế pre-check: biết rõ mình sắp thay cái gì

### 3.1. Kiểm tra đích và phạm vi

Trước khi thao tác, cần xác nhận:

- Thiết bị, địa chỉ quản trị, môi trường và nhóm inventory phù hợp với yêu cầu thay đổi.
- Đúng nền tảng/OS và phiên bản firmware mà module cấu hình hỗ trợ.
- Đúng interface, VRF, VLAN, routing process hoặc chính sách cần chỉnh; không nhầm tên interface giữa các model.
- Còn quyền truy cập quản trị và cửa sổ bảo trì; nhóm ứng cứu có đường truy cập out-of-band/console khi cần.
- Không có một change khác đang chạy trên cùng thiết bị hoặc cùng đối tượng cấu hình.

Ví dụ kiểm tra phạm vi inventory:

~~~bash
ansible-inventory -i inventories/staging/hosts.yml --graph
ansible-playbook -i inventories/staging/hosts.yml playbooks/change-interface.yml \
  --limit edge_lab --list-hosts
~~~

`--list-hosts` giúp nhìn danh sách host sẽ bị tác động. Dùng `--limit` và batch nhỏ để tránh triển khai nhầm toàn bộ thiết bị. Tên nhóm `edge_lab` và các đường dẫn trên là minh họa, không phải hệ thống thực.

### 3.2. Thu thập baseline cấu hình

Pre-check nên đọc phần cấu hình liên quan và xác nhận **giá trị đang có** trước khi ghi giá trị mới. Ví dụ:

| Loại thay đổi | Cần biết trước |
| --- | --- |
| Mô tả interface | Tên interface và description hiện hành |
| Thay VLAN access | Switchport mode, VLAN cũ, trunk/port-channel và phụ thuộc |
| Thay ACL | Vị trí áp dụng, thứ tự rule, traffic cần cho phép/từ chối |
| Thay định tuyến | Route hiện hành, next-hop, VRF, metric và tuyến dự phòng |
| Thay BGP/OSPF | Trạng thái neighbor, prefix cần nhận/quảng bá, failover path |
| Thay quản trị SSH/AAA | Đường kết nối đang dùng và đường quản trị dự phòng |

Nếu baseline thực tế khác kế hoạch, **dừng** để điều tra drift. Không tiếp tục chỉ vì câu lệnh cấu hình vẫn hợp lệ về cú pháp.

### 3.3. Thu thập trạng thái hoạt động

Cấu hình đúng không đủ. Một thiết bị có thể đang mất một đường dự phòng trước khi thay, nên một thay đổi nhỏ có thể làm đứt kết nối hoàn toàn. Baseline hoạt động cần đo những chỉ số có ý nghĩa:

- Interface đang `up/down`, tốc độ, lỗi CRC, discard, trạng thái port-channel.
- Số lượng neighbor BGP/OSPF/IS-IS và những neighbor quan trọng đang ổn định.
- Route hoặc prefix quan trọng tồn tại trong đúng VRF, next-hop không bất thường.
- Ping/TCP probe hoặc kiểm tra luồng ứng dụng từ **đúng điểm quan sát**, không chỉ từ switch đến chính nó.
- Trạng thái HA, VRRP/HSRP, đường dự phòng và năng lực phục vụ nếu một node tạm ngừng.
- Các cảnh báo monitoring đã có trước thay đổi, để tránh quy lỗi cũ cho lần triển khai mới.

Không nên so sánh hai lệnh `show` theo từng byte một cách máy móc: uptime, counter, thứ tự và dữ liệu động có thể thay đổi bình thường. Hãy so sánh **các trường và bất biến quan trọng**, với ngưỡng cho phép đã thống nhất.

### 3.4. Lập bảng điều kiện «go / no-go»

| Điều kiện | Go | No-go |
| --- | --- | --- |
| Inventory khớp change request | Đúng thiết bị, đúng interface/VRF | Khác model, interface không tồn tại |
| Baseline khớp giả định | Giá trị cũ đúng như thiết kế | Có drift chưa được giải thích |
| Đường quản trị | SSH/API hoạt động, có OOB khi cần | Thay đổi có nguy cơ khóa quyền mà không có cứu hộ |
| Tình trạng mạng | Neighbor/route/HA trong ngưỡng | Mất dự phòng hoặc lỗi nghiêm trọng có sẵn |
| Bản sao lưu và kế hoạch phục hồi | Đã lưu, có thể sử dụng, người xử lý sẵn sàng | Backup chưa tồn tại hoặc chưa có phương pháp khôi phục |
| Cửa sổ, phê duyệt, liên lạc | Đúng lịch, có người giám sát | Chưa đủ điều kiện vận hành |

Điều kiện này có thể chuyển thành `ansible.builtin.assert`, kiểm tra API giám sát hoặc gate trong pipeline CI/CD. Những điều kiện chưa tự động hóa được vẫn cần người có trách nhiệm xác nhận trước khi triển khai.

## 4. Kết nối và collections trong Ansible Network

Thiết bị mạng thường không vận hành như Linux Server có Python qua SSH. Ansible có các connection plugin thích hợp:

| Kết nối | Sử dụng khi | Ví dụ |
| --- | --- | --- |
| `ansible.netcommon.network_cli` | Thiết bị có CLI qua SSH được network platform plugin hỗ trợ | Router/switch Cisco IOS/IOS XE, một số nền tảng CLI |
| `ansible.netcommon.netconf` | Thiết bị hỗ trợ NETCONF, cấu trúc cấu hình tương ứng | Nhiều thiết bị Junos và nền tảng hỗ trợ NETCONF |
| `ansible.netcommon.httpapi` | Thiết bị/API quản trị qua HTTP(S) phù hợp collection | Một số nền tảng network OS/API |

Module cấu hình và cách lấy facts mang tính **vendor-specific**. Ví dụ `cisco.ios.ios_config`, `cisco.ios.ios_command` và `cisco.ios.ios_facts` thuộc collection `cisco.ios`; thiết bị Junos hoặc Arista EOS dùng collection và module riêng. Không chép lệnh IOS sang nền tảng khác khi chưa xác minh cú pháp, đặc biệt với thao tác rollback.

### 4.1. Inventory ví dụ cho lab Cisco IOS

~~~yaml
# inventories/staging/hosts.yml
---
all:
  children:
    edge_lab:
      hosts:
        edge01.example.invalid:
          ansible_host: 192.0.2.10
      vars:
        ansible_connection: ansible.netcommon.network_cli
        ansible_network_os: cisco.ios.ios
        ansible_user: automation
        ansible_become: true
        ansible_become_method: enable
        # ansible_password và ansible_become_password lấy từ Vault/secret manager
~~~

Địa chỉ `192.0.2.10` và hostname `.invalid` chỉ dùng cho tài liệu; phải thay bằng thiết bị lab được phép. `enable` phụ thuộc chính sách quyền thực tế; không phải thiết bị nào cũng cần hoặc hỗ trợ cùng cơ chế. Nên cấp tài khoản đủ quyền cho chính tác vụ dự kiến, tránh dùng tài khoản chia sẻ quyền rộng.

Phụ thuộc phía controller/Execution Environment:

~~~yaml
# requirements.yml
---
collections:
  - name: ansible.netcommon
  - name: cisco.ios
~~~

~~~bash
ansible-galaxy collection install -r requirements.yml
ansible-doc -t module cisco.ios.ios_command
ansible-doc -t module cisco.ios.ios_config
~~~

Với playbook sản xuất, cần chọn và khóa phiên bản collection đã được kiểm thử trong EE. Thư viện kết nối và các tiện ích controller cũng phải có trong môi trường chạy Ansible; cài collection đơn thuần không tự cấu hình SSH, AAA hoặc giao thức quản trị trên thiết bị.

## 5. Thiết kế post-check: xác nhận cấu hình *và* hoạt động

Sau thay đổi, tối thiểu cần hai tầng kiểm tra:

1. **Configuration check:** lệnh/đối tượng đã được ghi vào đúng interface, VRF, ACL hay routing process chưa? Có vô tình sửa cấu hình ngoài phạm vi không?
2. **Operational check:** interface/neighbor/route/dịch vụ có còn đúng trạng thái kỳ vọng không? Luồng traffic và hệ thống giám sát có cho thấy tác động bất thường không?

Bảng ví dụ:

| Thay đổi | Configuration post-check | Operational post-check |
| --- | --- | --- |
| Đổi description interface | Description mới ở đúng interface | Interface và kết nối quan trọng không suy giảm |
| Đổi VLAN access | VLAN/mode đúng tại cổng, trunk phù hợp | MAC học được, client có kết nối đúng VLAN |
| Thay ACL | Rule đúng thứ tự, áp dụng đúng hướng | Luồng được cho phép còn thông, luồng bị chặn thực sự bị chặn |
| Thay static route | Prefix/next-hop/VRF đúng | Route được chọn và traffic đi qua đúng path |
| Thay BGP neighbor | Neighbor config và policy phù hợp | Session Established, prefix và reachability trong ngưỡng |
| Thay management ACL | ACL đúng scope và địa chỉ | Vẫn quản trị được từ đường chính và đường dự phòng |

Ví dụ tiêu chí định lượng cần quyết định **trước** khi thay:

~~~yaml
# Minh họa dữ liệu kiểm tra tự thiết kế cho pipeline; không phải schema module có sẵn
change_checks:
  required_bgp_neighbors:
    - "192.0.2.1"
    - "192.0.2.2"
  required_routes:
    - "198.51.100.0/24"
  max_new_critical_alerts: 0
  management_ssh_must_remain_reachable: true
~~~

Đây là **mô hình yêu cầu**, chưa phải cấu hình tự động được `ios_command` hiểu trực tiếp. Người triển khai phải viết task thu thập, parse và `assert` hoặc tích hợp API monitoring để đánh giá từng tiêu chí. Không coi việc thấy từ `up` hoặc `Established` ở bất kỳ dòng output nào là bằng chứng đủ cho đúng interface/neighbor.

## 6. Sao lưu và ghi lại bằng chứng thay đổi

Trước khi gửi cấu hình, cần tạo bản sao lưu đáng tin cậy. Với thiết bị IOS và collection hỗ trợ, module `cisco.ios.ios_config` có thể sao lưu cấu hình đang chạy:

~~~yaml
- name: Sao lưu running-config trước thay đổi
  cisco.ios.ios_config:
    backup: true
  register: ios_backup
~~~

Backup được ghi ở phía **controller** hoặc môi trường thực thi của Ansible theo cơ chế của module. Thông tin đường dẫn bản backup có thể được trả trong kết quả task; cần lưu và liên kết với change ID, hostname, thời điểm, version, người phê duyệt và kế hoạch phục hồi.

**Chú ý:** bản sao `running-config` có thể chứa chuỗi nhạy cảm, community, account, key material hoặc giá trị mã hóa/được che tùy nền tảng. Phải kiểm soát quyền truy cập, thời hạn lưu giữ, mã hóa bản backup khi cần và tránh đẩy toàn bộ plaintext lên Git/log. Không mặc định backup do Ansible tạo có thể khôi phục nguyên vẹn trên mọi dòng thiết bị.

Một bộ bằng chứng tốt gồm:

- **Trước:** change ID, danh sách thiết bị, cấu hình liên quan, baseline vận hành, bản backup, thời điểm đo.
- **Trong:** lệnh/cấu hình dự kiến, diff, số host đã xử lý, kết quả từng task, lỗi và người trực.
- **Sau:** cấu hình đã áp dụng, kết quả kiểm tra hoạt động, số liệu monitoring và quyết định duy trì/rollback.
- **Phục hồi:** version hoặc snapshot đã khôi phục, kiểm tra sau phục hồi và trạng thái cuối cùng.

Ghi log cấu trúc và kết quả kiểm tra có chọn lọc; tuyệt đối không xuất mật khẩu quản trị hoặc tệp cấu hình chứa bí mật ra log CI công khai.

## 7. Ví dụ hoàn chỉnh: đổi description trên một interface Cisco IOS

Ta dùng **thay đổi ít ảnh hưởng** là chỉnh description của interface trong một lab. Bản thật có thể cần kiểm tra định tuyến, VLAN hoặc ACL sâu hơn; mẫu này nhấn mạnh cách **kiểm tra trước, áp dụng, kiểm tra sau và thử hoàn nguyên**.

Giả định đã được xác minh trước bằng CLI:

- Thiết bị tương thích `cisco.ios`, giao thức `network_cli` hoạt động.
- Interface `GigabitEthernet1` tồn tại, hiện có description `WAN-PRIMARY-OLD`.
- Mục tiêu mới là `WAN-PRIMARY-NEW`, không đổi IP, shutdown, VLAN hoặc chính sách khác.
- Thiết bị có thể thực thi lệnh `show running-config interface GigabitEthernet1`; cú pháp `show` khác nhau theo IOS/model phải được kiểm tra tại lab.
- Đã có người giám sát và phương án truy cập khác nếu kết nối quản trị gặp sự cố.

### 7.1. Playbook mẫu

~~~yaml
# playbooks/change-interface.yml
---
- name: Pre-check, đổi description và xác minh
  hosts: edge_lab
  gather_facts: false
  serial: 1
  any_errors_fatal: true

  vars:
    managed_interface: GigabitEthernet1
    expected_old_description: WAN-PRIMARY-OLD
    desired_description: WAN-PRIMARY-NEW

  tasks:
    - name: Đọc cấu hình và trạng thái interface trước thay đổi
      cisco.ios.ios_command:
        commands:
          - "show running-config interface {{ managed_interface }}"
          - "show ip interface brief"
      register: before_state

    - name: Dừng nếu trạng thái trước khác kế hoạch
      ansible.builtin.assert:
        that:
          - >-
            ("description " ~ expected_old_description) in before_state.stdout[0]
          - managed_interface in before_state.stdout[1]
        fail_msg: "Baseline interface không khớp, dừng để kiểm tra drift"

    - name: Sao lưu running-config trước khi ghi
      cisco.ios.ios_config:
        backup: true
      register: before_backup
      when: not ansible_check_mode

    - name: Áp dụng, post-check và phục hồi nếu cần
      when: not ansible_check_mode
      block:
        - name: Cập nhật description interface
          cisco.ios.ios_config:
            parents: "interface {{ managed_interface }}"
            lines:
              - "description {{ desired_description }}"
            match: line

        - name: Đọc lại cấu hình và trạng thái interface
          cisco.ios.ios_command:
            commands:
              - "show running-config interface {{ managed_interface }}"
              - "show ip interface brief"
          register: after_state

        - name: Xác nhận description đích và interface còn được liệt kê
          ansible.builtin.assert:
            that:
              - >-
                ("description " ~ desired_description) in after_state.stdout[0]
              - managed_interface in after_state.stdout[1]
            fail_msg: "Post-check không đạt; yêu cầu phục hồi"

      rescue:
        - name: Đảo ngược thay đổi description theo baseline đã xác minh
          cisco.ios.ios_config:
            parents: "interface {{ managed_interface }}"
            lines:
              - "description {{ expected_old_description }}"
            match: line

        - name: Đọc lại cấu hình sau phục hồi
          cisco.ios.ios_command:
            commands:
              - "show running-config interface {{ managed_interface }}"
          register: restored_state

        - name: Xác nhận description cũ đã trở lại
          ansible.builtin.assert:
            that:
              - >-
                ("description " ~ expected_old_description) in restored_state.stdout[0]
            fail_msg: "Phục hồi chưa được xác nhận; cần can thiệp trực tiếp"

        - name: Báo thất bại để dừng rollout dù đã phục hồi
          ansible.builtin.fail:
            msg: "Post-check lỗi; đã thử phục hồi description và dừng rollout"
~~~

Lệnh xem trước phạm vi và cú pháp:

~~~bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/change-interface.yml --list-hosts

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/change-interface.yml --syntax-check

# Check mode chỉ đọc baseline trong mẫu này; block ghi cấu hình bị bỏ qua
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/change-interface.yml --check
~~~

Chỉ khi đã xác nhận mọi điều kiện và dùng inventory lab được phép, chạy playbook thông thường từ môi trường Ansible có nguồn credentials phù hợp.

### 7.2. Vì sao mẫu được chia như vậy?

1. **Đọc và so baseline trước:** chỉ cho phép chạy nếu description cũ đúng giả định. Nếu ai đó đã thay giao diện, playbook dừng để tránh ghi đè drift chưa hiểu rõ.
2. **Backup trước apply:** giữ bằng chứng để tham khảo và phục hồi. Backup không tự được áp dụng khi lỗi.
3. **`serial: 1`:** xử lý tuần tự từng thiết bị; giới hạn ảnh hưởng khi một host gặp vấn đề.
4. **Áp dụng bằng `ios_config`:** ghi đúng nhánh interface và một dòng description, tránh sử dụng `shell` với chuỗi lệnh chung.
5. **Post-check rõ ràng:** xác minh mô tả mới có mặt. Lệnh `show ip interface brief` cung cấp quan sát bổ sung, nhưng phép assert trong bài **chỉ xác minh interface được liệt kê**, chưa chứng minh trạng thái line protocol hay reachability.
6. **`block/rescue`:** nếu task trong block báo `failed`, Ansible thử gửi lệnh đảo ngược rồi kiểm tra lại cấu hình.
7. **`ansible.builtin.fail` trong rescue:** dù phục hồi xong, playbook vẫn được đánh dấu thất bại để những thiết bị tiếp theo không tiếp tục triển khai mà không có đánh giá nguyên nhân.

**Các giới hạn cần hiểu chính xác:**

- Mẫu giả định description cũ **đã biết chính xác**. Nếu interface vốn không có description, rollback tương ứng có thể là `no description`; không được áp dụng mặc định `WAN-PRIMARY-OLD` lên mọi thiết bị.
- Tìm chuỗi trong output `show` chỉ phù hợp mục tiêu minh họa. Trong hệ thống thật, nên phân tích cấu trúc dòng cấu hình/thu thập resource facts và kiểm tra đúng interface, tránh khớp nhầm substring.
- `rescue` chỉ hữu ích khi Ansible còn thực thi được các task phục hồi. Mất kết nối quản trị có thể khiến task không thể chạy hoặc lỗi unreachable không đi qua `rescue` theo cách lỗi task thông thường.
- `ios_config` ở ví dụ thay **running-config**. Việc ghi vào startup-config là quyết định riêng sau post-check, không nên tự lưu một trạng thái chưa được xác minh. Đồng thời, khôi phục running-config không tự hoàn nguyên dữ liệu traffic đã mất.
- `--check` trong mẫu này **không chạy block apply/post-check**, vì điều kiện `not ansible_check_mode`. Đây là phép kiểm tra sơ bộ, không phải mô phỏng đầy đủ. Hỗ trợ check/diff thực tế còn phụ thuộc module và phiên bản collection.

## 8. Từ mô tả interface đến post-check mạng thật

Khi thay đổi ảnh hưởng traffic, post-check nên có **cổng kiểm soát nghiệp vụ và topology** thay cho kiểm tra chuỗi đơn giản.

Ví dụ với thay đổi BGP, định nghĩa mục tiêu:

~~~text
Pre-check:
  neighbor A: Established
  neighbor B: Established
  prefix P: có trong routing table
  management SSH: truy cập được
  failover path: đạt

Apply:
  thay policy đúng neighbor/AFI

Post-check:
  neighbor A/B: Established sau thời gian hội tụ cho phép
  prefix P: xuất hiện trong đúng VRF với next-hop phù hợp
  probe từ client/network monitoring: đạt
  critical alerts mới: không có
~~~

Để tự động hóa, cần chọn công cụ đọc dữ liệu đáng tin:

- Dùng module `*_facts` và các resource module khi nền tảng hỗ trợ structured facts phù hợp.
- Với CLI `show`, sử dụng parser có kiểm thử hoặc biểu thức khớp cụ thể cho từng OS/firmware, không dựa vào từ khóa xuất hiện bất kỳ đâu trong output.
- Dùng API/telemetry từ hệ thống quan sát để kiểm tra từ nhiều điểm mạng và phát hiện lỗi ngoài tầm nhìn của router.
- Dùng `retries` và `delay` có giới hạn cho trạng thái cần hội tụ; không đợi vô hạn khi giao thức không lên.
- Định nghĩa rõ **ngưỡng được phép** và loại trừ trường hợp đo sai do nhiễu, mất monitoring hoặc counter đang reset.

Một thiết kế có thể chấp nhận BGP hội tụ trong một khoảng thời gian đã định nhưng phải dừng ngay nếu mất đường quản trị hoặc một tuyến trọng yếu. Với ACL, phải có cả kiểm tra traffic **được phép** và traffic **bị chặn** ở đúng điểm quan sát.

## 9. Ba cách phục hồi cấu hình mạng

| Phương án | Khi phù hợp | Ưu điểm | Rủi ro/giới hạn |
| --- | --- | --- | --- |
| **Lệnh đảo ngược** | Thay đổi nhỏ, có baseline chính xác | Nhanh, phạm vi hẹp | Cần giữ phiên CLI; có thể không đủ cho thay đổi phức tạp |
| **Khôi phục từ snapshot/backup** | Thay đổi nhiều dòng, cần trở lại cấu hình đã biết | Có điểm tham chiếu rõ | Cú pháp restore khác theo nền tảng; backup có thể chứa dữ liệu cũ hoặc phụ thuộc phiên bản OS |
| **Commit confirmed / rollback bản địa** | Thiết bị hỗ trợ transaction và tự quay lui khi chưa xác nhận | Giảm rủi ro tự khóa kết nối quản trị | Không phải OS nào cũng hỗ trợ; cần kiểm tra thời hạn, checkpoint và hành vi commit trên đúng model |

### 9.1. Lệnh đảo ngược theo đúng baseline

Ví dụ đã đổi `description WAN-PRIMARY-OLD` thành `description WAN-PRIMARY-NEW` thì lệnh đảo ngược phù hợp là đặt lại giá trị cũ tại **chính interface đó**. Nếu thay ACL, không thể mặc định chỉ chạy `no ip access-group ...`: còn phải xét thứ tự rule, attachment và chính sách an ninh hiện hành.

Lệnh đảo ngược phải được **soạn và thử trong lab trước**. Thay đổi càng rộng, càng cần rollback script hoặc cách khôi phục do nền tảng hỗ trợ với cơ chế xác nhận.

### 9.2. Khôi phục bằng backup

Ansible tạo backup nhưng **không tự biết cách phục hồi an toàn** từ một tệp snapshot tùy ý. Với IOS, cơ chế lưu `running-config`, `startup-config`, archive/replace có giới hạn và cú pháp riêng theo phiên bản. Không nạp toàn bộ bản sao bằng cách nối các dòng `configure terminal` mà chưa kiểm tra khả năng thay thế/xóa lệnh cũ.

Quy trình tổng quát:

1. Xác định snapshot đúng của thiết bị, thời điểm và change ID.
2. Chọn cách restore được nhà sản xuất hỗ trợ; thử trên thiết bị cùng platform và phiên bản OS.
3. Xác định tác động đến quản trị, giao thức định tuyến, ACL, user và những thay đổi độc lập diễn ra sau snapshot.
4. Khôi phục qua đường còn hoạt động hoặc OOB/console; bảo đảm có người trực.
5. Kiểm tra lại cấu hình **và** mạng sau restore. Chỉ xác nhận hoàn tất khi tiêu chí sức khỏe đã phục hồi.

### 9.3. Commit confirmed và phương án cứu hộ

Một số nền tảng như Junos có cơ chế **commit confirmed**: nếu cấu hình chưa được xác nhận trong khoảng thời gian quy định, thiết bị có thể tự động quay về trạng thái trước đó. Đây là giải pháp hữu ích khi sửa management plane. Nhưng không được suy ra thiết bị IOS, NX-OS hoặc mọi router đều có cơ chế tương đương.

Ngay cả khi thiết bị có rollback bản địa, vẫn cần kiểm tra tuyến quản trị dự phòng, console hoặc out-of-band, bởi sự cố phần cứng, firmware, mạng trung gian và lỗi AAA có thể vượt ngoài khả năng xử lý bằng playbook.

## 10. Kết quả kiểm tra là gate của rollout

Không nên triển khai 50 thiết bị rồi mới nhìn dashboard. Một quy trình an toàn thường có:

~~~text
1. Lab / thiết bị mô phỏng
2. Một thiết bị canary ít rủi ro
3. Kiểm tra cấu hình + tuyến/traffic + giám sát
4. Một nhóm nhỏ thiết bị
5. Kiểm tra lần nữa
6. Mở rộng rollout theo kế hoạch đã được duyệt
~~~

Với Ansible:

- `serial: 1` hoặc batch cố định giảm số thiết bị thay đổi đồng thời.
- `any_errors_fatal: true` giúp dừng các batch còn lại khi lỗi task không được xử lý thành công; nếu `rescue` nuốt lỗi, phải phát tín hiệu fail rõ ràng khi post-check không đạt.
- `--limit` thu hẹp phạm vi, `--list-hosts` xác minh thiết bị mục tiêu trước khi chạy.
- Các task chỉ đọc trạng thái nên chạy trước; các task cấu hình nằm sau gate.
- Rollback là một nhánh có điều kiện, **không phải cam kết** rằng Ansible sẽ luôn sửa được thiết bị mất kết nối.

Thiết kế có HA cần biết cặp thiết bị nào không được cập nhật cùng lúc. `serial: 1` chỉ giới hạn số host trong batch, chưa đủ thay thế thông tin topology, thứ tự role active/standby hoặc drain traffic.

## 11. Khi nào lưu cấu hình vào bộ nhớ bền vững?

Trên nhiều thiết bị IOS có khác biệt giữa:

- **Running configuration:** trạng thái đang hoạt động.
- **Startup configuration:** trạng thái dùng sau reboot.

Nếu ghi startup quá sớm, bản cấu hình lỗi có thể tồn tại sau khi reboot; nếu không lưu sau khi xác nhận, thay đổi tốt có thể mất khi thiết bị khởi động lại. Cần quy định rõ **điểm lưu cấu hình** trong kế hoạch thay đổi.

Với IOS, `cisco.ios.ios_config` có tham số `save_when` để điều khiển việc lưu tùy điều kiện:

~~~yaml
# Ví dụ sử dụng trong một bước riêng, sau khi kiểm tra đã đạt
- name: Lưu cấu hình đã được phê duyệt trên IOS
  cisco.ios.ios_config:
    save_when: modified
~~~

`save_when: modified` có thể lưu running-config khi nó khác startup-config, kể cả chênh lệch từ thay đổi độc lập trước đó. Vì vậy phải kiểm soát drift, lịch thay đổi khác và chính sách quản trị cấu hình trước khi dùng. Lệnh mẫu này không nằm trong playbook `block/rescue` ở mục 7 để tránh việc vô tình lưu một thay đổi chưa qua kiểm tra vận hành.

## 12. Check mode, diff mode và những bằng chứng chưa đủ

### 12.1. Kiểm tra cú pháp và danh sách thiết bị

~~~bash
ansible-playbook -i inventories/staging/hosts.yml playbooks/change-interface.yml \
  --syntax-check
ansible-playbook -i inventories/staging/hosts.yml playbooks/change-interface.yml \
  --list-hosts
~~~

Các lệnh trên giúp giảm lỗi sơ đẳng, nhưng không chứng minh kết nối được thiết bị hoặc mạng sẽ hội tụ.

### 12.2. `--check` và `--diff`

~~~bash
ansible-playbook -i inventories/staging/hosts.yml playbooks/change-interface.yml \
  --check --diff
~~~

Support cho check/diff mode khác nhau giữa module, OS và kiểu cấu hình. Một số network resource module có khả năng dự đoán thay đổi từ trạng thái đang có; lệnh CLI khác có thể không mô phỏng chính xác. Trong ví dụ mục 7, điều kiện `not ansible_check_mode` bỏ qua toàn bộ apply/postcheck, nên không được coi lần chạy `--check` là kiểm thử rollback.

Ngoài ra, output diff cấu hình mạng có thể chứa dòng nhạy cảm. Hãy bảo vệ artifact/log và chỉ xuất các trường cần kiểm tra. Với lệnh cấu hình có nguy cơ cắt kết nối, thử ở lab/canary với đường cứu hộ vẫn là bắt buộc.

### 12.3. Phân biệt kết quả Ansible và sức khỏe mạng

| Tín hiệu | Có thể kết luận | Không đủ để kết luận |
| --- | --- | --- |
| Task `ios_config` thành công | Thiết bị chấp nhận bước cấu hình theo module | Giao thức/traffic đã đúng |
| Diff khớp dự kiến | Dòng cấu hình liên quan có thay đổi | Không có lỗi tác động ngoài phạm vi |
| Interface hiển thị `up` | Lớp liên kết vật lý/logic báo hoạt động | Ứng dụng end-to-end không lỗi |
| BGP neighbor Established | Quan hệ BGP đã thiết lập | Tất cả prefix/policy và đường truyền ứng dụng đều đúng |
| Ping từ controller đạt | Một đường ICMP thông đến đích | Mọi luồng từ client và mọi VRF đều hoạt động |
| Rollback task báo thành công | Lệnh phục hồi được Ansible thực thi | Toàn bộ trạng thái đã trở về như trước |

## 13. Xử lý sự cố khi pre/post-check hoặc rollback thất bại

| Biểu hiện | Khả năng nguyên nhân | Cách tiếp cận |
| --- | --- | --- |
| Không kết nối `network_cli` | SSH, AAA, ACL, inventory, quyền enable, host key | Kiểm tra đúng mạng quản trị, tài khoản, quyền, và đường OOB |
| «Could not resolve module/action» | Collection/FQCN sai hoặc thiếu trong EE | Xem `requirements.yml`, `ansible-galaxy collection list`, `ansible-doc` |
| Pre-check báo drift | Cấu hình khác baseline trong change request | Dừng, xác minh trạng thái thật và chỉnh kế hoạch |
| Lệnh `show` bị từ chối | Sai cú pháp với model/IOS version hoặc thiếu quyền | Thử đọc trên lab, đối chiếu CLI chính xác |
| Cấu hình ghi thành công nhưng post-check không đạt | Ngữ nghĩa cấu hình, delay hội tụ, phụ thuộc mạng, parser sai | Kiểm tra trạng thái cụ thể và ngưỡng hội tụ, dừng rollout |
| Thiết bị unreachable sau thay đổi | Management path bị ảnh hưởng | Kích hoạt OOB/console hoặc cơ chế rollback bản địa |
| `rescue` không phục hồi | CLI mất, lỗi không kích hoạt rescue, rollback command sai | Xử lý thủ công theo runbook; xác minh lại toàn bộ trạng thái |
| Backup không sử dụng được | Sai snapshot, sai platform/OS, thông tin khôi phục thiếu | Kiểm tra metadata, thử restore được hỗ trợ trước khi tin cậy |
| Sau reboot cấu hình trở lại cũ | Chưa lưu startup-config | Kiểm tra quy trình save sau post-check |
| Sau rollback route vẫn sai | Đã đổi trạng thái động hoặc restore chưa toàn diện | Kiểm tra neighbor, route, FIB, traffic và những thay đổi đồng thời |

**Điều tra theo chứng cứ:** xác định device, thời điểm, lệnh/đối tượng, kết quả pre-check, post-check, diff và đường phục hồi. Tránh sửa thủ công để «cho nhanh» rồi không cập nhật playbook hoặc nguồn cấu hình, bởi thao tác đó tạo drift và khiến lần chạy sau khó dự đoán.

## 14. Áp dụng cho hệ thống nhiều thiết bị

Giả sử đội mạng chuẩn bị thay ACL quản trị trên 12 switch ở ba địa điểm. Có hai nguy cơ: ACL mới có thể khóa chính phiên SSH mà Ansible đang dùng; cùng lúc thay tất cả switch có thể khiến đội vận hành mất đường cứu hộ.

Một kế hoạch phù hợp:

1. Chốt nguồn sự thật của ACL cũ/mới, tập IP quản trị hợp lệ và đường OOB. Kiểm tra syntax và thứ tự rule trên lab.
2. Thu thập pre-check từng switch: ACL hiện hành, quyền quản trị, kết nối từ controller và từ mạng cứu hộ, cảnh báo hoạt động.
3. Sao lưu running-config cùng change ID; xác minh có thể khôi phục theo cơ chế được OS hỗ trợ.
4. Thực thi canary trên một switch có đường console/OOB sẵn sàng. Nếu thiết bị hỗ trợ confirmed commit/timer rollback, dùng cơ chế đó theo runbook đã kiểm thử.
5. Sau apply, kiểm tra cả khả năng SSH từ IP cho phép và khả năng ngăn truy cập từ IP không cho phép; xác nhận telemetry và các dịch vụ đi qua switch vẫn hoạt động.
6. Nếu đạt, triển khai theo batch đã xét topology/HA; nếu không đạt, dừng và phục hồi. Ghi lại trạng thái cuối của từng switch.
7. Chỉ lưu cấu hình bền vững sau kiểm tra và theo chính sách vận hành. Review bằng chứng, cập nhật source of truth và kết thúc change.

Vì cấu hình mạng có thể tác động trên diện rộng ngay tức thì, **bản backup, kịch bản rollback và người có khả năng xử lý qua OOB** cần sẵn sàng trước lần apply đầu tiên.

## 15. Bài tập thực hành

1. **Viết bộ tiêu chí:** chọn một thay đổi VLAN access hoặc interface description; liệt kê ít nhất năm pre-check và năm post-check, phân biệt cấu hình với trạng thái hoạt động.
2. **Thử gate baseline:** trên router/switch lab, cố ý đặt description khác `expected_old_description` rồi chạy phần pre-check của playbook. Xác nhận playbook dừng trước apply.
3. **Chạy rollback logic:** trên thiết bị giả lập hoặc lab có OOB, tạo một điều kiện post-check thử nghiệm không đạt và quan sát `block/rescue`. Xác minh playbook được đánh dấu thất bại dù lệnh đảo ngược chạy được.
4. **Xây dựng backup metadata:** xác định nơi lưu snapshot, hostname, timestamp, change ID, checksum và chính sách truy cập để có thể truy vết mà không lộ secret.
5. **Kiểm tra định tuyến:** thay một thuộc tính route ở lab; lập điều kiện kiểm tra route/neighbor từ structured facts hoặc parser phù hợp với platform. Thêm timeout và ngưỡng hội tụ.
6. **Thiết kế rollout:** với một cặp thiết bị HA và sáu switch access, xây thứ tự canary/batch, điều kiện dừng và quy trình rollback khi mất kết nối quản trị.
7. **Phân tích giới hạn:** giải thích tại sao `--syntax-check`, `--check --diff`, task `changed: true` và `rescue` riêng lẻ đều chưa đủ để tuyên bố thay đổi mạng an toàn.

## 16. Tự kiểm tra kiến thức

**Hỏi:** Tại sao cần pre-check ngay cả khi đã có một playbook Ansible idempotent?

**Đáp:** Idempotency giúp hội tụ về trạng thái mong muốn, nhưng không chứng minh thiết bị đang có baseline đúng kế hoạch hoặc mạng đủ khỏe để thay. Pre-check bảo vệ trước drift, nhầm đối tượng và sự cố có sẵn.

**Hỏi:** Có thể lấy post-check bằng cách chỉ so cấu hình trước/sau không?

**Đáp:** Không đủ. Một cấu hình hợp lệ có thể gây mất route, neighbor, VLAN hoặc traffic. Post-check cần kiểm tra trạng thái vận hành và luồng quan trọng từ các điểm quan sát thích hợp.

**Hỏi:** Có backup thì `rescue` luôn khôi phục được cấu hình?

**Đáp:** Không. Backup chỉ là dữ liệu tham chiếu; phục hồi cần cơ chế phù hợp thiết bị và kết nối quản trị còn hoạt động. Trường hợp mất kết nối có thể cần OOB, console hoặc rollback bản địa.

**Hỏi:** Vì sao cần `any_errors_fatal: true` và vẫn gọi `fail` sau khi rollback thành công?

**Đáp:** `rescue` xử lý lỗi ban đầu có thể khiến play tiếp tục. Gọi `fail` tạo kết quả thất bại rõ ràng để dừng rollout và yêu cầu đánh giá nguyên nhân.

**Hỏi:** Khi nào nên lưu running-config vào startup-config?

**Đáp:** Khi thay đổi đã qua kiểm tra và được phép ghi bền vững theo chính sách. Lưu sớm có thể lưu cấu hình lỗi; lưu muộn hoặc quên lưu có thể mất thay đổi sau reboot.

**Ghi nhớ:** Một thay đổi mạng đáng tin cậy phải có **baseline đúng trước thay đổi**, **cấu hình đích rõ ràng**, **post-check chứng minh hoạt động**, **đường phục hồi đã kiểm thử** và **quy trình dừng/ghi nhận khi có lỗi**. Ansible giúp thực hiện các bước nhất quán trên nhiều thiết bị, nhưng cần kết hợp hiểu biết topology, quản trị truy cập, monitoring và cơ chế rollback thật của từng nền tảng.
