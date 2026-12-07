# Phân tích mã bất đồng bộ, mã reactive và lớp trừu tượng tùy chỉnh

## 1. Mục tiêu bài học và bối cảnh DevSecOps

Trong ứng dụng **Java và Spring**, một request có thể đi từ controller qua service, executor, callback, luồng **Reactor Mono/Flux**, repository và các thư viện nội bộ trước khi thực hiện thao tác nhạy cảm. Dữ liệu từ người dùng không trở nên đáng tin chỉ vì đã chuyển sang thread khác, được bọc trong **CompletableFuture**, hoặc đi qua một lớp trừu tượng đặt tên là **SafeQuery**.

Với module **DEVSECOPS_SAST_DAST**, ta cần hiểu cách **SAST** như **Semgrep** và **CodeQL** theo dõi đường đi mã nguồn, phát hiện source-to-sink flow, đọc kết quả và nhận diện cảnh báo sai. Sau đó, **DAST** như **OWASP ZAP** và kiểm thử tích hợp được sử dụng để xác minh hành vi ứng dụng đang chạy trong môi trường cho phép. Bài này thuộc chương **SAST Java và Spring**, tập trung vào những điểm khó do thực thi bất đồng bộ, reactive và API tùy chỉnh.

Sau bài học, bạn có thể:

1. Nhận diện **source, propagation, sanitizer, sink** trong luồng xử lý Spring MVC, Spring WebFlux và tác vụ nền.
2. Giải thích tác động của **@Async**, **CompletableFuture**, **Executor**, **Mono/Flux**, **flatMap**, **map**, **publishOn** và **subscribeOn** đối với việc đọc trace.
3. Hiểu ranh giới của phân tích **liên hàm, liên file, callback, context và liên tiến trình**; không kết luận an toàn chỉ vì công cụ không báo.
4. Phân biệt validation, SQL parameterization, output encoding và authorization, đặc biệt khi security context được truyền qua các nhánh bất đồng bộ.
5. Xem xét wrapper tùy chỉnh, repository abstraction, adapter, publisher và model taint để giảm false positive/false negative.
6. Thiết kế kiểm chứng bằng unit/integration test, DAST trên staging, và kiểm soát chất lượng trong CI/CD.

**Phạm vi:** Ví dụ mã nguồn chỉ để học trong một ứng dụng lab được kiểm soát. API/cú pháp cụ thể cần đối chiếu với phiên bản Spring, Java, Semgrep và CodeQL đang dùng; không mặc định mọi engine hỗ trợ mọi mô hình callback hoặc thư viện.

## 2. Tại sao mã bất đồng bộ làm phân tích khó hơn?

Xét một luồng đồng bộ đơn giản:

~~~text
HTTP request
    -> controller đọc query parameter
    -> service nhận String
    -> repository xây câu SQL
    -> database thực thi
~~~

Một engine taint có thể xác định **source** trong request, truyền qua biến/hàm và gặp **sink** trong lệnh SQL. Với hệ bất đồng bộ, đường đi có thể thay thành:

~~~text
HTTP request
    -> controller
    -> CompletableFuture / @Async / Reactor publisher
    -> lambda hoặc callback chạy về sau
    -> custom query adapter
    -> repository
    -> SQL / HTTP client / file / log
~~~

Các bước chuyển giao có thể làm phát sinh:

- **Luồng qua callback:** giá trị được capture trong lambda, đưa vào scheduler/executor hoặc đi qua một chuỗi operator.
- **Luồng qua object/collection:** giá trị được gói vào record, DTO, Optional, Future, Mono, Flux hoặc message.
- **Luồng qua thư viện:** Spring Data, Reactor, R2DBC, WebClient và các lớp adapter có thể được engine mô hình hóa ở những mức độ khác nhau.
- **Luồng có điều kiện:** nhánh lỗi, fallback, retry, cancellation và các operator làm thay đổi đường đi khả thi.
- **Ranh giới process:** một producer enqueue message và một consumer ở service khác đọc lại; phân tích code cục bộ có thể không nối được hai bên.
- **Bối cảnh bảo mật:** thông tin principal, tenant hoặc transaction không nhất thiết đi theo ThreadLocal khi code đổi thread.

**Taint tracking và luồng thực thi không phải cùng một khái niệm.** Dữ liệu có thể đi đến sink thông qua callback dù sink chạy ở thread khác; một công cụ có thể theo được đường đó nếu hiểu API/call graph. Ngược lại, SAST có thể bỏ qua một bước nếu không nhận biết mô hình thư viện, không có mã nguồn hoặc phạm vi phân tích quá hẹp.

~~~mermaid
flowchart LR
    S["HTTP input: source"] --> C["Controller"]
    C --> F["Future / Mono / event"]
    F --> L["Callback / lambda"]
    L --> W["Custom wrapper"]
    W --> K{"Kiểm soát phù hợp?"}
    K -->|Không| X["SQL / HTTP / file: sink"]
    K -->|Có| Y["Bound query / allowlist / authorization"]
~~~

## 3. Bốn khái niệm cốt lõi áp dụng cho Java/Spring

| Khái niệm | Ví dụ Java/Spring | Điều người đọc SAST cần hỏi |
| --- | --- | --- |
| **Source** | **@RequestParam**, **@PathVariable**, **@RequestBody**, **ServerRequest**, message consumer, gRPC request | Ai kiểm soát dữ liệu? Nó có thực sự do client hoặc nguồn ít tin cậy tạo ra không? |
| **Propagation** | Gán biến, tạo DTO, **thenApply**, **flatMap**, constructor, wrapper, serialization | Giá trị nào đi tiếp? Có đổi trường/kiểu, capture trong lambda hoặc truyền qua callback không? |
| **Sanitizer / guard** | SQL bind parameter, encode đúng ngữ cảnh, allowlist, kiểm tra quyền | Biện pháp này bảo vệ **sink nào**, với điều kiện nào? |
| **Sink** | **JdbcTemplate**, **DatabaseClient.sql**, **ProcessBuilder**, **WebClient** gọi URL do user chọn, file API, HTML response | Đối số nào có thể biến dữ liệu thành cú pháp hoặc truy cập tài nguyên ngoài quyền? |

Ví dụ:

~~~java
String input = request.getParameter("name");      // Source
String normalized = input == null ? "" : input.trim(); // Propagation
String sql = "SELECT * FROM items WHERE name = '" + normalized + "'";
jdbcTemplate.queryForList(sql);                   // SQL sink
~~~

**trim() không phải sanitizer cho SQL injection.** Để xử lý vấn đề này, cần truy vấn tham số hóa; nếu ID đầu vào hợp lệ nhưng thuộc người khác, còn cần **authorization** riêng. Cũng không được coi tên lớp **SanitizedInput** hoặc **TrustedSql** là bằng chứng bảo mật nếu việc triển khai không đúng.

## 4. Spring MVC với @Async: đường đi vẫn tồn tại khi chuyển thread

### 4.1. Ví dụ không an toàn

Giả sử một Spring MVC controller chuyển tác vụ truy vấn sang service bất đồng bộ:

~~~java
@RestController
@RequestMapping("/reports")
public class ReportController {
    private final ReportService reportService;

