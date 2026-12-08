# Phân biệt địa chỉ loopback, link-local, riêng và công khai trong phép thử

“Ping `127.0.0.1` thành công nhưng máy khác không gọi được API”, “máy nhận IP `169.254.x.x`”, “server có IP `10.x.x.x` mà từ nhà không vào được”, hay “máy có Internet nhưng không thể kết nối tới cổng dịch vụ công khai” là những triệu chứng rất khác nhau. Cùng một công cụ đo mạng sẽ cho kết quả dễ gây hiểu nhầm nếu ta chưa hiểu **phạm vi sử dụng** của địa chỉ IP đang kiểm tra.

Bài học thuộc chương **Cấu hình IP** của module `NETWORK_TROUBLESHOOTING`. Ta sẽ phân loại địa chỉ IPv4/IPv6 theo phạm vi, chọn phép thử phù hợp với **tiến trình nguồn, giao diện mạng, tuyến và địa chỉ đích**, rồi dùng DNS, bảng route, TCP, TLS, HTTP và log để chứng minh từng chặng hoạt động. Mục tiêu là **khoanh vùng lỗi bằng quan sát**, không đổi cấu hình theo phỏng đoán.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Nhận ra địa chỉ loopback, link-local, IPv4 riêng (RFC 1918), IPv6 Unique Local Address (ULA) và địa chỉ công khai có thể định tuyến toàn cầu.
- Hiểu vì sao kết quả ping một IP chỉ áp dụng cho **đích, giao thức và phạm vi** được thử, không tự động chứng minh dịch vụ khác hoạt động.
- Xác định khi nào kiểm tra interface, subnet, ARP/Neighbor Discovery, gateway, route, NAT, firewall hay backend.
- Chạy các lệnh quan sát an toàn trên Linux và Windows, ghi đúng IP nguồn/đích, địa chỉ được DNS chọn và network namespace của tiến trình.
- Phân biệt vấn đề “dịch vụ chỉ bind loopback”, “mất DHCP sinh IPv4 link-local”, “thiếu route tới mạng riêng” và “đường tới IP công khai bị chặn”.

## 2. Nhận diện nhanh các nhóm địa chỉ

| Nhóm | IPv4 | IPv6 | Phạm vi sử dụng / tính chất chính |
| --- | --- | --- | --- |
| **Loopback** | `127.0.0.0/8`, thường `127.0.0.1` | `::1/128` | Giao tiếp **bên trong cùng ngăn xếp mạng/namespace**; không đi ra dây mạng |
| **Link-local** | `169.254.0.0/16` (IPv4LL/APIPA) | `fe80::/10` | Giao tiếp trên **một liên kết (link)**; router thông thường không chuyển tiếp qua các link |
| **Riêng / nội bộ** | `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16` | ULA `fc00::/7`, thực tế thường thấy `fdxx:...` | Được dùng trong mạng quản trị nội bộ, site, VPN; có thể định tuyến **giữa các subnet nội bộ** nếu có route |
| **Công khai / global** | Ví dụ `8.8.8.8` (địa chỉ Internet thực) | Ví dụ `2606:4700:4700::1111` (địa chỉ Internet thực) | Có thể được định tuyến trên Internet theo chính sách thực tế; **không đồng nghĩa được phép truy cập mọi port** |

Ở đây, “riêng” là các khối RFC 1918 đối với IPv4; IPv6 thường dùng khái niệm **ULA**, không phải bản sao hoàn toàn của NAT IPv4. Địa chỉ “công khai” cũng cần được hiểu thận trọng: một IP không thuộc dải riêng **chưa chắc** được phân bổ để định tuyến trên Internet, và một IP global hợp lệ **chưa chắc** có đường hoặc firewall cho phép tới dịch vụ.

### Những dải dễ nhầm nhưng không thuộc bốn nhóm trên

| Dải | Ý nghĩa | Vì sao quan trọng khi chẩn đoán? |
| --- | --- | --- |
| `100.64.0.0/10` | **Shared Address Space**, thường dùng cho CGNAT | Không phải RFC 1918 cũng không phải IP public Internet thông thường; có thể thấy ở WAN của router khách hàng |
| `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` | IPv4 dành cho tài liệu (TEST-NET) | Dùng minh họa, **không** dùng làm mục tiêu thử kết nối Internet thực |
| `2001:db8::/32` | IPv6 dành cho tài liệu | Mẫu địa chỉ trong sơ đồ/bài lab, không phải địa chỉ đích Internet có thể dùng |
| `0.0.0.0`, `::` | Địa chỉ không xác định (unspecified) | Dễ thấy trong **listener bind tất cả địa chỉ**, không phải IP đích của một host từ xa |
| `224.0.0.0/4`, `ff00::/8` | Multicast | Cách gửi/nhận khác unicast; không phân loại như IP của một server thường |
| `255.255.255.255` | IPv4 limited broadcast | Không có ý nghĩa như IP máy chủ có thể kết nối TCP từ xa |

