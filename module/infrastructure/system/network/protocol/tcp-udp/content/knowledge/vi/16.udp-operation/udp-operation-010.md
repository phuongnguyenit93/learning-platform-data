# UDP không tự điều khiển luồng hay tắc nghẽn

UDP gửi từng datagram độc lập và cung cấp rất ít cơ chế ở tầng vận chuyển. UDP không thiết lập kết nối, không đánh số thứ tự datagram, không gửi ACK, không truyền lại dữ liệu bị mất và không quảng bá cửa sổ nhận cho bên gửi. Vì vậy, **UDP không có flow control và congestion control tích hợp như TCP**.

Điều đó không có nghĩa ứng dụng UDP được miễn trách nhiệm khi gửi quá nhanh. Nếu ứng dụng tạo datagram nhanh hơn khả năng xử lý của máy nhận, bộ đệm nhận có thể đầy và datagram bị loại bỏ. Nếu nhiều ứng dụng gửi quá nhiều dữ liệu vào một đường truyền, hàng đợi mạng có thể tăng, packet bị mất và độ trễ tăng. Ứng dụng UDP chạy trên mạng cần tự chọn tốc độ gửi phù hợp và bổ sung phản hồi khi yêu cầu của nó cần kiểm soát luồng hoặc tắc nghẽn.

Bài học này phân biệt flow control với congestion control, giải thích điều xảy ra khi UDP vượt khả năng tiếp nhận, và trình bày những cơ chế ở tầng ứng dụng có thể bổ sung để sử dụng UDP an toàn.

## 1. UDP cung cấp gì và không cung cấp gì?

UDP là giao thức vận chuyển không kết nối (*connectionless*). Mỗi lần gửi tạo một datagram có ranh giới riêng; bên nhận đọc một datagram tại một thời điểm. UDP không duy trì trạng thái kết nối kiểu TCP và không thương lượng các tham số điều khiển luồng trong handshake.

UDP cung cấp:

- Ghép kênh và phân kênh theo cổng nguồn/đích.
- Ranh giới datagram được giữ ở tầng UDP.
- Trường Length để xác định độ dài UDP header cộng dữ liệu.
- Checksum để kiểm tra lỗi khi checksum được sử dụng theo quy tắc IPv4/IPv6.

UDP không tự cung cấp:

- ACK xác nhận datagram đã đến.
- Sequence number để sắp xếp datagram.
- Retransmission khi datagram bị mất.
- Flow control giữa bên gửi và bên nhận.
- Congestion control để điều chỉnh tốc độ theo tình trạng mạng.
- Bảo đảm giao datagram, loại bỏ trùng lặp hoặc thời hạn giao nhận.

| Đặc tính | TCP | UDP |
|---|---|---|
| Kiểu truyền | Luồng byte có kết nối | Datagram độc lập |
| Thứ tự | TCP giao byte theo thứ tự | UDP không sắp xếp datagram |
| ACK | Có | Không có ở tầng UDP |
| Retransmission | TCP tự truyền lại dữ liệu chưa được xác nhận | Ứng dụng hoặc giao thức phía trên tự quyết định |
| Flow control | Có receive window (`rwnd`) | Không có cửa sổ nhận tích hợp |
| Congestion control | Có thuật toán ở tầng TCP | Không có thuật toán tích hợp ở UDP |
| Ranh giới thông điệp | Ứng dụng phải tự framing luồng byte | Mỗi lần gửi UDP tạo một datagram |

UDP tối giản giúp ứng dụng tự chọn cách xử lý độ trễ, mất dữ liệu và kích thước thông điệp. Đổi lại, ứng dụng phải tự bổ sung những bảo đảm mà nghiệp vụ cần.

## 2. Flow control là gì?

**Flow control (điều khiển luồng)** bảo vệ bên nhận khỏi bị gửi dữ liệu nhanh hơn khả năng tiếp nhận và xử lý của nó. Vấn đề trọng tâm là khả năng của receiver, ví dụ:

- Dung lượng receive buffer còn trống.
- Tốc độ ứng dụng đọc socket.
- Khả năng giải mã hoặc xử lý datagram.
- Giới hạn bộ nhớ và hàng đợi của tiến trình.

