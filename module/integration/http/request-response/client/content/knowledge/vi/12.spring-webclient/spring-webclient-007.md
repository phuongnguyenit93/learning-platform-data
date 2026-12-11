# ExchangeFilterFunction và xử lý xuyên suốt lời gọi

Khi ứng dụng gọi nhiều HTTP API bằng **Spring WebClient**, một số việc lặp lại ở hầu hết lời gọi: gắn mã tương quan, thêm thông tin xác thực, quan sát status và thời gian thực thi, che dữ liệu nhạy cảm trong log, xử lý lỗi mạng và áp dụng chính sách retry. Nếu đặt toàn bộ logic đó vào từng method GET/POST, code dễ không nhất quán và khó kiểm thử.

**ExchangeFilterFunction** là điểm mở rộng cho các mối quan tâm xuyên suốt (*cross-cutting concerns*) trong pipeline WebClient. Filter có thể nhìn thấy request, tạo request mới với header hoặc attribute bổ sung, gọi tầng tiếp theo, rồi quan sát hoặc biến đổi response. Bài thuộc chương **Spring WebClient** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, đặt kỹ thuật filter trong mục tiêu thiết kế HTTP client đáng tin cậy: đúng ngữ nghĩa URI, header, xác thực, timeout, retry, quản lý kết nối và kiểm thử sự cố mạng.

Sau bài này, bạn có thể:

1. Giải thích chính xác chữ ký, phạm vi và thời điểm thực thi của ExchangeFilterFunction.
2. Tạo, đăng ký, sắp xếp filter và phân biệt filter với xử lý body hoặc nghiệp vụ.
3. Cài đặt filter gắn correlation ID, bearer token và log status/latency mà không block event loop.
4. Phân biệt thời điểm nhận response headers với thời điểm đọc xong body.
5. Dùng Reactor Context thay cho ThreadLocal khi mang dữ liệu xuyên các thao tác reactive.
6. Xử lý HTTP status, network error, retry và cancellation đúng tầng, tránh tiêu thụ body hai lần.
7. Kiểm thử filter bằng ExchangeFunction giả lập và một số ca tích hợp mạng bất thường.

## 1. Filter đứng ở đâu trong vòng đời một lời gọi?

WebClient được xây trên một **ExchangeFunction** thực hiện trao đổi HTTP. ExchangeFilterFunction nhận request và một ExchangeFunction đại diện cho phần chuỗi còn lại:

~~~java
@FunctionalInterface
public interface ExchangeFilterFunction {
    Mono<ClientResponse> filter(
            ClientRequest request,
            ExchangeFunction next);
}
~~~

Đây là hình dạng API cốt lõi, được lược bỏ các default/static method khác để dễ đọc. Các kiểu đến từ package «org.springframework.web.reactive.function.client» và Reactor «Mono».

Một filter có thể thực hiện ba việc:

- **Trước khi gọi next:** đọc method/URI/header; tạo ClientRequest mới có metadata, token hoặc correlation ID.
- **Chuyển tiếp:** gọi «next.exchange(request)» để tiếp tục chuỗi filter rồi tới connector HTTP.
- **Sau khi nhận kết quả:** dùng toán tử Reactor quan sát ClientResponse hoặc xử lý lỗi đã phát sinh từ các tầng bên dưới.

~~~text
Caller: webClient.get().retrieve().bodyToMono(Product.class)
                            |
                            v
                   Filter A: correlation ID
                            |
                            v
                   Filter B: authentication
                            |
                            v
                   Filter C: request/response metadata
                            |
                            v
                      ExchangeFunction
                            |
                            v
                    HTTP connector / server
                            |
                    ClientResponse (status,
                         headers, body stream)
                            |
                 C -> B -> A: response quay về
                            |
                            v
                 retrieve() xử lý status
                            |
                            v
                   bodyToMono(Product.class)
                            |
                            v
                         Subscriber
~~~

**Lưu ý về lazy execution:** xây dựng WebClient hoặc một «Mono<Product>» chưa gửi request. Lời gọi HTTP thực sự xảy ra khi publisher được subscribe, thường do Spring WebFlux framework hoặc tầng gọi chịu trách nhiệm. Với mỗi subscription độc lập, chuỗi filter có thể được thực thi lại; đừng xem filter như một hàm chỉ chạy một lần lúc tạo WebClient.

## 2. ClientRequest, ClientResponse và ExchangeFunction

| Đối tượng | Vai trò | Cách dùng trong filter |
| --- | --- | --- |
| **ClientRequest** | Request đã mô tả method, URL, headers, cookies, attributes, body inserter | Đọc metadata; tạo bản sửa đổi qua ClientRequest.from(request) |
| **ClientResponse** | Response có status, headers và body được tiêu thụ theo pipeline | Kiểm tra status/header; giữ nguyên body trừ khi thực sự sở hữu việc giải mã |
| **ExchangeFunction** | Hàm trao đổi ClientRequest thành Mono<ClientResponse> | Gọi next.exchange(...) đúng một lần cho một lượt thử thông thường |
| **ExchangeFilterFunction** | Hàm bọc một ExchangeFunction | Tái sử dụng cho logging, authentication, correlation, metrics |
| **WebClient.Builder** | Điểm đăng ký các filter | filter(...), filters(...), exchangeFunction(...) khi test |

«ClientRequest» có mô hình bất biến: không gọi request.headers().set(...) như thể nó là request mutable. Thay vào đó:

~~~java
ClientRequest updated = ClientRequest.from(request)
        .headers(headers -> headers.set("X-Request-ID", requestId))
        .build();

return next.exchange(updated);
~~~

«ClientRequest.from(request)» giữ các thành phần có sẵn như method, URL, body inserter và metadata để tiếp tục sửa đổi. Dùng «headers(...)» khi cần thay đổi nhiều header hoặc «header(...)» khi thêm giá trị. Với header chỉ nên có một giá trị logic, «headers(h -> h.set(...))» làm rõ ý định thay thế.

Filter chỉ quan sát được phần bên dưới mà nó bao quanh. Một lỗi được «retrieve()» tạo ra khi kiểm tra status **sau khi** filter đã trả ClientResponse không tự trở thành tín hiệu lỗi của «next.exchange(...)». Đây là điểm quan trọng khi đặt logging và retry.

### Các factory method của ExchangeFilterFunction

Ngoài việc tự viết lambda có hai tham số, API còn có các phương thức tiện ích:

~~~java
ExchangeFilterFunction addClientHeader =
        ExchangeFilterFunction.ofRequestProcessor(request ->
                Mono.just(ClientRequest.from(request)
                        .headers(headers ->
                                headers.set("X-Client", "catalog-service"))
                        .build()));

ExchangeFilterFunction observeStatus =
        ExchangeFilterFunction.ofResponseProcessor(response -> {
            // Chỉ đọc metadata; không tiêu thụ response body.
            System.out.println("HTTP status: "
                    + response.statusCode().value());
            return Mono.just(response);
        });

ExchangeFilterFunction combined =
        addClientHeader.andThen(observeStatus);
~~~

- **ofRequestProcessor(...)** phù hợp khi chỉ cần xử lý request trước lúc gửi.
- **ofResponseProcessor(...)** phù hợp để quan sát/chỉnh response sau tầng dưới, nhưng vẫn phải giữ nguyên quyền sở hữu body.
- **andThen(...)** ghép hai filter thành chuỗi có thứ tự; hữu ích khi tạo các bộ filter dùng chung.

Những factory này không yêu cầu subscribe thủ công. Processor vẫn phải trả «Mono<ClientRequest>» hoặc «Mono<ClientResponse>» theo đúng kiểu mà API yêu cầu.

## 3. Đăng ký nhiều filter và hiểu thứ tự thực thi

~~~java
import org.springframework.web.reactive.function.client.WebClient;

WebClient webClient = WebClient.builder()
        .baseUrl("https://api.example.com")
        .filter(correlationIdFilter())
        .filter(bearerAuthenticationFilter(tokenProvider))
        .filter(metadataFilter())
        .build();
~~~

Ba hàm trên là factory do ứng dụng định nghĩa; ví dụ chi tiết sẽ xuất hiện ở các phần tiếp theo. Filter được thêm theo thứ tự đăng ký. Khi request đi ra, thứ tự là **correlation -> authentication -> metadata -> HTTP**; response quay về qua **metadata -> authentication -> correlation**.

Nếu cần chỉnh danh sách filter sẵn có:

~~~java
WebClient configured = WebClient.builder()
        .baseUrl("https://api.example.com")
        .filter(correlationIdFilter())
        .filters(filters -> filters.add(metadataFilter()))
        .build();
~~~

«filters(...)» cho phép thao tác với danh sách filter của builder; việc thay đổi thứ tự hoặc xóa filter ở đây có thể thay đổi kết quả nghiệp vụ và observability. Sau khi gọi «build()», WebClient đã tạo có cấu hình cố định. Khi cần biến thể, dùng «webClient.mutate()» để lấy một builder mới rồi build thành một client khác.

### Thứ tự nào hợp lý?

Một thứ tự phổ biến:

1. **Correlation/trace filter:** tạo hoặc lấy ID để filter khác có thể dùng trong log.
2. **Authentication filter:** gắn credential dành cho đúng đích.
3. **Metadata/observation filter:** ghi method, route, status và duration theo chính sách.
4. **Connector:** thực hiện network I/O.

Đây không phải quy tắc tuyệt đối. Nếu filter quan sát cần đo cả thời gian lấy token bất đồng bộ, nó phải bao quanh filter xác thực. Nếu muốn log metadata sau khi token đã gắn, metadata filter phải nằm phía trong auth filter; tuy nhiên **không được log token**. Hãy kiểm tra thứ tự thật bằng test, vì việc đổi thứ tự có thể ảnh hưởng kết quả mà code vẫn biên dịch.

## 4. Ví dụ filter gắn correlation ID bằng Reactor Context

Trong pipeline reactive, request có thể đi qua nhiều thread. Không nên dựa vào «ThreadLocal» hoặc MDC thuần để mang request ID xuyên suốt, vì các toán tử bất đồng bộ không bảo đảm chạy trên cùng một thread. **Reactor Context** là nơi truyền metadata theo subscription.

~~~java
import java.util.UUID;

import org.springframework.web.reactive.function.client.ClientRequest;
import org.springframework.web.reactive.function.client.ExchangeFilterFunction;

import reactor.core.publisher.Mono;

static ExchangeFilterFunction correlationIdFilter() {
    return (request, next) -> Mono.deferContextual(context -> {
        String id = context.getOrDefault(
                "correlationId",
                UUID.randomUUID().toString());

        ClientRequest updated = ClientRequest.from(request)
                .headers(headers ->
                        headers.set("X-Correlation-ID", id))
                .build();

        return next.exchange(updated);
    });
}
~~~

