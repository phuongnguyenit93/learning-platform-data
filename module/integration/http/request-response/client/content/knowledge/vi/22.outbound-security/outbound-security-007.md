# Giới hạn kích thước body, thời gian đọc và dữ liệu sau giải nén

Một HTTP client gọi đối tác bên ngoài có thể nhận HTTP 200 với header `Content-Length: 800`, nhưng response thực tế được gửi dạng chunked và kéo dài mãi. Một response khác có body gzip chỉ vài kilobyte nhưng sau giải nén nở thành hàng trăm megabyte. Một response JSON nhỏ lại chứa chuỗi cực dài hoặc cấu trúc lồng sâu làm parser tốn nhiều bộ nhớ/CPU. Nếu chỉ đặt `connectTimeout=2s` hoặc chỉ xem `Content-Length`, hệ thống vẫn có thể bị **cạn heap, nghẽn luồng xử lý, hết connection pool, tăng CPU và gián đoạn dịch vụ**.

Bài thuộc chương **Bảo mật đầu ra** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`, hướng đến thiết kế HTTP client tin cậy từ URI, header, method và response đến xác thực, timeout, retry, quản lý kết nối và kiểm thử mạng bất thường. Trọng tâm là bảo vệ **phía ứng dụng gọi HTTP** trước response không đáng tin: giới hạn kích thước body **trước và sau giải nén**, thời gian chờ và thời gian đọc toàn bộ body, số byte được buffer, độ phức tạp dữ liệu đã parse; phân biệt streaming hợp lệ với response cố tình giữ kết nối vô hạn.

> **Bất biến an toàn:** Mỗi outbound operation cần một ngân sách tài nguyên được xác định **trước request**: kích thước tối đa cho representation nhận vào, dữ liệu sau giải mã/giải nén, bộ nhớ/độ phức tạp parser, thời gian chờ đến byte đầu, thời gian đọc hoàn tất và deadline tổng. Không được tin các header do upstream tự khai báo để thay cho kiểm đếm bytes thực tế.

Các số liệu và tên API trong bài dùng để minh họa chính sách, **không phải giới hạn bắt buộc cho mọi hệ thống**. Các ví dụ sử dụng Java 17+, JDK `HttpClient` và Spring `WebClient`/Reactor Netty; cần kiểm tra phiên bản connector/codec đang dùng để biết chính xác tầng nào thực hiện giải nén.

## 1. Vì sao response từ outbound HTTP client là dữ liệu không đáng tin?

Ngay cả đối tác đã xác thực bằng TLS và dùng OAuth cũng có thể gặp lỗi ứng dụng, lỗi proxy hoặc bị khai thác. Response có thể đến từ:

- Nhà cung cấp ngoài tổ chức hoặc API có quyền thay đổi schema và tốc độ truyền.
- CDN, reverse proxy, API gateway, load balancer hoặc service mesh.
- Backend đã bị lỗi, deploy sai phiên bản hoặc service trả nội dung lớn ngoài dự kiến.
- Kẻ tấn công lợi dụng tham số tìm kiếm, upload, export để khiến API trả dữ liệu bất thường.
- Trang HTML lỗi của proxy thay cho JSON, stream chunked chưa kết thúc, gzip hỏng hoặc archive bomb.

**TLS giải quyết xác thực và tính bí mật/toàn vẹn đường truyền, không giới hạn số byte hợp lệ mà bên kia được gửi.** Status `200 OK` không bảo đảm payload nhỏ, parse được, hay hoàn tất trong thời gian hợp lý. Status `500` cũng không bảo đảm error body nhỏ.

Một hệ thống gọi API danh sách sản phẩm có thể chấp nhận JSON 500 KiB; nhưng một response `200` nở thành 300 MiB sau gzip là **vi phạm hợp đồng tài nguyên** và cần bị từ chối sớm, không đưa nguyên body vào heap.

### Ranh giới bảo vệ

```mermaid
flowchart TD
    A["Outbound GET /v1/products"] --> B["DNS / TCP / TLS / proxy"]
    B --> C["Nhận response headers"]
    C --> D{"Kiểm tra status, type, declared length/coding"}
    D -->|Không hợp lệ| E["Hủy/đóng response đúng vòng đời"]
    D -->|Hợp lệ| F["Đọc representation bytes có đếm quota"]
    F --> G["Giải nén content coding nếu có"]
    G --> H["Đếm decoded bytes, rate, deadline"]
    H --> I["Parse JSON/XML hoặc stream có giới hạn"]
    I --> J["Validation schema và business response"]
    F -->|Vượt raw cap| E
    H -->|Vượt decoded cap / timeout| E
    I -->|Vượt parser budget| E
```

Sơ đồ là **mô hình logic**. Trong client thực tế, giải nén có thể nằm **bên dưới** API `WebClient`/`RestClient`, nên hook nhìn thấy `DataBuffer` có thể đã là dữ liệu **sau giải nén**. Đặt quota tại tầng nào phải căn cứ vào bytes mà tầng đó thực sự quan sát.

## 2. Năm loại giới hạn cần phân biệt

| Giới hạn | Đơn vị | Chặn rủi ro gì? | Chưa bảo vệ điều gì? |
| --- | --- | --- | --- |
| **Encoded/representation byte cap** | Bytes trước content decompression | Gửi body truyền tải quá lớn | Gzip bomb có encoded body rất nhỏ |
| **Decoded byte cap** | Bytes sau xử lý `Content-Encoding` | Dữ liệu phình lớn sau gzip/br/deflate | Parser có thể tốn RAM/CPU hơn nhiều lần số bytes |
| **Buffer/memory cap** | Bytes in-memory tại một thời điểm | `byte[]`, `String`, aggregate buffers vượt heap | Tốn CPU hoặc thời gian xử lý vô hạn |
| **Parser complexity cap** | Depth, token/string/number length, object count | JSON/XML/nested structures, allocations | Slow network và compression bomb |
| **Time & throughput budget** | Milliseconds, bytes/second | TTFB chậm, drip-feed, read-block vô hạn | Body nhỏ nhưng malformed hoặc parser không hợp lệ |

Thực tế có thể cần thêm **tổng số response bytes trên một logical operation có retry**, **số kết nối/concurrent downloads**, **giới hạn disk spool**, **tỷ lệ nén giải nén** và **quota theo tenant/provider**.

### Ví dụ ngân sách minh họa theo endpoint

| Loại response | Encoded cap | Decoded cap | Buffer/parse | Deadline tổng |
| --- | ---: | ---: | --- | ---: |
| Health/metadata JSON | 128 KiB | 256 KiB | 256 KiB; JSON depth ≤32 | 3 s |
| Chi tiết sản phẩm JSON | 512 KiB | 2 MiB | 2 MiB; JSON depth ≤64 | 5 s |
| Trang danh sách phân trang | 2 MiB | 8 MiB | Không giữ cả danh sách nếu có thể stream | 10 s |
| Error body từ đối tác | 32 KiB | 64 KiB | Log đã redaction ≤2 KiB | Theo deadline request |
| Export CSV được phê duyệt | Theo contract, ví dụ 64 MiB | Theo contract, ví dụ 256 MiB | Stream xuống file với disk quota | Phụ thuộc SLA |
| SSE/long-lived event stream | Per-event cap | Per-event cap | Queue/buffer hữu hạn | Kết nối có lifetime/idle policy riêng |

`KiB = 1024 bytes; MiB = 1024 KiB.` Những trị số trên chỉ để thiết kế policy; đừng copy vào code mà không tính throughput, response schema, nhu cầu stream và tài nguyên thực tế.

**Không nên đặt một `MAX_RESPONSE_BYTES` toàn hệ thống cho mọi endpoint.** Một ảnh 8 MiB hợp lệ cần policy khác với error JSON 32 KiB; stream SSE không thể dùng deadline hoàn tất trong 5 giây giống REST JSON. Mỗi exception phải được phê duyệt, theo route/operation, không lấy từ header mà phía upstream cung cấp.

## 3. Đừng nhầm `Content-Length`, `Transfer-Encoding` và `Content-Encoding`

HTTP có nhiều lớp mã hóa khác nhau:

```text
JSON gốc (decoded):              20 MiB
     |
     | Content-Encoding: gzip
     v
Gzip representation bytes:        80 KiB
     |
     | HTTP/1.1 Transfer-Encoding: chunked (nếu dùng)
     v
HTTP message chunks + framing:    80 KiB + overhead
     |
     | TLS records, TCP/IP
     v
