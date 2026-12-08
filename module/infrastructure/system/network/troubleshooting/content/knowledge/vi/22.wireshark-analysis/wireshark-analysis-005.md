# Đọc retransmission, out-of-order, duplicate ACK và cảnh báo TCP

Một người dùng phản ánh “ứng dụng chậm, đôi lúc tải trang bị đứng”. Kỹ sư mở file `.pcapng` bằng Wireshark, thấy rất nhiều dòng `[TCP Retransmission]`, `[TCP Dup ACK]` và `[TCP Out-Of-Order]`. Cách xử lý thiếu chắc chắn là đếm các nhãn màu rồi kết luận ngay “mạng bị mất gói” hoặc “router hỏng”. **Các nhãn TCP Analysis của Wireshark là suy luận dựa trên những packet mà công cụ đã quan sát, thứ tự chúng xuất hiện trong capture và thuật toán phân tích; chúng không phải bằng chứng tuyệt đối về nguyên nhân hỏng trên đường truyền.**

Bài thuộc chương **Phân tích Wireshark** của module **NETWORK_TROUBLESHOOTING**: luyện quy trình chẩn đoán sự cố từ triệu chứng và phạm vi ảnh hưởng đến DNS, IP, định tuyến, TCP, TLS và HTTP. Trọng tâm là đọc đúng retransmission, out-of-order, duplicate ACK và các cảnh báo TCP; sau đó ghép với thông số socket, packet capture nhiều điểm, counter thiết bị và log ứng dụng để **khoanh vùng nguyên nhân thay vì thay cấu hình theo phỏng đoán**.

> **Dữ liệu mô phỏng:** FQDN `app.lab.test`, IPv4 `192.0.2.10`, `198.51.100.20` và các timeline/packet trong bài chỉ minh họa. Không truy cập thử hoặc ghi packet trên mạng không được cấp quyền. File PCAP có thể chứa IP, hostname, session token, payload, dữ liệu riêng tư hoặc thông tin nội bộ. Chỉ thu đúng flow, đúng thời gian và theo chính sách bảo vệ dữ liệu; không gửi PCAP nguyên bản ra ngoài khi không được phép.

## 1. Kết quả học tập

Sau khi học, bạn có thể:

1. Đọc **TCP sequence number, ACK number, TCP payload length, window và timestamp** trong một stream, phân biệt chiều client→server với server→client.
2. Giải thích khi nào một packet được gắn nhãn **Retransmission**, **Fast Retransmission**, **Spurious Retransmission**, **Out-Of-Order** hoặc **Dup ACK** và vì sao các nhãn này có thể sai trong capture thiếu dữ liệu.
3. Hiểu sự khác biệt giữa **mất segment dữ liệu**, **mất ACK**, **đảo thứ tự packet**, **packet bị ghi trùng**, **delayed ACK** và **receiver flow control**.
4. Đọc TCP Analysis Flags như **Previous segment not captured**, **ACKed unseen segment**, **ZeroWindow**, **Window Full**, **Window Update**, **ZeroWindowProbe** theo ngữ cảnh thay vì gộp hết thành “mạng mất gói”.
5. Dùng display filter, Follow TCP Stream, Conversations, TCP Stream Graphs và `tshark` để xác định flow, timeline và các khoảng sequence liên quan.
6. Xây dựng đối chứng capture **sender–thiết bị trung gian–receiver**, loại trừ các bẫy **SPAN/TAP, packet drops, TCP offload, NAT, ECMP, checksum offload và trace bắt giữa phiên**.
7. Viết kết luận dựa trên bằng chứng, nêu giới hạn quan sát và xác minh lại dịch vụ sau thay đổi được duyệt.

## 2. Nguyên tắc trước khi đọc bất kỳ nhãn TCP nào

Một capture không phải “bản ghi toàn bộ mạng”. Nó là **những packet mà một giao diện và công cụ nhìn thấy** trong một cửa sổ thời gian. Ba mệnh đề cần được phân biệt:

| Mệnh đề | Ví dụ | Mức chắc chắn từ một capture đơn |
|---|---|---|
| **Quan sát** | Ở điểm C, frame 400 mang SEQ=3001, LEN=1000; frame 407 lại mang SEQ=3001, LEN=1000 | Có thể xác nhận hai bản ghi với sequence range tương đương xuất hiện trong capture tại C |
| **Suy luận giao thức** | Packet có sequence đã thấy được gửi lại vì sender chưa nhận ACK thích hợp | Hợp lý nếu capture đúng chiều, đầy đủ và không có duplication/offload |
| **Nguyên nhân gốc** | Switch X làm mất packet đầu khiến TCP retransmit | Chưa đủ: cần đối chiếu ingress/egress, counters/log, thời điểm và các giả thuyết khác |

**Wireshark không đọc trực tiếp suy nghĩ của TCP sender.** Nó không biết chắc sender retransmit vì RTO, RACK/TLP, fast recovery, packet bị duplicate ở thiết bị hay vì capture đã thiếu frame, trừ khi có thêm dữ liệu phù hợp. Cùng một cụm sequence/ACK có thể có nhiều lời giải thích.

Khi xem bất kỳ `tcp.analysis.*` nào, trước tiên hỏi:

1. **Đúng flow chưa?** IP, cổng nguồn/đích, TCP stream, NAT/translated tuple, thời điểm và nơi bắt gói.
2. **Đúng chiều chưa?** Ai là bên đang gửi dữ liệu, ai là bên phát ACK?
3. **Có quan sát packet đầu không?** Trace bắt giữa phiên, mất frame tại điểm capture hoặc capture không thấy chiều về sẽ ảnh hưởng inference.
4. **Có bẫy offload/capture không?** Packet ghi lớn hơn MTU, checksum sai ở host, SPAN duplication, retransmission frame không ra wire.
5. **Ứng dụng thật lỗi ở bước nào?** DNS/TCP connect, TLS handshake, HTTP response hay nghiệp vụ sau đó? Một số retransmission là hành vi bình thường và không gây lỗi đáng kể.

## 3. TCP sequence, ACK và payload: đọc bằng byte, không bằng “số packet”

### 3.1. Mỗi chiều TCP có không gian sequence riêng

TCP truyền **luồng byte có thứ tự**, mỗi chiều sở hữu sequence numbering độc lập. Một segment có SEQ = vị trí byte đầu của TCP payload và độ dài `tcp.len` là số byte payload TCP trong segment. Trong ví dụ đơn giản:

```text
Client -> Server:
  SEQ=1001, LEN=500   (bytes 1001..1500)
  SEQ=1501, LEN=500   (bytes 1501..2000)

Server -> Client:
  ACK=2001            (đã nhận liên tục bytes < 2001 từ client)
```

ACK=2001 **không phải “đã nhận frame #2001”**; nó là **next byte expected** của chiều đối diện. TCP ACK thường là **cumulative**: ACK=2001 biểu thị receiver đã nhận liên tục mọi byte trước 2001 trong luồng mà receiver xác nhận, không đồng nghĩa đã nhận mọi byte có sequence lớn hơn 2001.

### 3.2. SYN và FIN cũng tiêu thụ một sequence number

Trong ví dụ TCP handshake với **relative sequence number**:

```text
Client -> Server: SYN, SEQ=0, LEN=0
Server -> Client: SYN,ACK, SEQ=0, ACK=1, LEN=0
Client -> Server: ACK, SEQ=1, ACK=1, LEN=0
Client -> Server: PSH,ACK, SEQ=1, LEN=100
Server -> Client: ACK, ACK=101, LEN=0
```

SYN và FIN tiêu thụ một vị trí sequence dù `tcp.len=0`. Pure ACK không mang dữ liệu, thông thường không làm tăng sequence. Khi tính range để nhận diện retransmission, phải chú ý SYN/FIN và đừng nhìn mỗi `tcp.len`.

### 3.3. Relative vs raw sequence number

Wireshark thường bật **Relative sequence numbers** để hiển thị số nhỏ bắt đầu gần 0 hoặc 1. Các số này tiện đọc nhưng không phải raw 32-bit ISN trên wire; khi ghép nhiều capture từ nhiều máy hoặc dùng log kernel, phải đảm bảo so **cùng định dạng**, đúng TCP connection và hướng.

| Trường/giao diện | Tác dụng | Lưu ý |
|---|---|---|
| `tcp.seq` | SEQ thường hiển thị tương đối khi cấu hình bật | Không mặc định ngang bằng raw seq ở công cụ khác |
| `tcp.ack` | ACK number đã giải mã | Đặt trong context stream và chiều |
| `tcp.seq_raw` | Raw SEQ khi phiên bản Wireshark hỗ trợ | Dùng khi đối chiếu nhiều điểm |
| `tcp.len` | TCP payload length | Không bao gồm TCP/IP headers |
| `tcp.nxtseq` | Next sequence ước tính từ segment | Có thể bao gồm SYN/FIN consumption |
| `tcp.stream` | Stream index mà Wireshark gán trong file | Không phải ID cố định giữa các file PCAP |
| `frame.time_relative` | Thời gian từ đầu capture | Ghép nhiều capture cần đồng bộ clock và timezone |

**Số stream 5 trong PCAP A không có nghĩa là cùng flow với stream 5 trong PCAP B**. Ghép bằng source/destination tuple, sequence ranges, TCP timestamp (nếu có) và thời điểm thực.

### 3.4. Một ví dụ có khoảng trống sequence

```text
Sender S -> Receiver R
t0: SEQ=1001 LEN=1000  -> bytes 1001..2000
t1: SEQ=3001 LEN=1000  -> bytes 3001..4000
t2: SEQ=4001 LEN=1000  -> bytes 4001..5000

Receiver R -> Sender S
ACK=2001               -> vẫn chờ bytes 2001..3000
ACK=2001               -> vẫn chờ bytes 2001..3000
```

Bên nhận có thể thấy **một lỗ hổng byte** từ 2001 đến 3000 và phát ACK lặp lại. Nhưng từ capture chỉ ở R, không biết packet SEQ=2001 đã bị mất trên mạng, bị capture bỏ sót, đến muộn do reorder, hoặc sender chưa phát nó ở thời điểm ta đo. Muốn gọi “loss tại router X”, cần bằng chứng tại điểm X và các điều kiện bổ sung.

