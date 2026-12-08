# Kiểm tra địa chỉ link-local, địa chỉ toàn cục và phạm vi giao diện

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **địa chỉ IPv6 link-local**, **địa chỉ unicast có phạm vi toàn cục (GUA)** và **Unique Local Address (ULA)** theo tiền tố, ý nghĩa phạm vi và khả năng định tuyến.
- Giải thích tại sao `fe80::/10` cần ngữ cảnh **interface/zone**, vì sao `fe80::1%eth0` và `fe80::1%wlan0` là hai đích có thể khác nhau và ký hiệu `%...` không được truyền như một phần của địa chỉ IPv6 trên dây.
- Đọc IPv6 address, prefix length, trạng thái `tentative`, `preferred`, `deprecated`, `dadfailed` và thời hạn địa chỉ để biết địa chỉ nào có thể dùng làm nguồn.
- Hiểu vai trò **Router Advertisement (RA)**, **Neighbor Discovery (ND)**, **SLAAC**, **DHCPv6** và tại sao default route IPv6 có next-hop là **địa chỉ link-local của router**.
- Kiểm tra đúng source IP, interface, route, neighbor state và kết quả ứng dụng khi một máy dual-stack có cả A và AAAA.
- Sử dụng `ip -6`, `ping -6`, `tcpdump`, `curl -6`, PowerShell và nhật ký của proxy/firewall để khoanh vùng nguyên nhân thay vì thay đổi cấu hình theo phỏng đoán.

Bài nằm trong chương **IPv6 và dual-stack** thuộc mô-đun **NETWORK_TROUBLESHOOTING**. Mô-đun rèn quy trình xác định triệu chứng, phạm vi ảnh hưởng rồi kiểm tra DNS, IP, routing, TCP, TLS và HTTP dựa trên phép đo, gói tin và log. Trong IPv6, xác định **đúng địa chỉ và đúng phạm vi interface** là bước quan trọng trước khi kết luận “IPv6 hỏng”, “DNS AAAA sai” hay “firewall chặn”.

> Các tên `api.example.test`, `client-vpn-07`, `server-v6` và địa chỉ trong `2001:db8::/32` dùng **để minh họa**, không phải tài nguyên Internet công khai. Chỉ thực hiện phép thử tới nguồn/đích mà bạn có quyền truy cập.

## 1. Phân biệt ba loại địa chỉ hay gặp

### 1.1. Bảng so sánh trọng tâm

| Loại | Tiền tố/ ví dụ | Phạm vi sử dụng | Điểm cần nhớ khi chẩn đoán |
| --- | --- | --- | --- |
| **Link-local unicast** | `fe80::/10`, ví dụ `fe80::a1b2:3c4d:5e6f:7a8b` | **Chỉ có ý nghĩa trên một liên kết**; router IPv6 bình thường không forward packet có source hoặc destination link-local sang liên kết khác | Khi host có nhiều interface, phải chỉ rõ zone/interface; không dùng để truy cập server từ một subnet khác qua router. |
| **Global Unicast Address (GUA)** | Nhiều địa chỉ public IPv6 thuộc `2000::/3`; ví dụ tài liệu `2001:db8:10::17` | Có **global scope** về mặt loại địa chỉ; khả năng đi qua Internet còn phụ thuộc allocation/route/firewall/policy | Có GUA trên NIC không đảm bảo có default route, đường đi về hoặc policy cho phép; `2001:db8::/32` dành cho tài liệu nên không định tuyến Internet. |
| **Unique Local Address (ULA)** | `fc00::/7`, thường gặp địa chỉ `fdxx:...`; ví dụ `fd42:100:20::17` | Dùng trong mạng nội bộ/giữa các site được định tuyến có chủ đích; không dùng như public GUA trên Internet | ULA **không phải** link-local; có thể đi qua router nội bộ nếu có route/policy. |
| **Loopback** | `::1/128` | Chỉ host hiện tại | Thành công tới `::1` không chứng minh interface Ethernet/VPN hoạt động. |
| **Unspecified** | `::/128` | Biểu thị chưa xác định địa chỉ, không là đích unicast thông thường | Có thể xuất hiện làm source trong một số bản tin cấu hình/ND như DAD; không cấu hình làm địa chỉ đích dịch vụ. |
| **Multicast** | `ff00::/8`, ví dụ `ff02::1` | Tùy trường scope multicast; `ff02` là link-local multicast | Dùng trong Neighbor Discovery/Router Discovery; không nhầm với unicast global. |

Hai kiểu hiểu “global” phải tách rõ:

1. **Scope của địa chỉ**: một GUA có tính chất global unicast về mặt địa chỉ; trên Linux, nhãn `scope global` còn thường xuất hiện với **ULA** vì nó không phải link-local.
2. **Khả năng kết nối thực**: phải có route, neighbor resolution, policy, listener và đường phản hồi. Một địa chỉ nhìn giống GUA không chứng minh có internet connectivity.

### 1.2. `fe80::/10` và `fe80::/64` không mâu thuẫn

Khối dành cho link-local unicast là **`fe80::/10`**. Trong cấu trúc địa chỉ link-local thông dụng, giao diện thường có tiền tố **`fe80::/64`** và phần định danh interface 64 bit. Đừng gộp khái niệm “dải link-local được dành riêng” và “prefix length hiển thị trên một interface” thành một giá trị luôn phải giống nhau.

Trên hệ điều hành, có thể thấy:

```text
inet6 fe80::a1b2:3c4d:5e6f:7a8b/64 scope link
```

Dòng này chỉ ra một **địa chỉ link-local trên interface cụ thể**. Nếu gặp một `fe80::...` trên interface khác, không suy rằng hai địa chỉ đang ở cùng broadcast domain/VLAN. IPv6 link-local chỉ có ý nghĩa trong phạm vi link mà interface tham gia.

### 1.3. ULA không phải địa chỉ “chỉ dùng trong cùng VLAN”

Ví dụ một mạng nội bộ có các prefix:

```text
Site A: fd42:100:10::/64
Site B: fd42:100:20::/64

Router/VPN có route giữa hai site:
  fd42:100:10::17 --> fd42:100:20::30  có thể kết nối nếu policy cho phép
```

Một ULA có thể được router forward giữa các segment nội bộ. Ngược lại, link-local `fe80::abcd` ở Site A **không thể được router IPv6 thông thường forward qua Site B**. Nếu một ứng dụng cố kết nối từ Site A tới link-local của server ở Site B, đó là sai loại địa chỉ/đường đi, không phải chỉ là thiếu rule TCP/443.

## 2. Phạm vi giao diện (scope zone) là gì?

### 2.1. Một host có nhiều liên kết độc lập

Giả sử laptop có hai interface:

```text
                          Laptop
                 +-------------------+
                 | eth0        wlan0 |
                 +---+-----------+---+
                     |           |
                 VLAN 10       Wi-Fi/LAN 20
                     |           |
          Router A: fe80::1   Router B: fe80::1
```

Hai router trên **được phép cùng dùng `fe80::1`**, vì chúng thuộc hai liên kết khác nhau. Nếu laptop chạy:

```bash
ping -6 fe80::1
```

nhiều môi trường sẽ yêu cầu **chỉ rõ interface** hoặc báo không xác định scope. Chỉ có 128 bit địa chỉ `fe80::1` chưa đủ xác định router A hay B.

Một địa chỉ link-local scoped cần thêm **zone identifier** ở phía host, ví dụ:

```text
fe80::1%eth0     -> link-local router trên eth0
fe80::1%wlan0    -> link-local router trên wlan0
fe80::1%12       -> scope/zone theo index cục bộ của OS, ví dụ Windows
```

Phần `%eth0`, `%wlan0` hoặc `%12` là **ngữ cảnh lựa chọn interface/zone của máy gửi**, không phải phần 128 bit địa chỉ IPv6 truyền trên packet. Số index là **cục bộ cho một host** và có thể thay đổi khi adapter được thêm/xóa; **không mang index của server sang client khác**.

### 2.2. Zone ID, interface name và interface index

