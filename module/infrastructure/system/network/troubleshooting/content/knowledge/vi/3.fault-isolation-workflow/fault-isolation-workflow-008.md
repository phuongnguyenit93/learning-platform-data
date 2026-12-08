# Ưu tiên phép kiểm tra ít tác động và lưu bằng chứng trước thay đổi

## Mục tiêu bài học

Trong chương **Quy trình khoanh vùng** của mô-đun **NETWORK_TROUBLESHOOTING**, người xử lý sự cố cần lựa chọn phép kiểm tra sao cho **thu được thông tin có ích mà ít làm thay đổi hệ thống đang gặp lỗi**. Một lệnh vô tình tạo lưu lượng lớn, xóa cache DNS, khởi động lại dịch vụ hay tăng timeout có thể che mất triệu chứng ban đầu, khiến kết quả điều tra khó kiểm chứng. Bài học này xây dựng quy trình thu bằng chứng và kiểm tra theo thứ tự từ ít tác động đến can thiệp có kiểm soát, áp dụng cho DNS, IP/routing, TCP, TLS và HTTP.

Sau bài học, bạn có thể:

- Xếp hạng các phép kiểm tra theo **mức tác động, lượng thông tin thu được và khả năng lặp lại**.
- Ghi lại trạng thái hệ thống (*baseline*) trước khi sửa DNS, route, firewall, proxy, timeout, TLS hay triển khai lại ứng dụng.
- Thu thông báo lỗi, exit code, HTTP status, thời gian thực tế, request ID và log theo cùng một thời điểm.
- Chọn phép thử tiếp theo giúp phân biệt nguyên nhân, không làm tăng tải đáng kể lên dịch vụ đang bất ổn.
- Lập kế hoạch thay đổi nhỏ, có điều kiện dừng, cách kiểm chứng và phương án khôi phục khi phải can thiệp.

> **Nguyên tắc:** quan sát hiện trạng trước; dùng phép đo an toàn nhất có khả năng phân biệt giả thuyết; chỉ thay đổi khi đã nêu rõ lý do, phạm vi và cách đánh giá kết quả.

## 1. Vì sao thứ tự kiểm tra lại quan trọng?

Giả sử người dùng báo API bị chậm, thỉnh thoảng trả HTTP 504. Nếu bạn lập tức tăng timeout từ 10 giây lên 60 giây, triệu chứng 504 có thể giảm nhưng nguyên nhân là backend chậm, nghẽn kết nối, retry lặp hay hàng đợi quá dài vẫn tồn tại. Request còn có thể chiếm tài nguyên lâu hơn và làm tình hình tệ thêm. Nếu bạn khởi động lại gateway, các kết nối đang mở và log trong bộ nhớ có thể mất; kết quả thành công sau khởi động lại không tự chứng minh lỗi thuộc gateway.

Ngược lại, đọc log của request lỗi, đo một yêu cầu GET an toàn và đối chiếu thời gian tại client/gateway/backend thường giúp phân biệt nhiều giả thuyết mà chỉ tạo thêm rất ít lưu lượng.

**“Ít tác động” không có nghĩa là “không có tác động”.** Truy vấn DNS làm tăng số request DNS; một lần HTTPS vẫn kích hoạt TLS, routing, kiểm tra quyền và có thể sinh log; chụp gói tin vẫn tiêu tốn CPU/đĩa và có thể thu dữ liệu nhạy cảm. Luôn đánh giá theo hệ thống thực tế, đặc biệt trong sự cố quá tải.

### Các mức tác động tương đối

| Mức | Hoạt động ví dụ | Giá trị chẩn đoán | Rủi ro cần kiểm soát |
| --- | --- | --- | --- |
| **A — Đọc trạng thái có sẵn** | Đọc log hiện có, metric, cấu hình đang có hiệu lực, trạng thái DNS/route/cache được phép xem | Dựng dòng thời gian, nhận diện lỗi và phạm vi | Log có thể chứa bí mật; dữ liệu lấy mẫu, trễ hoặc thiếu |
| **B — Thử một lần có giới hạn** | Một truy vấn DNS, một lần kết nối TCP tới cổng đích, một GET tới endpoint đọc an toàn | Xác nhận tầng nào phản hồi trên tuyến thử | Vẫn tạo tải; phải giới hạn số lần và timeout |
| **C — Quan sát sâu có giới hạn** | Bắt gói ngắn với filter, tăng log một thành phần trong thời gian ngắn, đo từ nhiều điểm | Nhận diện handshake, reset, retransmission, timeout, khác biệt đường đi | CPU/đĩa, lộ dữ liệu, tăng log, quyền truy cập và thời hạn thu |
| **D — Thử có can thiệp** | Bypass cache trên môi trường kiểm thử, ghim địa chỉ IP đã xác minh, đổi một tham số trong canary | Kiểm tra quan hệ nguyên nhân–kết quả cụ thể | Có thể đổi tuyến, cân bằng tải, kết quả không đại diện toàn hệ thống |
| **E — Thay đổi sản xuất** | Sửa firewall/route/DNS, tăng timeout, restart gateway/backend, failover | Phục hồi hoặc sửa một nguyên nhân được xác minh | Gián đoạn, tác động lan rộng, mất bằng chứng và khó rollback |

