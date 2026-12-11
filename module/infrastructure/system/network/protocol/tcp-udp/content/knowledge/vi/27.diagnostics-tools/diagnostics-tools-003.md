# nc và socat: thử kết nối và truyền dữ liệu tối thiểu

`nc` (netcat) và `socat` là các công cụ dòng lệnh hữu ích để kiểm tra socket TCP/UDP, xác minh một dịch vụ có thể truy cập, gửi payload thử nghiệm và quan sát phản hồi. Chúng giúp tách vấn đề kết nối mạng khỏi lỗi trong client/server của ứng dụng: ta có thể tạo một listener tạm, gửi vài byte và kiểm tra điều gì thực sự đi qua socket.

Hai công cụ có nhiều biến thể và tùy chọn khác nhau giữa Linux, BSD, macOS, Windows, OpenBSD netcat, traditional netcat và Ncat. Vì vậy, trước khi dùng một lệnh trong runbook, hãy kiểm tra `nc -h` hoặc `ncat --help` trên máy đang thao tác. `socat` có cú pháp địa chỉ linh hoạt hơn và mô tả rõ hai endpoint mà nó nối với nhau.

Sau bài học, bạn có thể:

- Kiểm tra TCP port bằng `nc` và hiểu giới hạn của kết quả.
- Tạo TCP listener/client tạm thời để truyền dữ liệu hai chiều.
- Gửi UDP datagram bằng `nc` hoặc `socat` và hiểu vì sao không thể xác nhận delivery chỉ từ lệnh gửi.
- Dùng timeout, verbose output và exit code để phân loại lỗi.
- Dùng `socat` nối socket với STDIO hoặc một chương trình đơn giản.
- Kiểm tra byte, newline, EOF và ranh giới datagram khi thử nghiệm.
- Kết hợp `ss`, `tcpdump` và Wireshark để xác định packet đã đến đâu.
- Thực hiện kiểm tra có phạm vi, tránh để listener thử nghiệm lộ ra mạng ngoài.

## 1. nc và socat dùng để làm gì?

`nc` thường được gọi là netcat. Nó đọc dữ liệu từ stdin, gửi qua TCP hoặc UDP socket và in dữ liệu nhận được ra stdout. Tùy phiên bản, nó cũng có thể lắng nghe một port, kiểm tra kết nối, đặt timeout hoặc hiển thị thông tin chẩn đoán.

`socat` (SOcket CAT) nối hai địa chỉ dữ liệu. Một địa chỉ có thể là TCP/UDP socket, địa chỉ UNIX domain socket, file, STDIN/STDOUT hoặc process. Vì mô hình của nó là “đọc từ endpoint này và chuyển sang endpoint kia”, socat hữu ích khi cần tạo listener, relay hoặc bridge đơn giản.

| Công cụ | Điểm mạnh | Lưu ý |
|---|---|---|
| `nc` / `netcat` | Lệnh ngắn để kiểm tra port và gửi dữ liệu thô | Cú pháp khác nhau giữa các implementation |
| `ncat` | Biến thể thuộc Nmap, có thêm tùy chọn TLS, proxy và logging | Không phải hệ thống nào cũng cài sẵn; cú pháp riêng |
| `socat` | Nối nhiều loại endpoint, điều khiển fork, timeout và tùy chọn socket | Cú pháp địa chỉ phong phú, cần đọc man page để tránh cấu hình nhầm |
| `ss` | Xem socket và trạng thái local trên Linux | Không thay thế packet capture hoặc kiểm tra từ host khác |
| `tcpdump` / Wireshark | Quan sát packet trên interface | Capture point và offload ảnh hưởng cách diễn giải |

Các công cụ này truyền dữ liệu thô. Chúng không tự hiểu protocol ứng dụng như HTTP, DNS hay một định dạng nhị phân riêng, trừ khi ta chủ động gửi đúng byte theo giao thức đó.

## 2. Kiểm tra một TCP port bằng nc