| Hình thức | Thường gặp | Ghi chú |
| --- | --- | --- |
| `fe80::abcd%eth0` | Linux và nhiều công cụ hỗ trợ tên interface | Tên phải là tên thật của interface trên máy chạy lệnh. |
| `fe80::abcd%ens160` | Linux VM dùng tên NIC dạng predictable | `eth0` trong bài chỉ là ví dụ, không được mặc định hệ thực có interface này. |
| `fe80::abcd%12` | Windows và công cụ dùng interface/zone index | Index cần lấy ở máy local; có thể khác nhau giữa các máy. |
| Đối số `-I <interface>` hoặc `-S <source>` | Công cụ ping/socket trên một số OS | Cú pháp và hành vi khác theo phiên bản; kiểm tra tài liệu công cụ. |

Đối với địa chỉ có phạm vi global, thông thường không phải thêm `%interface` vào IPv6 literal; **route selection** tự chọn interface phù hợp. Nhưng khi chẩn đoán đa NIC, vẫn cần ghi **interface và source address đã được chọn** để hiểu flow, kể cả với đích global.

### 2.3. Link-local trong URL và cấu hình ứng dụng

IPv6 literal trong URL cần ngoặc vuông, ví dụ:

```text
https://[2001:db8:20::30]:8443/health
```

Nếu ứng dụng bắt buộc dùng **link-local literal trong URI**, ký hiệu zone trong URL có các quy tắc encoding riêng (chẳng hạn mã hóa dấu `%` thành `%25` theo cú pháp URI hỗ trợ zone identifier). Tuy nhiên **browser, HTTP client và proxy không hỗ trợ thống nhất** URI kiểu link-local scoped. Không coi việc copy `fe80::abcd%eth0` nguyên vào URL là chắc chắn hợp lệ; nhiều thư viện không chấp nhận nó hoặc cần API socket riêng.

**Vận hành khuyến nghị:** dịch vụ HTTPS/RPC ở nhiều subnet nên có FQDN, địa chỉ GUA hoặc ULA và routing/phân quyền rõ. Link-local phù hợp để kiểm tra thiết bị cùng link, next-hop và Neighbor Discovery, không dùng làm địa chỉ phân phối dịch vụ qua mạng định tuyến.

## 3. Địa chỉ IPv6 được gán cho interface như thế nào?

### 3.1. Các nguồn cấu hình thường gặp

Một interface có thể đồng thời mang **nhiều địa chỉ IPv6**:

```text
ens160
  fe80::a1b2:.../64            link-local
  2001:db8:10:20::17/64        global-scope address
  2001:db8:10:20:xxxx:.../64   temporary/privacy address
  fd42:100:20::17/64           unique-local address
```

Nguồn hình thành:

- **Link-local tự tạo** khi IPv6 bật và interface thích hợp hoạt động, hoặc được cấu hình thủ công; có thể chịu quy trình Duplicate Address Detection (DAD).
- **SLAAC** dựa trên IPv6 Router Advertisements và Prefix Information Option với cờ thích hợp, kết hợp cơ chế tạo interface identifier ổn định/riêng tư của OS.
- **DHCPv6 stateful** có thể cấp địa chỉ và thông tin khác khi triển khai yêu cầu. DHCPv6 không phải nguồn phổ biến để thiết lập **default gateway**; default router thông thường được học từ RA.
- **Cấu hình static** qua host/network manager/cloud init/VM platform.
- **Temporary/privacy addresses** nhằm giảm khả năng liên hệ các kết nối với một interface identifier cố định; vòng đời và lựa chọn nguồn tùy hệ điều hành, chính sách.

RA có thể thông báo prefix, default-router lifetime, link MTU và DNS thông qua tùy chọn/triển khai phù hợp; DHCPv6 và RA không phải hai cơ chế hoàn toàn loại trừ nhau. Đừng suy rằng `Managed flag` hoặc `OtherConfig flag` trong RA **một mình** bảo đảm DHCPv6 server thực đang cấp địa chỉ trên đường đó.

### 3.2. Trạng thái địa chỉ quan trọng khi lỗi ngắt quãng

| Trạng thái/thuộc tính | Ý nghĩa chẩn đoán | Cần kiểm tra |
| --- | --- | --- |
| `tentative` | Địa chỉ đang qua quá trình DAD, chưa sẵn sàng dùng bình thường như địa chỉ nguồn. | Thời gian DAD, ND traffic, trạng thái sau khi interface lên. |
| `dadfailed` | DAD không thành công; có dấu hiệu trùng/va chạm địa chỉ hoặc hành vi ND bất thường. | Link/VLAN, neighbor cache, cấu hình duplicate, RA, hypervisor/bridge. |
| `preferred` | Địa chỉ hợp lệ và được ưu tiên cho **kết nối mới** theo source selection policy. | Khả năng route và firewall vẫn cần kiểm tra. |
| `deprecated` | Địa chỉ chưa hẳn mất hiệu lực nhưng không còn được ưu tiên chọn cho kết nối mới. | `preferred_lft`, chuyển prefix/renumbering, app bind source cũ. |
| `valid_lft` | Thời gian còn được xem là địa chỉ hợp lệ theo cơ chế quản lý địa chỉ. | Giá trị gần hết hạn, RA/DHCPv6 renewal hoặc cấu hình static. |
| `preferred_lft` | Thời gian còn được ưu tiên làm source cho kết nối mới. | Không đồng nhất với `valid_lft`. |
| `temporary` / privacy | Địa chỉ được tạo cho tính riêng tư của nguồn. | Source có thể thay theo thời gian, ảnh hưởng allowlist theo IP cụ thể. |
| `mngtmpaddr` hoặc nhãn của OS | Gợi ý chính sách tạo temporary address. | Không phải mọi môi trường hiển thị cùng flag. |

Một địa chỉ **vẫn có trên interface** nhưng `deprecated` có thể không được chọn cho TCP connection mới; song ứng dụng đã bind source hoặc socket hiện có có thể vẫn dùng nó khi hợp lệ. Không lấy số lượng dòng `inet6` làm bằng chứng rằng mọi địa chỉ đều dùng tốt.

### 3.3. Prefix length và host route

Một GUA thường xuất hiện dạng `2001:db8:10:20::17/64` trên LAN có SLAAC, nhưng không phải tất cả interface IPv6 đều phải /64. Có thể gặp `/128` cho loopback/service address, point-to-point theo mô hình riêng, prefix được route tới host/tunnel hoặc cấu hình đặc biệt.

Không biến quy tắc “SLAAC thường sử dụng /64” thành kết luận “mọi IPv6 /128 đều sai”. Cần xem **address, on-link prefix information, route, gateway và loại interface** đúng thiết kế.

## 4. Default route IPv6 đi qua địa chỉ link-local là bình thường

### 4.1. Ví dụ bảng định tuyến hợp lệ

Trên máy Linux có GUA `2001:db8:10:20::17/64`, bảng route có thể thể hiện:

```text
2001:db8:10:20::/64 dev ens160 proto ra metric 100
fe80::/64 dev ens160 proto kernel metric 256
default via fe80::1 dev ens160 proto ra metric 100
```

Ý nghĩa:

- GUA được dùng làm **source** của một kết nối tới server global khi được source selection chọn.
- Router ở cùng link được xác định qua **link-local `fe80::1`**.
- Gói IPv6 gửi tới server toàn cục vẫn giữ **destination = IPv6 của server**, không đổi thành `fe80::1` ở IP header.
- Router dùng Neighbor Discovery để tìm link-layer address tương ứng với `fe80::1` trên `ens160`, rồi forward gói tới hop tiếp theo.
- `dev ens160` giải quyết phạm vi của next-hop link-local. Không cần next-hop là GUA để route tới mạng ngoài.

**Không sửa default gateway `fe80::...` thành địa chỉ toàn cục chỉ vì nhìn “địa chỉ nội bộ”.** Đây là thiết kế thông dụng của IPv6 Router Discovery.

### 4.2. Router Advertisement và default router

RA thường được phát bởi router có **source IPv6 link-local**, gửi tới all-nodes link-local multicast `ff02::1` hoặc unicast tùy tình huống. Host xử lý RA để học default router và các thông tin on-link/prefix theo chính sách. Router Solicitation (RS) có thể gửi tới `ff02::2`.

Với Neighbor Discovery, các loại ICMPv6 hữu ích:

