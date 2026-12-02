# Thực nghiệm 200, 201, 202, 204 và các phản hồi lỗi đầu vào

Một HTTP request hợp lệ không nhất thiết luôn nhận `200 OK`. Khi server tạo một tài nguyên mới, `201 Created` thường truyền đạt rõ ý nghĩa hơn. Khi server **tiếp nhận một tác vụ nhưng chưa hoàn tất**, `202 Accepted` chính xác hơn việc hứa rằng công việc đã xong. Nếu thao tác thành công mà response **không mang content**, `204 No Content` là một lựa chọn phù hợp. Ngược lại, lỗi do dữ liệu đầu vào, media type, trạng thái tài nguyên hoặc method có thể dẫn tới nhiều mã `4xx` khác nhau.

Bài thực hành này thuộc chương **Thực hành tổng hợp**, trong học phần **HTTP request–response fundamentals**. Bạn sẽ **gửi request thật tới một server Java local**, phân tích method/URL/header/body, quan sát `200`, `201`, `202`, `204` và những lỗi có thể tái hiện bằng `curl`, rồi làm lại bằng Java 11+ `HttpClient`. Ngoài việc đọc status, ta còn phân biệt **`Location`, `Retry-After`, `Content-Type`, `Content-Length`, response content, idempotency, cache, redirect, CORS và lỗi transport**.

## 1. Mục tiêu và tiêu chuẩn hoàn thành

Sau bài này, bạn có thể:

1. Giải thích **khác nhau về ngữ nghĩa** giữa `200 OK`, `201 Created`, `202 Accepted` và `204 No Content`, thay vì chỉ ghi nhớ số.
2. Thực hiện chuỗi **POST → 201 → GET → 200 → PUT → 204 → GET → 200** và đọc được trạng thái tài nguyên.
3. Gửi **POST tác vụ → 202**, đọc `Location` của endpoint theo dõi, rồi phân biệt **job đang chờ** với **job đã hoàn tất**.
4. Tạo và phân tích tối thiểu năm tình huống lỗi đầu vào: `400`, `409`, `413`, `415`, `422`; hiểu thêm `404`, `405`, `401`, `403`, `412`, `429`.
5. Đọc đúng request body, response body và response **không có content** (`204`); đếm `Content-Length` theo **byte**.
6. Phân biệt một **HTTP response lỗi thực sự** với DNS/connection/TLS/timeout khi **không có HTTP status**.
7. Nộp bảng trace, sơ đồ tuần tự, kết quả thử nghiệm cùng phần tự kiểm tra có đáp án.

**Kết quả cần nộp:** Một bảng ghi method, target URI, request `Content-Type` và byte body, status, response headers, response body và state trước/sau cho các request; một sơ đồ luồng tạo/cập nhật; một sơ đồ job 202; phần nhận định về ít nhất ba lỗi dữ liệu.

**Lưu ý:** Các status trong lab là **lựa chọn API được thiết kế để minh họa semantics**. Một ứng dụng thật có thể chọn cách xử lý và response hợp lệ khác; hãy đọc **hợp đồng endpoint** và HTTP semantics trước khi kết luận.

## 2. Bốn mã thành công cần phân biệt

| Status | Diễn giải thực tế | Response content | Metadata cần xem |
| --- | --- | --- | --- |
| **`200 OK`** | Request đã thành công; với `GET` thường là representation của tài nguyên | Có thể có; với GET mẫu sẽ có JSON | `Content-Type`, `Content-Length`, cache/validators nếu có |
| **`201 Created`** | Request đã hoàn tất và **tạo một hoặc nhiều tài nguyên mới** | Có thể có body mô tả kết quả hoặc tài nguyên mới | `Location` nếu origin cung cấp URI tài nguyên chính được tạo |
| **`202 Accepted`** | Request **đã được chấp nhận xử lý**, nhưng **chưa hoàn tất**; kết quả cuối có thể thành công hoặc thất bại | Có thể có trạng thái và liên kết theo dõi | Endpoint status monitor (nếu API thiết kế), `Location`, `Retry-After` như gợi ý theo hợp đồng |
| **`204 No Content`** | Request đã thành công nhưng server **không gửi response content** | **Không có** | Metadata phù hợp nếu được gửi, không có `Content-Length` theo RFC |

**Đừng kết luận chỉ từ body:** Một `200 OK` với body dài 0 byte vẫn **khác** một `204 No Content`; `201`/`202` có thể có hoặc không có representation body tùy API. Status là tín hiệu ngữ nghĩa, body là dữ liệu của response khi được phép.

### 2.1. Chọn status bằng câu hỏi đúng

```mermaid
flowchart TD
    A["Origin đã xử lý request hợp lệ?"] --> B{"Có tạo tài nguyên mới và hoàn tất?"}
    B -->|"Có"| C["201 Created"]
    B -->|"Không"| D{"Chỉ mới tiếp nhận, chưa hoàn tất?"}
    D -->|"Có"| E["202 Accepted + mô tả/trang theo dõi"]
    D -->|"Không"| F{"Thành công và không trả response content?"}
    F -->|"Có"| G["204 No Content"]
    F -->|"Không"| H["200 OK hoặc status thành công phù hợp khác"]
```

Đây là **bảng chọn minh họa**, không thay thế toàn bộ HTTP status semantics: còn `206 Partial Content`, `203 Non-Authoritative Information` và các trường hợp đặc biệt khác. Với lỗi đầu vào, status sẽ đi vào nhánh `4xx` (hoặc status khác khi nguyên nhân thực sự nằm nơi khác).

### 2.2. 201 không phải 302, 202 không phải 200 “đã hoàn thành”

- `201 Created` kèm `Location: /records/1` có nghĩa server xác nhận tạo tài nguyên ở URI đó; **không phải lệnh redirect**.
- `202 Accepted` kèm `Location: /jobs/1` trong **lab này** nghĩa là client có một **URL để hỏi trạng thái tác vụ**. Location này là **hợp đồng của API**, không phải quy tắc bắt buộc mọi response `202` phải theo cách đó.
- `204 No Content` xác nhận thao tác thành công nhưng **không chứa JSON mới**; không lấy body rỗng để suy tài nguyên đã bị xóa.

## 3. Bản đồ endpoint lab và trạng thái ban đầu

Máy chủ Java của bài chỉ lắng nghe:

```text
http://127.0.0.1:8096
```

| Method / Target | Mục đích | Status thành công của lab | Khi nào lỗi |
| --- | --- | --- | --- |
| `POST /records` | Tạo record với tiêu đề text từ body | **`201`** + `Location` + JSON | 400/413/415/422/409 |
| `GET /records/{id}` | Đọc representation hiện tại | **`200`** + JSON | 404 nếu chưa có |
| `HEAD /records/{id}` | Đọc metadata như GET, không nhận content | **`200`** không có body | 404 nếu chưa có |
| `PUT /records/{id}` | Thay tiêu đề của record đã tồn tại | **`204`**, không content | 400/413/415/422/404/409 |
| `POST /jobs` | Gửi một job mô phỏng xử lý chậm | **`202`** + `Location` + trạng thái queued | 400/413/415/422 |
| `GET /jobs/{id}` | Đọc tình trạng job | **`200`** + JSON | 404 nếu id không tồn tại |
| Method khác trên route đã biết | Không được endpoint cho phép | — | **`405`** + `Allow` |
| Path không được khai báo | Không tìm thấy | — | **`404`** |

**Request body** của `POST /records`, `PUT /records/{id}` và `POST /jobs` dùng **`text/plain`, mã hóa UTF-8** để dễ quan sát. **Response body**, khi có, dùng **JSON**.

Quy tắc dữ liệu của riêng lab:

- Body phải có ít nhất một ký tự hữu ích, không chỉ khoảng trắng; nếu thiếu → **`400`**.
- Request content tối đa **512 byte**; dài hơn → **`413`**.
- Chỉ chấp nhận `Content-Type: text/plain` hoặc `text/plain; charset=utf-8` (viết hoa/thường tùy chuẩn) → gửi kiểu khác sẽ nhận **`415`**.
- Tiêu đề hợp lệ có **3–40 ký tự** từ nhóm chữ Unicode, chữ số, khoảng trắng, dấu gạch dưới hoặc gạch ngang; định dạng sai quy tắc nghiệp vụ → **`422`**.
- Không cho hai records có cùng tiêu đề (so sánh không phân biệt hoa/thường) → trùng khi tạo/đổi → **`409 Conflict`**.
- `PUT` trong lab **chỉ cập nhật record có sẵn**; URI chưa tồn tại → `404`. HTTP PUT nói chung vẫn có thể được API khác cho phép **tạo tài nguyên** và trả `201`.

**Trạng thái ban đầu:** RAM trống. Sau mỗi lần restart server, id record và id job bắt đầu từ 1. Các ví dụ giả định bạn thực hiện theo thứ tự, không có client khác cùng tạo/cập nhật dữ liệu.

### 3.1. Vì sao dùng text/plain để thử các status?

Java SE 11 có HTTP server đơn giản nhưng **không tích hợp một JSON parser ứng dụng hoàn chỉnh**. Dùng text/plain giúp lab phân biệt rõ:

1. **Cú pháp/encoding/độ dài** ở tầng request;
2. **quy tắc dữ liệu hợp lệ** ở tầng ứng dụng;
3. **xung đột với trạng thái đang có**;
4. **status HTTP đúng nghĩa**.

Không nên giả vờ chỉ kiểm tra `Content-Type: application/json` là đã validate JSON hợp lệ. Nếu xây API JSON thực, phải có JSON parser và schema validation tương ứng.

## 4. Đọc thông điệp HTTP/1.1 của một lượt POST trước khi chạy

