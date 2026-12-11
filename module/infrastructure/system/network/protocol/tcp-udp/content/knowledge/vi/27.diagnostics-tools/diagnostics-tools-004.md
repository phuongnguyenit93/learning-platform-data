# curl và giới hạn khi dùng công cụ tầng ứng dụng để suy luận TCP

Trong module `NETWORK_PROTOCOL_TCP_UDP`, ta phân biệt TCP truyền luồng byte có kết nối và UDP chuyển các datagram độc lập, cùng những đánh đổi về thứ tự, độ tin cậy và độ trễ. Khi chẩn đoán một dịch vụ mạng, `curl` là công cụ hữu ích để gửi yêu cầu HTTP/HTTPS và quan sát kết quả ở tầng ứng dụng. Nó cho biết DNS, kết nối, TLS và phản hồi HTTP đã tiến triển đến đâu theo cách thư viện curl nhìn thấy.

Tuy nhiên, một yêu cầu HTTP thành công không chứng minh TCP chưa từng retransmit, không có packet loss hoặc luôn có độ trễ thấp. Một yêu cầu thất bại cũng không tự chỉ ra SYN bị mất, firewall chặn hay server không lắng nghe. `curl` kiểm tra một đường đi từ ứng dụng qua nhiều lớp; để kết luận về TCP cần kết hợp công cụ quan sát socket và packet như `ss`, `tcpdump` hoặc Wireshark. Bài học này hướng dẫn dùng `curl` có kiểm soát, đọc timing và verbose output, phân biệt lỗi HTTP với lỗi vận chuyển, rồi xác định giới hạn suy luận từ dữ liệu tầng ứng dụng.

## 1. curl quan sát điều gì?

`curl` là công cụ dòng lệnh gửi và nhận dữ liệu qua nhiều giao thức ứng dụng. Trong chẩn đoán TCP/UDP, các trường hợp thường gặp là:

- HTTP và HTTPS: gửi request, nhận status code, header và response body.
- HTTP/1.1 và HTTP/2: thường chạy trên TCP.
- HTTP/3: chạy trên QUIC, mà QUIC sử dụng UDP.
- Một số giao thức khác được curl hỗ trợ tùy bản build, ví dụ FTP, SMTP hoặc MQTT.

Khi chạy một lệnh HTTPS, curl có thể thực hiện nhiều bước: phân giải tên, chọn địa chỉ, kết nối đến server hoặc proxy, thương lượng TLS, gửi request, chờ response và đọc body. Kết quả cuối cùng là kết quả ở tầng ứng dụng. Các bước bên dưới như TCP handshake, ACK, retransmission, flow control và congestion control được thực hiện bởi hệ điều hành và thư viện giao thức; curl không cung cấp toàn bộ chi tiết packet-level của chúng.

```text
curl
  |
  +-- DNS lookup
  |
  +-- TCP connect (HTTP/1.1 hoặc HTTP/2)
  |       |
  |       +-- TLS handshake (HTTPS)
  |
  +-- HTTP request / response
  |
  +-- đọc response body
          |
          v
      kết quả ứng dụng

HTTP/3 đi qua QUIC trên UDP thay cho TCP.
```

Sơ đồ thể hiện đường đi phổ biến, không phải mọi request đều thực hiện lại toàn bộ bước. DNS có thể được cache, kết nối có thể được tái sử dụng và proxy có thể thay đổi endpoint mà curl kết nối trực tiếp.

## 2. Kiểm tra HTTP/HTTPS cơ bản

Lệnh đơn giản:

```bash
curl https://example.com/
```

Lệnh này gửi HTTP request và in response body ra terminal. Để chỉ xem header response:

```bash
curl -I https://example.com/
```

`-I` yêu cầu phương thức HTTP HEAD. HEAD không tương đương GET: server có thể xử lý hai phương thức khác nhau, middleware hoặc cache có thể có nhánh riêng. Dùng `-I` để kiểm tra header khi phù hợp, nhưng nếu lỗi chỉ xảy ra với GET hoặc POST thì phải thử đúng phương thức và payload của ứng dụng.

Để xem status code và header cùng body:

```bash
curl -i https://example.com/
```

Để chỉ lấy status code:

```bash
curl -sS -o /dev/null -w 'HTTP status: %{http_code}\n' https://example.com/
```