| ICMPv6 type | Tên | Dùng để quan sát |
| ---: | --- | --- |
| 133 | Router Solicitation (RS) | Host tìm router trên link. |
| 134 | Router Advertisement (RA) | Router thông báo default-router/prefix và thông tin liên quan. |
| 135 | Neighbor Solicitation (NS) | Tìm MAC/kiểm tra neighbor, thực hiện DAD và các tình huống ND khác. |
| 136 | Neighbor Advertisement (NA) | Phản hồi hoặc cập nhật thông tin neighbor. |
| 2 | Packet Too Big | Phản hồi về giới hạn Path MTU IPv6, quan trọng khi dữ liệu lớn thất bại. |

ND/RA/RS hợp lệ có các điều kiện bảo vệ như **IPv6 Hop Limit 255** ở bên nhận trong ngữ cảnh ND, nhằm hạn chế packet giả mạo từ ngoài link. Ghi lại loại ICMPv6, IP nguồn/đích và interface; không phân loại mọi ICMPv6 là “ping” và chặn toàn bộ ICMPv6 trong firewall.

### 4.3. Neighbor Discovery khác ARP của IPv4

IPv6 dùng **Neighbor Discovery** (ICMPv6), không dùng ARP để tìm địa chỉ MAC IPv6:

```text
Host: GUA 2001:db8:10:20::17
      default via fe80::1 dev ens160
        |
        | NS gửi tới solicited-node multicast tương ứng
        v
Router cùng link: fe80::1
        |
        | NA / neighbor cache
        v
Host biết link-layer address của next hop
```

Neighbor cache có thể ở trạng thái `REACHABLE`, `STALE`, `DELAY`, `PROBE`, `FAILED`, `INCOMPLETE` tùy hệ. **`STALE` không tự là lỗi**; nó chỉ cho biết chưa có xác nhận reachability mới. `FAILED` hoặc `INCOMPLETE` kéo dài khi host đang cần gửi packet gợi ý cần xem NS/NA, interface, VLAN/bridge và policy ICMPv6.

Nếu có hai NIC cùng học router `fe80::1`, neighbor entries phải được phân biệt theo **interface**. Một MAC/neighbor của `eth0` không được lấy làm kết luận cho `wlan0`.

## 5. Chọn địa chỉ nguồn IPv6 khi máy có nhiều địa chỉ

### 5.1. Source address selection không phải “chọn dòng đầu tiên”

Máy dual-stack hoặc IPv6 nhiều prefix có thể có:

```text
Interface ens160:
  fe80::a1b2:.../64
  fd42:100:20::17/64
  2001:db8:10:20::17/64
  2001:db8:10:20:92a1:....../64 (temporary)
```

Khi kết nối đến `2001:db8:40::20`, hệ điều hành lựa chọn source address theo **address selection policy** (các quy tắc tiêu chuẩn như RFC 6724 và điều chỉnh theo triển khai/OS), route, phạm vi, trạng thái ưu tiên/đã hết hạn, label, prefix và tùy chọn binding của ứng dụng. Không mặc định source là địa chỉ GUA ngắn nhất hay dòng đầu trong `ip addr`.

Một kết nối đến **link-local** thường dùng source **link-local trên đúng interface**. Dùng source link-local cho đích ngoài link/routed là sai phạm vi. Kết nối đến ULA nội bộ có thể lựa chọn ULA nếu chính sách/route phù hợp; các quy tắc source selection cụ thể cần được kiểm tra trên host thật.

### 5.2. Các tình huống gây lỗi thực tế

- **Allowlist IPv6 cứng:** ứng dụng chọn temporary IPv6 address mới, firewall/service chỉ allow địa chỉ cũ và bắt đầu deny.
- **Renumbering:** prefix cũ còn `valid` nhưng `deprecated`, kết nối mới chọn prefix khác; return route/firewall chưa cập nhật.
- **Nhiều interface/VPN:** source GUA được chọn trên interface không mong đợi do route/metric/policy.
- **Ứng dụng bind source cụ thể:** `ip route get` không đưa ra source giống ứng dụng vì socket dùng `bind()`, chính sách route theo mark, namespace hoặc proxy.
- **DAD failure:** một địa chỉ hiển thị nhưng `dadfailed` nên không thể dùng bình thường.

Để phân biệt, cần ghi **source IP thực** trong socket/packet capture, **không chỉ IP được cấu hình**.

## 6. Quy trình kiểm tra trên Linux

Các lệnh dưới đây dành cho môi trường được phép quản trị; chỉ là lệnh **quan sát**. Chạy trên đúng host/namespace của tiến trình gặp lỗi. Một phép thử từ laptop quản trị không thay thế hành vi của pod/service bị ảnh hưởng.

### Bước 1 — Ghi đồng hồ, interface và địa chỉ

```bash
date --iso-8601=seconds
ip -br link
ip -6 addr show
ip -6 addr show dev ens160
```

Ví dụ đầu ra giả định:

```text
2: ens160: <BROADCAST,MULTICAST,UP,LOWER_UP> mtu 1500
    inet6 2001:db8:10:20::17/64 scope global dynamic
       valid_lft 7120sec preferred_lft 3520sec
    inet6 fd42:100:20::17/64 scope global
       valid_lft forever preferred_lft forever
    inet6 fe80::a1b2:3c4d:5e6f:7a8b/64 scope link
       valid_lft forever preferred_lft forever
```

Đây là **mẫu nội dung**, nhãn/flags có thể khác tùy kernel và công cụ. Đọc:

- Interface `ens160` và trạng thái `UP`/`LOWER_UP`.
- IPv6 link-local `scope link` gắn với interface này.
- GUA và ULA đều có thể hiển thị `scope global` trong Linux, dù ULA không phải địa chỉ public Internet.
- `valid_lft`/`preferred_lft` có thể thay đổi theo RA/DHCPv6 hoặc chính sách.
- Các flags `temporary`, `deprecated`, `tentative` hoặc `dadfailed` nếu xuất hiện cần được ghi lại.

Nếu muốn đọc riêng link-local, công cụ `ip` thường hỗ trợ lọc scope:

```bash
ip -6 addr show scope link
```

Không dùng `ip -6 addr show scope global` rồi tuyên bố mọi địa chỉ trong kết quả đều có kết nối Internet.

### Bước 2 — Kiểm tra route và next-hop link-local

```bash
ip -6 route show
ip -6 route show default
ip -6 route get 2001:db8:40::20
ip -6 rule show
```

Ví dụ:

```text
2001:db8:40::20 via fe80::1 dev ens160 src 2001:db8:10:20::17 metric 100
```

Diễn giải: hệ thống dự kiến gửi tới `2001:db8:40::20` từ source `2001:db8:10:20::17`, qua next-hop `fe80::1` trên `ens160`. Đây là một route hợp lý, **không phải dấu hiệu rằng IP source sẽ thành `fe80::1`**.

Kết quả `route get` phản ánh lookup trong ngữ cảnh gọi lệnh, không chứng minh ứng dụng ở namespace, VRF hoặc source binding khác sử dụng đúng route ấy. Khi cần, so với socket và PCAP thực.

Nếu host không có default route IPv6, nó vẫn có thể:

- Truy cập IPv6 **trên link** bằng link-local.
- Truy cập prefix **on-link** hoặc route cụ thể.
- Không truy cập một GUA bên ngoài nếu không có route phù hợp.

**Ping link-local thành công không chứng minh có IPv6 default route ra ngoài.**

### Bước 3 — Ping link-local với zone/interface chính xác

Nếu router cùng link có `fe80::1` trên `ens160`:

```bash
ping -6 -c 3 -W 2 'fe80::1%ens160'
```

Trên nhiều Linux `iputils ping`, cũng có thể chỉ định interface bằng tùy chọn tương ứng:

```bash
ping -6 -I ens160 -c 3 -W 2 fe80::1
```

Tính hỗ trợ zone syntax và `-I` có thể phụ thuộc phiên bản/tool. **Chỉ chạy nếu biết router cùng link thực sự dùng địa chỉ này**. Một kết quả ping success nói rằng ICMPv6 Echo Request/Reply hoạt động trong scope đó ở thời điểm thử; không chứng minh TCP/443, HTTP hoặc router forwarding thành công.

Nếu ping timeout:

