# Kiểm tra kết nối bằng `ansible.builtin.ping` và phân biệt với ICMP

## 1. Mục tiêu học tập

Sau bài học trong chương **Kết nối**, bạn sẽ:

1. Giải thích vì sao `ansible.builtin.ping` là phép thử khả năng thực thi module Ansible trên máy đích, khác với lệnh `ping` dùng giao thức ICMP.
2. Dùng câu lệnh ad hoc để kiểm tra `localhost`, một host và một nhóm host trong inventory.
3. Đọc được kết quả `SUCCESS`, `UNREACHABLE`, `FAILED`, `"ping": "pong"` và `"changed": false`.
4. Xác định lỗi thuộc lớp mạng, SSH, xác thực, Python trên managed node hay cấu hình inventory và khắc phục theo thứ tự.
5. Chọn đúng phép thử cho Linux/Unix, Windows và thiết bị mạng; biết giới hạn của `ansible.builtin.ping` trước khi chạy playbook lên nhiều máy.

Trong tự động hóa cấu hình hạ tầng bằng Ansible, bước kiểm tra kết nối giúp xác nhận inventory, tài khoản, phương thức kết nối và khả năng chạy module trước khi áp dụng cấu hình, roles hoặc collections lên hàng loạt máy.

## 2. Hai chữ “ping” nhưng hai phép thử khác nhau

Trên terminal, `ping 192.0.2.10` thường là tiện ích gửi **ICMP Echo Request** rồi chờ **ICMP Echo Reply**. Nó giúp kiểm tra một kiểu khả năng truyền thông mạng IP và có thể cung cấp độ trễ, tỷ lệ mất gói; nó **không đăng nhập** hệ thống đích.

Ngược lại, `ansible.builtin.ping` là một module có sẵn trong **`ansible-core`**. Module này được gọi bằng lệnh Ansible, dùng kết nối mà inventory cấu hình (thường là SSH với Linux/Unix), đăng nhập, thực thi code Python trên managed node và trả kết quả `pong` khi thành công. Tài liệu Ansible nêu rõ đây **không phải ICMP ping** và yêu cầu Python có thể sử dụng trên máy đích.

| Tiêu chí | Lệnh hệ điều hành `ping` (ICMP) | Module `ansible.builtin.ping` |
| --- | --- | --- |
| Thực hiện từ đâu? | Máy chạy tiện ích `ping` | Ansible control node |
| Kiểu giao tiếp | ICMP Echo Request/Reply | Kết nối Ansible, thường qua SSH đến máy Linux/Unix |
| Cần tài khoản/SSH key? | Không | Có khi kết nối đích sử dụng xác thực SSH |
| Cần Python trên managed node? | Không | **Có** đối với module `ansible.builtin.ping` |
| Kết quả điển hình | Số gói, RTT, mất gói | `"ping": "pong"`, `"changed": false` |
| Chứng minh được điều gì? | Đường ICMP từ nguồn đến đích phản hồi | Ansible truy cập được và thực thi được module Python ở đích |
| **Không chứng minh được** | SSH, tài khoản và Python khả dụng | ICMP được bật, ứng dụng khỏe, mọi quyền thao tác đều đủ |

> **Điểm cốt lõi:** `pong` nghĩa là phép thử *end-to-end* của Ansible đã hoàn tất với cấu hình kết nối hiện tại. Nó **không phải** gói ICMP Echo Reply, không đo RTT mạng theo cùng cách, và không bảo đảm máy đã sẵn sàng cho mọi tác vụ cấu hình.

### Hai đường xử lý dưới dạng sơ đồ

```mermaid
flowchart TD
    subgraph I["Kiểm tra ICMP"]
        A["Tiện ích ping trên máy nguồn"] --> B["ICMP Echo Request tới IP đích"]
        B --> C{"Đích có gửi Echo Reply?"}
        C -->|Có| D["Nhận RTT / số gói phản hồi"]
        C -->|Không| E["Timeout hoặc lỗi ICMP"]
    end
    subgraph N["Kiểm tra bằng Ansible"]
        F["ansible -m ansible.builtin.ping"] --> G["Đọc inventory và connection settings"]
        G --> H["Kết nối / xác thực, ví dụ SSH"]
        H --> J["Thực thi module Python trên managed node"]
        J --> K["Trả dữ liệu JSON: ping = pong"]
    end
```

