# Chạy DAST không xác thực và so sánh với DAST có xác thực

## 1. Vì sao hai lượt DAST trên cùng ứng dụng có thể cho kết quả rất khác?

Trong **DevSecOps**, một scanner DAST như **OWASP ZAP** quan sát hoặc gửi những HTTP requests tới **ứng dụng đang chạy**; kết quả phụ thuộc vào những route, phương thức, phiên đăng nhập và trạng thái nghiệp vụ mà quá trình kiểm thử thật sự chạm tới. Nếu quét **không xác thực**, scanner có thể chỉ thấy trang công khai, màn hình đăng nhập và response `401 Unauthorized`/`302 Redirect`. Sau khi có **tài khoản test hợp lệ**, nó có thể nhìn thấy những response của `/api/me`, `/api/orders` và các hành vi chỉ dành cho một vai trò.

Điều quan trọng không phải nói rằng **quét có xác thực luôn tìm thấy nhiều lỗ hổng hơn**: một số vấn đề ở trang công khai chỉ xuất hiện khi chưa đăng nhập, còn DAST có xác thực bị cấu hình sai có thể không truy cập được nội dung riêng tư. **Hai lượt quét cung cấp những vùng quan sát khác nhau**; chỉ khi biết target, actor, route, phương thức, response oracle và mức bao phủ mới có thể so sánh.

Bài **“Chạy DAST không xác thực và so sánh với DAST có xác thực”** thuộc chương **Bài thực hành** của mô-đun **DEVSECOPS_SAST_DAST**. Mô-đun hướng đến việc phân biệt **SAST** với **DAST**, xác minh findings và kết hợp **Semgrep, CodeQL, OWASP ZAP** với **CI/CD**. Bài hướng dẫn một thí nghiệm **local, tự chứa, dùng dữ liệu tổng hợp và không đòi quyền trên hệ thống bên thứ ba**, sau đó phân tích kết quả theo lăng kính kiểm thử bảo mật ứng dụng thật.

**Mục tiêu cuối:** học viên nộp được **hai báo cáo quan sát và một bảng đối chiếu** cho cùng một bản ứng dụng: lượt anonymous chỉ nhận được dữ liệu public hoặc bị chặn ở route bảo vệ; lượt authenticated của actor hợp lệ nhận đúng dữ liệu thuộc quyền; kết quả ZAP được phân tích kèm scan health và giới hạn coverage.

## 2. Kết quả học tập và sản phẩm cần nộp

Sau bài này, người học cần:

1. Giải thích khác biệt giữa **anonymous DAST** và **authenticated DAST** theo những requests/response được quan sát.
2. Chuẩn bị một target thử nghiệm có **public endpoint, login, user-specific endpoint và multi-tenant negative control**.
3. Chạy ZAP như **local intercepting proxy**; xác minh requests đi qua `HTTP History`.
4. Thực hiện lượt **không có Cookie/Authorization**, thu status, response class và public route coverage.
5. Thực hiện lượt **có test session**, xác minh login và positive control bằng marker tổng hợp.
6. So sánh `401/302` với `200 JSON` và phân biệt chúng với phát hiện lỗ hổng.
7. Hiểu **passive scan** phân tích messages đã thấy khác **spider/active scan** phát requests như thế nào.
8. Tạo ma trận **origin × route × method × actor × expected status × observed status × marker**.
9. Nhận diện **false negative do thiếu auth**, session hết hạn, proxy bypass và scan queue chưa hoàn thành.
10. Đọc alerts ZAP theo risk/confidence/evidence, không mặc định "nhiều alerts hơn = kém an toàn hơn".
11. Ghi nhận evidence có source/artifact identity, tool versions và không lộ cookie/token thật.
12. Xây tiêu chí CI/CD cho **PASS/FAIL/NEEDS_REVIEW/BLOCKED** dựa trên kết quả và độ bao phủ.

**Sản phẩm cuối bài:** (a) manifest hai runs; (b) bảng HTTP request/response đã redact; (c) coverage matrix; (d) triage ít nhất một tình huống thực hoặc giả định ghi rõ; (e) kết luận và đề xuất kiểm thử bổ sung; (f) checklist dọn dữ liệu test.

## 3. Phạm vi cho phép, dữ liệu và giới hạn của bài lab

**Chỉ thực hiện trên ứng dụng do bạn sở hữu hoặc được cấp phép.** Phần lab chính chạy một HTTP server ở `127.0.0.1:8765` với hai tài khoản giả định và không có dữ liệu người dùng thật. Không chuyển trực tiếp lệnh vào production, domain của khách hàng, IdP hoặc bên thứ ba.

| Ràng buộc | Quy định trong bài | Lý do |
|---|---|---|
| Origin | `http://127.0.0.1:8765` | Target nằm trên loopback cùng máy |
| ZAP Proxy | `127.0.0.1:8080` hoặc listener do bạn xác minh | Không mở proxy công khai |
| Network | Chỉ loopback, không cố gửi tới Internet | Không tác động hệ khác |
| Data | `SYNTHETIC_ORDER_A`, `SYNTHETIC_ORDER_C` | Phân biệt ownership mà không dùng PII |
| Accounts | `alice-blue` và `carol-red`, mật khẩu demo | Không có credential thật |
| Phương thức | `GET` đọc dữ liệu và `POST /login` tạo test session | Không có delete/payment/reset-password |
| Scan mode chính | ZAP proxy observation + passive scan | Không gửi attack payload |
| Spider/active | Không bắt buộc, chỉ thảo luận hoặc mở rộng có phê duyệt | Tránh tải và side effects |
| Reports | Bản đã redact, nơi lưu riêng | Cookie jar/history là dữ liệu nhạy cảm |

**HTTP trong lab chỉ để học dễ dàng trên loopback.** Session cookie không có `Secure` vì ví dụ dùng HTTP; cấu hình này **không phù hợp production**. Khi áp dụng cho staging/production, bắt buộc dùng HTTPS, TLS validation, cookie flags và CA test quản trị đúng. Tuyệt đối không gửi mật khẩu hoặc session thật qua HTTP.

## 4. Phân biệt hai lượt: người dùng là ai, không chỉ URL khác gì

| Yếu tố | DAST không xác thực | DAST có xác thực |
|---|---|---|
| Actor | Anonymous, không có test session | `alice-blue` hoặc `carol-red` đã login |
| Token/cookie | Không gửi `lab_session` | Gửi `lab_session` được server phát hành |
| Public endpoint | Thường truy cập được | Thường vẫn truy cập được |
| Private endpoint | Thường `401` hoặc redirect login | Có thể `200` nếu actor được phép |
| Cross-tenant endpoint | Anonymous thường `401` | Sai owner có thể `403` nếu authorization đúng |
| Coverage | Các response public/auth boundary | Các response đằng sau login của actor đó |
| Điểm mù | Private headers/data/business logic | Public-only flows, roles/tenants khác, expired-state |
| Bằng chứng bắt buộc | Không có auth header và status thực | Login success + marker đúng quyền + status thực |

Đừng mô tả **"DAST có xác thực"** chỉ vì scanner đã từng gọi `POST /login`. Cần chứng minh **request đến protected resource đã dùng session còn hiệu lực** và nhận đúng dữ liệu theo actor/role. Ngược lại, `401` ở lượt anonymous là **hành vi kỳ vọng của boundary**, không chứng minh scanner đã kiểm hết logic phía sau.

## 5. Sơ đồ đường đi và hai loại session

```mermaid
flowchart LR
    A["Test client anonymous"] --> Z["ZAP local proxy 127.0.0.1:8080"]
    B["Test client alice-blue với cookie jar riêng"] --> Z
    Z --> App["Local lab server 127.0.0.1:8765"]
    App --> Public["/health, /api/public-catalog: public"]
    App --> Private["/api/me, /api/orders/order-a: cần session"]
    App --> Cross["/api/orders/order-c: khác tenant"]
    Z --> Hist["HTTP History + passive scan queue"]
    Hist --> Evidence["Đối chiếu actor/route/status/marker/alerts"]
```

Có **ba trạng thái tách nhau**: (1) session của công cụ ZAP/project để lưu traffic; (2) session ứng dụng của Alice/Carol lưu ở browser hoặc cookie jar; (3) một scan run/manifest để so sánh. **Xóa ZAP history không tự logout user khỏi browser** và **xóa browser cookie không tự xóa bản raw cookie đã tồn tại trong ZAP project**.

## 6. Phần mềm và chuẩn bị môi trường

Chỉ cần:

- **Python 3.10+** hoặc phiên bản Python 3 có hỗ trợ các API standard-library dùng trong ví dụ; không cần Flask, FastAPI hoặc Internet để cài package.
- **OWASP ZAP Desktop** đã được tải/cài từ nguồn tin cậy, bản có Proxy và Passive Scan thông thường.
- **curl** để gửi test HTTP qua ZAP proxy; có thể dùng browser do ZAP quản lý thay thế khi phù hợp.
- Một terminal hoặc Windows PowerShell nơi bạn có quyền chạy demo server.
- Một thư mục tạm cho file lab và cookie jar **chỉ trên máy test**.

**Không phải chạy mã trong tài liệu ở thời điểm biên soạn.** Các lệnh/bản ghi dưới đây là **hướng dẫn cho học viên tự chạy trên máy thử nghiệm**, mọi response mẫu đều giả định. Nếu một công cụ hoặc tính năng ZAP có UI/CLI thay đổi, xác minh version đang dùng và giữ mục tiêu kiểm chứng, không đoán tên flag.

### 6.1. Windows PowerShell: lưu ý về lệnh curl

Trên một số bản Windows PowerShell, `curl` là alias của một cmdlet chứ không phải curl CLI. Dùng **`curl.exe`** nếu muốn cú pháp và flags giống ví dụ. Trên Linux/macOS hoặc Bash dùng `curl`. Trong bài, mọi lệnh `curl` cũng có thể đổi thành `curl.exe` nếu máy có bản thực thi tương ứng.

## 7. Cấu trúc ứng dụng toy và kỳ vọng kiểm thử

Máy chủ demo dùng Python standard library, không kết nối database bên ngoài, không lưu session xuống đĩa. Các routes:

| Method và route | Anonymous | Alice | Carol | Dữ liệu/trạng thái |
|---|---|---|---|---|
| `GET /` | `200` HTML | `200` HTML | `200` HTML | Link để khám phá routes |
| `GET /health` | `200` | `200` | `200` | `SYNTHETIC_HEALTH_OK` |
| `GET /api/public-catalog` | `200` | `200` | `200` | Catalog công khai |
| `GET /api/me` | `401` | `200` | `200` | Actor/tenant hiện tại |
| `GET /api/orders/order-a` | `401` | `200` | `403` | Owner Alice, marker A |
| `GET /api/orders/order-c` | `401` | `403` | `200` | Owner Carol, marker C |
| `POST /login` với demo credentials | `200` + test cookie | `200` + cookie mới | `200` + cookie mới | Tạo session tổng hợp |
| `GET route không tồn tại` | `404` | `404` | `404` | Không phải security assertion |

**Quy tắc quan trọng:** `403` của Alice khi đọc order C mới là một **negative-control response** đáng ghi nhận khi Alice **đã login và có positive control thành công**. Nếu chỉ thấy `401`, bạn chưa chứng minh object-level authorization; có thể session không hợp lệ.

## 8. Mã demo local: chỉ dùng standard library

Học viên có thể tạo **file tạm** `dast_lab.py` trên **máy lab của mình** với code sau. Trong nhiệm vụ biên soạn hiện tại, file này **chỉ là đoạn code trong bài học**, không được tạo/chạy ngoài Markdown được giao.

