# Kiểm tra dịch vụ UDP bằng yêu cầu đúng định dạng giao thức

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vì sao **UDP không có bắt tay kết nối** và một phép thử “UDP port open” chung chung không đủ xác minh dịch vụ.
- Thiết kế yêu cầu **đúng định dạng giao thức ứng dụng**: đúng IP/port, version, opcode, trường bắt buộc, định danh giao dịch, chính sách xác thực và kỳ vọng phản hồi.
- Kiểm tra DNS qua UDP/53, hiểu cách thử NTP qua UDP/123 và phân biệt truy vấn QUIC/HTTP/3 hợp lệ với việc gửi bytes tùy ý tới UDP/443.
- Phân biệt **phản hồi ứng dụng hợp lệ**, phản hồi lỗi ở cấp giao thức, **ICMP Port Unreachable**, timeout và trường hợp dịch vụ UDP không gửi phản hồi theo thiết kế.
- Ghi nhận đường đi, địa chỉ nguồn/đích, NAT, firewall, timeout/retry, packet capture và log ở cả hai đầu để khoanh vùng lỗi.
- Đề xuất phép thử tiếp theo có bằng chứng, thay vì vội mở firewall, đổi DNS hoặc tăng timeout.

Bài thuộc chương **UDP và QUIC** của mô-đun **NETWORK_TROUBLESHOOTING**. Mô-đun rèn quy trình chẩn đoán từ triệu chứng, phạm vi ảnh hưởng đến DNS, IP, routing, TCP, TLS, HTTP và QUIC, sử dụng phép đo, gói tin và log để phân biệt nguyên nhân. Bài này nhấn mạnh một nguyên tắc: **với UDP, phải gửi bản tin mà dịch vụ thực sự hiểu, rồi kiểm tra kết quả theo đặc tả của dịch vụ ấy**.

## 1. UDP vận hành khác TCP ở điểm nào?

TCP sử dụng cơ chế thiết lập kết nối, đánh số byte, xác nhận và truyền lại. Khi thử TCP, việc SYN → SYN-ACK → ACK đã thành công là một tín hiệu rõ ràng rằng bước TCP connect hoàn tất (dù ứng dụng sau đó có thể lỗi).

UDP truyền từng **datagram độc lập**, không có SYN, SYN-ACK, trạng thái ESTABLISHED hoặc tín hiệu xác nhận chung tại tầng UDP. Một lời gọi `sendto()` thành công thường chỉ nói rằng hệ điều hành **đã tiếp nhận dữ liệu để gửi**, không chứng minh datagram đã tới máy nhận, được đọc hay được xử lý. Một socket UDP có thể gọi `connect()` để đặt peer mặc định và lọc/nhận lỗi liên quan, nhưng việc này **không thực hiện bắt tay mạng như TCP**.

```text
TCP:
Client                       Server
  |-------- SYN ------------->|
  |<------- SYN,ACK ----------|
  |-------- ACK ------------->|
  |------- application ------>|
  |<------ application -------|

UDP:
Client                       Server
  |-- datagram: request ------>|   (không có bắt tay TCP)
  |<-- datagram: response -----|   (chỉ khi giao thức/dịch vụ có phản hồi)

Hoặc:
Client ---- datagram ----> X
         không nhận phản hồi: chưa xác định nguyên nhân
```

Với UDP, việc có datagram phản hồi thường chứng minh một thành phần ở đầu kia hoặc trên đường đã xử lý yêu cầu **theo một nghĩa nào đó**. Tuy nhiên, phản hồi DNS `REFUSED`, STUN error, NTP KoD hoặc lỗi QUIC vẫn có thể là một **phản hồi giao thức hợp lệ báo từ chối** chứ không phải “dịch vụ thành công”. Ta phải phân biệt **dịch vụ có trả lời** và **mục tiêu nghiệp vụ đã đạt**.

### 1.1. Điều gì xảy ra khi gửi dữ liệu không đúng giao thức?

Giả sử một server phục vụ DNS UDP/53. Nếu gửi chuỗi văn bản `hello` tới port 53, server có thể:

- Bỏ qua gói vì không đủ cấu trúc DNS header.
- Trả DNS error, chẳng hạn `FORMERR`, nếu có thể diễn giải đủ để phản hồi.
- Không trả lời vì ACL, rate limit, anti-abuse hoặc chính sách bảo vệ.

Không phản hồi từ một **gói vô nghĩa** không chứng minh cổng 53 đóng. Tương tự, QUIC/HTTP/3 trên UDP/443 mong đợi **QUIC packet/handshake hợp lệ**, không phải chuỗi HTTP plaintext `GET / HTTP/1.1` gửi qua UDP.

Đừng dùng `echo hi | nc -u <host> <port>` như phép thử kết luận cho DNS, NTP, QUIC, SNMP, DHCP hay bất kỳ dịch vụ có định dạng riêng nào. Khi phải thử dịch vụ tùy biến, cần lấy tài liệu message format và quy tắc response từ owner.

### 1.2. So sánh mức độ bằng chứng

| Phép quan sát | Có thể khẳng định | Không thể khẳng định |
| --- | --- | --- |
| Lệnh gửi UDP trả về thành công | Công cụ/OS đã tiếp nhận yêu cầu gửi tại client. | Đích đã nhận, dịch vụ đã xử lý hoặc phản hồi quay về. |
| `nc -u -z` không báo lỗi | Không thấy lỗi rõ ràng trong cơ chế thử của công cụ đó. | Port đang mở, dịch vụ hiểu payload hoặc firewall cho phép cả hai chiều. |
| ICMP Destination Unreachable / Port Unreachable hợp lệ | Một thiết bị báo không chuyển/không nhận được datagram trong ngữ cảnh đó. | Luôn là ứng dụng server đóng; ICMP có thể do router/firewall sinh ra. |
| DNS UDP có `NOERROR` và câu trả lời A đúng | Có phản hồi DNS cho câu hỏi đã gửi. | TLS/HTTP tới IP được trả chắc chắn thành công. |
| DNS trả `NXDOMAIN` hoặc `REFUSED` | Một dịch vụ DNS đã trả lỗi có cấu trúc; phải đọc đúng server và view. | UDP hỏng chỉ vì kết quả nghiệp vụ không như mong muốn. |
| NTP có reply hợp lệ, đúng request | Máy nhận có khả năng trả lời một yêu cầu NTP. | Đồng hồ client đã đồng bộ hoặc chất lượng thời gian đạt yêu cầu vận hành. |
| HTTP/3 có response đúng URL qua QUIC | QUIC và HTTP/3 hoạt động trong lượt thử cụ thể. | Mọi client đều hỗ trợ QUIC, mọi route ổn hoặc không có lỗi ngắt quãng. |
| Không có phản hồi | Chưa nhận được phản hồi trong cửa sổ/điểm đo. | Datagram bị chặn; dịch vụ có thể chủ ý không hồi đáp. |

