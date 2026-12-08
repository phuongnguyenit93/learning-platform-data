# Xác định tuyến cùng địa chỉ nguồn bằng ip route và ip rule

Một máy Linux có hai card mạng. `eth0` nối mạng quản trị, `eth1` nối đường ra hệ thống đối tác. Trên máy, `ping` đến địa chỉ đối tác trả lời bình thường, nhưng dịch vụ HTTPS lại timeout. Kỹ thuật viên chạy `ip route show`, thấy dòng `default via 192.0.2.1 dev eth0` rồi kết luận Linux nhất định gửi mọi kết nối qua `eth0`. Tuy nhiên một chính sách `ip rule` có thể chọn bảng định tuyến khác theo **địa chỉ nguồn, dấu gói (fwmark), interface đầu vào hoặc ngữ cảnh VRF**. Ngay cả khi xác định được interface, còn phải hỏi: *gói gửi ra mang địa chỉ nguồn nào, và địa chỉ đó có được phía đối tác cho phép hoặc định tuyến chiều về không?*

Đó là lý do chỉ xem một dòng `default route` chưa đủ. Cần đối chiếu **quy tắc tra cứu → bảng định tuyến → đường đi/next hop → preferred source → source thực tế của socket → gói tại ranh giới NAT**. Một phép thử `ip route get` với source được chỉ định là mô phỏng một tình huống, không phải bằng chứng ứng dụng thật đang sử dụng source đó.

Bài thuộc chương **Chẩn đoán Linux** trong module `NETWORK_TROUBLESHOOTING`. Theo định hướng module, người học xây dựng quy trình chẩn đoán lỗi mạng từ triệu chứng, phạm vi ảnh hưởng tới DNS, IP, routing, TCP, TLS và HTTP; dùng đo đạc, packet capture và log để khoanh vùng nguyên nhân thay vì sửa cấu hình theo phỏng đoán. Bài này chỉ tập trung vào **xác định tuyến và địa chỉ nguồn bằng `ip route`, `ip rule` cùng bằng chứng hỗ trợ**, không biến mọi lỗi timeout thành lỗi routing.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt bảng route (route table), quy tắc tra cứu policy (routing policy database — RPDB) và kết quả tra cứu FIB.
2. Đọc đúng `ip route show`, `ip route show table all`, `ip rule show` và `ip route get`.
3. Xác định **interface đầu ra, next hop, địa chỉ nguồn ưu tiên (preferred source)** và bảng route có liên quan.
4. Mô phỏng tra cứu đường đi với `from SOURCE`, `iif IFACE`, `oif IFACE`, `mark MARK`, IP family và VRF/namespace khi hỗ trợ.
5. Giải thích khi nào rule theo địa chỉ nguồn **không áp dụng** cho tiến trình chưa bind source.
6. Phân biệt `src` trong route với `from` trong rule và với source thực sự của TCP/UDP socket.
7. Hiểu thứ tự ưu tiên rule, route prefix longest match, bảng `local`/`main`, `throw`/`unreachable`/`prohibit` và fallback.
8. Nhận diện các bẫy thường gặp với multihoming, IPv4/IPv6, fwmark, NAT, VPN, Docker/Kubernetes, VRF, ECMP và reverse-path filtering.
9. Ghép kết quả định tuyến **đọc-only** với socket, interface counters, DNS, capture và log để xác nhận flow thật.
10. Viết kết luận minh bạch: điều route lookup chứng minh, điều chưa chứng minh và owner của thay đổi nếu cần.

> **Phạm vi và an toàn:** Các IP `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` và IPv6 `2001:db8::/32` là địa chỉ ví dụ. Mọi output/route bên dưới **giả định để học**, không phải trạng thái máy hiện tại. Các lệnh chính dùng chế độ **chỉ đọc**. Không chạy `ip route add/del/replace/flush`, `ip rule add/del`, thay `sysctl rp_filter`, chỉnh firewall/SNAT hoặc restart mạng trên production chỉ để “thử xem có hết lỗi không”. Với máy dùng VPN/VRF/container, thao tác phải theo quyền của chủ hệ thống.

---

## 2. Định nghĩa: một kết quả route lookup gồm gì?

Một kết quả tra cứu không đơn giản là “có default gateway”. Một gói IP cần có những thuộc tính:

| Thuộc tính | Ví dụ | Câu hỏi chẩn đoán |
|---|---|---|
| Đích (destination) | `203.0.113.50` | Địa chỉ **thực** sau DNS/redirect/LB là gì? |
| Nguồn (source) | `10.20.4.18` | Ứng dụng bind source hay kernel chọn tự động? |
| Interface egress | `eth1` | Gói sẽ rời network namespace qua đâu? |
| Next hop | `10.20.4.1` | Gửi tới router hay trực tiếp đích cùng subnet? |
| Routing table | `100`, `main` | Rule nào đưa traffic vào bảng? |
| Policy selector | `from`, `fwmark`, `iif` | Rule có thật khớp flow này không? |
| IP family | IPv4 hoặc IPv6 | Hai family có bảng/rule/đường khác nhau? |
| Scope/network namespace | host, pod, VRF | Tra cứu có chạy trong đúng ngữ cảnh của ứng dụng? |
| Transport fields (nếu dùng) | TCP/443, source port | Hash ECMP/policy có xét 5-tuple không? |
| NAT boundary | SNAT sang `198.51.100.20` | Remote thấy source **trước hay sau NAT**? |

Kết quả route lookup trả lời câu hỏi: **“Với các thuộc tính giả định này, kernel hiện tại sẽ cố định tuyến gói thế nào?”** Nó **không** bảo đảm neighbor ARP/NDP có phản hồi, firewall ACCEPT, VPN thông, TCP SYN-ACK đến, TLS verify thành công hay HTTP request được xử lý.

### 2.1. Đường đi từ DNS đến HTTP

```text
Application URL: https://api.partner.example/v1/check
           |
           v
DNS resolver -> A/AAAA (có thể nhiều IP, split DNS)
           |
           v
Application chọn destination và có thể bind source/interface
           |
           v
RPDB: ip rule (selector và priority)
           |
           v
Route table lookup -> next hop / dev / preferred src
           |
           v
Neighbor resolution, firewall, qdisc, tunnel, possible SNAT
           |
           v
TCP / UDP -> TLS -> HTTP / gRPC -> application response
```

**Phân biệt:** Nếu `curl` báo “Could not resolve host”, lỗi trước bước route tới IP origin. Nếu `ip route get` cho tuyến hợp lệ nhưng TCP SYN không nhận SYN-ACK, còn phải kiểm tra firewall, NAT, đường về hoặc server.

## 3. Ba lệnh chính, ba câu hỏi khác nhau

| Lệnh | Câu hỏi trả lời | Giới hạn |
|---|---|---|
| `ip route show` | Bảng route mặc định được hiển thị hiện có những entry nào? | Thường là bảng `main`; không biểu diễn toàn bộ policy |
| `ip rule show` | Kernel xét các quy tắc chọn bảng/hành động theo thứ tự nào? | Không liệt kê toàn bộ route của từng bảng |
| `ip route get DEST` | Tra cứu kết quả cho một đích với tập thuộc tính hiện cung cấp là gì? | Là giả lập lookup, chưa phải gói thực hay phép thử thông mạng |

Ví dụ quan sát cơ bản:

```bash
# Thông tin địa chỉ và interface
ip -br link
ip -br address

# Bảng main IPv4
ip -4 route show

# Các bảng route IPv4 đang có entry
ip -4 route show table all

# Các quy tắc policy IPv4
ip -4 rule show

# Kết quả tra cứu IPv4 đến đích
ip -4 route get 203.0.113.50
```

Với IPv6, thay `-4` bằng `-6` và dùng địa chỉ IPv6. Không được lấy route IPv4 để kết luận một request đang chọn AAAA/IPv6 cũng có cùng đường.

### 3.1. Không có lỗi output không đồng nghĩa có kết nối

Nếu `ip route get 203.0.113.50` in được `via 192.0.2.1 dev eth0 src 192.0.2.10`, đây là kết quả **trên host**. Gateway `192.0.2.1` có thể không reachable, ARP fail, firewall drop, remote không có route về hoặc proxy bắt buộc. Khi đó socket vẫn timeout.

## 4. Hiểu cú pháp kết quả của ip route

Giả định máy có:

```text
eth0 = 192.0.2.10/24
eth1 = 10.20.4.18/24
```

Bảng `main` minh họa:

```text
default via 192.0.2.1 dev eth0 proto static metric 100
10.20.4.0/24 dev eth1 proto kernel scope link src 10.20.4.18 metric 200
192.0.2.0/24 dev eth0 proto kernel scope link src 192.0.2.10 metric 100
```

Các thành phần thường gặp:

- `default`: route cho prefix `0.0.0.0/0`, áp khi không có match cụ thể hơn **trong cùng bảng**.
- `via`: next-hop gateway, không nhất thiết là destination cuối.
- `dev`: interface egress dự kiến.
- `src`: **preferred source** (địa chỉ nguồn ưu tiên) của entry route, khi cần chọn source cho traffic local.
- `proto kernel/static/ra/dhcp`: nguồn tạo route, không phải giao thức TCP/UDP.
- `scope link`: destination coi là nằm trong liên kết/đường trực tiếp theo route.
- `metric`: ưu tiên trong những trường hợp các candidate route tương đương theo chính sách/longest prefix; không phải băng thông hay latency.
- `table`: nơi chứa entry; output thường không hiện tên table khi đã chọn bảng.
- `type`: unicast, local, unreachable, blackhole, prohibit, throw… có hành vi khác nhau.

**Không giải thích** “metric 100 là 100 ms”, “src là địa chỉ sau SNAT”, hoặc “route default luôn thắng những route cụ thể”.

### 4.1. Longest-prefix match

Trong một bảng định tuyến, route có tiền tố phù hợp cụ thể hơn thường thắng route tổng quát hơn:

```text
default via 192.0.2.1 dev eth0
203.0.113.0/24 via 10.20.4.1 dev eth1
203.0.113.50/32 via 10.20.4.254 dev eth1
```

Với đích `203.0.113.50`, route `/32` cụ thể hơn `/24`, rồi đến `/0`. Nhưng phải **chọn bảng trước hoặc theo quá trình rules**; không lấy longest-prefix route toàn bộ các bảng rồi tự chọn theo ý mình.

### 4.2. Connected route không có via

```text
10.20.4.0/24 dev eth1 proto kernel scope link src 10.20.4.18
```

Với đích `10.20.4.50`, route có thể gửi trực tiếp qua `eth1` và cần ARP/NDP cho đích, không đi qua default gateway. Nếu neighbor không phân giải được, IP route lookup vẫn có thể hiển thị route đúng.

### 4.3. Route có metric thấp không thắng mọi policy rule

Nếu `ip rule` tra bảng `100` trước `main` và tìm được route hợp lệ ở bảng `100`, kernel không nhất thiết so metric route trong bảng `100` với metric route trong `main`. **Priority của rule** và lookup trong **từng bảng** là hai bước khác nhau.

## 5. ip rule: cơ sở quyết định trước khi tra route table

Linux hỗ trợ **policy routing** qua Routing Policy Database (RPDB). Mỗi rule có priority và selector; khi khớp, rule có thể yêu cầu tra một bảng route hoặc thực hiện hành động đặc biệt.

Một output IPv4 điển hình:

```text
0:      from all lookup local
100:    from 10.20.4.0/24 lookup 100
110:    from all fwmark 0x1 lookup 200
32766:  from all lookup main
32767:  from all lookup default
```

Đọc:

1. Priority **số nhỏ hơn được xét trước**.
2. `0` thường là bảng `local`: các địa chỉ của chính host, broadcast và local delivery.
3. `100`: với source nằm trong `10.20.4.0/24`, lookup table 100.
4. `110`: với packet mark `0x1`, lookup table 200.
5. `32766`: fallback sang `main`.
6. `32767`: fallback sang bảng có tên `default`, trên nhiều máy bảng này rỗng.

Đây là output **giả định**; máy thật có thể thay đổi ưu tiên, thêm rule từ VPN, container/VRF, network manager, systemd, cloud hoặc CNI.

### 5.1. Bảng default khác route default

Cần phân biệt:

- `default via X dev Y`: một **route 0/0** có thể nằm trong bất kỳ bảng route.
- `lookup default`: hành động tra **bảng có tên default** (table 253 theo quy ước), thường không phải nơi chứa route default thông dụng.
- `lookup main`: tra bảng main (254), nơi thường có route default của host.

Một máy có `default via ...` ở table 100 vẫn có thể **không có gì** trong bảng tên `default`.

### 5.2. Selector của rule

Tùy phiên bản kernel/iproute2, rule có thể xét:

| Selector | Điều kiện | Ví dụ tình huống |
|---|---|---|
| `from PREFIX` | Source IP của flow | Multi-homed host, subnet policy |
| `to PREFIX` | Destination IP | Đường riêng tới đối tác |
| `fwmark VALUE[/MASK]` | Mark trên packet/flow | Firewall/service mesh định tuyến |
| `iif IFACE` | Interface input | Router có nhiều uplink |
| `oif IFACE` | Outgoing interface trong ngữ cảnh được hỗ trợ | Socket bound to device |
| `tos/dsfield` | TOS/DSCP field | QoS-linked routing |
| `uidrange` | UID của process local | Policy per application/service user |
| `ipproto`, `sport`, `dport` | Transport fields ở bản kernel hỗ trợ | Chia policy theo TCP/UDP/port |
| `l3mdev` | Ngữ cảnh VRF/l3mdev | Tra bảng VRF |
| `suppress_prefixlength` | Suppression của kết quả lookup | VPN split/full tunnel |

Không tự giả định tất cả selector đều có mặt hoặc được kernel hỗ trợ như nhau. **Chỉ diễn giải các rule thực được in ra và thuộc tính flow đã được kiểm chứng**.

### 5.3. Khớp rule không luôn kết thúc tra cứu

Nếu một rule yêu cầu tra bảng 100 nhưng **không có route phù hợp** (và không có hành động kết thúc), hệ thống thường có thể tiếp tục rule tiếp theo. Nếu bảng chứa route loại `unreachable`/`prohibit`/`blackhole`, kết quả có thể là dừng với lỗi hoặc drop, thay vì fallback.

Một route `throw` được dùng để **chấm dứt lookup ở bảng hiện tại và cho phép policy lookup tiếp tục** theo thiết kế. Do đó câu “rule 100 đã match nên chắc chắn traffic đi table 100” vẫn cần kiểm tra entry/hành động trong bảng đó.

## 6. Đọc toàn bộ bảng route đúng cách

`ip route show` không mặc định in mọi table. Những lệnh xem riêng:

```bash
# Các bảng đang có entry, IPv4
ip -4 route show table all

# Bảng main
ip -4 route show table main

# Bảng local, chỉ đọc để hiểu local delivery
ip -4 route show table local

# Bảng theo số nếu tồn tại, ví dụ 100
ip -4 route show table 100

# Các rule RPDB và route IPv6
ip -6 rule show
ip -6 route show table all
```

Nếu không có route trong table 100, lệnh xem bảng có thể trả rỗng hoặc thông báo tùy tool/kernel; **không tự tạo table** để “sửa thiếu” mà chưa biết chủ sở hữu route.

### 6.1. Route table 100 và main có thể chứa những default route khác nhau

Ví dụ:

```text
# Table 100
default via 10.20.4.1 dev eth1 src 10.20.4.18

# Table main
default via 192.0.2.1 dev eth0 src 192.0.2.10
192.0.2.0/24 dev eth0 scope link src 192.0.2.10
10.20.4.0/24 dev eth1 scope link src 10.20.4.18
```

Nếu rule `from 10.20.4.0/24 lookup 100` có hiệu lực cho flow đang xem, flow có thể đi `eth1`, dù route default trong `main` chỉ vào `eth0`.

### 6.2. Đừng nhầm route table với network namespace

Network namespace có **bảng route, rule, địa chỉ và socket context riêng**. `ip route show` chạy trên host có thể khác trong container/pod. Một route table tên `100` trong namespace A không tự là cùng bảng/entry trong namespace B.

Nếu ứng dụng trong container gặp lỗi, người chẩn đoán phải xác định đúng namespace trước khi so.

## 7. ip route get: hỏi kernel một lookup giả định

Cú pháp đơn giản:

```bash
ip -4 route get 203.0.113.50
```

Output giả định:

```text
203.0.113.50 via 192.0.2.1 dev eth0 src 192.0.2.10 uid 1000
    cache
```

Ý nghĩa:

- Destination đang hỏi là `203.0.113.50`.
- Next hop dự kiến `192.0.2.1`.
- Output interface `eth0`.
- Preferred/chosen source cho **tình huống lookup này** là `192.0.2.10`.
- `uid 1000` nếu có phản ánh ngữ cảnh lookup/UID mà tool cung cấp, không chứng minh service thật chạy UID đó.
- Dòng `cache` trong output không có nghĩa Linux hiện đại lưu một route cache toàn cục kiểu Linux cũ.

Đây là **tra cứu bằng kernel**, thường không tạo TCP/UDP request tới đích. Tuyến hiện có không bảo đảm next hop reachable, firewall thông, TCP/TLS hay HTTP thành công.

### 7.1. Cung cấp source cụ thể với from

```bash
ip -4 route get 203.0.113.50 from 10.20.4.18
```

Trong ví dụ rule theo source, output có thể là:

```text
203.0.113.50 from 10.20.4.18 via 10.20.4.1 dev eth1
    cache
```

Kết quả khác vì câu hỏi khác: “Nếu flow có **source là 10.20.4.18**, kernel chọn đường nào?” Nó không chứng minh ứng dụng tự chọn source đó nếu không bind. Điều đó phải được xác nhận ở socket, capture hoặc log.

### 7.2. Hai lệnh là hai giả thuyết khác nhau

| Lệnh | Điều giả định | Có thể kết luận |
|---|---|---|
| `ip route get DEST` | Không ép source đầu vào | Kernel trả egress/source theo lookup đó |
| `ip route get DEST from SRC` | Source đã xác định là SRC | Nếu traffic có SRC, policy/route có thể khác |
| `ip route get DEST mark 0x1` | Packet có mark 0x1 | Rule fwmark áp cho mark giả định |
| `ip route get DEST iif eth1` | Lookup cho gói **đi vào** eth1 | Đường forward/inbound giả định |
| `ip route get DEST oif eth1` | Ràng buộc outgoing interface khi hỗ trợ | Không chứng minh app có bound device |
| `ip -6 route get DST6` | Đích IPv6 | Route/source IPv6 trong namespace hiện tại |

**Quan trọng:** thay một tham số trong `ip route get` là thay **đề bài giả định**. Không dùng kết quả từ câu hỏi “mark 0x1” để kết luận mọi packet của app đều có mark 0x1.

### 7.3. Có thể chỉ định L4 fields khi phiên bản hỗ trợ

Một số iproute2/kernel hỗ trợ lookup với `ipproto`, `sport`, `dport` hoặc `tos`. Ví dụ mang tính minh họa:

```bash
# Chỉ khi phiên bản iproute2/kernel hỗ trợ các keyword này
ip -4 route get 203.0.113.50 \
  from 10.20.4.18 \
  ipproto tcp sport 52000 dport 443
```

ECMP hashing và một số policy có thể dựa trên 5-tuple. Cần ghi phiên bản/kernel và kiểm tra đúng command được hỗ trợ; kết quả từ một tuple **không đại diện toàn bộ connections** có source ports khác.

## 8. Source address: src, from và bind khác nhau

Ba nơi chữ “source” xuất hiện nhưng ý nghĩa khác nhau:

1. Trong route entry: `src 10.20.4.18` — **preferred source** gợi ý kernel chọn cho traffic local khi chưa có nguồn cố định.
2. Trong RPDB rule: `from 10.20.4.0/24 lookup 100` — **điều kiện match** với source IP của flow.
3. Trong socket/application: `bind(10.20.4.18)` hoặc cấu hình local address — **source đã được ứng dụng chỉ định** (trong điều kiện hệ thống cho phép).

```text
Route:   default via 10.20.4.1 dev eth1 src 10.20.4.18
Rule:    100: from 10.20.4.0/24 lookup 100
Socket:  10.20.4.18:52000 -> 203.0.113.50:443
```

Đó là ba lớp phải đối chiếu; chúng có thể phù hợp hoặc không.

### 8.1. Vì sao from rule có thể không áp khi ứng dụng không bind?

Với locally originated connection, lúc bắt đầu route lookup **có thể chưa có source được chọn**; kernel tra route bằng những thuộc tính đã biết, rồi chọn source từ route/interface. Vì vậy một rule `from 10.20.4.0/24` **không được bảo đảm** sẽ tự “bắt” mọi ứng dụng chưa bind source chỉ vì interface `eth1` mang địa chỉ `10.20.4.18`.

Ví dụ:

```text
ip route get 203.0.113.50
  -> via 192.0.2.1 dev eth0 src 192.0.2.10

ip route get 203.0.113.50 from 10.20.4.18
  -> via 10.20.4.1 dev eth1
```

Nếu app không bind, nó có thể dùng kết quả **đầu tiên**. Nếu app bind `10.20.4.18` và kernel cho phép, kết quả **thứ hai** có thể áp dụng. Cần quan sát socket thật, không đoán.

Đối với **gói forward** đi vào router, source IP thường đã có trong header gói từ client nên rule `from` có ngữ cảnh khác so với process local chưa bind.

### 8.2. `src` trong route không ép source của gói forward

Một router chuyển tiếp packet từ client `10.20.4.50` tới internet không tự đổi source thành `10.20.4.18` chỉ vì route table ghi `src 10.20.4.18`. Địa chỉ nguồn chỉ thay nếu có NAT/encapsulation hoặc thao tác xử lý tương ứng. `src` trong route phục vụ **chọn nguồn cho packet phát sinh từ host**, không thay thế SNAT.

### 8.3. Socket bị bind có thể thất bại nếu source không hợp lệ

Nếu app bind một địa chỉ không tồn tại trong namespace/VRF hoặc route thiếu, kết nối có thể trả lỗi trước khi gửi SYN. Không xem `ip route get DEST from SOURCE` là phép chứng minh app có quyền bind địa chỉ đó; cần xác minh `ip addr`, namespace, socket options và app log.

### 8.4. IPv6 source selection có thêm quy tắc

