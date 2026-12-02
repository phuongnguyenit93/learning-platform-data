# Chọn collection theo hãng, nền tảng và phiên bản thiết bị

Khi dùng Ansible để quản lý thiết bị mạng, việc biết thiết bị do **Cisco, Arista hay Juniper** sản xuất chỉ là điểm khởi đầu. Cùng một hãng có thể có nhiều dòng thiết bị chạy **hệ điều hành mạng khác nhau**; cùng một hệ điều hành có nhiều phiên bản firmware với tính năng, cú pháp CLI và API khác nhau. Vì vậy, lựa chọn collection phải trả lời được ba câu hỏi: **thiết bị thực sự chạy nền tảng nào, kết nối bằng giao thức nào và phiên bản thiết bị có được bộ công cụ đó hỗ trợ không?**

Bài này thuộc chương **Thiết bị mạng** trong lộ trình tự động hóa cấu hình hạ tầng bằng Ansible. Kiến thức liên kết với inventory, kết nối, playbook, module, biến Jinja2, roles, collections, Ansible Vault và quy trình kiểm tra trước thay đổi. Mục tiêu cuối cùng là chọn đúng bộ plugin/module để quản lý nhiều thiết bị nhất quán, đồng thời tránh đẩy lệnh cấu hình sai vào thiết bị production.

> **Nguyên tắc:** Không chọn collection chỉ dựa trên thương hiệu, tên model hoặc phiên bản Ansible. Hãy đối chiếu đồng thời **network OS → phiên bản network OS → transport/API → collection và phiên bản collection → ansible-core → module/tính năng cụ thể**.

## 1. Mục tiêu học tập

Sau khi hoàn thành bài, bạn có thể:

- Phân biệt **hãng sản xuất**, **dòng thiết bị**, **network OS**, **phiên bản network OS** và **phiên bản collection**.
- Chọn collection tương ứng với Cisco IOS/IOS XE, NX-OS, IOS XR, Arista EOS, Junos hoặc VyOS trong các ví dụ phổ biến.
- Hiểu vai trò của `ansible.netcommon`, connection plugin, `ansible_network_os` và FQCN của module.
- Tìm đúng tài liệu về nền tảng, yêu cầu phiên bản `ansible-core`, dependency, giao thức và các module được hỗ trợ.
- Ghi cố định phiên bản trong `requirements.yml`, xác minh bằng `ansible-galaxy`/`ansible-doc` và kiểm tra trước khi triển khai.
- Nhận biết tình huống phải dừng lại xác minh thay vì áp dụng một collection theo suy đoán.

## 2. Phân biệt năm thông tin thường bị trộn lẫn

Ví dụ một thiết bị trong mạng có thể được mô tả như sau:

```text
Hãng            : Cisco
Dòng/model      : Catalyst (ví dụ một model chạy IOS XE)
Network OS      : IOS XE
Phiên bản OS    : 17.x (chỉ là minh họa)
Giao thức       : CLI qua SSH
Collection      : cisco.ios
ansible_network_os : cisco.ios.ios
Module ví dụ    : cisco.ios.ios_command
```

Đây là **các lớp thông tin khác nhau**:

| Khái niệm | Câu hỏi trả lời | Ví dụ |
| --- | --- | --- |
| Hãng | Ai sản xuất thiết bị? | Cisco, Arista, Juniper |
| Model/dòng phần cứng | Thiết bị vật lý thuộc họ nào? | Catalyst, Nexus, một dòng Juniper |
| Network OS/platform | Hệ điều hành hoặc API nào điều khiển thiết bị? | IOS XE, NX-OS, IOS XR, EOS, Junos |
| Phiên bản phần mềm thiết bị | Firmware/release hiện chạy là gì? | IOS XE 17.x, NX-OS 9.x, EOS 4.x |
| Collection | Gói module, plugin và nội dung Ansible nào được cài trên **control node**? | `cisco.ios`, `cisco.nxos`, `arista.eos` |
| Phiên bản collection | Bản phát hành của nội dung tự động hóa | Ví dụ `cisco.ios` 11.6.0 |
| Phiên bản ansible-core | Bộ máy Ansible thực thi playbook trên controller | Ví dụ 2.16 hoặc phiên bản tương thích khác |

Đừng đánh đồng `cisco.ios` phiên bản **11.6.0** với thiết bị IOS phiên bản **11.6.0**: con số thứ nhất thuộc **collection**, con số thứ hai (nếu có) thuộc **hệ điều hành thiết bị**. Hai hệ thống version có vòng đời và phạm vi tương thích riêng.

Tương tự, một máy Cisco Nexus chạy NX-OS không nên tự động được xử lý bằng module `cisco.ios.*` chỉ vì thiết bị cũng mang nhãn Cisco.

## 3. Vì sao thiết bị mạng cần collection chuyên biệt?

Phần lớn thiết bị mạng không giống một Linux server có Python và filesystem mà Ansible có thể thao tác trực tiếp qua các module Unix thông thường. Ansible thường chạy logic của network module **trên control node**, rồi tương tác với thiết bị thông qua CLI, NETCONF hoặc HTTP API.

```mermaid
flowchart LR
    A["Playbook + inventory<br/>trên control node"] --> B["ansible-core<br/>+ collections"]
    B --> C{"Connection plugin"}
    C -->|"network_cli / SSH"| D["CLI thiết bị"]
    C -->|"netconf / SSH"| E["NETCONF thiết bị"]
    C -->|"httpapi / HTTPS"| F["API thiết bị"]
    D --> G["Trạng thái và cấu hình thiết bị"]
    E --> G
    F --> G
```