**Ví dụ phân loại:**

- `127.12.3.4` vẫn là **loopback** vì nằm trong `127.0.0.0/8`, dù thường người học chỉ nhớ `127.0.0.1`.
- `172.20.5.10` là **IPv4 riêng**; `172.32.5.10` **không thuộc khối riêng `172.16.0.0/12`**. Đừng kết luận mọi địa chỉ bắt đầu bằng `172.` đều private.
- `169.254.50.9` là **IPv4 link-local**, không phải địa chỉ riêng kiểu `192.168.x.x`.
- `fe80::abcd` là **IPv6 link-local**; `fd12:3456:789a::5` là **IPv6 ULA**; `::1` là **loopback IPv6**.
- `203.0.113.25` trông như một IPv4 public nhưng thuộc **dải tài liệu**; không dùng kết quả timeout khi thử địa chỉ này để chẩn đoán Internet.

## 3. Phạm vi địa chỉ quyết định bạn đang kiểm tra chặng nào

Sơ đồ logic sau minh họa bốn phạm vi từ một ứng dụng. Các địa chỉ TEST-NET chỉ mang tính tài liệu:

~~~mermaid
flowchart LR
    P["Tiến trình trên máy A"] --> L["Loopback<br/>127.0.0.1 / ::1<br/>cùng network namespace"]
    P --> N["NIC / link hiện tại"]
    N --> LL["Link-local<br/>169.254/16 hoặc fe80::/10<br/>cùng link"]
    N --> G["Gateway / VPN / router"]
    G --> PRI["Mạng riêng khác<br/>10/8, 172.16/12, 192.168/16, ULA"]
    G --> PUB["Internet / IP global<br/>nếu có đường và policy"]
~~~

Điều quan trọng là **phạm vi IP khác với tính đúng/sai của cấu hình**:

1. **Loopback** kiểm tra tiến trình và giao thức trên cùng network namespace. Gói không chứng minh Wi-Fi, Ethernet, gateway hay DNS từ máy khác hoạt động.
2. **Link-local** kiểm tra liên lạc với một thiết bị **trên cùng link**. Không dùng gateway để suy đoán đi đến link-local ở mạng xa; IPv6 cần biết rõ interface/scope.
3. **Private/ULA** có thể đi qua **nhiều hop nội bộ**, chẳng hạn VPN hoặc router giữa các VLAN. Cùng là private không có nghĩa cùng subnet; cần route và đường về.
4. **Public/global** có thể đi qua gateway, NAT, ISP, VPN, firewall và load balancer. Route có tồn tại chưa đủ; TCP, TLS và HTTP có những điểm thất bại riêng.

Một phép thử chỉ có ý nghĩa nếu nói rõ **chạy từ đâu, tới IP nào, giao thức/cổng nào, vào lúc nào**, cùng ngữ cảnh mạng của tiến trình. `ping 127.0.0.1` thành công không thể kết luận “Internet tốt”; `ping 8.8.8.8` thất bại không thể kết luận “HTTP hỏng” nếu ICMP bị chặn.

## 4. Đọc IP và route thực tế trước khi thử

### 4.1. Linux: nguồn, mask/prefix, địa chỉ được chọn

~~~bash
# Liệt kê địa chỉ IPv4 và IPv6 trên các interface
ip -br address
ip -4 address show
ip -6 address show

# Tuyến mặc định và các tuyến cụ thể
ip -4 route show
ip -6 route show

# Tuyến và IP nguồn mà kernel dự kiến chọn cho đích
ip route get 10.20.0.15
ip route get 8.8.8.8

# Nếu có IPv6 global thật trong môi trường, kiểm tra riêng tuyến IPv6
ip -6 route get 2606:4700:4700::1111
~~~

Ví dụ minh họa:

~~~text
$ ip -4 address show dev eth0
inet 192.168.40.25/24 brd 192.168.40.255 scope global eth0

$ ip route get 10.20.0.15
10.20.0.15 via 192.168.40.1 dev eth0 src 192.168.40.25
~~~

`scope global` trong **output của Linux** nghĩa là địa chỉ không có phạm vi host/link theo phân loại scope của kernel; nó **không** chứng minh địa chỉ `192.168.40.25` là IP công khai. Đây là chỗ dễ nhầm: **scope trong công cụ hệ điều hành** và **khối địa chỉ RFC 1918** là hai khái niệm khác nhau.

`ip route get` dự đoán lựa chọn tuyến trên host/namespace đang chạy lệnh; không bảo đảm gói đến đích hay có route chiều về. Với policy routing, nhiều routing table, VPN, socket bind địa chỉ nguồn hoặc container, kết quả có thể khác theo ngữ cảnh. Đo trong **đúng namespace hoặc container** của tiến trình bị lỗi khi có thể.

