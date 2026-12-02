# Content-Length: độ dài theo byte và giới hạn khi tính từ chuỗi ký tự

## 1. Vấn đề: cùng một nội dung, vì sao số ký tự khác số byte?

Một client gửi JSON tới API:

```http
POST /v1/products HTTP/1.1
Host: api.shop.example
Content-Type: application/json
Content-Length: 22

{"name":"Sổ tay A5"}
```

Khi đọc đoạn body `{"name":"Sổ tay A5"}`, người học có thể thấy **20 ký tự** rồi hỏi: “Tại sao `Content-Length` lại bằng **22**?”. Câu trả lời: **HTTP quan tâm số byte (octet) của content được truyền, không đếm ký tự mà người dùng nhìn thấy.** Chữ `ổ` chiếm 3 byte trong UTF-8, trong khi nhiều ký tự ASCII chỉ chiếm 1 byte.

Số `22` chỉ đúng khi **body chính xác là chuỗi JSON trên, được mã hóa UTF-8, không nén, không thêm newline cuối và không thêm byte khác**. Dòng xuống hàng trong phần trình bày Markdown không được mặc nhiên hiểu là một byte thuộc body thực trên đường truyền.

> **Nguyên tắc nền tảng:** hãy **tạo chính xác chuỗi byte sẽ gửi trước**, rồi mới xác định độ dài. Đừng suy `Content-Length` trực tiếp từ số ký tự hiển thị, `String.length()` của Java, `string.length` của JavaScript hay kích thước đối tượng dữ liệu trước khi serialize.

Bài này thuộc chương **Truyền nội dung** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Trọng tâm của module là hành trình request–response qua URL, method, status, header, body, phiên bản HTTP và kết nối; `Content-Length` chính là một mắt xích giúp bên nhận biết body **đã đủ byte để hoàn thành thông điệp** hay chưa.

### Kết quả cần đạt

Sau bài học, bạn có thể:

1. Nói rõ `Content-Length` đếm cái gì và **không** đếm cái gì.
2. Tính đúng số byte UTF-8 cho các chuỗi có dấu tiếng Việt, emoji và JSON.
3. Giải thích vì sao Java `String.length()` và JavaScript `string.length` có thể đánh lừa người viết HTTP client.
4. Phân biệt độ dài **body sau serialization/encoding** với độ dài **content sau compression**.
5. Đọc đúng `Content-Length` trong HTTP/1.1, HTTP/2, HTTP/3 và các response đặc biệt như `HEAD`/`304`.
6. Nhận ra lỗi body bị cắt cụt, sai độ dài, framing mâu thuẫn và cách xử lý an toàn.
7. Để HTTP library quản lý framing, chỉ tự tính byte khi có mục đích hợp lệ như kiểm thử hay giới hạn tải lên.

## 2. `Content-Length` đang mô tả độ dài của cái gì?

`Content-Length` là một **HTTP field** cung cấp thông tin về độ dài content, theo đơn vị **octet (byte)**, được biểu diễn bằng **số nguyên thập phân không âm**. Trong một HTTP/1.1 message thông thường không bị quy tắc ưu tiên khác chi phối, bên nhận có thể dùng giá trị đó để xác định **cần đọc thêm bao nhiêu byte sau header section**.

Xét hai message:

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Content-Type: application/json
Content-Length: 27

{"sku":"P-42","quantity":2}
```

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Content-Length: 5

hello
```

Body JSON `{"sku":"P-42","quantity":2}` có đúng **27 byte UTF-8** vì toàn bộ ký tự trong body đều thuộc ASCII. Body `hello` đúng **5 byte**.

**Các byte không nằm trong số đếm này:**

- Request line hoặc status line.
- Các dòng header và dòng trống tách header khỏi body.
- Kích thước của TCP header, TLS record, QUIC packet hoặc HTTP/2 frame.
- Các byte phụ dùng riêng cho **chunked transfer coding** của HTTP/1.1, nếu cơ chế đó đang được sử dụng.

**Các byte được tính:** toàn bộ **content bytes** của message theo representation/content coding thực được gửi. Nếu có nén `Content-Encoding: gzip`, byte sau nén là nội dung content đang được truyền; không đếm chuỗi JSON gốc chưa nén.

### Một phép đếm phải có điều kiện rõ ràng

Khi thấy `Content-Length: 22`, đừng chỉ hỏi “JSON có bao nhiêu ký tự?” mà phải hỏi:

1. Đã serialize thành JSON hay mới là object trong bộ nhớ?
2. JSON dùng UTF-8, hay có biến thể mã hóa được hợp đồng cho phép?
3. Serializer có escape Unicode thành chuỗi ASCII như `\u1ed5` không?
4. Có thêm dấu xuống dòng `\n` hoặc khoảng trắng ở cuối không?
5. Body có được nén hoặc biến đổi bởi một lớp khác trước khi gửi không?
6. Có đang dùng cơ chế framing đặc biệt làm ý nghĩa `Content-Length` khác một body HTTP/1.1 thông thường không?

Trả lời được sáu câu hỏi này mới có thể so sánh một cách có nghĩa giữa số đo nội bộ và header thực nhận.

## 3. Vì sao “ký tự”, “code point”, “code unit” và “byte” không giống nhau?

Khi nói “chuỗi dài 5”, lập trình viên có thể đang đếm những thứ khác nhau:

| Đơn vị | Mô tả | Ví dụ |
|---|---|---|
| **Ký tự người dùng nhìn thấy (grapheme cluster)** | Một đơn vị hiển thị có thể gồm nhiều Unicode code point | Chữ có dấu tổ hợp hoặc emoji ghép |
| **Unicode code point** | Giá trị mã Unicode, ví dụ U+00E1 cho `á` | `á` là một code point ở dạng dựng sẵn |
| **UTF-16 code unit** | Đơn vị 16 bit mà Java/JavaScript dùng trong biểu diễn chuỗi phổ biến | Emoji `😊` chiếm hai UTF-16 code unit |
| **UTF-8 byte** | Đơn vị 8 bit truyền trong content UTF-8 | Emoji `😊` chiếm bốn byte |

HTTP dùng **byte**, không dùng bất kỳ loại “số ký tự” nào trong ba loại đầu.

### Một vài giá trị đã tính theo UTF-8

| Nội dung chính xác | UTF-16 code units | Unicode code points | UTF-8 bytes |
|---|---:|---:|---:|
| `A` | 1 | 1 | 1 |
| `á` (U+00E1) | 1 | 1 | **2** |
| `😊` (U+1F60A) | 2 | 1 | **4** |
| `Xin chào` | 8 | 8 | **9** |
| `Sổ tay A5` | 9 | 9 | **11** |
| `{"name":"Sổ tay A5"}` | 20 | 20 | **22** |

Những số liệu này giả định Unicode đã ở dạng ký tự hiển thị trên bảng, được serialize trực tiếp và encode UTF-8. Thêm dấu ngoặc kép, escape, khoảng trắng hay newline sẽ làm thay đổi byte length.

### Cùng nhìn như một chữ `á` nhưng số byte cũng có thể khác

Unicode cho phép nhiều cách biểu diễn một hình hiển thị:

