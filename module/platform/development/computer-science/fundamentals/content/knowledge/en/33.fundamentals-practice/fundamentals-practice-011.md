# Xây dựng ứng dụng máy khách, máy chủ với xử lý lỗi đầu vào và mạng

> **Chương:** Thực hành nền tảng  
> **Học phần:** COMPUTER_SCIENCE_FUNDAMENTALS  
> **Trọng tâm:** Kết hợp biểu diễn dữ liệu, logic kiểm tra điều kiện, thuật toán xử lý và giao tiếp mạng để xây dựng ứng dụng có thể vận hành khi dữ liệu không hợp lệ hoặc kết nối gặp sự cố.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt vai trò **máy khách (client)**, **máy chủ (server)**, giao thức HTTP và kết nối TCP.
2. Định nghĩa hợp đồng API gồm đường dẫn, phương thức, định dạng JSON, các ràng buộc dữ liệu và mã trạng thái HTTP.
3. Viết một chương trình máy chủ nhận yêu cầu, kiểm tra đầu vào, tính toán và trả phản hồi có cấu trúc.
4. Viết máy khách gửi yêu cầu, đặt thời gian chờ, phân biệt lỗi dữ liệu với lỗi mạng và xử lý phản hồi không như mong đợi.
5. Áp dụng giới hạn kích thước, thông báo lỗi an toàn, kiểm thử điều kiện biên và kiểm tra khi máy chủ không hoạt động.
6. Giải thích vì sao timeout, thử lại, lưu trạng thái và tính lũy đẳng ảnh hưởng đến độ tin cậy của ứng dụng phân tán.

**Sản phẩm:** một ứng dụng Python gồm hai chương trình độc lập: máy chủ HTTP nhận danh sách điểm, tính thống kê; máy khách dòng lệnh gửi danh sách điểm và hiển thị kết quả hoặc lỗi rõ ràng. Chỉ dùng **thư viện chuẩn Python 3.10+**.

## 1. Tình huống thực tế và phân rã bài toán

Một lớp học có ứng dụng đơn giản: người dùng nhập các điểm số, chương trình trả số lượng, tổng điểm, điểm thấp nhất, cao nhất và trung bình. Thay vì tính ngay trên giao diện, ta đặt logic tính ở máy chủ; máy khách chịu trách nhiệm thu thập dữ liệu và hiển thị kết quả.

**Ví dụ giao diện dòng lệnh:**

```text
> python client.py 80 90 100
Số lượng: 3
Tổng: 270
Thấp nhất: 80
Cao nhất: 100
Trung bình: 90.0
```

Các vấn đề mới xuất hiện ngay khi hai chương trình liên lạc qua mạng:

- Người dùng nhập `120` hoặc `"mười"` thì ai kiểm tra?
- Máy khách gửi JSON sai cú pháp hoặc sai cấu trúc thì máy chủ làm gì?
- Nếu máy chủ đang tắt, cổng sai hoặc kết nối mất giữa chừng thì máy khách báo gì?
- Nếu quá thời gian chờ, máy khách có biết yêu cầu đã được xử lý hay chưa?
- Nếu một yêu cầu dài hàng trăm MB được gửi đến, máy chủ có nên đọc hết vào RAM?
- Nếu máy chủ trả HTML, văn bản hỏng hoặc lỗi HTTP, máy khách có được giả sử đó là dữ liệu thành công?

Đây là bài thực hành về **hợp đồng dữ liệu, kiểm tra ở ranh giới tin cậy và xử lý lỗi**, chứ không chỉ về câu lệnh gửi yêu cầu HTTP.

### 1.1. Sơ đồ giao tiếp

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant C as Máy khách Python
    participant S as Máy chủ HTTP

    U->>C: Nhập điểm 80 90 100
    C->>C: Kiểm tra số lượng và phạm vi
    C->>S: POST /v1/analyze + JSON
    S->>S: Kiểm tra HTTP, JSON và quy tắc điểm
    S->>S: Tính count, total, min, max, average
    S-->>C: HTTP 200 + JSON kết quả
    C->>C: Kiểm tra phản hồi
    C-->>U: Hiển thị kết quả
```

Khi thành công, yêu cầu đi theo các tầng logic:

```text
Nhập từ bàn phím
    ↓
Kiểm tra ở máy khách
    ↓
Đối tượng Python → chuỗi JSON → byte UTF-8
    ↓
HTTP request truyền qua TCP đến 127.0.0.1:8000
    ↓
Máy chủ đọc byte → giải mã JSON → kiểm tra dữ liệu
    ↓
Thuật toán thống kê → JSON response
    ↓
