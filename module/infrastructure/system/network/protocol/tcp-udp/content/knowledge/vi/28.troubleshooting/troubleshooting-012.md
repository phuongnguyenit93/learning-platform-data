# UDP bị cắt, trùng, đảo thứ tự hoặc mất theo đợt

UDP gửi từng datagram độc lập và không tự bảo đảm delivery, thứ tự hay loại bỏ bản sao. Vì vậy, khi ứng dụng nhận dữ liệu UDP không như mong đợi, cần phân biệt bốn hiện tượng: **datagram bị cắt**, **datagram bị lặp**, **datagram đến sai thứ tự** và **nhiều datagram liên tiếp bị mất theo một đợt**. Bốn hiện tượng này có thể xuất phát từ các tầng khác nhau: ứng dụng dùng buffer nhận quá nhỏ, logic retry, đường truyền nhiều path, queue bị đầy trong một microburst, NIC/kernel không xử lý kịp hoặc IP fragmentation.

Một khoảng trống sequence number không tự nói được packet mất ở đâu. Packet có thể chưa rời sender, bị loại trên mạng, đến NIC nhưng bị kernel drop, vào socket rồi bị ứng dụng bỏ, hoặc chỉ bị thiếu trong file capture. Cần kết hợp sequence number ở tầng ứng dụng, timestamp, counter NIC/kernel/socket và capture ở các điểm phù hợp để xác định vị trí đầu tiên có sai khác.

Sau bài học, bạn có thể:

- Phân biệt application truncation, capture truncation và mất datagram do IP fragmentation.
- Phát hiện datagram trùng bằng message ID/sequence number và thiết kế deduplication an toàn.
- Đo và xử lý packet reordering bằng reorder window, deadline và jitter buffer.
- Nhận biết burst loss, microburst, queue overflow, policer drop và receiver overload.
- Thiết kế header ứng dụng có stream ID, sequence number, payload length và timestamp.
- Đọc counter UDP, NIC, socket và application để khoanh vùng drop.
- Dùng Python, Wireshark, `tcpdump`, `ss`, `ethtool` và công cụ Windows để chẩn đoán.
- Chọn chính sách bỏ packet cũ, chờ reorder, retry hoặc phục hồi dữ liệu theo semantics ứng dụng.

## 1. Bốn triệu chứng cần phân biệt

| Hiện tượng | Dấu hiệu ở ứng dụng | Nguyên nhân có thể |
|---|---|---|
| Truncation (bị cắt) | Một datagram đến nhưng payload ngắn hơn kích thước sender gửi hoặc header báo length không khớp | Buffer `recvfrom()` quá nhỏ, giới hạn message của ứng dụng, IP reassembly failure bị hiểu nhầm, capture snap length |
| Duplication (bị trùng) | Cùng message ID/sequence xuất hiện nhiều lần | Retry sau timeout, packet duplication trên mạng, sender gửi lặp, nhiều đường forward hoặc logic xử lý lặp |
| Reordering (đảo thứ tự) | Sequence đến như 10, 12, 11, 13 | ECMP/multipath, route change, queueing khác nhau, retransmission ở tầng ứng dụng hoặc worker xử lý song song |
| Burst loss (mất theo đợt) | Một dải sequence liên tiếp bị thiếu rồi traffic tiếp tục | Queue overflow/microburst, Wi-Fi interference, policer, NIC/CPU/socket buffer drops, link flap hoặc congestion |

Một datagram bị mất hoàn toàn khác với một datagram bị cắt. Nếu IP fragment không được lắp ráp đầy đủ, toàn bộ UDP datagram thường không được giao lên socket. Nếu ứng dụng gọi `recvfrom()` với buffer nhỏ hơn datagram, datagram có thể đến socket nhưng phần dư bị cắt bỏ. Nếu file capture có snap length nhỏ, chỉ bản ghi capture bị thiếu byte; ứng dụng có thể vẫn nhận đủ dữ liệu.

## 2. Đường đi của UDP và các điểm có thể mất dữ liệu

```text
Ứng dụng sender
   |
   | sendto(datagram)
   v
Socket send buffer
   |
   v
UDP/IP output
   |
   v
NIC TX ring -> link -> switch/router/firewall/NAT
                            |
                            v
                    NIC RX ring / driver
                            |
                            v
                    Kernel receive path
                            |
                            v
                    IP fragment reassembly
                            |
                            v
                    UDP socket receive buffer
                            |
                            v
                    recvfrom()/recvmsg()
                            |
                            v
                    Application queue/worker
                            |
                            v
                    Sequence/reorder/dedup logic
```

Các điểm drop chính:

- Sender không tạo/gửi được datagram do lỗi socket, send buffer hoặc giới hạn kích thước.
- NIC/driver không có descriptor hoặc queue TX/RX bị quá tải.
- Switch/router/firewall/NAT/policer loại packet.
- IP không thể lắp ráp đầy đủ các fragment của một datagram.
- Kernel loại packet do lỗi IP/UDP hoặc resource pressure.
- UDP socket receive buffer đầy vì ứng dụng đọc chậm.
- Application queue đầy hoặc worker bỏ dữ liệu theo policy.
- Ứng dụng parse sai header, reject message hoặc loại sequence như duplicate/stale.

Counter của một tầng không nhất thiết phản ánh drop ở tầng khác. Ví dụ, packet bị switch drop trước NIC không làm `UdpRcvbufErrors` trên receiver tăng. Packet vào socket nhưng bị ứng dụng loại vì queue đầy cũng không nhất thiết làm UDP kernel counter tăng.

## 3. Truncation ở `recvfrom()` và `recvmsg()`

UDP giữ ranh giới datagram. Một lần nhận lấy một datagram; nếu buffer nhận nhỏ hơn datagram, phần dư không được trả ở lần `recvfrom()` tiếp theo như TCP stream. Tùy API và nền tảng, phần dư bị loại và ứng dụng có thể không biết đã xảy ra truncation nếu không dùng API/cờ hỗ trợ.

Ví dụ sender gửi 1.400 byte nhưng receiver gọi:

```python
data, peer = sock.recvfrom(512)
```

Ứng dụng chỉ nhận được tối đa 512 byte trong biến `data`. Phần còn lại của datagram không trở thành datagram thứ hai. Nếu header ứng dụng có trường payload length bằng 1.400, receiver có thể phát hiện độ dài nhận được không khớp.