- **Dạng dựng sẵn:** `á` = U+00E1 → UTF-8 `C3 A1` → **2 byte**.
- **Dạng tổ hợp:** `a` (U+0061) + dấu sắc kết hợp U+0301 → UTF-8 `61 CC 81` → **3 byte**.

Về mặt hiển thị chúng có thể trông giống nhau, nhưng **chuỗi byte khác nhau**. Chuẩn hóa Unicode như NFC có thể đổi representation trong bộ nhớ. Nếu ứng dụng normalize chuỗi trước khi gửi, phải tính byte **sau khi normalize**, không dùng kích thước của giá trị trước đó.

## 4. Ranh giới HTTP/1.1: dòng trống chỉ kết thúc header, không kết thúc body

Một thông điệp HTTP/1.1 có dạng logic:

```text
request-line hoặc status-line CRLF
header-field CRLF
header-field CRLF
...
CRLF
[content bytes, nếu có]
```

`CRLF` là cặp byte `\r\n`. Dòng trống sau header cuối cùng kết thúc **header section**. Nhưng nếu message có body, bên nhận vẫn cần biết **bao nhiêu byte body thuộc message hiện tại**.

```mermaid
flowchart TD
    A["Nhận bytes từ kết nối"] --> B["Đọc request/status line"]
    B --> C["Đọc headers tới dòng trống CRLF"]
    C --> D["Áp dụng quy tắc message framing"]
    D --> E{"Content-Length N hợp lệ, đang áp dụng?"}
    E -- "Có" --> F["Đọc chính xác N byte content"]
    E -- "Không" --> G["Áp dụng quy tắc khác: chunked, body 0, close, stream"]
    F --> H["Chuyển content đầy đủ tới parser JSON/HTML/..."]
```

**TCP là byte stream**, không cung cấp ranh giới message theo lần `read()`. Server có thể nhận 22 byte body qua nhiều lần đọc; nó cũng có thể nhận body và một phần request kế tiếp trong cùng buffer. Nếu `Content-Length` áp dụng với giá trị 22, parser phải **dừng sau đúng 22 byte** dù socket còn dữ liệu.

Vì thế, không thể thay `Content-Length` bằng một quy tắc tự viết kiểu “đọc tới khi thấy `}` của JSON” hoặc “đọc hết một TCP packet”. JSON có thể chứa `}` trong string, body có thể là ảnh, và TCP không gói dữ liệu theo message HTTP.

## 5. Tính byte của JSON: một ví dụ xuyên suốt với tiếng Việt

Xét object nghiệp vụ:

```json
{
  "name": "Sổ tay A5"
}
```

Đây là JSON **định dạng đẹp (pretty-printed)**. Nó không có cùng kích thước với JSON compact nếu giữ các khoảng trắng và newline. Khi ứng dụng serialize compact, body có thể là:

```json
{"name":"Sổ tay A5"}
```

Phân tích:

| Phần | Byte UTF-8 |
|---|---:|
| `{"name":"` | 9 |
| `S` | 1 |
| `ổ` | 3 |
| ` tay A5` | 7 |
| `"}` | 2 |
| **Tổng** | **22** |

Số **22** là kích thước body compact trên **không có newline ở cuối**. Nếu thêm đúng một byte LF `\n` ở cuối, `Content-Length` thành **23**. Nếu thêm CRLF `\r\n` thì thành **24**. Dấu xuống dòng trong source code hoặc Markdown không tự cho biết body thực chứa ký tự nào.

**Lưu ý phạm vi:** phần nội dung JSON hiển thị ở trên là ví dụ. Một serializer có thể chọn cách escape Unicode hoặc định dạng khoảng trắng khác, nên **đừng chép số 22 sang payload khác** nếu chưa tính lại.

### Vì sao JSON escape cũng làm đổi số byte?

Hai JSON sau có thể parse thành cùng giá trị trường `name`:

```json
{"name":"Sổ tay A5"}
```

```json
{"name":"S\u1ed5 tay A5"}
```

Nhưng byte trên dây khác nhau:

| JSON compact chính xác | Số ký tự ASCII/UTF-16 | Số byte UTF-8 |
|---|---:|---:|
| `{"name":"Sổ tay A5"}` | 20 UTF-16 units | **22** |
| `{"name":"S\u1ed5 tay A5"}` | 25 UTF-16 units | **25** |

Khi dùng chuỗi literal trong Java hoặc JavaScript, cần hiểu có hai mức escaping: **escape trong mã nguồn** để tạo string ở runtime và **escape trong JSON text** được gửi. Số byte phải tính từ **JSON text thực tế sau serialization**, không tính từ hình thức viết mã nguồn.

## 6. Quy trình đúng: object → JSON text → encoding → bytes → Content-Length

```mermaid
flowchart LR
    A["Object nghiệp vụ"] --> B["Serializer tạo JSON text"]
    B --> C["Chuẩn hóa / escape nếu có"]
    C --> D["Encode UTF-8"]
    D --> E["Content bytes"]
    E --> F{"Có Content-Encoding?"}
    F -- "Không" --> G["Dùng byte length hiện tại"]
    F -- "Có, ví dụ gzip" --> H["Nén thành bytes mới"]
    H --> G
    G --> I["HTTP client chọn framing phù hợp"]
```

Một quy trình có thể có bước normalize trước serializer, nhưng **nguyên tắc bất biến** là: đo kích thước **đúng byte array cuối cùng mà tầng HTTP coi là content**. Nếu đã serialize lại, bổ sung chữ ký, nén hay đổi encoding sau khi đo, số đo cũ không còn chắc đúng.

### Các biến đổi dễ làm lệch byte length

| Biến đổi | Ví dụ | Rủi ro khi tự khai báo CL |
|---|---|---|
| Serialize với khoảng trắng/newline | JSON đẹp ↔ JSON compact | Khác tổng số byte |
| Unicode escaping | `ổ` ↔ `\u1ed5` | Hai representation khác byte |
| Thêm newline cuối | `...}` ↔ `...}\n` | Thêm 1 byte LF hoặc 2 byte CRLF |
| Unicode normalization | `á` dựng sẵn ↔ `a + U+0301` | Byte khác dù hiển thị tương tự |
| Đổi charset | UTF-8 ↔ UTF-16 trong ngữ cảnh cho phép | Cách encode và byte length khác |
| Nén nội dung | `Content-Encoding: gzip` | Content bytes sau nén có kích thước khác |
| Thêm tiền tố/metadata nội dung | Multipart boundary, dữ liệu ký số nằm trong body | Phải tính tất cả content bytes cuối cùng |
| Tạo luồng theo thời gian | Stream chưa biết tổng byte | Có thể không có CL ngay khi bắt đầu |

HTTP library thông thường có quyền chọn **cách framing phù hợp**, kể cả khi không biết trước tổng độ dài. Ứng dụng không nên ép tạo header `Content-Length` giả định chỉ để “đủ header”.

## 7. Java: `String.length()` không phải độ dài UTF-8

Trong Java, `String.length()` trả về **số UTF-16 code unit**. Với dữ liệu ASCII đơn giản, số này tình cờ bằng số byte UTF-8; khi có dấu tiếng Việt hoặc emoji, kết quả có thể khác.

