# Forward Error Correction và đánh đổi dung lượng

UDP gửi datagram độc lập và không tự truyền lại khi packet bị mất. Với một số ứng dụng thời gian thực, chờ sender nhận timeout rồi retransmit có thể khiến dữ liệu đến quá muộn để còn sử dụng. **Forward Error Correction (FEC)** giải quyết một phần vấn đề bằng cách gửi thêm dữ liệu dư có thể giúp receiver khôi phục dữ liệu gốc khi một số packet bị mất hoặc hỏng.

FEC đổi thêm băng thông và dung lượng xử lý lấy khả năng phục hồi mà không cần một vòng khứ hồi để yêu cầu gửi lại. Mức dư càng lớn thì khả năng khôi phục thường càng cao, nhưng chi phí truyền tải cũng tăng. Vì vậy, cần chọn FEC theo tỷ lệ mất packet, deadline, kích thước message và mức trễ mà ứng dụng chấp nhận.

## 1. FEC là gì?

FEC là kỹ thuật mã hóa dữ liệu gốc cùng dữ liệu dư (redundancy) để receiver có thể khôi phục một phần dữ liệu bị thiếu mà không cần yêu cầu sender truyền lại ngay. Sender tạo các packet dữ liệu và một hoặc nhiều packet sửa lỗi/parity dựa trên nhóm dữ liệu đó.

Ví dụ đơn giản, sender có ba khối dữ liệu `A`, `B`, `C`. Nó gửi thêm khối parity:

```text
Data packets:   A       B       C
Parity packet:  P = A XOR B XOR C
```

Nếu receiver có `A`, `B` và `P` nhưng mất `C`, nó có thể khôi phục:

```text
C = P XOR A XOR B
```

Đây là ví dụ minh họa XOR parity với các khối có cùng độ dài. FEC thực tế thường dùng mã khối hoặc mã sửa lỗi tiên tiến hơn, có thể khôi phục nhiều packet mất tùy số packet dư và cấu trúc mã.

## 2. FEC khác retransmission như thế nào?

Retransmission dựa vào phản hồi: receiver hoặc giao thức phát hiện thiếu dữ liệu, gửi ACK/NACK hoặc sender hết timeout rồi truyền lại packet. FEC gửi dữ liệu dư ngay từ đầu để receiver có cơ hội tự khôi phục.

| Tiêu chí | Retransmission (ARQ) | Forward Error Correction (FEC) |
| --- | --- | --- |
| Cách phục hồi | Gửi lại packet bị thiếu/hỏng sau khi phát hiện | Gửi dữ liệu dư để receiver khôi phục |
| Cần feedback | Thường cần ACK/NACK hoặc timeout phía sender | Không cần feedback cho lần khôi phục FEC cơ bản |
| Độ trễ | Có thể phải chờ ít nhất một vòng phản hồi và lần truyền lại | Có thể khôi phục ngay khi đủ dữ liệu dư, nhưng có thể cần chờ đủ một nhóm |
| Băng thông | Tốn thêm khi retransmit | Tốn thêm đều đặn cho packet parity/FEC |
| Khi phù hợp | Dữ liệu còn giá trị sau khi chờ và có thể truyền lại | Dữ liệu cần đúng deadline hoặc đường truyền có mất packet thường xuyên |
| Giới hạn | Retry có thể thất bại hoặc đến quá muộn | Chỉ khôi phục được trong giới hạn của mã và số packet mất |

Hai cách có thể kết hợp. Một hệ thống có thể dùng FEC để khôi phục một số mất mát nhanh, sau đó dùng retransmission có giới hạn cho phần thiếu còn lại nếu dữ liệu vẫn còn trong deadline.

## 3. FEC theo nhóm packet

Một cách tổ chức phổ biến là gom `k` packet dữ liệu thành một nhóm và tạo `r` packet sửa lỗi. Tổng cộng sender phát `k+r` packet. Nếu mã có khả năng khôi phục bất kỳ `r` packet bị mất trong nhóm, receiver có thể khôi phục dữ liệu gốc miễn là số packet bị mất không vượt quá giới hạn đó.

```text
Một nhóm FEC:

  D0   D1   D2   D3   D4       <- 5 packet dữ liệu (k=5)
   \    |    |    |   /
    \   |    |    |  /
     +--+----+----+-+----> Encoder
                         |
                         +--> P0
                         +--> P1       <- 2 packet parity (r=2)

Tổng phát: 7 packet; overhead parity = 2 packet.
```

Với một mã `k=5, r=2` có khả năng phục hồi tối đa hai packet mất trong nhóm, receiver có thể khôi phục khi mất một hoặc hai packet dữ liệu/parity theo đặc tính của mã. Nếu mất nhiều hơn giới hạn, khôi phục có thể thất bại.