**Quy tắc nhớ:** *có phản hồi hợp lệ* là bằng chứng mạnh về một trao đổi; *không có phản hồi* là bằng chứng yếu và cần thông tin về giao thức, thời gian, chiều đi/về và chính sách.

## 2. Một yêu cầu UDP “đúng định dạng” cần những gì?

Định dạng đúng không chỉ là port đúng. Cần bảo đảm request có ý nghĩa và được phép xử lý trong ngữ cảnh dịch vụ.

| Thành phần | Câu hỏi kiểm tra | Ví dụ |
| --- | --- | --- |
| **Đích và giao thức** | Đúng IP, UDP port, IPv4/IPv6, interface, VLAN, VPN, namespace chưa? | DNS: UDP/53; NTP: UDP/123; QUIC/HTTP/3 thường UDP/443. |
| **Loại thông điệp** | Yêu cầu là query, request, discovery hay bản tin một chiều? | DNS query (`QR=0`), NTP client mode 3, STUN Binding Request. |
| **Phiên bản/cấu trúc** | Header, độ dài, flags, opcode, message type có hợp chuẩn? | QUIC Initial không phải plaintext HTTP. |
| **Định danh giao dịch** | Có field giúp đối chiếu reply với request không? | DNS query ID và question; STUN transaction ID. |
| **Dữ liệu mục tiêu** | Tên, type, resource, hostname/path đúng và được cấp phép? | DNS hỏi A/AAAA đúng FQDN; HTTP/3 GET một endpoint đọc. |
| **Xác thực/chính sách** | Service đòi khóa, token, certificate, source subnet hay quyền truy vấn? | SNMPv3, mTLS cho dịch vụ chạy trên QUIC, policy NTP. |
| **Kỳ vọng reply** | Service *có* gửi reply không? Phản hồi là gì và ở đâu? | DNS trả RCODE; UDP syslog thường không trả ACK. |
| **Timeout/retry** | Đã ghi timeout và retry? Retry có tạo side effect? | Truy vấn đọc DNS an toàn hơn lặp yêu cầu ghi dữ liệu. |
| **Kiểm tra đầu ra** | Response có đúng ID, nguồn, nội dung và trạng thái không? | DNS Answer cùng qname/qtype, RCODE hợp lệ. |

Với yêu cầu **có tác dụng thay đổi trạng thái** (ví dụ điều khiển thiết bị qua UDP), chỉ thử trên môi trường được phép, dùng một lệnh tra trạng thái/read-only khi có thể. UDP không bảo đảm chống gửi trùng; retry bản tin ghi mà không có transaction semantics/idempotency có thể tạo tác dụng phụ.

### 2.1. Chọn nguồn và xác nhận đường đi thực

Một máy có Ethernet, Wi-Fi, VPN hoặc container có thể chọn interface và IP nguồn khác với dự đoán. Ghi **5-tuple tại từng điểm đo**:

```text
(source IP, source port, destination IP, destination port, protocol)
(10.20.8.17, 54321, 192.0.2.53, 53, UDP)
```

Đối với UDP, source port thường được cấp động; NAT có thể đổi source IP **và port**. Tại server, flow có thể xuất hiện là `198.51.100.8:61042 -> 192.0.2.53:53/UDP`, không còn IP client trước SNAT. QUIC còn có Connection ID để liên hệ các packet qua thay đổi 5-tuple, nên **5-tuple không luôn là định danh bền vững của kết nối QUIC**.

Trên Linux, kiểm tra trước khi gửi:

```bash
date --iso-8601=seconds
ip -br addr
ip -4 route get 192.0.2.53
ip -6 route
```

Trên Windows PowerShell:

```powershell
Get-Date -Format o
Get-NetIPConfiguration
Find-NetRoute -RemoteIPAddress 192.0.2.53
Get-NetRoute -AddressFamily IPv4
```

`route get` hoặc `Find-NetRoute` cho quyết định định tuyến **dự kiến** của hệ điều hành trong ngữ cảnh đó. Nó chưa xác nhận rằng công cụ đã gửi gói từ interface đó, nhất là khi process bind source, dùng VRF, VPN, proxy hoặc network namespace riêng. Packet capture và socket thực giúp kiểm chứng.

## 3. Ví dụ đầy đủ: kiểm tra DNS trên UDP/53

DNS là ví dụ tốt vì giao thức có request/response có cấu trúc, ID, query type và mã phản hồi rõ ràng. Giả sử trong lab có resolver `192.0.2.53`, có bản ghi `api.lab.example.test A 203.0.113.20`. Đây là **dữ liệu giả định**; các địa chỉ `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` và tên `.test` được dùng cho tài liệu/lab, không phải đích Internet công khai để chạy nguyên mẫu.

### 3.1. Gửi một truy vấn DNS hợp lệ

Trên Linux/macOS có BIND `dig`:

```bash
date --iso-8601=seconds

# Dig mặc định dùng UDP cho truy vấn DNS thông thường.
# +ignore ngăn tự chuyển sang TCP khi nhận UDP response bị truncated.
dig @192.0.2.53 api.lab.example.test A +time=2 +tries=1 +ignore
```

Trong lượt này, `dig` tự đóng gói đúng DNS header, query name, query type `A`, ID và các trường cần thiết. Nó dùng một truy vấn **có nghĩa** với dịch vụ; không phải chỉ “chạm cổng 53”.

Một phản hồi minh họa đã rút gọn:

```text
;; ->>HEADER<<- opcode: QUERY, status: NOERROR, id: 39144
;; flags: qr rd ra; QUERY: 1, ANSWER: 1, AUTHORITY: 0, ADDITIONAL: 1

;; QUESTION SECTION:
;api.lab.example.test.  IN A

;; ANSWER SECTION:
api.lab.example.test.  60 IN A 203.0.113.20

;; Query time: 12 msec
;; SERVER: 192.0.2.53#53(192.0.2.53) (UDP)
```

**Giải thích:**

- `status: NOERROR`: query được xử lý không báo lỗi DNS; nếu Answer trống có thể là trường hợp NODATA hợp lệ.
- `id`: nhận diện request/response ở mức DNS; ghép thêm question, địa chỉ nguồn/đích, port, thời điểm.
- `qr`: đây là response; `rd`/ `ra` cho biết recursion desired/available theo ý nghĩa cờ.
- `ANSWER`: dữ liệu trả về theo query; đúng IP mong đợi hay không là **vấn đề ngữ nghĩa**, không chỉ kết nối UDP.
- `SERVER ... (UDP)`: công cụ ghi server và transport đã sử dụng.
- `Query time`: thời gian đo của client đối với lần query; có thể ảnh hưởng cache, forwarder và đường mạng.

Ghi nguyên output thực; không tự thay `status` hay `SERVER` trong báo cáo.

### 3.2. Phân biệt lỗi dịch vụ với lỗi đường UDP

| Kết quả `dig` | Bước diễn giải |
| --- | --- |
| `NOERROR` và RRset phù hợp | UDP request/response đã thành công ở điểm thử; nếu ứng dụng còn lỗi, kiểm tra IP đã chọn, routing, TCP/TLS/HTTP. |
| `NXDOMAIN` | Có DNS response báo tên không tồn tại trong view đó; cần kiểm tra qname, zone, cache và DNS policy, **không gọi là UDP port đóng**. |
| `REFUSED` | Resolver/authoritative trả từ chối truy vấn theo policy; truy ra ACL, recursion permission hoặc zone/view. |
| `SERVFAIL` | Resolver không hoàn thành được query; xem upstream, DNSSEC validation, authoritative delegation, cache và log. |
| Timeout | Không nhận reply trong thời hạn đã đặt; cần capture, source IP, ACL, server log và đường trả về. |
| `TC=1` | Phản hồi UDP bị cắt; client thường chuyển sang TCP để lấy đầy đủ dữ liệu. Không coi TC tự nó là lỗi DNSSEC. |

Thử riêng TCP/53 khi cần khoanh vùng transport:

```bash
dig @192.0.2.53 api.lab.example.test A +tcp +time=2 +tries=1
```

Nếu TCP thành công còn UDP thất bại, ưu tiên xem UDP path/firewall, rate limit, DNS service hoặc EDNS; nếu UDP trả `TC=1` và TCP bị chặn, cần điều tra TCP fallback. **Không dùng thành công của TCP để khẳng định UDP hoạt động**, và ngược lại.

Kiểm tra DNSSEC/EDNS hoặc câu trả lời lớn khi phù hợp:

```bash
dig @192.0.2.53 api.lab.example.test A +dnssec +bufsize=1232 +time=2 +tries=1
```

`+dnssec` yêu cầu dữ liệu hỗ trợ DNSSEC (cờ DO), **không thực hiện xác thực DNSSEC độc lập trong `dig`**. `+bufsize=1232` quảng bá kích thước UDP payload theo EDNS của query; đây là giá trị đo/thử phổ biến, **không bảo đảm đường có MTU tương thích** và không buộc server luôn trả đúng kích thước đó. Cần đọc `TC`, response size, TCP fallback, fragmentation và log.

### 3.3. Trên Windows: truy vấn DNS có nghĩa, không thử “port mở”

```powershell
Get-Date -Format o
Resolve-DnsName api.lab.example.test -Server 192.0.2.53 -Type A -DnsOnly
```

`Resolve-DnsName` tạo yêu cầu DNS hợp lệ tới server chỉ định, nhưng công cụ/phiên bản Windows có thể lựa chọn cơ chế truyền lại hoặc fallback tùy cấu hình. Nếu cần **chứng minh UDP** ở lần thử, capture tại client/server hoặc dùng công cụ cho phép cố định UDP và ghi transport. `Test-NetConnection -Port 53` chỉ thử **TCP** port 53; không thay thế kiểm tra DNS UDP.

Đối với ứng dụng có DNS-over-HTTPS, DNS-over-TLS hoặc resolver riêng trong browser, `Resolve-DnsName` không nhất thiết tái hiện đường DNS của ứng dụng. Lấy cấu hình client thực trước khi kết luận.

### 3.4. Đọc packet capture DNS đúng cặp

Trên máy được phép và đã xác minh interface `enp2s0`:

```bash
date --iso-8601=seconds
sudo tcpdump -i enp2s0 -nn -tttt -vv -c 30 \
  'host 192.0.2.53 and udp port 53'
```

Một mẫu trao đổi giản lược:

```text
09:00:01.001  10.20.8.17.54321 > 192.0.2.53.53: 39144+ A? api.lab.example.test.
09:00:01.013  192.0.2.53.53 > 10.20.8.17.54321: 39144 1/0/1 A 203.0.113.20
```

Từ đây thấy query và response có cùng ID, question/tuple phù hợp tại **điểm capture**. Nhưng cùng ID đơn lẻ không phải cơ chế bảo mật chống giả mạo: khi điều tra chất lượng/trust, còn cần nguồn phản hồi, port, DNSSEC và trạng thái resolver.

Nếu client không thấy response, chưa biết query có tới server hay response có mất ở chiều về; cần capture tại resolver hoặc firewall. Nếu resolver nhận query và trả `REFUSED`, điều tra policy. Nếu resolver trả đúng dữ liệu nhưng ứng dụng vẫn fail, chuyển sang nhánh tiếp theo của ứng dụng.

## 4. NTP UDP/123: kiểm tra bằng request thời gian hợp lệ

NTP là ví dụ dịch vụ UDP với định dạng rất khác DNS. Yêu cầu client thông thường dùng **NTP mode 3**, server trả **mode 4**. Bản tin NTP cơ bản có các trường như Leap Indicator (LI), Version Number (VN), Mode, Stratum, timestamps; giao thức cũng có cơ chế mở rộng và xác thực tùy môi trường.