### 4.2. Windows: IP, interface và đường đi

~~~powershell
# Địa chỉ, prefix và trạng thái
Get-NetIPAddress |
    Select-Object InterfaceAlias, AddressFamily, IPAddress, PrefixLength, AddressState |
    Format-Table -AutoSize

# Cấu hình chi tiết, DHCP, gateway và DNS
ipconfig /all

# Bảng định tuyến IPv4/IPv6
route print

# Kiểm tra lựa chọn tuyến tới cùng IP đích
Test-NetConnection -ComputerName 10.20.0.15 -DiagnoseRouting -InformationLevel Detailed
~~~

Chẩn đoán tuyến có thể cung cấp `SelectedSourceAddress`, `OutgoingInterfaceIndex` và `SelectedNetRoute`. Nó **không phải phép thử TCP**. Nếu muốn kiểm tra cổng, chạy riêng:

~~~powershell
Test-NetConnection -ComputerName 10.20.0.15 -Port 443 -InformationLevel Detailed
~~~

`-Port` và `-DiagnoseRouting` là hai chế độ khác nhau; không kết hợp trong cùng lệnh. Khi chẩn đoán bằng hostname, hãy lưu lại `RemoteAddress` mà phép thử TCP thực sự chọn vì DNS có thể trả nhiều IP (A/AAAA).

## 5. Loopback: xác minh dịch vụ cùng máy, không xác minh đường mạng ngoài

IPv4 loopback là `127.0.0.0/8`; IPv6 loopback là `::1/128`. Hệ điều hành chuyển giao lưu lượng loopback trong ngăn xếp mạng cục bộ, không gửi Ethernet frame ra NIC. Trong môi trường container, mỗi **network namespace** thông thường có loopback riêng: `127.0.0.1` bên trong container chỉ tới các tiến trình trong cùng namespace, không mặc nhiên tới host hay container khác.

Giả sử server chạy trên Linux với HTTP port 8080. Các lệnh read-only:

~~~bash
# Xem listener đang bind vào IP và port nào
ss -lntp

# Kiểm tra từ chính namespace chạy dịch vụ
curl -v --connect-timeout 3 http://127.0.0.1:8080/health

# Nếu dịch vụ hỗ trợ IPv6 loopback:
curl -g -v --connect-timeout 3 'http://[::1]:8080/health'
~~~

Trên Windows:

~~~powershell
Get-NetTCPConnection -LocalPort 8080 -State Listen |
    Select-Object LocalAddress, LocalPort, OwningProcess
Test-NetConnection -ComputerName 127.0.0.1 -Port 8080
~~~

Đọc kết quả bind:

| Listener | Ý nghĩa thường gặp | Tác động đến client từ máy khác |
| --- | --- | --- |
| `127.0.0.1:8080` | Chỉ nhận TCP trên IPv4 loopback trong namespace đó | Máy khác không thể kết nối tới IP loopback của máy này |
| `[::1]:8080` | Chỉ nhận TCP trên IPv6 loopback | Không mở listener ra mạng ngoài |
| `0.0.0.0:8080` | Bind mọi địa chỉ IPv4 cục bộ phù hợp | **Có thể** nhận từ IP NIC, nhưng vẫn phụ thuộc firewall/route/policy |
| `[::]:8080` | Bind IPv6 unspecified | Nhận IPv6 trên các interface phù hợp; có hỗ trợ IPv4-mapped hay không tùy hệ điều hành và tùy chọn socket |
| `192.168.40.25:8080` | Bind một địa chỉ IPv4 của NIC cụ thể | Chỉ nhận kết nối nhắm đúng địa chỉ/interface phù hợp, còn phụ thuộc đường mạng |

**Ví dụ khoanh vùng:** `curl 127.0.0.1:8080` trên server trả HTTP 200, nhưng từ laptop tới `192.168.40.25:8080` bị từ chối. Nếu `ss` cho thấy server chỉ listen tại `127.0.0.1:8080`, đã có bằng chứng mạnh rằng listener chưa mở trên IP NIC. Chỉ khi xác nhận yêu cầu triển khai là cho phép truy cập từ xa mới đề xuất chỉnh bind và kiểm soát truy cập phù hợp. Không suy ra lỗi DNS hay router từ việc localhost thành công.

**Lưu ý ngược lại:** localhost thất bại có thể do ứng dụng không chạy, không listen port, giao thức sai hoặc local firewall; nó không tự chứng minh NIC hoặc mạng vật lý bị lỗi.

## 6. Link-local: chỉ nên thử trong đúng liên kết

### 6.1. IPv4 link-local: 169.254.0.0/16 và tình huống DHCP

