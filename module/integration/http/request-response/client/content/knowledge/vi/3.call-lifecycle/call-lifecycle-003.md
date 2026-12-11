# Nhận status, headers, body rồi giải phóng tài nguyên

Một HTTP call chỉ hoàn tất đúng cách khi client xử lý được **status**, đọc các **header** cần thiết, tiêu thụ hoặc loại bỏ **body**, rồi giải phóng tài nguyên mà response đang giữ. Nếu chỉ lấy được một đối tượng response mà bỏ quên body stream, client có thể giữ kết nối quá lâu, làm cạn connection pool hoặc khiến các request sau bị chậm.

Trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, vòng đời response là phần nối giữa việc gửi request và trả kết quả nghiệp vụ. JDK HttpClient, Spring RestClient và Spring WebClient có API khác nhau, nhưng đều cần trả lời cùng những câu hỏi: server phản hồi thế nào, body có dạng gì, ai sở hữu body, khi nào body được xem là đã xử lý xong và điều gì xảy ra nếu việc đọc bị lỗi hoặc bị hủy?

Sau bài này, bạn có thể:

- Đọc status và headers trước khi quyết định giải mã response.
- Chọn cách đọc body phù hợp: gom vào bộ nhớ, ghi file, stream hoặc bỏ qua.
- Phân biệt response lỗi HTTP với lỗi kết nối và lỗi giải mã.
- Quản lý response body trong JDK HttpClient, Spring RestClient và Spring WebClient.
- Giải phóng stream/buffer đúng cách để kết nối được tái sử dụng và hệ thống không rò rỉ tài nguyên.

## 1. Vòng đời response từ lúc nhận đến lúc kết thúc

Một response gồm status, headers và body. Status cùng headers thường có thể được đọc ngay khi phần đầu response đến; body có thể đã có sẵn, đang được tải hoặc chưa có nội dung. Cách API trả quyền truy cập body quyết định thời điểm lời gọi hoàn tất.

~~~text
Gửi request
    |
    v
Nhận status + headers
    |
    v
Kiểm tra status, Content-Type, Content-Length, Retry-After...
    |
    v
Chọn cách xử lý body
    |---- Đọc và giải mã
    |---- Stream / ghi file
    |---- Bỏ qua có chủ đích
    |
    v
Body được tiêu thụ hoặc đóng / giải phóng
    |
    v
Trả kết quả nghiệp vụ, hoặc ánh xạ thành lỗi
    |
    v
Giải phóng tài nguyên; kết nối/stream có thể được tái sử dụng
~~~

Không phải mọi request đều có body response. Ví dụ:

- **204 No Content**: server xác nhận thành công nhưng không gửi nội dung.
- **304 Not Modified**: client dùng representation đã cache; response không mang representation mới.
- **HEAD**: server trả metadata tương ứng với GET nhưng không gửi response body.
- Một số API trả **202 Accepted** với body mô tả tác vụ nền; cũng có API trả body rỗng. Phải theo hợp đồng endpoint.

Ngược lại, response lỗi 400 hoặc 500 vẫn có thể có body chứa mã lỗi, thông báo hoặc thông tin hỗ trợ chẩn đoán. Không bỏ body lỗi một cách vô điều kiện nếu ứng dụng cần mã lỗi nghiệp vụ; cũng không giả định mọi body lỗi đều là JSON.

### Ai sở hữu response body?

Response body thường là tài nguyên có vòng đời hữu hạn. Với body đã được gom thành String, byte array hoặc object, thư viện có thể đã tiêu thụ dữ liệu trước khi trả kết quả. Với InputStream, Stream, Flux hoặc DataBuffer, việc tiêu thụ còn tiếp diễn sau khi nhận metadata. Khi đó code ứng dụng phải hoàn tất việc đọc, đóng hoặc giải phóng theo hợp đồng API.

Một nguyên tắc dễ nhớ: **mỗi body chỉ được tiêu thụ một lần**. Đọc body để log rồi đọc lại để parse thường không hoạt động vì luồng đã cạn. Nếu cần cả log và xử lý nghiệp vụ, hãy đọc một lần vào bộ đệm có giới hạn, sau đó dùng cùng dữ liệu đã đọc; không nhân đôi một body lớn chỉ để ghi log.

## 2. Đọc status và headers trước khi giải mã body

Status cho biết kết quả ở lớp HTTP. Headers cho biết cách diễn giải body và các điều kiện liên quan. Trước khi parse JSON hoặc chuyển byte thành object, hãy xác định:

1. Status có nằm trong các kết quả endpoint cho phép không?
2. Có cần xử lý đặc biệt cho 204, 304 hoặc response không có body không?
3. Content-Type có khớp với định dạng client mong đợi không?
4. Có Content-Length, Content-Encoding, Content-Disposition, ETag, Retry-After hoặc request ID cần lưu không?
5. Body có thể vượt giới hạn bộ nhớ hoặc chứa dữ liệu nhạy cảm không?

