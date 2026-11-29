# Nén bằng gzip hoặc br và ảnh hưởng đến kích thước truyền

## 1. Vấn đề thực tế: JSON 100 KB có nhất thiết phải truyền 100 KB?

Một trang quản trị gọi API lấy danh sách sản phẩm:

```http
GET /v1/products?limit=500 HTTP/1.1
Host: api.shop.example
Accept: application/json
Accept-Encoding: gzip, br

```

Giả sử API serialize danh sách thành **100.000 byte UTF-8**. Trong đó nhiều tên trường như `"id"`, `"sku"`, `"price"` lặp đi lặp lại. Server có thể dùng **gzip** hoặc **Brotli** (mã HTTP là `br`) để giảm số byte phải gửi trên kết nối.

Ví dụ số liệu **giả định để học cách tính**, không phải kết quả benchmark một sản phẩm thực:

| Biến thể representation | Số byte content minh họa | Giảm so với JSON gốc |
|---|---:|---:|
| JSON không nén (identity) | 100.000 | 0% |
| JSON gzip | 30.000 | 70% |
| JSON Brotli (`br`) | 25.000 | 75% |

Với cùng một JSON, số byte *content* có thể rất khác. Nhưng server vẫn cần gửi HTTP headers, framing, TLS records và packets; client vẫn cần thời gian giải nén và parse. Vì vậy **“giảm 75% content bytes” không đồng nghĩa “toàn bộ giao dịch mạng nhanh hơn đúng 75%”**.

> **Cốt lõi:** gzip và `br` là **content codings**, giảm số byte của representation được truyền trong HTTP. Tính hiệu quả phải nhìn đồng thời **bytes, CPU, memory, latency, caching, loại dữ liệu và tương thích client**, không chỉ nhìn phần trăm file nén nhỏ hơn.

Bài thuộc chương **Truyền nội dung** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Phạm vi module là hiểu đầy đủ hành trình HTTP request–response qua URL, method, status code, header, body, phiên bản giao thức và kết nối; thực hành đọc thông điệp, phân tích cache, redirect, content negotiation và lỗi truyền tải để tích hợp client–server đúng ngữ nghĩa.

### Kết quả cần đạt

Sau bài này, bạn có thể:

1. Giải thích gzip và Brotli là gì, điểm giống/khác và trường hợp nên cân nhắc.
2. Tính **compression ratio**, **percent savings** và phân biệt **giảm byte tuyệt đối** với **giảm tương đối**.
3. Đọc chính xác `Accept-Encoding`, `Content-Encoding`, `Vary` và `Content-Length`.
4. Phân biệt bytes JSON trước nén, bytes content đã nén, overhead HTTP/1.1 chunked và bytes transport.
5. Đánh giá thời gian nén/giải nén, network throughput, TTFB, tổng thời gian tải và cache.
6. Hiểu tác động của gzip/br lên ETag, `304`, HEAD, byte-range download, proxy/CDN và HTTP/2–3.
7. Dùng Java, `curl` và DevTools để đo đúng tầng; nhận diện payload bị cắt, gzip/br không hợp lệ và nguy cơ giải nén quá lớn.

## 2. Hành trình bytes: từ object Java tới JSON mà client đọc

Một response JSON có thể đi qua chuỗi xử lý:

```mermaid
flowchart TD
    A["Object sản phẩm / tập record trong ứng dụng"] --> B["Serialize thành JSON text"]
    B --> C["Encode JSON thành UTF-8 bytes"]
    C --> D{"Chọn content coding?"}
    D -- "Không: identity" --> E["Content bytes JSON nguyên bản"]
    D -- "gzip hoặc br" --> F["Nén UTF-8 bytes thành encoded content"]
    E --> G["HTTP version và message framing"]
    F --> G
    G --> H["HTTP/1.1 CL/chunked hoặc HTTP/2–3 DATA/stream"]
    H --> I["TCP/TLS hoặc QUIC truyền dữ liệu"]
    I --> J["HTTP client khôi phục content bytes"]
    J --> K["Giải content coding nếu có"]
    K --> L["Giải mã UTF-8 và parse JSON"]
    L --> M["Validate schema / xử lý nghiệp vụ"]
```

**Ba lớp phải phân biệt rõ:**

- **`Content-Type: application/json`:** kiểu của representation sau khi giải các content coding tương ứng.
- **`Content-Encoding: gzip` hoặc `br`:** cách representation được mã hóa/nén.
- **`Transfer-Encoding: chunked`:** một cơ chế **HTTP/1.1** phân định message trong lúc truyền; nó không có nghĩa nội dung đã gzip.

Nén gzip hay Brotli không biến các record nghiệp vụ thành “mỗi chunk một record”. Một block/mảnh nén, một HTTP chunk và một `InputStream.read()` đều **không bảo đảm** trùng ranh giới JSON object, CSV row hay SSE event.

## 3. gzip hoạt động như thế nào ở mức cần biết khi dùng HTTP?

**gzip** là một định dạng nén không mất dữ liệu sử dụng cơ chế **DEFLATE** cho phần dữ liệu nén, có phần header và trailer theo format gzip. Khi giải nén hợp lệ, client khôi phục đúng bytes ban đầu.

### Những thành phần đáng chú ý

| Thành phần của gzip stream | Vai trò |
|---|---|
| Header gzip | Nhận diện format và chứa thông tin điều khiển |
| DEFLATE-compressed payload | Biểu diễn dữ liệu có thể nén bằng kỹ thuật từ điển/entropy |
| Trailer gồm CRC32 và ISIZE | Giúp decoder kiểm tra một số lỗi content và kích thước uncompressed modulo 2³² |

Header gzip tối thiểu thường có **10 byte**, trailer có **8 byte**, chưa tính compressed DEFLATE data; do đó gzip có overhead nội tại. Với một body cực nhỏ, **gzip có thể lớn hơn dữ liệu gốc**.

```mermaid
flowchart LR
    A["UTF-8 JSON bytes"] --> B["gzip header"]
    A --> C["DEFLATE payload"]
    A --> D["gzip trailer: CRC32 + ISIZE"]
    B --> E["Một gzip stream"]
    C --> E
    D --> E
```

Sơ đồ thể hiện các phần logic; không hàm ý nén byte JSON thành ba luồng độc lập. **CRC32 không phải chữ ký số hoặc cơ chế xác thực nguồn gốc.** Gzip giúp phát hiện một số lỗi byte nhưng không thay HTTPS, xác thực thông điệp, phân quyền hoặc checksum được ứng dụng tin cậy qua hợp đồng.

### Khi nào gzip hữu ích?

Gzip thường đem lại lợi ích với **HTML, CSS, JavaScript, JSON, XML, CSV, SVG và các định dạng text lặp lại**. Nó đã được hỗ trợ rộng rãi trong hệ sinh thái HTTP, thư viện Java và tooling.

Không có tỷ lệ nén cố định cho “mọi JSON”. Một tài liệu JSON toàn ID ngẫu nhiên hoặc chuỗi đã mã hóa có thể kém nén hơn một JSON lặp nhiều object có cùng keys.

## 4. Brotli (`br`) khác gzip ở điểm nào?

**Brotli** là thuật toán nén không mất dữ liệu, có cách mã hóa và các kỹ thuật từ điển/ngữ cảnh khác DEFLATE. Trên HTTP, token content coding là **`br`**, không viết `Content-Encoding: brotli`.

```http
Content-Encoding: br
```

Brotli thường cho **representation text của web** nhỏ hơn gzip ở các cấu hình phù hợp, nhất là tài nguyên tĩnh đã được nén trước. Nhưng điều đó **không phải định luật** cho mọi loại dữ liệu hoặc mọi mức chất lượng nén.

| Tiêu chí | gzip | Brotli (`br`) |
|---|---|---|
| Họ thuật toán | DEFLATE trong container gzip | Brotli với bộ mã hóa/từ điển/ngữ cảnh riêng |
| HTTP content coding | `gzip` | `br` |
| Lợi thế thường thấy | Tương thích cao, tốc độ tốt ở cấu hình phổ biến | Thường đạt kích thước nhỏ hơn trên web text tại một số mức chất lượng |
| Chi phí encode | Phụ thuộc mức nén, CPU và dữ liệu | Mức quality cao có thể đắt CPU/thời gian hơn |
| Decode | Cần gzip decoder | Cần Brotli decoder |
| Hỗ trợ Java JDK tiêu chuẩn | Có `GZIPInputStream`/`GZIPOutputStream` | **Không có decoder/encoder Brotli mặc định trong Java 11 standard library** |
| Tài nguyên tĩnh | Phù hợp | Rất đáng cân nhắc precompress |
| JSON phát sinh tức thời | Thường là baseline dễ triển khai | Cần benchmark quality/CPU/latency |

**Không dùng “Brotli tốt hơn gzip” như một cấu hình áp dụng cho tất cả.** Tại cùng mức CPU/throughput cho phép, gzip có thể hợp lý hơn với API động, payload nhỏ hoặc hạ tầng còn hạn chế. Mức chất lượng nén Brotli cao có thể thích hợp khi **precompress tệp tĩnh một lần rồi phục vụ nhiều lần**.

### `br` không đồng nghĩa “đuôi file .br”

HTTP `Content-Encoding: br` là metadata representation. Một số build/CDN có thể lưu asset đã nén sẵn với tên kết thúc bằng `.br`, nhưng **tên file không thay thế HTTP header**. Client giải mã dựa vào coding đã công bố và decoder hỗ trợ, không dựa vào đường dẫn có đuôi nào.

## 5. Bốn chỉ số tính hiệu quả nén phải dùng chính xác

