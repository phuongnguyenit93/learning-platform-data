# Đọc bảng định tuyến theo địa chỉ đích và quy tắc khớp prefix dài nhất

Khi một máy không truy cập được dịch vụ, một phản xạ thường gặp là nhìn thấy default gateway đúng rồi kết luận “định tuyến ổn”. Thực tế, bảng định tuyến có thể có nhiều tuyến chồng lấn; một tuyến cụ thể hơn có thể đưa **chỉ một dải IP** tới next hop sai dù default route vẫn hoàn toàn đúng. Ngoài ra, chính sách định tuyến, VRF, địa chỉ nguồn, NAT và đường phản hồi có thể khiến hai luồng tới cùng đích đi theo các hướng khác nhau.

Bài học thuộc chương **Định tuyến** của mô-đun **NETWORK_TROUBLESHOOTING**. Mục tiêu là đọc route theo đúng **địa chỉ IP đích và quy tắc khớp tiền tố dài nhất** (*longest prefix match — LPM*), xác nhận quyết định chuyển tiếp bằng lệnh phù hợp, rồi kết hợp DNS, IP, TCP, TLS, HTTP, gói tin và log để tìm nguyên nhân bằng bằng chứng trước khi sửa cấu hình.

## 1. Mục tiêu và phạm vi

Sau bài này, bạn có thể:

1. Đọc ký hiệu CIDR như `10.20.4.0/24`, xác định dải địa chỉ được bao phủ và kiểm tra IP đích có nằm trong prefix hay không.
2. Chọn route trúng một địa chỉ bằng **prefix dài nhất** giữa những route đủ điều kiện trong bảng định tuyến đang được tra cứu, thay vì chọn metric nhỏ nhất trên toàn bảng.
3. Phân biệt route trực tiếp, route qua next hop, default, host route, blackhole/unreachable và đường dự phòng; hiểu vai trò của RIB, FIB, metric, administrative distance và ECMP.
4. Dùng `ip route get`/`ip route show`, `ip rule`, `route print`/`Find-NetRoute` và lệnh router để xác định **đường được chọn cho một gói cụ thể**.
5. Kiểm tra quyết định ở **mỗi chiều** và từng hop, kể cả khi có policy routing, VRF, NAT hoặc load balancer.
6. Ghi lại giả thuyết, bằng chứng, tác động, phương án thay đổi và cách xác minh bằng phép thử DNS → IP/routing → TCP → TLS → HTTP.

**Phạm vi:** bài tập trung vào IPv4, có ví dụ IPv6 và các trường hợp chính sách định tuyến. Các lệnh trình bày là **lệnh đọc**; không tự thêm/xóa route trong môi trường đang phục vụ người dùng chỉ để kiểm tra giả thuyết.

## 2. Gói IP được quyết định chuyển tiếp như thế nào?

Một máy phát gói hoặc router nhận gói sẽ cần tìm cách đưa nó tới đích. Với forwarding IP thông thường, địa chỉ đích là đầu vào chính của quá trình tra cứu route:

~~~mermaid
flowchart TD
    A["Gói IP: nguồn S, đích D, giao thức và metadata"] --> B["Chọn ngữ cảnh tra cứu: local / policy / VRF / bảng"]
    B --> C["Các route đủ điều kiện trong bảng đã chọn"]
    C --> D["Tìm các prefix chứa D"]
    D --> E["Chọn prefix dài nhất trong các route phù hợp"]
    E --> F{"Có route khả dụng / hành động hợp lệ?"}
    F -- "Có" --> G["Chọn next hop / interface, xử lý ECMP nếu có"]
    F -- "Drop/reject/không có" --> H["Ghi nhận kết quả không chuyển tiếp"]
    G --> I["ARP/ND cho next hop nếu cần, L2 encapsulation, gửi ra interface"]
~~~

Sơ đồ là mô hình tổng quát để điều tra; cách một thiết bị thực thi lookup khác nhau theo hệ điều hành, ASIC, policy và kiến trúc control/data plane. Đặc biệt:

- **Route table** mô tả những đích nào có thể tới được qua gateway/interface nào; route không tự chứng minh đường phía sau gateway là hoạt động.
- **RIB** (*Routing Information Base*) chứa thông tin định tuyến mà control plane đã tiếp nhận/chọn theo chính sách. **FIB** (*Forwarding Information Base*) là dữ liệu mà data plane dùng chuyển tiếp; sự khác biệt RIB–FIB, route không được cài xuống phần cứng hoặc adjacency chưa phân giải có thể gây lỗi.
- **Connected route** có thể cho biết đích trên cùng subnet; lúc đó host thường cần ARP (IPv4) hoặc Neighbor Discovery (IPv6) để tìm MAC của **đích**. Với route `via gateway`, host thường ARP/ND **gateway**, không phải IP đích ở mạng xa.
- **Default route** chỉ là tuyến khớp khi không có prefix cụ thể hơn đang được áp dụng, không có đặc quyền “luôn được chọn”.
- **Policy routing** có thể chọn một bảng route khác dựa vào địa chỉ nguồn, ingress interface, fwmark, TOS hoặc VRF trước khi LPM trong bảng; không nên coi mọi máy chỉ có một bảng `main`.
- Router thực hiện quyết định chuyển tiếp theo hop. Chọn next hop đúng trên máy nguồn **không xác nhận** các router phía sau hay đường phản hồi cũng đúng.

## 3. CIDR và ý nghĩa của prefix length

### 3.1. Prefix là phần đầu của địa chỉ

IPv4 có 32 bit. Ký hiệu `A.B.C.D/N` nói rằng **N bit đầu** xác định prefix mạng, còn `32 - N` bit phía sau được dùng để biểu diễn những địa chỉ nằm trong prefix đó. Prefix càng dài, dải càng hẹp và càng cụ thể.

| CIDR | Netmask IPv4 | Số địa chỉ trong khối | Phạm vi minh họa |
| --- | --- | ---: | --- |
| `0.0.0.0/0` | `0.0.0.0` | Toàn bộ IPv4 | Default route |
| `10.0.0.0/8` | `255.0.0.0` | 16.777.216 | `10.0.0.0`–`10.255.255.255` |
| `10.20.0.0/16` | `255.255.0.0` | 65.536 | `10.20.0.0`–`10.20.255.255` |
| `10.20.4.0/24` | `255.255.255.0` | 256 | `10.20.4.0`–`10.20.4.255` |
| `10.20.4.128/25` | `255.255.255.128` | 128 | `10.20.4.128`–`10.20.4.255` |
| `10.20.4.192/26` | `255.255.255.192` | 64 | `10.20.4.192`–`10.20.4.255` |
| `10.20.4.201/32` | `255.255.255.255` | 1 | Chỉ `10.20.4.201` |

*Số địa chỉ trong khối* khác số host được phép dùng trong cấu hình mạng truyền thống. Bảng nhằm phân tích **route match**: ví dụ một route `/32` vẫn có nghĩa khi trỏ tới một IP đơn lẻ. Không áp dụng quy tắc trừ 2 host một cách máy móc cho mọi loại prefix, đặc biệt với link `/31` hoặc định tuyến host.

### 3.2. Tự kiểm tra /25 bằng phép toán bit

Giả sử đích là `10.20.4.201`, còn route ứng viên là `10.20.4.128/25`.

Octet cuối:

~~~text
201 thập phân = 11001001 nhị phân
128 thập phân = 10000000 nhị phân  (mask /25 tại octet cuối)
AND          = 10000000 nhị phân = 128

10.20.4.201 AND 255.255.255.128 = 10.20.4.128
=> Địa chỉ đích thuộc prefix 10.20.4.128/25.
~~~

Với `10.20.4.192/26`, mask octet cuối là `11000000` (192). `11001001 AND 11000000 = 11000000`, tức .192, nên đích cũng khớp `/26`. Nếu đồng thời có route `10.20.4.201/32`, nó là route cụ thể nhất cho đúng IP đó.