```java
import java.nio.charset.StandardCharsets;

public class ContentLengthUtf8Demo {
    public static void main(String[] args) {
        String name = "Sổ tay A5";
        String json = "{\"name\":\"Sổ tay A5\"}";

        System.out.println("name.length() = " + name.length()); // 9
        System.out.println("name UTF-8 bytes = " +
            name.getBytes(StandardCharsets.UTF_8).length);    // 11

        System.out.println("json.length() = " + json.length()); // 20
        byte[] content = json.getBytes(StandardCharsets.UTF_8);
        System.out.println("json UTF-8 bytes = " +
            content.length);                                  // 22

        String emoji = "😊";
        System.out.println("emoji.length() = " + emoji.length()); // 2
        System.out.println("emoji code points = " +
            emoji.codePointCount(0, emoji.length()));             // 1
        System.out.println("emoji UTF-8 bytes = " +
            emoji.getBytes(StandardCharsets.UTF_8).length);      // 4
    }
}
```

**Hai chỗ dễ sai:**

1. `String.length()` **không** phải byte length.
2. `codePointCount(...)` **cũng không** phải byte length: số Unicode code point khác kích thước UTF-8.

Hãy dùng `getBytes(StandardCharsets.UTF_8).length` khi cần kiểm tra một chuỗi **sẽ thực sự được mã hóa bằng UTF-8**. Với code thực tế, hãy lấy bytes từ serializer/publisher cuối cùng và để HTTP client quản lý framing.

### Java có nên dùng `getBytes()` không truyền charset?

Không nên dựa vào default charset của môi trường khi bạn cần byte length chính xác theo hợp đồng. Sử dụng `StandardCharsets.UTF_8` rõ ràng giúp hành vi nhất quán. Nếu API sử dụng serializer JSON, hãy cấu hình serializer/encoding nhất quán thay vì ghép string và đo theo một charset khác.

## 8. Java HttpClient: cung cấp body, không tự nhét Content-Length

Java 11+ có `java.net.http.HttpClient` và `HttpRequest.BodyPublishers`. Ví dụ gửi JSON đã được encode thành byte array:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class ProductPostDemo {
    public static void main(String[] args) throws Exception {
        String json = "{\"name\":\"Sổ tay A5\"}";
        byte[] bytes = json.getBytes(StandardCharsets.UTF_8);
        System.out.println("Request content bytes = " + bytes.length); // 22

        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.shop.example/v1/products"))
            .timeout(Duration.ofSeconds(5))
            .header("Content-Type", "application/json")
            .header("Accept", "application/json")
            .POST(HttpRequest.BodyPublishers.ofByteArray(bytes))
            .build();

        HttpResponse<String> response =
            client.send(request, HttpResponse.BodyHandlers.ofString());
        System.out.println("HTTP status = " + response.statusCode());
    }
}
```

Ở đây:

- Ứng dụng tạo **bytes thực sự sẽ gửi**: 22 byte UTF-8.
- `BodyPublishers.ofByteArray(...)` cho HTTP client một body có kích thước biết trước.
- `HttpClient` chọn cách tạo HTTP request và framing phù hợp với phiên bản/kết nối được thương lượng.
- **Không cần và không nên tự gọi `.header("Content-Length", "...")`.** HTTP client quản lý các trường framing/restricted headers; ép chúng có thể bị từ chối hoặc gây không nhất quán.

Tên miền `api.shop.example` là địa chỉ **minh họa** và không phải dịch vụ thật. Ví dụ tập trung vào byte length, chưa gồm xử lý exception, xác thực, schema response hoặc chính sách retry production.

### Dùng `BodyPublishers.ofString` thì sao?

`BodyPublishers.ofString(json, StandardCharsets.UTF_8)` cũng phù hợp khi body là string UTF-8. Hãy sử dụng encoding được cấu hình cho body publisher, không lấy số code unit rồi đưa vào header. Một body publisher streaming có thể **không biết trước kích thước**; khi đó giao thức có những lựa chọn framing khác tùy phiên bản.

## 9. JavaScript: `string.length` cũng không phải số byte UTF-8

Trong browser JavaScript, `string.length` thường đếm **UTF-16 code units**. Để lấy số byte UTF-8, dùng `TextEncoder`:

```javascript
const name = "Sổ tay A5";
const json = JSON.stringify({ name });

console.log(name.length);                   // 9
console.log(new TextEncoder().encode(name).length); // 11

console.log(json);                          // {"name":"Sổ tay A5"}
console.log(json.length);                   // 20
console.log(new TextEncoder().encode(json).length); // 22

const emoji = "😊";
console.log(emoji.length);                  // 2 (UTF-16 code units)
console.log([...emoji].length);             // 1 (Unicode code point)
console.log(new TextEncoder().encode(emoji).length); // 4 (UTF-8 bytes)
```

**Điểm rất dễ bỏ sót:** `JSON.stringify(obj)` là bước serialization. Nếu bạn đếm `Object.keys(obj).length`, số thuộc tính hay chuỗi hiển thị trên giao diện, con số đó **không liên quan** trực tiếp tới số byte cuối cùng của JSON body.

Trong môi trường Node.js có thể dùng `Buffer.byteLength(json, "utf8")`; trong browser dùng `TextEncoder`. Đừng dùng các API dành riêng cho Node trong browser mà chưa có thư viện hỗ trợ.

### Browser `fetch` thường không yêu cầu bạn đặt Content-Length

```javascript
async function createProduct(name) {
  const json = JSON.stringify({ name });
  const size = new TextEncoder().encode(json).byteLength;
  console.log("Content bytes (UTF-8):", size);

  const response = await fetch("/v1/products", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "Accept": "application/json"
    },
    body: json
  });

  if (!response.ok) {
    throw new Error("HTTP " + response.status);
  }
  return await response.json();
}
```

Browser/Fetch HTTP stack quản lý framing và thường **không cho script tùy tiện đặt `Content-Length`**. Hãy dùng giá trị byte length để học, kiểm thử, đo payload hoặc giới hạn kích thước, **không dùng nó để override header framing**.

`response.json()` cũng không cho biết số byte đã truyền bằng cách đếm ký tự. Nó parse representation sau khi HTTP stack đã xử lý truyền tải và các bước decoding thích hợp.

## 10. UTF-8, emoji và Unicode normalization: ba bài kiểm tra hữu ích

### 10.1. Dấu tiếng Việt

Với `Xin chào`:

```text
Xin       = 3 byte ASCII
dấu cách  = 1 byte
chào      = c (1) + h (1) + à (2) + o (1) = 5 byte
Tổng      = 9 byte UTF-8
Số UTF-16 code units = 8
```

### 10.2. Emoji

Emoji `😊` là **một Unicode code point** nhưng chiếm **2 UTF-16 code units**, **4 byte UTF-8**. Emoji có biến thể màu da, dấu nối zero-width hoặc nhiều phần có thể là **nhiều code point** nhưng hiển thị như một hình; byte length càng không thể đo từ số biểu tượng mắt thấy.

### 10.3. Normalization

```javascript
const composed = "\u00E1";    // á dựng sẵn
const decomposed = "a\u0301";  // a + dấu sắc kết hợp

