# Đọc toàn bộ, đọc từng phần và truyền theo dòng (streaming)

## 1. Bài toán: cùng một HTTP response, ba cách tiêu thụ dữ liệu

Giả sử hệ thống thương mại điện tử cung cấp báo cáo trạng thái đơn hàng tại `/v1/orders/export`. Một lần gọi có thể chỉ trả 15 đơn hoặc tới vài triệu đơn. Client cần quyết định **khi nào nhận dữ liệu, giữ bao nhiêu dữ liệu trong bộ nhớ và khi nào xử lý được bản ghi đầu tiên**.

Ba cách nhìn phổ biến:

1. **Đọc toàn bộ** (*read all / buffered*): tải hết response body, rồi parse và xử lý.
2. **Đọc từng phần** (*incremental / chunk-by-chunk*): nhận các buffer bytes khi chúng đến, giải mã/parse tăng dần thay vì giữ toàn bộ body.
3. **Truyền theo dòng** (*line-oriented streaming*): giao thức ứng dụng quy ước mỗi dòng là một bản ghi, chẳng hạn NDJSON; client ghép đủ **dòng logic** rồi xử lý ngay.

Ba phương án không loại trừ nhau. Một chương trình có thể **đọc bytes theo từng buffer** và đồng thời **xử lý lần lượt từng dòng NDJSON**. Một browser cũng có thể dùng HTTP streaming ở tầng mạng nhưng API gọi `response.json()` lại **đợi toàn bộ JSON document** trước khi trả object.

> **Nguyên tắc chính:** HTTP cung cấp một **luồng content bytes theo thứ tự**, còn *cách ứng dụng chia content thành bản ghi* là trách nhiệm của media type và hợp đồng API. Ranh giới của HTTP chunk, HTTP/2 DATA frame, TCP segment, `InputStream.read()` hoặc `ReadableStream.read()` **không phải** ranh giới bản ghi.

Bài thuộc chương **Truyền nội dung** trong module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Phạm vi module là hiểu hành trình HTTP request–response qua URL, method, status code, header, body, phiên bản giao thức và kết nối; thực hành cache, redirect, content negotiation và xử lý lỗi truyền tải đúng ngữ nghĩa.

### Kết quả học tập

Sau bài này, bạn có thể:

- Chọn giữa đọc toàn bộ, đọc bytes tăng dần và stream theo dòng tùy kích thước payload, độ trễ, format, bộ nhớ và độ phức tạp.
- Phân biệt **HTTP message end**, **chunk/frame/buffer boundary** và **business record end**.
- Xử lý UTF-8 bị cắt giữa hai buffers, CRLF, dòng cuối không có newline và giới hạn độ dài dòng.
- Tạo/đọc NDJSON và phân biệt NDJSON với JSON array, CSV nhiều dòng và SSE.
- Dùng Java `HttpClient`, `InputStream`, `BufferedReader`, JDK `HttpServer`, JavaScript `fetch`/`ReadableStream` và `curl` để thử các cách đọc.
- Giải thích backpressure, flush, timeout, cancellation, lỗi truncated stream và độ an toàn khi retry.
- Hiểu vai trò của `Content-Length`, chunked, kết thúc stream HTTP/2–3, `Content-Encoding`, cache và redirects.

## 2. Cơ chế HTTP framing khác cách application tiêu thụ body

Một response HTTP/1.1 minh họa:

```http
HTTP/1.1 200 OK
Content-Type: application/x-ndjson; charset=utf-8
Transfer-Encoding: chunked
Cache-Control: no-store

[các HTTP chunks chứa nội dung NDJSON]
```

Phần trong ngoặc là **chú thích**, không phải message chunked hợp lệ ở mức wire. HTTP chunked thực sự cần size hệ 16, CRLF, chunk-data và last chunk. Mục đích của header `Transfer-Encoding: chunked` là báo **cách phân định body trong HTTP/1.1**, không phải tuyên bố mỗi chunk mang một đơn hàng.

Phần content mà ứng dụng muốn nhận có thể là:

```text
{"id":"O-501","status":"created"}
{"id":"O-502","status":"paid"}
{"id":"O-503","status":"pending"}
```

Giả sử trên đường truyền, HTTP stack chia dữ liệu thành các buffers:

```text
Buffer A: {"id":"O-501","sta
Buffer B: tus":"created"}\n{"id":"O-502",
Buffer C: "status":"paid"}\n{"id":"O-503","status":"pending"}\n
```

**Ba buffers không tương đương ba records.** Record `O-501` bị chia qua A/B; record `O-502` bị chia qua B/C; buffer C còn chứa một record khác.

### Bốn ranh giới độc lập

| Ranh giới | Ai định nghĩa? | Ví dụ dấu kết thúc | Có trùng record không? |
|---|---|---|---|
| Kết thúc HTTP message | HTTP framing theo version/method/status | CL đủ N byte; H1 last chunk; H2 END_STREAM | Không bắt buộc |
| Chunk/frame/buffer giao nhận | HTTP stack, transport, API đọc | H1 chunk; H2 DATA frame; `read()` trả N byte | Không |
| Kết thúc dòng text | Quy tắc format / line parser | LF, CRLF theo hợp đồng | Có thể, nếu format là line-delimited |
| Kết thúc bản ghi nghiệp vụ | Media type và contract | Một NDJSON line; SSE event separator; length-prefix | Tùy format |

**Đọc từng buffer** là kỹ thuật I/O. **Truyền theo dòng** là lựa chọn định dạng/contract ứng dụng. Một hệ thống có thể làm một trong hai, cả hai hoặc không cái nào.

## 3. Phương án A — đọc toàn bộ response rồi mới xử lý

Trong JavaScript:

```javascript
async function fetchAllProducts() {
  const response = await fetch("/v1/products?limit=50");
  if (!response.ok) {
    throw new Error("HTTP " + response.status);
  }
  const products = await response.json(); // Đọc và parse cả JSON document.
  return products;
}
```

Trong Java:

```java
HttpResponse<String> response = client.send(
    request, HttpResponse.BodyHandlers.ofString());
if (response.statusCode() != 200) {
    throw new IllegalStateException("HTTP " + response.statusCode());
}
String jsonDocument = response.body();
// Parse cả document bằng JSON library theo contract.
```

Đoạn Java là **mảnh code**, giả định `client` và `request` đã được tạo. `BodyHandlers.ofString()` có thể buffer body để tạo String; nếu sau đó parse thành object tree, chương trình còn giữ cả text và object trong bộ nhớ.

### Ưu điểm

- Logic **đơn giản**: đã có toàn bộ body mới parse/validate.
- Dễ làm việc với **một JSON array/document hoàn chỉnh** có cấu trúc lồng nhau.
- Có thể xác thực một checksum, chữ ký hoặc tính toàn vẹn **của toàn bộ tài liệu** trước khi quyết định commit.
- Tiện dùng SDK, REST client, JSON parser ở chế độ document.

### Nhược điểm

- RAM tăng theo kích thước body và các bản sao trong chuỗi/object tree.
- Với báo cáo rất lớn, có nguy cơ `OutOfMemoryError`, GC pressure hoặc tab browser mất phản hồi.
- Không xử lý được bản ghi đầu tiên cho đến khi body hoàn tất và parser trả kết quả.
- Một response stream lâu dài (như SSE) có thể **không bao giờ hoàn tất** để `response.text()` trả kết quả bình thường.

### Khi nào nên dùng?

Payload **nhỏ hoặc có giới hạn rõ ràng**, cần xử lý một tài liệu JSON toàn khối, và việc giữ dữ liệu trong RAM là chấp nhận được. “Nhỏ” không có ngưỡng chung; phải tính tới số requests đồng thời, số copies, decoded size và cấu trúc object.

## 4. Phương án B — đọc từng phần như một luồng bytes

Thay vì buffer toàn bộ body, client lấy từng `byte[]` / `Uint8Array`:

```text
HTTP response stream:
  read #1 → 4096 bytes
  read #2 → 139 bytes
  read #3 → 8192 bytes
  ...
  end / error / cancellation
```

**Các con số là minh họa**, không phải kích thước mà server hay giao thức cam kết. Cùng một response có thể được chia khác nhau tùy OS, TLS, HTTP stack, network latency và consumer speed.

### Điều được cải thiện

- Có thể xử lý, ghi ra file hoặc chuyển tiếp dữ liệu **ngay khi có bytes**.
- Dùng bộ nhớ có thể gần như cố định nếu thuật toán không tích lũy toàn bộ content.
- Phù hợp download file lớn, kiểm tra incremental hash, record parser theo dòng, multipart decoder và proxy streaming.
- Có thể hủy giữa chừng theo timeout, lỗi validation, giới hạn dung lượng hoặc yêu cầu người dùng.

### Điều trở nên khó hơn

- Một token JSON, một Unicode code point hoặc một record có thể bị chia giữa các lần đọc.
- Cần giữ **trạng thái parser** qua các buffers.
- Không được xử lý quá nhiều records đồng thời nếu nguồn đến nhanh hơn nơi lưu trữ.
- Phải quan sát **EOF hợp lệ hay lỗi**, xử lý content coding, buffer còn dư, body bị cắt và cleanup connection.

**Đọc từng phần không có nghĩa tự động nhanh hơn:** nếu ứng dụng chờ đủ toàn bộ bytes rồi mới xử lý, chỉ đổi cách đọc mà không đổi thuật toán có thể không mang lại lợi ích về độ trễ nghiệp vụ.

## 5. Phương án C — stream theo dòng: NDJSON/JSON Lines

**NDJSON** (*Newline Delimited JSON*) quy ước mỗi dòng là **một JSON text hợp lệ**, thường dùng newline LF để phân tách records:

```text
{"id":"O-501","status":"created"}
{"id":"O-502","status":"paid"}
{"id":"O-503","status":"pending"}
```

Một response có thể khai báo media type `application/x-ndjson` theo quy ước hệ thống; MIME type này khá phổ biến nhưng **không nên suy rằng mọi API gọi là NDJSON đều dùng chính xác cùng charset, empty-line và error conventions**. Hợp đồng cần nói rõ format, newline, encoding, handling của record cuối, giới hạn kích thước và quy tắc lỗi.

### NDJSON khác một JSON array

Một JSON document dạng array:

```json
[
  {"id":"O-501","status":"created"},
  {"id":"O-502","status":"paid"}
]
```

Một JSON array là **một tài liệu JSON**; parser toàn khối thường cần đọc qua dấu `]` để chắc chắn document hoàn chỉnh. NDJSON có thể phát và parse từng object **ngay khi dòng đầu kết thúc**, không cần chờ toàn bộ report.

| Tiêu chí | JSON array | NDJSON |
|---|---|---|
| Top-level format | Một JSON document chứa array | Nhiều JSON texts, thường một record mỗi dòng |
| Có thể parse từng record sớm? | Có nếu dùng streaming JSON parser phức tạp hơn | Dễ, nếu đã ghép đủ một dòng |
| Ranh giới record | Phân tích cú pháp JSON | Newline theo contract |
| Có cần đóng dấu `]` cuối? | Có đối với array hợp lệ | Không; cần message end hoặc end marker theo contract |
| Một record có thể chứa newline trong chuỗi? | Có newline **escaped** trong JSON string | Cũng có thể dùng `\\n` escaped; **raw literal LF trong JSON string là không hợp lệ** |
| Hợp với dữ liệu hữu hạn/lâu dài? | Thường hữu hạn | Có thể stream nhiều records hoặc lâu dài |

