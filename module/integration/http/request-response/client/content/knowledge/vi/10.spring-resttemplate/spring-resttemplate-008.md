# execute, RequestCallback và ResponseExtractor cho dữ liệu lớn

## 1. Bài toán và mục tiêu

Bài thuộc chương **Spring RestTemplate** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Module hướng tới thiết kế HTTP client tin cậy cho ứng dụng tích hợp dịch vụ: định dạng URI, header, phương thức, phản hồi, xác thực, timeout, retry, quản lý kết nối, quan sát và kiểm thử các tình huống mạng bất thường.

Khi gọi API trả JSON vài KiB, ta thường dùng `RestTemplate.getForObject(...)` hoặc `exchange(..., String.class)`. Nhưng khi đối tác trả **file 500 MiB**, export CSV hàng triệu dòng, hoặc nhận một bản tải lên lớn, cách dùng `byte[]` hay `String` làm kiểu body có thể giữ toàn bộ dữ liệu trong heap. Chỉ một vài request đồng thời có thể gây tăng GC, tràn bộ nhớ hoặc tạo ra file dở dang mà ứng dụng nhầm là hoàn tất.

`RestTemplate.execute(...)` cung cấp lối truy cập ở mức thấp hơn để:

- Ghi request theo từng phần thông qua **`RequestCallback`**.
- Nhận status và stream response thông qua **`ResponseExtractor<T>`**.
- Xử lý body **bên trong vòng đời HTTP response**, giảm nguy cơ lộ/giữ kết nối.
- Trả về **kết quả nhỏ** như số byte, checksum hoặc đường dẫn file hoàn chỉnh thay vì giữ toàn bộ body.

Sau bài học, bạn có thể viết upload và download theo luồng, phân biệt trách nhiệm callback/extractor, thiết kế giới hạn dữ liệu và cleanup, xử lý lỗi HTTP/I/O, đồng thời kiểm thử request/response khi mạng chậm hoặc mất kết nối.

**Phiên bản minh họa:** Java 17+, Spring Framework 6.x và Spring Boot 3.x khi cần cấu hình bean. `RestTemplate` là client **blocking**, kể cả khi ta đọc/ghi dữ liệu theo từng chunk. Các chi tiết buffering, chunked transfer, timeout phụ thuộc `ClientHttpRequestFactory` và HTTP transport; phải kiểm chứng với phiên bản sử dụng.

## 2. Vì sao `getForObject` và `exchange` thông thường chưa đủ?

Ví dụ dễ viết nhưng rủi ro với response lớn:

```java
byte[] pdf = restTemplate.getForObject(
        "/reports/{id}", byte[].class, reportId);

// Toàn bộ PDF đã nằm trong một byte[] trên heap.
Files.write(Path.of("report.pdf"), pdf);
```

`byte[]` thường được tạo đủ để chứa response body trước khi trả cho caller. Nếu 30 request cùng tải file 200 MiB, chỉ các mảng byte đầu ra đã có thể chiếm hàng GiB heap; còn các bản sao, buffer, JSON conversion và request khác chưa được tính.

Một số lối giải quyết tưởng hợp lý nhưng vẫn có vấn đề:

- `getForObject(..., InputStreamResource.class)` rồi giữ stream để đọc ngoài phương thức: response của `RestTemplate` có thể đã được đóng khi lời gọi kết thúc.
- `exchange(..., ResponseEntity<byte[]>)` rồi chuyển thành file: vẫn phải giữ toàn bộ body trong bộ nhớ.
- Trả thẳng `response.getBody()` từ `ResponseExtractor`: stream được tạo từ response đang thuộc vòng đời quản lý của `RestTemplate`; **không hợp lệ để tiếp tục đọc sau khi `execute()` kết thúc**.
- Chỉ tăng heap và connection pool: che triệu chứng mà không quản lý giới hạn dung lượng hoặc concurrency.

Lựa chọn phù hợp khi cần xử lý file lớn: dùng `execute()`, tiêu thụ stream **trong** extractor, ghi ra file tạm, kiểm soát số byte và chỉ công bố kết quả sau khi tải xong.

## 3. Hiểu chữ ký của `RestTemplate.execute()`

Overload thông dụng:

```java
<T> T execute(
        String url,
        HttpMethod method,
        RequestCallback requestCallback,
        ResponseExtractor<T> responseExtractor,
        Object... uriVariables
);
```

Ngoài overload dùng mẫu URL `String`, còn có overload nhận `URI` đã dựng sẵn. Với template kiểu `String`, Spring áp dụng `UriTemplateHandler` của template để thay các biến đường dẫn/query theo quy tắc encoding.

Hai interface chính:

```java
@FunctionalInterface
public interface RequestCallback {
    void doWithRequest(ClientHttpRequest request) throws IOException;
}

@FunctionalInterface
public interface ResponseExtractor<T> {
    T extractData(ClientHttpResponse response) throws IOException;
}
```