IPv6 host có thể có nhiều global, temporary, stable, deprecated hoặc tentative addresses. Source selection có liên quan policy/lifetime và các quy tắc lựa chọn địa chỉ, không chỉ một `src` text. `ip -6 route get` cho câu trả lời trong ngữ cảnh lookup, nhưng app có thể bind IPv6 cụ thể hoặc chọn một đích AAAA khác. Kiểm tra `ip -6 addr show` và flow thật.

## 9. Quy trình cơ bản đọc-only trên host Linux

Dưới đây là bộ lệnh có thể chạy trên **máy cần điều tra** sau khi owner xác nhận phạm vi. Các lệnh chỉ quan sát, không sửa route:

```bash
# 1. Interface up/down, addresses và network namespace hiện tại
ip -br link
ip -br address

# 2. Bảng route/rule IPv4 và IPv6
ip -4 rule show
ip -4 route show table all
ip -6 rule show
ip -6 route show table all

# 3. Thử lookup đích thực, trước hết không ép source
ip -4 route get 203.0.113.50

# 4. Thử cùng đích với source thuộc interface khác
ip -4 route get 203.0.113.50 from 10.20.4.18

# 5. Quan sát socket TCP/UDP đang mở (tùy quyền có thể thiếu process info)
ss -tanp
ss -uanp

# 6. Neighbor cache cho next hop (nếu cùng L2)
ip neigh show
```

Không dùng `ip route flush cache` để “refresh” khi mới xem dữ liệu; có thể tác động trạng thái kernel và làm mất bằng chứng trên hệ thống nhạy cảm. Muốn đọc policy cần phân biệt `show/get` với `add/del/replace`.

### 9.1. Các kết quả cần ghi trong biên bản

```text
Target IP: 203.0.113.50
Lookup without from: dev=eth0 next-hop=192.0.2.1 src=192.0.2.10
Lookup with from 10.20.4.18: dev=eth1 next-hop=10.20.4.1
Matching rule: pref=100 from 10.20.4.0/24 lookup 100
Main table default: via 192.0.2.1 dev eth0
Table 100 default: via 10.20.4.1 dev eth1
Actual app local socket: to be confirmed by ss/capture
Actual wire source after SNAT: to be confirmed at NAT boundary
```

Không điền “actual” từ phép lookup giả định khi chưa đo.

## 10. ip route get và fibmatch: tra cứu hiệu lực vs entry khớp

Một số phiên bản iproute2 hỗ trợ modifier `fibmatch`:

```bash
# Chỉ nếu "ip route get help" của phiên bản có modifier này
ip -4 route get fibmatch 203.0.113.50
```

Khi hỗ trợ, `fibmatch` giúp hiển thị **route entry khớp theo FIB** thay vì chỉ thông tin route đã resolved, hữu ích để giải thích prefix/nhánh route. Cú pháp/hành vi thay đổi theo iproute2/kernel; không mặc định có trên mọi hệ thống.

**Không dùng `fibmatch` thay `ip rule show`**. Cần đọc policy rules riêng và route tables; khi muốn biết route nào áp, kết hợp cả ba góc nhìn, xác minh source/mark/namespace.

## 11. Địa chỉ nguồn trong route get là trước hay sau NAT?

Với client private:

```text
Client process:
  10.20.4.18:52123 -> 203.0.113.50:443
       |
       v
Linux route lookup (cho packet local trước SNAT)
  dev eth1, src 10.20.4.18
       |
       v
Gateway SNAT
  198.51.100.20:45001 -> 203.0.113.50:443
       |
       v
Partner firewall
  sees public source 198.51.100.20
```

`ip route get` trên client thường cho source IP **tại host trước gateway NAT**, không phải public IP mà partner thấy. Nếu NAT chạy ngay trên host hoặc có policy route mark/NAT phức tạp, điểm xử lý còn phụ thuộc netfilter hooks. Không đọc public source từ `ip route get` rồi yêu cầu remote allowlist theo IP private.

Khi partner trả HTTP 403/deny theo allowlist public IP, cần log NAT/egress/proxy và remote endpoint; không coi route lookup sai khi route đã chuyển packet tới gateway đúng.

## 12. Kiểm tra DNS trước khi dùng ip route get

Một ứng dụng gọi hostname, không gọi IP bạn tự đoán. Ví dụ:

```bash
# Các lựa chọn DNS qua resolver do host quản lý
getent ahosts api.partner.example

# Chỉ khi hệ thống dùng systemd-resolved
resolvectl query api.partner.example
resolvectl status
```

Hostname có thể trả A/AAAA khác nhau ở VPN, container, region, thời gian hoặc qua proxy. Trước khi `ip route get`:

1. Xác định **đúng địa chỉ đích** mà process đã chọn ở lần lỗi.
2. Xác định IP family (IPv4/IPv6) và TTL/cache/hosts file.
3. Ghi proxy mode: nếu forward proxy, local socket có thể đi tới **proxy IP**, còn proxy tự resolve origin.
4. Với CDN/LB, cùng hostname có nhiều IP và mỗi IP có thể đi route khác.

**Ví dụ:** `getent ahosts` trả ba A records, nhưng app chọn `203.0.113.51`; chạy `ip route get 203.0.113.50` không chứng minh đường của lần request đã lỗi.

## 13. Phân biệt route decision với neighbor resolution và TCP connectivity

Một route:

```text
203.0.113.50 via 10.20.4.1 dev eth1 src 10.20.4.18
```

không chứng minh gateway `10.20.4.1` có ARP/NDP entry hợp lệ. Kiểm tra read-only:

```bash
# Giả sử next hop thuộc eth1
ip neigh show dev eth1

# Link stats, không thay cấu hình
ip -s link show dev eth1
```

Trạng thái neighbor có thể `REACHABLE`, `STALE`, `INCOMPLETE`, `FAILED`… Nó chỉ là snapshot cache, cần ghép packet/log; `STALE` không đồng nghĩa giao tiếp đã hỏng.

Nếu TCP SYN rời host theo route đúng nhưng không có SYN-ACK, các nguyên nhân còn lại gồm firewall OUTPUT/FORWARD, gateway, return path, SNAT, network policy, đích không listen hoặc drop. Tầng TLS/HTTP chỉ được điều tra sau khi có evidence TCP/UDP transport phù hợp.

## 14. Policy routing với địa chỉ nguồn: ví dụ hai đường ra

Giả định hệ thống có hai interface:

```text
eth0 192.0.2.10/24     -> ISP-A gateway 192.0.2.1
eth1 10.20.4.18/24     -> VPN-B gateway 10.20.4.1

ip rule:
  0:      from all lookup local
  100:    from 10.20.4.0/24 lookup 100
  32766:  from all lookup main
  32767:  from all lookup default

table 100:
  default via 10.20.4.1 dev eth1 src 10.20.4.18

table main:
  default via 192.0.2.1 dev eth0 src 192.0.2.10
```

Phép thử A:

```bash
ip -4 route get 203.0.113.50
```

Có thể trả `via 192.0.2.1 dev eth0 src 192.0.2.10` vì flow chưa có source cụ thể và route mặc định main được chọn.

Phép thử B:

```bash
ip -4 route get 203.0.113.50 from 10.20.4.18
```

Có thể trả `via 10.20.4.1 dev eth1` do rule source match table 100.

**Kết luận chính xác:** Source cụ thể là yếu tố làm thay đổi quyết định trong ví dụ. Bước tiếp theo là xác minh **ứng dụng có thực bind source đó**, hoặc gói forward mang source đó không. Không sửa rule ngay khi thấy hai kết quả khác.

### 14.1. Rule theo source không bằng "mọi app trên NIC eth1"

Hai process trên cùng host có thể dùng source khác nhau nếu:

- Một process có socket bind local IP.
- Process khác dùng source do kernel tự chọn.
- Một process chạy VRF/network namespace riêng.
- Firewall/sidecar gắn fwmark.
- App kết nối qua proxy IP khác đích.
- Routing được đánh giá trong network namespace/container.

Vì thế “host có eth1” không chứng minh “app đã đi eth1”; cần đọc actual socket/local address và outbound packet.

## 15. Policy routing với mark (fwmark)

Một hệ thống có thể dùng packet mark để chọn bảng route:

```text
0:     from all lookup local
110:   from all fwmark 0x1 lookup 200
32766: from all lookup main
```

Bảng 200 giả định:

```text
default via 10.20.4.1 dev eth1 src 10.20.4.18
```

Phép thử:

```bash
# Không cung cấp mark
ip -4 route get 203.0.113.50

# Giả lập flow đã có mark 0x1
ip -4 route get 203.0.113.50 mark 0x1
```

Nếu output khác nhau, chứng tỏ **mark là một input ảnh hưởng tới lookup**. Nhưng `ip route get ... mark 0x1` **không gắn mark cho gói thật**. Muốn xác nhận app flow đã được mark, cần tìm nguồn tạo mark (socket SO_MARK, netfilter, tc/eBPF, proxy/VRF, service mesh) và quan sát counter/log đúng thời điểm.

### 15.1. Mark và đường đi qua netfilter

Một số môi trường đặt mark trước route lookup hoặc có thể kích hoạt quyết định route lại tùy hook/luồng và kernel. Mark được gán **sau khi quyết định route đã cố định** không nhất thiết làm traffic đi bảng mới theo giả định đơn giản. Khi điều tra:

1. Xác nhận mark dùng mask nào, ví dụ `fwmark 0x1/0xff`.
2. Xác nhận **gói của flow** thực có mark đó hay không.
3. Xác nhận mark được đặt ở **giai đoạn** có hiệu lực với route lookup.
4. Xem route ở bảng tương ứng và kết quả có thể bị NAT/VRF thay đổi.
5. Không sửa mangle/mark rule chỉ vì phép mô phỏng bằng `ip route get mark` khác expected.

### 15.2. IP route get không tự đọc conntrack marks

Packet mark và conntrack mark có thể là hai thuộc tính khác nhau được sao chép/chuyển đổi theo chính sách. `ip route get mark` chỉ mô phỏng flow mark đã đưa vào lookup; nó **không truy vấn toàn bộ trạng thái conntrack** của một request thật.

## 16. Khi router chuyển tiếp gói: mô phỏng với iif

Phần lớn `ip route get DEST` minh họa lookup từ **host local**. Trên Linux router/gateway, gói nhận từ interface khác đã có source/destination và cần policy routing cho **forwarded traffic**.

Ví dụ:

```bash
# Mô phỏng packet đi vào từ lan0, source client, destination partner.
# Chỉ khi lan0 là interface thật trong namespace đó.
ip -4 route get 203.0.113.50 \
  from 10.20.4.50 \
  iif lan0
```

`iif lan0` đánh dấu lookup của packet **đi vào interface lan0**. Rule `iif lan0` có thể chọn bảng riêng; rule `from 10.20.4.0/24` cũng có thể match vì source của packet forward đã biết.

**Đừng dùng kết quả này để mô tả socket local** của ứng dụng trên gateway. `iif` thêm một điều kiện mà local-originated connection thông thường không có; dùng đúng mô hình gói cần kiểm tra.

### 16.1. OIF và application binding

Một số socket có thể bind device/interface (ví dụ SO_BINDTODEVICE), tương ứng một điều kiện khác với chọn interface tự động. `ip route get ... oif eth1` đặt ràng buộc lookup nếu kernel hỗ trợ, nhưng **không chứng minh ứng dụng có bind device**.

### 16.2. Reverse path là lookup khác với forward path

