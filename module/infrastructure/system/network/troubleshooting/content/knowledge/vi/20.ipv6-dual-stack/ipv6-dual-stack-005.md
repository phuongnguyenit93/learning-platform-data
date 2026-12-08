# Đối chiếu bản ghi AAAA với khả năng định tuyến thực tế

Một người vận hành chạy `dig AAAA api.example.com` và nhận địa chỉ IPv6 hợp lệ. Dashboard DNS cho biết bản ghi đã xuất bản; tuy nhiên người dùng vẫn gặp timeout khi truy cập dịch vụ. Kết luận “DNS IPv6 đã đúng nên mạng IPv6 chắc hoạt động” là **không có cơ sở**. DNS chỉ trả về một địa chỉ đích theo truy vấn và ngữ cảnh resolver. Kết nối thật còn cần **địa chỉ nguồn IPv6 dùng được, đường đi tới đích, đường về, Neighbor Discovery (ND), Router Advertisement (RA)/default route, chính sách firewall, listener dịch vụ và TLS/HTTP**.

Điều ngược lại cũng xảy ra: trình duyệt tải trang bình thường vì **chuyển sang IPv4** trong môi trường dual-stack, trong khi đường IPv6 hỏng hoàn toàn. `curl` hoặc ứng dụng cố dùng IPv6 có thể thất bại, còn trình duyệt vẫn trả trang 200. Để hiểu kết quả, ta phải xác định **địa chỉ nào thực sự được dùng**, khi nào fallback diễn ra, và lỗi nằm ở lớp nào.

Bài thuộc chương **IPv6 và dual-stack** của mô-đun **NETWORK_TROUBLESHOOTING**. Phương pháp là chẩn đoán có thứ tự từ triệu chứng và phạm vi ảnh hưởng qua DNS, IP/routing, TCP, TLS đến HTTP/gRPC; đo ở đúng điểm và đọc log/gói tin để khoanh vùng thay vì thay đổi cấu hình theo phỏng đoán.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **AAAA là bản ghi DNS ánh xạ tên sang địa chỉ IPv6**, không phải bằng chứng có kết nối IPv6 end-to-end.
2. Phân biệt response của **authoritative DNS, recursive resolver, cache/DoH, split-horizon** và địa chỉ được ứng dụng thực sự sử dụng.
3. Kiểm tra địa chỉ IPv6 nguồn, phạm vi (scope), trạng thái địa chỉ, default route, policy routing và IPv6 source-address selection.
4. Hiểu vai trò của **Router Advertisement (RA), Neighbor Discovery (ND), ICMPv6, PMTUD** và các dấu hiệu lỗi thường gặp.
5. Dùng `dig`/`nslookup`, `getent`/`resolvectl`, `ip -6`, `ping -6`, `tracepath`/`traceroute`, `curl -4/-6`, PowerShell và packet capture một cách có kiểm soát.
6. Phân biệt **IPv6 hỏng nhưng IPv4 fallback thành công** với lỗi DNS, TLS, HTTP, proxy, CDN hoặc backend; hiểu giới hạn của thuật toán Happy Eyeballs.
7. Nhận diện các kiến trúc **DNS64/NAT64/464XLAT** và nguyên tắc không giả định mọi địa chỉ AAAA là native IPv6 endpoint.
8. Viết timeline theo từng địa chỉ đích và nguồn, so đường đi/đường về, kết luận có căn cứ, thiết kế thay đổi và rollback an toàn.

Các hostname `api.example.com`, `www.example.com`, `v6.example.com` và dải `2001:db8::/32`, `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` là **dữ liệu minh họa**, không đại diện endpoint thật. Địa chỉ `fe80::/10` là link-local, `fc00::/7` là unique local (ULA), `::1` là loopback; không tự dùng chúng như địa chỉ dịch vụ Internet toàn cầu. Chỉ kiểm tra hệ thống được cấp quyền.

## 2. Bản ghi AAAA chứng minh gì — và không chứng minh gì?

### 2.1. So A với AAAA

| Bản ghi | Nội dung | Có thể khẳng định | Không thể khẳng định |
| --- | --- | --- | --- |
| `A` | Tên → địa chỉ IPv4 | Resolver cung cấp một hoặc nhiều IPv4 cho tên | IPv4 routing/port/backend chắc hoạt động |
| `AAAA` | Tên → địa chỉ IPv6 | Resolver cung cấp một hoặc nhiều IPv6 cho tên | Client có đường IPv6 usable, server nghe IPv6 hoặc TLS/HTTP đúng |
| `CNAME` | Alias tới tên canonical khác | Có alias trong đường phân giải | CNAME target có AAAA dùng được hoặc traffic thật qua endpoint đó |
| `HTTPS`/`SVCB` nếu được ứng dụng hỗ trợ | Thông tin dịch vụ như endpoint/protocol hints | Client có thể dùng gợi ý khám phá dịch vụ | Gợi ý/địa chỉ không phải bảo đảm routing; cần kiểm tra client thực chọn gì |

Ví dụ:

~~~text
api.example.com. 300 IN A     192.0.2.30
api.example.com. 300 IN AAAA  2001:db8:10::30
~~~

DNS không gửi ICMP Echo Request, TCP SYN, TLS ClientHello hay HTTP request tới hai địa chỉ đó. Bản ghi được publish thành công chỉ nói rằng **điều khiển DNS có thông tin**, không kiểm chứng dataplane.

### 2.2. Bốn điều kiện tách biệt

~~~mermaid
flowchart LR
    D["DNS: client nhận AAAA nào?"] --> S["Source: có địa chỉ IPv6 dùng được?"]
    S --> R["Routing: đi và về tới IPv6 đích?"]
    R --> T["Transport: TCP/UDP, firewall, ND/PMTU"]
    T --> A["TLS + HTTP/gRPC + ứng dụng"]
~~~

Một lỗi có thể được phát hiện ở bước trước mà không bao giờ đi tới bước sau:

- Có AAAA nhưng máy chỉ có `fe80::`, không có đường ra Internet IPv6: **source/routing**.
- Có global IPv6 và default route, nhưng router không chuyển tiếp tới đích: **route/ISP/transit**.
- Route đầy đủ nhưng security group chỉ mở IPv4: **policy**.
- TCP/443 IPv6 thành công nhưng certificate không khớp hostname: **TLS**.
- TLS thành công nhưng backend IPv6 virtual host trả 404: **HTTP routing**.

Khi báo sự cố, nói rõ “AAAA có mặt” khác “IPv6 end-to-end đã được kiểm chứng”.

## 3. Phân biệt DNS publish, DNS resolve và endpoint thực

### 3.1. Kiểm tra từng lớp DNS

~~~bash
# Query từ resolver mặc định mà dig đang dùng.
dig api.example.com A
dig api.example.com AAAA
dig api.example.com CNAME

# Lấy gọn bản ghi; chỉ dùng làm bước đầu, không thay full diagnostics.
dig +short api.example.com AAAA

# Kiểm tra TTL, flags, response code, authority/answer với full output.
dig api.example.com AAAA +noall +answer +comments
~~~

Đọc: `NOERROR` có thể đi với **answer rỗng** (NODATA), khác `NXDOMAIN` (tên không tồn tại). `SERVFAIL` có thể liên quan resolver, DNSSEC validation hay upstream failures; không tự quy routing IPv6. `dig +short` có thể không hiển thị TTL, response code và các chi tiết cần thiết, nên không đủ cho incident report.

### 3.2. Resolver khác nhau có thể trả địa chỉ khác nhau

Trong hệ có split-horizon DNS, geo routing/CDN, round robin DNS hoặc resolver policies:

~~~text
Client A / DNS nội bộ: api.example.com -> 2001:db8:10::30
Client B / DNS public: api.example.com -> 2001:db8:20::30
Client C / DNS cache cũ: api.example.com -> 2001:db8:10::20
~~~

Một lần `dig` trên laptop admin không chứng minh resolver của container, browser, mobile client hay ứng dụng đã thấy cùng AAAA. Phải ghi **client vantage, resolver server, thời điểm UTC, TTL và response**. Browser có thể dùng DNS-over-HTTPS (DoH) hoặc cache riêng; runtime có thể dùng `getaddrinfo()`/system resolver; ứng dụng còn có thể lưu địa chỉ lâu hơn TTL vì chính sách pool/cache.

### 3.3. Kiểm tra đường CNAME

Ví dụ:

~~~text
api.example.com CNAME edge.example.net
edge.example.net AAAA 2001:db8:10::30
~~~

Kiểm tra cả alias và canonical name nếu liên quan. Nếu CDN đổi backend behind VIP, AAAA chỉ trỏ tới **edge IPv6**; không suy origin backend tự hỗ trợ IPv6. Một edge có thể nhận IPv6 client-facing rồi gọi origin **chỉ IPv4** hoàn toàn hợp lệ.

### 3.4. Authoritative, recursive và cache không cùng vai trò

Cần phân biệt:

1. **Authoritative DNS** là nơi quản lý record của zone.
2. **Recursive resolver** truy vấn và cache theo chính sách TTL/validation.
3. **Stub resolver/application** nhận kết quả theo API và lựa chọn địa chỉ.
4. **Connection layer** thực hiện kết nối đến IP thực, có thể thông qua proxy.

Một authoritative AAAA đã được sửa nhưng client vẫn dùng IP cũ có thể là **cache/stale resolution**, không phải packet route tới IP mới. Ngược lại, resolver trả AAAA đúng mới nhưng client không có IPv6 route sẽ không kết nối được dù DNS hoàn hảo.

### 3.5. Negative answer và DNS64 có thể làm ngữ nghĩa thay đổi

Ở mạng có DNS64, resolver có thể tổng hợp AAAA từ bản ghi A cho ứng dụng IPv6-only, sử dụng prefix NAT64 của mạng. Vì vậy thấy AAAA tại resolver **không tự chứng minh authoritative zone đã publish AAAA native**. Cần xác định DNS64/NAT64 có được thiết kế trên mạng đó và kiểm tra resolver thực; không giả mạo việc tổng hợp từ một lần `dig` chưa đủ thông tin.

## 4. Địa chỉ IPv6 nguồn: có AAAA đích vẫn cần nguồn dùng được

