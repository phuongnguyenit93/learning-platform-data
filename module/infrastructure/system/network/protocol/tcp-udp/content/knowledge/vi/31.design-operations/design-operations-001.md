# Chuyển yêu cầu nghiệp vụ thành tiêu chí truyền tải

Chọn TCP hay UDP nên bắt đầu từ điều ứng dụng phải bảo đảm cho người dùng và hệ thống, rồi mới chuyển thành tiêu chí kỹ thuật có thể đo được. Một yêu cầu như “phản hồi nhanh”, “không mất dữ liệu” hoặc “hỗ trợ nhiều thiết bị” chưa đủ để chọn transport. Cần làm rõ thời hạn, mức mất dữ liệu chấp nhận được, thứ tự thông điệp, kích thước, tốc độ gửi, hành vi khi mạng gián đoạn, bảo mật và cách vận hành.

TCP cung cấp luồng byte có kết nối, truyền lại dữ liệu bị mất và giao byte theo thứ tự. UDP gửi từng datagram độc lập, không tự bảo đảm giao nhận, thứ tự hay loại bỏ bản sao. QUIC chạy trên UDP nhưng cung cấp các stream tin cậy, mã hóa và cơ chế điều khiển truyền tải; vì vậy không nên đồng nhất “chạy trên UDP” với “ứng dụng phải tự làm mọi thứ”.

Bài học này trình bày quy trình biến mục tiêu nghiệp vụ thành tiêu chí đo được, lập hồ sơ traffic, chọn transport, xác định cơ chế ở tầng ứng dụng và kiểm thử bằng các tình huống thực tế. Kết quả cần là một quyết định có lý do, giới hạn rõ ràng và tiêu chí nghiệm thu có thể kiểm chứng.

## 1. Bắt đầu từ hành vi nghiệp vụ

Một nhóm sản phẩm thường mô tả yêu cầu bằng ngôn ngữ người dùng:

- “Lệnh điều khiển phải đến ngay.”
- “Không được mất giao dịch.”
- “Video phải mượt.”
- “Thiết bị gửi trạng thái liên tục.”
- “Hệ thống vẫn hoạt động khi mạng chập chờn.”
- “Có thể gửi hàng triệu thông báo mỗi phút.”

Các câu này chứa nhiều thuộc tính khác nhau. “Đến ngay” có thể nói về latency, nhưng cũng có thể nói về thời gian xử lý ở server. “Không mất giao dịch” là yêu cầu về kết quả nghiệp vụ, không chỉ về retransmission của TCP. “Video mượt” liên quan đến bitrate, jitter, frame deadline và khả năng bỏ frame cũ.

Trước khi chọn transport, hãy hỏi:

1. Thông điệp mang dữ liệu gì và ai cần nhận?
2. Người nhận cần dữ liệu mới nhất hay cần mọi thông điệp?
3. Thông điệp đến sai thứ tự có chấp nhận được không?
4. Một thông điệp đến trùng có gây side effect không?
5. Sau bao lâu dữ liệu trở nên vô ích?
6. Mất kết nối thì ứng dụng chờ, retry, buffer hay bỏ dữ liệu?
7. Tải bình thường, tải đỉnh và burst lớn nhất là bao nhiêu?
8. Dữ liệu có nhạy cảm hoặc cần xác thực nguồn gửi không?

Một quyết định tốt ghi rõ câu trả lời và người chịu trách nhiệm xác nhận chúng.

## 2. Phân biệt yêu cầu nghiệp vụ và thuộc tính transport

| Yêu cầu nghiệp vụ | Thuộc tính kỹ thuật cần xác định | Ví dụ tiêu chí đo được |
|---|---|---|
| Người dùng thấy kết quả nhanh | Latency end-to-end, connect time, server processing time | p95 hoàn tất dưới 300 ms |
| Giao dịch không bị thực hiện hai lần | Idempotency, deduplication, durable state | Cùng operation ID chỉ tạo một kết quả |
| Dữ liệu sự kiện không bị bỏ | Delivery guarantee, retry, persistence | Mọi event đã xác nhận được lưu bền vững |
| Trạng thái thiết bị phải mới | Freshness, age of information | Bản cập nhật hiển thị không cũ hơn 2 giây |
| Video không giật | Jitter, packet loss, playout deadline | Jitter buffer giữ trễ dưới ngưỡng đã thống nhất |
| Hỗ trợ nhiều thiết bị | Concurrent connections, packet rate, fan-in | 50.000 thiết bị hoạt động đồng thời |
| Hoạt động qua mạng doanh nghiệp | NAT/firewall traversal, port reachability | Kết nối thành công qua proxy/firewall được hỗ trợ |
| Dữ liệu phải riêng tư | Encryption, peer authentication, key lifecycle | TLS/DTLS/QUIC theo policy bảo mật |

Các con số trong cột ví dụ chỉ minh họa cách viết acceptance criteria. Giá trị thực tế phải được xác nhận theo người dùng, sản phẩm, hạ tầng và chi phí vận hành.

## 3. Chuyển từ từ ngữ mơ hồ sang ngưỡng định lượng