Để kiểm tra liệu một TCP port có chấp nhận kết nối từ máy hiện tại hay không, nhiều phiên bản netcat hỗ trợ `-z` (zero-I/O scan) và `-v` (verbose):

```bash
nc -vz -w 3 example.net 443
```

Ý nghĩa thường gặp:

- `-v`: hiển thị thông tin kết quả chi tiết.
- `-z`: chỉ kiểm tra kết nối, không truyền payload.
- `-w 3`: đặt timeout khoảng 3 giây cho thao tác kết nối/đọc theo cách implementation hỗ trợ.
- `example.net 443`: host và TCP port cần kiểm tra.

Nếu kết nối thành công, có thể kết luận TCP handshake đã hoàn tất từ máy kiểm tra đến endpoint quan sát được. Điều này chưa chứng minh ứng dụng phía sau hoạt động đúng, TLS hợp lệ hoặc request nghiệp vụ được xử lý.

Nếu thất bại, phân biệt các trường hợp:

- **Connection refused:** thường có RST hoặc endpoint chủ động từ chối; có thể không có listener tại port đó.
- **Timed out:** không nhận được kết quả trong thời gian chờ; có thể do firewall drop, route lỗi, host không phản hồi hoặc packet loss.
- **Name resolution error:** hostname không phân giải được hoặc DNS gặp sự cố.
- **No route / network unreachable:** máy cục bộ không có đường đi phù hợp hoặc nhận được lỗi mạng.

Một số phiên bản dùng cách đặt timeout hoặc thứ tự tham số khác. Nếu `nc -vz -w` không được hỗ trợ, xem `nc -h`; Ncat thường có `-vz -w 3` nhưng vẫn cần kiểm tra phiên bản đang dùng.

## 3. Kiểm tra TCP port bằng socat

Với socat, có thể thử mở kết nối TCP và nối socket với `/dev/null` để không cần nhập dữ liệu:

```bash
socat -T3 - TCP:example.net:443
```

Địa chỉ `-` đại diện cho STDIO; `TCP:example.net:443` là endpoint TCP client. Lệnh này cố gắng kết nối rồi chuyển byte giữa terminal và socket. Vì cổng 443 thường mong đợi TLS, nhập văn bản thuần không tạo một HTTPS request hợp lệ. Để kiểm tra TLS, dùng `openssl s_client` hoặc chế độ TLS phù hợp của công cụ.

Ví dụ kiểm tra TCP connect mà không truyền nội dung:

```bash
socat -T3 -u /dev/null TCP:example.net:443
```

Tùy hệ điều hành, `/dev/null` không tồn tại trên Windows; socat cũng không được cài mặc định ở nhiều máy. Nếu cần xác nhận service TLS, lệnh chuyên dụng sau có ý nghĩa hơn:

```bash
openssl s_client -connect example.net:443 -servername example.net
```

Lệnh OpenSSL kiểm tra được quá trình TLS handshake và certificate theo cấu hình, trong khi kiểm tra TCP port chỉ chứng minh khả năng thiết lập TCP.

## 4. Tạo TCP listener tạm bằng nc

Một terminal có thể mở listener để chờ kết nối:

```bash
nc -l 9000
```

Ở terminal khác, kết nối đến listener:

```bash
nc 127.0.0.1 9000
```

Gõ một dòng ở một phía rồi nhấn Enter; dữ liệu sẽ xuất hiện ở phía kia. Hai tiến trình có thể gửi dữ liệu theo cả hai chiều vì TCP socket là full-duplex.

**Lưu ý về cú pháp listener:** một số bản traditional netcat dùng `nc -l -p 9000`; một số bản OpenBSD netcat dùng `nc -l 9000`. Ncat cũng có cú pháp riêng và có thể hỗ trợ `--listen`. Dùng đúng cú pháp mà `nc -h` trên máy cung cấp.

Theo mặc định, listener có thể bind vào nhiều interface hoặc chỉ loopback tùy implementation và cấu hình. Nếu chỉ thử trên cùng máy, chỉ bind loopback khi công cụ hỗ trợ để tránh mở port ra LAN hoặc Internet. Không để listener thử nghiệm chạy sau khi hoàn tất.