| Header | Ý nghĩa trong lúc nhận response |
| --- | --- |
| **Content-Type** | Định dạng representation, ví dụ application/json hoặc application/problem+json |
| **Content-Length** | Số byte của body nếu được cung cấp; không phải lúc nào cũng có |
| **Content-Encoding** | Cách body được mã hóa/nén, ví dụ gzip |
| **Content-Disposition** | Gợi ý cách trình bày hoặc tên file khi tải xuống |
| **ETag** | Validator của representation, hữu ích cho cache và cập nhật có điều kiện |
| **Retry-After** | Thời gian hoặc ngày giờ server đề nghị chờ trước khi thử lại |
| **WWW-Authenticate** | Thông tin challenge khi server yêu cầu xác thực |
| **Set-Cookie** | Cookie server muốn client lưu; có thể có nhiều giá trị |
| **X-Request-ID**, **traceparent** | Mã tương quan/truy vết để nối log giữa các dịch vụ |

### Xử lý header nhiều giá trị

Không nên mặc định mỗi tên header chỉ có một giá trị. Ví dụ Set-Cookie có thể xuất hiện nhiều lần và mỗi cookie có thuộc tính riêng. Nếu API cung cấp danh sách giá trị, hãy giữ nguyên từng giá trị theo quy tắc của header. Không nối mọi giá trị bằng dấu phẩy một cách tùy tiện.

Tên header không phân biệt chữ hoa/chữ thường. Khi dùng API của thư viện, ưu tiên hàm truy cập header thay vì tự chuyển map thành chuỗi. Ví dụ với JDK HttpClient:

~~~java
HttpHeaders headers = response.headers();

String contentType = headers.firstValue("Content-Type").orElse("");
List<String> cookies = headers.allValues("Set-Cookie");
Optional<String> retryAfter = headers.firstValue("Retry-After");
~~~

Nếu client cần chuyển tiếp header sang một dịch vụ khác, không sao chép toàn bộ header đầu vào một cách mù quáng. Các header hop-by-hop và header xác thực cần được xử lý theo ranh giới tin cậy; không chuyển cookie hoặc Authorization sang host khác chỉ vì chúng có trong response.

### Status quyết định cách diễn giải body

| Kết quả | Cách xử lý gợi ý |
| --- | --- |
| 200, 201 | Kiểm tra media type, giới hạn kích thước rồi giải mã representation |
| 202 | Đọc metadata/body mô tả tác vụ nếu hợp đồng API cung cấp |
| 204, 304, HEAD | Không gọi JSON parser; xử lý metadata hoặc kết quả rỗng |
| 400, 401, 403, 404, 409, 422 | Ánh xạ lỗi theo status và mã lỗi API; chỉ đọc phần body cần thiết |
| 429, 503 | Ghi nhận Retry-After nếu có; quyết định retry ở lớp chính sách |
| 500, 502, 504 | Phân loại lỗi upstream/server; không mặc định mọi thao tác đều retry được |

JDK HttpClient không tự ném exception chỉ vì server trả 404 hoặc 500. Code phải đọc statusCode(). Spring retrieve() có xử lý mặc định cho 4xx/5xx và ném exception tương ứng; WebClient cũng ánh xạ các status lỗi thành WebClientResponseException. Sự khác nhau này quan trọng khi chuyển cùng một logic giữa các thư viện.

## 3. Chọn cách nhận body theo kích thước và mục đích

Không có một cách đọc body tốt nhất cho mọi endpoint. Hãy chọn theo kích thước, kiểu nội dung, nhu cầu xử lý và khả năng giới hạn tài nguyên.

| Cách nhận | Phù hợp khi | Rủi ro/cần chú ý |
| --- | --- | --- |
| **String** | JSON/text nhỏ, cần parse ngay | Gom toàn bộ body vào heap; phải dùng charset đúng |
| **byte[]** | Payload nhị phân nhỏ hoặc cần xử lý byte trực tiếp | Bộ nhớ tăng theo kích thước body |
| **Object/DTO** | API trả JSON/XML theo schema đã biết | Cần kiểm tra status, media type, lỗi decode và validation |
| **InputStream** | Muốn đọc từng phần, giới hạn byte hoặc xử lý tuần tự | Phải đóng stream ngay cả khi parse lỗi |
| **File/Path** | Tải file lớn | Cần quản lý dung lượng đĩa, tên file, quyền và xóa file tạm |
| **Flux/Publisher** | Dữ liệu lớn hoặc stream theo thời gian | Phải tiêu thụ/hủy đúng cách, tôn trọng backpressure và giải phóng buffer |
| **Discard/release** | Endpoint không cần response body | Bỏ body phải là quyết định có chủ đích; vẫn cần status và headers |

