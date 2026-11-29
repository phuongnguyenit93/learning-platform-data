# Quan sát cookie, phiên đăng nhập và yêu cầu liên nguồn có preflight

> **Thực hành tổng hợp — HTTP request–response.** Trong bài này, bạn vận hành hai HTTP server trên máy mình, đăng nhập để nhận cookie phiên, đọc request/response bằng DevTools, rồi quan sát một lời gọi JavaScript đi qua CORS preflight. Qua đó, bạn phân biệt **trạng thái đăng nhập ở server**, **quy tắc trình duyệt gửi cookie** và **quy tắc trình duyệt cho phép JavaScript đọc phản hồi**.

## 1. Mục tiêu và kết quả cần nộp

Sau bài này, bạn có thể:

1. Chỉ ra URL, method, status code, header và body trong một chu trình đăng nhập dựa trên session cookie.
2. Phân biệt `Set-Cookie` ở **response**, `Cookie` ở **request** và session record nằm tại **server**.
3. Giải thích `HttpOnly`, `SameSite`, `Path`, `Max-Age`, tùy chọn `credentials` của `fetch`, và vì sao hai origin khác nhau không nhất thiết là hai site khác nhau.
4. Quan sát lúc trình duyệt tự động gửi `OPTIONS` preflight trước một request `GET` có custom header.
5. Đọc `Origin`, `Access-Control-Request-Method`, `Access-Control-Request-Headers`, `Access-Control-Allow-Origin`, `Access-Control-Allow-Methods`, `Access-Control-Allow-Headers` và `Access-Control-Allow-Credentials`.
6. Phân biệt lỗi `401 Unauthorized` do chưa xác thực với lỗi CORS khiến JavaScript không đọc được phản hồi.
7. Nhận diện rủi ro khi dùng cookie cho xác thực: HTTPS/Secure, CSRF, phạm vi cookie, thời hạn phiên và cấu hình CORS.

**Sản phẩm nộp:** một bảng nhật ký gồm các request `POST`, `GET`, `OPTIONS` và kết quả ở Network; ảnh chụp hoặc ghi chú vị trí cookie trong DevTools; lời giải cho các tình huống cuối bài. Mọi dữ liệu đăng nhập trong lab là **giả lập**, chỉ dùng trên địa chỉ loopback.

## 2. Mô hình và kiến thức HTTP nền

### 2.1. Hai origin, một site trong bài lab

| Vai trò | URL gốc | Mục đích |
| --- | --- | --- |
| Trang web (frontend) | `http://127.0.0.1:8765` | Nơi JavaScript chạy và phát sinh `fetch` |
| API (backend) | `http://127.0.0.1:8766` | Tạo session, gửi cookie, xử lý CORS và API dữ liệu |

**Origin** gồm *scheme + host + port*. Hai địa chỉ trên khác port nên là **cross-origin**: JavaScript của trang `:8765` gọi API `:8766` chịu chính sách CORS. Tuy nhiên, cả hai đều dùng `http` và cùng host `127.0.0.1` nên vẫn là **same-site** theo cách xác định site có xét scheme của trình duyệt hiện đại.

Điều này quyết định cách đọc kết quả:

- `SameSite=Lax` **không tự ngăn cookie** trong bài lab vì yêu cầu từ trang sang API là same-site.
- `fetch` mặc định dùng `credentials: "same-origin"`; vì API **khác origin**, cookie không được gửi theo mặc định, dù hai bên same-site.
- `credentials: "include"` cho phép trình duyệt xét gửi/nhận cookie trong yêu cầu cross-origin; nó **không vượt qua** quy tắc `SameSite`, bảo mật cookie hoặc giới hạn của trình duyệt.
- Cookie theo host và path, **không phân vùng theo port**. Trong lab, `Path=/api` giới hạn đường dẫn request; đừng coi `Path` là ranh giới bảo mật giữa các dịch vụ cùng host.

> Dùng **đúng** `127.0.0.1` ở cả trang và API. Tự ý đổi một bên thành `localhost` sẽ thay đổi host/site và có thể làm cookie không được gửi theo các quy tắc khác, gây sai kết luận về CORS.

### 2.2. Đường đi của một session cookie

Khi đăng nhập thành công, server sinh ID khó đoán, lưu bản ghi session trong bộ nhớ, rồi gửi một response chứa `Set-Cookie`:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Set-Cookie: sid=<gia-tri-ngau-nhien>; Path=/api; HttpOnly; SameSite=Lax; Max-Age=600
Access-Control-Allow-Origin: http://127.0.0.1:8765
Access-Control-Allow-Credentials: true

