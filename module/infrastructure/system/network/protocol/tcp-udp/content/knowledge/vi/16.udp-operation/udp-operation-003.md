# Mất, trùng và đảo thứ tự datagram

UDP gửi dữ liệu theo từng datagram độc lập. Giao thức giữ ranh giới thông điệp, nhưng không bảo đảm datagram sẽ đến nơi, chỉ đến một lần hay đến theo đúng thứ tự gửi. Một datagram có thể bị mất trên đường truyền hoặc tại máy nhận; một thông điệp có thể xuất hiện nhiều lần do ứng dụng gửi lại sau timeout; và datagram gửi sau có thể đến trước datagram gửi trước.

Ba hiện tượng **mất (loss)**, **trùng (duplication)** và **đảo thứ tự (reordering)** có ảnh hưởng khác nhau đến ứng dụng. UDP không tự phát hiện và phục hồi chúng bằng ACK, sequence number hay retransmission. Nếu nghiệp vụ cần độ tin cậy, ứng dụng phải thiết kế cơ chế nhận diện thông điệp, xác nhận, gửi lại, loại trùng và xử lý dữ liệu đến muộn. Với ứng dụng thời gian thực, bỏ dữ liệu quá trễ đôi khi tốt hơn chờ đủ mọi datagram.

## 1. UDP không bảo đảm delivery, uniqueness hoặc ordering

Một lần gửi UDP tạo một datagram với payload và địa chỉ đích. UDP cung cấp checksum để phát hiện một số lỗi dữ liệu, nhưng không có các trường và trạng thái vận chuyển để bảo đảm giao nhận như TCP:

- **Không bảo đảm delivery:** datagram có thể bị loại bỏ trước khi đến socket nhận. UDP không tự gửi lại.
- **Không bảo đảm uniqueness:** ứng dụng có thể nhận nhiều datagram mang cùng thông điệp. UDP không có số thứ tự hoặc bộ nhớ trạng thái để tự loại bản trùng.
- **Không bảo đảm ordering:** datagram đến sau có thể được giao cho ứng dụng trước datagram đến trước. UDP không sắp xếp lại theo thứ tự gửi.

Điều này không có nghĩa UDP luôn mất, trùng hoặc đảo thứ tự. Trên một đường truyền ổn định, các datagram có thể đến rất đều và theo thứ tự. Điểm quan trọng là ứng dụng không được dựa vào sự ổn định quan sát được trong một lần chạy như một bảo đảm của giao thức.

Ví dụ ứng dụng gửi ba datagram:

```text
Datagram A: sequence = 100
Datagram B: sequence = 101
Datagram C: sequence = 102
```

Receiver có thể quan sát bất kỳ trường hợp nào sau đây:

| Kết quả | Ý nghĩa |
|---|---|
| A, B, C | Đến đủ và đúng thứ tự |
| A, C | B bị mất hoặc không được ứng dụng nhận |
| A, B, B, C | B xuất hiện hai lần |
| B, A, C | A và B bị đảo thứ tự |
| C, A | B mất; C đến trước A |
| Không có datagram nào | Có thể mất toàn bộ đợt gửi hoặc receiver không nhận được |

Sequence trong ví dụ là trường do ứng dụng tự định nghĩa trong payload; UDP header không có trường sequence number.

## 2. Datagram bị mất ở đâu?

Mất datagram có thể xảy ra ở nhiều điểm từ sender đến ứng dụng receiver. Không phải mọi trường hợp đều do một router làm rơi packet.

### Tại sender

- Ứng dụng gửi sai địa chỉ hoặc cổng đích.
- Gửi lỗi do socket đóng, buffer hệ điều hành hoặc giới hạn tài nguyên.
- Datagram lớn hơn giới hạn cho phép của socket/API hoặc không phù hợp với MTU.
- Ứng dụng gửi nhưng không kiểm tra giá trị trả về và lỗi từ API.

### Trên đường truyền