Vì hai phép thử đi qua các cơ chế khác nhau, một máy có thể **ICMP thành công nhưng Ansible thất bại**, hoặc **ICMP bị chặn nhưng Ansible vẫn thành công**.

## 3. Điều kiện trước khi chạy `ansible.builtin.ping`

Đối với một managed node Linux/Unix truy cập qua SSH, hãy kiểm tra các thành phần sau:

| Lớp | Điều kiện | Cách xác minh |
| --- | --- | --- |
| Control node | Đã cài Ansible với phiên bản Python phù hợp | `ansible --version` |
| Inventory | Host/group được khai báo, địa chỉ và connection variables đúng | `ansible-inventory -i inventory.ini --graph` |
| Đường kết nối | Control node đi được tới cổng SSH của máy đích | Kiểm tra DNS/IP, routing, firewall, SSH port; thử `ssh` |
| Xác thực | Có người dùng hợp lệ và khóa SSH/credential được cấp quyền | Đăng nhập `ssh -i ... user@host` |
| Runtime trên đích | Python phù hợp có thể được chạy từ tài khoản kết nối | `python3 --version` trên đích hoặc `raw` |
| Thực thi module | Ansible chạy được module, nhận được dữ liệu trả về | `ansible ... -m ansible.builtin.ping` |

**Control node** là nơi chạy lệnh `ansible`. **Managed node** là nơi module được thực thi. Phiên bản Python của control node và Python trên managed node có thể khác nhau; cả hai cần đáp ứng yêu cầu của phiên bản `ansible-core` đang sử dụng.

Không nên cố sửa kết nối bằng cách tắt kiểm tra SSH host key. Nếu gặp lỗi host key, xác minh fingerprint qua kênh đáng tin cậy rồi điều chỉnh `known_hosts` đúng quy trình.

## 4. Bắt đầu với phép thử an toàn trên `localhost`

Đây là bài thực hành tối thiểu không cần máy SSH bên ngoài. Chạy trong shell của Linux/macOS hoặc môi trường control node đã chuẩn bị:

```bash
ansible --version
ansible localhost -i 'localhost,' -c local -m ansible.builtin.ping
```

Trong lệnh trên:

- `localhost` là host được nhắm tới.
- `-i 'localhost,'` khai báo inventory một host ngay trên dòng lệnh; **dấu phẩy cuối** giúp Ansible hiểu đây là danh sách host chứ không phải tên file.
- `-c local` ép Ansible sử dụng kết nối local thay cho SSH.
- `-m ansible.builtin.ping` chỉ định module theo **Fully Qualified Collection Name (FQCN)**; dạng ngắn `-m ping` cũng thường chạy được, nhưng dùng tên đầy đủ giúp tránh nhầm module từ các collection khác.

Ví dụ đầu ra (chi tiết interpreter có thể khác):

```text
localhost | SUCCESS => {
    "ansible_facts": {
        "discovered_interpreter_python": "/usr/bin/python3"
    },
    "changed": false,
    "ping": "pong"
}
```

**Đọc kết quả:**

- `SUCCESS`: module đã chạy và Ansible nhận kết quả thành công.
- `"ping": "pong"`: giá trị do module trả về theo mặc định.
- `"changed": false`: phép thử không tạo thay đổi cấu hình.
- `discovered_interpreter_python`: Python được Ansible phát hiện ở đích; có thể khác trên máy thực tế và có thể không xuất hiện nếu interpreter đã được cấu hình tường minh.

Phép thử `localhost` xác minh Ansible và Python tại **chính control node** có thể chạy module local. Nó **không xác minh SSH**, định tuyến hay trạng thái của bất kỳ máy từ xa nào.

## 5. Thực hành với inventory và máy Linux từ xa