Khi gọi API, tầng điều phối có thể đặt ID vào Context:

~~~java
Mono<String> result = webClient.get()
        .uri("/v1/products/{id}", 42)
        .retrieve()
        .bodyToMono(String.class)
        .contextWrite(context ->
                context.put("correlationId", "req-42"));
~~~

«Mono.deferContextual(...)» đọc Context **khi subscribe**, nên dữ liệu không bị trộn giữa hai request chạy đồng thời. Đoạn trên tạo UUID khi context không có giá trị. Trong hệ thống thực, chỉ tiếp nhận correlation ID từ nguồn tin cậy hoặc kiểm tra định dạng/độ dài trước khi đưa vào header và log.

**Phân biệt các cơ chế metadata:**

| Cơ chế | Phạm vi | Khi dùng |
| --- | --- | --- |
| Reactor **Context** | Dữ liệu theo subscriber/pipeline | Trace ID, security context, request ID xuyên async |
| **ClientRequest.attributes()** | Metadata gắn với một ClientRequest | Cấu hình một lời gọi mà filter cùng chuỗi đọc được |
| HTTP **header** | Dữ liệu gửi qua mạng | Correlation ID, traceparent, Authorization |
| **MDC/ThreadLocal** | Theo thread | Logging truyền thống; cần bridge tự động phù hợp trong reactive |

Attributes chỉ là dữ liệu nội bộ giữa các thành phần trong cùng pipeline, **không tự được gửi qua HTTP**. Context cũng không tự xuất hiện trong header: filter phải chủ động lấy từ Context và gắn vào request. Với hệ thống dùng Micrometer Tracing/OpenTelemetry, ưu tiên cơ chế propagation chuẩn thay vì tự thiết kế quy ước trace header không tương thích.

## 5. Filter xác thực: gắn token mà không chặn event loop

Một filter xác thực thường nhận token hiện tại và gắn vào header «Authorization». Với token lấy từ dịch vụ bất đồng bộ, không dùng «block()» trong filter:

~~~java
import org.springframework.web.reactive.function.client.ClientRequest;
import org.springframework.web.reactive.function.client.ExchangeFilterFunction;
import reactor.core.publisher.Mono;

// tokenProvider.accessToken() trả Mono<String> chứa token hợp lệ.
static ExchangeFilterFunction bearerAuthenticationFilter(
        TokenProvider tokenProvider) {
    return (request, next) ->
            tokenProvider.accessToken()
                    .flatMap(token -> {
                        ClientRequest updated = ClientRequest.from(request)
                                .headers(headers ->
                                        headers.setBearerAuth(token))
                                .build();
                        return next.exchange(updated);
                    });
}
~~~

«TokenProvider» là abstraction của ứng dụng; implementation cần xử lý caching, làm mới token, hết hạn và lỗi xác thực theo hợp đồng. Khi provider trả lỗi, filter phát tín hiệu lỗi và request **không được gửi**. Không tự subscribe trong filter; dùng flatMap để kết nối việc lấy token với việc gọi HTTP.

### Phạm vi host và thông tin nhạy cảm

Filter có thể áp dụng cho mọi request của một WebClient. Nếu WebClient cho phép gửi đến nhiều host hoặc theo redirect khác authority, phải kiểm soát host được phép nhận token. Một thiết kế đơn giản là tạo WebClient chuyên dụng cho một API có baseUrl cố định, kiểm soát request URI đầu vào và chính sách redirect.

Không log «Authorization», «Cookie», «Proxy-Authorization», token hoặc body chứa dữ liệu cá nhân. Nếu dùng Spring Security OAuth2 Client, ưu tiên filter/tích hợp OAuth2 chính thức có quản lý authorized client và refresh phù hợp thay vì tự viết vòng đời token trong mỗi filter.

### Basic authentication

Để thêm Basic theo credential đã được cung cấp an toàn:

~~~java
ExchangeFilterFunction basicAuth = (request, next) -> {
    ClientRequest updated = ClientRequest.from(request)
            .headers(headers ->
                    headers.setBasicAuth(username, password))
            .build();
    return next.exchange(updated);
};
~~~

Basic sử dụng Base64 để biểu diễn credential, không tự mã hóa bí mật. Chỉ dùng qua HTTPS với certificate/hostname được xác minh. Không đặt username/password cố định trực tiếp trong source code.

Spring cũng có factory sẵn «ExchangeFilterFunctions.basicAuthentication(username, password)» cho trường hợp Basic đơn giản. Hãy chọn cơ chế thư viện hỗ trợ khi nó đáp ứng đúng yêu cầu thay vì tự sao chép xử lý credential ở nhiều nơi.

## 6. Filter quan sát method, URI, status và lỗi network

Một filter metadata hữu ích có thể ghi nhận thông tin không nhạy cảm mà không đọc body. Ví dụ sau đo thời gian từ subscribe đến khi **ClientResponse có mặt** hoặc đến khi trao đổi thất bại:

~~~java
import java.util.concurrent.TimeUnit;

import org.springframework.web.reactive.function.client.ExchangeFilterFunction;
import reactor.core.publisher.Mono;