Không gửi chuỗi `time?` tới UDP/123 rồi kết luận không có dịch vụ khi server không phản hồi. Cần một **NTP client/query tool có hỗ trợ chuẩn**, chạy từ nguồn được phép. Ví dụ công cụ legacy nếu được cài trong lab:

```bash
# Chỉ minh họa; ntpdate có thể không còn được cài trên hệ điều hành mới.
# -q là chế độ hỏi thời gian, không chủ ý chỉnh đồng hồ hệ thống.
ntpdate -q 192.0.2.123
```

Nhiều môi trường hiện đại dùng NTPsec, chrony hoặc dịch vụ thời gian tích hợp, với công cụ và cú pháp khác. **Chọn công cụ đọc/tra trạng thái được đội quản trị NTP chấp thuận**, xác minh tùy chọn không tự thay đổi đồng hồ. Các lệnh chỉnh thời gian không phải phép thử vô hại trên máy chủ production.

### 4.1. Thế nào là phản hồi NTP hợp lệ?

Cần phân biệt:

- Nhận một datagram UDP từ source port 123 **chưa đủ**: phải parse đúng phiên bản, NTP mode thích hợp và các trường response.
- Với trao đổi client/server cơ bản, kiểm tra **originate timestamp trong response tương ứng transmit timestamp của request** (theo quy tắc giao thức), các timestamp và khả năng kiểm tra hợp lệ khác.
- Stratum, LI và tình trạng đồng bộ quyết định máy chủ có cung cấp thời gian sử dụng được hay không. Nhận reply từ máy chủ báo unsynchronized không đồng nghĩa đồng bộ thành công.
- NTP có rate limiting và **Kiss-o'-Death (KoD)** trong một số tình huống; reply báo hạn chế tốc độ không phải “đường UDP hoạt động bình thường cho dịch vụ thời gian”.
- Nếu NTP có xác thực hoặc cơ chế bảo vệ bổ sung, phải dùng công cụ/cấu hình hợp lệ; không tự bỏ qua xác thực để so kết quả.

Đối với troubleshooting, ghi địa chỉ NTP server, IP nguồn client, thời gian, kết quả truy vấn, offset/delay/stratum/LI khi công cụ cung cấp, và log/rate-limit phía server. Nếu không có trả lời, tiếp tục capture và kiểm tra ACL theo UDP/123; nhiều NTP server chỉ phục vụ subnet đã cho phép.

## 5. QUIC/HTTP/3: UDP/443 cần bắt tay QUIC hợp lệ

**QUIC** chạy trên UDP nhưng tự cung cấp cơ chế thiết lập kết nối, mã hóa (tích hợp TLS 1.3), stream, retransmission ở cấp QUIC, quản lý congestion và định danh kết nối. **HTTP/3** là một ứng dụng chạy trên QUIC. Vì vậy QUIC có handshake riêng, **không có TCP SYN**, và request HTTP/3 không được gửi như HTTP/1.1 plaintext vào UDP/443.

```text
HTTP/3 client                                       HTTP/3 server
    |                                                      |
    |------ QUIC Initial (chứa TLS ClientHello) ---------->|
    |<----- QUIC Initial / Handshake hoặc Retry ----------|
    |------ các gói tiếp theo theo trạng thái QUIC ------->|
    |<----- QUIC/TLS handshake hoàn tất -------------------|
    |------ HTTP/3 request trên QUIC stream -------------->|
    |<----- HTTP/3 response hợp lệ ------------------------|
```

Trình tự chính xác phụ thuộc QUIC version, Retry, địa chỉ được xác minh, 0-RTT và tính năng triển khai. QUIC packet có thể được mã hóa; chỉ dựa vào bytes payload từ capture không luôn giải mã được nội dung. Packet decoder có thể nhận dạng Initial/Handshake/1-RTT, nhưng phải có key material phù hợp nếu cần đọc sâu, và luôn tuân thủ quy định bảo vệ dữ liệu.

### 5.1. Thử một HTTP/3 request thật

Nếu `curl` được build có hỗ trợ HTTP/3, kiểm tra:

```bash
curl -V
```

Chỉ khi output xác nhận HTTP/3/QUIC được hỗ trợ, trong **môi trường được phép** và tới endpoint triển khai HTTP/3:

```bash
date --iso-8601=seconds
curl --http3-only --connect-timeout 5 --max-time 15 \
  -sS -o /dev/null \
  -w 'version=%{http_version} local=%{local_ip} remote=%{remote_ip} http=%{http_code} total_s=%{time_total}\n' \
  https://api.example.test/health
echo "curl_exit=$?"
```

`--http3-only` buộc thử HTTP/3 và không dùng kết quả fallback sang HTTP/2/TCP làm bằng chứng thành công cho UDP/443. Cần xác nhận **`http_version` là 3**, mã HTTP, exit code, remote IP và phản hồi hợp lệ. Chỉ URL `https://...` không đủ nói traffic là TCP hay QUIC; công cụ và quá trình chọn protocol quyết định.

**Phân biệt quan trọng:** tùy chọn `curl --http3` thông thường có thể cho phép hành vi fallback/race với HTTPS qua TCP. Nếu mục tiêu là xác thực QUIC trên UDP/443, dùng chế độ ép HTTP/3 được hỗ trợ và kiểm tra protocol cuối cùng. Nếu client/curl không hỗ trợ HTTP/3, lỗi thử nghiệm là **thiếu năng lực client**, không chứng minh firewall UDP/443 bị chặn.

Trong hệ thống dùng Alt-Svc hoặc HTTPS DNS records để công bố HTTP/3, hãy ghi rõ quá trình discovery. Một API không hỗ trợ HTTP/3 có thể hoạt động hoàn toàn bình thường qua HTTP/2 hoặc HTTP/1.1; việc ép HTTP/3 tới nó thất bại **không phải** lỗi vận hành nếu HTTP/3 chưa được triển khai.

### 5.2. So QUIC và TCP cùng ứng dụng có kiểm soát

Nếu dịch vụ hỗ trợ cả hai:

```bash
# HTTP/3 qua QUIC/UDP nếu curl hỗ trợ
curl --http3-only -sS --connect-timeout 5 --max-time 15 \
  -o /dev/null -w 'h3=%{http_version} status=%{http_code}\n' \
  https://api.example.test/health

# HTTP/2 qua TCP/TLS (phép đo đối chứng riêng)
curl --http2 -sS --connect-timeout 5 --max-time 15 \
  -o /dev/null -w 'h2=%{http_version} status=%{http_code}\n' \
  https://api.example.test/health
```

