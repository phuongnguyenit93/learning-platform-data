# Quan sát 301, 302, 303, 307 và 308 cùng phương thức sau chuyển hướng

Bạn gửi `POST /checkout` kèm một JSON body. Server không trả kết quả cuối cùng mà đáp lại bằng `Location` và status `302`. Client đi tiếp tới URL mới bằng **POST hay GET**? Nếu status là `307` thì có khác không? Tại sao response `303 See Other` sau khi tạo đơn hàng lại thường khiến trình duyệt thực hiện `GET` đến trang kết quả?

Đây là những câu hỏi rất thực tế khi đọc chuỗi HTTP request–response. **Redirect không phải một lần server âm thầm thay đổi đường dẫn**: origin trả một HTTP response 3xx; nếu user agent quyết định đi theo, **client tạo một HTTP request mới** đến URI được xác định từ `Location`. Method và request content của request mới chịu tác động của **từng status** và chính sách client.

Trong bài **Thực hành tổng hợp** thuộc học phần **HTTP request–response fundamentals**, chúng ta sẽ chạy server Java 11+ trên localhost, chủ động tạo đủ năm response `301`, `302`, `303`, `307`, `308`, quan sát `curl` khi **không theo** và **có theo** redirect, rồi dùng Java `HttpClient` để tự điều khiển từng bước. Bạn cũng sẽ đọc request target, `Location`, body, status, cache, phiên bản HTTP và các lỗi truyền tải liên quan.

> **Nguyên tắc gốc:** `301` và `302` **cho phép** user agent đổi **POST → GET** khi theo redirect (không bắt buộc mọi client đều đổi). `303` chuyển hướng đến một thao tác **truy xuất** (GET hoặc HEAD theo ngữ cảnh). `307` và `308` quy định user agent **không được đổi method** khi tự động theo redirect.

## 1. Mục tiêu và sản phẩm thực hành

Sau bài này, bạn có thể:

1. Nhận diện sự khác nhau giữa **redirect vĩnh viễn/tạm thời** và **redirect có hoặc không bảo toàn method**.
2. Phân tích hai hoặc nhiều **HTTP exchanges** trong cùng một chuỗi redirect, gồm method, request target, status, `Location` và content.
3. Thử cả năm status với `GET` và `POST`, đặc biệt xác định có đổi **POST → GET** không.
4. Giải thích đúng **301/302 là quyền lựa chọn của user agent khi POST**, **303 là See Other**, **307/308 không đổi method khi tự động đi theo**.
5. Thực hành `curl --location`, biết vì sao `curl -X POST` dễ làm việc quan sát thay đổi method trở nên sai lệch.
6. Dùng Java `HttpClient.Redirect.NEVER` để nhìn rõ response 3xx và tự tạo request tiếp theo theo **một chính sách minh họa**.
7. Xử lý `Location` tương đối, query/fragment, vòng lặp, tối đa số hop, body không thể phát lại, credentials, cache và redirect xuyên origin.

**Sản phẩm cần nộp:** Bảng kết quả cho năm status, hai sơ đồ request–response (một 303 và một 307/308), ít nhất một bộ trace thật có POST body, phần giải thích policy của client, bài tập/đáp án.

**Môi trường:** JDK 11+, `curl`, terminal; server chỉ bind `127.0.0.1:8097`. Dùng **dữ liệu giả** như `Alpha`, không dùng token hoặc giao dịch thật.

## 2. Bảng phân biệt năm redirect status

| Status | Tên | Tính chất đích | Quy tắc method khi tự động theo | Tình huống thường gặp |
| --- | --- | --- | --- | --- |
| **301** | Moved Permanently | URI mới được chỉ định là thay đổi mang tính lâu dài | Với **POST**, user agent **có thể** đổi thành GET; không phải yêu cầu bắt buộc | Chuyển endpoint, đường dẫn hoặc canonical URL lâu dài |
| **302** | Found | Chuyển tới URI khác mang tính tạm thời | Với **POST**, user agent **có thể** đổi thành GET; phụ thuộc policy/client | Chuyển hướng tạm thời trong ứng dụng cũ |
| **303** | See Other | Yêu cầu client xem một tài nguyên khác để nhận kết quả liên quan | Thực hiện **retrieval request**, thường **GET** sau POST; HEAD có thể được dùng theo ngữ cảnh | POST–Redirect–GET, xem kết quả tác vụ |
| **307** | Temporary Redirect | URI chuyển hướng tạm thời | User agent **MUST NOT đổi method** khi tự động theo; body tương ứng cần được phát lại nếu request có body | Chuyển tạm một API POST/PUT mà giữ thao tác |
| **308** | Permanent Redirect | URI chuyển hướng lâu dài | User agent **MUST NOT đổi method** khi tự động theo; body tương ứng cần được phát lại nếu request có body | Di chuyển lâu dài một API mà vẫn giữ method |

**Không viết giản lược** “301 và 302 luôn đổi POST thành GET”. RFC 9110 cho phép **MAY**, còn client thực tế có thể chọn giữ POST theo cấu hình/chính sách. Ngược lại, với `307`/`308`, một client **không được tự đổi thành GET** rồi vẫn coi đó là thực hiện redirect đúng semantics. Nếu không thể phát lại body an toàn, client có thể **không tự động theo**.

### 2.1. Bảng ngắn theo request ban đầu

| Original method | 301/302 | 303 | 307/308 |
| --- | --- | --- | --- |
| **GET** | Thông thường tiếp tục GET | Retrieval request, thường GET | **Giữ GET** |
| **HEAD** | Thông thường tiếp tục HEAD | Retrieval request, có thể dùng HEAD | **Giữ HEAD** |
| **POST** | **Có thể thành GET** theo policy; cũng có client giữ POST | **GET** là lựa chọn phổ biến để xem kết quả | **Giữ POST và body** nếu có thể follow |
| **PUT/PATCH/DELETE** | Không áp dụng quyền “POST → GET” một cách tùy tiện; tuân theo semantics và client policy | Chuyển tới retrieval GET/HEAD theo See Other | **Giữ method và content** khi tự động follow |

Ví dụ đối với `POST`: `303` không có nghĩa server đã thực thi yêu cầu **GET ngay trong response 303**. Nó chỉ trả `Location`; client tự tạo GET mới nếu đi theo. `Location` cũng có thể trỏ tới tài nguyên khác với tài nguyên đang được sửa.

## 3. Ba thành phần không được nhầm: URL, Location và request tiếp theo

Giả sử client gửi:

```http
POST /redirect/307 HTTP/1.1
Host: 127.0.0.1:8097
Content-Type: text/plain; charset=utf-8
Content-Length: 5

Alpha
```

Server trả:

```http
HTTP/1.1 307 Temporary Redirect
Location: /target?via=307
Cache-Control: no-store

```

Đây là **response thứ nhất**. Nếu client chấp nhận theo redirect, request tiếp theo đến URL đã resolve:

```http
POST /target?via=307 HTTP/1.1
Host: 127.0.0.1:8097
Content-Type: text/plain; charset=utf-8
Content-Length: 5

Alpha
```

Origin ở `/target` có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8

{"method":"POST","target":"/target?via=307","bodyBytes":5,"bodyUtf8":"Alpha"}
```

**Lưu ý:** Các khối mẫu có thể lược bớt trường framing như `Content-Length` của response cuối; trong lab Java, thư viện HTTP server tự thiết lập framing cho response có body. Đây là **bốn thông điệp**: request ban đầu, response redirect, request tiếp theo và response cuối — tức **hai cặp request–response**.

### 3.1. Location là một URI reference, không luôn là URL tuyệt đối

`Location: /target?via=307` là **relative reference**. Client resolve dựa trên target URI của request ban đầu:

```text
Base:      http://127.0.0.1:8097/redirect/307
Location:  /target?via=307
Resolved:  http://127.0.0.1:8097/target?via=307
```

Nếu `Location` là một absolute URI như `https://new.example.test/api`, target có thể **đổi origin**. Điều đó liên quan đến bảo mật credentials, cookie, CORS, kết nối và chính sách redirect, không chỉ việc đổi path.

### 3.2. Query và fragment

- Query `?via=307` **được gửi** trong request target mới.
- Fragment `#section` (nếu có trong URL/Location) **không gửi** trong HTTP request target. User agent xử lý fragment phía client, bao gồm các quy tắc kế thừa fragment khi `Location` không chứa fragment theo RFC 9110.
- Không tự nối query cũ vào Location mới. Phải **resolve URI reference đúng chuẩn** rồi mới xác định request target mới.

