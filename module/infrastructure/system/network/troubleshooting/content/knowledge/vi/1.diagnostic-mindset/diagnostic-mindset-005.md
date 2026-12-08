# Phân biệt lỗi phân giải tên, kết nối, bảo mật và giao thức ứng dụng

Một thông báo «Không thể truy cập trang web» chưa nói được lỗi nằm ở DNS, đường truyền, TLS hay chính ứng dụng. Cùng một biểu hiện «API không hoạt động» có thể bắt nguồn từ tên miền không phân giải được, cổng TCP bị chặn, chứng chỉ HTTPS sai tên, hoặc máy chủ đã nhận yêu cầu nhưng trả về mã HTTP 503. Chẩn đoán hiệu quả là **xác định giao dịch dừng ở bước nào, lấy bằng chứng tại bước đó rồi kiểm tra giả thuyết**, thay vì vội thay DNS, tắt tường lửa hoặc vô hiệu hóa kiểm tra chứng chỉ.

Bài học thuộc chương **Tư duy chẩn đoán** của mô-đun **NETWORK_TROUBLESHOOTING**, tập trung vào khả năng phân biệt bốn nhóm lỗi thường gặp khi truy cập dịch vụ mạng: **phân giải tên**, **kết nối IP/TCP**, **bảo mật TLS và kiểm soát truy cập**, **giao thức HTTP và ứng dụng**. Cách phân biệt này là nền tảng để tiếp tục kiểm tra routing, phân tích gói tin, đối chiếu log và thu hẹp phạm vi sự cố bằng dữ liệu đo được.

## 1. Một yêu cầu HTTPS đi qua những bước nào?

Giả sử máy khách gọi `https://api.example.test:443/health`. Đây là tên miền minh họa; hãy thay bằng tên miền thực trong hệ thống khi thực hành.

~~~mermaid
flowchart LR
    A["Ứng dụng khách"] --> B["DNS: tên → địa chỉ IP"]
    B --> C["IP/routing và TCP: đến IP:443"]
    C --> D["TLS: bắt tay và xác minh danh tính"]
    D --> E["HTTP: phương thức, đường dẫn, header, body"]
    E --> F["Ứng dụng / dịch vụ phụ thuộc"]
~~~

Các bước tạo thành một chuỗi phụ thuộc. Với HTTPS trực tiếp, nếu máy khách đã nhận được phản hồi HTTP từ chính máy chủ đích thì việc phân giải tên, tạo kết nối TCP và thương lượng TLS của *giao dịch đó* thường đã thành công. Tuy nhiên, khi có **proxy, CDN, load balancer hoặc API gateway**, mã HTTP có thể do một nút trung gian sinh ra: HTTP 502 từ gateway **không chứng minh** gateway kết nối được đến backend.

| Tầng/nhóm lỗi | Câu hỏi cần trả lời | Dấu hiệu thường thấy | Bằng chứng nên thu thập |
| --- | --- | --- | --- |
| **DNS – phân giải tên** | Tên được biến thành những IP nào, qua resolver nào? | `Could not resolve host`, `NXDOMAIN`, `SERVFAIL`, DNS timeout, IP trả về sai | Kết quả `A`/`AAAA`, mã phản hồi DNS, resolver, TTL, so sánh môi trường |
| **IP, routing, TCP – kết nối** | Máy khách có đi đến đúng IP và cổng dịch vụ không? | `Network is unreachable`, `No route to host`, `Connection timed out`, `Connection refused` | IP/port thực tế, bảng định tuyến, TCP connect, SYN/SYN-ACK/RST, ACL/firewall |
| **TLS – bảo mật đường truyền** | Bắt tay TLS có hoàn thành và chứng chỉ có hợp lệ không? | `certificate verify failed`, `hostname mismatch`, `handshake failure`, cảnh báo chứng chỉ | SNI, tên trên chứng chỉ, chuỗi CA, ngày hiệu lực, phiên bản TLS, log handshake |
| **HTTP – giao thức/ứng dụng** | Máy chủ đã hiểu yêu cầu chưa; phản hồi hoặc xử lý bị lỗi ở đâu? | HTTP `400`, `404`, `405`, `415`, `429`, `500`, `503`, lỗi nội dung đáp ứng | HTTP status, method/path, headers, request ID, log ứng dụng, log upstream |