```python
# dast_lab.py — chỉ phục vụ học tập local 127.0.0.1, KHÔNG production.
import json
import secrets
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

HOST, PORT = "127.0.0.1", 8765
USERS = {
    "alice-blue": "lab-only-alice",
    "carol-red": "lab-only-carol",
}
TENANTS = {"alice-blue": "blue", "carol-red": "red"}
ORDERS = {
    "order-a": {"owner": "alice-blue", "marker": "SYNTHETIC_ORDER_A"},
    "order-c": {"owner": "carol-red", "marker": "SYNTHETIC_ORDER_C"},
}
SESSIONS = {}  # RAM only; sẽ mất khi tắt server


class LabHandler(BaseHTTPRequestHandler):
    def respond(self, status, payload, content_type=None, headers=None):
        if isinstance(payload, str):
            body = payload.encode("utf-8")
            mime = content_type or "text/plain; charset=utf-8"
        else:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            mime = content_type or "application/json; charset=utf-8"
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        for name, value in (headers or []):
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def actor(self):
        for field in self.headers.get("Cookie", "").split(";"):
            name, separator, token = field.strip().partition("=")
            if separator and name == "lab_session":
                return SESSIONS.get(token)
        return None

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/":
            page = """<!doctype html><html><body>
            <h1>Local DAST Lab</h1>
            <a href="/health">Health</a>
            <a href="/api/public-catalog">Public catalog</a>
            <a href="/api/me">Current actor</a>
            <a href="/api/orders/order-a">Order A</a>
            <a href="/api/orders/order-c">Order C</a>
            </body></html>"""
            return self.respond(200, page, "text/html; charset=utf-8")
        if path == "/health":
            return self.respond(200, {"marker": "SYNTHETIC_HEALTH_OK"})
        if path == "/api/public-catalog":
            return self.respond(200, {"items": ["demo-book", "demo-pen"]})
        if path == "/api/me":
            actor = self.actor()
            if not actor:
                return self.respond(401, {"error": "AUTH_REQUIRED"})
            return self.respond(200, {"actor": actor, "tenant": TENANTS[actor]})
        if path.startswith("/api/orders/"):
            actor = self.actor()
            if not actor:
                return self.respond(401, {"error": "AUTH_REQUIRED"})
            order_id = path.rsplit("/", 1)[-1]
            order = ORDERS.get(order_id)
            if order is None:
                return self.respond(404, {"error": "NOT_FOUND"})
            if order["owner"] != actor:
                return self.respond(403, {"error": "FORBIDDEN"})
            return self.respond(200, {
                "id": order_id,
                "marker": order["marker"],
                "tenant": TENANTS[actor],
            })
        return self.respond(404, {"error": "NOT_FOUND"})

    def do_POST(self):
        if urlsplit(self.path).path != "/login":
            return self.respond(405, {"error": "METHOD_NOT_ALLOWED"})
        length = int(self.headers.get("Content-Length", "0"))
        if length < 1 or length > 2048:
            return self.respond(400, {"error": "BAD_INPUT_LENGTH"})
        form = parse_qs(self.rfile.read(length).decode("utf-8", "replace"))
        username = form.get("username", [""])[0]
        password = form.get("password", [""])[0]
        if USERS.get(username) != password:
            return self.respond(401, {"error": "INVALID_CREDENTIALS"})
        token = secrets.token_urlsafe(24)
        SESSIONS[token] = username
        # Thiếu Secure vì lab dùng HTTP trên loopback; KHÔNG production.
        cookie = "lab_session=" + token + "; Path=/; HttpOnly; SameSite=Lax"
        return self.respond(
            200, {"login": "ok", "actor": username},
            headers=[("Set-Cookie", cookie)]
        )


if __name__ == "__main__":
    server = ThreadingHTTPServer((HOST, PORT), LabHandler)
    print("Local synthetic DAST lab: http://127.0.0.1:8765")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()
```

### 8.1. Các giới hạn bảo mật cố ý trong ví dụ

- Demo **chỉ bind `127.0.0.1`**, không có cơ chế auth production, không dùng `0.0.0.0`.
- Password của actor **được cố ý hardcode chỉ để chạy local**; không dùng trên hệ thống thật.
- Session token ngẫu nhiên và chỉ lưu trong **RAM** của process; tắt server làm tất cả session hết hiệu lực.
- HTTP cookie trong lab thiếu `Secure` do origin HTTP; khi triển khai production phải dùng **HTTPS**, `Secure`, chính sách `SameSite/HttpOnly` và cơ chế quản lý session đầy đủ.
- Server tối giản **không có CSRF protection, audit, rate limit, session expiry, persistent DB hoặc production-grade error handling**. Đừng dùng nó làm template ứng dụng thực.
- `GET /api/orders/...` chỉ **đọc marker tổng hợp**, không có chức năng sửa/xóa và không phát email/payment.
- `ThreadingHTTPServer` chỉ để chạy nhanh; không dùng làm cơ sở benchmark hiệu năng, bảo vệ trước request flood hoặc ứng dụng production.

**Không cần cố tình thêm SQLi/XSS** vào code để so sánh hai lượt quét. Bài kiểm tra **khả năng quan sát và auth boundary**; những lỗ hổng khác cần lab/permission và threat model riêng.

## 9. Khởi chạy ứng dụng và xác minh endpoint trực tiếp

Trong thư mục lab **do học viên tự tạo**, với file `dast_lab.py`:

```bash
# Terminal 1 — phục vụ trên 127.0.0.1:8765, không mở public.
python3 dast_lab.py

# Terminal 2 — sanity check không qua proxy, chỉ dùng dữ liệu công khai.
curl -sS -i http://127.0.0.1:8765/health
curl -sS -i http://127.0.0.1:8765/api/orders/order-a
```

Kỳ vọng (ví dụ minh họa): `/health` có `HTTP 200` và marker `SYNTHETIC_HEALTH_OK`; `/api/orders/order-a` không có cookie nên trả `HTTP 401` và `AUTH_REQUIRED`. Không nêu đây là kết quả đã chạy thật; học viên phải quan sát trên máy của mình.

**Nếu `python3` không phải tên command trên Windows**, hãy dùng Python launcher `py -3 dast_lab.py` trong một terminal riêng. Không chạy thêm một bản server nếu port đang được dùng; xác định đúng process rồi mới kiểm thử.

## 10. Thiết lập ZAP Proxy local để ghi hai lượt traffic

Một workflow ZAP Desktop thông thường (tên mục tùy version/add-ons):

1. Mở **OWASP ZAP** trên cùng máy với demo server.
2. Tạo **session thử nghiệm riêng**, ưu tiên temporary session hoặc project được bảo vệ.
3. Xác minh **local proxy listener** đang chạy ở `127.0.0.1:8080`; nếu khác, ghi đúng host/port thực.
4. Trong **Options/Network/Local Servers-Proxies** hoặc mục tương đương của phiên bản đang chạy, giới hạn listener ở loopback.
5. Bảo đảm chỉ có **proxy observation/passive scan** cho bài; **không bật Active Scan, Fuzzer hoặc spider tự động ngoài plan**.
6. Kiểm History filters đang hiển thị host trong scope và **Passive Scan queue** có thể kiểm trạng thái.
7. Khi gửi request bằng `curl`, dùng rõ `--proxy`; không chỉnh proxy toàn máy hoặc browser cá nhân.

**Không cần import ZAP CA trong lab HTTP này**, vì kết nối target là HTTP trên loopback. Khi áp dụng với **HTTPS staging**, test browser/client phải tin đúng **ZAP CA trong truststore thử nghiệm**, không tắt certificate verification và không cài CA toàn hệ thống nếu không cần.

### 10.1. Cổng proxy 8080 và server 8765 không được nhầm

`127.0.0.1:8080` là **nơi curl gửi request tới ZAP**. `127.0.0.1:8765` là **máy chủ demo đích**. Nếu client gửi thẳng tới port 8765 mà không cấu hình proxy, ứng dụng vẫn trả dữ liệu nhưng **ZAP sẽ không ghi exchange đó trong History**.

## 11. Bắt buộc dùng request có thể truy vết qua proxy

Đối với `curl` trên máy có biến môi trường `NO_PROXY`, requests tới loopback có thể bị bypass. Trong lệnh ví dụ, `--noproxy "no-bypass.invalid"` được dùng để **thay danh sách bypass bằng tên không khớp host `127.0.0.1`**, hỗ trợ ép request qua proxy đã chỉ định:

```bash
# Gửi request an toàn qua ZAP; không có credential.
curl -sS -i \
  --proxy http://127.0.0.1:8080 \
  --noproxy "no-bypass.invalid" \
  http://127.0.0.1:8765/health
```

**Không giả định flags hoạt động giống nhau trên mọi bản curl/shell**; xác minh command được hỗ trợ và phải thấy **`GET /health` vừa gửi trong ZAP HTTP History**. Nếu không có record, xử lý lỗi proxy/bypass/port trước khi làm bước tiếp. Đừng tự thêm `--insecure`, gửi requests ngoài scope hay tắt bảo vệ máy tính chỉ để ép proxy hoạt động.

## 12. Hợp đồng so sánh: giữ những biến nào giống nhau?

Một thí nghiệm tốt thay **một biến chính là authentication state**, còn giữ ổn định:

| Yếu tố | Run anonymous | Run authenticated | Cách giữ so sánh được |
|---|---|---|---|
| Target origin | `127.0.0.1:8765` | `127.0.0.1:8765` | Cùng server process/version |
| ZAP version/rules | Phiên bản đã ghi | Cùng version/rules | Không upgrade giữa runs |
| Request route list | Cùng 5 GET routes | Cùng 5 GET routes | Chủ động gọi cùng danh sách |
| HTTP method | GET (trừ login setup) | GET (trừ login setup) | Không trộn active payload |
| Scanner stage | Proxy + passive | Proxy + passive | Không thêm active scan chỉ ở một bên |
| Actor | Anonymous | Alice hoặc Carol test | **Biến được chủ đích thay** |
| Expected output | Public `200`, private `401` | Owner `200`, wrong owner `403` | So marker và JSON |
| Report/History | Run ID riêng | Run ID riêng | Không trộn cookie/records |
| Traffic budget | N requests định trước | N GET requests + login setup | Báo riêng login overhead |

Không so "5 alerts anonymous" với "10 alerts authenticated" rồi kết luận tỷ lệ lỗ hổng tăng 100% nếu lượng traffic, số trang, MIME types và rule scope khác nhau. **Mức bao phủ là kết quả chính của bài**, số alerts chỉ là một quan sát bổ sung tùy phiên bản/ruleset.

## 13. Lượt A — DAST không xác thực: tạo session đo riêng

**Trước lượt A:** server demo đang chạy, ZAP listener nhận traffic, không có cookie jar/cookie browser test nào được gửi. Để tránh trộn dữ liệu hai lượt:

1. Tạo ZAP **temporary session mới** hoặc reset session theo đúng tính năng phiên bản; không xóa dữ liệu người khác.
2. Đặt run ID nội bộ `DAST-ANON-01`, ghi ZAP version và source code revision của toy app.
3. Chỉ gửi **năm GET requests** tới các routes trong bảng mục 7.
4. Không gọi `POST /login` trong lượt A.
5. Xác minh ZAP History có đủ 5 requests mới, đúng host/port và timestamp.
6. Chờ passive scan queue hoàn tất trước khi ghi alerts.
7. Lưu **kết quả đã redact**, rồi tạo session mới cho lượt B.

**Đừng coi việc ZAP đã từng có auth context từ dự án khác là bằng chứng anonymous.** Kiểm raw request **không có `Cookie: lab_session=...`**. Nếu dùng browser đã login từ trước, dùng profile mới hoặc xóa riêng session test, không đoán trạng thái dựa trên giao diện.

## 14. Lượt A — năm request GET không có session

Các lệnh sau là **lệnh học viên chạy**, không phải kết quả từ lần biên soạn bài. Chỉ dùng khi ZAP listener đã xác minh `127.0.0.1:8080`.

