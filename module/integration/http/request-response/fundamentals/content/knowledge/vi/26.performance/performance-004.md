# Kích thước yêu cầu, phản hồi và ảnh hưởng của nén

Một ứng dụng di động gửi `GET /products` và nhận JSON 2 MiB. Khi kết nối Wi‑Fi tốt, thời gian tải có thể chấp nhận được; trên mạng di động độ trễ cao, body lớn khiến người dùng chờ lâu và tốn dữ liệu. Bật `Content-Encoding: gzip` có thể thu nhỏ JSON còn vài trăm KiB, nhưng lại cần CPU để nén/giải nén. Nếu body đã là JPEG hoặc ZIP, nén thêm có thể **không tiết kiệm được byte nào**, thậm chí khiến response lớn hơn. Với request upload, câu chuyện đảo chiều: server phải nhận, giới hạn, giải mã và kiểm tra dữ liệu **do client gửi**, có nguy cơ bị khai thác nếu tin vào kích thước khai báo.

Bài **“Kích thước yêu cầu, phản hồi và ảnh hưởng của nén”** thuộc chương **Hiệu năng** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Ta tiếp tục hành trình URL → HTTP method → request headers/body → gateway/server → response status/headers/body → client trên HTTP/1.1, HTTP/2 và HTTP/3. Trọng tâm là **đo đúng kích thước ở từng lớp, thương lượng nén bằng `Accept-Encoding`/`Content-Encoding`, quyết định khi nào nên nén, bảo vệ server khỏi payload quá lớn và giải nén phình to**, cùng bài thực hành Java 17, browser Fetch và `curl`.

> **Phạm vi:** Các số byte, độ trễ, tỷ lệ nén, giới hạn body và cấu hình trong bài là **giả định minh họa**. Phần ví dụ localhost được giới hạn kích thước và số requests; không phải khuyến nghị bật nén mọi payload hoặc thử tải vào hệ thống thật.

## 1. Một request/response HTTP có nhiều loại “kích thước”

Cùng một HTTP exchange có nhiều cách đếm byte, không được gọi tất cả là “body size”:

| Đại lượng | Đếm thứ gì? | Vì sao quan trọng? |
|---|---|---|
| **Request URL/target length** | Path + query, bao gồm các ký tự đã percent-encode | Có thể gặp giới hạn request-line/`:path` và thông tin nhạy cảm trong URL |
| **Request headers size** | Tên, giá trị các fields; serialization/framing tùy giao thức | Header/cookie/token quá lớn có thể bị từ chối |
| **Request body encoded size** | Bytes của representation **sau content coding**, trước/sau transfer framing tùy metric | Giới hạn upload qua gateway và network |
| **Request body decoded size** | Bytes khi bỏ `Content-Encoding` nếu có | Memory/CPU, parser và validation |
| **Response headers size** | Fields `Content-Type`, `Cache-Control`, `Set-Cookie`, v.v. | Nhiều cookies/metadata có thể tốn bytes/latency |
| **Response body encoded size** | Body representation sau gzip/br/zstd nếu áp dụng | Dung lượng truyền thực tế ở HTTP content layer |
| **Response body decoded size** | Body sau khi giải content coding | RAM, parse và kết quả ứng dụng dùng |
| **Transfer/framing overhead** | HTTP/1.1 chunk framing, HTTP/2/3 frame metadata | Bytes trên transport có thể lớn hơn encoded representation |
| **Transport/security overhead** | TCP/IP/TLS hoặc QUIC/UDP/IP packets | Tổng wire bytes lớn hơn HTTP payload |
| **Application object size** | Object/map/DOM/image pixels sau parse | Không nhất thiết bằng JSON bytes hoặc body decoded size |

Một response có **`Content-Length: 50000`** không có nghĩa ứng dụng chỉ dùng 50 KB RAM: JSON parser có thể tạo hàng nghìn objects, hoặc ảnh nén 50 KB có thể giải thành hàng chục MiB pixels.

## 2. Những lớp biến đổi trên đường đi từ object tới wire

Một JSON response có thể đi qua:

```mermaid
flowchart LR
    A["Object / dữ liệu DB"] --> B["Serialize JSON UTF-8"]
    B --> C["Content coding: gzip/br/zstd (tùy chọn)"]
    C --> D["HTTP message/frames"]
    D --> E["TLS/QUIC và network packets"]
    E --> F["Client nhận encoded body"]
    F --> G["Giải Content-Encoding"]
    G --> H["Parse JSON/validate schema"]
    H --> I["Application objects"]
```

Với request, chuỗi tương tự đi theo chiều ngược: client serialize → có thể nén → gửi → server nhận encoded bytes → giải nén → parse/validate → xử lý.

### Phân biệt ba thao tác

- **Serialization** chuyển cấu trúc dữ liệu thành representation bytes, chẳng hạn object Java → UTF-8 JSON.
- **Compression (content coding)** biến đổi bytes để giảm kích thước representation, ví dụ gzip/br; bên nhận giải mã trước khi parse JSON.
- **Encryption** bảo vệ kênh liên lạc như TLS, **không phải nén**. Dữ liệu đã mã hóa thường không nén hiệu quả, vì vậy nội dung nên được nén **trước** khi TLS bảo vệ ở phía gửi.

HTTP/2 dùng **HPACK** và HTTP/3 dùng **QPACK** để nén **header fields**. Chúng **khác** `Content-Encoding: gzip` dùng cho **body**. Bật HTTP/2/3 không tự bảo đảm body JSON được nén.

## 3. Đơn vị KB, KiB, MB và MiB

Hai hệ đơn vị thường gặp:

| Đơn vị | Số byte |
|---|---:|
| 1 kB | 1.000 |
| 1 KiB | 1.024 |
| 1 MB | 1.000.000 |
| 1 MiB | 1.048.576 |

Một file `1 MiB` có 1.048.576 bytes, **không phải** 1.000.000 bytes. Khi giới hạn request size, ghi rõ dạng bytes hoặc MiB để tránh sự cố ở biên.

Ví dụ API giới hạn **1 MiB**:

```text
maxDecodedBodyBytes = 1_048_576
```

Giới hạn đó cần được áp dụng ở **đúng tầng và đúng đại lượng**. Một reverse proxy có thể giới hạn **bytes nhận trên mạng/encoded body**, trong khi JSON decoder cần giới hạn **decoded body** sau giải nén.

### Ký tự khác byte

Một chuỗi có dấu tiếng Việt thường cần nhiều hơn một byte/ký tự trong UTF-8. `Content-Length` nói về **octets**, không phải số lượng ký tự Unicode hay số ký tự hiển thị. Không dùng `String.length()` của Java để đặt `Content-Length` cho chuỗi UTF-8.

```java
String text = "Xin chào HTTP";
int charactersInUtf16 = text.length();
int bytesInUtf8 = text.getBytes(
    java.nio.charset.StandardCharsets.UTF_8
).length;

System.out.println(charactersInUtf16);
System.out.println(bytesInUtf8);
```

Số byte có thể khác số code units vì dấu và Unicode. Với HTTP message framing, hãy đo **bytes thực tế gửi**.

## 4. Vì sao body lớn tác động tới latency và throughput?

Để hình dung chi phí tải body, dùng phép ước lượng đơn giản:

\[
T_{\mathrm{transfer}}\ \gtrsim\
\frac{S_{\mathrm{wire}}\times 8}{B_{\mathrm{effective}}}
\]

Trong đó `S_wire` là số bytes truyền hữu ích ở tầng đo, `B_effective` là băng thông hữu hiệu tính bằng bits/s. Dấu `≳` nhắc rằng còn RTT, retransmission, protocol overhead, scheduling, flow control và congestion.

Ví dụ tải 2 MiB trên đường truyền đạt hiệu dụng **4 Mbit/s**:

\[
2\times 1{,}048{,}576 \times 8 / 4{,}000{,}000
\approx 4{,}19\ \mathrm{s}.
\]

Nếu content coding giảm body xuống 250 KiB, thời gian truyền tương tự có thể gần **0,52 s** theo mô hình lý tưởng; vẫn phải tính chi phí nén/giải nén, network setup và server time.

### Mô hình tổng hợp có chi phí nén

\[
T_{\mathrm{total}}
\approx T_{\mathrm{setup}}
+ T_{\mathrm{server}}
+ T_{\mathrm{compress}}
+ T_{\mathrm{wire}}
+ T_{\mathrm{decompress}}
+ T_{\mathrm{parse}}.
\]

Từng phần có thể overlap trong streaming; đây không phải một công thức bắt buộc cộng tuần tự cho mọi implementation.

**Kết luận quan trọng:** body nén nhỏ hơn không tự đồng nghĩa response nhanh hơn. Nếu response gốc chỉ 200 bytes và server tốn 5 ms để nén, CPU overhead có thể lớn hơn lợi ích tải mạng.

## 5. Tỷ lệ nén và phần trăm tiết kiệm: hai công thức khác nhau

Giả sử JSON UTF-8 1.000.000 bytes, gzip còn 250.000 bytes:

**Tỷ lệ kích thước đã nén / gốc:**

\[
r=\frac{S_{\mathrm{encoded}}}{S_{\mathrm{raw}}}
=\frac{250000}{1000000}=0{,}25.
\]

**Phần trăm giảm kích thước:**

\[
\mathrm{savings}=
100\%\times
\left(1-\frac{S_{\mathrm{encoded}}}{S_{\mathrm{raw}}}\right)
=75\%.
\]

**Hệ số phình khi giải nén:**

\[
\mathrm{expansion\ factor}
=\frac{S_{\mathrm{decoded}}}{S_{\mathrm{encoded}}}
=4.
\]

Cần nói rõ đang dùng “compression ratio 4:1” (raw/encoded), “encoded ratio 25%” hay “savings 75%”. Các nhóm metric khác nhau có thể dùng định nghĩa “ratio” khác nhau.

### Một ví dụ thứ hai

Body 1.000 bytes, gzip thành 1.040 bytes:

- `r=104%`;
- `savings=-4%`;
- Nén **làm body lớn hơn** 40 bytes, chưa tính header/framing.

Vì vậy server có thể chọn **không nén response nhỏ hoặc khó nén**, ngay cả khi client đã liệt kê `gzip` là encoding nó chấp nhận.

## 6. Dữ liệu nào thường nén tốt, dữ liệu nào nén kém?

| Kiểu nội dung | Mức độ nén thường gặp | Cần lưu ý |
|---|---|---|
| JSON nhiều key lặp lại | Thường tốt | Parse CPU, kích thước object sau decode |
| HTML/CSS/JavaScript | Thường tốt | CDN/precompressed assets, cache variants |
| CSV và text log | Thường tốt | Dữ liệu lặp và cấu trúc dòng |
| XML | Thường tốt | XML parser và giới hạn expansion riêng |
| SVG | Thường tốt | Có thể có `image/svg+xml`, nội dung văn bản |
| JSON ngắn vài chục byte | Có thể không đáng nén | gzip framing/CPU/header overhead |
| JPEG/PNG/WebP/AVIF | Thường đã nén/entropy cao | Nén gzip thêm có thể tăng size |
| MP4/MP3 | Thường đã nén | Trade-off thấp nếu nén lại |
| ZIP/gzip archive | Đã nén | Gzip bên ngoài ít lợi, có thể làm lớn hơn |
| Dữ liệu random/crypto ciphertext | Gần như không nén được | Không dự đoán dựa riêng vào `Content-Type` |
| PDF | Phụ thuộc cấu trúc/stream bên trong | Đo thay vì giả định luôn tốt/xấu |

**Content-Type là dấu hiệu, không phải oracle.** Hai `application/json` khác nhau có thể có compressibility rất khác. Cần benchmark với payload đại diện và tính cả CPU.

### Khi nào nên có minimum size threshold?

Một số server chỉ nén body từ một ngưỡng, ví dụ `≥1 KiB`, và chỉ giữ kết quả nén nếu nhỏ hơn raw đáng kể. Ngưỡng là **policy vận hành**, không phải giá trị chuẩn HTTP. Một response 500 bytes nén được 90% vẫn có thể đáng nén trên mạng có RTT/bandwidth hạn chế; điều quan trọng là **đo kết quả và CPU**.

## 7. Request và response: ai có quyền chọn nén?

Thông thường response compression bắt đầu từ khả năng của client:

```http
GET /catalog HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Encoding: gzip, br
```

Server có thể chọn representation được nén:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding
Content-Length: 13248

... 13248 bytes gzip ...
```

**`Content-Length: 13248` trong ví dụ là độ dài encoded representation** gửi trong body, không phải JSON đã giải nén. Con số illustrative; không nên dùng khối text thay cho 13.248 bytes gzip thật trong một HTTP transcript thực thi.

Sau khi nhận, client kiểm tra `Content-Encoding: gzip`, **giải content coding** và mới parse JSON theo `Content-Type`.

### Còn request compression?

Client có thể chủ động gửi request body đã nén:

```http
POST /bulk-events HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Encoding: gzip
Content-Length: 8342