Đây là **mức tương đối**, không phải giấy phép chạy lệnh. Một truy vấn đọc trên hệ thống đang quá tải cũng có thể gây rủi ro; một hành động giảm thiểu khẩn cấp có thể cần thực hiện trước khi điều tra hoàn toàn, nhưng nên lưu những bằng chứng tối thiểu còn thu được và ghi rõ việc đã thay đổi.

## 2. Đặt câu hỏi trước khi chạy công cụ

Trước mỗi phép thử, hãy tự trả lời bốn câu:

1. **Cần phân biệt điều gì?** Ví dụ lỗi do không phân giải DNS hay do không kết nối được IP: phép thử phải tách được hai khả năng.
2. **Phép thử sẽ đi qua đường nào?** Client, VPN, proxy, NAT, ingress, gateway, HTTP/2 hoặc HTTP/3 có thể khiến đường thử khác luồng người dùng.
3. **Tác động tối đa là bao nhiêu?** Bao nhiêu request/gói, bao lâu, endpoint nào, ai được quyền chạy, dừng khi nào?
4. **Kết quả sẽ được lưu thế nào?** Thời gian UTC, mã lỗi gốc, command/phiên bản công cụ, địa chỉ đích, cấu hình timeout và request ID.

Ví dụ: muốn biết máy A có thể mở TCP/443 hay không thì một phép thử TCP/443 có giới hạn hữu ích hơn một loạt ping liên tục. Muốn phân biệt lỗi TLS với HTTP thì cần một request HTTPS hoặc log bắt tay; kết quả DNS thành công không đủ.

**Giữ nguyên bối cảnh:** nếu ứng dụng dùng proxy mà bạn thử kết nối trực tiếp, kết quả hai đường đi có thể khác nhau mà không mâu thuẫn. Nếu trình duyệt dùng IPv6 còn lệnh kiểm tra chỉ dùng IPv4, cần ghi sự khác biệt. Nếu tải hiện tại bất thường, không tự động chạy các vòng lặp sinh request để “tái hiện cho chắc”.

## 3. Thu thập baseline trước bất kỳ thay đổi nào

Baseline là bức ảnh kỹ thuật tại thời điểm lỗi: không cần chụp mọi thứ, nhưng phải đủ dữ liệu để biết **trước khi thao tác** hệ thống hoạt động như thế nào.

### 3.1. Những trường cần ghi

| Nhóm | Bằng chứng tối thiểu | Mục đích |
| --- | --- | --- |
| Thời gian và phạm vi | Thời điểm UTC, múi giờ máy, bắt đầu/kết thúc lỗi, nhóm máy/mạng bị ảnh hưởng | Ghép các log và so với khu vực không lỗi |
| Yêu cầu đang lỗi | Scheme, hostname, IP nếu biết, port, method, path đã ẩn dữ liệu nhạy cảm; kết quả lần thành công gần nhất | Biết chính xác đích cần kiểm tra |
| Lỗi gốc | Thông báo nguyên văn, mã lỗi thư viện/OS hoặc cURL exit, HTTP status nếu nhận được | Không nhầm lỗi TCP/TLS với mã HTTP |
| Thời gian | DNS, kết nối TCP, TLS, đến byte đầu, tổng thời gian; timeout và retry đã cấu hình | Chỉ ra đoạn cần điều tra thêm |
| Đường đi | DNS resolver, IP đích, proxy/VPN, route, gateway, cân bằng tải nếu biết | Phân biệt các đường giao tiếp |
| Đối chiếu hệ thống | Request/trace ID, gateway log, upstream status, ứng dụng và metric liên quan | Ghép nhiều tầng theo cùng request |
| Cấu hình/phiên bản | DNS, route, ACL, timeout, cert, build/deployment gần thời điểm lỗi | Xác định thay đổi gần đây và phục vụ rollback |
| Đối chứng | Một client vẫn thành công hoặc một khoảng thời gian không lỗi, nếu có | Tránh kết luận “hỏng toàn hệ thống” từ một máy |

