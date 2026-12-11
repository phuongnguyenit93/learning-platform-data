# Delayed ACK Timer

TCP dùng ACK để cho bên gửi biết những byte nào đã được nhận liên tục. Nếu gửi một ACK riêng cho từng segment, số packet điều khiển có thể tăng đáng kể, đặc biệt với ứng dụng truyền nhiều segment nhỏ. **Delayed ACK** cho phép bên nhận chờ trong một khoảng thời gian ngắn trước khi gửi ACK, với hy vọng sẽ xác nhận được thêm dữ liệu hoặc gộp ACK vào một segment dữ liệu gửi ngược chiều.

Khoảng chờ này được quản lý bởi **Delayed ACK Timer**. Nếu segment tiếp theo đến trước khi timer hết hạn, bên nhận có thể xác nhận nhiều byte trong một ACK. Nếu không có dữ liệu phù hợp đến kịp, timer hết hạn và TCP gửi ACK để bên gửi không phải chờ vô hạn. Delayed ACK là một tối ưu hóa của TCP; nó không thay đổi ý nghĩa cumulative ACK và không phải là retransmission timeout.

Sau bài học, bạn có thể:

- Giải thích mục tiêu của delayed ACK và vì sao TCP không nhất thiết ACK từng segment.
- Mô tả khi nào receiver gửi ACK ngay, khi nào có thể đợi và timer hết hạn xử lý ra sao.
- Hiểu quy tắc ACK ít nhất mỗi hai segment dữ liệu đầy đủ và giới hạn thời gian trì hoãn theo đặc tả TCP.
- Phân biệt delayed ACK với RTO, persist timer và keepalive timer.
- Giải thích ACK piggybacking, ACK clock và tương tác giữa delayed ACK với Nagle algorithm.
- Đọc chuỗi segment/ACK trong Wireshark để xác định độ trễ có liên quan đến delayed ACK hay không.

## 1. ACK xác nhận dữ liệu như thế nào?

TCP đánh số byte trong luồng. Trường Acknowledgment Number cho biết số thứ tự kế tiếp mà bên gửi ACK đang mong đợi từ peer. Ví dụ, `ACK=5001` thường xác nhận rằng bên nhận đã nhận liên tục các byte trước 5001 và đang chờ byte 5001.

ACK thường là **cumulative ACK**. Nếu receiver nhận liên tục hai segment, nó có thể xác nhận cả hai bằng một ACK duy nhất. Không có yêu cầu mỗi segment dữ liệu phải luôn có một ACK riêng.

Ví dụ:

```text
Sender                                      Receiver
  |                                            |
  |  Segment A: SEQ=1000, 1000 byte            |
  |------------------------------------------->|
  |  Segment B: SEQ=2000, 1000 byte            |
  |------------------------------------------->|
  |                                            |
  |  ACK=3000                                 |
  |<-------------------------------------------|
  |                                            |
```

Một ACK bằng 3000 xác nhận vùng byte liên tục từ 1000 đến 2999. Receiver không cần gửi riêng `ACK=2000` rồi `ACK=3000` nếu có thể xác nhận cả hai segment bằng một ACK.

ACK không xác nhận ứng dụng đã đọc hoặc xử lý dữ liệu. Nó xác nhận trạng thái nhận ở TCP. Việc giảm số ACK có thể tiết kiệm băng thông và công sức xử lý, miễn là sender vẫn nhận được xác nhận đủ kịp để duy trì truyền dữ liệu và phục hồi mất gói.

## 2. Delayed ACK là gì?

Khi TCP nhận dữ liệu theo đúng thứ tự, nó có thể không gửi ACK ngay lập tức. Thay vào đó, receiver bắt đầu hoặc duy trì một khoảng trì hoãn ngắn để chờ thêm dữ liệu. Nếu segment kế tiếp đến trong khoảng đó, receiver có thể gửi một ACK xác nhận nhiều segment cùng lúc.

Các lợi ích chính:

- **Giảm số ACK:** một ACK có thể xác nhận nhiều segment liên tiếp.
- **Giảm packet điều khiển:** ít ACK-only segment hơn giúp giảm overhead trên đường truyền và tại endpoint.
- **Piggybacking:** nếu receiver có dữ liệu gửi ngược chiều, ACK có thể được đặt trong header của segment dữ liệu đó.
- **Hỗ trợ hiệu quả xử lý:** giảm số lần xử lý packet trong các luồng dữ liệu phù hợp.

