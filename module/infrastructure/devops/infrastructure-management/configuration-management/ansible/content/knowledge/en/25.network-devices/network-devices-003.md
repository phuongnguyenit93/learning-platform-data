# Cấu hình `network_cli`, `httpapi` hoặc `netconf` theo module hỗ trợ

## 1. Vì sao thiết bị mạng cần cách kết nối khác máy Linux?

Trong quản lý hạ tầng với Ansible, máy Linux thông thường có thể chạy module qua SSH và Python trên máy đích. Router, switch, firewall và một số thiết bị mạng lại cung cấp **CLI quản trị**, **HTTP API** hoặc **NETCONF**. Nhiều thiết bị không cho chạy Python theo cách Ansible quản lý máy chủ, nên chỉ đổi `hosts` trong playbook Linux sang tên switch sẽ không đủ.

Với thiết bị mạng, cần chọn đồng thời ba thành phần:

1. **Collection và module** thực hiện thao tác, ví dụ `cisco.ios.ios_command`, `arista.eos.eos_config` hoặc `junipernetworks.junos.junos_config`.
2. **Connection plugin** truyền yêu cầu đến thiết bị: `ansible.netcommon.network_cli`, `ansible.netcommon.httpapi` hoặc `ansible.netcommon.netconf`.
3. **`ansible_network_os`** định danh nền tảng và giúp Ansible chọn đúng các plugin tương thích, ví dụ `cisco.ios.ios`, `arista.eos.eos`, `junipernetworks.junos.junos`.

Chọn sai một trong ba thành phần có thể khiến task không kết nối, dùng sai cú pháp hoặc xử lý kết quả không đúng, dù thông tin đăng nhập chính xác.

Trong module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`, bài này vận dụng inventory, biến Jinja2, playbook và collections để kết nối mạng nhất quán trên nhiều thiết bị, bảo vệ bí mật bằng Vault và kiểm tra thay đổi trước khi áp dụng.

Sau bài học, bạn có thể:

- Giải thích chính xác sự khác nhau giữa SSH CLI, API qua HTTP(S) và NETCONF qua SSH.
- Tra cứu **module được hỗ trợ bởi connection nào** trước khi cấu hình inventory.
- Tổ chức `group_vars` cho từng hệ điều hành mạng, lưu credentials riêng với Ansible Vault.
- Viết playbook kiểm tra kết nối bằng lệnh chỉ đọc, sau đó dùng module cấu hình phù hợp.
- Chẩn đoán lỗi giao thức, chứng chỉ, phân quyền, phiên bản collection và timeout.

> **Nguyên tắc lựa chọn:** Không chọn `network_cli`, `httpapi` hoặc `netconf` chỉ vì thiết bị mở cổng SSH/HTTPS. Phải xác nhận **module cụ thể**, collection phiên bản đang dùng và **API được bật trên thiết bị** cùng hỗ trợ kiểu kết nối đó.

## 2. Ba kiểu kết nối và điều kiện sử dụng

| Kiểu kết nối | Kênh giao tiếp | Điều kiện trên thiết bị | Ví dụ thường gặp | Điểm cần lưu ý |
| --- | --- | --- | --- | --- |
| `ansible.netcommon.network_cli` | Phiên CLI liên tục qua SSH | Có CLI SSH và plugin nền tảng tương thích | Cisco IOS/IOS XE; Arista EOS qua CLI | Xử lý prompt, enable mode, output text; cú pháp lệnh phụ thuộc OS |
| `ansible.netcommon.httpapi` | API qua HTTP/HTTPS, kết nối persistent | Có API tương thích đã bật và HTTPAPI plugin của nền tảng | Arista EOS eAPI qua HTTPS | Cần đúng API path, TLS, xác thực và module hỗ trợ; không phải mọi REST API đều tương thích |
| `ansible.netcommon.netconf` | NETCONF RPC/XML qua SSH subsystem | Thiết bị có NETCONF server; controller có `ncclient` | Junos, hoặc thiết bị khác hỗ trợ NETCONF | Có khái niệm datastore, RPC, commit/candidate tùy nền tảng; khác với SSH CLI |

Không nên xem ba kiểu kết nối là ba cách đồng nghĩa. Cùng một thiết bị có thể hỗ trợ hai kiểu kết nối, nhưng **một module** có thể chỉ hỗ trợ một trong hai. Ví dụ:

| Nền tảng và module | `network_cli` | `httpapi` | `netconf` |
| --- | :---: | :---: | :---: |
| Cisco IOS với `cisco.ios.ios_command` hoặc `cisco.ios.ios_config` | Có | Không phải lựa chọn của các module này | Không phải lựa chọn của các module này |
| Arista EOS với `arista.eos.eos_command` hoặc `arista.eos.eos_config` | Có | Có, thông qua eAPI | Không phải lựa chọn của các module này |
| Junos với `junipernetworks.junos.junos_config` | Không phải đường cấu hình được khuyến nghị | Không phải lựa chọn của module này | Có, đường kết nối được khuyến nghị |
| Thiết bị hỗ trợ chuẩn NETCONF với `ansible.netcommon.netconf_get` | Không | Không | Có, với NETCONF server và plugin phù hợp |

Ma trận trên là **ví dụ cụ thể**, không phải danh sách toàn bộ hệ điều hành mạng hoặc module hiện có. Các collection có thể bổ sung hoặc thay đổi khả năng hỗ trợ qua phiên bản phát hành. Để quyết định chính xác, kiểm tra tài liệu của **đúng module và phiên bản được cài** bằng `ansible-doc`.

### Sơ đồ cách chọn đường kết nối

```mermaid
flowchart TD
    A["Chọn module và thao tác cần làm"] --> B{"Module hỗ trợ giao thức nào?"}
    B -->|CLI qua SSH| C["network_cli"]
    B -->|API HTTP/HTTPS| D["httpapi"]
    B -->|NETCONF RPC| E["netconf"]
    C --> F["Đặt ansible_network_os và cấu hình SSH"]
    D --> G["Bật API, HTTPS và kiểm tra chứng chỉ"]
    E --> H["Bật NETCONF, cài ncclient, kiểm tra cổng"]
    F --> I["Kiểm tra đọc trạng thái trên một thiết bị"]
    G --> I
    H --> I
    I --> J{"Task đọc trạng thái thành công?"}
    J -->|Không| K["Sửa kết nối / quyền / phiên bản"]
    K --> I
    J -->|Có| L["Mới thử task cấu hình trong lab"]
