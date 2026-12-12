# Multipart upload, download và streaming response

## Mục tiêu học tập

Trong kiểm thử tích hợp Spring MVC, một API xử lý tệp phải được kiểm tra từ hợp đồng HTTP qua controller, service đến nơi lưu trữ thực sự. Chỉ xác nhận controller trả mã 200/201 là chưa đủ: nội dung nhị phân có thể bị thay đổi, tên tệp có thể gây lỗi bảo mật, dữ liệu trong database có thể không đồng bộ với tệp, hoặc luồng tải xuống có thể thất bại sau khi phản hồi đã bắt đầu.

Sau bài học, bạn có thể:

- Phân biệt request `multipart/form-data`, phản hồi download dạng `Resource` và phản hồi streaming bằng `StreamingResponseBody`.
- Dùng JUnit 5, Spring TestContext và `MockMvc` để kiểm tra upload → lưu trữ → download, bao gồm byte, header, status và lỗi đầu vào.
- Kiểm tra `StreamingResponseBody` qua chu trình xử lý bất đồng bộ `asyncStarted()` và `asyncDispatch()`.
- Chọn đúng tầng kiểm thử: `@WebMvcTest`, `@SpringBootTest + @AutoConfigureMockMvc` hoặc `@SpringBootTest(webEnvironment = RANDOM_PORT)`.
- Thiết kế fixture, cô lập file/database và xử lý ranh giới transaction để bộ integration test ổn định trong CI.

Bối cảnh của module **kiểm thử tích hợp** là xác minh tương tác thật giữa API, service, database, messaging và hệ thống phụ thuộc. Các ví dụ ở đây tập trung vào HTTP và Spring MVC; khi ứng dụng có database, object storage hoặc event broker, cần nối các thành phần đó vào môi trường test thay vì mock hết ở service.

## 1. Hợp đồng HTTP cần kiểm thử

Giả sử ứng dụng quản lý tệp cung cấp ba endpoint:

| Luồng | Request | Phản hồi thành công | Điều cần xác minh |
| --- | --- | --- | --- |
| Upload | `POST /api/files`, `Content-Type: multipart/form-data`, part `file` | `201 Created`, JSON chứa `id`, header `Location` | Part được bind đúng, byte được lưu, metadata nhất quán, URI trỏ tới tài nguyên vừa tạo |
| Download | `GET /api/files/{id}/download` | `200 OK`, `Content-Disposition: attachment`, body nhị phân | Đúng byte, tên tải xuống an toàn, media type và content length theo hợp đồng |
| Streaming | `GET /api/files/{id}/stream` | `200 OK`, body được ghi qua output stream | Luồng hoàn tất, không mất/thừa byte, xử lý async và đóng nguồn dữ liệu |

Một request multipart hợp lệ có dạng khái niệm:

~~~http
POST /api/files HTTP/1.1
Content-Type: multipart/form-data; boundary=----test-boundary

------test-boundary
Content-Disposition: form-data; name="file"; filename="report.txt"
Content-Type: text/plain

Noi dung tep
------test-boundary--
~~~

`boundary` ngăn cách các part; mỗi part có thể có header và nội dung riêng. Trong ứng dụng thực, hãy để HTTP client tạo boundary hợp lệ. Không tự ghép body multipart bằng chuỗi khi không cần kiểm thử parser ở tầng HTTP thực.

Bên cạnh luồng thành công, hợp đồng phải xác định những trường hợp lỗi: thiếu part, file rỗng, file quá lớn, loại nội dung không được phép, id không tồn tại, quyền truy cập không hợp lệ, storage không sẵn sàng và client đóng kết nối giữa chừng. Mã lỗi cụ thể phụ thuộc thiết kế API; ví dụ dưới đây quy ước thiếu/rỗng file là `400`, không tìm thấy là `404` và vượt hạn mức là `413`.

### Dòng dữ liệu xuyên các thành phần

