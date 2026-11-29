# Dữ liệu JSON, null, chuỗi rỗng và nội dung hoàn toàn vắng mặt

Trong giao tiếp HTTP, **“không có dữ liệu”** có nhiều nghĩa. Body không có byte, JSON `null`, JSON string rỗng `""`, JSON object rỗng `{}`, JSON array rỗng `[]` và một property bị thiếu đều có thể dẫn đến màn hình không hiển thị thông tin, nhưng **khác nhau về cú pháp, kiểu dữ liệu và ngữ nghĩa nghiệp vụ**. Nếu client coi response `204 No Content` giống response `200 OK` có body `null`, nó dễ gặp lỗi JSON parser hoặc cập nhật sai dữ liệu.

Bài này thuộc chương **Nội dung và định dạng** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Trong toàn bộ hành trình HTTP request–response qua URL, method, status code, header, body, phiên bản giao thức và kết nối, chúng ta sẽ phân biệt sự hiện diện của **HTTP body**, sự tồn tại của **JSON value**, và sự hiện diện của **property trong object**, sau đó thực hành xử lý với JavaScript, Java và công cụ HTTP. Các ví dụ cũng liên hệ content negotiation, cache, redirect và lỗi truyền tải.

## 1. Ba cấp độ “có hay không có” phải phân biệt

Xét ba câu hỏi độc lập:

1. **HTTP message có phần nội dung không?** Một response `204 No Content` hoặc response cho method `HEAD` không mang body. Ngược lại, một response `200 OK` có thể mang dữ liệu JSON.
2. **Nếu body chứa byte, chúng có tạo thành tài liệu JSON hợp lệ không?** Chữ `null` là một JSON value hợp lệ; zero byte hoặc chỉ whitespace **không tạo ra** JSON value.
3. **Nếu JSON là object, property cần đọc có tồn tại không?** `{}` không có property `nickname`; `{"nickname":null}` có property đó và giá trị của nó là null.

Sơ đồ:

```mermaid
flowchart TD
    A["Nhận HTTP response"] --> B{"Status/method cho phép body?"}
    B -->|Không| C["Không parse JSON: HEAD, 204, 304..."]
    B -->|Có| D{"Có byte nội dung?"}
    D -->|Không| E["Body 0 byte: không phải JSON document"]
    D -->|Có| F["Kiểm tra Content-Type, decoding và JSON parser"]
    F --> G{"Parse JSON thành công?"}
    G -->|Không| H["Báo lỗi cú pháp/encoding/truyền tải"]
    G -->|Có| I["Kiểm tra loại giá trị và schema"]
    I --> J["null, string, object, array, number, boolean"]
```

**Một header `Content-Type: application/json` không thể biến body rỗng thành JSON**. Nó thông báo dạng biểu diễn nội dung, còn dữ liệu vẫn phải tồn tại và tuân thủ cú pháp.

## 2. Bảng đối chiếu những trường hợp dễ bị nhầm

Dưới đây là **body thực tế**, giả sử nội dung đã được truyền đầy đủ và đang dùng UTF-8:

| Body (biểu diễn bằng ký tự) | Byte UTF-8 | JSON hợp lệ? | Giá trị sau parse |
|---|---:|---|---|
| *(không có byte nào)* | 0 | **Không** | Không có JSON value |
| `null` | 4 | Có | Null |
| `""` | 2 | Có | String rỗng |
| `"null"` | 6 | Có | String gồm bốn chữ cái |
| `{}` | 2 | Có | Object không có property |
| `[]` | 2 | Có | Array không có phần tử |
| `0` | 1 | Có | Number 0 |
| `false` | 5 | Có | Boolean false |
| `" "` | 3 | Có | String chứa một dấu cách |
| *(chỉ ba byte dấu cách)* | 3 | **Không** | Không có JSON value |

Lưu ý số byte là cho các đoạn ASCII trong bảng. Dấu nháy kép của JSON **là byte thật trong body** đối với một string, trong khi ký hiệu trình bày Markdown nằm ngoài dữ liệu.

Một tài liệu JSON hợp lệ **không bắt buộc** là object. Top-level `null`, `"abc"`, `12`, `false` hoặc `[]` đều hợp lệ theo cú pháp JSON. Tuy nhiên, một endpoint riêng có thể yêu cầu top-level là object với các field cụ thể; đó là **hợp đồng API**, không phải quy tắc parser JSON toàn cầu.

### Các giá trị không tương đương

```javascript
JSON.parse("null") === null;  // true
JSON.parse('""') === "";      // true
JSON.parse('"null"') === "null"; // true

JSON.parse("");        // SyntaxError
JSON.parse("   ");     // SyntaxError
JSON.parse(" \n null \t"); // null: có value hợp lệ giữa whitespace
```