const bytes = value => new TextEncoder().encode(value).length;
console.log(bytes(composed));                // 2
console.log(bytes(decomposed));              // 3
console.log(bytes(decomposed.normalize("NFC"))); // 2
```

Đừng tự động chuẩn hóa mọi chuỗi đầu vào mà không có lý do nghiệp vụ: việc normalize có thể tác động logic so sánh/chữ ký. Nhưng nếu ứng dụng **có** normalize, tính `Content-Length` **sau khi nội dung đã được xác định cuối cùng**.

## 11. Content-Encoding: tại sao nén làm Content-Length thay đổi?

Đọc một HTTP response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Content-Length: 138

[138 byte gzip, không phải JSON văn bản]
```

Đây là một ví dụ **sơ đồ**: dòng trong ngoặc vuông là lời mô tả, không phải nội dung gzip thật. Khi `Content-Encoding: gzip` được áp dụng, representation content đang được truyền là **byte gzip**. Nếu `Content-Length: 138` áp dụng, con số 138 phải ứng với **138 byte content nén** được truyền, dù JSON sau giải nén có thể lớn hoặc nhỏ hơn.

Quy trình ở phía nhận:

```mermaid
flowchart LR
    A["HTTP framing: đọc đủ content bytes"] --> B["Content decoding: gzip nếu có"]
    B --> C["Character decoding: UTF-8 nếu là text"]
    C --> D["JSON parser / ứng dụng"]
```

**Không nhầm các header:**

| Header | Vai trò |
|---|---|
| `Content-Type: application/json` | Media type của representation |
| `Content-Encoding: gzip` | Cách content đã được mã hóa/nén |
| `Accept-Encoding: gzip` | Client có thể nhận dạng content coding đó |
| `Content-Length: 138` | Số byte content đã mã hóa, trong điều kiện field áp dụng |
| `Transfer-Encoding: chunked` | Transfer coding/framing của HTTP/1.1, **khác** content coding |

Nếu server nén dữ liệu nhưng vẫn gửi giá trị CL tính từ JSON **chưa nén**, bên nhận có thể đọc thiếu/quá byte hoặc báo lỗi framing. Nếu proxy giải nén hay nén lại response, nó phải điều chỉnh các metadata liên quan theo quy tắc HTTP, bao gồm độ dài nếu có và validator khi cần.

## 12. Khi chưa biết độ dài trước: chunked, streaming và đóng kết nối

Trong HTTP/1.1, `Content-Length` không phải cách framing duy nhất. Nếu body được tạo dần, sender có thể dùng `Transfer-Encoding: chunked` để phân định các phần data mà không phải biết tổng số byte từ đầu.

Ví dụ content `hello world`:

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked

5
hello
6
 world
0

```

Đọc đúng:

1. Chunk size `5` là **hexadecimal** → 5 byte `hello`.
2. Chunk size `6` → 6 byte ` world`.
3. Chunk `0` và trailer kết thúc đánh dấu **hết chunked message body**.
4. Những byte thể hiện chunk size và dấu CRLF **không phải content** `hello world`.

**Không gửi đồng thời `Content-Length` và `Transfer-Encoding` trong một HTTP/1.1 message do sender tạo ra**; việc này tạo thông điệp framing không hợp lệ và có thể gây khác biệt diễn giải ở proxy/origin. Nếu có nhiều giá trị CL mâu thuẫn, parser phải xử lý như lỗi framing, không chọn ngẫu nhiên.

### Close-delimited response

Một số response HTTP/1.1 không có framing khác có thể dùng **đóng kết nối** để báo body end. Điểm yếu: nếu kết nối ngắt trước khi dữ liệu đáng lẽ đã gửi hết, bên nhận khó biết liệu đó là kết thúc hợp lệ hay truyền tải lỗi.

**Request HTTP/1.1 không có CL và TE** có độ dài body mặc định là **0 byte** theo quy tắc framing; không được mặc định đọc tới EOF cho request. Với response, còn phải xét các trường hợp đặc biệt như HEAD/204/304.

### Ứng dụng streaming có thể không biết trước tổng byte

Một file được sinh theo luồng hoặc một luồng SSE có thể kéo dài. Không phải lúc nào cũng nên buffer toàn bộ nội dung chỉ để tính CL. Chọn cách stream phù hợp và xử lý backpressure, timeout và giới hạn bộ nhớ. HTTP/2/3 sử dụng stream framing riêng, **không dùng chunked**.

## 13. Thứ tự ưu tiên khi đọc Content-Length trong HTTP/1.1

Không thể chỉ thấy header `Content-Length` rồi tuyên bố “server sẽ đọc N byte trong mọi trường hợp”. Parser phải xét **loại thông điệp và quy tắc framing**.

```mermaid
flowchart TD
    A["Đã parse headers HTTP/1.1"] --> B{"Response thuộc trường hợp không có body?"}
    B -- "HEAD; 1xx; 204; 304" --> Z["Không đọc body"]
    B -- "Không" --> C{"Response 2xx cho CONNECT?"}
    C -- "Có" --> T["Tunnel sau headers; không đọc body HTTP thông thường"]
    C -- "Không" --> D{"Có Transfer-Encoding?"}
    D -- "Có" --> E["Áp dụng quy tắc TE; từ chối framing mơ hồ"]
    D -- "Không" --> F{"Content-Length hợp lệ?"}
    F -- "Có" --> G["Đọc đúng N byte"]
    F -- "Không có field, là request" --> H["Request body = 0 byte"]
    F -- "Không có field, là response thường" --> I["Body đến lúc connection close"]
    F -- "Field sai / mâu thuẫn" --> J["Framing error"]
```

Đây là sơ đồ học thuật giản lược. HTTP/1.1 có các quy tắc cụ thể cho TE được xếp cuối bằng `chunked` hoặc không, duplicate CL và response đặc biệt. **Không dùng sơ đồ để tự viết parser production**; hãy dựa vào HTTP stack chuẩn và xử lý thông điệp mơ hồ một cách an toàn.

### Nếu độ dài khai báo sai, bên nhận gặp gì?

| Khai báo | Thực tế | Hệ quả có thể |
|---|---|---|
| CL = 27 | Body có đúng 27 byte | Body kết thúc rõ ràng |
| CL = 27 | Mới nhận 20 byte rồi kết nối đóng | Body **chưa hoàn chỉnh** |
| CL = 27 | Chỉ gửi 20 byte rồi giữ kết nối mở | Bên nhận chờ thêm 7 byte cho đến timeout/hủy |
| CL = 20 | Gửi 27 byte vào kết nối còn mở | 7 byte dư **không được coi là body** của message; có thể gây lỗi parser/request kế |
| CL không phải số hợp lệ | Không có độ dài hợp lệ để tin | Phải từ chối hoặc xử lý như lỗi giao thức theo chuẩn |
| CL bị lặp với giá trị khác nhau | Framing mâu thuẫn | Không được đoán một con số |

HTTP status `200 OK` trong phần headers **không chứng minh body đã đến đầy đủ**. Bên nhận phải đọc message đến điểm kết thúc hợp lệ.

## 14. Response đặc biệt: Content-Length không luôn là byte sẽ theo ngay sau header

Trong các response đặc biệt, **ngữ nghĩa status/method ưu tiên** so với giả định thông thường về body.

### `HEAD`

```http
HEAD /v1/products/P-42 HTTP/1.1
Host: api.shop.example

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 120
ETag: "p42-v8"