Máy khách nhận, phân tích và hiển thị
```

Trên cùng máy tính, `127.0.0.1` là địa chỉ **loopback**. Máy khách và máy chủ vẫn là hai tiến trình độc lập giao tiếp bằng giao thức mạng, dù không cần Internet.

### 1.2. Phân biệt lớp vận chuyển và hợp đồng ứng dụng

| Thành phần | Vai trò | Ví dụ trong bài |
|---|---|---|
| TCP | Cung cấp luồng byte tin cậy, có thứ tự khi kết nối hoạt động | Kết nối tới cổng 8000 |
| HTTP | Định nghĩa phương thức, đường dẫn, header, trạng thái và phần thân | `POST /v1/analyze` |
| UTF-8 | Chuyển chuỗi văn bản thành byte | Phần thân JSON |
| JSON | Biểu diễn dữ liệu trao đổi có cấu trúc | `{"scores":[80,90,100]}` |
| Quy tắc nghiệp vụ | Quy định đầu vào hợp lệ và kết quả mong đợi | Điểm là số nguyên từ 0 đến 100 |
| Xử lý lỗi | Phân biệt lỗi phía người gửi, mạng và máy chủ | `422`, timeout, `500` |

**TCP không quy định ý nghĩa của các byte.** Đó là lý do hai phía cần thống nhất HTTP và JSON. Ngược lại, JSON hợp lệ về cú pháp chưa chắc là dữ liệu **hợp lệ về nghiệp vụ**.

## 2. Đặc tả hợp đồng API trước khi lập trình

Bản đầu không có tài khoản, không lưu điểm vào cơ sở dữ liệu và không chia sẻ dữ liệu qua nhiều thiết bị. Máy chủ chỉ nhận dữ liệu, tính thống kê và trả kết quả. Phạm vi rõ ràng giúp ta tập trung vào giao tiếp và xử lý lỗi.

### 2.1. Yêu cầu gửi thống kê

| Thuộc tính | Giá trị |
|---|---|
| Phương thức | `POST` |
| Đường dẫn | `/v1/analyze` |
| Header | `Content-Type: application/json`; yêu cầu có `Content-Length` |
| Mã hóa phần thân | JSON UTF-8 |
| Cấu trúc | Đối tượng có đúng một khóa `scores` |
| Giá trị `scores` | Mảng chứa **1 đến 1.000 số nguyên** |
| Mỗi điểm | Số nguyên từ 0 đến 100, bao gồm cả hai đầu |
| Kích thước phần thân | Tối đa **16 KiB** theo byte |
| Kết quả | Số lượng, tổng, nhỏ nhất, lớn nhất và trung bình |

Ví dụ HTTP rút gọn:

```http
POST /v1/analyze HTTP/1.1
Host: 127.0.0.1:8000
Content-Type: application/json
Content-Length: 22

{"scores":[80,90,100]}
```

Độ dài `Content-Length` tính bằng **số byte của phần thân**, không phải số ký tự Unicode. Giá trị này thường được thư viện HTTP của máy khách tính tự động; ví dụ trên minh họa cấu trúc thông điệp.

**Phản hồi thành công:**

```json
{
  "ok": true,
  "data": {
    "count": 3,
    "total": 270,
    "minimum": 80,
    "maximum": 100,
    "average": 90.0
  }
}
```

Với `scores=[0]`, kết quả là `count=1`, `total=0`, `minimum=0`, `maximum=0` và `average=0.0`. Mảng rỗng bị từ chối nên không xảy ra phép chia cho 0.

### 2.2. Quy tắc lỗi của API

Máy chủ trả cùng một cấu trúc lỗi cho các trường hợp được xử lý:

```json
{
  "ok": false,
  "error": {
    "code": "INVALID_SCORES",
    "message": "scores phải là mảng 1..1000 số nguyên từ 0 đến 100"
  }
}
```

| Mã HTTP | Khi nào dùng trong bài | Mã lỗi minh họa |
|---|---|---|
| `200 OK` | Đầu vào hợp lệ, đã tính xong | Không có lỗi |
| `400 Bad Request` | `Content-Length` sai hoặc phần thân không phải JSON UTF-8 hợp lệ | `BAD_REQUEST`, `INVALID_JSON` |
| `404 Not Found` | Đường dẫn không tồn tại | `NOT_FOUND` |
| `408 Request Timeout` | Quá thời gian đọc thân yêu cầu | `READ_TIMEOUT` |
| `411 Length Required` | Thiếu `Content-Length` | `LENGTH_REQUIRED` |
| `413 Content Too Large` | Phần thân quá 16 KiB | `BODY_TOO_LARGE` |
| `415 Unsupported Media Type` | `Content-Type` không phải `application/json` | `UNSUPPORTED_MEDIA_TYPE` |
| `422 Unprocessable Content` | JSON đúng cú pháp nhưng vi phạm cấu trúc hoặc quy tắc điểm | `INVALID_SCORES` |
| `500 Internal Server Error` | Lỗi bất ngờ trong quá trình xử lý phía máy chủ | `INTERNAL_ERROR` |

HTTP `4xx` thường phản ánh yêu cầu không đáp ứng hợp đồng; `5xx` biểu thị phía máy chủ không xử lý thành công. **Lỗi kết nối hoặc timeout ở máy khách có thể không kèm bất kỳ mã HTTP nào** vì máy khách chưa nhận được phản hồi HTTP hoàn chỉnh.

### 2.3. Các bất biến và tiêu chí chấp nhận

Trong lời giải minh họa, mọi phản hồi `200` phải thỏa:

\[
\text{count}=\lvert scores\rvert,\quad
\text{total}=\sum scores,
\]

\[
\text{minimum}\le \text{average}\le\text{maximum},
\qquad 0\le \text{minimum}\le\text{maximum}\le100.
\]

Mọi đầu vào được máy chủ chấp nhận có từ 1 đến 1.000 điểm nguyên hợp lệ; `total` có giá trị từ 0 đến 100.000. Do có giới hạn này, thuật toán `O(n)` và bộ nhớ cho phần dữ liệu đầu vào cũng có giới hạn rõ ràng.

Khi đầu vào không hợp lệ, máy chủ **không tính kết quả từ một phần dữ liệu** rồi trả `200`; nó trả lỗi mô tả điều kiện bị vi phạm. Điều này giúp máy khách biết khi nào kết quả đáng tin cậy.

## 3. Cài đặt máy chủ HTTP

Tạo tệp `server.py` ở một thư mục thực hành riêng khi chạy ví dụ. Toàn bộ mã dưới đây có thể chạy bằng Python 3.10+ và chỉ dùng thư viện chuẩn.

```python
# server.py
import json
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HOST = "127.0.0.1"
PORT = 8000
MAX_BODY = 16 * 1024       # 16 KiB, tính theo byte
MAX_SCORES = 1000
READ_TIMEOUT = 5.0         # giây


