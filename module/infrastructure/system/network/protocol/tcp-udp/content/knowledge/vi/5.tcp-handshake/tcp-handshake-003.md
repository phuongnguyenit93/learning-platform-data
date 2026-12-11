# Initial Sequence Number và đồng bộ số thứ tự

TCP cung cấp cho ứng dụng một luồng byte tin cậy và có thứ tự. Để hai đầu biết byte nào đã được gửi, byte nào đã nhận và byte nào cần truyền lại, mỗi TCP segment mang **Sequence Number**; khi xác nhận dữ liệu, segment còn có thể mang **Acknowledgment Number**. Hai số này là nền tảng của việc đồng bộ luồng byte.

Khi mở một kết nối TCP, mỗi bên tự chọn một **Initial Sequence Number (ISN)** cho chiều dữ liệu do mình gửi. Ba bước bắt tay SYN, SYN-ACK và ACK trao đổi các số ban đầu đó để hai đầu đồng bộ trạng thái. ISN không phải số thứ tự toàn cục của máy tính; nó là điểm bắt đầu của không gian số thứ tự cho một chiều truyền trong một kết nối.

Sau bài học, bạn có thể:

- Giải thích ISN là gì và vì sao mỗi đầu kết nối chọn ISN riêng.
- Đọc Sequence Number và Acknowledgment Number trong TCP header.
- Diễn giải cách SYN, ACK và dữ liệu làm dịch chuyển số thứ tự.
- Tính số thứ tự kế tiếp và ACK kế tiếp, kể cả khi tính đến việc số 32 bit quay vòng.
- Giải thích cách handshake đồng bộ hai chiều dữ liệu và vai trò của số thứ tự trong truyền lại.
- Quan sát ISN, sequence và ACK trong Wireshark, đồng thời nhận biết cách hiển thị số tương đối.

## 1. Sequence Number đánh số byte trong luồng TCP

TCP là giao thức hướng kết nối và hướng luồng byte. Ứng dụng ghi byte vào socket; TCP chia luồng đó thành các segment để truyền. Sequence Number trong mỗi segment xác định vị trí của segment trong không gian số thứ tự của chiều gửi đó. Với segment có payload, đây là số thứ tự của byte dữ liệu đầu tiên; nếu có SYN hoặc FIN, cờ điều khiển cũng tiêu thụ vị trí trong sequence space.

Sequence Number là trường 32 bit, nên giá trị nằm trong khoảng từ 0 đến `2^32 - 1`. Nó đếm byte, không đếm số segment, số lần gọi `send()` hay số thông điệp ứng dụng.

Ví dụ, nếu một segment mang 100 byte bắt đầu tại Sequence Number 1.001, các byte dữ liệu có số thứ tự từ 1.001 đến 1.100. Byte tiếp theo trong luồng sẽ mang số thứ tự 1.101. Nếu TCP chia cùng luồng thành hai segment, số thứ tự vẫn liên tục theo byte:

```text
Luồng byte của ứng dụng:
... 1000 | 1001 1002 1003 ... 1100 | 1101 1102 ...
          <------ 100 byte ------->

TCP segment A: SEQ=1001, payload=100 byte
TCP segment B: SEQ=1101, payload=...
```

Độ dài payload của segment quyết định số thứ tự tiến thêm bao nhiêu. Nếu segment mang 500 byte dữ liệu, byte tiếp theo sau segment có số thứ tự tăng 500.

### Sequence Number trong segment không có dữ liệu

Với một segment thông thường không mang SYN hoặc FIN và không có payload, nó không tiêu thụ thêm số thứ tự. Ví dụ, ACK thuần túy có thể mang Sequence Number bằng số thứ tự kế tiếp mà bên gửi dự định sử dụng, nhưng bản thân ACK đó không làm số thứ tự tiến lên.

SYN và FIN là ngoại lệ quan trọng: mỗi cờ này tiêu thụ một vị trí trong không gian số thứ tự dù segment không mang payload. Quy tắc này giúp việc mở và đóng luồng được xác nhận giống như các vị trí dữ liệu khác.

## 2. Initial Sequence Number (ISN)

Khi bắt đầu một kết nối, mỗi đầu TCP chọn một số 32 bit làm **Initial Sequence Number** cho dữ liệu mà chính đầu đó sẽ gửi. Hai đầu chọn độc lập:

- Máy khách chọn ISN cho chiều máy khách → máy chủ.
- Máy chủ chọn ISN cho chiều máy chủ → máy khách.