Đổi lại, sender có thể phải chờ ACK lâu hơn một chút. Vì vậy, TCP cần giới hạn thời gian trì hoãn và có những trường hợp receiver gửi ACK ngay mà không chờ timer.

Delayed ACK là hành vi ở phía nhận dữ liệu. Nó không phải là sender cố ý giữ dữ liệu chưa gửi, cũng không có nghĩa receiver đang bị tắc nghẽn hoặc không đọc socket.

## 3. Khi nào receiver gửi ACK ngay?

Delayed ACK chỉ áp dụng trong những tình huống phù hợp. TCP thường cần phản hồi sớm khi có dấu hiệu dữ liệu không liên tục hoặc khi ACK có ý nghĩa quan trọng đối với tiến trình truyền.

Các trường hợp thường dẫn đến ACK ngay hoặc ACK sớm gồm:

- **Segment đến sai thứ tự:** receiver gặp khoảng trống sequence number và thường gửi duplicate ACK để thông báo byte đầu tiên còn thiếu.
- **Segment lấp đầy khoảng trống:** dữ liệu mới làm vùng byte liên tục tiến lên sau khi trước đó có out-of-order data; ACK mới có thể được gửi ngay để báo tiến triển.
- **Segment thứ hai liên tiếp đến trước khi timer hết hạn:** receiver có thể ACK cả hai segment thay vì chờ thêm.
- **Timer hết hạn:** receiver gửi ACK đang chờ để sender nhận được xác nhận.
- **Tình huống điều khiển cần phản hồi sớm:** hành vi cụ thể phụ thuộc trạng thái TCP, thuật toán ACK và triển khai của hệ điều hành.

Một số triển khai cũng có chế độ ACK nhanh (*quick ACK*) hoặc thay đổi chiến lược ACK theo trạng thái kết nối. Vì thế, khi phân tích packet capture, không nên giả định mọi hệ điều hành dùng cùng một khoảng trì hoãn cố định.

### Ví dụ hai segment đến đúng thứ tự

Giả sử receiver đang chờ `SEQ=1000`. Segment đầu tiên chứa 1000 byte đến:

```text
T0: Segment A đến, SEQ=1000, LEN=1000
    Receiver đã nhận đến byte 1999.
    ACK có thể được trì hoãn trong một khoảng ngắn.

T1: Segment B đến, SEQ=2000, LEN=1000 (trước khi timer hết hạn)
    Receiver đã nhận liên tục đến byte 2999.
    Receiver gửi ACK=3000.
```

Một ACK xác nhận hai segment. Nếu B không đến trước hạn, receiver gửi ACK=2000 khi timer hết hạn, thay vì đợi vô thời hạn.

### Ví dụ segment đến sai thứ tự

Giả sử receiver đang chờ byte 1000 nhưng segment bắt đầu ở 2000 đến trước. Receiver chưa thể xác nhận vùng byte liên tục vượt qua khoảng trống. Nó thường gửi duplicate ACK với `ACK=1000` để báo rằng byte 1000 vẫn đang được mong đợi.

Trong tình huống này, receiver không nên trì hoãn ACK như thể dữ liệu đã đến liên tục bình thường. ACK trùng là tín hiệu cho sender về khoảng trống; nhiều duplicate ACK có thể kích hoạt Fast Retransmit.

## 4. Quy tắc trì hoãn ACK trong TCP

Đặc tả TCP yêu cầu receiver không trì hoãn ACK quá lâu. Quy tắc truyền thống trong RFC 1122 và các đặc tả TCP kế tiếp nêu rằng:

- Receiver nên gửi ACK ít nhất cho mỗi hai segment dữ liệu đầy đủ liên tiếp được nhận.
- ACK không nên bị trì hoãn quá 500 ms.

Đây là giới hạn đặc tả, không phải khẳng định rằng mọi TCP stack đều đặt timer đúng 500 ms. Nhiều triển khai dùng khoảng thời gian ngắn hơn đáng kể và có thể điều chỉnh theo RTT, tải, loại dữ liệu hoặc thuật toán ACK.

