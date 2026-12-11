# Loại bỏ dữ liệu trùng và xử lý đoạn chồng lấn

TCP truyền dữ liệu dưới dạng luồng byte có thứ tự. Trên đường truyền, một segment có thể bị retransmit, đến sai thứ tự hoặc chồng lấn một phần với dữ liệu mà bên nhận đã thấy. TCP phải dùng số thứ tự để xác định byte nào mới, byte nào đã nhận và byte nào còn thiếu. Nhờ vậy, ứng dụng nhận được luồng byte liên tục, không phải tự xử lý từng bản sao segment.

Việc loại bỏ dữ liệu trùng không có nghĩa mọi segment trùng đều là lỗi. Một segment được truyền lại sau khi mất ACK có thể đến nơi dù bản gốc cũng đã đến. Đoạn chồng lấn cũng có thể xuất hiện khi retransmission có kích thước khác lần gửi trước. TCP nhận diện dữ liệu theo vị trí byte trong sequence space, không dựa vào việc hai segment có cùng ranh giới hay không.

Sau bài học, bạn có thể:

- Tính khoảng số thứ tự byte mà một segment TCP mang theo.
- Phân biệt segment trùng hoàn toàn, chồng lấn một phần và segment đến sai thứ tự.
- Giải thích cách TCP loại bỏ byte trùng và ghép dữ liệu thành luồng liên tục.
- Đọc ACK cộng dồn và SACK để xác định vùng dữ liệu còn thiếu.
- Nhận biết vì sao dữ liệu chồng lấn khác nhau có thể là dấu hiệu bất thường hoặc gây lệch phân tích giữa thiết bị mạng.
- Dùng Wireshark và tcpdump để điều tra retransmission, duplicate ACK, out-of-order và overlap.

## 1. TCP đánh số byte, không đánh số segment

Mỗi chiều của kết nối TCP có không gian số thứ tự 32 bit riêng. Số thứ tự trong segment mang dữ liệu chỉ vị trí của byte dữ liệu đầu tiên trong payload. Nếu payload dài N byte, segment chiếm khoảng số thứ tự từ `SEQ` đến `SEQ + N - 1`.

Ví dụ, một segment có `SEQ = 1000` và payload dài 500 byte mang các byte từ 1000 đến 1499. Byte tiếp theo là 1500.

```text
Sequence space:
1000                                      1499 1500
 |------------------------------------------|   |
       payload 500 byte                         byte tiếp theo
```

SYN và FIN mỗi cờ tiêu thụ một vị trí trong sequence space, dù chúng không phải byte payload. Vì vậy, khi tính vị trí dữ liệu sau SYN, cần cộng thêm một; tương tự, FIN cũng làm tăng sequence number kế tiếp một đơn vị.

TCP không yêu cầu mỗi segment phải có kích thước cố định. Một lần truyền có thể dùng segment 1000 byte, lần retransmit có thể chia thành các segment nhỏ hơn. Điều quan trọng là các byte vẫn mang đúng vị trí trong sequence space.

## 2. ACK cộng dồn chỉ ra byte tiếp theo đang chờ

ACK TCP thông thường là xác nhận cộng dồn. Nếu ACK mang giá trị `N`, bên nhận đang chờ byte có sequence number `N` tiếp theo. Điều này có nghĩa mọi byte trước `N` trong luồng đã được nhận liên tục.

Giả sử bên nhận đã có các byte từ 1000 đến 1499. Nó gửi `ACK = 1500`. Nếu segment kế tiếp mang byte 1500 đến 1999 bị mất, bên nhận vẫn tiếp tục ACK 1500 khi nhận các byte phía sau nhưng chưa có đoạn bị thiếu.

```text
Byte range:  1000-1499 | 1500-1999 | 2000-2499
Trạng thái:  đã nhận   | bị thiếu  | đã đến sớm
ACK:        1500 (vẫn chờ byte đầu tiên của khoảng bị thiếu)
```