Giả sử:

- `U` = số byte uncompressed representation.
- `C` = số byte compressed representation (gzip hoặc br).

Các công thức:

```text
Compression ratio (C/U)   = C / U
Savings bytes             = U - C
Savings percent           = (U - C) / U × 100%
Compression factor (U/C)  = U / C
```

Tên “compression ratio” trong các tài liệu khác có thể dùng **U/C** thay cho **C/U**. Vì vậy báo cáo kỹ thuật nên ghi rõ công thức hoặc viết **encoded/original bytes**, tránh tranh luận do khác quy ước.

### Ví dụ tính thật trên số giả định

Cho cùng 100.000 byte JSON:

| Metric | gzip: 30.000 byte | br: 25.000 byte |
|---|---:|---:|
| `C/U` | 0,30 | 0,25 |
| Tiết kiệm so với original | 70.000 byte | 75.000 byte |
| Phần trăm tiết kiệm | 70% | 75% |
| `U/C` | ≈ 3,33 lần | 4 lần |

Chênh lệch Brotli so với gzip: `30.000 − 25.000 = 5.000` byte. Có hai cách trình bày **đều đúng nhưng khác mẫu số**:

- **5 điểm phần trăm** tiết kiệm thêm so với original: 75% − 70%.
- **≈16,7% ít byte hơn gzip**: 5.000 / 30.000 × 100%.

**Không viết “Brotli giảm thêm 16,7 điểm phần trăm”**: đó là nhầm lẫn giữa % so với gzip và **percentage points** so với dữ liệu gốc.

### Quan trọng: chỉ đang đo content

Các con số trên **không bao gồm** byte của HTTP status/headers, H1 chunk-size/CRLF, HTTP/2 frame metadata, TCP/IP headers, TLS records hay QUIC. Đây là **ước lượng payload savings**, không phải chính xác số byte trên đường truyền.

## 6. Kích thước truyền thực tế gồm những gì?

Với HTTP/1.1:

```text
HTTP/1.1 message bytes
 = status-line + header section + CRLF + transfer-coded body
```

Nếu body truyền bằng `Content-Length`, transfer-coded body về cơ bản chính là **content bytes** với length đã định. Nếu body dùng `Transfer-Encoding: chunked`, nó còn có **chunk-size lines, CRLF, last chunk và trailer fields**.

```text
Ví dụ H1 chunked body:
5\r\nhello\r\n0\r\n\r\n
```

| Loại byte | Số byte |
|---|---:|
| Content `hello` | 5 |
| `5\r\n`, `\r\n`, `0\r\n\r\n` | 10 |
| **Transfer-coded body** | **15** |

Khi gửi gzip hoặc br dưới chunked, tương tự có overhead chunk metadata, nhưng **chunk-size là số byte encoded content**, không phải số ký tự JSON sau giải nén.

### HTTP/2 và HTTP/3

H2/H3 dùng **DATA frames / kết thúc stream**, không sử dụng `Transfer-Encoding: chunked`. Byte header có thể còn được nén ở tầng **header compression** (HPACK đối với H2, QPACK đối với H3), đây lại là **khái niệm khác** với `Content-Encoding: gzip/br`. Không được cộng/chuyển các byte header-compression vào `Content-Length`.

### TLS, TCP, QUIC

Gói tin, mã hóa đường truyền, retry packet và handshake làm tổng byte truyền trên mạng có thể nhiều hơn content bytes. Một HTTP/2 connection multiplex nhiều streams nên đo byte theo từng request còn cần quan sát đúng tầng đo.

> **Khi lập dashboard:** đặt tên metric rõ như `uncompressed_payload_bytes`, `encoded_content_bytes`, `http_wire_bytes` và `decoded_output_bytes`. Không dùng nhãn chung “response size” mà không định nghĩa.

## 7. Dữ liệu nào đáng nén và dữ liệu nào thường kém lợi ích?

| Dạng nội dung | Tiềm năng lợi ích | Lý do chính |
|---|---|---|
| HTML, CSS, JavaScript dạng text | Thường cao | Nhiều từ khóa, cấu trúc và phần lặp |
| JSON danh sách nhiều object | Thường cao | Field names và pattern lặp |
| XML, CSV và log text | Thường cao | Lặp cấu trúc/cột |
| SVG dạng text | Thường cao | XML-like và path/text lặp |
| JSON chỉ vài chục byte | Có thể **âm** | Header/stream overhead của nén |
| JPEG, PNG, WebP, AVIF | Thường không đáng nén thêm | Đã có nén chuyên dụng; phải đo |
| MP4, MP3, ZIP, PDF có luồng nén | Thường kém hoặc thay đổi tùy nội dung | Entropy đã cao; PDF có thể chứa phần text chưa nén nên cần thử |
| Chuỗi random/token/base64 khó nén | Thường kém, tùy nguồn | Ít pattern lặp hữu ích |
| Response chứa secret xen với input không tin cậy | Cân nhắc **không nén** | Có thể tạo side channel qua kích thước |

**Không suy từ MIME type một cách tuyệt đối.** Ví dụ file PDF có thể có nhiều object/streams đã nén hoặc chưa nén; một PNG nhiều metadata có thể có chút lợi ích, nhưng nén thêm thường tăng CPU và ít tiết kiệm. **Đo payload mẫu của chính hệ thống.**

### JSON và tính lặp lại

Hai JSON cùng dài 50 KB có thể nén rất khác:

- JSON A: 500 record giống cấu trúc, các key `"id"`, `"name"`, `"price"` lặp thường xuyên.
- JSON B: một field chứa chuỗi token ngẫu nhiên dài hoặc dữ liệu vốn đã nén rồi mã hóa base64.

Bản chất content chứ không riêng tổng độ dài gốc quyết định khả năng nén.

## 8. Payload nhỏ: nén có thể làm body lớn hơn

Nén không phải miễn phí. Gzip có header/trailer; Brotli cũng có coding overhead và chi phí khởi tạo/decoder. Với `{"ok":true}` chỉ 11 byte ASCII, không thể mặc định representation gzip sẽ nhỏ hơn 11 byte.

Chi phí khi bật nén cho mọi response:

1. CPU để tạo compressed stream.
2. Khởi tạo encoder/decoder, bộ nhớ phụ.
3. Metadata hoặc overhead format.
4. Khả năng trì hoãn byte đầu tiên do buffering.
5. Cache phải lưu/quan lý nhiều variants.

Một chiến lược thường dùng là **ngưỡng tối thiểu**: chỉ nén khi response đủ lớn, có loại dữ liệu phù hợp và client hỗ trợ. Nhưng giá trị ngưỡng (vài trăm byte, vài KB...) phải được **benchmark trên traffic thực**, không có một con số chính xác cho mọi hệ thống.

### Không đánh đổi CPU vô hạn lấy vài byte

Nếu một JSON body 200 byte chỉ giảm 10 byte nhưng tốn thời gian nén trên mỗi request, giải pháp tốt hơn có thể là **không nén**. Ngược lại, asset JavaScript 400 KB được cache lâu và phục vụ hàng triệu lần rất đáng được nén chất lượng cao **một lần tại build time**.

## 9. Mức nén, CPU, bộ nhớ và độ trễ

gzip và Brotli đều có các mức cấu hình ảnh hưởng tỉ lệ nén và chi phí:

| Mục tiêu | Lựa chọn đáng thử | Lưu ý |
|---|---|---|
| API động, phản hồi nhanh | gzip hoặc br ở mức encode vừa phải | Xem CPU/P95/P99 latency |
| File JS/CSS tĩnh, ít cập nhật | Precompress Brotli với quality cao | Encode một lần, serve nhiều lần |
| CPU server đã quá tải | Dùng cache/precompressed assets, giảm quality hoặc tắt nén cho payload nhỏ | Đừng chỉ tối ưu network bytes |
| Đường truyền di động chậm | Thường đáng giảm bytes cho content text | Phải đo cả decode/render time |
| Payload đã nén (JPEG/ZIP/video) | Thường bỏ qua content compression | Kiểm tra MIME và kết quả thực |
| Hàng triệu response tương tự | CDN cache compressed variants | Phân biệt `Vary` và validators |

### Phép ước lượng thời gian: giúp quyết định, không thay benchmark

Một mô hình giản lược:

```text
T_raw ≈ T_network(U) + T_other
T_compressed ≈ T_encode(U) + T_network(C) + T_decode(C) + T_other
```

Mô hình này bỏ qua overlap/pipelining, handshake, congestion, proxy buffering, cache, flow control và HTTP framing. Với streaming, nén và truyền tải có thể **chạy chồng thời gian**, nên không nên lấy mô hình cộng thẳng làm kết quả đo thật.

**Thước đo nên xem:** encoded bytes/request, compression CPU time, throughput, memory, TTFB, total download time, P95/P99 end-to-end latency và tỷ lệ lỗi giải nén.

## 10. Negotiation: client yêu cầu gzip/br bằng `Accept-Encoding`

Client thông báo những content codings mình chấp nhận:

```http
GET /v1/products?limit=500 HTTP/1.1
Host: api.shop.example
Accept: application/json
Accept-Encoding: br, gzip

```

Server có thể chọn Brotli:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: br
Vary: Accept-Encoding
Cache-Control: private, max-age=30
Content-Length: 25000