    public ReportController(ReportService reportService) {
        this.reportService = reportService;
    }

    @GetMapping
    public CompletableFuture<List<Map<String, Object>>> search(
            @RequestParam String name) {
        return reportService.searchAsync(name);
    }
}
~~~

~~~java
@Service
public class ReportService {
    private final JdbcTemplate jdbcTemplate;

    public ReportService(JdbcTemplate jdbcTemplate) {
        this.jdbcTemplate = jdbcTemplate;
    }

    @Async("reportExecutor")
    public CompletableFuture<List<Map<String, Object>>> searchAsync(
            String rawName) {
        String sql = "SELECT id, name FROM reports WHERE name = '"
                + rawName + "'";
        List<Map<String, Object>> rows = jdbcTemplate.queryForList(sql);
        return CompletableFuture.completedFuture(rows);
    }
}
~~~

Giả sử ứng dụng đã bật hỗ trợ **@EnableAsync** và cấu hình một executor có tên **reportExecutor**, lời gọi qua bean proxy phù hợp sẽ thực hiện phương thức **@Async** bất đồng bộ. **@Async không tự động bảo vệ dữ liệu**; SQL vẫn được xây từ tham số người dùng. Khi đọc một cảnh báo:

~~~text
@RequestParam name (source)
    -> ReportController.search(name)
    -> ReportService.searchAsync(rawName)
    -> string concatenation
    -> JdbcTemplate.queryForList(sql) (sink)
~~~

Hai điểm đặc biệt khi review:

1. Với kiểu proxy-based mặc định, lời gọi **một phương thức @Async từ phương thức khác trong chính cùng object (self-invocation)** thường không đi qua proxy và vì thế không được áp dụng bất đồng bộ theo dự kiến. **Điều này là vấn đề về cơ chế thực thi, không làm biến mất lỗi injection**.
2. Nếu service trả về **CompletableFuture** ngay nhưng công việc SQL thực sự chạy trong thread executor, kết quả quan sát được có thể khác về thời gian và context. Cần xem cả cấu hình executor và cách exception được truyền cho caller.

### 4.2. Phiên bản giảm rủi ro SQL injection

~~~java
@Async("reportExecutor")
public CompletableFuture<List<Map<String, Object>>> searchAsync(
        String rawName) {
    if (rawName.length() > 100) {
        throw new IllegalArgumentException("name too long");
    }

    String sql = "SELECT id, name FROM reports WHERE name = ?";
    List<Map<String, Object>> rows =
            jdbcTemplate.queryForList(sql, rawName);
    return CompletableFuture.completedFuture(rows);
}
~~~

**Bound parameter** được truyền riêng khỏi cú pháp SQL; input được dùng như dữ liệu. Kiểm tra độ dài giúp giới hạn nghiệp vụ/tài nguyên nhưng không thay thế parameterization. Với sản phẩm thật còn cần xử lý **null/validation lỗi** bằng cơ chế API phù hợp, không để stack trace nhạy cảm lộ ra client.

**Cảnh báo SAST có giá trị** nếu chỉ ra source ở controller và phép nối chuỗi tại service, kể cả khi phương thức được gắn **@Async**. Một lần quét không báo không chứng minh đường đi an toàn; kiểm tra xem engine/rule đã theo được lời gọi bất đồng bộ và JdbcTemplate hay chưa.

## 5. CompletableFuture: thenApply, thenCompose và executor

**CompletableFuture** có thể truyền giá trị qua nhiều stage. Mỗi stage cần được xem như một bước propagation hoặc sink tùy hành vi bên trong.

~~~java
@GetMapping("/items")
public CompletableFuture<List<Item>> search(
        @RequestParam String keyword) {
    return CompletableFuture
            .supplyAsync(() -> keyword, queryExecutor)
            .thenApply(String::trim)
            .thenCompose(itemService::findByKeywordAsync)
            .exceptionally(error -> List.of());
}
~~~

Giải nghĩa:

| API / hình thức | Ý nghĩa khái quát | Góc nhìn SAST |
| --- | --- | --- |
| **supplyAsync(supplier, executor)** | Chạy supplier trên executor được cung cấp | Giá trị không đáng tin được capture/trả ra qua stage |
| **thenApply(fn)** | Biến đổi kết quả của stage trước | Nếu input tainted, output có thể vẫn tainted |
| **thenCompose(fn)** | Gọi hàm trả về CompletionStage và làm phẳng stage lồng nhau | Cần xem code service được gọi, không dừng ở kiểu Future |
| **thenApplyAsync/thenComposeAsync** | Lập lịch callback bất đồng bộ | Chuyển executor không phải sanitizer |
| **handle/exceptionally** | Xử lý kết quả hoặc lỗi | Có thể tạo nhánh fallback; không mặc định làm dữ liệu an toàn |
| **allOf/anyOf** | Kết hợp nhiều future | Cần xem dữ liệu/exception từ từng nhánh |
| **join/get** | Chờ kết quả, có thể ném lỗi | Có nguy cơ block; không làm sạch giá trị |

**thenApply** không mặc định tạo thread mới: stage phụ thuộc có thể được chạy bởi thread hoàn thành stage trước hoặc thread gọi phương thức đăng ký callback, tùy tình huống. **thenApplyAsync** có thể sử dụng default executor nếu không chỉ định, nhưng lựa chọn executor là vấn đề vận hành; nó không chứng minh hay bác bỏ một đường source-to-sink.

Khi callback tham chiếu biến từ phạm vi ngoài, dữ liệu bị **capture**:

~~~java
String userInput = keyword; // source
return CompletableFuture.supplyAsync(
        () -> repository.findByNameUnsafe(userInput),
        queryExecutor
);
~~~

Engine phải hiểu quan hệ giữa biến **userInput** và thân lambda. Nếu phương thức **findByNameUnsafe** nằm trong thư viện khác hoặc không có source, một rule yếu có thể mất dấu. Reviewer cần lần thủ công tới **sink** và xem liệu thư viện có tham số hóa truy vấn hay không.

### 5.1. Không dùng nhánh lỗi làm bằng chứng ứng dụng an toàn

~~~java
return service.lookupAsync(input)
        .exceptionally(error -> fallbackResult());
~~~

Kết quả fallback có thể che dấu việc sink đã chạy rồi mới ném exception. Nếu request bị timeout hoặc client hủy yêu cầu, tác vụ bất đồng bộ cũng có thể đã thực hiện thao tác ghi trước đó. Khi kiểm chứng DAST, phải xét side effect, log và kết quả bất đồng bộ thay vì chỉ xem HTTP status.

## 6. Spring WebFlux và Reactor: Mono/Flux không phải dữ liệu đã được làm sạch

### 6.1. Đọc một pipeline reactive

Trong Spring WebFlux, **Mono** biểu diễn luồng có tối đa một giá trị kết quả; **Flux** có thể phát nhiều giá trị. Với nhiều publisher **cold**, công việc thực tế chỉ bắt đầu khi có **subscription**. Tuy nhiên, không phải mọi publisher đều cold và một số thao tác có thể xảy ra ngay khi xây publisher, nếu code được viết như vậy.