Whitespace được cho phép trước/sau một JSON value, nhưng **whitespace đơn thuần không phải JSON document**.

## 3. JSON null khác với HTTP body không tồn tại

Một response JSON null có thể trông như sau:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 4

null
```

Bốn byte của body là `6E 75 6C 6C` (hex). Client có thể parse thành JSON null, sau đó quyết định ý nghĩa theo hợp đồng.

Ngược lại:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 0

```

Response này có **body dài 0 byte**. Không tồn tại JSON value để parse. Nếu endpoint hứa trả một tài liệu JSON khi thành công, đây có thể là lỗi triển khai hoặc body bị thiếu. Đừng âm thầm chuyển sang `null` chỉ để parser không báo lỗi.

Request cũng có thể rơi vào tình trạng tương tự:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Length: 0

```

Nếu `POST /orders` yêu cầu JSON tạo đơn, server có thể trả `400 Bad Request` vì thiếu representation hợp lệ. Nhưng một POST endpoint **được thiết kế không cần body** có thể chấp nhận request rỗng. **Method POST không tự bắt buộc phải có JSON body.**

So sánh các request có cùng `Content-Type`:

```http
POST /demo HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Length: 4

null
```

```http
POST /demo HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Length: 2

{}
```

Chúng có **body thực**, nhưng một body mang JSON null còn body kia mang JSON object rỗng. Server có thể từ chối một trong hai theo schema.

### JSON null không phải “tài nguyên HTTP không tồn tại”

JSON `null` là **giá trị dữ liệu**. Nếu request `GET /users/42` nhắm tới tài nguyên không tồn tại, API thường biểu diễn tình trạng đó bằng `404 Not Found`, chứ không mặc nhiên bằng `200 OK` chứa `null`. HTTP không ép tất cả API có cùng lựa chọn, nhưng contract phải nói rõ.

## 4. Chuỗi rỗng, whitespace và string có chữ null

Xét JSON:

```json
{
  "displayName": "",
  "middleName": " ",
  "comment": "null"
}
```

Ba property đều mang **kiểu string**, nhưng khác giá trị:

- `""`: chuỗi có độ dài 0.
- `" "`: chuỗi gồm một dấu cách, độ dài 1; gọi là blank nếu ứng dụng chọn quy tắc trim.
- `"null"`: chuỗi có bốn ký tự `n`, `u`, `l`, `l`; **không phải JSON null**.

```javascript
const data = { displayName: "", middleName: " ", comment: "null" };

console.log(data.displayName.length);       // 0
console.log(data.middleName.length);        // 1
console.log(data.middleName.trim().length); // 0
console.log(data.comment === null);         // false
```

Một hệ thống có thể định nghĩa nickname không được rỗng hoặc chỉ có khoảng trắng. Đó là **validation nghiệp vụ sau bước parse**, không phải hành vi chung của JSON decoder.

JSON string có thể chứa ký tự escape, ví dụ `"\n"` mang **một ký tự xuống dòng** khi parse, dù byte JSON ở dạng văn bản gồm dấu nháy và chuỗi escape. Đừng dùng độ dài string sau parse để suy ra `Content-Length` của body JSON.

## 5. Property thiếu khác property chứa null hay string rỗng

So sánh:

```json
{}
```

```json
{"nickname":null}
```

```json
{"nickname":""}
```

Bảng về **sự hiện diện của property**:

| Input JSON | Có field `nickname`? | Kiểu/giá trị |
|---|---|---|
| `{}` | Không | Không có giá trị nào tại property này |
| `{"nickname":null}` | Có | JSON null |
| `{"nickname":""}` | Có | String rỗng |
| `{"nickname":"An"}` | Có | String `"An"` |

Trong API cập nhật từng phần, field **thiếu** có thể nghĩa là *giữ nguyên*, field **null** có thể nghĩa là *xóa*, và field **rỗng** có thể là giá trị cần lưu hoặc lỗi validation. Những ý nghĩa đó **không đến tự động từ JSON hoặc HTTP**; API phải quy định.

### JavaScript: kiểm tra sự hiện diện trước khi xét giá trị

```javascript
const missing = {};
const explicitNull = { nickname: null };
const emptyString = { nickname: "" };

Object.hasOwn(missing, "nickname");      // false
Object.hasOwn(explicitNull, "nickname"); // true
Object.hasOwn(emptyString, "nickname");  // true