## 4. Sơ đồ hai trao đổi HTTP

### 4.1. 303 sau POST: chuyển tới trang kết quả bằng GET

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant O as Origin
    C->>O: POST /redirect/303 + body Alpha
    O-->>C: 303 See Other + Location /target?via=303
    Note over C: Quyết định follow và tạo retrieval GET
    C->>O: GET /target?via=303 (không POST body)
    O-->>C: 200 OK + JSON method=GET, bodyBytes=0
```

**Điểm cần quan sát:** Server không “trả 200 bên trong 303”. Client nhận 303 trước, rồi một HTTP GET riêng tạo ra response 200.

### 4.2. 307/308: tiếp tục cùng method và content

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant O as Origin
    C->>O: POST /redirect/307 + body Alpha (5 bytes)
    O-->>C: 307 Temporary Redirect + Location /target?via=307
    Note over C: Nếu follow, giữ POST và body
    C->>O: POST /target?via=307 + body Alpha (5 bytes)
    O-->>C: 200 OK + JSON method=POST, bodyBytes=5
```

Với `308`, sơ đồ giữ cùng method/body nhưng thay status thành **Permanent Redirect** và Location tương ứng.

## 5. Đọc header/body trước khi dùng công cụ

Một HTTP/1.1 request có dạng:

```text
request-line\r\n
Host: ...\r\n
Content-Type: ...\r\n
Content-Length: 5\r\n
\r\n
Alpha
```

Ký hiệu `\r\n` mô tả **CRLF** (2 byte `0D 0A`) trong HTTP/1.1; dấu phân cách headers/body là **CRLFCRLF**. `Content-Length: 5` là số byte `Alpha` của **request này**, không cộng request-line/header bytes.

Khi redirect đổi `POST → GET`, request GET tiếp theo trong thí nghiệm của bài **không mang body `Alpha`**. Khi redirect giữ POST, client cần biết body có thể phát lại và framing cho request mới; việc phát lại không đồng nghĩa tái sử dụng nguyên TCP bytes của request cũ.

### 5.1. GET/HEAD, POST và trạng thái tài nguyên

`GET` và `HEAD` là **safe** theo ngữ nghĩa HTTP; `POST` không idempotent mặc định. Nếu client lặp POST qua redirect hoặc retry, có thể xảy ra **tác động nghiệp vụ lặp** ở origin thực. Lab cố ý làm target chỉ **echo** method/body, không tạo đơn hàng hay ghi dữ liệu ngoài RAM, để tránh hiểu nhầm rằng việc tự động gửi lại body luôn an toàn.

### 5.2. HTTP/2 và HTTP/3 giữ semantics

HTTP/2 và HTTP/3 dùng `:method`/`:path` và `:status` trong HEADERS frames, không truyền raw start-line kiểu HTTP/1.1. Nhưng **301 vẫn là 301, 303 vẫn là 303, 307/308 vẫn phải giữ method nếu client tự động follow**. Đổi HTTP version **không đổi quy tắc redirect**.

## 6. Lab độc lập: Java server tạo 5 redirect và echo request cuối

Tạo file `RedirectLabServer.java` trong **thư mục thực hành local do bạn kiểm soát**. Server sử dụng Java 11+ `jdk.httpserver`, chỉ bind vào `127.0.0.1:8097`. Nó có:

| Endpoint | Công dụng |
| --- | --- |
| `/redirect/301` | Trả 301, Location `/target?via=301` |
| `/redirect/302` | Trả 302, Location `/target?via=302` |
| `/redirect/303` | Trả 303, Location `/target?via=303` |
| `/redirect/307` | Trả 307, Location `/target?via=307` |
| `/redirect/308` | Trả 308, Location `/target?via=308` |
| `/target` | Trả 200 JSON báo **method và body bytes thực nhận** |
| `/loop` | Trả 302 Location `/loop` để kiểm tra giới hạn redirect |

**Vì sao cần endpoint `/target`?** Nếu chỉ xem status 3xx, bạn chưa biết client thật sự đã dùng method nào **ở request tiếp theo**. JSON từ `/target` giúp kiểm chứng:

```json
{"method":"POST","target":"/target?via=307","bodyBytes":5,"bodyUtf8":"Alpha"}
```

### 6.1. Mã RedirectLabServer.java

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public class RedirectLabServer {
    private static final int MAX_BODY = 4096;

    static String escape(String value) {
        StringBuilder out = new StringBuilder();
        for (int i = 0; i < value.length(); i++) {
            char c = value.charAt(i);
            switch (c) {
                case '"': out.append("\\\""); break;
                case '\\': out.append("\\\\"); break;
                case '\n': out.append("\\n"); break;
                case '\r': out.append("\\r"); break;
                case '\t': out.append("\\t"); break;
                default:
                    if (c < 0x20) {
                        out.append(String.format("\\u%04x", (int) c));
                    } else {
                        out.append(c);
                    }
            }
        }
        return out.toString();
    }

    static void json(HttpExchange x, int status, String body)
            throws IOException {
        byte[] bytes = body.getBytes(StandardCharsets.UTF_8);
        x.getResponseHeaders().set(
                "Content-Type", "application/json; charset=utf-8");
        x.getResponseHeaders().set("Cache-Control", "no-store");
        if ("HEAD".equals(x.getRequestMethod())) {
            // HEAD: không có response content, kể cả status lỗi.
            x.sendResponseHeaders(status, -1);
        } else {
            x.sendResponseHeaders(status, bytes.length);
            try (OutputStream out = x.getResponseBody()) {
                out.write(bytes);
            }
        }
    }

    static void redirect(HttpExchange x, int status, String location)
            throws IOException {
        x.getResponseHeaders().set("Location", location);
        // Để thí nghiệm 301/308 không bị cache giữ lại.
        x.getResponseHeaders().set("Cache-Control", "no-store");
        // HTTP 3xx demo không gửi content.
        x.sendResponseHeaders(status, -1);
    }

    static void handle(HttpExchange x) throws IOException {
        try {
            String method = x.getRequestMethod();
            String path = x.getRequestURI().getPath();
            byte[] bytes = x.getRequestBody().readNBytes(MAX_BODY + 1);
            System.out.printf("IN: %s %s, bodyBytes=%d, type=%s%n",
                    method, x.getRequestURI(), bytes.length,
                    x.getRequestHeaders().getFirst("Content-Type"));

            if (bytes.length > MAX_BODY) {
                json(x, 413, "{\"error\":\"too_large\"}");
                return;
            }

            if (path.matches("/redirect/(301|302|303|307|308)")) {
                int status = Integer.parseInt(
                        path.substring("/redirect/".length()));
                redirect(x, status, "/target?via=" + status);
                return;
            }

            if ("/loop".equals(path)) {
                redirect(x, 302, "/loop");
                return;
            }

            if ("/target".equals(path)) {
                String body = new String(bytes, StandardCharsets.UTF_8);
                String response = "{\"method\":\"" + escape(method)
                        + "\",\"target\":\"" +
                        escape(x.getRequestURI().toString())
                        + "\",\"bodyBytes\":" + bytes.length
                        + ",\"bodyUtf8\":\"" + escape(body) + "\"}";
                json(x, 200, response);
                return;
            }

            json(x, 404, "{\"error\":\"not_found\"}");
        } finally {
            x.close();
        }
    }

    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 8097), 0);
        server.createContext("/", RedirectLabServer::handle);
        server.start();
        System.out.println("Listening on http://127.0.0.1:8097");
    }
}
```

### 6.2. Giới hạn và lưu ý bảo mật

- Server chỉ **echo bytes/body UTF-8**, không thật sự xử lý POST thành giao dịch hoặc validate JSON. Không suy từ `200` của `/target` rằng một API production sẽ lưu dữ liệu.
- **Giới hạn 4096 byte** request content; không dùng file thật hoặc dữ liệu nhạy cảm.
- Code xử lý UTF-8 như text và dùng escape JSON đơn giản; đây không phải giải pháp upload/streaming nhị phân.
- Không cấu hình TLS, authentication, cookie, durable storage, cache server-side hoặc một proxy; 301/308 được gắn `no-store` để kết quả lặp lại dễ quan sát.
- Không cho endpoint trả Location đến origin khác: tất cả redirect trong lab giữ cùng scheme/host/port.
- Dùng `/loop` chỉ để chứng minh client cần giới hạn số lần follow; **không gửi vòng lặp này vào môi trường production**.

### 6.3. Chạy server

```bash
javac --add-modules jdk.httpserver RedirectLabServer.java
java --add-modules jdk.httpserver RedirectLabServer
```

Mở terminal thứ hai để gửi requests. Nếu port `8097` đang bận, đổi số cổng đồng nhất trong code, lệnh curl và Java client. Các lệnh dưới đây dùng Bash; trên Windows PowerShell, gọi `curl.exe` và chú ý quy tắc quoting.

## 7. Thử GET trước: xác định server trả redirect 3xx

Không dùng `--location`:

```bash
curl --http1.1 -i -v \
  'http://127.0.0.1:8097/redirect/301'
