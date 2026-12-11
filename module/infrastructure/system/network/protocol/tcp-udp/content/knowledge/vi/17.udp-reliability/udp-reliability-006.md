# Chia thông điệp và ghép lại có giới hạn tài nguyên

UDP giữ ranh giới datagram nhưng không bảo đảm datagram đến đủ, đúng thứ tự hoặc chỉ đến một lần. Khi một thông điệp ứng dụng lớn hơn kích thước datagram phù hợp với đường truyền, ứng dụng có thể chia thông điệp thành nhiều datagram nhỏ. Receiver sau đó phải ghép các mảnh thành thông điệp hoàn chỉnh.

Việc chia và ghép ở tầng ứng dụng cần một giao thức rõ ràng: message ID, số thứ tự mảnh, tổng số mảnh hoặc offset, độ dài toàn thông điệp và cách xử lý mảnh trùng/lệch thứ tự. Quan trọng hơn, receiver phải giới hạn số thông điệp đang ghép, số byte giữ trong bộ nhớ, số mảnh mỗi thông điệp và thời gian lưu trạng thái. Nếu không, một sender lỗi hoặc độc hại có thể khiến receiver giữ vô hạn các thông điệp chưa hoàn chỉnh và cạn bộ nhớ.

Sau bài học, bạn có thể:

- Phân biệt IP fragmentation với chia thông điệp ở tầng ứng dụng.
- Thiết kế header cho các fragment bằng message ID, fragment index/offset và total length.
- Chọn kích thước datagram dựa trên MTU và tránh phụ thuộc vào IP fragmentation.
- Ghép mảnh đến sai thứ tự, bỏ mảnh trùng và xử lý metadata mâu thuẫn.
- Giới hạn bộ nhớ, số assembly đồng thời, số mảnh và thời gian chờ.
- Đánh giá xác suất mất toàn bộ thông điệp khi cần tất cả fragment.
- Bổ sung ACK/retransmission, xác thực và chống replay khi ứng dụng cần độ tin cậy.
- Kiểm tra quá trình phân mảnh/ghép bằng Wireshark, tcpdump và metric ứng dụng.

## 1. Vì sao cần chia thông điệp UDP?

UDP gửi một datagram trong một lần truyền logic. Nếu thông điệp ứng dụng lớn hơn payload UDP phù hợp với MTU của đường đi, IP có thể phải phân mảnh packet hoặc packet có thể bị loại bỏ khi vượt giới hạn đường truyền.

IP fragmentation chia một IP packet thành các fragment để tái lắp ở đích. Ứng dụng không điều khiển trực tiếp ranh giới fragment này và mất một fragment có thể khiến toàn bộ IP datagram không thể tái lắp. Với IPv6, router không phân mảnh packet thay cho sender; nguồn gửi phải xử lý kích thước packet phù hợp, thường dựa trên Path MTU Discovery.

Chia thông điệp ở tầng ứng dụng là cách khác: ứng dụng tự tạo nhiều UDP datagram, mỗi datagram mang một phần thông điệp và metadata để receiver ghép lại. Cách này cho phép receiver biết mảnh nào thuộc thông điệp nào, đo mảnh bị thiếu, giới hạn tài nguyên và retransmit có chọn lọc nếu giao thức hỗ trợ.

| Đặc điểm | IP fragmentation | Chia thông điệp ở tầng ứng dụng |
|---|---|---|
| Ai chia? | IP layer ở nguồn hoặc IPv4 router theo quy tắc giao thức | Ứng dụng hoặc giao thức phía trên UDP |
| Metadata mảnh | IP fragment offset/identification/flags | Message ID, index/offset, total length và metadata do ứng dụng định nghĩa |
| Ứng dụng thấy gì? | Thường chỉ thấy datagram sau khi IP tái lắp thành công | Thấy từng datagram fragment và tự ghép thông điệp |
| Xử lý mảnh thiếu | IP không giao datagram chưa tái lắp hoàn chỉnh lên UDP | Ứng dụng có thể timeout, yêu cầu gửi lại hoặc bỏ assembly |
| Giới hạn tài nguyên | Do IP stack quản lý | Ứng dụng phải tự giới hạn trạng thái và bộ nhớ |