**Đừng gọi `response.json()` trực tiếp trên nhiều dòng NDJSON như một JSON document.** Hai JSON objects nằm cạnh nhau phân cách bằng newline không tự trở thành một JSON value hợp lệ. Phải parse **mỗi dòng** (hoặc dùng NDJSON parser).

## 6. Độ trễ: time-to-first-record khác time-to-complete

Giả sử server tạo 1.000 đơn hàng trong 5 giây:

```mermaid
sequenceDiagram
    participant S as Server
    participant H as HTTP stack/gateway
    participant C as Client
    S->>H: Headers 200, application/x-ndjson
    H-->>C: Headers
    S->>H: Record #1 + LF
    H-->>C: Bytes đến
    Note over C: Nếu stream theo dòng, có thể xử lý #1
    S->>H: Record #2 + LF
    H-->>C: Bytes đến
    Note over C: Tiếp tục xử lý #2
    S->>H: ... Record #1000 + LF
    H-->>C: Bytes đến
    S->>H: Hoàn thành response
    H-->>C: HTTP message/stream end
    Note over C: Biết toàn response đã hoàn tất theo framing
```

| Metric | Đọc toàn bộ | Đọc và parse theo dòng |
|---|---|---|
| Time to headers | Tương tự nếu cùng đường truyền | Tương tự |
| Time to first record xử lý được | Thường đợi toàn response | Có thể ngay khi dòng đầu tới |
| Time to complete | Phụ thuộc server/network/parser | Vẫn cần end-of-stream để biết đủ toàn bộ |
| RAM cho body | Thường O(total body) | Có thể O(max line size + buffers) |
| Độ phức tạp ứng dụng | Thấp | Cao hơn: parser state, retry, partial result |

**Các khoảng thời gian chỉ là hành vi khả dĩ**, không cam kết từng LF lập tức xuất hiện ở browser: buffering của compressor, HTTP stack, proxy hoặc network có thể làm nhiều dòng tới cùng lúc.

## 7. Vì sao một lần `read()` không phải một record?

Một Java `InputStream.read(buffer)` trả **số bytes đã đọc lần này**. Nó không nói:

- “Đây là một HTTP chunk hoàn chỉnh.”
- “Đây là một JSON object.”
- “Đây là một dòng.”
- “Đây là toàn bộ dữ liệu hiện có ở origin.”

Ví dụ content có hai dòng:

```text
{"id":1}\n{"id":2}\n
```

Nó có thể đến qua các buffers:

```text
read #1: {"id":1}\n{"i
read #2: d":2}\n
```

Hoặc:

```text
read #1: {"id":
read #2: 1}
read #3: \n{"id":2}\n
```

**Cùng một content, cách chia read khác nhau.** Parser theo dòng phải nối bytes/characters còn dư và chỉ phát record khi gặp **dấu phân cách logic**.

### Một record có thể lớn hơn buffer

Nếu line dài 100 KB còn buffer `read()` dài 4 KB, parser cần tiếp tục đọc nhiều lần và giữ phần chưa đủ dòng. Nhưng **không để line buffer tăng vô hạn**: giới hạn `maxLineBytes` hoặc `maxLineChars` theo hợp đồng, báo lỗi nếu vượt.

### Một buffer chứa nhiều records

Nếu `read()` trả 16 KB chứa 200 dòng NDJSON ngắn, parser có thể phát 200 records ngay trong cùng lượt đọc. Không bỏ qua những dòng nằm sau newline đầu tiên.

## 8. UTF-8 có thể bị chia giữa hai buffers: lỗi rất dễ gặp

Ký tự tiếng Việt hoặc emoji có nhiều byte UTF-8. Ví dụ `ổ` chiếm **3 byte UTF-8**, emoji `😊` chiếm **4 byte UTF-8**. HTTP buffer có thể kết thúc giữa các bytes của ký tự.

Nếu JavaScript làm:

```javascript
// Sai trong trường hợp UTF-8 code point bị chia giữa hai buffers:
const textPart = new TextDecoder("utf-8").decode(uint8Array);
```

thì mỗi lần decode độc lập có thể thay ký tự dang dở bằng replacement character. **Đúng** là giữ decoder state qua các buffers:

```javascript
const decoder = new TextDecoder("utf-8", { fatal: true });
let text = "";
for (const bytes of byteBuffers) {
  text += decoder.decode(bytes, { stream: true });
}
text += decoder.decode(); // Flush decoder tại end-of-stream.
```

`byteBuffers` là biến dữ liệu minh họa giả sử đã có. Đây là **mẫu hoạt động của decoder**, chưa xử lý newline, giới hạn bộ nhớ hoặc HTTP errors.

### UTF-16 string cũng không bằng UTF-8 byte length

Không suy từ `String.length()` trong Java hoặc `string.length` trong JavaScript để quyết định `Content-Length` hay giới hạn số bytes của line. JavaScript/Java thường đếm UTF-16 code units, không phải bytes UTF-8.

**Một byte-oriented line parser** có thể tìm LF byte `0x0A` trước rồi decode trọn line bằng UTF-8 decoder strict; cách này giúp dễ đặt giới hạn byte và tránh tách code point giữa các buffers. Với NDJSON, ký tự LF phân tách dòng là một byte ASCII rõ ràng trong UTF-8.

## 9. Dòng kết thúc bằng LF, CRLF hay EOF?

Một streaming API phải có quy ước về dấu phân cách:

| Dạng | Bytes | Cách xử lý |
|---|---|---|
| LF | `\\n` / byte 0x0A | Thường dùng với NDJSON |
| CRLF | `\\r\\n` / bytes 0x0D 0x0A | Có thể được line reader hỗ trợ, nếu hợp đồng cho phép |
| Dòng rỗng | LF ngay sau LF hoặc CRLF liên tiếp | Skip/error/heartbeat tùy format, **không tự suy** |
| Dòng cuối không kết thúc bằng newline | EOF sau một JSON text | Chỉ chấp nhận nếu contract cho phép; phải kiểm tra HTTP completeness |
| UTF-8 BOM đầu stream | Bytes EF BB BF | Hợp đồng cần quy định; không mặc định mọi parser cho phép |

Trong nhiều API NDJSON, **LF** được xem là dấu phân cách record; CRLF có thể được chấp nhận theo parser nhưng cần rõ ràng. Dòng rỗng có thể được bỏ qua hoặc xem là lỗi tùy protocol. **Không tái sử dụng parser NDJSON cho SSE**, vì SSE dùng nhiều dòng để tạo **một event** và **dòng trống** mới là dấu phân cách event.

### EOF không phải dấu newline thứ hai

Nếu HTTP stream kết thúc hợp lệ ngay sau một JSON text chưa có LF, có hai lựa chọn thiết kế:

1. **Chấp nhận** final record ở EOF nếu hợp đồng cho phép và JSON parser xác nhận cú pháp.
2. **Từ chối** vì mỗi record phải có LF và thiếu LF cuối nghĩa stream incomplete theo contract.

Không có câu trả lời duy nhất cho mọi line-delimited format. **Phải tách “HTTP framing hoàn tất” khỏi “hợp đồng bản ghi hoàn tất”.**

## 10. Stream theo dòng có phù hợp CSV, SSE và JSON array không?

### NDJSON / JSON Lines

Mỗi dòng có một JSON value. Nếu writer chọn object một dòng, client nhận một record/dòng sau khi parse. Chuỗi JSON có newline logic phải được escape bằng `\\n`, không chứa raw LF.

### CSV

**Không phải lúc nào một physical line là một CSV record.** CSV hỗ trợ field được quote chứa newline; record có thể kéo dài qua nhiều dòng vật lý:

```text
id,description
1,"Dòng thứ nhất
dòng thứ hai"
2,"Một dòng"
```

Một parser CSV đúng cần theo dõi trạng thái quote/escape, không đơn giản lấy `BufferedReader.readLine()` rồi coi từng dòng là một record CSV hoàn chỉnh.

### SSE — Server-Sent Events

`text/event-stream` dùng định dạng:

```text
event: order.updated
id: 102
data: {"id":"O-501","status":"paid"}

: heartbeat

event: order.updated
data: {"id":"O-502","status":"shipped"}

```

Với SSE, một **event** có thể có nhiều dòng `data:`, `id:`, `event:`, `retry:`; **dòng trống** mới có ý nghĩa kết thúc nhóm event. Các dòng bắt đầu bằng `:` thường là comments/heartbeats. Browser `EventSource` có sẵn parser SSE và cơ chế reconnect, khác NDJSON client tự viết.

### JSON array document

Một JSON array có thể được parse tăng dần bằng **streaming JSON parser** hỗ trợ state/grammar JSON, nhưng không thể chỉ split theo newline. JSON có thể có whitespace/newline trong nhiều vị trí, object lồng nhau và dấu phẩy.

**Chọn parser theo media type/hợp đồng**, không phải theo thói quen “đọc từng dòng” cho mọi định dạng text.

## 11. So sánh quyết định kiến trúc

| Yêu cầu | Đọc toàn bộ | Incremental bytes | NDJSON line streaming |
|---|---|---|---|
| API trả JSON nhỏ | **Ưu tiên đơn giản** | Có thể nhưng phức tạp không cần thiết | Không cần đổi format |
| File PDF/video lớn | Tốn RAM nếu giữ toàn bộ | **Rất phù hợp** để ghi file | Không thích hợp |
| Báo cáo nhiều record JSON | Có thể rất tốn RAM | Nền tảng để parser tăng dần | **Phù hợp** nếu API hỗ trợ NDJSON |
| UI cập nhật khi từng kết quả đến | Chờ toàn bộ | Cần thêm parser record | Có thể cập nhật từng line |
| SSE lâu dài | Không phù hợp đợi toàn bộ | Có thể xây parser SSE | SSE khác NDJSON, dùng parser riêng |
| Hash/digest toàn file | Có thể hash sau khi tải | Hash dần khi nhận bytes | Không buộc theo dòng |
| JSON object/array lồng nhau | Thuận tiện | Cần streaming JSON parser | Không thể đổi thành NDJSON nếu contract là JSON document |
| Cần kiểm tra toàn vẹn trước commit | Thuận tiện | Có thể spool/hash rồi commit cuối | Cần staged results/rollback hoặc marker tổng kết |
| Muốn giới hạn RAM | Khó hơn | **Tốt nếu buffer bounded** | **Tốt nếu max line bounded** |

**Hãy chọn ở hai tầng độc lập:** cách lấy bytes (**buffer all** hay **incremental**) và cách parse representation (**JSON document**, **NDJSON**, **CSV**, **SSE**, **multipart**...). Không cần thay đổi endpoint thành NDJSON nếu chỉ muốn download một file lớn theo luồng.

## 12. HTTP/1.1: Content-Length, chunked và close-delimited có ảnh hưởng gì?

HTTP framing quyết định **message boundary**, không quyết định ứng dụng phải buffer hay stream:

