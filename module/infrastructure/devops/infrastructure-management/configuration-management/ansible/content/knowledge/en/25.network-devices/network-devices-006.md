# Đánh giá trạng thái `merged`, `replaced` hoặc `overridden` theo module

## 1. Tại sao phải đánh giá đúng trạng thái trước khi cấu hình thiết bị mạng?

Trong Ansible, **network resource module** là module quản lý một *loại tài nguyên có cấu trúc* trên thiết bị mạng: interface, địa chỉ IP trên interface, VLAN, VRF, NTP, BGP... Thay vì đẩy một chuỗi lệnh CLI không biết cấu hình hiện tại, các module này đọc trạng thái hiện có, so sánh với dữ liệu `config` và tính ra các thay đổi cần thiết. Phần lớn triển khai của các module này cung cấp tham số **`state`** với ba chế độ đáng chú ý: `merged`, `replaced`, `overridden`.

Ba từ này không chỉ là cách viết khác nhau của 'áp dụng cấu hình': chúng xác định **phạm vi dữ liệu cũ được giữ lại hoặc bị loại bỏ**. Chọn sai trạng thái có thể xóa mô tả cổng, đưa tốc độ cổng về mặc định hoặc thậm chí làm gián đoạn đường quản trị thiết bị.

Sau bài học, bạn có thể:

- Đọc `config` theo **schema cụ thể của từng module**, nhận biết module quản lý danh sách đối tượng hay một cấu hình toàn cục.
- Dự đoán khác biệt giữa `merged`, `replaced`, `overridden` trên cùng một cấu hình đang chạy.
- Hiểu lý do `overridden` có thể tác động tới cổng quản trị dù cổng đó **không nằm trong danh sách `config`**.
- Dùng `gathered`, `rendered`, `parsed`, `before`/`after`/`commands`, check mode và bản sao lưu để đánh giá kế hoạch thay đổi.
- Xây dựng quy trình chọn module, kiểm thử và triển khai nhiều thiết bị an toàn, nhất quán.

> **Quy tắc quan trọng:** Ý nghĩa tổng quát của `state` được Ansible chuẩn hóa, nhưng phạm vi tài nguyên, default, cách xóa hoặc khôi phục thuộc tính **phụ thuộc từng resource module, hệ điều hành, nền tảng và phiên bản collection**. Không lấy kết quả của một module để suy ra kết quả của module khác.

## 2. Hiểu ranh giới mà resource module quản lý

Một interface có nhiều lớp cấu hình khác nhau. Chẳng hạn trên Cisco IOS, các nhóm thuộc tính có thể được quản lý bằng các module riêng:

| Resource module | Ví dụ dữ liệu module quản lý | Hệ quả khi chọn `state` |
|---|---|---|
| `cisco.ios.ios_interfaces` | `description`, `enabled`, `speed`, `duplex`, một số thuộc tính interface | Đánh giá trong phạm vi **thuộc tính interface** được module hỗ trợ |
| `cisco.ios.ios_l2_interfaces` | Đặc tính Layer 2 của interface (ví dụ cấu hình switchport) | Tác động đến tài nguyên L2, không có nghĩa toàn bộ cấu hình L3 của cổng bị thay thế |
| `cisco.ios.ios_l3_interfaces` | Địa chỉ IPv4/IPv6 của interface | Với `replaced`, địa chỉ cũ trên interface được nêu có thể bị loại bỏ nếu không còn trong `config` |
| `cisco.ios.ios_vlans` | Các VLAN, được xác định bằng `vlan_id` | `overridden` có thể làm thay đổi/xóa cấu hình của những VLAN không xuất hiện trong dữ liệu mong muốn, theo hành vi module |
| `cisco.ios.ios_ntp_global` | Cấu hình NTP toàn cục của thiết bị | Tài liệu module nêu rõ **`replaced` và `overridden` có hành vi giống nhau** |

Hai loại mô hình thường gặp:

```yaml
# Mô hình nhiều đối tượng: config là list các interface định danh bởi name
config:
  - name: GigabitEthernet2
    description: Uplink-web
  - name: GigabitEthernet3
    description: Uplink-app
```

```yaml
# Mô hình cấu hình toàn cục: config là dict
config:
  logging: true
  servers:
    - server: 192.0.2.123
```

Đoạn thứ hai minh họa các tham số thuộc schema của **`cisco.ios.ios_ntp_global`**; địa chỉ `192.0.2.123` chỉ dùng để trình bày, cần thay bằng NTP server thực nếu vận hành. **Không có quy tắc rằng mọi module đều dùng `config` là list**. Đọc `ansible-doc <FQCN>` và trang tài liệu module để xác minh kiểu dữ liệu, danh sách trạng thái hỗ trợ và tác động của từng trường.

Những module tài nguyên chạy thông qua connection phù hợp của thiết bị mạng; chúng thường thực thi logic trên **Ansible controller**, không cài Python trên router/switch. Nếu dùng `cisco.ios.*`, Ansible controller cần cài collection `cisco.ios` và thường cần `ansible.netcommon` cho `network_cli`.