- Hàng đợi router, switch, access point hoặc NIC bị đầy và loại bỏ packet.
- Wi-Fi có nhiễu, suy hao hoặc roaming; một số frame bị loại sau các lần thử truyền lại ở liên kết.
- Firewall, ACL, NAT hoặc thiết bị bảo mật loại bỏ datagram theo chính sách.
- MTU không phù hợp; packet hoặc một fragment bị loại, hoặc thông báo Packet Too Big/Fragmentation Needed không đến được sender.
- Đường định tuyến thay đổi, có lỗi liên kết hoặc đường truyền tạm thời gián đoạn.

### Tại receiver

- UDP receive buffer hoặc socket queue đầy.
- Ứng dụng đọc socket quá chậm hoặc không đọc trong một khoảng thời gian.
- Datagram đến cổng không có socket phù hợp.
- Datagram hỏng checksum bị loại bỏ.
- IP không tái lắp được datagram đã phân mảnh vì thiếu fragment hoặc hết thời gian chờ reassembly.

Vì vậy, “sender đã gọi sendto() thành công” chỉ cho biết dữ liệu đã được chấp nhận ở một bước của ngăn xếp cục bộ; nó không chứng minh datagram đã đến máy đích, được socket nhận hay được ứng dụng xử lý.

## 3. Ảnh hưởng của IP fragmentation đến UDP loss

UDP không phân mảnh payload ở tầng vận chuyển. Nếu UDP datagram lớn hơn Path MTU, IP có thể phải phân mảnh hoặc packet có thể bị loại và báo lỗi:

- Với IPv4, packet có thể được phân mảnh tại nguồn hoặc router nếu cờ DF không ngăn phân mảnh. Máy đích phải nhận đủ các fragment và tái lắp trước khi giao UDP datagram.
- Với IPv6, router không phân mảnh packet trên đường đi. Nguồn có thể dùng Fragment Header, nhưng Path MTU Discovery thường giúp chọn kích thước phù hợp; router có thể gửi ICMPv6 Packet Too Big.

Nếu datagram được chia thành nhiều fragment và chỉ một fragment bị mất, máy đích không thể tái lắp datagram hoàn chỉnh. Ứng dụng thường không nhận được một phần payload như một UDP datagram hợp lệ. Do đó, một datagram lớn có thể mất toàn bộ chỉ vì một fragment thất lạc.

Ví dụ, một datagram cần bốn fragment. Nếu xác suất mất độc lập của mỗi fragment là 1%, xác suất tất cả bốn fragment đến nơi là khoảng 0,99⁴, tức xấp xỉ 96,06%. Xác suất datagram không tái lắp được là khoảng 3,94%. Đây chỉ là mô hình minh họa giả định mất độc lập; trong mạng thật, mất gói thường có tương quan theo burst và hàng đợi.

Ứng dụng thường nên tránh UDP datagram lớn hơn Path MTU khi có thể. Chia thông điệp ở tầng ứng dụng thành các đơn vị nhỏ có ID và số thứ tự giúp ứng dụng có thể xử lý từng phần, phát hiện phần thiếu và chỉ gửi lại phần cần thiết. Cách chia này là phân mảnh ở tầng ứng dụng, có header và quy tắc reassembly riêng; nó khác IP fragmentation.

## 4. Vì sao datagram có thể bị trùng?

UDP không tự retransmit, nhưng datagram trùng vẫn có thể xuất hiện. Nguyên nhân thường gặp là cơ chế gửi lại ở tầng ứng dụng hoặc hệ thống mạng:

- **Ứng dụng retry sau timeout:** sender không nhận phản hồi kịp thời nên gửi lại yêu cầu. Yêu cầu đầu có thể đã đến và được xử lý, nhưng phản hồi bị mất hoặc chậm; receiver thấy hai yêu cầu giống nhau.
- **ACK/response bị mất:** receiver đã xử lý datagram đầu, nhưng sender không biết nên gửi lại. Nếu receiver không có cơ chế deduplication, thao tác có thể được thực hiện hai lần.
- **Gửi qua nhiều đường hoặc cơ chế dự phòng:** một số ứng dụng hoặc hệ thống truyền song song cùng thông điệp qua nhiều đường, dẫn đến receiver nhận nhiều bản.
- **Phản chiếu hoặc nhân bản ở thiết bị mạng/capture:** cấu hình SPAN, packet broker, tunnel hoặc thiết bị trung gian có thể khiến cùng một packet xuất hiện nhiều lần trong bản ghi. Cần xác nhận đó là datagram trùng thực sự đến socket hay chỉ là bản ghi capture.