{"login":"ok","user":"student"}
```

Trong request kế tiếp phù hợp chính sách và có `credentials: "include"`, trình duyệt tự tạo header:

```http
GET /api/me HTTP/1.1
Host: 127.0.0.1:8766
Origin: http://127.0.0.1:8765
Cookie: sid=<gia-tri-ngau-nhien>
```

Backend tra ID trong bảng session và trả thông tin người dùng. **Cookie chỉ mang khóa tham chiếu**, không phải toàn bộ trạng thái đăng nhập. Bản ghi session bị xóa hoặc mất (ví dụ khởi động lại server) thì cookie cũ không còn xác thực được.

| Thuộc tính | Ý nghĩa trong lab | Điều không được suy diễn |
| --- | --- | --- |
| `HttpOnly` | JavaScript trang không đọc được cookie qua `document.cookie` | Không ngăn trình duyệt tự gửi cookie trong request hợp lệ |
| `SameSite=Lax` | Hạn chế một số bối cảnh cross-site; không chặn tình huống same-site khác port | Không thay thế cơ chế chống CSRF đầy đủ |
| `Path=/api` | Cookie chỉ được đính vào request có path khớp `/api` | Không cô lập cookie theo port |
| `Max-Age=600` | Cookie có tuổi thọ tối đa 600 giây ở trình duyệt | Server có thể hủy session trước thời hạn cookie |
| Không có `Domain` | Tạo host-only cookie cho `127.0.0.1` | Cookie không tự gắn với bất kỳ tên host thay thế nào |
| Không có `Secure` | Cho phép lab chạy trên HTTP loopback | Ứng dụng thật cần HTTPS và `Secure` cho session cookie |

Header `Set-Cookie` là **forbidden response-header name** đối với JavaScript: đọc `response.headers.get("set-cookie")` sẽ không cung cấp giá trị cookie, kể cả khi request đã cho phép credentials. Để quan sát nó, dùng **Network/Storage** của DevTools.

### 2.3. CORS và preflight giải quyết vấn đề khác session

CORS là cơ chế **trình duyệt** kiểm soát việc JavaScript ở origin A đọc response từ origin B. CORS không tạo phiên đăng nhập và không tự cấp quyền API; server vẫn phải xác thực, phân quyền từng request.

Một `GET` bình thường có thể đi thẳng đến server, còn `GET` kèm custom header `X-Lab-Trace` không thuộc danh sách header được CORS cho phép mặc định sẽ khiến trình duyệt gửi **preflight `OPTIONS` trước**:

```http
OPTIONS /api/data HTTP/1.1
Host: 127.0.0.1:8766
Origin: http://127.0.0.1:8765
Access-Control-Request-Method: GET
Access-Control-Request-Headers: x-lab-trace
```

Nếu được cho phép, API đáp:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: http://127.0.0.1:8765
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: GET, OPTIONS
Access-Control-Allow-Headers: X-Lab-Trace
Access-Control-Max-Age: 30
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

Sau đó trình duyệt mới phát request `GET /api/data` thực sự với `X-Lab-Trace` và cookie phù hợp. **Preflight không mang cookie phiên**, kể cả khi request thật đặt `credentials: "include"`. Server không nên đòi session cookie để trả lời preflight; xác thực thực hiện ở request thật.

```mermaid
sequenceDiagram
    participant P as Trang web :8765
    participant A as API :8766
    P->>A: POST /api/login (credentials: include)
    A-->>P: 200 + Set-Cookie sid; HttpOnly
    Note over P: Trình duyệt lưu cookie
    P->>A: OPTIONS /api/data (preflight; không Cookie)
    A-->>P: 204 + Access-Control-Allow-*
    P->>A: GET /api/data + Cookie sid + X-Lab-Trace
    A-->>P: 200 JSON + CORS headers
    Note over P: JS được đọc body nếu CORS thành công
```

## 3. Dựng lab Node.js bằng hai server

**Yêu cầu:** Node.js bản còn được hỗ trợ (có `node:http`, `node:crypto`), trình duyệt hiện đại có Developer Tools; `curl` chỉ cần nếu muốn kiểm tra HTTP bằng terminal. Lab hoạt động không cần Internet hoặc thư viện npm. Trên Windows, lệnh `curl.exe` tránh nhầm alias `curl` trong Windows PowerShell cũ.

Tạo thư mục riêng `cookie-preflight-lab`, rồi tạo file `session-cors-lab.js` với **toàn bộ** đoạn mã sau:

```javascript
const http = require("node:http");
const { randomBytes } = require("node:crypto");

const WEB_ORIGIN = "http://127.0.0.1:8765";
const API_ORIGIN = "http://127.0.0.1:8766";
const sessions = new Map();