```

## 3. Phân biệt `ansible_connection`, `ansible_network_os` và FQCN

Xem ví dụ cho Cisco IOS:

```yaml
ansible_connection: ansible.netcommon.network_cli
ansible_network_os: cisco.ios.ios
```

- `ansible_connection` chỉ định **cách truyền thông**, ở đây là SSH đến CLI.
- `ansible_network_os` cho biết **loại thiết bị**, để Ansible nạp plugin làm việc với CLI/NETCONF/HTTPAPI tương ứng của nền tảng.
- Tên module trong task, ví dụ `cisco.ios.ios_command`, là **FQCN** (`Fully Qualified Collection Name`): nó xác định module nào sẽ nhận các lệnh.

Không được nhầm `cisco.ios.ios` (giá trị nền tảng) với `cisco.ios.ios_command` (tên module). Cũng không được đặt `ansible_connection: ssh` rồi kỳ vọng lệnh `show version` tự chạy như module dành cho Linux.

Với network connection persistent, nhiều network modules và action plugins sử dụng môi trường thực thi/controller thay vì chạy file Python thông thường trên router. Điều này giải thích vì sao các ví dụ mạng thường đặt `gather_facts: false` và dùng module chuyên dụng `ios_command`, `eos_command`, `netconf_get`, v.v.

**Không dùng `ansible.builtin.ping` để chứng minh thiết bị mạng đã sẵn sàng**: module này kiểm tra khả năng chạy Python của phương thức kết nối cho managed node, không tương đương ICMP ping hay kiểm tra CLI/API/NETCONF. Cũng không mặc định `ansible.builtin.command`, `ansible.builtin.shell`, `ansible.builtin.copy` sẽ hoạt động như trên Linux.

## 4. Chuẩn bị collections và môi trường điều khiển

Trong môi trường học, kiểm tra phiên bản Ansible và các collections trước:

```bash
ansible --version
ansible-galaxy collection list
ansible-doc -t connection ansible.netcommon.network_cli
ansible-doc -t connection ansible.netcommon.httpapi
ansible-doc -t connection ansible.netcommon.netconf
```

Nếu môi trường chưa có các collections cần thiết, ví dụ:

```bash
ansible-galaxy collection install ansible.netcommon
ansible-galaxy collection install cisco.ios
ansible-galaxy collection install arista.eos
ansible-galaxy collection install junipernetworks.junos
```

Đối với production, hãy **chốt phiên bản đã kiểm thử** trong `requirements.yml` và build image/execution environment có dependencies phù hợp; các lệnh cài đặt trên chỉ minh họa cách bổ sung collections cho lab.

Riêng NETCONF yêu cầu `ncclient` trong **đúng Python environment** được Ansible controller hoặc execution environment sử dụng:

```bash
# Minh họa cho virtualenv dùng chạy Ansible
python -m pip install ncclient
```

Nếu dùng containerized execution environment, cài `ncclient` ở **bước build image**, không cài trên router. Ngoài `ncclient`, một số modules hoặc kiểu định dạng output còn cần dependencies Python riêng; hãy đọc `Requirements` trong tài liệu module.

Để xác định một module hỗ trợ kiểu kết nối nào, tra cứu:

```bash
ansible-doc -t module cisco.ios.ios_command
ansible-doc -t module cisco.ios.ios_config
ansible-doc -t module arista.eos.eos_command
ansible-doc -t module arista.eos.eos_config
ansible-doc -t module junipernetworks.junos.junos_config
ansible-doc -t module ansible.netcommon.netconf_get
```

Tài liệu module và trang **Platform Options** của từng hãng thường có bảng `Connections available` cùng những điều kiện riêng như `enable`, cổng NETCONF hoặc API eAPI.

## 5. Tổ chức inventory cho thiết bị đa nền tảng

Giả sử lab gồm một router Cisco IOS, một switch Arista EOS và một thiết bị Junos. Ta tách các biến theo nhóm thiết bị thay vì chèn mọi tham số vào từng host:

```text
network-automation/
├── inventories/
│   └── lab/
│       ├── hosts.yml
│       └── group_vars/
│           ├── ios.yml
│           ├── eos.yml
│           ├── junos.yml
│           ├── ios/
│           │   └── vault.yml
│           ├── eos/
│           │   └── vault.yml
│           └── junos/
│               └── vault.yml
├── read-only.yml
└── change-lab.yml
```

Ba tệp `vault.yml` là **tệp được mã hóa bằng Ansible Vault**, không ghi các mật khẩu vào tài liệu, log hoặc Git dưới dạng plaintext. Nội dung và cách đặt tên bên trong sẽ khớp với các biến tham chiếu trong `group_vars`.

`inventories/lab/hosts.yml`:

```yaml
---
all:
  children:
    ios:
      hosts:
        ios-rtr-01:
          ansible_host: 192.0.2.11
    eos:
      hosts:
        eos-sw-01:
          ansible_host: 192.0.2.21
    junos:
      hosts:
        junos-rtr-01:
          ansible_host: 192.0.2.31