Trong TCP, bên nhận quảng bá receive window (`rwnd`) để bên gửi biết lượng dữ liệu mà nó có thể tiếp nhận thêm. Bên gửi giới hạn lượng dữ liệu đang bay dựa trên cửa sổ nhận và congestion window.

UDP không có trường tương đương `rwnd`. Bên gửi không tự biết receive buffer của peer còn bao nhiêu chỗ và không nhận thông báo chuẩn ở tầng UDP khi ứng dụng bên nhận bị quá tải.

## 3. Điều gì xảy ra khi UDP gửi nhanh hơn ứng dụng nhận?

Giả sử một ứng dụng gửi 20.000 datagram mỗi giây, nhưng ứng dụng nhận chỉ xử lý được 12.000 datagram mỗi giây. Nếu không có cơ chế giảm tốc hoặc giới hạn hàng đợi, số datagram chờ xử lý sẽ tăng dần.

~~~text
Bên gửi: 20.000 datagram/giây
              |
              v
       +----------------+
       | Receive buffer |  <-- hàng đợi tăng dần
       +----------------+
              |
              v
Bên nhận: 12.000 datagram/giây

Chênh lệch: 8.000 datagram/giây
~~~

Khi buffer hoặc hàng đợi của kernel đầy, datagram đến sau có thể bị loại bỏ. UDP không gửi thông báo flow-control trở lại sender để yêu cầu giảm tốc. Ứng dụng nhận có thể thấy khoảng trống trong chuỗi dữ liệu nếu giao thức ứng dụng tự đánh số datagram; nếu không có sequence number, nó có thể chỉ thấy dữ liệu đến ít hơn dự kiến.

Các giới hạn có thể xuất hiện ở nhiều nơi:

- Bộ đệm nhận của socket trong kernel.
- Hàng đợi xử lý của tiến trình ứng dụng.
- CPU không giải mã hoặc xử lý kịp datagram.
- Bộ nhớ hoặc giới hạn hàng đợi do ứng dụng đặt.
- Thiết bị mạng trung gian hoặc hàng đợi của giao diện mạng.

Tăng receive buffer có thể hấp thụ burst ngắn, nhưng không giải quyết được tình trạng dài hạn khi tốc độ đến luôn cao hơn tốc độ xử lý. Khi đó, hàng đợi chỉ đầy chậm hơn và độ trễ có thể tăng trước khi datagram bị loại bỏ.

## 4. Buffer socket không phải flow control end-to-end

Hệ điều hành có send buffer và receive buffer cho socket UDP. Những buffer này quản lý dữ liệu cục bộ giữa ứng dụng và kernel; chúng không phải cơ chế flow control giữa hai đầu.

Ví dụ:

- `sendto()` thành công thường chỉ cho biết datagram đã được chấp nhận ở phía cục bộ để gửi. Nó không xác nhận peer đã nhận hoặc xử lý datagram.
- Nếu send buffer hoặc tài nguyên cục bộ không đủ, lời gọi gửi có thể thất bại hoặc trả lỗi tùy API và chế độ socket.
- Receive buffer có thể chứa datagram chờ ứng dụng đọc.
- Nếu receive buffer đầy, kernel có thể loại bỏ datagram mới đến.
- UDP không tự gửi thông báo cho sender biết receiver buffer đã đầy.

Do đó, việc tăng kích thước socket buffer chỉ là điều chỉnh năng lực đệm cục bộ. Nó không cho sender biết tốc độ an toàn để gửi đến peer và không thay thế giao thức phản hồi ở tầng ứng dụng.

## 5. Congestion control là gì?

**Congestion control (điều khiển tắc nghẽn)** bảo vệ mạng khỏi lượng dữ liệu đưa vào vượt quá khả năng chuyển tiếp của các liên kết và router. Nó tập trung vào tình trạng của đường truyền, không chỉ khả năng của một ứng dụng nhận cụ thể.

Khi nhiều nguồn cùng gửi dữ liệu vào một nút thắt cổ chai:

- Hàng đợi router có thể tăng dài.
- Queueing delay và RTT tăng.
- Bộ đệm có thể đầy và packet bị loại bỏ.
- Các luồng khác cùng chia sẻ liên kết bị ảnh hưởng.
- Lưu lượng retransmission có thể làm tải tăng thêm.

TCP theo dõi ACK, loss, RTT và có thể cả ECN để điều chỉnh congestion window (`cwnd`). UDP không có ACK, `cwnd` hay thuật toán congestion control tích hợp. Một ứng dụng UDP gửi ở tốc độ cố định có thể tiếp tục đưa dữ liệu vào mạng ngay cả khi packet loss và độ trễ đang tăng.

Điều này đặc biệt quan trọng với ứng dụng chạy trên Internet. Ứng dụng UDP cần thiết kế cơ chế kiểm soát tốc độ phù hợp để tránh chiếm quá nhiều dung lượng và gây ảnh hưởng đến các luồng khác.

## 6. Phân biệt flow control và congestion control

Hai khái niệm thường được nhắc cùng nhau nhưng giải quyết hai vấn đề khác nhau:

| Tiêu chí | Flow control | Congestion control |
|---|---|---|
| Bảo vệ ai? | Bên nhận | Mạng và các luồng cùng chia sẻ mạng |
| Câu hỏi chính | Receiver còn tiếp nhận được bao nhiêu dữ liệu? | Đường truyền còn chịu được tốc độ gửi bao nhiêu? |
| Tín hiệu thường dùng | Buffer còn trống, credit hoặc receive window | Loss, RTT, ECN, throughput và phản hồi mạng |
| Phạm vi | Sender đến receiver | Sender thích nghi với đường truyền |
| Ví dụ trong TCP | `rwnd` | `cwnd` |
| UDP tích hợp? | Không | Không |

Một receiver có thể còn rất nhiều bộ nhớ nhưng đường truyền đang tắc nghẽn. Ngược lại, mạng có thể còn dung lượng nhưng ứng dụng nhận đã quá tải. Ứng dụng UDP cần nhận biết hai tình huống này riêng biệt nếu muốn điều khiển tốt.

~~~mermaid
flowchart TD
    A[Ứng dụng UDP tạo datagram] --> B{Receiver còn khả năng xử lý?}
    B -->|Không| C[Flow control ở tầng ứng dụng: giảm hoặc tạm dừng gửi]
    B -->|Có| D{Mạng có dấu hiệu tắc nghẽn?}
    D -->|Có| E[Congestion control: giảm tốc độ/pacing]
    D -->|Không| F[Tiếp tục gửi trong giới hạn]
    C --> G[Theo dõi credit hoặc buffer]
    E --> H[Theo dõi loss, RTT, ECN]
    G --> A
    H --> A
    F --> A
~~~

## 7. Bổ sung flow control ở tầng ứng dụng

Nếu ứng dụng cần bảo vệ receiver, nó có thể định nghĩa một giao thức phản hồi riêng. Một số mẫu thiết kế thường dùng:

### Credit-based flow control

Receiver cấp cho sender một lượng credit, biểu thị số byte hoặc số datagram mà sender được phép gửi trước khi cần nhận credit mới.

Ví dụ:

1. Receiver thông báo `credit = 32`, nghĩa là sender có thể gửi tối đa 32 datagram trong đợt hiện tại.
2. Sender gửi tối đa số datagram được cấp.
3. Receiver đọc và xử lý dữ liệu, sau đó cấp thêm credit.
4. Nếu receiver bận, nó cấp ít credit hơn hoặc tạm thời không cấp thêm.

Credit cần có quy tắc về đơn vị, thời hạn và cách xử lý thông điệp lặp. Nếu credit bị mất, sender có thể dừng vô hạn; giao thức cần timeout, query hoặc cơ chế cấp lại phù hợp.

### Window-based flow control

Receiver quảng bá một cửa sổ ứng dụng, ví dụ `app_window = 64 KB`. Sender chỉ gửi thêm dữ liệu trong giới hạn cửa sổ chưa được xác nhận. Receiver cập nhật cửa sổ khi ứng dụng giải phóng buffer.

