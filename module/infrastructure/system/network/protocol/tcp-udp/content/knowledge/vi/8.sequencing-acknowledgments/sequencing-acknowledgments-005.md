# Tràn vòng số thứ tự và so sánh trong không gian tuần hoàn

TCP dùng trường Sequence Number và Acknowledgment Number dài 32 bit để đánh số byte trong mỗi chiều của luồng dữ liệu. Vì trường chỉ có 32 bit, giá trị lớn nhất là `2^32 - 1`; sau đó số thứ tự quay về 0. Đây là **tràn vòng (wrap-around)** có chủ đích, không phải lỗi kết nối.

Điểm khó là số thứ tự TCP nằm trên một vòng tròn, không nằm trên một trục số nguyên tăng mãi. Khi so sánh hai số gần điểm quay vòng, phép so sánh số nguyên thông thường có thể cho kết quả ngược. TCP dùng phép toán tuần hoàn modulo `2^32` và giới hạn kích thước cửa sổ đang hoạt động để xác định byte nào cũ hơn, mới hơn hoặc nằm trong vùng nhận hợp lệ.

Sau bài học, bạn có thể:

- Giải thích vì sao Sequence Number và ACK quay vòng modulo `2^32`.
- Tính số thứ tự kế tiếp khi một segment đi qua ranh giới `0xFFFFFFFF`.
- So sánh hai số thứ tự gần điểm wrap-around mà không dùng phép so sánh số nguyên thông thường.
- Giải thích quy tắc nửa không gian `2^31` và trường hợp hai số cách nhau đúng nửa vòng.
- Kiểm tra một sequence number có nằm trong receive window hay không khi cửa sổ đi qua điểm quay vòng.
- Phân tích ACK cộng dồn, retransmission và dữ liệu đến sai thứ tự qua wrap-around.
- Quan sát số thứ tự tương đối và raw sequence number trong Wireshark.

## 1. Không gian số thứ tự 32 bit

Sequence Number và Acknowledgment Number trong TCP header là các số nguyên không dấu dài 32 bit. Chúng có `2^32` giá trị khác nhau, từ 0 đến `4.294.967.295` (tương đương `0x00000000` đến `0xFFFFFFFF`).

Khi cần tăng số thứ tự, TCP tính theo modulo `2^32`:

\[
\text{next} = (\text{current} + \text{amount}) \bmod 2^{32}
\]

Ví dụ, nếu số thứ tự hiện tại là `2^32 - 2` và cần tiến thêm 4 vị trí, kết quả là 2. Các giá trị đi qua lần lượt là:

```text
... 4294967293
    4294967294
    4294967295
    0
    1
    2
    3 ...
```

Không có khoảng trống dữ liệu khi số thứ tự quay về 0. Byte tiếp theo sau `0xFFFFFFFF` chính là byte có số thứ tự `0x00000000`.

### Sequence Number đếm byte, không đếm packet

Nếu một TCP segment mang 1.000 byte payload, sequence space tiến thêm 1.000 vị trí. Nếu segment mang SYN hoặc FIN, mỗi cờ này tiêu thụ thêm một vị trí; ACK đơn thuần không tiêu thụ sequence space.

Số thứ tự kế tiếp sau một segment có thể tính bằng:

\[
\text{Next SEQ} = (\text{SEQ} + \text{Payload Length} + \text{SYN} + \text{FIN}) \bmod 2^{32}
\]

Trong đó SYN và FIN nhận giá trị 1 nếu cờ tương ứng được đặt, nếu không thì bằng 0. Công thức này giúp kiểm tra cả dữ liệu lẫn segment điều khiển.

Ví dụ: segment có `SEQ=0xFFFFFFFC`, payload dài 8 byte, không có SYN/FIN. Các byte mang số thứ tự `0xFFFFFFFC`, `0xFFFFFFFD`, `0xFFFFFFFE`, `0xFFFFFFFF`, `0`, `1`, `2`, `3`; số thứ tự kế tiếp là `4`.

## 2. Vì sao phép so sánh thông thường bị sai?

Trên một trục số nguyên, ta thường nói số lớn hơn là mới hơn. Điều này không còn đúng khi số thứ tự quay vòng. Giả sử:

