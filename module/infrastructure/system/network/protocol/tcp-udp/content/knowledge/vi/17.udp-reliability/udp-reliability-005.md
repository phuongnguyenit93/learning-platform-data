# Sắp xếp lại thông điệp và giới hạn thời gian chờ

UDP gửi từng datagram độc lập. Datagram có thể đến đúng thứ tự, đến trễ, đến lặp hoặc bị mất hoàn toàn. UDP không có số thứ tự, ACK hay bộ định thời truyền lại ở tầng vận chuyển để sửa những tình huống đó. Khi ứng dụng cần xử lý thông điệp theo thứ tự hoặc cần biết khi nào nên ngừng chờ, nó phải định nghĩa các quy tắc này ở tầng ứng dụng.

Hai công cụ thường dùng là **sequence number** để nhận diện thứ tự logic và **timeout** để giới hạn thời gian chờ. Receiver có thể dùng sequence number để phát hiện khoảng trống, giữ tạm thông điệp đến sai thứ tự và loại bỏ bản sao. Sender có thể dùng timeout để quyết định gửi lại, đánh dấu thông điệp thất lạc hoặc kết thúc thao tác. Cách xử lý cụ thể phụ thuộc mục tiêu: truyền tệp cần đủ dữ liệu theo thứ tự, còn âm thanh thời gian thực có thể bỏ qua một gói đã quá muộn.

Bài học này trình bày cách xây dựng cơ chế sắp xếp và giới hạn thời gian trên UDP, gồm cửa sổ nhận, bộ đệm reorder, ACK ở tầng ứng dụng, ước lượng RTT, retransmission, giới hạn tài nguyên và cách chẩn đoán bằng packet capture.

## 1. Vì sao ứng dụng UDP phải tự quản lý thứ tự?

UDP giữ ranh giới từng datagram, nhưng không bảo đảm thứ tự gửi. Ví dụ sender gửi ba thông điệp:

~~~text
Sender gửi:       A(seq=100)  B(seq=101)  C(seq=102)
Receiver nhận:    A(seq=100)  C(seq=102)  B(seq=101)
~~~

Nếu receiver xử lý ngay khi nhận, ứng dụng có thể xử lý C trước B. Với một số tác vụ, điều này không quan trọng. Ví dụ, các mẫu đo telemetry độc lập có thể được xử lý theo thời điểm đến. Với tác vụ khác, thứ tự là thiết yếu: cập nhật trạng thái thiết bị, lệnh điều khiển hoặc các khối của một tệp cần được áp dụng đúng trình tự.

UDP cũng có thể làm mất một datagram:

~~~text
Sender gửi:       A(seq=100)  B(seq=101)  C(seq=102)
Receiver nhận:    A(seq=100)              C(seq=102)
~~~

Receiver thấy sequence 102 sau sequence 100 và biết có một khoảng trống tại 101. Tuy nhiên, nó chưa biết B bị mất hay chỉ đang đi qua một đường chậm hơn. Nếu B đến sau, có thể tiếp tục sắp xếp; nếu B không bao giờ đến, receiver cần một quy tắc timeout để quyết định chờ thêm, yêu cầu gửi lại hoặc bỏ qua khoảng trống.

### Sequence number không tự sắp xếp dữ liệu

Sequence number chỉ là nhãn do giao thức ứng dụng gắn vào thông điệp. Nó giúp receiver nhận diện:

- Thông điệp nào đến tiếp theo theo thứ tự logic.
- Thông điệp nào đã được nhận trước đó và có thể là bản sao.
- Khoảng sequence nào còn thiếu.
- Thông điệp nào đã quá cũ so với cửa sổ nhận hiện tại.

Receiver vẫn cần logic để giữ datagram đến sớm, giao dữ liệu cho ứng dụng, xử lý khoảng trống và loại bỏ bản sao. Nếu chỉ thêm một trường sequence number mà không định nghĩa các quy tắc này, ứng dụng vẫn có thể xử lý sai thứ tự hoặc giữ dữ liệu vô hạn.