## 5. Truyền một thông điệp ngắn qua TCP

Có thể gửi payload từ stdin bằng `printf` rồi pipe vào netcat:

```bash
printf 'hello over tcp\n' | nc 127.0.0.1 9000
```

`printf` tạo chính xác byte theo chuỗi format, trong ví dụ có newline cuối. `echo` có hành vi khác nhau giữa shell và hệ điều hành về escape sequence, nên `printf` thường phù hợp hơn khi cần payload xác định.

TCP là byte stream. Newline ở cuối chỉ là byte `0x0a`; nó không tự tạo message boundary ở tầng TCP. Nếu server dùng newline làm delimiter thì ứng dụng server phải parse delimiter. Nếu server dùng length prefix, payload cần có header length đúng định dạng.

Khi stdin đóng, netcat có thể đóng chiều gửi hoặc kết thúc toàn bộ process tùy implementation và tùy chọn. Với một số phiên bản OpenBSD netcat, `-N` yêu cầu shutdown socket sau EOF ở stdin; một số bản khác có `-q` hoặc hành vi khác. Kiểm tra `nc -h` trước khi dựa vào flag này trong script.

## 6. Tạo TCP listener và echo server bằng socat

Sử dụng socat để nối TCP listener với chương trình `cat`, chương trình sẽ đưa byte nhận được trở lại stdout của process, và socat chuyển chúng về socket:

```bash
socat TCP-LISTEN:9000,bind=127.0.0.1,reuseaddr,fork EXEC:/bin/cat
```

Giải thích:

- `TCP-LISTEN:9000`: lắng nghe TCP port 9000.
- `bind=127.0.0.1`: chỉ bind loopback cho lab local.
- `reuseaddr`: cho phép bind lại theo semantics socket của hệ điều hành.
- `fork`: tạo process xử lý cho mỗi kết nối đến.
- `EXEC:/bin/cat`: chạy `cat` và nối stdin/stdout của process với socket.

Trên Windows, đường dẫn `/bin/cat` không tồn tại theo mặc định; cần môi trường Unix-like hoặc thay bằng chương trình tương ứng. `fork` cũng có ý nghĩa trên nền tảng hỗ trợ fork; kiểm tra tài liệu socat của hệ điều hành.

Client:

```bash
printf 'echo test\n' | nc 127.0.0.1 9000
```

Nếu muốn duy trì tương tác, chạy `nc 127.0.0.1 9000` trực tiếp và nhập nhiều dòng. Echo server trả lại đúng byte đã nhận; nó không parse HTTP hay giao thức ứng dụng.

## 7. Dùng socat nối STDIO với TCP client

Sử dụng:

```bash
socat - TCP:127.0.0.1:9000
```

Lệnh này nối terminal với TCP socket. Dữ liệu nhập ở terminal được gửi đến server; dữ liệu server trả về được in ra terminal. `-` đại diện cho STDIO.

Có thể bật verbose output ở mức byte:

```bash
socat -v - TCP:127.0.0.1:9000
```

`-v` hiển thị dữ liệu đi qua các endpoint trên stderr. Không dùng verbose trên production khi payload có thể chứa password, token, dữ liệu cá nhân hoặc bí mật nghiệp vụ. Nếu cần lưu log, phải kiểm soát quyền truy cập và thời gian lưu.

## 8. Kiểm tra UDP bằng nc

UDP không có handshake. Có thể gửi một datagram bằng netcat ở chế độ UDP:

```bash
printf 'udp probe\n' | nc -u -w 2 127.0.0.1 9001
```

Tùy implementation, `-u` bật UDP và `-w` giới hạn thời gian chờ/nhàn rỗi. Một số bản netcat có thể kết thúc ngay sau khi stdin đóng; một số bản có hành vi chờ khác. Kiểm tra `nc -h` và dùng capture để xác minh packet thực sự được gửi.

