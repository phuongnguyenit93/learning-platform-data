# Đóng một chiều, đóng hai chiều và phát hiện kết nối bị mất

## 1. Vì sao cần phân biệt đóng một chiều và đóng toàn bộ kết nối?

TCP là giao thức truyền dữ liệu hai chiều. Hai đầu có thể gửi dữ liệu độc lập: một bên gửi request, bên kia gửi response; trong một phiên tương tác, cả hai có thể tiếp tục gửi dữ liệu cho tới khi một hướng hoặc cả kết nối được đóng.

Vì vậy, khi một đầu ngừng gửi dữ liệu, điều đó không nhất thiết có nghĩa nó không còn muốn nhận dữ liệu. Ví dụ, client gửi xong nội dung request rồi báo rằng nó sẽ không gửi thêm byte nào, nhưng vẫn muốn nhận kết quả xử lý từ server. Đây là tình huống **đóng một chiều (half-close)**.

Nếu cả hai hướng gửi/nhận đều kết thúc, kết nối được đóng hoàn toàn theo quy trình phù hợp. Nếu kết nối bị reset hoặc đường truyền mất đột ngột, đó lại là một tình huống khác với đóng có trật tự.

Bài học thuộc chương **Mạng** của **RUNTIME_FUNDAMENTALS** — tìm hiểu runtime độc lập với ngôn ngữ lập trình. Runtime trong bài là runtime của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình. Các nguyên lý áp dụng cho socket, TCP, TLS, runtime native, máy ảo, server, client và hệ thống giao tiếp mạng.

**Ý chính:** half-close kết thúc một hướng truyền nhưng giữ hướng còn lại hoạt động; full shutdown kết thúc cả hai hướng ở phía local; FIN thể hiện đóng TCP có trật tự một chiều; RST thể hiện reset/abort; còn phát hiện kết nối bị mất cần dựa trên EOF, lỗi I/O, timeout, keepalive hoặc heartbeat tùy loại sự cố.

## 2. TCP là kết nối hai chiều độc lập

TCP cung cấp một luồng byte song công (full-duplex): mỗi endpoint có thể gửi và nhận dữ liệu. Hai hướng dữ liệu có trạng thái đóng riêng:

- **Hướng A → B:** A gửi, B nhận.
- **Hướng B → A:** B gửi, A nhận.

Một endpoint có thể ngừng gửi theo hướng của nó trong khi vẫn tiếp tục nhận dữ liệu theo hướng ngược lại.

```text
Endpoint A                         Endpoint B
    |                                  |
    |---------- data A → B ---------->|
    |<--------- data B → A -----------|
    |                                  |
    |--- FIN: A sẽ không gửi thêm ---->|
    |                                  |
    |<--------- response B → A -------|
    |                                  |
    |<--------------- FIN -------------|
    |                                  |
```

FIN từ A chỉ kết thúc luồng byte A → B. B vẫn có thể gửi dữ liệu B → A cho tới khi hướng đó cũng được đóng.

## 3. Đóng một chiều (half-close) là gì?

**Half-close** là trạng thái trong đó một endpoint kết thúc khả năng gửi dữ liệu theo một hướng của kết nối, nhưng vẫn giữ khả năng nhận dữ liệu theo hướng còn lại.

Tình huống thường gặp:

1. Client gửi toàn bộ request body.
2. Client báo rằng không còn byte request nào nữa.
3. Server nhận được dấu hiệu kết thúc hướng gửi của client.
4. Server hoàn tất xử lý và tiếp tục gửi response.
5. Client vẫn đọc response dù đã đóng hướng gửi của mình.

Half-close đặc biệt hữu ích khi giao thức dùng EOF trên một hướng để biểu thị «đã gửi hết dữ liệu», nhưng vẫn cần response trên hướng ngược lại.

### Half-close không phải là kết nối đã chết

Sau khi một bên half-close hướng gửi, kết nối TCP vẫn có thể hoạt động ở hướng còn lại. Ứng dụng không nên giải phóng toàn bộ trạng thái kết nối hoặc ngừng đọc response chỉ vì đã ngừng gửi request.

## 4. FIN: tín hiệu đóng có trật tự của TCP

Trong TCP, **FIN (finish)** là cờ trong segment cho biết bên gửi đã kết thúc luồng dữ liệu của mình. FIN được sắp thứ tự cùng với dữ liệu TCP trên hướng đó.

Khi B nhận FIN từ A:

- B nhận các byte đã được gửi trước FIN theo thứ tự TCP.
- Sau khi dữ liệu trước FIN đã được đọc hết, thao tác nhận ở B có thể báo EOF (thường là read trả 0 byte theo API stream).
- B biết A sẽ không gửi thêm byte TCP nào trên hướng A → B.
- B vẫn có thể gửi dữ liệu về A nếu hướng B → A chưa đóng.