Một bài thực hành nhanh về subnet không tròn octet:

- `172.16.8.32/27` bao gồm `172.16.8.32` tới `172.16.8.63`.
- `172.16.8.64/27` bao gồm `172.16.8.64` tới `172.16.8.95`.
- `172.16.8.63` thuộc prefix đầu, không thuộc prefix sau.
- `172.16.8.64` là địa chỉ đầu của prefix sau.

Khi đọc route, đừng nhìn vài octet đầu giống nhau rồi kết luận chắc chắn khớp; hãy xét **đủ số bit của prefix**.

### 3.3. Tư duy “prefix chứa địa chỉ”, không phải “route có tên giống đích”

Một bảng route có thể không có dòng chứa chính xác IP `10.20.4.201` nhưng vẫn có route hợp lệ cho nó, chẳng hạn `10.20.4.192/26`. Ngược lại, có route `10.20.4.0/24` không có nghĩa mọi IP trong dải đều đang có host hoạt động hoặc nhận gói; route chỉ nói thiết bị **sẽ xử lý gói hướng tới dải đó bằng cách nào**.

Cần phân biệt:

- **Địa chỉ IP đích của gói**: ví dụ `10.20.4.201`.
- **Prefix của route**: ví dụ `10.20.4.192/26`.
- **Next hop**: ví dụ `192.0.2.5`, là router trung gian mà gói được gửi tới.
- **Outgoing interface**: ví dụ `eth0`, giao diện gửi khung.
- **Source IP được chọn**: ví dụ `192.0.2.10`, có thể ảnh hưởng chiều về hoặc policy.

## 4. Ví dụ chính: chọn route bằng khớp prefix dài nhất

Giả sử một máy Linux có IP `192.0.2.10/24` trên `eth0`. Bảng minh họa được tổng hợp như sau (các gateway được giả định reachable trên mạng `192.0.2.0/24`):

| Prefix | Next hop / hành động | Interface | Metric minh họa |
| --- | --- | --- | ---: |
| `192.0.2.0/24` | Connected, không qua gateway | `eth0` | 0 |
| `0.0.0.0/0` | `192.0.2.254` | `eth0` | 100 |
| `10.0.0.0/8` | `192.0.2.1` | `eth0` | 100 |
| `10.20.0.0/16` | `192.0.2.2` | `eth0` | 200 |
| `10.20.4.0/24` | `192.0.2.3` | `eth0` | 900 |
| `10.20.4.128/25` | `192.0.2.4` | `eth0` | 100 |
| `10.20.4.192/26` | `192.0.2.5` | `eth0` | 800 |
| `10.20.4.201/32` | `192.0.2.6` | `eth0` | 500 |

**Đây là bảng giả định để tính toán**, không phải hướng dẫn cài các route như vậy vào máy thật. Dải `192.0.2.0/24` được dành cho tài liệu, không phải next hop hoạt động trong Internet công cộng.

### 4.1. So từng địa chỉ đích

| Đích cần gửi | Các prefix phù hợp đáng chú ý | Route được chọn theo LPM | Vì sao |
| --- | --- | --- | --- |
| `10.20.4.201` | /8, /16, /24, /25, /26, **/32** | `10.20.4.201/32` qua `192.0.2.6` | /32 dài nhất. |
| `10.20.4.200` | /8, /16, /24, /25, **/26** | `10.20.4.192/26` qua `192.0.2.5` | /26 dài hơn /25. |
| `10.20.4.150` | /8, /16, /24, **/25** | `10.20.4.128/25` qua `192.0.2.4` | .150 nằm trong .128–.255 nhưng không trong .192–.255. |
| `10.20.4.120` | /8, /16, **/24** | `10.20.4.0/24` qua `192.0.2.3` | .120 không thuộc /25 bắt đầu tại .128. |
| `10.20.7.9` | /8, **/16** | `10.20.0.0/16` qua `192.0.2.2` | Khác subnet `10.20.4.0/24`. |
| `10.99.1.8` | **/8** | `10.0.0.0/8` qua `192.0.2.1` | Không thuộc `10.20.0.0/16`. |
| `203.0.113.80` | **/0** | Default qua `192.0.2.254` | Không có prefix cụ thể hơn trong bảng giả định. |
| `192.0.2.77` | **connected /24**, /0 | `192.0.2.0/24` trực tiếp trên `eth0` | Gửi trực tiếp trên link sau ARP cho đích. |

Ví dụ này minh họa một nguyên tắc quan trọng: **metric 900 của route /24 không làm nó thua route /16 metric 200 khi đích thuộc /24**. Khi cả hai route hợp lệ trong **cùng ngữ cảnh lookup**, prefix dài hơn quyết định trước việc so metric giữa các route *cùng prefix*.

### 4.2. Cách suy luận từng bước cho đích 10.20.4.200

1. Lấy **IP đích thực tế** của kết nối: `10.20.4.200`.
2. Liệt kê những prefix đủ điều kiện và chứa đích: `10.0.0.0/8`, `10.20.0.0/16`, `10.20.4.0/24`, `10.20.4.128/25`, `10.20.4.192/26`; tuyến `10.20.4.201/32` **không** chứa .200.
3. So độ dài: `26 > 25 > 24 > 16 > 8`.
4. Chọn `10.20.4.192/26`. Theo bảng, next hop là `192.0.2.5` và interface là `eth0`.
5. Xem next hop có reachable và ARP/neighbor resolution hoạt động không. Route chọn được không đảm bảo gói đã ra cổng hoặc tới đích.
6. Tiếp tục kiểm tra quyết định route ở router `192.0.2.5` và **đường phản hồi** nếu luồng vẫn timeout.

### 4.3. Thứ tự các dòng hiển thị không phải quy tắc ưu tiên

`ip route show`, `route print` và một số bảng điều khiển có thể hiển thị dòng theo thứ tự khác nhau. Chọn route theo **prefix length**, không theo dòng xuất hiện đầu tiên, cuối cùng hay chữ “default” nổi bật trên màn hình. Khi đọc đầu ra, đừng suy từ vị trí của dòng trong danh sách ra kết quả forwarding.

## 5. LPM so với metric, administrative distance và ưu tiên nguồn route

Đây là điểm dễ nhầm nhất khi xử lý sự cố:

| Khái niệm | Vai trò | Khi nào quan trọng |
| --- | --- | --- |
| **Prefix length** | Độ cụ thể của mạng đích; trong một bảng lookup, route khớp dài hơn được ưu tiên. | So các prefix **khác nhau** cùng chứa một IP đích. |
| **Route metric/cost** | Chi phí/ưu tiên của tuyến theo nền tảng, thường dùng giữa các route tới **cùng prefix**. | Chọn giữa nhiều next hop/route cùng đích trong cùng ngữ cảnh. |
| **Administrative distance / route preference** | Độ tin cậy/ưu tiên giữa **nguồn** thông tin route (connected/static/OSPF/BGP...). | Khi nhiều nguồn cung cấp route cạnh tranh cho cùng prefix trên router. |
| **Policy rule priority** | Chọn **bảng route hoặc hành động** trước khi LPM trong bảng. | Source-based routing, fwmark, VRF, routing table riêng. |
| **ECMP** | Nhiều next hop tương đương cho cùng prefix đã được cài vào forwarding. | Có thể chọn nhánh theo hash/flow; một đích có nhiều đường hợp lệ. |
| **Route type** | Unicast/blackhole/unreachable/prohibit/local... | Route cụ thể nhất có thể yêu cầu drop hoặc trả lỗi, không phải forwarding. |

Đặc biệt, administrative distance là thuật ngữ phổ biến trên nhiều nền tảng router (như Cisco); chi tiết giá trị mặc định và cách chọn route không giống hệt nhau ở Linux, Windows và mọi hãng. Không tự áp bảng giá trị distance của một hãng cho hệ điều hành khác.

### 5.1. Ví dụ /24 metric lớn vẫn hơn /16 metric nhỏ