Ví dụ tạo record tiêu đề `Alpha`:

```http
POST /records HTTP/1.1
Host: 127.0.0.1:8096
Content-Type: text/plain; charset=utf-8
Accept: application/json
Content-Length: 5

Alpha
```

Giả sử chưa có record trùng tên, server có thể trả:

```http
HTTP/1.1 201 Created
Location: /records/1
Content-Type: application/json; charset=utf-8
Cache-Control: no-store
Content-Length: 24

{"id":1,"title":"Alpha"}
```

Body `Alpha` có **5 byte UTF-8**; JSON response `{"id":1,"title":"Alpha"}` có **24 byte ASCII**. `Content-Length` của request và response độc lập vì chúng tính **hai content khác nhau**.

**Chú ý**:

- Start-line request là method + request target + HTTP version; `Host` là request header.
- `Content-Type` của request **text/plain** khác `Content-Type` của response **application/json**.
- `Accept` nói client **muốn** loại response nào, không phải mô tả request body.
- Dòng trống giữa headers và body biểu diễn **CRLFCRLF** của HTTP/1.1.
- `Cache-Control: no-store` trong lab ngăn lưu response theo quy tắc HTTP caching; nó **không ngăn server dùng RAM để lưu record**.

## 5. Tạo server Java 11+: xử lý đồng bộ và job chưa hoàn tất

Tạo file `HttpStatusPracticeServer.java` trong **thư mục lab của người học**, không phải một file phụ trong repository của lesson này.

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
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;

public class HttpStatusPracticeServer {
    private static final Object LOCK = new Object();
    private static final Map<Integer, String> RECORDS = new HashMap<>();
    private static final Map<Integer, String> JOBS = new HashMap<>();
    private static int nextRecordId = 1;
    private static int nextJobId = 1;
    private static final int MAX_BODY_BYTES = 512;
    private static final ScheduledExecutorService SCHEDULER =
            Executors.newSingleThreadScheduledExecutor();

    static void json(HttpExchange x, int status, String body)
            throws IOException {
        byte[] bytes = body.getBytes(StandardCharsets.UTF_8);
        x.getResponseHeaders().set(
                "Content-Type", "application/json; charset=utf-8");
        x.getResponseHeaders().set("Cache-Control", "no-store");
        x.sendResponseHeaders(status, bytes.length);
        try (OutputStream out = x.getResponseBody()) {
            out.write(bytes);
        }
    }

    static void noBody(HttpExchange x, int status) throws IOException {
        x.getResponseHeaders().set("Cache-Control", "no-store");
        // Không chuyển response content, không tự đặt Content-Length.
        x.sendResponseHeaders(status, -1);
    }

    static void error(HttpExchange x, int status, String code)
            throws IOException {
        // Các mã lỗi do chính server lập trình, chỉ gồm ASCII an toàn.
        json(x, status, "{\"error\":\"" + code + "\"}");
    }

    static void wrongMethod(HttpExchange x, String allow)
            throws IOException {
        x.getResponseHeaders().set("Allow", allow);
        // HEAD không được mang response content, kể cả với status lỗi.
        if ("HEAD".equals(x.getRequestMethod())) noBody(x, 405);
        else error(x, 405, "method_not_allowed");
    }

    static String parseTitle(HttpExchange x) throws IOException {
        String type = x.getRequestHeaders().getFirst("Content-Type");
        boolean accepted = type != null && type.matches(
                "(?i)\\s*text/plain\\s*(;\\s*charset\\s*=\\s*utf-8\\s*)?");
        if (!accepted) {
            error(x, 415, "unsupported_media_type");
            return null;
        }

        // Đọc tối đa limit + 1 để phát hiện body quá lớn.
        byte[] data = x.getRequestBody().readNBytes(MAX_BODY_BYTES + 1);
        if (data.length > MAX_BODY_BYTES) {
            error(x, 413, "content_too_large");
            return null;
        }
        if (data.length == 0) {
            error(x, 400, "missing_body");
            return null;
        }

        String title;
        try {
            title = StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT)
                    .decode(ByteBuffer.wrap(data)).toString().trim();
        } catch (CharacterCodingException malformed) {
            error(x, 400, "invalid_utf8");
            return null;
        }
        if (title.isEmpty()) {
            error(x, 400, "missing_title");
            return null;
        }
        if (!title.matches("[\\p{L}\\p{N} _-]{3,40}")) {
            error(x, 422, "invalid_title");
            return null;
        }
        return title;
    }

    static String representation(int id, String title) {
        // title đã qua regex: không có dấu nháy hoặc backslash.
        return "{\"id\":" + id + ",\"title\":\"" + title + "\"}";
    }

    static boolean duplicateTitle(String title, Integer excludeId) {
        for (Map.Entry<Integer, String> entry : RECORDS.entrySet()) {
            if ((excludeId == null || !excludeId.equals(entry.getKey()))
                    && entry.getValue().equalsIgnoreCase(title)) {
                return true;
            }
        }
        return false;
    }

    static int positiveId(String path, String prefix) {
        try {
            int id = Integer.parseInt(path.substring(prefix.length()));
            return id > 0 ? id : -1;
        } catch (NumberFormatException e) {
            return -1;
        }
    }

    static void route(HttpExchange x) throws IOException {
        String method = x.getRequestMethod();
        String path = x.getRequestURI().getPath();
        System.out.println(method + " " + x.getRequestURI());

        if (path.equals("/records")) {
            if (!method.equals("POST")) {
                wrongMethod(x, "POST");
                return;
            }
            String title = parseTitle(x);
            if (title == null) return; // Error response đã được gửi.

            int id;
            synchronized (LOCK) {
                if (duplicateTitle(title, null)) {
                    id = -1;
                } else {
                    id = nextRecordId++;
                    RECORDS.put(id, title);
                }
            }
            if (id < 0) {
                error(x, 409, "duplicate_title");
                return;
            }
            x.getResponseHeaders().set("Location", "/records/" + id);
            json(x, 201, representation(id, title));
            return;
        }

        if (path.matches("/records/[0-9]+")) {
            int id = positiveId(path, "/records/");
            if (id < 0) {
                error(x, 404, "not_found");
                return;
            }
            if (method.equals("GET") || method.equals("HEAD")) {
                String title;
                synchronized (LOCK) {
                    title = RECORDS.get(id);
                }
                if (title == null) {
                    if (method.equals("HEAD")) noBody(x, 404);
                    else error(x, 404, "not_found");
                } else if (method.equals("HEAD")) {
                    x.getResponseHeaders().set(
                            "Content-Type", "application/json; charset=utf-8");
                    noBody(x, 200);
                } else {
                    json(x, 200, representation(id, title));
                }
                return;
            }
            if (method.equals("PUT")) {
                String title = parseTitle(x);
                if (title == null) return;

                int outcome;
                synchronized (LOCK) {
                    if (!RECORDS.containsKey(id)) {
                        outcome = 404;
                    } else if (duplicateTitle(title, id)) {
                        outcome = 409;
                    } else {
                        RECORDS.put(id, title); // Thay toàn bộ title.
                        outcome = 204;
                    }
                }
                if (outcome == 204) noBody(x, 204);
                else error(x, outcome, outcome == 409
                        ? "duplicate_title" : "not_found");
                return;
            }
            wrongMethod(x, "GET, HEAD, PUT");
            return;
        }

        if (path.equals("/jobs")) {
            if (!method.equals("POST")) {
                wrongMethod(x, "POST");
                return;
            }
            String title = parseTitle(x);
            if (title == null) return;

            int id;
            synchronized (LOCK) {
                id = nextJobId++;
                JOBS.put(id, "queued");
            }

            // Mô phỏng công việc bên ngoài HTTP request, kết thúc sau 3s.
            SCHEDULER.schedule(() -> {
                synchronized (LOCK) {
                    JOBS.put(id, "done");
                }
            }, 3, TimeUnit.SECONDS);

            x.getResponseHeaders().set("Location", "/jobs/" + id);
            // Gợi ý theo hợp đồng lab, không bắt buộc cho mọi 202.
            x.getResponseHeaders().set("Retry-After", "2");
            json(x, 202, "{\"jobId\":" + id + ",\"state\":\"queued\"}");
            return;
        }

        if (path.matches("/jobs/[0-9]+")) {
            if (!method.equals("GET")) {
                wrongMethod(x, "GET");
                return;
            }
            int id = positiveId(path, "/jobs/");
            String state;
            synchronized (LOCK) {
                state = JOBS.get(id);
            }
            if (state == null) error(x, 404, "not_found");
            else json(x, 200,
                    "{\"jobId\":" + id + ",\"state\":\"" + state + "\"}");
            return;
        }

        if (method.equals("HEAD")) noBody(x, 404);
        else error(x, 404, "not_found");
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
                new InetSocketAddress("127.0.0.1", 8096), 0);
        server.setExecutor(Executors.newFixedThreadPool(4));
        server.createContext("/", HttpStatusPracticeServer::handle);
        server.start();
        System.out.println("Listening on http://127.0.0.1:8096");
    }
}
```

### 5.1. Phạm vi của mã mẫu

Server này **không phải ứng dụng production**:

- Records và jobs chỉ lưu **trong RAM**; khởi động lại sẽ mất dữ liệu và reset ID. Bộ thực thi job là **mô phỏng**, luôn chuyển `queued → done` sau khoảng ba giây khi process còn sống; hệ thống thật phải xử lý cả failure/retry/cancel.
- Chỉ có một định dạng request `text/plain; charset=utf-8`, một regex tiêu đề, và response JSON do server tự tạo từ dữ liệu đã lọc; **không dùng đoạn này như JSON parser**.
- Quy tắc `422`/`409`, khả năng PUT tạo, đường dẫn, media type và `Location` là **chính sách API lab**, không phải quy định mọi API phải giống hệt.
- Không có authentication, authorization, durable queue, database transaction, rate limiting, idempotency key, CORS hay full RFC conditional requests.
- Kiểm tra duplicate/update được đồng bộ trong một process, **không phải bảo đảm transaction trên nhiều server**.
- Đọc request body có giới hạn nhưng **không triển khai mọi biện pháp chống DoS/upload độc hại**; chỉ bind tới IPv4 loopback.

**Đừng gửi dữ liệu cá nhân hoặc bí mật vào lab**. Status `200` của một demo không chứng minh một hệ thống thực đã bảo vệ người dùng hay dữ liệu theo yêu cầu production.

### 5.2. Khởi chạy

Trong thư mục của người học có file `HttpStatusPracticeServer.java`:

```bash
javac --add-modules jdk.httpserver HttpStatusPracticeServer.java
java --add-modules jdk.httpserver HttpStatusPracticeServer
```

Để terminal server tiếp tục chạy và dùng một terminal thứ hai cho `curl`. Nếu cổng `8096` bị chiếm, thay cùng số port trong server, URL và ví dụ Java client. Khi muốn lặp lại từ ID 1, **dừng và restart server**.

### 5.3. Chuẩn bị cách quan sát

| Công cụ | Thông tin nhận được | Giới hạn |
| --- | --- | --- |
| `curl -i` | Status line, response headers và response body | Trình bày cho người đọc, không nhất thiết là packet bytes gốc |
| `curl -v` | Thêm request line/headers và thông tin kết nối | Các dấu `>`/`<` chỉ là ký hiệu trace |
| `curl --trace-ascii -` | Thông tin gửi/nhận chi tiết ở cấp công cụ | Không thay cho HTTPS packet decryption hay HTTP/2 raw frames |
| Java `HttpClient` | Status, headers, body và HTTP version | Thư viện xử lý framing, không cung cấp tự động toàn bộ bytes wire |
| DevTools Network | Request/response/timing/protocol ở browser | Có cache, CORS, request phụ và UI có thể diễn giải fields |

Với `http://127.0.0.1:8096`, transport là HTTP plaintext trên TCP loopback, **không có TLS**. URL đã chứa IP nên không cần truy vấn DNS hostname. Kết nối có thể được tái sử dụng; không suy mỗi request mở TCP handshake mới.

