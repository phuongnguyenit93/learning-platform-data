# SACK mô tả các khối dữ liệu đã nhận

## Mục tiêu bài học

Sau bài học, bạn có thể:

- Giải thích giới hạn của ACK tích lũy khi segment TCP đến sai thứ tự.
- Phân biệt tùy chọn SACK Permitted trong bắt tay với tùy chọn SACK trong các segment dữ liệu.
- Đọc hai biên trái/phải của một SACK block và chuyển chúng thành khoảng byte đã nhận.
- Dùng ví dụ sequence number để xác định vùng dữ liệu còn thiếu và vùng đã đến ngoài thứ tự.
- Giải thích cách bên gửi sử dụng SACK scoreboard để chọn dữ liệu cần truyền lại.
- Phân tích SACK trong Wireshark và nhận biết các giới hạn khi diễn giải capture.

## 1. Vì sao TCP cần SACK?

TCP dùng **ACK tích lũy (cumulative acknowledgment)** để báo byte tiếp theo mà bên nhận đang chờ. Nếu ACK có giá trị `2501`, điều đó có nghĩa là bên nhận đã nhận liên tục mọi byte trước `2501` và đang chờ byte `2501`.

ACK tích lũy hoạt động tốt khi dữ liệu đến theo thứ tự. Nhưng nếu một segment bị mất và các segment phía sau vẫn đến, ACK không thể mô tả đầy đủ những vùng dữ liệu đã có. Bên nhận tiếp tục gửi cùng một ACK cho byte đầu tiên còn thiếu, dù đã lưu được dữ liệu ở những vị trí cao hơn.

**Selective Acknowledgment (SACK)** bổ sung thông tin về các khối byte đã nhận ngoài vùng liên tục được xác nhận bởi ACK tích lũy. Nhờ vậy, bên gửi có thể biết vùng nào đã đến và tập trung truyền lại khoảng còn thiếu.

Ví dụ, bên nhận đang chờ byte `1001`. Segment chứa byte `1501–2000` đến nơi, sau đó segment chứa byte `2001–2500` cũng đến. ACK tích lũy vẫn là `1001`, nhưng SACK có thể báo rằng vùng liên tục từ `1501` đến trước `2501` đã được nhận.

~~~mermaid
flowchart TD
    A[Receiver đang chờ byte 1001] --> B[Segment 1001-1500 bị thiếu]
    B --> C[Nhận được vùng 1501-2000]
    C --> D[Nhận được vùng 2001-2500]
    D --> E[ACK tích lũy vẫn là 1001]
    D --> F[SACK báo vùng 1501 đến trước 2501]
~~~

SACK không thay thế ACK tích lũy. Trường Acknowledgment Number vẫn báo byte đầu tiên chưa được nhận liên tục; SACK chỉ bổ sung các khoảng đã nhận ở phía sau điểm còn thiếu.

## 2. Thương lượng khả năng SACK

Hai đầu TCP cần thương lượng khả năng dùng SACK trong quá trình bắt tay. Mỗi đầu có thể gửi tùy chọn **SACK Permitted** trong SYN:

- Kind = 4.
- Length = 2 byte.
- Không có dữ liệu bổ sung.

Nếu cả hai đầu đều quảng bá SACK Permitted trong các segment SYN tương ứng, SACK có thể được dùng trong kết nối. Nếu một đầu không quảng bá tùy chọn này, bên kia không được gửi SACK option như một phần của kết nối đó.

Cần phân biệt hai tùy chọn:

| Tùy chọn | Thời điểm xuất hiện | Vai trò |
|---|---|---|
| SACK Permitted | Chỉ trong SYN/SYN-ACK khi bắt tay | Thương lượng rằng hai đầu hỗ trợ SACK. |
| SACK | Trong các segment sau khi khả năng đã được thương lượng | Báo một hoặc nhiều khối dữ liệu đã nhận. |

SACK là tùy chọn TCP, không phải một cờ TCP độc lập. Vì nó nằm trong header options, header TCP có thể dài hơn 20 byte khi mang SACK.

## 3. Cấu trúc SACK option và cách đọc các block

SACK option có cấu trúc tổng quát:

~~~text
  +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
  | Kind = 5      | Length        | Left Edge of Block 1          |
  +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
  | Right Edge of Block 1         | Left Edge of Block 2          |
  +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
  | Right Edge of Block 2         | ...                           |
  +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
~~~

Mỗi block chiếm 8 byte và gồm hai giá trị 32 bit:

- **Left Edge:** số thứ tự của byte đầu tiên trong block đã nhận.
- **Right Edge:** số thứ tự ngay sau byte cuối cùng trong block đã nhận.