Trên Windows PowerShell, nên gọi `curl.exe` để tránh nhầm với alias `curl` trong một số phiên bản PowerShell:

```powershell
curl.exe -i https://example.com/
curl.exe -sS -o NUL -w "HTTP status: %{http_code}`n" https://example.com/
```

HTTP status là kết quả tầng ứng dụng. Ví dụ, `404 Not Found` thường chứng minh đã có một HTTP response hợp lệ từ một HTTP endpoint, nhưng không chứng minh tài nguyên tồn tại. `500 Internal Server Error` cho biết endpoint trả lỗi ứng dụng; TCP vẫn có thể hoạt động bình thường.

## 3. Dùng `-v` để xem tiến trình kết nối

Tùy chọn `-v` (verbose) in thêm thông tin về quá trình curl thực hiện request:

```bash
curl -v https://example.com/
```

Output có thể chứa các dòng tương tự:

```text
* Host example.com:443 was resolved.
* IPv4: 203.0.113.20
*   Trying 203.0.113.20:443...
* Connected to example.com (203.0.113.20) port 443
* ALPN: curl offers h2,http/1.1
* SSL connection using TLSv1.3
> GET / HTTP/2
> Host: example.com
< HTTP/2 200
< content-type: text/html
```

Thông tin chính cần đọc:

- **Host resolved:** curl đã nhận được một hay nhiều địa chỉ từ bước phân giải tên.
- **Trying:** curl đang thử kết nối đến endpoint được hiển thị.
- **Connected to:** thao tác kết nối transport mà curl sử dụng đã thành công theo API; với HTTP/1.1 hoặc HTTP/2 thông thường đó là TCP connect.
- **ALPN:** các giao thức ứng dụng được thương lượng qua TLS, ví dụ HTTP/2 hoặc HTTP/1.1.
- **SSL/TLS connection:** quá trình thiết lập TLS đã hoàn tất theo cấu hình xác minh hiện tại.
- **Request/response lines:** phương thức, đường dẫn, phiên bản HTTP và status/header mà curl gửi/nhận.

Verbose output giúp khoanh vùng giai đoạn thất bại. Nhưng nó không hiển thị đầy đủ SYN, SYN-ACK, ACK, sequence number, TCP window, duplicate ACK hoặc retransmission. Dòng `Connected to` chỉ cho biết connect API đã thành công; nó không cho biết handshake có retransmit hay mất bao lâu ở từng packet.

### Không nhầm HTTP keep-alive với TCP keepalive

HTTP persistent connection/keep-alive cho phép tái sử dụng một kết nối TCP cho nhiều request. TCP keepalive là cơ chế ở tầng TCP để gửi probe khi kết nối idle nhằm kiểm tra peer còn phản hồi hay không. Hai khái niệm khác nhau.

Một HTTP connection được tái sử dụng có thể tránh phải tạo TCP connection mới cho mỗi request. Điều đó giảm chi phí handshake và có thể cải thiện latency. Tùy chọn curl `--no-keepalive` tắt TCP keepalive probes ở socket khi được hỗ trợ; nó không đồng nghĩa với việc bắt buộc đóng HTTP connection sau mỗi request.

## 4. Đo các giai đoạn bằng `--write-out`

`--write-out` (hoặc `-w`) cho phép in các biến thống kê sau khi transfer hoàn tất. Một ví dụ:

```bash
curl -sS -o /dev/null \
  -w 'remote_ip=%{remote_ip}\nhttp_code=%{http_code}\nhttp_version=%{http_version}\nnamelookup=%{time_namelookup}s\nconnect=%{time_connect}s\nappconnect=%{time_appconnect}s\npretransfer=%{time_pretransfer}s\nstarttransfer=%{time_starttransfer}s\ntotal=%{time_total}s\n' \
  https://example.com/
