# Kiểm tra cùng endpoint từ nhiều vị trí có ý nghĩa

Trong **NETWORK_TROUBLESHOOTING**, mục tiêu của việc kiểm tra mạng là xác định **lỗi xuất hiện ở đâu và dưới điều kiện nào**, từ đó tìm nguyên nhân bằng số đo, gói tin và log. Thay đổi DNS, firewall hay route theo phỏng đoán khi chưa xác định phạm vi ảnh hưởng có thể che mất bằng chứng. Một kỹ thuật quan trọng thuộc chương **Quy trình khoanh vùng** là thực hiện **cùng một yêu cầu đến cùng endpoint từ các vị trí được chọn có chủ đích**.

Ví dụ, yêu cầu `GET https://api.demo.example/health` thất bại từ máy đang dùng VPN nhưng thành công từ một máy trong văn phòng. So sánh hai kết quả giúp hình thành giả thuyết về khác biệt giữa đường VPN và đường văn phòng. Để kết luận chính xác hơn, ta cần xác nhận các phép thử có cùng hostname, cổng, đường phân giải DNS và điều kiện TLS/HTTP hay không; sau đó đặt thêm điểm đo tại ranh giới liên quan.

**Lưu ý về ví dụ:** `api.demo.example` là hostname minh họa; `198.51.100.20` và `198.51.100.21` thuộc dải địa chỉ TEST-NET được dành cho tài liệu, **không phải server thực tế**. Thay chúng bằng endpoint mà bạn được phép kiểm tra. Không chạy thử nghiệm gây tải cao trên hệ thống sản xuất.

## 1. Mục tiêu học tập

Hoàn thành bài này, bạn có thể:

1. Chọn số lượng nhỏ các **điểm quan sát có ý nghĩa** (vantage point) dựa trên đường đi của lưu lượng, phạm vi ảnh hưởng và ranh giới mạng nghi ngờ.
2. Thiết kế phép thử cùng URL/host/method/path nhưng có kiểm soát các khác biệt về DNS, IP, proxy, IPv4/IPv6, VPN, TLS và xác thực.
3. Lập bảng kết quả có timestamp, điểm phát sinh, IP nguồn/đích, DNS, trạng thái TCP/TLS/HTTP và độ trễ để so sánh.
4. Dùng thành công/thất bại tại các điểm đo để **thu hẹp đoạn đường nghi vấn**, thay vì khẳng định nguyên nhân chỉ từ một phép thử.
5. Biết khi nào chuyển từ lệnh kiểm tra đơn giản sang log gateway/backend và bắt gói tin ở hai phía của cùng ranh giới.
6. Bàn giao kết luận có bằng chứng, mức độ chắc chắn, giới hạn suy luận và phép đo xác nhận sau xử lý.

## 2. “Cùng endpoint” nghĩa là gì?

**Endpoint ứng dụng** thường được mô tả bằng `scheme://hostname:port/path?query` cùng HTTP method và các header/điều kiện xác thực liên quan. Nhưng **cùng một URL chưa chắc tới cùng IP hoặc đi qua cùng hạ tầng**.

Hãy phân biệt ba mức kiểm tra:

| Mức so sánh | Giữ nguyên | Có thể khác nhau | Mục đích |
| --- | --- | --- | --- |
| **Cùng yêu cầu logic** | URL, method, path, tham số, điều kiện ứng dụng | IP DNS trả về, CDN/LB, proxy, giao thức IP, tuyến, backend được chọn | So sánh trải nghiệm thực của người dùng ở các mạng |
| **Cùng đích mạng được chọn** | Yêu cầu logic **và IP đích/port cụ thể** khi có thể | IP nguồn, NAT, route, ACL, gateway, trạng thái phiên | Tách yếu tố DNS/LB khỏi yếu tố đường truyền hoặc chính sách |
| **Cùng thành phần nội bộ được kiểm tra trực tiếp** | Host/SNI hoặc tiêu chí routing đã cấu hình thích hợp; tác vụ tương đương | Bỏ qua một số hop, chấm dứt TLS ở thành phần khác, route khác | Khoanh vùng một proxy, ingress, load balancer hoặc backend |

Ở mức thứ ba, phép thử **không còn hoàn toàn tương đương** với đường đi ngoài thực tế: gọi thẳng backend có thể bỏ qua TLS termination, xác thực, WAF, cache hoặc routing tại ingress. Luôn ghi rõ chặng nào đã bị bỏ qua.

### Những biến dễ làm sai phép so sánh