```

Các địa chỉ `192.0.2.0/24` dùng cho tài liệu, **không phải thiết bị thật**. Đổi thành địa chỉ quản trị hợp lệ của lab. Trong inventory này, `ios`, `eos` và `junos` là các nhóm có tên trùng tệp `group_vars`; nhóm nào được nạp thì những host thuộc nhóm sẽ nhận biến của nhóm đó.

### 5.1. Cisco IOS: `network_cli`

`inventories/lab/group_vars/ios.yml`:

```yaml
---
ansible_connection: ansible.netcommon.network_cli
ansible_network_os: cisco.ios.ios
ansible_port: 22
ansible_user: automation
ansible_password: "{{ vault_ios_login_password }}"

# Cisco IOS có thể cần enable mode cho lệnh đặc quyền.
ansible_become: true
ansible_become_method: enable
ansible_become_password: "{{ vault_ios_enable_password }}"
```

Thiết bị cần bật SSH quản trị, tài khoản có quyền tương ứng và phương thức xác thực phù hợp. `become_method: enable` **khác `sudo` của Linux**: nó yêu cầu thiết bị chuyển sang chế độ có đặc quyền. Chỉ bật `ansible_become` và cấu hình `ansible_become_password` khi hệ điều hành và chính sách quyền thực sự yêu cầu. Nếu SSH dùng khóa/SSH agent được hỗ trợ, không nhất thiết phải lưu mật khẩu đăng nhập.

### 5.2. Arista EOS: `httpapi` qua eAPI

`inventories/lab/group_vars/eos.yml`:

```yaml
---
ansible_connection: ansible.netcommon.httpapi
ansible_network_os: arista.eos.eos
ansible_user: automation
ansible_password: "{{ vault_eos_api_password }}"

# eAPI phải đã bật trên thiết bị và công bố qua HTTPS.
ansible_httpapi_use_ssl: true
ansible_httpapi_validate_certs: true
ansible_httpapi_port: 443
```

Ở đây `httpapi` là connection plugin chuyên cho API của thiết bị mạng, được kết hợp với **`arista.eos.eos` HTTPAPI plugin** để trao đổi theo giao thức eAPI. Không cần tự viết HTTP `POST` cho từng task mạng vì module `arista.eos.eos_command`/`eos_config` thực hiện việc đó.

**Điều kiện bắt buộc trước khi chạy:** eAPI đã được bật trên EOS, firewall cho phép controller kết nối đến cổng HTTPS được cấu hình, tài khoản có quyền API và chứng chỉ có thể xác thực. Với CA nội bộ, có thể cấu hình `ansible_httpapi_ca_path` đến CA bundle tin cậy nếu phiên bản `ansible.netcommon` hỗ trợ. Không giải quyết lỗi bằng cách đặt `ansible_httpapi_validate_certs: false` rồi đem nguyên cấu hình vào production.

Nếu EOS chưa bật eAPI, có thể thực hiện bước khởi tạo qua CLI SSH với `network_cli` và module `arista.eos.eos_eapi` (theo hướng dẫn của collection), hoặc bật eAPI bằng quy trình vận hành thiết bị. Sau đó mới chuyển nhóm EOS sang `httpapi`.

### 5.3. Junos: `netconf` qua SSH subsystem

`inventories/lab/group_vars/junos.yml`:

```yaml
---
ansible_connection: ansible.netcommon.netconf
ansible_network_os: junipernetworks.junos.junos
ansible_port: 830
ansible_user: automation
ansible_password: "{{ vault_junos_netconf_password }}"
```

NETCONF thông thường dùng SSH subsystem ở cổng **830**, nhưng thiết bị có thể dùng cổng khác; phải lấy cấu hình thực tế làm căn cứ. Cần bật NETCONF trên Junos, đảm bảo ACL quản trị và cài `ncclient` tại controller. Với Junos, `ansible_become: true`/`enable` của IOS không phải cấu hình mặc định phù hợp.

Nếu Junos chưa bật NETCONF nhưng đã truy cập được CLI, hướng dẫn chính thức mô tả dùng kết nối `network_cli` và module `junipernetworks.junos.junos_netconf` để bật dịch vụ, hoặc cấu hình thủ công trước. Không thể đổi thẳng `ansible_connection` sang `netconf` khi SSH NETCONF subsystem vẫn bị tắt.

## 6. Tại sao cần Vault cho thông tin kết nối?

Những biến như `ansible_password` và `ansible_become_password` là **thông tin xác thực**. Nếu lưu plaintext trong `group_vars` rồi commit, dữ liệu có thể bị lộ qua repository, CI output hoặc máy điều khiển.

Tạo mỗi file bí mật bằng Ansible Vault, ví dụ:

```bash
ansible-vault create inventories/lab/group_vars/ios/vault.yml
ansible-vault create inventories/lab/group_vars/eos/vault.yml
ansible-vault create inventories/lab/group_vars/junos/vault.yml
```

Trong trình soạn thảo do Vault mở, khai báo các khóa tương ứng. Ví dụ **cấu trúc trước khi được mã hóa**, chỉ dùng placeholder để minh họa, không phải secret hợp lệ:

```yaml
---
vault_ios_login_password: "<lay-tu-secret-store>"
vault_ios_enable_password: "<lay-tu-secret-store>"
```

Với EOS/Junos, đặt `vault_eos_api_password` và `vault_junos_netconf_password` trong tệp Vault của nhóm tương ứng. Các file sau khi tạo phải ở dạng **Ansible Vault encrypted file**. Thay vì cung cấp secret thật trong ví dụ hoặc commit plaintext, hãy nhập vào Vault/secret manager qua kênh an toàn.

Chạy playbook có Vault qua `--ask-vault-pass` trong lab hoặc `--vault-id` với nguồn khóa do tổ chức quản lý trong CI:

```bash
ansible-playbook -i inventories/lab/hosts.yml read-only.yml \
  --ask-vault-pass --limit ios-rtr-01