**Điểm dễ nhầm:** «Lỗi bảo mật» xuất hiện ở hai chỗ khác nhau. **TLS** bảo vệ và xác thực kênh kết nối; lỗi chứng chỉ làm hỏng quá trình thiết lập HTTPS. **Xác thực và phân quyền ở mức HTTP** (ví dụ `401 Unauthorized`, `403 Forbidden`, chính sách WAF) được xử lý *sau khi* kênh HTTP có thể trao đổi thông điệp. Vì vậy HTTP 403 cho thấy đã có phản hồi HTTP, dù nguyên nhân có thể là chính sách bảo mật.

## 2. Chuẩn hóa triệu chứng trước khi chọn công cụ

Trước khi kiểm tra, ghi lại ít nhất:

1. **Điểm xuất phát:** máy cá nhân, pod/container, máy chủ ứng dụng hay máy trong VPN; hệ điều hành và mạng đang dùng.
2. **Đích thực tế:** scheme `http`/`https`, hostname, cổng, path, phương thức HTTP; có proxy, CDN hay gateway ở giữa không.
3. **Thời điểm và phạm vi:** bắt đầu từ lúc nào; mọi người hay chỉ một người bị; mọi endpoint hay một endpoint; IPv4 hay IPv6; có tái hiện được không.
4. **Kết quả nguyên bản:** nguyên văn thông báo lỗi, thời gian chờ, IP đã kết nối, HTTP status, request ID/correlation ID. Che token, cookie, mật khẩu và dữ liệu cá nhân trước khi chia sẻ log.
5. **Đối chứng:** cùng URL từ môi trường đang hoạt động, hoặc từ chính môi trường lỗi nhưng đến một dịch vụ tương đương. Giữ nguyên các biến không cần thiết để phép so sánh có ý nghĩa.

Ví dụ «trang không vào được» là triệu chứng chung. «Từ pod `frontend`, lúc 10:03, `curl` báo `Could not resolve host: api.example.test` nhưng máy cá nhân giải được tên» là bằng chứng cụ thể, hướng kiểm tra đến DNS của pod hoặc cấu hình phân giải trong môi trường đó.

Không nên chỉ thử từ máy quản trị. Kiểm tra phải đi từ **vị trí phát sinh lỗi**, bởi VPN, DNS nội bộ, route, chính sách egress, proxy và chứng chỉ gốc có thể khác giữa hai máy.

## 3. Phân biệt lỗi DNS: chưa tìm được đích hay tìm sai đích?

DNS chuyển tên thành địa chỉ IP; một hostname có thể có nhiều bản ghi `A` (IPv4), `AAAA` (IPv6), CNAME và những câu trả lời khác nhau theo vùng, mạng hoặc thời điểm.

**Các trạng thái khác nhau:**

- **`NXDOMAIN`:** resolver trả lời tên được hỏi không tồn tại trong ngữ cảnh truy vấn đó. Kiểm tra chính tả, search suffix, zone nội bộ, DNS split-horizon và bản ghi.
- **`NOERROR` nhưng không có A/AAAA:** truy vấn thành công nhưng không có bản ghi thuộc loại cần tìm (thường gọi là NODATA). Không đồng nghĩa với NXDOMAIN.
- **`SERVFAIL`:** resolver không thể hoàn tất truy vấn; có thể do upstream, DNSSEC, ủy quyền zone hoặc lỗi máy chủ DNS. Cần kiểm tra thêm thay vì kết luận tên sai.
- **DNS timeout:** không nhận được trả lời đúng hạn; có thể do kết nối đến resolver, firewall UDP/TCP 53, sự cố resolver hoặc đường đi.
- **Phân giải thành công nhưng trả IP không mong đợi:** vẫn là vấn đề liên quan DNS/cấu hình đích; «có IP» chưa có nghĩa «đúng IP».

