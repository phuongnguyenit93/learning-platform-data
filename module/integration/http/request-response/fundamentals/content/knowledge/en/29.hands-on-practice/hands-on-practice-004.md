# Thực nghiệm GET, HEAD, POST, PUT, PATCH, DELETE và OPTIONS

Trong HTTP, **method** cho biết client muốn thực hiện loại thao tác nào đối với **tài nguyên đích**. Cùng một URI như `/notes/1` có thể nhận `GET` để đọc, `HEAD` để lấy metadata, `PUT` để thay thế toàn bộ, `PATCH` để sửa một phần, `DELETE` để yêu cầu xóa và `OPTIONS` để hỏi các khả năng giao tiếp. `POST` thường gửi dữ liệu đến tài nguyên xử lý, chẳng hạn `/notes` để tạo một ghi chú.

Nhưng hiểu tên method mới là bước đầu. Trong thực tế, bạn còn phải **đọc đúng URL, request headers, request body, response status, ETag, Location, Allow và response content**; phân biệt method nào *safe*, method nào *idempotent*; hiểu vì sao lặp lại `POST` có thể tạo hai tài nguyên, còn lặp lại `DELETE` có thể nhận status khác nhưng vẫn idempotent.

Bài thuộc chương **Thực hành tổng hợp**, trong học phần HTTP request–response fundamentals. Ta sẽ sử dụng một **máy chủ Java 11+ trên loopback**, thử cả bảy method bằng `curl` và Java `HttpClient`, quan sát thay đổi trạng thái, rồi đối chiếu với HTTP/1.1 raw messages, cache, redirect, content negotiation, conditional requests, kết nối và HTTP/2/3.

**Kết quả cần đạt:** Chạy được lab, lập được bảng trace cho bảy method, hiểu chính xác ý nghĩa của từng request–response, chỉ ra request body nào là representation đầy đủ hay patch document, và giải thích được tính safe/idempotent cùng các status `200`, `201`, `204`, `304`, `404`, `405`, `412`, `415`.

## 1. Bản đồ bảy HTTP methods trước khi thực nghiệm

| Method | Ý định chính | Safe? | Idempotent theo semantics? | Status thường thấy |
| --- | --- | --- | --- | --- |
| **`GET`** | Lấy representation hiện tại của target | **Có** | **Có** | `200`, `206`, `304`, `404` |
| **`HEAD`** | Lấy metadata như GET nhưng không nhận response content | **Có** | **Có** | `200`, `304`, `404` |
| **`POST`** | Gửi representation để target xử lý theo ngữ nghĩa của nó | Không | **Không mặc định** | `200`, `201`, `202`, `204` |
| **`PUT`** | Tạo hoặc thay thế trạng thái target bằng representation được gửi | Không | **Có** | `200`, `201`, `204` |
| **`PATCH`** | Áp dụng một tập thay đổi theo định dạng patch document | Không | **Không mặc định** | `200`, `204`; lỗi `409`/`412` |
| **`DELETE`** | Yêu cầu xóa liên kết/trạng thái của target | Không | **Có** | `200`, `202`, `204`, `404` |
| **`OPTIONS`** | Hỏi tùy chọn/các khả năng giao tiếp với target hoặc server | **Có** | **Có** | `200`, `204` |

**Safe** nghĩa là client **không yêu cầu thay đổi trạng thái** khi dùng method. Server vẫn có thể ghi log, tăng số liệu thống kê hoặc thực hiện hiệu ứng phụ không phải tác động được client yêu cầu. **Idempotent** nghĩa là **hiệu ứng dự định trên server của nhiều request giống hệt nhau tương đương với một request**, không có nghĩa từng response phải giống nhau.

**Lưu ý:** Bảng nói về **ngữ nghĩa chuẩn**, không cam kết mọi API đều hỗ trợ tất cả method hoặc mọi endpoint sẽ trả cùng một status. Ví dụ endpoint lab của chúng ta cho phép `PUT` **chỉ khi tài nguyên đã tồn tại**, dù HTTP `PUT` nói chung **cũng có thể tạo** tài nguyên mới.

## 2. Thiết kế lab: một collection và nhiều tài nguyên ghi chú

Máy chủ giả định:

```text
Base URL: http://127.0.0.1:8094

POST     /notes       -> tạo một ghi chú mới
OPTIONS  /notes       -> liệt kê method mà collection hỗ trợ

GET      /notes/{id}  -> đọc nội dung
HEAD     /notes/{id}  -> xem metadata, không có body
PUT      /notes/{id}  -> thay toàn bộ nội dung
PATCH    /notes/{id}  -> nối thêm đoạn text theo hợp đồng lab
DELETE   /notes/{id}  -> xóa ghi chú
OPTIONS  /notes/{id}  -> xem method và patch media type hỗ trợ
```

Ta dùng **plain text UTF-8** làm toàn bộ representation. Một ghi chú có thể chứa `Alpha`, `Beta` hoặc `Beta!`. Điều này giúp nhìn rõ **đúng số byte content** mà không cần thêm thư viện JSON bên ngoài.

| Thành phần | Quy ước của lab |
| --- | --- |
| Collection URI | `/notes` |
| Item URI | `/notes/1`, `/notes/2`, ... |
| Representation của item | `text/plain; charset=utf-8` |
| POST body | Nội dung text của ghi chú mới |
| PUT body | Toàn bộ nội dung text **thay thế** |
| PATCH body | Chuỗi text **nối thêm**, không phải representation đầy đủ |
| PATCH content type | `application/vnd.example.append-text` — **định dạng minh họa riêng của lab** |
| ETag | Strong tag giả định, dạng `"note-1-v1"` |
| Cache | GET có `Cache-Control: private, no-cache`; thao tác khác dùng `no-store` |
| Bộ nhớ | Lưu trong RAM; restart server sẽ đặt lại dữ liệu |

**Cảnh báo về PATCH:** `application/vnd.example.append-text` là một **media type minh họa riêng của API thử nghiệm, không phải chuẩn patch document thông dụng đã đăng ký cho sản phẩm**. Nó được định nghĩa tại đây là “nối các byte UTF-8 đã giải mã vào cuối nội dung hiện tại”. Trong API thực tế, bạn có thể gặp **`application/json-patch+json`** (RFC 6902) hoặc **`application/merge-patch+json`** (RFC 7396); chúng có cú pháp và quy tắc xử lý **khác hẳn**.

**Phạm vi bảo mật:** Máy chủ chỉ lắng nghe `127.0.0.1`, không có tài khoản hay dữ liệu cá nhân. Chỉ sử dụng trên máy thực hành; không đưa mã demo ra Internet hay dùng thay database production.

## 3. Chuẩn bị công cụ và cách đọc kết quả

Bạn cần **JDK 11+**, terminal, và `curl`. Nhánh Java HttpClient là phần bổ sung không bắt buộc nếu bạn chỉ muốn dùng `curl`. Một trình duyệt có **Developer Tools → Network** có thể hỗ trợ quan sát nhưng không phải công cụ tốt nhất để gửi mọi method nếu không có mã JavaScript phù hợp.

Mở terminal để kiểm tra:

```bash
java -version
javac -version
curl --version
```

Đây chỉ là các lệnh **hướng dẫn người học chạy**, không phải kết quả đã đo trên máy bạn. Với Windows PowerShell, gọi `curl.exe` nếu lệnh `curl` được ánh xạ sang `Invoke-WebRequest`. Các câu lệnh mẫu bên dưới dùng cú pháp shell Bash; PowerShell có thể cần điều chỉnh quoting.

### 3.1. Quy tắc đọc trace

Trong các ví dụ:

```http
POST /notes HTTP/1.1
Host: 127.0.0.1:8094
Content-Type: text/plain; charset=utf-8
Content-Length: 5

Alpha
```

**Method + request target + protocol** nằm trong request-line HTTP/1.1; `Host` xác định authority; `Content-Type` mô tả request content; `Content-Length: 5` là **5 byte ASCII** của `Alpha`. Dòng trống giữa headers/body biểu diễn **CRLFCRLF** trên wire.

Server có thể trả:

```http
HTTP/1.1 201 Created
Location: /notes/1
Content-Type: text/plain; charset=utf-8
Content-Length: 5

Alpha
```

