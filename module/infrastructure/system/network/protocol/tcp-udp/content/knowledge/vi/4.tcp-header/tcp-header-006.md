# Các cờ PSH, URG, ECE và CWR

TCP dùng các bit cờ trong header để biểu thị trạng thái kết nối và cách xử lý một số loại dữ liệu. Bốn cờ PSH, URG, ECE và CWR có vai trò khác nhau: PSH liên quan đến việc đẩy dữ liệu lên ứng dụng nhận, URG đánh dấu thông tin về dữ liệu khẩn, còn ECE và CWR tham gia cơ chế thông báo tắc nghẽn tường minh ECN. Hiểu đúng ý nghĩa của chúng giúp đọc TCP header và tránh suy luận sai từ một gói tin đơn lẻ.

Bài học thuộc module **NETWORK_PROTOCOL_TCP_UDP**. Module giúp hiểu TCP truyền luồng byte có kết nối và UDP chuyển datagram gọn nhẹ, cùng các đánh đổi về thứ tự, độ tin cậy và độ trễ. Trong phạm vi bài này, ta tập trung vào bốn cờ của TCP header và cách nhận biết chúng trong packet capture.

## Mục tiêu

Sau bài học, bạn có thể:

- Xác định vị trí và ý nghĩa của PSH, URG, ECE và CWR trong TCP header.
- Giải thích PSH không tạo ranh giới thông điệp và không bảo đảm ứng dụng nhận dữ liệu ngay lập tức.
- Mô tả URG và urgent pointer, đồng thời nhận biết hạn chế của cơ chế dữ liệu khẩn trong API hiện đại.
- Giải thích ECE và CWR trong quá trình thương lượng, báo hiệu và phản ứng với ECN.
- Đọc các cờ này trong Wireshark hoặc tcpdump và phân biệt tín hiệu giao thức với kết luận về ứng dụng hay tình trạng mạng.

## 1. Vị trí các cờ trong TCP header

TCP header có trường điều khiển chứa các bit cờ. Header TCP cơ bản có độ dài tối thiểu 20 byte; nếu có TCP options, header dài hơn. Trong cách trình bày hiện đại, trường điều khiển gồm các bit như NS, CWR, ECE, URG, ACK, PSH, RST, SYN và FIN. Một số công cụ hiển thị nhóm cờ điều khiển thành các ký hiệu rời như [P.], [U], [E] hoặc [W].

Bài học này tập trung vào bốn cờ:

| Cờ | Tên đầy đủ | Vai trò chính |
|---|---|---|
| PSH | Push | Báo hiệu dữ liệu nên được chuyển lên phía ứng dụng nhận theo ngữ nghĩa push của TCP |
| URG | Urgent | Cho biết trường Urgent Pointer có ý nghĩa và đánh dấu ranh giới dữ liệu khẩn |
| ECE | ECN-Echo | Báo hiệu thông tin ECN; trong kết nối ECN, ACK có ECE có thể phản ánh gói IP đã được đánh dấu tắc nghẽn |
| CWR | Congestion Window Reduced | Cho biết bên gửi đã phản ứng với tín hiệu tắc nghẽn bằng cách giảm congestion window |

Các cờ không phải là thông điệp ứng dụng độc lập. Chúng là tín hiệu điều khiển của TCP và phải được diễn giải trong ngữ cảnh kết nối, chiều truyền, số thứ tự, ACK, IP header và các gói liền kề.

## 2. PSH — Push

PSH là viết tắt của *Push*. Cờ này liên quan đến việc chuyển dữ liệu đã nhận lên tiến trình ứng dụng. Khi bên gửi đặt PSH, nó báo cho TCP phía nhận rằng dữ liệu nên được đẩy đến ứng dụng mà không chờ gom thêm dữ liệu theo cách thông thường của bộ đệm.