| Biến | Ví dụ khác biệt giữa hai máy | Cách kiểm soát hoặc ghi nhận |
| --- | --- | --- |
| DNS | VPN dùng split DNS, văn phòng dùng resolver khác; A/AAAA khác | Ghi resolver, câu trả lời A/AAAA, TTL, thời điểm, cache nếu liên quan |
| IP version | Máy A dùng IPv6, máy B dùng IPv4 | Ghi `remote_ip`; thử `curl -4`/`curl -6` khi cần |
| Proxy | Client A dùng HTTP proxy, client B kết nối trực tiếp | Ghi proxy/PAC; đọc log proxy, lưu ý đích TCP thực có thể là proxy |
| VPN, VLAN, NAT | Hai máy cùng URL nhưng ra Internet bằng IP NAT khác | Ghi interface, IP nguồn nội bộ, IP egress NAT nếu xác định được, route |
| TLS | SNI, CA tin cậy, giờ máy, phiên bản TLS hoặc ALPN khác | Giữ hostname, xem lỗi chứng chỉ, ghi HTTP version/ALPN nếu có |
| HTTP | Method, Authorization, cookie, Host, redirect khác | Cùng request phù hợp, cùng quyền; không lộ token trong tài liệu/log |
| Trạng thái ứng dụng | Cache, sticky session, rate limit, shard hoặc backend thay đổi | Thử ở cửa sổ thời gian gần nhau; đối chiếu request ID/backend |
| Thiết lập công cụ | Timeout 2 giây ở A, 30 giây ở B; A tự theo redirect | Dùng cùng `--connect-timeout`, `--max-time`, chính sách redirect |

**Nguyên tắc:** giữ các điều kiện càng giống nhau càng tốt và **chủ động ghi những yếu tố không giữ được**. Một kết quả khác nhau chỉ gợi ý nơi nên điều tra; nó chưa tự chứng minh hop nào làm mất gói.

## 3. Chọn điểm đo theo ranh giới có thể gây lỗi

Một điểm đo hữu ích trả lời một câu hỏi cụ thể. Không cần chạy hàng chục điểm trên Internet; chọn điểm gần người dùng bị ảnh hưởng và điểm đối chứng, sau đó bổ sung những điểm nằm hai phía ranh giới nghi ngờ.

| Vị trí đo | Câu hỏi chính | Ý nghĩa khi so sánh |
| --- | --- | --- |
| **A. Máy người dùng bị lỗi** | Lỗi có tái hiện đúng với URL, thời điểm và điều kiện ban đầu không? | Là dữ liệu nền, không bỏ qua client, proxy và VPN |
| **B. Máy khác trong cùng mạng/VPN** | Lỗi theo **một máy** hay theo **nhóm nguồn**? | Nếu B tốt còn A lỗi, ưu tiên sự khác biệt cục bộ; vẫn kiểm tra IP nguồn/policy |
| **C. Máy ở mạng đối chứng** (văn phòng, mạng khác được phép) | Lỗi có phụ thuộc đường ra/địa điểm không? | Nếu A và B lỗi, C tốt, ưu tiên chặng mạng hoặc chính sách khác nhau |
| **D. Máy kiểm tra ở phía sau VPN/egress/proxy** | Khi vượt ranh giới này, lỗi còn tái hiện không? | Thu hẹp sự cố về phía trước/sau điểm đặt probe nếu điều kiện đủ tương đương |
| **E. Tại ingress/LB/API gateway** | Request có đến edge, được route tới upstream nào, có timeout/deny không? | Liên kết hành vi mạng và log L7; có thể phân biệt edge với backend |
| **F. Từ subnet của backend và ngay trên backend** | Dịch vụ có lắng nghe và phản hồi từ phía trong không? | Kiểm tra phần sau ingress, nhưng không thay thế kiểm thử đường người dùng |

Một topology mẫu:

```mermaid
flowchart LR
    A[Client A: có lỗi] --> V[VPN / NAT egress]
    B[Client B: cùng VPN] --> V
    C[Client C: văn phòng] --> O[Office egress]
    V --> E[Edge / Firewall]
    O --> E
    E --> G[Ingress / API Gateway]
    G --> S[Backend / Service]
    D[Probe sau VPN] --> E
```

Các điểm đo giúp trả lời những câu hỏi khác nhau:

- **A lỗi, B tốt**: so IP nguồn, DNS, proxy, route, VPN profile, firewall cục bộ, phiên bản client; chưa khẳng định lỗi nằm tại máy A vì chính sách trên mạng vẫn có thể áp dụng riêng cho A.
- **A và B lỗi, C tốt**: nghi ngờ khác biệt theo nguồn, VPN, NAT, tuyến, ACL hoặc phân phối backend; đối chiếu các đường đi và log theo nguồn.
- **A, B, C cùng lỗi**: ưu tiên thành phần chung như endpoint đích, public edge, ingress, backend hoặc nhà cung cấp DNS chung; vẫn xác nhận thực sự cùng đích.
- **Điểm D kiểm tra thành công nhưng A thất bại**: xem chặng từ A đến D, **nếu** D dùng cùng đường/phương thức kết nối tới đích còn lại. Thành công của D chưa chứng minh upstream của A hoàn toàn giống D.
- **Gateway thấy request và trả `504`, backend không có request tương ứng**: khoanh vùng đường gateway → upstream, cách gateway chọn backend hoặc timeout trước khi ứng dụng ghi log; phải xác nhận correlation ID và cơ chế ghi log.

### Phương pháp tối thiểu: 2 × 2

Nếu có hai **nguồn** (mạng bị ảnh hưởng/mạng đối chứng) và hai **đích** (endpoint lỗi/endpoint đối chứng có chức năng tương đương), thử bốn tổ hợp giúp kiểm tra lỗi có đặc hiệu theo nguồn hoặc theo dịch vụ không:

| | Endpoint đang lỗi | Endpoint đối chứng |
| --- | --- | --- |
| Nguồn bị ảnh hưởng | Thất bại | Thành công |
| Nguồn đối chứng | Thành công | Thành công |

