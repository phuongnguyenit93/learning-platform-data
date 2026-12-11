# Buffering và streaming ở từng client, converter hoặc codec

Một ứng dụng Java tải báo cáo 2 GB từ API đối tác. Dù HTTP truyền dữ liệu thành nhiều gói nhỏ, lệnh `body(byte[].class)` hoặc `BodyHandlers.ofByteArray()` vẫn có thể gom **toàn bộ body** vào heap. Khi 20 request chạy đồng thời, riêng mảng chứa dữ liệu đã có thể lên đến 40 GB. Một nhóm khác thay bằng `WebClient.bodyToFlux(DataBuffer.class)` nhưng lại gọi `collectList()`; bộ nhớ vẫn tăng theo kích thước file. Một nhóm dùng Spring RestClient và trả `InputStream` ra khỏi callback `exchange(...)`; response bị đóng trước khi caller kịp đọc.

Bài thuộc chương **File và streaming** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`. Mục tiêu là hiểu **buffering và streaming ở từng tầng** của JDK HttpClient Java 21, Spring Framework 6.1 / Spring Boot 3.3 RestClient, RestTemplate, WebClient/Reactor Netty, Apache HttpClient 5, message converter và codec. Các ví dụ nối với thiết kế URI, header, method, response, timeout, retry, TLS/proxy, quản lý connection, quan sát và kiểm thử mạng bất thường.

**Luận điểm chính:** không thể kết luận một HTTP exchange “streaming” chỉ vì HTTP/1.1 có `Transfer-Encoding: chunked`, HTTP/2 dùng DATA frames, code trả `Flux` hoặc client cung cấp `InputStream`. **Một tầng bất kỳ** — business code, serializer, interceptor, converter, codec hoặc sink — vẫn có thể gom toàn body.

## 1. Phân biệt buffering, streaming và chunking

**Buffering** là giữ một lượng dữ liệu trong bộ nhớ hoặc vùng lưu tạm trước khi xử lý tiếp. Buffering có thể là bounded (64 KiB), fixed-size theo từng record, hoặc **unbounded theo toàn body**.

**Streaming** là xử lý dữ liệu từng phần trong khi chưa nhận/tạo toàn nội dung. Một pipeline streaming đúng thường dùng **bounded memory** và đảm bảo producer không vượt quá khả năng consumer một cách mất kiểm soát.

**Chunking/framing** là cách giao thức vận chuyển phân chia bytes, không tự quyết định dữ liệu có được ứng dụng gom trong heap hay không.

```text
A. Ứng dụng buffer toàn body:
Socket -> nhiều network chunks -> String/byte[1 GiB] -> Files.write(...)

B. Streaming file theo chunk:
Socket -> [64 KiB] -> File
       -> [64 KiB] -> File
       -> ... -> EOF

C. Stream rồi gom lại:
Socket -> Flux<DataBuffer> -> collectList()/join() -> Heap lớn

D. Streaming records:
Socket -> NDJSON decoder -> Record 1 -> xử lý
                         -> Record 2 -> xử lý
                         -> ...
```

Buffering **không luôn sai**: DTO JSON vài KiB thường dễ xử lý và phù hợp với `bodyToMono(MyDto.class)`. Streaming **không luôn đơn giản**: nó đòi hỏi đóng stream, dọn file chưa hoàn tất, cancellation, deadline, backpressure và checksum.

### 1.1. Bounded streaming vẫn sử dụng buffer

Ngay cả khi streaming, kernel socket, TLS record, HTTP parser, decoder, file channel và application đều có buffers. Mục tiêu không phải **0 byte buffer** mà là **không lưu O(totalBodySize) bytes trong RAM**.

Ước lượng sơ bộ:

\[
M_{\text{peak}} \approx C(B_{\text{transport}}+B_{\text{codec}}+B_{\text{application}})+M_{\text{other}}
\]

Trong đó \(C\) là số request đồng thời. Nếu một file 100 MiB được gom thành `byte[]` ở 50 request, ứng dụng giữ khoảng **5.000 MiB**, chưa tính bản sao trong codec, logging và GC. Streaming với 64 KiB mỗi operation có đặc tính bộ nhớ khác hẳn, nhưng vẫn cần kiểm soát direct-memory allocations và queue.

### 1.2. HTTP có Content-Length vẫn có thể stream

| Cơ chế | Ý nghĩa | Có chứng minh application streaming? |
|---|---|---|
| `Content-Length: 104857600` | Kích thước representation/body theo HTTP semantics | **Không** |
| HTTP/1.1 `Transfer-Encoding: chunked` | Framing body thành chunks khi length chưa biết trước | **Không** |
| HTTP/2 DATA frames | Chia body thành frames và flow control | **Không** |
| TLS records | Đóng gói bytes bảo mật | **Không** |
| `Flux<DataBuffer>` | Publisher phát các buffers | Chỉ khi downstream không gom lại |
| `InputStream` | Interface đọc bytes dần | Chỉ khi lifecycle còn mở, không có wrapper full-buffer |

**Không tự đặt Content-Length=0** khi không biết size. Transport có thể chọn framing phù hợp theo HTTP version. Với HTTP/2 không dùng chunked transfer coding kiểu HTTP/1.1.

## 2. Streaming phải được kiểm tra end-to-end

```mermaid
flowchart TD
    A["Nguồn file / DTO / Publisher"] --> B["Application: tạo request body"]
    B --> C["HttpMessageConverter / Encoder"]
    C --> D["Interceptors / logging / filters"]
    D --> E["RequestFactory / JDK / Apache / Reactor"]
    E --> F["HTTP + TLS + TCP + proxy"]
    F --> G["Upstream server"]
    G --> H["Response HTTP transport"]
    H --> I["BodyHandler / Converter / Decoder"]
    I --> J["Sink: byte[], DTO, stream, file, queue"]
```

| Tầng | Ví dụ buffering toàn body | Hướng streaming |
|---|---|---|
| Business source | `Files.readAllBytes(path)` | `Files.newInputStream(path)` hoặc file publisher |
| JSON serialization | `writeValueAsString(hugeObject)` | Encode theo items/records khi contract cho phép |
| Spring converter | Convert body sang `byte[]`/String | Callback/Resource có streaming phù hợp |
| Request interceptor | Capture toàn request để log | Log metadata và prefix giới hạn |
| Request factory wrapper | `BufferingClientHttpRequestFactory` | Factory không buộc buffer full body |
| JDK response handler | `ofByteArray()/ofString()` | `ofInputStream()/ofFile()/ofPublisher()` |
| WebClient decoder | `bodyToMono(String.class)` | `bodyToFlux(DataBuffer.class)` |
| Reactive operator | `collectList()/join()` | Consumer bounded, write-to-file |
| Business sink | `new ByteArrayOutputStream()` cho file GB | Temporary file + giới hạn size |

Một tầng có thể tạo bản sao không mong muốn ngay cả khi mọi tầng khác streaming. Bởi vậy phải đo memory, số bytes nhận theo thời gian và resource release bằng integration test.

## 3. Khi nào nên buffer, khi nào cần streaming?

| Use case | Lựa chọn khởi đầu | Điều cần kiểm tra |
|---|---|---|
| JSON cấu hình 3 KiB | Buffer/DTO | Status, Content-Type và max error body |
| JSON 100–500 KiB | Decoder bình thường | Codec max memory và schema |
| PDF 2 GiB | Stream vào temp file | File size, disk quota, digest, deadline |
| Multipart upload 120 MiB | FileSystemResource hoặc publisher theo file | Converter/transport và repeatability |
| Một JSON object 200 MiB | Tránh materialize trọn object nếu được | Đổi contract thành phân trang/NDJSON |
| NDJSON hàng triệu records | Decode từng record | Max record size, backlog, checkpoint |
| SSE chạy nhiều giờ | Flux theo events | Reconnect/heartbeat/cancel |
| 4xx HTML error body vài MB | Status + bounded snippet | Không log nguyên body |
| Nén gzip rồi giải mã | Có thể stream decode | Giới hạn decoded bytes/compression ratio |

Mục tiêu là **bộ nhớ có giới hạn tương ứng concurrency**, không phải tăng heap và tăng `maxInMemorySize` tới mức file lớn nhất.

## 4. JDK HttpClient Java 21: BodyHandlers quyết định cách nhận body

JDK HttpClient tách `HttpRequest.BodyPublisher` để gửi và `HttpResponse.BodyHandler/BodySubscriber` để nhận.

| BodyHandler | Kiểu trả | Mức buffering |
|---|---|---|
| `BodyHandlers.ofString()` | `String` | Toàn body được đọc/decode trước khi `send()` trả |
| `BodyHandlers.ofByteArray()` | `byte[]` | Toàn body vào heap |
| `BodyHandlers.ofInputStream()` | `InputStream` | Trả response khi headers xong; body còn đang tới |
| `BodyHandlers.ofFile(path)` | `Path` | Ghi body vào file, không cần byte[] toàn file |
| `BodyHandlers.ofLines()` | `Stream<String>` | Đọc dòng theo nhu cầu; stream phải đóng |
| `BodyHandlers.ofPublisher()` | `Flow.Publisher<List<ByteBuffer>>` | Streaming Flow; phải subscribe và quản lý demand |
| Custom `BodyHandler` | Tùy chọn | Có thể chọn subscriber theo status/headers |

**Điểm mấu chốt:** với `ofInputStream()`, HTTP response có thể được trả **sau khi headers hoàn tất**, trong khi body **chưa đến hết**. Thời gian đo quanh `send()` lúc này không phải thời gian download tổng.

### 4.1. Anti-pattern: tải file lớn vào byte[]

```java
HttpResponse<byte[]> response = client.send(
        request, HttpResponse.BodyHandlers.ofByteArray());