```

Các biến thời gian là mốc tích lũy tính từ lúc bắt đầu transfer; chúng không phải các khoảng độc lập để cộng lại. Có thể dùng hiệu giữa các mốc để ước lượng thời gian từng giai đoạn trong một request đơn giản:

| Biến | Ý nghĩa khái quát |
|---|---|
| `time_namelookup` | Thời gian từ lúc bắt đầu đến khi hoàn tất phân giải tên. |
| `time_connect` | Thời gian từ lúc bắt đầu đến khi hoàn tất kết nối đến server hoặc proxy theo đường đi được dùng. |
| `time_appconnect` | Thời gian từ lúc bắt đầu đến khi hoàn tất handshake bảo mật, thường là TLS nếu có. |
| `time_pretransfer` | Thời gian từ lúc bắt đầu đến khi sẵn sàng bắt đầu transfer ứng dụng. |
| `time_starttransfer` | Thời gian đến byte đầu tiên của response (TTFB), gồm các giai đoạn trước đó và thời gian chờ xử lý/response. |
| `time_total` | Tổng thời gian transfer cho thao tác curl. |
| `remote_ip` | Địa chỉ IP remote mà curl kết nối đến theo thông tin transfer. |
| `http_code` | HTTP status code nhận được; giá trị `000` thường biểu thị chưa nhận được HTTP response hợp lệ. |
| `http_version` | Phiên bản HTTP được sử dụng, nếu có. |

Với HTTPS chạy trên TCP, có thể ước lượng:

```text
DNS phase              ~= time_namelookup
connect phase          ~= time_connect - time_namelookup
TLS phase              ~= time_appconnect - time_connect
pre-transfer overhead  ~= time_pretransfer - time_appconnect
wait to first byte     ~= time_starttransfer - time_pretransfer
receive phase          ~= time_total - time_starttransfer
```

Đây là cách đọc mốc thời gian, không phải phép phân rã vật lý chính xác trong mọi cấu hình. Proxy, redirect, connection reuse, cache DNS, HTTP/3 và hành vi của phiên bản curl có thể làm ý nghĩa thực tế thay đổi. Với kết nối được tái sử dụng, một số giai đoạn thiết lập có thể bằng 0 hoặc không phản ánh handshake mới trong request đó.

### 4.1. In cả số lần tạo kết nối và redirect

Các biến hữu ích khác:

```bash
curl -sS -L -o /dev/null \
  -w 'code=%{http_code}\nredirects=%{num_redirects}\nconnections=%{num_connects}\nsize=%{size_download}\nspeed=%{speed_download}\ntotal=%{time_total}s\n' \
  https://example.com/