~~~java
@GetMapping("/products")
public Flux<Product> search(@RequestParam String q) {
    return productService.search(q)
            .map(productMapper::toResponse)
            .filter(Product::isVisible);
}
~~~

Nếu **productService.search(q)** xây SQL từ q bằng nối chuỗi, việc pipeline có **map** và **filter** không tự loại bỏ SQL injection. Hai operator này xử lý dữ liệu trả về, không chứng minh dữ liệu input đã an toàn khi repository xây truy vấn.

~~~mermaid
flowchart TD
    A["@RequestParam q"] --> B["Service tạo Mono/Flux"]
    B --> C["flatMap / map / filter"]
    C --> D["Custom repository"]
    D --> E["DatabaseClient.sql"]
    F["Subscription tại WebFlux runtime"] -.-> B
    E --> G["Response / error signal"]
~~~

Sơ đồ thể hiện đường quan hệ dữ liệu tổng quát, không có nghĩa **mọi operator** luôn thực thi trước truy vấn. Cần đọc vị trí tạo publisher, chain operator và thời điểm thực thi thật để biết source chạm sink khi nào.

### 6.2. Ví dụ R2DBC SQL không an toàn

~~~java
@Repository
public class ProductRepository {
    private final DatabaseClient databaseClient;

    public ProductRepository(DatabaseClient databaseClient) {
        this.databaseClient = databaseClient;
    }

    public Flux<Product> searchUnsafe(String keyword) {
        String sql =
                "SELECT id, name FROM products WHERE name LIKE '%"
                + keyword + "%'";
        return databaseClient.sql(sql)
                .map((row, metadata) -> new Product(
                        row.get("id", Long.class),
                        row.get("name", String.class)))
                .all();
    }
}
~~~

Luồng taint cần nhận diện:

~~~text
HTTP q
  -> WebFlux controller
  -> ProductRepository.searchUnsafe(keyword)
  -> SQL string concatenation
  -> DatabaseClient.sql(sql)                 [SQL sink]
  -> Flux<Product>
~~~

Điểm nguy hiểm xảy ra ở **cách tạo câu SQL**. Kết quả **Flux<Product>** không bảo đảm đầu vào được kiểm soát và việc gọi **.all()** không thay thế parameterization.

### 6.3. Truy vấn tham số hóa với DatabaseClient

~~~java
public Flux<Product> searchSafe(String keyword) {
    if (keyword == null || keyword.length() > 100) {
        return Flux.error(new IllegalArgumentException("invalid keyword"));
    }

    return databaseClient
            .sql("SELECT id, name FROM products WHERE name LIKE :pattern")
            .bind("pattern", "%" + keyword + "%")
            .map((row, metadata) -> new Product(
                    row.get("id", Long.class),
                    row.get("name", String.class)))
            .all();
}
~~~

Với Spring **DatabaseClient** hỗ trợ named parameters, **:pattern** là placeholder được bind dữ liệu; phải dùng driver/cơ chế binding phù hợp. Còn với **tên cột, tên bảng hoặc chiều sort**, SQL placeholder thường không thay thế được identifier; cần chọn từ tập hằng được phép. Lưu ý việc nối **%** trong ví dụ này chỉ tạo dữ liệu pattern của mệnh đề LIKE, không chèn ký tự vào cú pháp SQL.

**SAST tốt** cần phân biệt đối số của **sql(...)** là SQL string chứa cú pháp và **bind(...)** là tham số dữ liệu. Nếu rule đánh dấu bất kỳ input nào tới **DatabaseClient** đều nguy hiểm, nó có thể tạo false positive với truy vấn đã bind đúng.

## 7. Operator, scheduler và những hiểu nhầm thường gặp

| Operator/cơ chế | Điều thực sự cần hiểu | Sai lầm khi phân tích bảo mật |
| --- | --- | --- |
| **map** | Biến đổi phần tử bằng hàm đồng bộ | Nghĩ map tự sanitize input |
| **flatMap** | Chuyển phần tử thành publisher khác và hợp nhất kết quả | Bỏ qua source/sink trong callback hoặc xử lý đồng thời |
| **concatMap** | Xử lý publisher con theo thứ tự nguồn | Cho rằng có thứ tự thì không còn rủi ro nghiệp vụ |
| **filter** | Loại phần tử khi predicate sai | Đồng nhất lọc dữ liệu trả về với validate input trước sink |
| **onErrorResume** | Chuyển sang publisher dự phòng khi có lỗi | Coi fallback là bằng chứng sink không được thực hiện |
| **retry** | Đăng ký lại luồng khi lỗi, nếu phù hợp publisher | Bỏ qua khả năng gọi lại thao tác ghi/charge/email |
| **publishOn** | Chuyển ngữ cảnh thực thi downstream sang Scheduler | Nghĩ chuyển thread làm dữ liệu đáng tin |
| **subscribeOn** | Ảnh hưởng ngữ cảnh thực thi khi subscribe và luồng upstream | Bỏ qua source do nó chạy trên scheduler khác |
| **defer** | Hoãn tạo publisher đến lúc subscribe | Kết luận mọi công việc ở ngoài defer cũng được hoãn |
| **cache/share** | Cho phép dùng lại hoặc chia sẻ tín hiệu theo semantics cụ thể | Bỏ qua rủi ro dùng chung dữ liệu giữa user/tenant nếu cache sai phạm vi |
| **block** | Chờ kết quả đồng bộ | Nghĩ block khôi phục khả năng phân quyền hoặc làm sạch dữ liệu |

Một ví dụ **flatMap**:

~~~java
Mono<String> raw = Mono.just(userProvidedUrl);

return raw
        .flatMap(url -> customFetchService.fetch(url))
        .map(response -> response.getBody());
~~~

Nếu **customFetchService.fetch** dùng **WebClient** gọi URL tùy ý mà không kiểm soát đích, đây có thể là đường dữ liệu đến sink liên quan **SSRF**. Taint không biến mất vì URL đi qua **Mono.just** và **flatMap**. Nhưng để kết luận SSRF, phải xem **scheme, host, DNS, địa chỉ IP được truy cập, redirect, mạng và policy** của wrapper; không đủ nếu chỉ nhìn tên hàm **fetch**.

### 7.1. Reactive là lazy, nhưng side effect có thể lặp lại

~~~java
Mono<Void> operation = Mono.defer(
        () -> paymentService.captureInTestSandbox(orderId)
);
~~~

Với một cold publisher như ví dụ, **đăng ký lại** có thể khiến thao tác được thực hiện lần nữa. Nếu thêm **retry** trong kịch bản thanh toán, cần idempotency key và thiết kế nghiệp vụ chống thu trùng, không chỉ thêm retry để tăng độ ổn định.

Ví dụ trên đặt tên rõ **TestSandbox** nhằm nhắc rằng mọi thử nghiệm về thao tác có side effect phải thực hiện trong môi trường giả lập/cấp quyền. Một phép quét DAST có thể vô tình gây tác động nếu test route tự gửi email, thanh toán hoặc enqueue job.

### 7.2. Context và ThreadLocal không phải cùng cơ chế

Trong mô hình imperative, một số framework sử dụng **ThreadLocal** cho thông tin request/security. Reactor sử dụng **Context** gắn với subscription để truyền dữ liệu ngữ cảnh phù hợp khi chuyển luồng; cần sử dụng đúng cơ chế tích hợp, không giả định ThreadLocal luôn có cùng giá trị sau **publishOn**, **subscribeOn** hoặc tác vụ executor.