Một bản ghi ngắn phải phân biệt **giá trị thực đo** và **ngưỡng cấu hình**: “request thất bại sau 5,003 giây” khác “timeout được cấu hình là 5 giây”. Đừng ghi “server trả 504” nếu client chỉ báo timeout và **không nhận HTTP status**.

### 3.2. Bảo toàn bằng chứng dễ mất

Một số tín hiệu mất nhanh: bộ đếm ngắn hạn, log vòng (rotating logs), số kết nối đang mở, trạng thái DNS cache, hàng đợi, pod/container bị thay thế, phiên TLS và thời điểm triển khai. Ưu tiên ghi lại những tín hiệu này trước khi restart, flush cache, đổi route hoặc scale hệ thống.

Khi lưu bằng chứng:

- Giữ **thông điệp lỗi nguyên văn**, log có timestamp và đường dẫn nguồn; bản tóm tắt không thay thế dữ liệu gốc.
- Ghi thời điểm theo **UTC** và độ lệch đồng hồ nếu biết. Hai log có timestamp khác nhau không nhất thiết có thứ tự đúng nếu đồng hồ lệch.
- Giữ request ID/trace ID, số lần retry và cả mẫu **thành công** đối chứng, tránh gộp nhiều lần thử thành một sự kiện.
- Nếu xuất file log, lưu bản gốc chỉ đọc theo quy trình hiện hành, ghi người thu, thời điểm, phạm vi và có thể tính SHA-256 để kiểm chứng file không đổi.
- Che access token, cookie, API key, mật khẩu, dữ liệu khách hàng, query string nhạy cảm; quản lý quyền truy cập và thời hạn lưu theo quy trình của tổ chức.
- Không xóa, truncate log, flush DNS, restart process hay chỉnh cấu hình chỉ để “làm sạch môi trường” trước khi ghi baseline.

### 3.3. Mẫu biên bản baseline

~~~text
Incident ID: INC-EXAMPLE
Người ghi / thời điểm UTC: ...
Triệu chứng người dùng báo: ...
Phạm vi có bằng chứng: ... client bị lỗi; ... client kiểm tra thành công
Điểm đo: client/pod/VM ..., subnet ..., proxy/VPN ...
Đích và yêu cầu: https://api.example.test:443/health, GET (ví dụ)
Lỗi gốc: ... ; mã lỗi công cụ/OS: ...
HTTP status phía client nhận được: ... hoặc "không có"
Số lần thử / retry đã xảy ra: ...
Timeout cấu hình (loại và tầng): ...
Thời gian đo thực tế: DNS ...; TCP ...; TLS ...; TTFB ...; total ...
IP đích / DNS resolver / route / proxy quan sát được: ...
Request ID / trace ID: ...
Log, metric, config snapshot/phiên bản liên quan: ...
Quan sát E1/E2/E3: ...
Các giả thuyết đang chờ kiểm tra: ...
Phép kiểm tra tiếp theo và giới hạn tác động: ...
Thay đổi đã thực hiện từ khi bắt đầu sự cố: chưa có / ghi rõ
~~~

Đích `api.example.test` là tên dành cho tài liệu; khi thực hành phải dùng endpoint được phép và kiểm soát. “Chưa có” trong trường thay đổi chỉ hợp lệ nếu đã đối chiếu hoạt động điều hành có liên quan.

## 4. Bậc thang phép kiểm tra: từ ít tác động đến sâu hơn

Bắt đầu bằng quan sát thụ động từ log/metric/snapshot đã có; sau đó chạy **một phép thử nhỏ** để tách các giả thuyết. Không phải sự cố nào cũng cần đi qua đủ tất cả tầng.

### 4.1. DNS — đọc kết quả và xác định resolver được dùng

Lúc đầu, đọc cấu hình DNS hiện tại của đúng client đang lỗi, sau đó thực hiện **một truy vấn có giới hạn**. Ví dụ:

~~~bash
# Linux; công cụ cụ thể tùy distro và cấu hình resolver
resolvectl status
getent ahosts api.example.test
# Nếu có dig, xem câu trả lời của đường resolver được lựa chọn:
dig +time=2 +tries=1 api.example.test A
~~~

~~~powershell
# Windows PowerShell: đọc cấu hình DNS hiện tại
Get-DnsClientServerAddress
# Truy vấn một bản ghi A
Resolve-DnsName -Name "api.example.test" -Type A
~~~

**Có thể quan sát:** resolver đang cấu hình và câu trả lời từ lần truy vấn. **Chưa kết luận:** ứng dụng sử dụng chính cùng cơ chế phân giải, không có cache, mọi người đều nhận cùng IP hoặc server đích đang hoạt động.