### 4.1. Phân loại địa chỉ liên quan

| Loại | Ví dụ | Dùng để làm gì / giới hạn |
| --- | --- | --- |
| **Loopback** | `::1/128` | Chỉ trên cùng host, không route ra mạng |
| **Unspecified** | `::/128` | Không dùng như địa chỉ đích của dịch vụ thông thường |
| **Link-local** | `fe80::/10` | Phạm vi một link, cần scope/interface; thường dùng ND/RA |
| **Unique local (ULA)** | `fc00::/7` | Mạng nội bộ theo kiến trúc; không kỳ vọng route qua Internet công cộng |
| **Global unicast** | Thường trong `2000::/3`; ví dụ `2001:db8:10::2` | Có thể định tuyến theo cấu hình/advertisement; không bảo đảm Internet reachability |
| **Temporary/privacy address** | Global/ULA tạo cho outbound theo chính sách OS | Có thể được ưu tiên làm nguồn cho kết nối mới, thay đổi theo thời gian |
| **Deprecated/tentative** | Trạng thái trên địa chỉ đã cấu hình | Có thể không được chọn hoặc chưa được dùng, cần đọc state/lifetime |

Dải `2001:db8::/32` dùng cho tài liệu **không được định tuyến trên Internet thật**; các lệnh thử với IP này chỉ mang tính ví dụ cú pháp, không dùng nó để chứng minh nhà mạng lỗi.

### 4.2. Đọc địa chỉ trên Linux

~~~bash
# Thay eth0 bằng interface thực trên client/namespace.
ip -6 address show
ip -6 address show dev eth0

# Chỉ hiển thị địa chỉ global trên interface được chọn.
ip -6 -o addr show dev eth0 scope global
~~~

Kiểm tra **scope**, trạng thái `tentative`/`dadfailed`/`deprecated`, `valid_lft` và `preferred_lft` nếu có. Một interface chỉ có `fe80::` chưa đủ để ra IPv6 global Internet. Một interface có global IPv6 nhưng prefix sai, duplicate address hoặc route bị thiếu cũng không bảo đảm kết nối.

### 4.3. SLAAC, Router Advertisement và DHCPv6

Trong một LAN IPv6, router có thể gửi **Router Advertisement (RA)** cho default router và thông tin prefix/flags; client có thể dùng **SLAAC** để tự tạo địa chỉ theo Prefix Information Option. DHCPv6 có thể cung cấp address/config tùy mô hình, nhưng **DHCPv6 không phải cơ chế cấp default gateway phổ biến như DHCPv4**; default router thường đến qua RA.

Những lỗi thường gặp:

- Client nhận prefix và có AAAA đích, nhưng **không nhận RA có default router**.
- RA bị chặn bởi policy/switch RA Guard sai phạm vi hoặc router không phát RA.
- Prefix lifetime hết hoặc địa chỉ ở trạng thái deprecated/tentative.
- Nhiều router phát RA không nhất quán, một default router mất route upstream.
- Client trong container/VM dùng namespace và routing riêng, không giống host admin.
- Network dựa vào DHCPv6 mà không cung cấp default route thích hợp.

Không “sửa nhanh” bằng cách tắt RA Guard toàn VLAN: đó là biện pháp bảo vệ chống rogue RA; cần xác định cổng/router hợp lệ và policy cụ thể.

## 5. Routing IPv6 phải được kiểm tra cả chiều đi và về

### 5.1. Default route và route đích

~~~bash
ip -6 route show
ip -6 route show default

# Xem route kernel chọn, thay source/destination thực được xác minh.
ip -6 route get 2001:db8:10::30

# Khi cần ép source trong môi trường được phép.
ip -6 route get 2001:db8:10::30 from 2001:db8:100::4
~~~

`ip -6 route get` cho biết dự đoán của **routing lookup tại host/namespace đang chạy lệnh**, có thể thể hiện `via`, `dev`, `src`; nó không gửi packet để xác nhận router kế tiếp hay toàn bộ Internet có route. Một dòng `default via fe80::1 dev eth0` là bình thường: next hop router dùng link-local; cần interface để xác định scope.

Một default route có mặt nhưng next-hop ND thất bại vẫn gây lỗi. Một route `unreachable`/`prohibit` hoặc rule `from`/`fwmark`/VRF khác có thể đổi kết quả cho ứng dụng.

### 5.2. Policy routing, VRF và source selection

~~~bash
ip -6 rule show
ip -6 route show table all
~~~

Routing thực có thể phụ thuộc source prefix, network namespace, VRF, mark, tunnel hoặc container policy. Một `ip -6 route get` từ shell host không thay thế kết quả từ pod thực. Cần thu **source IPv6 mà socket đang sử dụng**, không tự chọn một địa chỉ interface bất kỳ.

IPv6 source-address selection (theo các quy tắc được triển khai của hệ điều hành, thường chịu ảnh hưởng từ RFC 6724 và policy table) có thể chọn địa chỉ temporary/global/ULA khác dự kiến. Hai nguồn IPv6 trên cùng host có thể được lọc và định tuyến khác nhau; đừng suy mọi địa chỉ trên interface đều có đường về như nhau.

### 5.3. Route về là một phần của kết nối

~~~text
Client IPv6 2001:db8:100::4
        SYN -------> routers / firewalls -------> Server 2001:db8:10::30
        <------ SYN-ACK qua đường về (?) <-------
~~~

Nếu server nhận SYN nhưng client không thấy SYN-ACK, kiểm tra **server egress route, prefix advertisement, filtering, asymmetric routing và return path**. Một firewall stateful ở một chiều có thể drop traffic vì không thấy trạng thái gốc. Không tự mở toàn bộ firewall IPv6 chỉ vì client timeout.

### 5.4. IPv6 không có NAT mặc định như nhiều mạng IPv4

Nhiều kiến trúc IPv6 cấp global address cho endpoints nên không phụ thuộc NAT44 để truy cập outbound; điều đó **không có nghĩa IPv6 không có firewall**. Một số mạng dùng NPTv6, NAT66 hoặc NAT64 theo thiết kế, với semantics khác nhau. Không áp giả định “IPv4 đi qua NAT thì IPv6 chắc cũng đi cùng đường/egress IP”. Phải vẽ từng đường thực.

## 6. Neighbor Discovery và ICMPv6: mắt xích không được bỏ qua

### 6.1. ND thay ARP cho IPv6

Neighbor Discovery sử dụng ICMPv6 để tìm L2 address của neighbor/router, phát hiện reachable state, Router Solicitation/Advertisement và Duplicate Address Detection. Các message liên quan gồm:

- **Router Solicitation (RS)** và **Router Advertisement (RA)**;
- **Neighbor Solicitation (NS)** và **Neighbor Advertisement (NA)**;
- **Duplicate Address Detection (DAD)** với NS;
- ICMPv6 errors cần thiết cho network operation, như Packet Too Big.

Một interface có global IPv6 nhưng không resolve được MAC của default router sẽ không chuyển traffic ra link, dù `ip -6 route show default` vẫn hiện next-hop.

### 6.2. Quan sát neighbor cache

~~~bash
ip -6 neigh show
ip -6 neigh show dev eth0
~~~

Các trạng thái như `REACHABLE`, `STALE`, `DELAY`, `PROBE`, `INCOMPLETE`, `FAILED` có ý nghĩa khác nhau. **STALE không mặc định là lỗi**: neighbor có thể được xác minh khi dùng lại. `INCOMPLETE`/`FAILED` với next-hop đúng trong thời gian xảy ra lỗi gợi ý ND/L2/policy cần điều tra.

Trong switch/overlay/cloud, L2/ND có thể được xử lý bằng cơ chế proxy hoặc control plane; một capture không thấy NS/NA trên host không nhất thiết chứng minh không có ND ở dataplane.

### 6.3. ICMPv6 không chỉ để ping

Một firewall chặn mọi ICMPv6 có thể phá RA/ND hoặc Path MTU Discovery. Ví dụ ICMPv6 Packet Too Big (type 2) quan trọng khi packet vượt MTU trên đường. Kết quả có thể là **ping nhỏ hoạt động, TLS/HTTP response lớn bị treo**.

Không đáp lại bằng “allow all ICMPv6 từ mọi nơi”. Phải kiểm tra các loại thông điệp thiết yếu, nguồn/đích/zone phù hợp, thiết kế an toàn, rồi thử trong phạm vi cho phép. Tương tự, **ping thất bại không tự chứng minh TCP/443 thất bại** vì ICMP Echo có thể bị lọc riêng.

## 7. Đối chiếu IPv4 và IPv6 bằng phép thử độc lập

### 7.1. Tách hai họ địa chỉ bằng cURL

~~~bash
# IPv4-only cho phép phân biệt đường A.
curl -4 --retry 0 --connect-timeout 3 --max-time 15 \
  -sS -o /dev/null \
  -w 'family=IPv4 code=%{http_code} ip=%{remote_ip} tcp=%{time_connect}s tls=%{time_appconnect}s total=%{time_total}s\n' \
  https://api.example.com/health

# IPv6-only buộc thử AAAA/đường IPv6, không fallback sang IPv4.
curl -6 --retry 0 --connect-timeout 3 --max-time 15 \
  -sS -o /dev/null \
  -w 'family=IPv6 code=%{http_code} ip=%{remote_ip} tcp=%{time_connect}s tls=%{time_appconnect}s total=%{time_total}s\n' \
  https://api.example.com/health
~~~

Lưu ý:

1. Cả hai phép thử phải dùng **cùng URL/method/path/headers** và trong khoảng thời gian gần nhau.
2. Xem `curl_exit`/stderr cùng `http_code`; `000` thường nghĩa chưa có HTTP status, nhưng không xác định nguyên nhân một mình.
3. `remote_ip` là remote peer cURL kết nối, có thể là **proxy/CDN/VIP**, không phải origin backend.
4. Khi cURL dùng forward proxy, `-4`/`-6` có thể ảnh hưởng giao tiếp với **proxy** chứ không nhất thiết việc proxy phân giải/kết nối origin. Xem log và cURL verbose, không kết luận sai.
5. `time_connect` và `time_appconnect` là các mốc tích lũy từ đầu transfer theo semantics cURL, không cộng như các độ dài thời gian độc lập.
6. Không thêm `-k` để “cho TLS thành công”: nó che lỗi certificate verification vốn có thể khác giữa IPv4 và IPv6.