Trên Linux:

~~~bash
# Hỏi bản ghi của tên cụ thể qua DNS:
dig api.example.test A
dig api.example.test AAAA

# Xem địa chỉ mà cơ chế phân giải tên của hệ thống có thể trả cho ứng dụng:
getent ahosts api.example.test

# Khi cần so sánh với một resolver được phép sử dụng:
dig @192.0.2.53 api.example.test A
~~~

Trên Windows PowerShell:

~~~powershell
Resolve-DnsName -Name api.example.test -Type A
Resolve-DnsName -Name api.example.test -Type AAAA
Get-DnsClientServerAddress
~~~

Các IP `192.0.2.0/24` trong bài là **địa chỉ dành cho tài liệu**; không phải địa chỉ dịch vụ thật. Thay `192.0.2.53` bằng resolver thực tế trước khi chạy lệnh có chỉ định máy chủ DNS.

`dig` hỏi DNS theo cấu hình của công cụ; `getent` đi qua cơ chế phân giải tên/NSS của hệ thống Linux. Hai kết quả có thể khác vì `/etc/hosts`, cache, search domain, VPN hoặc cách cấu hình resolver. Trình duyệt cũng có thể dùng DNS-over-HTTPS (DoH) riêng. Vì thế hãy đối chiếu kết quả với **ứng dụng thực sự gặp lỗi**.

**Quy tắc phân loại:** khi không giải được tên, chưa có cơ sở quy lỗi cho TCP hoặc TLS của máy chủ. Nếu phân giải ra IP đúng nhưng `curl` vẫn không kết nối được, chuyển sang kiểm tra IP/TCP. Nếu chỉ một hostname lỗi trong khi các hostname khác cùng resolver hoạt động, tập trung vào bản ghi/zone/cấu hình tên đó.

## 4. Phân biệt lỗi IP, routing và TCP

Sau khi có IP, máy khách phải có đường đi hợp lệ và thiết lập kết nối đến **đúng cổng**. Với HTTPS thông thường, cổng mặc định là TCP 443; dịch vụ có thể cấu hình cổng khác. DNS giải được tên không chứng minh rằng cổng mở.

Trên Linux:

~~~bash
# Thử TCP đến địa chỉ và cổng, nếu máy có netcat:
nc -vz -w 3 api.example.test 443

# Hiển thị đường đi mà kernel định chọn cho một IP cụ thể:
ip route get 192.0.2.10

# Quan sát thời điểm thử kết nối trong giao dịch HTTPS:
curl -v --connect-timeout 5 --max-time 15 https://api.example.test/health
~~~

Trên Windows PowerShell:

~~~powershell
Test-NetConnection -ComputerName api.example.test -Port 443 -InformationLevel Detailed
tracert api.example.test
~~~

| Quan sát | Suy luận hợp lý | Chưa thể kết luận |
| --- | --- | --- |
| `Network is unreachable` / thiếu route | Máy khách không có đường định tuyến thích hợp hoặc bị giới hạn trong ngữ cảnh mạng hiện tại | Không suy ra ứng dụng đích đang chết |
| `Connection refused` / TCP RST | Một thành phần trên đường đi từ chối kết nối đến IP:port, có thể vì không có listener hoặc firewall REJECT | Không tự khẳng định chính máy chủ đích gửi RST |
| TCP connect timeout / SYN gửi nhiều lần không có SYN-ACK | Kết nối TCP chưa hoàn tất; xem route, ACL, firewall DROP, tình trạng đường đi hoặc đích | Không phân biệt được chính xác điểm chặn chỉ từ timeout |
| TCP connect thành công | Đường đi và cổng cho phiên TCP đó hoạt động | Chưa chứng minh TLS, HTTP hoặc backend thành công |

