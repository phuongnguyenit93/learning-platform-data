# Thực nghiệm ETag, 304 và cập nhật có điều kiện bằng If-Match

Hai client cùng đọc tài nguyên lúc 10:00, cùng nhận nội dung `Alpha`. Client A sửa thành `Beta`; ngay sau đó client B gửi phiên bản cũ để sửa thành `Gamma`. Nếu server nhận mọi bản ghi một cách mù quáng, thay đổi của A bị **ghi đè mất** (*lost update*). Cùng lúc, nếu một client đã có nội dung `Alpha` và server chưa thay đổi nó, việc tải lại toàn bộ body qua mạng có thể **không cần thiết**.

HTTP cung cấp cơ chế **conditional requests** để giải quyết hai bài toán khác nhau:

- **Đọc có điều kiện:** Server phát `ETag` khi trả representation. Client có bản lưu gửi `If-None-Match` để kiểm tra lại; nếu representation vẫn khớp theo điều kiện, `GET` có thể nhận **`304 Not Modified`** **không có response content**, rồi dùng bản đã lưu.
- **Ghi có điều kiện:** Client đọc một **strong ETag**, sau đó gửi `If-Match` khi cập nhật bằng `PUT`, `PATCH` hoặc một unsafe method phù hợp. Nếu validator không còn khớp, origin thường trả **`412 Precondition Failed`**, giúp tránh ghi đè dựa trên phiên bản cũ.

Bài **Thực hành tổng hợp** này nằm trong học phần **HTTP request–response fundamentals**. Bạn sẽ tự chạy một **Java HTTP server trên loopback**, quan sát `GET 200 → GET 304 → PUT 204 → GET 200 → PUT 412` bằng `curl` và Java 11+ `HttpClient`, rồi lập bảng chứng minh dữ liệu nào thực sự được gửi qua HTTP.

> **Lưu ý:** `ETag` là **validator của selected representation**, không phải mật khẩu, số phiên bản chuẩn hóa hay bằng chứng nội dung được mã hóa. **`If-None-Match` và `If-Match` dùng hai quy tắc so sánh khác nhau**. Không dùng một weak ETag để bảo vệ cập nhật bằng `If-Match`.

## 1. Mục tiêu và sản phẩm cần nộp

Hoàn thành bài, bạn có thể:

1. Đọc `ETag`, `Cache-Control`, `Content-Type`, `Content-Length` trong một HTTP response và biết header nào liên quan đến **representation**, cache và framing.
2. Dùng `GET` để lấy **strong ETag**, gửi `If-None-Match` và giải thích khi nào server trả **200** hoặc **304**.
3. Phân biệt **weak comparison** trong `If-None-Match` với **strong comparison** trong `If-Match`.
4. Gửi `PUT` có `If-Match`, quan sát **204 No Content** khi cập nhật thành công và **412 Precondition Failed** khi bản cũ không còn đúng.
5. Hiểu ý nghĩa **428 Precondition Required** khi API bắt buộc client cung cấp điều kiện ghi; phân biệt nó với `412`.
6. Chứng minh với hai client A/B rằng kiểm tra ETag và cập nhật phải **nguyên tử hoặc được đồng bộ nhất quán** để ngăn lost update.
7. Phân tích retry sau timeout, cache revalidation, selected representation, content negotiation và sự khác nhau giữa HTTP/1.1, HTTP/2, HTTP/3.
8. Hoàn thành worksheet, sơ đồ tuần tự, bài tập/đáp án và rubric kiểm tra.

**Sản phẩm:** Bảng trace gồm ít nhất bảy requests, ghi method/target, request condition, response status, response ETag, số byte body và nội dung tài nguyên sau mỗi bước. Có ít nhất hai sơ đồ GET/304 và A/B PUT conflict; có kết luận vì sao không được ghi đè khi nhận `412`.

**Môi trường:** Java 11+, `curl`, một terminal để chạy server, terminal khác để gửi request. Không cần Spring, Gradle, database hoặc Internet. Chỉ dùng `http://127.0.0.1:8098` và nội dung giả `Alpha`/`Beta`/`Gamma`.

## 2. Bảng trạng thái HTTP cần ghi nhớ

| Status | Khi nào gặp trong bài | Có response body? | Client nên làm gì? |
| --- | --- | --- | --- |
| **200 OK** | GET tài nguyên và gửi representation đầy đủ | **Có** trong lab; `Alpha` hoặc `Beta` | Lưu representation cùng ETag phù hợp nếu có cơ chế cache |
| **304 Not Modified** | Conditional GET/HEAD với validator khớp theo điều kiện | **Không** | Dùng **stored representation phù hợp** nếu đã có; cập nhật metadata cache theo quy tắc |
| **204 No Content** | PUT có precondition hợp lệ đã cập nhật | **Không** | Không parse body; nếu muốn biết ETag mới thì GET lại |
| **412 Precondition Failed** | `If-Match` không khớp, hoặc điều kiện khác không thỏa | Có thể có body lỗi | **Không tự ghi đè**; GET lại và xử lý xung đột |
| **428 Precondition Required** | API yêu cầu điều kiện ghi nhưng request PUT thiếu `If-Match` | Có thể có body lỗi | Đọc tài nguyên trước, lấy validator rồi gửi request có điều kiện |
| **404 Not Found** | URI/tài nguyên không tồn tại trong API | Có thể có body lỗi | Xác minh URI, không bịa ETag cho tài nguyên vắng mặt |
| **400 Bad Request** | Request có vấn đề cú pháp hoặc thiếu thông tin cần thiết theo policy | Có thể có body lỗi | Sửa request, không đổi method tùy tiện |
| **413 Content Too Large** | Request body vượt giới hạn endpoint | Có thể có body lỗi | Thu nhỏ body theo hợp đồng |
| **415 Unsupported Media Type** | Request body có media type không được API chấp nhận | Có thể có body lỗi | Gửi `Content-Type` và body đúng loại |

**Điểm dễ nhầm:** `304` thuộc **nhóm 3xx** nhưng **không phải redirect điều hướng** kiểu `301`/`302`. Nó không hướng client đến Location mới; nó có nghĩa **không cần truyền lại representation hiện có** khi đủ điều kiện tái sử dụng.

## 3. Khái niệm cơ bản: selected representation và validator

Giả sử URI:

```text
http://127.0.0.1:8098/notes/1
```

chỉ có **một representation text UTF-8**. Lần GET ban đầu nhận:

```http
GET /notes/1 HTTP/1.1
Host: 127.0.0.1:8098
Accept: text/plain

```

Response:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Content-Length: 5
ETag: "note-1-v1"
Cache-Control: private, no-cache

Alpha
```

**Đọc từng trường:**

| Thành phần | Giá trị | Ý nghĩa |
| --- | --- | --- |
| Request method | `GET` | Lấy selected representation; là safe và idempotent |
| Request target | `/notes/1` | Path của tài nguyên |
| `Accept` | `text/plain` | Client muốn response kiểu text |
| Response status | `200` | GET thành công, server gửi body trong lab |
| `Content-Type` | `text/plain; charset=utf-8` | Representation data được diễn giải là text UTF-8 |
| `Content-Length` | `5` | Body `Alpha` dài **5 byte ASCII/UTF-8** |
| `ETag` | `"note-1-v1"` | **Strong validator** do origin cấp cho selected representation |
| `Cache-Control` | `private, no-cache` | Cho phép private cache lưu nếu phù hợp; **phải revalidate trước khi tái sử dụng** |

**Lưu ý:** Strong ETag không nhất thiết là hash hoặc mã hóa của `Alpha`. Server có thể tạo một **opaque value** dựa trên version, hash hoặc cách khác, miễn thỏa semantics strong validator. Client phải giữ nguyên giá trị và **không tự tạo** `"note-1-v2"` chỉ bằng cách tăng số.

### 3.1. ETag gắn với representation chứ không phải mọi hình thức phản hồi

Một URI có thể trả **JSON**, **HTML**, **text**, hoặc nội dung được **gzip** tùy negotiation. Các selected representations có bytes khác nhau và có thể cần validators khác nhau. Strong ETag phải phù hợp với phạm vi byte của selected representation; không được tùy tiện dùng cùng strong validator cho hai representation data khác nhau mà rồi áp dụng strong comparison.

Lab cố ý đơn giản: **chỉ có một selected representation `text/plain`, không gzip, không Vary**. Vì vậy trong lab, strong `"note-1-v1"` tương ứng chính xác trạng thái note hiện tại.

### 3.2. Weak và strong ETag

| Trên response | Loại validator | Có dùng được cho `If-Match` strong comparison? |
| --- | --- | --- |
| `ETag: "note-1-v1"` | **Strong** | **Có**, nếu khớp validator hiện tại |
| `ETag: W/"note-1-v1"` | **Weak** | **Không**; weak comparison không đủ cho If-Match |
| `ETag: "other"` | Strong nhưng giá trị khác | Không khớp ETag hiện tại trong ví dụ |

Một weak validator có thể phù hợp để kiểm tra **tương đương ngữ nghĩa cho cache revalidation** mà không yêu cầu hai representation giống nhau từng byte. Nhưng đối với **lost-update protection**, dùng strong ETag khi origin cung cấp.

## 4. Conditional GET: If-None-Match dẫn tới 304

Client đã có `Alpha` với `ETag: "note-1-v1"`. Khi muốn kiểm tra tài nguyên đã thay đổi chưa, nó gửi:

```http
GET /notes/1 HTTP/1.1
Host: 127.0.0.1:8098
If-None-Match: "note-1-v1"

```

Khi current selected representation có validator tương đương theo **weak comparison** của `If-None-Match`, server trả:

```http
HTTP/1.1 304 Not Modified
ETag: "note-1-v1"
Cache-Control: private, no-cache