UDP không bảo đảm delivery. Lệnh gửi có thể kết thúc với exit code thành công dù server không chạy hoặc datagram bị mất, bởi sender thường chỉ biết hệ điều hành đã chấp nhận datagram để gửi. Một số lỗi như ICMP Port Unreachable có thể được báo về socket sau đó, nhưng không nên dựa vào việc mọi lỗi đều được phát hiện tức thì.

Vì vậy, UDP probe cần một server phản hồi theo giao thức ứng dụng nếu muốn xác nhận round trip. Nếu chỉ gửi một datagram rồi kết thúc, kết quả không chứng minh receiver đã nhận.

## 9. Tạo UDP listener bằng nc

Nhiều phiên bản netcat hỗ trợ UDP listen:

```bash
nc -u -l 9001
```

Một số bản dùng:

```bash
nc -u -l -p 9001
```

Client gửi datagram:

```bash
printf 'hello udp\n' | nc -u -w 1 127.0.0.1 9001
```

Nếu listener in ra nội dung, ta có bằng chứng datagram đã đến socket/listener ở máy thử nghiệm. Nếu không thấy dữ liệu, kiểm tra cú pháp netcat, bind address, firewall và packet capture. Đừng kết luận UDP port “đóng” chỉ vì client không nhận phản hồi; UDP không có handshake để báo trạng thái port như TCP.

## 10. UDP listener và sender bằng socat

Một UDP receiver đơn giản có thể nối socket với STDOUT:

```bash
socat -u UDP-RECV:9001,bind=127.0.0.1 STDOUT
```

`-u` chọn luồng một chiều từ địa chỉ đầu tiên sang địa chỉ thứ hai. `UDP-RECV` nhận datagram; cú pháp chi tiết và cách xử lý nhiều datagram phụ thuộc địa chỉ socat và phiên bản.

Để nhận datagram từ nhiều sender và tạo process cho mỗi sender, có thể dùng `UDP-RECVFROM` kết hợp `fork`:

```bash
socat UDP-RECVFROM:9001,bind=127.0.0.1,fork STDOUT
```

Một sender gửi datagram:

```bash
printf 'udp message\n' | socat -u - UDP:127.0.0.1:9001
```

Với UDP, `UDP-RECV`, `UDP-RECVFROM` và `UDP-LISTEN` có semantics khác nhau về peer và process lifecycle. Đọc `man socat` để chọn đúng loại địa chỉ cho trường hợp cần một peer cố định hay nhiều sender.

## 11. TCP và UDP khác nhau khi kiểm tra bằng nc/socat

| Tình huống | TCP | UDP |
|---|---|---|
| Thử mở port | Kết nối TCP có handshake; có thể nhận refused/timeout | Không có handshake; gửi datagram không chứng minh port đang mở |
| Gửi dữ liệu | Byte stream; ranh giới lần ghi không được giữ | Mỗi lần gửi là một datagram riêng |
| Nhận dữ liệu | Có thể nhận một phần hoặc nhiều lần ghi gộp lại | Một lần nhận lấy tối đa một datagram |
| Kết thúc stdin | Có thể tạo EOF/half-close tùy công cụ | Không có FIN; đóng sender không báo EOF cho receiver |
| Xác nhận delivery | TCP ACK ở transport; không chứng minh app đã xử lý | Không có ACK mặc định |
| Kiểm tra phản hồi | Client có thể đọc response trên stream | Cần response datagram ở tầng ứng dụng để xác nhận round trip |

Khi dùng công cụ dòng lệnh, đừng suy diễn semantics từ cách terminal hiển thị. Hãy nhớ transport bên dưới vẫn giữ các quy tắc TCP/UDP của nó.

## 12. Kiểm tra HTTP thô qua TCP

Nếu server hỗ trợ HTTP không mã hóa trong lab, có thể gửi request tối thiểu:

```bash
printf 'GET / HTTP/1.1\r\nHost: example.net\r\nConnection: close\r\n\r\n' \
  | nc -N example.net 80
```

