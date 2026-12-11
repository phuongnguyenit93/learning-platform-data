# Kiểm thử đọc từng phần và nhiều thông điệp trong một lần đọc

TCP là byte stream có thứ tự, vì vậy một ứng dụng không thể giả định mỗi lần `send()` ở phía gửi sẽ tương ứng với một lần `recv()` ở phía nhận. Receiver có thể nhận một phần header, một phần payload, nhiều message gộp trong cùng một lần đọc hoặc một message bị chia qua nhiều lần đọc. Một parser TCP đúng phải xử lý tất cả cách phân chia đó mà không làm mất, nhân đôi hoặc ghép nhầm message.

Muốn kiểm thử chắc chắn, hãy tách hai lớp:

- **Unit test parser:** chủ động đưa cùng một byte stream vào parser theo các chunk được kiểm soát. Đây là nơi kiểm tra deterministically partial header, partial payload và nhiều frame trong một chunk.
- **Integration test socket:** dùng socket thật trên loopback để kiểm tra luồng dữ liệu đầu cuối. Test xác minh message cuối cùng, không giả định hệ điều hành sẽ tạo đúng số lần đọc hoặc ranh giới packet mà test mong muốn.

Bài này dùng framing dạng length-prefix với header 4 byte big-endian. Cùng phương pháp kiểm thử có thể áp dụng cho delimiter framing hoặc fixed-size framing bằng cách thay parser và các trường hợp biên tương ứng.

## 1. Vì sao phải kiểm thử nhiều cách chia byte?

Giả sử sender gửi hai message:

```python
sock.sendall(b"HELLO")
sock.sendall(b"WORLD")
```

Receiver có thể nhận:

```text
recv #1: HELLOWORLD
```

hoặc:

```text
recv #1: HEL
recv #2: LOW
recv #3: ORLD
```

hoặc:

```text
recv #1: HELLOW
recv #2: ORLD
```

Các kết quả này đều phù hợp với TCP. TCP giữ thứ tự byte, nhưng không giữ ranh giới giữa các lần ghi của sender. Kích thước segment còn phụ thuộc MSS, congestion/flow control, buffering, NIC offload và đường truyền.

Một lỗi parser thường gặp là:

```python
data = sock.recv(4096)
process_one_message(data)  # Sai nếu data chứa một phần hoặc nhiều message
```

`recv(4096)` chỉ trả về tối đa 4096 byte đang có sẵn; nó không hứa trả đủ 4096 byte và cũng không biết ranh giới message của ứng dụng.

## 2. Xác định framing dùng trong bài kiểm thử

Ta dùng một header 4 byte unsigned integer theo network byte order (big-endian), theo sau là đúng số byte payload mà header mô tả:

```text
+----------------------+--------------------------+
| Length: 4 bytes      | Payload: Length bytes    |
| unsigned, big-endian | arbitrary bytes          |
+----------------------+--------------------------+
```

Ví dụ message `HELLO` có payload 5 byte:

```text
00 00 00 05 48 45 4C 4C 4F
|---- length ----| |--HELLO--|
```

Đặc tả test phải xác định rõ:

- Length tính payload, không tính 4 byte header.
- Payload có thể chứa byte bất kỳ, kể cả `0x00`.
- Message rỗng có hợp lệ hay không. Trong ví dụ này length bằng 0 được chấp nhận.
- Maximum frame size là 1 MiB.
- EOF đúng ranh giới frame là đóng kết nối bình thường; EOF giữa header hoặc payload là frame bị cắt cụt.

Khi kiểm thử, dùng cùng một hàm `encode_frame()` để tạo dữ liệu hợp lệ. Với dữ liệu lỗi, tạo header/payload trực tiếp để không vô tình dùng encoder đã tự kiểm tra và loại mất trường hợp cần thử.

## 3. Parser mẫu có thể nhận dữ liệu từng phần