- Một byte cũ có sequence number `0xFFFFFFFE`.
- Byte mới tiếp theo sau khi quay vòng có sequence number `0x00000002`.

Theo số nguyên không dấu, `0x00000002` nhỏ hơn `0xFFFFFFFE`. Nhưng trên luồng TCP, `0x00000002` nằm sau `0xFFFFFFFE` chỉ 4 vị trí. Nếu dùng phép so sánh số nguyên thông thường, ta sẽ kết luận ngược thứ tự.

Hãy hình dung các số thứ tự nằm trên một vòng tròn:

```text
                 0x00000000
                       |
          0xFFFFFFFF   |   0x00000001
                 \     |     /
                  \    |    /
                   \   |   /
                    (vòng)
                   /       \
                  /         \
       0xFFFFFFFE             0x00000002
```

Vị trí tương đối trên vòng mới cho biết thứ tự. Để so sánh đúng, cần biết hai giá trị đang được so sánh thuộc vùng hoạt động nào và khoảng cách giữa chúng có nhỏ hơn nửa vòng hay không.

## 3. Quy tắc nửa không gian: `2^31`

Với không gian số 32 bit, nửa vòng có độ dài:

\[
2^{31} = 2.147.483.648
\]

Nếu hai số thứ tự khác nhau ít hơn nửa vòng, có thể xác định số nào đứng trước số nào theo chiều tiến của sequence space. Nếu khoảng cách đúng bằng `2^31`, hai số nằm đối diện nhau trên vòng tròn; chỉ từ hai giá trị đó không thể xác định hướng nào là cũ hơn. Trường hợp này được gọi là **ambiguous half-range**.

Với hai số `a` và `b`, tính hiệu tuần hoàn:

\[
d = (a - b) \bmod 2^{32}
\]

Diễn giải trong điều kiện khoảng cách thực tế nhỏ hơn nửa không gian:

| Giá trị `d` | Diễn giải |
|---|---|
| `0` | `a` và `b` bằng nhau |
| `1` đến `2^31 - 1` | `a` nằm sau `b` trong sequence space |
| `2^31` | Không thể xác định thứ tự chỉ từ hai số này |
| `2^31 + 1` đến `2^32 - 1` | `a` nằm trước `b` trong sequence space |

Đây là quy tắc so sánh số thứ tự tuần hoàn. Nó chỉ có ý nghĩa khi các giá trị đang xét thuộc cùng một luồng TCP và khoảng cách cần so sánh nằm trong phạm vi được giới hạn bởi giao thức. Không được dùng nó để so sánh sequence number của hai kết nối khác nhau.

### Ví dụ so sánh qua điểm wrap-around

Xét `a = 0xFFFFFFFE` và `b = 0x00000002`:

\[
(a-b) \bmod 2^{32} = 2^{32} - 4
\]

Hiệu nằm trong nửa trên của vòng, nên `a` đứng trước `b`. Ngược lại:

\[
(b-a) \bmod 2^{32} = 4
\]

Hiệu bằng 4 cho thấy `b` chỉ đứng sau `a` bốn vị trí.

Nếu hai giá trị cách nhau đúng `0x80000000`, không thể chọn một chiều làm thứ tự trước/sau chỉ từ hai giá trị đó. Một triển khai hoặc thuật toán so sánh cần bảo đảm trường hợp này không xuất hiện trong phạm vi sequence space đang hoạt động.

## 4. TCP giữ cửa sổ hoạt động nhỏ hơn nửa không gian

TCP không cần phân biệt thứ tự trên toàn bộ `2^32` giá trị cùng một lúc. Nó chỉ cần quản lý một vùng byte đang gửi hoặc đang nhận. **Receive window** xác định vùng sequence number mà bên nhận sẵn sàng chấp nhận; **send window** giới hạn dữ liệu đã gửi nhưng chưa được xác nhận. Các cửa sổ này nhỏ hơn nửa không gian số thứ tự, nhờ đó quy tắc so sánh tuần hoàn không bị mơ hồ.

Trong TCP, các biến trạng thái thường được mô tả như sau:

| Biến | Ý nghĩa |
|---|---|
| `SND.UNA` | Số thứ tự đầu tiên chưa được xác nhận ở phía gửi |
| `SND.NXT` | Số thứ tự kế tiếp mà phía gửi dự định sử dụng |
| `RCV.NXT` | Số thứ tự kế tiếp mà phía nhận đang mong đợi |
| `RCV.WND` | Kích thước cửa sổ nhận được quảng bá |
| `SEG.SEQ` | Sequence Number của segment đang xét |
| `SEG.ACK` | Acknowledgment Number của segment, nếu cờ ACK có hiệu lực |
| `SEG.LEN` | Độ dài sequence space mà segment chiếm, gồm payload và vị trí SYN/FIN nếu có |

Một cách hình dung cửa sổ nhận là khoảng nửa mở:

\[
[\text{RCV.NXT},\; \text{RCV.NXT} + \text{RCV.WND})
\]

Điểm cuối được tính modulo `2^32`. Nếu cửa sổ đi qua `0xFFFFFFFF`, nó tiếp tục ở đầu vòng tại 0. Một sequence number nằm trong cửa sổ nếu khoảng cách tuần hoàn từ `RCV.NXT` đến nó nhỏ hơn `RCV.WND`, với điều kiện độ dài cửa sổ nhỏ hơn nửa không gian.

Ví dụ, giả sử:

- `RCV.NXT = 0xFFFFFFFC`.
- `RCV.WND = 8` byte.

Cửa sổ nhận gồm các vị trí:

```text
0xFFFFFFFC
0xFFFFFFFD
0xFFFFFFFE
0xFFFFFFFF
0x00000000
0x00000001
0x00000002
0x00000003
```

Sequence number `0x00000001` nằm trong cửa sổ vì nó cách `RCV.NXT` năm vị trí theo chiều tiến của vòng. `0x00000004` nằm ngay ngoài cửa sổ vì khoảng cách là 8, trong khi khoảng cửa sổ là nửa mở và không bao gồm điểm cuối.

### Vì sao cửa sổ không được bằng hoặc lớn hơn nửa vòng?

Nếu một cửa sổ có độ dài bằng hoặc lớn hơn `2^31`, một giá trị có thể đồng thời được hiểu là nằm trước hoặc sau điểm tham chiếu theo hai hướng trên vòng. Điều này làm mơ hồ việc phân biệt dữ liệu mới, dữ liệu cũ và segment trễ.

TCP Window Scale mở rộng kích thước cửa sổ nhận vượt quá 65.535 byte, nhưng giới hạn shift count tối đa là 14. Với trường Window 16 bit, giá trị quảng bá lớn nhất sau scaling là `65.535 × 2^14`, vẫn nhỏ hơn `2^31`. Điều này giữ cửa sổ trong phạm vi an toàn cho phép so sánh sequence number.

## 5. ACK cộng dồn khi luồng đi qua wrap-around

ACK trong TCP thường xác nhận cộng dồn: Acknowledgment Number chỉ byte kế tiếp mà bên nhận đang chờ. Quy tắc này không thay đổi khi sequence number quay vòng.

Giả sử bên nhận đang chờ `RCV.NXT = 0xFFFFFFFC`. Bên gửi truyền 8 byte, từ `0xFFFFFFFC` đến `0x00000003`. Nếu nhận đủ liên tục, bên nhận gửi:

```text
ACK = 0x00000004
```

ACK bằng 4 không phải quay lùi về đầu luồng. Nó xác nhận tám vị trí vừa nhận qua điểm wrap-around và cho biết byte tiếp theo cần là 4.

Nếu dữ liệu bị thiếu ở giữa, ACK cộng dồn tiếp tục chỉ vị trí đầu tiên còn thiếu. Ví dụ bên nhận có các byte `0xFFFFFFFC`, `0xFFFFFFFD`, `0x00000000` và `0x00000001`, nhưng chưa có `0xFFFFFFFE` và `0xFFFFFFFF`. ACK vẫn có thể là `0xFFFFFFFE`. Các byte sau khoảng trống có thể được giữ tạm trong buffer; nếu SACK được thương lượng, bên nhận có thể thông báo các khối dữ liệu đã nhận ngoài vùng liên tục.