const page = `<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Cookie + CORS Preflight Lab</title>
  <style>
    body { font: 16px system-ui, sans-serif; max-width: 900px; margin: 32px auto; }
    button { margin: 4px; padding: 10px; cursor: pointer; }
    pre { background: #f3f4f6; padding: 16px; white-space: pre-wrap; }
  </style>
</head>
<body>
  <h1>Cookie, session và CORS preflight</h1>
  <p>Mở DevTools → Network, bật Preserve log, rồi chọn nút theo thứ tự.</p>
  <div>
    <button data-task="before">1. GET trước đăng nhập</button>
    <button data-task="login">2. POST đăng nhập</button>
    <button data-task="without">3. GET thiếu credentials</button>
    <button data-task="with">4. GET có credentials</button>
    <button data-task="preflight">5. GET có preflight</button>
    <button data-task="denySimple">6. Chặn CORS của GET</button>
    <button data-task="denyPreflight">7. Từ chối preflight</button>
    <button data-task="logout">8. POST đăng xuất</button>
    <button data-task="after">9. GET sau đăng xuất</button>
  </div>
  <pre id="output">Chọn một nút để xem status và body mà JS đọc được.</pre>
  <script>
    const API = "http://127.0.0.1:8766";
    const tasks = {
      before: () => fetch(API + "/api/me", { credentials: "include" }),
      login: () => fetch(API + "/api/login", {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/x-www-form-urlencoded" },
        body: new URLSearchParams({ user: "student", password: "lab-pass" })
      }),
      without: () => fetch(API + "/api/me"),
      with: () => fetch(API + "/api/me", { credentials: "include" }),
      preflight: () => fetch(API + "/api/data", {
        credentials: "include",
        headers: { "X-Lab-Trace": "request-001" }
      }),
      denySimple: () => fetch(API + "/api/me?cors=deny", {
        credentials: "include"
      }),
      denyPreflight: () => fetch(API + "/api/data?cors=deny", {
        credentials: "include",
        headers: { "X-Lab-Trace": "request-denied" }
      }),
      logout: () => fetch(API + "/api/logout", {
        method: "POST",
        credentials: "include"
      }),
      after: () => fetch(API + "/api/me", { credentials: "include" })
    };

    async function run(task) {
      const output = document.getElementById("output");
      try {
        const response = await tasks[task]();
        const body = await response.text();
        const result = task + ": HTTP " + response.status + "\\n" + body;
        output.textContent = result;
        console.log(result);
      } catch (error) {
        const result = task + ": JS không đọc được response: " + error;
        output.textContent = result;
        console.error(result);
      }
    }

    document.querySelectorAll("button[data-task]").forEach((button) => {
      button.addEventListener("click", () => run(button.dataset.task));
    });
  </script>
</body>
</html>`;

http.createServer((req, res) => {
  if (req.method !== "GET" || req.url !== "/") {
    res.writeHead(404);
    res.end("Not found");
    return;
  }
  res.writeHead(200, {
    "Content-Type": "text/html; charset=utf-8",
    "Cache-Control": "no-store"
  });
  res.end(page);
}).listen(8765, "127.0.0.1", () => {
  console.log("Web:", WEB_ORIGIN);
});