Sự khác biệt này đặc biệt quan trọng đối với **Spring Security**, MDC logging, trace ID và tenant context. Mất context có thể dẫn đến truy vấn sai tenant, audit thiếu danh tính hoặc một nhánh thực thi không kiểm tra quyền như dự kiến. Mức độ ảnh hưởng phụ thuộc code và cách xử lý khi context không tồn tại.

## 8. Security context và kiểm soát quyền trong luồng bất đồng bộ

### 8.1. Một định danh hợp lệ không đồng nghĩa có quyền truy cập

Giả sử API nhận **orderId** hợp lệ:

~~~java
@GetMapping("/orders/{orderId}")
public Mono<Order> find(@PathVariable UUID orderId) {
    return orderRepository.findById(orderId);
}
~~~

Định dạng UUID hợp lệ không bảo đảm người gọi được phép xem đơn hàng. Nếu repository chỉ tìm theo ID, có thể xảy ra **BOLA/IDOR** ngay cả khi mọi câu SQL đều tham số hóa. Lỗi này cần kiểm tra quyền đối tượng, không thể được giải quyết bằng escaping, encoding hoặc sanitizer cho SQL.

### 8.2. Ví dụ lấy principal từ reactive security context

Trong ứng dụng **Spring WebFlux có Spring Security reactive được cấu hình phù hợp**:

~~~java
@GetMapping("/orders/{orderId}")
public Mono<Order> find(@PathVariable UUID orderId) {
    return ReactiveSecurityContextHolder.getContext()
            .switchIfEmpty(Mono.error(
                    new AccessDeniedException("No security context")))
            .flatMap(ctx -> {
                Authentication auth = ctx.getAuthentication();
                if (auth == null || !auth.isAuthenticated()
                        || auth instanceof AnonymousAuthenticationToken) {
                    return Mono.error(new AccessDeniedException("Not authenticated"));
                }
                return orderRepository.findByIdAndOwner(
                        orderId, auth.getName());
            })
            .switchIfEmpty(Mono.error(
                    new ResponseStatusException(HttpStatus.NOT_FOUND)));
}
~~~

Ví dụ giả định repository **findByIdAndOwner** thực sự ràng buộc owner theo danh tính đã được server xác thực và mọi thao tác truy cập đều dùng chính sách quyền phù hợp. Trong Spring Security, **anonymous authentication** có thể có cờ **isAuthenticated()** là true, nên chỉ kiểm tra cờ này không đủ; cần xử lý anonymous theo chính sách, chẳng hạn như điều kiện minh họa ở trên hoặc cơ chế **AuthenticationTrustResolver**. Trong thực tế còn cần xét tenant, role, phân quyền chia sẻ, loại **Authentication** và cách map lỗi thành HTTP status. Các đoạn code là minh họa logic, không phải bản cấu hình Spring Security hoàn chỉnh.

**Điều không được làm:** lấy **ownerId** từ query/body do client gửi, rồi coi giá trị đó tương đương principal đã xác thực. Dù query có tham số hóa, caller vẫn có thể chọn owner khác nếu server không kiểm tra quyền.

### 8.3. @Async và security context

Ở mã Spring sử dụng thread-bound security context, **@Async/Executor** có thể chạy trên thread không mang cùng thông tin bảo mật với request gốc. Có thể sử dụng những cơ chế tích hợp phù hợp, ví dụ **DelegatingSecurityContextAsyncTaskExecutor** hoặc cơ chế propagation được cấu hình rõ ràng, nhưng cần xác minh danh tính được gắn đúng theo từng tác vụ và không bị rò rỉ sang task khác.

**SAST có thể phát hiện** lời gọi một service nhạy cảm mà không thấy check authorization gần đó; điều này có thể là một cảnh báo cần điều tra, không mặc nhiên kết luận có lỗ hổng: check có thể nằm ở interceptor, policy layer hoặc repository. Ngược lại, chỉ có annotation ở controller không chứng minh mọi tác vụ nền hoặc kênh khác đi qua cùng cơ chế bảo vệ.

### 8.4. Những tình huống cần test

| Tình huống | Điều cần xác minh |
| --- | --- |
| User A gọi request đọc đơn của A | Trả dữ liệu đúng phạm vi và audit đúng user |
| User B gọi cùng ID của A | Không trả dữ liệu ngoài quyền, kể cả ở callback/stream |
| Tác vụ chạy qua @Async | Principal và tenant context được truyền đúng khi cần |
| Chuyển scheduler trong Reactor | Phân quyền vẫn dựa trên identity hợp lệ của subscription |
| Session/token hết hạn khi job đang chạy | Có chính sách xác thực/thu hồi phù hợp với nghiệp vụ |
| Retry hoặc background job | Không dùng nhầm quyền cũ, hệ thống kiểm tra lại khi cần |
| Context thiếu/không hợp lệ | Fail closed; không mặc định chạy với quyền quản trị |

## 9. Lớp trừu tượng tùy chỉnh: nơi taint dễ bị che khuất

Một đội phát triển có thể dùng **Repository**, **Gateway**, **QueryBuilder**, **ExecutorWrapper**, **ResultMapper** hoặc **SecurityFacade** để giảm mã lặp. Những lớp này tốt về thiết kế, nhưng engine SAST cần hiểu phương thức nào **truyền taint**, phương thức nào **làm sạch đúng ngữ cảnh** và phương thức nào là **sink**.

### 9.1. Wrapper chỉ đổi kiểu, không tự làm dữ liệu an toàn

~~~java
public record SqlFragment(String value) {}

public class CustomQueryBuilder {
    public SqlFragment byName(String input) {
        String rawSql =
                "SELECT id, name FROM customers WHERE name = '"
                + input + "'";
        return new SqlFragment(rawSql);
    }
}
~~~

~~~java
public Flux<Customer> lookup(String name) {
    SqlFragment fragment = queryBuilder.byName(name);
    return databaseClient.sql(fragment.value())
            .map(customerMapper::fromRow)
            .all();
}
~~~

Đường đi:

~~~text
HTTP query name
  -> CustomQueryBuilder.byName(name)
  -> SqlFragment.value
  -> DatabaseClient.sql(...)
  -> SQL sink
~~~

Đặt tên kiểu **SqlFragment** hay **TrustedSql** không thay thế cho cơ chế parameterization. Khi rule chỉ nhận diện trực tiếp **String** đến **sql(...)**, một wrapper với constructor/record có thể khiến rule bỏ sót flow. Cần xem năng lực phân tích field/record, method summary và scope của công cụ.

### 9.2. Wrapper an toàn phải bảo toàn tách biệt SQL và dữ liệu

Một interface có thể buộc code gọi chỉ được chọn **câu truy vấn cố định** và truyền **bound parameters** riêng:

~~~java
public Flux<Customer> lookupSafe(String name) {
    return databaseClient
            .sql("SELECT id, name FROM customers WHERE name = :name")
            .bind("name", name)
            .map(customerMapper::fromRow)
            .all();
}
~~~