Khi dữ liệu bị truyền lại, nó dùng lại vùng sequence number ban đầu. Việc sequence number đã quay vòng không làm thay đổi nguyên tắc này: retransmission phải khớp với byte range chưa được xác nhận trong sequence space hiện hành.

## 6. Tràn vòng có thể xảy ra trong một kết nối bình thường

Không gian 32 bit chứa hơn 4 tỷ vị trí byte. Ở tốc độ thấp, có thể lâu mới quay vòng; ở tốc độ cao, wrap-around xảy ra thường xuyên hơn.

Nếu một chiều truyền dữ liệu liên tục với tốc độ xấp xỉ 1 gigabit/giây, tốc độ lý thuyết là khoảng 125 triệu byte/giây. Một vòng `2^32` byte mất khoảng:

\[
\frac{2^{32}}{125.000.000} \approx 34,4\text{ giây}
\]

Ở tốc độ 10 gigabit/giây, thời gian lý thuyết giảm còn khoảng 3,4 giây. Đây là phép tính minh họa dựa trên tốc độ payload liên tục; tốc độ thực tế phụ thuộc overhead, congestion control, cửa sổ, RTT và ứng dụng.

Vì vậy, một kết nối TCP tồn tại lâu và truyền nhiều dữ liệu chắc chắn có thể đi qua điểm wrap-around, thậm chí nhiều lần. TCP được thiết kế để xử lý điều đó bình thường. Việc thấy sequence number nhỏ sau một sequence number rất lớn không tự nó cho thấy kết nối bị reset hoặc capture sai.

## 7. Mô phỏng phép so sánh tuần hoàn bằng Python

Đoạn code sau minh họa phép so sánh hai số 32 bit theo quy tắc nửa không gian. Hàm giả định hai giá trị thuộc cùng một sequence space và khoảng cách thực tế giữa chúng nhỏ hơn `2^31`. Trường hợp đúng nửa vòng được báo là mơ hồ.

```python
MASK = 0xFFFFFFFF
HALF = 0x80000000


def seq_before(a: int, b: int) -> bool:
    """Return True when a is before b in 32-bit serial space."""
    distance = (a - b) & MASK

    if distance == HALF:
        raise ValueError("Hai sequence number cách nhau đúng nửa vòng")

    return distance > HALF


def seq_in_window(seq: int, start: int, length: int) -> bool:
    """Check membership in [start, start + length) modulo 2^32."""
    if not 0 <= length < HALF:
        raise ValueError("Window length phải nhỏ hơn 2^31")

    distance = (seq - start) & MASK
    return distance < length


print(seq_before(0xFFFFFFFE, 0x00000002))  # True
print(seq_before(0x00000002, 0xFFFFFFFE))  # False

window_start = 0xFFFFFFFC
window_length = 8
print(seq_in_window(0x00000001, window_start, window_length))  # True
print(seq_in_window(0x00000004, window_start, window_length))  # False
```

Hàm `seq_before(a, b)` tính hiệu `a - b` theo modulo `2^32`. Nếu hiệu nằm trong nửa trên của vòng, `a` được xem là đứng trước `b`. Nếu hiệu bằng đúng `2^31`, hướng so sánh không xác định nên code báo lỗi.

Hàm `seq_in_window()` tính khoảng cách từ đầu cửa sổ đến sequence number cần kiểm tra. Vì cửa sổ là khoảng nửa mở, khoảng cách phải nhỏ hơn chiều dài cửa sổ. Hàm từ chối cửa sổ có độ dài bằng hoặc lớn hơn nửa không gian.

Đây là code minh họa phép toán serial number, không phải TCP stack hoàn chỉnh. Một triển khai TCP cần xử lý đầy đủ trạng thái kết nối, SYN/FIN, ACK hợp lệ, segment length, cửa sổ gửi/nhận và các quy tắc chấp nhận segment theo đặc tả TCP.

## 8. Quan sát wrap-around trong Wireshark