### Đọc toàn bộ và đọc theo luồng

Với String hoặc byte[], thư viện thường phải đọc toàn bộ body trước khi trả kết quả. Cách này đơn giản và phù hợp với response nhỏ, có giới hạn. Nếu server gửi 200 MB JSON hoặc một file lớn, gom toàn bộ vào heap có thể gây áp lực bộ nhớ, tăng thời gian GC hoặc làm ứng dụng hết bộ nhớ.

Với stream, ứng dụng có thể xử lý từng phần. Tuy nhiên, streaming không tự động bảo đảm an toàn: code vẫn phải đặt giới hạn tổng byte, giới hạn thời gian, xử lý lỗi giữa chừng và đóng stream. Nếu chỉ đọc một phần rồi bỏ dở, thư viện có thể phải đóng kết nối thay vì tái sử dụng nó; hành vi cụ thể phụ thuộc transport.

### Content-Length không thay thế giới hạn đọc

Content-Length hữu ích để phát hiện payload lớn sớm, nhưng header có thể vắng mặt, đặc biệt với truyền tải theo luồng. Client cần đếm byte thực tế khi đọc và dừng khi vượt giới hạn. Nếu nội dung nén, giới hạn nên áp dụng cả với dữ liệu sau giải nén vì payload nhỏ có thể nở ra rất lớn.

Đối với JSON, kiểm tra Content-Type và charset theo hợp đồng API. application/problem+json là một kiểu JSON dùng cho lỗi có cấu trúc; đừng cố giải mã response HTML từ proxy như DTO thành công. Với file tải xuống, không dùng tên file trong Content-Disposition làm đường dẫn trực tiếp mà chưa kiểm tra ký tự, thư mục đích và quyền ghi.

## 4. Quản lý response body trong JDK HttpClient

JDK HttpClient tách việc nhận body thành BodyHandler và BodySubscriber. BodyHandler được truyền vào send() hoặc sendAsync() để quyết định kiểu body và cách tiêu thụ dữ liệu. Lựa chọn handler ảnh hưởng đến việc body được gom vào bộ nhớ, ghi ra file, trả về stream hay bị bỏ qua.

| BodyHandler | Kiểu body nhận được | Khi nên dùng |
| --- | --- | --- |
| ofString() | String | Text/JSON nhỏ, dùng charset mặc định UTF-8 hoặc chọn charset rõ ràng |
| ofByteArray() | byte[] | Payload nhị phân nhỏ có giới hạn |
| ofFile(path) | Path | Tải nội dung xuống file |
| ofInputStream() | InputStream | Đọc tuần tự hoặc áp dụng giới hạn byte |
| ofLines() | Stream<String> | Xử lý nội dung theo dòng; phải đóng stream |
| discarding() | Void | Chỉ cần status/headers và không cần body |

### Đọc response dạng stream bằng try-with-resources

Khi dùng ofInputStream(), send() có thể trả về sau khi nhận được response headers và cung cấp InputStream để ứng dụng tiếp tục đọc body. Vì thế, việc nhận được HttpResponse **không có nghĩa body đã được đọc xong**.

Ví dụ sau giới hạn số byte đọc và luôn đóng stream. Giới hạn thành công và giới hạn lỗi được tách riêng để tránh đọc một error body bất thường vào bộ nhớ:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.net.http.HttpResponse;

static byte[] readAtMost(InputStream input, int maxBytes) throws IOException {
    byte[] bytes = input.readNBytes(maxBytes + 1);
    if (bytes.length > maxBytes) {
        throw new IOException("Response body vượt giới hạn cho phép");
    }
    return bytes;
}

static void handle(HttpResponse<InputStream> response) throws IOException {
    int status = response.statusCode();
    String contentType = response.headers()
            .firstValue("Content-Type").orElse("");

    try (InputStream body = response.body()) {
        if (status == 204 || status == 304) {
            // Không có representation mới cần parse.
            return;
        }

        if (status >= 200 && status < 300) {
            byte[] bytes = readAtMost(body, 1_000_000);
            if (!contentType.startsWith("application/json")) {
                throw new IOException("Content-Type không phải JSON");
            }
            // Ví dụ giả định hợp đồng API dùng UTF-8.
            String json = new String(bytes, java.nio.charset.StandardCharsets.UTF_8);
            System.out.println("Đã nhận JSON có " + json.length() + " ký tự");
        } else {
            byte[] errorBytes = readAtMost(body, 16_384);
            // Ánh xạ status và errorBytes thành lỗi nội bộ đã được che dữ liệu.
            System.err.println("HTTP status: " + status
                    + ", error bytes: " + errorBytes.length);
        }
    }
}
~~~