Ở đây `201` báo tạo thành công, `Location` chỉ tài nguyên được tạo, body phản ánh text đang lưu. **Client có thể gửi GET mới đến Location** để xem resource, nhưng `201` không tự động là redirect.

## 4. Mô hình trạng thái của các thao tác

Giả sử máy chủ vừa được khởi động lại, chưa có ghi chú nào:

```mermaid
stateDiagram-v2
    [*] --> Empty: server khởi động
    Empty --> Alpha: POST /notes với body Alpha
    Alpha --> Beta: PUT /notes/1 với body Beta
    Beta --> BetaBang: PATCH /notes/1 với body !
    BetaBang --> Deleted: DELETE /notes/1
    Deleted --> [*]
    note right of Alpha
      GET đọc Alpha
      HEAD chỉ nhận metadata
      OPTIONS không sửa nội dung
    end note
```

Trạng thái trên chỉ mô tả **ghi chú id=1 trong một lần chạy lab**. `GET`, `HEAD` và `OPTIONS` không yêu cầu đổi nội dung; `POST` tạo item; `PUT` thay thế; `PATCH` áp dụng phép nối thêm; `DELETE` làm item không còn tồn tại trong collection.

## 5. Viết máy chủ Java 11+ hỗ trợ cả bảy method

Tạo **file riêng của bài thực hành** `HttpMethodsLab.java` trong một thư mục local do bạn kiểm soát, không phải trong dự án production. Mã dưới đây dùng module `jdk.httpserver` có sẵn ở JDK.

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Map;

public class HttpMethodsLab {
    private static final Object LOCK = new Object();
    private static final Map<Integer, Note> NOTES = new HashMap<>();
    private static int nextId = 1;
    private static final int MAX_BODY_BYTES = 1024;
    private static final String PATCH_TYPE =
            "application/vnd.example.append-text";

    static final class Note {
        String text;
        int version = 1;
        Note(String text) { this.text = text; }
    }

    static String etag(int id, Note note) {
        return "\"note-" + id + "-v" + note.version + "\"";
    }

    static boolean hasMediaType(HttpExchange x, String expected) {
        String value = x.getRequestHeaders().getFirst("Content-Type");
        return value != null
                && value.split(";", 2)[0].trim().equalsIgnoreCase(expected);
    }

    static byte[] readLimited(HttpExchange x) throws IOException {
        // 1025 bytes là tín hiệu request quá giới hạn lab.
        byte[] bytes = x.getRequestBody().readNBytes(MAX_BODY_BYTES + 1);
        return bytes.length > MAX_BODY_BYTES ? null : bytes;
    }

    static void cacheControl(HttpExchange x, String value) {
        x.getResponseHeaders().set("Cache-Control", value);
    }

    static void sendText(HttpExchange x, int status, String content)
            throws IOException {
        byte[] bytes = content.getBytes(StandardCharsets.UTF_8);
        x.getResponseHeaders().set(
                "Content-Type", "text/plain; charset=utf-8");
        if (x.getResponseHeaders().getFirst("Cache-Control") == null) {
            cacheControl(x, "no-store");
        }
        x.sendResponseHeaders(status, bytes.length);
        try (OutputStream output = x.getResponseBody()) {
            output.write(bytes);
        }
    }

    static void sendEmpty(HttpExchange x, int status) throws IOException {
        if (x.getResponseHeaders().getFirst("Cache-Control") == null) {
            cacheControl(x, "no-store");
        }
        // -1: không gửi response content (HEAD/204/304).
        x.sendResponseHeaders(status, -1);
    }

    static void setAllow(HttpExchange x, boolean collection) {
        if (collection) {
            x.getResponseHeaders().set("Allow", "POST, OPTIONS");
        } else {
            x.getResponseHeaders().set(
                    "Allow", "GET, HEAD, PUT, PATCH, DELETE, OPTIONS");
            x.getResponseHeaders().set("Accept-Patch", PATCH_TYPE);
        }
    }

    // Lab chỉ hỗ trợ một strong ETag hoặc wildcard trong If-Match.
    static boolean ifMatchFails(HttpExchange x, String currentTag) {
        String value = x.getRequestHeaders().getFirst("If-Match");
        return value != null
                && !value.equals(currentTag)
                && !value.equals("*");
    }

    // Lab chỉ hỗ trợ một tag hoặc wildcard cho conditional GET/HEAD.
    static boolean ifNoneMatchFails(HttpExchange x, String currentTag) {
        String value = x.getRequestHeaders().getFirst("If-None-Match");
        return value != null && (value.equals("*")
                || value.equals(currentTag)
                || value.equals("W/" + currentTag));
    }

    static void route(HttpExchange x) throws IOException {
        String method = x.getRequestMethod();
        String path = x.getRequestURI().getPath();
        System.out.println(method + " " + x.getRequestURI());

        if ("/notes".equals(path)) {
            if ("OPTIONS".equals(method)) {
                setAllow(x, true);
                sendEmpty(x, 204);
                return;
            }
            if (!"POST".equals(method)) {
                setAllow(x, true);
                sendText(x, 405, "Method Not Allowed");
                return;
            }
            if (!hasMediaType(x, "text/plain")) {
                sendText(x, 415, "Expected text/plain");
                return;
            }
            byte[] bytes = readLimited(x);
            if (bytes == null) {
                sendText(x, 413, "Body too large");
                return;
            }
            if (bytes.length == 0) {
                sendText(x, 400, "Body required");
                return;
            }
            String content = new String(bytes, StandardCharsets.UTF_8);
            int id = nextId++;
            NOTES.put(id, new Note(content));
            x.getResponseHeaders().set("Location", "/notes/" + id);
            sendText(x, 201, content);
            return;
        }

        if (!path.matches("/notes/[0-9]+")) {
            sendText(x, 404, "Not Found");
            return;
        }
        int id;
        try {
            id = Integer.parseInt(path.substring("/notes/".length()));
        } catch (NumberFormatException invalidId) {
            sendText(x, 404, "Not Found");
            return;
        }

        if ("OPTIONS".equals(method)) {
            setAllow(x, false);
            sendEmpty(x, 204);
            return;
        }
        if (!("GET".equals(method) || "HEAD".equals(method)
                || "PUT".equals(method) || "PATCH".equals(method)
                || "DELETE".equals(method))) {
            setAllow(x, false);
            sendText(x, 405, "Method Not Allowed");
            return;
        }

        Note note = NOTES.get(id);
        if (note == null) {
            sendText(x, 404, "Not Found");
            return;
        }

        String currentTag = etag(id, note);
        if ("GET".equals(method) || "HEAD".equals(method)) {
            x.getResponseHeaders().set("ETag", currentTag);
            cacheControl(x, "private, no-cache");
            if (ifMatchFails(x, currentTag)) {
                sendText(x, 412, "Precondition Failed");
                return;
            }
            if (ifNoneMatchFails(x, currentTag)) {
                sendEmpty(x, 304);
                return;
            }
            if ("HEAD".equals(method)) {
                x.getResponseHeaders().set(
                        "Content-Type", "text/plain; charset=utf-8");
                sendEmpty(x, 200);
            } else {
                sendText(x, 200, note.text);
            }
            return;
        }

        if ("PUT".equals(method) || "PATCH".equals(method)) {
            String requiredType = "PUT".equals(method)
                    ? "text/plain" : PATCH_TYPE;
            if (!hasMediaType(x, requiredType)) {
                sendText(x, 415, "Unsupported Media Type");
                return;
            }
            byte[] bytes = readLimited(x);
            if (bytes == null) {
                sendText(x, 413, "Body too large");
                return;
            }
            if (bytes.length == 0) {
                sendText(x, 400, "Body required");
                return;
            }
            if (ifMatchFails(x, currentTag)) {
                sendText(x, 412, "Precondition Failed");
                return;
            }
            String content = new String(bytes, StandardCharsets.UTF_8);
            if ("PUT".equals(method)) {
                note.text = content;        // Thay toàn bộ representation
            } else {
                note.text += content;       // Patch format riêng: nối thêm
            }
            note.version++;
            sendEmpty(x, 204);
            return;
        }

        // Chỉ còn DELETE; đã kiểm tra item tồn tại.
        if (ifMatchFails(x, currentTag)) {
            sendText(x, 412, "Precondition Failed");
            return;
        }
        NOTES.remove(id);
        sendEmpty(x, 204);
    }