| Response HTTP/1.1 | Message kết thúc khi nào? | Có thể đọc tăng dần không? |
|---|---|---|
| `Content-Length: N` hợp lệ | Đọc đúng N byte content | **Có**, đọc 4 KB mỗi lần chẳng hạn |
| `Transfer-Encoding: chunked` | Last chunk size 0 và trailer section kết thúc | **Có**, HTTP library dechunk khi nhận |
| Response close-delimited | Connection đóng | **Có**, nhưng khó biết body nghiệp vụ bị cắt cụt nếu thiếu kiểm chứng độc lập |
| HEAD, `1xx`, `204`, `304` | Kết thúc ở headers | **Không có body** để stream |
| `205` | Không tạo content, zero length theo quy tắc | Không có nội dung nghiệp vụ để stream |
| `2xx` của CONNECT H1 | Chuyển sang tunnel sau headers | Byte sau đó không phải HTTP response body thông thường |

### Chunked không bắt buộc để streaming

**Sai:** “Muốn client stream thì response bắt buộc dùng `Transfer-Encoding: chunked`.”

**Đúng:** nếu server biết chính xác tổng byte count, nó vẫn có thể phát dần bytes trong response có `Content-Length`; client vẫn đọc qua nhiều lần `read()`. H1 chunked là một lựa chọn khi tổng body length chưa biết trước.

### Ví dụ chunked wire vs NDJSON lines

Giả sử có hai dòng:

```text
{"id":1}\n{"id":2}\n
```

Server có thể đóng content thành một chunk, hai chunk, hoặc ba chunk tùy HTTP stack. **Chia hai records không có nghĩa phải tạo hai HTTP chunks.**

### Trong HTTP/2/3

H2/H3 không dùng H1 chunked. DATA frames và stream end đảm nhiệm framing; streaming application vẫn hoạt động bình thường, và một DATA frame không tương đương một NDJSON line.

## 13. HTTP/2 và HTTP/3: streaming không phụ thuộc chunked

Với HTTP/2, một request/response dùng **stream** riêng và trao đổi HEADERS/DATA frames. Với HTTP/3, HTTP message được gửi trên **QUIC request stream**. Một HTTP response có thể truyền DATA từng phần, sau đó báo stream end hợp lệ.

```mermaid
sequenceDiagram
    participant C as HTTP/2 client
    participant S as HTTP/2 server
    C->>S: HEADERS :method=GET, :path=/v1/orders/export, END_STREAM
    S-->>C: HEADERS :status=200, content-type=application/x-ndjson
    S-->>C: DATA: bytes phần 1
    Note over C: Có thể chưa đủ dòng NDJSON
    S-->>C: DATA: bytes phần 2
    Note over C: Ghép đủ dòng, xử lý record
    S-->>C: DATA: bytes cuối + END_STREAM
    Note over C: HTTP stream kết thúc hợp lệ
```

| Khía cạnh | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Cách đánh dấu body end thông thường | CL/chunked/close theo quy tắc | Stream end/`END_STREAM` | QUIC stream end hợp lệ |
| Có `Transfer-Encoding: chunked`? | Có trong trường hợp phù hợp | **Không** | **Không** |
| Client incremental read? | Có | Có | Có |
| Hỗ trợ multiplex nhiều requests trên một connection? | Không theo cơ chế H2/H3 | Có | Có |
| Có `Content-Encoding: gzip/br`? | Có | Có | Có |
| Có thể nhận nửa dòng NDJSON trong một buffer? | Có | Có | Có |

**Không nhầm DATA frame với NDJSON line.** H2/H3 stream framing giúp HTTP stack biết byte nào thuộc response; parser ứng dụng vẫn phải ghép bytes theo dấu phân cách nội dung. Một gateway chuyển HTTP/2 sang H1 có thể **reframe** thành chunked, nhưng không được giữ `Transfer-Encoding: chunked` trong message H2/H3.

### Head-of-line blocking và ứng dụng

HTTP/2 multiplex streams trên một TCP connection; các luồng có thể còn chịu ảnh hưởng khi TCP mất gói. HTTP/3 dựa trên QUIC và có cơ chế giảm head-of-line blocking giữa các streams ở tầng transport. **Điều này không biến mỗi Data frame thành một record và không làm mất nhu cầu backpressure, giới hạn hay timeout trong parser ứng dụng.**

## 14. Java HttpClient: đọc toàn bộ bằng `BodyHandlers.ofString()`

Đây là một chương trình Java 11+ độc lập gọi endpoint trả JSON array nhỏ:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class ReadAllJsonDemo {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("http://127.0.0.1:8100/json"))
            .timeout(Duration.ofSeconds(15))
            .header("Accept", "application/json")
            .GET()
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() != 200) {
            throw new IllegalStateException(
                "HTTP " + response.statusCode());
        }
        System.out.println("Body characters: " + response.body().length());
        System.out.println(response.body());
        // Parse cả JSON document theo schema bằng JSON library khi cần.
    }
}
```

**Điều cần hiểu:**

- `send(...)` với `ofString()` trả kết quả sau khi body handler đã xử lý xong body.
- `response.body().length()` đếm **UTF-16 code units**, không phải HTTP content bytes.
- `ofString()` không tự parse JSON thành business objects; nó trả một `String`.
- Với body lớn hoặc vô hạn, handler đọc toàn bộ có thể chiếm quá nhiều RAM hoặc **không hoàn thành**.

Đối với JSON document nhỏ, cách này thường **đơn giản và phù hợp**. Đối với nhiều triệu records, cần cân nhắc stream hoặc paginated API.

## 15. Java HttpClient: đọc dần bytes qua `ofInputStream()`

Một API download file lớn không cần lưu toàn bộ body trong RAM. Java 11+ có thể chọn `BodyHandlers.ofInputStream()` để lấy luồng response và ghi ra file:

```java
import java.io.InputStream;
import java.io.OutputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;

public class StreamDownloadDemo {
    private static final long MAX_BYTES = 100L * 1024 * 1024;

    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .build();
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("http://127.0.0.1:8100/file"))
            .timeout(Duration.ofSeconds(30))
            .GET().build();

        HttpResponse<InputStream> response = client.send(
            request, HttpResponse.BodyHandlers.ofInputStream());
        if (response.statusCode() != 200) {
            try (InputStream ignored = response.body()) {
                // Đóng luồng lỗi để giải phóng resource.
            }
            throw new IllegalStateException(
                "HTTP " + response.statusCode());
        }

        Path output = Path.of("download.part"); // File thực hành tạm.
        long received = 0;
        try (InputStream body = response.body();
             OutputStream out = Files.newOutputStream(output)) {
            byte[] buffer = new byte[8192];
            int count;
            while ((count = body.read(buffer)) != -1) {
                received += count;
                if (received > MAX_BYTES) {
                    throw new IllegalStateException("File too large");
                }
                out.write(buffer, 0, count);
            }
        }
        System.out.println("Received bytes: " + received);
        // Chỉ đổi tên .part thành file chính sau khi kiểm tra
        // checksum/length/version theo contract.
    }
}
```

### Điểm mạnh và giới hạn

- Luồng có **buffer cố định** 8 KiB; body không cần nằm toàn bộ trong RAM.
- `read(buffer)` có thể trả **ít hơn 8192 byte**; xử lý đúng `count`.
- `count == -1` là end của luồng đã được HTTP stack trình bày, cần phân biệt kết thúc hợp lệ với exception.
- Lỗi I/O hoặc vượt giới hạn khiến chương trình **không được coi file đã hoàn tất**. Giữ file `.part` để xử lý/cleanup theo policy.
- Khi body có content coding được HTTP client tự giải mã, số byte ứng dụng ghi có thể là **decoded**; không tự so nó với `Content-Length` của encoded representation nếu chưa xác định tầng API trả bytes.

**Lưu ý production:** sau khi lỗi, phải xóa/quarantine file tạm theo policy, không công bố partial file như bản hoàn chỉnh; giới hạn trên file, timeout, kiểm tra MIME/checksum/ETag và chống path traversal khi lấy tên file từ header. Đoạn demo không tự động xử lý toàn bộ nghiệp vụ đó.

## 16. Java: đọc NDJSON bằng `BufferedReader.readLine()`

Với stream **UTF-8 NDJSON**, Java có thể kết hợp `ofInputStream()` và `InputStreamReader`:

```java
import java.io.BufferedReader;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class NdjsonLinesDemo {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("http://127.0.0.1:8100/ndjson"))
            .timeout(Duration.ofSeconds(20))
            .header("Accept", "application/x-ndjson")
            .GET()
            .build();

        HttpResponse<InputStream> response = client.send(
            request, HttpResponse.BodyHandlers.ofInputStream());

        try (InputStream body = response.body()) {
            if (response.statusCode() != 200) {
                throw new IllegalStateException(
                    "HTTP " + response.statusCode());
            }
            try (BufferedReader reader = new BufferedReader(
                    new InputStreamReader(
                        body, StandardCharsets.UTF_8))) {
                String line;
                long recordCount = 0;
                while ((line = reader.readLine()) != null) {
                    if (line.isEmpty()) continue; // Chỉ khi contract cho phép.
                    recordCount++;
                    System.out.println("Record " + recordCount + ": " + line);
                    // Parse mỗi line bằng JSON library và validate schema.
                }
            }
        }
    }
}
```

### `readLine()` giúp và không giúp điều gì?

**Nó giúp**:

- Ghép ký tự qua các buffers mà `InputStreamReader` giải mã.
- Đọc một dòng text qua LF, CR hoặc CRLF theo quy tắc `BufferedReader`.
- Tránh phải tự giữ bytes qua từng lần `read()` trong ví dụ nhỏ.

**Nó không giúp**:

- Giới hạn số byte/ký tự của **một dòng cực dài** trước khi tạo String.
- Phân biệt các kiểu encoding lỗi nghiêm ngặt nếu bạn cần UTF-8 decoder cấu hình `REPORT`.
- Xác định NDJSON line đó có JSON hợp lệ hoặc schema đúng hay không.
- Biết stream bị server đóng sớm **nhưng framing close-delimited vẫn hoàn tất**, hoặc thiếu bản ghi nghiệp vụ.
- Bảo đảm một physical CSV line tương đương một CSV record.

Vì vậy ví dụ này **chỉ phù hợp nguồn dữ liệu tin cậy hoặc payload đã giới hạn**. Với input không tin cậy, cần parser bounded ở mức byte, giới hạn tổng body, timeout và chính sách lỗi.

## 17. Java: parser NDJSON có giới hạn byte và decode UTF-8 nghiêm ngặt

Đoạn sau là một **mẫu parser streaming tự chứa** dành cho nội dung NDJSON UTF-8, nhận `InputStream` đã được HTTP stack gỡ transfer framing. Nó không tự parse JSON schema; nó phát **mỗi dòng** cho callback.

### Hợp đồng của parser

- Byte phân cách là LF `0x0A`; nếu có CR ngay trước LF, bỏ một CR để hỗ trợ CRLF.
- Bỏ dòng rỗng theo **quy ước minh họa** (có thể đổi thành lỗi).
- Chấp nhận dòng cuối không LF nếu HTTP stream **kết thúc bình thường** theo tầng bên dưới.
- Giới hạn tổng content **20 MiB** và độ dài mỗi line **64 KiB**, tính theo bytes.
- Dùng decoder UTF-8 với hành vi **báo lỗi** khi gặp malformed bytes.
- Không giả định HTTP chunk/buffer có ý nghĩa bản ghi.

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.util.function.Consumer;

public class BoundedNdjsonReader {
    private static final long MAX_TOTAL_BYTES = 20L * 1024 * 1024;
    private static final int MAX_LINE_BYTES = 64 * 1024;

    public static long readLines(InputStream in, Consumer<String> onLine)
            throws IOException {
        byte[] buffer = new byte[4096];
        ByteArrayOutputStream line = new ByteArrayOutputStream(256);
        long totalBytes = 0;
        long records = 0;

        int n;
        while ((n = in.read(buffer)) != -1) {
            totalBytes += n;
            if (totalBytes > MAX_TOTAL_BYTES) {
                throw new IOException("NDJSON body too large");
            }
            for (int i = 0; i < n; i++) {
                int b = buffer[i] & 0xff;
                if (b == 0x0A) { // LF
                    String text = decodeLine(line.toByteArray());
                    line.reset();
                    if (!text.isEmpty()) {
                        onLine.accept(text);
                        records++;
                    }
                } else {
                    if (line.size() >= MAX_LINE_BYTES) {
                        throw new IOException("NDJSON line too long");
                    }
                    line.write(b);
                }
            }
        }

        // Nếu hợp đồng chấp nhận JSON cuối không kèm LF:
        if (line.size() > 0) {
            String last = decodeLine(line.toByteArray());
            if (!last.isEmpty()) {
                onLine.accept(last);
                records++;
            }
        }
        return records;
    }

    private static String decodeLine(byte[] raw) throws IOException {
        int len = raw.length;
        if (len > 0 && raw[len - 1] == 0x0D) {
            len--; // CR trước LF hoặc EOF.
        }
        try {
            return StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(ByteBuffer.wrap(raw, 0, len))
                .toString();
        } catch (CharacterCodingException error) {
            throw new IOException("Invalid UTF-8 NDJSON line", error);
        }
    }
}
```