Mỗi collection có thể cung cấp:

- **Modules:** đọc trạng thái, lưu backup hoặc điều chỉnh cấu hình; ví dụ `cisco.ios.ios_command` và `cisco.ios.ios_config`.
- **Cliconf plugin:** hiểu cách tương tác CLI của platform, nhận prompt và xử lý chế độ cấu hình.
- **Httpapi/netconf plugins:** tích hợp API hoặc giao thức cấu hình trên thiết bị hỗ trợ.
- **Resource modules:** quản lý một loại tài nguyên như interface, VLAN, BGP hoặc ACL theo cấu trúc khai báo.
- **Tài liệu và metadata:** phiên bản, yêu cầu `ansible-core`, release notes và thông tin về các khả năng hỗ trợ.

**`ansible.netcommon`** là collection chứa nhiều thành phần giao tiếp chung như `ansible.netcommon.network_cli`, `ansible.netcommon.netconf`, `ansible.netcommon.httpapi` và một số module CLI dùng chung. Collection này **không thay thế** tất cả các collection nền tảng: vẫn thường cần `cisco.ios`, `arista.eos`, v.v. để Ansible hiểu đặc điểm thiết bị.

Không phải mọi thiết bị đều được quản lý tốt bằng một module chung. Nếu việc thay đổi cấu hình yêu cầu xử lý ngữ nghĩa tài nguyên, khác biệt firmware hoặc API riêng của hãng, nên ưu tiên module/platform collection được nhà duy trì tài liệu hóa cho trường hợp đó.

## 4. Bảng chọn collection theo hệ điều hành mạng

Bảng sau là **điểm bắt đầu tra cứu**, không phải cam kết mọi model hay release đều tương thích. Hãy kiểm tra tài liệu collection và ma trận hỗ trợ thực tế tại thời điểm sử dụng.

| Thiết bị hoặc hệ điều hành | Collection cần tra cứu | `ansible_network_os` thường dùng | Module đọc thử |
| --- | --- | --- | --- |
| Cisco IOS, IOS XE | `cisco.ios` | `cisco.ios.ios` | `cisco.ios.ios_command` |
| Cisco NX-OS trên Nexus | `cisco.nxos` | `cisco.nxos.nxos` | `cisco.nxos.nxos_command` |
| Cisco IOS XR | `cisco.iosxr` | `cisco.iosxr.iosxr` | `cisco.iosxr.iosxr_command` |
| Arista EOS | `arista.eos` | `arista.eos.eos` | `arista.eos.eos_command` |
| Juniper Junos | `junipernetworks.junos` | `junipernetworks.junos.junos` | `junipernetworks.junos.junos_command` |
| VyOS | `vyos.vyos` | `vyos.vyos.vyos` | `vyos.vyos.vyos_command` |

### Cùng hãng Cisco nhưng ba nền tảng khác nhau

- **IOS/IOS XE:** bắt đầu với `cisco.ios`. Một số tính năng IOS XE có API/mô hình dữ liệu và đặc trưng phiên bản riêng; việc collection phù hợp không tự xác nhận module nào cũng hoạt động trên mọi release.
- **NX-OS:** bắt đầu với `cisco.nxos`; có thể giao tiếp bằng CLI qua SSH hoặc NX-API khi thiết bị và module hỗ trợ.
- **IOS XR:** bắt đầu với `cisco.iosxr`; các lựa chọn CLI hoặc NETCONF tùy module/nền tảng.

Không đổi `ansible_network_os` thành `cisco.ios.ios` cho thiết bị NX-OS chỉ để playbook hết báo lỗi plugin: đó là sửa sai tên nền tảng, có thể khiến prompt, lệnh và parsing lệch hoàn toàn.

### Các nền tảng khác cũng có lựa chọn riêng

- **Arista EOS:** collection `arista.eos`; có thể dùng CLI SSH hoặc eAPI thông qua connection plugin phù hợp.
- **Junos:** collection `junipernetworks.junos`; thường dùng NETCONF sau khi bật NETCONF trên thiết bị và cài dependency trên controller. Có trường hợp dùng CLI SSH.
- **VyOS:** collection `vyos.vyos` với connection `network_cli` cho các module CLI tương ứng.

**Lưu ý về Junos và bản phân phối Ansible:** tài liệu cộng đồng hiện ghi nhận `junipernetworks.junos` đã bị **loại khỏi gói Ansible 14**. Điều này **không đồng nghĩa** với việc mọi thiết bị Junos không thể tự động hóa nữa: vẫn có thể cài collection riêng qua `ansible-galaxy collection install junipernetworks.junos` nếu có phiên bản phù hợp. Cần đặc biệt kiểm tra tình trạng duy trì, deprecation, dependency và hỗ trợ của collection trước khi chọn cho dự án mới.

## 5. Chọn giao thức kết nối trước khi chọn module

Network OS chưa đủ để quyết định đường kết nối. Một nền tảng có thể hỗ trợ nhiều giao thức:

| Connection plugin | Giao thức | Dùng khi |
| --- | --- | --- |
| `ansible.netcommon.network_cli` | CLI trên SSH | Thiết bị hỗ trợ SSH CLI và collection có plugin tương ứng |
| `ansible.netcommon.netconf` | NETCONF, thường qua SSH | Thiết bị đã bật NETCONF và module/plugin có hỗ trợ |
| `ansible.netcommon.httpapi` | HTTP/HTTPS API | Thiết bị đã bật API như eAPI hoặc NX-API và module tương ứng hỗ trợ |

