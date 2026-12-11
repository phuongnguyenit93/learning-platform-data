# DNS dùng UDP và chuyển sang TCP trong những tình huống nào

DNS truyền thống thường gửi truy vấn và nhận câu trả lời qua UDP cổng 53 vì phần lớn truy vấn ngắn, cần ít vòng trao đổi và không cần duy trì kết nối. Tuy nhiên, DNS cũng phải hỗ trợ TCP cổng 53. Khi câu trả lời UDP bị cắt ngắn và server đặt cờ **TC (Truncated)**, resolver thường gửi lại truy vấn qua TCP để nhận đầy đủ dữ liệu. TCP cũng được dùng cho các tác vụ như chuyển vùng DNS (AXFR) và cho những cấu hình resolver chủ động chọn TCP.

Việc chọn UDP hay TCP phụ thuộc kích thước thông điệp, khả năng truyền qua đường mạng, loại truy vấn và chính sách resolver. EDNS(0) cho phép DNS quảng bá kích thước UDP payload lớn hơn giới hạn 512 byte cổ điển, nhưng datagram quá lớn vẫn có thể bị phân mảnh hoặc bị chặn. TCP cung cấp luồng tin cậy và hỗ trợ thông điệp DNS lớn hơn, đổi lại cần thiết lập kết nối và quản lý trạng thái.

Sau bài học, bạn có thể:

- Giải thích vì sao DNS truyền thống thường bắt đầu bằng UDP.
- Mô tả giới hạn 512 byte cổ điển và vai trò của EDNS(0).
- Nhận biết cờ TC và quy trình resolver thử lại truy vấn qua TCP.
- Phân tích ảnh hưởng của DNSSEC, kích thước phản hồi và IP fragmentation.
- Giải thích DNS over TCP dùng tiền tố độ dài 2 byte để đóng khung thông điệp.
- Phân biệt truy vấn thông thường, zone transfer và các giao thức DNS mã hóa.
- Kiểm tra lựa chọn UDP/TCP bằng `dig`, `nslookup`, Wireshark và tcpdump.

## 1. Vì sao DNS thường bắt đầu bằng UDP?

DNS phân giải tên thành địa chỉ IP và cung cấp nhiều loại bản ghi khác. Một truy vấn phổ biến như hỏi bản ghi A hoặc AAAA thường nhỏ, và câu trả lời thường cũng vừa trong một datagram UDP. UDP phù hợp vì:

- Không cần bắt tay TCP trước khi gửi truy vấn.
- Một truy vấn và một phản hồi thường có thể trao đổi trong một cặp datagram.
- Không cần duy trì trạng thái kết nối cho mỗi lần hỏi tên ngắn.
- Header UDP nhỏ và cách vận hành đơn giản.
- Resolver có thể xử lý nhiều truy vấn độc lập với chi phí kết nối thấp.

Trong DNS truyền thống, client thường gửi truy vấn từ một cổng UDP tạm thời đến cổng UDP 53 của DNS server. Server trả lời từ cổng 53 về cổng nguồn của client. DNS transaction ID trong thông điệp giúp ghép phản hồi với truy vấn; resolver cũng kiểm tra thông tin câu hỏi và endpoint để tránh chấp nhận phản hồi không liên quan.

```text
Stub resolver                  Recursive resolver
     |                                  |
     |--- UDP, source port ephemeral -->| UDP destination port 53
     |                                  |
     |<-- UDP response -----------------| source port 53
     |                                  |
```

UDP không có nghĩa DNS bỏ qua độ tin cậy hoàn toàn. Resolver có timeout và có thể thử lại hoặc hỏi server khác khi không nhận phản hồi. Tuy nhiên, UDP không tự xác nhận hay retransmit datagram; chính logic DNS resolver quyết định cách retry.

## 2. Giới hạn 512 byte của DNS qua UDP

DNS cổ điển quy định kích thước thông điệp UDP tối đa 512 byte. Nếu câu trả lời lớn hơn mức server có thể gửi theo giới hạn mà client quảng bá, server có thể chỉ gửi một phần và đặt bit **TC** trong DNS header để báo phản hồi bị cắt ngắn.

DNS header có trường Flags, trong đó TC là một bit. Khi TC bằng 1, client biết câu trả lời hiện tại chưa đầy đủ. Resolver có thể mở kết nối TCP đến cùng DNS server và gửi lại truy vấn để lấy toàn bộ câu trả lời.