http.createServer((req, res) => {
  const url = new URL(req.url, API_ORIGIN);
  const origin = req.headers.origin;
  const denyCors = url.searchParams.get("cors") === "deny";
  const allowedOrigin = origin === WEB_ORIGIN && !denyCors;

  const corsHeaders = {
    "Cache-Control": "no-store",
    Vary: "Origin"
  };
  if (allowedOrigin) {
    corsHeaders["Access-Control-Allow-Origin"] = WEB_ORIGIN;
    corsHeaders["Access-Control-Allow-Credentials"] = "true";
  }

  // Chỉ log có/không có cookie, không in giá trị bí mật.
  console.log("[API]", req.method, req.url,
    "Origin:", origin || "-",
    "Cookie:", req.headers.cookie ? "present" : "absent");

  function send(status, data, extra = {}) {
    const body = Buffer.from(JSON.stringify(data), "utf8");
    res.writeHead(status, {
      ...corsHeaders,
      "Content-Type": "application/json; charset=utf-8",
      "Content-Length": body.length,
      ...extra
    });
    res.end(body);
  }

  // CORS preflight tự động do trình duyệt gửi khi dùng X-Lab-Trace.
  if (req.method === "OPTIONS") {
    const askedMethod = req.headers["access-control-request-method"];
    const askedHeaders = String(
      req.headers["access-control-request-headers"] || ""
    ).split(",").map((s) => s.trim().toLowerCase()).filter(Boolean);

    if (
      url.pathname === "/api/data" &&
      allowedOrigin &&
      askedMethod === "GET" &&
      askedHeaders.length === 1 &&
      askedHeaders[0] === "x-lab-trace"
    ) {
      res.writeHead(204, {
        ...corsHeaders,
        Vary: "Origin, Access-Control-Request-Method, Access-Control-Request-Headers",
        "Access-Control-Allow-Methods": "GET, OPTIONS",
        "Access-Control-Allow-Headers": "X-Lab-Trace",
        "Access-Control-Max-Age": "30"
      });
      res.end();
    } else {
      send(403, { error: "preflight_denied" });
    }
    return;
  }

  // Mật khẩu cố định CHỈ cho lab, không dùng lại trong ứng dụng thật.
  if (url.pathname === "/api/login" && req.method === "POST") {
    let body = "";
    req.setEncoding("utf8");
    req.on("data", (chunk) => { body += chunk; });
    req.on("end", () => {
      if (body.length > 2048) {
        send(413, { error: "request_too_large" });
        return;
      }
      const form = new URLSearchParams(body);
      if (form.get("user") !== "student" || form.get("password") !== "lab-pass") {
        send(401, { error: "bad_credentials" });
        return;
      }
      const id = randomBytes(16).toString("hex");
      sessions.set(id, { user: "student" });
      send(200, { login: "ok", user: "student" }, {
        "Set-Cookie":
          "sid=" + id + "; Path=/api; HttpOnly; SameSite=Lax; Max-Age=600"
      });
    });
    return;
  }

  const pairs = String(req.headers.cookie || "")
    .split(";").map((part) => part.trim());
  const sidPair = pairs.find((part) => part.startsWith("sid="));
  const sid = sidPair ? sidPair.slice(4) : null;
  const session = sid ? sessions.get(sid) : null;

  if (url.pathname === "/api/logout" && req.method === "POST") {
    if (sid) sessions.delete(sid);
    send(200, { logout: "ok" }, {
      "Set-Cookie": "sid=; Path=/api; HttpOnly; SameSite=Lax; Max-Age=0"
    });
    return;
  }

  if (url.pathname === "/api/me" && req.method === "GET") {
    if (!session) return send(401, { error: "not_authenticated" });
    return send(200, { user: session.user });
  }

  if (url.pathname === "/api/data" && req.method === "GET") {
    if (!session) return send(401, { error: "not_authenticated" });
    return send(200, {
      user: session.user,
      trace: req.headers["x-lab-trace"] || null,
      items: ["alpha", "beta"]
    });
  }

  send(404, { error: "not_found" });
}).listen(8766, "127.0.0.1", () => {
  console.log("API:", API_ORIGIN);
});
```

> Đây là **mô hình quan sát**, không phải hệ thống xác thực triển khai thực tế: session chỉ được lưu trong RAM; người dùng/mật khẩu cố định; cookie chưa có `Secure` vì chạy HTTP loopback; chưa có cơ chế chống CSRF, chống brute force, quản lý hạn phiên ở server, kiểm soát tài nguyên hoặc xử lý production-grade.

**Chạy server** tại terminal trong thư mục lab:

```powershell
node session-cors-lab.js
```

Kỳ vọng terminal in:

```text
Web: http://127.0.0.1:8765
API: http://127.0.0.1:8766
```

Nếu một cổng đang bị ứng dụng khác chiếm, đổi cổng tương ứng ở **cả** nơi tạo server và các chuỗi URL trong mã, sau đó truy cập theo cổng mới. Đừng thay host giữa `127.0.0.1` và `localhost` khi đang thực hiện thí nghiệm cookie.

## 4. Thiết lập quan sát bằng DevTools

Mở `http://127.0.0.1:8765/` trong trình duyệt. Trước khi nhấn nút:

1. Mở Developer Tools (thường là `F12`), vào tab **Network**.
2. Bật **Preserve log** để giữ request khi điều hướng và bật **Disable cache** nếu cần quan sát response mới. Khi tìm `OPTIONS`, xem cả bộ lọc **All**; trong một số phiên bản DevTools, cần bật tùy chọn **Show CORS preflight requests** để chúng hiện rõ.
3. Chọn một dòng request để đọc **Headers** → Request URL, Request Method, Status Code, Request Headers, Response Headers; xem tab **Payload** khi là POST và **Response** để đọc body JSON.
4. Mở **Application/Storage → Cookies → http://127.0.0.1:8766** hoặc mục cookie được nhóm theo host tương ứng; kiểm tra hàng `sid`. Cách trình duyệt hiển thị theo host/origin có thể khác nhau; điều cần quan sát là tên, Path, HttpOnly, SameSite và thời hạn.
5. Quan sát đồng thời **terminal server**: mỗi request đến API được log method, path, Origin và trạng thái **Cookie: present/absent**, không in session ID.

**Làm sạch trạng thái:** nếu đã chạy trước đó, nhấn nút **8. POST đăng xuất**, rồi reload và thực hiện từ nút 1. Nếu vừa khởi động lại Node, session trong RAM đã rỗng dù trình duyệt có thể còn cookie cũ; đăng xuất xóa cookie đó.

## 5. Thực hành A — Tạo session và quan sát Set-Cookie / Cookie

### A1. GET trước đăng nhập

Nhấn **1. GET trước đăng nhập**.

- Network xuất hiện `GET http://127.0.0.1:8766/api/me` với `Origin: http://127.0.0.1:8765`.
- Status dự kiến: `401 Unauthorized`; response JSON `{"error":"not_authenticated"}`.
- Chưa có phiên hợp lệ nên log server là `Cookie: absent` (nếu còn cookie cũ, có thể là `present` nhưng vẫn `401` vì session trong RAM không còn).
- Response vẫn có `Access-Control-Allow-Origin` và `Access-Control-Allow-Credentials`: JavaScript **đọc được lỗi 401**, do đây là lỗi xác thực chứ không phải lỗi CORS.