Không phải mọi dấu ✓ trong bảng hỗ trợ platform đều có nghĩa **mọi module** của collection dùng được qua mọi connection type. Cần xem mục **Requirements** của module cụ thể và trang **Platform Options**.

Ví dụ nhóm thiết bị Cisco IOS dùng SSH CLI:

```yaml
---
ansible_connection: ansible.netcommon.network_cli
ansible_network_os: cisco.ios.ios
ansible_user: netops
```

Ví dụ Junos dùng NETCONF:

```yaml
---
ansible_connection: ansible.netcommon.netconf
ansible_network_os: junipernetworks.junos.junos
ansible_user: netops
```

Những ví dụ trên mới khai báo **cách Ansible kết nối**. Để kết nối thành công, thiết bị còn cần bật service tương ứng, có route/firewall, credentials đúng và dependency trên controller (ví dụ `ncclient` cho NETCONF). **Không nhầm SSH CLI với NETCONF chỉ vì cả hai có thể sử dụng kết nối SSH**.

### Phân biệt ba tên gọi quan trọng

```yaml
- name: Lấy phiên bản Cisco IOS (đọc trạng thái)
  cisco.ios.ios_command:
    commands:
      - show version
```

Trong ví dụ này:

1. **`cisco.ios`** là tên collection đã được cài.
2. **`cisco.ios.ios`** là giá trị `ansible_network_os` ở inventory/group vars, chọn platform plugin khi dùng connection phù hợp.
3. **`cisco.ios.ios_command`** là tên đầy đủ **FQCN của module** gọi trong playbook.

Ba chuỗi này liên quan nhưng **không thay thế cho nhau**. `ansible_network_os` không phải chỗ điền tên một module như `cisco.ios.ios_command`.

## 6. Phiên bản thiết bị ảnh hưởng thế nào tới quyết định?

Một collection có thể bao gồm nhiều module cho cùng hệ điều hành, nhưng từng module có thể phụ thuộc vào:

- **Lệnh CLI hoặc lược đồ API** xuất hiện từ một phiên bản firmware nhất định.
- **Đời thiết bị và feature/license**: một module quản lý BGP hoặc EVPN không có nghĩa mọi model đều hỗ trợ tính năng đó.
- **Giao thức được bật**: thiết bị có thể hỗ trợ SSH CLI nhưng không có NETCONF/eAPI hoặc chưa kích hoạt endpoint.
- **Đặc điểm parser**: cùng lệnh `show` có thể khác output giữa hai release; collection/module mới hơn có thể đã sửa parser hoặc cũng có thể bỏ hỗ trợ phiên bản cũ.
- **Quy trình áp dụng cấu hình**: commit, rollback/checkpoint, cấu hình ứng viên, enable mode hoặc startup/running config có thể khác.

Ví dụ, tài liệu **Cisco NX-OS Platform Options** có ma trận hỗ trợ theo **họ Nexus và phiên bản NX-OS tối thiểu**. Do đó, với một Nexus N9k đang chạy firmware rất cũ, câu hỏi đúng không chỉ là “đã cài `cisco.nxos` chưa?” mà là “**model, NX-OS release, giao thức và module định dùng có nằm trong phạm vi đã kiểm thử không?**”.

Nếu phiên bản thiết bị ngoài phạm vi tài liệu:

1. **Không khẳng định tương thích** chỉ dựa vào việc lệnh `show version` vẫn trả kết quả.
2. Tìm release notes, support matrix, issue tracker và hướng dẫn nâng cấp của collection/vendor.
3. Kiểm tra module trên lab hoặc thiết bị đại diện với đúng model/firmware.
4. Nếu không có bằng chứng, đánh dấu **chưa xác nhận hỗ trợ**, trao đổi với nhóm vận hành/vendor trước khi thay đổi production.

**Một module hoạt động để đọc không đủ chứng minh module thay đổi cấu hình an toàn.** Lệnh đọc trạng thái có thể thành công dù module cấu hình bị giới hạn bởi privilege, parser hoặc API version.

## 7. Phiên bản `ansible-core` và collection là hai vòng đời khác nhau

Collection phát hành độc lập với `ansible-core`. Hai bản Ansible được cài theo hai cách khác nhau cũng có thể chứa tập collection khác nhau:

- `ansible-core` chứa engine và các thành phần builtin, **không bao gồm mặc định mọi network collection**.
- Gói cộng đồng `ansible` có tập collections kèm theo, nhưng **danh sách thay đổi qua từng bản phát hành**.
- Collection cài riêng bằng `ansible-galaxy` có vòng đời và phiên bản riêng; nâng `ansible-core` không bảo đảm collection cũng được nâng.

Để chọn đúng phiên bản, kiểm tra đồng thời:

| Tầng | Cần xác minh |
| --- | --- |
| `ansible-core` | Phiên bản controller, danh sách phiên bản được collection hỗ trợ |
| Collection nền tảng | Phiên bản phát hành, module cần dùng, changelog/deprecation |
| `ansible.netcommon` | Phiên bản và các dependency tương thích của connection plugin |
| Controller | Python runtime và thư viện cần cho giao thức như `ncclient` |
| Network OS | Model, firmware, API/CLI và đặc điểm cấu hình |
| Runtime/pipeline | Có cài đúng phiên bản trong CI/execution environment hay chỉ cài trên máy người viết? |