    static void handle(HttpExchange x) throws IOException {
        try {
            // Check validator và ghi dữ liệu nằm trong cùng critical section.
            synchronized (LOCK) {
                route(x);
            }
        } finally {
            x.close();
        }
    }

    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 8094), 0);
        server.createContext("/", HttpMethodsLab::handle);
        server.start();
        System.out.println("Lab at http://127.0.0.1:8094");
    }
}
```

### 5.1. Lab này làm được gì và cố ý chưa làm gì?

Máy chủ **có thể thực hiện cả bảy method**, lưu note trong RAM, sinh validator khi đọc, kiểm tra một strong `If-Match` hoặc `*` khi cập nhật/xóa, và hỗ trợ `If-None-Match` một tag cho `GET`/`HEAD`. Khối `synchronized (LOCK)` giữ **kiểm tra trạng thái và ghi nhất quán** trong phạm vi lab này.

Đây **không phải HTTP server production**. Đặc biệt:

- Chưa triển khai đầy đủ cú pháp danh sách ETag, các field điều kiện bằng ngày, toàn bộ precedence của RFC 9110, byte range, authentication, authorization hay xử lý JSON.
- Mới chấp nhận patch document **nối text**, chưa hỗ trợ JSON Patch hoặc JSON Merge Patch chuẩn.
- Chưa có database, transaction đa tài nguyên, giới hạn đồng thời tối ưu hay các kiểm tra encoding đầy đủ.
- Chỉ phục vụ localhost; response thư viện có thể tự thêm `Date` hoặc điều chỉnh một số fields.
- Trạng thái trong RAM **mất khi restart**. Các ví dụ dùng id=1 giả định server vừa khởi động mới và chưa nhận request tạo nào khác.

Đừng dùng kết quả của mô hình đơn giản này để kết luận rằng mọi API phải dùng đúng path, media type hoặc status như vậy.

### 5.2. Biên dịch và chạy

Trong thư mục chứa file `HttpMethodsLab.java`:

```bash
javac --add-modules jdk.httpserver HttpMethodsLab.java
java --add-modules jdk.httpserver HttpMethodsLab
```

Giữ server chạy trong terminal thứ nhất. Mở terminal thứ hai để gửi request. Nếu port `8094` đang bị chiếm, đổi port đồng nhất trong server, Java client và các URL của lệnh curl. Dừng server bằng thao tác ngắt tiến trình terminal, sau đó chạy lại để **reset trạng thái**.

## 6. Thử OPTIONS trước: xem endpoint công bố hỗ trợ gì

Đối với collection:

```bash
curl --http1.1 -i -X OPTIONS \
  'http://127.0.0.1:8094/notes'
```

Response điển hình:

```http
HTTP/1.1 204 No Content
Allow: POST, OPTIONS
Cache-Control: no-store

```

Đối với item route:

```bash
curl --http1.1 -i -X OPTIONS \
  'http://127.0.0.1:8094/notes/1'
```

Response điển hình:

```http
HTTP/1.1 204 No Content
Allow: GET, HEAD, PUT, PATCH, DELETE, OPTIONS
Accept-Patch: application/vnd.example.append-text
Cache-Control: no-store

```

**Đọc kết quả:**

- `OPTIONS` là method **safe và idempotent** theo semantics.
- `Allow` liệt kê các phương thức tài nguyên cho biết hỗ trợ; trong lab, nó phản ánh **route pattern**, ngay cả khi item id=1 chưa được tạo.
- `Accept-Patch` theo RFC 5789 công bố loại patch document được hỗ trợ; nó **không** có nghĩa PATCH luôn chấp nhận mọi JSON.
- `204 No Content` **không có response content**, vì vậy không tìm body dưới status ấy.

**Không nhầm OPTIONS thông thường với CORS preflight.** Một trình duyệt có thể gửi preflight `OPTIONS` kèm `Origin` và `Access-Control-Request-Method` để xin quyền CORS. Response preflight còn cần các field như `Access-Control-Allow-Origin` và `Access-Control-Allow-Methods` phù hợp. Lab này **không cấp quyền CORS**, nên `OPTIONS 204 + Allow` tự nó **không làm một cross-origin fetch trong browser thành công**.

## 7. Thử POST: tạo một tài nguyên từ collection

**Bắt đầu từ server vừa restart**, collection `/notes` chưa có ghi chú nào. Gửi:

```bash
curl --http1.1 -i -X POST \
  -H 'Content-Type: text/plain; charset=utf-8' \
  --data-binary 'Alpha' \
  'http://127.0.0.1:8094/notes'
```

Request HTTP/1.1 theo ngữ nghĩa:

```http
POST /notes HTTP/1.1
Host: 127.0.0.1:8094
Content-Type: text/plain; charset=utf-8
Content-Length: 5

Alpha
```

Response minh họa:

```http
HTTP/1.1 201 Created
Location: /notes/1
Content-Type: text/plain; charset=utf-8
Content-Length: 5

Alpha
```

Đây là **một request** đến collection. Origin tự tạo id=1, lưu text `Alpha` và trả `Location` chỉ tài nguyên mới. `Location` **không phải lệnh chuyển hướng tự động** chỉ vì có URI; `201` khác `302`.

### 7.1. Vì sao POST thường không idempotent?

Nếu gửi **lại đúng request POST** khi server còn chạy:

```bash
curl --http1.1 -i -X POST \
  -H 'Content-Type: text/plain' \
  --data-binary 'Alpha' \
  'http://127.0.0.1:8094/notes'
```

Server có thể tạo **`/notes/2`**: có **hai ghi chú** dù client đã gửi cùng body. Đó là minh họa POST **không idempotent theo định nghĩa mặc định**. Một API thực tế có thể cung cấp cơ chế idempotency key để xử lý retry, nhưng đây là **hợp đồng ứng dụng bổ sung**, không được HTTP POST tự bảo đảm.

Để các bước sau giữ id=1, không thực hiện POST lần hai (hoặc nhớ id được trả trong response). Nếu thực hành lại từ đầu, **restart server** cho trạng thái xác định.

## 8. Thử GET: đọc representation và ETag của note

```bash
curl --http1.1 -i \
  -H 'Accept: text/plain' \
  'http://127.0.0.1:8094/notes/1'
```

Response thường thấy sau POST đầu:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Content-Length: 5
ETag: "note-1-v1"
Cache-Control: private, no-cache

Alpha
```

**Đối chiếu từng phần:**

| Thành phần | Trong GET | Trong response |
| --- | --- | --- |
| Method | `GET` | `200 OK` nếu có tài nguyên |
| Request target | `/notes/1` | Server dùng URI để tìm note |
| `Accept` | `text/plain` | Client muốn representation kiểu text |
| `Content-Type` | Không có request content | `text/plain; charset=utf-8` |
| Body | **Không có** trong GET này | `Alpha`, **5 byte** |
| Validator | Chưa gửi `If-*` | Server cấp `ETag: "note-1-v1"` |
| Cache | Có thể gửi request fields liên quan | `private, no-cache` cho phép lưu ở private cache nhưng cần revalidate trước tái sử dụng |

`GET` là **safe và idempotent**. Nếu sau hai lần GET bạn thấy tài nguyên khác đi, hãy kiểm tra có request ghi xen vào, server/state đổi, cache hay content negotiation; không tự kết luận GET có nhiệm vụ sửa dữ liệu.

### 8.1. Có ETag, có thể thử conditional GET

```bash
curl --http1.1 -i \
  -H 'If-None-Match: "note-1-v1"' \
  'http://127.0.0.1:8094/notes/1'
```

Server lab hỗ trợ **một tag**, nên khi tag khớp nó trả:

```http
HTTP/1.1 304 Not Modified
ETag: "note-1-v1"
Cache-Control: private, no-cache

```

**`304` không có response content**. Nếu client có một representation `Alpha` đã lưu đúng quy tắc, nó có thể dùng lại và cập nhật metadata tương ứng. Đừng parse body của `304` thành một JSON/text mới. Nếu bạn gửi một ETag khác, server trả GET thông thường, thường `200`.

## 9. Thử HEAD: lấy metadata mà không nhận content