## 4. Các loại packet/cảnh báo: bảng tổng quan

| Nhãn Wireshark | Ý nghĩa thường gặp | Cảnh báo khi diễn giải |
|---|---|---|
| `[TCP Retransmission]` | Một sequence range dữ liệu/SYN/FIN đã thấy trước đó xuất hiện lại theo heuristic | Không nói packet gốc mất ở hop nào; capture duplication có thể làm sai |
| `[TCP Fast Retransmission]` | Wireshark nhận ra gửi lại trong mẫu thời gian/ACK phù hợp fast recovery | Nhãn heuristic; sender có thể dùng RACK/TLP hoặc thuật toán khác |
| `[TCP Spurious Retransmission]` | Có dấu hiệu segment được phát lại dù dữ liệu đã được xác nhận ở thời điểm phân tích | Cần kiểm ACK visibility, capture ordering, DSACK và timestamp |
| `[TCP Out-Of-Order]` | Segment có sequence cũ hơn vùng đã thấy nhưng timing phù hợp reordering | Không đồng nghĩa mất packet; có thể trace ghi thứ tự sai |
| `[TCP Dup ACK]` | ACK lặp lại cho cùng điểm cumulative ACK theo heuristic | Không phải mọi ACK có cùng số là lỗi; SACK/segment arrival cần xem |
| `[TCP Previous segment not captured]` | Có khoảng trống so với sequence Wireshark mong đợi | Có thể do packet capture bị miss hoặc thực sự chưa tới |
| `[TCP ACKed unseen segment]` | ACK xác nhận dữ liệu mà capture chưa quan sát ở chiều đối diện | Asymmetric capture, bắt giữa phiên, capture loss |
| `[TCP ZeroWindow]` | Receiver quảng bá receive window bằng 0 | Receiver/app không đọc kịp hoặc buffer đầy; không tự chứng minh mạng loss |
| `[TCP Window Full]` | Dữ liệu đang bay tiến tới advertised receive window theo heuristic | Flow control, không đồng nghĩa congestion window network |
| `[TCP Window Update]` | Receiver thay đổi advertised window theo cách Wireshark nhận diện | Có thể bình thường khi app đọc buffer |
| `[TCP ZeroWindowProbe]` | Sender dò xem cửa sổ 0 đã mở lại chưa | Cần đối chiếu ZeroWindow và ACK/window update |

**Quan trọng:** tên hiển thị, điều kiện và thứ tự ưu tiên nhãn **có thể thay đổi theo phiên bản Wireshark, TCP preferences và độ đầy đủ của trace**. Một packet có thể mang nhiều đặc điểm nhưng cột Info chỉ hiển thị một số nhãn theo heuristic. Luôn mở **Transmission Control Protocol → SEQ/ACK, flags, window, TCP Analysis** và kiểm timeline trong cả hai chiều; không dựa riêng vào màu đỏ/đen.

## 5. Retransmission thực sự là gì?

### 5.1. Gửi lại cùng range byte không đồng nghĩa “ứng dụng gửi request hai lần”

TCP giữ số sequence để đảm bảo dữ liệu byte đã truyền được xác nhận. Nếu bên gửi có lý do tin segment chưa được nhận/ACK đúng hạn, TCP có thể phát lại cùng byte range:

```text
t=0.000  S -> R  SEQ=2001, LEN=1000    # bytes 2001..3000
t=0.025  R -> S  ACK=2001             # vẫn thiếu byte 2001...
t=0.027  R -> S  ACK=2001
t=0.029  R -> S  ACK=2001
t=0.031  S -> R  SEQ=2001, LEN=1000    # gửi lại byte range
t=0.040  R -> S  ACK=5001             # có thể đã có bytes phía sau
```

Nếu receiver sau đó ACK=5001, ta biết **cửa sổ dữ liệu liên tục** đã tiến tới 5000. Nó không nói receiver/ứng dụng đã xử lý HTTP request một lần hay nhiều lần: **TCP retransmission không tạo bản sao HTTP request mới** ở application stream nếu TCP stack reassemble đúng. Nhưng SDK/app-level retry có thể phát **request HTTP mới** trên cùng hoặc khác connection; cần request ID/log để phân biệt.

### 5.2. Nhìn từ capture một phía

Capture ở **sender egress** có thể thấy packet gốc và packet retransmit. Nếu packet gốc xuất hiện ở sender nhưng không tới **receiver ingress**, và retransmission tới được receiver, có bằng chứng packet gốc **mất giữa hai điểm đo** — vẫn cần thu hẹp từng chặng. Capture receiver chỉ thấy retransmission nhưng không thấy gói đầu có thể gắn nhãn `Out-Of-Order`/`Previous segment not captured` theo ngữ cảnh; không thể tự suy sender đã gửi gì trước đó.

### 5.3. Tại sao packet được phát lại?

- **Retransmission timeout (RTO):** chưa thấy ACK phù hợp trong khoảng timeout do TCP stack tính toán; thời gian tăng theo thuật toán và backoff, không phải “cứ đúng một giây”.
- **Fast recovery/fast retransmit:** tín hiệu từ duplicate ACK/SACK cho thấy có gap; sender có thể gửi lại trước RTO.
- **Các cơ chế hiện đại:** RACK, TLP và loss recovery dựa trên thời gian/ACK có thể tạo gửi lại mà không khớp mẫu “3 duplicate ACK rồi fast retransmit”.
- **Spurious retransmission:** sender gửi lại nhưng packet gốc có thể vẫn đang trên đường, ACK bị trễ/mất hoặc reordering tạo tín hiệu sai.

**Đừng khẳng định “Wireshark đã chứng minh RTO” chỉ vì Info ghi Retransmission.** Muốn phân biệt chính xác thuật toán bên gửi cần thêm state/log của TCP stack, timing và ACK/SACK được nhìn thấy đầy đủ.

## 6. Fast retransmission và RTO: đọc timing nhưng không đoán nguyên nhân

### 6.1. Fast retransmission là nhãn gợi ý

Một flow TCP truyền liên tục, receiver thấy segment đến ngoài thứ tự, lặp lại ACK cho byte thiếu; sender dùng phản hồi đó để phục hồi nhanh. Wireshark có thể phân loại một retransmitted segment là **Fast Retransmission** nếu sequence/timing/ACK đáp ứng điều kiện của bộ phân tích ở phiên bản hiện tại.

Không dùng số **“cứ đúng 3 Dup ACK”** như điều kiện phổ quát. SACK, delayed ACK, ACK thinning, RACK/TLP, reordering và implementation khác làm số lượng/timing khác. Fast Retransmission marker cũng có thể **không xuất hiện** dù TCP stack đã phục hồi mất gói mà không chờ RTO.

### 6.2. RTO: dấu hiệu liên quan thời gian

```text
Sender captures:
 t=0.000 SEQ=1001 LEN=1000
 t=0.310 SEQ=1001 LEN=1000  [Retransmission]
 t=0.930 SEQ=1001 LEN=1000  [Retransmission]
Receiver ACK path not fully captured
```

Khoảng cách lớn và tăng có thể phù hợp **timeout/backoff**, nhưng không đủ để tuyên bố RTO chính xác. TCP stack có thể có timers, SACK/RACK, RTT smoothed, delayed/reordered ACK; capture timestamps có thể sai do buffering. So **ACK progression** và các counter kernel ở bên gửi nếu được phép.

### 6.3. Nhiều retransmission chưa chắc là network performance issue lớn

Một retransmission trong connection 2 GB có thể không gây tác động thấy rõ; một retransmission trên đường latency cao lúc TLS handshake hoặc trước response đầu có thể làm tăng TTFB đáng kể. Cần đánh giá **thời điểm sự cố**, request latency, throughput, số stream, số byte được giao và các chỉ số lỗi từ ứng dụng, không lấy mỗi số frame đánh dấu retransmission làm tỷ lệ mất gói.

**“Retransmission rate” không phải “packet loss rate” một cách trực tiếp.** Một byte range có thể được retransmit nhiều lần, capture có thể thiếu segment hoặc thấy duplicate do SPAN; cách đếm phải được định nghĩa theo unique sequence ranges/packets và độ đầy đủ quan sát.


## 7. Out-of-order: segment đến không theo thứ tự sequence

### 7.1. Đảo thứ tự không đồng nhất với mất dữ liệu

Các IP packet có thể đi theo nhiều đường hoặc trải qua queue khác nhau rồi đến receiver không đúng thứ tự. TCP vẫn giữ dữ liệu để giao cho ứng dụng theo **thứ tự byte**, và receiver có thể buffer các segment đến sớm. Ví dụ:

```text
Sender phát:
  S1: SEQ=1001 LEN=1000
  S2: SEQ=2001 LEN=1000
  S3: SEQ=3001 LEN=1000

Receiver quan sát:
  S1: 1001..2000   -> ACK 2001
  S3: 3001..4000   -> ACK 2001; có thể SACK block 3001..4001
  S2: 2001..3000   -> ACK 4001
```

Ở receiver, S3 **đến sớm**, nhưng có thể không mất packet nào; S2 chỉ đến muộn. Chẳng hạn Wireshark tại một điểm có thể gắn `Out-Of-Order` cho S2 khi thấy sequence thấp hơn vùng đã ghi trước đó và timing phù hợp. Tuy vậy **cùng một sequence range xuất hiện lần nữa** cũng có thể là retransmission hoặc duplicate do capture; phân tích cần timestamp từ sender và receiver.

### 7.2. Dấu hiệu phân biệt reordering và true loss

| Quan sát nhiều điểm | Cách hiểu mạnh hơn | Điều còn cần kiểm |
|---|---|---|
| Sender phát S1,S2,S3; receiver nhận S1,S3,S2, mỗi range đúng một lần | **Reordering trên đường** giữa hai điểm (nếu capture đầy đủ) | Capture timestamp, mirror/queue/buffer |
| Sender phát S1,S2,S3; receiver chỉ nhận S1,S3 rồi sender phát lại S2 và receiver mới nhận | **Loss của S2 trên đường** phù hợp | Điểm mất cụ thể, captures trên path |
| Receiver thấy S3 trước S2; sender capture cũng theo S3,S2 | Có thể **sender/NIC/capture order**, không chắc network reorder | TSO/GSO, multi-queue, điểm capture |
| Receiver thấy S2 hai lần, sender cũng phát hai lần | Có thể retransmission thật | Vì sao sender gửi lại, ACK path |
| Receiver thấy S2 hai lần nhưng sender chỉ một lần | Có thể packet duplication trên path hoặc capture duplication | Capture TAP/bridge/SPAN ở nhiều điểm |