```

**Không có body `Alpha` trong 304.** Client có **stored representation đúng variant** thì có thể dùng lại nội dung đã lưu theo quy tắc caching, đồng thời cập nhật metadata từ 304 theo RFC 9111. Nếu client **chưa có stored representation**, riêng response 304 **không đủ** để hiển thị nội dung — phải lấy representation đầy đủ bằng một request phù hợp.

### 4.1. Weak comparison của If-None-Match

Trong ví dụ này, response hiện có strong ETag `"note-1-v1"`:

| Request header | So sánh với current strong ETag | Conditional GET |
| --- | --- | --- |
| `If-None-Match: "note-1-v1"` | Match | **304** |
| `If-None-Match: W/"note-1-v1"` | **Match theo weak comparison** | **304** |
| `If-None-Match: "note-1-v0"` | Không match | **200** cùng body mới/hiện tại |
| `If-None-Match: *` | Có current representation | **304** với GET/HEAD trong ví dụ |

Với một unsafe method mà `If-None-Match` **khớp**, response thích hợp thường là **412** chứ không phải 304. Ý nghĩa là ngăn thực hiện phương thức ghi khi điều kiện không thỏa.

### 4.2. Cache-Control: no-cache không có nghĩa “không được lưu”

`Cache-Control: private, no-cache` có hai ý:

- **private:** Shared caches thông thường không được lưu response theo chỉ dẫn này; private cache của user agent có thể lưu khi hợp lệ.
- **no-cache:** Stored response không được dùng để đáp ứng request khác **mà chưa được revalidate thành công** với origin hoặc cơ chế hợp lệ.

Không nhầm với `Cache-Control: no-store`, chỉ dẫn cache không lưu. `max-age` hoặc `Age` có thể tác động đến freshness trong hệ thống khác; bài lab sử dụng no-cache để **buộc nhìn thấy conditional request**.

### 4.3. Minh họa hai GET và hai trạng thái dữ liệu

```mermaid
sequenceDiagram
    autonumber
    participant C as Client có cache
    participant O as Origin note/1
    C->>O: GET /notes/1
    O-->>C: 200 + body Alpha + ETag "note-1-v1"
    Note over C: Lưu Alpha và ETag phù hợp
    C->>O: GET + If-None-Match "note-1-v1"
    O-->>C: 304 Not Modified + metadata, không body
    Note over C: Dùng lại stored Alpha
```

## 5. Conditional PUT: If-Match bảo vệ thay đổi đồng thời

Khi client muốn **thay** `Alpha` bằng `Beta`, nó gửi strong validator trong `If-Match`:

```http
PUT /notes/1 HTTP/1.1
Host: 127.0.0.1:8098
Content-Type: text/plain; charset=utf-8
If-Match: "note-1-v1"
Content-Length: 4

Beta
```

Server kiểm tra **current ETag** vẫn là `"note-1-v1"` và nếu đúng thì cập nhật. Response lab:

```http
HTTP/1.1 204 No Content
Cache-Control: no-store

```

**Không có body và không có Content-Length trong response 204.** Thành công không nhất thiết trả nội dung mới. Client GET lại:

```http
HTTP/1.1 200 OK
ETag: "note-1-v2"
Content-Type: text/plain; charset=utf-8
Content-Length: 4
Cache-Control: private, no-cache

Beta
```

**Không tự giả định** PUT response `204` phải kèm ETag mới. RFC 9110 đặt điều kiện riêng khi server gửi validator trong response thành công của PUT; server lab **không gửi ETag ở 204 sau PUT**. Muốn biết ETag hiện tại, bạn GET lại và đọc field từ response thật.

### 5.1. Strong comparison của If-Match

Current ETag sau cập nhật là `"note-1-v2"`:

| If-Match client gửi | Đánh giá | Kết quả PUT trong lab |
| --- | --- | --- |
| `If-Match: "note-1-v2"` | Strong match | **204** nếu body hợp lệ và thay được |
| `If-Match: "note-1-v1"` | Stale validator | **412**, không ghi |
| `If-Match: W/"note-1-v2"` | **Không strong match**, dù opaque tag giống | **412**, không ghi |
| `If-Match: *` | Tài nguyên hiện tồn tại | Có thể **204**, nhưng **không kiểm soát phiên bản** |
| Không có `If-Match` | Bị chính sách lab từ chối | **428 Precondition Required** |

**`If-Match: *` không phải optimistic concurrency lock theo version.** Nó chỉ yêu cầu current representation **tồn tại** khi đánh giá precondition, nên vẫn có thể ghi đè một thay đổi vừa diễn ra. API muốn chống lost update cần **strong ETag cụ thể** hoặc một cơ chế nguyên tử khác.

### 5.2. Vì sao stale If-Match nhận 412?

Client B đã đọc `"note-1-v1"` trước khi A cập nhật. B gửi:

```http
PUT /notes/1 HTTP/1.1
Host: 127.0.0.1:8098
Content-Type: text/plain; charset=utf-8
If-Match: "note-1-v1"
Content-Length: 5

Gamma
```

Current ETag lúc này là `"note-1-v2"`. Origin **không thực hiện update** vì strong comparison thất bại:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/json; charset=utf-8
Cache-Control: no-store

{"error":"precondition_failed"}
```

**Body JSON lỗi chỉ là hợp đồng lab; RFC không bắt buộc mọi 412 phải dùng chính xác schema này.** Sau 412, GET lại phải thấy `Beta`, không phải `Gamma`. Client B cần đọc trạng thái mới rồi **quyết định merge/giải quyết xung đột** theo nghiệp vụ, không bỏ `If-Match` và retry một cách mù quáng.

## 6. Lost update với hai client: bản thắng và bản bị từ chối

| Thời điểm | Client A | Client B | Trạng thái server |
| --- | --- | --- | --- |
| t0 | GET → Alpha, ETag v1 | GET → Alpha, ETag v1 | Alpha / v1 |
| t1 | PUT Beta với If-Match v1 | Chưa gửi | **Beta / v2**, A nhận 204 |
| t2 | — | PUT Gamma với If-Match **v1** | **Không đổi**, B nhận 412 |
| t3 | GET → Beta, v2 | GET → Beta, v2 | Beta / v2 |

```mermaid
sequenceDiagram
    autonumber
    participant A as Client A
    participant B as Client B
    participant O as Origin note/1
    A->>O: GET /notes/1
    O-->>A: 200 Alpha, ETag "note-1-v1"
    B->>O: GET /notes/1
    O-->>B: 200 Alpha, ETag "note-1-v1"
    A->>O: PUT Beta, If-Match "note-1-v1"
    O-->>A: 204 No Content
    Note over O: State Beta, ETag chuyển thành v2
    B->>O: PUT Gamma, If-Match "note-1-v1"
    O-->>B: 412 Precondition Failed
    Note over B,O: Gamma không ghi đè Beta
    B->>O: GET /notes/1
    O-->>B: 200 Beta, ETag "note-1-v2"
```

### 6.1. Vấn đề nguyên tử: không chỉ đọc ETag rồi so sánh

Một triển khai **sai**:

```text
A đọc version v1
B đọc version v1
A thấy If-Match v1 đúng
B thấy If-Match v1 đúng
A ghi Beta
B ghi Gamma   <- lost update
```

Ngay cả có `If-Match`, nếu server tách **read → check → write** thành các thao tác không được bảo vệ, hai request đồng thời vẫn có thể cùng qua điều kiện.

Với database, một mẫu **optimistic locking** nguyên tử là:

```sql
UPDATE notes
SET content = :new_content, version = version + 1
WHERE id = :note_id
  AND version = :expected_version;
```

Nếu **0 rows affected** trong bối cảnh thích hợp, tài nguyên có thể đã đổi/mất; server phải xác định và trả status phù hợp (ví dụ 412 cho `If-Match` stale), không âm thầm trả thành công. Phải bảo đảm ETag phản ánh đúng version của representation và transaction/constraint đủ chống race trên mọi instance.

**Trong lab:** Ta dùng `synchronized (LOCK)` bao toàn bộ **check và mutation**, nên minh họa race-free trong một JVM. Đây **không phải** giải pháp distributed transactions đa node.

### 6.2. PUT idempotent vẫn cần If-Match

**PUT idempotent** theo HTTP semantics vì hiệu ứng dự định của nhiều request giống hệt nhau tương đương một lần. Nhưng nếu hai client gửi **nội dung khác nhau** để cập nhật **cùng URI**, idempotency của PUT **không ngăn lost update**. Đó là mục tiêu của strong validator và conditional request.

## 7. Thiết kế server lab và trạng thái ban đầu

API local:

```text
Base: http://127.0.0.1:8098

GET  /notes/1     -> 200 + text + ETag hoặc 304 với If-None-Match
HEAD /notes/1     -> 200/304, không content
PUT  /notes/1     -> 204 khi If-Match đúng, 412 khi stale, 428 khi thiếu
Other methods     -> 405 + Allow tại /notes/1
Unknown URI       -> 404
```

| Quy tắc lab | Chi tiết |
| --- | --- |
| Tài nguyên ban đầu | `/notes/1` có text `Alpha` |
| ETag ban đầu | Strong `"note-1-v1"` |
| Sau PUT Beta hợp lệ | Text `Beta`, strong ETag `"note-1-v2"` |
| Representation media type | `text/plain; charset=utf-8` |
| GET cache directive | `Cache-Control: private, no-cache` |
| PUT response/error cache directive | `Cache-Control: no-store` |
| PUT body | Text UTF-8, khác rỗng, tối đa 1024 byte |
| PUT precondition | **Bắt buộc** `If-Match` theo chính sách lab |
| So sánh ETag | Một tag hoặc `*`; lab không triển khai danh sách tags |
| Lưu trữ | In-memory, restart sẽ về `Alpha`/v1 |

**Giới hạn HTTP của demo:** RFC 9110 cho phép **danh sách entity-tags** trong các conditional headers, hỗ trợ nhiều điều kiện và quy tắc precedence cụ thể. Code lab chỉ hỗ trợ **một tag hoặc `*`** để kiểm chứng sự khác nhau giữa weak/strong; không phải implementation đầy đủ để triển khai production.

## 8. Máy chủ Java 11+ HttpServer: ETag, If-None-Match và If-Match

Tạo file `EtagConditionalLabServer.java` **trong thư mục thực hành của bạn**. Không cần Spring hoặc database.

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

public class EtagConditionalLabServer {
    private static final Object LOCK = new Object();
    private static final int MAX_BYTES = 1024;
    private static String note = "Alpha";
    private static int version = 1;

    static String etag() {
        return "\"note-1-v" + version + "\"";
    }

    static void sendJson(HttpExchange x, int status, String error)
            throws IOException {
        String json = "{\"error\":\"" + error + "\"}";
        byte[] bytes = json.getBytes(StandardCharsets.UTF_8);
        x.getResponseHeaders().set("Content-Type", "application/json");
        x.getResponseHeaders().set("Cache-Control", "no-store");
        x.sendResponseHeaders(status, bytes.length);
        try (OutputStream output = x.getResponseBody()) {
            output.write(bytes);
        }
    }

    static void sendNoContent(HttpExchange x, int status)
            throws IOException {
        // Dùng -1: 204 và 304 không có body; không tự thêm CL.
        x.sendResponseHeaders(status, -1);
    }