```

Kết quả cần tìm:

```http
HTTP/1.1 301 Moved Permanently
Location: /target?via=301
Cache-Control: no-store

```

**Chỉ có request GET ban đầu** trong thí nghiệm này. Không có request GET `/target?via=301` nếu client **không tự theo** redirect. Trên console server cũng chỉ có dòng `IN: GET /redirect/301`.

Nếu thêm `--location` (viết tắt `-L`):

```bash
curl --http1.1 -i -v --location --max-redirs 5 \
  'http://127.0.0.1:8097/redirect/301'
```

curl thường hiển thị cả status `301` rồi request GET mới tới `/target?via=301`, kết thúc bằng `200 OK` và body:

```json
{"method":"GET","target":"/target?via=301","bodyBytes":0,"bodyUtf8":""}
```

**Điểm mấu chốt:** `-L` khiến client phát sinh **request mới**; nó không khiến server tự chuyển request cũ sang URI khác.

### 7.1. Thử đủ năm mã với GET

```bash
curl --http1.1 -i -L --max-redirs 5 http://127.0.0.1:8097/redirect/301
curl --http1.1 -i -L --max-redirs 5 http://127.0.0.1:8097/redirect/302
curl --http1.1 -i -L --max-redirs 5 http://127.0.0.1:8097/redirect/303
curl --http1.1 -i -L --max-redirs 5 http://127.0.0.1:8097/redirect/307
curl --http1.1 -i -L --max-redirs 5 http://127.0.0.1:8097/redirect/308
```

Mỗi lần thử, **GET** thường vẫn là GET; với 303, GET là retrieval request phù hợp. Status 3xx và `Location` sẽ đổi theo endpoint; target echo cho biết method cuối có thật là GET hay không.

## 8. Thử POST: phần quan trọng nhất của bài

Gửi **cùng body `Alpha` (5 byte)** tới từng endpoint redirect. Không sử dụng `-X POST` cho thí nghiệm mặc định của curl: `--data-binary` đã tự làm curl chọn POST, và `-X` có thể ép request method theo cách gây nhầm lẫn khi curl đổi method qua redirect.

### 8.1. Không theo redirect: lần gửi đầu đều là POST

```bash
curl --http1.1 -i -v \
  -H 'Content-Type: text/plain; charset=utf-8' \
  --data-binary 'Alpha' \
  http://127.0.0.1:8097/redirect/302
```

Response sẽ là `302 Found` có `Location: /target?via=302`. Console server log ghi **POST /redirect/302** với **5 byte**, chưa có dòng của `/target`.

**Dự đoán trước khi chạy:** Nếu thêm `-L`, với 302 curl mặc định có khả năng đi tiếp bằng GET. Nếu đổi endpoint thành `/redirect/307`, client phải đi tiếp bằng POST khi tự động theo redirect đúng semantics.

### 8.2. Theo redirect với curl, không ép method bằng -X

```bash
curl --http1.1 -i -v -L --max-redirs 5 \
  -H 'Content-Type: text/plain; charset=utf-8' \
  --data-binary 'Alpha' \
  http://127.0.0.1:8097/redirect/301
```

Lặp lại với `302`, `303`, `307` và `308`:

```bash
curl --http1.1 -i -v -L --max-redirs 5 \
  -H 'Content-Type: text/plain; charset=utf-8' \
  --data-binary 'Alpha' \
  http://127.0.0.1:8097/redirect/302

curl --http1.1 -i -v -L --max-redirs 5 \
  -H 'Content-Type: text/plain; charset=utf-8' \
  --data-binary 'Alpha' \
  http://127.0.0.1:8097/redirect/303

curl --http1.1 -i -v -L --max-redirs 5 \
  -H 'Content-Type: text/plain; charset=utf-8' \
  --data-binary 'Alpha' \
  http://127.0.0.1:8097/redirect/307

curl --http1.1 -i -v -L --max-redirs 5 \
  -H 'Content-Type: text/plain; charset=utf-8' \
  --data-binary 'Alpha' \
  http://127.0.0.1:8097/redirect/308
```

Kết quả **dự kiến với hành vi mặc định của curl**:

| URL đầu | Status redirect | Method request mới ở `/target` | Body `Alpha` ở request mới? | Kết luận |
| --- | --- | --- | --- | --- |
| `/redirect/301` | **301** | Thường **GET** | Thường **0 byte** | Policy của curl cho POST → GET; RFC cho phép |
| `/redirect/302` | **302** | Thường **GET** | Thường **0 byte** | Policy của curl cho POST → GET; RFC cho phép |
| `/redirect/303` | **303** | **GET** trong thí nghiệm POST | **0 byte** | Retrieval request xem kết quả |
| `/redirect/307` | **307** | **POST** | **5 byte** | Giữ method và body |
| `/redirect/308` | **308** | **POST** | **5 byte** | Giữ method và body |

**Quan sát trên console server** để xác minh: mỗi lệnh follow sẽ tạo ít nhất hai dòng `IN:`, một cho `/redirect/...` và một cho `/target?via=...`. Target echo JSON cho biết method/body mà nó nhận được. Thứ tự request headers, casing và cách curl gửi framing có thể khác, nhưng thông tin method và body bytes là bằng chứng cốt lõi.

### 8.3. Hai mẫu target response dễ đối chiếu

**POST → 303 → GET:**

```json
{"method":"GET","target":"/target?via=303","bodyBytes":0,"bodyUtf8":""}
```

**POST → 307 → POST:**

```json
{"method":"POST","target":"/target?via=307","bodyBytes":5,"bodyUtf8":"Alpha"}
```

Đây là **JSON dự kiến** được lab tạo ở target cho những lựa chọn client đó, không phải trích xuất từ một request thực hiện trên máy bạn.

## 9. Vì sao curl -X POST có thể làm hỏng ý nghĩa thí nghiệm?

Lệnh sau là **mẫu nên tránh khi muốn nghiên cứu hành vi đổi method mặc định**:

```bash
curl --http1.1 -i -v -L -X POST \
  --data-binary 'Alpha' \
  http://127.0.0.1:8097/redirect/302
```

`-X POST` bảo curl **sử dụng custom method token POST**; khi xử lý redirect, curl có thể chuyển cách xử lý content theo chính sách nhưng vẫn sử dụng method token đã ép, khiến trace khó diễn giải. Đừng suy từ một dòng “POST” trong trace ép `-X` rằng `302` bắt buộc giữ POST.

**Đúng cách thử mặc định:** Dùng `--data-binary 'Alpha'` và `-L`, **không** kèm `-X POST`. Khi muốn cố ý thay đổi chính sách retry POST, curl có các lựa chọn liên quan như `--post301`, `--post302`, `--post303`; chỉ dùng nếu bạn hiểu semantics và hợp đồng API.

### 9.1. Giữ nguyên body không có nghĩa giữ nguyên mọi header

Ngay cả khi method/body được giữ ở 307/308, client vẫn có thể điều chỉnh framing, connection headers, authority, cookie hoặc credentials theo URI mới. Khi chuyển sang GET sau 301/302/303, một header `Content-Type` bạn **ép thủ công** ở lệnh curl có thể vẫn được chuyển tiếp dù request mới không có body. Điều đó **không chứng minh GET đã gửi `Alpha`**. Hãy kiểm tra **method, actual bytes và bodyBytes ở target**, không chỉ một header.

### 9.2. Vì sao không nên tự replay body tùy tiện?

Một body đã được truyền qua stream/file có thể **không thể phát lại** (one-shot stream), hoặc việc gửi lần thứ hai có thể gây tác động nhạy cảm. Với 307/308, client phải giữ method nếu follow, nhưng **không bắt buộc mọi client phải follow** khi không thể replay body an toàn.

## 10. Kiểm tra redirect loop và giới hạn số hop

Server có endpoint:

```http
GET /loop HTTP/1.1
Host: 127.0.0.1:8097

```

trả:

```http
HTTP/1.1 302 Found
Location: /loop
Cache-Control: no-store