Cẩn trọng với split-horizon DNS, A/AAAA, DNS cache, hosts file, container DNS, proxy và DNS over HTTPS của ứng dụng. Không đổi sang DNS công cộng để “thử cho nhanh” với tên nội bộ vì có thể lộ hostname, bỏ qua private zone và làm đường thử không còn đại diện.

**Không nên làm trước baseline:** `ipconfig /flushdns`, restart resolver, sửa hosts, đổi nameserver trên toàn máy. Các thao tác này xóa hoặc đổi trạng thái mà bạn đang muốn điều tra.

### 4.2. IP, routing — kiểm tra tuyến được chọn trên máy đang lỗi

Quan sát địa chỉ, gateway, route và giao diện mạng hiện tại:

~~~bash
# Linux: các lệnh đọc trạng thái, không gửi lưu lượng ứng dụng
ip -brief address
ip route
# Tra quyết định định tuyến nội bộ tới một IP tài liệu:
ip route get 192.0.2.10
~~~

~~~powershell
# Windows PowerShell
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4
# Khi cần xem bảng route theo định dạng Windows:
route print
~~~

**Có thể quan sát:** máy định chọn interface/gateway/route nào cho IP đó trong điều kiện hiện tại. **Chưa kết luận:** từng hop thật sự chuyển gói thành công, chiều trả về đối xứng hay firewall ở giữa cho phép lưu lượng.

`traceroute`/`tracert` gửi gói chủ động và có thể gặp hop không trả ICMP do rate limit/filter. Dấu `* * *` ở một hop **không đủ** chứng minh hop này làm rơi lưu lượng ứng dụng. Chỉ dùng khi thông tin đường đi có giá trị rõ ràng và phép thử được giới hạn.

### 4.3. TCP — kiểm tra đúng cổng, đúng IP, đúng đường đi

Nếu DNS cho nhiều IP, ghi IP thực tế được công cụ chọn. Một phép thử kết nối đến cổng cần điều tra thường hữu ích hơn ping:

~~~powershell
# Windows PowerShell: tạo một phép thử TCP/443
Test-NetConnection -ComputerName "api.example.test" -Port 443 -InformationLevel Detailed
~~~

Trên Linux/macOS, có thể dùng cURL để thử HTTPS hoặc công cụ `nc` nếu có, với thời hạn ngắn:

~~~bash
# Ví dụ cho một kết nối tới endpoint được phép:
nc -vz -w 3 api.example.test 443
~~~

**Có thể quan sát:** kết nối TCP thiết lập được hoặc thất bại theo công cụ từ điểm đo đó. **Chưa kết luận:** DNS đúng cho mọi client; TLS đã hợp lệ; backend trả HTTP thành công; firewall chắc chắn chặn nếu có timeout. Lỗi kết nối có thể do route, port không được lắng nghe, policy, network middlebox hoặc địa chỉ đích sai.

Ping ICMP thất bại không tự chứng minh TCP/443 thất bại. Một TCP handshake thành công cũng không chứng minh TLS hoặc HTTP hoạt động.

### 4.4. TLS và HTTP — một request đọc an toàn, có đo thời gian

Dùng đúng scheme, hostname, port, method và path của luồng bị ảnh hưởng nếu thao tác đó là **đọc an toàn**. Trường hợp POST/PUT/PATCH/DELETE có tác dụng phụ, ưu tiên endpoint chẩn đoán/health được cho phép và ghi rõ nó là **đối chứng khác** với request lỗi; không tự ý lặp request tạo dữ liệu.

Ví dụ Linux/macOS:

~~~bash
date -u '+UTC %Y-%m-%dT%H:%M:%SZ'
curl --silent --show-error \
  --output /dev/null \
  --connect-timeout 3 --max-time 12 \
  --retry 0 \
  --write-out 'http=%{http_code} remote_ip=%{remote_ip} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://api.example.test/health'
printf 'curl_exit=%s\n' "$?"
~~~

Windows PowerShell:

~~~powershell
[DateTime]::UtcNow.ToString("yyyy-MM-ddTHH:mm:ss.fffZ")
curl.exe --silent --show-error --output NUL --connect-timeout 3 --max-time 12 --retry 0 --write-out "http=%{http_code} remote_ip=%{remote_ip} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n" "https://api.example.test/health"
$LASTEXITCODE
~~~

Đây là **mẫu lệnh**, cần thay bằng URL có thật và được phép. Không chạy lặp vô hạn. Các giới hạn 3 giây cho kết nối và 12 giây cho toàn lần gọi là **giới hạn của phép đo này**, không mặc định là cấu hình ứng dụng. `--retry 0` giữ một lần thử từ cURL, nhưng proxy hoặc hệ thống bên dưới vẫn có thể retry.

