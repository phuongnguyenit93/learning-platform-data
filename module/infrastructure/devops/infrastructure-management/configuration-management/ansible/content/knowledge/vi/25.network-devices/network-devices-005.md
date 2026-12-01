# Sử dụng network resource modules và mô hình dữ liệu đầu vào

Khi tự động hóa cấu hình switch, router và firewall bằng Ansible, quản trị viên thường bắt đầu với các lệnh CLI như `interface Loopback123`, `description ...` hoặc `shutdown`. Cách này dễ dùng ở quy mô nhỏ nhưng khó so sánh trạng thái giữa nhiều thiết bị, kiểm tra thay đổi và tái sử dụng logic cho nhiều môi trường. **Network resource modules** giải quyết một phần bài toán bằng cách mô tả **tài nguyên mạng dưới dạng dữ liệu có cấu trúc**, sau đó để module chuyển dữ liệu thành thao tác phù hợp với thiết bị.

Bài thuộc chương **Thiết bị mạng**, tập trung vào cách chọn network resource module, đọc mô hình `config`/`state`, chuẩn bị dữ liệu YAML/Jinja2, kiểm chứng offline với `rendered` và `parsed`, lấy trạng thái với `gathered` và chỉ áp dụng thay đổi sau khi đã đánh giá phạm vi. Ví dụ dùng thiết bị **Cisco IOS trong lab** qua collection `cisco.ios`; ý tưởng chung có thể áp dụng cho các collection thiết bị khác, nhưng **schema của từng module không mặc nhiên giống nhau**.

## 1. Network resource module quản lý loại cấu hình nào?

Một resource module nhắm tới **một nhóm tài nguyên logic** thay vì cả cấu hình thiết bị. Chẳng hạn:

| Nhóm tài nguyên | Ví dụ module Cisco IOS | Đối tượng dữ liệu |
| --- | --- | --- |
| Thuộc tính interface | `cisco.ios.ios_interfaces` | Tên interface, mô tả, admin enable/disable, MTU và các thuộc tính được module hỗ trợ. |
| Địa chỉ L3 | `cisco.ios.ios_l3_interfaces` | Địa chỉ IPv4/IPv6 gắn với interface. |
| Thuộc tính L2 | `cisco.ios.ios_l2_interfaces` | Access VLAN, trunk và những thuộc tính chuyển mạch. |
| VLAN | `cisco.ios.ios_vlans` | Danh sách VLAN và các thuộc tính liên quan. |
| Cấu hình định tuyến | `cisco.ios.ios_static_routes` | Các static route và next hop theo mô hình module. |

Cách chia này khiến thay đổi mô tả cổng có thể nằm ở `ios_interfaces`, còn địa chỉ IP thuộc `ios_l3_interfaces`. Một interface trên thiết bị có thể đồng thời được quản lý bởi **nhiều resource module**, mỗi module chịu trách nhiệm cho một phần cấu hình.

Không phải loại thiết bị nào cũng có đủ các module trên. Tên, thông số, trạng thái hỗ trợ và các giới hạn phụ thuộc vào **collection**, **phiên bản collection**, **network OS** và **khả năng của thiết bị**.

### Từ dữ liệu khai báo đến cấu hình thiết bị

```mermaid
flowchart TD
    A["Inventory + group_vars / host_vars"] --> C["Dữ liệu mong muốn: config"]
    B["Git: YAML / Jinja2 / quy tắc"] --> C
    C --> D["Network resource module + state"]
    D --> E{"Chế độ nào?"}
    E -->|"rendered"| F["Lệnh dự kiến, chạy offline"]
    E -->|"parsed"| G["Dữ liệu cấu trúc từ CLI mẫu"]
    E -->|"gathered"| H["Dữ liệu cấu trúc đọc từ thiết bị"]
    E -->|"merged / replaced / ... "| I["Thay đổi cấu hình trên thiết bị"]
    H --> J["Đối chiếu / audit"]
    I --> K["Đọc lại và xác minh vận hành"]
```

Mô hình resource module giúp tách ba mối quan tâm: **dữ liệu mong muốn**, **hành vi mà `state` yêu cầu**, và **kết quả quan sát được**. Điều này tạo nền tảng quản lý cấu hình nhất quán trên nhiều máy, phát hiện drift và đánh giá thay đổi trước khi áp dụng.

## 2. Hai trường cốt lõi: `config` và `state`

Dạng tổng quát:

```yaml
- name: Cấu hình một tài nguyên mạng
  namespace.collection.resource_module:
    config: <du_lieu_tai_nguyen>
    state: merged
```

Trong đó:

- `config` là dữ liệu theo **mô hình đầu vào (argspec)** của đúng resource module. Với tài nguyên có nhiều thực thể như interface, cấu hình thường là **danh sách các dictionary**; với tài nguyên global, có thể là **một dictionary**.
- `state` yêu cầu module **thực hiện hành vi nào** với tài nguyên: thêm/gộp, thay thế, xóa, thu thập, kết xuất CLI hoặc phân tích CLI thành dữ liệu có cấu trúc.
- `namespace.collection.resource_module` là tên đầy đủ (FQCN), ví dụ `cisco.ios.ios_interfaces`. FQCN làm rõ module thuộc collection nào và tránh trùng tên giữa các nhà cung cấp.