~~~text
10.20.0.0/16   via 192.0.2.2 metric 10
10.20.4.0/24   via 192.0.2.3 metric 900

Đích: 10.20.4.88
=> Chọn 10.20.4.0/24 vì prefix /24 dài hơn /16.
~~~

Nếu route /24 đang được cài đặt, hợp lệ cho lookup và không bị policy loại, metric của /16 không “đánh bại” /24. Nhưng nếu route /24 **không còn trong FIB** vì adjacency hay policy/route-selection, thiết bị có thể dùng /16; đây là lý do phải kiểm tra cả trạng thái cài đặt và route thực được chọn.

### 5.2. Hai route cùng prefix

~~~text
10.20.4.0/24 via 192.0.2.3 metric 100
10.20.4.0/24 via 192.0.2.7 metric 200
~~~

Nếu cả hai cùng thuộc ngữ cảnh so sánh của hệ điều hành và trạng thái hợp lệ, route có metric ưu tiên hơn thường được chọn. Tuy nhiên, mỗi hệ thống có quy tắc xử lý interface metric, administrative distance, route type và gateway reachability riêng. **Không kết luận chắc chỉ từ hai con số chưa rõ nền tảng**; dùng lệnh lookup tới IP cụ thể để xác minh.

Nếu hai next hop cùng chi phí được cài theo **ECMP**, thiết bị có thể phân tải theo hash của flow. Khi đó một lần `ping` thành công chưa chứng minh mọi TCP flow sẽ theo nhánh tốt. Cần phân nhóm theo source/destination, protocol, source/destination port và xem thống kê từng next hop.

### 5.3. Route blackhole/unreachable vẫn tham gia so khớp

Ví dụ:

~~~text
10.20.4.0/24       via 192.0.2.3 dev eth0
blackhole 10.20.4.201/32
~~~

Gói tới `10.20.4.201` khớp /32, nên **không đi qua /24** như người mới đọc bảng có thể nghĩ. Tùy loại route, kernel/router có thể drop âm thầm hoặc trả lỗi. Những tuyến dạng blackhole/unreachable/prohibit đôi khi được dùng có chủ đích để kiểm soát traffic hoặc phòng loop, không mặc định là “cấu hình sai”. Khi điều tra, phải ghi **route type và lý do tồn tại** trước khi đề xuất xóa.

## 6. Trực tiếp hay qua gateway: quyết định tầng 2 tiếp theo

Kết quả LPM không chỉ cho biết “đi ra cổng nào” mà còn xác định **đích L2 kế tiếp**:

### 6.1. Đích nằm trong connected subnet

Giả sử host có `192.0.2.10/24` trên `eth0`:

~~~text
192.0.2.0/24 dev eth0 proto kernel scope link src 192.0.2.10
~~~

Khi gửi tới `192.0.2.77`, gói IP đích vẫn là `192.0.2.77`. Host thường dùng ARP để tìm MAC của `192.0.2.77` trên link rồi đóng gói frame Ethernet trực tiếp. Nếu ARP thất bại, việc có connected route **không cứu được kết nối**.

### 6.2. Đích nằm ngoài subnet, đi qua next hop

~~~text
10.20.4.0/24 via 192.0.2.3 dev eth0
~~~

Đích `10.20.4.88` vẫn xuất hiện trong IP header, nhưng khung Ethernet từ host được gửi tới **MAC của 192.0.2.3**, không phải MAC của `10.20.4.88`. Host ARP gateway trước, router nhận rồi tra bảng của nó để chọn hop tiếp.

Từ đó, nếu `ip route get` trả next hop hợp lý nhưng chưa thể kết nối, phân biệt:

1. Không phân giải được MAC next hop (ARP/ND, VLAN hoặc link).
2. Gửi được tới next hop nhưng router không có route phù hợp ở hop sau.
3. Firewall/ACL, MTU, tunnel hay thiết bị trung gian xử lý gói.
4. Đường phản hồi không quay về nguồn.
5. TCP/TLS/HTTP hoặc ứng dụng đích thất bại dù IP routing đã đúng.

## 7. Đọc và xác minh route trên Linux

Các lệnh dưới đây là **lệnh quan sát**, chạy tại máy bạn có quyền truy cập. Tên interface, IP và output cần được điều chỉnh theo môi trường thật; không copy IP ví dụ thành lệnh thay đổi cấu hình.

### 7.1. Xác định IP, gateway và bảng hiện có

~~~bash
# Danh sách địa chỉ của host.
ip -br address

# IPv4 route ở bảng main.
ip -4 route show table main

# IPv6 route ở bảng main.
ip -6 route show table main

# Policy rule theo thứ tự ưu tiên.
ip -4 rule show

# Những bảng route có thể liên quan (nếu quyền cho phép).
ip -4 route show table all
~~~

Đầu ra tổng hợp ví dụ:

~~~text
default via 192.0.2.254 dev eth0 metric 100
10.0.0.0/8 via 192.0.2.1 dev eth0 metric 100
10.20.0.0/16 via 192.0.2.2 dev eth0 metric 200
10.20.4.0/24 via 192.0.2.3 dev eth0 metric 900
10.20.4.128/25 via 192.0.2.4 dev eth0 metric 100
10.20.4.192/26 via 192.0.2.5 dev eth0 metric 800
10.20.4.201/32 via 192.0.2.6 dev eth0 metric 500
192.0.2.0/24 dev eth0 proto kernel scope link src 192.0.2.10
~~~

Output này chỉ là minh họa; kernel có thể hiển thị thêm `proto static`, `scope link`, `table`, `src`, multipath hoặc route flags.

### 7.2. Hỏi kernel: “gói tới IP này thực tế chọn route nào?”

Thay vì tự suy từ bảng route dài, dùng `ip route get` với **IP đích đã biết**:

~~~bash
ip -4 route get 10.20.4.201
ip -4 route get 10.20.4.200
ip -4 route get 10.20.4.120
ip -4 route get 203.0.113.80
~~~

Ví dụ đầu ra rút gọn:

~~~text
10.20.4.201 via 192.0.2.6 dev eth0 src 192.0.2.10
10.20.4.200 via 192.0.2.5 dev eth0 src 192.0.2.10
10.20.4.120 via 192.0.2.3 dev eth0 src 192.0.2.10
203.0.113.80 via 192.0.2.254 dev eth0 src 192.0.2.10
~~~

`ip route get` báo kết quả lookup **cục bộ tại thời điểm đo**. Nó rất hữu ích để xác nhận lựa chọn next hop, interface và source address, nhưng không mô tả toàn tuyến hoặc bảo đảm gateway còn reachable. Khi giao diện bị disable, một tuyến không còn được cài, hoặc policy thay đổi, kết quả có thể khác.

### 7.3. Nguồn IP có thể thay quyết định

Máy có nhiều interface/source IP có thể chọn route khác cho cùng đích. Nếu máy thực sự sở hữu `192.0.2.10` và có route phù hợp:

~~~bash
ip -4 route get 10.20.4.201 from 192.0.2.10
~~~

Chỉ thêm `from` cho **địa chỉ nguồn hợp lệ trong bối cảnh đang kiểm tra**. Không mặc định `ip route get D` từ shell trên host sẽ mô phỏng gói **đi xuyên qua host như router**; trường hợp forwarding còn phụ thuộc ingress interface, firewall mark, VRF, NAT và policy tại điểm forwarding.

Với Linux có định tuyến theo cổng/giao thức hoặc mark, một số phiên bản `iproute2` hỗ trợ các trường `ipproto`, `sport`, `dport`, `mark` và `iif` để mô phỏng lookup. Hãy xem `ip route help` và tái hiện đúng thuộc tính của flow, không tự đưa tham số bất kỳ rồi gán là gói production.

### 7.4. Phân biệt policy rules và bảng main

Một host Linux thường có những rule mặc định tương tự:

~~~text
0:      from all lookup local
32766:  from all lookup main
32767:  from all lookup default
~~~