Parser incremental giữ lại byte chưa đủ tạo thành một frame. Mỗi lần gọi `feed(data)`, nó thêm chunk mới, phát ra tất cả frame hoàn chỉnh và giữ phần còn thiếu cho lần tiếp theo.

```python
import struct

HEADER_SIZE = 4
MAX_FRAME_SIZE = 1024 * 1024


class ProtocolError(Exception):
    pass


def encode_frame(payload: bytes) -> bytes:
    if len(payload) > MAX_FRAME_SIZE:
        raise ValueError("frame too large")
    return struct.pack("!I", len(payload)) + payload


class FrameParser:
    def __init__(self):
        self.buffer = bytearray()

    def feed(self, data: bytes) -> list[bytes]:
        self.buffer.extend(data)
        messages = []

        while len(self.buffer) >= HEADER_SIZE:
            (payload_size,) = struct.unpack("!I", self.buffer[:HEADER_SIZE])

            if payload_size > MAX_FRAME_SIZE:
                raise ProtocolError("frame exceeds maximum size")

            frame_size = HEADER_SIZE + payload_size
            if len(self.buffer) < frame_size:
                break

            payload = bytes(self.buffer[HEADER_SIZE:frame_size])
            del self.buffer[:frame_size]
            messages.append(payload)

        # Sau khi lấy hết frame hoàn chỉnh, phần còn lại chỉ có thể là
        # một header chưa đủ hoặc một frame chưa đủ payload.
        if len(self.buffer) > HEADER_SIZE + MAX_FRAME_SIZE:
            raise ProtocolError("parser buffer exceeds limit")

        return messages

    def finish(self):
        if self.buffer:
            raise ProtocolError("EOF in the middle of a frame")


def recv_messages(sock):
    parser = FrameParser()

    while True:
        chunk = sock.recv(64 * 1024)
        if chunk == b"":
            parser.finish()
            return

        for message in parser.feed(chunk):
            handle_message(message)
```

`feed()` có thể trả về zero, one hoặc nhiều message. `finish()` được gọi khi socket báo EOF; nó xác nhận không còn byte dang dở. Nếu còn header hoặc payload chưa hoàn tất, parser báo protocol error thay vì giao dữ liệu thiếu cho ứng dụng.

Ví dụ giới hạn buffer ở trên giả định caller đọc socket theo chunk có kích thước giới hạn như `recv(64 * 1024)`. Một lần gọi `feed()` với một buffer tùy ý cực lớn vẫn cần được kiểm soát ở API/caller để tránh cấp phát memory quá mức. Trong server thật, cũng cần deadline, giới hạn số message chờ xử lý và backpressure.

## 4. Unit test: header bị chia thành nhiều lần đọc

Để kiểm thử partial read deterministically, không cần dựa vào timing của socket. Gọi `feed()` nhiều lần với các lát cắt của cùng một frame:

```python
def test_header_and_payload_arrive_in_parts():
    wire = encode_frame(b"hello")
    parser = FrameParser()

    assert parser.feed(wire[:1]) == []       # 1 byte của header
    assert parser.feed(wire[1:3]) == []      # thêm 2 byte header
    assert parser.feed(wire[3:6]) == []      # byte header cuối + 2 payload byte
    assert parser.feed(wire[6:]) == [b"hello"]

    parser.finish()
```

Test này xác minh parser không phát message khi mới nhận một phần header hoặc payload. Chỉ khi toàn bộ 4 byte header và 5 byte payload đã có, parser mới trả về `b"hello"`.

Nên bổ sung trường hợp mỗi byte đến riêng một lần:

```python
def test_one_byte_per_feed():
    wire = encode_frame(b"fragmented")
    parser = FrameParser()
    messages = []

    for byte in wire:
        messages.extend(parser.feed(bytes([byte])))

    assert messages == [b"fragmented"]
    parser.finish()
```

Đây là cách mô phỏng mạnh cho mọi ranh giới có thể xuất hiện giữa header và payload. Nó không có nghĩa TCP sẽ luôn gửi từng byte; mục tiêu là bảo đảm parser không phụ thuộc vào kích thước chunk.