Không nên kết luận mọi datagram giống payload đều là duplicate. Hai thông điệp độc lập có thể có nội dung giống hệt nhau. Để nhận diện bản trùng, ứng dụng cần ID thông điệp hoặc khóa nghiệp vụ duy nhất, thường kết hợp session/epoch để tránh nhầm sau khi tiến trình khởi động lại.

## 5. Datagram đến sai thứ tự vì sao?

Các datagram được gửi theo thứ tự có thể đi qua hàng đợi hoặc tuyến đường khác nhau. Datagram gửi sau có thể vượt datagram gửi trước khi:

- Các đường truyền có độ trễ khác nhau do ECMP, multipath hoặc load balancing.
- Một packet phải chờ trong hàng đợi dài hơn packet khác.
- Liên kết không dây thực hiện truyền lại ở tầng liên kết cho một frame, trong khi frame sau đi qua nhanh hơn.
- Đường đi thay đổi hoặc các packet được xử lý trên các CPU/queue khác nhau.
- Ứng dụng phát nhiều datagram nhanh hơn khả năng xử lý của receiver, khiến thứ tự xử lý ở tầng ứng dụng khác với thứ tự gửi.

Ví dụ:

```text
Sender gửi:      A(100), B(101), C(102)
Receiver nhận:   B(101), A(100), C(102)
```

Nếu receiver xử lý ngay từng datagram khi nhận, trạng thái ứng dụng có thể đi qua B rồi quay lại A. Với dữ liệu hình ảnh, âm thanh, trạng thái thiết bị hoặc sự kiện, điều này có thể làm hiển thị giật, trạng thái cũ ghi đè trạng thái mới hoặc phép tính phụ thuộc thứ tự cho kết quả sai.

## 6. Phát hiện loss, duplicate và reordering bằng sequence ID

UDP không cung cấp sequence number, nên giao thức ứng dụng có thể đặt một header riêng trong payload. Một thiết kế đơn giản có thể gồm:

| Trường ứng dụng | Mục đích |
|---|---|
| Session ID hoặc epoch | Phân biệt một phiên gửi với phiên trước, nhất là sau restart |
| Message ID | Nhận diện duy nhất một thông điệp để phát hiện bản trùng |
| Sequence Number | Xác định thứ tự tương đối của thông điệp trong một luồng |
| Timestamp hoặc send time | Ước lượng độ trễ và thời gian tồn tại |
| Deadline/TTL ứng dụng | Xác định thông điệp còn hữu ích đến thời điểm nào |
| Payload length/type | Kiểm tra định dạng và cách diễn giải nội dung |

Ví dụ receiver theo dõi sequence number:

```text
Expected sequence = 100

Nhận 100 -> xử lý, Expected = 101
Nhận 102 -> giữ tạm, phát hiện thiếu 101
Nhận 101 -> xử lý 101, sau đó lấy 102 khỏi reorder buffer
```

Nếu receiver nhận sequence 102 nhưng 101 không đến trước deadline, nó có thể:

- Báo mất 101 nếu ứng dụng cần thống kê hoặc yêu cầu sender gửi lại.
- Bỏ qua 101 và tiếp tục với 102 nếu dữ liệu mới có giá trị hơn dữ liệu cũ.
- Chờ thêm trong một khoảng ngắn nếu thứ tự là quan trọng và độ trễ cho phép.