```

Response cho `HEAD` **không có message body**. Nếu server gửi CL, nó phải thể hiện độ dài mà representation của một `GET` tương ứng **có thể đã có**, chứ không có nghĩa client cần đọc 120 byte ngay sau dòng trống này.

### `304 Not Modified`

```http
HTTP/1.1 304 Not Modified
ETag: "p42-v8"
Cache-Control: private, max-age=30

```

`304` không có body; client/cache dùng lại representation trước đó. Khi `Content-Length` xuất hiện trong `304`, chỉ được dùng với ý nghĩa độ dài của representation mà `200 OK` tương ứng sẽ mang, **không phải một body mới sau header**.

### `1xx` và `204 No Content`

`1xx` là thông tin tạm; `204` biểu thị thành công không có content. Những response này **không có message body**; sender không được phát `Content-Length` cho `1xx` hoặc `204` theo quy tắc HTTP.

### `CONNECT 2xx` trong HTTP/1.1

Khi một request `CONNECT` thông thường được proxy chấp nhận với response `2xx`, kết nối chuyển sang **tunnel** sau header; các byte tiếp theo không còn là body response HTTP được định độ dài bằng CL. Sender không được gửi CL/TE trong response tunnel thành công; client phải bỏ qua các trường này nếu xuất hiện.

### Tóm tắt

| Loại response | Đọc N byte body vì thấy CL? |
|---|---|
| `GET 200 OK` thông thường có CL hợp lệ, không có TE | **Có**, N byte content |
| Response của `HEAD` | **Không**, không có body |
| `304 Not Modified` | **Không**, không có body |
| `204 No Content` | **Không**, không có body; không được tạo CL |
| `1xx Informational` | **Không**, không có body; không được tạo CL |
| `CONNECT 2xx` tunnel ở HTTP/1.1 | **Không**, byte sau header là tunnel |

Đây là lý do client phải dựa trên **HTTP library có nhận thức về status/method** thay vì tự đọc socket cho đến số CL ở mọi response.

## 15. HTTP/2 và HTTP/3: CL là metadata được kiểm tra, không thay stream framing

HTTP/2 và HTTP/3 vẫn giữ ngữ nghĩa `Content-Length`, nhưng cách phân định message body khác HTTP/1.1:

| Khía cạnh | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Framing trên dây | Header section văn bản + quy tắc CL/TE/close | Frame HEADERS/DATA, `END_STREAM` | Frame HEADERS/DATA trên QUIC stream, kết thúc stream |
| CL có thể xuất hiện? | Có, trong trường hợp hợp lệ | Có | Có |
| CL quyết định trực tiếp điểm ngắt connection/stream? | Có thể quyết định số byte body của message | **Không**, stream framing xác định kết thúc | **Không**, QUIC stream framing xác định kết thúc |
| Nếu CL hiện diện nhưng không khớp dữ liệu? | Message length sai/framing error theo quy tắc | Message được coi là malformed theo quy tắc HTTP/2 | Message được coi là malformed theo quy tắc HTTP/3 |
| Có dùng `Transfer-Encoding: chunked`? | Có | **Không** | **Không** |
| Một kết nối chứa nhiều message? | Có thể tái sử dụng theo quy tắc | Nhiều stream đồng thời | Nhiều QUIC stream đồng thời |

### HTTP/2: END_STREAM không phải đóng TCP

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: HEADERS :method=GET :path=/v1/products/P-42, END_STREAM
    S-->>C: HEADERS :status=200, content-length=22
    S-->>C: DATA: các content bytes
    S-->>C: DATA: kết thúc + END_STREAM
    Note over C: So sánh tổng data với CL nếu có
```

Giá trị `Content-Length` (nếu có) phải nhất quán với lượng content data được truyền cho message, với những trường hợp response đặc biệt theo chuẩn. **Không gửi HTTP/1.1 chunk-size lines** trong HTTP/2 DATA. Stream A đã kết thúc không có nghĩa stream B dùng chung TCP connection cũng kết thúc.

### HTTP/3: QUIC FIN và DATA frames

HTTP/3 dùng QUIC stream và có frame HEADERS/DATA. Khi stream kết thúc hợp lệ, HTTP/3 biết message đã hết mà không phải đợi đóng toàn bộ QUIC connection. Nếu CL có mặt, HTTP/3 vẫn có quy tắc nhất quán về độ dài content. **Kết thúc stream không hợp lệ hoặc bị reset** không được xem là response hoàn tất.

### Cảnh báo khi gateway chuyển đổi phiên bản

Một API gateway có thể nhận HTTP/2 ở phía client rồi gửi HTTP/1.1 sang upstream. Nó phải **tạo lại framing hợp lệ** và bảo đảm content length nhất quán, thay vì sao chép một cách mù quáng header mâu thuẫn. Không được coi những quy tắc truyền tải khác phiên bản là tương đương ở mức byte.

## 16. Content-Length với response tải một phần: `206 Partial Content`

Khi dùng range request, kích thước **phần content trả về** có thể nhỏ hơn tài nguyên đầy đủ. Ví dụ client xin một dải 100 byte từ file dài 1.000 byte:

```http
GET /v1/files/F-1 HTTP/1.1
Host: api.shop.example
Range: bytes=100-199

```

```http
HTTP/1.1 206 Partial Content
Content-Type: application/octet-stream
Content-Range: bytes 100-199/1000
Content-Length: 100

[100 byte dữ liệu của dải, không phải dòng chú thích này]
```

Ví dụ minh họa body bằng lời mô tả trong ngoặc, **không phải một response byte-for-byte hợp lệ**. Khi server thực sự gửi 100 byte dữ liệu range, `Content-Length: 100` mô tả **100 byte content trả lần này**, còn `Content-Range` cho biết dải và độ dài representation hoàn chỉnh trong ngữ cảnh này.

Đừng nhầm:

- **Content-Length:** bao nhiêu byte thuộc **body response hiện tại**.
- **Content-Range:** phần nào của representation gốc đang được trả và tổng kích thước (nếu biết).
- **File size trên ổ đĩa:** kích thước tài nguyên lưu trữ, có thể khác content sau xử lý/encoding.

Nếu server trả nhiều range dưới dạng `multipart/byteranges`, body còn gồm boundary và header từng part. Khi có CL, nó phải tính **toàn bộ multipart body thực gửi**, không chỉ cộng kích thước payload của từng dải.

## 17. Multipart/form-data: boundary bên trong body không thay HTTP framing

Khi upload file từ form, `Content-Type: multipart/form-data; boundary=...` mô tả **cách phân tách các phần dữ liệu bên trong content**. HTTP message vẫn cần được xác định độ dài theo framing của phiên bản giao thức.

