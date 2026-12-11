# Tạo client từ RestTemplate và bảo toàn hành vi cần thiết

## 1. Bối cảnh: đổi API gọi HTTP nhưng không được đổi hợp đồng một cách vô ý

Nhiều ứng dụng Java/Spring đã dùng `RestTemplate` trong thời gian dài. Một `RestTemplate` hoạt động ổn định thường không chỉ là nơi gọi `getForObject()` hay `exchange()`: nó còn mang cấu hình request factory, connection pool, timeout, message converters, authentication interceptor, URI encoding, error handler và nhiều quy tắc tích hợp đặc thù.

Khi chuyển sang `RestClient`, nếu chỉ thay:

```java
RestTemplate oldClient = new RestTemplate();
RestClient newClient = RestClient.create();
```

thì ta đã tạo **hai client với cấu hình mặc định độc lập**, chứ không phải chuyển đổi hành vi của client cũ. Những khác biệt nhỏ ở HTTP transport, serialization, URL encoding hoặc error mapping có thể làm hệ thống hoạt động khác đi dù business code trông gần như tương đương.

Spring cung cấp hai API chuyên dụng cho việc chuyển tiếp:

```java
RestClient client = RestClient.create(existingRestTemplate);
```

và:

```java
RestClient client = RestClient.builder(existingRestTemplate)
    .build();
```

Bài học thuộc chương **Spring RestClient** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, phục vụ mục tiêu thiết kế HTTP client tin cậy trong ứng dụng tích hợp dịch vụ: URI, header, HTTP method, body/response, xác thực, timeout, retry, quản lý kết nối, xử lý lỗi, quan sát và kiểm thử tình huống mạng bất thường.

Phạm vi ví dụ chủ yếu là **Spring Framework 6.1/6.2, Java 17 và Spring Boot 3.x**. `RestClient` có từ Spring Framework 6.1. Tài liệu Spring Framework 7.0 định hướng thay `RestTemplate` bằng `RestClient` và đánh dấu `RestTemplate` deprecated; trạng thái API cụ thể cần đối chiếu với phiên bản dependency của dự án. `RestClient` vẫn là HTTP client **đồng bộ**, không tự biến logic cũ thành non-blocking.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Chọn đúng `RestClient.create(RestTemplate)` hoặc `RestClient.builder(RestTemplate)`.
2. Kể tên chính xác sáu nhóm cấu hình Spring hỗ trợ lấy từ `RestTemplate`.
3. Phân biệt **cấu hình được lấy làm điểm khởi đầu** với **hành vi cần kiểm thử lại**.
4. Chuyển lời gọi `RestTemplate` sang API fluent mà không đánh mất status, headers, error handling và generic DTO.
5. Tái xác nhận timeout, pool, authentication, URI encoding, observability, retry và vòng đời tài nguyên.
6. Thiết kế kiểm thử đối chiếu client cũ và client mới trước khi chuyển lưu lượng.

## 2. Mô hình di chuyển hai giai đoạn

Cách chuyển đổi an toàn thường chia làm hai giai đoạn:

**Giai đoạn A — thay cách phát lệnh HTTP:** tiếp tục dùng `RestTemplate` đã cấu hình làm nguồn, tạo `RestClient` từ nó và di chuyển dần các call site.

**Giai đoạn B — chuẩn hóa hạ tầng:** sau khi đã chạy ổn định, thay cách khởi tạo legacy bằng `RestClient.Builder` thuần, cấu hình request factory, converters, interceptors, URI factory, error policy và observability một cách tường minh.

```mermaid
flowchart LR
    A["RestTemplate đã hoạt động ổn định"] --> B["RestClient.create(template) hoặc builder(template)"]
    B --> C["Di chuyển từng HTTP call site"]
    C --> D["Đối chiếu request, response, timeout, lỗi, telemetry"]
    D --> E{"Hợp đồng tương thích?"}
    E -->|Chưa| F["Sửa mapping/cấu hình và test lại"]
    F --> D
    E -->|Có| G["Đổi dần lưu lượng / phát hành"]
    G --> H["Khi ổn định: cấu hình RestClient.Builder tường minh"]
```

Lợi ích của cách này là không thay **đồng thời** cả fluent API, network transport, connection pool và error mapping. Khi có sự cố, nhóm dễ tìm ra thay đổi nào tạo ra regression.

## 3. Sáu nhóm cấu hình được lấy từ RestTemplate

Theo Javadoc `RestClient.create(RestTemplate)` và `RestClient.builder(RestTemplate)` của Spring Framework, builder/client được khởi tạo dựa trên các thuộc tính sau:

| Nhóm được lấy từ `RestTemplate` | Ý nghĩa khi chuyển sang `RestClient` | Cần kiểm chứng |
|---|---|---|
| `ClientHttpRequestFactory` | Lớp HTTP transport đã chọn, cấu hình request/connection liên quan | Timeout, proxy, SSL, pool, HTTP version, redirect |
| `HttpMessageConverter` | Danh sách converter phục vụ serialize request và deserialize response | Media type, JSON mapper, ngày giờ, generic DTO, thứ tự converter |
| `ClientHttpRequestInterceptor` | Chuỗi interceptor chạy khi phát HTTP request | Authorization, tenant header, correlation ID, chữ ký và thứ tự |
| `ClientHttpRequestInitializer` | Các bước khởi tạo request ở tầng Spring | Header/attribute do initializer gắn và tính tương thích |
| `UriBuilderFactory` | Quy tắc xây dựng URI, biến template và encoding | Base/root URI, path/query encoding, default URI variables |
| `ResponseErrorHandler` | Logic xác định và xử lý lỗi của `RestTemplate` | Status 4xx/5xx, custom error mapping, body lỗi, hành vi khi dùng `exchange()` |

**Đây là danh sách phạm vi được tài liệu API cam kết**, không phải cam kết sao chép mọi thuộc tính, bean lifecycle hoặc behavior do application tự thêm vào quanh `RestTemplate`.

Một số điểm quan trọng:

- Không giả định `ObservationRegistry` và `ClientRequestObservationConvention` được chép tự động: chúng **không thuộc danh sách sáu thuộc tính** của Javadoc. Cần cấu hình/kiểm tra observability của `RestClient` riêng.
- Một subclass của `RestTemplate` có thể override method hoặc đặt logic trong lớp wrapper/service; việc tạo `RestClient` **không chuyển code tùy biến trong subclass** thành behavior tương đương.
- Interceptor hoặc converter có thể giữ reference đến object có trạng thái; dùng cùng object không có nghĩa tất cả thành phần đều được deep-copy hay hoàn toàn độc lập.
- Những chính sách nằm ngoài RestTemplate, chẳng hạn Spring Retry, Resilience4j, circuit breaker, bulkhead, token refresh ở service layer hoặc custom tracing aspect, vẫn phải được kiểm tra tại ranh giới gọi.
- Một `RestClient` mới chỉ dùng cấu hình có tại thời điểm tạo; đừng dựa vào việc sửa `RestTemplate` sau đó sẽ tự cập nhật mọi thuộc tính trên `RestClient` đã build. Với các dependency dùng chung, thay đổi state bên trong vẫn có thể ảnh hưởng cả hai; vì vậy **khóa cấu hình sau startup** là cách an toàn.

### 3.1. Sao chép cấu hình khác với nhân đôi tài nguyên vật lý

Nếu RestTemplate và RestClient sử dụng cùng một request factory hoặc HTTP client bên dưới, chúng có thể chia sẻ pool, socket và các thành phần transport. Nếu ứng dụng tạo request factory mới cho từng client, số pool có thể tăng và việc quản lý concurrency trở nên phân mảnh.

Không nên khẳng định `create(restTemplate)` luôn tạo “một bản clone độc lập” hay luôn “chia sẻ mọi thành phần”. Javadoc chỉ nêu các thuộc tính dùng để khởi tạo; kiểm chứng hành vi tài nguyên trên đúng phiên bản Spring và HTTP transport đang chạy.

## 4. Hai cách tạo client: create hay builder?

### 4.1. RestClient.create(restTemplate) cho thay thế gần như nguyên cấu hình

```java
RestTemplate legacyTemplate = existingRestTemplate;

RestClient catalogClient = RestClient.create(legacyTemplate);

BookDto book = catalogClient.get()
    .uri("https://catalog.example/api/books/{id}", bookId)
    .retrieve()
    .body(BookDto.class);
```

Đây là cách khởi tạo ngắn gọn nhất khi mục tiêu là bắt đầu di chuyển call site và tận dụng cấu hình hiện hữu. Không cần tạo mới `ObjectMapper`, request factory hoặc interceptor chỉ vì chuyển API.

**Sử dụng khi:** cấu hình legacy đã được kiểm chứng và không cần thêm chính sách cho client mới ở bước đầu.

### 4.2. RestClient.builder(restTemplate) khi cần bổ sung cấu hình

```java
RestClient catalogClient = RestClient.builder(existingRestTemplate)
    .defaultHeader(HttpHeaders.ACCEPT, MediaType.APPLICATION_JSON_VALUE)
    .build();
```

Builder lấy cấu hình từ template làm điểm bắt đầu, sau đó cho phép thêm/chỉnh các thuộc tính của `RestClient`. Ví dụ, có thể đặt header mặc định, thêm interceptor, status handler hoặc thiết lập observation registry.

**Sử dụng khi:** cần chuyển đổi từ từ nhưng đồng thời muốn ghi rõ một bổ sung dành cho adapter mới.

### 4.3. So sánh

| Cách khởi tạo | Phù hợp với | Lưu ý |
|---|---|---|
| `RestClient.create(restTemplate)` | Giữ tối đa cấu hình hiện tại ở bước chuyển call site | Không có bước chỉnh builder ngay trong biểu thức |
| `RestClient.builder(restTemplate).build()` | Cũng giữ cấu hình template, sẵn sàng tùy biến | Cần hiểu các tùy biến mới có thể thay thế/đổi behavior cũ |
| `RestClient.builder().requestFactory(...).build()` | Cấu hình tường minh sau khi đã ổn định migration | Phải tự di chuyển đầy đủ các chính sách cần thiết |
| `RestClient.create()` | Client hoàn toàn mới, không dựa trên template | Không nên dùng thay thế trực tiếp nếu template cũ có cấu hình đặc biệt |

Không trộn lẫn hai mục tiêu “chuyển call site” và “thay toàn bộ transport” trong một pull request lớn nếu hệ thống đang chịu tải hoặc có nhiều tích hợp quan trọng.

## 5. Ví dụ chuyển cấu hình hạ tầng hiện có

Giả sử một RestTemplate dùng JDK HttpClient transport, URI factory và interceptor xác thực.

### 5.1. RestTemplate hiện tại

```java
HttpClient jdkClient = HttpClient.newBuilder()
    .connectTimeout(Duration.ofMillis(500))
    .build();

JdkClientHttpRequestFactory requestFactory =
    new JdkClientHttpRequestFactory(jdkClient);
requestFactory.setReadTimeout(Duration.ofSeconds(2));

DefaultUriBuilderFactory uriFactory =
    new DefaultUriBuilderFactory("https://catalog.example");
uriFactory.setEncodingMode(
    DefaultUriBuilderFactory.EncodingMode.TEMPLATE_AND_VALUES
);

ClientHttpRequestInterceptor authInterceptor =
    (request, body, execution) -> {
        request.getHeaders().setBearerAuth(tokenProvider.getAccessToken());
        return execution.execute(request, body);
    };

RestTemplate legacy = new RestTemplate(requestFactory);
legacy.setUriTemplateHandler(uriFactory);
legacy.setInterceptors(List.of(authInterceptor));
legacy.setErrorHandler(new DefaultResponseErrorHandler());
```

`tokenProvider` là thành phần của ứng dụng, không phải API Spring có sẵn trong ví dụ. Bỏ qua import và cách quản lý token để tập trung vào cấu hình. Credential phải lấy từ nguồn an toàn, không hardcode token hoặc ghi vào log.

### 5.2. Tạo RestClient từ cấu hình này

```java
RestClient catalogClient = RestClient.create(legacy);

BookDto book = catalogClient.get()
    .uri("/api/books/{id}", bookId)
    .accept(MediaType.APPLICATION_JSON)
    .retrieve()
    .body(BookDto.class);
```

Kỳ vọng cần kiểm chứng:

- URI builder vẫn dùng base URI và encoding policy của client gốc.
- Request đi qua interceptor, có `Authorization: Bearer ...`.
- Transport vẫn áp dụng timeout theo request factory đã chọn.
- JSON converter phù hợp giải mã `BookDto`.
- Error handler có behavior phù hợp trên đường `retrieve()`.