```

Vault bảo vệ bí mật **khi lưu trữ**, nhưng không tự bảo vệ mọi log, output hoặc session khi chạy. Không đặt `no_log: false` cho task có thể in credential; hạn chế log debug ở mức kết nối và bảo vệ quyền đọc các bản backup cấu hình thiết bị.

## 7. Playbook kiểm tra kết nối theo từng loại thiết bị

Mục tiêu đầu tiên là **đọc thông tin trạng thái**, không thay đổi cấu hình. Tệp `read-only.yml` dưới đây chứa ba plays riêng; mỗi play chỉ nhắm thiết bị thuộc một nhóm:

```yaml
---
- name: Đọc trạng thái Cisco IOS qua network_cli
  hosts: ios
  gather_facts: false
  tasks:
    - name: Chạy show version trên IOS
      cisco.ios.ios_command:
        commands:
          - show version
      register: ios_show

    - name: Xác nhận có kết quả từ thiết bị IOS
      ansible.builtin.assert:
        that:
          - ios_show.stdout | length > 0
        fail_msg: "Không thu được phản hồi show version từ IOS"

- name: Đọc trạng thái Arista EOS qua httpapi eAPI
  hosts: eos
  gather_facts: false
  tasks:
    - name: Chạy show version trên EOS
      arista.eos.eos_command:
        commands:
          - show version
      register: eos_show

    - name: Xác nhận có kết quả từ eAPI
      ansible.builtin.assert:
        that:
          - eos_show.stdout | length > 0
        fail_msg: "Không thu được phản hồi show version từ EOS"

- name: Đọc running datastore của Junos qua NETCONF
  hosts: junos
  gather_facts: false
  tasks:
    - name: Đọc một phần cấu hình system của Junos
      ansible.netcommon.netconf_get:
        source: running
        filter: "<configuration><system/></configuration>"
      register: junos_system
      no_log: true

    - name: Xác nhận NETCONF trả về dữ liệu
      ansible.builtin.assert:
        that:
          - junos_system.stdout is defined
          - junos_system.stdout | length > 0
        fail_msg: "NETCONF chưa trả về dữ liệu"
      no_log: true
```

Các task này chỉ đọc, nhưng nội dung `show version` hoặc cấu hình Junos có thể chứa dữ liệu nội bộ (hostname, phiên bản, địa chỉ hay thông tin cấu hình). Bài mẫu **chỉ assert có kết quả**, không in toàn bộ output ra terminal. Tùy mục đích giám sát, nên bổ sung bộ lọc hoặc lưu bản backup vào kho an toàn thay vì dùng `debug: var=...` tràn lan.

### Khi nào chọn module đọc nào?

- `cisco.ios.ios_command`: dùng lệnh ở **EXEC mode** như `show version`, `show interfaces`. Muốn thay đổi cấu hình IOS, dùng `cisco.ios.ios_config` hoặc resource module tương ứng; `ios_command` không dành để chạy lệnh configuration mode.
- `arista.eos.eos_command`: đọc trạng thái EOS qua CLI hoặc eAPI theo `ansible_connection` của nhóm. Muốn cấu hình, dùng `arista.eos.eos_config` hoặc resource module.
- `ansible.netcommon.netconf_get`: truy xuất cấu hình/trạng thái qua NETCONF. Lưu ý cấu trúc XML filter và capabilities thay đổi theo thiết bị/YANG model. Với Junos có thể dùng các modules riêng trong `junipernetworks.junos` khi phù hợp.

Vì `gather_facts: false`, playbook không chạy `ansible.builtin.setup` kiểu máy chủ Linux. Nếu cần facts của thiết bị mạng, dùng **module facts chuyên dụng** như `cisco.ios.ios_facts`, `arista.eos.eos_facts` hoặc `junipernetworks.junos.junos_facts` theo tài liệu collection và kiểu kết nối được hỗ trợ.

## 8. Thay đổi cấu hình: module phải khớp connection

Sau khi playbook chỉ đọc hoạt động, mới thử thay đổi nhỏ **trên thiết bị lab được phép cấu hình**, ưu tiên tài nguyên không ảnh hưởng đường quản trị.

### 8.1. IOS: `ios_config` với SSH CLI

Task cấu hình mô tả trên loopback giả định:

```yaml
- name: Đặt mô tả Loopback123 trên IOS trong lab
  cisco.ios.ios_config:
    parents: interface Loopback123
    lines:
      - description Managed by Ansible lab
    backup: true
    save_when: changed