**Kết quả mẫu:** `curl -4` trả 200 trong 120 ms nhưng `curl -6` lỗi “Network is unreachable” ngay. Đây là bằng chứng vấn đề ở route/source IPv6 trên client/vantage, **không chứng minh server HTTP lỗi**. Nếu `curl -6` nhận HTTP 503, TCP/TLS đã đi tới một responder; cần kiểm tra L7/edge/backend IPv6, không gọi đó là “mạng IPv6 hoàn toàn không route được”.

### 7.2. Kiểm tra địa chỉ AAAA cụ thể, giữ hostname TLS

Nếu tên trả nhiều AAAA, cần thử từng địa chỉ **giữ Host/SNI/certificate hostname**:

~~~bash
# Ví dụ địa chỉ tài liệu, không định tuyến Internet thật.
curl --resolve 'api.example.com:443:[2001:db8:10::30]' \
  -6 --retry 0 --connect-timeout 3 --max-time 15 \
  -sS -D - -o /dev/null \
  -w 'ip=%{remote_ip} code=%{http_code} total=%{time_total}s\n' \
  https://api.example.com/health
~~~

Cú pháp literal IPv6 trong mapping `--resolve` dùng dấu ngoặc vuông để tránh nhầm dấu `:` của IPv6 với dấu phân cách hostname/port. URL vẫn là hostname, nên kết nối trực tiếp giữ **SNI và certificate hostname verification**. Xác minh hành vi theo cURL build/forward proxy thực tế. Không dùng `https://[IPv6]/` rồi bỏ qua sự khác biệt SNI/Host nếu dịch vụ dựa virtual hosting.

### 7.3. Đo từ client đang lỗi, không chỉ từ máy quản trị

Một bastion dual-stack khỏe có thể truy cập địa chỉ AAAA dù laptop người dùng ở mạng IPv4-only. Một pod có network namespace riêng có thể thiếu IPv6 route trong khi host có. Mỗi phép thử phải ghi:

~~~text
time_utc, client/vantage, interface/namespace,
resolver/AAAA result, chosen dst IPv6, chosen src IPv6,
route/next-hop, DNS/TCP/TLS/HTTP outcome, proxy path
~~~

Nói “curl -6 pass từ server A” **không chứng minh** người dùng B có route IPv6 tương đương.

## 8. Ping, tracepath và traceroute: hữu ích nhưng có giới hạn

~~~bash
# Chạy từ nguồn có quyền, với đích kiểm soát được.
ping -6 -c 4 2001:db8:10::30

# Nếu công cụ được cài, đọc dấu hiệu MTU và hop path.
tracepath -6 2001:db8:10::30
traceroute -6 2001:db8:10::30
~~~

Các lệnh có thể thất bại với địa chỉ `2001:db8::/32` ví dụ vì dải tài liệu không route ra Internet. Trong lab hãy thay địa chỉ thật.

Diễn giải đúng:

- Ping thành công → ICMP Echo đi/về qua một path, **không bảo đảm TCP/443 hay TLS**.
- Ping không có reply → có thể do policy chặn Echo, rate limit, đích không trả hoặc route lỗi; **không mặc định IPv6 down**.
- Traceroute hiển thị một số hops rồi `* * *` → nhiều routers không gửi hoặc rate-limit Time Exceeded; không nhất thiết packet data-plane bị drop ở hop đầu tiên không trả lời.
- Tracepath có thể gợi ý PMTU, nhưng không thay TCP/QUIC diagnosis ở tình huống payload lớn.
- Source/destination IPv6 và interface cần được cố định nếu có nhiều địa chỉ.

Lưu ý **khác giao thức:** một traceroute mặc định có thể dùng UDP, ICMP hay TCP tùy công cụ/options, không nhất thiết trùng đường/policy của HTTPS TCP/443. Nên báo phương thức traceroute cùng kết quả.



## 9. Công cụ Windows và sự khác nhau giữa resolver các ứng dụng

### 9.1. Kiểm tra IPv6 trên Windows

~~~powershell
# Chỉ đọc DNS answers và DNS server của máy.
Resolve-DnsName -Name api.example.com -Type AAAA
Resolve-DnsName -Name api.example.com -Type A
Get-DnsClientServerAddress

# Đọc interface, địa chỉ IPv6 và route.
Get-NetIPAddress -AddressFamily IPv6
Get-NetIPInterface -AddressFamily IPv6
Get-NetRoute -AddressFamily IPv6 |
  Sort-Object RouteMetric, InterfaceMetric
Get-NetNeighbor -AddressFamily IPv6

# Kiểm tra TCP tới một địa chỉ IPv6; chưa phải TLS/HTTP.
Test-NetConnection -ComputerName "2001:db8:10::30" -Port 443 -InformationLevel Detailed

# ICMPv6 và route table; thất bại ping không chắc là TCP failure.
ping -6 -n 4 2001:db8:10::30
route print -6
~~~

`Test-NetConnection` tới IP literal giúp đánh giá TCP connect từ đúng máy Windows, nhưng không tự gửi TLS với SNI hostname phù hợp, không xác minh certificate và không gọi HTTP. Nếu route có nhiều NIC, VPN hoặc virtual switch, cần ghi đúng interface và source IPv6; kết quả từ PowerShell admin không nhất thiết bằng kết quả của một ứng dụng dùng proxy riêng.

### 9.2. Browser, container và runtime có thể dùng DNS khác lệnh dig

- `dig` hỏi recursive resolver mà công cụ được cấu hình, không bắt buộc cùng cách ứng dụng gọi system DNS API.
- `getent ahosts` trên hệ dùng NSS hoặc `resolvectl query` trong máy dùng systemd-resolved có thể phản ánh resolver/policy khác; chúng không thay truy vấn raw AAAA.
- Browser có thể dùng DoH, cache và address-family selection riêng.
- Pod/container có `/etc/resolv.conf` và network namespace riêng, chỉ nhận IPv4 route dù node có IPv6.
- Forward proxy có thể resolve origin thay client; `curl -6` lúc này có thể chỉ ép kết nối **tới proxy** dùng IPv6, không đảm bảo proxy dùng IPv6 tới origin.
- SDK/gRPC có connection pooling và resolver cache; không phải mỗi RPC đều truy vấn AAAA.

~~~bash
# Tùy Linux và dịch vụ resolver có sẵn.
getent ahosts api.example.com
resolvectl query api.example.com
~~~

Khi kết quả khác nhau, ghi **resolver nào được hỏi, thời điểm, hostname/CNAME, policy và IP của socket cuối cùng**; đừng quy ngay một công cụ “sai DNS” nếu chúng phản ánh hai nguồn dữ liệu khác nhau.

## 10. Happy Eyeballs: browser thành công không chứng minh IPv6 tốt

### 10.1. Fallback trong dual-stack

Nhiều client dual-stack dùng biến thể của **Happy Eyeballs**: nhận các địa chỉ IPv6/IPv4, lựa chọn hoặc khởi chạy các kết nối cạnh tranh theo lịch/phần mềm, rồi dùng kết nối đáp ứng thành công. Nếu IPv6 gặp timeout, IPv4 có thể hoạt động và người dùng vẫn nhận HTTP 200.

~~~mermaid
sequenceDiagram
    participant C as Client dual-stack
    participant D as DNS
    participant V6 as Edge IPv6
    participant V4 as Edge IPv4
    C->>D: Query A và AAAA
    D-->>C: A + AAAA
    C->>V6: IPv6 TCP SYN
    Note over C,V6: V6 route/filter mất phản hồi
    C->>V4: IPv4 connect theo logic fallback
    V4-->>C: TCP connected
    C->>V4: TLS + HTTP GET
    V4-->>C: HTTP 200
    Note over C: HTTP thành công qua IPv4, IPv6 vẫn hỏng
~~~

Đây là **sơ đồ minh họa**, không cam kết “luôn thử IPv6 trước” hay có một delay cố định cho mọi OS/browser/runtime. Một số ứng dụng không hỗ trợ fallback, một số mở nhiều attempts, một số ghi nhớ family trước đó. HTTP/3 còn có UDP/QUIC selection logic riêng.

### 10.2. Ma trận đối chứng

| Browser/app | `curl -4` | `curl -6` | Hướng nghi vấn |
| --- | --- | --- | --- |
| Truy cập tốt | 200 | Timeout | IPv6 hỏng và IPv4 fallback có thể che lỗi |
| Truy cập tốt | Timeout | 200 | IPv6 tốt ở phép thử, IPv4 có vấn đề |
| Truy cập tốt | 200 | 200 | Hai họ đều phục vụ thử nghiệm hiện tại |
| Browser lỗi | 200 | 200 | Browser DoH/proxy/cookie/HTTP3/auth có thể khác |
| Thất bại ngay | Không thử | Network unreachable | Host không có IPv6 route/source usable |
| HTTP 503 qua v6 | 200 | 503 | L7/edge/backend của IPv6 cần kiểm tra; đã nhận HTTP response |

**Lưu ý:** khi cURL dùng proxy hoặc hai phép thử khác payload/headers, ma trận không còn đối chứng tương đương. Bắt buộc xác minh remote family của kết nối và app behavior thực.

### 10.3. Fallback không phải sửa lỗi

Người dùng IPv6-only, ứng dụng chọn IPv6 literal, service không có A hoặc SDK không hỗ trợ fallback có thể thất bại hoàn toàn. Ngay cả khi IPv4 cuối cùng thành công, IPv6 path hỏng làm tăng connect latency hoặc vượt deadline ngắn. Vì vậy dashboard chỉ thống kê **final HTTP 200** dễ bỏ sót IPv6 connect attempts bị lỗi.

### 10.4. Connection reuse khiến DNS thay đổi nhưng request không đổi IP

HTTP/2/gRPC connection pooling có thể giữ socket IPv4 từ trước khi publish AAAA, nên một số request không tạo kết nối mới. Khi kiểm tra AAAA mới, phải dùng **test session/connection mới được kiểm soát**, không flush mọi DNS cache hoặc đóng hàng loạt production connections để ép thử.