Trên nhiều hệ thống, khi DHCP không cấp được cấu hình IPv4, hệ điều hành có thể tự chọn địa chỉ `169.254.x.x` theo cơ chế IPv4 Link-Local (trên Windows thường gọi APIPA). Đây là cơ chế giao tiếp giới hạn trên một link, không phải địa chỉ thay thế cho route tới Internet. Không phải thiết bị nào có `169.254.` cũng do DHCP lỗi: một số mạng thiết bị/đường quản trị cố ý dùng IPv4 link-local.

Ví dụ laptop vốn phải nhận `192.168.40.25/24` nhưng lại có `169.254.73.24/16`:

~~~powershell
ipconfig /all
Get-NetIPAddress -AddressFamily IPv4 |
    Select-Object InterfaceAlias, IPAddress, PrefixLength, PrefixOrigin, AddressState
Get-NetIPConfiguration
~~~

Trình tự chẩn đoán:

1. Xác nhận adapter nào mang `169.254.73.24`, nó đang UP/Connected hay không, có DHCP enabled không và kỳ vọng cấu hình mạng này là gì.
2. Nếu mạng **được thiết kế dùng DHCP**, đối chiếu tình trạng DHCP client, thời điểm lease hết hạn, switchport/VLAN, DHCP relay/server và packet DHCP Discover/Offer/Request/Ack.
3. Quan sát ARP với thiết bị cùng link, kiểm tra IP trùng/ARP conflict và subnet của peer. Hai máy cùng `169.254/16` có thể giao tiếp khi cùng link và policy cho phép.
4. Nếu cần ra mạng ngoài, xác minh máy có nhận **IP và default gateway phù hợp** hay có route khác. Không “chữa” bằng một static route ngẫu nhiên qua `169.254.x.x`.

Trên Linux, xem:

~~~bash
ip -4 address show
ip -4 route show
ip neigh show

# Quan sát ARP/DHCP ở đúng interface, ví dụ eth0 (cần quyền capture)
sudo tcpdump -ni eth0 'arp or (udp port 67 or udp port 68)'
~~~

Địa chỉ IPv4 link-local dùng để liên lạc **trong liên kết** và thông thường router không forward traffic có nguồn hoặc đích thuộc dải này sang link khác. Nếu máy có IP khác đồng thời, đừng mặc định mọi kết nối đều đang dùng địa chỉ link-local; hãy xem `ip route get` và IP nguồn thực tế.

### 6.2. IPv6 link-local: fe80::/10 và interface/scope ID

Địa chỉ IPv6 link-local thường tồn tại trên interface đã bật IPv6, **kể cả khi không có IPv6 global và không có DHCPv6**. Nó phục vụ các cơ chế như Neighbor Discovery và giao tiếp với router/peer cùng link. Thấy `fe80::...` **không đồng nghĩa** máy đã được cấp địa chỉ IPv6 global hoặc có Internet IPv6.

Vì cùng một địa chỉ link-local có thể xuất hiện trên các link khác nhau, cần chỉ rõ **zone/interface** khi gọi đích:

~~~bash
# Linux: xem địa chỉ IPv6 theo interface
ip -6 address show

# Ví dụ peer trên cùng link Ethernet; thay eth0 và IP bằng giá trị thật
ping -6 -I eth0 fe80::abcd
~~~

Trên Windows, zone ID là chỉ số giao diện:

~~~powershell
Get-NetIPInterface -AddressFamily IPv6 |
    Select-Object ifIndex, InterfaceAlias, ConnectionState

# Số 12 chỉ minh họa cho interface index ở máy này
ping -6 fe80::abcd%12
~~~

Không dùng `fe80::abcd` như một IP đích “từ mọi nơi”: một router ở link khác **không định tuyến** địa chỉ link-local xuyên mạng. Khi thử với URL HTTPS dùng IPv6 literal, cú pháp URI có ngoặc vuông và escape zone có quy tắc riêng; với dịch vụ thực tế nên ưu tiên hostname/DNS và công cụ hỗ trợ scope interface phù hợp.

**Ví dụ phân tích:** máy có `fe80::...` trên Wi-Fi và Ethernet. Ping peer link-local thành công khi chọn Ethernet nhưng thất bại trên Wi-Fi. Điều này chỉ chứng minh peer có mặt trên link Ethernet được thử; không có cơ sở kết luận IPv6 global trên máy hỏng.

## 7. Địa chỉ riêng và ULA: kiểm tra route nội bộ, không đồng nhất với “cùng LAN”

IPv4 riêng theo RFC 1918 gồm:

~~~text
10.0.0.0/8        10.0.0.0       - 10.255.255.255
172.16.0.0/12     172.16.0.0     - 172.31.255.255
192.168.0.0/16    192.168.0.0    - 192.168.255.255
~~~

Ví dụ nguồn `192.168.40.25/24` cần gọi backend `10.20.0.15:443`. Cả hai IP đều riêng, nhưng **khác subnet**; gói phải đi qua một next hop, chẳng hạn router công ty hoặc tunnel VPN. Cần xem cả **route chiều đi**, **route về** và policy firewall; tính riêng của địa chỉ không tạo kết nối tự động.

