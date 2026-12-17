# Cấu hình nhiều card mạng, route metric và định tuyến theo chính sách

## 1. Nhiều interface không tự tạo đường đi đúng

Một máy Ubuntu có hai card mạng có thể cần một trong nhiều thiết kế:

- Một uplink chính, một đường dự phòng.
- Một mạng quản trị và một mạng dữ liệu.
- Hai nhà cung cấp, với nguồn nào đi ra uplink tương ứng.
- Các prefix nội bộ qua gateway riêng.
- Policy routing theo source, destination hoặc mark.

Thêm hai default route không tự giải quyết mọi mục tiêu trên. Metric giúp chọn giữa route phù hợp trong một ngữ cảnh, còn policy routing quyết định lookup dựa trên rule/table. Đường về, source address, DNS và firewall vẫn cần được thiết kế.

Sau bài này, bạn có thể:

1. Phân biệt nhiều address/interface với bonding, ECMP và host làm router.
2. Giải thích rule priority, routing table, longest prefix match và route metric.
3. Khai báo metric cho route tĩnh hoặc route DHCP theo hỗ trợ của Netplan.
4. Thiết kế hai bảng theo source address mà vẫn giữ đường đi mặc định cho traffic chưa bind nguồn.
5. Kiểm tra bằng ip rule, từng table và route get có source.
6. Áp thử trên VM riêng có console, backup và tiêu chí hoàn nguyên.
7. Nhận diện giới hạn failover, đường về bất đối xứng, DNS và reverse-path filtering.

Lab cấu hình một host thử, không biến nó thành router chuyển tiếp cho máy khác. Không bật ip_forward, không tạo NAT, không thay rp_filter hoặc firewall để ép kết quả. Mạng/router đích phải được chuẩn bị sẵn trong môi trường lab được phép.

## 2. Bắt đầu từ yêu cầu, không bắt đầu từ hai gateway

### 2.1. Viết câu hỏi định tuyến cụ thể

Trước cấu hình, điền:

~~~text
Traffic từ ứng dụng/source nào?
Tới destination/prefix nào?
Phải đi interface/gateway nào?
Đường về đi đâu và ai quản lý?
Nếu link vẫn up nhưng upstream hỏng thì mong muốn thế nào?
DNS/query/service nào cần kiểm chứng?
Có traffic quản trị/VPN/container ngoài phạm vi không?
~~~

Một câu “ưu tiên card nhanh hơn” chưa định nghĩa các trường hợp đích nội bộ, phiên đã tồn tại hoặc lỗi upstream.

### 2.2. Các thiết kế dễ bị nhầm

| Thiết kế | Vai trò | Không tự cung cấp |
|---|---|---|
| Hai interface độc lập | Hai đường/interface có address và route riêng | Ghép bandwidth hoặc failover ứng dụng |
| Bond | Một logical link theo mode và hạ tầng hỗ trợ | Policy hai ISP tùy ý |
| Bridge | Kết nối layer 2 theo thiết kế | Tự là router giữa hai subnet IP |
| Route metric khác nhau | Ưu tiên route phù hợp trong cùng ngữ cảnh | Health check end-to-end |
| ECMP/multipath | Nhiều next hop theo cơ chế route/hash | Mỗi packet luôn chia đều, hay mọi phiên giữ được khi lỗi |
| Source policy routing | Chọn lookup theo source/rule | NAT, firewall và mọi đường về |
| IP forwarding | Chuyển packet qua host giữa các interface | Bảo mật hoặc NAT mặc định |

Bài dùng hai Ethernet độc lập, hai subnet khác nhau. Không đặt chúng cùng subnet rồi mong mọi vấn đề ARP/source selection tự biến mất.

### 2.3. Một host multihomed vẫn cần source hợp lệ

Một ứng dụng local không bind address thường để hệ thống chọn route/source phù hợp. Một ứng dụng bind source cụ thể có thêm ràng buộc.

Policy `from 10.90.2.10/32` áp khi lookup có source đó; nó không tự quyết định rằng mọi ứng dụng chưa có source phải chọn 10.90.2.10.

Để kiểm chứng source routing, truyền source rõ trong route get và phép thử phù hợp. Không chỉ dùng một ping không bind rồi nói hai uplink đều được kiểm chứng.

## 3. Mô hình lookup trên Linux

### 3.1. Rule trước, table sau

Mô hình giản lược cho unicast:

~~~text
Input lookup: destination, source nếu có, mark/interface/context...
  → duyệt Routing Policy Database theo priority
    → rule phù hợp yêu cầu lookup một table
      → trong table đó tìm route khớp phù hợp
        → nếu có kết quả kết thúc thì dùng kết quả
        → nếu lookup không có route thích hợp, có thể tiếp tục rule sau
~~~

Các action đặc biệt như unreachable/prohibit/blackhole hoặc throw có ý nghĩa riêng. Không coi mọi table không có destination cụ thể là dừng ngay, cũng không coi mọi lỗi route đều sẽ fallback.