Sử dụng với Java HttpClient:

```java
HttpResponse<InputStream> response = client.send(
    request, HttpResponse.BodyHandlers.ofInputStream());
try (InputStream body = response.body()) {
    if (response.statusCode() != 200) {
        throw new IllegalStateException("HTTP " + response.statusCode());
    }
    long records = BoundedNdjsonReader.readLines(body, line -> {
        // JSON library: parse và validate đúng một JSON text.
        System.out.println(line);
    });
    System.out.println("Records: " + records);
}
```

Đây là **mảnh code sử dụng** với `client`, `request` đã khởi tạo. `Consumer.accept` có thể ném unchecked exception; ứng dụng phải coi lỗi xử lý bản ghi là lỗi của operation và **dừng/đóng luồng đúng cách**. Trong môi trường production, chỉ tăng bộ đếm sau khi record **được xác nhận xử lý thành công** theo thiết kế.

### Vì sao cách này an toàn hơn `readLine()` không giới hạn?

Một dòng dài bất thường bị từ chối khi đạt giới hạn bytes, **trước khi** chương trình phải tạo một String khổng lồ. Parser không decode riêng từng buffer, nên không làm hỏng một ký tự UTF-8 bị chia giữa buffers. Nó phân biệt **dòng logic** với lần nhận byte.

**Những giới hạn còn lại:** ví dụ chưa parse JSON, chưa có checksum/end marker, không kiểm tra tổng số records kỳ vọng, không thực hiện resume/retry, không giới hạn thời gian trực tiếp và không giải `Content-Encoding`. Phải tích hợp cùng HTTP client và hợp đồng ứng dụng đầy đủ.

## 18. Java HttpClient `BodyHandlers.ofLines()` và các dạng stream khác

Java HttpClient có handler chuyên dụng để lấy **stream các dòng text**:

```java
HttpResponse<java.util.stream.Stream<String>> response =
    client.send(request, HttpResponse.BodyHandlers.ofLines());

try (java.util.stream.Stream<String> lines = response.body()) {
    if (response.statusCode() != 200) {
        throw new IllegalStateException(
            "HTTP " + response.statusCode());
    }
    lines.forEach(line -> {
        // Line-oriented logic; parser JSON/schema nếu NDJSON.
        System.out.println(line);
    });
}
```

**Đây là mảnh code** dùng biến `client`/`request` đã tạo. Handler dòng có thể tiện cho dữ liệu text, nhưng **không tự biến dòng thành NDJSON object hoặc xử lý backpressure nghiệp vụ thay ứng dụng**. Nếu cần giới hạn byte mỗi dòng trước cấp phát, kiểm soát charset decoder đặc biệt hay truyền binary, nên chọn `ofInputStream()` và parser phù hợp.

### `BodyHandlers.ofPublisher()`

Một phương án khác là nhận body dưới dạng `Flow.Publisher<List<ByteBuffer>>` để tiêu thụ theo cơ chế **Reactive Streams-style demand**. Phương án này phù hợp một số pipeline reactive hoặc integration framework, nhưng phức tạp hơn:

- Subscriber phải yêu cầu số items và xử lý `onNext/onError/onComplete` đúng hợp đồng.
- Mỗi `ByteBuffer` **không phải một record**.
- Cancellation và publisher/subscriber lifecycle phải rõ ràng.
- Cần giới hạn số records đang xử lý và chiến lược giao cho downstream.

Không phải ứng dụng nào cũng cần publisher: `ofInputStream()` cùng vòng đọc tuần tự có thể đã đủ để tránh buffer toàn body.

## 19. Java HttpServer: phát JSON, NDJSON và SSE trên localhost

Để thực hành, tạo JDK HTTP server lắng nghe **loopback** `127.0.0.1:8100` với bốn routes: `/json` trả JSON array ngắn, `/file` trả bytes giả lập tệp, `/ndjson` stream từng dòng NDJSON, `/events` gửi SSE.

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public class StreamingDemoServer {
    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 8100), 0);
        server.createContext("/json", StreamingDemoServer::json);
        server.createContext("/ndjson", StreamingDemoServer::ndjson);
        server.createContext("/events", StreamingDemoServer::events);
        server.createContext("/file", StreamingDemoServer::file);
        server.start();
        System.out.println("Server: http://127.0.0.1:8100");
    }

    private static boolean allowGet(HttpExchange ex)
            throws IOException {
        if ("GET".equals(ex.getRequestMethod())) return true;
        ex.getResponseHeaders().set("Allow", "GET");
        ex.sendResponseHeaders(405, -1);
        ex.close();
        return false;
    }

    private static void json(HttpExchange ex) throws IOException {
        if (!allowGet(ex)) return;
        byte[] data = ("[{\"id\":\"O-501\",\"status\":\"created\"}," +
                       "{\"id\":\"O-502\",\"status\":\"paid\"}]")
            .getBytes(StandardCharsets.UTF_8);
        try {
            ex.getResponseHeaders().set(
                "Content-Type", "application/json; charset=utf-8");
            ex.getResponseHeaders().set("Cache-Control", "no-store");
            ex.sendResponseHeaders(200, data.length);
            try (OutputStream out = ex.getResponseBody()) {
                out.write(data);
            }
        } finally {
            ex.close();
        }
    }

    private static void file(HttpExchange ex) throws IOException {
        if (!allowGet(ex)) return;
        // Nội dung giả để thử download tăng dần, không phải file thật.
        byte[] bytes = new byte[16 * 1024];
        for (int i = 0; i < bytes.length; i++) {
            bytes[i] = (byte) (i % 251);
        }
        try {
            ex.getResponseHeaders().set(
                "Content-Type", "application/octet-stream");
            ex.getResponseHeaders().set("Cache-Control", "no-store");
            ex.sendResponseHeaders(200, bytes.length);
            try (OutputStream out = ex.getResponseBody()) {
                out.write(bytes);
            }
        } finally {
            ex.close();
        }
    }

    private static void ndjson(HttpExchange ex) throws IOException {
        if (!allowGet(ex)) return;
        String all =
            "{\"id\":\"O-501\",\"note\":\"Cảm ơn\"}\n" +
            "{\"id\":\"O-502\",\"status\":\"paid\"}\n" +
            "{\"id\":\"O-503\",\"status\":\"shipped\"}\n";
        byte[] bytes = all.getBytes(StandardCharsets.UTF_8);
        int split = ("{\"id\":\"O-501\",\"note\":\"C")
            .getBytes(StandardCharsets.UTF_8).length + 1;

        try {
            ex.getResponseHeaders().set(
                "Content-Type", "application/x-ndjson; charset=utf-8");
            ex.getResponseHeaders().set("Cache-Control", "no-store");
            // JDK HttpServer: 0 = chunked H1; chưa biết total length.
            ex.sendResponseHeaders(200, 0);
            try (OutputStream out = ex.getResponseBody()) {
                // Cắt cố ý giữa UTF-8 bytes của ký tự 'ả'.
                out.write(bytes, 0, split);
                out.flush();
                sleepBriefly();
                out.write(bytes, split, bytes.length - split);
                out.flush();
            }
        } finally {
            ex.close();
        }
    }

    private static void events(HttpExchange ex) throws IOException {
        if (!allowGet(ex)) return;
        try {
            ex.getResponseHeaders().set(
                "Content-Type", "text/event-stream; charset=utf-8");
            ex.getResponseHeaders().set("Cache-Control", "no-store");
            ex.sendResponseHeaders(200, 0);
            try (OutputStream out = ex.getResponseBody()) {
                String first = "id: 101\n" +
                    "event: order.updated\n" +
                    "data: {\"id\":\"O-501\",\"status\":\"paid\"}\n\n";
                String second = ": heartbeat\n\n" +
                    "id: 102\n" +
                    "event: order.updated\n" +
                    "data: {\"id\":\"O-502\",\"status\":\"shipped\"}\n\n";
                out.write(first.getBytes(StandardCharsets.UTF_8));
                out.flush();
                sleepBriefly();
                out.write(second.getBytes(StandardCharsets.UTF_8));
                out.flush();
            }
        } finally {
            ex.close();
        }
    }

    private static void sleepBriefly() throws IOException {
        try {
            Thread.sleep(250);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IOException("Demo interrupted", e);
        }
    }
}
```

### Ba điểm cần nhìn thấy

1. `/json` có body **JSON document** và CL cố định, thuận tiện `response.json()`.
2. `/ndjson` gửi content ở hai lần `write()`, **cố tình chia giữa các byte của ký tự `ả`**. Client phải ghép/giải mã UTF-8 đúng, rồi parse **ba dòng NDJSON**.
3. `/events` gửi **hai SSE events** với một comment heartbeat, **không** phải ba NDJSON records. Browser `EventSource` là lựa chọn phù hợp khi ứng dụng cần SSE.

**Không được suy từ hai lần `out.write()` rằng HTTP stack sẽ tạo đúng hai HTTP chunks hoặc client sẽ nhận hai lần read tương ứng.** Chunk/frame boundaries, buffering và flush phụ thuộc implementation.

### Giới hạn của server thử nghiệm

Server dùng nội dung giả và chỉ lắng nghe loopback, không có TLS, xác thực, concurrency strategy, quotas hoặc shutdown mềm. `Thread.sleep()` chỉ minh họa khoảng cách thời gian; không nên khóa thread server dài hạn trong hệ thống nhiều client. Với SSE production, thường cần stream sống lâu, keep-alive, reconnect, authorization và connection limits.

## 20. Chạy thử Java server và quan sát bằng curl

Lưu thành `StreamingDemoServer.java` trong môi trường học riêng:

```bash
javac --add-modules jdk.httpserver StreamingDemoServer.java
java --add-modules jdk.httpserver StreamingDemoServer
```

Ở terminal khác:

```bash
# Một JSON document toàn bộ:
curl --http1.1 -i http://127.0.0.1:8100/json