[25.000 byte Brotli content theo ví dụ giả định]
```

Đây là **sơ đồ**, không phải byte-for-byte HTTP response: dấu ngoặc vuông là chú thích và dữ liệu 25.000 byte là ví dụ giả định ở mục 1. Dù server chọn Brotli, `Content-Type` vẫn là `application/json`.

### q-values là mức chấp nhận, không phải mức nén

```http
Accept-Encoding: br;q=1.0, gzip;q=0.7, identity;q=0.3
```

Diễn giải:

- Client ưu tiên `br` với trọng số 1,0.
- Client vẫn chấp nhận `gzip` với trọng số 0,7.
- Client còn chấp nhận không nén (identity) với trọng số 0,3.
- `q=0` biểu thị coding tương ứng không được chấp nhận.

Server **không bắt buộc** luôn chọn coding có q cao nhất nếu có những cân nhắc hợp lệ khác (policy/khả năng phục vụ). Nhưng server không được bỏ qua `q=0` chỉ vì header **có chứa chuỗi** `"gzip"`.

### Identity, dấu `*` và header vắng mặt

`identity` chỉ không áp dụng content coding. Header vắng mặt, danh sách rỗng, wildcard `*` và `identity;q=0` có các quy tắc chấp nhận khác nhau theo HTTP semantics; parser production phải áp dụng toàn bộ quy tắc, không suy “không thấy br thì buộc gzip”.

Trong trường hợp server không có selected representation chấp nhận được, nó có thể trả `406 Not Acceptable` theo chính sách/semantics. Không coi `Accept-Encoding` là cam kết bắt buộc server nén.

### Phân biệt `Accept` và `Accept-Encoding`

- `Accept: application/json`: chọn **media type**.
- `Accept-Encoding: br, gzip`: chọn **content coding**.
- `Content-Type: application/json`: media type server đã chọn.
- `Content-Encoding: br`: coding thực tế server đã áp dụng.

## 11. Browser tự nén request hay tự giải nén response?

Trong browser phổ biến, user agent quản lý `Accept-Encoding` và giải các content codings mà nó hỗ trợ khi nhận response. JavaScript qua `fetch()` thường nhận **content đã giải nén**, không nhận một raw gzip/br stream.

```javascript
async function loadProducts() {
  const response = await fetch("/v1/products?limit=500", {
    headers: { Accept: "application/json" }
  });

  if (!response.ok) {
    throw new Error("HTTP " + response.status);
  }

  const coding = response.headers.get("Content-Encoding");
  const declaredLength = response.headers.get("Content-Length");
  const products = await response.json();

  console.log("Content coding:", coding);
  console.log("Encoded content byte length:", declaredLength);
  console.log("Parsed JSON:", products);
  return products;
}
```

**Cảnh báo khi đọc số liệu:**

- Browser JavaScript không được tùy ý đặt `Accept-Encoding` như request header thông thường; user agent kiểm soát.
- `response.json()` làm việc với nội dung sau các bước xử lý của browser, không bảo đảm exposing raw gzip/br bytes.
- `Content-Length` của response nén, nếu có, mô tả **encoded content bytes**, không phải kích thước JSON object trong JS.
- CORS có thể giới hạn khả năng script đọc một số response headers. DevTools thấy header không đồng nghĩa JavaScript được đọc mọi field.
- Browser có thể dùng cache; một response được lấy từ cache không tương đương một lượt tải toàn bộ bytes trên mạng.

### Đọc số liệu trong DevTools

Các panel thường phân biệt **Transferred/Transfer Size** và **Resource Size/Decoded Body Size**, nhưng cách tính có thể khác theo browser, cache, Service Worker và HTTP version. Hãy đọc định nghĩa cột của công cụ đang dùng. Không lấy kích thước một object JavaScript trong memory làm số byte đã truyền.

## 12. `Content-Length` khi đã nén: tính bằng encoded bytes

Giả sử JSON gốc 100.000 byte, server nén gzip thành **30.000 byte**. Nếu dùng HTTP/1.1 `Content-Length`, header đúng sẽ mô tả **30.000 byte encoded content**:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Content-Length: 30000

[30.000 byte gzip content]
```

Không dùng `Content-Length: 100000` khi **thực tế truyền gzip 30000 byte**. Nếu client đọc theo CL=100000, nó có thể chờ thêm, phát hiện incomplete body hoặc diễn giải sai các byte message kế tiếp.

### UTF-8 còn tạo một tầng chênh lệch trước nén

Ví dụ `Sổ tay A5`:

| Biểu diễn | Độ dài |
|---|---:|
| Java/JS string theo UTF-16 code units | 9 |
| UTF-8 bytes | 11 |
| Gzip bytes | Tùy encoder và dữ liệu thực; **không suy ra từ 9 hoặc 11** |

Số byte trước nén phải được tính sau **serialization + charset encoding**. Số byte sau nén phải đo trên **encoded representation** được phát ra HTTP stack.

### Khi không biết trước encoded size

Server tạo báo cáo lớn rồi nén theo luồng thường không biết tổng số byte gzip/br trước khi gửi headers. HTTP/1.1 có thể dùng `Transfer-Encoding: chunked`; HTTP/2/3 có stream framing riêng. Đừng buffer toàn bộ chỉ để tính CL nếu điều đó làm tăng RAM/latency không cần thiết.

## 13. Gzip/br và HTTP/1.1 chunked: hai công việc khác nhau

Giả sử server đã nén JSON thành 30.000 byte gzip nhưng tạo bytes dần. Nó có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Transfer-Encoding: chunked
Vary: Accept-Encoding

[các chunk chứa bytes gzip; last chunk có size 0]
```

Đây là **ký hiệu minh họa**, không phải raw HTTP message có chunk-size hợp lệ. Chuỗi byte thực phải gồm chunk-size hệ 16, CRLF, chính xác N byte chunk-data, CRLF, last chunk `0` và trailer section kết thúc.

### Thứ tự ở phía server

1. Serialize JSON thành UTF-8.
2. **Nén** UTF-8 thành gzip/br content bytes.
3. Giao các content bytes đã nén cho HTTP/1.1 stack.
4. HTTP stack **đóng chunk** cho bytes được gửi.
5. Đóng gzip/br stream đúng cách để xuất phần kết thúc của content coding, rồi kết thúc H1 chunked message.

### Thứ tự ở phía client

1. HTTP parser xác định body theo **chunked framing**, đọc hết last chunk và trailers.
2. Dechunk để khôi phục chuỗi **gzip/br content bytes**.
3. Gỡ content coding bằng decoder tương ứng.
4. Decode UTF-8 rồi parse JSON hoặc format nghiệp vụ.

```mermaid
flowchart LR
    A["UTF-8 JSON"] -->|"gzip/br"| B["Encoded content bytes"]
    B -->|"HTTP/1.1 chunked"| C["Chunk-size + data + last chunk"]
    C -->|"HTTP client dechunk"| D["Encoded content bytes"]
    D -->|"gzip/br decode"| E["UTF-8 JSON"]
```

**Không được** gửi cả `Transfer-Encoding: chunked` và `Content-Length` trong cùng message do HTTP/1.1 sender tạo ra. Xung đột này là vấn đề **HTTP framing** và có thể tạo khác biệt parser ở proxy/origin.

### Chunked có nén không?

Không. `Transfer-Encoding: chunked` dùng size metadata để xác định độ dài message. Một chunked response hoàn toàn có thể mang content identity (không nén), gzip hoặc br. Một gzip response hoàn toàn có thể dùng CL mà **không chunked**.

## 14. HTTP/2 và HTTP/3: vẫn gzip/br nhưng không có chunk-size

HTTP/2 và HTTP/3 giữ nguyên ngữ nghĩa HTTP content coding nhưng có **stream framing** khác H1:

| Nội dung | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| `Content-Encoding: gzip/br` | Có | Có | Có |
| `Accept-Encoding` | Có | Có | Có |
| `Content-Length` | Có khi áp dụng; có thể quyết định H1 message length | Có thể có để đối chiếu content length | Có thể có để đối chiếu content length |
| `Transfer-Encoding: chunked` | Có cho message thích hợp | **Không** | **Không** |
| Kết thúc content | CL, chunked, close và ngoại lệ | DATA/HEADERS và `END_STREAM` | DATA/HEADERS và QUIC stream end |
| Header compression | Không có HPACK/QPACK | **HPACK** | **QPACK** |

Ví dụ logic HTTP/2:

```text
:status: 200
content-type: application/json
content-encoding: br
content-length: 25000
vary: accept-encoding

DATA frames: tổng 25000 byte Brotli content
END_STREAM
```

Đây là sơ đồ ngữ nghĩa, không phải raw H2 frame dump. H2/H3 **không dùng last chunk `0\r\n\r\n`**. HPACK/QPACK nén **headers**, không phải JSON body; không so kích thước HPACK/QPACK với `Content-Encoding: br`.

### Chuyển đổi HTTP version qua gateway

Gateway nhận H2 `br` có thể gửi cùng encoded content bytes sang một origin H1 bằng `Content-Length` hoặc chunked tùy tình huống. Nó phải dựng framing H1 đúng; **không tạo ra `Transfer-Encoding` trong H2/H3**. Nếu gateway giải nén/transcode, đó là một phép biến đổi representation **khác** với chuyển H2 DATA sang H1 chunked.

## 15. Streaming và TTFB: nén có thể làm người dùng đợi lâu hơn

Một báo cáo lớn được sinh dần:

```mermaid
sequenceDiagram
    participant A as Java report producer
    participant C as Compression encoder
    participant H as HTTP stack / proxy
    participant B as Browser
    A->>C: Phần CSV đầu tiên
    Note over C: Encoder có thể buffer để nén hiệu quả
    C->>H: Encoded bytes đầu tiên khi sẵn sàng
    H-->>B: Truyền một phần response
    A->>C: Các phần CSV tiếp theo
    C->>H: Thêm encoded bytes
    H-->>B: Thêm encoded content
    A->>C: Hết báo cáo
    C->>H: Kết thúc encoder / footer
    H-->>B: Kết thúc HTTP message/stream
    Note over B: Decode hoàn chỉnh, parse và xác minh dữ liệu