Gói trả lời từ đối tác có source/destination đảo chiều. Muốn kiểm tra đường về, phải xem **rule/route ở nơi nhận gói trả lời**, không chỉ đảo hai IP trong câu lệnh trên host client rồi cho rằng tất cả routers ngoài Internet đều theo kết quả đó. Một client host không có quyền đọc FIB phía partner.

## 17. Route đặc biệt: unreachable, prohibit, blackhole và throw

Không phải mọi route trả lời “via gateway”. Những route types cần nhận biết:

| Loại route | Hành vi khái quát | Ý nghĩa chẩn đoán |
|---|---|---|
| `unicast` | Chuyển tiếp theo nexthop/interface | Tuyến bình thường |
| `local` | Đích là địa chỉ của chính host | Không phải ra gateway để đến địa chỉ đó |
| `unreachable` | Báo không thể đi tới đích | Có policy chủ động từ chối |
| `prohibit` | Từ chối do quản trị/chính sách | Có thể trả thông báo kiểu prohibited |
| `blackhole` | Hủy traffic không gửi phản hồi thông thường | Có thể thấy timeout |
| `throw` | Kết thúc lookup bảng hiện tại để rules tiếp tục | Dùng để fallback có kiểm soát |

Ví dụ một bảng có:

```text
unreachable 203.0.113.0/24
default via 10.20.4.1 dev eth1
```

Một lookup tới `203.0.113.50` có thể trả lỗi unreachable dù bảng có default route. Route cụ thể hơn thắng trong bảng. Điều đó khác với gateway vật lý không trả ARP.

**Không xóa route unreachable** khi chưa biết đó là policy cố ý của security/network owner.

## 18. Metric, route scope và protocol: đọc đúng ý nghĩa

Một output có thể như sau:

```text
default via 192.0.2.1 dev eth0 proto dhcp metric 100
default via 10.20.4.1 dev eth1 proto static metric 200
10.20.4.0/24 dev eth1 proto kernel scope link src 10.20.4.18
```

- Hai default route trong **cùng bảng** có thể được ưu tiên bằng metric, trong những điều kiện route hợp lệ.
- `proto dhcp` nói route được cài từ cơ chế DHCP, **không** nói packet sẽ dùng UDP.
- `metric 100` không mang đơn vị ms hoặc Mbps.
- Route interface down có thể bị kernel/network manager thay đổi; kết quả là snapshot theo thời điểm.
- ECMP/nexthops có thể làm nhiều next hop trong cùng route; chỉ nhìn một text line không đủ cho mọi flow.

Mạng có policy routing: rule chọn bảng khác thường quan trọng hơn metric giữa hai bảng. Do vậy phải đọc **rule trước**, rồi route table của rule đó.

## 19. IPv4 và IPv6 có policy routing riêng

Một tên DNS có thể trả cả A và AAAA; ứng dụng có thể chọn IPv6 dù kỹ thuật viên chỉ đo IPv4. Trong Linux:

```bash
# Xác định IPv6 addresses (bao gồm temporary/deprecated nếu có)
ip -6 addr show

# IPv6 policy rules và tất cả route tables
ip -6 rule show
ip -6 route show table all

# Mô phỏng lookup đến IPv6 destination
ip -6 route get 2001:db8:50::50

# Mô phỏng nếu ứng dụng bind một IPv6 source cụ thể
ip -6 route get 2001:db8:50::50 from 2001:db8:20::18
```

IPv6 source address có thể phụ thuộc lifetime, địa chỉ tạm, prefix matching và lựa chọn của ứng dụng. **Không lấy IPv4 source selection làm mô hình duy nhất cho IPv6**. Kernel hoặc ứng dụng có thể chọn source/route IPv6 khác theo address policy.

### 19.1. Nếu IPv4 chạy còn IPv6 timeout

Kiểm tra:

- Hostname có AAAA không; process thật chọn family nào?
- IPv6 default/ULA/GUA routes trong đúng namespace.
- `ip -6 rule` và source IPv6 do kernel chọn.
- Interface/address state (tentative/deprecated, DAD).
- Firewall IPv6 và ICMPv6 Packet Too Big.
- Neighbor discovery, next-hop reachability, asymmetric route.
- Server có IPv6 listener/TLS virtual host không?

Thử `curl -4` và `curl -6` khi được phép để **cô lập family**; khi đi HTTP forward proxy, cờ family ở client có thể tác động lên chặng tới proxy, không nhất thiết buộc proxy chọn family của origin. Ghi remote IP thực.

## 20. Multi-address interface: nhiều source IP trên cùng một NIC

Một interface có thể mang nhiều địa chỉ:

```text
eth0:
  192.0.2.10/24
  192.0.2.11/24
  192.0.2.12/24
```

Route connected có thể hiển thị:

```text
192.0.2.0/24 dev eth0 proto kernel scope link src 192.0.2.10
```

Một lookup không chỉ định source thường trả `src 192.0.2.10`, nhưng một ứng dụng bind `192.0.2.11` vẫn có thể tạo socket dùng source `192.0.2.11` trên cùng NIC nếu policy và route cho phép. Dịch vụ ở phía đối tác có thể allowlist chỉ `192.0.2.11`.

**Cách điều tra:**

1. `ip -br addr` và `ip addr show dev eth0`: xác minh các địa chỉ đang gán, trạng thái và family.
2. `ip route get DEST`: xem source mà kernel ưu tiên trong lookup không bind.
3. `ip route get DEST from 192.0.2.11`: mô phỏng source cụ thể.
4. `ss -tanp` hoặc log socket: xác nhận local address của process.
5. Capture outbound và NAT/proxy logs: xác nhận source thực rời host.

Không chỉnh route `src` ngay khi source của một service khác mong đợi: cần biết **service đó bind ra sao** và các ứng dụng còn lại có bị ảnh hưởng không.

## 21. ECMP và multipath: một đích có thể có nhiều next hop

Một route có thể có các nexthops đồng chi phí:

```text
default
  nexthop via 192.0.2.1 dev eth0 weight 1
  nexthop via 10.20.4.1 dev eth1 weight 1
```

Kết quả `ip route get DEST` có thể chọn **một next hop** cho các thuộc tính đang cung cấp, trong khi connections khác chọn next hop khác theo flow hashing, cấu hình kernel và giao thức. Không kết luận “mọi connection tới cùng IP đi eth0” từ một phép lookup khi đường có ECMP.

Khi nghi chỉ một phần connections thất bại:

- Xác định source/destination ports, IP family và protocol thật.
- Khi phiên bản hỗ trợ, mô phỏng `ipproto`/`sport`/`dport` khác nhau.
- Ghi `ip route show` và multipath/nexthop objects.
- Đối chiếu packet capture tại từng egress, không chỉ một route get.
- Kiểm tra next-hop health, source NAT/IP allowlist theo mỗi đường.
- So connection success theo 5-tuple, destination, thời điểm.

**Không đặt lại hash policy hoặc xoá nexthop** chỉ để “thấy một đường” khi chưa xác minh lỗi và tác động HA.

## 22. VRF: mỗi miền định tuyến có thể có kết quả khác

Linux VRF cho phép tách các routing domains; các interface có thể thuộc VRF khác nhau, và kernel có thể dùng `l3mdev` policy. Ví dụ host có VRF `blue` cho đường đối tác, còn ứng dụng không chạy/bind trong VRF đó.

Quan sát khi môi trường sử dụng VRF:

```bash
# Liệt kê VRF khi iproute2 hỗ trợ
ip -d link show type vrf

# Bảng routes trong VRF, cú pháp theo bản iproute2
ip route show vrf blue

# Một lookup giả định trong VRF khi command được hỗ trợ
ip route get vrf blue 203.0.113.50

# Xem rules có l3mdev hoặc policy khác
ip rule show
```

Nếu version không hỗ trợ cú pháp, tham khảo help/man của chính công cụ trong môi trường được quyền thay vì tự sửa config. Không dùng `ip route get DEST` từ default VRF rồi nói app trong VRF blue cũng đi đường đó.

### 22.1. VRF không đồng nghĩa proxy hoặc namespace

VRF chủ yếu thay ngữ cảnh route/L3, network namespace cô lập nhiều thành phần network stack hơn, còn HTTP proxy tạo các connection riêng. Chúng có thể cùng tồn tại, nhưng không thay thế nhau trong sơ đồ chẩn đoán.

## 23. Network namespace: host route khác container route

Một ứng dụng chạy trong container/pod có thể thấy:

```text
Inside container/pod:
  eth0 10.244.3.17/24
  default via 10.244.3.1 dev eth0

Host/node:
  eth0 192.0.2.10/24
  default via 192.0.2.1 dev eth0

CNI/host routing:
  Pod -> veth -> bridge/overlay/egress gateway -> SNAT
```

Nếu operator chạy `ip route get` trên **host**, route lookup không đại diện lookup xảy ra **trong pod namespace**.

### 23.1. Lệnh chỉ đọc vào namespace được cấp quyền

Nếu có named namespace do owner quản lý:

```bash
# Chỉ đọc route/rule trong named network namespace đã tồn tại
ip netns exec appns ip -br addr
ip netns exec appns ip -4 rule show
ip netns exec appns ip -4 route show table all
ip netns exec appns ip -4 route get 203.0.113.50
```

Với network namespace của process có PID cụ thể, quản trị viên có thể dùng `nsenter -t PID -n ...` **khi được phép**, nhưng không nên tự truy tìm PID của người dùng khác hoặc vào namespace nhạy cảm. Ví dụ cho phép:

```bash
# PID=12345 chỉ là ví dụ; có thể cần quyền admin
sudo nsenter -t 12345 -n ip -4 route get 203.0.113.50
```

Lệnh `nsenter` với `ip route get` là quan sát route trong namespace khác; nó không đổi route, nhưng **quyền truy cập namespace** vẫn phải được phê duyệt.

### 23.2. Pod policy không chỉ là Linux routing

Kubernetes NetworkPolicy/CNI, eBPF/tc/XDP, sidecar, cloud security group hoặc service mesh có thể chặn hoặc chuyển hướng traffic **sau route lookup**. Vì vậy kết quả pod `ip route get ... dev eth0` không chứng minh packet qua CNI/firewall hay reach đích.

Một debug pod có labels/service account khác ứng dụng có thể chịu policy khác; test đúng workload/namespace hoặc ghi rõ chỉ là đối chứng.

## 24. VPN split tunnel: route và rule thay đổi khi kết nối VPN

VPN có thể cài:

- Route tới mạng private cụ thể qua tunnel.
- Default route riêng nếu full tunnel.
- Policy rules chọn table VPN theo destination, mark hoặc source.
- DNS split-horizon khiến hostname chọn private IP khác.
- MTU/PMTU cho tunnel, encapsulation, route metrics hoặc VRF.

Ví dụ:

```text
Before VPN:
  api.partner.example -> 203.0.113.50
  route -> eth0 via 192.0.2.1, src 192.0.2.10

With VPN:
  api.partner.example -> 10.90.0.50
  route -> tun0, src 10.8.0.12
```

Hai phép kiểm tra **khác IP đích**; việc route thay đổi không tự là lỗi.

### 24.1. Quy trình đối chiếu có kiểm soát