### A2. POST đăng nhập

Nhấn **2. POST đăng nhập**. Đây là request cross-origin nhưng dùng `Content-Type: application/x-www-form-urlencoded`, một trong các loại content type được CORS cho phép mặc định trong điều kiện phù hợp, nên thông thường **không cần preflight**.

Mở dòng `POST /api/login` và ghi lại:

| Thành phần | Giá trị quan sát dự kiến |
| --- | --- |
| Request method / body | `POST` / `user=student&password=lab-pass` |
| Request `Origin` | `http://127.0.0.1:8765` |
| Status | `200 OK` |
| Response `Content-Type` | `application/json; charset=utf-8` |
| Response `Set-Cookie` | `sid=<ID>; Path=/api; HttpOnly; SameSite=Lax; Max-Age=600` |
| Response CORS | `Access-Control-Allow-Origin: http://127.0.0.1:8765` và `Access-Control-Allow-Credentials: true` |
| JSON body | `{"login":"ok","user":"student"}` |

Kiểm tra cookie `sid` trong tab Storage/Application. Không chép hay nộp giá trị thực của session ID vào báo cáo; chỉ cần ghi **có cookie**, tên `sid`, thuộc tính và thời hạn.

**Câu hỏi A:** Vì sao `document.cookie` không thấy `sid`, dù API vẫn dùng được? Vì `HttpOnly` ngăn JavaScript đọc cookie, còn trình duyệt vẫn đính `Cookie` vào request phù hợp. Và vì response chứa `Set-Cookie` không làm nó trở thành giá trị mà `fetch().headers` được phép đọc.

### A3. Cùng session, thay đổi credentials của fetch

Nhấn **3. GET thiếu credentials** rồi **4. GET có credentials**.

- Nút 3 gọi `fetch(API + "/api/me")`. Giá trị mặc định `credentials: "same-origin"` khiến trình duyệt **không gửi cookie** đến origin khác port → dự kiến `401`.
- Nút 4 gọi cùng endpoint nhưng có `credentials: "include"` → header `Cookie: sid=...` xuất hiện ở request, server tra session → dự kiến `200` và `{"user":"student"}`.

Tại Network, so sánh *Request Headers* của hai lượt GET. Không có cách đáng tin cậy để gán header `Cookie` thủ công trong JavaScript trình duyệt; nó là header được trình duyệt kiểm soát. Khi xác thực không thành công, hãy kiểm tra thêm server đã khởi động lại chưa, `sid` có hết hạn chưa và bạn có truy cập đúng `127.0.0.1` không.

## 6. Thực hành B — Bắt request OPTIONS preflight

Bảo đảm bạn đã đăng nhập thành công và nút 4 trả `200`, sau đó nhấn **5. GET có preflight**.

Đoạn mã thực sự gọi:

```javascript
fetch("http://127.0.0.1:8766/api/data", {
  credentials: "include",
  headers: { "X-Lab-Trace": "request-001" }
});
```

**Quan sát kỳ vọng:** trên tab Network có hai bước **theo thứ tự**:

**Bước 1 — OPTIONS preflight.**

```http
OPTIONS /api/data HTTP/1.1
Origin: http://127.0.0.1:8765
Access-Control-Request-Method: GET
Access-Control-Request-Headers: x-lab-trace
```

Phản hồi `204 No Content` chứa `Access-Control-Allow-Origin` đúng origin của trang, `Access-Control-Allow-Methods: GET, OPTIONS`, `Access-Control-Allow-Headers: X-Lab-Trace`, `Access-Control-Allow-Credentials: true` và `Access-Control-Max-Age: 30`. Status `204` nghĩa là thành công nhưng **không có body**.

**Bước 2 — GET thật.**

```http
GET /api/data HTTP/1.1
Origin: http://127.0.0.1:8765
X-Lab-Trace: request-001
Cookie: sid=<gia-tri-ngau-nhien>
```

API xác thực session, trả `200 OK` và response:

```json
{"user":"student","trace":"request-001","items":["alpha","beta"]}
```

Bảng đối chiếu:

| Thuộc tính | OPTIONS preflight | GET thực tế |
| --- | --- | --- |
| Ai phát sinh? | Trình duyệt tự tạo | Lời gọi `fetch` yêu cầu |
| Method | `OPTIONS` | `GET` |
| Có `Access-Control-Request-Method`? | Có, giá trị `GET` | Không |
| Có `Access-Control-Request-Headers`? | Có, giá trị `x-lab-trace` | Không |
| Có `X-Lab-Trace`? | Không | Có |
| Có `Cookie`? | **Không** | Có nếu cookie hợp lệ và `credentials: "include"` |
| Status dự kiến | `204` | `200` |
| Response body | Không | JSON dữ liệu |