Sequence number nên có độ dài đủ lớn và được so sánh theo modulo khi quay vòng. Với sequence 32 bit, không nên so sánh bằng phép trừ số nguyên có dấu đơn giản mà không xử lý wrap-around; thường chỉ so sánh các sequence nằm trong một cửa sổ nhỏ hơn một nửa không gian số. Session ID/epoch giúp phân biệt sequence cũ còn sót trên mạng với sequence mới sau khi ứng dụng khởi động lại.

## 7. Reorder buffer: giữ tạm datagram đến sớm

**Reorder buffer** là vùng nhớ ở receiver để giữ các datagram đến trước khi các datagram đứng trước chúng xuất hiện. Ứng dụng duy trì sequence number kế tiếp cần xử lý, lưu tạm các datagram nằm sau khoảng trống và chỉ giao cho logic nghiệp vụ khi thứ tự đã liên tục.

```mermaid
flowchart TD
    A[Nhận UDP datagram] --> B{Message ID đã xử lý?}
    B -->|Có| C[Bỏ bản trùng]
    B -->|Không| D{Sequence = expected?}
    D -->|Có| E[Xử lý datagram]
    E --> F[Tăng expected và lấy các gói liên tiếp trong buffer]
    D -->|Lớn hơn expected| G[Đưa vào reorder buffer]
    G --> H[Khởi động hoặc kiểm tra deadline chờ gap]
    H --> I{Datagram thiếu đến kịp?}
    I -->|Có| E
    I -->|Không| J[Áp dụng chính sách: báo mất, bỏ qua hoặc yêu cầu gửi lại]
    D -->|Cũ hơn expected| K[Bỏ qua hoặc xử lý theo chính sách duplicate/stale]
```

Reorder buffer cần có giới hạn:

- **Giới hạn số lượng và bộ nhớ:** tránh một sender làm receiver cấp phát vô hạn bằng cách gửi sequence rất xa phía trước.
- **Giới hạn thời gian chờ:** không giữ một khoảng trống vô hạn; mỗi datagram nên có deadline hoặc thời gian chờ tối đa.
- **Chính sách khi gap không được lấp:** bỏ dữ liệu đã quá cũ, báo loss, yêu cầu retransmit hoặc đánh dấu luồng không liên tục.
- **Chính sách khi buffer đầy:** loại datagram cũ nhất, mới nhất hoặc theo ưu tiên nghiệp vụ; lựa chọn phụ thuộc loại dữ liệu.

Reorder buffer làm tăng latency vì ứng dụng phải đợi datagram trước. Với voice/video tương tác, thời gian chờ quá lâu thường tệ hơn việc bỏ một frame hoặc che lấp âm thanh bị thiếu. Với truyền file hoặc giao dịch, chờ đủ dữ liệu và yêu cầu truyền lại có thể phù hợp hơn.

## 8. Deduplication và idempotency

**Deduplication** là phát hiện và loại bỏ thông điệp đã được xử lý. Receiver lưu một tập Message ID gần đây hoặc một cửa sổ sequence number để nhận ra datagram lặp. Khi thấy một ID đã xử lý, receiver có thể bỏ payload và gửi lại response đã lưu nếu giao thức yêu cầu.

Không nên lưu mọi ID mãi mãi. Bộ nhớ deduplication cần giới hạn theo số lượng hoặc thời gian; phạm vi lưu phải dài hơn khoảng thời gian sender có thể retry. Với hệ thống phân tán, lưu ID và kết quả xử lý có thể cần thao tác nguyên tử cùng cập nhật nghiệp vụ để tránh crash giữa lúc thực hiện tác vụ và ghi nhận ID.

**Idempotency (tính lặp an toàn)** bổ sung một lớp bảo vệ: xử lý cùng một yêu cầu nhiều lần vẫn cho kết quả nghiệp vụ tương đương với xử lý một lần. Ví dụ, yêu cầu “đặt trạng thái thiết bị thành ON” có thể idempotent; yêu cầu “tăng số dư thêm 100” không idempotent nếu không có transaction ID hoặc kiểm tra trùng.

Một thiết kế đáng tin cậy thường dùng cả hai:

1. Sender gắn một Request ID duy nhất cho thao tác.
2. Receiver kiểm tra Request ID đã xử lý chưa.
3. Nếu đã xử lý, receiver trả lại kết quả đã lưu thay vì thực hiện lần nữa.
4. Nếu chưa, receiver thực hiện thao tác và lưu kết quả cùng Request ID theo cách an toàn.
5. Sender retry cùng Request ID khi timeout; không tạo ID mới cho cùng một thao tác logic.

Deduplication không tự đảm bảo thứ tự. Một thông điệp có thể chưa từng được nhận nhưng sequence của nó đã cũ so với trạng thái ứng dụng. Receiver cần quyết định riêng cách xử lý stale message và message đến sai thứ tự.

## 9. ACK, retry và timeout ở tầng ứng dụng

Nếu ứng dụng cần biết datagram đã được xử lý, nó phải định nghĩa phản hồi ở tầng ứng dụng. ACK của ứng dụng có thể xác nhận:

- Datagram đã đến socket.
- Thông điệp đã được kiểm tra hợp lệ.
- Yêu cầu đã được xử lý.
- Kết quả nghiệp vụ đã được commit.

Đây là các mức xác nhận khác nhau. Một ACK gửi ngay khi đọc được datagram không nhất thiết có nghĩa thao tác nghiệp vụ đã hoàn tất. Giao thức cần quy định rõ ACK xác nhận điều gì.

Khi không nhận ACK trước timeout, sender có thể retry. Nhưng timeout không chứng minh yêu cầu đầu tiên bị mất: datagram hoặc ACK có thể chỉ bị trễ. Vì vậy, retry cần kết hợp Request ID/deduplication để tránh thực hiện cùng một thao tác nhiều lần.

Một số nguyên tắc:

- Dùng timeout dựa trên latency thực tế và deadline nghiệp vụ; tránh đặt quá ngắn gây retry giả.
- Dùng exponential backoff và jitter để nhiều client không retry cùng lúc sau một sự cố.
- Giới hạn số lần retry và tổng thời gian retry.
- Giữ nguyên Request ID qua các lần retry của cùng một thao tác.
- Trả lại kết quả đã lưu khi nhận lại yêu cầu đã xử lý.
- Dừng retry khi deadline đã hết hoặc khi lỗi không thể phục hồi.

```text
delay = min(initial_delay * 2^attempt, max_delay)
delay = random_between(0, delay)  # full jitter
```

Đoạn giả mã chỉ minh họa backoff có jitter; thuật toán thực tế cần giới hạn số lần thử, deadline và chính sách theo loại lỗi.

## 10. Chọn chính sách theo loại ứng dụng

Không có một chính sách chung cho mọi UDP application. Mục tiêu về latency, độ tin cậy và giá trị của dữ liệu cũ quyết định cách xử lý.

| Loại ứng dụng | Loss | Duplicate | Reordering |
|---|---|---|---|
| Voice/video thời gian thực | Che lấp, nội suy hoặc bỏ frame đã quá trễ | Bỏ theo sequence ID | Buffer ngắn, ưu tiên deadline |
| Telemetry trạng thái định kỳ | Có thể chấp nhận mất một mẫu nếu mẫu sau cập nhật đầy đủ | Loại theo ID | Giữ giá trị mới nhất theo version/sequence |
| Điều khiển thiết bị | ACK và retry có giới hạn; yêu cầu an toàn cần xác nhận rõ | Request ID và idempotency | Kiểm tra sequence/epoch để không áp dụng lệnh cũ |
| Truyền file hoặc dữ liệu lớn | Phát hiện gap và yêu cầu gửi lại phần thiếu | Dedup theo block ID | Reorder buffer hoặc reassembly theo block |
| Game tương tác | Có thể bỏ state update cũ, ưu tiên state mới | Bỏ packet trùng | Buffer ngắn hoặc áp dụng snapshot mới nhất |

### Voice và video

