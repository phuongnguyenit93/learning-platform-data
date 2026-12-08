# Đối chiếu nftables hoặc iptables với hệ thống thực đang quản lý firewall

## Mục tiêu bài học

Trong chương **Chẩn đoán Linux** của mô-đun **NETWORK_TROUBLESHOOTING**, bài học này rèn kỹ năng **xác định chính xác lớp nào đang quản lý chính sách firewall và lớp nào thực sự xử lý packet**, thay vì chỉ chạy một lệnh `iptables -L` rồi kết luận “Linux không chặn”. Linux có thể có quy tắc do `nft`, `iptables-nft`, `iptables-legacy`, `firewalld`, `ufw`, Docker, Kubernetes, CNI, eBPF, tc/XDP, cloud firewall hoặc thiết bị mạng bên ngoài quản lý. Các hệ thống đó có thể **sử dụng chung cơ chế netfilter**, đồng tồn tại, tạo rule trong những bảng/hook khác nhau, hoặc xử lý packet bên ngoài đường netfilter thường được kiểm tra.

Khi một Pod, VM hay service không kết nối được, nhiệm vụ không phải thay firewall rule theo cảm giác. Nhiệm vụ là trả lời có kiểm chứng: **Packet đi qua namespace/interface/hook nào? Chính sách hiệu lực nằm ở đâu? Ai quản lý và có thể ghi đè nó? Có log/counter/PCAP xác nhận cùng flow không?**

Sau bài học, người học có thể:

- Phân biệt **netfilter trong kernel**, **nftables ruleset**, giao diện tương thích **iptables-nft**, giao diện **iptables-legacy** và công cụ quản trị **firewalld/ufw**.
- Thu thập một bản inventory **chỉ đọc** để biết binary/backend, policy manager, IPv4/IPv6 family, tables/chains, NAT và network namespace.
- Hiểu đường packet qua **PREROUTING / INPUT / FORWARD / OUTPUT / POSTROUTING** theo lớp khái niệm; phân biệt rule `accept` cục bộ, `drop` và kết quả toàn tuyến.
- Phân biệt **runtime rules** với **persistent configuration** và lý do không nên sửa thẳng rule do daemon/CNI quản lý.
- Giải thích sự khác nhau giữa traffic đến **host local**, **forwarded traffic**, **container/Pod**, **loopback**, traffic đi qua proxy và đường phản hồi.
- Đối chiếu **rule order, hook priority, sets/maps, interface/zone, conntrack state, NAT translation, counters và logs** với packet capture.
- Nhận diện trường hợp policy **eBPF/XDP/tc, IPVS, cloud security group/NACL hay hardware offload** khiến `iptables -S` hoặc `nft list ruleset` không phản ánh toàn bộ đường xử lý.
- Thiết kế quy trình chẩn đoán **không thay đổi cấu hình**, ghi bằng chứng, mức độ chắc chắn, rủi ro và đề xuất thay đổi có owner/approval/rollback.

> **Nguyên tắc:** “Có iptables”, “đang chạy firewalld” và “packet bị kernel drop ở hook X” là **ba nhận định khác nhau**. Chỉ tuyên bố chính sách nào đã chặn một flow khi đã ghép đúng packet, ngữ cảnh và decision evidence.

## 1. Tình huống mở đầu: iptables INPUT trống nhưng HTTPS vẫn timeout

Một người vận hành thử TCP tới `10.30.0.20:8443` từ Pod `10.42.1.15` và nhận timeout. Trên node Linux, họ chạy:

```bash
sudo iptables -L INPUT -n -v
```

Kết quả mô phỏng:

```text
Chain INPUT (policy ACCEPT 0 packets, 0 bytes)
 pkts bytes target  prot opt in  out  source       destination
```

Người đó kết luận: **“Firewall Linux không chặn; chắc chắn lỗi DNS hoặc backend.”** Kết luận này có thể sai bởi:

1. Pod→Pod hay client→backend qua node thường đi **FORWARD**, không phải host-local INPUT.
2. Binary `iptables` trên host có thể là **iptables-legacy**, còn hệ thống đang dùng nftables/`iptables-nft`.
3. `firewalld` có thể tạo policy trong `nftables inet` tables; xem duy nhất `iptables -L INPUT` không hiển thị hết.
4. CNI có thể xử lý policy ở **eBPF/tc/XDP** trước hoặc ngoài các hooks đang xem.
5. Traffic có thể ở **network namespace của Pod** hoặc bị DNAT/SNAT, làm nguồn/đích khác ở điểm thực.
6. Backend host, cloud security group, network ACL hoặc firewall khác có thể chặn.
7. Có thể SYN đi qua chiều đi nhưng **SYN-ACK bị mất ở chiều về** do route, stateful policy hay NAT mapping.

**Phép điều tra đúng:** bắt đầu từ packet thật, xác định local/forwarded path, kiểm tra đồng thời backend công cụ quản trị và effective datapath, rồi ghép rule/log/counter với hai điểm capture. Không tắt firewall hoặc chèn `ACCEPT all` để thử.

## 2. Ba lớp cần tách: kernel, ruleset và người quản lý

### 2.1. Netfilter không phải tên một daemon

**Netfilter** là các cơ chế/hook của Linux kernel cho packet filtering, NAT, connection tracking và những chức năng liên quan. **nftables** là framework/cấu trúc quy tắc và giao diện quản trị hiện đại sử dụng các cơ chế tương ứng. **iptables** là giao diện truyền thống; trên nhiều hệ thống hiện đại nó có thể là một lớp tương thích thao tác qua nftables.

Các công cụ như `firewalld` và `ufw` quản lý chính sách ở mức cao hơn; chúng có thể sinh các rules thực ở backend tương ứng. Vì vậy, chạy một daemon **không đồng nghĩa có một tầng lọc hoàn toàn riêng biệt** so với `nftables` hay `iptables`.

### 2.2. Bản đồ khái niệm

```mermaid
flowchart TB
  APP["Nguồn quản lý chính sách<br/>firewalld / ufw / container runtime / CNI / scripts"] --> TOOL["API hoặc frontend<br/>nft / iptables-nft / iptables-legacy"]
  TOOL --> NFT["Kernel nf_tables<br/>nftables ruleset"]
  TOOL --> XT["Kernel x_tables/iptables legacy<br/>nếu dùng legacy"]
  NFT --> K["Packet filtering / NAT / conntrack / hooks"]
  XT --> K
  EBPF["eBPF / tc / XDP / NIC offload<br/>có thể nằm ngoài netfilter path"] --> PATH["Packet path thực"]
  K --> PATH
  CLOUD["Cloud SG / NACL / appliance ngoài host"] --> PATH
```

Sơ đồ chỉ để định hướng **nguồn quản lý và datapath**, không mô tả một thứ tự hook cố định giữa eBPF, netfilter, NIC hardware và cloud. Thứ tự phụ thuộc topology/kernel/CNI và điểm quan sát thực.

### 2.3. Những khái niệm hay bị nhập nhằng

| Khái niệm | Câu hỏi nó trả lời | Chưa đủ để kết luận |
|---|---|---|
| **Binary/tool** `iptables` | Công cụ nào hiện có thể gọi được? | Backend nào đang giữ toàn bộ rule, ai là owner? |
| **Backend** nf_tables/legacy | Quy tắc của công cụ được ghi ở framework nào? | Mọi packet đều đi qua framework đó |
| **Policy manager** firewalld/ufw/CNI | Ai dự kiến tạo, cập nhật, nạp và xóa rules? | Rule runtime đang đúng cấu hình mong muốn |
| **Effective ruleset** | Trong kernel có tables/chains/rules nào đang hiện diện? | Packet cụ thể đã match rule nào |
| **Datapath/hook** | Packet thật qua những xử lý nào? | Nếu capture không thấy, chắc do một rule DROP |
| **Counter/log/trace** | Có event hay packet match một đoạn xử lý không? | Kết quả nghiệp vụ HTTP/gRPC chắc chắn thành công |

Khi báo cáo, ghi cụ thể **“đã thấy rule trong nft chain ...”** thay vì nói mơ hồ **“firewall đang mở cổng”**.

## 3. Inventory chỉ đọc: xác định công cụ, backend và chủ sở hữu

Bước đầu tiên là **thu chứng cứ không thay đổi trạng thái**. Lệnh minh họa dưới đây dùng trên Linux host có quyền phù hợp; không chạy trên hệ thống ngoài phạm vi vận hành được cấp phép.

### 3.1. Phiên bản frontend/backend

```bash
# Xem iptables hiện hành đang sử dụng backend nào.
iptables -V
ip6tables -V

# Xem phiên bản nft nếu công cụ tồn tại.
nft --version

# Một số distro có binary riêng cho từng backend.
iptables-nft -V
iptables-legacy -V
ip6tables-nft -V
ip6tables-legacy -V

# Kiểm tra tên binary/đường dẫn nếu cần; chỉ đọc.
command -v iptables
command -v nft
```

Một ví dụ:

```text
iptables v1.8.x (nf_tables)
```

Điều này cho biết **lời gọi iptables đó** dùng backend nftables. Nếu thấy:

```text
iptables v1.8.x (legacy)
```

thì frontend đang thao tác giao diện legacy. **Không suy rằng chỉ có một backend đang có rules**: hai loại có thể tồn tại đồng thời, thậm chí cùng hook hoặc cùng đường packet khiến debug khó khăn.

Lệnh `iptables-nft` hoặc `iptables-legacy` có thể không tồn tại trên mọi distribution; sự vắng mặt của binary không chứng minh kernel chưa từng có rules ở backend tương ứng.

### 3.2. Những service thường quản lý rules

```bash
# Trả về trạng thái active nếu service tương ứng có trên hệ thống.
systemctl is-active firewalld
systemctl is-active nftables
systemctl is-active ufw

# Xem runtime policy manager nếu có.
firewall-cmd --state
ufw status verbose
```