Các giá trị `time_namelookup`, `time_connect`, `time_appconnect`, `time_starttransfer`, `time_total` là **mốc cộng dồn từ lúc bắt đầu**, không phải năm khoảng độc lập. `time_starttransfer` (TTFB) bao gồm cả mạng, proxy và thời gian chờ upstream, **không đồng nghĩa** với thời gian xử lý code backend. Cache, keep-alive, HTTP/2 multiplexing và proxy có thể làm một số mốc bằng 0 hoặc thay đổi ý nghĩa đường đi. Nếu HTTPS qua HTTP proxy, IP và mốc kết nối có thể phản ánh proxy; ghi rõ proxy thực tế.

**Phân biệt mã:** cURL có thể exit code 0 khi server trả HTTP 404 hoặc 504; `http_code=000` là dấu hiệu công cụ chưa nhận HTTP status, **không phải “HTTP 000”**. Trình duyệt báo “status 0” cũng không phải mã HTTP thực. Không dùng `curl -k`/`--insecure` để che lỗi chứng chỉ. Không thay GET bằng `curl -I` (HEAD) rồi coi phản hồi là tương đương: server có thể xử lý HEAD khác GET.

Khi cần sâu hơn, xem thông báo TLS từ client và log ở gateway; `openssl s_client` có thể giúp quan sát chứng chỉ và handshake, nhưng **chỉ hiện chứng chỉ không có nghĩa đã xác minh hostname và trust chain**. Đừng gửi verbose log chứa cookie, Authorization hoặc URL có token cho kênh chia sẻ không kiểm soát.

### 4.5. Log và packet capture — chỉ mở rộng khi câu hỏi còn chưa rõ

Nếu phép thử nhỏ cho thấy kết nối TCP bị reset hoặc timeout không rõ ở đâu, có thể cần đọc firewall counters hoặc bắt gói ở client và gateway. Ưu tiên **pcap đã có** hoặc số liệu có sẵn; nếu phải capture mới thì xác định interface, IP/port, số gói, thời hạn, dung lượng, quyền và nơi lưu.

Ví dụ Linux khi đã được phép thu gói và chắc chắn interface/IP cần điều tra:

~~~bash
# Ví dụ minh họa, IP 192.0.2.10 thuộc dải dành cho tài liệu.
# Chỉ thu tối đa 200 gói của đúng luồng TCP/443; thường cần quyền cao.
tcpdump -i eth0 -nn -c 200 -s 96 \
  'host 192.0.2.10 and tcp port 443'
~~~

**Đọc đúng giới hạn:** SYN lặp mà không thấy SYN-ACK trên *một điểm bắt* chưa tự chứng minh firewall chặn: có thể do đích không hồi đáp, mất gói, đường trả khác hoặc capture sai interface. RST có thể do endpoint hoặc thiết bị trung gian phát. Bắt ở **hai điểm** khi phù hợp giúp tách lỗi gửi đi, lỗi trả về và thiết bị trung gian.

Ngay cả chỉ 96 byte đầu mỗi packet vẫn có thể chứa metadata nhạy cảm; khi cần lưu file `.pcap`, áp dụng chính sách truy cập và lưu giữ, chọn filter chặt và cẩn thận với dữ liệu khách hàng. Trên máy tải cao, capture hoặc bật debug/trace toàn cục có thể tăng CPU/đĩa; cần chọn thời điểm, thời hạn và điều kiện dừng.

## 5. Chọn phép thử tối ưu khi có nhiều giả thuyết

Sắp xếp dựa trên **khả năng phân biệt giả thuyết** và **chi phí/tác động**, không theo thói quen “chạy hết bộ lệnh”.

Ví dụ có bốn giả thuyết cho HTTPS thất bại:

| Giả thuyết | Phép kiểm tra khởi đầu ít tác động | Kết quả nào làm giả thuyết yếu đi? |
| --- | --- | --- |
| H1: DNS sai | Đọc DNS config/câu trả lời từ đúng client; xem IP cURL thật sự chọn | Client dùng IP đã xác minh, DNS trả nhất quán với đối chứng, nhưng TCP vẫn thất bại |
| H2: routing/firewall chặn TCP | Đọc route, firewall log/counters; thử một TCP/443 có thời hạn | Handshake TCP hoàn thành tới đúng endpoint, từ đúng client/đường đi khi lỗi xảy ra |
| H3: lỗi TLS/chứng chỉ | Giữ stderr TLS, SNI, SAN, chain, trust store và thời gian hệ thống | TLS xác thực thành công trên đúng endpoint/client trong cùng điều kiện |
| H4: gateway/upstream quá thời hạn | Đọc request ID, upstream status và timeout trong log gateway/backend | Gateway không nhận request, hoặc lỗi xảy ra trước khi request HTTP đến gateway |

