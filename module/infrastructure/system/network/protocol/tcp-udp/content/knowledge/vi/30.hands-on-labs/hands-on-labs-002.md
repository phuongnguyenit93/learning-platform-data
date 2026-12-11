# Xây giao thức TCP có khung độ dài và phản hồi

TCP cung cấp một **byte stream tin cậy, có thứ tự** giữa hai endpoint. TCP không giữ ranh giới message của ứng dụng: một lần gửi có thể được đọc thành nhiều phần, và nhiều lần gửi có thể được gộp trong một lần đọc. Vì vậy, ứng dụng cần tự định nghĩa framing để biết mỗi message bắt đầu và kết thúc ở đâu.

Trong bài thực hành này, ta xây một giao thức request/response đơn giản trên TCP bằng Python. Mỗi frame gồm header độ dài 4 byte theo network byte order (big-endian), tiếp theo là payload JSON được encode bằng UTF-8. Server đọc đủ một frame, kiểm tra request, rồi gửi một frame response. Client có thể gửi nhiều request trên cùng một connection.

Mục tiêu là hiểu và triển khai các phần quan trọng của một giao thức thực tế: framing, serialization, partial I/O, giới hạn kích thước, xử lý EOF, timeout và kiểm tra lỗi.

## 1. Đặc tả giao thức

Giao thức có cấu trúc frame:

```text
+--------------------------+-------------------------------+
| Payload length (4 bytes) | Payload (N bytes)             |
+--------------------------+-------------------------------+
```

Bốn byte đầu là số nguyên unsigned 32-bit, big-endian. Giá trị này cho biết số byte của payload theo sau, không tính chính header. Payload là một JSON object UTF-8.

Quy tắc của phiên bản 1:

| Thành phần | Quy ước |
| --- | --- |
| Transport | TCP |
| Frame header | 4 byte unsigned integer, big-endian |
| Payload encoding | UTF-8 |
| Payload format | JSON object |
| Maximum payload | 1 MiB (1.048.576 byte) |
| Request fields | version, request_id, op, data |
| Response fields | version, request_id, ok và result hoặc error |
| Supported operation | echo |
| Connection | Một TCP connection có thể mang nhiều frame request/response |
| Error handling | Frame sai cấu trúc hoặc vượt giới hạn sẽ bị từ chối; lỗi payload có thể nhận error response nếu ranh giới frame đã được đọc đủ |

Ví dụ request:

```json
{
  "version": 1,
  "request_id": "req-001",
  "op": "echo",
  "data": {
    "message": "Xin chào TCP",
    "count": 3
  }
}
```

Ví dụ response:

```json
{
  "version": 1,
  "request_id": "req-001",
  "ok": true,
  "result": {
    "message": "Xin chào TCP",
    "count": 3
  }
}
```

Request ID giúp client ghép response với request tương ứng. Trong ví dụ này, server xử lý tuần tự trên mỗi connection nên response được trả theo thứ tự request. Một giao thức hỗ trợ nhiều request đồng thời trên cùng connection cần quy định rõ cách ghép response, ví dụ dùng request ID và cho phép response hoàn tất không theo thứ tự.

## 2. Vì sao cần length-prefix framing?

Giả sử client gọi send ba lần:

```text
send("HELLO")
send("WORLD")
send("!")
```

TCP có thể cung cấp dữ liệu cho receiver dưới dạng:

```text
recv() lần 1: "HE"
recv() lần 2: "LLOWORLD!"
```

Hoặc:

```text
recv() lần 1: "HELLOWORLD!"
```

Cả hai đều hợp lệ. TCP bảo đảm thứ tự byte, không bảo đảm mỗi send tương ứng một recv.

Length-prefix giải quyết vấn đề bằng cách cho receiver biết chính xác số byte cần đọc. Receiver đọc đủ 4 byte header, giải mã độ dài N, sau đó đọc đủ N byte payload. Khi đã lấy đủ một frame, byte tiếp theo thuộc frame kế tiếp.

Các lựa chọn framing phổ biến khác gồm delimiter (ví dụ newline), fixed-length record và format tự mô tả. Length-prefix phù hợp với payload nhị phân hoặc JSON có thể chứa newline, nhưng receiver phải giới hạn độ dài trước khi cấp phát/đọc payload.