Điều này hữu ích cho ứng dụng tương tác, nơi việc trì hoãn dữ liệu trong bộ đệm có thể làm tăng cảm giác trễ. Tuy nhiên, PSH không phải lệnh buộc hệ điều hành phải lập tức chạy tiến trình nhận, và cũng không tạo ra một ranh giới thông điệp.

### PSH không thay thế framing

TCP cung cấp một luồng byte liên tục, có thứ tự. Ứng dụng nhận vẫn có thể nhận dữ liệu theo từng phần khác với cách ứng dụng gửi dữ liệu. Ví dụ, phía gửi thực hiện hai lần ghi:

~~~text
send("HELLO")
send("WORLD")
~~~

Phía nhận có thể đọc được HELLOWORLD trong một lần recv, hoặc đọc HEL rồi LOWORLD, hoặc nhận thành các phần khác. Việc đặt PSH trên một segment không làm cho mỗi lần send trở thành một thông điệp độc lập ở phía nhận.

Vì vậy, giao thức ứng dụng vẫn cần framing như tiền tố độ dài, dấu phân cách có quy tắc escape hoặc thông điệp kích thước cố định. PSH không thể thay thế các cơ chế này.

### PSH và cách quan sát

Trong packet capture, Wireshark có thể hiển thị cờ PSH trong cột Info hoặc phần TCP Flags. Một segment có PSH thường được biểu diễn bằng PSH, ACK nếu ACK cũng được đặt. Điều này chỉ cho biết bit PSH xuất hiện trong segment đó; nó không chứng minh ứng dụng nhận đã đọc dữ liệu ngay thời điểm gói đến.

Không nên kết luận mọi dữ liệu tương tác đều phải có PSH hoặc mọi segment có PSH đều là dấu hiệu tối ưu hiệu năng. Cách hệ điều hành và ngăn xếp TCP tạo, truyền và xử lý segment phụ thuộc triển khai.

## 3. URG — Urgent

URG là viết tắt của *Urgent*. Khi bit URG được đặt, trường **Urgent Pointer** trong TCP header có ý nghĩa. Trường này xác định vị trí ranh giới liên quan đến dữ liệu khẩn trong không gian số thứ tự TCP.

Urgent Pointer không phải là một con trỏ bộ nhớ và cũng không phải số byte tùy ý tính từ đầu toàn bộ kết nối. Nó được diễn giải tương đối với sequence number của segment theo quy tắc TCP. Trong cách mô tả của TCP hiện đại, nó chỉ ra số thứ tự của octet đứng ngay sau vùng dữ liệu khẩn. Vì vậy, cần xem cả sequence number, độ dài payload và urgent pointer khi phân tích.

### Dữ liệu khẩn có phải kênh riêng?

Không. Dữ liệu khẩn vẫn thuộc luồng byte TCP. URG cung cấp một cách đánh dấu ranh giới để phía nhận nhận biết một phần dữ liệu cần được xử lý đặc biệt. Nó không tạo một luồng truyền độc lập, không bỏ qua cơ chế tin cậy/thứ tự của TCP và không làm dữ liệu khẩn vượt qua các byte trước nó.

Trong các API socket kiểu BSD, ứng dụng có thể dùng cơ chế *out-of-band* (OOB), ví dụ cờ MSG_OOB khi gửi hoặc nhận. Tuy nhiên, cách ánh xạ dữ liệu khẩn của TCP vào API OOB khác nhau giữa các hệ điều hành và thư viện. Một số triển khai truyền thống chỉ xem một byte là dữ liệu OOB có thể truy cập riêng, dù khái niệm urgent pointer của giao thức đánh dấu ranh giới trong luồng. Do đó, không nên giả định mọi nền tảng xử lý toàn bộ vùng urgent theo cùng một cách.

### Khi nào cần chú ý đến URG?

URG hiếm gặp trong nhiều ứng dụng Internet hiện đại. Một số giao thức hoặc ứng dụng cũ từng sử dụng cơ chế này để gửi tín hiệu điều khiển khẩn. Khi phân tích hệ thống thực tế, nếu thấy URG:

1. Xác định segment thuộc kết nối nào và chiều truyền nào.
2. Đọc sequence number, payload length và Urgent Pointer.
3. Kiểm tra ứng dụng có sử dụng API OOB hay không.
4. Đối chiếu hành vi nhận ở cả hai đầu và tài liệu của hệ điều hành/thư viện.

Chỉ nhìn thấy URG không đủ để kết luận dữ liệu đã được xử lý khẩn, bị ưu tiên trên mạng hoặc được chuyển đến ứng dụng ngay lập tức.

## 4. ECE và CWR — tín hiệu ECN

ECE và CWR thường được gặp cùng cơ chế **Explicit Congestion Notification (ECN)**. ECN cho phép mạng báo hiệu tắc nghẽn bằng cách đánh dấu gói IP thay vì nhất thiết phải loại bỏ gói. TCP có thể sử dụng thông tin này để điều chỉnh tốc độ truyền.

ECN không xóa bỏ congestion control. Nó bổ sung một cách báo hiệu tắc nghẽn sớm hơn hoặc khác với việc suy luận mất gói. Bên gửi vẫn cần giảm lượng dữ liệu đang truyền khi nhận được tín hiệu phù hợp.

### ECN diễn ra ở nhiều tầng

Để hiểu ECE và CWR, cần phân biệt:

- **IP layer:** trường ECN trong IP header cho biết gói có khả năng ECN hay đã bị đánh dấu tắc nghẽn.
- **Router hoặc nút mạng hỗ trợ ECN:** khi gặp tắc nghẽn và gói đủ điều kiện, nút mạng có thể đánh dấu gói bằng mã Congestion Experienced (CE) thay vì loại bỏ nó.
- **TCP receiver:** nhận gói IP có đánh dấu CE và phản ánh thông tin đó về phía gửi bằng cờ ECE trong TCP ACK.
- **TCP sender:** nhận ECE, giảm congestion window theo thuật toán congestion control và báo lại rằng đã phản ứng bằng cờ CWR.

Như vậy, ECE và CWR là cờ trong TCP header, còn dấu CE nằm trong trường ECN của IP header. Không được nhầm chúng là cùng một bit hoặc cùng một tầng.

### Thương lượng ECN khi bắt tay TCP

Hai đầu cần thương lượng khả năng ECN trong giai đoạn thiết lập kết nối. Theo cơ chế ECN cho TCP được chuẩn hóa:

1. Bên khởi tạo gửi SYN với cả ECE và CWR được đặt để thông báo hỗ trợ ECN.
2. Nếu bên kia hỗ trợ và chấp nhận ECN, nó trả lời SYN-ACK với ECE được đặt và CWR không được đặt.
3. Sau khi thương lượng thành công, hai bên có thể sử dụng ECN trong dữ liệu của kết nối.

Đây là cách diễn giải cờ trong các gói SYN/SYN-ACK. Không nên áp dụng quy tắc này cho mọi segment ECE/CWR trong giai đoạn truyền dữ liệu, vì ngữ nghĩa của chúng khi kết nối đã được thiết lập khác với giai đoạn thương lượng.

### ECE trong giai đoạn truyền dữ liệu

Sau khi ECN được thương lượng, bên gửi có thể đánh dấu các gói IP mang dữ liệu TCP là ECN-capable. Nếu một nút mạng phát hiện tắc nghẽn, nó có thể đổi trường ECN của gói IP thành CE.

Khi TCP phía nhận nhận được gói mang dấu CE, nó gửi ACK có cờ ECE được đặt để thông báo tín hiệu tắc nghẽn về phía gửi. ECE có thể tiếp tục xuất hiện trong các ACK tiếp theo theo quy tắc ECN cho đến khi phía gửi báo đã phản ứng.

