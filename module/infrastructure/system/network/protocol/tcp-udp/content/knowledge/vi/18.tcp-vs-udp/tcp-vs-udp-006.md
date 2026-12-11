# Âm thanh, video thời gian thực và trò chơi trực tuyến

Âm thanh, video thời gian thực và trò chơi trực tuyến đều truyền dữ liệu liên tục, nhưng chúng không có cùng yêu cầu về độ trễ, jitter, mất gói và tính đầy đủ. Một gói thoại đến muộn sau khi người nghe đã phát qua khoảng thời gian tương ứng thường ít giá trị hơn một gói thoại bị mất nhưng được thay bằng âm thanh ước lượng. Ngược lại, một đoạn video theo yêu cầu hoặc một bản cập nhật tài khoản trong trò chơi thường cần dữ liệu chính xác và có thể chờ truyền lại.

Vì vậy, lựa chọn TCP hay UDP phải dựa trên **deadline và cách ứng dụng xử lý dữ liệu thiếu**. UDP thường phù hợp với luồng tương tác nhạy thời gian vì ứng dụng có thể quyết định bỏ dữ liệu cũ, dùng jitter buffer, FEC hoặc truyền lại có chọn lọc. TCP phù hợp khi dữ liệu phải đến đầy đủ và đúng thứ tự, như tải video theo yêu cầu, đăng nhập hoặc giao dịch trò chơi. Các giao thức hiện đại như QUIC chạy trên UDP nhưng cung cấp luồng tin cậy ở tầng giao thức, nên “dùng UDP” không đồng nghĩa ứng dụng phải tự xây dựng mọi cơ chế tin cậy.

Sau bài học, bạn có thể:

- So sánh TCP và UDP theo latency, jitter, packet loss, thứ tự và deadline của dữ liệu.
- Chọn giao thức vận chuyển phù hợp cho thoại tương tác, hội nghị video, video theo yêu cầu và game online.
- Giải thích vai trò của RTP/RTCP, SRTP, WebRTC, ICE, STUN và TURN ở mức kiến trúc.
- Mô tả jitter buffer, packet loss concealment, FEC, retransmission có deadline và bitrate adaptation.
- Phân biệt UDP thuần với QUIC/HTTP/3 chạy trên UDP.
- Giải thích vì sao game thường dùng UDP cho state update nhưng vẫn cần độ tin cậy cho một số sự kiện.
- Thiết kế thông điệp UDP có sequence number, timestamp và chính sách xử lý dữ liệu cũ.
- Chẩn đoán chất lượng thoại, video và game bằng Wireshark, thống kê RTP, ping, traceroute và công cụ đo tải.

## 1. Đặc tính mạng mà ứng dụng thời gian thực quan tâm

Ứng dụng đa phương tiện và game không chỉ quan tâm thông lượng. Chúng cần dữ liệu đến đủ nhanh và đủ đều để ứng dụng sử dụng đúng thời điểm.

| Chỉ số | Ý nghĩa | Tác động đến trải nghiệm |
|---|---|---|
| Latency | Thời gian dữ liệu đi từ nguồn đến đích; với tương tác thường quan tâm cả round-trip time | Latency cao làm hội thoại có khoảng trễ, điều khiển game chậm và thao tác tương tác kém tự nhiên |
| Jitter | Mức biến thiên thời gian đến giữa các packet | Packet đến không đều khiến âm thanh/video phải chờ trong buffer hoặc bị giật |
| Packet loss | Packet không đến đích hoặc bị loại trước khi ứng dụng dùng được | Âm thanh có thể bị khuyết, video có thể lỗi frame, game có thể thiếu cập nhật trạng thái |
| Reordering | Packet đến khác thứ tự gửi | Ứng dụng cần sắp xếp trong giới hạn thời gian hoặc bỏ packet đã quá cũ |
| Throughput | Lượng dữ liệu truyền thành công trong một đơn vị thời gian | Ảnh hưởng độ phân giải, bitrate video và lượng state update có thể gửi |
| Deadline | Thời điểm cuối mà dữ liệu còn hữu ích | Dữ liệu đến sau deadline có thể bị bỏ dù TCP/ứng dụng đã truyền đủ |

Ví dụ, một packet thoại chứa 20 ms âm thanh. Nếu packet đến sau khi thời gian phát 20 ms đó đã qua, phát lại packet muộn có thể làm tăng trễ và phá nhịp âm thanh. Trong khi đó, một chunk video theo yêu cầu có thể được tải trước, lưu buffer và phát sau; truyền lại một chunk bị mất thường có giá trị hơn việc bỏ chunk.

### Latency khác jitter

Latency là độ trễ tổng thể; jitter là độ dao động của độ trễ giữa các packet. Một đường truyền có latency 80 ms ổn định có thể dễ xử lý hơn một đường truyền trung bình 40 ms nhưng có những đợt tăng lên 250 ms. Jitter buffer có thể hấp thụ một phần biến động nhưng phải đánh đổi bằng độ trễ phát thêm.

### Deadline quyết định dữ liệu còn hữu ích hay không

Hãy tự hỏi: nếu packet đến trễ 200 ms, ứng dụng còn dùng được không?

- Với thoại tương tác, thường nên phát âm thanh đúng nhịp và che lấp phần thiếu hơn là chờ vô hạn để lấy lại packet cũ.
- Với game hành động, vị trí người chơi từ 300 ms trước thường đã lỗi thời; snapshot mới có giá trị hơn retransmission snapshot cũ.
- Với video theo yêu cầu, player có thể buffer trước và chờ chunk bị mất được truyền lại.
- Với giao dịch mua vật phẩm hoặc kết quả trận đấu, dữ liệu phải chính xác; ứng dụng cần xác nhận và cơ chế tin cậy phù hợp.

## 2. TCP và UDP cung cấp những gì?

TCP cung cấp luồng byte có kết nối, thứ tự và truyền lại dữ liệu bị mất. Nó dùng ACK, retransmission, flow control và congestion control. Ứng dụng đọc một byte stream; nó phải tự định nghĩa framing nếu cần thông điệp riêng biệt.