Files.write(finalPath, response.body());
```

Mẫu này dễ hiểu nhưng không có tính chất bounded-memory theo file size. Với file hoặc server không tin cậy, nó còn có thể gây memory exhaustion nếu không có giới hạn size.

### 4.2. Download streaming có giới hạn và temp file

Mẫu Java 21 dưới đây kiểm tra status, giới hạn bytes, đóng body, không công bố file cho tới khi nhận EOF và hoàn thành thao tác move.

```java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.time.Duration;

public final class DownloadGateway {
    private static final int CHUNK = 64 * 1024;
    private static final long MAX_BYTES = 2L * 1024 * 1024 * 1024;
    private final HttpClient client;

    public DownloadGateway(HttpClient client) {
        this.client = client;
    }

    public long download(URI trustedUri, Path finalPath)
            throws IOException, InterruptedException {

        Path part = Files.createTempFile(
                finalPath.getParent(), ".report-", ".part");
        boolean published = false;
        try {
            HttpRequest request = HttpRequest.newBuilder(trustedUri)
                    .timeout(Duration.ofMinutes(10))
                    .header("Accept", "application/octet-stream")
                    .GET().build();

            HttpResponse<InputStream> response = client.send(
                    request, HttpResponse.BodyHandlers.ofInputStream());

            try (InputStream in = response.body()) {
                if (response.statusCode() != 200) {
                    throw new IOException(
                            "Unexpected HTTP " + response.statusCode());
                }

                long total = 0;
                byte[] buffer = new byte[CHUNK];

                try (OutputStream out = Files.newOutputStream(part)) {
                    int read;
                    while ((read = in.read(buffer)) != -1) {
                        if (total > MAX_BYTES - read) {
                            throw new IOException(
                                    "Report exceeds max size");
                        }
                        out.write(buffer, 0, read);
                        total += read;
                    }
                }

                // Production: verify digest, expected Content-Length,
                // Content-Type and allowed file magic before publish.
                Files.move(part, finalPath,
                        StandardCopyOption.ATOMIC_MOVE);
                published = true;
                return total;
            }
        } finally {
            if (!published) {
                Files.deleteIfExists(part);
            }
        }
    }
}
```

Điều cần bổ sung khi dùng production:

- `trustedUri` phải nằm trong allowlist scheme/host/port; không cho caller chọn URL tùy ý và không follow redirect sang host lạ.
- `finalPath` thuộc thư mục được phép, đã xác định quyền ghi; đừng lấy raw filename từ `Content-Disposition`.
- `ATOMIC_MOVE` có thể không được filesystem hỗ trợ. Mẫu cố tình fail nếu không hỗ trợ, tránh công bố file chưa được commit; fallback phải có policy rõ.
- Kiểm tra expected Content-Length nếu có, digest/checksum, MIME/magic và xử lý status 206/redirect theo contract.
- `HttpRequest.timeout` không thay thế một overall deadline bao gồm toàn bộ thời gian đọc stream/disk.
- `InputStream.read` có thể fail giữa body hoặc hoàn thành ít hơn Content-Length; không coi EOF đơn lẻ là đủ khi contract có length/digest.
- Nếu download bị hủy, đóng stream và dọn partial file. `finally` của mẫu đảm bảo dọn part trên failure.

### 4.3. Đóng stream để trả tài nguyên về transport

Javadoc JDK 21 yêu cầu với `BodyHandlers.ofInputStream()` caller **đọc tới EOF hoặc đóng InputStream** nếu không muốn đọc tiếp để các tài nguyên HTTP exchange được giải phóng.

```java
HttpResponse<InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = response.body()) {
    if (response.statusCode() != 200) {
        throw new IOException("Status " + response.statusCode());
    }
    body.transferTo(outputStream);
}
```

`outputStream` được caller sở hữu; `transferTo` không áp max bytes và có thể không phù hợp với file không tin cậy nếu chưa thêm giới hạn.

### 4.4. BodyHandlers.ofFile cũng phải kiểm tra status

```java
HttpResponse<Path> response = client.send(
        request, HttpResponse.BodyHandlers.ofFile(tempPath));

if (response.statusCode() != 200) {
    Files.deleteIfExists(tempPath);
    throw new IOException("Unexpected HTTP " + response.statusCode());
}
```

Các predefined BodyHandlers **không tự kiểm tra HTTP status**. Nếu API trả 404 với HTML, `ofFile(tempPath)` có thể ghi nội dung lỗi vào file. Không được công bố nó thành PDF thành công chỉ vì `send()` trả một Path.

Khi cần quyết định sớm dựa vào status/headers, dùng custom BodyHandler hoặc `ofInputStream()` kiểm tra headers trước khi ghi.

## 5. JDK HttpClient: BodyPublishers và khả năng phát lại request

| BodyPublisher | Nguồn | Rủi ro |
|---|---|---|
| `ofString(...)` | Chuỗi đã tạo | Buffering String trong application |
| `ofByteArray(...)` | Byte array có sẵn | Buffer toàn body |
| `ofFile(path)` | File | Nguồn phải tồn tại/ổn định qua attempt |
| `ofInputStream(supplier)` | Supplier mở stream | Cần stream mới khi supplier được gọi |
| `fromPublisher(...)` | Flow Publisher<ByteBuffer> | Backpressure, length, cancellation |
| `concat(...)` | Ghép nhiều publishers | Repeatability và framing nếu dùng multipart |

Ví dụ upload file raw, không phải multipart:

```java
Path source = Path.of("/approved/files/upload.bin");

HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://files.example.com/v1/blobs/r1"))
        .timeout(Duration.ofMinutes(5))
        .header("Content-Type", "application/octet-stream")
        .PUT(HttpRequest.BodyPublishers.ofFile(source))
        .build();

HttpResponse<Void> result = client.send(
        request, HttpResponse.BodyHandlers.discarding());

if (result.statusCode() < 200 || result.statusCode() >= 300) {
    throw new IOException("Upload HTTP " + result.statusCode());
}
```

Không cần `Files.readAllBytes(source)`. Nhưng phải đảm bảo file immutable trong thời gian gửi, deadline, HTTP method/idempotency và phản hồi theo contract.

Ví dụ source InputStream được mở mới:

```java
HttpRequest.BodyPublisher body =
        HttpRequest.BodyPublishers.ofInputStream(() -> {
            try {
                return Files.newInputStream(source);
            } catch (IOException ex) {
                throw new UncheckedIOException(ex);
            }
        });
```

Không return cùng một InputStream đã đọc hết cho mọi lần thử. **Có thể mở lại file không có nghĩa POST được phép retry**: server có thể đã lưu dữ liệu sau lần gửi trước, remote outcome không rõ khi mất response. Cần idempotency key, upload session hoặc reconciliation theo API.

## 6. Spring Framework 6.1: converter, factory và interceptor

Trong Spring RestClient/RestTemplate:

- `ClientHttpRequestFactory` quyết định request/connection transport.
- `HttpMessageConverter` serialize/deserialize Java object, Resource, String, byte[].
- `ClientHttpRequestInterceptor` thêm logging/auth/metrics và **có thể buffer/copy body**.
- Business code chọn loại dữ liệu muốn lấy: DTO, byte[], Resource, stream, file.
- Underlying Apache HC5 hoặc JDK client vẫn có connection pool/timeouts riêng.

Spring Framework **6.1** đã deprecated `setBufferRequestBody(boolean)` trên `SimpleClientHttpRequestFactory` và `HttpComponentsClientHttpRequestFactory`: Javadoc ghi request bodies **không được buffer ở các factory đó**, tương đương giá trị `false`.

**Không suy rộng thành mọi request đều streaming end-to-end.** Một `byte[]` đã materialize trước factory vẫn tiêu thụ heap, converter có thể tạo body lớn, và wrappers vẫn có thể buffer.

### 6.1. BufferingClientHttpRequestFactory là wrapper khác

`BufferingClientHttpRequestFactory` trong Spring 6.1 có chủ đích **buffer toàn outgoing và incoming streams trong memory**, cho phép response body được đọc nhiều lần.

```java
ClientHttpRequestFactory base =
        new HttpComponentsClientHttpRequestFactory(apacheClient);

ClientHttpRequestFactory buffered =
        new BufferingClientHttpRequestFactory(base);

RestClient client = RestClient.builder()
        .requestFactory(buffered)
        .build();