Trong ví dụ giả định này, lỗi phụ thuộc vào **cặp nguồn–đích**, không phải “toàn bộ Internet bị mất”. Nhưng endpoint đối chứng cần được hiểu đúng: nó có thể dùng đường mạng/backend khác, nên phép thử chỉ khoanh vùng giả thuyết chứ không chứng minh một ACL cụ thể đã sai.

## 4. Chuẩn bị một phép thử có thể so sánh

Trước khi chạy lệnh, ghi một **hồ sơ phép thử** chung:

1. **Thời gian:** bắt đầu/kết thúc, múi giờ (ví dụ `2026-12-08T09:20:00+07:00`), các điểm đo chạy gần nhau để giảm nhiễu do triển khai hoặc thay đổi DNS.
2. **Yêu cầu:** hostname, scheme, port, method, path/query, header bắt buộc, quyền truy cập, redirect có được theo hay không, timeout được thống nhất. Chỉ dùng endpoint đọc dữ liệu khi điều tra.
3. **Nguồn:** tên điểm đo, mạng/VPN/VLAN, IP nguồn được chọn, egress NAT nếu thấy từ log, proxy, route; không tự suy egress IP từ IP nội bộ.
4. **Đích thực tế:** DNS server, bản ghi A/AAAA, `remote_ip`, `remote_port` nếu công cụ có, TCP/TLS peer và upstream mà proxy/gateway chọn (từ log).
5. **Kết quả:** mã thoát của lệnh, lỗi văn bản nguyên gốc, trạng thái TCP/TLS/HTTP, HTTP version, header cần thiết, các mốc thời gian, request ID.
6. **Đối chứng:** endpoint hoặc máy nào đang hoạt động, tại sao chọn làm chuẩn, những biến vẫn chưa giống nhau.

Đồng bộ thời gian giữa máy đo, proxy và backend. Tài liệu chẩn đoán nên dùng ISO 8601 có offset hoặc UTC để tránh nhầm thời điểm khi so nhiều hệ thống.

**Giới hạn về quyền và dữ liệu:** chỉ kiểm tra những endpoint và máy được phép. Không gửi hàng loạt request, không tắt firewall/VPN để “thử cho nhanh”, không đăng token/cookie/chứng chỉ riêng hay nội dung pcap nhạy cảm vào ticket công khai. Khi chụp kết quả HTTP, loại bỏ Authorization, Cookie, Set-Cookie và thông tin khách hàng trước khi chia sẻ.

## 5. Bộ phép đo nền dùng lặp lại ở các vị trí

Các lệnh trong phần này là **mẫu thực hành**, không được thực thi trên máy thật trong bài học. Hãy thay hostname/IP, interface và URL theo hệ thống được phân quyền.

### 5.1. Xác nhận DNS và địa chỉ nguồn

Trên Linux (có công cụ `ip`, `dig`; một số bản phân phối cần cài `dig`):

```bash
# Ở mỗi điểm đo, ghi lại cả A và AAAA
dig api.demo.example A +noall +answer
dig api.demo.example AAAA +noall +answer

# DNS resolver hệ thống nếu dùng systemd-resolved
resolvectl status

# Đường và địa chỉ nguồn dự kiến tới một IP đích đã xác nhận
ip route get 198.51.100.20
```

Trên Windows PowerShell:

```powershell
Get-DnsClientServerAddress
Resolve-DnsName api.demo.example -Type A
Resolve-DnsName api.demo.example -Type AAAA
Get-NetIPConfiguration
Test-NetConnection 198.51.100.20 -InformationLevel Detailed
```

Ghi kết quả cho **từng vị trí đo**, không chỉ chụp kết quả của client bị lỗi. `ip route get` thể hiện quyết định định tuyến cục bộ, **không chứng minh gói đã tới server**. `Test-NetConnection` có phần kiểm tra cơ bản và thông tin route tùy tham số/phiên bản, nhưng ping/ICMP có thể bị chặn. Nếu có proxy HTTP, TCP thực tế của ứng dụng có thể đi đến **proxy**.

### 5.2. Dùng cùng phép gọi HTTP và cùng giới hạn thời gian

Trên Linux/macOS (có `curl`):

```bash
curl -sS -D - -o /dev/null \
  --connect-timeout 3 --max-time 12 \
  -w '\nlocal_ip=%{local_ip} remote_ip=%{remote_ip} http=%{http_code} version=%{http_version} dns=%{time_namelookup}s connect=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://api.demo.example/health'
```

Trên Windows PowerShell, dùng `curl.exe` (để tránh alias của Windows PowerShell cũ); `-o NUL` tương ứng bỏ phần body ở Windows:

```powershell
curl.exe -sS -D - -o NUL --connect-timeout 3 --max-time 12 -w 'local_ip=%{local_ip} remote_ip=%{remote_ip} http=%{http_code} version=%{http_version} dns=%{time_namelookup}s connect=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' 'https://api.demo.example/health'
```