Thông điệp có deadline ngắn. Một frame đến sau khi thời điểm phát đã qua thường không còn giá trị. Receiver có thể dùng sequence number và timestamp để phát hiện gap, giữ một reorder buffer ngắn, sau đó bỏ frame quá muộn và dùng packet loss concealment hoặc frame tiếp theo.

### Telemetry

Nếu mỗi datagram mang trạng thái đầy đủ như nhiệt độ hiện tại hoặc vị trí mới nhất, ứng dụng có thể bỏ mẫu cũ khi đã có sequence mới hơn. Nếu datagram mang delta cần áp dụng đúng thứ tự, mất một mẫu có thể làm trạng thái sai; cần sequence tracking và cơ chế snapshot/resync.

### Lệnh điều khiển và giao dịch

Không nên retry lệnh có tác dụng phụ mà không có Request ID và quy tắc idempotency. Nếu ACK bị mất, sender không biết lệnh đã được thực hiện hay chưa. Receiver cần lưu kết quả theo ID để trả lời nhất quán khi nhận retry.

## 11. Loss, duplication và reordering có thể cùng xảy ra

Ba hiện tượng không loại trừ nhau. Một burst có thể mất datagram 101, nhận datagram 102 trước 100, rồi nhận hai bản của datagram 103 do sender retry. Receiver có thể quan sát:

```text
Sender:   100, 101, 102, 103
Network:  100, [101 lost], 102, 103, 103 (retry duplicate)
Receiver: 100, 102, 103, 103
```

Một receiver có sequence tracking sẽ:

1. Xử lý 100 và chờ 101.
2. Giữ 102 và 103 trong reorder buffer.
3. Nhận bản 103 thứ hai và nhận ra Message ID/sequence đã có; bỏ duplicate.
4. Nếu 101 không đến trước deadline, báo gap hoặc yêu cầu retry.
5. Khi 101 đến, xử lý 101, rồi lần lượt lấy 102 và 103 khỏi buffer.

Nếu 101 không bao giờ đến, receiver cần áp dụng chính sách theo ứng dụng: bỏ qua gap, yêu cầu snapshot mới, hoặc báo lỗi để sender phục hồi. Không nên giữ các datagram phía sau vô thời hạn.

## 12. UDP loss không chỉ được đo bằng packet capture

Packet capture cho biết packet xuất hiện tại điểm bắt gói. Nó không tự chứng minh ứng dụng đã nhận và xử lý datagram. Để khoanh vùng, nên kết hợp:

- **Sender metrics:** số lần gọi send, byte/datagram gửi thành công, lỗi socket và retry ở tầng ứng dụng.
- **Receiver metrics:** số datagram đọc được, lỗi socket, buffer overflow, sequence gap, duplicate ID và packet đến trễ.
- **Network metrics:** interface drops, queue drops, Wi-Fi retries, firewall counters, MTU/fragmentation và thống kê thiết bị.
- **Packet capture:** so sánh capture ở sender egress và receiver ingress để xác định datagram mất ở đoạn nào.

Trên Linux, có thể xem thống kê UDP tổng thể:

```bash
netstat -su
nstat -az | grep -i udp
```

Các bộ đếm thường có thể bao gồm datagram nhận, lỗi nhận, lỗi checksum hoặc lỗi buffer, nhưng tên và mức chi tiết phụ thuộc kernel. Chúng là số liệu toàn máy, không nhất thiết gắn với một socket riêng.

Để xem socket UDP và bộ nhớ hàng đợi:

```bash
ss -u -a -m
```

`ss` giúp kiểm tra socket đang bind và thông tin bộ nhớ/queue tùy hệ thống. Nếu receive queue tăng hoặc socket có dấu hiệu tràn, hãy kiểm tra tốc độ đọc của ứng dụng, buffer socket và mức tải CPU.

Trên Windows, `Get-NetUDPEndpoint` liệt kê endpoint UDP; `Get-NetAdapterStatistics` cung cấp một số bộ đếm lỗi/drop ở giao diện. Dùng Wireshark/Npcap để bắt gói và so sánh với log sequence ID ở ứng dụng. Bộ đếm interface không thay thế thống kê của socket hoặc ứng dụng.