Giả định: bạn đã có hai VM Linux thử nghiệm, SSH server đang chạy, tài khoản `deploy` được phép đăng nhập bằng SSH key. Các địa chỉ `192.0.2.10` và `192.0.2.11` dưới đây thuộc dải **ví dụ dành cho tài liệu**; hãy thay bằng địa chỉ thực tế trong phòng lab.

### Bước 1. Khai báo inventory

Tạo file `inventory.ini` trong thư mục bài tập với nội dung:

```ini
[linux]
app01 ansible_host=192.0.2.10 ansible_user=deploy
app02 ansible_host=192.0.2.11 ansible_user=deploy
```

`linux` là tên nhóm; `app01` và `app02` là tên logic trong Ansible; `ansible_host` là địa chỉ kết nối; `ansible_user` là tài khoản trên máy đích. SSH mặc định dùng cổng 22; khi dùng cổng khác, khai báo `ansible_port` cho host tương ứng.

Kiểm tra inventory **trước khi mở kết nối**:

```bash
ansible-inventory -i inventory.ini --graph
ansible-inventory -i inventory.ini --host app01
```

Dòng `--graph` cho biết các host có nằm đúng nhóm hay không. Lệnh `--host` giúp xem biến của host nhưng có thể hiển thị dữ liệu nhạy cảm nếu đã khai báo credentials; chỉ dùng trong môi trường kiểm soát.

### Bước 2. Xác minh SSH độc lập

Từ control node, kiểm tra kết nối với một host:

```bash
ssh -i ~/.ssh/id_ed25519 deploy@192.0.2.10
```

Chọn đúng key thực tế của môi trường. Khi đăng nhập lần đầu, xác minh fingerprint của SSH host key trước khi tin cậy. Sau khi vào máy đích, có thể kiểm tra:

```bash
python3 --version
exit
```

Nếu `ssh` không đăng nhập được, hãy giải quyết mạng, địa chỉ, tài khoản hoặc key trước khi nghi ngờ module Ansible. Kiểm tra cổng SSH đúng với inventory; chỉ có ICMP phản hồi chưa đủ.

### Bước 3. Gọi module trên một host và cả nhóm

```bash
# Kiểm tra một host qua SSH
ansible -i inventory.ini app01 -m ansible.builtin.ping \
  --private-key ~/.ssh/id_ed25519

# Kiểm tra cả nhóm linux
ansible -i inventory.ini linux -m ansible.builtin.ping \
  --private-key ~/.ssh/id_ed25519
```

Đầu ra ví dụ của một host thành công:

```text
app01 | SUCCESS => {
    "changed": false,
    "ping": "pong"
}
```

Nếu cấu hình SSH đã lưu đúng trong `~/.ssh/config` hoặc dùng `ssh-agent`, có thể không cần `--private-key`. Bạn cũng có thể dùng `-u deploy` để chọn người dùng nếu inventory chưa khai báo. Không để mật khẩu thuần văn bản trong inventory hoặc trực tiếp trong lịch sử shell; dùng SSH key, Ansible Vault hay hệ quản lý credentials phù hợp.

Muốn thử dữ liệu trả về thay cho mặc định `pong`, module có tham số `data`:

```bash
ansible -i inventory.ini app01 -m ansible.builtin.ping \
  -a 'data=hello'
```

Lúc này kết quả mong đợi là `"ping": "hello"`. Đây vẫn là phép thử thực thi module, không phải gói ICMP. **Không dùng** giá trị `data=crash` trong bài kiểm tra bình thường: tài liệu module định nghĩa giá trị này để cố ý phát sinh ngoại lệ.

### Bước 4. Quan sát kết quả khi một nhóm có nhiều máy

Một lượt chạy có thể trả về:

```text
app01 | SUCCESS => {
    "changed": false,
    "ping": "pong"
}
app02 | UNREACHABLE! => {
    "changed": false,
    "msg": "... Failed to connect to the host via ssh ...",
    "unreachable": true
}
```

Đây là ví dụ mô phỏng; lỗi thực tế có thông điệp và các trường khác. Trong trường hợp này, **app01 đạt phép thử**, còn **app02 chưa đạt**. Không được lấy việc một máy thành công để kết luận cả nhóm sẵn sàng chạy playbook.