**Không đồng nhất “Wireshark Out-Of-Order” với “TCP application đã xử lý dữ liệu sai thứ tự”.** TCP có nhiệm vụ reassemble theo sequence; ứng dụng thông thường chỉ nhận byte stream theo thứ tự dù packet IP bị reorder.

### 7.3. ECMP, LAG và đa đường có thể làm packet đến lệch

ECMP thường áp hash theo flow để giảm reordering, nhưng policy routing, failover, load balancing per-packet/flowlet, link congestion, NIC RSS/multi-queue, tunnel hoặc đổi đường có thể khiến packet đến không đúng sequence. Nếu chỉ một số stream gặp reorder, so **5-tuple, next-hop, path thực** và thời điểm; đừng quy kết “ECMP” chỉ vì không phải mọi flow lỗi.

Một số packet do middlebox duplicate/reinject có thể có cùng sequence với packet cũ, nhưng Wireshark không biết ngay đó là sender retransmission. Dùng **timestamp ở cả sender và receiver** và bằng chứng packet trước/sau middlebox để phân biệt.

## 8. Duplicate ACK: một ACK lặp lại không tự chứng minh mất gói

### 8.1. Cumulative ACK giữ nguyên khi còn lỗ hổng

Khi receiver nhận segment sau vị trí byte còn thiếu, nó có thể phát ACK cùng số next-expected-byte:

```text
R nhận bytes 1001..2000 -> R gửi ACK=2001
R nhận bytes 3001..4000 -> R gửi ACK=2001 (dup ACK, có thể SACK)
R nhận bytes 4001..5000 -> R gửi ACK=2001 (dup ACK, có thể SACK)
R nhận bytes 2001..3000 -> R gửi ACK=5001
```

Các ACK cùng số nói rằng **điểm nhận liên tục chưa tiến lên**, không trực tiếp nói đã mất gói. Có thể bị reorder; cũng có thể sender chưa nhận tín hiệu ACK; hoặc receiver đã nhận dữ liệu vượt gap và đang chờ byte trước đó.

### 8.2. ACK-only và ACK có payload

Một TCP segment có ACK flag set có thể mang cả dữ liệu; đó là điều bình thường trong giao tiếp hai chiều. Wireshark `Dup ACK` thường dựa trên **điều kiện nhiều trường và trạng thái stream**, chứ không phải đơn giản `tcp.ack` trùng nhau. Một packet pure ACK `LEN=0` lặp vì window update, keepalive, persist, delayed ACK hay reorder không nhất thiết được phân tích như duplicate ACK gây recovery.

Khi đọc một dòng:

- Kiểm **chiều** của ACK: ACK từ client xác nhận **dữ liệu server gửi**, và ngược lại.
- Kiểm `tcp.ack` hiện tại và các ACK ngay trước, có tăng không?
- Kiểm `tcp.len`, TCP flags, receiver window và SACK option.
- Kiểm thời gian cách nhau và sequence range của dữ liệu đã tới receiver.
- Kiểm có retransmission ở **chiều dữ liệu** sau các ACK đó không.

### 8.3. Không suy loại packet mất chỉ từ nhiều Dup ACK

```text
ACK=5001
ACK=5001
ACK=5001
ACK=5001
```

Bốn dòng giống nhau **chưa đủ** để kết luận “packet 5001 đã bị rơi trên switch”. Chúng có thể do capture bị duplicate, sender gửi dữ liệu ngoài thứ tự, ACK duplication, ACK loss hoặc tái sắp xếp trên đường. Nếu có thêm SACK blocks và bản ghi packet ở cả sender/receiver, khả năng xác định gap tốt hơn.

Để tính “số Dup ACK”, không chỉ đếm dòng chứa `tcp.analysis.duplicate_ack` rồi coi tỷ lệ đó là loss rate: một gap có thể phát nhiều ACK, và một mạng nhiều receiver/client tạo các tỷ lệ khác nhau.

## 9. SACK, DSACK và cách hiểu ACK vượt gap

### 9.1. Selective ACK thông báo các vùng dữ liệu đã nhận

Nếu hai phía thương lượng hỗ trợ **SACK Permitted** trong handshake, receiver có thể dùng TCP SACK option để báo **các dải byte đã nhận ngoài vùng cumulative ACK**:

```text
Sender đã phát:
  [1001..2000] [2001..3000] [3001..4000] [4001..5000]

Receiver có:
  1001..2000, 3001..5000
Receiver gửi:
  Cumulative ACK=2001
  SACK block [3001,5001)
```

Dấu ngoặc `[start,end)` nghĩa là block chứa byte từ start đến **end−1**. SACK không làm cumulative ACK tăng qua gap chưa đủ dữ liệu; nó giúp sender biết vùng nào đã tới để lựa chọn retransmit.

`SACK Permitted` trong SYN/SYN-ACK **chỉ là khả năng**, không chứng minh mỗi ACK sẽ luôn mang SACK. Nếu capture bắt giữa phiên và không có handshake, thiếu option trong một ACK cũng chưa thể kết luận hai đầu không hỗ trợ SACK.

### 9.2. Duplicate SACK (DSACK) và retransmission thừa

DSACK sử dụng SACK option để thông báo receiver đã nhận **bản sao của dữ liệu đã có**, tùy tình huống/implementation. Nó có thể hỗ trợ nhận diện **spurious retransmission**, packet duplication hoặc reorder; nhưng không tự nói packet bị duplicate do sender hay do thiết bị mạng nếu không có capture sender.

Một segment gắn nhãn `Spurious Retransmission` cần xem:
- ACK cumulative trước đó có thực sự xác nhận range rồi không?
- ACK đó có đến **bên gửi** trước lúc sender quyết định retransmit hay chỉ đến điểm capture?
- Có DSACK hoặc TCP timestamps cung cấp thêm bằng chứng không?
- Capture có thiếu hoặc trộn thứ tự khi merge từ nhiều nguồn không?

Không thay đổi TCP congestion control hoặc SACK settings chỉ vì một DSACK; trước hết xác nhận mức ảnh hưởng thực và chất lượng trace.

### 9.3. TCP timestamps không đồng nghĩa timestamp của PCAP

TCP Timestamp option (TSval/TSecr) là trường trong TCP; `frame.time` là thời điểm công cụ capture ghi frame. TSval có thể dùng để so dữ liệu từ sender và ghép packet trong một flow, nhưng không phải đồng hồ UTC giữa hai host. Thời gian phân tích RTT bằng timestamp có thể ảnh hưởng bởi capture point, pacing, delayed ACK và path asymmetry.

## 10. Phân biệt ba nhãn dễ nhầm: retransmission, out-of-order, spurious

| Tình huống | Wireshark có thể hiển thị | Cách kiểm độc lập |
|---|---|---|
| Sender phát lại segment thật vì data chưa được ACK | Retransmission/Fast Retransmission | Capture sender thấy hai lần gửi, receiver/ACK phù hợp |
| Segment gốc đến muộn, sau các segment có sequence cao hơn | Out-Of-Order, có thể nhầm retransmission | Sender chỉ phát một lần; receiver thứ tự khác |
| Sender phát lại data đã được receiver xác nhận; ACK không tới sender đúng lúc | Spurious Retransmission/DSACK | ACK timing hai đầu, TCP options, state |
| SPAN mirror ghi cùng một frame hai lần | Retransmission/Out-Of-Order/duplicate frames tùy phiên | So frame timestamp, TTL/IP ID, multi-interface capture |
| Capture đầu tiên chỉ bắt đoạn giữa connection | Previous segment not captured, Acked unseen | Bắt lại từ SYN với đúng hai chiều |
| Flow ECMP đổi đường hoặc failover khi đang truyền | Out-of-Order và Dup ACK có thể tăng | Route telemetry, per-flow path, captures đồng bộ |

Wireshark có **heuristic phân loại** phụ thuộc trạng thái mà nó xây từ packet đã thấy. Đối với một frame có nhiều biểu hiện, công cụ có thể gắn nhãn theo **độ ưu tiên logic analysis**, không phải tất cả khả năng nguyên nhân. Không cố ép mỗi frame vào đúng một nguyên nhân trước khi xem log và trace.

## 11. Previous segment not captured và ACKed unseen segment

### 11.1. “Previous segment not captured” nói về capture

Giả sử capture ở client:

```text
Frame 101  S->C  SEQ=1001, LEN=1000
Frame 105  S->C  SEQ=3001, LEN=1000 [TCP Previous segment not captured]
```

Giữa hai frame, Wireshark chưa thấy byte 2001..3000 trong **capture của nó**. Có thể segment đó:
- đã phát nhưng **thực sự mất** trên đường trước capture;
- đã tới nhưng **capture bỏ sót** do dropped packets, SPAN oversubscription hoặc filter;
- được gửi qua interface/đường khác không đi qua vị trí capture;
- chưa được gửi tại thời điểm nhìn thấy frame 105 do reorder ở sender/middlebox;
- có số sequence/tái sử dụng connection bị ghép sai vì trace không đủ handshake.

**Tên nhãn là “not captured”, không phải “packet lost at router”.** Muốn chứng minh loss, phải xác nhận packet đã rời sender và không tới receiver trong một cửa sổ/điểm đo tin cậy.

### 11.2. “ACKed unseen segment” không chứng minh ACK giả

```text
Sender data capture at this point: only SEQ=1001 LEN=1000
Receiver ACK observed: ACK=4001
Wireshark: ACKed unseen segment
```

Receiver đang ACK các bytes mà Wireshark chưa thấy trong luồng dữ liệu trước đó. Trong mạng có route bất đối xứng hoặc mirror chỉ một interface, chuyện đó bình thường vì **capture thiếu chiều/nhánh**. Nếu capture đặt tại sender có đủ cả chiều và không dropped packet, cần điều tra vì sao ACK tiến tới byte chưa thấy, nhưng vẫn kiểm reordering, timestamps và original sequence context.

### 11.3. Cách xác nhận quality của trace