Đoạn code minh họa vòng đời stream, không phải bộ giải mã JSON hoàn chỉnh. Trong ứng dụng thực, parse bằng JSON mapper, xác thực schema và không ghi body lỗi nhạy cảm ra log. Nếu vượt giới hạn, exception xảy ra bên trong try nhưng close() vẫn được gọi.

### Các handler khác và thời điểm hoàn tất

- **ofString() / ofByteArray()**: body được tiêu thụ trước khi send() trả response; thuận tiện nhưng phải giới hạn kích thước.
- **ofFile(path)**: dữ liệu được ghi xuống file; chỉ dùng file đích đã được kiểm soát, xử lý file tạm và quyền truy cập.
- **ofLines()**: trả về Stream<String>; đóng stream bằng try-with-resources sau khi xử lý.
- **discarding()**: dùng khi endpoint không cần body, ví dụ một số lệnh DELETE hoặc HEAD. Vẫn kiểm tra status và headers.
- **ofInputStream()**: đóng InputStream sau khi đọc hoặc khi quyết định hủy.

Nếu chỉ đọc một phần body rồi đóng stream, client có thể không tái sử dụng được kết nối HTTP/1.1 đó vì phần dữ liệu còn lại chưa được tiêu thụ. Khi body được đọc hết và transport cho phép, kết nối có thể trở lại trạng thái sẵn sàng tái sử dụng. Với HTTP/2, việc kết thúc hoặc hủy body giải phóng stream tương ứng; kết nối vật lý có thể vẫn phục vụ request khác.

### Xử lý bất đồng bộ và hủy request

Với sendAsync(), future hoàn tất theo body handler đã chọn. Nếu handler trả về InputStream, future có thể hoàn tất khi stream đã sẵn sàng, trong khi việc đọc stream vẫn còn ở phía ứng dụng. Vì vậy callback xử lý response phải đóng stream. Nếu tác vụ bị hủy, cần kiểm tra hành vi hủy của future và stream, không để phần xử lý nền tiếp tục giữ tài nguyên.

Nếu cần một kết quả nhỏ, hãy chọn handler gom body có giới hạn. Nếu cần stream, xác định rõ nơi nhận quyền sở hữu stream và nơi đóng nó. Không truyền InputStream đi qua nhiều tầng mà không quy định tầng nào chịu trách nhiệm đóng.

## 5. Quản lý response với Spring RestClient

RestClient là API đồng bộ dạng fluent của Spring Framework. Nó phù hợp khi ứng dụng cần gọi HTTP theo mô hình request/response đồng bộ và muốn chuyển body thành DTO thông qua HttpMessageConverter.

### retrieve() khi muốn chuyển body thành kiểu dữ liệu

Ví dụ đọc một sản phẩm:

~~~java
ResponseEntity<Product> entity = restClient.get()
        .uri("/v1/products/{id}", productId)
        .accept(MediaType.APPLICATION_JSON)
        .retrieve()
        .toEntity(Product.class);

int status = entity.getStatusCode().value();
HttpHeaders headers = entity.getHeaders();
Product product = entity.getBody();
~~~

toEntity() trả về status, headers và body đã được chuyển đổi. Với body(Product.class), ứng dụng chỉ nhận body; với toBodilessEntity(), ứng dụng nhận status và headers mà không yêu cầu DTO body. Những lựa chọn này giúp code thể hiện rõ endpoint có cần nội dung response hay không.

Mặc định, retrieve() xử lý status 4xx/5xx bằng exception thuộc họ RestClientResponseException. Có thể tùy chỉnh bằng onStatus():

~~~java
Product product = restClient.get()
        .uri("/v1/products/{id}", productId)
        .retrieve()
        .onStatus(HttpStatusCode::isError, (request, response) -> {
            throw new RemoteServiceException(
                    "Dịch vụ sản phẩm trả HTTP "
                            + response.getStatusCode().value());
        })
        .body(Product.class);
~~~

RemoteServiceException trong ví dụ là exception của ứng dụng. Nếu cần nội dung lỗi, hãy đọc có giới hạn và che dữ liệu nhạy cảm trong status handler. Không đọc response body ở handler rồi kỳ vọng converter phía sau có thể đọc lại cùng body.

### exchange() khi cần tự quyết định status và headers

exchange() cho phép truy cập request và response để viết logic theo status, headers và body:

~~~java
Product product = restClient.get()
        .uri("/v1/products/{id}", productId)
        .exchange((request, response) -> {
            int status = response.getStatusCode().value();
            HttpHeaders headers = response.getHeaders();

            if (status == 204) {
                return null;
            }
            if (status < 200 || status >= 300) {
                throw new RemoteServiceException("HTTP " + status);
            }
            return response.bodyTo(Product.class);
        });