## 2. Thiết kế sequence number cho giao thức ứng dụng

Một thông điệp UDP có thể mang header ứng dụng gồm phiên bản, định danh luồng, sequence number và payload:

~~~text
+----------------+----------------+----------------+----------------+
| Version        | Message type   | Session ID     | Sequence       |
+----------------+----------------+----------------+----------------+
| Payload length | Flags          | Request ID     | Payload ...    |
+----------------+----------------+----------------+----------------+
~~~

Đây là định dạng minh họa. Giao thức thật phải quy định kích thước từng trường, byte order, cách xác thực và cách xử lý giá trị không hợp lệ. Không nên dùng một sequence number toàn cục cho mọi client nếu các luồng dữ liệu độc lập; thường mỗi phiên hoặc mỗi luồng logic có bộ đếm riêng.

### Sequence number tăng theo thông điệp hay theo byte?

Với giao thức UDP ở tầng ứng dụng, cách đơn giản là tăng sequence number một đơn vị cho mỗi datagram logic:

~~~text
seq=0, seq=1, seq=2, seq=3, ...
~~~

Nếu một thông điệp lớn được chia thành nhiều datagram, giao thức có thể dùng hai trường: message ID nhận diện thông điệp lớn và fragment index nhận diện mảnh bên trong thông điệp. Khi đó cần thêm tổng số mảnh hoặc độ dài để receiver biết khi nào đã đủ dữ liệu. Việc ghép mảnh ứng dụng phải có giới hạn kích thước và thời gian sống để tránh tiêu tốn bộ nhớ khi thiếu một mảnh.

Sequence number theo byte có thể hữu ích với giao thức truyền khối dữ liệu, nhưng cần quy định rõ cách ánh xạ số thứ tự sang vị trí dữ liệu. Dù chọn đơn vị nào, sender và receiver phải thống nhất cách tăng số, cách xử lý wraparound và cách phân biệt các phiên khác nhau.

### Wraparound và so sánh số thứ tự

Nếu sequence number có độ rộng hữu hạn, nó sẽ quay về 0 sau giá trị lớn nhất. Ví dụ với số 16 bit:

~~~text
65534 -> 65535 -> 0 -> 1 -> 2
~~~

Không thể so sánh sequence number bằng phép so sánh số nguyên thông thường trong mọi trường hợp. Sau wraparound, 0 là số mới hơn 65535 trong cùng một luồng. Giao thức cần quy tắc so sánh theo modulo và giới hạn cửa sổ nhỏ hơn một nửa không gian số để phân biệt thứ tự một cách không mơ hồ.

Một lựa chọn khác là dùng sequence number 32 hoặc 64 bit để wraparound khó xảy ra trong thời gian sống của phiên. Dù vậy, vẫn cần session ID hoặc nonce để tránh datagram cũ của phiên trước bị hiểu nhầm là dữ liệu mới sau khi ứng dụng khởi động lại hoặc tái sử dụng sequence range.

## 3. Bộ đệm reorder ở receiver

Một receiver có thể duy trì:

- **expected_seq:** sequence number tiếp theo mà ứng dụng đang chờ để giao theo thứ tự.
- **reorder buffer:** nơi giữ tạm các datagram có sequence number lớn hơn expected_seq.
- **gap timer:** đồng hồ bắt đầu khi phát hiện thiếu sequence number.
- **receive window:** phạm vi sequence number mà receiver còn chấp nhận.

Ví dụ receiver đang chờ sequence 101:

~~~text
expected_seq = 101

Datagram đến:
  seq=102  -> giữ trong reorder buffer
  seq=103  -> giữ trong reorder buffer
  seq=101  -> giao 101, sau đó giao tiếp 102 và 103

Trạng thái cuối:
  expected_seq = 104
  reorder buffer = rỗng
~~~

Khi datagram đến đúng sequence đang chờ, receiver giao nó cho tầng ứng dụng rồi kiểm tra buffer. Nếu buffer có sequence tiếp theo, receiver tiếp tục giao theo thứ tự cho đến khi gặp khoảng trống mới.