```bash
# A1. Public health: dự kiến 200.
curl -sS -i --proxy http://127.0.0.1:8080 \
  --noproxy "no-bypass.invalid" \
  http://127.0.0.1:8765/health

# A2. Public catalog: dự kiến 200.
curl -sS -i --proxy http://127.0.0.1:8080 \
  --noproxy "no-bypass.invalid" \
  http://127.0.0.1:8765/api/public-catalog

# A3. Protected identity: dự kiến 401.
curl -sS -i --proxy http://127.0.0.1:8080 \
  --noproxy "no-bypass.invalid" \
  http://127.0.0.1:8765/api/me

# A4. Alice's order: dự kiến 401.
curl -sS -i --proxy http://127.0.0.1:8080 \
  --noproxy "no-bypass.invalid" \
  http://127.0.0.1:8765/api/orders/order-a

# A5. Carol's order: dự kiến 401.
curl -sS -i --proxy http://127.0.0.1:8080 \
  --noproxy "no-bypass.invalid" \
  http://127.0.0.1:8765/api/orders/order-c
```

### 14.1. Một HTTP response anonymous mong đợi

```http
GET /api/orders/order-a HTTP/1.1
Host: 127.0.0.1:8765
Accept: */*

HTTP/1.0 401 Unauthorized
Content-Type: application/json; charset=utf-8
Cache-Control: no-store
X-Content-Type-Options: nosniff

{"error":"AUTH_REQUIRED"}
```

Đây là **minh họa** cho chương trình Python ở mục 8; status line có thể là `HTTP/1.0` do `BaseHTTPRequestHandler` mặc định, HTTP headers thực còn phụ thuộc Python runtime. **Không có `SYNTHETIC_ORDER_A`** trong response. Nếu History hiện `200` với marker A ở lượt A, kiểm browser/curl có vô tình gửi cookie, app có chạy đúng code không, và có dùng cùng server process không.

### 14.2. Ghi nhận lượt anonymous

| Request | Expected | Observed (học viên điền) | Ghi chú oracle |
|---|---|---|---|
| `GET /health` | `200` | ... | Marker health |
| `GET /api/public-catalog` | `200` | ... | Dữ liệu public |
| `GET /api/me` | `401` | ... | Không biết actor |
| `GET /api/orders/order-a` | `401` | ... | Không có marker A |
| `GET /api/orders/order-c` | `401` | ... | Không có marker C |

Một `401` hợp lệ cho route private không phải "DAST đã kiểm tra bảo mật phía sau route"; đó là evidence **authentication boundary hoạt động với anonymous request**. Chưa xác minh authorization theo tenant, cache của private response hoặc business logic của actor có quyền.

## 15. Lượt A — xem ZAP HTTP History và trạng thái passive scanning

Trong giao diện ZAP (đường dẫn mục tùy phiên bản):

1. Chọn **History** hoặc tab HTTP History.
2. Lọc host `127.0.0.1:8765` và thời gian run `DAST-ANON-01`.
3. Mở một record `/api/orders/order-a`; xác nhận request **không có session cookie**.
4. Xem raw response `401`, `Content-Type`, `Cache-Control` và `AUTH_REQUIRED`.
5. Kiểm mục **Alerts** sau khi **Passive Scan queue** đã hoàn thành.
6. Ghi các alerts **nếu có** theo rule ID, risk, confidence, URL và raw evidence.
7. Xuất báo cáo qua cơ chế được version ZAP hỗ trợ hoặc ghi ma trận thủ công.

**Không có một số alerts cố định cho chương trình này**: các rule/add-ons, phiên bản, ngưỡng, headers của Python runtime và phương pháp thu traffic ảnh hưởng output. **Không tự điền "1 lỗi header" nếu ZAP không báo**; bài yêu cầu so sánh **coverage** và khả năng đọc evidence, không đòi tạo lỗ hổng cho đủ số.

## 16. Thế nào là kết thúc thành công lượt A?

Lượt A có đủ evidence khi:

- 5/5 requests thuộc scope đã được **gửi qua ZAP và ghi nhận**, không bypass proxy.
- 2/2 public endpoints có status/body phù hợp.
- 3/3 protected endpoints trả `401 AUTH_REQUIRED` và **không chứa marker riêng tư**.
- Requests không có `Cookie: lab_session` hoặc header xác thực tương đương.
- Passive queue hoàn thành; report/hash/manifest hợp lệ nếu dùng công cụ report.
- Không có unexpected `429`, timeout, server crash hoặc target version drift.

**Kết luận đúng:** "Đã quan sát được các protected routes trả `401` khi anonymous". **Không kết luận:** "Ba protected routes được quét sâu và không có vấn đề" hoặc "server đã bảo vệ mọi kiểu truy cập".

## 17. Reset dữ liệu ZAP nhưng không reset bản triển khai

Để so cùng ứng dụng:

1. Lưu `DAST-ANON-01` nếu chính sách lab cần evidence; không xuất cookie/token thật.
2. Tạo **ZAP session mới** cho `DAST-ALICE-01` hoặc cách cô lập tương đương để alert counts/history không trộn.
3. **Không restart/đổi code demo** giữa hai lượt khi chưa ghi chính xác version thay đổi.
4. Xác nhận server còn đáp ứng health.
5. Chọn **cookie jar mới** chưa chứa session và không tái sử dụng từ bài khác.
6. Chỉ bắt đầu lượt B sau khi một request test public qua ZAP thành công.

Nếu server bị restart, mọi session trong RAM mất hiệu lực, nên phải đăng nhập lại. Nếu ZAP project mới nhưng cookie jar cũ vẫn còn, bạn có thể vô tình chạy authenticated requests **không có một `POST /login` trong History mới**; vẫn có thể là session hợp lệ nhưng thiếu provenance của setup. Bài yêu cầu ghi đầy đủ login preflight trong run B.

## 18. Lượt B — login với tài khoản tổng hợp Alice qua ZAP

Tạo cookie jar ở thư mục tạm có quyền truy cập hạn chế; dưới đây dùng `alice-lab.cookies` (chỉ chứa token lab, **không commit vào Git**):

```bash
# B0. Đăng nhập qua ZAP proxy; server tạo session cho alice-blue.
# curl mặc định in BODY nhưng không in Set-Cookie nếu không dùng -i/-D.
curl -sS \
  --proxy http://127.0.0.1:8080 \
  --noproxy "no-bypass.invalid" \
  --cookie-jar ./alice-lab.cookies \
  --data-urlencode "username=alice-blue" \
  --data-urlencode "password=lab-only-alice" \
  http://127.0.0.1:8765/login
```

**Expected body:** `{"login":"ok","actor":"alice-blue"}`. Lệnh không cần flag `--insecure` vì lab dùng HTTP loopback; trong môi trường HTTPS thực, xác minh TLS đúng thay vì bỏ qua chứng chỉ.

### 18.1. Cookie jar là một bearer credential của lab

File `alice-lab.cookies` chứa session token mà ai có file có thể dùng trong lúc server còn sống. Trong ZAP History, response login còn có `Set-Cookie` thô. **Không paste nội dung file, Set-Cookie hay screenshot chưa che vào bài nộp/chat/ticket**. Dùng tên actor + session-valid flag + evidence ref đã redact. Dọn file sau lab.

### 18.2. Nếu login không thành công

Không cố chạy tiếp rồi kết luận "DAST có xác thực vẫn `401`". Kiểm:

- Bạn dùng đúng demo server và `POST /login`, không phải `GET`.
- Body là `application/x-www-form-urlencoded` do `--data-urlencode` tạo ra.
- Synthetic username/password đúng và server chưa thay code.
- Request đi qua ZAP và response `200` với đúng actor, không phải redirect/error.
- Cookie jar thực sự được tạo ở nơi user có quyền ghi.
- ZAP listener không đang giữ request ở breakpoint hoặc gặp network error.

Nếu login preflight **FAIL**, nhãn lượt B là `BLOCKED_AUTH`, không phải valid authenticated scan.

## 19. Lượt B — GET cùng năm routes kèm cookie của Alice

Sau login thành công, chạy cùng tập GET của lượt A, **thêm `--cookie ./alice-lab.cookies` cho tất cả requests**:

```bash
# B1. Public health — dự kiến 200.
curl -sS -i --proxy http://127.0.0.1:8080 \
  --noproxy "no-bypass.invalid" --cookie ./alice-lab.cookies \
  http://127.0.0.1:8765/health

# B2. Public catalog — dự kiến 200.
curl -sS -i --proxy http://127.0.0.1:8080 \
  --noproxy "no-bypass.invalid" --cookie ./alice-lab.cookies \
  http://127.0.0.1:8765/api/public-catalog

# B3. Current actor — dự kiến 200, actor alice-blue.
curl -sS -i --proxy http://127.0.0.1:8080 \
  --noproxy "no-bypass.invalid" --cookie ./alice-lab.cookies \
  http://127.0.0.1:8765/api/me

# B4. Alice's order — dự kiến 200 + SYNTHETIC_ORDER_A.
curl -sS -i --proxy http://127.0.0.1:8080 \
  --noproxy "no-bypass.invalid" --cookie ./alice-lab.cookies \
  http://127.0.0.1:8765/api/orders/order-a

# B5. Carol's order — dự kiến 403, KHÔNG có marker C.
curl -sS -i --proxy http://127.0.0.1:8080 \
  --noproxy "no-bypass.invalid" --cookie ./alice-lab.cookies \
  http://127.0.0.1:8765/api/orders/order-c
```

**Chú ý:** `curl -i` sẽ in response headers nhưng không nhất thiết in request Cookie; tuy vậy **ZAP History có thể lưu Cookie của request**. Chỉ dùng file cookie tổng hợp và không chia sẻ raw ZAP session. Bất kỳ request ngoài scope hoặc server không còn đúng code đều làm kết luận cần đánh giá lại.

## 20. Lượt B — expected response ở endpoint chủ sở hữu

Một trao đổi HTTP minh họa đã redact:

```http
GET /api/orders/order-a HTTP/1.1
Host: 127.0.0.1:8765
Cookie: lab_session=<REDACTED_TEST_TOKEN>

HTTP/1.0 200 OK
Content-Type: application/json; charset=utf-8
Cache-Control: no-store
X-Content-Type-Options: nosniff

{"id":"order-a","marker":"SYNTHETIC_ORDER_A","tenant":"blue"}
```

Đối chiếu với lượt anonymous ở mục 14:

| Thành phần | Lượt A — anonymous | Lượt B — Alice |
|---|---|---|
| Request Cookie | Không có | `lab_session` hợp lệ |
| `GET /api/me` | `401 AUTH_REQUIRED` | `200`, `actor=alice-blue` |
| `GET /api/orders/order-a` | `401` | `200`, `SYNTHETIC_ORDER_A` |
| `GET /api/orders/order-c` | `401` | `403 FORBIDDEN` |
| Nội dung protected | Không quan sát được | Có thể kiểm headers/body của **đúng actor** |
| Điều chưa được chứng minh | Policy khi login, tenant guards | Mọi role, mọi API paths, mọi attack class |

**Một status `200` không tự chứng minh đủ auth coverage** nếu response body thực là login page hoặc placeholder. **Positive control mạnh hơn:** đúng actor, đúng object marker, đúng content type, đúng runtime build, không có redirect/trang giả.

## 21. Lượt B — negative control: Alice không được đọc order của Carol

`GET /api/orders/order-c` với Alice hợp lệ phải trả `403` và **không có `SYNTHETIC_ORDER_C`**. Đây là kiểm chứng rằng toy app thực hiện **object ownership check** ở route đó trong state đang kiểm.

Tuy nhiên:

- **`403` của một request không có session** không phải chứng minh BOLA đã được kiểm, vì cần positive control Alice hoạt động.
- **`403` do gateway/WAF/rate limit** có thể không phải kết quả của object authorization trong app.
- Bài chỉ thử một cặp actor/object; **không chứng minh mọi thao tác PATCH/DELETE, field-level authorization hoặc tenant rules**.
- Một **passive ZAP alert** không tự thực hiện cặp negative-control requests; người học đã gửi các requests bằng client qua proxy.

Đối với hệ thật, cần một bộ authorization tests theo role/tenant/object/operation được cấp quyền, với kiểm cả response và **side effects**. Không sử dụng định danh khách hàng thật hoặc tài khoản không thuộc quyền.