**Không chỉ xem response 200 để kết luận thành công.** Cần xác minh đúng URI được gửi, header, HTTP status mapping, response body, timeout và behavior ở 4xx/5xx.

### 5.3. Nếu cần observability cho RestClient mới

```java
RestClient observedClient = RestClient.builder(legacy)
    .observationRegistry(observationRegistry)
    .build();
```

`observationRegistry` là bean `io.micrometer.observation.ObservationRegistry` đã được ứng dụng quản lý. Không nên bỏ qua bước này chỉ vì RestTemplate từng có metric: registry không nằm trong sáu thuộc tính được tài liệu API nêu là lấy sang.

Nếu template có interceptor tự phát metric hoặc trace, cần kiểm tra tránh phát **hai** observation cho cùng một call khi bật instrumentation mới. Dùng operation/route template có cardinality hữu hạn; không ghi access token hoặc full URL nhạy cảm thành metric label.

## 6. Chuyển các cách gọi RestTemplate sang RestClient

Một mục tiêu quan trọng là giữ nguyên **đầu vào và đầu ra của adapter nghiệp vụ** trong khi chỉ thay lớp phát HTTP.

| RestTemplate | RestClient tương đương về ý định | Điểm phải soát |
|---|---|---|
| `getForObject(url, BookDto.class, id)` | `get().uri(url, id).retrieve().body(BookDto.class)` | Body rỗng có thể trả null |
| `getForEntity(url, BookDto.class, id)` | `get().uri(url, id).retrieve().toEntity(BookDto.class)` | Giữ status, headers, body |
| `postForObject(url, command, BookDto.class)` | `post().uri(url).body(command).retrieve().body(BookDto.class)` | Content-Type, converters, response code |
| `postForEntity(url, command, BookDto.class)` | `post().uri(url).body(command).retrieve().toEntity(BookDto.class)` | 201/202, Location |
| `exchange(url, method, entity, type)` | Fluent method, headers, body, `retrieve().toEntity(type)` | RequestEntity và header mapping |
| `delete(url, id)` | `delete().uri(url, id).retrieve().toBodilessEntity()` | Status, handling 404, 204 |
| `headForHeaders(url, id)` | `head().uri(url, id).retrieve().toBodilessEntity().getHeaders()` | Server/proxy handling HEAD |
| `execute(...)` với callbacks tùy chỉnh | `exchange(...)` hoặc phương thức phù hợp cho streaming | Phải tự xử lý status và vòng đời body |

Đây là các **cặp tương đương về ý định**, không phải phép thay thế tự động 1:1 cho mọi overload của `RestTemplate`. Ví dụ, method cũ có thể trả dữ liệu khác theo status handler, URI template handler hoặc converter được cấu hình. Các lỗi đó chỉ lộ khi chạy test hợp đồng thực tế.

### 6.1. Trước và sau: đọc DTO

Trước:

```java
BookDto loadBook(String bookId) {
    return legacy.getForObject(
        "/api/books/{id}", BookDto.class, bookId
    );
}
```

Sau:

```java
BookDto loadBook(String bookId) {
    return catalogClient.get()
        .uri("/api/books/{id}", bookId)
        .retrieve()
        .body(BookDto.class);
}
```

Mẫu này cần template có URI factory nhận path tương đối. Nếu `RestTemplate` cũ dùng URL tuyệt đối trong call site, giữ URL tuyệt đối đến khi đã thống nhất base URI.

### 6.2. Trước và sau: lấy status, ETag và body

Trước:

```java
ResponseEntity<BookDto> result = legacy.getForEntity(
    "/api/books/{id}", BookDto.class, bookId
);

String etag = result.getHeaders().getETag();
```

Sau:

```java
ResponseEntity<BookDto> result = catalogClient.get()
    .uri("/api/books/{id}", bookId)
    .retrieve()
    .toEntity(BookDto.class);

String etag = result.getHeaders().getETag();
```

Sử dụng `toEntity` để không làm mất ETag, Location hoặc các header mà nghiệp vụ cần. `body(BookDto.class)` chỉ trả body, không cho truy cập metadata response qua giá trị trả về.

### 6.3. Trước và sau: gửi JSON cùng request headers

Trước:

```java
HttpHeaders headers = new HttpHeaders();
headers.setContentType(MediaType.APPLICATION_JSON);
headers.setAccept(List.of(MediaType.APPLICATION_JSON));
headers.set("X-Tenant", tenantId);

HttpEntity<CreateBookRequest> requestEntity =
    new HttpEntity<>(command, headers);

ResponseEntity<BookDto> result = legacy.exchange(
    "/api/books",
    HttpMethod.POST,
    requestEntity,
    BookDto.class
);
```

Sau:

```java
ResponseEntity<BookDto> result = catalogClient.post()
    .uri("/api/books")
    .contentType(MediaType.APPLICATION_JSON)
    .accept(MediaType.APPLICATION_JSON)
    .header("X-Tenant", tenantId)
    .body(command)
    .retrieve()
    .toEntity(BookDto.class);
```

Nếu một interceptor legacy đã thêm `X-Tenant` hoặc Authorization, không gắn header lại vô điều kiện ở call site mới. Header trùng lặp có thể gây sai signature, authorization hoặc hành vi của gateway.

## 7. Converter: bảo toàn JSON, generic type và các media type đặc biệt

`HttpMessageConverter` là một trong các nhóm được `RestClient.create(restTemplate)` lấy từ template. Tuy vậy, cần kiểm tra **cách gọi terminal operation** và **kiểu Java đích**.

### 7.1. DTO JSON

```java
record BookDto(String id, String title, BigDecimal price) {}

BookDto book = catalogClient.get()
    .uri("/api/books/{id}", bookId)
    .accept(MediaType.APPLICATION_JSON)
    .retrieve()
    .body(BookDto.class);
```

Nếu legacy template có custom `MappingJackson2HttpMessageConverter` với `ObjectMapper` riêng (naming strategy, `JavaTimeModule`, enum, unknown properties...), client mới bắt đầu từ converter đó. Đừng thay một converter đã kiểm chứng bằng `new ObjectMapper()` thuần vì có thể làm mất Java time handling và compatibility.

### 7.2. Generic DTO phải giữ đủ kiểu

Trước:

```java
ResponseEntity<List<BookDto>> oldResult = legacy.exchange(
    "/api/books", HttpMethod.GET, HttpEntity.EMPTY,
    new ParameterizedTypeReference<List<BookDto>>() {}
);
```

Sau:

```java
List<BookDto> books = catalogClient.get()
    .uri("/api/books")
    .retrieve()
    .body(new ParameterizedTypeReference<List<BookDto>>() {});
```

Không thay generic type bằng `List.class` rồi ép từng phần tử sang `BookDto`. Mất type information có thể biến phần tử thành `LinkedHashMap`.

### 7.3. Text, form, multipart, binary

Kiểm tra riêng:

- `StringHttpMessageConverter` cho plain text, bao gồm charset.
- `ByteArrayHttpMessageConverter` cho byte[] nhỏ; dữ liệu lớn nên dùng streaming.
- `FormHttpMessageConverter` cho `application/x-www-form-urlencoded`.
- Multipart với `MultiValueMap` và file resource, tránh tự tạo boundary.
- Vendor JSON media type, chẳng hạn `application/vnd.catalog.v2+json`.
- `application/problem+json` cho body lỗi; error mapping là bước riêng với decode thành DTO thành công.

**Mặc định không nên xóa danh sách converter khi thêm một converter mới**. Một cấu hình chỉ còn Jackson có thể làm hỏng form, upload file hoặc text client từng hỗ trợ.

### 7.4. Response lỗi và response thành công dùng hai nhánh khác nhau

Với `retrieve()`, status 4xx/5xx thường được status handler xử lý trước khi caller nhận DTO thành công. Giữ converter JSON không đồng nghĩa mọi response 422 sẽ được giải mã bằng `body(BookDto.class)`.

Thiết kế adapter nên dùng HTTP status và Problem Details (nếu API có contract) để ánh xạ lỗi miền; parse lỗi phải có fallback khi body rỗng hoặc sai Content-Type.

## 8. URI, base URL, encoding và biến template

Một migration dễ mắc lỗi khi client cũ dùng URI policy tùy biến. Ví dụ:

- Base URI được đặt trong `DefaultUriBuilderFactory`.
- `EncodingMode` được chỉnh để path variable và query parameter không bị encode hai lần.
- Có default URI variables như tenant hoặc version.
- URL được tạo qua `UriTemplateHandler` hoặc một wrapper đặc thù.

Theo Javadoc, `UriBuilderFactory` nằm trong nhóm được lấy sang `RestClient`. Nhưng điều này **không thay thế test** cho những URL có path/query đặc biệt.

### 8.1. Kiểm tra đúng byte URI

Các trường hợp test nên có:

| Đầu vào | Cần kiểm tra |
|---|---|
| ID chứa dấu cách | Dấu cách được encode đúng |
| ID có dấu gạch chéo | Path variable có bị diễn giải thành nhiều segment không |
| Query có `+`, `&` hoặc `=` | Không làm sai giá trị query |
| Ký tự Unicode | Không mất hoặc double-encode |
| Base path `/api/v1` | Không bỏ/sao chép path prefix |
| URL đã encode sẵn | Không encode thêm ngoài ý muốn |

Không so sánh chỉ phần `getPath()` sau khi decode; với contract nhạy cảm, hãy xác minh **raw path và raw query** nhận ở stub server.

### 8.2. Cẩn trọng khi thêm baseUrl sau khi đã copy UriBuilderFactory

`RestClient.Builder.baseUrl(...)` và `uriBuilderFactory(...)` có tương tác phụ thuộc cấu hình builder; một custom URI builder factory có thể làm `baseUrl` không có tác dụng như người viết code dự đoán. Nếu template đã có URI factory đặc thù, **đừng vội thêm `baseUrl(...)`** rồi khẳng định URI mới được dùng.

Hãy kiểm chứng URI cuối cùng trong test trước khi chuyển call site từ URL tuyệt đối sang path tương đối. Tránh ghép chuỗi thủ công từ input người dùng; dùng URI template và kiểm soát hostname để hạn chế SSRF.

## 9. Interceptor và initializer: cần bảo toàn cả thứ tự lẫn ý nghĩa

Interceptor thường gắn nhiều chức năng quan trọng:

- Bearer token, API key hoặc request signing.
- Tenant ID và correlation ID.
- Header kiểm soát cache hoặc thông tin phiên bản API.
- Retry/tracing/logging và đo request duration.
- Chuẩn hóa header hoặc thêm audit metadata.

Cả `ClientHttpRequestInterceptor` và `ClientHttpRequestInitializer` được liệt kê trong cấu hình lấy từ template. Nhưng sự tồn tại của cùng interceptor chưa đủ để khẳng định **side effect** giống nhau ở mọi tình huống. Ví dụ:

- Một interceptor ký request body cần tính chữ ký từ đúng byte JSON được serialize.
- Một interceptor lấy token từ `ThreadLocal` sẽ phụ thuộc execution context của thread đang gọi.
- Hai interceptor cùng gắn Authorization có thể ghi đè hoặc tạo nhiều giá trị.
- Một interceptor đọc response body cho mục đích log có thể làm body không còn đọc được nếu chưa dùng buffering strategy thích hợp.

### 9.1. Kiểm tra thứ tự

Giả sử:

1. Interceptor A đặt `X-Tenant`.
2. Interceptor B tạo chữ ký từ method, URI, body và `X-Tenant`.

Nếu B chạy trước A, chữ ký có thể sai. Do đó, test phải assert header cuối cùng mà mock server nhận, không chỉ assert hai interceptor có trong danh sách.

### 9.2. Tránh thêm trùng interceptor

`RestClient.builder(restTemplate)` đã kế thừa interceptor list. Đừng viết:

```java
RestClient client = RestClient.builder(legacy)
    .requestInterceptor(authInterceptor) // Có thể trùng interceptor cũ.
    .build();
```

nếu `authInterceptor` đã nằm trong `legacy`. Chỉ thêm khi muốn một bước mới, có thứ tự và mục đích rõ ràng.

### 9.3. Kiểm tra context propagation

Nếu interceptor đọc MDC, SecurityContext hoặc request-scoped metadata, hãy kiểm chứng dữ liệu đó tồn tại ở thread gọi `RestClient`. RestClient vẫn đồng bộ, nhưng task executor, scheduled job hoặc virtual thread có thể có quy tắc propagation khác. Không chép header Authorization từ ngữ cảnh không tin cậy hoặc vượt tenant boundary.