- Bắt đầu capture từ **SYN/SYN-ACK/ACK** nếu có thể, thay vì mở giữa connection đang truyền.
- Lưu cả hai chiều của đúng 5-tuple hoặc session translation; không chỉ capture `tcp dst port 443` khiến chiều trả lời mất.
- Kiểm packet drops của capture interface/tool, mirror capacity, file truncation và ring-buffer rotation.
- Ghi đúng timestamp/timezone, interface, điểm capture, capture filter, NIC offload và version Wireshark/tshark.
- Với nhiều nguồn capture, chuẩn hóa clock và đánh dấu rõ mỗi điểm trước khi merge; thứ tự frame sau merge có thể khác thứ tự thực.

## 12. ZeroWindow, Window Full và TCP flow control



**Flow control** giới hạn lượng dữ liệu TCP theo **receive window (rwnd)** do receiver quảng bá; khác với **congestion window (cwnd)** mà sender điều chỉnh theo thuật toán chống tắc nghẽn. Wireshark không lấy được giá trị cwnd thật chỉ từ TCP header. Các nhãn `ZeroWindow` và `Window Full` thường nói về **rwnd**, không phải bằng chứng đường WAN congested.

### 12.1. Đọc ZeroWindow theo chiều người nhận dữ liệu

```text
t=0.000 Server -> Client: TCP data
t=0.100 Client -> Server: ACK=50001 WIN=8192
t=0.200 Server -> Client: TCP data
t=0.250 Client -> Server: ACK=58193 WIN=0     [TCP ZeroWindow]
t=1.250 Server -> Client: ZeroWindowProbe
t=1.260 Client -> Server: ACK=58193 WIN=0
t=2.000 Client -> Server: ACK=58193 WIN=16384 [Window Update]
t=2.010 Server -> Client: data tiếp tục
```

Giá trị WIN chỉ minh họa. TCP window scaling thường được thương lượng trong SYN/SYN-ACK; nếu trace bắt giữa phiên, Wireshark có thể không biết scale factor nên số window hiệu dụng có thể sai. Một receiver quảng bá window=0 lâu có thể do **ứng dụng không đọc socket kịp**, backpressure, CPU/disk/queue hoặc lỗi application, không tự chứng minh mất packet ở router.

| Nhãn | Cách hiểu có điều kiện | Phép thử bổ sung |
|---|---|---|
| `[TCP ZeroWindow]` | Receiver thông báo hết receive buffer tạm thời | App/socket phía nhận có tiếp tục đọc không? |
| `[TCP Window Full]` | Dữ liệu đang bay chạm vùng advertised receive window theo heuristic | ACK và window update có bị capture bỏ sót? |
| `[TCP Window Update]` | Receiver thay đổi advertised receive window | Sender có tiếp tục truyền data? |
| `[TCP ZeroWindowProbe]` | Sender kiểm cửa sổ 0 có mở lại chưa | Thời gian persist và phản hồi window |
| `Window Scaling option` | Negotiation để tính rwnd scaled | SYN/SYN-ACK có được capture không? |

Nếu HTTP download bị đứng và client quảng bá ZeroWindow, hướng điều tra có thể là **client/ứng dụng nhận**, không phải gửi lại MSS hay tăng băng thông. Nếu tồn tại cả retransmission và ZeroWindow, lập timeline riêng, tránh kết luận mọi sự kiện có cùng nguyên nhân.

## 13. Cảnh báo TCP khác và mức chắc chắn

| Field/nhãn | Dùng để soi điều gì | Không chứng minh |
|---|---|---|
| `tcp.analysis.ack_rtt` | Ước tính RTT từ data/ACK đã thấy | One-way delay hoặc RTT ứng dụng tuyệt đối |
| `tcp.analysis.bytes_in_flight` | Byte ước lượng chưa được ACK trong trace | Congestion window thật của sender |
| `tcp.analysis.keep_alive` | TCP keepalive probe theo heuristic | Application heartbeat lỗi |
| `tcp.analysis.keep_alive_ack` | ACK phản hồi keepalive | Mất dữ liệu TCP |
| `tcp.analysis.zero_window_probe` | Sender dò cửa sổ nhận 0 | Congestion/RTO |
| `tcp.analysis.lost_segment` | “Previous segment not captured” | Packet chắc chắn bị rơi trên dây |
| `tcp.analysis.ack_lost_segment` | “ACKed unseen segment” | Receiver đang ACK sai |
| `tcp.flags.reset == 1` | TCP RST đã được quan sát | Lý do và ai ra lệnh reset |

Tên field và heuristic có thể khác theo Wireshark version; mục **Expert Information** phân loại theo severity/nhóm để ưu tiên xem, không phải verdict root cause. TCP RST có thể do host/app, proxy, NAT state hoặc firewall chủ động REJECT; FIN thường liên quan đóng TCP một hướng có kiểm soát. Nếu thấy RST sau retransmission, cần xác định **điểm phát RST**, sequence/ACK và log, không mặc định retransmission gây RST.

## 14. Quy trình dùng Wireshark: từ PCAP tới một stream

### 14.1. Kiểm bối cảnh capture trước

Ghi đúng source file, **host/interface/zone** đặt capture, thời gian và timezone, capture filter, snaplen, dropped packets của tool (nếu có), thiết bị SPAN/TAP, NIC offload và NAT/VRF. Một PCAP ở sender không đủ mô tả receiver đã thấy gì.

### 14.2. Xác định conversation và đọc đúng chiều

1. Vào **Statistics → Conversations → TCP**, chọn source/destination/port/time trùng ticket.
2. Kiểm translated tuple nếu flow qua NAT; một port 443 có thể chứa hàng trăm TCP streams.
3. Chọn **Follow → TCP Stream** để xác định stream index **trong file này**.
4. Dùng filter `tcp.stream == N`; không dùng lại N ở PCAP khác làm identity.
5. Mở **Transmission Control Protocol → seq, ack, len, flags, receive window, TCP options, TCP Analysis**.
6. Xem cả chiều dữ liệu và chiều ACK, bắt đầu trước frame được tô cảnh báo cho đến khi ACK tăng hoặc connection đóng.

Một TCP stream có thể chứa nhiều HTTP/2 requests; một HTTP request có thể được retry trên stream mới. Payload TLS mã hóa vẫn phân tích được TCP byte ranges nhưng không thể tự đọc URI/request ID. Hãy ghép log ứng dụng khi cần.

### 14.3. Dùng cột/đồ thị thay vì chỉ cột Info

Thêm `tcp.stream`, `tcp.seq`, `tcp.ack`, `tcp.len`, `frame.time_relative`, `tcp.window_size` thành cột khi giao diện hỗ trợ. So raw/relative sequence number nhất quán nếu cần ghép capture từ hai phía. Đọc **data direction trước**, rồi ACK theo chiều đối diện: client phát duplicate ACK thường đang báo gap trong **server→client data**, không phải client→server loss.

Trong một ứng dụng HTTPS, đừng suy rằng “Wireshark không hiển thị HTTP” là không có HTTP: TLS có thể mã hóa HTTP và parser cần khóa giải mã mới thấy application content; TCP analysis thì không cần.



## 15. Display filter hữu ích để tìm đúng cảnh báo TCP

**Display filter** chỉ ẩn/hiện các frame đã nằm trong capture. Các expression dưới đây là ví dụ để **dán riêng từng dòng** vào Wireshark, không dán toàn bộ khối kèm dòng chú thích:

```text
tcp.stream == 7
tcp.analysis.flags
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.analysis.spurious_retransmission
tcp.analysis.out_of_order
tcp.analysis.duplicate_ack
tcp.analysis.lost_segment
tcp.analysis.ack_lost_segment
tcp.analysis.zero_window
tcp.analysis.window_full
tcp.analysis.window_update
tcp.analysis.zero_window_probe
tcp.analysis.keep_alive
tcp.analysis.keep_alive_ack
tcp.flags.reset == 1

tcp.stream == 7 && tcp.analysis.retransmission
tcp.stream == 7 && (tcp.analysis.out_of_order || tcp.analysis.duplicate_ack)
tcp.stream == 7 && (tcp.analysis.retransmission || tcp.analysis.fast_retransmission || tcp.analysis.spurious_retransmission)
```

Với filter theo địa chỉ, chú ý NAT, IPv4/IPv6 và chiều:

```text
ip.src == 192.0.2.10 && ip.dst == 198.51.100.20 && tcp.port == 443
ipv6.src == 2001:db8:100::10 && tcp.port == 443
tcp.stream == 7 && tcp.len > 0
tcp.stream == 7 && tcp.len == 0 && tcp.flags.ack == 1
```

`tcp.stream == 7` là một ví dụ, không phải stream cố định của mọi PCAP. `tcp.analysis.flags` phù hợp để **tìm ứng viên**, nhưng đừng coi tất cả là retransmission. Nếu field chưa có trong Wireshark bản cài, kiểm **Display Filter Expression**, version và packet details thay vì suy ý nghĩa field khác.

### 15.1. Lọc một chiều có thể tạo ngữ cảnh đánh lừa

```text
tcp.stream == 7 && ip.src == 192.0.2.10
```

Filter trên giấu chiều ACK của bên còn lại khỏi giao diện; **analysis trong file gốc** có thể vẫn dựa trên những packet bị ẩn. Nhưng nếu bạn **export displayed packets** thành PCAP mới, các ACK bị loại thực khỏi file — công cụ phân tích PCAP mới có thể gắn hàng loạt nhãn “ACKed unseen segment” hoặc gap sai. Giữ **capture gốc có cả hai chiều** cho điều tra và chỉ trích xuất subset cho mục đích trình bày với ghi chú thích hợp.

### 15.2. Display filter không phải capture filter

```bash
# Đây là BPF capture filter của tcpdump/libpcap: bắt cả hai hướng TCP/443
# Chỉ dùng trên endpoint và interface được cấp quyền
sudo tcpdump -ni eth0 -tttt -c 150 -s 0 \
  'tcp and host 198.51.100.20 and port 443'
```

Trong Wireshark display filter dùng `tcp.port == 443`, không phải BPF `tcp port 443`. Capture filter sai hoặc chỉ một chiều có thể khiến phân tích TCP khó tin cậy. Khi có NAT/VPN, gateway có thể đổi tuple; capture ở một interface chỉ theo original IP có thể bỏ qua packet sau translation.