## 3. So sánh ba trạng thái ở mức nguyên tắc

| Trạng thái | Phần được khai báo trong `config` | Phần hiện có không được khai báo | Khi nên chọn |
|---|---|---|---|
| `merged` | Bổ sung/cập nhật các giá trị được cung cấp | Thường **giữ** các giá trị còn lại trong tài nguyên | Bổ sung cấu hình có kiểm soát, không muốn quản lý toàn bộ đối tượng |
| `replaced` | Đưa các đối tượng/phần cấu hình **được chỉ định** về dạng mong muốn theo schema module | Những trường cũ trong đối tượng đã chọn có thể bị khôi phục mặc định; các đối tượng khác thường không bị đụng tới | Muốn Ansible quản lý đầy đủ các thuộc tính trong **một tập đối tượng xác định** |
| `overridden` | Xem dữ liệu cung cấp như cấu hình mong muốn cho **toàn bộ phạm vi tài nguyên** module quản lý | Các đối tượng/thuộc tính ngoài danh sách có thể bị xóa, vô hiệu hóa hoặc trả về mặc định | Đã kiểm kê **toàn bộ** tài nguyên thuộc phạm vi module và muốn loại bỏ drift có chủ đích |

Sơ đồ phạm vi tác động thường gặp:

```mermaid
flowchart LR
  A[Current resource state] --> B{state}
  D[Desired config] --> B
  B -->|merged| E[Cập nhật trường được khai báo]
  B -->|replaced| F[Đưa đối tượng được liệt kê về cấu hình yêu cầu]
  B -->|overridden| G[Đồng bộ toàn bộ resource scope]
  G --> H[Đối tượng ngoài config cũng có thể bị thay đổi]
```

**Không hiểu `replaced` là xóa toàn bộ running-config của thiết bị**. Đối tượng bị thay thế là resource theo định nghĩa module; ví dụ `ios_interfaces` không tự quản lý toàn bộ địa chỉ IP hay chính sách định tuyến. Tương tự, `overridden` không có nghĩa ghi đè mọi chức năng trên switch: nó ghi đè **phần tài nguyên do module quản lý**, nhưng phần đó có thể rất quan trọng cho kết nối.

Ngoài ba trạng thái trên, nhiều module còn hỗ trợ:

- `gathered`: đọc cấu hình resource đang có thành dữ liệu có cấu trúc, **không thay đổi thiết bị**.
- `rendered`: biên dịch dữ liệu `config` thành lệnh theo cú pháp thiết bị, **có thể làm offline**, không cần kết nối tới thiết bị.
- `parsed`: phân tích cấu hình native đầu vào thành dữ liệu có cấu trúc, **không truy cập thiết bị**.
- `deleted`: xóa phần cấu hình thuộc phạm vi resource, trả một số thuộc tính về mặc định; tính chất cụ thể tùy module.

Không phải module nào cũng hỗ trợ mọi trạng thái. Một số module có trạng thái khác như `purged`; phải xem lựa chọn `state` ở tài liệu module cụ thể.

## 4. Ví dụ có thể suy luận: interface trước khi áp dụng Ansible

Giả sử đang làm việc trên **Cisco IOS trong lab**, có ba interface. Lệnh CLI bên dưới là trạng thái khởi đầu *minh họa*, chưa phản ánh mọi thuộc tính thiết bị:

```text
interface GigabitEthernet1
 description MANAGEMENT - do not touch
 no shutdown
!
interface GigabitEthernet2
 description Legacy web uplink
 speed 100
 shutdown
!
interface GigabitEthernet3
 description Existing backup link
 no shutdown
```

Giả sử thay đổi đã được duyệt chỉ yêu cầu `GigabitEthernet2` có mô tả mới và được mở về mặt quản trị:

```yaml
# Dữ liệu mong muốn, cùng schema của cisco.ios.ios_interfaces
config:
  - name: GigabitEthernet2
    description: Managed web uplink
    enabled: true
```

`GigabitEthernet1` là cổng quản trị; `GigabitEthernet3` là cổng dự phòng. Cấu hình mong muốn **không nói gì về tốc độ trên GigabitEthernet2**. Đây là điểm sẽ giúp phân biệt `merged` và `replaced`.

### 4.1. `merged`: thay đổi trường được khai báo

```yaml
- name: Gộp cấu hình interface được yêu cầu
  cisco.ios.ios_interfaces:
    config:
      - name: GigabitEthernet2
        description: Managed web uplink
        enabled: true
    state: merged
```

Về nguyên tắc, Ansible sẽ cập nhật description và bỏ trạng thái `shutdown` cho `GigabitEthernet2`. Lệnh `speed 100` đang có **được giữ**, vì không có yêu cầu về `speed` trong `config`. `GigabitEthernet1` và `GigabitEthernet3` không phải đối tượng được điều chỉnh.

### 4.2. `replaced`: thay thế cấu hình thuộc phạm vi của interface được liệt kê