Wireshark thường hiển thị **Relative Sequence Numbers** để người đọc dễ theo dõi luồng. Trong chế độ này, số thứ tự có thể bắt đầu từ 0 hoặc 1 theo cách quy đổi tương đối của công cụ, thay vì raw 32 bit trên dây. Vì thế, bạn có thể không thấy giá trị gần `0xFFFFFFFF` dù kết nối thực tế đã wrap-around.

Để quan sát số thô, mở TCP preferences và tắt tùy chọn Relative Sequence Numbers (tên mục có thể khác đôi chút theo phiên bản). Sau đó chọn một TCP stream và xem trường Sequence Number cùng Acknowledgment Number trong packet details.

Các display filter hữu ích:

| Filter | Mục đích |
|---|---|
| `tcp` | Hiển thị packet TCP |
| `tcp.stream == 0` | Giới hạn vào một luồng cụ thể; thay `0` bằng số stream cần xem |
| `tcp.seq` | Tìm packet có trường sequence number được giải mã |
| `tcp.ack` | Tìm packet có trường acknowledgment number được giải mã |
| `tcp.len > 0` | Tìm segment có payload |
| `tcp.analysis.retransmission` | Tìm retransmission mà Wireshark nhận diện |
| `tcp.analysis.out_of_order` | Tìm segment Wireshark nhận diện đến sai thứ tự |

Quy trình quan sát:

1. Chọn một TCP stream có lượng dữ liệu lớn hoặc dùng một capture lab được tạo để đi qua wrap-around.
2. Xác định chiều truyền và ghi lại raw sequence number của các segment liên tiếp.
3. Tìm đoạn mà giá trị đi từ gần `0xFFFFFFFF` về các giá trị nhỏ.
4. Tính khoảng cách tuần hoàn giữa hai segment để xác nhận chúng liên tiếp theo byte.
5. Kiểm tra ACK qua ranh giới wrap-around và so sánh với byte kế tiếp được mong đợi.
6. Tìm retransmission hoặc segment out-of-order, xác định byte range bằng phép toán modulo thay vì so sánh số nguyên thông thường.

Các filter trường số có thể không thể hiện đầy đủ mọi trường hợp wrap-around chỉ bằng một điều kiện lớn hơn/nhỏ hơn. Thường dễ hiểu hơn khi lọc theo stream, hiển thị raw value và kiểm tra chuỗi packet liên tiếp.

## 9. Những nhầm lẫn thường gặp

- **“Sequence Number giảm về 0 nghĩa là kết nối khởi động lại.”** Không đúng. Giá trị quay về 0 là wrap-around bình thường của trường 32 bit.
- **“Số nguyên lớn hơn luôn mới hơn.”** Không đúng gần điểm wrap-around. Cần so sánh theo modulo và quy tắc nửa không gian.
- **“Hai số cách nhau đúng `2^31` vẫn có thứ tự xác định.”** Không đúng. Chúng nằm đối diện nhau trên vòng và mơ hồ nếu chỉ xét hai giá trị.
- **“TCP phải giữ toàn bộ `2^32` byte trong buffer mới quay vòng.”** Không đúng. Sequence number là bộ đếm modulo; wrap-around có thể xảy ra khi dữ liệu đã được xác nhận và buffer đã được giải phóng từ lâu.
- **“Receive window có thể chiếm toàn bộ không gian số.”** Không đúng. Cửa sổ phải nhỏ hơn nửa không gian để phép so sánh tuần hoàn không mơ hồ.
- **“ACK nhỏ hơn SEQ trước đó là lỗi.”** Không nhất thiết. ACK có thể đi qua wrap-around giống sequence number.
- **“SACK thay thế quy tắc sequence number.”** Không. SACK mô tả thêm các khối đã nhận; các khối vẫn được xác định bằng sequence number tuần hoàn.
- **“Relative Sequence Number trong Wireshark là raw value trên dây.”** Không đúng. Relative là cách hiển thị đã quy đổi; cần tắt chế độ này để kiểm tra raw number.
- **“Một retransmission sau wrap-around phải dùng số lớn hơn.”** Không đúng. Nó dùng lại đúng byte range chưa được xác nhận, kể cả khi range đó nằm gần ranh giới quay vòng.

## 10. Bài thực hành

