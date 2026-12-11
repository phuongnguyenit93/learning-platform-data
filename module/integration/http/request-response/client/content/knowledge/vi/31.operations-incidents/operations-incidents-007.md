# Body quá lớn, codec memory limit và dữ liệu sau giải nén

> **Chương:** Vận hành và sự cố  
> **Module:** `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` — Thiết kế HTTP client tin cậy cho ứng dụng tích hợp dịch vụ, từ URI, header, phương thức và phản hồi đến xác thực, timeout, retry và quản lý kết nối. Thực hành JDK HttpClient, Spring RestClient/WebClient, xử lý lỗi, quan sát và kiểm thử các tình huống mạng bất thường.  
> **Phạm vi:** Chẩn đoán và phòng tránh response/request body quá lớn, vượt bộ nhớ codec, nén/giải nén mất kiểm soát, streaming thiếu giới hạn và rò tài nguyên trong các HTTP client Java/Spring. Ví dụ tham chiếu Java 17+, Spring Framework 6.x, Spring Boot 3.x, JDK HttpClient, Reactor Netty/WebClient, Spring RestClient, Apache HttpClient 5, OkHttp và Micrometer. Tên API, mặc định và meter phụ thuộc phiên bản thực tế; ví dụ là cơ sở thiết kế và cần được kiểm thử trên connector đang triển khai.

## 1. Sự cố mở đầu: response 50 KB làm pod mất hàng trăm MB

Ứng dụng OrderService nhận JSON từ Catalog API:

```http
GET /v1/catalog/export HTTP/1.1
Host: catalog.partner.example
Accept: application/json
Accept-Encoding: gzip
```

Phía server trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Content-Length: 52347
```

Một response chỉ khoảng **52 KB trên đường truyền** có thể giải nén thành **100 MB JSON**, rồi parse thành object graph tốn nhiều bộ nhớ hơn nữa. Nếu 20 calls chạy song song, nhu cầu bộ nhớ tức thời có thể lớn hơn nhiều so với `20 × 52 KB`.

Một tình huống khác: server trả `Transfer-Encoding: chunked`, không có `Content-Length`; response tiếp tục gửi cho tới khi client cạn heap. Hoặc một WebClient chỉ đọc JSON vài trăm KB đã ném `DataBufferLimitException` vì cấu hình codec đang giới hạn dữ liệu cần aggregate.

Ở cấp vận hành, cả ba có thể được mô tả mơ hồ là “body quá lớn”. Nhưng nguyên nhân, vị trí giới hạn và cách khắc phục khác nhau:

- **Payload trên wire quá lớn** so với hạn mức tải từ provider.
- **Payload sau giải nén quá lớn**, dù bytes truyền qua mạng nhỏ.
- **Codec aggregation limit** nhỏ hơn kích thước nội dung cần gom lại một lần.
- **Object graph sau deserialize** gây allocation/GC/OOM, mặc dù bộ đệm byte chưa quá lớn.
- **Streaming không có quota** gây disk exhaustion, backpressure, connection pinning hoặc transfer vô hạn.
- **Body/request upload quá lớn** tạo retry replay, buffering hoặc side effect không được kiểm soát.

**Mục tiêu:** xây các giới hạn độc lập, đặt đúng tầng và kiểm chứng bằng test, thay vì tăng `maxInMemorySize` hay `-Xmx` cho đến khi ứng dụng “chạy được”.

### 1.1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt `Content-Length`, wire bytes, compressed bytes, decoded bytes, số ký tự và kích thước object graph.
2. Hiểu ý nghĩa `DataBufferLimitException` và `maxInMemorySize` của Spring codecs.
3. Chọn aggregation có giới hạn, streaming có quota, phân trang hoặc reject theo hợp đồng endpoint.
4. Kiểm soát gzip/deflate/br/zip-bomb, expansion ratio và nested archives bằng ngân sách sau giải nén.
5. Thực hiện bounded reading với JDK HttpClient/RestClient/OkHttp và xử lý DataBuffer ownership trong WebClient.
6. Phân biệt local limit, upstream `413`, corrupt compression stream, timeout và OutOfMemoryError.
7. Đo encoded/decoded bytes, allocation, GC, direct memory, body lifetime và số lời gọi đồng thời.
8. Viết unit/integration tests cho Content-Length sai, chunked không giới hạn, gzip nhỏ nở lớn, slow body, cancel và cleanup.
9. Xử lý sự cố production mà không tắt bảo vệ hoặc replay unsafe POST.

## 2. HTTP body đi qua những tầng nào?

```mermaid
flowchart LR
    A["Origin bytes"] --> B["HTTP/2 frames / HTTP/1.1 chunks"]
    B --> C["Transport buffers"]
    C --> D["Content decoding gzip/br/deflate"]
    D --> E["Codec buffer / aggregate"]
    E --> F["JSON/XML/Protobuf decoder"]
    F --> G["DTO object graph"]
    G --> H["Business mapping / persistence"]
    C -. "Wire budget" .-> W["Encoded bytes"]
    D -. "Inflation budget" .-> X["Decoded bytes"]
    E -. "Codec maxInMemorySize" .-> Y["Aggregate capacity"]
    G -. "Object/field limits" .-> Z["Heap & CPU budget"]
```

Có thể không tồn tại đủ tất cả tầng trong một cấu hình: JDK HttpClient `BodyHandlers.ofString()` và Spring WebClient codec là hai pipeline khác nhau; một HTTP client có thể tự decompress gzip, hoặc để application tự decode. Vì vậy bước đầu khi điều tra là xác định **bytes được đếm trước hay sau giải nén**, và body handler/codec nào thật sự được gọi.

### 2.1. Sáu đại lượng dễ bị lẫn

| Đại lượng | Ví dụ | Sai lầm thường gặp |
| --- | --- | --- |
| Transfer bytes | Số bytes trên HTTP transport, có framing | Nhầm với `Content-Length` hoặc JSON size |
| Encoded representation bytes | Gzip file 52 KB | Giả định đây là bộ nhớ sau giải nén |
| Decoded bytes | JSON UTF-8 100 MB sau gzip | Không giới hạn vì wire nhỏ |
| Codec aggregation | Bytes/DataBuffers hoặc object cần gom | Tăng cap lên hàng GB để decode một field |
| Character/code point count | Một chuỗi Unicode sau UTF-8 decode | Nhầm byte count và Java String length |
| Deserialized object graph | DTO, collections, indexes, temporary strings | Cho rằng 100 MB JSON chỉ tốn 100 MB heap |

Đặc biệt, `Content-Length` mô tả kích thước **message content representation** tương ứng ở tầng HTTP, có thể là **compressed content** nếu `Content-Encoding: gzip`. Nó không công bố kích thước sau giải nén. Khi HTTP/1.1 chunked hoặc HTTP/2 được dùng, có thể không có header kích thước đầy đủ hữu ích.

### 2.2. Tự động giải nén làm thay đổi điểm quan sát

```text
Client A: nhận raw gzip 50 KB -> application tự decompress
Client B: HTTP transport tự decompress -> app nhìn body 100 MB
Client C: proxy decompress rồi gửi plain JSON -> app nhận 100 MB wire
```

Ba cấu hình có thể cùng trả một DTO, nhưng counters và vị trí limit không giống nhau. Không đặt tên metric `response.bytes` rồi không định nghĩa nó đo **encoded** hay **decoded**.

### 2.3. Multipart, stream và nhiều responses đồng thời

Kích thước bộ nhớ xấp xỉ không chỉ phụ thuộc một response:

\[
M_{\text{peak}}\approx
N_{\text{concurrent}}\times
(M_{\text{buffers}}+M_{\text{decoder}}+M_{\text{objects}}) + M_{\text{baseline}}
\]

Đây là phép ước lượng để nhận thức capacity, không phải công thức dự báo chính xác. Off-heap Netty direct buffers, GC allocation bursts, TLS buffers và downstream queues có thể làm RSS tăng thêm. Concurrency cap và streaming ownership quan trọng không kém body size limit.

## 3. Thiết kế ngân sách kích thước nhiều tầng

### 3.1. Ví dụ chính sách cho một API JSON

Giả sử Catalog API có hợp đồng trang kết quả tối đa vài nghìn items:

| Boundary | Budget ví dụ | Enforcement |
| --- | ---: | --- |
| Response header | 16 KiB tổng header | HTTP parser/proxy/client limit |
| Encoded body (wire content) | 2 MiB | Transport-level count hoặc trusted proxy |
| Decoded/decompressed body | 16 MiB | Counter **sau mọi content decoder** |
| Codec aggregate in-memory | 2 MiB per value/aggregate | Spring codec config theo endpoint |
| JSON string token | 64 KiB | Parser stream constraints |
| Nesting depth | 64 levels | Parser constraints |
| Items per page | 2.000 | Schema/business validation |
| Concurrent downloads | 8 per instance | Bulkhead |
| Total logical deadline | 10 giây | End-to-end deadline/cancellation |

Tất cả con số ở trên **minh họa**, không phải giá trị chuẩn. Nếu decode cả response 16 MiB vào một `Mono<List<ItemDto>>`, codec 2 MiB có thể chặn trước khi business parser nhận dữ liệu; nếu cần 16 MiB aggregate, phải tăng cap **có kiểm soát và tính memory concurrency**, hoặc đổi sang trang nhỏ/streaming.

### 3.2. Quy tắc áp limit

1. **Header precheck:** nếu `Content-Length` hợp lệ và vượt encoded budget, reject sớm.
2. **Streaming encoded count:** đếm bytes thực tế, kể cả thiếu/sai `Content-Length`.
3. **Decompression count:** đếm bytes **sau** gzip/deflate/br decoder, dừng khi vượt decoded budget.
4. **Codec aggregate cap:** hạn chế buffering theo giá trị/response phù hợp pipeline.
5. **Schema/decoder limits:** giới hạn nesting, string lengths, arrays, total fields/items.
6. **Concurrency/time/disk budgets:** tổng nguồn lực cho N requests đồng thời và stream lifetime.

Không dùng duy nhất một số `maxResponseSize` chung mà không định nghĩa nó áp ở đâu.

### 3.3. Phải giới hạn trước cả khi biết Content-Length

Phản mẫu:

```java
if (response.headers().firstValue("Content-Length")
        .map(Long::parseLong).orElse(0L) <= maxBytes) {
    return response.body(); // Không giới hạn bytes thực đọc.
}
```

Response không có header sẽ được mặc định bằng 0 và có thể dài vô hạn. `Content-Length` còn có thể sai, bị proxy thay đổi, hoặc header body thuộc compressed representation. Header là **gợi ý để fail-fast**, không phải bằng chứng body an toàn.

### 3.4. Expansion ratio không thay absolute decoded limit

Ví dụ:

```text
encoded bytes  = 50 KB
decoded bytes  = 100 MB
ratio          ~= 2000:1
```

Một guardrail ratio như `decodedBytes > 100 * encodedBytes` có thể giúp phát hiện anomalies, nhưng không đủ:

- Chỉ 1 byte encoded có thể gây denominator gần 0.
- Một payload hợp pháp có thể nén rất tốt.
- Payload 100 MB encoded, 500 MB decoded chỉ ratio 5:1 mà vẫn nguy hiểm.
- Streaming chưa biết encoded total khi decoder đang nhận.

**Cần hard decoded byte cap** ngay cả khi đã có ratio cap. Với nested archive, đặt cả **độ sâu**, **số entries** và **tổng decoded bytes cộng dồn**.

### 3.5. Budget phải gắn với operation class

Một endpoint kiểm tra status có thể giới hạn 64 KiB, còn export file hợp pháp có thể lên tới 500 MiB nhưng **stream thẳng vào storage với disk quota**, không aggregate trên heap. Không tăng global codec cap 512 MiB chỉ vì một endpoint tải file; điều này làm mọi endpoint khác có khả năng giữ buffers lớn hơn.

## 4. Header và giao thức: biết trước kích thước không đồng nghĩa được tin

### 4.1. `Content-Length`

```http
HTTP/1.1 200 OK
Content-Length: 1048576
Content-Type: application/json
```

Nếu endpoint chỉ cho phép 128 KiB encoded, có thể từ chối ngay khi đọc headers. Nhưng vẫn phải kiểm bytes thực tế sau đó. Không tin một giá trị âm, overflow, malformed hoặc duplicate conflicting headers; HTTP parser chuẩn thường reject invalid framing, nhưng application không nên tự parse nhập nhằng.

### 4.2. HTTP/1.1 `Transfer-Encoding: chunked`

```http
HTTP/1.1 200 OK
Transfer-Encoding: chunked
Content-Type: application/json
```

Không có tổng kích thước body được công bố trước. Mỗi chunk có thể nhỏ nhưng tổng vô hạn. Bộ đếm phải cộng **bytes nội dung** thực nhận qua toàn response (và decoded bytes nếu nén), dùng `long`, không chỉ giới hạn kích thước **mỗi chunk**.

### 4.3. HTTP/2 và HTTP/3

Framing là DATA frames và flow control, không phải chunked encoding của HTTP/1.1. Một HTTP/2 stream có thể tiếp tục truyền dữ liệu nhiều phút. Giới hạn phải theo **HTTP message/stream lifetime** và kết hợp backpressure, connection/stream concurrency, deadline và cancellation.

### 4.4. Content-Type không đảm bảo body an toàn

Một server có thể khai `application/json` nhưng gửi HTML, binary hoặc JSON cực sâu. Codec phải chọn dựa trên expected contract; kiểm MIME type và schema, không “best effort parse” vào bất kỳ object graph nào. Với một endpoint chỉ mong `application/problem+json` cho lỗi, cũng cần error-body budget; error page hàng chục MB không được bypass vì HTTP status là 500.

### 4.5. Status code 413 và local oversized body

`413 Content Too Large` là một response HTTP do server/proxy phát khi **request body mà client gửi** vượt giới hạn của họ. Nếu HTTP client tải **response** 10 MiB nhưng application chỉ cho 1 MiB, client có thể tự thất bại với exception hoặc domain error `REMOTE_RESPONSE_TOO_LARGE` mà không có HTTP 413 từ upstream.

**Không dựng một metric `provider.status=413` cho sự kiện local đã tự dừng tải response.** Nếu caller là REST API của bạn, có thể ánh xạ lỗi phù hợp contract, nhưng phải phân biệt local outbound capacity failure và inbound request-body violation trong logs/traces.

### 4.6. Error body cũng phải giới hạn

Một HTTP 500 có thể trả HTML stack trace 100 MB do reverse proxy. Code hay gặp:

```java
if (status >= 400) {
    String error = readEntireBodyAsString();
    throw new ProviderError(error);
}
```

Với error paths, thường chỉ cần status, safe headers, một bounded prefix và parse Problem Details **trong limit**. Không giữ/log toàn error body, không đánh dấu remote error JSON hợp lệ nếu đã cắt giữa chừng.

## 5. Gzip/deflate/br, nested archive và decompression bombs

### 5.1. `Content-Encoding` là tầng representation

```http
Content-Type: application/json
Content-Encoding: gzip
Content-Length: 52000
```

Ứng dụng có thể yêu cầu gzip qua `Accept-Encoding`. Một số clients tự xử lý nén/giải nén, một số cần cấu hình rõ; `br`/`zstd` không được giả định có hỗ trợ giống nhau giữa JDK, OkHttp, Apache HC5 và Reactor Netty. Khi đổi backend, cần test lại auto-decompression và point of measurement.

### 5.2. Gzip bomb

Một chuỗi cực nhiều ký tự lặp lại nén rất tốt:

```text
wire body ~ 10 KiB
gzip decoded body ~ 10 MiB
decoded JSON object graph ~ tens of MiB
```

Đối tượng tấn công không nhất thiết cần gửi file 1 GB. Chỉ cần nén payload có khả năng nở lớn, khiến HTTP client vượt codec cap, cấp phát quá mức hoặc OOM. Đừng giải nén vào `ByteArrayOutputStream` không có limit rồi mới kiểm `decoded.length` — quá muộn.

### 5.3. Thứ tự đúng

```text
encoded stream:
  count raw bytes (bounded)
    -> decompressor
      -> count decoded bytes (bounded)
        -> parser with token/nesting constraints
          -> bounded model/processing