`RequestCallback` xử lý **request trước khi thực thi**: gắn headers, chọn content type, ghi body. `ResponseExtractor<T>` xử lý **response khi còn mở**: xem status/headers, đọc response body và chuyển thành kết quả `T`.

```mermaid
sequenceDiagram
    participant S as Service / Gateway
    participant R as RestTemplate
    participant C as RequestCallback
    participant H as HTTP transport
    participant E as ResponseExtractor
    S->>R: execute(url, method, callback, extractor)
    R->>C: doWithRequest(ClientHttpRequest)
    C-->>R: Headers + ghi request body
    R->>H: Gửi request
    H-->>R: Nhận HTTP response
    Note over R: ResponseErrorHandler xử lý status lỗi
    R->>E: extractData(ClientHttpResponse)
    E->>E: Đọc stream / ghi file / tính checksum
    E-->>R: Kết quả T nhỏ
    Note over R: Đóng ClientHttpResponse
    R-->>S: Trả T
```

Spring `RestTemplate` quản lý việc **đóng `ClientHttpResponse`** khi thực thi kết thúc, kể cả khi extractor phát sinh exception. Tuy nhiên, ứng dụng vẫn phải quản lý tài nguyên **do chính nó mở** như file tạm, `OutputStream`, parser và executor. Đóng stream đầu vào sớm trong extractor có thể ngăn reuse connection, nhưng có thể cần thiết khi bỏ qua body hoặc dừng do giới hạn.

### 3.1. `ResponseExtractor<T>` khác `HttpMessageConverter`

| Cách gọi | Cách xử lý body | Kết quả thường gặp |
|---|---|---|
| `getForObject(..., byte[].class)` | Converter đọc toàn bộ body thành mảng byte | `byte[]` |
| `exchange(..., MyDto.class)` | Converter parse dữ liệu thành DTO | `ResponseEntity<MyDto>` |
| `execute(..., extractor)` | **Code của ứng dụng** đọc stream khi response mở | `Path`, `Long`, checksum, DTO sinh dần |
| `execute(..., null)` | Không có extractor xử lý response body | Có thể bỏ qua dữ liệu; không phù hợp cho download |

`ResponseExtractor<T>` là điểm mở rộng linh hoạt nhưng bạn phải tự đảm bảo bộ nhớ, kích thước và xử lý lỗi khi tự đọc body.

### 3.2. Vị trí `ResponseErrorHandler` rất quan trọng

Mặc định, `RestTemplate` dùng `DefaultResponseErrorHandler`. Nó kiểm tra status và thường **ném exception trước khi gọi extractor** với HTTP 4xx/5xx. Vì vậy:

- 404/503 theo mặc định không đi vào nhánh đọc file thành công của extractor.
- Các status 3xx hoặc 2xx ngoài hợp đồng vẫn cần được kiểm tra rõ.
- Error handler mặc định có thể **đọc body lỗi vào `byte[]`** để tạo exception. Nếu upstream có thể trả body lỗi rất lớn, cần một **error handler đọc có giới hạn**, hoặc thiết kế đặc biệt cho endpoint này. Streaming thành công **không tự động chứng minh nhánh HTTP lỗi không ngốn heap**.

Nếu thay error handler để không ném với 4xx/5xx, chính extractor phải kiểm tra status và xử lý body lỗi phù hợp. Tránh tắt error handler trên template dùng chung mà không cập nhật mọi caller.

## 4. Cấu hình client dùng chung trước khi xử lý dữ liệu lớn

Dưới đây là cấu hình Spring Boot 3.x dùng Apache HttpClient 5 Classic với connection pool riêng cho download/upload. Cách này cho phép điều khiển **thời gian chờ lấy kết nối từ pool**, điều mà request factory đơn giản không phải lúc nào cũng cung cấp.

```java
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.Timeout;
import org.springframework.boot.web.client.RestTemplateBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestTemplate;

@Configuration(proxyBeanMethods = false)
class LargeTransferConfiguration {

    @Bean(destroyMethod = "close")
    CloseableHttpClient largeTransferApacheClient() {
        var manager = PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(30)
                .setMaxConnPerRoute(10)
                .setDefaultConnectionConfig(ConnectionConfig.custom()
                        .setConnectTimeout(Timeout.ofSeconds(3))
                        .build())
                .build();

        var config = RequestConfig.custom()
                .setConnectionRequestTimeout(Timeout.ofSeconds(2))
                .setResponseTimeout(Timeout.ofSeconds(15))
                .build();

        return HttpClients.custom()
                .setConnectionManager(manager)
                .setDefaultRequestConfig(config)
                .disableAutomaticRetries()
                .disableRedirectHandling()
                .build();
    }

    @Bean
    RestTemplate largeTransferRestTemplate(
            RestTemplateBuilder bootBuilder,
            CloseableHttpClient largeTransferApacheClient) {

        return bootBuilder
                .rootUri("https://partner.example.com")
                .requestFactory(() ->
                        new HttpComponentsClientHttpRequestFactory(
                                largeTransferApacheClient))
                .build();
    }
}
```