Ví dụ ở thời điểm tài liệu tham khảo được tra cứu, trang collection `cisco.ios` ghi phiên bản **11.6.0** với yêu cầu `ansible-core` **2.16.0 trở lên**. Con số này **không phải quy tắc cố định cho tương lai**: khi dùng bản collection khác, hãy xem trang của chính phiên bản đó và thông tin tương thích thực tế.

Nếu hệ thống đang dùng `ansible-core` cũ, không nên tự chọn **collection mới nhất**. Có thể cần nâng controller theo kế hoạch hoặc chọn một bản collection còn tương thích, được bảo trì và đã được kiểm thử với thiết bị mục tiêu.

## 8. Quy trình chọn collection theo sáu bước

Có thể dùng quy trình sau trước khi chấp thuận một thiết bị mới vào phạm vi tự động hóa:

```mermaid
flowchart TD
    A["1. Ghi nhận hãng, model,<br/>network OS + release"] --> B["2. Xác định giao thức<br/>SSH CLI, NETCONF, HTTP API"]
    B --> C["3. Tìm collection nền tảng<br/>và module cần dùng"]
    C --> D{"4. Ma trận tương thích<br/>đầy đủ?"}
    D -->|Không| E["Dừng chọn bản mặc định;<br/>tra docs / vendor, thử lab"]
    D -->|Có| F["5. Khóa phiên bản<br/>collection + dependencies"]
    E --> D
    F --> G["6. Read-only test,<br/>check mode và staging"]
    G --> H{"Kết quả đạt?"}
    H -->|Không| E
    H -->|Có| I["Đưa vào inventory chuẩn<br/>và quy trình review"]
```

### Bước 1 — Thu thập dữ liệu từ thiết bị

Với quyền đọc phù hợp, người vận hành hoặc hệ thống quản lý tài sản ghi lại **hostname, hãng, model, network OS, firmware, serial nếu chính sách cho phép, tính năng và giao thức quản trị**. Các lệnh kiểu `show version` tùy platform; không dùng một câu lệnh tùy ý chung cho mọi hãng nếu thiết bị không hỗ trợ.

### Bước 2 — Kiểm tra transport thực sự khả dụng

Xác nhận SSH CLI, NETCONF hoặc HTTP API đã bật theo chính sách. Kiểm tra routing, firewall, cổng, TLS và authentication. Không bật một API kém an toàn chỉ vì playbook mẫu sử dụng giao thức đó.

### Bước 3 — Chọn collection và đúng module

Ví dụ với Cisco NX-OS cần quản lý VLAN: tra `cisco.nxos` và module `cisco.nxos.nxos_vlans`, rồi đọc **từng trang tài liệu module** về trạng thái khai báo, connection requirements và khả năng tương thích. Với EOS, tìm module cùng mục đích trong `arista.eos`, chứ không thay namespace trên tên module của Cisco và cho rằng tham số luôn giống nhau.

### Bước 4 — Đối chiếu version và chính sách hỗ trợ

Đọc release notes, mục “Supported ansible-core versions”, platform options, support matrix/firmware và các dependency. Nếu phiên bản cũ bị deprecated hoặc không còn duy trì, cân nhắc đường nâng cấp và kiểm chứng trong lab.

### Bước 5 — Ghi phụ thuộc và khóa phiên bản

Đặt phiên bản collection trong `requirements.yml` và dùng cùng bộ phiên bản trên máy phát triển, CI và execution environment. Mỗi lần nâng phiên bản cần có PR, đọc changelog, thử lại nhiệm vụ quan trọng và xác nhận rollback.

### Bước 6 — Xác minh trên thiết bị mẫu trước khi cấu hình

Kiểm tra inventory, module availability, connection, thực thi lệnh đọc, backup, rồi mới đến thử thay đổi nhỏ trên staging. Với mạng production, đánh giá mất kết nối, rollback và cơ chế commit/confirm riêng của platform.

## 9. Thực hành: chọn collection cho IOS và EOS

Thí nghiệm này minh họa **lựa chọn collection, kết nối và lệnh đọc trạng thái**. Để thực sự chạy, cần có thiết bị hoặc máy mô phỏng IOS/EOS phù hợp, dịch vụ SSH và tài khoản hợp lệ; đây **không phải** một lab tự tạo thiết bị.

### Bước 1 — Cấu trúc thư mục trên control node

```text
network-lab/
├── requirements.yml
├── inventories/
│   └── lab/
│       ├── hosts.yml
│       └── group_vars/
│           ├── ios.yml
│           └── eos.yml
└── show-versions.yml
```

### Bước 2 — Khai báo collections cần thiết

File `requirements.yml`:

```yaml
---
collections:
  - name: ansible.netcommon
    version: "==8.7.1"
  - name: cisco.ios
    version: "==11.6.0"
  - name: arista.eos
    version: "==12.3.0"
```

Các số phiên bản trên **minh họa cách pin phiên bản đã được tài liệu liệt kê tại thời điểm biên soạn**, không phải khuyến nghị luôn dùng các số này. Trước khi cài, xác minh chúng tương thích với phiên bản `ansible-core`, Python, dependency và network OS của bạn. Nếu gặp xung đột, hãy điều chỉnh **toàn bộ bộ phiên bản** rồi kiểm tra lại, không bỏ pin tùy tiện.

Cài trên **control node**:

```bash
ansible --version
ansible-galaxy collection install -r requirements.yml
ansible-galaxy collection list

# Xem cú pháp và requirements của module vừa cài.
ansible-doc cisco.ios.ios_command
ansible-doc arista.eos.eos_command
```