```bash
curl --http1.1 --head \
  'http://127.0.0.1:8094/notes/1'
```

Vì `--head` thực hiện method `HEAD`, nó chỉ hiển thị response headers. Ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
ETag: "note-1-v1"
Cache-Control: private, no-cache

```

`HEAD` có **cùng ngữ nghĩa lấy metadata như GET**, nhưng response **không có content**. Server **có thể** gửi `Content-Length` để thông báo độ dài content sẽ có nếu GET tương ứng; song lab cố ý **không** tự đặt `Content-Length` trong response HEAD.

| Câu hỏi | GET | HEAD |
| --- | --- | --- |
| Safe? | Có | Có |
| Idempotent? | Có | Có |
| Trả metadata như ETag? | Có thể | Có thể |
| Trả representation body? | Có, nếu response chứa content | **Không** |
| Có thể dùng conditional validator? | Có | Có |

**Không dùng `curl -X HEAD` thay cho `curl --head` một cách tùy tiện**: việc ép method bằng `-X` không luôn điều chỉnh hành vi xử lý body của curl như chế độ HEAD đúng chuẩn. Dùng `--head`/`-I` khi muốn thử HEAD.

## 10. Thử PUT: thay toàn bộ representation của tài nguyên

Đảm bảo note 1 vẫn có text `Alpha` và ETag `"note-1-v1"` từ GET trước đó. Sau đó gửi:

```bash
curl --http1.1 -i -X PUT \
  -H 'Content-Type: text/plain; charset=utf-8' \
  -H 'If-Match: "note-1-v1"' \
  --data-binary 'Beta' \
  'http://127.0.0.1:8094/notes/1'
```

Request minh họa:

```http
PUT /notes/1 HTTP/1.1
Host: 127.0.0.1:8094
If-Match: "note-1-v1"
Content-Type: text/plain; charset=utf-8
Content-Length: 4

Beta
```

Response thường gặp:

```http
HTTP/1.1 204 No Content
Cache-Control: no-store

```

Trong lab, server kiểm tra current strong ETag, sau đó **thay toàn bộ** text `Alpha` bằng `Beta` trong cùng vùng đồng bộ. Response `204` **không có body** và **không được gửi `Content-Length` theo quy tắc HTTP**.

Gửi GET lại:

```bash
curl --http1.1 -i \
  'http://127.0.0.1:8094/notes/1'
```

Kỳ vọng:

```http
HTTP/1.1 200 OK
ETag: "note-1-v2"
Content-Type: text/plain; charset=utf-8
Content-Length: 4

Beta
```

**ETag `"note-1-v2"` là giá trị server tạo**, không phải client được quyền tự tăng từ v1. Nếu response `PUT` có validator, origin còn phải tuân thủ các điều kiện về lưu representation data và validator ở RFC 9110; vì vậy lab **không tự gửi ETag trong response PUT `204`**, mà hướng người học GET lại.

### 10.1. PUT có thể tạo tài nguyên không?

Theo HTTP semantics, **có**. Nếu origin cho phép client đặt representation ở một URI chưa có, thành công tạo mới bằng PUT phải được báo **`201 Created`**. Nếu thay thế representation hiện có, thành công thường là **`200` hoặc `204`**.

**Hợp đồng riêng của lab:** `PUT /notes/999` khi item 999 không tồn tại trả **`404`**, vì endpoint này quy định tạo item bằng `POST /notes`. Không lấy `404` ở lab làm quy tắc cho mọi HTTP PUT.

### 10.2. PUT idempotent không có nghĩa response y hệt

Hai lần `PUT` cùng body `Beta`, khi không có thay đổi cạnh tranh, có thể có cùng **trạng thái cuối**. Tuy nhiên response lần sau có thể khác (ví dụ do `If-Match` cũ nay không khớp). Idempotency xét **hiệu ứng dự định**, không yêu cầu byte response hay ETag giống nhau ở mọi lần.

## 11. Thử PATCH: thay đổi một phần theo định dạng patch document

Ta đã có `Beta`, ETag hiện tại `"note-1-v2"`. Trong lab, `PATCH` với media type tùy chỉnh `application/vnd.example.append-text` nghĩa là **nối nội dung request body vào cuối note hiện tại**.

```bash
curl --http1.1 -i -X PATCH \
  -H 'Content-Type: application/vnd.example.append-text' \
  -H 'If-Match: "note-1-v2"' \
  --data-binary '!' \
  'http://127.0.0.1:8094/notes/1'
```

Request:

```http
PATCH /notes/1 HTTP/1.1
Host: 127.0.0.1:8094
Content-Type: application/vnd.example.append-text
If-Match: "note-1-v2"
Content-Length: 1

!
```

Server trả `204 No Content` nếu chấp nhận, không có body. Gửi GET lại:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Content-Length: 5
ETag: "note-1-v3"

Beta!
```

**Vì sao PATCH khác PUT trong lab?** Nếu bạn `PUT` với body `!`, text cuối sẽ là **chỉ `!`**; còn `PATCH` với body `!` thay **một phần** trạng thái bằng cách nối thêm, giữ `Beta`. Đây là **hợp đồng patch document riêng**, không phải mọi PATCH đều có nghĩa “append”.

### 11.1. PATCH không mặc định idempotent

Gửi hai lần PATCH append `!` **không có điều kiện** có thể biến `Beta` → `Beta!` → `Beta!!`. Hai lần không có cùng hiệu ứng với một lần. Nếu có `If-Match: "note-1-v2"`, lần đầu có thể thành công, lần lặp với validator cũ thường bị **`412`**; điều đó hỗ trợ chống ghi dựa trên phiên bản cũ nhưng **không thay thế mọi cơ chế retry/đối soát**.

### 11.2. JSON Patch và JSON Merge Patch khác nhau

Không lấy ví dụ append text này để tự tạo:

```http
Content-Type: application/json-patch+json
```

rồi gửi body `!`. JSON Patch (RFC 6902) cần một **mảng các thao tác JSON Patch**, ví dụ một phép replace path trên một JSON document; JSON Merge Patch (RFC 7396) có quy tắc merge khác. Server phải hỗ trợ media type và định dạng được chọn. Lab của bài **không** triển khai hai loại patch JSON ấy.

## 12. Thử If-Match cũ: nhận 412 thay vì âm thầm ghi đè

Sau PATCH, current ETag của note 1 là `"note-1-v3"`. Cố gửi PUT dựa trên bản cũ v1:

```bash
curl --http1.1 -i -X PUT \
  -H 'Content-Type: text/plain' \
  -H 'If-Match: "note-1-v1"' \
  --data-binary 'Gamma' \
  'http://127.0.0.1:8094/notes/1'
```

Server thấy strong ETag hiện tại `"note-1-v3"`, không khớp `"note-1-v1"`, nên trả **`412 Precondition Failed`**. GET lại phải cho thấy nội dung vẫn là **`Beta!`**.

```mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant S as Origin lab
    A->>S: GET /notes/1
    S-->>A: 200 + ETag "note-1-v2"
    B->>S: GET /notes/1
    S-->>B: 200 + ETag "note-1-v2"
    A->>S: PATCH + If-Match v2 + !
    S-->>A: 204, phiên bản thành v3
    B->>S: PUT + If-Match v2 + New text
    S-->>B: 412 Precondition Failed
    Note over B: Phải đọc lại và giải quyết xung đột
```

**Phân biệt:** `412` là precondition không thỏa; `428 Precondition Required` là khi **chính sách origin yêu cầu một conditional request** mà client chưa đáp ứng. Lab hiện **không bắt buộc `If-Match` trên mọi request ghi**, vì vậy thiếu header này **không mặc nhiên nhận `428`**. Một API production muốn chống lost update có thể yêu cầu strong `If-Match` và dùng `428` khi thiếu.

**Không tự bỏ `If-Match` rồi retry PUT cũ**: làm vậy có thể gây mất cập nhật. Sau `412`, đọc trạng thái hiện tại và quyết định merge/ghi đè theo nghiệp vụ.

## 13. Thử DELETE: xóa tài nguyên, quan sát lần gọi thứ hai

Khi note 1 đang ở v3, gửi:

```bash
curl --http1.1 -i -X DELETE \
  -H 'If-Match: "note-1-v3"' \
  'http://127.0.0.1:8094/notes/1'
```