### Mô hình đầu vào của `ios_interfaces`

Ví dụ dữ liệu YAML hợp lệ cho thuộc tính interface:

```yaml
---
ios_interfaces_desired:
  - name: Loopback123
    description: "LAB - monitored by Ansible"
    enabled: true
  - name: Loopback124
    description: "LAB - backup test interface"
    enabled: true
```

Đọc cấu trúc theo từng tầng:

| Đường dẫn | Kiểu dữ liệu | Ý nghĩa |
| --- | --- | --- |
| `ios_interfaces_desired` | Danh sách | Biến của dự án chứa các interface mong muốn. |
| `ios_interfaces_desired[0]` | Dictionary | Một interface cụ thể cần quản lý. |
| `name` | Chuỗi, bắt buộc trong từng item | Tên interface chính xác theo nền tảng, ví dụ `Loopback123`. |
| `description` | Chuỗi | Mô tả vận hành của interface. |
| `enabled` | Boolean `true` hoặc `false` | Trạng thái quản trị: `true` mở quản trị, `false` shutdown. |

Mỗi item trong danh sách ứng với một interface; `name` là khóa dùng để ghép với tài nguyên hiện có trên thiết bị. **Tên chính xác và kiểu dữ liệu rất quan trọng**: ví dụ `enabled: "false"` là **chuỗi**, không phải boolean, nên có thể gây lỗi kiểm tra tham số hoặc hành vi không mong muốn. Hãy dùng `enabled: false` khi thực sự muốn vô hiệu hóa một interface.

Các trường trên chỉ là một phần argspec của `cisco.ios.ios_interfaces`. Trước khi thêm `speed`, `duplex`, `mtu`, `mode` hoặc thuộc tính nhà cung cấp, kiểm tra mô tả của module và khả năng phần cứng. **Không đưa địa chỉ IP vào `ios_interfaces`**; với Cisco IOS, dùng `cisco.ios.ios_l3_interfaces` để quản lý địa chỉ L3.

Ví dụ cấu hình L3 độc lập cho một loopback trong lab:

```yaml
- name: Cấu hình địa chỉ L3 của loopback
  cisco.ios.ios_l3_interfaces:
    config:
      - name: Loopback123
        ipv4:
          - address: 192.0.2.123/32
    state: merged
```

`192.0.2.0/24` là dải dành cho tài liệu; ví dụ chỉ dùng trong môi trường kiểm thử thích hợp. Việc cấu hình IP có thể ảnh hưởng định tuyến thực tế, nên không sao chép cấu hình này trực tiếp lên thiết bị production.

### Vì sao mô hình không hoàn toàn độc lập với hãng?

Ansible mang đến **một kiểu trải nghiệm chung** (`config`, `state`, `gathered`, `rendered`, `parsed`), nhưng mỗi module định nghĩa schema riêng theo tính năng thiết bị. Ví dụ dữ liệu `cisco.ios.ios_l3_interfaces` không bảo đảm dùng nguyên vẹn được cho `arista.eos.eos_l3_interfaces` hay `junipernetworks.junos.junos_l3_interfaces`. Khi chuyển hãng hoặc chuyển resource module, cần kiểm tra tên trường, định dạng địa chỉ, giá trị hợp lệ, trạng thái hỗ trợ và điểm khác biệt trong hành vi.

## 3. Hiểu rõ các trạng thái của resource module

Các trạng thái thường gặp:

| `state` | Module xử lý thế nào? | Có thay đổi cấu hình thiết bị? | Khi nào dùng? |
| --- | --- | --- | --- |
| `merged` | Gộp trường được khai báo vào tài nguyên hiện có; thường giữ những thuộc tính không được nêu. | Có thể có. | Bổ sung/sửa một vài thuộc tính trong phạm vi hẹp. |
| `replaced` | Với các tài nguyên được liệt kê, thay cấu hình trong **phạm vi do module quản lý** bằng dữ liệu khai báo. | Có thể có. | Muốn kiểm soát đầy đủ các thuộc tính của những interface cụ thể. |
| `overridden` | Coi danh sách đầu vào là trạng thái có thẩm quyền của **cả nhóm tài nguyên** mà module quản lý. | Có thể thay đổi/xóa rộng. | Chỉ dùng khi hiểu đầy đủ phạm vi và có đường cứu hộ. |
| `deleted` | Xóa/đặt lại thuộc tính cấu hình trong phạm vi mà module hỗ trợ. | Có thể có. | Dọn cấu hình được quản lý khi đã có phê duyệt. |
| `gathered` | Đọc cấu hình tài nguyên từ thiết bị và trả dữ liệu cấu trúc. | **Không.** | Audit, snapshot, phát hiện drift. |
| `rendered` | Biến `config` thành lệnh gốc của thiết bị, chạy offline. | **Không.** | Xem trước kết quả dịch từ dữ liệu sang CLI. |
| `parsed` | Phân tích chuỗi cấu hình gốc đã cung cấp qua `running_config` thành dữ liệu cấu trúc. | **Không.** | Chuẩn hóa bản backup hoặc cấu hình CLI để so sánh. |