def analyze(payload: object) -> dict:
    """Kiểm tra dữ liệu nghiệp vụ và tính thống kê."""
    if not isinstance(payload, dict) or set(payload) != {"scores"}:
        raise ValueError("Yêu cầu phải là object có đúng khóa scores")

    scores = payload["scores"]
    if not isinstance(scores, list) or not (1 <= len(scores) <= MAX_SCORES):
        raise ValueError("scores phải chứa từ 1 đến 1000 phần tử")

    for index, value in enumerate(scores):
        # bool là lớp con của int trong Python, nên cần so kiểu chính xác.
        if type(value) is not int or not (0 <= value <= 100):
            raise ValueError(
                f"scores[{index}] phải là số nguyên từ 0 đến 100"
            )

    total = sum(scores)
    return {
        "count": len(scores),
        "total": total,
        "minimum": min(scores),
        "maximum": max(scores),
        "average": total / len(scores),
    }


class Handler(BaseHTTPRequestHandler):
    # HTTP/1.0 đóng kết nối sau mỗi phản hồi trong ví dụ này.
    protocol_version = "HTTP/1.0"

    def send_json(self, status: int, payload: dict) -> None:
        raw = json.dumps(
            payload, ensure_ascii=False, separators=(",", ":")
        ).encode("utf-8")

        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def send_problem(
        self, status: int, code: str, message: str
    ) -> None:
        self.send_json(
            status,
            {"ok": False, "error": {"code": code, "message": message}},
        )

    def do_GET(self) -> None:
        if self.path == "/health":
            self.send_json(200, {"ok": True})
        else:
            self.send_problem(404, "NOT_FOUND", "Không có đường dẫn này")

    def do_POST(self) -> None:
        try:
            self.handle_analyze()
        except (BrokenPipeError, ConnectionResetError):
            # Máy khách có thể đóng kết nối trước khi nhận phản hồi.
            self.log_message("Máy khách đã ngắt kết nối")
        except Exception:
            # Không đưa chi tiết lỗi nội bộ hoặc traceback vào JSON.
            self.log_error("Lỗi bất ngờ khi xử lý yêu cầu")
            try:
                self.send_problem(
                    500, "INTERNAL_ERROR", "Không thể xử lý yêu cầu"
                )
            except (BrokenPipeError, ConnectionResetError, OSError):
                pass

    def handle_analyze(self) -> None:
        if self.path != "/v1/analyze":
            self.send_problem(404, "NOT_FOUND", "Không có đường dẫn này")
            return

        media_type = (
            self.headers.get("Content-Type", "")
            .split(";", 1)[0].strip().lower()
        )
        if media_type != "application/json":
            self.send_problem(
                415, "UNSUPPORTED_MEDIA_TYPE",
                "Chỉ nhận application/json",
            )
            return

        header = self.headers.get("Content-Length")
        if header is None:
            self.send_problem(
                411, "LENGTH_REQUIRED", "Thiếu Content-Length"
            )
            return

        try:
            length = int(header)
        except ValueError:
            self.send_problem(
                400, "BAD_REQUEST", "Content-Length không hợp lệ"
            )
            return

        if length < 0:
            self.send_problem(
                400, "BAD_REQUEST", "Content-Length không hợp lệ"
            )
            return
        if length > MAX_BODY:
            self.send_problem(
                413, "BODY_TOO_LARGE", "Phần thân vượt 16 KiB"
            )
            return

        self.connection.settimeout(READ_TIMEOUT)
        try:
            raw = self.rfile.read(length)
        except socket.timeout:
            self.send_problem(
                408, "READ_TIMEOUT", "Đọc yêu cầu quá thời gian"
            )
            return

        if len(raw) != length:
            self.send_problem(
                400, "BAD_REQUEST", "Đã nhận thiếu dữ liệu"
            )
            return

        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self.send_problem(
                400, "INVALID_JSON", "Phần thân phải là JSON UTF-8"
            )
            return

        try:
            result = analyze(payload)
        except ValueError as exc:
            self.send_problem(422, "INVALID_SCORES", str(exc))
            return

        self.send_json(200, {"ok": True, "data": result})


if __name__ == "__main__":
    with ThreadingHTTPServer((HOST, PORT), Handler) as server:
        print(f"Máy chủ đang nghe tại http://{HOST}:{PORT}")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\nĐã dừng máy chủ.")