missing.nickname === undefined;      // true
explicitNull.nickname === null;      // true
emptyString.nickname === "";         // true
```

Biểu thức `if (!obj.nickname)` **không thể phân biệt** `undefined`, `null`, `""`, `0` và `false`. Nếu dùng `value || fallback`, các giá trị hợp lệ như `0` và `false` cũng bị thay bằng fallback. Kiểm tra presence, type và value theo thứ tự rõ ràng.

### `undefined` không phải token JSON

```javascript
JSON.stringify({ nickname: undefined }); // "{}"
JSON.stringify({ nickname: null });      // '{"nickname":null}'
JSON.stringify([undefined]);             // "[null]"
JSON.stringify(undefined);               // undefined (không phải JSON text)
```

Đây là bẫy thường gặp: client có property trong object JavaScript nhưng sau `JSON.stringify`, property `undefined` **biến mất khỏi payload JSON**. Server chỉ có thể xử lý **dữ liệu thật sự được gửi**, không thấy trạng thái trong bộ nhớ client.

## 6. Object rỗng và array rỗng vẫn là JSON

`{}` và `[]` đều có hai byte UTF-8 nhưng **khác kiểu**. Một search API có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"items":[],"total":0}
```

Response có representation JSON hợp lệ: danh sách kết quả là array rỗng, tổng số kết quả là 0. Client có đủ thông tin để render “Không có kết quả” và kiểm tra cấu trúc.

Một response khác:

```http
HTTP/1.1 204 No Content
```

lại **không trả JSON document**. Nếu API cần thống nhất schema với `items`, `total` hoặc metadata phân trang, `200` kèm `{"items":[]}` thường rõ nghĩa hơn. Nếu một thao tác thành công nhưng không cần trả dữ liệu, `204` có thể hợp lý.

Không có luật HTTP bắt buộc array rỗng phải được chuyển thành `204`, hoặc API chỉ được dùng `200` khi có phần tử. Đây là quyết định thiết kế hợp đồng dựa trên mục đích endpoint.

## 7. Những status và method không mang response body

Những trường hợp sau phải được **nhận diện trước khi parse**:

| Trường hợp | Có response body? | Cách đọc đúng |
|---|---|---|
| `204 No Content` | **Không** | Thao tác thành công, không JSON.parse |
| `205 Reset Content` | **Không có content** | Xử lý ngữ nghĩa reset view của client |
| `304 Not Modified` | **Không** | Xử lý conditional request/cache |
| Response cho `HEAD` | **Không** | Chỉ đọc status/headers, không parse body |
| `200 OK` với 0 byte | Có thể có body rỗng | Không phải JSON null |
| `200 OK` với chữ `null` | Có | JSON null hợp lệ nếu media type là JSON |

### `204 No Content` sau cập nhật hoặc xóa

```http
DELETE /users/42 HTTP/1.1
Host: api.example.test
Accept: application/json
```

Response:

```http
HTTP/1.1 204 No Content
```

Client nên xử lý thành công theo status; **không nên gọi `response.json()` để mong nhận `{}` hay `null`**. Response `204` có thể kèm metadata, nhưng không có message content.

### `304 Not Modified` và cache

```http
GET /products/42 HTTP/1.1
Host: api.example.test
If-None-Match: "v7"
Accept: application/json
```

Server có thể trả:

```http
HTTP/1.1 304 Not Modified
ETag: "v7"
Cache-Control: max-age=60
```

`304` không có body. Nó báo kết quả kiểm tra điều kiện cache, **không nói tài nguyên có JSON null**. Client/cache có thể tái sử dụng representation được lưu theo quy tắc caching. Nếu cùng URL có cả HTML và JSON tùy `Accept`, `Vary: Accept` giúp cache quản lý đúng biến thể.

### `HEAD` có header nhưng không gửi byte body

Một response `HEAD /products/42` có thể trả `200 OK` và `Content-Type: application/json`. `Content-Length` nếu có có thể mô tả số byte response `GET` tương ứng sẽ gửi; response HEAD **vẫn không chứa body**.

**Kết luận kiểm tra:** `Content-Type` có mặt không bảo đảm có content; `Content-Length` trên HEAD cũng không nói client đã nhận số byte đó.

## 8. Phân biệt content, framing và byte thật

Khi nhận một response HTTP, thông tin độ dài có thể gây nhầm:

- `Content-Type: application/json`: khai báo media type của representation.
- `Content-Length: 0`: trong trường hợp thông thường có content, nó cho biết độ dài body bằng 0 byte; **không tạo ra giá trị JSON null**.
- **Không có `Content-Length`**: không đủ kết luận rằng body vắng mặt; HTTP còn có cách đóng khung và kết thúc nội dung khác.
- `Content-Encoding: gzip`: mô tả content coding; parser JSON phải xử lý byte **sau khi giải content coding**.
- `Content-Language: vi`: ngôn ngữ tự nhiên; không phải media type, charset hay giá trị null.