Ví dụ, một truy vấn A thông thường có thể trả một vài địa chỉ IPv4 và vừa trong 512 byte. Nhưng câu trả lời chứa nhiều bản ghi TXT, nhiều địa chỉ, DNSSEC signatures hoặc dữ liệu bổ sung có thể lớn hơn đáng kể.

Giới hạn 512 byte là giới hạn UDP cổ điển trước EDNS(0), không phải giới hạn chung của mọi DNS message. TCP DNS dùng cơ chế đóng khung riêng và có thể mang DNS message lớn hơn.

## 3. EDNS(0) mở rộng kích thước UDP payload

EDNS(0) (Extension Mechanisms for DNS) cho phép client quảng bá khả năng nhận DNS UDP payload lớn hơn 512 byte. Client thực hiện điều này bằng một pseudo-resource record loại OPT trong Additional section của truy vấn. Trường UDP payload size trong OPT cho biết kích thước UDP payload tối đa mà client sẵn sàng nhận.

Ví dụ, resolver có thể quảng bá 1232 byte hoặc 4096 byte. Server có thể dùng giá trị đó để quyết định có thể gửi phản hồi UDP lớn đến mức nào trước khi cần cắt ngắn hoặc chuyển sang TCP.

EDNS(0) giúp giảm số lần phải chuyển sang TCP cho các phản hồi lớn vừa phải. Tuy nhiên, giá trị quảng bá không bảo đảm đường truyền thực sự chuyển được datagram có kích thước đó. Path MTU, tunnel, firewall và thiết bị mạng trung gian vẫn có thể giới hạn packet.

### 3.1. Vì sao nhiều resolver chọn khoảng 1232 byte?

Một giá trị thường gặp là 1232 byte cho UDP payload DNS. Đây là mức được tính từ MTU IPv6 tối thiểu 1280 byte, trừ 40 byte IPv6 base header và 8 byte UDP header:

\[
1280 - 40 - 8 = 1232\text{ byte}
\]

Mục tiêu là giảm khả năng UDP response bị IP fragmentation trên đường có thể chỉ hỗ trợ MTU IPv6 tối thiểu. Đây là lựa chọn thận trọng thường được dùng trong cấu hình hiện đại, không phải cam kết mọi đường mạng đều không phân mảnh hoặc mọi resolver đều phải quảng bá đúng 1232 byte.

Một số resolver hoặc môi trường có thể dùng giá trị khác. Điều quan trọng là kích thước EDNS được quảng bá phải phù hợp với mạng thực tế và cách resolver xử lý phản hồi lớn.

## 4. Cờ TC và quy trình chuyển từ UDP sang TCP

Quy trình fallback phổ biến diễn ra như sau:

1. Resolver gửi truy vấn DNS qua UDP cổng 53, có thể kèm OPT record quảng bá kích thước payload.
2. Server tạo câu trả lời.
3. Nếu câu trả lời vừa trong giới hạn UDP được chấp nhận, server gửi phản hồi UDP đầy đủ.
4. Nếu câu trả lời không thể gửi đầy đủ qua UDP theo giới hạn áp dụng, server gửi phần phản hồi bị cắt và đặt `TC=1`.
5. Resolver nhận phản hồi có TC, thiết lập TCP đến server DNS và gửi lại truy vấn.
6. Server trả lời qua TCP; resolver đọc đủ thông điệp rồi tiếp tục xử lý.

```mermaid
sequenceDiagram
    participant R as Resolver
    participant D as DNS server
    R->>D: DNS query qua UDP/53 (có thể có EDNS)
    D-->>R: UDP response, TC=1
    Note over R: Phản hồi chưa đầy đủ
    R->>D: TCP SYN đến port 53
    D-->>R: SYN-ACK
    R->>D: ACK; TCP connection established
    R->>D: DNS query qua TCP
    D-->>R: DNS response đầy đủ qua TCP
    Note over R: Đọc đủ message và xử lý câu trả lời
```

Fallback TCP là phản ứng tiêu chuẩn khi resolver nhận được phản hồi có cờ TC. Resolver có thể có chính sách riêng về retry, chọn server khác hoặc giới hạn thời gian, nhưng không nên giả định mọi trường hợp UDP timeout đều tự động chuyển sang TCP.