Không phải mọi máy dùng systemd, firewalld hay UFW; lỗi “command not found” là tín hiệu inventory chứ không chứng minh không có firewall. Ngoài ra, một service hiện `inactive` không chứng minh rules mà nó đã tạo **được xóa hoàn toàn**. Một service `active` không chứng minh tất cả traffic được kiểm soát bởi service đó.

### 3.3. Bảng bằng chứng ban đầu

| Câu hỏi | Phép kiểm tra | Cách ghi nhận |
|---|---|---|
| iptables sử dụng nft hay legacy? | `iptables -V`, `ip6tables -V` | Backend của từng binary gọi |
| nft ruleset có gì? | `sudo nft -a list ruleset` | Families/tables/chains, priorities, handles |
| iptables có gì? | `sudo iptables -S` và các tables khác | Rule syntax và default policy theo backend |
| Legacy có rules khác không? | `sudo iptables-legacy -S` nếu có | Chỉ ghi riêng backend, không gộp nhầm |
| Ai quản lý? | Service status, firewalld/ufw runtime view, owner/config quản trị | Manager đã xác minh hoặc chưa rõ |
| Packet thật ở đâu? | Socket/route/netns, PCAP, firewall logs | Interface và flow cùng thời điểm |
| Có lớp bên ngoài không? | CNI/platform/cloud/network owner evidence | Phạm vi chưa thấy trong local rules |

**Không bao giờ dùng kết quả từ một command duy nhất làm bản kiểm kê “mọi firewall” trên Linux.**

## 4. Xác định packet đi qua INPUT, FORWARD hay OUTPUT

### 4.1. Luồng đi khái quát

```text
Packet đi vào NIC
       |
       v
PREROUTING / các xử lý ingress thích hợp
       |
       v
Routing decision
       |
       +--> Đích là local socket trên host?
       |           |
       |           v
       |          INPUT --> local process
       |
       +--> Forward đi host/network khác?
                   |
                   v
                FORWARD --> POSTROUTING --> NIC egress

Local process --> OUTPUT --> routing/postrouting xử lý phù hợp --> NIC egress
```

Đây là sơ đồ **IP path khái niệm**. Thực tế còn có XDP/tc ingress, bridge/netdev family, conntrack, NAT ở priorities khác nhau, local routing lookup, tunnels, VRF, NIC offload hoặc xử lý userspace. Không được dùng sơ đồ như danh sách chắc chắn mọi packet đi qua tất cả các hooks.

### 4.2. Hai phép thử HTTPS trông giống nhau nhưng chain khác

**Trường hợp 1 — Client kết nối dịch vụ trực tiếp trên host:**

```text
client -> host eth0:443 -> INPUT -> local server socket
```

Nếu firewall là host server, **INPUT** thường liên quan; reply của server đi **OUTPUT**. Nhưng nếu server nằm trong network namespace, container hoặc LB local proxy, thực tế còn có redirect/forwarding.

**Trường hợp 2 — Node định tuyến packet đến Pod/backend khác:**

```text
client -> node eth0 -> PREROUTING/DNAT/route -> FORWARD
       -> CNI bridge/veth -> Pod/backend
```

Trong trường hợp này, chỉ đọc `iptables -L INPUT` là sai phạm vi. Cần xác định **node thực sự local-terminate TCP hay chỉ forward traffic**.

### 4.3. Phân biệt return path

Nếu SYN đi qua FORWARD trên firewall A nhưng SYN-ACK đi firewall B, rule/counter của A không thể trả lời mọi vấn đề ở đường về. Stateful firewall có thể yêu cầu conntrack state; NAT mapping có thể nằm ở A chứ không ở B. Vì vậy đọc cả **original và reply tuples**, route và các điểm capture hai chiều.

### 4.4. IPv4, IPv6 và bridge path

Một rule ở `ip` family không áp IPv6. Một rule trong `inet` family có thể xử lý cả IPv4 và IPv6 tùy expression; một rule ở `bridge`/`netdev` nằm trong phạm vi hook khác. Bridge traffic không mặc định đi giống routed IP traffic: netfilter bridge handling phụ thuộc cấu hình/kernel và triển khai CNI.

**Không suy** “ipv4 INPUT ACCEPT” nghĩa Pod IPv6 hoặc traffic bridged không bị chặn.

## 5. Nhận diện hai backend của iptables

### 5.1. iptables-legacy

Giao diện `iptables-legacy` thao tác hệ thống x_tables/iptables truyền thống. Trên host hỗ trợ tương thích, các chains `INPUT`, `FORWARD`, `OUTPUT` và các tables truyền thống được hiển thị bằng lệnh tương ứng.

```bash
# Chỉ đọc backend legacy nếu được cài đặt.
sudo iptables-legacy -S
sudo iptables-legacy -t nat -S
sudo iptables-legacy -L FORWARD -n -v --line-numbers
```

**Chú ý:** Khi cùng host cũng có nftables rules, output legacy **không thể hiện** mọi quy tắc nf_tables. Legacy và nft có thể cùng đăng ký netfilter hooks; không quy thứ tự tổng thể chỉ từ thứ tự trong một chain.

### 5.2. iptables-nft

`iptables-nft` là giao diện cú pháp iptables làm việc với backend **nf_tables**. Những rules do frontend này tạo thường có thể được nhìn trong `nft list ruleset`.

```bash
# Chỉ đọc frontend nft-compatible khi có.
sudo iptables-nft -S
sudo iptables-nft -t nat -S

# Góc nhìn native về backend nf_tables.
sudo nft -a list ruleset
```

**Không mặc định** rằng `iptables-nft -S` có thể diễn tả mọi rule được tạo trực tiếp bằng ngôn ngữ nftables; cấu trúc `inet`, sets/maps, verdicts hoặc chains native có thể không ánh xạ thành cú pháp iptables đơn giản.

### 5.3. iptables và ip6tables có thể chỉ là aliases/wrappers

Một hệ thống có:

```text
iptables         -> iptables-nft
ip6tables        -> ip6tables-nft
iptables-legacy  -> legacy backend riêng
nft              -> native nftables CLI
```

Đây là ví dụ, không phải layout bắt buộc. Trên distro khác, đường dẫn symlink/alternatives và packages thay đổi.

**Quy tắc:** Luôn ghi output `-V` của **binary thực đang chạy** cùng dữ liệu ruleset. Không dùng kiến thức distro mặc định để thay bằng chứng máy hiện tại.

### 5.4. Khi hai backend cùng có rule

Ví dụ giả định:

```text
iptables-legacy -S  -> -A FORWARD -s 10.42.0.0/16 -j DROP
iptables-nft -S     -> -P FORWARD ACCEPT
nft list ruleset    -> thấy nft-compatible FORWARD accept policy
```

Không thể chỉ nhìn policy ACCEPT ở nft-compatible rồi nói packet sẽ qua: **legacy hook có thể còn một DROP**. Chiều ngược lại cũng đúng: legacy trống không loại trừ nft rule drop.

**Không khuyến nghị xóa hàng loạt rules để “thống nhất backend” trong lúc incident.** Phải xác minh owner, thứ tự hook, transition plan và rollback theo quản trị cấu hình.

## 6. Đọc nftables đúng family, table, base chain và priority

### 6.1. Một ruleset nftables có cấu trúc nhiều tầng

Ví dụ minh họa, không phải rule đề xuất áp production:

```nft
table inet fw_demo {
    set allowed_clients {
        type ipv4_addr
        elements = { 10.10.1.15, 10.10.1.16 }
    }

    chain input {
        type filter hook input priority filter; policy drop;
        ct state established,related accept
        iifname "lo" accept
        ip saddr @allowed_clients tcp dport 443 counter accept
    }

    chain forward {
        type filter hook forward priority filter; policy drop;
        ct state established,related accept
    }
}
```

Ý nghĩa:

- **Family `inet`** có thể bao phủ IPv4 và IPv6 trong một table, nhưng expression `ip saddr` chỉ match IPv4 trong ví dụ.
- **Base chain** có `type`, `hook`, `priority` và `policy`.
- Một **set** hỗ trợ match nhiều giá trị mà không cần một rule cho mỗi IP.
- `ct state established,related` áp dụng cho flow có conntrack state phù hợp theo cơ chế nền tảng; không chứng minh app-level request thành công.
- `counter` là statement đếm ở rule tương ứng; không phải mọi rule mặc nhiên có counter riêng.
- **Policy drop** của chain chỉ áp khi packet tới cuối base chain mà chưa được quyết định dừng phù hợp; các base chains/hooks khác vẫn cần kiểm tra.

### 6.2. Những family phổ biến

| Family | Phạm vi | Sai lầm thường gặp |
|---|---|---|
| `ip` | IPv4 | Dùng làm bằng chứng IPv6 không bị chặn |
| `ip6` | IPv6 | Dùng làm bằng chứng IPv4 không bị chặn |
| `inet` | Kết hợp IPv4/IPv6 theo biểu thức | Nghĩ mọi rule `inet` tự match cả hai family |
| `bridge` | Bridge-layer processing | Nhầm mọi bridged packet với routed FORWARD path |
| `netdev` | Hook gắn network device, ví dụ ingress | Không biết rule chạy trước điểm capture khác |
| `arp` (nếu khả dụng) | Một số xử lý ARP | Nhầm ARP/neighbor thành TCP/IP filter |

### 6.3. Xem hooks và handles

```bash
# In ruleset cùng handle identifiers, chỉ đọc.
sudo nft -a list ruleset

# Liệt kê tables; cấu trúc phụ thuộc hệ thống.
sudo nft list tables

# Khi biết family/table/chain hiện hữu, ví dụ:
sudo nft -a list chain inet fw_demo input
```

**Handles** hữu ích cho đối chiếu rule/event/counter, nhưng không phải định danh bất biến qua reload/recreate. Không chỉnh/xóa theo handle chỉ vì thấy rule cũ trùng tên.

### 6.4. Priority và nhiều base chains