... 8342 bytes gzip của request JSON ...
```

Nhưng **không được giả định mọi HTTP server/route hỗ trợ compressed requests** chỉ vì nó có thể trả compressed responses. Hệ thống phải **công bố contract**: coding nào được chấp nhận, encoded/decoded byte caps, schema, authentication và lỗi khi không hỗ trợ.

**`Accept-Encoding` trong một request** thông báo coding client chấp nhận cho **response**. Nó **không tự bảo server chấp nhận gzip ở request body**.

## 8. `Content-Type` khác `Content-Encoding` và `Transfer-Encoding`

Ba trường này giải quyết các câu hỏi riêng:

| Trường | Trả lời | Ví dụ |
|---|---|---|
| `Content-Type` | Representation là kiểu dữ liệu gì, charset nào nếu có? | `application/json`, `text/plain; charset=utf-8` |
| `Content-Encoding` | Representation đã được áp dụng content coding nào? | `gzip`, `br`, `zstd` |
| `Transfer-Encoding` (HTTP/1.1) | Framing/transfer coding để mang message trên một hop | `chunked` |
| `Accept-Encoding` | Client chấp nhận response content codings nào, với ưu tiên nào? | `gzip;q=1, br;q=0.8` |

Một response hợp lệ có thể là **JSON được gzip** và **HTTP/1.1 chunked transfer**:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Transfer-Encoding: chunked
Vary: Accept-Encoding

... chunks chứa bytes gzip ...
```

Client phải bỏ HTTP/1.1 chunk framing trước, rồi giải gzip content coding, rồi parse JSON. **Chunked không phải nén**.

### HTTP/2 và HTTP/3 có khác gì?

HTTP/2/3 dùng frame/stream framing riêng; `Transfer-Encoding: chunked` **không được dùng theo cách HTTP/1.1**. Nhưng **`Content-Encoding: gzip/br/zstd` vẫn có ý nghĩa content coding ở tầng HTTP representation** nếu đã được thương lượng.

Đừng kết luận “HTTP/2 tự nén body” vì nó có **HPACK** header compression; HTTP/3 dùng **QPACK** cho headers chứ không tự thay gzip của response body.

## 9. Các content coding quan trọng: gzip, br, zstd và identity

| Coding token | Cơ chế | Điểm thường gặp |
|---|---|---|
| `gzip` | DEFLATE trong container gzip | Tương thích rộng, phù hợp text/JSON |
| `br` | Brotli | Nén tốt nhiều text/static assets, chi phí tùy level |
| `zstd` | Zstandard | Trade-off throughput/ratio tốt trong nhiều workload; cần client/server hỗ trợ |
| `deflate` | Coding `deflate` theo HTTP | Lịch sử interoperability có nuance; không đồng nhất raw DEFLATE với gzip |
| `identity` | Không áp content coding | Hữu ích cho body quá nhỏ/đã nén/không đáng nén |
| Multiple codings | Có thể xếp chuỗi codings theo thứ tự | Phải khai báo và giải mã đúng thứ tự |

Không có coding nào **luôn tốt nhất**. Quyết định phụ thuộc loại dữ liệu, response size, CPU server/client, băng thông, latency, static/dynamic content và support của HTTP library.

### Dynamic vs precompressed static assets

Một CDN/web server có thể **nén trước** JavaScript/CSS/HTML tĩnh khi build và lưu các variants, tránh nén lại mỗi request. Với JSON động, nén tại request time tốn CPU hoặc memory, nhưng có thể giảm bytes đáng kể.

**Brotli chất lượng nén cao** phù hợp nhiều static assets nhưng đôi khi chi phí nén cao không đáng cho dynamic response latency-sensitive. Zstd/gzip có các trade-off khác; benchmark trên workload thực.

## 10. `Accept-Encoding` và `q`: “hỗ trợ” khác “muốn dùng nhất”

Ví dụ client:

```http
Accept-Encoding: br;q=1.0, gzip;q=0.8, identity;q=0.5
```

Ngữ nghĩa tổng quát:

- `br` được chấp nhận với preference cao nhất trong ví dụ;
- `gzip` cũng được chấp nhận, `q=0.8`;
- `identity` được chấp nhận, `q=0.5`;
- `q=0` biểu thị một coding **không chấp nhận** theo các quy tắc lựa chọn tương ứng.

`q` là **quality/preference weight**, **không phải phần trăm body bị nén**. `gzip;q=0.8` không có nghĩa server phải nén 80% bytes.

### Các trường hợp cần hiểu

| Header client | Điều cần hiểu |
|---|---|
| Không có `Accept-Encoding` | Theo HTTP semantics, không giới hạn coding bởi header này, nhưng thực tế server thường chọn identity để tương thích; không tự suy gzip |
| `Accept-Encoding: gzip` | Client khai báo chấp nhận gzip; identity thường vẫn có thể dùng nếu không bị loại |
| `Accept-Encoding: gzip;q=0` | Không chọn gzip bằng cách bỏ qua `q=0` |
| `Accept-Encoding: br, gzip;q=0.7` | Có thể chọn br hoặc gzip hợp lệ |
| `Accept-Encoding: identity;q=0, gzip` | Client không chấp nhận identity; nếu chỉ đáp ứng identity có thể cần `406` theo negotiation |
| `Accept-Encoding: *;q=0` | Cần xét wildcard và quy tắc identity/default; không suy mọi trường hợp giống nhau |
| Empty header `Accept-Encoding:` | Theo RFC 9110, biểu thị client không muốn bất kỳ content coding nào |

Server **không bắt buộc chọn encoding có q cao nhất** nếu resource/policy khác, nhưng chỉ nên chọn coding được chấp nhận; có thể trả identity khi hợp lệ. Phải parse đúng coding token và q-value, không chỉ kiểm tra `header.contains("gzip")`, vì cách đó sẽ nén cả khi client gửi `gzip;q=0`.

## 11. `Content-Length` là độ dài encoded body, không phải decoded JSON

Ví dụ raw JSON có 100.000 UTF-8 bytes, gzip thành 18.000 bytes. Server trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Content-Length: 18000
Vary: Accept-Encoding

... 18000 encoded bytes ...
```

Với response kiểu này, `Content-Length` (nếu được gửi hợp lệ) nói về **số octets của encoded content**, không phải 100.000 decoded bytes. Một library/browser có thể **tự giải nén trước khi trả body cho ứng dụng**, do đó:

```text
HTTP Content-Length           = 18,000 bytes
Application decoded JSON      = 100,000 bytes
Parsed object memory          = tùy parser, có thể lớn hơn rất nhiều
```

### Nếu `Content-Length` thiếu?

HTTP/1.1 có thể dùng chunked framing cho body dài chưa xác định, hoặc quy tắc kết thúc khác theo semantics. HTTP/2/3 dùng stream framing. **Không có `Content-Length` không có nghĩa body dài 0**.

### Nếu độ dài không khớp?

- Ít bytes hơn đã khai báo → message incomplete/truncated.
- Nhiều bytes hơn hoặc framing mâu thuẫn → lỗi protocol/framing; có rủi ro request smuggling nếu trung gian hiểu khác nhau.
- Với gzip body, có thể nhận đủ encoded bytes nhưng **gzip trailer/checksum sai** → decoder phải coi là lỗi integrity.
- Một response `200` kèm body thiếu **không được xem là ứng dụng thành công** chỉ vì status đến trước.

Không gửi `Content-Length` và `Transfer-Encoding` theo cách gây ambiguity ở HTTP/1.1; proxy và server phải tuân RFC 9112 về message framing.

## 12. `Vary: Accept-Encoding` là điều kiện để cache chọn đúng representation

Một tài nguyên `GET /catalog` có thể có **nhiều representations**:

```text
URL: /catalog
  ├─ identity (không content coding)
  ├─ gzip
  └─ br
```

Giả sử shared CDN cache lưu bản gzip theo request của client A, rồi client B **không hỗ trợ gzip**. Nếu cache bỏ qua `Accept-Encoding` trong cache key/variant selection, nó có thể trả body gzip cho B, làm client B không giải được.

Header response:

```http
Vary: Accept-Encoding
```

thông báo cho cache biết **cách lựa chọn representation phụ thuộc vào request header `Accept-Encoding`**. Cache phải dùng những field được nêu trong `Vary` theo semantics RFC 9111 khi xác định stored response có phù hợp để tái sử dụng không.

### Một ví dụ HTTP

Request A:

```http
GET /styles.css HTTP/1.1
Host: static.example.test
Accept-Encoding: gzip
```

Response A:

```http
HTTP/1.1 200 OK
Content-Type: text/css
Content-Encoding: gzip
Vary: Accept-Encoding
Cache-Control: public, max-age=3600
Content-Length: 1200

... encoded gzip ...
```

Request B:

```http
GET /styles.css HTTP/1.1
Host: static.example.test
Accept-Encoding: identity
```

Cache không nên tùy tiện đưa body gzip của A cho B nếu không tương thích negotiation. Nó có thể dùng cached **identity variant** khác, revalidate hoặc tới origin.

### `Vary` không làm nội dung được nén

`Vary: Accept-Encoding` chỉ cho biết điều kiện lựa chọn representation, **không tự tạo gzip**. Cần có một server/CDN thực sự nén và `Content-Encoding` tương ứng.

### CDN “tự nén” có làm thay đổi body?

Có. Một intermediary được phép transform representation theo cấu hình và HTTP semantics có thể nén lại response tại edge. Do vậy:

- Body và `Content-Length` nhìn thấy ở **browser** có thể khác body ở **origin**.
- Client-to-CDN compressed bytes khác CDN-to-origin bytes.
- CDN có thể lưu precompressed variants hoặc nén on-the-fly.
- Cache hit rate thay đổi RPS/CPU origin.

Không suy “origin trả 2 MiB” nghĩa browser nhận 2 MiB trên wire. Cần đo từng hop.

## 13. `ETag`, `304` và content-coding variants

HTTP conditional requests dùng validators như `ETag` để kiểm tra representation đã cache.

```http
GET /catalog HTTP/1.1
If-None-Match: "catalog-gzip-v4"
Accept-Encoding: gzip
```

Nếu bản đã lưu của client vẫn hợp lệ theo negotiation, server có thể trả:

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-gzip-v4"
Vary: Accept-Encoding
Cache-Control: private, max-age=60
```

**`304` không mang representation body mới**; client/cache phải kết hợp metadata response với stored representation phù hợp. Không parse body `304` như JSON mới, cũng không suy “server trả lỗi nén vì không có body”.

### Strong và weak ETags cần xét coding

Một **strong ETag** xác nhận byte-level equivalence của selected representation theo HTTP semantics. **Gzip variant và identity variant có bytes khác nhau**, nên không nên dùng **cùng strong ETag** để khẳng định chúng tương đương byte-for-byte.

Ví dụ minh họa:

```http
ETag: "catalog-identity-v4"
```

so với:

```http
ETag: "catalog-gzip-v4"
```

Một weak validator như:

```http
ETag: W/"catalog-v4"
```

có thể biểu đạt tương đương về ngữ nghĩa khi được thiết kế hợp lý, nhưng **weak validator không dùng cho các điều kiện đòi hỏi strong comparison**, điển hình một số trường hợp range requests.

**Không tự thay đổi `ETag`, `Content-Encoding` hoặc `Content-Length` tại proxy một cách không nhất quán.** Một cache/proxy nén lại content mà giữ metadata mô tả bytes cũ có thể làm client tải lỗi.

### Lợi ích của revalidation

`304` có thể tiết kiệm **body transfer bytes** dù vẫn tốn RTT/request processing. Nó là **một tối ưu khác** với nén:

- Compression giảm kích thước **khi có body mới phải gửi**.
- Conditional request có thể **không gửi body mới** khi representation vẫn còn hợp lệ.
- Cache hit còn fresh có thể **không gửi HTTP request tới origin**.

Ba cơ chế có trade-off latency/CPU/cache riêng.

## 14. `Range`, `206 Partial Content` và nội dung được nén

Khi download file lớn, client có thể yêu cầu một byte range:

```http
GET /video.mp4 HTTP/1.1
Host: media.example.test
Range: bytes=1000-1999
Accept-Encoding: identity
```

Một response minh họa:

```http
HTTP/1.1 206 Partial Content
Content-Type: video/mp4
Content-Range: bytes 1000-1999/100000
Content-Length: 1000

... 1000 bytes ...
```

Ở đây request dùng **`identity`** để ví dụ phạm vi byte dễ hiểu. Khi representation có **`Content-Encoding`**, HTTP byte range liên quan **encoded representation bytes** theo semantics range request; offsets không tự là offsets trong **file đã giải nén** hoặc ứng dụng object.

### Resume download và validators

Nếu client muốn resume file, cần xem:

- `Accept-Ranges`/`Range` và server có hỗ trợ `206` không;
- `Content-Range` và tổng representation length;
- `ETag`/`Last-Modified`, `If-Range` khi thích hợp;
- Content coding variant và cache consistency;
- Body integrity sau khi ghép các ranges.

**Không lấy offset của decoded file rồi áp trực tiếp lên gzip encoded bytes**. Gzip stream cũng không luôn hỗ trợ giải nén tùy ý từ giữa stream.

### Vì sao file tải lớn thường tránh gzip “bọc ngoài”?

Nhiều định dạng media đã nén sẵn; gzip bên ngoài có thể không giúp giảm size và làm byte-range/seek/resume khó hơn. CDN/file server thường chọn identity cho các loại tài nguyên ấy, tùy contract và đo lường.

## 15. Các response không có body và vai trò của `HEAD`

Một số HTTP responses theo semantics **không có content/body mới**, chẳng hạn:

- `204 No Content`;
- `304 Not Modified`;
- `HEAD`: response có headers mô tả representation mà `GET` tương ứng có thể trả, nhưng không truyền body.

Ví dụ:

```http
HEAD /assets/app.js HTTP/1.1
Host: static.example.test
Accept-Encoding: gzip
```

Response (minh họa):

```http
HTTP/1.1 200 OK
Content-Type: text/javascript
Content-Encoding: gzip
Vary: Accept-Encoding
Content-Length: 14680
```