Quy tắc “mỗi hai segment đầy đủ” giúp tránh việc sender phải chờ ACK quá lâu khi đang truyền một chuỗi segment. Nếu receiver nhận hai segment đầy đủ liên tiếp, nó có thể gửi một ACK cho cả hai. Với một segment đơn lẻ, receiver có thể chờ trong khoảng ngắn để xem có segment tiếp theo hoặc dữ liệu ngược chiều để piggyback ACK hay không.

Không nên diễn giải quy tắc này thành “ACK luôn gửi sau đúng hai segment” hoặc “timer luôn bằng 500 ms”. Các stack có thể ACK sớm hơn, thay đổi tỷ lệ ACK hoặc áp dụng thuật toán riêng miễn đáp ứng các yêu cầu giao thức.

## 5. Delayed ACK Timer hoạt động theo dòng thời gian

Delayed ACK Timer thường được khởi động khi receiver quyết định trì hoãn ACK cho dữ liệu đã nhận. Nếu sự kiện phù hợp xảy ra trước khi hết hạn, receiver có thể gửi ACK và hủy timer. Nếu không, timer hết hạn và receiver phát ACK đang chờ.

```text
Segment đầu tiên đến
       |
       v
Receiver cập nhật RCV.NXT
       |
       v
Bắt đầu / duy trì delayed ACK timer
       |
       +------------------------------+
       |                              |
       v                              v
Segment tiếp theo đến             Timer hết hạn
trước deadline                    không có sự kiện phù hợp
       |                              |
       v                              v
ACK xác nhận vùng byte             Gửi ACK đang chờ
liên tục mới                       và kết thúc chờ
       |                              |
       +---------------+--------------+
                       v
                 ACK được gửi
```

Các chi tiết như timer được bắt đầu lại hay không, ACK được gộp với dữ liệu gửi ngược chiều, hoặc ACK được gửi sớm vì một điều kiện khác phụ thuộc TCP stack. Sơ đồ mô tả nguyên tắc chung: không để ACK bị giữ vô hạn và không cần ACK từng segment trong mọi trường hợp.

### Ví dụ timeline với một segment đơn lẻ

Giả sử một ứng dụng gửi một segment 1000 byte rồi tạm thời không gửi thêm:

| Thời điểm | Sự kiện | Hành vi receiver |
|---|---|---|
| `t0` | Segment đến đúng thứ tự | Cập nhật trạng thái nhận và có thể trì hoãn ACK |
| `t0 + vài ms` | Chưa có segment kế tiếp | Tiếp tục chờ trong giới hạn timer |
| Trước deadline | Không có dữ liệu phù hợp để piggyback | Chưa cần gửi ACK chỉ vì đã qua một khoảng rất ngắn |
| Deadline | Delayed ACK Timer hết hạn | Gửi ACK cho byte kế tiếp đang chờ |

“Vài ms” chỉ là cách minh họa thời gian; không phải giá trị timer chuẩn. Giá trị thực tế cần được đo trên hệ điều hành và phiên bản đang chạy.

## 6. ACK piggybacking và ACK-only segment

TCP là full-duplex. Trong khi receiver đang chờ gửi ACK cho dữ liệu từ A đến B, B có thể cũng có dữ liệu gửi cho A. Khi phù hợp, B có thể đặt Acknowledgment Number trong segment dữ liệu gửi ngược chiều. Cách này gọi là **ACK piggybacking**.

```text
Máy A                                      Máy B
  |                                          |
  |  DATA, SEQ=1000                          |
  |----------------------------------------->|
  |                                          |
  |  DATA + ACK, SEQ=5000, ACK=2000          |
  |<-----------------------------------------|
  |                                          |
```

Segment từ B vừa mang dữ liệu B → A, vừa xác nhận dữ liệu A → B. Nếu không có dữ liệu ngược chiều phù hợp trước khi timer hết hạn, B phải gửi ACK-only segment.

ACK-only segment không cần được peer ACK lại chỉ vì nó mang ACK; nếu ACK-only segment lại buộc tạo ACK-only segment khác, hai đầu có thể tạo vòng lặp ACK vô ích. ACK thường được piggyback khi có dữ liệu, hoặc gửi riêng khi cần.