Do đó, block biểu diễn một khoảng nửa mở `[Left Edge, Right Edge)`. Ví dụ, block `[1501, 2501)` xác nhận bên nhận đang có các byte từ `1501` đến `2500`.

Trường Length bao gồm hai byte Kind/Length và 8 byte cho mỗi block. Ví dụ:

| Số block | Độ dài SACK option |
|---:|---:|
| 1 | 10 byte |
| 2 | 18 byte |
| 3 | 26 byte |
| 4 | 34 byte |

Header TCP có tối đa 40 byte dành cho tất cả options. Vì vậy, số block có thể đưa vào một SACK option bị giới hạn; timestamps và các option khác cũng chiếm không gian header. Một segment thường không thể liệt kê mọi vùng đã nhận nếu có nhiều khoảng rời rạc.

Theo khuyến nghị của TCP SACK, block chứa dữ liệu mới nhất vừa đến thường được đặt đầu tiên trong danh sách để bên gửi nhận ra tiến triển mới. Các block còn lại cung cấp thêm thông tin về vùng đã nhận trước đó. Thứ tự block không làm thay đổi ý nghĩa của hai biên trong từng block.

## 4. Ví dụ: một khoảng dữ liệu bị mất

Giả sử bên gửi truyền ba segment có các vùng byte sau:

| Segment | Sequence Number | Payload | Kết quả tại bên nhận |
|---|---:|---|---|
| A | 1001 | 1001–1500 | Bị mất trên đường truyền |
| B | 1501 | 1501–2000 | Đến nơi |
| C | 2001 | 2001–2500 | Đến nơi |

Bên nhận đang chờ `1001`, vì vậy ACK tích lũy vẫn là `1001`. Sau khi B và C đến, bên nhận có thể gửi ACK với SACK block `[1501, 2501)`:

~~~text
ACK = 1001
SACK block 1:
  Left Edge  = 1501
  Right Edge = 2501
~~~

Diễn giải:

- Các byte trước `1001` đã được nhận liên tục.
- Vùng `1001–1500` còn thiếu.
- Vùng `1501–2500` đã được nhận và đang được giữ ngoài thứ tự.
- Bên gửi không cần truyền lại vùng `1501–2500` chỉ vì ACK tích lũy chưa tiến lên; vùng này đã được báo qua SACK.
- Bên gửi nên ưu tiên truyền lại dữ liệu còn thiếu bắt đầu tại `1001`.

~~~mermaid
sequenceDiagram
    participant S as Sender
    participant R as Receiver
    S-xR: Segment Seq 1001, Len 500 (mất)
    S->>R: Segment Seq 1501, Len 500
    R-->>S: ACK 1001, SACK [1501, 2001)
    S->>R: Segment Seq 2001, Len 500
    R-->>S: ACK 1001, SACK [1501, 2501)
    Note over S: Sender biết vùng 1001-1500 còn thiếu
    S->>R: Retransmission Seq 1001, Len 500
    R-->>S: ACK 2501
~~~

Khi vùng bị thiếu đến nơi, bên nhận có thể nối các vùng byte đã lưu thành một luồng liên tục và ACK tích lũy nhảy từ `1001` lên `2501`. ACK tiến lên không phải vì SACK đã thay đổi giá trị ACK, mà vì khoảng trống đã được lấp.

## 5. Ví dụ có nhiều khoảng đã nhận rời rạc

Giả sử bên nhận đang chờ byte `1001`, nhưng các segment sau đến theo thứ tự khác nhau:

| Vùng byte | Trạng thái |
|---|---|
| 1001–1500 | Chưa nhận |
| 1501–2000 | Đã nhận |
| 2001–2500 | Chưa nhận |
| 2501–3000 | Đã nhận |
| 3001–3500 | Đã nhận |

ACK tích lũy vẫn là `1001`. SACK có thể mô tả hai block rời rạc:

| Block | Left Edge | Right Edge | Byte đã nhận |
|---|---:|---:|---|
| 1 | 2501 | 3501 | 2501–3500 |
| 2 | 1501 | 2001 | 1501–2000 |

Receiver có thể gộp hai vùng liền kề `2501–3000` và `3001–3500` thành một block `[2501, 3501)`. Vùng `2001–2500` vẫn thiếu, vì vậy hai block vẫn tách rời nhau.

Khi bên gửi nhận được thông tin này, nó biết hai khoảng đã có ở đầu nhận và hai khoảng còn thiếu. SACK giúp giảm việc truyền lại dữ liệu đã được nhận, nhất là khi nhiều segment bị mất hoặc đến sai thứ tự trong cùng một cửa sổ truyền.

## 6. SACK scoreboard và lựa chọn retransmission