Cần kiểm tra protocol trả về, IP đích, source IP, proxy, VPN, cùng URL và thời điểm. Nếu HTTP/2/TCP hoạt động còn HTTP/3/UDP timeout, giả thuyết về **đường UDP/443, UDP NAT/firewall, QUIC listener hoặc QUIC handshake** đáng kiểm tra. Chưa thể khẳng định UDP bị block: có thể server không triển khai H3, version/policy không tương thích, MTU/fragmentation, anti-amplification, NAT rebinding hoặc LB routing khác.

**Tại phía server/LB:** kiểm tra QUIC listener UDP/443, log handshake/Retry/version negotiation/TLS, policy WAF, source IP sau NAT và khả năng route trả về. Trong QUIC, connection ID có thể giúp ghép các packet khi IP/port thay đổi, còn NAT/ECMP có thể thay đổi đường; không chỉ dùng TCP-style 5-tuple cứng nhắc.

### 5.3. Capture QUIC có gì khác TCP?

```bash
sudo tcpdump -i enp2s0 -nn -tttt -c 80 \
  'host 203.0.113.20 and udp port 443'
```

Trên client, **nếu thấy UDP/443 đi ra**, mới biết datagram đã đi qua điểm đo. **Nếu không thấy UDP/443 quay lại**, chưa biết gói đến LB chưa hoặc bị mất chiều về. Capturing `tcp port 443` không đo được QUIC.

Không sử dụng `nc -u -z 203.0.113.20 443` làm kết luận về khả năng mở HTTP/3. `nc` không thực hiện QUIC Initial, TLS handshake, HTTP/3 framing và xác minh response.

### 5.4. Khi QUIC bị ảnh hưởng bởi MTU và mạng trung gian

QUIC có yêu cầu về kích thước UDP datagram trong các bước thiết lập kết nối và cơ chế khám phá PMTU. Một số path/firewall có thể gây drop với gói UDP lớn hoặc xử lý ICMP Packet Too Big không phù hợp. Khi quan sát chỉ thấy client Initial đi ra, kiểm tra MTU/tunnel, kích thước UDP, retransmission PTO, firewall/NAT timeout và anti-amplification bên server, thay vì vội tắt QUIC.

**Không suy từ “HTTP/2/TCP thành công” rằng DNS, TLS, policy, backend của HTTP/3 đều giống hệt.** Hai protocol có thể đi qua listener, LB pool hoặc đường xử lý khác.

## 6. Trường hợp dịch vụ UDP không được thiết kế để phản hồi

Một số ứng dụng dùng UDP **một chiều**. Ví dụ truyền syslog UDP/514: máy gửi log có thể gửi bản tin syslog hợp lệ nhưng protocol/triển khai **không yêu cầu server trả ACK ở mức UDP**. Khi đó, không có response không phải là lỗi.

```text
Syslog sender                  Collector
     |--- UDP/514 syslog ------->|
     |                            |
     |      Không có UDP ACK      |
     |    ở giao thức syslog UDP  |
```

Với dạng này, cách xác minh hợp lệ là:

1. Tạo **một thông điệp log thử đã được phê duyệt** với format, facility/severity, timestamp và identifier rõ ràng; không tự tạo traffic rác.
2. Tại nguồn, xem công cụ/log agent đã gửi datagram tới collector IP/port nào.
3. Tại collector, kiểm tra **log thực sự được nhận và parse**, hoặc capture ingress đúng thời gian; phân biệt log đã nhận với log đã lưu vào hệ thống phân tích.
4. Nếu collector nhận nhưng không có log trong index, kiểm tra parser, pipeline, disk/queue/retention; không quy thành lỗi UDP.
5. Nếu collector không thấy gói, so source IP, firewall, routing, NAT và capture đa điểm.

Tương tự, RTP/UDP media thường cần đánh giá **luồng dữ liệu, sequence number, timestamp, jitter/loss và thống kê receiver/RTCP khi được triển khai**, không đợi một response kiểu TCP. Một dịch vụ UDP tự thiết kế có thể quy định ACK ở tầng ứng dụng; nếu vậy phải đối chiếu theo đặc tả riêng của nó.

**DHCP** cũng không thể thử bằng “gửi vài bytes đến UDP/67”. DHCPv4 sử dụng thông điệp đúng cấu trúc, transaction ID (`xid`), địa chỉ phần cứng/client identity, option, và cơ chế broadcast/relay; client thường dùng UDP/68, server UDP/67. Thực hiện DHCP test không đúng hoặc quá nhiều có thể gây side effect (lease, broadcast traffic). Chỉ dùng DHCP client/diagnostic hợp lệ trong lab hoặc cửa sổ được phép, và đọc `DISCOVER/OFFER/REQUEST/ACK` theo flow thực.

**STUN** là một ví dụ khác của UDP request/response có cấu trúc: Binding Request mang message type, magic cookie `0x2112A442` và transaction ID 96 bit; success response có thể chứa `XOR-MAPPED-ADDRESS`. Không gửi bytes tùy ý tới UDP/3478 rồi xem im lặng là đóng cổng; dùng STUN client tương thích và endpoint được phép, xác minh response khớp transaction ID.

## 7. Thiết kế phép thử và quan sát đủ hai chiều

### 7.1. Chỉ thử trong phạm vi được phép

Bắt đầu từ sự cố: một client/ứng dụng, một FQDN/IP, một UDP service/port và khoảng thời gian cụ thể. Chọn **truy vấn đọc** có response dự kiến, một lần hoặc số lần nhỏ theo timeout đã định.

Không chạy sweep UDP trên diện rộng hoặc flood một server để phân biệt open/closed; UDP và ICMP có rate limiting, scanning dễ tạo tải và kết quả khó diễn giải. Nếu dùng `nmap -sU` trong phạm vi có quyền, trạng thái `open|filtered` **không phải** kết luận port mở; với nhiều dịch vụ không có response, scanner không phân biệt được open với filtered. Probe dịch vụ đúng định dạng cho kết quả mạnh hơn.

### 7.2. Một lượt đo đủ thông tin