Chia ở tầng ứng dụng không tự làm dữ liệu tin cậy. UDP vẫn có thể mất, lặp hoặc đảo thứ tự từng fragment; logic phục hồi phải được thiết kế riêng.

## 2. Chọn kích thước fragment theo MTU

MTU (Maximum Transmission Unit) là kích thước tối đa của packet lớp liên kết có thể mang trên một liên kết. Với Ethernet thông thường, MTU IP thường là 1500 byte, nhưng tunnel, VPN, PPPoE, overlay và các đường đi khác có thể làm MTU nhỏ hơn.

Kích thước payload ứng dụng trong một UDP datagram cần tính cả các header:

\[
UDP\ payload \leq Path\ MTU - IP\ header - UDP\ header - App\ fragment\ header
\]

Với IPv4 không có IP options, header IP thường dài 20 byte; UDP header dài 8 byte. Nếu Path MTU là 1500 byte và header ứng dụng cho fragment dài 12 byte, payload fragment tối đa theo phép trừ cơ bản là 1460 byte. Đây chỉ là giới hạn cho đường đi có MTU đó; tunnel hoặc extension header có thể làm giảm ngân sách.

Khi không biết Path MTU chính xác, nhiều giao thức UDP hướng Internet chọn payload datagram thận trọng, thường quanh 1200 byte hoặc thấp hơn tùy overhead và mục tiêu tương thích. Con số này là lựa chọn thực dụng cho một số môi trường, không phải MTU phổ quát. Cần đo hoặc dùng PMTU discovery đúng cách khi yêu cầu hiệu năng cao.

Không nên nhắm tới kích thước UDP tối đa lý thuyết rồi giả định mọi đường truyền đều chở được datagram đó. Datagram lớn có thể bị phân mảnh hoặc bị drop bởi mạng chặn fragment. Nhiều fragment IP cũng làm tăng xác suất toàn bộ datagram bị mất nếu chỉ một fragment không đến.

## 3. Thiết kế header cho fragment ở tầng ứng dụng

Một giao thức ghép mảnh tối thiểu cần xác định các trường sau:

| Trường | Mục đích |
|---|---|
| Message ID | Phân biệt các thông điệp lớn đang được truyền đồng thời |
| Fragment index hoặc offset | Xác định vị trí của fragment trong thông điệp |
| Fragment count hoặc total length | Xác định khi nào đã nhận đủ và độ dài kết quả mong đợi |
| Payload length | Kiểm tra kích thước thực của fragment |
| Version/flags | Cho phép mở rộng định dạng và biểu diễn thuộc tính cần thiết |
| Integrity/authentication tag | Phát hiện sửa đổi có chủ đích nếu dùng cơ chế mật mã phù hợp |

Ví dụ một header đơn giản có 12 byte:

```text
  0               31 32       47 48       63 64              95
 +------------------+-----------+-----------+------------------+
 | Message ID (32b) | Index(16) | Count(16) | Total Length(32) |
 +------------------+-----------+-----------+------------------+
 | Fragment payload ...                                      |
 +-----------------------------------------------------------+
```

Trong ví dụ này, fragment index bắt đầu từ 0. Nếu tất cả fragment trừ fragment cuối có kích thước payload cố định `chunk_size`, vị trí của fragment có thể tính bằng `index * chunk_size`. Nếu fragment có kích thước thay đổi, nên dùng offset và length rõ ràng để xác định byte range.

Các trường phải được mã hóa theo byte order được giao thức quy định, thường là network byte order (big-endian). Receiver phải kiểm tra độ dài datagram trước khi đọc header và không tin các trường do sender tự khai báo.

## 4. Quy tắc ghép mảnh phải xác định rõ

Receiver cần một trạng thái assembly cho mỗi cặp phù hợp, thường là `(peer identity, message ID)` hoặc một định danh phiên đã xác thực kết hợp message ID. Không nên chỉ dùng message ID toàn cục nếu nhiều sender có thể chọn cùng giá trị.

Một quy trình ghép cơ bản:

1. Kiểm tra datagram đủ dài để chứa header.
2. Kiểm tra version, message ID, index, count, total length và payload length.
3. Tính số fragment mong đợi và kích thước hợp lệ của fragment hiện tại.
4. Tìm hoặc tạo assembly trong giới hạn số lượng cho phép.
5. Lưu fragment vào vị trí tương ứng; không giả định fragment đến theo thứ tự.
6. Nếu fragment đã có, bỏ bản sao giống hệt; nếu metadata hoặc nội dung cùng vị trí mâu thuẫn, loại assembly hoặc đánh dấu lỗi theo chính sách.
7. Khi đủ tất cả fragment, ghép theo index/offset và xác minh tổng độ dài.
8. Xóa trạng thái assembly và giải phóng bộ nhớ trước hoặc ngay sau khi chuyển thông điệp hoàn chỉnh cho bước xử lý tiếp theo.
9. Nếu quá thời hạn mà còn thiếu fragment, bỏ assembly và ghi metric.

Không giao từng phần thông điệp cho logic nghiệp vụ nếu giao thức yêu cầu message hoàn chỉnh. Nếu ứng dụng hỗ trợ streaming, cần thiết kế framing và semantics riêng thay vì coi một assembly chưa hoàn chỉnh là dữ liệu hợp lệ.

## 5. Ví dụ ghép fragment đến sai thứ tự

Giả sử thông điệp có 2.500 byte và kích thước fragment payload cố định là 1.000 byte. Sender tạo ba fragment:

| Fragment | Index | Byte range | Payload length |
|---|---:|---|---:|
| A | 0 | 0–999 | 1.000 byte |
| B | 1 | 1000–1999 | 1.000 byte |
| C | 2 | 2000–2499 | 500 byte |

Nếu receiver nhận C, A, rồi B, nó lưu từng mảnh theo index. Khi B đến, đủ ba fragment và receiver ghép theo thứ tự A + B + C. Thứ tự đến không ảnh hưởng thứ tự byte trong thông điệp hoàn chỉnh.

```mermaid
sequenceDiagram
    participant S as Sender
    participant R as Receiver
    S->>R: Message 42, fragment 2/3
    Note over R: Lưu index 2; còn thiếu 0 và 1
    S->>R: Message 42, fragment 0/3
    Note over R: Lưu index 0; còn thiếu 1
    S->>R: Message 42, fragment 1/3
    Note over R: Đủ 3 fragment; ghép theo index
    R->>R: Kiểm tra total length = 2500
    Note over R: Chuyển message hoàn chỉnh cho ứng dụng
```

Nếu fragment 1 không bao giờ đến, receiver không thể coi thông điệp là hoàn chỉnh. Nó phải chờ đến timeout, yêu cầu gửi lại theo giao thức hoặc bỏ assembly.

## 6. Fragment trùng, thiếu và mâu thuẫn

UDP không loại bỏ datagram trùng. Một fragment có thể được gửi lại bởi ứng dụng, hoặc mạng/ứng dụng có thể tạo bản sao. Receiver nên xác định chính sách cho từng trường hợp:

- **Duplicate giống hệt:** cùng message ID, index và nội dung; bỏ qua, không cộng thêm byte lần nữa.
- **Duplicate khác nội dung:** cùng vị trí nhưng payload khác; coi là lỗi giao thức hoặc sự kiện đáng ngờ và hủy assembly.
- **Fragment đến sai thứ tự:** lưu đúng vị trí và chờ các fragment còn thiếu.
- **Fragment thiếu:** chờ đến deadline; sau đó bỏ assembly hoặc phát tín hiệu cần retransmit.
- **Metadata mâu thuẫn:** cùng message ID nhưng count hoặc total length khác; không ghép hai phiên bản vào cùng một assembly.
- **Fragment ngoài phạm vi:** index lớn hơn hoặc bằng count, offset vượt total length hoặc payload vượt giới hạn; loại ngay.

Nếu giao thức dùng offset thay vì index, cần quy định cách xử lý vùng chồng lấn. Cách đơn giản và an toàn là từ chối assembly khi hai fragment chồng lấn không khớp hoặc metadata không nhất quán, thay vì để kết quả phụ thuộc thứ tự đến.

## 7. Giới hạn tài nguyên là bắt buộc

Một receiver không được cấp phát bộ nhớ theo `total_length` hoặc `fragment_count` do packet khai báo trước khi kiểm tra giới hạn. Nếu một datagram khai báo thông điệp dài hàng gigabyte hoặc hàng triệu fragment, cấp phát trực tiếp có thể làm tiến trình cạn RAM.