```

- `num_redirects` cho biết số lần redirect được theo dõi trong transfer.
- `num_connects` cho biết số kết nối mới được tạo trong transfer; hữu ích khi kiểm tra connection reuse và redirect.
- `size_download` và `speed_download` mô tả lượng dữ liệu nhận và tốc độ trung bình theo cách curl tính.

Khi dùng `-L`, curl theo redirect. Thời gian và số kết nối có thể bao gồm nhiều request/endpoint; cần đọc cả chuỗi redirect nếu muốn xác định giai đoạn nào tạo độ trễ.

## 5. Diễn giải timing mà không suy luận quá mức

Giả sử `--write-out` cho kết quả:

```text
namelookup=0.012s
connect=0.045s
appconnect=0.110s
pretransfer=0.111s
starttransfer=0.290s
total=0.340s
```

Ta có thể suy ra gần đúng:

- Phân giải tên mất khoảng 12 ms.
- Khoảng từ khi bắt đầu đến khi kết nối hoàn tất là 45 ms; nếu không có proxy/redirect và đây là kết nối TCP mới, phần sau DNS đến connect khoảng 33 ms.
- TLS hoàn tất ở mốc 110 ms, nên khoảng sau connect đến appconnect khoảng 65 ms.
- Từ khi sẵn sàng transfer đến byte đầu tiên khoảng 179 ms.
- Sau byte đầu tiên, curl mất thêm khoảng 50 ms để hoàn tất nhận response.

Không nên kết luận rằng “TCP handshake mất 33 ms chính xác” chỉ từ phép trừ trên. Khoảng connect còn chịu ảnh hưởng lịch phân giải, chọn địa chỉ, proxy, socket API và cách curl ghi nhận thời gian. Để đo handshake packet-level, cần capture SYN/SYN-ACK/ACK và timestamp tại điểm quan sát phù hợp.

Tương tự, `time_starttransfer - time_pretransfer` không chỉ là thời gian xử lý CPU của server. Nó có thể bao gồm request đi đến server, hàng đợi, xử lý ứng dụng, dịch vụ phụ trợ, thời gian server bắt đầu gửi và đường truyền response quay về.

## 6. Ép phiên bản HTTP để tách biệt đường vận chuyển

Các phiên bản HTTP có thể dùng transport khác nhau:

| Chế độ | Transport thường dùng | Ghi chú |
|---|---|---|
| HTTP/1.1 | TCP | Có thể tái sử dụng persistent connection. |
| HTTP/2 | TCP + TLS trong triển khai Internet phổ biến | Multiplex nhiều stream HTTP trên một kết nối TCP; mất byte TCP có thể ảnh hưởng các stream cùng kết nối. |
| HTTP/3 | QUIC trên UDP | QUIC cung cấp reliability, congestion control và TLS 1.3 ở tầng giao thức QUIC. |

Ép HTTP/1.1:

```bash
curl --http1.1 -v https://example.com/
```

Yêu cầu HTTP/2:

```bash
curl --http2 -v https://example.com/
```

Chỉ dùng HTTP/3 nếu curl được build với hỗ trợ phù hợp và server hỗ trợ:

```bash
curl --http3-only -v https://example.com/
```

`--http3-only` yêu cầu HTTP/3 mà không fallback sang phiên bản khác. `--http3` có thể thử HTTP/3 và fallback theo hành vi của phiên bản curl. Kiểm tra hỗ trợ build bằng:

```bash
curl -V
```

Output `curl -V` liệt kê phiên bản, thư viện TLS và các feature/protocol được build. Nếu không có HTTP/3 trong feature phù hợp, lệnh HTTP/3 có thể thất bại dù server hỗ trợ.

Khi so sánh HTTP/2 với HTTP/3, không nên nói đó là so sánh TCP với UDP thuần. HTTP/3 dùng QUIC chạy trên UDP, nhưng QUIC triển khai reliability, bảo mật và congestion control riêng. UDP chỉ là transport datagram bên dưới QUIC.

## 7. Xác định đúng endpoint bằng `--resolve`

DNS có thể trả về nhiều địa chỉ hoặc một resolver khác với dự kiến. `--resolve` cho phép ánh xạ hostname và port sang địa chỉ IP cụ thể trong một lần chạy, trong khi URL hostname vẫn được giữ cho HTTP Host và xác minh TLS:

```bash
curl -v \
  --resolve example.com:443:203.0.113.20 \
  https://example.com/
```

Lệnh này hữu ích khi muốn thử một IP backend cụ thể nhưng vẫn giữ hostname trong URL. Nó giúp phân biệt vấn đề DNS/load balancing với vấn đề của một endpoint. Địa chỉ `203.0.113.20` chỉ là địa chỉ ví dụ; thay bằng IP thực được phép kiểm tra.

`--connect-to` có thể thay đổi đích kết nối cho một host/port cụ thể mà không thay đổi URL hostname được dùng ở tầng ứng dụng:

```bash
curl -v \
  --connect-to example.com:443:backend.internal:8443 \
  https://example.com/