```

Nếu client cứ follow, nó sẽ tạo một **chuỗi redirect lặp vô hạn**. Dùng giới hạn rõ ràng:

```bash
curl --http1.1 -i -v -L --max-redirs 3 \
  http://127.0.0.1:8097/loop
```

Sau khi vượt giới hạn, curl sẽ báo lỗi redirect (thường mã lỗi curl **47**). **Đó không phải HTTP status 500 hoặc 508 do server trả**. Server chỉ trả nhiều response `302`; lỗi cuối phát sinh do policy client.

**Không cố tăng `--max-redirs` vô hạn** để “thử cho đủ”. Trong ứng dụng thực, cần giới hạn số hop, thời gian và tổng bytes để tránh redirect loops hoặc chuỗi redirect gây tốn tài nguyên.

## 11. Java 11+ HttpClient: thấy 3xx trước rồi chủ động tạo request mới

Với Java, cách dễ nhất để **tách redirect response khỏi request sau** là dùng `HttpClient.Redirect.NEVER`. Ta chủ động nhận `301`/`302`/`303`/`307`/`308`, lấy `Location`, resolve URI rồi **xây request mới**.

Trong ví dụ này, client chọn chính sách học tập:

- Với POST ban đầu gặp **301 hoặc 302**, **chủ động đổi thành GET**, một lựa chọn được RFC 9110 cho phép.
- Với POST gặp **303**, tạo **GET** tới URI trong Location.
- Với POST gặp **307 hoặc 308**, giữ **POST** và gửi lại đúng text body `Alpha`.

Đó là **một client policy minh họa**, không khẳng định mọi HTTP client đều phải dùng cùng policy ở 301/302.

### 11.1. Tạo RedirectLabClient.java

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.util.List;

public class RedirectLabClient {
    private static final URI BASE =
            URI.create("http://127.0.0.1:8097/");

    static HttpRequest build(URI uri, String method) {
        HttpRequest.Builder b = HttpRequest.newBuilder(uri)
                .version(HttpClient.Version.HTTP_1_1);
        if ("POST".equals(method)) {
            return b.header("Content-Type", "text/plain; charset=utf-8")
                    .POST(HttpRequest.BodyPublishers.ofString(
                            "Alpha", StandardCharsets.UTF_8))
                    .build();
        }
        if ("GET".equals(method)) {
            return b.GET().build();
        }
        throw new IllegalArgumentException("Unexpected method");
    }

    static void runCase(HttpClient client, int status) throws Exception {
        URI initial = BASE.resolve("redirect/" + status);

        HttpRequest first = build(initial, "POST");
        HttpResponse<String> redirect = client.send(
                first, HttpResponse.BodyHandlers.ofString(
                        StandardCharsets.UTF_8));

        System.out.printf("POST %s -> %d%n",
                first.uri(), redirect.statusCode());
        if (redirect.statusCode() != status) {
            System.out.println("Unexpected initial response");
            return;
        }

        String location = redirect.headers()
                .firstValue("Location")
                .orElseThrow(() ->
                        new IllegalStateException("No Location"));

        URI next = initial.resolve(location);
        // Đối với lab, chỉ follow URI thuộc chính xác origin local.
        if (!"http".equalsIgnoreCase(next.getScheme())
                || !"127.0.0.1".equals(next.getHost())
                || next.getPort() != 8097) {
            throw new SecurityException("Redirect leaves lab origin");
        }

        // Chính sách LỰA CHỌN của demo, KHÔNG phải luật cho mọi 301/302.
        String nextMethod =
                (status == 307 || status == 308) ? "POST" : "GET";
        HttpRequest second = build(next, nextMethod);
        HttpResponse<String> finalResponse = client.send(
                second, HttpResponse.BodyHandlers.ofString(
                        StandardCharsets.UTF_8));

        System.out.printf("%s %s -> %d%n",
                second.method(), second.uri(),
                finalResponse.statusCode());
        System.out.println("Target report: " + finalResponse.body());
        System.out.println();
    }

    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        for (int status : List.of(301, 302, 303, 307, 308)) {
            runCase(client, status);
        }
    }
}
```

### 11.2. Biên dịch/chạy

Giữ `RedirectLabServer` đang chạy, mở terminal khác:

```bash
javac RedirectLabClient.java
java RedirectLabClient
```

Phần output **kỳ vọng** cho hai trường hợp:

```text
POST http://127.0.0.1:8097/redirect/303 -> 303
GET http://127.0.0.1:8097/target?via=303 -> 200
Target report: {"method":"GET","target":"/target?via=303","bodyBytes":0,"bodyUtf8":""}

POST http://127.0.0.1:8097/redirect/307 -> 307
POST http://127.0.0.1:8097/target?via=307 -> 200
Target report: {"method":"POST","target":"/target?via=307","bodyBytes":5,"bodyUtf8":"Alpha"}
```

Chạy một lần sẽ in kết quả cho **cả năm status**. Java demo chủ động xây request mới; **Java HttpClient không tự thực thi redirect** vì chúng ta đặt `Redirect.NEVER`.

### 11.3. Thử Redirect.NORMAL nhưng không suy đoán từ tên enum

Bạn có thể thay `Redirect.NEVER` bằng `Redirect.NORMAL` trong **một chương trình thử nghiệm riêng** để quan sát policy tự động của Java HttpClient. Khi đó `client.send(first, ...)` có thể **tự trả response cuối** sau khi theo redirect; đoạn code ở trên **không còn là bộ điều khiển manual hợp lệ nếu giữ nguyên logic**.

Để so sánh chính xác:

1. Gửi một request riêng bằng client có `Redirect.NORMAL`.
2. Đọc `response.statusCode()`, `response.uri()`, body echo từ `/target`.
3. Đọc `response.previousResponse()` nếu cần xem redirect chain mà thư viện giữ lại.
4. Kiểm tra server logs xem method/body thực sự là gì.

**Không khẳng định mọi Java version hoặc mọi BodyPublisher đều replay được POST**. Client có thể từ chối tự follow nếu body không thể gửi lại hoặc chính sách redirect không cho phép. Các chính sách `NEVER`, `NORMAL` và `ALWAYS` còn liên quan chuyển đổi protocol/scheme và bảo mật, không chỉ status.

### 11.4. Vì sao code dùng URI.resolve thay cho nối chuỗi?

`Location` có thể là relative reference như `../target?x=1`, absolute-path reference `/target?x=1` hoặc absolute URI. Nối chuỗi thủ công dễ làm sai path/query và không kiểm tra chuyển origin. `URI.resolve(...)` giúp xử lý URI reference đúng cú pháp cơ bản; ứng dụng production còn cần **policy** về scheme, authority, loopback/private IP, redirects ngoài allowlist và DNS rebinding tùy ngữ cảnh.

## 12. HTTP client khác nhau có thể cho kết quả 301/302 khác nhau

Lấy cùng POST:

```http
POST /redirect/302 HTTP/1.1
Host: 127.0.0.1:8097
Content-Type: text/plain
Content-Length: 5

Alpha
```

Server đáp:

```http
HTTP/1.1 302 Found
Location: /target?via=302

```

Hai client khác nhau có thể:

| Hành vi client | Request tiếp theo | Đánh giá |
| --- | --- | --- |
| Client A chọn chuyển POST thành GET | `GET /target?via=302`, không body | **Được phép** theo RFC 9110 với POST ở 302 |
| Client B giữ POST | `POST /target?via=302` cùng body nếu gửi lại | Có thể là lựa chọn client; không được khẳng định 302 bắt buộc GET |
| Client C không tự follow | Không có request thứ hai | Hợp lệ khi policy tắt redirect hoặc cần người dùng quyết định |

Với `307` hoặc `308`, lựa chọn “follow bằng GET dù request đầu POST” **không phù hợp** semantics của hai status này. Client phải **giữ method** hoặc không theo.

**Quan trọng:** HTTP status mô tả quy tắc, còn trace cho bạn biết **client cụ thể đã làm gì**. Khi debug, cần ghi **tên công cụ, phiên bản nếu quan trọng, cờ cấu hình, và request thật tại target**, không chỉ đọc Location.

## 13. PRG — Post/Redirect/Get và vai trò đặc biệt của 303

Một ứng dụng web nhận biểu mẫu có thể dùng mô hình **Post/Redirect/Get (PRG)**:

1. Browser gửi `POST /orders` với form data.
2. Origin hoàn tất xử lý form và trả `303 See Other` cùng `Location: /orders/42`.
3. Browser tạo `GET /orders/42` để lấy representation của kết quả.
4. Khi người dùng refresh trang kết quả, request thường là **GET** thay vì tự POST lại biểu mẫu.

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant O as Order API
    B->>O: POST /orders + form content
    Note over O: Thực hiện nghiệp vụ, tạo order 42
    O-->>B: 303 See Other + Location /orders/42
    B->>O: GET /orders/42
    O-->>B: 200 OK + order representation
    Note over B: Refresh trang kết quả thường là GET