static ExchangeFilterFunction metadataFilter() {
    return (request, next) -> Mono.defer(() -> {
        long start = System.nanoTime();

        return next.exchange(request)
                .doOnNext(response -> {
                    long millis = TimeUnit.NANOSECONDS.toMillis(
                            System.nanoTime() - start);
                    // Thay bằng structured logger/metrics của ứng dụng.
                    System.out.printf("HTTP method=%s status=%d elapsedMs=%d%n",
                            request.method(),
                            response.statusCode().value(),
                            millis);
                })
                .doOnError(error -> {
                    // Không log raw URI/query, headers hoặc body nhạy cảm.
                    System.err.println("HTTP exchange failed: "
                            + error.getClass().getSimpleName());
                })
                .doFinally(signal -> {
                    // Bao gồm COMPLETE, ERROR hoặc CANCEL của Mono exchange.
                    // Không xem đây là tín hiệu đã đọc xong body.
                });
    });
}
~~~

**Điểm dễ sai nhất:** «next.exchange(request)» phát ClientResponse khi metadata response có sẵn. **Body chưa nhất thiết được tiêu thụ.** Vì vậy latency của filter ví dụ trên gần với **thời gian tới response headers**, không phải toàn bộ thời gian tải file, giải mã JSON hay ghi response stream ra đĩa. «doFinally» gắn vào Mono<ClientResponse> cũng chỉ phản ánh vòng đời Mono đó; nó không biết khi nào body publisher downstream kết thúc.

Nếu cần latency **end-to-end** của một method nghiệp vụ, đo trên publisher **sau khi giải mã body**:

~~~java
Mono<Product> call = Mono.defer(() -> {
    long start = System.nanoTime();
    return webClient.get()
            .uri("/v1/products/{id}", 42)
            .retrieve()
            .bodyToMono(Product.class)
            .doFinally(signal -> {
                long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
                        System.nanoTime() - start);
                recordCallDuration(elapsedMs, signal);
            });
});
~~~

«recordCallDuration(...)» là hàm instrumentation của ứng dụng. Với streaming Flux có thời gian sống lâu, đo riêng thời gian tới headers, thời gian tới phần tử đầu tiên, số byte và thời gian đến terminal signal. Nếu chỉ dùng một timer toàn bộ cho stream chạy vô hạn thì metric có thể khó diễn giải.

### Dùng observation/tracing chính thức

Spring Framework hỗ trợ tích hợp observability cho WebClient với **Micrometer Observation**. Có thể cấu hình registry trên builder:

~~~java
WebClient client = WebClient.builder()
        .baseUrl("https://api.example.com")
        .observationRegistry(observationRegistry)
        .build();
~~~

«observationRegistry» là một «io.micrometer.observation.ObservationRegistry» do ứng dụng cung cấp. Trong Spring Boot, auto-configuration có thể thiết lập observation/tracing cho WebClient.Builder được quản lý bởi container. Nên tận dụng tích hợp đó trước khi tự viết filter chỉ để tạo metric HTTP chuẩn.

Khi ghi tag metric, dùng URI template hoặc route đã chuẩn hóa. Không đưa ID động, query chứa dữ liệu người dùng, bearer token hoặc error body nguyên văn vào tag, vì dễ tăng cardinality và lộ thông tin.

## 7. Vì sao không đọc và log toàn bộ body trong filter?

Request và response có thể là stream tiêu thụ một lần. Một filter đọc body để log rồi trả cùng ClientResponse cho «bodyToMono(Product.class)» sẽ khiến downstream gặp body rỗng, lỗi decode hoặc rò rỉ buffer. Với request body, «ClientRequest.body()» là BodyInserter, không phải chuỗi có thể đọc lại tùy ý.

**Không nên làm theo mẫu sai sau:**

~~~java
// Sai về vòng đời body nếu downstream cũng cần đọc:
ExchangeFilterFunction unsafe = (request, next) ->
        next.exchange(request)
                .flatMap(response ->
                        response.bodyToMono(String.class)
                                .doOnNext(System.out::println)
                                .thenReturn(response));
~~~

Filter này tiêu thụ body trước, rồi trả ClientResponse đã bị đọc cho decoder phía sau. Ngoài mất dữ liệu, việc in body thẳng ra console có thể làm lộ token hoặc thông tin cá nhân.

Cách an toàn mặc định là **chỉ log metadata**: method, route đã chuẩn hóa, status, request ID, loại exception và latency. Nếu có yêu cầu ghi mẫu payload để debug, hãy đặt một lớp có quyền sở hữu body rõ ràng, áp giới hạn byte, che dữ liệu nhạy cảm và tái tạo response hợp lệ nếu thư viện hỗ trợ. Tốt hơn, chọn ghi phần dữ liệu đã được DTO mapper xác minh ở tầng nghiệp vụ thay vì chặn body thô.

### Nếu bắt buộc tiêu thụ body trong filter

Đặc biệt trong nhánh lỗi, nếu filter chủ động tiêu thụ body để tạo exception, phải trả **tín hiệu lỗi** hoặc tạo response mới có body tương ứng theo đúng API. Ví dụ:

~~~java
ExchangeFilterFunction failOnServerError = (request, next) ->
        next.exchange(request)
                .flatMap(response -> {
                    if (response.statusCode().is5xxServerError()) {
                        return response.createException()
                                .flatMap(Mono::error);
                    }
                    return Mono.just(response);
                });
~~~