~~~bash
# Từ máy Linux nguồn
ip -4 address show
ip route get 10.20.0.15

# TCP đến đích theo đúng cổng, trong môi trường được phép kiểm tra
curl -v --connect-timeout 5 https://10.20.0.15/

# Nếu dịch vụ có hostname, dùng hostname thật để kiểm tra đúng TLS/SNI
curl -v --connect-timeout 5 https://api.internal.example.test/
~~~

Lệnh `curl` tới IP literal chỉ hữu ích cho một số thử nghiệm TCP/TLS; **chứng chỉ của dịch vụ thường cấp cho hostname** nên có thể bị lỗi tên không khớp. Đừng tắt xác minh TLS để “chữa” lỗi. `.test` trong bài là tên minh họa, cần thay bằng endpoint lab hợp lệ.

Khi muốn kiểm tra riêng việc DNS trả sai IP nhưng vẫn giữ hostname cho TLS và HTTP, curl hỗ trợ:

~~~bash
# Chỉ dùng IP thật thuộc đích được phép kiểm tra; đây là cú pháp minh họa
curl -v --resolve api.internal.example.test:443:10.20.0.15 \
  https://api.internal.example.test/
~~~

`--resolve` ép curl dùng IP cho đúng cặp hostname:port trong lần thử, vẫn giữ hostname cho SNI/Host và kiểm tra chứng chỉ. Khi VPN/proxy thay đổi cách kết nối, cần xác nhận cấu hình proxy thực tế: đường đi của curl có thể khác ứng dụng; lệnh tới host proxy không đo trực tiếp đường tới đích.

### ULA trong IPv6 có gì khác?

ULA `fc00::/7` là địa chỉ IPv6 định hướng dùng cục bộ theo site/tổ chức, thường tạo tiền tố trong `fd00::/8`. Ví dụ minh họa `fd12:3456:789a:1::25` trên máy A và `fd12:3456:789a:2::15` trên dịch vụ B:

- Mặc dù cùng là ULA, chúng có thể thuộc **hai subnet IPv6 /64 khác nhau**, vẫn cần router IPv6 giữa hai mạng.
- ULA không được định tuyến như địa chỉ global trên Internet công cộng theo cơ chế thông thường; trong mạng tổ chức, kết nối tới ULA có thể đi qua router hoặc VPN nếu có route.
- Một interface có thể đồng thời có **IPv6 link-local, ULA và global unicast**. Không được chọn phép đo chỉ vì có một IP `fe80::` xuất hiện.
- IPv6 thường hoạt động **không cần NAT**; firewall và chính sách định tuyến vẫn kiểm soát truy cập.

~~~bash
ip -6 address show
ip -6 route show

# Ví dụ chỉ khi ULA và tuyến phù hợp có sẵn trong mạng lab
ip -6 route get fd12:3456:789a:2::15
~~~

## 8. Địa chỉ công khai: có thể định tuyến không có nghĩa port mở

Với IPv4 công khai, client thường chọn route mặc định qua gateway; nếu client dùng địa chỉ RFC 1918, các thiết bị biên có thể dùng NAT/PAT để đổi IP/cổng nguồn trước khi ra Internet. Ngược lại, một máy chủ có IP public trực tiếp vẫn có thể bị **host firewall, cloud security group, ACL, routing hoặc ứng dụng bind loopback** chặn lưu lượng.

~~~mermaid
flowchart LR
    C["Client<br/>192.168.40.25:53000"] --> R["Gateway/NAT<br/>ánh xạ IP:cổng nguồn"]
    R --> I["Mạng Internet<br/>nhiều tuyến/hop"]
    I --> S["Điểm đích public:443<br/>Firewall, TCP, TLS, HTTP"]
    S --> I
    I --> R
    R --> C
~~~

Không có bảo đảm rằng gói tới một IP global sẽ được chấp nhận. Khả năng kết nối còn phụ thuộc đích thực sự đang phục vụ port, DNS có chọn đúng endpoint, chính sách ISP/firewall, NAT mapping và đường về.

Các phép đo an toàn nên dùng **hostname/địa chỉ của dịch vụ do bạn quản lý hoặc được phép kiểm tra**, thay vì quét ngẫu nhiên IP:

~~~bash
# Khi dùng hostname dịch vụ có thật, quan sát DNS, TCP, TLS, HTTP và IP được thử
curl -4 -v --connect-timeout 5 https://service.example.com/

# Nếu dịch vụ có AAAA và mạng hỗ trợ IPv6, thử IPv6 riêng biệt
curl -6 -v --connect-timeout 5 https://service.example.com/

# Quan sát route IPv4 đến IP đã biết (ví dụ IP public DNS phổ biến)
ip route get 8.8.8.8
~~~