Bên gửi có thể duy trì một cấu trúc gọi là **SACK scoreboard**. Scoreboard ghi lại các khoảng sequence number mà bên nhận đã báo qua SACK. Kết hợp scoreboard với ACK tích lũy, bên gửi có thể ước lượng:

- Vùng nào đã được xác nhận liên tục bằng ACK.
- Vùng nào đã đến nhưng còn nằm sau một khoảng trống, được báo qua SACK.
- Vùng nào chưa có bằng chứng đã đến và có thể cần retransmission.

Ví dụ với ACK `1001`, SACK `[1501, 2501)`:

| Khoảng byte | Thông tin bên gửi có | Hành động có thể cân nhắc |
|---|---|---|
| Trước 1001 | Được ACK tích lũy xác nhận | Có thể giải phóng khỏi hàng đợi truyền lại theo quy tắc TCP. |
| 1001–1500 | Chưa được ACK hoặc SACK | Xem là khoảng thiếu và ưu tiên truyền lại khi thuật toán phục hồi mất gói cho phép. |
| 1501–2500 | Được SACK báo đã nhận | Tránh truyền lại không cần thiết trong lúc thông tin SACK còn hiệu lực. |
| Từ 2501 trở đi | Chưa có thông tin trong ví dụ | Tiếp tục đánh giá theo ACK, SACK và dữ liệu đã gửi. |

SACK không tự quyết định thời điểm truyền lại. TCP vẫn dùng các cơ chế phát hiện mất gói như duplicate ACK, bộ định thời retransmission và thuật toán phục hồi mất gói. SACK cung cấp thông tin phong phú hơn để thuật toán chọn vùng cần gửi lại.

Trong phục hồi mất gói dựa trên SACK, bên gửi có thể truyền lại nhiều segment bị thiếu trong khi vẫn tiếp tục sử dụng thông tin về những vùng đã đến. Điều này hữu ích hơn cách chỉ dựa vào ACK tích lũy trong trường hợp nhiều segment mất trong một cửa sổ dữ liệu.

## 7. Giới hạn và lưu ý khi dùng SACK

### SACK không thay thế ACK tích lũy

Trường Acknowledgment Number vẫn là tín hiệu ACK tích lũy. SACK block không có nghĩa toàn bộ dữ liệu trước Right Edge đã được nhận liên tục. Nếu có khoảng trống, ACK tích lũy không thể vượt qua byte đầu tiên còn thiếu.

### SACK có thể không liệt kê mọi block

Không gian options của TCP bị giới hạn tối đa 40 byte. Khi có nhiều vùng rời rạc, bên nhận chỉ có thể gửi một số block trong một segment SACK. Những segment ACK/SACK sau có thể cập nhật hoặc bổ sung các block.

### Receiver có thể reneging

Theo đặc tả SACK, bên nhận có thể loại bỏ dữ liệu đã báo SACK trước đó khỏi bộ đệm trước khi vùng đó được xác nhận tích lũy. Hiện tượng này gọi là **SACK reneging**. Vì vậy, bên gửi không được xem SACK block là xác nhận cuối cùng để giải phóng dữ liệu chưa được ACK tích lũy khỏi bộ đệm retransmission. Khi ACK tích lũy tiến qua vùng đó, dữ liệu mới được xác nhận liên tục.

### SACK không bảo đảm ứng dụng đã xử lý dữ liệu

SACK mô tả dữ liệu đã được TCP phía nhận tiếp nhận và lưu theo sequence space tại thời điểm báo cáo. Nó không chứng minh ứng dụng đã đọc hoặc xử lý các byte đó. TCP chỉ đưa luồng byte lên ứng dụng theo thứ tự.

### SACK không phải cơ chế bảo mật

SACK là thông tin điều khiển truyền tải. Nó không mã hóa dữ liệu và không xác thực peer. Khi cần bảo vệ nội dung hoặc xác thực, ứng dụng vẫn cần TLS hoặc cơ chế bảo mật phù hợp.

## 8. Quan sát SACK trong Wireshark

Trong Wireshark, chọn một segment TCP rồi mở **Transmission Control Protocol → Options**. Nếu SACK đã được thương lượng và bên nhận báo block, phần options sẽ hiển thị SACK cùng các cặp Left Edge/Right Edge.

Quy trình phân tích:

1. Tìm SYN và SYN-ACK ở đầu stream; xác nhận cả hai đầu quảng bá SACK Permitted.
2. Theo dõi ACK tích lũy trong chiều ngược lại để xác định byte đầu tiên còn thiếu.
3. Mở TCP Options của các ACK để đọc từng SACK block.
4. Chuyển mỗi cặp biên thành khoảng `[Left Edge, Right Edge)`; không trừ hoặc cộng một tùy ý vào Right Edge.
5. Đối chiếu SACK block với các segment dữ liệu đã quan sát để tìm khoảng trống.
6. Tìm retransmission và kiểm tra xem dữ liệu được gửi lại có lấp đúng khoảng thiếu hay không.
7. Khi ACK tích lũy tiến lên, cập nhật vùng đã được xác nhận liên tục và xem các block SACK còn lại có cần thiết nữa không.