HTTP/1.1 có thể dùng `Transfer-Encoding: chunked`. Ví dụ minh họa một response mang **JSON null** dưới dạng một chunk dài 4 byte:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Transfer-Encoding: chunked

4
null
0

```

Ví dụ trình bày xuống dòng đơn; thông điệp HTTP/1.1 thực dùng CRLF theo cú pháp. Chunk `4` mang bốn byte `null`; chunk `0` kết thúc body. Nếu chỉ có chunk kết thúc mà không có byte dữ liệu, **body không chứa JSON value**.

Trong HTTP/2 và HTTP/3, thông điệp được truyền bằng frame riêng, không dùng chunked transfer coding của HTTP/1.1. Quy tắc **0 byte ≠ JSON null** vẫn không thay đổi.

Khi server tuyên bố JSON nhưng kết nối bị đứt giữa chừng, parser có thể báo lỗi do JSON **bị cắt**, ví dụ thiếu dấu ngoặc đóng. Hãy phân biệt lỗi truyền tải với tình trạng server cố tình gửi body rỗng hoặc JSON sai cú pháp.

## 9. Cập nhật từng phần: `null` có thể mang nghĩa khác nhau

Một trong những lỗi tích hợp khó phát hiện nhất là client và server hiểu khác nhau về JSON `null` khi cập nhật dữ liệu.

Giả sử hồ sơ đang lưu:

```json
{
  "id": 42,
  "nickname": "An",
  "city": "Hà Nội"
}
```

Ba payload khác nhau:

```json
{}
```

```json
{"nickname":null}
```

```json
{"nickname":""}
```

Nếu chỉ khai báo `Content-Type: application/json`, cả ba đều là JSON hợp lệ; **không có semantics cập nhật chung** bắt buộc cho các field này. Một API tự định nghĩa có thể coi chúng lần lượt là không thay đổi, xóa nickname và đặt nickname thành string rỗng. API khác có thể coi null hay string rỗng là lỗi.

### JSON Merge Patch

Khi request dùng `application/merge-patch+json` theo RFC 7396, member với giá trị `null` trong patch object có ý nghĩa **xóa member tương ứng** khỏi object đích:

```http
PATCH /profiles/42 HTTP/1.1
Host: api.example.test
Content-Type: application/merge-patch+json

{"nickname":null}
```

Nếu target có `nickname`, kết quả áp dụng merge patch có thể là:

```json
{"id":42,"city":"Hà Nội"}
```

Ngược lại, patch `{"nickname":""}` đặt nickname thành string rỗng, còn patch `{}` không sửa member nào của target object trong trường hợp này.

Merge Patch **không phù hợp với mọi nghiệp vụ muốn lưu JSON null như một giá trị thực**; trong object patch, null có ngữ nghĩa xóa.

### JSON Patch

Với `application/json-patch+json` (RFC 6902), thao tác xóa được diễn đạt bằng một operation rõ ràng:

```http
PATCH /profiles/42 HTTP/1.1
Host: api.example.test
Content-Type: application/json-patch+json

[{"op":"remove","path":"/nickname"}]
```

Nếu hợp đồng cho phép nickname nhận null, một operation khác có thể thay giá trị bằng null:

```json
[{"op":"replace","path":"/nickname","value":null}]
```

**Cùng dùng cú pháp JSON nhưng khác semantics.** Server phải chọn parser và bộ quy tắc phù hợp media type; không dùng logic của Merge Patch cho JSON Patch hoặc cho `application/json` thường.

## 10. JavaScript: đọc response mà không nhầm body rỗng

Một lỗi phổ biến:

```javascript
const response = await fetch("/api/profiles/42", {
  method: "DELETE"
});

const data = await response.json();
// Nếu server trả 204 No Content, bước này có thể ném SyntaxError.
```

`response.json()` đọc body và parse JSON; nó không biến `204` thành một object `{}`. Cần kiểm tra trạng thái trước khi gọi.

Ví dụ bộ đọc JSON theo **hợp đồng mẫu**: response có content khi thành công phải dùng `application/json`, nhưng một số status không có body:

```javascript
async function readJsonResponse(response, requestMethod = "GET") {
  if (
    requestMethod.toUpperCase() === "HEAD" ||
    response.status === 204 ||
    response.status === 205 ||
    response.status === 304
  ) {
    return { kind: "no-content" };
  }

  const contentType = response.headers.get("content-type") ?? "";
  const mediaType = contentType.split(";", 1)[0].trim().toLowerCase();

  if (mediaType !== "application/json") {
    throw new Error("Unexpected Content-Type: " + contentType);
  }

  // Response body là stream chỉ đọc một lần.
  const bodyText = await response.text();

  if (bodyText === "") {
    throw new Error("Empty body: expected JSON document");
  }

  return { kind: "json", value: JSON.parse(bodyText) };
}
```

Cách dùng:

```javascript
const response = await fetch("/api/profiles/42", {
  headers: { Accept: "application/json" }
});

