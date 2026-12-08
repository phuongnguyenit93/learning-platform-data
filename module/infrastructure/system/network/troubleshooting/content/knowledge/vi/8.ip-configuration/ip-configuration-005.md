# Kiểm tra máy nhiều giao diện và việc lựa chọn địa chỉ nguồn

Máy tính có cả Ethernet và Wi-Fi, máy chủ gắn hai card mạng, laptop đang kết nối VPN, hoặc container có nhiều interface có thể truy cập cùng một đích theo những đường khác nhau. Khi một yêu cầu báo `Connection timed out`, người vận hành thường kiểm tra tên miền và cổng đích, nhưng lại bỏ qua câu hỏi quan trọng: **hệ điều hành đã gửi gói qua giao diện nào và chọn địa chỉ IP nguồn nào?** Máy đích hoặc firewall có thể chấp nhận gói đến từ mạng quản trị nhưng từ chối gói có nguồn thuộc mạng khách; đường đi về cũng có thể khác đường đi ra.

Đây là bài thuộc chương **Cấu hình IP** của mô-đun **NETWORK_TROUBLESHOOTING**. Mục tiêu là hiểu quy tắc chọn tuyến, interface và địa chỉ nguồn trên máy nhiều giao diện; đo đạc đúng chỗ để phân biệt lỗi IP, routing, DNS, TCP, TLS và HTTP; cuối cùng dùng packet capture và log xác nhận nguyên nhân, thay vì đổi metric hoặc tắt firewall theo phỏng đoán.

## 1. Một gói tin có ít nhất ba địa chỉ đáng quan tâm

Giả sử máy trạm có hai kết nối:

~~~text
                                     mạng nội bộ công ty
                                    10.10.10.0/24
Máy trạm                      eth0  10.10.10.20/24
    ├───────────────────────────────────► Gateway 10.10.10.1
    │                                         │
    │                                         └──► API 10.20.30.40:443
    │
    │                               Wi-Fi / mạng ra Internet
    └────────────────────────────── wlan0 172.16.50.20/24
                                          │
                                          └──► Gateway 172.16.50.1
                                                    │
                                                    └──► Internet
~~~

Để gửi yêu cầu đến API `10.20.30.40:443`, hệ điều hành cần quyết định:

1. **Địa chỉ đích:** IP nào thực sự được chọn sau khi ứng dụng phân giải hostname (có thể là IPv4 hoặc IPv6)?
2. **Đường đi và interface ra:** tuyến nào khớp với đích; next hop là gateway nào; interface ra là `eth0` hay `wlan0`?
3. **Địa chỉ IP nguồn:** IP nào được đặt trong gói trước khi đi qua NAT; ứng dụng có chủ động bind vào một IP/interface không?

Ba quyết định liên hệ nhau nhưng **không đồng nhất**. Việc thiết bị có hai IP không có nghĩa hai IP sẽ được dùng luân phiên. Tên interface, địa chỉ nguồn và gateway có thể do hệ điều hành tự chọn, chính sách route, cấu hình ứng dụng hoặc network namespace quyết định. Địa chỉ IP nguồn ban đầu cũng có thể bị **SNAT/NAT** thay đổi tại máy hoặc gateway trước khi đến phía server.

> **Quy tắc chẩn đoán:** phải ghi rõ **IP đích + IP nguồn + interface ra + tuyến/next hop** cho đúng giao dịch đang lỗi. Chỉ biết «máy ping được mạng» hoặc «card mạng đang up» là chưa đủ.

## 2. Vì sao máy chọn đường đi đó?

### 2.1. Tra cứu route thường xảy ra trước khi chọn nguồn mặc định

Trong trường hợp thông thường, kernel thực hiện tra cứu tuyến dựa trên địa chỉ đích, các quy tắc routing và thông tin từ socket. Với những tuyến trong cùng bảng, **tiền tố mạng khớp dài nhất (longest-prefix match)** thường có ưu tiên so với tuyến chung hơn:

| Tuyến IPv4 | Phạm vi bao phủ | Ưu tiên khi đích là `10.20.30.40` |
| --- | --- | --- |
| `10.20.30.40/32` | Một host duy nhất | Cụ thể nhất, nếu tuyến được dùng trong quy trình tra cứu |
| `10.20.30.0/24` | Subnet chứa đích | Cụ thể hơn `/16` và default |
| `10.20.0.0/16` | Mạng lớn hơn | Dùng nếu không có tuyến cụ thể hơn trong tập tuyến áp dụng |
| `0.0.0.0/0` | Default route IPv4 | Chỉ được dùng khi không có tuyến khớp cụ thể hơn phù hợp |