**Cách đọc:** các biến `time_namelookup`, `time_connect`, `time_appconnect`, `time_starttransfer` và `time_total` là **thời điểm tích lũy kể từ lúc curl bắt đầu**. Chúng không phải từng khoảng thời gian độc lập. Nếu cần ước lượng thời gian riêng của một pha, lấy hiệu giữa các mốc thích hợp và xét tác động cache, kết nối tái sử dụng hoặc proxy. Mã `http=000` có thể xuất hiện khi chưa nhận được phản hồi HTTP; đọc thêm lỗi và mã thoát của `curl`.

Với Linux/macOS, kiểm tra mã thoát ngay sau lệnh:

```bash
echo "$?"
```

Với Windows PowerShell:

```powershell
$LASTEXITCODE
```

Đừng chỉ so HTTP status. `curl` có thể nhận HTTP `503` rồi trả mã thoát `0` nếu không bật chế độ xem HTTP status là lỗi. Ngược lại, timeout có thể không trả HTTP response. Cần ghi **cả mã HTTP và lỗi vận chuyển**.

Để xem bước kết nối chi tiết hơn trong một mẫu được phép, dùng `curl -v` hoặc `curl.exe -v` rồi **ẩn thông tin nhạy cảm** trước khi chia sẻ. Không mặc định dùng `-L` để theo redirect vì điểm cuối sau redirect có thể là hostname/port khác; ghi phản hồi `3xx` và `Location` trước.

### 5.3. Kiểm tra TCP mà không nhầm với HTTP

Trên Windows:

```powershell
Test-NetConnection api.demo.example -Port 443
```

Trên Linux nếu đã cài netcat hỗ trợ tham số tương ứng:

```bash
nc -vz -w 3 api.demo.example 443
```

Kết nối TCP/443 thành công chỉ chứng minh có thể thiết lập TCP đến cổng đã chọn. Nó chưa khẳng định **TLS**, **HTTP** hay **nghiệp vụ** thành công. `Connection refused` có thể đến từ server hoặc middlebox; timeout có thể do mất gói theo một trong hai chiều, lọc hoặc tải. Dùng pcap/log để phân biệt khi cần.

### 5.4. Tách hiệu ứng DNS hoặc IPv4/IPv6 có chủ đích

Nếu nghi DNS trả IP khác nhau, với HTTPS trực tiếp có thể giữ **hostname trong URL/Host/SNI** nhưng chỉ định IP thử:

```bash
curl -v --connect-timeout 3 --max-time 12 \
  --resolve api.demo.example:443:198.51.100.20 \
  'https://api.demo.example/health'

# Chỉ thử IP thứ hai nếu đó là đích hợp lệ của cùng dịch vụ
curl -v --connect-timeout 3 --max-time 12 \
  --resolve api.demo.example:443:198.51.100.21 \
  'https://api.demo.example/health'
```

`--resolve` tạo một ánh xạ tạm trong curl cho hostname:port; **không thay DNS toàn máy**. SNI và xác minh hostname vẫn dựa trên tên trong URL. Với một số cấu hình proxy, `--resolve` không tác động như mong đợi lên IP upstream thực sự; quan sát `curl -v` và log proxy để xác nhận peer. IP thứ hai phải là backend/edge được phép kiểm tra, không tự thử những địa chỉ bất kỳ.

Khi cả A lẫn AAAA tồn tại và ứng dụng hỗ trợ, so sánh:

```bash
curl -4 -sS -o /dev/null -w 'ipv4_remote=%{remote_ip} total=%{time_total}s http=%{http_code}\n' \
  --connect-timeout 3 --max-time 12 'https://api.demo.example/health'

curl -6 -sS -o /dev/null -w 'ipv6_remote=%{remote_ip} total=%{time_total}s http=%{http_code}\n' \
  --connect-timeout 3 --max-time 12 'https://api.demo.example/health'
```

`-4` và `-6` ép chọn họ địa chỉ. Nếu dịch vụ không công bố AAAA hoặc môi trường không hỗ trợ IPv6, lần thử IPv6 thất bại là kết quả dự kiến, không tự chứng minh có lỗi. Đối với HTTP/3, lưu lượng có thể đi qua QUIC trên UDP/443; phép thử TCP/443 không phản ánh toàn bộ đường HTTP/3.

## 6. Bảng so sánh: dữ kiện nào thực sự thu hẹp phạm vi?

**Tình huống giả định:** hai client đang dùng cùng VPN đều timeout khi truy cập `GET https://api.demo.example/health`; một client ở mạng văn phòng truy cập bình thường. Các phép thử đều dùng HTTP/1.1 hoặc HTTP/2 qua TCP/443, timeout 12 giây, cùng credential hợp lệ và cùng URL. DNS trên cả ba điểm đo trả `198.51.100.20`.

| Điểm đo và thời điểm | DNS / peer | TCP → TLS → HTTP | Kết quả | Kết luận có cơ sở |
| --- | --- | --- | --- | --- |
| A: laptop VPN, 09:20 ICT | A `198.51.100.20` | TCP timeout; chưa tới TLS/HTTP | Không có HTTP status | Lỗi biểu hiện trước TLS/HTTP ở vị trí A |
| B: laptop khác cùng VPN, 09:21 ICT | A `198.51.100.20` | TCP timeout; chưa tới TLS/HTTP | Không có HTTP status | Lỗi không chỉ riêng cấu hình trình duyệt ở A |
| C: laptop văn phòng, 09:21 ICT | A `198.51.100.20` | TCP OK, TLS OK, HTTP `200` | Tổng `0,18s` | Dịch vụ phục vụ được ít nhất nguồn C tại thời điểm đó |
| D: probe được phép ở mạng sau VPN egress, 09:22 ICT | A `198.51.100.20` | TCP timeout | Không có HTTP status | Tăng nghi vấn đoạn egress → edge hoặc chính sách theo nguồn |