UDP gửi datagram độc lập. Mỗi lần gửi tạo một datagram có ranh giới riêng, nhưng UDP không đảm bảo datagram đến nơi, đến đúng thứ tự hoặc chỉ đến một lần. UDP cũng không tự điều chỉnh tốc độ theo khả năng nhận của peer hay tình trạng congestion của mạng.

| Đặc điểm | TCP | UDP |
|---|---|---|
| Mô hình | Kết nối, byte stream | Datagram không kết nối |
| Ranh giới thông điệp | Không giữ ranh giới `send()` | Giữ ranh giới từng datagram |
| Thứ tự | Giao byte cho ứng dụng theo thứ tự | Không bảo đảm thứ tự giữa datagram |
| Mất gói | Retransmit để khôi phục byte stream | Không tự retransmit |
| ACK | TCP ACK xác nhận dữ liệu | Không có ACK ở UDP cơ bản |
| Flow control | Receive window | Ứng dụng tự thiết kế nếu cần |
| Congestion control | TCP có congestion control | Ứng dụng/giao thức phía trên phải kiểm soát tốc độ phù hợp |
| Độ trễ khi mất packet | Có thể chờ retransmission và dữ liệu trước đó để giữ thứ tự | Ứng dụng có thể tiếp tục với datagram mới, bỏ dữ liệu cũ hoặc tự phục hồi |
| Phù hợp điển hình | Tải file, API, nội dung cần đầy đủ, VOD qua HTTP | Thoại/video tương tác, game state, telemetry thời gian thực |

UDP có header nhỏ và ít cơ chế giao thức hơn TCP, nhưng không có nghĩa mọi ứng dụng UDP luôn nhanh hơn TCP. Latency còn phụ thuộc RTT, congestion, xử lý ứng dụng, buffering, mã hóa, đường đi và cách ứng dụng xử lý mất gói. Một ứng dụng UDP thiết kế kém có thể chậm hơn TCP.

## 3. Vì sao TCP có thể gây head-of-line blocking?

TCP phải cung cấp byte stream đúng thứ tự. Nếu một segment chứa byte ở giữa luồng bị mất, TCP có thể nhận các byte phía sau nhưng chưa giao chúng cho ứng dụng vượt qua khoảng trống. Sender retransmit phần thiếu; receiver đợi byte còn thiếu để khôi phục luồng liên tục.

Đây là **head-of-line blocking (HOL)** ở cấp byte stream. Với ứng dụng thời gian thực, dữ liệu mới có thể bị giữ lại chỉ vì một phần dữ liệu cũ chưa đến, dù dữ liệu mới đã có mặt ở receiver.

```text
Sender gửi:      [A][B][C][D]
Mạng nhận:       [A]    [C][D]
                       B bị mất

TCP receiver:    Giao A, giữ C và D trong buffer
                 Chờ B được truyền lại
                 Sau khi có B mới giao B, C, D theo thứ tự
```

Nếu A/B/C/D là các phần dữ liệu liên tiếp của một byte stream, TCP phải giữ thứ tự. Ứng dụng không thể yêu cầu “bỏ B và giao C, D trước” trên cùng một stream TCP.

Điều này không có nghĩa TCP không thể dùng cho video. Video theo yêu cầu thường có buffer phát và có thể chấp nhận chờ chunk bị mất. HTTP/2 trên TCP có thể có HOL ở tầng TCP giữa các stream vì tất cả cùng nằm trên một kết nối TCP. HTTP/3 dùng QUIC để tách luồng tin cậy, giảm tình trạng một stream bị mất packet làm chặn dữ liệu của stream khác ở tầng transport.

## 4. Thoại thời gian thực: ưu tiên nhịp phát hơn việc lấy lại mọi packet

Trong cuộc gọi thoại tương tác, mục tiêu là giữ hội thoại tự nhiên với độ trễ thấp. Âm thanh thường được chia thành các frame codec nhỏ, ví dụ mỗi frame đại diện cho 10 hoặc 20 ms âm thanh. Nhiều frame được đóng gói thành RTP packet rồi truyền qua UDP trong các triển khai thời gian thực phổ biến.

UDP phù hợp vì ứng dụng có thể quyết định cách xử lý packet bị mất hoặc đến muộn:

- Nếu packet đến đúng deadline, giải mã và phát âm thanh.
- Nếu packet đến hơi lệch nhịp, jitter buffer có thể giữ ngắn hạn để sắp xếp.
- Nếu packet đến quá muộn, bỏ packet thay vì làm tăng trễ phát.
- Nếu thiếu một frame, codec hoặc receiver có thể dùng packet loss concealment (PLC) để ước lượng âm thanh thay thế.
- Nếu cấu hình phù hợp, sender có thể gửi redundancy hoặc FEC để receiver phục hồi một phần dữ liệu mất mà không cần chờ retransmission.

### 4.1. Jitter buffer

Jitter buffer lưu tạm packet đến không đều, sắp xếp theo sequence number/timestamp và phát theo nhịp media. Buffer lớn hơn hấp thụ được jitter lớn hơn, nhưng làm tăng latency. Buffer quá nhỏ giảm trễ nhưng dễ bị underrun khi packet đến muộn.

Một jitter buffer thích ứng có thể tăng hoặc giảm độ sâu dựa trên biến động mạng. Nó phải cân bằng giữa hai mục tiêu: giảm packet late/loss ở thời điểm phát và giữ độ trễ tương tác ở mức chấp nhận được.

```text
Packet đến không đều:
P1 ---- P2 -------- P3 -- P4
        |             |
        v             v
   +-----------------------+
   | Jitter buffer         |
   | sắp xếp / chờ deadline|
   +-----------------------+
              |
              v
        Decoder -> Speaker
        phát theo nhịp đều
```

### 4.2. Packet Loss Concealment (PLC)