```

`parents` xác định section cần chỉnh sửa, `lines` là lệnh cấu hình mong muốn. Module so sánh với running config để tránh gửi lại lệnh không cần thiết trong trường hợp hỗ trợ. `save_when: changed` có nghĩa lưu vào startup config **nếu module đã tạo thay đổi**, còn `backup: true` tạo backup cấu hình hiện tại trên controller, có thể chứa thông tin nhạy cảm. Bảo vệ thư mục backup và kiểm tra đường khôi phục trước khi áp dụng.

### 8.2. EOS: `eos_config` với eAPI

Cùng thao tác tương tự trên Arista EOS:

```yaml
- name: Đặt mô tả Loopback123 trên EOS trong lab
  arista.eos.eos_config:
    parents: interface Loopback123
    lines:
      - description Managed by Ansible lab
    backup: true
    save_when: changed
```

Module `eos_config` hỗ trợ kết nối CLI hoặc eAPI; **`ansible_connection` từ inventory** quyết định đường giao tiếp. Không thay module EOS bằng module IOS chỉ vì hai thiết bị có vài lệnh CLI giống nhau.

### 8.3. Junos: `junos_config` với NETCONF

Ví dụ dùng cú pháp `set` hợp lệ trên Junos lab để đặt mô tả loopback:

```yaml
- name: Đặt mô tả lo0.123 trên Junos trong lab
  junipernetworks.junos.junos_config:
    lines:
      - set interfaces lo0 unit 123 description "Managed by Ansible lab"
    backup: true
    confirm: 5
```

Với `confirm: 5`, cấu hình được commit theo cơ chế **commit confirmed** và có thể tự rollback nếu không xác nhận trong khoảng thời gian quy định, tùy tính năng/phiên bản thiết bị. Sau khi kiểm tra kết nối và trạng thái dịch vụ đạt yêu cầu, xác nhận commit bằng một task riêng:

```yaml
- name: Xác nhận commit Junos sau khi đã kiểm tra
  junipernetworks.junos.junos_config:
    confirm_commit: true
```

Không chạy task xác nhận commit một cách vô điều kiện nếu bước xác minh chưa thành công. Cần thiết kế `block`/`rescue` hoặc quy trình thao tác phù hợp để tránh xác nhận cấu hình khiến mất đường truy cập quản trị. Cấu hình NETCONF có thể có candidate datastore, lock/commit và transaction semantics khác CLI; đọc kỹ module của nền tảng trước khi đưa vào production.

### Bảng chọn module phù hợp với tác vụ

| Nhu cầu | IOS qua `network_cli` | EOS qua `httpapi`/`network_cli` | Junos qua `netconf` |
| --- | --- | --- | --- |
| Đọc version/thông tin vận hành | `cisco.ios.ios_command` | `arista.eos.eos_command` | Modules Junos hỗ trợ NETCONF hoặc NETCONF RPC phù hợp |
| Đọc cấu hình hiện tại | `ios_command`/`ios_config` với thao tác phù hợp | `eos_command`/`eos_config` | `ansible.netcommon.netconf_get` hoặc `junos_config` cho backup |
| Chỉnh sửa cấu hình | `cisco.ios.ios_config` | `arista.eos.eos_config` | `junipernetworks.junos.junos_config` |
| Quản lý tài nguyên có cấu trúc | Các resource modules `cisco.ios` | Các resource modules `arista.eos` | Modules Junos/NETCONF được hỗ trợ |

Đối với thay đổi lớn và cần idempotence tốt, nên cân nhắc **resource modules** có cấu trúc (ví dụ interfaces, VLANs, L3 interfaces) thay vì lắp chuỗi CLI thủ công. Nhưng resource module cũng có giới hạn về phiên bản OS, model dữ liệu và `state`; phải xác nhận chính xác trước khi sử dụng.

## 9. Kiểm tra kết nối trước khi chạy thay đổi

### Kiểm tra inventory và phiên bản

```bash
ansible-inventory -i inventories/lab/hosts.yml --graph
ansible-galaxy collection list