`HEAD` không có response body, nhưng `Content-Length` **có thể** cho biết độ dài content của response `GET` tương đương nếu xác định được theo semantics. **Không lấy số bytes download của HEAD** làm bytes của GET. Một số server có thể không gửi `Content-Length` cho HEAD nếu không xác định trước.

Để benchmark độ lớn representation thực tế, dùng GET và đọc body đầy đủ; HEAD chỉ hữu ích khi server support và metadata đáng tin.

## 16. Nén request body: cơ hội tiết kiệm upload và các rủi ro

Một client cần gửi 10.000 events JSON bằng `POST /bulk-events`. Body raw có thể lớn do keys lặp lại, nên request gzip giảm số bytes upload. Nhưng server phải **công khai hỗ trợ** `Content-Encoding: gzip` trên endpoint này.

### Client gửi request đã nén

```http
POST /bulk-events HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Encoding: gzip
Content-Length: 12288
Authorization: Bearer <redacted>

... 12288 encoded bytes ...
```

Server cần:

1. Authenticate/authorize trước khi thực hiện xử lý đắt tiền tùy thiết kế request pipeline.
2. Xác nhận endpoint/method/content type/content encoding được hỗ trợ.
3. Giới hạn **encoded bytes** đến từ network.
4. Giải nén có **decoded bytes cap**, CPU/time deadline và expansion limits.
5. Parse JSON có cấu trúc/schema/depth/array limits.
6. Validate idempotency/side effects trước khi persist.
7. Trả response với HTTP status và body đúng contract.

### Không hỗ trợ coding đã gửi

HTTP `415 Unsupported Media Type` có thể được dùng khi request content format không được server hỗ trợ, bao gồm content coding không hỗ trợ theo semantics RFC 9110. Một response `415` có thể quảng bá codings được chấp nhận theo cách HTTP định nghĩa, ví dụ `Accept-Encoding` **trong response** trong tình huống phù hợp.

```http
HTTP/1.1 415 Unsupported Media Type
Accept-Encoding: gzip
Content-Type: application/problem+json

{"title":"Unsupported request content coding"}
```

**`Accept-Encoding` trong response `415` có vai trò khác `Accept-Encoding` trong request**: nó có thể nêu những request content codings server chấp nhận, không phải server đang bắt client giải gzip cho response ấy.

Nếu **`Content-Type` không hỗ trợ**, cũng có thể dùng `415` theo contract; nếu JSON nén giải được nhưng syntax sai, `400 Bad Request` thường phù hợp hơn.

### Không “tự động” hỗ trợ gzip upload

Browser Fetch và Java HttpClient có thể gửi bytes gzip nếu ứng dụng tạo đúng bytes/header. Nhưng **server framework không mặc định giải nén request body** chỉ vì response compression đã bật. Cần middleware, limits và integration tests.

## 17. Cạn tài nguyên do giải nén phình to: compression bomb

Một encoded payload rất nhỏ có thể giải nén thành lượng dữ liệu khổng lồ.

Giả sử request gzip 50 KiB nhưng decoded body 500 MiB:

\[
\mathrm{expansion}=
\frac{500\times 1024\ \mathrm{KiB}}{50\ \mathrm{KiB}}
=10{,}240.
\]

Nếu server chỉ kiểm tra `Content-Length ≤1MiB` rồi giải toàn bộ vào memory, attacker có thể khiến server cấp phát hàng trăm MiB, dùng CPU lớn và cạn tài nguyên.

### Hàng rào theo từng lớp

| Hàng rào | Vì sao cần |
|---|---|
| Maximum **encoded** bytes | Giới hạn network/input buffers |
| Maximum **decoded** bytes | Ngăn phình memory sau giải mã |
| Maximum expansion ratio | Phát hiện compressed payload bất thường, kết hợp absolute cap |
| Maximum decompression time/CPU | Ngăn payload nhỏ nhưng tính toán đắt |
| Request overall deadline | Không xử lý công việc đã hết hạn |
| JSON depth/field/array/item caps | Decoded body nhỏ nhưng object count/depth vẫn lớn |
| Streaming parser với quotas | Không bắt buộc giữ toàn bộ object graph |
| Connection/worker concurrency caps | Giảm tác động đồng thời của nhiều payload |
| Authentication/rate limit | Không cho caller bất kỳ tạo tải unbounded |
| Error cleanup | Giải phóng stream/temporary file/permit ở mọi nhánh lỗi |

**Một mình ratio cap không đủ**: nếu 500 MiB đã nén thành 250 MiB (ratio 2:1), decoded size vẫn có thể vượt memory budget. Cần **absolute decoded cap**.

### Có thể từ chối `413 Content Too Large`

Nếu request content vượt giới hạn nhận của server, HTTP `413 Content Too Large` có thể phù hợp. Trong các deployments, proxy có thể trả `413` khi encoded size quá lớn **trước khi request tới app**, còn app trả `413` khi decoded bytes vượt giới hạn sau giải nén.

Không tự dùng `413` cho mọi JSON schema error: phân biệt **size limit**, **unsupported coding** (`415`), **bad JSON** (`400`), **rate limit** (`429`) và **server failure** (`5xx`).

## 18. Byte limits theo nhiều hop: proxy, backend, decoder

Một request upload đi qua:

```text
Mobile app
  → CDN/WAF
  → reverse proxy
  → API gateway
  → application request decoder
  → JSON parser / media processor
  → business storage
```

Các tầng có thể định nghĩa:

```text
CDN max request body:       10 MiB encoded
Gateway max body:            8 MiB encoded
Application max gzip input:  8 MiB encoded
Application max decoded:    16 MiB
JSON item count:            10,000
Request deadline:            5 seconds
```

Những giá trị chỉ minh họa. Nếu caller gửi encoded 9 MiB, CDN có thể nhận nhưng gateway từ chối; nếu gửi gzip 2 MiB phình thành 100 MiB, gateway encoded cap chưa chặn nhưng application decoded cap phải chặn.

### Đừng tin `Content-Length` như nguồn kiểm tra duy nhất

`Content-Length` giúp từ chối sớm một số requests khi vượt limit, nhưng:

- Không phải mọi message đều có `Content-Length`.
- HTTP/1.1 chunked hoặc HTTP/2/3 streaming có thể không biết toàn body size ban đầu.
- Client độc hại có thể gửi framing lỗi/connection ngắt.
- Encoded length **khác** decoded length.
- Proxy có thể buffer, reframe hoặc transform content.

Server phải **đếm bytes thực nhận khi streaming**, không chỉ parse header rồi cấp phát memory theo số đó.

### Request body buffering ở proxy

Một reverse proxy có thể buffer toàn bộ request body trước khi forward. Điều này có thể:

- Giảm áp lực do client upload chậm lên backend;
- Tăng memory/disk usage ở proxy;
- Thêm latency trước khi backend nhận request;
- Làm mất khả năng application streaming sớm.

Nếu tắt buffering, backend có thể nhận upload stream sớm nhưng phải tự chống slow-client và apply size/idle/total deadlines. Đây là trade-off kiến trúc, không phải một công tắc luôn tốt.

## 19. Phía response cũng cần giới hạn **encoded và decoded**

Nhiều ứng dụng chỉ giới hạn request upload mà quên rằng **HTTP client** đang tải dữ liệu từ dịch vụ khác cũng có thể gặp compressed response bất thường.

Ví dụ một Java service gọi URL external:

```text
Response Content-Length: 40 KiB
Content-Encoding: gzip
Decoded payload: 200 MiB
```

Nếu Java client tự động hoặc thủ công giải nén vào `byte[]`/`String` không có cap, service client có thể OOM dù response wire rất nhỏ. Hệ thống còn phải giới hạn:

- URL/origin allowlist để ngăn SSRF;
- Accepted content encodings và Content-Type;
- Encoded bytes cap từ network;
- Decoded bytes cap và expansion ratio;
- Response body read/overall deadline;
- Parser nesting/item/field caps;
- Retry policy và redirect count;
- Cancellation/stream cleanup.

**Ứng dụng client cũng là bên nhận nội dung không đáng tin.** Việc downstream là một “internal service” không thay cho validation nếu bug hoặc compromised service có thể phát body rất lớn.

## 20. Nén và streaming: nhanh byte đầu hay nhanh byte cuối?

Một response 10 MiB có thể được:

1. Serialize toàn bộ vào RAM;
2. Nén toàn bộ;
3. Sau đó mới gửi headers và body.

Cách này có thể giảm **wire bytes** nhưng tăng **TTFB và peak memory** vì client phải đợi hết serialize/compress.

Một cách khác là **streaming serialization + streaming compression + flushing có kiểm soát**:

```text
Ứng dụng tạo JSON chunks
  → GZIPOutputStream/encoder
  → HTTP response stream
  → client decompress stream
  → parser/consumer
```

Ưu điểm có thể là TTFB thấp hơn và memory ít hơn; nhưng:

- Compression ratio có thể kém khi flush quá thường xuyên;
- Gzip có internal buffers; “flush từng byte” tăng overhead;
- Proxy buffering/CDN có thể giữ dữ liệu trước khi gửi;
- HTTP/1.1 có thể dùng chunked framing, HTTP/2/3 dùng frames;
- Server khó biết `Content-Length` encoded trước;
- Client phải có cơ chế xử lý **stream incomplete** nếu timeout/reset giữa chừng;
- JSON parser/contract cần hỗ trợ streaming hoặc NDJSON/JSON-seq/SSE phù hợp, không tự parse mảnh JSON như object hoàn chỉnh.

**Một response đã gửi `200 OK` và một phần body không thể đổi thành `503`/`504` về sau** trên cùng HTTP message. Khi streaming lỗi, client thấy truncated/incomplete body hoặc stream reset theo protocol.

## 21. CPU, memory, bandwidth và concurrency: nén chuyển chi phí từ nơi này sang nơi khác

Giả sử server có 8 CPU cores, bình thường JSON serialization mất 5 ms CPU/request. Bật một encoder mức nén cao có thể thêm 12 ms CPU/request, nhưng giảm body từ 300 KiB xuống 60 KiB.

Kết quả phụ thuộc:

- Server đang **CPU-bound** hay **network-bound**?
- Client là browser desktop hay điện thoại cấu hình thấp?
- Có bao nhiêu requests đang nén song song?
- Payload có thể cache/precompress không?
- Cỡ body ban đầu và mạng người dùng thực tế?
- Compression library có mức chất lượng/level nào?
- API p95/p99/overall deadline có đủ margin?

Một tối ưu bytes có thể **làm giảm throughput thành công** nếu CPU nén trở thành nút thắt. Ngược lại, nén mức vừa có thể tăng throughput tổng khi server trước đó bị nghẽn bandwidth.

### Một phép tính workload minh họa

| Chỉ số | Identity | Gzip |
|---|---:|---:|
| Body trung bình | 300 KiB | 60 KiB |
| Extra compression CPU | 0 ms | 3 ms |
| Download ở 3 MiB/s (ước tính) | 100 ms | 20 ms |
| Extra decompression CPU | 0 ms | 1 ms |
| Tổng overhead các pha được xét | 100 ms | 24 ms |

Các con số **giả định** và **chưa tính RTT/server/base compute**. Trong tình huống này gzip tiết kiệm được nhiều thời gian; nhưng trên đường LAN 500 MiB/s, lợi ích transfer có thể nhỏ hơn compression overhead.

### Đừng quên concurrency

Nếu 1.000 requests cùng nén body lớn trong memory, server có thể có:

- Nhiều compression buffers;
- Nhiều object graphs/byte arrays;
- GC pressure;
- CPU contention và executor queue;
- Dòng output bị chặn vì client tải chậm.

Nên áp **size threshold, bounded concurrency, streaming và backpressure** phù hợp, không nén vô hạn mọi response.

## 22. Rủi ro nén cùng secret và attacker-controlled input

Nén có thể làm rò thông tin qua **độ dài ciphertext/encoded response** khi secret và dữ liệu do attacker kiểm soát được đặt chung trong một ngữ cảnh nén, rồi attacker có thể quan sát kích thước nhiều lần. Đây là lớp rủi ro gắn với các tấn công kiểu **BREACH** ở HTTP compression và **CRIME** trong bối cảnh nén TLS lịch sử.

Ví dụ nguy hiểm về thiết kế:

```text
HTTP response HTML:
  token bí mật của user + chuỗi tìm kiếm do attacker quyết định

Cả hai được nén chung trong response.
Attacker quan sát response length trong nhiều lần thử.
```

**HTTPS/TLS không tự che giấu độ dài dữ liệu truyền**. Compression ratio có thể làm độ dài thay đổi theo mức độ khớp chuỗi.

### Biện pháp cần xem theo threat model

- Tránh đặt **secret nhạy cảm** cạnh attacker-controlled reflection trong cùng response có thể nén khi kẻ tấn công quan sát được độ dài.
- Dùng CSRF protections/secret isolation và kiểm soát khả năng attacker gây nhiều requests quan sát.
- Cân nhắc tắt **response body compression ở routes nhạy cảm** nếu nguy cơ phù hợp.
- Có thể xem padding/randomization như một lớp bổ sung, nhưng không mặc định là giải pháp đầy đủ.
- **Không bật lại TLS-level compression cũ** để “tiết kiệm bandwidth”.
- Không nhầm **HPACK/QPACK header compression** với việc mọi header chứa secret đều có thể nén tùy ý không cần bảo vệ; protocol có cơ chế xử lý thông tin nhạy cảm và implementation policy riêng.

**Bảo mật là tiêu chí lựa chọn nén**, không chỉ tỷ lệ bytes. Đừng bật gzip cho response chứa secret nhạy cảm mà không xét threat model thực.