1. Kiểm tra interface thực, link state và VLAN/bridge.
2. Xem `ip -6 neigh` và capture NS/NA.
3. Xem policy ICMPv6 Echo trên router/host.
4. Xác minh router có dùng **đúng `fe80::1` tại interface ấy** không.
5. Không kết luận “IPv6 không hoạt động” chỉ từ Echo Reply bị chặn.

### Bước 4 — Xem neighbor cache theo interface

```bash
ip -6 neigh show
ip -6 neigh show dev ens160
```

Ví dụ:

```text
fe80::1 dev ens160 lladdr 02:00:5e:10:20:01 router REACHABLE
fe80::abcd dev ens160 INCOMPLETE
```

Cần biết đích là router hay host; `REACHABLE` cho thấy neighbor đã được xác nhận gần đây, còn `INCOMPLETE` cho thấy chưa phân giải được link-layer address tại thời điểm đo. Không suy rằng `STALE` là lỗi hoặc `REACHABLE` đảm bảo path ra Internet. Khi neighbor thất bại, so NS/NA và packet ingress/egress trên **đúng interface**.

### Bước 5 — Thử đích global và xác định source thực

```bash
ping -6 -c 3 -W 2 2001:db8:40::20
```

Ví dụ này chỉ là địa chỉ tài liệu; trong lab dùng địa chỉ reachable thật. Phải ghi:

- Destination thật và route/source được lookup.
- ICMP Echo thành công/thất bại cùng **giới hạn của phương pháp ping**.
- Nếu ping thất bại nhưng TCP/TLS được thì có thể do Echo bị lọc; không coi ping là điều kiện cần của HTTPS.

Để kiểm tra TCP/TLS/HTTP IPv6 trên một FQDN có AAAA (đã được phép), dùng:

```bash
curl -6 --connect-timeout 4 --max-time 12 -sS \
  -o /dev/null \
  -w 'remote=%{remote_ip} local=%{local_ip} http=%{http_code} connect_s=%{time_connect} total_s=%{time_total}\n' \
  https://api.example.test/health
echo "curl_exit=$?"
```

`curl -6` buộc sử dụng IPv6 cho kết nối đích trong đường thử phù hợp, nhưng nếu môi trường dùng proxy, địa chỉ kết nối và quá trình DNS có thể khác origin. Cần ghi cấu hình proxy, `remote_ip`, `local_ip`, HTTP code và exit code. Nếu `http=000` thì **chưa có HTTP response**; không được gọi đó là HTTP 000 do server trả.

Khi cần ghim **đúng một IPv6** trong phép thử HTTPS trực tiếp, vẫn giữ hostname cho SNI và xác thực chứng thư:

```bash
curl -6 --noproxy '*' \
  --resolve 'api.example.test:443:[2001:db8:40::20]' \
  --connect-timeout 4 --max-time 12 \
  -sS -o /dev/null \
  https://api.example.test/health
```

Lệnh với `--resolve` **bỏ qua việc chọn AAAA thông thường** cho lần thử này; thành công không chứng minh DNS AAAA đúng. `--noproxy '*'` cố ý tạo một phép thử đi **trực tiếp**, khác đường ứng dụng dùng proxy nếu có. Không dùng `-k` để vô hiệu hóa TLS certificate verification.

### Bước 6 — Xem socket IPv6 và địa chỉ bind

```bash
ss -6 -lntp
ss -6 -ntp
```

Kiểm tra service nghe trên:

- `[::]:443`: IPv6 wildcard trong network namespace tương ứng, nhưng vẫn chịu firewall/route/policy.
- `[2001:db8:10:20::17]:443`: bind một GUA cụ thể.
- `[fd42:100:20::17]:443`: bind một ULA cụ thể.
- `[::1]:443`: chỉ IPv6 loopback.

Việc `[::]:443` có nhận IPv4-mapped connections hay không còn tùy `IPV6_V6ONLY` và cấu hình OS/socket; **không dùng `ss -6` để khẳng định IPv4 cũng được phục vụ**.

Nếu service chỉ nghe trên `::1`, các máy khác không thể kết nối trực tiếp qua NIC bằng GUA/ULA đó dù firewall cho phép. Nếu service bind vào GUA cũ đã bị renumber, một địa chỉ mới xuất hiện trên NIC không tự làm ứng dụng chuyển bind.

## 7. Quy trình kiểm tra trên Windows

### 7.1. Đọc địa chỉ, trạng thái và interface index

PowerShell ở chế độ xem:

```powershell
Get-Date -Format o

Get-NetAdapter |
  Select-Object Name, ifIndex, Status, LinkSpeed

Get-NetIPAddress -AddressFamily IPv6 |
  Select-Object InterfaceAlias, InterfaceIndex, IPAddress, PrefixLength,
                AddressState, PrefixOrigin, SuffixOrigin,
                PreferredLifetime, ValidLifetime

Get-NetIPInterface -AddressFamily IPv6 |
  Select-Object InterfaceAlias, InterfaceIndex, ConnectionState, NlMtuBytes
```

Lấy **InterfaceIndex** của adapter có liên quan. Không suy rằng zone number `%12` trên máy A cũng có nghĩa như thế trên máy B.

Những thuộc tính `AddressState`, `PrefixOrigin`, `SuffixOrigin`, lifetime giúp phân biệt static/SLAAC/DHCPv6, DAD và địa chỉ đang được ưu tiên; tên/giá trị thực phụ thuộc phiên bản Windows.

### 7.2. Đọc route, router và neighbor

```powershell
Get-NetRoute -AddressFamily IPv6 |
  Sort-Object InterfaceIndex, DestinationPrefix |
  Select-Object DestinationPrefix, NextHop, InterfaceIndex, RouteMetric

Get-NetNeighbor -AddressFamily IPv6 |
  Select-Object InterfaceIndex, IPAddress, LinkLayerAddress, State
```

Một default route `::/0` có `NextHop fe80::...` và `InterfaceIndex` cụ thể là tình huống **bình thường**. Khi nhiều default routes hoặc adapter VPN, hãy đối chiếu metric và lựa chọn tuyến cho **destination thực**, không kết luận từ dòng route đầu tiên.

Tùy Windows version, công cụ `Find-NetRoute` cho phép xem route/source được chọn với đích thực, chẳng hạn:

```powershell
Find-NetRoute -RemoteIPAddress 2001:db8:40::20
```

Ví dụ là địa chỉ tài liệu. Trên môi trường có VPN, container, proxy hoặc process bind source, route test từ PowerShell vẫn có thể khác luồng ứng dụng thực; cần xác minh socket/packet.

### 7.3. Ping link-local với scope ID

Giả sử router trên interface có index 12 dùng `fe80::1`:

```powershell
ping -6 fe80::1%12
```

Trên Windows, `%12` là zone/interface index trong ngữ cảnh lệnh. Nếu ping lỗi, kiểm tra `InterfaceIndex` và router trên link; không thử ngẫu nhiên các zone cho tới khi may mắn thấy reply.

Với TCP/443 tới IPv6 toàn cục:

```powershell
Test-NetConnection -ComputerName 2001:db8:40::20 -Port 443 -InformationLevel Detailed
```

`TcpTestSucceeded: True` chỉ xác nhận **TCP connect** tới IP/port trong phép thử, không chứng minh TLS certificate, SNI hoặc HTTP route đúng. `False` không phân biệt chắc chắn timeout, refused và những loại lỗi khác; cần logs/capture cho flow thực.

Nếu có `curl.exe`:

```powershell
curl.exe -6 --connect-timeout 4 --max-time 12 -v https://api.example.test/health
```

`-v` có thể ghi header/cookie/token nhạy cảm khi dùng authentication; phải lọc trước khi đưa vào ticket. `curl.exe` backend TLS và proxy behavior phụ thuộc build/Windows version.

## 8. Neighbor Discovery và Router Advertisement: kiểm tra ở đúng link

### 8.1. Nhận diện điểm kiểm tra

Khi host có GUA nhưng không ra ngoài IPv6, hãy kiểm tra theo thứ tự:

```text
[1] Interface UP, link-state và đúng VLAN/SSID/VPN
         |
         v
[2] Có link-local usable trên interface?
         |
         v
[3] Có RA/default route/prefix dự kiến?
         |
         v
[4] Có neighbor entry cho next-hop link-local?
         |
         v
[5] Có NS/NA thành công và frame tới gateway?
         |
         v
[6] Router có route/policy đi tiếp và đường về?
         |
         v
[7] TCP/TLS/HTTP đến service thực có thành công?
```