## 5. Unit test: nhiều message trong một lần đọc

Một chunk có thể chứa nhiều frame hoàn chỉnh. Parser phải phát tất cả message theo thứ tự:

```python
def test_multiple_frames_in_one_chunk():
    wire = (
        encode_frame(b"first")
        + encode_frame(b"second")
        + encode_frame(b"third")
    )
    parser = FrameParser()

    messages = parser.feed(wire)

    assert messages == [b"first", b"second", b"third"]
    assert parser.buffer == bytearray()
    parser.finish()
```

Test này xác minh parser tiếp tục vòng lặp sau khi lấy frame đầu tiên, thay vì trả về ngay và bỏ qua frame thứ hai, thứ ba còn nằm trong buffer.

## 6. Unit test kết hợp phân mảnh và coalescing

Trong thực tế, một chunk có thể kết thúc giữa frame này, còn chunk tiếp theo có thể chứa phần còn lại của frame đó cùng một hoặc nhiều frame khác.

```python
def test_mixed_fragmentation_and_coalescing():
    wire = (
        encode_frame(b"alpha")
        + encode_frame(b"beta")
        + encode_frame(b"gamma")
    )
    chunks = [
        wire[:2],
        wire[2:7],
        wire[7:19],
        wire[19:],
    ]

    parser = FrameParser()
    messages = []
    for chunk in chunks:
        messages.extend(parser.feed(chunk))

    assert messages == [b"alpha", b"beta", b"gamma"]
    parser.finish()
```

Không cần chọn chunk boundaries trùng với ranh giới frame. Thậm chí nên cố tình chia header ở byte thứ nhất, byte thứ hai hoặc byte thứ ba và chia payload tại nhiều vị trí khác nhau.

## 7. Kiểm thử nhiều cách phân hoạch cùng một byte stream

Một cách mạnh hơn là tạo các chunk ngẫu nhiên nhưng dùng seed cố định để test có thể lặp lại. Cùng một byte stream phải tạo ra cùng danh sách message bất kể được chia thành bao nhiêu chunk.

```python
import random


def split_randomly(data: bytes, seed: int):
    rng = random.Random(seed)
    chunks = []
    offset = 0

    while offset < len(data):
        width = rng.randint(1, 11)
        chunks.append(data[offset:offset + width])
        offset += width

    return chunks


def test_random_chunk_boundaries():
    expected = [b"A", b"second message", b"\x00\x01\x02", b""]
    wire = b"".join(encode_frame(item) for item in expected)

    for seed in range(50):
        parser = FrameParser()
        actual = []

        for chunk in split_randomly(wire, seed):
            actual.extend(parser.feed(chunk))

        parser.finish()
        assert actual == expected
```

Seed cố định giúp tái hiện lỗi khi một phân hoạch cụ thể làm parser hỏng. Có thể tăng số seed hoặc dùng property-based testing để tạo nhiều byte stream và cách phân hoạch hơn; mỗi lần test vẫn cần giới hạn kích thước dữ liệu và số trường hợp để chạy ổn định.

## 8. Kiểm thử message rỗng và payload binary

Nếu protocol cho phép length bằng zero, parser phải phân biệt frame rỗng với chưa có frame. Hai trường hợp này khác nhau:

- `feed(b"")` không mang thêm byte nào và không tạo message.
- Header length bằng zero là một frame hoàn chỉnh có payload `b""`.

```python
def test_empty_frame_is_a_message():
    parser = FrameParser()

    assert parser.feed(encode_frame(b"")) == [b""]
    parser.finish()


def test_binary_payload_is_preserved():
    payload = b"\x00A\x00\r\n\xff"
    parser = FrameParser()

    assert parser.feed(encode_frame(payload)) == [payload]
    parser.finish()
```

Test binary payload giúp phát hiện parser vô tình dùng chuỗi null-terminated, decode text quá sớm hoặc tìm delimiter dù protocol không quy định delimiter.