`-s 0` có thể lưu toàn payload trong PCAP, bao gồm dữ liệu nhạy cảm. Nếu chính sách chỉ cho snaplen ngắn, hãy tuân thủ và ghi rõ khi byte payload hoặc options bị cắt; không thu rộng hơn quyền chỉ để thuận tiện phân tích.

## 16. TCP Stream Graphs và Expert Information

Dùng **Statistics/Graphs → TCP Stream Graphs** (vị trí/tên menu tùy phiên bản) sau khi xác định stream. Một số đồ thị hữu ích:

| Đồ thị | Xem điều gì? | Giới hạn |
|---|---|---|
| **Time-Sequence (Stevens)** | Tiến độ sequence data qua thời gian, các đoạn dừng/lặp | Không tự chỉ ra chặng làm mất gói |
| **Time-Sequence (tcptrace)** | Tiến độ data và ACK/SACK theo timeline | Capture thiếu ACK làm suy luận sai |
| **Round Trip Time** | RTT ước lượng từ data/ACK được nhìn thấy | Delayed ACK, time capture và RTT asymmetry |
| **Throughput** | Byte/time của flow | Không đồng nhất throughput nghiệp vụ/SLO |
| **Window scaling/window graph** | Cửa sổ và giới hạn nhận nếu phiên bản hỗ trợ | Bắt giữa phiên có thể thiếu scale option |

Nếu data sequence “nằm ngang” khoảng một giây, kiểm quanh thời điểm đó: receiver có ZeroWindow? Sender đang chờ ACK? Có SACK gap hay loss recovery? Nếu thời điểm HTTP TTFB tăng đồng bộ, có cơ sở ghép transport stall với trải nghiệm app; nhưng phải kiểm **connection đúng request**, không chọn stream ngẫu nhiên có warning.

**Expert Information** tập hợp lỗi/ghi chú do dissector phát hiện; một cảnh báo Warning không phải kết luận khách quan “router X mất packet”. Nếu cần thống kê, báo cáo **số frame được gắn cờ trong số frame/stream đã quan sát**, nhấn mạnh ảnh hưởng capture completeness và khác biệt giữa cảnh báo và unique lost packets.

## 17. TShark để trích xuất timeline có thể kiểm tra lại

Khi đã có **PCAP được phép đọc**, TShark hỗ trợ phân tích lặp lại ở CLI mà không phải bật GUI. Các lệnh dưới đây **chỉ đọc file**, không bắt gói hoặc sửa hệ thống:

```bash
# Liệt kê những frame có TCP analysis flags trong capture có sẵn
tshark -r case.pcapng -Y 'tcp.analysis.flags' \
  -T fields -e frame.number -e frame.time_relative \
  -e tcp.stream -e tcp.seq -e tcp.ack -e tcp.len -e _ws.col.Info

# Chọn một stream; đọc cả data lẫn ACK trong đúng thứ tự của PCAP
tshark -r case.pcapng -Y 'tcp.stream == 7' \
  -T fields -e frame.number -e frame.time_epoch \
  -e ip.src -e ipv6.src -e tcp.srcport \
  -e ip.dst -e ipv6.dst -e tcp.dstport \
  -e tcp.seq -e tcp.ack -e tcp.len -e _ws.col.Info

# Đối chứng các loại marker trên cùng một stream
tshark -r case.pcapng \
  -Y 'tcp.stream == 7 && (tcp.analysis.retransmission || tcp.analysis.fast_retransmission || tcp.analysis.out_of_order || tcp.analysis.duplicate_ack)' \
  -T fields -e frame.number -e frame.time_relative -e tcp.seq \
  -e tcp.ack -e tcp.len -e _ws.col.Info
```

`case.pcapng` chỉ là tên file giả định; người thực hành chỉ dùng file hợp lệ đã được cấp quyền. Cột `_ws.col.Info` là mô tả của giao diện/analyzer, **không thay TCP raw fields**. Field tên và decoder có thể khác theo phiên bản; kiểm `tshark -v`, dùng Field Reference của bản hiện hành và ghi version khi báo cáo.

**Đừng đếm “Retransmission” từ TShark rồi gọi đó là số packet bị rơi.** Có thể một sequence range bị phát lại nhiều lần, segment coalescing khác nhau, original capture thiếu ACK, hoặc nhiều flow dùng network path khác. Nếu muốn tỉ lệ, định nghĩa rõ tử số và mẫu số, phân tách stream và cửa sổ thời gian, và đánh dấu đó là **retransmission observations in capture**, không phải root cause.



## 18. Kiểm chất lượng PCAP trước khi quy lỗi cho hạ tầng

### 18.1. Packet loss của capture khác packet loss của network

Một PCAP có thể thiếu frame vì CPU xử lý capture quá tải, buffer libpcap đầy, tốc độ đĩa thấp, snaplen, SPAN oversubscription, filter bị giới hạn hoặc một hướng flow không đi qua interface đang quan sát. Khi đó Wireshark có thể đưa ra `Previous segment not captured`, `ACKed unseen segment`, hoặc phân loại retransmission/out-of-order thiếu chính xác.

| Vấn đề capture | Triệu chứng dễ gặp | Đối chứng |
|---|---|---|
| **SPAN/TAP không đủ công suất** | Gap sequence, ACK nhảy, frame mất khi burst | Port counters, capture cùng flow tại host/TAP khác |
| **Mirror hai hướng bị ghi trùng** | Frame giống nhau xuất hiện hai lần cách rất gần | Timestamp, L2 metadata, khác chiều mirror, sender capture |
| **Chỉ thấy một chiều** | ACKed unseen/analysis gap dày đặc | Capture full-duplex hai chiều, route asymmetry |
| **Bắt giữa connection** | Không có SYN/MSS/SACK/window scale | Bắt lại từ handshake nếu tái hiện được |
| **Snaplen ngắn** | Frame truncated, header/options/payload bị cắt | Metadata capture, cân nhắc snaplen theo policy |
| **NAT/overlay** | Source/dest tuple đổi qua capture point | NAT session/conntrack và topology |
| **Clock lệch khi merge** | Out-of-Order giả, RTT âm/sai, frame “đến trước khi gửi” | Đồng bộ clock và so theo per-point timeline |

Nếu công cụ báo “0 dropped packets”, đó là tốt nhưng **không đảm bảo upstream SPAN/mirror không bỏ sót frame**. Packet đã rơi trước điểm capture không nằm trong counter của capture host.

### 18.2. Offload làm PCAP thấy packet “lạ”

**TSO/GSO** cho phép kernel/NIC xử lý các vùng TCP payload lớn rồi chia trên wire; capture ở sender **trước segmentation** có thể cho thấy TCP/IP “packet” vượt MTU. **GRO/LRO** có thể gom packet tại điểm nhận. Checksum có thể bị tính cuối ở NIC khiến Wireshark trên host gắn `incorrect TCP checksum` dù gói trên wire đúng.

Khi thấy `tcp.len` rất lớn vượt giá trị MSS tưởng đợi:
- kiểm capture lấy **trước hay sau NIC segmentation/aggregation**;
- xem phần TCP options/MSS handshake, interface MTU, tunnel overhead, gói thực trên điểm TAP/SPAN;
- không coi một frame host-capture lớn 64 KiB là chứng cứ switch Ethernet đã chuyển IP packet 64 KiB qua MTU 1500.

Không tắt offload ở production chỉ để “PCAP sạch”; thay đổi có thể tăng CPU và làm tình huống khác đi. Nếu cần đối chứng offload trong lab, ghi rõ cấu hình và phạm vi được duyệt.

### 18.3. Tìm packet trùng không phải TCP retransmit

Ví dụ tại SPAN có frame A xuất hiện hai lần **cùng source/dest MAC, TTL, IPv4 ID, TCP sequence, length và timestamp rất gần**; trong sender capture chỉ xuất hiện một frame. Có thể mirror duplication. Ngược lại sender capture thấy hai lần phát sequence range, với timestamp cách 200 ms và receiver nhận hai bản thì đây phù hợp hơn với retransmission thực. Nhưng **IP ID/TCP timestamp giống nhau không phải tiêu chí tuyệt đối** vì có offload, traffic shaping hoặc packet duplication thực.

Nếu trace bị packet truncation, việc “payload giống nhau” có thể không kiểm được; so header và nhiều điểm đo, ghi giới hạn.

## 19. Quy trình đa điểm: chặng nào thực sự làm mất data hoặc ACK?

### 19.1. Vẽ đường đi theo đúng hướng dữ liệu

```text
Client C --- GW-C --- Firewall F --- Router R --- LB --- Server S
  |          |             |            |       |       |
  CAP-C    CAP-GW       CAP-F-in/out   CAP-R   CAP-LB  CAP-S
```

Một flow có thể NAT ở F, TLS termination ở LB, ECMP theo 5-tuple. Cần ghép sequence **trong cùng TCP connection** trước/sau NAT (TCP SEQ/ACK thường giữ nguyên nếu không có TCP proxy/sequence rewriting; nếu có proxy là **hai connection khác nhau**). Không so `tcp.stream == 1` ở hai PCAP như một ID mạng.

### 19.2. Kết luận vị trí mất gói cần một cặp quan sát

Nếu dữ liệu S→C `SEQ=2001 LEN=1000`:

1. CAP-S cho thấy S đã gửi packet đầu; CAP-R ingress thấy nó.
2. CAP-R egress **không thấy packet** trong cửa sổ tin cậy, kết hợp drop/error counter/log R phù hợp.
3. CAP-C không thấy packet gốc; nhận các byte sau và phát duplicate ACK/SACK.
4. S cuối cùng retransmit range 2001..3000; CAP-C nhận và ACK tiến lên.

Khi đầy đủ các điều kiện, có cơ sở khoanh packet mất tại **R hoặc nhánh ngay tại egress R**, tùy điểm đo. Nếu chỉ có CAP-C không thấy, không thể quy lỗi ở R.

### 19.3. Phân biệt mất data và mất ACK