```yaml
- name: Thay thế thuộc tính interface được chỉ định
  cisco.ios.ios_interfaces:
    config:
      - name: GigabitEthernet2
        description: Managed web uplink
        enabled: true
    state: replaced
```

`GigabitEthernet2` sẽ được đồng bộ các thuộc tính `ios_interfaces` quản lý theo dữ liệu mới. Giá trị `speed 100` cũ **có thể được loại bỏ/khôi phục về mặc định**, vì không còn được nêu trong trạng thái mong muốn. Hai interface không được liệt kê vẫn nằm ngoài phạm vi thay thế thông thường.

Tại sao dùng từ 'có thể'? Chính xác lệnh thay đổi phụ thuộc phần cấu hình hiện có được module parse, chính sách default và model nền tảng. Trên một số loại cổng, lệnh thiết lập tốc độ còn bị ràng buộc bởi model thiết bị và tính năng auto-negotiation. Không suy luận lệnh CLI cụ thể khi chưa kiểm tra module và thiết bị.

### 4.3. `overridden`: dữ liệu đầu vào phải bao phủ toàn bộ phạm vi

```yaml
# Ví dụ PHÂN TÍCH trên lab, KHÔNG chạy nguyên trạng trên mạng đang sử dụng.
- name: Đồng bộ toàn bộ trạng thái interface trong phạm vi module
  cisco.ios.ios_interfaces:
    config:
      - name: GigabitEthernet1
        description: MANAGEMENT - do not touch
        enabled: true
      - name: GigabitEthernet2
        description: Managed web uplink
        enabled: true
      - name: GigabitEthernet3
        description: Existing backup link
        enabled: true
    state: overridden
```

Không được hiểu rằng chỉ ba interface ở ví dụ trên tồn tại thật. Trên switch có thêm hàng chục interface, loopback và SVI, `overridden` của `ios_interfaces` có thể đưa **những interface không xuất hiện trong danh sách** về trạng thái không mong muốn. Ví dụ chính thức của `cisco.ios.ios_interfaces` cho thấy các interface không được đưa vào `config` có thể nhận lệnh `shutdown`; điều này đủ làm mất kết nối giám sát hoặc quản trị dù interface không được 'xóa' hoàn toàn.

Nếu thực sự muốn dùng `overridden`, phải **lấy cấu hình hiện tại của toàn bộ resource scope**, tạo danh sách mong muốn đầy đủ theo thiết bị, nhận diện cổng quản trị, uplink, loopback, SVI quan trọng và kiểm chứng kế hoạch trên lab/đường điều khiển độc lập. Đừng xem danh sách ba interface trong tài liệu là cấu hình hoàn chỉnh cho một switch thật.

### 4.4. Bảng so sánh hậu quả dự kiến

| Thành phần của trạng thái trước | `merged` với một interface | `replaced` với một interface | `overridden` với danh sách không đầy đủ |
|---|---|---|---|
| `Gi2.description` cũ | Đổi thành `Managed web uplink` | Đổi thành `Managed web uplink` | Đổi thành `Managed web uplink` |
| `Gi2.shutdown` | Chuyển thành enabled | Chuyển thành enabled | Chuyển thành enabled nếu khai báo `enabled: true` |
| `Gi2.speed 100` không được khai báo | Giữ nguyên | Có thể trở về mặc định | Có thể trở về mặc định |
| `Gi1` quản trị không nằm trong input | Giữ nguyên | Giữ nguyên | **Có thể bị ảnh hưởng; nguy cơ mất phiên điều khiển** |
| `Gi3` dự phòng không nằm trong input | Giữ nguyên | Giữ nguyên | **Có thể bị ảnh hưởng** |

Bảng giả định cùng trạng thái ban đầu, cùng module và input chỉ liệt kê `GigabitEthernet2` để so sánh **phạm vi**. Tác động thực tế khi `overridden` phải được xác định bằng model và output của phiên bản module trên thiết bị. Mục 4.3 đưa thêm `Gi1` và `Gi3` nhằm minh họa việc **cần bảo toàn các interface quan trọng trong toàn bộ danh sách mong muốn**, chứ không phải bảo đảm đã bao phủ mọi interface của một thiết bị thực.

## 5. Vì sao cùng `state` lại khác nhau giữa các module?

### 5.1. `ios_interfaces` khác `ios_l3_interfaces`

Các dữ liệu `description`, `enabled`, `speed` thuộc resource quản lý bởi `cisco.ios.ios_interfaces`. Địa chỉ IPv4/IPv6 của cổng được quản lý bằng `cisco.ios.ios_l3_interfaces`. Vì vậy, nếu `ios_interfaces` chạy với `replaced` và trong `config` không có trường địa chỉ IP, **đừng suy ra các địa chỉ IP tự động bị xóa**; module đó không quản lý tất cả thuộc tính interface.