### Pseudocode cho receiver

~~~text
on_datagram(packet):
    if not valid_session(packet.session_id):
        discard(packet)
        return

    seq = packet.sequence

    if seq is older_than_expected(seq, expected_seq):
        handle_duplicate_or_stale(packet)
        return

    if seq is outside_receive_window(seq, expected_seq):
        discard_or_resync(packet)
        return

    if seq == expected_seq:
        deliver_to_application(packet)
        expected_seq = next_sequence(expected_seq)

        while reorder_buffer contains expected_seq:
            next_packet = remove(reorder_buffer, expected_seq)
            deliver_to_application(next_packet)
            expected_seq = next_sequence(expected_seq)

        if reorder_buffer is empty:
            cancel_gap_timer()
        else:
            ensure_gap_timer_started()
        return

    if reorder_buffer does not contain seq:
        store_bounded(reorder_buffer, seq, packet)

    ensure_gap_timer_started()
~~~

Đây là logic minh họa, không phải mã có thể dùng nguyên trạng. Các hàm so sánh sequence phải xử lý wraparound; buffer phải có giới hạn số phần tử, tổng byte và thời gian lưu; việc giao dữ liệu phải tránh chạy hai lần khi callback hoặc event lặp.

### Vì sao cần receive window?

Một datagram có sequence number rất xa expected_seq có thể là gói cũ, lỗi định dạng, gói giả mạo hoặc sender bị lệch trạng thái. Nếu receiver chấp nhận mọi giá trị và cấp phát buffer theo sequence number, kẻ gửi có thể làm cạn bộ nhớ.

Receive window giới hạn phạm vi sequence number mà receiver đang chấp nhận. Datagram nằm ngoài cửa sổ có thể bị bỏ, bị yêu cầu đồng bộ lại hoặc khiến phiên bị từ chối tùy chính sách. Cửa sổ cần phù hợp với tốc độ gửi, độ trễ và lượng dữ liệu có thể lưu tạm.

## 4. Khi nào nên chờ và khi nào nên bỏ qua khoảng trống?

Khi receiver nhận seq=102 trong lúc đang chờ seq=101, nó có thể giữ 102 và chờ 101. Nhưng chờ bao lâu là quyết định của ứng dụng.

Một **gap timeout** giới hạn thời gian chờ sequence còn thiếu. Khi hết hạn, ứng dụng có thể:

1. Gửi yêu cầu retransmission hoặc NACK cho sequence bị thiếu.
2. Đánh dấu khoảng trống và tiếp tục với sequence mới hơn.
3. Hủy toàn bộ thông điệp hoặc phiên nếu dữ liệu phải đầy đủ.
4. Chuyển sang trạng thái đồng bộ lại nếu không thể khôi phục.

Không có chính sách đúng cho mọi ứng dụng:

| Loại ứng dụng | Cách xử lý khoảng trống thường phù hợp |
|---|---|
| Truyền tệp hoặc bản sao dữ liệu | Chờ có giới hạn và yêu cầu gửi lại; không giao tệp chưa đủ hoặc sai thứ tự. |
| Lệnh điều khiển thiết bị | Có thể yêu cầu xác nhận và retransmission; lệnh cũ đến trễ phải được kiểm tra trước khi thực thi. |
| Telemetry định kỳ | Có thể đánh dấu mẫu bị thiếu và tiếp tục với mẫu mới hơn. |
| Âm thanh/video thời gian thực | Chờ trong giới hạn playout; nếu gói đến sau thời điểm phát, thường bỏ hoặc che lấp mất mát thay vì làm trễ toàn bộ luồng. |

Chờ vô hạn tạo ra head-of-line blocking ở tầng ứng dụng: một sequence bị mất làm tất cả thông điệp mới hơn bị giữ lại. Điều này có thể phù hợp với truyền tệp, nhưng không phù hợp với dữ liệu tương tác có deadline ngắn.