# Đọc tài liệu plugin và module từ những version đang cài.
ansible-doc -t connection ansible.netcommon.network_cli
ansible-doc -t connection ansible.netcommon.httpapi
ansible-doc -t connection ansible.netcommon.netconf
ansible-doc -t module arista.eos.eos_command
```

`ansible-inventory --graph` giúp xác nhận nhóm và host được nhắm tới. `ansible-inventory --host` có thể hiển thị dữ liệu bí mật đã giải mã; không đưa output dạng này vào log hoặc ticket nếu có credentials.

### Kiểm tra cú pháp và giới hạn một thiết bị

```bash
# Kiểm tra playbook trước khi kết nối.
ansible-playbook -i inventories/lab/hosts.yml \
  read-only.yml --syntax-check

# Xem những host nào nằm trong phạm vi.
ansible-playbook -i inventories/lab/hosts.yml \
  read-only.yml --list-hosts

# Chạy thử trên một router IOS.
ansible-playbook -i inventories/lab/hosts.yml \
  read-only.yml --ask-vault-pass --limit ios-rtr-01

# Chạy thử trên một thiết bị EOS.
ansible-playbook -i inventories/lab/hosts.yml \
  read-only.yml --ask-vault-pass --limit eos-sw-01

# Chạy thử trên Junos qua NETCONF.
ansible-playbook -i inventories/lab/hosts.yml \
  read-only.yml --ask-vault-pass --limit junos-rtr-01
```

Trong các lệnh trên, `--limit` chọn host theo inventory. Đó là cách tốt để phát hiện lỗi kết nối hoặc sai plugin trên một thiết bị trước khi chạy nhiều thiết bị. Playbook ví dụ không thay đổi cấu hình, nhưng phải dùng thông tin xác thực thật và thiết bị lab có giao thức tương ứng đã bật.

### Khi nào dùng `--check` và `--diff`?

```bash
ansible-playbook -i inventories/lab/hosts.yml \
  change-lab.yml --ask-vault-pass --limit ios-rtr-01 --check --diff
```

`--check` và `--diff` có thể hữu ích cho `ios_config`, `eos_config` hoặc modules hỗ trợ; **không phải mọi network module đều mô phỏng đầy đủ**. Một số thay đổi yêu cầu trạng thái thiết bị mới biết chính xác kết quả, một số API không có check mode hoặc diff mode tương ứng. Khi cần tác động production, phải kiểm tra chấp nhận trên lab/staging và backup/rollback, không xem `--syntax-check` hoặc `--check` là bằng chứng hoàn chỉnh.

## 10. Kết nối persistent, timeout và hiệu năng

`network_cli`, `httpapi` và `netconf` đều dùng cơ chế kết nối persistent của Ansible khi phù hợp. Controller giữ phiên kết nối hoặc socket quản lý kết nối để giảm chi phí xác thực lại cho mỗi task. Các biến thường dùng:

```yaml
# Ví dụ tùy chỉnh ở cấp nhóm khi thiết bị/API chậm
ansible_connect_timeout: 30
ansible_command_timeout: 60
```

- `ansible_connect_timeout`: thời gian chờ thiết lập kết nối persistent.
- `ansible_command_timeout`: thời gian chờ một thao tác/lệnh trả về.
- `ansible_port`: cổng mạng của `network_cli` hoặc `netconf` (ví dụ 22/830 tùy thiết bị).
- `ansible_httpapi_port`: cổng HTTPAPI (thường 443 với HTTPS), tách biệt với cổng SSH của CLI.

Thiết lập timeout quá thấp có thể làm lỗi task đọc cấu hình lớn; quá cao khiến pipeline chờ lâu khi thiết bị thực sự lỗi. Nên chọn từ số liệu kết nối và thời gian thực hiện các lệnh cụ thể, thay vì tăng đồng loạt mà không xác minh nguyên nhân.

### Vai trò của parallelism

Khi sửa cấu hình thiết bị mạng, lượng kết nối và thay đổi đồng thời có thể ảnh hưởng hệ thống. Có thể sử dụng `serial` và `throttle` để khống chế batch, ví dụ:

```yaml
---
- name: Cập nhật lần lượt các thiết bị lab
  hosts: ios
  gather_facts: false
  serial: 1
  tasks:
    - name: Kiểm tra trạng thái trước thao tác kế tiếp
      cisco.ios.ios_command:
        commands: show version