FIN là đóng có trật tự của **một hướng gửi**. Nó không có nghĩa cả hai endpoint đã giải phóng socket, cũng không chứng minh ứng dụng bên kia đã xử lý mọi dữ liệu ở tầng nghiệp vụ.

## 5. RST: reset hoặc hủy kết nối

**RST (reset)** là tín hiệu TCP dùng để reset kết nối trong các tình huống như segment không thuộc kết nối hợp lệ hoặc một endpoint hủy kết nối theo cách abortive.

RST khác FIN:

| FIN | RST |
| --- | --- |
| Đóng có trật tự một hướng gửi | Reset/hủy kết nối |
| Dữ liệu trước FIN được sắp thứ tự trước dấu kết thúc trên hướng đó | Có thể làm dữ liệu chưa được xử lý/đọc bị mất khỏi góc nhìn ứng dụng |
| Peer có thể tiếp tục gửi theo hướng ngược lại | Kết nối thường được xem là lỗi/reset ở cả phiên TCP |
| Receiver thường thấy EOF sau khi đọc hết dữ liệu đã nhận trước FIN | Receiver thường thấy lỗi như connection reset |

RST có thể xuất hiện khi ứng dụng đóng socket theo chế độ abortive, khi gửi tới port không có listener hoặc do stack mạng phát hiện trạng thái không hợp lệ. Không nên suy ra mọi RST đều có cùng nguyên nhân nghiệp vụ.

## 6. shutdown và close khác nhau thế nào?

Hai thao tác này thường bị nhầm:

- **shutdown:** thay đổi khả năng gửi/nhận của socket theo hướng được chọn. Nó có thể tắt hướng gửi, hướng nhận hoặc cả hai.
- **close:** giải phóng handle/descriptor local mà ứng dụng đang sở hữu. Khi không còn tham chiếu/descriptor giữ socket, TCP stack có thể bắt đầu quy trình đóng theo trạng thái và tùy chọn socket.

Các tên chế độ thường gặp trên hệ thống kiểu POSIX:

| Chế độ | Ý nghĩa khái quát |
| --- | --- |
| SHUT_RD | Tắt hướng nhận ở phía local |
| SHUT_WR | Tắt hướng gửi ở phía local; TCP có thể gửi FIN sau dữ liệu đã xếp hàng |
| SHUT_RDWR | Tắt cả hướng gửi và nhận ở phía local |

Trên Windows, API Winsock dùng các giá trị tương ứng như SD_RECEIVE, SD_SEND và SD_BOTH. Tên và chi tiết hành vi phụ thuộc nền tảng.

### shutdown hướng gửi thường dùng cho half-close

Sau khi gọi shutdown hướng gửi:

- Ứng dụng không gửi thêm dữ liệu qua hướng đó.
- Dữ liệu đã được xếp hàng trước đó có thể tiếp tục được truyền.
- TCP gửi FIN khi thích hợp theo thứ tự luồng.
- Ứng dụng vẫn có thể đọc dữ liệu từ peer nếu hướng nhận còn mở.

### close không phải lúc nào cũng có nghĩa «FIN ngay»

Socket có thể có nhiều descriptor/handle tham chiếu, ví dụ sau khi duplicate hoặc được chia sẻ giữa các thành phần. Đóng một descriptor có thể chỉ giảm một tham chiếu; socket thực tế có thể còn được giữ bởi descriptor khác. Hành vi close còn chịu ảnh hưởng của trạng thái socket và tùy chọn như linger.

Vì vậy, cần phân biệt «đóng handle của tôi» với «TCP đã hoàn tất đóng ở cả hai đầu».

## 7. Quy trình half-close thường gặp

Một client gửi request có thể thực hiện:

1. Kết nối tới server.
2. Gửi header và body.
3. Flush dữ liệu ở buffer ứng dụng nếu có.
4. Gọi shutdown hướng gửi (ví dụ SHUT_WR).
5. Tiếp tục đọc response cho tới EOF, lỗi hoặc deadline.
6. Đóng handle còn lại và giải phóng tài nguyên.

Pseudocode:

```text
socket = connect(server)
send_all(socket, request)
flush_application_buffer_if_needed(socket)
shutdown(socket, SHUT_WR)

while true:
    data = receive(socket)
    if data == EOF:
        break
    append_response(data)

close(socket)
```

Pseudocode mô tả ý tưởng. API cụ thể có thể dùng shutdown, send, recv, stream wrapper hoặc completion events. Cần xử lý partial write, lỗi và timeout ở từng bước.

## 8. Đóng hai chiều (full shutdown)

Đóng hai chiều là kết thúc cả khả năng gửi và nhận của endpoint. Trong TCP, hai hướng có FIN và trạng thái đóng riêng; việc đóng thường diễn ra qua một chuỗi trao đổi TCP thay vì một bit duy nhất báo «cả kết nối đã đóng».

Một quy trình graceful close có thể là:

1. Ứng dụng ngừng tạo message mới.
2. Hoàn tất hoặc hủy các message đang gửi theo protocol.
3. Flush buffer ứng dụng.
4. Đóng hướng gửi và gửi FIN.
5. Đọc dữ liệu còn lại/response cuối nếu protocol yêu cầu.
6. Nhận FIN từ peer hoặc kết thúc theo deadline/chính sách.
7. Giải phóng socket handle.

Nếu ứng dụng không cần đọc thêm dữ liệu, có thể tắt cả hai hướng hoặc close theo semantics phù hợp. Nhưng đóng cả hai hướng quá sớm có thể làm mất response hoặc dữ liệu peer còn đang gửi.

## 9. TCP close handshake ở mức khái quát

Một kết nối TCP thường kết thúc có trật tự bằng trao đổi FIN và ACK. Vì mỗi hướng độc lập, việc kết thúc có thể diễn ra lệch thời điểm:

```text
Endpoint A                              Endpoint B
    |                                       |
    |---------------- FIN ---------------->|
    |<--------------- ACK -----------------|
    |                                       |
    |  A không gửi thêm; vẫn có thể nhận    |
    |<--------------- data ----------------|
    |<--------------- FIN -----------------|
    |---------------- ACK ---------------->|
    |                                       |
```

Đây là ví dụ đơn giản về close chủ động từ A và close sau đó từ B. Thứ tự thực tế có thể khác tùy endpoint nào chủ động đóng, dữ liệu còn lại và trạng thái giao thức.

### Một số trạng thái TCP liên quan

- **FIN-WAIT-1:** endpoint đã gửi FIN và chờ ACK/FIN tương ứng.
- **FIN-WAIT-2:** FIN đã được ACK; endpoint chờ peer kết thúc hướng gửi còn lại.
- **CLOSE-WAIT:** endpoint nhận FIN và chờ ứng dụng local đóng hướng gửi của nó.
- **LAST-ACK:** endpoint đã gửi FIN sau khi nhận FIN và chờ ACK cuối.
- **TIME-WAIT:** một endpoint giữ trạng thái trong một khoảng thời gian theo TCP để xử lý segment cũ và bảo đảm đóng đúng quy tắc.

Tên trạng thái là trạng thái của TCP stack, không phải trạng thái nghiệp vụ của ứng dụng. Ứng dụng không nên dựa vào một trạng thái duy nhất mà bỏ qua kết quả I/O và contract của API.

## 10. Vì sao CLOSE-WAIT kéo dài có thể là dấu hiệu lỗi?

Khi local endpoint nhận FIN, TCP có thể chuyển sang CLOSE-WAIT. Điều này cho biết peer đã đóng hướng gửi của nó; ứng dụng local vẫn có cơ hội đọc dữ liệu còn lại và quyết định khi nào đóng hướng gửi của mình.

Nếu socket ở CLOSE-WAIT quá lâu, có thể ứng dụng:

- Không phát hiện EOF hoặc không xử lý nó.
- Giữ socket trong pool dù phiên đã kết thúc một hướng.
- Đợi một công việc không bao giờ hoàn tất.
- Quên close socket sau khi xử lý xong.
- Có lỗi state machine khiến request không đi tới bước cleanup.

Nhiều socket CLOSE-WAIT kéo dài thường gợi ý resource leak hoặc thiếu xử lý EOF ở ứng dụng. Tuy nhiên, cần xem protocol và thời gian giữ socket dự kiến trước khi kết luận.

## 11. EOF có nghĩa gì?

Với TCP stream, khi peer gửi FIN và mọi byte trước FIN đã được đọc, thao tác receive thường báo **EOF**. EOF có nghĩa peer đã kết thúc hướng gửi của nó.

EOF không nhất thiết có nghĩa:

- Peer đã tắt process.
- Peer không còn nhận dữ liệu.
- Toàn bộ kết nối hai chiều đã đóng.
- Ứng dụng peer đã xử lý xong message cuối cùng.
- Dữ liệu đã được lưu bền vững ở phía peer.

Ứng dụng cần diễn giải EOF theo protocol. Nếu protocol dùng EOF để kết thúc message/body, EOF có thể là dấu phân cách hợp lệ. Nếu protocol yêu cầu thêm response hoặc acknowledgement, local vẫn cần tiếp tục đúng luồng xử lý.

## 12. EOF khác với lỗi kết nối

| Quan sát ở ứng dụng | Ý nghĩa thường gặp |
| --- | --- |
| Read trả dữ liệu | Có byte đã nhận; có thể chỉ là một phần message |
| Read trả 0 byte trên TCP stream | Peer đã đóng hướng gửi có trật tự và dữ liệu trước FIN đã được đọc hết |
| Read báo connection reset | Kết nối bị reset; không phải graceful EOF |
| Read timeout | Không có dữ liệu trong thời hạn; chưa chứng minh peer đã chết |
| Read bị interrupted/cancelled | Thao tác bị ngắt theo API; cần xem nguyên nhân |
| Write báo broken pipe/reset | Hướng gửi không còn dùng được hoặc peer/stack đã đóng/reset |