```

Đây là cách hữu ích để kiểm tra backend hoặc cổng thay thế trong môi trường có quyền truy cập. Cần hiểu rõ DNS, TLS SNI, hostname certificate và HTTP Host: giữ hostname ứng dụng không có nghĩa mọi backend certificate đều hợp lệ. TLS vẫn phải xác minh đúng danh tính mà client yêu cầu.

Không dùng `-k`/`--insecure` như cách sửa lỗi chứng thư trong môi trường thật. Tùy chọn đó tắt xác minh chứng thư và có thể che giấu lỗi cấu hình hoặc tạo điều kiện cho MITM. Nếu cần CA nội bộ, cấu hình CA tin cậy bằng `--cacert` theo quy trình của tổ chức.

## 8. Proxy làm thay đổi điều curl đang đo

Biến môi trường như `HTTP_PROXY`, `HTTPS_PROXY`, `ALL_PROXY` hoặc cấu hình proxy có thể khiến curl kết nối đến proxy thay vì server đích. Khi đó:

- `time_connect` có thể đo kết nối đến proxy.
- TLS có thể kết thúc tại proxy hoặc được tunnel qua proxy tùy cấu hình.
- `remote_ip` có thể là địa chỉ proxy, không phải IP origin server.
- Một lỗi có thể xuất phát từ proxy, DNS của proxy, tunnel hoặc origin.

Xem cấu hình proxy của môi trường và verbose output. Có thể bỏ qua proxy cho một lần thử bằng `--noproxy` khi chính sách mạng cho phép:

```bash
curl --noproxy '*' -v https://example.com/
```

Không phải môi trường nào cũng cho phép kết nối trực tiếp. Nếu mạng doanh nghiệp bắt buộc đi qua proxy, bypass có thể thất bại hoặc vi phạm chính sách. Khi điều tra, ghi rõ request có đi qua proxy hay không.

## 9. Timeout, retry và lỗi HTTP

`--connect-timeout` giới hạn thời gian curl chờ các bước thiết lập kết nối; `--max-time` giới hạn tổng thời gian cho transfer:

```bash
curl --connect-timeout 5 --max-time 20 -v https://example.com/
```

Timeout ở curl là timeout quan sát từ phía client. Nó không chứng minh chính xác packet nào bị mất hoặc thành phần nào không phản hồi. Có thể timeout xảy ra ở DNS, TCP connect, TLS, chờ response hoặc lúc đọc body; verbose output và timing giúp xác định giai đoạn.

### 9.1. Retry của curl không phải TCP retransmission

Tùy chọn `--retry` yêu cầu curl thử lại transfer khi gặp một số lỗi được xem là có thể retry:

```bash
curl --retry 3 --retry-delay 1 --max-time 30 https://example.com/
```

Đây là retry ở mức transfer/ứng dụng do curl điều phối. TCP retransmission là việc TCP stack gửi lại segment/byte khi phát hiện mất dữ liệu hoặc timeout, thường diễn ra bên dưới mà ứng dụng không gọi lại request. Hai cơ chế khác nhau:

| Cơ chế | Tầng | Đơn vị được thử lại | Ai quản lý? |
|---|---|---|---|
| TCP retransmission | Transport | Byte/segment trong luồng TCP | TCP stack của hệ điều hành |
| curl `--retry` | Ứng dụng/công cụ HTTP | Request/transfer theo chính sách curl | curl |
| Retry của ứng dụng | Tầng nghiệp vụ | Một thao tác hoặc transaction | Code ứng dụng |

Không phải mọi request đều an toàn để retry. GET thường được thiết kế idempotent theo ngữ nghĩa HTTP, nhưng vẫn cần xem ứng dụng thực tế. POST có thể tạo đơn hàng, trừ tiền hoặc kích hoạt tác vụ; nếu server đã xử lý request nhưng response bị mất, retry có thể thực hiện hành động lần thứ hai. Với thao tác không idempotent, cần idempotency key hoặc cơ chế truy vấn trạng thái trước khi retry.

### 9.2. HTTP error khác transport error

Ví dụ:

- HTTP `404`, `500` hoặc `503`: curl đã nhận HTTP response với status đó. Đây là kết quả tầng ứng dụng, dù nguyên nhân có thể liên quan cấu hình hoặc tải server.
- `Could not resolve host`: thất bại ở bước phân giải tên trước khi có kết nối đến endpoint.
- `Connection refused`: connect bị từ chối; thường có RST hoặc cơ chế từ chối tương đương, nhưng cần packet capture để xác nhận đường đi.
- `Connection timed out`: connect hoặc thao tác mạng không hoàn tất trong thời gian quy định; không xác định duy nhất nguyên nhân.
- TLS certificate error: kết nối đã đi đến giai đoạn xác minh TLS nhưng chứng thư hoặc danh tính không được chấp nhận.
- `Empty reply from server`: curl không nhận được response HTTP hợp lệ theo kỳ vọng; kết nối có thể đã đóng hoặc peer không gửi dữ liệu HTTP.

Tùy tùy chọn, `curl -f`/`--fail` có thể làm curl trả mã lỗi cho một số HTTP status lỗi. Điều đó không biến HTTP 500 thành lỗi TCP. Đọc status code, exit code và verbose output cùng nhau.

## 10. Những gì curl không thể chứng minh về TCP

`curl` là công cụ tầng ứng dụng. Nó hữu ích để xác nhận request/response và đo thời gian đầu cuối, nhưng không phải công cụ packet analyzer hay TCP state inspector.

| Kết quả curl | Có thể kết luận | Không thể kết luận chỉ từ kết quả đó |
|---|---|---|
| Request thành công | Endpoint đã trả response theo giao thức mà curl dùng. | Không có packet loss, retransmission, duplicate ACK hoặc congestion. |
| `Connected to ...` | Kết nối transport mà curl cần đã hoàn tất theo API. | Handshake TCP chỉ có đúng ba packet, không retransmit hoặc không bị middlebox can thiệp. |
| `time_connect` thấp | Giai đoạn kết nối theo mốc curl đo có thời gian thấp trong lần thử đó. | RTT mạng thấp ở mọi thời điểm hoặc TCP congestion window lớn. |
| `time_starttransfer` cao | Client phải chờ lâu đến byte đầu tiên. | Server CPU chậm; thời gian còn có thể do mạng, queue, proxy hoặc backend. |
| HTTP 200 | Server/proxy trả status 200. | Payload đúng nghiệp vụ, dữ liệu đầy đủ hoặc ứng dụng phía server đã lưu bền vững. |
| Timeout | Transfer không hoàn tất trong giới hạn thời gian. | SYN bị firewall drop, server down hay packet cụ thể nào bị mất. |
| Retry thành công | Một lần thử sau đã hoàn tất theo curl. | TCP retransmission đã xảy ra hoặc lần đầu chưa được server xử lý. |

Để xác định TCP retransmission, cần quan sát sequence number và ACK trong packet capture hoặc công cụ phân tích TCP. Để xem socket state, RTT ước lượng, retransmission counter và congestion-related information ở endpoint Linux, có thể dùng `ss -ti` khi phù hợp. Để xem dữ liệu thực sự xuất hiện trên giao diện, dùng `tcpdump` hoặc Wireshark.

## 11. Kết hợp curl với công cụ tầng thấp hơn

Một quy trình chẩn đoán tốt đi từ ứng dụng xuống socket và packet:

| Câu hỏi | Công cụ phù hợp | Bằng chứng cần tìm |
|---|---|---|
| HTTP endpoint trả gì? | `curl -i`, `curl -v` | Status code, header, body và lỗi ứng dụng. |
| DNS/connection/TLS/TTFB mất bao lâu? | `curl -w` | Các mốc thời gian của transfer. |
| TCP port có chấp nhận kết nối không? | `nc -vz host port` hoặc `Test-NetConnection` | Khả năng mở TCP connection từ điểm thử. |
| Socket đang listen/established thế nào? | `ss -lntp`, `ss -ti`, `Get-NetTCPConnection` | Endpoint local, state và một số thông tin TCP tại host. |
| Có SYN, RST, retransmission hay duplicate ACK không? | Wireshark hoặc `tcpdump` | Flags, sequence/ACK, timestamp và phân tích packet. |
| DNS có trả nhiều địa chỉ không? | `dig`, `nslookup`, `getent hosts` | Kết quả resolver và thời gian phân giải theo công cụ. |
| TLS certificate/handshake có hợp lệ không? | `curl -v`, `openssl s_client` | Chứng thư, hostname, phiên bản TLS và lỗi xác minh. |

Ví dụ kiểm tra TCP port trên Windows:

```powershell
Test-NetConnection example.com -Port 443
```

Ví dụ trên Linux:

```bash
nc -vz example.com 443
```

Các lệnh này kiểm tra khả năng thiết lập TCP connection đến endpoint. Chúng không xác nhận HTTP handler hoạt động hoặc TLS certificate hợp lệ. Sau đó dùng curl để kiểm tra giao thức ứng dụng.

### 11.1. Quan sát TCP trên Linux bằng `ss`

```bash
# Listening TCP sockets
ss -lntp