Các rule có thể khác tùy môi trường; **số priority nhỏ thường được xét trước**. Bảng `local` có route tới IP của chính host và các loại route cục bộ. Nếu có source routing:

~~~text
100:    from 10.10.1.0/24 lookup 100
200:    from 10.10.2.0/24 lookup 200
32766:  from all lookup main
~~~

Gói có source `10.10.1.25` có thể được tra bảng 100; gói cùng destination nhưng source `10.10.2.25` có thể tra bảng 200. Bảng main có route /24 **không đảm bảo** route đó tham gia lookup nếu policy đã chọn đường khác.

Điểm tinh tế: policy rule không phải lúc nào “chọn bảng một lần rồi dừng”: một lookup có thể không tìm được route phù hợp và cơ chế rule có thể tiếp tục theo thứ tự, tùy route type và hành động. Vì vậy, **đọc cả `ip rule` lẫn các bảng có liên quan và dùng lookup thực**. Không suy từ mỗi dòng “lookup 100” rằng mọi gói khớp rule nhất thiết đã forward thành công.

### 7.5. VRF, namespace và container

Trên hệ thống có VRF, Linux network namespace, Docker hoặc Kubernetes, route nhìn từ host chưa chắc là route nhìn từ workload. Ví dụ một container có interface/veth và default route riêng; host lại có route tới CNI bridge và overlay. Hãy xác định nơi phát gói thật rồi truy vấn route trong **đúng ngữ cảnh mạng** được phép.

Các kiểm tra như `ip netns exec <name> ip route get <dest>` hoặc lệnh tương đương của runtime có thể hữu ích khi namespace được cấu hình và bạn có quyền. Nhưng không chạy giả định namespace đã tồn tại; không tự thay đổi CNI/VRF để “sửa route” trước khi ghi rõ đường đi thực tế.

## 8. Đọc route trên Windows

Windows cung cấp bảng IPv4/IPv6 và các lệnh truy vấn đọc. Trong PowerShell:

~~~powershell
# Bảng route IPv4 với next hop, interface, metric.
Get-NetRoute -AddressFamily IPv4 |
    Format-Table ifIndex,DestinationPrefix,NextHop,RouteMetric,InterfaceMetric -AutoSize

# Cấu hình interface và metric liên quan.
Get-NetIPInterface -AddressFamily IPv4 |
    Format-Table ifIndex,InterfaceAlias,ConnectionState,InterfaceMetric -AutoSize

# Route Windows dạng quen thuộc (có Interface List và IPv4 Routing Table).
route print -4

# Tìm route phù hợp đích trên hệ thống hỗ trợ NetTCPIP.
Find-NetRoute -RemoteIPAddress 10.20.4.201
~~~

Trên một số phiên bản Windows, chi tiết output/khả năng `Find-NetRoute` thay đổi; có thể dùng `route print` và `Get-NetRoute` để phân tích khi cmdlet không khả dụng. Windows có **route metric và interface metric**, có thể ảnh hưởng ưu tiên giữa các route tương đương; không chỉ nhìn một số metric mà bỏ qua interface được chọn.

Ví dụ sau là **bảng ý tưởng**, không phải output nguyên văn của `route print`:

~~~text
Network destination     Netmask            Gateway         Interface
0.0.0.0                 0.0.0.0            192.0.2.254     192.0.2.10
10.20.0.0               255.255.0.0        192.0.2.2       192.0.2.10
10.20.4.0               255.255.255.0      192.0.2.3       192.0.2.10
10.20.4.128             255.255.255.128    192.0.2.4       192.0.2.10
~~~

Đích `10.20.4.150` khớp /16, /24 và /25, nên ưu tiên /25 nếu route đó hợp lệ. Nếu máy đang dùng VPN, một phần mềm VPN có thể cài route split tunnel cụ thể hơn; chỉ nhìn default gateway Ethernet sẽ bỏ sót route đích bị “hút” vào VPN.

Khi dùng Windows để điều tra, ghi nguyên văn `InterfaceAlias`, `NextHop`, mask/prefix và source IP. Lệnh `tracert` hoặc `Test-NetConnection` có ích để mở rộng phép thử, nhưng không thay thế việc chứng minh route lookup và kết quả TCP/TLS/HTTP.

## 9. Đọc route trên router/switch L3

Trên thiết bị router thực, câu hỏi quan trọng là **bảng/VRF nào đang nhận gói và FIB thực sự chuyển tiếp tới đâu**.

Ví dụ trên nền tảng **Cisco IOS-like** (cú pháp tùy thiết bị/phiên bản):

~~~text
show ip route
show ip route 10.20.4.201
show ip cef 10.20.4.201 detail
show ip interface brief
show arp
~~~

- `show ip route` đọc bảng định tuyến từ control plane.
- `show ip route 10.20.4.201` (nếu nền tảng hỗ trợ lookup theo địa chỉ) tìm route phù hợp một đích.
- `show ip cef ...` có thể mô tả thông tin forwarding/adjacency, cần đối chiếu data-plane khi route ở RIB nhưng lưu lượng vẫn sai.
- `show arp` giúp xem độ phân giải L2 tới next hop trên Ethernet.

Với VRF, chọn đúng VRF khi dùng lệnh tương ứng; không tra bảng global rồi kết luận traffic trong VRF khác sẽ dùng nó. Với BGP/OSPF, route `learned`, `installed` và `advertised` là ba trạng thái khác nhau. Router học được một route nhưng không cài FIB có thể vì policy, next-hop recursion, preference hoặc giới hạn phần cứng. Đọc thông tin nền tảng liên quan trước khi đổ lỗi cho giao thức định tuyến.

**Không phải mọi route xuất hiện trong log control plane đều đang dùng cho forwarding.** Nếu đang kiểm tra một lỗi theo thời điểm, cần ghi snapshot cả khi bình thường và khi lỗi, cùng sự kiện reconvergence, next-hop/interface state và thay đổi cấu hình.

## 10. Đọc bảng định tuyến cho IPv6

IPv6 dùng địa chỉ 128 bit và CIDR tương tự. Quy tắc **prefix dài nhất** vẫn áp dụng, nhưng Ethernet IPv6 dùng **Neighbor Discovery** thay ARP và có các khác biệt về link-local gateway, Router Advertisement, scope và chính sách chọn địa chỉ nguồn.

Bảng minh họa:

| IPv6 prefix | Next hop minh họa |
| --- | --- |
| `::/0` | `2001:db8:ffff::1` |
| `2001:db8:10::/48` | `2001:db8:ffff::2` |
| `2001:db8:10:20::/64` | `2001:db8:ffff::3` |
| `2001:db8:10:20::100/128` | `2001:db8:ffff::4` |

Ví dụ lựa chọn:

- Đích `2001:db8:10:20::100` → /128.
- Đích `2001:db8:10:20::101` → /64.
- Đích `2001:db8:10:30::55` → /48.
- Đích `2001:db8:99::1` → default `::/0`.

`2001:db8::/32` là prefix IPv6 dành cho tài liệu. Ở môi trường thực, gateway IPv6 thường có thể là địa chỉ **link-local** `fe80::/10` gắn với interface cụ thể; khi đó interface/scope là phần không thể bỏ qua. Các next hop global trong bảng ở trên chỉ nhằm diễn giải LPM.

Kiểm tra trên Linux:

~~~bash
ip -6 address show
ip -6 rule show
ip -6 route show table main
ip -6 route get 2001:db8:10:20::101
ip -6 neigh show
~~~

Với ứng dụng dual-stack, thành công trên IPv4 **không chứng minh** IPv6 hoạt động. Một hostname có A và AAAA có thể được client ưu tiên/kết hợp lựa chọn theo hệ điều hành và thuật toán kết nối; cần ghi **IP remote thực tế** của lần thất bại. Lỗi chỉ trên IPv6 có thể do route `::/0`, policy, firewall IPv6 hoặc ND, dù bảng IPv4 hoàn toàn đúng.