Do đó, một kết nối TCP có hai không gian số thứ tự, mỗi không gian có điểm bắt đầu riêng. Không có yêu cầu hai ISN phải bằng nhau hoặc có quan hệ số học với nhau.

Giả sử máy khách chọn ISN `x = 1000`, máy chủ chọn ISN `y = 5000`. Khi bắt tay, hai đầu trao đổi `x` và `y`, nhờ đó mỗi bên biết số thứ tự bắt đầu của luồng nhận từ peer.

ISN được chọn theo thuật toán của TCP stack. Việc tạo ISN cần tính đến tính khó đoán để hạn chế kẻ tấn công ngoài đường truyền giả mạo segment bằng cách đoán số thứ tự hợp lệ. Các triển khai hiện đại thường kết hợp bí mật nội bộ với thông tin kết nối và yếu tố biến đổi theo thời gian để tạo số khó dự đoán. ISN không phải cơ chế mã hóa hay xác thực ứng dụng; nó chỉ là một phần của quản lý số thứ tự TCP.

Việc chọn ISN cũng giúp phân biệt dữ liệu của các lần kết nối khác nhau. Tuy nhiên, ISN không tự nó giải quyết mọi vấn đề segment cũ bị trễ. TCP còn dựa vào tuple kết nối, cửa sổ nhận và các quy tắc trạng thái như TIME_WAIT để xử lý những segment còn sót lại từ kết nối trước.

## 3. Handshake ba bước đồng bộ hai ISN

Trong quy trình mở kết nối TCP thông thường, hai đầu trao đổi số thứ tự ban đầu qua three-way handshake.

```text
Máy khách                                      Máy chủ
   |                                              |
   |  1. SYN, SEQ = x                             |
   |--------------------------------------------->|
   |                                              |
   |  2. SYN + ACK, SEQ = y, ACK = x + 1          |
   |<---------------------------------------------|
   |                                              |
   |  3. ACK, SEQ = x + 1, ACK = y + 1            |
   |--------------------------------------------->|
   |                                              |
   |         Kết nối TCP được thiết lập           |
```

Diễn giải từng bước:

1. **SYN từ máy khách:** máy khách gửi segment có cờ SYN và Sequence Number bằng ISN `x`. SYN thông báo ý định mở kết nối và điểm bắt đầu luồng gửi từ máy khách.
2. **SYN-ACK từ máy chủ:** máy chủ chọn ISN riêng `y`, gửi SYN với Sequence Number `y`, đồng thời đặt ACK bằng `x + 1`. ACK này xác nhận SYN của máy khách.
3. **ACK từ máy khách:** máy khách gửi ACK với Sequence Number `x + 1` và Acknowledgment Number `y + 1`, xác nhận SYN của máy chủ.

Sau bước này, cả hai đầu đã biết ISN của peer và có thể trao đổi dữ liệu theo hai chiều. Việc xác nhận SYN làm số thứ tự kế tiếp tăng một vì SYN chiếm một vị trí trong sequence space.

### Ví dụ với các giá trị cụ thể

Giả sử:

- ISN máy khách `x = 1000`.
- ISN máy chủ `y = 5000`.

| Bước | Hướng | Cờ | Sequence Number | Acknowledgment Number |
|---|---|---|---:|---:|
| 1 | Máy khách → Máy chủ | SYN | 1000 | Không có ý nghĩa xác nhận ở bước mở đầu |
| 2 | Máy chủ → Máy khách | SYN, ACK | 5000 | 1001 |
| 3 | Máy khách → Máy chủ | ACK | 1001 | 5001 |

ACK bằng 1001 nghĩa là máy chủ đã nhận SYN có số thứ tự 1000 và đang chờ vị trí kế tiếp từ máy khách. Tương tự, ACK bằng 5001 ở bước cuối xác nhận SYN có số thứ tự 5000 của máy chủ.

## 4. Vì sao SYN và FIN tiêu thụ số thứ tự?

TCP quản lý dữ liệu, SYN và FIN trong cùng một không gian số thứ tự. Quy tắc này làm cho việc xác nhận và truyền lại có thể sử dụng chung cơ chế ACK.

| Thành phần trong segment | Số vị trí sequence space tiêu thụ |
|---|---:|
| Mỗi byte payload | 1 |
| Cờ SYN được đặt | 1 |
| Cờ FIN được đặt | 1 |
| Cờ ACK đơn thuần | 0 |
| Các cờ điều khiển khác, nếu không kèm dữ liệu/SYN/FIN | 0 |

