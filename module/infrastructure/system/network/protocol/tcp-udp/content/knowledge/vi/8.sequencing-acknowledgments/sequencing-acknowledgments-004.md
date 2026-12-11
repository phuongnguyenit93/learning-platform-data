# Số thứ tự tương đối trong công cụ bắt gói

Khi mở một TCP capture trong Wireshark, bạn thường thấy cột `No.`, `Seq` và `Ack`. Ba con số này mô tả ba thứ khác nhau: thứ tự packet được ghi vào capture, vị trí byte trong luồng TCP theo chiều gửi và byte tiếp theo mà phía nhận đang mong đợi. Nếu nhầm chúng với nhau, ta có thể đọc sai retransmission, ACK lặp hoặc dữ liệu đến sai thứ tự.

Để dễ theo dõi, các công cụ phân tích thường hiển thị **relative sequence numbers** (số thứ tự tương đối). Thay vì hiển thị giá trị sequence number 32-bit lớn được chọn khi thiết lập kết nối, công cụ trừ đi một mốc ban đầu cho từng chiều truyền. Nhờ đó, SYN thường có `Seq=0`, dữ liệu đầu tiên thường bắt đầu ở `Seq=1`, và ACK biểu thị trực quan byte tiếp theo được mong đợi.

## 1. Phân biệt ba loại số thường thấy

| Giá trị | Nó đếm gì? | Có ý nghĩa gì khi phân tích? |
| --- | --- | --- |
| Frame number / Packet No. | Thứ tự packet được công cụ ghi vào file capture | Xác định bản ghi packet trong capture; không phải vị trí byte TCP |
| TCP sequence number (`Seq`) | Vị trí byte trong luồng TCP của chiều gửi | Xác định dữ liệu bắt đầu ở đâu và phát hiện byte bị thiếu, trùng hoặc truyền lại |
| TCP acknowledgment number (`Ack`) | Sequence number kế tiếp mà bên gửi ACK đang mong đợi từ chiều ngược lại | Xác nhận các byte liên tục đã nhận từ peer |

Ví dụ, packet số `25` trong Wireshark có thể có `Seq=1` và `Ack=501`. Điều đó không có gì mâu thuẫn: `25` là số thứ tự bản ghi trong capture; `Seq=1` là vị trí byte tương đối của chiều packet đang gửi; `Ack=501` là vị trí byte tương đối tiếp theo được mong đợi ở chiều ngược lại.

Frame number thường tăng theo thứ tự packet được ghi. Nếu bạn áp dụng display filter để ẩn một số packet, số frame gốc vẫn giữ nguyên, không được đánh lại theo danh sách đang hiển thị. Ngoài ra, capture có thể bỏ lỡ packet trên đường truyền do điểm bắt gói, tải máy hoặc giới hạn bộ đệm; frame number chỉ đếm packet đã được ghi nhận.

## 2. TCP sequence number đánh số byte, không đánh số packet

TCP cung cấp một luồng byte liên tục cho mỗi chiều truyền. Sequence number xác định vị trí trong luồng đó. Một TCP segment có payload dài `N` byte sẽ chiếm `N` vị trí sequence number.

Hai cờ điều khiển cũng chiếm sequence space:

- `SYN` tiêu thụ một vị trí sequence number để đồng bộ kết nối.
- `FIN` tiêu thụ một vị trí sequence number để đánh dấu kết thúc chiều gửi.
- `ACK` tự nó không tiêu thụ sequence number.
- Segment chỉ mang ACK và không có payload, SYN hay FIN thường không làm tăng sequence number.

Ví dụ, sau khi gửi SYN có sequence number tuyệt đối `3000000000`, byte dữ liệu đầu tiên của chiều đó bắt đầu ở `3000000001`. Nếu segment chứa 120 byte dữ liệu từ vị trí đó, byte tiếp theo có sequence number `3000000121`.

TCP sequence number là số nguyên 32-bit và quay vòng theo modulo `2^32`. Vì vậy, khi luồng đủ dài, giá trị tuyệt đối có thể quay từ vùng cuối về đầu không gian số. Công cụ phân tích hiểu sequence space theo quy tắc TCP; người đọc không nên so sánh các giá trị raw bằng phép so sánh số nguyên thông thường khi xét qua điểm wraparound.

## 3. Relative sequence number được tính như thế nào?

Khi bắt được handshake từ đầu, công cụ có thể dùng Initial Sequence Number (ISN) của mỗi endpoint làm mốc. Về khái niệm:

\[
\text{Seq tương đối} = (\text{Seq tuyệt đối} - \text{ISN của chiều gửi}) \bmod 2^{32}
\]

Mỗi chiều có một ISN riêng. Vì vậy, client và server đều có thể bắt đầu bằng `Seq=0` trong cách hiển thị tương đối, dù ISN tuyệt đối của chúng hoàn toàn khác nhau.

ACK luôn xác nhận dữ liệu của **chiều ngược lại**. Do đó, khi hiển thị tương đối, giá trị ACK được chuẩn hóa theo ISN của peer mà packet đang xác nhận, không theo ISN của chính người gửi ACK.

Ví dụ:

- Client có ISN tuyệt đối `3000000000`.
- Server có ISN tuyệt đối `1700000000`.
- SYN của client được hiển thị tương đối là `Seq=0`.
- SYN của server được hiển thị tương đối là `Seq=0`, đồng thời ACK `1` xác nhận SYN của client.

Điểm cần nhớ: `Seq` dùng mốc của chiều gửi hiện tại; `Ack` dùng mốc của chiều nhận từ peer.

## 4. Ví dụ đọc handshake và dữ liệu bằng số tương đối

Giả sử client và server có ISN như trên. Client gửi 120 byte sau handshake. Bảng sau đặt cạnh số tuyệt đối và số tương đối để thấy cách chuẩn hóa:

| Frame | Hướng | Cờ | Seq tuyệt đối | Ack tuyệt đối | Seq tương đối | Ack tương đối |
| ---: | --- | --- | ---: | ---: | ---: | ---: |
| 1 | Client → Server | SYN | 3000000000 | — | 0 | — |
| 2 | Server → Client | SYN, ACK | 1700000000 | 3000000001 | 0 | 1 |
| 3 | Client → Server | ACK | 3000000001 | 1700000001 | 1 | 1 |
| 4 | Client → Server | PSH, ACK, 120 byte | 3000000001 | 1700000001 | 1 | 1 |
| 5 | Server → Client | ACK | 1700000001 | 3000000121 | 1 | 121 |

Diễn giải:

1. Frame 1 bắt đầu kết nối. SYN dùng sequence number tuyệt đối `3000000000`; công cụ hiển thị `Seq=0` vì đó là mốc đầu của chiều client.
2. Frame 2 là SYN-ACK. Server có ISN riêng nên `Seq=0`. ACK tuyệt đối `3000000001` tương ứng ACK tương đối `1`, xác nhận SYN của client.
3. Frame 3 hoàn tất handshake. Client bắt đầu sequence space dữ liệu tại `1`, đồng thời ACK `1` xác nhận SYN của server.
4. Frame 4 mang 120 byte, bắt đầu ở `Seq=1`. Byte tiếp theo sau payload là `121`.
5. Frame 5 xác nhận `Ack=121`, nghĩa là server đã nhận liên tục dữ liệu từ client đến byte tương đối `120`.

```mermaid
sequenceDiagram
    participant C as Client (ISN 3000000000)
    participant S as Server (ISN 1700000000)
    C->>S: SYN Seq=0
    S->>C: SYN-ACK Seq=0 Ack=1
    C->>S: ACK Seq=1 Ack=1
    C->>S: DATA Seq=1 Len=120
    S->>C: ACK Seq=1 Ack=121
```

Số `Frame` trong bảng là thứ tự packet trong capture. Số `Seq` và `Ack` tương đối mô tả vị trí byte của hai chiều TCP. Chúng không phải ba cách viết của cùng một bộ đếm.

## 5. Cách Wireshark hiển thị số tương đối và số raw

Wireshark thường bật relative sequence numbers theo mặc định. Khi mở packet, trong phần TCP của Packet Details bạn có thể thấy `Sequence Number` và `Acknowledgment Number` đã được hiển thị tương đối. Các trường raw giữ giá trị 32-bit trong header.

Các field hữu ích trong display filter hoặc khi cấu hình cột:

| Field | Nội dung |
| --- | --- |
| `frame.number` | Số thứ tự frame trong capture |
| `tcp.stream` | Chỉ số luồng TCP do Wireshark gán trong capture |
| `tcp.seq` | Sequence number theo cách hiển thị tương đối |
| `tcp.seq_raw` | Sequence number raw trong TCP header |
| `tcp.ack` | Acknowledgment number theo cách hiển thị tương đối |
| `tcp.ack_raw` | Acknowledgment number raw trong TCP header |
| `tcp.len` | Độ dài payload TCP trong segment |