if (!response.ok) {
  throw new Error("HTTP " + response.status);
}

const result = await readJsonResponse(response, "GET");

if (result.kind === "no-content") {
  console.log("Response không có content");
} else if (result.value === null) {
  console.log("JSON document mang giá trị null");
} else if (result.value === "") {
  console.log("JSON document mang string rỗng");
} else {
  console.log("Giá trị JSON:", result.value);
}
```

Hàm trên minh họa **một chính sách đọc JSON**, không phải parser HTTP phổ quát. Một API còn có thể trả `application/problem+json` khi lỗi hoặc subtype có hậu tố `+json`; client cần đọc theo hợp đồng từng loại response.

Đừng đặt `JSON.parse` trong `try/catch` rồi luôn trả `null` khi có exception. Cách đó khiến **body 0 byte**, **JSON sai cú pháp**, **body bị cắt** và **HTML lỗi của proxy** đều bị che thành một trạng thái như nhau.

### Kiểm tra byte nếu cần chẩn đoán chính xác

`response.text()` chuyển byte body thành string; trong khi đó `response.arrayBuffer()` giúp xác định số byte body mà Fetch cung cấp:

```javascript
const response = await fetch("/api/sample");
const bytes = await response.arrayBuffer();

console.log(bytes.byteLength); // Số byte body đã được Fetch cung cấp
```

Một response body chỉ gồm ba byte dấu cách có `byteLength === 3`, khác response body 0 byte. Tuy nhiên Fetch hoặc trình duyệt có thể đã tự giải nén `gzip` trước khi trả byte cho ứng dụng; khi điều tra byte thật trên đường truyền, cần dùng công cụ network phù hợp.

## 11. Java và Jackson: kiểm tra presence, null và text rỗng

Một DTO Java chỉ có trường `String nickname` có thể **không còn phân biệt** JSON field vắng mặt với field đã gửi null, tùy quy tắc mapper. Khi hợp đồng cần phân biệt, có thể đọc cây JSON bằng Jackson:

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

public class JsonPresenceExample {
    public static void main(String[] args) throws Exception {
        ObjectMapper mapper = new ObjectMapper();

        JsonNode absent = mapper.readTree("{}");
        JsonNode nullField =
            mapper.readTree("{\"nickname\":null}");
        JsonNode emptyField =
            mapper.readTree("{\"nickname\":\"\"}");

        System.out.println(absent.has("nickname"));    // false
        System.out.println(nullField.has("nickname")); // true
        System.out.println(emptyField.has("nickname"));// true

        System.out.println(absent.get("nickname") == null); // true
        System.out.println(nullField.get("nickname").isNull()); // true
        System.out.println(emptyField.get("nickname").isTextual()); // true
        System.out.println(emptyField.get("nickname")
            .textValue().isEmpty()); // true
    }
}
```

Ở đây `get("nickname")` trên object không có property trả **Java null**, còn JSON null được biểu diễn bằng node có `isNull()` là true. String rỗng là node kiểu text với `textValue().isEmpty()` là true. Jackson là thư viện ngoài JDK, cần dependency Jackson Databind tương thích.

### Java HttpClient: kiểm tra byte trước khi map JSON

Ví dụ Java 17+ dưới đây minh họa cách đọc một endpoint **trả `200` với JSON body hoặc `204` khi không có content**:

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.Locale;

public class JsonHttpExample {
    public static void main(String[] args) throws Exception {
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.example.test/api/sample"))
            .header("Accept", "application/json")
            .GET()
            .build();

        HttpClient client = HttpClient.newHttpClient();
        HttpResponse<byte[]> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofByteArray()
        );

        if (response.statusCode() == 204) {
            System.out.println("No Content: không parse JSON");
            return;
        }

        if (response.statusCode() != 200) {
            throw new IllegalStateException(
                "Unexpected status: " + response.statusCode()
            );
        }

        byte[] bytes = response.body();
        if (bytes.length == 0) {
            throw new IllegalStateException(
                "Expected JSON but response body is empty"
            );
        }

        String contentType = response.headers()
            .firstValue("Content-Type").orElse("");
        String mediaType = contentType.split(";", 2)[0]
            .trim().toLowerCase(Locale.ROOT);