Không có phép thử nào “chứng minh toàn hệ thống khỏe” chỉ từ một lần thành công. Trong môi trường đa vùng, đa IP, anycast, CDN, NAT hoặc proxy, phải ghi rõ **đường đi được kiểm tra**.

Một bảng quyết định đơn giản:

~~~text
Có dữ liệu gốc và phạm vi rõ chưa?
    ├─ Chưa: ghi timestamp, lỗi, route/proxy/DNS, log đã có
    └─ Có:
         Phép thử đọc/đo nhỏ nào tách được nhiều giả thuyết nhất?
            ├─ Có: chọn 1 phép thử; đặt giới hạn; lưu kết quả
            └─ Không: xác định thiếu log/tín hiệu nào và chi phí thu
         ↓
         Bằng chứng đủ để kết luận trong phạm vi này chưa?
            ├─ Chưa: tiếp tục phép đo có mục tiêu, hoặc báo mức bất định
            └─ Có: đề xuất thay đổi nhỏ và cách kiểm chứng
~~~

Nếu sự cố ảnh hưởng nghiêm trọng, đội vận hành có thể cần **giảm thiểu khẩn cấp** trước khi có kết luận hoàn chỉnh. Vẫn ghi baseline tối thiểu và quyết định dựa trên tác động thực tế; tránh để yêu cầu “phải có đủ mọi log” trì hoãn hành động cần thiết.

## 6. Quy trình kiểm soát thay đổi: từ đề xuất đến xác minh

Khi bằng chứng ủng hộ một thay đổi, lập kế hoạch trước khi thao tác:

1. **Phát biểu giả thuyết cụ thể:** “Gateway dùng timeout upstream 5 giây nhưng backend đáp ứng thường trong 7 giây ở một luồng hợp lệ”; tránh “mạng chập chờn”.
2. **Xác định phạm vi nhỏ nhất:** một route, một upstream/canary, một hostname, một nhóm client hoặc một rule, nếu cấu trúc hệ thống hỗ trợ.
3. **Ghi cấu hình cũ và điều kiện trở lại:** giá trị timeout, DNS, ACL, route, phiên bản deploy; biết cách áp dụng lại.
4. **Chọn chỉ số đánh giá trước/sau:** tỷ lệ lỗi theo request ID, latency p95/p99, timeout, kết nối đang mở, CPU, queue, error rate và metric người dùng.
5. **Thiết lập cửa sổ quan sát và điều kiện dừng:** nếu lỗi tăng hoặc tài nguyên vượt ngưỡng vận hành thì rollback; không tiếp tục mở rộng một thay đổi đang gây hại.
6. **Chỉ thay một biến khi có thể:** ghi ai thay đổi, lúc nào, ở đâu và kết quả đo sau thay đổi theo **cùng điều kiện** như baseline.
7. **Phân biệt phục hồi với nguyên nhân gốc:** lỗi hết sau restart/scale chưa chứng minh restart là phương pháp sửa triệt để; có thể chỉ tạm giảm triệu chứng.

### Mẫu ghi nhận đề xuất thay đổi

~~~text
Quan sát trước thay đổi: [E1, E2, E3 và nguồn]
Giả thuyết đang kiểm chứng: ...
Mức chắc chắn/điểm chưa biết: ...
Phép thử ít tác động đã làm và kết quả: ...
Thay đổi đề xuất: [tham số/rule/target cụ thể]
Phạm vi và nguy cơ: ...
Cấu hình hiện tại đã lưu ở đâu: ...
Tiêu chí thành công: ...
Chỉ số cảnh báo và điều kiện dừng: ...
Rollback: [bước khôi phục phù hợp quy trình]
Người thực hiện và thời điểm UTC: ...
Quan sát sau thay đổi / so với baseline: ...
Kết luận hiện tại và việc điều tra còn lại: ...
~~~

Không ghi “đã xác định root cause” trước khi có chuỗi bằng chứng nối nguyên nhân, cơ chế và kết quả kiểm chứng.

## 7. Tình huống thực hành: ưu tiên đúng phép kiểm tra

### Tình huống A — Chỉ một nhóm máy báo “không phân giải được tên”

Thông tin ban đầu: các máy ở mạng văn phòng A không mở được `https://api.example.test/health`, văn phòng B mở được. Người xử lý đề xuất **đổi DNS toàn công ty**.

**Thứ tự hợp lý:**