## 9. Kiểm thử EOF giữa header hoặc payload

Đóng kết nối đúng ranh giới frame là khác với đóng kết nối khi message chưa hoàn tất. Cần kiểm thử cả hai:

```python
def test_eof_between_frames_is_clean():
    parser = FrameParser()
    assert parser.feed(encode_frame(b"complete")) == [b"complete"]
    parser.finish()  # Không còn byte dang dở


def test_eof_in_header_is_protocol_error():
    parser = FrameParser()
    assert parser.feed(b"\x00\x00") == []

    try:
        parser.finish()
    except ProtocolError:
        pass
    else:
        raise AssertionError("expected truncated header error")


def test_eof_in_payload_is_protocol_error():
    parser = FrameParser()
    wire = encode_frame(b"payload")
    assert parser.feed(wire[:-2]) == []

    try:
        parser.finish()
    except ProtocolError:
        pass
    else:
        raise AssertionError("expected truncated payload error")
```

Nếu protocol hỗ trợ half-close, peer có thể gọi `shutdown(SHUT_WR)` để báo không gửi thêm byte nhưng vẫn nhận response. Parser vẫn phải xác minh mọi frame đã nhận hoàn chỉnh trước khi ứng dụng xử lý EOF như kết thúc input bình thường.

## 10. Kiểm thử length sai và giới hạn kích thước

Không nên chỉ kiểm thử dữ liệu hợp lệ. Header do peer gửi là input không tin cậy:

```python
def test_oversized_frame_is_rejected():
    parser = FrameParser()
    invalid_header = struct.pack("!I", MAX_FRAME_SIZE + 1)

    try:
        parser.feed(invalid_header)
    except ProtocolError:
        pass
    else:
        raise AssertionError("expected oversized frame error")
```

Các trường hợp cần có:

- Length lớn hơn `MAX_FRAME_SIZE`.
- Header chỉ có 1, 2 hoặc 3 byte rồi EOF.
- Length hợp lệ nhưng payload không bao giờ đến đủ.
- Nhiều frame hợp lệ liên tiếp.
- Một frame lớn sát giới hạn.
- Frame rỗng nếu protocol cho phép.
- Dữ liệu rác tại ranh giới frame.

Parser phải từ chối length quá lớn ngay sau khi đọc header, trước khi cấp phát buffer theo length. Với protocol không có resynchronization rule, framing error thường nên làm đóng connection; cố gắng tìm header kế tiếp trong byte rác có thể tạo parser ambiguity.

## 11. Kiểm thử socket thật trên loopback

Unit test `feed()` kiểm soát chính xác chunk boundaries, còn integration test cần xác minh parser được nối đúng với socket read loop. Dùng loopback để tránh phụ thuộc Internet, DNS hoặc firewall bên ngoài.

Một integration test nên:

1. Mở TCP listener trên `127.0.0.1` với port động.
2. Chạy server handler ở thread riêng.
3. Client kết nối và gửi nhiều frame bằng `sendall()`.
4. Client gọi `shutdown(SHUT_WR)` để kết thúc chiều gửi.
5. Server đọc bằng `recv()` trong vòng lặp và feed parser.
6. Khi EOF, server gọi `parser.finish()`.
7. Test so sánh danh sách message nhận được với danh sách đã gửi.

Ví dụ minh họa:

```python
import socket
import threading


def test_loopback_tcp_receives_all_frames():
    expected = [b"one", b"two", b"three"]
    received = []
    errors = []

    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.bind(("127.0.0.1", 0))
    listener.listen(1)
    listener.settimeout(3)
    address = listener.getsockname()

    def server():
        try:
            conn, _ = listener.accept()
            with conn:
                parser = FrameParser()
                while True:
                    chunk = conn.recv(4096)
                    if chunk == b"":
                        parser.finish()
                        break
                    received.extend(parser.feed(chunk))
        except Exception as exc:
            errors.append(exc)

    worker = threading.Thread(target=server)
    worker.start()

    try:
        with socket.create_connection(address, timeout=3) as client:
            wire = b"".join(encode_frame(item) for item in expected)
            client.sendall(wire)
            client.shutdown(socket.SHUT_WR)

        worker.join(timeout=3)
        assert not worker.is_alive(), "server did not finish"
        assert errors == []
        assert received == expected
    finally:
        listener.close()
        worker.join(timeout=1)
```