Response điển hình:

```http
HTTP/1.1 204 No Content
Cache-Control: no-store

```

Kiểm tra bằng GET:

```bash
curl --http1.1 -i \
  'http://127.0.0.1:8094/notes/1'
```

Lúc này lab trả **`404 Not Found`** vì item đã bị xóa khỏi RAM.

Nếu gửi lại **DELETE cùng URI**:

```bash
curl --http1.1 -i -X DELETE \
  'http://127.0.0.1:8094/notes/1'
```

lần sau lab cũng trả **`404`**. Điều đó **không làm DELETE trở thành non-idempotent**: sau lần đầu, tài nguyên đã không tồn tại và không có thao tác xóa thêm cần thực hiện. HTTP không yêu cầu status của các lần DELETE lặp phải giống nhau.

**HTTP DELETE không bảo đảm hủy dữ liệu vật lý trong mọi hệ thống.** Origin có thể xóa liên kết đến resource, đánh dấu xóa, xử lý bất đồng bộ hoặc có cơ chế lưu trữ riêng. Đừng nhầm semantics của request với cam kết xóa bản sao lưu/ổ đĩa.

## 14. Thử method không được cho phép: 405 và Allow

Collection `/notes` trong lab chỉ chấp nhận `POST` và `OPTIONS`. Thử:

```bash
curl --http1.1 -i \
  'http://127.0.0.1:8094/notes'
```

Response có thể là:

```http
HTTP/1.1 405 Method Not Allowed
Allow: POST, OPTIONS
Content-Type: text/plain; charset=utf-8

Method Not Allowed
```

**`405` khác `404`**:

- **`405 Method Not Allowed`:** Server nhận biết target nhưng method đó **không được hỗ trợ** tại resource theo quy tắc liên quan; response `405` **phải mang `Allow`** liệt kê các methods hiện được hỗ trợ.
- **`404 Not Found`:** Tài nguyên đích không tìm thấy hoặc không muốn tiết lộ; trong lab sau DELETE, GET item 1 trả `404`.
- **`501 Not Implemented`:** Server không nhận biết hoặc không hỗ trợ chức năng của method ở mức server, khác với một method đã được biết nhưng không được phép với target.

Không kết luận `405` chứng minh request body sai. Nếu body/media type sai trên một method được chấp nhận, API có thể trả `400`, `413`, `415` hoặc status phù hợp.

## 15. Thử sai Content-Type: nhận 415 thay vì nhầm PUT/PATCH

Nếu server vừa restart và đã tạo note, bạn có thể thử PATCH nhưng gửi `text/plain`, trái với hợp đồng:

```bash
curl --http1.1 -i -X PATCH \
  -H 'Content-Type: text/plain' \
  --data-binary '!' \
  'http://127.0.0.1:8094/notes/1'
```

Lab trả **`415 Unsupported Media Type`**. Sửa bằng cách dùng:

```http
Content-Type: application/vnd.example.append-text
```

với patch document hợp lệ theo **hợp đồng nối thêm**.

**Không nhầm:**

- `Content-Type` trong **request** mô tả **request content**.
- `Accept` trong request cho biết **response media types client ưu tiên**.
- `Content-Type` trong **response** mô tả response content thực tế.
- `Accept-Patch` trong response thông báo **patch document media types** tài nguyên hỗ trợ.

Đặt `Accept: application/vnd.example.append-text` **không thay thế** `Content-Type` của PATCH: bạn cần khai báo đúng media type của **body gửi lên**.

## 16. Bảng trạng thái dự kiến sau một chuỗi chạy tuần tự

Giả sử restart server và chỉ thực hiện các request theo thứ tự bảng, không có client khác gửi cập nhật:

| Bước | Request | Response chủ đạo | Nội dung note 1 sau bước | ETag hiện tại |
| --- | --- | --- | --- | --- |
| 1 | `OPTIONS /notes/1` | `204` + `Allow` | Chưa có | Chưa có |
| 2 | `POST /notes` body `Alpha` | **`201`**, `Location: /notes/1` | `Alpha` | `"note-1-v1"` |
| 3 | `GET /notes/1` | **`200`**, body `Alpha` | `Alpha` | `"note-1-v1"` |
| 4 | `HEAD /notes/1` | **`200`**, không body | `Alpha` | `"note-1-v1"` |
| 5 | `PUT /notes/1`, If-Match v1, body `Beta` | **`204`** | `Beta` | `"note-1-v2"` |
| 6 | `GET /notes/1` | **`200`**, body `Beta` | `Beta` | `"note-1-v2"` |
| 7 | `PATCH /notes/1`, If-Match v2, body `!` | **`204`** | `Beta!` | `"note-1-v3"` |
| 8 | `GET /notes/1` | **`200`**, body `Beta!` | `Beta!` | `"note-1-v3"` |
| 9 | `PUT /notes/1`, If-Match v1, body `Gamma` | **`412`** | Vẫn `Beta!` | Vẫn `"note-1-v3"` |
| 10 | `DELETE /notes/1`, If-Match v3 | **`204`** | Không tồn tại | Không tồn tại |
| 11 | `GET /notes/1` | **`404`** | Không tồn tại | Không tồn tại |
| 12 | `DELETE /notes/1` lần nữa | **`404`** | Không tồn tại | Không tồn tại |

**Không đánh đồng trạng thái tài nguyên với status code.** Sau `PUT`/`PATCH` thành công, server trả `204` **không có body**, nhưng trạng thái tài nguyên **đã thay đổi**. Ngược lại, GET trả `200` cùng representation mà bản thân method không yêu cầu thay đổi note.

## 17. Đọc bytes và framing trong HTTP/1.1

Mỗi request/response HTTP/1.1 ở trên đều có **start-line, headers, một dòng trống và body (nếu có)**.

Đây là một request PUT biểu diễn dấu kết thúc dòng bằng ký hiệu:

```text
PUT /notes/1 HTTP/1.1\r\n
Host: 127.0.0.1:8094\r\n
If-Match: "note-1-v1"\r\n
Content-Type: text/plain; charset=utf-8\r\n
Content-Length: 4\r\n
\r\n
Beta
```

Mỗi `\r\n` trong dòng ký hiệu là **hai byte CR và LF (0D 0A)** trên wire; dòng trống kết thúc headers. `Content-Length: 4` đếm **4 byte `Beta`**, không tính request-line, header bytes hoặc CRLFCRLF.

| Body ví dụ | Số ký tự ASCII | Byte UTF-8 | Content-Length đúng |
| --- | ---: | ---: | --- |
| `Alpha` | 5 | 5 | 5 |
| `Beta` | 4 | 4 | 4 |
| `!` | 1 | 1 | 1 |
| `Beta!` | 5 | 5 | 5 |
| `Cà phê` | Không hoàn toàn ASCII | **8** | 8 |

**Cẩn thận với Unicode:** `Cà phê` có 6 ký tự hiển thị (gồm khoảng trắng), nhưng `à` và `ê` dùng nhiều byte trong UTF-8, nên toàn chuỗi là **8 byte**. Trong Java, dùng `str.getBytes(StandardCharsets.UTF_8).length` để đếm, không lấy `String.length()` làm Content-Length.

Java `HttpClient` và `curl` tự xử lý framing khi gửi body theo cách thông thường. Khi phân tích trace, vẫn phải phân biệt bytes content với **`Transfer-Encoding: chunked`** của HTTP/1.1. HTTP/2 và HTTP/3 **không** dùng chunked để đóng khung DATA frames.

### 17.1. HEAD và 204 không có response content

`HEAD` và response `204` **không có response body**; không được parse một JSON/text rỗng như thể đó là representation mới. Trong HTTP/1.1, server **không được gửi `Content-Length` ở response `204`**. Với HEAD, `Content-Length` nếu xuất hiện có thể mô tả độ dài content của response `GET` tương ứng; nó không báo có body đi kèm HEAD.

## 18. Thực hành Java HttpClient tự động thử đủ bảy method

Ngoài `curl`, có thể viết một chương trình Java 11+ để thực hiện tuần tự cùng kịch bản. Tạo `HttpMethodsClient.java` trong thư mục học tập; server phần 5 phải đang chạy và **chưa có note** nếu muốn id=1.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