`-N` là tùy chọn của một số implementation netcat để shutdown socket sau khi stdin EOF; nếu không hỗ trợ, dùng cơ chế tương đương của phiên bản đang cài. HTTP/1.1 yêu cầu dòng kết thúc CRLF (`\r\n`) và một dòng trống kết thúc header.

Với HTTPS, không gửi HTTP thuần trực tiếp đến TCP/443. TLS handshake phải diễn ra trước khi gửi HTTP request. Dùng:

```bash
printf 'GET / HTTP/1.1\r\nHost: example.net\r\nConnection: close\r\n\r\n' \
  | openssl s_client -quiet -connect example.net:443 -servername example.net
```

Đây là phép thử thủ công, không thay thế HTTP client đầy đủ. Nó hữu ích để xem server trả status/header gì và kiểm tra TLS handshake/certificate.

## 13. Đặt timeout và đọc exit code

Timeout giúp lệnh thử nghiệm không treo vô hạn. Ví dụ:

```bash
nc -vz -w 3 127.0.0.1 9000
echo $?
```

Exit code 0 thường biểu thị lệnh thành công theo cách implementation định nghĩa; khác 0 biểu thị thất bại. Mã lỗi cụ thể và thông báo stderr không đồng nhất giữa các bản netcat.

Trong shell script, nên kiểm tra exit code ngay sau lệnh và ghi rõ host, port, transport, timeout cùng timestamp. Không dùng một exit code chung để suy ra chính xác firewall, route hay listener nếu công cụ không cung cấp chi tiết đó.

Với socat, `-T` đặt timeout cho một số thao tác I/O theo semantics của công cụ; nó không nhất thiết tương đương deadline tổng thể của một request ứng dụng. Đọc `man socat` để hiểu timeout áp dụng cho endpoint và hướng dữ liệu nào.

## 14. Xác minh listener tại máy đích bằng ss

Nếu có quyền truy cập máy server, `ss` cho biết socket đang lắng nghe cục bộ:

```bash
# TCP listener
ss -ltnp

# UDP socket
ss -lunp

# Chi tiết TCP connection
ss -tin
```

Ý nghĩa flag thường gặp:

- `-l`: chỉ socket listening.
- `-t`: TCP.
- `-u`: UDP.
- `-n`: hiển thị port/IP dạng số.
- `-p`: hiển thị process nếu có đủ quyền.
- `-i`: thông tin TCP nội bộ.

`ss` chỉ phản ánh socket trên host đang chạy lệnh. Nó không chứng minh port có thể truy cập từ một host khác qua firewall, NAT hoặc route. Kết hợp thử nghiệm từ máy client để xác minh đường đi thực tế.

## 15. Dùng tcpdump để xác nhận packet

Nếu netcat gửi nhưng receiver không thấy dữ liệu, capture ở cả sender và receiver giúp khoanh vùng:

```bash
# Bắt TCP port 9000
sudo tcpdump -nn -i any 'tcp port 9000' -s 0 -w nc-tcp.pcap

# Bắt UDP port 9001
sudo tcpdump -nn -i any 'udp port 9001' -s 0 -w nc-udp.pcap
```

Đối với TCP, tìm SYN, SYN-ACK, ACK và payload. Đối với UDP, xác định datagram có source/destination tuple và payload length phù hợp. Capture tại sender cho thấy packet rời host ở điểm quan sát; capture tại receiver cho thấy packet đến interface; ứng dụng vẫn có thể không đọc được nếu bind sai hoặc socket queue đầy.

Wireshark display filter:

```text
tcp.port == 9000
udp.port == 9001
tcp.flags.syn == 1
tcp.flags.reset == 1
```

Không bật capture payload rộng trên production nếu không cần. PCAP có thể chứa token, cookie, dữ liệu cá nhân hoặc nội dung nội bộ; bảo vệ file và xóa theo chính sách retention.

## 16. Kiểm tra UDP không có phản hồi

Nếu gửi UDP bằng `nc -u` mà không thấy output, hãy đi theo thứ tự:

1. Xác minh listener đang chạy và bind đúng địa chỉ/port.
2. Xác minh sender dùng đúng UDP mode và đúng đích.
3. Capture tại sender để xác nhận datagram đã được tạo.
4. Capture tại receiver để xem datagram có đến host hay không.
5. Kiểm tra firewall host, network ACL và NAT.
6. Kiểm tra receiver có đang đọc socket và buffer đủ lớn không.
7. Nếu cần response, xác minh server thực sự gửi datagram trả về đúng địa chỉ nguồn.
8. Kiểm tra timeout và output buffering của terminal/tool.

Một UDP service có thể nhận request nhưng không gửi response theo thiết kế. Một số service chỉ trả lời khi payload đúng protocol. Vì vậy, gửi chuỗi tùy ý không phải lúc nào cũng tạo phản hồi.

## 17. Những giới hạn của nc và socat

Các công cụ này rất tiện để kiểm tra transport, nhưng có giới hạn:

- Không tự xác minh danh tính server trừ khi dùng TLS mode/công cụ bảo mật phù hợp.
- Không hiểu framing ứng dụng trừ khi payload được nhập đúng định dạng.
- Không chứng minh dữ liệu đã được commit hoặc xử lý ở tầng nghiệp vụ.
- Không thay thế load test, benchmark hoặc kiểm tra concurrency.
- UDP send thành công không xác nhận datagram đến nơi.
- TCP connect thành công không chứng minh TLS, HTTP hoặc API hoạt động đúng.
- Cú pháp và option khác nhau giữa implementation và hệ điều hành.
- Listener tạm có thể mở port không chủ ý nếu bind vào mọi interface.

Với kiểm tra chức năng ứng dụng, dùng client chuyên dụng như `curl`, `openssl s_client`, `dig`, `iperf3` hoặc test suite của protocol tương ứng khi phù hợp.

## 18. An toàn khi tạo listener hoặc kiểm tra port

Chỉ kiểm tra host và port thuộc hệ thống bạn quản lý hoặc đã được cho phép kiểm thử. Port probe và listener có thể bị xem là hoạt động scanning hoặc mở dịch vụ trái policy nếu thực hiện ngoài phạm vi.

Khi tạo listener tạm:

- Ưu tiên bind `127.0.0.1` hoặc địa chỉ interface lab cụ thể.
- Chỉ mở firewall trong thời gian cần thiết và đúng nguồn/đích.
- Không nối socket công khai trực tiếp với shell hoặc command interpreter.
- Không dùng `EXEC`/`SYSTEM` với input không tin cậy.
- Dừng listener và xác minh port đã đóng sau khi kiểm tra.
- Không truyền secret thật trong payload thử nghiệm hoặc lưu capture không kiểm soát.

`socat` có thể nối socket với process. Cấu hình đó rất mạnh nhưng cũng có thể tạo remote command execution nếu nối nhầm với shell hoặc chương trình nguy hiểm. Dùng `cat` hoặc echo handler trong lab; không biến ví dụ truyền dữ liệu thành shell listener.

## 19. Bảng lệnh tham khảo

| Mục tiêu | Ví dụ | Ghi chú |
|---|---|---|
| Thử TCP port | `nc -vz -w 3 host 443` | Kiểm tra handshake TCP; option tùy bản nc |
| TCP listener | `nc -l 9000` | Có bản cần `-l -p 9000` |
| TCP client | `nc 127.0.0.1 9000` | Kết nối đến listener local |
| Gửi TCP text | `printf 'hello\n' \| nc host 9000` | TCP stream, newline là byte payload |
| TCP echo bằng socat | `socat TCP-LISTEN:9000,bind=127.0.0.1,reuseaddr,fork EXEC:/bin/cat` | Cần môi trường có `/bin/cat` |
| UDP listener | `nc -u -l 9001` | Cú pháp phụ thuộc implementation |
| Gửi UDP | `printf 'probe\n' \| nc -u -w 1 host 9001` | Không chứng minh receiver đã nhận |
| UDP receive bằng socat | `socat -u UDP-RECV:9001 STDOUT` | Kiểm tra semantics address theo man page |
| Xem TCP listener | `ss -ltnp` | Chạy trên host server |
| Xem UDP socket | `ss -lunp` | Chạy trên host server |
| Capture TCP/UDP | `tcpdump -nn -i any 'port 9000'` | Chọn filter đúng transport/port |