## 6. Thực nghiệm 201 Created: POST tạo record

**Khởi động server mới** và gửi:

```bash
curl --http1.1 -i -v \
  -H 'Content-Type: text/plain; charset=utf-8' \
  -H 'Accept: application/json' \
  --data-binary 'Alpha' \
  http://127.0.0.1:8096/records
```

Bạn nên thấy response tương tự:

```http
HTTP/1.1 201 Created
Location: /records/1
Content-Type: application/json; charset=utf-8
Cache-Control: no-store
Content-Length: 24

{"id":1,"title":"Alpha"}
```

**Ý nghĩa:**

- `POST` gửi dữ liệu đến collection `/records`; server chọn ID mới.
- `201` xác nhận **tạo thành công**, không chỉ “đã nhận request”.
- `Location: /records/1` cho biết URI tài nguyên chính được tạo theo hợp đồng API.
- Body JSON phản ánh record vừa được tạo. **`201` không bắt buộc mọi API phải trả body JSON**, nhưng lab này có.
- `Location` trong `201` không phải `301`/`302`; client không tự theo một redirect chỉ vì response có Location.

**Đừng gửi lần hai nếu muốn duy trì id=1 không trùng lặp**. Nếu POST `Beta` tiếp theo, server sẽ tạo id=2. Nếu POST `Alpha` lại, lab sẽ trả **409** vì quy tắc unique title; đó là chính sách của lab, không phải POST mặc định idempotent.

### 6.1. Không được suy cứ POST là 201

POST có thể được API dùng để:

- tạo record ngay lập tức → **201**;
- bắt đầu công việc kéo dài → **202**;
- thực hiện thao tác thành công và trả representation → **200**;
- thành công nhưng không cần response content → **204**.

**HTTP method mô tả ý định; status mô tả kết quả thực tế của request tại thời điểm trả lời.** Không lập bảng “POST luôn 201, PUT luôn 204” như một luật tuyệt đối.

## 7. Thực nghiệm 200 OK: GET record đã tạo

Sau khi POST `Alpha` thành công:

```bash
curl --http1.1 -i \
  -H 'Accept: application/json' \
  http://127.0.0.1:8096/records/1
```

Response điển hình:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Content-Length: 24
Cache-Control: no-store

{"id":1,"title":"Alpha"}
```

Đối chiếu:

| Thành phần | Giá trị | Ý nghĩa |
| --- | --- | --- |
| Request method | `GET` | Lấy representation; safe và idempotent |
| Request target | `/records/1` | URI tài nguyên ID 1 |
| Request body | **Không có** | GET này không gửi content |
| Response status | **200** | GET thành công |
| Response Content-Type | `application/json; charset=utf-8` | Body là JSON UTF-8 |
| Body | `{"id":1,"title":"Alpha"}` | **24 byte ASCII** |

Nếu bạn gọi `GET /records/99` khi ID 99 chưa được tạo, lab trả **404 Not Found**, không phải `200` với body `null`. Đây là chính sách endpoint của bài.

## 8. Thực nghiệm 204 No Content: PUT cập nhật record

Thử thay tiêu đề record 1:

```bash
curl --http1.1 -i -X PUT \
  -H 'Content-Type: text/plain; charset=utf-8' \
  --data-binary 'Beta' \
  http://127.0.0.1:8096/records/1
```

Request thô minh họa:

```http
PUT /records/1 HTTP/1.1
Host: 127.0.0.1:8096
Content-Type: text/plain; charset=utf-8
Content-Length: 4

Beta
```

Response:

```http
HTTP/1.1 204 No Content
Cache-Control: no-store

```

**Quan trọng:**

- PUT đã **thay trạng thái record**, nhưng response **không có content**.
- Với `204`, server **không được gửi `Content-Length`**, kể cả `Content-Length: 0`, theo RFC 9110.
- `204` **không** có nghĩa record rỗng hoặc không tồn tại; nó chỉ nói **response không có body**.
- Một API khác có thể trả **200 + representation** khi cập nhật thành công, hoặc **201** nếu PUT được cho phép tạo tài nguyên mới.

Kiểm chứng sau PUT:

```bash
curl --http1.1 -i http://127.0.0.1:8096/records/1
```

Body giờ là:

```json
{"id":1,"title":"Beta"}
```

Body trên có **23 byte ASCII**. Đây là request GET **khác**, nhận `200` để đọc trạng thái mới, không phải JSON body nằm trong response `204` trước đó.

Nếu server trả response GET đầy đủ với body ấy, độ dài content tương ứng là **`Content-Length: 23`**; response `204` trước đó vẫn **không có Content-Length**.

### 8.1. Thử một PUT khác và hiểu idempotency

Nếu gửi **cùng request PUT Beta** thêm lần nữa, trạng thái cuối của record vẫn là **Beta**. HTTP PUT có ngữ nghĩa **idempotent** đối với hiệu ứng dự định. Điều này **không yêu cầu** mọi server trả byte-for-byte cùng status/headers trong mọi tình huống.

Ngược lại, POST tạo tài nguyên không có tính idempotent mặc định. Sau timeout của POST, **đừng retry mù quáng** nếu không có idempotency key/đối soát phù hợp.

## 9. Thực nghiệm 202 Accepted: gửi công việc chưa hoàn tất

Một job mô phỏng có thể mất thời gian, nên endpoint trả **202 Accepted** khi server đã **nhận và xếp tác vụ**, nhưng **chưa hoàn thành**.

```bash
curl --http1.1 -i \
  -H 'Content-Type: text/plain; charset=utf-8' \
  --data-binary 'Generate report' \
  http://127.0.0.1:8096/jobs
```

Với server mới và đây là job đầu tiên, response dự kiến:

```http
HTTP/1.1 202 Accepted
Location: /jobs/1
Retry-After: 2
Content-Type: application/json; charset=utf-8
Cache-Control: no-store
Content-Length: 28

{"jobId":1,"state":"queued"}
```

Ý nghĩa của từng phần:

| Field/status | Điều được xác nhận | Điều **chưa** được bảo đảm |
| --- | --- | --- |
| **202 Accepted** | Origin nhận request cho xử lý tiếp | Job đã hoàn tất thành công |
| `Location: /jobs/1` | **API này** cung cấp endpoint hỏi trạng thái | Trình duyệt phải tự redirect hoặc mọi API bắt buộc có Location |
| `Retry-After: 2` | **Lab gợi ý** chờ khoảng 2 giây trước lần hỏi tiếp | Kết quả chắc chắn sẵn sàng sau đúng 2 giây |
| Body `{"jobId":1,"state":"queued"}` | Một representation của tình trạng lúc trả `202` | Trạng thái mãi mãi là queued hoặc chắc chắn done |

**RFC 9110 mô tả `202` là cố ý không cam kết kết quả cuối cùng.** Công việc về sau có thể thất bại, bị từ chối bởi hệ thống downstream hoặc không bao giờ hoàn tất. Trong lab này, scheduler **mô phỏng luôn chuyển sang done sau khoảng ba giây nếu tiến trình còn chạy**, không phải cam kết của HTTP chuẩn.

### 9.1. Theo dõi job bằng GET

```bash
curl --http1.1 -i http://127.0.0.1:8096/jobs/1
```

Ngay sau POST, response `200` của **GET trạng thái** có thể là:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Content-Length: 28

{"jobId":1,"state":"queued"}
```

Sau một vài giây:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Content-Length: 26