### “Nhanh”

Latency nên được đo theo phân vị, không chỉ trung bình:

- p50: trải nghiệm điển hình.
- p95: phần lớn request chậm hơn mức này vẫn phải nằm trong giới hạn.
- p99: tail latency, quan trọng với hệ thống có nhiều request hoặc fan-out.
- Maximum/timeout: deadline mà sau đó kết quả không còn hữu ích.

Ví dụ tiêu chí: “Với tải 2.000 request/giây và payload 1 KB, p95 từ lúc client gửi đến khi nhận phản hồi không vượt 250 ms, p99 không vượt 700 ms.”

Nêu rõ latency là one-way hay round-trip. TCP handshake thường cần một RTT trước khi gửi dữ liệu ứng dụng thông thường; TLS có thể thêm bước handshake. Kết nối đã được giữ sẵn có thể tránh chi phí thiết lập cho từng request. Không gộp thời gian DNS, connect, TLS và server processing thành một con số nếu cần chẩn đoán riêng.

### “Tin cậy”

Hỏi chính xác điều gì không được mất:

- Một packet?
- Một datagram?
- Một message nghiệp vụ?
- Một event đã được server xác nhận?
- Một giao dịch đã commit vào database?

TCP retransmission bảo vệ việc truyền byte trên một connection. Nó không bảo đảm server đã commit nghiệp vụ, và cũng không giúp client biết chắc kết quả nếu connection đứt sau khi server xử lý nhưng trước khi response đến client.

Tiêu chí nghiệp vụ có thể là: “Mọi lệnh có operation ID đã được server xác nhận phải có kết quả bền vững; retry cùng operation ID không được tạo thêm side effect.”

### “Theo thứ tự”

Xác định phạm vi thứ tự:

- Trong một connection?
- Giữa nhiều connection?
- Theo từng thiết bị?
- Theo từng tài khoản hoặc partition?
- Theo thời gian phát hay theo thứ tự xử lý?

TCP giữ thứ tự byte trong một connection. Nó không tự sắp xếp message giữa nhiều connection hoặc nhiều client. UDP không cung cấp ordering; ứng dụng cần sequence number, timestamp hoặc reorder buffer nếu yêu cầu nghiệp vụ đòi hỏi.

### “Chịu mất gói”

Tỷ lệ packet loss không giống tỷ lệ message loss. Một UDP datagram có thể bị mất hoàn toàn; một TCP segment mất có thể được truyền lại và không lộ thành byte thiếu cho ứng dụng, nhưng làm tăng latency và có thể giảm throughput.

Hãy đặt tiêu chí cho trải nghiệm cuối: tỷ lệ message bị bỏ, số lần retry, deadline miss, độ cũ dữ liệu hoặc tỷ lệ giao dịch chưa xác định kết quả.

## 4. Xây dựng hồ sơ traffic

Trước khi chọn transport, mô tả traffic theo một bộ trường thống nhất:

| Trường | Câu hỏi |
|---|---|
| Direction | Client-server, server-client, peer-to-peer hay fan-out? |
| Message size | Kích thước trung bình, p95, tối đa là bao nhiêu? |
| Message rate | Số message/giây trên mỗi sender và toàn hệ thống? |
| Burst | Có đợt tăng đột biến không; kéo dài bao lâu? |
| Payload rate | Tổng byte/giây mỗi chiều? |
| Packet rate | Số packet/giây, đặc biệt với message nhỏ? |
| Concurrency | Bao nhiêu socket/connection cùng hoạt động? |
| Lifetime | Kết nối sống vài giây, nhiều phút hay nhiều ngày? |
| Fan-out | Một message gửi đến một, một nhóm hay hàng triệu receiver? |
| Freshness | Dữ liệu cũ bao lâu thì không còn giá trị? |
| Ordering | Có cần thứ tự và phạm vi thứ tự là gì? |
| Reliability | Có retry, ACK nghiệp vụ, persistence hay bỏ được? |

Ví dụ: 10.000 thiết bị, mỗi thiết bị gửi một datagram 200 byte mỗi giây tạo ra khoảng 2 MB payload/giây trước overhead, nhưng đã tạo 10.000 message/giây. Với message nhỏ, packet rate và chi phí xử lý socket có thể quan trọng hơn tổng băng thông.

Phải phân biệt tải trung bình và tải đỉnh. Một hệ thống có trung bình 5.000 message/giây nhưng burst 100.000 message trong một giây cần queue, rate control và buffer khác với tải đều 5.000 message/giây.

## 5. Phân loại dữ liệu theo giá trị và deadline

Một cách hữu ích là chia message theo hậu quả khi đến muộn hoặc bị mất:

| Loại dữ liệu | Nếu mất | Nếu đến muộn | Nếu sai thứ tự |
|---|---|---|---|
| Lệnh thanh toán/điều khiển an toàn | Thường không chấp nhận | Có thể nguy hiểm hoặc vô ích | Có thể thay đổi kết quả |
| Event audit | Không chấp nhận | Có thể chấp nhận với độ trễ có giới hạn | Cần thứ tự theo aggregate hoặc partition |
| Telemetry trạng thái định kỳ | Có thể bỏ một mẫu | Mẫu cũ nhanh mất giá trị | Thường chọn mẫu mới nhất |
| Audio/video thời gian thực | Có thể che giấu một phần | Packet quá deadline thường bỏ | Reorder buffer ngắn có thể cần |
| Game state position | Có thể bỏ một số update | Update cũ thường vô ích | Dùng sequence/timestamp để chọn state mới |
| File/configuration | Không chấp nhận | Chờ được | Cần byte chính xác và thứ tự |

Không phải mọi message của một ứng dụng đều phải dùng cùng transport hoặc cùng policy. Control plane, bulk transfer và real-time updates có thể cần các đường truyền hoặc kênh logic khác nhau.

## 6. TCP cung cấp gì và không cung cấp gì?

TCP là transport hướng kết nối, cung cấp một luồng byte tin cậy và có thứ tự trong một connection:

- Handshake thiết lập trạng thái kết nối và đồng bộ sequence number.
- ACK xác nhận byte đã nhận theo cơ chế TCP.
- Retransmission phục hồi segment bị mất.
- Receive window hỗ trợ flow control để sender không vượt khả năng nhận của peer.
- Congestion control điều chỉnh tốc độ gửi theo tình trạng mạng.
- Byte được giao cho ứng dụng theo thứ tự.

TCP không giữ ranh giới message. Nếu ứng dụng gửi hai lần send(), receiver có thể đọc dữ liệu bằng một hoặc nhiều lần recv(). Ứng dụng phải có framing như length-prefix, delimiter hoặc format cố định.

TCP cũng không bảo đảm:

- Exactly-once execution của một thao tác nghiệp vụ.
- Thời gian hoàn tất cố định khi mạng lỗi.
- Thứ tự giữa các connection khác nhau.
- Dữ liệu đã được commit vào database chỉ vì client đã ghi vào socket.
- Peer là danh tính đáng tin nếu không có xác thực như TLS/mTLS hoặc cơ chế ứng dụng.

Khi một segment mất, các byte phía sau có thể chờ vì TCP phải giao stream theo thứ tự. Đây là head-of-line blocking trong một stream TCP.

## 7. UDP cung cấp gì và không cung cấp gì?

UDP là transport không kết nối ở tầng giao vận. Mỗi lần gửi tạo một datagram riêng, giữ ranh giới message:

- Không cần TCP three-way handshake.
- Không có retransmission hoặc ACK transport tích hợp.
- Không đảm bảo thứ tự.
- Không đảm bảo datagram không bị trùng.
- Không có flow control/congestion control tổng quát do UDP cung cấp cho ứng dụng.
- Có thể gửi một datagram đến nhiều receiver thông qua các cơ chế mạng phù hợp, nhưng multicast/broadcast phụ thuộc hạ tầng và policy.

UDP có thể phù hợp khi ứng dụng ưu tiên latency, message độc lập, dữ liệu cũ nhanh mất giá trị hoặc đã có cơ chế reliability riêng. Nếu ứng dụng cần ACK, retry, sequencing, congestion control, authentication hoặc reassembly, các cơ chế đó phải được thiết kế và kiểm thử ở tầng ứng dụng hoặc dùng một protocol đã chuẩn hóa.

UDP không có nghĩa packet luôn đến nhanh hơn TCP. Packet loss, queueing, Wi-Fi contention, congestion, NAT timeout và xử lý ứng dụng vẫn có thể tạo latency cao hoặc mất dữ liệu.

## 8. QUIC là một lựa chọn bổ sung

QUIC chạy trên UDP nhưng cung cấp các tính năng transport cấp cao:

- TLS 1.3 tích hợp để bảo vệ kết nối.
- Stream tin cậy, có thứ tự trong từng stream.
- Nhiều stream trên một connection.
- Congestion control và loss recovery.
- Connection migration trong các điều kiện hỗ trợ.
- Có thể dùng QUIC DATAGRAM cho dữ liệu không cần reliability theo stream, nếu triển khai và peer hỗ trợ extension tương ứng.

QUIC có thể giảm head-of-line blocking giữa các stream so với nhiều message cùng nằm trên một TCP stream, nhưng mỗi stream vẫn có thứ tự riêng. Packet loss vẫn ảnh hưởng đến dữ liệu cần retransmit và có thể làm chậm các stream tùy tình trạng congestion/packet scheduling.

QUIC không phải “UDP không tin cậy”. Đây là một transport protocol chạy trên UDP với state, bảo mật và cơ chế phục hồi riêng. Việc chọn QUIC cần xét thư viện, khả năng triển khai ở client/server, observability, firewall/NAT và chính sách mạng.

## 9. Ma trận chọn transport ban đầu