    static void sendCurrent(HttpExchange x, boolean head)
            throws IOException {
        x.getResponseHeaders().set(
                "Content-Type", "text/plain; charset=utf-8");
        x.getResponseHeaders().set("ETag", etag());
        x.getResponseHeaders().set(
                "Cache-Control", "private, no-cache");
        if (head) {
            // HEAD có metadata, nhưng KHÔNG gửi representation content.
            sendNoContent(x, 200);
            return;
        }
        byte[] bytes = note.getBytes(StandardCharsets.UTF_8);
        x.sendResponseHeaders(200, bytes.length);
        try (OutputStream output = x.getResponseBody()) {
            output.write(bytes);
        }
    }

    static boolean isSupportedCondition(String raw) {
        // Demo chỉ hỗ trợ một tag hoặc '*', không hỗ trợ list.
        return raw == null || !raw.contains(",");
    }

    static boolean strongIfMatch(String raw, String current) {
        if (raw == null) return false;
        String value = raw.trim();
        // '*' chỉ yêu cầu representation tồn tại: lab luôn có /notes/1.
        return value.equals("*") || value.equals(current);
    }

    static boolean weakIfNoneMatch(String raw, String current) {
        if (raw == null) return false;
        String value = raw.trim();
        if (value.equals("*")) return true;
        if (value.startsWith("W/")) {
            value = value.substring(2);
        }
        return value.equals(current);
    }

    static boolean allowedPlainText(String value) {
        return value != null && value.trim().matches(
                "(?i)text/plain(?:\\s*;\\s*charset\\s*=\\s*utf-8)?");
    }

    static String decodeUtf8(byte[] bytes) throws IOException {
        try {
            return StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT)
                    .decode(ByteBuffer.wrap(bytes)).toString();
        } catch (CharacterCodingException error) {
            return null;
        }
    }

    static void route(HttpExchange x) throws IOException {
        String method = x.getRequestMethod();
        String path = x.getRequestURI().getPath();
        System.out.println(method + " " + x.getRequestURI());

        if (!"/notes/1".equals(path)) {
            if ("HEAD".equals(method)) {
                sendNoContent(x, 404);
            } else {
                sendJson(x, 404, "not_found");
            }
            return;
        }
        if (!("GET".equals(method) || "HEAD".equals(method)
                || "PUT".equals(method))) {
            x.getResponseHeaders().set("Allow", "GET, HEAD, PUT");
            sendJson(x, 405, "method_not_allowed");
            return;
        }

        String ifMatch = x.getRequestHeaders().getFirst("If-Match");
        String ifNoneMatch = x.getRequestHeaders()
                .getFirst("If-None-Match");
        if (!isSupportedCondition(ifMatch)
                || !isSupportedCondition(ifNoneMatch)) {
            sendJson(x, 400, "lab_supports_one_etag_only");
            return;
        }

        synchronized (LOCK) {
            String current = etag();
            if ("GET".equals(method) || "HEAD".equals(method)) {
                // Thứ tự preconditions quan trọng: If-Match trước.
                if (ifMatch != null && !strongIfMatch(ifMatch, current)) {
                    if ("HEAD".equals(method)) sendNoContent(x, 412);
                    else sendJson(x, 412, "precondition_failed");
                    return;
                }
                if (weakIfNoneMatch(ifNoneMatch, current)) {
                    x.getResponseHeaders().set("ETag", current);
                    x.getResponseHeaders().set(
                            "Cache-Control", "private, no-cache");
                    sendNoContent(x, 304);
                    return;
                }
                sendCurrent(x, "HEAD".equals(method));
                return;
            }

            // PUT: policy lab đòi If-Match cụ thể hoặc '*'.
            if (!allowedPlainText(
                    x.getRequestHeaders().getFirst("Content-Type"))) {
                sendJson(x, 415, "unsupported_media_type");
                return;
            }
            byte[] bytes = x.getRequestBody().readNBytes(MAX_BYTES + 1);
            if (bytes.length > MAX_BYTES) {
                sendJson(x, 413, "too_large");
                return;
            }
            if (bytes.length == 0) {
                sendJson(x, 400, "body_required");
                return;
            }
            String replacement = decodeUtf8(bytes);
            if (replacement == null || replacement.trim().isEmpty()) {
                sendJson(x, 400, "invalid_or_blank_utf8");
                return;
            }
            if (ifMatch == null) {
                sendJson(x, 428, "if_match_required");
                return;
            }
            if (!strongIfMatch(ifMatch, current)) {
                sendJson(x, 412, "precondition_failed");
                return;
            }
            // Nếu còn If-None-Match, phải xét nó cho unsafe method:
            // match => 412 (KHÔNG phải 304).
            if (weakIfNoneMatch(ifNoneMatch, current)) {
                sendJson(x, 412, "if_none_match_failed");
                return;
            }

            // Kiểm tra version và mutation trong cùng critical section.
            // PUT giống hệt nội dung cũ thì giữ nguyên ETag ở lab.
            if (!note.equals(replacement)) {
                note = replacement;
                version++;
            }
            x.getResponseHeaders().set("Cache-Control", "no-store");
            // Không gửi ETag mới trong response PUT; client GET lại.
            sendNoContent(x, 204);
        }
    }

    static void handle(HttpExchange x) throws IOException {
        try {
            route(x);
        } finally {
            x.close();
        }
    }

    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 8098), 0);
        server.createContext("/", EtagConditionalLabServer::handle);
        server.start();
        System.out.println("Listening at http://127.0.0.1:8098");
        System.out.println("Initial /notes/1 = Alpha, ETag = "
                + etag());
    }
}
```

### 8.1. Những giới hạn phải hiểu trước khi dùng

- Chỉ có **một tài nguyên hiện hữu** và một selected representation text. Không có database, file upload, auth, gzip, Vary hoặc nhiều encoding variants.
- Cú pháp `If-Match`/`If-None-Match` hỗ trợ **một tag hoặc wildcard**, không parse lists, entity-tag chứa dấu phẩy hoặc toàn bộ grammar RFC 9110. Sử dụng production cần HTTP parser/validation đúng chuẩn hơn.
- Lab **không triển khai `If-Modified-Since`, `If-Unmodified-Since`, `If-Range`, Range responses** và các trường hợp multiple preconditions phức tạp.
- PUT trong lab **bắt buộc `If-Match`** theo chính sách chống lost update. Trong HTTP nói chung, `If-Match` không phải header bắt buộc trên mọi PUT.
- `synchronized (LOCK)` bảo vệ **so sánh và mutation** trong một JVM, nhưng chưa giải quyết cluster/distributed write conflicts.
- Body giới hạn 1024 byte và cần UTF-8 hợp lệ; code cố ý chỉ demo, không đủ kiểm soát quota, DoS, credential, CSP, CSRF hoặc full method semantics.
- Error response là JSON đơn giản để dễ nhận biết, không phải Problem Details theo RFC 9457. Các status/body của lỗi cần gắn với API contract.

### 8.2. Chạy server

Trong terminal 1, tại thư mục chứa file:

```bash
javac --add-modules jdk.httpserver EtagConditionalLabServer.java
java --add-modules jdk.httpserver EtagConditionalLabServer
```

Mở terminal 2 để chạy `curl`. **Restart server** khi muốn bắt đầu lại từ `Alpha`, ETag `"note-1-v1"`. Nếu port 8098 đang bận, đổi thống nhất trong server và tất cả client URLs.

Với Bash, các lệnh `curl` bên dưới dùng single quotes để giữ nguyên ETag quotes và UTF-8 body. Trên Windows PowerShell, gọi `curl.exe` nếu `curl` là alias của `Invoke-WebRequest`; quoting có thể cần điều chỉnh.

## 9. Thí nghiệm A: GET 200 và lấy strong ETag ban đầu

**Khởi động server mới** rồi thực hiện:

```bash
curl --http1.1 -i -v \
  -H 'Accept: text/plain' \
  'http://127.0.0.1:8098/notes/1'
```

Kỳ vọng thấy response gồm các fields tương tự:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
ETag: "note-1-v1"
Cache-Control: private, no-cache
Content-Length: 5

Alpha
```

**Bài ghi chép:** Ghi nguyên văn `ETag` **bao gồm dấu ngoặc kép**. `"note-1-v1"` là một strong entity-tag; các dấu `"` là một phần cú pháp của validator. Không được bỏ chúng rồi gửi `If-None-Match: note-1-v1`.

### 9.1. Tách request và response trong verbose output

Khi dùng `curl -v`:

- Dòng bắt đầu `>` thường mô tả thông tin **client → origin**.
- Dòng bắt đầu `<` thường mô tả thông tin **origin → client**.
- Ký hiệu `>`/`<` là **cách curl hiển thị trace**, không phải bytes của HTTP message.
- Curl có thể tự thêm `User-Agent`, `Accept` hoặc fields khác; thứ tự headers có thể khác bài mẫu.

Đừng nhầm thông báo `Connected to...` của curl với HTTP status. TCP connection có thể đã thiết lập trước khi HTTP request đi qua; một request kết thúc vẫn có thể để lại connection persistent để tái sử dụng.

### 9.2. ETag không phải tự chứa content

Response chứa:

```http
ETag: "note-1-v1"
```

không có nghĩa client tự tính được body `Alpha` từ tag. Một ETag **không phải nội dung**, và cũng không phải chữ ký mật mã bảo đảm tính xác thực của server. Nếu response không có body, riêng ETag không thể dựng lại representation.

## 10. Thí nghiệm B: If-None-Match khớp dẫn tới 304

Bạn đang giữ ETag từ GET trước, gửi:

```bash
curl --http1.1 -i -v \
  -H 'If-None-Match: "note-1-v1"' \
  'http://127.0.0.1:8098/notes/1'
```

Kết quả trong server lab:

```http
HTTP/1.1 304 Not Modified
ETag: "note-1-v1"
Cache-Control: private, no-cache

```

**Không có response content trong 304.** Nếu bạn nhìn bằng `curl -i` và không thấy `Alpha` thì đó là **đúng ngữ nghĩa**, không phải lỗi server cắt mất body.

Ở đây curl chỉ là công cụ phát request và in response; nó **không tự duy trì stored representation để tái sử dụng** khi bạn chạy mỗi lệnh độc lập. Vì vậy output `304` của curl có thể trống dù trong browser cache thật, user agent có thể hiển thị bản `Alpha` đã lưu.

### 10.1. Thử weak ETag với If-None-Match

```bash
curl --http1.1 -i \
  -H 'If-None-Match: W/"note-1-v1"' \
  'http://127.0.0.1:8098/notes/1'
```

Lab trả **304** vì `If-None-Match` sử dụng **weak comparison**. Ký hiệu `W/` trong **request condition** không yêu cầu response ETag gốc là weak; quan trọng là quy tắc so sánh và opaque-tag tương ứng.

### 10.2. Thử ETag cũ/khác