**Metric không thay thế nguyên tắc khớp tiền tố.** Trong một bảng route thông thường, một route `10.20.30.0/24` với metric lớn vẫn khớp cụ thể hơn route default với metric nhỏ. Khi có các route tương đương, metric/ưu tiên, trạng thái interface và quy tắc của hệ điều hành mới quyết định route được chọn. Trên Linux có thể có nhiều **routing table** và `ip rule` (policy routing); quy tắc có thể chọn bảng khác theo IP nguồn, firewall mark, interface hoặc các thuộc tính khác. Vì vậy không được kết luận chỉ từ một dòng default route.

### 2.2. Địa chỉ nguồn mặc định không nhất thiết là IP «đầu tiên»

Nếu ứng dụng không chỉ định địa chỉ nguồn, hệ điều hành thường chọn địa chỉ phù hợp với **route/interface đã xác định**, địa chỉ còn hiệu lực, phạm vi sử dụng và chính sách lựa chọn địa chỉ. Ví dụ một route Linux có thuộc tính `src 10.10.10.20` gợi ý preferred source address cho luồng qua route đó; đây không phải quy tắc buộc mọi ứng dụng phải dùng IP đó nếu ứng dụng đã bind nguồn.

Với IPv6, chọn địa chỉ nguồn còn chịu ảnh hưởng của phạm vi (scope), trạng thái tentative/deprecated, chính sách địa chỉ theo hệ điều hành và các quy tắc tương ứng với **RFC 6724**. Địa chỉ temporary/privacy có thể được ưu tiên trong một số cấu hình, trong khi ứng dụng máy chủ cần địa chỉ ổn định để lắng nghe hoặc đăng ký ACL. Không suy rằng IPv6 sẽ luôn chọn một địa chỉ cố định chỉ vì interface có địa chỉ global.

Với cả hai họ địa chỉ, **ứng dụng có thể thay đổi kết quả** bằng cách bind socket vào địa chỉ nguồn hoặc interface, sử dụng proxy/VPN, hoặc chọn IP đích khác. Vì thế kiểm tra route mặc định là bước khởi đầu; phải so sánh với phiên kết nối thực tế.

### 2.3. Bảng địa chỉ ví dụ: một host, hai mạng, hai loại đích

Giả sử Linux có cấu hình sau (số liệu phục vụ học tập, không phải kết quả lấy từ thiết bị thật):

~~~text
eth0:  10.10.10.20/24        (nội bộ)
wlan0: 172.16.50.20/24       (mạng Internet)

10.10.10.0/24 dev eth0  proto kernel scope link src 10.10.10.20
10.20.30.0/24 via 10.10.10.1 dev eth0  src 10.10.10.20
172.16.50.0/24 dev wlan0 proto kernel scope link src 172.16.50.20
default via 172.16.50.1 dev wlan0 metric 50
~~~

| Đích | Route kỳ vọng | IP nguồn mặc định có khả năng được chọn | Ý nghĩa |
| --- | --- | --- | --- |
| `10.20.30.40` | `10.20.30.0/24` qua `eth0`, gateway `10.10.10.1` | `10.10.10.20` | Truy cập API nội bộ theo tuyến cụ thể |
| `203.0.113.10` | Default route qua `wlan0`, gateway `172.16.50.1` | `172.16.50.20` | Truy cập đích công cộng theo tuyến Internet |

`203.0.113.10` thuộc dải địa chỉ dành cho tài liệu, **không phải máy chủ Internet thực**; chỉ dùng làm ví dụ tra cứu route hoặc thay bằng IP được phép kiểm tra. Nếu xóa route tới `10.20.30.0/24`, gói đi đến API có thể chuyển sang default route qua Wi-Fi, gây timeout hoặc bị ACL từ chối, dù địa chỉ IP trên cả hai card vẫn đúng.

## 3. Chẩn đoán trên Linux: xem route và source bằng chứng cứ

Thực hiện từ **chính máy hoặc network namespace phát sinh lỗi**. Không lấy cấu hình host vật lý để suy ra cấu hình container hay pod nếu chúng ở namespace khác.

~~~bash
# Xem mọi interface và địa chỉ (bao gồm nhiều địa chỉ trên cùng interface):
ip -br link
ip -4 addr show
ip -6 addr show

# Xem các tuyến IPv4, IPv6 đang hiển thị trong bảng chính:
ip -4 route show
ip -6 route show

# Xem policy routing và tất cả bảng liên quan:
ip rule show
ip -4 route show table all
ip -6 rule show
ip -6 route show table all
~~~

Đọc những thuộc tính sau trong kết quả:

- **`dev`:** interface đầu ra.
- **`via`:** next hop nếu là route qua gateway; route on-link có thể chỉ hiển thị `dev`.
- **`src`:** địa chỉ nguồn ưu tiên của route khi kernel tự chọn, nếu có.
- **`metric`:** mức ưu tiên đối với những route phù hợp theo quy tắc của hệ điều hành.
- **`table` / `ip rule`:** một process hoặc gói khác nhau có thể dùng bảng route khác nhau.
- **`scope`, `proto`:** giúp hiểu loại tuyến và nguồn cấu hình, nhưng không chứng minh packet thực tế đã tới next hop.

### 3.1. Xem quyết định tuyến cho đúng IP đích

~~~bash
# Xem route và source dự kiến tới API nội bộ:
ip -4 route get 10.20.30.40

# Xem route dự kiến tới địa chỉ minh họa bên ngoài:
ip -4 route get 203.0.113.10

# Thử câu hỏi giả định: nếu luồng có nguồn 172.16.50.20 thì route sẽ ra sao?
ip -4 route get 10.20.30.40 from 172.16.50.20

# Với IPv6, dùng địa chỉ tài liệu RFC 3849 để minh họa:
ip -6 route get 2001:db8:20::40
~~~

Kết quả **giả định** của lệnh đầu:

~~~text
10.20.30.40 via 10.10.10.1 dev eth0 src 10.10.10.20 uid 1000
~~~

Điều này nói rằng **trong điều kiện tra cứu của lệnh**, kernel dự kiến dùng `eth0`, next hop `10.10.10.1` và IP nguồn `10.10.10.20`. Nó chưa chứng minh switch, firewall hoặc server đích đã nhận gói; cũng không bảo đảm một ứng dụng dùng `SO_BINDTODEVICE`, socket bind, `fwmark`, VRF hoặc proxy sẽ đi đúng như phép tra cứu không có các điều kiện đó.

Tham số `from` mô phỏng việc tra cứu tuyến **với một địa chỉ nguồn đã chỉ định**; đó không phải lệnh thực sự phát gói và không tự đổi IP nguồn của ứng dụng. Nếu lệnh `from` ra interface khác so với lệnh thường, hãy điều tra quy tắc nguồn/bảng route. Nếu hệ thống dùng policy routing theo port, mark, interface, VRF hay user, cần tái tạo các thuộc tính liên quan hoặc đối chiếu packet capture, vì một lệnh `route get` đơn giản không thể mô phỏng mọi socket.

### 3.2. Xem kết nối TCP thật và địa chỉ đã dùng

~~~bash
# Khi ứng dụng đang duy trì TCP session, xem local IP:port và remote IP:port:
ss -tn

# Có thể xem thêm TCP state, timer và process nếu đủ quyền:
ss -ntp

# Xem cổng TCP đang lắng nghe theo địa chỉ bind:
ss -ltn
~~~

Ví dụ (minh họa):

~~~text
ESTAB 0 0 10.10.10.20:46218 10.20.30.40:443
~~~

Ở đây địa chỉ bên trái là **local socket address**; đây là bằng chứng mạnh hơn về IP nguồn mà TCP socket sử dụng so với việc chỉ xem IP có trên interface. Tuy vậy, nếu NAT được thực hiện sau socket hoặc trên gateway, địa chỉ IP mà server nhìn thấy có thể khác. Socket `0.0.0.0:443` ở trạng thái **LISTEN** nghĩa là một dịch vụ đang lắng nghe theo wildcard IPv4, không có nghĩa client đi ra Internet bằng `0.0.0.0`.

## 4. Dùng phép đo có kiểm soát để xác nhận nguồn và đường đi

Khi đã biết API cần truy cập, đo đồng thời **đúng hostname/URL, nguồn gọi, thời điểm, cổng TCP và log lỗi**. Một phép ping thành công từ source A không chứng minh HTTPS từ source B thành công.

### 4.1. Thử kết nối mặc định rồi đối chiếu một IP nguồn khác

~~~bash
# Thử HTTPS thông thường từ máy gặp lỗi:
curl -v --connect-timeout 5 --max-time 15 \
  https://api.example.test/health

# Chỉ định IP nguồn cục bộ hợp lệ trên host cho phép thử đối chứng:
curl -v --interface 10.10.10.20 \
  --connect-timeout 5 --max-time 15 \
  https://api.example.test/health
~~~

Tên `api.example.test` là **hostname minh họa**; thay bằng dịch vụ được phép truy cập. `--interface 10.10.10.20` yêu cầu `curl` bind đầu kết nối với địa chỉ này; khả năng hỗ trợ phụ thuộc bản build và môi trường. Nó **không** bảo đảm route đến đích sẽ qua `eth0`: kernel vẫn phải có một tuyến hợp lệ và chính sách có thể từ chối gói có nguồn đó. Không ép dùng một IP chưa được gán cho host.