| Nhu cầu | Lựa chọn thường phù hợp | Lý do và điều cần xác minh |
|---|---|---|
| API request/response thông thường | TCP + TLS hoặc HTTP/3 trên QUIC | Cần reliability, framing và xác thực; đo connection reuse và tail latency |
| Truyền file, backup, database stream | TCP + TLS hoặc giao thức dựa trên TCP | Cần byte chính xác, thứ tự và retry ở tầng ứng dụng |
| Telemetry định kỳ, mẫu cũ có thể bỏ | UDP có protocol ứng dụng rõ ràng | Message độc lập, ưu tiên freshness; cần sequence, authentication và rate control nếu cần |
| Audio/video real-time | RTP/UDP với cơ chế phù hợp, WebRTC hoặc giải pháp chuẩn | Deadline/jitter quan trọng; dùng concealment, jitter buffer, congestion control |
| Game state cập nhật liên tục | UDP hoặc QUIC DATAGRAM tùy kiến trúc | Update cũ có thể bỏ; cần sequence, snapshot/resync và chống spoofing |
| Lệnh nghiệp vụ cần kết quả bền vững | TCP/TLS, QUIC stream hoặc messaging protocol tin cậy | Cần ACK nghiệp vụ, idempotency, persistence và audit |
| Nhiều loại traffic có yêu cầu khác nhau | Nhiều channel/stream hoặc transport | Tách control, bulk và real-time; đo tổng chi phí vận hành |

Đây là điểm xuất phát, không phải quy tắc cứng. Một protocol ứng dụng được thiết kế tốt trên UDP có thể đáng tin cậy cho một loại workload; một ứng dụng TCP có thể vẫn có lỗi nghiệp vụ nếu retry không an toàn.

## 10. Chuyển reliability thành hợp đồng giao nhận

Đừng ghi “dùng TCP để không mất dữ liệu” rồi dừng lại. Hãy xác định các trạng thái của một message:

1. Sender tạo message.
2. Message được đưa vào socket hoặc queue cục bộ.
3. Peer transport nhận byte/datagram.
4. Ứng dụng peer parse và xác thực message.
5. Nghiệp vụ được chấp nhận.
6. Side effect được commit bền vững.
7. Sender nhận acknowledgement nghiệp vụ.

Mỗi bước có ý nghĩa khác nhau. send() thành công thường chỉ cho biết dữ liệu đã được chấp nhận vào buffer gửi cục bộ, không chứng minh peer nhận hoặc xử lý. TCP ACK xác nhận byte ở tầng transport, không phải transaction đã commit.

Một hợp đồng giao nhận cần nêu rõ:

- Thời điểm sender được phép coi message là accepted.
- ACK có nghĩa là nhận ở transport, nhận ở application hay commit bền vững?
- Bao lâu không có ACK thì retry?
- Retry dùng cùng message ID hay ID mới?
- Receiver deduplicate trong bao lâu?
- Khi kết quả chưa xác định, client truy vấn trạng thái bằng cách nào?
- Message hết hạn có bị bỏ hay đưa vào dead-letter queue?

## 11. Exactly-once và idempotency

Transport không tự cung cấp exactly-once business execution. Ví dụ:

1. Client gửi lệnh charge 100.
2. Server xử lý và commit giao dịch.
3. Response bị mất trên đường về.
4. Client timeout và gửi lại lệnh.

Nếu server không nhận ra đây là cùng một operation, giao dịch có thể bị thực hiện hai lần dù TCP đã truyền byte tin cậy trong từng connection.

Giải pháp phổ biến là idempotency key hoặc operation ID:

~~~text
operation_id = "order-842-charge-attempt-1"

handle(request):
    if operation_id đã có kết quả:
        trả lại kết quả đã lưu
    else:
        thực hiện side effect
        lưu kết quả gắn với operation_id
        trả kết quả
~~~

Việc ghi operation ID và side effect cần được bảo vệ bằng transaction hoặc cơ chế atomic phù hợp. Nếu dedup state chỉ nằm trong RAM, restart server có thể làm mất trạng thái và cho phép thực hiện lặp.

Với UDP, retry và duplicate càng cần được tính đến vì transport không loại datagram trùng. Dùng sequence/message ID, replay window hoặc idempotency key theo semantics nghiệp vụ.

## 12. Chuyển ordering thành phạm vi rõ ràng

Yêu cầu “message phải đúng thứ tự” cần nêu thứ tự của cái gì:

- Thứ tự byte trong một TCP stream.
- Thứ tự message của cùng một device.
- Thứ tự event trên cùng một account/order.
- Thứ tự toàn cục giữa tất cả sender.

Thứ tự toàn cục thường tốn chi phí đồng bộ và giảm khả năng scale. Nếu chỉ cần thứ tự theo entity, partition key hoặc sequence number theo entity thường phù hợp hơn.

Với UDP, receiver có thể:

- Chấp nhận out-of-order và xử lý độc lập.
- Bỏ message có sequence thấp hơn state mới nhất.
- Giữ reorder buffer trong một khoảng thời gian ngắn.
- Yêu cầu retransmit một range còn thiếu.
- Yêu cầu snapshot mới nếu gap quá lớn.

Chọn chính sách theo giá trị dữ liệu. Với vị trí game, bỏ update cũ có thể tốt hơn chờ đủ thứ tự. Với event ledger, bỏ event hoặc đảo thứ tự có thể không chấp nhận được.