Piggybacking không có nghĩa ACK được trì hoãn vô thời hạn để chờ dữ liệu ngược chiều. Delayed ACK timer đặt giới hạn cho việc chờ.

## 7. Delayed ACK và ACK clock

TCP sender dùng ACK nhận được như một phần của nhịp điều khiển truyền dữ liệu, thường gọi là **ACK clock**. Khi ACK xác nhận dữ liệu rời khỏi mạng và receive window/congestion window cho phép, sender có thể phát thêm dữ liệu.

Delayed ACK làm giảm số ACK quay về. Điều này thường không gây vấn đề khi sender truyền nhiều segment liên tiếp, vì ACK vẫn đến đủ để cập nhật cửa sổ và duy trì nhịp gửi. Nhưng trong luồng nhỏ hoặc tương tác, việc chờ ACK có thể làm thời gian hoàn tất một thao tác tăng lên.

ACK clock không có nghĩa sender phải gửi một segment đúng sau mỗi ACK. Congestion control, pacing, receive window, ứng dụng và thuật toán phục hồi mất gói cùng quyết định thời điểm gửi. Delayed ACK chỉ là một yếu tố ảnh hưởng đến tín hiệu ACK từ receiver.

## 8. Tương tác giữa Delayed ACK và Nagle Algorithm

Một tình huống thường gặp gây độ trễ tương tác là sự kết hợp giữa **Nagle algorithm** ở phía gửi và delayed ACK ở phía nhận.

Nagle algorithm hạn chế việc phát nhiều segment TCP rất nhỏ khi còn dữ liệu đã gửi nhưng chưa được ACK. Thay vì phát ngay từng byte hoặc từng lần ghi nhỏ, sender có thể gom dữ liệu chờ cho đến khi ACK về hoặc đủ dữ liệu để tạo segment lớn hơn theo điều kiện thuật toán.

Delayed ACK ở receiver lại có thể chờ một khoảng ngắn trước khi gửi ACK cho segment đơn lẻ. Khi hai cơ chế cùng tác động, có thể xuất hiện chuỗi như sau:

1. Ứng dụng sender ghi một lượng dữ liệu nhỏ; TCP gửi segment nhỏ đầu tiên.
2. Ứng dụng ghi thêm một lượng nhỏ trong khi segment đầu chưa được ACK.
3. Nagle giữ dữ liệu nhỏ tiếp theo ở sender.
4. Receiver nhận segment đầu và trì hoãn ACK trong khoảng ngắn.
5. Sender chưa nhận ACK nên chưa gửi phần dữ liệu nhỏ đang chờ; receiver cũng chưa có dữ liệu mới để gửi ACK sớm.
6. Khi delayed ACK timer hết hạn, ACK được gửi; sender nhận ACK và có thể phát phần dữ liệu đang chờ.

Kết quả có thể là một khoảng dừng dễ thấy trong ứng dụng tương tác, dù không có packet loss. Độ trễ thực tế phụ thuộc timer, RTT, cách ứng dụng ghi dữ liệu và TCP stack; không nên mặc định luôn là 200 ms hay 500 ms.

### Cách giảm độ trễ ở ứng dụng

- **Gom dữ liệu ở tầng ứng dụng:** tạo thông điệp có kích thước hợp lý và gửi trong một lần khi có thể.
- **Thiết kế framing rõ ràng:** tránh nhiều lần ghi rất nhỏ nếu giao thức ứng dụng có thể đóng gói dữ liệu.
- **Cân nhắc `TCP_NODELAY`:** tùy chọn này tắt Nagle trên socket, giúp dữ liệu nhỏ được gửi mà không chờ ACK theo quy tắc Nagle. Nó không tắt delayed ACK ở peer và có thể làm tăng số segment nhỏ.
- **Đo trước khi thay đổi:** xác nhận độ trễ có thực sự đến từ tương tác Nagle/delayed ACK, không phải RTT, ứng dụng, scheduler hoặc congestion.

Không nên bật `TCP_NODELAY` cho mọi socket theo mặc định. Với truyền dữ liệu lớn hoặc ứng dụng đã gom dữ liệu hợp lý, Nagle có thể giảm overhead mà không gây vấn đề đáng kể.

## 9. Phân biệt Delayed ACK Timer với các timer TCP khác