~~~

Khi dùng exchange(), code callback chịu trách nhiệm kiểm tra status và chọn cách đọc body; cơ chế status handler mặc định của retrieve() không tự áp dụng thay cho logic đó. Spring đóng response sau khi callback kết thúc. Vì vậy, hãy đọc/chuyển đổi body ngay bên trong callback và không trả một stream phụ thuộc vào response đã đóng ra ngoài callback.

### Khi nào chọn toBodilessEntity()?

Với endpoint trả 204 hoặc thao tác chỉ cần biết status/headers, hãy dùng cách nhận response không body:

~~~java
ResponseEntity<Void> result = restClient.delete()
        .uri("/v1/products/{id}", productId)
        .retrieve()
        .toBodilessEntity();

if (result.getStatusCode().is2xxSuccessful()) {
    // Xóa thành công theo hợp đồng API.
}
~~~

Không gọi body(String.class) chỉ để nhận một chuỗi rỗng khi endpoint không trả nội dung. Việc mô tả đúng ý định giúp code tránh parse không cần thiết và làm rõ trách nhiệm xử lý response.

## 6. Quản lý response với Spring WebClient

WebClient là API reactive, thường được dùng với Reactor và transport không đồng bộ. Body có thể được chuyển thành Mono<T> hoặc Flux<T>. Một điểm khác biệt quan trọng: tạo Mono/Flux chưa có nghĩa request đã chạy; publisher chỉ thực thi khi có subscriber.

### retrieve() cho luồng xử lý thông thường

~~~java
Mono<Product> product = webClient.get()
        .uri("/v1/products/{id}", productId)
        .accept(MediaType.APPLICATION_JSON)
        .retrieve()
        .onStatus(HttpStatusCode::isError, response ->
                response.bodyToMono(String.class)
                        .defaultIfEmpty("")
                        .map(body -> new RemoteServiceException(
                                "HTTP " + response.statusCode().value()
                                        + ": " + sanitize(body))))
        .bodyToMono(Product.class);
~~~

Trong ví dụ, body lỗi được tiêu thụ trong onStatus() rồi ánh xạ thành exception của ứng dụng. Body thành công được giải mã thành Product. Hàm sanitize() là bước lọc nội dung trước khi đưa thông tin vào thông báo lỗi/log; không nên đưa token, cookie hoặc dữ liệu cá nhân vào exception message.

Một số lựa chọn thường dùng:

| API | Kết quả | Mục đích |
| --- | --- | --- |
| bodyToMono(Product.class) | Mono<Product> | Một object hoặc không có phần tử |
| bodyToFlux(Product.class) | Flux<Product> | Nhiều phần tử, xử lý tuần tự theo demand |
| toEntity(Product.class) | Mono<ResponseEntity<Product>> | Cần cả status, headers và body |
| toBodilessEntity() | Mono<ResponseEntity<Void>> | Cần metadata, không cần body |
| bodyToMono(byte[].class) | Mono<byte[]> | Payload byte nhỏ, có giới hạn |

Các API gom body như String, byte[] hoặc một DTO thường phù hợp với response có kích thước được kiểm soát. Với response lớn, dùng Flux/stream và cấu hình giới hạn bộ nhớ của codec phù hợp. Không gọi collectList() cho một luồng không giới hạn hoặc quá lớn chỉ để tiện xử lý.

### exchangeToMono() và exchangeToFlux() khi cần rẽ nhánh theo status

Khi logic cần đọc status và headers trước rồi mới quyết định giải mã, dùng exchangeToMono() hoặc exchangeToFlux():

~~~java
Mono<Product> product = webClient.get()
        .uri("/v1/products/{id}", productId)
        .exchangeToMono(response -> {
            int status = response.statusCode().value();
            HttpHeaders headers = response.headers().asHttpHeaders();

            if (status == 204) {
                return response.releaseBody().then(Mono.empty());
            }
            if (response.statusCode().is2xxSuccessful()) {
                return response.bodyToMono(Product.class);
            }
            return response.createException()
                    .flatMap(error -> Mono.error(error));
        });
~~~

Callback có thể đọc headers, kiểm tra status và chọn cách chuyển body. Khi publisher trả về từ callback hoàn tất, WebClient tự giải phóng phần body còn chưa được tiêu thụ. Nếu muốn giải phóng rõ ràng trước khi trả kết quả rỗng, có thể gọi releaseBody() như ví dụ. Đừng trả một ClientResponse ra ngoài để đọc tùy ý sau khi callback kết thúc.

### Publisher phải có người tiêu thụ

Đây là một khác biệt quan trọng so với API đồng bộ:

~~~java
Mono<Product> result = webClient.get()
        .uri("/v1/products/{id}", productId)
        .retrieve()
        .bodyToMono(Product.class);