```

Với file tải vài GB, đây có thể là nguyên nhân gây OOM. Phân biệt rõ: factory HC5 không buffer request body theo property legacy, nhưng **wrapper BufferingClientHttpRequestFactory** vẫn có thể buffer.

### 6.2. HttpMessageConverter có thể thay đổi đặc tính bộ nhớ

| Converter/loại dữ liệu | Hành vi dễ gặp | Gợi ý |
|---|---|---|
| `byte[].class` | Giữ toàn body trong heap | Chỉ cho response nhỏ có giới hạn |
| `String.class` | Decode toàn text body | Không dùng cho binary file lớn |
| Jackson DTO/List | Materialize object graph | Phân trang/NDJSON nếu quá lớn |
| `ResourceHttpMessageConverter` | Đọc/ghi Resource | Kiểm tra subtype và lifecycle |
| `FileSystemResource` | File source dễ mở lại | Tốt hơn byte[] lớn cho upload |
| `InputStreamResource` | Stream một lần | Cẩn trọng repeatability và content length |
| Custom converter | Tùy code | Xem có dùng ByteArrayOutputStream/readAllBytes không |

Buffering do converter khác **buffering do network transport**; đo từng tầng mới xác định được.

## 7. RestClient: download trong exchange callback

Spring Framework 6.1 `RestClient.RequestHeadersSpec.exchange(...)` cho phép xử lý response bên trong callback. Theo Javadoc, default `exchange(ExchangeFunction)` **đóng response sau khi callback hoàn tất**.

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import org.springframework.web.client.RestClient;

public final class ReportRestGateway {
    private final RestClient client;

    public ReportRestGateway(RestClient client) {
        this.client = client;
    }

    public Path download(String id, Path temporary) {
        return client.get()
                .uri("/v1/reports/{id}/content", id)
                .exchange((request, response) -> {
                    if (!response.getStatusCode().is2xxSuccessful()) {
                        throw new java.io.IOException(
                                "Report HTTP " +
                                response.getStatusCode().value());
                    }
                    Files.copy(response.getBody(), temporary,
                            StandardCopyOption.REPLACE_EXISTING);
                    return temporary;
                });
    }
}
```

Đây là streaming vào file theo callback, nhưng production cần giới hạn bytes, verify Content-Length/checksum, cleanup partial files, path policy và commit atomically.

**Sai lifecycle:**

```java
InputStream leaked = client.get()
        .uri("/v1/reports/r1")
        .exchange((request, response) -> response.getBody());

// Callback đã kết thúc; RestClient có thể đóng response,
// không được coi InputStream này còn sử dụng an toàn.
```

Không coi `retrieve().body(Resource.class)` là bảo đảm stream có thể dùng tùy ý sau HTTP exchange: kết quả và lifecycle phụ thuộc converter/Resource subtype. Dùng callback hoặc abstraction chủ động sở hữu response.

### 7.1. exchange không giống retrieve status mapping

`exchange(...)` trao cho callback quyền xử lý response status, do đó **không mặc nhiên áp cùng flow của `retrieve().onStatus(...)`**. Cần tự xử lý status, Content-Type và error body trong giới hạn; không tự lưu một response 404 thành file báo cáo.

## 8. RestClient upload streaming bằng callback ghi OutputStream

Spring Framework 6.1 có overload `RestClient.RequestBodySpec.body(StreamingHttpOutputMessage.Body)`, nhận callback ghi bytes vào `OutputStream`.

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import org.springframework.http.MediaType;
import org.springframework.http.StreamingHttpOutputMessage;

Path file = Path.of("/approved/uploads/invoice.pdf");
long length = Files.size(file);

restClient.put()
        .uri("/v1/blobs/{id}", "invoice-123")
        .contentType(MediaType.APPLICATION_OCTET_STREAM)
        .contentLength(length)
        .body((StreamingHttpOutputMessage.Body) out -> {
            try (InputStream in = Files.newInputStream(file)) {
                in.transferTo(out);
            }
        })
        .retrieve()
        .toBodilessEntity();
```

Lưu ý:

1. Business code không tạo `byte[]` toàn file; callback đọc từ file dần.
2. Converter/factory/wrapper/interceptor có thể làm thay đổi streaming, nên phải kiểm thử trên transport thật.
3. `contentLength(length)` đúng chỉ khi file không đổi giữa lúc đo và gửi.
4. Nếu size không biết, không đặt Content-Length giả; framing theo transport.
5. Callback có thể bị gọi lại khi request được phát lại; nguồn phải replayable và **operation phải idempotent** nếu muốn retry.
6. `transferTo` không đặt giới hạn max bytes; kiểm tra file size/source contract.
7. Nếu HTTP lỗi, `retrieve()` xử lý status theo handler được cấu hình; không mặc định response body luôn nhỏ.

## 9. RestTemplate: execute/ResponseExtractor cho code legacy

RestTemplate vẫn hỗ trợ low-level streaming qua callback:

```java
import java.net.URI;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import org.springframework.http.HttpMethod;

Path result = restTemplate.execute(
        URI.create("https://reports.example.com/v1/reports/r1"),
        HttpMethod.GET,
        null,
        response -> {
            Files.copy(response.getBody(), temporary,
                    StandardCopyOption.REPLACE_EXISTING);
            return temporary;
        });
```

Spring sở hữu response lifecycle quanh `execute(...)`. `getForObject(url, byte[].class)` thì materialize toàn body. Với response lớn, nên xử lý bytes ngay bên trong ResponseExtractor, không trả InputStream ra khỏi scope đã đóng.

Trong production phải cấu hình HTTP error handler, file temp cleanup, max bytes, checksum, path policy và transport timeouts.

## 10. WebClient/Reactor Netty: Flux có thể stream hoặc bị aggregate

Spring WebClient dùng `HttpMessageReader`, `Decoder` và Reactor publisher, nên có thể xử lý bytes/records bất đồng bộ. Nhưng loại dữ liệu yêu cầu quyết định buffering.

| WebClient API | Kết quả | Memory behavior cần lưu ý |
|---|---|---|
| `bodyToMono(String.class)` | Một String | Gom toàn body hoặc một value |
| `bodyToMono(byte[].class)` | Một byte array | Gom toàn body |
| `bodyToMono(MyDto.class)` | DTO JSON | Phải decode object; có thể buffer cả JSON value |
| `bodyToMono(List<MyDto>)` | Danh sách | Materialize object graph lớn |
| `bodyToFlux(DataBuffer.class)` | Flux bytes | Stream buffers, cần xử lý ownership |
| `bodyToFlux(MyDto.class)` | Flux DTO | Có thể emit từng element, decoder có buffering per element |
| `bodyToFlux(DataBuffer).collectList()` | List buffers | **Lại gom toàn response ở application** |
| `bodyToFlux(MyDto).collectList()` | List DTO | Mất lợi ích xử lý từng record |
| `DataBufferUtils.join(flux)` | Một buffer tổng | Aggregate; cần max count và release đúng |

**Không suy luận `Flux` = O(1) memory.** Một Flux có thể phát hàng triệu records nhưng application dùng `collectList()` và giữ toàn bộ trong heap. Hơn nữa, pipeline có thể prefetch, cache hoặc re-order ở operator khác.

### 10.1. maxInMemorySize và DataBufferLimitException

Với Spring Framework 6.1, mặc định nhiều WebClient codecs có giới hạn khoảng **256 KiB (262.144 bytes)** khi cần buffer dữ liệu. Với Jackson decoder, giới hạn có thể tính cho một toàn bộ JSON value hoặc một top-level element trong JSON stream, không nhất thiết là giới hạn của mọi HTTP response.

Khi vượt, ứng dụng có thể gặp:

```text
org.springframework.core.io.buffer.DataBufferLimitException:
Exceeded limit on max bytes to buffer
```

Đây là lỗi **codec buffering cục bộ**, không tự đồng nghĩa upstream trả HTTP 413.

Cấu hình ví dụ:

```java
WebClient client = WebClient.builder()
        .baseUrl("https://inventory.example.com")
        .codecs(configurer -> configurer.defaultCodecs()
                .maxInMemorySize(2 * 1024 * 1024))
        .build();