```

`serial: 1` chỉ giới hạn số host xử lý mỗi đợt, **không** tự quyết định rằng thay đổi tuyến đường, ACL hay interface an toàn. Cần chia thiết bị dự phòng theo vai trò, kiểm tra đường truy cập quản trị và thực hiện health check hậu thay đổi trước khi chuyển batch.

## 11. Quy trình xử lý lỗi theo thông báo

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra đúng hướng |
| --- | --- | --- |
| Không mở được kết nối SSH CLI | SSH chưa bật, ACL/firewall, sai cổng, routing hoặc tài khoản | Kiểm tra reachability từ controller đến cổng quản trị, port và SSH policy |
| Lỗi không nhận dạng được `ansible_network_os` | Sai FQCN hoặc thiếu collection/plugin cho nền tảng | `ansible-galaxy collection list` và `ansible-doc`; sửa `ansible_network_os` |
| Lệnh IOS cần quyền enable | Tài khoản chưa có privilege hoặc thiếu `ansible_become_method: enable` | Kiểm tra chính sách quyền và become credentials, không dùng `sudo` |
| HTTPAPI nhận HTTP 401/403 | Sai token/mật khẩu, tài khoản thiếu quyền API hoặc API chưa bật | Kiểm tra eAPI và quyền tài khoản, tránh in credential |
| HTTPAPI báo lỗi TLS certificate | CA không được tin cậy, hostname trong cert sai, chứng chỉ hết hạn | Sửa chứng chỉ hoặc CA bundle, giữ `validate_certs: true` |
| HTTPAPI báo 404/không hiểu API | Sai plugin nền tảng hoặc đang gọi endpoint REST không tương thích | Đọc tài liệu HTTPAPI plugin và xác nhận thiết bị có eAPI tương ứng |
| NETCONF timeout ở cổng 830 | NETCONF service chưa bật, cổng khác, ACL hoặc SSH subsystem không khả dụng | Kiểm tra dịch vụ NETCONF trên thiết bị và mạng quản trị |
| NETCONF báo thiếu `ncclient` | Dependency chưa có trong Python environment của controller | Cài `ncclient` vào đúng virtualenv/execution environment |
| Module IOS không chạy khi chọn `httpapi` | Module chỉ hỗ trợ `network_cli` | Chọn connection đúng theo tài liệu module, không đổi giao thức bằng suy đoán |
| CLI command bị timeout dù SSH đã kết nối | Prompt lạ, thiết bị chậm, lệnh tương tác hoặc hết thời gian chờ | Đơn giản hóa lệnh, kiểm tra privilege, timeout và prompt; xem module có hỗ trợ câu trả lời tương tác không |
| `--syntax-check` thành công nhưng chạy thật lỗi | Kiểm tra cú pháp không thiết lập session hoặc xác minh API thực tế | Chạy task chỉ đọc với `--limit` trên lab trước |

Nếu cần chẩn đoán sâu, thử tăng verbosity có kiểm soát (ví dụ `-vvv`) **chỉ trong môi trường phù hợp** và không bật persistent logging chứa lệnh/cấu hình/secret trong log được chia sẻ. Tài liệu troubleshooting cảnh báo `persistent_log_messages` có thể ghi dữ liệu nhạy cảm ra log dưới dạng plaintext.

### Thứ tự chẩn đoán ít gây nhiễu

1. Xác nhận đúng host và group qua `ansible-inventory --graph`.
2. Xác nhận `ansible_connection` và `ansible_network_os` của host, sau đó kiểm tra collection và tài liệu module đang dùng.
3. Xác nhận cổng SSH/HTTPS/NETCONF mở từ controller và dịch vụ phía thiết bị đã bật.
4. Kiểm tra tài khoản và quyền (SSH CLI/enable, API permissions, NETCONF credentials).
5. Chạy một task **chỉ đọc** phù hợp với từng giao thức, giới hạn một thiết bị.
6. Khi đường kết nối ổn định, mới kiểm tra logic thay đổi, diff/backup, idempotence và post-change verification.

## 12. Các nguyên tắc an toàn khi cấu hình mạng

Thay đổi router, switch hoặc firewall có thể làm gián đoạn **đường kết nối quản trị mà Ansible đang dùng**. Vì vậy cần tính đến cả việc mất kết nối sau khi áp dụng cấu hình.

**Trước khi thay đổi:**

- Giữ management network/OOB hoặc đường truy cập khôi phục hợp lệ, xác nhận người vận hành có quyền rollback.
- Dùng tài khoản quyền tối thiểu đủ cho module; dùng SSH keys hoặc Vault/secret manager theo chính sách.
- Backup cấu hình hiện tại ở nơi bảo mật, gắn phiên bản và thời điểm thay đổi với thiết bị đích.
- Xem xét cấu hình HA, routing adjacency, địa chỉ quản trị, ACL và tác động với thiết bị dự phòng.
- Pin phiên bản `ansible-core`/collections cùng Python dependencies trong execution environment.

**Trong khi chạy:**

- Dùng FQCN cho module và connection plugin; hạn chế `--limit` một host hoặc `serial` theo từng đợt.
- Kiểm tra post-change, không chỉ kiểm tra task trả `changed: true` hoặc `ok`.
- Không tắt xác thực TLS/SSH host keys để “vượt lỗi nhanh”; xác minh thiết bị và chain tin cậy đúng cách.
- Không in running-config hoặc credentials bằng `debug` nếu không có lý do và nơi lưu an toàn.

**Sau khi thay đổi:**

- Kiểm tra trạng thái interface, route và kết nối từ điểm giám sát độc lập.
- Với module IOS/EOS có `save_when`, xác định rõ khi nào running config phải được lưu thành startup config.
- Với NETCONF/Junos, phân biệt candidate/running và commit/commit confirmed; chỉ xác nhận khi kiểm thử đạt.
- Lưu log thay đổi, commit/artifact, inventory mục tiêu và kế hoạch rollback để truy vết.

## 13. Bài tập thực hành

### Bài tập 1 — Chọn connection đúng

Cho ba thiết bị: IOS có SSH CLI, EOS đã bật eAPI HTTPS, Junos đã bật NETCONF qua cổng 830. Hãy chọn `ansible_connection`, `ansible_network_os` và một module **chỉ đọc** phù hợp cho từng thiết bị. Giải thích vì sao không thể dùng chung `ansible_connection: ssh` của Linux.

### Bài tập 2 — Đọc metadata và tài liệu module

Dùng `ansible-doc` với `cisco.ios.ios_command`, `arista.eos.eos_config` và `ansible.netcommon.netconf_get`. Ghi lại hai điều kiện bắt buộc của mỗi module, kiểu kết nối và dữ liệu trả về có thể sử dụng để xác minh.

### Bài tập 3 — Chẩn đoán lỗi API và TLS

Giả sử EOS trả lỗi TLS certificate khi `ansible_httpapi_validate_certs: true`. Xác định các bước kiểm tra: CA bundle, hostname trong chứng chỉ, ngày hết hạn và cấu hình cổng. Giải thích vì sao tắt validation không phải giải pháp production.

### Bài tập 4 — NETCONF chưa mở

Junos cho phép SSH CLI ở cổng 22 nhưng NETCONF ở 830 timeout. Hãy phân biệt điều này với lỗi `ncclient` trên controller và mô tả phương án bật NETCONF bằng quy trình được chấp thuận. Sau đó dùng `netconf_get` đọc một phần cấu hình mà không in secrets.

### Bài tập 5 — Giảm rủi ro thay đổi

Trong lab, chỉnh mô tả của một loopback trên IOS bằng `ios_config` hoặc EOS bằng `eos_config`. Kiểm tra backup, thay đổi lần đầu, hành vi khi chạy lại, trạng thái running/startup config và cách khôi phục. Không áp dụng trên interface quản trị production.

### Câu hỏi tự đánh giá

1. Tại sao `ansible_network_os` và tên module không phải cùng một khái niệm?
2. Cùng một EOS hỗ trợ cả CLI và eAPI thì dùng `eos_config` qua đường nào? Điều gì quyết định?
3. `netconf` khác SSH CLI ở loại request và trạng thái cấu hình như thế nào?
4. Tại sao cài thành công collection không chứng minh đã cấu hình kết nối đúng?
5. `ansible_httpapi_port` và `ansible_port` khác nhau trong ví dụ nào?
6. Vì sao `ansible.builtin.ping` không phải phép thử đáng tin cho network appliance?
7. Khi playbook trả `changed: true`, những bước nào vẫn cần để xác minh an toàn?

## 14. Kết luận

Với thiết bị mạng, hãy bắt đầu từ **module cần dùng và giao thức thực sự được hỗ trợ**. `network_cli` phù hợp với CLI qua SSH; `httpapi` phù hợp với API HTTP(S) của nền tảng đã hỗ trợ; `netconf` phù hợp với NETCONF RPC qua SSH khi thiết bị đã bật NETCONF và controller có `ncclient`. Sau đó mới tổ chức `ansible_connection`, `ansible_network_os`, credentials và timeout trong `group_vars`. Chạy một task chỉ đọc trên một host để xác nhận đường kết nối trước khi gửi cấu hình, rồi kết hợp backup, check/diff khi được hỗ trợ và xác minh hậu thay đổi để vận hành nhiều thiết bị nhất quán.

### Tài liệu tham khảo chính thức

- [Ansible: How Network Automation is Different](https://docs.ansible.com/projects/ansible/latest/network/getting_started/network_differences.html)
- [Ansible: Working with Network Connection Options](https://docs.ansible.com/projects/ansible/latest/network/getting_started/network_connection_options.html)
- [Ansible: Network Platform Options — bảng `network_cli`/`httpapi`/`netconf`](https://docs.ansible.com/projects/ansible/latest/network/user_guide/platform_index.html)
- [Ansible: Cisco IOS Platform Options](https://docs.ansible.com/projects/ansible/latest/network/user_guide/platform_ios.html)
- [Ansible: Arista EOS Platform Options](https://docs.ansible.com/projects/ansible/latest/network/user_guide/platform_eos.html)
- [Ansible: Junos OS Platform Options](https://docs.ansible.com/projects/ansible/latest/network/user_guide/platform_junos.html)
- [`ansible.netcommon.network_cli` connection](https://docs.ansible.com/projects/ansible/latest/collections/ansible/netcommon/network_cli_connection.html)
- [`ansible.netcommon.httpapi` connection](https://docs.ansible.com/projects/ansible/latest/collections/ansible/netcommon/httpapi_connection.html)
- [`ansible.netcommon.netconf` connection](https://docs.ansible.com/projects/ansible/latest/collections/ansible/netcommon/netconf_connection.html)
- [`cisco.ios.ios_command` module](https://docs.ansible.com/projects/ansible/latest/collections/cisco/ios/ios_command_module.html)
- [`arista.eos.eos_config` module](https://docs.ansible.com/projects/ansible/latest/collections/arista/eos/eos_config_module.html)
- [`ansible.netcommon.netconf_get` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/netcommon/netconf_get_module.html)
- [Ansible: Network Debug and Troubleshooting Guide](https://docs.ansible.com/projects/ansible/latest/network/user_guide/network_debug_troubleshooting.html)