```bash
curl --http1.1 -i \
  -H 'If-None-Match: "note-1-v0"' \
  'http://127.0.0.1:8098/notes/1'
```

Không match current validator, nên server trả **200** cùng body `Alpha` và `ETag: "note-1-v1"`.

**Tự kiểm tra:** Hai GET có thể cùng yêu cầu URI/method nhưng có response khác nhau vì **request headers khác nhau**. Một conditional GET không phải method mới: nó vẫn là GET.

## 11. Thí nghiệm C: PUT thiếu điều kiện nhận 428

Server lab yêu cầu client **chứng minh đang cập nhật phiên bản nào**. Gửi PUT có body hợp lệ nhưng không có `If-Match`:

```bash
curl --http1.1 -i -X PUT \
  -H 'Content-Type: text/plain; charset=utf-8' \
  --data-binary 'Beta' \
  'http://127.0.0.1:8098/notes/1'
```

Kết quả:

```http
HTTP/1.1 428 Precondition Required
Content-Type: application/json
Cache-Control: no-store

{"error":"if_match_required"}
```

**428 không nói tag đã sai**; nó nói server yêu cầu **một conditional request phù hợp mà client chưa cung cấp**. Trong lab, chính sách cụ thể là `If-Match`. Nếu client cung cấp tag cũ hoặc tag không khớp, đó là **412**, không phải 428.

### 11.1. Vì sao bắt buộc If-Match là lựa chọn API, không phải luật PUT?

HTTP không yêu cầu mọi request PUT trên Internet đều phải có `If-Match`. Một origin có thể nhận PUT vô điều kiện, nhưng với tài nguyên dễ bị nhiều người sửa, lựa chọn đó có nguy cơ lost update. API lab **cố tình yêu cầu** điều kiện ghi và trả `428` để bạn thấy khác biệt.

Để sửa request:

1. GET tài nguyên hiện tại và lấy **strong ETag**.
2. Sửa representation client muốn gửi.
3. PUT với `If-Match` mang **đúng strong ETag đã nhận**.
4. Nếu nhận `412`, **đọc lại** và xử lý xung đột, không tự xóa điều kiện để ép ghi.

## 12. Thí nghiệm D: PUT có If-Match đúng nhận 204

Với server vừa restart hoặc vẫn ở trạng thái v1 (những GET/428 bên trên **không đổi tài nguyên**):

```bash
curl --http1.1 -i -X PUT \
  -H 'Content-Type: text/plain; charset=utf-8' \
  -H 'If-Match: "note-1-v1"' \
  --data-binary 'Beta' \
  'http://127.0.0.1:8098/notes/1'
```

Kỳ vọng:

```http
HTTP/1.1 204 No Content
Cache-Control: no-store

```

**Chưa biết ETag mới chỉ từ response PUT trên.** GET lại:

```bash
curl --http1.1 -i \
  'http://127.0.0.1:8098/notes/1'
```

Response dự kiến:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
ETag: "note-1-v2"
Cache-Control: private, no-cache
Content-Length: 4

Beta
```

**Nếu chạy lại PUT Beta với `If-Match: "note-1-v1"`** sau khi tag đã chuyển thành v2, lab trả 412. Điều này **không trái idempotency của PUT**: semantic idempotency không có nghĩa một conditional request stale lần hai phải được xử lý thành công. Server cũng có một ngoại lệ hẹp cho response 2xx khi xác minh thay đổi đã được áp dụng trong RFC 9110; lab cố ý dùng 412 cho tình huống stale để dễ quan sát.

### 12.1. 304 sau update dùng tag mới

Thử tiếp:

```bash
curl --http1.1 -i \
  -H 'If-None-Match: "note-1-v2"' \
  'http://127.0.0.1:8098/notes/1'
```

Response **304**, không body. Ngược lại:

```bash
curl --http1.1 -i \
  -H 'If-None-Match: "note-1-v1"' \
  'http://127.0.0.1:8098/notes/1'
```

Response **200**, body `Beta` vì tag v1 đã cũ. **304 không có nghĩa “tài nguyên chưa từng thay đổi”**; nó chỉ nói điều kiện đang được đánh giá **khớp current selected representation**.

## 13. Thí nghiệm E: stale If-Match và weak If-Match nhận 412

Current ETag bây giờ là `"note-1-v2"`, body `Beta`.

### 13.1. Client B giữ tag cũ

```bash
curl --http1.1 -i -X PUT \
  -H 'Content-Type: text/plain; charset=utf-8' \
  -H 'If-Match: "note-1-v1"' \
  --data-binary 'Gamma' \
  'http://127.0.0.1:8098/notes/1'
```

Origin trả **412** và không ghi `Gamma`. Kiểm tra:

```bash
curl --http1.1 -i \
  'http://127.0.0.1:8098/notes/1'
```

Phải còn `Beta` và `"note-1-v2"`.

### 13.2. Weak tag không phù hợp để ghi có điều kiện

```bash
curl --http1.1 -i -X PUT \
  -H 'Content-Type: text/plain; charset=utf-8' \
  -H 'If-Match: W/"note-1-v2"' \
  --data-binary 'Gamma' \
  'http://127.0.0.1:8098/notes/1'
```

**412**, dù phần `"note-1-v2"` bên trong giống current strong tag. `If-Match` phải dùng **strong comparison**, không được bỏ qua tiền tố `W/` để coi như bằng nhau.

### 13.3. Cả If-Match và If-None-Match

Nếu gửi PUT vừa có:

```http
If-Match: "note-1-v2"
If-None-Match: "note-1-v2"
```

thì `If-Match` **đúng**, nhưng `If-None-Match` **thất bại** (vì representation hiện tại khớp điều kiện “none”). Với unsafe method PUT, phản hồi là **412** trong lab, **không phải 304**.

**Điều kiện HTTP khác:** Khi đồng thời có `If-Match` và `If-Unmodified-Since`, RFC 9110 quy định ưu tiên xử lý `If-Match` và bỏ qua điều kiện ngày tương ứng; `If-None-Match` cũng có quan hệ ưu tiên với `If-Modified-Since`. Lab không triển khai các field ngày; bạn không nên tự mở rộng logic bằng cách tùy tiện lấy `Last-Modified` thay cho strong ETag.

## 14. Hai client A/B: chạy một cuộc đua có thể tái hiện

**Restart server** để quay về `Alpha`/v1, sau đó tưởng tượng terminal A và B là hai client độc lập.

**Bước 1 — A đọc:**

```bash
curl --http1.1 -i 'http://127.0.0.1:8098/notes/1'
```

**Bước 2 — B cũng đọc trước khi ai cập nhật:**

```bash
curl --http1.1 -i 'http://127.0.0.1:8098/notes/1'
```

Cả hai giữ `"note-1-v1"`.

**Bước 3 — A cập nhật Beta với v1:**

```bash
curl --http1.1 -i -X PUT \
  -H 'Content-Type: text/plain' \
  -H 'If-Match: "note-1-v1"' \
  --data-binary 'Beta' \
  'http://127.0.0.1:8098/notes/1'
```

A nhận **204**; server chuyển thành `Beta`/v2.

**Bước 4 — B vẫn dùng v1 để cập nhật Gamma:**

```bash
curl --http1.1 -i -X PUT \
  -H 'Content-Type: text/plain' \
  -H 'If-Match: "note-1-v1"' \
  --data-binary 'Gamma' \
  'http://127.0.0.1:8098/notes/1'
```

B nhận **412**, không ghi.

**Bước 5 — Cả hai xác minh:**

```bash
curl --http1.1 -i 'http://127.0.0.1:8098/notes/1'
```

Kết quả **Beta/v2**, không phải Gamma. Đây là **mô phỏng hai client đọc cùng một snapshot rồi gửi hai write tuần tự**; nó tái hiện xung đột stale validator mà không cần mở hai threads. Trên server thật có concurrency, điều kiện check–update vẫn phải **nguyên tử**.

### 14.1. Nếu B muốn sửa sau khi nhận 412 thì sao?

B không nên chỉ đổi header thành `If-Match: "note-1-v2"` rồi tự động gửi lại body cũ mà không hiểu dữ liệu đã thay đổi gì. Một quy trình phù hợp:

1. GET bản mới, đọc `Beta` và `"note-1-v2"`.
2. So sánh sửa đổi của A với sửa đổi B dự định.
3. Quyết định bỏ thay đổi B, merge nội dung, hoặc ghi đè **có chủ đích** theo quy tắc nghiệp vụ.
4. Chỉ sau quyết định đó, tạo request mới với **ETag mới**.

**Không phải cứ GET lấy tag mới rồi gửi lại body Gamma là đã “giải quyết xung đột”**. Cách đó có thể lại ghi đè dữ liệu của A, chỉ là được client chấp nhận có chủ đích hay không.

## 15. Thí nghiệm bổ sung: wildcard và byte UTF-8

**Phần này là bài nâng cao riêng**. Nếu bạn muốn giữ chuỗi trạng thái của worksheet ở v2, có thể restart server trước/sau khi thử.

### 15.1. If-Match: * chỉ yêu cầu tài nguyên tồn tại

Với `/notes/1` luôn tồn tại trong lab:

```bash
curl --http1.1 -i -X PUT \
  -H 'Content-Type: text/plain; charset=utf-8' \
  -H 'If-Match: *' \
  --data-binary 'Gamma' \
  'http://127.0.0.1:8098/notes/1'