```

Tăng lên 2 MiB có thể phù hợp nếu business cần một JSON object hợp lệ 1 MiB, nhưng tăng thành 2 GiB để nhận file lớn thường không phù hợp. Chọn `Flux<DataBuffer>` hoặc file sink khi contract cho phép.

**Giới hạn codec không thay thế max file bytes, disk quota hoặc business deadline.** Một `Flux<DataBuffer>` có thể stream TB nếu bạn không tự chặn.

## 11. WebClient download file với DataBufferUtils.write(Path)

Spring Framework 6.1 có overload `DataBufferUtils.write(Publisher<DataBuffer>, Path, OpenOption...)` trả `Mono<Void>` để thể hiện hoàn thành hoặc lỗi của file write.

Ví dụ:

```java
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public final class ReactiveReportGateway {
    private final WebClient client;

    public ReactiveReportGateway(WebClient client) {
        this.client = client;
    }

    public Mono<Path> download(String id, Path temporary) {
        return client.get()
                .uri("/v1/reports/{id}/content", id)
                .exchangeToMono(response -> {
                    if (!response.statusCode().is2xxSuccessful()) {
                        int status = response.statusCode().value();
                        return response.releaseBody()
                                .then(Mono.error(
                                    new IllegalStateException(
                                        "Report HTTP " + status)));
                    }

                    Flux<DataBuffer> source =
                            response.bodyToFlux(DataBuffer.class);

                    return DataBufferUtils.write(
                            source, temporary,
                            StandardOpenOption.CREATE,
                            StandardOpenOption.TRUNCATE_EXISTING,
                            StandardOpenOption.WRITE)
                            .thenReturn(temporary);
                });
    }
}
```

Bản mẫu chỉ nêu **đường truyền theo buffers**, chưa phải hàm tải file production hoàn chỉnh:

1. `temporary` phải ở thư mục tin cậy và tên file đã được validate.
2. Status `2xx` có thể gồm 206 Partial Content. Phải xử lý riêng 200/206 theo contract.
3. `response.releaseBody()` phù hợp khi không sử dụng error body; không giữ stream lỗi làm connection leak.
4. Phải giới hạn **tổng số bytes nhận** và kiểm tra Content-Type, Content-Length, checksum.
5. Nếu pipeline error/cancel, file part có thể chứa bytes không đầy đủ; **xóa hoặc đánh dấu invalid** trước khi publish.
6. Chỉ rename/move vào final path **sau khi stream hoàn thành và validate**.
7. Tránh thao tác file blocking nặng trên Reactor Netty event loop; sử dụng asynchronous file APIs hoặc boundedElastic cho đoạn blocking.
8. Cần test xử lý response header/body mismatch, gzip bomb, slow downstream và socket reset.

### 11.1. Buffer lifecycle: đọc đúng overload

Reactor Netty có thể sử dụng `PooledDataBuffer` dựa trên memory tham chiếu. Nếu custom code giữ DataBuffer mà không release đúng, có thể gây **direct memory leak**. Nếu release trước khi downstream dùng xong, có thể gây lỗi reference count.

Theo Javadoc Spring 6.1:

| DataBufferUtils method | Kết quả | Điều cần nhớ |
|---|---|---|
| `write(source, Path, options...)` | `Mono<Void>` | API cho file destination; kiểm tra ownership theo overload |
| `write(source, OutputStream)` | `Flux<DataBuffer>` | Không tự đóng OutputStream, không tự release source buffers |
| `write(source, WritableByteChannel)` | `Flux<DataBuffer>` | Không tự đóng channel, không tự release source buffers |
| `read(Path, factory, bufferSize)` | `Flux<DataBuffer>` | Đóng channel khi Flux kết thúc |
| `readInputStream(supplier, factory, size)` | `Flux<DataBuffer>` | Đóng input stream khi Flux kết thúc |
| `join(buffers, maxBytes)` | `Mono<DataBuffer>` | Join buffers có giới hạn; xử lý ownership của buffer trả về |
| `release(buffer)` | `boolean` | Giải phóng pooled/closeable buffer theo hợp đồng |

**Đừng release máy móc trên mọi operator.** Spring codecs và file writers có thể tiếp nhận ownership; double release cũng nguy hiểm. Khi dùng `write(OutputStream)` thủ công, caller phải thực hiện cả đóng OutputStream và release buffers tại đúng thời điểm.

```java
Flux<DataBuffer> writeResults =
        DataBufferUtils.write(source, outputStream);

// Chưa có gì được ghi nếu Flux chưa được subscribe.
// Overload OutputStream không tự close stream và
// không tự release các DataBuffer của source.
```

Với output file bình thường, overload Path thuận tiện hơn, nhưng vẫn phải test cleanup khi cancel/error.

## 12. WebClient upload từ file và Flux<DataBuffer>

Để upload file raw qua WebClient:

```java
import java.nio.file.Path;
import org.springframework.core.io.FileSystemResource;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.BodyInserters;
import reactor.core.publisher.Mono;

public Mono<Void> upload(Path file) {
    return webClient.put()
            .uri("/v1/blobs/{id}", "blob-123")
            .contentType(MediaType.APPLICATION_OCTET_STREAM)
            .body(BodyInserters.fromResource(
                    new FileSystemResource(file)))
            .retrieve()
            .toBodilessEntity()
            .then();
}
```

Đường này không bắt business layer tạo một `byte[]` chứa toàn file. Zero-copy chỉ khả thi trong một số đường truyền/connector và cấu hình (ví dụ TLS hoặc transforms có thể loại khả năng zero-copy); **không hứa mọi FileSystemResource upload đều zero-copy**.

Nếu cần publisher bytes từ file:

```java
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import org.springframework.core.io.buffer.DefaultDataBufferFactory;
import org.springframework.web.reactive.function.BodyInserters;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Flux<DataBuffer> chunks = DataBufferUtils.read(
        file,
        new DefaultDataBufferFactory(),
        64 * 1024);

Mono<Void> uploaded = webClient.put()
        .uri("/v1/blobs/{id}", "blob-123")
        .contentType(MediaType.APPLICATION_OCTET_STREAM)
        .body(BodyInserters.fromDataBuffers(chunks))
        .retrieve()
        .toBodilessEntity()
        .then();
```

`DataBufferUtils.read(Path)` đóng file channel khi Flux kết thúc. Một custom transform giữ DataBuffers ngoài publisher phải quản lý ref count/cancellation theo ownership. Retry upload cần nguồn **mở lại được**, file không thay đổi và operation có idempotency contract.

### 12.1. Backpressure cần đi xuyên qua operator và transport

Reactor downstream có thể dùng demand signal (`request(n)`) để điều tiết upstream, nhưng:

- HTTP socket và TLS vẫn có internal buffers.
- HTTP/2 có flow-control windows riêng.
- `flatMap`, `publishOn`, `buffer` và `prefetch` có thể giữ nhiều items.
- Disk ghi chậm có thể làm queue tích tụ.
- Codec có thể phải buffer đủ một record JSON.
- Một custom subscriber request quá nhiều có thể phá mục tiêu bounded consumption.

**Backpressure không phải giấy chứng nhận bộ nhớ cố định.** Kiểm thử slow disk/slow consumer, memory và active buffers mới chứng minh pipeline phù hợp.

## 13. Streaming JSON, NDJSON và SSE theo đơn vị dữ liệu

File streaming thường là dòng bytes. JSON streaming là truyền **các giá trị/records hợp lệ** theo thời gian.

### 13.1. JSON array lớn

```http
Content-Type: application/json

[{"sku":"A1","quantity":3},{"sku":"B2","quantity":8}]
```

Có thể nhận theo DTO Flux:

```java
Flux<StockEvent> records = webClient.get()
        .uri("/v1/stock/events")
        .accept(MediaType.APPLICATION_JSON)
        .retrieve()
        .bodyToFlux(StockEvent.class);
```

Với decoder thích hợp, mỗi top-level array element có thể được phát dần. Tuy nhiên một element rất lớn vẫn cần nhiều memory; giới hạn codec vẫn quan trọng. `bodyToMono(new ParameterizedTypeReference<List<StockEvent>>() {})` thường materialize cả list.

### 13.2. NDJSON

```http
Content-Type: application/x-ndjson

{"sku":"A1","quantity":3}
{"sku":"B2","quantity":8}
```

```java
Flux<StockEvent> events = webClient.get()
        .uri("/v1/stock/events.ndjson")
        .accept(MediaType.APPLICATION_NDJSON)
        .retrieve()
        .bodyToFlux(StockEvent.class);
```

NDJSON cho phép parse theo records mà không cần một JSON array toàn dữ liệu. Nhưng:

- Một record có thể lớn; đặt max size per record.
- Một dòng có thể bị chia qua nhiều TCP packets và DataBuffers.
- Không suy một DataBuffer = một JSON line.
- Cần xử lý dòng hỏng/đứt giữa chừng và checkpoint/reconnect.
- Consumer chậm cần bounded queue hoặc cách điều tiết phù hợp.

### 13.3. Server-Sent Events (SSE)

```http
Content-Type: text/event-stream

id: event-42
event: stock-changed
data: {"sku":"A1","quantity":2}

```

Ví dụ:

```java
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.MediaType;
import org.springframework.http.codec.ServerSentEvent;
import reactor.core.publisher.Flux;

Flux<ServerSentEvent<String>> updates =
        webClient.get()
                .uri("/v1/notifications")
                .accept(MediaType.TEXT_EVENT_STREAM)
                .retrieve()
                .bodyToFlux(new ParameterizedTypeReference<
                        ServerSentEvent<String>>() {});
```

Stream SSE có thể kéo dài hàng giờ; đừng `collectList()` chờ kết thúc. Quan tâm heartbeat/idle timeout, cancellation, reconnection, `Last-Event-ID` và chính sách duplicate events theo contract. Event framing khác network chunk boundary.

## 14. Multipart/form-data: file lớn và field metadata nhỏ

Multipart cho phép truyền nhiều parts qua một HTTP request: text, metadata JSON và file binary.

```http
POST /v1/documents HTTP/1.1
Content-Type: multipart/form-data; boundary=sample-boundary