# Các kết nối TCP đã thiết lập
ss -nt state established

# Thông tin TCP chi tiết của socket
ss -ti
```

`ss -ti` có thể hiển thị thông tin như RTT, retransmission/RTO, congestion window hoặc thông tin TCP khác tùy kernel và socket. Đây là thông tin tại endpoint đang chạy lệnh, không phải góc nhìn đầy đủ của mọi router trên đường đi.

### 11.2. Bắt gói bằng tcpdump

```bash
sudo tcpdump -ni any -nn -tttt 'host 203.0.113.20 and tcp port 443'
```

Để lưu capture:

```bash
sudo tcpdump -ni any -s 0 -w curl-test.pcap 'host 203.0.113.20 and tcp port 443'
```

Sau đó mở `curl-test.pcap` trong Wireshark và lọc:

```text
tcp.port == 443
tcp.flags.syn == 1
tcp.flags.reset == 1
tcp.analysis.retransmission
tcp.analysis.duplicate_ack
```

Khi capture trên chính endpoint, checksum offload hoặc segmentation offload có thể làm packet hiển thị khác với frame trên dây. Nếu cần xác định chính xác điểm mất, capture ở hai đầu hoặc trên thiết bị trung gian có thể hữu ích hơn một capture đơn lẻ.

## 12. Thử nghiệm có kiểm soát để tách DNS, TCP, TLS và HTTP

Một loạt thử nghiệm có thể giúp xác định giai đoạn phát sinh vấn đề. Mỗi lần chỉ thay đổi một yếu tố và ghi lại thời điểm, IP remote, HTTP version, proxy và kết quả.

### Bước 1: xem DNS và endpoint được chọn

```bash
curl -v -o /dev/null https://example.com/
```

Ghi lại IP được chọn trong verbose output. Nếu DNS trả nhiều địa chỉ, chạy lại nhiều lần hoặc dùng `--resolve` để thử riêng từng IP.

### Bước 2: ép HTTP/1.1 để kiểm tra đường TCP

```bash
curl --http1.1 -v -o /dev/null https://example.com/
```

HTTP/1.1 qua HTTPS sử dụng TCP. Nếu lỗi chỉ xuất hiện ở một HTTP version, so sánh ALPN, proxy, server configuration và đường vận chuyển tương ứng.

### Bước 3: đo các mốc timing

```bash
curl --http1.1 -sS -o /dev/null \
  -w 'ip=%{remote_ip} dns=%{time_namelookup}s connect=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s code=%{http_code}\n' \
  https://example.com/