### Phát hiện truncation với `recvmsg()` trên hệ hỗ trợ

Trên Unix-like systems, Python socket thường cung cấp `recvmsg()`, trả flags có thể chứa `MSG_TRUNC`:

```python
import socket

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind(("127.0.0.1", 50000))

while True:
    data, ancillary, flags, peer = sock.recvmsg(2048)

    if flags & socket.MSG_TRUNC:
        print(f"truncated datagram from {peer}; received buffer is too small")
        continue

    print(f"received {len(data)} bytes from {peer}")
```

Khả năng và chi tiết `MSG_TRUNC` phụ thuộc OS/socket API. Python trên Windows không cung cấp `recvmsg()` theo cách giống Unix ở mọi phiên bản. Trên nền tảng không có API truncation flag, dùng giới hạn datagram đã thỏa thuận, buffer đủ lớn và trường length trong application header; kiểm thử cụ thể trên runtime đang triển khai.

### Buffer nên lớn đến đâu?

Không chọn buffer tùy tiện. Xác định kích thước datagram tối đa mà protocol ứng dụng cho phép và cấp buffer nhận ít nhất bằng kích thước đó. Nếu ứng dụng dùng datagram tối đa 1.200 byte, buffer nhận nên lớn hơn hoặc bằng 1.200 byte, cộng thêm khoảng dự phòng nếu API/protocol có framing ngoài payload. Đồng thời, reject datagram vượt giới hạn đã công bố để tránh tiêu thụ bộ nhớ bất thường.

UDP length field có giới hạn theo IP datagram và UDP header; kích thước tối đa lý thuyết không phải kích thước nên dùng trên Internet. Datagram lớn có nguy cơ IP fragmentation, bị middlebox loại và gây mất toàn bộ message nếu một fragment bị mất.

## 4. Phân biệt truncation ứng dụng với capture truncation

Packet capture có thể lưu ít byte hơn packet thực tế nếu snap length (`snaplen`) được đặt thấp. Khi đó, packet record thường có captured length nhỏ hơn original/wire length. Đây là truncation của file capture, không chứng minh ứng dụng nhận thiếu payload.

| Dấu hiệu | Application truncation | Capture truncation |
|---|---|---|
| Nơi xảy ra | Receive API/socket buffer của ứng dụng | Công cụ capture ghi file |
| Ứng dụng nhận | Payload có thể bị cắt | Có thể vẫn nhận đủ datagram |
| Bằng chứng | `MSG_TRUNC`, length mismatch, receiver log | Captured length nhỏ hơn original length, snaplen limit |
| Khắc phục | Tăng buffer nhận hoặc giới hạn datagram | Tăng snaplen nếu được phép, hoặc capture metadata phù hợp |

Với `tcpdump`, `-s` điều khiển snap length. Với Wireshark, kiểm tra captured length và original length trong packet details hoặc packet bytes. Không chia sẻ PCAP chỉ vì snaplen thấp; phần đầu payload vẫn có thể chứa token, PII hoặc header nhạy cảm.

## 5. IP fragmentation có thể làm mất cả UDP datagram

Nếu UDP datagram vượt MTU trên đường đi, IP có thể phân mảnh packet tùy phiên bản và flags. Receiver phải nhận đủ các fragment cần thiết để lắp ráp IP datagram trước khi UDP có thể xử lý.

- Với IPv4, router có thể phân mảnh packet nếu DF không đặt và điều kiện cho phép; fragment có cùng Identification và fragment offset khác nhau.
- Với IPv6, router không phân mảnh packet thay cho nguồn gửi. Source có thể dùng Fragment header, nhưng ứng dụng thường nên tránh phụ thuộc vào fragmentation.
- Nếu một fragment bị mất hoặc bị firewall loại, toàn bộ IP datagram không thể được lắp ráp và UDP socket không nhận được datagram đó.
- Một datagram lớn có thể cần nhiều fragment; xác suất mất toàn bộ datagram tăng khi chỉ cần một fragment bị mất.

Ví dụ trên Ethernet MTU 1500, IPv4 header 20 byte và UDP header 8 byte cho payload tối đa 1.472 byte trong một IP packet không có options/encapsulation. Với IPv6 header cơ bản 40 byte, UDP payload tối đa tương ứng là 1.452 byte. VPN, tunnel, overlay, extension header và Path MTU thấp hơn làm giới hạn thực tế nhỏ hơn.

Ứng dụng Internet thường nên chọn UDP payload đủ nhỏ để tránh fragmentation trên đường đi. Với dữ liệu lớn, chia ở tầng ứng dụng thành message chunk có ID/index hoặc cân nhắc TCP/QUIC stream.

## 6. Phát hiện datagram trùng

UDP không tự loại bỏ bản sao. Nếu ứng dụng nhận hai datagram có cùng nội dung hoặc cùng sequence number, nó cần xác định đây là hai event hợp lệ giống nhau hay một bản sao của cùng message.

Nguyên nhân phổ biến:

- Sender retry vì không nhận ACK, trong khi request đầu đã đến server nhưng response bị mất/trễ.
- Sender gửi lặp do timer hoặc bug.
- Một packet bị nhân bản ở một thành phần mạng hoặc đường forwarding.
- Ứng dụng đọc lại queue item hoặc xử lý callback nhiều lần.
- Nhiều worker/replica cùng nhận một message từ cơ chế multicast/fan-out.

### Dùng message ID hoặc sequence number

Mỗi message cần một ID duy nhất trong phạm vi stream/session. Receiver lưu ID đã xử lý trong một cửa sổ thời gian hoặc cửa sổ sequence trượt. Nếu ID đã thấy, receiver có thể bỏ bản sao hoặc gửi lại response đã cache mà không thực hiện side effect lần nữa.

Không chỉ hash payload để deduplicate. Hai request hợp lệ khác nhau có thể có payload giống nhau, ví dụ hai heartbeat hoặc hai lệnh đặt cùng giá trị. ID phải đại diện cho lần gửi/message, không chỉ nội dung.

### Idempotency cho thao tác có side effect

Nếu UDP request kích hoạt hành động như tạo đơn hàng, trừ tiền hoặc thay đổi cấu hình, receiver cần idempotency key và lưu kết quả xử lý một cách nhất quán. Khi sender retry cùng request ID, server trả kết quả đã lưu thay vì thực hiện hành động lần nữa.