**Ping không phải phép thử quyết định:** ICMP có thể bị chặn, giới hạn tốc độ hoặc ưu tiên khác TCP; ping thất bại không đồng nghĩa TCP 443 thất bại. `traceroute`/`tracert` có thể hiện dấu `*` ở các hop không trả lời, nhưng lưu lượng ứng dụng vẫn đi qua. Trường hợp đích dùng UDP (DNS, QUIC/HTTP/3), kiểm tra TCP 443 cũng không xác nhận được luồng UDP tương ứng.

Để tách DNS khỏi thử nghiệm kết nối HTTPS, `curl --resolve` ánh xạ tạm hostname sang IP do bạn chỉ định:

~~~bash
# Chỉ dùng khi 192.0.2.10 được thay bằng IP đích đã xác minh.
curl -v --resolve api.example.test:443:192.0.2.10 \
  https://api.example.test/health
~~~

Lệnh này **bỏ qua tra cứu DNS của hostname cho kết nối được chỉ định**, nhưng vẫn dùng `api.example.test` làm hostname trong URL, HTTP Host và TLS SNI/xác minh tên chứng chỉ. Nếu lệnh thường lỗi DNS nhưng lệnh `--resolve` thành công với IP đúng, có bằng chứng mạnh rằng vấn đề nằm ở phân giải tên (hoặc câu trả lời DNS ban đầu). Chú ý một dịch vụ qua CDN/load balancer có thể phụ thuộc IP được cấp phát động; không dùng IP tài liệu hoặc IP đã cũ để đưa ra kết luận.

## 5. Phân biệt TLS với lỗi xác thực và phân quyền HTTP

TLS xảy ra **sau khi TCP đã bắt tay thành công** đối với HTTPS qua TCP. Trong TLS, máy khách gửi thông tin phiên bản/thuật toán và thường có SNI; máy chủ gửi chứng chỉ và hai bên hoàn tất bắt tay mật mã. Máy khách kiểm tra chuỗi tin cậy, thời hạn và tên máy chủ trong chứng chỉ.

Trên hệ thống có OpenSSL:

~~~bash
openssl s_client -connect api.example.test:443 \
  -servername api.example.test -showcerts

# Dùng curl để thấy lỗi của máy khách khi xác minh chứng chỉ:
curl -v --connect-timeout 5 https://api.example.test/health
~~~

Kiểm tra **`Verify return code`**, thông tin chứng chỉ, SAN (Subject Alternative Name), `notBefore`/`notAfter`, SNI, đồng hồ máy khách và kho CA tin cậy. `openssl s_client` thường hiển thị nhiều thông tin dù có lỗi xác minh; **không được xem chỉ riêng việc lệnh đã in chứng chỉ là kết nối HTTPS hợp lệ**. Xác nhận cả trạng thái xác minh và hành vi của đúng ứng dụng khách.

Các nhóm vấn đề phổ biến:

- **Chứng chỉ hết hạn, chưa có hiệu lực, sai SAN, thiếu CA trung gian hoặc CA không được tin cậy:** có thể gây lỗi như `SSL certificate problem` hay `certificate verify failed`.
- **Không khớp SNI/virtual host:** máy chủ trả chứng chỉ hoặc endpoint không tương ứng với hostname được yêu cầu.
- **Không tương thích phiên bản TLS/cipher hoặc yêu cầu mTLS:** bắt tay có thể thất bại; mTLS còn đòi chứng chỉ phía máy khách.
- **Reset/kết nối đóng trong lúc bắt tay:** có thể liên quan server, proxy, chính sách mạng hoặc TLS; riêng dòng `SSL_ERROR_SYSCALL` chưa đủ để khẳng định là lỗi chứng chỉ.

Không dùng `curl -k`/`--insecure` như cách «sửa» lỗi. Tùy chọn này bỏ qua kiểm tra chứng chỉ của `curl`, làm giảm bảo mật và có thể che sai cấu hình. Chỉ nên cân nhắc trong phép thử cô lập, có kiểm soát, nếu cần xác nhận giả thuyết về **xác minh chứng chỉ**, và tuyệt đối không đưa vào cấu hình vận hành.