Nếu cần xây abstraction tùy chỉnh, tài liệu của nó phải khẳng định rõ:

- Thành phần nào là **SQL constant** do ứng dụng kiểm soát?
- Thành phần nào là **dữ liệu** được bind vào query?
- Identifier như **ORDER BY column** có bị giới hạn bằng allowlist không?
- Method nào đọc input không đáng tin từ controller/event?
- Có dùng nội bộ **String.format**, nối chuỗi, raw SQL hoặc API bỏ qua binding không?
- Những tình huống lỗi/ngoại lệ có tạo đường thực thi khác ngoài dự kiến không?

Không nên đánh dấu **mọi phương thức có tiền tố validate/safe/escape** là sanitizer trong rule SAST. Biện pháp bảo vệ phải gắn với sink và ngữ cảnh: parameterization hỗ trợ SQL, HTML encoding cho đúng vị trí xuất HTML, allowlist/kiểm soát mạng cho SSRF và authorization cho object access.

### 9.3. Abstraction bất đồng bộ qua callback

~~~java
public <T> CompletionStage<T> submit(
        Supplier<CompletionStage<T>> work) {
    return work.get();
}
~~~

Trong ví dụ này, wrapper **submit** gọi callback và trả stage. Nếu lambda capture đầu vào không đáng tin để đưa vào sink, phân tích taint phải đi qua **Supplier.get** và nội dung lambda. Trong thư viện thực tế, executor wrapper có thể thêm hàng đợi, retry, tracing, context propagation hoặc timeout; tất cả đều cần xem điều gì xảy ra với dữ liệu.

### 9.4. Đừng giới hạn nguồn chỉ ở HTTP controller

~~~java
@KafkaListener(topics = "orders-events")
public void onOrderEvent(OrderEvent event) {
    orderService.processEvent(event);
}
~~~

Một message từ hàng đợi có thể bắt nguồn từ client, một dịch vụ đối tác hoặc hệ thống không đáng tin. Parser, serialization và message broker **không mặc nhiên là sanitizer**. Nếu producer và consumer nằm ở hai service, SAST trên một codebase có thể không suy ra đầy đủ ranh giới liên tiến trình.

Mô hình đe dọa nên đánh dấu **event.getField()** hoặc điểm vào consumer là source khi mức tin cậy yêu cầu. Hãy xác minh các đường **message → handler → repository/payment/email/HTTP client** như với REST, và kiểm thử side effect chỉ trong môi trường lab.

## 10. Tổ chức kiểm tra SAST cho source, sink và wrapper

| Nhóm | Nơi nên tìm trong Spring | Điều công cụ cần hiểu |
| --- | --- | --- |
| HTTP source | **@RequestParam**, **@PathVariable**, **@RequestBody**, **ServerRequest** | Binding qua controller method, DTO và validation |
| Message source | **@KafkaListener**, JMS listener, webhook, gRPC handler | Deserialize payload, giá trị do caller kiểm soát |
| Async propagation | **@Async**, **CompletableFuture**, callback, **Executor** | Capture trong lambda và lời gọi/return của future |
| Reactive propagation | **Mono**, **Flux**, **flatMap**, **map**, custom operators | Giá trị đi qua publisher/lambda, có thể bị wrapper che |
| SQL sink | **JdbcTemplate**, JPA native query, **DatabaseClient.sql** | Đối số chứa cú pháp SQL khác với bound parameters |
| HTTP sink | **WebClient**, RestClient, HttpClient | URL đích do input quyết định và policy về SSRF |
| Command/file sink | **ProcessBuilder**, Runtime.exec, Files/Path | Đối số chương trình, shell, đường dẫn và containment |
| Authorization guard | Spring Security, method-security, repository policy | Principal, role, tenant và kiểm tra quyền đối tượng |
| Custom abstraction | QueryBuilder, RequestFacade, SecurityContext wrapper | Propagator/sink/sanitizer do nhóm tự định nghĩa |

Không được đồng nhất mọi **WebClient** với SSRF, mọi **sql()** với SQL injection hoặc mọi callback với lỗi bảo mật. Rule cần phát biểu điều kiện cụ thể, còn báo cáo cần chỉ ra source-to-sink path và lời giải thích vì sao **guard hiện có không đủ**.

## 11. Semgrep: mô hình rule và giới hạn phân tích luồng

**Semgrep** hỗ trợ pattern matching và taint mode. Đối với mã Java Spring, nên bắt đầu bằng một rule hẹp, kiểm thử mẫu có lỗi và mẫu đã sửa; sau đó mở rộng source/sink/propagator theo framework đang dùng.

### 11.1. Rule đơn giản để review SQL nối trực tiếp

Ví dụ **rule mang tính huấn luyện** chỉ bắt một dạng cú pháp nối chuỗi trực tiếp trong **DatabaseClient.sql(...)**:

~~~yaml
rules:
  - id: training.spring.r2dbc-direct-sql-concat
    languages: [java]
    severity: WARNING
    message: "Review SQL string concatenation in DatabaseClient.sql"
    pattern: $DB.sql($LEFT + $INPUT)
~~~

Ví dụ mã rule nhắm tới:

~~~java
// Có thể được rule bắt nếu dạng AST phù hợp:
databaseClient.sql("SELECT * FROM products WHERE name = '" + input + "'");

// Dạng truy vấn tham số hóa này không chứa nối chuỗi trong đối số sql:
databaseClient.sql("SELECT * FROM products WHERE name = :name")
              .bind("name", input);
~~~

**Giới hạn rất quan trọng:** rule pattern trên không phát hiện khi SQL được nối trước vào biến, qua nhiều hàm hoặc trong wrapper. Nó cũng có thể báo các phép nối giữa hai chuỗi hằng hoặc trường hợp không thực sự khai thác được. Vì thế nó là rule **review**, không phải bộ phát hiện SQL injection đầy đủ.

### 11.2. Khung taint rule với source và sink

Với Spring WebFlux functional endpoints, một ví dụ **minh họa kỹ thuật định nghĩa source/sink**:

~~~yaml
rules:
  - id: training.webflux.query-to-r2dbc-sql
    languages: [java]
    mode: taint
    severity: ERROR
    message: "Request query data may reach the SQL string argument"
    pattern-sources:
      - pattern: $REQ.queryParam(...).orElse(...)
    pattern-sinks:
      - patterns:
          - pattern: $DB.sql($QUERY)
          - focus-metavariable: $QUERY
~~~

Ý tưởng: **giá trị queryParam** từ **ServerRequest** là source, còn **đối số chứa SQL string** của **DatabaseClient.sql** là sink. Rule ví dụ chưa ràng buộc kiểu chính xác của **$REQ** và **$DB**, chưa mô hình hết **@RequestParam**, Optional wrapper, custom repository, lambda hay thư viện; phải xem xét false positive/false negative trước khi dùng trên CI thật. Không thêm mọi lời gọi **bind(...)** vào danh sách sanitizer chỉ để làm cảnh báo biến mất; cần mô hình đúng ngữ nghĩa của SQL string và data binding.

Đối với **source trong annotation @RequestParam**, có thể cần rule/model phù hợp để nhận diện tham số phương thức như một nguồn dữ liệu. Không nên kỳ vọng một rule dành riêng cho **ServerRequest.queryParam** tự nhận diện cả annotated controller.