Các giới hạn nên có:

- **Maximum message size:** kích thước thông điệp hoàn chỉnh tối đa.
- **Maximum fragment count:** số fragment tối đa cho một thông điệp.
- **Maximum assembly count:** số thông điệp đang ghép đồng thời.
- **Per-peer quota:** giới hạn số assembly và byte đang giữ cho mỗi peer.
- **Global memory budget:** tổng byte fragment đang lưu cho tất cả peer.
- **Idle timeout:** thời gian assembly được phép không nhận fragment mới.
- **Maximum lifetime:** tuổi tối đa từ fragment đầu tiên, kể cả khi sender gửi nhỏ giọt để giữ assembly sống.
- **Rate limit:** giới hạn tốc độ tạo message ID mới và fragment đến từ một peer hoặc nhóm nguồn.
- **Bounded completed-message queue:** tránh chuyển áp lực từ reassembly sang hàng đợi ứng dụng không giới hạn.

Khi chạm giới hạn, receiver cần chính sách nhất quán: từ chối assembly mới, loại assembly hết hạn/ít hoạt động nhất, giảm tốc sender nếu có feedback hoặc drop theo ưu tiên. Ghi metric tổng hợp; tránh log từng packet lỗi vì log storm có thể làm máy quá tải thêm.

### 7.1. Vì sao cần cả idle timeout lẫn maximum lifetime?

Idle timeout giải phóng assembly khi không có fragment mới trong một khoảng thời gian. Nhưng sender có thể gửi một fragment nhỏ định kỳ trước khi idle timeout hết để giữ trạng thái mãi mãi. Maximum lifetime giới hạn tổng thời gian một assembly được tồn tại kể từ khi tạo.

Timeout phải phù hợp với RTT, tốc độ gửi, số fragment và yêu cầu ứng dụng. Quá ngắn làm loại nhầm thông điệp chậm; quá dài làm giữ bộ nhớ cho thông điệp không bao giờ hoàn tất.

## 8. Ví dụ Python: phân mảnh với header cố định

Đoạn code sau tạo fragment với Message ID, index, count và total length. Nó dùng kích thước payload cố định để tính vị trí fragment, giúp receiver xác minh kích thước mong đợi.

```python
import math
import struct

HEADER = struct.Struct("!IHHI")  # message_id, index, count, total_length
CHUNK_SIZE = 1000
MAX_FRAGMENTS = 256
MAX_MESSAGE_SIZE = MAX_FRAGMENTS * CHUNK_SIZE


def fragment_message(message_id: int, data: bytes):
    if len(data) > MAX_MESSAGE_SIZE:
        raise ValueError("message too large")

    count = max(1, math.ceil(len(data) / CHUNK_SIZE))
    if count > MAX_FRAGMENTS:
        raise ValueError("too many fragments")

    packets = []
    for index in range(count):
        start = index * CHUNK_SIZE
        part = data[start:start + CHUNK_SIZE]
        header = HEADER.pack(message_id, index, count, len(data))
        packets.append(header + part)

    return packets
```

`CHUNK_SIZE=1000` chỉ là ví dụ để payload datagram còn chỗ cho header UDP, IP và header ứng dụng trên nhiều đường MTU phổ biến. Hệ thống thực tế phải chọn kích thước theo Path MTU và overhead thật, không coi 1000 là giá trị phù hợp cho mọi mạng.

## 9. Ví dụ Python: reassembly có giới hạn

Ví dụ dưới đây minh họa các kiểm tra quan trọng: giới hạn kích thước/count, số assembly toàn cục và theo peer, tổng byte được giữ, duplicate, metadata mâu thuẫn và timeout. Đây là mẫu học tập; hệ thống production cần thêm xác thực fragment, metric, chính sách eviction và kiểm thử dưới tải.