«response.createException()» dùng body lỗi để tạo «WebClientResponseException», thay vì để downstream đọc body lần nữa. Đây là một lựa chọn có chủ đích: filter biến response 5xx thành lỗi ngay tại tầng trao đổi. Không áp dụng bừa bãi với API cho phép 5xx mang ngữ nghĩa riêng hoặc khi một tầng phía trên cần tự xử lý status.

Nếu chỉ cần kiểm tra status để lập metric, **giữ nguyên ClientResponse**. Nếu bỏ qua body do không cần dữ liệu, hãy dùng API giải phóng phù hợp như «response.releaseBody()» trong đường xử lý tự quản lý và đảm bảo cancellation được truyền tiếp.

## 8. Xử lý HTTP status ở đâu: filter, retrieve hay exchangeToMono?

WebClient có nhiều điểm để diễn giải response; chọn theo mức độ dùng chung.

| Điểm xử lý | Khi phù hợp | Hạn chế/cảnh báo |
| --- | --- | --- |
| **Filter** | Chính sách áp dụng cho nhiều endpoint, ví dụ thêm header, đo status, chặn lỗi chuẩn hóa | Dễ tác động cả endpoint không cùng hợp đồng; cần quản lý body |
| **retrieve().onStatus(...)** | Ánh xạ HTTP status theo hợp đồng một endpoint | Xử lý cùng lúc với decode body, dễ tùy biến theo API |
| **exchangeToMono()/exchangeToFlux()** | Logic cần đọc status/headers rồi mới quyết định decode | Callback chịu trách nhiệm chỉ rõ đường xử lý body |
| **onErrorResume/onErrorMap** | Xử lý exception reactive sau khi status hoặc transport tạo lỗi | Cần phân biệt WebClientResponseException và WebClientRequestException |

Ví dụ status riêng cho một endpoint:

~~~java
Mono<Product> product = webClient.get()
        .uri("/v1/products/{id}", 42)
        .retrieve()
        .onStatus(status -> status.value() == 404,
                response -> response.createException()
                        .map(error -> new ProductNotFoundException(
                                "Không tìm thấy sản phẩm", error)))
        .bodyToMono(Product.class);
~~~

«ProductNotFoundException» là kiểu lỗi của ứng dụng. «createException()» giúp tiêu thụ error body theo chính sách của WebClient và giữ metadata như status, headers. Khi status không khớp predicate, «retrieve()» vẫn dùng xử lý lỗi mặc định cho các status khác thuộc 4xx/5xx.

Một cách khác là quyết định theo status trước khi chọn body decoder:

~~~java
Mono<Product> product = webClient.get()
        .uri("/v1/products/{id}", 42)
        .exchangeToMono(response -> {
            if (response.statusCode().value() == 404) {
                return response.releaseBody()
                        .then(Mono.<Product>empty());
            }
            if (response.statusCode().is2xxSuccessful()) {
                return response.bodyToMono(Product.class);
            }
            return response.createException().flatMap(Mono::error);
        });
~~~

Trong «exchangeToMono», body còn chưa được tiêu thụ sẽ được giải phóng theo vòng đời publisher trả về từ callback. Ví dụ chủ động dùng «releaseBody()» khi 404 được xem là kết quả rỗng. Đừng giữ ClientResponse ra ngoài callback để đọc body tùy ý sau khi vòng đời trao đổi đã kết thúc.

**Ghi nhớ:** «retrieve()» thường biến HTTP 4xx/5xx thành WebClientResponseException. Lỗi như không kết nối được hoặc TLS handshake thất bại thường trở thành **WebClientRequestException**, không có HTTP status. Một filter dùng «next.exchange(request).doOnError(...)» có thể nhìn thấy lỗi transport nhưng không mặc nhiên nhìn thấy exception được «retrieve()» tạo ở bước sau.

## 9. Retry và timeout: nên đặt ở tầng nào?

«ExchangeFilterFunction» có thể dùng toán tử Reactor để retry, nhưng cần suy nghĩ kỹ trước khi đặt retry chung cho mọi request.

**Hai nhầm lẫn phổ biến:**

1. «next.exchange(request).retryWhen(...)» chỉ retry khi Mono exchange phát tín hiệu **onError**. Response HTTP 503 thông thường vẫn là **onNext(ClientResponse)**, nên toán tử này không tự retry 503.
2. Tự retry mọi POST/PATCH khi gặp timeout có thể tạo trùng giao dịch vì server có thể đã nhận và xử lý request trước khi client mất response.

Ví dụ GET chỉ retry hai status tạm thời sau khi «retrieve()» đã chuyển status thành exception:

~~~java
import java.time.Duration;

import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.util.retry.Retry;

Mono<Product> product = webClient.get()
        .uri("/v1/products/{id}", 42)
        .retrieve()
        .bodyToMono(Product.class)
        .retryWhen(Retry.backoff(2, Duration.ofMillis(200))
                .maxBackoff(Duration.ofSeconds(2))
                .jitter(0.5)
                .filter(error ->
                        error instanceof WebClientResponseException responseError
                                && (responseError.getStatusCode().value() == 429
                                    || responseError.getStatusCode().value() == 503)));
~~~

Đây là chính sách **minh họa cho GET**, chỉ retry lỗi HTTP 429 hoặc 503. Thực tế còn cần xét «Retry-After» (giây hoặc HTTP date), giới hạn tổng deadline, số request song song, retry budget và lỗi transport được xác định là tạm thời. Không retry mọi WebClientRequestException: lỗi chứng thư TLS hoặc cấu hình proxy sai thường không tự hết nếu gửi lại.