```

Nếu client tự giải nén **trước khi application nhìn body**, wrapper quanh InputStream được trả có thể chỉ đếm decoded bytes. Để đo raw wire bytes chính xác, cần hook ở transport/proxy trước content decoder. Không ghi nhận inferred compressed bytes từ `Content-Length` là số wire bytes thực tế của mọi connection.

### 5.4. Nested ZIP/tar/archive khác gzip Content-Encoding

Một HTTP body có thể là một ZIP file; sau download, application tự unzip 100.000 entries. HTTP codec limit chỉ bảo vệ phần ZIP compressed trên wire, **không** bảo vệ việc extract file entries. Khi xử lý archive, giới hạn:

- Tổng size của tất cả extracted entries.
- Size từng entry.
- Số entries.
- Độ sâu nested archives.
- Expansion ratio và maximum runtime.
- Disk quota, paths và quyền ghi (zip slip, symlinks, traversal).
- Concurrency và cleanup khi lỗi.

Một compressed response body có thể chứa thêm compressed archive; ngân sách decoded bytes phải tính đúng theo từng lớp.

### 5.5. “Giải nén hai lần” cũng là lỗi

Nếu HTTP client đã tự decompress gzip rồi bỏ `Content-Encoding` hoặc sửa headers theo behavior của thư viện, application không được vô điều kiện tạo thêm `GZIPInputStream` trên body. Nó sẽ lỗi `Not in GZIP format`, hoặc double decode dữ liệu theo contract sai. Test:

1. Gzip response với auto-decompress bật.
2. Gzip response với auto-decompress tắt.
3. `Content-Encoding` không được hỗ trợ.
4. Corrupt gzip/truncated gzip.
5. Header nói gzip nhưng body không phải gzip.

**Đừng tự viết gzip parser** nếu thư viện cung cấp decoder đáng tin; cần đặt giới hạn đúng **sau** decoder.

## 6. Spring WebClient: vì sao gặp DataBufferLimitException?

### 6.1. Codec aggregation là điểm kích hoạt phổ biến

Spring WebFlux/WebClient có bộ giới hạn số bytes có thể buffer trong quá trình codec cần gom dữ liệu. Khi vượt, thường thấy exception:

```text
org.springframework.core.io.buffer.DataBufferLimitException:
Exceeded limit on max bytes to buffer
```

Giới hạn mặc định từng được Spring WebFlux đặt ở **256 KiB** cho nhiều codec buffering scenarios; giá trị và hành vi cụ thể phụ thuộc Spring version/configuration. Đây **không phải hard cap cho mọi bytes trên network, mọi ObjectDecoder và mọi streaming pipeline**.

Nó có thể xuất hiện khi:

- `bodyToMono(String.class)`, `bodyToMono(byte[].class)` hoặc DTO decoder cần aggregate.
- `DataBufferUtils.join(...)` gom buffers.
- Một JSON value/object/array được codec gom theo thiết kế.
- Một response error body bị `retrieve()` xử lý theo default error mapping, tùy version.
- Codec multipart/form handling cần buffer các phần.

### 6.2. Phân biệt 3 loại limit

| Limit | Cái gì bị giới hạn? | Có chặn decompression bomb không? |
| --- | --- | --- |
| HTTP parser headers/chunks | Headers, framing hoặc chunk size riêng | Không đủ |
| WebFlux codec `maxInMemorySize` | Bytes cần aggregate theo codec | Có thể chặn một aggregate lớn, **không** bảo vệ mọi streaming/chunk flows |
| Explicit decoded byte counter | Tổng decoded bytes trên stream của operation | Có nếu được đặt **sau** content decoding |

**Đừng coi tăng codec cap lên 50 MB là cách sửa mặc định.** Nó cho phép một caller giữ nhiều dữ liệu hơn trong heap; khi có concurrency, memory pressure có thể nhân lên.

### 6.3. Cấu hình theo từng WebClient

```java
import org.springframework.web.reactive.function.client.WebClient;

WebClient catalogClient = WebClient.builder()
        .baseUrl("https://catalog.partner.example")
        .codecs(configurer ->
                configurer.defaultCodecs()
                        .maxInMemorySize(512 * 1024))
        .build();
```

Ví dụ đặt khoảng **512 KiB** cho các trường hợp codec aggregation mà cấu hình này chi phối. Nó không giới hạn tổng bytes của một `Flux<DataBuffer>` được consume streaming, không phải disk quota, không phải parsed object-count cap.

Nếu ứng dụng có nhiều providers/endpoints, nên tách client/policy: client JSON nhỏ với cap thấp; client media/download dùng streaming và size quota. Tránh một global cap rất lớn cho mọi WebClient.

### 6.4. Spring Boot property

Ở Spring Boot 3.x có cấu hình chung được sử dụng phổ biến:

```yaml
spring:
  codec:
    max-in-memory-size: 512KB
```

Đây là setting cho **codec configuration trong phạm vi auto-configuration hỗ trợ**; một WebClient tự `WebClient.builder()` bên ngoài Boot customizers có thể không nhận cấu hình bạn nghĩ. Với WebClient được dựng qua auto-configured `WebClient.Builder`, verify effective config và test tại runtime. Không dựa duy nhất vào tên property để suy mọi transport, server và custom codec đã được giới hạn.

### 6.5. Aggregation không phải requirement của mọi response

```java
// Convenience API; thường cần aggregate toàn JSON representation.
Mono<CatalogDto> dto = catalogClient.get()
        .uri("/v1/catalog/export")
        .retrieve()
        .bodyToMono(CatalogDto.class);
```

Với API trả một JSON object duy nhất rất lớn, body-to-Mono có thể tiêu tốn nhiều memory; đổi sang `Flux<CatalogDto>` không tự bảo đảm parse được **một object khổng lồ** theo dòng. Muốn streaming hữu ích, server cần hỗ trợ schema/format như NDJSON, SSE, array streaming với decoder phù hợp hoặc pagination. Hiểu **đơn vị token/value** mà codec buffer là thiết yếu.

### 6.6. DataBufferLimitException không luôn là HTTP 413

Nếu WebClient đọc response 200 và codec limit bị vượt:

```text
HTTP status received: 200
local decoding/aggregation: DataBufferLimitException
business outcome: REMOTE_RESPONSE_TOO_LARGE / CODEC_LIMIT_EXCEEDED
```

Caller có thể nhận exception thay vì DTO. Đừng xử lý bằng `onErrorReturn(new CatalogDto())` rồi coi đồng bộ đã hoàn tất; nếu data bị bỏ sót, job cần FAILED/DEFERRED/PARTIAL theo domain contract.

## 7. Phát hiện memory spike sau decode chứ không chỉ ở codec

### 7.1. JSON object graph có thể lớn hơn raw JSON

Một JSON array 8 MiB có thể tạo:

- Arrays/lists/maps/DTO instances.
- Java Strings và char/byte arrays.
- Jackson intermediate buffers/tokens.
- DTO copies trong validation và mapping.
- Caches/indexes, boxed primitives và metadata.

Memory peak còn phụ thuộc số concurrent calls và GC lifetime. `maxInMemorySize=16MB` không hứa heap chỉ tiêu thụ tối đa 16 MB.

### 7.2. JSON nesting, string length và collection counts

Sử dụng Jackson stream read constraints khi version hỗ trợ (Jackson Core 2.15+ có `StreamReadConstraints`):

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadConstraints;
import com.fasterxml.jackson.databind.ObjectMapper;

StreamReadConstraints constraints =
        StreamReadConstraints.builder()
                .maxNestingDepth(64)
                .maxStringLength(64 * 1024)
                .maxNumberLength(128)
                .build();

JsonFactory factory = JsonFactory.builder()
        .streamReadConstraints(constraints)
        .build();

ObjectMapper mapper = new ObjectMapper(factory);
```

**Chú ý scope:** cần bảo đảm ObjectMapper/JsonFactory này được **thực sự dùng bởi codec** của WebClient/RestClient (hoặc parser stream riêng), không chỉ tạo một instance rồi không inject. Giới hạn token không thay total decoded bytes, total array elements hoặc business object count; một array chứa hàng triệu objects nhỏ vẫn cần guardrail tổng.

### 7.3. XML, protobuf, CSV và các parser khác

- XML: giới hạn entity expansion, external entities/XXE, nesting, document size, parser resource; dùng secure processing.
- Protobuf: message size, recursion limit và stream framing.
- CSV: row count, field length, columns count, encoding và streaming parser.
- NDJSON: mỗi line bounded + tổng stream bytes/records/time.
- Multipart: per-part và total quotas.

Không áp JSON parser constraint rồi tuyên bố mọi content types đã an toàn.

### 7.4. Đếm records sau decode

```text
decoded bytes <= 16 MiB
record count <= 2,000
individual field length <= 64 KiB
nested depth <= 64
deadline <= 10s
```

Các limit bảo vệ những chiều khác nhau. Ví dụ 100.000 JSON records siêu nhỏ có thể dưới 16 MiB nhưng vượt giới hạn business để tránh DB flood; ngược lại một single huge string có thể vượt string cap dù tổng bytes còn dưới max.

## 8. Spring WebClient: streaming body và trách nhiệm giải phóng DataBuffer

### 8.1. `Flux<DataBuffer>` không tự là hard size limit

```java
Flux<DataBuffer> data = client.get()
        .uri("/v1/exports/latest")
        .retrieve()
        .bodyToFlux(DataBuffer.class);
```

Đoạn trên chỉ biểu diễn stream chunks/buffers. Nó không tự áp quota tổng body. Cũng không nên biến nó thành:

```java
return data.collectList(); // Giữ tất cả DataBuffer trong RAM.
```

Với Netty pooled buffers, việc retain/aggregate mà không release còn có nguy cơ direct memory leak. Cần pipeline có **per-subscription byte counter**, giới hạn concurrency, giải phóng buffers và downstream consumer tuân backpressure.

### 8.2. Một Flux bytes đã giới hạn sau transport decoding

```java
import java.util.concurrent.atomic.AtomicLong;
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Flux;

public final class BoundedReactiveBody {
    public static Flux<byte[]> download(
            WebClient client, long maxDecodedBytes) {
        return limit(client.get()
                .uri("/v1/exports/latest")
                .retrieve()
                .bodyToFlux(DataBuffer.class), maxDecodedBytes);
    }

    public static Flux<byte[]> limit(
            Flux<DataBuffer> source, long maxDecodedBytes) {
        if (maxDecodedBytes < 0) {
            return Flux.error(new IllegalArgumentException(
                    "maxDecodedBytes must be nonnegative"));
        }

        return Flux.defer(() -> {
            AtomicLong consumed = new AtomicLong();
            return source.<byte[]>handle((buffer, sink) -> {
                        try {
                            int n = buffer.readableByteCount();
                            long current = consumed.get();
                            if (n > maxDecodedBytes - current) {
                                sink.error(new BodySizeExceededException(
                                        "Decoded response exceeds limit"));
                                return;
                            }
                            byte[] chunk = new byte[n];
                            buffer.read(chunk);
                            consumed.addAndGet(n);
                            sink.next(chunk);
                        } finally {
                            DataBufferUtils.release(buffer);
                        }
                    })
                    .doOnDiscard(DataBuffer.class,
                            DataBufferUtils::release);
        });
    }
}

class BodySizeExceededException extends RuntimeException {
    public BodySizeExceededException(String message) {
        super(message);
    }
}
```

