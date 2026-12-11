# Quản lý số thứ tự, trùng gói và dữ liệu hết hạn

UDP chuyển từng datagram độc lập. Datagram có thể mất, đến sai thứ tự hoặc bị nhận nhiều lần; UDP không có sequence number vận chuyển, bộ đệm sắp xếp hay cơ chế loại bản sao cho ứng dụng. Nếu thứ tự và tính mới của dữ liệu quan trọng, giao thức ứng dụng phải tự quản lý chúng.

Ba cơ chế thường phối hợp với nhau:

- **Sequence number** cho biết message thuộc vị trí nào trong một luồng dữ liệu.
- **Duplicate suppression** nhận diện message đã xử lý để tránh xử lý lại.
- **Expiry/deadline** xác định message còn giá trị đến thời điểm nào; dữ liệu cũ có thể bị bỏ dù chưa từng được nhận.

Không phải ứng dụng nào cũng cần cả ba. Với dữ liệu trạng thái mới nhất, sequence number và chính sách bỏ bản cũ có thể đủ. Với lệnh điều khiển cần xác nhận, cần thêm message ID, deduplication và ACK kết quả. Với âm thanh/video realtime, deadline thường quan trọng hơn việc cố khôi phục mọi packet.

## 1. Vì sao UDP cần sequence number ở tầng ứng dụng?

UDP header chỉ có cổng nguồn, cổng đích, độ dài và checksum. Nó không có trường sequence number để đánh thứ tự các datagram của ứng dụng. IP cũng không cung cấp thứ tự giao nhận cho các datagram độc lập.

Giả sử sender phát ba cập nhật trạng thái:

```text
Sender gửi:       seq=100  vị trí A
                  seq=101  vị trí B
                  seq=102  vị trí C

Receiver nhận:    seq=102, seq=100, seq=101
```

Nếu xử lý ngay theo thứ tự đến, receiver có thể áp dụng trạng thái C rồi ghi đè bằng A và B đã cũ. Sequence number cho phép receiver nhận ra `102` mới hơn và bỏ các bản cập nhật cũ hơn.

Sequence number cũng giúp phát hiện khoảng trống. Nếu receiver đã nhận `100` rồi `102`, nó biết `101` chưa xuất hiện trong luồng quan sát. Tuy nhiên, khoảng trống chưa chắc là mất vĩnh viễn: datagram `101` có thể đang bị trễ và sẽ đến sau.

## 2. Thiết kế header ứng dụng cho datagram

Một header đơn giản có thể mang các trường sau:

| Trường | Mục đích |
| --- | --- |
| `session_id` hoặc `epoch` | Phân biệt một phiên gửi với phiên trước, nhất là sau khi tiến trình khởi động lại |
| `sequence_number` | Đánh số message trong một luồng logic |
| `message_id` | Định danh duy nhất request để deduplication; có thể trùng vai trò với sequence nếu quy tắc phù hợp |
| `sent_at` hoặc `ttl` | Thông tin tuổi dữ liệu nếu giao thức cần đánh giá độ mới |
| `message_type` | Phân biệt update, command, ACK hoặc loại message khác |
| `payload_length` | Kiểm tra kích thước và framing bên trong datagram |

Ví dụ một message dạng khái niệm:

```text
version=1
session_id=0x8A31...
sequence_number=102
message_type=POSITION_UPDATE
ttl_ms=250
payload={x: 12.5, y: 7.0}
```

Hai đầu phải thống nhất kích thước và byte order của các trường nhị phân. Với UDP, mỗi datagram đã có ranh giới riêng; header ứng dụng bổ sung metadata để quản lý luồng message và trạng thái của ứng dụng.

Sequence number nên được quản lý riêng cho từng luồng logic và từng hướng gửi. Nếu nhiều sender cùng gửi đến một receiver, cần kết hợp sequence với sender identity/session ID; không so sánh sequence của hai sender khác nhau như thể chúng thuộc một chuỗi.