# NDJSON: -N / --no-buffer giúp curl không buffer output stdout:
curl --http1.1 -N -i http://127.0.0.1:8100/ndjson

# SSE: nhận các dòng event và heartbeat:
curl --http1.1 -N -i http://127.0.0.1:8100/events

# Quan sát headers và connection:
curl --http1.1 -v -N http://127.0.0.1:8100/ndjson
```

PowerShell 5.1 có thể dùng `curl` làm alias của `Invoke-WebRequest`. Để dùng đúng curl đã cài:

```powershell
curl.exe --http1.1 -N -i http://127.0.0.1:8100/ndjson
curl.exe --http1.1 -N -i http://127.0.0.1:8100/events
```

**`curl -N` không buộc server, proxy hoặc mạng phải flush mỗi record ngay lập tức.** Nó chủ yếu tắt buffering của **curl output**. Với ứng dụng thực, cần kiểm tra cả server flush, content coding, reverse proxy buffering và network.

### Vì sao không so số dòng với số chunks?

`curl` thường đã gỡ H1 chunked khi hiển thị content. Nếu dùng `--raw` để nhìn chunk framing trong môi trường test, hãy hiểu đó là **byte HTTP transfer coding**, không phải JSON/NDJSON đã parse. Tránh in raw binary/gzip lên terminal và không đưa credential vào trace `-v` công khai.

## 21. Browser Fetch: xử lý NDJSON theo dòng qua `ReadableStream`

Trong browser hiện đại, `fetch()` cho phép đọc response body từ `response.body.getReader()`. Ví dụ dưới **ghép dần UTF-8 text** và chỉ parse khi đủ một dòng NDJSON:

```javascript
async function consumeNdjson(url, onRecord, signal) {
  const response = await fetch(url, {
    headers: { Accept: "application/x-ndjson" },
    signal
  });
  if (response.status !== 200) {
    throw new Error("Unexpected HTTP " + response.status);
  }
  if (!response.body) {
    throw new Error("Streaming body unavailable");
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder("utf-8", { fatal: true });
  const MAX_PENDING_CHARS = 64 * 1024;
  const MAX_TOTAL_BYTES = 20 * 1024 * 1024;
  let pending = "";
  let receivedBytes = 0;
  let records = 0;

  async function emit(rawLine) {
    const line = rawLine.endsWith("\r")
      ? rawLine.slice(0, -1) : rawLine;
    if (line.length > MAX_PENDING_CHARS) {
      throw new Error("NDJSON line too long");
    }
    if (line === "") return; // Chỉ nếu contract cho phép dòng rỗng.
    const record = JSON.parse(line);
    await onRecord(record);  // Chờ downstream xử lý: backpressure.
    records++;
  }

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      receivedBytes += value.byteLength;
      if (receivedBytes > MAX_TOTAL_BYTES) {
        throw new Error("Stream too large");
      }

      // Giữ decoder state nếu UTF-8 code point bị chia giữa buffers.
      pending += decoder.decode(value, { stream: true });
      let newline;
      while ((newline = pending.indexOf("\n")) !== -1) {
        const line = pending.slice(0, newline);
        pending = pending.slice(newline + 1);
        await emit(line);
      }
      if (pending.length > MAX_PENDING_CHARS + 1) {
        throw new Error("Partial NDJSON line too long");
      }
    }

    pending += decoder.decode(); // Flush UTF-8 decoder.
    if (pending !== "") {
      await emit(pending); // Hợp đồng ví dụ chấp nhận EOF không LF.
    }
    return records;
  } catch (error) {
    try {
      await reader.cancel(error);
    } catch {
      // Giữ lỗi gốc của stream/parse.
    }
    throw error;
  } finally {
    reader.releaseLock();
  }
}

// Ví dụ gọi trong một event handler/async context:
const controller = new AbortController();
consumeNdjson("/ndjson", async record => {
  console.log("Record:", record.id);
}, controller.signal).catch(console.error);

// Khi người dùng hủy, gọi controller.abort() trong event handler.
```

### Đúng ở những điểm nào?

1. **Không parse mỗi `Uint8Array` như JSON**: giữ `pending` giữa các lần đọc.
2. **Không decode mỗi buffer độc lập**: `TextDecoder(..., {stream:true})` giữ bytes UTF-8 chưa đầy đủ.
3. **Không mất dòng trong cùng buffer**: vòng `while` xử lý mọi LF đã nhận.
4. **Hỗ trợ CRLF**: bỏ một CR cuối dòng khi có.
5. **Có giới hạn**: tổng bytes và chiều dài dòng, không để một record cực lớn tăng RAM vô hạn.
6. **Có backpressure mức ứng dụng**: `await onRecord(record)` làm parser chờ downstream trước khi gọi `reader.read()` tiếp.
7. **Có hủy/cleanup**: `AbortController`, `reader.cancel()` khi lỗi và `releaseLock()`.

### Giới hạn phải hiểu rõ

- `MAX_TOTAL_BYTES` đếm bytes mà **Fetch stream trả cho JavaScript**; browser có thể đã tự giải `Content-Encoding`. Nó **không nhất thiết là bytes gzip/br trên mạng**.
- `MAX_PENDING_CHARS` giới hạn **UTF-16 code units**, không phải UTF-8 bytes. Muốn policy dựa trên byte length từng line chính xác, triển khai bounded byte parser hoặc dùng `TextEncoder` với giới hạn phù hợp.
- Parser chỉ xử lý cú pháp JSON cho mỗi dòng; production cần **validate schema, business status, tổng records, retry/cancel policy**.
- Nếu callback `onRecord` có side effect không idempotent, cần thiết kế duplicate handling; `await` không tự bảo đảm “exactly once”.
- Một response `200` có thể kết thúc sớm theo close-delimited H1 mà tầng HTTP không biết thiếu records; cần kiểm chứng mức nghiệp vụ độc lập.

### Cảnh báo về `AbortController`

Khi hủy, các thao tác đọc có thể reject bằng lỗi abort; đó là một trạng thái hủy **có chủ đích**, không tự động là HTTP `500`. Nếu user đã hủy, tránh tiếp tục lưu/tích lũy records như thể stream hoàn chỉnh.

## 22. Browser SSE: dùng `EventSource` thay vì split từng newline

Nếu API thực sự dùng SSE, browser có parser thích hợp:

```javascript
const source = new EventSource("/events");

source.addEventListener("order.updated", event => {
  const order = JSON.parse(event.data);
  console.log("Order event:", order.id, order.status);
});

source.onerror = () => {
  console.warn("SSE disconnected; browser may reconnect");
};

// Khi rời trang hoặc không cần theo dõi nữa:
// source.close();
```

### SSE khác NDJSON thế nào?

| Tiêu chí | NDJSON | SSE |
|---|---|---|
| Media type thường dùng | `application/x-ndjson` | `text/event-stream` |
| Đơn vị record/event | Một JSON text / dòng | Một nhóm fields kết thúc bằng dòng trống |
| Dữ liệu một event nhiều dòng? | JSON literal newline phải escape | Có thể có nhiều dòng `data:` |
| Browser API sẵn có | Có thể dùng `fetch()` và parser NDJSON | `EventSource` |
| Reconnect tự động | Ứng dụng tự thiết kế | EventSource có cơ chế reconnect |
| Resume token | Contract riêng (cursor/ID) | Có trường `id` và `Last-Event-ID` theo quy tắc SSE |
| Kết thúc response | HTTP end theo framing | HTTP end có thể kích hoạt reconnect tùy client |

**SSE vẫn là HTTP response content**, không phải WebSocket. Phần data là text; một SSE event có thể chứa JSON string để handler parse. EventSource thường dùng GET; việc gửi custom authorization headers không tiện như `fetch` và cần thiết kế authentication/CORS phù hợp.

### Demo server kết thúc sau hai events

Ví dụ JDK server mục 19 cố tình đóng `/events` sau hai events. **EventSource có thể tự reconnect** nếu trang còn lắng nghe; điều đó là hành vi của SSE client, không phải server gửi mãi. Với demo, hãy gọi `source.close()` sau khi đã quan sát đủ dữ liệu để tránh lặp requests.

## 23. Backpressure: khi downstream chậm hơn upstream

Một stream không giúp tiết kiệm RAM nếu ứng dụng vẫn nhận và tích lũy dữ liệu vô hạn. **Backpressure** là cơ chế khiến phía upstream **chậm lại** hoặc dừng đưa thêm dữ liệu khi downstream chưa theo kịp.

```mermaid
flowchart LR
    A["HTTP server phát records"] --> B["Network / HTTP stack"]
    B --> C["Client parser NDJSON"]
    C --> D["Validate record"]
    D --> E["Database / UI"]
    E -. "Chậm / queue đầy" .-> D
    D -. "Chờ trước record tiếp" .-> C
    C -. "Giảm demand/read rate" .-> B
```

### Ví dụ

Server phát 10.000 records/giây, database chỉ ghi được 1.000 records/giây. Nếu parser nhận mọi record rồi đưa ngay vào **unbounded queue**, queue tăng khoảng 9.000 records/giây, cuối cùng có thể làm cạn RAM.

Các chiến lược:

- **Synchronous/await downstream**: xử lý và xác nhận record trước khi đọc record tiếp theo.
- **Bounded queue**: giới hạn số record đang đợi; block/throttle khi đầy.
- **Reactive demand**: subscriber yêu cầu thêm items theo khả năng xử lý.
- **Batch có giới hạn**: ghi 100–500 records/batch tùy benchmark, không tích toàn bộ báo cáo.
- **Rate limit và circuit breaker** ở nguồn hoặc gateway khi hệ thống downstream quá tải.

**Lưu ý:** `await onRecord(...)` là backpressure **ở mức ứng dụng JS**; việc nó tác động tới TCP receive window, H2/H3 flow control hoặc upstream server còn phụ thuộc browser, HTTP stack và buffering ở các hop. Không được hứa mỗi record khiến server lập tức chờ đúng một record.

### Không dùng `flush()` như “bảo đảm giao hàng”

Server gọi `OutputStream.flush()` có thể đẩy dữ liệu khỏi buffer đang quản lý, nhưng **không bảo đảm** client đã nhận, parse hoặc commit record. Ghi nhận hoàn tất nghiệp vụ cần ACK/cursor/transaction theo hợp đồng nếu có.

## 24. Streaming và nén gzip/br: nội dung đến nhanh hay chậm?

Một response có thể vừa dùng content compression vừa stream:

```http
HTTP/1.1 200 OK
Content-Type: application/x-ndjson
Content-Encoding: gzip
Transfer-Encoding: chunked