## 23. Java 17 HttpServer localhost: chọn nén theo `Accept-Encoding`

Ta dựng một server nhỏ, chỉ bind `127.0.0.1:8104`, có hai chức năng:

| Endpoint | Contract demo |
|---|---|
| `GET /data?size=32768&kind=repeat` | Sinh body text lặp lại, 128–65.536 bytes; có thể gzip |
| `GET /data?size=32768&kind=random` | Sinh bytes giả ngẫu nhiên cố định; thường khó nén |
| `POST /ingest` | Nhận `text/plain` identity hoặc gzip, đếm decoded bytes với caps |
| `Accept-Encoding` response | Hỗ trợ explicit `gzip`, `identity` và wildcard q ở mức tối giản |
| `Content-Encoding` request | Chấp nhận `gzip` hoặc `identity`; coding khác trả `415` |
| Encoded upload cap | 32 KiB |
| Decoded upload cap | 64 KiB |
| Response | Giới hạn tối đa 64 KiB raw trước khi nén |

**Tất cả số lượng chỉ để học**. Server không có authentication, data persistence, proxy, TLS hoặc workload thực. Nó không phải một HTTP production compression middleware.

### Code `CompressionSizeServerDemo.java`

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.ByteArrayOutputStream;
import java.io.FilterInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.Random;
import java.util.concurrent.Executors;
import java.util.zip.GZIPInputStream;
import java.util.zip.GZIPOutputStream;
import java.util.zip.ZipException;

public final class CompressionSizeServerDemo {
    private static final int MAX_RESPONSE_RAW = 65_536;
    private static final int MAX_REQUEST_ENCODED = 32_768;
    private static final int MAX_REQUEST_DECODED = 65_536;

    static byte[] gzip(byte[] raw) throws IOException {
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();

        try (GZIPOutputStream gzip = new GZIPOutputStream(buffer)) {
            gzip.write(raw);
        }

        return buffer.toByteArray();
    }

    // Parser quality tối giản cho bài học. Không phải
    // HTTP header parser production đầy đủ.
    // Trả -1 nếu token không được liệt kê.
    static double explicitQuality(
        String header, String coding
    ) {
        if (header == null) return -1.0;

        for (String item : header.split(",")) {
            String[] pieces = item.trim().split(";");
            if (!pieces[0].trim().equalsIgnoreCase(coding)) {
                continue;
            }

            double q = 1.0;
            for (int i = 1; i < pieces.length; i++) {
                String[] pair = pieces[i].trim().split("=", 2);
                if (pair.length == 2
                    && pair[0].trim().equalsIgnoreCase("q")) {
                    try {
                        q = Double.parseDouble(pair[1].trim());
                    } catch (NumberFormatException e) {
                        return 0.0;
                    }
                }
            }

            return Double.isFinite(q) && q >= 0 && q <= 1
                ? q : 0.0;
        }
        return -1.0;
    }

    static int queryInt(
        String raw, String name, int fallback
    ) {
        if (raw == null) return fallback;

        for (String pair : raw.split("&")) {
            String[] kv = pair.split("=", 2);
            if (kv.length == 2 && kv[0].equals(name)) {
                return Integer.parseInt(kv[1]);
            }
        }
        return fallback;
    }

    static String queryString(
        String raw, String name, String fallback
    ) {
        if (raw == null) return fallback;

        for (String pair : raw.split("&")) {
            String[] kv = pair.split("=", 2);
            if (kv.length == 2 && kv[0].equals(name)) {
                return kv[1];
            }
        }
        return fallback;
    }

    static void respond(
        HttpExchange exchange,
        int status,
        String type,
        byte[] body
    ) throws IOException {
        exchange.getResponseHeaders().set(
            "Content-Type", type
        );
        exchange.getResponseHeaders().set(
            "Cache-Control", "no-store"
        );

        // Với demo, các response đều có body > 0 bytes.
        exchange.sendResponseHeaders(status, body.length);

        try (var out = exchange.getResponseBody()) {
            out.write(body);
        }
    }

    static void error(
        HttpExchange exchange, int status, String message
    ) throws IOException {
        respond(
            exchange, status, "text/plain; charset=utf-8",
            message.getBytes(StandardCharsets.UTF_8)
        );
    }

    static void handleData(HttpExchange exchange)
        throws IOException {
        if (!exchange.getRequestMethod().equals("GET")) {
            exchange.getResponseHeaders().set("Allow", "GET");
            error(exchange, 405, "GET required");
            return;
        }

        final int size;
        final String kind;

        try {
            String query = exchange.getRequestURI().getRawQuery();
            size = queryInt(query, "size", 32_768);
            kind = queryString(query, "kind", "repeat");
        } catch (NumberFormatException badQuery) {
            error(exchange, 400, "Invalid size number");
            return;
        }

        if (size < 128 || size > MAX_RESPONSE_RAW
            || (!kind.equals("repeat") && !kind.equals("random"))) {
            error(exchange, 400, "Outside demo limits");
            return;
        }

        byte[] raw = new byte[size];
        String type;

        if (kind.equals("repeat")) {
            byte[] pattern =
                "HTTP size demo: repeated text line 001\n"
                .getBytes(StandardCharsets.US_ASCII);

            for (int i = 0; i < raw.length; i++) {
                raw[i] = pattern[i % pattern.length];
            }
            type = "text/plain; charset=utf-8";
        } else {
            new Random(42).nextBytes(raw);
            type = "application/octet-stream";
        }

        String acceptEncoding = exchange.getRequestHeaders()
            .getFirst("Accept-Encoding");

        double gzipQ = explicitQuality(
            acceptEncoding, "gzip"
        );
        double identityQ = explicitQuality(
            acceptEncoding, "identity"
        );
        double wildcardQ = explicitQuality(
            acceptEncoding, "*"
        );

        // Nếu client không nêu gzip, chỉ sử dụng wildcard
        // khi nó nêu rõ q>0. Không tự nén khi header absent.
        double effectiveGzipQ = gzipQ >= 0 ? gzipQ
            : Math.max(0.0, wildcardQ);
        double effectiveIdentityQ = identityQ >= 0
            ? identityQ : (wildcardQ == 0 ? 0 : 1);

        boolean gzipAllowed = effectiveGzipQ > 0;
        boolean identityAllowed = effectiveIdentityQ > 0;

        exchange.getResponseHeaders().set(
            "Vary", "Accept-Encoding"
        );

        if (!gzipAllowed && !identityAllowed) {
            error(exchange, 406, "No supported coding acceptable");
            return;
        }

        byte[] encoded = raw;
        boolean compressed = false;

        if (gzipAllowed) {
            byte[] zipped = gzip(raw);

            if (!identityAllowed
                || (size >= 1024
                    && zipped.length + 64 < raw.length)) {
                encoded = zipped;
                compressed = true;
            }
        }

        if (compressed) {
            exchange.getResponseHeaders().set(
                "Content-Encoding", "gzip"
            );
        }

        // X-Demo-* chỉ để quan sát trong localhost:
        // KHÔNG phải header chuẩn hay chứng cứ body an toàn.
        exchange.getResponseHeaders().set(
            "X-Demo-Raw-Bytes", Integer.toString(raw.length)
        );
        exchange.getResponseHeaders().set(
            "X-Demo-Encoded-Bytes",
            Integer.toString(encoded.length)
        );

        respond(exchange, 200, type, encoded);
    }

    static final class LimitExceeded extends IOException {
        LimitExceeded() {
            super("Encoded byte limit exceeded");
        }
    }

    static final class CappedInput extends FilterInputStream {
        private final long max;
        private long count;

        CappedInput(InputStream input, long maximum) {
            super(input);
            this.max = maximum;
        }

        @Override
        public int read() throws IOException {
            int value = in.read();
            if (value != -1 && ++count > max) {
                throw new LimitExceeded();
            }
            return value;
        }

        @Override
        public int read(byte[] bytes, int off, int len)
            throws IOException {
            int n = in.read(bytes, off, len);
            if (n > 0 && (count += n) > max) {
                throw new LimitExceeded();
            }
            return n;
        }
    }

    static void handleIngest(HttpExchange exchange)
        throws IOException {
        if (!exchange.getRequestMethod().equals("POST")) {
            exchange.getResponseHeaders().set("Allow", "POST");
            error(exchange, 405, "POST required");
            return;
        }

        String contentType = exchange.getRequestHeaders()
            .getFirst("Content-Type");
        if (contentType == null
            || !contentType.toLowerCase(Locale.ROOT)
                .startsWith("text/plain")) {
            error(exchange, 415, "text/plain required");
            return;
        }

        String contentEncoding = exchange.getRequestHeaders()
            .getFirst("Content-Encoding");

        boolean gzip = contentEncoding != null
            && contentEncoding.trim().equalsIgnoreCase("gzip");

        boolean identity = contentEncoding == null
            || contentEncoding.trim().equalsIgnoreCase("identity");

        if (!gzip && !identity) {
            exchange.getResponseHeaders().set(
                "Accept-Encoding", "gzip"
            );
            error(exchange, 415, "Unsupported request coding");
            return;
        }

        long decodedCount = 0;

        try (InputStream requestBody = exchange.getRequestBody();
             CappedInput encoded = new CappedInput(
                 requestBody, MAX_REQUEST_ENCODED);
             InputStream decoded = gzip
                 ? new GZIPInputStream(encoded)
                 : encoded) {

            byte[] chunk = new byte[4096];

            while (true) {
                int n = decoded.read(chunk);
                if (n < 0) break;

                decodedCount += n;
                if (decodedCount > MAX_REQUEST_DECODED) {
                    error(exchange, 413,
                        "Decoded content too large");
                    return;
                }
            }

        } catch (LimitExceeded tooLarge) {
            error(exchange, 413, "Encoded content too large");
            return;
        } catch (ZipException invalidGzip) {
            error(exchange, 400, "Invalid gzip body");
            return;
        } catch (IOException truncatedOrInvalidBody) {
            // Ví dụ: gzip trailer thiếu hoặc upload bị cắt.
            // Nếu peer đã ngắt, ghi response 400 cũng có thể lỗi.
            error(exchange, 400, "Incomplete or invalid body");
            return;
        }

        String response = "{\"decodedBytes\":"
            + decodedCount + ",\"encoding\":\""
            + (gzip ? "gzip" : "identity") + "\"}";

        respond(exchange, 200, "application/json",
            response.getBytes(StandardCharsets.UTF_8));
    }

    public static void main(String[] args)
        throws Exception {
        HttpServer server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 8104), 0
        );

        server.createContext("/data", x -> {
            try {
                handleData(x);
            } finally {
                x.close();
            }
        });

        server.createContext("/ingest", x -> {
            try {
                handleIngest(x);
            } finally {
                x.close();
            }
        });

        server.setExecutor(
            Executors.newFixedThreadPool(8)
        );
        server.start();

        System.out.println(
            "Demo at http://127.0.0.1:8104/data"
        );
        // Dừng bằng Ctrl+C sau bài thử.
    }
}
```

### Những quyết định trong server demo

- **Chỉ gzip khi client chấp nhận**, và với identity cũng được phép thì server chỉ chọn gzip khi body đủ lớn và nén đem lại lợi ích đáng kể.
- **`gzip;q=0` không được coi là hỗ trợ gzip**. Parser q-value có chủ đích tối giản; không đủ để chấp nhận grammar/duplicated headers phức tạp ngoài production.
- **`Vary: Accept-Encoding`** được phát để cache chọn đúng variant; demo thêm `Cache-Control: no-store` nhằm tránh cache gây nhầm khi đo.
- **`Content-Length`** được JDK HttpServer tính từ `encoded.length` thông qua `sendResponseHeaders`, không lấy raw byte size.
- **`/data` chỉ sinh tối đa 64 KiB raw** và chỉ có hai dạng predictable text/random để học.
- **`/ingest` giới hạn riêng encoded 32 KiB và decoded 64 KiB**, không dựa duy nhất vào Content-Length header.
- **`X-Demo-Raw-Bytes` và `X-Demo-Encoded-Bytes`** là header thử nghiệm, có thể bị giả mạo nếu đến từ server không tin cậy; client không dùng chúng thay quota tự áp.
- **`FilterInputStream` cap** giới hạn bytes đọc ở Java; demo chưa xử lý mọi nuance của abort/deadline, content checksum ở nhiều concatenated gzip members, proxy buffering hoặc slow-client. Production cần framework/middleware được kiểm thử đầy đủ.
- **`HttpServer` phục vụ HTTP/1.1 plain trên loopback**, không TLS, không Brotli/Zstd hoặc HTTP/2/3.
- **Không chạy ở Internet/public interface** vì server không có auth, quotas/anti-DoS tổng thể và graceful shutdown.

### Biên test nên thử

| Request | Kết quả mong đợi |
|---|---|
| `GET /data?size=32768&kind=repeat` + `gzip` | Thường được gzip; `Content-Encoding: gzip` |
| `GET /data?size=32768&kind=random` + `gzip` | Thường chọn identity vì random khó nén |
| `GET /data?size=128&kind=repeat` + `gzip` | Thường identity do size threshold/overhead |
| `GET /data?size=32768&kind=repeat` + `gzip;q=0` | Không gzip |
| `GET /data?...` + `identity;q=0, gzip;q=1` | Bắt buộc gzip nếu server có thể đáp |
| `GET /data?...` + `identity;q=0, gzip;q=0` | `406 Not Acceptable` |
| `GET /data?size=999999` | `400 Bad Request` theo range demo |
| `POST /ingest` + unknown Content-Encoding | `415 Unsupported Media Type` |
| Gzip POST decoded vượt 64 KiB | `413 Content Too Large` theo policy demo |

### Một giới hạn cần nêu rõ

Server có thể trả `400` cho `size=999999` dù đây là limit của **query parameter yêu cầu kích thước generated response**, không phải server nhận một **request body** 999.999 bytes. Hai loại giới hạn khác nhau.

## 24. Java 17 HttpClient: đo raw bytes, encoded bytes và giải gzip

Một điểm cần nhớ: **hành vi tự động giải nén khác nhau giữa các HTTP client libraries và versions**. Trong ví dụ này, ta yêu cầu `Accept-Encoding: gzip`, đọc response dưới dạng bytes, kiểm tra `Content-Encoding` và **chủ động giải nén gzip** để dễ thấy kích thước.

### Code `CompressionSizeClientDemo.java`

```java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Arrays;
import java.util.Locale;
import java.util.zip.GZIPInputStream;
import java.util.zip.GZIPOutputStream;