```

Khi body hợp lệ, lab có thể trả **204**. Nhưng `*` **không so sánh phiên bản v1/v2/v3 cụ thể**, nên nó **không phải lựa chọn để chống lost update**. Trong API thực, có thể từ chối hoặc yêu cầu strong ETag cụ thể tùy hợp đồng, hoặc giới hạn `*` cho thao tác kiểm tra tồn tại.

### 15.2. If-None-Match: * dành cho điều kiện “chưa tồn tại”

Trong GET/HEAD tới tài nguyên hiện tồn tại, `If-None-Match: *` sẽ match và có thể dẫn tới **304**. Đối với một unsafe method khi tài nguyên đã tồn tại, điều kiện này **thất bại**, thường là **412**.

Trong các API hỗ trợ create-if-absent, `If-None-Match: *` thường dùng với **PUT tạo tài nguyên mới** để ngăn ghi đè item đã tồn tại. Server lab **không có endpoint tạo/xóa**, nên không giả lập nhầm rằng `If-None-Match: *` ở đây có thể tạo `/notes/2`.

### 15.3. ETag và Content-Length khi chuyển Unicode

Nếu update hợp lệ bằng body:

```text
Cà phê
```

thì body có **6 ký tự hiển thị**, nhưng **8 byte UTF-8**. Nếu dùng HTTP/1.1 framing bằng Content-Length, số đúng là `Content-Length: 8`. Java code dùng `getBytes(StandardCharsets.UTF_8)` khi gửi response, không dùng số ký tự để đặt độ dài.

Nếu body đổi từ `Beta` sang `Cà phê`, lab tăng version và phát **strong ETag mới** ở GET kế tiếp. Nội dung Unicode không làm cú pháp ETag phải là Unicode; ETag là opaque header field do origin chọn.

## 16. Java 11+ HttpClient: tự lấy ETag rồi kiểm chứng 304/428/204/412

Phần `curl` đã minh họa những giá trị tag cụ thể, nhưng một Java client thực tế **không nên hardcode** `"note-1-v1"`. Client cần lấy ETag từ **response thật** và dùng nguyên văn khi tạo conditional request.

Tạo file `EtagConditionalLabClient.java` trong thư mục thực hành:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

public class EtagConditionalLabClient {
    private static final URI NOTE =
            URI.create("http://127.0.0.1:8098/notes/1");

    static HttpRequest get(String ifNoneMatch) {
        HttpRequest.Builder builder = HttpRequest.newBuilder(NOTE)
                .version(HttpClient.Version.HTTP_1_1)
                .GET();
        if (ifNoneMatch != null) {
            builder.header("If-None-Match", ifNoneMatch);
        }
        return builder.build();
    }

    static HttpRequest put(String replacement, String ifMatch) {
        HttpRequest.Builder builder = HttpRequest.newBuilder(NOTE)
                .version(HttpClient.Version.HTTP_1_1)
                .header("Content-Type", "text/plain; charset=utf-8");
        if (ifMatch != null) {
            builder.header("If-Match", ifMatch);
        }
        return builder.PUT(HttpRequest.BodyPublishers.ofString(
                replacement, StandardCharsets.UTF_8)).build();
    }

    static HttpResponse<byte[]> send(HttpClient client,
            HttpRequest request) throws Exception {
        HttpResponse<byte[]> response = client.send(
                request, HttpResponse.BodyHandlers.ofByteArray());
        System.out.printf("%s %s -> %d%n",
                request.method(), request.uri(), response.statusCode());
        System.out.println("  ETag: " + response.headers()
                .firstValue("ETag").orElse("(absent)"));
        System.out.println("  Body bytes: " + response.body().length);
        if (response.body().length > 0) {
            System.out.println("  Body UTF-8: " + new String(
                    response.body(), StandardCharsets.UTF_8));
        }
        return response;
    }

    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        // A. Lấy representation đầy đủ và validator thật.
        HttpResponse<byte[]> first = send(client, get(null));
        if (first.statusCode() != 200) {
            throw new IllegalStateException("Initial GET must be 200");
        }
        String firstEtag = first.headers()
                .firstValue("ETag").orElseThrow();
        if (firstEtag.startsWith("W/")) {
            throw new IllegalStateException(
                    "Weak ETag is not suitable for If-Match");
        }
        String original = new String(
                first.body(), StandardCharsets.UTF_8);
        // Luôn chọn nội dung khác bản hiện tại, dù lab đã từng chạy.
        String replacement = original.equals("Beta") ? "Gamma" : "Beta";

        // B. ETag khớp -> GET có điều kiện nhận 304, 0 byte body.
        HttpResponse<byte[]> unchanged =
                send(client, get(firstEtag));
        if (unchanged.statusCode() != 304
                || unchanged.body().length != 0) {
            throw new IllegalStateException("Expected bodyless 304");
        }
        // Một cache thật sẽ giữ original từ first và tái sử dụng nó.
        System.out.println("Stored body still: " + original);

        // C. PUT thiếu If-Match: policy lab trả 428.
        HttpResponse<byte[]> missing =
                send(client, put(replacement, null));
        if (missing.statusCode() != 428) {
            throw new IllegalStateException("Expected 428");
        }

        // D. PUT có strong ETag: update thành công, response 204.
        HttpResponse<byte[]> updated =
                send(client, put(replacement, firstEtag));
        if (updated.statusCode() != 204
                || updated.body().length != 0) {
            throw new IllegalStateException("Expected bodyless 204");
        }

        // E. Dùng ETag cũ nhưng body khác: không được ghi đè.
        String staleReplacement =
                replacement.equals("Gamma") ? "Beta" : "Gamma";
        HttpResponse<byte[]> stale =
                send(client, put(staleReplacement, firstEtag));
        if (stale.statusCode() != 412) {
            throw new IllegalStateException("Expected 412");
        }

        // F. Đọc lại strong ETag mới do origin cấp.
        HttpResponse<byte[]> afterUpdate = send(client, get(null));
        if (afterUpdate.statusCode() != 200) {
            throw new IllegalStateException("Expected 200");
        }
        String currentBody = new String(
                afterUpdate.body(), StandardCharsets.UTF_8);
        String currentEtag = afterUpdate.headers()
                .firstValue("ETag").orElseThrow();
        if (!currentBody.equals(replacement)
                || currentEtag.equals(firstEtag)) {
            throw new IllegalStateException("Lost update or stale ETag");
        }

        // G. Revalidate bản mới -> 304 với validator mới.
        HttpResponse<byte[]> fresh =
                send(client, get(currentEtag));
        if (fresh.statusCode() != 304) {
            throw new IllegalStateException("Expected 304");
        }
        System.out.println("PASS: no lost update in local scenario");
    }
}
```

### 16.1. Chạy Java client

Giữ server phần 8 đang chạy, mở terminal:

```bash
javac EtagConditionalLabClient.java
java EtagConditionalLabClient
```

Nếu server vừa restart, các status chính theo thứ tự sẽ là:

```text
GET /notes/1 -> 200 (Alpha, ETag v1)
GET /notes/1, If-None-Match v1 -> 304 (0 body bytes)
PUT /notes/1, no If-Match -> 428
PUT /notes/1, If-Match v1 -> 204 (0 body bytes)
PUT /notes/1, stale If-Match v1 -> 412
GET /notes/1 -> 200 (Beta, ETag v2)
GET /notes/1, If-None-Match v2 -> 304 (0 body bytes)
```

**Đây là bảng mô tả kết quả dự kiến, không phải nguyên văn output của code**. Code in đầy đủ URL, ETag và body bytes. Nếu chạy lại khi note đang là `Beta`, client sẽ chọn `Gamma` làm nội dung thay thế để bảo đảm có phiên bản mới.

### 16.2. Vì sao dùng BodyHandlers.ofByteArray()?

Một response `304`/`204` **không có content**; đo `byte[].length` giúp người học thấy thật sự là **0 byte body**, không phải chuỗi JSON `null` hoặc `{}`. Với GET `200`, body được chuyển từ UTF-8 bytes thành String để hiển thị.

**Java HttpClient quản lý framing HTTP**. Đừng tự chèn `Content-Length` với `String.length()` cho Unicode. Nếu cần quan sát bytes hoặc headers như `Content-Length` thực tế, dùng `curl -v`, packet inspection phù hợp hoặc response headers; Java API có thể đã xử lý transport/framing.

### 16.3. Vì sao code không tự động follow redirect?

Vì mục tiêu bài này là **conditional requests**. Server lab không redirect, nhưng `Redirect.NEVER` giúp kết quả không bị thay đổi nếu một reverse proxy/middleware sau này thêm redirect. Trong ứng dụng thật, khi redirect sang origin khác với unsafe request, client cần chính sách giới hạn credentials, body replay và target.

## 17. 304 và cache: stored response không nằm trong chính status 304

Nhìn một luồng cache:

```mermaid
flowchart TD
    A["Client có stored response cho URI/variant?"] --> B{"Có stored ETag phù hợp?"}
    B -->|"Không"| C["GET bình thường"]
    B -->|"Có"| D["GET + If-None-Match"]
    D --> E{"Origin trả status?"}
    E -->|"304"| F["Cập nhật metadata cache và dùng stored body hợp lệ"]
    E -->|"200"| G["Lưu/hiển thị representation mới nếu cho phép"]
    E -->|"Lỗi khác"| H["Xử lý lỗi theo cache/API policy"]
    C --> G
```

**Điều kiện quan trọng:** Chỉ khi **có stored representation phù hợp** và các quy tắc caching/revalidation thỏa mãn, client mới dùng lại body. Một script `curl` độc lập nhận `304` **không tự có `Alpha` trong body output**.

### 17.1. Metadata 304 dùng để cập nhật cached response

Một response `304` có thể mang metadata như `Date`, `ETag`, `Cache-Control`, `Vary`, `Expires`, `Content-Location` khi phù hợp. Cache dùng quy tắc RFC 9111 để xác định stored response(s) được cập nhật và kết hợp metadata; **không nối body 304 vào body cũ**.

**Không biến 304 thành 200 bằng cách tự gán body mà không xét cached variant**, vì có thể dùng nhầm response khi content negotiation tạo các representations khác nhau.

### 17.2. Vary và content negotiation

Một API thực tế có thể trả:

```http
Vary: Accept-Language
ETag: "article-vi-v3"
Content-Type: text/html; charset=utf-8
```

cho request tiếng Việt, và một representation khác cho tiếng Anh. Lúc này cache cần chọn đúng variant theo `Vary` trước khi dùng stored response hoặc conditional metadata.

Tương tự, `Content-Encoding: gzip` khiến **encoded representation bytes** có thể khác identity. Nếu hai selected representations có bytes khác nhau, **không tái sử dụng cùng strong ETag cho cả hai** như thể byte-for-byte giống nhau. Lab không có `Vary`/gzip để giữ việc so sánh đơn giản.

### 17.3. Last-Modified và If-Modified-Since

Ngoài ETag, HTTP còn có validators dựa trên thời gian:

```http
Last-Modified: Sun, 29 Nov 2026 09:30:00 GMT
If-Modified-Since: Sun, 29 Nov 2026 09:30:00 GMT
```

Các timestamp này là **ví dụ minh họa**, không phản ánh thời gian runtime của server. Date-based validator có thể không đủ độ chính xác để chống cập nhật đồng thời xảy ra sát nhau. `If-None-Match` được ưu tiên so với `If-Modified-Since` theo các điều kiện RFC 9110 khi cả hai xuất hiện. Với ghi an toàn theo phiên bản, **strong ETag + If-Match** thường phù hợp hơn so với chỉ dựa vào thời gian.

## 18. HTTP status 412, 428, 409 và retry: khác nhau ở đâu?