**Phạm vi ví dụ:**

- `Flux.defer` tạo bộ đếm **riêng cho mỗi subscription**; không dùng shared `AtomicLong` giữa các requests.
- `DataBufferUtils.release` trong `finally` giải phóng buffer đã consume ở nhánh bình thường và lỗi. `doOnDiscard` xử lý buffers bị discard bởi các operators hỗ trợ discard semantics; không bảo đảm cứu mọi buffer leak trong mọi custom operators.
- Một chunk `byte[]` vẫn cấp phát trên heap; dùng cho payload có chunk size hữu hạn và consumer xử lý từng chunk. Với file rất lớn, ưu tiên streaming write API/path có ownership rõ thay vì tạo nhiều copies.
- Counter đo bytes **mà `DataBuffer` trình cho application**. Nếu Reactor Netty được cấu hình auto-decompress trước khi trả DataBuffer, đó là decoded representation bytes; nếu không, đó là encoded bytes. **Không khẳng định always decoded** mà không test connector config.
- Nếu upstream chặn hoặc cancel, subscription phải release network resources. Test under slow-body, error và cancellation.
- Nếu server trả HTTP error, `retrieve()` xử lý status theo Spring semantics; error body cũng cần limit. Bài đưa ví dụ response status-aware phía dưới.

Với downloaded file, áp thêm **disk quota** và thời hạn hoàn tất. Không gọi `collectList()`/`reduce(ByteArrayOutputStream)` rồi coi đây là streaming hữu hạn; đó là aggregation vào heap.

### 8.3. Limit ở đúng giai đoạn: trước hay sau decompression?

```text
Netty raw compressed bytes -> decompressor -> DataBuffers -> counter
                           ^
                      raw budget
                                           ^
                                      decoded budget
```

Muốn có cả hai quotas, cần instrumentation/hook riêng ở raw channel/HTTP codec hoặc egress proxy có giới hạn compressed bytes, và counter decoded trước parser. Nếu middleware decompress trước khi app nhận body, một WebClient `ExchangeFilterFunction` chỉ nhìn `ClientResponse`/decoded body chưa chắc đo raw wire bytes. **Không ghi lại Content-Length như một phép đo actual raw bytes**.

### 8.4. Aggregate một DTO có giới hạn

```java
WebClient tinyJsonClient = WebClient.builder()
        .baseUrl("https://inventory.partner.example")
        .codecs(c -> c.defaultCodecs()
                .maxInMemorySize(256 * 1024))
        .build();

Mono<ItemDto> item = tinyJsonClient.get()
        .uri("/v1/items/{id}", "item-42")
        .retrieve()
        .bodyToMono(ItemDto.class);
```

Một DTO nhỏ và có schema ổn định phù hợp với `bodyToMono`. Nếu endpoint có thể trả danh sách nhiều MB, chuyển sang pagination hoặc format streamable thay vì tăng cap toàn cục. Dù codec cap có hiệu lực, vẫn cần max nesting/string limits và dữ liệu business validation.

### 8.5. `exchangeToFlux` cho chính sách response status riêng

```java
Flux<byte[]> result = client.get()
        .uri("/v1/exports/latest")
        .exchangeToFlux(response -> {
            if (response.statusCode().is2xxSuccessful()) {
                return BoundedReactiveBody.limit(
                        response.bodyToFlux(DataBuffer.class),
                        16L * 1024 * 1024);
            }
            return Flux.error(new IllegalStateException(
                    "Provider HTTP status "
                            + response.statusCode().value()));
        });
```

Ví dụ dùng lại `BoundedReactiveBody.limit` ở mục 8.2, nhờ đó bộ đếm, release và quota nhất quán. Trong production, thay `IllegalStateException` bằng typed provider error và metric phù hợp; mục tiêu ở đây là không tự aggregate error body. `exchangeToFlux` có contract release body khi publisher trả về hoàn tất theo Spring API. Với custom raw response, vẫn cần kiểm ownership/discard/cancel và error-body semantics trên version đang dùng.

### 8.6. Đừng đồng nhất DataBufferLimitException và OOM

- `DataBufferLimitException`: Spring codec/storage guardrail chủ động ngăn aggregate lớn hơn cấu hình.
- `OutOfMemoryError: Java heap space`: heap không đáp ứng allocations/retained data.
- `OutOfMemoryError: Direct buffer memory` hoặc Netty native memory errors: off-heap/direct memory pressure.
- Container `OOMKilled`: tổng resident memory vượt giới hạn cgroup/OS; JVM có thể không kịp ghi OOME.

Tăng codec cap có thể làm `DataBufferLimitException` biến mất nhưng làm OOM/GC tệ hơn. Đây không phải cải thiện thực sự nếu business SLO và resource headroom xấu đi.

## 9. JDK HttpClient: không để BodyHandler aggregate vô hạn

### 9.1. Các BodyHandlers có đặc tính khác nhau

| Handler | Đặc tính | Nguy cơ |
| --- | --- | --- |
| `BodyHandlers.ofString()` | Chuyển response thành String | Tích lũy body, charset decode/copy trên heap |
| `BodyHandlers.ofByteArray()` | Aggregate bytes trong heap | Body vô hạn làm heap pressure/OOM |
| `BodyHandlers.ofInputStream()` | Future trả stream để application đọc | Caller phải consume/close và giới hạn tổng |
| `BodyHandlers.ofFile(path)` | Ghi trực tiếp vào file | Disk quota, cleanup và exposure nếu lưu nhầm |
| `BodyHandlers.discarding()` | Không giữ body cho business | Vẫn cần transport/time budgets, không dùng cho data cần xử lý |
| Custom `BodySubscriber` | Có thể enforce bounds/streaming theo API | Phức tạp, cần test backpressure/cancel/release |

`HttpResponse<InputStream>` có thể có response headers trước khi toàn bộ stream được đọc xong. **Method `send` trả về không đồng nghĩa body đã được tiêu thụ hết** với `ofInputStream()`. Không tính full-body latency từ thời gian đến khi nhận response object.

### 9.2. Đọc với giới hạn byte thực tế

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;

public final class BoundedBodyReader {
    public static byte[] readAtMost(
            InputStream input, long maxBytes)
            throws IOException {
        if (maxBytes < 0 || maxBytes > Integer.MAX_VALUE) {
            throw new IllegalArgumentException(
                    "In-memory buffer limit out of range");
        }
        try (ByteArrayOutputStream out =
                new ByteArrayOutputStream()) {
            byte[] chunk = new byte[8192];
            long used = 0;
            int n;
            while ((n = input.read(chunk)) != -1) {
                if (n > maxBytes - used) {
                    throw new BodySizeExceededIOException(
                            "Decoded body exceeds configured budget");
                }
                out.write(chunk, 0, n);
                used += n;
            }
            return out.toByteArray();
        }
    }
}

class BodySizeExceededIOException extends IOException {
    public BodySizeExceededIOException(String message) {
        super(message);
    }
}
```

**Lưu ý:** Ví dụ này aggregate **hữu hạn** trên heap (và có thể copy thêm khi `toByteArray()`). Chỉ dùng khi budget nhỏ; với 500 MiB downloads, không đặt `maxBytes=500_000_000` và trả `byte[]`, mà stream ra file/object storage có quota. Dùng phép so `n > maxBytes - used` để tránh integer overflow; `used` được quản lý bằng `long`.

### 9.3. Gắn bounded reader vào JDK client

```java
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.URI;
import java.time.Duration;
import java.io.InputStream;

HttpClient http = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NEVER)
        .connectTimeout(Duration.ofSeconds(2))
        .build();

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://catalog.partner.example/v1/items"))
        .timeout(Duration.ofSeconds(5))
        .header("Accept", "application/json")
        .GET()
        .build();

HttpResponse<InputStream> response = http.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = response.body()) {
    if (response.statusCode() != 200) {
        // Không aggregate error body không giới hạn.
        throw new IllegalStateException(
                "Unexpected HTTP status " + response.statusCode());
    }
    byte[] bytes = BoundedBodyReader.readAtMost(
            body, 2L * 1024 * 1024);
    // Decode/validate bounded JSON here.
}
```

Ví dụ đơn giản không tự xử lý `Content-Encoding: gzip`; nếu server trả gzip raw, cần decoder có bounded decompressed bytes theo mục 10 và xác minh HTTP client có tự giải nén hay không. Timeout của request và connect khác nhau; với streaming body, phải thiết kế **overall deadline** cho toàn quá trình consume, tránh suy `request.timeout` tự bảo vệ một consumer giữ InputStream mở nhiều phút.

### 9.4. HTTP 200 không bảo đảm body hoàn tất

Một server có thể gửi headers `200` rồi body bị cắt giữa chừng, gzip checksum sai hoặc stream timeout. Business status phải chỉ SUCCESS **sau khi body đã được đọc/validate/persist đầy đủ**, không ngay khi `response.statusCode()==200`.

### 9.5. Khi BodyHandler ghi thẳng file

`BodyHandlers.ofFile` giảm việc aggregate toàn payload trên heap nhưng không tự chặn file vô hạn. Nếu cần quota/hard disk reservation, viết custom bounded stream/file writer với temp file và atomic commit sau khi body hoàn tất. Đừng cho file chưa hoàn thành xuất hiện như downloaded artifact chính thức.

## 10. Hai lớp đếm bytes với gzip: ví dụ Java độc lập

### 10.1. InputStream giới hạn bytes trước decoder

```java
import java.io.FilterInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.util.Objects;

public final class StrictLimitedInputStream extends FilterInputStream {
    private final long maxBytes;
    private long used;

    public StrictLimitedInputStream(InputStream input, long maxBytes) {
        super(Objects.requireNonNull(input));
        if (maxBytes < 0) {
            throw new IllegalArgumentException("maxBytes");
        }
        this.maxBytes = maxBytes;
    }

    @Override
    public int read() throws IOException {
        int value = in.read();
        if (value == -1) {
            return -1;
        }
        if (used >= maxBytes) {
            throw new BodySizeExceededIOException(
                    "Input stream byte limit exceeded");
        }
        used++;
        return value;
    }

    @Override
    public int read(byte[] b, int off, int len) throws IOException {
        Objects.checkFromIndexSize(off, len, b.length);
        if (len == 0) {
            return 0;
        }
        long remaining = maxBytes - used;
        int maxRead = remaining >= len
                ? len
                : (int) remaining + 1; // Extra byte detects overflow.
        int n = in.read(b, off, maxRead);
        if (n <= 0) {
            return n;
        }
        if (n > remaining) {
            throw new BodySizeExceededIOException(
                    "Input stream byte limit exceeded");
        }
        used += n;
        return n;
    }

    @Override
    public long skip(long n) throws IOException {
        if (n <= 0) {
            return 0;
        }
        byte[] discard = new byte[8192];
        long skipped = 0;
        while (skipped < n) {
            int wanted = (int) Math.min(
                    (long) discard.length, n - skipped);
            int count = read(discard, 0, wanted);
            if (count == -1) {
                break;
            }
            skipped += count;
        }
        return skipped;
    }

    public long consumedBytes() {
        return used;
    }
}
```

`FilterInputStream` wrapper có responsibility đóng stream nguồn khi wrapper bị đóng (theo `FilterInputStream.close`). Nếu mở thêm `GZIPInputStream`, đóng outermost stream trong try-with-resources. Override `skip` dùng chính `read` có quota thay vì `in.skip` trực tiếp để không cho caller bỏ qua budget một cách vô ý. Wrapper chỉ đọc tối đa một byte vượt budget để phát hiện vi phạm, không tự download body lớn trước khi reject.

**Giới hạn implementation:** Dùng `InputStream` có thể block vô thời hạn nếu transport không có read/overall deadline. Chương trình phải đặt deadline/cancellation, không chỉ quota bytes. Nếu decoder giữ buffered read-ahead, metric `consumedBytes()` là bytes nguồn được decoder đọc tại thời điểm đó, không nhất thiết mọi transport bytes đã nhận trong kernel.

### 10.2. Áp encoded và decoded cap riêng

```java
import java.io.InputStream;
import java.util.zip.GZIPInputStream;