// Request chạy khi publisher được subscribe.
result.subscribe(this::handleProduct, this::handleError);
~~~

Trong ứng dụng Spring WebFlux, thông thường hãy **trả publisher** cho framework để nó quản lý subscription. Trong service reactive, nối tiếp publisher bằng map, flatMap, onErrorResume thay vì gọi block() hoặc subscribe() thủ công ở giữa pipeline. block() trên event loop có thể chặn thread phục vụ nhiều request; subscribe() tách luồng xử lý khỏi pipeline khiến việc theo dõi lỗi, cancellation và vòng đời khó kiểm soát.

### Khi xử lý DataBuffer trực tiếp

Các decoder chuẩn của Spring thường quản lý buffer khi chuyển body thành DTO hoặc kiểu dữ liệu thông dụng. Nếu ứng dụng nhận trực tiếp DataBuffer từ bodyToFlux(DataBuffer.class) hoặc làm việc ở tầng connector, cần giải phóng buffer sau khi xử lý. Một số transport sử dụng pooled/direct buffer; không giải phóng đúng có thể gây rò rỉ bộ nhớ ngoài heap.

Ví dụ khái niệm:

~~~java
Flux<DataBuffer> buffers = response.bodyToFlux(DataBuffer.class);

Mono<Void> processing = buffers.doOnNext(buffer -> {
    try {
        // Đọc/ghi buffer trong phạm vi xử lý này.
    } finally {
        DataBufferUtils.release(buffer);
    }
}).doOnDiscard(DataBuffer.class, DataBufferUtils::release)
  .then();
~~~

Đây là minh họa quyền sở hữu buffer; code thực tế phải xử lý đúng trường hợp downstream giữ buffer, chuyển quyền sở hữu hoặc hủy publisher. Không giải phóng buffer trước khi thao tác bất đồng bộ đã hoàn tất. Nếu có thể, ưu tiên bodyToMono(Dto.class) hoặc bodyToFlux(Dto.class) để decoder chuẩn quản lý vòng đời buffer.

## 7. Điều gì xảy ra nếu đọc body lỗi hoặc bị hủy?

Một response có thể bị gián đoạn trong khi đọc:

- Server đóng kết nối trước khi gửi hết body.
- Read timeout xảy ra giữa chừng.
- JSON/XML malformed hoặc charset không hợp lệ.
- Body vượt giới hạn kích thước.
- Người dùng hủy request hoặc client hết deadline.
- Downstream reactive hủy subscription vì không còn cần dữ liệu.

Hãy phân biệt ba loại lỗi:

| Loại lỗi | Ví dụ | Có HTTP response không? |
| --- | --- | --- |
| **HTTP status lỗi** | 404, 429, 503 | Có; status và headers đã nhận |
| **Transport/network** | DNS failure, TLS error, connection reset, timeout trước khi nhận response | Có thể không |
| **Body/decode** | JSON sai cấu trúc, body bị cắt, charset/decompress lỗi | Thường đã nhận status/headers, nhưng body không hoàn tất |

Không biến mọi lỗi thành một thông báo “HTTP 500”. Nếu client nhận 200 rồi body bị cắt, đó là response không hoàn chỉnh; không phải server đã trả status 500. Giữ lại status, request ID và loại lỗi để chẩn đoán đúng.

### Dọn dẹp phải chạy cả khi có exception

Với API đồng bộ, dùng try-with-resources cho stream hoặc resource có close(). Không đặt close() chỉ ở cuối nhánh thành công; nếu parser ném exception, tài nguyên vẫn phải được đóng.

Với reactive API, nối logic xử lý trong cùng publisher và để cancellation truyền ngược xuống nguồn. Nếu tự quản lý DataBuffer, phải giải phóng cả trong nhánh lỗi và hủy theo đúng quyền sở hữu. Không tạo subscription phụ để đọc body rồi bỏ qua kết quả hoặc lỗi của nó.

### Không retry khi response cũ còn giữ tài nguyên

Nếu quyết định retry, trước tiên hãy đóng/tiêu thụ response hiện tại. Sau đó mới chờ backoff và gửi request mới. Điều này tránh giữ một stream hoặc connection trong suốt thời gian chờ. Cũng phải kiểm tra request có thể phát lại body không: một file stream hoặc publisher một lần không nhất thiết có thể được gửi lại.

Retry vẫn cần idempotency và deadline tổng. Việc đóng response chỉ giải phóng tài nguyên; nó không chứng minh server chưa thực hiện thao tác nghiệp vụ.

## 8. Giải phóng body giúp tái sử dụng kết nối