1. Xác nhận VPN state từ hệ thống/owner, không tắt VPN nếu policy bắt buộc.
2. Ghi DNS answer thực của process trong trạng thái đang lỗi.
3. Đọc `ip rule show` và `ip route show table all` **sau khi VPN kết nối**.
4. `ip route get` cho đúng IP được app chọn.
5. Xem source/interface được chọn, next-hop tunnel và MTU.
6. Đo socket/capture theo interface inner tunnel; ở outer interface chỉ thấy traffic encapsulated.
7. Nếu route đúng nhưng HTTP chậm hoặc timeout, tiếp tục kiểm tra NAT, ACL, PMTU, TCP/TLS, không mặc định sai policy route.

### 24.2. Full tunnel không nhất thiết bắt mọi gói qua VPN

Một số VPN có rule bypass có phê duyệt cho management traffic, local subnet hoặc emergency routes. `ip route show` chỉ có default route VPN chưa chắc mô tả đầy đủ nếu `ip rule`/fwmark còn điều kiện. Cần theo policy được phê duyệt; không tạo bypass để sửa một API.

## 25. Đường về bất đối xứng và policy source

Giả sử server có hai uplinks:

```text
Client 198.51.100.50 --> Server NIC-A 192.0.2.10
                                      |
                               Server reply route
                                      |
                                      +--> NIC-B 10.20.4.18 ? 
```

Nếu request đến qua NIC-A nhưng reply đi NIC-B với source không phù hợp chính sách firewall/NAT/ISP, bên client có thể không thấy SYN-ACK. Đây là một ví dụ **asymmetric routing**.

Để phân biệt:

- Đúng destination/local address mà client gọi là gì?
- Server socket/accept đã bind source/địa chỉ nào?
- Route lookup để trả về IP client **với source của socket server** là gì?
- `ip rule` có match source đó hoặc mark/VRF không?
- Capture ở cả NIC-A/NIC-B có thấy SYN-ACK không?
- Firewall stateful tại đường vào/ra có cho asymmetric flow không?
- Có SNAT/DNAT hoặc reverse proxy chuyển source/đích giữa chặng không?

Ví dụ tra cứu server gửi reply tới client:

```bash
# Giả định server nhận trên địa chỉ 192.0.2.10
ip -4 route get 198.51.100.50 from 192.0.2.10
```

Đây là mô phỏng reply route của server theo source, **không phải kết quả của firewall**. Muốn chốt, cần capture, socket local tuple và logs.

### 25.1. Chỉ so route một chiều là chưa đủ

Flow TCP cần cả hai chiều:

```text
Client SYN        -> Server
Client            <- Server SYN-ACK
Client ACK        -> Server
Application data  <-> Both directions
```

`ip route get SERVER` từ client chứng minh một chiều giả định. Server có thể trả qua đường khác; không thể suy toàn bộ return path chỉ từ FIB của client. Khi không có quyền vào server hoặc ISP, ghi rõ **chưa quan sát được chiều về**.

## 26. rp_filter: reverse-path filtering có thể làm gói bị drop

Linux IPv4 có cơ chế reverse path source validation thường được cấu hình bằng `rp_filter`. Khái quát:

| Giá trị | Ý nghĩa |
|---|---|
| `0` | Tắt kiểm tra reverse-path filtering theo chế độ này |
| `1` | Strict mode: đường quay về source IP được kỳ vọng phù hợp interface đến theo lookup |
| `2` | Loose mode: source được coi reachable qua ít nhất một interface theo lookup |

Đây là khái quát kỹ thuật; hiệu lực thực chịu cấu hình kernel và các điều kiện về policy routing/marks. Trên Linux, giá trị hiệu lực thường được lấy theo **giá trị lớn hơn giữa `conf/all` và `conf/interface`**.

### 26.1. Đọc cấu hình mà không sửa

```bash
# Read-only. Interface eth0 là ví dụ; thay theo máy thật.
sysctl net.ipv4.conf.all.rp_filter
sysctl net.ipv4.conf.eth0.rp_filter

# Với policy sử dụng marks trong reverse path lookup, kiểm tra cả:
sysctl net.ipv4.conf.all.src_valid_mark
sysctl net.ipv4.conf.eth0.src_valid_mark
```

Nếu `rp_filter=1` trong đường bất đối xứng, một gói inbound có thể bị reject vì reverse lookup không chọn interface mà nó đến. Nhưng chỉ thấy strict mode **chưa chứng minh** packet đã bị drop. Cần quan sát packet ở interface, counters/logs và reverse route policy tương ứng.

### 26.2. Vì sao PBR và rp_filter có thể tương tác khó?

Reverse-path validation có thể sử dụng policy routing và marks theo cấu hình, trong khi packet được nhận qua interface khác đường kernel chọn để quay về source. Nếu source-check thất bại, gói có thể không đến ứng dụng dù route forward có vẻ hợp lệ. Khi nghi vấn, đối chiếu packet và route theo **đúng mark/source/interface**; mọi thay đổi `rp_filter` phải được security/network owner duyệt vì có tác động chống spoofing.

**Không hướng dẫn tắt rp_filter làm cách chữa mặc định**. Cần sửa hướng route/chính sách một cách có kiểm soát, hiểu tradeoff security.

## 27. NAT/SNAT/DNAT: IP trong route get không nhất thiết là IP bên ngoài thấy

### 27.1. SNAT ở egress gateway

```text
Client:
  10.20.4.18:51000 -> 203.0.113.50:443

Route on client:
  via 10.20.4.1 dev eth1 src 10.20.4.18

Gateway after SNAT:
  198.51.100.20:45001 -> 203.0.113.50:443
```

Remote allowlist phải xét **public source sau NAT**, không phải `src` của route client. Một policy route chọn đúng `eth1` nhưng SNAT pool sai vẫn có thể khiến remote chặn.

### 27.2. DNAT làm IP lookup tại router khác đích gốc

Một gateway nhận packet tới virtual address `198.51.100.100:443`, sau DNAT có thể forward tới backend `10.90.0.20:8443`. Trên gateway, lookup forwarding xảy ra theo ngữ cảnh/điểm netfilter; route đến backend sau DNAT không nhất thiết giống lookup đến VIP trước DNAT.

Nếu kỹ thuật viên đo `ip route get VIP` rồi so `FORWARD` logs về backend, hai câu hỏi **khác destination ở thời điểm định tuyến**.

### 27.3. Conntrack và hai tuples

Ở NAT gateway, một connection có original/reply tuples và mappings. Đọc có giới hạn khi được phép:

```bash
# Chỉ đọc; có thể cần quyền, phải giới hạn source/destination/time
sudo conntrack -L -p tcp \
  --orig-src 10.20.4.18 \
  --orig-dst 203.0.113.50
```

`conntrack` giúp đối chiếu source/port trước-sau NAT, không thay thế `ip route`. Không xóa/flush conntrack để “thử lại” một lỗi chưa khoanh vùng.

## 28. Proxy bắt buộc: route client không phải route origin

Forward proxy là **hai đường/kết nối**:

```text
Client 10.20.4.18 -> Proxy 10.30.0.8:8080
Proxy public egress -> Origin 203.0.113.50:443
```

Trên client, lệnh đúng để xác định route socket tới proxy:

```bash
ip -4 route get 10.30.0.8
```

Lệnh `ip -4 route get 203.0.113.50` **không mô tả đường kết nối mà client thực sự mở** nếu ứng dụng kết nối proxy trước. Proxy có DNS, routing, NAT và source selection riêng. Cần đọc proxy upstream logs/counters và chạy route get **trên proxy** khi có quyền.

Nếu direct route tới origin FAIL nhưng proxy route PASS trong môi trường proxy-only, đó có thể là **chính sách bảo mật đúng thiết kế**, không phải lý do tạo direct default route.

### 28.1. Route đúng nhưng CONNECT 403/407 vẫn lỗi

- `407 Proxy Authentication Required`: xác thực proxy, không phải routing.
- CONNECT `403`: proxy policy destination/identity, không phải route iproute2 mặc định.
- CONNECT `200` nhưng TLS origin fail: CA/SNI/mTLS/proxy inspection, cần log TLS.
- Origin HTTP `403`: có thể IP allowlist/authz sau proxy.
  
**Không sửa route khi tầng cao đã báo lỗi rõ tại proxy/HTTP** trừ khi có bằng chứng route sai ở chặng upstream liên quan.

## 29. Rule theo UID, interface, port và giới hạn quan sát

Một số hệ thống có rule như:

```text
90:    from all uidrange 1001-1001 lookup 100
100:   from all fwmark 0x20/0xff lookup 200
200:   from all iif lan0 lookup 300
32766: from all lookup main
```

Điều cần hỏi:

- **UID thực của process** có thuộc khoảng được rule chọn không?
- App chạy dưới systemd service user, container user hay interactive shell?
- Mark có được đặt cho flow thật trước route lookup không?
- Rule `iif lan0` áp với forwarded traffic hay local process?
- Có L4 selectors trong bản kernel và có đúng port/protocol không?
- Có rule priority thấp hơn sẽ match trước và kết thúc lookup không?

Một kỹ thuật viên chạy `ip route get` bằng shell UID khác service có thể nhận kết quả khác. Không chốt rằng “mọi process trên host đi cùng route” khi RPDB có `uidrange`.

### 29.1. Quan sát UID/process mà không làm lộ dữ liệu

Khi có quyền:

```bash
# Socket local/remote, UID hoặc process tùy option/permission
ss -tanpe

# Kiểm tra process service bằng công cụ quản lý service đã cấp quyền
# Không đăng output chứa full command line/token lên ticket công khai.
```

Không tùy tiện attach debugger hoặc dump environment chứa secrets chỉ để biết service UID. Dùng process owner/systemd unit metadata và socket tuple từ nguồn tin cậy.

## 30. ECMP, marks và source port: vì sao hai request cùng hostname có đường khác

Nếu route/policy có ECMP hoặc multipath hash, source port khác nhau có thể chọn next hop khác nhau. Một lần `ip route get` mặc định **không đại diện cho mọi connection**, nhất là với hash theo 5-tuple.

Khi nghi “1 trong 5 request timeout”:

1. Lấy 5-tuples của các requests success/fail.
2. Đối chiếu destination A/AAAA, DNS TTL, proxy/edge.
3. Xem route tables/nexthop policy, hash behavior theo kernel/config.
4. Nếu hỗ trợ, dùng route get với source và L4 fields tương ứng.
5. Capture tại những egress interfaces có thể được chọn.
6. Kiểm tra NAT source/return path, upstream health và firewall.
7. Không gán mọi timeout cho ECMP nếu TLS/backend logs còn bất thường.

Kết quả thành công của một source port không chứng minh tất cả source ports thành công.

## 31. Lệnh đọc-only để ghép route với socket, firewall và packet

Bộ công cụ nên dùng **trong đúng namespace/VRF và với quyền thích hợp**:

```bash
# Interface/address
ip -br addr
ip -br link

# IPv4/IPv6 policy và routes
ip -4 rule show
ip -4 route show table all
ip -6 rule show
ip -6 route show table all

# Destination/source lookup
ip -4 route get 203.0.113.50
ip -4 route get 203.0.113.50 from 10.20.4.18

# Socket local addresses và peer
ss -tanp
ss -uanp

# Neighbor cache & interface stats
ip neigh show
ip -s link show dev eth1

# Kernel routing-related diagnostics nếu được phép
journalctl -k --since '2026-12-08 10:00:00' \
  --until '2026-12-08 10:10:00' --no-pager
```

Với firewall egress, lệnh xem ruleset tùy platform:

```bash
# Chỉ đọc, có thể chứa thông tin chính sách nhạy cảm
sudo nft -a list ruleset

# Nếu hệ thống dùng iptables hoặc compatibility layer
sudo iptables -S
sudo iptables -t nat -S
```

Không có nft/iptables rule trong host **không chứng minh** không có CNI/eBPF/cloud firewall/WAF hoặc proxy policy. Giới hạn truy cập và chia sẻ output theo owner.

### 31.1. Packet capture để xác nhận source thật khi cần

Trong bài toán routing, capture ở đúng egress interface có thể thấy IP source/port thực **trước NAT tại điểm đó**:

```bash
# Chỉ trong cửa sổ test được phép; giới hạn 100 gói và snaplen 128
sudo tcpdump -ni eth1 -tttt -s 128 -c 100 \
  'host 203.0.113.50 and tcp port 443'
```

Capture không tự chứng minh packet tới remote; nguồn ở WAN sau SNAT có thể khác. Nếu no packets, cần kiểm tra interface/BPF/time window, proxy, namespace hoặc packet drop trước NIC. Không thấy gói **không tự là bằng chứng app không gửi**.

### 31.2. Đọc socket thực khi đang kết nối

Trong output `ss -tanp`:

```text
ESTAB  0  0  10.20.4.18:52000  203.0.113.50:443
```

Local tuple `10.20.4.18:52000` là nguồn socket trước gateway NAT (trong namespace đang xem). Nếu output chỉ là `SYN-SENT` hoặc không thấy connection, cần xem thời điểm/duration: socket ngắn có thể biến mất trước snapshot.

**Không đổi route theo một socket cũ đã đóng** mà không biết request ID/timestamp.

## 32. Phân biệt lỗi routing với lỗi DNS, TCP, TLS và HTTP

| Triệu chứng | Route/source có thể liên quan? | Dữ liệu bổ sung |
|---|---|---|
| DNS timeout từ resolver cụ thể | Có — route tới resolver, interface/source | DNS server thật, UDP/TCP 53 hoặc DoH |
| `Network is unreachable` | Có — lookup không tìm route hợp lệ | `ip route get`, `ip rule`, table selected |
| `No route to host` | Có thể — route/prohibit/neighbor/ICMP | Neighbor, route type, packet/log |
| SYN-SENT lặp lại, không SYN-ACK | Có thể — source allowlist/return path | Capture hai phía, firewall/NAT |
| TCP refused nhanh | Route có thể tốt; listener/RST cần xem | Source RST, service listener |
| TLS certificate verify failed | Thường không phải route, nhưng chọn sai endpoint/IP cũng có thể | SNI, cert chain, DNS/remote IP |
| Proxy CONNECT 403/407 | Route tới proxy có thể tốt; auth/policy fail | Proxy access log |
| HTTP 403 từ origin | TCP/TLS đã tới origin; authz/allowlist có thể sai source public | Request ID, remote logs, NAT |
| HTTP 502/504 từ gateway | Có thể upstream route hoặc backend | Proxy upstream connect/TLS/timeouts |
| Chỉ IPv6 thất bại | Có thể IPv6 route/source/rp_filter/ACL | `ip -6 rule/get`, v6 capture |
| Chỉ một pod lỗi | Có thể namespace/CNI/source policy | Pod labels, CNI logs, namespace route |
| Băng thông thấp nhưng route đúng | Route không nói throughput | RTT/loss, QoS, CPU, iperf3, app timing |

Một route “đúng theo thiết kế” **không phủ định** sự cố mạng ở bước kế tiếp; nhưng nếu TLS đã verify và server trả 403 authz với request ID, cũng không nên mở route mới vô cớ.

## 33. Quy trình chẩn đoán mười bước

### Bước 1 — Chọn request lỗi và đích thật

Ghi source host/process/pod, hostname, IP đích thực, IP family, port, giao thức, request ID và timestamp. Nếu đi proxy, ghi IP proxy chứ không chỉ URL origin.

### Bước 2 — Xác định network namespace/VRF

Service local, container, pod, VRF hay VPN sandbox? Chạy `ip route`/`ip rule` ở **đúng ngữ cảnh**, không lấy host route làm đại diện.

### Bước 3 — Xác minh địa chỉ source hiện có

`ip -br addr`, xem IP/mask, interface state, multiple addresses, IPv6 tentative/deprecated, service bind configuration.

### Bước 4 — Xem RPDB trước khi kết luận default route

`ip -4 rule show` hoặc `ip -6 rule show`. Ghi priority, selectors, table/action, mark/uid/l3mdev và những điều kiện mà packet thật đáp ứng.

### Bước 5 — Xem bảng route có thể được tra

`ip route show table all`, riêng table `local`, `main` và table được rule tham chiếu. Trong bảng xem prefix/metric/next hop/src, route type.

### Bước 6 — Thực hiện route lookup có đối chứng

`ip route get DEST` trước, sau đó `ip route get DEST from SRC`; chỉ thử mark/iif/oif/VRF khi có bằng chứng flow mang điều kiện đó. Ghi rõ **đề bài giả định** và kết quả của từng lần.

### Bước 7 — Xác minh source và egress thực tế

`ss`, app logs và nếu cần, bounded `tcpdump` tại egress. Nếu NAT/proxy, ghi source thực tại mỗi chặng và public source mà partner thấy.

### Bước 8 — Kiểm tra đường về và các policy chặn

Neighbor/NDP, firewall, rp_filter, stateful ACL, SNAT/conntrack, ICMP, partner allowlist. Nếu SYN ra mà reply không về, phải lấy evidence từ hai phía ranh giới.

### Bước 9 — Phân biệt lỗi tầng cao

Nếu TCP/TLS đi được, đọc TLS verify/SNI, HTTP status, gRPC status, proxy 403/407, request ID và backend logs. Không nới route/firewall khi root cause là app authz.

### Bước 10 — Kết luận và xác minh có kiểm soát

Báo điều đã chứng minh, giả thuyết còn lại, owner, rủi ro và cách xác minh sau sửa. Thay đổi PBR/route/VRF/rp_filter cần change control và rollback plan; không tự chỉnh trên production.

## 34. Các sai lầm phổ biến khi dùng ip route và ip rule

| Sai lầm | Vì sao sai | Cách làm đúng |
|---|---|---|
| “ip route show có default eth0 nên mọi gói đi eth0” | RPDB có thể chọn table khác | Xem `ip rule` và route của từng bảng |
| “route get có src X nghĩa app dùng X” | App có thể bind, dùng VRF/namespace/mark | Xem `ss`/capture/app config |
| “rule from X chắc áp mọi app trên NIC có IP X” | Local flow chưa bind source có thể không match | So lookup with/without `from`, xác minh socket |
| “metric 100 là đường nhanh hơn metric 200” | Metric không có đơn vị tốc độ/độ trễ | Hiểu chọn route trong table, đo performance riêng |
| “route default thắng route /24” | Longest-prefix match trong bảng | Xem route cụ thể nhất |
| “bảng default là route default” | Tên bảng khác prefix 0/0 | Phân biệt `lookup default` và `default via` |
| “chỉ cần ip route show, không cần ip rule” | Mất policy source/fwmark/uid/VRF | Xem cả rules và tables |
| “route get chứng minh port 443 mở” | Không tạo TLS/TCP request thật | Socket, capture, firewall, curl/log |
| “source trong route get là public egress IP” | NAT/proxy có thể đổi IP/port | Xem gateway/partner logs |
| “rule mark mô phỏng nên app có mark đó” | `route get mark` chỉ nhập giả định | Xác minh mark source/hook |
| “route host đúng nên pod đúng” | Namespace/CNI/mesh riêng | Chạy trong context app thật |
| “IPv4 OK nên IPv6 OK” | Rules/addresses/routes khác nhau | Đo family thực |
| “iif là interface gói local gửi ra” | iif là interface incoming trong lookup | Phân biệt iif/oif và local/forward |
| “route get một lần đại diện mọi ECMP flows” | Hash theo tuple/mark | Quan sát từng flow, nexthops |
| “SYN ra nên remote chắc nhận” | Drop/NAT/return path khác | Capture hai phía, remote logs |
| “rp_filter=1 tự chứng minh drop” | Cần reverse lookup/packet evidence | Ghép route, counters, timestamps |
| “Không có route nên thêm default gateway ngay” | Có thể policy chủ động chặn | Phê duyệt bởi owner sau chẩn đoán |

## 35. Ma trận giả thuyết và phép thử có đối chứng

| Giả thuyết | Dự đoán nếu đúng | Phép thử/đối chứng đọc-only | Điều sẽ bác bỏ hoặc làm yếu |
|---|---|---|---|
| Sai source chọn tự động | `route get DEST` src khác yêu cầu | `route get DEST from SRC`, socket | Socket dùng source đúng và WAN captures phù hợp |
| PBR from không khớp local app | Unbound lookup vào main, bound source vào table 100 | So hai route get, app bind/log | App thực bind và rule đã match |
| Fwmark chọn table riêng | route get mark 0x1 khác không mark | RPDB + mark provenance + capture | Flow không có mark đó |
| Wrong VRF/namespace | Host route khác pod/VRF route | `ip netns exec` hoặc `ip route get vrf` | Cả hai context thật cùng output |
| Return path bất đối xứng | SYN vào NIC-A, SYN-ACK ra NIC-B | server-side captures, route get from local IP | Reply cùng đường đúng và reach client |
| rp_filter drop | Packet vào NIC, mất trước socket, strict mode | sysctl, reverse lookup, counters | Packet tới socket/app và không bị drop |
| SNAT public IP sai | Partner deny source public, route host vẫn OK | conntrack/gateway/remote logs | Partner đã thấy IP allowlist và TLS/HTTP khác lỗi |
| Proxy bắt buộc | App local socket tới proxy, không tới origin | `ss`, proxy config/logs | App thật dùng direct hợp lệ |
| IPv6 thiếu route | IPv4 lookup OK, IPv6 unreachable | `ip -6 rule/get`, A/AAAA | IPv6 route đúng và reply thành công |
| ECMP một next hop lỗi | Fails correlate hash/nexthop | 5-tuple capture, ECMP table | Tất cả next hops cùng pass/fail |
| Route đúng nhưng firewall drop | SYN đi ra, không có reply, ACL deny | bounded capture/counters | Lỗi phát ở TLS/authz với HTTP response |
| DNS split-horizon | Hostname trả private vs public IP | resolver/path output | Process dùng cùng IP đúng |
| Route type prohibit | FIB trả administrative reject | `ip route get`, table/rule type | Lookup hợp lệ, lỗi nằm ở chặng sau |

Không dùng một lệnh để “chứng minh” mọi giả thuyết. Phép thử đủ mạnh phải có dự đoán cụ thể và bằng chứng phân biệt.

## 36. Ca thực hành A — main default ở eth0 nhưng app cần đi eth1

### Triệu chứng

Một ứng dụng trên máy hai NIC gọi API đối tác bị timeout. Bảng `main` có default qua `eth0`, bảng `100` default qua `eth1` và RPDB có rule source.

```text
ip -4 rule show:
  0:     from all lookup local
  100:   from 10.20.4.0/24 lookup 100
  32766: from all lookup main

ip route get 203.0.113.50:
  203.0.113.50 via 192.0.2.1 dev eth0 src 192.0.2.10

ip route get 203.0.113.50 from 10.20.4.18:
  203.0.113.50 from 10.20.4.18 via 10.20.4.1 dev eth1
```