## 3. Chọn độ rộng sequence number và xử lý wraparound

Sequence number có thể là số nguyên 32-bit hoặc 64-bit. Số 32-bit tiết kiệm bốn byte nhưng sẽ quay vòng sau `2^32` giá trị. Số 64-bit làm wraparound ít có khả năng xảy ra trong vòng đời thực tế của nhiều ứng dụng, đổi lại header lớn hơn.

Với số 32-bit, sau `0xFFFFFFFF` giá trị tiếp theo quay về `0`. Vì vậy, không thể luôn dùng phép so sánh số nguyên thông thường để quyết định sequence nào mới hơn.

Một quy tắc serial-number arithmetic thường dùng là xem `a` mới hơn `b` nếu khoảng cách modulo `2^32` nằm trong nửa không gian số:

\[
0 < (a-b)\bmod 2^{32} < 2^{31}
\]

Quy tắc này chỉ phân biệt được thứ tự khi cửa sổ sequence đang hoạt động nhỏ hơn một nửa không gian số. Nếu hai giá trị cách nhau đúng nửa không gian, quan hệ thứ tự là không xác định theo quy tắc này.

Ví dụ:

```text
... 0xFFFFFFFE, 0xFFFFFFFF, 0x00000000, 0x00000001 ...
```

Sau `0xFFFFFFFF`, `0x00000000` là sequence tiếp theo, không phải dữ liệu cũ. Với giao thức mới, 64-bit sequence number thường đơn giản hơn nếu chi phí header chấp nhận được. Dù chọn độ rộng nào, cần có session/epoch để phân biệt số sequence bị lặp lại sau khi sender restart.

## 4. Phân biệt packet trùng với message trùng

Một datagram có thể xuất hiện nhiều lần vì sender retry sau khi không nhận ACK, mạng nhân bản packet hoặc ứng dụng gửi lại request. Receiver cần xác định hai datagram có đại diện cùng một message hay không.

| Trường hợp | Dấu hiệu | Xử lý thường dùng |
| --- | --- | --- |
| Datagram giống hệt được gửi lại | Cùng session và sequence/message ID | Bỏ bản sao hoặc trả lại ACK/kết quả đã lưu |
| Cùng sequence nhưng payload khác | Sender bug, ID bị tái sử dụng hoặc giả mạo | Không xử lý như bản sao hợp lệ; ghi nhận lỗi giao thức và kiểm tra xác thực |
| Sequence cũ đến trễ | Sequence nhỏ hơn vị trí mới nhất trong cửa sổ | Bỏ nếu dữ liệu đã hết hạn hoặc nằm ngoài cửa sổ chấp nhận |
| Hai sender dùng cùng sequence | Sequence trùng nhưng session/sender khác | Xem là hai luồng độc lập |

Chỉ so sánh payload là chưa đủ: hai message hợp lệ khác nhau có thể có nội dung giống hệt. Dùng ID ổn định theo giao thức để nhận diện request. Ngược lại, không nên tin sequence number như bằng chứng xác thực nguồn; nếu dữ liệu đến từ mạng không tin cậy, cần xác thực message bằng DTLS, MAC hoặc cơ chế phù hợp.

## 5. Duplicate suppression bằng sliding window

Receiver thường chỉ lưu lịch sử gần đây thay vì giữ mọi ID đã thấy từ khi ứng dụng chạy. **Sliding window** giữ sequence cao nhất đã quan sát cùng một bitmap cho một số vị trí đứng sau nó.

Ví dụ cửa sổ 8 sequence:

```text
Highest sequence = 105

Sequence:  98  99 100 101 102 103 104 105
Seen:       .   .   1   1   0   1   1   1

102 chưa thấy; 100, 101, 103, 104, 105 đã thấy.
```