public final class CompressionSizeClientDemo {
    private static final URI REPEAT = URI.create(
        "http://127.0.0.1:8104/data?size=32768&kind=repeat"
    );
    private static final URI RANDOM = URI.create(
        "http://127.0.0.1:8104/data?size=32768&kind=random"
    );
    private static final URI INGEST = URI.create(
        "http://127.0.0.1:8104/ingest"
    );

    private static final int MAX_DECODED = 65_536;

    private static final HttpClient CLIENT =
        HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .followRedirects(HttpClient.Redirect.NEVER)
            .version(HttpClient.Version.HTTP_1_1)
            .build();

    static byte[] decodeGzipBounded(
        byte[] encoded, int maxDecoded
    ) throws IOException {
        try (GZIPInputStream gzip = new GZIPInputStream(
                new ByteArrayInputStream(encoded));
             ByteArrayOutputStream output =
                 new ByteArrayOutputStream()) {

            byte[] chunk = new byte[4096];
            int total = 0;

            while (true) {
                int n = gzip.read(chunk);
                if (n < 0) break;

                total += n;
                if (total > maxDecoded) {
                    throw new IOException(
                        "Decoded body exceeds limit"
                    );
                }
                output.write(chunk, 0, n);
            }
            return output.toByteArray();
        }
    }

    static byte[] gzipBytes(byte[] raw) throws IOException {
        ByteArrayOutputStream output =
            new ByteArrayOutputStream();

        try (GZIPOutputStream gzip =
                 new GZIPOutputStream(output)) {
            gzip.write(raw);
        }
        return output.toByteArray();
    }

    record Sample(
        String label,
        int status,
        String coding,
        int encodedBytes,
        int decodedBytes,
        double elapsedMs,
        byte[] decoded
    ) {}

    static Sample get(
        URI uri, String acceptedCoding, String label
    ) throws Exception {
        HttpRequest request = HttpRequest.newBuilder()
            .uri(uri)
            .header("Accept-Encoding", acceptedCoding)
            .timeout(Duration.ofSeconds(3))
            .GET()
            .build();

        long started = System.nanoTime();

        HttpResponse<byte[]> response = CLIENT.send(
            request,
            HttpResponse.BodyHandlers.ofByteArray()
        );

        double elapsed =
            (System.nanoTime() - started) / 1_000_000.0;

        if (response.statusCode() != 200) {
            throw new IllegalStateException(
                "Expected 200, got " + response.statusCode()
            );
        }

        byte[] received = response.body();
        String coding = response.headers()
            .firstValue("Content-Encoding")
            .orElse("identity");

        byte[] decoded;

        if (coding.equalsIgnoreCase("gzip")) {
            decoded = decodeGzipBounded(
                received, MAX_DECODED
            );
        } else if (coding.equalsIgnoreCase("identity")) {
            if (received.length > MAX_DECODED) {
                throw new IOException(
                    "Identity body too large"
                );
            }
            decoded = received;
        } else {
            throw new IOException(
                "Unsupported response encoding: " + coding
            );
        }

        return new Sample(
            label, response.statusCode(), coding,
            received.length, decoded.length, elapsed, decoded
        );
    }

    static void print(Sample item) {
        System.out.printf(
            Locale.ROOT,
            "%-14s status=%d coding=%-8s "
                + "encoded=%6d decoded=%6d elapsed=%.2fms%n",
            item.label(), item.status(), item.coding(),
            item.encodedBytes(), item.decodedBytes(),
            item.elapsedMs()
        );
    }

    static void post(
        byte[] body, String coding, String label
    ) throws Exception {
        HttpRequest request = HttpRequest.newBuilder()
            .uri(INGEST)
            .header("Content-Type",
                    "text/plain; charset=utf-8")
            .header("Content-Encoding", coding)
            .timeout(Duration.ofSeconds(3))
            .POST(HttpRequest.BodyPublishers.ofByteArray(body))
            .build();

        HttpResponse<String> response = CLIENT.send(
            request,
            HttpResponse.BodyHandlers.ofString(
                StandardCharsets.UTF_8
            )
        );

        System.out.printf(
            Locale.ROOT,
            "%-12s status=%d sent=%d body=%s%n",
            label, response.statusCode(), body.length,
            response.body()
        );
    }

    public static void main(String[] args)
        throws Exception {
        Sample normal = get(
            REPEAT, "identity", "repeat/plain"
        );
        Sample compressed = get(
            REPEAT, "gzip", "repeat/gzip"
        );
        Sample random = get(
            RANDOM, "gzip", "random/gzip?"
        );
        Sample tiny = get(
            URI.create(
                "http://127.0.0.1:8104/data?size=128&kind=repeat"
            ),
            "gzip", "tiny/gzip?"
        );

        print(normal);
        print(compressed);
        print(random);
        print(tiny);

        System.out.println(
            "repeat plain == decoded gzip: "
            + Arrays.equals(
                normal.decoded(), compressed.decoded()
            )
        );

        byte[] rawUpload =
            "Xin chao, HTTP upload! Repeated line 42.\n"
            .repeat(200)
            .getBytes(StandardCharsets.UTF_8);

        byte[] encodedUpload = gzipBytes(rawUpload);

        System.out.println(
            "Upload raw=" + rawUpload.length
            + " encoded=" + encodedUpload.length
        );

        post(rawUpload, "identity", "upload/plain");
        post(encodedUpload, "gzip", "upload/gzip");
    }
}
```

### Chạy hai demo

Terminal A:

```bash
java --add-modules jdk.httpserver CompressionSizeServerDemo.java
```

Terminal B:

```bash
java CompressionSizeClientDemo.java
```

**Đừng coi kết quả timing của một lần chạy localhost là benchmark production.** Body nhỏ và RTT gần 0 nên gzip có thể tăng hoặc giảm elapsed tùy JIT, scheduling, CPU và GC.

### Cách phân tích kết quả

- `repeat/plain` trả 32.768 bytes ở dạng identity.
- `repeat/gzip` thường trả body gzip nhỏ hơn nhiều; sau giải phải **bằng đúng** body identity.
- `random/gzip?` thường **không nén**, dù client cho phép gzip, vì dữ liệu giả ngẫu nhiên khó nén.
- `tiny/gzip?` thường identity vì chính sách minimum body size.
- Hai `POST /ingest` chứa nội dung tương đương nhưng upload gzip có thể truyền ít bytes hơn. Server trả `decodedBytes` như nhau nếu body giải đúng.
- `elapsedMs` đo từ trước `CLIENT.send` đến lúc `BodyHandlers.ofByteArray()` hoàn tất, **chưa bao gồm** thời gian `decodeGzipBounded` và parse sau đó; để đo end-to-end dùng được dữ liệu, cần tính cả giải nén/parse.
- Cùng một `HttpClient` được tái sử dụng, giảm nhiễu do tạo mới connection mỗi lần, nhưng request lần đầu vẫn có thể có setup cost.

### Giới hạn an toàn của client demo

- `BodyHandlers.ofByteArray()` **buffer toàn bộ encoded response trước khi code áp giới hạn decoded size**. Chỉ chấp nhận điều này vì endpoint localhost đã giới hạn tối đa 64 KiB raw. Với response external không tin cậy, dùng streaming body handler, **encoded byte cap trước khi buffer**, decoded cap khi giải nén và overall deadline.
- `decodeGzipBounded` bảo vệ **decoded memory**, nhưng không tự giới hạn CPU/time và encoded bytes; khi untrusted cần lớp phòng vệ bổ sung.
- Code ví dụ xử lý `gzip` và `identity`, **không tự hỗ trợ Brotli/Zstd** vì JDK chuẩn ở ví dụ không có decoder tương ứng.
- Một số HTTP client libraries tự giải gzip/đổi headers trước khi application thấy body; **không giải nén hai lần** nếu library đã thực hiện.
- `POST` trong demo chỉ đếm bytes và không persist; ngoài đời cần contract idempotency, authorization, integrity và schema validation.
- `HttpRequest.timeout` không thay overall operation deadline nếu còn retry/parse/streaming bên ngoài call.

## 25. Thực hành `curl`: xem gzip trên wire và body sau giải mã

Bật `CompressionSizeServerDemo.java` trong terminal A, rồi dùng terminal B gọi các URL chỉ trên `127.0.0.1:8104`.

### A. Không yêu cầu nén

```bash
curl --http1.1 --silent --show-error \
  --header 'Accept-Encoding: identity' \
  --output /dev/null \
  --write-out 'http=%{http_code} body_received=%{size_download} total=%{time_total}s\n' \
  'http://127.0.0.1:8104/data?size=32768&kind=repeat'
```

Với server demo, response identity có body **32.768 bytes**. `--output /dev/null` bỏ payload ra khỏi màn hình nhưng curl vẫn thực hiện transfer và đo timing.

### B. Yêu cầu gzip và để curl tự giải nén

```bash
curl --http1.1 --silent --show-error \
  --compressed \
  --dump-header - \
  --output /dev/null \
  --write-out '\nhttp=%{http_code} bytes_reported=%{size_download} total=%{time_total}s\n' \
  'http://127.0.0.1:8104/data?size=32768&kind=repeat'
```

`--compressed` yêu cầu các content codings mà bản curl hỗ trợ và **giải content coding tự động** khi nhận một representation được nén. Response thường chứa:

```http
Content-Encoding: gzip
Vary: Accept-Encoding
Content-Length: ...
X-Demo-Raw-Bytes: 32768
X-Demo-Encoded-Bytes: ...
```

**Không giả định `size_download` của mọi phiên bản/tool là cùng số bytes raw, encoded hoặc after-decoding.** Đọc manpage/metric semantics và so trực tiếp `Content-Length` với số bytes encoded được server gửi. `--compressed` làm output file trở thành **body đã giải content coding**, nên dung lượng file ghi ra có thể lớn hơn `Content-Length`.

### C. Giữ nguyên bytes gzip thay vì tự giải mã

Để quan sát payload encoded của demo:

```bash
curl --http1.1 --silent --show-error \
  --header 'Accept-Encoding: gzip' \
  --raw \
  --output response.gzip \
  --dump-header headers.txt \
  'http://127.0.0.1:8104/data?size=32768&kind=repeat'
```

Lệnh này tạo hai file `response.gzip` và `headers.txt` **trong thư mục terminal của người học**, chỉ dùng trên máy/test workspace được phép. `--raw` tắt các bước HTTP content/transfer decoding bên trong curl để giữ dạng raw phù hợp khi thí nghiệm; nếu server trả identity, file không phải gzip. Luôn kiểm tra **`Content-Encoding`** trước khi thử giải mã.

Khi muốn xem body được giải mã qua curl, dùng `--compressed` và `--output response.txt` để lưu decoded output, rồi so kích thước **response.gzip** và **response.txt**. Cách đo này vẫn chưa bao gồm IP/TCP/TLS framing overhead.

### D. Chỉ nêu `gzip;q=0` phải không được gzip

```bash
curl --http1.1 --silent --show-error \
  --header 'Accept-Encoding: gzip;q=0, identity;q=1' \
  --dump-header - \
  --output /dev/null \
  'http://127.0.0.1:8104/data?size=32768&kind=repeat'
```

Theo contract demo, server phải không dùng gzip. Nếu chỉ kiểm tra `Accept-Encoding.contains("gzip")`, server sẽ sai trong trường hợp này.

### E. Body nhỏ hoặc khó nén

```bash
curl --http1.1 --silent --show-error \
  --header 'Accept-Encoding: gzip' \
  --dump-header - \
  --output /dev/null \
  'http://127.0.0.1:8104/data?size=128&kind=repeat'

curl --http1.1 --silent --show-error \
  --header 'Accept-Encoding: gzip' \
  --dump-header - \
  --output /dev/null \
  'http://127.0.0.1:8104/data?size=32768&kind=random'
```

Server sẽ có thể chọn identity vì nén **không đủ lợi**, dù client có thể giải gzip. Đây là **quyết định policy được cho phép** khi identity được chấp nhận.

### F. Kiểm tra `415` và `413` theo hợp đồng upload

Một request content coding không hỗ trợ:

```bash
curl --http1.1 --silent --show-error --include \
  --request POST \
  --header 'Content-Type: text/plain; charset=utf-8' \
  --header 'Content-Encoding: br' \
  --data-binary 'hello' \
  'http://127.0.0.1:8104/ingest'
```

Server demo trả `415`. Với gzip request hợp lệ, Java client ở mục 24 minh họa đường gửi compressed bytes chính xác.

Trên hệ POSIX có lệnh `gzip`, có thể thử upload gzip nhỏ:

```bash
printf 'hello repeated repeated repeated\n' | gzip -c | \
curl --http1.1 --silent --show-error --include \
  --request POST \
  --header 'Content-Type: text/plain; charset=utf-8' \
  --header 'Content-Encoding: gzip' \
  --data-binary @- \
  'http://127.0.0.1:8104/ingest'