```text
T0: ghi clock, source IP/interface, route, ứng dụng và request ID
T1: phát datagram yêu cầu hợp lệ
T2: ghi thời điểm server nhận nếu có quyền quan sát
T3: ghi quyết định xử lý, response/error hoặc không phản hồi theo design
T4: ghi response đến phía client, kiểm tra ID/nội dung/status
T5: nếu không có reply, kiểm tra log/capture chiều đi và chiều về
```

Một UDP response có thể đến trễ, mất, lặp hoặc **đến không theo thứ tự**; yêu cầu phải xác thực/correlate response theo transaction ID và peer phù hợp. Không tự ghép reply của lần retry trước với request sau. Với protocol không có transaction ID, cần dựa vào sequence, timestamp, request body/hash và context theo đặc tả.

### 7.3. Bắt packet ở client và ở server

**Client Linux:**

```bash
date --iso-8601=seconds
sudo tcpdump -i enp2s0 -nn -tttt -c 40 \
  'host 192.0.2.53 and udp port 53'
```

**Server/resolver Linux được phép truy cập:**

```bash
date --iso-8601=seconds
sudo tcpdump -i eth0 -nn -tttt -c 40 \
  'udp port 53 and host 10.20.8.17'
```

Chú ý nếu có NAT, server thấy **IP/cổng sau NAT**, nên filter theo IP trước NAT có thể sai. Xem log dịch NAT/conntrack, so timestamp và DNS query ID để liên hệ phiên hai phía. Nếu server có địa chỉ quản trị/vùng riêng, xác minh đúng interface và không quét gói nhạy cảm vượt phạm vi.

Để quan sát ICMP lỗi liên quan:

```bash
sudo tcpdump -i enp2s0 -nn -tttt -c 50 \
  '(host 192.0.2.53 and udp port 53) or icmp or icmp6'
```

Đây là **filter định hướng**, ICMP có thể chứa trích đoạn datagram gốc nên cần xem type/code, source và các địa chỉ/port nhúng để ghép đúng phép thử. Thông báo ICMP có thể bị rate-limit/chặn; không có ICMP không chứng minh cổng mở.

### 7.4. Nhận biết ICMP Port Unreachable

Với IPv4, một host không có process chấp nhận UDP ở cổng đích có thể trả **ICMP Destination Unreachable, code 3 (Port Unreachable)**; firewall/router cũng có thể tạo thông điệp từ chối. Với IPv6, ICMPv6 Destination Unreachable có code riêng cho Port Unreachable. Không đánh đồng IP nguồn của ICMP với ứng dụng thực gây lỗi nếu đi qua NAT/middlebox.

```text
Client                Router/Firewall               Server
  |--- UDP request ------------->--------------------->|
  |<-------- ICMP Port Unreachable (nếu có) ------------|
```

Diễn giải an toàn: thiết bị gửi ICMP báo datagram **không được chấp nhận/chuyển tiếp** theo lý do cụ thể tại điểm đó. Để biết server không lắng nghe, cần đối chiếu listener, capture ingress và policy. Một số hệ điều hành chuyển lỗi ICMP tới socket UDP ở thời điểm gửi/nhận kế tiếp; cách chương trình báo lỗi phụ thuộc OS và socket API, **không có chung mã “connection refused” cho mọi ứng dụng UDP**.

### 7.5. Điểm nào có thể nuốt response?

| Điểm quan sát | Query | Response | Giả thuyết và bước tiếp |
| --- | --- | --- | --- |
| Client | Không thấy gửi | Không thấy | App chưa gửi, DNS/client path khác, source/interface/filter sai; xem client log. |
| Client | Thấy gửi | Không thấy | Không biết chiều nào lỗi; kiểm tra gateway/server. |
| Server ingress | Thấy query | Không thấy reply ở egress | App không parse/ACL/rate-limit, thiết kế một chiều hoặc lỗi xử lý. |
| Server ingress/egress | Thấy query | Thấy reply đi ra | Xác minh đường trả về, NAT translation, firewall state và capture client. |
| Client | Thấy query/reply | App vẫn timeout | Reply không khớp transaction ID/source, lỗi parse, race/retry, cache hoặc ứng dụng. |
| Gateway | Thấy drop counter hoặc log policy theo 5-tuple | Không đi qua | Xác minh ACL/NAT/route ở đúng điểm; không thay rule diện rộng theo suy đoán. |

**Ràng buộc thời gian:** log đồng hồ khác múi giờ hoặc lệch vài giây rất dễ làm sai kết luận. Ghi ISO 8601 có offset, clock sync và khoảng đo; nếu log phía server dùng UTC, quy đổi đúng để ghép flow.

## 8. Những nguyên nhân UDP thường bị hiểu nhầm

### 8.1. “Firewall cho TCP cùng cổng nên UDP cũng thông”

TCP và UDP là hai protocol IP khác nhau. ACL cho TCP/443 không đương nhiên cho UDP/443. QUIC/HTTP/3 có thể thất bại dù HTTPS HTTP/2 qua TCP/443 thành công. Tương tự, `Test-NetConnection -Port 53` đo TCP chứ không xác minh UDP DNS.

Kiểm tra chính sách đúng **protocol/port/source/destination/direction**, zone/VRF và NAT flow. Với firewall stateful, UDP thường dùng timeout cho trạng thái luồng; reply tới cổng nguồn động có thể bị chặn nếu state timeout hoặc đi qua đường bất đối xứng.

### 8.2. “Không có reply thì chắc port đóng”

Nhiều dịch vụ UDP từ chối payload sai, yêu cầu xác thực, giới hạn tốc độ hoặc không gửi reply theo thiết kế. Không có ICMP Port Unreachable **không** có nghĩa port open. Một phản hồi `REFUSED`/KoD/protocol error chứng minh đã có xử lý giao thức nhưng không phải phép thử dịch vụ thành công.

### 8.3. “Một datagram được gửi thì ứng dụng đích đã nhận”

`sendto()` thành công chỉ phản ánh trạng thái local. Datagram có thể bị drop trên Wi-Fi, tunnel, router, firewall, queue hoặc server. Đo counters/packets ingress và application log phía nhận, không chỉ xem exit code sender.

### 8.4. “Bản tin lớn không tới là dịch vụ lỗi”