## 11. DNS64/NAT64 và 464XLAT: AAAA không nhất thiết là native IPv6

### 11.1. Vì sao có AAAA được tổng hợp

Trong mạng IPv6-only, DNS64 có thể tổng hợp AAAA dựa trên A của server IPv4-only để client kết nối tới một địa chỉ thuộc NAT64 prefix. NAT64 gateway dịch lưu lượng IPv6 thành IPv4 tới origin. 464XLAT (CLAT và PLAT) có thể giúp các ứng dụng sử dụng IPv4 hoạt động trên một số hạ tầng chỉ cung cấp IPv6.

~~~mermaid
flowchart LR
    C["IPv6-only device"] -->|"AAAA synthetic từ DNS64"| R["DNS64 resolver"]
    C -->|"IPv6 packet vào NAT64 prefix"| N["NAT64 gateway"]
    N -->|"IPv4 connection"| S["IPv4-only server"]
~~~

DNS64 trả AAAA **không có nghĩa authoritative server publish native AAAA**, không có nghĩa origin có IPv6 listener và cũng chưa chứng minh NAT64 path hoạt động.

### 11.2. Cách nhận biết bằng chứng

1. Đọc resolver thật của client, kiểm tra AAAA/A và CNAME trên cùng hostname.
2. Đối chiếu với authoritative record nếu được phép truy vấn và có bằng chứng về zone.
3. Xác định mạng có DNS64/NAT64 được cấu hình không; NAT64 prefix do mạng cung cấp, không giả sử một prefix cố định.
4. Xem NAT64 mapping/flow logs (IPv6 client tuple và IPv4 translated tuple) khi có quyền.
5. Thử end-to-end TCP/TLS/HTTP thay vì chỉ nhìn synthesized address.

DNS64 và DNSSEC validation có những tương tác cần xử lý theo cấu hình; không mặc định synthesis luôn được mọi validating client chấp nhận. IPv4 literal trong ứng dụng có thể cần 464XLAT hoặc giải pháp thích hợp khác.

### 11.3. Các kết luận dễ sai

- “Client có AAAA nên origin hỗ trợ IPv6” — có thể là DNS64 hoặc CDN IPv6 frontend.
- “Authoritative không có AAAA nên client IPv6-only chắc không truy cập được” — DNS64/NAT64 có thể tạo đường đi.
- “Địa chỉ trông có embedded IPv4 nên chắc DNS64” — phải kiểm chứng prefix/cấu hình, không suy từ hình thức.
- “NAT64 có mặt thì mọi ứng dụng IPv4 literal chạy được” — phụ thuộc 464XLAT và cách ứng dụng dùng network APIs.

## 12. IPv6 firewall và ICMPv6: route được chưa có nghĩa được phép

### 12.1. Một allow IPv4 không cấp quyền IPv6

Nếu edge có A `192.0.2.30` và AAAA `2001:db8:10::30`, cloud firewall có thể cho TCP/443 qua IPv4 nhưng không có allow IPv6:

~~~text
IPv4: 192.0.2.30:443 -> ALLOW -> HTTP 200
IPv6: 2001:db8:10::30:443 -> DROP -> timeout
~~~

Phải review ingress/egress IPv6 **riêng** theo source/destination/protocol/port/zone của dịch vụ; không tắt firewall hay mở tất cả ports cho `::/0` chỉ để thử. Với public HTTPS, source có thể hợp pháp là một tập lớn theo policy, nhưng vẫn phải giới hạn đúng service port và đánh giá security.

### 12.2. Đường về và stateful inspection

SYN có thể tới server nhưng SYN-ACK về theo đường khác, bị stateful firewall xem là out-of-state. Hoặc một NACL stateless chặn response cổng nguồn client. Packet capture hai chiều và flow logs phải ghép 5-tuple sau NAT/translation, không chỉ đọc một allow rule và tuyên bố đường mạng tốt.

### 12.3. ICMPv6 không phải tùy chọn trang trí

RA/NS/NA hỗ trợ local link và ICMPv6 Packet Too Big hỗ trợ Path MTU Discovery. Chặn toàn bộ ICMPv6 có thể khiến next-hop ND fail hoặc làm truyền dữ liệu lớn treo dù ping nhỏ/TCP SYN thành công. Cần xem chính sách cho **types/codes cần thiết** với phạm vi hợp lý, không mở rộng vô điều kiện.

### 12.4. Cloud, CNI, Kubernetes

Khi service chạy trong cluster, NetworkPolicy selectors, pod IP families, node routing, CNI dataplane và cloud security group có thể có semantics khác nhau cho IPv4 và IPv6. Một service có ClusterIP IPv6 chưa chứng minh pod đang có IPv6 egress route hoặc cả hai chặng ingress/egress được phép. Kiểm tra **đúng namespace/pod và enforcement point**.

## 13. TLS, HTTP và gRPC sau khi xác minh IPv6 transport

### 13.1. Listener v4 và v6 có thể khác

Một process có thể chỉ bind IPv4 `0.0.0.0:443` hoặc IPv6 `[::]:443`. Option `IPV6_V6ONLY` và hành vi hệ điều hành quyết định IPv4-mapped addresses; không suy từ `[::]` rằng mọi OS đều tự phục vụ IPv4.

~~~bash
# Chạy ở host backend được phép.
ss -lntp -4
ss -lntp -6
ss -tnp -6 state established
~~~

AAAA trỏ đúng global IPv6 mà server không nghe trên IPv6/443 có thể gây TCP RST nếu packet tới host và port đóng, hoặc timeout nếu firewall drop. Cần PCAP/log để phân biệt.

### 13.2. IPv6 edge có thể dùng certificate hoặc virtual host khác IPv4

Một AAAA đưa tới edge mới chưa cấu hình SNI `api.example.com` có thể bắt tay TLS nhưng trả certificate mặc định. Đây là lỗi TLS identity chứ không phải “DNS AAAA không có thật”.

~~~bash
# Chỉ minh họa với địa chỉ tài liệu.
openssl s_client \
  -connect '[2001:db8:10::30]:443' \
  -servername api.example.com \
  -verify_hostname api.example.com \
  -verify_return_error \
  -alpn h2,http/1.1 </dev/null
~~~

Cú pháp `-connect` với IPv6 literal có thể tùy OpenSSL build/phiên bản. `openssl s_client` kiểm tra TLS, **không gửi HTTP request tự động**; ALPN `h2` được negotiate cũng chưa chứng minh HTTP/2 hoặc gRPC method thành công.

### 13.3. CDN dual-stack nhưng origin IPv4-only là hợp lệ

~~~mermaid
flowchart LR
    C["Client IPv6"] -->|"IPv6/TLS frontend"| E["CDN / LB dual-stack"]
    E -->|"IPv4/TLS hoặc HTTP upstream"| O["Origin IPv4-only"]
~~~

Bản ghi AAAA trỏ tới **edge**, không nhất thiết origin. Khi IPv6 edge trả HTTP 502/504 còn IPv4 edge 200, cần xem edge route/target group/upstream pool/health chứ không mặc định IPv6 Internet routing hỏng.

### 13.4. HTTP/gRPC lỗi không còn là lỗi “không route được”

Nếu client `curl -6` nhận HTTP 404/503, nó đã nhận response từ một HTTP responder. Cần đọc Host/:authority, path, method, content, proxy request ID và upstream selected backend. Với gRPC, HTTP/2 `:status 200` chưa chứng minh RPC thành công; kiểm tra `grpc-status` trong trailers. HTTP/3/QUIC dùng UDP/443 và có thể fallback HTTP/2/TCP, cần ghi protocol thực của transfer.



## 14. Packet capture và log: xác định packet IPv6 dừng ở đâu

### 14.1. Capture theo đúng interface, thời điểm và 5-tuple

~~~bash
# Ở client hoặc server/edge có quyền, thay IP và interface thực.
sudo tcpdump -ni eth0 -tttt \
  'ip6 and host 2001:db8:10::30 and tcp port 443'

# Quan sát ICMPv6 (RS/RA/NS/NA/Packet Too Big) trên đúng link.
sudo tcpdump -ni eth0 -tttt 'icmp6'
~~~

Khi HTTPS được mã hóa, PCAP không có key material thường thấy TCP/TLS metadata nhưng **không thấy plaintext HTTP Host/path/body hoặc gRPC method**. Khi capture trên tunnel interface, vị trí đo quyết định bạn thấy IPv6 inner packet hay packet encapsulated. Chỉ thu traffic được phép và bảo vệ dữ liệu/certificate/key material; không giải mã đại trà.

### 14.2. Bảng chứng cứ hai điểm đo

| Client capture | Edge/server capture | Giả thuyết tiếp theo |
| --- | --- | --- |
| Không có SYN v6 trong thời gian test | Không thấy SYN | App chưa thử v6, route/source thiếu, local firewall hoặc sai capture |
| SYN IPv6 rời client | Không thấy SYN | Đường đi: route/ISP/ACL/v6 firewall/translation |
| Server thấy SYN nhưng không SYN-ACK | Có SYN inbound | Listener, host firewall, backlog hoặc server route |
| Server gửi SYN-ACK nhưng client không nhận | Có SYN và SYN-ACK outbound | Đường về, NAT state, asymmetric routing/filter |
| SYN/SYN-ACK/ACK thành công | TCP established | Chuyển sang TLS/HTTP/gRPC |
| TLS thành công, nhận HTTP 503 | Có HTTP responder/log | Edge route, backend, L7 health/dependency |

**Cảnh báo:** “không thấy packet” ở một capture có thể do sai interface, namespace, filter, packet sampling, offload hoặc không trùng mốc UTC. Dùng logs và capture của **cùng attempt**, không lấy gói của request khác để gắn vào kết luận.

### 14.3. Đọc ICMPv6, ND và PMTU đúng ngữ cảnh

Những chỉ báo hữu ích:

- NS/NA không hoàn tất ở next-hop và `ip -6 neigh` trạng thái FAILED khi kết nối → kiểm tra L2/ND/RA Guard.
- ICMPv6 Packet Too Big bị chặn hoặc không tới source, retransmits tăng khi payload lớn → kiểm tra PMTUD, MTU/MSS và route tunnel.
- RA từ router thay đổi/gateway hết lifetime, default route rút rồi được thêm lại → lỗi gián đoạn tùy thời điểm.
- ICMPv6 Destination Unreachable với code cụ thể → ghi rõ loại/code, không gom mọi ICMPv6 thành “ping fail”.

Không chỉnh MTU/disable IPv6 trên diện rộng chỉ vì một log packet bị retransmit; phải đối chứng cùng flow, kích thước và đường đi.

### 14.4. Những trường log nên có

| Nguồn | Trường cần lưu | Công dụng |
| --- | --- | --- |
| Client | UTC, URL, remote IP/family, source IP, proxy, exit/error, thời gian | Xác định có thử IPv6 thật không |
| DNS/resolver | Query A/AAAA, resolver, TTL, CNAME, DNS64/policy, RCODE | Tìm record thực client thấy |
| Host/router | IPv6 addr, route get, RA/ND, next-hop, namespace | Chứng minh source và route |
| Firewall/flow | Source/destination v6, port, protocol, direction, verdict/rule ID | Tìm điểm filter |
| Edge/LB | Frontend IPv6 VIP, SNI, ALPN, route, backend target, upstream status | Tách edge và origin |
| App/gRPC | Request ID, method/path, TLS/HTTP/gRPC status, dependency errors | Xác định lỗi L7 |
| Metrics | Connect attempts v6/v4, latency, fallback, p95, error rate | Nhìn lỗi bị dual-stack che |

Đặt **cùng UTC/request ID hoặc 5-tuple** để ghép. IPv6 privacy addresses có thể thay đổi, do đó cần tránh log thông tin nhận dạng không cần thiết và bảo vệ dữ liệu theo chính sách.

## 15. Quy trình khoanh vùng tám bước

### Bước 1 — Cố định triệu chứng

Ghi lỗi nguyên văn, client/OS/ứng dụng, HTTP/gRPC version, hostname/URL, source network/VPN/proxy, UTC, tỷ lệ lỗi và có xảy ra sau khi publish AAAA, thay BGP/RA/firewall/CDN hay không. Phân biệt lỗi chỉ một ISP/region với lỗi toàn hệ thống.

### Bước 2 — Kiểm tra DNS thật ở client lỗi

Ghi A, AAAA, CNAME, response code, TTL, resolver thực và cache/DoH/DNS64 nếu có. Một `dig` từ bastion không đại diện resolver của người dùng; so cả authoritative và recursive khi cần.

### Bước 3 — Xác minh IPv6 source và route

Đọc địa chỉ trên đúng interface/namespace, `ip -6 route get` tới **một AAAA cụ thể**, default router từ RA, source được chọn, ND neighbor entry và policy routing/VRF. Nếu báo “Network unreachable”, chưa cần kiểm tra HTTP server ngay.

### Bước 4 — So IPv4 và IPv6 độc lập

Dùng `curl -4`/`curl -6` cùng URL, ghi exit, remote IP, connect time, TLS và HTTP status. Nếu có nhiều AAAA, thử mỗi địa chỉ với `--resolve` giữ Host/SNI. Loại trừ forward proxy làm đổi ý nghĩa phép thử.

### Bước 5 — Kiểm tra đường đi/đường về

Dùng capture tại client/edge/server, firewall flow logs, IPv6 route, ND/RA và ICMPv6 PMTU. Ghép SYN/SYN-ACK trên đúng 5-tuple và mốc thời gian. Không xem ICMP Echo fail là kết luận cuối.

### Bước 6 — Kiểm tra TCP/TLS/L7

Khi TCP pass, kiểm tra listener IPv6, TLS SNI/SAN/trust/ALPN, HTTP Host/path/status và gRPC trailers. Nếu AAAA trỏ đến CDN, xác minh frontend IPv6 và upstream backend có thể khác giao thức/IP family.

### Bước 7 — Xác định fallback

Browser 200 có phải nhờ IPv4 fallback không? Ghi địa chỉ/protocol của connection thật và attempts v6 bị thất bại. Client IPv6-only hoặc SDK deadline ngắn có thể không hưởng fallback.

### Bước 8 — Thay đổi hẹp và nghiệm thu

Sửa đúng lớp đã chứng minh: DNS AAAA nhầm IP, RA/default route, ND/ICMPv6, BGP/return path, firewall v6, listener, TLS/CDN route hoặc DNS64/NAT64. Chỉ đổi một yếu tố nếu khả thi, có canary/rollback; đo lại cả IPv4 và IPv6 dưới tải tương đương.

## 16. Ma trận chẩn đoán theo triệu chứng

| Kết quả trên cùng nguồn | Hướng giải thích | Bằng chứng bổ sung |
| --- | --- | --- |
| AAAA có, `curl -6` “Network unreachable” | Thiếu source/route v6 usable ở client | `ip -6 addr/route get`, RA, namespace |
| Default route có nhưng neighbor next-hop FAILED | ND/L2/RA Guard/router | NS/NA, interface/neighbor logs |
| `curl -4` 200, `curl -6` timeout | Route/filter/listener/return path IPv6 | PCAP hai phía, per-AAAA, firewall v6 |
| TCP IPv6 nhận RST | Có thể route tới host nhưng port/service từ chối | Listener/host REJECT và RST source |
| TCP v6 pass, TLS hostname mismatch | Edge/certificate/SNI v6 khác IPv4 | OpenSSL, cert/SAN/trust |
| TLS v6 pass, HTTP 404 | IPv6 virtual host/route sai | Host/:authority, edge config |
| TLS v6 pass, HTTP 502/504 | Edge upstream/backend/L7 timeout | Request ID, target logs |
| Browser 200, cURL v6 timeout | IPv4 fallback che lỗi IPv6 | Browser network details, -4/-6 |
| Chỉ lỗi transfer lớn | PMTU/ICMPv6, HTTP limits hoặc TLS/flow | Packet Too Big, retransmits, proxy logs |
| Chỉ một AAAA lỗi | Endpoint/zone/ISP/path cục bộ | Per-IP --resolve, edge health |
| DNS64 tạo AAAA mà authoritative không có | Synthesized AAAA/NAT64 | DNS64 resolver và NAT64 flows |
| IPv6-only client không tới IPv4-only origin | DNS64/NAT64/464XLAT/app literal | Network architecture và flow logs |
| gRPC v6 fail, GET /health v6 200 | ALPN/h2/gRPC route/method khác | grpc-status, trailers, backend logs |

## 17. Các ngộ nhận cần bác bỏ

| Kết luận vội | Vì sao không đủ | Cách kiểm chứng |
| --- | --- | --- |
| “dig AAAA trả IP, IPv6 chắc đã chạy.” | DNS không kiểm tra packet route/source. | Source, route, TCP/TLS/HTTP |
| “Ping -6 fail nghĩa TCP/443 không qua.” | Echo có thể bị lọc riêng. | cURL -6/TCP capture/flow logs |
| “Browser mở trang được nên IPv6 khỏe.” | Happy Eyeballs có thể dùng IPv4. | Connection family thật |
| “Có global IPv6 nghĩa có Internet v6.” | Thiếu default/return route/ND/firewall. | Route get, next-hop, pcap |
| “Default route là đủ.” | Next-hop ND hoặc upstream transit có thể lỗi. | Neighbor state và trace hai chiều |
| “AAAA từ resolver là native record.” | DNS64 có thể tổng hợp từ A. | Authoritative/recursive/NAT64 architecture |
| “Edge AAAA nghĩa origin hỗ trợ IPv6.” | CDN/LB có thể nói IPv4 tới origin. | Upstream logs và network design |
| “IPv4 firewall allow cũng mở IPv6.” | Hai họ địa chỉ thường có rules riêng. | Effective IPv6 policy và drops |
| “Không thấy SYN ở backend nghĩa client không thử.” | Có thể rơi giữa hai điểm đo hoặc capture sai. | Capture tại client, edge, server |
| “IPv6 traceroute có dấu * nghĩa link tại hop đó hỏng.” | Routers có thể không trả TTL Exceeded. | TCP/TLS tests và nhiều điểm đo |
| “TCP connect pass nghĩa HTTPS tốt.” | TLS SNI/cert, HTTP/gRPC có thể lỗi. | TLS và application response |
| “Một địa chỉ AAAA lỗi thì xóa hết AAAA.” | Có thể chỉ một edge hoặc policy cục bộ. | Per-IP tests, change scope |
| “Đổi MTU là sửa mọi lỗi IPv6 lớn.” | Có thể proxy limit/PMTU/HTTP framing khác. | ICMPv6/size-based evidence |
| “curl -6 qua proxy chứng minh origin IPv6.” | Có thể chỉ nối IPv6 tới proxy. | Proxy origin connect family |
| “AAAA TTL hết sẽ đổi mọi connection ngay.” | App có pooling/cache và socket cũ. | New connection IDs, resolver logs |
| “IPv6-only cứ có NAT64 là mọi app chạy.” | IPv4 literals/SDK có thể cần 464XLAT. | App APIs, DNS64/CLAT evidence |

## 18. Thay đổi có kiểm soát khi AAAA đã publish sai

### 18.1. Đừng xóa record toàn cục khi chưa phân nhóm

Nếu một AAAA mới trỏ sai VIP hoặc một ISP không có route, có thể cần mitigation nhanh; nhưng xóa AAAA toàn domain ảnh hưởng mọi user IPv6-only và các clients có cache cũ, đồng thời che nguyên nhân thực. Trước khi sửa:

1. Xác định lỗi thuộc **IP/edge/region/source prefix** nào và có bao nhiêu AAAA.
2. Kiểm tra IPv4 A, HTTP/3, TLS và origin traffic còn phục vụ không.
3. Đánh giá clients IPv6-only sẽ xử lý thế nào nếu AAAA bị rút.
4. Xem TTL/cache/DoH và hiệu lực routing advertisement; DNS change không lập tức xóa connection cũ.
5. Có owner, canary/rollback và kế hoạch kiểm tra negative/regression controls.

### 18.2. Các loại thay đổi và bằng chứng kỳ vọng