Nếu chỉ cài `ansible-core`, cần chắc chắn `ansible.netcommon` và collection nền tảng đã có. Trong môi trường CI, nên cài collections từ cùng file requirements và chạy trong môi trường Python/Ansible đã khóa phiên bản.

### Bước 3 — Phân nhóm thiết bị theo OS

File `inventories/lab/hosts.yml`:

```yaml
---
all:
  children:
    ios:
      hosts:
        rtr-ios.lab.example.test:
          ansible_host: rtr-ios.lab.example.test
    eos:
      hosts:
        sw-eos.lab.example.test:
          ansible_host: sw-eos.lab.example.test
```

Các tên `.example.test` chỉ là **placeholder**. Chúng không tương ứng thiết bị có thể kết nối. Khi dùng thật, thay bằng địa chỉ/hostname của lab được phép quản lý.

File `inventories/lab/group_vars/ios.yml`:

```yaml
---
ansible_connection: ansible.netcommon.network_cli
ansible_network_os: cisco.ios.ios
ansible_user: netops
```

File `inventories/lab/group_vars/eos.yml`:

```yaml
---
ansible_connection: ansible.netcommon.network_cli
ansible_network_os: arista.eos.eos
ansible_user: netops
```

Vì cả hai platform trong ví dụ đều có CLI SSH, ta chọn `network_cli`. **Điều khác nhau là `ansible_network_os` và module**. Nếu EOS dùng eAPI thay cho CLI, bạn phải đối chiếu connection `httpapi`, cấu hình endpoint, các tùy chọn TLS và module hỗ trợ thay vì chỉ đổi một chuỗi tùy tiện.

Ví dụ giả định SSH key/SSH agent phù hợp. Nếu dùng mật khẩu, quản lý qua **Ansible Vault hoặc secret manager** và giới hạn quyền đọc; không ghi `ansible_password` rõ vào Git. Người vận hành chỉ nên cấp quyền thiết bị phù hợp với công việc thử nghiệm.

### Bước 4 — Playbook đọc phiên bản theo từng hệ điều hành

File `show-versions.yml`:

```yaml
---
- name: Đọc phiên bản trên Cisco IOS hoặc IOS XE
  hosts: ios
  gather_facts: false
  tasks:
    - name: Thực hiện lệnh show version qua CLI
      cisco.ios.ios_command:
        commands:
          - show version
      register: ios_version
      changed_when: false

    - name: Hiển thị kết quả trên controller
      ansible.builtin.debug:
        var: ios_version.stdout_lines

- name: Đọc phiên bản trên Arista EOS
  hosts: eos
  gather_facts: false
  tasks:
    - name: Thực hiện lệnh show version qua CLI
      arista.eos.eos_command:
        commands:
          - show version
      register: eos_version
      changed_when: false

    - name: Hiển thị kết quả trên controller
      ansible.builtin.debug:
        var: eos_version.stdout_lines
```

Các task ở đây chỉ gọi lệnh **đọc trạng thái**. Kết quả có thể chứa model, serial, phiên bản và thông tin quản trị nội bộ; lưu và chia sẻ output theo chính sách của tổ chức.

### Bước 5 — Kiểm tra trước khi thực thi

```bash
ansible-inventory -i inventories/lab/hosts.yml --graph
ansible-playbook -i inventories/lab/hosts.yml \
  show-versions.yml --syntax-check
ansible-playbook -i inventories/lab/hosts.yml \
  show-versions.yml --list-hosts
```

Sau khi xác nhận inventory, credentials và thiết bị lab đúng:

```bash
ansible-playbook -i inventories/lab/hosts.yml \
  show-versions.yml --limit ios

ansible-playbook -i inventories/lab/hosts.yml \
  show-versions.yml --limit eos
```

**Mục tiêu quan sát:** một control node đọc được thông tin từ hai hệ điều hành mạng khác nhau, mỗi nhóm dùng một network OS plugin và module phù hợp. Nếu thiếu thiết bị thật hoặc lab, dừng ở bước kiểm tra tĩnh; không khẳng định đã xác minh kết nối.

## 10. Ví dụ đối chiếu với Junos và NETCONF

Với một Juniper chạy Junos hỗ trợ NETCONF, cấu hình nhóm điển hình có thể là:

```yaml
---
ansible_connection: ansible.netcommon.netconf
ansible_network_os: junipernetworks.junos.junos
ansible_user: netops
```

Cần chuẩn bị thêm:

1. Đảm bảo NETCONF đã bật và có thể truy cập trên thiết bị (thường dùng SSH, cổng NETCONF do hệ thống quy định).
2. Cài `ncclient` trong Python environment của control node nếu connection/plugin yêu cầu.
3. Cài **`junipernetworks.junos`** bằng `ansible-galaxy collection install` nếu không nằm trong bản phân phối Ansible hiện dùng.
4. Xác minh version collection tương thích với `ansible-core` và release Junos của thiết bị.
5. Chọn module Junos và đọc tài liệu xem có yêu cầu CLI hay NETCONF, đặc biệt với module thay đổi cấu hình.

Ví dụ kiểm tra dependency và collection trên controller:

```bash
python -m pip show ncclient
ansible-galaxy collection list
ansible-doc junipernetworks.junos.junos_command
```

Không nên chuyển thiết bị Junos sang `ansible.netcommon.network_cli` chỉ vì lỗi kết nối NETCONF mà chưa tìm nguyên nhân: có thể backend NETCONF chưa bật, đường mạng bị chặn hoặc thiếu dependency. Cấu hình kết nối phải dựa trên khả năng và chính sách của thiết bị, đồng thời khớp với module cụ thể.