## 13. Deadline, timeout và retry budget

Mỗi thao tác nên có một deadline tổng thể và chia ngân sách cho từng bước:

~~~text
Tổng deadline: 2.000 ms
  DNS:              200 ms
  TCP connect:      400 ms
  TLS handshake:    400 ms
  Request/response: 800 ms
  Dự phòng:         200 ms
~~~

Các số trên chỉ là ví dụ. Trong hệ thống thực, timeout phải dựa trên latency distribution, mạng người dùng, retry policy và mục tiêu sản phẩm.

Nguyên tắc:

- Không để mỗi tầng retry độc lập mà không có budget chung; retry lồng nhau có thể nhân tải.
- Retry chỉ khi lỗi có khả năng tạm thời và operation an toàn khi chạy lại.
- Dùng exponential backoff có jitter để tránh nhiều client retry đồng thời.
- Giới hạn số lần retry và tổng thời gian retry.
- Hủy công việc khi deadline đã hết; không tiếp tục tạo tải cho request không còn giá trị.
- Phân biệt connect timeout, TLS timeout, request timeout và business processing timeout.

Đối với UDP real-time, retransmission có thể đến quá muộn. Nếu message đã quá deadline, bỏ message thường tốt hơn gửi lại. Đối với lệnh quan trọng, retry phải đi cùng message ID, deduplication và acknowledgement nghiệp vụ.

## 14. Flow control, congestion control và backpressure

TCP có flow control bằng receive window và congestion control để điều chỉnh tốc độ sender theo khả năng receiver và mạng. UDP không có hai cơ chế tổng quát tương đương tự động cho ứng dụng.

Nếu ứng dụng UDP gửi nhanh hơn receiver xử lý:

- Socket receive queue tăng.
- Kernel có thể drop datagram khi buffer đầy.
- CPU và memory pressure tăng.
- Loss có thể tăng theo burst.

Ứng dụng UDP có tải lớn cần một cơ chế rate control/congestion control phù hợp, hoặc dùng giao thức đã chuẩn hóa như QUIC/RTP profile phù hợp. Không nên tăng tốc độ gửi liên tục chỉ vì sender không nhận ACK.

Ở tầng ứng dụng, backpressure có thể biểu diễn qua:

- Queue depth và high-water mark.
- Giới hạn số message đang chờ.
- Giới hạn byte đang in-flight.
- Credit/window do receiver cấp.
- Tạm dừng producer hoặc giảm sampling rate.
- Drop dữ liệu cũ theo policy đã thống nhất.

Với TCP, flow control không thay thế backpressure nghiệp vụ. Server vẫn có thể nhận byte vào kernel nhưng application worker queue hoặc database phía sau bị quá tải.

## 15. Kích thước message và MTU

Nếu UDP datagram vượt Path MTU, IP có thể phân mảnh hoặc packet bị drop theo chính sách/phiên bản IP. Một fragment mất làm cả datagram không thể reassemble. Với IPv6, router không fragment packet đang forward; nó gửi ICMPv6 Packet Too Big để sender điều chỉnh.

Vì vậy, tiêu chí thiết kế UDP cần có:

- Kích thước datagram tối đa.
- PMTU dự kiến và overhead của tunnel/VPN.
- Cách xử lý ICMP Fragmentation Needed/Packet Too Big.
- Có cho phép fragmentation không, và lý do.
- Cách chia message ở tầng ứng dụng nếu payload lớn.
- Giới hạn reassembly memory, số chunk và timeout.

Với IP MTU 1500 và header cơ bản, UDP payload không phân mảnh tối đa xấp xỉ 1472 byte cho IPv4 và 1452 byte cho IPv6. Đây chỉ là ví dụ; PMTU thực tế và header bổ sung có thể làm giới hạn thấp hơn.

TCP tự chia byte stream thành segment phù hợp MSS/PMTU theo cơ chế transport, nhưng ứng dụng vẫn phải framing message và xử lý deadline. TCP không biến một request lớn thành một message atomic ở tầng ứng dụng.

## 16. Bảo mật là tiêu chí chọn transport

Không dùng địa chỉ IP hoặc source port làm danh tính duy nhất. NAT, proxy và spoofing có thể làm tuple thay đổi hoặc bị giả mạo.

Các lựa chọn thường gặp:

- TCP: TLS để mã hóa, bảo vệ toàn vẹn và xác thực peer; mTLS khi cần xác thực client bằng certificate.
- UDP: DTLS cho datagram security hoặc dùng giao thức chuẩn như QUIC.
- Application message: HMAC/chữ ký số/AEAD khi cần xác thực message độc lập qua nhiều hop hoặc lưu trữ lâu dài; phải có key management và replay protection.

Nếu dùng UDP tự xây protocol, cần quyết định cách chống giả mạo, replay, amplification, key rotation và rate limiting. Không tự thiết kế primitive mật mã. Một datagram có HMAC hợp lệ vẫn có thể bị replay; cần nonce, sequence number hoặc cơ chế freshness.