ECE vì vậy là tín hiệu phản hồi tắc nghẽn. Nó không có nghĩa payload TCP bị lỗi, dữ liệu bị hỏng hay gói đã bị mất. Nó cho biết mạng đã báo hiệu tắc nghẽn bằng ECN.

### CWR sau khi bên gửi giảm congestion window

Khi bên gửi nhận được ECE, nó phải phản ứng theo thuật toán congestion control, thường bao gồm giảm congestion window. Sau khi thực hiện việc giảm cửa sổ, bên gửi đặt cờ CWR trong một segment dữ liệu mới để báo cho phía nhận rằng nó đã phản ứng với tín hiệu ECN.

CWR là viết tắt của *Congestion Window Reduced*. Nó không có nghĩa router đã giảm cửa sổ, và cũng không phải yêu cầu bên nhận giảm cửa sổ nhận (rwnd). Đây là thông báo từ bên gửi TCP rằng congestion window phía gửi đã được điều chỉnh.

### Sơ đồ trao đổi tín hiệu ECN

~~~text
TCP sender             Network/router             TCP receiver
    |                         |                         |
    |-- IP packet ECT ------->|                         |
    |                         |-- thấy tắc nghẽn        |
    |                         |-- đánh dấu IP là CE --->|
    |                         |                         |
    |<---------------- TCP ACK có ECE ------------------|
    |                                                   |
    | giảm congestion window                            |
    |                                                   |
    |-- TCP segment có CWR ---------------------------->|
    |                                                   |
~~~

Sơ đồ giản lược để thể hiện chiều tín hiệu. Trong thực tế có thể có nhiều segment, ACK, lần đánh dấu CE và các gói bị mất hoặc truyền lại. ECE/CWR phải được đọc cùng trường ECN trong IP header và chuỗi gói của kết nối.

## 5. Phân biệt bốn cờ

| Cờ | Tầng/ý nghĩa | Ai thường đặt? | Cần quan sát cùng |
|---|---|---|---|
| PSH | TCP: push dữ liệu đến ứng dụng nhận | TCP sender | Payload, sequence number, ACK và hành vi ứng dụng |
| URG | TCP: Urgent Pointer có ý nghĩa | TCP sender | Urgent Pointer, sequence number, payload length, API OOB |
| ECE | TCP: ECN-Echo hoặc thương lượng ECN trên SYN/SYN-ACK | Receiver trong phản hồi ECN; các đầu trong bắt tay theo quy tắc thương lượng | ECN field của IP, ACK, SYN/SYN-ACK, chiều truyền |
| CWR | TCP: sender đã giảm congestion window sau tín hiệu ECN | TCP sender | ECE trước đó, IP ECN field, congestion window và chuỗi segment |

Các cờ có thể xuất hiện đồng thời với ACK hoặc các cờ khác. Ví dụ, segment dữ liệu có thể mang PSH, ACK; ACK phản hồi ECN có thể mang ECE; một segment dữ liệu sau khi giảm cửa sổ có thể mang CWR, ACK. Việc kết hợp cờ phải được giải thích theo trạng thái TCP và giai đoạn kết nối.

## 6. Đọc các cờ trong Wireshark và tcpdump

### Wireshark

Mở một capture, chọn segment TCP rồi mở phần **Transmission Control Protocol**. Trong trường Flags, Wireshark hiển thị trạng thái từng bit, gồm Push, Urgent, ECN-Echo và Congestion Window Reduced. Tên trường hoặc cách trình bày có thể thay đổi nhẹ theo phiên bản Wireshark.

Một số display filter hữu ích:

- `tcp.flags.push == 1` — segment có PSH.
- `tcp.flags.urg == 1` — segment có URG.
- `tcp.flags.ece == 1` — segment có ECE.
- `tcp.flags.cwr == 1` — segment có CWR.
- `tcp.flags.syn == 1` — segment có SYN, hữu ích để tìm giai đoạn bắt tay.
- `ip.dsfield.ecn` — xem giá trị ECN trong trường DS field của IPv4.
- `ipv6.tclass.ecn` — xem giá trị ECN trong Traffic Class của IPv6.

