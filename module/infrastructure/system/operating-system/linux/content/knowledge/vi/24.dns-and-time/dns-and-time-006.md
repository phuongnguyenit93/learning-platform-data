# Chẩn đoán DNS timeout, cache cũ và split DNS khi dùng VPN

Một dịch vụ không mở được theo tên có thể do DNS không phản hồi, dữ liệu phân giải còn cũ hoặc truy vấn bị gửi đến DNS không biết miền nội bộ. Cùng một biểu hiện “không vào được” cần các phép kiểm tra khác nhau. Bật lại VPN hoặc xóa mọi cache ngay từ đầu có thể làm hiện tượng biến mất tạm thời nhưng chưa giải thích được nguyên nhân.

Bài này thuộc chương **DNS và thời gian** của module **OPERATING_SYSTEM_LINUX**, lấy Ubuntu làm môi trường quản trị máy trạm và máy chủ. Mục tiêu là thu thập bằng chứng theo từng lớp, phân biệt timeout với phản hồi lỗi, xác định cache nào chứa dữ liệu cũ, chẩn đoán split DNS khi dùng VPN và sửa ở nguồn quản lý phù hợp.

## 1. Phân loại lỗi trước khi sửa

| Kết quả quan sát | Ý nghĩa ban đầu | Chưa được kết luận |
| --- | --- | --- |
| Không nhận phản hồi trước hạn | Timeout ở phép thử đó | Chưa biết do đường mạng, server, resolver hay filter |
| NXDOMAIN | DNS trả rằng tên không tồn tại theo dữ liệu đang hỏi | Không đồng nghĩa mất kết nối đến DNS |
| NOERROR nhưng không có loại bản ghi cần tìm | Có thể là NODATA hoặc kết quả cần đọc thêm | Không tự là lỗi transport |
| SERVFAIL | Server không hoàn thành việc trả lời | Cần xem recursion, DNSSEC, upstream và log |
| REFUSED | Server từ chối câu hỏi theo chính sách | Có thể sai server, ACL hoặc phạm vi được phép |
| Có địa chỉ cũ | Một nguồn đang trả địa chỉ ấy | Chưa chứng minh cache cục bộ là thủ phạm |
| Có địa chỉ đúng nhưng dịch vụ vẫn lỗi | Phân giải đã đạt một phần | Tiếp tục route, cổng, TLS hoặc ứng dụng |

Đọc cả tên hỏi, loại bản ghi và server được hỏi. Nếu một lệnh hỏi A còn lệnh khác hỏi AAAA, kết quả khác nhau chưa phải mâu thuẫn. Nếu một lệnh hỏi tên đầy đủ còn lệnh khác hỏi tên ngắn qua search domain, câu hỏi thực tế cũng có thể khác.