Nếu bước [2] thất bại, chưa vội suy từ DNS AAAA. Nếu [2]–[5] đều đúng nhưng [6] không có return route, gói vẫn có thể timeout. Nếu [7] trả HTTP `403`, link-local/RA/ND đã không còn là nghi vấn đầu tiên cho chặng TCP đã hoàn tất; cần chuyển sang lớp ứng dụng.

### 8.2. Capture ICMPv6 với giới hạn

Trên Linux từ interface được phép:

```bash
date --iso-8601=seconds
sudo tcpdump -i ens160 -nn -tttt -vv -c 80 'icmp6'
```

Những gói quan trọng:

```text
Host -> ff02::2          Router Solicitation (RS)
Router fe80::1 -> ff02::1  Router Advertisement (RA)
Host -> solicited-node multicast  Neighbor Solicitation (NS)
Router/Host -> peer      Neighbor Advertisement (NA)
Router -> sender         Packet Too Big (nếu có sự cố PMTU)
```

Chỉ có một số bản tin là dạng multicast như mô hình; RA/NA cũng có thể là unicast tùy ngữ cảnh. Trong DAD, NS có thể dùng source `::`. Không coi `::` là IP nguồn của ứng dụng đang mở TCP tới server.

**Cảnh báo:** Capture ICMPv6 có thể chứa địa chỉ MAC, prefix nội bộ và thông tin định tuyến; lưu với quyền thích hợp, giới hạn thời gian và filter. Không tự tắt RA Guard hoặc ND inspection trong mạng doanh nghiệp chỉ để thử nếu chưa xác nhận chính sách và chủ sở hữu.

### 8.3. RA bị mất và DHCPv6 không thể tự thay thế gateway

Một máy có thể được cấp GUA từ DHCPv6 hoặc cấu hình tĩnh, nhưng **không có default route IPv6** nếu RA/router configuration thiếu hoặc bị chặn. Khi ấy:

- `ip -6 addr` vẫn có GUA.
- Ping link-local tới một peer cùng link có thể thành công.
- Đích GUA ở ngoài prefix on-link bị báo `Network is unreachable` hoặc không có route, tùy OS/tool.
- Đổi DNS server hoặc cài lại TLS certificate không sửa được default route bị thiếu.

Phải kiểm tra RS/RA, router lifetime, default-router state, link/VLAN, RA Guard/ACL và network manager policy, rồi khôi phục theo thiết kế được phê duyệt. Không tự bật `accept_ra`, forwarding hoặc thêm default route trên production nếu chưa hiểu vai trò host/router của interface.

### 8.4. DAD và lỗi địa chỉ trùng

Nếu thấy `tentative` kéo dài hoặc `dadfailed`, xem các bản tin NS/NA liên quan đến **đúng địa chỉ và interface**. Một host có thể phát NS cho tentative address và phát hiện một node khác đã sử dụng nó. Nhưng DAD failure cũng có thể liên quan bridge/hypervisor/ND proxy/thiết bị bảo mật xử lý không đúng.

Lưu evidence: MAC/port/interface, VLAN, IPv6 candidate, timestamp, NS/NA. Không xóa neighbor cache hoặc tự gán lại IPv6 cho hàng loạt VM trước khi xác định nguồn gây trùng.

## 9. Dual-stack: AAAA không đồng nghĩa IPv6 được sử dụng thành công

### 9.1. Cùng hostname có thể có cả A và AAAA

Ví dụ DNS ở lab:

```text
api.example.test.  A     192.0.2.20
api.example.test.  AAAA  2001:db8:40::20
```

Ứng dụng dual-stack có thể thử IPv6, IPv4 hoặc chạy **Happy Eyeballs** (chiến lược phối hợp/thử các họ địa chỉ nhằm giảm trễ khi một họ kết nối kém). Thứ tự cụ thể, delay và cơ chế fallback tùy client/library/policy. Không suy từ “DNS trả AAAA” rằng request chắc chắn đi qua IPv6.

Nếu IPv6 route lỗi nhưng IPv4 tốt, người dùng có thể:

- Không thấy lỗi nhờ client fallback nhanh tới IPv4.
- Thấy delay tăng trước khi IPv4 được dùng.
- Bị timeout nếu ứng dụng không fallback đúng cách hoặc bị ràng buộc IPv6.
- Có log từ proxy/SDK chỉ ra một attempt IPv6 thất bại nhưng final HTTP 200 qua IPv4.

**Một HTTP 200 cuối không chứng minh IPv6 khỏe.** Cần phân biệt remote IP, IP family và kết quả từng attempt.

### 9.2. So sánh phép đo IPv4 và IPv6 tách biệt

Trên Linux từ cùng máy và URL được phép:

```bash
getent ahosts api.example.test

curl -4 --connect-timeout 4 --max-time 12 -sS -o /dev/null \
  -w 'family=IPv4 remote=%{remote_ip} local=%{local_ip} http=%{http_code} total=%{time_total}\n' \
  https://api.example.test/health

curl -6 --connect-timeout 4 --max-time 12 -sS -o /dev/null \
  -w 'family=IPv6 remote=%{remote_ip} local=%{local_ip} http=%{http_code} total=%{time_total}\n' \
  https://api.example.test/health
```

`getent ahosts` không nhất thiết trình bày mọi AAAA theo cùng cách trên mọi NSS/OS; khi cần xem DNS records riêng, dùng công cụ DNS và source resolver phù hợp, ví dụ:

```bash
dig api.example.test A
dig api.example.test AAAA
```

Nếu `curl -4` thành công và `curl -6` thất bại, việc IPv6 path/source/route/firewall/listener/TLS được ưu tiên điều tra **chưa chứng minh** lỗi thuộc mạng: cũng có thể AAAA trỏ sai server, service chỉ bind IPv4 hoặc chứng thư/route HTTP theo IPv6 khác. Phải đọc exit code, remote IP, mốc connect/TLS và logs server.

### 9.3. `curl` qua proxy cần giải thích khác

Khi ứng dụng sử dụng proxy HTTP(S), TCP client có thể nối tới **proxy** qua IPv4, trong khi **proxy** phân giải AAAA và nối origin qua IPv6. Lúc đó:

```text
Client -- TCP IPv4 --> HTTP proxy -- TCP IPv6 --> Origin
         Flow A                        Flow B
```

Lỗi IPv6 ở **Flow B** có thể biểu hiện thành HTTP `502/504` tại Flow A. `curl -6` trên client chưa chắc kiểm thử được đúng Flow B. Cần xác định ai làm DNS lookup, chọn AAAA và chịu policy nguồn IPv6; thu access/upstream logs tại proxy và thử theo đường ứng dụng thật.

Không dùng phép thử `--noproxy '*'` thành công để khẳng định ứng dụng qua proxy cũng khỏe: đó là **một đường mạng khác**.

## 10. Không nhầm địa chỉ link-local với các lỗi khác