Tên field filter có thể khác theo phiên bản; có thể dùng thanh Display Filter autocomplete hoặc chọn trực tiếp trường trong packet details để tạo filter đúng.

### tcpdump

Có thể lọc TCP và xem cờ bằng tcpdump:

~~~bash
tcpdump -nn -vv 'tcp'
~~~

Tùy phiên bản, tcpdump hiển thị các ký hiệu cờ trong phần tóm tắt. Các ký hiệu thường gặp gồm P cho PSH, U cho URG, E cho ECE và W cho CWR; hãy kiểm tra chú giải của phiên bản đang sử dụng. Để lưu capture rồi phân tích chi tiết:

~~~bash
tcpdump -ni eth0 -s 0 -w tcp-flags.pcap 'tcp'
~~~

Sau đó mở tcp-flags.pcap bằng Wireshark. Khi cần điều tra ECN, hãy bật hiển thị chi tiết IP header để đọc trường ECN của IP song song với cờ ECE/CWR trong TCP.

### Quy trình phân tích một dấu hiệu

Khi capture cho thấy một cờ ít gặp, hãy làm theo thứ tự:

1. Xác định đúng luồng TCP bằng địa chỉ nguồn/đích, cổng và chiều truyền.
2. Xác định segment thuộc SYN/SYN-ACK, ACK hay giai đoạn truyền dữ liệu.
3. Đọc sequence number, acknowledgment number, độ dài payload và các TCP options liên quan.
4. Với ECE/CWR, kiểm tra ECN field của IP header và các segment trước/sau để xác định chuỗi báo hiệu.
5. Đối chiếu log hoặc hành vi của ứng dụng trước khi kết luận về độ trễ hay lỗi.

Không nên kết luận tắc nghẽn chỉ từ một gói có ECE mà không kiểm tra ECN negotiation và ngữ cảnh luồng. Cũng không nên suy ra ứng dụng đã đọc dữ liệu chỉ vì segment có PSH.

## 7. Ví dụ tình huống

### Tình huống A: segment có PSH, ACK

Capture hiển thị một segment từ máy khách đến máy chủ với cờ PSH, ACK và có payload.

Có thể kết luận rằng segment mang dữ liệu TCP và bit PSH được đặt. Không thể kết luận rằng payload tương ứng một thông điệp ứng dụng hoàn chỉnh, rằng máy chủ đã xử lý nó ngay lập tức hoặc rằng mỗi lần ghi của máy khách có một segment tương ứng.

Bước tiếp theo là dùng Follow TCP Stream, kiểm tra framing của giao thức ứng dụng và đối chiếu thời điểm ứng dụng đọc dữ liệu.

### Tình huống B: segment có URG

Capture hiển thị URG cùng một giá trị Urgent Pointer khác 0.

Điều này cho biết urgent pointer có ý nghĩa trong segment. Hãy tính vị trí ranh giới theo quy tắc sequence number, kiểm tra độ dài payload và xem ứng dụng có dùng OOB API hay không. Đừng mặc định dữ liệu được ưu tiên truyền trên mạng hoặc được tách thành một kết nối riêng.

### Tình huống C: ACK có ECE, sau đó có CWR

Trong một kết nối đã thương lượng ECN, receiver nhận gói IP có trường ECN là CE và phản hồi ACK có ECE. Sender nhận ACK, giảm congestion window rồi gửi segment có CWR.

Chuỗi này phù hợp với cơ chế báo hiệu tắc nghẽn ECN. Để xác nhận, cần kiểm tra SYN/SYN-ACK có thương lượng ECN, gói IP có ECT/CE và thứ tự các ACK/segment. Nếu chỉ có một gói ECE hoặc CWR riêng lẻ, chưa đủ dữ kiện để tái dựng toàn bộ phản ứng congestion control.