## 13. Phân tích trong Wireshark và tcpdump

Wireshark có thể lọc UDP theo endpoint:

| Display filter | Mục đích |
|---|---|
| `udp` | Hiển thị UDP datagram |
| `udp.port == 5000` | Lọc datagram có một đầu dùng cổng 5000 |
| `ip.addr == 192.0.2.25 && udp` | Lọc UDP có một đầu là IPv4 address đã nêu |
| `udp.length > 1200` | Tìm datagram có UDP Length lớn hơn 1200 byte |
| `ip.flags.mf == 1 || ip.frag_offset > 0` | Tìm IPv4 fragment liên quan đến datagram |
| `ipv6` | Lọc IPv6 rồi kiểm tra extension header trong Packet Details |

UDP không có sequence number chuẩn để Wireshark tự động đánh dấu gap, duplicate hay reordering ở tầng vận chuyển như TCP. Nếu ứng dụng có sequence ID trong payload và Wireshark không có dissector riêng, cần xem payload hoặc xuất dữ liệu để đối chiếu sequence ID. Không nên dựa vào số thứ tự frame trong capture như sequence number của ứng dụng.

Trên Linux, bắt một luồng UDP:

```bash
sudo tcpdump -nn -i any -s 0 -w udp-flow.pcap 'udp and host 192.0.2.25 and port 5000'
```

Để xác định packet bị mất trên đường, bắt đồng thời ở sender và receiver với đồng hồ được đồng bộ đủ tốt, sau đó đối chiếu tuple, payload/message ID và timestamp. Nếu sender capture có datagram nhưng receiver capture không có, loss nằm giữa hai điểm quan sát hoặc packet không đến interface receiver. Nếu receiver capture có datagram nhưng ứng dụng không ghi nhận, kiểm tra IP reassembly, UDP socket queue, buffer truncation, cổng bind và tốc độ đọc.

### Tránh nhầm duplicate thật với artifact capture

Một packet có thể xuất hiện hai lần trong file capture do:

- Capture cùng lúc trên nhiều interface hoặc dùng SPAN mirror trùng đường.
- Packet được quan sát ở nhiều điểm rồi ghép capture mà không loại bản trùng.
- TSO/GSO/GRO hoặc cách capture ở host làm biểu diễn packet khác với frame thực tế trên dây.
- Công cụ capture ghi lại cùng một packet ở nhiều hook của hệ điều hành.

Để xác nhận duplicate ở tầng ứng dụng, kiểm tra Message ID tại receiver hoặc log socket read. So sánh source/destination IP, port, payload, IP ID (đối với IPv4) và thời gian; không dựa riêng vào nội dung payload giống nhau.

## 14. Thiết kế giao thức UDP có khả năng phục hồi

Nếu yêu cầu nghiệp vụ cần delivery hoặc ordering, một giao thức ứng dụng trên UDP nên định nghĩa rõ các thành phần:

1. **Message ID:** nhận diện một yêu cầu hoặc thông điệp logic duy nhất.
2. **Sequence Number:** theo dõi thứ tự trong một luồng; có quy tắc wrap-around và session/epoch.
3. **ACK semantics:** nói rõ ACK xác nhận đã nhận packet, đã xác thực payload hay đã commit nghiệp vụ.
4. **Timeout và retry:** có backoff, jitter, số lần thử tối đa và deadline.
5. **Deduplication/idempotency:** ngăn một yêu cầu được thực hiện nhiều lần do retry.
6. **Reorder buffer:** giới hạn bộ nhớ và thời gian chờ; định nghĩa cách xử lý gap.
7. **Congestion control/rate limit:** điều chỉnh tốc độ khi mạng có dấu hiệu quá tải; không retry vô hạn.
8. **Security:** xác thực nguồn, bảo vệ chống giả mạo/replay và giới hạn tài nguyên dành cho ID/buffer.