| Thay đổi hẹp | Đã chứng minh trước đó | Test sau sửa |
| --- | --- | --- |
| Sửa AAAA tới đúng VIP | Record trỏ nhầm địa chỉ/edge | Đúng DNS answer và TCP/TLS/HTTP per IP |
| Khôi phục RA/default router | Source thiếu route hoặc default gateway | Route get/ND và TCP v6 |
| Sửa IPv6 ACL cụ thể | Flow log deny đúng 5-tuple/rule | Allow đúng flow, các flows khác vẫn deny |
| Sửa route/BGP/return path | SYN một chiều hoặc router mất prefix | Packet hai chiều, TCP/TLS |
| Sửa PMTU/ICMPv6 policy | Có bằng chứng Packet Too Big bị chặn | Transfer lớn thành công, no regression |
| Mở listener IPv6 đúng port | Host nhận SYN nhưng không có listener | TCP v6 và L7 health đúng |
| Sửa certificate/vhost trên edge v6 | TCP pass, TLS/HTTP sai chỉ edge v6 | SNI/SAN/ALPN/HTTP v6 đúng |
| Sửa DNS64/NAT64 prefix/route | Synthetic AAAA có nhưng translation fail | DNS64/NAT64 flow và app v6-only |

Không dùng phép thử “tắt IPv6 toàn mạng” hoặc “allow any/any v6” nếu một rule/route/endpoint cụ thể đã được khoanh vùng.

### 18.3. Nghiệm thu không chỉ là một HTTP 200

Một kiểm chứng đạt yêu cầu cần:

- Cùng nguồn, URL, method/path và test data như khi lỗi;
- IPv4 **không regression** sau sửa IPv6;
- IPv6 source/destination/route và flow thật được xác minh;
- TCP/TLS/HTTP hoặc gRPC đúng trên từng AAAA trong phạm vi;
- Happy Eyeballs fallback latency giảm nếu lỗi trước bị che;
- Negative controls (những nguồn/cổng không được phép) vẫn đúng policy;
- Đo trong đủ khoảng thời gian trước từng tái hiện, gồm giờ cao điểm nếu liên quan.



## 19. Tình huống A — AAAA trỏ tới VIP không có IPv6 listener

**Bối cảnh giả định:** đội vận hành thêm AAAA `api.example.com → 2001:db8:10::30` sau khi kiểm tra IPv4 VIP `192.0.2.30` hoạt động. IPv4 tiếp tục trả HTTP 200, nhưng các clients ép IPv6 nhận TCP RST hoặc timeout.

**Bằng chứng:**

~~~text
dig AAAA api.example.com -> 2001:db8:10::30
curl -4 https://api.example.com/health -> HTTP 200
curl -6 https://api.example.com/health -> connection refused
LB listener table: IPv4:443 active; IPv6:443 missing
Edge packet capture: IPv6 SYN reaches VIP
~~~

**Phân tích:** AAAA được publish, có thể packet IPv6 đã tới edge, nhưng không có listener phù hợp. `Connection refused` gợi ý RST/REJECT ở transport; cần xác nhận RST source, không coi mọi RST là do application. DNS không phải lớp duy nhất cần sửa: phải xác định liệu VIP này dự kiến phục vụ IPv6 hay AAAA đang trỏ nhầm.

**Thay đổi có kiểm soát:** triển khai IPv6 listener và đúng TLS/vhost/policy theo thiết kế, hoặc sửa AAAA tới edge v6 đã sẵn sàng. Có canary, rollback và đánh giá IPv6-only clients trước khi rút record.

**Xác minh:** mỗi địa chỉ AAAA cần phục vụ đều TCP/TLS/HTTP hoàn chỉnh; IPv4 vẫn 200, không có lỗi trên route/vhost hoặc nhóm người dùng khác.

## 20. Tình huống B — Có global IPv6 nhưng không có default route do RA mất

**Bối cảnh giả định:** một nhóm workstation trong VLAN 20 từng có IPv6 bình thường. Sau thay switch/RA Guard policy, `ip -6 addr` vẫn còn global IPv6, nhưng một số máy không có default route. DNS AAAA vẫn trả đúng.

~~~text
Client A:
  ip -6 addr: 2001:db8:100::24/64 (global)
  ip -6 route show default: [empty]
  ip -6 route get 2001:db8:10::30: Network is unreachable
  curl -4: HTTP 200
  curl -6: network unreachable

Client B VLAN khác:
  default via fe80::1 dev eth0
  curl -6: HTTP 200
~~~

**Phân tích:** một địa chỉ nguồn global trên interface chưa chứng minh có default route. RA từ router có thể không tới VLAN, router lifetime hết hoặc RA Guard chặn sai cổng. Không cần mở TCP/443 trên backend khi client không thể chọn route.

**Kiểm chứng:** RA/RS capture, neighbor cache, switch port/trust policy và route table đúng interface. Nếu đổi RA Guard, chỉ sửa trust trên đúng cổng/router hợp lệ, không tắt biện pháp bảo vệ toàn VLAN.

**Xác minh:** client nhận default route hợp lệ, next-hop ND reachable, `curl -6` hoàn tất; không có rogue RA hoặc regression mạng khác.

## 21. Tình huống C — Firewall cho IPv4 nhưng drop IPv6/443

**Bối cảnh giả định:** edge có A và AAAA, TCP/443 IPv4 được phép inbound. Security group/firewall IPv6 thiếu rule tương đương. Browser vẫn vào được website nhờ fallback IPv4, trong khi monitor IPv6-only báo timeout.

**Bằng chứng:**

~~~text
Client -> IPv6 AAAA: TCP SYN gửi ra nhiều lần
Firewall IPv6 flow log: DENY dst=2001:db8:10::30 proto=tcp dport=443
Edge capture: không thấy SYN tương ứng
Client -> IPv4 A: TLS + HTTP 200
~~~

**Phân tích:** đây là bằng chứng cho policy IPv6 cụ thể, không phải “IPv6 Internet luôn lỗi”. Phải xác định ingress/egress/source range/zone và policy revision; không sao chép IPv4 `0.0.0.0/0` thành IPv6 `::/0` mọi port.

**Thay đổi:** nếu dịch vụ public HTTPS được duyệt, allow hẹp TCP/443 trên IPv6 theo ranh giới nguồn/đích/zone của ứng dụng, giữ các deny khác. Đối chứng negative controls tới cổng quản trị/các VIP khác.

**Xác minh:** matched ALLOW rule cho đúng tuple, TCP/TLS/HTTP IPv6 pass, IPv4 không regression, ngoài phạm vi vẫn deny.

## 22. Tình huống D — Một AAAA trong nhiều địa chỉ bị lỗi cục bộ

**Bối cảnh giả định:** DNS trả hai AAAA cho hai edge ở hai vùng:

~~~text
api.example.com AAAA 2001:db8:10::30  # edge A
api.example.com AAAA 2001:db8:20::30  # edge B

curl -6 --resolve api.example.com:443:[2001:db8:10::30] -> HTTP 200
curl -6 --resolve api.example.com:443:[2001:db8:20::30] -> timeout
~~~

**Phân tích:** record tồn tại nhưng một endpoint/prefix/ISP path bị lỗi. Một số clients nhận địa chỉ khác, có cache hoặc Happy Eyeballs nên tỷ lệ lỗi gián đoạn. Không kết luận cả IPv6 không dùng được.

**Điều tra:** mỗi edge route/ACL/TLS listener/BGP/health, packet captures từ cùng source và từ nhiều vùng, xem đường về của edge B. Ghi thứ tự địa chỉ, resolver/TTL, nguồn client và selected IP.

**Khắc phục:** sửa edge B route/policy/listener hoặc tạm rút **đúng AAAA B** theo change process nếu cần mitigation; cân nhắc cache TTL và IPv6-only clients. Đừng xóa toàn bộ AAAA nếu edge A vẫn hoạt động.

**Xác minh:** cả địa chỉ hoặc tập địa chỉ còn được publish đều pass; DNS cache cũ hết ảnh hưởng và requests theo từng vùng đúng SLO.

## 23. Tình huống E — Happy Eyeballs che sự cố trong nhiều ngày

**Bối cảnh giả định:** dashboard HTTP 200 ổn định 99,95% sau khi publish AAAA, nhưng người dùng mạng IPv6-only báo lỗi; người dùng dual-stack đôi lúc chậm thêm ~1 giây khi mở kết nối mới.

**Bằng chứng:**

~~~text
Browser dual-stack: HTTP 200 cuối cùng qua IPv4
Client trace: IPv6 connect attempt timeout rồi IPv4 connect success
curl -4: HTTP 200, 120 ms
curl -6: TCP timeout
IPv6-only synthetic: request failure
DNS AAAA: vẫn publish liên tục
~~~

**Kết luận:** final HTTP success che IPv6 degradation. Mức delay không là hằng số của Happy Eyeballs; phụ thuộc client, socket pool và timeout. Một gRPC SDK giữ connection IPv4 có thể không lộ vấn đề trong khi client mới lỗi.

**Thay đổi:** tìm điểm hỏng IPv6 bằng source/route/capture, không chỉnh DNS blindly; nếu cần mitigation DNS phải cân nhắc IPv6-only clients. Bổ sung synthetic `-4/-6` và metrics attempts theo family.

**Xác minh:** cả dual-stack và IPv6-only clients kết nối thành công, fallback delays giảm, đường IPv4 không bị ảnh hưởng.

## 24. Tình huống F — DNS64 trả AAAA nhưng NAT64 không có route

**Bối cảnh giả định:** mạng thử nghiệm IPv6-only dùng DNS64/NAT64 để vào một server chỉ IPv4. Client thấy AAAA tổng hợp cho `legacy.example.com`, nhưng `curl -6` timeout. Một máy dual-stack trong mạng khác dùng A truy cập bình thường.

**Dữ liệu minh họa:**

~~~text
Authoritative: legacy.example.com A 192.0.2.77; không có AAAA native
Client DNS64 resolver: trả AAAA dưới NAT64 prefix của lab
Client IPv6 route: có route tới NAT64 prefix
NAT64 gateway: không thấy flow hoặc thiếu IPv4 return path
TLS/HTTP: chưa nhận response
~~~