## 10. Error handler: tương đương dự kiến và khác biệt phải tránh

### 10.1. Cấu hình lỗi legacy được lấy sang

`RestTemplate` sử dụng `ResponseErrorHandler`. Khi tạo `RestClient` từ RestTemplate, Spring dùng handler đó trong cơ chế status handling của client mới. `RestClient.Builder` còn có overload `defaultStatusHandler(ResponseErrorHandler)` hỗ trợ chuyển đổi từ API legacy.

Ví dụ handler cũ:

```java
legacy.setErrorHandler(new DefaultResponseErrorHandler());

RestClient migrated = RestClient.create(legacy);
```

Với `retrieve().body(...)` hoặc `retrieve().toEntity(...)`, HTTP 4xx/5xx có thể phát exception theo error handler; đừng hiểu rằng `toEntity` luôn trả response object bình thường kể cả khi status là 404.

### 10.2. Handler cũ có logic nghiệp vụ tùy biến

Giả sử client cũ xem 404 là kết quả bình thường cho một endpoint hoặc chuyển 409 thành `InventoryConflictException`. Nếu chuyển sang RestClient mới nhưng để default status handler khác, business behavior có thể đổi.

Client nên áp dụng một trong hai chiến lược:

- **Giữ handler cũ qua `create(restTemplate)`** để giảm thay đổi khi chuyển call site; sau đó kiểm thử.
- **Chuyển dần sang `defaultStatusHandler(...)` hoặc `onStatus(...)`** với điều kiện và exception rõ ràng; so sánh outcome trước khi bỏ handler legacy.

Ví dụ mapping có chủ đích cho một endpoint:

```java
BookDto book = migrated.get()
    .uri("/api/books/{id}", bookId)
    .retrieve()
    .onStatus(
        status -> status.value() == 404,
        (request, response) -> {
            throw new BookNotFoundException(bookId);
        }
    )
    .body(BookDto.class);
```

`BookNotFoundException` là exception do ứng dụng định nghĩa. Handler ở từng response spec có thể được đánh giá trước default status handlers; nếu quy tắc chồng lấp, cần test thứ tự và loại exception cuối cùng.

### 10.3. Cực kỳ quan trọng: exchange() không dùng status handlers của retrieve()

`RestClient.exchange(...)` cho phép xử lý request và raw response ở mức thấp hơn. Theo thiết kế API, **các status handler đăng ký cho `retrieve()` không tự động được áp dụng ở `exchange()`**. Nếu di chuyển một `RestTemplate.execute(...)` sang `RestClient.exchange(...)`, ứng dụng phải chủ động kiểm tra HTTP status, xử lý body lỗi và cleanup.

```java
ResponseEntity<String> result = migrated.get()
    .uri("/api/books/{id}", bookId)
    .exchange((request, response) -> {
        int status = response.getStatusCode().value();

        if (status >= 400) {
            throw new RemoteCatalogException(status);
        }

        String text = new String(
            response.getBody().readAllBytes(),
            StandardCharsets.UTF_8
        );

        return ResponseEntity
            .status(response.getStatusCode())
            .headers(response.getHeaders())
            .body(text);
    });
```

Ví dụ chỉ minh họa quyền truy cập raw response; với production cần xử lý Content-Type/charset, body size, body trống và error body an toàn. `RemoteCatalogException` là kiểu do ứng dụng định nghĩa. Không dùng `exchange()` thay `retrieve()` chỉ để gọi GET đơn giản.

### 10.4. Body lỗi và các mã status

Ma trận kiểm thử tối thiểu:

| Status | Điều cần giữ |
|---|---|
| 400 / 422 | Validation/problem code, field violations, không retry payload giống hệt |
| 401 | Challenge xác thực, refresh token có giới hạn |
| 403 | Forbidden policy, không refresh vô hạn |
| 404 | Mapping not found hoặc 404 được cho phép theo contract |
| 409 | Conflict code và workflow giải quyết xung đột |
| 412 | ETag/If-Match và optimistic concurrency |
| 429 / 503 | Retry policy, `Retry-After` nếu hợp đồng yêu cầu, deadline |

Cần phân biệt lỗi HTTP có status với timeout, DNS, TLS và socket reset **không nhận được HTTP status**. Giữ thông tin cần thiết để chẩn đoán, không ghi secret hoặc raw body nhạy cảm.

## 11. Request factory, timeout và connection pooling

### 11.1. Đừng vô tình đổi transport

Các HTTP client được xây trên transport khác nhau có thể có default khác về redirect, proxy, cookie, compression, HTTP version, TLS hoặc timeout.

Tài liệu Spring nêu trường hợp: nếu không có HTTP library bổ sung trên classpath, `RestClient` mới có thể chọn `JdkClientHttpRequestFactory` với JDK HttpClient, trong khi `RestTemplate` mặc định dùng `SimpleClientHttpRequestFactory` dựa trên `HttpURLConnection`. Đây là một lý do không nên thay `RestTemplate` đã hoạt động bằng `RestClient.create()` không có tham số rồi kỳ vọng hành vi giống hệt.

Tạo `RestClient.create(legacy)` để bắt đầu từ request factory của template; sau đó kiểm thử trên transport thật.

### 11.2. Các timeout khác nhau

| Giới hạn | Ý nghĩa | Nơi kiểm tra |
|---|---|---|
| Pool acquisition | Chờ connection từ pool | Transport/request factory hỗ trợ pool |
| Connect | Thiết lập TCP connection mới | HTTP transport, không phải `RestClient.retrieve()` |
| TLS handshake | Thiết lập TLS | TLS/transport config |
| Read/response | Chờ response theo semantics transport | Request factory/HTTP client |
| Total call / business deadline | Hoàn tất công việc trong ngân sách | Adapter, service layer, resilience/deadline |
| Retry attempt budget | Số lần gửi và khoảng backoff | Retry policy, không phải converter |

`RestClient.create(legacy)` giúp sử dụng lại cấu hình request factory, nhưng **không bảo đảm ứng dụng đã có đầy đủ timeout phù hợp**. Một timeout connect không giới hạn thời gian server xử lý và trả body; một retry nằm ngoài ngân sách tổng có thể khiến caller chờ quá lâu.

Nếu dùng Apache HttpComponents, cần kiểm tra connection manager/pool và các timeout tương ứng với phiên bản thư viện. Nếu dùng JDK HttpClient, kiểm tra JDK connect/request timeout và cách Spring request factory ánh xạ read timeout. Các semantics có thể khác nhau theo transport và Spring version.