Sau khi HTTPS hoàn tất, yêu cầu còn có thể bị từ chối do **xác thực/phân quyền**:

| Tình huống | Tín hiệu | Nơi điều tra tiếp |
| --- | --- | --- |
| Không có hoặc hết hạn credential | HTTP `401` (thường kèm `WWW-Authenticate`) | Authorization header, token validity, cấu hình identity provider |
| Credential hợp lệ nhưng thiếu quyền, hoặc WAF chặn | HTTP `403` | Chính sách ứng dụng/gateway/WAF, log chính sách, principal/role |
| Cần xác thực với forward proxy | HTTP `407 Proxy Authentication Required` | Cấu hình proxy và thông tin xác thực proxy |
| Chứng chỉ phía máy khách bị yêu cầu/không hợp lệ ở mTLS | TLS handshake failure hoặc lỗi gắn với chứng chỉ máy khách | TLS gateway, truststore, chứng chỉ client, log handshake |

Không suy luận rằng mọi `403` đều do quyền truy cập của ứng dụng: firewall ứng dụng web, CDN hoặc gateway cũng có thể trả mã này. Xác định thành phần nào **thực sự phát ra** phản hồi bằng header, request ID và log liên quan.

## 6. Phân biệt lỗi HTTP với lỗi logic ứng dụng

Một máy chủ trả lời HTTP chứng minh rằng có một thành phần trên tuyến yêu cầu đã nhận và xử lý đủ để sinh **phản hồi HTTP**. Mã trạng thái là thông tin quan trọng, nhưng phải đọc cùng **method, URL, headers, response body, request ID và log server**.

~~~bash
# Yêu cầu GET an toàn với endpoint kiểm tra sức khỏe, hiện kết nối và headers:
curl -v --connect-timeout 5 --max-time 15 \
  -H 'Accept: application/json' \
  https://api.example.test/health
~~~

| Mã/kết quả | Hướng chẩn đoán thường gặp |
| --- | --- |
| `400 Bad Request`, `422 Unprocessable Content` | Dữ liệu, tham số hoặc quy tắc xác thực payload |
| `401 Unauthorized`, `403 Forbidden` | Xác thực, phân quyền hoặc chính sách bảo mật tầng HTTP |
| `404 Not Found` | Sai path, route, version API hoặc resource; cũng có thể do cấu hình gateway |
| `405 Method Not Allowed` | Gửi sai phương thức, ví dụ HEAD/POST trong khi endpoint chỉ hỗ trợ GET |
| `415 Unsupported Media Type` | Sai `Content-Type` hoặc định dạng body |
| `429 Too Many Requests` | Rate limit/quota; xem `Retry-After` nếu có |
| `500 Internal Server Error` | Lỗi xử lý phía ứng dụng, cần log và request ID |
| `502 Bad Gateway` | Gateway/proxy nhận phản hồi upstream không hợp lệ hoặc gặp lỗi khi liên hệ upstream |
| `503 Service Unavailable` | Dịch vụ không sẵn sàng, quá tải, bảo trì, thiếu backend khỏe mạnh... tùy nơi phát sinh |
| `504 Gateway Timeout` | Gateway hết hạn chờ upstream; cần tìm timeout tại chặng nào |
| HTTP 200 nhưng nội dung sai | Lỗi nghiệp vụ, dữ liệu, cache hoặc contract API; thành công HTTP không đồng nghĩa thành công nghiệp vụ |

Ví dụ hai yêu cầu tới cùng endpoint có thể cho kết quả khác nhau vì cách dùng giao thức:

~~~bash
# Ví dụ chỉ mang tính minh họa; không gửi POST thử vào hệ thống sản xuất.
curl -v -X POST https://api.example.test/items \
  -H 'Content-Type: text/plain' --data 'id=123'