Trong test thực tế, cần bảo đảm listener được đóng ngay cả khi `accept()` chưa hoàn tất; có thể dùng timeout hoặc context manager để cleanup không bị treo. Nếu test suite chạy song song, mỗi test nên tự cấp port động như ví dụ thay vì dùng một port cố định.

Điều quan trọng: test loopback không được khẳng định một lần `sendall()` sẽ tương ứng với một lần `recv()`. Kernel có quyền chia hoặc gom byte. Test chỉ xác minh chuỗi message cuối cùng được parse chính xác.

## 12. Vì sao không dùng sleep để ép TCP chia packet?

Một số test gửi nửa header, `sleep(0.1)`, rồi gửi nửa còn lại và kỳ vọng server có đúng hai lần `recv()`. Kỳ vọng đó không đáng tin:

- Kernel có thể buffer hai lần ghi rồi giao cho receiver cùng lúc.
- Scheduler có thể chạy receiver sau khi cả hai lần gửi đã hoàn tất.
- Nagle algorithm, delayed ACK và socket buffering có thể thay đổi timing.
- NIC offload và packetization không được điều khiển bởi số lần `send()` trong code.
- Máy CI tải cao có thể có timing khác máy phát triển.

Nếu mục tiêu là kiểm tra parser với partial data, hãy kiểm thử trực tiếp `feed()` bằng các chunk được kiểm soát. Nếu mục tiêu là kiểm tra socket integration, chỉ kiểm tra kết quả byte/message, không kiểm tra số lần `recv()` hay ranh giới segment.

`TCP_NODELAY` có thể ảnh hưởng việc gom dữ liệu trong một số tình huống, nhưng nó không biến TCP thành giao thức message-oriented và không bảo đảm mỗi lần `send()` tạo một packet riêng.

## 13. Ma trận test nên có

| Trường hợp | Dữ liệu đưa vào | Kết quả mong đợi |
|---|---|---|
| Header đủ trong một chunk | 4 byte header | Parser chuyển sang chờ payload |
| Header bị chia | 1 + 2 + 1 byte | Chưa phát message trước khi đủ header |
| Payload bị chia | Header rồi payload thành nhiều chunk | Chỉ phát khi đủ payload |
| Một byte mỗi lần feed | Toàn bộ frame bị chia từng byte | Một message đúng nội dung |
| Nhiều frame trong một chunk | Ghép 2–N frame | Phát đủ message theo thứ tự |
| Coalescing + fragmentation | Chunk boundaries cắt ngang frame | Kết quả giống byte stream ban đầu |
| Frame rỗng | Length = 0 | Phát `b""` nếu protocol cho phép |
| Payload binary | Có null byte và byte ngoài ASCII | Giữ nguyên payload |
| EOF đúng ranh giới | Không còn byte buffer | Đóng input sạch |
| EOF giữa header | 1–3 byte header | Protocol error |
| EOF giữa payload | Header hợp lệ, payload thiếu | Protocol error |
| Length vượt giới hạn | Header lớn hơn max | Từ chối trước allocation |
| Nhiều writer | Các frame gửi đồng thời | Frame không bị xen byte; writer phải serialize |
| Slow sender | Header/payload đến chậm | Deadline/timeout được áp dụng |
| Queue đầy | Parser nhanh hơn worker | Backpressure hoặc reject theo policy |

## 14. Kiểm thử thứ tự và writer concurrency

TCP giữ thứ tự byte theo thứ tự byte được đưa vào stream, nhưng nhiều thread cùng ghi trên một socket có thể làm các lần ghi xen kẽ tùy API và cách gọi. Nếu frame được chia thành hai lần ghi riêng — header rồi payload — một thread khác có thể ghi frame khác giữa hai phần nếu không có serialization.