```

`--data-binary @-` đọc bytes stdin **không biến đổi nội dung text**. Không dùng `-d` theo cách vô tình thay đổi newlines/encoding khi muốn gửi binary gzip.

**Windows PowerShell:** thường gọi `curl.exe` thay vì alias `curl`, dùng `--output NUL` thay `/dev/null`, và có thể dùng Java client demo thay pipeline POSIX `gzip` nếu công cụ chưa cài.

### G. Curl exit code khác HTTP status

| Kết quả | Diễn giải |
|---|---|
| `http=200 exit=0` | HTTP 200 và curl xem transfer thành công |
| `http=415 exit=0` | HTTP 415 thật; curl mặc định không fail chỉ vì 4xx |
| `http=413 exit=0` | HTTP 413 thật theo size policy |
| `http=000 exit=28` | Local timeout trước khi có status phù hợp |
| `http=200 exit=18` | Có thể nhận status 200 nhưng body thiếu theo framing |
| `http=502 exit=0` | Gateway thực sự trả 502, khác lỗi client DNS/TLS |

`--fail-with-body` có thể làm curl trả nonzero cho HTTP 4xx/5xx trên phiên bản hỗ trợ; nó không biến một local timeout thành HTTP response.

## 26. Browser Fetch và Resource Timing: encoded khác decoded

Trong browser hiện đại, network stack thường **tự thương lượng và giải content coding** trước khi JavaScript đọc response. Với Fetch:

```javascript
const response = await fetch(
  "/data?size=32768&kind=repeat",
  { cache: "no-store" }
);
const decoded = await response.arrayBuffer();
console.log(decoded.byteLength);
```

Trên trang cùng origin của demo, `decoded.byteLength` sẽ thường là **32.768**, dù response wire đã được gzip nhỏ hơn nhiều.

**JavaScript browser không điều khiển tùy ý `Accept-Encoding`**: đây là một forbidden request header name theo browser Fetch security model; browser quản lý coding negotiation. Đừng viết `fetch(url,{headers:{"Accept-Encoding":"gzip"}})` rồi tin là sẽ hoạt động trong mọi browser.

### Ví dụ Resource Timing cùng origin

Mở `http://127.0.0.1:8104/data?size=128&kind=repeat` trong browser, rồi chạy trong DevTools Console:

```javascript
async function inspectBodySizes() {
  const url = new URL(
    "/data?size=32768&kind=repeat",
    location.origin
  );

  if (url.origin !== location.origin) {
    throw new Error("Demo requires same origin");
  }

  const started = performance.now();
  const response = await fetch(url.href, {
    method: "GET",
    cache: "no-store"
  });

  if (!response.ok) {
    throw new Error("HTTP " + response.status);
  }

  // Browser thường trả body đã decode content coding.
  const decodedBytes =
    (await response.arrayBuffer()).byteLength;

  const elapsedMs = performance.now() - started;
  const entries = performance.getEntriesByName(
    url.href, "resource"
  );
  const timing = entries.at(-1) ?? null;

  const result = {
    status: response.status,
    contentEncoding: response.headers.get(
      "Content-Encoding"
    ),
    contentLength: response.headers.get(
      "Content-Length"
    ),
    decodedArrayBufferBytes: decodedBytes,
    resourceEncodedBodySize:
      timing?.encodedBodySize ?? null,
    resourceDecodedBodySize:
      timing?.decodedBodySize ?? null,
    resourceTransferSize:
      timing?.transferSize ?? null,
    resourceDurationMs:
      timing?.duration ?? null,
    appElapsedMs: elapsedMs
  };

  console.table(result);
  return result;
}

await inspectBodySizes();
```

### Các khái niệm Resource Timing

| Field | Ý nghĩa |
|---|---|
| `encodedBodySize` | Payload body bytes trước khi bỏ content codings theo Resource Timing |
| `decodedBodySize` | Payload body bytes sau khi bỏ content codings |
| `transferSize` | Kích thước resource transfer theo API, gồm headers và encoded body trong trường hợp network transfer phù hợp |
| `duration` | Thời gian từ `startTime` tới `responseEnd` của resource |
| `responseStart`/`responseEnd` | Mốc byte đầu/đến cuối response theo Resource Timing |
| `nextHopProtocol` | Protocol báo cáo như `http/1.1`/`h2`/`h3` nếu có |

**Không mặc định `transferSize = encodedBodySize`.** Transfer size có thể gồm HTTP response headers và bị ảnh hưởng cache/service worker/privacy policy.

### Điều kiện khiến các fields không phản ánh trực tiếp wire

- Browser HTTP cache có thể trả body mà không tải lại; các size fields có thể khác hoặc bằng 0 theo trường hợp.
- Cross-origin Resource Timing bị hạn chế khi không có `Timing-Allow-Origin` phù hợp.
- Service workers, CDN/forward proxies có thể thay đổi cách fetch thực tế.
- Browser có thể chọn HTTP/2/3, connection reuse và xử lý timing khác.
- `Content-Length` có thể không có (streaming/chunked) hoặc mô tả encoded bytes.
- Browser giải content coding trước khi JavaScript thấy body; đừng chạy `DecompressionStream("gzip")` thêm lần nữa trên body đã giải.

**Nếu mục tiêu là đo toàn bộ tương tác**, còn phải tính `JSON.parse`, validation, UI render và application state updates sau khi Fetch trả body.

## 27. CDN, proxy và cấu hình nén ở nhiều tầng

Một kiến trúc phổ biến:

```text
Browser
  ⇄ HTTPS + gzip/br
CDN
  ⇄ HTTPS/HTTP, có thể identity hoặc gzip
Reverse proxy
  ⇄ HTTP + upstream body variant
Application
```

Một CDN có thể nén từ identity ở origin rồi gửi gzip/br tới browser. Một proxy khác có thể giải nén trước khi kiểm tra nội dung hoặc ghi log. Vì vậy:

- Kích thước body từ **origin** và **edge** có thể khác.
- Cache keys/`Vary` phải tương thích với transformations.
- `Content-Length` phải mô tả đúng encoded content tại **hop response thực**.
- `ETag`/conditional request phải giữ validators nhất quán với representation variants.
- Request upload compressed có thể bị gateway từ chối hoặc giải nén theo policy trước khi backend nhận.
- Gzip double-compression có thể tăng CPU/size và gây lỗi nếu metadata không đúng.

### NGINX gzip: cấu hình minh họa

**Không copy nguyên vào production**; hãy chọn thresholds/types theo đo lường và chính sách bảo mật.

```nginx
server {
    listen 8080;

    location /api/ {
        proxy_pass http://127.0.0.1:8104;

        # Giới hạn request body NGINX nhận trên hop này.
        client_max_body_size 1m;
    }

    gzip on;
    gzip_min_length 1024;
    gzip_comp_level 3;
    gzip_vary on;
    gzip_types
        application/json
        text/css
        application/javascript
        application/xml;
}
```

Lưu ý:

- `gzip_min_length` liên quan điều kiện triển khai NGINX, không phải một RFC timeout/body limit universal.
- `gzip_types` nêu content types có thể nén ngoài một số built-in behavior; danh sách MIME nên phù hợp ứng dụng. **Đừng gzip mọi binary/media**.
- `gzip_comp_level` cao hơn có thể tốn CPU hơn; ratio và performance cần benchmark.
- `gzip_vary on` giúp thêm `Vary: Accept-Encoding` theo hành vi module; cache vẫn cần cấu hình variant selection đúng.
- `client_max_body_size` giới hạn request body tại proxy theo semantics module, **không thay application decoded-body cap**.
- NGINX có thể không nén response đã `Content-Encoding` hoặc status/content type không phù hợp; đọc module docs và xác minh headers thật.

### `Cache-Control: no-transform`

Trong một số tình huống, origin có thể dùng:

```http
Cache-Control: no-transform
```

để hạn chế intermediaries biến đổi representation theo semantics của HTTP caching. Điều này hữu ích khi cần giữ integrity/format/range behavior hoặc policy đặc thù, nhưng **không thay validation TLS, content encoding và size checks ở client**.

### Phía upload qua CDN/gateway

Nếu CDN trả `413` trước khi forward, application có thể **không có log request**. Nếu application trả `415` do `Content-Encoding` không hỗ trợ, gateway logs có thể vẫn hiện 415 nhưng lý do nằm ở decoder. Correlate request IDs/traces và **source of status** để xác định tầng từ chối.

## 28. Bộ metrics để chứng minh nén có lợi

Một kế hoạch đo nên thu thập **cả bytes và chi phí CPU/latency**:

| Metric khái niệm | Phạm vi |
|---|---|
| `http_request_encoded_bytes` | Bytes request nhận từ network ở hop |
| `http_request_decoded_bytes` | Bytes sau bỏ content coding |
| `http_response_raw_bytes` | Representation trước nén |
| `http_response_encoded_bytes` | Representation sau content coding |
| `http_compression_ratio` | Quy ước encoded/raw hay raw/encoded **phải ghi rõ** |
| `http_compression_cpu_seconds` | CPU time encoder |
| `http_decompression_cpu_seconds` | CPU time decoder |
| `http_compression_skipped_total` | Không nén vì nhỏ/không đáng/không được chấp nhận |
| `http_request_413_total` | Requests bị chặn do quá size limit |
| `http_request_415_total` | Request coding/type không hỗ trợ |
| `http_decoder_failures_total` | Gzip corrupt/truncated/unknown format |
| `http_client_body_incomplete_total` | Có headers nhưng body không hoàn chỉnh |
| `http_request_duration_seconds` | Latency total theo endpoint |
| `http_ttfb_seconds` | Headers/first-byte latency |
| `http_body_download_seconds` | Thời gian nhận body |
| `http_successful_requests_per_second` | Throughput thành công |
| `cpu_utilization`/`gc_pause_seconds` | CPU/GC pressure sau khi bật nén |
| `cdn_cache_hit_ratio` | Body từ edge hay origin |
| `http_response_content_coding` | Gzip/br/zstd/identity variant |

Các tên ở đây **là gợi ý instrumentation**, không cam kết sẵn trong Prometheus/OpenTelemetry/JDK. Cần xác định **các mốc byte tương ứng**: trước/sau content coding, trước/sau TLS, được tải vào memory hay đã parse.

### Tracing từng hop

```text
operation_id=catalog-874
method=GET
route=/catalog
status=200
request.accept_encoding="gzip, br"
response.content_encoding=gzip
raw_body_bytes=1048576
encoded_body_bytes=192512
encoded_over_raw=0.184
compression_cpu_ms=2.1
ttfb_ms=35
body_transfer_ms=50
client_parse_ms=12
response_body_complete=true
cache_result=MISS
```

Đây là record **minh họa**; không nêu số như benchmark thực. Các trường `raw_body_bytes` và `encoded_body_bytes` phải được lấy ở nơi có instrumentation đúng, không đoán từ `Content-Length` của một hop khác.

### Tránh high-cardinality labels và dữ liệu nhạy cảm

Không đưa raw URL chứa user IDs/token, HTTP authorization headers, cookies hoặc full payload vào metrics labels. Dùng route templates, content type chuẩn hóa, content coding, status class, region và payload size buckets. Body size có thể tiết lộ hành vi người dùng ở một số trường hợp; kiểm soát quyền xem logs/traces.

## 29. Ba kịch bản hiệu năng khác nhau

### Kịch bản A — JSON lớn trên mạng chậm

```text
Raw JSON         = 1.5 MiB
Gzip JSON        = 230 KiB
Network          = 5 Mbit/s effective
Extra codec CPU  = 7ms cả hai đầu (minh họa)
```

Phần truyền payload ước tính:

- Identity: `1.5 × 1,048,576 × 8 / 5,000,000 ≈ 2.52s`;
- Gzip: `230 × 1,024 × 8 / 5,000,000 ≈ 0.38s`.

Gzip có thể cải thiện đáng kể end-to-end; vẫn cần đo DNS/TLS/TTFB, serialization, decoding/parse. Kết quả mô hình không phải lời hứa production.

### Kịch bản B — JSON tiny trên LAN nhanh

```text
Raw JSON:      180 bytes
Gzip JSON:     200 bytes
Server CPU:    thêm 0.1ms
Network:       LAN nhanh
```

Gzip **làm lớn hơn** và mất CPU; chọn identity thường hợp lý. Không phải mọi request/response đều cần nén.

### Kịch bản C — 100 MiB video đã nén

```text
Media file MP4:      100 MiB
Gzip bên ngoài:      gần 100 MiB hoặc lớn hơn
HTTP Range:          cần resume/seek
```

Gzip thêm có thể không giúp network, tăng CPU và làm range semantics/seek phức tạp. Giữ `Content-Type`/range/validators đúng, dùng CDN và adaptive media delivery phù hợp hơn.

### Kịch bản D — Request gzip nhỏ nhưng decoded khổng lồ

```text
Encoded request:       50 KiB
Decoded JSON:          500 MiB
Gateway encoded limit: 1 MiB
App decoded limit:     16 MiB
```

Gateway không chặn vì 50 KiB `< 1 MiB`, nhưng application **phải dừng khi giải nén vượt 16 MiB** và trả lỗi theo contract (thường `413` nếu còn có thể gửi response). Không giữ 500 MiB decoded object trong RAM trước khi kiểm tra.

### Kịch bản E — CPU nén trở thành nút thắt