## 11. Dùng resource modules đúng phạm vi

Khi cần quản lý VLAN/interface, ưu tiên đọc tài liệu **resource module** tương ứng trong collection thay vì gửi một chuỗi lệnh CLI chung cho mọi thiết bị.

Ví dụ minh họa cách **thu thập** trạng thái VLAN từ Cisco IOS bằng resource module (cần collection, thiết bị và phiên bản hỗ trợ):

```yaml
---
- name: Thu thập VLAN trên thiết bị IOS
  hosts: ios
  gather_facts: false
  tasks:
    - name: Lấy cấu hình VLAN hiện tại
      cisco.ios.ios_vlans:
        state: gathered
      register: vlan_state

    - name: Hiển thị cấu trúc dữ liệu thu thập
      ansible.builtin.debug:
        var: vlan_state.gathered
```

Ở đây `state: gathered` nhằm đọc dữ liệu mà **không yêu cầu sửa VLAN**; khả năng hoạt động thực tế vẫn phụ thuộc firmware, module version và quyền truy cập. Khi viết task tạo/sửa/xóa VLAN, cần xem rõ các trạng thái được module hỗ trợ như `merged`, `replaced`, `overridden` hoặc `deleted` (nếu có), vì có trạng thái có phạm vi tác động rất rộng.

**Không giả định** module `cisco.ios.ios_vlans` có tham số/hành vi giống hệt `arista.eos.eos_vlans` hoặc `cisco.nxos.nxos_vlans`. Chúng có thể cùng mô hình tài nguyên nhưng vẫn khác support matrix và đặc điểm nền tảng.

### Collection chung có đủ không?

`ansible.netcommon.cli_command` có thể giúp gọi một số lệnh CLI với nhiều platform qua `network_cli`. Nó hữu ích cho thao tác quan sát đơn giản, nhưng không làm biến mất khác biệt về cú pháp cấu hình, parser và semantics.

Ví dụ:

```yaml
- name: Đọc phiên bản qua CLI chung nếu platform hỗ trợ
  ansible.netcommon.cli_command:
    command: show version
  register: device_version
  changed_when: false
```

Với thiết bị không có lệnh `show version`, cách này không phù hợp. Với thay đổi cấu hình phức tạp, module chuyên biệt theo platform thường cho khả năng kiểm soát rõ hơn.

## 12. Ưu tiên tương thích và khả năng bảo trì khi chọn version

Đừng chỉ nhìn xem lệnh `ansible-galaxy collection install` đã chạy thành công hay chưa. Một lựa chọn đáng tin cậy cần:

- **Chính sách phiên bản:** dùng bản phát hành rõ ràng, có thông tin hỗ trợ `ansible-core` và không có deprecation quan trọng với module cần dùng.
- **Dependency rõ ràng:** đảm bảo `ansible.netcommon`, thư viện Python, connection plugin và API tương thích.
- **Tài liệu nền tảng:** kiểm tra hardware family, network OS release, transport và feature cụ thể.
- **Khả năng tái hiện:** lưu `requirements.yml`, version Python/`ansible-core` và cấu hình execution environment.
- **Kiểm tra hồi quy:** trước khi nâng collection, thử đọc trạng thái, backup và các task cấu hình quan trọng trên thiết bị mẫu.
- **Nguồn phân phối tin cậy:** dùng Ansible Galaxy/Automation Hub hoặc registry nội bộ đã được duyệt, xác minh nguồn/tính toàn vẹn theo khả năng hỗ trợ.

### Pin phiên bản và quản lý nâng cấp

`ansible-galaxy` hỗ trợ biểu thức phiên bản, ví dụ:

```bash
# Minh họa cú pháp cài một phiên bản cố định.
ansible-galaxy collection install 'cisco.ios:==11.6.0'

# Kiểm tra những collection đang cài và phiên bản của chúng.
ansible-galaxy collection list
```

Trên một môi trường Linux/macOS, dấu nháy đơn quanh biểu thức phiên bản giữ cho shell không diễn giải ký tự đặc biệt. Trong `requirements.yml`, có thể viết `version: "==11.6.0"` và không phải phụ thuộc vào cú pháp shell.

Đừng cập nhật collection bằng bản mới nhất trên production mà không đọc release notes. Một phiên bản mới có thể thêm module, đổi parser, bỏ API cũ hoặc thay yêu cầu `ansible-core`. Tương tự, nâng firmware trên switch/router cũng có thể khiến playbook cũ cần thử lại.

## 13. Kiểm tra triển khai và giới hạn của check mode

Một quy trình nên chia thành nhiều mức:

| Mức | Công cụ | Trả lời câu hỏi |
| --- | --- | --- |
| 1 | `ansible --version`, `ansible-galaxy collection list` | Controller có đúng engine và collection không? |
| 2 | `ansible-doc <FQCN>` | Module tồn tại, có requirements và options nào? |
| 3 | `ansible-inventory --graph`, `--list-hosts` | Host/nhóm nào sẽ bị chọn? |
| 4 | `--syntax-check` và lint | Playbook có lỗi cú pháp, định dạng, quy tắc nào dễ nhận biết? |
| 5 | Module đọc trạng thái như `ios_command` | SSH/NETCONF/API và module hoạt động trên **thiết bị mẫu** không? |
| 6 | Backup và `--check --diff` nếu được module hỗ trợ | Dự đoán tác động trước khi đổi cấu hình |
| 7 | Canary/staging + kiểm tra sau chạy | Hệ thống có đạt trạng thái mong muốn và duy trì kết nối không? |