~~~mermaid
sequenceDiagram
    participant C as HTTP client
    participant M as Spring MVC
    participant S as File service
    participant D as Metadata database
    participant F as File/Object storage
    C->>M: POST multipart file
    M->>S: MultipartFile + metadata
    S->>F: Ghi byte
    S->>D: Lưu id, kích thước, tên an toàn
    S-->>M: id
    M-->>C: 201 + Location
    C->>M: GET /{id}/download
    M->>S: Tra metadata
    S->>D: Tìm id
    S-->>M: File metadata
    M->>F: Đọc nội dung
    F-->>M: Byte/InputStream
    M-->>C: 200 + headers + body
~~~

Khi storage và database là hai tài nguyên độc lập, transaction database không tự rollback một file đã ghi. Test cần phát hiện tình huống metadata đã lưu nhưng file thiếu, hoặc file còn lại sau khi lưu metadata thất bại. Nếu hệ thống phát sự kiện sau upload, kiểm tra event sau commit và khả năng xử lý lặp theo hợp đồng của ứng dụng.

## 2. Ba cách xử lý tệp trong Spring MVC

### 2.1. Upload với `MultipartFile`

Trong Spring MVC, `@RequestPart("file") MultipartFile` bind một part có tên `file`; `@RequestParam("file") MultipartFile` cũng thường dùng cho file part. `MultipartFile` cho phép đọc `getInputStream()`, `getBytes()`, `getSize()`, `getOriginalFilename()` và `getContentType()`.

Các điểm cần chú ý:

- `getOriginalFilename()` và `getContentType()` là dữ liệu client gửi lên, không phải bằng chứng đáng tin cậy về tên hoặc định dạng thật. Tên phải được chuẩn hóa trước khi dùng cho đường dẫn/`Content-Disposition`; định dạng nên được xác minh nếu nghiệp vụ yêu cầu.
- Với tệp lớn, ưu tiên xử lý qua stream thay vì `getBytes()` để không nạp toàn bộ nội dung vào heap ứng dụng.
- Hai cấu hình `spring.servlet.multipart.max-file-size` và `spring.servlet.multipart.max-request-size` kiểm soát giới hạn upload trên môi trường servlet được cấu hình tương ứng.
- Multipart form có thể chứa thêm các part metadata hoặc text field. Test phải phân biệt rõ tên part, content type của từng part và cách Spring bind chúng.

### 2.2. Download với `Resource`

`ResponseEntity<Resource>` phù hợp để tải xuống file đã có. Các implementation phổ biến gồm `FileSystemResource`, `ByteArrayResource` và `InputStreamResource`. Khi file nằm trên đĩa, `FileSystemResource` cho phép message converter đọc dữ liệu từ file mà controller không cần gom toàn bộ thành `byte[]`.

Header cần cân nhắc:

| Header | Vai trò | Ghi chú kiểm thử |
| --- | --- | --- |
| `Content-Type` | Loại nội dung trả về | Với file nhị phân không xác định, thường dùng `application/octet-stream` |
| `Content-Disposition` | Yêu cầu trình duyệt tải xuống, kèm filename | Kiểm tra `attachment` và tên tải xuống đã chuẩn hóa; chú ý tên Unicode |
| `Content-Length` | Kích thước body khi biết trước | So sánh với kích thước fixture, không suy diễn khi stream không biết độ dài |
| `ETag` / `Last-Modified` | Conditional download nếu API hỗ trợ | Chỉ kiểm tra `304 Not Modified` khi đã có hợp đồng cache |
| `Accept-Ranges` / `Content-Range` | Partial download nếu API hỗ trợ | Không mặc định mọi streaming endpoint đều hỗ trợ `206 Partial Content` |

### 2.3. Streaming với `StreamingResponseBody`

`StreamingResponseBody` cho phép ứng dụng ghi trực tiếp vào `OutputStream` phản hồi, thông thường được Spring MVC xử lý theo cơ chế bất đồng bộ của Servlet. Nó phù hợp khi nguồn dữ liệu lớn hoặc được đọc dần từ file/object storage.

Streaming có những giới hạn quan trọng:

- Việc gọi `flush()` không bảo đảm mỗi lần ghi tương ứng một gói TCP, một chunk HTTP hoặc một lần client nhận dữ liệu; servlet container và proxy có thể buffer.
- `Transfer-Encoding: chunked` không phải header bắt buộc trên mọi giao thức. HTTP/2 không dùng cách đánh dấu chunked của HTTP/1.1.
- Với stream đã bắt đầu gửi body, nhiều lỗi xảy ra sau khi response được commit không thể đổi thành một JSON lỗi với status mới.
- Việc stream chạy trên executor khác khiến transaction/request context có thể khác luồng controller ban đầu. Nên tìm metadata và xác thực quyền trước khi gửi response; mở/đóng stream trong callback.
- Với tải đồng thời lớn, cần quản lý thread pool, timeout, giới hạn kết nối và tài nguyên mở. Đối với server-sent events, cân nhắc `SseEmitter`/`ResponseBodyEmitter`; với WebFlux, mô hình phản hồi và kiểm thử khác.

## 3. Ví dụ controller làm chuẩn cho các bài test

Đoạn sau minh họa hợp đồng endpoint. `FileStore` là adapter storage của ứng dụng; trong integration test, implementation thật của adapter phải được nối với thư mục tạm, database test hoặc dịch vụ container test. `require` được quy ước ném `ResponseStatusException(404)` khi id không tồn tại. `safeName` phải được tạo bởi service từ tên file đã kiểm tra, không được dùng đường dẫn do client cung cấp.

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.UUID;

import org.springframework.core.io.FileSystemResource;
import org.springframework.core.io.Resource;
import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestPart;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.web.servlet.mvc.method.annotation.StreamingResponseBody;

record StoredFile(UUID id, String safeName, long size, Path path) {}

interface FileStore {
    StoredFile save(MultipartFile file) throws IOException;
    StoredFile require(UUID id);
    InputStream open(UUID id) throws IOException;
}

@RestController
@RequestMapping("/api/files")
class FileController {
    private final FileStore store;

    FileController(FileStore store) {
        this.store = store;
    }

    record UploadResult(UUID id, long size) {}

    @PostMapping(consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    ResponseEntity<UploadResult> upload(
            @RequestPart("file") MultipartFile file) throws IOException {
        if (file.isEmpty()) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "file is empty");
        }

        StoredFile saved = store.save(file);
        URI location = URI.create(
                "/api/files/" + saved.id() + "/download");

        return ResponseEntity.created(location)
                .body(new UploadResult(saved.id(), saved.size()));
    }

    @GetMapping("/{id}/download")
    ResponseEntity<Resource> download(@PathVariable UUID id) {
        StoredFile saved = store.require(id);

        return ResponseEntity.ok()
                .contentType(MediaType.APPLICATION_OCTET_STREAM)
                .contentLength(saved.size())
                .header(
                    HttpHeaders.CONTENT_DISPOSITION,
                    ContentDisposition.attachment()
                        .filename(saved.safeName(), StandardCharsets.UTF_8)
                        .build()
                        .toString())
                .body(new FileSystemResource(saved.path()));
    }

    @GetMapping("/{id}/stream")
    ResponseEntity<StreamingResponseBody> stream(@PathVariable UUID id) {
        store.require(id); // xác nhận id/quyền trước khi gửi body

        StreamingResponseBody body = output -> {
            try (InputStream input = store.open(id)) {
                input.transferTo(output);
                output.flush();
            }
        };

        return ResponseEntity.ok()
                .contentType(MediaType.APPLICATION_OCTET_STREAM)
                .body(body);
    }
}
~~~

Đây là mã minh họa ở tầng controller và interface, chưa phải ứng dụng chạy độc lập: ứng dụng cần implementation `FileStore`, cấu hình bảo mật, giới hạn upload và xử lý lỗi của riêng mình. Controller dùng `FileSystemResource` để download từ ổ đĩa; nếu lưu trên S3 hoặc nguồn khác, adapter có thể trả một `Resource` thích hợp hoặc stream qua `StreamingResponseBody`. Không đặt đường dẫn file do user truyền trực tiếp vào `FileSystemResource`.

## 4. Kiểm thử tích hợp với JUnit 5 và MockMvc

### 4.1. Chọn mức độ test