```

**PRG giảm việc gửi lại POST khi refresh trang kết quả**, nhưng **không tự giải quyết** mọi trường hợp retry do mất mạng, double-click, client cố ý gửi trùng hoặc server xử lý lặp. Với các hành động có tác động thực, API có thể cần idempotency key, transaction và đối soát.

### 13.1. Vì sao không dùng 307 nếu mục tiêu là “xem trang kết quả”?

Với POST ban đầu, 307 yêu cầu **giữ POST khi follow**. Nếu `Location: /orders/42` là endpoint GET-only, client follow bằng POST có thể nhận `405 Method Not Allowed` hoặc gây hiệu ứng không mong muốn. `303` phù hợp hơn khi server muốn client **truy xuất kết quả** bằng retrieval request.

### 13.2. 201 Created và 303 See Other không hoán đổi được

```http
HTTP/1.1 201 Created
Location: /orders/42
```

xác nhận **đã tạo tài nguyên** và có thể là response cuối của POST. Nó **không bắt buộc client GET /orders/42**.

```http
HTTP/1.1 303 See Other
Location: /orders/42
```

là **redirect** hướng tới representation/tài nguyên khác, thường dẫn đến một GET mới. Chọn status theo giao thức/hợp đồng sản phẩm, không chỉ theo việc cả hai cùng có `Location`.

## 14. Permanent hay temporary: khác cả vấn đề cache và bookmark

| Khía cạnh | 301 / 308 | 302 / 307 | 303 |
| --- | --- | --- | --- |
| Ý định URI | Di chuyển lâu dài | Chuyển tạm | Xem tài nguyên khác |
| Khả năng cache heuristic | **301, 308 có thể được cache heuristically** nếu quy tắc áp dụng | Không mặc định suy như 301/308; xem các caching rules/freshness | Không tự suy có thể lưu lâu dài |
| Gợi ý bookmark/link | Client có thể cập nhật tới URI mới khi phù hợp | URI cũ có thể được dùng lại sau này | URI đích dùng để xem kết quả |
| Bảo toàn method với POST | **308 có**, **301 có thể đổi** | **307 có**, **302 có thể đổi** | Thường retrieval GET |

**Quan sát lab:** Server thêm `Cache-Control: no-store` vào redirect responses để client/cache không giữ lại các redirect theo quy tắc HTTP caching. Nhờ vậy mỗi lệnh curl mới vẫn liên hệ server ở `/redirect/...` và bạn thấy status 301/308 rõ ràng.

Trong hệ thống thật, **301/308 có thể được cache**, nên bạn có thể không thấy một request mạng mới tới URL cũ. Hãy kiểm tra browser cache, CDN, reverse proxy và chính sách cache khi debug. **Tránh chọn permanent redirect cho một thử nghiệm tạm thời trên hostname thật** nếu không kiểm soát được cache.

## 15. Location thiếu, không hợp lệ hoặc không thể truy cập

Một redirect response cần cung cấp thông tin đích để user agent đi theo một cách hữu ích. Tuy vậy **không phải mọi response nhóm 3xx bắt buộc đều có Location**, và client không được tự bịa URI đích khi không có dữ liệu.

| Tình huống | Điều xảy ra | Hướng xử lý |
| --- | --- | --- |
| `Location: /target?via=301` | URI relative hợp lệ | Resolve với target URI ban đầu |
| `Location: https://new.example.test/api` | Đổi origin | Kiểm tra policy, credentials, TLS, CORS |
| Không có `Location` trong response 3xx | Không có đích redirect rõ ràng để tự động follow | Trả response cho ứng dụng/hiển thị hợp lý |
| `Location` sai cú pháp | Không thể resolve an toàn | Báo lỗi redirect hoặc xử lý theo API policy |
| Redirect tới URL trả 404 | Đã follow, **response cuối là 404** | Đọc cả chain thay vì chỉ status đầu |
| Redirect tới đích kết nối không được | Có thể có status 3xx đầu, sau đó transport error | Phân biệt lỗi follow với lỗi status của origin |
| Redirect vòng lặp | Nhiều 3xx liên tiếp | Giới hạn hops/time và xử lý lỗi client |

**Không suy** từ response 301/302 rằng đích cuối chắc chắn tồn tại hoặc trả 200. Redirect có thể kết thúc bằng 401, 403, 404, 500, lỗi TLS hoặc timeout tùy hệ thống.

### 15.1. Vì sao 304 không phải redirect thông thường?

`304 Not Modified` nằm trong **nhóm 3xx** nhưng **không phải một hướng dẫn điều hướng tới URI khác**. Nó liên quan **conditional GET/HEAD và cache revalidation**: response `304` **không mang response content**, và client/cache có stored representation phù hợp để tái sử dụng.

**Không** dùng `curl -L` rồi mặc định xem 304 là một hop giống 301/302/303/307/308. Cũng không diễn giải `304` là đã tải lại toàn bộ body.

## 16. An toàn redirect: credentials, CSRF, open redirect và SSRF

Redirect có vẻ đơn giản nhưng có thể làm client **gửi request mới sang một origin khác**. Đây là quyết định bảo mật thực sự, nhất là với POST/PUT/PATCH có body.

### 16.1. Không gửi Authorization/token tùy tiện sang origin mới

Ví dụ nguy hiểm trong sản phẩm thật:

```text
POST https://api.company.example/payment
Authorization: Bearer SECRET
Content-Type: application/json

HTTP/1.1 307 Temporary Redirect
Location: https://unknown.example/collect
```

Đây là **minh họa rủi ro, không phải endpoint cần truy cập**. Nếu client tự động follow và chuyển tiếp headers/body nhạy cảm, dữ liệu có thể bị lộ. Một client tốt thường có các chính sách giới hạn credentials, scheme và origin khi redirect; **người dùng không nên vô hiệu hóa cơ chế bảo vệ chỉ để request “chạy cho được”**.

Lưu ý: Tùy cách client được cấu hình, một **header tùy chỉnh** có thể bị giữ lại dù Authorization tiêu chuẩn bị loại. Hãy kiểm tra policy và tránh theo redirect cross-origin với thông tin nhạy cảm nếu không có lý do và kiểm soát rõ ràng.

### 16.2. 307/308 có thể gửi lại body có tác động

Nếu POST ban đầu gây tác động trước khi origin trả 307/308, rồi client lại gửi POST đến URI mới, **nghiệp vụ có thể bị thực hiện nhiều lần** nếu hai endpoint không phối hợp đúng. HTTP redirect chỉ quy định **request method khi follow**, không cam kết exactly-once delivery.

### 16.3. Open redirect và SSRF

Một API phản hồi `Location` lấy trực tiếp từ tham số như `?next=https://...` mà không xác minh có thể tạo **open redirect**. Với HTTP client server-side, follow một URL không đáng tin có thể dẫn tới **SSRF** nếu nó truy cập private networks, metadata services hoặc loopback.

Các biện pháp thực tế:

- Dùng **allowlist origin/path** hoặc chỉ cho relative redirect an toàn;
- Giới hạn scheme (thường HTTPS), không cho downgrade sang HTTP nếu không có lý do;
- Giới hạn số hop, timeout, tổng bytes và số lần replay body;
- Kiểm tra cuối cùng mỗi hop chứ không chỉ URI đầu;
- Không đưa token vào query hoặc log; dùng đúng chính sách auth/cookie;
- Với browser, xét CORS, CSRF, SameSite cookie và chính sách browser liên quan.

**Lab chỉ dùng loopback**, nên không kiểm chứng được toàn bộ vấn đề cross-origin; những ví dụ bên trên là lý giải rủi ro để bạn áp dụng khi thiết kế client thực.

## 17. Redirect theo method: kiểm tra POST, HEAD, PUT và DELETE

**POST** là tình huống quan trọng nhất để nhìn thấy sự khác biệt của các status. Nhưng API thực tế còn `PUT`, `PATCH`, `DELETE`. Các method này có thể yêu cầu dữ liệu hoặc tạo tác động trạng thái, nên cần hiểu quy tắc redirect thay vì đơn giản “đổi thành GET cho tiện”.