Một số resource module có thêm trạng thái như `purged`; **không giả định mọi module đều hỗ trợ cùng bộ trạng thái**. Đọc `ansible-doc <FQCN>` để biết `choices` thực tế. Trong một số module global, `replaced` và `overridden` có thể có tác dụng tương đương vì chỉ có một đối tượng cấu hình toàn cục.

### Ví dụ so sánh với interface đã có dữ liệu

Giả sử interface `Loopback123` đang có:

```text
interface Loopback123
 description old-lab-description
 no shutdown
```

Dữ liệu gửi vào:

```yaml
config:
  - name: Loopback123
    description: "LAB - monitored by Ansible"
state: merged
```

`merged` hướng đến thay `description` theo khai báo nhưng thường không đụng các thuộc tính không được nêu, chẳng hạn trạng thái `shutdown` của interface. Với `replaced`, những thuộc tính khác thuộc **đúng phần cấu hình được quản lý** có thể bị đặt lại về mặc định nếu không hiện diện trong đầu vào. Với `overridden`, các interface **không liệt kê** cũng có thể bị tác động.

**Không thử `overridden` với danh sách chỉ chứa một loopback trên thiết bị đang mang lưu lượng thật.** Một số module có thể loại bỏ cấu hình của các interface khác, kể cả cổng quản trị; mất SSH/network_cli khi đó khiến playbook không thể sửa tiếp. Dùng console/out-of-band management và quy trình phê duyệt khi bắt buộc phải thực hiện thay đổi có phạm vi rộng.

**`deleted` không đồng nghĩa xóa phần cứng hoặc luôn xóa cả interface vật lý.** Nó xóa hoặc đặt lại thuộc tính trong phạm vi module. Hành vi cụ thể với loopback, VLAN, physical port hoặc route phụ thuộc module và nền tảng.

## 4. Chuẩn bị collection và kết nối Cisco IOS

### Bước 1. Cài và kiểm tra collection

Trên **control node**:

```bash
ansible --version
ansible-galaxy collection install cisco.ios ansible.netcommon
ansible-galaxy collection list
ansible-doc cisco.ios.ios_interfaces
ansible-doc cisco.ios.ios_l3_interfaces
```

`cisco.ios` chứa các module quản lý Cisco IOS; `ansible.netcommon` cung cấp các connection plugin mạng dùng phổ biến như `network_cli`. Chúng có thể đã có nếu cài gói Ansible đầy đủ, nhưng **không tự giả định chúng có trong ansible-core**. Trong môi trường CI/CD, ghi collection và phiên bản tương thích vào `requirements.yml` và cài lại từ cùng phiên bản đã kiểm thử.

### Bước 2. Cấu hình inventory

Ví dụ:

```text
ansible-network-lab/
├── inventory/
│   ├── hosts.yml
│   └── group_vars/
│       └── ios.yml
├── desired_interfaces.yml
├── offline-render.yml
├── offline-parse.yml
├── sample-running-config.txt
├── gather.yml
└── configure.yml
```

**`inventory/hosts.yml`**:

```yaml
---
all:
  children:
    ios:
      hosts:
        ios-lab-01.example.internal:
          ansible_host: 192.0.2.10
```

**`inventory/group_vars/ios.yml`**:

```yaml
---
ansible_connection: ansible.netcommon.network_cli
ansible_network_os: cisco.ios.ios
ansible_user: netops
ansible_become: true
ansible_become_method: enable
```

Các địa chỉ, hostname và tài khoản là ví dụ dành cho lab; `192.0.2.10` là địa chỉ tài liệu, cần thay bằng địa chỉ thật của thiết bị do bạn quản lý.

Khác máy Linux thông thường, thiết bị mạng thường dùng connection plugin chuyên dụng. Với Cisco IOS qua SSH CLI, cấu hình `ansible_connection: ansible.netcommon.network_cli` và `ansible_network_os: cisco.ios.ios` cho biết Ansible cách giao tiếp và chọn platform plugin. `become_method: enable` dùng chế độ quyền cao trên IOS nếu thiết bị yêu cầu.

**Không lưu mật khẩu đăng nhập hoặc mật khẩu enable dưới dạng rõ** trong inventory. Có thể dùng SSH key khi hỗ trợ, Ansible Vault, secret manager và credential của hệ thống tự động hóa. Máy điều khiển cần có đường mạng đến thiết bị; xác nhận SSH fingerprint/host key theo chính sách trước khi kết nối.

### Bước 3. Tách dữ liệu khỏi logic playbook

**`desired_interfaces.yml`**:

```yaml
---
ios_interfaces_desired:
  - name: Loopback123
    description: "LAB - monitored by Ansible"
    enabled: true
  - name: Loopback124
    description: "LAB - backup test interface"
    enabled: true
```

Đây là *source of truth* đầu vào của bài thực hành. Trên nhiều môi trường, có thể dùng biến theo nhóm và theo host:

- `group_vars/ios.yml`: connection, network OS và những giá trị chung của nhóm.
- `host_vars/<device>.yml`: cấu hình riêng từng thiết bị, tên interface và các biến đặc thù.
- `vars_files` trong playbook: bộ dữ liệu dự án rõ ràng, thuận tiện kiểm tra nội dung.
- Template Jinja2 hoặc filter dùng để xây dữ liệu từ inventory, với điều kiện kết quả cuối cùng **đúng argspec của module**.

Với interface, danh sách phải có `name` đúng, không trùng lặp và không tự đổi kiểu `true`/`false` thành chuỗi. Nếu dùng nhiều môi trường, phân biệt giá trị mong muốn từ Git với snapshot `gathered` lấy từ thiết bị: **không tự động ghi đè source of truth bằng dữ liệu đang chạy**.

## 5. Kết xuất lệnh offline bằng `state: rendered`

Trước khi thay đổi thiết bị, kiểm tra dữ liệu dự kiến sẽ được module dịch thành những lệnh gì.

**`offline-render.yml`**:

```yaml
---
- name: Xem trước cấu hình interface không kết nối thiết bị
  hosts: localhost
  gather_facts: false
  connection: local
  vars_files:
    - desired_interfaces.yml

  tasks:
    - name: Chuyển mô hình interface thành lệnh IOS
      cisco.ios.ios_interfaces:
        config: "{{ ios_interfaces_desired }}"
        state: rendered
      register: interface_preview

    - name: Hiển thị lệnh kết xuất
      ansible.builtin.debug:
        var: interface_preview.rendered
```

Chạy trên control node:

```bash
ansible-playbook offline-render.yml
```

Kết quả `interface_preview.rendered` là danh sách lệnh cấu hình theo Cisco IOS mà module sinh ra từ `config`. Nội dung thực tế phụ thuộc collection, phiên bản và dữ liệu đầu vào; có thể chứa các lệnh dạng `interface Loopback123`, `description ...`, `no shutdown`. **Không nên đoán chính xác thứ tự hay toàn bộ lệnh trước khi xem output thật.**

`rendered` **không kết nối thiết bị và không đối chiếu cấu hình hiện có**. Nó trả lời “đầu vào YAML được dịch thành CLI gì?”, không trả lời “lệnh nào thật sự cần chạy so với thiết bị hiện tại?”. Để biết điểm khác biệt cần lấy cấu hình thực tế và dùng module ở trạng thái thích hợp.

## 6. Phân tích cấu hình CLI offline bằng `state: parsed`

Khi có bản `running-config` được lấy từ lab hoặc backup, có thể chuyển một phần cấu hình IOS về dữ liệu cùng schema.

**`sample-running-config.txt`** (trích từ vùng interface, dùng làm mẫu):

```text
interface Loopback123
 description Previous lab setting
 no shutdown
!
interface Loopback124
 shutdown
!
```

**`offline-parse.yml`**:

```yaml
---
- name: Chuyển mẫu cấu hình IOS về mô hình interface
  hosts: localhost
  gather_facts: false
  connection: local

  tasks:
    - name: Đọc và phân tích cấu hình interface trong file mẫu
      cisco.ios.ios_interfaces:
        running_config: "{{ lookup('ansible.builtin.file', 'sample-running-config.txt') }}"
        state: parsed
      register: parsed_config

    - name: In dữ liệu cấu trúc đã phân tích
      ansible.builtin.debug:
        var: parsed_config.parsed
```

Chạy:

```bash
ansible-playbook offline-parse.yml
```

`parsed` sử dụng **chuỗi cấu hình gốc trong `running_config`** và trả ra `parsed_config.parsed`, thường là danh sách dictionary có `name` và những thuộc tính mà parser nhận diện được. Với `cisco.ios.ios_interfaces`, nội dung input nên theo định dạng đầu ra của `show running-config | section ^interface`. Ví dụ chỉ chứa các dòng interface hợp lệ để tập trung vào mô hình.

**Đừng dùng `parsed` như cách lấy dữ liệu trực tiếp từ thiết bị**: module không tự truy cập mạng ở trạng thái này; nó phân tích chuỗi bạn cấp. Việc parser chỉ nhận ra một tập thuộc tính cũng không bảo đảm mọi dòng trong running-config được bảo toàn. Có thể có thuộc tính ngoài phạm vi `ios_interfaces` phải xử lý bằng resource module khác.

### Chu trình dữ liệu hữu ích

```text
Cấu hình CLI mẫu  --parsed-->  cấu trúc YAML/JSON
                                          |
                                   kiểm tra/chỉnh sửa
                                          |
Dữ liệu mong muốn --rendered-->  lệnh IOS dự kiến
```

Có thể dùng cặp `parsed`/`rendered` trong kiểm thử offline để nhận biết schema, thiết kế nội dung Git và so sánh dữ liệu. Tuy nhiên, **render-parse không phải bằng chứng thiết bị thật sẽ chấp nhận lệnh** hoặc toàn bộ trạng thái runtime đã phù hợp.

## 7. Thu thập cấu hình thật bằng `state: gathered`

Khi sẵn sàng truy cập lab IOS, dùng module cùng loại ở trạng thái `gathered`.

**`gather.yml`**:

```yaml
---
- name: Thu thập và kiểm tra cấu hình interface của IOS lab
  hosts: ios
  gather_facts: false

  tasks:
    - name: Đọc cấu hình resource interface trên thiết bị
      cisco.ios.ios_interfaces:
        state: gathered
      register: observed_interfaces

    - name: Hiển thị dữ liệu cấu trúc
      ansible.builtin.debug:
        var: observed_interfaces.gathered

    - name: Chọn Loopback123 trong dữ liệu đã thu thập
      ansible.builtin.set_fact:
        target_loopback: >-
          {{
            (observed_interfaces.gathered
             | selectattr('name', 'equalto', 'Loopback123')
             | list
             | first)
            | default({})
          }}

    - name: Kiểm tra mô tả Loopback123
      ansible.builtin.assert:
        that:
          - target_loopback | length > 0
          - target_loopback.description | default('') == 'LAB - monitored by Ansible'
        fail_msg: "Loopback123 chưa khớp mô tả mong muốn"
```

Chạy với inventory lab:

```bash
ansible-playbook -i inventory/hosts.yml gather.yml \
  --limit ios-lab-01.example.internal
```

`observed_interfaces.gathered` là cấu hình **thực tế tại thời điểm thu thập** nhưng chỉ trong phạm vi mô hình của `ios_interfaces`. Nó không tự cung cấp đầy đủ trạng thái vận hành của đường truyền như link up/down, bộ đếm lỗi, BGP neighbor hoặc route convergence. Các kiểm tra vận hành đó cần module phù hợp hoặc lệnh show chuyên biệt.

Ví dụ tác vụ chỉ đọc thông tin vận hành:

```yaml
- name: Xem tóm tắt địa chỉ và trạng thái interface
  cisco.ios.ios_command:
    commands:
      - show ip interface brief
  register: interface_operational

- name: Hiển thị output đã đọc
  ansible.builtin.debug:
    var: interface_operational.stdout_lines
```

Chỉ sử dụng `ios_command` trên thiết bị mà bạn có quyền quản trị; nội dung output có thể nhạy cảm tùy lệnh. Đừng đặt dữ liệu nhạy cảm hay thông tin truy cập vào log CI/CD không kiểm soát.

### Lưu ý khi so sánh gathered với YAML mong muốn

Không phải trường nào cũng luôn được trả về ở dạng đầy đủ. Ví dụ cấu hình mặc định có thể bị lược bỏ; các giá trị trên thiết bị có thể được chuẩn hóa (chữ hoa/thường, cách biểu diễn hoặc giá trị mặc định) tùy parser. Vì vậy, việc so sánh toàn bộ danh sách `gathered == ios_interfaces_desired` có thể tạo báo động giả.

Khi audit một thuộc tính, hãy tìm đúng tài nguyên theo `name`, chuẩn hóa giá trị cần so sánh và xác định rõ chính sách: “bắt buộc có giá trị này” hay “mọi thuộc tính phải khớp hoàn toàn”. `assert` ở trên kiểm tra đúng một điều kiện về `description` và không suy diễn rằng cả thiết bị đã đạt chuẩn.

## 8. Áp dụng dữ liệu theo `state: merged` trong lab

Sau khi preview offline, đọc dữ liệu trên thiết bị và xác nhận tên interface, mới chạy playbook áp dụng. Ví dụ này chỉ cho phép hai **loopback trong lab**; không cấu hình trực tiếp cổng quản trị hoặc uplink.

**`configure.yml`**:

```yaml
---
- name: Cấu hình loopback IOS từ mô hình dữ liệu khai báo
  hosts: ios
  gather_facts: false
  serial: 1
  vars_files:
    - desired_interfaces.yml

  pre_tasks:
    - name: Chỉ cho phép đúng interface lab trong dữ liệu đầu vào
      ansible.builtin.assert:
        that:
          - ios_interfaces_desired | length > 0
          - >-
            (ios_interfaces_desired
             | map(attribute='name')
             | list
             | difference(['Loopback123', 'Loopback124'])
             | length) == 0
        fail_msg: "Chỉ hỗ trợ Loopback123 và Loopback124 trong lab này"

  tasks:
    - name: Gộp mô tả và trạng thái quản trị theo khai báo
      cisco.ios.ios_interfaces:
        config: "{{ ios_interfaces_desired }}"
        state: merged
      register: interface_change

    - name: Hiển thị việc có thay đổi hay không
      ansible.builtin.debug:
        msg: "changed={{ interface_change.changed | bool }}"

    - name: Đọc lại cấu hình interface để xác nhận
      cisco.ios.ios_interfaces:
        state: gathered
      register: interface_readback

    - name: Kiểm tra dữ liệu Loopback123 sau triển khai
      ansible.builtin.assert:
        that:
          - >-
            (interface_readback.gathered
             | selectattr('name', 'equalto', 'Loopback123')
             | selectattr('description', 'defined')
             | selectattr('description', 'equalto', 'LAB - monitored by Ansible')
             | list
             | length) == 1
        fail_msg: "Dữ liệu Loopback123 chưa đạt cấu hình mong muốn"
```