Các mã lỗi cụ thể khác nhau theo OS/runtime. Không nên gom EOF, timeout và reset thành cùng một trạng thái «disconnected».

## 13. Phát hiện kết nối bị mất: điều gì có thể biết ngay?

Một kết nối TCP có thể mất theo nhiều cách:

- Peer đóng có trật tự và gửi FIN.
- Peer reset kết nối và gửi RST.
- Peer process chết hoặc máy tắt đột ngột.
- Mạng bị đứt, route mất hoặc firewall drop packet.
- Peer vẫn sống nhưng ứng dụng không phản hồi.
- Thiết bị mạng loại bỏ trạng thái kết nối.

FIN và RST thường tạo tín hiệu có thể quan sát được khi segment tới local. Nhưng nếu packet bị mất hoặc đường truyền im lặng, local có thể không biết ngay peer đã mất.

**Không có một phép kiểm tra TCP đơn lẻ nào chứng minh chắc chắn peer còn sống ở cấp ứng dụng tại mọi thời điểm.** Phát hiện thường là suy luận dựa trên I/O, timer, keepalive hoặc heartbeat.

## 14. Phát hiện qua read/write error

Ứng dụng có thể phát hiện tình trạng kết nối thông qua:

- EOF khi peer đóng hướng gửi có trật tự.
- Connection reset khi nhận RST.
- Broken pipe hoặc connection aborted khi gửi trên kết nối không còn hợp lệ.
- Network unreachable/host unreachable khi stack nhận được lỗi tương ứng.
- Timeout khi thao tác không hoàn tất trong thời hạn.

### Write thành công chưa chứng minh peer đã nhận dữ liệu

Một lần send/write thành công thường chỉ chứng minh dữ liệu đã được chấp nhận vào buffer hoặc stack local theo contract API. Nó không tự chứng minh:

- Dữ liệu đã tới peer.
- Peer đã đọc dữ liệu.
- Peer đã xử lý message.
- Side effect nghiệp vụ đã được commit.

Nếu ứng dụng cần xác nhận xử lý, phải có acknowledgement ở tầng protocol/application, thường kèm message ID hoặc transaction ID.

## 15. TCP keepalive

**TCP keepalive** là cơ chế ở tầng TCP gửi probe sau một khoảng thời gian kết nối không hoạt động, nhằm phát hiện một số trường hợp peer hoặc đường truyền không còn phản hồi.

Keepalive có thể giúp phát hiện:

- Peer host đã tắt hoặc mất kết nối.
- Một số network path bị đứt im lặng.
- Connection state bị mất ở tầng mạng.

Nhưng keepalive có giới hạn:

- Có thể bị tắt mặc định hoặc cấu hình với thời gian rất dài.
- Có thể bị firewall/NAT xử lý khác nhau.
- Không chứng minh ứng dụng peer đang khỏe; kernel peer vẫn có thể trả lời khi process bị treo.
- Không thay thế timeout nghiệp vụ hoặc heartbeat ứng dụng.

Các thông số như idle time, probe interval và probe count phụ thuộc OS/runtime và cấu hình socket.

## 16. Application heartbeat và health check

Một protocol có thể định kỳ trao đổi **heartbeat** hoặc ping/pong ở tầng ứng dụng:

1. Client gửi heartbeat hoặc ping.
2. Server phản hồi pong/ack trong thời hạn.
3. Client ghi nhận thời điểm phản hồi cuối.
4. Nếu không có phản hồi sau deadline hoặc số lần thử nhất định, client đánh dấu peer là không phản hồi và thực hiện recovery.

Heartbeat có thể phát hiện tình trạng ứng dụng chậm hoặc không xử lý message dù TCP connection còn tồn tại. Tuy nhiên, heartbeat cũng có thể thất bại tạm thời do tải cao hoặc mạng trễ.

### Thiết kế heartbeat

- Chọn interval và timeout dựa trên latency bình thường và SLA.
- Dùng sequence/nonce để ghép ping với pong.
- Giới hạn số probe đang chờ.
- Tránh heartbeat quá dày gây thêm tải.
- Có hysteresis hoặc nhiều lần thất bại trước khi đánh dấu unhealthy nếu nghiệp vụ cho phép.
- Tách liveness (còn phản hồi) khỏi readiness (có thể nhận việc mới).

## 17. Timeout và phát hiện mất kết nối

Timeout là giới hạn thời gian chờ một thao tác hoặc phản hồi. Khi timeout xảy ra, ứng dụng biết **chưa nhận được kết quả trong thời hạn**, nhưng không luôn biết nguyên nhân:

- Peer đã chết.
- Network bị partition hoặc packet bị drop.
- Peer đang quá tải.
- Request bị xử lý nhưng response bị mất.
- Local thread/scheduler không được chạy kịp.
- Deadline cấu hình quá ngắn.

Vì vậy, timeout là tín hiệu cần xử lý, không phải bằng chứng tuyệt đối rằng peer đã chết.