Tọa độ dependency Maven của Apache Classic 5 là `org.apache.httpcomponents.client5:httpclient5`; Spring Boot nên quản lý phiên bản tương thích qua BOM. `RestTemplate` dùng Apache Classic vẫn là **blocking**; một call tải chậm sẽ chiếm thread tương ứng, nên cần giới hạn request đồng thời ở tầng ứng dụng.

**Không nên đọc các timeout trên như một tổng deadline 15 giây.** Thời gian chờ pool, connect, TLS, response và nhiều lần đọc body có thể cộng dồn. Với file lớn, deadline nghiệp vụ nên bao trùm cả **thời gian ghi file** và retry, kèm cơ chế hủy/đóng tài nguyên thích hợp.

Client/pool nên được tạo một lần theo application scope hoặc theo upstream, và đóng khi shutdown. Không tạo `new RestTemplate`/Apache client cho mỗi file.

## 5. Download lớn: `ResponseExtractor` ghi stream vào file tạm

### 5.1. Mẫu hoàn chỉnh với giới hạn byte và cleanup

Ví dụ tải `GET /reports/{id}` xuống thư mục do ứng dụng kiểm soát. Chỉ chấp nhận HTTP 200 cho **file đầy đủ**; 206 Partial Content không được coi là thành công nếu ứng dụng chưa triển khai cơ chế ghép range.

```java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestTemplate;

@Component
public final class ReportDownloader {

    private static final long MAX_BYTES = 100L * 1024 * 1024;
    private final RestTemplate restTemplate;

    public ReportDownloader(RestTemplate largeTransferRestTemplate) {
        this.restTemplate = largeTransferRestTemplate;
    }

    public Path download(String reportId, Path directory) throws IOException {
        // directory phải được ứng dụng kiểm soát; không lấy thẳng
        // từ header Content-Disposition hoặc input chưa kiểm tra.
        Files.createDirectories(directory);

        // File tạm nằm cùng thư mục đích để thuận tiện chuyển thành file thật.
        Path temp = Files.createTempFile(directory, "report-", ".part");
        Path target = directory.resolve("report.bin"); // Ví dụ tên cố định.

        try {
            Long transferred = restTemplate.execute(
                    "/reports/{id}",
                    HttpMethod.GET,
                    request -> request.getHeaders().setAccept(
                            java.util.List.of(MediaType.APPLICATION_OCTET_STREAM)),
                    response -> {
                        // 4xx/5xx thường bị error handler ném trước extractor.
                        if (response.getStatusCode().value() != 200) {
                            throw new IOException(
                                    "Unexpected HTTP status: "
                                    + response.getStatusCode().value());
                        }

                        long advertised = response.getHeaders().getContentLength();
                        if (advertised > MAX_BYTES) {
                            throw new IOException("Declared body too large");
                        }

                        long bytes = 0;
                        byte[] buffer = new byte[64 * 1024];

                        try (InputStream in = response.getBody();
                             OutputStream out = Files.newOutputStream(
                                     temp, StandardOpenOption.WRITE,
                                     StandardOpenOption.TRUNCATE_EXISTING)) {
                            int n;
                            while ((n = in.read(buffer)) != -1) {
                                // Đếm byte thực nhận, không tin Content-Length.
                                if (n > MAX_BYTES - bytes) {
                                    throw new IOException("Response exceeds limit");
                                }
                                out.write(buffer, 0, n);
                                bytes += n;
                            }
                        }
                        return bytes;
                    },
                    reportId
            );

            if (transferred == null) {
                throw new IOException("No response body was extracted");
            }

            // Chỉ công bố file sau khi đọc đủ và đóng output.
            // File đích đã tồn tại cần chính sách tránh ghi đè/tranh chấp.
            Files.move(temp, target);
            return target;
        } finally {
            // Xóa file dở khi HTTP lỗi, timeout hoặc ghi file thất bại.
            Files.deleteIfExists(temp);
        }
    }
}
```

**Cách đọc ví dụ:** `execute()` trả về `Long` là số byte đã được ghi; thông tin này nhỏ dù response rất lớn. `InputStream` được đọc **trong extractor**, khi `ClientHttpResponse` còn mở. `Path` chính thức chỉ xuất hiện sau khi extractor hoàn tất thành công.

Với sản phẩm thật, `target = "report.bin"` là tên minh họa cho một luồng duy nhất. Hệ thống đa người dùng phải tạo tên đích duy nhất/phiên bản theo metadata tin cậy và định nghĩa chính sách khi file đích đã tồn tại. `Files.move` trong ví dụ không yêu cầu `ATOMIC_MOVE`; nếu cần phát hành file nguyên tử, hãy dùng cơ chế filesystem hỗ trợ, xử lý ngoại lệ và đảm bảo quy tắc không ghi đè.

**Điểm kiểm soát an toàn:**