```

### Hai độ trễ khác nhau

- **TTFB (Time To First Byte):** thời gian tới byte response đầu tiên mà công cụ đo xác định, có thể bao gồm headers và phụ thuộc proxy.
- **Thời gian tới record đầu tiên có thể xử lý:** còn phụ thuộc encoder flush, content decoder, delimiter NDJSON/CSV/SSE và thời điểm parser có dữ liệu hoàn chỉnh.

Gzip/Brotli encoder có thể giữ bytes trong buffer trước khi xuất dữ liệu có ích. `flush()` ở tầng ứng dụng **không bảo đảm** client nhận record ngay: còn compressor, HTTP stack, TLS, proxy và hệ điều hành.

### Kết thúc encoder là bắt buộc

- Gzip stream cần kết thúc đúng để ghi trailer và cho decoder kiểm chứng.
- Brotli stream cũng cần được hoàn tất đúng theo API/codec, không thể coi “đã thấy vài byte giải nén được” là representation hoàn chỉnh.
- Với H1 chunked, cần thêm last chunk hợp lệ; nếu không có, HTTP message chưa hoàn tất ngay cả khi decoder vừa tạo được một số text.
- Với H2/H3, cần stream end hợp lệ; stream reset là lỗi, không phải dấu kết thúc thành công.

**Lựa chọn chất lượng nén rất cao có thể tăng startup latency.** Với SSE hoặc NDJSON real-time, hãy thử mức encode phù hợp, flush policy của codec và cả trường hợp **không nén**. Tối ưu byte đơn thuần có thể làm xấu độ trễ người dùng nhìn thấy.

## 16. Tốc độ mạng: công thức ước lượng tiết kiệm thời gian

Giả sử response JSON 100.000 byte, br còn 25.000 byte; mạng có tốc độ tải **1.000.000 bit/giây**, không tính protocol overhead, RTT hoặc congestion.

```text
Raw transfer time   = (100000 × 8) / 1000000 = 0.80 s
Br transfer time    = ( 25000 × 8) / 1000000 = 0.20 s
Network saving      = ( 75000 × 8) / 1000000 = 0.60 s
```

Nếu nén + giải nén tiêu tốn tổng **0,08 giây và không chồng lấp thời gian truyền**, lợi ích lý thuyết còn khoảng **0,52 giây** trước các chi phí khác. Đây là **ví dụ tính giả định**, không phải dự đoán chắc chắn cho hệ thống thực.

Giữ nguyên số byte tiết kiệm nhưng nâng tốc độ lên **100 Mbps**, lợi ích truyền tải chỉ còn khoảng **0,006 giây**; lúc này CPU encode/latency có thể chiếm ưu thế.

| Bối cảnh | Yếu tố dễ chi phối |
|---|---|
| Mạng chậm, JSON lớn | Số bytes giảm đáng kể |
| Mạng nhanh, payload nhỏ | Encode CPU/TTFB và overhead |
| Asset tĩnh được cache nhiều | Precompression thường đem lợi ích cao |
| API streaming record theo thời gian thực | Buffering, flush và latency của record |
| Client yếu CPU hoặc pin hạn chế | Decode cost cần đo |
| Proxy/CDN nằm gần client | Cache hit, edge compression, TLS và RTT |

**Không áp mô hình cộng thời gian một cách máy móc:** encode, network và decode có thể overlap; throughput còn thay đổi theo congestion, TCP/TLS/QUIC và trình duyệt. Benchmark với cùng payload/hạ tầng, ghi P50/P95/P99 thay vì chỉ một trung bình.

## 17. Cache và `Vary: Accept-Encoding`: lưu đúng biến thể

Một origin có thể phục vụ **cùng URI** bằng hai representations:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
ETag: "products-v12-gzip"
Vary: Accept-Encoding
Cache-Control: public, max-age=600

[bytes gzip]
```

Hoặc:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: br
ETag: "products-v12-br"
Vary: Accept-Encoding
Cache-Control: public, max-age=600

[bytes Brotli]
```

Hai ví dụ là **sơ đồ**, lược bỏ framing và dùng nội dung chú thích thay raw binary. `Vary: Accept-Encoding` cho cache biết header request này tham gia lựa chọn representation.

### Nếu thiếu Vary phù hợp

Một cache có thể trả body br cho client không hỗ trợ br, hoặc dùng sai encoded representation để xác thực ETag/range. Hậu quả có thể là lỗi decode, body sai hoặc cache behavior bất thường.

### Strong và weak validators

Nếu hai variants có **byte representation khác nhau**, không nên gán **cùng một strong ETag** như thể bytes giống nhau. Weak ETag có quy tắc weak comparison thể hiện sự tương đương ngữ nghĩa trong một số trường hợp; chọn validator theo HTTP semantics và caching design.

**Điểm quan trọng:** gzip/br không tự làm response cacheable. Caching còn phụ thuộc status, method, `Cache-Control`, `Expires`, validator, authentication, privacy và các quy tắc HTTP cache khác.

### Chọn static precompression hay dynamic compression

Một CDN có thể lưu sẵn gzip và br của file JS/CSS, hoặc origin tạo variants theo yêu cầu. Hệ thống nên quyết định nơi đặt chi phí CPU để không nén lại cùng nội dung liên tục ở nhiều hop. Nếu CDN tự nén/giải nén, cần kiểm tra `Vary`, `ETag` và metadata theo variant.

## 18. `304 Not Modified`, HEAD, `204`: không phải lúc nào có content để giải nén

Response không có body phải được xử lý **theo request method/status trước khi đọc Content-Length hoặc Content-Encoding**:

| Tình huống | Response body? | Điều nên đọc |
|---|---|---|
| `HEAD 200` | **Không có** | Content-Type, Encoding, Length, ETag, Cache-Control của GET tương ứng khi có |
| `304 Not Modified` | **Không có** | Validators/metadata để dùng cached representation |
| `204 No Content` | **Không có** | Status và metadata phù hợp; không được gửi CL/TE |
| `1xx Informational` | **Không có** | Thông tin tạm, có thể còn final response |
| `205 Reset Content` | Không được tạo content | Zero-length được biểu thị theo quy tắc H1 |
| `2xx CONNECT` truyền thống H1 | Không có HTTP response body thông thường | Sau headers chuyển sang tunnel |

Ví dụ HEAD:

```http
HEAD /v1/products?limit=500 HTTP/1.1
Host: api.shop.example
Accept-Encoding: br

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: br
Content-Length: 25000
ETag: "products-v12-br"
Vary: Accept-Encoding

```

**Không tải 25.000 byte Brotli trong response HEAD.** `Content-Length` trên HEAD, khi hợp lệ, mô tả độ dài hypothetical GET representation. Client kết thúc response ở header section. HEAD có thể bỏ CL khi chưa xác định được độ dài, **không được suy CL vắng mặt là 0**.

Tương tự, `304` có thể mang metadata liên quan encoded representation nhưng **không có body mới** để giải nén. Cache dùng lại representation đã lưu thích hợp. Client tự quản lý cache mà không còn body cũ phải có chiến lược lấy lại content.

## 19. Byte ranges: offset của gzip/br khác offset JSON sau giải nén

Một request GET range:

```http
GET /v1/reports/R-42/download HTTP/1.1
Host: api.shop.example
Range: bytes=100-199
Accept-Encoding: identity

```

Nếu server trả `206 Partial Content`, `Content-Range` chỉ vị trí **theo bytes của selected representation**. Nếu selected representation có `Content-Encoding: gzip` hoặc `br`, dải bytes thuộc **encoded representation**, không phải offset trong text JSON/CSV đã giải nén.

### Hệ quả khi resume download

1. Một slice giữa gzip/br stream thường không thể giải nén độc lập từ byte đầu tiên của slice.
2. Byte offset `100` của gzip/br **không đồng nghĩa** byte offset `100` của JSON.
3. Client phải ghép các đoạn từ **cùng representation version và cùng content coding**.
4. Dùng strong validator và `If-Range` thích hợp khi cần chắc chắn cùng phiên bản dữ liệu.
5. Nếu server bỏ qua Range và trả `200 OK`, không nối response toàn phần vào file cũ như một dải tiếp tục.

Đối với API streaming records, một HTTP byte range cũng có thể cắt **giữa JSON line hoặc UTF-8 character**, nên tầng record parser phải xử lý ranh giới riêng.

### Tại sao người dùng thường chọn identity cho tải dải?

Một số hệ thống chọn không nén hoặc phục vụ định dạng hỗ trợ random access để tải tiếp thuận lợi hơn. Đó là **quyết định thiết kế/hợp đồng**, không phải quy tắc bắt buộc cho mọi Range request. `Accept-Encoding: identity` có thể thể hiện ưu tiên/giới hạn coding, nhưng cần xem response thực tế được chọn.

## 20. Proxy/CDN reframe và transcode: hai thay đổi khác nhau

Giả sử có tuyến:

```mermaid
flowchart LR
    B["Browser HTTP/2"] --> E["Edge CDN"]
    E --> G["API Gateway"]
    G --> O["Java origin HTTP/1.1"]
    O --> G
    G --> E
    E --> B