Một packet có thể qua nhiều base chains gắn cùng hook ở **các priorities khác nhau**. Các priorities được xét theo thứ tự thích hợp với hook/framework; những chain cùng priority không nên được dùng như một thứ tự ổn định để viết chính sách phụ thuộc thứ tự.

**Đặc biệt quan trọng:** Verdict **`accept` trong một base chain** không nhất thiết đảm bảo packet được mọi base chain khác của cùng hook hoặc các hook tiếp theo cho qua. Một `drop` có thể kết thúc xử lý packet theo ngữ cảnh netfilter. Vì vậy:

> “Rule ở table A accept” **không đồng nghĩa** “firewall host accept toàn tuyến”.

Đối chiếu **mọi base chain phù hợp hook/family/priority** và các lớp datapath khác, không chỉ rule đầu match.

### 6.5. Thứ tự và sets/maps

Các rules trong một chain được đánh giá theo mô hình điều khiển tương ứng, có thể `jump`, `goto`, `return`, verdict maps hoặc sets động. Khi đọc:

1. Xác định packet đã vào base chain nào.
2. Kiểm tra từng condition theo **tuple thực trước/sau NAT** tại hook.
3. Theo các chain jumps/verdict maps cho tới kết quả có ý nghĩa.
4. Xem sets/maps có entries động nào đang match.
5. Đọc chain policy nếu không match rule kết thúc.
6. Kiểm tra base chains khác ở hook/priority sau.

Không chỉ tìm bằng `grep 443`; một set tên `service_ports` hoặc map theo interface có thể chứa TCP 443 mà không hiện trực tiếp trong rule expression.

## 7. iptables tables và chain order: vì sao `-L INPUT` chưa đủ?

### 7.1. Những tables truyền thống thường gặp

| Table iptables | Mục đích thường gặp | Điều cần đọc |
|---|---|---|
| `filter` | Chấp nhận/chặn packets (INPUT, FORWARD, OUTPUT) | Policy mặc định, rule order, chain jumps |
| `nat` | DNAT/SNAT/masquerade/redirect | Original/translated IP:port, hook thích hợp, conntrack |
| `mangle` | Mark/TOS/điều chỉnh thuộc tính | Policy routing, mark, QoS implications |
| `raw` | Một số xử lý trước conntrack, NOTRACK | Tracked/untracked flows |
| `security` | Một số MAC/security controls | Hệ thống có sử dụng hay không |

Không phải mọi table tồn tại/được dùng trên mọi kernel. Đọc điều thực có, không tự giả định.

### 7.2. Inventory cho đúng protocol family và table

```bash
# Với binary iptables hiện hành: các quy tắc filter.
sudo iptables -S
sudo iptables -L -n -v --line-numbers

# Các tables khác nếu hiện hữu.
sudo iptables -t nat -S
sudo iptables -t mangle -S
sudo iptables -t raw -S
sudo iptables -t security -S

# IPv6 filter/NAT khi công cụ/kernel hỗ trợ.
sudo ip6tables -S
sudo ip6tables -t nat -S

# Snapshot đầy đủ hơn theo frontend hiện hành (chỉ đọc, nhạy cảm).
sudo iptables-save -c
sudo ip6tables-save -c
```

Output có thể chứa IP nội bộ, addresses/sets và thông tin nhạy cảm; không dán nguyên vào ticket/chat rộng. `iptables-save` đọc backend được binary chọn, **không tự gộp legacy và nft**.

### 7.3. Đọc quy tắc theo thứ tự thực

Ví dụ minh họa:

```text
-P INPUT DROP
-A INPUT -m conntrack --ctstate ESTABLISHED,RELATED -j ACCEPT
-A INPUT -s 10.10.1.0/24 -p tcp --dport 443 -j ACCEPT
-A INPUT -p tcp --dport 443 -j DROP
```

Traffic TCP 443 từ `10.10.1.15` có thể match allow rule trước drop; client `10.10.2.15` có thể match drop. Nhưng đó chỉ là **INPUT/filter chain** với source IP không đổi trong ngữ cảnh; nếu DNAT, reverse proxy, marks, legacy/nft coexistence hoặc chain khác, cần xem toàn tuyến.

### 7.4. LOG không đồng nghĩa DROP

Trong iptables truyền thống, target `LOG` thường ghi log rồi **tiếp tục đánh giá**, không phải một verdict chặn. Trong nftables, statement `log` cũng có thể cùng tồn tại với `accept` hoặc `drop` trong rule.

Ví dụ:

```text
-A INPUT -p tcp --dport 443 -j LOG --log-prefix "fw-demo: "
-A INPUT -p tcp --dport 443 -j ACCEPT
```

Một log có tiền tố `fw-demo` **không chứng minh** packet bị drop; nó có thể được log trước khi accept. Ngược lại, default policy DROP có thể **không bật logging**, nên không có deny log không chứng minh không bị chặn.

## 8. firewalld: người quản lý policy ở mức zones và services

### 8.1. firewalld không phải một filter độc lập trên mỗi packet

`firewalld` là hệ thống quản lý firewall rules theo zone, service, port, rich rule, policy và các tính năng khác. Trên nhiều distro/phiên bản, backend có thể là nftables; một số cấu hình/phiên bản có backend khác. **Phải xác minh trên host thật**, không suy từ distro name.

### 8.2. Runtime và permanent configuration khác nhau

firewalld phân biệt:

- **Runtime configuration:** trạng thái đang được firewalld áp dụng trong lúc chạy.
- **Permanent configuration:** cấu hình dự kiến tồn tại qua reload/restart tương ứng.
- Quy tắc do công cụ khác thêm trực tiếp vào kernel có thể **không thuộc mô hình sở hữu của firewalld**.

Lệnh chỉ đọc:

```bash
# Kiểm tra firewalld có hoạt động.
firewall-cmd --state

# Các zones hiện gắn với interface/source.
firewall-cmd --get-active-zones

# Xem runtime zone mặc định/zone đang được chỉ định.
firewall-cmd --list-all

# Xem mọi zones runtime khi cần.
firewall-cmd --list-all-zones

# Xem permanent config theo góc nhìn firewalld.
firewall-cmd --permanent --list-all

# Nếu dùng rich rules ở zone hiện tại.
firewall-cmd --list-rich-rules
```

Tùy firewalld version, service options và zone selection, nên ghi **zone cụ thể** đã kiểm tra; `--list-all` không thay `--list-all-zones`. Nếu firewalld không active, một số commands không trả runtime view; không tự chạy daemon/reload để cho lệnh hoạt động.

### 8.3. Zone assignment có thể làm lệch giả định

Ví dụ:

```text
public:
  interfaces: ens160
  services: ssh
  ports: 443/tcp

internal:
  interfaces: ens192
  services: ssh
  ports: 8443/tcp
```

Nếu request tới `8443` đi qua `ens160`, nhìn rule mở 8443 ở zone `internal` không đủ chứng minh ingress được phép. Cần xem **actual ingress interface/source zone assignment** và route. Khi source-based zone và interface-based zone cùng có, phải đọc cách firewalld version đang chọn zone/ưu tiên theo thiết kế.

### 8.4. Không chỉnh nft trực tiếp khi firewalld là owner

Một rule được thêm bằng `nft` ngoài firewalld có thể:

- Không xuất hiện trong `firewall-cmd --list-all`.
- Bị thay thế hoặc xóa khi daemon reload/reconcile theo ngữ cảnh.
- Không nằm trong desired permanent configuration.
- Tạo xung đột với zone/policy hoặc priority.

**Hướng xử lý:** đọc cả `firewall-cmd` và `nft list ruleset`, xác định owner của rule; nếu fix cần thay zone/service/rich rule, đề xuất qua owner/firewalld config management, không sửa ngẫu nhiên native nft rule trong production.

## 9. UFW: giao diện thuận tiện nhưng không thay thế bằng chứng kernel

### 9.1. UFW quản lý điều gì?

`ufw` (Uncomplicated Firewall) cung cấp giao diện quản lý các quy tắc firewall ở mức thuận tiện trên một số distro. Tùy phiên bản/distro, UFW có thể tạo rules qua iptables/frontend tương ứng và cấu trúc riêng. Không giả định UFW là lớp duy nhất hoặc giải thích mọi rule hiện trong host.

### 9.2. Lệnh chỉ đọc

```bash
sudo ufw status
sudo ufw status verbose
sudo ufw status numbered

# Quan sát backend thực song song.
iptables -V
sudo iptables -S
sudo ip6tables -S
sudo nft -a list ruleset
```

Một `ufw status: inactive` không đảm bảo netfilter ruleset rỗng, đặc biệt khi container runtime/CNI, firewalld hoặc security tooling khác thêm rules.

### 9.3. “ALLOW 443” trong UFW không đủ để kết luận

- Rule có thể dành cho một interface hoặc source CIDR khác.
- IPv4 rule có thể không áp IPv6, tùy cấu hình.
- Traffic forward khác traffic local INPUT.
- Rule ở backend khác vẫn có thể drop.
- Application không listen hoặc reverse path/NAT state vẫn có thể lỗi.
- UFW log không ghi từng flow hoặc có rate limit.

Điều cần làm là **đọc effective backend + flow thực + packet capture**, không chỉ nhìn chữ ALLOW trong status.

## 10. Docker, Podman, Kubernetes: runtime có thể thay rule bất cứ lúc nào

### 10.1. Container networking thường thêm DNAT/masquerade/forwarding

Một host Docker bridge có thể có:

```text
Public host:8080
     |
DNAT / port publishing
     |
Container:172.17.0.2:80
     |
veth / bridge / forwarding
```

Tùy version, rootless/network mode, firewall backend và cấu hình runtime, các rules có thể nằm trong iptables-compatible chains, nftables native structures hoặc cơ chế userspace khác. **Không giả định** luôn có chain tên `DOCKER` hoặc mọi release đều có cùng rule topology.