Khi nhận một sequence mới hơn `105`, cửa sổ trượt về phía trước. Các bit đã ra ngoài cửa sổ bị bỏ. Khi nhận sequence nằm trong cửa sổ, receiver kiểm tra bit tương ứng: nếu đã bật thì đây là duplicate; nếu chưa bật thì đánh dấu đã nhận. Sequence quá cũ ngoài cửa sổ thường bị loại.

Ví dụ Python cho sequence 32-bit:

```python
MASK = 0xFFFFFFFF
HALF_RANGE = 0x80000000

def is_newer(a: int, b: int) -> bool:
    """True nếu a mới hơn b theo serial arithmetic 32-bit."""
    distance = (a - b) & MASK
    return 0 < distance < HALF_RANGE

class SequenceWindow:
    def __init__(self, width=64):
        if width <= 0 or width >= HALF_RANGE:
            raise ValueError("invalid window width")
        self.width = width
        self.highest = None
        self.bitmap = 0

    def accept(self, seq: int) -> bool:
        seq &= MASK
        if self.highest is None:
            self.highest = seq
            self.bitmap = 1
            return True

        if is_newer(seq, self.highest):
            shift = (seq - self.highest) & MASK
            if shift >= self.width:
                self.bitmap = 1
            else:
                self.bitmap = ((self.bitmap << shift) | 1) & ((1 << self.width) - 1)
            self.highest = seq
            return True

        distance_back = (self.highest - seq) & MASK
        if distance_back >= self.width:
            return False  # Quá cũ, nằm ngoài cửa sổ

        bit = 1 << distance_back
        if self.bitmap & bit:
            return False  # Đã nhận sequence này

        self.bitmap |= bit
        return True
```

`accept()` trả `True` khi sequence nằm trong cửa sổ và chưa được ghi nhận; trả `False` cho duplicate hoặc dữ liệu quá cũ. Đây là ví dụ lọc trùng, không phải bộ sắp xếp message. Nó cũng chưa xác thực payload hoặc session ID; trong ứng dụng thực tế, mỗi sender/session cần một cửa sổ riêng và cần xử lý trường hợp cùng sequence nhưng payload khác. Với lệnh có side effect, không nên đánh dấu request là đã hoàn tất trước khi thao tác và kết quả dedup được ghi nhận nhất quán; nếu xử lý thất bại giữa chừng, retry cần được phép tiếp tục hoặc tra cứu trạng thái `pending`.

## 6. Reordering và reorder buffer

Sequence number cho biết thứ tự mong đợi, nhưng ứng dụng phải chọn cách xử lý khi datagram đến sai thứ tự.

Có hai chiến lược cơ bản:

- **Process immediately:** xử lý ngay khi đến; phù hợp với message độc lập hoặc dữ liệu mới nhất thay thế dữ liệu cũ.
- **Reorder buffer:** giữ datagram đến sớm trong bộ đệm cho đến khi có sequence còn thiếu, rồi giao lên ứng dụng theo thứ tự.

Ví dụ receiver đang mong đợi `201` nhưng nhận `202`:

```text
Expected = 201
Nhận 202 -> lưu tạm trong reorder buffer
Nhận 201 -> giao 201, sau đó giao 202
```

Nếu `201` không bao giờ đến, receiver không thể chờ vô hạn. Cần đặt reorder timeout hoặc deadline. Khi hết thời gian, ứng dụng có thể bỏ khoảng trống và tiếp tục từ sequence mới hơn, đánh dấu dữ liệu bị thiếu hoặc yêu cầu retransmission nếu message vẫn còn giá trị.

Reorder buffer phải có giới hạn dung lượng và giới hạn khoảng sequence được giữ. Nếu không, một sender có thể làm bộ nhớ tăng vô hạn bằng cách gửi sequence xa trong tương lai hoặc tạo nhiều khoảng trống.

## 7. Dữ liệu hết hạn: TTL và deadline

Sequence number trả lời “message mới hơn message nào?”, còn expiry trả lời “message còn đáng xử lý không?”. Hai điều này không giống nhau.