### Phân biệt timeout theo tầng

| Loại timeout | Điều được giới hạn |
| --- | --- |
| Connect timeout | Thời gian thiết lập kết nối |
| Read timeout | Thời gian chờ dữ liệu tiếp theo hoặc thao tác đọc |
| Write timeout | Thời gian chờ gửi/đẩy dữ liệu theo semantics API |
| Request deadline | Tổng thời gian xử lý request ở tầng ứng dụng |
| Idle timeout | Thời gian không có hoạt động trước khi đóng phiên |
| Heartbeat timeout | Thời gian chờ phản hồi heartbeat |

Một timeout ở tầng socket không nhất thiết giới hạn tổng thời gian của một request nhiều bước. Cần truyền deadline xuyên suốt các dependency.

## 18. Mạng im lặng (blackhole) và half-open connection

Một trong những tình huống khó là đường truyền bị drop packet theo cả hai chiều mà không gửi RST hoặc ICMP error. Hai endpoint có thể vẫn giữ trạng thái TCP local và chưa biết peer không còn nhận dữ liệu.

Đây thường được gọi là tình huống **half-open connection** hoặc kết nối stale trong thực tế vận hành: một phía tin rằng kết nối vẫn tồn tại, nhưng phía kia hoặc đường mạng đã mất trạng thái.

Dấu hiệu có thể chỉ xuất hiện khi:

- Có dữ liệu được gửi và retransmission không thành công.
- TCP keepalive chạy và probe không nhận phản hồi.
- Application heartbeat không được đáp ứng.
- Request deadline hết hạn.

Nếu kết nối idle lâu và không có probe, ứng dụng có thể không biết tình trạng mất kết nối trong thời gian dài.

## 19. FIN, RST và network timeout trong thực tế

| Tình huống | Tín hiệu có thể quan sát | Cách ứng dụng nên xử lý |
| --- | --- | --- |
| Peer đóng write side có trật tự | FIN, sau đó read có thể báo EOF | Hoàn tất đọc dữ liệu còn lại; quyết định có cần gửi response không |
| Peer đóng toàn bộ phiên có trật tự | FIN theo từng hướng, ACK và close state | Cleanup sau khi protocol hoàn tất |
| Peer reset | RST và lỗi I/O | Đánh dấu phiên lỗi; không giả định dữ liệu cuối đã được xử lý |
| Peer crash hoặc máy tắt | Có thể RST, FIN hoặc im lặng tùy hoàn cảnh | Dựa vào lỗi/timeout/keepalive; reconnect theo policy |
| Network partition/blackhole | Có thể không có tín hiệu ngay | Deadline, retransmission, keepalive hoặc heartbeat |
| Ứng dụng peer treo nhưng kernel còn chạy | TCP có thể vẫn ACK | Application heartbeat/request timeout |
| Local process bị scheduler trì hoãn | Có thể không gửi/đọc kịp | Kiểm tra local saturation trước khi kết luận peer chết |

Một quan sát duy nhất không phải lúc nào cũng xác định được nguyên nhân gốc. Cần kết hợp socket error, packet/connection metrics, heartbeat và trạng thái ứng dụng.

## 20. Graceful shutdown ở tầng ứng dụng

Đóng TCP có trật tự chưa chắc đồng nghĩa protocol ứng dụng đã hoàn tất đúng. Một server có thể cần xử lý request, gửi response, flush dữ liệu và xác nhận giao dịch trước khi kết thúc phiên.

Một quy trình graceful shutdown có thể:

1. Ngừng nhận request mới hoặc ngừng chấp nhận kết nối mới.
2. Đánh dấu endpoint đang drain.
3. Cho các request đang chạy hoàn tất trong deadline.
4. Flush message/response cuối.
5. Đóng hướng gửi hoặc gửi thông điệp close ở tầng protocol.
6. Tiếp tục đọc acknowledgement/response cần thiết.
7. Đóng socket và giải phóng tài nguyên.

Nếu deadline hết, ứng dụng có thể hủy phần việc còn lại và đóng theo chính sách abortive hoặc forceful. Cần ghi nhận công việc nào chưa hoàn tất.

## 21. TLS có tín hiệu đóng riêng: close_notify

TLS chạy trên một transport như TCP nhưng có trạng thái và thông điệp đóng ở tầng TLS. Trong TLS, **close_notify** là alert báo rằng endpoint sẽ không gửi thêm dữ liệu TLS application data theo hướng đó.

Điểm cần phân biệt:

- TCP FIN kết thúc luồng byte TCP theo một hướng.
- TLS close_notify báo kết thúc có trật tự ở tầng TLS.
- Một TCP FIN không có close_notify tương ứng có thể được xem là đóng TLS không sạch/truncated tùy phiên bản, thư viện và chế độ kiểm tra.
- TLS close_notify từ một phía không nhất thiết đóng hướng gửi ngược lại; TLS cũng hỗ trợ đóng một chiều theo semantics giao thức.