### Phân tích

Hai lookup khác nhau vì `from` là **thuộc tính được nhập vào**. Có thể service chưa bind `10.20.4.18`, nên thực đi eth0. Nhưng không đủ chứng cứ chỉ từ lookup.

### Xác minh

Đọc local address của socket bằng `ss -tanp` khi request chạy; capture có giới hạn ở `eth0`/`eth1`; đối chiếu source IP mà đối tác cho phép. Nếu app chưa bind, chủ ứng dụng/Network owner phải quyết định cách đặt source/route đúng thiết kế, không tự đổi default route cả máy.

## 37. Ca thực hành B — rule priority thấp hơn số nhưng quyết định cao hơn

### Dữ liệu

```text
100: from 10.20.4.0/24 lookup 100
200: from all lookup 200
32766: from all lookup main

table 100: default via 10.20.4.1 dev eth1
table 200: default via 192.0.2.1 dev eth0
```

Một người thấy `table 200` có metric 10, `table 100` có metric 200 nên nghĩ table 200 thắng.

### Phân tích

Rule **priority 100** được xét trước priority 200. Khi source match 10.20.4/24 và table 100 trả route hợp lệ, không so metric của hai bảng như một danh sách chung.

### Kết luận

Đọc thứ tự rules, điều kiện match và route trong bảng được chọn. Metric là thuộc tính route, **không thay priority của RPDB**.

## 38. Ca thực hành C — rule match nhưng table không có route

### Dữ liệu

```text
100: from 10.20.4.0/24 lookup 100
32766: from all lookup main

table 100:
  10.90.0.0/16 via 10.20.4.1 dev eth1

table main:
  default via 192.0.2.1 dev eth0
```

Flow `10.20.4.18 → 203.0.113.50` match rule 100, nhưng table 100 không có route tới 203.0.113.50.

### Phân tích

Khi lookup table 100 không tìm route kết thúc phù hợp, RPDB có thể tiếp tục và chọn default ở `main`. Vì vậy “rule match” khác “bảng đó đã định tuyến gói”.

### Bằng chứng

`ip route get 203.0.113.50 from 10.20.4.18` và đọc đầy đủ các bảng; không kết luận từ rule line đơn độc.

## 39. Ca thực hành D — source IP sau SNAT không giống route get

### Triệu chứng

Host `10.20.4.18` có `ip route get` trả `src 10.20.4.18` nhưng partner log ghi source `198.51.100.20` và từ chối vì allowlist chỉ có `198.51.100.10`.

### Phân tích

Gateway egress đã SNAT source private thành public address khác. Route get trên client **không thể tự báo public source sau gateway**.

### Xác minh

Từ đúng connection tuple, đọc NAT/conntrack hoặc egress firewall logs, request ID remote và public source; nếu public IP không đúng thiết kế, mở yêu cầu change đúng owner. Không yêu cầu partner allowlist IP private hoặc đổi client route tùy tiện.

## 40. Ca thực hành E — DNS trả AAAA, route IPv6 khác IPv4

### Dữ liệu

```text
api.partner.example:
  A    203.0.113.50
  AAAA 2001:db8:50::50

IPv4 ip route get: via eth1, src 10.20.4.18
IPv6 ip route get: network unreachable
```

### Phân tích

App có thể chọn IPv6, bị lỗi trước khi TCP; kỹ thuật viên chỉ nhìn IPv4 route nên không thấy khác biệt.

### Xác minh

Ghi resolved/remote IP thực, `ip -6 route show table all`, `ip -6 rule show`, `ip -6 route get`, IPv6 addresses. Nếu policy chỉ hỗ trợ IPv4, xử lý ở owner ứng dụng/DNS/network theo kiến trúc; không xóa AAAA hay tắt IPv6 toàn hệ thống làm cách thử mặc định.

## 41. Ca thực hành F — pod route khác node host

### Triệu chứng

Node Kubernetes có default qua `eth0`, pod có default qua `eth0` của namespace pod nhưng thực ra nó là veth; CNI egress gateway policy có thể định tuyến sau đó. Operator chạy `ip route get` trên node và nói pod luôn gửi từ IP node.

### Phân tích

Node và pod là **hai network namespaces**, còn CNI có thể áp SNAT/overlay/egress gateway. Một cách gọi interface `eth0` trùng tên không có nghĩa là cùng NIC/route.

### Xác minh

Trong scope được cấp phép, chạy route/rule trong namespace pod, ghi pod IP, veth/sidecar, CNI policy và NAT mapping; kiểm tra public egress IP ở chặng cuối. Không suy từ host IP hoặc debug pod có labels khác ứng dụng.

## 42. Ca thực hành G — fwmark 0x1 mới chọn VPN

### Dữ liệu

```text
110: from all fwmark 0x1 lookup 200

ip route get 203.0.113.50:
  via 192.0.2.1 dev eth0 src 192.0.2.10

ip route get 203.0.113.50 mark 0x1:
  via 10.20.4.1 dev tun0 src 10.8.0.12
```

### Phân tích

Lookup có mark và không mark khác nhau; nhưng điều này **chưa chứng minh** request HTTPS thật được đánh mark 0x1.

### Xác minh

Tìm rule/hook/owner tạo mark, điều kiện service UID/port và thời điểm mark có hiệu lực; đối chiếu actual socket/egress capture và logs. Không tự thay firewall mark để test.

## 43. Ca thực hành H — SYN-ACK đi sai interface trên server đa NIC

### Triệu chứng

TCP SYN đến server qua NIC-A, server trả SYN-ACK qua NIC-B; client timeout. Server `ip route get CLIENT from SERVER_IP` trả egress NIC-B theo policy source.

### Phân tích

Đường về bất đối xứng có thể gặp ACL/stateful firewall, upstream anti-spoofing, NAT hoặc routing vấn đề. Tuy nhiên một đường bất đối xứng không **tự động** là lỗi nếu các thiết bị được thiết kế chấp nhận.

### Xác minh

Capture client/server/gateway cả hai hướng, đối chiếu TCP tuple, route/rule/mark, firewall counters, source IP sau NAT. Chỉ kết luận drop ở ranh giới khi thấy packet tới một bên nhưng không rời bên kia trong điều kiện capture đáng tin.

## 44. Ca thực hành I — rp_filter strict gặp asymmetric route

### Dữ liệu

Linux router nhận packet trên `eth1` nhưng reverse lookup tới source client chọn `eth0`; cấu hình `rp_filter=1` hiệu lực.

### Phân tích

Có nguy cơ source validation ở strict mode drop packet. Nhưng sự hiện diện cấu hình không chứng minh **gói cụ thể** bị drop; cần correlate counters/packet capture và policy route theo điều kiện thực.

### Xử lý

Owner kiểm tra kiến trúc đường về, mark/src_valid_mark và quy tắc bảo vệ chống giả mạo. **Không tắt rp_filter hàng loạt** chỉ vì một packet không tới socket.

## 45. Ca thực hành J — route get origin IP vô nghĩa khi dùng proxy

### Triệu chứng

Ứng dụng có `HTTPS_PROXY=http://10.30.0.8:8080`. Kỹ thuật viên thấy `ip route get 203.0.113.50` không có route nhưng ứng dụng đôi khi vẫn nhận HTTP 200 từ origin.

### Giải thích

Ứng dụng **không kết nối trực tiếp tới origin**. Socket local đến `10.30.0.8:8080`; proxy tạo connection upstream, có route/DNS/NAT riêng. Client route tới origin có thể không dùng và bị chặn đúng policy.

### Xác minh

Xem proxy mode thật của process, `ss` với destination proxy, `ip route get 10.30.0.8` và proxy upstream logs. Không bỏ proxy làm cách sửa.

## 46. Ca thực hành K — nhiều source ports chọn những ECMP nexthop khác

### Dữ liệu

Một API lỗi khoảng 1/4 số kết nối. Các flow thất bại đều được hash tới next hop B, còn flow thành công tới A. Cùng destination IP, nhưng source port khác.

### Phân tích

ECMP có thể phân luồng theo hash; vấn đề ở một next hop/link/allowlist tạo lỗi gián đoạn. Một `ip route get DEST` không thể đại diện cho tất cả flows.

### Phép thử

Ghi exact 5-tuples, route/nexthops, capture và counters tại từng path, output `ip route get` với L4 fields nếu hỗ trợ. Sau owner sửa B, thử nhiều connections có source ports thay đổi, không chỉ một request thành công.

## 47. Ca thực hành L — route đúng, nhưng TLS certificate sai

### Bằng chứng

`ip route get 203.0.113.50` cho route qua VPN và source mong đợi; TCP handshake thành công. Client `curl` báo certificate hostname mismatch; server gửi chứng thư của vhost khác.

### Phân tích

Route lookup không kiểm chứng TLS identity. Có thể DNS/SNI/hostname, reverse proxy hoặc cấu hình cert sai, nhưng không có dấu hiệu cần tạo route khác chỉ từ TLS error.

### Kết luận

Kiểm tra hostname, SNI, certificate SAN/chain, ALPN và proxy ingress logs; không dùng `curl -k` để gọi đây là “sửa xong” và không chỉnh route khi chưa có bằng chứng route sai.

## 48. Ca thực hành M — route type unreachable chặn đích cụ thể

### Dữ liệu

```text
table 100:
  unreachable 203.0.113.0/24
  default via 10.20.4.1 dev eth1
```

Client source thuộc rule tra table 100, TCP đến `203.0.113.50` báo lỗi nhanh thay vì timeout.

### Phân tích

Route `unreachable` cụ thể hơn default nên lookup có thể kết thúc bằng lỗi. Đây có thể là **policy bảo mật cố ý**; khác với gateway không có đường.

### Xử lý

Ghi route type, table/rule, owner và lý do policy; không tự xóa `unreachable` hoặc “tạm mở” mạng để kiểm tra.

## 49. Ca thực hành N — uidrange cho service khác shell

### Dữ liệu

Shell kỹ thuật viên UID 1000 chạy `ip route get` ra `eth0`; systemd service UID 1001 thật sự đi đường `eth1` do rule `uidrange 1001-1001 lookup 100`.

### Phân tích

Tra cứu bằng user context khác có thể không giống lookup của service. Route get mô phỏng với UID hiện hành hoặc tham số context tùy công cụ, nhưng không tự xác nhận service identity/mark/socket.

### Kiểm chứng

Đọc `ip rule`, unit/service metadata, socket/local address và capture egress. Tránh chạy test bằng account admin rồi coi là chứng minh behavior của daemon.

## 50. Mẫu biên bản chẩn đoán tuyến và địa chỉ nguồn