| Triệu chứng | Diễn giải ưu tiên | Bằng chứng tiếp |
| --- | --- | --- |
| `ping -6 fe80::1` báo thiếu scope hoặc không chọn interface. | Thiếu zone/context cho link-local trên host nhiều NIC. | Lấy interface thực; dùng `fe80::1%ens160` hoặc zone index tương ứng. |
| `fe80::1%eth0` trả lời, `fe80::1%wlan0` timeout. | Hai zone khác nhau, không mặc định cùng router. | Interface link-state, router trên từng link, NS/NA, Echo policy. |
| Có `fe80::...` nhưng không có GUA/ULA. | Link-local tự nó không cung cấp kết nối routed; có thể thiếu RA/DHCPv6/static prefix. | RA/RS, IP config, prefix flags, DHCPv6 logs, route. |
| Có GUA nhưng `ip -6 route` không có default, destination ngoài link không đi được. | Lỗi hoặc thiếu cấu hình routing/RA, chưa phải TLS/HTTP. | Router RA lifetime, default route và network manager. |
| Default route qua `fe80::1 dev ens160`. | **Thông thường là đúng**, không phải gateway sai vì là link-local. | Neighbor entry/ND và route onward. |
| `ip -6 neigh` ghi `STALE`. | Neighbor có entry nhưng chưa xác nhận reachability gần đây. | Test một flow có kiểm soát, xem có chuyển REACHABLE/PROBE/FAILED. |
| `dadfailed` trên GUA. | Địa chỉ chưa thể dùng bình thường do DAD thất bại. | NS/NA, MAC, duplicate, bridge/VLAN. |
| GUA được cấu hình nhưng ping Internet timeout. | Có thể ICMP Echo bị chặn, route/firewall hoặc chiều về lỗi. | `route get`, TCP/HTTP phép thử, PCAP và firewall. |
| `curl -4` được, `curl -6` timeout. | Nhánh IPv6/AAAA/route/source/listener/policy cần kiểm tra. | Remote AAAA, source, route, TCP handshake, TLS logs. |
| IPv6 cũ được allowlist, kết nối mới dùng temporary source khác. | Source-address selection/privacy thay địa chỉ. | Packet capture/log thực, privacy/lifetime, allowlist policy. |
| HTTP `403` sau khi TLS thành công qua IPv6. | Network tới HTTP endpoint hoạt động; có thể là authorization/WAF. | Request ID, L7 policy, không mặc định ND bị chặn. |
| HTTPS tới `[2001:db8:...]` báo sai chứng thư. | TLS hostname verification với IP literal khác hostname/SAN. | Giữ hostname và SNI đúng, kiểm tra SAN/trust. |

## 11. Bắt gói và đối chiếu tại hai điểm

### 11.1. Dùng filter đúng IPv6 và đúng interface

Trên client Linux được phép:

```bash
date --iso-8601=seconds
sudo tcpdump -i ens160 -nn -tttt -vv -c 80 \
  'icmp6 or (ip6 and tcp port 443)'
```

Nội dung cần đọc:

- Neighbor Solicitation/Advertisement và Router Solicitation/Advertisement khi tìm next-hop.
- IPv6 **source và destination thật**, không chỉ tên DNS.
- TCP SYN/SYN-ACK/RST tới remote IPv6 GUA/ULA, hoặc ICMPv6 Packet Too Big.
- Interface thực, VLAN/tunnel nếu thấy được, timestamp và số lần truyền lại.

Khi điều tra giữa hai host qua router, lấy capture phía nguồn và đích hoặc trên router/firewall theo quyền. Nếu client gửi SYN nhưng server không thấy, cần quan sát ingress/egress trung gian và return path; không kết luận một ACL cụ thể chặn chỉ từ capture client.

### 11.2. Hiểu scope của gói trên wire

```text
Lệnh tại host: ping -6 fe80::1%ens160

Trên dây:
  IPv6 source      = fe80::a1b2:...
  IPv6 destination = fe80::1
  Egress interface = ens160

Không có chuỗi ký tự "%ens160" bên trong địa chỉ IPv6 128 bit.
```

Nếu bắt ở interface `wlan0`, một lệnh chạy với `%ens160` **không xuất hiện ở `wlan0`** chỉ vì IPv6 destination trùng địa chỉ `fe80::1`. Cần chọn đúng điểm đo; không kết luận gói bị drop khi filter/zone sai.

### 11.3. RA/ND và chính sách ICMPv6

Một số chính sách mạng có thể chặn hoặc giới hạn RA/ND không đúng chỗ. Hệ quả:

- Không học default route/prefix.
- Không phân giải MAC của next-hop.
- DAD thất bại hoặc trùng địa chỉ không được phát hiện đúng.
- Không nhận Packet Too Big khi dữ liệu lớn đi qua MTU nhỏ.

Tuy nhiên, RA Guard hoặc ND inspection có thể là **biện pháp bảo mật thiết kế sẵn**. Không được tắt chúng tùy tiện; hãy kiểm tra cổng trunk/access, authorized router, VLAN, profile và policy rồi làm việc với owner để sửa đúng phạm vi.

### 11.4. Phân biệt triệu chứng ND với firewall TCP/443

Nếu client không phân giải được neighbor `fe80::1`, TCP SYN thậm chí có thể chưa rời link dưới dạng frame tới router. Việc mở port 443 trên firewall xa không giúp gì. Nếu neighbor reachable, SYN tới server nhưng SYN-ACK bị mất, điều tra route IPv6, ACL/security policy chiều về và backend. Nếu SYN/SYN-ACK hoàn tất, chuyển sang TLS/SNI/HTTP, không tiếp tục chỉ kiểm tra ND.

## 12. Tình huống A — Ping router link-local thiếu zone

**Bối cảnh giả định:** Một máy Linux có `ens160` nối VLAN A và `wlan0` nối WLAN B. Cả hai router dùng link-local `fe80::1`. Người trực chạy `ping -6 fe80::1`, lệnh không chọn được zone và kết luận router IPv6 hỏng.

**Phân tích:**

1. Xem `ip -br link` và `ip -6 addr show` để xác định hai interface đang UP.
2. Xem `ip -6 route show default` để biết `fe80::1` gắn với interface nào.
3. Thử độc lập `ping -6 -c 3 'fe80::1%ens160'` và `ping -6 -c 3 'fe80::1%wlan0'`.
4. Kiểm tra `ip -6 neigh show dev ...` và NS/NA tại từng interface.
5. Nếu một phép thử thất bại, phân tích VLAN/link/ND/ICMP policy của **zone đó**; không nhập nhằng hai router.

**Bài học:** hai địa chỉ link-local giống hệt nhau ở hai liên kết khác nhau **không phải xung đột địa chỉ toàn mạng**, và zone ID giúp định danh đích từ góc nhìn máy gửi.

## 13. Tình huống B — Có GUA nhưng thiếu default route IPv6

**Bối cảnh giả định:** VM có GUA `2001:db8:10:20::17/64` và link-local `fe80::abcd` trên `ens160`; truy cập peer cùng prefix hoạt động, nhưng `curl -6` đến máy chủ ở prefix khác báo không có route. `ip -6 route` không có `default`.

**Dữ kiện cần kiểm tra:**

- Interface/link/VLAN có đúng không?
- Router có gửi RA hợp lệ, router lifetime còn hiệu lực không?
- Host có nhận và chấp nhận RA theo vai trò/cấu hình không?
- Static/DHCPv6 address có được cấp trong khi RA/default-router info thiếu không?
- Có route cụ thể tới đích không? Host có nhiều routing tables/VRF không?

**Kết luận:** Có GUA **không chứng minh** có default route. DHCPv6 có thể cấp địa chỉ nhưng default gateway IPv6 thường học từ RA. Không sửa DNS/TLS hoặc mở firewall TCP/443 để khắc phục thiếu route. Chỉ khôi phục RA/routing theo chủ sở hữu và quy trình được duyệt.

## 14. Tình huống C — Dual-stack hoạt động nhờ IPv4 fallback

**Bối cảnh giả định:** `api.example.test` có bản ghi A và AAAA. Người dùng thấy HTTP 200 nhưng phản hồi chậm 2 giây ở một khu vực. Client SDK thử IPv6 đến `2001:db8:40::20` timeout rồi dùng IPv4 `192.0.2.20` thành công.

**Phân tích:**

1. Một response HTTP 200 **không chứng minh IPv6 khỏe**.
2. Ghi từng attempt/family, DNS A/AAAA, route/source IPv6, TCP connection timings, fallback delay.
3. Trên nguồn bị ảnh hưởng, so `curl -4` và `curl -6` cùng hostname/path trong thời gian gần nhau.
4. Kiểm tra AAAA có trỏ đúng listener IPv6, cloud security policy và đường về không.
5. Nếu chỉ IPv6 lỗi tại một LB node/region, test đúng remote IP/SNI; không bỏ AAAA toàn domain theo suy đoán.

**Bài học:** Happy Eyeballs hoặc fallback có thể che vấn đề IPv6 ở số liệu final HTTP status nhưng vẫn làm tail latency tăng.

## 15. Tình huống D — Temporary IPv6 source thay đổi, allowlist không khớp

**Bối cảnh giả định:** Máy client có một GUA ổn định và một temporary GUA trên cùng prefix. Một dịch vụ nội bộ chỉ allow địa chỉ IPv6 ổn định trong policy, nhưng client ưu tiên dùng temporary address khi kết nối mới.

**Phân tích:**