Một cách tính tổng quát cho số thứ tự kế tiếp sau segment là:

\[
\text{Next SEQ} = \text{SEQ} + \text{Payload Length} + \text{SYN} + \text{FIN}
\]

Trong công thức này, SYN và FIN có giá trị 1 nếu cờ tương ứng được đặt, ngược lại bằng 0. Kết quả được tính theo modulo `2^32`.

Ví dụ, segment có `SEQ=1001`, mang 200 byte payload và không có SYN/FIN sẽ làm số thứ tự kế tiếp thành 1201. Nếu một segment có `SEQ=1201`, mang 50 byte payload và cờ FIN, vị trí kế tiếp là 1252: 50 byte dữ liệu cộng một vị trí cho FIN.

SYN thường không đi cùng FIN trong một segment thông thường. Nếu SYN mang dữ liệu trong cơ chế như TCP Fast Open, vị trí đầu tiên của dữ liệu theo sau vị trí SYN; phần dữ liệu tiếp tục tiêu thụ số thứ tự theo số byte thực tế.

## 5. Acknowledgment Number xác nhận byte kế tiếp được mong đợi

Khi cờ ACK được đặt, trường Acknowledgment Number cho biết **số thứ tự kế tiếp mà bên gửi ACK đang mong đợi từ peer**. Vì vậy, ACK thông thường có tính chất cộng dồn: ACK bằng `n` xác nhận rằng các byte có số thứ tự trước `n` trong vùng liên tục đã nhận được, và bên nhận đang chờ byte `n`.

Ví dụ, nếu bên nhận đã nhận liên tục các byte từ 1001 đến 1200, nó có thể gửi ACK bằng 1201. ACK này không có nghĩa là byte 1201 đã được nhận; nó là byte kế tiếp đang được mong đợi.

```text
Máy gửi:    SEQ=1001, payload 200 byte
            byte 1001 .............. byte 1200

Máy nhận:   ACK=1201
            "Tôi đã nhận liên tục đến 1200; byte kế tiếp tôi cần là 1201"
```

Nếu segment đến sai thứ tự, ACK cộng dồn thường tiếp tục chỉ vị trí đầu tiên còn thiếu. Ví dụ, bên nhận có các byte 1001–1100 và 1201–1300 nhưng chưa nhận 1101–1200. ACK thông thường vẫn có thể là 1101. Khi SACK được sử dụng, bên nhận có thể thông báo thêm các khối dữ liệu đã nhận ngoài vùng liên tục đó.

ACK không xác nhận ứng dụng đã đọc, xử lý hay lưu dữ liệu vào ổ đĩa. Nó xác nhận trạng thái nhận dữ liệu ở tầng TCP. Nếu ứng dụng cần biết thao tác nghiệp vụ đã hoàn tất, ứng dụng phải có phản hồi ở cấp giao thức ứng dụng.

## 6. Số thứ tự quay vòng modulo 2³²

Sequence Number và Acknowledgment Number là trường 32 bit. Khi phép cộng vượt quá `2^32 - 1`, giá trị quay về 0. TCP xử lý số thứ tự theo modulo `2^32`, không coi giá trị 0 là lỗi hoặc là một kết nối mới.

Ví dụ, nếu byte tiếp theo có số thứ tự `2^32 - 2` và bên gửi truyền 4 byte, các byte có số thứ tự lần lượt là:

```text
4294967294
4294967295
0
1
```

Sau 4 byte đó, số thứ tự kế tiếp là 2. Đây là hiện tượng wrap-around bình thường của trường 32 bit.

Để so sánh số thứ tự đúng khi có quay vòng, TCP dùng các phép so sánh theo modulo và dựa vào giới hạn cửa sổ nhận. Không thể luôn dùng phép so sánh số nguyên thông thường như “giá trị lớn hơn thì mới hơn” trên toàn bộ miền 32 bit. Các quy tắc cửa sổ bảo đảm vùng sequence space đang hoạt động đủ nhỏ để phân biệt thứ tự trong phạm vi cần thiết.

## 7. ISN, truyền lại và segment cũ