# Có thể trả 415 nếu API chỉ nhận application/json.

curl -v -X POST https://api.example.test/items \
  -H 'Content-Type: application/json' --data '{"id":123}'
# Có thể qua kiểm tra Content-Type nhưng vẫn cần thỏa schema/quyền/nghiệp vụ.
~~~

Tránh dùng `curl -I` để kết luận một endpoint GET lỗi: `-I` gửi phương thức **HEAD**, và server có thể không hỗ trợ HEAD. Tránh tự động dùng `-L` rồi chỉ xem mã cuối: chuyển hướng HTTP có thể đổi hostname, dẫn tới một lần phân giải DNS, kết nối và xác minh TLS **mới**.

## 7. Cây quyết định để tìm tầng lỗi đầu tiên

Thực hiện từ chính máy, container hoặc pod gặp lỗi; nếu có proxy, ghi lại proxy nào xử lý yêu cầu. Giữ cố định URL, phương thức, thời điểm so sánh và thông tin chứng thực hợp lệ.

~~~mermaid
flowchart TD
    A["Ghi nhận URL, thời điểm, nguồn gọi, lỗi nguyên văn"] --> B{"Giải tên đúng IP?"}
    B -- "Không" --> C["Kiểm tra DNS: zone, resolver, cache, search domain, DoH"]
    B -- "Có" --> D{"TCP đến IP:port thành công?"}
    D -- "Không" --> E["Kiểm tra route, firewall/ACL, listener, luồng SYN/RST"]
    D -- "Có" --> F{"HTTPS: TLS hoàn tất và xác minh hợp lệ?"}
    F -- "Không" --> G["Kiểm tra SNI, SAN, CA, hạn chứng chỉ, mTLS, TLS policy"]
    F -- "Có" --> H{"Có phản hồi HTTP?"}
    H -- "Không" --> I["Kiểm tra timeout/đóng kết nối, proxy, HTTP version, log"]
    H -- "Có" --> J["Đọc status, headers, body, request ID và log upstream/ứng dụng"]
~~~

Với HTTP không mã hóa, bỏ qua nút TLS. Với HTTP/3, vận chuyển dùng **QUIC/UDP** và TLS trong QUIC; không áp dụng máy móc bước «TCP đến cổng 443» cho giao dịch HTTP/3. Nếu khách hàng đang dùng proxy `CONNECT`, phải xác định lỗi ở **kết nối client → proxy**, ở **proxy → đích**, hay ở kết nối TLS xuyên qua tunnel.

### Bằng chứng thời gian từ `curl`

Trên Linux/macOS, có thể đo các mốc của một giao dịch:

~~~bash
curl -sS -o /dev/null \
  -w 'ip=%{remote_ip} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s first_byte=%{time_starttransfer}s http=%{http_code}\n' \
  --connect-timeout 5 --max-time 15 \
  https://api.example.test/health
~~~

Ví dụ (số liệu **giả định**):

~~~text
ip=192.0.2.10 dns=0.015000s tcp=0.045000s tls=0.110000s first_byte=2.910000s http=200
~~~

Các trường thời gian trên là **mốc tính từ lúc bắt đầu**, không phải thời lượng riêng lẻ của từng bước. Ở ví dụ, kết nối và TLS hoàn tất sớm nhưng phải đến khoảng 2,91 giây mới nhận byte đầu tiên: cần kiểm tra xử lý tại server/upstream hoặc các thành phần trung gian, không vội quy lỗi DNS. `time_appconnect` có thể bằng 0 cho kết nối HTTP không dùng TLS hoặc khi TLS chưa hoàn tất; `http_code` bằng `000` thường có nghĩa chưa nhận được phản hồi HTTP. Một số mốc có thể chịu ảnh hưởng cache, kết nối tái sử dụng, proxy hoặc phiên bản giao thức, nên cần kết hợp `curl -v` và log.

## 8. Bốn tình huống thực tế dễ bị phân loại nhầm