| Tình huống | Status thường phù hợp | Lý do |
| --- | --- | --- |
| Client PUT không có condition, origin yêu cầu If-Match | **428** | Thiếu điều kiện theo policy |
| PUT có If-Match nhưng validator stale | **412** | HTTP precondition không thỏa |
| GET có If-None-Match khớp current | **304** | Không cần gửi lại selected representation |
| GET có If-None-Match không khớp | **200** | Trả representation hiện tại |
| PUT có If-Match đúng và cập nhật | **204** trong lab | Thành công, không response content |
| Request hợp lệ cú pháp nhưng xung đột nghiệp vụ không phải precondition | Có thể **409** | Ví dụ unique business rule trên tài nguyên |
| Client ghi yêu cầu sai media type | **415** trong lab | Body loại không được endpoint hỗ trợ |
| Client yêu cầu URI không có | **404** | Không có tài nguyên đích |

**412 không phải “lỗi server đã bị hỏng”.** Nó thường là tín hiệu mong muốn của optimistic concurrency: server **đã bảo vệ dữ liệu** bằng cách từ chối một update dựa trên bản cũ.

### 18.1. Timeout sau PUT: response bị mất không đồng nghĩa update chưa xảy ra

Giả sử client gửi PUT có `If-Match: "note-1-v1"`, origin **đã ghi Beta/v2**, nhưng kết nối đứt **trước khi client nhận 204**.

- Client không biết chắc request đã được áp dụng hay chưa chỉ từ timeout.
- Nếu **retry cùng PUT/If-Match v1**, origin có thể trả **412** vì current tag đã là v2.
- Response `412` **không chứng minh lần PUT đầu chắc chắn thất bại**; cũng có thể lần đầu đã thành công.
- Client nên GET lại và đối soát trạng thái trước khi quyết định bước tiếp theo.

HTTP PUT là idempotent về hiệu ứng dự định, nhưng **không có exactly-once delivery**. Với những tác vụ phức tạp hoặc method không idempotent như POST, API có thể cần idempotency key, operation ID hay transaction riêng.

### 18.2. Ngoại lệ trả 2xx khi thay đổi đã được áp dụng

RFC 9110 có trường hợp đặc biệt: origin **có thể** trả response thành công khi xác minh rằng state change được yêu cầu đã được áp dụng trước đó, thay vì nhất thiết trả 412 trên một điều kiện stale, với các giới hạn liên quan đến validators. **Lab không triển khai ngoại lệ này**; nó luôn trả 412 nếu `If-Match` không khớp, giúp bài tập dễ tái hiện.

Không xây logic client “nhận 412 thì cứ xem như update đã thành công” — phải **GET và xác minh**.

### 18.3. Nếu không có ETag?

Không phải mọi tài nguyên/server đều phát strong ETag. Client cần xem API cung cấp validator thay thế nào và chính sách ghi có điều kiện ra sao. Có thể dùng version field trong representation cùng atomic compare-and-set theo hợp đồng, hoặc header điều kiện theo thời gian nếu phù hợp, nhưng **không được bịa ETag** hay giả vờ weak ETag có strong semantics.

## 19. Đọc HTTP/1.1 thô, Content-Length và response không body

Request PUT của phần 12 khi hiển thị CRLF bằng ký hiệu:

```text
PUT /notes/1 HTTP/1.1\r\n
Host: 127.0.0.1:8098\r\n
Content-Type: text/plain; charset=utf-8\r\n
If-Match: "note-1-v1"\r\n
Content-Length: 4\r\n
\r\n
Beta
```

Trên wire HTTP/1.1, mỗi `\r\n` tương ứng **2 byte** `0D 0A`; `\r\n\r\n` tách headers khỏi content. `Content-Length: 4` chỉ đếm body `Beta`, **không tính request-line, headers hoặc CRLFCRLF**.

**304 và 204 không có response content.** Server lab không gửi `Content-Length` ở hai status này. Lưu ý quy tắc RFC khác nhau: `204` **không được có Content-Length**, còn `304` **có thể** mang Content-Length trong trường hợp đáp ứng quy tắc về độ dài GET tương ứng, nhưng **vẫn không có response content**. Đừng nhầm việc có metadata độ dài với việc server thực sự chuyển body 304.

### 19.1. HEAD cũng không có response content

Thử:

```bash
curl --http1.1 --head \
  'http://127.0.0.1:8098/notes/1'
```

Lab trả status `200` và metadata như ETag, Content-Type, Cache-Control nhưng **không có body**. Với conditional HEAD:

```bash
curl --http1.1 --head \
  -H 'If-None-Match: "note-1-v1"' \
  'http://127.0.0.1:8098/notes/1'
```

Nếu current tag là v1, response là **304**, cũng không có content. Nếu bạn đã cập nhật v2, kết quả có thể là **200** metadata của v2. Không dùng `curl -X HEAD` như cách thay thế tùy tiện cho `--head`, vì việc ép method token không luôn đặt curl vào chế độ đọc response HEAD đúng cách.

### 19.2. Chunked và kết nối persistent

Với HTTP/1.1, framing có thể dựa trên `Content-Length`, `Transfer-Encoding: chunked` hoặc các quy tắc đặc biệt theo status/method. **Sender không được gửi Content-Length trong message có Transfer-Encoding**. HTTP/1.1 parser phải phân biệt ranh giới để tránh incomplete responses và request smuggling.

Kết nối TCP có thể được **tái sử dụng** qua nhiều HTTP exchanges. Một response `304` không có body không có nghĩa client phải đóng connection; framing theo status giúp xác định message đã kết thúc.

## 20. HTTP/2 và HTTP/3: không đổi ngữ nghĩa ETag/304/412

| Thành phần | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| Request | `GET /notes/1 HTTP/1.1` + `Host` | `:method`, `:scheme`, `:authority`, `:path` | Pseudo-headers tương tự |
| Response status | `HTTP/1.1 304 Not Modified` | `:status: 304` | `:status: 304` |
| Request validators | `If-None-Match` / `If-Match` header lines | HTTP fields trong HEADERS blocks | HTTP fields trong HEADERS blocks |
| Response ETag | HTTP field line | HTTP field | HTTP field |
| Representation body | HTTP/1.1 content framing | DATA frames/streams, HPACK cho headers | QUIC streams, QPACK cho headers |
| Kết nối | TCP | TCP | QUIC |
| Quy tắc strong/weak comparison | RFC 9110 | **Giữ nguyên** | **Giữ nguyên** |
| 304 có response content? | **Không** | **Không** | **Không** |

**Đừng coi DevTools hiển thị `ETag: "..."` trong HTTP/2 là một raw HTTP/1.1 header line trên wire**. HTTP/2/3 dùng frames và compressed header blocks; ứng dụng vẫn nhìn thấy fields cùng ngữ nghĩa HTTP.

## 21. Bảo mật và độ tin cậy của ETag

- **ETag không phải cơ chế xác thực/ủy quyền.** Client có ETag đúng chưa chắc được quyền sửa tài nguyên; production API vẫn cần authentication và authorization.
- **ETag có thể trở thành tracking identifier** nếu server gắn giá trị ổn định riêng cho từng user và cache/chia sẻ không được thiết kế phù hợp. Đừng dùng validator làm định danh người dùng bí mật.
- **Private responses và Vary:** Nếu representation tùy thuộc session, ngôn ngữ hoặc content encoding, validator/cache phải gắn đúng selected representation. Shared cache không được tùy tiện phục vụ nội dung cá nhân cho user khác.
- **Không chuyển tiếp credentials bừa bãi khi redirect**. Nếu một request PUT được redirect sang origin khác, client phải xét chính sách body replay và việc giữ `Authorization`/cookie.
- **Không cập nhật sau 412 bằng cách bỏ precondition**. Điều đó vô hiệu hóa bảo vệ chống lost update.
- **Không giữ lock toàn bộ thời gian phản hồi trên production** như server demo. Khi dùng DB, dùng transaction/compare-and-set nguyên tử và xử lý race trong môi trường nhiều node.
- **Không suy 304 có body** rồi parse dữ liệu rỗng thành một representation mới; dùng stored representation phù hợp.
- **Không log token hoặc nội dung nhạy cảm cùng ETag** vào báo cáo học tập. Chỉ dùng test data và localhost.

## 22. Bảng worksheet: tự ghi lại chuỗi trạng thái

Để kết quả xác định, **restart server** và thực hiện các bước theo thứ tự sau, không gửi PUT từ client khác xen vào:

| # | Request | Request conditional header | Status dự kiến | Body response | State và current ETag sau bước |
| --- | --- | --- | --- | --- | --- |
| 1 | GET /notes/1 | Không có | **200** | `Alpha`, 5 byte | Alpha / v1 |
| 2 | GET /notes/1 | `If-None-Match: "note-1-v1"` | **304** | **Không có** | Alpha / v1 |
| 3 | GET /notes/1 | `If-None-Match: W/"note-1-v1"` | **304** | **Không có** | Alpha / v1 |
| 4 | GET /notes/1 | `If-None-Match: "note-1-v0"` | **200** | `Alpha` | Alpha / v1 |
| 5 | PUT /notes/1, `Beta` | Không có If-Match | **428** | JSON lỗi | Alpha / v1 |
| 6 | PUT /notes/1, `Beta` | `If-Match: "note-1-v1"` | **204** | **Không có** | Beta / v2 |
| 7 | GET /notes/1 | Không có | **200** | `Beta`, 4 byte | Beta / v2 |
| 8 | GET /notes/1 | `If-None-Match: "note-1-v1"` | **200** | `Beta` | Beta / v2 |
| 9 | GET /notes/1 | `If-None-Match: "note-1-v2"` | **304** | **Không có** | Beta / v2 |
| 10 | PUT /notes/1, `Gamma` | `If-Match: "note-1-v1"` | **412** | JSON lỗi | Beta / v2 |
| 11 | PUT /notes/1, `Gamma` | `If-Match: W/"note-1-v2"` | **412** | JSON lỗi | Beta / v2 |
| 12 | GET /notes/1 | Không có | **200** | `Beta` | Beta / v2 |

**Lưu ý:** Bảng là **kỳ vọng của lab**, không phải số đo của bạn. Các field như `Date` hay thứ tự header tùy runtime. Ghi các giá trị quan sát, kể cả khi khác mẫu vì server đã chạy từ trước hoặc request khác xen vào.

### 22.1. Mẫu bảng trace để nộp

| Trường cần ghi | Giá trị thực từ curl/Java |
| --- | --- |
| Request method và URI | … |
| `If-None-Match` hoặc `If-Match` | … / không có |
| Request `Content-Type` | … / không có |
| Request body UTF-8 bytes | … |
| Response status | … |
| Response `ETag` | … / không có |
| Response `Cache-Control` | … |
| Response `Content-Length` | … / không có |
| Response body bytes | … |
| Stored representation phía client (nếu có) | … |
| State thực của origin sau request | … |
| Bằng chứng từ công cụ | `curl -v` / Java / logs |
| Có xung đột đồng thời không? | … |