static byte[] decodeGzipWithBudgets(
        InputStream rawEncoded,
        long encodedMax,
        long decodedMax) throws java.io.IOException {
    try (StrictLimitedInputStream encoded =
                 new StrictLimitedInputStream(
                         rawEncoded, encodedMax);
         GZIPInputStream inflated = new GZIPInputStream(encoded)) {
        return BoundedBodyReader.readAtMost(
                inflated, decodedMax);
    }
}
```

Đây là hai quotas tách biệt:

1. `StrictLimitedInputStream` giới hạn **encoded bytes** mà gzip reader lấy từ nguồn.
2. `BoundedBodyReader` giới hạn **decoded bytes** trước khi cấp phát tiếp.

`GZIPInputStream` có thể đọc ahead, nên sẽ có khác biệt nhỏ giữa metric raw bytes đã đọc và bytes đã inflate tại một thời điểm. Bài không bao gồm ratio guardrail hoặc max compression member count; có thể thêm nếu threat model yêu cầu.

### 10.3. Chọn decoder theo Content-Encoding được cho phép

Không chấp nhận arbitrary `Content-Encoding` rồi cố xử lý tùy ý:

```text
Content-Encoding: identity -> count as decoded bytes
Content-Encoding: gzip     -> gzip decoder + decoded cap
Content-Encoding: br       -> only if installed/supported
Content-Encoding: deflate  -> verify standards/client behavior
Content-Encoding: unknown  -> reject or handle per explicit contract
```

Nếu nhiều encodings xếp tầng, phải xử lý thứ tự ngược với chiều áp nén và giới hạn **sau mỗi stage** hoặc cuối pipeline; nested encodings có thể tăng CPU/memory. Không cố giải mã payload bằng cách thử hàng chục algorithms tự động trên data không đáng tin.

### 10.4. Encoded cap không thể suy từ decoded cap

Một response không nén 20 MB sẽ vi phạm cả hai cap 2 MB encoded/16 MB decoded; một gzip 10 KB giải nén 100 MB sẽ chỉ vi phạm decoded cap. Nếu transport đã decompress trước khi trao stream, wrapper encoded ở application chỉ đang đo decoded bytes: đặt tên meter và cấu hình đúng để không có cảm giác được bảo vệ ở cả hai tầng.

## 11. Spring RestClient/RestTemplate: ưu tiên response stream có giới hạn

### 11.1. DTO/byte[] convenience có thể aggregate

```java
byte[] body = restClient.get()
        .uri("/v1/large-export")
        .retrieve()
        .body(byte[].class);
```

Với body lớn, đoạn này có thể aggregate toàn bộ response vào heap. Tùy request factory, decompression/interceptors/error handler có thể buffer thêm. RestClient là facade; cần test đúng underlying JDK/Apache HC5 request factory.

### 11.2. `exchange` và xử lý body trong callback

```java
import java.io.InputStream;
import org.springframework.web.client.RestClient;

byte[] bounded = restClient.get()
        .uri("/v1/items")
        .exchange((request, response) -> {
            if (response.getStatusCode().value() != 200) {
                throw new IllegalStateException(
                        "Unexpected provider HTTP status "
                        + response.getStatusCode().value());
            }
            try (InputStream input = response.getBody()) {
                return BoundedBodyReader.readAtMost(
                        input, 512L * 1024);
            }
        });
```

Tất cả nội dung cần xử lý trong scope callback, khi response còn mở; không trả `InputStream` cho code ngoài callback rồi dùng sau khi response lifecycle đã kết thúc. `exchange` bỏ qua một số default status handler behavior của `retrieve`, nên phải có error mapping theo contract. Nếu HTTP factory tự decompress, hãy xác định bytes nhận bởi `response.getBody()` là encoded hay decoded.

### 11.3. Response size check trong interceptor

Một interceptor có thể xem headers, nhưng **không tự biến `Content-Length` thành bảo vệ tuyệt đối**. Để enforce body quota, phải wrap stream hoặc dùng request factory/decompressor phù hợp, giữ cleanup đúng. Nếu logging interceptor đọc toàn bộ body bằng `copyToByteArray` để log, đó có thể là nguồn OOM độc lập ngay cả khi business code stream.

### 11.4. Apache HttpClient 5: compressed entity và response lifecycle

Apache HC5 có support content compression theo client configuration; backend/version có thể giải nén response trước khi application đọc entity stream. `EntityUtils.toByteArray` và `EntityUtils.toString` tiện cho response nhỏ nhưng **không nên dùng với body untrusted lớn** nếu chưa có bounded stream/size handling.

```java
try (var response = apacheClient.execute(
        new org.apache.hc.client5.http.classic.methods.HttpGet(url))) {
    if (response.getEntity() == null) {
        throw new IllegalStateException("Empty response");
    }
    try (InputStream input =
                 response.getEntity().getContent()) {
        byte[] safeBytes =
                BoundedBodyReader.readAtMost(input, 1024 * 1024);
        // Validate Content-Type/schema, then parse.
    }
}
```

Đoạn dùng classic response trực tiếp để minh họa stream ownership; trong HC5, ưu tiên response-handler pattern được API khuyến cáo khi nó bảo đảm resource release. Không thay manager/client lifecycle bằng một client mới mỗi call. Vì content decoding có thể đã được áp trước `getContent()`, encoded cap cần hook ở lớp thấp hơn nếu phải enforce riêng.

## 12. OkHttp: byteStream, transparent gzip và response.close()

### 12.1. `body.string()` không phải streaming guardrail

```java
try (okhttp3.Response response =
        client.newCall(request).execute()) {
    String text = response.body().string();
}
```

`string()` và `bytes()` có thể materialize body đầy đủ (OkHttp có thể kiểm một số giới hạn/length theo implementation, nhưng **không phải business size cap tùy endpoint**). Với untrusted size, dùng `byteStream()`/`source()` kết hợp bounded reading/streaming.

### 12.2. Đọc bounded response với OkHttp

```java
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.ResponseBody;
import java.io.InputStream;

Request request = new Request.Builder()
        .url("https://catalog.partner.example/v1/items")
        .build();

try (Response response = client.newCall(request).execute()) {
    if (!response.isSuccessful()) {
        throw new IllegalStateException(
                "Provider HTTP status " + response.code());
    }
    ResponseBody responseBody = response.body();
    if (responseBody == null) {
        throw new IllegalStateException("Missing response body");
    }
    try (InputStream input = responseBody.byteStream()) {
        byte[] data =
                BoundedBodyReader.readAtMost(input, 2L * 1024 * 1024);
        // Parse and validate only after bounded read succeeds.
    }
}
```

`try (Response response = ...)` đóng response/body ngay cả khi limit vượt hoặc parser lỗi. Không early-return bỏ qua response.close. Với response cực lớn, đổi `byte[]` thành bounded file sink.

### 12.3. Transparent gzip có điều kiện

OkHttp thường hỗ trợ transparent gzip khi client tự thêm `Accept-Encoding: gzip`; nếu caller tự set header hoặc dùng Range request, behavior có thể khác. Khi transparent gzip hoạt động, application thường nhìn **decompressed bytes** ở `ResponseBody.byteStream()` và response headers có thể được điều chỉnh. Không suy `responseBody.contentLength()` luôn là original compressed `Content-Length` hay decoded size; đọc semantics đúng theo OkHttp version và kiểm thử.

### 12.4. Với proxy/interceptor hoặc network interceptor

Một OkHttp network interceptor có thể quan sát raw network exchange khác application interceptor; nếu muốn đo raw compressed bytes, phải hiểu interceptor placement, transfer encoding và body lifecycle. **Không thực hiện full-buffer logging** trong interceptors: đọc response body để log rồi dựng body lại có thể nhân memory cost hoặc làm stream không còn đọc được.

## 13. File download: streaming không có nghĩa đã an toàn

### 13.1. Các rủi ro dịch chuyển từ heap sang disk

Nếu không aggregate body, Java heap có thể ổn hơn, nhưng vẫn có thể:

- Ghi file vô hạn làm đầy volume.
- Giữ connection/HTTP stream hàng giờ khi provider truyền chậm.
- Mất quyền sở hữu temp file khi job bị cancel.
- Partial file được công bố là hoàn tất.
- Đụng nhau giữa các jobs dùng cùng tên file.
- Tải thông tin nhạy cảm xuống đường dẫn không bảo vệ.
- Upload retry/partial download resume sai Content-Range.

Cần file quota, total bytes, deadline, checksum/length validation và atomic commit.

### 13.2. Copy stream với hard quota

```java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;

public final class QuotaCopy {
    public static long copyAtMost(
            InputStream source, OutputStream target,
            long maxBytes) throws IOException {
        if (maxBytes < 0) {
            throw new IllegalArgumentException("maxBytes");
        }
        byte[] buffer = new byte[8192];
        long copied = 0;
        int n;
        while ((n = source.read(buffer)) != -1) {
            if (n > maxBytes - copied) {
                throw new BodySizeExceededIOException(
                        "File download exceeds quota");
            }
            target.write(buffer, 0, n);
            copied += n;
        }
        return copied;
    }
}
```

Hàm không load whole body lên heap, dùng buffer 8 KiB. Nó vẫn cần:

- Total call deadline.
- Filesystem quota và retry behavior.
- Backpressure tương thích với producer.
- Dọn partial output khi lỗi.
- Giới hạn số concurrent writers.
- Kiểm HTTPS, redirect và auth policy.

### 13.3. Temp file rồi commit khi thành công

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

Path directory = Path.of("/secure/downloads");
Path partial = Files.createTempFile(
        directory, "export-", ".partial");
boolean committed = false;
try {
    try (InputStream body = response.body();
         var out = Files.newOutputStream(partial)) {
        long bytes = QuotaCopy.copyAtMost(
                body, out, 500L * 1024 * 1024);
        // Optional: checksum, content type and record count checks.
    }
    Path destination = directory.resolve("export-validated.bin");
    Files.move(partial, destination,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING);
    committed = true;
} finally {
    if (!committed) {
        Files.deleteIfExists(partial);
    }
}
```

Ví dụ tập trung nguyên tắc, giả định response là `HttpResponse<InputStream>` hợp lệ và `directory` đã được tạo với permission phù hợp. `ATOMIC_MOVE` không được filesystem nào cũng hỗ trợ; nếu không hỗ trợ, phải xử lý rõ theo domain correctness, không tự im lặng gọi move không nguyên tử rồi coi kết quả đã commit. Production cần tránh đặt filename cố định giữa jobs đồng thời; dùng unique operation ID và atomic mapping theo business, kiểm disk quota/ownership/checksum và không để file bị expose trước commit.

### 13.4. Có cần kiểm Content-Length?

Có, nhưng chỉ để fail-fast và so sánh expected transfer **khi semantics header cho phép**. Với chunked/gzip hoặc decompression, compressed length không bằng decoded bytes. Khi resume download theo `Range`/`Content-Range`, validate HTTP 206, byte range và checksum; không append file response 200 vào partial file một cách mù quáng.

## 14. Timeout, cancellation và backpressure khi body rất lớn

### 14.1. Một size cap không bảo đảm stream kết thúc

Một server có thể gửi **1 byte/giây** mãi mãi. Sau 10 phút client mới nhận 600 bytes, vẫn dưới quota 2 MiB, nhưng connection/stream, worker hoặc operation slot đã bị giữ rất lâu.

Do đó cần đồng thời:

- **Connect timeout:** DNS/TCP/TLS/connect phase theo client.
- **Response/header timeout:** server không trả headers đúng hạn.
- **Read idle timeout:** không nhận thêm bytes trong thời gian quy định.
- **Overall deadline:** toàn logical operation, gồm pool queue, retries, body và decode.
- **Maximum body bytes:** encoded + decoded budgets.
- **Maximum body items/records:** business/schema limit.
- **Concurrency cap:** số streams/downloads hoạt động.

Không mặc định `responseTimeout=5s` của một transport là deadline hoàn tất **toàn bộ file**, đặc biệt với slow trickle response. Kiểm thử đúng timeout semantics của từng thư viện và version.

### 14.2. Streaming giữ tài nguyên xuyên thời gian đọc

```text
request written  -> headers received -> 1st chunk -> ... -> last chunk
                                     |                       |
                           connection/HTTP2 stream active    release
```

Với `BodyHandlers.ofInputStream()`, `ResponseBody.byteStream()` và `Flux<DataBuffer>`, nhận response headers không có nghĩa request “xong”. Nếu caller trả status 200 cho user trước khi downloaded body được validate/commit, một stream bị cắt cuối sẽ gây sai lệch dữ liệu. Đếm full-body completion riêng với time-to-first-byte.

### 14.3. Cancellation phải đi tới transport

Một async pipeline có thể bị timeout ở business layer nhưng network request vẫn chạy nếu cancellation không propagate. Hậu quả:

- Connection/stream tiếp tục chiếm capacity.
- Bytes tiếp tục tải và ghi disk.
- Direct/heap buffers giữ references.
- Remote API tiếp tục tính quota.
- Một POST có thể đã có side effect dù caller thấy timeout.

Test cần quan sát mock server request count, download progress, resource disposal và total in-flight permits. Cancel không đồng nghĩa “remote chưa thực thi”, nhất là khi retry side-effecting operations.

### 14.4. WebClient reactive timeout

```java
import java.time.Duration;
import reactor.core.publisher.Mono;

Mono<ItemDto> item = webClient.get()
        .uri("/v1/items/42")
        .retrieve()
        .bodyToMono(ItemDto.class)
        .timeout(Duration.ofSeconds(5));
```

`timeout` ở Reactor operator có semantics tính từ khi subscription bắt đầu và quan sát tiến độ upstream theo loại Publisher. Với `Mono` hoàn tất sau body decoding, timeout có thể chặn aggregation lâu. Với một `Flux` dài có data liên tục, operator `timeout(Duration)` thường kiểm tra **khoảng không có signal**, không phải tổng elapsed deadline của toàn stream. Muốn hard 10-second stream deadline, thiết kế deadline/timer riêng và test để không biến mỗi chunk đến thành reset overall budget.

### 14.5. `doFinally` và resource ownership