### Tình huống A: «Tên miền bị lỗi mạng»

Ứng dụng báo:

~~~text
curl: (6) Could not resolve host: api.example.test
~~~

Kiểm tra từ máy lỗi cho `NXDOMAIN`, trong khi máy qua VPN doanh nghiệp có bản ghi `A` nội bộ. **Bước hỏng đầu tiên:** phân giải tên. Giả thuyết có căn cứ: máy lỗi chưa dùng đúng DNS nội bộ/split-horizon, hoặc tên chỉ có trong zone nội bộ. **Cách xác nhận:** đối chiếu resolver và câu trả lời từ hai môi trường; xác minh chính sách VPN và bản ghi với người quản trị DNS. Chưa có chứng cứ rằng cổng 443 bị chặn.

### Tình huống B: «DNS hoạt động, nhưng API treo»

`Resolve-DnsName` trả IP đúng. `Test-NetConnection ... -Port 443` cho `TcpTestSucceeded : False`; thử TCP bị timeout. **Bước hỏng đầu tiên quan sát được:** kết nối TCP. **Kiểm tra tiếp:** từ cùng subnet có route phù hợp không; IP có đúng đích không; service có listen cổng đó không; ACL/security group/firewall cho phép lưu lượng hai chiều không; bắt gói xem SYN, SYN-ACK hay RST. Không đổi DNS chỉ vì «API không vào».

### Tình huống C: «Cổng 443 mở, nhưng trình duyệt chặn»

Kết nối TCP hoàn tất, `curl -v` báo `SSL: certificate subject name does not match target host name`. **Bước hỏng:** xác minh danh tính trong TLS. **Kiểm tra tiếp:** URL được gọi, SNI, SAN trong chứng chỉ, cấu hình virtual host/load balancer và hạn hiệu lực. Việc chuyển thành `https://<IP>` thường càng dễ gây sai tên chứng chỉ, nên không dùng làm giải pháp.

### Tình huống D: «HTTPS tốt, ứng dụng vẫn không dùng được»

`curl` xác minh TLS thành công, nhận `HTTP/1.1 415 Unsupported Media Type`. Payload được gửi dưới `text/plain` nhưng endpoint yêu cầu `application/json`. **Bước hỏng:** quy tắc giao thức/contract HTTP. **Cách xác nhận:** đối chiếu tài liệu API, `Content-Type`, schema và log validation. Nếu server trả `502` thay vì `415`, cần kiểm tra gateway và kết nối từ gateway tới upstream; lỗi của client và lỗi upstream là hai nhánh điều tra khác nhau.

## 9. Khi tín hiệu còn mơ hồ: gói tin, proxy và log

Một số lỗi không thể quy tầng chỉ bằng chuỗi thông báo. Ví dụ `Connection reset by peer` có thể xảy ra trước hoặc trong TLS, hoặc sau khi gửi HTTP request; timeout có thể nằm ở DNS, connect hoặc chờ phản hồi. Khi đó hãy xác định **gói/phản hồi cuối cùng đã quan sát**.

Trên Linux, khi có quyền và được phép thu thập lưu lượng:

~~~bash
# Chỉ thu lưu lượng cần thiết đến một IP/cổng đã xác định:
sudo tcpdump -ni any 'host 192.0.2.10 and tcp port 443'
~~~

Trong Wireshark có thể dùng display filter như `dns`, `tcp.port == 443`, `tls`, hoặc `tcp.flags.syn == 1 && tcp.flags.ack == 0`. Một số mẫu cần phân biệt:

| Trên đường truyền | Giải thích sơ bộ |
| --- | --- |
| Truy vấn DNS lặp lại, không có DNS response | Kiểm tra resolver/đường đi DNS và timeout |
| TCP SYN lặp lại, không có SYN-ACK | Kết nối bị rơi/chưa đến đích hoặc phản hồi không quay về |
| SYN → SYN-ACK → ACK | Bắt tay TCP hoàn tất; chuyển xem TLS/giao thức |
| ClientHello rồi TLS alert | Kiểm tra nội dung alert, SNI, phiên bản TLS, yêu cầu mTLS, log server |
| HTTP 503 từ gateway | Gateway trả HTTP; cần kiểm tra health backend và log upstream |