TCP không giao phần dữ liệu phía sau khoảng trống cho ứng dụng như một luồng liên tục. Nó có thể lưu các byte đến sớm trong bộ đệm nhận ngoài thứ tự (out-of-order queue). Khi đoạn còn thiếu đến, TCP ghép các vùng byte liên tiếp rồi chuyển phần dữ liệu đã liền mạch lên ứng dụng.

## 3. Loại bỏ segment trùng hoàn toàn

Một segment trùng hoàn toàn xảy ra khi bên nhận đã có đủ các byte trong một khoảng sequence number, rồi nhận thêm một bản sao của chính khoảng đó. Điều này thường xuất hiện khi ACK bị mất hoặc đến trễ: bên gửi tưởng dữ liệu chưa được xác nhận và retransmit, trong khi bản gốc thực ra đã đến.

Ví dụ:

1. Bên gửi phát payload `SEQ=1000`, dài 500 byte.
2. Bên nhận nhận đủ byte 1000–1499 và gửi `ACK=1500`.
3. ACK bị mất trên đường về.
4. Bên gửi hết thời gian retransmission timer và gửi lại payload cùng khoảng byte 1000–1499.
5. Bên nhận nhận ra toàn bộ khoảng này đã được nhận, bỏ bản sao và tiếp tục xác nhận tiến độ hiện tại.

TCP không giao cùng một byte hai lần cho ứng dụng chỉ vì segment bị truyền lại. Ứng dụng đọc luồng byte và thấy mỗi byte một lần theo thứ tự. Việc retransmission có thể vẫn xuất hiện trong capture, nhưng không đồng nghĩa dữ liệu ứng dụng bị nhân đôi.

```mermaid
sequenceDiagram
    participant S as Sender
    participant R as Receiver
    S->>R: SEQ 1000, 500 byte
    R->>S: ACK 1500 (bị mất)
    Note over S: Hết retransmission timeout
    S->>R: Retransmit SEQ 1000, 500 byte
    Note over R: Nhận ra byte 1000-1499 đã có; loại bỏ bản sao
    R->>S: ACK 1500
```

Việc loại bỏ bản sao dựa trên sequence number và trạng thái nhận của kết nối. TCP không cần so sánh nội dung để quyết định hai byte ở cùng vị trí có phải cùng một lần gửi hay không; theo giao thức, bên gửi phải giữ nội dung byte ổn định cho cùng một sequence range trong một luồng.

## 4. Đoạn chồng lấn một phần

Đoạn chồng lấn xuất hiện khi một segment mới chứa một phần byte mà bên nhận đã có và một phần byte mới. Điều này thường xảy ra khi retransmission có ranh giới segment khác lần truyền đầu, hoặc khi một phần dữ liệu đã được nhận ngoài thứ tự.

Ví dụ, bên nhận đã có byte 1000–1499. Sau đó nhận segment mới có `SEQ=1400`, payload 400 byte, tương ứng byte 1400–1799:

```text
Đã có:       1000 ---------------- 1499
Segment mới:                    1400 ---------------- 1799
                               |<-- trùng -->|<-- mới -->|
```

Phần 1400–1499 là dữ liệu trùng; phần 1500–1799 là dữ liệu mới. TCP loại bỏ phần trùng và giữ phần mới ở đúng vị trí. Nếu vùng byte 1500–1799 nối tiếp vùng đã nhận, ACK cộng dồn có thể tiến lên 1800.

Một ví dụ khác là dữ liệu đến sai thứ tự:

| Segment đến | Byte mang theo | Trạng thái bên nhận |
|---|---|---|
| A | 1000–1499 | Nhận liên tục; ACK 1500 |
| C | 2000–2499 | Lưu ngoài thứ tự; vẫn chờ 1500 |
| B | 1500–1999 | Lấp khoảng trống; ghép B và C; ACK có thể tiến đến 2500 |