## 5. TC khác với timeout hoặc mất gói

Đây là khác biệt quan trọng khi chẩn đoán:

| Quan sát | Ý nghĩa | Hành động có thể xảy ra |
|---|---|---|
| UDP response có `TC=1` | Server chủ động báo câu trả lời bị cắt ngắn | Resolver thường thử lại cùng truy vấn qua TCP |
| Không có UDP response | Query hoặc response có thể bị mất, bị lọc hoặc server không phản hồi | Resolver chờ timeout, retry hoặc hỏi server khác theo chính sách |
| UDP response có `TC=0` nhưng ứng dụng báo lỗi | DNS message không bị đánh dấu truncate; lỗi có thể nằm ở nội dung, validation hoặc tầng khác | Kiểm tra RCODE, DNSSEC validation, parsing và log resolver |
| TCP connect đến port 53 thất bại | Fallback không thể hoàn tất qua đường TCP | Kiểm tra firewall, ACL, server listener và route |

Nếu UDP response bị phân mảnh IP và một fragment bị mất, receiver thường không nhận được toàn bộ IP datagram để đọc cờ TC. Trường hợp này có thể biểu hiện như timeout thay vì nhận được phản hồi truncate. Resolver có thể thử lại theo chính sách của nó, nhưng việc chuyển sang TCP không được bảo đảm chỉ vì mọi timeout UDP.

Do đó, khi thấy truy vấn UDP lặp lại nhưng không có TCP SYN, hãy kiểm tra xem resolver có nhận được DNS response với TC hay không. Nếu không có response, đó có thể là vấn đề loss/firewall chứ không phải fallback do TC.

## 6. DNSSEC làm phản hồi lớn hơn

DNSSEC bổ sung dữ liệu phục vụ xác minh tính xác thực và toàn vẹn của dữ liệu DNS, chẳng hạn DNSKEY, RRSIG, DS và NSEC/NSEC3. Các bản ghi chữ ký và khóa có thể làm câu trả lời lớn hơn nhiều so với câu trả lời DNS không ký.

Vì vậy, DNSSEC làm tăng khả năng một response vượt giới hạn UDP được quảng bá. EDNS(0) cho phép resolver nhận phản hồi UDP lớn hơn 512 byte; nếu response vẫn không vừa, server có thể đặt TC và resolver chuyển sang TCP.

DNSSEC và TCP giải quyết hai vấn đề khác nhau:

- DNSSEC xác minh dữ liệu DNS bằng chữ ký và chuỗi tin cậy.
- TCP cung cấp phương thức truyền dữ liệu theo luồng có xác nhận và retransmission.

TCP không tự xác minh dữ liệu DNS có đáng tin về mặt DNSSEC hay không. Ngược lại, DNSSEC không thay thế việc chọn transport hoặc xử lý packet loss.

## 7. Vì sao IP fragmentation làm DNS UDP dễ gặp sự cố?

Nếu DNS UDP response lớn hơn Path MTU, IP có thể phân mảnh packet. Để receiver nhận được datagram hoàn chỉnh, tất cả fragment cần đến và được tái lắp thành công. Chỉ cần một fragment bị mất hoặc bị firewall loại bỏ, toàn bộ UDP datagram có thể không được giao cho DNS resolver.

Điều này tạo ra một tình huống khó nhận biết: server đã gửi response, nhưng resolver không nhận được DNS message để thấy cờ TC. Resolver chỉ thấy timeout hoặc không có câu trả lời.

Các thiết bị mạng có thể chặn IP fragments vì chính sách firewall hoặc vì fragment filtering. Một số đường truyền cũng có MTU thấp hơn do VPN, tunnel hoặc encapsulation. Vì vậy, quảng bá EDNS payload quá lớn có thể làm tăng rủi ro fragmentation.

Một số biện pháp giảm rủi ro:

- Quảng bá kích thước EDNS UDP phù hợp với Path MTU, thường chọn mức thận trọng như 1232 byte trong nhiều môi trường Internet.
- Hỗ trợ TCP fallback đúng chuẩn.
- Đảm bảo firewall cho phép TCP/53 giữa resolver và DNS server.
- Dùng Path MTU Discovery và kiểm tra tunnel/overlay nếu có response lớn.
- Tránh giả định UDP response lớn luôn đi qua mạng thành công chỉ vì sender không báo lỗi.