| Cấu hình | Những gì được chạy | Giới hạn cần nhớ |
| --- | --- | --- |
| `@WebMvcTest(FileController.class)` | MVC slice: routing, validation, serialization, advice, filter liên quan | Thường mock service/repository; không chứng minh DB và storage thật |
| `@SpringBootTest + @AutoConfigureMockMvc` | ApplicationContext đầy đủ, controller/service/adapter thật nếu được cấu hình | Không mở HTTP socket thực; multipart được MockMvc dựng sẵn, không kiểm tra đầy đủ parser/container |
| `@SpringBootTest(webEnvironment = RANDOM_PORT)` | Embedded web server, request HTTP thực, MVC, các bean ứng dụng | Chậm hơn; test client cần gọi port ngẫu nhiên và cô lập dữ liệu |

Với mục tiêu của module integration testing, dùng `@SpringBootTest` để chạy toàn bộ luồng ứng dụng. `MockMvc` hiệu quả cho routing, binding, response bytes, download và async dispatch; bổ sung test qua HTTP thực cho multipart size limit, socket behavior và stream end-to-end.

### 4.2. Upload → download: so sánh byte chính xác

Ví dụ test dưới đây giả định `FileStore` thật được cấu hình dùng nơi lưu trữ cô lập. Các dependency test thường dùng: `spring-boot-starter-test` (JUnit 5, MockMvc, AssertJ, Jackson, Hamcrest). Import Spring Security Test và thêm CSRF/authentication nếu ứng dụng bật chính sách bảo mật tương ứng.

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.multipart;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import java.nio.charset.StandardCharsets;
import java.util.UUID;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.mock.web.MockMultipartFile;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

@SpringBootTest
@AutoConfigureMockMvc
class FileMvcIntegrationTest {
    @Autowired MockMvc mvc;
    @Autowired ObjectMapper objectMapper;

    @Test
    void uploadAndDownload_preserveExactBytesAndHeaders() throws Exception {
        byte[] expected = "Nội dung UTF-8\nDòng 2\0"
                .getBytes(StandardCharsets.UTF_8);
        MockMultipartFile part = new MockMultipartFile(
                "file", "báo-cáo.txt", "text/plain", expected);

        MvcResult created = mvc.perform(multipart("/api/files").file(part))
                .andExpect(status().isCreated())
                .andExpect(header().exists(HttpHeaders.LOCATION))
                .andExpect(jsonPath("$.id").isNotEmpty())
                .andExpect(jsonPath("$.size").value(expected.length))
                .andReturn();

        String id = objectMapper.readTree(
                created.getResponse().getContentAsByteArray())
                .path("id").asText();
        String location = created.getResponse()
                .getHeader(HttpHeaders.LOCATION);

        assertThat(UUID.fromString(id)).isNotNull();
        assertThat(location).isEqualTo(
                "/api/files/" + id + "/download");

        mvc.perform(get(location))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(
                        "application/octet-stream"))
                .andExpect(header().string(
                        HttpHeaders.CONTENT_DISPOSITION,
                        containsString("attachment")))
                .andExpect(header().longValue(
                        HttpHeaders.CONTENT_LENGTH, expected.length))
                .andExpect(content().bytes(expected));
    }

    @Test
    void missingFilePart_returns400() throws Exception {
        mvc.perform(multipart("/api/files"))
                .andExpect(status().isBadRequest());
    }

    @Test
    void emptyFile_returns400() throws Exception {
        MockMultipartFile part = new MockMultipartFile(
                "file", "empty.txt", "text/plain", new byte[0]);

        mvc.perform(multipart("/api/files").file(part))
                .andExpect(status().isBadRequest());
    }

    @Test
    void unknownFileId_returns404() throws Exception {
        mvc.perform(get("/api/files/{id}/download",
                    UUID.randomUUID()))
                .andExpect(status().isNotFound());
    }
}
~~~

Ở test trên, `MockMultipartFile` tạo part đúng tên `file`; tên part khác như `attachment` sẽ không bind vào `@RequestPart("file")`. Phần round-trip so sánh byte gốc và byte tải về, bắt được lỗi encoding, mất byte cuối, thêm byte rác hoặc đọc sai file. `Content-Disposition` nên được kiểm tra kỹ hơn bằng cách parse tham số filename khi bài toán yêu cầu tên Unicode; đừng chỉ so sánh nguyên chuỗi header vì cách mã hóa ký tự có thể khác.