Các bước kiểm tra và triển khai:

```bash
# Kiểm tra cú pháp, inventory và phạm vi host
ansible-playbook -i inventory/hosts.yml configure.yml --syntax-check
ansible-playbook -i inventory/hosts.yml configure.yml --list-hosts

# Dự báo thay đổi nếu phiên bản module hỗ trợ đầy đủ check mode
ansible-playbook -i inventory/hosts.yml configure.yml \
  --check --diff --limit ios-lab-01.example.internal

# Chạy thật trên đúng thiết bị lab
ansible-playbook -i inventory/hosts.yml configure.yml \
  --limit ios-lab-01.example.internal

# Chạy lại để quan sát tính idempotent
ansible-playbook -i inventory/hosts.yml configure.yml \
  --limit ios-lab-01.example.internal
```

**Cách đọc kết quả:** `changed=true` ở task `ios_interfaces` có nghĩa module đã phát hiện và áp dụng thay đổi trong lượt chạy thật. Với dữ liệu đã đạt trạng thái mong muốn, lần chạy tiếp theo thường không có thay đổi. Tuy nhiên, điều này phụ thuộc vào phiên bản module, khả năng thiết bị, phạm vi mô hình và những thay đổi xảy ra giữa các lượt chạy.

`--check --diff` là bước dự báo hữu ích khi được module hỗ trợ, nhưng **không thay thế kiểm tra lệnh đã kết xuất, backup, thử trên lab và xác nhận sau thay đổi**. Một số phiên bản module hoặc thao tác mạng có giới hạn mô phỏng khác với module quản lý tệp trên Linux.

### Các khóa trả về khi áp dụng thay đổi

Nhiều network resource module có thể trả:

| Khóa | Ý nghĩa |
| --- | --- |
| `before` | Cấu hình tài nguyên trước thao tác, theo schema của module. |
| `after` | Trạng thái tài nguyên sau khi thao tác, khi module cung cấp. |
| `commands` | Lệnh CLI mà module đã áp dụng hoặc chuẩn bị áp dụng, tùy trạng thái/phiên bản. |
| `changed` | Cờ Ansible cho biết module ghi nhận thay đổi. |
| `gathered` | Dữ liệu đọc từ thiết bị với `state: gathered`. |
| `rendered` | Lệnh native từ đầu vào `config` với `state: rendered`. |
| `parsed` | Dữ liệu cấu trúc từ chuỗi `running_config` với `state: parsed`. |

Không giả định mọi khóa đều xuất hiện trong mọi trạng thái. Khi viết job báo cáo, kiểm tra `is defined` hoặc `default` và xem tài liệu `Return Values` của đúng module. Ví dụ có thể bật log lệnh theo chính sách, nhưng cần loại bỏ thông tin bí mật trước khi đưa ra báo cáo chung.

## 9. Khi nào dùng merged, replaced, overridden, deleted?

### `merged`: thay đổi nhỏ, hạn chế ảnh hưởng

Dùng khi muốn bổ sung hoặc sửa một số thuộc tính và cố ý giữ nguyên phần còn lại. Đây thường là điểm khởi đầu phù hợp khi mới đưa hạ tầng mạng vào quản lý cấu hình khai báo.

Ví dụ: chỉ cập nhật mô tả của `Loopback123`. Chọn đúng module, xem `rendered` offline và đọc `gathered` trước khi chạy.

### `replaced`: kiểm soát chặt một số đối tượng

Dùng khi cần đồng bộ **toàn bộ thuộc tính trong phạm vi resource module** cho các đối tượng đã nêu; những trường bị bỏ qua có thể được đưa về mặc định. Với interface quan trọng, kiểm tra xem module có quản lý `enabled`, `mtu`, `mode` hoặc các thuộc tính khác mà bạn không khai báo hay không.

Không áp dụng `replaced` chỉ với `description` nếu không biết thuộc tính còn lại sẽ được xử lý thế nào. Việc “đúng một trường mong muốn” có thể trở thành thay đổi nhiều trường trên interface đang mang lưu lượng.

### `overridden`: chỉ khi cấu hình có thẩm quyền trên cả nhóm tài nguyên

`overridden` có thể coi danh sách cung cấp là **toàn bộ tập tài nguyên** được quản lý và xóa/đặt lại cấu hình của những thực thể không được liệt kê. Với interface, điều đó có thể đụng đến interface quản trị và khiến mất kết nối.

Điều kiện tối thiểu trước khi cân nhắc:

- Đã lấy snapshot và lưu backup cấu hình.
- Có **console hoặc out-of-band access** được kiểm chứng, cùng cơ chế phục hồi.
- Đã xác định tất cả interface nằm trong phạm vi module, cả những interface không khai báo.
- Đã xem output offline và kiểm tra tình huống trên thiết bị lab tương đương.
- Có phê duyệt thay đổi, phạm vi host hẹp và cách dừng rollout.

### `deleted`: hiểu chính xác phạm vi xóa