```

**Reframing** là thay đổi cách **truyền cùng encoded content bytes**. Ví dụ upstream H1 chunked gzip → downstream H2 DATA gzip. Nội dung gzip giữ nguyên, còn chunk-size lines biến mất ở H2.

**Transcoding** là thay đổi **content coding/representation bytes**. Ví dụ origin gzip → CDN giải nén → CDN Brotli → browser. Khi đó encoded bytes khác hẳn, dù JSON đã giải nén là cùng nội dung nghiệp vụ.

| Gateway/CDN thực hiện | Việc phải kiểm tra |
|---|---|
| H1 chunked → H2 | Dechunk, dùng H2 DATA/END_STREAM, không giữ `Transfer-Encoding: chunked` |
| H2 → H1 chưa biết tổng bytes | Có thể gửi chunked H1 hợp lệ |
| gzip → br | Cập nhật `Content-Encoding`, CL nếu có, ETag/Vary/cache và range metadata |
| gzip → identity | Bỏ/đổi `Content-Encoding`, đo đúng bytes mới |
| identity → gzip | Thêm `Content-Encoding: gzip`, chọn validator phù hợp và Vary nếu negotiation |
| Nén xong rồi buffer toàn bộ | CL có thể là encoded byte length thực |
| Vừa nén streaming vừa gửi H1 | Chunked thích hợp hơn khi không biết trước encoded size |
| Upstream lỗi giữa stream | Không coi message incomplete là cached representation hợp lệ |

**Không được** giữ CL cũ sau khi đổi content coding. Trong HTTP/1.1, sender không được gửi đồng thời `Transfer-Encoding` và `Content-Length`. Nếu các hop parse ranh giới khác nhau, rủi ro request/response desynchronization xuất hiện.

### Một kết nối HTTP không phải toàn bộ hành trình

Nội dung thực có thể đi qua nhiều HTTP connections và versions. Không suy rằng vì browser thấy HTTP/2 thì Java origin cũng dùng HTTP/2. Khi chẩn đoán kích thước truyền, ghi rõ **hop nào**, **coding nào**, **framing nào** và **content bytes trước/sau transformation**.

## 21. Client cũng có thể nén request body, không chỉ server nén response

Hầu hết ví dụ HTTP tập trung vào **response compression**, nhưng một API nhập dữ liệu có thể nhận request content đã gzip hoặc br khi hợp đồng cho phép.

```http
POST /v1/imports HTTP/1.1
Host: api.shop.example
Content-Type: application/json
Content-Encoding: gzip
Content-Length: N

[N byte request content đã gzip]
```

Đây là **sơ đồ**, không phải message byte-for-byte. Một request thực tế cần thay N bằng số byte gzip hợp lệ và thay dòng chú thích bằng bytes thật.

### Server xử lý theo thứ tự nào?

1. HTTP parser xác minh **framing hợp lệ**: Content-Length, chunked hoặc stream framing theo phiên bản.
2. Đọc đủ **encoded request content** trong giới hạn được phép.
3. Kiểm tra `Content-Encoding` được server hỗ trợ.
4. Giải nén có **giới hạn decoded size/CPU/time**, rồi mới decode UTF-8 và parse JSON.
5. Validate schema, kiểm tra quyền truy cập, chính sách idempotency và xử lý nghiệp vụ.

Nếu server không hỗ trợ content coding của request, `415 Unsupported Media Type` có thể là status thích hợp. **Không** dùng `406 Not Acceptable` một cách máy móc: 406 thường liên quan việc server không thể tạo một *response representation* mà client chấp nhận.

### Nén request có tự động xảy ra khi gửi `Accept-Encoding`?

**Không.** `Accept-Encoding` trong request thông báo coding client muốn **nhận ở response**. Nó không có nghĩa JSON client đang gửi đã gzip. Muốn gửi request đã gzip, client/HTTP library phải tạo bytes đã nén và khai báo `Content-Encoding: gzip` đúng cách theo API contract.

## 22. Java: đo gzip trên cùng một payload, không đo bằng `String.length()`

JDK 11 có `GZIPOutputStream` và `GZIPInputStream`. Ví dụ độc lập sau **tạo dữ liệu JSONL lặp lại**, đo byte trước/sau gzip, kiểm tra giải nén khôi phục đúng dữ liệu:

```java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.Locale;
import java.util.zip.GZIPInputStream;
import java.util.zip.GZIPOutputStream;

public class GzipSizeDemo {
    public static void main(String[] args) throws IOException {
        String record = "{\"sku\":\"P-42\",\"price\":120000}\n";
        StringBuilder jsonl = new StringBuilder();
        for (int i = 0; i < 5_000; i++) {
            jsonl.append(record);
        }

        byte[] raw = jsonl.toString().getBytes(StandardCharsets.UTF_8);
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        try (GZIPOutputStream gzip = new GZIPOutputStream(buffer)) {
            gzip.write(raw);
        } // close() hoàn tất gzip stream và ghi trailer.
        byte[] encoded = buffer.toByteArray();

        byte[] decoded;
        try (GZIPInputStream gzip = new GZIPInputStream(
                new ByteArrayInputStream(encoded))) {
            decoded = gzip.readAllBytes(); // Chỉ dùng cho demo nhỏ.
        }

        if (!Arrays.equals(raw, decoded)) {
            throw new IOException("Data changed during gzip roundtrip");
        }

        double saving = 100.0 * (raw.length - encoded.length)
                / raw.length;
        System.out.println("Raw UTF-8 bytes: " + raw.length);
        System.out.println("Gzip bytes: " + encoded.length);
        System.out.printf(Locale.ROOT,
                "Saving: %.2f%%%n", saving);
    }
}
```

### Vì sao ví dụ này đáng tin hơn việc đo chuỗi?

- `raw.length` là **bytes UTF-8 thật** sau serialization.
- `encoded.length` là **gzip bytes thật** của encoder JDK chạy trong phiên đó.
- `Arrays.equals(raw, decoded)` kiểm tra **roundtrip không mất dữ liệu**.
- Kết quả số byte gzip **không được đoán trước** trong tài liệu; nó phụ thuộc dữ liệu và encoder.
- Không có HTTP ở đây, do đó chưa tính HTTP headers/framing, TLS hay cache.

### Không hiểu nhầm độ nén cực cao

5.000 bản ghi giống hệt nhau dễ nén rất mạnh. Dữ liệu sản phẩm thực tế có tên/ID/mô tả khác nhau, có thể nén kém hơn đáng kể. Để benchmark công bằng, dùng **mẫu dữ liệu đại diện**, không lấy một tệp toàn ký tự lặp hoặc 5.000 record giống nhau rồi ngoại suy cho mọi API.

**Giới hạn ví dụ:** `ByteArrayOutputStream` và `readAllBytes()` giữ toàn bộ bytes trong RAM; không dùng thẳng cho request/body kích thước không tin cậy. Production cần streaming decoder, hard limits và cancellation.

## 23. Java HttpServer: quan sát gzip + Content-Length và gzip + chunked

Một server demo loopback cung cấp ba endpoints:

| Endpoint | Content coding | Framing HTTP/1.1 |
|---|---|---|
| `/identity` | Không nén | Content-Length bằng độ dài JSON UTF-8 |
| `/gzip-fixed` | gzip | Content-Length bằng độ dài gzip bytes |
| `/gzip-stream` | gzip | Transfer-Encoding: chunked, không Content-Length |

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.zip.GZIPOutputStream;

public class GzipHttpServerDemo {
    private enum Mode { IDENTITY, GZIP_FIXED, GZIP_STREAM }

    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 8099), 0);
        byte[] json = "{\"id\":\"P-42\",\"price\":120000}"
                .getBytes(StandardCharsets.UTF_8);

        server.createContext("/identity",
                exchange -> respond(exchange, json, Mode.IDENTITY));
        server.createContext("/gzip-fixed",
                exchange -> respond(exchange, json, Mode.GZIP_FIXED));
        server.createContext("/gzip-stream",
                exchange -> respond(exchange, json, Mode.GZIP_STREAM));

        server.start();
        System.out.println("Demo server: http://127.0.0.1:8099");
    }

    private static byte[] gzip(byte[] raw) throws IOException {
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        try (GZIPOutputStream encoder = new GZIPOutputStream(buffer)) {
            encoder.write(raw);
        }
        return buffer.toByteArray();
    }

    private static void respond(
            HttpExchange ex, byte[] json, Mode mode) throws IOException {
        try {
            if (!"GET".equals(ex.getRequestMethod())) {
                ex.getResponseHeaders().set("Allow", "GET");
                ex.sendResponseHeaders(405, -1);
                return;
            }
            ex.getResponseHeaders().set(
                    "Content-Type", "application/json; charset=utf-8");
            ex.getResponseHeaders().set("Cache-Control", "no-store");

            if (mode != Mode.IDENTITY) {
                ex.getResponseHeaders().set("Content-Encoding", "gzip");
            }

            if (mode == Mode.GZIP_STREAM) {
                // JDK HttpServer: 0 nghĩa là stream/chunked H1,
                // KHÔNG phải HTTP header Content-Length: 0.
                ex.sendResponseHeaders(200, 0);
                try (GZIPOutputStream encoder = new GZIPOutputStream(
                        ex.getResponseBody())) {
                    encoder.write(json);
                }
            } else {
                byte[] payload = mode == Mode.GZIP_FIXED
                        ? gzip(json) : json;
                ex.sendResponseHeaders(200, payload.length);
                try (OutputStream out = ex.getResponseBody()) {
                    out.write(payload);
                }
            }
        } finally {
            ex.close();
        }
    }
}
```

Để chạy trên JDK có module HTTP server:

```bash
javac --add-modules jdk.httpserver GzipHttpServerDemo.java
java --add-modules jdk.httpserver GzipHttpServerDemo
```

### Những giới hạn phải nắm