1. Xác minh phạm vi bằng một vài báo cáo và kết quả kiểm tra có cùng thời gian, giữ nguyên lỗi gốc. Ghi rõ client, VPN/proxy, tên và phiên bản môi trường.
2. Trên máy A, **đọc** nameserver/hosts và truy vấn DNS một lần; so với máy B theo đúng DNS view nội bộ. Ghi NXDOMAIN/SERVFAIL/timeout hay câu trả lời A/AAAA, TTL nếu có.
3. Nếu A có IP trả về nhưng HTTPS vẫn lỗi, chuyển sang route/TCP/TLS/HTTP thay vì kết luận DNS. Nếu A hỏi resolver khác B, kiểm tra nguyên nhân khác cấu hình; chưa tự đổi trên diện rộng.
4. Chỉ khi chứng minh cấu hình resolver sai mới đề xuất sửa có phạm vi và kế hoạch rollback.

**Bằng chứng cần giữ:** resolver đã chọn, câu trả lời cùng timestamp, IP đích cURL dùng, mã lỗi, cấu hình trước và sau; tránh flush DNS trước khi đọc giá trị đang có.

### Tình huống B — Gateway thỉnh thoảng trả 504

Số liệu minh họa từ một lần gọi:

~~~text
client curl_exit=0
http=504
dns=0.020s tcp=0.045s tls=0.112s ttfb=10.081s total=10.084s
gateway upstream_status=504 upstream_response_time≈10.0s
~~~

**Quan sát hợp lệ:** client nhận HTTP 504 sau khoảng 10 giây; kết nối/TLS của lần thử hoàn tất nhanh; gateway có log chờ upstream gần 10 giây. **Chưa thể kết luận:** “firewall làm rớt gói” hoặc “tăng timeout chắc sẽ sửa hết”.

**Lộ trình ít tác động:** lấy request ID của các lần 504, xem log kết nối upstream, queue/backend latency, thời hạn gateway và phân bố latency theo endpoint. So sánh với request thành công. Nếu cần đo thêm, gửi **một** GET đọc an toàn cùng tuyến với timeout phù hợp và tránh retry tự động; không chạy load test trên hệ thống đang lỗi chỉ để đo.

**Thay đổi cần cân nhắc sau bằng chứng:** xử lý chậm/queue hoặc timeout không phù hợp với SLA. Tăng timeout có thể làm client chờ lâu hơn, giữ kết nối lâu hơn và không cứu client có deadline ngắn hơn gateway.

### Tình huống C — Sau thay chứng chỉ, một số client báo lỗi TLS

Thông tin ban đầu: mobile client cũ báo `certificate verify failed`, trình duyệt mới vẫn truy cập được.

**Ưu tiên:** giữ nguyên thông báo TLS và thời điểm triển khai; đọc cấu hình certificate chain/SAN và log gateway; kiểm tra thời gian hệ thống, SNI và trust store của **client bị ảnh hưởng**. Thử một handshake/HTTPS được phép, có xác thực TLS đúng cách. Tránh xóa/chỉnh trust store hoặc bật `--insecure` trên production như cách “khắc phục”.

**Giới hạn:** trình duyệt mới thành công chưa chứng minh mọi client có cùng trust store, TLS version và đường tới một load balancer backend. Đừng rollover chứng chỉ thêm lần nữa nếu chưa ghi chứng chỉ cũ, chuỗi đã trình bày và bản đồ các endpoint đang phục vụ.

### Tình huống D — “Restart hết lỗi, vậy chắc lỗi trong tiến trình”

Thông tin: sau restart API, tỷ lệ timeout giảm trong 15 phút rồi tăng lại.

**Quan sát:** hiện tượng phục hồi tạm thời sau một thao tác. **Giả thuyết cạnh tranh:** rò rỉ kết nối, hàng đợi tích tụ, phụ thuộc upstream chậm, cache bị làm mới hoặc lưu lượng biến động. **Bước tiếp:** thu connection pool, worker queue, số lượng socket, metric backend/upstream và request trace **trước lần restart tiếp theo** nếu hệ thống cho phép. Nếu phải restart để bảo vệ người dùng, ghi snapshot ngắn và theo dõi metric ngay sau đó; không coi restart là bằng chứng root cause.

## 8. Bài tập áp dụng và đáp án

### Bài 1 — Chọn hành động đầu tiên

Một dịch vụ HTTPS có 30% request thất bại trong 10 phút; nhóm vận hành đề xuất bốn hành động:

- A. Restart tất cả API instance.
- B. Tăng retry từ 1 lên 10 trên client.
- C. Đọc request ID, phân bố error code và log gateway/backend theo thời gian.
- D. Tắt xác minh chứng chỉ TLS.