PLC là kỹ thuật receiver hoặc codec dùng để che lấp khoảng âm thanh bị thiếu. Tùy codec, nó có thể lặp lại hoặc nội suy mẫu trước đó, tạo tín hiệu dự đoán hoặc dùng phương pháp che lấp phức tạp hơn. PLC giúp cuộc gọi ít bị gián đoạn khi mất một lượng nhỏ packet, nhưng không thể tái tạo hoàn hảo nội dung đã mất.

### 4.3. FEC và redundancy

Forward Error Correction (FEC) gửi thêm thông tin dư để receiver có thể khôi phục một số dữ liệu khi packet mất. Một cách khác là gửi lại một phần âm thanh trước đó trong packet tiếp theo (redundancy). Những kỹ thuật này tăng bitrate và có thể thêm độ trễ xử lý, nhưng tránh phải chờ một vòng RTT để retransmit.

FEC phù hợp khi mất gói ở mức có thể dự đoán và ứng dụng có ngân sách bitrate. Nếu mất quá nhiều packet hoặc burst loss dài, FEC có thể không đủ để phục hồi.

## 5. RTP, RTCP và SRTP trong truyền media

UDP chỉ cung cấp datagram. Để mang media có timestamp và sequence number, hệ thống thường dùng RTP (*Real-time Transport Protocol*) trên UDP.

RTP header cơ bản gồm các trường quan trọng:

- **Sequence Number:** tăng theo packet RTP, giúp phát hiện mất packet và sắp xếp packet đến sai thứ tự.
- **Timestamp:** chỉ thời điểm lấy mẫu media theo clock rate của payload format, giúp phát đúng nhịp.
- **Payload Type:** xác định định dạng payload/codec theo cấu hình phiên.
- **SSRC:** định danh nguồn đồng bộ RTP trong một session.

RTP không tự bảo đảm giao nhận, không tự retransmit và không tự cung cấp congestion control. Nó cung cấp metadata để ứng dụng media xử lý thứ tự, đồng bộ và mất gói.

**RTCP (RTP Control Protocol)** bổ sung báo cáo chất lượng và thông tin điều khiển. Receiver report có thể chứa tỷ lệ mất gói, highest sequence number, interarrival jitter và thông tin liên quan đến thời gian. Sender có thể dùng số liệu này để điều chỉnh bitrate, FEC hoặc packetization.

**SRTP (Secure RTP)** bảo vệ media RTP bằng cơ chế mật mã, cung cấp tính bí mật, xác thực và bảo vệ chống replay theo cấu hình. Trong WebRTC, media thường được bảo vệ bằng SRTP; khóa được thiết lập qua quy trình bảo mật của phiên, thường có DTLS-SRTP.

RTP sequence number khác với TCP sequence number: RTP sequence number đếm packet RTP và có độ dài 16 bit; TCP sequence number đánh số byte trong luồng và có độ dài 32 bit.

## 6. WebRTC: media tương tác thường dùng UDP

WebRTC hỗ trợ thoại, video và dữ liệu tương tác giữa trình duyệt hoặc ứng dụng. Một phiên WebRTC thường sử dụng các thành phần:

- **ICE (Interactive Connectivity Establishment):** tìm đường kết nối khả dụng giữa các peer.
- **STUN:** giúp endpoint khám phá địa chỉ/port có thể quan sát từ bên ngoài NAT trong các tình huống phù hợp.
- **TURN:** relay lưu lượng khi không thể thiết lập đường trực tiếp hoặc theo chính sách mạng.
- **DTLS:** thiết lập khóa bảo mật cho media/data channel theo kiến trúc WebRTC.
- **SRTP:** bảo vệ media RTP.
- **SCTP over DTLS:** thường dùng cho WebRTC DataChannel, có thể cung cấp độ tin cậy và thứ tự tùy cấu hình channel.

ICE có thể chọn đường UDP trực tiếp nếu khả dụng. Khi mạng chặn UDP hoặc NAT/firewall không cho phép đường phù hợp, TURN có thể relay qua UDP hoặc TCP/TLS tùy cấu hình và khả năng triển khai. Dùng relay TCP/TLS có thể tăng khả năng kết nối qua mạng hạn chế nhưng có thể làm thay đổi latency và hành vi khi mất packet.

Không nên hiểu “WebRTC luôn dùng UDP trực tiếp”. WebRTC có cơ chế tìm đường, relay và fallback để hoạt động trong nhiều môi trường. Cũng không nên nhầm WebRTC DataChannel với RTP media: DataChannel dùng SCTP over DTLS và có các chế độ reliable/ordered hoặc partial-reliability tùy cấu hình.

## 7. Video thời gian thực và video theo yêu cầu

Video có nhiều kiểu sử dụng với yêu cầu khác nhau. Cùng là video, nhưng một cuộc gọi video hai chiều và một bộ phim xem theo yêu cầu có thể chọn transport khác nhau.

### 7.1. Video tương tác hoặc livestream độ trễ thấp

Video tương tác cần độ trễ thấp để người xem phản hồi với người nói hoặc hành động. Hệ thống có thể dùng RTP/UDP, WebRTC hoặc một giao thức media thời gian thực khác.

Khi packet mất:

- Receiver có thể bỏ packet quá muộn.
- Decoder có thể che lấp lỗi trong frame bị ảnh hưởng.
- FEC hoặc retransmission có deadline có thể phục hồi dữ liệu còn kịp dùng.
- Sender có thể giảm bitrate, độ phân giải hoặc frame rate khi mạng suy giảm.
- Keyframe có thể giúp decoder đồng bộ lại, nhưng yêu cầu bitrate lớn hơn và cần điều phối để tránh tạo burst.

Video codec thường có quan hệ phụ thuộc giữa các frame. Mất dữ liệu của một frame tham chiếu có thể ảnh hưởng đến các frame sau cho đến khi có điểm phục hồi phù hợp. Vì vậy, ứng dụng có thể ưu tiên bảo vệ một số packet hoặc yêu cầu keyframe khi phát hiện decoder mất đồng bộ.

### 7.2. Video theo yêu cầu (VOD)