Không phải ứng dụng nào cũng cần tất cả thành phần. Một luồng telemetry chỉ cần sequence ID và chính sách “chỉ nhận trạng thái mới nhất”; một giao dịch cần ACK rõ nghĩa, Request ID và idempotency; một luồng media cần reorder buffer có deadline và khả năng bỏ frame trễ.

## 15. Những hiểu lầm cần tránh

**“UDP luôn giao datagram đúng một lần.”** Không đúng. UDP không bảo đảm delivery hoặc uniqueness; datagram có thể mất hoặc ứng dụng có thể nhận bản trùng do retry hay nhân bản.

**“UDP luôn giữ thứ tự gửi.”** Không đúng. Datagram đến qua các đường hoặc hàng đợi khác nhau có thể bị đảo thứ tự.

**“Checksum phát hiện được mất, trùng và reordering.”** Không đúng. Checksum phát hiện một số lỗi bit trong datagram; nó không xác định datagram bị mất, nhận hai lần hay đến sai thứ tự.

**“Gọi sendto() thành công nghĩa là receiver đã nhận.”** Không đúng. Thành công thường chỉ có nghĩa dữ liệu đã được hệ điều hành cục bộ chấp nhận để gửi.

**“Payload giống nhau là duplicate.”** Không nhất thiết. Hai thông điệp logic khác nhau có thể có cùng nội dung. Cần Message ID hoặc khóa nghiệp vụ.

**“Retry giải quyết được mọi mất gói.”** Không đúng. Retry có thể tạo duplicate, làm tăng tải mạng và lặp thao tác nghiệp vụ. Cần Request ID, idempotency, backoff, jitter và giới hạn retry.

**“Reorder buffer càng lớn càng tốt.”** Không đúng. Buffer lớn làm tăng latency và tiêu thụ bộ nhớ. Kích thước phải phù hợp với mức reordering và deadline của ứng dụng.

## 16. Quy trình xử lý sự cố

Khi receiver báo thiếu, trùng hoặc sai thứ tự datagram, hãy đi theo trình tự:

1. Ghi lại Message ID, Sequence Number, session/epoch và thời điểm gửi/nhận ở cả hai đầu.
2. So sánh log sender với capture egress để xác nhận ứng dụng đã gửi datagram.
3. So sánh capture sender và receiver để xác định packet mất trên đường hay đến được interface.
4. Kiểm tra receiver socket queue, buffer, lỗi checksum, IP fragment reassembly và tốc độ đọc của ứng dụng.
5. Nếu sequence bị nhảy, xác định gap có được lấp trước deadline hay không; phân biệt loss với reordering.
6. Nếu cùng ID xuất hiện nhiều lần, xác định nguyên nhân retry, packet replication hay capture artifact; kiểm tra deduplication.
7. Nếu có retry, kiểm tra timeout, backoff, jitter, số lần thử và tính idempotent của thao tác.
8. Kiểm tra tốc độ gửi, congestion control, interface drops và hàng đợi để tránh retry làm tăng quá tải.

Một kết luận tốt cần nêu rõ điểm quan sát và mức bằng chứng: “Sender đã phát Message ID 101; packet xuất hiện ở capture sender nhưng không có ở capture receiver” khác với “receiver đã nhận packet nhưng ứng dụng không đọc được”. Tách biệt hai trường hợp giúp tìm đúng lớp gây lỗi.

UDP cho ứng dụng quyền kiểm soát cách xử lý thông điệp, đổi lại ứng dụng phải tự quyết định điều gì xảy ra khi datagram mất, trùng hoặc đến sai thứ tự. Sequence ID giúp phát hiện, reorder buffer giúp sắp xếp trong giới hạn, deduplication/idempotency bảo vệ thao tác khỏi retry lặp, còn ACK và retry có kiểm soát giúp phục hồi khi cần. Chính sách phải phù hợp với deadline và giá trị dữ liệu: có trường hợp cần đợi và truyền lại, có trường hợp nên bỏ datagram cũ để giữ trải nghiệm thời gian thực.