```python
import math
import struct
import time

HEADER = struct.Struct("!IHHI")
CHUNK_SIZE = 1000


class BoundedReassembler:
    def __init__(self):
        self.max_message = 256 * CHUNK_SIZE
        self.max_fragments = 256
        self.max_assemblies = 1024
        self.max_assemblies_per_peer = 32
        self.max_bytes_global = 16 * 1024 * 1024
        self.max_bytes_per_peer = 512 * 1024
        self.idle_timeout = 3.0
        self.max_lifetime = 10.0
        self.items = {}
        self.bytes_global = 0
        self.bytes_by_peer = {}

    def _remove(self, key):
        state = self.items.pop(key, None)
        if state is None:
            return
        peer = key[0]
        self.bytes_global -= state["bytes"]
        self.bytes_by_peer[peer] = self.bytes_by_peer.get(peer, 0) - state["bytes"]
        if self.bytes_by_peer[peer] <= 0:
            self.bytes_by_peer.pop(peer, None)

    def expire(self, now=None):
        now = time.monotonic() if now is None else now
        expired = [
            key for key, state in self.items.items()
            if now - state["last"] > self.idle_timeout
            or now - state["created"] > self.max_lifetime
        ]
        for key in expired:
            self._remove(key)

    def add(self, peer, packet, now=None):
        now = time.monotonic() if now is None else now
        self.expire(now)

        if len(packet) < HEADER.size:
            return None

        message_id, index, count, total = HEADER.unpack_from(packet)
        payload = packet[HEADER.size:]

        if total > self.max_message or count < 1 or count > self.max_fragments:
            return None
        expected_count = max(1, math.ceil(total / CHUNK_SIZE))
        if count != expected_count or index >= count:
            return None

        offset = index * CHUNK_SIZE
        expected_size = min(CHUNK_SIZE, total - offset)
        if total == 0:
            expected_size = 0
        if len(payload) != expected_size:
            return None

        key = (peer, message_id)
        state = self.items.get(key)

        if state is None:
            peer_count = sum(1 for existing in self.items if existing[0] == peer)
            if len(self.items) >= self.max_assemblies:
                return None
            if peer_count >= self.max_assemblies_per_peer:
                return None
            state = {
                "count": count,
                "total": total,
                "parts": {},
                "bytes": 0,
                "created": now,
                "last": now,
            }
            self.items[key] = state
        elif state["count"] != count or state["total"] != total:
            self._remove(key)
            return None

        previous = state["parts"].get(index)
        if previous is not None:
            if previous != payload:
                self._remove(key)
            return None

        peer_bytes = self.bytes_by_peer.get(peer, 0)
        if self.bytes_global + len(payload) > self.max_bytes_global:
            if state["bytes"] == 0:
                self._remove(key)
            return None
        if peer_bytes + len(payload) > self.max_bytes_per_peer:
            if state["bytes"] == 0:
                self._remove(key)
            return None

        state["parts"][index] = payload
        state["bytes"] += len(payload)
        state["last"] = now
        self.bytes_global += len(payload)
        self.bytes_by_peer[peer] = peer_bytes + len(payload)

        if len(state["parts"]) != count:
            return None

        message = b"".join(state["parts"][i] for i in range(count))
        self._remove(key)
        if len(message) != total:
            return None
        return message
```

Trong ví dụ, `peer` phải là định danh có thể hash được, chẳng hạn tuple `(source_ip, source_port)` từ socket. `message_id` cần được tạo sao cho không đụng với thông điệp còn đang tồn tại của cùng peer. Mã mẫu đếm payload bytes; triển khai thực tế cần dành thêm ngân sách cho dictionary, object và metadata của mỗi fragment. Mã mẫu chưa xác thực nguồn gửi và chưa giữ cache các message ID đã hoàn tất; production cần authentication, rate limiting và một replay/deduplication window có giới hạn để fragment cũ không tạo lại assembly hoặc phát lại tác vụ đã xử lý.

Một triển khai production cũng nên tránh vòng lặp quét toàn bộ assembly trên mỗi packet khi quy mô lớn; có thể dùng expiry heap/timing wheel và cấu trúc theo peer. Cần kiểm thử race condition nếu nhiều thread cùng cập nhật một reassembler.

## 10. Tính xác suất mất thông điệp nhiều fragment

Nếu một thông điệp cần đủ `n` fragment và xác suất mất mỗi fragment là `p`, giả sử các lần mất độc lập, xác suất nhận đủ tất cả fragment là:

\[
P(complete) = (1-p)^n
\]