**Phân tích:** synthetic AAAA là bước tên miền; nó không tạo kết nối nếu NAT64 gateway/firewall/translation/return route hỏng. Phải đo ở client, NAT64 IPv6 side, NAT64 IPv4 side và backend theo đúng flow.

**Điều tra:** resolver DNS64 đã chọn, NAT64 prefix được dùng thật, translator flow/session table, ACL/NAT mappings và route IPv4 tới origin/đường về. Nếu ứng dụng dùng IPv4 literal, xem nó có cần 464XLAT không.

**Xác minh:** IPv6-only client truy cập đúng ứng dụng qua NAT64, TLS/HTTP hợp lệ, translation log và negative controls đúng; không chỉ thấy AAAA.

## 25. Tình huống G — ND lỗi ở default router, route vẫn hiển thị

**Bối cảnh giả định:** một laptop vẫn có `default via fe80::1 dev wlan0`, nhưng `ip -6 neigh show` hiển thị next-hop `fe80::1` ở trạng thái FAILED liên tục. `curl -6` timeout; IPv4 vẫn bình thường.

**Phân tích:** route lookup có thể chọn next-hop nhưng không thể hoàn tất neighbor resolution/L2 delivery. Nguyên nhân có thể là Wi-Fi isolation, router mất, switch multicast/ND snooping, RA Guard/ND policy hoặc interface thay đổi.

**Đối chứng:** capture NS/NA trên đúng interface, kiểm tra MAC/neighbor state, router VLAN/subnet và RA. Một lần neighbor STALE không phải lỗi; ưu tiên FAILED/INCOMPLETE lặp lại cùng thời điểm kết nối.

**Thay đổi:** sửa đúng L2/ND/router policy ở link có chứng cứ, không mở firewall toàn hệ thống hoặc xóa AAAA của ứng dụng.

**Xác minh:** ND next-hop hoàn tất, route đi/về ổn định, TCP/TLS/HTTP v6 pass từ các clients bị ảnh hưởng và policy bảo vệ RA/ND hợp lệ vẫn giữ.

## 26. Tình huống H — TCP/TLS tốt nhưng HTTP/2/gRPC qua IPv6 lỗi

**Bối cảnh giả định:** `curl -6 https://api.example.com/health` trả HTTP 200 trên IPv6 edge, nhưng gRPC Inventory/Get qua cùng hostname báo UNAVAILABLE. IPv4 gRPC hoạt động. Gateway IPv6 đã enable HTTPS nhưng upstream gRPC route/ALPN h2 chưa cấu hình đúng.

**Bằng chứng cần:**

- IPv6 TCP connect và TLS SNI/certificate pass;
- ALPN negotiated protocol trên edge IPv6;
- Request `/package.Inventory/Get`, `:authority`, deadline và gRPC status/trailers;
- Edge IPv6 selected upstream cluster, reset reason, backend logs;
- So cùng gRPC method/metadata từ client IPv4 và IPv6.

**Phân tích:** AAAA và transport IPv6 có thể hoàn toàn hoạt động, trong khi L7 route hoặc h2/gRPC upstream lỗi. Một HTTP GET health trên edge không kiểm tra mọi RPC method. HTTP/2 status 200 không đủ để coi gRPC thành công nếu `grpc-status` khác 0 hoặc stream reset.

**Xử lý:** sửa route/protocol/ALPN hoặc backend health của **nhánh IPv6 edge** theo log và kiểm tra mTLS/trust đúng chặng; không rút toàn bộ AAAA hay tắt IPv6 khi sự cố chỉ là gateway configuration.

**Xác minh:** RPC thật trả status 0 và payload đúng qua IPv6, HTTP GET vẫn pass, IPv4 không regression, streaming/timeout và negative tests theo hợp đồng.


## 27. Bài tập tự kiểm tra và đáp án

### Bài 1 — DNS AAAA và route

`dig AAAA api.example.com` trả `2001:db8:10::30`. Có thể kết luận người dùng kết nối HTTPS qua IPv6 thành công không?

**Đáp án:** Không. AAAA chỉ là câu trả lời DNS. Còn cần source IPv6 hợp lệ, route đi/về, ND/ICMPv6, firewall, TCP listener, TLS và HTTP. Phải quan sát từ client thật.

### Bài 2 — Chỉ có địa chỉ link-local

Client chỉ có `fe80::12` trên Wi-Fi, resolver vẫn trả AAAA global của website. Vì sao client có thể không dùng IPv6 Internet?

**Đáp án:** Link-local có scope một link, không thay thế global source/route ra Internet. Kiểm tra địa chỉ/prefix được cấp, RA/default route và policy; không đổ lỗi website chỉ vì AAAA đã xuất bản.

### Bài 3 — Có global IPv6 nhưng không có default route

`ip -6 addr` có global address, `ip -6 route get <AAAA>` trả `Network is unreachable`. Bước tiếp theo?

**Đáp án:** Kiểm tra default route, RA, router advertisement lifetime, policy routing, namespace/VRF và interface. Chưa có cơ sở điều tra HTTPS endpoint nếu host không chọn được route.

### Bài 4 — Next-hop neighbor FAILED

Client có `default via fe80::1 dev eth0` nhưng `ip -6 neigh` cho `fe80::1 FAILED`. Có thể liên quan vấn đề gì?

**Đáp án:** Neighbor Discovery/L2 không resolve được next-hop; xem NS/NA, router, switch/RA Guard/ND policy và interface. Một neighbor STALE bình thường không đồng nghĩa FAILED.

### Bài 5 — Hai họ địa chỉ khác nhau

Cùng URL, `curl -4` trả 200, `curl -6` TCP timeout. Có thể khẳng định DNS AAAA sai không?

**Đáp án:** Chưa. AAAA có thể đúng nhưng route/firewall/listener/return path IPv6 hỏng. Đọc remote IP, per-AAAA, capture hai phía và IPv6 policy; kiểm tra client có proxy không.

### Bài 6 — Happy Eyeballs che lỗi

Browser trả HTTP 200, trace cho thấy IPv6 attempt timeout rồi IPv4 connect thành công. Có thể báo “IPv6 khỏe” không?

**Đáp án:** Không. HTTP cuối thành công trên IPv4 nhờ fallback, còn IPv6 có lỗi. Nên giám sát connect attempts theo family và dùng synthetic IPv6-only.

### Bài 7 — Traceroute có dấu sao

`traceroute -6` hiển thị `* * *` ở hop 5, nhưng `curl -6` vẫn nhận HTTP 200. Hop 5 có chắc bị hỏng không?

**Đáp án:** Không. Router có thể không trả ICMP Time Exceeded hoặc rate-limit. Traceroute chỉ là công cụ phụ, không thay end-to-end TCP/TLS/HTTP chứng cứ.

### Bài 8 — Ping và policy

`ping -6` tới server không có reply, nhưng `curl -6` HTTPS thành công. Có mâu thuẫn không?

**Đáp án:** Không. ICMP Echo có thể bị lọc riêng, trong khi TCP/443 được phép. Cần phân biệt Echo với ND/Packet Too Big và service health.

### Bài 9 — AAAA trỏ tới CDN

AAAA trỏ tới IPv6 CDN, origin backend chỉ có IPv4. Đây có phải cấu hình sai?

**Đáp án:** Không tự động. CDN có thể phục vụ IPv6 frontend và kết nối IPv4 tới origin hợp lệ. Cần kiểm tra gateway/backend route/health theo chặng nếu có lỗi.

### Bài 10 — DNS64 synthetic

Resolver IPv6-only trả AAAA cho tên chỉ có A ở authoritative. Có nhất thiết server dùng native IPv6?

**Đáp án:** Không. DNS64 có thể tổng hợp AAAA tới NAT64 prefix, rồi NAT64 dịch sang IPv4. Kiểm tra resolver, NAT64 flows và application path.

### Bài 11 — IPv4 literal trên IPv6-only

Một ứng dụng hardcode IPv4 literal trong mạng IPv6-only có DNS64/NAT64 nhưng vẫn không hoạt động. Lý do nào cần xét?

**Đáp án:** DNS64 chỉ tác động truy vấn tên; ứng dụng dùng IPv4 literal có thể không tạo AAAA synthetic. Kiểm tra 464XLAT hoặc hỗ trợ IPv4 socket qua kiến trúc mạng, không mặc định NAT64 một mình xử lý mọi trường hợp.

### Bài 12 — Listener IPv6

Service chỉ listen `0.0.0.0:443`, AAAA tới global IPv6 của host. Cần xác minh gì?

**Đáp án:** Listener IPv6/443 có tồn tại không, `ss -lntp -6`, firewall và TCP RST/timeout. Bind IPv4 wildcard không tự đảm bảo IPv6, còn `[::]` phụ thuộc IPV6_V6ONLY/OS.

### Bài 13 — TCP pass, TLS sai

IPv6 TCP connect thành công nhưng TLS báo certificate hostname mismatch; IPv4 TLS hợp lệ. Nguyên nhân có phải chắc IPv6 route lỗi?

**Đáp án:** Không. Route/TCP đã cho kết nối tới peer; kiểm tra IPv6 edge/vhost SNI, certificate SAN/trust và endpoint selected.

### Bài 14 — IPv6 HTTPS 503

`curl -6` nhận HTTP 503 trên edge, còn `curl -4` 200. Có nghĩa IPv6 không tới được máy chủ không?

**Đáp án:** Đã tới một HTTP responder qua chặng IPv6 liên quan; lỗi có thể là L7 gateway/backend/health. Đối chiếu request ID, Host, selected upstream và logs.

### Bài 15 — Firewall hai họ

Security group cho TCP/443 IPv4 nhưng không có allow IPv6, DNS trả cả A/AAAA. Hành vi có thể ra sao?

**Đáp án:** IPv4 kết nối thành công, IPv6 bị deny/timeout. Phải kiểm tra effective IPv6 policy, source/destination và port cụ thể; không tắt toàn firewall.

### Bài 16 — Return path

Client gửi SYN IPv6, server thấy SYN và gửi SYN-ACK, client không thấy reply. Nên kiểm tra gì?