Dedup cache chỉ lưu trong RAM có thể mất khi process restart. Với thao tác quan trọng, deduplication cần gắn với transaction/database commit hoặc một cơ chế lưu bền vững.

## 7. Reordering: packet đến sai thứ tự

UDP không bảo đảm datagram đến theo thứ tự gửi. Ví dụ sender phát sequence 100, 101, 102, 103 nhưng receiver thấy 100, 102, 103, 101. Sequence 101 có thể bị queue chậm hơn, đi qua path khác hoặc được xử lý ở worker khác.

Nguyên nhân có thể gồm:

- ECMP hoặc multipath khiến packet đi qua các đường có độ trễ khác nhau.
- Route change hoặc failover giữa lúc stream đang hoạt động.
- Queueing delay khác nhau ở switch, Wi-Fi hoặc router.
- NIC RSS phân phối flow/queue và receive processing không đồng đều.
- Ứng dụng dispatch datagram cho nhiều worker; completion order khác arrival order.
- Sender retry một message cũ sau khi message mới đã được gửi.

### Sequence number giúp phát hiện, không tự sắp xếp

Receiver dùng sequence number để nhận biết packet mới, cũ, thiếu hoặc đến sai thứ tự. Muốn khôi phục thứ tự, receiver phải giữ packet đến sớm trong reorder buffer trong một khoảng thời gian rồi phát theo thứ tự mong đợi.

```text
Thứ tự sender:    100  101  102  103  104
Thứ tự receiver:  100  102  103  101  104

Reorder buffer:
  nhận 100 -> phát 100
  nhận 102 -> giữ, chờ 101
  nhận 103 -> giữ, chờ 101
  nhận 101 -> phát 101, 102, 103
  nhận 104 -> phát 104
```

Reorder buffer tạo thêm latency và cần giới hạn bộ nhớ. Nếu packet đến quá muộn sau deadline, ứng dụng phải quyết định bỏ packet cũ, phát gap notification, yêu cầu keyframe/state snapshot hoặc dùng dữ liệu mới nhất.

## 8. Reorder window và sequence number wraparound

Với sequence number 32-bit, số tăng từ 0 đến 2^32 - 1 rồi quay về 0. Không so sánh sequence bằng phép so sánh số nguyên thông thường khi stream có thể vượt điểm wraparound.

Một cách thực dụng là dùng modular arithmetic và giới hạn cửa sổ nhỏ hơn một nửa không gian sequence. Với sequence 32-bit, cửa sổ so sánh cần nhỏ hơn 2^31 để phân biệt trước/sau một cách không mơ hồ.

Trong thiết kế production, nên định nghĩa rõ:

- Sequence number tăng theo message hay theo byte.
- Phạm vi reset sequence: process, session hay stream.
- Cách phân biệt stream mới với packet cũ còn trôi trên mạng.
- Kích thước reorder window tối đa.
- Timeout giữ packet out-of-order.
- Hành vi khi nhận packet ngoài cửa sổ.

Có thể thêm stream ID hoặc session epoch/random nonce để tránh packet cũ từ session trước bị hiểu nhầm là dữ liệu hiện tại.

## 9. Burst loss: mất nhiều datagram liên tiếp

Burst loss là một khoảng thời gian có nhiều datagram liên tiếp bị mất, thường xuất hiện thành một dải sequence bị thiếu. Nó khác với random loss rải rác.

Ví dụ:

```text
Sender sequence:    200 201 202 203 204 205 206 207 208 209
Receiver sequence:  200 201 202             207 208 209
Missing range:                  203-206
```

Burst loss có thể gây tác động lớn đến video/audio realtime, game state, telemetry và giao thức request/response. Một burst ngắn có thể làm mất nhiều frame hoặc một cụm state update; ứng dụng cần biết dữ liệu có thể bỏ qua hay phải phục hồi.

### Nguyên nhân thường gặp

- **Microburst:** nhiều packet đến trong khoảng rất ngắn, vượt khả năng queue dù tốc độ trung bình theo giây không cao.
- **Queue overflow:** switch egress queue, router, NIC ring, kernel backlog hoặc socket receive buffer đầy.
- **Policer/rate limit:** thiết bị loại packet khi traffic vượt token bucket/rate profile.
- **Wi-Fi interference/retry limit:** nhiễu hoặc chất lượng radio giảm khiến frame không được truyền thành công sau số lần retry cho phép.
- **Congestion:** đường truyền hoặc uplink bị bão hòa.
- **CPU scheduling/softirq pressure:** host không xử lý packet kịp trong một khoảng thời gian.
- **Link flap hoặc failover:** thay đổi đường truyền làm packet mất trong thời gian hội tụ.
- **Fragment loss:** mất một fragment khiến cả datagram lớn không được giao lên UDP.
- **Receiver pause/GC/worker stall:** ứng dụng ngừng đọc socket trong một khoảng thời gian và receive queue đầy.

### Vì sao average bandwidth có thể đánh lừa?

Một interface có throughput trung bình thấp vẫn có thể nhận microburst lớn. Ví dụ, traffic trung bình 100 Mbit/s có thể đến thành burst 1 Gbit/s trong vài mili giây. Queue nhỏ có thể đầy trước khi tốc độ trung bình theo giây phản ánh vấn đề.

Do đó, đo packet rate, queue drops và latency ở độ phân giải đủ cao. Một biểu đồ trung bình 1 phút có thể che mất burst 2 ms.

## 10. Thiết kế application header để chẩn đoán

Một UDP application protocol nên có header giúp receiver phát hiện thiếu, trùng, đảo thứ tự và truncation.

Ví dụ trường:

| Trường | Kích thước ví dụ | Mục đích |
|---|---:|---|
| Version | 1 byte | Phiên bản protocol |
| Message type | 1 byte | Data, ACK, heartbeat, parity hoặc control |
| Stream ID | 4 byte | Phân biệt luồng/phiên |
| Sequence | 4 byte | Nhận diện thứ tự và gap |
| Message ID | 8 byte | Deduplicate request/event |
| Sender timestamp | 8 byte | Đo thời gian hoặc jitter nếu clock semantics rõ |
| Payload length | 2 byte | Phát hiện length mismatch/truncation |
| Payload | Biến đổi | Nội dung ứng dụng |

Các trường nhiều byte cần quy định byte order (thường network byte order/big-endian). Timestamp 64-bit cần định nghĩa epoch/unit rõ ràng. Không dùng timestamp wall-clock của hai host để đo one-way delay nếu chưa đồng bộ clock đủ chính xác; dùng monotonic clock để đo duration nội bộ sender/receiver.