UDP datagram kích thước lớn có thể gây IPv4 fragmentation hoặc phụ thuộc Path MTU/IPv6 PMTU; mảnh bị mất làm datagram không thể tái lắp. EDNS, DNSSEC, QUIC và VPN encapsulation có thể nhạy với kích thước gói. Thu packet lengths, fragmentation flags, ICMP Fragmentation Needed/Packet Too Big và so kích thước request/response. Không thay đổi MTU toàn hệ thống nếu chưa biết đường bị ảnh hưởng và giải pháp phù hợp.

### 8.5. “Request/response đúng nhưng kết quả ứng dụng vẫn lỗi”

DNS `NXDOMAIN`, NTP báo unsynchronized, STUN error, HTTP/3 trả `403` là những phản hồi ở cấp giao thức. Đường UDP có trao đổi nhưng policy, dữ liệu hoặc ứng dụng có vấn đề. Cần chuyển nhánh theo **response semantics**, không tăng timeout hoặc mở firewall.

### 8.6. “QUIC là UDP thuần nên không thể có kết nối”

UDP không có handshake ở tầng vận chuyển, nhưng **QUIC tự xây dựng trạng thái kết nối**, xác thực địa chỉ và trao đổi khóa. Sự thất bại của handshake QUIC khác với việc host không phản hồi một UDP datagram vô nghĩa. Dùng client QUIC thật, xem version/Retry/TLS và log QUIC endpoint.

## 9. Tình huống thực tế giả định

### Tình huống A — Kiểm tra DNS bằng payload sai nên kết luận nhầm

**Hiện tượng:** Một người chạy `echo hello | nc -u ... 53` không thấy reply và báo “UDP/53 closed”. Trong cùng thời điểm, `dig @resolver api.lab.example.test A` lại trả `NOERROR` và A hợp lệ.

**Phân tích:** gói `hello` không phải DNS query có cấu trúc; không nhận response là điều có thể xảy ra. `dig` với request hợp lệ mới là bằng chứng về khả năng phục vụ DNS ở thời điểm đó. Nếu ứng dụng thật còn lỗi, so FQDN, resolver/view, query type và bước sau DNS.

### Tình huống B — DNS UDP query tới server nhưng client timeout

**Hiện tượng:** Client gửi DNS query ID 39144 từ `10.20.8.17:54321` tới `192.0.2.53:53`. Capture tại resolver thấy request và response trong 15 ms, nhưng client không nhận. Gateway có SNAT và policy stateful.

**Phân tích:** server đã xử lý và phát response tại điểm đo. Hãy đối chiếu source/destination trước/sau NAT, firewall reply state, route chiều về và capture client. Không restart DNS server chỉ vì client timeout; cần xác định đoạn response không tới.

### Tình huống C — HTTP/2 ổn, HTTP/3 không bắt tay

**Hiện tượng:** Cùng FQDN/IP, `curl --http2` qua TCP/443 trả 200, `curl --http3-only` qua UDP/443 không hoàn tất QUIC handshake. Capture client cho thấy UDP datagram đi ra, chưa thấy packet QUIC trả về.

**Phân tích:** ưu tiên so server có hỗ trợ H3 không, QUIC listener UDP/443, firewall/NAT, LB policy, MTU và server handshake logs. Không kết luận “UDP bị chặn” chỉ từ một capture; gói có thể không tới server, server có thể không hỗ trợ version, hoặc phản hồi mất chiều về. Kiểm chứng H3 có được triển khai/được phép trước khi coi đây là incident.

### Tình huống D — Syslog UDP không có ACK nhưng log đã nhận

**Hiện tượng:** Sender gửi bản tin syslog hợp lệ tới collector UDP/514; lệnh gửi không nhận response nhưng collector ghi nhận dòng log trong pipeline.

**Phân tích:** đây có thể là hoạt động bình thường của syslog UDP một chiều. Tiêu chí thành công là collector **đã nhận, parse và lưu đúng log**, không phải có packet reply. Nếu index thiếu log, kiểm tra pipeline và thời gian, không tự gán nguyên nhân cho network.

### Tình huống E — NTP nhận reply nhưng không đủ chất lượng

**Hiện tượng:** NTP client nhận UDP reply hợp lệ từ máy chủ, song máy chủ báo trạng thái không đồng bộ hoặc bị rate-limit/KoD.

**Phân tích:** đường request/response đã có hoạt động ở mức nào đó, nhưng **không chứng minh dịch vụ thời gian sẵn sàng sử dụng**. Kiểm tra LI/stratum, response status, chính sách nguồn, rate-limit và log. Không chỉ dựa vào việc có packet trả để đánh dấu NTP healthy.

## 10. Mẫu biên bản phép thử UDP hợp lệ

Ví dụ YAML dưới đây là **dữ liệu giả định**. Khi thực hành, thay nguồn/đích bằng hệ thống được phép thử và ghi rõ giao thức thực:

```yaml
incident_id: NET-UDP-20261208-002
topic: "Kiểm tra UDP bằng request hợp lệ"
status: "investigating"
symptom: "Truy vấn DNS có lúc timeout"
impact: "Một client VPN A; phạm vi khác đang xác minh"
time_window:
  from: "2026-12-08T09:00:01+07:00"
  to: "2026-12-08T09:02:00+07:00"
  clock_sync: "chưa xác minh"
client:
  host: "client-vpn-07"
  interface: "enp2s0"
  local_ip: "10.20.8.17"
  vpn: "VPN A"
destination:
  service: "DNS recursive"
  remote_ip: "192.0.2.53"
  transport: "UDP"
  port: 53
request:
  tool: "dig"
  query_name: "api.lab.example.test"
  query_type: "A"
  query_id: 39144
  format_valid: true
  timeout_seconds: 2
  attempts: 1
  side_effect: "read-only query"
client_capture:
  source_port: 54321
  query_seen: true
  matching_response_seen: false
server_capture:
  request_seen: true
  response_seen: true
  server_response_status: "NOERROR"
  response_matched_by: "DNS ID, question, 5-tuple, timestamp"
nat:
  mapping: "chưa xác minh"
  reply_state: "chưa xác minh"
observed:
  - "Request đúng cấu trúc DNS và đã tới resolver"
  - "Resolver phát response nhưng client chưa thấy ở điểm đo"
not_proven:
  - "Chưa xác định nơi response bị mất"
  - "Chưa đủ chứng cứ kết luận firewall hay NAT là nguyên nhân"
next_action: >-
  So response trên các điểm ingress/egress firewall,
  đối chiếu UDP NAT mapping, policy state và route chiều về
  trong đúng cửa sổ thời gian; thử lại với cùng FQDN/type.
changes_made: "Không"
owner: "đội DNS và đội network/egress"
```