**Lưu ý:** không phải module mạng nào cũng hỗ trợ `check_mode` và `diff_mode` đầy đủ. Nhiều thao tác thay đổi mạng có hiệu ứng làm mất phiên quản trị hoặc cần commit/confirm, reboot hoặc restart routing process. Một kết quả `--check` không có thay đổi **không chứng minh** thiết bị không bị ảnh hưởng khi chạy thật.

Ngoài ra, `--diff` và backup cấu hình có thể chứa tên host, địa chỉ mạng, khóa hoặc password đã hash; cần bảo vệ artifact, repository, log CI và quyền đọc. Không công bố running configuration đầy đủ để chứng minh bài thực hành.

Khi sửa thiết bị production, nên có kế hoạch rollback dựa trên tính năng nền tảng (checkpoint/rollback, commit confirmed hoặc sao lưu cấu hình phù hợp), chọn cửa sổ bảo trì và giới hạn thiết bị bằng `--limit`/`serial` khi cần. **Git revert một playbook không tự khôi phục cấu hình trên thiết bị**.

## 14. Khi nào phải dừng và xác minh thêm?

Một vài tình huống cần thận trọng:

| Tình huống | Quyết định hợp lý |
| --- | --- |
| Biết tên hãng nhưng chưa biết network OS/release | Thu thập thông tin platform và firmware trước |
| Thiết bị Cisco mới nhưng là NX-OS, playbook dùng `cisco.ios.*` | Chuyển sang khảo sát `cisco.nxos` và module tương ứng |
| Collection cài được nhưng module báo chưa hỗ trợ feature | Kiểm tra support matrix, firmware, module version, license |
| Không có SSH CLI nhưng có NETCONF | Đánh giá `netconf` và collection/plugin hỗ trợ, không ép dùng `network_cli` |
| `junipernetworks.junos` không đi kèm gói Ansible hiện tại | Cài và quản lý collection riêng nếu phù hợp; xem tình trạng bảo trì |
| Collection mới yêu cầu `ansible-core` cao hơn controller hiện tại | Chọn bộ version tương thích hoặc lập kế hoạch nâng controller |
| Lệnh đọc thành công nhưng task cấu hình báo lỗi | Kiểm tra quyền, chế độ cấu hình, API và tài liệu module |
| Firmware không nằm trong phạm vi hỗ trợ công bố | Không tự xác nhận tương thích; thử lab và trao đổi vendor/nhà duy trì |
| Chạy thử có khả năng mất kết nối với chính thiết bị | Chuẩn bị kênh quản trị dự phòng và rollback trước |

## 15. Xử lý lỗi thường gặp

### `couldn't resolve module/action 'cisco.ios.ios_command'`

Đây thường là vấn đề trên **control node**: collection `cisco.ios` chưa cài, không nằm trong collection search path hoặc phiên bản/đường dẫn sai. Kiểm tra:

```bash
ansible-galaxy collection list
ansible-doc cisco.ios.ios_command
```

### `network os cisco.ios.ios is not supported` hoặc không tải được plugin

Kiểm tra `ansible_network_os` có đúng tên plugin trong collection đang cài không, `ansible.netcommon` có tồn tại không và phiên bản các collection có tương thích với `ansible-core` không. Đừng thay bằng tên plugin của hệ điều hành khác chỉ để vượt qua lỗi.

### Connection timeout hoặc authentication failed

Đây thường là vấn đề đường truyền hoặc xác thực: inventory host/port sai, SSH/API chưa bật, firewall chặn, key hoặc mật khẩu không đúng, hoặc user thiếu quyền. Trước khi kết luận module lỗi, xác minh connection type và endpoint thật của thiết bị.

### `show version` thành công nhưng module cấu hình thất bại

Lệnh đọc có thể thành công trong khi thao tác cấu hình cần **enable**, quyền bổ sung, API khác hoặc parser phù hợp. Với platform hỗ trợ enable mode, có thể cần cấu hình:

```yaml
ansible_become: true
ansible_become_method: enable
```

Các giá trị này **không áp dụng máy móc cho mọi nền tảng**; đọc tài liệu platform để biết có hỗ trợ enable mode và cách cung cấp `become_password` an toàn. Nếu thiết bị không hỗ trợ mô hình này, hãy dùng phương thức đặc thù được collection hướng dẫn.

### Nâng collection xong playbook hoạt động khác

Xem changelog, porting guide, phiên bản `ansible-core`, dependency, các thay đổi về cú pháp hoặc plugin. Thử cùng playbook trên thiết bị lab trước khi nâng toàn bộ production. Pin lại bản tương thích chỉ là một phương án tạm nếu có kế hoạch khắc phục nguyên nhân.

## 16. Bài tập tình huống

### Tình huống A — Một hãng, hai hệ điều hành

Nhóm vận hành có:

- Thiết bị A: Cisco Catalyst chạy IOS XE 17.x.
- Thiết bị B: Cisco Nexus chạy NX-OS 9.x.
- Cả hai đều cho phép quản trị CLI qua SSH.

**Câu hỏi:** nên chọn cùng một collection hay hai collection, và chọn `ansible_network_os` nào?

**Gợi ý đáp án:** thường chọn `cisco.ios` với `cisco.ios.ios` cho thiết bị A, `cisco.nxos` với `cisco.nxos.nxos` cho thiết bị B; có thể cùng dùng `ansible.netcommon.network_cli` nếu modules/platform hỗ trợ. Sau đó vẫn phải tra support matrix theo **model cụ thể và firmware**.