Bytes thực trên mạng:             lớn hơn payload với overhead
```

- **`Content-Length`** mô tả số octets của representation/message content theo HTTP framing áp dụng; khi content coding gzip được dùng, length thông thường là **kích thước content đã nén**, không phải decoded JSON.
- **`Transfer-Encoding: chunked`** là framing của HTTP/1.1; client thường bỏ chunk headers/trailers trước khi trao content stream cho ứng dụng. Không dùng chunk count để ước lượng decoded size.
- **`Content-Encoding: gzip`** là metadata về representation content coding. Sau khi giải mã, số byte có thể tăng rất lớn.
- **`Accept-Encoding`** là request header thương lượng content coding mong muốn; **không phải** hàng rào giới hạn vì server/proxy có thể gửi response trái kỳ vọng hoặc thay đổi coding.
- Với **HTTP/2**, framing bằng DATA frames, không dùng chunked transfer coding kiểu HTTP/1.1. Vẫn cần đếm body bytes và giới hạn decoded payload.

### Vì sao `Content-Length` chỉ là kiểm tra sớm?

Có thể từ chối nhanh khi header công bố `Content-Length` hợp lệ và vượt encoded cap, nhưng:

1. Header có thể vắng mặt, ví dụ stream chunked hoặc HTTP/2 không công bố length.
2. Body có thể đến từ upstream/gateway không tuân hợp đồng; không nên tin header là quota duy nhất.
3. Với gzip, `Content-Length = 80 KiB` vẫn có thể nở thành 20 MiB.
4. Đối với proxy giải nén trước client, header có thể đã được proxy bỏ hoặc sửa; quota phải đo đúng bytes nhìn thấy.
5. Header không hợp lệ, trùng hoặc mâu thuẫn phải để HTTP stack từ chối/chuẩn hóa theo RFC; **không tự parse framing nguy hiểm** trong business code.

Ngoài việc so với header, client **luôn phải đếm thực tế** những byte đã nhận, và chặn ngay khi vượt ngưỡng. Một stream không biết trước kích thước vẫn phải bị chặn được mà không cần đọc đến EOF.

### Content codings cũng là input không đáng tin

Những response có thể gặp:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Content-Length: 81920
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: br
```

Nếu client chỉ hỗ trợ gzip mà server gửi `br`, đừng bỏ qua header rồi parse compressed bytes như JSON. Từ chối content coding không hỗ trợ theo contract hoặc cấu hình decoder có policy/giới hạn tương ứng. Các content codings xếp chồng nhau phải được xử lý theo **đúng thứ tự giải mã ngược**, không giả định mọi ứng dụng chỉ gặp một lớp. Trong policy nghiêm ngặt, có thể **từ chối stacked codings** nếu API không cần chúng.

Với các API chỉ cần JSON nhỏ, gửi `Accept-Encoding: identity` có thể giảm rủi ro transport tự giải nén, nhưng vẫn phải đếm bytes vì upstream có thể bỏ qua negotiation. Không tắt bảo vệ chỉ vì request gửi `identity`.

## 4. Nén tỷ lệ cao và decompression bomb

Một `gzip bomb` có thể chứa nhiều đoạn dữ liệu lặp lại. Để truyền 1 MiB decoded, server chỉ cần một tỷ lệ encoded nào đó; với dữ liệu cực kỳ dễ nén, chênh lệch có thể lớn bất thường.

```text
Compressed body:        12 KiB
Decoded body:            48 MiB
Expansion ratio:       4096 : 1

Nếu chỉ kiểm tra Content-Length <= 1 MiB:     PASS (sai kỳ vọng bảo vệ)
Nếu đếm decoded bytes và limit 4 MiB:        BLOCK sớm
```

**Decoded byte cap là tuyến phòng thủ chính** để bảo vệ đầu ra từ decoder. **Expansion-ratio cap** có thể bổ sung cảnh báo/chặn, nhưng không thay thế decoded cap:

- Dữ liệu nhỏ có thể đạt tỷ lệ nén rất cao hoàn toàn hợp lệ.
- Tỷ lệ `decoded/encoded` khi encoded size gần 0 không ổn định.
- Một body encoded rất lớn với ratio thấp vẫn có thể quá tải memory/disk.
- Nested archive/compression có thể cần nhiều lớp quota và giới hạn số entries/depth.
- Decoder có thể dùng CPU đáng kể trước khi sinh ra nhiều output; cũng cần **deadline/CPU/concurrency budget**.

Có thể thiết kế rule bổ sung: chỉ tính expansion ratio khi đã đọc tối thiểu 4 KiB encoded và đã có đủ thống kê, từ chối khi decoded bytes vượt **một ngưỡng tuyệt đối** hoặc tỷ lệ cao bất thường so với policy endpoint. Số 4 KiB chỉ là ví dụ để tránh false positive cho response quá nhỏ; hành vi phải được kiểm thử với payload hợp lệ.

### Nested compression và định dạng archive

`Content-Encoding: gzip` (HTTP content coding) **khác** một file `.zip` hoặc `.tar.gz` được gửi dưới `application/zip` hoặc `application/octet-stream`.

Với archive import/export:
- Giới hạn **compressed file bytes**.
- Giới hạn **tổng kích thước đã giải nén của mọi entries**, không chỉ kích thước từng entry.
- Giới hạn **số entries, độ sâu lồng nhau và thời gian giải nén**.
- Chống path traversal (`../`), symlinks không mong muốn và overwrite file khi extract.
- Stream extraction; tránh giải nén toàn bộ vào RAM hoặc một thư mục không có disk quota.

Một API download ZIP 2 MiB có thể có tổng entries >1 GiB; bảo vệ gzip HTTP layer không tự bảo vệ bước extract archive sau đó. Phân biệt hai giai đoạn để không vô tình nới rộng decoded quota chỉ vì file được nén hợp lệ.

## 5. Mô hình policy gắn với operation, không lấy từ response

Một thiết kế nên có cấu hình an toàn cho từng outbound route:

```java
import java.time.Duration;
import java.util.Set;

record ResponseBudget(
        long maxEncodedBytes,
        long maxDecodedBytes,
        int maxBufferBytes,
        int maxJsonDepth,
        Duration maxTimeToFirstByte,
        Duration maxIdleBetweenReads,
        Duration totalDeadline,
        Set<String> allowedContentCodings) {
    ResponseBudget {
        if (maxEncodedBytes <= 0 || maxDecodedBytes <= 0
                || maxBufferBytes <= 0 || maxJsonDepth <= 0
                || maxTimeToFirstByte.isNegative()
                || maxTimeToFirstByte.isZero()
                || maxIdleBetweenReads.isNegative()
                || maxIdleBetweenReads.isZero()
                || totalDeadline.isNegative()
                || totalDeadline.isZero()) {
            throw new IllegalArgumentException("Invalid response budget");
        }
        allowedContentCodings = Set.copyOf(allowedContentCodings);
    }
}
```

`ResponseBudget` là **minh họa policy**, không tự cài đặt timeout/byte counting. Việc record chứa một giới hạn không có nghĩa HTTP stack đang thực thi giới hạn đó. Cần wiring ở **đúng tầng** (transport, decompressor, codec, parser) và tests chứng minh.

Một cấu hình theo endpoint có thể là:

```yaml
outbound:
  partners:
    inventory:
      max-encoded-bytes: 1048576
      max-decoded-bytes: 4194304
      max-buffer-bytes: 2097152
      max-json-depth: 64
      time-to-first-byte: 3s
      idle-read-timeout: 2s
      total-deadline: 6s
      allowed-content-codings: [identity, gzip]
```

Các hạn mức được chọn **trước khi gọi** theo danh tính provider/operation; không để upstream gửi `X-Allow-Max-Bytes` hoặc một error message rồi tự nâng ngưỡng. Giới hạn phải ổn định qua retry, và tổng dữ liệu nhận qua **mọi HTTP attempts** cũng có thể cần ngân sách riêng.

### Tách nhóm lỗi ngay trong domain layer

- `UPSTREAM_BODY_TOO_LARGE`: số bytes thực vượt cap.
- `UPSTREAM_DECODED_BODY_TOO_LARGE`: dữ liệu sau giải nén vượt cap.
- `UPSTREAM_UNSUPPORTED_CONTENT_CODING`: Content-Encoding không hỗ trợ/không được phép.
- `UPSTREAM_READ_TIMEOUT`: quá thời gian chờ/đọc.
- `UPSTREAM_MALFORMED_BODY`: gzip lỗi, JSON/XML không parse được hoặc sai contract.
- `UPSTREAM_RESOURCE_EXHAUSTED`: parser/CPU/memory/concurrency budget bị chặn.

Đừng ánh xạ tự động các lỗi trên thành HTTP `413 Payload Too Large` để trả cho caller: 413 thường nói **request của caller** quá lớn. Nếu hệ thống là gateway, có thể chọn một mã `502`/`504` hoặc domain error khác theo contract; phân biệt upstream response invalid với upstream timeout, và **không đưa error body không giới hạn** vào response gửi caller.


## 6. Đọc body bằng JDK `HttpClient` mà không buffer vô hạn

Mẫu sau áp dụng cho **API JSON nhỏ**. Nó đọc HTTP response bằng `BodyHandlers.ofInputStream()`, chặn content coding không hỗ trợ, đếm bytes **đầu vào gzip** và **đầu ra sau giải nén**, rồi mới tạo `byte[]`. Lệnh `read()` sẽ dừng khi vượt quota thay vì gọi `BodyHandlers.ofByteArray()` hoặc `InputStream.readAllBytes()` vô giới hạn.

### Wrapper đếm bytes có giới hạn