## 8. Những nhầm lẫn thường gặp

- **“PSH đánh dấu cuối thông điệp.”** Sai. PSH không tạo ranh giới thông điệp; ứng dụng vẫn cần framing.
- **“PSH buộc ứng dụng nhận đọc dữ liệu ngay.”** Sai. Nó là tín hiệu TCP liên quan đến push, không điều khiển lịch chạy của tiến trình.
- **“URG tạo kênh dữ liệu riêng.”** Sai. Dữ liệu vẫn thuộc luồng byte TCP; cách API OOB trình bày dữ liệu phụ thuộc nền tảng.
- **“Urgent Pointer là vị trí byte trong bộ nhớ.”** Sai. Đây là trường trong TCP header, được diễn giải theo sequence number.
- **“ECE nằm trong IP header.”** Sai. ECE là cờ TCP; dấu CE và trạng thái ECN-capable nằm trong trường ECN của IP header.
- **“ECE có nghĩa gói bị mất.”** Sai. ECE phản ánh tín hiệu ECN; gói có thể đã được đánh dấu thay vì bị loại bỏ.
- **“CWR là receiver giảm receive window.”** Sai. CWR báo sender đã giảm congestion window phía gửi để phản ứng với ECN.
- **“Thấy CWR là biết toàn mạng đã hết tắc nghẽn.”** Sai. CWR chỉ báo phản ứng của sender; tình trạng mạng phải được đánh giá bằng nhiều gói và chỉ số khác.

## 9. Tự kiểm tra

**Câu 1:** Một segment có PSH. Có thể dùng PSH để tách payload thành một thông điệp ứng dụng không?

**Trả lời:** Không. PSH không định nghĩa framing và không bảo đảm một segment tương ứng một thông điệp. Ứng dụng cần tự quy định ranh giới thông điệp.

**Câu 2:** Khi URG được đặt, trường nào trong TCP header trở nên có ý nghĩa?

**Trả lời:** Urgent Pointer. Trường này xác định ranh giới liên quan đến dữ liệu khẩn theo sequence number; ứng dụng và hệ điều hành có thể cung cấp cách truy cập OOB khác nhau.

**Câu 3:** Router đánh dấu một gói IP là CE. Receiver TCP thường báo hiệu việc này về sender bằng cách nào?

**Trả lời:** Trong một kết nối ECN đã thương lượng, receiver gửi ACK có cờ ECE để phản ánh dấu hiệu tắc nghẽn.

**Câu 4:** Vì sao sender đặt CWR sau khi nhận ECE?

**Trả lời:** Sender giảm congestion window theo cơ chế congestion control rồi đặt CWR để báo rằng nó đã phản ứng với tín hiệu ECN.

**Câu 5:** Wireshark hiển thị ECE nhưng bạn chưa kiểm tra SYN/SYN-ACK. Có thể kết luận kết nối đã dùng ECN thành công không?

**Trả lời:** Chưa. Cần xác minh thương lượng ECN lúc bắt tay và kiểm tra trường ECN của IP header cùng chuỗi gói sau đó.

## Ghi nhớ

PSH liên quan đến việc đẩy dữ liệu lên ứng dụng nhận nhưng không tạo ranh giới thông điệp. URG làm cho Urgent Pointer có ý nghĩa và đánh dấu ranh giới dữ liệu khẩn trong luồng TCP; cách ứng dụng truy cập dữ liệu OOB tùy nền tảng. ECE phản ánh tín hiệu ECN về phía gửi, còn CWR báo sender đã giảm congestion window để phản ứng. Khi phân tích, hãy đọc các cờ trong ngữ cảnh cả kết nối, sequence/ACK và trường ECN của IP thay vì diễn giải một bit riêng lẻ.