### Gap timeout khác request timeout

Hai bộ định thời này giải quyết hai phạm vi khác nhau:

- **Request timeout:** giới hạn thời gian chờ kết quả cho một thao tác logic, ví dụ gửi lệnh và chờ phản hồi.
- **Gap timeout:** giới hạn thời gian receiver chờ một sequence bị thiếu trước khi quyết định cách xử lý khoảng trống.

Một request có thể có nhiều sequence number và nhiều khoảng trống; tất cả vẫn phải nằm trong deadline tổng của request hoặc phiên. Không được reset deadline tổng mỗi khi một datagram mới đến.

## 5. ACK và NACK ở tầng ứng dụng

UDP không có ACK ở tầng vận chuyển. Nếu sender cần biết receiver đã nhận hoặc xử lý thông điệp, giao thức ứng dụng phải định nghĩa phản hồi.

- **ACK:** receiver xác nhận đã nhận một thông điệp hoặc một dải sequence.
- **Cumulative ACK:** xác nhận rằng mọi sequence đến một vị trí đã được nhận liên tục.
- **Selective ACK (SACK) ở tầng ứng dụng:** báo cụ thể các sequence hoặc dải sequence đã nhận ngoài thứ tự.
- **NACK:** yêu cầu sender gửi lại một hoặc nhiều sequence đang thiếu.

Ví dụ:

~~~text
Sender gửi:       10, 11, 12, 13
Receiver nhận:    10,     12, 13

ACK liên tục:     10
SACK ứng dụng:    12-13
NACK ứng dụng:    11
~~~

ACK chỉ có ý nghĩa theo định nghĩa của giao thức. Một ACK có thể xác nhận datagram đã đến socket, đã qua kiểm tra, đã được lưu bền vững hoặc đã được xử lý xong. Những mức xác nhận này khác nhau. Với thao tác có tác dụng phụ, sender cần biết ACK đại diện cho giai đoạn nào.

Nếu receiver gửi ACK nhưng ACK bị mất, sender có thể retransmit thông điệp. Receiver phải nhận diện bản sao và tránh thực hiện thao tác hai lần. Vì vậy, ACK thường cần mang session ID và sequence/request ID; receiver cần lưu trạng thái đủ lâu để nhận biết bản gửi lại.

### Cumulative ACK và selective ACK

Cumulative ACK đơn giản: nó cho biết mọi sequence trước một điểm đã được nhận liên tục. Nhưng khi có nhiều datagram đến ngoài thứ tự, cumulative ACK không thể biểu diễn đầy đủ những datagram đã đến sau khoảng trống. Selective ACK cho sender biết những phần đã nhận, giúp retransmit đúng phần còn thiếu.

Thiết kế SACK cần giới hạn số dải được báo, xác định cách mã hóa và quy định thời gian lưu trạng thái. Không nên gửi một danh sách không giới hạn vì chính thông điệp ACK cũng tiêu tốn băng thông và có thể bị lợi dụng.

## 6. Thiết kế timeout và retransmission

Sender thường bắt đầu bộ định thời khi gửi một thông điệp cần xác nhận. Nếu ACK hợp lệ đến trước hạn, sender hoàn tất attempt. Nếu hết hạn, sender quyết định retransmit hoặc kết thúc theo deadline và retry budget.

Một chính sách cơ bản có thể dùng:

- Timeout ban đầu dựa trên RTT dự kiến.
- Tăng backoff sau mỗi lần timeout.
- Thêm jitter nếu nhiều sender có thể retry đồng thời.
- Giới hạn số lần retransmission và tổng thời gian.
- Dừng retry khi request deadline hết hạn.

### Không chọn một timeout quá ngắn cho mọi mạng

Nếu timeout ngắn hơn RTT thực tế, sender sẽ retransmit dù datagram hoặc ACK chỉ đang bị trễ. Điều này tạo bản sao và tăng tải. Nếu timeout quá dài, ứng dụng phát hiện mất gói chậm và phản hồi kém.