Nếu SYN đầu tiên bị mất, máy khách có thể truyền lại SYN sau timeout. Lần truyền lại thuộc cùng một nỗ lực mở kết nối nên sử dụng lại ISN đã chọn cho SYN đó. Nếu SYN-ACK bị mất, máy chủ có thể truyền lại SYN-ACK tương ứng. Cơ chế timeout và retransmission giúp handshake tiếp tục khi một số segment bị mất.

Trong giai đoạn truyền dữ liệu, Sequence Number cho phép bên nhận xác định byte nào đã đến, byte nào đang thiếu và dữ liệu nào là bản sao. Nếu một segment bị mất, bên gửi có thể truyền lại vùng byte chưa được xác nhận. Bên nhận có thể loại bỏ hoặc xử lý phần dữ liệu trùng lặp dựa trên trạng thái sequence space của kết nối.

ISN cũng góp phần giảm nguy cơ nhầm segment cũ của một kết nối trước với dữ liệu của kết nối mới dùng cùng cặp địa chỉ/cổng. Tuy nhiên, TCP cần kết hợp nhiều cơ chế:

- **Tuple kết nối:** địa chỉ IP nguồn/đích, cổng nguồn/đích và giao thức xác định luồng TCP.
- **Sequence space và receive window:** giúp xác định segment có nằm trong vùng số thứ tự hợp lệ mà bên nhận đang chờ hay không.
- **TIME_WAIT:** giữ trạng thái sau khi đóng kết nối trong một khoảng thời gian theo quy tắc TCP, giúp xử lý segment trễ và bảo đảm ACK cuối có thể được gửi lại nếu cần.

ISN không phải một ID duy nhất vĩnh viễn và không thay thế các quy tắc trạng thái nói trên.

## 8. Bảo mật và tính khó đoán của ISN

Nếu ISN dễ dự đoán, kẻ tấn công không ở trên đường truyền có thể thử giả mạo segment với địa chỉ nguồn bị giả mạo và số thứ tự đoán được. Nếu segment giả mạo khớp với trạng thái và cửa sổ nhận, nó có thể gây ảnh hưởng đến kết nối trong một số điều kiện.

Vì vậy, TCP stack hiện đại cần tạo ISN khó dự đoán và tránh tái sử dụng không an toàn. Các thuật toán thường dùng bí mật nội bộ cùng thông tin của kết nối và thành phần thay đổi theo thời gian. Mục tiêu là khiến người ngoài không thể suy ra ISN của một kết nối chỉ bằng cách quan sát các kết nối khác.

Một số giới hạn cần hiểu rõ:

- ISN khó đoán giúp giảm một dạng giả mạo TCP ngoài đường truyền; nó không mã hóa dữ liệu.
- ISN không xác thực danh tính người dùng hay máy chủ như TLS hoặc cơ chế xác thực ứng dụng.
- TCP handshake không tự chống được mọi kiểu tấn công từ chối dịch vụ. Ví dụ, SYN flood khai thác việc máy chủ phải giữ tài nguyên cho các yêu cầu mở kết nối chưa hoàn tất; đây là vấn đề quản lý tài nguyên và giảm thiểu tấn công riêng.
- Firewall, TCP stack, cơ chế cookie hoặc proxy có thể tham gia giảm thiểu rủi ro, nhưng không làm thay đổi ý nghĩa cơ bản của Sequence Number và ACK.

## 9. Quan sát ISN và ACK bằng Wireshark

Để xem ISN rõ ràng, hãy bắt đầu capture trước khi mở kết nối TCP mới. Trong Wireshark, lọc các SYN đầu tiên bằng:

```text
tcp.flags.syn == 1 && tcp.flags.ack == 0
```

Đây thường là segment SYN khởi tạo từ một phía. Tiếp theo, lọc SYN-ACK:

```text
tcp.flags.syn == 1 && tcp.flags.ack == 1
```

Mở từng packet và ghi lại các trường:

| Trường | Cần quan sát |
|---|---|
| Source / Destination | Xác định chiều truyền của segment |
| Sequence Number | ISN trong SYN đầu tiên; số thứ tự byte tiếp theo trong các segment dữ liệu |
| Acknowledgment Number | Byte kế tiếp mà phía gửi ACK đang mong đợi từ peer |
| Flags | Phân biệt SYN, SYN-ACK, ACK, FIN và RST |
| TCP Segment Len | Số byte payload TCP mà Wireshark xác định cho segment |

### Relative Sequence Numbers trong Wireshark