### Timeout HTTP transport và deadline của thao tác logic

Với Reactor Netty, có thể cấu hình timeout ở connector:

~~~java
import java.time.Duration;
import io.netty.channel.ChannelOption;
import reactor.netty.http.client.HttpClient;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;

HttpClient netty = HttpClient.create()
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3000)
        .responseTimeout(Duration.ofSeconds(5));

WebClient timedClient = WebClient.builder()
        .clientConnector(new ReactorClientHttpConnector(netty))
        .build();
~~~

Với một Mono trả DTO, tầng điều phối có thể đặt deadline tổng bằng «timeout(Duration)»; nếu retry nhiều lần thì cần suy xét **vị trí của timeout**:

~~~java
Mono<Product> bounded = timedClient.get()
        .uri("https://api.example.com/v1/products/42")
        .retrieve()
        .bodyToMono(Product.class)
        .retryWhen(Retry.backoff(2, Duration.ofMillis(200))
                .filter(error -> isTransient(error)))
        .timeout(Duration.ofSeconds(8)); // Bao trùm các lượt thử và backoff.
~~~

Hàm «isTransient(error)» là chính sách do ứng dụng định nghĩa và phải loại trừ lỗi vĩnh viễn. «timeout()» đặt **bên ngoài** retry như trên giới hạn cả chuỗi thao tác đến khi Mono phát kết quả; đặt nó **trước** retry chỉ giới hạn từng lượt thử và có thể kéo dài tổng thời gian. Trong ứng dụng streaming, cần chính sách idle timeout, thời gian sống và cancellation riêng.

## 10. Cancellation, backpressure và giải phóng body

Trong reactive pipeline, một downstream có thể cancel vì client ngắt kết nối, deadline hết, người dùng rời trang hoặc một toán tử không còn cần dữ liệu. Filter không nên tự gọi «subscribe()» khiến công việc HTTP thoát khỏi vòng đời của caller.

Với filter thông thường, trả lại publisher do «next.exchange(...)» tạo, dùng «flatMap», «doOnNext», «doOnError», «doFinally» hoặc các toán tử phù hợp. Khi subscriber hủy, tín hiệu cancellation có cơ hội đi ngược về connector để ngừng nhận dữ liệu và giải phóng tài nguyên.

### Những điểm về body cần nhớ

- «ClientResponse» có thể xuất hiện trước khi response body được đọc hết.
- «bodyToMono(Dto.class)» hoặc «bodyToFlux(Dto.class)» để decoder chuẩn xử lý body theo kiểu dữ liệu.
- Không gọi «collectList()» trên Flux vô hạn hoặc quá lớn; điều này phá lợi ích streaming và có thể làm đầy heap.
- Khi tự xử lý «DataBuffer», cần release buffer đúng quyền sở hữu, kể cả lỗi/cancel. Nếu không quản lý buffer trực tiếp, ưu tiên decoder chuẩn của framework.
- Không giữ response hoặc DataBuffer trong cache toàn cục để đọc lại sau khi exchange kết thúc.
- Khi có retry, phải để response lượt trước được tiêu thụ, release hoặc hủy đúng cách trước khi gửi lượt tiếp theo.

Filter xử lý request body càng cần thận trọng: **BodyInserter** có thể đại diện cho publisher không phát lại được. Việc đọc request body để log hoặc ký chữ ký có thể cần lớp mã hóa body riêng với cơ chế buffer có giới hạn hoặc ký theo stream; không tự subscribe vào body publisher trong filter.

## 11. Đặt filter theo trách nhiệm và giới hạn chia sẻ

Một WebClient dùng chung nên mang cấu hình áp dụng nhất quán cho một dịch vụ:

~~~text
CatalogApiClient
  |
  +-- WebClient (baseUrl catalog.example)
        |
        +-- correlationIdFilter
        +-- catalogAuthenticationFilter
        +-- metadataFilter
        +-- Reactor Netty connector

PaymentApiClient
  |
  +-- WebClient (baseUrl payment.example)
        |
        +-- correlationIdFilter
        +-- paymentAuthenticationFilter
        +-- metadataFilter
        +-- Reactor Netty connector
~~~

Có thể tái sử dụng **factory filter stateless** giữa các dịch vụ, nhưng không tự động chia sẻ credential provider, cookie store hoặc token theo tenant. Filter nên là hàm tương đối thuần, sử dụng dependency được inject và không lưu thông tin request hiện tại vào field mutable chung. Tránh tạo WebClient mới ở mỗi request nếu connector được thiết kế để tái sử dụng connection pool.

Nên tách:

- **Filter dùng chung:** correlation, tracing, safe metadata logging, một số policy xác thực đã giới hạn host.
- **Method của client:** URI, method, DTO, 404/409/422, idempotency và lỗi nghiệp vụ của từng endpoint.
- **Connector/transport:** DNS, pool, TLS, proxy, connect timeout, response timeout.
- **Tầng điều phối:** overall deadline, retry budget, circuit breaker, concurrency limit và quy trình đối soát khi kết quả không rõ ràng.

Đặt sai tầng có thể dẫn đến logic chồng nhau: một retry filter tự retry 503, method lại retry WebClientResponseException, circuit breaker cũng thử lại, khiến số request thực tế tăng theo cấp số nhân. Hãy kiểm tra số lần gửi request bằng mock server hoặc metrics.

## 12. Kiểm thử filter bằng ExchangeFunction giả lập