Thứ tự segment đến không nhất thiết là thứ tự ứng dụng nhìn thấy. TCP dùng sequence number để tái lắp dữ liệu thành luồng đúng thứ tự trước khi giao cho ứng dụng.

## 5. Segment chồng lấn nhưng payload khác nhau

Trong một kết nối TCP hợp lệ, bên gửi phải giữ nội dung của một vị trí byte ổn định. Nếu cùng một sequence range được gửi lại, payload tương ứng phải nhất quán. Vì vậy, hai segment có vùng sequence number chồng lấn nhưng chứa byte khác nhau là tình huống bất thường.

Nguyên nhân có thể gồm:

- Capture bị ghép từ nhiều điểm hoặc nhiều kết nối sai cách.
- Thiết bị trung gian sửa đổi hoặc chèn dữ liệu.
- Lỗi trong TCP stack, offload hoặc phần mềm kiểm tra gói.
- Lưu lượng được tạo có chủ đích để khai thác khác biệt trong cách endpoint xử lý overlap.

TCP checksum giúp phát hiện nhiều lỗi truyền dẫn ngẫu nhiên, nhưng không phải cơ chế xác thực mật mã. Một gói được tạo có chủ đích vẫn có thể mang checksum hợp lệ. Khi payload chồng lấn khác nhau, không nên tự kết luận rằng mọi hệ điều hành sẽ chọn cùng một bản. Hành vi xử lý có thể phụ thuộc ngăn xếp, trạng thái dữ liệu đã nhận và vị trí overlap.

Khác biệt trong cách endpoint và thiết bị giám sát ghép các byte có thể tạo ra **evasion**: hệ thống IDS/IPS phân tích ra một luồng khác với luồng mà máy đích thực sự nhận. Vì thế, công cụ giám sát cần tái lắp TCP phù hợp với hành vi endpoint đang bảo vệ, đồng thời ghi nhận overlap bất thường.

Khi thấy overlap có dữ liệu khác nhau, hãy:

1. Xác nhận các segment thuộc cùng một TCP stream và cùng chiều.
2. Kiểm tra sequence range, payload length và checksum.
3. So sánh capture gần nguồn, gần đích và sau thiết bị trung gian nếu có.
4. Kiểm tra retransmission, TCP offload và cảnh báo expert của Wireshark.
5. Đối chiếu dữ liệu mà ứng dụng đích thực sự nhận được với bản ghi capture.

## 6. Duplicate ACK và SACK giúp nhận biết khoảng thiếu

Khi bên nhận nhận segment nằm sau một khoảng byte còn thiếu, ACK cộng dồn thường không tiến lên. Nó có thể gửi lại ACK cho byte đầu tiên còn chờ. Những ACK lặp có cùng số ACK thường được gọi là duplicate ACK.

Ví dụ, bên nhận đã có byte đến 1499 và đang chờ 1500. Nó nhận các segment 2000–2499, 2500–2999 và 3000–3499 nhưng chưa có 1500–1999. Bên nhận có thể tiếp tục gửi `ACK=1500`. Các duplicate ACK báo cho bên gửi biết dữ liệu phía sau đã đến nhưng có khoảng trống trước đó.

Trong TCP truyền thống, một số lượng duplicate ACK liên tiếp thường kích hoạt fast retransmit. Quy tắc cổ điển là sau ba duplicate ACK, bên gửi retransmit segment được cho là mất mà không cần chờ retransmission timeout. Các thuật toán hiện đại có thể dùng thêm SACK, RACK hoặc thông tin thời gian để xác định mất gói; không nên coi ba ACK trùng là quy tắc duy nhất trong mọi stack.

### 6.1. Selective Acknowledgment

SACK là tùy chọn TCP cho phép bên nhận báo thêm các khối dữ liệu đã nhận ngoài phần liên tục được ACK cộng dồn. Hai phía thương lượng SACK Permitted trong SYN. Sau đó, ACK có thể chứa các SACK block mô tả những vùng sequence number đã đến.