- Server chỉ mở loopback `127.0.0.1:8099` để thực hành, không có TLS/auth/rate limits/shutdown mềm như production.
- Endpoint `/gzip-fixed` và `/gzip-stream` **bắt buộc gửi gzip** để quan sát, **không thực hiện `Accept-Encoding` negotiation**; không coi là mẫu cấu hình thực tế cho mọi client.
- Ví dụ này dùng gzip vì Java 11 standard library có encoder. **Không có Brotli encoder chuẩn đi kèm JDK 11**; muốn thử `br` cần thư viện phù hợp hoặc reverse proxy/CDN thực sự hỗ trợ.
- `GZIPOutputStream.close()` hoàn tất gzip stream. HTTP stack đóng chunked message khi response body stream được đóng.
- Một lần `encoder.write(json)` **không bảo đảm** tạo đúng một gzip block, một HTTP chunk hay một TCP packet.
- Body JSON gốc của endpoint là **28 byte UTF-8**; gzip body thực tế có thể **lớn hơn 28 byte** vì payload quá nhỏ.

### Vì sao không cần set thủ công Content-Length và Transfer-Encoding?

JDK `HttpServer` quyết định headers/framing theo `sendResponseHeaders` và response stream. Tự chèn CL/TE vào header khi thư viện đã quản lý có thể gây mâu thuẫn. Với server production, ưu tiên middleware/server connector có triển khai chuẩn HTTP.

## 24. Java HttpClient: đọc đúng bytes gzip rồi decode

Ví dụ Java 11+ nhận byte content của endpoint gzip và giải mã **một lần**, sau khi HTTP client đã xử lý message framing:

```java
import java.io.ByteArrayInputStream;
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.zip.GZIPInputStream;

public class GzipHttpClientDemo {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .build();
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("http://127.0.0.1:8099/gzip-fixed"))
                .timeout(Duration.ofSeconds(8))
                .header("Accept-Encoding", "gzip")
                .GET()
                .build();

        HttpResponse<byte[]> response = client.send(
                request, HttpResponse.BodyHandlers.ofByteArray());

        if (response.statusCode() != 200) {
            throw new IllegalStateException(
                    "HTTP status: " + response.statusCode());
        }
        String coding = response.headers()
                .firstValue("Content-Encoding")
                .orElse("identity");
        byte[] content = response.body();
        byte[] plain;

        if ("gzip".equalsIgnoreCase(coding.trim())) {
            try (InputStream decoded = new GZIPInputStream(
                    new ByteArrayInputStream(content))) {
                plain = decoded.readAllBytes(); // Demo nhỏ.
            }
        } else if ("identity".equalsIgnoreCase(coding.trim())) {
            plain = content;
        } else {
            throw new IllegalStateException(
                    "Unsupported content coding: " + coding);
        }

        System.out.println("Encoded bytes: " + content.length);
        System.out.println("Decoded bytes: " + plain.length);
        System.out.println(new String(plain, StandardCharsets.UTF_8));
    }
}
```

**Điều kiện của ví dụ:** JDK HttpClient được sử dụng theo cách nhận bytes content chưa được tự giải `Content-Encoding`. Với thư viện client khác hoặc middleware có **automatic decompression**, `response.body()` có thể đã chứa bytes giải nén. **Không bọc thêm GZIPInputStream khi client đã decode**, nếu không sẽ gặp lỗi như “Not in GZIP format”.

### Với Brotli trong Java thì sao?

Java 11 standard library không cung cấp `BrotliInputStream`. Cần **một implementation Brotli được bảo trì** hoặc một HTTP client có content decoding hỗ trợ br. API, package và dependency khác nhau theo thư viện; không thể thay đơn giản tên `GZIPInputStream` thành `BrotliInputStream` khi JDK không có lớp đó.

**Trên production**, tránh `ofByteArray()` + `readAllBytes()` cho body lớn: áp giới hạn encoded và decoded bytes, streaming, cancellation và deadline. Đo CPU/memory giải mã trên thiết bị và dữ liệu thực.

## 25. `curl`: đo và quan sát gzip/br mà không lẫn số byte

Trong môi trường test, sau khi Java server ở mục 23 đang chạy:

```bash
# JSON gốc: xem headers và body identity
curl --http1.1 -i http://127.0.0.1:8099/identity

# Gzip fixed-length: --compressed yêu cầu và giải content coding được hỗ trợ
curl --http1.1 --compressed -i http://127.0.0.1:8099/gzip-fixed

# Gzip streaming/chunked: curl dechunk và decode content
curl --http1.1 --compressed -i http://127.0.0.1:8099/gzip-stream

# Chỉ quan sát headers, tránh in gzip binary lên terminal
curl --http1.1 -sS -D - -o /dev/null http://127.0.0.1:8099/gzip-stream
```

Với Windows PowerShell 5.1, `curl` có thể là alias `Invoke-WebRequest`; nếu muốn dùng đúng curl binary:

```powershell
curl.exe --http1.1 --compressed -i http://127.0.0.1:8099/gzip-fixed
curl.exe --http1.1 -sS -D - -o NUL http://127.0.0.1:8099/gzip-stream
```

### Các cờ có ý nghĩa gì?

| Tùy chọn | Mục đích |
|---|---|
| `--http1.1` | Giữ H1 để quan sát CL hoặc chunked |
| `-i` | In status/headers với body |
| `-D -` | In response headers ra stdout |
| `-o /dev/null`/`-o NUL` | Không in binary ra màn hình |
| `--compressed` | Gửi danh sách codings curl hỗ trợ và tự giải content coding khi nhận |
| `--raw` | Không tự decode transfer/content coding; dùng cẩn trọng khi cần byte thô |
| `-v` | Xem metadata kết nối và request/response headers |
| `-w` | Xuất số liệu đo có tên, ví dụ bytes/thời gian theo định nghĩa của curl |

### Vì sao `--raw` cần hiểu rõ?

Nếu kết hợp `--raw` với response **chunked + gzip**, raw output có thể còn **chunk-size lines/CRLF**. Nó **không phải** một file gzip sạch; trước tiên phải dechunk bằng parser H1 rồi mới giải gzip. Không đưa byte raw chunked trực tiếp vào gzip decoder.

### Đo bằng curl với cùng URL và những header khác nhau

Đối với **một endpoint thật có hỗ trợ chọn gzip/br** trong môi trường đã được cấp quyền, có thể đo:

```bash
curl -sS -H 'Accept-Encoding: identity' -o /dev/null \
  -w 'identity: downloaded=%{size_download} bytes; total=%{time_total}s\n' \
  'https://api.example.test/v1/reports/R-42'

curl -sS -H 'Accept-Encoding: gzip' -o /dev/null \
  -w 'gzip: downloaded=%{size_download} bytes; total=%{time_total}s\n' \
  'https://api.example.test/v1/reports/R-42'

curl -sS -H 'Accept-Encoding: br' -o /dev/null \
  -w 'br: downloaded=%{size_download} bytes; total=%{time_total}s\n' \
  'https://api.example.test/v1/reports/R-42'
```

**Các lệnh này là hướng dẫn minh họa**, tên miền `api.example.test` không phải API hoạt động sẵn. Khi đo thật, kiểm tra **response status, Content-Encoding, Vary và Content-Length** trước khi gắn nhãn “gzip/br”, vì server có thể chọn identity. Đồng thời kiểm tra phiên bản curl/metric `size_download` mà công cụ công bố: nó là số liệu download của curl, **không được tự coi là toàn bộ bytes TCP/TLS trên dây**.

Để so sánh công bằng, dùng cùng resource version/ETag, cùng query, authentication, cache policy, HTTP version khi có thể, và đo lặp nhiều lần. Một lần kết nối hoặc cache hit không thể chứng minh compression algorithm nào nhanh hơn.

### Không dùng `curl -I` để tính body đã tải

`curl -I` gửi HEAD; có thể thấy `Content-Encoding: br` và `Content-Length` của hypothetical GET nhưng **không tải representation bytes**. Dùng GET khi muốn quan sát payload transfer thật.

## 26. Khi body nén bị hỏng hoặc chưa hoàn tất: phân biệt tầng lỗi

Nén tạo thêm một lớp decoder, nên khi request/response thất bại cần phân loại lỗi trước khi retry:

| Tình huống | Tầng lỗi chủ yếu | Không được kết luận |
|---|---|---|
| H1 CL=30.000 nhưng EOF sau 20.000 byte | HTTP message incomplete | “Có thể giải được một phần nên đã đủ body” |
| H1 chunked thiếu last chunk | HTTP transfer framing | “Socket đóng là kết thúc chunked hợp lệ” |
| H2/H3 stream reset | HTTP/transport stream | “Đã nhận status 200 thì tải xong” |
| H1 close-delimited kết thúc bằng EOF | Có thể hoàn tất theo framing | “Gzip/JSON/nghiệp vụ chắc đã đầy đủ” |
| Gzip trailer/CRC không đúng | Content decoder hoặc bytes đã hỏng | “Lỗi JSON parser đơn thuần” |
| Header `Content-Encoding: br` nhưng thực gửi gzip | Metadata/content coding mismatch | “Tự thử mọi decoder rồi bỏ qua hợp đồng” |
| Header `Content-Encoding` khai gzip nhưng client đã auto-decode | Double-decompression | “Server nhất thiết gửi gzip hỏng” |
| JSON parse lỗi sau giải nén hợp lệ | Media type/schema/content | “HTTP framing chắc chắn sai” |
| Có lỗi DNS/TLS trước response | Network/security connection | “Server đã trả HTTP 500” |