Nếu không thấy OPTIONS trong lần bấm thứ hai, kiểm tra **preflight cache**: `Access-Control-Max-Age: 30` cho phép trình duyệt nhớ quyền trong một thời gian ngắn, có giới hạn riêng của từng trình duyệt. Để quan sát lại, đợi hết thời hạn, dùng endpoint/combination chưa được cache hoặc khởi tạo phiên kiểm tra mới. **Disable cache** trong DevTools không phải bằng chứng chắc chắn rằng preflight cache cũng đã bị xóa.

**Câu hỏi B:** Vì sao OPTIONS không gửi session cookie? Vì preflight là bước hỏi quyền CORS, không phải request ứng dụng. Trình duyệt cố ý không mang credentials trong preflight; server phải quyết định policy theo `Origin`, method và header được yêu cầu, rồi xác thực session ở GET thật.

## 7. Thực hành C — Lỗi CORS khác lỗi đăng nhập

Hai nút 6 và 7 cố tình dùng query `?cors=deny` để server **bỏ các response header CORS cần thiết**. Chúng chỉ phục vụ thí nghiệm.

### C1. GET đơn giản vẫn đến server nhưng JavaScript không đọc được

Khi session còn hợp lệ, nhấn **6. Chặn CORS của GET**.

- Browser gửi `GET /api/me?cors=deny` với `Origin` và cookie hợp lệ; request **không có custom header nên không phát preflight**.
- Server vẫn xác thực và tạo phản hồi HTTP `200` cùng body JSON.
- Tuy nhiên response không có `Access-Control-Allow-Origin`. JavaScript thấy lời gọi `fetch` **bị từ chối (thường là `TypeError: Failed to fetch`)**; trong Network có thể vẫn xem status/server response và lỗi chính sách CORS.

Đây là điểm quan trọng: **server có thể đã xử lý request và tạo `200`, nhưng JavaScript không được truy cập nội dung**. CORS không phải là cơ chế bảo đảm request không chạm đến server. Không tự suy ra `500` hoặc mất kết nối khi thấy `TypeError`.

### C2. Preflight bị từ chối nên GET thật không được gửi

Nhấn **7. Từ chối preflight**.

- Browser dự định gửi `GET /api/data?cors=deny` có `X-Lab-Trace`.
- Trước tiên browser gửi `OPTIONS /api/data?cors=deny`. Server trả `403` và thiếu header CORS cho phép origin.
- Preflight không đạt, nên **trình duyệt không gửi GET thật**. Nút 7 hiển thị lỗi `fetch` ở JavaScript.

Quan sát terminal: có dòng `[API] OPTIONS /api/data?cors=deny ... Cookie: absent` nhưng **không có** dòng `GET /api/data?cors=deny` đi theo (trừ khi có request từ công cụ hoặc luồng kiểm tra khác).

> `403` trong response OPTIONS thuộc bước kiểm tra policy của lab; `401` tại `/api/me` thuộc xác thực session của request thực. Cả hai đều là HTTP status ở phía server, nhưng trình duyệt có thể báo **CORS error** cho JavaScript thay vì cho phép đọc status/body trong nhánh CORS bị chặn.

### C3. So sánh cả ba kiểu thất bại

| Trường hợp | Request HTTP đã đến server? | Status phía server | JavaScript đọc được response? |
| --- | --- | --- | --- |
| Chưa đăng nhập, CORS hợp lệ | `GET /api/me` | `401` | Có; đọc được JSON lỗi |
| Đã đăng nhập, GET bị chặn CORS | `GET /api/me?cors=deny` | `200` | Không; `fetch` reject |
| Preflight bị từ chối | Chỉ `OPTIONS /api/data?cors=deny` | `403` ở OPTIONS; **không có GET** | Không; `fetch` reject |

## 8. Thực hành D — Đăng xuất và trạng thái phiên

Nhấn **8. POST đăng xuất** rồi **9. GET sau đăng xuất**.

- `POST /api/logout` gửi cookie còn hợp lệ và xóa session khỏi `Map` ở server.
- Response trả `Set-Cookie: sid=; Path=/api; HttpOnly; SameSite=Lax; Max-Age=0`, khiến trình duyệt xóa cookie `sid` đúng phạm vi.
- Request `GET /api/me` sau đó trả `401`, vì session đã bị xóa.

Bạn có thể khởi động lại Node khi đang đăng nhập, sau đó thử nút 4: cookie còn tồn tại trong browser một thời gian nhưng server không còn bảng session → `401`. Điều này chứng minh **có cookie ≠ còn phiên đăng nhập hợp lệ**.

## 9. Kiểm tra preflight trực tiếp bằng HTTP client (tùy chọn)

Mở **terminal khác** trong khi Node vẫn chạy. Lệnh dưới đây chỉ gửi request `OPTIONS` giống cấu trúc preflight để bạn đọc header:

```powershell
curl.exe -i -X OPTIONS "http://127.0.0.1:8766/api/data" -H "Origin: http://127.0.0.1:8765" -H "Access-Control-Request-Method: GET" -H "Access-Control-Request-Headers: X-Lab-Trace"
```

Kỳ vọng `204` cùng các header `Access-Control-Allow-*` như phần B. Có thể thử đổi `Access-Control-Request-Headers` thành `X-Not-Allowed` để thấy fixture trả `403`.

**Điểm cần nhớ:** `curl.exe` không thực thi chính sách CORS của trình duyệt. Nó có thể gửi trực tiếp request cross-origin, đọc status/body dù response thiếu `Access-Control-Allow-Origin`, và cũng **không tự thực hiện browser preflight** trước request tùy ý. Vì vậy, dùng trình duyệt để kết luận về hành vi CORS của JavaScript.

## 10. Ghép các tầng kiến thức HTTP request–response

| Thành phần | Dấu vết trong lab | Ý nghĩa |
| --- | --- | --- |
| URL và origin | `127.0.0.1:8765` so với `:8766` | Khác port tạo cross-origin |
| Method | `POST /api/login`, `OPTIONS /api/data`, `GET /api/data` | Hành động và quy tắc preflight khác nhau |
| Status | `200`, `204`, `401`, `403` | Phải phân biệt thành công request, không body, thất bại xác thực và thất bại preflight |
| Header request | `Origin`, `Cookie`, `X-Lab-Trace` | Nguồn, phiên đăng nhập, metadata tùy biến |
| Header response | `Set-Cookie`, `Access-Control-Allow-*`, `Vary` | Lưu phiên và chính sách cho JavaScript cross-origin |
| Body | Form đăng nhập; JSON người dùng/dữ liệu | Dữ liệu truyền khác với header |
| Cache | `Cache-Control: no-store`, `Access-Control-Max-Age: 30` | Tránh lưu response dữ liệu; trình duyệt vẫn có thể cache kết quả preflight theo cơ chế riêng |
| Kết nối/phiên bản | HTTP/1.1 trong bản tin minh họa | HTTP/2/3 thay cách truyền trên kết nối, không thay ngữ nghĩa cookie, CORS hay HTTP status |

Một vài phân biệt bổ sung cần nắm:

- `Content-Type` của **request** có thể làm preflight xuất hiện: `POST` với `application/json` không thuộc nhóm content type được CORS cho phép mặc định; `application/x-www-form-urlencoded` trong lab thường không kích hoạt preflight. `Content-Type: application/json` ở **response** không tự làm phát sinh preflight.
- `Accept`, `Accept-Language` và các header content negotiation khác có thể khiến cùng URL trả các biểu diễn khác nhau. Khi response phụ thuộc `Origin`, cần dùng `Vary: Origin` nếu cache trung gian có thể lưu các biến thể; lab đặt thêm `Cache-Control: no-store` để đơn giản hóa.
- `Access-Control-Allow-Headers` cho biết request header nào được phép, khác `Access-Control-Expose-Headers` dùng để cho JavaScript đọc thêm **response header**. `Set-Cookie` vẫn không đọc được bằng JavaScript theo cách đó.
- `Access-Control-Allow-Origin: *` không hợp lệ cho response mà JavaScript cần đọc trong yêu cầu có credentials; khi dùng `credentials: "include"`, server phải trả **origin cụ thể** phù hợp và `Access-Control-Allow-Credentials: true`.
- `Origin` xác định origin của JavaScript gửi request, khác với `Host` (địa chỉ đích trong HTTP/1.1). `Referer` là thông tin điều hướng có thể bị giảm/bỏ vì privacy policy; không dùng nó thay thế kiểm tra `Origin` trong CORS.
- Preflight không phải biện pháp chống CSRF toàn diện: một số request cross-site vẫn có thể được phát mà không cần preflight, và CORS chủ yếu bảo vệ quyền **đọc response** của JavaScript. API có tác dụng thay đổi trạng thái phải tự chống CSRF bằng chính sách cookie phù hợp, token hoặc kiểm tra `Origin` và kiểm soát quyền ở server.
- Nếu có redirect (`3xx`), hãy kiểm tra request cuối cùng, origin đích và response CORS. Lỗi kết nối/TLS có thể khiến `fetch` reject nhưng khác lỗi CORS; đối chiếu Network, console và log server thay vì đoán từ một thông báo chung.

## 11. Câu hỏi vận dụng và đáp án

**1.** Trang `http://127.0.0.1:8765` gọi `http://127.0.0.1:8766/api/me`. Đây là cross-site hay cross-origin?

**Đáp án:** Cross-origin vì khác port; same-site vì cùng scheme và host. Vì thế `SameSite=Lax` không tự chặn cookie, nhưng `fetch` vẫn cần `credentials: "include"` nếu muốn gửi cookie sang origin khác.