```text
HTTP/1.1 message
├── request line + headers
│   ├── Content-Type: multipart/form-data; boundary=BOUNDARY123
│   └── Content-Length: N  (nếu biết trước)
└── N byte body
    ├── --BOUNDARY123
    ├── headers của part 1 + dữ liệu part 1
    ├── --BOUNDARY123
    ├── headers của part 2 + dữ liệu part 2
    └── --BOUNDARY123--
```

**Boundary của multipart khác message framing**. Nếu bạn chỉ cộng kích thước file upload, bạn sẽ bỏ sót byte của các delimiter, header từng part và CRLF. HTTP client/form-data library nên làm công việc này. Có thể dùng stream và không cần biết toàn bộ CL trước khi gửi, tùy phiên bản và client.

## 18. Body lớn: giới hạn tài nguyên trước khi parse hoặc nén

Biết byte length không chỉ để framing. Server thường đặt giới hạn **request body size** nhằm tránh dùng hết bộ nhớ, CPU hoặc dung lượng lưu trữ.

| Trường hợp | Xử lý hợp lý |
|---|---|
| CL lớn hơn giới hạn được cấu hình | Có thể từ chối sớm và trả `413 Content Too Large` nếu có thể; xử lý kết nối an toàn |
| Không có CL nhưng body được stream | Đếm byte thực nhận và dừng khi vượt giới hạn |
| CL nhỏ nhưng body giải nén cực lớn | Đặt giới hạn **sau decompression** nữa, tránh decompression bomb |
| Body đa phần rác nhưng tổng byte hợp lệ | Validate media type và schema; CL không xác nhận nội dung có ý nghĩa |
| Body thiếu byte do EOF hoặc timeout | Đánh dấu chưa hoàn chỉnh, không parse/cam kết tác động giả |
| CL sai kiểu hoặc mâu thuẫn | Xử lý lỗi framing theo HTTP stack, không “sửa đại” |

**Có CL hợp lệ không nghĩa nội dung an toàn.** Ví dụ body 22 byte có thể vẫn là JSON không đúng schema, hoặc một payload bất hợp lệ về nghiệp vụ. Framing đúng là **điều kiện cần**, không phải xác thực dữ liệu.

### Đọc body streaming không có nghĩa đọc không giới hạn

Nếu dùng stream để tránh giữ file lớn trong RAM, vẫn phải kiểm soát:

1. Tổng byte trước/sau decoding.
2. Timeout nhận dữ liệu và tốc độ client quá chậm.
3. Kích thước từng buffer và số stream đồng thời.
4. Việc đóng/hủy stream khi gặp lỗi.
5. Giới hạn lưu trữ và quyền truy cập.

## 19. Sai Content-Length gây những loại lỗi nào?

### Trường hợp A: khai báo thiếu so với dữ liệu gửi

Sender gửi **30 byte** nhưng khai báo `Content-Length: 22` trong một HTTP/1.1 message. Parser hợp lệ chỉ coi **22 byte đầu** là content của message. Tám byte còn lại không thuộc body ấy; chúng có thể bị hiểu là bắt đầu message kế hoặc gây lỗi parsing.

**Không nên tự động thêm tám byte đó vào body** vì “có vẻ JSON chưa đủ”: làm vậy phá ranh giới giao thức.

### Trường hợp B: khai báo nhiều hơn dữ liệu gửi

Sender khai báo 30 byte nhưng chỉ gửi 22 byte rồi kết nối đóng. Bên nhận biết message **chưa đủ**. Nếu connection không đóng nhưng client dừng gửi, bên nhận có thể chờ tới khi timeout.

### Trường hợp C: các tầng trung gian hiểu khác nhau

Nếu proxy, gateway và origin parser diễn giải một request không hợp lệ theo các quy tắc khác nhau, ranh giới của message có thể lệch, gây nguy cơ **HTTP request smuggling**. Các đầu vào nguy hiểm điển hình gồm:

- Có đồng thời `Content-Length` và `Transfer-Encoding`.
- Nhiều CL với giá trị không khớp.
- Header framing bị biến đổi, whitespace hoặc cú pháp được parser chấp nhận khác nhau.
- Chuyển đổi HTTP/2 hoặc HTTP/3 sang HTTP/1.1 không nhất quán về độ dài.

```mermaid
flowchart LR
    A["Client gửi request framing không rõ ràng"] --> B["Front proxy hiểu điểm kết thúc X"]
    B --> C["Origin hiểu điểm kết thúc Y khác X"]
    C --> D["Ranh giới request bị lệch → nguy cơ bảo mật"]
```

Hướng phòng vệ: **từ chối framing mơ hồ**, dùng parser/gateway chuẩn đã cập nhật, không tự định nghĩa cách đo body khác nhau giữa các hop, áp dụng giới hạn và timeout, kiểm thử đường chuyển HTTP version, và không cho phép giá trị CL mâu thuẫn vượt qua proxy.

## 20. Content-Length và xử lý lỗi khi response đã bắt đầu

Một server có thể gửi headers trước khi hoàn tất toàn bộ content. Client đã thấy `200 OK` nhưng body đang được truyền thì kết nối ngắt. **Không thể kết luận representation đã tải đầy đủ chỉ vì có status 200.**

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant S as Server
    C->>S: GET /v1/reports/R-1/download
    S-->>C: 200 OK + Content-Length: 1000
    S-->>C: 600 byte đầu
    S--xC: Kết nối bị ngắt
    Note over C: Body thiếu 400 byte: response chưa hoàn chỉnh
```

Các cách xử lý:

- HTTP client báo lỗi incomplete/truncated body hoặc lỗi đọc stream.
- Không cache dữ liệu thiếu như một representation thành công.
- Với file, xem xét resume bằng Range/validator nếu API và client hỗ trợ; kiểm tra độ chính xác/nhất quán.
- Với `GET`, retry có thể phù hợp theo giới hạn và chính sách.
- Với `POST` tạo đơn, **response body bị mất không chứng minh thao tác chưa được server xử lý**. Phải tra cứu kết quả hoặc dùng idempotency theo hợp đồng trước khi gửi lại.

**Client timeout không phải HTTP `504 Gateway Timeout`**: `504` là response do gateway gửi, còn timeout phía client có thể xảy ra mà không có HTTP response. Dù có hay không có response, kết quả nghiệp vụ của thao tác ghi vẫn có thể chưa rõ.

## 21. Content-Length và cache, redirect, content negotiation

| Cơ chế | Vì sao CL có thể khác? | Cần phân biệt |
|---|---|---|
| **Content negotiation** | `Accept` chọn JSON/HTML; `Accept-Language` chọn ngôn ngữ; representation khác byte | Cùng URI không có nghĩa body length cố định |
| **Content-Encoding** | `gzip`/`br` làm đổi byte content | Đếm bytes sau content coding, không đếm JSON gốc |
| **Cache validation** | `304 Not Modified` không mang content mới | Có thể có metadata về representation, nhưng không phải N byte theo sau |
| **Redirect** | Một response `307` có thể body rỗng; sau đó client gọi URI mới | CL của từng response riêng, không cộng các lượt |
| **HEAD** | Trả metadata nhưng không có response content | CL (nếu có) có ngữ nghĩa của GET tương ứng |
| **Range request** | `206` trả chỉ một phần của representation | CL là phần hiện tại; Content-Range nói vị trí trong toàn bộ |

Ví dụ khi client yêu cầu:

```http
GET /v1/products/P-42 HTTP/1.1
Host: api.shop.example
Accept: application/json
Accept-Encoding: gzip