## 8. DNS qua TCP hoạt động thế nào?

DNS message trên TCP được đóng khung bằng một trường độ dài 2 byte đứng trước mỗi DNS message. Trường này biểu thị độ dài DNS message theo byte, không bao gồm chính hai byte length prefix.

```text
TCP byte stream
+--------------------+-----------------------------+
| Length (16 bit)    | DNS message (Length bytes)  |
+--------------------+-----------------------------+
| Length (16 bit)    | DNS message tiếp theo       |
+--------------------+-----------------------------+
```

TCP là byte stream nên receiver không thể giả định một lần `recv()` sẽ trả đúng một DNS message. Nó cần đọc đủ hai byte prefix, giải mã độ dài, rồi đọc đủ số byte của message. Một lần đọc có thể trả về một phần prefix, một phần payload hoặc nhiều byte hơn phần đang cần.

DNS message length prefix là 16 bit, vì vậy trường này có thể biểu diễn độ dài tối đa 65.535 byte cho một DNS message trên TCP. Giới hạn này khác với giới hạn UDP cổ điển 512 byte.

TCP cũng cho phép tái sử dụng một kết nối cho nhiều truy vấn, hỗ trợ pipelining và tránh bắt tay TCP cho từng truy vấn. Resolver và server cần ghép response với query bằng DNS transaction ID và trạng thái tương ứng; không nên dựa vào giả định rằng mỗi `recv()` tương ứng một câu trả lời.

## 9. Khi nào DNS dùng TCP ngay từ đầu?

Không phải mọi DNS TCP connection đều là fallback sau TC. Một số trường hợp dùng TCP trực tiếp hoặc thường xuyên:

### 9.1. Zone transfer (AXFR)

AXFR dùng để truyền toàn bộ nội dung một DNS zone từ primary/master server đến secondary/slave server. Dữ liệu zone có thể rất lớn, gồm nhiều bản ghi và cần truyền liên tục. AXFR sử dụng TCP để hỗ trợ luồng dữ liệu dài và tin cậy; đây là trường hợp TCP được dùng theo thiết kế, không phải chỉ vì một UDP response bị truncate.

### 9.2. Incremental Zone Transfer (IXFR)

IXFR chỉ truyền những thay đổi kể từ một serial number đã biết, thường giúp giảm dữ liệu so với AXFR. IXFR thường được triển khai qua TCP trong hoạt động đồng bộ zone, nhưng giao thức có thể trao đổi qua UDP nếu thông điệp vừa và các điều kiện cho phép; nếu phản hồi không vừa, cơ chế truncate/fallback TCP có thể được áp dụng. Không nên đồng nhất IXFR với yêu cầu TCP tuyệt đối trong mọi tình huống.

### 9.3. Resolver chủ động chọn TCP

Quản trị viên hoặc thư viện có thể cấu hình resolver gửi truy vấn qua TCP để xử lý môi trường có UDP bị lọc, kiểm thử fallback hoặc đáp ứng chính sách mạng. Một số hệ thống cũng tái sử dụng TCP connection để giảm chi phí khi có nhiều truy vấn liên tiếp.

### 9.4. Response lớn hoặc môi trường có vấn đề với UDP

Khi resolver biết response có thể lớn, hoặc đã gặp vấn đề với UDP fragmentation/EDNS trên đường truyền, nó có thể thử TCP trực tiếp theo chính sách. TCP cũng có thể cần thiết khi truy vấn/response hoặc giao thức mở rộng tạo thông điệp vượt khả năng UDP thực tế.

## 10. TCP/53 phải được hỗ trợ, không chỉ UDP/53

Một lỗi cấu hình thường gặp là firewall chỉ cho phép UDP/53 vì phần lớn truy vấn DNS bình thường dùng UDP. Điều này làm truy vấn nhỏ vẫn hoạt động nhưng những response bị truncate không thể fallback, zone transfer thất bại hoặc các resolver bắt buộc TCP không hoạt động.

Ở cả hai chiều, chính sách mạng cần cho phép:

- UDP/53 cho truy vấn và phản hồi DNS truyền thống.
- TCP/53 cho fallback, zone transfer và truy vấn DNS dùng TCP.