## 3. Tạo module dùng chung cho framing và JSON

Tạo file tên protocol.py với nội dung sau. Phần code này xử lý partial read, EOF đúng vị trí, giới hạn frame và JSON UTF-8.

```python
import json
import socket
import struct

MAX_FRAME_SIZE = 1024 * 1024  # 1 MiB
HEADER_SIZE = 4


class ProtocolError(Exception):
    """Frame hoặc message không tuân theo protocol."""


def recv_exact(sock: socket.socket, size: int, *, allow_clean_eof: bool = False):
    """Đọc đúng size byte; chỉ cho phép EOF sạch trước byte đầu tiên nếu được yêu cầu."""
    chunks = []
    remaining = size

    while remaining > 0:
        chunk = sock.recv(remaining)

        if not chunk:
            if allow_clean_eof and not chunks:
                return None
            raise ProtocolError("connection closed in the middle of a frame")

        chunks.append(chunk)
        remaining -= len(chunk)

    return b"".join(chunks)


def recv_frame(sock: socket.socket):
    """Trả payload bytes; trả None nếu peer đóng sạch giữa hai frame."""
    header = recv_exact(sock, HEADER_SIZE, allow_clean_eof=True)
    if header is None:
        return None

    (length,) = struct.unpack("!I", header)

    if length == 0:
        raise ProtocolError("empty frame is not allowed")
    if length > MAX_FRAME_SIZE:
        raise ProtocolError("frame exceeds maximum size")

    return recv_exact(sock, length)


def send_frame(sock: socket.socket, payload: bytes):
    """Gửi một frame hoàn chỉnh; sendall xử lý việc ghi nhiều lần ở tầng socket."""
    length = len(payload)

    if length == 0:
        raise ProtocolError("empty frame is not allowed")
    if length > MAX_FRAME_SIZE:
        raise ProtocolError("frame exceeds maximum size")

    header = struct.pack("!I", length)
    sock.sendall(header + payload)


def encode_json(message: dict) -> bytes:
    if not isinstance(message, dict):
        raise ProtocolError("top-level JSON value must be an object")

    try:
        payload = json.dumps(
            message,
            ensure_ascii=False,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise ProtocolError("message cannot be serialized as JSON") from exc

    if not payload or len(payload) > MAX_FRAME_SIZE:
        raise ProtocolError("serialized message exceeds frame size limit")

    return payload


def send_json_frame(sock: socket.socket, message: dict):
    send_frame(sock, encode_json(message))


def decode_json(payload: bytes) -> dict:
    try:
        message = json.loads(payload.decode("utf-8", errors="strict"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ProtocolError("payload is not valid UTF-8 JSON") from exc

    if not isinstance(message, dict):
        raise ProtocolError("top-level JSON value must be an object")

    return message


def recv_json_frame(sock: socket.socket):
    payload = recv_frame(sock)
    if payload is None:
        return None
    return decode_json(payload)
```

Điểm quan trọng trong recv_exact là phân biệt hai trường hợp:

- EOF trước byte đầu tiên của header: peer đóng connection đúng giữa hai frame; đây là kết thúc sạch.
- EOF sau khi đã đọc một phần header hoặc payload: frame bị cắt cụt; đây là lỗi protocol.

Nếu hàm luôn trả None mỗi khi recv() trả dữ liệu rỗng, receiver có thể nhầm một frame bị cắt giữa chừng thành đóng connection bình thường và âm thầm bỏ dữ liệu.

Header dùng format !I của Python struct: ! nghĩa là network byte order (big-endian), I là unsigned 32-bit. Giá trị độ dài được kiểm tra trước khi đọc payload, tránh chấp nhận frame quá lớn.

sendall() cố gắng gửi toàn bộ buffer hoặc phát sinh lỗi. Với socket blocking, nó có thể chờ. Với socket non-blocking, sendall không thay thế được output queue/event loop; ứng dụng non-blocking phải tự quản lý offset của partial write.

## 4. Xây server TCP request/response

Server bên dưới lắng nghe trên loopback 127.0.0.1, cổng 9000. Mỗi client được xử lý trong một thread để ví dụ dễ chạy. Handler giữ connection mở và đọc nhiều frame cho đến khi client đóng hoặc xảy ra lỗi.