Để giới hạn bài thử cho một host trong lần chạy tập trung vào nhóm, dùng host pattern trực tiếp hoặc tùy chọn `--limit`:

```bash
ansible -i inventory.ini linux --limit app01 -m ansible.builtin.ping
```

**Lưu ý:** lệnh kiểm tra chỉ giúp xác định những host đã chạy được module. Nó không xác minh tính đúng đắn của playbook, role, quyền `become`, Vault secrets, trạng thái dịch vụ hay khả năng truy cập database/API mà playbook cần.

## 6. Tại sao ICMP và Ansible cho kết quả khác nhau?

Giả sử từ control node tới `app01`, bạn chạy cả:

```bash
# Trên Linux/macOS, gửi 3 ICMP Echo Requests
ping -c 3 192.0.2.10

# Chạy module Ansible qua SSH
ansible -i inventory.ini app01 -m ansible.builtin.ping
```

| ICMP | `ansible.builtin.ping` | Cách hiểu hợp lý |
| --- | --- | --- |
| **Thành công** | **SUCCESS / pong** | ICMP có phản hồi và Ansible chạy được module; vẫn chưa xác minh dịch vụ/role |
| **Thành công** | **UNREACHABLE** | ICMP đi được nhưng SSH có thể bị chặn, sai cổng, sai key/tài khoản hoặc host key chưa hợp lệ |
| **Thành công** | **FAILED** | SSH có thể đã thông nhưng môi trường chạy module lỗi, chẳng hạn Python không có hoặc không phù hợp |
| **Timeout** | **SUCCESS / pong** | ICMP có thể bị chặn nhưng SSH và việc chạy module vẫn hoạt động |
| **Timeout** | **UNREACHABLE/FAILED** | Cần kiểm tra theo từng lớp; chưa đủ dữ kiện để quy ngay cho “mạng hỏng” |

Trạng thái `FAILED` và `UNREACHABLE` phụ thuộc nguyên nhân, connection plugin và phiên bản Ansible. Dùng **thông điệp lỗi cụ thể** để chẩn đoán; bảng chỉ nêu tình huống điển hình.

Ví dụ máy chủ có firewall từ chối ICMP Echo nhưng cho phép TCP/22. `ping -c 3` sẽ không nhận reply, còn Ansible vẫn có thể xác thực bằng SSH và trả `pong`. Ngược lại, máy có thể trả ICMP nhưng cổng SSH bị chặn hoặc người dùng không có key; Ansible sẽ thất bại.

Nếu muốn đo mất gói và RTT, dùng công cụ mạng phù hợp như tiện ích ICMP `ping`, `traceroute` hoặc các công cụ giám sát thích hợp. Thời gian chạy `ansible.builtin.ping` gồm cả chi phí thiết lập kết nối, xác thực và thực thi module nên **không thay thế** số đo ICMP RTT.

## 7. Chẩn đoán theo lớp thay vì thử lại ngẫu nhiên

Khi nhận `UNREACHABLE` hoặc `FAILED`, đi từ inventory tới transport rồi mới tới runtime trên máy đích:

```mermaid
flowchart TD
    A["ansible.builtin.ping không trả pong"] --> B{"Host có trong inventory?"}
    B -->|Không| C["Sửa -i, group/host pattern, ansible_host"]
    B -->|Có| D{"DNS/IP, TCP/SSH và xác thực hoạt động?"}
    D -->|Không| E["Kiểm tra routing, port, firewall, user, key, host key"]
    D -->|Có| F{"Python usable trên managed node?"}
    F -->|Không| G["Kiểm tra bằng raw, cài/chọn Python phù hợp"]
    F -->|Có| H["Đọc lỗi module và chạy -vvv có kiểm soát"]
    H --> I["Sửa interpreter / permissions / plugin, rồi thử lại"]
    C --> A
    E --> A
    G --> A
    I --> A
```

### Các lỗi phổ biến và hướng giải quyết