Đây là dữ liệu **minh họa**, không phải đo đạc thực tế. Từ bảng trên ta **chưa được** khẳng định firewall đích chặn VPN, dù nhận định đó nghe có vẻ hợp lý. Phải loại trừ DNS cache khác, đường NAT/chính sách, route, proxy, IP thực sự kết nối và thời điểm sự cố. Sau khi xác nhận A/B/D trực tiếp dùng IP đích như trên, bước tiếp theo nên là tra log ACL/firewall phía đích theo IP egress của VPN và thời gian đo, hoặc bắt SYN tại hai phía ranh giới nghi ngờ.

### Một kết quả bổ sung làm thay đổi độ chắc chắn

Giả sử log firewall ở phía edge ghi rõ rule từ chối SYN TCP/443 từ IP NAT của VPN đến `198.51.100.20`, đúng timestamp và tuple của các lần thử A/B/D; phía server không thấy SYN tương ứng. Khi đó có bằng chứng cụ thể về **điểm lọc**. Người quản trị có thể kiểm tra vì sao chính sách được áp dụng và thực hiện thay đổi được cho phép. Sau thay đổi, phải lặp lại cùng phép thử từ A, B và C, xác nhận kết nối TCP, TLS và HTTP, rồi đối chiếu log deny không còn xuất hiện với luồng tương ứng.

Nếu log chỉ ghi “TCP timeout” ở client mà không có log từ thiết bị trung gian, kết luận phù hợp là **“TCP/443 đến IP đã chọn timeout từ nhóm nguồn VPN; nguyên nhân trên đường đi hoặc chiều trả lời chưa được xác định”**.

## 7. Dùng kết quả tại các điểm đo để đặt giả thuyết

Mỗi khi một phép thử đổi từ thất bại sang thành công giữa hai điểm đo, hãy xác định **điểm khác biệt nhỏ nhất đã được xác nhận**:

```mermaid
flowchart TD
    A[Tái hiện lỗi ở client bị ảnh hưởng] --> B[Thử từ máy khác cùng mạng/VPN]
    B --> C{Máy cùng mạng có lỗi?}
    C -->|Không| D[So cấu hình client, IP nguồn, DNS, proxy, firewall cục bộ]
    C -->|Có| E[Thử từ mạng đối chứng]
    E --> F{Mạng đối chứng có lỗi?}
    F -->|Không| G[So DNS/IP peer, route, NAT, ACL, VPN egress]
    F -->|Có| H[Kiểm tra edge/ingress/backend hoặc phụ thuộc chung]
    D --> I[Xác nhận giả thuyết bằng log hoặc pcap khi cần]
    G --> I
    H --> I
    I --> J[Kiểm tra lại cùng điều kiện và ghi kết luận]
```

### Các mẫu phân biệt thường gặp

| Mẫu kết quả | Nhận định ưu tiên | Phép thử tiếp theo |
| --- | --- | --- |
| Chỉ một client lỗi, máy cùng subnet tốt | IP/route/proxy/VPN profile, TLS trust, policy theo user hoặc IP nguồn | So cấu hình và peer thực tế; thay một biến có kiểm soát |
| Một subnet/VPN lỗi, mạng khác tốt | Khác egress NAT, route chiều đi/về, ACL, split DNS hoặc backend theo vùng | So DNS A/AAAA, IP nguồn/NAT, route; log firewall, egress và LB |
| Tất cả nguồn tới cùng IP đều TCP timeout | Đường vào, listener, firewall chung hoặc đích không phản hồi | Kiểm tra tại edge và server; xác minh SYN/SYN-ACK |
| TCP/TLS OK mọi nơi, một nguồn HTTP `403` | Policy truy cập, WAF, token, quyền, header hoặc IP allowlist | So request, user claims, policy log và request ID |
| TCP/TLS OK, HTTP `502/504` theo một nguồn | Gateway/backend pool được chọn theo nguồn, routing, upstream timeout | Xem gateway/access log và upstream service riêng |
| Chỉ IPv6 lỗi | AAAA/route IPv6, ACL IPv6, listener IPv6 hoặc đường IPv6 | So `curl -4` và `curl -6`, pcap IPv6, route v6 |
| Chỉ chậm ở giờ cao điểm | Queue, tải, backend, rate limit, loss hay đường khác theo thời điểm | So TTFB và tổng thời gian, utilization, log, RTT/retransmission |

Hãy tránh suy luận “máy A tốt nên server chắc chắn khỏe”. Một backend có thể phục vụ client A nhưng từ chối client B vì policy, rate limit hoặc affinity. Cũng không suy luận “ping thất bại” là endpoint HTTPS hỏng: nhiều thiết bị chặn ICMP nhưng vẫn mở TCP/443.

## 8. Đặt điểm quan sát ở hai phía khi cần bắt gói tin