### 22.2. Bốn câu hỏi bắt buộc trong báo cáo

1. Vì sao request số 2 không nhận body `Alpha` mà request số 4 lại nhận?
2. Vì sao request số 5 nhận 428, nhưng request số 10/11 nhận 412?
3. Vì sao ETag v1 **không còn hợp lệ để PUT** sau khi A cập nhật thành v2?
4. Vì sao không được dùng `If-Match: *` thay cho một strong ETag cụ thể nếu mục tiêu là chống lost update?

## 23. Bảng lỗi thường gặp khi thực nghiệm

| Dấu hiệu | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| GET trả v2 ngay đầu bài | Server đã có PUT trước đó | Restart server nếu muốn v1/Alpha |
| 304 nhưng không thấy text | **Đúng:** 304 không có body | Dùng stored representation, đừng parse body 304 |
| 304 xuất hiện dù gửi `W/"..."` | **Đúng:** If-None-Match dùng weak comparison | Phân biệt với If-Match |
| PUT với weak tag bị 412 | **Đúng:** If-Match dùng strong comparison | GET lấy strong validator |
| PUT thiếu If-Match nhận 428 | Chính sách API đòi precondition | Gửi strong ETag cụ thể |
| PUT stale nhận 412 | Bản client cũ, có update xen vào | GET lại, merge hoặc xử lý xung đột |
| If-Match `*` cập nhật được dù tag đã đổi | Wildcard chỉ kiểm tra tồn tại | Dùng strong ETag để khóa phiên bản |
| PUT cùng text Beta không đổi ETag | Lab chỉ tăng version khi content bytes thay đổi | Không suy mọi PUT phải tạo ETag mới |
| PUT không có ETag trong 204 | Lab cố ý không cấp validator ở successful PUT response | GET lại để lấy current ETag |
| Response 204 rỗng bị coi lỗi parse JSON | 204 không có content | Không gọi JSON parser khi body không tồn tại |
| `Content-Length` không bằng số ký tự Việt | UTF-8 có ký tự multibyte | Đếm `getBytes(UTF_8).length` |
| `Cache-Control: no-cache` bị hiểu là cấm lưu | Nhầm với no-store | Revalidate trước khi tái dùng stored response |
| Curl nhận 304 nhưng không hiển thị bản cache | Curl command độc lập không giữ representation được lưu | Dùng browser cache hoặc client store riêng |
| ETag khác giữa gzip và identity | Selected representation data khác | Kiểm tra Content-Encoding, Vary |
| GET nhận 400 khi gửi danh sách nhiều ETags | Lab chỉ hỗ trợ một tag hoặc `*` | Dùng demo đơn tag; production phải parse chuẩn |
| PUT trả 415 | Content-Type không là text/plain theo lab | Gửi đúng media type và content |
| PUT trả 413 | Body vượt 1024 byte | Giảm body demo |
| Body đã bị cập nhật dù client timeout | Response mất sau khi server đã ghi | GET lại, không retry mù quáng |
| Connection refused | Server chưa lắng nghe/sai port | Kiểm tra listener; **không bịa HTTP 503** |
| Proxy trả 412/428 khác origin | Conditional policy tại server/gateway khác nhau | Đọc logs, headers, ownership của response |
| HTTP/2 DevTools không có raw HTTP/1.1 start-line | H2 truyền HEADERS/DATA frames | Đọc protocol, không suy raw bytes từ UI |

## 24. Bài tập tự luyện

### Bài 1 — ETag được phát trong response nào?

Một GET trả `200 OK`, body `Alpha` và `ETag: "note-1-v1"`. ETag là request header hay response header? Client có được tự tính ra nội dung Alpha từ ETag không?

### Bài 2 — Conditional GET cơ bản

Client giữ body `Alpha` và ETag v1. Nó gửi `If-None-Match: "note-1-v1"` khi current tag vẫn v1. Status nào phù hợp? Response mới có body `Alpha` không?

### Bài 3 — Không có cached body

Một client chưa từng lưu representation, nhưng tự gửi `If-None-Match` và nhận 304. Có đủ dữ liệu để hiển thị nội dung của tài nguyên chỉ từ 304 không?

### Bài 4 — Strong và weak comparison

Current ETag là `"note-1-v2"`. So sánh kết quả của `If-None-Match: W/"note-1-v2"` trên GET với `If-Match: W/"note-1-v2"` trên PUT.

### Bài 5 — 304 sau khi tài nguyên thay đổi

Tài nguyên đã chuyển từ v1 sang v2. Conditional GET với `If-None-Match: "note-1-v1"` trả 200 hay 304? Còn với `If-None-Match: "note-1-v2"`?

### Bài 6 — 428

Lab yêu cầu mọi PUT có `If-Match`. Client gửi PUT Beta với Content-Type đúng nhưng thiếu header. Status nào? Đây có phải “ETag không khớp” không?

### Bài 7 — 204

Client PUT Beta với strong `If-Match: "note-1-v1"` khi tag hiện tại là v1. Trong lab trả status nào? Có content hay Content-Length không?

### Bài 8 — 412

Sau khi A PUT Beta thành công, client B vẫn dùng tag v1 để PUT Gamma. Server phải xử lý ra sao nếu dùng strong comparison?

### Bài 9 — Lost update

Nếu server kiểm tra tag trước, thả lock, rồi mới ghi trong một thao tác khác, hai client có thể cùng qua kiểm tra và gây ra vấn đề gì?

### Bài 10 — PUT và idempotency

Vì PUT idempotent, có thể bỏ `If-Match` trong mọi ứng dụng nhiều người dùng và vẫn không có lost update không?

### Bài 11 — If-Match wildcard

Current representation tồn tại. `If-Match: *` có thể cho phép PUT trong lab. Điều đó có chứng minh client đã đọc đúng phiên bản hiện tại không?

### Bài 12 — If-None-Match wildcard

Giải thích sự khác nhau giữa `GET + If-None-Match: *` khi tài nguyên tồn tại và ý định `PUT + If-None-Match: *` để tạo nếu chưa tồn tại trong một API khác.

### Bài 13 — Unsafe method + If-None-Match

Client gửi PUT vừa có strong `If-Match` khớp, vừa có `If-None-Match` cũng khớp current ETag. Server trả 304 hay 412? Vì sao?

### Bài 14 — Status 409 hay 412?

Một request PUT có ETag stale, đồng thời business rule cũng có thể xung đột. Status nào gắn trực tiếp với việc HTTP precondition không thỏa? 409 thích hợp cho loại vấn đề nào?

### Bài 15 — Content-Length Unicode

Body PUT là `Cà phê` UTF-8, không thêm newline. Độ dài body bao nhiêu byte, vì sao không thể dùng số ký tự hiển thị?

### Bài 16 — HEAD

HEAD có `If-None-Match` khớp với current representation. Response có thể là 304 không? Có được gửi representation body không?

### Bài 17 — Cache-Control: private, no-cache

Một client nói: “`no-cache` cấm browser lưu body nên ETag vô dụng”. Nhận định đó đúng hay sai?

### Bài 18 — 304 và 204

Cả hai status đều không có response content. Chúng có cùng ngữ nghĩa không? Có được gửi `Content-Length` trong `304` hoặc `204` theo cùng một quy tắc không?

### Bài 19 — Content negotiation

Cùng URI có bản JSON và bản HTML hoặc bản gzip và identity với bytes khác nhau. Có được tùy tiện dùng một **strong ETag giống nhau** cho tất cả để client cache/If-Match không?

### Bài 20 — Mất response

Client PUT Beta với If-Match v1; kết nối đứt trước khi nhận status. Retry cùng điều kiện nhận 412. Có thể kết luận lần đầu chắc chắn không ghi thành công không? Cần làm gì?

### Bài 21 — If-Match trên DELETE

Một API thực hỗ trợ DELETE có `If-Match`. Vì sao một client muốn xóa chỉ đúng phiên bản đã xem lại nên gửi strong validator? Status nào thường phản ánh stale precondition?

### Bài 22 — Quy tắc server lab

Lab chỉ hỗ trợ một ETag trong mỗi conditional field và trả 400 nếu gửi danh sách. Điều đó có nghĩa danh sách ETag là bất hợp lệ theo HTTP chuẩn không?

### Bài 23 — Không có ETag

Một API không phát ETag nào cho resource. Client có được tự chế `"note-1-v1"` và dùng `If-Match` không? Có lựa chọn bảo vệ ghi nào khác?

### Bài 24 — HTTP/2

DevTools báo response qua `h2`, status 304 và header ETag. Bạn có thể kết luận wire chứa nguyên văn `HTTP/1.1 304 Not Modified\r\n` không? Ngữ nghĩa 304 có đổi không?

### Bài 25 — Case study hai client

Hãy dùng hai terminal A/B cùng GET Alpha/v1; A PUT Beta/v1 nhận 204; B PUT Gamma/v1 nhận 412. Lập bảng state sau mỗi bước và giải thích vì sao Gamma không được ghi.

### Bài 26 — Thực nghiệm đầy đủ

Chạy server mới và tự thu ít nhất **bảy traces**:

1. GET 200 ban đầu.
2. GET + If-None-Match v1 → 304.
3. PUT thiếu If-Match → 428.
4. PUT If-Match v1 → 204.
5. GET 200 bản mới v2.
6. PUT stale If-Match v1 → 412.
7. GET + If-None-Match v2 → 304.

Ghi method, request target, ETag condition, response status, body bytes, trạng thái origin và nguồn bằng chứng.

## 25. Đáp án và giải thích

**Bài 1.** `ETag` là **response validator header field** trong ví dụ. Client không giải mã được `Alpha` từ `"note-1-v1"`; tag là opaque identifier cho selected representation.

**Bài 2.** **304 Not Modified**, response **không mang Alpha body**. Nếu có cached representation phù hợp, client có thể dùng nó sau khi cập nhật metadata theo quy tắc.

**Bài 3.** **Không.** 304 không chứa representation body mới. Client không có stored representation thì phải GET bản đầy đủ phù hợp thay vì dựng content từ tag.

**Bài 4.** `If-None-Match: W/"note-1-v2"` trên GET **weak-match**, dẫn đến **304** trong lab. `If-Match: W/"note-1-v2"` trên PUT **không strong-match**, dẫn đến **412**.

**Bài 5.** Với current v2, `If-None-Match v1` **không match → 200** có body mới; `If-None-Match v2` **match → 304** không body.