public class HttpMethodsClient {
    static HttpRequest request(String method, URI uri,
            String contentType, String content, String ifMatch) {
        HttpRequest.Builder b = HttpRequest.newBuilder(uri);
        if (contentType != null) b.header("Content-Type", contentType);
        if (ifMatch != null) b.header("If-Match", ifMatch);
        HttpRequest.BodyPublisher body = content == null
                ? HttpRequest.BodyPublishers.noBody()
                : HttpRequest.BodyPublishers.ofString(
                        content, StandardCharsets.UTF_8);
        return b.method(method, body).build();
    }

    static HttpResponse<String> send(HttpClient client, HttpRequest req)
            throws Exception {
        HttpResponse<String> r = client.send(
                req, HttpResponse.BodyHandlers.ofString(
                        StandardCharsets.UTF_8));
        System.out.printf("%s %s -> %d%n",
                req.method(), req.uri(), r.statusCode());
        System.out.println("  ETag: " +
                r.headers().firstValue("ETag").orElse("(none)"));
        System.out.println("  Location: " +
                r.headers().firstValue("Location").orElse("(none)"));
        System.out.println("  Allow: " +
                r.headers().firstValue("Allow").orElse("(none)"));
        System.out.println("  Body: [" + r.body() + "]");
        return r;
    }

    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();
        URI collection = URI.create("http://127.0.0.1:8094/notes");
        URI optionsItem = URI.create("http://127.0.0.1:8094/notes/1");

        // OPTIONS item route không tạo note.
        send(client, request("OPTIONS", optionsItem,
                null, null, null));

        HttpResponse<String> created = send(client,
                request("POST", collection, "text/plain", "Alpha", null));
        if (created.statusCode() != 201) {
            throw new IllegalStateException("POST did not create note");
        }
        String location = created.headers().firstValue("Location")
                .orElseThrow();
        URI item = collection.resolve(location);

        HttpResponse<String> first = send(client,
                request("GET", item, null, null, null));
        String v1 = first.headers().firstValue("ETag").orElseThrow();

        send(client, request("HEAD", item, null, null, null));
        send(client, request("PUT", item, "text/plain", "Beta", v1));

        HttpResponse<String> afterPut = send(client,
                request("GET", item, null, null, null));
        String v2 = afterPut.headers().firstValue("ETag")
                .orElseThrow();

        send(client, request("PATCH", item,
                "application/vnd.example.append-text", "!", v2));

        HttpResponse<String> afterPatch = send(client,
                request("GET", item, null, null, null));
        String v3 = afterPatch.headers().firstValue("ETag")
                .orElseThrow();

        // Cố tình dùng validator cũ để quan sát 412.
        send(client, request("PUT", item, "text/plain", "Gamma", v1));
        send(client, request("DELETE", item, null, null, v3));
        send(client, request("GET", item, null, null, null));  // 404
    }
}
```

Biên dịch và chạy khi server còn hoạt động:

```bash
javac HttpMethodsClient.java
java HttpMethodsClient
```

**Đọc kết quả:** Chương trình dùng `HttpRequest.Builder.method(...)` để chọn method và BodyPublisher phù hợp. Với `HEAD`/`OPTIONS`/`GET`/`DELETE` ở đây, body publisher là `noBody()`. Với `POST`/`PUT`/`PATCH`, body được mã hóa UTF-8. Sau mỗi lần ghi, nó **GET lại ETag thật** thay vì tự sinh phiên bản. Kết quả `204`/`304` không có response content.

**Giới hạn:** Đây là demo client, không phải HTTP cache hay công cụ điều phối transaction. Nếu chạy lại mà **không restart server**, `POST` có thể tạo id mới; vì client đọc `Location` thực tế, các bước sau vẫn dùng đúng URI được trả. Máy chủ lab chỉ kiểm soát phiên bản trong phạm vi lock in-memory.

## 19. OPTIONS không giống CORS preflight trong trình duyệt

Trình duyệt có thể phát sinh request **CORS preflight** như:

```http
OPTIONS /notes/1 HTTP/1.1
Host: 127.0.0.1:8094
Origin: https://app.example.test
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: content-type, if-match

```

Response CORS hợp lệ cho phép cross-origin request tiếp theo phải đáp ứng **chính sách CORS** của browser, ví dụ các `Access-Control-Allow-*` phù hợp với origin/method/request headers. `Allow` hoặc `Accept-Patch` **không thay thế** các CORS response fields ấy.

| Field | Ý nghĩa |
| --- | --- |
| `Allow` | Methods được hỗ trợ cho target theo HTTP semantics |
| `Accept-Patch` | Media types patch document được origin công bố |
| `Origin` | Origin tạo request trong ngữ cảnh CORS |
| `Access-Control-Request-Method` | Method mà script muốn dùng sau preflight |
| `Access-Control-Allow-Origin` | Origin được cho phép theo CORS policy |
| `Access-Control-Allow-Methods` | Methods được policy cho phép trong ngữ cảnh CORS |
| `Access-Control-Allow-Headers` | Các request headers được policy cho phép |

**Lab không cấu hình CORS.** Vì vậy, một browser page chạy ở origin khác có thể thấy preflight `OPTIONS 204` nhưng **vẫn bị trình duyệt chặn** khi không có CORS fields cần thiết. `curl` và Java HttpClient **không tự thực thi chính sách CORS của browser**, nên có thể gửi cùng PATCH thành công.

## 20. Cache, redirect và content negotiation trong bảy method

### 20.1. GET/HEAD và cache

`GET` và `HEAD` thường liên quan caching. Response GET có `Cache-Control: private, no-cache` trong lab cho phép private cache lưu khi phù hợp nhưng phải **revalidate trước khi tái sử dụng**. Client có thể gửi `If-None-Match` và nhận `304` nếu ETag vẫn khớp.

`HEAD` có thể cung cấp metadata để cập nhật hoặc xác thực thông tin về stored response theo quy tắc caching. Không tự tin rằng body từ một response HEAD đã được truyền vì nhìn thấy ETag/Content-Type.

### 20.2. POST/PUT/PATCH/DELETE và invalidation

Các method **không safe** có thể thay đổi trạng thái tài nguyên. Một shared cache phải tuân thủ quy tắc **cache invalidation sau response thành công của unsafe method** theo RFC 9111. Một `204` thành công ở origin **không đồng nghĩa** mọi cache đã tức khắc có body mới mà không cần invalidation/revalidation.

Trong lab, các response của unsafe methods dùng `Cache-Control: no-store`. Điều này **khác** `private, no-cache` của GET.

### 20.3. Redirect giữ hoặc đổi method?

Nếu một request nhận response redirect như `301`, `302`, `303`, `307` hoặc `308`, hành vi của client phụ thuộc **status cụ thể, method và policy**. Ví dụ, `307 Temporary Redirect` và `308 Permanent Redirect` yêu cầu khi tự động theo thì **không được đổi method**; `303 See Other` thường dẫn client đến GET/HEAD cho tài nguyên khác.

**Máy chủ lab không triển khai redirect.** Đừng tự suy một `201 Location` sau POST là `302`; `Location` trong `201` mô tả tài nguyên được tạo, khác với redirect status.

### 20.4. Accept không giống Content-Type

Một request có thể gửi:

```http
POST /notes HTTP/1.1
Host: 127.0.0.1:8094
Content-Type: text/plain
Accept: text/plain
Content-Length: 5