Một giao thức có thể ước lượng RTT từ thời gian gửi đến khi nhận ACK:

\[
RTT = t_{ack} - t_{send}
\]

Sau đó dùng các mẫu RTT để cập nhật ước lượng và độ biến thiên. Một công thức kiểu TCP thường có dạng:

\[
RTO = SRTT + \max(G, 4 \times RTTVAR)
\]

Trong đó SRTT là RTT trung bình đã làm mượt, RTTVAR là ước lượng độ biến thiên RTT và G là độ phân giải đồng hồ. Đây là công thức tham khảo cho tư duy thiết kế; giao thức UDP ứng dụng phải xác định cách lấy mẫu, giới hạn dưới/trên và cách xử lý retransmission của chính nó.

Nếu sender retransmit một thông điệp rồi nhận ACK, nó có thể không biết ACK tương ứng với lần gửi ban đầu hay lần gửi lại. Đây là vấn đề mơ hồ trong đo RTT. Một cách đơn giản là không dùng mẫu ACK của thông điệp đã retransmit để cập nhật RTT, hoặc gắn attempt ID/timestamp theo một giao thức được thiết kế cẩn thận.

### Exponential backoff

Timeout có thể tăng dần để tránh retry quá dày khi mạng hoặc server đang quá tải:

\[
T_n = \min(T_{max}, T_{base} \times 2^{n-1})
\]

Ví dụ với T_base = 200 ms và T_max = 2.000 ms:

| Lần thử lại | Timeout/backoff tối đa |
|---:|---:|
| 1 | 200 ms |
| 2 | 400 ms |
| 3 | 800 ms |
| 4 | 1.600 ms |
| 5 trở đi | 2.000 ms |

Nhiều client cùng dùng một lịch cố định có thể retry đồng thời. **Jitter** phân tán thời điểm thử lại. Với full jitter, thời gian chờ được chọn ngẫu nhiên trong khoảng từ 0 đến backoff tối đa của attempt.

Trước khi retransmit, sender cần kiểm tra deadline còn lại. Nếu thời gian chờ cộng với một attempt mới không thể hoàn tất trước deadline, hãy dừng và báo lỗi phù hợp. Không gửi lại chỉ vì một bộ định thời cục bộ hết hạn nếu request đã bị caller hủy.

## 7. Tránh xử lý trùng và datagram đến muộn

Một datagram có thể đến sau khi sender đã retransmit. Receiver có thể nhận cả bản ban đầu và bản gửi lại. Nếu mỗi lần nhận đều thực hiện thao tác, một lệnh có thể được áp dụng hai lần.

Để chống trùng, giao thức ứng dụng thường cần:

- Session ID hoặc client identity đã xác thực.
- Message ID hoặc sequence number duy nhất trong phạm vi phiên.
- Bảng ghi nhận những thông điệp đã xử lý.
- Thời hạn lưu trạng thái chống trùng.
- Quy tắc trả ACK lại cho bản sao mà không lặp tác dụng phụ.

Ví dụ, receiver nhận lệnh SET_MODE với sequence 55, thực hiện lệnh và lưu kết quả. Khi sequence 55 đến lần nữa, receiver nhận ra bản sao và trả lại ACK/kết quả cũ mà không thực hiện lại.

Với lệnh có tác dụng phụ, việc ghi trạng thái chống trùng và thực hiện nghiệp vụ cần được thiết kế nhất quán. Nếu server thực hiện lệnh nhưng crash trước khi lưu ID đã xử lý, bản retransmit sau đó vẫn có thể thực hiện lệnh lần nữa. Có thể cần transaction, idempotency key hoặc cơ chế lưu kết quả bền vững.

Datagram đến muộn cũng cần được xử lý. Nếu receiver đã bỏ qua sequence 101 sau gap timeout và chuyển expected_seq lên 102, một datagram 101 đến sau có thể bị loại như stale. Nếu ứng dụng cho phép khôi phục dữ liệu đến muộn, nó phải định nghĩa cách cập nhật kết quả mà không đảo ngược trạng thái mới hơn.