Nếu có proxy qua biến môi trường hoặc chính sách hệ thống, `curl` có thể kết nối **đến proxy** trước, thay vì trực tiếp đến máy chủ ứng dụng. Khi cần kiểm tra đường trực tiếp và có quyền bỏ qua proxy trong môi trường thử nghiệm, mới xem xét `--noproxy '*'`; không tự ý bỏ proxy bắt buộc của doanh nghiệp. Đọc log `curl -v` để biết đích TCP thực sự, protocol được thương lượng và mã HTTP/TLS; ẩn thông tin xác thực trước khi chia sẻ.

Nếu DNS trả nhiều địa chỉ, cần ghi **IP đích mà kết nối thực sự dùng**. Ví dụ xác minh một IP cụ thể mà vẫn giữ hostname cho HTTPS:

~~~bash
# 10.20.30.40 là IP đã được xác minh của đích; tránh dùng IP cũ của CDN.
curl -v --resolve api.example.test:443:10.20.30.40 \
  --interface 10.10.10.20 \
  --connect-timeout 5 --max-time 15 \
  https://api.example.test/health
~~~

`--resolve` tạo ánh xạ hostname/cổng/IP tạm cho yêu cầu phù hợp, vẫn giữ hostname trong URL để kiểm tra tên chứng chỉ TLS và HTTP Host/SNI. Khi dùng proxy, cơ chế phân giải/định tuyến có thể thay đổi; không lấy phép thử này làm bằng chứng DNS của client «đã sửa». Không dùng `curl -k` để che lỗi xác minh chứng chỉ.

### 4.2. Ping có chọn địa chỉ nguồn — chỉ kiểm tra ICMP

~~~bash
# Linux: -I có thể nhận interface hoặc IP nguồn; ở đây chỉ định IP:
ping -I 10.10.10.20 -c 4 10.20.30.40

# Nếu muốn đối chứng qua nguồn Wi-Fi đã có trên host:
ping -I 172.16.50.20 -c 4 10.20.30.40
~~~

Nếu lần đầu được trả lời, lần hai timeout, điều đó chỉ chứng minh **hai phép thử ICMP có kết quả khác nhau**. Cần kiểm tra route, chính sách thiết bị trung gian và đường về; có thể gateway/filter chặn nguồn `172.16.50.20`, hoặc route vẫn đi qua `eth0` nhưng dùng nguồn bất thường. Đừng đồng nhất ICMP với HTTPS: đích có thể rate-limit hoặc chặn ICMP.

### 4.3. Packet capture để nhìn nguồn, cổng và hướng

Trên Linux có quyền bắt gói, sau khi đã xác định interface thực:

~~~bash
# Bắt số gói giới hạn trên eth0 tới API nội bộ:
sudo tcpdump -ni eth0 -c 40 \
  'host 10.20.30.40 and (tcp port 443 or icmp)'

# Khi chưa rõ interface ra, quan sát tất cả interface Linux mà -i any hỗ trợ:
sudo tcpdump -ni any -c 60 \
  'host 10.20.30.40 and (tcp port 443 or icmp)'
~~~

Đặc biệt lưu ý **SYN có địa chỉ nguồn nào**, có SYN-ACK quay lại không, RST xuất hiện ở đâu, và gói có thực sự rời **interface mà bạn cho là đúng** không. Capture `-i any` trên Linux thường dùng định dạng cooked capture; không phải lúc nào cũng hiện đầy đủ thông tin lớp 2/VLAN hoặc giải thích được NIC offload, NAT và điểm quan sát. Packet capture tại host chỉ thấy địa chỉ trước/sau NAT tùy điểm capture; kiểm tra trên firewall/gateway hoặc log server khi cần biết IP nguồn mà đích thực sự nhận.

Không thấy gói **chưa đủ** để kết luận ứng dụng không gửi: có thể đang bắt nhầm namespace, filter sai IP do DNS chọn địa chỉ khác, kết nối qua proxy, traffic đi IPv6 hoặc interface khác. Chỉ bắt gói trong phạm vi được phép, giới hạn thời gian và bảo vệ dữ liệu nhạy cảm.

## 5. Trên Windows: IP, route metric và địa chỉ nguồn

Windows cũng có thể có nhiều adapter vật lý/ảo: Ethernet, Wi-Fi, VPN, Hyper-V, WSL hoặc tunnel. Interface metric và route metric giúp xếp ưu tiên tuyến, nhưng **quy tắc route cụ thể, chính sách và loại địa chỉ** vẫn cần được xét trước khi kết luận.

Mở PowerShell, dùng các phép đo đọc cấu hình:

~~~powershell
# Liệt kê các adapter và địa chỉ IPv4, trạng thái nguồn:
Get-NetAdapter
Get-NetIPAddress -AddressFamily IPv4 |
  Format-Table InterfaceAlias,IPAddress,PrefixLength,SkipAsSource,AddressState -AutoSize