--sample-boundary
Content-Disposition: form-data; name="documentType"

invoice
--sample-boundary
Content-Disposition: form-data; name="file"; filename="invoice.pdf"
Content-Type: application/pdf

<binary bytes>
--sample-boundary--
```

Đây là minh họa framing, không nên tự xây multipart boundary nếu framework có writer/converter chuẩn. `application/octet-stream` raw upload khác `multipart/form-data`.

### 14.1. RestClient multipart với FileSystemResource

```java
import org.springframework.core.io.FileSystemResource;
import org.springframework.http.MediaType;
import org.springframework.util.LinkedMultiValueMap;
import org.springframework.util.MultiValueMap;

MultiValueMap<String, Object> form =
        new LinkedMultiValueMap<>();

form.add("documentType", "invoice");
form.add("file", new FileSystemResource(sourceFile));

restClient.post()
        .uri("/v1/documents")
        .contentType(MediaType.MULTIPART_FORM_DATA)
        .body(form)
        .retrieve()
        .toBodilessEntity();
```

Spring message converter tạo part headers và multipart boundary. `FileSystemResource` giúp dùng nguồn file mà business layer không tự giữ byte array toàn file. Tuy nhiên cần test converter, interceptor và request factory trên transport thật để xác nhận streaming.

### 14.2. WebClient multipart

```java
import org.springframework.core.io.FileSystemResource;
import org.springframework.http.client.MultipartBodyBuilder;
import org.springframework.web.reactive.function.BodyInserters;
import reactor.core.publisher.Mono;

MultipartBodyBuilder parts = new MultipartBodyBuilder();
parts.part("documentType", "invoice");
parts.part("file", new FileSystemResource(sourceFile));

Mono<Void> saved = webClient.post()
        .uri("/v1/documents")
        .body(BodyInserters.fromMultipartData(parts.build()))
        .retrieve()
        .toBodilessEntity()
        .then();
```

`MultipartBodyBuilder` dựng parts/metadata; việc gửi bytes theo từng phần phụ thuộc resource type, encoder và connector.

### 14.3. Những bẫy multipart

| Thành phần | Rủi ro | Cách xử lý |
|---|---|---|
| `ByteArrayResource(Files.readAllBytes(...))` | Materialize file lên heap | Dùng FileSystemResource |
| `InputStreamResource` one-shot | Không thể replay upload | Mở mới stream/spool hoặc cấm retry |
| Manually đặt boundary | Header/body không khớp | Để multipart writer tạo boundary |
| Không biết multipart total size | Không thể đặt Content-Length chính xác | Cho transport định framing hoặc sửa contract |
| Server max part size | Có thể reject sớm hoặc sau partial body | Kiểm tra 413, contract |
| Logging multipart | Lộ binary/PII và tạo copies | Log metadata có giới hạn |
| Retry sau timeout | Remote có thể đã lưu document | Idempotency key/upload session |
| Nhiều uploads cùng lúc | Tốn socket, disk I/O, upstream slots | Bulkhead/rate limit |
| Multipart filename từ user | Path traversal hoặc metadata sai | Validate/sanitize, không dùng làm local path |

**Một source body replayable chưa đủ để operation retry an toàn:** ý định nghiệp vụ phải idempotent hoặc có đối soát.

## 15. Nơi streaming biến mất ngoài ý muốn

Những anti-pattern sau có thể xảy ra ở bất kỳ client nào:

```java
// 1. Đọc toàn file trước upload:
byte[] allBytes = Files.readAllBytes(file);

// 2. RestClient gom cả response:
byte[] bytes = restClient.get()
        .uri("/huge-file")
        .retrieve()
        .body(byte[].class);

// 3. WebClient phát chunks rồi gom:
Mono<List<DataBuffer>> buffered =
        webClient.get()
                .uri("/huge-file")
                .retrieve()
                .bodyToFlux(DataBuffer.class)
                .collectList();

// 4. JSON records rồi tạo list vô hạn:
Mono<List<StockEvent>> allEvents =
        webClient.get()
                .uri("/events")
                .retrieve()
                .bodyToFlux(StockEvent.class)
                .collectList();
```

Ngoài ra, custom interceptor có thể thực hiện:

```java
byte[] body = response.getBody().readAllBytes();
log.debug("response body bytes={}", body.length);
```

Chỉ riêng `readAllBytes()` có thể buffer toàn body, dù log không in nội dung. Nếu wrapper không cung cấp lại stream, converter sau interceptor có thể không còn dữ liệu để đọc.

### 15.1. Bảo vệ error body

Response HTTP 500 có thể chứa HTML dài, JSON lỗi lớn hoặc nội dung nhị phân. Logging/status handler chỉ nên:

1. Ghi status, Content-Type và correlation ID.
2. Đọc preview tối đa vài KiB theo policy, không toàn body.
3. Không lộ token, cookie, thông tin người dùng hoặc payment payload.
4. Discard/close body đúng để giải phóng connection.
5. Không retry codec/contract error mù quáng.

Đừng để một error response lớn hơn dự kiến gây OOM trong chính error handler.

## 16. Content-Length, Transfer-Encoding, compression và byte limits

| Header/khái niệm | Ý nghĩa | Không chứng minh |
|---|---|---|
| `Content-Length` | Số octets body được mô tả theo HTTP semantics | Body không bị buffer |
| HTTP/1.1 chunked | Framing theo chunks | Application xử lý từng chunk |
| HTTP/2 DATA | Frames và flow control | Decoder không gom một JSON value |
| `Content-Encoding: gzip` | Representation được nén | Decoded size nhỏ |
| `Content-Type` | Media type cho codec | Body đạt contract |
| `Content-Disposition` | Metadata filename/attachment | Filename đáng tin để ghi file |
| `Accept-Encoding` | Client chấp nhận encoding | Có max decoded size |
| `Range/Content-Range` | Một phần representation | Resume đúng version |
| `ETag/If-Range` | Validator/version trong resume | Checksum toàn file đúng |

### 16.1. Compression bomb

Body nén 5 MiB có thể giải nén thành vài GiB. Khi HTTP client hoặc business layer giải nén:

- Giới hạn **compressed bytes** và **decoded bytes**.
- Theo dõi compression ratio/CPU.
- Giới hạn disk quota và số output files nếu giải archive.
- Không giải ZIP entries có path traversal (zip slip).
- Xác định checksum áp cho wire/encoded representation hay decoded file theo contract.

Không dùng mỗi `Content-Length` của representation đã nén để quyết định output chắc chắn dưới quota.

### 16.2. Content-Length không phải số bytes thực tế

Server có thể khai sai Content-Length, kết nối bị cắt, hoặc response bị thay đổi bởi proxy. Client nên **đếm bytes thực** khi stream và so sánh expected size khi đã biết. Với HTTP/2 hoặc streaming content unknown length, phải có giới hạn khác.

**Không coi header HTTP là dữ liệu tin cậy tuyệt đối** để quyết định allocation hoặc tên file.

## 17. Streaming kéo dài vòng đời HTTP exchange

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant P as Connection pool
    participant S as Upstream
    C->>P: Acquire lease
    P-->>C: Connection
    C->>S: GET /reports/large
    S-->>C: Status + headers
    Note over C: Body có thể chưa đọc xong
    loop Chunks
        S-->>C: Data
        C->>C: Decode hoặc write từng phần
    end
    C->>C: EOF / close / cancel
    C->>P: Return/close connection theo transport
```

Nếu caller nhận `InputStream` rồi quên đóng, pool connection có thể bị giữ và request khác chờ lease. Với HTTP/2 multiplexing, stream lifecycle và physical connection lifecycle khác nhau; không giả định mỗi stream cancel đóng cả socket.

### 17.1. Timeout và cancellation

Có nhiều timer:

- Pool acquire timeout.
- TCP connect timeout.
- TLS handshake timeout.
- Response/read timeout hoặc idle timeout.
- Business deadline cho toàn transfer.
- Retry/backoff deadline.

Một server gửi **một byte mỗi giây** có thể tránh một số idle/read timeouts nhưng giữ download hàng giờ. Do đó cần overall deadline và byte budget, không chỉ “chờ data 2 giây”.

Với `BodyHandlers.ofInputStream()`, `send()` có thể trả sau headers; code vẫn cần deadline khi đọc body và ghi file.

### 17.2. Hủy không phải rollback remote

Cancel response GET thường ngừng nhu cầu download; tài nguyên nên được giải phóng. Với upload POST có side effects, client có thể đã gửi body và server đã commit dù response bị mất.

Retry chỉ khi:

- Operation được phép retry theo method/contract.
- Body có thể **replay y nguyên**.
- Có idempotency key hoặc upload session khi cần.
- Deadline và retry budget còn.
- Attempt trước đã đóng/cancel stream và xử lý temp state.

Không ngủ backoff trong lúc response stream attempt trước vẫn mở.

## 18. Resume bằng Range: ghép đúng file, không nối mù