```

Server có thể chọn JSON nén, trả `Content-Encoding: gzip` và CL phù hợp với bytes gzip nếu biết độ dài. Một client không chấp nhận gzip có thể nhận response không nén với **Content-Length khác**. Nếu có cache, `Vary: Accept-Encoding` giúp phân biệt các biến thể khi server lựa chọn representation dựa trên header đó.

## 22. Thực hành bằng curl: quan sát Content-Length, đừng đoán từ output

Các lệnh dưới đây dùng miền giả định `api.shop.example`, chỉ để minh họa. Khi thực hành, hãy thay bằng test API được cấp quyền.

### 22.1. Xem headers của response

```bash
curl --http1.1 -i 'https://api.shop.example/v1/products/P-42' \
  -H 'Accept: application/json'
```

Tìm `Content-Length`, `Content-Type`, `Content-Encoding`, `Transfer-Encoding` và status. **Không mặc định response nào cũng phải có CL**.

### 22.2. Gửi JSON tiếng Việt

```bash
curl --http1.1 -i 'https://api.shop.example/v1/products' \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  --data-binary '{"name":"Sổ tay A5"}'
```

Trong môi trường shell/terminal xử lý đối số UTF-8 đúng, body compact trên là **22 byte UTF-8**. Nếu dùng môi trường khác encoding hoặc thay đổi quoting/escaping, bytes thực gửi có thể khác. `curl` sẽ thiết lập framing phù hợp; không tự thêm header `Content-Length: 22` nếu chưa kiểm tra bytes.

`--data-binary` được dùng vì mục tiêu giữ nguyên data bytes của body; `--data` có hành vi khác khi đọc từ file. Với nội dung lớn, nên dùng file UTF-8 có nội dung xác định rồi để công cụ upload theo contract.

### 22.3. Quan sát hoạt động của client

```bash
curl --http1.1 -v 'https://api.shop.example/v1/products/P-42'
```

`-v` hỗ trợ quan sát request/response headers, kết nối/TLS và phiên bản HTTP. Nó không đảm bảo phơi bày mọi byte framing thô như packet capture, vì thư viện HTTP có thể đã giải mã transfer coding khi hiển thị body. Không chia sẻ token/cookie từ log verbose.

### 22.4. So sánh HEAD và GET

```bash
curl -I 'https://api.shop.example/v1/products/P-42'
curl -i 'https://api.shop.example/v1/products/P-42'
```

`-I` yêu cầu HEAD. Server có thể trả CL cho metadata của GET tương ứng nhưng **không gửi response body cho HEAD**. Phân biệt điều đó với GET bình thường.

### 22.5. Quan sát hai encoding

Một API hỗ trợ gzip có thể trả length khác giữa các biến thể. Hãy kiểm tra `Content-Encoding`, `Vary` và nội dung thực nhận trước khi so sánh. Đừng chỉ dùng số ký tự của body đã được công cụ **giải nén** rồi đối chiếu trực tiếp với CL của response nén.

## 23. Thực hành tự tính bytes mà không cần gửi request

Trước khi chạm vào môi trường thật, hãy tính từ chính payload đã serialize.

### Java

```java
import java.nio.charset.StandardCharsets;

public class CompareByteLengths {
    public static void main(String[] args) {
        String[] texts = {
            "A",
            "á",
            "😊",
            "Xin chào",
            "{\"name\":\"Sổ tay A5\"}"
        };

        for (String text : texts) {
            byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
            System.out.printf(
                "UTF16 units=%d, code points=%d, UTF8 bytes=%d%n",
                text.length(),
                text.codePointCount(0, text.length()),
                bytes.length);
        }

        String json = "{\"name\":\"Sổ tay A5\"}";
        byte[] content = json.getBytes(StandardCharsets.UTF_8);
        System.out.println("Bytes for HTTP content: " + content.length);
        // Không dùng json.length() làm Content-Length.
    }
}
```

Ví dụ cố ý chỉ tính số byte thực tế, không tự viết header HTTP. Điều cần rút ra là **cùng một chuỗi Unicode**, các cách đếm có thể cho kết quả khác nhau, còn HTTP phải sử dụng byte length theo encoding của content đã chọn.

### JavaScript browser

```javascript
const samples = ["A", "á", "😊", "Xin chào", '{"name":"Sổ tay A5"}'];
const encoder = new TextEncoder();