Ứng dụng dùng TLS nên gọi API shutdown/close của TLS library đúng quy trình, xử lý alert và sau đó xử lý socket TCP. Không nên tự gửi FIN ở tầng TCP rồi mặc định TLS session đã được kết thúc sạch.

## 22. Đóng kết nối khi còn dữ liệu chưa đọc

Nếu ứng dụng đóng socket khi vẫn còn dữ liệu nhận chưa được đọc, hành vi quan sát ở peer có thể khác với graceful close mong muốn. Tùy OS, socket option và trạng thái TCP, đóng khi còn unread data có thể dẫn tới reset hoặc mất phần dữ liệu chưa xử lý.

Trước khi đóng:

- Đọc hết dữ liệu protocol yêu cầu.
- Hoặc chủ động từ chối/abandon phiên theo một quy trình được thiết kế.
- Dùng shutdown/close theo semantics nền tảng.
- Nếu cần abort nhanh, hiểu rõ tác động của RST và dữ liệu đang chờ.

Không nên dùng «close nhanh» như cách thay thế mặc định cho việc hoàn tất protocol.

## 23. SO_LINGER và đóng graceful/abortive

Một số socket API có tùy chọn **SO_LINGER** điều khiển cách close xử lý dữ liệu gửi còn đang chờ:

- Với một số cấu hình, close có thể chờ một khoảng thời gian để dữ liệu gửi được xử lý.
- Với cấu hình abortive (thường linger bật với timeout bằng 0 trên một số hệ thống), stack có thể gửi RST thay vì hoàn tất close bình thường.
- Khi linger tắt, close thường trả về nhanh và TCP stack tiếp tục xử lý đóng nền theo semantics hệ thống.

Chi tiết chính xác khác nhau theo OS và socket API. SO_LINGER không phải cơ chế xác nhận peer đã đọc hoặc xử lý dữ liệu; nó cũng không thay thế acknowledgement ở tầng ứng dụng.

## 24. Đóng socket không xác nhận side effect đã được xử lý

Giả sử client gửi lệnh tạo đơn hàng rồi nhận FIN từ server hoặc kết nối bị reset trước khi response về. Client không biết chắc:

- Server chưa nhận request.
- Server đã nhận nhưng chưa xử lý.
- Server đã xử lý và commit đơn hàng.
- Server đã commit nhưng response bị mất.

Nếu client retry mù quáng, có thể tạo đơn hàng trùng. Với thao tác có side effect, cần:

- Request ID hoặc idempotency key.
- Cơ chế deduplication ở server.
- API tra cứu trạng thái giao dịch.
- Retry policy có deadline và backoff.
- Phân biệt lỗi kết nối với kết quả nghiệp vụ.

TCP đảm bảo thứ tự byte trong một kết nối hoạt động; nó không cung cấp exactly-once processing cho thao tác ứng dụng.

## 25. Vòng đời socket và giải phóng tài nguyên

Một socket có thể giữ:

- File descriptor/OS handle.
- Send/receive buffer.
- TCP control block và trạng thái retransmission.
- Timer và keepalive state.
- TLS session state và buffer mã hóa nếu có.
- Entry trong connection pool hoặc registry của ứng dụng.

Khi kết thúc phiên:

- Ngừng tạo request mới trên connection.
- Xử lý hoặc hủy operation in-flight.
- Gỡ callback/heartbeat/timer.
- Giải phóng buffer khi không còn operation sử dụng.
- Close handle đúng owner.
- Xóa connection khỏi pool/registry.
- Ghi nhận nguyên nhân kết thúc và metric.

Không nên giải phóng buffer ngay sau khi submit asynchronous send nếu API yêu cầu buffer còn hợp lệ tới completion.

## 26. Connection pool và half-closed/stale connection

Connection pool tái sử dụng socket đã thiết lập để giảm chi phí connect/TLS handshake. Nhưng một connection có thể đã half-closed, reset hoặc stale trong khi vẫn còn trong pool.

Trước khi cấp connection cho request mới, pool có thể cần:

- Theo dõi EOF, reset và lỗi I/O đã quan sát.
- Loại bỏ connection đã bị đánh dấu closed/invalid.
- Dùng idle timeout và health check phù hợp.
- Kiểm tra connection theo protocol khi cần, không chỉ dựa vào socket handle còn tồn tại.
- Đảm bảo một connection không được hai request mượn đồng thời nếu protocol không hỗ trợ multiplexing.

Một write thử để «kiểm tra connection» không bảo đảm peer sẽ nhận request sau đó; connection có thể mất ngay sau lần kiểm tra. Phải xử lý lỗi trên thao tác thật và có retry/idempotency phù hợp.

## 27. State machine cho một phiên kết nối ở cấp ứng dụng

Ứng dụng nên biểu diễn vòng đời connection rõ ràng, thay vì dùng một boolean connected cho mọi trạng thái.

Ví dụ trạng thái:

```mermaid
stateDiagram-v2
    [*] --> Connecting
    Connecting --> Open: connect success
    Connecting --> Failed: connect error/timeout
    Open --> LocalWriteClosed: local half-close
    Open --> PeerWriteClosed: peer FIN / EOF
    Open --> Failed: reset/timeout
    LocalWriteClosed --> Closing: peer closes or protocol completes
    PeerWriteClosed --> Closing: local finishes sending
    LocalWriteClosed --> Failed: reset/timeout
    PeerWriteClosed --> Failed: reset/timeout
    Closing --> Closed: cleanup complete
    Failed --> Closed: cleanup complete
    Closed --> [*]
```

State machine thực tế có thể cần trạng thái riêng cho TLS, authentication, draining, reconnecting hoặc transaction in-flight. Mục tiêu là phân biệt:

- Kết nối đã thiết lập.
- Hướng gửi local đã đóng.
- Hướng gửi peer đã đóng.
- Kết nối bị reset/lỗi.
- Ứng dụng đang drain.
- Tài nguyên đã được cleanup hoàn tất.

## 28. Quy trình chẩn đoán kết nối bị mất

1. **Xác định tầng:** TCP socket, TLS session, application protocol hay connection pool?
2. **Xem kết quả I/O:** EOF, reset, broken pipe, timeout, cancellation hay network unreachable?
3. **Xác định hướng:** local write side, peer write side hay cả hai?
4. **Kiểm tra thời điểm:** peer gửi FIN/RST, heartbeat cuối, request cuối và timeout xảy ra khi nào?
5. **Kiểm tra trạng thái TCP:** FIN-WAIT, CLOSE-WAIT, TIME-WAIT hoặc socket state khác nếu công cụ hỗ trợ.
6. **Kiểm tra tài nguyên:** socket/handle, in-flight operation, callback, timer và pool entry có được giải phóng không?
7. **Đối chiếu network:** packet loss, route, firewall, NAT, proxy, load balancer và idle timeout.
8. **Đối chiếu application:** peer process còn khỏe không, event loop/worker có bị block không?
9. **Xem semantics protocol:** EOF có phải kết thúc message hợp lệ? TLS close_notify đã được nhận chưa?
10. **Xử lý phục hồi:** close, reconnect, retry có giới hạn, idempotency hoặc failover theo trạng thái nghiệp vụ.

### Metric hữu ích

| Metric | Dùng để quan sát |
| --- | --- |
| Active/open connection count | Số connection đang được ứng dụng giữ |
| Half-closed connection count | Số connection có một hướng đã đóng |
| CLOSE-WAIT/TIME-WAIT count | Trạng thái TCP đáng chú ý khi chẩn đoán |
| EOF/reset/error count | Cách connection kết thúc |
| Last successful I/O time | Thời điểm hoạt động thành công gần nhất |
| Last heartbeat/ack time | Thời điểm peer phản hồi gần nhất |
| Read/write timeout rate | Tỷ lệ thao tác vượt deadline |
| Reconnect/retry rate | Tần suất tạo lại kết nối và thử lại |
| In-flight request count | Request còn đang chờ kết quả |
| Connection pool waiters | Số request đang chờ connection |

Không dùng riêng TIME-WAIT hoặc một trạng thái TCP làm kết luận lỗi. Cần xét tải, vai trò endpoint, OS và hành vi đóng dự kiến.

## 29. Những ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu chính xác |
| --- | --- |
| «Half-close nghĩa là kết nối đã đóng một nửa và không dùng được nữa.» | Một hướng gửi đã kết thúc; hướng ngược lại vẫn có thể hoạt động. |
| «Nhận FIN nghĩa peer không thể nhận thêm dữ liệu.» | FIN kết thúc hướng gửi của peer; peer vẫn có thể nhận dữ liệu từ local. |
| «FIN và RST đều chỉ là đóng socket.» | FIN là đóng có trật tự một chiều; RST reset/abort kết nối. |
| «EOF nghĩa process peer đã chết.» | EOF thường chỉ nói peer đã kết thúc hướng gửi TCP. |
| «Gọi close là TCP handshake đã hoàn tất.» | Close giải phóng handle local; TCP có thể tiếp tục đóng nền hoặc còn descriptor khác giữ socket. |
| «Write thành công nghĩa peer đã xử lý dữ liệu.» | Write success không phải acknowledgement nghiệp vụ. |
| «Timeout chứng minh peer đã chết.» | Timeout chỉ nói chưa nhận được kết quả trong thời hạn. |
| «TCP keepalive chứng minh ứng dụng peer khỏe.» | Kernel có thể trả lời keepalive dù ứng dụng bị treo. |
| «Một socket còn mở trong pool chắc chắn còn dùng được.» | Connection có thể stale, half-closed hoặc bị peer/network loại bỏ. |
| «Gửi request xong phải close cả socket.» | Có thể half-close write side rồi tiếp tục đọc response. |
| «TCP FIN thay thế TLS close_notify.» | Hai tín hiệu thuộc hai tầng và có semantics khác nhau. |
| «TCP bảo đảm exactly-once cho request.» | TCP truyền byte theo luồng; xử lý nghiệp vụ cần ID, acknowledgement và idempotency. |