| Lỗi/thông điệp tiêu biểu | Tầng cần điều tra | Hành động có ích |
| --- | --- | --- |
| `Could not match supplied host pattern` | Inventory/host pattern | Chạy `ansible-inventory --graph`, kiểm tra đúng tên nhóm và `-i` |
| `Name or service not known` | DNS/địa chỉ | Kiểm tra hostname, `ansible_host`, DNS, VPN và route |
| `Connection timed out`, `No route to host` | Network/SSH port | Kiểm tra máy chạy, cổng SSH, firewall, security group và đường kết nối |
| `Connection refused` | SSH service/cổng | Kiểm tra `sshd` đang chạy, cổng khai báo và chính sách mạng |
| `Permission denied (publickey)` | Xác thực SSH | Kiểm tra `ansible_user`, authorized_keys, quyền file key và SSH agent |
| `Host key verification failed` | Kiểm tra danh tính SSH | Xác minh fingerprint với quản trị viên rồi cập nhật `known_hosts` chính xác |
| `/usr/bin/python: not found` hoặc lỗi interpreter | Python của managed node | Dùng `raw` để kiểm tra Python, cài nếu thiếu hoặc khai báo `ansible_python_interpreter` chính xác |
| `MODULE FAILURE` hoặc JSON parse error | Thực thi module/remote shell | Xem lỗi đầy đủ; kiểm tra Python, shell profile in thông báo rác, quyền thư mục tạm và dependencies |

**Ví dụ kiểm tra theo từng bước:**

```bash
# Xác minh host và biến inventory
ansible-inventory -i inventory.ini --host app01

# Thử SSH trực tiếp
ssh -i ~/.ssh/id_ed25519 deploy@192.0.2.10

# Khi cần, xem trace Ansible để khoanh vùng kết nối/module
ansible -i inventory.ini app01 -m ansible.builtin.ping -vvv
```

`-vvv` hiển thị thông tin gỡ lỗi chi tiết (câu lệnh kết nối, đường dẫn module, lỗi interpreter). Khi lưu/chia sẻ log, cần che dữ liệu nhạy cảm, địa chỉ nội bộ và mọi credential. Tránh tăng verbose mặc định trong log production.

### Máy Linux chưa có Python thì sao?

`ansible.builtin.ping` cần Python trên managed node. Các image Linux cực gọn hoặc máy vừa bootstrap có thể chưa có `python3`, dù SSH đã đăng nhập thành công. Module **`ansible.builtin.raw`** là ngoại lệ hữu ích: chạy câu lệnh qua shell kết nối và **không cần Python phía đích**.

```bash
# Kiểm tra Python từ xa mà không cần chạy module Python
ansible -i inventory.ini app01 -m ansible.builtin.raw \
  -a 'command -v python3'

# Sau khi đã xác nhận python3 tồn tại tại /usr/bin/python3:
ansible -i inventory.ini app01 -m ansible.builtin.ping \
  -e 'ansible_python_interpreter=/usr/bin/python3'
```

Nếu không tìm thấy Python, cài bằng công cụ quản lý hệ thống và quyền đã được phép trong môi trường lab, rồi chạy lại. Không tự động giả định mọi Linux đều dùng đường dẫn `/usr/bin/python3`; xác định từ máy thực và chọn interpreter đáp ứng ma trận hỗ trợ của phiên bản Ansible.

Module `raw` hữu ích cho bootstrap, nhưng không có đầy đủ khả năng/idempotency mà các module Ansible có cấu trúc cung cấp. Khi Python đã sẵn sàng, trở lại dùng module phù hợp thay cho các lệnh shell tùy ý.

## 8. Đích là Windows hoặc thiết bị mạng thì dùng gì?

Module `ansible.builtin.ping` hướng tới các managed node POSIX có Python. Đừng áp dụng máy móc cùng một module cho mọi loại máy.