```java
import java.io.FilterInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.util.Objects;

final class ResponseLimitExceededException extends IOException {
    ResponseLimitExceededException(String stage, long maximum) {
        super(stage + " exceeded " + maximum + " bytes");
    }
}

final class LimitedInputStream extends FilterInputStream {
    private final long limit;
    private final String stage;
    private long seen;

    LimitedInputStream(InputStream input, long limit, String stage) {
        super(Objects.requireNonNull(input));
        if (limit <= 0 || limit == Long.MAX_VALUE) {
            throw new IllegalArgumentException("Invalid byte limit");
        }
        this.limit = limit;
        this.stage = stage;
    }

    @Override
    public int read() throws IOException {
        byte[] single = new byte[1];
        int n = read(single, 0, 1);
        return n == -1 ? -1 : (single[0] & 0xff);
    }

    @Override
    public int read(byte[] destination, int offset, int length)
            throws IOException {
        Objects.checkFromIndexSize(offset, length, destination.length);
        if (length == 0) {
            return 0;
        }

        // Đọc tối đa remaining + 1 bytes để biết khi nào vượt cap.
        // Tránh việc đọc thừa cả buffer lớn ở sát giới hạn.
        long remaining = limit - seen;
        int requested = (int) Math.min((long) length, remaining + 1L);
        int n = in.read(destination, offset, requested);

        if (n > remaining) {
            throw new ResponseLimitExceededException(stage, limit);
        }
        if (n > 0) {
            seen += n;
        }
        return n;
    }

    long bytesSeen() {
        return seen;
    }
}
```

Ở ngưỡng chính xác, wrapper thử đọc **một byte tiếp theo** để phân biệt EOF hợp lệ với overflow. Khi có byte vượt, nó ném exception ngay; kết nối/stream phải được đóng/cancel. Wrapper này đếm bytes ứng dụng nhìn thấy trong stream, **không** đếm TLS record/TCP overhead, HTTP/1.1 chunk framing hoặc proxy hops bên ngoài HTTP client.

Một API khác có thể triển khai `skip()` hoặc `transferTo()` trên stream; nếu cung cấp wrapper dùng chung, cần kiểm thử các đường đọc/skip để bảo đảm không bypass quota. Ví dụ chỉ dùng `read()`/`read(byte[])` của wrapper trong luồng dưới đây.

### Chặn encoded và decoded body

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Locale;
import java.util.zip.GZIPInputStream;

final class BoundedJdkJsonFetcher {
    static final long RAW_CAP = 1L * 1024 * 1024;
    static final long DECODED_CAP = 4L * 1024 * 1024;

    // Tái sử dụng client/connection pool, không tạo HttpClient mỗi request.
    private static final HttpClient HTTP = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

    static byte[] fetch(URI fixedApprovedUri) throws Exception {
        HttpRequest request = HttpRequest.newBuilder(fixedApprovedUri)
                .header("Accept", "application/json")
                .header("Accept-Encoding", "gzip")
                .timeout(Duration.ofSeconds(5))
                .GET()
                .build();

        HttpResponse<InputStream> response = HTTP.send(
                request, HttpResponse.BodyHandlers.ofInputStream());

        try (InputStream networkBody = response.body()) {
            if (response.statusCode() < 200 || response.statusCode() >= 300) {
                // Error response phải có policy/cap riêng, xem mục 10.
                throw new IOException("Unexpected upstream HTTP status: "
                        + response.statusCode());
            }
            long announced = response.headers()
                    .firstValueAsLong("Content-Length").orElse(-1L);
            if (announced > RAW_CAP) {
                throw new ResponseLimitExceededException(
                        "encoded(Content-Length)", RAW_CAP);
            }

            var codings = response.headers().allValues("Content-Encoding");
            if (codings.size() > 1) {
                throw new IOException("Multiple content codings are not allowed");
            }
            String coding = (codings.isEmpty() ? "identity" : codings.get(0))
                    .trim().toLowerCase(Locale.ROOT);
            if (!coding.equals("identity") && !coding.equals("gzip")) {
                throw new IOException("Unsupported content coding");
            }

            LimitedInputStream encoded = new LimitedInputStream(
                    networkBody, RAW_CAP, "encoded");

            InputStream decoded = coding.equals("gzip")
                    ? new GZIPInputStream(encoded, 8192)
                    : encoded;

            // Đây là response nhỏ đã được cho phép BUFFER.
            // decoded cap là giới hạn từ policy, không từ server.
            try (InputStream bounded = new LimitedInputStream(
                    decoded, DECODED_CAP, "decoded")) {

                ByteArrayOutputStream output =
                        new ByteArrayOutputStream(8192);
                byte[] chunk = new byte[8192];
                int n;
                while ((n = bounded.read(chunk)) != -1) {
                    output.write(chunk, 0, n);
                }
                return output.toByteArray();
            }
        }
    }
}
```

**Phạm vi bảo đảm thực tế:**

- Khi JDK HTTP client trao raw `Content-Encoding: gzip` bytes cho `ofInputStream()`, `encoded` đếm representation nén; `GZIPInputStream` giải nén; `bounded` đếm output. Phải **test với chính transport/phiên bản** đang dùng: một interceptor, proxy hay HTTP implementation khác có thể giải nén trước tầng bạn nhìn thấy.
- `Content-Length` dùng để **fail fast** khi khai báo quá lớn; hai `LimitedInputStream` mới cưỡng chế byte caps trên dữ liệu thực.
- Đoạn mã **đệm toàn bộ decoded body** trong `ByteArrayOutputStream`, nên chỉ phù hợp body nhỏ theo budget. `toByteArray()` có thể tạo thêm bản sao trong heap. Với file lớn, dùng streaming xuống disk quota/streaming parser thay vì trả một `byte[]` lớn.
- Một số giao diện HTTP stack có thể đã loại chunk framing. “Encoded cap” ở đây không đo tổng byte ở card mạng.
- `HttpRequest.timeout(...)` với `BodyHandlers.ofInputStream()` **không được coi là một deadline tuyệt đối đảm bảo cho toàn bộ thời gian application đọc body**. Cần thêm timeout đọc ở transport, cancellable operation và deadline tổng.
- Không đưa một URL tùy ý từ người dùng vào `fixedApprovedUri`; kiểm tra HTTPS scheme, host/port allowlist, redirects/SSRF và TLS trước khi gửi.

### Tại sao không gọi `readAllBytes()` rồi mới kiểm tra?

```java
// Anti-pattern: byte[] đã được cấp phát trước khi kiểm tra.
// Nếu upstream stream vô hạn/giải nén quá lớn, heap có thể cạn trước if.
byte[] all = response.body().readAllBytes();
if (all.length > MAX_ALLOWED) {
    throw new IllegalStateException("Too large");
}
```

**Kiểm tra sau khi cấp phát là quá muộn.** Ngay cả khi `Content-Length` công bố 1 KiB, một stream chunked hoặc gzip không đúng hợp đồng vẫn có thể trả nhiều dữ liệu hơn. Luôn dùng **bounded read/bounded parser** trước khi materialize.

## 7. Chặn body chậm: connect timeout, time-to-first-byte, idle-read và total deadline

Giới hạn byte không chống được một upstream gửi **một byte mỗi 10 giây**. Nó có thể giữ một connection, event loop hoặc thread cho tới khi application chết vì cạn tài nguyên mà chưa bao giờ vượt byte cap.

Một operation HTTP có nhiều khoảng thời gian:

```text
Start
  |-- DNS lookup ---------------------------------|
  |-- acquire connection/pool wait --------------|
  |-- TCP connect + proxy CONNECT ---------------|
  |-- TLS handshake ------------------------------|
  |-- send headers/body --------------------------|
  |-- wait for response headers / first byte ----|
  |-- read body (có thể nhỏ giọt) ----------------|----|
  |-- decompress, decode JSON -------------------------|