```bash
# Xem host network/link/route, chỉ đọc.
ip -br address
ip -d link show
ip -4 route show

# Xem rules (nếu runtime dùng những backend này).
sudo nft -a list ruleset
sudo iptables -t nat -S
sudo iptables -S FORWARD
```

Không chỉnh trực tiếp chains mà container runtime quản lý để “mở cổng” nếu chưa hiểu reconcile và thiết kế, vì sau restart/container recreate rules có thể thay đổi.

### 10.2. Kubernetes không tương đương iptables-only

Tùy cluster:

- **kube-proxy** có thể dùng iptables, IPVS hoặc các chế độ/triển khai khác.
- Một số CNI thực thi NetworkPolicy bằng **iptables/nftables**.
- Một số CNI sử dụng **eBPF/tc/XDP**, có thể thay hoặc bổ sung netfilter filtering.
- Service translation, Pod ingress/egress, NodePort, egress gateway, host firewall và cloud load balancer là **các lớp khác nhau**.

Ví dụ: `iptables -S` host rỗng nhưng một Pod bị NetworkPolicy deny ở eBPF datapath; hoặc `nft list ruleset` cho phép traffic ở host nhưng cloud security group từ chối trước khi đến node.

### 10.3. Quan sát Kubernetes theo dữ liệu có quyền

```bash
# Đọc chính sách Kubernetes nếu RBAC cho phép.
kubectl get networkpolicy -A

# Xem Pod IP, node và namespace trong phạm vi được cấp phép.
kubectl -n demo get pod api-0 -o wide

# Đọc services/endpoints phục vụ định vị điểm nhận.
kubectl -n demo get service
kubectl -n demo get endpointslice
```

`NetworkPolicy` là desired policy object; hiệu lực thực phụ thuộc CNI support, selectors và traffic path. Không suy “có NetworkPolicy object là kernel chắc drop flow X” khi chưa xem CNI observability/counters/packet evidence.

### 10.4. eBPF/XDP/tc/hardware offload

Nếu CNI hoặc chương trình khác gắn BPF tại interface, một phần traffic có thể bị drop, redirect hoặc NAT **trước khi chạm tới chain netfilter đang đọc**. Các lệnh chỉ đọc có thể hữu ích trên host có quyền:

```bash
# Cho biết link/interface và một số attachments.
ip -d link show

# Kiểm tra tc filters nếu hệ thống có tc.
tc filter show dev eth0 ingress
tc filter show dev eth0 egress

# Liệt kê network attachment BPF nếu bpftool được cài và cấp quyền.
sudo bpftool net
```

Output từ `bpftool net`/`tc` có thể không bao phủ toàn bộ cơ chế CNI/hardware offload, và không phải kernel nào cũng hỗ trợ đầy đủ. Cần kết hợp **CNI-specific flow logs/observability**, owner và capture ở điểm trước/sau datapath.

**Không tự detach BPF programs hoặc reset CNI** để thử: có thể ngắt policy của toàn node/cluster.

## 11. Network namespace, VRF và rule visibility

### 11.1. Mỗi namespace có góc nhìn riêng

Network namespace trên Linux có thể có interfaces, routes, sockets, netfilter instances và conntrack context của riêng nó. Chạy:

```bash
sudo nft list ruleset
sudo iptables -S
```

trong **host namespace** không mặc định cho bạn thấy mọi rule thực thi bên trong container/Pod namespace.

### 11.2. Đọc namespace mà process đang chạy

```bash
# Xem netns của shell hiện tại và process PID đã được xác minh.
readlink /proc/self/ns/net
readlink /proc/12345/ns/net

# Liệt kê namespace được đăng ký tên bằng ip netns.
ip netns list

# Khi namespace có tên hợp lệ, chỉ đọc rule/route của nó.
sudo ip netns exec demo-ns ip -br address
sudo ip netns exec demo-ns ip route show
sudo ip netns exec demo-ns nft list ruleset

# Với PID thực đã xác minh của process đúng container:
sudo nsenter -t 12345 -n ip route show
sudo nsenter -t 12345 -n nft list ruleset
```

**Không dùng PID 12345 trên máy thật**; đây chỉ là placeholder. Runtime-created Pod namespaces có thể **không hiển thị trong `ip netns list`** vì không đăng ký tên như các netns thủ công. Không dùng việc danh sách rỗng để kết luận không có containers.

### 11.3. VRF và policy routing

VRF hoặc policy routing có thể chọn route/egress interface khác với default của shell. Một rule firewall có điều kiện `iifname`, `oifname`, mark, conntrack zone hoặc source prefix sẽ match khác khi route thay đổi.

```bash
ip -4 rule show
ip -4 route show table all
ip -6 rule show
ip -6 route show table all
ip -4 route get 203.0.113.80
```

Tra route từ shell là **dự kiến của ngữ cảnh shell**, không bảo đảm đúng route socket đã bind source/mark/VRF khác hoặc qua proxy.

## 12. Conntrack và NAT: đọc cùng flow ở hai phía

### 12.1. Vì sao một rule có thể match IP khác packet client?

NAT có thể đổi địa chỉ/cổng:

```text
Client side:
  10.10.1.15:51500 -> 203.0.113.80:443

After SNAT:
  198.51.100.25:62011 -> 203.0.113.80:443

Reply before reverse NAT:
  203.0.113.80:443 -> 198.51.100.25:62011

Reply after reverse NAT:
  203.0.113.80:443 -> 10.10.1.15:51500
```

Tại hook/điểm bắt khác nhau, source/destination có thể đã dịch. Không so một rule có `ip saddr 10.10.1.15` với capture outside chỉ chứa `198.51.100.25` rồi kết luận rule không thể match khi chưa biết thứ tự NAT/packet path thực.

### 12.2. Read-only conntrack

```bash
# Đọc TCP conntrack entries, có thể nhiều dữ liệu trên host tải cao.
sudo conntrack -L -p tcp

# Filter original tuples nếu công cụ/kernel hỗ trợ.
sudo conntrack -L -p tcp \
  --orig-src 10.10.1.15 --orig-dst 203.0.113.80

# Đọc thống kê conntrack (không reset).
sudo conntrack -S

# Xem count/max trong namespace đang đọc (khi file tồn tại).
cat /proc/sys/net/netfilter/nf_conntrack_count
cat /proc/sys/net/netfilter/nf_conntrack_max
```

Các dấu trạng thái như `[UNREPLIED]` nghĩa owner không thấy reply theo conntrack context; **không chứng minh server không gửi packet**. Flow có thể đi đường về khác, nằm ở firewall khác hoặc capture chỉ thấy một phía. `ESTABLISHED` ở TCP/conntrack **không chứng minh HTTP request hoàn tất**.

### 12.3. NAT là trạng thái flow, không phải mỗi packet được xét giống nhau

Trong nhiều cách triển khai stateful NAT, rule NAT liên quan tới việc thiết lập mapping cho connection; những packet sau đi theo trạng thái/mapping, không phải đơn giản tăng counter mỗi packet qua cùng một rule NAT như filter rule. **Không dùng counter rule NAT đơn lẻ để dự đoán tổng số bytes ứng dụng đã chuyển**.

### 12.4. Không flush state để thử

Tránh trong troubleshooting production:

```text
conntrack -F             # flush toàn bộ flow state
iptables -F              # xóa rules trong chain/table mặc định
nft flush ruleset        # xóa ruleset nftables
systemctl restart ...    # có thể reconcile/firewall reload
```

Đây là **ví dụ lệnh nguy hiểm cần tránh**, không phải hướng dẫn thực thi. Flush conntrack có thể phá hàng nghìn TCP sessions/NAT mappings đang sống; xóa rules có thể mở hoặc chặn traffic ngoài ý muốn. Chỉ thay đổi trong change window được phê duyệt với scope, backup, rollback, giám sát và người chịu trách nhiệm.

## 13. Rule order, verdicts và chain policy: đối chiếu từng điều kiện

### 13.1. ACCEPT không phải lúc nào là cuối cùng trên toàn hệ thống

Một nft rule `accept` trong chain `inet filter forward` có thể cho qua **base chain đó**, nhưng packet còn có thể gặp các base chains khác của cùng hook/priorities tiếp theo hoặc hook khác trên path. Một iptables rule `ACCEPT` trong filter FORWARD không chứng minh không có chặn ở bridge/eBPF/cloud.

Để nói “gói được phép qua firewall”, cần khớp:

- **Đúng chain/hook** mà packet đi qua.
- **Đúng family** IPv4/IPv6.
- **Đúng ingress/egress interfaces**, source/dest sau NAT.
- **Đúng conntrack state, mark, set membership, time/rate matches**.
- Các xử lý **trước và sau chain**.
- **Packet evidence** nó thực sự xuất hiện tại egress/endpoint.

### 13.2. Drop có thể đến từ chain policy

Một base chain có policy `drop` có thể drop packets **không match bất kỳ allow rule nào** mà không có log đi kèm. Khi tìm “DROP” trong ruleset mà không thấy, kiểm tra **base chain policy**.

```text
chain forward {
  type filter hook forward priority filter; policy drop;
  ip saddr 10.42.0.0/16 ip daddr 10.30.0.0/16 tcp dport 8443 accept
}
```

Một flow TCP/8443 từ subnet khác đi qua FORWARD sẽ gặp policy drop nếu không có rule hoặc xử lý khác làm thay đổi verdict. Đừng suy không có drop chỉ vì không có statement `drop` viết tường minh.

### 13.3. Rule `log` và `counter` không tự là verdict

Trong nftables, statement `counter` tăng bộ đếm cho những packet match; statement `log` ghi thông tin theo cấu hình. Cả hai **không tự đồng nghĩa** drop hoặc accept. Trong iptables, `LOG` target thường tiếp tục xử lý.

Một sự kiện log có thể xuất hiện **trước** một rule accept, hoặc log là rate-limited. Cần xác minh rule verdict/thứ tự và PCAP.

### 13.4. Một ví dụ đọc chuỗi điều kiện