HTTP Range cho phép yêu cầu một phần representation:

```http
GET /v1/reports/r1 HTTP/1.1
Range: bytes=1048576-
If-Range: "version-42"
```

Khi đáp ứng, server có thể trả:

```http
HTTP/1.1 206 Partial Content
Content-Range: bytes 1048576-2097151/2097152
ETag: "version-42"
```

Để resume an toàn:

1. Server hỗ trợ byte ranges theo contract.
2. Status là `206`, không nhầm `200` full response.
3. Content-Range bắt đầu đúng offset và tổng size hợp lý.
4. ETag/Last-Modified/If-Range dùng để phát hiện representation thay đổi.
5. Compression và representation encoding không làm byte offsets sai.
6. Chỉ append vào file part đã được xác minh.
7. Sau cùng kiểm length + full digest.

Nếu server bỏ Range và trả `200 OK`, **không append** cả file vào partial file. Nếu ETag đã đổi, thường phải bắt đầu download mới. Một upload resumable theo từng part/session là API riêng, không nên tự suy ra từ HTTP Range download.

## 19. Streaming giảm heap nhưng vẫn có tài nguyên hữu hạn

| Tài nguyên | Rủi ro với file/stream lớn | Biện pháp |
|---|---|---|
| Java heap | `byte[]`, List, JSON tree lớn | Không aggregate vô hạn, max body/record size |
| Direct/native memory | Netty pooled buffers không release | Rõ ownership, leak detection |
| HTTP connection pool | Stream chưa EOF/close giữ lease | Close/cancel, giới hạn concurrent streams |
| File descriptors | FileChannel/InputStream không đóng | try-with-resources, lifecycle callbacks |
| Disk space | File part chứa hàng TB | Disk quota, size limit, cleanup jobs |
| CPU | Checksum, compression, JSON decode | Giới hạn concurrency, CPU budget |
| Network egress | Retry/tải quá nhiều lần | Max attempts, conditional requests, resume |
| Threads | Blocking I/O nhiều calls | Bounded executor hoặc Java 21 virtual threads |
| Reactor event loops | Ghi disk blocking trực tiếp | Async file channel / boundedElastic |
| Upstream quota | Nhiều uploads cùng lúc | Bulkhead, rate limiter |
| Observability | Body logging/tracing quá lớn | Metadata, kích thước và prefix giới hạn |

### 19.1. Atomic publish thay vì ghi thẳng file final

Nên dùng quy trình:

```text
HTTP bytes
  ↓
Temp file trong thư mục an toàn (.part)
  ↓
Đọc đến EOF + verify Content-Length/checksum + MIME
  ↓
Đóng stream/file channel
  ↓
Atomic move hoặc publish protocol đáng tin
  ↓
File final được phép sử dụng
```

Nếu download fail hoặc bị cancel, phần temp phải bị xóa/đánh dấu invalid. Không thông báo “đã có báo cáo” khi chỉ tải 40%. Nếu filesystem không hỗ trợ atomic move, thiết kế publish riêng (versioned filename/manifest) thay vì ghi đè file đang được reader mở.

### 19.2. Bảo vệ đường dẫn tệp

Không lấy trực tiếp `Content-Disposition: filename="../../../etc/passwd"` hay URL path/tenant ID từ upstream rồi tạo local `Path`. Dùng tên file sinh nội bộ hoặc sanitize + canonical path check, giới hạn directory, extension và quyền ghi.

Không tin Content-Type khi quyết định file vô hại; nếu API dùng file PDF/image, có thể cần kiểm tra magic bytes, antivirus/content scanning theo yêu cầu sản phẩm.

### 19.3. Số stream in-flight khác số TCP connections

HTTP/1.1 thường gắn một response đang đọc với một connection. HTTP/2 có thể multiplex nhiều streams trên một physical connection. Vì thế:

- `bulkhead.maxConcurrentCalls` nên đo protected operations.
- Pool metric `leased` đo connection theo transport.
- Stream count có thể khác connection count.
- Cancellation của một HTTP/2 stream không nhất thiết đóng cả socket.
- Nhiều stream dài có thể chiếm resources dù số connections không cao.

Đặt giới hạn theo **upstream capacity và memory/disk sink**, không chỉ đếm physical connections.

## 20. Quan sát streaming: đo bytes và vòng đời

Một lần gọi tải file 2 GB thành công cần biết nhiều hơn HTTP 200:

| Metric/field gợi ý | Ví dụ | Mục đích |
|---|---|---|
| `downstream.service` | report-api | Nhận diện upstream |
| `operation` | download-report | Use case cố định |
| `http.status_code` | 200/206/503 | Status thật |
| `transfer.bytes_received` | 2.147.483.648 | Kiểm actual bytes |
| `transfer.bytes_expected` | từ Content-Length khi hợp lệ | Đối chiếu |
| `transfer.duration` | 45s | Toàn bộ body, không chỉ headers |
| `transfer.outcome` | success/partial/cancelled | Không coi partial success |
| `active_streams` | 7 | Concurrency |
| `pool.leased/pending` | Theo route | Pool pressure |
| `codec.max_in_memory` | 262144 | Biết giới hạn aggregation |
| `buffer.direct_memory` | Theo runtime | Leak/pressure |
| `disk.temp_bytes` | Theo tenant/service | Quota |
| `retry.attempt` | 1,2,3 | Bóc retry amplification |
| `checksum.verification` | passed/failed | Tính toàn vẹn |
| `cancellation.reason` | deadline/client_cancel | Resource lifecycle |

Tên trên mang tính mô hình; registry Micrometer/Actuator/Netty/JDK thực tế có thể dùng tên khác. Không gắn raw filename, SKU, order ID, token hoặc đường dẫn đầy đủ vào metric labels vì cardinality và bảo mật.

### 20.1. Phải có hai mốc thời gian

1. **Time to headers:** từ khi request bắt đầu đến status/headers.
2. **Time to body complete:** từ khi request bắt đầu đến EOF, file flush/verify hoàn tất.

Với streaming, hai mốc có thể chênh nhau hàng phút hoặc hàng giờ. Một dashboard chỉ đo headers có thể báo upstream nhanh dù file tải thực tế rất chậm.

### 20.2. Theo dõi partial và cleanup

Các outcomes cần phân biệt:

- `SUCCESS_VERIFIED`: nhận đủ và kiểm tra integrity.
- `HTTP_ERROR`: status không hợp lệ, không ghi file final.
- `TRANSPORT_ERROR`: socket reset/EOF bất thường.
- `BODY_LIMIT_EXCEEDED`: vượt byte budget.
- `DECODE_ERROR`: NDJSON/codec sai.
- `LOCAL_DISK_ERROR`: không ghi được file.
- `CANCELLED`: caller không cần nội dung nữa.
- `DEADLINE_EXCEEDED`: hết business time budget.
- `UNKNOWN_REMOTE_OUTCOME`: upload có side effect không rõ kết quả.

Phân loại giúp chọn retry/cleanup đúng thay vì gắn mọi lỗi là `HTTP 500`.

## 21. Ma trận integration test và fault injection

Một unit test trên `ByteArrayInputStream` không chứng minh HTTP transport thực streaming. Cần mock server, slow producer, slow consumer và đo resource lifetime.

| Kịch bản | Thiết lập test | Kỳ vọng |
|---|---|---|
| GET file 1 GiB | Server gửi dần từng chunk | Sink nhận dần, không giữ mảng 1 GiB |
| GET 200, body cắt | Server reset giữa stream | Không publish file final |
| GET Content-Length sai | Header và bytes không khớp | Báo incomplete/mismatch |
| GET 404 có HTML lớn | Response lỗi dài | Không lưu HTML thành PDF, bounded error body |
| GET slow drip | Server gửi 1 byte/giây | Deadline có tác dụng |
| GET gzip ratio cao | Ít bytes nén, giải nén rất lớn | Decoded bytes limit |
| GET HTTP/1.1 chunked | Chunked wire framing | App xử lý đúng, không suy chỉ từ header |
| GET HTTP/2 | Multiplex và DATA frames | Đúng stream/resource behavior |
| GET Range 206 | Có Content-Range/ETag | Nối file đúng offset |
| GET Range trả 200 | Server bỏ qua Range | Không append sai |
| File write disk full | Giả lập write error | Đóng response, dọn temp |
| Slow disk | Giảm tốc độ write | Queue/buffers không tăng vô hạn |
| 30 parallel downloads | Load có kiểm soát | Pool, bulkhead, memory và disk quota bounded |
| Cancel giữa stream | Dispose subscription/interrupt | Cleanup file, network, buffers |
| NDJSON record 10 MiB | Record vượt codec limit | Typed error, không OOM |
| NDJSON chunk bị chia giữa ký tự | Packet boundaries tùy ý | Decoder vẫn đúng |
| SSE không kết thúc | Server giữ stream | Subscriber nhận events và cancel |
| Multipart 200 MiB | FileSystemResource | Không materialize toàn file |
| Retry one-shot upload | Server mất response | Không replay sai hoặc duplicate |
| TLS certificate mismatch | HTTPS mock server | Fail TLS, không retry insecure |
| Proxy thay đổi framing | HTTP CONNECT proxy | Client xử lý response/cancellation |
| Logging interceptor bật | So với tắt interceptor | Tìm buffering copy phát sinh |
| WebClient maxInMemorySize thấp | JSON value lớn | DataBufferLimitException đúng, không nhầm HTTP status |