`doFinally` hữu ích để ghi timer/cancel outcome và giải phóng resource **mà layer của bạn sở hữu**. Nhưng không dùng một `doFinally` để release cùng pooled DataBuffer đã được release ở `handle`, vì có thể double-release. Mỗi buffer chỉ có một ownership/release contract rõ ràng; Reactor operators có discard semantics và reference counting cần được hiểu theo Spring/Netty API.

### 14.6. Retry sau response bị cắt

Một GET download có thể retry nếu contract cho phép và target hỗ trợ safe resume, checksum/Range validation. Không tự append bytes của lần retry mới vào partial file cũ nếu response thay đổi. Với POST upload, nếu connection bị cắt giữa chừng, server có thể đã nhận và xử lý body; dùng idempotency/status lookup, không tự resend với key mới.

## 15. Upload request lớn và buffering phía gửi

### 15.1. Response không phải loại body duy nhất

Một integration client cũng có thể upload file/media/multipart hoặc gửi JSON hàng chục MB. Những nguồn áp lực gồm:

- Serialize DTO toàn bộ trước khi gửi.
- Multipart builder copy full file vào byte[].
- HTTP client buffer request body để tính Content-Length.
- Signature/compression middleware đọc lại request body.
- Redirect 307/308 hoặc retry yêu cầu body replay.
- One-shot InputStream không thể rewind.
- Kết nối chậm làm outbound send queue giữ nhiều buffers.

### 15.2. Chunked upload và server `413`

Nếu client không biết độ dài trước, có thể dùng streaming/chunked transfer theo protocol/transport. Server/proxy có thể trả `413 Content Too Large` khi body vượt hạn mức. Client phải dừng gửi nếu transport báo lỗi/cancel, release stream/input resources và phân loại theo hợp đồng.

Không dùng `Content-Length` sai hoặc claim body có length nhỏ để bypass quota. Phía server vẫn phải enforce total bytes thực nhận; phía client cần application upload budget và file validity.

### 15.3. One-shot body và retry

Nếu application gửi InputStream từ file và provider trả 307/308, giữ method/body nhưng stream đã bị consume có thể không replay được. Có hai lựa chọn:

1. **Không follow redirect/retry POST** trừ contract đã duyệt, báo typed error.
2. Nếu business yêu cầu resumable upload, dùng dedicated upload protocol/multipart session, persisted offset, checksum, idempotency và controlled replay source.

Đừng buffer toàn file 500 MiB vào heap chỉ để đáp ứng một HTTP redirect tự động.

### 15.4. Bounded in-flight uploads

```text
max upload bytes/file   = 100 MiB
max parallel uploads    = 4
max queued upload jobs  = 20 (or durable external queue)
max operation duration  = 5 min
max temporary disk      = 1 GiB
```

Các con số là ví dụ. Khi provider chậm, total in-flight bytes và thời gian giữ file handles có thể tăng nhanh; cần admission/queue limits và cleanup. Không giữ DB transaction mở suốt upload.

## 16. Error taxonomy: cùng “body lớn” có nhiều nguyên nhân

| Hiện tượng | Nơi phát hiện | Ý nghĩa | Hành động |
| --- | --- | --- | --- |
| HTTP 413 từ provider/proxy | Remote HTTP status | Outbound request body quá lớn đối với upstream | Không retry y nguyên; đổi payload/chunking theo contract |
| `DataBufferLimitException` | Spring codec | Aggregate vượt cap được cấu hình | Đổi codec/stream/pagination hoặc cap có kiểm chứng |
| `REMOTE_RESPONSE_TOO_LARGE` | Application/transport policy | Download vượt encoded/decoded hard budget | Fail local, close/cancel, record outcome |
| `GZIP_DECODE_ERROR` | Decompressor | Truncated/corrupt/unsupported compressed body | Treat as invalid response; no partial commit |
| `JSON_PARSE_LIMIT` | Jackson/parser | Depth/string/number/record cap hoặc schema lỗi | Reject bad payload, không nới global limits |
| `OutOfMemoryError: heap` | JVM | Heap không cấp phát được | Incident; heap/allocation analysis, guardrails |
| Direct buffer memory error | JVM/Netty native | Off-heap/direct memory pressure | Leak/allocator/stream lifecycle analysis |
| Container OOMKilled | OS/cgroup | RSS vượt container limit | Phân tích heap+native+disk/page cache phù hợp |
| Pool acquire timeout | HTTP connection provider | Không có connection/stream permit trước deadline | Local capacity or stuck body |
| Response/read timeout | HTTP client | Stream/server không hoàn tất phase đúng hạn | Diagnose slow transfer/target; cancel |
| Checksum/length mismatch | File/business layer | Download chưa hoàn tất hoặc nội dung sai | Delete partial, reconcile/retry safe |
| Disk full/quota | Filesystem/object storage | Streaming target cạn dung lượng | Cleanup, durable defer, alert |

### 16.1. Không quy mọi lỗi về HTTP 500

Nếu application gọi upstream và codec ném `DataBufferLimitException`, HTTP status upstream có thể là 200. Ghi hai trường:

```text
upstream_http_status="200"
local_outcome="codec_limit_exceeded"
error_class="response_too_large"
```

Không tạo metric với provider status 413 nếu provider thực sự trả 200. Khi expose lỗi tới caller, mapping thành 502/503/5xx tùy contract API nội bộ hoặc domain error; không có một status bắt buộc cho mọi client-side oversized response. Điều quan trọng là không biến thành success.

### 16.2. `OutOfMemoryError` không phải lỗi business dễ retry

OOM có thể làm JVM/Pod mất ổn định; không `catch (Throwable t)` rồi tiếp tục parse hàng nghìn requests. Trong production cần runtime process restart policy/circuit breaker/admission, incident diagnostics và fix root cause. Ngay cả khi có thể catch, không nên coi đó là transient remote error để retry request giống hệt.

### 16.3. Phân biệt size cap với deserialization failure

Nếu JSON 100 KiB hợp lệ nhưng codec cap 64 KiB, lỗi có thể là buffer limit. Nếu JSON 20 KiB nhưng nesting sâu 10.000 levels, parser depth cap phải chặn. Nếu JSON 20 KiB chứa wrong schema, đó là contract/data validation failure. Những lỗi này cần khác error codes để chọn đúng mitigation.

### 16.4. Idempotency khi response quá lớn

Với POST tạo reservation, phía server có thể đã tạo reservation và trả response 20 MB vượt client limit. **Không tự retry POST với idempotency key mới** chỉ vì parse response thất bại. Tra cứu trạng thái theo operation ID/idempotency key hoặc reconcile dựa trên contract.

## 17. Quan sát: đo bytes trước/sau giải nén và chi phí bộ nhớ

### 17.1. Mô hình metrics

| Meter gợi ý | Loại | Mục đích |
| --- | --- | --- |
| `integration.http.body.encoded.bytes` | DistributionSummary | Encoded bytes nhận hoặc gửi, khi có source đo đúng tầng |
| `integration.http.body.decoded.bytes` | DistributionSummary | Decoded bytes theo request |
| `integration.http.body.expansion.ratio` | DistributionSummary | Expansion anomalies, không thay hard limit |
| `integration.http.body.limit.rejected` | Counter | Local encoded/decoded/codec/file quota rejects |
| `integration.http.body.download.time` | Timer | Full body completion, không chỉ headers |
| `integration.http.body.inflight` | Gauge | Concurrent active streams/downloads |
| `integration.http.body.cancelled` | Counter | Request/stream cancellations |
| `integration.http.body.parse.errors` | Counter | Corrupt gzip/schema/token limit |
| `integration.http.body.bytes.per.second` | Derived rate | Transfer throughput |
| `integration.http.body.disk.bytes` | Gauge | Temp downloads/pending outputs |
| `jvm.memory.used` / `jvm.gc.pause` | JVM metrics | Heap/GC impact |
| HTTP pool active/pending | Connector metrics | Slow body giữ connection/stream |

**Tên trong bảng là đề xuất metric contract**, không phải meters mặc định của Spring/Micrometer/Netty. Nếu transport chỉ expose decoded bytes, **đừng đặt tên encoded.bytes** cho nó. Full-body duration phải bao streaming consumption/validation chứ không dừng tại header arrival.

### 17.2. Giới hạn cardinality

Tags được chấp nhận thường gồm:

```text
provider="catalog-partner"
client="catalog-download"
operation="catalog.export"
content_encoding="gzip|identity|other"
result="completed|too_large|timeout|corrupt|cancelled"
limit_type="encoded|decoded|codec|records|disk"
http_status_class="2xx|4xx|5xx|none"
```

Không dùng:

```text
raw URL / query string / signed URL
itemId / orderId / tenantId / userId
Authorization / Cookie
full Content-Disposition filename supplied by remote
raw exception message / body preview
```

Các giá trị nhạy cảm này có thể xuất hiện trong server responses và logs; redaction là bắt buộc. Nếu cần correlation, dùng opaque IDs trong traces/logs với retention/access policy, không phải dynamic metric tags.

### 17.3. Một Micrometer recorder đơn giản

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.DistributionSummary;

public final class BodySizeMetrics {
    private final DistributionSummary decoded;
    private final MeterRegistry registry;

    public BodySizeMetrics(
            MeterRegistry registry, String clientAlias) {
        this.registry = registry;
        this.decoded = DistributionSummary.builder(
                        "integration.http.body.decoded.bytes")
                .baseUnit("bytes")
                .tag("client", clientAlias)
                .register(registry);
    }

    public void recordCompletedDecodedBytes(long byteCount) {
        if (byteCount >= 0) {
            decoded.record(byteCount);
        }
    }

    public void recordLocalLimit(String kind) {
        // 'kind' must be fixed enum/allowlisted value.
        registry.counter("integration.http.body.limit.rejected",
                "limit_type", kind).increment();
    }
}
```

Ví dụ chỉ ghi decoded bytes khi body hoàn thành. Để nhìn payload bị reject trước hoàn tất, có thể ghi attempted/cumulative bytes tại thời điểm reject ở meter riêng với outcome `too_large`; không giả completion. Không tạo recorder mới mỗi request hoặc tag bằng dynamic path. Với ratio nếu encoded count=0 hoặc không có source, **không record ratio giả**.

### 17.4. Điều gì nên xem trên dashboard?

```text
ROW A — Outcome:
  operation goodput, HTTP attempt p50/p95/p99,
  body too large/codec/parse errors, cancellations

ROW B — Body sizes:
  encoded p50/p95/p99, decoded p50/p95/p99,
  expansion ratio p95/p99 where measurable

ROW C — Memory/GC:
  heap allocation rate, live set, GC pauses,
  direct buffer / RSS, OOMKilled

ROW D — Streaming:
  full-body completion time, bytes/s, active streams,
  pending connection pool, slow consumers

ROW E — Storage:
  temp files count/size, disk free/quota,
  checksum failures and incomplete downloads
```

Correlate timestamps. Nếu encoded p95 ổn nhưng decoded p99/heap/GC tăng, nghi compression expansion hoặc payload shape change. Nếu decoded bytes nhỏ nhưng codec limit errors tăng, kiểm cap/codec per value và mapping; không tăng network bandwidth.

### 17.5. Alert nhiều tín hiệu

Ví dụ alert:

```text
body_limit_rejections increases
AND affected operation failure rate breaches budget

OR

decoded_body_p99 increases sharply
AND GC pause p99 or RSS increases

OR

active_downloads at cap
AND full_body_p99 + HTTP pool pending increase
```

Ngưỡng phải dựa SLO và baseline; không alert chỉ vì một response lớn hợp lệ bị reject theo quota. Sự kiện liên quan bảo mật (compression bomb nghi vấn) có thể cần separate security signal nhưng tránh log body/secrets.

## 18. Công thức capacity: memory peak không chỉ theo một body

### 18.1. Mô hình ước lượng

Giả sử mỗi request cần:

```text
decoded response peak:          8 MiB
DTO + JSON temporary objects:  12 MiB
other buffers/overhead:         4 MiB
concurrent requests:            20
------------------------------------
incremental pressure:          ~480 MiB
```

Chưa kể heap baseline, thread stacks, direct buffers, GC retained generations, JVM metaspace và replication/caches. Một container giới hạn 512 MiB rất dễ OOM. Hãy đo thực tế bằng JFR/JVM metrics và sizing theo expected concurrent requests.

### 18.2. Heap cap và codec cap phải nhất quán

Nếu mỗi request được phép aggregate 100 MiB và có 10 in-flight calls, chỉ riêng payload buffers có thể tiêu tốn ~1 GiB, chưa tính DTO copies. Một codec cap 100 MiB không “an toàn” trên pod 2 GiB nếu requests đồng thời và GC/other services chiếm phần lớn heap. Đặt cap nhỏ theo contract và concurrency/bulkhead.

### 18.3. Direct memory không hiện đầy đủ trong heap used

Reactor Netty pooled ByteBuf/DataBuffer có thể dùng direct memory; process RSS tăng dù `jvm.memory.used` trên heap ổn. Xem direct buffer metrics, Netty allocator, native memory và cgroup RSS/OOM. Nếu leak do không release, tăng `-Xmx` không giải quyết.

### 18.4. Queues và retry khuếch đại memory

Một application queue giữ 1.000 pending response byte arrays/DTO references gây retained memory. Retry có thể giữ body replay buffers hoặc closures, tăng số live objects. Bounded queue và retry budget quan trọng như codec cap. Không đẩy body content vào message queue chỉ để “defer”, nếu size/quota không hợp lý; dùng object storage với reference/TTL.

## 19. Kiểm thử size limits: phân tầng unit, HTTP integration, runtime

### 19.1. Unit tests cho bounded reader

```java
import static org.junit.jupiter.api.Assertions.*;
import java.io.ByteArrayInputStream;
import org.junit.jupiter.api.Test;