`curl -4` và `curl -6` giúp phát hiện sự khác biệt IPv4/IPv6, nhưng nếu sử dụng forward proxy, kết quả route/source cần được hiểu theo nơi proxy kết nối. `ip route get 8.8.8.8` cho thấy **lựa chọn tuyến cục bộ**, không chứng minh có thể ping hoặc gửi TCP tới mọi dịch vụ trên IP đó.

Nếu phải biết IP **bên ngoài** nhìn thấy khi máy đi qua NAT, hãy đối chiếu **log máy chủ hoặc hệ thống giám sát thuộc quyền quản lý** với IP nguồn trong máy client và bảng NAT/conntrack của gateway. Một website “what is my IP” chỉ có thể phản ánh IP egress của kết nối tới **website đó** tại thời điểm đo; VPN, proxy hoặc split-tunnel có thể khiến kết quả khác đường tới dịch vụ cần xử lý.

### CGNAT: một tình huống dễ làm sai kết luận

Nếu WAN của router nhận `100.64.x.x`, đó là **Shared Address Space** thường dùng ở mô hình CGNAT. Bạn có thể truy cập Internet chiều **đi ra** nhưng không có IPv4 công khai trực tiếp ở router. Muốn nhận kết nối IPv4 **đi vào** thường cần cơ chế ISP hỗ trợ (public IP, ánh xạ được cấp, relay/VPN hoặc lựa chọn phù hợp với kiến trúc).

Đừng nhầm `100.64/10` với RFC 1918, cũng đừng dùng mỗi việc “web chạy được” để chứng minh port-forward từ Internet tới LAN đang hoạt động. Phải đối chiếu IP WAN thực, NAT lớp ISP và thử nghiệm từ **một nguồn Internet bên ngoài**.

## 9. Dùng đúng giao thức và đúng ngữ cảnh

### 9.1. IP reachability, TCP, TLS và HTTP trả lời câu hỏi khác nhau

| Phép thử | Chứng minh tối đa khi thành công | Chưa chứng minh |
| --- | --- | --- |
| `ping 127.0.0.1` | ICMP loopback trên cùng stack hiện tại | NIC/route ngoài máy, TCP của dịch vụ |
| `ping 169.254.x.x` trên cùng link | ICMP với peer link-local đã phản hồi | Gateway, DNS, kết nối sang link khác |
| `ping 10.20.0.15` | ICMP với IP riêng đã phản hồi qua đường được chọn | TCP/443 mở, TLS/HTTP đúng |
| `ip route get <IP>` / `-DiagnoseRouting` | Stack dự định chọn route/interface/IP nguồn nào | Packet thực sự đi tới đích hay có route về |
| `Test-NetConnection -Port 443` | Bắt tay TCP đến IP/cổng trong phép thử thành công | Chứng chỉ, HTTP status, nghiệp vụ |
| `curl -v https://<hostname>/` | Có thể xem quá trình DNS, TCP, TLS và HTTP của curl | Tiến trình ứng dụng khác dùng cùng route, proxy, auth hoặc timeout |
| Log máy chủ / proxy kèm request ID | Endpoint/logging layer đó đã thấy request khớp ID | Mọi hop hoặc mọi backend khác đều khỏe |

**Ping thất bại không đồng nghĩa HTTPS thất bại**, vì ICMP có thể bị chặn; ngược lại ping thành công cũng không chứng minh TCP port mở. Phép thử TCP tới IP đúng không kiểm tra tên miền trong chứng chỉ; cần hostname khi điều tra TLS/SNI.

### 9.2. Container, VM, VPN và DNS có thể làm đổi đích thực tế

Những tình huống thường tạo kết luận sai:

- Chạy `curl 127.0.0.1` **trên host** rồi tuyên bố dịch vụ **trong container** đã hoạt động: container có thể dùng namespace khác và listen loopback riêng.
- Dùng `localhost` thay vì `127.0.0.1`: `localhost` có thể phân giải thành `::1` và `127.0.0.1`; kết quả phụ thuộc ứng dụng hỗ trợ IPv6 hay IPv4.
- Chạy lệnh từ laptop quản trị thay vì pod/máy khách bị lỗi: IP nguồn, route, DNS, proxy và firewall policy có thể khác.
- Dùng DNS A rồi kiểm tra route IPv4 trong khi ứng dụng thực tế chọn bản ghi AAAA/IPv6.
- Chỉ nhìn IP private ở NIC rồi kết luận không có Internet: NAT/VPN có thể cung cấp đường đi ra.
- Chỉ nhìn IP global ở NIC rồi kết luận client bên ngoài truy cập được: cần xác minh listener, firewall, đường về và TCP/TLS/HTTP.

Nếu cần đo HTTP theo hostname, trên Linux:

~~~bash
# Kiểm tra địa chỉ DNS mà hệ thống trả về (nếu ứng dụng dùng resolver hệ thống)
getent ahosts service.example.com