Không phải mọi mã FEC đều khôi phục được bất kỳ tổ hợp `r` packet mất. Khả năng chính xác phụ thuộc loại mã, cách tạo parity, kích thước symbol và điều kiện lỗi. Khi dùng thư viện hoặc giao thức cụ thể, cần đọc rõ bảo đảm của mã thay vì suy ra chỉ từ hai con số `k` và `r`.

## 4. Tính overhead và chi phí dung lượng

FEC làm tăng số byte phải truyền. Nếu có `k` packet dữ liệu và `r` packet parity cùng kích thước, tổng số packet là `k+r`.

Overhead parity so với dữ liệu gốc:

\[
\text{Overhead} = \frac{r}{k} \times 100\%
\]

Tỷ lệ tổng dung lượng truyền so với dữ liệu gốc:

\[
\text{Expansion ratio} = \frac{k+r}{k}
\]

Ví dụ với `k=8`, `r=2`:

- Dữ liệu gốc: 8 packet.
- Parity: 2 packet.
- Tổng truyền: 10 packet.
- Overhead parity: `2/8 = 25%`.
- Expansion ratio: `10/8 = 1.25`, tức dung lượng truyền bằng 125% dữ liệu gốc.

Nếu mỗi packet dữ liệu có payload 1.000 byte, sender phát 8.000 byte dữ liệu gốc và 2.000 byte parity, chưa tính header UDP/IP, framing ứng dụng và các overhead khác. Trên đường truyền có giới hạn băng thông, FEC phải được tính vào tốc độ gửi tổng thể.

## 5. Chọn tỷ lệ FEC theo mức mất packet

Không có một tỷ lệ FEC tối ưu cho mọi mạng. Nếu tỷ lệ mất thấp và hiếm khi có burst loss, ít parity có thể đủ. Nếu mất packet cao hoặc thường xảy ra theo cụm, mã cần khả năng phục hồi mạnh hơn hoặc phải dùng interleaving để phân tán lỗi.

| Điều kiện mạng/ứng dụng | Hướng cân nhắc |
| --- | --- |
| Mất packet thấp, ổn định | Overhead nhỏ; cân nhắc liệu FEC có đáng chi phí không |
| Mất packet ngẫu nhiên ở mức vừa | FEC theo nhóm nhỏ hoặc mã sửa lỗi phù hợp với tỷ lệ mất đo được |
| Burst loss (nhiều packet liên tiếp bị mất) | Interleaving hoặc mã có khả năng chịu burst; nhóm quá nhỏ có thể không đủ |
| Băng thông dư dả, deadline nghiêm ngặt | Có thể tăng redundancy để giảm phụ thuộc retransmission |
| Băng thông hạn chế | Giảm parity, điều chỉnh bitrate hoặc ưu tiên message quan trọng |
| Loss thay đổi theo thời gian | Ước lượng loss theo cửa sổ và điều chỉnh FEC thích nghi, có giới hạn |

Tỷ lệ mất quan sát được ở sender/receiver chỉ là một phần thông tin. Cần phân biệt random loss với burst loss, đo theo từng luồng và theo thời gian, đồng thời theo dõi RTT, jitter, throughput và deadline miss.

## 6. Burst loss và interleaving

Một mã FEC có thể phục hồi tốt khi packet mất rải rác nhưng kém hiệu quả khi nhiều packet liên tiếp bị mất. **Interleaving** thay đổi thứ tự phát các symbol hoặc packet thuộc nhiều nhóm để biến một burst loss thành các lỗi rải rác hơn trong từng nhóm mã.

Ví dụ, thay vì gửi liền các packet của một nhóm, sender xen kẽ packet từ nhiều nhóm:

```text
Không interleave:
  A0 A1 A2 A3 | B0 B1 B2 B3 | C0 C1 C2 C3
  Burst loss có thể xóa nhiều packet trong cùng một nhóm.

Có interleave:
  A0 B0 C0 | A1 B1 C1 | A2 B2 C2 | A3 B3 C3
  Burst loss có thể phân tán qua nhiều nhóm.
```

Interleaving có thể tăng khả năng sửa burst loss nhưng thường cần buffer và chờ lâu hơn để tái sắp xếp dữ liệu. Đó là một đánh đổi trực tiếp với latency. Với ứng dụng realtime, độ sâu interleave phải nằm trong deadline phát hoặc phát lại.

## 7. Kích thước nhóm và độ trễ phục hồi

FEC theo nhóm thường cần đủ dữ liệu để tạo mã và đủ packet nhận được để giải mã. Nhóm lớn có thể hiệu quả về overhead hoặc khả năng sửa lỗi, nhưng receiver có thể phải chờ lâu hơn để tích lũy đủ dữ liệu.