Tạo file server.py:

```python
import json
import socket
import socketserver

from protocol import (
    ProtocolError,
    decode_json,
    recv_frame,
    send_json_frame,
)


def make_error(request_id, code):
    return {
        "version": 1,
        "request_id": request_id,
        "ok": False,
        "error": code,
    }


def dispatch(request):
    if not isinstance(request, dict):
        return make_error(None, "invalid_request")

    request_id = request.get("request_id")
    if not isinstance(request_id, str) or not request_id or len(request_id) > 64:
        return make_error(None, "invalid_request_id")

    if request.get("version") != 1:
        return make_error(request_id, "unsupported_version")

    if request.get("op") != "echo":
        return make_error(request_id, "unknown_operation")

    return {
        "version": 1,
        "request_id": request_id,
        "ok": True,
        "result": request.get("data"),
    }


class RequestHandler(socketserver.BaseRequestHandler):
    def handle(self):
        conn = self.request
        conn.settimeout(30)

        while True:
            try:
                payload = recv_frame(conn)
            except (ProtocolError, OSError) as exc:
                print(f"{self.client_address}: frame/read error: {exc}")
                return

            if payload is None:
                print(f"{self.client_address}: peer closed cleanly")
                return

            try:
                request = decode_json(payload)
                response = dispatch(request)
            except ProtocolError:
                # Header và payload boundary đã được đọc đầy đủ,
                # nên server có thể trả lỗi cho frame này rồi đọc frame kế tiếp.
                response = make_error(None, "invalid_json_or_payload")

            try:
                send_json_frame(conn, response)
            except (ProtocolError, OSError) as exc:
                print(f"{self.client_address}: response error: {exc}")
                return


class ThreadedTCPServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True
    request_queue_size = 64


if __name__ == "__main__":
    address = ("127.0.0.1", 9000)
    with ThreadedTCPServer(address, RequestHandler) as server:
        print(f"Listening on {address[0]}:{address[1]}")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("Stopping server")
```

Server chỉ hỗ trợ operation echo. Nó xác thực version, request ID và operation trước khi tạo response. Với payload JSON lỗi nhưng frame boundary hợp lệ, server gửi error response và tiếp tục đọc frame tiếp theo. Nếu length header không hợp lệ hoặc frame bị cắt, server đóng connection vì không thể tin cậy vị trí bắt đầu frame kế tiếp.

Server bind vào 127.0.0.1 để chỉ phục vụ máy local trong lab. Nếu đổi sang địa chỉ LAN hoặc public, cần bổ sung xác thực client, TLS, giới hạn kết nối/tốc độ, logging có kiểm soát và chính sách xử lý dữ liệu đầu vào. Thread-per-connection ở đây phục vụ mục đích học; server production cần giới hạn worker/connection và quản lý tài nguyên.

## 5. Xây client gửi request và đọc response

Client mở một TCP connection, gửi hai request liên tiếp và đọc hai response. Việc tái sử dụng một connection minh họa rằng mỗi connection có thể mang nhiều frame.

Tạo file client.py:

```python
import socket

from protocol import recv_json_frame, send_json_frame


def main():
    address = ("127.0.0.1", 9000)
    requests = [
        {
            "version": 1,
            "request_id": "req-001",
            "op": "echo",
            "data": {"message": "Xin chào TCP", "count": 3},
        },
        {
            "version": 1,
            "request_id": "req-002",
            "op": "echo",
            "data": ["TCP", "UDP", "socket"],
        },
    ]

    with socket.create_connection(address, timeout=5) as sock:
        sock.settimeout(5)

        for request in requests:
            send_json_frame(sock, request)

            response = recv_json_frame(sock)
            if response is None:
                raise ConnectionError("server closed before sending a response")

            if response.get("request_id") != request["request_id"]:
                raise RuntimeError("response request_id does not match")

            print(response)


if __name__ == "__main__":
    main()
```

Client kiểm tra request ID để tránh ghép nhầm response. Trong ví dụ tuần tự, client gửi một request rồi chờ response tương ứng. Nếu mở rộng thành nhiều request đồng thời trên cùng connection, cần một pending-request map theo request ID, timeout cho từng request và quy tắc xử lý response đến sai thứ tự.