- Xem `ip -6 addr show` và flags/lifetimes; so `ip -6 route get` với **source thực trong packet capture**.
- Xác định rule nào match source IPv6, có proxy/NAT hay policy theo identity khác không.
- Temporary address thay đổi theo thời gian là cơ chế privacy bình thường, không nhất thiết là lỗi cấu hình IPv6.
- Cần quyết định giải pháp theo owner: chính sách ổn định về identity/prefix/managed source binding hoặc phân phối allowlist phù hợp. Không tắt privacy cho tất cả máy hoặc mở `::/0` vì một phép thử.

**Bài học:** “Có địa chỉ IPv6 được allow” không có nghĩa ứng dụng **đang dùng đúng địa chỉ ấy** làm source.

## 16. Tình huống E — Link-local next-hop đúng nhưng neighbor thất bại

**Bối cảnh giả định:** Default route được cấu hình:

```text
default via fe80::1 dev ens160 metric 100
```

Tuy nhiên `ip -6 neigh show dev ens160` cho `fe80::1 INCOMPLETE` hoặc `FAILED` khi client đang cố truyền packet, và capture chỉ thấy NS mà không thấy NA.

**Hướng điều tra:**

1. Kiểm tra link-state, VLAN/bridge/overlay, switch port, địa chỉ router và zone.
2. Đối chiếu NS có ra đúng interface/solicited-node multicast không.
3. Router có nhận NS và phát NA không; ND/RA policy hoặc security device có chặn không.
4. Nếu router phát NA nhưng client không nhận, điều tra **chiều trở về trên link**.
5. Không thay default route sang một GUA bất kỳ chỉ vì next-hop `fe80::1` có neighbor failure.

**Bài học:** default route có link-local next-hop là hợp lệ; lỗi nằm ở **neighbor reachability tại link cụ thể**, không phải bản chất của địa chỉ link-local.

## 17. Ma trận quyết định nhanh

| Bằng chứng | Giả thuyết được ưu tiên | Chưa nên làm |
| --- | --- | --- |
| Chỉ có `fe80::/64`, không GUA/ULA, không default route. | Chưa cấu hình IPv6 routed, RA/DHCPv6/static chưa hoàn tất. | Tắt IPv6 hoặc đổi DNS server ngay. |
| Link-local ping có scope đúng và chạy; GUA ngoài link không. | Route/default/policy chiều đi về cần kiểm tra. | Kết luận tất cả IPv6 đều khỏe. |
| Default route via `fe80::1 dev ens160`. | Đó thường là cấu hình hợp lệ. | Đổi gateway sang global chỉ vì thấy `fe80`. |
| `dadfailed` trên địa chỉ GUA. | DAD/duplicate/ND/bridge vấn đề. | Cố bind app vào địa chỉ đó. |
| Neighbor `STALE`, app vẫn dùng tốt. | Có thể là trạng thái cache bình thường. | Xóa toàn bộ neighbor table theo phản xạ. |
| Neighbor `FAILED` và chỉ thấy NS ra, không có NA. | Link/L2/VLAN, router response hoặc ICMPv6 policy. | Mở TCP firewall ở server xa. |
| `curl -4` thành công, `curl -6` timeout. | Nhánh IPv6 DNS AAAA/route/source/ACL/listener. | Khẳng định nguyên nhân là DNS AAAA mà chưa có flow. |
| Client final 200, SDK ghi IPv6 connect fail rồi IPv4 OK. | Fallback đang che lỗi IPv6. | Dừng điều tra vì HTTP 200. |
| `scope global` và IPv6 bắt đầu bằng `fd...`. | Đó có thể là ULA, không phải public GUA. | Kỳ vọng nó ra Internet không qua thiết kế routing. |
| IPv6 TCP/TLS thành công, HTTP 403. | L7 authorization/WAF/policy. | Kết luận lỗi link-local/ND. |
| TCP IPv6 tới proxy tốt, proxy → origin IPv6 thất bại. | Flow upstream riêng cần nguồn/route/ACL riêng. | Sửa firewall client mà không xem proxy. |

## 18. Mẫu biên bản điều tra IPv6 và phạm vi giao diện

Mẫu YAML sau dùng dữ liệu **giả định**, chỉ nhằm hướng dẫn cách ghi bằng chứng theo thời điểm, interface và flow:

```yaml
incident_id: NET-IPV6-20261208-002
topic: "Kiểm tra link-local, global address và interface scope"
status: "investigating"
impact: "Một nhóm client VPN A truy cập HTTPS qua IPv6 chậm hoặc timeout"
window:
  from: "2026-12-08T10:20:00+07:00"
  to: "2026-12-08T10:25:00+07:00"
  clock_sync: "chưa xác minh giữa client và router"
client:
  host: "client-vpn-07"
  interface: "ens160"
  interface_index: "ghi từ host thực"
  ipv6_addresses:
    link_local: "fe80::a1b2:3c4d:5e6f:7a8b"
    global: "2001:db8:10:20::17"
    ula: "fd42:100:20::17"
  address_state: "preferred; lifetime cần đọc từ hệ thật"
  source_used_for_failed_flow: "chưa xác minh từ socket/pcap"
  vpn_or_proxy: "VPN A; HTTP proxy chưa xác minh"
destination:
  fqdn: "api.example.test"
  a_record: "192.0.2.20"
  aaaa_record: "2001:db8:40::20"
  protocol: "TCP"
  port: 443
  request: "GET /health (read-only)"
ipv6_routing:
  default_route: "via fe80::1 dev ens160"
  next_hop_zone: "ens160"
  selected_source: "chưa xác minh"
  return_route: "chưa xác minh"
neighbor_discovery:
  router_link_local: "fe80::1"
  neighbor_state: "INCOMPLETE trong một lần kiểm tra giả định"
  ns_seen: true
  na_seen: false
  ra_seen: "chưa xác minh"
application_result:
  ipv4: "HTTP 200 trong phép thử minh họa"
  ipv6: "connect timeout trong phép thử minh họa"
  client_fallback: "chưa xác minh từng attempt"
evidence:
  - "ip -6 addr show và flags/lifetimes trên ens160"
  - "ip -6 route get tới IPv6 đích"
  - "ip -6 neigh và tcpdump ICMPv6/TCP đúng interface"
observed:
  - "Có IPv6 link-local, GUA và route với next-hop link-local"
  - "Neighbor resolution tới next-hop cần xác minh"
hypotheses:
  - "ND response bị mất hoặc router không phản hồi trên link"
  - "Có thể có policy/route khác cho IPv6 so với IPv4"
not_proven:
  - "Chưa kết luận firewall cụ thể đã drop IPv6"
  - "Chưa biết backend IPv6 có nhận TCP SYN không"
  - "Chưa chứng minh mọi client cùng lỗi"
next_actions:
  - "Kiểm tra Router Advertisement và NS/NA trên cả host lẫn router"
  - "Đối chiếu route/source IPv6 và firewall chiều đi/về"
  - "Kiểm tra request với -4/-6 trên đúng client bị ảnh hưởng"
changes_made: "Không chỉnh route, disable IPv6 hoặc firewall"
owner: "đội network/VPN phối hợp endpoint và API"
```

Khi áp dụng ngoài hiện trường, chỉ ghi **địa chỉ/interface thực được cho phép chia sẻ** và thông tin thiết yếu; tránh đưa API token, cookie, tài liệu nội bộ nhạy cảm hoặc toàn bộ PCAP vào ticket công khai. Đánh dấu rõ *observed*, *hypothesis*, *not proven* để không biến một giả thuyết về firewall thành kết luận.

## 19. Bài tập thực hành và đáp án định hướng

### Bài A — Hai router có cùng `fe80::1`

**Đề bài:** Laptop có `eth0` và `wlan0`, mỗi mạng có router dùng link-local `fe80::1`. Vì sao `ping -6 fe80::1` chưa đủ? Cách phân biệt hai router?

**Đáp án:** Link-local có phạm vi link. Cần zone/interface như `fe80::1%eth0` và `fe80::1%wlan0` (hoặc interface index phù hợp); xem `ip -6 neigh` theo device và capture trên từng interface. Zone suffix không thuộc địa chỉ IPv6 trên wire.

### Bài B — GUA nhưng không có default route