### 21.1. Thử nghiệm streaming phải chứng minh tính tăng dần

Mock server gửi chunk 1, dừng chờ latch, rồi mới gửi chunk 2. Sau khi chunk 1 được gửi, sink cần thể hiện progress **trước khi server hoàn tất body**. Nếu chỉ có file bytes sau khi server kết thúc, một tầng có thể đang buffer toàn nội dung.

Đồng thời đo heap, direct memory và queued buffers khi server phát nhanh hơn sink; đừng chỉ nhìn status 200 và header chunked.

### 21.2. Test kết thúc ở mọi nhánh

Với mỗi transport/client, test ít nhất:

- EOF thành công.
- HTTP non-2xx.
- Response timeout.
- Cancellation do caller.
- Connection reset giữa body.
- JSON/codec exception.
- Local disk error.
- Shutdown/graceful close.
- Retry/backoff sau lỗi.

Sau nhánh kết thúc, kiểm tra connection lease/stream count trở lại baseline, file part được xử lý, direct memory không leak và không còn hidden subscriber chạy tiếp.

## 22. Unit test helper copy theo bounded buffer

Để tách giới hạn bytes khỏi transport, có thể dùng một helper:

```java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;

public final class BoundedCopy {
    private BoundedCopy() {}

    public static long transfer(
            InputStream source,
            OutputStream target,
            long maxBytes) throws IOException {

        if (maxBytes < 0) {
            throw new IllegalArgumentException("maxBytes < 0");
        }

        byte[] buffer = new byte[64 * 1024];
        long total = 0;
        int count;

        while ((count = source.read(buffer)) != -1) {
            if (count == 0) {
                throw new IOException("Input stream made no progress");
            }
            if (total > maxBytes - count) {
                throw new IOException("Payload exceeds maxBytes");
            }
            target.write(buffer, 0, count);
            total += count;
        }
        return total;
    }
}
```

Một test nhỏ:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import org.junit.jupiter.api.Test;

class BoundedCopyTest {

    @Test
    void copiesWithinBudget() throws Exception {
        byte[] bytes = {1, 2, 3, 4};
        ByteArrayOutputStream output = new ByteArrayOutputStream();

        long copied = BoundedCopy.transfer(
                new ByteArrayInputStream(bytes), output, 4);

        assertEquals(4L, copied);
        assertEquals(4, output.size());
    }

    @Test
    void failsWhenBudgetExceeded() {
        byte[] bytes = {1, 2, 3, 4, 5};

        assertThrows(IOException.class, () ->
                BoundedCopy.transfer(
                        new ByteArrayInputStream(bytes),
                        new ByteArrayOutputStream(), 4));
    }
}
```

Helper **không tự đóng source/target** vì ownership ở caller; outer `try-with-resources` phải đảm bảo đóng. Khi vượt limit, output đã có thể chứa một phần bytes; do đó phải ghi vào temp path và không công bố partial file.

Unit test này kiểm tra byte budget, **không chứng minh JDK HttpClient/RestClient/WebClient không buffer**. Cần network integration test riêng.

### 22.1. Reactor StepVerifier cho cancellation

```java
import java.time.Duration;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

Flux<byte[]> chunks = Flux.concat(
        Flux.just(new byte[1024]),
        Flux.never());

StepVerifier.create(chunks)
        .expectNextCount(1)
        .thenCancel()
        .verify(Duration.ofSeconds(2));
```

Test này chứng minh Reactor cancellation signal, không trực tiếp chứng minh socket/FileChannel đã đóng. Dùng WebClient mock server và kiểm tra cleanup thực để xác minh toàn pipeline.

## 23. Checklist review theo từng client, converter và codec

- [ ] Đã xác định dung lượng body bình thường, lớn nhất, concurrency và deadline.
- [ ] Đã chọn buffering cho DTO nhỏ hoặc streaming cho file/record lớn.
- [ ] JDK response handler: `ofByteArray/ofString` hay `ofInputStream/ofFile/ofPublisher`?
- [ ] JDK upload: `ofFile/ofInputStream(supplier)`, file snapshot và repeatability đúng?
- [ ] Spring RestClient/RestTemplate: response xử lý bên trong callback/ResponseExtractor?
- [ ] Không trả InputStream từ callback đã đóng response.
- [ ] Kiểm tra `HttpMessageConverter` có chuyển cả body thành byte[]/String không?
- [ ] Kiểm tra request factory, `BufferingClientHttpRequestFactory` và logging interceptors.
- [ ] Biết thay đổi `setBufferRequestBody(boolean)` của Spring Framework 6.1.
- [ ] WebClient: `bodyToMono` hay `bodyToFlux`, có `collectList()/join()` không?
- [ ] Codec maxInMemorySize và max size của từng record được cấu hình đúng?
- [ ] WebClient `DataBuffer` ownership và overload `DataBufferUtils.write` được kiểm tra?
- [ ] Disk I/O không block Reactor Netty event loop.
- [ ] Multipart: FileSystemResource thay vì Files.readAllBytes, boundary do writer tạo?
- [ ] Không tự đặt Content-Length giả hoặc tin Content-Disposition filename.
- [ ] Response status, Content-Type, Content-Length và checksum được validate?
- [ ] Có giới hạn **actual bytes** và **decoded bytes** bên cạnh header?
- [ ] File ghi vào temp, publish atomically sau verify, cleanup trên error/cancel?
- [ ] Pool acquire/connect/response timeout và overall deadline được phân biệt?
- [ ] Retry/backoff đóng stream attempt cũ trước khi bắt đầu attempt mới?
- [ ] Upload có side effects dùng idempotency/upload session/reconciliation?
- [ ] Range resume kiểm tra 206, Content-Range, ETag và checksum?
- [ ] Có bulkhead/rate limit cho số transfers đồng thời và disk quota?
- [ ] Log chỉ ghi metadata, không giữ full file/secret trong memory?
- [ ] Integration test có slow stream, partial body, proxy, disk error, cancellation?
- [ ] Đo heap, direct memory, pool leased/pending, bytes và completion latency?

## 24. Case study: Report, Inventory và Document API

Một ứng dụng Java 21/Spring Boot 3.3 có ba luồng:

1. `GET Report API`: báo cáo 1,5 GB, PDF hoặc ZIP.
2. `GET Inventory API`: NDJSON hàng trăm nghìn thay đổi tồn kho.
3. `POST Document API`: multipart upload PDF 80 MiB.

```mermaid
flowchart TB
    O["OrderService"] --> R["ReportGateway"]
    O --> I["InventoryGateway"]
    O --> D["DocumentGateway"]
    R --> J["JDK ofInputStream / RestClient exchange"]
    J --> F["Temp file + validate + atomic publish"]
    I --> W["WebClient Flux<Record>"]
    W --> Q["Bounded record processing"]
    D --> M["Multipart FileSystemResource"]
    M --> U["Document API"]
    O -.-> L["Bulkheads / pool limits / deadline / retry budget"]