Ví dụ encoder/decoder tối giản:

```python
import struct

HEADER = struct.Struct("!BBIIQQH")
VERSION = 1
MAX_PAYLOAD = 1200


def encode(stream_id: int, sequence: int, message_id: int,
           timestamp_ns: int, payload: bytes) -> bytes:
    if len(payload) > MAX_PAYLOAD:
        raise ValueError("payload exceeds protocol limit")

    header = HEADER.pack(
        VERSION,
        1,  # message type: data
        stream_id,
        sequence,
        message_id,
        timestamp_ns,
        len(payload),
    )
    return header + payload


def decode(datagram: bytes):
    if len(datagram) < HEADER.size:
        raise ValueError("truncated application header")

    version, kind, stream_id, sequence, message_id, timestamp_ns, length = (
        HEADER.unpack_from(datagram)
    )

    if version != VERSION:
        raise ValueError("unsupported protocol version")
    if length > MAX_PAYLOAD:
        raise ValueError("payload length exceeds limit")
    if len(datagram) != HEADER.size + length:
        raise ValueError("datagram length mismatch or truncation")

    return {
        "kind": kind,
        "stream_id": stream_id,
        "sequence": sequence,
        "message_id": message_id,
        "timestamp_ns": timestamp_ns,
        "payload": datagram[HEADER.size:],
    }
```

Ví dụ không có checksum ứng dụng hoặc xác thực. UDP checksum phát hiện một số lỗi truyền ngẫu nhiên nhưng không thay thế MAC/chữ ký. Nếu dữ liệu cần bảo vệ chống sửa đổi hoặc giả mạo, dùng cơ chế xác thực mật mã phù hợp như DTLS hoặc protocol bảo mật đã được kiểm chứng.

## 11. Phát hiện gap, duplicate và reorder ở receiver

Receiver có thể theo dõi sequence theo từng stream:

- Sequence bằng giá trị mong đợi: nhận đúng thứ tự, tăng expected sequence.
- Sequence lớn hơn expected nhưng còn trong reorder window: giữ trong buffer, ghi nhận gap tạm thời.
- Sequence nhỏ hơn expected hoặc ID đã thấy: có thể là duplicate hoặc packet đến muộn.
- Sequence vượt xa cửa sổ: có thể là stream reset, packet stale hoặc mất một khoảng lớn; kiểm tra epoch/session.

Không nên đánh dấu packet mất ngay khi thấy một gap nhỏ. Packet bị đảo thứ tự có thể đến sau vài mili giây. Dùng reorder timeout/deadline để quyết định khi nào gap được coi là mất.

### Pseudocode reorder buffer

```text
expected = initial_sequence
pending = map(sequence -> datagram)
deadline = configured_reorder_wait

on_datagram(packet):
    if packet.stream_id != current_stream:
        validate_and_start_new_stream_if_allowed()

    if packet.sequence is already delivered or pending:
        count_duplicate()
        return

    if packet.sequence == expected:
        deliver(packet)
        expected += 1
        while pending contains expected:
            deliver(pending.remove(expected))
            expected += 1
        return

    if packet.sequence is ahead and within window:
        pending[packet.sequence] = packet
        start_or_keep_gap_deadline()
        return

    count_late_or_out_of_window()

on_gap_deadline:
    declare_missing_range(expected, first_pending_sequence - 1)
    apply_application_policy()
```

Đây là logic khái niệm; triển khai thật cần modular sequence comparison, memory limit, timer per stream và cách xử lý wraparound. Không dùng một timer/thread riêng cho mỗi packet; dùng timer wheel/event loop hoặc deadline scheduling phù hợp.

## 12. Deduplication và retry

Một request UDP có thể đến server, server xử lý xong nhưng ACK bị mất. Sender timeout và retry. Server nhận request lần hai. Nếu không deduplicate, side effect có thể chạy hai lần.

Một protocol request/response nên có:

1. Request ID duy nhất trong phạm vi client/session.
2. ACK/response chứa cùng Request ID.
3. Timeout và retry budget ở sender.
4. Exponential backoff có jitter.
5. Deduplication cache hoặc idempotency record ở receiver.
6. Thời gian lưu dedup record lớn hơn cửa sổ retry tối đa.
7. Quy tắc trả lại response đã cache khi nhận request trùng.

Không retry liên tục theo một timer cố định ở mọi client. Khi server quá tải hoặc mạng congested, synchronized retries có thể tạo retry storm và làm burst loss nặng hơn.

### Duplicate không nhất thiết là lỗi mạng

Nếu ứng dụng retry theo semantics at-least-once, duplicate là kết quả có thể dự đoán. Điều cần bảo đảm là server không thực hiện side effect lặp ngoài ý muốn. Với telemetry hoặc realtime state, duplicate có thể chỉ cần bỏ qua theo sequence; với giao dịch, cần idempotency bền vững.

## 13. Reorder buffer, jitter buffer và deadline

Reorder buffer giữ datagram đến sai thứ tự trong một khoảng ngắn. Jitter buffer thường dùng trong audio/video realtime để hấp thụ biến động delay và phát dữ liệu theo nhịp đều. Hai khái niệm có thể dùng chung cơ chế lưu tạm nhưng mục tiêu ứng dụng khác nhau.

Thiết kế cần chọn:

- **Maximum reorder window:** số packet tối đa giữ chờ.
- **Maximum wait:** thời gian tối đa chờ packet bị thiếu.
- **Playback/processing deadline:** thời điểm packet không còn hữu ích.
- **Late packet policy:** bỏ, ghi nhận hoặc dùng để cập nhật state nếu vẫn có ích.
- **Memory cap:** tổng byte tối đa giữ cho mọi stream.
- **Per-client fairness:** một stream không chiếm toàn bộ buffer của các stream khác.

Với video frame phụ thuộc nhau, mất keyframe có thể cần yêu cầu keyframe mới. Với game state, packet mới có thể thay thế snapshot cũ. Với telemetry, có thể giữ sequence gap để phân tích nhưng không cần chờ vô hạn.

## 14. Đo burst loss, jitter và reordering

Các metric nên được theo dõi theo stream/client và theo cửa sổ thời gian:

| Metric | Ý nghĩa |
|---|---|
| Expected datagrams | Số sequence dự kiến trong một khoảng |
| Received datagrams | Số datagram hợp lệ nhận được |
| Missing sequence count | Số sequence chưa đến sau reorder deadline |
| Duplicate count | Số message ID/sequence đã thấy trước đó |
| Reordered count | Số datagram đến sau sequence lớn hơn |
| Late arrival count | Datagrams đến sau deadline hoặc sau khi gap đã được chốt |
| Truncated count | Datagrams có truncation flag hoặc length mismatch |
| Burst length | Số sequence liên tiếp bị thiếu trong một gap |
| Inter-arrival time | Khoảng thời gian giữa hai datagram đến liên tiếp |
| Jitter | Biến động của inter-arrival delay theo định nghĩa metric |
| Socket drop counter | Datagram bị kernel/socket loại do resource pressure |
| Application queue drops | Datagram đã nhận nhưng bị app queue loại |

### Tính loss theo sequence

Với một stream có sequence liên tục, có thể ước lượng:

\[
\text{loss ratio} = \frac{N_{missing}}{N_{expected}} \times 100\%
\]

Chỉ tính missing sau khi hết reorder window/deadline; nếu tính ngay khi thấy gap, reordering sẽ bị đếm nhầm thành loss. Xử lý wraparound và stream reset trước khi tính.

### Burst length

Nếu các sequence thiếu liên tiếp là 203, 204, 205, 206 thì burst length bằng 4. Theo dõi histogram burst length để phân biệt loss đơn lẻ với burst dài. Hai mạng có cùng loss ratio 1% có thể có trải nghiệm rất khác nếu một mạng mất rải rác và mạng kia mất theo cụm.

### Jitter và clock

Inter-arrival jitter ở receiver có thể tính từ timestamp receiver monotonic giữa các packet. Đo one-way delay giữa hai host cần clock đồng bộ đủ chính xác (PTP/NTP với sai số đã biết) và hiểu timestamp point. Không lấy `time.time()` ở hai host rồi coi hiệu số là one-way network delay nếu clock skew chưa được kiểm soát.

## 15. Chẩn đoán microburst và queue overflow

Microburst có thể làm queue đầy dù average throughput thấp. Các dấu hiệu:

- NIC/driver RX missed/no-buffer counter tăng theo đợt.
- Switch egress queue drop hoặc buffer discard tăng.
- Packet gap tập trung trong một cửa sổ rất ngắn.
- Loss xảy ra khi nhiều flow cùng burst, backup hoặc batch job chạy.
- Throughput trung bình thấp nhưng packet rate đỉnh cao.

Kiểm tra:

- Switch/router queue counters, interface discards và policer counters.
- NIC ring size và per-queue driver statistics.
- CPU/softirq và RSS queue distribution.
- Socket receive buffer và application receive loop.
- `tc -s qdisc` trên Linux nếu nghi TX queue/qdisc.
- QoS/shaping/policing profile trên thiết bị mạng.

Không tăng tất cả queue cùng lúc. Xác định queue đầu tiên drop, sau đó điều chỉnh capacity, rate hoặc scheduling ở đúng lớp. Queue lớn hơn có thể hấp thụ burst nhưng tăng latency và memory.

## 16. Wi-Fi và burst loss

UDP realtime qua Wi-Fi có thể gặp loss burst khi radio nhiễu, client di chuyển, signal giảm, retransmission ở 802.11 vượt giới hạn hoặc airtime bị chiếm dụng. IP/UDP sender không nhìn thấy mọi lần MAC retry; chỉ thấy datagram đến trễ hoặc không đến.

Các dấu hiệu hữu ích:

- Loss tăng khi RSSI/SNR giảm hoặc client di chuyển.
- Burst loss trùng thời điểm roaming giữa access point.
- Retry rate hoặc channel utilization tăng.
- Nhiều client cùng mất packet trên một AP/channel.
- Wired capture tại AP uplink khác với packet counter ở wireless station.

Đối chiếu wireless controller/AP statistics, client radio metrics, channel utilization và capture ở cả wireless side lẫn wired uplink nếu thiết bị hỗ trợ. Một capture chỉ ở server không thể phân biệt chính xác radio loss với drop trên đường sau AP.

## 17. Policer, rate limit và NAT/firewall

Thiết bị mạng có thể áp policer hoặc rate limit theo interface, source, destination, protocol hoặc class. Khi traffic vượt profile, packet có thể bị drop thay vì xếp hàng. Burst lớn có thể vượt token bucket dù average rate trong khoảng dài vẫn thấp.

Với UDP, sender thường không nhận được tín hiệu transport tự động cho packet bị policer loại. Nếu protocol có sequence number, receiver có thể phát hiện gap; nhưng để xác định policer, cần counter ở thiết bị hoặc so sánh capture hai phía.

NAT/firewall có thể loại datagram khi:

- UDP pseudo-session hết idle timeout.
- Conntrack table đầy hoặc entry bị evict.
- Fragment không được xử lý bởi policy/state table.
- ACL/security policy chặn source/destination/port.
- Rate limit hoặc anti-DDoS policy kích hoạt.

Kiểm tra flow table, drop reason, UDP timeout và counter của thiết bị. Không giả định datagram bị mất là do sender/receiver code nếu host counters không tăng nhưng capture ở hai phía middlebox khác nhau.

## 18. Linux: công cụ và counter cần kiểm tra

### Interface và NIC

```bash
ip -s link show dev eth0
sudo ethtool -S eth0
sudo ethtool -g eth0
sudo ethtool -l eth0
```

- `ip -s link`: RX/TX packets, errors và dropped ở mức interface.
- `ethtool -S`: driver/NIC counters, gồm queue-specific stats nếu có.
- `ethtool -g`: RX/TX ring settings.
- `ethtool -l`: channel/queue count nếu driver hỗ trợ.

Counter driver không thống nhất giữa NIC. Tra cứu tên counter theo driver đang dùng và đo delta.

### UDP protocol và socket

```bash
nstat -az | grep -E 'Udp|IpReasm|IpInDiscards'
netstat -su
cat /proc/net/snmp
sudo ss -uanmp
```

Các manh mối:

- `UdpRcvbufErrors` tăng: receive buffer pressure có thể đang làm drop datagram.
- `UdpNoPorts` tăng: datagram đến port không có socket nhận phù hợp.
- `IpReasmFails` tăng: IPv4 fragment reassembly failure.
- `ss -m`: xem socket memory; `Recv-Q` giúp nhận biết dữ liệu chờ ứng dụng đọc tùy socket/tool.