1. **Tính wrap-around:** bắt đầu từ `0xFFFFFFFC`, cộng lần lượt 1, 2, 4 và 8. Ghi lại kết quả theo modulo `2^32`.
2. **So sánh hai sequence number:** dùng `0xFFFFFFFE` và `0x00000002`. Tính hiệu theo hai chiều và giải thích vì sao số nhỏ hơn theo số nguyên lại mới hơn theo sequence space.
3. **Kiểm tra nửa vòng:** chọn hai giá trị cách nhau `0x80000000`. Giải thích vì sao không thể kết luận thứ tự trước/sau chỉ từ hai giá trị đó.
4. **Kiểm tra cửa sổ qua wrap-around:** dùng `RCV.NXT=0xFFFFFFFC`, `RCV.WND=8`. Liệt kê các sequence number trong cửa sổ và thử code `seq_in_window()` với điểm đầu, điểm cuối và các giá trị nằm hai phía ranh giới.
5. **ACK qua wrap-around:** giả sử bên nhận đang chờ `0xFFFFFFFC` và nhận đủ 8 byte liên tục. Tính ACK kế tiếp và giải thích ý nghĩa của ACK bằng 4.
6. **Quan sát capture:** mở capture có lượng dữ liệu lớn hoặc tạo lab phù hợp. Tắt Relative Sequence Numbers, theo dõi raw SEQ/ACK qua điểm wrap-around và tìm retransmission nếu có.

Chỉ tạo lưu lượng thử nghiệm trong môi trường bạn kiểm soát. Khi ghi kết quả, nêu rõ sequence number là raw hay relative, chiều truyền, payload length và phép tính modulo đã sử dụng.

## 11. Kiểm tra mức độ nắm vững

Trước khi chuyển sang nội dung sequencing/ACK tiếp theo, hãy tự trả lời:

- [ ] Vì sao trường Sequence Number chỉ có 32 bit và quay vòng modulo `2^32`?
- [ ] Nếu `SEQ=0xFFFFFFFC` và payload dài 8 byte, số thứ tự kế tiếp là bao nhiêu?
- [ ] Vì sao phép so sánh số nguyên không dấu có thể cho kết quả sai qua wrap-around?
- [ ] Nửa không gian 32 bit có độ dài bao nhiêu?
- [ ] Vì sao hai số cách nhau đúng `2^31` không có thứ tự xác định?
- [ ] Làm thế nào xác định một sequence number có nằm trong cửa sổ nhận qua wrap-around?
- [ ] Vì sao TCP giới hạn cửa sổ nhỏ hơn nửa sequence space?
- [ ] ACK cộng dồn hoạt động thế nào khi ACK value quay về 0?
- [ ] Vì sao retransmission phải dùng lại byte range ban đầu?
- [ ] Làm thế nào phân biệt raw và relative sequence number trong Wireshark?

Bạn đã nắm vững chủ đề khi có thể tính số thứ tự qua điểm quay vòng, so sánh hai giá trị theo nửa không gian, kiểm tra receive window và giải thích được ACK/retransmission mà không nhầm wrap-around với lỗi kết nối.

## Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| Wrap-around | Hiện tượng số thứ tự 32 bit quay từ `0xFFFFFFFF` về 0 |
| Modulo arithmetic | Phép toán trong đó kết quả được lấy phần dư theo một modulus, ở đây là `2^32` |
| Sequence space | Vòng gồm `2^32` vị trí số thứ tự của một chiều TCP |
| Half-space | Nửa không gian số thứ tự, có độ dài `2^31` |
| Ambiguous half-range | Trường hợp hai số cách nhau đúng nửa vòng nên không xác định được thứ tự chỉ từ hai giá trị |
| Receive window | Vùng sequence number mà bên nhận sẵn sàng chấp nhận |
| `RCV.NXT` | Byte kế tiếp mà TCP nhận đang mong đợi |
| `RCV.WND` | Kích thước cửa sổ nhận được quảng bá |
| Cumulative ACK | ACK xác nhận vùng byte liên tục và chỉ ra byte kế tiếp đang chờ |
| Relative Sequence Number | Giá trị sequence/ACK được công cụ quy đổi để dễ đọc luồng |