## 30. Tự kiểm tra

**Câu 1.** Client gửi hết request rồi gọi shutdown hướng gửi. Vì sao client vẫn có thể đọc response?

**Câu 2.** FIN từ peer có nghĩa gì đối với hướng gửi của peer và hướng gửi của local?

**Câu 3.** EOF khác connection reset ở điểm nào?

**Câu 4.** shutdown(SHUT_WR) khác close() ở mục đích chính nào?

**Câu 5.** Vì sao một socket ở CLOSE-WAIT lâu có thể gợi ý lỗi cleanup của ứng dụng?

**Câu 6.** Vì sao TCP keepalive không đủ để chứng minh ứng dụng peer đang xử lý request?

**Câu 7.** Một request đã được gửi nhưng client timeout trước khi nhận response. Vì sao retry có thể tạo side effect trùng?

**Câu 8.** TLS close_notify và TCP FIN khác nhau ở tầng nào?

**Câu 9.** Vì sao network blackhole có thể khiến kết nối stale tồn tại lâu mà không có lỗi ngay?

**Câu 10.** Một connection pool nên kiểm tra và loại bỏ những trạng thái nào trước khi tái sử dụng socket?

### Gợi ý đáp án

1. Vì shutdown hướng gửi chỉ kết thúc A → B; hướng nhận B → A vẫn hoạt động nên client có thể đọc response.
2. FIN nói peer sẽ không gửi thêm byte trên hướng peer → local; local vẫn có thể gửi trên hướng ngược lại nếu chưa đóng.
3. EOF là kết thúc có trật tự của luồng gửi sau khi dữ liệu trước FIN được đọc hết; reset là lỗi/hủy kết nối, không phải graceful EOF.
4. Shutdown thay đổi khả năng gửi/nhận theo hướng; close giải phóng handle/descriptor local và việc TCP đóng thực tế còn phụ thuộc tham chiếu, trạng thái và tùy chọn socket.
5. Peer đã gửi FIN nhưng local chưa hoàn tất đóng hướng gửi/giải phóng socket; ứng dụng có thể không xử lý EOF hoặc quên cleanup.
6. Kernel peer có thể vẫn phản hồi TCP keepalive dù process ứng dụng bị treo hoặc không xử lý message.
7. Server có thể đã commit side effect nhưng response bị mất; retry không có idempotency/deduplication có thể thực hiện lần hai.
8. close_notify thuộc TLS và báo kết thúc dữ liệu TLS theo hướng; FIN thuộc TCP và kết thúc luồng byte transport.
9. Packet bị drop im lặng, không có FIN/RST/ICMP tới local; phát hiện chỉ xảy ra khi retransmission, keepalive, heartbeat hoặc deadline thất bại.
10. EOF/half-close không phù hợp với protocol, reset/error, idle timeout, health state, in-flight operation và trạng thái TLS/protocol; chỉ tái sử dụng nếu contract cho phép.

## 31. Ghi nhớ

Khi kết thúc một phiên mạng hoặc phát hiện peer mất kết nối, hãy hỏi:

1. **Hướng nào đã đóng?** Local write, local read hay cả hai?
2. **Tín hiệu nào xuất hiện?** FIN, RST, EOF, I/O error hay timeout?
3. **Tầng nào đang kết thúc?** TCP, TLS hay application protocol?
4. **Dữ liệu cuối đã được xử lý chưa?** Write completion, peer acknowledgement và commit nghiệp vụ có khác nhau không?
5. **Có thể phát hiện peer mất im lặng bằng cách nào?** Keepalive, heartbeat, deadline và health check có phù hợp không?
6. **Tài nguyên đã được cleanup chưa?** Socket, buffer, timer, callback và pool entry có còn bị giữ không?

Half-close kết thúc một hướng gửi nhưng giữ hướng nhận còn hoạt động; full shutdown kết thúc cả hai hướng ở phía local; FIN là tín hiệu đóng có trật tự một chiều, còn RST là reset/abort. shutdown điều khiển hướng giao tiếp, trong khi close giải phóng handle local. EOF, reset và timeout mang ý nghĩa khác nhau; keepalive kiểm tra khả năng phản hồi của TCP peer, còn heartbeat kiểm tra phản hồi ở tầng ứng dụng. Một lần write thành công không chứng minh peer đã xử lý dữ liệu, và timeout không chứng minh side effect chưa xảy ra.

Đối với **runtime của chương trình và phần mềm nói chung**, hiểu đúng vòng đời đóng kết nối giúp xây dựng graceful shutdown, xử lý request/response sau half-close, tránh socket leak, phát hiện connection stale và phục hồi an toàn khi mạng hoặc peer gặp sự cố.