**Có thể có HTTP response status mà body vẫn chưa hoàn tất.** Ví dụ Java HttpClient có thể nhận headers/response metadata trước khi đọc stream body; lỗi gzip hoặc chunked xảy ra sau đó.

### Không tự gán status cho lỗi mạng

`502 Bad Gateway` hoặc `504 Gateway Timeout` là **HTTP statuses** khi gateway thực sự tạo response. DNS failure, TCP reset, TLS handshake failure hay client timeout có thể xảy ra **trước khi có status HTTP**. Một request `POST` bị timeout **không chứng minh server chưa commit**; cần chính sách idempotency/status lookup riêng.

### Cache và incomplete encoded representation

Không cache một representation mà HTTP framing chưa hoàn tất hoặc codec báo lỗi. Ngay cả khi gzip CRC hợp lệ, ứng dụng còn phải kiểm tra số record, schema, checksum nghiệp vụ hoặc version khi contract yêu cầu; codec không biết server **định tạo bao nhiêu sản phẩm**.

## 27. Bảo mật: decompression bomb, side channel và nội dung không tin cậy

### 27.1. Nén mạnh có thể tạo tỉ lệ giải nén cực lớn

Giả sử một request gzip chỉ **20 KB** nhưng sau giải nén thành **200 MB**. Giới hạn `Content-Length <= 1 MB` của **encoded body** không bảo vệ server khỏi dung lượng output 200 MB.

Cần giới hạn ít nhất:

1. **Encoded bytes** nhận theo HTTP.
2. **Decoded bytes** được phép sinh ra.
3. CPU time và memory của decoder.
4. Tỷ lệ giãn nở quá lớn nếu phù hợp.
5. Độ lớn JSON array/string, số bản ghi, độ sâu cấu trúc và concurrency.

Đặt giới hạn ở nhiều hop: edge, gateway, HTTP server, content decoder và application validator. Một body mã hóa hợp lệ **không có nghĩa** an toàn để xử lý không giới hạn.

### 27.2. Compression side-channel dù đã dùng HTTPS

Khi một response trộn **secret** (ví dụ một token nhạy cảm) với **text do bên không tin cậy có thể điều khiển**, kích thước ciphertext sau nén có thể rò rỉ quan hệ giữa input và secret trong một số mô hình tấn công. TLS mã hóa **nội dung**, nhưng không nhất thiết che được **kích thước**.

Biện pháp giảm thiểu tùy thiết kế:

- Không phản chiếu input attacker và secret trong cùng response được nén khi có nguy cơ.
- Cân nhắc tắt compression cho endpoint nhạy cảm cụ thể.
- Tránh đưa token/credential vào HTML/JSON không cần thiết; sử dụng CSRF/authorization controls đúng cách.
- Đánh giá mô hình đe dọa thực tế thay vì tắt nén cho toàn bộ ứng dụng vô điều kiện.

### 27.3. Metadata và framing không nhất quán

Gateway đổi content coding mà quên CL, server gửi đồng thời H1 CL/TE, hoặc proxy/origin parse duplicate headers khác nhau có thể gây desynchronization. Giải pháp: dùng HTTP parser chuẩn, **không chấp nhận framing mơ hồ**, reframe đúng theo từng hop, không trả connection lỗi về pool.

### 27.4. Log và dữ liệu cá nhân

Đừng log raw body gzip/br, cookie, `Authorization` hay dữ liệu khách hàng chỉ để đo compression ratio. Ghi **metrics tổng hợp** theo media type, route, coding và byte counts; che dữ liệu nhạy cảm khi chụp trace. Payload nén không phải một biện pháp bảo mật thông tin.

## 28. Kịch bản tích hợp: CDN chọn Brotli, origin Java chọn gzip

Một ứng dụng có hai loại nội dung: **tài nguyên giao diện tĩnh** (JS/CSS) và **API sản phẩm động**. Nhóm vận hành muốn giảm chi phí băng thông mà không làm API chậm.

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant D as CDN
    participant A as Java API
    B->>D: GET /assets/app.js, Accept-Encoding br/gzip
    Note over D: Asset tĩnh đã precompress br
    D-->>B: 200 + Content-Encoding br + bytes nhỏ
    B->>D: GET /v1/products?limit=500
    D->>A: Request tới origin
    A-->>D: JSON content gzip theo hợp đồng
    Note over D: CDN có thể giữ gzip hoặc transcode nếu được phép
    D-->>B: 200 + selected content coding đúng
    Note over B: Browser tự decode; ứng dụng parse JSON