## 20. Quy trình kiểm tra kết nối tối thiểu

Một quy trình thực hành có thể lặp lại:

1. Chọn một host/port thuộc lab hoặc hệ thống được phép kiểm tra.
2. Trên server, xác minh listener bằng `ss` hoặc tạo listener tạm chỉ bind loopback.
3. Từ client, thử TCP bằng `nc -vz` với timeout rõ ràng.
4. Nếu cần truyền dữ liệu, gửi payload có marker và newline/framing đã biết.
5. Với UDP, chạy receiver trước, gửi một datagram và xác minh tại receiver hoặc capture.
6. Nếu không thấy dữ liệu, capture hai đầu và kiểm tra firewall, route, bind address và socket queue.
7. Nếu port là TLS, dùng `openssl s_client` để kiểm tra handshake và certificate.
8. Ghi lại lệnh, phiên bản công cụ, exit code, timestamp và kết quả.
9. Dừng listener, đóng socket và xác minh port không còn mở.

## 21. Những nhầm lẫn thường gặp

- **“TCP port connect thành công nghĩa ứng dụng hoạt động.”** Nó chỉ chứng minh TCP handshake hoàn tất; protocol ứng dụng có thể vẫn lỗi.
- **“UDP gửi thành công nghĩa server nhận.”** UDP không có ACK mặc định; cần response/capture ở receiver để xác minh.
- **“UDP không phản hồi nghĩa port đóng.”** Server có thể nhận nhưng không phản hồi; UDP không có handshake báo port state.
- **“Một lệnh nc giống nhau trên mọi máy.”** OpenBSD netcat, traditional netcat và Ncat có option khác nhau.
- **“Một lần recv tương ứng một dòng gửi.”** TCP là byte stream; message boundary thuộc protocol ứng dụng.
- **“Đóng stdin luôn đóng toàn bộ TCP connection theo cùng cách.”** Công cụ có thể shutdown một chiều hoặc thoát theo option/implementation.
- **“Cổng 443 chấp nhận TCP là HTTPS hợp lệ.”** TLS handshake và certificate cần được kiểm tra riêng.
- **“socat chỉ chuyển byte vô hại.”** Khi nối socket với process, cấu hình sai có thể phơi bày lệnh hoặc dữ liệu nhạy cảm.
- **“ss thấy listener nghĩa client ngoài mạng truy cập được.”** Firewall, NAT và routing có thể vẫn chặn đường đi.
- **“Không thấy packet ở ứng dụng nghĩa packet chưa đến host.”** Packet có thể đến interface nhưng bị drop trước socket hoặc app đọc không kịp.

## 22. Ghi nhớ

`nc` phù hợp để kiểm tra nhanh TCP port, tạo listener và gửi dữ liệu thô; `socat` linh hoạt hơn khi nối socket với STDIO hoặc process. Với TCP, kết nối thành công xác nhận handshake nhưng không xác nhận protocol ứng dụng. Với UDP, gửi datagram thành công không chứng minh peer đã nhận vì UDP không có ACK mặc định. Cú pháp listener, timeout và EOF khác nhau giữa các bản netcat, nên luôn kiểm tra help/man page của implementation đang cài.

Kết hợp `nc`/`socat` với `ss`, `tcpdump` và Wireshark để phân biệt lỗi listener, route, firewall, socket queue và ứng dụng. Khi thử nghiệm, giới hạn phạm vi host/port, bind listener vào loopback hoặc interface cần thiết, không nối socket với shell và đóng listener sau khi hoàn tất. Với TLS hoặc protocol chuyên biệt, dùng công cụ hiểu protocol như `openssl s_client`, `curl`, `dig` hoặc `iperf3` thay vì suy luận từ một phép thử TCP/UDP thô.