Finish
<---------------- TOTAL DEADLINE --------------------->
```

Trong thực tế các giai đoạn có thể chồng nhau và implementation-specific; không phải mọi API timeout ánh xạ đúng một hộp. Thiết kế nên xác định:

| Đồng hồ | Đối tượng đo | Điều dễ nhầm |
| --- | --- | --- |
| Connection acquire timeout | Đợi thuê connection từ pool | Không phải thời gian TCP connect |
| Connect timeout | Bước mở kết nối TCP (và có thể proxy tùy transport) | Không bảo đảm gồm DNS/TLS |
| TLS handshake timeout | Hoàn tất TLS trước HTTP | Không phải timeout body |
| Response/headers/TTFB timeout | Đợi response đầu tiên hoặc tiến triển theo định nghĩa transport | Không nhất thiết bao phủ toàn bộ decoded body |
| Read/idle timeout | Không có tiến triển đọc trong một khoảng thời gian | Nếu mỗi giây có 1 byte, idle timer có thể không hết |
| Absolute total deadline | Toàn bộ logical operation, gồm attempts và backoff | Không thể thay bằng một `readTimeout` |
| Decode/parse CPU budget | CPU và resources sau khi nhận bytes | Network timeout không tự giới hạn parser |

### Thiết kế ít nhất ba điều kiện dừng

1. **Time-to-first-byte/headers bound** để chặn server giữ connection trước khi gửi response.
2. **Idle/read-progress bound** để chặn server ngừng truyền giữa body.
3. **Absolute deadline** từ bắt đầu operation đến khi body/parse hoàn tất, để chặn kiểu “nhỏ giọt mãi không bao giờ idle”.

Nếu cần chống very-slow drip-feed hiệu quả hơn, có thể áp **minimum sustained throughput** trong cửa sổ đủ dài, kết hợp grace period và kích thước nhỏ: một response 32 byte không cần đạt 1 MiB/s. Chọn threshold theo SLA, network conditions và loại response, tránh chặn nhầm slow clients/export hợp lệ.

### Cẩn thận với JDK `HttpClient` stream blocking

JDK `HttpClient.send(..., BodyHandlers.ofInputStream())` có thể trả object response sau headers trong khi body còn đang được đọc từ `InputStream`. Vì vậy `HttpRequest.timeout(Duration.ofSeconds(5))` **không phải bằng chứng** toàn bộ `InputStream.read()` sẽ tự dừng trong 5 giây.

Một cách vận hành cần thực hiện **deadline ở tầng điều phối**: đặt toàn bộ send + read + parse vào task có thể cancel, đến deadline phải hủy task và **close body stream** để giải phóng connection (khả năng ngắt blocking read phải được test theo JDK/socket), sau đó ngừng retries. Không chạy `Thread.interrupt()` đơn lẻ rồi mặc định nó luôn giải phóng mọi blocking socket ngay lập tức. Với servlet/thread-per-request, dùng I/O timeout của transport và thread pool hữu hạn; với reactive stack, dùng cancellation ở publisher và connection provider giới hạn concurrency.

### Reactor Netty có nhiều loại timeout độc lập

Với `WebClient` trên Reactor Netty:

- `ConnectionProvider.pendingAcquireTimeout(...)`: chờ thuê connection.
- `HttpClient.option(ChannelOption.CONNECT_TIMEOUT_MILLIS, ...)`: TCP connect.
- `HttpClient.secure(...handshakeTimeout...)`: TLS handshake khi HTTPS.
- `HttpClient.responseTimeout(...)`: timeout response/read theo định nghĩa Reactor Netty, **không phải deadline tuyệt đối của toàn operation**.
- `.timeout(Duration...)` trên Reactor publisher bao ngoài HTTP read/parse: chặn elapsed duration của publisher ấy, bao gồm thời gian đọc dữ liệu nếu publisher chỉ hoàn tất sau khi body được tiêu thụ.
- Cần đo DNS và mọi retries/backoff trong deadline tổng phù hợp, không cho lớp khác reset đồng hồ.

## 8. Spring `WebClient`: codec buffer cap và streaming quota

Spring `WebClient` cung cấp `ExchangeStrategies` để cấu hình `maxInMemorySize` cho các codecs có buffering. Nó giúp chặn một số response body lớn khi gọi `bodyToMono(String.class)` hoặc deserialize thành object, nhưng **không phải** cap mạng/decoded bytes duy nhất cho mọi cách sử dụng WebClient.

```java
import org.springframework.web.reactive.function.client.ExchangeStrategies;
import org.springframework.web.reactive.function.client.WebClient;

int maxBuffer = 2 * 1024 * 1024;

ExchangeStrategies strategies = ExchangeStrategies.builder()
        .codecs(configurer -> configurer.defaultCodecs()
                .maxInMemorySize(maxBuffer))
        .build();

WebClient client = WebClient.builder()
        .baseUrl("https://api.inventory.example")
        .exchangeStrategies(strategies)
        .build();
```

**Điều được bảo vệ:** các codecs dùng `maxInMemorySize` để giới hạn quá trình gom/buffer dữ liệu theo semantics của codec, thường ném `DataBufferLimitException` khi vượt giới hạn.

**Điều không được phép suy ra:** mọi publisher hoặc streaming response đều chỉ đọc tối đa 2 MiB. Ví dụ `bodyToFlux(DataBuffer.class)` có thể chuyển hàng gigabyte thành các buffer nhỏ mà **không vượt trần in-memory per buffer**; downstream phải tự đếm tổng bytes. Với JSON decoding thành một dòng các objects, cũng cần tính tổng tài nguyên/objects theo operation, không chỉ từng object.

### Gom response nhỏ bằng quota ở downstream

Nếu endpoint có response nhỏ, dùng `DataBufferUtils.join(Publisher<DataBuffer>, maxByteCount)` để giới hạn tổng bytes khi gom body. Ví dụ:

```java
import java.time.Duration;

import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import org.springframework.web.reactive.function.client.ClientResponse;
import org.springframework.web.reactive.function.client.WebClient;

import reactor.core.publisher.Mono;

final class BoundedWebClientReader {
    private static final int MAX_DECODED = 4 * 1024 * 1024;

    static Mono<byte[]> fetch(WebClient client) {
        return client.get()
                .uri("/v1/products?page=1")
                .exchangeToMono(response -> {
                    if (!response.statusCode().is2xxSuccessful()) {
                        return Mono.error(new IllegalStateException(
                                "Upstream returned status "
                                + response.statusCode().value()));
                    }

                    return DataBufferUtils.join(
                            response.bodyToFlux(DataBuffer.class),
                            MAX_DECODED)
                            .map(joined -> {
                                try {
                                    byte[] bytes =
                                            new byte[joined.readableByteCount()];
                                    joined.read(bytes);
                                    return bytes;
                                } finally {
                                    DataBufferUtils.release(joined);
                                }
                            })
                            .doOnDiscard(
                                    DataBuffer.class, DataBufferUtils::release);
                })
                .timeout(Duration.ofSeconds(6));
    }
}
```

Ở đây `join(..., MAX_DECODED)` giới hạn **bytes trong DataBuffer stream được WebClient cung cấp**. Khi Reactor Netty đã giải nén gzip trước tầng này, nó là giới hạn **decoded bytes**. Nếu không bật auto-decompression hoặc connector trả encoded bytes, nó chỉ đếm encoded bytes: **không được dán nhãn “decoded cap” nếu chưa kiểm tra tầng giải nén thực**.

`DataBufferUtils.join` có trách nhiệm giải phóng các DataBuffers đã tích lũy khi error/cancel theo contract của Spring; đoạn `finally release(joined)` giải phóng buffer tổng hợp sau khi chuyển bytes ra mảng. Khi lập trình reactive, cần kiểm tra cancellation và leak detection với phiên bản Spring/Reactor cụ thể; đừng giữ pooled `DataBuffer` sau khi downstream đã release.

Lưu ý khi status không phải 2xx: mẫu trả lỗi không đọc body; với `exchangeToMono`, WebClient sẽ xử lý release unconsumed response body khi publisher hoàn tất theo contract. Nếu cần **đọc error body có giới hạn**, phải xử lý riêng; không dùng `bodyToMono(String.class)` không hạn mức trên các exception paths.

### Cấu hình Reactor Netty cùng total deadline

```java
import java.time.Duration;
import io.netty.channel.ChannelOption;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

ConnectionProvider pool = ConnectionProvider.builder("inventory-outbound")
        .maxConnections(40)
        .pendingAcquireTimeout(Duration.ofSeconds(1))
        .build();

HttpClient transport = HttpClient.create(pool)
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 2000)
        .responseTimeout(Duration.ofSeconds(3));

WebClient webClient = WebClient.builder()
        .baseUrl("https://api.inventory.example")
        .clientConnector(new ReactorClientHttpConnector(transport))
        .exchangeStrategies(strategies)
        .build();
```

Đây là cấu hình minh họa, `strategies` là đối tượng đã tạo ở trên. Timeout 3 giây ở transport **không thay** `Mono.timeout(6s)` cho toàn pipeline. Nếu TLS handshake cần bound riêng, thêm ở `secure(...)`; nếu operation có retry, đặt deadline tổng **ngoài toàn pipeline retry** thay vì mỗi attempt.

## 9. Vì sao giới hạn bytes sau giải nén cần đặt đúng tầng?

Nhiều HTTP libraries hỗ trợ transparent gzip decompression:

- Transport có thể tự gửi `Accept-Encoding: gzip`.
- Transport có thể giải nén và loại/sửa `Content-Encoding`, `Content-Length` trước khi đưa body cho ứng dụng.
- Một HTTP proxy có thể giải nén hoặc nén lại ngay trên đường đi, khiến bytes ở client khác bytes trên origin.
- Một custom response interceptor/filter có thể giải nén **lần nữa** nếu không biết transport đã làm; điều này có thể gây lỗi dữ liệu.

Cần tự trả lời:

| Tầng quan sát | Nó nhìn bytes gì? | Có thể dùng làm limit nào? |
| --- | --- | --- |
| TCP/TLS socket | TLS records hoặc raw decrypted HTTP bytes, tùy instrumentation | Network traffic/throughput; không trực tiếp là body decoded |
| HTTP framing decoder | Representation bytes sau bỏ HTTP framing | Encoded representation cap trước content decoding |
| Gzip/deflate/br decoder | Encoded input và decoded output | Hai cap, nếu instrumentation kiểm soát cả hai |
| Spring `DataBuffer` sau transparent decoder | Thường đã decoded, phụ thuộc connector | Post-decompression cap, không nhất thiết encoded cap |
| Jackson/JSON/XML parser | Các tokens/objects sau decoded bytes | Parser depth, value lengths, allocations |
| Business layer | Objects được ánh xạ | Schema, row count, business constraints |

Một wrapper được đặt **sau** Netty transparent decompression không thể quay ngược lại đo số compressed bytes trên wire. Nếu cả hai caps là bắt buộc (ví dụ vì chi phí băng thông hoặc chống gzip bomb có metrics), phải đặt **một counter trước decoder và một counter sau decoder**, hoặc chọn transport mode cho phép ứng dụng tự giải nén như ví dụ JDK.

Không tự nhận “đã chống zip bomb” chỉ vì có `maxInMemorySize=2MiB`: giới hạn bộ nhớ của codec và giới hạn tổng decoded response không nhất thiết tương đương trong mọi pipeline.


## 10. Error body cũng cần cap: 4xx/5xx có thể nguy hiểm hơn 2xx

Một upstream lỗi có thể trả HTML error page vài megabyte, một stack trace chứa thông tin nhạy cảm hoặc body gzip bị hỏng. Nhiều code paths chỉ giới hạn **success body**, nhưng khi nhận status 500 lại gọi `response.bodyToMono(String.class)` hoặc `getResponseBodyAsString()` rồi ghi vào log. Đây là lỗ hổng tài nguyên và có thể làm lộ token/PII.

Tách giới hạn giữa **success** và **error**:

| Response | Cách xử lý |
| --- | --- |
| `200/201` với JSON hợp lệ | Theo decoded cap/schema của endpoint |
| `204/304` hoặc HEAD | Không mong đợi response body theo HTTP semantics; xử lý framing đúng, không tự đọc vô hạn |
| `400/422` validation error | Chỉ đọc error body nhỏ theo quota; không log payload nhạy cảm |
| `401/403` | Phân loại auth và quyền; không in `Authorization` hay raw error response |
| `429/503` | Đọc `Retry-After` từ header; error-body parser có quota |
| `502/504` từ proxy | Có thể là HTML, text hoặc JSON; không giả định provider schema |
| `200` nhưng sai `Content-Type` | Từ chối/validate theo contract và policy, không đưa dữ liệu tùy ý vào parser |

### Ví dụ WebClient: đọc error body có cap riêng

Với một endpoint trả object thành công, nhưng error body phải ở mức nhỏ, dùng `exchangeToMono` và nhánh status riêng:

```java
import java.time.Duration;