## 11. Route lookup không mô tả toàn bộ đường đi

Một phép thử route lookup cung cấp *quyết định tại điểm quan sát*. Để khoanh vùng một kết nối, cần phân biệt:

~~~mermaid
flowchart LR
    C["Client"] -->|"IP đích D; route của client"| G1["Gateway 1"]
    G1 -->|"lookup D tại G1"| G2["Gateway 2"]
    G2 -->|"lookup D tại G2"| S["Server"]
    S -->|"lookup IP nguồn thực tế"| R["Đường về"]
    R --> C
~~~

Giả sử client chọn next hop hợp lý, nhưng một router trung gian có route `10.20.4.0/24` sai, thì client vẫn timeout. Cần xem route **trên router nơi gói được quan sát cuối cùng**, không chỉ trên máy nguồn.

### 11.1. Dùng traceroute/tracert có hiểu biết

Trên Linux:

~~~bash
traceroute 10.20.4.201

# Nếu công cụ hỗ trợ, dùng TCP probe tới cổng dịch vụ.
traceroute -T -p 443 10.20.4.201
~~~

Trên Windows:

~~~powershell
tracert 10.20.4.201
Test-NetConnection 10.20.4.201 -Port 443
~~~

Một hop hiển thị `*` có thể do router không phản hồi ICMP Time Exceeded hoặc giới hạn tốc độ ICMP, **không tự chứng minh gói ứng dụng bị drop tại hop ấy**. Traceroute có thể dùng 5-tuple/giao thức khác với lưu lượng ứng dụng; trên mạng ECMP, mỗi probe có thể gặp một đường khác. Nếu đích có ACL chặn ICMP, kết quả ping/traceroute cũng không kết luận trực tiếp TCP/443 bị lỗi.

Khi cần bằng chứng, thu gói SYN/SYN-ACK, log firewall/flow, capture ingress/egress trên các điểm có quyền và quan sát interface counters theo cùng thời gian.

### 11.2. Khác nhau giữa đường đi và đường về

Đường từ client tới server và đường trả lời **không nhất thiết đối xứng**:

- Client gửi SYN tới server IP D, router lookup **D** ở mỗi hop.
- Server trả SYN-ACK tới IP nguồn S mà nó nhìn thấy; router chiều về lookup **S**, có thể không đi qua các router đã gặp ở chiều đi.
- Nếu NAT, server có thể thấy **IP công cộng sau SNAT** thay vì IP private gốc; route chiều về phải được kiểm tra với IP nguồn đã dịch.
- Nếu có stateful firewall/NAT không chia sẻ state, gói phản hồi qua nhánh khác có thể bị drop, dù route trên cả hai chiều đều tồn tại.

Ví dụ một client `10.10.1.25` đi qua SNAT `198.51.100.25` khi kết nối tới `203.0.113.80`. Server gửi SYN-ACK về **`198.51.100.25`**, không phải `10.10.1.25`. Nếu bạn xem route trên server tới IP private `10.10.1.25` và thấy sai, điều đó **chưa giải thích** luồng thật; phải xem route tới IP đã dịch và mapping NAT tương ứng.

Kiểm tra hai chiều tối thiểu:

1. Trên client, ghi IP remote và route lookup tới IP ấy.
2. Tại gateway/NAT, xác nhận gói vào/ra và bộ năm trước/sau dịch địa chỉ.
3. Tại server, xác nhận IP nguồn **thực tế**, route về IP nguồn đó và phản hồi đã rời interface nào.
4. So capture/log ở điểm cuối cùng còn thấy SYN-ACK và điểm đầu tiên không thấy, tránh suy từ một timeout chung.
5. Sau sửa, thử lại cùng nguồn, đích, protocol và điều kiện từng lỗi.

## 12. Policy routing và ECMP: khi một đích có nhiều kết quả

### 12.1. Source-based routing

Giả sử một firewall/router có hai đường WAN:

~~~text
Nguồn 10.10.1.0/24 -> bảng 100 -> default qua ISP-A
Nguồn 10.10.2.0/24 -> bảng 200 -> default qua ISP-B
Bảng main                 -> default qua ISP-A
~~~

Hai client truy cập cùng `203.0.113.80` nhưng có thể đi hai ISP khác nhau. Nếu chỉ đọc `main` và thấy ISP-A, bạn có thể bỏ sót lỗi chỉ xảy ra với nhóm `10.10.2.0/24`. Ngoài source IP, fwmark (được firewall gán trước lookup), ingress interface và VRF cũng có thể làm đổi bảng.

Điều tra:

- Ghi IP nguồn, interface vào, mốc thời gian và phiên TCP thực tế.
- Đọc policy rules và **bảng route của rule khớp**.
- Thử lookup mô phỏng đúng source/interface/mark khi hệ điều hành hỗ trợ.
- Kiểm tra cả NAT và route trở lại nguồn; source NAT khác nhau giữa ISP thường ảnh hưởng đường về.
- Nếu có failover, xem route tồn tại nhưng gateway vẫn không reachable hay route đã được rút khỏi FIB.

### 12.2. ECMP và “một flow lỗi, flow khác thành công”

Một route có thể được cài cùng nhiều next hop có chi phí tương đương. Thiết bị thường dùng hash theo một số trường của luồng để phân tải; chi tiết khác theo nền tảng và cấu hình:

~~~text
10.20.4.0/24
  nexthop via 192.0.2.3 dev eth0 weight 1
  nexthop via 192.0.2.4 dev eth0 weight 1
~~~

Đây là **mô tả minh họa**, không đảm bảo output sẽ giống trên mọi kernel/thiết bị. Nếu nhánh qua `192.0.2.4` lỗi, một số TCP flow có thể timeout còn flow khác hoạt động. Một phiên lâu dài có thể giữ cùng hash nên thử lặp lại trên **cùng** source/destination port chưa đủ bao phủ; nhiều flow mới với các source port khác nhau có thể đi các nhánh khác.

Bằng chứng cần:

- FIB/multipath group và hash policy ở thiết bị.
- Flow logs/next-hop counters theo nhánh.
- Capture gói tại interface/ngõ ra của mỗi next hop.
- Đồng hồ và tỷ lệ lỗi theo nhóm 5-tuple, không chỉ báo “ngẫu nhiên”.

Không kết luận ECMP gây lỗi chỉ vì traceroute thay đổi đường; các probe traceroute tự thay source/destination port và có thể cho kết quả khác với traffic thật.

### 12.3. PBR, firewall và VRF có thể “đi trước” route main

Trên nhiều thiết bị, policy-based routing (PBR) có thể buộc next hop/VRF theo ACL, DSCP, nguồn hoặc ứng dụng; một firewall có thể áp rule và NAT trước/sau lookup tùy kiến trúc. Nếu route main nhìn “đúng” nhưng capture cho thấy gói ra cổng khác, kiểm tra **PBR, policy priorities, VRF, NAT và FIB** trước khi nói hệ điều hành bỏ qua LPM. LPM vẫn đúng trong ngữ cảnh bảng mà dataplane thực sự dùng; điều tra cần tìm đúng ngữ cảnh đó.

## 13. Chẩn đoán theo triệu chứng: route hay tầng khác?