Khi kiểm tra ở nhiều vị trí vẫn không phân biệt được **SYN mất chiều đi** hay **SYN-ACK mất chiều về**, chọn cặp điểm đo nằm hai phía của cùng ranh giới. Bắt đúng khoảng thời gian, cùng IP/port, rồi đối chiếu cả hai chiều.

Một phiên TCP/443 thông thường:

```mermaid
sequenceDiagram
    participant C as Client / điểm đo gần nguồn
    participant F as Gateway / firewall
    participant S as Server / điểm đo gần đích
    C->>F: SYN
    F->>S: SYN (nếu được chuyển tiếp)
    S-->>F: SYN, ACK
    F-->>C: SYN, ACK (nếu được chuyển tiếp)
    C->>S: ACK qua đường mạng
    Note over C,S: Sau TCP là TLS và yêu cầu HTTP (khi dùng HTTPS trên TCP)
```

Ví dụ trên Linux với giao diện **đã được xác định** và quyền bắt gói thích hợp:

```bash
# Thay eth0 bằng interface tại điểm bắt, ví dụ tunnel VPN nếu cần.
# Bắt ngắn trong lúc tái hiện đúng một luồng đến IP minh họa.
sudo tcpdump -i eth0 -nn -s 0 -w probe-vpn-to-edge.pcap \
  'host 198.51.100.20 and tcp port 443'
```

Lưu ý bộ lọc trên có thể bỏ mất gói cần đối chiếu nếu NAT đổi IP/port, có nhiều địa chỉ đích, hoặc ở phía proxy TCP peer khác với endpoint gốc. Xác định tuple thật tại **từng điểm đo** (IP nguồn, IP đích, cổng, giao thức) và dùng bộ lọc phù hợp. Trên một số hệ thống offload, pcap ở máy có thể phản ánh cách hệ điều hành xử lý khác gói trên dây; bản bắt cũng có thể mất gói tại chính máy đo.

Trong Wireshark, một số display filter:

```text
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.flags.syn == 1 && tcp.flags.ack == 1
tcp.flags.reset == 1
tcp.analysis.retransmission
ip.addr == 198.51.100.20 && tcp.port == 443
dns
tls.handshake
```

Đây là **display filter**, khác cú pháp capture filter trong `tcpdump`. Một chuỗi SYN retransmission tại client chỉ chứng minh client **không nhận được phản hồi phù hợp trong hạn**, chưa chứng minh server không nhận SYN. Đối chiếu:

| Tại client | Tại server | Điều có thể suy ra | Bằng chứng còn cần |
| --- | --- | --- | --- |
| SYN gửi lại, không thấy SYN-ACK | Không thấy SYN | Đường đi tới server hoặc một điểm lọc trước server cần điều tra | Log thiết bị trung gian, route/NAT và điểm bắt trước server |
| SYN gửi lại, không thấy SYN-ACK | Nhận SYN và gửi SYN-ACK | Nghi lỗi chiều trả lời, NAT trạng thái, asymmetric routing hoặc điểm lọc giữa hai phía | Pcap gateway và route chiều về |
| Handshake TCP đầy đủ | Handshake đầy đủ, nhưng ứng dụng không đáp ứng | TCP đã hình thành; nghi TLS/app/backend hoặc request chưa đến ứng dụng | TLS alert nếu nhìn thấy, log gateway/backend và request ID |
| Client nhận RST | Server không ghi nhận RST gửi đi | Có thể là middlebox hoặc khác biệt vị trí bắt | So pcap hai phía, TTL/seq/ack và log policy; không suy nguồn RST từ một gói |

Đối với HTTPS, pcap thường cho biết chiều, timestamp, handshake, độ trễ và retransmission; payload HTTP thường được mã hóa trong TLS. HTTP/3 dùng QUIC trên UDP/443 và cần phân tích theo cơ chế QUIC, không thể áp dụng trực tiếp sơ đồ bắt tay TCP.

## 9. Đối chiếu với log để vượt qua giới hạn của phép thử mạng

Một phép gọi từ client có thể trả `502`, `503`, `504` nhưng không chỉ ra upstream thực tế. Hãy đặt câu hỏi tương ứng với **điểm quan sát**:

| Điểm ghi log | Trường nên tìm | Điều muốn xác nhận |
| --- | --- | --- |
| Client | timestamp, URL, method, error, remote IP, thời gian DNS/TCP/TLS/TTFB | Request nào lỗi và lỗi ở pha nào |
| VPN/NAT/firewall | IP nguồn trước/sau NAT, IP đích, port, rule/action, byte/packet counter, timestamp | Gói nào được cho qua/chặn, dùng đường nào |
| CDN/LB/WAF/ingress | client/forwarded IP đáng tin cậy, hostname, SNI, host, request ID, status, upstream, upstream_time | Request có tới edge, chọn upstream nào, chính sách nào tác động |
| Service mesh/API gateway | service đích, upstream cluster, retry, reset/timeout reason, status | Lỗi từ gateway hay phụ thuộc phía sau |
| Backend | request ID, route, thời gian xử lý, lỗi phụ thuộc, HTTP status, instance | Ứng dụng có nhận request và xử lý ra sao |