# Xem thông tin đầy đủ về kết nối thực của curl, bao gồm remote IP
curl -sS -v -o /dev/null \
  -w 'remote=%{remote_ip} tcp=%{time_connect}s tls=%{time_appconnect}s http=%{http_code} total=%{time_total}s\n' \
  https://service.example.com/
~~~

Các mốc thời gian của curl được tính từ đầu phép thử; kết nối tái sử dụng, proxy và các đặc điểm HTTP có thể làm cách diễn giải thay đổi. `http_code=000` nghĩa là curl chưa có mã phản hồi HTTP từ phía server, không phải status code 000 của HTTP.

## 10. Bốn tình huống chẩn đoán có chứng cứ

### A. Dịch vụ chỉ nghe trên loopback

**Triệu chứng:** server tự gọi `http://127.0.0.1:8080/health` thành công, laptop không gọi được `192.168.40.25:8080`.

**Chứng cứ:** `ss -lntp` cho thấy `127.0.0.1:8080`, không có listener trên IP LAN hoặc wildcard IPv4. **Kết luận được phép đưa ra:** đã phát hiện giới hạn bind loopback; cần xác minh yêu cầu mở dịch vụ từ xa, cấu hình bind và firewall, rồi kiểm tra lại từ laptop. Không kết luận router hỏng chỉ dựa trên việc localhost thông.

### B. Laptop chỉ có IPv4 link-local sau khi chuyển VLAN

**Triệu chứng:** trước đây máy nhận `192.168.40.25/24` và gateway, sau khi đổi switchport nhận `169.254.73.24/16`, không truy cập được API nội bộ.

**Chứng cứ:** `ipconfig /all` cho thấy adapter dự kiến dùng DHCP nhưng không có lease phù hợp; capture DHCP từ laptop thấy Discover lặp lại, chưa thấy Offer trở về. **Giả thuyết:** đường tới DHCP server/relay, VLAN hoặc DHCP service gặp vấn đề. **Phép thử phân biệt:** kiểm tra switch VLAN/trunk, DHCP relay/log server và capture tại hai đầu. Chưa có bằng chứng cho rằng DNS hay API backend hỏng.

### C. Địa chỉ riêng cần route qua VPN

**Triệu chứng:** máy A `192.168.40.25` không tới được backend `10.20.0.15:443`, nhưng ping gateway Wi-Fi thành công.

**Chứng cứ:** sau khi tắt VPN, `ip route get 10.20.0.15` chọn default gateway ra mạng công cộng; sau khi kết nối VPN, xuất hiện route nội bộ và IP nguồn khác. **Kết luận tạm:** đường đi tới backend phụ thuộc route/VPN; cần kiểm tra ACL, SYN/SYN-ACK và route về để xác nhận nơi mất gói. Ping gateway không chứng minh đường tới `10.20.0.15`.

### D. Có Internet chiều đi ra nhưng không truy cập được máy chủ tại nhà

**Triệu chứng:** server trong LAN dùng `192.168.1.20`, router WAN hiển thị `100.85.10.20`, người dùng truy cập web được nhưng đối tác không kết nối vào public endpoint.

**Chứng cứ:** IP WAN router nằm trong `100.64.0.0/10`; đây là chỉ dấu **khả năng có CGNAT**, cần xác minh với ISP và so địa chỉ nguồn mà dịch vụ Internet nhìn thấy. **Kết luận tạm:** chỉ mở port trên router LAN có thể không đủ vì còn NAT ở phía nhà mạng; cần xác nhận sơ đồ NAT và lựa chọn kết nối vào phù hợp, không tự suy rằng firewall server gây lỗi.

## 11. Quy trình điều tra và biên bản sự cố

~~~mermaid
flowchart TD
    A["Có lỗi kết nối tới một IP / URL"] --> B["Ghi nguồn, đích, port, thời gian, namespace"]
    B --> C{"IP thuộc loại nào?"}
    C -->|"Loopback"| D["Kiểm tra listener và cùng namespace"]
    C -->|"Link-local"| E["Kiểm tra đúng interface, cùng link, ARP/ND"]
    C -->|"Private / ULA"| F["Kiểm tra prefix, route nội bộ, VPN và chiều về"]
    C -->|"Global"| G["Kiểm tra route, NAT, firewall và endpoint"]
    C -->|"Địa chỉ đặc biệt khác"| H["Phân loại đúng dải trước khi thử"]
    D --> I["Chọn phép thử TCP/TLS/HTTP có ý nghĩa"]
    E --> I
    F --> I
    G --> I
    H --> I
    I --> J["Đối chiếu gói tin / log tại ranh giới thất bại"]
    J --> K["Kết luận có chứng cứ và đề xuất phép thử tiếp"]
~~~

### Mẫu ghi nhanh