### 11.3. Kiểm thử và chạy thử

Với Semgrep CLI phù hợp được cài trên **repository lab**, có thể lưu rule huấn luyện thành tệp riêng trong lab rồi chạy:

~~~bash
semgrep scan --config security/semgrep/java-reactive.yml .
semgrep scan --config security/semgrep/java-reactive.yml --json --output semgrep-result.json .
~~~

**Tệp security/semgrep/java-reactive.yml là tên giả định của bài thực hành**, không phải file YAML metadata của bài học này. Các rule minh họa cần được kiểm tra cú pháp với phiên bản Semgrep thực tế, thử trên Java code có lỗi, bản đã sửa và các biến thể qua callback/lambda. Độ sâu liên hàm và liên file của Semgrep phụ thuộc engine, tính năng và phiên bản đang sử dụng.

Quy trình tăng độ chính xác:

1. Xây **positive test** với source HTTP → lambda → wrapper → SQL nối chuỗi.
2. Xây **negative test** với cùng input nhưng SQL được bind parameter.
3. Thêm test **@Async**, **CompletableFuture**, **Mono.flatMap**, **Flux.map** và record wrapper.
4. Chạy rule, đối chiếu cả finding lẫn **đường đi dữ liệu** nếu công cụ cung cấp.
5. Nếu engine không theo được wrapper, cân nhắc rule cục bộ tại wrapper/sink hoặc mô hình propagation theo khả năng được hỗ trợ.
6. Ghi rõ phần **không được model hóa**, không chỉ dựa trên số cảnh báo.

## 12. CodeQL: lần theo đường đi qua callback và abstraction

**CodeQL** có thể phân tích quan hệ mã nguồn, kiểu, lời gọi hàm và dataflow/taint tracking bằng query/model cho Java. Nhiều query bảo mật có thể tạo **path explanation** từ source đến sink, giúp hiểu input nào đi qua callback và thư viện nào.

### 12.1. Trình tự thiết lập phù hợp

1. Xác định **module Java**, bản JDK, Maven/Gradle build và những thư viện chứa wrapper cần phân tích.
2. Tạo database CodeQL với source và build phù hợp. Nếu dự án nhiều module, bảo đảm module chứa controller, service và thư viện chung nằm trong phạm vi trích xuất mong đợi.
3. Chạy query suite Java phù hợp; xuất SARIF để review.
4. Đọc trace và xác minh những bước nối qua **CompletableFuture**, **Reactor**, repository và custom adapter.
5. Xác định liệu query/model thư viện đã nhận biết source/sink/sanitizer trong phiên bản framework hiện hành chưa.
6. Nếu thiếu mô hình, kiểm thử query tùy chỉnh hoặc model/data extension theo cơ chế CodeQL được hỗ trợ bởi phiên bản dùng trong tổ chức.

Ví dụ minh họa chạy **CodeQL CLI** trong lab sau khi đã cài dependency và chuẩn bị lệnh build hợp lệ:

~~~bash
codeql database create codeql-db-java \
  --language=java-kotlin \
  --source-root=. \
  --command="mvn -q -DskipTests compile"

codeql database analyze codeql-db-java codeql/java-queries \
  --format=sarif-latest --output=codeql-java.sarif
~~~

Tên ngôn ngữ, build mode, query pack và tham số CLI cần được kiểm tra với phiên bản CodeQL đang sử dụng; lệnh Maven giả định project có build Maven và nguồn được trích xuất phù hợp. **Không chạy build chỉ trên module controller** rồi cho rằng truy vấn đã quan sát được repository và abstraction ở module khác.

### 12.2. Khi đọc một path-problem

| Vị trí trong trace | Câu hỏi cần kiểm chứng |
| --- | --- |
| **Source** | HTTP input, event, field hay config nào thực sự không đáng tin? |
| **Intermediates** | Data qua Optional/Future/Mono/record/lambda nào? Có nhánh không thể chạy không? |
| **Wrapper call** | CodeQL thấy source của wrapper hay chỉ model binary/library? |
| **Sink** | Đúng đối số nguy hiểm hay chỉ một API thường dùng? |
| **Sanitizer/guard** | Parameterization, validation, encoding hay authorization bảo vệ ngữ cảnh nào? |
| **Reachability** | Route/feature flag/security policy có cho phép đường đi thực thi không? |
| **Context** | Executor, Reactor Context và identity/tenant có được truyền chính xác ở runtime không? |

**Path do công cụ suy ra không đồng nghĩa exploit đã được xác nhận.** Có thể tồn tại một guard trong framework, dữ liệu đi vào sink chỉ là hằng, hoặc nhánh yêu cầu trạng thái mà runtime không bao giờ đạt. Ngược lại, khi không có path, engine có thể chưa hiểu một custom operator hoặc message queue và tạo false negative.

### 12.3. Mô hình API tùy chỉnh

Đối với wrapper nội bộ, có thể cần mô tả:

- API nào là **source** mới, ví dụ **RequestFacade.getQueryValue**.
- Hàm nào **truyền dữ liệu** từ tham số tới return value hoặc trường của DTO.
- Phương thức nào là **sink**, ví dụ **RawQueryExecutor.executeSqlString**.
- Biện pháp nào làm dữ liệu an toàn **đúng ngữ cảnh**.
- Khác biệt giữa **giá trị bound** và **cú pháp SQL**, giữa **user ID** và **principal đã xác thực**.

CodeQL có các cơ chế thư viện taint/dataflow và, tùy phiên bản/ngôn ngữ, cơ chế model/data extension cho API. Cách khai báo cụ thể không nên phỏng đoán: viết **unit test cho query/model**, đưa vào pack có version và xác minh trên các fixture có lỗi/có fix.

## 13. False positive, false negative và cách xác minh

| Tình huống | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| SAST báo SQL injection khi query dùng **sql constant + bind** | Rule gắn cờ mọi dữ liệu đi vào DatabaseClient | Xem đối số thực tế, driver và API binding; sửa rule/model |
| SAST báo cả hai nhánh nhưng chỉ một nhánh thực thi | Phân tích chưa đủ nhạy theo path/condition | Xem feature flag, type, null guard và test runtime |
| Không báo luồng qua **@Async** | Thiếu interprocedural model hoặc source ở controller | Kiểm tra scope, call graph, source/sink và callback |
| Không báo luồng qua **flatMap** | Chưa mô hình operator/lambda hoặc wrapper tùy chỉnh | Tạo minimal fixture, thêm propagation model nếu hỗ trợ |
| Không báo lỗi sau khi enqueue message | Ranh giới liên process hoặc dữ liệu lưu rồi đọc lại | Mô hình consumer là source và test đường đi cuối |
| Tìm thấy SQL injection nhưng vẫn không phát hiện BOLA | BOLA cần phân quyền đối tượng, không chỉ taint SQL | Bổ sung test theo user/tenant và review policy |
| Có báo lộ token từ context nhưng thực tế đã che đúng | Logger/redaction model thiếu | Xem phương thức che dữ liệu, output log thật và sửa model |
| Scan không báo vì CodeQL build thiếu module | Coverage/extraction thiếu | Xem build log, database và quét lại đủ module |