| Triệu chứng | Giả thuyết định tuyến có thể có | Bằng chứng cần để phân biệt |
| --- | --- | --- |
| Một dải IP mất kết nối, dải gần kề vẫn tốt | Route /25 hoặc /32 cụ thể hơn đang đi nhầm next hop. | `ip route get`/lookup router cho IP thành công và lỗi; so prefix, gateway, policy. |
| Ping gateway được nhưng server không tới | Gateway biết cách nhận gói L2 nhưng thiếu/sai route hop sau hoặc firewall chặn. | Route trên gateway, ARP/ND, traceroute/capture/log theo flow. |
| Chỉ lỗi trên IPv6 | Bảng/RA/ND/firewall IPv6 khác IPv4. | IP remote, `ip -6 route get`, IPv6 neighbor, log và capture. |
| Một subnet nguồn lỗi, subnet khác tốt | Source-based policy routing, VRF, firewall/NAT khác. | Đọc rule/table theo source, route thực, NAT mapping và return path. |
| Một số TCP flow lỗi, một số thành công | ECMP nhánh hỏng hoặc stateful firewall bất đối xứng. | FIB multipath, hash/next hop, flow logs, capture hai chiều. |
| Route có nhưng kết nối timeout | ARP/ND thất bại, hop sau lỗi, ACL, MTU, đường về hoặc service. | Xem neighbor, interface, SYN/SYN-ACK, packet counters và TLS/HTTP logs. |
| DNS trả IP sai hoặc cũ | Client đang tra route tới **IP khác** với IP bạn nghĩ. | Resolver/answer, TTL, IP đích thực tế, route lookup đúng IP đó. |
| TCP hoàn tất, TLS thất bại | Route đã hoạt động cho bắt tay TCP đó; TLS version/SNI/cert hoặc dữ liệu lớn có thể lỗi. | TLS alert, cert, MTU/retransmission, packet capture và server log. |
| Nhận HTTP 503/504 | Có thành phần HTTP đã phản hồi; gateway/backend hoặc đường upstream có thể lỗi. | Request ID, upstream timings, log proxy/backend, route của **kết nối upstream** riêng. |

**Tránh suy luận ngược vô căn cứ:** khi thấy HTTP 504, không thể từ đó kết luận default route sai. Khi thấy route `via` đúng, cũng không thể kết luận HTTP phải thành công. Mỗi bằng chứng chỉ cho phép suy luận ở phạm vi của nó.

## 14. Ba tình huống thực hành

### Tình huống A — Một host cụ thể bị route /32 chiếm ưu tiên

**Bối cảnh giả định:** các máy trong subnet `10.20.4.0/24` truy cập được từ mạng A, ngoại trừ server `10.20.4.201`. DNS cho `api.example.com` trả đúng `10.20.4.201`. TCP tới IP này timeout; các IP khác trong /24 vẫn hoạt động.

Bảng minh họa trên gateway A:

~~~text
10.20.4.0/24 via 192.0.2.3 dev eth0
10.20.4.201/32 via 192.0.2.6 dev eth0
~~~

**Điều tra:**

1. Ghi kết quả DNS và địa chỉ server **thực tế được gọi**; không giả định hostname khác IP.
2. Chạy lookup cho `10.20.4.201` và một IP đối chứng `10.20.4.202`.
3. Với .201, lookup chọn /32 qua `192.0.2.6`; với .202, chọn /24 qua `192.0.2.3`.
4. Kiểm tra tại next hop `192.0.2.6`: interface, neighbor, route tới .201, ACL và capture. Xác định route /32 được tạo do mục đích gì (test, host migration, failover...).
5. Khi đã chứng minh next hop /32 không còn phục vụ server và có phương án hoàn nguyên, chỉnh sửa trong change window theo quy trình.

**Kết luận có chứng cứ:** “Gói tới IP .201 được forwarding theo /32 thay vì /24; next hop của /32 không chuyển tiếp tới server theo log/capture.” Không nên báo đơn giản “gateway sai”, vì default gateway vẫn có thể đúng.

**Xác minh:** sau xử lý, lookup mới tới .201 chọn hướng đã dự kiến, SYN/SYN-ACK thành công và HTTPS trả kết quả đúng từ đúng nhóm nguồn. Kiểm tra thêm những host khác bị ảnh hưởng bởi thay đổi route.

### Tình huống B — Route main đúng, traffic theo nguồn dùng bảng khác

**Bối cảnh giả định:** hai VLAN truy cập cùng một dịch vụ. VLAN 10 (`10.10.1.0/24`) thành công, VLAN 20 (`10.10.2.0/24`) timeout. Bảng main của gateway có default qua WAN-A nên người vận hành ban đầu nghi firewall client.

Policy định tuyến minh họa:

~~~text
100: from 10.10.1.0/24 lookup 100
200: from 10.10.2.0/24 lookup 200

table 100: default via WAN-A
table 200: default via WAN-B
main:      default via WAN-A
~~~

**Điều tra:**

1. Lấy địa chỉ nguồn thực của client, interface ingress và IP đích kết nối, ghi timestamp.
2. Đối chiếu `ip rule` với các bảng 100/200; xác minh lookup theo source.
3. Quan sát SYN đi ra WAN-B từ VLAN 20. Nếu server có SYN và trả SYN-ACK nhưng gateway không nhận hoặc NAT mapping không khớp, kiểm tra **đường về và state WAN-B**.
4. Đối chiếu route failover, chính sách ISP, NAT và next-hop health. Không rút route của VLAN khác khi chưa biết tác động.

**Kết luận:** main route không đại diện cho các flow bị policy điều hướng. Root cause cụ thể cần capture/log: có thể là gateway WAN-B hỏng, đường về sai hoặc NAT state; **policy routing giải thích sự khác biệt đường đi**, chưa tự chứng minh thành phần WAN-B gây drop.

**Xác minh:** thử lại từ cả VLAN 10/20, kiểm tra next hop, flow logs, TCP/TLS/HTTP và tác động chính sách khi failover.

### Tình huống C — Lỗi ngẫu nhiên theo luồng vì ECMP

**Bối cảnh giả định:** người dùng gửi API request tới `203.0.113.80:443`. Khoảng 30% phiên TCP mới timeout, những phiên khác hoàn thành. DNS và CPU server ổn định; gateway có hai nhánh ECMP cùng prefix tới dịch vụ.

**Dữ liệu giả định:**

| Nhóm flow theo next hop | Số phiên thử | Timeout | Tỷ lệ |
| --- | ---: | ---: | ---: |
| Qua next hop A | 100 | 0 | 0% |
| Qua next hop B | 100 | 58 | 58% |

**Điều tra:**

1. Xác nhận FIB có hai next hop cho cùng route và hash phân phối flow như thế nào.
2. Gắn ID cho các flow mới; ghi source port, destination, protocol, next hop thực (không chỉ IP gateway trên giấy).
3. Capture SYN/SYN-ACK trên cả nhánh. Giả sử B thấy SYN đi qua nhưng không có phản hồi hoặc nhận phản hồi qua firewall khác không có state.
4. Xem route về/NAT/firewall, trạng thái interface và log thiết bị của nhánh B; chỉ gắn root cause khi đã tìm điểm gói mất.

**Kết luận tạm thời:** tính gián đoạn tương ứng với **ECMP next-hop B**, cần bằng chứng xác định vì sao nhánh ấy không hoàn tất TCP. Không kết luận toàn bộ routing protocol hỏng khi bảng có thể vẫn phản ánh đường mà control plane tin là hợp lệ.

**Xác minh:** sau xử lý next-hop/hạ tầng theo quy trình, thử nhiều flow mới với source port khác nhau dưới tải tương đương; xác nhận cả hai nhánh đều hoàn tất TCP/TLS/HTTP.

### Tình huống D — IPv4 tốt nhưng IPv6 đi default sai

**Bối cảnh giả định:** dịch vụ có cả bản ghi A và AAAA. Một số client truy cập bằng IPv4 thành công; các client ưu tiên IPv6 báo timeout. Nhân viên chỉ kiểm tra `ip route get` IPv4 và không thấy bất thường.

**Đo:** ghi DNS A/AAAA, IP remote mỗi lần kết nối và so:

~~~bash
ip -4 route get 203.0.113.80
ip -6 route get 2001:db8:10:20::100
~~~

Nếu IPv6 lookup chọn `::/0` qua gateway không reachable hoặc có route `/64` sai cụ thể hơn, cần kiểm tra RA/ND, next hop IPv6, log firewall IPv6 và capture SYN/SYN-ACK (nếu HTTP qua TCP), hoặc giao thức tương ứng. Không coi kết quả IPv4 xác nhận cả dual stack.