Do đó xác suất thông điệp không hoàn chỉnh là:

\[
P(incomplete) = 1 - (1-p)^n
\]

Ví dụ nếu mỗi fragment có xác suất mất 1% và thông điệp cần 20 fragment:

\[
P(incomplete) = 1 - 0.99^{20} \approx 18.2\%
\]

Đây là mô hình đơn giản giả định xác suất mất độc lập và không có retransmission. Mất gói thực tế có thể tương quan theo burst hoặc congestion, nên tỷ lệ thực tế có thể khác. Tuy vậy, kết luận quan trọng vẫn đúng: càng cần nhiều fragment, càng có nhiều cơ hội để ít nhất một fragment bị thiếu.

Vì vậy, hãy giữ thông điệp nhỏ nhất có thể, tránh chia quá nhiều mảnh và chỉ dùng reassembly khi lợi ích của thông điệp lớn vượt chi phí trạng thái, độ trễ và rủi ro mất một fragment.

## 11. Bổ sung độ tin cậy: ACK, retransmission và deadline

Nếu ứng dụng yêu cầu thông điệp phải đến đủ, receiver có thể gửi ACK ở tầng ứng dụng khi đã nhận và kiểm tra đủ tất cả fragment. Sender giữ thông điệp trong một khoảng thời gian giới hạn và retransmit các fragment chưa được xác nhận hoặc retransmit toàn bộ message tùy giao thức.

Một thiết kế có thể dùng:

- Message ID duy nhất trong phạm vi phiên.
- Fragment bitmap hoặc SACK-like range để báo các fragment đã nhận.
- ACK/NACK có xác thực để tránh sender bị điều khiển bởi packet giả.
- Retransmission timer với exponential backoff và giới hạn số lần thử.
- Message deadline để loại dữ liệu đã quá hạn.
- Idempotency key để retry không làm thực hiện nghiệp vụ nhiều lần.
- Congestion control/rate control để retransmission không làm tăng congestion.

Không nên ACK từng fragment mà không có chính sách tổng thể: ACK có thể bị mất, duplicate và reordering vẫn xảy ra. Cần quy định rõ ACK xác nhận “đã nhận vào buffer”, “đã ghép đủ” hay “đã xử lý thành công”. Ba trạng thái này có ý nghĩa khác nhau.

Nếu dữ liệu thời gian thực đã quá hạn, retransmit có thể gây hại hơn bỏ mảnh. Ví dụ frame video cũ có thể không còn giá trị khi frame mới đã đến. Với giao dịch hoặc lệnh điều khiển, cần độ tin cậy cao hơn và xác nhận ở tầng ứng dụng.

## 12. Bảo vệ reassembly trước packet độc hại

Reassembly là điểm dễ bị khai thác vì receiver phải giữ trạng thái cho dữ liệu chưa hoàn chỉnh. Kẻ gửi có thể tạo nhiều message ID, mỗi message chỉ gửi một fragment rồi bỏ đi. Nếu không có giới hạn, receiver giữ nhiều assembly rỗng hoặc gần rỗng và tiêu thụ bộ nhớ.

Các biện pháp bảo vệ:

1. **Xác thực sớm:** kiểm tra MAC/AEAD của fragment trước khi tạo trạng thái dài hạn nếu giao thức cho phép; hoặc dùng DTLS/QUIC phù hợp.
2. **Giới hạn kích thước:** từ chối `total_length`, count, index và payload vượt giới hạn ngay khi parse header.
3. **Quota theo peer và toàn cục:** ngăn một nguồn chiếm hết bộ nhớ, đồng thời bảo vệ khi có nhiều nguồn.
4. **Timeout hai lớp:** idle timeout và maximum lifetime để tránh giữ trạng thái vô hạn.
5. **Rate limit:** giới hạn tốc độ message ID mới và fragment từ nguồn chưa tin cậy.
6. **Không cấp phát theo dữ liệu chưa tin:** lưu các mảnh thực sự nhận được và chỉ ghép khi đã đủ; tránh cấp phát hàng gigabyte theo total length.
7. **Không tin source IP đơn độc:** địa chỉ nguồn UDP có thể bị giả mạo trong một số mạng; dùng xác thực phiên hoặc cookie/token phù hợp.
8. **Giới hạn công việc hoàn tất:** thông điệp sau reassembly vẫn phải qua queue có giới hạn và kiểm tra định dạng.