Một message có sequence mới hơn vẫn có thể đã quá hạn do bị trì hoãn trên mạng hoặc nằm lâu trong hàng đợi. Ngược lại, message có sequence thấp hơn có thể vẫn cần thiết nếu nó là một phần còn thiếu của một file transfer có thứ tự.

Các cách biểu diễn tuổi dữ liệu:

| Cách | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| TTL tương đối | Message còn hiệu lực trong một khoảng thời gian sau mốc được định nghĩa | Hai đầu phải thống nhất TTL bắt đầu tính từ lúc nào |
| Absolute deadline | Thời điểm cuối cùng message còn giá trị | Cần đồng bộ đồng hồ đủ tốt nếu timestamp do sender tạo |
| Receiver-local expiry | Receiver đặt deadline dựa trên thời điểm nhận cục bộ | Dễ triển khai nhưng không tính được thời gian message đã trôi trên đường đến |
| Sequence/version | Xác định message cũ hay mới theo thứ tự logic | Không thay thế thời gian hết hạn |

Ví dụ, cập nhật vị trí người chơi có thể có deadline 150 ms. Nếu datagram đến sau deadline, ứng dụng bỏ nó dù sequence number lớn hơn trạng thái hiện tại. Áp dụng một vị trí cũ quá muộn có thể làm nhân vật giật lùi.

## 8. Dùng monotonic clock và xử lý timestamp

Để đo timeout ở cùng một máy, hãy dùng monotonic clock như `time.monotonic()` trong Python. Monotonic clock không bị nhảy lùi hoặc tiến đột ngột khi đồng hồ hệ thống được đồng bộ lại.

```python
import time

received_at = time.monotonic()
deadline = received_at + 0.150  # message còn hiệu lực 150 ms sau khi nhận

def is_expired(deadline):
    return time.monotonic() >= deadline
```

Đoạn này đặt expiry tương đối từ thời điểm receiver nhận message. Nó không biết datagram đã mất bao lâu trên đường truyền. Nếu cần kiểm tra tuổi từ lúc sender phát, giao thức có thể mang timestamp hoặc age metadata; nhưng so sánh timestamp tuyệt đối giữa hai máy đòi hỏi đồng hồ được đồng bộ và có sai số được tính đến.

Không gửi giá trị `time.monotonic()` của máy A rồi so trực tiếp với `time.monotonic()` của máy B: mỗi máy có mốc monotonic riêng. Có thể dùng timestamp UTC đã đồng bộ với giới hạn sai số, hoặc gửi tuổi tương đối và quy định rõ cách cập nhật tuổi qua các hop.

## 9. Chính sách latest-wins cho dữ liệu trạng thái

Với telemetry hoặc trạng thái realtime, dữ liệu mới thường thay thế dữ liệu cũ. Trong trường hợp này, receiver có thể giữ sequence/version mới nhất và bỏ message cũ đến trễ.

```python
class LatestValue:
    def __init__(self):
        self.sequence = None
        self.value = None

    def update(self, seq, value):
        if self.sequence is None or is_newer(seq, self.sequence):
            self.sequence = seq & MASK
            self.value = value
            return True
        return False
```

Chính sách này không đợi lấp đầy khoảng sequence bị thiếu. Nếu receiver nhận `10`, rồi `12`, nó áp dụng `12`; khi `11` đến muộn, nó bị bỏ. Cách này phù hợp với vị trí, tốc độ hoặc nhiệt độ hiện tại khi message mới nhất có giá trị hơn lịch sử đầy đủ.

Không dùng latest-wins cho lệnh hoặc sự kiện mà mỗi message đều quan trọng. Ví dụ, `SET_MODE=ECO` có thể thay thế một lệnh cũ, nhưng `DEBIT 100` và `DEBIT 200` là hai thao tác riêng; bỏ một thao tác chỉ vì sequence mới hơn sẽ làm sai nghiệp vụ.

## 10. Kết hợp deduplication, ordering và expiry