# IPv6 có thể có địa chỉ global, link-local và temporary:
Get-NetIPAddress -AddressFamily IPv6 |
  Format-Table InterfaceAlias,IPAddress,PrefixLength,AddressState -AutoSize

# Xem gateway và DNS theo adapter:
Get-NetIPConfiguration
Get-DnsClientServerAddress

# Xem route và metric; metric interface cần đọc riêng:
Get-NetRoute -AddressFamily IPv4 |
  Format-Table DestinationPrefix,NextHop,InterfaceAlias,RouteMetric -AutoSize
Get-NetIPInterface -AddressFamily IPv4 |
  Format-Table InterfaceAlias,InterfaceMetric,ConnectionState -AutoSize

# Có thể dùng route print để xem tổng hợp:
route print -4
~~~

Trong Windows, khi so các route phù hợp, chi phí hiệu dụng thường kết hợp **route metric và interface metric**; vẫn cần xét độ cụ thể của prefix. Một default route của Wi-Fi có metric thấp không nhất thiết thắng một static route `10.20.30.0/24` qua Ethernet. Trường `SkipAsSource` có ảnh hưởng đến việc chọn địa chỉ IPv4 nguồn tự động trong một số cấu hình, nhưng **không thay thế route** và không có nghĩa một địa chỉ bị đánh dấu sẽ không bao giờ được ứng dụng bind trực tiếp.

Để xem route và nguồn theo đích trên các bản Windows hỗ trợ:

~~~powershell
# Xem đường được chọn cho IP đích; có thể trả interface/source:
Find-NetRoute -RemoteIPAddress 10.20.30.40

# Kiểm thử một kết nối TCP và quan sát SourceAddress, InterfaceAlias:
Test-NetConnection -ComputerName api.example.test -Port 443 -InformationLevel Detailed

# Chẩn đoán chọn tuyến trên phiên bản hỗ trợ tham số DiagnoseRouting:
Test-NetConnection -ComputerName 10.20.30.40 -DiagnoseRouting -InformationLevel Detailed

# ICMP từ địa chỉ nguồn cụ thể (thay IP theo host thực):
ping -S 10.10.10.20 -n 4 10.20.30.40
~~~

Các cmdlet phụ thuộc phiên bản Windows/PowerShell và module mạng có sẵn. Nếu phiên PowerShell không có `Find-NetRoute` hoặc tham số chẩn đoán trên, dùng `route print`, `Get-NetRoute` và kết quả `Test-NetConnection` khả dụng rồi ghi giới hạn phép đo; lỗi «command not recognized» không chứng minh mạng hỏng. `Test-NetConnection -Port` chỉ đo TCP, chưa chứng minh TLS hay HTTP hoạt động. Lệnh `ping -S` trên Windows chỉ định nguồn ICMP, không phải nguồn mọi ứng dụng.

## 6. Khi IPv4 hoạt động nhưng IPv6 thất bại

Máy nhiều giao diện thường có nhiều địa chỉ IPv6: link-local `fe80::/10` ở từng interface, địa chỉ global, địa chỉ temporary/privacy và có thể nhiều default route IPv6. Ứng dụng truy cập hostname có bản ghi `A` lẫn `AAAA` có thể chọn thử IPv6 trước hoặc song song theo chính sách **Happy Eyeballs**; lựa chọn đích và lựa chọn nguồn là hai bước liên quan nhưng khác nhau.

Ví dụ kiểm tra:

~~~bash
# Quan sát địa chỉ IPv6 và source của một route:
ip -6 addr show
ip -6 rule show
ip -6 route get 2001:db8:20::40

# Kiểm tra cùng hostname qua từng họ địa chỉ khi công cụ hỗ trợ:
curl -4 -v --connect-timeout 5 --max-time 15 \
  https://api.example.test/health
curl -6 -v --connect-timeout 5 --max-time 15 \
  https://api.example.test/health
~~~

`2001:db8::/32` là dải IPv6 dành cho tài liệu. Nếu `curl -4` thành công nhưng `curl -6` thất bại, đừng kết luận ngay là «source address sai»: có thể không có IPv6 default route, gateway chặn, đích `AAAA` chưa phục vụ, firewall IPv6, DNS trả khác hoặc IPv6 source đang ở trạng thái không phù hợp. Kiểm tra IPv6 route tới **đúng địa chỉ AAAA**, source address đã chọn và TCP/TLS theo họ địa chỉ tương ứng.

**Địa chỉ link-local IPv6** chỉ có giá trị trong phạm vi liên kết (link); khi cùng một máy có nhiều interface, địa chỉ `fe80::...` thường cần định danh zone/interface (ví dụ suffix `%eth0` trong ngữ cảnh Linux được hỗ trợ). Không thể tự dùng một `fe80::` làm địa chỉ nguồn để truy cập dịch vụ Internet.