import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

final class SafeErrorReader {
    private static final int MAX_ERROR_BYTES = 64 * 1024;
    private static final int MAX_SUCCESS_BYTES = 2 * 1024 * 1024;

    static Mono<byte[]> call(WebClient client) {
        return client.get()
                .uri("/v1/stock/SKU-42")
                .exchangeToMono(response -> {
                    if (!response.statusCode().is2xxSuccessful()) {
                        int status = response.statusCode().value();
                        // Đọc tối đa 64 KiB, release body rồi ném lỗi.
                        // Nếu body rỗng, vẫn ném đúng HTTP status error.
                        return DataBufferUtils.join(
                                response.bodyToFlux(DataBuffer.class),
                                MAX_ERROR_BYTES)
                                .doOnNext(DataBufferUtils::release)
                                .then(Mono.<byte[]>error(
                                        new UpstreamHttpStatusException(status)));
                    }

                    return DataBufferUtils.join(
                            response.bodyToFlux(DataBuffer.class),
                            MAX_SUCCESS_BYTES)
                            .map(buffer -> {
                                try {
                                    byte[] content =
                                            new byte[buffer.readableByteCount()];
                                    buffer.read(content);
                                    return content;
                                } finally {
                                    DataBufferUtils.release(buffer);
                                }
                            })
                            .defaultIfEmpty(new byte[0])
                            .doOnDiscard(
                                    DataBuffer.class, DataBufferUtils::release);
                })
                .timeout(Duration.ofSeconds(5));
    }

    static final class UpstreamHttpStatusException
            extends RuntimeException {
        UpstreamHttpStatusException(int status) {
            super("Upstream HTTP status: " + status);
        }
    }
}
```

Ví dụ đặt **trần theo nhánh** và chỉ trả về success bytes. Nếu status error body lớn hơn 64 KiB, việc đọc sẽ thất bại sớm vì `DataBufferUtils.join` vượt giới hạn; application nên ánh xạ thành lỗi “upstream error body too large” theo contract, thay vì cố đọc thêm để “lấy thông điệp chi tiết”. Nếu cần lưu error code, parse **bản đã bị bound** trong decoder riêng, không log raw body hoặc exception từ bên ngoài.

Lưu ý: `DataBufferUtils.join` không cho application biết encoded bytes nếu connector đã tự giải nén. Khi content coding có thể bị lợi dụng, cần xác minh giới hạn encoded/decompressed ở các tầng trước như mục 9. `Mono.timeout` bao quát nhánh đọc body publisher trong mẫu, nhưng không giới hạn CPU của code đồng bộ chạy lâu trên event loop; hãy tránh parse tốn CPU ở event-loop.

### Tránh ghi nguyên upstream exception vào log

Các lỗi HTTP có thể chứa request URI, headers, body hoặc connection details. Log an toàn cần redact:

- Bearer token, API key, cookie, client secret và signed query params.
- PII trong error JSON, HTML hoặc URL path.
- Full stack trace do upstream tự trả; nếu cần điều tra, lưu có giới hạn và quyền truy cập.
- Địa chỉ nội bộ/metadata từ lỗi proxy nếu có yêu cầu bảo mật.

Định danh lỗi có thể bao gồm `dependency=inventory`, `operation=getStock`, `status=503`, `failureClass=UPSTREAM_BODY_TOO_LARGE`, `rawBytesObserved` và `decodedBytesObserved`; không tạo metric label theo raw error message.

## 11. JSON/XML parser: body nhỏ vẫn có thể tốn bộ nhớ hoặc CPU

Giới hạn decoded bytes **không tự giới hạn số objects, độ sâu hoặc kích thước biểu diễn trong heap**. Một JSON 1 MiB có thể có cấu trúc lồng sâu, nhiều phần tử nhỏ hoặc chuỗi mà parser/DTO tạo lượng đối tượng lớn hơn nhiều lần.

### JSON: dùng constraints ở tầng parser

Với Jackson **2.x có hỗ trợ StreamReadConstraints**, có thể cấu hình một parser riêng cho dữ liệu upstream:

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadConstraints;
import com.fasterxml.jackson.databind.ObjectMapper;

JsonFactory factory = JsonFactory.builder()
        .streamReadConstraints(StreamReadConstraints.builder()
                .maxNestingDepth(64)
                .maxStringLength(100_000)
                .maxNumberLength(256)
                .build())
        .build();

ObjectMapper upstreamMapper = new ObjectMapper(factory);
```

Ví dụ định hạn mức **depth**, **string length** và **number length**. API/tên package cần đối chiếu với Jackson thực tế của dự án (Spring Boot thế hệ mới có thể đổi phiên bản/bộ thư viện). Không mặc định một `ObjectMapper` custom nằm trong ví dụ sẽ tự được Spring WebClient sử dụng: cần gắn vào **codec/decoder thực sự dùng** hoặc parse riêng qua một bounded stream. Đồng thời giới hạn số records/array elements và độ sâu DTO theo nghiệp vụ.

Không để một đối tác gửi JSON tùy ý mà ứng dụng tạo hàng triệu DTOs để “phân tích sau”. Với những tập records lớn, nên stream từng item với giới hạn **tổng items, tổng bytes và deadline**, rồi đẩy vào pipeline có backpressure hữu hạn.

### XML và entity expansion

XML có thêm rủi ro **XXE**, external resource access và entity expansion. Khi API bắt buộc trả XML:

- Không cho parser tải DTD/external entities từ URL/file tùy ý.
- Chặn entity expansion quá mức, document depth và tổng bytes.
- Hạn chế dùng DOM nếu response lớn; cân nhắc StAX/SAX với constraints.
- Không cho parser tự fetch schema/XSLT từ mạng không được kiểm soát.
- Áp decoded size cap **trước** XML parser và deadline xuyên parser.

Đối với JAXP, có thể dùng `XMLConstants.ACCESS_EXTERNAL_DTD` và `ACCESS_EXTERNAL_SCHEMA` đặt rỗng cùng các tính năng secure processing phù hợp. **Không chỉ** bật `FEATURE_SECURE_PROCESSING` rồi coi mọi XML parser/implementation tự chặn toàn bộ XXE; phải test với chính implementation thực.

### Charset và dữ liệu văn bản cũng cần chính sách

Nếu body có `charset` không hợp lệ, hoặc bị nén/giải mã thành số ký tự nhiều bất thường, application phải có giới hạn decoded **bytes** trước khi chuyển thành `String`. Unicode decoding có thể yêu cầu thay ký tự hỏng hoặc báo lỗi tùy decoder; dữ liệu không đúng schema/charset cần bị từ chối theo API contract. Không gọi `String.format` hoặc regex phức tạp trên error body chưa được giới hạn.

## 12. Response streaming: tránh gom vô hạn và giữ backpressure

Không phải response nào cũng cần chuyển thành `byte[]`, `String` hay một object chứa tất cả records. Một số API dùng streaming:

- CSV export lớn hoặc tải artifact.
- NDJSON (mỗi dòng một JSON object).
- Server-Sent Events (SSE) hoặc event stream không có điểm kết thúc cố định.
- File download với `206 Partial Content` và các requests theo byte ranges.
- Download nhiều file nén hoặc các tài nguyên media.

Với response hợp lệ lớn, streaming giúp giữ **in-memory buffers nhỏ**, nhưng vẫn cần bảo vệ **tổng bytes, thời gian, số records/events, disk quota và số connection đồng thời**.

### Hai lớp quota streaming

```text
DataBuffer Flux
    |
    +-- total bytes counter (per operation)
    |
    +-- per-chunk/per-item bound
    |
    +-- backpressure + bounded queue
    |
    +-- sink: parser streaming hoặc file có disk quota
    |
    +-- cancellation/cleanup nếu vượt cap/deadline
```