Wireshark thường bật chế độ **Relative Sequence Numbers** để số hiển thị dễ đọc hơn. Thay vì hiển thị giá trị ISN 32 bit, công cụ có thể hiển thị số tương đối bắt đầu gần 0 cho mỗi chiều. Vì vậy, bạn có thể thấy SYN có `Seq=0`, SYN-ACK có `Seq=0` và ACK xác nhận `Ack=1`, dù giá trị thô trên dây khác.

Đây là cách hiển thị thuận tiện, không phải giá trị thực được gửi trong TCP header. Khi cần đối chiếu byte thô, kiểm tra tùy chọn Relative Sequence Numbers trong phần TCP preferences hoặc xem trường raw sequence number mà phiên bản Wireshark cung cấp.

Một quy trình quan sát:

1. Bắt đầu capture trước khi tạo kết nối mới.
2. Mở một kết nối TCP đến dịch vụ thử nghiệm.
3. Tìm SYN đầu tiên và ghi ISN của máy khởi tạo.
4. Tìm SYN-ACK cùng luồng, kiểm tra ISN phía kia và ACK bằng ISN máy khởi tạo cộng một.
5. Tìm ACK thứ ba, kiểm tra ACK bằng ISN máy chủ cộng một.
6. Quan sát segment dữ liệu tiếp theo để xác nhận sequence number bắt đầu sau SYN.

Nếu capture bắt đầu sau khi handshake đã hoàn tất, bạn không thể khôi phục chắc chắn cả hai ISN ban đầu chỉ từ những segment dữ liệu đang có, trừ khi capture hoặc công cụ đã lưu đủ ngữ cảnh trước đó.

## 10. Ví dụ phân tích một luồng TCP

Giả sử Wireshark hiển thị số tương đối và một kết nối có các segment sau:

| Packet | Hướng | Cờ | Seq tương đối | Ack tương đối | Payload |
|---|---|---|---:|---:|---:|
| 1 | Client → Server | SYN | 0 | — | 0 byte |
| 2 | Server → Client | SYN, ACK | 0 | 1 | 0 byte |
| 3 | Client → Server | ACK | 1 | 1 | 0 byte |
| 4 | Client → Server | ACK, PSH | 1 | 1 | 300 byte |
| 5 | Server → Client | ACK | 1 | 301 | 0 byte |

Giải thích:

- Packet 1 dùng số thứ tự tương đối 0 cho SYN của client. SYN chiếm một vị trí.
- Packet 2 dùng số thứ tự tương đối 0 cho SYN của server và ACK 1 để xác nhận SYN client.
- Packet 3 xác nhận SYN server bằng ACK 1; sequence number của client đã tiến lên 1.
- Packet 4 gửi 300 byte bắt đầu ở sequence 1. Byte cuối là 300, nên byte tiếp theo được mong đợi là 301.
- Packet 5 có ACK 301, nghĩa là server đã nhận liên tục đến byte 300 và đang chờ byte 301 từ client.

Ví dụ cho thấy SYN tiêu thụ một số thứ tự trước khi byte dữ liệu đầu tiên được gửi. ACK xác nhận byte kế tiếp cần nhận, không phải byte cuối cùng đã nhận.

## 11. Những nhầm lẫn thường gặp

- **“Sequence Number đếm số segment.”** Không đúng. TCP đánh số byte trong luồng; một segment có thể mang nhiều byte và làm số thứ tự tăng theo payload length.
- **“Hai đầu TCP dùng cùng một ISN.”** Không đúng. Mỗi đầu chọn ISN riêng cho chiều dữ liệu mình gửi.
- **“ACK=1001 nghĩa là byte 1001 đã nhận.”** ACK=1001 thường có nghĩa byte 1001 là byte kế tiếp đang được mong đợi; các byte trước đó trong vùng liên tục đã được xác nhận.
- **“SYN không mang payload nên không ảnh hưởng Sequence Number.”** Không đúng. SYN tiêu thụ một vị trí sequence space dù không có payload.
- **“ACK thuần túy làm tăng số thứ tự.”** Không. ACK đơn thuần không tiêu thụ sequence space; payload, SYN và FIN mới làm số thứ tự tiến lên.
- **“ISN là mã định danh kết nối vĩnh viễn.”** Không. ISN là điểm bắt đầu của sequence space cho một chiều trong một kết nối; kết nối còn được xác định bằng tuple và trạng thái TCP.
- **“Sequence Number không thể quay về 0.”** Có thể. Trường 32 bit quay vòng modulo `2^32`.
- **“Wireshark hiển thị Seq=0 nghĩa là trên dây gửi số 0.”** Chưa chắc. Công cụ thường hiển thị số tương đối; cần xem raw value nếu muốn biết số trên dây.
- **“ACK chứng minh ứng dụng đã xử lý dữ liệu.”** Không. ACK xác nhận TCP đã nhận dữ liệu theo sequence space; ứng dụng có thể chưa đọc hoặc chưa xử lý.