{"jobId":1,"state":"done"}
```

**Vì sao lần GET theo dõi trả 200 dù job lúc đầu nhận 202?** `200` nói **request GET /jobs/1 đã thành công và trả representation của job**, không tự nói job xử lý nghiệp vụ đã thành công. Muốn hiểu nghiệp vụ, client phải đọc trường `state` theo hợp đồng API.

### 9.2. Sơ đồ 202 và polling

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant O as HTTP origin
    participant W as Job worker (mô phỏng)
    C->>O: POST /jobs, body Generate report
    O-->>C: 202 Accepted + Location /jobs/1 + queued
    O->>W: Chuyển việc sang xử lý sau
    C->>O: GET /jobs/1
    O-->>C: 200 OK + state queued
    W-->>O: Cập nhật state done (lab)
    C->>O: GET /jobs/1
    O-->>C: 200 OK + state done
```

**Không thể gửi một HTTP response thứ hai để đổi status của POST ban đầu từ `202` thành `200`** sau khi công việc kết thúc. HTTP exchange ban đầu đã hoàn tất; client tạo **request mới** để nhận trạng thái, hoặc hệ thống phải thiết kế một kênh thông báo riêng.

### 9.3. Polling có trách nhiệm

Tránh gửi vô hạn request mỗi vài mili-giây. Nên thiết kế:

- Khoảng nghỉ ban đầu có ý nghĩa (trong lab là vài giây);
- Giới hạn số lần hỏi và tổng thời gian;
- Backoff khi gặp `429` hoặc `503`, tôn trọng các hướng dẫn thích hợp;
- Cách báo job lỗi, hủy, hết hạn hoặc không tìm thấy;
- Cơ chế xác thực và phân quyền: không để bất kỳ ai đoán ID rồi đọc job của người khác.

`Retry-After` ở response `202` của lab là **gợi ý ứng dụng**, không có nghĩa HTTP tự định nghĩa toàn bộ giao thức polling cho các job.

## 10. Lỗi 400 Bad Request: request thiếu dữ liệu hoặc UTF-8 sai

Trong lab, `POST /records` yêu cầu một body `text/plain` có tiêu đề. Thử gửi POST với body 0 byte:

```bash
curl --http1.1 -i -X POST \
  -H 'Content-Type: text/plain; charset=utf-8' \
  --data-binary '' \
  http://127.0.0.1:8096/records
```

Response thường gặp:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json; charset=utf-8
Cache-Control: no-store

{"error":"missing_body"}
```

Đây là **response đã lược bỏ các field framing**: server Java sẽ tự tính `Content-Length` của JSON body. `{"error":"missing_body"}` dài **24 byte ASCII**.

Nếu body chỉ có khoảng trắng:

```bash
curl --http1.1 -i \
  -H 'Content-Type: text/plain' \
  --data-binary '   ' \
  http://127.0.0.1:8096/records
```

thì parser lab dùng `trim()` và thấy tiêu đề rỗng, trả `400` với `error: missing_title`.

### 10.1. 400 không phải mọi lỗi nghiệp vụ

Trong lab, `400` được dùng cho **body thiếu nội dung được yêu cầu** hoặc **bytes không giải mã được theo UTF-8 nghiêm ngặt**. Không suy rằng mọi input invalid đều phải trả `400`: một API có thể phân biệt **cú pháp** đã hiểu được với **nội dung hợp lệ về cú pháp nhưng không đáp ứng quy tắc nghiệp vụ** và dùng `422`.

**HTTP 400 có ý nghĩa rộng hơn chính sách lab**: origin cũng có thể dùng `400` khi request không thể xử lý do cú pháp malformed, framing invalid hoặc điều kiện phía request khác theo RFC. Điều quan trọng là biết **lỗi nào thực sự xảy ra** thay vì thay thế tất cả bằng một mã chung.

## 11. Lỗi 415 Unsupported Media Type: sai loại request content

Máy chủ yêu cầu một tiêu đề **text/plain**; gửi JSON bytes với `Content-Type: application/json`:

```bash
curl --http1.1 -i \
  -H 'Content-Type: application/json' \
  --data-binary '{"title":"Gamma"}' \
  http://127.0.0.1:8096/records
```

Kết quả của lab:

```http
HTTP/1.1 415 Unsupported Media Type
Content-Type: application/json; charset=utf-8

{"error":"unsupported_media_type"}
```

**Đừng hiểu rằng JSON không phải định dạng HTTP hợp lệ.** JSON là media type hợp lệ, nhưng **endpoint này không chấp nhận JSON ở request body**. Một API JSON thật có thể chấp nhận `application/json` và từ chối `text/plain` — cần đọc hợp đồng API.

### 11.1. Content-Type và Accept khác chiều

| Field | Ví dụ | Nói về |
| --- | --- | --- |
| **Request `Content-Type`** | `text/plain; charset=utf-8` | Loại bytes client gửi lên |
| **Request `Accept`** | `application/json` | Loại response mà client muốn/ưu tiên |
| **Response `Content-Type`** | `application/json; charset=utf-8` | Loại bytes server thật sự trả |

Client gửi `Accept: application/json` **không thể dùng thay** `Content-Type: text/plain`. Nếu endpoint không cung cấp response thuộc loại client chấp nhận, `406 Not Acceptable` có thể liên quan theo semantics/chính sách negotiation; nó **khác** `415` về request body media type.

### 11.2. Charset cũng là một điều khoản của API

Trong lab, client có thể gửi:

```http
Content-Type: text/plain; charset=utf-8
```

hoặc `text/plain` không tham số; lab đều giải mã bytes **UTF-8**. Đặt một charset khác mà vẫn gửi UTF-8 có thể gây hiểu sai dữ liệu. Server đơn giản này chỉ chấp nhận đúng hai dạng đã định nghĩa; **không phải mọi text/plain server trên Internet bắt buộc cùng chính sách charset**.

## 12. Lỗi 422 Unprocessable Content: hiểu được body nhưng sai quy tắc

Body `Hi` là **UTF-8 hợp lệ**, có media type đúng và không vượt quá 512 byte. Tuy nhiên lab yêu cầu tiêu đề dài **3–40 ký tự** và thuộc nhóm ký tự cho phép. Thử:

```bash
curl --http1.1 -i \
  -H 'Content-Type: text/plain; charset=utf-8' \
  --data-binary 'Hi' \
  http://127.0.0.1:8096/records
```

Server trả:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/json; charset=utf-8

{"error":"invalid_title"}
```

**Phân biệt với 400:** Body `Hi` **không malformed**; server biết đó là text và đọc được nội dung. Vấn đề là **quy tắc miền dữ liệu** (quá ngắn). Trong một API có JSON schema, một trường có kiểu/số ký tự không đúng sau khi parse JSON cũng có thể dẫn tới `422` theo chính sách phù hợp.

**Không khẳng định `422` là lựa chọn bắt buộc cho mọi validation error.** Có API chọn `400` cho cả các lỗi validation và giải thích cụ thể bằng problem details; miễn API truyền đạt đúng theo hợp đồng và semantics.

## 13. Lỗi 413 Content Too Large: quá giới hạn byte

Giới hạn server là **512 byte request content**. Trong Bash, tạo 513 chữ `A` giả mà không tạo file:

```bash
printf 'A%.0s' {1..513} | curl --http1.1 -i \
  -H 'Content-Type: text/plain; charset=utf-8' \
  --data-binary @- \
  http://127.0.0.1:8096/records
```

`--data-binary @-` đọc raw bytes từ stdin. Mẫu trên dùng Bash brace expansion `{1..513}`; nếu shell khác, hãy tạo 513 byte ASCII bằng cách tương đương. Không gửi file thật có nội dung riêng tư.

Kết quả mong đợi:

```http
HTTP/1.1 413 Content Too Large
Content-Type: application/json; charset=utf-8

{"error":"content_too_large"}
```

Trong code, `readNBytes(513)` cho phép kiểm tra **một byte vượt mức 512** mà không cố đọc toàn bộ file khổng lồ. Server production cần thêm giới hạn ngay tại reverse proxy, connection/timeouts, số request và memory, không chỉ một phép đọc giới hạn tại handler.

**413 khác 422:** 413 nói request content **quá lớn** để endpoint xử lý theo giới hạn của nó; 422 nói content đã hiểu được nhưng **không đạt quy tắc xử lý**. Một tiêu đề 50 chữ ASCII (nằm dưới 512 byte nhưng trên 40 ký tự) sẽ nhận **422** ở lab, không phải 413.

### 13.1. Đếm bytes không phải đếm ký tự

| Request body text | Ký tự hiển thị | Byte UTF-8 | Lab phản ứng |
| --- | ---: | ---: | --- |
| `Alpha` | 5 | 5 | Hợp lệ nếu chưa trùng |
| `Beta` | 4 | 4 | Hợp lệ |
| `Hi` | 2 | 2 | **422** do quá ngắn |
| `Cà phê` | 6 | **8** | Hợp lệ |
| 513 chữ `A` | 513 | 513 | **413** vì quá giới hạn |

Tiêu đề UTF-8 hợp lệ vẫn phải qua kiểm tra **số ký tự/quy tắc miền**, độc lập với giới hạn **bytes**. Trong Java, hãy dùng `getBytes(StandardCharsets.UTF_8).length` cho kiểm tra độ dài byte; hàm `String.length()` trả **UTF-16 code units**, không phải luôn số Unicode code points.

## 14. Lỗi 409 Conflict: dữ liệu có xung đột với trạng thái hiện tại

Sau khi đã tạo record 1 `Alpha` rồi PUT đổi thành `Beta`, thử tạo một record khác cũng có tiêu đề `Beta`:

```bash
curl --http1.1 -i \
  -H 'Content-Type: text/plain' \
  --data-binary 'Beta' \
  http://127.0.0.1:8096/records
```

Server thấy tiêu đề **đã tồn tại** và trả:

```http
HTTP/1.1 409 Conflict
Content-Type: application/json; charset=utf-8

{"error":"duplicate_title"}
```

**409 khác 422 và 412:**

- **422:** Body đã parse được nhưng tự nó **vi phạm quy tắc xử lý** như tiêu đề quá ngắn ở API lab.
- **409:** Request hợp lệ riêng lẻ nhưng **xung đột với trạng thái tài nguyên hiện tại** (ở đây là title đã có).
- **412 Precondition Failed:** Một HTTP precondition như `If-Match` được đánh giá **không thỏa** theo quy tắc HTTP; đây không phải status thay thế tự động cho mọi duplicate-title business rule.

Nếu bạn chưa PUT `Alpha → Beta` hoặc chưa tạo một record mang tiêu đề `Beta`, request trên **có thể thành công và nhận 201**. Hãy ghi rõ **trạng thái tiền đề** trong báo cáo, không chỉ chép một lệnh curl và mặc định 409.

### 14.1. Tính cạnh tranh trong ứng dụng thật

Trong code lab, kiểm tra unique title và ghi map được thực hiện trong một vùng `synchronized (LOCK)`, nên hai POST song song trong cùng process không thể cùng qua kiểm tra rồi tạo hai record trùng title. Trong production, uniqueness thường cần **unique constraint/database transaction** hoặc một cơ chế nguyên tử tương ứng để chống race condition giữa nhiều node.

**Không** cố gửi lại POST sau 409 mà không đổi dữ liệu hoặc xử lý xung đột; cần kiểm tra bản hiện tại và lựa chọn tên/điều chỉnh thao tác phù hợp.

## 15. 404, 405 và những lỗi không phải do nội dung body

### 15.1. 404 Not Found: URI không tồn tại

```bash
curl --http1.1 -i http://127.0.0.1:8096/records/999
```

Nếu chưa có ID 999, server trả **404** cùng body mô tả lỗi. Tài nguyên mới chỉ có thể được lấy ở URI xác định bởi `Location` sau POST thành công.

Trong lab, `PUT /records/999` với `text/plain` hợp lệ cũng trả **404** vì endpoint **không cho phép PUT tạo**. Tuy nhiên RFC 9110 cho phép một số origin dùng PUT tạo mới và trả **201**, nên không biến chính sách này thành luật phổ quát.

### 15.2. 405 Method Not Allowed: route có nhưng method không được phép

```bash
curl --http1.1 -i -X DELETE \
  http://127.0.0.1:8096/records/1
```

Server lab nhận biết route dạng `/records/{id}` nhưng không hỗ trợ DELETE, nên trả:

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD, PUT
Content-Type: application/json; charset=utf-8

{"error":"method_not_allowed"}
```

**Theo RFC 9110, response `405` phải có `Allow`** để chỉ các methods hiện được hỗ trợ cho target. Lab cũng trả `405` khi thử `GET /records`, kèm `Allow: POST`, hoặc `PUT /jobs`, kèm `Allow: POST`.

**Lưu ý sự khác biệt:** 404 nói không có tài nguyên/không muốn tiết lộ; 405 nói method không được hỗ trợ trên target được nhận diện. Server có quyền dùng 404 để tránh tiết lộ tài nguyên trong một số thiết kế bảo mật, nhưng lab có route cố định để dễ quan sát.

### 15.3. 401, 403, 429, 5xx: không tự gộp thành lỗi validation

| Status | Tình huống điển hình | Điều cần làm |
| --- | --- | --- |
| **401 Unauthorized** | Request thiếu hoặc không có thông tin xác thực hợp lệ khi cần | Kiểm tra challenge/`WWW-Authenticate` và cơ chế xác thực |
| **403 Forbidden** | Origin hiểu request nhưng từ chối cho phép | Kiểm tra quyền và chính sách truy cập |
| **429 Too Many Requests** | Client vượt giới hạn tốc độ theo chính sách | Giảm tốc độ, đọc `Retry-After` nếu có |
| **500 Internal Server Error** | Server gặp lỗi bất ngờ, không xử lý được | Kiểm tra server logs/tracing, không tự coi là input sai |
| **503 Service Unavailable** | Server tạm thời không sẵn sàng, quá tải/bảo trì | Backoff/tôn trọng `Retry-After` nếu có |
| **502 Bad Gateway** | Gateway/proxy nhận response không hợp lệ từ upstream | Phân biệt lỗi ở proxy và origin |
| **504 Gateway Timeout** | Gateway không nhận upstream response kịp | Xem upstream/timing, không tự nói client validation sai |

**Lab không triển khai authentication, quota hay gateway**, nên các status trên được trình bày để nhận diện trong traces thực tế, **không phải hứa rằng lệnh curl lab sẽ tạo được chúng**.

## 16. Đọc bảng so sánh các lỗi có thể tái hiện

| Request hoặc trạng thái ban đầu | HTTP status trong lab | Vì sao? | Gợi ý xử lý |
| --- | --- | --- | --- |
| POST /records, Content-Type đúng, body rỗng | **400** | Thiếu body bắt buộc | Cung cấp tiêu đề |
| POST /records, chỉ khoảng trắng | **400** | Thiếu title sau trim | Cung cấp title hữu ích |
| POST /records, `application/json` | **415** | API chỉ nhận text/plain | Đổi **cả media type lẫn bytes** cho đúng |
| POST /records, title `Hi` | **422** | Tiêu đề không đạt độ dài 3–40 | Sửa dữ liệu theo quy tắc |
| POST /records, body 513 byte | **413** | Vượt giới hạn 512 byte | Giảm kích thước |
| POST /records, title `Beta` khi đã có Beta | **409** | Trùng trạng thái hiện tại | Đọc lại/xử lý xung đột |
| GET /records/999 | **404** | ID không tồn tại | Kiểm tra URI/Location |
| DELETE /records/1 | **405** + Allow | Method không hỗ trợ cho route | Dùng method mà API công bố |
| PUT /records/999, body hợp lệ | **404** | Lab không cho PUT-create | Theo API contract |
| POST /jobs, body hợp lệ | **202** | Job chỉ mới accepted | Theo dõi GET /jobs/{id} |

**Thứ tự kiểm tra trong code lab:** Với request có body, endpoint kiểm tra `Content-Type` trước, sau đó byte limit, body/UTF-8 và quy tắc tiêu đề, cuối cùng trạng thái tài nguyên. Một request có **nhiều vấn đề cùng lúc** có thể nhận **lỗi đầu tiên mà server kiểm tra**. Không suy từ một status rằng các trường khác của request đều hợp lệ.

## 17. Thực hành Java HttpClient: không chỉ xem statusCode()

Tạo file `HttpStatusPracticeClient.java` trong thư mục lab. Chương trình chạy các request chính, **lấy URI từ Location**, đọc response body khi có, và hỏi job có giới hạn số lần.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

public class HttpStatusPracticeClient {
    static HttpResponse<String> send(HttpClient client, String method,
            URI uri, String body, String requestType) throws Exception {
        HttpRequest.Builder builder = HttpRequest.newBuilder(uri)
                .header("Accept", "application/json");
        if (requestType != null) {
            builder.header("Content-Type", requestType);
        }

        HttpRequest.BodyPublisher publisher = body == null
                ? HttpRequest.BodyPublishers.noBody()
                : HttpRequest.BodyPublishers.ofString(
                        body, StandardCharsets.UTF_8);
        HttpRequest request = builder.method(method, publisher).build();
        HttpResponse<String> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        System.out.println(method + " " + uri
                + " -> HTTP " + response.statusCode());
        System.out.println("  Location: " + response.headers()
                .firstValue("Location").orElse("(none)"));
        System.out.println("  Content-Type: " + response.headers()
                .firstValue("Content-Type").orElse("(none)"));
        System.out.println("  Retry-After: " + response.headers()
                .firstValue("Retry-After").orElse("(none)"));
        System.out.println("  Body: [" + response.body() + "]");
        return response;
    }

    public static void main(String[] args) throws Exception {
        URI base = URI.create("http://127.0.0.1:8096/");
        HttpClient client = HttpClient.newBuilder()
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpResponse<String> created = send(
                client, "POST", base.resolve("records"),
                "Alpha", "text/plain; charset=utf-8");
        if (created.statusCode() != 201) {
            throw new IllegalStateException("Expected 201 in fresh lab");
        }
        URI record = base.resolve(created.headers()
                .firstValue("Location").orElseThrow());

        send(client, "GET", record, null, null);
        send(client, "PUT", record, "Beta",
                "text/plain; charset=utf-8");
        send(client, "GET", record, null, null);

        // Sau PUT Beta, tạo Beta lần nữa gây xung đột theo lab.
        send(client, "POST", base.resolve("records"),
                "Beta", "text/plain");
        send(client, "POST", base.resolve("records"),
                "Hi", "text/plain"); // 422
        send(client, "POST", base.resolve("records"),
                "{\"title\":\"Gamma\"}", "application/json"); // 415
        send(client, "POST", base.resolve("records"),
                "", "text/plain"); // 400

        HttpResponse<String> accepted = send(
                client, "POST", base.resolve("jobs"),
                "Generate report", "text/plain");
        if (accepted.statusCode() != 202) {
            throw new IllegalStateException("Expected 202 from lab job");
        }
        URI job = base.resolve(accepted.headers()
                .firstValue("Location").orElseThrow());

        for (int attempt = 1; attempt <= 5; attempt++) {
            Thread.sleep(1000); // Polling giới hạn của bài lab.
            HttpResponse<String> state = send(
                    client, "GET", job, null, null);
            if (state.body().contains("\"state\":\"done\"")) {
                break;
            }
        }
    }
}
```