Alpha
```

`Content-Type` mô tả **request content**; `Accept` nói client ưu tiên **response representation**. Server lab cố định phản hồi text/plain, không triển khai một hệ thống content negotiation hoàn chỉnh. Với server thực tế có nhiều biểu diễn (JSON, HTML, ngôn ngữ hoặc gzip), `Accept`/`Accept-Language`/`Accept-Encoding` và `Vary` có thể ảnh hưởng selected representation và caching.

## 21. HTTP/1.1, HTTP/2 và HTTP/3: method giữ nghĩa

| Thành phần | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| Method | Request-line, ví dụ `PATCH /notes/1 HTTP/1.1` | Pseudo-header `:method: PATCH` | Pseudo-header `:method: PATCH` |
| Authority | `Host` | `:authority` | `:authority` |
| Path/query | Request-target ở origin-form | `:path` | `:path` |
| Headers | Văn bản kết thúc CRLF | HEADERS + HPACK | HEADERS + QPACK |
| Request/response content | Body theo framing HTTP/1.1 | DATA frames trên streams | DATA frames trên QUIC streams |
| Transport | TCP | TCP | QUIC |
| Ý nghĩa safe/idempotent của method | RFC 9110/5789 | **Không đổi** | **Không đổi** |

Nếu thấy DevTools báo `h2` hoặc `h3`, đừng hiểu các header lines mà UI hiển thị là **byte HTTP/1.1 request-line**. HTTP/2/HTTP/3 dùng framing khác nhưng **GET vẫn là GET, PUT vẫn là PUT**, và status 201/204/412 giữ ngữ nghĩa HTTP.

Không phải mỗi request HTTP/1.1 đều mở TCP connection mới; kết nối có thể được tái sử dụng. Với HTTP/2/3, nhiều streams có thể dùng chung một connection. HTTP/3 **không dùng TCP handshake**, vì chạy trên QUIC.

## 22. Checklist chẩn đoán khi thử method không như kỳ vọng

| Hiện tượng | Nguyên nhân có thể | Cách xác minh |
| --- | --- | --- |
| `POST` không trả `201` | Sai URI, media type, body hoặc policy | Xem request line, `Location` và response |
| `POST` lặp tạo hai note | POST không mặc định idempotent | Đối chiếu Location của từng lần |
| `GET` trả `404` | Item chưa tạo hoặc đã DELETE | Kiểm tra id từ Location và thứ tự thao tác |
| `HEAD` trả `200` nhưng body rỗng | **Đúng semantics của HEAD** | Xem response headers, không parse body |
| `PUT` body `!` làm mất `Beta` | PUT thay toàn bộ representation | Dùng PATCH đúng format nếu muốn thay một phần |
| `PATCH` trả `415` | Media type không đúng hợp đồng | Xem `Accept-Patch` và `Content-Type` |
| `PATCH` lặp tạo `!!` | Patch append không idempotent | Dùng precondition hoặc cơ chế đối soát |
| `PUT`/`PATCH` có If-Match cũ trả `412` | Strong ETag đã khác | GET lại, giải quyết xung đột |
| `DELETE` lần hai trả `404` | Đã xóa ở lần đầu | Idempotent không đồng nghĩa cùng status |
| `OPTIONS` trả `204` nhưng browser vẫn báo CORS | Thiếu CORS response fields | Xem `Access-Control-Allow-*` |
| `GET /notes` trả `405` | Route collection chỉ hỗ trợ POST/OPTIONS | Đọc `Allow` |
| `PUT /notes/999` trả `404` | Lab không hỗ trợ PUT-create | Đọc API contract, không suy PUT luôn 404 |
| Body ký tự Việt bị sai độ dài | Đếm ký tự thay byte UTF-8 | Đếm `getBytes(UTF_8).length` |
| Mất response sau timeout | Có thể server đã ghi thành công | Đọc lại trạng thái trước khi retry |
| Connection refused trên localhost | Server chưa chạy/sai port | Kiểm tra tiến trình và URL |
| HTTP/2 stream reset | Lỗi truyền tải, không phải status 412 | Kiểm tra có response `:status` thực sự không |

**Lưu ý về an toàn:** Không dùng `GET` để xóa dữ liệu. Method safe có thể bị browser, crawler, cache hay prefetch gọi tự động. Nếu endpoint gây thay đổi nghiệp vụ nguy hiểm khi GET, đó là một thiết kế cần sửa.

## 23. Bài tập theo tình huống

### Bài 1 — Safe và idempotent

Điền hai cột **safe** và **idempotent** cho bảy method; giải thích vì sao một DELETE trả 204 rồi 404 vẫn có thể idempotent.

### Bài 2 — POST hay PUT?

Bạn có một collection `/notes` và server chịu trách nhiệm chọn id. Method nào phù hợp để tạo ghi chú mới? Nếu client đã biết URI đích và origin cho phép tạo bằng PUT thì status thành công khi tạo nên là gì?

### Bài 3 — HEAD với Content-Length

Một server trả `HEAD /notes/1` status 200, `Content-Length: 5` nhưng không gửi body. Có lỗi truyền tải không?

### Bài 4 — PUT và PATCH

Note hiện là `Beta`. So sánh trạng thái cuối nếu gửi `PUT` body `!` với `PATCH` append-text body `!` theo hợp đồng lab.

### Bài 5 — PATCH không idempotent

Nếu gửi hai request PATCH append-text giống hệt `!` mà không có precondition, nội dung ban đầu `Beta` sẽ thành gì? Vì sao?

### Bài 6 — CORS OPTIONS

Trình duyệt gửi preflight `OPTIONS` cho PATCH từ origin khác, nhận `204 + Allow` nhưng không có `Access-Control-Allow-Origin`. Browser có mặc nhiên cho phép request PATCH không?

### Bài 7 — 405 và 404

Giải thích ý nghĩa của `GET /notes` trả 405 và `GET /notes/1` trả 404 sau DELETE. Response nào phải có `Allow`?

### Bài 8 — If-Match stale

Client B có `"note-1-v2"` nhưng server đã PATCH lên `"note-1-v3"`. B gửi PUT với If-Match v2. Server nên làm gì?

### Bài 9 — Content-Length

Với body `Alpha` và body `Cà phê` (UTF-8 không có newline), `Content-Length` lần lượt là bao nhiêu?

### Bài 10 — 201 Location

Response `201 Created` có `Location: /notes/3`. Nó có nghĩa client đã tự động nhận một redirect sang `/notes/3` không?

### Bài 11 — Cập nhật lỗi định dạng

Server công bố `Accept-Patch: application/vnd.example.append-text`. Client gửi `PATCH` với `Content-Type: application/json-patch+json` nhưng body là `!`. Vấn đề nào có thể xảy ra?

### Bài 12 — Retry sau timeout

Client gửi POST tạo ghi chú, nhưng mất kết nối trước khi nhận status. Có nên gửi lại y hệt POST mà mặc định không tạo trùng?

### Bài 13 — Cache

Vì sao GET có `Cache-Control: private, no-cache` vẫn có thể có stored representation? Khi nào client nhận `304`?

### Bài 14 — OPTIONS và Accept-Patch

Hai response fields `Allow` và `Accept-Patch` trả lời những câu hỏi khác nhau thế nào?

### Bài 15 — Method trong HTTP/2

Một request có `:method: DELETE` và `:path: /notes/1`. Bạn có thể gọi đó là raw request-line HTTP/1.1 không? Ngữ nghĩa DELETE có thay đổi không?

### Bài 16 — Thiết kế API khác lab

Một API cho phép `PUT /notes/999` tạo mới và trả `201`. Nó có trái HTTP semantics vì lab trả 404 cho cùng kiểu URI không?

### Bài 17 — Trạng thái sau chuỗi thao tác

Với lab vừa restart: POST `Alpha`, PUT `Beta`, PATCH `!`, GET, DELETE, GET. Ghi status thường gặp và nội dung sau mỗi bước.

### Bài 18 — Thực hành mở rộng

Chạy server và tự thu ít nhất **bảy HTTP traces**, mỗi trace tương ứng một method. Lập bảng gồm method, URI, request content type, số byte body, response status, `Location`/`ETag`/`Allow` nếu có, và trạng thái note trước/sau. Đánh dấu các giá trị bạn **quan sát được** và những giá trị chỉ là kỳ vọng của lab.

## 24. Đáp án và giải thích

**Bài 1.** Safe: **GET, HEAD, OPTIONS**. Idempotent: **GET, HEAD, PUT, DELETE, OPTIONS**. POST/PATCH không mặc định idempotent. DELETE 204 rồi 404 vẫn idempotent vì trạng thái cuối sau lặp lại không thay đổi thêm.

**Bài 2.** Với collection để server chọn id, thường dùng **POST /notes**, thành công tạo mới thường **201 Created** + Location. Nếu origin cho phép PUT tạo tại URI đã biết, thành công tạo mới bằng PUT cũng báo **201 Created**.

**Bài 3.** **Không nhất thiết lỗi.** HEAD không có response content; `Content-Length` nếu có thể mô tả kích thước content của GET tương ứng.

**Bài 4.** `PUT` body `!` thay toàn bộ note thành **`!`**. `PATCH` append-text body `!` làm `Beta` thành **`Beta!`** trong hợp đồng lab.

**Bài 5.** `Beta!!`, vì mỗi PATCH nối thêm một dấu `!`. Đây là ví dụ PATCH **không idempotent** theo thiết kế cụ thể.

**Bài 6.** **Không.** `Allow` thông thường không thay thế `Access-Control-Allow-Origin` và các field preflight CORS cần thiết.

**Bài 7.** `405` nghĩa method không được phép trên target đã nhận diện; response **phải có `Allow`**. `404` sau DELETE nghĩa item không còn tồn tại theo lab.

**Bài 8.** Nếu server đánh giá `If-Match` bằng strong comparison và hiện tại là v3, request dựa trên v2 thường nhận **412 Precondition Failed**, không ghi. Client đọc lại và giải quyết xung đột.

**Bài 9.** `Alpha` là **5 byte**; `Cà phê` là **8 byte UTF-8**. Không thêm newline khi đếm.

**Bài 10.** **Không.** `201` xác nhận đã tạo và `Location` cho biết URI tài nguyên mới. Nó **khác** các status redirect thuộc nhóm 3xx.

**Bài 11.** Server lab không hỗ trợ JSON Patch nên **415 Unsupported Media Type** theo hợp đồng. Hơn nữa, `!` không phải một JSON Patch document hợp lệ.

**Bài 12.** **Không mặc định.** POST có thể đã tạo ghi chú trước khi response bị mất; retry có thể tạo thêm item. Cần đối soát hoặc cơ chế idempotency key phù hợp nếu API cung cấp.

**Bài 13.** `no-cache` cho phép lưu khi hợp lệ nhưng yêu cầu **revalidate trước khi tái sử dụng**. Conditional GET với ETag phù hợp có thể nhận **304 Not Modified** không có body và dùng stored representation thích hợp.

**Bài 14.** `Allow` trả lời “target hỗ trợ các **HTTP methods** nào?”. `Accept-Patch` trả lời “target chấp nhận **patch document media types** nào?”.

**Bài 15.** Không. HTTP/2 truyền method qua pseudo-header trong HEADERS frames, không có raw HTTP/1.1 request-line. **Ngữ nghĩa DELETE không thay đổi**.

**Bài 16.** **Không trái chuẩn.** HTTP PUT có thể tạo hoặc thay thế. API có quyền giới hạn những URI được phép tạo; lab chọn chỉ cập nhật item đã tồn tại.

**Bài 17.** POST → **201**, note `Alpha`; PUT → **204**, note `Beta`; PATCH → **204**, note `Beta!`; GET → **200**, body `Beta!`; DELETE → **204**, note không còn; GET → **404**. Giả định tất cả request hợp lệ, đúng media type và precondition khớp.

**Bài 18.** Câu trả lời tùy kết quả thực nghiệm. Cần có đủ bảy methods, đối chiếu request/response thực và các phép so sánh trạng thái. Nếu server trả một field tự động như `Date`, ghi đúng giá trị quan sát được, không sửa để khớp body minh họa.

## 25. Rubric tự chấm bài thực nghiệm (100 điểm)

| Tiêu chí | Điểm | Minh chứng |
| --- | ---: | --- |
| Thử đúng đủ 7 methods | 20 | Có trace GET, HEAD, POST, PUT, PATCH, DELETE, OPTIONS |
| Hiểu safe/idempotent | 15 | Bảng phân loại và giải thích POST/PATCH/DELETE |
| Đọc đúng request và response | 20 | URI, method, fields, status, body và Content-Length |
| Quản lý trạng thái tài nguyên | 15 | Chứng minh Alpha → Beta → Beta! → deleted |
| Điều kiện, media type và lỗi | 10 | If-Match/412, Accept-Patch/415, Allow/405 |
| Phân biệt OPTIONS/CORS, cache, redirect | 10 | Không suy 201 là redirect hoặc Allow là CORS |
| Báo cáo rõ và an toàn | 10 | Nguồn trace, giá trị thực, không lộ bí mật |
| **Tổng** | **100** | Không bắt buộc mọi runtime trả headers cùng thứ tự |

## 26. Checklist trước khi nộp

- [ ] Đã khởi động server lab trên loopback và ghi URL/port sử dụng.
- [ ] Đã thử ít nhất một request cho **mỗi method trong 7 methods**.
- [ ] Đã ghi method, request target, header, body, status và response fields.
- [ ] Đã phân biệt `GET` và `HEAD` khi không có response content ở HEAD.
- [ ] Đã tạo bằng `POST` và đọc `Location` của item mới.
- [ ] Đã thay **toàn bộ** representation bằng `PUT`.
- [ ] Đã thực hiện `PATCH` với **đúng media type do lab định nghĩa**.
- [ ] Đã xác minh strong ETag sau GET và gửi `If-Match` thích hợp khi ghi.
- [ ] Đã chủ động quan sát `412` khi validator cũ.
- [ ] Đã xóa bằng `DELETE` và giải thích vì sao DELETE vẫn idempotent dù nhận 404 lần sau.
- [ ] Đã đọc `Allow`/`Accept-Patch` của `OPTIONS`.
- [ ] Không nhầm `Allow` với `Access-Control-Allow-Methods` của CORS.
- [ ] Biết `405` khác `404`, `415` khác `412`.
- [ ] Đếm bytes UTF-8 đúng trong request content và không parse body của `204`/`304`.
- [ ] Không gửi dữ liệu production hoặc credentials thật trong các lệnh thực hành.
- [ ] Đã tự đối chiếu bài tập/đáp án và chấm rubric.

## Ghi nhớ

- **GET/HEAD/OPTIONS safe**; **GET/HEAD/PUT/DELETE/OPTIONS idempotent** theo HTTP semantics. POST/PATCH không mặc định idempotent.
- **POST** thường gửi dữ liệu cho collection để server tạo tài nguyên; **PUT** thay thế trạng thái target hoặc tạo nếu API cho phép; **PATCH** áp dụng patch document có định dạng cụ thể; **DELETE** yêu cầu xóa target.
- **GET trả representation**, còn **HEAD không có response content**. `204` và `304` cũng không có response content.
- **201 Created** có thể có `Location` của tài nguyên mới; nó **không phải redirect**.
- **OPTIONS** có thể công bố `Allow` và `Accept-Patch`; **CORS preflight** cần thêm các quy tắc/fields `Access-Control-Allow-*`.
- **405** là method không được hỗ trợ trên target và phải có `Allow`; **415** là media type request không được hỗ trợ; **412** là precondition được đánh giá nhưng không thỏa.
- **Idempotent không có nghĩa mọi lần trả cùng status hoặc cùng bytes.** DELETE 204 rồi 404 là ví dụ cụ thể.
- **Content-Type mô tả request/response content**, `Accept` đề xuất response type; `Content-Length` đếm **bytes**, không phải ký tự Unicode.
- HTTP/1.1, HTTP/2 và HTTP/3 **giữ ngữ nghĩa methods/status**, dù request-line/pseudo-headers, framing và TCP/QUIC khác nhau.
- Đọc **trace thực** và **trạng thái sau từng request** quan trọng hơn việc học thuộc một status cố định cho mọi API.

### Tài liệu chuẩn

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): §9 về methods, safe/idempotent, GET, HEAD, POST, PUT, DELETE, OPTIONS; status codes, conditional requests và validators.
- [RFC 5789 — PATCH Method for HTTP](https://www.rfc-editor.org/rfc/rfc5789): PATCH semantics, `Accept-Patch` và các considerations khi cập nhật một phần.
- [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902): `application/json-patch+json`, mảng các thao tác trên JSON document.
- [RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396): `application/merge-patch+json` và ngữ nghĩa merge patch.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): `428 Precondition Required` khi origin yêu cầu conditional requests.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): Cache-Control, revalidation, 304, invalidation sau unsafe methods.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request/status lines, Content-Length và message framing.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) và [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): pseudo-headers, frames và streams.
- [Java SE 11 — HttpServer](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): tạo server HTTP tối giản cho lab.
- [Java SE 11 — HttpClient](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html): xây request với method/body và đọc response status/fields.