        if (!mediaType.equals("application/json")) {
            throw new IllegalStateException(
                "Unexpected Content-Type: " + contentType
            );
        }

        JsonNode root = new ObjectMapper().readTree(bytes);
        if (root == null) {
            throw new IllegalStateException("No JSON value parsed");
        }

        if (root.isNull()) {
            System.out.println("Giá trị JSON null");
        } else if (root.isTextual() && root.textValue().isEmpty()) {
            System.out.println("JSON string rỗng");
        } else {
            System.out.println("JSON type: " + root.getNodeType());
        }
    }
}
```

Code cần có Jackson Databind và một endpoint thật khi chạy; `api.example.test` chỉ minh họa. Trong hệ thống production, bổ sung timeout, giới hạn byte, xử lý `Content-Encoding` khi cần, kiểm tra response lỗi theo media type riêng và kiểm soát các trường hợp truyền bị gián đoạn. `BodyHandlers.ofByteArray()` chỉ nên dùng khi body đủ nhỏ để nạp vào bộ nhớ.

**Việc deserialization thành công không đồng nghĩa field hợp lệ.** JSON `{"quantity":0}`, `{"quantity":null}` và `{}` có thể đều được một DTO Java có primitive `int quantity` biểu diễn bằng 0 tùy cấu hình; validation theo hợp đồng vẫn bắt buộc.

## 12. So sánh JSON với biểu mẫu: chuỗi rỗng không tự tạo null

Dữ liệu biểu mẫu `application/x-www-form-urlencoded` khác JSON về kiểu giá trị:

```http
POST /profiles HTTP/1.1
Host: api.example.test
Content-Type: application/x-www-form-urlencoded

nickname=
```

Đây là một cặp tên–giá trị có giá trị **chuỗi rỗng** theo quy tắc form. Nó không tự tương đương với JSON `{"nickname":null}`.

Tương tự:

- `nickname=` trong form: tên có mặt với giá trị text rỗng.
- Không có cặp `nickname`: tên không xuất hiện.
- `nickname=null` trong form: giá trị text gồm bốn chữ cái `null`.
- `{"nickname":null}` trong JSON: giá trị null theo cú pháp JSON.

Khi một framework ánh xạ form hoặc JSON vào cùng DTO, các bước chuyển kiểu có thể làm mất sự khác biệt. Chỉ nên thống nhất chúng nếu **hợp đồng API thật sự quy định như vậy**.

Với `multipart/form-data`, một part text rỗng, một part file có 0 byte và một trường không xuất hiện cũng là ba trạng thái khác nhau. Header `Content-Type` của toàn request là multipart, còn từng part có metadata và byte riêng.

## 13. Mã lỗi, cache, redirect và các tình huống dễ nhầm

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| `SyntaxError: Unexpected end of JSON input` | Body 0 byte, chỉ whitespace hoặc JSON bị cắt | Kiểm tra status, byte body, framing và dữ liệu thực |
| `400 Bad Request` khi POST JSON | Body sai cú pháp, thiếu document hoặc lỗi yêu cầu đầu vào | Đọc `Content-Type`, raw body và hợp đồng |
| `422 Unprocessable Content` | JSON hợp lệ nhưng không đáp ứng điều kiện xử lý của endpoint | Kiểm tra schema và quy tắc nghiệp vụ |
| `415 Unsupported Media Type` | Server không hỗ trợ media type/content coding của request | Xem `Content-Type` request và byte thực |
| `406 Not Acceptable` | Server chọn từ chối vì không thể cung cấp representation phù hợp `Accept` | Kiểm tra content negotiation |
| Parse lỗi sau `204` | Client cố parse body không tồn tại | Xử lý `204` trước parser |
| Response `304` có body rỗng | Cache validation; response không chứa representation mới | Dùng validator/representation cache theo quy tắc |
| JSON parser thấy dấu `<` đầu body | Response là HTML của redirect/login/proxy | Xem status, URL cuối, `Content-Type` và body |
| JavaScript bỏ mất field | `JSON.stringify` loại property có `undefined` | Xem payload thô đã gửi |
| Field null làm xóa dữ liệu | Áp dụng Merge Patch hoặc logic xóa theo hợp đồng | Kiểm tra media type `PATCH` và quy tắc cập nhật |

### Status code không quyết định JSON value

Ví dụ `200 OK` và body `null` là JSON null hợp lệ. `204 No Content` **không có JSON value**. Một response lỗi `400` hoặc `422` có thể sử dụng `application/problem+json` để gửi thông tin lỗi có cấu trúc; body lỗi của reverse proxy có thể là `text/html`.

Do đó không chỉ hỏi “HTTP có thành công không?”, mà phải hỏi tiếp **“Có body không, body theo media type gì, parse được kiểu nào?”**.

### Sai lầm khi debug redirect

Client gửi `Accept: application/json` tới `/api/me` nhưng bị chuyển sang trang đăng nhập. Nếu HTTP client tự theo redirect, response cuối có thể là HTML `200 OK` dù URL ban đầu là API. Chỉ gọi JSON parser rồi nhận lỗi không giúp phát hiện nguyên nhân. Hãy quan sát **chuỗi status 3xx, `Location`, URL cuối, `Content-Type` và nội dung response thực tế**.

### Sai lầm khi debug kết nối

Một response được công bố `application/json` nhưng truyền thiếu byte vì kết nối bị reset có thể gây lỗi “Unexpected end” giống body rỗng. Hãy kiểm tra các tín hiệu body bị cắt, Content-Length/framing, timeout và log upstream. Không tự đổi lỗi truyền tải thành giá trị `null` để tránh tạo dữ liệu sai.

## 14. Thực hành bằng curl: gửi ba loại body khác nhau

Các lệnh sau dùng Bash quoting; khi chạy bằng PowerShell cần điều chỉnh trích dẫn. `api.example.test` là host minh họa, không phải dịch vụ thực tế.

### Trường hợp A: body là JSON null

```bash
curl -i 'https://api.example.test/demo' \
  -H 'Content-Type: application/json' \
  --data-binary 'null'