| Data capture | ACK capture | Điều có thể xảy ra |
|---|---|---|
| Gói đầu gửi nhưng không đến receiver | Receiver ACK lặp/SACK gap | Data-path loss/reorder trên S→C |
| Receiver nhận đủ data và phát ACK mới | Sender không thấy ACK và retransmit | ACK-path loss trên C→S hoặc sender chưa xử lý ACK |
| Sender phát lại nhưng receiver đã nhận bản đầu | Receiver thấy duplicate data/DSACK | Spurious retransmission, ACK delay/loss hoặc reorder |
| Cả data và ACK đều thấy đủ ở hai phía | App vẫn timeout | Connection khác, TLS/HTTP/backend hoặc request ID mismatch |

Có trường hợp dữ liệu đã đến receiver nhưng receiver **không phát ACK ngay** vì delayed ACK và state; không gọi đó là ACK bị mất nếu không có bằng chứng sender/receiver.

### 19.4. Ghép thời gian đúng cách

Ưu tiên đồng bộ NTP/PTP khi yêu cầu độ chính xác cao; ghi offset và sai số. Một packet đi qua hai điểm có thể bị **capture timestamp ở trước hoặc sau hàng đợi**, nên không suy chính xác delay 1 ms từ hai đồng hồ lệch 5 ms. Khi không thể đồng bộ, dùng thứ tự sự kiện **tại từng capture point** và TCP SEQ/ACK/TSval/5-tuple để ghép, trình bày giới hạn.

## 20. Case study A — Out-of-Order nhưng không mất byte

**Triệu chứng mô phỏng:** ứng dụng tải tệp hoàn thành, Wireshark receiver có nhiều `Out-Of-Order`/`Dup ACK` nên nhóm vận hành định thay router.

| Thời điểm receiver | Packet/event | Tác động |
|---|---|---|
| 0.000 s | `SEQ=1001 LEN=1000` | ACK lên 2001 |
| 0.010 s | `SEQ=3001 LEN=1000` | Chờ range 2001..3000; ACK 2001 + SACK |
| 0.013 s | `SEQ=2001 LEN=1000` | Lấp gap; ACK lên 4001 |
| 0.050 s | HTTP download tiếp tục | Không thấy retry/timeout |

**Bằng chứng từ sender:** S đã phát packet 2001 trước 3001, **mỗi range một lần**, receiver nhận đảo thứ tự, S không retransmit 2001. Vậy capture hai đầu hỗ trợ **packet reordering** trên path, không chứng minh mất gói. Đọc route/ECMP/LAG/queue nếu hiện tượng đáng kể về độ trễ, nhưng không tự chỉnh link aggregation khi nghiệp vụ đang đạt SLO.

**Giới hạn:** nếu sender capture có TSO và NIC thực phát khác thứ tự nhìn thấy trên host, cần capture on-wire hoặc telemetry trước khi quy reordering cho mạng thay vì NIC/queue.

## 21. Case study B — Mất segment, Dup ACK/SACK và phục hồi

**Triệu chứng mô phỏng:** HTTP response lớn từ server S tới client C bị đứng ngắn rồi tiếp tục. Mỗi nguồn/đích đã được đối chiếu qua cùng VIP, port, thời gian.

```text
S phát:
 t=0.000  SEQ=1001  LEN=1000
 t=0.002  SEQ=2001  LEN=1000    <-- packet P
 t=0.004  SEQ=3001  LEN=1000
 t=0.006  SEQ=4001  LEN=1000

C nhận:
 SEQ=1001 -> ACK=2001
 (không thấy P=2001)
 SEQ=3001 -> ACK=2001; SACK [3001,4001)
 SEQ=4001 -> ACK=2001; SACK [3001,5001)

S sau đó:
 t=0.015 SEQ=2001 LEN=1000   [retransmission]
C nhận -> ACK=5001
```

**Góc nhìn đúng:** C lặp ACK 2001 vì gap trong **S→C**, không phải vì data C→S mất. Capture ở S cho thấy P đã phát; capture ngay trước/ sau firewall F cho thấy P vào F nhưng không ra F; firewall log/counter ghi drop đúng 5-tuple/time. C nhận retransmission, ACK nhảy tới 5001. Có căn cứ quy packet đầu bị drop trên chặng liên quan F trong flow đã đo.

**Không được suy:** Việc Wireshark gắn `Fast Retransmission` tự chứng minh thuật toán RACK hay sender nhận đúng ba duplicate ACK. Muốn khẳng định recovery timer/implementation phải có TCP sender state/telemetry.

**Hậu kiểm:** sau change theo quyền và policy, đo lại cả ACK progression/unique sequence gaps, ứng dụng download, các nguồn đối chứng và counters của F. Không mở `any-any` để xóa một nhãn Wireshark.



## 22. Case study C — Mất ACK dẫn tới spurious retransmission

**Bối cảnh mô phỏng:** từ capture chỉ ở sender, Wireshark ghi `[TCP Retransmission]` cho dữ liệu server gửi, trong khi người dùng không thấy mất nội dung nhưng RTT tăng.

```text
S -> C: SEQ=1001 LEN=1000      # first transmission
C nhận đủ 1001..2000, gửi ACK=2001
ACK bị mất/delay trên C -> S trước khi S quan sát

S chưa nhận ACK phù hợp, retransmit:
S -> C: SEQ=1001 LEN=1000      # retransmission

C đã có data, nhận bản trùng, có thể gửi DSACK
S cuối cùng nhận ACK=2001/DSACK
```

Capture ở **C ingress** thấy data gốc đã tới; ở **C egress** có ACK=2001 rời C; tại chặng F, ACK đến F nhưng không rời theo policy/counter; sender không thấy ACK cho tới khi retransmit. Do đó dấu `Retransmission` ở S có thể phát sinh từ **mất ACK chiều C→S**, không phải mất data chiều S→C.

Một số analyzer có thể gắn `Spurious Retransmission` nếu nó đã thấy một ACK xác nhận range trước khi thấy bản gửi lại. Nhưng điều này chỉ nói **ACK được ghi trong capture**, không đảm bảo sender đã thực sự nhận ACK đó vào thời điểm quyết định retransmit. Để định vị lý do, phải ghép trace sender/receiver/thiết bị.

**Hậu kiểm:** xử lý chặng ACK theo chính sách, so ACK progression, retransmission của flow và latency ứng dụng; không chỉnh congestion-control của server khi nguyên nhân nằm ở feedback path.

## 23. Case study D — ZeroWindow do ứng dụng đọc chậm

**Bối cảnh mô phỏng:** người dùng download dữ liệu lớn từ server. PCAP có các khoảng trống throughput và `ZeroWindowProbe`, nhưng packet loss counter của switch không tăng.

| Time | Bên phát | Event |
|---|---|---|
| 11:20:00 | Client | `ACK=80001 WIN=4096` |
| 11:20:01 | Client | `ACK=84097 WIN=0 [ZeroWindow]` |
| 11:20:03 | Server | Zero-window probe |
| 11:20:03 | Client | Window vẫn 0 |
| 11:20:05 | Client | `WIN=16384 [Window Update]` |
| 11:20:05 | Server | Data stream tiếp tục |

Server không thể gửi liên tục vì client quảng bá không còn receive space, không phải chỉ vì packet bị drop. Phía client, ứng dụng đang xử lý/ghi dữ liệu ra ổ đĩa chậm và không đọc socket đủ nhanh; log I/O queue và socket buffer phù hợp timeline. Cần đo CPU/disk/consumer queue của **client** và xem window update. **Không** mặc định hạ MSS hay tăng bandwidth để sửa receiver backpressure.

Nếu cùng thời điểm cũng có retransmission, phải phân tích **flow control và mất gói** như hai giả thuyết có thể đồng thời xảy ra. Chỉ gọi root cause khi log client/trace chứng minh quan hệ thời gian.

## 24. Case study E — SPAN duplication và TSO làm cảnh báo giả

**Bối cảnh mô phỏng:** capture tại cổng mirror có 30% frame được Wireshark gắn retransmission/out-of-order, nhưng cả hai host không báo retransmission tương ứng và HTTP 200 ổn định.

### 24.1. Bằng chứng đối chứng

- SPAN dùng đồng thời mirror **ingress và egress** của nhiều port; một frame transit có thể được copy nhiều lần vào cùng capture.
- Nhiều bản giống nhau cùng TCP sequence/ACK, L2/TTL/IP ID, timestamp cách gần bằng thời gian xử lý mirror.
- Sender endpoint capture cho thấy mỗi sequence range chỉ được phát **một lần**; receiver cũng nhận mỗi range một lần, ACK tiến triển bình thường.
- Trên sender, capture host còn thấy TCP payload lớn hơn MSS do **TSO/GSO**; không có packet on-wire lớn tương ứng ở TAP đủ tin cậy.

**Kết luận:** tỷ lệ nhãn Wireshark trong SPAN đang bị **capture artifact**, không thể dùng để định lượng packet loss mạng. Cần cấu hình lại mirror theo phạm vi được phép hoặc chọn TAP/capture endpoint; không đổi TCP tuning chỉ để xóa nhãn.

Đừng khẳng định “một frame giống nhau chắc chắn do SPAN” nếu thiếu đối chứng: middlebox thực sự có thể duplicate packet. Ghi điểm đo và giới hạn để tránh bỏ sót lỗi thật.

## 25. Case study F — TLS/HTTP timeout và TCP warning phải ghép đúng request

**Bối cảnh mô phỏng:** `curl https://app.lab.test` từ chi nhánh qua VPN thỉnh thoảng timeout ở TLS handshake. Capture có retransmission server→client sau ServerHello; endpoint dùng TCP/443 qua tunnel MTU nhỏ.

### 25.1. Phân tầng điều tra

1. **DNS/IP:** Cùng FQDN có A/AAAA và load balancer; ghi IP thực, VPN egress và SNI.
2. **TCP:** SYN/SYN-ACK/ACK thành công, server gửi data segment lớn; Wireshark ở client thấy sequence gap, ACK lặp/SACK.
3. **Routing/MTU:** Tại VPN gateway, một IP packet có DF và kích thước vượt effective path MTU. ICMP Frag Needed hoặc IPv6 Packet Too Big cần tới sender; nếu bị chặn, sender có thể retransmit cùng packet quá lớn.
4. **TLS:** Không tự kết luận certificate lỗi chỉ vì TLS handshake chưa hoàn tất. TLS 1.3 Certificate có thể mã hóa; nhìn TCP byte ranges, TLS endpoint logs, verify errors thực sự.
5. **Ứng dụng:** `curl` timeout ở TLS handshake và chưa có HTTP status khác với HTTP 504 do reverse proxy trả sau khi TLS đã thành công.