```

### Quyết định kiến trúc đề xuất theo từng loại nội dung

| Tài nguyên | Ưu tiên thử | Vì sao |
|---|---|---|
| JS/CSS phiên bản hóa và cache dài | Precompressed `br`, fallback gzip/identity | Encoder quality cao làm một lần, serve nhiều lần |
| HTML động, có yếu tố nhạy cảm | gzip/br quality vừa phải hoặc tắt khi có side-channel risk | Đánh đổi byte/CPU/latency/bảo mật |
| JSON nhiều record, ít thay đổi | gzip/br + cache với `Vary: Accept-Encoding` phù hợp | Có thể giảm byte đáng kể |
| JSON cực nhỏ / health response | Thường không nén | Overhead và CPU có thể lớn hơn lợi ích |
| Video/ảnh/ZIP | Thường bỏ compression HTTP thêm | Dữ liệu đã nén chuyên dụng |
| SSE/NDJSON liên tục | Thử no-compression hoặc codec/flush strategy phù hợp | Cần độ trễ record và backpressure ổn định |

**Kế hoạch đo** nên gồm cùng phiên bản payload và các biến thể identity, gzip, br: encoded byte count; CPU encode/decode; P50/P95/P99 latency; cache hit; tỷ lệ lỗi và throughput. Chỉ bật rộng khi đạt các mục tiêu công suất và độ trễ của sản phẩm.

### Nếu CDN quyết định chuyển gzip từ origin sang br cho browser

Không chỉ thay header `Content-Encoding: gzip` thành `br`. CDN phải **giải gzip rồi mã hóa Brotli thật**; cập nhật kích thước, validator/ETag, Vary/cache và range metadata theo representation mới. Nếu CDN không đổi bytes thì **không được nói coding khác**.

## 29. Những hiểu lầm thường gặp

| Nhận định | Đúng/sai | Giải thích |
|---|---|---|
| “Gzip luôn giảm 70% JSON.” | **Sai** | Tỷ lệ phụ thuộc dữ liệu và encoder |
| “Brotli luôn nhỏ hơn gzip.” | **Sai** | Thường tốt với một số web text/cấu hình, nhưng phải đo |
| “Nén 75% nghĩa tải nhanh hơn 75%.” | **Sai** | Còn CPU/RTT/TLS/proxy/cache/latency |
| “Brotli quality cao là lựa chọn mặc định cho mọi POST API.” | **Sai** | Encode cost có thể quá lớn, không hợp real-time |
| “Gzip body luôn nhỏ hơn original.” | **Sai** | Payload nhỏ chịu format overhead |
| “Content-Length của gzip = JSON UTF-8 length.” | **Sai** | CL dùng encoded content byte length khi áp dụng |
| “Content-Length là số ký tự hiển thị.” | **Sai** | Byte khác Unicode code unit |
| “Chunked và gzip là cùng một loại nén.” | **Sai** | Chunked là H1 transfer framing |
| “HTTP/2/3 dùng Transfer-Encoding: chunked.” | **Sai** | H2/H3 dùng stream framing |
| “HPACK/QPACK nén JSON body.” | **Sai** | Chúng nén header fields |
| “Header `Accept-Encoding: br` chắc chắn nhận br.” | **Sai** | Server quyết định selected representation theo semantics |
| “Client gửi `Accept-Encoding` nghĩa request body đã gzip.” | **Sai** | Muốn nén request phải áp dụng coding và khai CE |
| “Browser fetch phải tự GZIPInputStream cho response.” | **Sai** | Browser thường auto decode response |
| “Strong ETag có thể dùng chung tùy ý cho gzip/br.” | **Sai** | Encoded representation bytes khác nhau |
| “Range offset sau giải nén bằng offset gzip/br.” | **Sai** | Range tính trên selected representation bytes |
| “HEAD có CL là đã tải content.” | **Sai** | HEAD không có body |
| “304 có Content-Encoding là có gzip body mới.” | **Sai** | 304 không có response content |
| “CRC32 của gzip thay được chữ ký số.” | **Sai** | CRC chỉ phát hiện một số lỗi, không xác thực |
| “Gzip 20 KB giải ra 200 MB vẫn an toàn vì CL nhỏ.” | **Sai** | Phải giới hạn decoded output và CPU |
| “HTTPS loại bỏ mọi compression side-channel.” | **Sai** | Kích thước vẫn có thể lộ trong một số mô hình |
| “Một HTTP chunk là một record JSON.” | **Sai** | Framing và record parsing là hai tầng |

## 30. Bài tập tự kiểm tra và đáp án gợi ý

### Bài 1 — tỷ lệ tiết kiệm

JSON gốc 100.000 byte, gzip 30.000 byte. Gzip tiết kiệm bao nhiêu byte và bao nhiêu phần trăm?

**Đáp án:** 70.000 byte và 70% so với original.

### Bài 2 — chênh lệch Brotli và gzip

Với original 100.000 byte, gzip 30.000 byte, br 25.000 byte: Brotli giảm bao nhiêu **điểm phần trăm tiết kiệm** và bao nhiêu **phần trăm bytes so với gzip**?

**Đáp án:** 5 điểm phần trăm; ít hơn gzip khoảng 16,7% (5.000/30.000).

### Bài 3 — compression ratio

`C/U = 0,25` nghĩa là gì?

**Đáp án:** Encoded content còn 25% số byte original, giảm 75%; muốn diễn đạt `U/C` thì bằng 4 lần. Phải nói rõ quy ước ratio.

### Bài 4 — Content-Length khi gzip

UTF-8 JSON dài 100.000 byte, gzip body thật dài 30.000 byte, HTTP/1.1 dùng CL. Header cần là bao nhiêu?

**Đáp án:** `Content-Length: 30000`, nếu đúng 30.000 byte encoded content được gửi.

### Bài 5 — gzip và chunked

Server gửi `Content-Encoding: gzip` với `Transfer-Encoding: chunked`. Client gỡ cái nào trước?

**Đáp án:** Dechunk ở HTTP layer rồi giải gzip, decode charset và parse dữ liệu.

### Bài 6 — overhead chunked

Wire body `5\r\nhello\r\n0\r\n\r\n` có bao nhiêu byte transfer-coded và bao nhiêu content?

**Đáp án:** 15 byte transfer-coded body, 5 byte content.

### Bài 7 — payload nhỏ

Body `{"ok":true}` dài 11 byte ASCII. Có chắc gzip sẽ nhỏ hơn không?

**Đáp án:** Không. Format gzip có overhead, có thể lớn hơn original.

### Bài 8 — ngưỡng nén

Tại sao không bật chất lượng Brotli cao nhất cho mọi response động?

**Đáp án:** Encode cost/CPU, memory và TTFB có thể làm chậm ứng dụng; cần benchmark, xét tĩnh/động và network savings.

### Bài 9 — `Accept-Encoding`

Client gửi `Accept-Encoding: br, gzip`. Có bắt buộc server trả Brotli không?

**Đáp án:** Không. Nó nói codings client chấp nhận; server chọn representation theo semantics/chính sách.

### Bài 10 — q=0

Client gửi `Accept-Encoding: gzip;q=0`. Chỉ kiểm tra chuỗi `includes("gzip")` rồi nén gzip có đúng không?

**Đáp án:** Không. q=0 biểu thị coding không được chấp nhận; cần parser negotiation chuẩn.

### Bài 11 — API request gzip

Client gửi `Accept-Encoding: gzip` nhưng request JSON vẫn uncompressed. Điều gì còn thiếu nếu muốn **gửi** request nén?

**Đáp án:** Cần thực sự nén request content bytes và khai `Content-Encoding: gzip` theo hợp đồng; không nhầm với Accept-Encoding của response.

### Bài 12 — media type

Response có `Content-Type: application/json` và `Content-Encoding: br`. Bên nhận có parse raw br bytes thành JSON trực tiếp được không?

**Đáp án:** Không. Phải giải content coding br trước.

### Bài 13 — cache

Same URL có variants gzip và br. Header quan trọng để cache phân biệt theo request header nào?

**Đáp án:** `Vary: Accept-Encoding` nếu selection thực sự phụ thuộc Accept-Encoding; validators/ETag cũng cần phù hợp.

### Bài 14 — strong ETag

Hai variants gzip và br chứa JSON tương đương nhưng bytes khác nhau. Có nên dùng cùng strong ETag?

**Đáp án:** Không tùy tiện. Strong validator cần tuân thủ semantics của representation; thường cần strong ETags riêng cho encoded variants.

### Bài 15 — Range

Client muốn tiếp tục ở byte thứ 100 của JSON đã giải nén, gửi `Range: bytes=100-199` tới gzip representation. Đây có phải vị trí tương ứng?

**Đáp án:** Không. Range dùng offset của **encoded selected representation**, không phải plaintext offset.

### Bài 16 — HEAD

HEAD trả `Content-Encoding: br`, `Content-Length: 25000`. Client có thực nhận 25.000 byte compressed body không?

**Đáp án:** Không. HEAD không có body; metadata mô tả GET hypothetical khi hợp lệ.

### Bài 17 — stream lỗi

Gzip data có thể giải được vài record, nhưng HTTP/1.1 chunked thiếu last chunk. Message đã hoàn tất chưa?

**Đáp án:** Chưa. Phải kiểm tra framing đầy đủ và codec kết thúc hợp lệ; record đã nhận không chứng minh toàn bộ message hoàn tất.

### Bài 18 — Java Brotli

Java 11 có sẵn `BrotliInputStream` giống `GZIPInputStream` không?

**Đáp án:** Không trong standard library. Cần implementation/thư viện hoặc HTTP client/edge có hỗ trợ Brotli.

### Bài 19 — side channel

Tại sao TLS không tự loại bỏ mọi nguy cơ nén response chứa secret và input attacker?

**Đáp án:** Độ dài encoded/ciphertext có thể quan sát được trong một số mô hình; nén làm độ dài phụ thuộc nội dung, cần đánh giá và tách/tắt nén khi phù hợp.

### Bài 20 — bandwidth

Giảm từ 100.000 byte xuống 25.000 byte ở mạng lý tưởng 1 Mbps tiết kiệm bao nhiêu thời gian **chỉ tính bytes content**?

**Đáp án:** 75.000 byte × 8 / 1.000.000 bit/s = **0,6 giây**, chưa tính encode/decode và overhead.

### Bài 21 — gateway

Gateway giải gzip rồi nén lại br, giữ nguyên `Content-Length` của gzip. Đúng hay sai?

**Đáp án:** Sai. Nó đã đổi representation bytes; phải kiểm tra và tạo CL/Content-Encoding/ETag/Vary/cache/range metadata phù hợp.

### Bài 22 — decompression bomb

Encoded request 20 KB giải ra 200 MB. Đặt max body size 1 MB ở HTTP parser đã đủ?

**Đáp án:** Chưa đủ. Cần giới hạn decoded bytes, CPU/time, memory và schema/record limits sau giải nén.

## 31. Checklist chọn, triển khai và đo gzip/br

1. **Chủ đề content:** Đây là JSON/text thực sự dễ nén hay JPEG/ZIP/video đã nén?
2. **Encoded variants:** Có nắm `Content-Encoding: gzip` và `br` khác identity ra sao không?
3. **Byte accounting:** Đã đo UTF-8 raw bytes, encoded bytes và network overhead thành ba lớp riêng chưa?
4. **Compression math:** Có phân biệt tỷ lệ tiết kiệm, compression factor và percentage points không?
5. **Độ nhỏ:** Response nhỏ có lợi ích vượt compression overhead/CPU không?
6. **Encode quality:** Đã benchmark gzip/br quality trên representative payload thay vì giả định br luôn tốt?
7. **Static/dynamic:** Asset tĩnh có thể precompress; response động cần đo CPU/TTFB?
8. **Latency:** Có đo TTFB, time-to-first-record, total time và P95/P99 không?
9. **Negotiation:** `Accept-Encoding` và q-values được xử lý đúng, không chỉ tìm chuỗi `gzip`?
10. **Selected representation:** `Content-Encoding` công bố chính xác bytes đang gửi?
11. **CL:** `Content-Length` khi áp dụng bằng **encoded content bytes**, không phải text length?
12. **H1 framing:** CL và TE không cùng gửi; chunked có last chunk/trailers đúng?
13. **H2/H3:** Không sử dụng chunked, có stream end hợp lệ và kiểm tra CL consistency?
14. **Cache:** Có `Vary: Accept-Encoding` nếu lựa chọn coding phụ thuộc header; ETags phù hợp variants?
15. **HEAD/304:** Không đọc body của HEAD, 304 hoặc 204; không nhầm metadata với content?
16. **Ranges:** Resume theo byte offset của đúng selected encoded representation và validator?
17. **Proxy/CDN:** Reframe khác transcode; sau biến đổi có cập nhật CL/CE/ETag/Vary/Range đúng?
18. **Request compression:** Có hỗ trợ/giới hạn encoded+decoded body, và trả lỗi khi coding không được hỗ trợ?
19. **Client behavior:** Browser có auto-decode; Java library có auto-decode hay cần decoder cụ thể?
20. **Brotli support:** Java/JDK hoặc tooling thực tế có decoder/encoder Brotli tương thích không?
21. **Stream completeness:** H1 last chunk, CL byte count, H2/H3 stream end và gzip/br stream end đều được kiểm tra?
22. **Resource limits:** Giới hạn decoded output, CPU, RAM, thời gian, concurrency và record sizes?
23. **Security:** Response có trộn secret với input không tin cậy cần cân nhắc tắt nén?
24. **Observability:** Metric định nghĩa đúng tầng; log đủ coding/version/hop nhưng không lộ token hoặc body?
25. **Nghiệp vụ:** JSON/schema/count/validator và trạng thái commit có được kiểm tra sau decoding?

**Điểm cần ghi nhớ:** gzip và Brotli (`br`) có thể giảm rất nhiều **byte representation**, đặc biệt với JSON, HTML, CSS và JavaScript lặp cấu trúc; tuy nhiên **mức tiết kiệm không cố định và không tỷ lệ trực tiếp với tốc độ**. Hãy phân biệt **UTF-8 bytes chưa nén**, **encoded content bytes**, **HTTP framing overhead** và **network bytes**. `Content-Encoding` cho biết coding được áp dụng; `Accept-Encoding` hỗ trợ lựa chọn; `Content-Length` khi có phải khớp encoded content bytes; H1 chunked và H2/H3 stream framing là các cơ chế khác. Chỉ chọn gzip/br sau khi đo trên dữ liệu và hạ tầng thực, đồng thời bảo vệ cache variants, byte ranges, stream completeness, giới hạn giải nén và dữ liệu nhạy cảm.