Hành vi cụ thể thay đổi theo module. Với interface, có thể đặt lại mô tả hoặc thuộc tính quản lý; với VLAN/route, có thể loại bỏ tài nguyên. Cần đọc ví dụ `deleted` của đúng resource module và xác định mối phụ thuộc trước khi chạy. Với production, tránh dùng cấu hình rỗng hay trạng thái xóa chỉ vì muốn “dọn thử”.

## 10. Thiết kế dữ liệu có thể mở rộng giữa nhiều thiết bị

Để các playbook dễ tái sử dụng, đặt dữ liệu theo trách nhiệm:

```text
network-project/
├── inventory/
│   ├── staging/
│   │   ├── hosts.yml
│   │   ├── group_vars/
│   │   │   └── ios.yml
│   │   └── host_vars/
│   │       └── ios-lab-01.yml
│   └── production/
│       ├── hosts.yml
│       ├── group_vars/
│       │   └── ios.yml
│       └── host_vars/
│           └── ios-core-01.yml
├── roles/
│   └── network_interface_baseline/
│       ├── defaults/main.yml
│       └── tasks/main.yml
├── requirements.yml
└── configure.yml
```

Một số quy ước hữu ích:

1. **Chia biến theo loại tài nguyên.** Ví dụ `ios_interfaces_desired` cho thuộc tính interface, `ios_l3_interfaces_desired` cho IP, `ios_vlans_desired` cho VLAN. Tránh một biến `config` quá chung có schema không rõ.
2. **Phân biệt cấu hình chung và cá biệt.** Group variables dành cho thông số chung; host variables dành cho tên port và địa chỉ thực tế. Không giả định `GigabitEthernet0/1` cùng vai trò trên mọi switch.
3. **Gắn phiên bản collection với repo.** Cài từ `requirements.yml` để CI/staging/production cùng dùng schema đã kiểm thử; thay phiên bản module có thể thay cách parse/render hoặc các trường hỗ trợ.
4. **Đánh giá input trước khi chạm thiết bị.** Validate danh sách không rỗng, tên không trùng, mọi interface thuộc allowlist, kiểu dữ liệu chuẩn và dữ liệu đã được review.
5. **Giữ snapshot và lịch sử thay đổi.** Dùng `gathered` hoặc backup cấu hình theo loại thiết bị để có bằng chứng trước/sau; phân biệt snapshot quan sát với source of truth được phê duyệt trong Git.
6. **Tách bí mật khỏi dữ liệu cấu hình thông thường.** Dùng Ansible Vault hoặc secret manager cho credential; kiểm soát `no_log` và artifact log của CI/CD. Không đưa mật khẩu vào ví dụ YAML hoặc output debug.
7. **Chạy thử phạm vi nhỏ.** Dùng `--limit`, `serial: 1`, maintenance window và xác nhận trạng thái mạng (routing, link, adjacency), không chỉ trạng thái module.

Với roles, có thể dùng `tasks/main.yml` gọi resource module và lấy `config` từ biến có tên rõ ràng. Tuy nhiên, **đừng biến role thành một wrapper che mất hành vi của `state`**: người vận hành cần biết một lời gọi sẽ `merged` vài trường hay `overridden` cả nhóm tài nguyên.

## 11. Đánh giá drift và xác minh sau thay đổi

Quy trình gợi ý:

```mermaid
flowchart TD
    A["Nguồn cấu hình mong muốn trong Git"] --> B["Kiểm tra schema và phạm vi"]
    B --> C["state: rendered (offline)"]
    C --> D["state: gathered (đọc thiết bị)"]
    D --> E{"Dữ liệu có lệch chính sách?"}
    E -->|Không| F["Ghi nhận đã phù hợp"]
    E -->|Có| G["Review diff / phê duyệt"]
    G --> H["state: merged hoặc replaced có kiểm soát"]
    H --> I["Gặp lại trạng thái bằng gathered"]
    I --> J["Kiểm tra vận hành bằng show / telemetry"]
    J --> K["Lưu cấu hình nếu thiết bị yêu cầu"]
```

**Drift cấu hình** là khác biệt giữa mô hình mong muốn và cấu hình thực trong phạm vi resource module. Nhưng nguồn dữ liệu có thể có default bị lược bỏ, các trường không được module nhận diện, hoặc sự khác biệt do phiên bản collection. Vì vậy, cần xác định **những thuộc tính nào bắt buộc khớp** và chuẩn hóa dữ liệu trước khi so sánh.

**Drift vận hành** lại có thể xuất hiện dù cấu hình giống nhau: interface đúng `enabled: true` nhưng link vật lý vẫn down, peer định tuyến mất kết nối hoặc VLAN chưa đi qua uplink. Sau khi áp dụng resource module, cần kiểm tra trạng thái thực bằng `ios_command`, telemetry hoặc module facts phù hợp.

**Lưu cấu hình:** trên nhiều thiết bị IOS, việc sửa running-config chưa tự bảo đảm cấu hình sẽ tồn tại sau reboot. Hãy áp dụng quy trình backup/commit/persist của nền tảng; ví dụ module `cisco.ios.ios_config` có tùy chọn `save_when` cho môi trường phù hợp. Đừng lưu startup-config trước khi xác nhận thay đổi và có kế hoạch quay lui.

## 12. Lỗi thường gặp và cách điều tra