Nếu capture gateway cho thấy packet quá MTU bị discard, gửi ICMP PTB tương ứng, firewall drop đúng PTB và sender không giảm size, **có bằng chứng về PMTUD black hole**. Chỉ có TCP retransmission ở client thì chưa thể quy PMTU: congestion/loss, TLS implementation hoặc capture artifact cũng tạo tương tự.

### 25.2. Hướng khác: TLS hoàn tất, HTTP 503

Nếu Wireshark TCP handshake/TLS và dữ liệu HTTP được truyền đầy đủ, proxy trả `503` có request ID tương ứng, phải kiểm backend/upstream. Một số packet retransmission ở connection khác **không** biến `503` thành network loss. Giữ cùng stream và timestamp khi liên kết hai tầng.

## 26. Sơ đồ quyết định từ nhãn TCP tới bằng chứng nguyên nhân

```mermaid
flowchart TD
    A["Nhìn thấy TCP Retransmission/Out-of-Order/Dup ACK"] --> B["Xác định tcp.stream, 5-tuple, chiều và thời điểm"]
    B --> C{"Capture có đủ hai chiều và bắt đầu từ SYN?"}
    C -->|"Không"| D["Ghi giới hạn capture, kiểm loss/offload/SPAN, bắt lại đúng flow"]
    C -->|"Có"| E["Đọc seq, len, ack, SACK, window trong timeline"]
    E --> F{"Receiver báo window 0?"}
    F -->|"Có"| G["Kiểm receiver app/backpressure, ZeroWindowProbe/Update"]
    F -->|"Không"| H{"Có gap sequence và Dup ACK/SACK?"}
    H -->|"Có"| I["So sender egress và receiver ingress cùng byte range"]
    H -->|"Không"| J["Xem ACK path, timer, capture artifact, TLS/HTTP app"]
    I --> K{"Sender phát range đầu, receiver không thấy?"}
    K -->|"Có"| L["Kiểm điểm trung gian để thu hẹp data-path loss"]
    K -->|"Không"| M["Kiểm reordering/ACK loss/spurious/capture duplication"]
    D --> N["Tổng hợp log, counters, app latency và mức chắc chắn"]
    G --> N
    J --> N
    L --> N
    M --> N
    N --> O["Thay đổi có phê duyệt, kiểm lại flow lỗi và đối chứng"]
```

Sơ đồ nhằm gợi ý **phép đo tiếp theo**, không xác định tự động router gây lỗi. Nếu có nhiều nguyên nhân cùng lúc (receiver window 0 **và** packet bị drop ở firewall), phải ghi hai chuỗi bằng chứng và xử lý theo mức ảnh hưởng nghiệp vụ.

### 26.1. Tuyên bố đúng mức chắc chắn

- **Quan sát chắc:** “Trong PCAP C, frame 105 có ACK=2001, frame 110 có ACK=2001 với SACK [3001,5001).”
- **Suy luận phù hợp:** “Receiver đang thiếu dải byte 2001..3000 so với các packet mà C quan sát.”
- **Cần chứng minh thêm:** “Range 2001..3000 đã rời S nhưng không tới C; không thể biết mất ở hop nào từ PCAP C.”
- **Kết luận gốc chỉ khi có dữ liệu:** “F ingress thấy frame gốc; F egress không có frame đó, log deny/drop và tuple/timestamp khớp. Sau policy change có duyệt, frame tới C và request hoàn tất.”

Một phát biểu ngắn nhưng có giới hạn đúng tốt hơn báo cáo dài kết luận chắc chắn từ các dòng Info.



## 27. Bài luyện tập kèm đáp án

**Bài 1.** Sender gửi `SEQ=1001 LEN=1000` và `SEQ=2001 LEN=1000`; receiver ACK=3001. ACK này nói điều gì?

*Đáp án:* Receiver đã nhận **liên tục** mọi byte tới 3000 (nếu state/timeline phù hợp) và đang chờ byte 3001. ACK không xác nhận frame số 3001 hoặc nghiệp vụ HTTP thành công.

**Bài 2.** Receiver thấy `SEQ=1001 LEN=1000` rồi `SEQ=3001 LEN=1000` và phát ACK=2001. Có thể khẳng định packet `SEQ=2001` mất ở router không?

*Đáp án:* Không. Receiver chưa có byte 2001..3000 tại thời điểm đó; có thể loss, reordering, capture thiếu packet hoặc sender phát muộn. Cần sender/receiver capture và log/counters chặng trung gian.

**Bài 3.** Có ba dòng `[TCP Dup ACK]` từ client tới server. Packet dữ liệu thiếu có khả năng ở chiều nào?

*Đáp án:* ACK từ **client** thường xác nhận dữ liệu từ **server→client**. Nghi gap trong chiều dữ liệu đó, chưa chứng minh gói thực mất; xem cumulative ACK, SACK và packet data.

**Bài 4.** Tại receiver, sequence ranges đến theo thứ tự 1001..2000, 3001..4000, 2001..3000; sender chỉ phát mỗi range một lần. Nguyên nhân phù hợp hơn: loss hay reorder?

*Đáp án:* **Reordering** giữa hai điểm đo (giả sử capture đầy đủ), vì range thiếu đến muộn và sender không retransmit. Có thể do queue/multipath hoặc NIC/capture ordering, nên xác minh on-wire nếu kết luận theo thiết bị.

**Bài 5.** `[TCP Fast Retransmission]` xuất hiện sau hai Dup ACK nhìn thấy trong PCAP. Có chứng minh sender vi phạm quy tắc “3 Dup ACK” không?

*Đáp án:* Không. Capture có thể thiếu ACK, sender dùng SACK/RACK/TLP hay thuật toán recovery khác; nhãn Wireshark là heuristic, không phải trace state machine của TCP sender.

**Bài 6.** Wireshark ghi `[TCP Previous segment not captured]`. Cần viết kết luận thế nào?

*Đáp án:* “Capture không quan sát một vùng sequence mong đợi.” Không viết “packet bị router làm rơi” nếu chưa chứng minh sender đã phát và packet không qua được một chặng xác định.

**Bài 7.** Wireshark ghi `[TCP ACKed unseen segment]` rất nhiều khi capture chỉ chiều server→client. Có thể receiver gửi ACK sai không?

*Đáp án:* Chưa. Trace chỉ một chiều không thấy data/ACK cần thiết; bổ sung hai chiều trên cùng flow hoặc capture từ đầu handshake, kiểm packet drops/SPAN.

**Bài 8.** Receiver đã nhận dữ liệu đầu tiên, nhưng ACK của nó mất trên đường về. Sender gửi lại cùng sequence range. Dấu retransmission có chứng minh chiều sender→receiver mất data không?

*Đáp án:* Không. Dữ liệu gốc đã tới receiver; **ACK-path loss/delay** khiến sender thiếu phản hồi. Dùng capture hai đầu và điểm trung gian để phân biệt.

**Bài 9.** TCP capture hiển thị `ZeroWindow` 4 giây từ client. Trong khi đó các Ethernet counters không thấy drop. Hướng điều tra đầu tiên?

*Đáp án:* Bên nhận dữ liệu (client) có thể không đọc socket đủ nhanh; kiểm app/process, receive buffers, disk/CPU, window updates và thời lượng. ZeroWindow là flow control, không phải chứng minh WAN loss.

**Bài 10.** Dòng `[TCP Window Full]` có nghĩa cwnd của sender đã đầy và mạng congested?

*Đáp án:* Không. Đây thường là phân tích liên quan **advertised receive window (rwnd)**; cwnd không có trường trực tiếp trong TCP header. Cần phân biệt giới hạn sender vs receiver.

**Bài 11.** PCAP trên server host hiển thị packet TCP payload 64 KiB khi NIC MTU 1500. Router chắc chắn đã nhận packet IP 64 KiB?

*Đáp án:* Không. Có thể TSO/GSO/GRO/LRO trước/sau offload. Capture tại điểm on-wire đáng tin hoặc kiểm segmentation/driver trước khi quy packet quá MTU.

**Bài 12.** Một stream có 100 nhãn Retransmission. Có thể báo “mạng mất đúng 100 packet” không?

*Đáp án:* Không. Một range có thể phát lại nhiều lần, SPAN có thể duplicate, PCAP thiếu dữ liệu và nhãn là heuristic. Cần định nghĩa chỉ số, tách stream và so sender–receiver capture.

**Bài 13.** SACK block `[3001,5001)` kèm cumulative ACK=2001 nghĩa là sao?

*Đáp án:* Receiver chờ byte 2001 nhưng đã nhận dải byte **3001..5000** và báo cho sender; cumulative ACK không nhảy qua gap, dù receiver có thể buffer dữ liệu phía sau.

**Bài 14.** Server gửi `SEQ=1001`, receiver báo ACK=2001; sau đó Wireshark nhìn thấy sender gửi lại range 1001..2000. Đó có chắc là spurious retransmission không?

*Đáp án:* Chưa chắc sender **đã nhận** ACK trước khi quyết định retransmit; cần xem timestamp và ACK path tại sender. Nếu ACK thực đến sender trước khi retransmit và state phù hợp, spurious là khả năng mạnh hơn.

**Bài 15.** Tại SPAN, một frame xuất hiện hai lần trong khoảng 10 µs; tại sender endpoint chỉ phát một lần. Wireshark SPAN gắn Retransmission. Nên sửa TCP tuning?

*Đáp án:* Không vội. Nghi duplication ở mirror, kiểm ingress/egress span configuration, packet identity và TAP/receiver đối chứng. Lỗi bản ghi không phải lỗi TCP sender.

**Bài 16.** TLS 1.3 handshake chờ, server→client có retransmission và ICMP PTB bị firewall drop. Đây có thể là nguyên nhân gì?

*Đáp án:* Nếu đã chứng minh packet lớn vượt path MTU, router gửi PTB đúng flow, firewall drop và sender retransmit cùng size, đó là **PMTUD black hole** ảnh hưởng TCP/TLS; không coi certificate bị lỗi chỉ từ handshake timeout.