## 12. Bài thực hành

1. **Tính ACK của handshake:** chọn một SYN có ISN bất kỳ trong capture. Tính giá trị ACK dự kiến của SYN-ACK và đối chiếu với packet thực tế.
2. **Tính số thứ tự sau payload:** chọn một segment có payload dài `N` byte. Tính sequence number kế tiếp bằng `SEQ + N`, đồng thời xét SYN/FIN nếu cờ được đặt.
3. **Quan sát hai chiều độc lập:** xác định ISN của client và server. Giải thích vì sao chúng không cần giống nhau và vì sao mỗi chiều có sequence space riêng.
4. **So sánh relative và raw:** bật/tắt chế độ Relative Sequence Numbers trong Wireshark preferences và so sánh cách hiển thị của cùng một luồng.
5. **Quan sát retransmission:** trong một lab có kiểm soát, tạo tình huống mất segment hoặc dùng capture có sẵn thể hiện retransmission. Kiểm tra segment truyền lại dùng cùng vùng sequence number nào và ACK thay đổi ra sao.
6. **Tính wrap-around:** lấy một sequence number gần `2^32 - 1`, cộng số byte payload và xác định giá trị sau khi quay vòng.

Chỉ bắt gói và thử nghiệm trên thiết bị hoặc mạng bạn được phép quan sát. Khi ghi kết quả, nêu rõ số hiển thị là relative hay raw, chiều truyền và độ dài payload.

## 13. Kiểm tra mức độ nắm vững

Trước khi chuyển sang các cơ chế ACK và retransmission chuyên sâu, hãy tự trả lời:

- [ ] ISN là gì và mỗi đầu TCP chọn ISN cho chiều nào?
- [ ] Vì sao Sequence Number đếm byte thay vì đếm segment?
- [ ] Ba bước SYN, SYN-ACK và ACK trao đổi hai ISN như thế nào?
- [ ] Vì sao ACK trong SYN-ACK bằng ISN của client cộng một?
- [ ] Acknowledgment Number biểu thị byte nào đang được mong đợi?
- [ ] Payload dài 200 byte làm sequence space tiến thêm bao nhiêu?
- [ ] SYN và FIN tiêu thụ bao nhiêu vị trí sequence space?
- [ ] Vì sao số thứ tự 32 bit cần được tính modulo `2^32`?
- [ ] ISN khó đoán giúp giảm rủi ro nào và không cung cấp những bảo đảm nào?
- [ ] Làm sao phân biệt relative sequence number với raw sequence number trong Wireshark?

Bạn đã nắm vững chủ đề khi có thể đọc một handshake, xác định ISN độc lập của hai đầu, tính đúng ACK kế tiếp và giải thích cách sequence space theo dõi byte dữ liệu trong suốt vòng đời kết nối.

## Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| Sequence Number | Số thứ tự của byte đầu tiên trong payload TCP của segment; SYN/FIN cũng tiêu thụ vị trí trong sequence space |
| Initial Sequence Number (ISN) | Số thứ tự ban đầu do một đầu TCP chọn cho chiều dữ liệu mình gửi |
| Acknowledgment Number | Số thứ tự kế tiếp mà bên gửi ACK đang mong đợi từ peer |
| Sequence space | Không gian số 32 bit dùng để đánh số byte, tính modulo `2^32` |
| SYN | Cờ mở kết nối và đồng bộ số thứ tự ban đầu; tiêu thụ một vị trí |
| FIN | Cờ kết thúc chiều gửi; tiêu thụ một vị trí |
| Cumulative ACK | ACK xác nhận vùng byte liên tục đã nhận và chỉ ra byte kế tiếp đang chờ |
| Retransmission | Gửi lại dữ liệu chưa được xác nhận hoặc segment điều khiển bị mất |
| Relative Sequence Number | Cách công cụ hiển thị số thứ tự tương đối để dễ đọc luồng |
| TIME_WAIT | Trạng thái TCP sau đóng kết nối giúp xử lý segment trễ và ACK cuối |