Một pipeline receiver có thể xử lý datagram theo thứ tự:

1. Xác thực nguồn/session và kiểm tra cấu trúc header, kích thước, checksum/MAC và message type.
2. Tra cứu deduplication cache. Nếu request ID đã hoàn tất, gửi lại ACK/kết quả đã lưu và dừng, kể cả khi bản retry đến sau thời điểm xử lý ban đầu.
3. Với message mới, kiểm tra expiry/deadline; bỏ dữ liệu đã hết hạn.
4. Kiểm tra session/epoch và sequence window để loại duplicate hoặc sequence quá cũ.
5. Nếu cần ordering, đưa message vào reorder buffer; nếu dùng latest-wins, so sánh version rồi cập nhật trạng thái.
6. Thực hiện side effect và ghi nhận trạng thái/kết quả dedup theo cách nhất quán.
7. Gửi ACK phù hợp với semantics đã định nghĩa, chẳng hạn ACK nhận, ACK xử lý hoặc kết quả commit.

Thứ tự các bước có thể thay đổi theo giao thức. Ví dụ, nếu retry của một request đã xử lý cần nhận lại ACK cũ, receiver phải tra cứu kết quả dedup trước khi loại message như quá cũ. Hãy xác định rõ điều đó trong protocol specification.

## 11. Ví dụ xử lý datagram có sequence và TTL

Ví dụ sau minh họa bộ nhận cập nhật trạng thái mới nhất. Mỗi datagram có sequence 32-bit và TTL tương đối được tính từ lúc nhận. Mã này giả định session đã được xác thực và chỉ xử lý một luồng gửi; production cần quản lý riêng nhiều session, giới hạn rate và validate payload.

```python
import time

MASK = 0xFFFFFFFF
HALF_RANGE = 0x80000000

def is_newer(a, b):
    distance = (a - b) & MASK
    return 0 < distance < HALF_RANGE

class StateReceiver:
    def __init__(self):
        self.latest_seq = None
        self.latest_state = None
        self.latest_expiry = None

    def receive(self, seq, state, ttl_ms):
        received_at = time.monotonic()
        if ttl_ms <= 0:
            return "expired"
        expires_at = received_at + ttl_ms / 1000.0

        seq &= MASK
        if self.latest_seq is not None and not is_newer(seq, self.latest_seq):
            return "duplicate_or_stale"

        self.latest_seq = seq
        self.latest_state = state
        self.latest_expiry = expires_at
        return "applied"

    def current_state(self):
        if self.latest_expiry is None or time.monotonic() >= self.latest_expiry:
            return None
        return self.latest_state
```

TTL trong ví dụ bắt đầu từ lúc receiver nhận datagram; `current_state()` ngừng trả trạng thái khi khoảng thời gian local này hết hạn. Cách này chỉ quản lý thời gian giữ dữ liệu sau khi nhận, không biết datagram đã mất bao lâu trên đường truyền. Nếu yêu cầu là không áp dụng dữ liệu quá một khoảng thời gian tính từ lúc sender phát, cần thêm age/timestamp được định nghĩa trong giao thức và xử lý clock skew.

## 12. Session restart, replay và an toàn

Nếu sender khởi động lại sequence number từ `0` nhưng receiver vẫn giữ trạng thái phiên cũ, receiver có thể nhầm message mới thành message quá cũ. Để tránh điều này, thêm `session_id` hoặc `epoch` mới khi sender bắt đầu phiên. Receiver quản lý sequence window riêng cho từng session và có quy tắc hết hạn session cũ.

Sequence number cũng không phải cơ chế chống replay hoàn chỉnh. Kẻ tấn công có thể giả mạo datagram với sequence mới nếu message không được xác thực. Với dữ liệu nhạy cảm hoặc lệnh điều khiển, cần xác thực nguồn và integrity bằng DTLS, MAC hoặc cơ chế bảo vệ phù hợp. Deduplication chỉ có tác dụng trong phạm vi trạng thái mà receiver còn lưu; sau restart, trạng thái chống lặp có thể mất nếu không lưu bền vững.