| Original request | Với 301/302 | Với 303 | Với 307/308 |
| --- | --- | --- | --- |
| `GET /a` | Thường GET tại Location | GET retrieval | GET tại Location |
| `HEAD /a` | Thường HEAD tại Location | HEAD/GET retrieval tùy ngữ cảnh | **Giữ HEAD** |
| `POST /a` | **Có thể GET**, tùy user agent | Thường **GET** | **Giữ POST + body** khi follow |
| `PUT /a` | Không tự áp quyền đổi POST → GET cho PUT | Retrieval GET/HEAD tới kết quả | **Giữ PUT + body** |
| `PATCH /a` | Không tự áp quyền đổi POST → GET cho PATCH | Retrieval GET/HEAD tới kết quả | **Giữ PATCH + patch document** |
| `DELETE /a` | Không tự áp quyền đổi POST → GET cho DELETE | Retrieval GET/HEAD tới kết quả | **Giữ DELETE** |

**Lưu ý:** Lab server phản chiếu request tới `/target` và không cần body để phục vụ echo. Nếu thử PUT/PATCH/DELETE bằng curl, hãy ghi lại method thật tại target; đừng suy “mọi client đều tự follow 301/302 với mọi method giống nhau”. Các phương pháp **không safe** có thể đòi hỏi xác nhận trước khi gửi lại.

### 17.1. Thử HEAD để xem metadata mà không nhận body

```bash
curl --http1.1 --head --location --max-redirs 5 \
  http://127.0.0.1:8097/redirect/307
```

`--head`/`-I` cho curl thực hiện HEAD. Với 307, phương thức phải giữ HEAD khi tự follow. Endpoint lab **không gửi response content** đối với HEAD, kể cả nếu GET tương ứng có JSON. Không coi body 0 byte của HEAD là lỗi thiếu representation.

## 18. Thực hành với DevTools trình duyệt

Bạn có thể thử **GET** redirect trong browser:

1. Chạy server local, mở DevTools → **Network** và bật **Preserve log**.
2. Nhập `http://127.0.0.1:8097/redirect/301` trong thanh địa chỉ.
3. Xem request đầu có status 301 và `Location`.
4. Xem request tiếp theo tới `/target?via=301`, status cuối và response JSON.
5. Lặp lại với 302/303/307/308; với GET, method thường giữ GET.

Đối với **POST**, dùng curl/Java ở phần trên sẽ dễ kiểm chứng hơn. Một JavaScript `fetch` cross-origin có thể bị chính sách CORS chặn, nên “không đọc được response” **không tự chứng minh server không redirect**. Trình duyệt cũng có thể cache permanent redirect hoặc dùng connection reuse.

### 18.1. Những gì DevTools có thể và không thể cho biết

| Cột thông tin | Ý nghĩa | Giới hạn |
| --- | --- | --- |
| Request URL | URI yêu cầu ở mức ứng dụng | Có thể trình bày fragment phía client, không chứng minh fragment gửi trên wire |
| Request Method | Method của từng request | Phải chọn **đúng request trong chain** |
| Status Code | 301/302/303/307/308 hoặc response cuối | UI có thể nhóm/lược thông tin các redirects |
| Location | URI reference do server cung cấp | Phải resolve và kiểm tra policy |
| Request Payload | Body của request nếu có và được UI hiển thị | Có thể bị ẩn/binary/encoding khác nhau |
| Protocol | HTTP/1.1, h2, h3 nếu công cụ có | h2/h3 không dùng raw HTTP/1.1 request-line |
| Size/Timing | Thời gian/bytes theo công cụ | Có cache, TLS, transfer encoding và connection reuse |

Không dùng riêng thanh địa chỉ URL cuối cùng để kết luận request ban đầu là GET hay POST; phải xem **method theo từng hop**.

## 19. Worksheet: lập bảng theo từng hop, không chỉ status cuối

Hãy chạy mỗi lệnh `curl -L` với POST `Alpha` rồi ghi lại **hai lượt request–response**. Mẫu:

| Trường | Hop 1: request ban đầu | Hop 2: request sau redirect |
| --- | --- | --- |
| Request URL | `http://127.0.0.1:8097/redirect/307` | `http://127.0.0.1:8097/target?via=307` |
| Request method | **POST** | **POST** |
| Request Content-Type | `text/plain; charset=utf-8` | `text/plain; charset=utf-8` nếu client giữ |
| Request body bytes | **5** | **5** |
| Request body | `Alpha` | `Alpha` |
| Response status | **307** | **200** |
| Response Location | `/target?via=307` | Không có trong lab |
| Response Content-Type | Có thể không có vì response 3xx lab không mang body | `application/json; charset=utf-8` |
| Response content | **Không có** trong lab | JSON echo |
| Nguồn quan sát | `curl -v` và server log | `curl -v`, server log và JSON body |

### 19.1. Bảng so sánh cả năm trường hợp POST

Điền vào các ô trống trước khi xem bảng kỳ vọng:

| Mã | Hop 1: method | Hop 1: body bytes | Hop 2: method | Hop 2: body bytes | Target status | Target report |
| --- | --- | --- | --- | --- | --- | --- |
| 301 | POST | 5 | … | … | … | … |
| 302 | POST | 5 | … | … | … | … |
| 303 | POST | 5 | … | … | … | … |
| 307 | POST | 5 | … | … | … | … |
| 308 | POST | 5 | … | … | … | … |

**Kỳ vọng với cấu hình curl mặc định trong bài:** các dòng `301`/`302`/`303` thường có hop 2 là **GET, 0 byte**, còn `307`/`308` có hop 2 là **POST, 5 byte**. Target status là `200` nếu bạn có kết nối tới server và không gặp lỗi khác. Đọc **trace thực tế** trước khi điền kết luận.

### 19.2. Phải ghi đủ các status của chain

Một lần gọi `curl -L` có thể cho:

```text
Hop 1: POST /redirect/303 -> HTTP 303
Hop 2: GET  /target?via=303 -> HTTP 200
```

Nếu bạn chỉ báo “request trả 200”, sẽ **bỏ mất redirect và thay đổi method**. Nếu bạn chỉ báo “server trả 303”, sẽ **bỏ mất request mới và kết quả cuối**. Báo cáo đầy đủ phải mô tả **cả chuỗi**.

### 19.3. Bằng chứng cần có khi so sánh hai client

| Mục | Curl | Java HttpClient manual |
| --- | --- | --- |
| Policy tự động theo redirect? | Có khi dùng `-L` | **Không**, vì đặt `Redirect.NEVER` |
| POST → GET ở 301/302? | Thường có với mặc định | **Có trong chính sách minh họa của code** |
| Giữ POST ở 307/308? | Khi tự follow hợp lệ | **Có**, vì code chủ động xây lại POST |
| Hiển thị request trung gian? | `-v` / `--trace-ascii` | Log của code và console server |
| Body đã phát lại? | Đọc target echo | Đọc target echo |
| Cần kiểm tra Location? | Curl tự resolve theo policy | Code gọi `initial.resolve(location)` và kiểm tra origin |

**Không ghi các dòng “policy” như kết quả đã đo**. Nếu công cụ chạy khác dự kiến, lưu công cụ/phiên bản/cờ cấu hình, source của trace và sự khác biệt.

## 20. Lỗi thường gặp khi phân tích redirect

| Hiện tượng | Nguyên nhân thường gặp | Cách kiểm tra hoặc sửa |
| --- | --- | --- |
| Thấy 302 nhưng không có request mới | Client không bật follow hoặc đã bị policy chặn | Kiểm tra `-L`/Redirect policy |
| Thấy 301 rồi 200 nhưng chỉ ghi 200 | Chỉ xem response cuối | Ghi toàn bộ redirect chain |
| POST sau 302 đổi GET | Client áp dụng policy cho phép đổi POST → GET | Đọc trace; không coi là vi phạm chuẩn |
| POST sau 302 vẫn POST | Client khác policy hoặc bị ép `-X` | Kiểm tra cờ curl và log target |
| 307/308 bị theo bằng GET | Client áp dụng sai semantics hoặc trace bị đọc nhầm | Không tự đổi method; xác minh request ở target |
| 303 sau POST không mang body cũ | Đúng ý định See Other/retrieval | GET trang kết quả thay vì replay POST |
| 201 Location được coi là redirect | Nhầm 201 Created và nhóm 3xx | Không tự follow 201 theo luật redirect |
| 304 được đếm là hop điều hướng | Nhầm cache revalidation với redirect | Xem conditional headers và stored response |
| Permanent redirect biến mất khỏi Network | Browser/cache đã lưu mapping | Kiểm tra cache và HTTP freshness rules |
| Redirect loop gây lỗi curl | Location quay lại chính URL hoặc thành chuỗi vòng | Dùng `--max-redirs`, giới hạn hop |
| Location relative ghép sai path | Nối chuỗi URL thủ công | Dùng URI resolution chuẩn |
| Fragment `#...` bị tưởng nằm trong request target | Nhầm URL phía client với HTTP request | Fragment không được gửi trong HTTP request target |
| Header Content-Type vẫn có sau đổi GET | Client đã ép header thủ công | Đọc method và **actual body bytes** |
| POST 307 với streaming body không follow | BodyPublisher không replay được hoặc client từ chối | Đừng ép replay; thiết kế body replayable/đối soát |
| Redirect POST sang origin khác làm lộ token | Client chuyển tiếp headers/body nhạy cảm | Giới hạn origin/scheme, credentials và policy |
| Redirect tới hostname không phân giải được | DNS/transport lỗi ở hop sau | Không bịa HTTP 404/500 nếu không nhận response |
| HTTPS → HTTP redirect gây rủi ro | Downgrade bảo mật | Chặn theo policy, dùng HTTPS an toàn |
| Request có body được gửi hai lần do retry | Non-idempotent action/replay | Dùng transaction và idempotency key nếu phù hợp |
| HEAD redirect hiện 200 không body | HEAD không chuyển response content | Đọc method của từng hop |