## 7. Những tình huống làm kết quả khác route dự kiến

### 7.1. VPN và split tunnel

Khi VPN kết nối, máy có thể được thêm các route đến mạng doanh nghiệp hoặc cả default route. Nếu route nội bộ qua VPN có prefix cụ thể hơn, traffic ứng dụng có thể đi VPN dù Ethernet/Wi-Fi vẫn là default route. DNS nội bộ có thể trả **IP riêng** khác với DNS công cộng.

**Cách xác nhận:** ghi thời điểm VPN lên/xuống, so bảng route/policy, DNS answer, IP đích và source trước/sau, rồi kiểm tra route thực tế. Không tự vô hiệu hóa VPN để «sửa» lỗi: việc tắt VPN có thể đổi cả đường và chính sách bảo mật, làm mất tính tương đương của phép thử.

### 7.2. Hai giao diện cùng subnet hoặc cùng default route

Ví dụ máy có Ethernet `192.168.1.10/24` và Wi-Fi `192.168.1.11/24`, cả hai đều cùng subnet trong một thiết kế không phù hợp. Máy có thể có các route `192.168.1.0/24` chồng nhau; ARP/neighbor resolution, chọn interface ra và MAC nhận phản hồi có thể không như kỳ vọng. Với hai default route, ứng dụng cũng có thể dùng đường khác sau khi metric, trạng thái link hoặc policy thay đổi.

**Cách xác nhận:** đối chiếu `ip route get`/`Find-NetRoute`, interface metric, ARP/neighbor cache và capture tại hai interface. Không giả định «card cắm dây luôn được ưu tiên» hoặc «ping theo một interface là mọi ứng dụng theo interface đó».

### 7.3. Container, pod, network namespace và VRF

Một container/pod có thể có routing table, interface và IP riêng, thường không trùng với host. Trên Linux, kiểm tra namespace hiện tại:

~~~bash
readlink /proc/self/ns/net
ip -br addr
ip route
~~~

Kiểm tra phải chạy từ **đúng network namespace của ứng dụng**. `ip route get` trên host không chứng minh route trong pod giống vậy. Nếu có service mesh, egress proxy, CNI, VRF hoặc policy routing theo `fwmark`, còn phải xem luồng nào đã được chuyển hướng; `curl` dùng proxy có thể không trực tiếp kết nối tới IP đích ghi trong URL. Việc `nsenter` vào network namespace riêng **không tự động đồng bộ** mount namespace, `/etc/resolv.conf` hay biến môi trường proxy với ứng dụng.

### 7.4. Firewall, NAT và đường về không đối xứng

Máy chủ đích có thể nhận SYN với IP nguồn không nằm trong danh sách được phép; firewall trả reject hoặc bỏ gói. Kể cả SYN rời interface mong muốn, nếu đường về tới source không tồn tại hoặc qua thiết bị stateful khác, kết nối vẫn timeout. Một số host Linux bật kiểm tra **reverse path filtering (`rp_filter`)** có thể loại gói đến khi đường ngược được đánh giá không phù hợp, tùy chế độ và cấu hình; không coi mọi đường bất đối xứng đều bị drop.

Có thể kiểm tra trạng thái (đọc, không thay đổi) trên Linux:

~~~bash
sysctl net.ipv4.conf.all.rp_filter
sysctl net.ipv4.conf.eth0.rp_filter
ip -4 route get 10.10.10.20
~~~

Tham số `eth0` trong ví dụ phải được thay bằng interface thật. Giá trị `rp_filter` và cách kiểm tra hiệu lực liên quan cả cấu hình `all` và interface; kết quả một sysctl đơn lẻ chưa đủ để kết luận gói bị drop vì RPF. Muốn xác nhận cần xem logs/counters/capture và chiều packet thực tế.

Khi NAT xảy ra tại gateway, server đích có thể nhìn thấy IP công cộng của gateway thay vì `10.10.10.20`. Đừng dùng IP nguồn do server nhìn thấy để kết luận ngay hệ điều hành đã chọn interface nào; cần nối bằng **timestamp, 5-tuple kết nối (protocol, IP nguồn, cổng nguồn, IP đích, cổng đích), NAT translation và log** tại đúng điểm chuyển đổi.

## 8. Cây quyết định chẩn đoán từ địa chỉ nguồn đến ứng dụng