## 6. Chạy lab

Đặt ba file protocol.py, server.py và client.py trong cùng một thư mục.

Terminal thứ nhất:

```bash
python server.py
```

Terminal thứ hai:

```bash
python client.py
```

Kết quả phía client sẽ có hai response với request ID req-001 và req-002. Server ghi nhận client đóng connection sạch sau khi hoàn thành.

Nếu cổng 9000 đã được sử dụng, chọn một cổng khác và đổi đồng nhất trong server.py và client.py. Nếu chạy trên Windows, lệnh python có thể cần thay bằng py tùy cài đặt.

## 7. Kiểm tra framing khi TCP chia nhỏ dữ liệu

Không thể yêu cầu TCP giữ nguyên ranh giới giữa header và payload. Để thử, tạo client gửi header thành hai phần và payload thành nhiều phần:

```python
import json
import socket
import struct
from protocol import recv_json_frame

message = {
    "version": 1,
    "request_id": "fragmented-001",
    "op": "echo",
    "data": "header và payload bị chia thành nhiều lần gửi",
}
payload = json.dumps(message, ensure_ascii=False).encode("utf-8")
header = struct.pack("!I", len(payload))

with socket.create_connection(("127.0.0.1", 9000), timeout=5) as sock:
    sock.sendall(header[:2])
    sock.sendall(header[2:] + payload[:5])
    sock.sendall(payload[5:])
    response = recv_json_frame(sock)
    print(response)
```

Client cố ý chia header và payload thành nhiều lần gửi. recv_json_frame() dùng recv_frame() và recv_exact() để đọc response đầy đủ, không phụ thuộc số byte mà một lần recv() trả về. Server vẫn đọc đúng một frame vì nó tích lũy đủ byte header và payload, bất kể các lần send bị chia ra sao.

## 8. Kiểm tra nhiều frame liền nhau trên cùng connection

Một TCP stream có thể chứa nhiều frame liên tiếp. Receiver phải đọc đúng số byte của từng frame và giữ byte tiếp theo cho lần đọc kế tiếp.

```text
+----------+-------------+----------+-------------+
| Length 1 | Payload 1   | Length 2 | Payload 2   |
+----------+-------------+----------+-------------+
```

Nếu sender gửi hai frame bằng hai lần sendall, TCP vẫn có thể gộp chúng trong cùng segment hoặc nhiều segment. recv_frame() đọc đúng một frame rồi dừng khi đã đủ payload; dữ liệu của frame kế tiếp vẫn nằm trong socket receive buffer hoặc đã được TCP stack giữ lại cho lần đọc sau.

Trong client.py, vòng lặp requests gửi/nhận nhiều lần trên cùng socket là bài kiểm tra đơn giản cho hành vi này.

## 9. Xử lý EOF và frame bị cắt

Các trường hợp sau cần được phân biệt:

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Peer đóng trước khi gửi byte header nào | recv_frame() trả None; connection kết thúc sạch |
| Peer gửi 1–3 byte header rồi đóng | ProtocolError vì header không đầy đủ |
| Peer gửi đủ header nhưng đóng giữa payload | ProtocolError vì frame bị cắt |
| Peer gửi length bằng 0 | ProtocolError theo quy ước lab |
| Peer gửi length lớn hơn 1 MiB | ProtocolError; server đóng connection |
| Payload đủ độ dài nhưng JSON không hợp lệ | Server trả error response vì đã biết ranh giới frame |
| Payload JSON hợp lệ nhưng version không hỗ trợ | Server trả unsupported_version |

Không nên cố tiếp tục đọc frame kế tiếp sau khi length header không hợp lệ. Receiver không biết chính xác bao nhiêu byte thuộc frame lỗi và vị trí byte tiếp theo; đóng connection là cách xử lý an toàn cho giao thức đơn giản này.

## 10. Thử nghiệm frame quá lớn và frame bị cắt

Có thể kiểm tra server từ một client riêng. Ví dụ sau gửi header khai báo payload vượt giới hạn mà không gửi body:

```python
import socket
import struct

with socket.create_connection(("127.0.0.1", 9000), timeout=5) as sock:
    oversized_length = 2 * 1024 * 1024
    sock.sendall(struct.pack("!I", oversized_length))
    # Server phải từ chối frame theo giới hạn và đóng connection.
    print(sock.recv(1))
```