Phân quyền vẫn là quyết định ở tầng ứng dụng. TLS peer đã xác thực không tự động có quyền thực hiện mọi action trên mọi resource.

## 17. Khả năng đi qua NAT, firewall và mạng doanh nghiệp

Một transport có thể phù hợp về kỹ thuật nhưng không hoạt động trong môi trường người dùng:

- Một số firewall chỉ cho phép TCP đến các port nhất định.
- UDP có thể bị giới hạn, rate-limit hoặc timeout mapping nhanh hơn.
- NAT có thể xóa mapping UDP khi không có traffic trong một khoảng thời gian.
- Load balancer có thể hỗ trợ TCP nhưng chưa hỗ trợ UDP hoặc QUIC.
- Proxy HTTP có thể chỉ hỗ trợ một số phiên bản/protocol.
- Mạng di động và Wi-Fi có thể đổi địa chỉ hoặc đường đi khi thiết bị di chuyển.

Yêu cầu triển khai cần nêu rõ port, protocol, NAT behavior, keepalive, fallback và cách phát hiện path không hỗ trợ. QUIC có thể cần fallback sang TCP/TLS trong môi trường chặn UDP, tùy sản phẩm.

Không gửi keepalive quá dày một cách tùy tiện. Keepalive tiêu thụ pin, băng thông và tài nguyên NAT. Chọn interval theo NAT timeout thực tế, yêu cầu phát hiện mất kết nối và chi phí thiết bị.

## 18. Hồ sơ transport mẫu cho các workload

### API quản lý đơn hàng

| Thuộc tính | Yêu cầu |
|---|---|
| Semantics | Request/response, kết quả nghiệp vụ phải xác định |
| Reliability | Không mất request đã được xác nhận; retry an toàn bằng idempotency key |
| Ordering | Theo order ID nếu có chuỗi cập nhật |
| Latency | p95/p99 được xác định theo trải nghiệm checkout |
| Message size | JSON nhỏ đến trung bình; giới hạn request body |
| Security | TLS, token/certificate, authorization theo tenant |
| Candidate | TCP + TLS hoặc QUIC stream |

### Telemetry nhiệt độ định kỳ

| Thuộc tính | Yêu cầu |
|---|---|
| Semantics | Mỗi mẫu có device ID, sequence và timestamp |
| Reliability | Có thể bỏ một số mẫu; cần biết mẫu mới nhất |
| Ordering | Không cần giữ mọi mẫu theo thứ tự; phát hiện stale/duplicate |
| Latency | Mẫu mới nên đến trong vài giây |
| Message size | Datagram nhỏ, nằm dưới PMTU an toàn |
| Security | Xác thực thiết bị, chống replay, quota theo device |
| Candidate | UDP có application protocol; TCP cũng có thể phù hợp nếu cần stream ổn định |

### Audio/video tương tác

| Thuộc tính | Yêu cầu |
|---|---|
| Semantics | Media có deadline phát; frame quá cũ có thể bỏ |
| Reliability | Có thể chấp nhận mất giới hạn; concealment/FEC/recovery theo codec |
| Ordering | Reorder trong cửa sổ jitter buffer |
| Latency | One-way latency và jitter phải có ngưỡng |
| Message size | Packetized media theo MTU |
| Security | DTLS-SRTP/QUIC hoặc profile chuẩn của giải pháp |
| Candidate | RTP/UDP, WebRTC hoặc giải pháp real-time chuẩn |

### Tải file cấu hình

| Thuộc tính | Yêu cầu |
|---|---|
| Semantics | Nội dung phải chính xác và đầy đủ |
| Reliability | Không chấp nhận thiếu byte; hỗ trợ resume/checksum |
| Ordering | Byte stream hoặc chunk có offset |
| Latency | Throughput quan trọng hơn latency của từng chunk |
| Message size | Lớn, truyền theo stream |
| Security | TLS, xác thực và quyền ghi/đọc |
| Candidate | TCP + TLS hoặc QUIC stream |

## 19. Ví dụ chuyển một yêu cầu thành tiêu chí nghiệm thu

Yêu cầu ban đầu: “Thiết bị gửi cảnh báo nhanh và server không được bỏ cảnh báo.”

Phân tích:

1. Cảnh báo có khác telemetry định kỳ không? Có: cảnh báo là sự kiện cần xử lý.
2. Đến muộn bao lâu thì mất giá trị? Ví dụ 5 giây.
3. Có được phép duplicate không? Transport có thể retry; nghiệp vụ cần deduplicate.
4. Server xác nhận khi nào? Sau khi ghi bền vững vào event store.
5. Mạng mất kết nối thì thiết bị làm gì? Lưu hàng đợi cục bộ có giới hạn và retry sau khi reconnect.
6. Cần thứ tự nào? Theo từng device sequence, không cần thứ tự toàn cục.

Tiêu chí có thể viết:

- Mỗi cảnh báo có event_id, device_id, sequence và created_at.
- Server trả application ACK chỉ sau khi event được lưu bền vững.
- Gửi lại cùng event_id không tạo thêm event.
- Thiết bị lưu cảnh báo chưa được ACK trong durable queue có giới hạn.
- Cảnh báo có deadline 5 giây; event quá hạn được đánh dấu stale theo policy.
- p95 từ lúc server nhận packet đến lúc ghi event store dưới ngưỡng đã thống nhất.
- Hệ thống đo queue depth, retry count, duplicate count, stale count và delivery latency.

Với hợp đồng này, TCP/TLS là lựa chọn đơn giản nếu thiết bị duy trì kết nối và mạng cho phép. UDP chỉ nên chọn nếu cần đặc tính datagram/latency cụ thể và đội ngũ sẵn sàng triển khai ACK nghiệp vụ, retry, dedup, bảo mật và congestion handling. Việc chọn transport là một phần của thiết kế; semantics lưu bền vững mới bảo đảm yêu cầu “không bỏ cảnh báo”.

## 20. Ví dụ: cập nhật vị trí trong game

Yêu cầu “mọi vị trí phải đến server” có thể tạo ra kết quả xấu nếu áp dụng TCP một cách máy móc. Một update vị trí cũ thường không còn hữu ích khi update mới hơn đã được tạo.

Một hồ sơ phù hợp hơn:

- Mỗi update có player ID, sequence number và timestamp.
- Receiver giữ state mới nhất theo player.
- Update có sequence thấp hơn state hiện tại bị bỏ.
- Một số packet mất được chấp nhận; snapshot định kỳ đồng bộ lại state.
- Lệnh quan trọng như mua vật phẩm dùng channel tin cậy và idempotency key.
- UDP traffic phải có congestion control/rate limit, xác thực và chống replay.

Trong cùng game, state update và giao dịch mua vật phẩm có thể có semantics khác nhau. Không nhất thiết phải ép chúng vào một policy truyền tải duy nhất.

## 21. Ghi acceptance criteria và SLO

Một tiêu chí truyền tải tốt có thể được kiểm thử tự động hoặc đo ở staging/production. Nó cần có:

- Workload: loại message, payload size, packet/message rate và concurrency.
- Network profile: RTT, jitter, loss, MTU, bandwidth và NAT/firewall conditions.
- Metric: latency percentiles, delivery rate, stale rate, duplicate rate, throughput và resource use.
- Threshold: ngưỡng pass/fail rõ ràng.
- Observation point: đo tại sender, receiver, proxy hay nơi commit nghiệp vụ.
- Time window: thời gian chạy và thời gian tổng hợp.
- Failure behavior: kết quả mong đợi khi mất mạng, timeout, retry hoặc server restart.

Ví dụ:

~~~text
Workload:
  20,000 devices
  1 telemetry message/device/second
  payload p95 = 180 bytes

Network:
  RTT p95 = 120 ms
  random loss test = 1%
  device reconnect burst = 2,000 devices/minute

Acceptance:
  p95 ingestion latency < 500 ms
  latest-state age p95 < 2 seconds
  duplicate update does not regress device sequence
  server CPU < agreed capacity threshold
  receive queue drops = 0 at target load
~~~

Các số liệu ví dụ cần thay bằng yêu cầu thực. Ghi rõ test có dùng TCP, UDP hay QUIC, phiên bản thư viện, kernel, cipher suite và cấu hình socket để kết quả có thể lặp lại.

## 22. Đo ở đúng tầng

Để không nhầm transport với nghiệp vụ, đo nhiều mốc:

~~~text
Client create
    |
    v
Socket send
    |
    v
Peer transport receive
    |
    v
Application parse/authenticate
    |
    v
Business accepted
    |
    v
Durable commit
    |
    v
Application ACK
    |
    v
Client observes result
~~~

Một TCP ACK nằm gần giai đoạn transport receive, không nằm ở durable commit. Một UDP datagram có mặt trong packet capture cũng chưa chứng minh application đã đọc nó. Một HTTP 200 có thể chỉ có nghĩa request được nhận hoặc xử lý theo hợp đồng API; cần xác định rõ.

Nên có correlation ID/operation ID xuyên suốt các bước. Với proxy, ghi riêng connection ID cho client-facing leg và upstream leg để biết timeout nằm ở đâu.

## 23. Kiểm thử trước khi chốt transport

Một kế hoạch test tối thiểu nên bao gồm:

1. Baseline trên mạng bình thường.
2. RTT tăng và jitter.
3. Packet loss ngẫu nhiên và burst loss.
4. Reordering và duplicate datagram.
5. Bandwidth thấp và congestion.
6. MTU/PMTU thấp, ICMP Packet Too Big bị lọc trong lab.
7. Client reconnect đồng loạt sau outage.
8. Server restart khi message đang in-flight.
9. Proxy/NAT idle timeout và đường đi bất đối xứng.
10. Retry sau khi server commit nhưng response bị mất.
11. Payload lớn, socket buffer nhỏ và queue overflow.
12. Kiểm tra xác thực, authorization, replay và rate limit.

So sánh TCP, UDP hoặc QUIC dưới cùng workload và network profile. Giữ số client, payload, bitrate, concurrency và điểm đo giống nhau. Nếu chỉ đo throughput trên mạng LAN sạch, kết quả có thể không phản ánh hành vi ở mạng di động hoặc VPN.