[các HTTP chunks chứa bytes của gzip stream]
```

Đây là **sơ đồ**, không phải raw chunked message. Thứ tự xử lý bên nhận:

```mermaid
flowchart LR
    A["H1 chunked gzip bytes"] --> B["HTTP dechunk"]
    B --> C["Gzip content decoder"]
    C --> D["UTF-8 decoder có state"]
    D --> E["Line splitter"]
    E --> F["NDJSON JSON/schema parser"]
```

Nén có thể giảm bandwidth nhưng **tăng buffering và thời gian tới record đầu tiên**:

- Compressor có thể giữ bytes để nén hiệu quả.
- Decompressor có thể cần thêm encoded bytes mới tạo được một phần text.
- Proxy/CDN có thể buffer để chuyển coding hoặc tính Content-Length.
- Một HTTP chunk có thể chứa **mảnh gzip stream** không giải nén độc lập.

Với SSE hoặc NDJSON real-time, cần benchmark **time to first record**, không chỉ tổng encoded bytes. Đôi khi tắt compression hoặc chọn flush policy/quality thấp hơn phù hợp hơn.

### An toàn giải nén

Đặt giới hạn **compressed bytes, decoded bytes, tỉ lệ giãn nở, thời gian CPU và memory**. Một body gzip nhỏ có thể giải ra hàng GB, và một line NDJSON rất dài sau giải nén vẫn cần giới hạn riêng.

## 25. Cache, ETag và content negotiation khi stream

Streaming không vô hiệu hóa ngữ nghĩa HTTP cache, nhưng **response sống lâu hoặc cá nhân hóa** thường cần chính sách rõ ràng.

### Báo cáo riêng tư

```http
HTTP/1.1 200 OK
Content-Type: application/x-ndjson; charset=utf-8
Cache-Control: no-store
Transfer-Encoding: chunked

[dữ liệu riêng tư, chia dòng theo contract]
```

Chỉ là ví dụ sơ đồ. `Cache-Control: no-store` yêu cầu cache không lưu theo semantics HTTP. Nếu nội dung chỉ phục vụ một người dùng, còn cần **authentication và authorization**; no-store không thay phân quyền.

### Representation có thể cache

Một tài nguyên tĩnh hoặc snapshot báo cáo có thể sử dụng `ETag`, `Last-Modified`, `Cache-Control` và validators thích hợp. Cache phải biết **đã nhận response hoàn chỉnh** theo framing/truncation rules, không lưu một stream bị đứt thành tài nguyên hoàn tất.

### Content negotiation

`Accept: application/json` hoặc `Accept: application/x-ndjson` có thể khiến server chọn **format khác nhau** cho cùng URI nếu API hỗ trợ. Khi selection phụ thuộc `Accept`, cache cần xem `Vary: Accept` theo quy tắc. `Accept-Encoding: gzip, br` lại chọn **content coding**, không quyết định bản ghi NDJSON hay JSON array.

| Field | Mục đích | Không có nghĩa |
|---|---|---|
| `Content-Type` | Media type: JSON/NDJSON/SSE/... | Số dòng sẽ đến |
| `Accept` | Client muốn media type nào | Client muốn gzip/chunked |
| `Content-Encoding` | gzip/br đã áp dụng lên representation | Một gzip block bằng một record |
| `Accept-Encoding` | Content codings client chấp nhận | Tự động gửi request body nén |
| `Transfer-Encoding` | Framing H1, ví dụ chunked | Media type là NDJSON |
| `ETag` | Validator representation | Bảo đảm record đã commit |
| `Cache-Control` | Chính sách caching | Điều khiển line boundary |

## 26. Redirect, HEAD, 204, 304: không phải request nào cũng có stream để đọc

**Phải đọc method và status trước khi bắt đầu parser dòng.**

| Tình huống | Body content | Cách xử lý |
|---|---|---|
| `GET 200` với NDJSON | Có thể có | Bắt đầu NDJSON parser sau kiểm tra media type |
| `HEAD 200` | **Không có** | Đọc headers; không chờ NDJSON lines |
| `204 No Content` | **Không có** | Thành công nhưng không parse body |
| `205 Reset Content` | Không tạo content | Zero-length theo quy tắc |
| `304 Not Modified` | **Không có** | Dùng cached representation khi hợp lệ |
| `1xx Informational` | **Không có** | Response tạm, còn final response |
| `2xx CONNECT` truyền thống H1 | Không có HTTP response body thông thường | Byte tiếp theo là tunnel |
| `307 Temporary Redirect` | Có thể có body giải thích | Nếu theo redirect, tạo request mới theo semantics |
| `401/403/429/500` | Tùy method/status, thường có thể có error body | Không đưa JSON error vào NDJSON stream như record bình thường |

**Một redirect là một response riêng.** Client tự theo redirect có thể chỉ expose final response; với streaming có credential hoặc body request không thể gửi lại, cần xét chính sách redirect và origin. `307/308` giữ method/body theo semantics; `303` thường dẫn tới GET cho resource khác. `304` **không phải redirect**.

### HEAD metadata không phải 1 dòng NDJSON

Response HEAD có thể gửi `Content-Length` mô tả hypothetical GET. **Không được đọc số bytes ấy như body HEAD**. Với `304`, CL nếu có cũng mô tả hypothetical `200` content length, không phải body `304`.

### Kiểm tra media type trước khi stream

Đừng tự đoán từ URL `/export` rằng body chắc chắn NDJSON. Nếu server trả `text/html` error page hoặc `application/problem+json` mô tả lỗi, line parser NDJSON phải từ chối hoặc xử lý theo error contract khác.

## 27. Truncated stream, partial results và kiểm chứng kết thúc nghiệp vụ

Giả sử server định gửi **1.000 records**. Client đã xử lý 600 dòng rồi kết nối lỗi.

| Framing / tình huống | HTTP layer biết gì? | Ứng dụng biết gì? |
|---|---|---|
| CL=100.000, EOF sau 60.000 bytes | **Incomplete body** | Có 600 records, **chưa hoàn tất** |
| H1 chunked, mất kết nối trước last chunk | **Incomplete message** | Các records đã nhận chỉ là một phần |
| HTTP/2 reset stream trước END_STREAM | **Stream error** | Không xác nhận stream hoàn tất |
| Close-delimited H1, server đóng sau record 600 | Có thể kết thúc theo framing | **Không biết thiếu 400 records** nếu không có hợp đồng bổ sung |
| NDJSON hoàn tất HTTP nhưng JSON dòng cuối sai | HTTP có thể đã hoàn tất | Content/record parser báo lỗi |

### Vấn đề side effect

Nếu mỗi dòng được dùng để **tạo/ghi đơn hàng** trong database ngay khi đến, xử lý 600 dòng rồi lỗi sẽ để lại **partial state**. Cần thiết kế giao dịch hoặc tiến trình nhập:

- **Staging**: ghi vào bảng tạm/transactional batch rồi chỉ công bố khi stream hoàn tất và kiểm chứng đủ.
- **Idempotent upsert**: record có ID duy nhất, retry có thể lặp mà không tạo bản ghi trùng.
- **Cursor/checkpoint**: ghi nhận vị trí đã commit để resume từ điểm hợp lệ.
- **End marker**: sender gửi một record tổng kết với count/checksum/version và client xác minh.
- **Compensation**: nếu không thể dùng transaction dài, có quy trình rollback/đánh dấu import incomplete.

Ví dụ contract NDJSON có footer:

```text
{"type":"record","id":"O-501","status":"paid"}
{"type":"record","id":"O-502","status":"shipped"}
{"type":"end","count":2}
```

Ở đây end marker **là giao ước ứng dụng**, không phải last chunk của HTTP. Nếu stream kết thúc thiếu `{"type":"end","count":2}`, client có thể nhận ra **business protocol chưa hoàn tất** dù HTTP close-delimited chỉ nhìn thấy EOF.

**Ghi nhớ:** end marker cũng cần kiểm tra số records/checksum/version phù hợp, không chỉ “nhìn thấy dòng có type=end” là mặc định dữ liệu không bị sửa đổi.

## 28. Retry, duplicate records và exactly-once

Streaming không tự cung cấp bảo đảm “exactly once”. Khi mạng ngắt:

1. Client không biết records cuối đã được server phát nhưng chưa nhận hay chưa.
2. Một số records có thể đã được ứng dụng xử lý nhưng ACK/checkpoint chưa ghi.
3. Nếu kết nối mới bắt đầu stream lại từ đầu, client có thể nhận **duplicate records**.
4. Nếu request là POST có side effect, timeout không chứng minh server chưa commit.

### Các chiến lược theo contract

| Chiến lược | Khi phù hợp | Rủi ro cần quản lý |
|---|---|---|
| Restart GET từ đầu | Stream nhỏ/idempotent đọc dữ liệu | Có thể xử lý records trùng |
| Cursor-based resume | API cung cấp snapshot/cursor ổn định | Cursor hết hạn, dữ liệu thay đổi |
| Sequence number/record ID | NDJSON/SSE event có ID | Cần dedup và persist checkpoint |
| Conditional request với ETag | Snapshot tài nguyên cần phiên bản nhất quán | Validator đổi giữa lần tải |
| Idempotency key | POST/ghi dữ liệu khi server hỗ trợ | TTL/scope/hợp đồng idempotency |
| Transaction/staging | Import cần toàn bộ hoặc không gì | Chi phí transaction, rollback và tài nguyên |

**Không tự suy rằng đã đọc 600 dòng thì retry nên gửi `Range: bytes=600-...`.** `Range` dùng **byte offsets của selected representation**, không phải số dòng. Byte offset còn bị ảnh hưởng bởi UTF-8, content coding gzip/br, metadata NDJSON và thay đổi tài nguyên.

## 29. Range requests và pagination khác continuous streaming

Ba kiểu đọc dữ liệu lớn có mục đích khác nhau:

| Kiểu | Client yêu cầu | Cách chia | Phù hợp |
|---|---|---|---|
| **HTTP streaming** | Một response được giữ mở để gửi content tăng dần | HTTP bytes, parser theo format | Báo cáo lớn, event flow |
| **Pagination/cursor** | Nhiều HTTP requests, mỗi request lấy một trang | Business page/cursor rõ ràng | Danh sách lớn, retry/quản lý progress dễ |
| **Byte Range** | GET với `Range: bytes=M-N` | Dải bytes của selected representation | Download file/resume nhị phân |

### Pagination có thể hợp lý hơn NDJSON streaming

Với API danh sách có 10 triệu sản phẩm, pagination:

- Có boundary nghiệp vụ rõ qua `limit/nextCursor`.
- Dễ quản lý rate limit, snapshot và retriable pages.
- Có thể cache/truy vấn từng trang theo hợp đồng.
- Không giữ một response hoặc connection quá lâu.

NDJSON streaming:

- Phát records nhanh khi backend có thể scan/produce dần.
- Tránh overhead nhiều requests.
- Cần quản lý connection dài, partial failure, checkpoint, backpressure và progress.

**Không có lựa chọn tốt nhất cho mọi tình huống.** Với một file PDF lớn, incremental download/Range thường hợp lý; với dữ liệu bảng thay đổi liên tục, cursor pagination hoặc event stream có thể hợp hơn.

### Range + Content-Encoding

Byte Range áp dụng lên **selected encoded representation**. Nếu response gzip, offset byte trong gzip stream không trùng byte trong JSON/NDJSON sau giải nén. Không dùng offset text đã parse để resume raw gzip bytes tùy tiện. Khi tải tiếp, kiểm tra `206 Partial Content`, `Content-Range`, validator và phiên bản tài nguyên.

## 30. Bảo mật và giới hạn tài nguyên cho streaming

Streaming có thể cải thiện memory footprint, nhưng **một stream không giới hạn** có thể tiêu tốn tài nguyên lâu dài hoặc biến thành kênh đưa dữ liệu không tin cậy vào ứng dụng.

| Rủi ro | Biện pháp giảm thiểu |
|---|---|
| Một dòng NDJSON cực lớn không có LF | Giới hạn **max line bytes/chars**, từ chối khi vượt |
| Stream không kết thúc | Deadline, idle timeout, cancellation và maximum duration |
| Gửi quá nhiều records | Max records, quotas, backpressure và rate limits |
| JSON quá sâu/field rất lớn | Schema limits, depth limits, parser limits |
| Gzip/br nhỏ nhưng giải nén khổng lồ | Giới hạn encoded + decoded bytes, CPU/time và tỉ lệ mở rộng |
| Tài nguyên chứa dữ liệu riêng tư | Authentication/authorization, không log raw content, cache policy thích hợp |
| Client disconnect giữa lúc server gửi | Xử lý IOException/cancel và giải phóng stream/DB cursor |
| App xử lý record trước khi xác nhận stream hoàn tất | Staging, checkpoints, idempotency và business end marker |
| Proxy buffering toàn response | Cấu hình streaming theo reverse proxy cụ thể, quan sát TTFB/time-to-first-record |
| SSE reconnect nhanh liên tục | Retry policy, event IDs, dedup, connection quotas |
| UTF-8 invalid hoặc nội dung không đúng media type | Decoder strict, JSON/schema validator, error handling |
| Log raw Authorization/Cookie/record | Redaction, giảm dữ liệu nhạy cảm, giới hạn retention |

### Tính giới hạn đúng tầng

Giả sử API cho phép **2 MiB encoded gzip** nhưng sau giải nén có thể tới **200 MiB**. Nếu app giới hạn chỉ 2 MiB ở HTTP ingress, nó vẫn có thể tiêu thụ 200 MiB memory/CPU khi decode rồi đưa vào line parser. Cần đặt **cả encoded limit, decoded limit và per-record limit**.

### Tránh giữ connection không cần thiết

Khi client dừng xử lý giữa stream, hãy **hủy hoặc đóng body stream** theo API của HTTP library. Không để một `InputStream` mở vô hạn hoặc trả connection bị lỗi/framing chưa hoàn chỉnh về pool. HTTP stack sẽ quyết định connection nào có thể tái sử dụng sau khi đã hủy hợp lệ.

## 31. Chẩn đoán streaming: khi client “không thấy dòng nào”

Một lỗi thực tế là server “đã gọi `write()`” nhưng browser chỉ hiển thị kết quả sau nhiều giây.

### Quy trình kiểm tra

```mermaid
flowchart TD
    A["Client không thấy record đầu hoặc body bị lỗi"] --> B["Xác minh HTTP method, status và media type"]
    B --> C{"Response có body không?"}
    C -- "Không: HEAD/204/304..." --> D["Không dùng line parser; đọc metadata/status"]
    C -- "Có" --> E["Kiểm tra Content-Encoding / decoder"]
    E --> F["Kiểm tra framing: CL/chunked/stream end"]
    F --> G["Kiểm tra network/DevTools và curl -N"]
    G --> H{"Bytes đã đến client API?"}
    H -- "Không" --> I["Xem server buffering, compressor, proxy, TLS/flow control"]
    H -- "Có" --> J["Kiểm tra UTF-8 decode state, newline/record parser"]
    J --> K["Kiểm tra callback chậm, backpressure, max line/bytes"]
    K --> L["Xác minh EOF, end marker, count và business result"]