Để thử frame bị cắt, gửi header khai báo 100 byte nhưng chỉ gửi vài byte payload rồi đóng:

```python
import socket
import struct

with socket.create_connection(("127.0.0.1", 9000), timeout=5) as sock:
    sock.sendall(struct.pack("!I", 100) + b"short")
    sock.shutdown(socket.SHUT_WR)
    print(sock.recv(1))
```

Trong cả hai thử nghiệm, server sẽ kết thúc connection. Đây là hành vi có chủ đích: length vượt giới hạn hoặc payload không đủ làm stream không còn đồng bộ với framing dự kiến.

## 11. Timeout và giới hạn tài nguyên

Timeout giúp server không giữ một thread và socket mãi mãi khi peer kết nối nhưng không gửi đủ frame. Ví dụ server đặt socket timeout 30 giây. Hết thời gian chờ, socket API phát sinh timeout exception và handler kết thúc.

Một server thực tế cần giới hạn nhiều thứ:

- Maximum frame size để tránh cấp phát hoặc xử lý payload quá lớn.
- Timeout đọc header và payload; cân nhắc deadline tổng thể cho toàn frame để tránh slowloris gửi từng byte rất chậm.
- Maximum concurrent connections và số worker.
- Giới hạn request rate, queue depth và thời gian xử lý.
- Giới hạn độ sâu/kích thước dữ liệu JSON và số phần tử.
- Chính sách đóng connection sau lỗi framing, timeout hoặc protocol violation.

Timeout cho từng lần recv() không nhất thiết giới hạn tổng thời gian đọc frame. Nếu peer gửi một byte ngay trước mỗi lần timeout, tổng thời gian có thể kéo dài. Hệ thống cần deadline tuyệt đối dựa trên monotonic clock nếu muốn giới hạn toàn bộ thời gian hoàn thành một frame.

## 12. Mã hóa, xác thực và triển khai an toàn

Ví dụ lab dùng JSON UTF-8 trên TCP loopback, không mã hóa và không xác thực. TCP bảo đảm byte stream được truyền tin cậy theo thứ tự, nhưng không mã hóa nội dung và không xác minh danh tính ứng dụng peer.

Nếu triển khai ngoài môi trường local:

- Dùng TLS để bảo vệ tính bí mật và toàn vẹn của dữ liệu trên đường truyền.
- Xác thực client/server theo mô hình phù hợp, ví dụ certificate hoặc token ở tầng ứng dụng.
- Không ghi payload nhạy cảm, credential hoặc token vào log.
- Giữ giới hạn frame và timeout ngay cả khi đã dùng TLS.
- Validate request schema, operation và quyền trước khi thực hiện side effect.
- Không deserialize dữ liệu bằng cơ chế có thể thực thi code từ input không tin cậy.
- Thiết kế retry/idempotency cho request có side effect; TCP ACK không có nghĩa ứng dụng đã xử lý hoặc commit request.

## 13. Quan sát giao thức bằng Wireshark và tcpdump

Capture traffic trên loopback hoặc interface phù hợp. Ví dụ Linux:

```bash
sudo tcpdump -nn -i lo 'tcp port 9000' -w tcp-framing.pcap
```

Trong Wireshark, display filter:

```text
tcp.port == 9000
```

Chọn một packet rồi dùng Follow TCP Stream để xem byte stream đã được tái lắp ghép. Vì payload JSON có thể nằm sau header nhị phân 4 byte, phần đầu stream sẽ có các byte độ dài trước nội dung JSON.

Các điểm cần quan sát:

- TCP three-way handshake trước khi ứng dụng gửi frame.
- Byte header length xuất hiện trước payload.
- Nhiều frame có thể nằm liền nhau trong cùng TCP stream.
- TCP segment boundaries không nhất thiết trùng với frame boundaries.
- FIN khi client đóng connection sạch.
- RST hoặc retransmission nếu connection bị lỗi hoặc bị reset.

Capture ở host có thể hiển thị packet bị ảnh hưởng bởi TSO/GSO/GRO hoặc checksum offload. Khi phân tích segmentation/checksum, cần biết capture được lấy trước hay sau offload và có thể so sánh với capture ở điểm mạng khác.