## 24. Mẫu quyết định transport

Ghi quyết định trong một tài liệu ngắn:

~~~text
Use case:
Business outcome:
Message semantics:
  - loss tolerance:
  - ordering scope:
  - duplicate behavior:
  - freshness/deadline:
Traffic profile:
  - payload size p50/p95/max:
  - messages/sec average/peak:
  - concurrency:
  - direction/fan-out:
Network assumptions:
  - RTT/jitter/loss:
  - MTU/PMTU:
  - NAT/firewall/proxy:
Security:
Candidate transport:
Application mechanisms:
  - framing:
  - ACK/retry:
  - idempotency/dedup:
  - congestion/backpressure:
  - authentication:
Failure behavior:
Observability:
Acceptance criteria:
Rejected alternatives and reason:
~~~

Nếu một trường chưa biết, ghi rõ là giả định và tạo test hoặc câu hỏi cần xác minh. Đừng biến giả định về mạng thành yêu cầu cố định mà không có bằng chứng.

## 25. Những hiểu lầm thường gặp

- **TCP bảo đảm exactly-once:** không đúng. TCP truyền byte tin cậy trong connection; ứng dụng vẫn cần idempotency và trạng thái nghiệp vụ.
- **UDP luôn nhanh hơn TCP:** không đúng. Kết quả phụ thuộc handshake, RTT, congestion, packet loss, xử lý và workload.
- **Dùng UDP nghĩa không cần reliability:** không đúng nếu nghiệp vụ yêu cầu giao nhận; khi đó cần ACK/retry/persistence ở tầng ứng dụng hoặc protocol phù hợp.
- **TCP giữ thứ tự mọi message của hệ thống:** không đúng. Nó giữ thứ tự byte trong từng connection.
- **UDP chỉ dùng cho video/game:** không đúng. UDP còn được dùng cho telemetry, discovery, DNS và nhiều protocol khác; semantics mới quyết định.
- **QUIC chỉ là UDP không mã hóa:** không đúng. QUIC tích hợp TLS 1.3, stream, loss recovery và congestion control.
- **TCP ACK nghĩa server đã lưu dữ liệu:** không đúng. ACK xác nhận byte ở transport, không phải commit nghiệp vụ.
- **Tăng retry làm hệ thống tin cậy hơn:** không luôn đúng. Retry không có budget, backoff và idempotency có thể tạo overload hoặc side effect trùng.
- **Một transport phù hợp cho mọi loại message trong ứng dụng:** không nhất thiết. Control, bulk và real-time có thể có yêu cầu khác nhau.
- **Latency trung bình đủ để mô tả trải nghiệm:** không đúng. p95/p99 và deadline miss thường quan trọng hơn với người dùng.

## 26. Ghi nhớ

- Bắt đầu từ hành vi nghiệp vụ và hậu quả khi message mất, trùng, muộn hoặc sai thứ tự.
- Chuyển các từ “nhanh”, “tin cậy” và “chịu tải” thành latency percentiles, deadline, delivery semantics, message rate và concurrency.
- Xây dựng traffic profile gồm payload size, packet rate, burst, fan-out, connection lifetime và freshness.
- TCP cung cấp stream byte tin cậy, có thứ tự trong một connection; ứng dụng phải framing message.
- UDP giữ ranh giới datagram nhưng không tự bảo đảm delivery, ordering, duplicate suppression, flow control hoặc congestion control.
- QUIC chạy trên UDP nhưng cung cấp stream tin cậy, TLS 1.3, loss recovery và congestion control.
- TCP ACK không phải application ACK và không chứng minh transaction đã commit.
- Exactly-once nghiệp vụ cần operation ID/idempotency, deduplication và trạng thái bền vững.
- Ordering cần có phạm vi; thứ tự toàn cục thường tốn chi phí hơn thứ tự theo entity/partition.
- Deadline, timeout, retry và backoff phải có ngân sách chung; bỏ dữ liệu đã quá hạn khi nó không còn giá trị.
- UDP cần cơ chế rate control/congestion control, authentication, replay protection và PMTU phù hợp khi yêu cầu workload đòi hỏi.
- Kiểm tra NAT, firewall, proxy, IPv4/IPv6 và khả năng triển khai trước khi chốt protocol.
- Đo ở cả transport lẫn business commit; dùng cùng workload/network profile khi so sánh.
- Ghi lại giả định, tiêu chí nghiệm thu, failure behavior và lý do loại phương án khác.

Một quyết định transport có thể giải thích được khi mỗi lựa chọn đều gắn với yêu cầu đo được: dữ liệu nào được phép mất, deadline là bao lâu, thứ tự cần trong phạm vi nào, retry có an toàn không, tải đỉnh ra sao và môi trường mạng hỗ trợ gì. Hãy dùng những tiêu chí đó để chọn TCP, UDP hoặc QUIC, rồi kiểm thử cả trường hợp bình thường lẫn lỗi trước khi đưa thiết kế vào vận hành.