VOD thường chia nội dung thành các segment/chunk và dùng HTTP adaptive streaming như HLS hoặc MPEG-DASH. Player tải trước một lượng nội dung vào buffer; nếu một chunk bị mất, TCP hoặc QUIC có thể retransmit để hoàn thành dữ liệu trước khi phát.

Ưu điểm của transport tin cậy:

- Player nhận byte đầy đủ và đúng thứ tự trên từng stream.
- Ứng dụng không cần tự xử lý từng packet media bị mất ở tầng IP.
- CDN, cache, HTTP và cơ chế adaptive bitrate có thể tận dụng hạ tầng web phổ biến.

Đổi lại, nếu đường truyền chậm hoặc mất packet, chunk có thể đến trễ và buffer phát cạn. Player thường chọn bitrate thấp hơn, tăng buffer hoặc chuyển sang chất lượng khác để tránh rebuffering.

VOD có thể chạy trên HTTP/2 qua TCP hoặc HTTP/3 qua QUIC. QUIC chạy trên UDP nhưng cung cấp stream tin cậy và có thứ tự. Do đó, phân biệt thực tế không chỉ là “TCP hay UDP”; cần biết giao thức tầng trên và semantics mà ứng dụng nhận được.

### 7.3. Bảng chọn transport cho video

| Kiểu video | Yêu cầu nổi bật | Lựa chọn thường gặp | Lý do |
|---|---|---|---|
| Video call hai chiều | Latency thấp, jitter có thể xử lý, packet cũ ít giá trị | WebRTC/RTP trên UDP | Có thể bỏ packet muộn, dùng jitter buffer/FEC và điều chỉnh bitrate |
| Livestream tương tác | Latency thấp đến vừa, phân phối nhiều người xem | WebRTC hoặc giao thức live streaming phù hợp; có thể dùng HTTP-based low-latency | Lựa chọn tùy quy mô, latency mục tiêu và hạ tầng phân phối |
| VOD/phim theo yêu cầu | Đầy đủ nội dung, buffer được, throughput ổn định | HLS/DASH qua HTTP/2 TCP hoặc HTTP/3 QUIC | Chunk có thể tải lại và player thích ứng bitrate |
| Video giám sát gần thời gian thực | Cân bằng latency, độ tin cậy và lưu trữ | RTP/UDP, WebRTC hoặc transport tin cậy tùy yêu cầu | Live view ưu tiên latency; archive ưu tiên đầy đủ |

Không có quy tắc cứng rằng mọi livestream dùng UDP hoặc mọi video dùng TCP. Hãy xác định latency mục tiêu, số người xem, khả năng buffer, khả năng chịu mất và hạ tầng CDN/relay trước khi chọn.

## 8. QUIC và HTTP/3: giao thức tin cậy chạy trên UDP

QUIC được triển khai trên UDP nhưng cung cấp nhiều chức năng mà ứng dụng thường cần ở transport: handshake bảo mật tích hợp TLS 1.3, stream tin cậy, kiểm soát congestion và phục hồi mất packet. HTTP/3 chạy trên QUIC.

Điểm quan trọng là QUIC có nhiều stream độc lập. Mất packet chứa dữ liệu của một stream thường không buộc ứng dụng chờ dữ liệu của stream khác như HOL ở tầng TCP trên cùng một kết nối. Tuy nhiên, mất packet vẫn làm chậm stream chứa dữ liệu bị mất; QUIC không làm mất packet biến mất.

QUIC cũng có phần mở rộng DATAGRAM cho dữ liệu không tin cậy, không được retransmit như stream tin cậy. Ứng dụng có thể dùng stream cho dữ liệu cần đầy đủ và datagram cho dữ liệu có deadline, nếu cả hai đầu hỗ trợ và thương lượng tính năng phù hợp.

Do đó:

- **UDP thuần:** ứng dụng hoặc giao thức phía trên tự định nghĩa độ tin cậy, thứ tự và congestion behavior cần thiết.
- **QUIC stream:** chạy trên UDP nhưng cung cấp byte stream tin cậy, có thứ tự trong từng stream.
- **QUIC DATAGRAM:** chạy trên QUIC nhưng giữ semantics datagram không tin cậy, phù hợp dữ liệu không cần retransmit.

Không nên chọn QUIC chỉ vì muốn “UDP nhanh hơn”. QUIC có handshake, mã hóa, congestion control và semantics riêng; cần chọn theo yêu cầu ứng dụng và hỗ trợ triển khai.

## 9. Trò chơi trực tuyến: trạng thái mới thường có giá trị hơn trạng thái cũ

Game hành động hoặc game nhiều người chơi thường truyền các bản cập nhật vị trí, hướng nhìn, vận tốc, trạng thái hoạt ảnh và input. Những bản cập nhật này có deadline ngắn. Nếu snapshot vị trí cũ bị mất, snapshot mới sau đó thường đủ để cập nhật trạng thái hiện tại.

UDP phù hợp với nhiều luồng state update vì:

- Không buộc receiver chờ retransmission của snapshot cũ trước khi xử lý snapshot mới.
- Giữ ranh giới datagram, thuận tiện đóng gói một snapshot hoặc nhóm sự kiện.
- Ứng dụng có thể đánh số, timestamp, bỏ packet cũ và nội suy giữa các snapshot.
- Có thể gửi các bản cập nhật thường xuyên với payload nhỏ.

Tuy nhiên, game không thể coi mọi dữ liệu đều “mất cũng được”. Một số hành động cần độ tin cậy và chống lặp, ví dụ mua vật phẩm, xác nhận kết quả, thay đổi inventory hoặc lệnh có ảnh hưởng lâu dài. Ứng dụng có thể dùng TCP/QUIC hoặc xây dựng thông điệp reliable trên UDP với sequence number, ACK, retry có giới hạn và deduplication.

### 9.1. Snapshot và interpolation

Server authoritative thường gửi snapshot trạng thái theo chu kỳ. Client giữ một số snapshot gần đây và hiển thị trạng thái tại thời điểm hơi trễ so với hiện tại để có đủ dữ liệu nội suy.