```

Lặp lại đủ số lần để quan sát phân phối, không chỉ một mẫu. Giữ điều kiện cache và connection reuse nhất quán; nếu muốn đo kết nối mới, cần bảo đảm mỗi lần chạy thực sự tạo kết nối mới.

### Bước 4: kiểm tra HTTP/3 riêng nếu được hỗ trợ

```bash
curl --http3-only -v -o /dev/null https://example.com/
```

Nếu HTTP/3 thất bại nhưng HTTP/1.1 thành công, có thể UDP bị chặn, QUIC không được hỗ trợ hoặc cấu hình server/client không phù hợp. Chưa thể kết luận ngay firewall chặn UDP; cần kiểm tra capture UDP, server support và feature của curl.

### Bước 5: đối chiếu packet capture

Bắt traffic đúng giao diện trong lúc chạy một lệnh curl có thời gian xác định. Đối chiếu timestamp của curl với SYN/SYN-ACK/ACK, TLS handshake, packet dữ liệu và response. Nếu curl báo timeout nhưng capture cho thấy handshake hoàn tất, điều tra TLS, HTTP, proxy hoặc xử lý server thay vì chỉ tập trung vào TCP connect.

## 13. Bảo mật khi dùng curl để chẩn đoán

Verbose và trace output có thể chứa thông tin nhạy cảm. `-v`, `--trace` và `--trace-ascii` có thể hiển thị URL, header, cookie, token, request body hoặc dữ liệu phản hồi.

Ví dụ trace:

```bash
curl --trace-time --trace-ascii curl-trace.txt https://example.com/
```

Trace hữu ích để xem hoạt động ở tầng curl theo thời gian, nhưng file trace có thể chứa bí mật. Không đính kèm trace vào ticket công khai hoặc gửi cho người khác trước khi kiểm tra và loại bỏ thông tin nhạy cảm theo chính sách.

Các nguyên tắc khác:

- Không gửi mật khẩu hoặc token thật chỉ để thử kết nối; dùng endpoint và dữ liệu thử nghiệm.
- Không dùng `--insecure` để bỏ qua xác minh chứng thư trong môi trường thật.
- Khi dùng `-H` để truyền Authorization header, tránh để token xuất hiện trong shell history hoặc log.
- Kiểm tra redirect trước khi gửi thông tin xác thực; không giả định mọi đích redirect đều cùng mức tin cậy.
- Giới hạn thời gian, kích thước output và số lần retry để tránh tạo tải không cần thiết.
- Dùng địa chỉ và endpoint được phép kiểm tra; không chạy stress test trên dịch vụ không thuộc phạm vi quản lý.

## 14. Các nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| `curl` thành công nghĩa là TCP không retransmit. | TCP có thể retransmit bên dưới rồi vẫn giao response thành công cho curl. |
| `Connected to` chứng minh handshake TCP chỉ mất một RTT và không có packet loss. | Nó chỉ báo connect API đã thành công; cần packet capture để phân tích handshake và retransmission. |
| `time_connect` chính là RTT. | Đây là mốc thời gian kết nối tích lũy từ lúc bắt đầu transfer, có thể gồm DNS và ảnh hưởng proxy/đường đi. |
| TTFB chính là thời gian xử lý CPU của server. | TTFB còn gồm mạng chiều đi, queue, xử lý backend và đường response về byte đầu tiên. |
| HTTP 500 là lỗi TCP. | HTTP 500 là response ở tầng ứng dụng; TCP có thể hoạt động bình thường. |
| curl `--retry` là TCP retransmission. | `--retry` gửi lại transfer ở tầng ứng dụng; TCP retransmission do TCP stack quản lý segment/byte. |
| `curl -I` kiểm tra giống hệt GET. | `-I` gửi HEAD; server có thể xử lý HEAD và GET khác nhau. |
| Cổng 443 chứng minh đang dùng TLS. | Cổng không quyết định giao thức; cần xem handshake và cấu hình thực tế. |
| HTTP/3 là UDP thuần. | HTTP/3 dùng QUIC trên UDP; QUIC tự cung cấp bảo mật và reliability. |
| HTTP keep-alive và TCP keepalive là một tính năng. | Một bên tái sử dụng kết nối HTTP; bên kia gửi probe ở tầng TCP. |
| Một lần curl chậm chứng minh server luôn chậm. | Kết quả một mẫu chịu ảnh hưởng cache, route, tải nền, DNS, connection reuse và nhiều yếu tố khác. |

## 15. Ghi nhớ

- `curl` kiểm tra giao dịch ở tầng ứng dụng; verbose và write-out giúp quan sát tiến trình cùng các mốc timing.
- `-v` hiển thị phân giải tên, kết nối, TLS/ALPN và HTTP request/response, nhưng không hiển thị đầy đủ TCP flags, sequence/ACK hoặc retransmission.
- `time_namelookup`, `time_connect`, `time_appconnect`, `time_starttransfer` và `time_total` là các mốc tích lũy; dùng hiệu giữa chúng để ước lượng từng giai đoạn và ghi rõ giới hạn.
- HTTP/1.1 và HTTP/2 thường chạy trên TCP; HTTP/3 dùng QUIC trên UDP.
- `--resolve` giúp thử IP cụ thể mà vẫn giữ hostname URL; `--connect-to` giúp đổi endpoint kết nối theo quy tắc chỉ định.
- Proxy có thể khiến curl kết nối đến proxy thay vì origin; phải ghi rõ đường đi khi diễn giải timing.
- HTTP status lỗi không đồng nghĩa lỗi TCP; timeout cũng không tự chỉ ra packet hoặc thiết bị gây lỗi.
- curl `--retry` là retry ở tầng ứng dụng, khác với TCP retransmission ở tầng vận chuyển.
- `ss`, `nc`, `Test-NetConnection`, `tcpdump` và Wireshark bổ sung bằng chứng socket/packet mà curl không cung cấp.
- Trace và packet capture có thể chứa dữ liệu nhạy cảm; giới hạn phạm vi, bảo vệ file và loại bỏ bí mật trước khi chia sẻ.

Hãy dùng curl để xác nhận ứng dụng có thể phân giải tên, kết nối, thương lượng bảo mật và nhận response hay không. Khi cần kết luận về TCP handshake, retransmission, ACK, window hoặc trạng thái socket, hãy chuyển sang công cụ ở tầng tương ứng và đối chiếu với timing, log cùng packet capture. Sự kết hợp này giúp xác định lỗi nằm ở ứng dụng, TLS, socket hay đường truyền mà không suy luận quá mức từ một HTTP request.