Chạy khi server còn hoạt động:

```bash
javac HttpStatusPracticeClient.java
java HttpStatusPracticeClient
```

**Phân tích code:**

- `response.statusCode()` phân biệt kết quả HTTP; **đừng kiểm tra body rỗng để đoán status**.
- `firstValue("Location")` giúp client lấy đúng ID mà server chọn, thay vì cố định giả định id=1 trên một server đã có dữ liệu.
- `URI.resolve(...)` tạo URI hợp lệ từ relative Location; nếu Location dẫn tới origin khác trong sản phẩm thật, cần **kiểm soát redirect/upload/authentication** chặt chẽ.
- `HttpRequest.BodyPublishers.ofString(...)` mã hóa request text theo UTF-8; không tự đặt `Content-Length` khi thư viện quản lý body/framing.
- Với `204`, `response.body()` không có content mới; client cần GET nếu muốn xem representation hiện tại.
- Với `202`, code gọi GET status URL tối đa 5 lần; nó **không xác minh một giao thức job chung cho Internet**, và phép kiểm `contains(...)` chỉ phù hợp JSON nhỏ cố định của lab, không thay JSON parser.

**Không chạy nhiều client cùng lúc nếu muốn bảng kết quả xác định.** Mã cố tình giả định POST `Alpha` sẽ thành công. Nếu đã tạo `Alpha` trong server cùng phiên trước đó, request có thể trả `409`; hãy restart server hoặc đổi title cho lần thực hành khác.

## 18. 200 với body, 201 với Location, 202 với status monitor, 204 không body

Hãy đọc bốn thông điệp **đặt cạnh nhau**:

**A. GET đã hoàn thành và trả representation:**

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Content-Length: 24

{"id":1,"title":"Alpha"}
```

**B. POST tạo tài nguyên mới:**

```http
HTTP/1.1 201 Created
Location: /records/1
Content-Type: application/json; charset=utf-8
Content-Length: 24

{"id":1,"title":"Alpha"}
```

**C. POST đã tiếp nhận job nhưng chưa hoàn tất:**

```http
HTTP/1.1 202 Accepted
Location: /jobs/1
Retry-After: 2
Content-Type: application/json; charset=utf-8
Content-Length: 28

{"jobId":1,"state":"queued"}
```

**D. PUT thành công và không trả content:**

```http
HTTP/1.1 204 No Content

```

**Những ví dụ trên là các message tối giản**, nên có thể lược bớt `Date`/`Cache-Control` do runtime tạo hoặc server lab thêm. Độ dài các JSON body lần lượt là **24, 24, 28 byte ASCII**; ví dụ `204` hoàn toàn **không có response content**.

### 18.1. 204 khác 200 Content-Length: 0 và HEAD

| Tình huống | Response status | Content thực sự chuyển | Cần chú ý |
| --- | --- | --- | --- |
| GET trả một representation trống | Có thể `200` | Có thể **0 byte** | Có thể có `Content-Length: 0` |
| PUT thành công, không có body | `204` | **Không có** | **Không gửi Content-Length** trong `204` |
| HEAD lấy metadata | Thường `200` | **Không có** | `Content-Length` nếu có là độ dài content của GET tương ứng theo điều kiện chuẩn |
| GET có điều kiện và không thay đổi | `304` | **Không có** | Dùng stored representation phù hợp, `304` không mang body mới |
| GET toàn bộ record | `200` | JSON body | Đọc `Content-Type`, framing và content thực |

**Không nhầm `204` với `404`:** `204` là **thành công** không trả body; `404` báo target không tìm thấy/không muốn tiết lộ. Cũng không tự suy “không có JSON body” nghĩa là một lỗi.

### 18.2. 202 không biến thành 201 theo thời gian

Khi một POST nhận `202` và sau đó job hoàn tất, không có cơ chế HTTP mặc định nào “đổi” **response cũ** thành `201`. Nếu job tạo một tài nguyên mới, **API cần tự thiết kế** cách trả kết quả trong job representation hoặc một endpoint khác; client không được suy Location của status monitor là URI của tài nguyên cuối cùng.

Nếu job không thành công, GET status resource vẫn có thể trả **`200`** cùng JSON trạng thái `failed` — vì chính request **đọc trạng thái job đã thành công**. Trong lab chỉ có `queued`/`done`, nên `failed` là **kịch bản mở rộng**, không phải giá trị server demo thực sự phát ra.

## 19. Cache, redirect, content negotiation và cách các lớp HTTP liên hệ

### 19.1. Cache-Control: no-store trong tất cả response lab

Lab dùng:

```http
Cache-Control: no-store
```

để hướng dẫn cache **không lưu response** theo các quy tắc HTTP caching. Điều này không tự ngăn origin lưu records/jobs trong RAM, không xóa log và không thay thế bảo mật giao tiếp.

Với một API thực khác, `GET 200` có thể được cache khi đủ điều kiện. Một cache có stored response chứa ETag có thể revalidate bằng `If-None-Match` và nhận `304 Not Modified`, sau đó dùng lại representation phù hợp. **Server lab không triển khai ETag/304**, vì mục tiêu là thực nghiệm bốn status `2xx` và errors đầu vào.

### 19.2. 201 Location khác redirect Location

```http
HTTP/1.1 201 Created
Location: /records/1
```

nghĩa là **xác nhận tạo** tài nguyên, không phải redirect.

Trong khi:

```http
HTTP/1.1 303 See Other
Location: /records/1
```

cho phép user agent **thực hiện request mới** đến đích theo ngữ nghĩa redirect (thường GET hoặc HEAD). `301`, `302`, `303`, `307`, `308` có quy tắc theo redirect khác nhau; với một POST có body, đặc biệt phải chú ý status nào **giữ method/body** và có được gửi dữ liệu đến origin mới không.

### 19.3. Accept không quyết định request Content-Type

```http
POST /records HTTP/1.1
Host: 127.0.0.1:8096
Content-Type: text/plain; charset=utf-8
Accept: application/json
Content-Length: 5