**Bài 17.** Client nhận HTTP 503 từ reverse proxy; một TCP connection khác có vài Dup ACK. Có thể quy HTTP 503 do Dup ACK không?

*Đáp án:* Không có bằng chứng. Cần request ID, đúng stream, timestamp, upstream log và dữ liệu ứng dụng. HTTP 503 có thể từ backend/proxy dù transport connection tới proxy tốt.

**Bài 18.** Trong cùng connection, Wireshark RTT graph tăng đột ngột. Có đủ kết luận latency vật lý tuyến WAN tăng?

*Đáp án:* Chưa. RTT analyzer còn chịu delayed ACK, capture point, host queue, ACK path, reordering và missing capture. Đối chiếu socket/RTT từ endpoint, packet hai chiều, interface counters, app timing.

**Bài 19.** Hai file PCAP từ client và server đều có `tcp.stream == 4`. Chắc chắn cùng connection?

*Đáp án:* Không. Stream index chỉ cục bộ trong từng file; phải ghép 5-tuple, NAT mapping, raw SEQ/ACK, TCP timestamps và thời gian.

**Bài 20.** Capture data từ server có gói `SEQ=2001` ở egress, client không thấy, sau đó retransmission tới client. Đã chứng minh switch X làm rơi gói chưa?

*Đáp án:* Chưa. Chỉ biết packet mất/không được ghi **giữa hai điểm** trong điều kiện capture đủ. Cần đo trước/sau X và counters/log để quy đúng chặng.




## 28. Mẫu biên bản phân tích Wireshark cho một sự cố TCP

### 28.1. Phiếu thu thập dữ liệu

| Trường | Ví dụ mô phỏng — cần thay bằng số liệu thực |
|---|---|
| Ticket/cửa sổ lỗi | INC-TCP-005, 2026-12-08T09:00:00+07:00 tới 09:05 |
| Triệu chứng nghiệp vụ | HTTPS response chậm, user thấy TTFB tăng ở request cụ thể |
| Source | Client C `192.0.2.10:53124`, VLAN20/VPN ghi rõ |
| Destination | `app.lab.test` → `198.51.100.20:443/TCP`, SNI đúng |
| Client/proxy/TLS | Curl/browser version, HTTP/2, TLS 1.3; proxy/direct |
| Điểm bắt gói A | Server NIC egress, 09:00–09:05, clock UTC+7 |
| Điểm bắt gói B | Firewall F ingress/egress, cả hai chiều |
| Điểm bắt gói C | Client NIC ingress, cùng 5-tuple |
| Capture quality | Bắt từ SYN; không có reported drop; kiểm SPAN/offload |
| Stream identification | TCP stream trong **từng PCAP**, 5-tuple và NAT mapping |
| Packet nghi vấn | Server data `SEQ=2001 LEN=1000`, packet gốc |
| Sender observation | Có packet đầu, sau đó phát lại byte range 2001..3000 |
| Receiver observation | Không thấy bản đầu; nhận data sau và gửi ACK=2001 + SACK |
| Firewall observation | F ingress thấy packet gốc, egress không thấy |
| Rule/counter/log | Matched drop trên flow và time, xác nhận với owner |
| Recovery | Retransmission tới client, cumulative ACK lên 5001 |
| Tác động tới ứng dụng | HTTP request ID có response delay tương ứng |
| Giả thuyết đã loại | Chỉ reorder/ACK-loss/capture duplication dựa trên đối chứng |
| Root cause phạm vi đo | Packet data bị drop tại chặng qua F cho flow đã xác nhận |
| Khoảng chưa kiểm | Flow khác/VPN khác/UDP/QUIC, mức ảnh hưởng tổng thể |
| Change được duyệt | Policy đúng thiết kế, ID/owner, thời điểm, rollback |
| Hậu kiểm | Stream lỗi trước đó có ACK progression tốt, app latency hồi phục; đối chứng không suy giảm |

**Đây là mẫu, không phải bằng chứng thực.** Không chép nhận xét “firewall drop” nếu chưa có cả ingress/egress hoặc log/counter đúng flow. Một dòng `TCP Retransmission` là một **quan sát của analyzer**, không được tự điền vào cột nguyên nhân cuối.

### 28.2. Cách viết một kết luận có giới hạn rõ

> Trong capture của server, TCP byte range 2001..3000 đã được gửi lần đầu ở thời điểm T. Capture tại F ingress xác nhận packet cùng flow, nhưng F egress không ghi packet trong cửa sổ có độ tin cậy phù hợp; log F có drop đúng tuple và timestamp. Client không thấy bản đầu, báo ACK=2001 kèm SACK phía sau; server sau đó retransmit range đó, client ACK tiến lên 5001 và HTTP request tiếp tục. Các bằng chứng đa điểm **phù hợp với việc gói data bị loại tại F trong flow đã đo**, thay vì chỉ suy từ nhãn Wireshark. Cần kiểm policy mong đợi, áp change được duyệt rồi kiểm lại luồng lỗi và các nguồn vốn tốt.

**Trường hợp chưa đủ bằng chứng**, cách viết đúng là: “Wireshark thấy ACK lặp và retransmission trên stream 7, nhưng PCAP ở client bắt giữa phiên và chỉ có một phía. Chưa thể phân biệt packet loss, reorder, ACK path hoặc capture loss. Cần capture đồng thời sender/receiver từ SYN và kiểm counter của chặng nghi vấn.”

### 28.3. Các con số nên ghi kèm định nghĩa

- Số **TCP streams đã kiểm** và số stream có ảnh hưởng nghiệp vụ; không chỉ tổng frame warning.
- Số **byte ranges/packet đầu được xác nhận thiếu tại receiver** trong cửa sổ đã kiểm, kèm điều kiện capture.
- Số **lần retransmit quan sát** và các ACK/SACK tương ứng; không gọi đó là loss rate tuyệt đối.
- Latency/TTFB/response time của **request cụ thể**, TCP RTT estimate, tỷ lệ success/error trong cùng cửa sổ.
- Frame drops tại tool, SPAN utilization, NIC/network counters và log firewall/router liên quan.
- Các giới hạn về **clock synchronization, NAT, offload, sample size và chiều traffic**.

Một dòng “retransmission tăng 15%” nếu không có mẫu số, source của số liệu và thời gian đo sẽ khó tái kiểm và dễ dẫn tới sửa sai thiết bị.

## 29. Checklist trước khi kết luận và đóng ca

- [ ] Đã xác định symptom, user impact, request ID, FQDN/IP, port, TCP stream và time window.
- [ ] Đã kiểm DNS/IP/routing, TLS và HTTP bước nào hoạt động, bước nào thực sự lỗi.
- [ ] Đã xác định **capture point**: sender/receiver/firewall/SPAN, direction và network namespace.
- [ ] Đã kiểm bắt từ SYN khi có thể, packet drops của tool, snaplen, offload và SPAN duplication.
- [ ] Đã ghi 5-tuple và NAT/translated tuple; không dùng `tcp.stream` cross-file làm identity.
- [ ] Đã phân biệt **relative SEQ** và **raw SEQ**, SYN/FIN sequence consumption và `tcp.len`.
- [ ] Đã đọc ACK theo **chiều đối diện của data**, tính byte range missing đúng, không nhầm ACK với frame number.
- [ ] Đã xem SACK/DSACK và negotiated options trước khi gắn ý nghĩa cho Dup ACK/spurious.
- [ ] Đã so Retransmission, Fast Retransmission, Out-Of-Order trong timeline, không coi nhãn là root cause.
- [ ] Đã phân biệt RTO/fast recovery ở mức giả thuyết; không quy TCP algorithm chỉ từ Info column.
- [ ] Đã hiểu `Previous segment not captured` và `ACKed unseen segment` có thể do PCAP thiếu dữ liệu.
- [ ] Đã kiểm ZeroWindow, Window Full, Window Update và khả năng receiver bị backpressure.
- [ ] Đã kiểm frame duplication, TSO/GSO/GRO/LRO và checksum offload trước khi kết luận packet-size/duplicate.
- [ ] Khi nghi mất dữ liệu, đã so **sender egress và receiver ingress** cùng byte range, không chỉ một PCAP.
- [ ] Khi nghi mất ACK, đã so **receiver egress và sender ingress** cùng ACK/window/SACK.
- [ ] Khi muốn định vị drop, có cặp ingress/egress ở chặng nghi vấn cùng log/counter/timestamp khớp.
- [ ] Đã kiểm đường ECMP/VPN/NAT/proxy và hai TCP connections nếu có TLS termination.
- [ ] Không dùng nhãn TCP trên flow khác để giải thích HTTP 503/TLS alert ở request hiện tại.
- [ ] Đã đánh giá mức ảnh hưởng nghiệp vụ và mẫu đối chứng, không báo “network loss rate” từ frame warning.
- [ ] Không tắt firewall, sửa MSS/MTU, TCP sysctl hay reload service trước khi có bằng chứng và quyền.
- [ ] Có biên bản nêu **quan sát → suy luận → dữ kiện còn thiếu → nguyên nhân đã chứng minh**, owner/change/rollback.
- [ ] Sau thay đổi được duyệt, đã kiểm lại stream lỗi, ACK progression, TLS/HTTP nghiệp vụ và các nguồn vốn tốt.

### Ghi nhớ

**Retransmission** là sender phát lại một vùng dữ liệu TCP; **Out-Of-Order** là vùng sequence được quan sát không theo trật tự mong đợi; **Duplicate ACK** là phản hồi mà điểm cumulative ACK chưa tiến theo logic receiver. Chúng có thể xuất hiện cùng nhau khi mất dữ liệu, nhưng cũng có thể đến từ **reordering, mất ACK, receiver flow control hoặc vấn đề chất lượng PCAP**. Wireshark giúp nêu dấu hiệu cần kiểm, **không tự định vị nguyên nhân gốc**.

Quy trình đáng tin cậy là **chọn đúng TCP stream → đọc byte range/SEQ/ACK/SACK/window và thời gian → kiểm chất lượng capture → đối chiếu chiều data và ACK giữa sender/receiver → xác định chặng bằng log/counter/capture đa điểm → liên kết với lỗi TCP/TLS/HTTP thật**. Chỉ thay đổi cấu hình sau khi đã có bằng chứng và phê duyệt, rồi xác minh cả flow từng lỗi lẫn đối chứng đang hoạt động.