Cách này tương tự ý tưởng receive window của TCP nhưng được thực hiện trong payload hoặc control message của ứng dụng UDP.

### Pause/resume

Receiver có thể gửi thông điệp `PAUSE` khi hàng đợi gần đầy và `RESUME` khi đã có chỗ. Cách này đơn giản nhưng cần xử lý tình huống thông điệp điều khiển bị mất, đến trễ hoặc đảo thứ tự. Nên có timeout và trạng thái giới hạn để sender không giữ pause mãi mãi.

### Giới hạn hàng đợi

Ứng dụng nhận nên đặt giới hạn rõ ràng cho hàng đợi nội bộ. Khi vượt giới hạn, ứng dụng cần quyết định datagram nào được giữ, loại bỏ hoặc ưu tiên. Một hàng đợi không giới hạn có thể biến overload thành tiêu thụ bộ nhớ không kiểm soát và độ trễ ngày càng lớn.

## 8. Bổ sung congestion control ở tầng ứng dụng

Ứng dụng UDP cần thích nghi với dung lượng mạng. Một thiết kế thường kết hợp nhiều tín hiệu:

- **Packet loss:** sequence number ứng dụng hoặc phản hồi cho thấy datagram bị mất.
- **RTT:** thời gian từ khi gửi probe/datagram đến khi nhận phản hồi tương ứng.
- **ECN:** nếu được hỗ trợ xuyên suốt, dấu hiệu congestion có thể được phản ánh qua cơ chế của giao thức.
- **Throughput/goodput:** lượng dữ liệu hữu ích thực sự đến được peer.
- **Queueing delay:** độ trễ tăng khi tải tăng có thể báo hiệu hàng đợi đang tích tụ.

Một bộ điều khiển đơn giản có thể giảm tốc độ khi loss hoặc RTT tăng kéo dài và tăng dần khi mạng ổn định. AIMD là một ví dụ khái niệm: tăng tốc độ từng bước nhỏ khi điều kiện tốt và giảm theo tỷ lệ khi có tín hiệu tắc nghẽn. Thuật toán thực tế cần được thiết kế và kiểm chứng theo loại ứng dụng; không nên áp dụng một ngưỡng tùy ý cho mọi mạng.

### Pacing

Thay vì gửi một burst lớn ngay lập tức, sender có thể trải đều datagram theo thời gian (*pacing*). Pacing làm giảm burstiness và giúp hàng đợi mạng ít bị dồn tải đột ngột.

Ví dụ, nếu ứng dụng cần gửi 100 datagram trong một giây, nó có thể phân bố đều khoảng một datagram mỗi 10 ms thay vì gửi cả 100 datagram cùng lúc. Tốc độ mục tiêu vẫn phải thích nghi với phản hồi mạng và khả năng nhận.

### Rate limiting

Ứng dụng có thể đặt tốc độ tối đa theo byte/giây hoặc datagram/giây. Token bucket là một cách phổ biến để cho phép burst ngắn nhưng giới hạn tốc độ trung bình:

- Token được tạo theo tốc độ cấu hình.
- Mỗi datagram tiêu thụ số token tương ứng với kích thước hoặc chi phí gửi.
- Nếu không đủ token, ứng dụng chờ, giảm tốc hoặc loại bỏ dữ liệu theo chính sách.
- Dung lượng bucket giới hạn burst tối đa.

Rate limit cố định giúp bảo vệ tài nguyên, nhưng không tự thích nghi với thay đổi dung lượng mạng. Với lưu lượng Internet, cần kết hợp feedback và chính sách congestion control thích ứng.

## 9. Sequence number và ACK ở tầng ứng dụng

UDP không có sequence number hay ACK trong header. Nếu ứng dụng cần phát hiện mất datagram hoặc sắp xếp lại dữ liệu, nó có thể đặt sequence number riêng trong payload.

Ví dụ frame ứng dụng:

~~~text
+----------------+----------------+----------------------+
| Message ID     | Sequence No.   | Application payload  |
| 32 bit         | 32 bit         | Variable length      |
+----------------+----------------+----------------------+
~~~