```

Body chứa bốn byte `null`.

### Trường hợp B: body là JSON string rỗng

```bash
curl -i 'https://api.example.test/demo' \
  -H 'Content-Type: application/json' \
  --data-binary '""'
```

Body chứa hai dấu nháy kép. Sau parse, nhận string rỗng.

### Trường hợp C: body là object rỗng

```bash
curl -i 'https://api.example.test/demo' \
  -H 'Content-Type: application/json' \
  --data-binary '{}'
```

Body chứa hai byte `{}`, một object hợp lệ không có property.

### Trường hợp D: không gửi byte nội dung

```bash
curl -i 'https://api.example.test/demo' \
  -H 'Content-Type: application/json' \
  --data-binary ''
```

Body dài 0 byte. Dù header vẫn công bố JSON, đó **không phải** một JSON document. Endpoint có thể chấp nhận hoặc từ chối theo hợp đồng.

### Đọc response thực tế

Dùng `curl -i` để xem response headers và body ở mức text. Với trình duyệt, mở **Developer Tools → Network** rồi xem Method, Status, Request/Response Headers, Payload và Response. Chú ý một số công cụ tự giải nén/format JSON và có thể không hiển thị chính xác raw bytes; khi cần chẩn đoán độ dài, sử dụng công cụ byte capture hoặc log an toàn.

## 15. Thiết kế hợp đồng API sao cho không mơ hồ

Một tài liệu API nói “trường này có thể bỏ trống” vẫn chưa đủ. Nên định nghĩa rõ:

1. Field **có được vắng mặt** không?
2. Field **có được JSON null** không?
3. String **có được rỗng hoặc chỉ chứa whitespace** không?
4. Với GET danh sách không có kết quả, server trả **`[]`, `{"items":[]}`, `null` hay `204`**?
5. Với POST/PATCH, **request body hoàn toàn vắng mặt** có hợp lệ không?
6. Với PATCH, media type nào định nghĩa **null có nghĩa xóa, đặt null hay lỗi**?
7. Response nào không có body: `204`, `304`, `HEAD`, hay quy tắc riêng?
8. Khi lỗi cú pháp/schema/validation, server trả **status và media type** nào?

Ví dụ một hợp đồng cập nhật nickname (chỉ minh họa, **không phải luật của mọi API**):

| Request JSON | Xử lý được công bố |
|---|---|
| `{}` | Không đổi nickname |
| `{"nickname":"An"}` | Đặt nickname thành `An` |
| `{"nickname":""}` | Từ chối vì nickname không được rỗng |
| `{"nickname":null}` | Xóa nickname nếu hợp đồng định nghĩa như vậy |
| Body 0 byte | `400 Bad Request` vì thiếu JSON document |
| JSON sai cú pháp | `400 Bad Request` |

Không được mặc định bảng này cho `application/merge-patch+json` nếu nó mâu thuẫn semantics RFC 7396. Công bố media type và validation một cách nhất quán giúp client phân biệt mọi trạng thái.

### An toàn và toàn vẹn dữ liệu

- **Không chấp nhận field nhạy cảm** chỉ vì JSON parse được. Các trường như `role`, `ownerId` hoặc `isAdmin` cần authorization và quy tắc cập nhật riêng.
- **Không tự chuẩn hóa tất cả null/rỗng/missing** thành một giá trị; có thể xóa hoặc ghi đè dữ liệu ngoài ý muốn.
- **Giới hạn kích thước, độ sâu, số phần tử** của JSON để tránh parser bị tiêu tốn tài nguyên.
- **Không log raw body nhạy cảm** khi debug request–response. Chỉ ghi thông tin đủ để phân biệt lỗi, với chính sách bảo vệ dữ liệu phù hợp.
- Với JSON object có **property trùng tên**, các parser có thể chọn giá trị khác nhau; không thiết kế logic dựa vào payload mơ hồ hoặc tùy tiện chọn lần đầu/lần cuối.

## 16. Tự kiểm tra kiến thức

**Câu 1.** `HTTP/1.1 200 OK` với `Content-Type: application/json` và body 0 byte có tương đương body `null` không?

**Đáp án:** Không. JSON null là bốn byte `null`. Body 0 byte không chứa JSON value; nếu endpoint yêu cầu JSON document, đây là lỗi hợp đồng hoặc truyền tải cần điều tra.

**Câu 2.** `{}` và `{"nickname":null}` có cùng cấu trúc không?

**Đáp án:** Không. Object đầu không có field `nickname`; object sau có field đó với giá trị JSON null.

**Câu 3.** `{"nickname":""}` có nghĩa là nickname không được gửi?

**Đáp án:** Không. Property có mặt với string độ dài 0. Server quyết định cho phép, từ chối hoặc chuẩn hóa theo contract.

**Câu 4.** `JSON.parse("")` và `JSON.parse("null")` có cùng kết quả không?

**Đáp án:** Không. Lệnh đầu báo `SyntaxError`; lệnh sau trả JavaScript `null`.

**Câu 5.** Response `204 No Content` sau DELETE có cần body JSON `{}` không?

**Đáp án:** Không. `204` không có response content. Client xử lý thành công theo status và metadata phù hợp.

**Câu 6.** `HEAD` trả `Content-Type: application/json`, `Content-Length: 150`. Có thể đọc 150 byte JSON từ response không?

**Đáp án:** Không. Response HEAD không gửi body; header có thể mô tả response GET tương ứng.

**Câu 7.** JSON Merge Patch `{"nickname":null}` áp dụng lên object có nickname sẽ làm gì?

**Đáp án:** Xóa member nickname theo semantics Merge Patch trong trường hợp target object. Không tự áp dụng quy tắc đó cho mọi request `application/json`.

**Câu 8.** `JSON.stringify({nickname:undefined})` có tạo `{"nickname":null}` không?

**Đáp án:** Không. Property bị loại khỏi JSON object, kết quả là `{}`.

**Câu 9.** `{"active":false,"count":0}` có phải hai field “không có dữ liệu” không?

**Đáp án:** Không. `false` và `0` đều là giá trị JSON có ý nghĩa. Dùng kiểm tra truthy để kết luận missing có thể làm hỏng chúng.

**Câu 10.** Vì sao `304 Not Modified` không được JSON.parse trực tiếp trên body?

**Đáp án:** `304` không có message body; nó phục vụ conditional request và cache. Client dùng representation cache khi hợp lệ theo HTTP caching.

## Ghi nhớ

- **Body 0 byte** khác **JSON `null`**, **string rỗng `""`**, **object rỗng `{}`**, **array rỗng `[]`** và **property vắng mặt**.
- **`Content-Type` mô tả định dạng**, không tạo body. Cần xem cả **method và status**: `204`, `304`, `205` và response `HEAD` không mang content để JSON parser đọc.
- JSON parser giải cú pháp; **API contract** quyết định null, missing, empty string và empty list có ý nghĩa nghiệp vụ gì.
- Với PATCH, xem **media type**: JSON Merge Patch và JSON Patch xử lý null/xóa theo quy tắc khác nhau.
- Khi gặp lỗi parse JSON, cần điều tra **byte thực tế, Content-Type, Content-Encoding, redirect, cache và trạng thái truyền tải**. Không biến mọi lỗi thành null.

### Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics: Content-Type, HEAD, 204/205/304, status và representation](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 9111 — HTTP Caching: conditional requests và 304](https://www.rfc-editor.org/rfc/rfc9111.html)
- [RFC 8259 — JSON Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259.html)
- [RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396.html)
- [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902.html)
- [MDN — Response.json()](https://developer.mozilla.org/en-US/docs/Web/API/Response/json)
- [MDN — JSON.parse()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/JSON/parse)
- [MDN — JSON.stringify()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/JSON/stringify)
- [Jackson Databind documentation](https://github.com/FasterXML/jackson-databind)