## 8. Giới hạn bộ đệm, thời gian sống và cửa sổ nhận

Reorder buffer và bảng chống trùng đều tiêu tốn bộ nhớ. Một sender lỗi hoặc độc hại có thể gửi nhiều sequence xa nhau để buộc receiver lưu rất nhiều trạng thái.

Receiver nên giới hạn:

1. Số datagram tối đa trong reorder buffer.
2. Tổng byte tối đa cho mỗi phiên và toàn tiến trình.
3. Khoảng sequence tối đa ngoài expected_seq.
4. Thời gian sống của datagram đang chờ và entry chống trùng.
5. Số phiên đồng thời và tốc độ tạo phiên mới.

Khi vượt giới hạn, receiver có thể bỏ datagram ngoài cửa sổ, từ chối phiên, yêu cầu đồng bộ lại hoặc áp dụng chính sách load shedding. Hành vi phải nhất quán để sender có thể phục hồi.

### Sequence number và session ID

Sequence number đơn độc không đủ để phân biệt dữ liệu của hai phiên. Ví dụ, ứng dụng khởi động lại và bắt đầu sequence từ 0; một datagram cũ bị trì hoãn từ phiên trước có thể bị hiểu nhầm là thông điệp mới.

Session ID ngẫu nhiên hoặc nonce mới cho mỗi phiên giúp tách các thế hệ dữ liệu. Receiver chỉ nhận sequence thuộc phiên hiện hành và bỏ datagram có session ID cũ. Session ID không thay thế xác thực: nếu kẻ gửi có thể đoán hoặc giả mạo ID, giao thức vẫn cần cơ chế xác thực thông điệp.

### Thời gian sống của dữ liệu

Một datagram có thể hợp lệ về sequence nhưng đã quá cũ về mặt nghiệp vụ. Ví dụ, lệnh điều khiển nhiệt độ hoặc vị trí có thể không còn ý nghĩa sau vài giây. Giao thức có thể mang timestamp hoặc expiration time và bỏ thông điệp đã hết hạn.

Nếu dùng timestamp từ hai máy, phải cân nhắc sai lệch đồng hồ. Một cách khác là dùng thời hạn tương đối trong phiên hoặc deadline do receiver quản lý. Không dùng thời gian đến của packet làm bằng chứng chắc chắn về thời gian phát ở sender.

## 9. Chọn chính sách theo loại ứng dụng

Không phải mọi ứng dụng UDP đều cần giao dữ liệu theo thứ tự hoặc retransmit:

| Ứng dụng | Mục tiêu | Chính sách có thể phù hợp |
|---|---|---|
| Telemetry cảm biến định kỳ | Nhận mẫu mới nhất; mất một mẫu có thể chấp nhận | Sequence number để phát hiện mất; bỏ mẫu cũ; không retransmit mẫu đã lỗi thời. |
| Âm thanh/video trực tiếp | Giữ độ trễ phát thấp | Jitter buffer ngắn; chờ trong giới hạn playout; bỏ gói đến quá muộn và dùng concealment nếu có. |
| Truyền tệp | Đủ byte, đúng thứ tự | Reorder buffer, ACK/SACK ứng dụng, retransmit phần thiếu và kiểm tra toàn vẹn. |
| Lệnh điều khiển | Không thực hiện trùng hoặc sai thứ tự | Session ID, request ID, ACK xác nhận rõ giai đoạn, timeout và idempotency. |
| Game thời gian thực | Trạng thái mới thường quan trọng hơn trạng thái cũ | Sequence number, timestamp, bỏ update cũ; chỉ retransmit sự kiện cần thiết. |

Với media thời gian thực, chờ một gói mất quá lâu có thể làm tăng trễ cho tất cả gói phía sau. Với truyền tệp, bỏ qua một sequence có thể làm hỏng toàn bộ nội dung. Chính sách timeout phải phản ánh mục tiêu sản phẩm chứ không chỉ dựa vào một giá trị mặc định.