Receiver có thể dùng sequence number để:

- Phát hiện khoảng trống trong chuỗi datagram.
- Nhận biết datagram đến sai thứ tự.
- Loại bỏ thông điệp trùng lặp nếu giao thức cần.
- Ước lượng loss rate trong một khoảng thời gian.

Nếu cần xác nhận, receiver có thể gửi ACK ứng dụng chứa sequence number hoặc range đã nhận. Sender có thể dùng timeout để quyết định gửi lại, nhưng cần cân nhắc liệu dữ liệu còn hữu ích khi đến muộn hay không.

ACK ứng dụng không biến UDP thành TCP. Nó chỉ cung cấp cơ chế riêng cho một giao thức ứng dụng; ứng dụng vẫn phải tự xử lý buffer, timeout, retransmission, deduplication, congestion control và bảo mật.

## 10. Có nên truyền lại mọi datagram bị mất?

Không. Việc retransmission phụ thuộc ý nghĩa và thời hạn của dữ liệu.

| Loại dữ liệu | Cách xử lý mất datagram có thể phù hợp |
|---|---|
| Lệnh điều khiển quan trọng | ACK, retry có giới hạn, request ID và chống thực hiện trùng |
| Bản cập nhật trạng thái mới nhất | Có thể bỏ bản cũ và chỉ gửi trạng thái mới hơn |
| Âm thanh thời gian thực | Thường ưu tiên dữ liệu mới; dùng concealment hoặc FEC thay vì retransmit quá muộn |
| Video thời gian thực | Có thể dùng feedback, bitrate adaptation, keyframe request hoặc FEC tùy độ trễ cho phép |
| Telemetry định kỳ | Có thể chấp nhận mất một mẫu, hoặc gửi lại/batch nếu dữ liệu có giá trị lưu trữ |
| Truyền tệp | Cần sequence, ACK, retransmission, kiểm tra toàn vẹn và điều khiển tốc độ ở tầng ứng dụng |

Với dữ liệu thời gian thực, retransmission có thể đến sau deadline và không còn giá trị. Với dữ liệu giao dịch, mất một thông điệp có thể không chấp nhận được và cần xác nhận rõ ràng. Chính sách phải dựa vào yêu cầu nghiệp vụ thay vì mặc định gửi lại tất cả.

## 11. Ví dụ: UDP gửi trạng thái định kỳ

Một thiết bị cảm biến gửi nhiệt độ mỗi 100 ms đến bộ thu. UDP phù hợp nếu mỗi mẫu độc lập và ứng dụng chấp nhận mất một vài mẫu. Nếu bộ thu quá tải, nó không thể gửi TCP-style receive window để yêu cầu thiết bị giảm tốc.

Ứng dụng có thể bổ sung sequence number và thống kê loss:

~~~text
Datagram:
  sensor_id = S17
  sequence = 1205
  sample_time = 2026-12-11T10:00:00Z
  temperature = 27.4
~~~

Nếu receiver thấy sequence 1205 rồi 1208, nó có thể ghi nhận đã thiếu hai mẫu giữa chúng. Nếu dữ liệu cũ không còn hữu ích, receiver không cần yêu cầu retransmission. Sender có thể tiếp tục gửi mẫu mới theo nhịp định sẵn hoặc điều chỉnh tốc độ nếu nhận feedback rằng receiver đang quá tải.

Đối với dữ liệu cần lưu trữ đầy đủ, ứng dụng có thể dùng batch, ACK và retry có giới hạn. Khi đó cần có ID để tránh ghi trùng mẫu nếu ACK bị mất và sender gửi lại.

## 12. Ví dụ Python: UDP không có ACK tự động

Đoạn sender đơn giản:

~~~python
import socket

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.sendto(b"temperature=27.4", ("192.0.2.20", 9000))
sock.close()
~~~

Lời gọi `sendto()` không chờ phản hồi từ receiver. Nếu không có lỗi cục bộ, điều đó không chứng minh datagram đã đến đích. UDP không tạo ACK tự động và không tự gửi lại datagram nếu packet bị mất.