Khi mở firewall, nên giới hạn nguồn/đích theo kiến trúc resolver và DNS server, đặc biệt với AXFR. Zone transfer cần được kiểm soát bằng ACL, TSIG hoặc cơ chế xác thực phù hợp; không nên mở AXFR công khai cho mọi client.

## 11. So sánh UDP và TCP trong DNS

| Tiêu chí | DNS qua UDP | DNS qua TCP |
|---|---|---|
| Cổng mặc định | UDP/53 | TCP/53 |
| Thiết lập | Không cần bắt tay kết nối | Cần TCP handshake |
| Đơn vị truyền | Một DNS message trong một UDP datagram | DNS message được đóng khung trong byte stream bằng length prefix 2 byte |
| Độ tin cậy vận chuyển | UDP không ACK/retransmit; resolver tự timeout/retry | TCP có sequence, ACK, retransmission và giao byte theo thứ tự |
| Kích thước | 512 byte theo DNS cổ điển; EDNS(0) cho phép quảng bá payload lớn hơn | Length prefix 16 bit cho phép DNS message tối đa 65.535 byte |
| Chi phí | Thấp cho truy vấn ngắn, độc lập | Cao hơn lúc mở kết nối, có thể giảm bằng connection reuse |
| Trường hợp thường gặp | Truy vấn và phản hồi nhỏ | TC fallback, AXFR, cấu hình TCP chủ động |
| Vấn đề cần chú ý | Timeout, fragmentation, EDNS và packet loss | Firewall TCP/53, handshake, connection management và stream framing |

TCP không phải luôn nhanh hơn UDP. Với một truy vấn ngắn, UDP thường có độ trễ thấp hơn vì không cần handshake. Nhưng khi cần truyền response lớn, tránh fragmentation hoặc lấy zone data, TCP có thể đáng tin cậy và hiệu quả hơn tổng thể.

## 12. Phân biệt DNS TCP truyền thống với DoT, DoH và DoQ

DNS qua TCP cổng 53 là DNS message truyền trực tiếp trên TCP, không tự mã hóa hoặc xác thực server bằng TLS. Các giao thức DNS mã hóa dùng transport khác:

| Giao thức | Transport thường dùng | Cổng thường gặp | Đặc điểm |
|---|---|---:|---|
| DNS truyền thống UDP | UDP | 53 | Truy vấn nhỏ, không mã hóa transport |
| DNS truyền thống TCP | TCP | 53 | Fallback, zone transfer và TCP query |
| DNS over TLS (DoT) | TLS trên TCP | 853 | Mã hóa kênh DNS giữa client và resolver |
| DNS over HTTPS (DoH) | HTTPS | 443 | DNS được gửi trong HTTP; HTTP/2 hoặc HTTP/3 tùy triển khai |
| DNS over QUIC (DoQ) | QUIC trên UDP | 853 | DNS message qua QUIC, có mã hóa và transport reliability của QUIC |

DoT/DoH/DoQ không đơn giản là DNS UDP đã chuyển sang TCP vì TC. Chúng là giao thức vận chuyển DNS riêng với cơ chế bảo mật và framing riêng. Khi điều tra, cần xác định đúng giao thức và cổng thay vì chỉ tìm UDP/53 hoặc TCP/53.

## 13. Thực hành với dig

`dig` cho phép chọn transport để quan sát hành vi DNS.

Truy vấn thông thường, mặc định dùng UDP nếu phù hợp:

```bash
dig example.net A
```

Quảng bá EDNS UDP payload 1232 byte và yêu cầu DNSSEC records:

```bash
dig +dnssec +bufsize=1232 example.net DNSKEY
```

Ép truy vấn qua TCP:

```bash
dig +tcp example.net DNSKEY
```

Để quan sát phản hồi bị truncate mà không tự động thử lại TCP, có thể dùng tùy chọn `+ignore` cùng kích thước UDP nhỏ trong môi trường kiểm thử:

```bash
dig +dnssec +bufsize=512 +ignore example.net DNSKEY
```

`+ignore` yêu cầu `dig` bỏ qua việc tự động retry TCP khi nhận phản hồi bị truncate, giúp quan sát cờ TC trong kết quả. Hành vi và output chi tiết phụ thuộc phiên bản BIND `dig`. Nếu server trả lời đầy đủ dưới 512 byte, truy vấn này không nhất thiết tạo ra TC.