Nếu fragment có authentication tag, tag phải bao phủ ít nhất header quan trọng và payload để ngăn kẻ gửi sửa message ID, index, count hoặc total length. Chỉ kiểm tra checksum UDP không bảo vệ được trạng thái reassembly trước sửa đổi có chủ đích.

## 13. Phân tích bằng Wireshark và tcpdump

Với giao thức fragment ở tầng ứng dụng, Wireshark mặc định chỉ hiểu UDP datagram trừ khi có dissector cho định dạng riêng. Nếu chưa có dissector, có thể xem payload dạng hex hoặc dùng Decode As phù hợp.

Các filter cơ bản:

```text
udp.port == 9000
udp.length > 1000
ip.flags.mf == 1
ip.frag_offset > 0
```

Hai filter cuối liên quan đến IPv4 fragmentation, không phải fragment header do ứng dụng tự định nghĩa. Để theo dõi application fragment, cần đọc Message ID, index/count hoặc offset trong payload.

Khi điều tra:

- Lọc theo peer và message ID.
- Sắp xếp datagram theo timestamp, rồi đối chiếu fragment index.
- Tìm index thiếu, duplicate hoặc metadata mâu thuẫn.
- So sánh capture ở sender và receiver.
- Đối chiếu timeout/reassembly-drop metrics của ứng dụng.
- Kiểm tra kích thước UDP datagram có vượt Path MTU và gây IP fragmentation hay không.

Trên Linux, lưu capture:

```bash
sudo tcpdump -nn -i any 'udp port 9000' -s 0 -w udp-reassembly.pcap
```

Capture không thể tự chứng minh ứng dụng đã ghép thành công. Cần log hoặc metric ở reassembler như `assemblies_started`, `assemblies_completed`, `fragments_duplicate`, `fragments_invalid`, `assemblies_expired`, `reassembly_bytes` và `reassembly_drops`.

## 14. Quy trình thiết kế và chẩn đoán

Khi xây dựng hoặc điều tra một giao thức chia thông điệp UDP:

1. **Xác định giới hạn message:** chọn maximum message size dựa trên nhu cầu nghiệp vụ và ngân sách bộ nhớ.
2. **Xác định Path MTU:** tính payload tối đa sau IP, UDP và application header; tránh IP fragmentation.
3. **Định nghĩa fragment header:** version, message ID, index/offset, count/total length và authentication tag nếu cần.
4. **Định nghĩa semantics:** duplicate, out-of-order, missing, conflicting overlap và điều kiện message hoàn chỉnh.
5. **Đặt quota:** per-peer, global, max assemblies, max fragments, memory bytes và queue hoàn tất.
6. **Đặt thời gian:** idle timeout, maximum lifetime và message deadline.
7. **Bảo vệ trạng thái:** xác thực, rate limit, chống replay và tránh cấp phát theo metadata chưa tin.
8. **Đo mất gói:** dùng sequence/message ID và metric ở sender/receiver.
9. **Thử nghiệm:** tạo mất, lặp, đảo thứ tự, fragment giả, message ID trùng và burst trong môi trường lab.
10. **Xác minh:** so sánh memory, assembly expiry, completion rate, retransmission, latency và throughput.

| Dấu hiệu | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Nhiều assembly hết hạn, mỗi assembly thiếu một vài mảnh | Mất gói hoặc sender không gửi đủ fragment | Capture hai đầu, đo loss và xem ACK/retry |
| Bộ nhớ reassembly tăng liên tục | Thiếu timeout/quota hoặc message ID mới quá nhiều | Giới hạn per-peer/global và maximum lifetime |
| Một message ID có count/total length khác nhau | Lỗi sender, collision hoặc packet giả | Hủy assembly, xác thực header và kiểm tra ID scope |
| Fragment đến lặp | Retransmission hoặc duplicate delivery | Bỏ duplicate giống hệt; loại assembly nếu nội dung xung đột |
| Datagram bị IP fragment | Payload ứng dụng vượt Path MTU | Giảm fragment payload và kiểm tra PMTU |
| Tỷ lệ message hoàn chỉnh thấp dù packet loss nhỏ | Một message cần quá nhiều fragment | Giảm số mảnh, cải thiện recovery hoặc dùng transport phù hợp |
| CPU tăng do ghép mảnh | Quá nhiều assembly, copy hoặc scan timeout | Giới hạn state, dùng cấu trúc expiry hiệu quả và batch xử lý |