**Bài 6.** **428 Precondition Required** theo policy lab. Header bị thiếu, chưa phải một validator đã gửi nhưng không khớp.

**Bài 7.** **204 No Content**. Không có response content; response 204 **không được gửi Content-Length** theo RFC 9110.

**Bài 8.** Với current v2, stale `If-Match v1` **không thỏa → 412**, server không ghi Gamma. B nên GET lại và quyết định xử lý xung đột.

**Bài 9.** Hai client có thể cùng đọc v1 và cùng qua bước check, sau đó lần ghi sau **ghi đè mất cập nhật trước**. Cần atomic compare-and-set/transaction hoặc đồng bộ tương đương.

**Bài 10.** **Không.** PUT idempotent nói về hiệu ứng lặp **request giống nhau**; hai client ghi **giá trị khác nhau** vẫn có thể tạo lost update nếu không kiểm soát phiên bản.

**Bài 11.** **Không.** Wildcard chỉ đòi current representation **tồn tại**, không chứng minh client biết version. Dùng strong ETag cụ thể khi cần kiểm soát cập nhật đồng thời.

**Bài 12.** GET với `If-None-Match: *` gặp tài nguyên hiện có có thể trả **304**. Trong create-if-absent PUT ở API khác, điều kiện `If-None-Match: *` thành công khi **không có current representation**; nếu đã có thì unsafe update bị từ chối, thường **412**.

**Bài 13.** **412** vì `If-None-Match` khớp làm precondition thất bại cho unsafe method. **304** dành cho GET/HEAD khi điều kiện `If-None-Match` khớp trong ngữ cảnh thích hợp.

**Bài 14.** **412 Precondition Failed** gắn với HTTP conditional precondition không thỏa. **409 Conflict** phù hợp với xung đột trạng thái/tài nguyên mang tính nghiệp vụ không nhất thiết là ETag precondition.

**Bài 15.** `Cà phê` có **8 byte UTF-8**, không phải chỉ 6 ký tự hiển thị; `à` và `ê` mã hóa nhiều byte.

**Bài 16.** **Có**, HEAD conditional có thể nhận **304** khi điều kiện thích hợp; response HEAD **không có content** dù status là 200/304.

**Bài 17.** **Sai.** `no-cache` không cấm lưu, mà yêu cầu **revalidate trước khi tái sử dụng**; `private` ràng buộc shared caches. Khác với `no-store`.

**Bài 18.** **Khác.** 304 là kết quả conditional cache validation, 204 là thao tác thành công không response content. `204` **MUST NOT gửi Content-Length**; `304` có ngoại lệ **có thể gửi Content-Length** theo quy tắc về body tương ứng, nhưng vẫn **không có response content**.

**Bài 19.** **Không được tùy tiện.** Strong ETag phải phản ánh selected representation với độ mạnh đúng; representation bytes khác nhau thường cần strong validators khác nhau. Kiểm tra `Vary` và `Content-Encoding` khi cache/validate.

**Bài 20.** **Không thể kết luận lần đầu chưa thành công.** Có thể origin đã cập nhật Beta/v2 trước khi client mất response. GET lại, kiểm tra body/ETag và đối soát trước khi quyết định retry/merge.

**Bài 21.** Conditional DELETE có strong `If-Match` giúp bảo đảm chỉ xóa khi selected representation vẫn là phiên bản client đã xem. Stale precondition thường nhận **412**; nhưng DELETE cũng cần xác thực/quyền truy cập.

**Bài 22.** **Không.** RFC 9110 cho phép danh sách ETag hợp lệ; lab **cố tình chỉ hỗ trợ single-tag** để học và không đại diện cho parser production.

**Bài 23.** **Không bịa ETag.** Có thể tìm strong validator từ server, dùng version field + atomic compare-and-set theo API contract, hoặc cơ chế điều kiện được origin hỗ trợ. Nếu không có bảo vệ, cần chấp nhận/giảm thiểu rủi ro lost update theo nghiệp vụ.

**Bài 24.** **Không.** HTTP/2 truyền `:status: 304`/headers trong HEADERS frames, không dùng raw HTTP/1.1 status-line. Ngữ nghĩa **304 vẫn không có response content**.

**Bài 25.** A/B cùng giữ Alpha/v1; A PUT Beta với v1 → server Beta/v2 và A nhận 204; B PUT Gamma với v1 → 412, server vẫn Beta/v2. Kiểm tra strong ETag và mutation được đồng bộ để ngăn B ghi đè.

**Bài 26.** Đáp án theo trạng thái server mới: **200, 304, 428, 204, 200, 412, 304**. GET đầu/body Alpha 5 byte, sau PUT/body Beta 4 byte; response 304/204 không content, response 428/412 có JSON lỗi trong lab. Không sao chép kỳ vọng thành số đo nếu trace thực tế khác.

## 26. Rubric tự chấm (100 điểm)

| Tiêu chí | Điểm | Minh chứng |
| --- | ---: | --- |
| Hiểu ETag strong/weak và selected representation | 15 | So sánh If-None-Match/If-Match đúng ngữ nghĩa |
| GET 200 và conditional GET 304 | 20 | Có trace 200 có body/304 không body, stored representation |
| PUT 204, stale PUT 412 và thiếu điều kiện 428 | 20 | Có request body, If-Match, status và kiểm tra trạng thái |
| Hai client và nguyên tử update | 15 | Bảng A/B, giải thích lost update và atomic compare |
| Đọc headers/body/framing chính xác | 10 | Content-Type, Content-Length, Cache-Control, ETag |
| Java/curl thực hành | 10 | Nộp trace hoặc output và nêu giới hạn demo |
| Cache, retry và bảo mật | 5 | 304 metadata, timeout, không lộ secrets |
| Trình bày, nguồn kiểm chứng | 5 | Đáp án, sơ đồ và dữ liệu thực so với giả định |
| **Tổng** | **100** | Không đồng nhất “chạy được” với đã qua QA production |

## 27. Checklist trước khi nộp

- [ ] Đã khởi chạy Java server trên `127.0.0.1:8098` với dữ liệu giả.
- [ ] Đã thử GET ban đầu, ghi strong ETag **bao gồm dấu ngoặc kép**.
- [ ] Đã phân biệt `Content-Type`, `Content-Length`, `ETag` và `Cache-Control`.
- [ ] Đã gửi `GET + If-None-Match` khớp và nhận `304` **không body**.
- [ ] Đã thử weak tag với `If-None-Match` và giải thích weak comparison.
- [ ] Đã thử GET với ETag khác và nhận `200` có representation.
- [ ] Đã thử PUT thiếu `If-Match` và giải thích `428` theo policy lab.
- [ ] Đã PUT với strong ETag đúng và nhận `204` **không body**.
- [ ] Đã GET lại để đọc current ETag mới; không tự tăng tag từ v1 thành v2.
- [ ] Đã thử PUT với stale strong ETag và nhận `412` **không ghi đè**.
- [ ] Đã thử weak `If-Match` và hiểu vì sao **không match**.
- [ ] Đã kiểm tra `If-Match: *` **không** chống lost update theo version.
- [ ] Đã giải thích sự khác nhau giữa `412`, `428`, `409` và `304`.
- [ ] Đã mô phỏng hai client A/B đọc cùng v1 và gửi hai bản ghi khác nhau.
- [ ] Đã xác minh server giữ đúng nội dung sau 412; không chỉ tin status.
- [ ] Đã nêu yêu cầu **atomic compare-and-set** để bảo vệ trong nhiều luồng/nodes.
- [ ] Đã đếm số byte body UTF-8 và phân biệt start-line/headers/CRLFCRLF.
- [ ] Đã biết `304` cần stored representation phù hợp mới tái sử dụng body cũ.
- [ ] Đã biết `no-cache` khác `no-store` và strong ETag gắn selected representation.
- [ ] Đã nêu rủi ro retry sau timeout và cách đọc lại trạng thái.
- [ ] Không gửi dữ liệu riêng tư, token hay credentials thật vào lab.
- [ ] Đã điền worksheet, làm bài tập và tự chấm rubric.

## Ghi nhớ

- **`ETag` là opaque validator của selected representation.** Strong ETag có thể dùng để bảo vệ ghi; weak ETag phù hợp với những loại so sánh yếu như cache revalidation.
- **`If-None-Match` dùng weak comparison.** Conditional GET/HEAD khớp thường nhận **`304 Not Modified` không có body**; không khớp thường nhận `200` với representation hiện tại.
- **`If-Match` dùng strong comparison.** Unsafe update với strong tag khớp có thể được thực hiện; stale tag thường nhận **`412 Precondition Failed`**.
- **`428 Precondition Required`** là khi API yêu cầu điều kiện ghi mà client không gửi; đây là **chính sách**, không phải yêu cầu bắt buộc của mọi PUT.
- **`If-Match: *` chỉ yêu cầu current representation tồn tại**, không xác minh version. Muốn chống lost update, nên dùng **strong ETag cụ thể** hoặc cơ chế nguyên tử tương đương.
- **Server phải kiểm tra validator và cập nhật nhất quán/nguyên tử**, không tách check và write thành race window.
- **`204` và `304` không có response content.** Với 204 không được gửi Content-Length; với 304 có quy tắc riêng về metadata độ dài nhưng vẫn không có body.
- **`Cache-Control: no-cache` không cấm lưu**, mà yêu cầu revalidate trước khi sử dụng stored response; khác `no-store`.
- **PUT idempotent không tự ngăn hai client ghi giá trị khác nhau**; `If-Match` bảo vệ một bản cập nhật dựa trên trạng thái đã đọc.
- Khi timeout hoặc 412, **GET lại/đối soát** trước khi retry; đừng tự bỏ điều kiện để ghi đè.
- HTTP/1.1, HTTP/2 và HTTP/3 dùng framing khác nhau nhưng **giữ ngữ nghĩa của ETag, conditional requests và status codes**.

### Tài liệu chuẩn và tham khảo

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): §8.8 validators (ETag/Last-Modified); §13 conditional requests, strong/weak comparison, If-Match, If-None-Match, precondition precedence; §15 status 200/204/304/412.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): stored responses, revalidation, metadata cập nhật từ 304, Cache-Control và Vary.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): `428 Precondition Required` và `429 Too Many Requests`.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): CRLF, request/response framing, Content-Length và Transfer-Encoding.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): pseudo-headers, HEADERS/DATA frames và streams.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HTTP qua QUIC và QPACK.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): định dạng lỗi API có cấu trúc; lab dùng JSON lỗi đơn giản thay vì triển khai đầy đủ.
- [Java SE 11 — HttpServer](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): HTTP server loopback của bài.
- [Java SE 11 — HttpClient](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html): gửi conditional requests và đọc status/headers/body.