**Xác minh:** cả IPv4 và IPv6 đi đúng đường dự kiến, TCP/TLS/HTTP hoàn tất, không chỉ báo “kết nối chung đã ổn”.

## 15. Bài tập tính LPM

Giả sử **một bảng route duy nhất** có các dòng sau; route hợp lệ và không có policy khác:

~~~text
0.0.0.0/0           via G0
172.16.0.0/12       via G1
172.16.8.0/24       via G2
172.16.8.128/25     via G3
172.16.8.160/27     via G4
172.16.8.170/32     via G5
192.168.0.0/16      via G6
~~~

Hãy xác định next hop và route khớp dài nhất cho các đích:

| Địa chỉ đích | Các prefix phù hợp nổi bật | Next hop đúng |
| --- | --- | --- |
| `172.16.8.170` | /12, /24, /25, /27, /32 | **G5** theo /32 |
| `172.16.8.177` | /12, /24, /25, /27 | **G4** theo /27 (dải .160–.191) |
| `172.16.8.144` | /12, /24, /25 | **G3** theo /25 (dải .128–.255) |
| `172.16.8.100` | /12, /24 | **G2** theo /24 |
| `172.19.10.2` | /12 | **G1** theo /12 (172.16.0.0–172.31.255.255) |
| `192.168.10.20` | /16 | **G6** theo /16 |
| `198.51.100.20` | /0 | **G0** theo default |

**Tự kiểm chứng:** để tính dải `172.16.8.160/27`, /27 có 27 bit mạng, còn 5 bit host → mỗi khối 32 địa chỉ ở octet cuối. Các khối liên tiếp là .128–.159, **.160–.191**, .192–.223. Địa chỉ .177 nằm trong khối bắt đầu .160; .144 thì không.

Nếu bạn thay `172.16.8.170/32` bằng một route `blackhole` thì địa chỉ .170 không đi G4 dù /27 có chứa nó; route /32 thắng về độ cụ thể nhưng hành động là drop.

## 16. Lệnh đối chiếu DNS, route, next hop và dịch vụ

Một quy trình ngắn trên Linux khi người dùng nói “không vào được `app.example.com`”:

### 16.1. Xác định IP đích và nguồn thật

~~~bash
# DNS chỉ là bước đầu; ghi A/AAAA và resolver.
dig +time=2 +tries=1 app.example.com A
dig +time=2 +tries=1 app.example.com AAAA

# Kiểm tra IP/interface và policy.
ip -br address
ip -4 rule show
ip -4 route show table main
~~~

`dig` có thể dùng resolver khác với ứng dụng, đặc biệt khi trình duyệt dùng DNS-over-HTTPS hoặc cache riêng. Cần ghi IP **thực tế được kết nối**, ví dụ `remote_ip` của cURL, PCAP hoặc log client, thay vì cho rằng mọi request đều dùng bản ghi A vừa trả.

### 16.2. Hỏi route đúng IP đích

~~~bash
# Ví dụ chỉ dùng IP tài liệu, thay bằng IP của endpoint được phép kiểm tra.
ip -4 route get 203.0.113.80

# Kiểm tra neighbor/ARP nếu next hop đi trên Ethernet.
ip neigh show
~~~

Nếu output nói `via 192.0.2.254 dev eth0` nhưng `ip neigh` cho gateway trạng thái `FAILED` hoặc `INCOMPLETE`, hãy kiểm tra VLAN/L2/ARP ở đúng link. Khi đã ARP được gateway nhưng đích timeout, tiếp tục điều tra chặng sau và return path.

### 16.3. Kiểm tra TCP, TLS và HTTP

~~~bash
# TCP có mở được cổng 443 không?
nc -vz -w 3 app.example.com 443

# Kiểm tra TLS với đúng SNI và hostname.
openssl s_client \
  -connect app.example.com:443 \
  -servername app.example.com \
  -verify_hostname app.example.com \
  -verify_return_error -brief </dev/null

# Ghi IP remote, mã HTTP và thời gian các pha.
curl --retry 0 -sS --connect-timeout 3 --max-time 15 \
  -o /dev/null \
  -w 'http=%{http_code} remote=%{remote_ip} tcp=%{time_connect}s tls=%{time_appconnect}s total=%{time_total}s\n' \
  https://app.example.com/health
~~~

`nc` thành công chỉ chứng minh một TCP connect; `s_client` kiểm tra TLS theo trust store/hostname của OpenSSL; cURL/HTTP cần đánh giá response thật. Với cURL, các mốc thời gian là **tích lũy từ đầu request**, không cộng `tcp + tls` để ra total. Một HTTP 503 có thể do upstream hoặc ứng dụng, chưa chứng minh route sai.

Nếu DNS trả nhiều IP và một số IP có route riêng, thử có kiểm soát trên từng IP mà vẫn giữ hostname/SNI:

~~~bash
curl --resolve app.example.com:443:203.0.113.80 \
  --retry 0 --connect-timeout 3 --max-time 15 \
  -o /dev/null -w 'http=%{http_code} remote=%{remote_ip}\n' \
  https://app.example.com/health
~~~

`--resolve` có thể bị ảnh hưởng bởi proxy/cấu hình cURL; ghi lại đường kết nối thực sự. Không dùng `-k` để bỏ kiểm tra TLS chỉ vì thấy kết nối thất bại.

### 16.4. Trước khi kết luận lỗi routing

Hỏi lần lượt:

1. Gói thực tế có IP đích nào, source IP nào? Có NAT/proxy/VPN không?
2. Đã đọc đúng bảng, đúng VRF/namespace và đúng policy chưa?
3. Prefix nào được chọn? Có route cụ thể hơn/host/blackhole không?
4. Gateway và interface đó có thực sự up, neighbor resolved, counters bình thường không?
5. Router tiếp theo tra prefix nào? Có ACL, tunnel, ECMP, MTU hoặc firewall state tác động không?
6. Server nhận được gói và trả lời tới IP nguồn thực tế không? Đường về thế nào?
7. Nếu TCP hoạt động, lỗi nằm ở TLS/HTTP/backend hay không?
8. Kết quả có lặp lại được từ nguồn lỗi và nguồn đối chứng ở thời điểm tương đương không?

Khi chưa có bằng chứng, ghi “**chưa xác định lỗi routing hay firewall tại hop kế tiếp**” thay vì sửa gateway.

## 17. Mẫu báo cáo khoanh vùng lỗi định tuyến

~~~text
SỰ CỐ:
Mã ticket / thời gian UTC, timezone, người kiểm tra:
Triệu chứng và nhóm người dùng bị ảnh hưởng:
Ứng dụng/hostname/port, giao thức IPv4 hay IPv6:
IP đích THỰC TẾ của request lỗi:
IP nguồn trước NAT / sau NAT (nếu có):
Điểm phát gói (host/container/VRF/interface):
Có proxy/VPN/LB hay không:

DNS:
Resolver, A/AAAA, TTL/answer và thời gian:
IP thực được dùng có trùng IP vừa phân giải không?

ROUTE LOOKUP Ở NGUỒN:
ip rule/PBR/VRF/namespace:
Bảng được tra, prefix khớp dài nhất:
Route type, gateway, outgoing interface, source IP:
Metric/distance/ECMP (chỉ khi liên quan):
Neighbor/ARP/ND và interface counters:

CÁC HOP PHÍA TRƯỚC:
Điểm có capture gói SYN/traffic:
Next hop được dùng trên từng router:
RIB so với FIB, policy/NAT/ACL/tunnel khi liên quan:
Điểm cuối còn thấy gói và điểm đầu không thấy:

ĐƯỜNG VỀ:
Server nhìn thấy IP nguồn nào?
Route lookup từ server tới IP nguồn đó:
Gói phản hồi có rời server và tới đúng NAT/client không?
Có stateful firewall, policy khác hoặc đường bất đối xứng không?