Các counter là tổng theo phạm vi kernel/network namespace và không nhất thiết gắn với một socket cụ thể. Đối chiếu PID/port và application metrics.

### Kernel backlog, CPU và queue

```bash
cat /proc/net/softnet_stat
cat /proc/interrupts
cat /proc/softirqs
tc -s qdisc show dev eth0
```

So sánh counter theo CPU và thời gian. Qdisc stats phản ánh TX queue; softnet stats phản ánh receive processing. Không nhầm hai hướng.

### Packet capture

```bash
sudo tcpdump -ni eth0 -nn -s 0 -w udp-test.pcap 'udp and port 50000'
```

`-s 0` yêu cầu capture đầy đủ packet theo khả năng công cụ/interface; file có thể chứa payload nhạy cảm và tăng nhanh. Chỉ dùng trên traffic lab/được phép, giới hạn thời gian và dung lượng, rồi bảo vệ PCAP. Nếu chỉ cần metadata, cân nhắc snaplen nhỏ nhưng nhớ snaplen không phải redaction.

## 19. Windows: adapter, UDP và packet monitor

PowerShell:

```powershell
Get-NetAdapterStatistics -Name "Ethernet"
Get-NetUDPStatistics | Format-List *
Get-NetUDPEndpoint
```

Kiểm tra các trường received errors/discards trên adapter và UDP receive errors/datagrams. Tên property có thể khác theo Windows build và driver; xem toàn bộ output trước khi viết script giám sát.

PktMon có thể hỗ trợ theo dõi packet qua các component trong host và thống kê drop reason trên các bản Windows tương ứng:

```powershell
pktmon help
pktmon counters
```

Đọc trợ giúp `pktmon help start`, `pktmon help filter` và `pktmon help etl2pcap` trước khi capture vì cú pháp thay đổi theo phiên bản. Wireshark có thể phân tích PCAPNG sau khi export. Capture trên host vẫn không cho thấy packet bị drop ở switch/router bên ngoài host.

## 20. Wireshark: phát hiện truncation, duplicate, reorder và gap

Các display filter hữu ích:

| Filter | Mục đích |
|---|---|
| `udp` | Tất cả UDP datagram |
| `udp.port == 50000` | Packet có source hoặc destination port 50000 |
| `udp.length < 8` | Giá trị UDP Length nhỏ hơn header tối thiểu nếu packet decode được |
| `ip.flags.mf == 1` | IPv4 fragment có More Fragments flag |
| `ip.frag_offset > 0` | IPv4 fragment không phải fragment đầu |
| `icmp.type == 3` | ICMP Destination Unreachable trên IPv4 |
| `icmpv6.type == 2` | ICMPv6 Packet Too Big |

Wireshark không tự biết sequence number của application protocol tùy chỉnh nếu chưa có dissector. Dùng Decode As hoặc custom dissector nếu phù hợp, hoặc xuất payload fields theo định dạng đã biết.

### So sánh capture ở hai đầu

1. Bắt gói tại sender trước khi packet rời host.
2. Bắt gói tại receiver trên interface nhận.
3. Dùng stream ID/sequence number để đối chiếu datagram, không chỉ dựa vào timestamp.
4. Nếu sender có sequence nhưng receiver thiếu, capture ở giữa đường hoặc counter switch/LB để thu hẹp đoạn mất.
5. Nếu receiver capture thấy datagram nhưng ứng dụng không ghi nhận, kiểm tra socket buffer, receive API, truncation và app queue.
6. Nếu receiver ghi nhận datagram nhưng handler không xử lý, kiểm tra validation, deduplication, reorder timeout và worker errors.

Đồng bộ clock giúp so sánh timestamp nhưng sequence number là bằng chứng ổn định hơn để xác định missing/reorder. Capture có thể bị drop bởi chính công cụ; kiểm tra capture drop statistics trước khi kết luận packet mất trên mạng.

## 21. Ví dụ receiver ghi nhận sequence gap và duplicate

Ví dụ sau minh họa receiver UDP đơn giản với header `sequence` 32-bit và `message_id` 64-bit. Nó ghi nhận duplicate, gap và packet đến muộn. Đây là mã lab để hiểu logic; production cần xử lý wraparound, stream ID, giới hạn dedup window và concurrency.

```python
import socket
import struct
import time

HEADER = struct.Struct("!IQH")  # sequence, message_id, payload_length
MAX_DATAGRAM = 1200
HOST = "127.0.0.1"
PORT = 50000

seen_ids = set()
expected_sequence = None
late_count = 0
duplicate_count = 0
gap_count = 0


def main() -> None:
    global expected_sequence, late_count, duplicate_count, gap_count

    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind((HOST, PORT))
        print(f"listening on {HOST}:{PORT}")

        while True:
            data, peer = sock.recvfrom(MAX_DATAGRAM)
            received_at = time.monotonic()

            if len(data) < HEADER.size:
                print("drop: shorter than application header", peer)
                continue

            sequence, message_id, payload_length = HEADER.unpack_from(data)
            payload = data[HEADER.size:]

            if payload_length != len(payload):
                print("drop: payload length mismatch", peer, sequence)
                continue

            if message_id in seen_ids:
                duplicate_count += 1
                print("duplicate", sequence, message_id, peer)
                continue

            seen_ids.add(message_id)

            if expected_sequence is None:
                expected_sequence = sequence + 1
            elif sequence == expected_sequence:
                expected_sequence += 1
            elif sequence > expected_sequence:
                missing = sequence - expected_sequence
                gap_count += missing
                print("gap", expected_sequence, "..", sequence - 1)
                expected_sequence = sequence + 1
            else:
                late_count += 1
                print("late or reordered", sequence, "expected", expected_sequence)

            print("received", sequence, len(payload), "at", received_at)


if __name__ == "__main__":
    main()
```

Giới hạn của ví dụ:

- `seen_ids` tăng vô hạn; production phải dùng bounded cache/window có expiry.
- So sánh `sequence > expected_sequence` không xử lý wraparound 32-bit.
- Ví dụ đánh dấu gap ngay khi thấy sequence lớn hơn; production nên chờ reorder deadline trước khi kết luận mất.
- `received_at` là monotonic timestamp local, chỉ dùng so sánh trong cùng process/host.
- Không có xác thực message; production cần kiểm tra peer/protocol và bảo vệ chống giả mạo/replay.