Ví dụ, client nhận:

| Snapshot | Server time | Vị trí X |
|---|---:|---:|
| S100 | 10.000 ms | 100 |
| S101 | 10.050 ms | 105 |
| S102 | 10.100 ms | 111 |

Nếu S101 bị mất nhưng S102 đến, client có thể nội suy hoặc dự đoán giữa S100 và S102 theo mô hình game. Khi S103 đến, trạng thái được hiệu chỉnh. Snapshot S101 đến quá muộn có thể bị bỏ vì nó không còn cải thiện trạng thái hiển thị.

### 9.2. Input và prediction

Client có thể gửi input kèm sequence number. Server xác nhận input đã xử lý qua state update hoặc ACK riêng. Client dự đoán chuyển động cục bộ để phản hồi nhanh, rồi điều chỉnh khi server trả trạng thái có thẩm quyền.

Nếu một input quan trọng bị mất, ứng dụng có thể gửi lại hoặc gắn input chưa xác nhận vào packet tiếp theo. Server cần nhận diện sequence number để không áp dụng cùng một hành động hai lần.

### 9.3. Reliable và unreliable channel

Một game có thể phân loại thông điệp:

| Loại dữ liệu | Chính sách thường phù hợp | Ví dụ |
|---|---|---|
| Snapshot vị trí định kỳ | Unreliable, ưu tiên dữ liệu mới | Tọa độ, vận tốc, hướng nhìn |
| Input có thể gửi lặp | Sequence number và deduplication; retry theo deadline | Di chuyển, nút điều khiển đang giữ |
| Sự kiện gameplay quan trọng | Reliable, xác nhận rõ và chống xử lý lặp | Mua vật phẩm, kết thúc trận, thay đổi inventory |
| Chat/lobby | Reliable ordered thường phù hợp | Tin nhắn, phòng chơi, mời bạn |
| Telemetry thời gian thực | Có thể unreliable hoặc batch tùy mục tiêu | Ping, vị trí tạm thời, chỉ số frame |

Không phải mọi game đều dùng UDP. Một số game dùng TCP, QUIC hoặc giao thức riêng; lựa chọn phụ thuộc gameplay, nền tảng, NAT traversal, anti-cheat, máy chủ và yêu cầu vận hành.

## 10. Reliability chọn lọc trên UDP

UDP không tự cung cấp ACK hay retransmission, nhưng ứng dụng có thể xây dựng reliability cho đúng loại thông điệp cần thiết. Không nên mặc định retransmit mọi datagram: packet cũ có thể mất giá trị trước khi đến.

Một giao thức ứng dụng có thể thêm:

- **Sequence number:** nhận biết thứ tự và phát hiện packet trùng hoặc thiếu.
- **Timestamp:** xác định tuổi dữ liệu và deadline.
- **ACK hoặc selective ACK:** xác nhận thông điệp cần tin cậy.
- **Retry limit/deadline:** giới hạn số lần hoặc thời gian truyền lại.
- **Deduplication:** tránh xử lý một hành động lặp nhiều lần.
- **FEC/redundancy:** phục hồi dữ liệu mà không chờ RTT.
- **Congestion control/rate adaptation:** giảm tốc độ khi có dấu hiệu mạng quá tải.

Ví dụ, snapshot vị trí có thể gửi mỗi 50 ms và không retransmit. Nhưng lệnh “mua vật phẩm” có thể có transaction ID, được ACK và retry có giới hạn. Server lưu transaction ID đã xử lý để packet gửi lại không làm trừ tiền hoặc tạo vật phẩm hai lần.

### Pseudocode: bỏ snapshot cũ

```python
last_sequence = None

def handle_snapshot(sequence, timestamp, payload):
    global last_sequence

    if last_sequence is not None:
        # So sánh sequence number theo modulo nếu trường có wrap-around.
        if not sequence_is_newer(sequence, last_sequence):
            return  # Bỏ packet cũ hoặc bản sao

    last_sequence = sequence
    update_world_state(payload, timestamp)
```

`sequence_is_newer()` cần được triển khai theo kích thước sequence field và quy tắc serial-number arithmetic; không dùng phép so sánh số nguyên thông thường khi sequence number có wrap-around. Pseudocode chỉ minh họa chính sách bỏ snapshot cũ, không phải giao thức hoàn chỉnh.

## 11. Congestion control vẫn cần thiết với UDP

UDP cơ bản không có congestion control. Nếu ứng dụng gửi datagram ở tốc độ cố định bất kể loss, RTT hoặc queueing delay, nó có thể làm mạng tắc nghẽn hơn và ảnh hưởng các luồng khác.

Ứng dụng thời gian thực cần có cơ chế điều chỉnh tốc độ phù hợp, chẳng hạn:

- Theo dõi packet loss, RTT, jitter và ECN nếu có.
- Giảm bitrate video, frame rate hoặc độ phân giải khi mạng suy giảm.
- Điều chỉnh packetization hoặc redundancy theo mức mất gói.
- Dùng thuật toán congestion control phù hợp với loại media và môi trường triển khai.
- Tránh gửi burst lớn khi keyframe hoặc nhiều luồng đồng thời bắt đầu.

WebRTC thường dùng cơ chế congestion control cho media và phản hồi từ RTCP/transport feedback để điều chỉnh bitrate. Một ứng dụng UDP tự viết phải thiết kế hoặc sử dụng cơ chế congestion control phù hợp; chỉ thêm sequence number và ACK không đủ.

## 12. Kích thước packet, MTU và packetization

Packet quá lớn có thể bị phân mảnh ở IP hoặc bị loại nếu đường truyền không hỗ trợ fragmentation cần thiết. Với UDP, mất một fragment có thể làm toàn bộ IP datagram không thể lắp ráp. Vì vậy, ứng dụng thời gian thực thường cố gắng giữ datagram dưới Path MTU hoặc dùng cơ chế path MTU discovery phù hợp.