~~~mermaid
flowchart TD
    A["Ghi hostname/đích, thời điểm, ứng dụng và IP dự kiến"] --> B{"Đích thực tế A/AAAA/proxy đã xác định?"}
    B -- "Chưa" --> B1["Kiểm DNS, URL, proxy, IPv4/IPv6 và IP kết nối thực"]
    B -- "Rồi" --> C["Đọc IP/interface; ip rule + ip route get hoặc Windows Find-NetRoute"]
    C --> D{"Route, gateway, interface và source đúng thiết kế?"}
    D -- "Không" --> D1["Điều tra prefix, metric, policy routing, VPN, bind nguồn"]
    D -- "Có" --> E["Đo TCP/ICMP có giới hạn và quan sát socket/capture"]
    E --> F{"Có SYN rời máy với source dự kiến?"}
    F -- "Không" --> F1["Kiểm ứng dụng, firewall cục bộ, namespace, proxy, interface capture"]
    F -- "Có" --> G{"Có SYN-ACK về và TCP hoàn tất?"}
    G -- "Không" --> G1["Kiểm ACL, NAT, route chiều về, RPF, firewall, server listener"]
    G -- "Có" --> H["Kiểm tiếp TLS, HTTP, request ID và log ứng dụng"]
~~~

**Không nên rút gọn cây này thành «đổi metric».** Đổi metric chỉ có ý nghĩa khi đã chứng minh lỗi nằm ở thứ tự ưu tiên giữa các route cạnh tranh. Nếu route cụ thể hơn sai, policy routing đang áp dụng hoặc app bind nhầm nguồn, thay default-route metric có thể không ảnh hưởng lỗi hoặc làm hỏng dịch vụ khác.

## 9. Tình huống thực tế: phân tích từ quan sát đến kết luận

### Ca A — Server nội bộ chỉ truy cập được khi đi Ethernet

**Triệu chứng:** máy có cả `eth0 10.10.10.20` và `wlan0 172.16.50.20`. Truy cập HTTPS đến `10.20.30.40` đôi khi timeout sau khi VPN hoặc Wi-Fi thay đổi trạng thái.

**Bằng chứng giả định:**

~~~text
Khi thành công:
10.20.30.40 via 10.10.10.1 dev eth0 src 10.10.10.20
tcpdump eth0: SYN 10.10.10.20:46000 -> 10.20.30.40:443, SYN-ACK về

Khi lỗi:
10.20.30.40 via 172.16.50.1 dev wlan0 src 172.16.50.20
tcpdump wlan0: SYN 172.16.50.20:46300 -> 10.20.30.40:443, không thấy SYN-ACK
~~~

**Phân tích:** địa chỉ nguồn và route thay đổi trùng với thời điểm lỗi. Giả thuyết hợp lý là route cụ thể đến subnet API biến mất hoặc policy thay đổi, khiến gói đi theo mạng không có đường tới API hoặc bị ACL chặn. **Chưa thể kết luận** chính firewall hay router nào chặn nếu mới có capture phía client. Cần so bảng route, log VPN, log gateway/ACL và thông tin đường về để xác nhận.

### Ca B — App lỗi nhưng `ip route get` hiển thị đường đúng

**Triệu chứng:** `ip route get 10.20.30.40` hiển thị `eth0 src 10.10.10.20`, nhưng ứng dụng Java gửi tới API vẫn timeout. `ss -ntp` cho biết socket của process dùng nguồn `172.16.50.20` hoặc đang kết nối tới một IP của proxy thay vì API.

**Phân tích:** tra cứu route không chứa đầy đủ điều kiện của ứng dụng. Kiểm tra cấu hình socket bind, proxy/VPN, network namespace và route theo nguồn; dùng capture để xác định gói thực tế. Không đổi tuyến chỉ vì giả định rằng mọi app dùng cùng cách tra cứu route như lệnh mặc định.

### Ca C — IPv4 được, IPv6 thất bại

**Triệu chứng:** `curl -4 https://api.example.test` thành công, `curl -6` timeout. DNS có cả A và AAAA. Máy có IPv6 global trên hai interface nhưng `ip -6 route get <địa chỉ AAAA>` cho thấy dùng một nguồn không được mạng đích chấp nhận hoặc không có route phù hợp.

**Phân tích:** đây là lỗi có phạm vi **IPv6/path tới địa chỉ AAAA**; cần kiểm tra IPv6 route, source, gateway, ACL, DNS và log đầu xa trước khi kết luận do chính sách chọn nguồn. Không tắt IPv6 như giải pháp mặc định khi chưa xác định nguyên nhân.

### Ca D — Firewall đích từ chối IP nguồn nhưng NAT làm nhiễu nhận định

**Triệu chứng:** capture client thấy `10.10.10.20:50000 → 10.20.30.40:443`, log server lại ghi gói từ `10.99.0.5`. Cấu hình gateway có SNAT từ mạng `10.10.10.0/24` thành `10.99.0.5`.