```text
Incident: HTTPS request from app-vpn-worker times out
Window: 2026-12-08T10:05:00+07:00 .. 10:15:00+07:00
Source context:
  Linux worker app-vpn-worker-07
  namespace: host (verified)
  UID/process: service account confirmed; secrets not logged
Target:
  hostname api.partner.example
  resolved IPv4 used by process 203.0.113.50
  TCP destination port 443
Network:
  eth0 192.0.2.10/24
  eth1 10.20.4.18/24
RPDB:
  priority 100 from 10.20.4.0/24 lookup 100
  priority 32766 from all lookup main
Table main:
  default via 192.0.2.1 dev eth0
Table 100:
  default via 10.20.4.1 dev eth1 src 10.20.4.18
Lookup without source:
  ip route get 203.0.113.50
  -> via 192.0.2.1 dev eth0 src 192.0.2.10
Lookup with source:
  ip route get 203.0.113.50 from 10.20.4.18
  -> via 10.20.4.1 dev eth1
Actual app socket:
  local=192.0.2.10:52000; remote=203.0.113.50:443
Packet evidence:
  bounded capture sees SYN on eth0, no matching SYN on eth1
  gateway/remote evidence not yet available
Assessment:
  Local application uses source/address path through main route,
  inconsistent with design expecting VPN source 10.20.4.18
Not yet proved:
  Whether firewall/remote will accept VPN route after correction
Owner:
  App/network team; review binding/policy design and change control
Verification:
  Recheck source socket, route lookup with actual attributes,
  two-sided packet path, TCP/TLS verification, HTTP status
Security:
  No route/fwmark/rp_filter modification performed during diagnosis
```

Mẫu chỉ là tình huống **giả định**, không phải log thật. Nếu chưa nhìn thấy actual socket/capture, ghi `UNKNOWN` thay vì tự suy from rule đã áp.

## 51. Bài tập tự luyện có đáp án

### Bài 1 — ip route show khác ip rule show thế nào?

**Đáp án:** `ip route show` thường in các entry trong bảng route mặc định (thường `main`); `ip rule show` in thứ tự selector/action của RPDB, quyết định bảng nào được thử. Muốn chẩn đoán policy phải xem **cả rules lẫn route trong bảng liên quan**.

### Bài 2 — `src` trong output route là public IP sau NAT?

**Đáp án:** Không mặc định. `src` là nguồn ưu tiên/được chọn cho lookup tại host. Public source cuối cùng có thể đổi tại SNAT gateway/proxy; phải đối chiếu NAT/remote logs.

### Bài 3 — Hai route get khác nhau khi thêm from

**Đề:** `route get DEST` đi eth0, `route get DEST from 10.20.4.18` đi eth1.

**Đáp án:** Source IP là input phân biệt path qua policy routing. Không kết luận app dùng eth1 nếu chưa xác minh app đã bind/chọn 10.20.4.18 hoặc forwarded packet có source đó.

### Bài 4 — Rule 100 và rule 200, rule nào xét trước?

**Đáp án:** Rule có **priority số nhỏ hơn** (100) thường được xét trước. Không so route metric 100/200 để đổi thứ tự rule.

### Bài 5 — Một rule match nhưng bảng không có default route

**Đáp án:** Nếu lookup không tạo kết quả kết thúc, RPDB có thể đi rule tiếp theo và chọn route ở bảng khác. Cần xem table entry, route types và `ip route get` thật.

### Bài 6 — Trong table 100 có route /32 và /0 đến cùng đích

**Đáp án:** Route cụ thể hơn `/32` thường được chọn trong bảng cho đích đó. Rule chọn bảng trước, rồi prefix selection; không so các route ở mọi bảng như một tập chung.

### Bài 7 — Bảng default và route default giống nhau không?

**Đáp án:** Không. `lookup default` tra một bảng có tên `default`; `default via ...` là route prefix 0/0 có thể nằm ở `main`, table 100 hoặc bảng khác.

### Bài 8 — Metric 100 nghĩa latency 100 ms?

**Đáp án:** Sai. Route metric là giá trị ưu tiên chọn route, không mang đơn vị thời gian/băng thông. Muốn đo RTT/throughput phải dùng phép đo mạng độc lập.

### Bài 9 — `ip route get DEST mark 0x1` đã đánh mark cho app?

**Đáp án:** Không. Nó chỉ mô phỏng lookup khi flow **đã có mark**. Cần xác nhận source của mark, mask và timing trong real packet path.

### Bài 10 — `ip route get DEST iif lan0` là local app gửi qua lan0?

**Đáp án:** Không. `iif` biểu diễn interface **gói đi vào**, đặc biệt cho forwarding path. Local-originated socket cần mô hình khác; không nhầm iif với oif.

### Bài 11 — `ip route get DEST` có gửi TCP SYN?

**Đáp án:** Không. Nó hỏi kernel route lookup, không chứng minh gateway reachable, port mở, TLS/HTTP thành công.

### Bài 12 — Route IPv4 OK nhưng app vẫn lỗi khi hostname có AAAA

**Đáp án:** Kiểm tra IP thực app chọn, `ip -6 rule`, `ip -6 route get`, IPv6 source/ACL/PMTU và listener. IPv4 route không chứng minh IPv6 hoạt động.

### Bài 13 — Host ip route get và pod ip route get có thể khác không?

**Đáp án:** Có. Mỗi network namespace có routes, rules, interfaces và addresses riêng; CNI/sidecar/egress gateway có thể làm flow thay đổi ở chặng sau. Phải quan sát đúng namespace.

### Bài 14 — VRF blue có route nhưng host default VRF không

**Đáp án:** Ứng dụng trong VRF blue có thể dùng đường khác process ở default VRF. Kiểm tra `ip route show vrf blue` và lookup VRF theo công cụ hỗ trợ; xác minh app có thật chạy/bind trong VRF đó.

### Bài 15 — Tại sao route source của forwarded packet khác preferred source?

**Đáp án:** Router thường giữ IP source của packet client khi forward; `src` route phục vụ ưu tiên nguồn cho packet do router tạo. Chỉ NAT/processing tương ứng mới thay source forwarding.

### Bài 16 — `unreachable 203.0.113.0/24` cùng default route trong bảng

**Đáp án:** Route unreachable cụ thể hơn có thể từ chối đích trong /24, dù default tồn tại. Không xóa rule trước khi biết đây là policy có chủ ý.

### Bài 17 — SNAT khiến partner thấy public IP khác

**Đáp án:** `ip route get` trên client cho private source/route tại client. Xem NAT/conntrack/egress logs để biết public source sau NAT, rồi đối chiếu allowlist/return path.

### Bài 18 — HTTPS proxy bật, cần route get IP origin tại client?

**Đáp án:** Điều cần xem đầu tiên là route tới **proxy IP**, vì client mở socket tới proxy; proxy tự kết nối origin. `route get origin` ở client có thể không liên quan đường request thật.

### Bài 19 — Một source port success, port khác timeout trên ECMP

**Đáp án:** ECMP/hash/policy có thể thay next hop theo tuple. Ghi 5-tuple, route/nexthops, capture và log từng đường; không suy từ một route get mặc định.

### Bài 20 — Kiểm tra strict rp_filter bằng lệnh nào?

**Đáp án:** Dùng `sysctl net.ipv4.conf.all.rp_filter` và `sysctl net.ipv4.conf.IFACE.rp_filter` (và `src_valid_mark` nếu mark liên quan), **chỉ đọc**. Kết luận drop cần packet/counters/reverse lookup; không tắt rp_filter mặc định.

### Bài 21 — `ss` không thấy socket, có nghĩa app không gọi?

**Đáp án:** Không chắc. Socket có thể ngắn, đã đóng, nằm ở namespace khác hoặc thiếu quyền process info. Ghép app logs, request ID, timing và bounded capture.

### Bài 22 — Route get đúng nhưng TCP SYN retransmit

**Đáp án:** Có thể firewall, NAT, neighbor, return path, remote listener hoặc route ở chặng khác. Capture tại egress và phía ranh giới, đối chiếu firewall/remote logs; route lookup không đo connectivity.

### Bài 23 — Có nên `ip route flush cache` để “làm mới” trong lúc chẩn đoán?

**Đáp án:** Không tự ý. Đó không phải lệnh đọc-only, có thể tác động trạng thái/bằng chứng. Trước hết xem `ip route get`, `ip rule`, bảng route, counters và owner của policy.

### Bài 24 — Một service UID 1001 đi table 100, shell UID 1000 đi main

**Đáp án:** Rule `uidrange` hoặc policy theo process có thể gây khác biệt. Phải quan sát service thực, không lấy kết quả lookup của shell admin làm nguồn tuyệt đối.

### Bài 25 — Khi nào đủ cơ sở nói “root cause là policy routing”?

**Đáp án:** Khi có chuỗi bằng chứng: rule/table selector cụ thể + thuộc tính thực flow + route/source thực được chọn không phù hợp thiết kế + packet/log xác nhận lỗi ở ranh giới đó + đối chứng hoặc xác minh sau thay đổi được owner duyệt. Một lệnh `ip route show` không đủ.

## 52. Checklist trước khi báo nguyên nhân

- [ ] Ghi source process/pod/namespace/VRF, UID nếu liên quan, IP family, timestamp và request ID.
- [ ] Ghi hostname **và địa chỉ đích thực** ứng dụng chọn; xét A/AAAA/split DNS/proxy.
- [ ] Xem `ip -br addr`, interface/address state, source candidates.
- [ ] Đọc `ip -4 rule show` / `ip -6 rule show` trước khi chốt main default.
- [ ] Đọc `ip route show table all` và các bảng được RPDB tham chiếu.
- [ ] Phân biệt route default 0/0 với table tên `default`.
- [ ] Ghi rule priority, selector (from/to/fwmark/iif/uidrange/l3mdev) và điều kiện match thật.
- [ ] So `ip route get DEST` với `ip route get DEST from SRC` nếu nghi source-based routing.
- [ ] Không coi `src` route là bind của app hoặc public SNAT source.
- [ ] Với forwarded packet, mô phỏng `iif` đúng input interface và source gốc.
- [ ] Nếu có ECMP, xét 5-tuple/nexthops, không khái quát từ một lookup.
- [ ] Với VPN, ghi tunnel state, policy table, MTU, DNS và source/route sau khi kết nối.
- [ ] Với VRF/container, kiểm tra route/rule ở đúng context của app.
- [ ] Với IPv6, xét rule/route/source IPv6 độc lập IPv4.
- [ ] Với route special, nhận biết unreachable/prohibit/blackhole/throw, không sửa ngay.
- [ ] Ghép socket local address, egress capture, next-hop neighbor và firewall counters.
- [ ] Với NAT/proxy, tách source trước/sau dịch và hai connections riêng.
- [ ] Với asymmetric path, kiểm tra reply route và `rp_filter`/marks ở đúng host.
- [ ] Không coi route lookup có kết quả là DNS/TCP/TLS/HTTP đã thành công.
- [ ] Ghi rõ evidence, uncertainty, owner, phương án được phê duyệt và cách xác minh sau sửa.
- [ ] Không dùng lệnh sửa route/rule/rp_filter/firewall/conntrack khi nhiệm vụ chỉ là điều tra.

**Kết luận:** Để xác định Linux chọn **tuyến nào và nguồn IP nào**, không đủ xem `ip route show` rồi lấy default gateway làm câu trả lời. Hãy đọc `ip rule` theo priority để biết bảng route/hành động nào có thể áp dụng, xem entry và prefix/metric trong bảng đó, dùng `ip route get` với **đúng destination, source và các thuộc tính flow** để mô phỏng, rồi xác minh actual source/interface bằng socket và packet ở đúng namespace/VRF. Luôn phân biệt source được route gợi ý với source ứng dụng bind và public IP sau NAT/proxy; đừng bỏ qua IPv6, fwmark, ECMP hoặc đường reply. Đó là cách khoanh vùng lỗi định tuyến dựa trên bằng chứng, phù hợp tinh thần của module `NETWORK_TROUBLESHOOTING`.