Xem cơ chế rule trong [ip-rule(8)](https://man7.org/linux/man-pages/man8/ip-rule.8.html). Bài không xóa các rule mặc định của hệ thống.

### 3.2. Priority số nhỏ được xét trước

Bộ mặc định thường gặp:

~~~text
0:       lookup local
32766:   lookup main
32767:   lookup default
~~~

Local table giữ route cho các địa chỉ local/control theo cơ chế kernel. Main là bảng thường được xem khi chạy ip route show không chỉ rõ table.

Một rule priority 10010 được xét trước 32766. Số 10010 không phải table ID hay metric.

Đặt priority tường minh, riêng biệt cho rule của thay đổi. Không dùng một số đã có/VPN đang quản lý và không chen trước local 0 để thực hiện một ví dụ cơ bản.

### 3.3. Longest prefix match trong bảng đang được tra

Giả sử rule đã chọn đúng một table với:

~~~text
10.20.0.0/16 via G1 metric 10
10.20.30.0/24 via G2 metric 900
default via G3 metric 1
~~~

Destination 10.20.30.8 khớp /24 cụ thể hơn /16 và /0, nên route /24 là ứng viên theo longest prefix match trong ví dụ. Metric 1 của default không làm nó thắng route cụ thể hơn.

Không so metric của mọi route trong mọi table như một bảng xếp hạng chung toàn máy. Table nào được tra và rule/action nào kết thúc là phần trước của quyết định.

### 3.4. Metric khác rule priority và table ID

| Giá trị | Ý nghĩa | Cách đọc |
|---|---|---|
| Route metric | Ưu tiên route cạnh tranh phù hợp trong ngữ cảnh | Thường thấp hơn được ưu tiên theo điều kiện |
| Rule priority | Thứ tự xét rule của RPDB | Số nhỏ xét trước |
| Table ID | Nhận diện bảng route | 101 không tự ưu tiên hơn 102 |
| Prefix length | Độ cụ thể của destination | /24 cụ thể hơn /16 trong lookup phù hợp |

Một default trong table 101 có metric 500 vẫn có thể được dùng trước main default metric 10 nếu rule source đã chọn table 101 và lookup đó trả kết quả kết thúc.

Không đặt table ID nhỏ để tăng priority; phải đặt rule đúng và route đủ.

### 3.5. Mỗi bảng cần những route cần thiết của nó

Tạo rule rồi bỏ trống table không tạo đường mới. Một table có default route rộng cũng có thể bắt cả traffic nội bộ trước khi main được xét.

Khi dựng table source-specific, cần xét:

- Prefix trực tiếp để next hop và mạng local được giải thích đúng.
- Prefix nội bộ/quản trị cần đi trực tiếp hoặc qua router riêng.
- Default nếu mục tiêu thật sự cần mọi đích còn lại qua uplink đó.
- Ngoại lệ theo destination/rule priority khi cần.
- Các route/vòng đời từ DHCP, RA hoặc VPN ngoài table này.

Không giả định mọi connected route của main tự được sao chép sang mọi table khác. Đọc từng bảng để biết thực sự có gì.

Lab đưa các prefix trực tiếp của cả hai link vào hai bảng custom, giúp một source rule rộng không đẩy traffic cùng các mạng trực tiếp qua default ngoài ý muốn.

## 4. Metric cho nhiều uplink

### 4.1. Route DHCPv4

Ví dụ ý tưởng hai interface đã do networkd quản lý:

~~~yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    enp1s0:
      dhcp4: true
      dhcp4-overrides:
        route-metric: 100
    enp2s0:
      dhcp4: true
      dhcp4-overrides:
        route-metric: 200
~~~

Nếu cả hai lease cấp default route và chúng được cài trong cùng bảng phù hợp, metric 100 biểu diễn ưu tiên so với 200 theo thiết kế này. Có thể vẫn có route cụ thể/policy khác chọn đường khác.

Không bảo đảm server DHCP luôn cấp default route. Không coi DHCP=true là đường ra Internet. Xem [Netplan Multiple DHCP Interfaces](https://netplan.readthedocs.io/en/stable/examples/#how-to-connect-multiple-interfaces-with-dhcp).

### 4.2. Route tĩnh có metric

Với route tĩnh, metric nằm trong entry route:

~~~yaml
routes:
  - to: default
    via: 10.90.1.1
    metric: 100
~~~

Đây là fragment minh họa trong một definition phù hợp, không phải file độc lập để apply. Địa chỉ phải đúng link/hạ tầng thật.

Không dùng gateway4/gateway6 như cách tránh hiểu route/table. Các khóa legacy có trạng thái deprecation theo Netplan; dùng routes theo schema hiện tại và bản cài.

Nếu muốn nhiều default cùng family, cần thiết kế metric/table rõ và kiểm tra validation của phiên bản. Không thêm hai default cùng metric/table mơ hồ rồi gọi đó là cấu hình failover.

### 4.3. Metric không phải bộ dò sức khỏe

Nếu Ethernet vẫn carrier up nhưng router/ISP phía sau hỏng, route metric thấp có thể vẫn tồn tại. Kernel/backend không tự biết một website ngoài mạng đã chết chỉ từ metric.

Nếu một route bị rút hoặc link được backend xử lý, lookup có thể chọn route khác. Điều đó khác health check toàn đường, cũng khác đảm bảo phiên TCP cũ sống.

Đổi uplink/source/NAT có thể phá phiên đang tồn tại. Thiết kế HA cần health detection, routing/NAT/state và ứng dụng theo yêu cầu; bài không hứa chỉ hai metric là hoàn thành HA.

### 4.4. Không vô tình nhận route/DNS ngoài chủ đích

Use-routes false có thể bỏ route từ DHCP theo hỗ trợ, nhưng route tĩnh/RA/VPN hoặc interface khác vẫn có thể có. Không gọi nó là công tắc xóa mọi default toàn máy.

Với dual stack networkd, DHCP overrides có ràng buộc cùng keys/values khi bật cả dhcp4/dhcp6 theo Netplan. RA IPv6 là nguồn khác; dhcp6-overrides không tự điều khiển mọi route RA.

DNS cũng có policy theo link/domain/resolver. Metric IP thấp không tự chứng minh mọi query DNS đi qua cùng uplink. Nếu yêu cầu là split DNS, phải thiết kế resolver cùng routing thay vì chỉ sửa default metric.


## 5. Thiết kế hai bảng theo địa chỉ nguồn

### 5.1. Topology cố định của bài thực hành

Dùng một VM Ubuntu riêng, có console hypervisor và snapshot trước thay đổi. VM đã sử dụng `systemd-networkd`; bài không đổi renderer của máy.

Hai Ethernet nối vào hai virtual segment riêng đã được người quản lý lab chuẩn bị:

~~~text
                    router A 10.90.1.1
                   /
VM enp1s0 10.90.1.10/24
VM enp2s0 10.90.2.10/24
                   \
                    router B 10.90.2.1

Hai router có đường tới endpoint thử: 10.90.9.10
Endpoint/router có đường về cả 10.90.1.0/24 và 10.90.2.0/24
~~~

Các địa chỉ này chỉ là hợp đồng của fixture minh họa. Không gán chúng vào một LAN có sẵn vì thấy là địa chỉ private. Người quản lý lab phải xác nhận chúng được cấp riêng, không trùng và không chồng với VPN hoặc mạng quản trị.

| Thành phần | Giá trị mẫu | Điều kiện phải có |
|---|---|---|
| NIC A | `enp1s0` | Đúng NIC nối segment A, không phải đoán theo thứ tự |
| Địa chỉ A | `10.90.1.10/24` | Đã được cấp cho VM, chưa có host khác dùng |
| Gateway A | `10.90.1.1` | Router có thật trên segment A |
| NIC B | `enp2s0` | Đúng NIC nối segment B |
| Địa chỉ B | `10.90.2.10/24` | Đã được cấp cho VM |
| Gateway B | `10.90.2.1` | Router có thật trên segment B |
| Endpoint | `10.90.9.10` | Host do lab kiểm soát, ngoài hai subnet trực tiếp |
| Bảng custom | `101`, `102` | Chưa được dịch vụ/VPN nào sử dụng |
| Priority custom | `10010`, `10020` | Chưa tồn tại trong RPDB |

Endpoint phải có dịch vụ kiểm tra hoặc được phép trả ICMP theo thiết kế lab. Nếu đường về chưa được chuẩn bị, đó là thiếu điều kiện thực hành; không tự tạo NAT trên VM để che thiếu sót.

Lab không cần Internet, không yêu cầu DNS và không dùng một địa chỉ công cộng bất kỳ làm đích thử. Các router đã được cấu hình ngoài phạm vi bài này.

### 5.2. Viết kết quả mong đợi trước YAML

Mục tiêu:

- Traffic có source `10.90.1.10` tới endpoint đi gateway A.
- Traffic có source `10.90.2.10` tới endpoint đi gateway B.
- Traffic local chưa bind source có đường mặc định qua A trong thiết kế này.
- Traffic tới một trong hai subnet trực tiếp dùng route trực tiếp tương ứng.
- Hai custom table không che mất những mạng trực tiếp cần dùng.
- Không có thay đổi forwarding, NAT, firewall hoặc sysctl.

Khi ứng dụng chưa bind source, main default là điểm xuất phát cho đường đi thông thường trong fixture không có policy khác. Không suy ra tất cả tiến trình sẽ dùng A nếu ứng dụng có mark, bind interface, namespace hoặc route riêng.

### 5.3. Ma trận rule và table

| Priority | Selector | Action |
|---|---|---|
| `0` | Local/control theo hệ thống | Lookup `local`, giữ nguyên |
| `10010` | From `10.90.1.10/32` | Lookup `101` |
| `10020` | From `10.90.2.10/32` | Lookup `102` |
| `32766` | Theo bộ mặc định | Lookup `main`, giữ nguyên |
| `32767` | Theo bộ mặc định | Lookup `default`, giữ nguyên |

Nội dung route dự kiến:

| Table | Destination | Đường đi | Lý do |
|---|---|---|---|
| `main` | `10.90.1.0/24` | Trực tiếp `enp1s0` | Connected route từ address A |
| `main` | `10.90.2.0/24` | Trực tiếp `enp2s0` | Connected route từ address B |
| `main` | Default IPv4 | Via `10.90.1.1`, metric `100` | Đường cho traffic thông thường |
| `101` | `10.90.1.0/24` | Trực tiếp `enp1s0` | Giữ mạng A trong bảng nguồn A |
| `101` | `10.90.2.0/24` | Trực tiếp `enp2s0` | Không đẩy mạng B vào default A |
| `101` | Default IPv4 | Via `10.90.1.1` | Nguồn A tới các đích còn lại |
| `102` | `10.90.1.0/24` | Trực tiếp `enp1s0` | Không đẩy mạng A vào default B |
| `102` | `10.90.2.0/24` | Trực tiếp `enp2s0` | Giữ mạng B trong bảng nguồn B |
| `102` | Default IPv4 | Via `10.90.2.1` | Nguồn B tới các đích còn lại |

Đây là bảng thiết kế, chưa phải output máy. Output thực tế có thể có thêm route local, protocol, preferred source hoặc thông tin backend.

Trong hệ thống có prefix quản trị khác, bảng trên chưa đủ. Ví dụ mạng quản trị đi qua một router nội bộ riêng phải có route hoặc rule ngoại lệ phù hợp trong những lookup có thể xử lý traffic đó.

### 5.4. YAML hoàn chỉnh cho fixture đã xác minh

Chỉ dùng khi tên NIC, địa chỉ, renderer, table và priority đều khớp điều kiện ở trên. Đây là cấu hình của cả hai NIC lab trong **một nguồn cấu hình đã xác định**, không phải tệp phủ thêm lên hai definition đang tồn tại.

~~~yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    enp1s0:
      dhcp4: false
      addresses:
        - 10.90.1.10/24
      routes:
        - to: default
          via: 10.90.1.1
          metric: 100
        - to: 10.90.1.0/24
          scope: link
          table: 101
        - to: 10.90.1.0/24
          scope: link
          table: 102
        - to: default
          via: 10.90.1.1
          table: 101
      routing-policy:
        - from: 10.90.1.10/32
          table: 101
          priority: 10010
    enp2s0:
      dhcp4: false
      addresses:
        - 10.90.2.10/24
      routes:
        - to: 10.90.2.0/24
          scope: link
          table: 101
        - to: 10.90.2.0/24
          scope: link
          table: 102
        - to: default
          via: 10.90.2.1
          table: 102
      routing-policy:
        - from: 10.90.2.10/32
          table: 102
          priority: 10020
~~~

Có ba default IPv4 trong thiết kế, nhưng nằm ở ba table khác nhau: main, 101 và 102. Chúng không phải ba ứng viên được xếp hạng bằng một metric chung.

Các entry `10.90.1.0/24` được khai báo dưới NIC A vì mạng đó trực tiếp qua A, kể cả khi entry thuộc table 102. Tương tự, các entry `10.90.2.0/24` đều ở NIC B. Vị trí trong YAML xác định interface của route; `table` xác định bảng chứa route.

Không chuyển route trực tiếp của mạng A xuống dưới NIC B để “cho đủ route trong bảng B”. Làm vậy thay đổi interface của route và phá ý nghĩa topology.

Ví dụ source routing chính thức giúp đối chiếu khái niệm rule/table; nội dung route phải được thiết kế theo các mạng thật của bạn. Xem [Netplan Source Routing](https://netplan.readthedocs.io/en/stable/examples/#how-to-configure-source-routing).

### 5.5. Đọc ba lookup bằng tay

**Lookup 1: nguồn B tới endpoint.**

~~~text
from 10.90.2.10 → to 10.90.9.10
local rule không đưa đích remote thành địa chỉ local
rule 10010 không khớp nguồn
rule 10020 khớp → lookup table 102
table 102 không có prefix đích cụ thể hơn default
default → via 10.90.2.1 → enp2s0
~~~

Main default metric 100 không cạnh tranh trực tiếp với kết quả này.

**Lookup 2: nguồn B tới router A.**

~~~text
from 10.90.2.10 → to 10.90.1.1
rule 10020 → lookup table 102
10.90.1.0/24 cụ thể hơn default
route trực tiếp → enp1s0
~~~

Policy theo nguồn không có nghĩa mọi đích đều bắt buộc đi NIC chứa nguồn. Đường nội bộ được thiết kế bằng các route cụ thể. Router A còn phải chấp nhận traffic với source thuộc subnet B và biết đường trả lời; phép lookup chỉ giải thích chiều ra trên VM.

**Lookup 3: ứng dụng chưa bind source tới endpoint.**

Main default cung cấp đường qua A khi chưa có selector khác làm thay đổi quyết định trong fixture này. Kernel chọn source phù hợp cho đường đó. Kiểm tra bằng route get không source và bằng quan sát ứng dụng; không lấy kết luận này để suy diễn về ứng dụng bind B.

### 5.6. Vì sao không cần tên bảng trong rt_tables

Các lệnh và YAML trong bài dùng table ID số. Không cần sửa `/etc/iproute2/rt_tables` chỉ để table 101 hoạt động.

Tên bảng có thể giúp con người đọc, nhưng một tên mới không tự tạo route hoặc rule. Tránh ID dành riêng như `0`, `253`, `254`, `255`; đồng thời phải tránh ID custom đã được dùng trong môi trường. “Không nằm trong nhóm dành riêng” chưa đủ để chứng minh một ID còn trống.

Nếu table 101 hoặc 102 đã có dữ liệu, dừng việc dùng các số mẫu đó. Chọn bộ ID/priority khác đã được quản lý lab phân bổ rồi cập nhật nhất quán toàn bộ ma trận, YAML và lệnh kiểm tra; không xóa dữ liệu lạ để giải phóng số.

## 6. Hiểu các trường dễ nhầm

### 6.1. Hai vị trí của from

| Vị trí | Vai trò | Không làm được |
|---|---|---|
| `routing-policy[].from` | Selector địa chỉ nguồn để chọn rule | Không tự gán IP cho NIC |
| `routes[].from` | Nguồn ưu tiên cho traffic dùng route theo backend | Không phải selector source-policy và không phải SNAT |
| `ip route get ... from ...` | Mô phỏng lookup với source được chỉ định | Không tự gửi packet hay bind ứng dụng khác |

Chỉ vì hai khóa đều tên `from` không có nghĩa chúng thay thế nhau. Nếu muốn traffic **đã có source B** dùng table B, bạn cần rule thích hợp. Nếu muốn ứng dụng thực sự sử dụng B, cần cơ chế chọn/bind nguồn tương ứng của ứng dụng hoặc thiết kế route/source rõ ràng.

Không dùng `routes[].from` để giả mạo một địa chỉ không được cấp cho host. Bài không cần trường đó vì mỗi uplink có một địa chỉ và phép thử truyền source tường minh.

Schema, hỗ trợ renderer và các trường route/policy được mô tả trong [Netplan YAML: Routing](https://netplan.readthedocs.io/en/stable/netplan-yaml/#routing).

### 6.2. Scope link khác on-link

Route `to: 10.90.2.0/24` không có `via`, gắn NIC B và `scope: link` diễn tả mạng đích trực tiếp trên link B trong lab IPv4.

`on-link: true` có vai trò cho các thiết kế next hop đặc biệt đã được xác nhận. Nó không sửa dây mạng, VLAN, prefix sai hay một gateway không tồn tại. Trong fixture, cả hai gateway đều thuộc subnet trực tiếp tương ứng nên không cần thêm khóa đó.

Khi báo “gateway invalid/unreachable”, kiểm tra địa chỉ/prefix/interface và thiết kế next hop. Không thêm `on-link: true` như phản xạ để bỏ qua một lỗi topology.

### 6.3. Destination rule có thể là ngoại lệ có chủ đích

Có thể cần một rule theo `to` trước các source rule để xử lý mạng quản trị bằng một table riêng. Tuy nhiên, priority phải được thiết kế trên toàn RPDB và bảng đích phải có route đúng.

Bài không đưa thêm một rule quản trị tùy ý vào YAML mẫu vì fixture không có mạng quản trị đó. Nguyên tắc là viết nhu cầu cụ thể rồi chọn selector/table; không thêm một rule rộng “cho chắc” làm che nguồn A/B.

### 6.4. Mark không tự xuất hiện khi khai báo policy

Một rule chọn theo mark chỉ hữu ích nếu có thành phần đặt mark theo thiết kế. Mark, conntrack mark và việc lưu/khôi phục mark là các chủ đề khác nhau.

Không thêm `mark` vào mẫu rồi kỳ vọng Netplan tự phân loại ứng dụng. Lab không sửa firewall, không hướng dẫn tạo một hệ thống đánh dấu packet và không dùng mark làm lời giải cho một lỗi source-address chưa hiểu.

## 7. Đường về và những giới hạn phải kiểm chứng

### 7.1. Cấu hình chiều đi chỉ là một nửa

Giả sử packet từ `10.90.2.10` đi đúng router B tới endpoint. Endpoint cần đường trả về địa chỉ đó. Một router trung gian có thể không biết subnet B; một hệ thống lọc có thể không chấp nhận source đó trên uplink nhận.

Các bằng chứng cần phân biệt:

| Bằng chứng | Chứng minh được | Chưa chứng minh được |
|---|---|---|
| `netplan generate` thành công | Cấu hình được parser/generator chấp nhận ở mức đó | Link/upstream hoạt động |
| `ip route get` trả NIC/gateway mong đợi | Lookup local cho input đã truyền | Packet ra/đáp lại được |
| Neighbor gateway có trạng thái hợp lệ | Một phần kết nối tới next hop | Endpoint remote có đường về |
| Ping bind source thành công | ICMP hai chiều trong phép thử đó | Mọi TCP/UDP, DNS hoặc phiên cũ |
| Gọi dịch vụ kiểm thử thành công | Dịch vụ đó qua điều kiện thử | HA đầy đủ khi thay uplink |

Không biến một dòng `via ... dev ...` thành bằng chứng “Internet đã hoạt động”.

### 7.2. Reverse-path filtering

IPv4 `rp_filter` là một kiểm tra nguồn ở phía nhận. Theo tài liệu kernel:

- `0`: không xác thực nguồn bằng cơ chế này.
- `1`: strict; kiểm tra reverse path và interface theo FIB.
- `2`: loose; kiểm tra nguồn có thể đạt qua một interface nào đó.
- Giá trị hiệu lực sử dụng giá trị lớn hơn giữa `conf/all` và interface liên quan.

Một mô hình bất đối xứng có thể tương tác với kiểm tra này. Bản phân phối hoặc cấu hình máy có thể đặt khác mặc định kernel. Xem [Linux Kernel IP Sysctl: rp_filter](https://docs.kernel.org/networking/ip-sysctl.html#rp-filter).

Chỉ đọc các giá trị trong lab:

~~~bash
sysctl net.ipv4.conf.all.rp_filter
sysctl net.ipv4.conf.default.rp_filter
sysctl net.ipv4.conf.enp1s0.rp_filter
sysctl net.ipv4.conf.enp2s0.rp_filter
~~~

Đổi tên NIC trong lệnh nếu fixture dùng tên khác. Không thay tất cả thành 0 khi ping chưa thành công. Trước hết xác định lookup, chiều nhận, đường về và các cơ chế lọc hiện có. Nếu thiết kế thật cần điều chỉnh, phải đánh giá theo vai trò host/router và yêu cầu xác thực nguồn; đó là thay đổi riêng ngoài lab này.

`conf/default` liên quan giá trị mặc định cho interface mới, không thay thế việc đọc từng interface hiện đang dùng.

### 7.3. Policy routing không bật forwarding

Gửi traffic do chính host phát sinh và chuyển tiếp traffic cho một host khác là hai tình huống khác nhau. Thêm source rule không tự làm VM chuyển tiếp packet.

Bài chỉ có thể đọc:

~~~bash
sysctl net.ipv4.ip_forward
~~~

Không thay giá trị. Chuyển một host thành router còn cần thiết kế mạng, kiểm soát truy cập, đường về và vận hành riêng. Tài liệu kernel mô tả `ip_forward` và lưu ý việc đổi biến này có tác động tới các thiết lập mặc định liên quan. Xem [Linux Kernel IP Sysctl](https://docs.kernel.org/networking/ip-sysctl.html).

### 7.4. IPv4 và IPv6 cần ma trận riêng

Các lệnh `ip -4` và địa chỉ trong lab chỉ kiểm tra IPv4. Một ứng dụng dùng hostname có thể chọn IPv6 trước và đi một đường khác.

Khi khảo sát dual stack, đọc riêng:

~~~bash
ip -6 address show
ip -6 rule show
ip -6 route show table main
~~~

Default router IPv6 thường được học từ Router Advertisement trong một thiết kế tự động, không phải mặc nhiên từ DHCPv6. DHCPv4 overrides không quản lý RA. Các khóa RA mới cũng không được giả định đã có trên mọi Ubuntu LTS.

Fixture chính dùng các segment IPv4 riêng; không có router quảng bá IPv6 ngoài dự kiến. Nếu lab thật có IPv6, phải ghi nhận và thiết kế thêm thay vì tuyên bố cấu hình này đã xử lý cả hai family.

### 7.5. DNS là luồng traffic và cũng là policy resolver

Trong fixture dùng endpoint số nên không cần thay DNS. Trên máy có `systemd-resolved`, có thể đọc:

~~~bash
resolvectl status
~~~

Nếu câu hỏi thực tế liên quan một tên miền nội bộ, cần biết query do resolver/link nào xử lý, DNS server ở subnet nào và route tới server đó. Một ping địa chỉ số thành công không giải thích một query split DNS bị gửi sai nơi.

Không ghi đè `/etc/resolv.conf` để thử chữa route metric. Nếu máy dùng resolver khác, công cụ và mô hình quản lý phải theo resolver đang hoạt động.



## 8. Thực hành cấu hình source routing trên VM riêng

### 8.1. Điều kiện trước khi thao tác

Chỉ chuyển sang phần ghi khi đáp ứng đủ:

1. Có VM dùng riêng và console hypervisor đang mở; có thể đăng nhập bằng console khi mạng mất.
2. Snapshot hoặc phương án khôi phục VM đã có, không ảnh hưởng công việc khác.
3. Hai NIC, hai segment, router và endpoint đúng topology được cấp.
4. VM đang được networkd quản lý ở các NIC này; không cần đổi renderer.
5. Một tệp Netplan nguồn có sẵn được xác nhận quản lý riêng hai NIC lab.
6. Không có cloud-init, công cụ cấu hình, GUI hoặc tiến trình khác cùng ghi tệp trong buổi thử.
7. Table 101/102 và priority 10010/10020 chưa được dùng.
8. Không có đường quản trị, VPN, container, bridge hoặc workload cần giữ nằm ngoài thiết kế đã biết.
9. Đã biết điều kiện ICMP/dịch vụ và đường về tại endpoint.
10. Có thời gian đọc kết quả trước khi xác nhận `netplan try`.

Nếu chỉ có một phiên SSH vào máy từ xa và chưa có console, chưa đủ điều kiện thực hành ghi. Có thể làm phần phân tích và thu thập read-only trên máy được phép.

Không lấy mẫu này apply vào laptop đang làm việc chỉ vì cũng có hai interface. Một interface Wi-Fi, VPN hay bridge không tương đương Ethernet của fixture.

### 8.2. Thu baseline theo từng lớp

Các lệnh sau chỉ đọc trạng thái:

~~~bash
cat /etc/os-release
dpkg-query -W netplan.io
netplan --help
ip -br link
ip -4 -br address
ip -4 rule show
ip -4 route show table main
ip -4 route show table all
networkctl status enp1s0
networkctl status enp2s0
~~~

Đối chiếu tên NIC/MAC với cấu hình hypervisor; không chỉ nhìn một interface đang UP. Ghi phiên bản Netplan, backend, tên NIC và nguồn cấp address hiện có.

Nếu hệ thống không có một lệnh/option ở bản cài, đọc help/man tương ứng và ghi giới hạn; không nâng cấp Netplan giữa bài để làm output giống mẫu.

Xem riêng ID dự định dùng:

~~~bash
ip -4 route show table 101
ip -4 route show table 102
~~~

Một bảng chưa tồn tại có thể cho output trống hoặc thông báo liên quan FIB/table tùy bản công cụ. Không dùng một exit code đơn lẻ để kết luận ID được phân bổ cho bạn: phải đọc RPDB, toàn bộ route liên quan và xác nhận quy ước của lab.

Tìm trong `ip -4 rule show` xem có priority 10010/10020 hoặc lookup 101/102 chưa. Rule có thể trỏ vào một table hiện trống; đó vẫn là dấu hiệu ID đã được sử dụng.

Baseline tối thiểu:

~~~text
Ubuntu/Netplan:
Renderer thực tế của NIC A/B:
NIC A, MAC, segment:
NIC B, MAC, segment:
Addresses hiện tại:
Main default hiện tại:
Rule hiện có:
Table/priority dự kiến đã được xác nhận chưa dùng:
Endpoint và đường về:
Console/snapshot:
~~~

Không đưa credential hay thông tin nhận dạng không cần thiết vào báo cáo công khai.

### 8.3. Xác định nguồn và cấu hình sau merge

Liệt kê các thư mục Netplan đang tồn tại và đọc đúng các tệp liên quan trên VM lab:

~~~bash
sudo ls -l /etc/netplan
~~~

Nếu có `/lib/netplan` hoặc `/run/netplan` thì kiểm tra nguồn tương ứng. Không chỉ đọc tệp vừa định sửa rồi bỏ qua nguồn khác có cùng NIC.

Các tệp có tên khác nhau được xét theo thứ tự tên; mapping được hợp nhất, scalar có thể bị ghi đè, sequence thường được nối. Tệp cùng tên còn có quy tắc shadow giữa thư mục. Vì thế thêm một tệp tên lớn hơn không bảo đảm xóa address/route/rule cũ. Xem [Netplan Generate: Handling Multiple Files](https://netplan.readthedocs.io/en/stable/netplan-generate/#handling-multiple-files).

Đọc nhánh đã merge của hai NIC:

~~~bash
sudo netplan get network.ethernets.enp1s0
sudo netplan get network.ethernets.enp2s0
~~~

`netplan get` thể hiện cấu hình Netplan đã hợp nhất, không phải ảnh chụp đầy đủ runtime kernel. Đối chiếu nó với address/rule/route đang chạy. Xem [Netplan Get](https://netplan.readthedocs.io/en/stable/netplan-get/).

Nếu phiên bản không có `get`, dùng tài liệu của bản cài và đọc các nguồn theo quy tắc merge; không mặc định runtime chính là YAML hiện trên đĩa.

Một tệp có dấu hiệu “generated by cloud-init” cần được xử lý ở nguồn quản lý phù hợp trước khi chọn nó cho lab. Bài không tự vô hiệu hóa cloud-init hay ghi đè cấu hình do hệ thống khác quản lý.

### 8.4. Chốt tệp được phép sửa

Giả sử người quản lý lab đã chuẩn bị tệp **có sẵn**:

~~~text
/etc/netplan/60-multinic-lab.yaml
~~~

Tên này là ví dụ; phải thay bằng tệp đã xác minh của fixture. Không tạo tệp này để phủ lên một cấu hình chưa hiểu.

Trong Bash của VM, đặt biến cho đúng đường dẫn đó:

~~~bash
NETPLAN_POLICY_FILE=/etc/netplan/60-multinic-lab.yaml
sudo test -f "$NETPLAN_POLICY_FILE"
sudo test ! -L "$NETPLAN_POLICY_FILE"
sudo stat -c '%U:%G %a %F %n' -- "$NETPLAN_POLICY_FILE"
sudo cat -- "$NETPLAN_POLICY_FILE"
~~~

Mỗi phép kiểm tra phải thành công; nếu tệp không phải regular file, là symlink, hoặc nội dung không đúng nguồn đã xác định thì dừng. Không thay sang tệp bất kỳ chỉ để đi tiếp.

Nguồn này phải chứa riêng các definition lab phù hợp; nếu còn interface/workload ngoài phạm vi, không thay nguyên tệp bằng YAML ở mục 5.

### 8.5. Sao lưu ra ngoài các thư mục merge

Tạo thư mục backup riêng, không tạo một bản `.yaml` thứ hai trong các thư mục Netplan:

~~~bash
NETPLAN_POLICY_BACKUP=$(sudo mktemp -d /var/tmp/netplan-policy-backup.XXXXXX)
printf '%s\n' "$NETPLAN_POLICY_BACKUP"
sudo stat -c '%U:%G %a %F %n' -- "$NETPLAN_POLICY_BACKUP"
~~~

Dừng nếu `mktemp` lỗi, biến rỗng hoặc đường dẫn không phải thư mục mới dưới `/var/tmp/netplan-policy-backup.*`. Kỳ vọng thư mục root sở hữu và mode 700.

Sao lưu nguyên tệp, giữ metadata:

~~~bash
sudo cp -a -- "$NETPLAN_POLICY_FILE" "$NETPLAN_POLICY_BACKUP/original.yaml"
sudo cmp -- "$NETPLAN_POLICY_FILE" "$NETPLAN_POLICY_BACKUP/original.yaml"
sudo stat -c '%U:%G %a %F %n' -- "$NETPLAN_POLICY_BACKUP/original.yaml"
~~~

`cmp` phải thành công trước khi sửa. Ghi đường dẫn backup vào ghi chú riêng để còn tìm được khi mở console khác; biến shell không tự tồn tại ở phiên mới.

Backup một tệp chỉ đủ cho lab vì đã giới hạn nguồn thay đổi vào đúng tệp đó. Trong môi trường có nhiều nguồn liên quan, kế hoạch backup/khôi phục phải bao trùm tập nguồn thực sự được sửa.

### 8.6. Sửa đúng nguồn đã chốt

Mở:

~~~bash
sudoedit "$NETPLAN_POLICY_FILE"
~~~

Nhập YAML ở mục 5 sau khi đối chiếu lại hai NIC, IP, gateway, table và priority. Dùng dấu cách cho indentation; không dùng tab. Giữ `table` trong từng entry route/rule thích hợp.

Đặt quyền cho tệp lab theo yêu cầu Netplan, rồi đọc lại:

~~~bash
sudo chown root:root -- "$NETPLAN_POLICY_FILE"
sudo chmod 600 -- "$NETPLAN_POLICY_FILE"
sudo cat -- "$NETPLAN_POLICY_FILE"
sudo netplan get network.ethernets.enp1s0
sudo netplan get network.ethernets.enp2s0
~~~

Việc đặt quyền này chỉ áp dụng đúng regular file nguồn đã xác minh. Không dùng wildcard để đổi quyền cả hệ thống.

Đối chiếu cấu hình merge với ma trận, đặc biệt:

- Chỉ một main default IPv4 trong fixture.
- Default qua A trong table 101, qua B trong table 102.
- Cả hai prefix trực tiếp có trong mỗi custom table.
- Không còn address DHCP/tĩnh hoặc rule cũ ngoài chủ đích.
- Không có renderer ở một nguồn khác làm đổi người quản lý NIC.

Đây là bước đọc trước áp thử; YAML trên đĩa chưa chứng minh runtime đã thay.

### 8.7. Generate và đọc lỗi thật

Trong một shell đang hoạt động bình thường sau boot:

~~~bash
sudo netplan --debug generate
NETPLAN_POLICY_GENERATE_RC=$?
printf 'generate_rc=%s\n' "$NETPLAN_POLICY_GENERATE_RC"
~~~

Gán biến ngay sau lệnh để giữ đúng exit code. Nếu khác 0, dừng trước `try`; sửa đúng thông báo và kiểm tra lại merge.

Generate chuyển YAML thành cấu hình backend; chạy ở thời điểm vận hành thông thường không tương đương apply cấu hình mạng. Nó cũng không thử truy cập gateway hay endpoint. Xem [Netplan Generate](https://netplan.readthedocs.io/en/stable/netplan-generate/).

Không bỏ qua cảnh báo xung đột default route bằng cách đổi một metric ngẫu nhiên. Trước hết xác định route thuộc family/table nào và đến từ nguồn nào. Nếu generator báo khóa chưa hỗ trợ, đối chiếu phiên bản và backend thay vì tìm lệnh runtime để đi vòng.

Debug output có thể chứa thông tin cấu hình. Lab không có secret; ở hệ thống thật phải xử lý thông tin nhạy cảm trước khi chia sẻ.

### 8.8. Áp thử có cửa sổ khôi phục

Từ console hypervisor, với console thứ hai sẵn để kiểm tra:

~~~bash
sudo netplan try --timeout 180
~~~

Không truyền `--config-file` để “thử độc lập” tệp mẫu: tùy chọn đó thêm cấu hình vào các nguồn thông thường theo cơ chế lệnh, không phải lời hứa cô lập toàn bộ cấu hình hiện có.

Trong thời gian chờ xác nhận, dùng console thứ hai làm các bước mục 9. Nếu không đủ thời gian kiểm tra, không vội xác nhận. Nếu đường đi sai hoặc mất thành phần cần có, từ chối/hết timeout theo tương tác của bản cài rồi kiểm chứng kết quả hoàn nguyên.

`netplan try` có cơ chế quay lại nếu chưa xác nhận, nhưng tài liệu yêu cầu kiểm tra sau timeout/cancel vì có các trường hợp rollback không như kỳ vọng. Phải xem cả đĩa và runtime trước một lần reboot. Xem [Netplan Try](https://netplan.readthedocs.io/en/stable/netplan-try/).

Chỉ xác nhận khi các tiêu chí đã đề ra đều đạt. Sau một lần `try` đã xác nhận thành công, không cần thêm một lần `apply` chỉ để “lưu”; YAML nguồn đã được ghi và trạng thái thử đã được giữ lại theo quy trình đó.

## 9. Kiểm chứng theo ma trận, không chỉ nhìn interface UP

### 9.1. Address và backend

~~~bash
ip -4 -br address show dev enp1s0
ip -4 -br address show dev enp2s0
networkctl status enp1s0
networkctl status enp2s0
~~~

Kiểm tra đúng hai address/prefix, carrier/setup state và dấu hiệu backend lỗi. Không yêu cầu mọi chữ trong output giống một ảnh mẫu vì bản Ubuntu/systemd có thể khác.

Nếu một NIC không có carrier, không dùng kết quả route get làm bằng chứng rằng link vật lý/ảo đã hoạt động.

### 9.2. Rule theo đúng thứ tự

~~~bash
ip -4 rule show
~~~

Phần liên quan dự kiến, có thể khác cách in selector:

~~~text
0:       from all lookup local
10010:   from 10.90.1.10 lookup 101
10020:   from 10.90.2.10 lookup 102
32766:   from all lookup main
32767:   from all lookup default
~~~

Phải đọc cả các rule khác nếu có. Một rule rộng priority 9000 có thể quyết định lookup trước cả hai rule source, dù hai dòng 10010/10020 vẫn tồn tại.

Nếu có rule trùng selector/priority ngoài kế hoạch, không xóa bằng `ip rule flush`. Tìm nguồn tạo nó và quay lại baseline hoặc xử lý đúng nguồn đã được phân công.

### 9.3. Đọc từng table

~~~bash
ip -4 route show table main
ip -4 route show table 101
ip -4 route show table 102
~~~

Rút ra nội dung thay vì chỉ đếm dòng:

~~~text
main:
  10.90.1.0/24 trực tiếp qua enp1s0
  10.90.2.0/24 trực tiếp qua enp2s0
  default qua 10.90.1.1, metric 100

101:
  10.90.1.0/24 trực tiếp qua enp1s0
  10.90.2.0/24 trực tiếp qua enp2s0
  default qua 10.90.1.1

102:
  10.90.1.0/24 trực tiếp qua enp1s0
  10.90.2.0/24 trực tiếp qua enp2s0
  default qua 10.90.2.1
~~~

Đây là nội dung kỳ vọng của fixture, không phải output đã thực thi. Những trường `proto`, `src`, `scope` hoặc cách sắp xếp có thể khác. Một bảng đủ route nhưng rule không chọn nó vẫn chưa đạt yêu cầu.

### 9.4. Lookup có và không có source

~~~bash
ip -4 route get 10.90.9.10
ip -4 route get 10.90.9.10 from 10.90.1.10
ip -4 route get 10.90.9.10 from 10.90.2.10
ip -4 route get 10.90.1.1 from 10.90.2.10
ip -4 route get 10.90.2.1 from 10.90.1.10
~~~

Ma trận cần ghi:

| Phép lookup | Điều cần xác nhận |
|---|---|
| Endpoint, không source | Đường mặc định dự kiến của fixture qua A; ghi source được chọn |
| Endpoint, source A | Qua gateway A/NIC A, policy table 101 theo rule |
| Endpoint, source B | Qua gateway B/NIC B, policy table 102 theo rule |
| Router A, source B | Route trực tiếp mạng A qua NIC A trong table 102 |
| Router B, source A | Route trực tiếp mạng B qua NIC B trong table 101 |

Route get thực hiện lookup và hiển thị kết quả theo input, không gửi phép kiểm tra tới endpoint. Việc thêm `from` là quan trọng để mô phỏng nguồn đã biết. Xem [ip-route(8): route get](https://man7.org/linux/man-pages/man8/ip-route.8.html).

Ghi gateway, device, table nếu được in và source. Nếu output không in một trường, đối chiếu rule/table thay vì tự điền nó như bằng chứng đã quan sát.

### 9.5. Kiểm tra next hop và phép thử hai chiều

Đọc neighbor:

~~~bash
ip -4 neigh show dev enp1s0
ip -4 neigh show dev enp2s0
~~~

Neighbor trống trước khi có traffic không luôn là lỗi. Trạng thái `FAILED` hoặc `INCOMPLETE` tới gateway sau phép thử thích hợp là manh mối link/VLAN/gateway, cần đối chiếu cùng topology.

Nếu fixture cho phép ICMP từ hai source tới endpoint, chạy hai phép thử hữu hạn:

~~~bash
ping -4 -I 10.90.1.10 -c 2 -W 2 10.90.9.10
ping -4 -I 10.90.2.10 -c 2 -W 2 10.90.9.10
~~~

Ở đây `-I` nhận địa chỉ nguồn đã được gán cho host. Không thay bằng một địa chỉ không có trên VM. Mỗi lệnh chỉ thử endpoint đã được chuẩn bị, không mở rộng sang một dải địa chỉ.

Kết quả cần được đọc cùng route get cho cùng source. Ping thành công là bằng chứng ICMP trong lần thử đó; không đủ kết luận về mọi ứng dụng. Nếu endpoint không hỗ trợ ICMP theo hợp đồng lab, dùng phép kiểm tra dịch vụ hữu hạn do quản lý lab cung cấp và có cách bind source tương ứng.

Không tự tắt firewall để làm ping xanh. Ghi “ICMP không thuộc điều kiện kiểm tra” khác “định tuyến thất bại”; dùng dữ liệu đúng lớp để phân biệt.

### 9.6. Tiêu chí xác nhận trong cửa sổ try

Xác nhận khi:

- Đúng address/NIC và backend không báo lỗi liên quan.
- Có đúng source rule với priority được cấp; không có rule trước đó làm sai mục tiêu.
- Main và hai custom table khớp ma trận.
- Ba lookup tới endpoint và hai lookup subnet trực tiếp đều đúng.
- Phép thử endpoint theo hợp đồng lab đạt từ hai source.
- Console và chức năng quản trị đã được đưa vào tiêu chí vẫn hoạt động.
- Không cần thay sysctl, NAT hoặc firewall ngoài kế hoạch.

Nếu chỉ phần parser và lookup đạt nhưng thiếu đường về, ghi rõ “lookup đạt, kết nối chưa đạt” và chưa xác nhận thiết kế hoàn chỉnh.

Sau khi đã xác nhận, đọc lại rule/table/lookup để có bằng chứng trạng thái được giữ. Tệp đúng và runtime đúng là hai nội dung cần đối chiếu, không suy ra cái này từ cái kia.

## 10. Hoàn nguyên đúng nguồn và xác nhận baseline

### 10.1. Sau timeout/cancel

Dùng console đọc lại:

~~~bash
ip -4 -br address
ip -4 rule show
ip -4 route show table main
ip -4 route show table 101
ip -4 route show table 102
sudo cat -- "$NETPLAN_POLICY_FILE"
~~~

Nếu đang ở shell mới, đặt lại biến bằng các đường dẫn đã ghi, kiểm tra chúng trước khi dùng. Không giả định biến ở console cũ đã truyền sang console mới.

So sánh với baseline, không chỉ kiểm tra “ping lại được”. Tệp có thể còn chứa cấu hình mới trong khi runtime đã quay lại, hoặc runtime còn thành phần cần xử lý. Không reboot trước khi biết cấu hình trên đĩa sẽ tạo trạng thái nào.

### 10.2. Khôi phục nguyên tệp đã sở hữu

Chỉ làm khi chắc chắn không có chỉnh sửa của người khác/công cụ khác sau backup. Xác minh đường dẫn nguồn và backup:

~~~bash
printf '%s\n' "$NETPLAN_POLICY_FILE" "$NETPLAN_POLICY_BACKUP"
sudo test -f "$NETPLAN_POLICY_BACKUP/original.yaml"
sudo test ! -L "$NETPLAN_POLICY_FILE"
sudo cat -- "$NETPLAN_POLICY_BACKUP/original.yaml"
~~~

Dừng nếu không còn chắc tệp nào là nguồn ban đầu. Nếu tất cả khớp phạm vi lab:

~~~bash
sudo cp -a -- "$NETPLAN_POLICY_BACKUP/original.yaml" "$NETPLAN_POLICY_FILE"
sudo cmp -- "$NETPLAN_POLICY_BACKUP/original.yaml" "$NETPLAN_POLICY_FILE"
sudo netplan --debug generate
NETPLAN_POLICY_RESTORE_RC=$?
printf 'restore_generate_rc=%s\n' "$NETPLAN_POLICY_RESTORE_RC"
~~~

Chỉ tiếp tục khi generate thành công. Việc chép backup mới khôi phục nội dung trên đĩa, chưa tự bảo đảm runtime đã trở lại.

Từ console, thử cấu hình baseline và xác nhận sau kiểm tra:

~~~bash
sudo netplan try --timeout 180
~~~

Đọc lại address, rule, route và chức năng baseline. Nếu backend/runtime chưa trở về như dự kiến, giữ console và chẩn đoán thành phần cụ thể theo bản cài; không thêm lệnh flush toàn bộ để làm output trống.

### 10.3. Dọn theo quyền sở hữu thay đổi

Vì baseline ban đầu không sử dụng table/priority mẫu, trạng thái hoàn nguyên cần không còn hai rule lab và route lab đã thêm. So sánh với baseline để phân biệt route do lab tạo và dữ liệu có từ trước.

Không chạy:

~~~text
ip rule flush
ip route flush table all
xóa toàn bộ /etc/netplan
restart mọi dịch vụ mạng
~~~

Đây là các thao tác quá rộng so với thay đổi đã được phân công, không phải bước khôi phục của bài.

Giữ backup và ghi chú cho tới khi baseline được xác minh. Nếu cần xóa backup sau buổi học, chỉ xóa đúng thư mục backup đã xác minh theo quy định lab, không dùng wildcard bao trùm các phiên khác. Bài không yêu cầu dọn backup ngay.

Một lần reboot có kiểm soát có thể là bước kiểm chứng persistence riêng sau khi nội dung đĩa được chốt và có console. Nó không thay thế việc kiểm tra runtime, cũng không phải phép thử failover.

## 11. Nhánh quan sát metric DHCP

Phần này là nhánh riêng trên fixture dùng DHCP, không apply chồng lên lab static source routing ở trên.

Nếu quản lý lab cung cấp VM hai NIC DHCP với metric 100/200, có thể chỉ đọc:

~~~bash
sudo netplan get network.ethernets.enp1s0
sudo netplan get network.ethernets.enp2s0
ip -4 route show table main
ip -4 rule show
networkctl status enp1s0
networkctl status enp2s0
~~~

Ghi từng route default thực sự được lease/backend cài, metric, gateway và các route cụ thể. Nếu cả hai default hợp lệ cùng bảng, phân tích route ưu tiên cho một destination cụ thể bằng route get.

Không dùng việc DHCP server cấp một gateway khác mẫu làm lý do đổi gateway tĩnh đoán mò. Không biến một phép đọc lease thành thay đổi DHCP server.

Với một bài thực hành metric được phân công riêng, phải có baseline, backup, generate, try, kiểm chứng và khôi phục tương tự. Mẫu ở mục 4 chỉ mô tả policy metric; nó không thay toàn bộ quy trình thay đổi.

Không rút card, tắt uplink hoặc làm hỏng router trong lab này để kiểm tra “HA”. Một bài fault injection cần phạm vi và tiêu chí riêng, đặc biệt khi source, NAT hoặc phiên TCP đang tồn tại có thể thay đổi.



## 12. Chẩn đoán theo triệu chứng

### 12.1. Thứ tự kiểm tra

Đi từ input đến kết quả:

~~~text
Ứng dụng có source/family/context gì?
  → RPDB có rule nào được xét trước?
  → Rule thực sự dẫn tới table nào?
  → Table có route đích cụ thể và next hop nào?
  → Address/link/neighbor của đường đó thế nào?
  → Gateway/upstream có chuyển và có đường về không?
  → Các cơ chế lọc và dịch vụ cho phép phép thử nào?
  → DNS hoặc ứng dụng có đang dùng đường khác không?
~~~

Mỗi bước trả lời một câu hỏi. Đừng dùng việc restart networkd làm bước thay thế cho việc xác định table đang được lookup.

### 12.2. Bảng khoanh vùng

| Triệu chứng | Cần đọc trước | Khả năng cần phân biệt | Hướng xử lý theo phạm vi |
|---|---|---|---|
| Generate báo lỗi YAML | Dòng báo lỗi và nhánh merge | Indentation, kiểu dữ liệu, khóa chưa hỗ trợ | Sửa nguồn lab, generate lại trước try |
| Generate báo default conflict | Mọi route default cùng family/table trong merge | Route cũ bị nối, nhiều nguồn cùng cấu hình | Chốt nguồn và thiết kế table, không đổi số tùy ý |
| Rule có nhưng table không có route mong đợi | Table chỉ định, log backend liên quan | Route không được sinh/cài hoặc nằm nhầm table | Đối chiếu entry route và backend |
| Source B tới endpoint lại qua A | RPDB đầy đủ, lookup có `from B` | Rule trước bắt traffic; source selector không khớp; bảng B có route sai | Sửa rule/table nguồn sau khi hiểu bằng chứng |
| Không-source đi A, source B đi B | Hai lookup với input khác nhau | Hành vi đúng của fixture | Không hạ metric B để “sửa” kết quả đúng |
| Source B tới mạng A lại qua router B | Nội dung table 102 | Thiếu route trực tiếp/ngoại lệ, default B bắt đích | Bổ sung route đúng theo thiết kế qua NIC A |
| Route get đúng nhưng endpoint không trả | Address, neighbor, đường về và điều kiện endpoint | Link/upstream/filter/dịch vụ, không chỉ RPDB | Khoanh vùng hai chiều, không tắt lọc đại trà |
| Một hostname đi khác ping IPv4 | Family được ứng dụng chọn, IPv6 route, resolver | AAAA/IPv6 hoặc DNS policy khác | Kiểm tra riêng family và query liên quan |
| Reboot trở lại cấu hình khác | Nguồn trên đĩa và chủ quản lý | Generator/automation, tệp chưa đúng nguồn | Giải quyết tại nguồn quản lý, giữ console |
| Chỉ TCP cũ lỗi sau đổi uplink | Source/NAT/state và thời điểm | Phiên phụ thuộc địa chỉ/đường cũ | Không tuyên bố metric bảo toàn phiên |
| Custom table có default nhưng thiếu mạng nội bộ | Lookup đích nội bộ có source | Rule sớm che route main | Hoàn thiện route/exception trước xác nhận |
| NM không cài policy như dự kiến | Phiên bản, priority, profile thực sự quản lý NIC | Hỗ trợ khác networkd, profile khác kích hoạt | Dùng quy trình đúng backend, không đổi renderer tùy tiện |

Nếu máy dùng NetworkManager, các command networkd không phải bằng chứng quản lý đầy đủ của profile. Quy trình tương đương phải đọc connection đang active bằng công cụ của NetworkManager và kiểm tra hỗ trợ của Netplan/backend tại bản cài. Bài thực hành chính cố ý giữ networkd đã có để không trộn bài policy routing với việc di chuyển renderer.

### 12.3. Một ca chẩn đoán hoàn chỉnh

Dữ liệu:

~~~text
Source B đã được gán đúng NIC B.
Rule 10020 chọn table 102.
Table 102 có default via router B và hai prefix trực tiếp.
route get endpoint from B trả enp2s0 via 10.90.2.1.
Ping bind B timeout.
Ping bind A thành công.
~~~

Kết luận hợp lý hiện tại: lookup local cho B phù hợp thiết kế, nhưng kết nối ICMP từ B chưa đạt. Chưa đủ dữ liệu để kết luận kernel bỏ qua metric hay Netplan không hỗ trợ policy.

Bước tiếp theo:

1. Kiểm tra NIC B/carrier và neighbor gateway B sau phép thử.
2. Xác nhận router B có đường tới endpoint.
3. Xác nhận endpoint/router có đường trả về subnet B.
4. Kiểm tra điều kiện lọc/ICMP theo hợp đồng lab.
5. Đọc `rp_filter` và thiết kế chiều nhận nếu dữ liệu cho thấy bất đối xứng.
6. Ghi bằng chứng mới, rồi quyết định sửa đúng thành phần hay hoàn nguyên.

Không bổ sung main default B như một cách thử ngẫu nhiên; lookup source B đã tìm được custom default đúng. Không thay cả bốn giá trị rp_filter trước khi xác định nguyên nhân.

### 12.4. Khi nào dừng phép thử ghi

Dừng và quay lại phân tích khi:

- Không xác định được ai quản lý tệp/NIC.
- Table/priority mẫu trùng một hệ thống có sẵn.
- Đường về hoặc địa chỉ chưa được cấp.
- Kết quả merge chứa thành phần không thuộc fixture.
- Mất console hoặc không còn khả năng hoàn nguyên.
- Cần thay router/firewall/NAT ngoài phạm vi mới hoàn thành topology.

“Dừng ghi” không có nghĩa bỏ qua bài học: vẫn có thể hoàn thành ma trận, đọc dữ liệu được phép và ghi chính xác điều kiện còn thiếu. Không ghi PASS cho kết nối chưa thực hiện hoặc không đủ fixture.

## 13. Bài tập tự kiểm tra

Hoàn thành phần này trước khi mở hướng dẫn trả lời ở mục 14.

### Bài 1. Phân biệt các con số

Có rule priority 10020, table 102 và default metric 500. Mỗi số điều khiển điều gì? Thay table 102 thành 50 có tự làm traffic ưu tiên hơn không?

### Bài 2. Longest prefix match

Trong một table:

~~~text
10.40.0.0/16 via 10.90.1.1 metric 10
10.40.8.0/24 via 10.90.2.1 metric 800
default via 10.90.1.1 metric 1
~~~

Giả sử các next hop đều hợp lệ theo topology thích hợp. Destination `10.40.8.9` chọn prefix nào? Metric 1 có làm default thắng không?

### Bài 3. Metric giữa hai table

Rule source A priority 10010 lookup table 101. Table 101 có default metric 500; main có default metric 100. Lookup có source A tới một đích remote không có route cụ thể hơn sẽ dùng bảng nào theo giả thiết rule đó trả được route? Giải thích vì sao không so trực tiếp 500 với 100 để chọn main.

### Bài 4. Ứng dụng chưa bind nguồn

Một tiến trình không bind source đi A; một tiến trình bind `10.90.2.10` đi B. Người vận hành nói phải hạ metric B vì hai tiến trình không đi cùng đường. Nhận xét theo mục tiêu của fixture.

### Bài 5. Custom default che route nội bộ

Table 102 chỉ có default qua B. Main có connected route mạng A. Source B cần gửi tới `10.90.1.1`. Vì sao connected route main chưa đủ bảo đảm đi trực tiếp qua A? Sửa thiết kế bằng cách nào?

### Bài 6. Table trống và action kết thúc

Một source rule lookup table 102 nhưng table chưa có route phù hợp. Tại sao không nên nói “mọi packet chắc chắn bị drop ngay ở rule đó”? Điều gì khác khi rule/route là unreachable hoặc prohibit?

### Bài 7. Hai DHCP default và route cụ thể

Trong cùng table, default A metric 100 và default B metric 200 đều hợp lệ. Có thêm route `10.50.8.0/24` qua B. Đích `10.50.8.25` có buộc đi A vì metric default A thấp hơn không?

### Bài 8. DHCPv4, DHCPv6 và RA

Bạn đặt `dhcp4-overrides.route-metric: 100`. Điều đó chứng minh default IPv6 cũng có metric 100 chưa? Nếu muốn kiểm tra dual stack, cần tách những dữ liệu nào?

### Bài 9. Interface UP và upstream hỏng

Link A vẫn UP, nhưng một router xa phía sau A ngừng chuyển traffic. Chỉ đặt metric A 100/B 200 có đủ để tự nhận biết và bảo đảm mọi phiên chuyển sang B không? Cần phân biệt hai loại sự kiện nào?

### Bài 10. Đường về của dịch vụ multihomed

Một client ở xa kết nối tới địa chỉ B của host. Reply của phiên dùng source B. Nếu chỉ có main default qua A, có rủi ro gì? Source policy B có thể hỗ trợ phần nào, và còn những điều kiện nào ngoài host?

### Bài 11. Các from khác nhau

Phân biệt `routing-policy[].from`, `routes[].from` và `ip route get ... from ...`. Khóa nào làm SNAT? Khóa nào gán address cho NIC?

### Bài 12. Route nằm dưới NIC nào

Bạn muốn table 102 có route trực tiếp `10.90.1.0/24` qua NIC A. Có phải đưa route đó dưới `enp2s0` vì tên bảng là 102 không? Viết fragment route ở đúng vị trí trong definition NIC.

### Bài 13. Table/priority đã có chủ

Preflight thấy một rule VPN lookup 101 và priority 10010 đang tồn tại. Có nên xóa chúng rồi dùng mẫu bài? Hãy đề xuất hai cách tiếp tục đúng phạm vi.

### Bài 14. Merge nhiều tệp

Một tệp cũ đã có một route. Bạn tạo tệp tên lớn hơn cùng NIC với sequence route mới và kỳ vọng thay toàn bộ sequence cũ. Vì sao runtime/merge có thể có cả hai? Cần xác minh gì trước try?

### Bài 15. Timeout của try

`netplan try` hết thời gian. Mạng có vẻ dùng lại đường cũ, nhưng trên đĩa vẫn là YAML mới. Có nên reboot ngay để “làm sạch” không? Mô tả các bước kiểm chứng/khôi phục phù hợp.

### Bài 16. Lookup đúng, ping thất bại

Cho dữ liệu ở ca mục 12.3. Viết một kết luận không vượt quá bằng chứng và ba kiểm tra tiếp theo. Có được gọi toàn bộ bài PASS chỉ dựa trên route get không?

### Bài 17. Thêm một prefix nội bộ

Giả sử lab mở rộng có mạng nội bộ `172.20.0.0/16` đi qua router `10.90.1.254` trên NIC A. Cả source A và B đều phải đi mạng đó qua router này, còn các đích khác giữ policy cũ.

Đề xuất vị trí/table cho route. Vì sao thêm route chỉ ở main có thể chưa đủ? Đây là bài thiết kế trên giấy, không apply thay đổi mới trong buổi lab hiện tại.

### Bài 18. Báo cáo và giới hạn

Lập báo cáo chứng minh hai source đi hai gateway theo topology. Báo cáo cần ít nhất những lớp bằng chứng nào? Hãy nêu ba kết luận mà báo cáo chưa đủ chứng minh, kể cả khi hai ping thành công.

## 14. Hướng dẫn trả lời — tách khỏi phần bài tập

### Đáp án bài 1

Priority 10020 quyết định thứ tự xét rule; table 102 là ID bảng cần lookup; metric 500 là thuộc tính ưu tiên route trong ngữ cảnh phù hợp. Đổi ID bảng không tự đổi thứ tự RPDB. Phải đổi đúng rule/action và nội dung bảng nếu thiết kế yêu cầu khác.

### Đáp án bài 2

Trong lookup đã chọn table đó, đích khớp `10.40.8.0/24` cụ thể nhất nên dùng route /24 trong giả thiết đề bài. Metric 800 không làm nó thua default metric 1 vì prefix length được xét trong lựa chọn route phù hợp. Không được bỏ qua điều kiện next hop/route hợp lệ đã nêu.

### Đáp án bài 3

Rule source A được xét trước rule main và table 101 trả default phù hợp nên kết quả có thể kết thúc ở table 101. Metric của default main không phải đối thủ chung với metric table 101. Muốn thiết kế fallback khác phải thay logic rule/table có chủ đích, không đơn thuần giảm metric main.

### Đáp án bài 4

Đó là hành vi phù hợp mục tiêu: traffic thông thường có đường qua A, traffic đã bind B được source policy dẫn qua B. Hai input lookup khác nhau nên không cần kết quả giống nhau. Phải kiểm tra source thực tế của ứng dụng trước khi sửa metric.

Nếu mục tiêu sản phẩm khác, viết lại ma trận mục tiêu trước; không coi mẫu source routing này là một bộ chia tải tự động cho ứng dụng chưa bind.

### Đáp án bài 5

Source rule B được xét trước main. Default trong table 102 khớp mọi đích IPv4 còn lại, nên có thể trả kết quả qua B trước khi main được tra.

Một cách sửa của fixture là có route trực tiếp `10.90.1.0/24` qua NIC A trong table 102, cùng những prefix nội bộ cần thiết khác. Trong hệ thống khác có thể dùng một destination rule ngoại lệ được thiết kế đúng priority/table. Không dựa vào việc main có route cụ thể để mong nó luôn được tham khảo.

### Đáp án bài 6

Lookup không tìm được route phù hợp có thể tiếp tục RPDB tới rule sau theo cơ chế/action. Ngược lại, action/route kết thúc bằng unreachable/prohibit không tương đương một bảng không có route.

Cần xem `ip rule` và các loại route thực tế. Không suy ra fallback chắc chắn chỉ từ một biểu tượng “lookup table” trong sơ đồ.

### Đáp án bài 7

Không. Route /24 cụ thể hơn default nên là route phù hợp cho đích đó trong giả thiết của bài. Metric 100/200 giúp biểu diễn thứ tự giữa các default thích hợp, không ép mọi prefix đi A.

Cũng không thể kết luận failover end-to-end từ hai con số này.

### Đáp án bài 8

Chưa. IPv4 và IPv6 có route/rule riêng; DHCPv6 và RA không phải cùng một nguồn cấu hình. Phải đọc địa chỉ, RPDB và route IPv6, nguồn RA/DHCPv6/backend và phiên bản hỗ trợ các override.

Dùng `ip -4` và `ip -6` cho từng family. Với networkd khi bật đồng thời DHCP4/6, còn phải tuân ràng buộc override của bản Netplan đang dùng.

### Đáp án bài 9

Chưa đủ. Phân biệt route/link bị rút hoặc bị backend xử lý với lỗi upstream trong khi route/link vẫn còn hợp lệ tại host. Metric không tự làm health check toàn đường.

Ngay cả khi đường mới được chọn, source/NAT/state có thể thay đổi và phiên cũ có thể hỏng. Không thể hứa bảo toàn mọi phiên từ cấu hình metric.

### Đáp án bài 10

Reply source B có thể đi A theo main trong một thiết kế thiếu source policy; upstream có thể không chấp nhận source B, NAT/stateful firewall có thể không khớp, hoặc chiều đi/về không đáp ứng yêu cầu.

Rule source B lookup bảng có route qua B hỗ trợ chọn chiều ra của reply có source đó. Vẫn cần source thực tế đúng, route/upstream/đường về, lọc và dịch vụ phù hợp. Policy không tự chứng minh hoặc sửa mọi thành phần bên ngoài host.

### Đáp án bài 11

`routing-policy[].from` chọn traffic có source phù hợp cho rule. `routes[].from` liên quan nguồn ưu tiên cho route theo backend; nó không thay selector của policy. `ip route get ... from ...` kiểm tra lookup với source đầu vào được chỉ định.

Không thành phần nào trong ba cách đó là thao tác SNAT. Không cách nào thay thế việc gán address hợp lệ bằng `addresses` hoặc cơ chế cấp phát được quản lý.

### Đáp án bài 12

Route vẫn nằm dưới definition NIC A. Table ID không đặt tên interface.

~~~yaml
enp1s0:
  # Các trường address/route khác của definition hiện có
  routes:
    - to: 10.90.1.0/24
      scope: link
      table: 102
~~~

Đây là fragment để giải thích vị trí, không phải YAML đầy đủ và không phải một definition thứ hai để chép phủ. Khi nhập vào file thật phải hợp nhất đúng sequence routes đã có của NIC A.

### Đáp án bài 13

Không xóa tài nguyên VPN để dùng số mẫu. Có thể:

- Chọn fixture/VM lab sạch đúng hợp đồng ban đầu.
- Xin bộ table/priority được cấp khác rồi cập nhật nhất quán thiết kế, YAML và phép kiểm tra trong phạm vi đã quản lý.

Không dùng `ip rule flush` hoặc flush table 101 để “làm sạch”. Nếu chưa biết chủ sở hữu, tiếp tục phần phân tích và dừng bước ghi.

### Đáp án bài 14

Sequence có thể được nối qua merge, còn scalar có cơ chế ghi đè khác. Tên tệp lớn hơn không đồng nghĩa xóa sequence cũ.

Cần xác định mọi nguồn liên quan và nhánh merge thực sự, sau đó chỉnh đúng nguồn được sở hữu. Kiểm tra address/route/rule dư, family/table và lỗi generate trước try. Nếu có automation thì xử lý quy trình quản lý trước khi sửa.

### Đáp án bài 15

Không reboot khi chưa xác minh nội dung đĩa. Đọc address/rule/route hiện tại, so sánh baseline và đọc tệp nguồn/merge. Xác minh cơ chế rollback đã trả runtime tới đâu.

Nếu cần hoàn nguyên, khôi phục đúng tệp backup không có chỉnh sửa cạnh tranh, so sánh bản khôi phục, generate và áp thử baseline từ console rồi kiểm chứng. Chép backup chỉ đổi đĩa; phải kiểm tra runtime riêng. Reboot có kiểm soát chỉ là bước sau khi đã chốt nội dung đĩa và đường khôi phục.

### Đáp án bài 16

Có thể kết luận: “Source B có lookup local qua router B đúng thiết kế; phép thử ICMP B tới endpoint chưa thành công.” Không thể kết luận tất cả thành phần đường đi đã đúng.

Ba bước tiếp theo hợp lý là kiểm tra neighbor/link B, xác nhận route/đường về ở router và endpoint, rồi đối chiếu điều kiện ICMP/lọc cùng dữ liệu chiều nhận. Có thể đọc rp_filter nếu phù hợp manh mối; không tự đổi giá trị.

Bài yêu cầu kết nối hai chiều theo hợp đồng fixture nên chưa được ghi PASS toàn bộ chỉ vì route get đúng.

### Đáp án bài 17

Theo phương án dùng route trong từng bảng, đặt route tới `172.20.0.0/16` qua `10.90.1.254` dưới NIC A trong main, table 101 và table 102. Các bản sao có table ID tương ứng; bản main không cần ghi `table`.

Fragment ý tưởng cho route thuộc table 102:

~~~yaml
- to: 172.20.0.0/16
  via: 10.90.1.254
  table: 102
~~~

Next hop phải thật sự tồn tại trên segment A, được phép chuyển tới mạng nội bộ và có đường về các source cần dùng.

Nếu chỉ thêm route ở main, source rule A/B có thể gặp custom default trước và kết thúc lookup, nên không tới route main vừa thêm. Một destination rule sớm trỏ tới bảng có route nội bộ cũng là phương án có thể thiết kế, nhưng phải xem toàn bộ thứ tự và tránh làm đổi các đích ngoài yêu cầu.

Không cần dùng `on-link: true` ở ví dụ vì gateway thuộc mạng A đã có route trực tiếp trong bảng phù hợp.

### Đáp án bài 18

Báo cáo nên có topology/địa chỉ được cấp, bản cài/renderer, nguồn cấu hình, baseline, ma trận rule/table, generate exit code, runtime từng table, lookup có source, phép kiểm tra endpoint có source và kết quả khôi phục hoặc trạng thái cuối.

Kể cả hai ping thành công, báo cáo chưa chứng minh:

- Mọi ứng dụng/TCP/UDP hoặc DNS đều đi theo cùng policy.
- Failover end-to-end và bảo toàn các phiên đang tồn tại.
- IPv6 hoặc host forwarding đã được cấu hình/kiểm chứng.
- Hành vi sau một lần reboot nếu chưa có bài kiểm tra persistence tương ứng.

Có thể chọn ba trong các giới hạn đó, nhưng không được diễn đạt ping như một chứng nhận toàn hệ thống.

## 15. Mẫu ghi nhận kết quả thực hành

Điền dữ liệu đã quan sát, để “chưa kiểm tra” ở nơi chưa có bằng chứng:

~~~text
Mục tiêu:
  Nguồn A → endpoint qua A
  Nguồn B → endpoint qua B
  Traffic chưa bind nguồn → đường thông thường qua A
  Mạng trực tiếp → route trực tiếp đúng NIC

Môi trường:
  Ubuntu:
  Netplan:
  Backend đang quản lý NIC:
  Console/snapshot:
  Tệp nguồn được sửa:
  Backup:
  Xác nhận không có nguồn cấu hình cạnh tranh:

Topology:
  NIC/MAC A, address/prefix, gateway:
  NIC/MAC B, address/prefix, gateway:
  Endpoint được phép thử:
  Điều kiện ICMP/dịch vụ:
  Đường về do ai xác nhận:

Trước thay đổi:
  Address:
  RPDB:
  Main routes:
  Table/priority được phân bổ:
  Chức năng baseline:

Cấu hình:
  Rule/source/table/priority:
  Route trong main:
  Route trong table A:
  Route trong table B:
  Prefix trực tiếp và nội bộ đã xét:

Kiểm tra:
  generate_rc:
  netplan try xác nhận/từ chối/timeout:
  Lookup endpoint không source:
  Lookup endpoint source A:
  Lookup endpoint source B:
  Lookup mạng B source A:
  Lookup mạng A source B:
  Phép thử hai chiều source A:
  Phép thử hai chiều source B:
  Chức năng quản trị theo tiêu chí:
  Sai khác và bằng chứng:

Trạng thái cuối:
  Giữ cấu hình lab / đã hoàn nguyên baseline:
  Nội dung nguồn trên đĩa:
  Runtime đã đối chiếu:
  Rule/route lab sau hoàn nguyên:
  Backup còn giữ:
  Persistence sau reboot: chưa kiểm tra / kết quả thực tế

Giới hạn:
  Không suy ra HA chỉ từ metric.
  Không suy ra mọi ứng dụng từ một phép ping.
  Không suy ra IPv6 từ IPv4.
  Không suy ra đường về chỉ từ route get.
~~~

Đánh giá một cấu hình multihomed bằng input lookup, rule, table, route và phép thử hai chiều có source rõ ràng. Mỗi kết luận trong báo cáo phải gắn với dữ liệu đã đọc hoặc phép kiểm tra đã thực hiện.