**Đề bài:** Host có `2001:db8:10:20::17/64` và `fe80::17/64`, ping peer cùng subnet tốt, nhưng `ip -6 route` không có `default`. Vì sao không tới GUA ngoài subnet?

**Đáp án:** Có địa chỉ GUA không đồng nghĩa có route. Cần kiểm tra RA/default-router lifetime, route cụ thể, network manager, VLAN/VRF; DHCPv6 cấp địa chỉ không nhất thiết cấp default route. Không sửa DNS/TLS trước khi kiểm tra routing.

### Bài C — Default gateway là `fe80::1`

**Đề bài:** Bảng route ghi `default via fe80::1 dev ens160`. Đồng nghiệp cho rằng router phải có GUA làm next-hop.

**Đáp án:** Link-local next-hop trên cùng interface là cách dùng thông thường của IPv6. Router được nhận diện qua zone `ens160`, ND giải quyết MAC; destination IP global của packet không đổi thành next-hop. Kiểm tra neighbor/RA/forwarding, không thay gateway vô căn cứ.

### Bài D — `STALE` trong neighbor cache

**Đề bài:** `ip -6 neigh` hiển thị `fe80::1 ... STALE`, nhưng HTTPS qua IPv6 vẫn hoạt động.

**Đáp án:** `STALE` không tự là lỗi. Khi cần truyền, neighbor state machine có thể xác nhận lại reachability và chuyển trạng thái. Chỉ điều tra nếu có `FAILED/INCOMPLETE`, NS/NA bất thường hoặc ứng dụng bị ảnh hưởng.

### Bài E — `dadfailed` sau khi clone VM

**Đề bài:** Hai VM clone cùng cấu hình IPv6 static trên một VLAN. Một VM ghi `dadfailed` và service không bind được.

**Đáp án:** Nghi Duplicate Address Detection phát hiện trùng địa chỉ hoặc ND/bridge bất thường. Thu IPv6, MAC, NS/NA, port/VLAN và kiểm tra cách provisioning địa chỉ; thay địa chỉ trùng có kiểm soát. Không tắt DAD hàng loạt để né vấn đề.

### Bài F — `curl -4` OK, `curl -6` lỗi

**Đề bài:** Cùng FQDN, `curl -4` nhận 200 nhưng `curl -6` timeout. Người trực định xóa bản ghi AAAA ngay.

**Đáp án:** Chưa đủ. So AAAA remote IP, source IPv6/route, interface/neighbor, TCP SYN/SYN-ACK, cloud firewall, IPv6 listener và TLS. Nếu AAAA trỏ một backend sai, sửa DNS có thể phù hợp; nhưng phải có bằng chứng và đánh giá ảnh hưởng, không xóa mù.

### Bài G — ULA hiển thị `scope global`

**Đề bài:** Linux hiển thị `fd42:100:20::17/64 scope global`. Có thể kết luận đây là public IPv6 ra Internet?

**Đáp án:** Không. `fd...` là ULA trong `fc00::/7`; nhãn `scope global` của Linux nghĩa không phải `scope link`/host, không đồng nghĩa GUA được định tuyến công khai. ULA có thể được route qua mạng nội bộ.

### Bài H — Temporary source và firewall allowlist

**Đề bài:** Client có GUA ổn định `2001:db8:10:20::17` nhưng capture thấy TCP SYN ra ngoài từ temporary `2001:db8:10:20:abcd:...`. Server chỉ allow IP ổn định.

**Đáp án:** Source selection/privacy có thể ưu tiên temporary IPv6 cho kết nối mới. Cần xác nhận source thực, lifetimes, route và policy, phối hợp owner điều chỉnh allowlist/identity hoặc source binding phù hợp. Không mở `::/0` hoặc tắt privacy toàn hệ thống.

### Bài I — Ping link-local được nhưng Internet IPv6 không

**Đề bài:** `ping -6 'fe80::1%ens160'` có reply, còn mọi GUA ở ngoài mạng nội bộ không kết nối được.

**Đáp án:** Link-local Echo chỉ chứng minh giao tiếp trên link trong lần đó. Kiểm tra default route, GUA hợp lệ/preferred, source selection, router forwarding, ACL/route chiều đi và chiều về, DNS AAAA nếu dùng hostname. Không kết luận router phải forward Internet chỉ từ ping link-local.

### Bài J — HTTP 200 nhờ IPv4 fallback

**Đề bài:** SDK log ghi IPv6 connect timeout rồi IPv4 success, response cuối 200. Dashboard chỉ báo 200. Có cần xem IPv6 không?

**Đáp án:** Có. Retry/fallback có thể che lỗi IPv6 và tăng latency. Thu attempts theo IP family, remote IP, timing, route và firewall IPv6; thử `curl -4` và `curl -6` cùng endpoint. Không gọi request cuối 200 là bằng chứng mọi path khỏe.

### Bài K — Link-local ở subnet khác

**Đề bài:** Ứng dụng trong Site B cố kết nối `fe80::abcd%eth0` tới server nằm ở Site A qua router VPN. Có nên mở TCP/443 trên VPN ACL?

**Đáp án:** Link-local không được IPv6 router forward qua các link; `%eth0` của Site B chỉ chọn link local **ở Site B**, không chỉ định interface của server ở Site A. Cần FQDN/GUA/ULA có route và chính sách phù hợp, không giải quyết bằng mở một rule cho `fe80::/10` qua VPN.

## Checklist kiểm tra địa chỉ và phạm vi IPv6

1. Có ghi đúng **nguồn, đích, IPv4/IPv6, port, thời điểm, interface và network namespace** của ứng dụng đang lỗi chưa?
2. Đã phân loại địa chỉ là **link-local `fe80::/10`**, **GUA**, **ULA `fc00::/7`**, loopback hay multicast chưa?
3. Đã phân biệt **`scope global` của Linux** với “địa chỉ public Internet” chưa?
4. Nếu thử link-local, có chỉ rõ **zone/interface** hoặc Windows interface index, không copy index từ máy khác chưa?
5. Có kiểm tra trạng thái **`tentative`, `dadfailed`, `deprecated`, `temporary`, `valid_lft`, `preferred_lft`** của từng địa chỉ chưa?
6. Đã kiểm tra **default route `::/0`** và next-hop link-local đúng interface, thay vì coi `fe80::` là gateway sai chưa?
7. Có phân biệt route lookup dự kiến với **source IPv6 thực** từ socket/PCAP không?
8. Khi không tới router, có xem **ND NS/NA và neighbor state** tại đúng link không?
9. Khi không có GUA/default route, có xem **RA/RS, prefix lifetime, DHCPv6 và network manager** phù hợp không?
10. Đã kiểm tra IPv6 ICMPv6 policy (ND, RA, Packet Too Big) và không nhầm với ICMP Echo chưa?
11. Với dual-stack, có so **A/AAAA, `curl -4`, `curl -6`, Happy Eyeballs/fallback** và remote IP thực không?
12. Nếu có proxy/LB/VPN, đã tách **các flow**, source/destination, zone và policy của từng chặng chưa?
13. TCP/IPv6 đã kết nối mà còn lỗi, đã chuyển sang **TLS/SNI, HTTP/gRPC/WAF** đúng tầng chưa?
14. Nếu cần thay địa chỉ, route hoặc policy, đã có **owner, approval, baseline, phạm vi hẹp, rollback và phép thử lại từ client thật** chưa?

## Ghi nhớ

**Địa chỉ link-local `fe80::/10` chỉ có ý nghĩa trên một link và cần đúng interface/zone khi dùng từ host đa NIC.** Địa chỉ GUA phục vụ kết nối có phạm vi toàn cục về mặt địa chỉ, còn ULA `fc00::/7` có thể được định tuyến nội bộ nhưng không phải public GUA. **Default route IPv6 qua next-hop `fe80::...` là bình thường** khi router cùng link được định vị bằng interface và Neighbor Discovery. Khi chẩn đoán dual-stack, đừng chỉ nhìn một địa chỉ được cấu hình hay final HTTP 200: hãy kiểm tra address state, source IP thực, RA/ND, route, địa chỉ A/AAAA và kết quả riêng IPv4/IPv6. Dùng log và packet capture để xác định điểm lỗi trước khi sửa routing, firewall hoặc địa chỉ theo phỏng đoán.