Receiver có thể nhận một datagram bằng:

~~~python
import socket

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind(("0.0.0.0", 9000))

while True:
    data, peer = sock.recvfrom(2048)
    print(f"received {len(data)} bytes from {peer}: {data!r}")
~~~

Nếu receiver không gọi `recvfrom()` đủ nhanh, receive buffer có thể đầy và datagram mới có thể bị loại bỏ. Ví dụ này không có flow control hay congestion control ở tầng ứng dụng; nó chỉ minh họa cách gửi và nhận UDP cơ bản.

## 13. QUIC: dùng UDP nhưng có điều khiển luồng và tắc nghẽn ở tầng trên

Một nhầm lẫn thường gặp là mọi giao thức chạy trên UDP đều không có flow control hoặc congestion control. Phát biểu chính xác là **UDP tự thân không cung cấp các cơ chế đó**. Giao thức tầng trên có thể tự triển khai chúng.

QUIC là ví dụ tiêu biểu:

- QUIC chạy trên UDP datagram.
- QUIC triển khai congestion control để điều chỉnh lượng dữ liệu đưa vào mạng.
- QUIC có flow control ở tầng giao thức, bao gồm giới hạn dữ liệu cho từng stream và toàn bộ connection.
- QUIC cung cấp stream tin cậy, thứ tự byte trong từng stream và retransmission ở tầng QUIC.
- UDP bên dưới vẫn chỉ vận chuyển datagram; các bảo đảm này thuộc QUIC.

Vì vậy, khi thấy lưu lượng UDP trong packet capture, không thể suy ra ứng dụng không có flow control hoặc congestion control. Cần xác định giao thức phía trên UDP đang sử dụng.

## 14. Chẩn đoán overload và mất datagram

Khi một ứng dụng UDP báo mất dữ liệu, cần xác định datagram bị mất ở đâu. Có thể là:

- Sender không tạo datagram đúng tốc độ hoặc gửi lỗi cục bộ.
- Kernel sender không chấp nhận thêm dữ liệu vào socket buffer.
- Packet bị loại tại NIC, switch, router hoặc hàng đợi mạng.
- Kernel receiver loại bỏ datagram vì receive buffer đầy.
- Ứng dụng receiver đọc chậm hoặc bỏ dữ liệu ở hàng đợi nội bộ.
- Packet đến nhưng ứng dụng không nhận diện được do sai cổng, sai định dạng hoặc lỗi xử lý.

### Linux

~~~bash
# Xem socket UDP và bộ nhớ socket
ss -u -a -m

# Thống kê UDP của kernel
netstat -su

# Một số bộ đếm UDP qua nstat nếu hệ thống hỗ trợ
nstat -az UdpInErrors UdpRcvbufErrors UdpNoPorts

# Thu UDP packet trên giao diện
sudo tcpdump -ni eth0 -s 0 -w udp-overload.pcap 'udp'
~~~

`UdpRcvbufErrors` có thể giúp phát hiện datagram bị loại do receive buffer không đủ trên Linux. Bộ đếm cụ thể và cách trình bày phụ thuộc kernel. Cần ghi lại giá trị trước/sau phép thử để biết bộ đếm có tăng hay không.

### Windows

~~~powershell
# Xem các endpoint UDP đang mở
Get-NetUDPEndpoint

# Xem thống kê giao thức UDP
netstat -s -p udp

# Xem các bộ đếm hiệu năng UDP nếu hệ thống cung cấp
Get-Counter '\UDPv4\Datagrams Received Errors'
~~~

Tên counter và khả năng truy vấn có thể khác theo phiên bản Windows và ngôn ngữ hệ thống. Dùng Performance Monitor hoặc bộ đếm tương ứng nếu tên trên không có sẵn.

### Wireshark

Một số display filter hữu ích:

~~~text
# Tất cả UDP
udp

# UDP datagram có payload
udp.length > 8

# ICMP báo cổng UDP không có listener (IPv4)
icmp.type == 3 && icmp.code == 3

# ICMPv6 báo cổng không có listener
icmpv6.type == 1 && icmpv6.code == 4
~~~