## 14. Các lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Giả định một recv() trả đủ header | Header bị cắt, parser đọc sai length | Dùng recv_exact() |
| Giả định một recv() trả đủ payload | JSON bị cắt hoặc decode lỗi | Đọc đúng số byte theo length |
| Không có length limit | Peer có thể yêu cầu frame quá lớn | Kiểm tra length trước khi đọc payload |
| Dùng native byte order | Client/server khác kiến trúc có thể diễn giải length khác nhau | Dùng network byte order, ví dụ struct format !I |
| Tính length theo số ký tự | UTF-8 nhiều byte làm receiver đọc thiếu/thừa | Tính len(payload) sau encode |
| Nhầm EOF giữa header và EOF giữa payload | Frame bị cắt bị coi như đóng sạch | Chỉ cho phép clean EOF trước byte đầu frame |
| Không xử lý JSON/UTF-8 lỗi | Handler crash hoặc stream bị mất đồng bộ | Validate payload và xác định có thể trả error hay phải đóng |
| Không kiểm tra request_id | Ghép response nhầm request khi mở rộng concurrency | Dùng request ID và pending map |
| Không có timeout | Socket/thread bị giữ vô hạn | Timeout/deadline và cleanup |
| Không có TLS/auth khi mở ra mạng | Dữ liệu có thể bị đọc/sửa hoặc request giả mạo | TLS, authentication và authorization |

## 15. Bài tập mở rộng

1. Thay operation echo bằng operation add nhận hai số và trả tổng; kiểm tra kiểu dữ liệu và range trước khi tính.
2. Thêm message type hoặc version mới; quy định server phản hồi thế nào với version không hỗ trợ.
3. Gửi ba request liên tiếp trước khi đọc response; sửa client để ghép response theo request ID.
4. Thêm timeout tổng thể cho một frame bằng monotonic clock thay vì chỉ đặt timeout cho từng recv().
5. Viết test gửi header thành nhiều phần và payload thành nhiều phần để xác minh recv_exact().
6. Viết test gửi hai frame liên tiếp trong cùng một lần sendall().
7. Gửi payload UTF-8 có tiếng Việt và emoji; xác nhận length là số byte sau encode.
8. Thêm TLS bằng thư viện ssl và kiểm tra certificate validation.
9. Đo giới hạn concurrent connections và quan sát queue/FD khi client mở nhiều kết nối.
10. Ghi log request ID, thời gian xử lý và lỗi protocol mà không ghi payload nhạy cảm.

## 16. Tiêu chí hoàn thành lab

- Server lắng nghe TCP trên địa chỉ và port đã cấu hình.
- Client thiết lập connection và gửi request có length-prefix.
- Server đọc đủ header và payload kể cả khi TCP chia nhỏ dữ liệu.
- Server trả response có cùng request ID.
- Một connection hỗ trợ nhiều frame liên tiếp.
- Frame rỗng, quá lớn hoặc bị cắt được xử lý theo quy tắc đã định nghĩa.
- EOF giữa hai frame được nhận diện là đóng sạch.
- Timeout và lỗi I/O dẫn đến cleanup socket.
- Người học giải thích được vì sao TCP segment boundary không phải message boundary.
- Người học dùng Wireshark Follow TCP Stream để quan sát header length và payload.

## 17. Những điểm cần nhớ

- TCP là byte stream; ứng dụng phải tự định nghĩa message framing.
- Length-prefix 4 byte big-endian cho biết chính xác số byte payload theo sau.
- Đọc header và payload bằng vòng lặp vì recv() có thể trả ít byte hơn yêu cầu.
- Phân biệt EOF sạch giữa hai frame với EOF giữa header/payload.
- Tính length trên byte sau khi UTF-8 encode, không tính số ký tự.
- Giới hạn frame size trước khi đọc payload và áp dụng timeout/deadline.
- Request ID giúp ghép response với request; TCP ACK không phải application acknowledgment.
- Một connection có thể mang nhiều frame; framing không phụ thuộc TCP packet boundaries.
- TLS, authentication, authorization và validation vẫn cần thiết khi triển khai ngoài môi trường lab.
- Dùng packet capture và Follow TCP Stream để kiểm tra framing thực tế.