## 13. Quan sát sequence, duplicate và expiry

Packet capture có thể giúp nhìn thấy datagram lặp, thứ tự đến và khoảng cách thời gian, nhưng ý nghĩa của sequence/TTL phụ thuộc header ứng dụng.

Trong Wireshark, lọc UDP theo cổng:

```text
udp.port == 9001
```

Nếu payload có sequence number ở định dạng đã biết, dùng dissector hoặc Decode As phù hợp để xem field. Nếu payload được mã hóa, dùng telemetry/log ứng dụng để ghi:

- Sender/session ID và sequence number.
- Thời điểm gửi, thời điểm nhận và tuổi message.
- Kết quả: applied, duplicate, stale, expired hoặc rejected.
- Số message bị reorder, số gap và kích thước reorder buffer.
- Tỷ lệ duplicate, loss ước lượng và deadline miss.

Trên Linux, có thể bắt datagram và xem socket:

```bash
sudo tcpdump -nn -i any 'udp port 9001' -w udp-sequence.pcap
ss -unap
```

Một capture tại receiver chỉ cho thấy những datagram đến điểm bắt gói. Để phân biệt packet mất với packet chưa đến, cần đối chiếu log sender, receiver và capture ở các điểm phù hợp.

## 14. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Không có sequence number | Không phát hiện reorder hoặc gap | Thêm sequence theo từng luồng logic |
| Dùng sequence toàn cục cho nhiều sender | Các luồng ghi đè hoặc bị coi là duplicate | Kết hợp sender/session ID và cửa sổ riêng |
| So sánh 32-bit bằng phép `>` thông thường | Xử lý sai khi wraparound | Dùng serial arithmetic và giới hạn cửa sổ dưới nửa range |
| Không có epoch sau restart | Message phiên mới bị coi là cũ hoặc replay | Tạo session ID/epoch mới |
| Lưu mọi message ID vô hạn | Bộ nhớ tăng không giới hạn | Dùng sliding window hoặc retention có giới hạn |
| Reorder buffer không có timeout | Một gap có thể chặn dữ liệu mãi mãi | Đặt deadline, giới hạn buffer và chính sách skip/retry |
| Không có expiry | Dữ liệu cũ ghi đè trạng thái mới | TTL/deadline và latest-wins khi phù hợp |
| Dùng đồng hồ monotonic của máy gửi để so với máy nhận | Deadline sai do mốc clock khác nhau | Dùng timestamp đồng bộ hoặc age metadata có quy tắc rõ |
| ACK nhưng không deduplicate | Retry có thể thực hiện side effect nhiều lần | Request ID, deduplication và idempotency |

## 15. Những điểm cần nhớ

- UDP không có sequence number vận chuyển; ứng dụng thêm sequence để nhận diện thứ tự và khoảng trống.
- Sequence nên gắn với sender/session và luồng logic; thêm epoch để phân biệt sau restart.
- Duplicate suppression dùng message ID hoặc sliding window có giới hạn; không lưu lịch sử vô hạn.
- Sequence 32-bit cần serial arithmetic để xử lý wraparound; cửa sổ hoạt động phải nhỏ hơn nửa không gian số.
- Reorder buffer khôi phục thứ tự nhưng phải có timeout và giới hạn bộ nhớ.
- Expiry/deadline quyết định dữ liệu còn giá trị; message mới hơn vẫn có thể quá hạn.
- Dùng monotonic clock cho timeout cục bộ; không so trực tiếp monotonic timestamp giữa hai máy.
- Latest-wins phù hợp với trạng thái có thể thay thế; không phù hợp với mọi command/event.
- ACK, deduplication và idempotency cần phối hợp để retry không lặp side effect.
- Khi chẩn đoán, kết hợp packet capture với log session, sequence, tuổi message và kết quả xử lý.