```

### 3.1. Vì sao phải kiểm tra ở máy chủ?

Máy khách có thể là chương trình khác, phiên bản lỗi hoặc một công cụ gửi HTTP trực tiếp. Do đó, kiểm tra trên giao diện **không phải ranh giới tin cậy**. Máy chủ luôn phải tự xác minh:

- Đường dẫn và phương thức có đúng API đã công bố không?
- Kiểu nội dung có phải JSON không và kích thước yêu cầu có nằm trong giới hạn?
- JSON có đúng cấu trúc `{"scores":[...]}` không?
- Mỗi giá trị có thật sự là số nguyên trong phạm vi cho phép không?

Trong Python, `isinstance(True, int)` trả `True`, nên kiểm tra `type(value) is int` ngăn chuỗi JSON `true` bị hiểu là điểm 1. Tương tự, JSON `90.0` là số thực, không được chấp nhận theo hợp đồng này, dù giá trị toán học bằng 90.

### 3.2. Vì sao cần giới hạn phần thân?

Nếu cứ gọi `read()` mà không giới hạn, một yêu cầu quá lớn có thể chiếm nhiều bộ nhớ và tài nguyên xử lý. Ở ví dụ này, máy chủ:

1. Bắt buộc `Content-Length`.
2. Từ chối ngay nếu giá trị lớn hơn 16 KiB.
3. Chỉ đọc số byte đã khai báo.
4. Đặt timeout để tránh chờ vô hạn khi bên gửi không truyền đủ byte.
5. Kiểm tra tiếp giới hạn số lượng phần tử và khoảng giá trị nghiệp vụ.

**Lưu ý phạm vi:** `http.server` là công cụ phù hợp cho học tập và thử nghiệm cục bộ; nó không tự cung cấp đầy đủ các lớp bảo vệ, xác thực, TLS, giám sát và vận hành của một dịch vụ công khai. Ví dụ chỉ lắng nghe `127.0.0.1`, không mở máy chủ ra Internet.

### 3.3. Vì sao cần `Content-Length` của phản hồi?

HTTP truyền **byte**, không truyền “một đối tượng Python”. Nếu máy khách đọc phản hồi HTTP, nó cần biết ranh giới phần thân. Trong ví dụ, máy chủ gửi `Content-Length` bằng đúng số byte JSON sau khi mã hóa UTF-8. Việc tính theo byte cũng tránh nhầm lẫn khi thông báo lỗi chứa tiếng Việt có dấu.

### 3.4. Vì sao phân biệt lỗi dự kiến và lỗi nội bộ?

Lỗi như `scores[2]=120` là dữ liệu từ người gửi, nên phản hồi `422` nêu rõ vị trí sai. Một ngoại lệ bất ngờ trong mã phía máy chủ thuộc nhóm `500`. Không nên gửi traceback hoặc thông tin nội bộ cho máy khách. Việc phát hiện lỗi và trả mã phù hợp giúp ứng dụng bên gửi quyết định nên sửa dữ liệu, chờ hay báo sự cố.

## 4. Cài đặt máy khách có xử lý lỗi

Tạo tệp `client.py` cùng thư mục. Chương trình nhận điểm trên dòng lệnh, kiểm tra sơ bộ, gửi JSON qua HTTP, đặt timeout và phân loại phản hồi.

```python
# client.py
import argparse
import json
import sys
from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

DEFAULT_URL = "http://127.0.0.1:8000/v1/analyze"
MAX_RESPONSE = 64 * 1024
TIMEOUT = 3.0