BẰNG CHỨNG Ở TẦNG TRÊN:
TCP SYN/SYN-ACK/ACK và timeout:
TLS handshake/certificate/SNI nếu có:
HTTP code, upstream log và request ID nếu có:

KẾT LUẬN VÀ XÁC MINH:
Giả thuyết đang thử và phép đối chứng:
Nguyên nhân đã được chứng minh / chưa chắc chắn:
Thay đổi được phép, tác động và rollback:
Route lookup trước/sau, TCP/TLS/HTTP trước/sau:
Kiểm tra người dùng/nguồn từng lỗi và thời gian theo dõi:
~~~

Ví dụ một kết luận rõ ràng: **“Lúc 09:10 UTC, các kết nối từ VLAN A tới 10.20.4.201 đi theo route /32 qua gateway X, còn 10.20.4.202 đi theo /24 qua gateway Y. Gateway X không chuyển tiếp gói tới server theo capture tại interface egress. Bằng chứng định vị lỗi trên đường của /32; cần xác minh chủ sở hữu route trước khi thay đổi.”** Báo cáo này nói được *vì sao một IP lỗi* và *chặng nào cần kiểm tra*, thay vì ghi “mạng có vấn đề”.

## 18. Bài tập tự kiểm tra và đáp án

### Bài 1 — Metric và prefix

Bảng route có `10.50.0.0/16 via A metric 10` và `10.50.8.0/24 via B metric 500`. Đích `10.50.8.42` dùng next hop nào?

**Đáp án:** Nếu cả hai route hợp lệ trong bảng được tra, chọn **B** vì /24 dài hơn /16. Metric 10 của /16 không làm nó thắng /24; metric có ý nghĩa ở ngữ cảnh các route cùng đích/prefix tương đương theo nền tảng.

### Bài 2 — Ký hiệu /27

Một route `172.16.8.160/27 via G1` và một route `172.16.8.128/25 via G2` cùng tồn tại. Đích `172.16.8.190` đi đâu? Đích `172.16.8.200` đi đâu?

**Đáp án:** .190 thuộc .160–.191, khớp /27 nên đi **G1**. .200 không thuộc /27 nhưng thuộc .128–.255, nên đi **G2**.

### Bài 3 — Không có default route

Máy có `10.20.0.0/16` và `192.168.1.0/24`, không có `0.0.0.0/0` và không có route cụ thể hơn cho `203.0.113.80`. Điều gì xảy ra theo bảng đó?

**Đáp án:** Không có route phù hợp cho đích trong ngữ cảnh giả định, nên host/router không thể forward theo bảng ấy; hệ điều hành có thể báo “network unreachable” hoặc phát ICMP lỗi tùy nơi. Nhưng cần kiểm tra policy/VRF, bảng khác và các route được cài thực tế trước khi tuyên bố toàn hệ thống không có đường.

### Bài 4 — Route /32 có blackhole

Có `10.20.4.0/24 via A` và `blackhole 10.20.4.201/32`. Tại sao 10.20.4.200 còn tới được nhưng .201 thất bại?

**Đáp án:** /32 chỉ khớp .201 và cụ thể hơn /24, nên áp hành động drop; .200 khớp /24 và đi A. Cần xác minh route blackhole có chủ đích hay do thay đổi sai trước khi đụng cấu hình.

### Bài 5 — Source policy

Hai máy khác IP nguồn gọi cùng `api.example.com` và kết quả khác nhau; trên gateway, bảng main có default qua ISP-A. Bước kiểm tra thiếu là gì?

**Đáp án:** Đọc policy rules, bảng được chọn theo source/mark/VRF và lookup với đúng nguồn; đối chiếu NAT/đường về. Bảng main đúng chưa đảm bảo flow từ cả hai máy dùng ISP-A.

### Bài 6 — ECMP và phép thử

Một TCP flow luôn thành công; thử lại cùng IP và port nhiều lần vẫn thành công. Có thể loại trừ một nhánh ECMP bị lỗi không?

**Đáp án:** Không. Hash có thể luôn chọn cùng nhánh cho flow có đặc trưng giống nhau. Thử thêm nhiều flow hợp lệ với source ports/điểm nguồn khác nhau có kiểm soát; thu next-hop counters và capture cả hai nhánh để biết flow lỗi đi đâu.

### Bài 7 — Đường về qua NAT

Client `10.10.1.25` ra Internet bằng SNAT `198.51.100.25`. Server thấy nguồn `198.51.100.25`. Để kiểm tra đường về trên server, nên lookup tới IP nào?

**Đáp án:** Lookup tới **`198.51.100.25`**, là IP nguồn thực tế của kết nối tại server; kiểm tra mapping tại NAT để xác nhận phản hồi dịch về client. Lookup tới IP private `10.10.1.25` ở server không mô phỏng chiều về của flow này.

### Bài 8 — Route hợp lệ nhưng TLS timeout

`ip route get` cho next hop mong đợi và `ping` được gateway. `curl` tới HTTPS timeout ở TLS handshake. Có thể kết luận route đúng toàn tuyến không?

**Đáp án:** Chưa. Route get chỉ phản ánh lookup cục bộ; ping gateway không chứng minh TCP/TLS đến server. Cần phân biệt TCP SYN/SYN-ACK, gói TLS, packet loss/MTU, đường về, firewall, server TLS logs và DNS/IP đích thực tế.

### Bài 9 — IPv6 và dual-stack

Một hostname có A và AAAA. IPv4 cURL thành công nhưng IPv6 cURL thất bại. Kỹ sư chỉ kiểm tra bảng IPv4 và kết luận “mạng ổn”. Sai ở đâu?

**Đáp án:** Mỗi họ địa chỉ có bảng/policy/firewall/neighbor riêng. Phải xác định IP remote của request IPv6, dùng `ip -6 route get`, kiểm tra ND, RA/gateway, firewall IPv6 và so với đường phản hồi; thành công IPv4 chưa bảo đảm IPv6.

## 19. Checklist xác minh trước khi đóng sự cố

- [ ] Đã xác định IP đích thực của request lỗi, phiên bản IP, nguồn và ngữ cảnh proxy/NAT/VPN.
- [ ] Đã tính đúng CIDR và **prefix dài nhất khớp đích**; kiểm tra route host, blackhole, connected, default và route type.
- [ ] Đã kiểm tra **policy/VRF/table** tương ứng; không mặc định chỉ có bảng main.
- [ ] Đã phân biệt LPM với metric/route preference và ECMP; không chọn route theo thứ tự hiển thị.
- [ ] Đã kiểm tra next hop/interface, ARP/ND, trạng thái link và FIB nếu cần.
- [ ] Đã quan sát các hop liên quan và **đường phản hồi** về IP nguồn thực tế, nhất là khi có NAT hoặc firewall stateful.
- [ ] Đã ghép kết quả định tuyến với bằng chứng TCP/TLS/HTTP, log và capture; không quy tất cả timeout cho route.
- [ ] Nếu thay đổi route/policy, đã thực hiện theo quy trình có tác động, kiểm soát và rollback.
- [ ] Đã đo lại cùng nguồn/đích/port/điều kiện và cả nhóm người dùng từng lỗi; kiểm tra thêm giờ cao điểm/failover nếu sự cố gián đoạn.
- [ ] Báo cáo ghi rõ bằng chứng đã có, nguyên nhân đã chứng minh hay còn giả thuyết và thời gian theo dõi tiếp.

**Nguyên tắc kết thúc:** Route lookup theo IP đích ưu tiên **prefix dài nhất đủ điều kiện trong đúng bảng và chính sách đang áp dụng**. Kết quả lookup chỉ là **quyết định ở một điểm**, cần kiểm tra next hop, các router tiếp theo, đường về và dịch vụ thực tế. Khi luôn gắn đích cụ thể, nguồn cụ thể, route được chọn và gói tin quan sát được vào một dòng thời gian, việc khoanh vùng lỗi định tuyến trở thành phép kiểm chứng có thể tái hiện thay vì phỏng đoán.