Ngược lại, với `ios_l3_interfaces`, khi một interface có địa chỉ IPv4 cũ mà desired `config` cho chính interface đó chỉ chứa IPv6, `merged` có thể giữ IPv4 cũ còn `replaced` có thể tạo lệnh bỏ IPv4. Tài liệu Network Resource Modules của Ansible minh họa chính xác trường hợp này với `Loopback100`. Đây là cơ chế hợp lý nếu mục tiêu là quản lý **toàn bộ địa chỉ L3** trên interface được liệt kê, nhưng không phù hợp khi bạn chỉ muốn thêm một IPv6 mà giữ nguyên IPv4.

### 5.2. Resource toàn cục có thể không phân biệt `replaced` và `overridden`

`cisco.ios.ios_ntp_global` quản lý **một cấu hình NTP toàn cục dạng dict**, không phải danh sách nhiều NTP object độc lập. Tài liệu chính thức của module ghi rõ **`replaced` và `overridden` có hành vi giống nhau**. Do đó, câu 'overridden luôn nguy hiểm hơn replaced' **không đúng cho tất cả module**.

Ví dụ mô hình data của NTP:

```yaml
- name: Cấu hình NTP toàn cục theo nhu cầu đã được phê duyệt
  cisco.ios.ios_ntp_global:
    config:
      logging: true
      servers:
        - server: 192.0.2.123
    state: merged
```

Ví dụ sử dụng `merged` để bổ sung/cập nhật cấu hình NTP; cần NTP server thực và kiểm tra tính tương thích trước khi chạy. **Không tự thay `state` sang `replaced` hoặc `overridden`** nếu chưa hiểu những phần cấu hình NTP hiện có sẽ bị loại bỏ.

### 5.3. Không được giả định mỗi module có cùng giá trị `state`

Khi đổi sang `arista.eos.*`, `cisco.nxos.*`, `junipernetworks.junos.*` hoặc `vyos.vyos.*`, schema và tài nguyên có thể khác dù tên trạng thái trùng nhau. Thứ tự đánh giá cần là **nền tảng → collection và phiên bản → module cụ thể → schema `config` → trạng thái được hỗ trợ → tác động dự kiến**.

```bash
# Kiểm tra collection của module đã cài và tài liệu schema thực tế
ansible --version
ansible-galaxy collection list
ansible-doc cisco.ios.ios_interfaces
ansible-doc cisco.ios.ios_l3_interfaces
ansible-doc cisco.ios.ios_ntp_global
```

Trong repository CI/CD, ghi và ghim phiên bản `cisco.ios` và `ansible.netcommon` trong `requirements.yml` phù hợp; kiểm tra release notes khi nâng cấp. Không dùng tên ngắn `ios_interfaces` trong hệ thống có nhiều collection cùng tồn tại nếu có thể dùng FQCN.

## 6. Chuẩn bị kết nối thiết bị lab để đánh giá thay đổi

Một project tối thiểu:

```text
network-lab/
├── inventory.yml
├── group_vars/
│   └── ios/
│       ├── main.yml
│       └── vault.yml         # tệp được Ansible Vault mã hóa
├── inspect.yml
├── apply_merged.yml
└── offline_render.yml
```

Inventory chọn nhóm lab, không trộn thiết bị production:

```yaml
# inventory.yml
---
all:
  children:
    ios:
      hosts:
        ios-lab-01:
          ansible_host: 192.0.2.10
```

```yaml
# group_vars/ios/main.yml
---
ansible_connection: ansible.netcommon.network_cli
ansible_network_os: cisco.ios.ios
ansible_user: automation_lab
ansible_password: '{{ vault_ssh_password }}'
ansible_become: true
ansible_become_method: enable
ansible_become_password: '{{ vault_enable_password }}'
```

Địa chỉ `192.0.2.10` và tên tài khoản dùng cho minh họa, không phải máy truy cập được. Các biến `vault_ssh_password`, `vault_enable_password` phải được nạp từ tệp Vault đã mã hóa hoặc nguồn secret được phép; không ghi giá trị thật vào mã, inventory plaintext hay command-line. Tạo Vault bằng:

```bash
ansible-vault create group_vars/ios/vault.yml
```

Trong trình soạn thảo Vault, khai báo hai biến trên với mật khẩu của **thiết bị lab** rồi lưu để Ansible mã hóa. Nếu dùng SSH key hoặc cấu hình quyền khác, điều chỉnh những biến kết nối tương ứng. `network_cli` thường điều khiển CLI qua SSH và `become_method: enable` là cơ chế nâng đặc quyền phù hợp cho nhiều thiết bị Cisco IOS, khác `sudo` trên Linux.

Kiểm tra host trước khi gọi module:

```bash
ansible-inventory -i inventory.yml --graph
ansible-playbook -i inventory.yml inspect.yml --list-hosts
```

## 7. Lấy trạng thái hiện có bằng `gathered` trước khi chọn `state`

Đánh giá cấu hình có ý nghĩa nhất khi nhìn vào **dữ liệu trên thiết bị trước khi thay đổi**. `state: gathered` đọc phần resource mà module hiểu và trả dữ liệu trong `gathered`, không áp dụng thay đổi:

```yaml
# inspect.yml
---
- name: Quan sát thuộc tính interface trong thiết bị IOS lab
  hosts: ios
  gather_facts: false
  tasks:
    - name: Đọc cấu hình thuộc phạm vi ios_interfaces
      cisco.ios.ios_interfaces:
        state: gathered
      register: interface_snapshot

    - name: Hiển thị tên và description của những interface tìm thấy
      ansible.builtin.debug:
        msg: >-
          {{ item.name }}:
          {{ item.description | default('(không có description)') }}
      loop: '{{ interface_snapshot.gathered | default([]) }}'
```

```bash
ansible-playbook -i inventory.yml inspect.yml --ask-vault-pass
```

Điểm cần kiểm tra: **có bao nhiêu interface?** Đâu là management/uplink? Có interface nào không được Ansible quản lý nhưng vẫn cần giữ lại không? Những thuộc tính nào nằm ngoài schema `ios_interfaces`? Trường hợp thiết bị có hàng trăm interface, cần lưu trạng thái để so sánh mà không đưa secrets hoặc chi tiết nhạy cảm lên log rộng rãi.

`gathered` **không đọc toàn bộ running-config**; nó chỉ trả những thuộc tính thuộc resource module. Với quyết định `overridden`, đặc biệt khi liên quan interface quản trị hoặc route, phải đối chiếu cả cấu hình native và đường điều khiển thực tế. Để lấy thông tin CLI đang chạy khi đã được phép, có thể dùng `cisco.ios.ios_command`:

```yaml
- name: Đọc cấu hình interface cho bước review trên lab
  cisco.ios.ios_command:
    commands:
      - show running-config | section ^interface
  register: raw_interfaces
```

Đầu ra thô có thể chứa nhiều thông tin nội bộ; hạn chế in ra log, chỉ lưu vào vị trí được phân quyền. Một số nền tảng/phiên bản IOS có thể cần cú pháp `show` tương đương khác.

## 8. `rendered`, `parsed` và check mode giúp đánh giá đến đâu?

### 8.1. `rendered`: xem CLI được tạo từ desired input, không chạm thiết bị

`rendered` rất phù hợp để **kiểm tra schema và cú pháp lệnh từ cấu hình mong muốn** trước khi có thiết bị. Ví dụ chạy trên localhost có collection đã cài:

```yaml
# offline_render.yml
---
- name: Chỉ render lệnh IOS trên controller
  hosts: localhost
  connection: ansible.builtin.local
  gather_facts: false
  tasks:
    - name: Biên dịch cấu hình interface thành CLI dự kiến
      cisco.ios.ios_interfaces:
        config:
          - name: GigabitEthernet2
            description: Managed web uplink
            enabled: true
        state: rendered
      register: preview

    - name: Xem các dòng CLI render được
      ansible.builtin.debug:
        var: preview.rendered
```

```bash
ansible-playbook -i localhost, offline_render.yml
```

**Giới hạn quan trọng:** `rendered` không đọc cấu hình hiện có trên switch và **không tính đủ các lệnh xóa/phục hồi khi so sánh với trạng thái thực tế**. Render thành công không chứng minh `overridden` an toàn. Những lệnh CLI thực tế sẽ phụ thuộc cả trạng thái trước đó, bản module và khả năng thiết bị.

### 8.2. `parsed`: biến một mẫu running-config thành dữ liệu có cấu trúc

Một số resource module cho phép `state: parsed` cùng tham số `running_config` chứa đoạn native CLI. Việc parse diễn ra offline, không kết nối thiết bị. Tuy nhiên, đầu vào cho parser phải đúng **định dạng mà tài liệu của module yêu cầu**, ví dụ chuỗi kết quả từ lệnh `show` chuyên biệt. Đừng giả định mọi đoạn show running-config đều có thể đưa vào mọi module.

### 8.3. `--check --diff`: ước lượng thay đổi với trạng thái thiết bị

Sau khi lấy snapshot và chọn state, có thể chạy playbook thay đổi dưới `--check`, `--diff`, giới hạn ở thiết bị lab:

```bash
ansible-playbook -i inventory.yml apply_merged.yml \
  --ask-vault-pass --limit ios-lab-01 --check --diff
```

Check mode dựa vào mức hỗ trợ của module và thiết bị; kết quả **không thay thế thử nghiệm lab hoặc kiểm chứng bằng snapshot sau chạy thật**. Với các giao thức mạng, kết nối controller có thể bị mất nếu làm thay đổi quản trị, routing hoặc ACL; cần phương án console/out-of-band và khôi phục trước khi thử state có tính phá hủy cao.

## 9. Ví dụ triển khai có kiểm soát và phân tích kết quả

Playbook sau được viết cho **`merged` trên một interface lab đã xác nhận**:

```yaml
# apply_merged.yml
---
- name: Gộp cấu hình cho một cổng Cisco IOS đã được chọn
  hosts: ios
  gather_facts: false
  serial: 1
  tasks:
    - name: Cập nhật thuộc tính interface tại lab
      cisco.ios.ios_interfaces:
        config:
          - name: GigabitEthernet2
            description: Managed web uplink
            enabled: true
        state: merged
      register: apply_result

    - name: Báo có thay đổi hay không
      ansible.builtin.debug:
        msg: 'changed={{ apply_result.changed }}'
```