Không cần chạy một HTTP server thật để kiểm tra filter có gắn header chính xác hoặc chuỗi filter có được gọi. «WebClient.Builder.exchangeFunction(...)» cho phép thay connector bằng một ExchangeFunction giả.

Ví dụ dùng JUnit 5 và Reactor Test để kiểm tra correlation ID:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.ClientRequest;
import org.springframework.web.reactive.function.client.ClientResponse;
import org.springframework.web.reactive.function.client.ExchangeFilterFunction;
import org.springframework.web.reactive.function.client.ExchangeFunction;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
import reactor.util.context.Context;

class CorrelationIdFilterTest {
    @Test
    void forwardsCorrelationIdFromReactorContext() {
        ExchangeFunction fakeExchange = request -> {
            assertEquals("req-42",
                    request.headers().getFirst("X-Correlation-ID"));

            return Mono.just(ClientResponse.create(HttpStatus.OK)
                    .header(HttpHeaders.CONTENT_TYPE, MediaType.TEXT_PLAIN_VALUE)
                    .body("ok")
                    .build());
        };

        WebClient client = WebClient.builder()
                .exchangeFunction(fakeExchange)
                .filter(correlationIdFilter())
                .build();

        Mono<String> call = client.get()
                .uri("https://api.example.test/health")
                .retrieve()
                .bodyToMono(String.class)
                .contextWrite(Context.of("correlationId", "req-42"));

        StepVerifier.create(call)
                .expectNext("ok")
                .verifyComplete();
    }

    private static ExchangeFilterFunction correlationIdFilter() {
        return (request, next) -> Mono.deferContextual(context -> {
            String id = context.getOrDefault(
                    "correlationId", UUID.randomUUID().toString());
            ClientRequest updated = ClientRequest.from(request)
                    .headers(headers ->
                            headers.set("X-Correlation-ID", id))
                    .build();
            return next.exchange(updated);
        });
    }
}
~~~

Ví dụ có thể chạy trong project đã khai báo Spring WebFlux, JUnit 5 và dependency «reactor-test». Nó xác nhận header được thêm vào request mà ExchangeFunction nhận; không mô phỏng hành vi mạng thực.

### Test gì ở mức filter, gì ở mức tích hợp?

| Tình huống | Cấp kiểm thử phù hợp | Kỳ vọng |
| --- | --- | --- |
| Correlation ID từ Context | Unit với fake ExchangeFunction | Header đúng, không lẫn giữa subscription |
| Thứ tự filter | Unit với các filter ghi dấu | Thứ tự request đi ra và response quay về đúng |
| Token hợp lệ và token provider lỗi | Unit, publisher giả lập | Token nằm đúng header; lỗi token không gửi HTTP |
| Không log Authorization hoặc cookie | Unit với logger/metrics kiểm soát | Dữ liệu nhạy cảm không xuất hiện |
| Filter chỉ log metadata | Unit với response body giả | Downstream vẫn đọc được body đúng một lần |
| GET 404/503 | Unit hoặc mock HTTP server | retrieve/handler phân loại HTTP status đúng |
| DNS, timeout, TLS hoặc proxy | Test tích hợp với server/proxy kiểm soát | WebClientRequestException/cancellation được xử lý |
| 429 kèm Retry-After | Test tích hợp và virtual time khi phù hợp | Retry không vượt deadline, số lượt thử đúng |
| POST đã xử lý rồi mất response | Test tích hợp nghiệp vụ | Không tạo lặp giao dịch khi retry |
| Body lớn hoặc bị ngắt giữa chừng | Test tích hợp | Không leak buffer/connection, không gom body vô hạn |
| Subscriber cancel khi đang stream | Test reactive/transport | Upstream bị hủy và tài nguyên được giải phóng |

Với retry dùng thời gian chờ, «StepVerifier.withVirtualTime» có thể giúp kiểm thử các toán tử Reactor do bạn điều khiển mà không phải chờ thời gian thực. Riêng timeout và reconnect của TCP/TLS cần test tích hợp trên connector vì fake ExchangeFunction không mô phỏng kernel socket.

## 13. Những sai lầm thường gặp và cách sửa

| Sai lầm | Hậu quả | Hướng xử lý |
| --- | --- | --- |
| Gọi «subscribe()» trong filter | Mất propagation của cancellation/error; có thể gửi request hai lần | Trả publisher từ next.exchange(...) |
| Gọi «block()» để lấy token | Chặn event loop và có thể gây lỗi runtime | Token provider trả Mono, dùng flatMap |
| Dùng ThreadLocal làm request ID | Context bị mất khi đổi thread | Dùng Reactor Context hoặc tracing bridge chính thức |
| Đọc body trong filter chỉ để log | Downstream không còn body để decode | Log metadata, hoặc quản lý buffer và tái tạo body đúng cách |
| Đo «doFinally» trên Mono exchange rồi gọi là end-to-end latency | Body có thể chưa được đọc xong | Đo sau bodyToMono/Flux hoặc dùng observation chuẩn |
| Retry filter mọi status 5xx | Có thể gửi lặp POST và tăng tải khi server lỗi | Retry theo method, status, idempotency và deadline |
| Nghĩ retryWhen trên next.exchange tự retry 503 | HTTP 503 thường là response onNext | Chuyển status thành lỗi ở tầng phù hợp rồi mới retry |
| Dùng chung WebClient xác thực cho host tùy ý | Token có thể tới sai đích | Phạm vi client/credential theo dịch vụ, kiểm soát redirect |
| Đặt trạng thái request vào field của singleton filter | Race và rò context giữa người dùng | Dùng biến cục bộ, ClientRequest attributes, Reactor Context |
| Ghi URI đầy đủ vào metric tag | Cardinality lớn và có thể lộ query | Dùng route template hoặc tên endpoint chuẩn hóa |
| Tự viết logging/metrics giống observation có sẵn | Đếm trùng và metric không nhất quán | Dùng Micrometer Observation nếu phù hợp |