Alpha
```

Request body vẫn là **text/plain**, dù `Accept` nói client mong nhận **JSON**. Server lab luôn trả JSON khi có body, chứ chưa triển khai negotiation động theo `Accept`. Trong hệ thống thật, nếu nhiều selected representations tồn tại, `Vary` giúp cache nhận diện các request fields ảnh hưởng đến lựa chọn stored response.

### 19.4. Không biến lỗi input thành redirect để “thử lại”

Một `422` vì title quá ngắn phải được client sửa **dữ liệu**, không phải tự động chuyển sang một URL khác. Một `409` vì duplicate title cần xử lý **xung đột**. Một `413` cần giảm kích thước/chia upload theo hợp đồng. Redirect chỉ thích hợp khi semantics thực sự yêu cầu client **truy cập một URI khác**.

## 20. HTTP/1.1, HTTP/2 và HTTP/3 giữ nghĩa status

| Thành phần | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| Method và URI | Request-line + `Host` | `:method`, `:scheme`, `:authority`, `:path` | Pseudo-headers tương tự |
| Status | `HTTP/1.1 201 Created` | `:status: 201` | `:status: 201` |
| Request/response headers | Field lines + CRLF | HEADERS blocks, HPACK | HEADERS blocks, QPACK |
| Body | HTTP/1.1 message content | DATA frames trên HTTP/2 streams | DATA frames trên QUIC streams |
| Transport thường gặp | TCP | TCP | QUIC |
| `204` có response content? | **Không** | **Không** | **Không** |
| `202` có bảo đảm công việc hoàn tất? | **Không** | **Không** | **Không** |
| `201` có nghĩa tài nguyên đã tạo? | **Có** | **Có** | **Có** |

Các status và phương thức thuộc **HTTP Semantics (RFC 9110)**, nên không thay nghĩa khi chuyển sang HTTP/2 hoặc HTTP/3. Khác biệt nằm ở **cách mã hóa headers, framing và transport**. HTTP/2/3 **không gửi literal HTTP/1.1 start-line** và **không dùng chunked transfer coding để đóng khung DATA frames**.

### 20.1. CRLF và Content-Length trong HTTP/1.1

Mô tả request PUT ở dạng ký hiệu:

```text
PUT /records/1 HTTP/1.1\r\n
Host: 127.0.0.1:8096\r\n
Content-Type: text/plain; charset=utf-8\r\n
Content-Length: 4\r\n
\r\n
Beta
```

Mỗi `\r\n` tương ứng **CR LF = hai bytes 0D 0A**. Hai lần CRLF liên tiếp kết thúc headers. `Content-Length: 4` chỉ đếm **4 byte `Beta`**, không gồm start-line hay header section. Với body Unicode, số byte UTF-8 có thể lớn hơn số ký tự hiển thị.

Một client HTTP/1.1 còn có thể dùng `Transfer-Encoding: chunked` khi phù hợp. **Sender không được phát đồng thời Content-Length với Transfer-Encoding** trong cùng message. Parser cần tuân thủ RFC 9112 để tránh framing ambiguity. Server lab dùng HTTP stack của JDK và chỉ đọc **request content đã được stack cung cấp**, không tự parse từng chunk size.

### 20.2. Kết nối không thay thế status

- Connection refused trước HTTP response → **không có status** như 400 hay 503.
- TLS handshake thất bại → **không nhất thiết đã có HTTP request** đến origin.
- HTTP/2 stream reset hoặc HTTP/3 QUIC failure → **lỗi framing/transport**, không tự suy response `412`/`500`.
- Response đã có `201` nhưng kết nối đứt trước khi client nhận đủ body → client phải coi trạng thái giao dịch **có thể không chắc chắn**, không mặc định gửi lại POST.

## 21. Worksheet: ghi đúng từng lượt thí nghiệm

Hãy thực hiện lần lượt trên server mới, chỉ có một client:

| Bước | Request | HTTP status dự kiến | Response content? | Trạng thái liên quan sau bước |
| --- | --- | --- | --- | --- |
| 1 | POST /records, body `Alpha` | **201** | JSON id=1 | Record 1 = Alpha |
| 2 | GET /records/1 | **200** | JSON Alpha | Record 1 = Alpha |
| 3 | HEAD /records/1 | **200** | **Không** | Không đổi |
| 4 | PUT /records/1, body `Beta` | **204** | **Không** | Record 1 = Beta |
| 5 | GET /records/1 | **200** | JSON Beta | Record 1 = Beta |
| 6 | POST /records, body `Beta` | **409** | JSON error | Không tạo thêm Beta |
| 7 | POST /records, body rỗng | **400** | JSON error | Không đổi |
| 8 | POST /records, JSON Content-Type | **415** | JSON error | Không đổi |
| 9 | POST /records, body `Hi` | **422** | JSON error | Không đổi |
| 10 | POST /records, 513 byte `A` | **413** | JSON error | Không đổi |
| 11 | GET /records/999 | **404** | JSON error | Không đổi |
| 12 | DELETE /records/1 | **405** + Allow | JSON error | Record vẫn Beta |
| 13 | POST /jobs, body `Generate report` | **202** | JSON queued | Job 1 queued |
| 14 | GET /jobs/1 ngay sau đó | **200** | JSON queued hoặc done | Tùy thời điểm |
| 15 | GET /jobs/1 sau vài giây | **200** | JSON done (nếu server còn chạy) | Job 1 done |

Đây là **bảng kỳ vọng của lab**, không phải nhật ký đã đo. Response status có thể thay đổi nếu bạn đã gửi POST trước đó, đã tạo ID khác hoặc có một client song song.

### 21.1. Mẫu bảng trace cho báo cáo

| Trường | Ghi bằng dữ liệu quan sát |
| --- | --- |
| Method / target URI | … |
| Request Content-Type | … hoặc không có |
| Request body | … và số byte UTF-8 |
| Response status | … |
| Response Content-Type | … hoặc không có |
| Response Content-Length | … hoặc không có |
| Response Location | … hoặc không có |
| Response Retry-After | … hoặc không có |
| Response Allow | … hoặc không có |
| Response body | … hoặc **không có content** |
| State trước/sau | … |
| Nguồn bằng chứng | curl verbose / Java client / server log |
| Ghi chú về giả định | … |

**Không sửa số liệu thực nghiệm để khớp tài liệu**. Nếu thêm một newline vào `--data-binary`, request body bytes khác đi; nếu server restart, ID có thể thay đổi. Ghi lại sự khác biệt và lý do dựa trên trace.

## 22. Bảng chẩn đoán nhanh khi kết quả khác dự kiến

| Hiện tượng | Nguyên nhân cần nghĩ tới | Cách kiểm tra |
| --- | --- | --- |
| POST Alpha trả `409` thay vì 201 | Alpha đã có trong RAM | GET record hiện tại; restart nếu muốn state rỗng |
| POST thiếu body trả `415` | Không gửi Content-Type, server kiểm tra media type trước | Thêm header text/plain để thử đúng nhánh 400 |
| POST JSON trả `415` | Endpoint lab chỉ nhận text/plain | Không chỉ đổi header; gửi text theo hợp đồng |
| Title `Hi` trả `422` | Tiêu đề quá ngắn | Đọc quy tắc 3–40 ký tự |
| 513 chữ A trả `413` | Vượt body limit 512 byte | Đếm bytes từ client, không phải số phần tử JSON |
| POST Beta trả 201 thay vì 409 | Chưa có record tên Beta | Xem state/trình tự PUT trước đó |
| PUT /records/999 trả 404 | Lab không cho PUT-create | Phân biệt giới hạn API và semantics PUT |
| PUT trả 204, client parse JSON lỗi | `204` không có response content | Dựa trên status, đừng parse body |
| Job POST trả 202 rồi GET trạng thái 200 queued | GET status resource thành công, job chưa done | Đọc `state` và polling có giới hạn |
| Job GET ngay lập tức đã done | Lệch thời điểm sau khi job chạy | Không giả định thời gian là tuyệt đối |
| 202 không có Location trên một API khác | Location monitor không bắt buộc trên mọi 202 | Đọc tài liệu API/response representation |
| Browser lỗi CORS còn curl POST thành công | Chính sách trình duyệt khác HTTP stack của curl | Xem Origin/preflight và Access-Control-Allow-* |
| HTTP 405 có Allow nhưng DevTools không thấy | Tool lọc/cách trình bày | Xem response headers hoặc curl -i |
| Connection refused bị hiểu thành 500 | Không có HTTP response | Kiểm tra server/port/listener |
| Java client nhận JSON byte length khác | Unicode/encoding hoặc ID khác | Đếm UTF-8 và đọc body thật |
| Retry POST sau timeout tạo trùng | POST không mặc định idempotent | Đối soát hoặc idempotency key nếu API hỗ trợ |

## 23. Bài tập tự làm theo tình huống

### Bài 1 — Từ method đến status

Một GET thành công trả JSON của tài nguyên đã tồn tại. Status thích hợp thường là 200, 201, 202 hay 204? Vì sao?

### Bài 2 — 201 và Location

Client POST một record mới; origin đã tạo xong và trả `Location: /records/7`. Status nào phù hợp? Đây có phải redirect không?

### Bài 3 — 202 và hoàn tất công việc

Server đã xếp một job để xử lý sau, chưa có kết quả cuối. Nên trả 202 hay 201? Client có được coi job đã done không?

### Bài 4 — GET status resource

Client gọi GET `/jobs/7`, nhận `200 OK` cùng `{"jobId":7,"state":"queued"}`. Vì sao 200 không có nghĩa job đã hoàn tất?

### Bài 5 — 204 và Content-Length

Một PUT thành công trả `204 No Content`. Có được gửi `Content-Length: 0` trong response 204 không? Client có parse JSON body không?

### Bài 6 — So sánh response body

`{"id":1,"title":"Alpha"}` và `{"id":1,"title":"Beta"}` có số byte ASCII lần lượt bằng bao nhiêu?

### Bài 7 — Sai media type

Endpoint chỉ nhận `text/plain` nhưng client gửi `application/json` và body JSON hợp lệ. `415` hay `422` phù hợp với chính sách lab?

### Bài 8 — Body rỗng

Client POST `text/plain` với body rỗng. Lab trả gì? Nếu còn thiếu Content-Type, tại sao có thể trả một mã khác trước?

### Bài 9 — Dữ liệu hợp lệ cú pháp nhưng sai miền

Body `Hi` là UTF-8 hợp lệ nhưng title lab phải có ít nhất ba ký tự. Trong lab, phản hồi nào?

### Bài 10 — Kích thước

Body là 513 byte ASCII trong endpoint giới hạn 512 byte. Status nào? Một title dài 50 ký tự nhưng chỉ 50 byte (dưới limit) thì status nào?

### Bài 11 — Duplicate title

Record 1 đã là `Beta`. Một POST tạo record khác với body `Beta` sẽ gặp tình huống gì? Vì sao không coi đó là lỗi media type?

### Bài 12 — 404 so với 405

Phân biệt `GET /records/999` khi chưa tồn tại và `DELETE /records/1` khi route record chỉ hỗ trợ GET/HEAD/PUT. Response nào phải có `Allow`?

### Bài 13 — PUT có luôn là 204 không?

Một API cho phép PUT tạo tài nguyên tại URI chưa có. Khi thực sự tạo mới thành công, status nào được HTTP semantics kỳ vọng?

### Bài 14 — Idempotency

Hai lần PUT cùng nội dung và hai lần POST tạo record có phải luôn giống nhau về hiệu ứng trạng thái không? Vì sao?

### Bài 15 — Lỗi kết nối

Client không mở được TCP connection tới port 8096; không có HTTP response. Có được ghi “HTTP/1.1 503” vào trace không?

### Bài 16 — 202 và Retry-After

Job được tạo với `202 + Retry-After: 2`. Client có chắc job sẽ done sau đúng 2 giây không? Nên polling thế nào?

### Bài 17 — Cache

Response `200` có `Cache-Control: no-store` trong lab. Điều đó có nghĩa record không được server lưu trong RAM không?

### Bài 18 — Content-Type so với Accept

Client gửi POST body `Alpha` với `Content-Type: text/plain` và `Accept: application/json`. Response `201` có JSON body. Hãy giải thích ba vị trí khác nhau này.

### Bài 19 — HEAD và 204

HEAD /records/1 trả `200` không có response content; PUT /records/1 trả `204` cũng không có content. Hai status có cùng nghĩa không?

### Bài 20 — Case study nhiều lỗi

Một request POST /records **không có Content-Type**, body chứa 600 byte, tiêu đề cũng vi phạm regex. Dựa trên **thứ tự kiểm tra của code lab**, status nào trả trước? Điều đó có chứng minh các lỗi còn lại không tồn tại?

### Bài 21 — Hoàn thành bảng trace

Thực hiện lần lượt POST Alpha, GET, PUT Beta, GET, POST Beta, POST job và GET job. Ghi method, URI, status, response body (nếu có), Location và trạng thái record/job sau mỗi bước.

### Bài 22 — Sơ đồ HTTP/2

DevTools báo protocol `h2`, response có `:status: 202`. Có được kết luận wire bytes chứa literal `HTTP/1.1 202 Accepted\r\n` không? Ngữ nghĩa 202 có thay đổi không?

## 24. Đáp án và giải thích

**Bài 1.** **200 OK**: request GET thành công và trả representation. 201 nói đã tạo, 202 nói chưa hoàn tất và 204 nói không có response content.

**Bài 2.** **201 Created**. `Location` chỉ URI tài nguyên chính mới được tạo trong hợp đồng ví dụ; đây **không phải status redirect 3xx**.

**Bài 3.** **202 Accepted**. Nó chỉ nói origin **đã chấp nhận request cho xử lý**, không cam kết thành công cuối. Client cần cơ chế theo dõi/kết quả do API thiết kế.

**Bài 4.** **200** xác nhận GET status resource thành công. JSON `state=queued` nói **job nghiệp vụ chưa hoàn tất**.

**Bài 5.** **Không.** Response `204` **không được có `Content-Length`** theo RFC 9110 và **không có response content** để parse JSON.

**Bài 6.** `{"id":1,"title":"Alpha"}` dài **24 byte ASCII**; `{"id":1,"title":"Beta"}` dài **23 byte ASCII**.

**Bài 7.** **415 Unsupported Media Type** vì endpoint lab không chấp nhận request body media type JSON. Không suy JSON là media type HTTP không hợp lệ trên toàn hệ thống.

**Bài 8.** Với Content-Type đúng, body 0 byte → **400 Bad Request** (`missing_body`). Nếu thiếu Content-Type, code kiểm tra media type **trước** và trả **415**.

**Bài 9.** **422 Unprocessable Content** vì input text đọc được nhưng không đáp ứng quy tắc title 3–40 ký tự.

**Bài 10.** **413 Content Too Large** khi body 513 byte. Title 50 ký tự/50 byte không vượt 512 byte nhưng vi phạm giới hạn 40 ký tự nên **422**.

**Bài 11.** **409 Conflict** theo quy tắc unique title và trạng thái đã có. Request media type `text/plain` vẫn phù hợp; vấn đề là xung đột dữ liệu.

**Bài 12.** GET ID chưa có → **404 Not Found**. DELETE trên record route không hỗ trợ → **405 Method Not Allowed** kèm `Allow: GET, HEAD, PUT`. Response **405 phải có Allow**.

**Bài 13.** Nếu PUT **tạo tài nguyên mới thành công**, response phù hợp là **201 Created** theo HTTP semantics. Lab chọn không cho PUT tạo, nhưng không đại diện cho mọi API.

**Bài 14.** PUT là **idempotent** về hiệu ứng dự định; lặp PUT cùng representation có thể giữ trạng thái cuối như một lần. POST tạo không mặc định idempotent, nên retry có thể tạo thêm record hoặc gặp lỗi theo chính sách.

**Bài 15.** **Không.** Connection refused là lỗi kết nối khi không có response từ HTTP origin; không bịa status `503`.

**Bài 16.** **Không.** `Retry-After: 2` trong lab là gợi ý thời gian hỏi tiếp. Client nên đặt khoảng nghỉ hợp lý, giới hạn số lần/trần thời gian và backoff khi thích hợp.

**Bài 17.** **Không.** `no-store` điều khiển **HTTP caching**, không cấm origin giữ record/job trong RAM để xử lý nghiệp vụ.

**Bài 18.** Request `Content-Type: text/plain` mô tả body client gửi; request `Accept: application/json` mô tả preference response; response `Content-Type: application/json` mô tả JSON server trả.

**Bài 19.** **Khác.** HEAD 200 là một request lấy metadata theo semantics GET nhưng **không chuyển body**; PUT 204 là thao tác **thành công nhưng server không trả content**.

**Bài 20.** Code lab kiểm tra Content-Type đầu tiên, nên trả **415** trước khi đọc 600 byte/regex. Status 415 **không chứng minh** các lỗi khác không tồn tại.

**Bài 21.** POST Alpha → **201**, record 1 Alpha; GET → **200**, body Alpha; PUT Beta → **204**, record Beta; GET → **200**, body Beta; POST Beta → **409**; POST job → **202**, queued; GET job → **200** kèm queued hoặc done tùy lúc. Các giá trị dựa trên server mới và không có request cạnh tranh.

**Bài 22.** **Không.** HTTP/2 dùng `:status: 202` trong HEADERS frames, không gửi raw status line HTTP/1.1. **Ý nghĩa 202 không thay đổi**.

## 25. Rubric tự chấm (100 điểm)

| Thành phần | Điểm | Minh chứng cần có |
| --- | ---: | --- |
| Phân biệt chính xác `200`/`201`/`202`/`204` | 20 | Bảng semantics, body/Location/job monitor |
| Thực nghiệm 201 → 200 → 204 → 200 | 15 | Có trace và record state đúng |
| Thực nghiệm 202 và polling | 15 | POST 202, Location, GET trạng thái, không khẳng định done sớm |
| Tái hiện lỗi đầu vào | 20 | Ít nhất 400/409/413/415/422 có nguyên nhân |
| Đọc đúng headers/body/framing | 10 | Content-Type, Content-Length, 204 không content |
| Xử lý các status phụ và transport | 10 | 404/405, 401/403/429, timeout và CORS khi liên quan |
| Báo cáo và bảo mật | 10 | Dữ liệu giả, nguồn trace, không bịa giá trị |
| **Tổng** | **100** | Kết quả thực tế có thể khác mẫu nếu state không còn ban đầu |

## 26. Checklist trước khi nộp

- [ ] Đã chạy server local và ghi lại đúng host/port.
- [ ] Đã thử **POST /records → 201 Created**, xác định `Location`.
- [ ] Đã thử **GET → 200 OK**, đọc JSON content và số byte.
- [ ] Đã thử **PUT → 204 No Content**, không tìm body JSON.
- [ ] Đã gửi GET sau PUT để xác minh dữ liệu mới.
- [ ] Đã gửi **POST /jobs → 202 Accepted**, đọc state queued.
- [ ] Đã gọi GET status resource, hiểu `200` không có nghĩa job hoàn tất.
- [ ] Đã phân biệt `201 Location` và redirect 3xx.
- [ ] Đã thử `400` với body rỗng và Content-Type đúng.
- [ ] Đã thử `415` với Content-Type sai.
- [ ] Đã thử `422` với title quá ngắn.
- [ ] Đã thử `413` với hơn 512 byte request content.
- [ ] Đã thử `409` với title trùng sau khi tạo/cập nhật.
- [ ] Đã thử `404` với URI chưa tồn tại và `405` với method sai.
- [ ] Đã đọc `Allow` của `405` và `Retry-After` của job nếu có.
- [ ] Đã phân biệt request Content-Type, request Accept và response Content-Type.
- [ ] Đã phân biệt bytes body với header bytes/CRLFCRLF.
- [ ] Đã ghi những status không tái hiện trong lab là **tham khảo**, không ghi giả thành trace.
- [ ] Không gửi dữ liệu nhạy cảm hoặc thử nghiệm phá hoại trên server thật.
- [ ] Đã điền worksheet, hoàn thành câu hỏi và tự chấm rubric.

## Ghi nhớ

- **200:** request thành công; với GET thường trả representation. **201:** đã **tạo** tài nguyên. **202:** đã **tiếp nhận** nhưng chưa hoàn tất. **204:** thành công **không có response content**.
- **201 Location** mô tả URI tài nguyên chính mới tạo, **không tự redirect**. **202 Location** trong bài là endpoint monitor theo hợp đồng lab, **không bắt buộc cho mọi 202**.
- **202 không bảo đảm job sẽ hoàn tất**. GET status resource có thể trả 200 với `state=queued` hoặc `state=failed` (trong API thực), bởi **GET đọc status thành công** không đồng nghĩa job nghiệp vụ thành công.
- **204 không có body và không được gửi Content-Length**, kể cả Content-Length 0.
- **400** có thể biểu thị request không phù hợp/malformed; **415** sai media type được hỗ trợ; **413** content quá lớn; **422** content đã hiểu nhưng sai quy tắc; **409** xung đột trạng thái hiện tại.
- **404** không tìm thấy target; **405** method không cho phép trên target và cần `Allow`. 401/403 liên quan bảo mật, 429 liên quan quota/tốc độ, 5xx phản ánh vấn đề phía server/gateway.
- **Content-Length đếm byte content**. Với JSON `{"id":1,"title":"Alpha"}` là 24 byte ASCII; `{"id":1,"title":"Beta"}` là 23 byte.
- **Content-Type mô tả content của message**, còn **Accept** diễn tả preference đối với response; hai field này không thay thế nhau.
- HTTP/1.1, HTTP/2 và HTTP/3 **giữ nguyên semantics của status**, dù cách mã hóa fields, framing và transport khác nhau.
- Luôn xét **trạng thái ban đầu, thứ tự request và bằng chứng từ trace**. Khi POST timeout, không được tự kết luận đã hoặc chưa tạo tài nguyên mà chưa đối soát.

### Tài liệu chuẩn

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): §9 methods, §15 status codes, 200/201/202/204, 400/404/405/409/413/415/422, Content-Type/Accept/Location/Retry-After.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): Cache-Control, no-store, stored responses và conditional revalidation.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request-line, status-line, CRLF, Content-Length, Transfer-Encoding và framing.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): pseudo-headers, HEADERS/DATA frames, streams và HPACK.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HTTP semantics qua QUIC, streams và QPACK.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): 428 Precondition Required và 429 Too Many Requests.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): cách biểu diễn thông tin lỗi API có cấu trúc; lab dùng JSON đơn giản để dễ quan sát.
- [Java SE 11 — HttpServer](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): API tạo server HTTP loopback để luyện tập.
- [Java SE 11 — HttpClient](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html): API gửi request, đọc status/headers/body và xử lý policy redirect.