Chạy lần đầu sau khi đã kiểm tra đúng inventory và thỏa điều kiện phòng lab:

```bash
# Xem host trước
ansible-playbook -i inventory.yml apply_merged.yml --list-hosts

# Dự đoán nếu module hỗ trợ check mode
ansible-playbook -i inventory.yml apply_merged.yml \
  --ask-vault-pass --limit ios-lab-01 --check --diff

# Chỉ chạy thật khi được phép thực hiện thay đổi trên lab
ansible-playbook -i inventory.yml apply_merged.yml \
  --ask-vault-pass --limit ios-lab-01
```

Kết quả của một resource module thường cung cấp các trường:

| Trường kết quả | Cần đọc gì? | Lưu ý |
|---|---|---|
| `changed` | Ansible nhận thấy đã thay đổi hay không | `false` ở lần chạy thứ hai là tín hiệu của tính idempotent, nhưng không bảo đảm chức năng hệ thống đang hoạt động đúng |
| `before` | Dữ liệu resource trước khi xử lý | Thường có với những state thay đổi, theo đặc tả module |
| `after` | Dữ liệu resource sau khi xử lý | Có thể chỉ trả khi có thay đổi; kiểm tra module cụ thể |
| `commands` | Các lệnh CLI module tính/đẩy tới thiết bị | Không nhầm với toàn bộ running-config; cẩn thận lưu log |
| `gathered`, `rendered`, `parsed` | Dữ liệu cấu trúc hoặc CLI ứng với ba state chỉ đọc | Chỉ hiện khi dùng state tương ứng |

Trước khi thay `merged` bằng `replaced`, kiểm tra **toàn bộ trường hiện có trên interface mục tiêu**: thuộc tính nào bị bỏ khỏi dữ liệu mong muốn? Trước khi thay bằng `overridden`, kiểm tra **toàn bộ interface** thuộc resource scope: interface nào bị bỏ khỏi danh sách? Quy trình đánh giá như vậy quan trọng hơn việc chỉ nhìn `changed: true`.

### Lưu bản sao cấu hình trước khi thay đổi

Có thể dùng `cisco.ios.ios_config` để lưu running-config vào thư mục backup trên **controller**, trước mọi thay đổi lớn:

```yaml
- name: Sao lưu running-config trước khi thay đổi trên lab
  cisco.ios.ios_config:
    backup: true
  register: backup_info
```

Đây là một task bổ sung trong playbook chạy trên thiết bị có quyền phù hợp. Backup có thể chứa mật khẩu đã mã hóa bằng thuật toán thiết bị, hash, thông tin mạng hoặc các secret khác; cần **phân quyền chặt trên controller**, không commit vào Git và thiết kế quy trình phục hồi đã kiểm thử. Backup một mình không bảo đảm khôi phục được đường truy cập nếu cấu hình gây mất kết nối, nhất là khi không có cổng console độc lập.

## 10. Quyết định chọn `state` theo mục tiêu vận hành

Một ma trận ra quyết định:

| Yêu cầu thực tế | Lựa chọn thường hợp lý | Vì sao |
|---|---|---|
| Chỉ cập nhật mô tả và bật một cổng, giữ thiết lập khác | `merged` trên `ios_interfaces` | Không xem những thuộc tính không cung cấp là dữ liệu cần bỏ |
| Quản lý đầy đủ cấu hình thuộc tính của **một vài cổng** đã liệt kê | `replaced` trên `ios_interfaces` | Đồng bộ các cổng được chỉ định trong phạm vi schema module |
| Chuẩn hóa toàn bộ cấu hình một resource khi đã có **Source of Truth hoàn chỉnh** | Có thể cân nhắc `overridden` | Xóa drift của cả resource nhưng yêu cầu kiểm kê đủ và kiểm soát rủi ro |
| Chỉ cần thêm IPv6 trên một cổng mà không gỡ IPv4 hiện có | `merged` trên `ios_l3_interfaces` | Bổ sung cấu hình L3 mà không xóa phần ngoài yêu cầu |
| Muốn reset toàn bộ địa chỉ L3 của cổng được liệt kê về một danh sách chuẩn | `replaced` trên `ios_l3_interfaces` | Dữ liệu mong muốn là toàn bộ địa chỉ của các cổng đã chọn |
| Chỉ cần đọc trạng thái trước/sau | `gathered` | Không cấu hình thiết bị |
| Chỉ cần xem lệnh tạo từ YAML | `rendered` | Không cần thiết bị, nhưng không cho biết diff với hiện trạng |

**Hệ thống quản lý nhiều thiết bị:** Khi nhiều switch/router cùng phục vụ một hệ thống, hãy đặt `desired config` trong `group_vars`/`host_vars` được review, xác định scope của từng module và chọn thiết bị qua inventory. Tuy nhiên, `overridden` với cùng danh sách interface cho mọi switch là nguy hiểm vì số lượng/tên/ vai trò cổng có thể khác nhau. Dữ liệu mong muốn cần **theo từng loại thiết bị hoặc từng host**, được tạo từ Source of Truth đáng tin cậy.