## 14. Checklist thiết kế filter cho production

1. **Phạm vi:** filter này áp dụng cho endpoint nào, chỉ một dịch vụ hay nhiều dịch vụ?
2. **Thứ tự:** có test thứ tự request/response khi nhiều filter lồng nhau chưa?
3. **Laziness:** thao tác động (token, ID, thời gian đo) có diễn ra khi subscribe thay vì khi tạo publisher không?
4. **Bất đồng bộ:** filter có tránh block()/subscribe() và dùng flatMap/defer đúng cách?
5. **Context:** dữ liệu theo request có nằm trong Reactor Context/attributes thay vì field mutable hoặc ThreadLocal thuần?
6. **Xác thực:** token, cookie và header nhạy cảm có được gửi đúng authority và che khỏi log?
7. **Body:** filter có để downstream tiêu thụ body đúng một lần và giải phóng tài nguyên khi lỗi/cancel?
8. **Lỗi:** có phân biệt status 4xx/5xx với lỗi network và lỗi decode; tầng tạo exception có rõ ràng?
9. **Retry:** thao tác có idempotent không, có giới hạn số lần thử/deadline và xét Retry-After không?
10. **Quan sát:** có phân biệt thời gian tới response headers với thời gian hoàn tất xử lý body?
11. **Cấu hình:** timeout kết nối, response timeout và overall deadline có đúng tầng?
12. **Kiểm thử:** đã có ca cho token lỗi, response lỗi, redirect, cancellation và body streaming?

### Câu hỏi tự kiểm tra

1. «ExchangeFilterFunction.filter(request, next)» phải trả kiểu gì, và gọi hàm nào để tiếp tục pipeline?
2. Nếu đăng ký A, B, C theo thứ tự, request đi qua theo thứ tự nào và response quay về thế nào?
3. Vì sao «Mono.deferContextual» thích hợp hơn ThreadLocal khi gắn correlation ID?
4. Khi «next.exchange(...)» phát ClientResponse, liệu body đã được giải mã thành DTO chưa?
5. Vì sao filter đọc response.bodyToMono(String.class) rồi trả lại cùng ClientResponse có thể khiến downstream lỗi?
6. Một GET nhận HTTP 503. «next.exchange(request).retryWhen(...)» có tự retry 503 không? Vì sao?
7. «retrieve().bodyToMono(Product.class)» và «exchangeToMono(...)» khác nhau thế nào về trách nhiệm xử lý status/body?
8. Nếu filter dùng doFinally để đo latency, con số đó đại diện cho giai đoạn nào?
9. Vì sao không nên gọi subscribe() bên trong một auth filter?
10. Trong trường hợp POST thanh toán mất kết nối sau khi gửi body, filter retry có thể dựa vào điều gì để gửi lại an toàn?

**Đáp án gợi ý:** (1) «Mono<ClientResponse>» và «next.exchange(request)». (2) Request A -> B -> C; response C -> B -> A. (3) Reactor Context gắn với subscriber, không phụ thuộc thread. (4) Chưa chắc; ClientResponse thường mới có status và headers. (5) Body là stream tiêu thụ một lần. (6) Không; 503 là onNext(ClientResponse) trừ khi được biến thành onError. (7) retrieve có status handler mặc định, còn exchangeToMono cho phép chọn đường decode theo status. (8) Vòng đời Mono exchange, thường đến lúc nhận response metadata, không nhất thiết tới khi xử lý xong body. (9) Subscribe thủ công tách request khỏi pipeline của caller, ảnh hưởng error/cancel. (10) Chỉ dựa trên idempotency được server bảo đảm hoặc quy trình đối soát giao dịch.

## Tài liệu tham khảo

- [Spring Framework — WebClient Filters](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-filter.html): ExchangeFilterFunction, đăng ký filter và xử lý response.
- [Spring Framework — WebClient retrieve()](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-retrieve.html): status handler, chuyển body và lỗi HTTP.
- [Spring Framework — WebClient exchange()](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-exchange.html): exchangeToMono, exchangeToFlux và vòng đời ClientResponse.
- [Spring Framework — WebClient Configuration](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-builder.html): client builder, connector, codec, observation.
- [Reactor — Context](https://projectreactor.io/docs/core/release/reference/advancedFeatures/context.html): context propagation theo subscriber.
- [Reactor — Handling Errors](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html): onErrorMap, onErrorResume và các quy tắc tín hiệu lỗi.

**Ghi nhớ:** ExchangeFilterFunction phù hợp để thêm và quan sát metadata xuyên suốt lời gọi WebClient. Nó hoạt động bên trong pipeline lazy/reactive, nên cần giữ đúng quyền sở hữu body, propagation của context và cancellation. Khi dùng filter cho các chính sách chung và để từng endpoint quyết định lỗi nghiệp vụ, HTTP client sẽ dễ kiểm thử, quan sát và vận hành ổn định hơn.