Các yếu tố ảnh hưởng độ trễ:

- **Group size (`k`):** nhóm lớn hơn có thể cần thời gian thu thập nhiều packet hơn.
- **Parity count (`r`):** nhiều parity hơn tăng dung lượng nhưng có thể giúp giải mã sớm hơn tùy mã.
- **Packet pacing:** tốc độ gửi ảnh hưởng thời gian hoàn thành một nhóm.
- **Interleaving depth:** độ sâu càng lớn thường cần buffer lâu hơn.
- **Decoder cost:** mã phức tạp hơn có thể tốn CPU và thời gian xử lý.
- **Playout deadline:** dữ liệu phải sẵn sàng trước thời điểm ứng dụng cần dùng.

Một receiver realtime có thể đặt deadline cho từng nhóm. Nếu đến deadline vẫn thiếu quá nhiều symbol để giải mã, nó nên bỏ nhóm đó hoặc dùng concealment thay vì chờ vô hạn.

## 8. Ví dụ XOR parity đơn giản

Đoạn Python sau minh họa một parity block XOR cho ba byte block cùng kích thước. Nó chỉ sửa được một block bị mất trong nhóm ba block dữ liệu khi có parity và hai block còn lại.

```python
def xor_bytes(*blocks):
    if not blocks:
        return b""
    size = len(blocks[0])
    if any(len(block) != size for block in blocks):
        raise ValueError("All blocks must have the same length")

    result = bytearray(size)
    for block in blocks:
        for index, value in enumerate(block):
            result[index] ^= value
    return bytes(result)

data_a = b"ABCD"
data_b = b"EFGH"
data_c = b"IJKL"

parity = xor_bytes(data_a, data_b, data_c)

# Giả sử data_c bị mất; receiver có A, B và parity.
recovered_c = xor_bytes(parity, data_a, data_b)
assert recovered_c == data_c
```

Trong ví dụ, mỗi byte parity là XOR của byte tương ứng trong ba block. XOR có tính chất `X XOR X = 0` và `X XOR 0 = X`, nên receiver khôi phục được block còn thiếu. Nếu mất hai block dữ liệu, một parity XOR đơn không đủ thông tin để tìm lại cả hai.

Ví dụ này bỏ qua packet header, sequence/group ID, checksum, xác thực và việc truyền parity qua UDP. Một giao thức thực tế cần gắn group ID và symbol index vào mỗi datagram để receiver biết các block thuộc nhóm nào.

## 9. FEC kết hợp retransmission (hybrid ARQ)

FEC và retransmission không loại trừ nhau. Một hệ thống có thể gửi parity ban đầu để phục hồi mất mát thường gặp; nếu receiver vẫn không giải mã được, nó có thể gửi NACK hoặc yêu cầu retransmission phần thiếu trước deadline.

```mermaid
sequenceDiagram
    participant S as Sender
    participant R as Receiver
    S->>R: Data symbols D0..D7
    S->>R: Parity P0, P1
    Note over R: Một symbol bị mất; FEC khôi phục thành công
    R-->>S: ACK nhóm đã giải mã
    Note over S,R: Nếu mất vượt khả năng FEC:
    R-->>S: NACK các symbol còn thiếu
    S->>R: Retransmit symbol thiếu (nếu còn deadline)
```

Mô hình này thường được gọi là hybrid FEC/ARQ hoặc hybrid ARQ trong các hệ thống tương ứng. Khi dùng UDP, ứng dụng hoặc giao thức tầng trên phải định nghĩa ACK/NACK, group ID, retry budget và cách chống trùng. Retransmission chỉ hữu ích khi dữ liệu vẫn còn giá trị sau thời gian khứ hồi.

## 10. FEC không thay thế congestion control

Parity là traffic bổ sung. Nếu sender tăng FEC mà không điều chỉnh tốc độ tổng, nó có thể làm mạng tắc nghẽn hơn, dẫn đến thêm packet loss và tạo vòng lặp tăng redundancy rồi lại tăng loss.

Ứng dụng UDP gửi trên Internet cần xem cả dữ liệu gốc lẫn parity khi tính sending rate. Hãy:

- Đặt giới hạn tốc độ tổng (data + parity + retry).
- Dùng pacing để tránh burst.
- Giảm bitrate hoặc tốc độ gửi khi có dấu hiệu congestion.
- Điều chỉnh redundancy trong ngân sách băng thông đã định.
- Không tăng FEC vô hạn để bù cho một đường truyền đang quá tải.

FEC xử lý khả năng phục hồi packet loss; congestion control quản lý tải đưa vào mạng. Hai chức năng bổ sung cho nhau nhưng không thay thế nhau.

## 11. Chọn FEC hay retransmission theo ứng dụng