class BoundedBodyReaderTest {
    @Test
    void acceptsExactlyTheLimit() throws Exception {
        byte[] data = new byte[100];
        byte[] result = BoundedBodyReader.readAtMost(
                new ByteArrayInputStream(data), 100);
        assertEquals(100, result.length);
    }

    @Test
    void rejectsOneByteOver() {
        byte[] data = new byte[101];
        assertThrows(BodySizeExceededIOException.class,
                () -> BoundedBodyReader.readAtMost(
                        new ByteArrayInputStream(data), 100));
    }

    @Test
    void acceptsEmptyBodyAndZeroLimit() throws Exception {
        assertEquals(0, BoundedBodyReader.readAtMost(
                new ByteArrayInputStream(new byte[0]), 0).length);
    }

    @Test
    void rejectsNonemptyBodyWithZeroLimit() {
        assertThrows(BodySizeExceededIOException.class,
                () -> BoundedBodyReader.readAtMost(
                        new ByteArrayInputStream(new byte[1]), 0));
    }
}
```

Thêm tests cho stream trả chunks nhỏ 1/3/8192 bytes, stream throw IOException mid-body và cancellation. Test `maxBytes=Integer.MAX_VALUE` không cần cấp phát bytes thực; dùng fake InputStream có kiểm soát và ràng buộc thời gian/CPU.

### 19.2. Gzip bomb nhỏ trên wire, lớn sau decompress

```java
import static org.junit.jupiter.api.Assertions.*;
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.nio.charset.StandardCharsets;
import java.util.zip.GZIPOutputStream;
import org.junit.jupiter.api.Test;

class GzipBudgetTest {
    private static byte[] gzip(byte[] source) throws Exception {
        ByteArrayOutputStream encoded =
                new ByteArrayOutputStream();
        try (GZIPOutputStream gzip =
                     new GZIPOutputStream(encoded)) {
            gzip.write(source);
        }
        return encoded.toByteArray();
    }

    @Test
    void smallCompressedBodyStillExceedsDecodedBudget()
            throws Exception {
        byte[] original = "A".repeat(4 * 1024 * 1024)
                .getBytes(StandardCharsets.UTF_8);
        byte[] compressed = gzip(original);
        assertTrue(compressed.length < 64 * 1024);

        assertThrows(BodySizeExceededIOException.class,
                () -> decodeGzipWithBudgets(
                        new ByteArrayInputStream(compressed),
                        64 * 1024,
                        1 * 1024 * 1024));
    }

    @Test
    void corruptGzipMustFailWithoutPartialSuccess() {
        byte[] invalid = {1, 2, 3, 4};
        assertThrows(java.io.IOException.class,
                () -> decodeGzipWithBudgets(
                        new ByteArrayInputStream(invalid),
                        1024, 1024));
    }
}
```

Ví dụ test này dự kiến `decodeGzipWithBudgets` ở mục 10.2 là method static có thể gọi trong test; đặt nó trong một test utility/class với import thích hợp. Đầu vào 4 MiB chỉ dùng fake repeating data cục bộ; không sử dụng hoặc tạo “bomb” vô hạn. Test phải bảo đảm **giới hạn decoded 1 MiB thực sự dừng** trước khi aggregate 4 MiB.

### 19.3. WebClient DataBufferLimitException với MockWebServer

Với MockWebServer 4.x trong package `okhttp3.mockwebserver`:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.core.io.buffer.DataBufferLimitException;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.test.StepVerifier;

class WebClientCodecLimitTest {
    private static boolean hasCause(
            Throwable error, Class<?> type) {
        for (Throwable t = error; t != null; t = t.getCause()) {
            if (type.isInstance(t)) {
                return true;
            }
        }
        return false;
    }

    @Test
    void largeTextFailsCodecLimit() throws Exception {
        try (MockWebServer server = new MockWebServer()) {
            server.start();
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Content-Type",
                            "text/plain; charset=utf-8")
                    .setBody("A".repeat(128 * 1024)));

            WebClient client = WebClient.builder()
                    .codecs(c -> c.defaultCodecs()
                            .maxInMemorySize(32 * 1024))
                    .build();

            StepVerifier.create(client.get()
                            .uri(server.url("/large").uri())
                            .retrieve()
                            .bodyToMono(String.class))
                    .expectErrorMatches(ex ->
                            hasCause(ex,
                                    DataBufferLimitException.class))
                    .verify(Duration.ofSeconds(10));

            assertEquals(1, server.getRequestCount());
        }
    }
}
```

Kỳ vọng lỗi ở codec aggregation, **không** phải HTTP 413. Test sử dụng localhost và fake body; dependencies gồm Spring WebFlux, Reactor Test, JUnit và MockWebServer tương thích. Nếu framework wrap exception, helper `hasCause` nhận dạng cause chain; nhưng một lỗi khác như connect failure không được coi PASS.

### 19.4. Kiểm thử hard body quota trên streaming Flux

Kịch bản:

```text
Mock server -> 200, chunked body 5 MiB
WebClient -> BoundedReactiveBody.download(..., 1 MiB)
Expected:
  - local BodySizeExceededException
  - no collectList/aggregate of entire body
  - subscription cancelled, buffers released
  - response not marked business SUCCESS
  - next small request completes (no resource starvation)
```

Một kiểm thử chỉ assert exception là chưa đủ để chứng minh no leaks. Dùng Netty allocator/pool telemetry, outstanding in-flight counter hoặc request kế tiếp sau cancellation; network connection có thể vẫn idle trong keep-alive pool và điều đó bình thường.

### 19.5. Test `Content-Length` sai và vắng

| Fixture | Header | Bytes thực | Expected |
| --- | --- | ---: | --- |
| C1 | `Content-Length: 100` | 100 | PASS nếu limit ≥100 |
| C2 | `Content-Length: 10_000` | 100 | Có thể reject sớm nếu declared > limit |
| C3 | Không có Content-Length, chunked | >limit | Stream counter reject |
| C4 | Header nhỏ hơn body thực, framing ambiguous | Nhiều hơn declared | Transport framing/protocol error, không chấp nhận silently |
| C5 | `Content-Encoding: gzip` | 10 KiB compressed, 10 MiB decoded | Decoded cap reject |
| C6 | Duplicate/conflicting Content-Length | N/A | Parser/proxy reject per security policy |

Test C4/C6 phải dùng raw isolated server/proxy fixture vì high-level MockWebServer có thể tự chuẩn hóa headers/framing, khiến payload bạn tưởng gửi không xuất hiện đúng trên wire. Không fuzz live partner endpoints.

### 19.6. Test slow trickle và cancellation

Mock server:

```text
HTTP 200 headers at 50ms
send 1 KiB chunk every 2s for 60s

Client:
  decoded body cap: 2 MiB (never reached)
  total download deadline: 5s

Expected:
  - deadline/cancel triggers near budget
  - no unbounded wait because byte quota not reached
  - transport/stream resources released
  - no partial file published
```

Đây là trường hợp size limit đúng nhưng **time limit** mới là hàng rào quan trọng. Test slow body riêng với delayed headers và TCP connect timeout; không gộp mọi network delay thành một tình huống.

### 19.7. Test retry/stream resume

Trình tự:

1. Server trả 206 Partial Content hoặc chunked, cắt giữa chừng.
2. Client giữ partial file an toàn nhưng **chưa commit**.
3. Nếu hợp đồng có resume, gửi `Range` đúng.
4. Kiểm `Content-Range`, ETag/If-Range, checksum và tổng bytes.
5. Nếu response không khớp, xóa partial hoặc bắt đầu lại theo policy.

Không nối file trong khi chưa validate response. Với POST upload, phải có idempotency/outcome handling riêng, không suy GET retry semantics áp dụng như nhau.

## 20. Kiểm thử parser, disk quota và dữ liệu nở nhiều tầng

### 20.1. Một JSON nhỏ nhưng nesting sâu

```text
{"a":{"a":{"a":{"a": ... }}}}
```

Số encoded bytes có thể không lớn, nhưng parser recursion hoặc object mapping có thể tiêu tốn CPU/stack. Bật max nesting depth, max string/number length và tổng record count. Một test nên tạo **depth vừa đủ vượt guardrail**, ví dụ 65 levels cho policy max 64, không sinh payload gây stack overflow vô hạn.

### 20.2. Một field rất dài

```text
{"description":"AAAA...repeated...AAAA"}
```

Nếu tổng decoded cap là 8 MiB nhưng business chỉ cho description 2 KiB, validate field length riêng. Parser token constraints chặn string quá dài trước DTO; application schema validation tiếp tục kiểm logic nghiệp vụ. Không gộp “mọi String dài dưới 8 MiB” thành an toàn.

### 20.3. Rất nhiều items nhỏ

```text
{"items":[{}, {}, {}, ... 100000 tiny objects ...]}
```

Nhiều items vẫn có thể nằm dưới decoded byte cap, nhưng tạo object graph lớn và DB write flood. Unit/schema test cần max items/page, duplicate keys, pagination cursor và total records. Với sync job, nếu limit vượt phải giữ checkpoint FAILED/PARTIAL, không coi như “trang cuối”.

### 20.4. Disk quota test

Sử dụng temporary directory được test framework quản lý:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import org.junit.jupiter.api.Test;

class QuotaCopyTest {
    @Test
    void rejectsAtOutputBudget() throws Exception {
        byte[] source = new byte[1025];
        ByteArrayOutputStream target =
                new ByteArrayOutputStream();

        assertThrows(BodySizeExceededIOException.class,
                () -> QuotaCopy.copyAtMost(
                        new ByteArrayInputStream(source),
                        target, 1024));
    }
}
```

Test trên chỉ kiểm quota copier, **chưa kiểm filesystem quota, atomic move, partial file cleanup hoặc disk full**. Cần integration test với temp directory, fake InputStream ném IOException sau một số bytes, và assert output không được publish; tests volume full/ENOSPC phải chạy trong isolated sandbox/container.

### 20.5. Nested archive quota

Kịch bản:

```text
archive.zip: 5 MiB
  entry1.csv: 100 MiB extracted
  entry2.zip:
    entry3.json: 200 MiB extracted
  10,000 tiny files