**2.** Khi thấy `Set-Cookie` trong response đăng nhập, tại sao `response.headers.get("set-cookie")` không đọc được?

**Đáp án:** Trình duyệt cố ý giấu header `Set-Cookie` khỏi JavaScript. Quan sát trong Network/Storage và để trình duyệt tự quản lý cookie; `HttpOnly` bổ sung lớp ngăn JS truy cập cookie qua `document.cookie`.

**3.** Khi gửi `GET /api/data` kèm `X-Lab-Trace`, có bắt buộc lập trình JavaScript gọi `OPTIONS` trước không?

**Đáp án:** Không. Trình duyệt tự gửi preflight khi request thỏa điều kiện, dựa vào method/header/content type và trạng thái preflight cache. Ứng dụng gọi `fetch` GET như bình thường.

**4.** Browser phát `OPTIONS`, nhưng không có `Cookie`. Backend có nên trả `401` vì thiếu cookie không?

**Đáp án:** Không nên dùng session cookie để quyết định preflight. CORS preflight không kèm credentials; backend kiểm tra origin, method và header được yêu cầu, trả lời policy, rồi xác thực ở request thật.

**5.** Server ghi log `GET /api/me?cors=deny`, xử lý thành công `200`, nhưng JavaScript nhận `TypeError`. Điều này có mâu thuẫn không?

**Đáp án:** Không. Network request đã được server xử lý, nhưng response thiếu header CORS nên trình duyệt không cho JavaScript đọc kết quả. Cần phân biệt lỗi truy cập response với status server.

**6.** Nếu bật `credentials: "include"` và server trả `Access-Control-Allow-Origin: *` kèm `Access-Control-Allow-Credentials: true`, request có được JavaScript đọc không?

**Đáp án:** Không. Response cho yêu cầu có credentials phải cho phép origin cụ thể, không dùng wildcard `*`.

**7.** Bấm đăng nhập lần trước rồi restart Node, browser vẫn có `sid`. Tại sao `GET /api/me` trả `401`?

**Đáp án:** Session lưu trong `Map` của tiến trình đã mất. Cookie cũ không chứng minh server vẫn có session tương ứng.

**8.** Đổi frontend thành `http://localhost:8765` nhưng giữ API ở `http://127.0.0.1:8766`. Có thể giữ nguyên toàn bộ kết luận không?

**Đáp án:** Không. Host và site đã thay đổi, cookie host-only và `SameSite` ảnh hưởng khác; server fixture cũng chỉ allow origin `http://127.0.0.1:8765`. Cần xem xét lại cả cookie lẫn CORS theo origin/site thực tế.

## 12. Nhật ký thí nghiệm và tiêu chí hoàn thành

Sau khi chạy theo thứ tự, đối chiếu bảng sau. Trường `Cookie` trong bảng nói về **request**, không phải header `Set-Cookie` của response.

| Nút | Request quan sát | Cookie ở request | Status của HTTP phía server | Kết quả JavaScript |
| --- | --- | --- | --- | --- |
| 1 | `GET /api/me` | Không / không hợp lệ | `401` | Đọc được JSON lỗi |
| 2 | `POST /api/login` | Có thể chưa có | `200`, response có `Set-Cookie` | Đọc được JSON đăng nhập |
| 3 | `GET /api/me` thiếu credentials | Không | `401` | Đọc được JSON lỗi |
| 4 | `GET /api/me` có credentials | Có | `200` | Đọc được JSON user |
| 5a | `OPTIONS /api/data` | **Không** | `204` | Bước trung gian |
| 5b | `GET /api/data` | Có | `200` | Đọc được JSON dữ liệu |
| 6 | `GET /api/me?cors=deny` | Có | `200` | `fetch` reject do CORS |
| 7 | `OPTIONS /api/data?cors=deny`, không có GET tiếp | **Không** | `403` ở OPTIONS | `fetch` reject do CORS |
| 8 | `POST /api/logout` | Có | `200` + cookie hết hạn | Đọc được JSON đăng xuất |
| 9 | `GET /api/me` | Không | `401` | Đọc được JSON lỗi |

**Hoàn thành bài** khi bạn (a) xác minh được ít nhất một cặp `Set-Cookie` response / `Cookie` request, (b) chứng minh nút 3 và 4 khác nhau vì `credentials`, (c) bắt được `OPTIONS` preflight và `GET` thật ở nút 5, (d) phân biệt được hai kiểu lỗi CORS ở nút 6 và 7, và (e) giải thích được `401` sau đăng xuất hoặc mất server session.

**Dọn lab:** nhấn nút 8 để xóa cookie, sau đó nhấn `Ctrl+C` ở terminal đang chạy Node. Nếu muốn xóa dữ liệu trước khi nộp máy cho người khác, kiểm tra cookie `sid` trong DevTools đã biến mất. Không nộp mật khẩu cá nhân, cookie session thật hoặc giá trị ID phiên trong ảnh chụp.