TCP có nhiều bộ định thời phục vụ các mục tiêu khác nhau. Chúng không thể thay thế cho nhau.

| Timer | Vai trò | Bên/điều kiện thường liên quan |
|---|---|---|
| Delayed ACK Timer | Giới hạn thời gian receiver trì hoãn ACK cho dữ liệu đã nhận | Receiver vừa nhận dữ liệu và chưa gửi ACK ngay |
| Retransmission Timer (RTO) | Phát hiện dữ liệu hoặc segment điều khiển chưa được ACK trong thời gian chờ | Sender có dữ liệu/segment cần xác nhận đang outstanding |
| Persist Timer | Tránh deadlock khi peer quảng bá zero window và window update có thể bị mất | Sender bị chặn bởi receive window bằng 0 |
| Keepalive Timer | Kiểm tra peer có còn phản hồi sau một thời gian kết nối ít hoặc không có hoạt động, nếu được bật | Socket bật keepalive và không có traffic trong khoảng cấu hình |
| TIME-WAIT Timer | Giữ trạng thái sau đóng kết nối để xử lý segment cũ và retransmission FIN cuối | Endpoint đi vào TIME-WAIT sau quá trình đóng TCP |

Delayed ACK timer chạy ở phía nhận để quyết định lúc gửi ACK. RTO chạy ở phía gửi để quyết định lúc truyền lại khi ACK không đến. Nếu nhầm hai timer, bạn có thể chẩn đoán sai một ACK đến chậm thành mất dữ liệu hoặc ngược lại.

## 10. Quan sát Delayed ACK bằng Wireshark

Wireshark không phải lúc nào cũng hiển thị một trường riêng tên “Delayed ACK Timer”, vì timer là trạng thái nội bộ của TCP stack. Bạn có thể suy luận hành vi delayed ACK bằng cách so sánh thời điểm segment đến với thời điểm ACK được gửi.

Các display filter hữu ích:

| Filter | Mục đích |
|---|---|
| `tcp` | Hiển thị segment TCP |
| `tcp.len > 0` | Chỉ hiển thị segment có payload TCP |
| `tcp.flags.ack == 1 && tcp.len == 0` | Tìm ACK-only segment |
| `tcp.analysis.duplicate_ack` | Tìm duplicate ACK, thường liên quan dữ liệu ngoài thứ tự hoặc khoảng trống |
| `tcp.analysis.retransmission` | Tìm retransmission được Wireshark nhận diện |
| `tcp.stream == 0` | Giới hạn vào một TCP stream; thay `0` bằng stream cần xem |

Quy trình phân tích:

1. Bắt gói ở receiver hoặc một điểm mạng gần receiver để thấy thời điểm segment đến và ACK rời đi.
2. Chọn một chiều dữ liệu có segment đến đúng thứ tự.
3. Ghi timestamp, Sequence Number, payload length và ACK number của các segment liên tiếp.
4. Kiểm tra receiver có gửi một ACK sau hai segment hay không.
5. Với segment đơn lẻ, đo khoảng thời gian từ lúc nhận đến lúc ACK được phát.
6. Xem ACK có được piggyback vào segment dữ liệu ngược chiều hay không.
7. Lặp lại phép đo nhiều lần và trong các điều kiện tải khác nhau.

Một ACK đến muộn trong capture chưa đủ chứng minh delayed ACK timer là nguyên nhân. Capture có thể được lấy tại sender, nơi timestamp phản ánh thời điểm packet đến sender; ACK có thể bị trễ trên đường về. Muốn đo thời gian receiver trì hoãn ACK, nên capture gần receiver hoặc đồng bộ thời gian giữa các điểm bắt gói.

### Ví dụ đọc một capture

Giả sử receiver nhận hai segment liên tiếp:

| Timestamp tương đối | Hướng | SEQ | Payload | ACK |
|---:|---|---:|---:|---:|
| 0,000 s | A → B | 1000 | 1000 byte | — |
| 0,002 s | A → B | 2000 | 1000 byte | — |
| 0,003 s | B → A | — | 0 byte | 3000 |

ACK=3000 xuất hiện sau khi receiver nhận cả hai segment, phù hợp với việc một ACK xác nhận hai segment. Tuy nhiên, chỉ từ ba dòng này không thể khẳng định timer đã chạy hết; receiver có thể đã áp dụng chiến lược ACK khác hoặc gửi ACK sau sự kiện thứ hai.