**Đáp án:** chọn **C** để định vị lỗi với ít tác động nhất. A làm mất tín hiệu trạng thái trong bộ nhớ, B có thể khuếch đại tải và D làm giảm an toàn kết nối. Nếu mức độ ảnh hưởng yêu cầu phục hồi ngay, giảm thiểu khẩn cấp được xem xét song song nhưng vẫn cần snapshot tối thiểu, điều kiện dừng và người chịu trách nhiệm.

### Bài 2 — Một phép thử báo DNS tốt, có đủ chưa?

`nslookup api.example.test` trả địa chỉ nhưng `curl` báo `Could not resolve host` từ cùng máy. Bạn có thể kết luận cURL sai hay máy chủ đã down không?

**Đáp án:** chưa. Hai công cụ có thể khác cách lấy resolver, proxy, search suffix, cache hoặc xử lý IPv4/IPv6. Lưu nguyên văn đầu ra của cả hai, xác nhận tên/port/URL được truyền, cấu hình DNS/proxy mà cURL thực dùng, rồi thử lại một lần có kiểm soát. Không vội đổi DNS hoặc xóa cache.

### Bài 3 — Chọn bằng chứng trước khi đổi timeout

Client ngắt sau 5 giây, gateway có upstream timeout 10 giây, backend trả thành công sau 8 giây. Đồng nghiệp đề xuất nâng timeout gateway từ 10 lên 20 giây.

**Đáp án:** thay đổi này **không giải quyết trực tiếp** deadline 5 giây của client: dù gateway đợi 20 giây, client có thể đã rời kết nối. Cần đối chiếu cùng request ID và thời gian của ba tầng; xác định SLA, deadline nào có hiệu lực, nguyên nhân backend mất 8 giây và tác động của retry/tải. Chỉ quyết định thay đổi khi có phân tích kết nối và chỉ số đánh giá.

### Bài 4 — Chứng minh sau một thay đổi

Bạn đổi một DNS resolver ở nhóm canary, các lần thử HTTPS đều thành công. Được nói gì?

**Đáp án:** “Các lần thử từ nhóm canary với cấu hình mới thành công trong khoảng kiểm tra; đây là bằng chứng ủng hộ giả thuyết liên quan resolver.” Muốn khẳng định nguyên nhân gốc, cần giữ dữ liệu DNS trước đó, biết hostname/IP đã dùng, so sánh điều kiện canary với nhóm lỗi, theo dõi đủ chu kỳ và loại trừ những thay đổi đồng thời. Thành công ở canary không tự chứng minh mọi nhóm đã phục hồi.

## 9. Danh sách kiểm khi bàn giao sự cố

- [ ] Đã lưu **thông báo lỗi nguyên văn** và phân biệt exit code, HTTP status, thời gian đo và timeout cấu hình.
- [ ] Đã ghi **thời gian UTC, điểm đo, đường đi, hostname/IP/port, request ID** và phạm vi người dùng thực sự bị ảnh hưởng.
- [ ] Đã thu baseline log/metric/cấu hình còn tồn tại trước khi restart, đổi DNS, sửa route/ACL, tăng timeout hay flush cache.
- [ ] Mỗi phép thử có câu hỏi rõ ràng, giới hạn số request/gói, endpoint được phép và điều kiện dừng.
- [ ] Đã bắt đầu bằng **đọc dữ liệu có sẵn** và **một phép thử nhỏ có mục tiêu**, mở rộng chỉ khi cần.
- [ ] Đã ghi giới hạn của từng công cụ, nhất là ping, traceroute, DNS lookup, TCP probe, TLS và HTTP.
- [ ] Đã tránh retry hàng loạt, load test không có kế hoạch, bật debug toàn cục hoặc thu pcap không giới hạn trong sự cố.
- [ ] Trước thay đổi, đã ghi trạng thái cũ, phạm vi áp dụng, tiêu chí thành công, điều kiện rollback và cách đối chiếu trước/sau.
- [ ] Đã bảo vệ và che dữ liệu nhạy cảm trong log, command, screenshot và gói tin.
- [ ] Kết luận cuối cùng chỉ mạnh tương xứng với bằng chứng; **phục hồi triệu chứng** được ghi tách biệt với **nguyên nhân gốc đã xác nhận**.

**Thông điệp cốt lõi:** một phép kiểm tra tốt tạo ra bằng chứng giúp thu hẹp nguyên nhân, trong khi vẫn bảo toàn trạng thái đang điều tra. Mỗi thay đổi cần trả lời được: *Vì sao phải đổi? Điều gì sẽ chứng minh nó có tác dụng? Và nếu không đúng, làm sao đưa hệ thống về trạng thái trước đó?*