**Lưu ý:** các cổng nguồn/transaction ID chỉ mang tính minh họa; trong một incident thật, phải lấy chúng từ packet/log thực. Nếu đang kiểm tra syslog UDP một chiều hoặc QUIC, cấu trúc `request`, kỳ vọng reply và tiêu chí healthy **phải đổi theo giao thức**. Không sao chép template DNS vào mọi loại UDP.

## 11. Bài tập và đáp án định hướng

### Bài A — Dùng `nc -u` cho DNS

**Đề bài:** UDP/53 không phản hồi chuỗi `hello` do `nc -u` gửi. Có thể kết luận firewall chặn hay service không chạy?

**Đáp án định hướng:** Không. Payload không phải DNS query hợp lệ. Dùng `dig @resolver qname A` với timeout/tries rõ, đọc RCODE và phản hồi, kèm capture ở client/server nếu có lỗi. Phân biệt `REFUSED` hoặc `NXDOMAIN` với timeout.

### Bài B — UDP/53 không có response tại client

**Đề bài:** Client thấy đã gửi DNS query hợp lệ; không có phản hồi trong 2 giây, nhưng server capture thấy query và reply.

**Đáp án định hướng:** Không nên restart DNS resolver trước. Xác minh DNS ID, cổng nguồn, NAT mapping, firewall reply state và đường trả về; capture ở gateway và client. Có khả năng lỗi ở chiều về hoặc thiết bị trung gian, không chỉ phía server.

### Bài C — TCP/443 thành công nhưng QUIC không

**Đề bài:** HTTPS qua TCP/443 tốt, HTTP/3 qua UDP/443 timeout, đội trực khẳng định “ISP chặn QUIC”.

**Đáp án định hướng:** Chưa đủ bằng chứng. Xác nhận curl hỗ trợ H3, endpoint có H3 listener, đúng URL/IP/proxy, capture UDP tại client và LB, QUIC handshake logs, NAT/firewall/MTU. Nếu endpoint không hỗ trợ H3, phép thử ép H3 thất bại là đúng thiết kế.

### Bài D — NTP có reply nhưng thời gian chưa đồng bộ

**Đề bài:** Một NTP server trả response từ UDP/123 nhưng client không chọn nó làm nguồn đồng bộ.

**Đáp án định hướng:** Kiểm tra response NTP fields, origination correlation, LI/stratum, offset/delay, authentication, KoD/rate-limit và chính sách client. Có reply chứng minh trao đổi cơ bản, không chứng minh chất lượng dịch vụ thời gian đạt yêu cầu.

### Bài E — Syslog không gửi ACK

**Đề bài:** Agent gửi log UDP/514, không thấy UDP packet trả về. Collector xác nhận đã nhận và lưu thông điệp.

**Đáp án định hướng:** Đây là hành vi bình thường với syslog UDP một chiều. Tiêu chí thành công là log đến collector và được xử lý, không phải ACK. Không mở cổng phản hồi hoặc tăng timeout chỉ để chờ gói không được thiết kế tồn tại.

### Bài F — Một truy vấn UDP nhỏ chạy, gói lớn thất bại

**Đề bài:** DNS query A ngắn thành công; khi query DNSSEC lớn, client timeout và có dấu hiệu UDP truncation/fragmentation.

**Đáp án định hướng:** So EDNS payload size, cờ `TC`, fallback TCP/53, MTU/fragment loss, ICMP liên quan, firewall path và log resolver. Không kết luận DNSSEC key sai hoặc server chết nếu dữ liệu gợi ý lỗi transport/kích thước. Thay đổi cấu hình phải qua phép đo đối chứng có kiểm soát.

## Checklist kiểm tra UDP ngoài hiện trường

1. Đã xác định **chính xác giao thức ứng dụng**, phiên bản, địa chỉ IP/port, và service có kỳ vọng phản hồi không?
2. Request đã dùng **client/tool đúng chuẩn**, đúng message type, identifier, field bắt buộc và quyền truy cập chưa?
3. Đã ghi IP nguồn/đích, cổng nguồn/đích, interface, IP family, VPN/NAT, timestamp và timeout/retry chưa?
4. Đã xác minh datagram thật được phát ra interface dự kiến, không chỉ dựa vào exit code sender chưa?
5. Nếu có response, đã kiểm tra **ID/nguồn/status/nội dung** có khớp với request chưa?
6. Nếu không có response, đây có phải protocol một chiều, payload không hợp lệ, ACL/rate limit hoặc reply bị drop không?
7. Đã phân biệt ICMP Port Unreachable, DNS RCODE, QUIC handshake failure và ứng dụng timeout chưa?
8. Nếu có NAT, đã ghép flow trước/sau SNAT và đường trả về chưa?
9. Nếu đích ở môi trường production, phép thử có read-only, giới hạn lưu lượng và được phê duyệt không?
10. Bằng chứng đã đủ để quyết định **bước đo tiếp theo** trước khi thay firewall, timeout, MTU hay cấu hình dịch vụ chưa?

## Ghi nhớ

**UDP không có tín hiệu “connect thành công” chung như TCP.** Muốn kiểm tra một dịch vụ UDP, phải gửi request đúng định dạng, hiểu chính sách/xác thực và kỳ vọng response của chính giao thức đó. DNS cần query có cấu trúc và đọc RCODE; NTP cần client request và kiểm tra trạng thái thời gian; QUIC/HTTP/3 phải có handshake/request QUIC thật; syslog UDP có thể không trả lời theo thiết kế. Khi timeout, thu capture và log theo đúng source/destination/port, so hai chiều, kiểm tra NAT/firewall, kích thước gói và dữ liệu ứng dụng. **Không có phản hồi không đồng nghĩa port đóng; có phản hồi cũng chưa chắc dịch vụ đạt mục tiêu nghiệp vụ.**