## 10. Công cụ quan sát và chẩn đoán

### Wireshark

Display filter cho UDP:

~~~text
udp
udp.port == 9000
ip.addr == 192.0.2.10 && udp
~~~

Nếu sequence number nằm trong payload ứng dụng và Wireshark không tự giải mã giao thức, hãy dùng Decode As hoặc bộ dissector phù hợp, hoặc kiểm tra payload theo định dạng đã định nghĩa. Packet capture cho thấy thứ tự packet tại điểm bắt; để kết luận ứng dụng xử lý sai thứ tự, cần đối chiếu sequence number và log ở receiver.

### tcpdump

Ví dụ bắt lưu lượng UDP đến port thử nghiệm:

~~~bash
sudo tcpdump -nn -s 0 -i any 'udp port 9000'
~~~

Lưu capture để phân tích sau:

~~~bash
sudo tcpdump -nn -s 0 -w udp-ordering.pcap 'udp port 9000'
~~~

Khi chẩn đoán, ghi lại thời điểm, IP/port nguồn và đích, độ dài datagram và message ID/sequence trong payload. Nếu sender capture cho thấy seq=10, 11, 12 nhưng receiver thấy 10, 12, 11, đó là bằng chứng datagram đến khác thứ tự tại điểm capture. Nếu receiver thấy 10, 12 và không bao giờ thấy 11, cần capture ở các điểm khác và kiểm tra timeout/retry để phân biệt mất gói với gói đến quá muộn.

### Log và metric ứng dụng

Các trường log hữu ích:

- session ID, message ID và sequence number;
- thời điểm gửi, nhận, ACK và retransmit;
- RTT sample, SRTT, RTO hiện tại và số lần thử;
- số datagram trùng, đến muộn, ngoài cửa sổ hoặc bị loại;
- số byte và số entry trong reorder buffer;
- gap timeout, request deadline và lý do kết thúc.

Metric nên theo dõi tỷ lệ mất ước lượng, tỷ lệ reorder, duplicate rate, retransmission rate, RTT percentile, số lần hết deadline và mức sử dụng buffer. Một retransmission rate tăng đột ngột có thể cho thấy mất gói, timeout đặt quá ngắn hoặc server phản hồi chậm.

## 11. Quy trình xây dựng cơ chế sắp xếp và timeout

Khi thêm độ tin cậy cho giao thức UDP, hãy xác định lần lượt:

1. **Mục tiêu giao dữ liệu:** cần mọi thông điệp theo thứ tự, chỉ cần phát hiện mất, hay chỉ cần trạng thái mới nhất?
2. **Phạm vi sequence:** mỗi session hay mỗi luồng logic có bộ đếm riêng? Quy định độ rộng, wraparound và session ID.
3. **Cửa sổ nhận:** chọn khoảng sequence được chấp nhận, kích thước reorder buffer và giới hạn bộ nhớ.
4. **Quy tắc khoảng trống:** chờ bao lâu, gửi NACK hay bỏ qua sequence bị thiếu?
5. **Ngữ nghĩa ACK:** xác nhận đã nhận, đã lưu hay đã thực hiện? ACK có cumulative hay selective?
6. **Timeout và retry:** ước lượng RTT, backoff, jitter, max attempts và request deadline.
7. **Chống trùng:** lưu message ID đã xử lý và trả lại kết quả phù hợp khi nhận retransmission.
8. **Thời hạn dữ liệu:** loại thông điệp cũ hoặc đến quá muộn theo chính sách nghiệp vụ.
9. **Kiểm soát tải:** giới hạn tốc độ gửi, buffer, số phiên và kích thước thông điệp.
10. **Kiểm thử lỗi:** mô phỏng mất, trùng, đảo thứ tự, delay, burst loss, ACK bị mất và sender/receiver khởi động lại.