## 11. Một quy trình đánh giá trước khi dùng `overridden`

```mermaid
flowchart TD
  A[Chọn FQCN resource module] --> B[Xác minh schema và supported states]
  B --> C[Kiểm tra kết nối và danh sách host]
  C --> D[Gather snapshot tất cả đối tượng thuộc resource]
  D --> E[Đối chiếu source of truth với thực tế]
  E --> F{Có bao phủ đầy đủ resource?}
  F -->|Không| G[Dùng merged hoặc replaced cho phạm vi hẹp]
  F -->|Có| H[Kiểm tra cổng quản trị và đường truy cập ngoài băng]
  H --> I[Backup và preview lab / check mode]
  I --> J{Đã kiểm chứng và được phê duyệt?}
  J -->|Chưa| K[Điều chỉnh desired state]
  J -->|Rồi| L[Triển khai từng thiết bị và hậu kiểm]
```

Các bước thực tế:

1. **Tìm phạm vi module:** Đọc schema `config`, các fields có khả năng reset và documentation của `state` cho phiên bản collection đang dùng.
2. **Gather trước khi quyết định:** Lấy snapshot resource, xác định đối tượng chưa quản lý và những giá trị default hiện hành. Đối chiếu thêm CLI nếu cần.
3. **Xây desired state:** Với `replaced`, khai báo đầy đủ mỗi đối tượng muốn quản lý. Với `overridden`, khai báo đủ **toàn bộ tài nguyên trong scope**, gồm đối tượng cần bảo toàn, tránh dùng danh sách rút gọn của ví dụ.
4. **Xem diff có ngữ cảnh:** Render chỉ xác nhận lệnh từ input; cần check mode hoặc lab với cấu hình hiện có để đánh giá lệnh gỡ bỏ. Lưu backup và phương án phục hồi.
5. **Kiểm soát rollout:** Chọn đúng inventory, giới hạn host, duyệt thay đổi, triển khai theo batch nhỏ, kiểm tra dịch vụ/đường đi mạng sau từng đợt.
6. **Hậu kiểm:** `gathered` sau chạy, so sánh các trường quan trọng với Source of Truth, xác nhận kết nối quản trị, routing, VLAN và hoạt động của ứng dụng phụ thuộc.

Đối với switch đang mang lưu lượng production, không xem `state: overridden` như một giải pháp nhanh để 'dọn drift'. Khi còn bất kỳ interface quan trọng nào chưa rõ vai trò, lựa chọn an toàn hơn thường là **không đồng bộ toàn bộ resource cho đến khi hoàn thành kiểm kê**, hoặc chỉ dùng `replaced` ở danh sách interface đã xác minh.

## 12. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân hay gặp | Hướng xử lý |
|---|---|---|
| `overridden` làm cổng quản trị mất kết nối | Management interface không có trong desired `config`; module đồng bộ toàn resource | Kiểm kê đủ interface và dùng out-of-band/rollback; không áp dụng `overridden` từ danh sách rút gọn |
| `replaced` làm mất tùy chọn đang hoạt động trên cổng | Trường thuộc resource module bị bỏ khỏi desired | Gather lại đầy đủ fields và đưa giá trị cần giữ vào `config`, hoặc dùng `merged` |
| `merged` chạy xong vẫn còn cấu hình cũ | State merge cố ý giữ các trường không cung cấp | Nếu muốn loại bỏ, đánh giá `replaced`/`deleted` theo module thay vì kỳ vọng merge xóa |
| Đổi `ios_interfaces` mà IP của cổng không thay | Địa chỉ IP nằm ngoài scope module này | Dùng `ios_l3_interfaces` nếu mục tiêu là địa chỉ L3 |
| `replaced` và `overridden` cho kết quả giống nhau | Resource quản lý là cấu hình global, hoặc module khai báo hai state đồng nghĩa | Kiểm tra riêng docs, ví dụ `ios_ntp_global` |
| `rendered` không hiển thị lệnh xóa cấu hình đang chạy | Render không đọc device state | Dùng snapshot và check/lab có thiết bị để xác định diff thực |
| `couldn't resolve module/action` | Thiếu collection hoặc sai FQCN | Kiểm tra `ansible-galaxy collection list`, `ansible-doc`, và paths cài collection |
| Kết nối SSH được nhưng task cấu hình thất bại | `network_cli`, `network_os`, enable password hoặc quyền chưa đúng | Xác minh inventory, network OS, privilege escalation và logs đã bảo vệ secret |
| Cùng playbook, các loại switch cho lệnh khác nhau | Default/feature của phần cứng và phiên bản IOS khác nhau | Tách dữ liệu theo model/host; thử trên thiết bị/phiên bản tương đương |
| Chạy lần hai vẫn `changed: true` | Schema không idempotent cho field cụ thể hoặc giá trị render không ổn định | So sánh `before`/`after`/`commands`, tra release notes và chuẩn hóa input |