```

Limits cần cộng dồn **across all entries**; một entry cap 100 MiB không chặn 10.000 entries × 50 MiB. Test zip slip/traversal, symlinks, expansion ratio, total uncompressed bytes, entry count và nested depth. Với HTTP content gzip + inner ZIP, cần tính compressed/decoded content trước khi đến ZIP parser, sau đó quota extract riêng.

### 20.6. Không để negative test làm hỏng CI

Không tạo file 5 GiB, huge arrays hoặc actual OOM trong unit tests chỉ để chứng minh cap. Dùng small thresholds (1 KiB/1 MiB) và byte streams có khả năng phát dữ liệu lặp on demand; test chặn sớm. Với fault injection cần giới hạn thời gian, memory, disk và test environment.

## 21. Sự cố production: runbook từ triệu chứng đến khắc phục

### Bước 1 — Xác định impact trước

Thu thập:

```text
service / endpoint / provider alias
business operation affected
time of first failure
HTTP method and response status if present
body delivery mode (aggregate vs stream)
active downloads/concurrency
error type and count
heap/GC/RSS/direct memory trends
connection pool active/pending
retries and idempotency risks
```

Nếu application đã OOMKilled, ưu tiên giữ hệ thống có khả năng tiếp tục phục vụ critical traffic, bảo vệ outstanding jobs và điều tra bằng telemetry/dumps đã có. Không liên tục replay những requests đã làm pod sụp đổ.

### Bước 2 — Phân loại đúng lỗi

| Đầu ra thấy được | Hướng điều tra |
| --- | --- |
| `DataBufferLimitException` | Codec config/aggregate value size, per-endpoint schema |
| Heap OOM và allocation↑ | Body materialization, JSON copies, queues, object graph |
| RSS↑ nhưng heap bình thường | Direct buffers, Netty pooled buffers, native allocations |
| HTTP 413 | Outbound request too large for upstream |
| Checksum/truncated gzip exception | Corrupt/incomplete response, network reset, transfer |
| Disk full | Streaming output without file quota/cleanup |
| HTTP pool pending↑ và slow body | Stream lifetime/close/cancel, provider throughput |
| Provider 200 nhưng business job failed | Local codec/size/parse error; do not mark success |

Không suy một cause duy nhất từ exception name. Ví dụ `DataBufferLimitException` có thể đến từ error-body handling path, multipart, JSON aggregation hoặc custom DataBufferUtils.join.

### Bước 3 — Tìm kích thước tại mỗi boundary

1. Response `Content-Length` được gửi là bao nhiêu, có `Content-Encoding` không?
2. Raw encoded bytes thực nhận có đo được không?
3. Decoded bytes trước parser/codec là bao nhiêu?
4. Codec `maxInMemorySize` hiệu lực trên request này là bao nhiêu?
5. JSON token/record count có vượt schema limits không?
6. Có streaming sink hay đang `collectList`/`toByteArray`?
7. Có bao nhiêu requests đồng thời và bao nhiêu buffered objects còn sống?
8. Body có được đóng/cancel sau lỗi không?

Nếu chưa có raw encoded byte metric, **ghi unknown** thay vì lấy `Content-Length` và tuyên bố đó là lượng raw bytes đã nhận.

### Bước 4 — Xem thay đổi gần nhất

- Provider mới trả nhiều fields/items hoặc bỏ pagination.
- CDN/proxy bật gzip/br hoặc thay compression level.
- API chuyển JSON nhỏ thành export lớn.
- Application đổi `bodyToFlux` thành `bodyToMono`.
- Một logging filter đọc cả body.
- Spring Boot/WebClient codec config bị thay hoặc client mới không nhận Boot builder customizers.
- Thêm retries/concurrency khi provider chậm.
- HTTP2/stream/proxy behavior thay đổi.
- JDK, Netty hoặc codec version nâng cấp.

Lưu changelog/config diff và sample synthetic reproduction; không log raw customer data hoặc signed URLs.

### Bước 5 — Mitigation an toàn

| Tình huống | Hành động ưu tiên |
| --- | --- |
| Provider trả export quá lớn | Tạm ngừng/defer bulk sync, chia page/stream |
| Codec cap nhỏ hơn **payload hợp lệ đã biết** | Có thể chỉnh per-client cap theo capacity, load test |
| Gzip expansion bất thường | Enforce decoded byte cap, rate/circuit block suspicious source |
| Error body khổng lồ | Bounded error preview, typed error, no raw body log |
| Heap/GC pressure | Giảm concurrency, stop aggregation, reduce copies |
| Direct memory pressure | Kiểm DataBuffer release/leaks và stream cleanup |
| Disk quota | Stop streams, delete partial files an toàn, defer jobs |
| Connection held by slow body | Deadline/throughput guard, cancellation, max active streams |
| POST outcome unknown | Query status/idempotency reconciliation, không retry key mới |

**Không** tắt codec limit toàn cục hoặc tăng `-Xmx`/`maxDirectMemorySize` mà chưa tính workload. Một thay đổi giúp 1 request thành công có thể làm 100 requests đồng thời OOM.

### Bước 6 — Xác minh resource cleanup

Sau local reject/body-size breach:

- Response body/stream bị close/cancel.
- HTTP pool active/streams in-flight trở về baseline hợp lý.
- DataBuffer references được release.
- Temp files được xóa hoặc đánh dấu PARTIAL chính xác.
- Disk usage/heap/RSS không tăng mãi qua các lần retry.
- No duplicate side effects với POST.
- Request tiếp theo nhỏ có thể thành công.

Idle keep-alive TCP connection còn mở trong pool **không phải** connection leak; quan trọng là resource lease/stream ownership không bị giữ vô hạn.

### Bước 7 — Kiểm chứng SLO và correctness

```text
business goodput recovers
body_limit_errors match legitimate policy expectations
heap/RSS/GC pauses stabilize
provider request rate remains within quota
HTTP pool pending and in-flight body count normalize
no partial files published as complete
failed operations can be retried/reconciled safely
```

Không coi incident kết thúc chỉ vì `DataBufferLimitException` biến mất nếu giờ requests đang OOM hoặc silent drop data.

### Bước 8 — Regression tests và tài liệu

Lưu case repro với fake payload, exact Spring/Netty/JDK versions, effective codecs, encoded/decoded budget, concurrency, timer boundaries và expected outcome. Thêm integration test gzip bomb/chunked stream/error body/cancel, dashboard panels và runbook links.

## 22. Quyết định sửa config hay đổi thiết kế API

### 22.1. Khi nào có thể tăng `maxInMemorySize`?

Tăng có thể hợp lý khi:

- Hợp đồng endpoint quy định một response aggregate hơi lớn hơn limit hiện tại.
- Kích thước tối đa **hợp lệ** đã biết và được enforce trước/sau decompress.
- Concurrency bounded; peak heap/direct memory và GC có headroom.
- Không có format streaming/pagination tốt hơn cho trường hợp này.
- Chỉ tăng cho client/operation cần thiết, có test và rollback.

Ví dụ một endpoint trả max 600 KiB signed JSON, cap cũ 512 KiB: tăng **per-client cap lên 768 KiB** có thể có cơ sở nếu object graph/memory budget cho phép. Nhưng một endpoint không có upper bound mà thỉnh thoảng trả 80 MB thì không nên tăng global cap 100 MB.

### 22.2. Khi nào chuyển sang pagination/streaming?

- Response size tăng theo dữ liệu và không có trần ổn định.
- Data có thể xử lý từng record/page.
- Có nguy cơ large arrays/DTO copies gây GC.
- Body là file/media/archive hợp pháp lớn.
- Business workflow có checkpoint/defer, không cần aggregate mọi item một lần.
- Có khả năng output thành durable object với quota.

Streaming giúp giảm peak heap nếu consumer đúng backpressure, nhưng có thêm yêu cầu về body lifetime, error rollback, checksum và partial progress.

### 22.3. API contract không phải “khuyến nghị”

Một API provider công bố `max pageSize=2000`, `Content-Encoding=gzip` và `max response=10 MiB`: client vẫn phải kiểm thực tế chứ không bỏ limit vì “provider tin cậy”. Contract giúp chọn budgets; runtime enforcement bảo vệ khi provider lỗi, gateway misconfigured hoặc response bị điều chỉnh.

### 22.4. Khi nào cần file/object storage thay memory?

Khi body lớn nhưng vẫn cần downstream processing:

1. Stream vào temp file/object storage với size+time quotas.
2. Validate checksum, content type, file format và business signature.
3. Commit atomically hoặc persist durable pointer.
4. Process file theo batch/stream với resource budget.
5. Cleanup partial/orphan files có retention policy.

Nếu một JSON file 500 MiB sau giải nén cần phân tích, cũng nên cân nhắc streaming JSON parser thay vì load toàn bộ object graph.

## 23. Mười hai phản mẫu dễ làm body vượt giới hạn

### 23.1. Tin `Content-Length` là kích thước đã giải nén

**Sai:** gzip 50 KB được coi là response 50 KB an toàn.  
**Sửa:** hard decoded byte cap, schema/object limits.

### 23.2. Chỉ chặn body khi đọc xong

**Sai:** `byte[] all = readAllBytes(); if (all.length > max) ...`.  
**Sửa:** đếm stream và reject trước khi aggregate quá budget.

### 23.3. Tăng global codec cap lên hàng GB

**Sai:** Xóa exception nhưng nhân memory peak với concurrency.  
**Sửa:** per-client/per-operation limits, streaming/pagination, load test.

### 23.4. Coi `bodyToFlux` tự an toàn

**Sai:** `bodyToFlux(DataBuffer.class).collectList()` giữ toàn bộ buffers.  
**Sửa:** bounded total count, backpressure, release ownership và downstream streaming.

### 23.5. Không release pooled DataBuffer

**Sai:** giữ reference/throw trước cleanup, direct memory tăng dù heap bình thường.  
**Sửa:** `finally`, discard handling, cancel/error tests và allocator telemetry.

### 23.6. Chỉ giới hạn từng chunk, không tổng body

**Sai:** 1.000.000 chunks × 1 KiB, mỗi chunk dưới max.  
**Sửa:** total bytes counter per response stream.

### 23.7. Chỉ dựa expansion ratio

**Sai:** ratio 5:1 nhưng decoded 500 MiB vẫn lọt qua.  
**Sửa:** absolute decoded bytes, ratio là tín hiệu bổ sung.

### 23.8. Chỉ giới hạn codec, không giới hạn parser shape

**Sai:** JSON có nesting rất sâu hoặc array cực nhiều records.  
**Sửa:** nesting/string/number/items/fields constraints, total decoded budget.

### 23.9. Chỉ giới hạn bytes, không giới hạn thời gian

**Sai:** slow trickle 1 byte/s giữ connection hàng giờ mà chưa vượt limit.  
**Sửa:** overall deadline, idle timeout, rate/backpressure monitoring.

### 23.10. Ghi toàn file xuống disk không quota

**Sai:** heap ổn nhưng /tmp đầy, service bị ảnh hưởng.  
**Sửa:** disk quota, temp+atomic commit, cleanup, max concurrent downloads.

### 23.11. Log full error response

**Sai:** HTTP 500 HTML body 50 MB bị buffer/log; sensitive data leak.  
**Sửa:** bounded redacted prefix, status/reason codes, no raw body.

### 23.12. Retry POST khi response vượt limit

**Sai:** Server đã xử lý POST nhưng client parse response 20 MB lỗi, retry với idempotency key mới.  
**Sửa:** status lookup, stable idempotency, reconciliation; không tự retry local policy failure.

## 24. Bài tập tình huống kèm hướng giải

### A — Gzip 40 KB, decoded 200 MB

Client chỉ kiểm `Content-Length < 1MB` rồi gọi `readAllBytes` sau gzip decoder.

**Đáp án:** Content-Length áp trên compressed representation, không bảo vệ decoded size; thêm counter sau decoder và hard decoded cap, stream reject, không aggregate trước kiểm.

### B — WebClient ném DataBufferLimitException với body 300 KB

Code `bodyToMono(String.class)`, codec cap 256 KiB.

**Đáp án:** Đây có thể là expected codec guardrail. Kiểm effective maxInMemorySize, response hợp đồng và concurrency. Nếu legitimate payload cần 300 KB, cân nhắc cap per-client 512 KiB có load test; nếu unbounded, đổi pagination/stream.

### C — Tăng cap 256 KiB lên 100 MiB thì OOM

20 concurrent requests mỗi response 50 MiB cùng JSON object graph.

**Đáp án:** Codec cap chỉ giới hạn một vùng aggregation; total peak ~concurrency × buffers+DTO, có thể hơn 1 GiB. Giảm concurrency, streaming/page và cap theo capacity.

### D — Chunked 1000 chunks nhỏ nhưng tổng 500 MB

Client chỉ kiểm size mỗi chunk 16 KB.

**Đáp án:** Cần running total per operation với `long` và hard cap; chunk size limit không thay total byte budget.

### E — HTTP 500 trả HTML error 30 MB

Error handler dùng `readAllBytes` để ghi log.

**Đáp án:** Giới hạn error-body prefix, redact secrets và classify remote error. Không aggregate/log toàn body trong error path.

### F — Heap ổn, RSS/direct memory tăng

WebClient custom filter giữ `DataBuffer` qua async boundary và không release khi cancel.

**Đáp án:** Nghi pooled direct memory leak, kiểm Netty allocator, DataBuffer reference count, doOnDiscard/finally ownership, cancellation test. Không tăng heap.

### G — JDK HttpClient `ofInputStream()` trả về nhanh nhưng download 5 phút

Dashboard ghi 40 ms latency.

**Đáp án:** Future/method đã trả khi stream có sẵn, chưa đo full body completion. Thêm timer bao consume+validate, overall deadline và stream close.

### H — ZIP 2 MiB giải nén 10 GB

HTTP decoded cap là 8 MiB; ZIP bytes nhỏ nên qua.

**Đáp án:** HTTP cap không thay extraction cap. Giới hạn số entries, tổng extracted bytes, per-entry size, depth, paths và disk quota.

### I — JSON 10 KB có 1.000 cấp nested

Content byte limit 64 KiB nên không bị chặn.

**Đáp án:** Dùng Jackson `StreamReadConstraints.maxNestingDepth` và schema validation; limit bytes không thay parser depth/CPU/stack guardrail.

### J — MockWebServer 200, gzip checksum sai

Headers nhận tốt, body throw IOException cuối stream.

**Đáp án:** Không commit partial output hoặc coi 200 là business success. Classify decompress/transfer error, close/cleanup, safe retry/status lookup theo method.

### K — App đưa file stream vào `Flux<DataBuffer>` rồi `collectList()`

Developer gọi đây là streaming.

**Đáp án:** Flux source streaming nhưng collectList aggregate toàn bộ buffers; cần consumer ghi/parse từng chunk có quota và release.

### L — Body giới hạn 2 MiB, nhưng server gửi 1 byte/giây

Request treo lâu mà chưa chạm quota.

**Đáp án:** Size cap không thay overall deadline/idle timeout. Test slow trickle và cancellation.

### M — POST tạo reservation nhận response quá lớn

Server đã commit nhưng client local codec limit error.

**Đáp án:** Không retry POST với new key; reconcile qua operation ID/idempotency/status lookup và coi outcome unknown cho đến xác minh.

### N — Một RestClient config cap 512 KB nhưng vẫn nhận payload 50 MB

Code thực thi qua blocking JDK request factory và bodyToByteArray; Spring WebFlux codec property không chi phối.

**Đáp án:** Codec property của WebFlux không phải universal response body cap. Xác định actual transport/handler và áp bounded reader tại response stream.

### O — Codec limit error biến mất sau đổi WebClient

Mới dùng WebClient built thủ công với codec config khác; heap tăng đột ngột.

**Đáp án:** Kiểm effective builder/codec configuration. Không đánh giá “hết lỗi” là fix nếu default guardrail không còn và OOM risk tăng.

### P — CDN bật br thay gzip

JDK client app không có br decoder nhưng server vẫn gửi br.

**Đáp án:** Chỉ advertise encodings có hỗ trợ; validate Content-Encoding, reject/negotiation fallback theo contract, không parse compressed bytes như JSON.

### Q — HTTP response status 413

Client đang upload 100 MiB, provider chỉ cho 20 MiB.

**Đáp án:** Đây là request-body limit upstream, khác local oversized response. Chia upload/batch theo provider contract; không retry nguyên payload.

### R — Gzip raw count và decoded count giống nhau

Reactor Netty auto-decompress trước ứng dụng; interceptor đo bytes sau decoder và gán nhãn raw.

**Đáp án:** Metric instrumentation đặt sai tầng. Raw needs transport-level hook/proxy; đổi tên hoặc vị trí đo, không suy raw bytes từ decoded.

### S — File download báo thành công rồi checksum fail

Code move temp sang final path trước verify checksum.

**Đáp án:** Validate checksum/size/content contract trước atomic commit, xóa partial khi fail. Không publish corrupt file.

### T — 10.000 files nhỏ trong ZIP

Từng entry dưới 1 MiB, tổng vượt disk và inode quota.

**Đáp án:** Enforce per-entry + aggregate bytes + entry count + nested depth + disk/inode quota; streaming extract không đủ nếu thiếu total quotas.

## 25. Test matrix tối thiểu trước production

| Mã | Case | Input | Kỳ vọng |
| --- | --- | --- | --- |
| B01 | Body đúng limit | 1024 bytes, budget=1024 | PASS |
| B02 | Vượt 1 byte | 1025 bytes, budget=1024 | Local size exception |
| B03 | Body rỗng | 0 bytes | PASS nếu contract cho phép |
| B04 | Missing Content-Length | Chunked dài hơn limit | Counter reject |
| B05 | Length nhỏ hơn thực tế | Invalid HTTP framing | Protocol error, no partial commit |
| B06 | Length lớn hơn budget | Header báo 1 GiB, limit 1 MiB | Reject sớm khi có thể |
| B07 | Gzip nén tốt | 10 KiB → 10 MiB | Decoded budget reject |
| B08 | Gzip corrupt | Truncated/invalid trailer | Decode error, cleanup |
| B09 | Unknown compression | `Content-Encoding: br` unsupported | Explicit reject/no wrong JSON parse |
| B10 | Double decompression | Client auto-decompress + app decompressor | Không decode lần hai |
| B11 | JSON deep nesting | >64 levels | Parser-depth error |
| B12 | JSON giant string | >64 KiB token | Parser token-limit error |
| B13 | JSON many items | >business count cap | Business-validation error |
| B14 | WebClient codec limit | 128 KiB text, cap 32 KiB | `DataBufferLimitException` |
| B15 | WebClient streaming | 5 MiB chunks, total cap 1 MiB | Local reject + buffer release |
| B16 | Error body huge | HTTP 500 + 30 MiB HTML | No unbounded logging/aggregation |
| B17 | Slow trickle | 1 KiB/2s, total deadline 5s | Timeout/cancel, not hang |
| B18 | Response canceled | Mid-body cancel | Permit/stream/buffer cleanup |
| B19 | Full file download | Within quota | Checksum + atomic commit |
| B20 | Disk quota exceeded | Stream >disk cap | Partial deleted, no final file |
| B21 | File stream interrupted | IOException mid-download | No success/partial publish |
| B22 | Range resume mismatch | `Content-Range` wrong | Reject/resync, no corrupt append |
| B23 | ZIP nested bomb | Small archive, large extracted | Extract caps reject |
| B24 | Huge archive entry count | 10.000 entries | Total entries cap reject |
| B25 | Concurrent bodies | N requests near max | Heap/RSS/GC within budget |
| B26 | Retry after body breach | Local response too large | No blind retry amplification |
| B27 | POST response too large | POST side effect may commit | Reconcile, no new key |
| B28 | HTTP 413 upload | Provider rejects outbound request | Typed provider status, no identical resend |
| B29 | HTTPS redirect to large media | Unapproved origin | Redirect/security policy reject |
| B30 | Sensitive body logging | Fake marker in request/response | Logs/metrics do not expose marker |

### 25.1. Phân biệt test có thể chạy ở đơn vị nào

- B01–B03, B07–B08, B11–B13: unit tests trên bounded parser/decompressor.
- B04–B06, B09–B10, B14–B18: connector integration tests với MockWebServer/WireMock và actual client factory.
- B19–B24: storage/archive integration tests với temp filesystem và disk quotas trong isolated environment.
- B25–B27: load tests/fault injection có CPU/heap/GC/direct memory telemetry.
- B28–B29: provider/status/redirect contract tests; không dùng real expensive POST.
- B30: structured log/metric redaction tests với synthetic canary markers.

**Không** tuyên bố mạng/transport đã an toàn chỉ vì unit test `BoundedBodyReader` PASS. Đặc biệt, nếu connector tự decompress trước điểm đặt counter, cần test xác nhận decoded bytes thật sự bị chặn.

### 25.2. Thay đổi phiên bản cần chạy lại test

Khi nâng Spring Boot/WebFlux, Reactor Netty, Jackson, JDK, Apache HC5 hoặc OkHttp:

- Codec defaults hoặc `maxInMemorySize` customizers có thể đổi.
- Auto content decoding, transparent gzip hoặc error-body buffering có thể đổi.
- DataBuffer lifecycle và cancellation semantics có thể đổi.
- Parser default constraints có thể đổi.
- Behavior HTTP/2 multiplex/streaming có thể đổi.

Run connector integration suite trên **binary/config thực tế của production**, không chỉ test một WebClient built khác.

## 26. Checklist triển khai để không bị body lớn đánh sập dịch vụ

### 26.1. Contract và limits

- [ ] Xác định max body size theo từng endpoint/method, không dùng cap “tùy ý”.
- [ ] Phân biệt encoded bytes, decoded bytes, codec aggregate và DTO object graph.
- [ ] Có encoded limit khi cần và có thể quan sát raw transport.
- [ ] Có hard decoded byte limit sau mọi decompressor.
- [ ] Có parser max string/number/nesting/records/fields phù hợp format.
- [ ] Có max per-file, per-entry, total archive, nested depth và entry count nếu unpack.
- [ ] Có giới hạn concurrent downloads/uploads, queue size và maximum total operation time.
- [ ] Có temp disk quota/inode quota và data retention/cleanup policy.
- [ ] Không dựa duy nhất vào Content-Length, vì có thể thiếu/sai/đại diện compressed body.
- [ ] Có kiểm tra Content-Type/Content-Encoding và không tự giải nén hai lần.

### 26.2. Spring WebClient và codecs

- [ ] Xác định effective `maxInMemorySize` cho **WebClient bean đang chạy**.
- [ ] Không tăng `spring.codec.max-in-memory-size` toàn cục không kiểm soát.
- [ ] Hiểu `DataBufferLimitException` là local codec failure, không phải provider HTTP 413.
- [ ] Aggregation `bodyToMono(String/byte[]/DTO)` chỉ dùng với bounded payload.
- [ ] Không dùng `bodyToFlux(...).collectList()` cho unbounded streams.
- [ ] Mỗi `Flux<DataBuffer>` có ownership/release/cancel/discard được test.
- [ ] Bộ đếm decoded bytes per subscription, không dùng shared global counter.
- [ ] Tùy connector, biết body stream sau giải nén hay trước giải nén.
- [ ] Không dùng interceptors/filters full-buffer body để debug.
- [ ] Error body và `onStatus` path không bypass size limit.

### 26.3. JDK, RestClient, Apache HC5 và OkHttp

- [ ] JDK `BodyHandlers.ofString/ofByteArray` không dùng cho unbounded body.
- [ ] Với `ofInputStream()`, body được consume/close đúng owner.
- [ ] RestClient `exchange` đọc body trong callback và đóng sau khi xử lý.
- [ ] Apache HC5 entity streams được consume/close, compression phase được kiểm thử.
- [ ] OkHttp `Response` được đóng trong try-with-resources.
- [ ] OkHttp transparent gzip/Accept-Encoding behavior đã kiểm đúng version.
- [ ] Không lẫn compressed `Content-Length` với decoded body length.
- [ ] Header/error response parsing không cấp phát không giới hạn.
- [ ] Connection pool active/pending không tăng bất thường sau rejected body.

### 26.4. Timeouts, retry và correctness

- [ ] Overall deadline bao toàn thân response, không chỉ time-to-headers.
- [ ] Slow trickle không giữ stream vô hạn chỉ vì size chưa vượt cap.
- [ ] Cancellation propagate tới network, buffers, output file và permits.
- [ ] Retry GET download có checksum/Range/ETag validation khi resume.
- [ ] POST response body failure không kích hoạt duplicate side effect.
- [ ] 413 từ provider được phân biệt với local oversized response.
- [ ] Business status chỉ SUCCESS sau full body validation/commit.
- [ ] Partial page/file không bị coi là kết quả hoàn tất.

### 26.5. Observability và ứng phó

- [ ] Có metrics decoded/encoded sizes (nếu đo được đúng tầng) và limit rejections.
- [ ] Có full-body completion time và bytes/s theo traffic class.
- [ ] Có JVM heap, allocation, GC pause, direct/native memory và RSS.
- [ ] Có HTTP pool pending/active và in-flight stream/download counters.
- [ ] Có alert compound khi oversized errors gây SLO violation hoặc memory pressure.
- [ ] Logs/traces không chứa raw response body/signed URLs/PII.
- [ ] Có runbook chẩn đoán DataBufferLimitException vs heap OOM vs direct memory vs disk full.
- [ ] Có regression tests cho gzip bomb, chunked không length, large error body, cancel và ZIP extraction.
- [ ] Load test tính concurrency × buffers × object graph memory cost.
- [ ] Có rollback path nếu tăng per-client codec cap tạo GC/heap regression.

## 27. Lưu đồ xử lý sự cố body quá lớn

```mermaid
flowchart TD
    A["HTTP client body processing fails"] --> B{"Provider returned HTTP 413?"}
    B -- "Yes" --> C["Outbound request too large: API contract / upload batching"]
    B -- "No" --> D{"Spring DataBufferLimitException?"}
    D -- "Yes" --> E["Identify codec aggregation + effective maxInMemorySize"]
    E --> F{"Legitimate bounded aggregate?"}
    F -- "Yes" --> G["Tune per-client cap + measure concurrency/memory"]
    F -- "No / unbounded" --> H["Pagination / streaming + decoded quota"]
    D -- "No" --> I{"OOM / GC / RSS pressure?"}
    I -- "Yes" --> J["Heap allocation / object graph / direct buffers / queue"]
    I -- "No" --> K{"Decompression / parse error?"}
    K -- "Yes" --> L["Content-Encoding + raw/decoded budgets + JSON limits"]
    K -- "No" --> M{"Slow stream / disk / timeout?"}
    M -- "Yes" --> N["Deadline, disk quota, cancel/cleanup, pool hold"]
    M -- "No" --> O["Inspect transport error, malformed headers and traces"]
    C --> P["Verify goodput, no data loss and resource release"]
    G --> P
    H --> P
    J --> P
    L --> P
    N --> P
    O --> P