Không phải luồng TLS nào cũng xem được nội dung HTTP do dữ liệu đã mã hóa; cũng không nên diễn giải mọi TCP RST là do chính host đích. Nếu thu packet capture trong môi trường thật, giới hạn thời gian/phạm vi và bảo vệ file capture vì có thể chứa metadata, token hoặc dữ liệu nhạy cảm.

Với proxy/CDN/gateway, ghi rõ từng chặng:

~~~text
Client ──DNS/TCP/TLS──> Proxy/CDN/Gateway ──DNS/TCP/TLS/HTTP──> Origin
~~~

`HTTP 502` ở client có thể có nghĩa client → gateway hoàn toàn bình thường trong khi gateway → origin bị DNS timeout, TCP refused, TLS handshake error hoặc ứng dụng origin gửi phản hồi không hợp lệ. Ghép **thời điểm + hostname/IP + request ID + log tại đúng chặng** để tránh nhầm nguyên nhân.

## 10. Thực hành tự kiểm tra

Với các quan sát độc lập dưới đây, hãy chỉ ra **tầng đầu tiên có bằng chứng lỗi** và phép đo tiếp theo:

| Ca | Dữ liệu đã quan sát | Phân loại và bước kiểm tra hợp lý |
| --- | --- | --- |
| 1 | `dig` báo `SERVFAIL`, chưa có IP để kết nối | **DNS:** xem resolver, upstream, zone/DNSSEC, thử từ mạng/recursive resolver hợp lệ khác |
| 2 | DNS trả IP đúng; bắt gói thấy SYN lặp lại nhưng không có SYN-ACK | **Kết nối:** kiểm tra đường đi, ACL/firewall, listener và đường trả về |
| 3 | TCP 443 thành công; chứng chỉ không chứa hostname trong SAN | **TLS:** kiểm tra SNI và cấu hình certificate của virtual host |
| 4 | TLS hợp lệ; API trả `401` kèm `WWW-Authenticate` | **HTTP/xác thực:** kiểm tra token, cơ chế auth, log identity; không sửa CA |
| 5 | Gateway trả `504`; request ID thấy upstream hết hạn chờ | **HTTP tại gateway, nguyên nhân sâu ở downstream:** đo tiếp DNS/TCP/TLS/latency giữa gateway và upstream |
| 6 | HTTP 200 nhưng JSON thiếu trường bắt buộc với client | **Contract/logic ứng dụng:** đối chiếu schema, phiên bản API, log và dữ liệu |

**Checklist khi lập báo cáo sự cố:** ghi URL (ẩn credential), nguồn gọi và network namespace, thời điểm/khu vực ảnh hưởng, DNS answer và resolver, IP:port thực tế, trạng thái TCP, trạng thái TLS/certificate, HTTP status/headers/request ID nếu có, gói tin hoặc log hỗ trợ, cùng **giả thuyết còn chưa được kiểm chứng**. Nêu riêng «đã xác nhận» và «suy đoán cần thử».

### Điều cần nhớ

Trình tự **DNS → IP/routing/TCP → TLS → HTTP → xử lý ứng dụng** giúp tìm nơi giao dịch dừng lại. Nếu bước trước chưa thành công thì kiểm tra bước sau có thể chưa có ý nghĩa; nếu bước sau đã có phản hồi thì phải xét cả các thiết bị trung gian trước khi kết luận về bước trước. Chẩn đoán tốt dựa trên bằng chứng thu từ **đúng nguồn gọi, đúng đích và đúng thời điểm**, sau đó kiểm tra các giả thuyết một cách có kiểm soát. Đó là khác biệt giữa sửa nguyên nhân và thay đổi cấu hình theo phỏng đoán.