```text
Trước gzip:
  success RPS = 1000
  network utilization = 95%
  CPU utilization = 40%

Sau gzip level quá cao:
  success RPS = 850
  network utilization = 45%
  CPU utilization = 99%
  p99 tăng
```

Đây là số liệu **giả định**: nén giảm network bytes nhưng giảm successful throughput vì CPU bão hòa. Thử mức nén thấp hơn, precompress static content, threshold theo size/type hoặc tăng/điều phối resources có đo đạc.

## 30. Ma trận kiểm thử kích thước và nén trong HTTP

Chạy các ca sau **chỉ trên localhost hoặc staging được phép**, với byte limits và deadline rõ ràng. Không cố tạo compression bomb cực lớn hoặc gửi tải phá hoại tới production.

| Ca | Tình huống | Điều cần chứng minh |
|---|---|---|
| **A. Identity text** | GET text 32 KiB, `Accept-Encoding: identity` | Raw body bytes bằng encoded bytes |
| **B. Gzip text** | GET text 32 KiB, `Accept-Encoding: gzip` | Content-Encoding đúng, encoded bytes nhỏ hơn, decoded bytes khớp |
| **C. `gzip;q=0`** | Client từ chối gzip | Server không gzip |
| **D. Identity bị từ chối** | `identity;q=0, gzip;q=1` | Chọn gzip khi hỗ trợ |
| **E. Không coding chấp nhận** | `identity;q=0, gzip;q=0` | `406` theo contract demo |
| **F. Content nhỏ** | GET text 128 bytes | Identity thường tối ưu hơn |
| **G. Random data** | GET 32 KiB giả ngẫu nhiên | Gzip thường không đáng, tránh size inflation |
| **H. JSON lớn** | Gzip JSON representative ở staging | Đo ratio, CPU, total latency, p95/p99 |
| **I. Đã nén sẵn** | Image/ZIP/MP4 | Không mặc định gzip tốt |
| **J. Vary** | Một URL, gzip và identity clients | CDN/cache không trả sai variant |
| **K. Strong ETag** | Identity vs gzip variants | Không dùng validator mạnh không nhất quán byte representation |
| **L. Conditional GET** | `If-None-Match` và `304` | Không parse body mới cho 304 |
| **M. HEAD** | HEAD cùng `Accept-Encoding` | Không có body, metadata theo GET tương đương nếu cung cấp |
| **N. Range** | `Range` + identity | `206`, `Content-Range`/length nhất quán |
| **O. Encoded Range** | Range trên coded representation | Không lấy offset raw áp vào gzip bytes |
| **P. HTTP/1.1 chunked** | Content-Encoding gzip + chunk framing | Bỏ chunk framing trước khi decode gzip |
| **Q. HTTP/2/3** | Content-Encoding và header compression | Phân biệt body coding với HPACK/QPACK |
| **R. POST gzip hợp lệ** | Client chủ động nén request | Server giải, decoded count/semantics đúng |
| **S. POST coding không hỗ trợ** | `Content-Encoding: br` tới server chỉ hỗ trợ gzip | `415`; không parse bytes sai |
| **T. Encoded upload quá lớn** | Vượt encoded cap | Từ chối sớm/theo streaming, thường `413` |
| **U. Decoded upload quá lớn** | Gzip nhỏ nhưng phình quá cap | Ngừng giải nén và từ chối, không OOM |
| **V. Gzip bị cắt/trailer sai** | Bytes gzip không hoàn chỉnh | Báo decode error, không đánh success |
| **W. Response truncation** | `200` + `Content-Length` thiếu bytes | Không parse/commit dựa chỉ vào headers |
| **X. Compression stream flush** | JSON stream + proxy buffering | TTFB/last-byte và memory đúng expectation |
| **Y. Browser Fetch** | `arrayBuffer()` và Resource Timing | Decoded body khác encoded body khi gzip |
| **Z. Curl auto decoding** | `--compressed` vs `--raw` | Không so lẫn output decoded với wire encoding |
| **AA. Proxy transformation** | CDN gzip identity origin | `Content-Length`, `Vary`/ETag và Content-Encoding nhất quán |
| **AB. Redirects** | 301/302 sang origin khác | Đếm đúng HTTP exchanges và size budgets |
| **AC. Cache hit** | Fresh cached variant | Origin RPS/bytes khác edge RPS/bytes |
| **AD. Timeout** | Deadline nhỏ hơn thời gian nén/body transfer | Phân biệt local timeout vs HTTP status thật |
| **AE. Secret reflection** | Secret + attacker-controlled text | Kiểm tra threat model trước khi nén |
| **AF. High CPU** | Tăng compression level trong staging | Không giảm successful RPS/tăng tail vô kiểm soát |
| **AG. Low bandwidth** | Mô phỏng mạng chậm được phép | Đo lợi ích giảm wire bytes đúng boundary |
| **AH. Content-Type** | Response gzip JSON vs octet-stream | Giải content coding trước, parse theo media type |
| **AI. Large decoded parser tree** | JSON nhiều phần tử/độ sâu lớn | Áp schema/depth/item caps sau giải nén |
| **AJ. Duplicate headers** | `Content-Length` mâu thuẫn hoặc coding header dị thường | Parser/proxy fail-safe, không request smuggling |

### Xác minh bốn tầng độc lập

Một bài test nén thành công không chỉ là “response có gzip header”. Cần kiểm tra:

1. **Wire/encoded representation** hợp lệ và có kích thước đúng.
2. **Decoded representation** khớp nội dung raw/expected, không bị thiếu byte/trailer/checksum.
3. **HTTP semantics** đúng: method, status, `Content-Type`, `Content-Encoding`, `Vary`, `Content-Length`, cache/ETag/range.
4. **Hiệu năng và an toàn**: latency, successful throughput, CPU/memory, encoded/decoded limits, timeout và concurrency.

## 31. Quy trình chọn chiến lược nén cho một endpoint

### Bước 1 — Xác định dữ liệu thực

Thu thập mẫu payload đại diện (đã loại thông tin nhạy cảm) theo:

- Route và HTTP method;
- `Content-Type`, charset, response status;
- Size buckets: vài trăm bytes, 1–16 KiB, 16–256 KiB, trên 256 KiB;
- Dạng repeated text, JSON, media, file binary;
- Client: browser, mobile, internal Java service, CLI;
- Edge/origin/cache hit/miss;
- Network bandwidth/RTT các vùng thực tế.

Không benchmark chỉ một response JSON lặp chuỗi cực nhiều rồi áp ratio đó cho mọi endpoint.

### Bước 2 — Đo baseline identity

Ghi:

```text
route=/catalog
coding=identity
mean_raw_body_bytes=...
p95_client_full_body_ms=...
p99_client_full_body_ms=...
successful_rps=...
server_cpu=...
gateway_bytes_out_per_second=...
cache_hit_ratio=...
```

Các field là schema minh họa. Cần nêu sample count/time window và **bao gồm errors/timeouts** trong đánh giá.

### Bước 3 — Thử encoding và level có giới hạn

So sánh gzip/br/zstd nếu client và server thực sự hỗ trợ. Một bảng lựa chọn:

| Lựa chọn | Khi nào đáng xem xét |
|---|---|
| Identity | Tiny body, precompressed assets, security-sensitive route, CPU đã nghẽn |
| gzip mức vừa | JSON/text động, tương thích rộng |
| Brotli cho static asset | CSS/JS/HTML precompressed, cache được lâu |
| Brotli/Zstd cho dynamic | Khi đo chứng minh ratio/CPU/latency tốt với runtime cụ thể |
| Không nén response có secrets trộn user input | Khi threat model có length side channel |
| Nén request bulk upload | Khi server đã công bố support, có encoded/decoded quotas |

Không mặc định chọn một cấu hình duy nhất cho mọi request/response; có thể chọn theo `Content-Type`, status, size threshold và policy.

### Bước 4 — Đo cả CPU và tail latency

Bật nén có thể giảm body bytes nhưng tăng:

- TTFB nếu nén toàn bộ trước khi gửi;
- Server CPU/GC;
- Client CPU/decode/parse;
- Concurrent buffers/memory;
- Timeouts khi tải tăng;
- Cache variants và cache storage.

Một thay đổi chỉ được coi là tốt theo tiêu chí đã nêu nếu **user-perceived latency, successful throughput, reliability và resource cost** tốt hơn ở workload mục tiêu.

### Bước 5 — Đặt limits và theo dõi sau deploy

- Áp **request encoded/decoded size limits** theo route/tenant;
- Áp **response encoded/decoded caps** ở HTTP clients gọi downstream;
- Bảo đảm `Vary`/ETag/content coding đúng qua CDN;
- Dùng overall deadline, cancellation và cleanup cho streaming;
- Quan sát 413/415/406 và decoder failures;
- Theo dõi ratio distribution và CPU sau rollout;
- Có rollback nếu p95/p99 hoặc successful throughput xấu đi.

## 32. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách đúng |
|---|---|---|
| “Content-Length là kích thước JSON sau giải nén” | Đọc sai bytes/limit | Với content coding, length mô tả encoded content |
| “`Content-Encoding` là MIME type” | Parse sai dữ liệu | `Content-Type` là media type; content coding khác |
| “gzip = chunked” | Nhầm transfer framing với nén | Tách `Transfer-Encoding` và `Content-Encoding` |
| “HTTP/2 tự gzip JSON” | Đo sai hiệu năng | HPACK chỉ nén headers, body dùng content coding riêng |
| “QPACK nén response body HTTP/3” | Nhầm protocol | QPACK áp header field section |
| “`gzip;q=0` vẫn có gzip chữ nên nén” | Vi phạm negotiation | Parse q-values đúng |
| “Server phải nén khi client gửi gzip” | Nén tiny/random tốn CPU/bytes | Có thể dùng identity nếu acceptable |
| “Nén luôn làm body nhỏ hơn” | Negative savings | Đo encoded/raw ratio |
| “Brotli level cao luôn tối ưu” | CPU/TTFB và p99 tăng | Benchmark theo workload |
| “JPEG/ZIP phải gzip thêm cho chắc” | Không lợi hoặc lớn hơn | Tránh redundant compression |
| “Accept-Encoding của browser JS tự đặt được” | Fetch cấm header | Browser tự thương lượng |
| “Client gửi gzip POST thì mọi server hiểu” | 415 hoặc parse sai | Request compression phải có contract |
| “`Vary: Accept-Encoding` không cần với CDN” | Cache trả sai variant | Cấu hình variant selection đúng |
| “Một strong ETag dùng chung mọi coded bytes” | Invalid byte-level equivalence | Strong validators theo representation |
| “304 là lỗi JSON body rỗng” | Parse failure giả | 304 không có content body mới |
| “HEAD trả Content-Length thì có body” | Đo sai bytes | HEAD không truyền body |
| “Range offsets áp lên bytes đã giải gzip” | Resume sai/hỏng file | Range theo selected encoded representation |
| “Chỉ giới hạn Content-Length là an toàn” | Chunked/decoded bomb bypass | Đếm streaming encoded và decoded bytes |
| “Decoded ratio cap thay absolute size cap” | Payload đủ lớn vẫn OOM | Cả absolute caps và optional ratio guard |
| “Trả 200 trước khi giải gzip xong là thành công” | Trailer/checksum/truncation lỗi | Validate body completion và decoder |
| “Body nén nhỏ nên RAM luôn nhỏ” | Parser object graph lớn | Giới hạn decoded bytes/schema/depth |
| “TTFB thấp nghĩa download nhanh” | Body còn kéo dài | Đo full body và parse |
| “TransferSize trong Resource Timing là decoded bytes” | Đo sai bytes/cache | Đọc đúng encoded/decoded/transfer fields |
| “curl --compressed vẫn lưu gzip raw file” | Output đã tự decode | Dùng `--raw` khi cần encoded bytes |
| “curl exit 28 là HTTP 504” | Log sai nguồn lỗi | Local tool error khác HTTP status |
| “Gateway và origin có cùng body size” | Proxy/CDN có thể transform | Đo theo từng hop |
| “Nén secrets cùng attacker text không có rủi ro” | Length side channels | Threat model BREACH/CRIME và isolation |
| “Tắt TLS certificate validation để giảm nén overhead” | Không liên quan và mất bảo mật | Giữ TLS validation |
| “Bật gzip mọi request giải quyết network bottleneck” | Upload support khác response | Contract ở cả client và server |
| “Tăng pool size khi CPU nén bão hòa” | Nhiều tasks tranh CPU, queue lớn | Giảm nén CPU, giới hạn concurrency |
| “P95 success tốt lên nên triển khai ổn” | Timeout/error có thể tăng | Đọc successful RPS, errors và p95/p99 cùng nhau |
| “Thử compression bomb cực lớn trên production để kiểm tra” | Nguy cơ outage | Dùng fixture nhỏ, mocks và staging có quota |

## 33. Bài tập tự kiểm tra

**Câu 1.** Response raw JSON 1.000.000 bytes, gzip còn 250.000 bytes. Phần trăm giảm kích thước là bao nhiêu?

**Đáp án:** `(1−250000/1000000)×100%=75%`.

**Câu 2.** Hai số `encodedBodySize` và `decodedBodySize` khác nhau ở đâu?

**Đáp án:** Encoded là body trước khi bỏ content coding; decoded là body sau giải content coding. Chúng có thể bằng nhau nếu identity.

**Câu 3.** Vì sao một file JPEG nén gzip có thể lớn hơn file gốc?

**Đáp án:** JPEG đã được nén, dữ liệu có entropy cao; gzip thêm container/metadata nhưng ít mẫu lặp để tiết kiệm.

**Câu 4.** `Content-Type: application/json` và `Content-Encoding: gzip` cho biết phải parse body theo thứ tự nào?