### Tình huống B — Junos có NETCONF, controller vừa nâng Ansible

Sau khi nhóm nâng gói Ansible, playbook Junos báo thiếu `junipernetworks.junos.junos_config`.

**Câu hỏi:** lỗi có chắc do Junos firmware không?

**Gợi ý đáp án:** chưa chắc. Kiểm tra `ansible-galaxy collection list`, xác định collection đã được cài riêng hay chưa (vì không còn đi kèm Ansible 14), xem `ansible-doc` và dependencies; sau đó mới kiểm tra kết nối NETCONF, `ncclient` và thiết bị.

### Tình huống C — Module có sẵn nhưng thiết bị cũ

Collection mới nhất có module quản lý BGP. Router ở một firmware cũ không nằm trong ma trận được công bố, nhưng `show version` chạy được.

**Câu hỏi:** có thể kết luận module BGP sẽ hoạt động an toàn không?

**Gợi ý đáp án:** không. Cần đối chiếu ma trận hỗ trợ và tính năng từng module, thử trên lab có đúng model/firmware, xác định rollback và quyền truy cập. Đọc được `show version` chỉ chứng minh một đường giao tiếp cơ bản hoạt động.

### Tình huống D — Hai môi trường CI khác nhau

Laptop dùng `cisco.ios` 11.x, CI dùng 9.x, firmware thiết bị giống nhau nhưng output parser khác.

**Câu hỏi:** nên xử lý thế nào để kết quả lặp lại?

**Gợi ý đáp án:** chuẩn hóa và pin bộ `ansible-core`, collections, Python dependencies trong requirements/execution environment; cùng thử trên lab rồi đưa thay đổi version qua PR. Đừng giả định “cùng tên collection” tức là “cùng hành vi”.

## 17. Checklist trước khi phê duyệt collection cho production

- [ ] Đã xác định chính xác **vendor, model, network OS và firmware** của nhóm thiết bị.
- [ ] Đã xác nhận giao thức quản trị thực tế (SSH CLI/NETCONF/HTTP API) và chính sách mạng.
- [ ] Đã tra collection nền tảng phù hợp, `ansible_network_os` và **module FQCN** theo chức năng.
- [ ] Đã đọc **support matrix, module requirements, release notes** và các deprecation liên quan.
- [ ] Đã đối chiếu yêu cầu `ansible-core`, Python và `ansible.netcommon`/dependencies.
- [ ] Đã pin phiên bản và dùng cùng runtime trên máy người phát triển, CI, controller triển khai.
- [ ] Đã kiểm tra quyền thiết bị, lưu trữ credentials và Ansible Vault/secret backend.
- [ ] Đã chạy lint/syntax/inventory, kiểm tra đọc trạng thái và backup trên thiết bị thử nghiệm.
- [ ] Đã đánh giá `--check --diff` có hỗ trợ không, giới hạn rollout và kế hoạch rollback.
- [ ] Đã ghi nhận kết quả kiểm thử **trên đúng model và firmware**, không đánh đồng với việc cài collection thành công.

## Ghi nhớ

- **Collection gắn với network platform**, thường không gắn với tên hãng chung chung. Cisco IOS/IOS XE, NX-OS và IOS XR dùng những collection khác nhau.
- **Phiên bản firmware, collection và `ansible-core` là ba hệ phiên bản độc lập**; phải kiểm tra tương thích từng cặp và chức năng cụ thể.
- **`ansible.netcommon` cung cấp các connection plugin chung**; module và platform plugins thường nằm ở collection chuyên biệt.
- **`ansible_network_os`, `ansible_connection` và FQCN module là ba khái niệm khác nhau**.
- **Pin version, thử lệnh chỉ đọc, kiểm tra trên lab và review thay đổi** trước khi cấu hình thiết bị production; không coi cài đặt thành công là bằng chứng hỗ trợ.

### Tài liệu tham khảo

- [Ansible — How Network Automation is Different](https://docs.ansible.com/projects/ansible/latest/network/getting_started/network_differences.html): kiến trúc controller, connection plugins và platform collections.
- [Ansible — Platform Options](https://docs.ansible.com/projects/ansible/latest/network/user_guide/platform_index.html): ma trận network OS, `ansible_network_os`, CLI/NETCONF/HTTP API.
- [Ansible — Cisco IOS collection](https://docs.ansible.com/projects/ansible/latest/collections/cisco/ios/index.html): danh mục modules và yêu cầu phiên bản Ansible.
- [Ansible — Cisco NX-OS Platform Options](https://docs.ansible.com/projects/ansible/latest/network/user_guide/platform_nxos.html): connection và ma trận hỗ trợ phần cứng/firmware.
- [Ansible — Arista EOS collection](https://docs.ansible.com/projects/ansible/latest/collections/arista/eos/index.html): danh mục modules theo EOS.
- [Ansible — Juniper Junos collection](https://docs.ansible.com/projects/ansible/latest/collections/junipernetworks/junos/): thông báo trạng thái phân phối và cách cài riêng.
- [Ansible — NETCONF-enabled Platform Options](https://docs.ansible.com/projects/ansible/latest/network/user_guide/platform_netconf_enabled.html): yêu cầu NETCONF và `ncclient`.
- [Ansible — ansible.netcommon](https://docs.ansible.com/projects/ansible/latest/collections/ansible/netcommon/): kết nối chung và các module network.
- [Ansible — Installing collections](https://docs.ansible.com/projects/ansible/latest/collections_guide/collections_installing.html): pin version, `requirements.yml` và `ansible-galaxy`.