Nếu ứng dụng hỗ trợ correlation ID, ghi lại ID do server/gateway trả về. Có thể gửi một header chẩn đoán **duy nhất** trong môi trường cho phép, nhưng đừng giả định mọi proxy hoặc backend sẽ chuyển tiếp nó:

```bash
curl -v --connect-timeout 3 --max-time 12 \
  -H 'X-Diagnostic-Request-ID: diag-vpn-20261208-0920' \
  'https://api.demo.example/health'
```

Header tự tạo không thay thế request ID của hệ thống. Hãy hỏi người phụ trách log xem trường nào thực sự được ghi nhận và đi qua các hop. Khi có load balancer, CDN hoặc proxy, nguồn IP mà backend nhìn thấy có thể là proxy, còn địa chỉ client gốc (nếu được truyền) nằm trong metadata/header do **thành phần tin cậy** thiết lập. Không tin `X-Forwarded-For` từ request công cộng nếu chưa rõ ranh giới tin cậy.

### Nếu không đọc được log của một hop

Không “bù” bằng cách đoán. Ghi trạng thái `CHƯA CÓ BẰNG CHỨNG`, vị trí cần thêm phép đo, thời điểm tái hiện và giá trị tuple/request ID để người quản trị có quyền kiểm tra. Người có quyền quan sát ở hop đó sẽ xác nhận, sau đó mới cập nhật kết luận.

## 10. Sai lầm thường gặp và cách sửa

1. **Dùng “cùng URL” để khẳng định “cùng server”.** Cần ghi DNS, IP peer và route/proxy; CDN hoặc load balancer có thể chọn IP/backend khác.
2. **Chỉ thử từ hai mạng bất kỳ.** Chọn mạng đối chứng có mục đích; đặt điểm đo hai phía ranh giới nghi vấn thay vì tăng số lượng điểm không liên quan.
3. **Một lần lỗi, một lần tốt rồi chốt kết luận.** Lỗi gián đoạn yêu cầu lặp lại với số lần vừa đủ, timestamp và điều kiện tương ứng. Tránh phép thử tải gây tác động.
4. **Thay nhiều biến đồng thời.** Đổi DNS, VPN và proxy cùng lúc phá khả năng phân biệt nguyên nhân. Thay một yếu tố mỗi lần trong phạm vi được phép.
5. **Dùng `curl --resolve` nhưng vẫn đi qua proxy không để ý.** Quan sát kết nối thực sự trong verbose log hoặc proxy log; có thể phải đặt điểm đo khác để kiểm tra direct path hợp lệ.
6. **Kết luận từ một dấu `*` của traceroute hoặc ping lỗi.** ICMP có thể bị chặn/giới hạn; kiểm tra đúng TCP/UDP và cổng ứng dụng.
7. **Dùng `curl -k` để “chứng minh HTTPS tốt”.** Nó tắt xác minh chứng chỉ và có thể che đúng lỗi TLS cần tìm. Chỉ phân tích kết quả theo điều kiện xác minh đầy đủ.
8. **So số đo mà không kiểm soát thời gian.** Triển khai phiên bản mới, cache/DNS TTL, trạng thái backend và tải thay đổi theo phút; cần phép đo gần thời gian và lưu điều kiện thử.
9. **Cho rằng probe bên trong backend chứng minh toàn bộ đường ngoài tốt.** Probe nội bộ có thể bỏ qua edge, WAF, auth, TLS termination và NAT; ghi phần đường đã được thử riêng.
10. **Chỉ ghi “đã sửa xong”.** Phải đo lại từ nguồn ban đầu bị lỗi và nguồn đối chứng, xác nhận lỗi không còn và ghi lại bằng chứng.

## 11. Mẫu biên bản một lần so sánh đa điểm

Dùng mẫu sau để đồng nghiệp có thể tái hiện:

```text
Mã sự cố:
Khoảng thời gian (ISO 8601, kèm timezone):
Triệu chứng và phạm vi:
Yêu cầu chuẩn: scheme, host, port, path, method, header liên quan, timeout
Điều kiện chung: HTTP version, redirect, proxy policy, auth đã ẩn bí mật

Điểm A (đang lỗi):
  Nguồn / VPN / proxy:
  DNS resolver; A/AAAA; IP peer:
  TCP / TLS / HTTP; mã thoát; time_connect/TTFB/total:
  Request ID, log, pcap:

Điểm B (cùng mạng):
  Nguồn / VPN / proxy:
  DNS resolver; A/AAAA; IP peer:
  TCP / TLS / HTTP; mã thoát; thời gian:
  Request ID, log, pcap:

Điểm C (mạng đối chứng):
  Nguồn / VPN / proxy:
  DNS resolver; A/AAAA; IP peer:
  TCP / TLS / HTTP; mã thoát; thời gian:
  Request ID, log, pcap:

Điểm D/E (hai phía ranh giới nghi vấn, nếu có):
  Ranh giới và phần đường được bao phủ:
  Kết quả phép thử và khác biệt với A/B/C:
  Log/pcap đối chiếu theo timestamp, tuple, request ID:

Sự kiện đã quan sát:
Giả thuyết đã bác bỏ hoặc còn phù hợp:
Kết luận có bằng chứng và mức chắc chắn:
Điểm chưa quan sát được:
Thay đổi đã được người có quyền thực hiện (nếu có):
Đo lại từ A/B/C, kết quả và thời điểm:
```