Các lệnh assert chỉ xác nhận giao diện HTTP và byte đọc lại. Với ứng dụng có database, nên bổ sung truy vấn repository thật để kiểm tra `id`, độ dài, owner, checksum, trạng thái upload và đường dẫn/object key. Với hệ thống có event broker, cần xác minh đúng event và correlation id sau khi upload thành công. Không thay repository và storage bằng mock nếu mục tiêu là integration xuyên thành phần.

### 4.3. Kiểm tra StreamingResponseBody bất đồng bộ

Với `MockMvc`, không chỉ assert status ngay trên request đầu. Lần đầu Spring MVC có thể trả control ở trạng thái request đang xử lý bất đồng bộ; sau đó test phải `asyncDispatch` để kiểm tra phản hồi hoàn chỉnh.

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.asyncDispatch;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.multipart;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import java.nio.charset.StandardCharsets;

import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockMultipartFile;
import org.springframework.test.web.servlet.MvcResult;

@Test
void streaming_returnsAllBytesAfterAsyncDispatch() throws Exception {
    byte[] expected = "streaming payload\n"
            .getBytes(StandardCharsets.UTF_8);

    MvcResult created = mvc.perform(multipart("/api/files")
            .file(new MockMultipartFile(
                    "file", "stream.txt", "text/plain", expected)))
            .andExpect(status().isCreated())
            .andReturn();

    String id = objectMapper.readTree(
            created.getResponse().getContentAsByteArray())
            .path("id").asText();

    MvcResult pending = mvc.perform(
                    get("/api/files/{id}/stream", id))
            .andExpect(request().asyncStarted())
            .andReturn();

    mvc.perform(asyncDispatch(pending))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(
                    "application/octet-stream"))
            .andExpect(content().bytes(expected));
}
~~~

Đoạn test này là **một method thêm vào lớp `FileMvcIntegrationTest` ở trên**; các biến `mvc` và `objectMapper` là field đã khai báo trong lớp, còn import dùng chung được hợp nhất ở file Java thực tế.

Kiểm tra `asyncStarted()` xác nhận Spring dùng cơ chế async. `asyncDispatch(pending)` cho phép assert status/body sau khi callback hoàn tất. `MockMvc` thu thập body vào bộ nhớ để assert; do đó test này **không** chứng minh streaming ở tầng TCP, độ trễ byte đầu tiên hoặc backpressure với client chậm.

## 5. Kiểm thử qua HTTP thực với RANDOM_PORT

Các bài toán sau cần embedded server và client HTTP thật:

1. Parser xử lý boundary, phần header multipart, max-file-size và max-request-size.
2. Hành vi container khi upload bị ngắt, request sai định dạng hoặc payload vượt giới hạn.
3. Stream được client đọc bằng `InputStream`, không gom toàn bộ download vào byte array trong client test.
4. Timeout, disconnect và giới hạn tài nguyên khi có nhiều request chạy đồng thời, nếu đó là yêu cầu của hệ thống.

Ví dụ kiểm tra download bằng stream qua `java.net.http.HttpClient`:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.security.MessageDigest;

import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class StreamOverHttpIntegrationTest {
    @LocalServerPort int port;

    @Test
    void clientReadsStreamWithBoundedBuffer() throws Exception {
        // Seed trước một file trong storage test, nhận id và checksum thật.
        // Có thể seed qua POST multipart HTTP hoặc fixture service.
        String id = seedFileAndReturnId();
        byte[] expectedSha256 = seededFileSha256();

        HttpRequest request = HttpRequest.newBuilder(
                URI.create("http://localhost:" + port
                        + "/api/files/" + id + "/stream"))
                .GET()
                .build();

        HttpClient client = HttpClient.newHttpClient();
        HttpResponse<InputStream> response = client.send(
                request, HttpResponse.BodyHandlers.ofInputStream());

        assertThat(response.statusCode()).isEqualTo(200);

        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        long count = 0;
        try (InputStream body = response.body()) {
            byte[] buffer = new byte[8192];
            int n;
            while ((n = body.read(buffer)) != -1) {
                digest.update(buffer, 0, n);
                count += n;
            }
        }

        assertThat(count).isEqualTo(seededFileSize());
        assertThat(digest.digest()).containsExactly(expectedSha256);
    }

    // seedFileAndReturnId(), seededFileSha256(), seededFileSize():
    // helper của fixture ứng dụng, phải trả dữ liệu của cùng một file.
}
~~~