| Hiện tượng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| `couldn't resolve module/action cisco.ios.ios_interfaces` | Thiếu collection, môi trường Ansible khác, sai FQCN. | `ansible-galaxy collection list`, `ansible-doc` và cấu hình collection path. |
| `Connection type network_cli is not valid` hoặc plugin không tìm thấy | Thiếu `ansible.netcommon` hoặc cài đặt sai. | Kiểm tra collection, phiên bản và `ansible_connection`. |
| Không vào được enable mode | Thiếu quyền hoặc credential enable sai. | Kiểm tra `ansible_become_method: enable` và nguồn secret có quyền. |
| Lỗi về `config` hoặc `enabled` | YAML sai kiểu, dùng trường không có trong argspec, tên interface sai. | So sánh với `ansible-doc`, chạy `state: rendered` offline. |
| `parsed` trả thiếu thuộc tính | Input không đúng format `running_config` hoặc thuộc tính ngoài mô hình. | Lấy đúng đoạn `show running-config` và dùng resource module phù hợp. |
| `gathered` thành công nhưng interface down | `gathered` đọc cấu hình, không chứng minh operational state. | Kiểm tra `show ip interface brief` và log/link/telemetry. |
| `changed` lặp lại nhiều lần | Dữ liệu không ổn định, default/normalization khác, module/platform mismatch. | So sánh `before`/`after`, kết quả `gathered`, phiên bản collection. |
| Mất SSH sau khi dùng `overridden` | Xóa hoặc đặt lại cấu hình interface quản trị. | Khôi phục qua console/OOB, điều tra phạm vi state và quy tắc phê duyệt. |
| Kết quả sau reboot không còn | Chỉ sửa running-config, chưa lưu đúng quy trình thiết bị. | Kiểm tra startup-config/commit và chính sách persist của nền tảng. |

## 13. Checklist trước khi đưa resource modules vào vận hành

- [ ] Đã xác định đúng nền tảng, network OS, collection và resource module.
- [ ] Đã đọc argspec của module, đặc biệt kiểu `config` và các khóa cần thiết trong từng item.
- [ ] Dữ liệu YAML có nguồn rõ ràng, phiên bản được kiểm soát, tên tài nguyên chính xác và không trùng lặp.
- [ ] Không dùng schema của một hãng cho hãng khác khi chưa kiểm tra tương thích.
- [ ] Đã đánh giá ý nghĩa chính xác của `merged`, `replaced`, `overridden` và `deleted`.
- [ ] Đã chạy `rendered` offline, đối chiếu lệnh dự kiến và xác nhận không chạm cổng quản trị.
- [ ] Đã dùng `gathered` để xem cấu hình thật, hiểu giới hạn so sánh và những trường có thể bị lược bỏ.
- [ ] Khi dùng `parsed`, input theo đúng định dạng `running_config` mà module yêu cầu.
- [ ] Inventory, `ansible_connection`, `ansible_network_os` và quyền enable đã kiểm tra.
- [ ] Bí mật SSH/enable được quản lý an toàn bằng Vault hoặc secret manager.
- [ ] Đã backup, có console/OOB, phạm vi thiết bị rõ ràng và phương án cứu hộ khi mất kết nối.
- [ ] Đã chạy kiểm tra cú pháp, xem danh sách host và thử trên một thiết bị lab.
- [ ] Sau thay đổi, xác minh cả cấu hình tài nguyên lẫn trạng thái vận hành mạng.
- [ ] Chỉ lưu startup-config/commit khi đã xác nhận trạng thái đạt yêu cầu theo quy trình thiết bị.

Network resource modules giúp biến quản lý cấu hình mạng từ chuỗi lệnh rời rạc thành **mô hình dữ liệu đầu vào có thể kiểm tra và tái sử dụng**. `config` mô tả điều mong muốn; `state` xác định cách Ansible diễn giải điều đó; còn `rendered`, `parsed` và `gathered` giúp tách việc thiết kế, quan sát và thay đổi. Với quy trình kiểm chứng và giới hạn phạm vi rõ ràng, đội DevOps có thể quản lý nhiều thiết bị mạng nhất quán mà vẫn giữ khả năng phát hiện drift và phục hồi khi có sự cố.

### Tài liệu chính thức

- [Ansible — Network Resource Modules](https://docs.ansible.com/projects/ansible/latest/network/user_guide/network_resource_modules.html)
- [Ansible — Developing network resource modules: config và state](https://docs.ansible.com/projects/ansible/latest/network/dev_guide/developing_resource_modules_network.html)
- [Ansible — cisco.ios.ios_interfaces](https://docs.ansible.com/projects/ansible/latest/collections/cisco/ios/ios_interfaces_module.html)
- [Ansible — cisco.ios.ios_l3_interfaces](https://docs.ansible.com/projects/ansible/latest/collections/cisco/ios/ios_l3_interfaces_module.html)
- [Ansible — Cisco IOS platform options](https://docs.ansible.com/projects/ansible/latest/network/user_guide/platform_ios.html)
- [Ansible — Network connection options](https://docs.ansible.com/projects/ansible/latest/network/getting_started/network_connection_options.html)