Một capture khác có một segment đơn lẻ và ACK xuất hiện sau khoảng trì hoãn có thể phù hợp với delayed ACK timer. Cần loại trừ thời gian truyền trên đường về và scheduler delay trước khi kết luận.

## 11. Chẩn đoán độ trễ liên quan đến ACK

Khi một ứng dụng TCP có những khoảng dừng ngắn, hãy kiểm tra cả hai đầu thay vì chỉ nhìn thời điểm `send()` và `recv()` trong ứng dụng.

1. **Xác định chiều dữ liệu:** biết endpoint nào đang gửi segment và endpoint nào đang tạo ACK.
2. **Kiểm tra sequence/ACK:** xác định ACK có xác nhận dữ liệu liên tục hay đang lặp lại vì segment thiếu.
3. **Đo thời gian tại receiver:** đo từ lúc segment đến đến lúc ACK được phát, nếu có capture phù hợp.
4. **Tìm piggybacking:** kiểm tra ACK có nằm trong segment dữ liệu ngược chiều hay không.
5. **Kiểm tra Nagle:** xem sender có giữ dữ liệu nhỏ trong khi còn byte chưa ACK hay không; xem ứng dụng có dùng `TCP_NODELAY` không.
6. **Loại trừ loss/reordering:** tìm duplicate ACK, retransmission, RTO và segment đến sai thứ tự.
7. **Kiểm tra ứng dụng:** đo thời gian giữa lần ghi socket, thời gian xử lý và lần đọc socket; scheduler hoặc logic ứng dụng cũng có thể tạo khoảng dừng.

Nếu thấy sender gửi một segment nhỏ, receiver chờ rồi ACK, sau đó sender mới phát dữ liệu nhỏ đang chờ, có thể có tương tác Nagle/delayed ACK. Để xác nhận, so sánh capture và thời gian ứng dụng trước/sau khi thay đổi có kiểm soát cách gom dữ liệu hoặc `TCP_NODELAY`.

## 12. Bài thực hành

1. **Quan sát ACK cho hai segment:** tạo một TCP stream truyền nhiều segment liên tiếp trong lab. Dùng Wireshark ghi số segment dữ liệu trên mỗi ACK và xem receiver có gộp xác nhận hay không.
2. **Đo ACK cho segment đơn lẻ:** gửi một lượng dữ liệu nhỏ rồi tạm dừng gửi tiếp. Bắt gói gần receiver, đo thời gian từ segment đến đến ACK rời đi. Lặp lại nhiều lần và ghi khoảng biến thiên.
3. **Quan sát piggybacking:** tạo ứng dụng hai chiều, để cả hai đầu gửi dữ liệu. Tìm segment vừa có payload vừa có ACK và xác định ACK đã được gộp vào dữ liệu ngược chiều.
4. **So sánh Nagle:** viết client gửi nhiều lần ghi nhỏ. Chạy một lần với cấu hình mặc định, một lần với `TCP_NODELAY` trong môi trường lab. So sánh số segment, thời điểm ACK và độ trễ ứng dụng.
5. **Phân biệt với retransmission:** dùng capture có packet loss hoặc retransmission. Xác định ACK bị trì hoãn trong khi dữ liệu vẫn liên tục khác với duplicate ACK do khoảng trống sequence number.
6. **Đối chiếu hai điểm capture:** nếu có thể, bắt gói ở sender và receiver. So sánh thời điểm packet đến receiver với thời điểm ACK rời receiver và thời điểm ACK đến sender.

Chỉ tạo lưu lượng và bắt gói trên máy hoặc mạng bạn được phép kiểm soát. Khi ghi kết quả, nêu rõ vị trí capture, timestamp, RTT, sequence number, ACK number và cấu hình socket.

## 13. Những nhầm lẫn thường gặp