1. **Kích thước:** kiểm tra `Content-Length` để từ chối sớm nếu có, nhưng luôn đếm **byte thực nhận**, vì header có thể thiếu, sai hoặc bị ảnh hưởng bởi mã hóa truyền tải.
2. **Bộ nhớ:** chỉ có buffer 64 KiB và metadata nhỏ; không tạo `byte[]` chứa toàn bộ response.
3. **Nội dung:** status 200 là điều kiện cần, chưa đủ để tin dữ liệu đúng định dạng. Có thể kiểm tra `Content-Type`, chữ ký file/magic number hoặc checksum được đối tác cung cấp và xác thực theo hợp đồng.
4. **Tệp tạm:** mọi đường lỗi đều đi qua `finally` để dọn. Không để `.part` bị ứng dụng khác hiểu là báo cáo hoàn chỉnh.
5. **Phân quyền:** đường dẫn tải xuống phải do server/application kiểm soát; không dùng nguyên tên từ `Content-Disposition` hay query người dùng để tránh path traversal.
6. **Đĩa:** streaming giảm heap nhưng không tự bảo vệ disk quota, inode hoặc số file tải đồng thời; cần hạn mức dung lượng, concurrency và cleanup định kỳ theo chính sách.
7. **Lỗi ở giữa body:** `InputStream.read()` có thể ném `IOException` sau khi server đã gửi headers 200; chỉ xem thành công khi đọc hết body, đóng output và chuyển file tạm thành đích thành công.

### 5.2. Tại sao không trả `InputStream` ra khỏi extractor?

Đoạn sau sai về vòng đời:

```java
InputStream stream = restTemplate.execute(
        "/reports/{id}",
        HttpMethod.GET,
        null,
        response -> response.getBody(),
        reportId
);

// Sai: execute đã kết thúc và response có thể đã đóng.
stream.transferTo(outputStream);
```

`RestTemplate` đóng `ClientHttpResponse` sau khi extractor trả kết quả. Stream gắn với response này có thể hết hiệu lực; việc đọc bên ngoài có thể thất bại, bị cắt ngắn hoặc không đúng với hợp đồng API.

**Cách đúng:** Đọc/ghi/parse hết dữ liệu **trong `ResponseExtractor`**, sau đó trả về checksum, bộ đếm hoặc vị trí file đã hoàn tất. Với luồng vô hạn như SSE hoặc pipeline cần backpressure end-to-end, cân nhắc `WebClient` và kiến trúc reactive phù hợp.

### 5.3. Tính checksum mà không giữ body trong RAM

Với ứng dụng cần kiểm tra tính toàn vẹn, khởi tạo `MessageDigest` trước extractor, cập nhật theo từng chunk và trả về chuỗi hash (ví dụ Java 17 `HexFormat`). Đừng tính checksum sau khi `getForObject(byte[].class)` vì khi đó toàn bộ body đã được nạp vào heap.

Nếu downstream cung cấp `ETag`, `Content-MD5` hoặc checksum tùy biến, cần hiểu rõ chuẩn/hợp đồng và xác thực độ tin cậy của metadata; không mặc định một header bất kỳ là bằng chứng không bị sửa đổi. `ETag` là bộ nhận diện phiên bản tài nguyên, **không phải lúc nào cũng là hash nội dung**.

## 6. Upload lớn: `RequestCallback` ghi file vào request body

Ở chiều ngược lại, thay vì đọc toàn bộ file bằng `Files.readAllBytes()` rồi POST, có thể để callback truyền dữ liệu từ file tới `ClientHttpRequest`.

### 6.1. Ví dụ upload file qua PUT

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestTemplate;

@Component
public final class PartnerFileUploader {

    private static final long MAX_UPLOAD_BYTES = 200L * 1024 * 1024;
    private final RestTemplate restTemplate;

    public PartnerFileUploader(RestTemplate largeTransferRestTemplate) {
        this.restTemplate = largeTransferRestTemplate;
    }