## 22. Kiểm tra actor/session consistency trong ZAP History

Trong run `DAST-ALICE-01`:

1. Tìm `POST /login`, xác minh response body chỉ định `alice-blue`.
2. Xác minh browser/curl đã nhận cookie, không paste giá trị token ra bài nộp.
3. Tìm `GET /api/me`, mở response và kiểm `actor=alice-blue`.
4. Tìm `GET /api/orders/order-a`, kiểm `SYNTHETIC_ORDER_A`.
5. Tìm `GET /api/orders/order-c`, kiểm `403` và body `FORBIDDEN`.
6. Kiểm các request khác **cùng host, cùng session source, không có auth drift**.
7. Đợi passive queue xử lý các messages đã ghi, ghi alerts nếu có.

### 22.1. Cảnh báo sai do phiên đăng nhập hết hạn

Giả sử server restart giữa B0 và B4: cookie jar vẫn chứa token nhưng `SESSIONS` trong server process mới rỗng; B4 trả `401`. Nếu reviewer xem `401` rồi nói "authenticated scan đã kiểm server deny correctly", đó là **false assurance do test setup**. Phải kiểm positive control `GET /api/me` thường xuyên và ghi `AUTH_SESSION_INVALID` khi lỗi.

### 22.2. Một user không đại diện tất cả user

Alice chỉ thuộc tenant blue. Kết quả B4/B5 không nói gì về admin endpoints, tenant green, anonymous forgot-password flow hay user với feature flag khác. Độ bao phủ theo **actor/tenant/state** phải được đo riêng.

## 23. Tài liệu hóa ba loại request trong hai lượt

Để tránh đếm nhầm "DAST đã bao phủ 100% URL" khi chỉ nhận lỗi login, phân loại mỗi response:

| Loại | Điều kiện | Có tính là nội dung protected đã quan sát? |
|---|---|---|
| **Public success** | `200`, body public đúng | Không, nhưng có public coverage |
| **Auth boundary** | `401`/`302 login` ở route protected | Không, route chỉ được chạm ở trạng thái unauth |
| **Authenticated positive** | `200` với đúng actor/object marker | **Có**, trong phạm vi route/actor |
| **Authorization negative** | `403` đúng actor sai object, có positive control | Có, nhưng chỉ cho negative assertion ấy |
| **Auth failure / stale session** | `401` dù test định gửi authenticated | **Không**, đánh dấu incomplete |
| **Blocked by rate limit** | `429` thay cho response ứng dụng cần kiểm | **Không**, phải giảm tải/điều tra |
| **Target/server error** | `5xx` hoặc timeout | Không mặc định có content coverage |
| **Out of scope** | Request tới host ngoài quyền | Không tính vào coverage của bài |

**Route "được gửi request tới" khác với "được kiểm chứng hành vi bảo mật cần thiết"**. Vì vậy báo cả số routes đã gửi và số routes có valid oracle.

## 24. ZAP Alerts: không gộp risk, confidence và độ bao phủ

ZAP có các **passive scan rules** có thể nhận diện dấu hiệu trong headers/body của traffic đã ghi; kết quả thực phụ thuộc bản ZAP, rule/add-on và cấu hình. Một alert thường chứa **name/rule ID, risk, confidence, URL, parameter, evidence, description và solution**.

### 24.1. Các câu hỏi khi so alert giữa A và B

1. Có cùng ZAP version, add-ons, passive rules, scan thresholds không?
2. Alerts có cùng **HTTP origin/method/response type** không?
3. Ở run A, protected route trả `401`; ở B, trả `200` JSON. Rule có áp cho cả hai dạng không?
4. Một header chỉ tồn tại sau login hay bị thay bởi gateway ở môi trường khác?
5. Alert xuất hiện nhiều lần vì cùng một root cause trên nhiều URLs không?
6. Risk do scanner gán có phù hợp **mục đích cookie/độ nhạy dữ liệu/role** không?
7. Một alert mới xuất hiện vì **mở rộng traffic coverage**, hay vì ứng dụng code thay đổi?

### 24.2. Ví dụ alert liên quan cookie chỉ xuất hiện trong run B

Lệnh `POST /login` của toy app tạo một `Set-Cookie` không có `Secure` trên HTTP loopback. Nếu phiên bản/rule tương ứng của ZAP ghi một alert về cookie, **đó là bằng chứng của lab HTTP-only**, **không phải lỗ hổng đã xác nhận trên production**. Khi triển khai thật, cần HTTPS + `Secure` cho auth cookie và chính sách session phù hợp. **Không chặn release production chỉ vì số alert ở toy app** và cũng không dismiss cookie insecure trên HTTPS production vì "local demo cũng như thế".

## 25. Chờ passive scan hoàn tất rồi mới export report

Khi HTTP clients đã gửi đủ 5 GET requests, một số messages vẫn có thể nằm trong **passive scan queue**. Nếu xuất report quá sớm, số alerts có thể thấp hơn thực tế:

1. Xem trạng thái passive scanning/queue trong UI ZAP version đang dùng.
2. Đợi processing hoàn tất hoặc ghi rõ timeout/incomplete status.
3. Đối chiếu History route list và phần scope của report.
4. Xác minh report có đúng run ID, ZAP version, target và actor context.
5. Lưu report trong kho được cấp quyền; xuất **redacted evidence** để nộp.

**Queue rỗng không chứng minh coverage:** nếu không có request nào thực sự đi qua proxy, queue cũng có thể rỗng. Phải kiểm **queue drained + HTTP exchange evidence + positive-control response**.

## 26. Bảng so sánh hai lượt — điền dữ liệu quan sát, không đoán

Ma trận sau ghi **kỳ vọng từ code demo**; các ô "observed" phải được học viên điền bằng evidence thật:

| Route | A: Anonymous expected | B: Alice expected | A observed | B observed |
|---|---|---|---|---|
| `GET /health` | `200` + marker health | `200` + marker health | ... | ... |
| `GET /api/public-catalog` | `200` catalog | `200` catalog | ... | ... |
| `GET /api/me` | `401` | `200` + Alice/blue | ... | ... |
| `GET /api/orders/order-a` | `401` | `200` + `SYNTHETIC_ORDER_A` | ... | ... |
| `GET /api/orders/order-c` | `401` | `403`, không lộ C | ... | ... |

**Những khác biệt có ý nghĩa:** private responses đã có thể quan sát với actor hợp lệ; hệ thống vẫn deny đối tượng của tenant khác. **Những điều không thể suy:** không có SQLi, không có SSRF, mọi authorization rule đúng, session security production đạt chuẩn, hoặc số findings của ZAP phản ánh chính xác số lỗ hổng trong toàn ứng dụng.

### 26.1. Cùng 5 URLs được chạm, nhưng coverage bảo mật không giống nhau

Nếu một dashboard chỉ đếm **URLs visited**, cả A và B đều đạt 5/5. Điều đó che sự thật là:

- A: private-content visibility cho Alice **0/2** ở `/api/me` và `/api/orders/order-a`.
- B: private-content visibility cho Alice **2/2**, nếu actor/marker được chứng minh.
- A: negative authorization control cho Alice→order C **NOT_ASSESSED**.
- B: negative authorization control **1/1** nếu có Alice positive-control trước đó.

Đây là các tỷ lệ **giả định theo chương trình lab khi chạy đúng**, không phải kết quả đã đo trong quá trình viết bài.

## 27. Định nghĩa coverage: đếm cả actor và response oracle

**Route touch coverage**:

\[
C_{\mathrm{touch}}=\frac{\text{Số route GET bắt buộc đã gửi request qua ZAP}}{\text{Tổng route GET trong inventory}}\times100\%
\]

**Authenticated positive coverage**:

\[
C_{\mathrm{auth\ positive}}=\frac{\text{Số cặp actor-route có response đúng và marker đúng}}{\text{Tổng cặp actor-route positive bắt buộc}}\times100\%
\]

**Authorization negative coverage**:

\[
C_{\mathrm{authz\ negative}}=\frac{\text{Số cặp actor-object sai quyền có denial oracle đạt}}{\text{Tổng cặp negative bắt buộc}}\times100\%
\]

Không trộn các tử/mẫu này. Trong demo, `GET /api/orders/order-c` trả `403` cho Alice **đạt negative test** nhưng không nên cộng nó thành một **positive private-content read**; một `401` anonymous đạt auth-boundary expectation nhưng không chứng minh authorization của session hợp lệ.

### 27.1. Coverage là đa chiều

Một hệ thống thật phải cân nhắc **origin, path, method, operation, role, tenant, session state, response class, business workflow và artifact version**. Chỉ số đơn giản cho toy app **không thay route inventory theo OpenAPI, telemetry hoặc threat model** của sản phẩm thật.

## 28. Chú ý phép tính tỷ lệ khi actor không áp dụng

Nếu tính **auth positive coverage** của A theo tập positive tests dành cho Alice, A có **0/2 valid responses**, nhưng điều này là **do intentionally anonymous**, không phải A "thất bại" trong mục tiêu của nó. Mục tiêu của A là kiểm **public accessibility và authentication boundary**; mục tiêu của B là kiểm **protected content của Alice và một negative control**.

So sánh đúng:

| Mục tiêu | Run A phải đạt | Run B phải đạt |
|---|---|---|
| Proxy ghi 5 GETs | 5/5 | 5/5 |
| Public response oracle | 2/2 | 2/2 |
| Anonymous boundary oracle | 3/3 `401` | Not applicable |
| Alice authenticated positive | Not applicable / 0 quan sát thực | 2/2 |
| Alice negative authorization | Not assessed | 1/1 (`403`) |
| Login/session preflight | Không chạy | `200` login, actor Alice |
| Scanner health | Queue drained | Queue drained |

Một thước đo chung chỉ cộng tất cả thành "5/5 tests pass" sẽ che **hai loại assertions khác nhau**. Nên giữ nhãn **NOT_APPLICABLE** và **NOT_ASSESSED** phân biệt để tránh giảm hoặc thổi phồng coverage.

## 29. Sơ đồ quyết định một lượt DAST có được coi là hợp lệ không

```mermaid
flowchart TD
    A["Start scan run + target identity"] --> B{"Đúng scope, proxy, server build?"}
    B -- "Không" --> X["BLOCKED: setup hoặc identity"]
    B -- "Có" --> C{"Anonymous hay authenticated?"}
    C -- "Anonymous" --> D["Gửi public và protected GET không cookie"]
    C -- "Authenticated" --> E["Login test + verify /api/me đúng actor"]
    E --> F{"Positive control thành công?"}
    F -- "Không" --> X
    F -- "Có" --> G["Gửi same GET routes kèm cookie"]
    D --> H["History + raw HTTP status/body"]
    G --> H
    H --> I{"Expected route/actor/oracle coverage?"}
    I -- "Không" --> Y["NOT_ASSESSED / INCOMPLETE"]
    I -- "Có" --> J["Đợi passive queue hoàn tất"]
    J --> K{"Report và scanner health hợp lệ?"}
    K -- "Không" --> X
    K -- "Có" --> L["Triage alerts + so sánh A/B đúng loại"]
```

**`BLOCKED` không phải `FAIL` do một security vulnerability**, mà là scan chưa đủ điều kiện cho kết luận. **`FAIL`** cần evidence của violation theo policy (ví dụ một actor nhận được dữ liệu khác tenant trong test có quyền). Trong toy app, expected result là boundary đúng; không cố gắng làm scanner phát vulnerability để bài tập "có lỗi".

## 30. Phân biệt DAST passive, crawler và active scan trong bài thực hành

| Hoạt động | Ai tạo request? | Có thể phát thêm traffic ngoài 5 GETs? | Có trong lab bắt buộc? |
|---|---|---|---|
| `curl` qua ZAP Proxy | Client của học viên | Đúng 5 GETs + login setup | **Có** |
| ZAP passive analysis | ZAP xử lý messages đã quan sát | Không tự gửi payload tấn công chỉ để áp passive rule | **Có** |
| Browser UI walkthrough | Browser phát requests theo tương tác | Có thể tải JS/CSS/XHR khác | Tùy chọn |
| Traditional Spider | Spider phát requests khám phá links | **Có** | Không |
| AJAX Spider | Browser-driven crawler tạo nhiều interactions | **Có** | Không |
| Active Scan | Scanner phát requests/payload theo policy | **Có, có thể có side effects** | **Không** |
| API security regression tests | Test harness phát assertions | Theo test plan | Tùy chọn mở rộng có quyền |