Nếu stream về file:

1. Chỉ ghi vào thư mục đích được phê duyệt, chống path traversal/symlink attacks.
2. Dùng **temporary file** và disk quota; không đánh dấu file hoàn tất trước khi checksum/length/schema checks đạt.
3. Giới hạn tổng bytes nhận và bytes sau giải nén trước khi ghi.
4. Hủy subscription/đóng connection khi vượt cap, xóa file tạm và giải phóng buffers.
5. Đổi tên file atomically sau validation khi filesystem hỗ trợ; không ghi đè artifact hợp lệ trên lỗi.
6. Với download có retry/range, kiểm tra `ETag`/`If-Range`, tổng kích thước và chống lắp ghép dữ liệu từ các phiên bản resource khác nhau.

### Ví dụ đếm `DataBuffer` trong một pipeline có downstream tự giải phóng

```java
import java.util.concurrent.atomic.AtomicLong;

import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import reactor.core.publisher.Flux;

static Flux<DataBuffer> capStream(
        Flux<DataBuffer> source, long maxDecodedBytes) {

    if (maxDecodedBytes <= 0) {
        throw new IllegalArgumentException("Invalid streaming limit");
    }
    // Hàm được gọi cho MỖI subscription, tạo bộ đếm riêng.
    return Flux.defer(() -> {
        AtomicLong seen = new AtomicLong();

        return source.<DataBuffer>handle((buffer, sink) -> {
            int bytes = buffer.readableByteCount();
            long current = seen.get();

            if (bytes > maxDecodedBytes - current) {
                DataBufferUtils.release(buffer);
                sink.error(new IllegalStateException(
                        "Upstream stream byte limit exceeded"));
                return;
            }

            seen.addAndGet(bytes);
            sink.next(buffer);
        }).doOnDiscard(
                DataBuffer.class, DataBufferUtils::release);
    });
}
```

Hàm này **chỉ đặt giới hạn số byte trong các `DataBuffer` được đưa vào**, chưa thực hiện ghi file hay parse. **Consumer downstream sở hữu trách nhiệm release mỗi DataBuffer** sau khi xử lý; nếu code dùng `DataBufferUtils.write(...)` thì phải đọc rõ contract của overload để biết có tự release hay không. Nếu consumer giữ buffers không giới hạn, counter không cứu được heap. Không tự `subscribe()` lồng bên trong để tạo consumer ngoài kiểm soát backpressure.

Để tránh concurrency bug, ví dụ trên tạo `AtomicLong` **bên trong `Flux.defer`** để mỗi subscription có quota riêng, không cho nhiều requests dùng chung counter ngoài ý muốn. Nếu muốn giới hạn tổng bytes **của nhiều retries**, phải có một operation-level budget chia sẻ có chủ đích, không phải chia sẻ ngẫu nhiên giữa mọi subscriptions.

### SSE và long-lived streams cần quy tắc riêng

Một SSE stream có thể được thiết kế **không bao giờ hoàn tất**. Áp tổng `timeout(Duration.ofSeconds(5))` sẽ phá contract đó. Thay vào:

- Giới hạn **per-event size** và số events xử lý trong một cửa sổ.
- Giới hạn queue/backpressure nếu consumer xử lý chậm.
- Dùng idle heartbeat timeout và **maximum session lifetime** nếu cần reconnect định kỳ.
- Giới hạn concurrent connections theo tenant/provider.
- Khi reconnect, dùng cursor/event ID, dedup và sequence handling theo contract; không coi reconnect là retry POST side effect.
- Đo bytes/events trung bình và tổng lưu lượng theo mỗi phiên; không để heartbeat liên tục che một stream không tiến triển nghiệp vụ vô hạn.

## 13. Response bị hủy vì vượt giới hạn: điều gì xảy ra với connection pool?

Khi client đã nhận quá nhiều body bytes, hai cách xử lý phổ biến:

- **Đọc/drain phần còn lại** để tái sử dụng HTTP/1.1 connection: cách này chỉ an toàn nếu đã có một giới hạn còn lại và thời gian chờ rất nhỏ. Với upstream không đáng tin, drain vô hạn **phá mục tiêu giới hạn**.
- **Cancel/close response body/stream**: HTTP transport có thể đóng connection hoặc reset HTTP/2 stream, rồi loại connection khỏi pool nếu không còn dùng được.

Đối với security cap, **ưu tiên abort/cancel đúng contract của transport** thay vì cố tiêu thụ tất cả bytes còn lại để reuse socket. Connection là tài nguyên có thể mở lại; heap và request threads bị chiếm vô hạn thì nguy hiểm hơn một handshake mới.

| Hành động | Nguy cơ nếu làm sai |
| --- | --- |
| Không close `InputStream` của JDK HttpClient | Giữ body và connection, rò rỉ tài nguyên |
| Cancel Flux nhưng consumer vẫn giữ DataBuffer | Netty pooled buffer leak |
| `WebClient.exchangeToMono` branch đọc không đúng lifecycle | Response body chưa được xử lý hoặc release tùy API |
| Drain mọi body sau khi cap vượt | Upstream vô hạn khiến client bị giữ mãi |
| Throw exception trong parser mà không cleanup | File tạm, buffer và connection không được giải phóng |
| Retry ngay sau một decompression bomb | Lặp lại cùng payload độc hại, tăng CPU/memory load |
| Giữ connection HTTP/2 sau lỗi streaming | Cần hiểu việc reset stream ảnh hưởng multiplexing, không hủy các streams hợp lệ không cần thiết |

Chính sách **abort/cancel** phải được test: có giải phóng pool slot không, request khác còn thành công không, active channel có bị leak không, cancellation có ngắt được network read không? Với HTTP/2, phải test rằng việc từ chối một stream xấu không vô tình làm rớt tất cả stream hợp lệ trên cùng connection nếu transport hỗ trợ reset từng stream.

### Retry không phải chữa lỗi về giới hạn

Khi response vượt cap, việc retry cùng request thường chỉ nhận lại payload lớn, làm tốn băng thông/CPU hơn. Mặc định phân loại `ResponseLimitExceededException`, `DataBufferLimitException`, unsupported content coding, invalid gzip và JSON nesting overflow là **non-retryable** cho operation đó. Chỉ cho retry nếu API contract có cách **thay đổi request** (ví dụ giảm `pageSize` theo allowlist, dùng phân trang hoặc streaming endpoint) và có policy/giới hạn mới được tính trước.

Nếu upstream bị reset khi đang đọc, đó có thể là lỗi tạm thời; vẫn phải xem **method idempotency, replayable request, attempt budget và deadline**. Tách lỗi bị **chặn bởi chính sách security** khỏi lỗi mạng ngẫu nhiên để không kích hoạt retry storm.


## 14. Kiểm thử đối kháng: gzip nhỏ, output lớn, chunked và drip-feed

Các bài test cần mô phỏng **HTTP server thật**, không chỉ mock một DTO đã deserialize. Với HTTP/1.1, thử chunked transfer; với HTTP/2, thử DATA frames/flow control theo transport dùng thực tế. Với gzip, kiểm tra compressed cap và **decoded cap độc lập**.

### JUnit + MockWebServer: gzip bomb bị từ chối

Đoạn test minh họa sử dụng MockWebServer 4.x và `BoundedJdkJsonFetcher` ở mục 6. Một mảng chứa ký tự lặp sẽ nén rất mạnh; gzip representation có thể nhỏ nhưng decoded content vượt 4 MiB.

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.ByteArrayOutputStream;
import java.util.Arrays;
import java.util.zip.GZIPOutputStream;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okio.Buffer;
import org.junit.jupiter.api.Test;

class CompressedBodyLimitTest {
    @Test
    void rejectsSmallGzipThatExpandsBeyondDecodedCap()
            throws Exception {
        byte[] expanded = new byte[5 * 1024 * 1024];
        Arrays.fill(expanded, (byte) 'A');

        ByteArrayOutputStream output = new ByteArrayOutputStream();
        try (GZIPOutputStream gzip = new GZIPOutputStream(output)) {
            gzip.write(expanded);
        }
        byte[] compressed = output.toByteArray();

        // Header/encoded size rất nhỏ so với decoded size.
        assertTrue(compressed.length
                < BoundedJdkJsonFetcher.RAW_CAP);

        try (MockWebServer server = new MockWebServer()) {
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Content-Encoding", "gzip")
                    .addHeader("Content-Type", "application/json")
                    .setBody(new Buffer().write(compressed)));
            server.start();

            assertThrows(ResponseLimitExceededException.class,
                    () -> BoundedJdkJsonFetcher.fetch(
                            server.url("/large").uri()));
        }
    }
}
```

Mảng ký tự không phải JSON hợp lệ, nhưng bộ đọc ở mục 6 chặn **decoded bytes trước khi parse JSON**, nên phép kiểm thử chỉ cần xác minh `ResponseLimitExceededException`. Để test schema/parser, tạo một payload JSON hợp lệ lớn tương ứng rồi kiểm tra kết quả xử lý theo contract. Trong production không tạo mảng vài trăm megabyte để kiểm thử “gần giới hạn”: dùng payload đủ nhỏ để chạy CI ổn định và kiểm tra ngưỡng qua tham số cap thấp.

### Kiểm thử chunked body không có Content-Length

MockWebServer cho phép tạo HTTP/1.1 chunked body:

```java
try (MockWebServer server = new MockWebServer()) {
    server.enqueue(new MockResponse()
            .setChunkedBody("abcdefghijklmnopqrstuvwxyz", 3));
    server.start();

    // Config test: encoded/decoded cap = 10 bytes,
    // kỳ vọng reader chặn sau khi quan sát byte vượt cap,
    // bất kể response không có Content-Length.
}
```

Đây là đoạn setup tình huống, không phải test method hoàn chỉnh. Assert bằng bounded reader nhận cap từ test policy (đừng dùng cap production 1 MiB cho body 26 byte). Với HTTP/2, cần dùng server hỗ trợ HTTP/2 và không phụ thuộc `Transfer-Encoding: chunked`.

### Test upstream truyền từng byte rất chậm

```java
import java.util.concurrent.TimeUnit;