~~~text
Thời gian / múi giờ:
Máy hoặc container nguồn, namespace và interface:
Tên URL, hostname, IP thực tế được chọn, cổng và giao thức:
Nhóm IP (loopback/link-local/private-ULA/global/đặc biệt):
IP nguồn, prefix/subnet, route, gateway/VPN/proxy:
Kết quả DNS A/AAAA, tên resolver nếu có:
Kết quả ARP/ND, ICMP, TCP, TLS, HTTP (nêu rõ từng phép thử):
Capture/log từ nguồn và điểm trung gian, request ID:
Chặng cuối cùng đã được chứng minh hoạt động:
Chặng đầu tiên chưa thấy bằng chứng thành công:
Giả thuyết, phép đo phân biệt, kết quả:
Hành động khắc phục đề xuất và điều kiện xác nhận:
~~~

Ghi chép theo **loại địa chỉ** giúp tránh hai kiểu lỗi phổ biến: dùng phép thử không thể đi tới đích (ví dụ ping `fe80::` qua router mà không chỉ interface), hoặc dùng phép thử quá hẹp để kết luận cho cả hệ thống (ví dụ ping loopback rồi tuyên bố API có thể truy cập từ Internet).

## 12. Bài tập tự kiểm tra

**Câu 1.** `127.5.6.7` thuộc nhóm nào? Nếu ping thành công trên server, có chứng minh cáp Ethernet hoạt động không?

*Đáp án:* Thuộc loopback `127.0.0.0/8`. Không; traffic loopback không đi qua NIC vật lý.

**Câu 2.** `172.31.255.10` và `172.32.0.10` có cùng thuộc RFC 1918 không?

*Đáp án:* `172.31.255.10` thuộc `172.16.0.0/12`; `172.32.0.10` không thuộc khối đó. Cần kiểm tra thêm các vùng địa chỉ đặc biệt trước khi gọi địa chỉ thứ hai là public.

**Câu 3.** Hai máy dùng `169.254.10.3` và `169.254.10.4`. Để thử liên lạc trực tiếp, cần xác minh điều gì trước khi thêm default gateway?

*Đáp án:* Chúng nằm trên cùng link/interface hợp lệ, ARP và policy cho phép giao tiếp. IPv4LL thường không được định tuyến qua router; thêm gateway không phải bước khắc phục mặc định.

**Câu 4.** Máy Windows có địa chỉ `fe80::abcd` trên hai adapter. Tại sao lệnh ping link-local IPv6 thường cần `%ifIndex`?

*Đáp án:* Phạm vi link-local chỉ có nghĩa trong từng link, nên zone/interface xác định đường tới peer.

**Câu 5.** IP `10.1.1.10` và `10.2.2.20` đều private. Chúng có mặc nhiên cùng LAN và liên lạc được không?

*Đáp án:* Không. Prefix/subnet, route giữa mạng, ACL/VPN và route về quyết định. Một dải RFC 1918 có thể được dùng qua nhiều subnet và site.

**Câu 6.** Router WAN hiển thị `100.72.10.5`, client duyệt web được, người ngoài không mở được port-forward. Điều gì cần kiểm tra?

*Đáp án:* `100.72.10.5` nằm trong `100.64.0.0/10` (shared/CGNAT), không phải IPv4 public trực tiếp. Xác minh NAT của ISP, IP egress thực và lựa chọn cung cấp kết nối inbound phù hợp.

**Câu 7.** `Test-NetConnection` tới IP/443 thành công nhưng `curl https://hostname` báo lỗi tên chứng chỉ. Có phải chứng minh lỗi route không?

*Đáp án:* Không. TCP tới IP/port đã thành công; cần điều tra TLS hostname/SNI, chứng chỉ, DNS endpoint hoặc proxy. Không bỏ kiểm tra chứng chỉ làm cách sửa lâu dài.

## Ghi nhớ

- **Loopback:** chỉ kiểm tra ngăn xếp mạng/tiến trình trong cùng namespace, ví dụ `127.0.0.1` và `::1`.
- **Link-local:** chỉ dùng trên cùng link; IPv4 `169.254/16`, IPv6 `fe80::/10` và thường phải chỉ rõ interface với IPv6.
- **Riêng / ULA:** dùng trong mạng tổ chức và có thể đi qua router/VPN nếu có route, ví dụ `10/8`, `172.16/12`, `192.168/16`, `fc00::/7`.
- **Công khai / global:** có khả năng được định tuyến trên Internet theo chính sách, nhưng vẫn phụ thuộc NAT, firewall, listener, TLS và HTTP; không được nhầm với CGNAT hoặc các dải tài liệu.

**Hãy phân loại IP trước, rồi đo đúng chặng:** tên và địa chỉ thực → IP nguồn/interface/prefix → ARP/ND hoặc route → TCP → TLS → HTTP/log. Chỉ kết luận nguyên nhân khi có bằng chứng xác định ranh giới mà yêu cầu ngừng tiến triển; đó là nền tảng của chẩn đoán mạng có thể kiểm chứng.