Phân loại:

- **True positive (TP):** có bằng chứng đường đi nguy hiểm trong mã và ngữ cảnh phù hợp.
- **False positive (FP):** có bằng chứng rule mô hình sai hoặc điều kiện thực tế không tạo lỗ hổng như báo.
- **False negative (FN):** vấn đề có thật nhưng rule/engine không tìm thấy, ví dụ do thiếu callback model.
- **Needs verification:** chưa đủ dữ liệu hoặc chưa kiểm tra đủ điều kiện; không mặc định biến thành FP.

Một wrapper tên **safeRequest** hoặc một hàm **sanitize** không đủ để đánh dấu FP. Cần mở implementation và tìm xem nó có thực sự thực hiện **allowlist, binding, encoding hoặc authorization** đúng yêu cầu hay không. Nếu finding là rủi ro thật được chấp nhận tạm thời, ghi **risk acceptance** có owner và hạn xem xét, không gọi là FP.

## 14. Kiểm chứng động bằng test và DAST có kiểm soát

Một lần quét SAST báo đường từ HTTP query đến R2DBC SQL có thể được kiểm tra bằng:

1. **Unit test** repository/query builder: với input có dấu nháy và ký tự đặc biệt, bảo đảm truy vấn sử dụng bind parameter, không ghép input vào cú pháp SQL.
2. **Integration test** dùng database lab: xác nhận query chạy đúng, dữ liệu không bị thay đổi ngoài ý muốn.
3. **WebFlux test** với **WebTestClient**: thử endpoint, status, body và luồng lỗi trên dữ liệu giả.
4. **Test xác thực/phân quyền**: user A và user B truy cập ID thuộc quyền khác nhau, kể cả trong Mono/Flux hay CompletableFuture.
5. **Test thực thi bất đồng bộ**: xác minh context, timeout, retry, event và tác dụng phụ có thể xảy ra sau response.
6. **DAST** bằng ZAP hoặc client phù hợp trên môi trường **staging/lab được cấp quyền** để quan sát request/response và phát hiện hành vi runtime.

Lưu ý: một response HTTP **200**, **202** hay một error trả sớm không cho biết tác vụ nền có hay không đã ghi dữ liệu, gửi event hoặc gọi service ngoài. Với reactive stream hoặc queue, cần **chờ và kiểm tra theo cửa sổ quan sát** phù hợp, dùng log/fixture/fake dependency để đối chiếu.

### 14.1. Ví dụ kiểm tra phân quyền WebFlux

~~~java
// Pseudo integration test: tạo dữ liệu test trước, không dùng tài khoản thật.
webTestClient.get()
        .uri("/orders/{id}", orderOwnedByUserA)
        .headers(headers -> headers.setBearerAuth(testTokenForUserB))
        .exchange()
        .expectStatus().is4xxClientError();
~~~

Test trên xác minh **kết quả từ chối truy cập ở tầng HTTP**, nhưng để kết luận đầy đủ cần kiểm tra **không có dữ liệu nhạy cảm trong body/event/log** và việc repository/stream không phát dữ liệu ngoài quyền. API có thể trả 403 hoặc 404 theo chính sách, không cần cưỡng ép cùng một status cho mọi hệ thống.

### 14.2. Test không gây tác động ngoài ý muốn

| Loại thao tác | Phương án kiểm tra an toàn |
| --- | --- |
| SQL đọc dữ liệu | Database lab, bảng fixture và role chỉ đọc nếu phù hợp |
| SQL ghi dữ liệu | Database cô lập, snapshot/reset và giới hạn quyền |
| WebClient gọi URL ngoài | MockWebServer/fake endpoint hoặc mạng lab bị giới hạn egress |
| Gửi email/event | Mail sink, fake event producer và queue riêng |
| Thanh toán | Payment sandbox/fake, test credentials, không dùng production |
| Retry tác vụ nền | Kiểm tra idempotency và số lần side effect bằng fake adapter |

Không dùng active scan hoặc script thử payload lên môi trường ngoài quyền kiểm thử. Đặc biệt các endpoint **POST/PATCH/DELETE**, GraphQL mutation và WebSocket/gRPC message có thể có tác động thật; ngay cả **GET** cũng có thể gây tác động nếu ứng dụng triển khai sai semantics.

## 15. Thiết kế coverage SAST trong CI/CD

Một kế hoạch phù hợp cho dự án Java/Spring có cả imperative và reactive:

| Thời điểm | Hoạt động | Điều kiện theo dõi |
| --- | --- | --- |
| Pull request | Semgrep rules theo Java/Spring và CodeQL theo build phù hợp | Finding mới, rule failures, file coverage |
| Pull request | Unit test cho query builder, authorization, callback và sanitizer | Không tái xuất hiện lỗi đã sửa |
| Main/merge | Phân tích sâu cho tất cả module backend, custom wrappers | Không có module bị bỏ sót do path/build filter |
| Staging | WebTestClient/integration tests; DAST HTTP cho phạm vi an toàn | Kết quả behavior và quyền của user test |
| Định kỳ | Kiểm tra rule/model mới cho Spring/Reactor; triage FP/FN | Positive/negative regression coverage |

Ví dụ **pipeline logic** (không phải file GitHub Actions có thể chạy trực tiếp):

~~~yaml
sast_java_spring:
  preflight:
    - verify_java_build_and_modules
    - verify_scanner_and_rule_versions
  static_analysis:
    - semgrep_java_spring_rules
    - codeql_java_database_and_queries
    - inspect_skipped_files_and_scan_errors
  tests:
    - repository_parameterization_tests
    - async_context_and_authorization_tests
    - reactive_operator_and_custom_wrapper_tests
  staging:
    - deploy_isolated_build
    - run_authorized_dynamic_tests
    - verify_async_side_effects
  reporting:
    - correlate_sast_and_runtime_evidence
    - triage_new_findings
    - publish_sanitized_reports
~~~

Ở CI thực tế cần cấu hình rõ build Maven/Gradle, pin phiên bản Semgrep/CodeQL và rule packs, phân quyền runner, cách tải dependencies và lưu SARIF/JSON. Không đưa token, cookie, URL nội bộ nhạy cảm hay dữ liệu khách hàng vào artifact công khai.

### 15.1. Đo coverage đúng cách

- **Module coverage:** đã quét controller, service, repository, wrappers và listener của những module nào?
- **Source coverage:** Spring MVC annotation, WebFlux handler, message consumer, gRPC request fields có được mô hình?
- **Sink coverage:** JDBC, R2DBC, WebClient, shell/file API và các adapter đặc thù có rule/query phù hợp?
- **Propagation coverage:** thử được qua **@Async**, CompletableFuture, **Mono/Flux**, callback/lambda, record và wrapper?
- **Security control coverage:** có kiểm thử quyền theo principal/tenant xuyên thread và Reactor context?
- **Scan health:** lỗi build, file bị skip, parser failure, timeout, query pack lỗi hay rule không tương thích?

Một run báo **0 finding** có thể là tốt, nhưng cũng có thể do build thiếu module hoặc engine không theo được nguồn/sink; mọi kết luận phải kèm phạm vi và tình trạng quét.