MockResponse slow = new MockResponse()
        .setResponseCode(200)
        .setBody("this-response-arrives-extremely-slowly")
        .throttleBody(1, 1, TimeUnit.SECONDS);
```

Một server có thể gửi một byte mỗi giây, không bao giờ vượt decoded cap nhỏ và có thể không kích hoạt idle-read timeout nếu nó đủ đều. Test cần xác minh **absolute total deadline** hủy operation và giải phóng connection. Không dùng test chỉ với `connectTimeout` rồi cho rằng đã kiểm tra slow response.

### Ma trận test bắt buộc

| Tình huống | Kỳ vọng |
| --- | --- |
| `Content-Length` vượt raw cap ngay từ headers | Fail fast, không buffer body |
| Không có `Content-Length`, body vượt cap | Đếm bytes thực, abort |
| Header length nhỏ nhưng truyền nhiều hơn | HTTP parser/transport xử lý framing; policy vẫn không tin header làm quota duy nhất |
| HTTP/1.1 chunked, rất nhiều chunks nhỏ | Vẫn chặn total bytes/deadline |
| Gzip 8 KiB → decoded 5 MiB, decoded cap 4 MiB | Chặn sau giải nén |
| Compressed body vượt raw cap, decoded chưa lớn | Chặn ngay tại encoded counter |
| `Content-Encoding: br` nhưng decoder chỉ hỗ trợ gzip | Từ chối, không parse compressed bytes thành JSON |
| Gzip bị hỏng hoặc CRC không hợp lệ | Lỗi decode, không retry vô hạn |
| Stacked content codings ngoài contract | Fail closed hoặc decode đúng thứ tự với quota từng tầng |
| JSON nesting >64 hoặc chuỗi vượt parser limit | Chặn trước khi materialize DTO lớn |
| XML external entity/DOCTYPE attack | Parser không tải external resources hoặc expand vô hạn |
| 200 + slow drip-feed body | Dừng khi hết deadline dù mỗi byte tới đúng idle interval |
| 503 + HTML/gzip error body rất lớn | Chặn **error** body, không log nội dung |
| Ngắt socket giữa JSON body | Không báo response decode thành công |
| Cancellation giữa streaming | Buffers/file tạm/connection được release |
| 50 HTTP calls cùng lấy body sát quota | Concurrency/buffer cap giữ memory trong ngân sách |
| Hai retries cùng trả body lớn | Tổng resource consumption không vượt operation budget |
| SSE streaming hợp lệ | Per-event/per-session cap hoạt động, không áp timeout JSON sai loại |

**Kiểm thử cả nhánh lỗi và nhánh hủy.** Một bộ test chỉ gửi gzip bomb rồi thấy exception là chưa chứng minh pool không rò rỉ, subscription được cancel hay file tạm được xóa. Sau test lỗi, gửi một request nhỏ hợp lệ qua cùng client (hoặc quan sát pool metrics) để xác nhận kết nối và buffers đã được cleanup.

## 15. Bảo vệ nhiều tầng: tài nguyên, concurrency và observability

Một response decoded cap 4 MiB có vẻ nhỏ; nhưng nếu 100 request cùng được buffer ở ngưỡng đó, ứng dụng có thể đồng thời giữ **400 MiB chỉ cho decoded bytes**, chưa kể gzip buffers, JSON object graph, ByteArrayOutputStream copies, Spring DataBuffers và thread stacks.

### Một phép tính capacity đơn giản

```text
Số concurrent HTTP responses đang buffer:  40
Decoded cap per response:                    4 MiB
Tổng decoded bytes tối đa (ước lượng):      160 MiB

Additional heap:
  - ByteArrayOutputStream growth và toByteArray copy
  - DTO objects / Strings / lists sau JSON parsing
  - Queues, pooled buffers, TLS buffers, caches
  - Các request retry cùng lúc
```

Đó **không phải** bằng chứng peak heap chỉ là 160 MiB; nó là **một thành phần** của ngân sách memory. Muốn định cấu hình cap hợp lý cần xem heap limit, GC, concurrency, tỷ lệ compression và object amplification.

Các lớp giới hạn bổ trợ:

- **HTTP connection pool:** giới hạn active/pending connections theo dependency.
- **Bulkhead hoặc semaphore:** giới hạn số operation đồng thời ở service layer.
- **Queue bound:** tránh giữ vô hạn queued requests/buffers khi upstream chậm.
- **Per-response byte cap:** encoded/decoded/parse giới hạn theo operation.
- **Per-tenant quota:** một tenant không chiếm toàn bộ băng thông/CPU.
- **Retry budget:** cùng một logical operation không thể tải lại nhiều body lớn không giới hạn.
- **Circuit breaker:** giảm upstream calls khi sự cố diện rộng, nhưng không thay schema/byte validation.
- **Spool disk quota:** nếu streaming về file, giới hạn cả filesystem usage và cleanup.

### Metrics nên có

| Metric/attribute | Mục đích | Chú ý |
| --- | --- | --- |
| `http.client.response.encoded_bytes` | Phát hiện tăng băng thông/representation size | Chỉ có khi thực sự đo trước decoder |
| `http.client.response.decoded_bytes` | Phát hiện tăng output sau nén | Chỉ gắn nhãn decoded nếu counter ở đúng tầng |
| `http.client.body.limit_exceeded` | Số request bị chặn theo limit category | Tag theo dependency/operation, không raw URL |
| `http.client.response.read_duration` | Thời gian từ headers đến EOF/cancel | Phân biệt với tổng request duration |
| `http.client.response.ttfb_duration` | Latency đến response đầu | Phân biệt với connect/TLS |
| `http.client.response.decompression_ratio` | Phát hiện amplification bất thường | Tránh tính tỷ lệ khi encoded≈0 |
| `http.client.response.decode_failure` | Gzip/JSON/XML failures | Loại exception đã chuẩn hóa |
| `http.client.response.cancelled` | Số lần abort do timeout/quota/caller cancellation | Không log body |
| `http.client.pool.active/pending` | Đánh giá resource pressure | Theo dependency |
| `http.client.retry.attempts` | Phát hiện retry amplification | Theo logical operation, hạn chế labels |

Các tên metric chỉ minh họa convention nội bộ, **không khẳng định là metric tự động của Micrometer/Reactor Netty**. Tracing/logging cần redact Bearer token, cookies, signed URLs, PII và upstream body; dùng route template, provider alias và failure code thay cho raw URI.

### Không biến body lớn thành lỗ hổng quan sát

Một cảnh báo “response quá lớn” thường khiến người vận hành muốn bật wire logs. Nhưng wire logging toàn bộ response có thể **lặp lại payload** vào disk/collector và chứa PII. Thay bằng:

- Chỉ ghi status, content type/coding, announced length, encoded/decoded counters và policy revision.
- Nếu cần mẫu payload để debug, phải có sự phê duyệt, redaction và cap cố định trên **số byte đã decoded**, rồi xử lý retention/access control.
- Không làm hash/fingerprint toàn bộ body sau khi cap đã vượt (phải đọc tiếp), trừ khi có use case bảo mật và budget riêng.
- Alert khi tỷ lệ overflow tăng theo endpoint, compression ratio bất thường và read-duration p99 tăng.

## 16. Tình huống thực hành: Inventory API trả gzip bất thường

Một dịch vụ gọi `GET https://inventory.example/v1/products?limit=100`. Bình thường API trả 300 KiB JSON sau giải nén, mất 200 ms. Đội phát triển cấu hình:

```text
Connect timeout:           2 giây
HTTP response timeout:     3 giây
Max in-memory codec:       2 MiB
Accept-Encoding:           gzip
```

Trong một đợt deploy lỗi, backend trả `200 OK`, `Content-Encoding: gzip`, `Content-Length: 24 KiB`. Dữ liệu sau giải nén thành **80 MiB** chuỗi lặp. Một số request khác gửi chunked body không có Content-Length và một byte mỗi 800 ms. Log đang ghi error response thô khi decode thất bại.

### Phân tích