## 15. Khi nào không nên tự xây dựng fragmentation/reliability?

Một giao thức chia mảnh riêng làm tăng đáng kể độ phức tạp: framing, reassembly, timeout, ACK, retransmission, congestion control, authentication, replay protection và quản lý trạng thái. Nếu ứng dụng cần truyền dữ liệu lớn, có thứ tự và tin cậy, TCP thường là lựa chọn đơn giản hơn.

Nếu cần multiplexing, mã hóa, phục hồi mất gói và congestion control trên UDP, hãy đánh giá QUIC. Nếu cần bảo mật datagram UDP với semantics phù hợp, DTLS có thể là lựa chọn. Với streaming thời gian thực, RTP và các cơ chế feedback/recovery phù hợp có thể thích hợp hơn tự thiết kế toàn bộ giao thức.

UDP fragmentation ở tầng ứng dụng hợp lý khi:

- Datagrams nhỏ, giới hạn rõ và cần giữ semantics message riêng.
- Ứng dụng cần kiểm soát deadline, drop policy hoặc retransmit chọn lọc.
- Có thể thiết kế và kiểm thử đầy đủ quota, authentication và congestion response.
- Độ phức tạp giao thức được chấp nhận và có telemetry để vận hành.

## 16. Những nhầm lẫn thường gặp

- **“Chia thông điệp thành fragment làm UDP tin cậy.”** Chia mảnh chỉ tạo khả năng ghép; vẫn cần phát hiện mất và recovery nếu yêu cầu tin cậy.
- **“IP fragmentation và application fragmentation là một.”** IP stack tái lắp IP fragment; ứng dụng tự ghép các datagram theo message ID/index.
- **“Chỉ cần fragment count là đủ.”** Cần xác định message ID, index/offset, total length, kích thước hợp lệ và quy tắc duplicate.
- **“Fragment đến sai thứ tự là lỗi.”** Có thể lưu theo index và ghép đúng thứ tự khi đủ mảnh.
- **“Cấp phát total_length ngay khi nhận fragment đầu tiên.”** Metadata từ UDP chưa tin có thể yêu cầu bộ nhớ rất lớn; phải kiểm tra giới hạn trước và ưu tiên lưu phần đã nhận.
- **“Timeout là đủ để bảo vệ bộ nhớ.”** Cần cả giới hạn số assembly, byte toàn cục, quota theo peer và maximum lifetime.
- **“Checksum UDP bảo vệ fragment khỏi giả mạo.”** Checksum không phải xác thực mật mã; dùng MAC/AEAD hoặc transport bảo mật khi cần.
- **“Một packet capture có đủ fragment nghĩa là ứng dụng đã ghép xong.”** Cần kiểm tra metric/log reassembler và queue xử lý.
- **“Càng chia nhỏ càng an toàn.”** Nhiều fragment làm tăng overhead và xác suất ít nhất một fragment bị mất.

## 17. Ghi nhớ

Chia thông điệp UDP ở tầng ứng dụng cần header xác định message ID, index/offset, count hoặc total length. Receiver phải xử lý fragment đến sai thứ tự, duplicate, thiếu và metadata mâu thuẫn. Chọn payload theo Path MTU để tránh IP fragmentation; càng nhiều fragment thì càng tăng overhead và xác suất thông điệp không hoàn chỉnh.

Reassembly phải có giới hạn kích thước message, fragment count, assembly đồng thời, bộ nhớ toàn cục và theo peer, idle timeout cùng maximum lifetime. Không cấp phát theo metadata chưa tin và không coi UDP checksum là xác thực. Nếu cần tin cậy, bổ sung ACK/retransmission, deadline, congestion control và idempotency hoặc chọn transport như TCP/QUIC/DTLS phù hợp. Dùng sequence/message ID, capture hai đầu và metric reassembler để xác định chính xác mảnh bị thiếu và điểm phát sinh drop.