Packet quá nhỏ lại làm tăng overhead header, số packet mỗi giây và chi phí xử lý. Ứng dụng phải cân bằng kích thước payload, latency, loss và giới hạn MTU.

Với media, packetization interval quyết định bao nhiêu thời gian âm thanh được đặt trong một packet. Gói lớn hơn giảm overhead nhưng nếu mất sẽ mất nhiều thời lượng âm thanh hơn và thường tăng độ trễ đóng gói. Gói nhỏ hơn giảm lượng media mất trên mỗi packet nhưng tăng overhead và packet rate.

Với game, payload nhỏ thường phù hợp với snapshot/input, nhưng gửi quá nhiều packet nhỏ có thể tạo overhead và làm tăng tải xử lý. Có thể gom các trường trạng thái liên quan trong một datagram có giới hạn kích thước.

## 13. Bảo mật và chống lạm dụng

Media và game thường mang dữ liệu nhạy cảm hoặc ảnh hưởng đến tài khoản. UDP không xác thực peer và không mã hóa payload. Địa chỉ IP/port nguồn trong datagram không đủ để chứng minh danh tính người gửi.

Các hệ thống thực tế thường cần:

- **SRTP/DTLS-SRTP** để bảo vệ media WebRTC.
- **DTLS hoặc QUIC/TLS** để thiết lập khóa và bảo vệ dữ liệu tùy kiến trúc.
- Xác thực session, token hoặc khóa phiên ở tầng ứng dụng.
- Chống replay bằng sequence number, nonce hoặc cơ chế bảo mật phù hợp.
- Rate limit và kiểm tra kích thước datagram để tránh lạm dụng CPU/bộ nhớ.
- Xác thực lệnh quan trọng ở server; không tin trạng thái do client tự khai báo.

Không tự thiết kế thuật toán mã hóa. Dùng giao thức và thư viện bảo mật đã được kiểm chứng. Với game, server authoritative giúp giảm khả năng client giả mạo trạng thái gameplay; tuy nhiên vẫn cần xác thực và kiểm tra hợp lệ ở tầng ứng dụng.

## 14. Ví dụ socket UDP tối giản

Ví dụ sau gửi một datagram UDP chứa sequence number, timestamp và payload. Header ứng dụng dùng để receiver nhận biết packet và đo tuổi dữ liệu. Đây chỉ là minh họa framing; nó chưa có mã hóa, congestion control, xác thực, retransmission hay xử lý wrap-around hoàn chỉnh.

### Sender

```python
import socket
import struct
import time

DESTINATION = ("127.0.0.1", 50000)
sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

sequence = 0
while True:
    timestamp_ms = int(time.monotonic() * 1000) & 0xFFFFFFFF
    payload = b"position-update"
    packet = struct.pack("!II", sequence, timestamp_ms) + payload
    sock.sendto(packet, DESTINATION)
    sequence = (sequence + 1) & 0xFFFFFFFF
    time.sleep(0.05)
```

### Receiver

```python
import socket
import struct

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind(("0.0.0.0", 50000))

while True:
    packet, peer = sock.recvfrom(1200)
    if len(packet) < 8:
        continue

    sequence, timestamp_ms = struct.unpack("!II", packet[:8])
    payload = packet[8:]
    print(peer, sequence, timestamp_ms, payload)
```

Receiver phải kiểm tra datagram có đủ header, xác thực nguồn gửi theo giao thức ứng dụng và áp dụng chính sách sequence/timestamp. Timestamp trong ví dụ dùng clock monotonic của sender; không thể trực tiếp trừ với clock của receiver nếu hai máy chưa đồng bộ hoặc không có cơ chế ước lượng clock offset. Để đo one-way delay chính xác, cần đồng bộ clock hoặc dùng phương pháp đo phù hợp.

Trong ứng dụng thật, cần thêm giới hạn tốc độ, congestion control, bảo mật và cách xử lý packet đến trễ/trùng. Không dùng vòng gửi vô hạn ở ví dụ này trên mạng dùng chung; nó chỉ dành cho loopback/lab.

## 15. Quy trình chẩn đoán chất lượng media và game

Khi người dùng báo tiếng bị đứt, video đứng hình hoặc game giật, hãy phân tích từ ứng dụng xuống mạng:

1. **Xác định loại traffic:** thoại, video call, livestream, VOD, snapshot game hay giao dịch tin cậy? Xác định deadline và transport thực tế.
2. **Đo baseline:** RTT, jitter, packet loss và throughput khi mạng rảnh.
3. **Đo trong lúc có tải:** xem RTT/jitter/loss có tăng khi uplink hoặc downlink bão hòa không; kiểm tra queueing delay và bufferbloat.
4. **Kiểm tra packet sequence:** tìm packet mất, duplicate, reordering và khoảng cách timestamp.
5. **Kiểm tra RTP nếu có:** sequence number, timestamp, payload type, SSRC, receiver report, jitter và packet loss.
6. **Kiểm tra buffer ứng dụng:** jitter buffer quá nhỏ có thể gây underrun; buffer quá lớn có thể làm latency tăng.
7. **Kiểm tra codec và bitrate:** CPU decode/encode quá tải hoặc bitrate vượt khả năng đường truyền cũng gây lỗi trải nghiệm.
8. **Kiểm tra đường NAT/firewall:** WebRTC có thể chuyển sang TURN relay; xác định candidate pair và transport đang sử dụng.
9. **So sánh hai đầu:** capture gần sender và receiver để xác định packet bị mất trên mạng hay được nhận nhưng xử lý muộn.
10. **Kiểm tra congestion response:** xem bitrate adaptation, ECN/loss feedback và tốc độ gửi có phản ứng phù hợp không.

### Wireshark filters và công cụ