    public void upload(Path file, String accessToken) throws IOException {
        if (!Files.isRegularFile(file)) {
            throw new IOException("Upload source must be a regular file");
        }

        long size = Files.size(file);
        if (size > MAX_UPLOAD_BYTES) {
            throw new IOException("Upload exceeds configured size limit");
        }

        restTemplate.execute(
                "/uploads",
                HttpMethod.PUT,
                request -> {
                    request.getHeaders().setContentType(
                            MediaType.APPLICATION_OCTET_STREAM);
                    request.getHeaders().setContentLength(size);
                    request.getHeaders().setBearerAuth(accessToken);

                    // Files.copy(Path, OutputStream) đọc/ghi theo chunk.
                    // Không tự đóng request.getBody(); transport sở hữu stream này.
                    Files.copy(file, request.getBody());
                },
                response -> {
                    // DefaultResponseErrorHandler xử lý 4xx/5xx trước.
                    if (response.getStatusCode().value() != 201) {
                        throw new IOException(
                                "Unexpected upload status "
                                + response.getStatusCode().value());
                    }
                    return null;
                }
        );
    }
}
```

**Ý nghĩa của `RequestCallback`:** Hàm callback được Spring gọi để thiết lập header/body trước khi thực thi HTTP request. `Files.copy(file, request.getBody())` không chủ đích tạo mảng byte lớn; tuy nhiên **việc dữ liệu có thực sự được stream ra socket ngay hay vẫn được request factory buffer** phụ thuộc implementation/phiên bản. Không được khẳng định “0-copy” hay “không buffer” chỉ từ đoạn mã; phải kiểm thử heap và lưu lượng trên wire qua factory dùng thực tế.

Với Spring Framework 6.1+, `HttpComponentsClientHttpRequestFactory` có hành vi streaming request body phù hợp với transport Apache Classic; các phiên bản cũ có thay đổi về tùy chọn buffer. Khi cần streaming đáng tin cậy, xác minh bản Spring/Apache đang khóa và trường hợp **known Content-Length** lẫn **chunked**.

**Nếu không biết trước kích thước:** Bỏ `setContentLength(size)` và dùng cơ chế transfer/chunked do request factory hỗ trợ. Không tự đặt một kích thước ước đoán sai vì có thể gây request hỏng hoặc upstream chờ byte không bao giờ đến.

**Nếu file có thể thay đổi trong lúc upload:** `Files.size(file)` trước và `Files.copy(...)` sau có thể không còn khớp. Trong sản phẩm, khóa/snapshot/đặt file bất biến trong thời gian upload hoặc dùng cơ chế phát hiện nội dung đổi, đặc biệt với signed request và file lớn.

### 6.2. Vì sao upload cần chú ý retry hơn GET?

Một upload có thể thất bại khi client đang ghi request body, sau khi server đã nhận một phần, hoặc sau khi server **đã xử lý xong nhưng response bị mất**. Với POST tạo tác vụ, retry mù quáng có thể tạo hai bản ghi hoặc xử lý file hai lần.

- Chỉ retry khi hợp đồng endpoint cho phép, có thể phát lại body và còn thời gian.
- Với thao tác tạo mới, dùng **idempotency key được phía server hỗ trợ** và truy vấn đối soát khi cần.
- Tắt hoặc cấu hình rõ retry tự động của Apache/client phía dưới; không để Apache và tầng Spring/Resilience4j cùng nhân số lần thử ngoài dự kiến.
- Nếu callback đọc từ stream một lần (`InputStream` không seek được), request có thể **không phát lại được**. File bất biến có thể mở lại, nhưng việc retry vẫn phải đánh giá tác dụng phụ ở server.

Đừng ghi bearer token hay nội dung file vào log. Với redirect qua host khác, kiểm soát chặt xem Authorization có được gửi đi hay không.

## 7. `RequestCallback` và `ResponseExtractor` cũng hữu ích cho dữ liệu có cấu trúc

Không chỉ file nhị phân: response CSV/JSON Lines lớn có thể được xử lý từng bản ghi trong extractor, ngay khi bytes tới.

Ví dụ định hướng cho CSV:

```java
Long rows = restTemplate.execute(
        "/exports/{id}",
        HttpMethod.GET,
        request -> request.getHeaders().setAccept(
                java.util.List.of(MediaType.valueOf("text/csv"))),
        response -> {
            long processed = 0;
            try (var reader = new java.io.BufferedReader(
                    new java.io.InputStreamReader(
                            response.getBody(),
                            java.nio.charset.StandardCharsets.UTF_8))) {
                String line;
                while ((line = reader.readLine()) != null) {
                    // Parse và ghi từng bản ghi sang sink có giới hạn tài nguyên.
                    processed++;
                }
            }
            return processed;
        },
        exportId
);
```

**Đây chỉ là ví dụ mô hình, chưa phải parser CSV đúng chuẩn.** `String.split(",")` và `BufferedReader.readLine()` không xử lý đầy đủ các trường hợp CSV có dấu phẩy, dấu xuống dòng trong dấu ngoặc kép; `readLine()` cũng có thể tạo chuỗi rất lớn nếu server gửi một dòng không có newline. Trong sản phẩm hãy dùng streaming parser đúng chuẩn CSV/JSON và giới hạn bytes, số bản ghi, chiều dài bản ghi, tốc độ xử lý.

Nếu có ghi dữ liệu xuống database, nên dùng batch nhỏ với giao dịch/checkpoint cụ thể. Một response lỗi giữa chừng có thể đã khiến một phần bản ghi được xử lý; thiết kế checkpoint/idempotency hoặc cơ chế staging để tránh trộn dữ liệu chưa hoàn chỉnh vào kết quả cuối.

### 7.1. Trả về DTO nhỏ từ một response rất lớn

`ResponseExtractor<T>` không bắt buộc trả `Path`: có thể trả `long` số dòng, một checksum, số đối tượng hợp lệ hay metadata tổng hợp. Khi chỉ cần thống kê thay vì body đầy đủ, **không giữ toàn bộ danh sách trong bộ nhớ**; cập nhật accumulator trong lúc parse.

Tùy bài toán, có thể trả `ReportSummary` gồm số dòng, dung lượng, checksum và thời gian. Nếu caller cần từng bản ghi theo thời gian thực, cân nhắc kiến trúc stream/event bên ngoài `RestTemplate.execute` thay vì cố trả một `Stream<T>` gắn với response đã đóng.

## 8. Lỗi HTTP, lỗi mạng và trách nhiệm dọn tài nguyên

`execute()` có nhiều điểm thất bại, và loại lỗi quyết định có được retry hay không.

| Tình huống | Điểm phát hiện | Phản ứng thích hợp |
|---|---|---|
| HTTP 200 nhưng không đúng `Content-Type` | Extractor/validator | Từ chối file, xóa temp; không đưa vào pipeline parse sai định dạng. |
| HTTP 206 không yêu cầu Range | Extractor/validator | Không coi là file hoàn chỉnh; chỉ hỗ trợ ghép Range nếu đã thiết kế. |
| HTTP 404/429/503 | `ResponseErrorHandler` mặc định trước extractor | Ánh xạ status; đọc `Retry-After` nếu policy cho phép; cleanup temp. |
| DNS error, connect refused, TLS failure | Transport/`ResourceAccessException` | Giữ nguyên cause, phân loại lỗi; không tắt TLS verification. |
| Timeout đọc giữa response | Transport/stream read | Xóa file dở, ghi metric; retry chỉ khi an toàn và còn deadline. |
| Đĩa hết dung lượng hoặc không có quyền ghi | `OutputStream.write()` / file I/O | Dừng đọc, xóa file tạm nếu được, sửa hạ tầng; không retry HTTP mù quáng. |
| Response vượt hạn mức bytes | Bộ đếm trong extractor | Dừng, đóng stream, xóa temp; tránh để server gửi body vô hạn. |
| Upload bị ngắt sau khi server nhận | Upload transport | Không kết luận server chưa xử lý; áp dụng idempotency/đối soát. |
| Caller bị interrupt/cancel | Tầng điều phối/transport | Dừng nếu có thể, giữ tín hiệu hủy, không retry vô điều kiện. |

Ở tầng Spring, những lỗi HTTP do error handler báo thường là `RestClientResponseException` (có status/headers). Lỗi I/O thường được bọc thành `ResourceAccessException`, với nguyên nhân mạng/timeout/TLS nằm trong `cause`. Lỗi do chính extractor hoặc file system gây ra cũng cần phân biệt với lỗi remote; đừng gộp tất cả `IOException` thành “upstream trả 500”.

Một nhánh lỗi không được quên: **HTTP error handler mặc định có thể buffer error body**, khiến đường xử lý 503 bất ngờ tốn nhiều heap dù response 200 được streaming. Nếu upstream không đáng tin về kích thước body lỗi, áp dụng error handler có giới hạn đọc; chỉ thu thập status, headers được phép và một phần body đã redacted, không ghi body nguyên văn vào log.

### 8.1. Timeout không chỉ là connect và read timeout

Với file 200 MiB, server có thể gửi một chunk nhỏ mỗi vài giây. Mỗi thao tác đọc đều dưới socket read timeout nhưng toàn bộ download kéo dài rất lâu. Vì vậy:

1. Đặt connect, response/read timeout phù hợp.
2. Áp dụng **deadline end-to-end** từ lúc bắt đầu gọi đến khi ghi/xác minh file xong.
3. Theo dõi bytes đã chuyển, thời gian không có tiến triển và tổng thời gian xử lý.
4. Đặt quota/concurrency limit; không để hàng trăm file lớn chặn hết worker.
5. Khi deadline hết, đóng stream, hủy công việc theo hợp đồng transport, cleanup file tạm và ngừng retry.

`RestTemplate` là API blocking. `ExecutorService` hoặc virtual thread có thể thay đổi cách quản lý tài nguyên luồng, nhưng không biến `execute()` thành non-blocking hay tự áp dụng backpressure xuyên suốt.

### 8.2. Đóng response của Spring và đóng resource của ứng dụng

Spring đóng `ClientHttpResponse` sau khi extractor kết thúc; ứng dụng chịu trách nhiệm với `OutputStream`, file tạm, parser, background job hoặc database transaction mà nó tự tạo. Trả một `InputStream`/`Reader`/`Stream` gắn với response ra ngoài extractor sẽ vi phạm vòng đời.

Ở nhánh download thành công, close output **trước** khi publish file. Ở nhánh lỗi, xóa temp trong `finally`. Nếu hệ thống có nhiều process/worker và crash giữa chừng, bổ sung quy trình dọn `.part` theo tuổi và trạng thái giao dịch, tránh xóa file đang được một worker khác sử dụng.

## 9. Quan sát và kiểm thử thực tế

Đo lường download/upload lớn cần nhiều hơn latency của lời gọi tạo request.

| Tín hiệu | Vì sao cần |
|---|---|
| Bytes sent / received | Phân biệt file nhỏ, file lớn, body bị cắt; đo throughput. |
| Thời gian đến headers và thời gian đến byte cuối | Phân biệt server chậm phản hồi với download chậm. |
| p50/p95/p99 thời gian hoàn tất file | Đo SLO thật bao gồm đọc/ghi và xử lý body. |
| Số transfer đang chạy, pending trong pool | Phát hiện bão hòa thread/socket/connection pool. |
| HTTP status, connect timeout, read timeout, local I/O error | Phân biệt lỗi remote với lỗi ổ đĩa. |
| Số lần retry, bytes phát lại và deadline còn lại | Phát hiện retry storm và chi phí upload lại dữ liệu lớn. |
| Số file tạm chưa được dọn | Phát hiện lỗi cleanup sau exception/crash. |

Gắn tag theo upstream, HTTP method và **route template**, tránh gắn report ID/file name thực tế vào metrics để ngăn cardinality tăng cao. Log không chứa Authorization, cookie, payload hoặc đường dẫn nhạy cảm; checksum nếu dùng làm metadata cũng phải đánh giá tính nhạy cảm của dữ liệu.

### 9.1. Mock và HTTP network test kiểm chứng các điều khác nhau

`MockRestServiceServer` phù hợp để test URI/header, trạng thái và error handler ở tầng Spring. Nhưng mock có thể thay `ClientHttpRequestFactory`, nên **không chứng minh request upload thực sự streaming, pool hoạt động hay timeout socket đúng**.

Dùng WireMock, MockWebServer hoặc `com.sun.net.httpserver.HttpServer` ở localhost với request factory thật để kiểm thử body lớn, partial response và mạng chậm.

| Trường hợp kiểm thử | Kỳ vọng |
|---|---|
| Tải 1 MiB, 100 MiB và 101 MiB khi giới hạn là 100 MiB | Hai file đầu hoàn tất; file vượt hạn mức bị từ chối và temp bị xóa. |
| Thiếu `Content-Length`, dùng chunked transfer | Giới hạn được thực thi bằng **byte thực nhận**. |
| HTTP 404/503 có body lỗi rất lớn | Không công bố file; kiểm tra error handler không giữ body lỗi vô hạn. |
| HTTP 206 hoặc 204 cho endpoint yêu cầu file đầy đủ | Bị từ chối theo hợp đồng, không publish file rỗng/partial. |
| Server gửi headers rồi ngắt ở giữa response body | Không có file đích mới; `.part` được dọn; lỗi được ghi nhận. |
| Server gửi 1 KiB mỗi vài giây trong thời gian dài | Read timeout và deadline tổng được kiểm chứng riêng. |
| Upload file lớn qua request factory thật | Đo heap, kích thước request, Content-Length/chunked và khả năng phát lại body. |
| Upload hoàn tất phía server nhưng response bị mất | Không tạo bản ghi/tác vụ hai lần nếu thiếu idempotency. |
| 20 download đồng thời tới một route giới hạn pool 10 | Thấy connection pending/lease timeout; không dùng vô hạn thread/socket. |
| Hết dung lượng ghi, file không có quyền, rename thất bại | Cleanup hoạt động và không báo download thành công. |
| Shutdown/cancel khi còn transfer | Đóng/hủy theo chính sách, không còn stream/socket/file tạm bị bỏ quên. |

### 9.2. So sánh bộ nhớ bằng dữ liệu

Dựng một server local trả 200 MiB và gọi thử:

```java
// Cách 1: nạp toàn bộ body vào heap.
byte[] data = restTemplate.getForObject("/large", byte[].class);