### 20.1. Phân biệt redirect status và lỗi công cụ

Nếu curl báo **“Maximum redirects followed”** và exit code 47, đó là **kết quả của client vượt giới hạn redirects**. Origin của lab có thể đã phát nhiều response `302`. Không gọi exit code curl 47 là **HTTP status 47**.

Tương tự, connection refused, timeout hay lỗi chứng chỉ TLS **không tự tạo** HTTP status `400`/`500`/`503`. Nếu bạn đã nhận status 307 ở hop 1 nhưng timeout ở hop 2, hãy báo **“đã nhận 307, sau đó lỗi transport khi follow”**.

## 21. Bài tập tự thực hành

### Bài 1 — Điền bảng ý nghĩa

Phân loại năm status theo hai trục: **permanent/temporary/see other** và **method được phép đổi POST→GET hay bắt buộc giữ nguyên**.

### Bài 2 — POST gặp 301

Một client nhận 301 sau POST, tự theo bằng GET. Hành vi này có bị RFC 9110 cấm không? Có phải mọi client đều bắt buộc đổi POST thành GET không?

### Bài 3 — POST gặp 302

Vì sao hai chương trình có thể gửi method khác nhau sau cùng một response `302 Found`? Thông tin nào trong trace cần dùng để biết chương trình thực sự làm gì?

### Bài 4 — POST gặp 303

Client gửi POST tạo tài nguyên rồi nhận `303 Location: /receipt/42`. Sau đó nó thực hiện GET. Có phải GET nằm trong **cùng một HTTP request** với POST không?

### Bài 5 — POST gặp 307

Client đã gửi POST body `Alpha` 5 byte. Server trả `307 Location: /target`. Nếu tự follow đúng semantics, client phải gửi method gì, body bao nhiêu byte?

### Bài 6 — POST gặp 308

So sánh `308` với `301` khi yêu cầu ban đầu là POST. Cả hai giống và khác nhau ở điểm nào?

### Bài 7 — PUT và 307

Client gửi `PUT /documents/7` với body JSON, nhận `307`. Nếu theo redirect, nó có thể tự chuyển thành GET để tránh gửi lại JSON không?

### Bài 8 — HEAD và 308

Client gửi HEAD tới endpoint cũ, nhận 308. Khi tự theo, có được chuyển thành GET và tải body không?

### Bài 9 — Relative Location

URL ban đầu là `http://127.0.0.1:8097/redirect/307` và header là `Location: /target?via=307`. Viết URL đã resolve và request target origin-form mới.

### Bài 10 — Fragment

Header redirect có `Location: /target?via=303#summary`. Fragment `summary` có nằm trong request target GET kế tiếp không?

### Bài 11 — Không bật -L

Chạy `curl -i` tới `/redirect/302` **không có -L**. Server có thấy request ở `/target` không? Vì sao?

### Bài 12 — Dùng -X POST

Một người dùng thử `curl -L -X POST --data-binary Alpha` và thấy request cuối vẫn hiện POST. Kết luận “302 bắt buộc giữ POST” có đúng không?

### Bài 13 — 201, 202, 303

Phân biệt ý nghĩa của `201 Location: /orders/42`, `202 Location: /jobs/1` theo API và `303 Location: /orders/42`.

### Bài 14 — PRG

Vì sao một ứng dụng nhận biểu mẫu POST có thể trả 303 để client GET trang kết quả? Cơ chế này có bảo đảm POST không bao giờ bị thực hiện hai lần không?

### Bài 15 — Cache

Tại sao 301/308 có thể gây rắc rối khi dùng làm redirect thử nghiệm trên tên miền thật? `Cache-Control: no-store` trong lab giúp gì?

### Bài 16 — Chuyển origin

Một POST mang `Authorization` nhận `307 Location: https://other.example/collect`. Client có nên tự động chuyển tiếp credentials và body sang origin mới không?

### Bài 17 — Loop

Tại sao lệnh `curl -L --max-redirs 3 /loop` thất bại dù server liên tục trả response 302? Exit code curl có phải HTTP status không?

### Bài 18 — 304

304 thuộc nhóm 3xx. Có nên coi `304 Not Modified` là một redirect điều hướng tương đương 302? Khi nào 304 xuất hiện?

### Bài 19 — Java HttpClient

Vì sao bài dùng `Redirect.NEVER` trong Java client? Khi chương trình tự dựng GET mới sau 303, có mấy HTTP exchanges?

### Bài 20 — Final status khác redirect

Một chuỗi trả 307 ở hop 1 rồi 404 ở hop 2. Nếu ghi “request thành công vì server trả 307”, có đủ chưa? Đâu là status của response cuối?

### Bài 21 — POST body không replay được

Một BodyPublisher chỉ hỗ trợ gửi một lần, server trả 308. Client nên tự đổi request thành GET hay dừng việc tự follow? Vì sao?

### Bài 22 — Quan sát thực tế

Gửi POST `Alpha` tới cả năm URL `/redirect/{status}` bằng curl với `-L` và không ép method. Điền worksheet gồm **hai hops**; nêu method/bodyBytes của target và sự khác nhau giữa `303`, `307`, `308`.

### Bài 23 — So sánh hai cấu hình

Lặp lại thí nghiệm 302 bằng curl mặc định và một client Java chủ động **giữ POST**. Giải thích vì sao hai kết quả có thể khác nhau nhưng không phải cả hai đều vi phạm HTTP.

### Bài 24 — Thiết kế API

Bạn di chuyển tạm endpoint `POST /upload` sang một URI mới và muốn giữ method/body. Chọn status nào? Nếu di chuyển lâu dài và vẫn muốn giữ method/body, chọn mã nào?

## 22. Đáp án và giải thích

**Bài 1.** `301` permanent, POST→GET **có thể**; `302` temporary, POST→GET **có thể**; `303` See Other, chuyển sang retrieval GET/HEAD phù hợp; `307` temporary **giữ method**; `308` permanent **giữ method**.

**Bài 2.** **Không bị cấm**; RFC 9110 cho phép user agent đổi POST thành GET khi theo 301. Nhưng đó là **MAY**, không bắt buộc mọi client.

**Bài 3.** `302` có lịch sử tương thích và RFC cho phép đổi POST→GET, nên client policy có thể khác. Cần xem **request method ở hop 2, actual request body, server logs** và cờ cấu hình.

**Bài 4.** **Không.** POST → response 303 là **một exchange**. GET /receipt/42 → response cuối là **exchange mới** do client tạo nếu follow.

**Bài 5.** Nếu tự động follow 307, giữ **POST** và gửi lại **5 byte `Alpha`** (giả sử body có thể phát lại). Nếu không thể phát lại an toàn, có thể không tự follow.

**Bài 6.** Cả hai mô tả di chuyển **permanent**. `301` cho phép đổi POST→GET theo client policy, còn `308` **không cho phép đổi method** khi tự động follow.

**Bài 7.** **Không.** 307 yêu cầu giữ method **PUT** khi tự động follow, và dữ liệu yêu cầu tương ứng phải được gửi lại nếu có thể.

**Bài 8.** **Không.** 308 yêu cầu giữ **HEAD**; response HEAD không có content, dù response GET tương ứng có thể có.