```

### Bảng triệu chứng thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| `response.json()` đợi mãi | Response là stream NDJSON/SSE lâu dài, không phải JSON document hoàn chỉnh | Dùng parser phù hợp; kiểm tra media type |
| Parse JSON lỗi ở đầu buffer thứ hai | Đã parse từng buffer thay vì ghép đủ dòng | Line accumulator + streaming decoder |
| Ký tự tiếng Việt thành `�` | UTF-8 bị chia và decode độc lập | Decoder giữ state hoặc parse line bytes rồi decode |
| Nhận 100 dòng trong một lần read | Nhiều lines nằm trong một buffer | Vòng xử lý mọi newline |
| Line dài 10 MB làm hết RAM | Không có giới hạn line | Bounded parser và max total |
| `curl -N` vẫn thấy dữ liệu dồn cục | Server/compressor/proxy/network đang buffer | Kiểm tra từng hop, flush strategy |
| NDJSON parser gặp `Unexpected token <` | Server trả HTML error page | Kiểm tra status/Content-Type trước parse |
| Browser `fetch` text sai sau gzip | Đã double decode hoặc content coding không đúng | Xem Content-Encoding và client auto-decompression |
| Record cuối không có LF | Hợp đồng không quy định rõ EOF final record | Chốt policy chấp nhận/từ chối |
| SSE nhận duplicate event sau reconnect | Client/server replay event; chưa dedup theo ID | Last-Event-ID, checkpoint |
| HTTP 200 rồi connection reset | Body chưa hoàn chỉnh / network error | Không commit full report |
| HTTP 200, EOF, chỉ 600/1000 records | H1 close-delimited không phát hiện thiếu nghiệp vụ | Count/end marker/checksum |
| Download file ghi đúng số byte nhưng checksum sai | Bytes hoặc representation version không đúng | Kiểm tra validator và checksum |
| Client hủy nhưng server vẫn chạy query | Cancellation không lan qua downstream | Handle disconnect/cancel server side |

### Phân biệt “không có dữ liệu mới” và “stream đã hoàn tất”

Khi chưa thấy byte mới trong 5 giây, có thể:

- Server đang xử lý, chưa có record.
- Proxy/compressor đang buffer.
- Client đã nhận bytes nhưng **chưa có LF** để phát record.
- Downstream xử lý chậm/backpressure.
- Connection lỗi hoặc timeout.

**Im lặng không phải EOF.** Timeout là điều kiện vận hành cần xử lý, không phải dấu message end hợp lệ. Heartbeat (như comment SSE) có thể cho biết connection vẫn hoạt động, nhưng không chứng minh đã có đủ records nghiệp vụ.

## 32. Monitoring: các chỉ số nên đo khi chọn phương án đọc

| Metric | Ý nghĩa | Dùng để quyết định |
|---|---|---|
| `content_bytes_received` | Byte content mà API đọc được ở tầng đã xác định | Throughput và giới hạn |
| `decoded_bytes_received` | Bytes sau Content-Encoding decoding | Decompression limits |
| `records_received` | Số dòng/event được parse hợp lệ | Progress |
| `records_committed` | Số business records đã được lưu/áp dụng | Tiến độ nghiệp vụ |
| `time_to_headers` | Thời gian tới headers | Backend latency |
| `time_to_first_byte` | Thời gian tới bytes đầu (định nghĩa theo tool) | Streaming/network start |
| `time_to_first_record` | Thời gian tới dòng/event hoàn chỉnh | User-visible latency |
| `stream_total_duration` | Thời gian toàn stream | Timeout và resource scheduling |
| `line_max_bytes` | Độ dài dòng lớn nhất | Bounded parser configuration |
| `queue_depth` | Số records chờ downstream | Backpressure |
| `stream_cancel_count` | Số lần user/app hủy | UX và cost control |
| `stream_truncation_count` | Lỗi thiếu CL/chunk end/reset | Độ tin cậy truyền tải |
| `business_end_marker_missing` | Thiếu footer/count/checksum theo contract | Độ đầy đủ dữ liệu |

**Ghi nhãn chính xác:** `content_bytes_received` có thể là bytes gzip còn `decoded_bytes_received` là UTF-8 JSON bytes. Đừng gộp cả hai thành `response_size`. Metric theo route/HTTP version/hop/client version giúp phân biệt bottleneck origin, gateway và client.

### Một bài toán hiệu năng

Với một báo cáo 50 MB:

- Đọc toàn bộ rồi parse JSON array: có thể tiêu thụ **nhiều hơn 50 MB RAM** do text object và JSON tree.
- Stream 4 KiB buffer rồi ghi file: memory cho I/O có thể **gần cố định**, nhưng tổng đĩa vẫn 50 MB.
- Stream NDJSON: memory có thể O(max record size + buffer + queue) **nếu có giới hạn thật**.

Đây là mô hình định tính, không phải benchmark. Heap thực tế còn phụ thuộc serializer, encoding, copies, concurrency và GC.

## 33. Những hiểu lầm dễ dẫn tới lỗi

| Nhận định | Đúng/sai | Giải thích |
|---|---|---|
| “Một `read()` luôn là một record.” | **Sai** | Buffer boundaries không có ý nghĩa record |
| “HTTP chunked nghĩa là NDJSON.” | **Sai** | Chunked chỉ là transfer framing H1 |
| “Không có chunked thì không stream được.” | **Sai** | CL response cũng có thể gửi bytes tăng dần |
| “HTTP/2 vẫn có chunk-size 0.” | **Sai** | H2 có stream end/END_STREAM |
| “Một TCP packet chứa đúng một JSON object.” | **Sai** | TCP là byte stream |
| “Mỗi dòng CSV là một record.” | **Sai** | CSV quoted field có thể chứa newline |
| “Mỗi dòng SSE là một event.” | **Sai** | Event kết thúc tại dòng trống; data có thể nhiều dòng |
| “`response.json()` xử lý NDJSON vô hạn tốt.” | **Sai** | NDJSON là nhiều JSON texts, cần parser riêng |
| “TextDecoder có thể tạo mới mỗi buffer.” | **Sai** khi split UTF-8 | Cần giữ decoder state |
| “Đọc dòng là tự động giới hạn RAM.” | **Sai** | Một dòng có thể rất dài, queue có thể vô hạn |
| “Thấy status 200 nghĩa đủ mọi records.” | **Sai** | Body có thể lỗi/truncated sau headers |
| “Connection close lúc nào cũng chứng minh report hoàn chỉnh.” | **Sai** | Close-delimited không xác minh business completeness |
| “Một callback async chậm không cần backpressure.” | **Sai** | Có nguy cơ unbounded queue/memory |
| “Gọi `flush()` tức là client đã commit.” | **Sai** | Flush không phải ACK nghiệp vụ |
| “Dòng cuối không có LF lúc nào cũng sai.” | **Không cố định** | Tùy contract final record ở EOF |
| “Mọi JSON array có thể split theo newline.” | **Sai** | Cần streaming JSON parser theo grammar |
| “SSE reconnect đảm bảo exactly-once.” | **Sai** | Event IDs/dedup và state vẫn cần |
| “Range: bytes=600 nghĩa resume từ record #600.” | **Sai** | Range theo bytes representation, không records |
| “Nén gzip làm client đọc một record mỗi gzip block.” | **Sai** | Content coding không định nghĩa record boundary |
| “Streaming luôn nhanh hơn đọc toàn bộ.” | **Sai** | Có tradeoff, tùy payload/format/backpressure |

## 34. Bài tập thực hành và đáp án gợi ý

### Bài 1 — chọn giải pháp

Endpoint trả một JSON object 1 KB và client chỉ cần hiển thị khi tải xong. Nên đọc toàn bộ hay tự viết NDJSON parser?

**Đáp án:** Đọc toàn bộ thường đơn giản và hợp lý hơn; không cần đổi protocol thành NDJSON.

### Bài 2 — download 4 GB

Client muốn tải file 4 GB nhưng JVM có heap 512 MB. `BodyHandlers.ofByteArray()` có phù hợp không?

**Đáp án:** Không. Dùng `ofInputStream()` hoặc pipeline streaming ghi file theo buffers bounded, checksum và cleanup partial file.

### Bài 3 — hai records, ba buffers

NDJSON có 2 lines nhưng HTTP client gọi `read()` ba lần. Số business records là mấy?

**Đáp án:** 2 nếu mỗi dòng theo contract là một JSON record; số lần read không liên quan.

### Bài 4 — một buffer, năm lines

Một lần read trả 5 NDJSON lines hoàn chỉnh. Parser có nên chỉ lấy line đầu?

**Đáp án:** Không. Phải parse **tất cả** lines có trong buffer và giữ phần còn dư chưa có LF.

### Bài 5 — UTF-8 split

Ký tự `ổ` bị chia thành 1 byte cuối buffer A và 2 bytes đầu buffer B. Hai lần tạo `new TextDecoder().decode(...)` riêng rẽ có đúng không?

**Đáp án:** Không. Dùng decoder state với `{stream:true}` hoặc ghép đủ line bytes trước khi decode.

### Bài 6 — dòng cuối không LF

HTTP stream kết thúc hợp lệ với một JSON object chưa có newline. Có thể chấp nhận không?

**Đáp án:** Tùy contract; nếu chấp nhận final record ở EOF thì parse/validate nó. Nếu bắt buộc LF mỗi dòng, báo incomplete record.

### Bài 7 — CSV

CSV record có `description` quote chứa một newline. `BufferedReader.readLine()` có luôn trả một CSV record?

**Đáp án:** Không. CSV parser phải hiểu quote state và có thể ghép nhiều physical lines.

### Bài 8 — SSE

SSE có các dòng `event:`, `id:`, hai dòng `data:`, sau đó dòng trống. Có mấy SSE events?

**Đáp án:** Một event, với dữ liệu đã ghép theo quy tắc SSE.

### Bài 9 — streaming không chunked

Server trả H1 `Content-Length: 1000000`, gửi 4 KB mỗi lần. Client có thể xử lý bytes tăng dần không?

**Đáp án:** Có. Content-Length xác định total body length nhưng không buộc server/client buffer toàn bộ trước khi đọc.

### Bài 10 — chunked thiếu last chunk

Client đã parse 200 NDJSON records nhưng response chunked ngắt trước last chunk. Có thể coi full report hoàn chỉnh?

**Đáp án:** Không. HTTP message chưa hoàn chỉnh; 200 records chỉ là partial results.

### Bài 11 — close-delimited

H1 response không CL/TE, sender định tạo 1.000 records nhưng đóng connection sau 600. HTTP parser có biết thiếu 400 records không?

**Đáp án:** Không chỉ dựa vào framing. Cần total count, end marker hoặc checksum/hợp đồng ứng dụng.

### Bài 12 — browser NDJSON

Vì sao `await response.json()` thường thất bại nếu response chứa ba JSON objects ngăn bởi LF?

**Đáp án:** Đó là ba JSON texts, không phải một JSON document hợp lệ. Phải parse từng dòng theo NDJSON contract.

### Bài 13 — browser auto decompress

Response H1 có `Content-Encoding: gzip` và `Transfer-Encoding: chunked`. `fetch().body.getReader()` có trả chunk-size lines không?

**Đáp án:** Không theo contract của Fetch; browser HTTP stack gỡ transfer framing và thường tự decode content. JS nhận buffers của content đã xử lý, không phải H1 chunk metadata.

### Bài 14 — backpressure

Server phát 10.000 records/s, DB xử lý 1.000 records/s. App đưa mọi record vào queue không giới hạn. Có nguy cơ gì?

**Đáp án:** Queue tăng ~9.000 records/s, RAM tăng và có thể outage; dùng bounded queue, demand, await hoặc batching/rate limits.

### Bài 15 — 204

POST trả `204 No Content`. Client có nên chờ dòng `{"success":true}` để xác nhận xong?

**Đáp án:** Không. 204 không có content; thành công theo HTTP semantics và hợp đồng nghiệp vụ không đòi parse body.

### Bài 16 — lỗi sau headers

Server đã gửi `200 OK` rồi mất kết nối giữa content. Có thể gửi lại status `500` trong cùng response không?

**Đáp án:** Không dễ/không thể thay status line đã gửi; stream phải báo lỗi/hủy theo giao thức, log và không tự coi body hoàn tất.

### Bài 17 — resume

Client đã parse 600 NDJSON lines. Dùng `Range: bytes=600-` để resume từ record tiếp được không?

**Đáp án:** Không. Range theo byte offset của selected representation; cần cursor/record ID/checkpoint theo contract hoặc offset byte được xác minh.

### Bài 18 — stream hết, thiếu footer

Một close-delimited NDJSON response đã kết thúc theo EOF nhưng thiếu `{"type":"end","count":1000}`. Có công bố báo cáo hoàn chỉnh không?

**Đáp án:** Không nếu contract yêu cầu footer. EOF theo HTTP framing không thay business completeness signal.

### Bài 19 — security

Request gzip nhỏ giải ra 200 MB NDJSON. Giới hạn Content-Length 1 MB có đủ không?

**Đáp án:** Không. Cần giới hạn decoded bytes, per-line size, records, CPU/time và memory.

### Bài 20 — parse callback

Consumer gọi `onRecord()` bất đồng bộ mà không chờ, tiếp tục đọc liên tục. Điều gì có thể xảy ra?

**Đáp án:** Tồn đọng task/queue và RAM; dùng `await onRecord()` hoặc queue có giới hạn, chính sách lỗi và cancellation.

### Bài 21 — HTTP/3

Response HTTP/3 có DATA trên QUIC stream. Có cần đợi H1 last chunk size 0?

**Đáp án:** Không. HTTP/3 có stream framing và kết thúc stream hợp lệ, không dùng chunked.

### Bài 22 — client cancel

Người dùng đóng trang giữa stream. Server có nên tiếp tục giữ database cursor/tạo report vô hạn?

**Đáp án:** Không. Xử lý disconnect/cancellation, giải phóng resource, dừng tác vụ hoặc đưa sang background job theo thiết kế được phép.

### Bài 23 — hiệu năng

Một hệ thống muốn giảm thời gian tới record đầu, nhưng sau khi bật Brotli quality cao hơn, tất cả records đến dồn cục. Cần xem gì?

**Đáp án:** Encoder buffering/flush policy, proxy buffering, TTFB/time-to-first-record, network và client parser; không chỉ tổng bytes.

### Bài 24 — cache

Một API trả NDJSON cá nhân hóa, client tải từng dòng. `Transfer-Encoding: chunked` có tự làm response không cacheable không?

**Đáp án:** Không. Chunked là framing. Caching phụ thuộc method/status/Cache-Control/auth/private data và các quy tắc HTTP cache. API riêng tư nên có policy phù hợp như `no-store` khi cần.

## 35. Checklist chọn cách đọc và triển khai streaming đúng

1. **Format:** endpoint trả JSON document, NDJSON, CSV, SSE hay binary? Đã kiểm tra `Content-Type` chưa?
2. **Kích thước:** body nhỏ có thể đọc toàn bộ; body lớn có cần incremental/pagination không?
3. **Mục tiêu độ trễ:** cần time-to-first-record hay chỉ time-to-complete?
4. **HTTP version:** H1 CL/chunked/close hay H2/H3 stream framing? Có gateway chuyển version không?
5. **No-body cases:** HEAD/1xx/204/304/205/CONNECT đã được xử lý trước parser chưa?
6. **Byte buffers:** có coi mọi `read()` là tùy ý số byte, không đồng nhất chunk với record không?
7. **UTF-8:** decoder có giữ state qua buffers hoặc decode line bytes hoàn chỉnh?
8. **Delimiter:** có hợp đồng LF/CRLF, dòng cuối EOF, empty lines, BOM rõ ràng?
9. **NDJSON:** mỗi line có một JSON text hợp lệ và được schema-validate?
10. **CSV/SSE:** có dùng parser format-specific thay vì split newline một cách máy móc?
11. **Size limits:** có giới hạn tổng bytes, max line, max records, JSON depth, decoded bytes?
12. **Streaming handler:** có tránh `ofByteArray()`/`response.json()` khi body rất lớn hoặc lâu dài?
13. **Backpressure:** callback/database/UI chậm có khiến nguồn dừng/giảm demand hoặc queue bounded?
14. **Flush/buffering:** đã đo proxy/CDN/compressor/client buffering, không hứa mỗi write tới ngay?
15. **Content coding:** gzip/br được decode đúng thứ tự, không giải nén lặp?
16. **Cancellation:** user cancel/timeout/error có đóng stream và giải phóng tài nguyên?
17. **Framing completeness:** H1 đủ CL/last chunk, H2/H3 stream end hợp lệ, không reset?
18. **Business completeness:** end marker, count/checksum/version có được kiểm tra khi cần?
19. **Partial state:** dữ liệu xử lý sớm có staged/rollback/idempotent upsert khi stream lỗi?
20. **Retry:** có cursor/sequence ID/checkpoint; không suy byte Range từ số record?
21. **Cache/validator:** ETag/Vary/Cache-Control có phản ánh selected representation và privacy?
22. **Redirect:** có xử lý mỗi response riêng và bảo vệ credentials qua origin mới?
23. **Observability:** log time-to-first-record, content/decoded bytes, queue depth, abort và truncated errors?
24. **Security:** có chặn decompression bomb, dòng quá dài, JSON xấu và record rò rỉ trong log?
25. **Tests:** đã thử chia UTF-8 giữa buffers, nhiều dòng một buffer, LF cuối thiếu, CRLF, 0 record, EOF sớm và cancel?

**Điểm cần ghi nhớ:** **đọc toàn bộ** phù hợp JSON nhỏ và xử lý đơn giản; **đọc từng phần** phù hợp file lớn và I/O tăng dần; **stream theo dòng** phù hợp NDJSON hoặc các format có quy ước record boundary rõ ràng. Một HTTP chunk, DATA frame hoặc `read()` **không tương đương** một dòng hay một bản ghi. Để streaming thực sự bền vững, hãy dùng decoder UTF-8 có trạng thái, parser bounded, backpressure, timeout/cancellation, kiểm tra HTTP stream end và tín hiệu hoàn tất nghiệp vụ độc lập khi cần. Không xử lý partial results như toàn bộ dữ liệu nếu chưa có bằng chứng phù hợp.