```

Lưu đồ mô tả hướng điều tra, không phải xác suất nguyên nhân. Một gzip bomb có thể gây cả codec error và heap/GC pressure; một slow response làm pool pending và disk quota issues. Luôn dùng thứ tự sự kiện và quan sát đúng tầng.

### 27.1. Sáu câu hỏi code review trước khi merge

1. **Body nào được phép lớn bao nhiêu?** Encoded, decompressed, aggregate và object graph budgets có định nghĩa riêng không?
2. **Nếu server không gửi Content-Length hoặc gửi chunked vô hạn**, client dừng ở đâu?
3. **Nếu gzip 20 KB nở thành 100 MB**, có decoded hard limit được kiểm thử không?
4. **Nếu WebClient codec ném DataBufferLimitException**, stream, DataBuffers và partial output có được cleanup không?
5. **Nếu HTTP 200 nhưng body corrupt/cancel/size exceeded**, business có bị đánh dấu success sai không?
6. **Nếu 100 requests đồng thời gần cap**, heap, direct memory, disk, HTTP pool và overall deadline có đủ headroom không?

## 28. Kết luận

**Body quá lớn, codec memory limit và dữ liệu sau giải nén** là ba khía cạnh liên quan nhưng không đồng nhất của một sự cố HTTP integration. Một response gzip nhỏ trên wire có thể trở thành JSON nhiều MB sau giải nén và object graph lớn hơn nữa; một body chunked không có Content-Length vẫn có thể tải vô hạn; một DataBufferLimitException là tín hiệu codec đã chặn aggregation, không có nghĩa provider gửi HTTP 413.

Thiết kế an toàn cần **nhiều hàng rào**: giới hạn bytes trên wire khi đo được, hard decoded-size cap sau content decoding, codec aggregation cap theo endpoint, parser token/nesting/record limits và concurrency/time/disk budgets. Với JDK HttpClient/RestClient/Apache HC5/OkHttp, dùng stream bounded, giữ response lifecycle rõ; với WebClient/Reactor Netty, hiểu `DataBuffer`, reference counting, backpressure, cancellation và vị trí auto-decompression. Với ZIP/archive, HTTP size limit không thể thay extraction quota.

Một incident được xử lý đúng khi ứng dụng có thể **phát hiện sớm, từ chối có phân loại, giải phóng tài nguyên, không công bố dữ liệu chưa hoàn tất và không retry gây duplicate side effects**. Tăng global `maxInMemorySize` hoặc `-Xmx` không phải mặc định; chuyển sang pagination, stream + quota và load test theo concurrency thường an toàn hơn khi payload không có trần ổn định.

**Nguyên tắc cuối:** đo và giới hạn dữ liệu ở đúng tầng mà nó có thể phình ra, kiểm chứng bằng test gzip/chunked/slow-body/cancellation, rồi theo dõi business goodput, heap/GC/RSS, HTTP pool và full-body completion. Một HTTP client đáng tin không chỉ nhận được response mà còn biết **bao nhiêu dữ liệu được phép nhận, khi nào phải dừng và làm thế nào để không mất tính đúng đắn của giao dịch**.