**Đáp án:** Route về, filtering/firewall outbound, asymmetry, stateful session tracking và translation nếu có; capture hai phía cùng tuple và UTC.

### Bài 17 — Payload lớn mới lỗi

IPv6 GET body nhỏ được, response lớn thường treo, có ICMPv6 Packet Too Big bị chặn. Hướng khắc phục?

**Đáp án:** Xác minh PMTUD và chính sách ICMPv6 type 2 phù hợp nguồn/đích/zone, MTU/MSS và path; sửa đúng policy có kiểm soát, không allow mọi ICMPv6 bừa bãi hoặc chỉnh MTU theo đoán.

### Bài 18 — Nhiều AAAA

Resolver trả hai AAAA, thử một IP HTTP 200 và IP còn lại timeout. Có nên xóa tất cả AAAA của domain?

**Đáp án:** Không mặc định. Khoanh vùng endpoint/path riêng, xem TTL/cache/IPv6-only clients; sửa hoặc canary rút đúng IP lỗi theo phê duyệt, duy trì các đích v6 tốt.

### Bài 19 — Thử IPv6 qua forward proxy

`curl -6 https://api.example.com` từ client đang dùng forward proxy thành công. Đã chứng minh origin được truy cập bằng IPv6 chưa?

**Đáp án:** Chưa. `-6` có thể chỉ ép family cho kết nối tới proxy; proxy có thể dùng IPv4 tới origin. Cần proxy origin-connect logs hoặc test phù hợp qua đúng endpoint.

### Bài 20 — TTL và kết nối cũ

AAAA được sửa 5 phút trước, browser tiếp tục dùng IPv4 connection cũ và vẫn 200. Đây có phải DNS thay đổi không có tác dụng?

**Đáp án:** Chưa. HTTP/2 pooling và DNS cache/DoH có thể giữ connection/address cũ; cần kiểm tra một **kết nối mới** với resolver/IP được xác minh, không flush/đóng toàn bộ production sessions.

### Bài 21 — gRPC status

Client IPv6 tới edge, HTTP/2 status là 200 nhưng `grpc-status: 14`. Có thành công ở mức gRPC không?

**Đáp án:** Không. HTTP/2 headers cho thấy có response, nhưng RPC báo UNAVAILABLE. Kiểm tra method/trailers/backend route/dependency và ALPN h2 ở từng chặng.

### Bài 22 — Địa chỉ tạm thời làm thay đổi source

Host có hai global IPv6, một stable, một temporary. Rule egress chỉ cho một source IP. Tại sao lỗi ngẫu nhiên?

**Đáp án:** Source-address selection có thể chọn temporary address cho kết nối mới, không nằm trong chính sách được allow. Xác minh source thực qua socket/capture và thiết kế rule theo prefix/identity được quản lý; không mở any/any.

## 28. Mẫu biên bản điều tra IPv6 và dual-stack

~~~text
INCIDENT:
Ticket, timestamp UTC, cửa sổ/khối lượng truy cập:
Hostname, URL/path/method, client/OS/SDK:
Lỗi nguyên văn (DNS/TCP/TLS/HTTP/gRPC), tỷ lệ/latency:
Source network, VPN, proxy, IPv6-only hay dual-stack:
Có thay đổi DNS AAAA, RA, router, BGP, firewall, CDN gần đây?

DNS EVIDENCE:
Resolver thật (server / DoH / cache), vantage:
A, AAAA, CNAME chain, TTL, RCODE:
Authoritative vs recursive khác nhau?
DNS64/NAT64 được sử dụng không? Prefix/flow mapping:
Những IP đích thử thực tế và IP socket đã chọn:

CLIENT IPv6 EVIDENCE:
Interface/namespace, source IPv6 và scope/state/lifetime:
Default route, route get tới từng AAAA, policy rules:
RA/default-router lifetime, link-local next-hop:
ND neighbor entry, RS/RA/NS/NA khi liên quan:
Source-address selection (temporary/stable/ULA):
IPv4 route và kết quả đối chứng từ cùng source:

TRANSPORT:
curl -4 exit/status/remote IP/timing:
curl -6 exit/status/remote IP/timing:
Per-AAAA --resolve test, hostname/SNI giữ đúng:
PCAP tại client/edge/server, tuple và timestamp:
SYN/SYN-ACK/ACK, ICMPv6 errors/PMTU, RST/timeouts:
Firewall IPv6 rules/flow verdict, route đi và về:
Đã loại trừ forward proxy hoặc xác nhận proxy origin family?

TLS / L7:
Frontend IPv6 VIP/listener, TLS SNI/SAN/trust:
ALPN, HTTP version, Host/:authority, route:
HTTP status/body hoặc grpc-status/trailers:
CDN/edge selected backend/upstream, trace/request ID:
Origin IPv4-only hay dual-stack theo kiến trúc:
Lỗi ứng dụng/dependency nếu network đã pass:

FALLBACK VÀ TÁC ĐỘNG:
Browser kết nối thực qua IPv4 hay IPv6?
IPv6 attempts fail rồi IPv4 fallback không?
IPv6-only clients có bị ảnh hưởng riêng không?
Nhóm ISP/region/zone/AAAAs khác nhau thế nào?
Connection pooling/cache có làm test không tạo flow mới?

KẾT LUẬN / CHANGE:
Lớp lỗi đầu tiên đã có bằng chứng:
Điều chưa được chứng minh, giả thuyết còn lại:
Thay đổi hẹp, owner, canary và rollback:
Kết quả post-change IPv4 + IPv6 và negative controls:
HTTP/gRPC nghiệp vụ, p95/p99, fallback metric:
Đã kiểm tra đủ nguồn IP/ISP/giờ cao điểm/chu kỳ lỗi?
~~~

**Ví dụ kết luận đạt yêu cầu:** “Trong 09:00–09:15 UTC, resolver người dùng tại mạng X trả AAAA 2001:db8:10::30 và A 192.0.2.30. Client có source IPv6 hợp lệ nhưng thiếu default route do Router Advertisement không tới VLAN 20; `ip -6 route get` trả Network is unreachable. `curl -4` tới cùng URL nhận HTTP 200, `curl -6` fail trước TCP, browser fallback IPv4 nên nhiều người vẫn mở được trang. Bằng chứng hiện có khoanh vùng lỗi phía mạng nguồn/RA, không chứng minh origin hoặc DNS AAAA sai. Sau sửa RA Guard đúng cổng router được phê duyệt, default route xuất hiện, next-hop ND ổn định và `curl -6` trả HTTP 200 mà IPv4 không regression.”

## 29. Checklist nghiệm thu

- [ ] Đã đọc đúng tên bài, mục tiêu chẩn đoán từ DNS tới ứng dụng và phân biệt control plane với dataplane.
- [ ] Đã xác nhận A/AAAA/CNAME/TTL/RCODE bằng resolver mà client thực dùng, không chỉ một `dig` từ bastion.
- [ ] Đã kiểm tra khác biệt authoritative/recursive/cache/DoH/split DNS và DNS64 nếu liên quan.
- [ ] Có bằng chứng source IPv6 phù hợp, scope/state, default route và source-address selection trên đúng interface/namespace.
- [ ] Router Advertisement, ND neighbor/next-hop và policy routing đã được xem khi route hoặc L2 có dấu hiệu lỗi.
- [ ] Đã kiểm tra cả hướng đi và về, NAT64/translation nếu có, và không suy từ route lookup rằng packet end-to-end đã đến.
- [ ] Có thử `curl -4` và `curl -6` cùng URL, ghi exit, remote IP, TCP/TLS/HTTP result, source và thời gian.
- [ ] Với nhiều AAAA, đã thử từng IP bằng phương thức giữ Host/SNI và TLS hostname verification.
- [ ] Không coi browser HTTP 200 là chứng cứ IPv6 khỏe nếu chưa biết family thực hoặc Happy Eyeballs fallback.
- [ ] Forward proxy/CDN/LB origin family đã được xác minh, không đồng nhất edge AAAA với origin IPv6.
- [ ] TCP listener IPv6, firewall/ACL IPv6 và policy theo protocol/cổng được kiểm tra khi cần.
- [ ] Không dùng ping/traceroute đơn lẻ làm kết luận; đã xem ND/ICMPv6/PMTU khi liên quan.
- [ ] Khi cần capture, đã dùng đúng interface/namespace, 5-tuple, UTC và ít nhất hai vantage để khoanh vùng packet loss.
- [ ] Không giải mã TLS hoặc ghi payload nhạy cảm ngoài quyền; log/trace có giới hạn dữ liệu cá nhân.
- [ ] Sau TCP pass, đã đánh giá SNI/SAN/cert, ALPN, HTTP Host/route, gRPC-status và backend log.
- [ ] Phân nhóm số liệu theo address family, AAAA IP, client ISP/region, IPv6-only/dual-stack, source prefix và tải.
- [ ] Đã tách mitigation (rút/sửa AAAA hoặc failover) khỏi root fix (route/RA/firewall/TLS/backend).
- [ ] Mọi thay đổi có owner, phạm vi hẹp, canary/rollback và không vô hiệu hóa bảo vệ IPv6 toàn mạng.
- [ ] Post-change kiểm chứng IPv6 end-to-end, IPv4 không regression, negative controls đúng và metrics fallback giảm.
- [ ] Biên bản ghi rõ kết luận có bằng chứng, điểm chưa biết và thời gian theo dõi đủ chu kỳ lỗi.

**Nguyên tắc cốt lõi:** **AAAA là lời chỉ dẫn địa chỉ của DNS, không phải chứng nhận khả năng định tuyến IPv6.** Để kết luận đường IPv6 có thực sự sử dụng được, phải đối chiếu **resolver/AAAA thực của client, địa chỉ nguồn, RA/default route, Neighbor Discovery, đường đi/đường về, firewall, TCP/TLS và HTTP/gRPC**. Luôn thử IPv4 và IPv6 độc lập trên cùng ứng dụng, tìm ảnh hưởng Happy Eyeballs và ghi IP thực mà client đã chọn. Nhờ vậy, ta sửa đúng chặng lỗi bằng bằng chứng thay vì chỉ thay bản ghi DNS theo phỏng đoán.