Giả sử nft chain minh họa:

```nft
table inet fw_demo {
    chain forward {
        type filter hook forward priority filter; policy drop;
        ct state established,related accept
        iifname "lan0" oifname "wan0" ip saddr 10.10.1.0/24 tcp dport 443 counter accept
        ip protocol tcp tcp dport 443 log prefix "tcp443-other: " drop
    }
}
```

Để đánh giá SYN từ `10.10.1.15:51500` tới `203.0.113.80:443`:

1. Có thật packet được routed FORWARD không?
2. Đi vào `lan0` và dự kiến ra `wan0` theo route/VRF không?
3. Source lúc evaluation còn `10.10.1.15` hay đã NAT trước đó?
4. Conntrack đang `NEW` hay một trạng thái khác?
5. Rule `accept` có match và counter tăng đúng cửa sổ không?
6. Có base chain/hook khác drop sau đó không?
7. Có packet sau firewall và SYN-ACK về không?

Cùng một ruleset không đủ nếu thiếu topology/flow.

## 14. Counters, logs, trace và packet capture: ghép quyết định với gói

### 14.1. Đọc counters đúng thời điểm

```bash
# nft counters xuất hiện khi ruleset có counter statements/objects.
sudo nft -a list ruleset

# iptables filter counters; backend của binary tùy máy.
sudo iptables -L FORWARD -n -v --line-numbers

# NIC/qdisc drop counters là bằng chứng riêng, không phải rule verdict.
ip -s link show dev eth0
tc -s qdisc show dev eth0
```

Nếu counter rule tăng từ 1000 lên 1010 trong một phút có mười clients cùng match, bạn **không biết chắc** client đang lỗi là một trong mười events. Cần thử nghiệm có phạm vi, timestamp, flow-specific logging hoặc packet capture. Counters có thể thay đổi khi daemon reload, rule recreated, hardware flow offload hay traffic bypass path.

### 14.2. Thu log policy theo flow

Một event minh họa:

```text
timestamp=2026-12-08T09:10:07.355+07:00
device=app-node-a
hook=forward
family=inet
src=10.42.1.15 sport=51500
dst=10.30.0.20 dport=8443
proto=tcp flags=SYN
action=DROP
rule=demo-fw-42
ct_state=NEW
```

Để kết luận log thuộc request thật, cần:

- Timestamp cùng cửa sổ và timezone/clock sync.
- Source/dest tuple thực trước/sau NAT tại hook.
- Interface/zone/namespace/VRF liên quan.
- Rule ID/handle và action semantics.
- Log được tạo trước/ sau matching nào? Có chỉ là log statement không?
- Packet capture ingress/egress xác nhận gói có/không tới.

**Không thấy log deny ≠ firewall cho phép**; logging có thể tắt, sampling, rate-limited hoặc packet đi qua lớp khác.

### 14.3. nft trace là công cụ quan sát có điều kiện

```bash
# Chỉ đọc trace events ĐÃ được bật cho các packets phù hợp.
sudo nft monitor trace
```

**Quan trọng:** `nft monitor trace` không tự bật tracing cho mọi packet. Nó chỉ xem sự kiện từ packets được đánh dấu tracing (ví dụ qua rule `meta nftrace set 1`) trong configuration thích hợp. Việc thêm rule tracing là **thay đổi cấu hình** có thể tăng CPU/log volume và lộ flow metadata; không tự thêm trên production. Nếu chưa bật trace, output trống **không chứng minh flow chưa tới firewall**.

### 14.4. iptables TRACE cũng không phải lệnh đọc

Một số cấu hình có target `TRACE` hoặc cơ chế tương ứng, nhưng **thêm TRACE rule** làm thay đổi policy/rule path và có overhead. Trong bài học này chỉ **đọc những traces sẵn có**, không tự chèn rule hoặc bật global kernel logging. Việc bật trace nếu thực sự cần phải được owner phê duyệt với scope/time limit và rollback.

### 14.5. Bắt gói hai phía thay vì đoán

```bash
# Ví dụ ngắn ở interface phía client; IP dùng cho tài liệu.
sudo tcpdump -ni lan0 -s 128 -c 120 \
  -w /secure/incident/fw-lan.pcap \
  'host 10.10.1.15 and tcp port 443'

# Bắt ở phía WAN; nếu SNAT phải dùng translated tuple.
sudo tcpdump -ni wan0 -s 128 -c 120 \
  -w /secure/incident/fw-wan.pcap \
  'host 203.0.113.80 and tcp port 443'
```

Hai phép bắt cần chạy **đồng thời**, bắt trước request, xác nhận interface thật, filter NAT, thời gian và dropped-packet counters. Đường `/secure/incident` chỉ là minh họa cho kho lưu được phê duyệt; không tự tạo file ở nơi thiếu ACL.

Một packet thấy ingress mà không thấy egress chưa tự là policy drop: có thể route khác, NAT/DNAT đổi tuple, eBPF offload, capture wrong interface, local delivery hoặc capture loss.

## 15. Kết hợp routing, rp_filter và Linux sysctl chỉ đọc

### 15.1. Không phải mọi packet drop đều do firewall rule

Linux có thể từ chối hoặc không chuyển tiếp packet do:

- Không có route hợp lệ.
- Neighbor resolution (ARP/NDP) thất bại.
- IPv4 reverse-path filtering (khi có cấu hình phù hợp).
- IPv4 forwarding chưa bật cho lưu lượng transit.
- MTU/PMTUD, source address validation hoặc policy route.
- CNI namespace/network interface sai.
- TCP socket không listen hoặc backlog/host resource limits.

Các hiện tượng đó có thể **giống firewall DROP** ở client: SYN retransmission rồi timeout. Vì vậy không chỉ đọc ruleset; phải so route/neighbor/interface và reply path.

### 15.2. Lệnh quan sát

```bash
ip -4 route show table all
ip -4 rule show
ip -6 route show table all
ip -6 rule show

# Route dự kiến cho một flow IPv4 đơn giản.
ip -4 route get 203.0.113.80 from 10.10.1.15

# IPv4 forwarding và rp_filter: chỉ đọc.
sysctl net.ipv4.ip_forward
sysctl net.ipv4.conf.all.rp_filter
sysctl net.ipv4.conf.eth0.rp_filter

# IPv6 forwarding khi cần.
sysctl net.ipv6.conf.all.forwarding

# Neighbor states và counters.
ip -4 neigh show
ip -6 neigh show
ip -s link show dev eth0
```

**Lưu ý `rp_filter`:** áp dụng cho IPv4 source validation theo reverse-path routing; tương tác giá trị `all` và per-interface có semantics kernel riêng. Nó có thể gây vấn đề với route bất đối xứng, nhưng **không thay thế kiểm tra policy/firewall/conntrack**. Không tự đặt `rp_filter=0` để thử trên production.

### 15.3. Đường về cần được xác minh riêng

Một client SYN đi qua FORWARD và server nhận, nhưng SYN-ACK trả qua firewall khác không có conntrack state. Trong trường hợp đó, trạng thái `INPUT ACCEPT` ở client-side firewall không giải thích timeout. Cần:

1. Server capture thấy SYN và gửi SYN-ACK?
2. Route từ server về **source IP sau SNAT** chọn gateway nào?
3. FW nhận reply có state/NAT mapping không?
4. Có DROP/INVALID log cùng 5-tuple không?
5. Client thấy SYN-ACK hoặc ICMP reject không?

**Không** thêm rule allow inbound toàn bộ để chữa lỗi return-path khi chưa chứng minh nguyên nhân.

## 16. Phân biệt kernel có rule với daemon đang quản lý desired state

### 16.1. Runtime và persistent là hai câu hỏi khác nhau

Một rule có thể:

- Được nhập bằng CLI tạm thời.
- Được nạp bởi service/unit ở boot.
- Do firewalld runtime nhưng **không có trong permanent**.
- Do container runtime/CNI tạo khi container/Pod xuất hiện.
- Được automation/agent cấu hình định kỳ và sẽ bị reconcile.
- Còn sót trong kernel sau khi service quản lý dừng.
- Chỉ tồn tại ở host/namespace khác.

Vì thế:

> “Rule đang tồn tại trong kernel” không đồng nghĩa “đã tìm thấy người sở hữu và nguồn cấu hình bền vững của rule”.

### 16.2. Bảng nhận diện nguồn quản lý

| Dấu hiệu | Có thể gợi ý | Cần kiểm chứng |
|---|---|---|
| `firewall-cmd --state` active, zones/rich rules có chính sách | firewalld quản lý các rule đó | So effective nft rules và zone mapping |
| `ufw status verbose` active | UFW quản lý tập rule UFW | So backend, custom rules và lớp khác |
| `nftables.service` active | Rules có thể được nạp theo service/config | So runtime ruleset và nguồn quản trị được owner xác nhận |
| Có chains mang tên runtime/container | Container/network tool đã tạo | Xác minh runtime version, network mode và owner |
| `kubectl get networkpolicy` có policies | Cluster có desired policy objects | CNI implementation/flow logs thực tế |
| eBPF programs attached ở NIC/Pod path | Có datapath ngoài iptables thông thường | CNI/network owner, policy maps/counters |
| Chỉ iptables legacy có DROP | Legacy rules có thể còn ảnh hưởng | Xác minh packet path/backend coexistence |
| Không có service quản lý active | Có thể là rules thủ công, cloud hoặc service đã dừng | Không suy rules rỗng; kiểm tra kernel và platform |

Không suy nguồn quản lý chỉ từ **tên chain**, vì tên có thể trùng, bị thay giữa versions hoặc được người vận hành tạo thủ công.

### 16.3. Vì sao “fix bằng nft add rule” dễ bị ghi đè?

Nếu firewalld/CNI/automation là owner, một rule thêm thủ công có thể:

- Bị xóa khi reload/reconcile.
- Không áp dụng cho mọi replicas/nodes.
- Mâu thuẫn với policy trong config management.
- Tạo thứ tự hook không mong muốn.
- Chỉ giải quyết thử nghiệm tạm, làm lệch desired state và audit.

Hướng bền vững là **sửa nguồn quản lý đúng**, triển khai qua change process, xác minh effective rules và packet outcome sau rollout. Worker ở bước viết bài **không tự thay đổi môi trường**.

## 17. Cloud firewall, appliances và lớp ngoài host

Một VM có thể chạy nftables nhưng còn được bảo vệ bởi:

- Cloud security groups/firewall rules.
- Subnet network ACLs.
- Hypervisor/vSwitch distributed firewall.
- On-prem firewall/router ACL.
- Load balancer listener/policy.
- WAF hoặc API gateway ở HTTP layer.

Ví dụ: local nft INPUT ACCEPT, nhưng security group không cho phép TCP/443 từ source prefix. SYN có thể **không bao giờ tới VM**. Không thể dùng local nft counter để chứng minh lỗi cloud rule nếu chưa có cloud flow logs hoặc capture trước ranh giới.

Ngược lại WAF trả **HTTP 403** chứng minh client đã nhận HTTP response từ thành phần đó; không thể gọi cùng TCP connection là “SYN bị nft INPUT DROP hoàn toàn” nếu không có attempts/hops khác cần xét.

### 17.1. Phân biệt các loại phản hồi

| Client thấy | Diễn giải ban đầu | Tiếp theo |
|---|---|---|
| TCP connect timeout | Không hoàn tất handshake | SYN/SYN-ACK hai đầu, routes, ACL, state, capture |
| TCP RST sau SYN | Có endpoint/middlebox chủ động reset | Xác định ai tạo RST bằng hai điểm |
| ICMP unreachable/prohibited | Một điểm trả thông điệp điều khiển | Type/code/source, quoted packet, policy |
| TLS handshake/cert error | TCP có thể đã hoàn tất; TLS chưa thành công | Client TLS logs, SNI, chain, mTLS, ALPN |
| HTTP 403 | HTTP-level policy/application response | WAF/ingress/request ID, không chỉ nft |
| HTTP 502/504 | Gateway đã trả HTTP response | Upstream TCP/TLS/HTTP leg/backend |
| gRPC UNAVAILABLE | Lỗi gRPC/transport theo context | Headers/trailers/stream/deadline và proxy logs |

Đừng biến lỗi mọi tầng thành “firewall Linux đóng cổng”. Mỗi kết luận phải khớp **giai đoạn thực đã đi tới**.

## 18. Kịch bản nhanh: vì sao nft list ruleset rỗng vẫn có chặn?

Nếu `nft list ruleset` rỗng, còn ít nhất các khả năng sau:

1. `iptables-legacy` có rules.
2. CNI/eBPF/tc/XDP/hardware offload xử lý packet ngoài nf_tables.
3. Linux policy routing/`rp_filter`/neighbor/forwarding làm packet không tới nơi.
4. Cloud SG/NACL, firewall appliance hoặc hypervisor chặn trước host.
5. Traffic đi qua namespace host khác, Pod/container có datapath khác.
6. Process không tạo flow như tưởng: DNS/HTTP proxy/sidecar/connection pool.
7. Service backend không listen hoặc reply route lỗi.
8. Capture sai interface, filter, IP family hoặc time window.

**Không nên đưa “nft rỗng” lên đồng nghĩa “máy không có firewall hoặc mọi đường đều thông”.** Nó chỉ là bằng chứng về **một ruleset tại một network namespace**.

## 19. Quy trình 12 bước chẩn đoán read-only

### Bước 1 — Chốt symptom và affected flow

Ghi process/host/Pod/namespace, hostname, IP family, TCP/UDP port, thời điểm, client error, request/attempt ID, phạm vi ảnh hưởng. Ví dụ “Pod A TCP SYN tới `10.30.0.20:8443` timeout” cụ thể hơn “service không vào mạng”.

### Bước 2 — Xác minh TCP endpoint thật

Có forward proxy/sidecar/LB không? DNS trả A hay AAAA? Socket có reuse hay tạo SYN mới? Dùng `ss`, client verbose logs, request IDs và route của process, không mặc định URL hostname là địa chỉ TCP đích.

### Bước 3 — Xác minh network namespace

Đây là flow host-local, forwarded qua node hay process trong Pod netns? Nếu `iptables -S` host trống, có chắc đó là namespace chứa datapath cần xét không?

### Bước 4 — Xác minh đường đi và đường về

Đọc `ip route`/`ip rule`, source address, interface/VRF, NAT mapping, route server về source sau SNAT. Vẽ đường gồm cloud/firewall/LB/CNI thực có.

### Bước 5 — Inventory frontends và managers

Chạy `iptables -V`/`ip6tables -V`, `nft --version`, kiểm tra firewalld/UFW/service status và runtime owners. Không thay alternatives hoặc restart daemon chỉ để khám phá.

### Bước 6 — Thu effective rules từ backend phù hợp

Đọc `nft -a list ruleset`, iptables/nft-compatible và legacy khi có; phân biệt `ip`/`ip6`/`inet`/`bridge`/`netdev`, tables NAT/filter, base chains/hook priorities.

### Bước 7 — Xác định chain và conditions mà packet sẽ gặp

Local INPUT, FORWARD hay OUTPUT? Có DNAT/SNAT? Match source/port/zone/interface/ct state thế nào? Có sets/maps, chain jumps hoặc policy drop không? Kiểm tra hooks khác chứ không chỉ ACCEPT đầu tiên.

### Bước 8 — Xem lớp không hiển thị trong netfilter view

Docker/Kubernetes CNI/eBPF, IPVS, tc/XDP, hardware offload, cloud security group, hypervisor và firewall ngoài host. Hỏi owner hoặc dùng observability phù hợp; không coi output nft là tổng thể.

### Bước 9 — Thu packet capture hai điểm nhỏ

Bắt trước/sau ranh giới nghi ngờ, giữ đúng tuple ở mỗi điểm, có NAT mapping, chạy cùng time window và ghi capture loss. Không bắt full payload multi-tenant ngoài mục đích.

### Bước 10 — Ghép counter/log/trace và state

Counter delta, log DROP/REJECT đúng 5-tuple, `conntrack -L/-S`, nft trace **nếu sẵn có**. Không có log không chứng minh allow; counters tổng không chứng minh flow cụ thể.

### Bước 11 — Bác bỏ giả thuyết

Ví dụ: “nft inet forward default drop chặn SYN đến Pod”. Dự đoán: ingress có SYN, không có egress, policy/counter đúng flow, Pod không thấy SYN. Nếu Pod thấy SYN và gửi SYN-ACK, giả thuyết chặn chiều request không còn đúng; chuyển sang đường về.

### Bước 12 — Chuyển đề xuất thay đổi cho đúng owner

Nếu đã biết firewalld là owner, đề xuất zone/policy change qua firewalld config workflow; nếu CNI NetworkPolicy, qua team cluster; nếu legacy rule, qua change owner; nếu cloud SG, qua owner cloud. Ghi scope, approval, rollback, tests trước–sau, tránh mở toàn bộ firewall.

## 20. Tám tình huống thực hành với lời giải

### Tình huống A — iptables hiện nft nhưng người vận hành nhìn legacy

**Triệu chứng:** `iptables -V` trả `(nf_tables)`. `iptables -L INPUT` báo ACCEPT, nhưng `iptables-legacy -S` có legacy FORWARD DROP. Một kết nối container egress timeout.

**Cách nghĩ:** Có thể cả hai backends cùng có rules, đồng thời traffic container đi FORWARD. Không kết luận legacy rule đã chặn chỉ vì tồn tại; cần xem correct path/tuple và egress PCAP/log/counters.

**Kiểm chứng:** Đọc cả `iptables-nft/legacy`, native nft, route/interface, FORWARD counter delta và capture hai bên. Nếu legacy DROP đúng flow được xác nhận, fix phải theo owner legacy migration, không “chèn ACCEPT ở nft” rồi mặc định thắng.

### Tình huống B — firewalld active, zone sai interface

**Triệu chứng:** Host server có `firewalld` active; `firewall-cmd --list-all` hiện `8443/tcp` trong zone internal. Client tới `8443` lại timeout khi packet vào interface `ens160` thuộc public zone.

**Phân tích:** Một zone cho phép port không áp mọi interface. Cần xem active zones/source matching và effective nft/iptables rules. Đồng thời kiểm tra server có listen `8443` và reply path.

**Kiểm chứng:** `firewall-cmd --get-active-zones`, `--list-all-zones`, `ss -ltnp`, nft ruleset và capture ingress. Nếu policy public drop được log cùng flow, điều tra thiết kế zone/owner.

### Tình huống C — UFW inactive nhưng container vẫn bị chặn

**Triệu chứng:** `ufw status` là inactive. Pod/container không đến được DB, nhưng host có CNI eBPF policy hoặc cloud SG đang chặn.

**Phân tích:** UFW chỉ là một policy manager; inactive không chứng minh thiếu lớp security khác. Tìm CNI flow logs, policy selectors, node egress, source IP sau NAT và SG/NACL evidence.

**Kết luận:** Chỉ nói “UFW không active” là một quan sát inventory; không thể suy “host không chặn”. Không chạy `ufw enable` hoặc sửa iptables vô căn cứ.

### Tình huống D — nft FORWARD ACCEPT nhưng traffic bị drop ở base chain khác

**Triệu chứng:** Một chain nft `inet filter forward` có rule allow TCP 443; chain của thành phần khác gắn forward hook ở priority khác có default drop. Client timeout.

**Phân tích:** ACCEPT trong một base chain không bảo đảm các base chains khác cho qua. Cần liệt kê **toàn bộ chains cùng hook/đường đi** và thứ tự priorities, rồi xác minh packet match chain nào.