**ZAP Baseline** thường kết hợp **spider để thu traffic** và **passive scan để phân tích**, không phải "0 request" như tên passive có thể khiến người mới hiểu nhầm. Với thí nghiệm so sánh chuẩn, **năm GETs cố định** giúp kiểm soát khác biệt auth tốt hơn việc để hai crawlers tự tìm routes theo hai trạng thái rồi so số alert thô.

### 30.1. Vì sao không yêu cầu Active Scan?

Mục tiêu học tập là **auth/session coverage**, không phải phát payload để khai thác. Nếu mở rộng active DAST, cần **phạm vi explicit, timebox, rate cap, loại endpoints, fixtures reset, bảo vệ tài khoản và owner cho target**. Không chạy active scan trên production/third-party chỉ vì ZAP có nút tương ứng.

## 31. Tùy chọn: cấu hình ZAP Context và "Spider as User"

Sau khi nắm được hai lượt thủ công, người học có thể tìm hiểu **authenticated crawling** với ZAP trong một **context riêng**:

1. Tạo context chứa origin `http://127.0.0.1:8765` và đúng paths được phép.
2. Chọn **cookie-based HTTP session management** hoặc cấu hình phù hợp bản ZAP.
3. Cấu hình **authentication method** theo khả năng bản ZAP: với toy app, login là `POST /login` dùng form fields `username` và `password`. Một số phiên bản/UI yêu cầu request template, login indicators hoặc script tùy thiết kế app.
4. Tạo user `alice-blue` với **synthetic credential** và giới hạn lưu secret trong test project.
5. Định nghĩa **logged-in indicator** dựa trên response thực `GET /api/me` chứa actor Alice, và **logged-out indicator** trên `401 AUTH_REQUIRED`; phải xác minh cách ZAP áp indicators với authentication context cụ thể.
6. Kiểm một **authenticated request thật** nhận marker A trước khi chạy crawler dưới danh tính user.
7. Chỉ nếu có quyền crawl, sử dụng chức năng kiểu **Spider as User** hoặc Automation Framework job phù hợp, đặt route excludes và request budget.
8. Ghi spider requests **riêng** với nhóm 5 GETs của lab cơ bản; không so counts trực tiếp nếu traffic mix khác.

**Tên lựa chọn và authentication plugin/job schema khác theo phiên bản ZAP.** Đây là **workflow khái niệm cần xác minh trên bản cài**, không phải cấu hình tự động chạy được. Nếu không có cách cấu hình auth ổn định, **giữ bài thực hành chính bằng curl qua proxy** — nó vẫn tạo authenticated HTTP traffic để ZAP passive analysis xem được.

### 31.1. Một lỗi thường gặp khi "Spider as User"

ZAP có user name trong context nhưng thực tế mọi request tới protected API đều trả `401`/redirect. Crawler có thể báo đã "spider 25 URLs"; **không có bằng chứng đã đánh giá protected content**. Luôn xác nhận **positive-control response đúng actor/marker**, không chỉ label "as user".

## 32. Nếu dùng browser thay curl thì cần lưu ý gì?

ZAP có thể hỗ trợ launch test browser; khi đó:

- Browser phải đi qua **đúng proxy listener**, không dùng profile cá nhân.
- Cookie jar/session là của **browser profile**, không tự đồng bộ với cookie jar của curl.
- Với HTTPS thật, chỉ trust **ZAP CA trong test profile**; không tắt certificate verification.
- **Service worker, HTTP cache, client-side routes** có thể khiến request không phát ra mạng hoặc không hiện trong ZAP History.
- Browser có thể tự tải assets/CDN/SSO ngoài scope; không quét active những hosts đó.
- Đăng nhập có thể gửi extra requests/redirects nên cần tách **auth setup traffic** khỏi route comparisons.
- Sau khi đăng nhập, phải kiểm **GET /api/me** và marker đúng, không chỉ "giao diện hiện tên user".

Đối với bài local, dùng curl giúp **tập GET, actor và số requests cố định**, dễ dựng hai bảng so sánh. Browser phù hợp khi học viên chuyển lên SPA/CSRF/SSO workflows, nhưng cần cách ghi phức tạp hơn.

## 33. Thử vai trò thứ hai: Carol để phát hiện nhầm session giữa tenants

Đây là phần mở rộng an toàn trong **toy app local**, không sử dụng tài khoản thật:

```bash
# C1. Login Carol qua proxy vào cookie jar KHÁC.
curl -sS --proxy http://127.0.0.1:8080 \
  --noproxy "no-bypass.invalid" \
  --cookie-jar ./carol-lab.cookies \
  --data-urlencode "username=carol-red" \
  --data-urlencode "password=lab-only-carol" \
  http://127.0.0.1:8765/login

# C2. Positive control: order C thuộc Carol -> 200 + marker C.
curl -sS -i --proxy http://127.0.0.1:8080 \
  --noproxy "no-bypass.invalid" --cookie ./carol-lab.cookies \
  http://127.0.0.1:8765/api/orders/order-c

# C3. Negative control: Carol không sở hữu order A -> 403.
curl -sS -i --proxy http://127.0.0.1:8080 \
  --noproxy "no-bypass.invalid" --cookie ./carol-lab.cookies \
  http://127.0.0.1:8765/api/orders/order-a
```

| Actor | Own order | Other-tenant order | Điều chứng minh trong lab |
|---|---|---|---|
| Alice/blue | A: `200` + marker A | C: `403` | Guard của Alice |
| Carol/red | C: `200` + marker C | A: `403` | Guard của Carol |

Không hoán đổi/ghi đè `alice-lab.cookies` bằng `carol-lab.cookies`. Nếu hai actors dùng chung cookie jar, bạn có thể tưởng đang test Alice nhưng thực tế token cuối cùng thuộc Carol; đó là **test contamination**, không phải lỗ hổng sản phẩm. Ghi đúng run ID, actor và cookie jar reference riêng (không ghi token).

## 34. Ma trận coverage đa actor và phân loại trạng thái

| Route / actor | Anonymous | Alice/blue | Carol/red |
|---|---|---|---|
| `GET /health` | `200` public | `200` public | `200` public |
| `GET /api/public-catalog` | `200` public | `200` public | `200` public |
| `GET /api/me` | `401` | `200` Alice | `200` Carol |
| `GET /api/orders/order-a` | `401` | `200` A | `403` |
| `GET /api/orders/order-c` | `401` | `403` | `200` C |

**Một security regression plan thật** phải bổ sung cả **method-level/field-level controls** (PATCH price, owner fields...), workflow states, lỗi concurrency và business policies nếu relevant; toy app không có các endpoints ấy nên không đưa chúng vào kết luận PASS.

## 35. False negative do thiếu authentication: tình huống có cấu trúc

**Tình huống giả định:** Scanner chạy một lượt DAST không xác thực; `/api/orders/order-a` trả `401`, ZAP không có alert nào liên quan tới order response. Report ghi "Orders API: 0 vulnerabilities".

**Sai ở đâu?**

1. Route đã được **chạm** nhưng **dữ liệu/order response không hiển thị**.
2. Không có auth session nên không thấy `Cache-Control` và body của private order response, không thể đánh giá object fields.
3. Passive scanner không tự chuyển sang Alice chỉ vì đã thấy URL `/api/orders/order-a`.
4. Không có alert có thể đến từ **không đủ cơ hội quan sát**, không phải detector chứng minh API sạch.
5. Ngay cả khi authenticated, chỉ xem owner response vẫn chưa thử authorization negative controls và business logic.

**Kết luận đúng:** `protected_content_not_assessed_as_authenticated`; lên kế hoạch lượt B với actor test, routes/roles và positive controls.

## 36. False assurance do "login thành công" nhưng session không được dùng

Một lỗi phổ biến ở automation:

```text
POST /login               -> 200 {"login":"ok","actor":"alice-blue"}
GET /api/me               -> 401 {"error":"AUTH_REQUIRED"}
GET /api/orders/order-a   -> 401 {"error":"AUTH_REQUIRED"}
Scanner says: Authenticated scan completed
```

Đây **không phải authenticated coverage** vì requests sau login không gửi/lưu session hợp lệ. Nguyên nhân có thể là:

- Client không lưu `Set-Cookie`.
- Cookie `Domain/Path/SameSite/Secure` không phù hợp browser/test URL.
- Auth token được lưu ở nơi khác, request header `Authorization` không được gắn.
- Session đã hết hạn, bị rotate hoặc server restart.
- ZAP auth verification indicators sai.
- Authentication method chỉ chạy với route login nhưng không được áp cho crawler.
- SSO redirect trả `200` HTML login page thay vì API JSON.

**Lệnh curl mẫu trong bài dùng `--cookie-jar` khi login và `--cookie` khi GET** để hiển thị sự khác biệt. Kết luận phải dựa trên **response actor + marker**, không dựa trên nhãn "authenticated" trong tool.

## 37. False positive khi so cảnh báo: route và dữ liệu khác nhau

Giả sử lượt B có nhiều alerts hơn A:

| Quan sát | Giả thuyết hợp lý | Việc cần kiểm |
|---|---|---|
| B có alert về cookie từ `POST /login` | Run A không tạo session cookie | Cookie có nhạy cảm không, HTTPS/flags thế nào? |
| B có alert trên JSON private response | A chỉ thấy `401` response khác | Raw HTTP và data classification |
| B ít alerts hơn A | A có HTML login/public page khác | MIME, route mix, filters, rule exclusions |
| B có nhiều instances cùng rule | Cùng middleware config ảnh hưởng nhiều routes | Dedup theo root cause |
| A không có alert authorization | Passive scan không so actor/object | Cần negative-control API tests riêng |
| B có false positive do response giả lập | Toy app/header không đại diện production | Triage theo môi trường, không đóng bừa |

**Risk** là mức do rule scanner gán; **confidence** là độ tin cậy rule đối với detection; **business impact** cần đánh giá dữ liệu, tài khoản và workflow thực. Không so "5 High vs 2 Medium" thành một tỉ lệ hiệu quả DAST nếu không có root-cause triage và coverage.

## 38. Trường hợp không có alerts ở cả hai lượt vẫn có kết quả học tập

Báo cáo như sau có thể **hoàn toàn hợp lệ**:

| Trường | Anonymous | Authenticated Alice |
|---|---|---|
| ZAP passive queue | Complete | Complete |
| Required GET requests | 5/5 observed | 5/5 observed |
| Public responses | 2/2 expected | 2/2 expected |
| Protected positive responses | 0/2, expected anonymous | 2/2 |
| Cross-tenant negative controls | Not assessed | 1/1 |
| ZAP alerts | 0 observed | 0 observed |

**Chỉ được viết "0 alerts trong những messages/rules đã xem"**, không viết "0 vulnerabilities của ứng dụng". Đây là bài tập về **khác biệt vùng quan sát và kiểm soát auth**, không phải bài thi có số alerts bắt buộc.

## 39. Run manifest: giữ hai lượt so sánh được và kiểm toán được

Tạo một mẫu manifest cho mỗi lượt. Ví dụ dưới đây là **schema nội bộ minh họa**, không phải định dạng JSON gốc của ZAP:

```yaml
# Ví dụ đã điền bằng dữ liệu GIẢ ĐỊNH, không phải report scan thực.
experiment_id: dast-auth-comparison-lab
target:
  origin: "http://127.0.0.1:8765"
  application: "python-stdlib-toy-app"
  source_revision: "<LOCAL_LAB_SOURCE_REVISION_OR_HASH>"
  runtime_identity: "<SAME_SERVER_PROCESS_BOTH_RUNS>"
tool:
  scanner: OWASP_ZAP
  version: "<PINNED_ZAP_VERSION>"
  mode: "intercepting-proxy-plus-passive"
  proxy: "127.0.0.1:8080"
  active_scan: false
run_a:
  id: DAST-ANON-01
  actor: anonymous
  required_get_routes: 5
  authenticated_requests: 0
  auth_boundary_expected: ["/api/me", "/api/orders/order-a", "/api/orders/order-c"]
run_b:
  id: DAST-ALICE-01
  actor: alice-blue
  test_cookie_jar_ref: "<PRIVATE_LOCAL_TEST_JAR>"
  required_get_routes: 5
  auth_preflight: "POST /login then GET /api/me"
  expected_positive_markers: [alice-blue, SYNTHETIC_ORDER_A]
  expected_negative_control: "GET /api/orders/order-c -> 403"
required_for_both:
  - "record exact method/status/body oracle"
  - "verify proxy History has all required messages"
  - "verify passive queue drained before report"
  - "redact session cookies and credentials"
observed_results: "<FILL_ONLY_AFTER_REAL_LAB>"
```

**Không ghi password/token vào manifest.** Khi chuyển mô hình sang staging có build từ CI, thay `source_revision` bằng **full Git SHA**, thêm **immutable artifact digest/config revision** và scan/deployment identities. Nếu hai runs dùng **khác image/config**, không thể quy toàn bộ chênh lệch findings cho authentication.

## 40. Record từng HTTP observation thay vì chỉ ghi "run thành công"

Mỗi dòng quan sát nên chứa:

| Trường | Ví dụ tổng hợp | Tại sao cần |
|---|---|---|
| `run_id` | `DAST-ALICE-01` | Tách hai lượt |
| `actor` | `alice-blue` | Ai có session? |
| `route_method` | `GET /api/orders/order-a` | So đúng behavior |
| `expected_status` | `200` | Test oracle |
| `actual_status` | `200` | Tránh suy từ tên route |
| `expected_marker` | `SYNTHETIC_ORDER_A` | Chứng minh data thuộc đúng actor |
| `marker_observed` | `true` | Không chỉ đếm 200 |
| `auth_valid` | `true` | Phân biệt 401 do session fail |
| `zap_history_ref` | `private-history-1042` | Evidence có thể đối chiếu |
| `passive_queue_done` | `true` | Report không xuất sớm |
| `classification` | `AUTHENTICATED_POSITIVE` | Coverage không đếm nhầm |

Lưu **request/response đã redact** trong kho được cấp quyền, không dùng screenshot/raw HAR công khai. Với local toy, có thể ghi nhận từ cửa sổ ZAP; với CI thật, event/response parser phải được validate theo version schema.

## 41. JSON kết quả so sánh — minh họa cách máy hóa

Một hệ đánh giá nội bộ có thể nhận dữ liệu dạng:

```json
{
  "experimentId": "dast-auth-compare-01",
  "target": "http://127.0.0.1:8765",
  "sameApplicationRevision": true,
  "runs": [
    {
      "runId": "DAST-ANON-01",
      "actor": "anonymous",
      "observedRequiredGetRoutes": 5,
      "totalRequiredGetRoutes": 5,
      "publicAssertionsPassed": 2,
      "publicAssertionsRequired": 2,
      "anonymousBoundaryAssertionsPassed": 3,
      "anonymousBoundaryAssertionsRequired": 3,
      "privatePositiveAssertions": "NOT_APPLICABLE",
      "passiveQueue": "complete",
      "alerts": "OBSERVE_NOT_PRESCRIBED"
    },
    {
      "runId": "DAST-ALICE-01",
      "actor": "alice-blue",
      "observedRequiredGetRoutes": 5,
      "totalRequiredGetRoutes": 5,
      "publicAssertionsPassed": 2,
      "publicAssertionsRequired": 2,
      "privatePositiveAssertionsPassed": 2,
      "privatePositiveAssertionsRequired": 2,
      "crossTenantNegativeAssertionsPassed": 1,
      "crossTenantNegativeAssertionsRequired": 1,
      "passiveQueue": "complete",
      "alerts": "OBSERVE_NOT_PRESCRIBED"
    }
  ],
  "evaluation": "EXPECTED_IF_REAL_OBSERVATIONS_MATCH"
}
```

**JSON trên là dữ liệu mẫu để người học hiểu schema, không phải JSON report do ZAP sinh ra.** Không feed thẳng vào chính sách release nếu không có bằng chứng HTTP, tool health, provenance và approval; các trường bool/counters trong hệ thật phải được tạo từ **verified events** chứ không tự điền bằng tay.

### 41.1. So chênh lệch thật nhưng giữ mẫu số

Nếu cả A và B đều chạm 5 GETs, đừng nói B có "coverage +40%" chỉ vì có 2 private responses mới mà không nêu định nghĩa. Hãy báo **"Authenticated positive: A không áp dụng/0 quan sát, B đạt 2/2"**; **"Anonymous boundary: A 3/3, B không áp dụng"**; và **"Cross-tenant negative: B 1/1"**. Báo **số lượt và tổng số assertions** để người đọc không hiểu nhầm phần trăm.

## 42. Khi chuyển từ toy app sang ứng dụng thật

Trong hệ thật, authentication thường phức tạp hơn HTTP form/cookie:

- **Bearer token/OAuth/OIDC:** token có expiration, audience, scopes, refresh và IdP.
- **SSO redirects:** login flow có thể đi sang host ngoài scope; tuyệt đối không tự active scan IdP.
- **CSRF tokens:** state-changing methods cần token/origin checks, một số token dùng một lần.
- **MFA:** cần cơ chế test identity được chủ sở hữu phê duyệt, không bypass production security.
- **SPA frontend:** authenticated API calls chỉ xảy ra sau render/interaction; spider đơn giản có thể bỏ qua.
- **GraphQL:** một URL có nhiều operations; phải đo operation+role coverage, không chỉ path.
- **WebSocket:** handshake và message frames có kiểm chứng riêng, không mặc định HTTP passive rules xử lý hết.
- **Multi-tenant:** cần tách accounts/session jars/fixtures và xác minh object/field ownership.
- **Caching:** gateway/CDN có thể trả personalized response khác theo cookie/headers.

**Không copy credential thật vào ZAP context, curl command history hoặc repository.** Dùng secret store cho CI, ephemeral test identities, TLS validation và least privilege. Đối với DAST đa tài khoản, nên có matrix **actor × tenant × method × object × business state**.

## 43. CI/CD: đưa hai lượt DAST thành các giai đoạn có gate rõ

Một workflow phù hợp:

```mermaid
flowchart TD
    A["Build commit SHA + immutable test artifact"] --> B["Deploy isolated staging + fixtures"]
    B --> C{"Target identity và health PASS?"}
    C -- "Không" --> X["BLOCKED - environment"]
    C -- "Có" --> D["Run anonymous bounded traffic through ZAP"]
    D --> E{"Public + auth-boundary coverage đủ?"}
    E -- "Không" --> Y["BLOCKED / NOT_ASSESSED"]
    E -- "Có" --> F["New clean authenticated test session"]
    F --> G["Login test actor + /api/me positive control"]
    G --> H{"Actor/session confirmed?"}
    H -- "Không" --> Y
    H -- "Có" --> I["Run same route set + negative authorization checks"]
    I --> J{"Oracles và passive queue đủ?"}
    J -- "Không" --> Y
    J -- "Có" --> K["Normalize and triage scanner/test findings"]
    K --> L{"Confirmed blocking violation?"}
    L -- "Có" --> M["FAIL + owner + remediation"]
    L -- "Không" --> N["PASS scoped DAST stage + retain evidence"]
    N --> O["Combine Semgrep/CodeQL + broader tests"]
```

**PASS scoped DAST stage không phải chứng nhận toàn ứng dụng an toàn.** Một pipeline vẫn có thể cần SAST CodeQL/Semgrep, dependency checks, authorization regression trên nhiều roles, active checks trong môi trường được phép, risk acceptance review và release approvals.

### 43.1. Vì sao phải fail closed khi không đăng nhập được?

Nếu CI coi `401` từ protected endpoint là "not vulnerable" và vẫn PASS, một thay đổi SSO/session làm mọi authenticated checks mất hiệu lực mà pipeline **đẹp lên**. Khi auth preflight sai, ghi **BLOCKED_AUTH**, không cho finding "biến mất" được diễn giải thành fix.

## 44. Pseudocode policy gate cho hai lượt

```python
# CONCEPTUAL POLICY, không phải Python đã chạy trong bài.
def evaluate(anonymous, alice, required):
    if not anonymous["scanner_ok"] or not alice["scanner_ok"]:
        return "BLOCKED_SCANNER"
    if anonymous["target_digest"] != alice["target_digest"]:
        return "BLOCKED_ARTIFACT_MISMATCH"
    if not anonymous["queue_drained"] or not alice["queue_drained"]:
        return "BLOCKED_PASSIVE_QUEUE"
    if anonymous["history_required_get_count"] != 5:
        return "BLOCKED_ANON_COVERAGE"
    if alice["history_required_get_count"] != 5:
        return "BLOCKED_AUTH_COVERAGE"
    if not anonymous["public_oracles_ok"]:
        return "BLOCKED_PUBLIC_RESPONSE"
    if not anonymous["all_protected_denied_without_cookie"]:
        return "FAIL_AUTHENTICATION_BOUNDARY"
    if not alice["login_validated_with_actor_marker"]:
        return "BLOCKED_AUTH_SETUP"
    if not alice["owner_private_positive_oracles_ok"]:
        return "BLOCKED_OR_FAIL_REQUIRES_TRIAGE"
    if not alice["cross_tenant_negative_oracle_ok"]:
        return "BLOCKED_OR_FAIL_REQUIRES_TRIAGE"
    if required["confirmed_blocking_vulnerabilities"]:
        return "FAIL"
    return "PASS_SCOPED_DAST"
```

**Giới hạn của pseudocode:** nó giả sử tất cả bools/counters đã được **xác minh bằng raw HTTP, scope, actor và deployment**, và không tự phát hiện/authenticate. Trong ứng dụng thật, nếu positive response chứa sai marker của tenant khác, đó có thể là **confirmed authorization issue** cần FAIL; nếu test session mất hiệu lực, đó là **BLOCKED**. Phải phân loại nguyên nhân, không dùng mã trả về chung để che sai lệch.

## 45. Hướng dẫn giải thích chênh lệch kết quả với team phát triển

Khi báo cáo, diễn giải gọn:

> Lượt anonymous quan sát 2 public responses và 3 authentication-denied responses; không có bằng chứng về private response của Alice. Lượt authenticated có login positive control, xem 2 protected positive responses của Alice và một cross-tenant denial của Alice với Carol. Hai lượt dùng cùng toy app revision và passive rules. Sự khác biệt nằm ở **mức độ quan sát do authentication**, không đủ để kết luận hệ thống đã/không có mọi vulnerability.

Trong hệ thật, thêm **security impact**, case IDs, evidence refs và remediation owner nếu có finding hợp lệ. Không chia sẻ raw bearer tokens; mô tả dữ liệu theo classification và marker được phép.

### 45.1. Khi authenticated scan tìm được thêm alerts

Có thể là **expanded attack surface**, không phải ứng dụng đột nhiên kém an toàn. Dùng dữ liệu để ưu tiên:

1. Alert nào chỉ có trên private HTML/JSON sau login?
2. Finding có liên quan user data, token hoặc tài khoản không?
3. Có bị trùng cùng root cause trên nhiều endpoints không?
4. SAST Semgrep/CodeQL có chỉ ra nơi sinh header/SQL/DOM sink không?
5. Có test/reproducer an toàn và fix verification trên đúng artifact không?

Đừng lấy **tỷ lệ alerts/run** làm tỷ lệ thực của vulnerabilities nếu hai runs có số HTTP messages khác nhau.

## 46. Kết hợp SAST với hai lượt DAST mà không nhầm khả năng