Để xác minh TCP fallback, chạy lại truy vấn bằng `+tcp` và so sánh nội dung response. Trong môi trường thật, không nên giảm buffer tùy tiện nếu chưa hiểu tác động đến resolver và lưu lượng DNS.

## 14. Thực hành với nslookup trên Windows

Windows `nslookup` có thể ép dùng TCP bằng tùy chọn virtual circuit:

```powershell
nslookup -vc example.net 1.1.1.1
```

Trong chế độ tương tác, có thể dùng:

```text
nslookup
server 1.1.1.1
set vc
example.net
```

`set vc` yêu cầu dùng virtual circuit (TCP) cho truy vấn. Nếu bỏ tùy chọn này, `nslookup` thường dùng UDP khi phù hợp. Cú pháp và cách chọn server có thể khác giữa các phiên bản Windows; dùng `nslookup help` hoặc tài liệu trên hệ thống để xác nhận.

## 15. Quan sát fallback bằng Wireshark

Capture DNS giữa resolver và server, sau đó dùng các display filter:

```text
dns
udp.port == 53
tcp.port == 53
dns.flags.truncated == 1
```

Một chuỗi fallback điển hình có thể quan sát:

1. UDP query từ cổng nguồn tạm thời đến server port 53.
2. UDP response có cờ `TC=1`.
3. TCP SYN đến cùng server port 53.
4. TCP three-way handshake hoàn tất.
5. DNS query được gửi lại trong TCP stream.
6. DNS response đầy đủ được trả qua TCP.

Với TCP, Wireshark thường tái lắp byte stream và giải mã DNS dựa trên length prefix. Nếu capture thiếu segment, có thể thấy cảnh báo TCP reassembly hoặc DNS message chưa đầy đủ.

Khi thấy UDP query lặp lại nhưng không có TCP SYN, hãy kiểm tra response có TC không. Nếu không có response, đây có thể là timeout do packet loss hoặc firewall. Nếu có TC nhưng TCP SYN không xuất hiện, resolver có thể chưa thử TCP, bị chặn ở local policy hoặc capture không thấy đúng giao diện/chiều.

## 16. Bắt DNS bằng tcpdump

Trên Linux, bắt cả UDP và TCP cổng 53:

```bash
sudo tcpdump -nn -i any '(udp port 53 or tcp port 53)' -s 0 -w dns-transport.pcap
```

Xem nhanh packet:

```bash
sudo tcpdump -nn -vv '(udp port 53 or tcp port 53)'
```

Nếu cần phân tích một resolver cụ thể, giới hạn địa chỉ nguồn/đích để giảm nhiễu:

```bash
sudo tcpdump -nn -i any 'host 192.0.2.53 and (udp port 53 or tcp port 53)' -s 0 -w dns-resolver.pcap
```

Thay địa chỉ ví dụ bằng DNS server cần điều tra. Capture trên resolver có thể không nhìn thấy lưu lượng giữa stub client và recursive resolver nếu hai thành phần ở máy khác hoặc dùng DoH/DoT.

## 17. Quy trình chẩn đoán khi DNS UDP hoạt động nhưng TCP thất bại

Triệu chứng thường gặp: truy vấn A/AAAA nhỏ thành công, nhưng truy vấn DNSSEC hoặc câu trả lời lớn timeout.

1. **Xác định loại truy vấn:** so sánh response nhỏ với DNSKEY, TXT hoặc truy vấn có nhiều bản ghi.
2. **Kiểm tra EDNS:** xem OPT record và UDP payload size client quảng bá.
3. **Kiểm tra TC:** xác định server có trả response `TC=1` hay không.
4. **Kiểm tra TCP/53:** xem resolver có gửi SYN và server có trả SYN-ACK không.
5. **Kiểm tra firewall hai chiều:** xác nhận TCP/53 được cho phép giữa resolver và authoritative/recursive server liên quan.
6. **Kiểm tra fragmentation:** xem response UDP có bị IP phân mảnh và fragment có đến đủ không.
7. **Kiểm tra DNS server:** xem log, giới hạn response, ACL và hỗ trợ TCP.
8. **Kiểm tra resolver:** xác minh policy fallback, timeout và server selection.
9. **Kiểm tra zone transfer riêng:** với AXFR, xác nhận ACL/TSIG và kết nối TCP giữa secondary với primary.
10. **Đo lại:** so sánh truy vấn UDP, truy vấn ép TCP và response size trong cùng điều kiện.