| Filter/công cụ | Mục đích |
|---|---|
| `udp` | Hiển thị UDP datagram |
| `rtp` | Hiển thị packet được Wireshark nhận diện là RTP |
| `rtcp` | Hiển thị RTCP nếu được giải mã |
| `udp.stream == 0` | Giới hạn một UDP stream; thay số stream theo capture |
| `tcp.analysis.retransmission` | Tìm retransmission TCP trong luồng điều khiển hoặc media dùng TCP |
| `tcp.analysis.duplicate_ack` | Tìm duplicate ACK TCP |
| `ip.dsfield.ecn == 3` | Tìm IPv4 packet có ECN CE codepoint nếu trường được giải mã |
| `ipv6.tclass.ecn == 3` | Tìm IPv6 packet có ECN CE codepoint nếu trường được giải mã |

Wireshark có thể cần bật RTP decode hoặc chọn **Decode As** nếu RTP chạy trên port động và không được nhận diện tự động. Dùng RTP Stream Analysis để xem packet loss, jitter, sequence và timestamp khi capture có đủ thông tin. Packet capture trên endpoint có thể bị ảnh hưởng bởi offload; khi nghi ngờ, so sánh capture ở nhiều điểm.

Các công cụ đo tải như `iperf3` có thể giúp đo TCP throughput và UDP loss/jitter giữa hai endpoint trong lab. Khi dùng UDP test, đặt bitrate có kiểm soát và tăng dần; không chạy phép thử gây quá tải trên mạng sản xuất.

## 16. Ví dụ chọn giao thức theo tình huống

### Tình huống A: cuộc gọi thoại hai chiều

Người nói cần nghe phản hồi tự nhiên. Packet thoại cũ có deadline rõ ràng; retransmit sau nhiều trăm mili giây có thể không còn hữu ích. RTP/SRTP trên UDP cùng jitter buffer, PLC, FEC và congestion control phù hợp với mục tiêu này. Nếu mạng không cho UDP trực tiếp, WebRTC có thể dùng TURN relay qua transport được cho phép, với đánh đổi về latency.

### Tình huống B: xem phim theo yêu cầu

Người xem chấp nhận buffer trước vài giây để có phát lại ổn định. HTTP adaptive streaming qua TCP hoặc HTTP/3/QUIC phù hợp vì chunk cần đầy đủ và có thể truyền lại. Player thay đổi bitrate khi thông lượng giảm để tránh buffer cạn.

### Tình huống C: game hành động nhiều người chơi

Vị trí và hướng nhìn cần cập nhật nhanh. UDP cho phép receiver dùng snapshot mới nhất và bỏ packet cũ. Sự kiện như mua vật phẩm, xác nhận kết quả hoặc thay đổi inventory cần reliability, idempotency và xác nhận ở tầng ứng dụng hoặc transport tin cậy riêng.

### Tình huống D: tải bản cập nhật game

File cập nhật phải đầy đủ và có thể kiểm tra hash. TCP hoặc QUIC stream tin cậy phù hợp hơn UDP thuần. Nếu mất dữ liệu, truyền lại là cần thiết; tốc độ tải có thể giảm nhưng không được âm thầm bỏ byte.

## 17. Bảng quyết định nhanh

| Câu hỏi | Nếu câu trả lời là “có” | Hướng lựa chọn |
|---|---|---|
| Dữ liệu mất hoặc đến muộn còn vô ích không? | Có, trạng thái mới sẽ thay thế trạng thái cũ | UDP/datagram hoặc QUIC DATAGRAM, với deadline và congestion control |
| Mọi byte phải đến đầy đủ và đúng thứ tự? | Có | TCP hoặc QUIC stream |
| Ứng dụng cần tự chọn packet nào được truyền lại? | Có | UDP với reliability chọn lọc hoặc giao thức media chuyên dụng |
| Có thể buffer nội dung trước khi phát? | Có | TCP hoặc QUIC stream thường là lựa chọn thực tế |
| Cần latency tương tác thấp và có thể che lấp mất gói? | Có | RTP/WebRTC trên UDP thường phù hợp |
| Mạng chặn UDP trực tiếp? | Có | Dùng relay/fallback phù hợp; đánh giá latency và chính sách mạng |
| Dữ liệu có giao dịch hoặc thay đổi trạng thái quan trọng? | Có | Dùng transport tin cậy hoặc reliability tầng ứng dụng với xác nhận/deduplication |

Đây là hướng dẫn ra quyết định, không phải luật tuyệt đối. Đo đạc trên mạng mục tiêu và xem xét hạ tầng, NAT, firewall, quy mô người dùng, bảo mật và khả năng vận hành trước khi chốt kiến trúc.

## 18. Bài thực hành

1. **So sánh loss và deadline:** mô phỏng một luồng snapshot game mỗi 50 ms. Cố ý bỏ một snapshot rồi gửi snapshot mới. So sánh kết quả khi receiver chờ retransmission snapshot cũ với khi receiver bỏ nó và dùng snapshot mới.
2. **Đo jitter:** tạo UDP stream có sequence number và timestamp trong lab. Ghi thời gian đến ở receiver, tính chênh lệch giữa các packet và quan sát jitter khi tải mạng thay đổi.
3. **Quan sát RTP:** dùng một cuộc gọi WebRTC trong môi trường được phép, bắt gói RTP/RTCP và xem sequence number, timestamp, SSRC, packet loss và jitter report.
4. **So sánh TCP với UDP bằng iperf3:** đo TCP throughput; sau đó chạy UDP ở bitrate thấp, tăng từng bước và ghi loss/jitter. Dừng khi thấy loss tăng rõ rệt; không tiếp tục đẩy tải quá mức.
5. **Mô phỏng framing/reliability:** gửi datagram UDP có transaction ID. Tạo ACK cho loại sự kiện quan trọng, retry có deadline và deduplicate ở receiver. So sánh với snapshot không retransmit.
6. **So sánh VOD và realtime:** mô tả cùng một video được truyền theo chunk HTTP tin cậy và theo RTP/UDP. Ghi rõ cách mỗi phương án xử lý packet loss, buffer và latency.
7. **Điều tra WebRTC path:** xem thống kê ICE candidate pair hoặc công cụ chẩn đoán của trình duyệt để xác định phiên dùng UDP trực tiếp hay TURN relay. So sánh RTT và chất lượng media.