def read_json_limited(response):
    raw = response.read(MAX_RESPONSE + 1)
    if len(raw) > MAX_RESPONSE:
        raise ValueError("Phản hồi vượt giới hạn")
    return json.loads(raw.decode("utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Gửi điểm đến dịch vụ thống kê"
    )
    parser.add_argument(
        "scores", type=int, nargs="+",
        help="Danh sách điểm nguyên từ 0 đến 100",
    )
    parser.add_argument("--url", default=DEFAULT_URL)
    args = parser.parse_args()

    if len(args.scores) > 1000 or any(
        not 0 <= score <= 100 for score in args.scores
    ):
        parser.error("Nhập 1..1000 điểm nguyên trong khoảng 0..100")

    body = json.dumps({"scores": args.scores}).encode("utf-8")
    request = Request(
        args.url,
        data=body,
        headers={
            "Content-Type": "application/json; charset=utf-8",
            "Accept": "application/json",
        },
        method="POST",
    )

    try:
        with urlopen(request, timeout=TIMEOUT) as response:
            payload = read_json_limited(response)
    except HTTPError as exc:
        # HTTPError là một loại URLError, nên phải bắt trước.
        try:
            error_payload = read_json_limited(exc)
            if not isinstance(error_payload, dict):
                error_payload = {}
            details = error_payload.get("error", {})
            if not isinstance(details, dict):
                details = {}
            message = details.get("message", "Máy chủ từ chối yêu cầu")
            code = details.get("code", "HTTP_ERROR")
        except (ValueError, UnicodeDecodeError, OSError):
            code = "HTTP_ERROR"
            message = "Không đọc được thông báo lỗi từ máy chủ"

        print(
            f"Lỗi HTTP {exc.code} ({code}): {message}",
            file=sys.stderr,
        )
        return 2
    except (URLError, TimeoutError, ConnectionError, HTTPException) as exc:
        print(f"Lỗi mạng hoặc quá thời gian chờ: {exc}", file=sys.stderr)
        return 3
    except (ValueError, UnicodeDecodeError) as exc:
        print(f"Phản hồi máy chủ không hợp lệ: {exc}", file=sys.stderr)
        return 4

    if (
        not isinstance(payload, dict)
        or payload.get("ok") is not True
        or not isinstance(payload.get("data"), dict)
    ):
        print("Phản hồi thành công sai cấu trúc", file=sys.stderr)
        return 4

    data = payload["data"]
    required = {"count", "total", "minimum", "maximum", "average"}
    if not required.issubset(data):
        print("Phản hồi thiếu trường thống kê", file=sys.stderr)
        return 4

    print(f"Số lượng: {data['count']}")
    print(f"Tổng: {data['total']}")
    print(f"Thấp nhất: {data['minimum']}")
    print(f"Cao nhất: {data['maximum']}")
    print(f"Trung bình: {data['average']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

Chương trình máy khách dùng các mã thoát để phân biệt trạng thái:

| Mã thoát | Ý nghĩa |
|---:|---|
| 0 | Nhận kết quả thành công và đã hiển thị |
| 2 | Máy chủ trả lỗi HTTP; `argparse` cũng dùng mã 2 cho lỗi đối số dòng lệnh |
| 3 | Không kết nối được, mất kết nối hoặc quá thời gian chờ |
| 4 | Phản hồi thành công có JSON hỏng, vượt giới hạn hoặc thiếu cấu trúc yêu cầu |

Khi đối số dòng lệnh không phải số nguyên, `argparse` tự đưa ra thông báo lỗi và kết thúc trước khi gửi yêu cầu. Khi điểm nằm ngoài `0..100`, kiểm tra sơ bộ cũng từ chối ngay. **Tuy nhiên máy chủ vẫn kiểm tra đầy đủ** vì dữ liệu mạng không thể được tin cậy chỉ dựa trên kiểm tra ở một máy khách.

### 4.1. Phân biệt các loại lỗi khi gửi yêu cầu

**Lỗi đầu vào:** như `"abc"` hoặc `101`, người dùng có thể sửa trước khi gửi.

**Lỗi HTTP có phản hồi:** máy khách kết nối được và nhận mã `400`, `422` hoặc `500`. Thư viện `urllib.request` phát sinh `HTTPError` với mã HTTP. Máy khách đọc thông báo lỗi JSON nếu có.

**Lỗi mạng:** máy chủ tắt, không có tiến trình nghe cổng, mất kết nối, sai địa chỉ hoặc sự cố DNS. Thường được biểu diễn bằng `URLError`, `TimeoutError`, `ConnectionError` hoặc ngoại lệ giao thức `HTTPException` (chẳng hạn phản hồi bị cắt giữa chừng). Máy khách có thể **không nhận được phản hồi HTTP hoàn chỉnh nào**.

**Phản hồi sai cấu trúc:** yêu cầu đã gửi được nhưng máy chủ hoặc một thành phần trung gian trả dữ liệu không đúng hợp đồng. Máy khách không nên dùng các khóa trong JSON khi chưa kiểm tra tối thiểu sự tồn tại và kiểu dữ liệu mong đợi.

Đoạn mã minh họa đã kiểm tra các khóa thống kê trước khi hiển thị. Trong ứng dụng thực, có thể tiến thêm một bước: kiểm tra chính xác kiểu số, miền giá trị, quan hệ giữa các thống kê và `Content-Type` phản hồi để chống dữ liệu sai từ dịch vụ phụ thuộc.

## 5. Chạy ứng dụng từng bước

### 5.1. Chuẩn bị

Cần Python 3.10 trở lên trên máy có thể mở hai cửa sổ terminal. Tạo hai tệp `server.py` và `client.py` từ các khối mã tương ứng ở mục 3 và 4. Không cần cài gói Python từ bên ngoài.

**Terminal A — chạy máy chủ:**

```bash
python server.py
```

Dòng hiển thị dự kiến:

```text
Máy chủ đang nghe tại http://127.0.0.1:8000
```

**Terminal B — gửi yêu cầu:**

```bash
python client.py 80 90 100
```

Kết quả dự kiến:

```text
Số lượng: 3
Tổng: 270
Thấp nhất: 80
Cao nhất: 100
Trung bình: 90.0
```

Kiểm tra endpoint sức khỏe bằng trình duyệt tại địa chỉ `http://127.0.0.1:8000/health`. Kết quả JSON dự kiến là `{"ok":true}`.

### 5.2. Kiểm tra từ phía máy khách

**Nhập số ngoài phạm vi:**

```bash
python client.py 80 105
```

Máy khách sẽ báo lỗi đối số vì 105 vượt giới hạn, không gửi yêu cầu mạng.

**Thử sai cổng để mô phỏng không kết nối được:**

```bash
python client.py --url http://127.0.0.1:9999/v1/analyze 80 90
```

Nếu không có dịch vụ nào nghe ở cổng 9999, máy khách báo lỗi kết nối và trả mã thoát 3. Đây là **kịch bản có điều kiện**, không bảo đảm cổng 9999 luôn đóng trên mọi máy.

**Mô phỏng máy chủ ngừng hoạt động:** dừng Terminal A bằng `Ctrl+C`, sau đó chạy lại máy khách với địa chỉ mặc định. Máy khách phải hiển thị thông báo lỗi mạng; không được giả vờ rằng tổng điểm đã được tính ở máy chủ.

### 5.3. Kiểm tra trực tiếp API

Để kiểm tra máy chủ độc lập với `client.py`, có thể dùng một công cụ gửi HTTP như `curl` hoặc trình kiểm thử API.

Ví dụ trong terminal Bash:

```bash
curl -i -X POST http://127.0.0.1:8000/v1/analyze \
  -H 'Content-Type: application/json' \
  --data '{"scores":[80,90,100]}'
```

Công cụ sẽ hiển thị mã `200` và JSON thống kê. Với Windows PowerShell, cú pháp trích dẫn và cách gọi `curl.exe` có thể khác; cần điều chỉnh dấu nháy cho shell đang sử dụng.

Gửi `{"scores":[80,true]}` hoặc `{"scores":[101]}` với header JSON hợp lệ phải tạo phản hồi `422`. Gửi văn bản không phải JSON phải tạo `400`. Gửi `Content-Type: text/plain` phải tạo `415`. Những ca này chứng minh việc kiểm tra ở **máy chủ** hoạt động ngay cả khi không thông qua máy khách mẫu.

## 6. Thiết kế bộ kiểm thử có chủ đích

### 6.1. Ma trận kiểm thử hợp đồng

| Mã | Tình huống | Dự kiến |
|---|---|---|
| T01 | `{"scores":[80,90,100]}` | `200`; tổng 270, trung bình 90.0 |
| T02 | `{"scores":[0]}` | `200`; mọi chỉ số thống kê là 0, count=1 |
| T03 | `{"scores":[100,100]}` | `200`; min=max=average=100 |
| T04 | `{"scores":[]}` | `422 INVALID_SCORES` |
| T05 | `{"scores":[101]}` | `422 INVALID_SCORES` |
| T06 | `{"scores":[-1]}` | `422 INVALID_SCORES` |
| T07 | `{"scores":[true]}` | `422 INVALID_SCORES`; Boolean không phải điểm |
| T08 | `{"scores":[90.0]}` | `422 INVALID_SCORES`; yêu cầu số nguyên |
| T09 | `{"scores":"90"}` | `422 INVALID_SCORES`; sai kiểu |
| T10 | `{"scores":[70],"other":1}` | `422 INVALID_SCORES`; sai cấu trúc |
| T11 | Phần thân `{"scores":[` | `400 INVALID_JSON` |
| T12 | `Content-Type: text/plain` | `415 UNSUPPORTED_MEDIA_TYPE` |
| T13 | Phần thân vượt 16 KiB theo `Content-Length` | `413 BODY_TOO_LARGE` |
| T14 | Thiếu `Content-Length` khi gửi POST | `411 LENGTH_REQUIRED` |
| T15 | `POST /v1/unknown` | `404 NOT_FOUND` |
| T16 | `GET /health` | `200`; `{"ok":true}` |
| T17 | Máy chủ tắt, không có dịch vụ tại địa chỉ đích | Máy khách báo lỗi mạng, mã thoát 3 |
| T18 | Máy chủ chấp nhận kết nối nhưng không trả phản hồi trong 3 giây | Máy khách báo timeout, mã thoát 3 |
| T19 | Máy chủ thử nghiệm trả JSON sai cú pháp với mã `200` | Máy khách báo phản hồi không hợp lệ, mã thoát 4 |
| T20 | Máy chủ thử nghiệm trả JSON thiếu trường `average` với mã `200` | Máy khách báo thiếu trường, mã thoát 4 |

Các ca T18–T20 cần **máy chủ thử nghiệm hoặc bộ giả lập phản hồi**. Không thể bảo đảm tạo ra chúng chỉ bằng cách chạy chương trình máy chủ bình thường trong bài.

### 6.2. Bất biến cần kiểm tra ở kết quả thành công

Với mọi mảng điểm được chấp nhận:

\[
1\le count\le1000,\quad
0\le total\le100\cdot count,
\]

\[
minimum\le average\le maximum,\quad
average=\frac{total}{count}.
\]

Có thể đối chiếu thống kê với phép tính trực tiếp của Python cho đầu vào nhỏ:

```python
def reference(scores: list[int]) -> dict:
    return {
        "count": len(scores),
        "total": sum(scores),
        "minimum": min(scores),
        "maximum": max(scores),
        "average": sum(scores) / len(scores),
    }
```

Hàm tham chiếu chỉ được gọi khi dữ liệu đã bảo đảm không rỗng và mọi phần tử hợp lệ. Kiểm thử nên so sánh tất cả trường của phản hồi với kết quả này. Với giá trị trung bình dạng số thực trong hệ thống phức tạp, nên xác định quy tắc làm tròn hoặc sai số cho phép; ở ví dụ này cả hai phía tính trực tiếp cùng biểu thức Python.

### 6.3. Kiểm thử mạng khác kiểm thử thuật toán

Một kết quả thống kê đúng không chứng minh hệ thống hoạt động đúng khi mạng có sự cố. Bộ kiểm thử cần phân biệt:

- **Đúng dữ liệu:** giá trị tính ra chính xác khi nhận đầu vào hợp lệ.
- **Đúng hợp đồng:** trạng thái, header và hình dạng JSON đúng như tài liệu.
- **Đúng khi lỗi:** không dùng kết quả giả, không đọc phản hồi hỏng như kết quả thành công và không chờ vô hạn.
- **Giới hạn tài nguyên:** dữ liệu dài hơn giới hạn bị từ chối trước khi xử lý nghiệp vụ.
- **Tính tương thích:** máy khách và máy chủ cùng phiên bản hợp đồng `/v1`.

Có thể sử dụng các thư viện hoặc công cụ kiểm thử tự động trong dự án thật, nhưng cần duy trì bài kiểm thử độc lập cho **mỗi phía** và vài bài kiểm thử tích hợp cả hai chương trình.

## 7. Hiểu lỗi mạng và chính sách thử lại

### 7.1. Timeout không cho biết chắc máy chủ có xử lý hay chưa

Giả sử máy khách gửi yêu cầu, máy chủ tính xong nhưng kết nối bị ngắt trước khi phản hồi đến. Máy khách thấy timeout; nó **không thể suy ra** yêu cầu chắc chắn chưa được thực thi.

```mermaid
sequenceDiagram
    participant C as Máy khách
    participant S as Máy chủ
    C->>S: POST yêu cầu
    S->>S: Xử lý xong
    S--xC: Phản hồi bị mất / kết nối ngắt
    Note over C: Timeout: chưa biết kết quả phía máy chủ
```

Đối với dịch vụ tính thống kê **không thay đổi trạng thái**, gửi lại cùng dữ liệu có thể tính ra cùng kết quả và không nhân đôi một thao tác ghi. Tuy nhiên, nếu dịch vụ được mở rộng thành “lưu điểm”, “tạo hóa đơn” hoặc “chuyển tiền”, gửi lại sau timeout có thể tạo tác động lặp.

**Tính lũy đẳng (idempotency)** nghĩa là thực hiện cùng một yêu cầu nhiều lần có cùng hiệu ứng trạng thái như thực hiện một lần. Tính chất này cần xem theo **ngữ nghĩa thao tác**, không chỉ theo tên phương thức HTTP.

Trong ứng dụng minh họa, máy khách **không tự động thử lại**; đây là lựa chọn giúp người học quan sát lỗi mạng riêng. Khi bổ sung thử lại trong tương lai, cần xác định yêu cầu nào an toàn để thử lại, giới hạn số lần, áp dụng thời gian chờ tăng dần và tránh gây tải lớn cho máy chủ.

### 7.2. Chọn timeout thế nào?

- Timeout quá ngắn khiến yêu cầu hợp lệ trên mạng chậm dễ bị coi là thất bại.
- Timeout quá dài khiến người dùng phải đợi lâu khi dịch vụ không phản hồi.
- Timeout cần căn cứ độ trễ thực tế, khối lượng dữ liệu, trải nghiệm người dùng và cam kết của dịch vụ.

Ví dụ dùng `TIMEOUT=3.0` giây ở máy khách và `READ_TIMEOUT=5.0` giây cho giai đoạn máy chủ chờ thân yêu cầu. Các giá trị là **tham số minh họa**, không phải cấu hình tối ưu cho mọi ứng dụng.

Lưu ý: tham số `timeout` của `urlopen` bảo vệ các thao tác chờ socket, không phải trong mọi trường hợp là một **hạn chót tổng duy nhất** cho toàn bộ yêu cầu, từ kết nối tới đọc xong phản hồi. Nếu có yêu cầu nghiêm ngặt về thời gian toàn tác vụ, cần cơ chế deadline thích hợp.

### 7.3. Không phải lỗi nào cũng nên thử lại

| Kết quả | Cách xử lý thường hợp lý |
|---|---|
| `422`: điểm ngoài phạm vi | Sửa dữ liệu; gửi lại y nguyên không giải quyết được |
| `400`: JSON hỏng | Sửa định dạng; không lặp lại vô ích |
| `401/403` nếu có xác thực ở phiên bản sau | Kiểm tra quyền truy cập; không gửi lại vô hạn |
| `429` nếu máy chủ áp dụng giới hạn tốc độ | Tôn trọng thời gian chờ/thông tin `Retry-After` nếu có |
| `500/503` | Có thể thử lại có giới hạn nếu thao tác an toàn và dịch vụ cho phép |
| Timeout/mất kết nối | Phải xét liệu thao tác có thể đã được thực hiện, trước khi thử lại |

Sự khác biệt giữa **lỗi dữ liệu**, **lỗi máy chủ** và **lỗi mạng** quyết định hành động tiếp theo. Trộn mọi lỗi thành “Có lỗi xảy ra” khiến cả người dùng lẫn hệ thống giám sát khó xử lý.

## 8. Giới hạn của ứng dụng minh họa và hướng nâng cấp

Bản thực hành dùng một kết nối HTTP cục bộ và một phép tính không lưu trạng thái. Nó đủ để làm rõ ranh giới giữa hai tiến trình, nhưng chưa phải nền tảng dịch vụ hoàn chỉnh.

| Khía cạnh | Bản thực hành | Nếu chuyển thành dịch vụ thực tế |
|---|---|---|
| Mạng | HTTP qua loopback | HTTPS/TLS, cấu hình địa chỉ và cổng phù hợp |
| Xác thực | Chưa có | Xác thực và phân quyền cho dữ liệu nhạy cảm |
| Lưu trữ | Không ghi dữ liệu | Cơ sở dữ liệu, giao dịch và chính sách sao lưu |
| Quy mô | Giới hạn 1.000 điểm/yêu cầu | Hàng đợi, phân trang/lô, kiểm soát tải |
| Tính đồng thời | `ThreadingHTTPServer` cho nhiều kết nối | Kiểm soát số kết nối, giới hạn tài nguyên, quản lý luồng |
| Lỗi | Mã HTTP + JSON cấu trúc đơn giản | Log có mã truy vết, đo lường và cảnh báo |
| Hợp đồng | `/v1/analyze` | Quản lý phiên bản, tài liệu API và kiểm thử tương thích |
| An toàn đầu vào | Giới hạn body và quy tắc điểm | Bảo vệ thêm ở proxy, giới hạn tốc độ và kiểm soát abuse |

Có một số tình huống triển khai cần xử lý kỹ hơn: HTTP/1.1 giữ kết nối, truyền phần thân theo từng khối (*chunked transfer*), yêu cầu song song, mạng chậm và quá trình máy chủ dừng đột ngột. Mã trong bài cố ý dùng HTTP/1.0, bắt buộc `Content-Length` và chỉ mở loopback để tập trung vào hợp đồng dữ liệu và những lỗi phổ biến nhất.

**Liên hệ cấu trúc dữ liệu và độ phức tạp:** hàm `analyze` duyệt danh sách nhiều lượt qua `sum`, `min`, `max`; tổng thời gian vẫn là `O(n)`, với `n` là số điểm, và bộ nhớ bổ sung cho phần tính toán thống kê là `O(1)` nếu không tính danh sách đã phân tích từ JSON. Việc nhận JSON cần bộ nhớ `O(n)` theo số phần tử và bị giới hạn bởi `MAX_BODY`. Khi cần xử lý luồng dữ liệu cực lớn, có thể cập nhật tổng, cực trị và số lượng trong **một lượt**, nhưng định dạng, cách phân mảnh dữ liệu và giới hạn tài nguyên vẫn phải được thiết kế rõ.

## 9. Bài thực hành tự làm

### Bài A — Thêm phép tính và kiểm tra đầu vào

Bổ sung trường `passing_count` là số điểm **lớn hơn hoặc bằng 50**. Hãy cập nhật:

1. Hợp đồng phản hồi thành công.
2. Hàm `analyze` và điều kiện bất biến của kết quả.
3. Kiểm tra phía máy khách nếu cần.
4. Ít nhất năm ca thử, bao gồm `0`, `49`, `50` và `100`.

**Gợi ý bất biến:** `0 ≤ passing_count ≤ count`. Với `scores=[49,50,100]`, `passing_count=2`.

### Bài B — Phản hồi dữ liệu đầu vào sai

Dùng công cụ gửi HTTP trực tiếp để kiểm tra máy chủ với các JSON:

```json
{"scores":[90,"80"]}
```

```json
{"scores":[true,75]}
```

```json
{"scores":[80],"note":"hello"}
```

Hãy ghi lại mã HTTP, mã lỗi JSON và nguyên nhân. Giải thích vì sao không thể chỉ kiểm tra đầu vào trên máy khách.

### Bài C — Lỗi mạng và thử lại có giới hạn

Sửa máy khách theo yêu cầu mới: nếu gặp **lỗi kết nối tạm thời hoặc timeout**, được thử lại tối đa hai lần sau lần gửi đầu tiên. Chờ lần lượt một khoảng ngắn trước khi thử lại, đồng thời ghi ra số lần thử. Không thử lại lỗi `400` hoặc `422`.

Trước khi lập trình, hãy trả lời:

- Vì sao việc thử lại tương đối an toàn với endpoint thống kê hiện tại?
- Nếu cùng endpoint lưu điểm vào cơ sở dữ liệu, cần bổ sung gì để tránh ghi trùng?
- Làm thế nào bảo đảm người dùng không phải chờ vô hạn?
- Cần kiểm thử kịch bản máy chủ xử lý xong nhưng phản hồi bị mất như thế nào?

### Bài D — Thiết kế chức năng có lưu trạng thái

Giả sử chuyển thành API `POST /v1/submissions` để **lưu một lần nộp điểm**. Hãy đề xuất cấu trúc bản ghi, mã định danh, cơ chế xác nhận lưu thành công và cách xử lý yêu cầu trùng lặp sau timeout. Phân biệt rõ:

- Bản ghi trong bộ nhớ và bản ghi đã lưu bền vững;
- Máy khách thấy timeout và máy chủ đã lưu thành công;
- Người dùng chủ động tạo một lần nộp mới và máy khách tự gửi lại cùng yêu cầu do mạng lỗi.

Đây là bước chuyển từ dịch vụ **không trạng thái** sang dịch vụ có cơ sở dữ liệu, giao dịch và yêu cầu về tính nhất quán.

### Tiêu chí tự đánh giá

| Tiêu chí | Đạt khi |
|---|---|
| Hợp đồng API | Có phương thức, đường dẫn, JSON, giới hạn và mã lỗi rõ |
| Máy chủ | Không tin đầu vào, kiểm tra kiểu và số lượng, luôn trả lỗi có cấu trúc cho trường hợp dự kiến |
| Máy khách | Kiểm tra đầu vào, đặt timeout, phân biệt lỗi HTTP với lỗi mạng |
| Tính đúng | Có kiểm thử min, max, tổng, trung bình và điều kiện biên |
| Tài nguyên | Có giới hạn phần thân và phản hồi để tránh đọc vô hạn |
| Độ tin cậy | Giải thích đúng ý nghĩa timeout và nguy cơ khi thử lại yêu cầu có tác động phụ |
| Tích hợp | Biết chạy độc lập hai tiến trình và kiểm tra lúc máy chủ tắt |

## 10. Các lỗi tư duy thường gặp

- **Cho rằng kết nối TCP đồng nghĩa dữ liệu đã hợp lệ.** TCP truyền byte; hợp đồng JSON và nghiệp vụ phải kiểm tra riêng.
- **Chỉ kiểm tra ở máy khách.** Bất kỳ bên gửi nào cũng có thể gửi yêu cầu trực tiếp tới API.
- **Chỉ bắt lỗi JSON sai cú pháp.** `{"scores":[true]}` là JSON đúng cú pháp nhưng sai quy tắc điểm.
- **Quên giới hạn kích thước.** Một phần thân rất lớn có thể làm cạn bộ nhớ hoặc thời gian xử lý.
- **Bỏ qua timeout.** Máy khách có thể mắc kẹt khi đầu bên kia không phản hồi.
- **Coi timeout là “máy chủ chưa làm gì”.** Yêu cầu có thể đã được xử lý và phản hồi bị mất.
- **Gửi lại mọi yêu cầu một cách tự động.** Hành động ghi dữ liệu có thể xảy ra nhiều lần nếu không có cơ chế chống trùng.
- **Nhầm số ký tự với số byte.** `Content-Length` phản ánh byte được truyền, đặc biệt quan trọng với UTF-8.
- **Trả lỗi nội bộ thô cho người dùng.** Traceback có thể lộ thông tin không cần thiết; mã lỗi công khai nên ổn định và dễ xử lý.

## Kết luận thực hành

Một ứng dụng máy khách – máy chủ có chất lượng cần hơn một phép tính đúng: hai phía phải thống nhất hợp đồng dữ liệu, kiểm tra dữ liệu qua ranh giới mạng, biểu diễn lỗi chính xác và biết điều gì **chưa chắc xảy ra** khi kết nối thất bại. Bài thực hành đã kết nối biểu diễn byte/JSON, giao thức TCP/HTTP, logic kiểm tra, thuật toán tuyến tính, giới hạn tài nguyên và các tình huống lỗi thực tế trong cùng một chương trình.

Từ nền tảng này, bạn có thể tiến tới các ứng dụng nhiều người dùng, có cơ sở dữ liệu và yêu cầu tin cậy cao hơn, nơi những câu hỏi về tính lũy đẳng, giao dịch, trạng thái và xử lý đồng thời trở thành một phần quan trọng của thiết kế.