| Ứng dụng | Cân nhắc FEC | Cân nhắc retransmission |
| --- | --- | --- |
| Thoại/video realtime | Có thể phục hồi packet mất mà không chờ RTT; chọn redundancy theo playout deadline | Chỉ retry nếu còn kịp deadline và giao thức cho phép |
| Game realtime | Có thể bảo vệ một số dữ liệu quan trọng; trạng thái cũ thường bị thay thế | Thường bỏ update cũ; retry lệnh quan trọng theo ID/deadline |
| Telemetry | FEC có thể hữu ích khi batch dữ liệu và cần giảm lỗ hổng | Có thể gửi lại batch thiếu nếu dữ liệu còn giá trị |
| Truyền file | Có thể giảm số lần round trip khi mất packet nhiều | Retry chính xác block thiếu thường hiệu quả nếu thời gian không quá nghiêm ngặt |
| Lệnh điều khiển | FEC không thay thế ACK kết quả và deduplication | ACK/retry có giới hạn cùng idempotency thường quan trọng hơn |

Nếu yêu cầu là dữ liệu phải đến đầy đủ và đúng thứ tự, cần một giao thức tin cậy phù hợp. Không nên tự thêm FEC vào UDP rồi cho rằng đã có đầy đủ ngữ nghĩa của TCP.

## 12. Quan sát FEC và packet loss trong thực tế

Packet capture có thể cho biết datagram dữ liệu/parity đã đi qua điểm bắt gói nào, nhưng không tự biết receiver giải mã thành công hay không. Giao thức ứng dụng nên ghi telemetry cho:

- Group ID, data symbol count và parity symbol count.
- Số symbol nhận được, số symbol bị mất và số symbol được khôi phục.
- Tỷ lệ group decode success/failure.
- Thời gian từ symbol đầu tiên đến khi giải mã xong.
- Số NACK/retransmission và tỷ lệ retry đến sau deadline.
- Tổng bitrate gồm data, parity và retransmission.

Wireshark có thể lọc UDP traffic của một cổng:

```text
udp.port == 9001
```

Trên Linux, bắt lưu lượng để phân tích:

```bash
sudo tcpdump -nn -i any 'udp port 9001' -w fec-traffic.pcap
```

Nếu payload có header FEC do ứng dụng định nghĩa, hãy giải mã hoặc dùng Wireshark dissector phù hợp để xem group ID, symbol index và loại packet. Nếu payload được mã hóa, cần log/telemetry ở ứng dụng để đánh giá kết quả giải mã.

## 13. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Chọn parity ratio mà không đo loss | Tốn băng thông hoặc không đủ khả năng phục hồi | Đo random loss và burst loss theo thời gian |
| Dùng XOR parity đơn để mong sửa nhiều packet mất | Không đủ thông tin khôi phục | Chọn mã có khả năng sửa đúng số symbol mất dự kiến |
| Nhóm quá lớn cho ứng dụng realtime | Chờ đủ nhóm làm tăng latency | Giảm group size hoặc deadline/buffer |
| Không có group ID/symbol index | Không biết parity thuộc dữ liệu nào | Định nghĩa header ứng dụng và kiểm tra sequence |
| FEC tăng traffic khi mạng đã congestion | Tăng loss và congestion | Giới hạn bitrate tổng, pacing và congestion response |
| Chờ retransmission sau deadline | Dữ liệu đến nhưng không còn dùng được | Bỏ packet quá hạn hoặc dùng FEC/concealment |
| Không xác thực packet parity | Kẻ gửi giả mạo có thể làm hỏng quá trình giải mã | Xác thực nguồn và integrity của nhóm dữ liệu |

## 14. Những điểm cần nhớ

- FEC thêm dữ liệu dư để receiver có thể khôi phục một số packet mất mà không cần chờ retransmission.
- Overhead tăng theo số packet parity; với `k` data và `r` parity, overhead parity so với data là `r/k`.
- Khả năng khôi phục phụ thuộc loại mã và số symbol bị mất; XOR parity đơn chỉ minh họa khả năng sửa một block mất.
- Burst loss có thể cần interleaving hoặc mã phù hợp, nhưng interleaving làm tăng buffer và latency.
- Nhóm FEC lớn có thể cải thiện hiệu quả mã nhưng làm receiver phải chờ lâu hơn.
- FEC có thể kết hợp với ACK/NACK và retransmission khi dữ liệu vẫn còn deadline.
- FEC không thay thế congestion control; phải tính cả parity vào sending rate.
- Chọn FEC theo loss pattern, deadline, băng thông, CPU và hậu quả của việc mất message.
- Khi vận hành, đo decode success, recovered symbols, latency, retry và bitrate tổng thay vì chỉ đếm packet loss.