## 13. Bài tập thực hành có đáp án định hướng

### Bài tập 1 — Dự đoán phạm vi tác động

Với trạng thái ở mục 4, desired state chỉ gồm `GigabitEthernet2.description` và `enabled: true`:

1. Trạng thái nào giữ `speed 100` cũ?
2. Trạng thái nào có thể loại bỏ cấu hình tốc độ của chính cổng được chỉ định?
3. Trạng thái nào có thể làm interface không có trong `config` nhận thay đổi?

**Đáp án:** (1) `merged`; (2) `replaced` (và có thể `overridden`); (3) `overridden`. Kết quả native thực tế cần kiểm chứng bằng phiên bản `ios_interfaces` và nền tảng đang dùng.

### Bài tập 2 — Đánh giá state của một module global

Tra `ansible-doc cisco.ios.ios_ntp_global`. Trả lời: tài liệu có nói `replaced` và `overridden` khác nhau hay không? Vì sao kết luận này không áp dụng tự động cho `ios_interfaces`?

**Đáp án:** Với `ios_ntp_global`, tài liệu nêu hai state có hành vi giống nhau. `ios_interfaces` quản lý **nhiều interface** và có thể tác động tới những interface không có trong danh sách khi dùng `overridden`; hai module có phạm vi resource khác nhau.

### Bài tập 3 — Thu thập và so sánh không gây thay đổi

Trên IOS lab đã được phép truy cập, chạy `inspect.yml` và xem danh sách interface. Chạy `offline_render.yml` trên controller và so sánh: kết quả nào phản ánh **hiện trạng**, kết quả nào chỉ biểu diễn **desired input**? Lý giải vì sao không nên quyết định `overridden` chỉ từ kết quả `rendered`.

### Bài tập 4 — Lập kế hoạch quản lý cấu hình nhiều thiết bị

Một nhóm có ba switch: một switch có cổng uplink `Gi1`, switch khác quản trị qua SVI, switch cuối có loopback làm điểm kết nối automation. Đề xuất cấu trúc `group_vars`/`host_vars` và cách chọn `state` để chuẩn hóa mô tả cổng truy cập mà không ảnh hưởng đường quản trị. Giải thích vì sao `merged` hoặc `replaced` trên **danh sách cổng xác định** thường dễ kiểm soát hơn `overridden` khi chưa có inventory resource đầy đủ.

## 14. Ghi nhớ

- `merged` **bổ sung/cập nhật** trong phạm vi dữ liệu đã đưa vào và thường giữ những thông tin chưa đề cập.
- `replaced` **đồng bộ những đối tượng được chỉ định**, có thể xóa trường đã có nhưng bị bỏ khỏi desired state.
- `overridden` **đồng bộ toàn bộ resource scope** và có thể ảnh hưởng các đối tượng không được chỉ định; đặc biệt nguy hiểm với interface quản trị.
- **Phải đọc theo module:** `ios_interfaces` khác `ios_l3_interfaces`; với `ios_ntp_global`, `replaced` và `overridden` được tài liệu xác nhận giống nhau.
- `gathered` và `rendered` hữu ích cho đánh giá nhưng không thay thế kiểm chứng diff với thiết bị thật và kế hoạch rollback.
- Quản trị nhiều máy bằng Ansible đòi hỏi inventory đúng, FQCN rõ, collections được ghim phiên bản, secrets được bảo vệ, backup phù hợp và rollout có kiểm soát.

## Tài liệu tham khảo chính thức

- [Ansible — Network Resource Modules](https://docs.ansible.com/projects/ansible/latest/network/user_guide/network_resource_modules.html): ý nghĩa các state và ví dụ về `ios_l3_interfaces`, cảnh báo `overridden` với interface quản trị.
- [Ansible — `cisco.ios.ios_interfaces`](https://docs.ansible.com/projects/ansible/latest/collections/cisco/ios/ios_interfaces_module.html): schema và ví dụ `merged`, `replaced`, `overridden`, các kết quả `before`/`after`/`commands`.
- [Ansible — `cisco.ios.ios_l3_interfaces`](https://docs.ansible.com/projects/ansible/latest/collections/cisco/ios/ios_l3_interfaces_module.html): resource địa chỉ L3 và cách đồng bộ các địa chỉ.
- [Ansible — `cisco.ios.ios_ntp_global`](https://docs.ansible.com/projects/ansible/latest/collections/cisco/ios/ios_ntp_global_module.html): scope global và ghi chú `replaced`/`overridden` giống nhau.
- [Ansible — IOS Platform Options](https://docs.ansible.com/projects/ansible/latest/network/user_guide/platform_ios.html): lựa chọn `network_cli`, `ansible_network_os`, enable mode và backup.
- [Ansible — `cisco.ios.ios_config`](https://docs.ansible.com/projects/ansible/latest/collections/cisco/ios/ios_config_module.html): sao lưu running-config và quản lý thay đổi CLI khi cần.