Bạn có thể bật/tắt cách hiển thị trong **Edit → Preferences → Protocols → TCP → Relative sequence numbers**. Khi tắt tùy chọn này, Wireshark hiển thị sequence và acknowledgment number raw. Tên menu có thể khác đôi chút theo hệ điều hành hoặc phiên bản.

Một số display filter mẫu:

```text
# Tìm một luồng TCP cụ thể
tcp.stream eq 0

# Tìm segment có sequence number tương đối bằng 1
tcp.seq == 1

# Tìm ACK tương đối bằng 121
tcp.ack == 121

# Xem các packet có payload TCP
tcp.len > 0

# Tìm retransmission được Wireshark nhận diện
tcp.analysis.retransmission
```

`tcp.stream eq 0` chỉ là ví dụ; số stream phụ thuộc capture. Khi cần đối chiếu với log hoặc capture của thiết bị khác, nên ghi rõ đang dùng giá trị relative hay raw để tránh so sánh hai hệ quy chiếu khác nhau.

## 6. Relative sequence number giúp đọc retransmission và ACK lặp

Giả sử client gửi một segment có `Seq=121`, `Len=200`. Nếu server nhận đủ dữ liệu liên tục, ACK kế tiếp có thể là `321`. Nếu segment bị mất, server chưa thể xác nhận vượt qua khoảng byte còn thiếu.

Ví dụ, server đã nhận byte đến `120`, nhưng segment bắt đầu ở `121` bị mất. Khi các byte phía sau đến, server có thể tiếp tục gửi duplicate ACK với `Ack=121`, báo rằng byte tiếp theo vẫn còn thiếu là `121`. Nếu client gửi lại segment bắt đầu ở `121`, server có thể tiếp tục ACK đến vị trí mới sau khi dữ liệu được nhận liên tục.

| Quan sát | Ý nghĩa thường gặp |
| --- | --- |
| Cùng `Seq` và cùng độ dài xuất hiện lại | Có thể là retransmission hoặc packet capture bị trùng; kiểm tra timestamp và ACK |
| ACK lặp cùng một giá trị | Receiver vẫn đang chờ byte bắt đầu tại giá trị đó; có thể có mất dữ liệu hoặc segment đến sai thứ tự |
| ACK tăng lên | Receiver đã nhận thêm một dải byte liên tục |
| `Seq` tăng theo `tcp.len` | Sender đang tiến về vị trí byte tiếp theo trong luồng |
| `Seq` không tăng ở ACK-only segment | Bình thường nếu segment không mang payload, SYN hoặc FIN |

Relative numbering giúp ta nhìn nhanh các khoảng byte nhỏ như `121–320`, thay vì các số raw rất lớn. Tuy nhiên, công cụ chỉ trình bày lại sequence space; nó không tự chứng minh packet bị mất. Có thể có packet đến sai thứ tự, capture bỏ sót packet hoặc retransmission thực sự. Cần xem cả hai chiều và các phân tích TCP đi kèm.

## 7. Khi capture bắt đầu giữa phiên

Một packet capture không phải lúc nào cũng bắt đầu từ SYN. Có thể capture được bật sau khi kết nối đã `ESTABLISHED`, chỉ bắt một phần đường truyền hoặc bị mất các packet đầu tiên.

Trong trường hợp không quan sát được handshake, công cụ có thể không có ISN ban đầu để làm mốc. Cách hiển thị tương đối có thể được suy ra từ packet đầu tiên nhìn thấy trong luồng hoặc không còn dễ đối chiếu với một capture bắt từ đầu. Vì vậy:

- Không kết luận rằng `Seq=1` nghĩa là kết nối vừa mới bắt đầu nếu capture không có SYN.
- Kiểm tra xem SYN/SYN-ACK có nằm trong capture hay không.
- Dùng `tcp.seq_raw` và `tcp.ack_raw` khi cần đối chiếu với log, thiết bị hoặc capture khác.
- Ghi rõ điểm bắt đầu và phạm vi capture khi chia sẻ phân tích.

Nếu hai capture được tạo ở hai điểm khác nhau, số frame gần như chắc chắn khác nhau vì mỗi file có thứ tự ghi riêng. Số relative cũng có thể khác nếu mỗi capture có mốc khởi đầu hoặc packet quan sát được khác nhau. Giá trị raw thường hữu ích hơn để đối chiếu cùng một segment, kết hợp với địa chỉ, cổng, cờ, payload và timestamp.