NXDOMAIN và NODATA có thể được lưu trong negative cache. Khi một bản ghi vừa được tạo, máy vẫn có thể nhận kết quả “chưa tồn tại” từ một cache chưa hết hạn. Tham khảo [negative caching, RFC 2308](https://www.rfc-editor.org/rfc/rfc2308.html).

Điểm xuất phát của chẩn đoán là một quan sát đủ cụ thể, chẳng hạn: “Lúc 10:15, sau nối VPN, resolvectl hỏi git.lab.example.test thất bại; dig đến DNS VPN trả địa chỉ đúng”. Câu này tạo ra giả thuyết kiểm chứng được, khác với “DNS bị lỗi”.

## 2. Lab và sơ đồ hai quyết định độc lập

### 2.1. Dữ kiện dùng trong bài

| Thành phần | Giá trị minh họa |
| --- | --- |
| Máy | Ubuntu có quyền quản trị lab |
| Resolver | systemd-resolved đang hoạt động |
| Link LAN | `enp1s0` |
| DNS LAN | `192.0.2.53` |
| Link VPN | `tun0`, phải đổi theo VPN thật |
| DNS nội bộ qua VPN | `10.77.0.53` và `10.77.0.54` |
| Miền nội bộ | `lab.example.test` |
| Tên cần kiểm tra | `git.lab.example.test` |
| Địa chỉ dịch vụ mẫu | `10.88.0.20`, cần có dịch vụ thật nếu thử kết nối |
| Điểm quản lý | Profile VPN/NetworkManager hoặc công cụ VPN thực tế |
| Cứu hộ | Console hoặc đường quản trị độc lập trước thao tác gây gián đoạn |

Các địa chỉ và tên chỉ là dữ liệu minh họa. Bạn phải dựng DNS, VPN, route và bản ghi tương ứng trong lab được phép hoặc thay bằng dữ kiện thật đã cấp. Không có một DNS công cộng cung cấp sẵn vùng lab này. Bài không có đầu ra đã chạy thành công trên Ubuntu.

Chỉ hỏi các server và tên bạn được phép kiểm tra. Không gửi tên nội bộ của một tổ chức đến DNS công cộng để “xem thử”. Nếu cần tên đối chứng ngoài miền nội bộ, dùng tên và resolver đối chứng do lab chuẩn bị.

### 2.2. DNS routing khác IP routing

Khi ứng dụng hỏi `git.lab.example.test`, hệ thống phải giải quyết hai quyết định:

1. **Chọn DNS:** tên này phải hỏi DNS nào, trong phạm vi link nào?
2. **Gửi gói:** kernel đưa gói đến địa chỉ DNS ấy bằng route và nguồn nào?

~~~mermaid
flowchart LR
    A[Ứng dụng hỏi tên] --> B[Resolver chọn phạm vi DNS]
    B --> C[Chọn DNS VPN 10.77.0.53]
    C --> D[Kernel chọn route IP]
    D --> E[Đường hầm VPN]
    E --> F[DNS trả lời]
    F --> G[Ứng dụng nhận địa chỉ dịch vụ]
~~~

Khai báo route-only domain không tự tạo route IP đến DNS. Có route đến 10.77.0.53 cũng không tự nói với resolver rằng mọi tên lab.example.test phải hỏi server ấy.

Sau khi DNS trả địa chỉ dịch vụ, còn một quyết định route khác để đi đến `10.88.0.20`. DNS hoạt động chưa chứng minh VPN đã có route đến mọi subnet ứng dụng.

### 2.3. Split DNS và split tunnel là hai yêu cầu khác nhau

Split DNS phân chia nơi hỏi tên theo miền. Split tunnel phân chia đường đi của lưu lượng IP. Một VPN có thể dùng split tunnel nhưng yêu cầu mọi DNS qua VPN; một VPN khác chỉ nhận truy vấn cho miền nội bộ.

Hãy viết chính sách trước khi kiểm tra:

| Nhóm tên hoặc lưu lượng | Yêu cầu ví dụ |
| --- | --- |
| Tên dưới lab.example.test | Chỉ hỏi DNS nội bộ qua VPN |
| Tên đối chứng ngoài miền | Dùng đường DNS do chính sách lab quy định |
| Lưu lượng đến DNS VPN | Đi tun0 theo route đúng |
| Lưu lượng đến dịch vụ nội bộ | Đi route VPN đến subnet dịch vụ |
| Khi VPN ngắt | Hành vi với tên nội bộ phải được quy định rõ |

Nếu yêu cầu tên nội bộ không được hỏi ra ngoài khi VPN ngắt, một route-only domain chỉ tồn tại lúc VPN hoạt động chưa đủ để chứng minh yêu cầu đó. Cần thiết kế chính sách lúc mất VPN và kiểm chứng bằng tên thử phù hợp, không suy từ một lần truy vấn thành công.

## 3. Thu thập hiện trạng khi hiện tượng còn xảy ra

### 3.1. Ghi mốc thời gian và phạm vi

Trước khi flush hoặc reconnect, ghi:

- VPN đang ngắt, đang nối hay vừa nối lại.
- Tên đầy đủ, tên ngắn và loại bản ghi bị ảnh hưởng.
- Ứng dụng nào bị lỗi; ứng dụng host hay container.
- Mọi tên đều lỗi hay chỉ miền nội bộ.
- Lỗi từ đầu hay chỉ sau thay bản ghi/chuyển mạng.
- Kết quả từ một máy đối chứng cùng chính sách, nếu có.
- Những thay đổi gần đây ở VPN, DNS, DHCP hoặc mạng LAN.

Chọn một tên thử cố định để so sánh. Dùng hàng loạt tên ngẫu nhiên làm mất cơ hội nhận biết cache, đồng thời có thể tạo truy vấn ra các miền không cần thiết.

### 3.2. Các lệnh quan sát trên Ubuntu

~~~bash
date --iso-8601=seconds
ip -br address
ip route show
ip rule show
ip -6 route show
ls -l /etc/resolv.conf
readlink -f /etc/resolv.conf
cat /etc/resolv.conf
grep '^hosts:' /etc/nsswitch.conf
systemctl is-active systemd-resolved
resolvectl status
~~~

Ghi output trong nhật ký lab với thời điểm. /etc/resolv.conf chứa 127.0.0.53 có thể đúng vì client đang hỏi stub cục bộ. Nó không cho biết toàn bộ upstream và miền theo link.

Nếu NetworkManager quản lý VPN:

~~~bash
nmcli -f NAME,UUID,TYPE,DEVICE connection show --active
nmcli device show tun0
~~~

Thay tên link thật. VPN khác có thể cần công cụ trạng thái riêng. Không bật NetworkManager hay đổi renderer chỉ để chạy cùng lệnh mẫu.

Đọc thêm trạng thái của hai link:

~~~bash
resolvectl status enp1s0
resolvectl status tun0
~~~

Phân biệt DNS Servers, Current DNS Server, Domains và DefaultRoute theo link. Một trường trong tệp nguồn không bảo đảm đã được áp dụng vào resolver. Resolvectl cung cấp trạng thái global/per-link và truy vấn qua systemd-resolved; xem [resolvectl](https://www.freedesktop.org/software/systemd/man/latest/resolvectl.html).

### 3.3. Không coi mọi ứng dụng đều hỏi cùng resolver

Các đường thường gặp:

| Client | Nguồn hoặc đường có thể dùng |
| --- | --- |
| Ứng dụng qua glibc/NSS | Hosts, resolve, dns và module theo nsswitch |
| resolvectl | systemd-resolved |
| dig hỏi rõ @server | DNS server được chỉ định |
| Trình duyệt/app có DNS riêng | Có thể dùng resolver hoặc DNS qua HTTPS riêng |
| Container | Resolver trong namespace/runtime của container |

Nếu getent dùng được mà một trình duyệt không dùng được, chưa đủ lý do sửa mọi DNS của host. Nếu dig trực tiếp dùng được mà resolver thất bại, đó là bằng chứng khoanh vùng có ích.

Không lấy việc truy cập một website được bằng tên làm chứng minh toàn bộ IPv6 hoặc split DNS đã tốt: ứng dụng có thể dùng IPv4 hay một đường resolver khác.

## 4. Nhánh một: DNS timeout

### 4.1. Hỏi trực tiếp DNS đã được cấp, có thời hạn hữu hạn

Trên máy có dig và DNS VPN lab thực sự tồn tại:

~~~bash
dig @10.77.0.53 git.lab.example.test. A +time=2 +tries=1
dig @10.77.0.54 git.lab.example.test. A +time=2 +tries=1
~~~

Dấu chấm cuối giữ câu hỏi tên tuyệt đối. Thời gian chờ và số lần thử giúp phép kiểm tra nhanh, không chứng minh mọi mạng phải dùng ngưỡng 2 giây. Đọc SERVER, status, phần trả lời và thời gian; đừng dùng riêng mã thoát để gọi một phản hồi lỗi là thành công.

Hai DNS trong cùng phạm vi cần phục vụ các vùng tương đương. Nếu một server biết miền nội bộ còn server kia không biết, vấn đề có thể không phải timeout. Danh sách server không phải cơ chế “hỏi mọi nơi cho đến khi có câu trả lời thích”.

Các tùy chọn dig dùng trong bài có thể đối chiếu với [tài liệu BIND](https://bind9.readthedocs.io/en/stable/manpages.html#dig-dns-lookup-utility).

### 4.2. Xem đường IP đến DNS

~~~bash
ip route get 10.77.0.53
ip route get 10.77.0.54
ip rule show
~~~

Đọc link, next hop và source. Nếu policy routing được dùng, xem các bảng mà rule tham chiếu; bảng main không đại diện cho mọi quyết định.

Các lỗi điển hình gồm subnet LAN trùng subnet DNS của VPN, route cụ thể hơn đi sai card, route VPN chưa được cài hoặc địa chỉ nguồn không được phía VPN cho phép. Không thêm một default route khác để thử ngẫu nhiên.

Route get chỉ cho biết quyết định của kernel trong câu hỏi tra cứu đó; nó không chứng minh server đã nhận gói. Ứng dụng có socket bound, mark, namespace hoặc chính sách khác có thể cần phép quan sát tương ứng. Tham khảo [ip route](https://man7.org/linux/man-pages/man8/ip-route.8.html).

### 4.3. Ping chỉ cung cấp một phần bằng chứng

DNS không trả lời có thể vẫn ping được; ping không trả lời cũng không chứng minh DNS không hoạt động. Kiểm tra đúng dịch vụ và giao thức.

Nếu route đúng nhưng query timeout, xem dịch vụ DNS, ACL, firewall, đường trả về và trạng thái tunnel. Cần phối hợp phía server khi chỉ quan sát client chưa đủ. Không tắt firewall toàn bộ để biến một giả thuyết thành phép thử.

### 4.4. So sánh UDP và TCP bằng cùng câu hỏi

Với server lab được phép:

~~~bash
dig @10.77.0.53 git.lab.example.test. A +notcp +ignore +time=2 +tries=1
dig @10.77.0.53 git.lab.example.test. A +tcp +time=2 +tries=1
~~~

Lệnh đầu không chuyển sang TCP chỉ vì câu trả lời UDP bị đánh dấu truncated; lệnh sau chủ động dùng TCP. Hai lệnh cần cùng tên, loại và server để phép so sánh có ý nghĩa.

| Kết quả | Hướng điều tra |
| --- | --- |
| UDP timeout, TCP trả lời | Đường UDP, lọc gói, kích thước phản hồi, fragment/MTU hoặc chính sách server |
| UDP trả lời, TCP timeout | Khả năng TCP/53, ACL/firewall hoặc dịch vụ DNS |
| UDP có TC, TCP thất bại | Client cần đường TCP để nhận câu trả lời đầy đủ |
| Cả hai timeout | Route, tunnel, server, filter hoặc đường trả về |
| Cả hai trả cùng NXDOMAIN | Transport có phản hồi; chuyển sang kiểm tra tên/vùng/chọn server |

Các kết quả khoanh vùng, không tự chứng minh nguyên nhân cuối. Khi chỉ phản hồi lớn thất bại qua VPN, cần xem EDNS, MTU và cơ chế ICMP liên quan. Không tùy tiện giảm MTU mọi card hoặc tắt EDNS/DNSSEC toàn hệ thống.

TCP là một transport của DNS thông thường, không chỉ phục vụ zone transfer. Cho UDP/53 qua nhưng chặn mọi TCP/53 có thể tạo lỗi tùy loại và kích thước phản hồi. Tham khảo [DNS qua TCP, RFC 7766](https://www.rfc-editor.org/rfc/rfc7766.html).

### 4.5. Quan sát gói trong lab khi cần thêm bằng chứng

Nếu có tcpdump và được phép quan sát đúng lưu lượng DNS lab, dùng một cửa sổ thời gian và filter hẹp. Ví dụ:

~~~bash
sudo timeout 15s tcpdump -ni tun0 -c 20 'host 10.77.0.53 and port 53'
~~~

Ở terminal khác, thực hiện một câu hỏi dig đã chọn. Lệnh kết thúc khi đủ số gói hoặc hết thời gian; không có đủ gói trước timeout không tự là lỗi của tcpdump. Chỉ dùng tên/giao diện/server thật của lab.

Quan sát giúp phân biệt:

- Không có query trên link dự kiến: kiểm tra route, namespace, cache hoặc client chọn server khác.
- Có query nhưng không có reply ở điểm quan sát: cần kiểm tra tiếp đường đi, server và đường trả về.
- Có reply nhưng client vẫn báo lỗi: đối chiếu transaction/câu hỏi, nội dung phản hồi và lớp resolver.
- Client chỉ hỏi stub loopback: cần xem đoạn từ resolver ra upstream, không chỉ client đến stub.

Không thấy gói trên tun0 chưa chứng minh không có DNS ở mọi nơi. Capture có thể sai link, filter hoặc không bao gồm transport mã hóa. Filter port 53 không cho thấy nội dung DNS-over-TLS/HTTPS; trên giao diện vật lý còn có thể chỉ nhìn thấy lớp VPN mã hóa.

Không dùng -A hoặc -X hay ghi pcap diện rộng nếu mục tiêu chỉ cần thời điểm, hướng và server. Kết quả DNS có thể chứa tên nội bộ; giữ dữ liệu theo phạm vi lab. Các tùy chọn cơ bản có trong [tcpdump trên Ubuntu](https://manpages.ubuntu.com/manpages/noble/man8/tcpdump.8.html).

### 4.6. Khi nhận SERVFAIL hoặc lỗi xác thực

SERVFAIL khác timeout: server đã có thể trả một phản hồi lỗi. Kiểm tra recursion/upstream và dữ liệu DNS trước khi đổi transport. Nếu có dấu hiệu lỗi DNSSEC, đọc log của resolver và trạng thái đồng hồ:

~~~bash
timedatectl status
journalctl -b -u systemd-resolved --no-pager -n 100
~~~

DNSSEC có dữ liệu chữ ký với thời hạn; đồng hồ sai hoặc chuỗi xác thực lỗi có thể ảnh hưởng kết quả. Đây là một giả thuyết cần bằng chứng, không phải mọi SERVFAIL đều do giờ sai. Tham khảo [DNSSEC, RFC 4033](https://www.rfc-editor.org/rfc/rfc4033.html).

Không tắt xác thực toàn máy để biến phép thử thành thành công. Ghi rõ trạng thái thời gian, lỗi cụ thể và nguồn dữ liệu cần sửa. Thay NTP, trust anchor hoặc DNS policy là thay đổi riêng cần phạm vi tương ứng.

## 5. Nhánh hai: dữ liệu cũ và cache

### 5.1. Xác định tầng nào đang trả dữ liệu cũ

Một chuỗi có thể gồm:

~~~text
Ứng dụng → cache ứng dụng → resolver cục bộ → recursive DNS/VPN → authoritative DNS
~~~

Ngoài cache còn có hosts, một vùng DNS khác theo split horizon, bản ghi CNAME và các server chưa đồng bộ. Địa chỉ “cũ” có thể vẫn là kết quả đúng theo phạm vi của server được hỏi.

Lập phép so sánh bằng cùng QNAME/QTYPE:

| Nơi hỏi | Dữ liệu cần ghi |
| --- | --- |
| Ứng dụng | Địa chỉ thực sự dùng, thời điểm, kết nối cũ hay mới |
| NSS/getent | Kết quả và khả năng từ hosts/module khác |
| Resolver cục bộ | Kết quả, link và nguồn nếu công cụ cho biết |
| Từng recursive DNS được phép | Địa chỉ, TTL, mã phản hồi |
| Authoritative do quản trị viên chỉ định | Dữ liệu nguồn, phiên bản vùng nếu phù hợp |

Không dùng dig +trace cho tên nội bộ như một bước mặc định: nó có thể gửi câu hỏi ra ngoài phạm vi DNS nội bộ và không phản ánh đường split DNS của client. Chỉ hỏi authoritative nội bộ khi bạn đã biết đúng server và được phép.

### 5.2. Đọc TTL theo mốc thời gian

Ví dụ độc lập, không chạy thật:

- Lúc t=0, cache nhận bản ghi A cũ với TTL 180 giây.
- Lúc t=60 giây, authoritative đã đổi sang địa chỉ mới.
- Trong mô hình cache đơn giản chưa refresh, bản cũ còn khoảng 120 giây tuổi thọ ở cache đó.

Hạ TTL trên authoritative sau khi cache đã nhận bản cũ không quay ngược thời gian để rút ngắn TTL đã nhận. Khi lập một lần đổi địa chỉ có kế hoạch, cần xét TTL trước khi thay dữ liệu và vòng đời của các cache liên quan.

Không coi phép tính TTL đơn giản là cam kết tuyệt đối cho mọi hệ thống. Prefetch, giới hạn TTL, policy cache và các cơ chế serve-stale có thể làm quan sát khác. Một số recursive resolver có thể phục vụ dữ liệu cũ theo chính sách phục hồi khi không làm mới được nguồn; xem [serve-stale, RFC 8767](https://www.rfc-editor.org/rfc/rfc8767.html).

Giá trị TTL giảm qua các lần hỏi có thể gợi ý cache đang phục vụ bản đã lưu, nhưng không xác định được chính xác mọi cache trung gian. Cần kết hợp server đã hỏi và chính sách triển khai.

### 5.3. Negative cache sau khi tên mới được tạo

Tình huống độc lập: client hỏi một tên chưa tồn tại và recursive DNS lưu NXDOMAIN. Sau đó người quản trị tạo tên ấy. Client vẫn có thể nhận NXDOMAIN từ cache chưa hết hạn.

Trong cơ chế negative caching chuẩn, thông tin SOA của phản hồi âm giúp xác định thời gian lưu; không lấy TTL của bản A vừa tạo làm thời gian mà phản hồi NXDOMAIN cũ sẽ hết. NXDOMAIN liên quan tên, còn NODATA liên quan loại bản ghi được hỏi theo cơ chế tương ứng.

Nếu một tên mới chỉ có A mà không có AAAA, câu trả lời thiếu AAAA có thể đúng. Đừng chờ tạo A sẽ tự làm mọi loại bản ghi có dữ liệu.

Phần cần xác minh là: authoritative hiện đã có dữ liệu chưa, recursive nào còn phản hồi âm, và client có đang hỏi đúng phạm vi không. Flush cache cục bộ không xóa cache âm trên recursive upstream.

### 5.4. Bỏ qua cache cục bộ có mục đích

Với phiên bản resolvectl hỗ trợ:

~~~bash
resolvectl query git.lab.example.test
resolvectl --cache=no query git.lab.example.test
~~~

Tùy chọn --cache=no có từ systemd 248, bỏ việc dùng cache bản ghi DNS cục bộ cho lookup theo cơ chế công cụ. Nó không ra lệnh cho recursive upstream quên cache của server ấy. Các nguồn tổng hợp cục bộ/hosts cũng là vấn đề khác cần kiểm tra khi có liên quan.

Nếu phiên bản không hỗ trợ, đọc help/man cài trên máy và dùng phép so sánh khác phù hợp. Không coi lỗi tùy chọn là lỗi DNS. Các bản mới có thể có show-cache hoặc show-server-state, nhưng không giả định mọi Ubuntu LTS đều cung cấp chúng. Xem [tùy chọn cache và các lệnh resolvectl](https://www.freedesktop.org/software/systemd/man/latest/resolvectl.html).

Dùng dig @DNS nội bộ có thể bỏ qua cache của resolved nhưng vẫn hỏi recursive DNS có cache riêng. Một phép hỏi trực tiếp thành công và một phép hỏi ứng dụng sai là dữ kiện để khoanh vùng, không phải lý do xóa mọi thành phần.

### 5.5. Flush đúng cache sau khi đã giữ bằng chứng

Nếu đã xác định cần thử làm mới cache systemd-resolved, ghi kết quả trước rồi:

~~~bash
sudo resolvectl flush-caches
resolvectl query git.lab.example.test
~~~

Lệnh làm mới cache của dịch vụ này, không xóa cache của trình duyệt, JVM, proxy, container hoặc recursive DNS. Nó cũng không đổi DNS server/domain của VPN.

Không chạy reset-server-features như đồng nghĩa với flush-caches: lệnh ấy xử lý thông tin khả năng server mà resolver học được, là một loại trạng thái khác. Chỉ dùng khi giả thuyết liên quan cần kiểm tra.

Nếu kết quả vẫn cũ sau flush, dừng việc lặp flush. Kiểm tra server đang được hỏi, hosts, CNAME, recursive upstream và dữ liệu authoritative. Nếu flush làm đúng tạm rồi lỗi trở lại, có thể nguồn/policy vẫn đưa client về phạm vi sai.

### 5.6. Phân biệt cache DNS với kết nối ứng dụng cũ

Ứng dụng có thể tiếp tục dùng TCP connection hoặc connection pool đã tạo đến địa chỉ cũ. DNS mới trả đúng không tự chuyển một kết nối đang mở sang IP khác.

Kiểm tra một kết nối mới theo cơ chế của ứng dụng, địa chỉ thực tế và cấu hình proxy. Không restart một dịch vụ sản xuất chỉ để làm phép thử khi chưa xác định phạm vi ảnh hưởng. Nếu chỉ trình duyệt còn khác, xem DNS riêng và cache của trình duyệt theo chính sách môi trường.

## 6. Nhánh ba: split DNS khi VPN hoạt động

### 6.1. Quy tắc chọn miền cần đọc từ runtime

Trong mô hình systemd-resolved, các search/routing domain giúp chọn phạm vi DNS. Miền khớp có nhiều nhãn hơn là miền cụ thể hơn; nếu nhiều link cùng khớp tốt như nhau, có thể có truy vấn qua nhiều phạm vi. Vì vậy không cấu hình cùng một miền trên các link khác nhau rồi mặc định VPN luôn thắng. Xem [quy tắc DNS routing của systemd-resolved](https://www.freedesktop.org/software/systemd/man/latest/systemd-resolved.service.html).

Ví dụ cần đạt:

| Link | DNS | Domain | Ý định |
| --- | --- | --- | --- |
| enp1s0 | DNS LAN | Theo chính sách LAN | Tên không thuộc miền VPN |
| tun0 | 10.77.0.53, 10.77.0.54 | ~lab.example.test | Tên đầy đủ trong miền nội bộ đi DNS VPN |

Dấu ~ biểu diễn route-only. Nó không thêm hậu tố cho tên ngắn git. Nếu người dùng cần git được mở rộng thành git.lab.example.test, cần một search domain thông thường phù hợp hoặc yêu cầu dùng FQDN.

~. là route-only gốc, ảnh hưởng các tên không có khớp cụ thể hơn. Đặt nó lên VPN có thể đúng cho chính sách mọi DNS qua VPN; không phải bước chữa chung cho mọi lỗi split DNS. Cần xác định cả tác động đến các tên ngoài miền và các link có domain cụ thể hơn.

### 6.2. So sánh ba phép hỏi

~~~bash
dig @10.77.0.53 git.lab.example.test. A +time=2 +tries=1
resolvectl query git.lab.example.test
getent ahosts git.lab.example.test
~~~

| Quan sát | Nhánh cần xem |
| --- | --- |
| Dig trực tiếp timeout | Đường/server/transport trước |
| Dig trực tiếp đúng, resolved sai | DNS/domain/link runtime, cache hoặc policy resolver |
| Resolved đúng, getent sai | NSS/hosts/module và môi trường client |
| Getent đúng, một app sai | Resolver/cache/proxy riêng của app |
| Mọi lớp đúng, dịch vụ sai | Route đến IP dịch vụ, cổng, TLS, ứng dụng |

Có thể dùng truy vấn có chỉ định link như một phép đối chiếu khi môi trường hỗ trợ:

~~~bash
resolvectl --interface=tun0 query git.lab.example.test
~~~

Đây không thay thế phép hỏi bình thường. Nếu chỉ ép link mới đúng, chính sách chọn link bình thường vẫn cần được sửa. Với DNS global hoặc một số chế độ resolver, tùy chọn interface có giới hạn; đọc help và thông tin thực tế của phiên bản.

### 6.3. Kiểm tra đường đến DNS và đường đến dịch vụ riêng nhau

~~~bash
ip route get 10.77.0.53
ip route get 10.88.0.20
~~~

Kết quả mong muốn trong lab phụ thuộc kế hoạch route VPN. DNS có thể ở một subnet và ứng dụng ở subnet khác. Việc tunnel chỉ có route đến DNS giải thích được tại sao tên ra đúng mà dịch vụ vẫn không đến được.

Nếu Wi-Fi hiện tại dùng subnet trùng mạng nội bộ, một route trực tiếp trên LAN có thể cạnh tranh với route VPN. So prefix cụ thể, rule và nguồn; không ghi đè default route để che xung đột.

### 6.4. Sửa tại nguồn quản lý VPN

Xác định đúng profile/công cụ đang tạo link, DNS và domain. Thay đổi lưu cần được thực hiện tại nguồn ấy: profile VPN được quản lý trực tiếp, cấu hình triển khai, hoặc chính sách server VPN được client hỗ trợ.

Với NetworkManager:

- Chọn đúng UUID của kết nối, không chỉ tên hiển thị có thể trùng.
- Đọc DNS/search domain và chính sách nhận DNS tự động của cả IPv4/IPv6.
- Đọc DNS plugin và cơ chế split DNS của môi trường.
- Xét priority nếu nhiều profile cùng đóng góp DNS/domain.
- Áp dụng lại bằng công cụ sở hữu kết nối trong cửa sổ có phương án truy cập dự phòng.

DNS priority có cơ chế riêng, gồm tác động đặc biệt của giá trị âm. Không đặt một số âm bất kỳ để “VPN luôn thắng” khi chưa hiểu các profile còn lại và các domain cụ thể hơn. Tham khảo [thuộc tính DNS của NetworkManager](https://networkmanager.dev/docs/api/latest/settings-ipv4.html).

Nếu sửa một profile do công cụ khác sinh, lần triển khai hoặc nối VPN sau có thể tạo lại giá trị. Một lần chạy resolvectl thành công không thay thế bước sửa nguồn.

Đừng ghi DNS nội bộ và DNS LAN thành một danh sách phẳng trong resolv.conf để thay split DNS. Nó không biểu diễn đầy đủ server nào phục vụ miền nào; các client đi trực tiếp qua danh sách ấy có thể khác đường NSS/API của resolver.

### 6.5. Phép thử runtime có giới hạn trong lab riêng

Chỉ thực hiện khi lab được thiết kế để bạn thay DNS runtime của tun0, đã ghi toàn bộ trạng thái ban đầu, link không có miền khác cần giữ và đã có cách để công cụ VPN áp dụng lại chính sách. Không dùng trực tiếp trên một VPN doanh nghiệp chỉ từ mẫu bài.

Nếu giả thuyết là “DNS VPN đúng và route đến DNS tốt nhưng thiếu domain routing”, một ứng viên runtime cho **lab split DNS chỉ miền nội bộ** có thể là:

~~~bash
sudo resolvectl dns tun0 10.77.0.53 10.77.0.54
sudo resolvectl domain tun0 '~lab.example.test'
sudo resolvectl default-route tun0 no
~~~

Các lệnh thay thiết lập per-link, không thêm một cách vô hại vào mọi cấu hình cũ. Domain list cần chứa đầy đủ những giá trị chính sách lab muốn giữ. Default-route ở đây là chính sách dùng link cho DNS không có khớp miền cụ thể; nó không xóa default route IP.

Kiểm tra ngay:

~~~bash
resolvectl status tun0
resolvectl query git.lab.example.test
getent ahosts git.lab.example.test
~~~

Sau đó kiểm tra tên đối chứng ngoài miền theo chính sách của lab. Nếu chỉ FQDN đạt mà git không đạt, nhớ route-only không tự tạo search suffix. Không thêm search domain nếu yêu cầu người dùng chỉ cần FQDN.

Khi kết thúc thử, dùng quy trình của công cụ sở hữu VPN để tái áp dụng trạng thái đã lưu và đọc lại runtime. Nếu dùng resolvectl revert trong nhánh chẩn đoán, hiểu rằng nó reset các thiết lập per-link liên quan; nó không phục hồi một snapshot tùy ý của mọi cấu hình trước đó. Một lần reconnect cũng có thể làm mất đường SSH nên phải được chuẩn bị.

Nếu ứng viên runtime sửa được lỗi, ghi bằng chứng rồi chuyển thay đổi cần giữ vào nguồn lâu dài. Chỉ kết luận cấu hình bền vững sau khi nối lại VPN và lặp các kiểm tra.

### 6.6. Kiểm tra truy vấn ngoài ý định

Một phép query nội bộ thành công không chứng minh nó chỉ đi đúng DNS dự kiến. Nếu nhiều link có cùng miền khớp hoặc ứng dụng dùng DNS riêng, có thể có truy vấn ngoài phạm vi mong muốn.

Trong lab, dùng tên thử đã được chuẩn bị, quan sát đúng các điểm có liên quan và ghi giới hạn:

- Resolver đã chọn link/server nào.
- Query được quan sát trên link nào, với filter nào.
- Ứng dụng có dùng DoH, proxy hoặc namespace khác không.
- Tên còn bị gửi đến nguồn khác trong phạm vi quan sát không.
- Sau khi VPN mất, chính sách xử lý tên nội bộ là gì.

Không có gói trong một capture ngắn với filter port 53 không chứng minh không có mọi hình thức rò truy vấn. Không dùng trang kiểm tra DNS bên ngoài để gửi các tên nội bộ thật. Chính sách yêu cầu chặn truy vấn khi VPN ngắt cần được thiết kế và kiểm chứng riêng.

## 7. Kiểm tra theo ba trạng thái của VPN

| Trạng thái | Cần quan sát | Tiêu chí phụ thuộc chính sách |
| --- | --- | --- |
| Trước nối VPN | DNS/domain của LAN, route, ứng dụng cơ sở | Các tên được phép ngoài VPN hoạt động đúng |
| Trong VPN | Link tunnel, DNS/domain, route đến DNS/dịch vụ, câu hỏi thật | Miền nội bộ đi đúng DNS; tên ngoài miền theo thiết kế |
| Sau ngắt VPN | DNS/domain VPN có được dọn, route có phù hợp, app có giữ trạng thái cũ | Không còn dùng DNS không thể đến; tên nội bộ tuân thủ chính sách khi mất VPN |

Thực hiện trong lab hoặc cửa sổ đã được chuẩn bị; đừng ngắt VPN đang là đường quản trị duy nhất. Nếu đường hầm đổi tên giữa các lần nối, đọc lại tên link thay vì hỏi một tun0 không còn tồn tại.

Ở mỗi trạng thái, dùng một tập lệnh nhất quán:

~~~bash
date --iso-8601=seconds
resolvectl status
ip route show
ip rule show
~~~

Trong trạng thái có VPN và được phép thử tên nội bộ, bổ sung các query đã chọn. Với trạng thái không có VPN, dùng tên thử và cách quan sát theo chính sách không lộ tên; không mặc định gửi tên nội bộ ra DNS LAN để xem có thất bại hay không.

Ghi cả nguồn lưu và runtime sau reconnect. Một tình huống phổ biến là DNS/domain runtime đúng do lệnh tạm, nhưng profile không chứa giá trị ấy nên lần nối sau lỗi quay lại. Ngược lại, source mới đúng nhưng profile chưa được áp dụng có thể khiến lần kiểm tra ngay vẫn dùng dữ liệu cũ.

## 8. Chọn phép sửa theo bằng chứng

| Bằng chứng nổi bật | Phạm vi cần sửa | Phép kiểm tra sau sửa |
| --- | --- | --- |
| Query không đến được DNS đã chỉ rõ | Route/tunnel/ACL/server hoặc transport | Cùng QNAME/QTYPE trực tiếp bằng UDP/TCP cần thiết |
| DNS trực tiếp đúng, resolver chọn sai link | Domain routing/profile tích hợp resolver | Query bình thường chọn đúng phạm vi sau reconnect |
| Local cache khác upstream đúng | Cache cục bộ theo chính sách | Trước/sau flush hoặc bỏ cache; không đổi server tùy tiện |
| Upstream recursive còn dữ liệu cũ | Cache/chính sách upstream hoặc dữ liệu nguồn | So với nguồn authoritative được phép, TTL và thời điểm |
| NXDOMAIN sau vừa tạo tên | Negative cache hoặc tên/vùng sai | So cùng câu hỏi ở recursive và nguồn được phép |
| Resolved đúng, NSS sai | Hosts/NSS/module | Getent thông thường và nguồn được chọn |
| Host đúng, app/container sai | Resolver/cache/proxy/runtime của app | Kiểm tra trong chính môi trường sử dụng |
| DNS đúng, dịch vụ không đến | Route dịch vụ/cổng/TLS/ứng dụng | Kết nối mới đến đúng tên và địa chỉ thực tế |
| Mọi thứ chỉ đúng trước reconnect | Nguồn lưu/quyền sở hữu chưa đúng | Source và runtime sau vòng đời VPN |

Thay đổi nhỏ và có điểm quay lại giúp giải thích tác dụng. Trước khi sửa profile hoặc nguồn mạng, lưu giá trị ban đầu và cách đảo ngược; khi có thể mất kết nối, giữ console. Sau khi phục hồi, xác minh cả trạng thái nguồn lẫn runtime.

Không dùng các thao tác sau làm bước chữa chung:

- Flush mọi cache lặp lại khi chưa xác định tầng.
- Ghi đè resolv.conf hoặc đặt tệp immutable.
- Thay DNS nội bộ bằng server công cộng.
- Tắt IPv6, DNSSEC, firewall hoặc đổi MTU toàn hệ thống.
- Xóa route và restart toàn bộ mạng qua đường SSH duy nhất.
- Tự động xác nhận thay đổi mạng khi chưa kiểm tra.

Mỗi thao tác ấy có thể thay phạm vi lớn hơn lỗi đang điều tra hoặc làm mất bằng chứng. Nếu một thay đổi ở lớp đó thật sự cần, lập giả thuyết, tiêu chí và phương án phục hồi riêng.

## 9. Ba ca chẩn đoán độc lập

### Ca A — Timeout do đường đến DNS

Dữ kiện giả lập:

- VPN đã báo kết nối.
- Query trực tiếp đến 10.77.0.53 timeout qua cả UDP và TCP.
- Route lookup đến 10.77.0.53 chọn enp1s0 vì LAN hiện tại có subnet trùng.
- Chưa có bằng chứng gói đã đến DNS VPN.

Kết luận phù hợp: cần điều tra xung đột route/subnet và chính sách VPN. Chưa có cơ sở gọi cache cũ là nguyên nhân. Sửa route theo thiết kế của hạ tầng, rồi lặp query trực tiếp; sau đó mới kiểm tra resolver chọn DNS và ứng dụng.

Không chữa bằng tăng timeout. Chờ lâu hơn không đưa gói sang đúng đường.

### Ca B — Dữ liệu cũ ở cache cục bộ

Dữ kiện giả lập độc lập:

- Query trực tiếp đến hai recursive DNS nội bộ đều trả địa chỉ mới.
- Truy vấn bình thường qua resolved trả địa chỉ cũ.
- Với cùng tên/loại, phép thử bỏ cache cục bộ theo công cụ trả dữ liệu mới.
- Không có mục hosts hoặc nguồn tổng hợp giải thích địa chỉ cũ trong ca này.

Kết luận phù hợp: bằng chứng tập trung vào cache bản ghi cục bộ. Ghi trạng thái rồi flush cache đúng dịch vụ, query lại và kiểm tra ứng dụng bằng kết nối mới. Không cần thay toàn bộ DNS server.

Nếu ứng dụng vẫn dùng IP cũ sau khi resolver đã đúng, tiếp tục cache/kết nối của ứng dụng thay vì khẳng định lệnh flush không hoạt động.

### Ca C — Thiếu domain routing của VPN

Dữ kiện giả lập độc lập:

- Route đến 10.77.0.53 đi tun0.
- Query trực tiếp đến DNS ấy trả bản ghi nội bộ đúng.
- Runtime không có domain cho lab.example.test trên VPN.
- Query bình thường sử dụng phạm vi LAN và nhận NXDOMAIN.

Kết luận phù hợp: cần cấu hình miền theo chính sách split DNS tại nguồn sở hữu VPN. NXDOMAIN từ một DNS không phục vụ vùng không phải bằng chứng vùng nội bộ thật sự không tồn tại.

Sau sửa, kiểm tra query bình thường, tên đối chứng ngoài miền và trạng thái sau reconnect. Nếu yêu cầu dùng tên ngắn, bổ sung yêu cầu search domain rõ ràng; route-only chỉ giải quyết lựa chọn DNS cho FQDN.

## 10. Bài tập tự giải

Các bài dưới đây độc lập; không cộng thời gian hoặc cấu hình giữa các tình huống.

### Bài 1 — Timeout hay phản hồi lỗi?

Một lần query đến DNS VPN nhận status REFUSED sau 20 ms. Một lần khác không nhận phản hồi trong 2 giây. Có nên gọi cả hai là timeout không? Với REFUSED, cần kiểm tra những dữ kiện nào?

### Bài 2 — Tuổi thọ cache dương

Tại t=0, một cache nhận bản ghi A với TTL 300 giây. Tại t=90, authoritative đổi địa chỉ; cache chưa refresh, không có serve-stale/prefetch hoặc giới hạn khác trong mô hình bài tập.

1. Ở t=90, bản cache cũ còn bao lâu theo mô hình?
2. Nếu authoritative đồng thời hạ TTL mới xuống 30 giây, bản cũ đã lưu có tự hết sau 30 giây không?
3. Flush cache cục bộ có đảm bảo recursive upstream quên bản cũ không?

### Bài 3 — Negative cache

Trong một ca độc lập, phản hồi âm có SOA TTL 600 giây và SOA MINIMUM 180 giây. Một recursive lưu phản hồi tại t=0; ở t=60 tên được tạo trong authoritative. Giả sử cơ chế negative caching chuẩn, chưa refresh và không có chính sách khác.

Thời gian lưu ban đầu theo hai giá trị ấy là bao nhiêu? Ở t=60 còn khoảng bao lâu? TTL của bản A mới có tự làm phản hồi âm cũ hết hạn không?

### Bài 4 — Route-only và tên ngắn

VPN có DNS 10.77.0.53 và domain ~lab.example.test. FQDN git.lab.example.test phân giải được nhưng git không được. Vì sao đây có thể phù hợp với cấu hình? Muốn hỗ trợ git cần làm rõ yêu cầu nào?

### Bài 5 — TCP được, UDP không được

Cùng server, tên và loại A: phép thử UDP-only timeout, TCP trả lời đúng. Có đủ để kết luận chắc chắn firewall chặn UDP không? Nêu ít nhất hai nhánh cần thu thập thêm bằng chứng.

### Bài 6 — Sau nối lại VPN

Một kỹ thuật viên chạy lệnh runtime để thêm domain, query đã đúng. Sau reconnect, domain biến mất và lỗi cũ quay lại. Thành phần nào chưa được quản lý đầy đủ? Phép kiểm tra nào chứng minh sửa lâu dài?

### Bài 7 — Dịch vụ còn vào IP cũ

Resolved và getent đều trả IP mới; một ứng dụng vẫn tiếp tục giao tiếp với IP cũ bằng kết nối đã mở từ trước. Có thể kết luận DNS vẫn trả sai không? Phép kiểm tra tiếp theo là gì?

## 11. Gợi ý tự đối chiếu

### Bài 1

Không. REFUSED là một phản hồi DNS nhận được; timeout là không nhận được kết quả trước hạn của phép thử. Với REFUSED, kiểm tra đúng server, câu hỏi, source IP/ACL, quyền recursion và phạm vi mà server được phép trả lời. Không tăng timeout để sửa việc server chủ động từ chối.

### Bài 2

Bản cũ còn khoảng 210 giây tại t=90 theo mô hình: 300 − 90. TTL mới 30 giây dành cho dữ liệu mới được nhận về sau, không sửa ngược tuổi thọ của bản đã lưu.

Flush cục bộ không xóa cache upstream. Cần hỏi và đối chiếu đúng recursive, nguồn authoritative được phép và thời điểm trước khi kết luận tầng nào còn cũ.

### Bài 3

Thời gian lưu ban đầu là min(600, 180) = 180 giây. Tại t=60 còn khoảng 120 giây trong mô hình đơn giản. TTL của bản A mới không tự hủy phản hồi âm đã lưu.

Cần xác minh authoritative đã có bản ghi và client đang hỏi đúng vùng. Đừng gọi mọi NXDOMAIN sau tạo tên là cache mà bỏ qua trường hợp hỏi sai DNS.

### Bài 4

Route-only không dùng làm hậu tố tìm kiếm tên ngắn. Nếu cần git, phải xác định search domain thông thường thích hợp, khả năng trùng tên và đường resolver ứng dụng dùng. Cũng có thể chính sách yêu cầu mọi người dùng FQDN; khi ấy không cần tạo hành vi tên ngắn.

### Bài 5

Chưa đủ kết luận duy nhất. Cần xem đường UDP và phản hồi tại các điểm quan sát, chính sách server, ACL, fragment/MTU và kích thước phản hồi/EDNS. TCP thành công thu hẹp phạm vi, không tự nói thiết bị nào đã bỏ UDP.

Không tắt firewall hoặc thay MTU mọi giao diện để thử. Dùng capture hẹp và dữ liệu server khi được phép.

### Bài 6

Nguồn lâu dài của VPN/profile chưa chứa hoặc chưa cung cấp chính sách runtime mong muốn. Sửa tại nguồn sở hữu, áp dụng có kế hoạch rồi reconnect trong lab; đọc source, DNS/domain runtime và lặp query bình thường sau sự kiện. Một lệnh runtime thành công là bằng chứng chẩn đoán, chưa phải cấu hình đã hoàn tất.

### Bài 7

Không. Ứng dụng có thể đang dùng connection pool hoặc cache riêng. Kiểm tra một kết nối mới theo cơ chế của ứng dụng và địa chỉ đích thực tế. Nếu kết nối mới cũng sai, tiếp tục resolver riêng/proxy/cache của ứng dụng; không lặp flush resolved khi tầng đó đã trả đúng.

## 12. Báo cáo và tiêu chí kết thúc

| Mục báo cáo | Nội dung cần có |
| --- | --- |
| Hiện tượng | Tên, QTYPE, ứng dụng, lỗi và thời điểm |
| Môi trường | Ubuntu, resolver/backend, phiên bản công cụ, trạng thái VPN |
| Đường mạng | Route/source đến DNS và đến dịch vụ, rule liên quan |
| Chính sách DNS | Server/domain theo link, nguồn lưu và quyền sở hữu |
| Phản hồi | Timeout hay RCODE, server đã hỏi, dữ liệu và TTL |
| Cache | Tầng nghi vấn, bằng chứng trước/sau phép thử có kiểm soát |
| Split DNS | Kết quả FQDN/tên ngắn, phạm vi DNS và giới hạn quan sát |
| Sửa và phục hồi | Thay đổi cụ thể, điểm quay lại và kiểm tra sau áp dụng |
| Vòng đời | Kết quả sau reconnect hoặc sự kiện đã chọn |
| Giới hạn | Phép thử, server hoặc dữ liệu chưa có điều kiện xác minh |

Chỉ kết thúc khi nguyên nhân được khoanh vùng bằng bằng chứng đủ dùng, thay đổi đúng phạm vi và các tiêu chí ứng dụng đạt sau sự kiện phù hợp. Nếu chưa đủ bằng chứng phía DNS server, ghi rõ phần cần phối hợp thay vì thay một server ngẫu nhiên để che lỗi.

Một kết luận tốt nêu được cả ba điều: truy vấn đã đi đến đâu, câu trả lời đến từ nguồn nào và trạng thái nào sẽ tái tạo kết quả sau khi VPN đổi. Đó là cơ sở để xử lý timeout, cache và split DNS một cách có thể lặp lại.