Ba helper cuối là **điểm tích hợp cần triển khai** trong project, không phải API có sẵn của Spring. Trong test thực tế, hãy dùng một fixture thống nhất chứa `id`, `size` và `sha256` thay vì tạo ngẫu nhiên ba giá trị độc lập. `BodyHandlers.ofInputStream()` giúp test đọc phản hồi theo khối nhỏ, nhưng vẫn không tự chứng minh server đã flush từng khối theo thời gian thực.

### Kiểm thử giới hạn upload

Cấu hình ví dụ cho test profile:

~~~yaml
spring:
  servlet:
    multipart:
      max-file-size: 1MB
      max-request-size: 2MB
~~~

Gửi một file vượt 1 MB qua HTTP client thật tới `POST /api/files`. Nếu API quy ước `413 Payload Too Large`, cấu hình xử lý `MaxUploadSizeExceededException` (và các trường hợp container chặn request) sao cho trả `413` nhất quán. Sau lỗi, khẳng định không có metadata hoàn thành, không còn tệp mồ côi và không phát event “upload thành công”.

Không dùng riêng `MockMultipartFile` để khẳng định giới hạn servlet đã hoạt động: `MockMvcRequestBuilders.multipart` dựng sẵn multipart request, không đi qua toàn bộ bước parse body multipart từ socket của embedded server.

## 6. Test dữ liệu lỗi và biên bảo mật

Một tập case thực tiễn nên bao gồm:

| Case | Kỳ vọng | Điểm quan sát |
| --- | --- | --- |
| Thiếu part `file` | `400` | Không lưu bản ghi/file |
| Part tên sai hoặc file 0 byte | Theo contract, ví dụ `400` | Validation ở controller/service |
| File vượt dung lượng | Theo contract, ví dụ `413` | Kiểm qua real HTTP, không chỉ MockMvc |
| Media type không được hỗ trợ | `415` hoặc `400` theo contract | Kiểm loại nội dung được phép và kiểm tra nội dung thực nếu cần |
| `../secret.txt`, tên có dấu gạch chéo ngược hoặc Unicode | Tên được chuẩn hóa hoặc từ chối | Không cho path traversal; header download không chèn ký tự điều khiển |
| Id ngẫu nhiên/đã xóa | `404` | Không rò rỉ thông tin file khác |
| Không đăng nhập/khác owner | `401`/`403` theo cấu hình | Không lộ byte hay metadata |
| Storage ghi thất bại giữa chừng | Error được kiểm soát | Database/file/event vẫn nhất quán |
| Stream lỗi sau khi đã gửi dữ liệu | Kết nối kết thúc/lỗi được ghi nhận | Không giả định có thể trả lại JSON `500` sau response commit |
| Nhiều upload cùng filename | Mỗi file có ID/object key riêng | Không ghi đè ngẫu nhiên hoặc phụ thuộc thứ tự test |

Đối với metadata JSON và file trong cùng multipart request, dùng `MockPart` hoặc tạo request thực với part `Content-Type: application/json`; kiểm tra cả cách Spring parse sai JSON, thiếu field và validation. Với security, `spring-security-test` cho phép `@WithMockUser` hoặc `SecurityMockMvcRequestPostProcessors.csrf()` trong MockMvc, nhưng để kiểm JWT/session/cookie qua network cần test HTTP thật.

Nếu controller hỗ trợ `Range: bytes=...`, hãy test đầy đủ `206`, `Content-Range`, payload đúng đoạn và `416` cho range không hợp lệ. Không đòi `206` nếu endpoint mới chỉ stream tuần tự mà chưa công bố hỗ trợ range. Tương tự, `ETag`/`If-None-Match` chỉ có ý nghĩa khi hệ thống triển khai conditional GET.