## 8. Sequence number wraparound và giới hạn của cách nhìn số tương đối

TCP dùng không gian sequence number 32-bit. Khi byte stream đi qua cuối không gian số, raw sequence number quay vòng về đầu. Relative display giúp dễ đọc ở đầu luồng, nhưng không loại bỏ quy tắc wraparound.

Khi phân tích luồng dài hoặc tốc độ cao:

- Không dùng phép so sánh số nguyên thông thường giữa hai sequence number nếu khoảng cách có thể đi qua điểm wraparound.
- Dùng cách phân tích TCP của Wireshark và kiểm tra độ dài segment, ACK, timestamp cùng trạng thái luồng.
- Khi xuất số liệu cho script riêng, phải giữ đúng quy tắc số học modulo `2^32` và phân biệt raw với relative.

Relative number là công cụ trình bày thuận tiện, không thay đổi nội dung header TCP và không thay thế kiến thức về sequence space.

## 9. tcpdump và lựa chọn số tương đối/tuyệt đối

`tcpdump` cũng có thể hiển thị sequence number TCP theo hai cách. Mặc định, nó thường dùng số tương đối để dễ đọc. Tùy chọn `-S` yêu cầu hiển thị số tuyệt đối (raw) thay vì số tương đối.

```bash
# Hiển thị TCP sequence number theo dạng tương đối mặc định
sudo tcpdump -nn -i any 'tcp port 443'

# Hiển thị TCP sequence number tuyệt đối
sudo tcpdump -nn -S -i any 'tcp port 443'
```

Khi so sánh output của tcpdump với Wireshark, hãy xác định cả hai đang hiển thị relative hay raw. Cùng một segment có thể hiện `seq 1:121` trong chế độ tương đối và một khoảng số lớn trong chế độ tuyệt đối. Đây là khác biệt về cách hiển thị, không phải packet đã thay đổi.

## 10. Quy trình đọc một TCP stream trong packet capture

Khi phân tích một luồng TCP, có thể làm theo trình tự sau:

1. **Chọn đúng stream.** Lọc theo `tcp.stream`, cặp IP và cổng để không trộn packet của các kết nối khác.
2. **Kiểm tra frame number.** Dùng `frame.number` để xác định vị trí packet trong file capture và thứ tự ghi nhận.
3. **Xác định hệ quy chiếu.** Kiểm tra Wireshark đang bật relative sequence numbers hay đang hiển thị raw.
4. **Đọc SYN.** Nếu có handshake, ghi ISN của từng chiều và xác định mốc tương đối.
5. **Đọc Seq và Len.** Sequence number thuộc chiều gửi; `tcp.len` cho biết segment mang bao nhiêu byte payload.
6. **Đọc ACK.** ACK xác nhận chiều ngược lại và chỉ byte tiếp theo đang được mong đợi.
7. **Tìm dấu hiệu mất hoặc trùng dữ liệu.** Kiểm tra duplicate ACK, retransmission, out-of-order và SACK.
8. **Đối chiếu raw khi cần.** Dùng `tcp.seq_raw`/`tcp.ack_raw` hoặc tcpdump `-S` để đối chiếu capture, log và thiết bị khác.

## 11. Những điểm cần nhớ

- Frame number là thứ tự packet được ghi trong capture; TCP sequence number là vị trí byte trong một chiều của luồng.
- TCP sequence number đánh số byte, không đánh số packet hay lần gọi `send()`.
- SYN và FIN mỗi cờ tiêu thụ một vị trí sequence number; ACK không tiêu thụ sequence number.
- Relative sequence number được chuẩn hóa theo mốc riêng của từng chiều; ACK được chuẩn hóa theo chiều mà nó xác nhận.
- Wireshark thường bật relative sequence numbers; `tcp.seq_raw` và `tcp.ack_raw` giữ giá trị raw trong header.
- `tcpdump` mặc định thường hiển thị tương đối; `-S` hiển thị sequence number tuyệt đối.
- Nếu capture không có handshake, mốc relative có thể không đại diện cho đầu phiên; hãy đối chiếu raw number và phạm vi capture.
- Khi phân tích retransmission, duplicate ACK hoặc out-of-order, đọc Seq, Ack, payload length, hướng truyền và thời gian cùng nhau.