| Loại managed node | Phép thử Ansible phù hợp | Điểm cần phân biệt |
| --- | --- | --- |
| Linux/Unix có Python | `ansible.builtin.ping` | Kiểm tra kết nối và khả năng chạy module Python |
| Windows qua WinRM/PSRP hoặc connection phù hợp | `ansible.windows.win_ping` | Kiểm tra kết nối quản lý và thực thi module Windows; **không gửi ICMP** |
| Thiết bị mạng (switch/router) | Module/connection plugin tương ứng với nền tảng; `ansible.netcommon.net_ping` khi cần thử ICMP **từ chính thiết bị mạng tới một đích** | `net_ping` không phải bản thay thế trực tiếp cho `builtin.ping` để kiểm tra runtime Python trên router |
| Control node tự kiểm tra | `ansible.builtin.ping` với `-c local` | Chỉ kiểm tra môi trường local |

Với Windows, có thể cài collection cần thiết nếu chưa có:

```bash
ansible-galaxy collection list ansible.windows
ansible-galaxy collection install ansible.windows

# Ví dụ chỉ chạy khi inventory đã khai báo kết nối Windows hợp lệ
ansible -i inventory.ini windows -m ansible.windows.win_ping
```

Lệnh `ansible.windows.win_ping` cần Windows inventory, WinRM/PSRP (hoặc connection plugin phù hợp), quyền truy cập và điều kiện runtime đúng. **Không** tự suy rằng nhóm `windows` trong file inventory mẫu Linux ở trên đã tồn tại; đây là lệnh minh họa cho inventory Windows được cấu hình riêng.

Với một network device có khả năng ping tới máy đích, `ansible.netcommon.net_ping` dùng `dest` để ra lệnh kiểm tra khả năng reachability **từ thiết bị mạng**, ví dụ theo tài liệu:

```yaml
- name: Check reachability from a supported network device
  ansible.netcommon.net_ping:
    dest: 192.0.2.20
```

Module này cần collection `ansible.netcommon`, nền tảng `ansible_network_os` tương thích và connection plugin được hỗ trợ. Nó phục vụ mục đích kiểm tra đường mạng từ thiết bị, khác với kiểm tra Python/SSH của `ansible.builtin.ping`.

## 9. Dùng `wait_for_connection` khi máy vừa được cấp phát

`ansible.builtin.ping` là **phép thử một lần** lý tưởng trước khi chạy tác vụ. Trong pipeline provision VM rồi cấu hình, máy mới có thể cần thời gian khởi động mạng và SSH. Dùng `ansible.builtin.wait_for_connection` để tự thử lại đến một thời hạn nhất định trước khi chạy các task tiếp theo.

Ví dụ một playbook thử trên nhóm `linux` đã có trong inventory:

```yaml
---
- name: Wait for newly provisioned Linux nodes
  hosts: linux
  gather_facts: false
  tasks:
    - name: Wait until Ansible connection becomes usable
      ansible.builtin.wait_for_connection:
        timeout: 120
        connect_timeout: 5
        sleep: 3

    - name: Gather information after connection becomes ready
      ansible.builtin.setup:
```

Ở đây `gather_facts: false` tránh thu thập facts trước khi kết nối sẵn sàng. Module `wait_for_connection` kiểm tra kết nối theo cấu hình Ansible và thử thực thi kiểu `ping`/`win_ping` tương ứng; nó phù hợp với máy Linux hoặc Windows có connection phù hợp, không phải cơ chế chờ ICMP đơn thuần.

Nếu máy thiếu Python hoặc thông tin đăng nhập sai, tăng thời gian chờ sẽ **không tự sửa lỗi**. Phải bảo đảm điều kiện runtime và credentials trước khi cho phép playbook cấu hình hàng loạt.

## 10. Bài tập thực hành và tự đánh giá

### Bài A: xác minh môi trường local

Chạy:

```bash
ansible localhost -i 'localhost,' -c local -m ansible.builtin.ping
```

Ghi lại dòng `SUCCESS`, giá trị `ping`, trường `changed` và interpreter được phát hiện (nếu có). Giải thích vì sao kết quả này không chứng minh SSH tới một VM khác đã thông.

**Kỳ vọng:** `SUCCESS`, `"ping": "pong"`, `"changed": false`. Lệnh chạy local nên không kiểm tra kết nối SSH bên ngoài.