## 7. Fixture, transaction và cô lập dữ liệu

### File fixture đáng tin cậy

- Dùng mảng byte cố định hoặc binary fixture có checksum SHA-256 rõ ràng. Có thể thêm file chứa byte `0x00`, ký tự UTF-8, CRLF và file vài MB để phát hiện lỗi khi đọc/ghi.
- Mỗi test dùng ID và tên file độc lập; không phụ thuộc thứ tự chạy hoặc dữ liệu sinh từ test khác.
- Lưu file vào thư mục tạm riêng (ví dụ `@TempDir` và cấu hình property storage root), rồi dọn cả file/metadata sau test.
- Không gọi dịch vụ S3 hoặc broker dùng chung của môi trường phát triển; dùng LocalStack/MinIO, Testcontainers hoặc dịch vụ test cô lập khi cần xác minh adapter thật.

Ví dụ cấp property storage root từ fixture, với một thư mục riêng cho test class:

~~~java
import java.nio.file.Path;
import org.junit.jupiter.api.io.TempDir;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

class StorageTestFixture {
    @TempDir
    static Path testRoot;

    @DynamicPropertySource
    static void storageProperties(DynamicPropertyRegistry registry) {
        registry.add("app.files.root", () -> testRoot.toString());
    }
}
~~~

Áp dụng các annotation/field này **ngay trên lớp `@SpringBootTest` cần cấu hình** (hoặc lớp cha có cấu trúc phù hợp). `app.files.root` là property minh họa của adapter; đổi thành key cấu hình thật. Nếu dùng chung ApplicationContext cache giữa nhiều lớp, cần thiết kế key/fixture sao cho không vô tình sử dụng thư mục đã bị xóa. Với test chạy song song, ưu tiên namespace storage riêng theo test và teardown rõ ràng.

### Database và Testcontainers

Nếu metadata được lưu bằng JPA, chạy PostgreSQL/MySQL thật bằng Testcontainers để kiểm constraint, transaction và query thực. Ví dụ với Spring Boot hỗ trợ `@ServiceConnection`:

~~~java
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest
@AutoConfigureMockMvc
class FileWithDatabaseIT {
    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    // @Autowired MockMvc, repository và các test upload/download.
}
~~~

Ví dụ yêu cầu dependency Testcontainers PostgreSQL/JUnit và `spring-boot-testcontainers` phù hợp phiên bản Spring Boot. Đừng dùng `@MockBean` cho repository/storage khi muốn kiểm tra vòng đời dữ liệu thật.

### Ranh giới transaction thường bị hiểu sai

`@Transactional` trên method test không phải cơ chế dọn dẹp đáng tin cậy cho mọi integration test:

- Với `MockMvc` đồng bộ, test và controller đôi khi tham gia cùng transaction quản lý trong thread test, nhưng không được giả định điều đó cho async.
- Với `RANDOM_PORT`, server xử lý request trong thread khác: transaction do test mở không rollback những commit từ request server.
- Callback `StreamingResponseBody` chạy sau phần xử lý controller; truy cập lazy JPA entity hoặc `InputStream` đã đóng có thể lỗi lúc stream.
- Transaction database không rollback thao tác ghi file/object storage hoặc message đã gửi.

Vì vậy, ưu tiên dọn dữ liệu bằng repository/SQL/`@Sql`, xóa storage key thuộc fixture, sử dụng database/schema riêng cho test và chạy mỗi test với ID riêng. Nếu event được publish sau commit, dùng cơ chế chờ có deadline và assertion nhất quán theo nghiệp vụ, không dùng `Thread.sleep` cố định để “đợi cho đủ”.

## 8. Độ ổn định trong CI và chiến lược xác minh

Thiết kế CI nên có một lớp test MockMvc nhanh cho contract/controller/service và một nhóm HTTP thật cho parser, giới hạn upload và stream. Khi storage/database/broker là một phần quan trọng của luồng, thêm integration tests với Testcontainers thay vì dựa trên môi trường external dùng chung.

Các nguyên tắc giảm flaky:

1. **Timeout có giới hạn:** dùng timeout ở client/test và deadline cho eventual consistency; không chờ vô hạn stream hoặc event.
2. **Dữ liệu xác định:** cố định byte fixture và checksum; tránh so sánh UUID cụ thể, thứ tự ghi không được cam kết hoặc timestamp tuyệt đối.
3. **Tài nguyên được đóng:** đóng `InputStream`, response body, file handle và dọn object/file sau khi chạy.
4. **Cô lập chạy song song:** không dùng chung tên file, thư mục global hoặc dữ liệu DB trùng khóa; test không phụ thuộc vào thứ tự method.
5. **Assertion có ý nghĩa:** kiểm status, headers, bytes/checksum, DB state và tác dụng phụ; không chỉ kiểm `assertNotNull(response)`.
6. **Đúng tầng kiểm tra:** dùng real HTTP cho parser/connection, MockMvc cho MVC async dispatch, Testcontainers cho DB/broker thực.

Một test lớn đọc toàn bộ file 1 GB thành `byte[]` dễ gây OOM trong CI và mâu thuẫn với mục tiêu streaming. Hãy dùng fixture vừa đủ ở MockMvc, dùng buffer nhỏ và checksum ở HTTP thật; test tải nặng hoặc đo backpressure nên là nhóm performance/soak riêng với ngân sách tài nguyên rõ ràng.

## 9. Bài thực hành

Giả sử ứng dụng lưu metadata vào PostgreSQL và byte vào filesystem hoặc object storage, hãy triển khai các bước sau:

1. Tạo API `POST /api/files`, `GET /api/files/{id}/download` và `GET /api/files/{id}/stream`. Định nghĩa contract status/header và chuẩn hóa filename.
2. Viết test MockMvc upload một file UTF-8 có byte `0x00`, đọc lại qua download và so sánh từng byte cùng `Content-Length`, `Location` và metadata trong repository.
3. Viết test streaming với `asyncStarted()` và `asyncDispatch()`; kiểm byte trả về và hành vi khi id không tồn tại.
4. Viết test qua `RANDOM_PORT` gửi multipart thật vượt giới hạn, assert mã lỗi đã quy ước và kiểm không có dữ liệu mồ côi.
5. Dùng Testcontainers cho database, namespace storage riêng và cleanup tường minh; chạy lặp hoặc chạy song song để xác nhận test không phụ thuộc thứ tự.

**Tiêu chí hoàn thành:** Request thành công tạo được resource có thể tải lại với byte/checksum giống hệt; request lỗi không để lại trạng thái sai; test streaming kiểm được nhánh async; giới hạn multipart được xác minh qua server thật; bộ test chạy ổn định trên CI không cần dịch vụ dùng chung.

## 10. Checklist trước khi review một integration test xử lý file

| Câu hỏi | Bằng chứng mong đợi |
| --- | --- |
| Đã kiểm chính xác part name, content type và body? | `MockMultipartFile` hoặc multipart HTTP thực với assertion rõ ràng |
| Đã chứng minh file thực sự được lưu và tải lại? | Round-trip byte/checksum và truy vấn metadata/storage thật |
| Download có đúng status, filename và header? | Assertion `Content-Disposition`, `Content-Type`, `Content-Length` khi biết kích thước |
| Streaming có đúng async lifecycle? | `asyncStarted()`, `asyncDispatch()` và body assert trong MockMvc |
| Có test parser và file-size limit qua mạng thật? | `RANDOM_PORT` + multipart HTTP client, assert lỗi và cleanup |
| Có kiểm quyền truy cập và filename độc hại? | Test 401/403, kiểm path traversal/header injection |
| Có cô lập transaction, DB, file và message? | Fixture độc lập, teardown, Testcontainers, event assertion khi cần |
| Có tránh assertion phụ thuộc timing/chunk TCP? | Buffer/checksum, timeout có deadline, không giả định chunk boundary |

**Ghi nhớ:** Upload test xác minh **dữ liệu vào**, download test xác minh **dữ liệu ra**, streaming test xác minh **vòng đời phản hồi và tài nguyên**. Một bộ integration test tốt liên kết ba mặt đó với trạng thái thật của service, database và storage, rồi chọn real HTTP khi hành vi cần kiểm tra nằm ở servlet container hoặc đường truyền.