```

### 24.1. Download Report

- Status 200 và body thuộc report được yêu cầu.
- Không dùng byte[]; copy từ InputStream/DataBuffers đến temp file.
- Bounded max bytes và disk quota, kiểm Content-Length/digest/MIME.
- Nếu reset tại 70%, không publish final path.
- Nếu hỗ trợ Range, resume có ETag/If-Range; nếu không, retry từ đầu khi GET an toàn và deadline còn.
- Tất cả streams được close/dispose đúng khi xong.

### 24.2. Inventory NDJSON

- Dùng `bodyToFlux(StockEvent.class)` theo media type được API cung cấp.
- Không `collectList()` hàng triệu records.
- Validate mỗi record và max per-object size.
- Điều tiết worker/queue theo concurrency, checkpoint nếu có.
- Khi reconnect, nhận diện duplicate/missed event theo contract.
- Đo processing lag và cancellation.

### 24.3. Upload Document

- Dùng `FileSystemResource`/file publisher thay vì `Files.readAllBytes`.
- File không bị sửa trong lúc gửi.
- Multipart writer và transport được kiểm tra memory behavior.
- Với POST tạo tài liệu, dùng idempotency key hoặc upload session nếu upstream hỗ trợ.
- Nếu response timeout sau khi đã gửi, remote outcome có thể UNKNOWN; không tự retry với ID mới.

### 24.4. Không để transfers chiếm hết hệ thống

Report downloads dài cần bulkhead riêng và disk quota; Inventory event streams sống lâu có connection/timeouts riêng; Document uploads có max concurrency; Payment outbound cần SLA/connection capacity độc lập.

Dùng **một client riêng khi có lý do isolation** (TLS credentials, pool limits, codec, proxy) và tái sử dụng theo application lifecycle. Không tạo HTTP client/connection pool mới cho từng file.

## 25. Sai lầm phổ biến

| Anti-pattern | Hậu quả | Cách sửa |
|---|---|---|
| BodyHandlers.ofByteArray cho GB | Heap exhaustion | ofInputStream/ofFile |
| Thấy chunked là tin streaming | Converter có thể gom | Audit từng tầng |
| BufferingClientHttpRequestFactory cho file lớn | Buffer request/response trong RAM | Tách client hoặc bỏ wrapper |
| Chỉ setBufferRequestBody(false) trên Spring 6.1 | Không ảnh hưởng buffer ở business/converter | Kiểm tra path thực |
| Return response.getBody ngoài RestClient.exchange | Stream đã đóng | Consume trong callback |
| WebClient Flux rồi collectList | Aggregate toàn stream | Process từng chunk/record |
| DataBuffer không release | Native memory leak | Quản lý ownership |
| Release DataBuffer hai lần | Reference count error | Đọc đúng overload |
| ofFile không check status | Lưu HTML 404 thành file | Validate status trước publish |
| Dùng filename từ HTTP header làm local Path | Path traversal/overwrite | Trusted filename mapping |
| Tin duy nhất Content-Length | Truncated/malicious payload | Count bytes và checksum |
| Không giới hạn decoded bytes | Compression bomb | Decoded limit + quota |
| Không dọn temp | Đầy disk | Error/cancel cleanup |
| Retry one-shot stream | Body rỗng/sai trong attempt sau | Replayable file/snapshot |
| Retry POST upload mù | Duplicate side effects | Idempotency/reconciliation |
| Block disk write trên Reactor event loop | Nghẽn I/O | Async file/boundedElastic |
| Chỉ dùng read timeout | Slow-drip download kéo dài | Overall deadline |
| Không đóng stream trước retry | Pool starvation | Close/cancel previous response |
| Log full binary body | Leak PII và thêm buffer | Metadata/prefix giới hạn |
| Chỉ test HTTP 200 | Không thấy partial/cancel/leak | Fault injection và load test |

## 26. Câu hỏi tự kiểm tra

1. Buffering và streaming khác nhau ở đâu?
2. Vì sao HTTP/1.1 chunked không chứng minh application streaming?
3. Content-Length đã biết có bắt buộc body nằm trong RAM không?
4. Các tầng nào của Spring HTTP client có thể buffer?
5. `BodyHandlers.ofInputStream()` trả response khi nào so với `ofByteArray()`?
6. Vì sao JDK ofInputStream cần đọc EOF hoặc close?
7. Vì sao JDK ofFile vẫn có thể ghi một body 404 vào file?
8. JDK BodyPublishers.ofFile có ưu điểm gì khi gửi tệp lớn?
9. Dùng InputStream supplier qua retries cần những điều kiện gì?
10. Vì sao POST upload có thể gây duplicate dù body có thể replay?
11. Spring 6.1 thay đổi gì với `setBufferRequestBody(boolean)`?
12. `BufferingClientHttpRequestFactory` có thể làm mất streaming ở đâu?
13. HttpMessageConverter khác ClientHttpRequestFactory ở điểm nào?
14. RestClient.exchange đóng response khi nào?
15. Vì sao không trả InputStream ra khỏi RestClient.exchange callback?
16. RestTemplate.execute có thể làm gì mà getForObject(byte[].class) không phù hợp với file lớn?
17. `StreamingHttpOutputMessage.Body` cho upload làm gì?
18. Trong WebClient, `bodyToMono(String.class)` và `bodyToFlux(DataBuffer.class)` khác gì?
19. WebClient DataBufferLimitException là HTTP status hay lỗi codec local?
20. Mức 256 KiB mặc định của nhiều decoder có phải max file size không?
21. Vì sao Flux<MyDto> vẫn có thể buffer một JSON record lớn?
22. Điều gì xảy ra khi Flux<DataBuffer> được collectList?
23. DataBufferUtils.write(Path) và write(OutputStream) khác về lifecycle ra sao?
24. Vì sao release DataBuffer sai có thể gây native memory leak/corruption?
25. NDJSON khác JSON array một tài liệu lớn thế nào?
26. Một network chunk có nhất thiết tương ứng một dòng NDJSON không?
27. Vì sao SSE không nên collectList?
28. Multipart/form-data khác raw application/octet-stream như thế nào?
29. Vì sao FileSystemResource thuận tiện hơn ByteArrayResource cho file lớn?
30. Nếu Content-Length không biết, có nên tự đặt bằng 0 không?
31. Vì sao file gzip nhỏ vẫn có thể tiêu thụ nhiều disk/memory?
32. Khi body nhận 80% rồi reset, có được publish file final không?
33. Vì sao phải quản lý cả time-to-headers và time-to-body-complete?
34. Range resume cần kiểm tra những header và validator nào?
35. Nếu server trả 200 thay vì 206 cho Range, có được append vào part không?
36. Vì sao cancellation không đảm bảo upload POST chưa commit ở server?
37. Những tài nguyên nào có thể leak khi stream bị bỏ quên?
38. Test nào chứng minh sink nhận chunk đầu trước khi server gửi EOF?
39. Vì sao chỉ đo heap chưa đủ với Reactor Netty?
40. Làm thế nào tránh stream downloads làm nghẽn Payment API?

## 27. Tài liệu kỹ thuật tham khảo

- **Java SE 21 HttpResponse.BodyHandlers:** [Oracle Javadoc](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html), khác biệt ofByteArray/ofString và ofInputStream/ofFile/ofPublisher.
- **Java SE 21 HttpResponse.BodySubscribers:** [Oracle Javadoc](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodySubscribers.html), nghĩa vụ đọc hết hoặc close InputStream.
- **Java SE 21 HttpRequest.BodyPublishers:** [Oracle Javadoc](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublishers.html), nguồn body từ file, stream, publisher.
- **Spring Framework 6.1 RestClient.RequestBodySpec:** [Javadoc](https://docs.spring.io/spring-framework/docs/6.1.0/javadoc-api/org/springframework/web/client/RestClient.RequestBodySpec.html), overload `body(StreamingHttpOutputMessage.Body)`.
- **Spring Framework 6.1 RestClient.RequestHeadersSpec:** [Javadoc](https://docs.spring.io/spring-framework/docs/6.1.0/javadoc-api/org/springframework/web/client/RestClient.RequestHeadersSpec.html), response lifecycle của `exchange(...)`.
- **Spring Framework 6.1 Request Factory:** [SimpleClientHttpRequestFactory](https://docs.spring.io/spring-framework/docs/6.1.0/javadoc-api/org/springframework/http/client/SimpleClientHttpRequestFactory.html) và [BufferingClientHttpRequestFactory](https://docs.spring.io/spring-framework/docs/6.1.0/javadoc-api/org/springframework/http/client/BufferingClientHttpRequestFactory.html).
- **Spring Framework 6.1 RestTemplate:** [Javadoc](https://docs.spring.io/spring-framework/docs/6.1.0/javadoc-api/org/springframework/web/client/RestTemplate.html), `execute/ResponseExtractor`.
- **Spring Framework 6.1 DataBufferUtils:** [Javadoc](https://docs.spring.io/spring-framework/docs/6.1.0/javadoc-api/org/springframework/core/io/buffer/DataBufferUtils.html), read/write/join/release.
- **Spring Framework 6.1 Jackson Decoder:** [Javadoc](https://docs.spring.io/spring-framework/docs/6.1.15/javadoc-api/org/springframework/http/codec/json/AbstractJackson2Decoder.html), maxInMemorySize và lỗi khi vượt.
- **Spring WebClient:** [Configuration reference](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-builder.html), codec limits và HTTP connector.
- **HTTP standards:** [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110) về HTTP semantics và Range; [RFC 9112](https://www.rfc-editor.org/rfc/rfc9112) về HTTP/1.1 framing; [RFC 9113](https://www.rfc-editor.org/rfc/rfc9113) về HTTP/2.

Các ví dụ bám **Java 21, Spring Framework 6.1 và Spring Boot 3.3**, nhưng vẫn cần kiểm tra transport, codecs, interceptors, proxy và hợp đồng upstream trong dự án thực tế. Việc ghi bài ở STEP 4 là hoàn thiện kỹ thuật tệp; QA nội dung chuyên môn thực hiện ở STEP 6.

**Ghi nhớ:** **Streaming end-to-end** không chỉ là đọc hay ghi bytes theo chunks ở network. Phải xác minh rằng **business layer, converter/codec, interceptor, request factory, response handler và sink** không gom toàn body không giới hạn. Với file lớn, ưu tiên JDK `ofInputStream/ofFile`, RestClient `exchange` callback, WebClient `Flux<DataBuffer>` + file sink và multipart `FileSystemResource`. Đồng thời áp **max actual/decoded bytes, disk quota, concurrency limit, deadline, checksum, temp + atomic publish, close/cancel và retry idempotency**. Một HTTP client tin cậy không chỉ tránh OOM mà còn không công bố file partial, không rò connection và không phát lại upload có tác dụng phụ khi remote outcome chưa rõ.