### Bài B: một host ICMP thành công nhưng Ansible `UNREACHABLE`

Tại control node, tiện ích `ping` nhận Echo Reply từ máy lab. Lệnh `ansible ... -m ansible.builtin.ping` lại in `Permission denied (publickey)`.

**Câu hỏi:** Có thể kết luận mạng lỗi không? Cần kiểm tra gì?

**Gợi ý đáp án:** ICMP đã đi được; lỗi nằm ở xác thực SSH hoặc tài khoản/khóa đang chọn. Kiểm tra `ansible_user`, key được SSH agent nạp, cấu hình `authorized_keys` và đăng nhập SSH độc lập; không cần thay đổi cấu hình ICMP.

### Bài C: ICMP timeout nhưng module vẫn trả `pong`

**Câu hỏi:** Có nghịch lý không? Bạn nên dùng kết quả nào để quyết định có thể tiếp tục test playbook trên máy lab?

**Gợi ý đáp án:** Không. ICMP có thể bị firewall chặn trong khi SSH vẫn được cho phép. Với mục tiêu chạy Ansible module, `pong` là bằng chứng hữu ích hơn; vẫn cần kiểm tra quyền, dependencies và những điều kiện riêng của playbook.

### Bài D: SSH thành công, module báo lỗi Python

**Câu hỏi:** Vì sao `ssh deploy@host` thành công nhưng `ansible.builtin.ping` vẫn thất bại? Cách điều tra an toàn?

**Gợi ý đáp án:** SSH chỉ xác nhận truy cập shell; module cần Python usable ở máy đích. Dùng `ansible.builtin.raw` để kiểm tra `command -v python3`, kiểm tra phiên bản, rồi cài/chọn `ansible_python_interpreter` tương thích nếu cần; thử lại `ping`.

### Checklist hoàn thành

- [ ] Phân biệt được **ICMP Echo** với **kết nối Ansible + module Python**.
- [ ] Chạy thành công phép thử `localhost` và giải thích được mọi trường quan trọng trong output.
- [ ] Xác minh được host/group trong inventory và thử một Linux host thật khi có môi trường lab.
- [ ] Biết đọc `UNREACHABLE` và `FAILED` theo **thông điệp lỗi cụ thể**, không dựa một mình vào ICMP.
- [ ] Biết chọn `win_ping` cho Windows, hiểu `net_ping` thực hiện ping từ network device, và dùng `wait_for_connection` khi cần chờ host sẵn sàng.

## 11. Tài liệu tham khảo chính thức

1. [`ansible.builtin.ping` — Try to connect, verify Python, return pong](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/ping_module.html): cách hoạt động, tham số `data`, `pong`, yêu cầu Python.
2. [Ansible — Getting started: Building an inventory](https://docs.ansible.com/projects/ansible/latest/getting_started/get_started_inventory.html): inventory, `ansible-inventory`, ad hoc ping và ví dụ output.
3. [Ansible — Connection methods and details](https://docs.ansible.com/projects/ansible/latest/user_guide/connection_details.html): user, SSH keys, host key checking và phương thức kết nối.
4. [`ansible.builtin.raw`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/raw_module.html): chẩn đoán/chuẩn bị máy chưa có Python.
5. [`ansible.builtin.wait_for_connection`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/wait_for_connection_module.html): đợi host trở nên khả dụng.
6. [`ansible.windows.win_ping`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/windows/win_ping_module.html): kiểm tra kết nối quản lý máy Windows.
7. [`ansible.netcommon.net_ping`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/netcommon/net_ping_module.html): dùng ping từ thiết bị mạng tới địa chỉ đích.

**Ghi nhớ để vận hành nhiều máy nhất quán:** `ansible.builtin.ping` xác nhận một bước nền tảng: Ansible có thể kết nối và chạy module trên một managed node tại thời điểm kiểm tra. Trước khi triển khai playbook, hãy kết hợp kết quả này với inventory chính xác, quyền thực thi, dependencies và các kiểm tra phù hợp với tác vụ thực tế.