HTTP client thường tái sử dụng kết nối để giảm chi phí DNS, TCP và TLS. Khả năng tái sử dụng phụ thuộc transport, giao thức, chính sách pool và tình trạng kết nối. Việc xử lý response body là một phần của vòng đời kết nối.

### HTTP/1.1

Với HTTP/1.1, nếu body của response chưa được đọc hết, client không thể tùy tiện bắt đầu một response khác trên cùng kết nối như thể phần body cũ không tồn tại. Client có thể phải tiếp tục đọc bỏ phần còn lại hoặc đóng kết nối. Đóng stream sớm có thể khiến kết nối đó bị loại khỏi pool.

### HTTP/2 và HTTP/3

HTTP/2 và HTTP/3 multiplex nhiều stream trên một kết nối. Khi một response body được tiêu thụ hoặc hủy đúng cách, stream tương ứng có thể kết thúc và giải phóng tài nguyên để các stream khác tiếp tục. Điều đó không có nghĩa ứng dụng có thể bỏ qua body: stream chưa được giải phóng vẫn có thể chiếm tài nguyên hoặc ảnh hưởng điều khiển luồng.

### Các quy tắc thực hành

1. Dùng một HTTP client được tái sử dụng lâu dài khi thư viện/transport hỗ trợ pooling; không tạo client mới cho từng request nếu không có lý do.
2. Tiêu thụ body đến hết nếu cần dữ liệu và muốn transport có cơ hội tái sử dụng kết nối.
3. Đóng stream khi dừng sớm; chấp nhận rằng kết nối có thể bị loại bỏ thay vì cố giữ một response chưa hoàn tất.
4. Với endpoint không cần body, chọn handler bỏ qua hoặc API bodiless/release phù hợp.
5. Đặt giới hạn số request đồng thời, kích thước body và thời gian xử lý; connection pool không thay thế các giới hạn này.
6. Quan sát số kết nối đang dùng, thời gian chờ pool, lỗi timeout và tỷ lệ response bị hủy để phát hiện rò rỉ.

Không thể khẳng định mọi lần đóng body đều giữ lại kết nối hoặc mọi lần đọc hết đều chắc chắn tái sử dụng được. Server có thể gửi Connection: close, idle timeout có thể hết, proxy có thể ngắt kết nối hoặc transport có thể quyết định loại bỏ kết nối lỗi.

## 9. Thiết kế một hàm xử lý response có trách nhiệm rõ ràng

Một lớp client dễ bảo trì nên tách các trách nhiệm:

- **Transport**: gửi request và nhận response.
- **Response inspection**: đọc status, headers, request ID và xác định body có được mong đợi không.
- **Body decoding**: giải mã theo Content-Type và schema, có giới hạn kích thước.
- **Error mapping**: ánh xạ status/error payload thành lỗi nghiệp vụ hoặc lỗi tích hợp.
- **Resource lifecycle**: đảm bảo stream/buffer được tiêu thụ, đóng hoặc giải phóng.
- **Observability**: ghi nhận thời lượng, status, kích thước và lỗi mà không làm lộ dữ liệu nhạy cảm.

Không nên để mọi tầng cùng đọc một body. Ví dụ, tầng logging đọc body trước, tầng decoder đọc lại sau sẽ gây lỗi stream đã cạn. Thay vào đó, tầng sở hữu response đọc một lần rồi chuyển object hoặc dữ liệu đã giới hạn cho tầng tiếp theo.

### Kết quả nội bộ nên giữ đủ thông tin

Một kiểu kết quả tích hợp có thể bao gồm:

| Trường | Mục đích |
| --- | --- |
| statusCode | Phân biệt kết quả HTTP |
| requestId / traceId | Tra cứu log giữa client, gateway và server |
| headers đã chọn lọc | Giữ ETag, Retry-After, Content-Type hoặc metadata cần thiết |
| data | DTO hoặc nội dung đã được kiểm tra |
| duration | Thời gian thực hiện call |
| errorCategory | Phân biệt HTTP, network, timeout và decode |

Không cần giữ toàn bộ headers hoặc raw body nếu nghiệp vụ không dùng đến. Việc lưu dữ liệu ít và có chọn lọc giúp tránh vô tình đưa cookie, token, thông tin cá nhân hoặc payload lớn vào log và cache.

## 10. Kiểm thử vòng đời response

Một HTTP client cần được kiểm tra cả dữ liệu trả về lẫn việc giải phóng tài nguyên. Các ca kiểm thử nên mô phỏng:

| Tình huống | Điều cần xác minh |
| --- | --- |
| 200 JSON hợp lệ | Đọc đúng status, headers, charset và DTO |
| 201 kèm Location | Giữ URI tài nguyên mới |
| 202 có body tác vụ | Không coi Accepted là nghiệp vụ đã hoàn tất |
| 204, 304 và HEAD | Không gọi parser body không cần thiết |
| 400/422 với JSON lỗi | Ánh xạ lỗi và đọc body một lần |
| 500 trả HTML hoặc body rỗng | Không giả định mọi lỗi đều là JSON |
| 429 kèm Retry-After | Lưu metadata và thực hiện chính sách retry ở lớp phù hợp |
| Body rất lớn hoặc không có Content-Length | Giới hạn byte thực tế, không gom vô hạn vào heap |
| Body bị ngắt giữa chừng | Báo lỗi body/transport đúng loại và đóng tài nguyên |
| Stream chỉ đọc một phần | Xác minh stream được đóng và không rò rỉ connection |
| Reactive subscriber hủy giữa chừng | Hủy upstream và giải phóng DataBuffer |
| Nhiều Set-Cookie | Giữ các giá trị riêng biệt |
| Server đóng kết nối sau response | Client phục hồi theo chính sách transport |
| Gọi lặp lại với pool nhỏ | Không tăng vô hạn số stream/kết nối đang giữ |

Có thể dùng mock HTTP server để điều khiển status, headers, body, độ trễ và việc ngắt kết nối. Với Spring, kiểm thử cả đường retrieve() và exchange() vì chúng có quy tắc xử lý status khác nhau. Với WebClient, cần kiểm thử cả publisher hoàn tất bình thường và publisher bị cancel.

## 11. Checklist trước khi đưa response handling vào production

1. Đã xác định các status endpoint có thể trả về, gồm cả 204/304 và lỗi?
2. Đã đọc các header cần thiết trước khi body bị tiêu thụ?
3. Có kiểm tra Content-Type, charset và schema trước khi decode?
4. Có giới hạn kích thước body, kể cả body lỗi và dữ liệu sau giải nén?
5. Có chọn đúng cách nhận body: DTO, String, byte array, stream, file hay discard?
6. Với stream đồng bộ, có close() trong mọi nhánh thành công và lỗi?
7. Với RestClient exchange(), body đã được xử lý trong callback trước khi response đóng?
8. Với WebClient, publisher được nối vào pipeline và có xử lý cancellation?
9. Nếu dùng DataBuffer trực tiếp, quyền sở hữu và thời điểm release đã rõ?
10. Response được tiêu thụ/đóng trước khi retry hoặc trả quyền điều khiển cho caller?
11. Log có status, thời lượng, request ID và loại lỗi nhưng đã che dữ liệu nhạy cảm?
12. Có kiểm thử body lớn, body bị cắt, timeout, cancel và connection pool?

### Tự kiểm tra

1. JDK HttpClient dùng BodyHandlers.ofInputStream(). send() đã trả HttpResponse thì body đã được đọc hết chưa?
2. Một endpoint trả 204 nhưng code luôn gọi JSON decoder. Cần thay đổi cách xử lý thế nào?
3. Vì sao đọc Set-Cookie bằng một giá trị duy nhất có thể làm mất thông tin?
4. RestClient retrieve() và exchange() khác nhau thế nào trong việc xử lý status lỗi?
5. WebClient trả về Mono<Product> nhưng không có subscriber. Request đã chắc chắn được thực hiện chưa?
6. Một WebClient pipeline nhận DataBuffer trực tiếp. Điều gì có thể xảy ra nếu không release buffer?
7. Client chỉ đọc 1 KB đầu của response 20 MB rồi đóng stream. Có thể bảo đảm kết nối được tái sử dụng không?

**Đáp án gợi ý:** (1) Chưa; với handler này, ứng dụng còn phải đọc và đóng InputStream. (2) Xử lý status/body rỗng trước, dùng API không body hoặc không gọi decoder. (3) Một response có thể có nhiều Set-Cookie; phải giữ từng giá trị. (4) retrieve() có xử lý mặc định 4xx/5xx và cho phép tùy chỉnh bằng onStatus; exchange() giao việc kiểm tra status cho callback. (5) Chưa; publisher reactive chạy khi được subscribe. (6) Có thể rò rỉ pooled/direct memory. (7) Không; đóng sớm có thể khiến transport loại bỏ kết nối, tùy giao thức và triển khai.

### Tài liệu tham khảo

- [Java SE — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): các cách nhận và tiêu thụ response body.
- [Java SE — HttpResponse](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.html): status, headers và body của response.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): RestClient, WebClient và cách trao đổi response.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html): xử lý response reactive và body.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): status, headers và ngữ nghĩa response HTTP.

Xử lý response chỉ hoàn tất khi ứng dụng đã lấy đủ thông tin cần thiết và kết thúc quyền sở hữu body. Làm rõ bước này giúp HTTP client trả kết quả chính xác, tránh rò rỉ tài nguyên và duy trì khả năng phục vụ ổn định khi có nhiều request đồng thời.