Ví dụ rủi ro:

```text
Thread A: [header A] -------- [payload A]
Thread B:          [header B] -------- [payload B]
Possible stream: [header A][header B][payload B][payload A]
```

Để kiểm thử:

- Dùng một writer thread sở hữu socket, nhận frame qua queue; hoặc
- Dùng lock bao quanh toàn bộ thao tác ghi một frame; hoặc
- Tạo một buffer header+payload rồi ghi theo một cơ chế writer được serialize.

Test cần xác minh receiver parse đúng từng frame, không chỉ kiểm tra tổng byte đã gửi. Nếu protocol cho phép xử lý request song song và response out-of-order, dùng request ID để kiểm tra ghép response.

## 15. Kiểm thử backpressure và slow sender

Một parser có thể đúng với dữ liệu hoàn chỉnh nhưng vẫn làm cạn memory khi client gửi chậm hoặc worker xử lý chậm. Kiểm thử thêm:

- Sender gửi header rồi ngừng; server phải hết deadline và giải phóng state.
- Sender gửi length hợp lệ rồi chỉ gửi một phần payload.
- Sender gửi nhiều frame nhanh hơn worker xử lý.
- Worker queue đầy; reader phải ngừng đọc, giới hạn buffer hoặc từ chối connection.
- Receiver downstream chậm; không để message tích tụ trong queue không giới hạn.

Quan sát memory, buffer length, active connections, queue depth và timeout counters. Không chỉ kiểm tra test có pass/fail; cần xác nhận tài nguyên được giải phóng sau timeout hoặc disconnect.

## 16. Kiểm thử với Wireshark mà không nhầm packet boundary

Packet capture hữu ích để quan sát:

- TCP handshake và đóng kết nối.
- Sequence/ACK và retransmission.
- TCP segment size và timing.
- Window update/zero window.
- FIN/RST và khoảng im lặng.

Nhưng packet boundary không phải message boundary. Một frame ứng dụng có thể trải qua nhiều TCP segment; một segment cũng có thể chứa byte của nhiều frame. TLS còn mã hóa payload, nên capture có thể không hiển thị được ranh giới message ứng dụng.

Khi cần đối chiếu, ghi request ID hoặc message ID ở tầng ứng dụng và log thời điểm parser phát frame. Dùng capture để hiểu transport behavior, dùng parser/application log để xác minh message boundary.

## 17. Checklist khi test parser TCP

Trước khi kết luận parser đã xử lý đúng:

1. Có test header bị chia ở từng vị trí byte không?
2. Có test payload bị chia thành nhiều chunk không?
3. Có test nhiều frame nằm trong một chunk không?
4. Có test mixed chunking/coalescing không?
5. Có test byte stream được phân hoạch ngẫu nhiên nhưng kết quả không đổi không?
6. Có test payload rỗng và payload binary không?
7. Có test EOF đúng ranh giới, giữa header và giữa payload không?
8. Có test length sai/quá lớn trước allocation không?
9. Có integration test socket loopback xác minh end-to-end không?
10. Test có tránh giả định một send bằng một recv hoặc một packet không?
11. Có test nhiều writer và bảo đảm frame không xen byte không?
12. Có test timeout, slow sender, queue full và cleanup không?
13. Có xác minh thứ tự message và không mất/nhân đôi frame không?

Một bộ test tốt không cố ép TCP phải tạo một cách chia packet cụ thể. Nó kiểm tra parser với nhiều cách phân hoạch byte stream có thể xảy ra, sau đó dùng socket integration test để xác minh luồng thực tế vẫn tạo ra đúng message. Khi parser vượt qua fragmentation, coalescing, EOF, dữ liệu lỗi và backpressure, ứng dụng có cơ sở vững chắc hơn để xử lý TCP như một byte stream thay vì nhầm nó với message queue.