// Cách 2: dùng execute() + ResponseExtractor đọc từng chunk
// và ghi vào OutputStream theo mẫu tại mục 5.
```

Đo peak heap, GC pause, thời gian đến byte cuối, throughput, số kết nối đang hoạt động. Cả hai cách đều có thể hoàn thành cùng một file, nhưng cách thứ hai giữ **bộ nhớ làm việc nhỏ** hơn khi transport thực sự không buffer toàn bộ body. Không kết luận chỉ dựa trên `Content-Length` hoặc một phép benchmark localhost không có tải.

## 10. Khi nào `execute` là lựa chọn phù hợp?

| Nhu cầu | API đáng cân nhắc |
|---|---|
| JSON nhỏ, DTO cố định | `getForObject`, `getForEntity` hoặc `exchange` với converter. |
| Download file lớn, cần kiểm soát temp/quota | `execute` + `ResponseExtractor` đọc stream và ghi file. |
| Upload file lớn | `execute` + `RequestCallback` hoặc truyền `Resource` qua converter có transport streaming đã kiểm chứng. |
| Parse CSV/NDJSON lớn theo từng bản ghi | `execute` + parser streaming có giới hạn. |
| Lấy metadata sau khi kiểm tra status/headers | `execute` + extractor trả kết quả nhỏ. |
| Luồng event dài, nhiều subscriber, backpressure end-to-end | Cân nhắc `WebClient`/reactive pipeline thay vì ép `RestTemplate` trả stream ngoài vòng đời. |

Spring `RestClient` (Spring Framework 6.1+) là facade đồng bộ hiện đại; nó cũng có cơ chế truy cập response ở mức thấp nhưng API và hợp đồng lifecycle khác. Spring `WebClient` dùng mô hình reactive và `ClientHttpConnector` riêng. Mục tiêu bài này là dùng `RestTemplate.execute` hiệu quả trong hệ thống đang chọn client blocking.

## 11. Bài thực hành tổng hợp

**Bối cảnh:** Một dịch vụ quản lý tài liệu cần tích hợp hai endpoint đối tác:

- `GET /export/{id}` trả ZIP từ 10 MiB đến 500 MiB; đôi khi trả 503/429 hoặc bị cắt giữa chừng.
- `PUT /import` nhận một file CSV lớn, phải gắn token, bên server xử lý bất đồng bộ và có thể mất response sau khi đã nhận file.

**Yêu cầu:** Mỗi request download giới hạn tối đa 500 MiB, tối đa 5 download đồng thời, không để file dở thành kết quả hợp lệ, không log dữ liệu nhạy cảm, deadline tổng 90 giây và retry chỉ khi an toàn.

Thực hiện:

1. Tạo `RestTemplate` bean từ `RestTemplateBuilder` được Boot cung cấp, gắn request factory Apache 5 với pool và timeout được cấu hình theo upstream.
2. Viết `download(id, outputDirectory)` dùng `execute()` và `ResponseExtractor`, kiểm tra status, dung lượng và checksum, ghi file `.part` trước khi chuyển sang tên chính thức.
3. Viết `upload(file, token)` dùng `RequestCallback`, truyền file theo chunk, quản lý chính sách `Content-Length`, giới hạn kích thước và xử lý trạng thái 201/202.
4. Kiểm thử 503 có `Retry-After`, body lỗi lớn, 206 unexpected, response body bị ngắt, tốc độ mạng rất chậm và đĩa hết dung lượng.
5. Đo bytes, latency đến headers và đến byte cuối, số transfer hoạt động, pool pending và số file tạm còn lại.
6. Định nghĩa một retry budget duy nhất: GET có thể retry có giới hạn nếu còn deadline; upload có tác dụng phụ chỉ retry khi upstream hỗ trợ idempotency/reconciliation và body phát lại được.
7. Chứng minh một client bị shutdown/hủy giữa chừng không để kết nối hoặc file tạm tồn tại vô thời hạn.

**Tiêu chí đạt:** Không tải toàn bộ body vào heap, không trả stream ra ngoài `execute`, dọn temp trên mọi nhánh lỗi, phân biệt HTTP status và I/O, có deadline/size/concurrency limit và kiểm thử qua HTTP thật.

## 12. Các sai lầm thường gặp và ghi nhớ

- **Trả `response.getBody()` từ extractor:** Response đã hết vòng đời khi `execute` trả về; phải đọc body trong extractor.
- **Dùng `byte[].class` cho file hàng trăm MiB:** Tăng peak heap và nguy cơ OutOfMemoryError.
- **Tin hoàn toàn `Content-Length`:** Header có thể không có hoặc không phản ánh số byte thật nhận; luôn đếm byte.
- **Cho rằng HTTP 200 nghĩa tải xong:** Headers đến trước; lỗi có thể xảy ra sau khi đã ghi một phần tệp.
- **Đặt tên file chính thức ngay khi bắt đầu tải:** File partial có thể bị sử dụng như kết quả thành công; dùng file tạm.
- **Bỏ qua response status/error handler:** Mặc định 4xx/5xx được xử lý trước extractor, có thể buffer body lỗi; cần kiểm soát cả đường thất bại.
- **Khẳng định RequestCallback luôn streaming tới socket:** Transport có thể buffer request; phải kiểm chứng request factory và phiên bản.
- **Xem read timeout là deadline tổng:** Dữ liệu gửi/nhận chậm từng chunk hoặc nhiều attempt vẫn có thể kéo dài.
- **Retry upload có tác dụng phụ mù quáng:** Mất response không có nghĩa server chưa xử lý file.
- **Không giới hạn concurrency/disk:** Streaming giảm heap nhưng không bảo vệ thread, socket, disk và downstream.
- **Dùng mock Spring để kết luận pool/TLS đã đúng:** Phải có test qua network transport thật.

**Ghi nhớ:** `RestTemplate.execute()` trao quyền xử lý HTTP ở tầng thấp hơn. `RequestCallback` chuẩn bị và **ghi request body**, `ResponseExtractor<T>` đọc và xử lý **response body khi kết nối còn mở**, còn `RestTemplate` chịu trách nhiệm kết thúc vòng đời response. Độ tin cậy đến từ việc giới hạn tài nguyên, phát hành file sau khi hoàn tất, phân loại lỗi, tránh retry trùng và kiểm thử mạng bất thường.

**Câu hỏi tự kiểm tra:** Vì sao không nên trả `InputStream` từ `ResponseExtractor`? Khi upstream trả 503 với error body hàng trăm MiB, `DefaultResponseErrorHandler` có thể gây vấn đề gì? Vì sao `RequestCallback` ghi file theo chunk chưa đủ chứng minh transport không buffer? Deadline 90 giây cần tính tới những giai đoạn nào?