### 11.3. Pool và tài nguyên dùng chung

Khi giữ lại request factory hoặc HTTP client bên dưới, có thể duy trì connection reuse. Nhưng đó còn là quyết định vòng đời:

- Đăng ký client/factory dùng chung dưới dạng bean tại startup.
- Không dựng client mới theo từng request.
- Đảm bảo response body được tiêu thụ/đóng đúng cách.
- Nếu transport tạo connection pool/executor riêng, quản lý shutdown khi application kết thúc.
- Kiểm tra giới hạn concurrent calls, pending-acquire và idle connections.
- Không tạo hai bộ pool độc lập mà lại kỳ vọng một quota concurrency chung.

`RestClient` là synchronous. Nếu dự án thực sự cần non-blocking/streaming reactive, đánh giá `WebClient` như một quyết định riêng, không xem migration này là chuyển sang reactive.

## 12. Observability và tracing cần được cấu hình tường minh

Spring hỗ trợ `ObservationRegistry` và `ClientRequestObservationConvention` cho quan sát HTTP client. Trong mô tả sáu thuộc tính kế thừa qua `RestClient.create(restTemplate)`, **không có observation registry/convention**. Vì vậy, để chắc chắn metric/tracing của client mới hoạt động, hãy cấu hình registry tương ứng hoặc dùng builder đã được Spring Boot auto-configure đúng cách.

```java
RestClient migrated = RestClient.builder(legacy)
    .observationRegistry(observationRegistry)
    .build();
```

Với custom convention khi cần:

```java
RestClient migrated = RestClient.builder(legacy)
    .observationRegistry(observationRegistry)
    .observationConvention(clientRequestObservationConvention)
    .build();
```

Hai biến `observationRegistry` và `clientRequestObservationConvention` là bean của ứng dụng; không cần tự tạo mới cho từng request.

### 12.1. Test quan sát phải kiểm tra dữ liệu thực

- Có tạo HTTP client span hoặc observation như kỳ vọng không?
- Service name, method, route template, status và error outcome có đúng không?
- Có duplicate span/metric do interceptor cũ và observation mới cùng ghi không?
- Trace context có được truyền đúng chuẩn giữa các service không?
- Không đưa Authorization, cookie, query parameter nhạy cảm hoặc body vào span attributes.
- Các metric labels có cardinality hữu hạn, không dùng ID/URL đầy đủ.

Đừng coi việc test HTTP 200 thành công là bằng chứng observability vẫn hoạt động.

## 13. Retry, circuit breaker và idempotency nằm ở đâu?

Spring `RestClient` không tự bảo toàn mọi chính sách retry/circuit breaker do ứng dụng đã đặt *bên ngoài* RestTemplate. Ví dụ, code trước kia có thể gọi RestTemplate qua một service được annotate `@Retryable`, hoặc dùng Resilience4j decorator. Khi đổi sang một adapter RestClient mới, nếu không giữ cấu trúc wrapper, chính sách resilience có thể bị mất.

Các điều cần bảo toàn:

1. Loại lỗi nào được retry: connect timeout, 503, 429 hay lỗi được hợp đồng cho phép?
2. Retry được đặt ở interceptor, service layer hay gateway?
3. Có hai lớp cùng retry sau migration không?
4. Số attempt tối đa, backoff, jitter và tổng deadline?
5. Request body có thể replay không, và HTTP method có idempotent không?
6. Giao dịch ghi dùng idempotency key hoặc cơ chế chống xử lý trùng chứ?
7. Có bulkhead/circuit breaker để ngăn upstream overload không?

**Timeout không có nghĩa server chưa xử lý POST.** Nếu response thất lạc sau khi server ghi dữ liệu, retry không có idempotency có thể gây tác động lặp. Đây là yêu cầu nghiệp vụ, không phải tính năng có thể kiểm chứng chỉ bằng việc copy request factory.

## 14. Kiểm thử tương thích theo hợp đồng, không chỉ theo cú pháp code

Một migration thành công nghĩa là **hợp đồng quan sát được** từ upstream và caller vẫn phù hợp. Cần test cả request đi ra, response đi vào, exception, timeout và telemetry.

### 14.1. Ma trận parity bắt buộc

| Nhóm | Case cần kiểm tra | Dấu hiệu PASS |
|---|---|---|
| HTTP method / URI | GET/POST/PUT/PATCH/DELETE, path/query Unicode, encoded ID | Method và raw URI tương đương theo contract |
| Headers | Authorization, tenant ID, Accept, Content-Type, correlation | Header cuối cùng đúng và không bị trùng |
| Request body | JSON, form, multipart, binary | Byte/media type và field mapping đúng |
| Response body | DTO, list generic, enum/date/time, body trống | Java object tương đương |
| Response metadata | 201 Location, 202, 204, ETag, cache | Status/headers không bị bỏ mất |
| Error handling | 400/401/403/404/409/412/422/429/503 | Cùng outcome/exception miền mong đợi |
| Transport | Proxy, redirect, TLS, connection reuse | Không đổi bất ngờ |
| Timeout | Chờ pool, connect, headers chậm, body chậm | Lỗi và thời gian phù hợp |
| Retry | Transient failure và non-idempotent command | Attempt count, backoff, deadline đúng |
| Observability | Traces, metrics, logs | Không mất dữ liệu hoặc ghi trùng |
| Tải đồng thời | Peak load, upstream slow | Pool/concurrency không bị quá tải |
| Security | SSRF, token/log redaction, cross-tenant | Không lộ dữ liệu hoặc bypass policy |

### 14.2. Kiểm thử RestClient bằng MockRestServiceServer

Spring cung cấp `MockRestServiceServer` gắn được vào `RestClient.Builder`. Ví dụ kiểm tra URI, method, header và DTO khi dùng builder từ template:

```java
RestTemplate legacy = new RestTemplate();

ClientHttpRequestInterceptor tenantInterceptor =
    (request, body, execution) -> {
        request.getHeaders().set("X-Tenant", "tenant-a");
        return execution.execute(request, body);
    };

legacy.setInterceptors(List.of(tenantInterceptor));

RestClient.Builder builder = RestClient.builder(legacy)
    .baseUrl("https://catalog.example");

MockRestServiceServer server =
    MockRestServiceServer.bindTo(builder).build();

RestClient client = builder.build();

server.expect(requestTo("https://catalog.example/api/books/b-42"))
    .andExpect(method(HttpMethod.GET))
    .andExpect(header("X-Tenant", "tenant-a"))
    .andRespond(withSuccess(
        """
        {"id":"b-42","title":"Reliable HTTP","price":125000}
        """,
        MediaType.APPLICATION_JSON
    ));

BookDto book = client.get()
    .uri("/api/books/{id}", "b-42")
    .retrieve()
    .body(BookDto.class);

assertEquals("b-42", book.id());
server.verify();
```

Đoạn test lược bỏ import/JUnit setup và giả định `BookDto` từ các ví dụ trước. Phần `.baseUrl(...)` chỉ nên dùng khi template khởi tạo trong test chưa có custom URI builder factory; khi test URI factory được sao chép, **đừng ghi đè nó** vì sẽ không kiểm chứng điều cần kiểm chứng.

`MockRestServiceServer.bindTo(builder)` có thể cấu hình request factory mock để bắt request, vì vậy test này **không chứng minh** timeout, TLS, connection reuse hoặc pool của request factory production vẫn giống nhau. Phải dùng HTTP stub server thật hoặc network fault injection cho tầng đó.

### 14.3. Test status handler và lỗi miền

Kiểm tra response 404 với error policy legacy, ví dụ error handler mặc định:

```java
RestTemplate legacy = new RestTemplate();
RestClient.Builder builder = RestClient.builder(legacy);

MockRestServiceServer server =
    MockRestServiceServer.bindTo(builder).build();
server.expect(requestTo("https://catalog.example/api/books/missing"))
    .andRespond(withStatus(HttpStatus.NOT_FOUND));

RestClient client = builder.build();

assertThrows(RestClientResponseException.class, () ->
    client.get()
        .uri("https://catalog.example/api/books/{id}", "missing")
        .retrieve()
        .body(BookDto.class)
);

server.verify();
```

Test trên chỉ xác minh behavior mặc định. Nếu legacy sử dụng custom `ResponseErrorHandler`, test phải assert đúng exception/kết quả của handler đó; không ép tất cả client phải ném exception mặc định.

### 14.4. Integration test qua HTTP server thật

Dùng WireMock, MockWebServer hoặc server thử nghiệm có kiểm soát cho:

- Server gửi headers chậm, body chậm hoặc reset giữa body.
- DNS/connection failure, TLS certificate/proxy, redirect.
- Kết nối nhàn rỗi được tái sử dụng qua nhiều call.
- Body multipart, upload lớn hoặc stream.
- Retry khi upstream trả 503/429.
- Chỉ số timeout/cancellation và số attempt thực tế.

Đừng sử dụng sleep cố định quá chặt làm assertion; CI scheduler và mạng dao động. Dùng latch/barrier, khoảng thời gian có biên hợp lý và deadline cho test để không bị treo.

## 15. Quy trình migration từng bước

### Bước 1 — Lập danh sách hành vi đang được dùng

Ngay trong phạm vi adapter/module tích hợp, ghi rõ request factory, custom URI builder factory, interceptors, initializers, converters, error handler, observation, retry, credentials, timeout và pool. Những thông tin này nên được chụp từ **cấu hình thật trong ứng dụng**, không suy đoán từ method name.

### Bước 2 — Giữ RestTemplate ổn định, tạo RestClient từ nó

Dùng:

```java
RestClient migrated = RestClient.builder(existingRestTemplate)
    .observationRegistry(observationRegistry)
    .build();
```

Khi không cần thêm observability ngay trong builder và muốn chuyển tối thiểu, dùng `RestClient.create(existingRestTemplate)`.

### Bước 3 — Di chuyển từng call site có test parity

Ưu tiên endpoint đơn giản GET/HEAD, sau đó các endpoint có headers, generic DTO, validation và thao tác ghi. Ghi nhận request/response thực từ stub và so sánh outcome cũ–mới.

### Bước 4 — Kiểm tra các trường hợp khó

Đặc biệt kiểm tra:

- 404 được chấp nhận như not found hay exception?
- 409 và 412 được ánh xạ thành conflict hay retry?
- 201/202/204 có cần body không?
- URI encoding có giữ đúng path/query?
- Token/tenant header có giữ được trong mỗi thread?
- Phản hồi body rỗng/malformed có fallback?
- Retry/circuit breaker có bị mất hoặc nhân đôi?
- Observation có phát đúng dữ liệu?

### Bước 5 — Phát hành từng phần và quan sát

So sánh request rate, error rate, p95/p99, timeout, retries, pool connections, downstream load và trace trước–sau. Có cơ chế quay lại adapter cũ nếu hợp đồng bị phá vỡ.

### Bước 6 — Chuẩn hóa cấu hình thuần RestClient

Chỉ khi phần lớn call site đã ổn định, có thể thay khởi tạo legacy bằng `RestClient.Builder` tường minh:

```java
RestClient catalog = RestClient.builder()
    .requestFactory(requestFactory)
    .uriBuilderFactory(uriFactory)
    .requestInterceptor(authInterceptor)
    .observationRegistry(observationRegistry)
    .build();
```

Đây chỉ là **khung ví dụ**: cần khai báo lại message converters, additional interceptors/initializers và error policy nếu có từ template cũ. Không dùng ví dụ tối giản này để thay thế cấu hình legacy đã được tùy biến phức tạp. Khi dựng từ đầu, chọn request factory có chủ đích và kiểm tra phiên bản Spring/Boot đang dùng.

## 16. Các sai lầm thường gặp