## 22. Phục hồi theo loại ứng dụng

Không phải mọi UDP loss đều cần retransmission. Chính sách phụ thuộc ý nghĩa dữ liệu và deadline.

| Ứng dụng | Truncation | Duplicate | Reordering | Burst loss |
|---|---|---|---|---|
| Audio realtime | Reject frame lỗi, dùng PLC/FEC nếu có | Bỏ theo sequence/timestamp | Jitter buffer ngắn | Concealment/FEC, điều chỉnh bitrate |
| Video realtime | Reject datagram/frame không đủ | Deduplicate theo frame/packet ID | Reorder trong deadline | Request keyframe, FEC hoặc giảm bitrate |
| Game state | Reject payload sai length | Bỏ update đã xử lý | Bỏ state cũ, ưu tiên snapshot mới | State resync/snapshot mới |
| Telemetry | Ghi invalid message counter | Deduplicate theo event ID | Có thể reorder khi tổng hợp theo timestamp | Buffer/batch có giới hạn hoặc chấp nhận gap |
| Request/response quan trọng | Reject request không đầy đủ | Idempotency key và cached response | Ghép response theo request ID | ACK/retry có giới hạn, backoff và dedup bền vững |

### Chọn bỏ hay chờ?

- Nếu dữ liệu có deadline ngắn, packet đến sau deadline thường không còn giá trị; bỏ packet cũ.
- Nếu thứ tự là bắt buộc, dùng reorder buffer có giới hạn và thông báo gap sau timeout.
- Nếu một packet mất làm cả message không thể dùng, cân nhắc FEC hoặc retransmit có chọn lọc.
- Nếu message là giao dịch, không dựa vào UDP best-effort đơn thuần; thiết kế reliability/idempotency hoặc chọn transport phù hợp.

## 23. Rate control và giảm burst loss

Sender UDP cần kiểm soát tốc độ. Không gửi burst lớn hơn khả năng queue của đường truyền hoặc receiver.

Biện pháp:

- Pace packet đều thay vì gửi hàng loạt trong một vòng lặp.
- Giới hạn packet rate và bitrate.
- Dùng congestion control phù hợp với loại traffic và môi trường.
- Giảm bitrate khi loss/jitter tăng.
- Thêm random jitter vào heartbeat/retry để tránh đồng bộ nhiều client.
- Giới hạn retry budget và exponential backoff.
- Phân loại traffic theo QoS nếu mạng được quản trị và policy cho phép.
- Giữ datagram nhỏ để giảm IP fragmentation.
- Dùng queue có giới hạn và drop policy theo deadline.

UDP không có TCP congestion control tự động. Ứng dụng gửi quá nhanh có thể gây hại cho các flow khác và làm chính traffic của nó bị drop nhiều hơn.

## 24. Quy trình troubleshooting từ đầu đến cuối

Khi người dùng báo UDP bị cắt, trùng, đảo thứ tự hoặc mất theo đợt, làm theo trình tự:

1. **Xác nhận semantics:** xác định message ID, sequence, stream ID, payload length và datagram size dự kiến.
2. **Phân loại hiện tượng:** truncation, duplicate, reorder hay burst loss; một message có thể gặp nhiều hiện tượng.
3. **Kiểm tra sender:** log số byte `sendto()` trả về, sequence được tạo và lỗi send buffer.
4. **Kiểm tra receiver API:** buffer size, `MSG_TRUNC` nếu có, length validation và socket timeout.
5. **Kiểm tra IP fragmentation/PMTU:** UDP datagram size, IPv4 fragments, ICMP Fragmentation Needed/IPv6 Packet Too Big và tunnel overhead.
6. **Kiểm tra NIC/driver:** RX missed/no-buffer, per-queue drops, ring size và link errors.
7. **Kiểm tra kernel/socket:** softnet drops, `UdpRcvbufErrors`, `Recv-Q`, socket memory và namespace.
8. **Kiểm tra ứng dụng:** receive loop, worker queue, processing latency, duplicate cache và reorder timeout.
9. **Kiểm tra mạng giữa hai đầu:** switch queue/policer, Wi-Fi retries, firewall/NAT timeout và route changes.
10. **Đối chiếu capture:** capture sender/receiver/middlebox theo sequence, kiểm tra capture drops và snaplen.
11. **Đo theo thời gian:** loss ratio, burst length, inter-arrival jitter, duplicate/reorder rate và counter deltas.
12. **Thay đổi một yếu tố:** buffer, pacing, MTU, queue hoặc timeout; lặp lại cùng workload và so sánh.

Không tăng buffer, thay MTU và thay retry timer cùng lúc. Nếu kết quả thay đổi, bạn sẽ không biết yếu tố nào giải quyết vấn đề hoặc tạo regression.

## 25. Những nhầm lẫn thường gặp

- **“UDP datagram bị cắt thì phần còn lại sẽ đến trong lần recv tiếp theo.”** Không. Phần dư của datagram bị cắt không trở thành datagram mới.
- **“Capture có captured length ngắn chứng minh ứng dụng nhận thiếu.”** Không. Snaplen có thể chỉ làm file capture thiếu byte.
- **“IP fragment mất một mảnh chỉ làm payload thiếu một phần.”** Thông thường không. IP không thể lắp ráp datagram đầy đủ nên toàn bộ UDP datagram bị loại.
- **“UDP đảm bảo packet đến theo thứ tự gửi.”** Không. Cần sequence number và reorder policy ở ứng dụng nếu thứ tự quan trọng.
- **“Packet giống payload là duplicate.”** Không nhất thiết. Hai event khác nhau có thể có cùng payload; dùng message ID.
- **“Retry là luôn an toàn.”** Không. Retry có thể thực hiện side effect hai lần nếu server không deduplicate/idempotent.
- **“Sequence gap ngay lập tức nghĩa packet mất.”** Không. Packet có thể đến muộn; chờ reorder deadline trước khi chốt loss.
- **“Loss ratio thấp nghĩa trải nghiệm luôn tốt.”** Không. Burst loss có thể gây hỏng cả cụm frame hoặc state dù tỷ lệ tổng thấp.
- **“Throughput trung bình thấp thì không thể có microburst.”** Không. Burst ngắn có thể vượt queue capacity dù average thấp.
- **“Tăng `SO_RCVBUF` giải quyết mọi burst loss.”** Không. Drop có thể ở NIC, kernel backlog, switch hoặc application queue; buffer lớn cũng không sửa overload kéo dài.
- **“UDP checksum xác thực sender.”** Không. Checksum phát hiện một số lỗi ngẫu nhiên, không chống giả mạo/replay.
- **“Một capture ở receiver đủ tìm vị trí mất.”** Không. Cần đối chiếu sender, receiver và điểm giữa đường nếu có thể.
- **“UDP connect() tạo connection tin cậy.”** Không. Nó chỉ đặt peer mặc định ở socket API/kernel.