- **“TCP luôn gửi ACK cho từng segment.”** Không đúng. Receiver có thể dùng delayed ACK để xác nhận nhiều segment bằng một ACK.
- **“Delayed ACK có nghĩa ACK bị mất.”** Không. ACK được cố ý trì hoãn trong một khoảng ngắn; nếu không có dữ liệu phù hợp, timer hết hạn sẽ gửi ACK.
- **“Delayed ACK Timer và RTO là một.”** Không. Delayed ACK timer chạy ở receiver để gửi ACK; RTO chạy ở sender để phát hiện dữ liệu chưa được xác nhận.
- **“Timer delayed ACK luôn bằng 500 ms.”** Không. 500 ms là giới hạn trì hoãn theo quy tắc đặc tả truyền thống; nhiều triển khai dùng thời gian ngắn hơn và thay đổi theo tình huống.
- **“Một ACK xác nhận đúng một segment.”** Không. Cumulative ACK có thể xác nhận nhiều segment liên tiếp.
- **“Receiver có thể chờ ACK vô thời hạn để piggyback.”** Không. Delayed ACK có giới hạn thời gian; nếu không có dữ liệu ngược chiều phù hợp, ACK riêng được gửi.
- **“Mọi ACK đến muộn đều do delayed ACK.”** Không. ACK có thể bị trễ trên đường truyền, do scheduler, capture point hoặc xử lý ứng dụng.
- **“Delayed ACK luôn làm TCP chậm.”** Không. Nó giảm overhead trong nhiều luồng; chỉ một số mẫu tương tác nhỏ có thể bị ảnh hưởng đáng kể.
- **“TCP_NODELAY tắt delayed ACK ở peer.”** Không. Nó tắt Nagle ở socket cục bộ; chính sách ACK của peer vẫn độc lập.
- **“ACK-only segment cần ACK lại.”** Thông thường không. ACK-only không tạo vòng xác nhận ACK vô ích.

## 14. Kiểm tra mức độ nắm vững

Trước khi chuyển sang bộ định thời TCP tiếp theo, hãy tự trả lời:

- [ ] Cumulative ACK cho biết byte nào đang được mong đợi?
- [ ] Vì sao TCP có thể xác nhận hai segment bằng một ACK?
- [ ] Delayed ACK Timer được sử dụng ở phía nào của kết nối?
- [ ] Khi nào receiver có thể gửi ACK ngay thay vì chờ timer?
- [ ] Quy tắc truyền thống giới hạn delayed ACK và tần suất ACK như thế nào?
- [ ] Piggybacking giúp giảm packet điều khiển ra sao?
- [ ] ACK clock liên quan đến tốc độ gửi của sender như thế nào?
- [ ] Nagle và delayed ACK có thể tạo ra khoảng dừng tương tác như thế nào?
- [ ] `TCP_NODELAY` thay đổi hành vi nào và không thay đổi hành vi nào?
- [ ] Làm thế nào phân biệt delayed ACK với RTO, timeout đường truyền và duplicate ACK?
- [ ] Vì sao cần biết vị trí capture khi đo thời gian ACK?

Bạn đã nắm vững chủ đề khi có thể đọc một chuỗi segment và ACK, giải thích vì sao ACK được gộp hoặc trì hoãn, xác định khi nào timer hết hạn và phân biệt độ trễ ACK bình thường với mất gói hoặc vấn đề ở ứng dụng.

## Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| Delayed ACK | Chiến lược receiver trì hoãn ACK trong thời gian ngắn để có thể xác nhận nhiều segment hoặc piggyback ACK |
| Delayed ACK Timer | Bộ định thời giới hạn khoảng receiver chờ trước khi phát ACK đang chờ |
| Cumulative ACK | ACK xác nhận vùng byte liên tục và chỉ ra byte kế tiếp đang được mong đợi |
| ACK piggybacking | Đặt ACK vào segment dữ liệu gửi ngược chiều |
| ACK-only segment | Segment chỉ mang thông tin ACK, không có payload TCP |
| ACK clock | Nhịp truyền dữ liệu được hỗ trợ bởi ACK quay về từ receiver |
| Nagle algorithm | Cơ chế sender gom dữ liệu nhỏ khi còn dữ liệu chưa được ACK để giảm segment nhỏ |
| `TCP_NODELAY` | Tùy chọn socket tắt Nagle algorithm |
| RTO | Retransmission timeout ở sender để phát hiện dữ liệu chưa được xác nhận |
| Duplicate ACK | ACK lặp lại cùng điểm xác nhận, thường do dữ liệu đến ngoài thứ tự hoặc khoảng trống |