**Kiểm chứng:** `nft -a list ruleset`, counters/log/traces nếu sẵn, PCAP trước/sau. Không tự xóa base chain vì “trùng chức năng”; phải xác định owner.

### Tình huống E — IPv4 hoạt động, IPv6 bị chặn

**Triệu chứng:** `curl -4` đến API trả HTTP 200, `curl -6` không hoàn tất TCP connect. iptables IPv4 có allow rule.

**Phân tích:** `iptables`/`ip` family không tự bảo đảm IPv6. Cần xem `ip6tables`, `nft ip6/inet`, IPv6 route/RA/NDP, IPv6 cloud SG/listener và source address.

**Kiểm chứng:** Capture IPv6 SYN/SYN-ACK, đọc `ip -6 route get`, policy IPv6 và LB listener. Không xóa AAAA làm fix đầu tiên khi chưa hiểu khách IPv6-only.

### Tình huống F — NAT mapping khiến bộ lọc firewall bị lệch

**Triệu chứng:** Client `10.10.1.15:51500` mở TCP 443; outside capture chỉ thấy `198.51.100.25:62011`. Người điều tra lọc `ip saddr 10.10.1.15` ở WAN nên không thấy gói.

**Phân tích:** Source đã SNAT; thiếu gói trong filter không đồng nghĩa firewall drop. Cần original/reply tuple từ conntrack và đúng điểm NAT.

**Kiểm chứng:** Đọc NAT rule/mapping, capture cả phía trong và ngoài với filter tương ứng, xem counters đúng window. Nếu phía ngoài có SYN và server có SYN, đừng kết luận chặn chiều đi.

### Tình huống G — DROP ở eBPF trước nft FORWARD

**Triệu chứng:** `nft list ruleset` không có DROP liên quan, `iptables -S` cũng không. CNI flow log báo egress DENY cho Pod A; node uplink không thấy SYN.

**Phân tích:** Pod policy được thực thi tại CNI eBPF/tc path trước khi packet tới egress netfilter chain dự kiến. Cần ghép Pod IP/namespace/labels, CNI policy source, timestamp và packet capture ở Pod/veth.

**Kết luận:** Nếu flow log/CNI counters và capture đồng nhất, điều tra Kubernetes NetworkPolicy/CNI policy owner; không chỉnh nft một cách vô căn cứ.

### Tình huống H — Log ALLOW chiều đi, ACK chiều về bị firewall khác drop

**Triệu chứng:** Firewall A ghi allow SYN; server thấy SYN và gửi SYN-ACK. Client chỉ retransmit SYN. Firewall B trên return path có log conntrack INVALID/drop.

**Phân tích:** Quy tắc allow ở A không bao phủ firewall B hoặc đường reply. Kiểm tra route server→source **sau SNAT**, session state owner và chính sách FW-B. Một đường bất đối xứng không luôn sai, nhưng stateful inspection thiếu state có thể làm reply rơi.

**Kết luận:** Có bằng chứng về lỗi return path nếu các log/PCAP khớp đúng flow; không đề xuất mở TCP/443 toàn bộ ở A.

## 21. Bảng quyết định nhanh theo bằng chứng

| Dữ kiện có được | Chưa thể suy | Bước kiểm tra có giá trị |
|---|---|---|
| `iptables -L INPUT` trống | Không có firewall | FORWARD/OUTPUT, nat, nft/legacy, namespace |
| `iptables -V (nf_tables)` | Không có legacy rules | `iptables-legacy -S` nếu khả dụng, effective path |
| `nft list ruleset` rỗng | Không có chặn ở host/ngoài host | Legacy, CNI eBPF, route, cloud, TCP listener |
| firewalld active | Mọi packet do firewalld lọc | Zone mapping, runtime rules và nft backend |
| UFW inactive | Mọi host traffic được phép | Other managers/kernel/cloud datapath |
| nft rule ACCEPT match | Kết nối end-to-end thành công | Base chains khác, egress PCAP, return path |
| nft/iptables LOG event | Packet đã bị drop | Xem action/verdict và rule order |
| Counter DROP tăng | Flow đang lỗi gây tăng | Match 5-tuple/time, log/PCAP cô lập |
| Không thấy DROP log | Flow chắc được phép | Log mode, sampling, policy default drop, path |
| Ingress PCAP có SYN, egress không | Cụ thể firewall policy drop | Route, NAT, offload, interface, state, log |
| Backend nhận SYN, gửi SYN-ACK | Chiều về đã OK | Return route, FW B, NAT state, client PCAP |
| HTTP 403/502 tới client | TCP SYN của client bị silent drop | WAF/LB/upstream/app leg |
| Pod lỗi, host node bình thường | Firewall host sai | Pod netns, CNI/NetworkPolicy, SNAT, egress |
| Rule sau reload biến mất | Firewall không thể quản lý rule | Source manager, runtime/permanent/reconcile |

## 22. Mẫu báo cáo incident bằng chứng đúng lớp

Tất cả địa chỉ/tên/time bên dưới là minh họa:

```text
INCIDENT ID          : LINUX-FW-DEMO-005
Service              : orders-api -> backend tcp/8443
Thời gian            : 2026-12-08 09:10–09:25 ICT (UTC+07:00)
Symptom              : Pod orders-api connection timeout
Client/source        : 10.42.1.15:51500, netns Pod trên node-A
Destination          : 10.30.0.20:8443, TCP/IPv4
Actual route         : Pod veth -> node-A FORWARD -> egress gateway
Proxy/SNAT           : Có SNAT, translated tuple ghi trong session mapping
Local tool versions  : iptables v1.8.x (nf_tables), nft 1.x (điền thực tế)
Policy managers      : CNI eBPF policy + firewalld host (đã xác minh)
Host nft inventory   : Không thấy deny đúng flow ở forwarded chain
CNI flow observation : EGRESS DENY, policy demo-np-17, cùng tuple/time
Pod capture          : SYN phát từ Pod eth0
Node egress capture  : Không thấy SYN cùng flow, filter đã kiểm tra
Capture limitations  : Không thấy BPF hardware drop counters; ghi còn chưa biết
FW/NAT state         : Chưa tạo NAT mapping cho flow bị deny tại CNI
Observed             : CNI log deny cùng flow; SYN rời Pod, không tới node egress
Inferred             : Chặn tại CNI datapath trước host egress
Unknown              : Rule selector nào được deploy sai thiết kế?
Responsible owner    : Cluster networking / NetworkPolicy manager
Proposed next step   : Xác minh selector/policy desired state, audit deployment
Không thực hiện      : Không flush netfilter/conntrack, không tắt CNI/firewalld
After-fix proof      : SYN qua node egress, reply về Pod, TLS/HTTP ứng dụng OK
PCAP/privacy         : Chỉ metadata ngắn, giữ có ACL/retention theo chính sách
```

### 22.1. Mẫu bàn giao cho owner

```text
Đề nghị xác minh:
- Endpoint/flow và request ID thực, timestamp + timezone
- Host vs Pod namespace, ingress/egress interface, IPv4/IPv6
- iptables -V / ip6tables -V, nft ruleset và legacy rules nếu có
- Firewall manager và nguồn cấu hình desired state
- Hook/chain/family/priority, NAT và conntrack state
- Log decision/action và counter delta đúng flow
- Capture hai điểm có đồng bộ, capture loss, NAT mapping
- Return path và state ownership của firewall
- Phê duyệt thay đổi, rollback và kiểm tra end-to-end
```

### 22.2. Ba mức kết luận

- **Observed:** “`nft -a list ruleset` cho thấy base chain forward policy drop, và ingress PCAP có SYN.”
- **Inferred:** “Flow có thể bị forward policy drop; hiện chưa có rule counter/log đủ rõ và chưa xác minh mọi egress interfaces.”
- **Confirmed:** “Có log DROP đúng packet/flow, matching chain và point; PCAP hai phía hợp lệ, không có egress packet tương ứng.” Chỉ dùng mức này khi đã kiểm định sai lệch từ capture/NAT/route.

## 23. Những lỗi điều tra rất thường gặp

- **“Có iptables thì không cần đọc nft.”** Có thể iptables-nft hoặc native nft rules riêng.
- **“nft list ruleset là toàn bộ firewall của mọi lớp.”** Không bao phủ mọi eBPF/hardware/cloud rule hay legacy.
- **“iptables -L INPUT trống là firewall không chặn.”** Packet có thể đi FORWARD, OUTPUT, netdev/bridge hoặc ngoài host.
- **“firewalld là một firewall engine tách biệt.”** Firewalld quản lý rules qua backend; cần đọc effective datapath.
- **“UFW inactive = tất cả được phép.”** Các managers/layers khác vẫn có thể chặn.
- **“iptables-nft -S cho thấy mọi nft rule.”** Native nft structures có thể không biểu đạt đầy đủ qua iptables syntax.
- **“Legacy và nft không thể đồng tồn tại.”** Có thể đồng tồn tại và tạo conflict.
- **“ACCEPT ở chain này nghĩa tất cả hooks khác accept.”** Cần kiểm tra các base chains, priorities và layers.
- **“Chỉ grep DROP là đủ.”** Default policy drop hoặc verdict maps/sets có thể chặn.
- **“Log statement là quyết định DROP.”** Log không nhất thiết là terminating verdict.
- **“NAT counter là số bytes mỗi packet đi qua.”** Stateful mapping/rule evaluation khác filter counters.
- **“Chỉ xem IPv4 và nói cả IPv6 an toàn.”** Family `ip` khác `ip6`, `inet` cần match cụ thể.
- **“Một zone cho phép 443 thì mọi interface cho phép 443.”** Active zone/assigned source/interface matters.
- **“Ruleset đã lưu trên đĩa chắc đang active.”** Runtime và permanent/desired state có thể khác.
- **“Sửa nft bằng tay sẽ không bị xóa.”** Daemon/CNI/automation có thể reconcile.
- **“Pod eth0 giống host eth0.”** Khác network namespace và veth datapath.
- **“ip netns list trống nghĩa không có container namespaces.”** Runtime netns có thể không có tên.
- **“CNI NetworkPolicy luôn được iptables thực thi.”** Có CNI eBPF/tc/XDP implementation.
- **“iptables policy còn ở host thì Pod chắc đi qua nó.”** Cần xác định direct routing/offload/namespace/path.
- **“Không thấy DROP log thì chắc không có DROP.”** Logging không mặc định ở mọi rule/có rate limit.
- **“nft monitor trace trống nghĩa packet không tới.”** Cần nftrace đã bật trước.
- **“Rule counters tổng tăng chứng minh client tôi match.”** Nhiều flows có thể góp vào counter.
- **“Ingress có SYN, egress vắng là đã biết rule chặn.”** Route, NAT, wrong capture, offload có thể gây vắng.
- **“Server đã gửi SYN-ACK thì client chắc nhận.”** Return path/stateful FW có thể rơi reply.
- **“HTTP 403 nghĩa iptables DROP.”** HTTP layer response khác TCP silent drop.
- **“TCP connect thành công nghĩa HTTPS/gRPC nghiệp vụ OK.”** Cần kiểm tra TLS, HTTP status, gRPC trailers.
- **“Xóa firewall để xác minh nhanh.”** Có thể gây outage/lỗ hổng và mất chứng cứ.
- **“Chỉnh nhiều policy managers một lúc.”** Mất tính quy nguyên nhân và gây drift.
- **“Đính kèm toàn bộ ruleset/log/PCAP công khai.”** Có thể lộ IP, topology, secrets và dữ liệu khách hàng.