Ví dụ, nếu bên nhận có byte 1000–1499 và 2000–2999 nhưng thiếu 1500–1999, ACK cộng dồn vẫn là 1500. SACK có thể báo khối 2000–2999 đã có. Bên gửi nhờ vậy biết vùng nào cần retransmit, tránh gửi lại những đoạn đã đến.

```text
ACK = 1500
SACK block = [2000, 3000)

Đã nhận liên tục: 1000-1499
Đã nhận ngoài thứ tự: 2000-2999
Còn thiếu: 1500-1999
```

SACK giúp xử lý mất nhiều segment hiệu quả hơn ACK cộng dồn đơn thuần. Nó không thay đổi bản chất TCP là luồng byte đúng thứ tự; dữ liệu vẫn chỉ được giao liên tục cho ứng dụng khi các khoảng trống cần thiết đã được lấp.

## 7. Sequence number quay vòng

Sequence number TCP có độ rộng 32 bit và quay về 0 sau giá trị lớn nhất. Việc so sánh sequence number phải dùng số học modulo 2^32, không so sánh như số nguyên không dấu thông thường trên toàn miền.

Ví dụ, nếu một segment bắt đầu gần `0xFFFFFFFF` và payload đi qua ranh giới, byte tiếp theo có thể có sequence number nhỏ hơn do wrap-around. Điều đó không có nghĩa dữ liệu quay ngược hoặc là segment cũ. TCP dựa vào cửa sổ nhận và quy tắc so sánh số thứ tự để xác định vị trí tương đối.

Trong thực tế, cửa sổ TCP được giới hạn để việc so sánh sequence number trong một kết nối còn rõ ràng. Khi phân tích capture, Wireshark có thể hiển thị relative sequence number để dễ đọc; cần lưu ý tùy chọn hiển thị này khi so sánh với số tuyệt đối từ log hoặc công cụ khác.

## 8. Dữ liệu trùng ở TCP và thông điệp ứng dụng

TCP loại bỏ byte trùng trong luồng truyền, nhưng không đảm bảo một thao tác nghiệp vụ chỉ được thực hiện một lần. Đây là hai vấn đề khác nhau.

Ví dụ, client gửi yêu cầu tạo đơn hàng. Server nhận đủ byte, xử lý và gửi phản hồi, nhưng phản hồi bị mất trước khi đến client. Client timeout và mở kết nối mới để gửi lại yêu cầu. TCP của kết nối mới không biết đây là bản sao nghiệp vụ; server có thể xử lý lần thứ hai nếu ứng dụng không có cơ chế chống trùng.

Vì vậy:

- Retransmission trong cùng một kết nối TCP không làm ứng dụng nhận cùng byte hai lần.
- Gửi lại một request ở một kết nối mới là một lần truyền dữ liệu mới, dù nội dung giống nhau.
- Ứng dụng cần request ID hoặc idempotency key nếu thao tác có thể bị retry và không được thực hiện lặp.

Không nên nhầm duplicate segment trong capture với duplicate transaction trong hệ thống nghiệp vụ.

## 9. Phân tích retransmission và overlap bằng Wireshark

Mở capture và xác định đúng TCP stream trước khi đánh giá. Các display filter hữu ích:

```text
tcp.stream == 0
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.analysis.duplicate_ack
tcp.analysis.out_of_order
tcp.analysis.lost_segment
tcp.segment.overlap
```

Tên trường liên quan đến overlap và một số phân loại expert có thể thay đổi theo phiên bản Wireshark. Có thể chọn trực tiếp cảnh báo trong Expert Information hoặc mở TCP Details để xem sequence number, payload length và các segment được tái lắp.

Khi kiểm tra một segment đáng ngờ:

1. Ghi lại source/destination, cổng, `SEQ`, `ACK`, flags và payload length.
2. Tính khoảng byte mà payload chiếm: `[SEQ, SEQ + payload_length)`; xử lý riêng SYN/FIN vì mỗi cờ tiêu thụ một số thứ tự.
3. Tìm segment trước đó có sequence range giao nhau.
4. So sánh byte payload ở phần giao nhau.
5. Xác định đó là retransmission giống nhau, overlap một phần có dữ liệu mới hay overlap chứa byte khác nhau.
6. Xem ACK/SACK sau đó để hiểu bên nhận đã tiến đến đâu.

Wireshark có thể gắn nhãn retransmission hoặc out-of-order dựa trên capture đang có. Nếu capture bắt đầu giữa phiên, thiếu gói hoặc bị ảnh hưởng bởi offload, nhãn phân tích có thể không phản ánh đầy đủ sự kiện thực tế. Hãy kiểm tra cả hai chiều và điểm bắt gói.

## 10. Bắt gói bằng tcpdump

Trên Linux, lưu toàn bộ segment của một kết nối để phân tích sau:

```bash
# Bắt lưu lượng TCP đến máy chủ ví dụ trên cổng 443
sudo tcpdump -nn -i any 'host 198.51.100.10 and tcp port 443' -s 0 -w tcp-overlap.pcap

# Xem nhanh sequence, ACK, flags và độ dài segment
sudo tcpdump -nn -S -vvv 'host 198.51.100.10 and tcp port 443'
```

Tùy chọn `-S` yêu cầu hiển thị sequence number tuyệt đối thay vì số tương đối. Dùng tệp pcap trong Wireshark để kiểm tra payload byte và overlap chi tiết hơn. Chỉ bắt lưu lượng mà bạn có quyền giám sát; capture có thể chứa dữ liệu nhạy cảm của ứng dụng.

## 11. Ví dụ đọc một chuỗi segment

Giả sử capture cho thấy:

| Thứ tự quan sát | SEQ | Payload length | Khoảng byte | Ghi chú |
|---|---:|---:|---|---|
| 1 | 1000 | 500 | 1000–1499 | Segment đầu tiên |
| 2 | 2000 | 500 | 2000–2499 | Đến trước đoạn 1500–1999 |
| 3 | 1000 | 500 | 1000–1499 | Bản retransmission trùng hoàn toàn |
| 4 | 1400 | 400 | 1400–1799 | Overlap một phần với đoạn đầu |
| 5 | 1500 | 500 | 1500–1999 | Lấp khoảng trống còn thiếu |

Diễn giải:

- Sau segment 1, ACK cộng dồn có thể là 1500.
- Segment 2 nằm ngoài thứ tự vì còn thiếu byte 1500–1999; receiver giữ dữ liệu này trong buffer.
- Segment 3 là bản sao của dữ liệu đã có; receiver loại bỏ phần trùng.
- Segment 4 lặp lại byte 1400–1499 nhưng bổ sung byte 1500–1799. Phần mới giúp lấp một phần khoảng trống.
- Segment 5 lấp nốt khoảng trống. Khi các vùng liên tục, receiver có thể ghép dữ liệu và ACK tiến đến 2500.

Nếu segment 4 chứa byte khác với segment 1 trong vùng 1400–1499, đây là overlap không nhất quán cần điều tra. Không nên suy ra ứng dụng chắc chắn nhận byte nào chỉ từ một nhãn retransmission; cần xem cách endpoint xử lý và capture ở phía nhận.

## 12. Quy trình khoanh vùng sự cố

Khi thấy retransmission, duplicate ACK hoặc overlap trong capture:

1. **Xác định TCP stream và chiều truyền:** không trộn các kết nối có cùng cổng nhưng khác bộ bốn.
2. **Tính sequence range:** dùng `SEQ` và payload length để biết từng segment bao phủ byte nào.
3. **Phân loại:** retransmission trùng hoàn toàn, overlap một phần, dữ liệu ngoài thứ tự hay overlap chứa byte khác nhau.
4. **Đọc ACK và SACK:** tìm byte tiếp theo đang chờ và các vùng đã nhận ngoài thứ tự.
5. **Tìm nguyên nhân truyền lại:** kiểm tra timeout, duplicate ACK, mất gói, reorder và capture bị thiếu.
6. **So sánh hai đầu:** capture gần sender và receiver giúp xác định segment bị mất, nhân đôi hoặc thay đổi ở đâu.
7. **Đối chiếu ứng dụng:** xác minh byte stream nhận được, framing và request ID; không coi retransmission là bằng chứng request nghiệp vụ bị chạy hai lần.

| Dấu hiệu | Khả năng | Hướng kiểm tra |
|---|---|---|
| Cùng SEQ và cùng payload xuất hiện nhiều lần | Retransmission do ACK mất/trễ hoặc dữ liệu bị mất | Xem ACK, RTT, timer và capture hai phía |
| Segment mới đến trước một khoảng sequence thấp hơn | Reordering hoặc mất gói trước đó | Xem duplicate ACK, SACK và thứ tự thời gian |
| Segment overlap nhưng byte giao nhau giống nhau | Retransmission hoặc phân đoạn lại | Xác nhận vùng byte đã nhận và ACK tiếp theo |
| Segment overlap có byte khác nhau | Bất thường, chèn sửa hoặc khác biệt tái lắp | So sánh endpoint, thiết bị trung gian và dữ liệu ứng dụng |
| Duplicate ACK liên tục nhưng không có retransmission rõ ràng | Có thể capture thiếu segment hoặc thuật toán truyền lại khác | Xem SACK, RACK, capture ở đầu gửi và trạng thái stack |

## 13. Những nhầm lẫn thường gặp

- **“Một segment TCP tương ứng một lần đọc của ứng dụng.”** TCP cung cấp luồng byte; ranh giới segment không phải ranh giới lần đọc.
- **“Retransmission làm ứng dụng nhận dữ liệu hai lần.”** TCP dùng sequence number để loại bỏ byte trùng trong cùng kết nối.
- **“Mọi overlap đều là tấn công.”** Overlap giống nhau có thể xuất hiện tự nhiên do retransmission hoặc phân đoạn lại.
- **“Duplicate ACK luôn chứng minh mất gói.”** Reordering, capture thiếu hoặc các tình huống khác cũng có thể tạo ACK lặp.
- **“ACK cộng dồn cho biết mọi segment trước đó đến theo đúng thứ tự.”** Nó cho biết byte liên tục tiếp theo đang chờ; dữ liệu ngoài thứ tự có thể đã được lưu riêng.
- **“TCP checksum bảo vệ chống giả mạo.”** Checksum phát hiện lỗi ngẫu nhiên, không cung cấp xác thực mật mã.
- **“TCP loại bỏ trùng nên API không cần idempotency.”** Retry trên kết nối mới là dữ liệu mới đối với TCP; ứng dụng vẫn cần chống xử lý nghiệp vụ trùng.

## 14. Ghi nhớ

TCP đánh số byte trong luồng. Bên nhận dùng sequence number và ACK cộng dồn để biết byte tiếp theo đang chờ, lưu dữ liệu đến sai thứ tự và loại bỏ byte trùng khi retransmission hoặc segment chồng lấn. SACK bổ sung thông tin về các vùng đã nhận ngoài thứ tự, giúp bên gửi chọn dữ liệu cần retransmit.

Overlap chứa cùng byte có thể là hành vi bình thường; overlap chứa byte khác nhau là bất thường và có thể gây khác biệt giữa endpoint với thiết bị giám sát. Khi phân tích, hãy tính sequence range, so sánh payload ở vùng giao nhau, đọc ACK/SACK và đối chiếu capture ở hai đầu. Cuối cùng, phân biệt retransmission ở tầng TCP với retry nghiệp vụ ở tầng ứng dụng.