Một số display filter hữu ích:

| Filter | Mục đích |
|---|---|
| `tcp.options.sack_le` | Tìm các packet có trường Left Edge của SACK block. |
| `tcp.options.sack_re` | Tìm các packet có trường Right Edge của SACK block. |
| `tcp.analysis.duplicate_ack` | Tìm duplicate ACK thường xuất hiện khi có khoảng trống dữ liệu. |
| `tcp.analysis.retransmission` | Tìm segment được Wireshark nhận diện là retransmission. |
| `tcp.stream == 0` | Giới hạn phân tích trong một TCP stream. |

Tên trường hiển thị có thể thay đổi theo phiên bản Wireshark. Nếu filter không được nhận diện, hãy mở cây TCP Options của packet và tìm option SACK trực tiếp. Một packet capture ở một phía có thể bỏ lỡ segment; do đó, không nên kết luận dữ liệu bị mất chỉ vì không thấy segment tương ứng trong một bản capture đơn lẻ.

## 9. Ví dụ đọc một chuỗi ACK/SACK

Giả sử bên nhận đang chờ byte `5001`. Các segment đến như sau:

| Thứ tự đến | Sequence Number | Payload Length | Khoảng byte |
|---:|---:|---:|---|
| 1 | 6001 | 500 | 6001–6500 |
| 2 | 7001 | 500 | 7001–7500 |
| 3 | 5001 | 500 | 5001–5500 |

Trước khi segment thứ ba đến:

- ACK tích lũy là `5001`.
- Các block đã nhận là `[6001, 6501)` và `[7001, 7501)`.
- Vùng `5001–6000` và `6501–7000` còn thiếu.

Sau khi segment bắt đầu tại `5001` đến:

- Bên nhận có vùng liên tục `5001–5500`, nên ACK tích lũy tiến lên `5501`.
- Vùng `6001–6500` và `7001–7500` vẫn nằm sau khoảng trống `5501–6000` và `6501–7000`.
- SACK có thể tiếp tục báo hai block `[6001, 6501)` và `[7001, 7501)`.

Ví dụ này cho thấy ACK tích lũy có thể tiến lên một phần khi khoảng trống đầu tiên được lấp, trong khi các block SACK vẫn cần thiết để mô tả những vùng rời rạc ở phía sau.

## 10. Những nhầm lẫn thường gặp

- **“SACK là một ACK khác thay thế Acknowledgment Number.”** SACK chỉ bổ sung block đã nhận; ACK tích lũy vẫn cho biết byte tiếp theo còn thiếu.
- **“SACK block `[1501, 2501)` gồm cả byte 2501.”** Right Edge là byte ngay sau block, nên vùng này kết thúc ở byte 2500.
- **“SACK Permitted và SACK là cùng một option.”** SACK Permitted thương lượng trong SYN; SACK mang block dữ liệu trong các segment sau khi đã thương lượng.
- **“Bên gửi có thể xóa ngay dữ liệu đã SACK khỏi retransmission buffer.”** SACK block có thể bị reneging; dữ liệu chưa được ACK tích lũy vẫn phải được giữ theo quy tắc TCP.
- **“SACK tự động truyền lại mọi dữ liệu thiếu.”** SACK cung cấp thông tin; thuật toán phục hồi của TCP quyết định thời điểm và cách retransmit.
- **“SACK chứng minh ứng dụng đã xử lý dữ liệu.”** Nó chỉ mô tả trạng thái tiếp nhận dữ liệu ở TCP phía nhận, không phải xác nhận nghiệp vụ của ứng dụng.

## Ghi nhớ

ACK tích lũy báo byte tiếp theo chưa được nhận liên tục. Khi dữ liệu đến sai thứ tự, SACK bổ sung các block `[Left Edge, Right Edge)` đã nhận ở phía sau khoảng trống. Hai đầu phải thương lượng SACK Permitted trong bắt tay; SACK option sau đó có thể mang nhiều block nhưng bị giới hạn bởi không gian TCP options. Bên gửi dùng thông tin này để duy trì scoreboard và chọn vùng cần truyền lại. SACK không thay thế ACK tích lũy, không bảo đảm ứng dụng đã xử lý dữ liệu và không cho phép giải phóng dữ liệu chưa được ACK tích lũy khỏi bộ đệm retransmission.