**Semgrep/CodeQL** phân tích source code để tìm patterns hoặc dataflow paths; **ZAP** quan sát response runtime. Các câu hỏi có thể chia:

| Hiện tượng | DAST cần chứng minh | SAST cần xem |
|---|---|---|
| Anonymous bị `401` trên `/api/orders/order-a` | Auth boundary trong runtime cụ thể | Middleware/security filter gắn route |
| Alice xem đúng order A | Có đúng session/actor/tenant, body marker | Data access/query guard thực thi owner |
| Alice bị `403` trên order C | Không lộ marker và không thay state | Authorization checks không bị bỏ qua |
| Private response thiếu cache policy | Header thực sau login, data sensitivity | Cache/security header config ở app/gateway |
| Session cookie thiếu flags | `Set-Cookie` từ login response, HTTPS context | Session config và proxy rewrite |
| Có source path nguy hiểm nhưng ZAP không alert | DAST có từng gọi route/sink hợp lệ chưa? | Semgrep rule/CodeQL source-to-sink & reachability |

**Không coi toy Python server là bài kiểm Semgrep/CodeQL thực tế**: các tools không nhất thiết có rules tạo findings từ demo an toàn này, và module mục tiêu có thể dùng Java/Spring. Ý nghĩa là **so sánh hai dạng bằng chứng và cách xác minh**. Trong CI thật phải giữ source SHA/rulepack và target artifact digest nhất quán.

## 47. Troubleshooting: triệu chứng, nguyên nhân và hành động an toàn

| Triệu chứng | Nguyên nhân có thể | Cách xác minh |
|---|---|---|
| `curl` báo connection refused trên `8765` | Python demo server chưa chạy/port khác | Xem terminal server, kiểm `GET /health` trực tiếp |
| `curl` báo connection refused trên `8080` | ZAP listener off/port sai | Kiểm Proxy listener, không mở ra Internet |
| Response có nhưng ZAP History trống | Loopback bypass hoặc request đi trực tiếp | Dùng `--proxy` và `--noproxy`, xem History filters |
| Anonymous order trả `200` marker A | Cookie vô tình được gửi hoặc app khác phiên bản | Kiểm raw request Cookie và source code/server process |
| Login trả `401` | Sai username/password hoặc URL/method | Kiểm synthetic credentials/`POST /login` |
| Login `200` nhưng /api/me `401` | Cookie jar không được lưu/gửi, server restart | Kiểm `--cookie-jar`/`--cookie` và test actor preflight |
| Alice order A trả `403` | Token thuộc Carol hoặc ownership map sai | Dùng `/api/me` và riêng cookie jar |
| Alice order C trả `200` marker C | Có thể đang dùng Carol session hoặc app có authorization regression | Kiểm actor, process version, negative-control evidence |
| Có History nhưng ít alerts | Passive rules/version/response types hoặc thiếu coverage | Đợi queue, đọc rule config và raw HTTP |
| `0 alerts` với queue pending | Report xuất quá sớm | Chờ queue hoặc ghi incomplete |
| `429`/`503` hoặc timeout nhiều | Quá tải, rate limit hoặc target lỗi | Dừng tăng tải, kiểm health và budget |
| Browser/curl đang dùng HTTPS thật báo certificate error | CA test chưa trusted hoặc upstream chain lỗi | Dùng truststore test, không `-k`/disable verify |
| Spider báo nhiều URLs nhưng protected đều `401` | Auth context chưa hợp lệ | Positive-control actor marker trước khi spider |
| Report bị trộn Alice/Carol | Dùng một ZAP session, cookie jar hoặc run ID không rõ | Tách runs, kiểm timestamps và provenance |
| Lab sau restart trả `401` cho cookie cũ | Toy app chỉ lưu session trong RAM | Login lại qua ZAP, ghi run mới nếu cần |
| Không tìm thấy python3 | Windows launcher/installation khác | Dùng `py -3` hoặc Python 3 được quản lý |

**Trình tự chẩn đoán:** (1) đúng process/port; (2) request đi qua ZAP; (3) đúng actor; (4) đúng route/status/body; (5) queue/report; (6) alerts. Không điều chỉnh ngẫu nhiên nhiều tầng cùng lúc; từng bước đều phải có evidence.

## 48. Rubric đánh giá bài thực hành

| Hạng mục | Trọng số minh họa | Tiêu chí đạt |
|---|---:|---|
| Phạm vi và an toàn dữ liệu | 15 điểm | Local only, synthetic accounts, không lộ tokens |
| Setup/scan health | 15 điểm | ZAP proxy History đúng 5 GETs/lượt, passive queue complete |
| Anonymous evidence | 15 điểm | 2 public `200`, 3 protected `401`; request không auth |
| Authenticated evidence | 20 điểm | Login/`/api/me` hợp lệ; Alice order A `200` marker A |
| Authorization negative | 10 điểm | Alice→Carol order `403` và không có marker C |
| Coverage/alert interpretation | 15 điểm | Nêu rõ denominators, risk/confidence, không suy 0 alerts |
| Kết luận và cải tiến | 10 điểm | Phân biệt scope, SAST/DAST, CI/CD gate và cleanup |
| **Tổng** | **100 điểm** | Rubric học tập, không phải policy của tổ chức |

**Không trừ điểm vì công cụ không tạo một alert cố định** nếu người học đã chứng minh đúng traffic, queue hoàn tất, coverage và đưa ra kết luận không vượt bằng chứng. Ngược lại, screenshot chứa cookie/token thật dù chỉ từ lab phải được xử lý để tránh tạo thói quen báo cáo thiếu an toàn.

## 49. Bài tập biến thể A: cố ý thiếu cookie ở một GET để kiểm mức tin cậy

**Mục tiêu:** nhận biết giả định sai "đăng nhập một lần thì mọi request sau đó đều authenticated".

### 49.1. Thực hành trong toy lab

1. Login Alice bằng lệnh B0 và xác minh `GET /api/me` **có cookie** trả `200`.
2. Chạy thêm `GET /api/orders/order-a` **không có `--cookie`** qua ZAP (như A4).
3. Quan sát `401 AUTH_REQUIRED` ở request mới.
4. Ghi hai exchange cùng host/method/path nhưng **request auth state khác nhau**.
5. Đưa tình huống vào ma trận, không cộng request không cookie vào Alice positive coverage.

**Kết luận mong đợi:** lượt B chỉ hoàn chỉnh khi những requests bắt buộc đều gửi session hợp lệ; một `401` có chủ ý để học cách debug **không là thất bại security** của server và không chứng minh lỗ hổng đã hết.

### 49.2. Tiêu chí nghiệm thu

Ghi rõ `expected 401 from deliberately unauthenticated request`, actor/session condition và vì sao nó **không** được dùng làm bằng chứng private endpoint đã được DAST kiểm sâu.

## 50. Bài tập biến thể B: bổ sung Carol và đối chiếu hai negative controls

**Mục tiêu:** chứng minh actor identity là một phần của oracle.

1. Dùng `carol-lab.cookies` riêng, login Carol bằng synthetic credentials.
2. Đọc order C, xác nhận `SYNTHETIC_ORDER_C` và tenant red.
3. Dùng **cùng Carol cookie** đọc order A, xác nhận `403` và không có marker A.
4. Đối chiếu với Alice positive A và negative C.
5. Nêu rõ **hai actor/tenant được kiểm**, không kết luận mọi role đã được kiểm.
6. Nếu đổi nhầm cookie jars, ghi đây là **test setup error**, không vội tạo vulnerability ticket.

**Câu hỏi mở rộng:** Nếu một endpoint trả `200` nhưng body là một JSON error như `{"error":"AUTH_REQUIRED"}`, nên dựa vào gì để tính coverage? Đáp án: cần **content type, body schema, actor/object marker và authorization oracle**, không chỉ status.

## 51. Bài tập biến thể C: phân tích report có số alert khác nhau

Dữ liệu **giả định**, không phải ZAP output thực:

| Run | HTTP messages in scope | Private valid responses | Alert occurrences | Unique reviewed issues |
|---|---:|---:|---:|---:|
| Anonymous | 5 | 0 | 1 | Chưa review |
| Alice | 6 (gồm login) | 2 | 4 | Chưa review |
| Carol | 3 (login + 2 orders) | 1 | 2 | Chưa review |

**Nhiệm vụ:**

1. Có thể kết luận "Alice có 4 lỗ hổng, anonymous có 1" không?
2. Vì sao số HTTP messages khác nhau ảnh hưởng alert count?
3. Alerts nào có thể liên quan response login/cookie so với order content?
4. Nêu tối thiểu ba trường cần đọc từ một alert để review.
5. Nếu ZAP report của Alice xuất khi passive queue còn pending, số 4 có đáng tin không?
6. Sắp xếp ưu tiên tiếp theo: auth verification, coverage, raw evidence, risk review hay đổi severity theo số lượng?

### 51.1. Gợi ý đáp án

**Không thể** coi raw alert occurrences là số root causes hoặc số vulnerabilities. Alice có request login và private responses mà anonymous không có; cùng rule có thể lặp lại ở nhiều URLs. Cần **rule ID, URL/method, evidence, risk/confidence, actor, response type, data sensitivity**, rồi dedup/triage. Queue pending khiến result chưa hoàn tất; trước khi xếp severity cần xác minh **scan health và coverage**, sau đó đánh giá từng finding theo impact.

## 52. Gherkin: tiêu chí kiểm chứng cả hai lượt DAST

```gherkin
Feature: So sánh DAST anonymous và authenticated trên local lab

  Scenario: Proxy không bị bypass với request local
    Given ZAP proxy listener chạy tại 127.0.0.1:8080
    And demo app chạy tại 127.0.0.1:8765
    When test client gọi GET /health qua ZAP
    Then ZAP History có một HTTP exchange mới đúng origin và method
    And response chứa SYNTHETIC_HEALTH_OK

  Scenario: Anonymous quan sát được public content
    Given không có Cookie lab_session trong request
    When client gọi GET /api/public-catalog
    Then response là 200 và có public catalog
    And route được tính vào public coverage

  Scenario: Anonymous không thấy dữ liệu đơn hàng riêng tư
    Given client chưa đăng nhập và không có lab_session cookie
    When client gọi GET /api/orders/order-a
    Then response là 401 với AUTH_REQUIRED
    And không chứa SYNTHETIC_ORDER_A
    And order content được ghi NOT_ASSESSED_AS_AUTHENTICATED

  Scenario: Login success chưa tự xác minh authenticated scan
    Given client đã POST /login với synthetic Alice credentials
    When client gọi GET /api/me với cookie jar hợp lệ
    Then response là 200 và actor bằng alice-blue
    And chỉ sau đó authenticated route coverage mới được đánh giá

  Scenario: Alice xem được order thuộc quyền
    Given Alice có session hợp lệ và positive control thành công
    When Alice gọi GET /api/orders/order-a
    Then response là 200
    And body có SYNTHETIC_ORDER_A
    And không có dữ liệu của tenant red

  Scenario: Alice không đọc được order của Carol
    Given Alice đã được xác minh bằng actor marker
    When Alice gọi GET /api/orders/order-c
    Then response là 403
    And không có SYNTHETIC_ORDER_C
    And test được ghi là negative authorization assertion

  Scenario: Cookie jar bị bỏ qua khiến authenticated route không được đánh giá
    Given Alice đã đăng nhập bằng một request riêng
    When client gửi GET /api/orders/order-a không kèm cookie
    Then response là 401
    And request này không được tính như Alice authenticated positive coverage

  Scenario: Passive scan queue phải hoàn thành
    Given cả hai lượt đã ghi đủ các HTTP exchanges bắt buộc
    And ZAP passive scan queue còn pending messages
    When người học chuẩn bị export report
    Then report được ghi INCOMPLETE hoặc chờ xử lý theo timeout policy
    And không tự suy zero vulnerabilities từ report chưa hoàn tất

  Scenario: Không có alerts vẫn có thể kết luận coverage hợp lệ
    Given scan health và required routes cho cả hai lượt đều PASS
    And không có ZAP passive alerts
    When học viên viết kết luận
    Then kết luận chỉ đề cập rules và traffic đã quan sát
    And không tuyên toàn bộ ứng dụng không có lỗ hổng

  Scenario: Lượt authenticated không chạy trên artifact khác
    Given anonymous run dùng app revision r1
    And authenticated run dùng app revision r2
    When so sánh differences giữa hai runs
    Then hệ thống ghi ARTIFACT_MISMATCH
    And không quy toàn bộ differences cho authentication state

  Scenario: CI không fail-open khi login test thất bại
    Given positive control GET /api/me trả 401 trong lượt authenticated
    When release gate tính các security results bắt buộc
    Then authenticated stage trả BLOCKED_AUTH
    And gate không PASS vì private endpoint không có alert

  Scenario: Session artifacts được xử lý đúng sau lab
    Given cookie jars của Alice và Carol chứa test session tokens
    When học viên kết thúc lab
    Then cookie jars và ZAP project có raw secrets được xóa hoặc bảo vệ theo policy
    And không có secrets bị commit vào repository
```