## 24. Bài tập tự đánh giá

### Bài tập 1 — iptables sử dụng backend nào?

Output `iptables -V` là `iptables v1.8.x (nf_tables)`. Điều này có nghĩa gì? Có đủ kết luận không có legacy rules không?

**Đáp án:** Lời gọi `iptables` hiện tại dùng backend nf_tables. Không đủ để kết luận legacy backend rỗng; nếu môi trường hỗ trợ, cần kiểm tra `iptables-legacy` riêng cùng effective packet path.

### Bài tập 2 — INPUT ACCEPT nhưng container TCP timeout

Host `iptables -L INPUT` hiển thị policy ACCEPT, nhưng Pod→backend TCP timeout. Chain nào có thể cần kiểm tra và vì sao?

**Đáp án:** Có thể FORWARD, CNI eBPF/tc, host network namespaces, NAT/overlay và return path, bởi flow có thể được forwarded thay vì local-delivered trên host. INPUT không bao quát mọi traffic.

### Bài tập 3 — nft accept có đảm bảo cuối cùng không?

Một base chain nft ở hook forward có rule `accept`, nhưng chain khác cùng hook với priority sau có policy drop. Packet đã chắc được phép tới server chưa?

**Đáp án:** Chưa. ACCEPT trong một base chain không bảo đảm các base chains/hooks/layers sau cho qua. Cần biết thứ tự, match và PCAP/counters/log đúng flow.

### Bài tập 4 — firewalld runtime và permanent

`firewall-cmd --list-all` thấy 8443/tcp được phép, `firewall-cmd --permanent --list-all` không thấy. Điều gì có thể xảy ra sau reload?

**Đáp án:** Runtime và permanent khác nhau; một rule chỉ runtime có thể không tồn tại sau reload theo firewalld semantics. Không tự reload để “kiểm tra”; ghi trạng thái và đề xuất đồng bộ desired config qua owner/change process.

### Bài tập 5 — UFW inactive có nghĩa firewall tắt hoàn toàn không?

Host trả `Status: inactive` từ `ufw status`; có thể kết luận không có chặn network ở host/cluster không?

**Đáp án:** Không. nftables/iptables native, CNI eBPF/tc/XDP, cloud SG/NACL, hypervisor và routing/conntrack có thể vẫn tác động. UFW chỉ là một manager.

### Bài tập 6 — Counter tăng nhưng không cùng flow

Một nft deny counter tăng 20 packets trong lúc bạn thử một request. Có thể khẳng định request của bạn bị drop bởi rule không?

**Đáp án:** Chưa. Counter có thể nhận nhiều flows. Cần timestamp, 5-tuple, NAT/namespace, log hoặc isolated test và PCAP trước/sau; lưu ý counter reset/reload.

### Bài tập 7 — Có log nhưng không có drop?

Một iptables rule `-j LOG` ghi lại TCP 443, rule tiếp theo `-j ACCEPT`. Có được gọi log đó là deny event không?

**Đáp án:** Không. LOG thường không là terminating verdict và packet có thể được accept sau đó. Phải đọc chain order/action và packet egress.

### Bài tập 8 — Không thấy TRACE

Bạn chạy `nft monitor trace` 30 giây không có dòng nào. Có chắc packet không tới netfilter không?

**Đáp án:** Không. Trace cần những packets được đánh dấu nftrace bởi config sẵn có; monitor không tự bật tracing. Cần kiểm tra log/counters/PCAP hoặc xin approval để instrument có phạm vi khi thật cần.

### Bài tập 9 — Legacy có rule mà nft không hiển thị

`nft list ruleset` không thấy DROP nhưng `iptables-legacy -S` có FORWARD DROP. Nên làm gì?

**Đáp án:** Xác nhận packet thật đi FORWARD qua legacy hook/chain, rule match tuple và counter/log tăng, rồi đánh giá owner/coexistence; không sửa native nft để bypass mà chưa biết thứ tự hooks.

### Bài tập 10 — IPv6 bị lỗi riêng

HTTPS IPv4 thành công; IPv6 SYN timeout. Có thể dùng `iptables -S` IPv4 để kết luận firewall mở IPv6 không?

**Đáp án:** Không. Kiểm tra `ip6tables`, nft `ip6/inet` rules, IPv6 route/RA/NDP, SG/firewall và listener. Một rule IPv4 không tự mở IPv6.

### Bài tập 11 — Source IP sau SNAT

Client có IP `10.10.1.15` nhưng firewall outside capture thấy `198.51.100.25`. Tại sao filter outside dùng source 10.10.1.15 có thể rỗng?

**Đáp án:** SNAT đổi IP/port tại ranh giới NAT. Cần original/translated tuples từ conntrack, dùng BPF filter phù hợp từng phía và ghi timestamp.

### Bài tập 12 — Có NetworkPolicy nhưng không có iptables rule

Cluster có Kubernetes NetworkPolicy deny; `iptables -S` trên node không thấy corresponding rule. Có thể bác bỏ NetworkPolicy không?

**Đáp án:** Không. CNI có thể dùng eBPF/tc/XDP hoặc cơ chế riêng. Xem CNI observability/policy implementation, Pod namespace/selector và packet path thực.

### Bài tập 13 — Zero logs nhưng timeout

Client TCP timeout; firewall không có DENY logs. Có thể khẳng định firewall allow không?

**Đáp án:** Không. Logging có thể tắt, sample hoặc default drop không log; packet có thể bị chặn trước thiết bị. So captures hai phía, counters/trace khi có, route và owner.

### Bài tập 14 — Return path sai firewall

FW-A allow SYN tới server; server gửi SYN-ACK qua FW-B. FW-B ghi INVALID/drop. Bạn nên nghi gì?

**Đáp án:** Stateful session/NAT ownership và asymmetric return routing. Xác minh flow tuples, route server→translated source, conntrack state của FW-A/B và capture hai chiều; không mở inbound port toàn bộ ở FW-A.

### Bài tập 15 — nft service inactive nhưng rules hiện diện

`systemctl is-active nftables` trả inactive; `nft -a list ruleset` vẫn có rules. Điều này có thể xảy ra không?

**Đáp án:** Có. Ruleset kernel có thể được nạp bởi công cụ/daemon khác hoặc vẫn tồn tại sau khi service dừng theo ngữ cảnh. Không suy service status là trạng thái duy nhất của filtering.

### Bài tập 16 — Phân biệt lỗi firewall với TLS

Client đã hoàn tất TCP, gửi ClientHello, sau đó báo certificate hostname mismatch. Có nên chỉnh iptables rule để fix lỗi này không?

**Đáp án:** Không. TCP path đã hoạt động đủ tới TLS endpoint; lỗi ở xác minh hostname/SNI/certificate chain hoặc endpoint selection. Điều tra TLS/client/proxy trước, không mở thêm firewall.

### Bài tập 17 — Route không tồn tại

Server không có route về translated source IP. `nft forward` có accept rule nhưng client timeout. Có thể coi nft rule là nguyên nhân không?

**Đáp án:** Chưa. Reply không về được do routing là giả thuyết mạnh hơn nếu server gửi SYN-ACK và route không hợp lệ. Đọc route/neighbor hai phía và PCAP, không suy ACCEPT đảm bảo reply.

### Bài tập 18 — Sửa trực tiếp rule của firewalld

Trong production, bạn thêm `nft accept` để chữa flow nhưng firewalld reload xóa rule. Cần điều chỉnh quy trình gì?

**Đáp án:** Xác định firewalld là policy owner, thay desired runtime/permanent configuration qua quy trình được duyệt, kiểm tra zone/policy/priority và rollout/rollback. Không duy trì các patch trực tiếp ngoài quản trị cấu hình làm drift.

---

**Kết luận:** Để **đối chiếu nftables hoặc iptables với hệ thống thực đang quản lý firewall**, hãy đi theo chuỗi **affected flow → host/Pod namespace → actual route và hook → frontend/backend iptables/nft → policy manager/desired state → effective rules theo family/priority/chain → NAT/conntrack → eBPF/cloud/ngoại vi → packet capture và log hai chiều → kết luận có thể bác bỏ**. Một bảng `iptables -L` trống, một rule `ACCEPT` hay một service status không chứng minh kết nối end-to-end thông suốt. Sửa đúng owner, đúng lớp và đúng nguyên nhân mới là troubleshooting an toàn; **không thay cấu hình theo phỏng đoán**.