## 12. Bài thực hành và tự đánh giá

**Bài 1 — Phân lập lỗi theo vị trí (lab):** có ba máy hoặc ba môi trường kiểm tra được cấp quyền: A qua VPN, B cùng VPN, C ở mạng văn phòng. Chọn một HTTPS endpoint thử nghiệm đọc dữ liệu, đo trong cùng cửa sổ thời gian. Lập bảng gồm DNS A/AAAA, `remote_ip`, proxy, TCP, TLS, mã HTTP và tổng thời gian. Viết **hai giả thuyết** giải thích nếu A/B timeout còn C thành công; nêu phép thử bổ sung để phân biệt chúng.

**Bài 2 — Thay đổi IP có kiểm soát:** với endpoint lab được cấu hình nhiều IP hợp lệ, dùng `curl --resolve` để lần lượt thử từng IP trong khi vẫn giữ Host/SNI. Giải thích vì sao lỗi khi thử một IP nhưng không lỗi ở IP còn lại gợi ý vấn đề edge/backend/route, nhưng chưa đủ kết luận DNS là nguyên nhân.

**Bài 3 — Đọc bằng chứng hai phía:** giả sử pcap client có SYN lặp lại, pcap server có SYN và SYN-ACK phát ra. Vẽ đường đi, nêu ít nhất ba khả năng làm client không nhận SYN-ACK và thông tin cần tìm ở NAT/firewall hoặc route chiều về.

**Bài 4 — Chống ngộ nhận lớp HTTP:** hai client đều bắt tay TCP và TLS thành công. Client A nhận HTTP `403`, client B nhận `200`. Hãy chỉ ra những biến ứng dụng/chính sách phải so sánh và vì sao tiếp tục chỉ đo ping/traceroute chưa đủ.

**Bài 5 — Báo cáo có giới hạn:** nhóm bạn chỉ có log `curl` tại hai client, chưa có log gateway hoặc pcap server. Soạn hai câu: (a) điều có thể kết luận từ dữ liệu, (b) điều còn chưa biết và phép đo tiếp theo. Không khẳng định một firewall hay backend cụ thể khi thiếu bằng chứng.

### Đáp án định hướng

- **Bài 1:** hai giả thuyết có thể là ACL theo NAT egress của VPN và DNS/split DNS dẫn tới IP/edge khác. So resolver, địa chỉ peer, NAT, route; tìm log edge hoặc pcap để phân biệt.
- **Bài 2:** `--resolve` bỏ qua phân giải tên của curl cho hostname:port được chỉ định nhưng vẫn dùng hostname để xác minh TLS; nếu chỉ một IP lỗi, cần tìm khác biệt về listener, policy, route hoặc health của thành phần ở IP đó. DNS chỉ là nguyên nhân nếu nó chọn IP lỗi so với kỳ vọng và việc chọn này giải thích triệu chứng.
- **Bài 3:** SYN-ACK có thể bị chặn trên đường về, bị gửi theo route bất đối xứng không hợp lệ, hoặc NAT trạng thái không ánh xạ/không cho đi qua; cần log NAT/ACL, tuple sau dịch địa chỉ, pcap ở gateway và route chiều về.
- **Bài 4:** so user/token, role, header, WAF, IP allowlist, tenant, cookie, method/path, backend routing và log request. HTTP `403` cho thấy đã có phản hồi từ thành phần HTTP.
- **Bài 5:** kết luận ở mức “nhóm client A/B gặp timeout tới đích quan sát được trong khoảng thời gian X”; chưa rõ gói mất ở chiều nào và thiết bị nào, cần log hoặc pcap ở ranh giới kế tiếp.

## 13. Tiêu chí hoàn thành

Một phiên **kiểm tra cùng endpoint từ nhiều vị trí có ý nghĩa** được xem là đủ để chuyển bước xử lý khi đã có:

- **Điểm lỗi và điểm đối chứng** được chọn có lý do, với phạm vi truy cập và ranh giới mạng được mô tả.
- **Phép thử chuẩn** có thời gian, hostname, method, DNS/IP peer, proxy, cổng, TLS/HTTP và timeout được ghi nhận.
- **Bảng kết quả đa điểm** phân biệt rõ thành công TCP, TLS, HTTP và số đo độ trễ; không suy từ một thành công cục bộ ra toàn bộ hệ thống.
- **Khoanh vùng từng ranh giới** bằng log/pcap khi phép thử đơn lẻ chưa đủ; chỉ gán nguyên nhân cho thiết bị khi có bằng chứng phù hợp.
- **Xác nhận sau thay đổi** bằng cùng yêu cầu từ chính điểm từng bị lỗi, kèm kết quả đối chứng và những giới hạn còn lại.

Giá trị của phép đo đa điểm không nằm ở số máy đã chạy lệnh, mà ở khả năng **loại trừ có kiểm chứng**: mỗi điểm quan sát phải giúp trả lời một câu hỏi về đường đi, phạm vi ảnh hưởng hoặc chính sách ứng dụng. Đó là cách chuyển từ “ở đây chạy được, ở kia không” thành kết luận chẩn đoán có thể trao đổi, kiểm tra lại và xử lý an toàn.