| Dấu hiệu | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Query nhỏ hoạt động, response DNSSEC lỗi | UDP response lớn, TC fallback hoặc fragmentation | EDNS size, TC bit và TCP/53 |
| Có `TC=1` nhưng không thấy TCP SYN | Resolver không fallback hoặc TCP bị chặn trước điểm capture | Resolver logs, local policy và capture đúng interface |
| TCP SYN lặp nhưng không có SYN-ACK | Firewall, route hoặc server không nhận TCP/53 | Capture hai đầu, ACL và listener |
| TCP handshake thành công nhưng query không có response | DNS server, framing, timeout hoặc policy ứng dụng | TCP stream, server log và DNS transaction ID |
| UDP response lớn mất hoàn toàn, không thấy TC | IP fragmentation hoặc packet bị drop | Capture hai đầu, IP fragments và Path MTU |
| AXFR thất bại trong khi truy vấn A thành công | TCP/53 hoặc ACL/TSIG zone transfer | Kết nối TCP giữa primary/secondary và log transfer |
| TCP DNS hoạt động nhưng UDP DNS timeout | UDP/53 bị lọc hoặc NAT/firewall xử lý sai | ACL UDP, mapping và capture request/response |

## 18. Những nhầm lẫn thường gặp

- **“DNS luôn dùng UDP.”** DNS truyền thống hỗ trợ cả UDP và TCP; AXFR dùng TCP và resolver thường fallback khi nhận TC.
- **“Mọi UDP timeout đều khiến resolver chuyển sang TCP.”** TC là tín hiệu truncate rõ ràng; timeout có thể dẫn đến retry hoặc hỏi server khác theo chính sách.
- **“EDNS(0) loại bỏ hoàn toàn nhu cầu TCP.”** Response vẫn có thể lớn hơn giới hạn UDP hoặc bị ảnh hưởng bởi Path MTU và firewall.
- **“TC nghĩa là server bị lỗi.”** TC báo response bị cắt ngắn để client lấy phần còn lại qua transport phù hợp.
- **“TCP DNS không cần framing.”** DNS TCP dùng length prefix 2 byte vì TCP là byte stream.
- **“TCP/53 chỉ cần mở khi chuyển zone.”** Resolver cần TCP/53 cho fallback và các truy vấn TCP thông thường nữa.
- **“TCP DNS tự động được mã hóa.”** DNS trên TCP/53 truyền thống không có TLS; DoT/DoH/DoQ là giao thức riêng.
- **“DNSSEC thay thế TCP.”** DNSSEC xác minh dữ liệu; TCP vận chuyển message lớn và tin cậy.
- **“Mọi IXFR đều bắt buộc TCP.”** IXFR thường dùng TCP trong vận hành, nhưng có thể dùng UDP khi phù hợp; AXFR là trường hợp yêu cầu TCP.
- **“Thấy DNS response trên capture là resolver đã nhận đủ.”** IP fragmentation hoặc TCP reassembly có thể chưa hoàn tất; cần kiểm tra datagram/stream và log resolver.

## 19. Ghi nhớ

DNS truyền thống thường bắt đầu bằng UDP/53 vì truy vấn phổ biến nhỏ và không cần bắt tay. Giới hạn UDP cổ điển là 512 byte; EDNS(0) cho phép client quảng bá payload lớn hơn, nhưng Path MTU và IP fragmentation vẫn có thể làm response lớn gặp sự cố. Khi server trả response có `TC=1`, resolver thường gửi lại truy vấn qua TCP/53 để nhận đầy đủ dữ liệu.

TCP cũng được dùng trực tiếp cho AXFR, các cấu hình resolver chủ động chọn TCP và một số response lớn. DNS TCP dùng length prefix 2 byte để đóng khung message trong byte stream và có thể tái sử dụng kết nối. Khi chẩn đoán, hãy phân biệt TC fallback với timeout UDP, kiểm tra EDNS size, fragmentation, TCP/53 firewall và log resolver. TCP/53 truyền thống không tự mã hóa; DoT, DoH và DoQ là các giao thức DNS bảo mật riêng.