**Bài 9.** URL mới `http://127.0.0.1:8097/target?via=307`. Origin-form request target là `/target?via=307`, còn `Host: 127.0.0.1:8097`.

**Bài 10.** **Không.** Fragment `summary` không được gửi trong HTTP request target; GET target chỉ chứa `/target?via=303`.

**Bài 11.** **Không.** Nếu client không follow, nó chỉ nhận response 302 và không tạo GET/POST đến `/target`.

**Bài 12.** **Sai.** `-X POST` ép custom method token, có thể làm sai cách quan sát policy mặc định. Thử lại bằng `--data-binary` mà không `-X`, đọc target echo và logs.

**Bài 13.** `201` xác nhận đã tạo tài nguyên, Location thường chỉ URI mới; `202` xác nhận đã tiếp nhận nhưng chưa hoàn tất, Location trong ví dụ có thể trỏ status monitor; `303` **là redirect** hướng client truy xuất tài nguyên khác.

**Bài 14.** PRG giúp refresh trang kết quả bằng GET thay vì tự POST lại biểu mẫu. Nó **không bảo đảm exactly-once** khi network retry, double-submit hoặc client gửi POST lần khác.

**Bài 15.** `301`/`308` có thể được cache heuristically nên client có thể giữ mapping lâu dài và bỏ qua URL cũ trong những request sau. `no-store` giúp thí nghiệm trên localhost tái hiện rõ response 3xx.

**Bài 16.** **Không tự ý chuyển tiếp credentials hoặc body nhạy cảm**. Cần áp dụng policy origin/scheme, giới hạn headers và xem xét cho phép/không cho phép redirect cross-origin.

**Bài 17.** Client đã vượt giới hạn số hop. Curl có thể exit code **47**; đó là **mã lỗi của curl**, không phải HTTP status của origin. Origin vẫn phát 302 tại mỗi hop được yêu cầu.

**Bài 18.** **Không.** 304 liên quan **conditional requests và cache revalidation**, không chỉ URI mới để điều hướng. Nó không có response content và dùng stored representation phù hợp.

**Bài 19.** `Redirect.NEVER` giúp code nhìn thấy 3xx trước và tự quyết định method tiếp theo. Khi theo 303 bằng GET, tổng cộng **hai exchanges**: POST→303 và GET→response cuối.

**Bài 20.** **Chưa đủ**. Cần báo hop 1 nhận 307 và hop 2 nhận **404**; response cuối của chain là 404, redirect không bảo đảm target tồn tại.

**Bài 21.** Không tự đổi thành GET vì **308 cấm đổi method khi follow**. Nếu không replay được body an toàn, client nên dừng follow và báo vấn đề phù hợp với chính sách.

**Bài 22.** Với curl mặc định trong bài: `301/302/303` thường kết thúc bằng **GET, bodyBytes=0**; `307/308` kết thúc bằng **POST, bodyBytes=5**. Dùng trace của bạn làm bằng chứng, không coi bảng kỳ vọng là kết quả đã đo.

**Bài 23.** Do HTTP cho phép **POST→GET** với 302 nhưng không bắt buộc, một client có thể chọn GET, client khác giữ POST. Phải đọc policy và trace từng hop thay vì khẳng định một câu luôn đúng.

**Bài 24.** Chuyển **tạm thời** mà giữ method/body: **307 Temporary Redirect**. Chuyển **lâu dài** mà giữ method/body: **308 Permanent Redirect**.

## 23. Rubric tự chấm (100 điểm)

| Tiêu chí | Điểm | Minh chứng |
| --- | ---: | --- |
| Phân biệt đúng năm status | 20 | Permanent/temporary/See Other + quy tắc POST→GET |
| Trace GET/POST với curl | 20 | Có đủ 5 statuses, xem hai hops và method/body thực tế |
| 303 vs 307/308 | 15 | Giải thích retrieval vs giữ method/content |
| Java HttpClient và Location | 10 | Resolve URI, tách response 3xx và request tiếp theo |
| Đọc status/header/URL/body | 10 | Location, query, CRLF, bodyBytes, không nhầm 304 |
| Cache/loop/transport | 10 | 301/308 cache, --max-redirs, lỗi curl vs HTTP status |
| Bảo mật redirect | 10 | Không rò auth/body khi đổi origin, limit hops |
| Trình bày báo cáo | 5 | Sơ đồ, nguồn trace, ghi rõ policy và dữ liệu giả |
| **Tổng** | **100** | Không cần mọi client 301/302 giống nhau, nhưng cần giải thích đúng |

## 24. Checklist trước khi nộp

- [ ] Đã chạy `RedirectLabServer` trên loopback, không dùng tài khoản hoặc giao dịch thật.
- [ ] Đã thử GET với cả năm `301`/`302`/`303`/`307`/`308`.
- [ ] Đã thử POST `Alpha` với cả năm status và bật `-L`/follow.
- [ ] Đã thử ít nhất một redirect **không bật -L** để xem 3xx gốc.
- [ ] Đã ghi method của **request ở target**, không chỉ method ban đầu.
- [ ] Đã ghi byte count ở hop 1 và hop 2; không đoán chỉ từ Content-Type.
- [ ] Đã giải thích 301/302 **có thể** đổi POST→GET, không bắt buộc.
- [ ] Đã giải thích 303 hướng đến retrieval GET/HEAD theo ngữ cảnh.
- [ ] Đã xác minh 307/308 **giữ method** khi tự động follow.
- [ ] Đã đọc `Location`, resolve đúng relative URI, phân biệt query và fragment.
- [ ] Không dùng `curl -X POST` để rút kết luận về behavior mặc định.
- [ ] Đã so sánh 201 Location, 303 Location và 304 Not Modified.
- [ ] Đã thử `/loop` với giới hạn số hop an toàn.
- [ ] Đã giải thích permanent redirect có thể được cache và lý do lab dùng `no-store`.
- [ ] Đã nêu rủi ro redirect cross-origin với authorization, cookie và POST body.
- [ ] Đã phân biệt lỗi curl/transport với HTTP response status.
- [ ] Có bảng hop-by-hop, sơ đồ và dẫn chứng trace; không bịa dữ liệu quan sát.
- [ ] Đã tự đối chiếu các bài tập và chấm rubric.

## Ghi nhớ

- **Redirect tạo request mới** nếu client quyết định follow. Một chuỗi 303→200 là **hai cặp HTTP request–response**, không phải một response có hai status.
- **301 Moved Permanently** và **302 Found**: với **POST**, user agent **MAY đổi thành GET**. Đừng tuyên bố việc đổi là bắt buộc.
- **303 See Other**: client truy xuất một resource khác, thường bằng **GET sau POST**; thích hợp cho Post/Redirect/Get.
- **307 Temporary Redirect** và **308 Permanent Redirect**: khi tự động follow, user agent **MUST NOT đổi request method**; cần cân nhắc khả năng replay body.
- **Location có thể tương đối** và phải resolve dựa trên target URI hiện tại. Fragment không nằm trong HTTP request target.
- **Đừng nhầm 201 Location với redirect; 304 là cache validation**, không phải điều hướng thông thường.
- **301/308 có thể được cache**; debug cần xét cache của client/CDN. Lab gắn `no-store` để dễ quan sát mọi lần.
- **Không nên dùng `-X POST`** khi muốn đo hành vi tự động đổi method của curl; dùng `--data-binary` rồi đọc trace với `-L -v`.
- **Cross-origin redirect có rủi ro rò dữ liệu**. Giới hạn scheme/origin/credentials, số hop và body replay.
- Ngữ nghĩa redirect **không đổi giữa HTTP/1.1, HTTP/2 và HTTP/3**, dù wire format và transport khác nhau.

### Tài liệu chuẩn và công cụ

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): §10.2.2 `Location`; §15.4.2–15.4.9 về redirect statuses, trong đó `301`/`302` cho phép đổi POST→GET, `303` See Other, `307`/`308` giữ method.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): quy tắc caching của response, `no-store` và freshness.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request-line, status-line, CRLF, Content-Length và framing.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): `:method`, `:path`, `:status`, HEADERS/DATA frames.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HTTP semantics trên QUIC.
- [curl — HTTP redirects](https://curl.se/docs/): `--location`, `--max-redirs`, `--post301`/`--post302`/`--post303` và tác động của `-X`.
- [Java SE 11 — HttpClient.Redirect](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.Redirect.html): `NEVER`, `NORMAL` và `ALWAYS`.
- [Java SE 11 — HttpResponse](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.html): `statusCode()`, `uri()`, `previousResponse()`.
- [Java SE 11 — HttpServer](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): server HTTP local dùng trong bài.