**Phân tích:** hai số liệu có thể cùng đúng vì điểm quan sát khác nhau. Để khớp phiên, so thời điểm, cổng, protocol, bảng NAT translation và log firewall. Nếu ACL server chỉ cho nguồn `10.10.10.20` mà thực tế thấy `10.99.0.5`, cần xác nhận chính sách và thiết kế NAT trước khi chỉnh whitelist.

### Ca E — Hai default route không gây lỗi cho một route cụ thể

**Triệu chứng:** Wi-Fi default metric 20, Ethernet default metric 100. Người dùng kết luận traffic tới `10.20.30.40` phải dùng Wi-Fi. Nhưng route đến `10.20.30.0/24` qua Ethernet vẫn hiện và `ip route get` chỉ `eth0`.

**Phân tích:** kết luận ban đầu bỏ qua **longest-prefix match**. Cần dùng route đúng đích và xác minh chính sách; metric của default route không đủ để suy ra route cho subnet nội bộ.

## 10. Bài tập kiểm tra và lời giải

| Bài tập/quan sát | Câu trả lời có căn cứ |
| --- | --- |
| Máy có `10.0.0.20/24` ở Ethernet và `192.168.50.20/24` ở Wi-Fi; route `10.1.0.0/16 via 10.0.0.1`, default qua Wi-Fi. Đích `10.1.2.3` sẽ ra đâu? | Route `10.1.0.0/16` cụ thể hơn default, nên tra cứu thông thường chọn Ethernet qua `10.0.0.1`; xác minh `ip route get 10.1.2.3` và policy thực tế. |
| `ip route get` chỉ đúng interface, nhưng packet capture không thấy SYN trên đó. | Chưa chứng minh ứng dụng gửi trực tiếp; kiểm tra ứng dụng bind/proxy, DNS chọn IP khác, IPv6, namespace, firewall local và filter capture. |
| SYN rời host có nguồn `172.16.50.20` nhưng không có SYN-ACK. | Kiểm tra route/ACL/NAT và đường về; timeout không xác định được chính xác thiết bị gây mất gói. |
| Windows hiển thị Wi-Fi metric thấp hơn Ethernet, nhưng IP đích thuộc mạng có static route qua Ethernet. | Prefix cụ thể có thể thắng default metric thấp hơn; kiểm `Find-NetRoute`, `Get-NetRoute` và socket thật. |
| API truy cập qua hostname thành công với `curl -4` nhưng thất bại với `curl -6`. | Phân biệt đường IPv6 tới AAAA và IPv4 tới A; kiểm tra source IPv6, route, gateway và ACL, không quy lỗi DNS/IPv6 nguồn khi chưa có dữ kiện. |
| Server log thấy nguồn khác IP được `ss` hiển thị tại client. | Có thể do NAT/proxy; đối chiếu 5-tuple, translation table và log tại điểm trung gian trước khi kết luận. |
| `ping -I eth0` thành công nhưng HTTPS qua proxy thất bại. | Hai phép thử tới đích và protocol khác nhau; phải xác định proxy thật sự, route tới proxy và phản hồi TLS/HTTP thay vì suy từ ICMP. |

### Mẫu ghi nhận cho một phiên điều tra

~~~text
Thời điểm / timezone:
Máy hoặc workload; OS, network namespace, VPN/proxy:
Ứng dụng, URL/hostname, IP đích thực sự (A/AAAA), port, protocol:
Interface và các IP/prefix hiện có:
Route/policy/metric tới đích; gateway, interface và source dự kiến:
Ứng dụng có bind nguồn hoặc đi qua proxy không?
Local socket IP:port / remote socket IP:port:
Packet capture có giới hạn: SYN, SYN-ACK, RST, interface, timestamp:
NAT translation / firewall log / server log, nếu có:
Điều đã xác nhận:
Giả thuyết và phép thử tiếp theo:
Giải pháp được phê duyệt; kiểm chứng sau thay đổi và cách quay lui:
~~~

## 11. Ghi nhớ

Với máy nhiều giao diện, kiểm tra kết nối mạng không chỉ là «có IP và có default route». Cần xác nhận **đích thật sự được chọn**, tra cứu route và policy cho đích đó, **interface/next hop**, **địa chỉ IP nguồn trước và sau NAT**, rồi đối chiếu với **socket và gói thực tế**. Một tuyến hợp lý trên giấy chưa chứng minh chiều đi và chiều về thông suốt.

Khi DNS, IPv4/IPv6, VPN, proxy, policy routing hoặc ứng dụng tự bind địa chỉ tham gia, phép thử trên host có thể khác giao dịch đang lỗi. Chỉ sau khi đã đối chiếu route, source, packet, ACL và log mới có cơ sở quyết định có cần chỉnh cấu hình hay không; việc thay metric, tắt firewall hoặc xóa route theo phỏng đoán có thể làm gián đoạn các kết nối đang hoạt động.