1. **Dùng `RestClient.create()` thay vì `RestClient.create(restTemplate)`.** Cấu hình transport và behavior có thể khác.
2. **Cho rằng copy template là deep clone.** Các thành phần/tài nguyên có thể được chia sẻ và có vòng đời riêng.
3. **Tạo client mới cho mỗi request.** Phân mảnh pool, timeout/observability và tài nguyên.
4. **Nhầm `RestClient` với reactive `WebClient`.** Migration này vẫn blocking.
5. **Bỏ qua observation registry vì template cũ có metric.** Cần xác minh/cấu hình registry riêng.
6. **Gắn trùng interceptor auth/tenant.** Có thể gửi nhiều header hoặc sai chữ ký.
7. **Đổi URI factory hoặc thêm base URL mà không test.** Có thể đổi encoding và resource path.
8. **Tưởng `exchange()` gọi error handler của `retrieve()`.** Không; callback tự chịu trách nhiệm status.
9. **Đổi `getForEntity()` sang `body()` khi cần ETag.** Mất metadata HTTP ở output adapter.
10. **Dùng `List.class` cho JSON array DTO.** Có thể mất generic element type.
11. **Retry mọi lỗi sau migration.** Có thể trùng thao tác ghi và quá tải upstream.
12. **Kiểm thử chỉ status 200.** Không bắt được regression ở 401/403/404/409/412/422, timeout và body lỗi.
13. **Thấy mock test pass rồi kết luận pooling/TLS đã giữ nguyên.** Mock request factory không đi qua mạng thật.
14. **Mặc định mọi 2xx đều có response body.** 204 và một số hợp đồng cho phép không có body.
15. **Sao chép raw error body vào log.** Rủi ro lộ token, dữ liệu riêng tư và thông tin nội bộ.

## 17. Checklist bảo toàn hành vi cần thiết

- [ ] Dùng `RestClient.create(restTemplate)` hoặc `builder(restTemplate)` cho giai đoạn chuyển từ template hiện hữu.
- [ ] Đã xác định đủ sáu nhóm cấu hình được Javadoc hỗ trợ lấy sang.
- [ ] Không giả định observation registry, custom wrapper hoặc external retry policy tự động được sao chép.
- [ ] Có test URI encoding, path/query, base URI và default variables.
- [ ] Có test Authorization, tenant, correlation, interceptor order và initializer.
- [ ] Giữ đúng JSON mapper, converter order, generic DTO và các media type cần thiết.
- [ ] Kiểm thử error handler 4xx/5xx và Problem Details có fallback.
- [ ] Nếu dùng `exchange()`, chủ động xử lý status và vòng đời response.
- [ ] Bảo toàn 201 Location, 202 Accepted, 204 No Content, ETag/If-Match.
- [ ] Test transport thật cho timeout, proxy, TLS, redirect và connection pooling.
- [ ] Không tạo trùng retry/metrics/circuit breaker khi có hai lớp wrapper.
- [ ] Bảo vệ idempotency của thao tác ghi và tổng deadline.
- [ ] Dùng client/pool dùng chung theo vòng đời ứng dụng.
- [ ] So sánh duration, error rate và retry attempts trước–sau migration.
- [ ] Không log token, URL chứa PII hoặc raw body nhạy cảm.
- [ ] Có đường rollback nếu parity test hoặc metrics production phát hiện regression.

## 18. Câu hỏi tự kiểm tra

1. `RestClient.create(restTemplate)` khác `RestClient.create()` ở đâu? Tại sao sự khác biệt này quan trọng với một client có proxy và timeout riêng?
2. Kể tên sáu nhóm cấu hình mà `RestClient.builder(restTemplate)` lấy từ template.
3. Vì sao không nên mặc định observation registry của RestTemplate được sao chép?
4. Nếu RestTemplate cũ dùng interceptor thêm Bearer token, điều gì có thể xảy ra khi builder mới thêm lại interceptor tương tự?
5. Một GET có URL path variable chứa dấu `/` và ký tự Unicode. Cần test gì để bảo toàn URI encoding?
6. Khi chuyển `getForEntity()` sang RestClient, dùng `body` hay `toEntity` nếu nghiệp vụ cần ETag? Vì sao?
7. Vì sao hai HTTP client có cùng message converters nhưng một client lại parse JSON lỗi khi truyền `List.class`?
8. Một API trả 404 dưới custom error handler legacy. Bạn cần kiểm thử behavior nào sau khi tạo RestClient từ template?
9. Tại sao `RestClient.exchange()` không nên được dùng như `retrieve()` mà không xử lý status?
10. Một POST timeout sau khi server đã xử lý thanh toán. Copy request factory có giúp retry an toàn không? Cần cơ chế gì?
11. Test bằng MockRestServiceServer đã pass. Điều gì còn phải kiểm thử bằng HTTP stub server thật?
12. Đề xuất thứ tự migration cho một hệ thống có hàng chục call site, token refresh, retry và tracing tùy biến.

## 19. Tài liệu tham khảo

- **Spring Framework — REST Clients, Migrating to RestClient:** lộ trình chuyển đổi từng bước, sử dụng `RestClient.create(restTemplate)` và các điểm khác biệt transport. https://docs.spring.io/spring-framework/reference/integration/rest-clients.html
- **Spring Framework 6.2 — RestClient Javadoc:** `create(RestTemplate)` và `builder(RestTemplate)`, sáu nhóm cấu hình kế thừa. https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/web/client/RestClient.html
- **Spring Framework 6.2 — RestClient.Builder Javadoc:** `defaultStatusHandler(ResponseErrorHandler)`, interceptors, request factory và observation registry. https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/web/client/RestClient.Builder.html
- **Spring Framework — RestTemplate Javadoc:** request factory, URI handling, message converters và error handler. https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/web/client/RestTemplate.html
- **Spring Framework — Observability Support:** cấu hình `ObservationRegistry` cho RestTemplate và RestClient. https://docs.spring.io/spring-framework/reference/6.2/integration/observability.html
- **Spring Framework — Testing REST Client Applications:** `MockRestServiceServer` và kiểm thử HTTP client. https://docs.spring.io/spring-framework/reference/testing/spring-mvc-test-client.html
- **Spring Framework — HTTP Message Conversion:** lựa chọn converter và media type. https://docs.spring.io/spring-framework/reference/web/webmvc/message-converters.html
- **RFC 9110 — HTTP Semantics:** URI/headers, response status, content negotiation và conditional requests. https://www.rfc-editor.org/rfc/rfc9110
- **RFC 9457 — Problem Details for HTTP APIs:** cấu trúc response body lỗi chuẩn. https://www.rfc-editor.org/rfc/rfc9457

**Ghi nhớ:** `RestClient.create(restTemplate)` và `RestClient.builder(restTemplate)` giúp **bắt đầu từ cấu hình legacy đã được kiểm chứng**, nhưng không phải lời bảo đảm mọi hành vi ứng dụng được sao chép tự động. Migration an toàn đòi hỏi đối chiếu **URI, headers, body, status, exception, timeout, pool, retry, telemetry và bảo mật** bằng các phép kiểm thử thực tế trước khi chuyển toàn bộ lưu lượng.