## 26. Bài thực hành

1. **Tái hiện truncation:** gửi datagram 1.000 byte và nhận bằng buffer 256 byte. So sánh kết quả `recvfrom()` với `recvmsg()`/`MSG_TRUNC` trên Linux. Xác nhận phần dư không xuất hiện ở lần nhận tiếp theo.
2. **Tái hiện capture truncation:** bắt packet lab với snaplen thấp rồi so sánh captured length/original length. Kiểm tra ứng dụng có nhận đủ payload hay không.
3. **Tạo duplicate:** sender gửi hai datagram cùng message ID. Xây dựng receiver deduplicate và xác nhận handler chỉ chạy một lần.
4. **Tạo reorder:** gửi sequence 10, 12, 11, 13. Ghi nhận arrival order và thử reorder buffer với deadline ngắn.
5. **Thử sequence wraparound:** mô phỏng sequence gần `0xffffffff` rồi quay về 0. Viết modular comparison và kiểm tra cửa sổ nhỏ hơn nửa không gian sequence.
6. **Mô phỏng burst loss:** dùng môi trường lab hoặc network emulator được phép để drop một dải packet. Đo burst length, loss ratio và thời gian phục hồi.
7. **Quan sát socket drop:** chạy UDP receiver xử lý chậm có kiểm soát, gửi datagram ở rate thấp tăng dần và theo dõi `UdpRcvbufErrors`, `ss -m` cùng application queue drops.
8. **Kiểm tra fragmentation:** dùng datagram vượt MTU trong lab và capture IPv4 fragments/IPv6 behavior. Sau đó giảm payload để tránh fragmentation và so sánh loss.
9. **So sánh hai điểm capture:** bắt cùng flow tại sender và receiver; dùng stream ID/sequence để đối chiếu, không chỉ đếm packet.
10. **Kiểm tra retry/idempotency:** làm response ACK bị bỏ trong lab, cho sender retry cùng request ID và xác nhận server trả cached result thay vì thực hiện side effect lần hai.

Chỉ thử nghiệm trên máy và mạng bạn kiểm soát. Dùng payload nhỏ, giới hạn packet rate, timeout và số lần retry; không tạo burst hoặc packet flood trên mạng sản xuất.

## 27. Kiểm tra mức độ nắm vững

Trước khi kết thúc chủ đề này, hãy tự trả lời:

- [ ] Truncation ở `recvfrom()` khác capture truncation như thế nào?
- [ ] Vì sao `recvmsg()`/`MSG_TRUNC` hữu ích trên nền tảng hỗ trợ?
- [ ] Mất một IP fragment ảnh hưởng UDP datagram ra sao?
- [ ] Vì sao nên giới hạn UDP payload theo Path MTU?
- [ ] Dùng message ID khác sequence number để giải quyết vấn đề gì?
- [ ] Vì sao retry có thể tạo duplicate dù mạng không nhân bản packet?
- [ ] Deduplication và idempotency cần phối hợp ra sao?
- [ ] Reorder window và deadline quyết định lúc nào gap được coi là loss như thế nào?
- [ ] Sequence number wraparound cần được xử lý ra sao?
- [ ] Burst loss khác random loss ở tác động và metric nào?
- [ ] Microburst có thể xảy ra dù average bandwidth thấp như thế nào?
- [ ] Counter nào gợi ý NIC, kernel backlog, UDP socket hoặc application queue drop?
- [ ] Vì sao capture sender/receiver cần đối chiếu theo sequence và capture drop stats?
- [ ] Khi nào nên bỏ packet cũ, chờ reorder, retry hoặc yêu cầu snapshot mới?

Bạn đã nắm vững chủ đề khi có thể phân loại chính xác một datagram thiếu byte, lặp, đến sai thứ tự hoặc mất theo cụm; đưa ra bằng chứng ở đúng tầng; và chọn cách phục hồi phù hợp với deadline cùng semantics của ứng dụng.

## Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| Datagram truncation | Một datagram được giao vào buffer nhỏ hơn kích thước datagram nên payload bị cắt ở API nhận |
| Capture truncation | File capture lưu ít byte hơn packet gốc do snap length hoặc giới hạn capture |
| IP fragmentation | Chia IP packet thành fragment; thiếu fragment có thể khiến toàn datagram không được lắp ráp |
| Duplicate | Cùng một message/event được nhận nhiều lần theo ID hoặc sequence |
| Deduplication | Phát hiện và loại bỏ hoặc trả lại kết quả cho message đã xử lý |
| Reordering | Datagram đến khác thứ tự gửi |
| Reorder buffer | Bộ đệm giữ datagram đến sớm trong khi chờ sequence còn thiếu |
| Reorder window | Phạm vi sequence hoặc số packet được phép giữ để sắp xếp lại |
| Burst loss | Nhiều datagram liên tiếp bị mất trong một khoảng thời gian |
| Microburst | Burst traffic rất ngắn có tốc độ tức thời cao hơn khả năng queue xử lý |
| Sequence number | Số thứ tự ứng dụng dùng để phát hiện gap, reorder và packet cũ |
| Message ID | Định danh một message/request để ghép phản hồi và deduplicate |
| Idempotency key | Khóa giúp server nhận biết retry của cùng một thao tác nghiệp vụ |
| Jitter buffer | Bộ đệm hấp thụ biến động thời gian đến, thường dùng cho media realtime |
| Inter-arrival time | Khoảng thời gian giữa hai datagram liên tiếp được nhận |
| Path MTU | Kích thước packet tối đa phù hợp trên toàn đường truyền |
| `MSG_TRUNC` | Cờ báo truncation trong một số API nhận message như `recvmsg()` |
| `UdpRcvbufErrors` | Counter Linux liên quan datagram bị drop do receive buffer không đủ |
| `IpReasmFails` | Counter liên quan thất bại lắp ráp IPv4 fragments |