**Gherkin là acceptance criteria chưa tự thực thi**, cần step definitions, request adapter, expected markers và report parser đúng phiên bản công cụ. Không tự báo "12 scenarios đã PASS" nếu học viên chưa chạy kiểm chứng thực tế.

## 53. Thu hồi test session và dọn dữ liệu sau bài lab

Mặc dù các tài khoản chỉ là synthetic, vẫn phải thực hành quản lý dữ liệu nhạy cảm đúng:

1. Dừng gửi requests và bảo đảm **passive queue** đã được xử lý hoặc báo incomplete.
2. Kiểm tra các files đang lưu ở đâu: `alice-lab.cookies`, `carol-lab.cookies` và ZAP project/report exports.
3. Ghi kết luận/ma trận với **cookie values bị redact** trước khi chia sẻ.
4. Nếu sử dụng **temporary ZAP session**, đóng session theo chính sách; nếu session đã lưu thì bảo vệ/xóa theo retention.
5. Đóng toy Python process ở terminal bằng thao tác dừng thông thường.
6. Sau khi server dừng, session tokens trong RAM hết giá trị; không vì thế mà giữ raw cookie jar ở nơi công khai.
7. Xóa file cookie jar **chỉ trong thư mục lab đã xác minh**; không dùng lệnh xóa wildcard rộng.
8. Nếu dùng browser test, xóa/tắt profile hoặc xóa riêng cookies và cache theo policy.
9. Không cần nhập CA vì lab là HTTP loopback; nếu có lab HTTPS riêng, thu hồi **test CA trust** khỏi profile đã import.
10. Xác nhận không có lệnh, data dumps hoặc tokens từ demo vô tình được commit vào repository.

### 53.1. Ví dụ dọn cookie jars cho từng shell

```bash
# Bash/Linux/macOS: chỉ chạy trong thư mục lab đã kiểm tra đường dẫn.
rm -f -- ./alice-lab.cookies ./carol-lab.cookies
```

```powershell
# Windows PowerShell: chỉ xóa đúng hai file synthetic cookie jar.
Remove-Item -LiteralPath ".\alice-lab.cookies" -ErrorAction SilentlyContinue
Remove-Item -LiteralPath ".\carol-lab.cookies" -ErrorAction SilentlyContinue
```

**Không thực hiện các lệnh cleanup này trong quá trình soạn tài liệu**. Chúng chỉ dành cho học viên thực hành **sau khi kiểm lại working directory**. Không xóa toàn bộ thư mục home/profile, session/project của người khác, hay dữ liệu cần giữ cho audit chưa được phê duyệt.

## 54. Một trang kết luận mẫu cho học viên nộp

Một báo cáo tốt có thể viết theo cấu trúc sau (đoạn điền mẫu, **không được coi là kết quả đã chạy**):

```text
MỤC TIÊU
  So sánh những HTTP responses mà DAST nhìn thấy khi anonymous
  so với khi dùng synthetic session của alice-blue.

TARGET VÀ CÔNG CỤ
  Target: http://127.0.0.1:8765 (local Python lab)
  ZAP: <version> | Proxy: 127.0.0.1:8080
  Run IDs: DAST-ANON-01 và DAST-ALICE-01
  Same app revision/process: <validated yes/no>

ANONYMOUS
  Required GET requests observed: <n>/5
  Public responses passed: <n>/2
  Protected 401 boundaries passed: <n>/3
  Passive queue: <complete/incomplete>

AUTHENTICATED ALICE
  Login POST /login: <status, actor>
  Positive GET /api/me: <status, actor>
  Private positive GET /api/orders/order-a: <status, marker>
  Negative GET /api/orders/order-c: <status, no marker C?>
  Required GET requests observed: <n>/5
  Passive queue: <complete/incomplete>

ALERT TRIAGE
  Rule/evidence (if any): <redacted references>
  Findings/FP/NEEDS_REVIEW: <actual disposition>
  Do not infer exploitation from a passive alert alone.

KẾT LUẬN VÀ GIỚI HẠN
  Difference in authenticated route visibility: <verified evidence>
  Not assessed: other roles, methods, active vulnerabilities, business flows
  Next tests: API authorization matrix, SAST Semgrep/CodeQL, CI regression
  Cleanup: <cookie jars/session/CA if used>
```

Nếu không thể thu traffic đúng proxy hoặc login không hiệu lực, nộp **báo cáo thiếu điều kiện với nguyên nhân `BLOCKED`** thay vì điền trước kết quả kỳ vọng vào ô "observed". Người học nên phân biệt rõ **expected**, **observed** và **inferred** trong mọi nhận định.

## 55. Checklist nghiệm thu chi tiết

### 55.1. An toàn và chuẩn bị

- [ ] Chỉ dùng server local `127.0.0.1` hoặc staging do mình sở hữu/được phép.
- [ ] Không dùng dữ liệu cá nhân, tài khoản khách hàng hoặc mật khẩu production.
- [ ] Đã hiểu toy app không phải mã triển khai an toàn cho production.
- [ ] ZAP Proxy listener bind loopback và đúng cổng.
- [ ] Không bật active scan/fuzzer ngoài phạm vi bài.
- [ ] Không dùng shell/script để chạy scan nhiều host hoặc bypass quota.
- [ ] Hai lượt dùng cùng source/app process và rule configuration.
- [ ] Hai ZAP sessions/run IDs được cô lập để không trộn reports.
- [ ] Có cách xóa hoặc bảo vệ cookie jars, History và report exports.

### 55.2. Kết quả anonymous

- [ ] Năm GET requests cần thiết đã đi qua **ZAP History**, không bypass.
- [ ] Request anonymous không có `lab_session` hoặc auth header.
- [ ] `GET /health` trả `200` đúng marker.
- [ ] `GET /api/public-catalog` trả `200` đúng public payload.
- [ ] `GET /api/me` trả `401 AUTH_REQUIRED`.
- [ ] `GET /api/orders/order-a` trả `401` và không có marker A.
- [ ] `GET /api/orders/order-c` trả `401` và không có marker C.
- [ ] Không gọi `401` là kiểm thử đầy đủ private business flow.
- [ ] Scan health/queue đã hoàn tất hoặc được ghi incomplete.

### 55.3. Kết quả authenticated Alice

- [ ] `POST /login` có response đúng test user Alice.
- [ ] `alice-lab.cookies` chỉ chứa test session và được giữ riêng.
- [ ] `GET /api/me` trả actor `alice-blue`/tenant blue.
- [ ] Hai public routes vẫn có response đúng.
- [ ] `GET /api/orders/order-a` trả `200` với `SYNTHETIC_ORDER_A`.
- [ ] `GET /api/orders/order-c` trả `403` và không chứa `SYNTHETIC_ORDER_C`.
- [ ] `403` có positive-control Alice hợp lệ, không bị nhầm với `401`.
- [ ] Năm GET requests cùng tập route với anonymous đã được ghi nhận.
- [ ] Scan queue hoàn tất; không có timeout/rate limit làm sai coverage.
- [ ] Các request bảo vệ được phân loại là authenticated/denied đúng ngữ nghĩa.

### 55.4. Đọc alerts và so sánh

- [ ] Hai lượt dùng cùng ZAP version/passive rules/thresholds.
- [ ] Không kết luận app safe chỉ vì run anonymous có `0 alerts`.
- [ ] Khi so alerts, đọc rule ID/risk/confidence/URL/evidence.
- [ ] Không đếm occurrences trùng thành số lỗ hổng logic.
- [ ] Cookie thiếu `Secure` ở HTTP toy lab được hiểu theo đúng lab context.
- [ ] DAST passive không bị mô tả là tự chạy authorization negative tests.
- [ ] Đo public response coverage riêng với authenticated/private coverage.
- [ ] Có mẫu số cho cặp actor-route positive và negative tests.
- [ ] Ghi các routes/roles/methods chưa có cơ hội quan sát là `NOT_ASSESSED`.
- [ ] Nếu login/proxy lỗi, report `BLOCKED` thay vì PASS.
- [ ] Nếu có violation, phân biệt security FAIL với lỗi setup/scan health.

### 55.5. CI/CD, bằng chứng và cleanup

- [ ] Report có run ID, target identity, actor, tool version, scan mode.
- [ ] Artifact/source digest được giữ giống nhau trong so sánh, hoặc ghi khác biệt.
- [ ] HTTP History screenshots/logs đã redact cookie và credentials.
- [ ] Không có raw tokens trong Git, PR comment hoặc artifact công khai.
- [ ] CI policy yêu cầu đúng positive-control và route coverage.
- [ ] Tool error/passive queue incomplete không được biến thành `0 findings`.
- [ ] Đã nêu giới hạn: chỉ GET và demo session, không kiểm SQLi/XSS/SSRF toàn diện.
- [ ] Có đề xuất kiểm tiếp bằng Semgrep/CodeQL và API security tests.
- [ ] Cookie jars synthetic đã được xóa/bảo vệ đúng policy.
- [ ] Python lab server đã được tắt, ZAP project đã đóng/bảo vệ.
- [ ] Nếu dùng test browser và CA cho HTTPS lab khác, trust đã được dọn.
- [ ] Kết luận cuối mô tả **bằng chứng quan sát được**, không ghi giả định thành kết quả thật.

## 56. Tổng kết

**Chạy DAST không xác thực và so sánh với DAST có xác thực** dạy một nguyên tắc thực tế: **kết quả DAST bị giới hạn bởi những gì scanner hoặc test client thật sự truy cập được**. Trên cùng một ứng dụng, anonymous có thể quan sát public content và `401` của protected routes, trong khi actor đăng nhập hợp lệ có thể nhìn thấy private response, security headers/cookie state và kiểm một số điều kiện authorization. **Tập URL giống nhau không đồng nghĩa độ bao phủ bảo mật giống nhau**.

Lab local đã đưa ra **một toy server chỉ dùng Python standard library**, tài khoản Alice/Carol tổng hợp, các lệnh `curl` qua **ZAP Proxy**, hai lượt với **năm GET routes cố định**, negative controls cho tenant khác và cách ghi ma trận **actor–route–status–body marker**. Người học cần chứng minh **login còn hiệu lực và request thực chứa cookie**, chờ passive queue hoàn tất, xử lý alerts theo risk/confidence/evidence, không suy "0 alerts = 0 vulnerabilities", đồng thời bảo vệ session data và chỉ kiểm thử trong phạm vi được cấp quyền.

Trong **DEVSECOPS_SAST_DAST**, đây là kỹ năng nền để chuyển từ **DAST public surface** sang **authenticated application behavior**, sau đó kết hợp **Semgrep/CodeQL** để tìm root cause ở mã nguồn và **CI/CD** để buộc các security tests có đủ evidence trên đúng artifact. **Một kết quả DAST có giá trị không được đo bằng số cảnh báo đơn lẻ, mà bằng khả năng chứng minh ai đã truy cập endpoint nào, thấy response gì, điều gì đã được kiểm và điều gì vẫn chưa được kiểm.**