Một bài kiểm thử hữu ích là cố tình gửi sequence 1, 3, 2; gửi lặp sequence 2; trì hoãn sequence 4 quá gap timeout; rồi gửi sequence 4 sau khi receiver đã bỏ qua. Quan sát expected_seq, reorder buffer, ACK/NACK và kết quả ứng dụng để xác nhận đúng chính sách.

## 12. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| UDP giữ thứ tự vì mỗi datagram là một đơn vị riêng. | Datagram giữ ranh giới nhưng có thể đến sai thứ tự. |
| Có sequence number là tự động có retransmission. | Sequence number giúp phát hiện thứ tự và khoảng trống; sender vẫn cần ACK, timeout và logic gửi lại. |
| ACK nghĩa là ứng dụng đã xử lý xong. | Ý nghĩa ACK phải được giao thức định nghĩa; có thể chỉ xác nhận đã nhận ở một giai đoạn. |
| Timeout ngắn luôn giúp phát hiện mất gói nhanh hơn. | Timeout quá ngắn tạo retransmission giả khi mạng chỉ đang chậm, làm tăng tải và bản sao. |
| Receiver nên chờ mọi sequence bị thiếu vô thời hạn. | Chờ vô hạn gây head-of-line blocking; cần gap timeout và chính sách theo ứng dụng. |
| Có thể lưu mọi datagram đến sai thứ tự cho đến khi đủ. | Reorder buffer phải có giới hạn sequence, byte, số entry và thời gian sống. |
| Retransmission không thể gây xử lý trùng vì UDP không kết nối. | Bản gửi lại có thể đến cùng bản ban đầu; receiver cần message ID và chống trùng. |

## 13. Ghi nhớ

- UDP không bảo đảm thứ tự, giao hàng hoặc không trùng lặp; sequence number là cơ chế do ứng dụng định nghĩa.
- Reorder buffer giữ datagram đến sớm để receiver có thể giao dữ liệu theo thứ tự khi khoảng trống được lấp.
- Gap timeout quyết định khi nào ngừng chờ sequence bị thiếu; request deadline giới hạn toàn bộ thao tác và không được reset theo từng datagram.
- ACK, NACK và SACK phải được định nghĩa ở tầng ứng dụng, gồm cả ý nghĩa chính xác của việc xác nhận.
- Timeout nên dựa trên RTT và độ biến thiên, có backoff/jitter và giới hạn số lần retransmission.
- Message ID, session ID và trạng thái chống trùng giúp tránh thực hiện một thao tác nhiều lần khi datagram hoặc ACK bị gửi lại.
- Reorder buffer, receive window, bảng chống trùng và số phiên đều phải có giới hạn tài nguyên.
- Ứng dụng thời gian thực có thể bỏ dữ liệu quá muộn; ứng dụng truyền tệp thường cần khôi phục đầy đủ và đúng thứ tự.
- Packet capture cho biết thứ tự gói tại điểm quan sát; log ứng dụng mới cho biết sequence đã được giao và xử lý ra sao.

### Tự kiểm tra

1. Sender gửi sequence 20, 21, 22 nhưng receiver nhận 20, 22, 21. Reorder buffer giúp receiver giao dữ liệu đúng thứ tự như thế nào?
2. Vì sao receiver cần gap timeout khi đã nhận sequence 22 nhưng còn thiếu 21?
3. Phân biệt request timeout với gap timeout. Vì sao không nên reset request deadline khi nhận một datagram mới?
4. Sender retransmit sequence 30 vì ACK bị mất, sau đó receiver nhận cả bản ban đầu và bản gửi lại. Cần cơ chế nào để tránh thực hiện thao tác hai lần?
5. Vì sao timeout dựa trên RTT cần có backoff và jitter khi nhiều client cùng giao tiếp với một server?
6. Một luồng video nhận được gói cũ sau thời điểm phát dự kiến. Vì sao bỏ gói có thể tốt hơn chờ retransmission?
7. Nếu sequence number 16 bit quay từ 65535 về 0, receiver cần quy tắc gì để không nhầm 0 là dữ liệu cũ?