## 16. Quy trình điều tra một finding thực tế

Giả sử CodeQL hoặc Semgrep báo một input từ **@RequestParam q** đi đến **DatabaseClient.sql** qua hàm **createAsyncQuery**.

1. **Đọc rule/query và loại rủi ro.** Nó phát hiện SQL string bị điều khiển hay chỉ API usage cần review?
2. **Xác định source thật.** Controller nào nhận q, có input từ Kafka hoặc wrapper khác cũng gọi code đó không?
3. **Lần propagation.** Mở lambda, CompletableFuture, Mono/Flux và mọi custom method trong trace.
4. **Xem sink cụ thể.** SQL string chứa input hay câu lệnh cố định với bind parameter?
5. **Kiểm tra guard.** Validation chỉ kiểm tra độ dài? Có parameterization? Có authorization riêng cho đối tượng?
6. **Xác minh reachability.** API được đăng ký, feature flag, build profile và dependency nào đang thực thi?
7. **Dùng fixture lab.** Viết regression test chứng minh lỗi hoặc cách xử lý an toàn; chạy DAST trong scope được cấp quyền nếu cần.
8. **Sửa và quét lại.** Sửa nguyên nhân trong repository/wrapper chung, bổ sung positive/negative tests cho rule.
9. **Ghi kết luận.** TP, FP, cần xác minh hay risk accepted; gắn commit, evidence, owner và phạm vi.

Mẫu ghi nhận:

| Trường | Ví dụ |
| --- | --- |
| Finding | SQL được xây từ HTTP input trong WebFlux repository |
| Source | @RequestParam q |
| Propagation | Controller → Mono.flatMap → CustomQueryBuilder |
| Sink | DatabaseClient.sql(SQL string) |
| Guard hiện có | trim() và giới hạn độ dài; chưa đủ cho SQL injection |
| Bản sửa | Query cố định + DatabaseClient.bind |
| Runtime evidence | Test với database lab và request có input đặc biệt |
| Tác động | Chỉ các module đang gọi wrapper được xác định |
| Trạng thái | Confirmed/sửa/scan lại theo quy trình |

## 17. Bài thực hành tổng hợp

**Tình huống:** một dự án lab Spring chứa:

- REST controller nhận **name** từ query string;
- Service dùng **@Async** để tìm bản ghi;
- WebFlux endpoint khác dùng **Mono.flatMap** và **DatabaseClient**;
- **CustomQueryBuilder** đóng gói câu SQL;
- Message consumer xử lý **OrderEvent** từ queue;
- Security policy cần bảo đảm user A không xem được dữ liệu user B.

Yêu cầu:

1. Lập sơ đồ từ mỗi **source** đến repository/API nhạy cảm, đánh dấu **async boundary** và **reactive boundary**.
2. Với mã SQL nối chuỗi, xác định rõ **sink argument** và giải thích vì sao **trim** không phải sanitizer SQL.
3. Sửa SQL bằng placeholder và bound parameters; với ID tài nguyên, bổ sung kiểm tra quyền đối tượng.
4. Tạo ít nhất một test qua **CompletableFuture**, một test qua **Mono/Flux** và một test cho **custom wrapper**.
5. Tạo rule Semgrep đơn giản hoặc chạy CodeQL query phù hợp, ghi kết quả **trước/sau sửa**; báo rõ trường hợp rule bỏ sót.
6. Kiểm thử principal/tenant context khi chuyển executor/scheduler; khi context thiếu phải từ chối an toàn.
7. Tạo test với user A/B bằng data fixture riêng; kiểm tra không lộ data ở response, error hoặc event.
8. Đề xuất hai job CI (static analysis và integration) và cách ghi **scan failures** tách biệt với **no findings**.

**Tiêu chí hoàn thành:** giải thích được đường dữ liệu qua callback/lambda và wrapper, chỉ ra cơ chế bảo vệ đúng sink, cung cấp bằng chứng cho bản sửa và ghi trung thực giới hạn của engine trên các bước bất đồng bộ.

## 18. Câu hỏi tự đánh giá

**Câu 1.** Đầu vào từ **@RequestParam** được truyền sang **@Async** service rồi ghép vào SQL. Việc chạy ở thread khác có làm mất tính không đáng tin của dữ liệu không?

**Câu 2.** Vì sao một rule chỉ tìm **DatabaseClient.sql("..." + input)** có thể bỏ sót mã tạo SQL trong **CustomQueryBuilder** trước khi gọi **sql(...)**?

**Câu 3.** WebFlux pipeline có **map**, **filter**, **publishOn** và **onErrorResume**. Có operator nào mặc nhiên làm sạch dữ liệu cho SQL injection không?

**Câu 4.** Thay nối chuỗi SQL bằng **bind(...)** đã loại bỏ nguy cơ truy cập đơn hàng của người khác chưa?

**Câu 5.** Khi **SecurityContextHolder** không còn giá trị sau khi dùng executor, cách đúng là mặc định chạy với quyền admin hay kiểm tra/propagate identity phù hợp và fail closed?

**Câu 6.** Một **Mono.defer** gọi thanh toán được retry khi timeout. Có thể giả định chỉ có một lần charge không?

**Câu 7.** SAST không thấy luồng từ Kafka producer ở service A đến consumer ở service B. Điều này chứng minh payload an toàn không?

**Câu 8.** CodeQL database build thành công nhưng không chứa module wrapper chung. Có thể kết luận không có finding qua wrapper không?

**Đáp án gợi ý:**

1. Không. Taint gắn với nguồn và cách sử dụng giá trị, không phụ thuộc chỉ vào thread.
2. Rule pattern chỉ khớp cấu trúc trực tiếp; khi ghép chuỗi ở hàm khác cần phân tích flow liên hàm/đúng wrapper model.
3. Không. Phải xử lý đúng ngữ cảnh, ví dụ SQL parameterization; operator tổ chức luồng không phải sanitizer.
4. Chưa. Bound parameters ngăn SQL injection ở câu lệnh nhưng vẫn phải kiểm tra quyền trên tài nguyên/tenant.
5. Cần cơ chế propagation đúng với framework và kiểm tra quyền, từ chối an toàn nếu thiếu context.
6. Không. Retry có thể tạo nhiều lần thực thi; cần idempotency và kiểm thử sandbox có kiểm soát.
7. Không. Ranh giới liên tiến trình có thể nằm ngoài phạm vi SAST; consumer vẫn phải coi dữ liệu là không đáng tin khi cần.
8. Không. Đây là khoảng trống build/extraction coverage; cần sửa phạm vi và quét lại.

**Ghi nhớ:** Với SAST Java/Spring, hãy vẽ đường **source → CompletableFuture/@Async/Mono/Flux → lambda/wrapper → sink**, kiểm tra guard đúng ngữ cảnh và xác minh phân quyền sau những lần chuyển context. **Semgrep/CodeQL** hỗ trợ tìm và giải thích luồng dữ liệu, nhưng cần test rule/model trước khi kết luận; **DAST và integration tests** kiểm tra hành vi runtime trên môi trường an toàn. Mục tiêu CI/CD không chỉ là có báo cáo, mà là biết **đường nào đã được phân tích, đường nào chưa và vì sao**.