Wireshark chỉ thấy packet tại vị trí capture. Nếu packet được gửi từ máy A nhưng không thấy ở capture máy B, cần capture tại nhiều điểm để khoanh vùng. UDP không có cơ chế retransmission mặc định nên không thể chỉ dùng một filter `tcp.analysis.retransmission` để tìm mất datagram UDP. Nếu ứng dụng có sequence number, phân tích khoảng trống sequence sẽ hữu ích hơn.

## 15. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| UDP không có flow control nên receiver luôn nhận được mọi datagram | Receive buffer hoặc hàng đợi ứng dụng có thể đầy; datagram đến có thể bị loại bỏ. |
| `sendto()` thành công nghĩa là peer đã nhận | Nó chỉ cho biết dữ liệu được chấp nhận ở phía cục bộ theo API. |
| UDP socket buffer là receive window | Buffer là tài nguyên cục bộ; UDP không quảng bá dung lượng còn trống cho sender. |
| Flow control và congestion control là một | Flow control bảo vệ receiver; congestion control bảo vệ mạng. |
| UDP không thể có ACK hoặc retry | UDP không tích hợp chúng; ứng dụng có thể tự xây dựng giao thức phản hồi và retry. |
| Mọi ứng dụng UDP đều phải retransmit khi mất packet | Dữ liệu thời gian thực có thể hết hạn trước khi retransmission đến; chính sách phụ thuộc ứng dụng. |
| UDP không có congestion control nghĩa có thể gửi vô hạn | Gửi quá mức gây mất packet, tăng độ trễ và ảnh hưởng các luồng khác; ứng dụng Internet cần kiểm soát tải. |
| Giao thức chạy trên UDP cũng không có flow control | Giao thức phía trên như QUIC có thể triển khai flow control và congestion control riêng. |
| Tăng receive buffer luôn giải quyết overload | Nếu tốc độ đến dài hạn cao hơn tốc độ xử lý, buffer lớn chỉ trì hoãn lúc đầy và có thể tăng độ trễ. |

## 16. Tự kiểm tra

1. **Sender gửi UDP nhanh hơn receiver xử lý.** Receive buffer có thể đầy và kernel loại bỏ datagram; UDP không tự gửi window update để yêu cầu sender giảm tốc.
2. **`sendto()` trả về thành công.** Chỉ có thể kết luận datagram được chấp nhận ở phía cục bộ theo API, chưa thể kết luận peer đã nhận.
3. **Mạng còn dung lượng nhưng ứng dụng receiver quá tải.** Đây là vấn đề flow control hoặc năng lực xử lý của receiver.
4. **Receiver còn buffer nhưng router có hàng đợi dài và packet loss.** Đây là dấu hiệu congestion; cần congestion control thích ứng với mạng.
5. **Ứng dụng thêm sequence number vào payload UDP.** Receiver có thể phát hiện khoảng trống và datagram đến sai thứ tự.
6. **Ứng dụng thời gian thực không retransmit frame cũ.** Đây có thể là lựa chọn đúng nếu frame đến sau deadline không còn giá trị.
7. **QUIC xuất hiện trong capture UDP.** Các cơ chế flow control và congestion control có thể do QUIC thực hiện ở tầng trên, không phải do UDP.
8. **`UdpRcvbufErrors` tăng trên Linux.** Đây là dấu hiệu cần kiểm tra receive buffer và tốc độ đọc của ứng dụng, đồng thời đối chiếu capture để xác định phạm vi mất dữ liệu.

UDP không tự điều khiển luồng hoặc tắc nghẽn. Flow control phải giúp sender tôn trọng khả năng tiếp nhận của receiver; congestion control phải giúp sender thích nghi với khả năng của mạng. Khi ứng dụng dùng UDP, hãy xác định dữ liệu nào được phép mất, dữ liệu nào cần ACK/retry, đặt giới hạn buffer và tốc độ gửi, rồi đo loss, RTT, queueing delay cùng bộ đếm socket. Những cơ chế ở tầng ứng dụng hoặc giao thức phía trên UDP mới quyết định cách phục hồi phù hợp với mục tiêu của hệ thống.