Chỉ thử nghiệm trên máy và mạng bạn kiểm soát. Không tạo lưu lượng UDP tốc độ cao trên mạng dùng chung. Khi ghi kết quả, nêu rõ transport thực tế, bitrate, packet size, loss, jitter, RTT và chính sách xử lý dữ liệu muộn.

## 19. Những nhầm lẫn thường gặp

- **“UDP luôn nhanh hơn TCP.”** Không đúng. Latency phụ thuộc đường truyền, congestion, xử lý và buffering; UDP chỉ có ít cơ chế transport hơn.
- **“Ứng dụng thời gian thực không cần dữ liệu tin cậy.”** Không đúng. Một số dữ liệu có deadline ngắn, nhưng sự kiện quan trọng vẫn cần xác nhận và chống lặp.
- **“Mất packet thì UDP phải retransmit.”** Không. UDP cơ bản không retransmit; ứng dụng có thể bỏ, che lấp, dùng FEC hoặc retry có chọn lọc.
- **“TCP không dùng được cho video.”** Không đúng. VOD và nhiều hệ thống streaming dùng HTTP trên TCP hoặc QUIC vì có buffer và cần chunk đầy đủ.
- **“Mọi video đều dùng UDP.”** Không. Video call, livestream tương tác và VOD có yêu cầu khác nhau; transport phụ thuộc latency, quy mô và kiến trúc.
- **“QUIC là UDP thuần.”** Không. QUIC chạy trên UDP nhưng cung cấp stream tin cậy, congestion control, bảo mật và có thể hỗ trợ datagram extension.
- **“RTP tự bảo đảm delivery.”** Không. RTP cung cấp sequence/timestamp và metadata media; nó không tự bảo đảm giao nhận.
- **“Jitter buffer càng lớn càng tốt.”** Không. Buffer lớn giảm underrun nhưng tăng latency.
- **“Retransmit luôn tốt hơn bỏ packet.”** Không. Packet đến sau deadline có thể làm trải nghiệm tệ hơn dữ liệu bị mất và được che lấp.
- **“UDP không cần congestion control.”** Không. Ứng dụng UDP phải điều chỉnh tốc độ phù hợp để tránh gây congestion cho mạng.
- **“Game dùng UDP nên mọi sự kiện đều không tin cậy.”** Không. Game thường phân loại state update và sự kiện quan trọng, áp dụng chính sách reliability khác nhau.
- **“Một packet thấy trong capture chắc chắn đã được ứng dụng xử lý.”** Không. Firewall, socket buffer, parser, decoder hoặc deadline có thể khiến packet không được sử dụng.

## 20. Kiểm tra mức độ nắm vững

Trước khi kết thúc chủ đề so sánh TCP/UDP, hãy tự trả lời:

- [ ] Latency, jitter, packet loss và deadline khác nhau như thế nào?
- [ ] Vì sao thoại tương tác thường phù hợp với RTP/UDP?
- [ ] Jitter buffer và PLC xử lý packet đến muộn hoặc bị mất ra sao?
- [ ] FEC khác retransmission như thế nào về thời gian phục hồi và overhead?
- [ ] RTP và RTCP cung cấp những thông tin gì?
- [ ] WebRTC dùng ICE, STUN và TURN để giải quyết vấn đề nào?
- [ ] Vì sao VOD thường có thể dùng TCP hoặc QUIC stream?
- [ ] QUIC chạy trên UDP nhưng cung cấp semantics nào?
- [ ] Vì sao game thường bỏ snapshot cũ nhưng vẫn cần reliability cho giao dịch quan trọng?
- [ ] Làm thế nào xây dựng reliability chọn lọc trên UDP mà không xử lý một sự kiện hai lần?
- [ ] Vì sao ứng dụng UDP vẫn cần congestion control?
- [ ] Làm thế nào dùng Wireshark/RTP analysis để phân biệt loss, jitter, reordering và vấn đề buffer?

Bạn đã nắm vững chủ đề khi có thể chọn transport dựa trên deadline và yêu cầu dữ liệu, giải thích cách ứng dụng xử lý loss/jitter, phân biệt UDP thuần với QUIC và thiết kế chính sách tin cậy phù hợp cho media hoặc game.

## Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| Latency | Thời gian dữ liệu đi từ nguồn đến đích; tương tác thường xét cả RTT |
| Jitter | Mức biến thiên thời gian đến của packet |
| Deadline | Thời điểm cuối mà dữ liệu còn hữu ích cho ứng dụng |
| Head-of-line blocking | Dữ liệu phía sau bị giữ lại vì phần dữ liệu trước chưa đến hoặc chưa được giao theo thứ tự |
| Jitter buffer | Buffer sắp xếp và phát media theo nhịp, hấp thụ biến động thời gian đến |
| PLC | Packet Loss Concealment; che lấp phần media bị mất |
| FEC | Forward Error Correction; dữ liệu dư cho phép phục hồi một số lỗi/mất mà không cần retransmit |
| RTP | Giao thức mang media thời gian thực, có sequence number và timestamp |
| RTCP | Giao thức điều khiển/báo cáo chất lượng cho RTP |
| SRTP | RTP được bảo vệ bằng cơ chế mật mã |
| WebRTC | Bộ công nghệ truyền thông thời gian thực trên web và ứng dụng |
| ICE / STUN / TURN | Cơ chế tìm đường kết nối, khám phá địa chỉ qua NAT và relay lưu lượng |
| QUIC | Transport chạy trên UDP, hỗ trợ stream tin cậy, congestion control và bảo mật |
| QUIC DATAGRAM | Phần mở rộng mang datagram không tin cậy trong QUIC |
| Snapshot | Bản cập nhật trạng thái tại một thời điểm, thường dùng trong game |
| Interpolation | Ước lượng trạng thái giữa các snapshot đã nhận |
| Reliability chọn lọc | Chỉ xác nhận/truyền lại những thông điệp mà ứng dụng yêu cầu tin cậy |