for (const sample of samples) {
  const utf16Units = sample.length;
  const codePoints = [...sample].length;
  const utf8Bytes = encoder.encode(sample).byteLength;
  console.log({ sample, utf16Units, codePoints, utf8Bytes });
}
```

Tự đoán kết quả trước, sau đó đối chiếu với bảng ở mục 3. Đây là cách tách biệt **bài toán mã hóa bytes** khỏi các vấn đề mạng như DNS, TLS, gateway hoặc CORS.

## 24. Sai lầm thường gặp và cách sửa

| Nhận định sai | Vì sao sai | Cách làm đúng |
|---|---|---|
| “`Content-Length` là số ký tự của JSON.” | Unicode và serialization làm byte length khác char count | Encode bytes cuối rồi đếm |
| “Java `String.length()` là kích thước HTTP body.” | Đếm UTF-16 code units | `getBytes(UTF_8).length` khi body UTF-8 |
| “JavaScript `string.length` đủ để tính CL.” | Emoji và ký tự có dấu có byte dài hơn | `TextEncoder().encode(...).byteLength` |
| “Số Unicode code point bằng số byte.” | UTF-8 dùng 1–4 byte/code point | Đếm byte thực |
| “Hai chuỗi nhìn giống nhau luôn có byte giống nhau.” | Unicode normalization có thể khác | Xác định normalization và bytes cuối |
| “JSON có `\u...` luôn cùng size với JSON chữ thật.” | Escaping đổi representation byte | Đo JSON text đã serialize |
| “CL bằng kích thước object trước JSON.stringify.” | Object không phải byte stream | Serialize trước rồi encode |
| “Content-Encoding gzip không ảnh hưởng CL.” | Body nén có số byte khác | Đếm bytes sau nén |
| “Chunked phải kèm CL.” | TE:chunked tự định ranh giới trong HTTP/1.1 | Không gửi CL cùng TE |
| “HTTP/2 yêu cầu CL để biết stream end.” | END_STREAM/stream framing xác định end | CL nếu có chỉ là metadata được kiểm tra |
| “HEAD có CL thì vẫn cần đọc body.” | HEAD không có response body | Không đọc body |
| “204/304 chắc có JSON vì có Content-Type.” | Status không mang content | Dựa vào method/status |
| “Nhận HTTP 200 là đã nhận đủ body.” | Đọc body có thể bị ngắt | Kiểm tra hoàn tất framing |
| “Server có CL thì không cần giới hạn body.” | CL có thể sai/không có; body giải nén rất lớn | Giới hạn cả byte nhận và byte sau decoding |
| “Sai CL chỉ gây lỗi JSON.” | Byte dư có thể làm lệch ranh giới request | Parser chuẩn, loại bỏ framing mơ hồ |

## 25. Bài tập tự kiểm tra và đáp án

### Bài 1 — chữ có dấu

Body chỉ là `á` ở dạng U+00E1, mã hóa UTF-8. CL bằng 1 hay 2?

**Đáp án:** **2** byte: `C3 A1`. Không phải số Unicode code point hay UTF-16 code unit.

### Bài 2 — emoji

Body chỉ có `😊`, không nén, gửi UTF-8. Java `String.length()` bằng bao nhiêu và CL đúng là bao nhiêu?

**Đáp án:** `String.length() == 2` UTF-16 code units, còn UTF-8 byte length là **4**.

### Bài 3 — JSON tiếng Việt

Body compact chính xác là `{"name":"Sổ tay A5"}`, UTF-8, không thêm byte cuối. CL?

**Đáp án:** **22** byte. `String.length()` là 20 code units, nhưng `ổ` chiếm 3 byte.

### Bài 4 — thêm newline

Nếu thêm **một byte LF** sau body ở bài 3, CL thay đổi thế nào?

**Đáp án:** Thành **23** byte. Nếu thêm CRLF thì thành 24.

### Bài 5 — Unicode escaping

So sánh byte length UTF-8 của `{"name":"Sổ tay A5"}` và `{"name":"S\u1ed5 tay A5"}`.

**Đáp án:** **22** và **25** byte. Hai JSON text khác bytes dù parse thành cùng giá trị trường.

### Bài 6 — normalization

`á` dựng sẵn và `a` + U+0301 có byte length bằng nhau không?

**Đáp án:** Không. Dạng dựng sẵn có **2 byte**; dạng tổ hợp **3 byte** ở UTF-8.

### Bài 7 — response gzip

JSON gốc có 500 byte, sau gzip còn 180 byte. HTTP/1.1 response dùng `Content-Encoding: gzip` và CL áp dụng; CL nên tính theo kích thước nào?

**Đáp án:** **180 byte** content gzip thực gửi, không lấy 500 byte JSON chưa nén.

### Bài 8 — response HEAD

Response HEAD có `Content-Length: 120`. Client có đọc 120 byte body ngay sau headers không?

**Đáp án:** **Không.** HEAD không có response body. CL (nếu được gửi đúng) mô tả độ dài response GET tương ứng.

### Bài 9 — response 304

`304 Not Modified` chứa ETag và có thể có CL theo điều kiện cho phép. Có content mới để parse không?

**Đáp án:** Không. Cache dùng representation đã lưu; response `304` không có body.

### Bài 10 — khai báo thiếu

Sender gửi 40 byte nhưng `Content-Length: 30`. Mười byte cuối có tự được cộng vào body đang đọc không?

**Đáp án:** **Không.** Với framing CL đang áp dụng, body là 30 byte. Byte dư có thể làm hỏng request tiếp theo hoặc gây sai lệch parsing.

### Bài 11 — khai báo dư

CL = 50, server mới nhận 20 byte rồi connection đóng. Body có hoàn chỉnh không?

**Đáp án:** Không. Thiếu **30 byte**. Đây là lỗi truyền tải/framing, không thể coi JSON đã gửi xong.

### Bài 12 — HTTP/2

HTTP/2 có `Content-Length: 22` và kết thúc stream hợp lệ nhưng chỉ có 20 byte content. Có được chấp nhận không?

**Đáp án:** Không. Content length không khớp là trường hợp message malformed theo quy tắc HTTP/2.

### Bài 13 — range

File dài 1.000 byte, response `206 Partial Content` trả dải 100–199 với body đúng 100 byte. CL là 1.000 hay 100?

**Đáp án:** **100**. `Content-Range` thể hiện vị trí và tổng kích thước, còn CL mô tả body được gửi lần này.

### Bài 14 — chunked

Response dùng `Transfer-Encoding: chunked`. Có nên gửi thêm `Content-Length` do đã biết tổng JSON text?

**Đáp án:** Không. Sender HTTP/1.1 không được tạo message với cả hai trường framing.

### Bài 15 — sai lầm bảo mật

Proxy và origin xử lý hai giá trị Content-Length mâu thuẫn theo cách khác nhau. Điều gì có thể xảy ra?

**Đáp án:** Ranh giới request có thể bị lệch, mở ra rủi ro request smuggling. Cần từ chối framing mơ hồ và dùng HTTP stack/gateway đúng chuẩn.

## 26. Checklist khi tính hoặc chẩn đoán Content-Length

1. **Nội dung chính xác:** request/response body là chuỗi hoặc byte array nào sau serialization?
2. **Charset:** byte được tạo bằng UTF-8 hay encoding hợp lệ khác? Đã tính byte hay chỉ đếm ký tự?
3. **Unicode:** có emoji, ký tự tổ hợp, normalization hoặc JSON escaping làm thay đổi byte không?
4. **Newline:** có thêm LF, CRLF, BOM hay whitespace không dự kiến vào body không?
5. **Nén:** content coding có thay đổi bytes không? CL có phản ánh bytes đã encode?
6. **Framing phiên bản:** đang dùng HTTP/1.1, HTTP/2 hay HTTP/3; cách xác định message end là gì?
7. **TE/CL:** HTTP/1.1 có sử dụng chunked không? Có tạo field mâu thuẫn hoặc duplicate không?
8. **Response đặc biệt:** có phải HEAD, 1xx, 204, 304 hoặc CONNECT 2xx không?
9. **Range/multipart:** CL đang đếm body của response hiện tại, bao gồm boundary/part headers khi có, hay bị nhầm với file size gốc?
10. **Giới hạn:** hệ thống có kiểm tra tổng bytes nhận và bytes sau giải nén không?
11. **Lỗi truyền tải:** thiếu byte do EOF/timeout đã được báo lỗi, không ghi nhận là content hoàn tất?
12. **An toàn thao tác ghi:** nếu response POST bị cắt cụt, có cơ chế tra cứu trạng thái hoặc idempotency trước retry không?
13. **Thư viện HTTP:** đã để client/server framework quản lý restricted framing headers thay vì tự ghép CL?
14. **Quan sát:** có đọc headers thật, xác minh bytes và phân biệt content đã decode với bytes trên đường truyền không?

**Điểm cần ghi nhớ:** `Content-Length` mô tả **số octet của content theo ngữ nghĩa HTTP**, không phải độ dài của chuỗi ký tự hiển thị. Với tiếng Việt, emoji, JSON escaping, Unicode normalization hoặc nén, số byte có thể khác xa `String.length()` và `string.length`. Cần xác định **payload bytes cuối cùng**, hiểu ngoại lệ theo method/status và phiên bản HTTP, rồi để HTTP stack chọn framing hợp lệ. Đếm đúng byte giúp bên nhận nhận đủ thông điệp, phát hiện nội dung bị cắt cụt và tránh những sai lệch nguy hiểm giữa proxy và origin.