1. `Content-Length: 24 KiB` chỉ phản ánh compressed representation, không chứng minh decoded size 24 KiB.
2. Nếu transport transparent gzip, WebClient có thể nhận decoded buffers **80 MiB**. Nếu codec aggregation cap 2 MiB thực sự áp cho code path, có thể bị `DataBufferLimitException`; nhưng code path streaming không tự có tổng decoded cap.
3. Nếu code dùng `bodyToFlux(DataBuffer.class).collectList()`, tổng bytes có thể tăng lớn dù mỗi buffer nhỏ.
4. Với upstream truyền một byte/800 ms, idle read timeout 3 giây có thể không kích hoạt; **deadline tổng** mới bảo đảm kết thúc.
5. Trên nhánh error, in toàn bộ body tạo thêm rủi ro disk/log exfiltration.
6. Retry 3 lần sau khi `DataBufferLimitException` có thể khiến ứng dụng nhận/decompress payload độc hại nhiều lần mà không sửa được hợp đồng API.
7. Cấu hình chỉ đặt 2 MiB `maxInMemorySize` không cho biết raw compressed byte cap, decoded byte cap và parser constraints có cùng được cưỡng chế hay không.

### Thiết kế lại policy

| Bước | Chính sách minh họa | Tại sao |
| --- | --- | --- |
| Chọn request | `GET products, pageSize≤100`, allowlist host/path | Không để caller ép export vô hạn |
| Headers | Chấp nhận JSON; gzip/identity; fail fast nếu Content-Length >1 MiB | Chặn một số response rõ quá lớn |
| Encoded stream | Max 1 MiB trước content decoder, nếu transport cho phép | Chặn raw body quá lớn |
| Decoded stream | Max 4 MiB sau content decoder | Chặn 80 MiB gzip amplification |
| Buffer | Max 2 MiB nếu dùng aggregate DTO/JSON | Tránh heap burst |
| JSON parser | Max nesting depth 64, string length/number length theo schema | Chặn object/CPU amplification |
| Timing | Connect 2 s; response-progress 3 s; **deadline tổng 6 s** | Chặn drip-feed |
| Error branch | Error body max 64 KiB, log metadata đã redaction | Chặn leak/tăng log |
| Retries | Có thể retry lỗi mạng tạm thời với budget; **không retry quota violation** | Không nhân payload nguy hiểm |
| Cleanup | Cancel/close response; release buffers; đo pool recovery | Không leak tài nguyên |

Nếu API thực sự cần xuất báo cáo 100 MiB, **không** nâng limit của endpoint danh sách nhỏ lên 100 MiB cho mọi caller. Tạo endpoint streaming/export với authentication, signed download policy, quota, file checksum, deadline/session lifetime và giới hạn concurrency riêng.

### Câu hỏi tự kiểm tra

1. Vì sao `Content-Length=1000` không chứng minh JSON sau gzip sẽ chỉ có 1000 bytes?
2. Encoded body cap khác decoded body cap thế nào?
3. Vì sao decoded byte cap vẫn chưa bảo vệ hoàn toàn JSON parser/heap?
4. Có thể dùng `Accept-Encoding: identity` để bỏ mọi byte limit không?
5. Khi HTTP body được gửi dạng chunked mà thiếu Content-Length, phải kiểm tra điều gì?
6. `maxInMemorySize` của WebClient có tự giới hạn tổng bytes của `bodyToFlux(DataBuffer.class)` không?
7. Vì sao `responseTimeout` hoặc idle-read timeout có thể không chặn được server gửi một byte đều đặn?
8. Sau khi HTTP response headers đã về, `HttpRequest.timeout` của JDK có tự bao trọn ứng dụng đọc `InputStream` không?
9. Với gzip bomb, nên cap bytes ở đâu để phân biệt compressed và decoded?
10. Vượt decoded quota rồi, có nên đọc hết response để tái sử dụng HTTP connection không?
11. Một error body 503 HTML dài 10 MiB có nên được ghi toàn bộ vào log không?
12. Trường hợp nào streaming cần policy khác với JSON 1 MiB thông thường?
13. Khi response body vượt cap, tự retry nhiều lần có giúp không?
14. JSON/XML parser cần những giới hạn gì ngoài tổng decoded bytes?
15. Vì sao 40 calls cùng buffer 4 MiB không bảo đảm chỉ tiêu tốn 160 MiB heap?
16. Kiểm thử gzip bomb cần kiểm tra điều gì ngoài exception?
17. SSE có thể đặt deadline hoàn tất 5 giây giống REST JSON không?
18. Nếu proxy tự giải nén gzip, counter ở WebClient DataBuffer có còn đo compressed bytes không?

**Gợi ý trả lời:** (1) Content-Length thường là representation đã nén. (2) Trước/sau content decoding. (3) Object graph/depth/CPU amplification. (4) Không. (5) Đếm bytes thực và deadline. (6) Không. (7) Idle timer bị reset bởi tiến triển nhỏ. (8) Không nên coi là full-body deadline. (9) Một counter trước, một sau decoder. (10) Không drain vô hạn; hủy đúng transport. (11) Không; giới hạn và redact. (12) CSV/export/SSE/file/ranges. (13) Không; quota failure mặc định non-retryable. (14) Depth, string/number length, token/object count, external entities với XML. (15) Còn copies/DTO/queues/TLS buffers. (16) Cleanup pool/buffers, lần gọi lành sau lỗi. (17) Không; dùng event/session budgets. (18) Không, counter có thể thấy decoded bytes.

## 17. Checklist triển khai và tài liệu tham khảo

- [ ] Xem **mọi outbound response** (kể cả 2xx, 4xx, 5xx và proxy response) là dữ liệu không đáng tin.
- [ ] Chọn quota theo provider/endpoint/operation, không lấy quota mới từ response headers.
- [ ] Phân biệt HTTP framing/transfer coding với `Content-Encoding` và dữ liệu sau giải nén.
- [ ] Dùng `Content-Length` để fail fast khi có, **luôn** đếm bytes nhận thực tế.
- [ ] Có **encoded representation cap** và **decoded post-decompression cap** riêng ở đúng tầng.
- [ ] Từ chối content codings ngoài allowlist, gzip lỗi và stacked encodings không được hỗ trợ.
- [ ] Không buffer `byte[]`/`String`/JSON tree trước khi giới hạn bytes.
- [ ] Cấu hình `maxInMemorySize` cho Spring codecs nhưng không xem nó là tổng streaming quota.
- [ ] Nếu dùng `Flux<DataBuffer>`, đếm tổng bytes và release/cancel buffers đúng lifecycle.
- [ ] Hạn chế JSON nesting/string/number lengths, object count; chặn XML external entities/XXE.
- [ ] Tách connect/pool acquire, headers/TTFB, idle-read và **absolute total deadline**.
- [ ] Không mặc định `HttpRequest.timeout` bao trọn mọi `InputStream.read()` khi dùng `ofInputStream`.
- [ ] Đặt quota riêng cho error body, logging/tracing và dữ liệu debug, không ghi raw upstream content.
- [ ] Với file/export/NDJSON/SSE: streaming, disk quotas, per-event/record caps và backpressure hữu hạn.
- [ ] Khi vượt cap, abort/close response và hủy retries; không cố drain vô hạn để cứu connection.
- [ ] Cân nhắc per-tenant quotas, concurrency/bulkheads, connection pool và retry budget tổng.
- [ ] Test gzip bomb, chunked/unknown length, corrupt coding, slow drip-feed, EOF sớm, JSON/XML complexity, HTTP/2 cancellation.
- [ ] Sau mỗi fault test, xác minh connection/buffers/file tạm được cleanup và calls lành vẫn chạy.
- [ ] Đo encoded/decoded bytes theo **đúng tầng** và chuẩn hóa metrics failure classes, tránh high-cardinality labels.
- [ ] Không nới rộng limit của REST JSON nhỏ chỉ để phục vụ export; tạo operation streaming riêng khi cần.

### Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — representation metadata, `Content-Encoding`, `Content-Length`, response semantics.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112) — message framing, Content-Length và chunked transfer coding.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) — streams, DATA frames và flow control.
- [RFC 1952 — GZIP file format specification](https://www.rfc-editor.org/rfc/rfc1952) — gzip member structure và integrity checks.
- [RFC 7932 — Brotli Compressed Data Format](https://www.rfc-editor.org/rfc/rfc7932) — cấu trúc định dạng nén Brotli.
- [RFC 8878 — Zstandard Compression](https://www.rfc-editor.org/rfc/rfc8878) — framing Zstandard.
- [RFC 8259 — The JSON Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259) — JSON syntax và interoperability.
- [Java SE — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html) — ofInputStream vs buffering body handlers.
- [Java SE — GZIPInputStream](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/zip/GZIPInputStream.html) — gzip decompression API.
- [Spring Framework — Codecs](https://docs.spring.io/spring-framework/reference/web/webflux/reactive-spring.html#webflux-codecs) — codec buffer limits và serialization.
- [Spring Framework — Data Buffers and Codecs](https://docs.spring.io/spring-framework/reference/core/databuffer-codec.html) — `DataBufferUtils`, join và pooled-buffer lifecycle.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — ExchangeStrategies, response/body streaming, cancellation.
- [Reactor Netty — HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html) — connect/response timeout, pooling và compression.
- [Jackson — StreamReadConstraints](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-core/latest/com/fasterxml/jackson/core/StreamReadConstraints.html) — parser depth/string/number bounds.
- [OWASP — Zip Bomb](https://owasp.org/www-community/attacks/Zip_bomb) — resource exhaustion do file nén.
- [OWASP — XML External Entity Prevention](https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html) — cấu hình parser XML tránh XXE.