**Đáp án:** Giải gzip content coding trước, sau đó parse JSON theo media type/charset contract.

**Câu 5.** `Content-Length: 18000` trên response gzip có nghĩa JSON sau giải chỉ 18.000 bytes không?

**Đáp án:** Không. Đó là encoded content length của HTTP message khi header hợp lệ; decoded JSON có thể lớn hơn nhiều.

**Câu 6.** HTTP/2 HPACK có tự nén response body JSON không?

**Đáp án:** Không. HPACK nén header field sections; body compression dùng content coding như gzip/br.

**Câu 7.** HTTP/3 QPACK có đồng nghĩa `Content-Encoding: zstd` không?

**Đáp án:** Không. QPACK xử lý headers, zstd là content coding cho representation bytes.

**Câu 8.** `Transfer-Encoding: chunked` trong HTTP/1.1 có phải cơ chế giảm body size không?

**Đáp án:** Không. Nó là transfer framing; có thể thêm framing overhead, không phải gzip.

**Câu 9.** `Accept-Encoding: gzip;q=0` có cho phép server chọn gzip không?

**Đáp án:** Không cho phép gzip theo phần tử `q=0` đó. Server phải xét coding/identity khác hợp lệ hoặc phản hồi negotiation phù hợp.

**Câu 10.** `gzip;q=0.8` có nghĩa server phải nén 80% body không?

**Đáp án:** Không. `q` là preference weight trong negotiation, không phải ratio hay yêu cầu nén một phần payload.

**Câu 11.** Vì sao `Vary: Accept-Encoding` quan trọng với shared CDN cache?

**Đáp án:** Để cached response chỉ được chọn/tái sử dụng khi request header tương ứng phù hợp; tránh trả gzip body cho client không hỗ trợ.

**Câu 12.** Identity và gzip variants có cùng bytes không? Có nên dùng cùng strong ETag để khẳng định chúng giống từng byte không?

**Đáp án:** Bytes khác nhau, nên không dùng cùng strong validator cho hai selected representations khác byte.

**Câu 13.** `304 Not Modified` có body JSON mới cần giải gzip không?

**Đáp án:** Không. 304 không mang representation body mới; client/cache sử dụng stored representation phù hợp.

**Câu 14.** Với request `HEAD`, browser nhận `Content-Length: 12000` có nghĩa nó đã tải 12.000 body bytes không?

**Đáp án:** Không. HEAD không có body; header có thể mô tả GET tương đương.

**Câu 15.** Có thể dùng raw file byte offset 1000 để gửi `Range: bytes=1000-1999` trên gzip encoded representation và kỳ vọng lấy raw bytes 1000–1999 không?

**Đáp án:** Không. Range của coded representation hoạt động trên bytes của selected encoded representation, không tự map decoded offsets.

**Câu 16.** Browser Fetch có thể trực tiếp set `Accept-Encoding: gzip` như header tùy ý không?

**Đáp án:** Không trong browser Fetch bình thường; browser quản lý forbidden header này và content decoding.

**Câu 17.** `fetch(...).arrayBuffer()` với response gzip thường trả encoded hay decoded body?

**Đáp án:** Browser thường tự giải content coding nên arrayBuffer của JS là decoded body.

**Câu 18.** Curl dùng `--compressed` rồi `--output body.txt` có bảo đảm file body.txt là gzip raw bytes không?

**Đáp án:** Không. `--compressed` yêu cầu và tự giải content coding; muốn raw encoded bytes cần dùng tùy chọn phù hợp như `--raw` và kiểm tra headers.

**Câu 19.** Server chỉ nén khi body ≥1 KiB. Đó là luật bắt buộc từ HTTP RFC không?

**Đáp án:** Không. Threshold là policy tối ưu tài nguyên; cần đo theo workload.

**Câu 20.** Một request gzip 10 KiB giải thành 100 MiB, nhưng proxy giới hạn encoded body 1 MiB. Proxy có chắc ngăn nguy cơ giải nén phình không?

**Đáp án:** Không. Encoded size nhỏ hơn 1 MiB, cần application decoded-body cap/CPU-time guard.

**Câu 21.** Nên chỉ giới hạn expansion ratio mà bỏ decoded-byte cap không?

**Đáp án:** Không. Payload encoded lớn với ratio thấp vẫn có thể tạo decoded size khổng lồ; cần absolute size cap.

**Câu 22.** Request mang `Content-Encoding: br` tới server chỉ hỗ trợ gzip. Status nào thường phù hợp cho unsupported content coding?

**Đáp án:** `415 Unsupported Media Type` khi đó là request content coding server không hỗ trợ, theo contract và RFC semantics.

**Câu 23.** Client gửi encoded body vượt upload limit, HTTP status nào thường phù hợp?

**Đáp án:** `413 Content Too Large` khi server còn có thể gửi response.

**Câu 24.** Vì sao `400` có thể khác `413` trong xử lý gzip POST?

**Đáp án:** `400` có thể báo gzip body lỗi hoặc JSON syntax sai; `413` báo content vượt size limit theo contract.

**Câu 25.** HTTP status 200 tới client nhưng gzip trailer checksum sai. Có tính operation thành công không?

**Đáp án:** Không. Decoder không xác nhận body integrity; application chưa nhận representation đầy đủ/hợp lệ.

**Câu 26.** Tại sao nén toàn bộ body trước khi gửi có thể tăng TTFB?

**Đáp án:** Client phải đợi server serialize và compress xong trước khi nhận byte response đầu tiên; streaming có thể giảm thời gian này với trade-off.

**Câu 27.** Nén JSON từ 300 KiB xuống 60 KiB nhưng tốn thêm 20ms CPU trong mạng LAN nhanh có chắc cải thiện latency không?

**Đáp án:** Không. Lợi ích truyền tải có thể nhỏ hơn CPU, scheduling và memory overhead; phải đo.

**Câu 28.** Một CDN gzip response còn origin gửi identity. Kích thước encoded response do origin ghi log có chắc bằng browser nhìn thấy không?

**Đáp án:** Không. CDN có thể transform representation ở hop của nó; đo edge và origin riêng.

**Câu 29.** Compression có thể gây side-channel với TLS dù dữ liệu được mã hóa không?

**Đáp án:** Có. Độ dài ciphertext/encoded response có thể tiết lộ thông tin khi secret và attacker-controlled input được nén chung dưới threat model thích hợp.

**Câu 30.** `Cache-Control: no-transform` có thay thế response body validation không?

**Đáp án:** Không. Nó là directive ảnh hưởng transformations bởi intermediaries theo HTTP semantics; vẫn cần integrity, content coding và decoded caps ở bên nhận.

**Câu 31.** Muốn đánh giá một tối ưu gzip, ngoài encoded bytes cần thêm các metrics nào?

**Đáp án:** CPU compress/decompress, memory, client full-body latency, p95/p99, TTFB, successful RPS, errors/timeouts, cache hit/miss và payload size distribution.

**Câu 32.** Với payload raw 2 MiB và network hiệu dụng 4 Mbit/s, thời gian truyền phần body theo mô hình lý tưởng xấp xỉ?

**Đáp án:** `2×1.048.576×8/4.000.000 ≈4,19 giây`, chưa tính overhead/RTT/CPU.

**Câu 33.** Vì sao không dùng `String.length()` trong Java để đặt HTTP Content-Length cho tiếng Việt UTF-8?

**Đáp án:** Java String.length() đếm UTF-16 code units, còn Content-Length phải đếm **bytes** của encoded representation.

**Câu 34.** Body `Content-Length` 1000 nhưng transfer chỉ 800 bytes rồi socket đóng. Có thể coi body hợp lệ nếu prefix parse được một phần không?

**Đáp án:** Không. Message framing incomplete; phải báo lỗi/không xác nhận full representation.

**Câu 35.** Vì sao một server nên áp giới hạn response size cả trên HTTP clients gọi downstream?

**Đáp án:** Client cũng nhận dữ liệu không hoàn toàn đáng tin; response compressed nhỏ có thể giải phình lớn và gây OOM/CPU exhaustion.

## 34. Ghi nhớ và tài liệu tham khảo

### Ghi nhớ

- **Kích thước HTTP không có một con số duy nhất:** URL, headers, encoded/decoded body, framing, TLS/QUIC packets và parsed object memory khác nhau.
- **`Content-Type` mô tả media type; `Content-Encoding` mô tả content coding; `Transfer-Encoding` là transfer framing của HTTP/1.1.** Đừng trộn gzip, chunked, HPACK và QPACK.
- **`Content-Length` với content coding phản ánh encoded representation bytes**, không phải decoded JSON hoặc kích thước object trong RAM.
- **`Accept-Encoding` + q-values** hướng dẫn server chọn response coding. `gzip;q=0` không cho phép dùng gzip, và server có thể chọn identity khi được chấp nhận.
- **Gzip/br/zstd giảm bytes khi dữ liệu nén được**, nhưng có chi phí CPU, memory, buffering, TTFB và decoder; body nhỏ hoặc đã nén sẵn có thể không hưởng lợi.
- **`Vary: Accept-Encoding` là điều kiện quan trọng cho cache variants**. Strong ETag, `304`, `HEAD` và `Range` phải được xử lý nhất quán với selected representation.
- **Request compression là hợp đồng riêng:** client chủ động gửi `Content-Encoding` nhưng server/endpoint phải hỗ trợ và validate. Unsupported coding có thể trả `415`.
- **Áp giới hạn encoded bytes và decoded bytes ở cả request và response.** Chỉ đọc `Content-Length` không chống được gzip bomb, chunked upload hoặc stream dữ liệu sai.
- **`413 Content Too Large`** phù hợp cho body vượt size policy; `400` cho malformed input; `406` cho negotiation không đáp ứng được theo contract; `415` cho coding/type request không được hỗ trợ.
- **HTTP `200` không bảo đảm body hoàn chỉnh.** Gzip checksum/trailer, Content-Length và transfer framing phải hợp lệ, đặc biệt khi timeout/reset giữa body.
- **Browser Fetch thường tự giải content coding**, còn Java/curl có behavior tùy library và cờ. Đừng giải gzip hai lần; hiểu `encodedBodySize`, `decodedBodySize` và `transferSize` trong Resource Timing.
- **Nén không thay thế cache, pagination hoặc thiết kế representation hợp lý.** JSON 20 MiB dù gzip còn 1 MiB có thể tốn parser RAM/CPU rất lớn.
- **Xét bảo mật độ dài dữ liệu** khi secret và attacker-controlled input cùng được nén; không chỉ tối ưu bytes.
- **Đo hiệu năng theo hop và workload**, gồm raw/encoded bytes, CPU nén/giải, full-body latency, p95/p99, successful throughput, errors và resource caps.

### Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics: Content-Encoding, Accept-Encoding, Content-Length, 413/415/406, 206/304, Range](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 9111 — HTTP Caching: Vary, validators, Cache-Control, 304](https://www.rfc-editor.org/rfc/rfc9111.html)
- [RFC 9112 — HTTP/1.1: message framing, Content-Length, Transfer-Encoding](https://www.rfc-editor.org/rfc/rfc9112.html)
- [RFC 9113 — HTTP/2: streams and HPACK header compression](https://www.rfc-editor.org/rfc/rfc9113.html)
- [RFC 9114 — HTTP/3: framing and QPACK header compression](https://www.rfc-editor.org/rfc/rfc9114.html)
- [RFC 9204 — QPACK: Field Compression for HTTP/3](https://www.rfc-editor.org/rfc/rfc9204.html)
- [RFC 7541 — HPACK: Header Compression for HTTP/2](https://www.rfc-editor.org/rfc/rfc7541.html)
- [RFC 7932 — Brotli Compressed Data Format](https://www.rfc-editor.org/rfc/rfc7932.html)
- [RFC 8878 — Zstandard Compression and the application/zstd Media Type](https://www.rfc-editor.org/rfc/rfc8878.html)
- [RFC 8470 — HTTP Early Data (425 Too Early), separate from body content coding](https://www.rfc-editor.org/rfc/rfc8470.html)
- [RFC 7694 — Hypertext Transfer Protocol (HTTP) Client-Initiated Content-Encoding](https://www.rfc-editor.org/rfc/rfc7694.html)
- [MDN — Accept-Encoding](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Accept-Encoding)
- [MDN — Content-Encoding](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Encoding)
- [MDN — Content-Length](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Length)
- [MDN — HTTP Compression](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Compression)
- [MDN — Vary](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Vary)
- [MDN — Range requests](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Range_requests)
- [MDN — Resource Timing API](https://developer.mozilla.org/en-US/docs/Web/API/PerformanceResourceTiming)
- [MDN — Fetch API](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API)
- [Java SE 17 — HttpClient](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Java SE 17 — HttpServer](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html)
- [Java SE 17 — GZIPInputStream](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/zip/GZIPInputStream.html)
- [Java SE 17 — GZIPOutputStream](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/zip/GZIPOutputStream.html)
- [curl — manpage: --compressed, --raw, --write-out, --data-binary](https://curl.se/docs/manpage.html)
- [NGINX — gzip module](https://nginx.org/en/docs/http/ngx_http_gzip_module.html)
- [NGINX — client_max_body_size](https://nginx.org/en/docs/http/ngx_http_core_module.html#client_max_body_size)
- [OWASP — Denial of Service Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Denial_of_Service_Cheat_Sheet.html)
- [OWASP — Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html)
- [OpenTelemetry — Metrics](https://opentelemetry.io/docs/concepts/signals/metrics/)
- [OpenTelemetry — Distributed traces](https://opentelemetry.io/docs/concepts/signals/traces/)
