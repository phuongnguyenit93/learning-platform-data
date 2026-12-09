# Thứ tự các lớp chặn và tương tác giữa nhiều chính sách

Một request trong ứng dụng Spring có thể đi qua nhiều lớp kiểm tra: reverse proxy, servlet filter, Spring Security, MVC interceptor, validation, method security, transaction, retry, cache và quy tắc nghiệp vụ. Mỗi lớp có phạm vi và thời điểm chạy riêng. Khi một request bị từ chối, điều quan trọng là biết lớp nào đã quyết định, lớp nào chưa được chạy và tác dụng phụ nào đã xảy ra.

Thứ tự các lớp này không chỉ là chi tiết cấu hình. Nó quyết định request có được xác thực trước khi phân quyền không, CORS preflight có bị chặn nhầm không, validation có chạy trước khi mở transaction không, cache có bỏ qua kiểm tra quyền không, retry có tạo transaction mới cho từng lần thử không và một thao tác bị từ chối có kịp ghi dữ liệu hay không.

Trong lập trình khai báo, các annotation và DSL thường mô tả chính sách cần áp dụng. Spring kết hợp chúng thành một chuỗi thực thi. Muốn chuỗi đó an toàn và dễ dự đoán, cần hiểu các tầng, quy tắc chọn chain, thứ tự advisor, điểm dừng sớm và cách kiểm thử cả kết quả lẫn side effect.

## 1. Bản đồ các lớp xử lý request

Một request HTTP đi vào ứng dụng Spring MVC thường trải qua các tầng khái niệm sau:

~~~mermaid
flowchart TD
    A[Client] --> B[Reverse proxy / API gateway]
    B --> C[Servlet container filters]
    C --> D[Spring Security FilterChainProxy]
    D --> E[DispatcherServlet]
    E --> F[HandlerMapping]
    F --> G[HandlerInterceptor]
    G --> H[Argument binding and validation]
    H --> I[Controller]
    I --> J[Service proxy and AOP advisor chain]
    J --> K[Service method]
    K --> L[Repository and database]
    L --> M[Response conversion]
    M --> N[HTTP response]
~~~

Đây là sơ đồ khái niệm, không phải danh sách tuyệt đối cho mọi ứng dụng. Một số ứng dụng không có gateway, không dùng MVC hoặc đặt một số chức năng ở tầng khác. Thứ tự chi tiết của filter và AOP advisor còn phụ thuộc cấu hình và phiên bản thư viện.

| Lớp | Phạm vi | Có thể dừng request? |
|---|---|---|
| Reverse proxy/gateway | Trước ứng dụng, theo host, IP, route hoặc quota | Có |
| Servlet Filter | Toàn bộ request đi qua servlet mapping | Có |
| Spring Security filter chain | Authentication, authorization, CSRF, security headers và các chính sách liên quan | Có |
| HandlerInterceptor | Request đã được MVC ánh xạ tới handler | Có, qua kết quả của preHandle |
| Binding/validation | Chuyển request thành argument và kiểm tra dữ liệu | Có, thường bằng exception |
| Method security/AOP | Lời gọi method qua Spring proxy | Có, thường bằng exception |
| Transaction | Phạm vi thao tác dữ liệu | Có thể rollback khi lỗi |
| Repository/database | Truy vấn, constraint và ghi dữ liệu | Có thể từ chối hoặc lỗi |

Không phải mọi request đều đi đến controller. Request có thể bị gateway, filter hoặc Spring Security kết thúc trước khi DispatcherServlet xử lý. Một method service cũng có thể không được gọi nếu validation hoặc authorization từ chối trước đó.

## 2. Filter của servlet và Spring Security

### Servlet Filter chạy trước MVC

Servlet Filter nhận request và response ở tầng servlet. Nó có thể kiểm tra header, ghi log, gắn request ID, giới hạn kích thước body, xử lý CORS hoặc chặn request theo chính sách.

Filter có thể:

- Thực hiện công việc trước khi gọi filter tiếp theo.
- Gọi chain.doFilter để chuyển request xuống tầng kế tiếp.
- Thực hiện công việc sau khi tầng dưới trả về.
- Kết thúc sớm bằng cách ghi response mà không gọi chain.doFilter.

Ví dụ filter ghi nhận thời gian:

~~~java
public final class RequestTimingFilter extends OncePerRequestFilter {
    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain filterChain)
            throws ServletException, IOException {

        long started = System.nanoTime();
        try {
            filterChain.doFilter(request, response);
        } finally {
            long elapsed = System.nanoTime() - started;
            // Ghi metric, không ghi nội dung nhạy cảm của request.
        }
    }
}
~~~

Filter dạng wrapper có thể quan sát cả thời gian trước và sau chuỗi xử lý. Nếu filter từ chối request, các filter ở phía sau không chạy; khối finally vẫn chạy để giải phóng tài nguyên hoặc ghi metric.

### Spring Security dùng FilterChainProxy

Spring Security tích hợp vào servlet filter chain thông qua DelegatingFilterProxy và FilterChainProxy. FilterChainProxy chọn một SecurityFilterChain phù hợp với request, sau đó chạy các security filter được cấu hình trong chain đó.

Một SecurityFilterChain có thể chứa các chính sách như:

- Security context và authentication.
- Security headers.
- CORS và CSRF.
- Logout.
- Authentication mechanism như form login, HTTP Basic hoặc bearer token.
- Exception translation.
- Authorization theo request.

Không phải ứng dụng nào cũng bật tất cả các filter trên. Danh sách filter thực tế phụ thuộc cấu hình.

### Thứ tự của các filter

Filter trong Spring Security có thứ tự tương đối được framework đăng ký. Khi thêm filter tùy chỉnh, nên đặt nó trước hoặc sau một filter đã biết bằng API phù hợp, ví dụ:

~~~java
http.addFilterBefore(
    requestIdFilter,
    UsernamePasswordAuthenticationFilter.class
);
~~~

Không nên tự đăng ký cùng một filter ở cả servlet container và SecurityFilterChain nếu chưa hiểu rõ lifecycle, vì filter có thể chạy hai lần. Cũng không nên chọn vị trí tùy tiện chỉ vì một ví dụ trên mạng; hãy xác định nó cần thông tin nào và phải chạy trước/sau quyết định nào.

Ví dụ, filter trích xuất bearer token cần chạy ở vị trí phù hợp để authentication được thiết lập trước authorization. Filter chỉ ghi metric không cần truy cập SecurityContext và có thể nằm ở tầng servlet chung.

### ExceptionTranslationFilter và AuthorizationFilter

Trong chuỗi Spring Security, ExceptionTranslationFilter chuyển các exception bảo mật phát sinh ở tầng phía sau thành hành vi HTTP phù hợp, chẳng hạn bắt đầu authentication entry point cho request chưa xác thực hoặc gọi access-denied handler khi người dùng đã xác thực nhưng không đủ quyền.

AuthorizationFilter thực hiện quyết định authorization cho request theo cấu hình. Khi authorization từ chối, exception được truyền ngược để tầng xử lý security tạo response.

Vì thứ tự và thành phần cụ thể có thể thay đổi theo phiên bản, hãy dùng cấu hình DSL công khai và kiểm tra filter chain thực tế khi debug, thay vì tự sắp xếp lại toàn bộ filter nội bộ.

## 3. Chọn SecurityFilterChain: thứ tự giữa nhiều chain

Một ứng dụng có thể có nhiều SecurityFilterChain, ví dụ:

- API stateless dùng bearer token.
- Khu vực quản trị dùng form login và session.
- Endpoint actuator có chính sách riêng.
- Một số endpoint công khai.

Spring Security chọn chain đầu tiên khớp với request theo thứ tự ưu tiên. Vì vậy, thứ tự giữa các bean chain rất quan trọng. Khi một chain đã khớp, các chain sau không tiếp tục được áp dụng cho request đó.

Ví dụ cấu hình:

~~~java
@Bean
@Order(1)
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    http
        .securityMatcher("/api/**")
        .csrf(csrf -> csrf.disable())
        .sessionManagement(session ->
            session.sessionCreationPolicy(
                SessionCreationPolicy.STATELESS
            )
        )
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/api/public/**").permitAll()
            .anyRequest().authenticated()
        );
    return http.build();
}

@Bean
@Order(2)
SecurityFilterChain webSecurity(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/health").permitAll()
            .anyRequest().authenticated()
        )
        .formLogin(Customizer.withDefaults());
    return http.build();
}
~~~

Trong ví dụ, API chain chỉ nhận request khớp /api/**; các request khác được xử lý bởi web chain. Nếu có chain tổng quát đặt ở thứ tự cao hơn và khớp mọi request, chain API phía sau sẽ không bao giờ được chọn.

### Phân biệt securityMatcher và requestMatchers

- securityMatcher quyết định request nào thuộc một SecurityFilterChain.
- requestMatchers bên trong authorizeHttpRequests quyết định quyền của request sau khi chain đó đã được chọn.

Nhầm hai phạm vi này có thể tạo lỗ hổng hoặc khiến chính sách không chạy như mong đợi. Một endpoint được permitAll trong chain A không có nghĩa chain A chắc chắn được chọn cho endpoint đó.

### Luôn có chain dự phòng phù hợp

Nếu không chain nào khớp, request có thể không đi qua các security filter của Spring Security. Với ứng dụng cần bảo vệ mặc định, hãy cấu hình một chain cuối cùng bao phủ các request còn lại và áp dụng nguyên tắc deny-by-default hoặc authentication-required phù hợp.

Kiểm thử phải xác nhận cả đường dẫn dự kiến thuộc chain nào và đường dẫn ngoài dự kiến không rơi vào vùng không được bảo vệ.

## 4. Thứ tự policy bên trong một SecurityFilterChain

Không phải mọi policy đều là một danh sách authorization đơn giản. Một số filter thiết lập context, một số xác thực danh tính, một số kiểm tra token, một số xử lý lỗi và một số quyết định quyền.

Một thứ tự khái niệm thường gặp:

1. Tạo security context cho request.
2. Áp dụng security headers và CORS phù hợp.
3. Kiểm tra CSRF nếu cơ chế xác thực và cấu hình yêu cầu.
4. Xử lý logout hoặc cơ chế authentication.
5. Thiết lập Authentication trong SecurityContext.
6. Xử lý exception bảo mật từ các bước phía sau.
7. Đánh giá authorization của request.
8. Chuyển request tới DispatcherServlet nếu được phép.

Thứ tự chính xác của các filter được Spring Security quản lý; danh sách trên chỉ giải thích quan hệ chính sách, không phải hướng dẫn tự xếp filter bằng tay.

### CORS cần được xử lý đúng trước authentication

Browser gửi CORS preflight bằng OPTIONS. Preflight thường không mang cookie/session của request thật. Nếu authentication chặn OPTIONS trước khi CORS policy được xử lý, browser có thể không gửi request chính dù endpoint cho phép.

Khi dùng Spring Security, cấu hình CORS tích hợp để preflight được xử lý đúng. Không nên giải quyết bằng cách permitAll mọi OPTIONS trên toàn hệ thống nếu điều đó làm rộng quyền ngoài ý muốn.

### CSRF phụ thuộc cách gửi credential

CSRF đặc biệt quan trọng khi browser tự động gửi credential như cookie/session. Với API dùng bearer token được client chủ động gắn vào Authorization header và không dựa vào cookie tự động, mô hình rủi ro khác; có thể cấu hình CSRF riêng cho chain stateless.

Không nên tắt CSRF chỉ vì ứng dụng có URL bắt đầu bằng /api. Hãy xác định credential có được browser tự động gửi hay không và chain đó có xử lý request từ browser không.

### Authentication phải có trước authorization

Authorization cần một danh tính hoặc principal để quyết định. Nếu request chưa được xác thực, hệ thống thường chuyển sang authentication entry point; nếu đã xác thực nhưng thiếu quyền, hệ thống trả access denied.

Hai kết quả thường khác nhau:

- 401: cần xác thực hoặc credential không hợp lệ.
- 403: đã xác thực nhưng không được phép thực hiện hành động.

Một số hệ thống cố ý dùng 404 để không tiết lộ sự tồn tại của tài nguyên. Hành vi đó phải là chính sách được thiết kế và kiểm thử, không phải kết quả ngẫu nhiên của filter order.

## 5. HandlerInterceptor nằm ở tầng Spring MVC

HandlerInterceptor được gọi sau khi DispatcherServlet đã tìm được handler phù hợp. Nó hữu ích cho các concern gắn với MVC handler, như bổ sung model, ghi nhận metadata của handler hoặc kiểm tra một điều kiện giao diện.

Các callback chính:

- preHandle chạy trước handler; trả false sẽ dừng xử lý handler.
- postHandle chạy sau handler thành công nhưng trước khi render view trong luồng MVC đồng bộ.
- afterCompletion chạy sau khi request hoàn tất và có thể nhận exception.

Ví dụ:

~~~java
public final class TenantHeaderInterceptor implements HandlerInterceptor {
    @Override
    public boolean preHandle(
            HttpServletRequest request,
            HttpServletResponse response,
            Object handler) {

        String tenant = request.getHeader("X-Tenant");
        if (tenant == null || tenant.isBlank()) {
            response.setStatus(HttpServletResponse.SC_BAD_REQUEST);
            return false;
        }
        return true;
    }
}
~~~

Đây chỉ là ví dụ kiểm tra sự hiện diện của header. Không được tin giá trị tenant do client gửi để quyết định quyền truy cập dữ liệu. Phải xác thực tenant thuộc phạm vi principal và áp dụng tenant scoping ở service/repository hoặc một policy đáng tin cậy.

### Interceptor không thay thế Spring Security

Interceptor chạy sau SecurityFilterChain và chỉ trong luồng MVC. Nó không bảo vệ các request không đi qua DispatcherServlet, chẳng hạn một số static resource, servlet khác hoặc endpoint ở tầng khác.

Với authentication và authorization, ưu tiên Spring Security. Interceptor phù hợp với concern riêng của MVC, không phải ranh giới bảo mật duy nhất.

### Async request và callback

Với MVC async processing, request có thể rời servlet thread ban đầu rồi hoàn tất sau. Interceptor có callback liên quan như AsyncHandlerInterceptor.afterConcurrentHandlingStarted. Không nên giả định postHandle và afterCompletion có cùng thời điểm như một request đồng bộ đơn giản.

Nếu lưu context trong ThreadLocal, phải chú ý truyền và dọn context đúng cách khi chuyển thread. Không để tenant, security context hoặc tracing context rò rỉ sang request khác.

## 6. Binding và validation trước khi gọi controller

Trong Spring MVC, request body, path variable, query parameter và form data được chuyển thành argument của handler. Sau đó, validation có thể chạy nếu tham số được đánh dấu phù hợp, ví dụ @Valid hoặc @Validated.

Ví dụ:

~~~java
public record CreateOrderRequest(
    @NotBlank String customerId,
    @NotEmpty List<@Valid OrderLineRequest> lines
) {}

public record OrderLineRequest(
    @NotBlank String productId,
    @Positive int quantity
) {}

@PostMapping("/orders")
ResponseEntity<OrderView> create(
        @Valid @RequestBody CreateOrderRequest request) {
    return ResponseEntity.ok(orderService.create(request));
}
~~~

Nếu binding hoặc validation thất bại, controller method có thể chưa được gọi. Điều này giúp tránh mở transaction hoặc thực hiện side effect cho payload sai định dạng.

### Validation ở nhiều tầng có mục đích khác nhau

- Request validation kiểm tra dữ liệu đầu vào và định dạng.
- Method validation kiểm tra contract của lời gọi method, tùy cách cấu hình Spring và Bean Validation.
- Domain validation kiểm tra bất biến nghiệp vụ.
- Database constraint bảo vệ tính toàn vẹn ở tầng lưu trữ.

Không nên dồn mọi quy tắc vào annotation ở controller. Một quy tắc nghiệp vụ phải còn hiệu lực khi service được gọi từ message listener, batch job hoặc một controller khác.

### Method validation và proxy

Method validation trong Spring có thể được thực hiện qua proxy hoặc cơ chế MVC tùy phiên bản và cách bật. Với method validation dựa trên AOP, lời gọi nội bộ trong cùng object (self-invocation) có thể không đi qua proxy nên advice không chạy.

Hãy xác định rõ validation đang được áp dụng ở ranh giới nào. Test gọi qua bean Spring thực tế, không chỉ tạo object bằng new rồi kỳ vọng interceptor tự hoạt động.

## 7. Method security và AOP advisor

### Method security bảo vệ ranh giới service

Method security áp dụng quyền tại lời gọi method, hữu ích khi cùng một service được gọi từ REST controller, message listener, scheduled job hoặc code nội bộ.

Ví dụ:

~~~java
@Service
public class InvoiceService {
    @PreAuthorize("hasAuthority('invoice:read')")
    public InvoiceView getInvoice(String invoiceId) {
        // Đọc hóa đơn theo phạm vi tenant của principal.
        return loadInvoice(invoiceId);
    }

    @PreAuthorize("hasAuthority('invoice:approve')")
    public void approve(String invoiceId) {
        // Thực hiện phê duyệt.
    }
}
~~~

Method security phải được bật theo cấu hình ứng dụng, ví dụ @EnableMethodSecurity. Annotation không tự có hiệu lực chỉ vì xuất hiện trên method.

Method security thường được áp dụng qua Spring AOP proxy. Lời gọi từ một method sang method khác trên cùng instance (self-invocation) không đi qua proxy nên có thể bỏ qua @PreAuthorize. Đặt ranh giới được bảo vệ ở bean/service phù hợp và kiểm thử bằng cách gọi qua bean Spring thực tế.

### PreAuthorize và PostAuthorize

- @PreAuthorize đánh giá quyền trước khi method body chạy.
- @PostAuthorize đánh giá sau khi method trả kết quả và có thể kiểm tra object trả về.
- @PreFilter và @PostFilter có thể lọc tham số hoặc kết quả theo biểu thức.

Với thao tác ghi dữ liệu, dùng @PreAuthorize để chặn trước side effect. Không dùng @PostAuthorize làm cơ chế chính để bảo vệ lệnh ghi: nếu transaction đã commit trước khi post-authorization từ chối, dữ liệu có thể đã thay đổi dù client nhận 403.

### AOP advisor là một chuỗi bao quanh lời gọi method

Spring AOP có thể áp dụng nhiều advisor trên cùng một bean:

- Method security.
- Transaction management.
- Retry.
- Cache.
- Metrics hoặc tracing.
- Audit.

Có thể hình dung chúng như các wrapper lồng nhau. Advisor ngoài cùng chạy phần trước khi gọi advisor bên trong, sau đó chạy phần sau khi advisor bên trong trả kết quả.

Ví dụ về mặt khái niệm:

~~~text
Security advice
  -> Transaction advice
      -> Retry advice
          -> Service method
~~~

Đây chỉ là một cấu hình giả định. Thứ tự thực tế phụ thuộc order của advisor và cấu hình framework; không được suy ra từ thứ tự annotation xuất hiện trên source.

### @Order và thứ tự advisor

Spring cho phép điều khiển thứ tự một số advisor bằng Ordered, @Order hoặc thuộc tính order của cấu hình tương ứng. Tuy nhiên, không phải mọi annotation có một order độc lập có thể tự do sắp xếp. Hãy xác định advisor nào đang được đăng ký, order mặc định là gì và cấu hình nào có hiệu lực trong phiên bản đang dùng.

Nếu hai concern có thứ tự quan trọng, hãy cấu hình tường minh, ghi lại lý do và có integration test xác minh. Tránh phụ thuộc vào thứ tự đăng ký bean không được cam kết.

## 8. Transaction, retry và side effect

### Validation và authorization nên chặn trước khi ghi

Một thao tác ghi an toàn thường theo thứ tự:

1. Xác thực principal.
2. Kiểm tra quyền trên loại hành động.
3. Kiểm tra tenant và quyền trên tài nguyên cụ thể.
4. Kiểm tra định dạng đầu vào.
5. Kiểm tra bất biến nghiệp vụ cần thiết.
6. Bắt đầu transaction cho phần cập nhật.
7. Ghi dữ liệu và commit.
8. Phát sự kiện sau commit hoặc qua outbox.

Một số kiểm tra domain cần nằm trong transaction để tránh race condition. Ví dụ kiểm tra tồn kho rồi giảm tồn kho phải được bảo vệ bởi transaction và locking/constraint phù hợp; chỉ kiểm tra trước transaction có thể tạo race.

### Retry bên ngoài transaction hay transaction bên ngoài retry?

Thứ tự này tạo hành vi khác nhau:

~~~text
Retry
  -> Transaction
      -> One attempt
~~~

Trong cách bố trí này, mỗi lần retry có thể đi qua một transaction mới. Đây thường là mong muốn khi một lần thử thất bại và transaction bị rollback.

~~~text
Transaction
  -> Retry
      -> Attempt 1
      -> Attempt 2
~~~

Trong cách bố trí này, các lần thử có thể nằm trong cùng transaction. Nếu một lần thử đánh dấu transaction rollback-only, các lần thử tiếp theo có thể không cứu được transaction đó.

Đây là lý do phải hiểu advisor order khi kết hợp @Retryable và @Transactional. Không nên giả định hai annotation tự động tạo đúng thứ tự mong muốn trong mọi cấu hình.

### Retry không làm side effect trở nên an toàn

Một lần request timeout có thể xảy ra sau khi server đã commit. Retry có thể tạo đơn hàng thứ hai nếu thao tác không idempotent.

Với command có thể được gửi lặp, dùng idempotency key hoặc business key duy nhất, lưu kết quả xử lý và bảo vệ cập nhật bằng transaction/constraint. Không retry mù quáng các lỗi không tạm thời như validation, authorization hoặc dữ liệu xung đột.

### Audit và outbox

Nếu audit event phải nhất quán với thay đổi dữ liệu, ghi audit record trong cùng transaction hoặc dùng transactional outbox. Gửi message trực tiếp trước commit có thể khiến consumer nhận event cho một thay đổi sau đó rollback; gửi sau commit nhưng process chết giữa hai bước có thể làm mất event.

Outbox lưu event cùng transaction với dữ liệu nghiệp vụ; publisher gửi lại event chưa phát. Consumer cần idempotent vì message có thể được giao nhiều lần.

## 9. Cache và bảo mật phải phối hợp

Cache làm giảm chi phí nhưng có thể thay đổi đường đi của lời gọi. Nếu cache advice là wrapper ngoài method security, cache hit có thể trả kết quả mà không chạy security advice bên trong.

Ví dụ chuỗi rủi ro:

~~~text
Cache advice
  -> Method security
      -> Service method
~~~

Khi cache hit, lời gọi có thể dừng ở cache và không đi sâu tới method security. Vì vậy, không dựa vào method security nằm bên trong cache để bảo vệ dữ liệu trả về.

### Cách thiết kế an toàn

- Đảm bảo authorization được thực hiện trước khi trả dữ liệu cache.
- Đưa tenant/user hoặc phạm vi quyền cần thiết vào cache key nếu kết quả khác nhau theo principal.
- Không dùng cache chia sẻ cho dữ liệu nhạy cảm nếu chưa chứng minh key và policy isolation.
- Invalidate cache sau mutation theo đúng entity và tenant.
- Kiểm thử hai principal có quyền khác nhau trên cùng cache key.

Một lựa chọn là đặt kiểm tra quyền ở tầng gọi trước cache, hoặc thiết kế cache chỉ chứa dữ liệu không phụ thuộc principal rồi lọc sau khi lấy. Cách chọn phụ thuộc mô hình dữ liệu và chi phí.

## 10. Rate limit, tenant và thứ tự kiểm tra

Rate limiting có thể đặt ở nhiều tầng:

| Loại giới hạn | Thông tin cần có | Vị trí phù hợp |
|---|---|---|
| Theo IP/nguồn mạng | IP đã được xác minh qua proxy tin cậy | Gateway hoặc filter sớm |
| Theo client/API key | Danh tính client | Sau bước xác thực credential |
| Theo user | Principal | Sau authentication |
| Theo tenant | Tenant đã được xác thực và kiểm tra thuộc principal | Sau tenant resolution và authorization cơ bản |
| Theo tài nguyên/nghiệp vụ | Entity ID và quyền truy cập | Service/domain boundary |

Không tin X-Forwarded-For hoặc header tenant do client tự gửi nếu gateway chưa cấu hình danh sách proxy tin cậy và chuẩn hóa header. Nếu không, client có thể giả mạo IP hoặc tenant để né quota.

Rate limit quá sớm có thể không biết user/tenant; quá muộn có thể để request tốn tài nguyên trước khi bị giới hạn. Hãy chọn điểm dựa trên dữ liệu cần có và chi phí cần bảo vệ.

## 11. Bảng tương tác giữa các chính sách

| Chính sách A | Chính sách B | Thứ tự/quan hệ cần bảo đảm | Lỗi nếu sắp xếp sai |
|---|---|---|---|
| CORS | Authentication | Preflight phải được xử lý đúng trước khi yêu cầu credential của request thật | Browser không gửi request chính |
| Authentication | Authorization | Có principal trước khi đánh giá quyền | Không phân biệt đúng 401/403 |
| Tenant resolution | Data access | Tenant phải được xác thực và gắn với principal trước khi truy vấn | Truy cập chéo tenant |
| Request validation | Transaction | Loại input sai trước khi mở transaction; domain invariant vẫn được bảo vệ trong transaction | Tốn tài nguyên hoặc race condition |
| PreAuthorize | Transaction | Kiểm tra quyền trước phần thân method và mọi advice có side effect | Advice khác có thể thực hiện side effect trước khi quyền được kiểm tra nếu order sai |
| PostAuthorize | Ghi dữ liệu | Không dùng post-check làm hàng rào chính cho mutation | Có thể commit rồi mới trả 403 |
| Retry | Transaction | Chọn rõ một transaction mỗi lần thử hay một transaction bao quanh retry | Retry trong transaction rollback-only |
| Security | Cache | Authorization phải có hiệu lực cả khi cache hit | Rò rỉ dữ liệu giữa user/tenant |
| Rate limit | Authentication | Đặt theo loại quota và danh tính cần dùng | Chặn nhầm hoặc dễ né quota |
| Audit | Transaction | Audit phải nhất quán với commit, thường qua cùng transaction/outbox | Audit sai hoặc mất event |

Các chính sách có thể được thực thi ở nhiều tầng. Bảng trên nêu quan hệ cần thiết, không áp đặt một thứ tự duy nhất cho mọi ứng dụng.

### Filter trong Spring Integration message flow

Spring Integration cũng có MessageFilter trong IntegrationFlow DSL. Đây là bộ lọc message trong luồng tích hợp, khác với servlet Filter và Spring Security filter. MessageFilter đánh giá payload hoặc message theo selector; message được chấp nhận đi tiếp, message bị loại có thể bị discard hoặc phát sinh lỗi tùy cấu hình.

Ví dụ một luồng xử lý đơn hàng:

~~~java
@Bean
IntegrationFlow orderFlow(
        OrderPolicy policy,
        OrderNormalizer normalizer,
        OrderValidator validator) {

    return IntegrationFlow.from("orders.input")
        .filter(
            OrderMessage.class,
            policy::isAllowed,
            spec -> spec.throwExceptionOnRejection(true)
        )
        .transform(OrderMessage.class, normalizer::normalize)
        .filter(
            OrderMessage.class,
            validator::isValid,
            spec -> spec.throwExceptionOnRejection(true)
        )
        .route(OrderMessage.class, OrderMessage::type, mapping -> {
            mapping.channelMapping("PAYMENT", "orders.payment");
            mapping.channelMapping("REFUND", "orders.refund");
        })
        .get();
}
~~~

Đây là ví dụ minh họa Java DSL; selector, payload type và endpoint cần khớp model thực tế của ứng dụng. Thứ tự ở đây có ý nghĩa: policy kiểm tra message trước khi biến đổi, normalizer chuẩn hóa payload, validator kiểm tra cấu trúc/nghiệp vụ rồi router chọn nhánh. Nếu policy cần trường đã chuẩn hóa, phải đổi vị trí có chủ đích và kiểm tra rằng bước chuẩn hóa không làm mất dữ liệu cần cho quyết định.

Một filter bị từ chối không đồng nghĩa với lỗi HTTP 403. Trong message flow, message có thể bị bỏ qua, chuyển tới discard channel hoặc làm phát sinh MessageRejectedException. Hãy chọn hành vi rõ ràng để message không biến mất âm thầm khi nghiệp vụ cần biết việc từ chối.

ChannelInterceptor có phạm vi khác: nó quan sát thao tác gửi/nhận trên MessageChannel, ví dụ preSend, postSend, afterSendCompletion, preReceive và postReceive. Nó không thay thế filter/handler trong IntegrationFlow và không tự kiểm tra toàn bộ quy tắc nghiệp vụ của message. Endpoint advice chain lại bao quanh lời gọi handler, có thể áp dụng retry hoặc transaction cho endpoint cụ thể. Cần phân biệt ba phạm vi này khi xác định policy chạy ở đâu.

Khi message đi qua nhiều channel hoặc được nhận từ broker, không mặc định tin tenant, user hay authority nằm trong message header. Chỉ dùng metadata được tạo hoặc xác minh tại ingress đáng tin cậy; nếu message đến từ nguồn ngoài, xác thực chữ ký/credential và gắn identity đã xác minh trước khi áp dụng policy.

Kiểm thử IntegrationFlow nên xác nhận message hợp lệ đi tới đúng endpoint/nhánh, message bị filter loại không gọi handler phía sau, và chế độ discard hay exception đúng với hợp đồng. Nếu dùng error channel, kiểm tra exception được chuyển tới đúng flow xử lý lỗi; nếu dùng ChannelInterceptor, kiểm tra callback send/receive và dọn context khi thao tác thất bại.

## 12. Điểm dừng sớm và mã lỗi

Một request có thể dừng ở nhiều tầng. Cần biết tầng nào chịu trách nhiệm tạo response:

| Điểm dừng | Ví dụ | Kết quả thường gặp |
|---|---|---|
| Gateway | Quota vượt ngưỡng, IP bị chặn | 429, 403 hoặc response riêng |
| Authentication filter | Token thiếu/hết hạn | 401 |
| Authorization filter | Thiếu authority | 403 |
| CSRF filter | CSRF token không hợp lệ | 403 |
| MVC binding/validation | JSON sai hoặc field không hợp lệ | 400 hoặc response validation tùy cấu hình |
| Method security | @PreAuthorize từ chối | 403 hoặc access-denied response |
| Domain service | Trạng thái nghiệp vụ không cho phép | 409, 422 hoặc mã lỗi theo hợp đồng |
| Database | Constraint violation | Được ánh xạ thành lỗi phù hợp, thường 409/400 tùy trường hợp |

Không nên biến mọi exception thành 500 hoặc trả cùng một thông báo không có mã lỗi. Response cần nhất quán nhưng không tiết lộ thông tin nhạy cảm, chẳng hạn chi tiết vì sao một tài nguyên bí mật tồn tại.

### Exception ở security filter khác exception trong MVC

Spring Security filter chạy trước DispatcherServlet. @ControllerAdvice thường xử lý exception trong luồng MVC; nó không tự động xử lý mọi exception được ném ra trước khi DispatcherServlet nhận request.

Vì vậy:

- Authentication failure dùng AuthenticationEntryPoint hoặc cơ chế tương ứng.
- Access denied trong security layer dùng AccessDeniedHandler.
- Exception trong controller/service có thể được xử lý bởi @ExceptionHandler hoặc @ControllerAdvice.
- Exception trong servlet filter tùy chỉnh cần có chiến lược xử lý response rõ ràng.

Nếu muốn cùng một định dạng lỗi JSON, hãy cấu hình các điểm xử lý tương ứng để chúng tuân theo cùng error schema.

## 13. Ví dụ cấu hình kết hợp nhiều lớp

Giả sử một API tạo hóa đơn có các yêu cầu:

- Chỉ user đã xác thực mới truy cập.
- User phải có authority invoice:create.
- Tenant trong request phải thuộc principal.
- Payload phải hợp lệ.
- Thao tác tạo hóa đơn nằm trong transaction.
- Retry chỉ áp dụng cho lỗi tạm thời và phải idempotent.
- Audit event chỉ được phát sau khi dữ liệu commit.

Một cách phân lớp:

~~~java
@RestController
@RequestMapping("/api/invoices")
class InvoiceController {
    private final InvoiceService invoiceService;

    InvoiceController(InvoiceService invoiceService) {
        this.invoiceService = invoiceService;
    }

    @PostMapping
    ResponseEntity<InvoiceView> create(
            @Valid @RequestBody CreateInvoiceRequest request,
            Authentication authentication) {

        InvoiceView created = invoiceService.create(
            authentication.getName(),
            request
        );
        return ResponseEntity.status(HttpStatus.CREATED).body(created);
    }
}

@Service
class InvoiceService {
    @PreAuthorize("hasAuthority('invoice:create')")
    @Transactional
    public InvoiceView create(
            String actorId,
            CreateInvoiceRequest request) {
        // Xác minh tenant thuộc actor và kiểm tra invariant nghiệp vụ.
        // Lưu invoice và outbox event trong cùng transaction.
        return createInvoiceAndOutbox(actorId, request);
    }
}
~~~

Đoạn mã minh họa ranh giới. Trong ứng dụng thực tế, actorId không nên được tin từ request body; lấy principal từ SecurityContext hoặc truyền một context đã được xác thực. Kiểm tra tenant phải dùng dữ liệu đáng tin cậy và service phải được gọi qua Spring proxy để method security và transaction advice có hiệu lực.

Nếu bổ sung retry, cần xác định advisor order và idempotency key. Không thêm @Retryable một cách máy móc lên method ghi dữ liệu mà chưa biết transaction nào được tạo cho mỗi lần thử.

## 14. Kiểm thử thứ tự và tương tác giữa các lớp

### Kiểm thử kết quả là chưa đủ

Một request trả 403 chưa chứng minh hệ thống chặn đúng chỗ. Có thể service đã ghi dữ liệu rồi mới bị post-authorization từ chối. Cần kiểm tra:

- Response status và error body.
- Service có được gọi hay không.
- Repository có thực hiện write hay không.
- Transaction có commit hay rollback.
- Cache có được đọc hoặc ghi không.
- Audit/outbox event có xuất hiện không.
- Filter/interceptor nào đã chạy.

### Kiểm thử SecurityFilterChain

Dùng MockMvc với Spring Security test support để kiểm tra:

- Request vào API chọn đúng chain.
- Request thiếu token bị 401.
- User đã xác thực nhưng thiếu authority bị 403.
- User đủ quyền được phép đi tiếp.
- Preflight OPTIONS nhận CORS response phù hợp.
- Request ngoài matcher vẫn được chain dự phòng bảo vệ.

Nên kiểm thử theo hành vi quan sát được, không phụ thuộc quá nhiều vào danh sách nội bộ của từng filter vì chi tiết này có thể thay đổi giữa phiên bản.

### Kiểm thử MVC interceptor và validation

Tạo test cho:

- preHandle trả false thì controller không được gọi.
- Request body sai validation trả lỗi theo schema.
- Request hợp lệ đi tới controller.
- Async request không để context hoặc ThreadLocal rò rỉ.

### Kiểm thử AOP advisor order

Có thể tạo các advice hoặc collaborator ghi nhận sự kiện vào một list:

~~~text
security-before
transaction-begin
retry-attempt-1
service-call
transaction-rollback
retry-attempt-2
service-call
transaction-commit
security-after
~~~

Đây là một trace mong đợi cho một thiết kế cụ thể, không phải thứ tự mặc định của Spring. Test cần so sánh trace với thứ tự mà ứng dụng chủ động cấu hình.

### Kiểm thử không có side effect khi bị từ chối

Ví dụ user không có quyền approve:

- Response là 403.
- Service method body không chạy nếu PreAuthorize ở proxy boundary.
- Database không có thay đổi.
- Không có outbox event.
- Không có cache entry chứa kết quả không được phép.

Đây là kiểm thử quan trọng hơn việc chỉ assert status code.

### Kiểm thử cache và tenant isolation

Chạy hai principal thuộc hai tenant khác nhau, gọi cùng endpoint và cùng entity ID logic. Xác nhận:

- Cache key tách biệt theo phạm vi cần thiết.
- Không trả response của tenant A cho tenant B.
- Authorization vẫn được thực hiện khi cache hit.
- Invalidation sau mutation không xóa nhầm cache của tenant khác.

### Kiểm thử retry và transaction

Giả lập lần thử đầu gặp lỗi tạm thời và lần hai thành công. Kiểm tra:

- Có transaction mới cho mỗi attempt nếu đó là yêu cầu.
- Lần thử thất bại không để lại dữ liệu dở dang.
- Idempotency key ngăn ghi trùng.
- Outbox event chỉ đại diện cho kết quả đã commit.
- Lỗi không retryable không bị thử lại.

## 15. Quan sát thứ tự trong môi trường chạy

Khi request bị chặn bất ngờ, cần có thông tin để xác định tầng quyết định:

- Request ID hoặc trace ID xuyên suốt gateway, servlet và service.
- Security chain được chọn và route matcher phù hợp.
- Authentication result và authorization decision ở mức không lộ credential.
- Handler/controller được ánh xạ.
- Method service được gọi hay bị method security chặn.
- Transaction bắt đầu, commit hoặc rollback.
- Cache hit/miss và tenant scope.
- Retry attempt, exception class và kết quả cuối.

Không log access token, cookie, mật khẩu, payload nhạy cảm hoặc biểu thức authorization chứa dữ liệu bí mật. Log decision, mã policy và định danh đã được làm sạch là đủ cho phần lớn điều tra.

Spring Security debug logging có thể giúp xem filter chain trong môi trường phát triển. Không nên bật log quá chi tiết lâu dài trong production nếu nó làm lộ dữ liệu hoặc tạo lượng log lớn.

## 16. Quy trình xác định thứ tự phù hợp

Khi thêm một policy mới, hãy trả lời lần lượt:

1. Policy cần dữ liệu nào: IP, token, principal, tenant, request body, entity hay kết quả method?
2. Tầng sớm nhất nào đã có đủ dữ liệu đáng tin cậy đó?
3. Policy có cần chặn request trước khi vào MVC không?
4. Policy có cần chạy trước transaction, cache hoặc retry không?
5. Khi từ chối, response do gateway, security handler, MVC hay filter tự tạo?
6. Side effect nào phải chắc chắn chưa xảy ra khi policy từ chối?
7. Có policy khác nào có thể bypass do short-circuit hoặc cache hit không?
8. Test nào chứng minh thứ tự và kết quả mong muốn?

Sau đó ghi thứ tự như một hợp đồng của ứng dụng, cấu hình tường minh nơi có thể và kiểm thử bằng trace hoặc side-effect assertion. Đừng để thứ tự quan trọng phụ thuộc vào thứ tự file cấu hình hoặc việc component được đăng ký trước tình cờ.

## 17. Những hiểu lầm thường gặp

**“Tất cả annotation Spring đều chạy theo thứ tự xuất hiện trên method.”** Không đúng. Annotation thường được xử lý bởi advisor hoặc subsystem riêng; thứ tự phụ thuộc cấu hình và order.

**“SecurityFilterChain có nhiều bean thì tất cả cùng chạy.”** Không đúng. FilterChainProxy chọn chain đầu tiên khớp request.

**“requestMatchers và securityMatcher giống nhau.”** Không đúng. Một cái chọn chain; cái kia áp dụng authorization bên trong chain đã chọn.

**“HandlerInterceptor là đủ để bảo vệ endpoint.”** Không đúng. Nó thuộc MVC và chạy sau filter chain; không phải mọi request đều đi qua MVC.

**“@PostAuthorize bảo đảm mutation không được commit khi người dùng thiếu quyền.”** Không đúng. Post-check xảy ra sau method body; transaction có thể đã commit tùy advisor order. Dùng pre-authorization cho quyền cần kiểm tra trước side effect.

**“@Transactional và @Retryable tự phối hợp theo cách an toàn.”** Không đúng. Advisor order quyết định transaction bao quanh retry hay mỗi lần thử có transaction riêng.

**“Cache hit vẫn luôn chạy method security.”** Không đúng nếu cache advice nằm ngoài security advice. Phải thiết kế thứ tự và cache key để không rò dữ liệu.

**“@ControllerAdvice xử lý mọi exception của request.”** Không đúng. Exception trong security/servlet filter trước DispatcherServlet cần handler ở tầng tương ứng.

**“Trả 403 là đủ chứng minh request bị chặn an toàn.”** Không đúng. Cần xác nhận không có write, event, cache hoặc side effect xảy ra trước khi từ chối.

## 18. Tự kiểm tra mức độ hiểu

1. Request đi qua những tầng nào trước khi tới controller trong một ứng dụng Spring MVC?
2. FilterChainProxy chọn SecurityFilterChain theo quy tắc nào?
3. Khác biệt giữa securityMatcher và requestMatchers là gì?
4. Vì sao CORS preflight có thể bị lỗi nếu authentication chặn OPTIONS quá sớm?
5. HandlerInterceptor có giới hạn nào khiến nó không thay thế Spring Security?
6. Vì sao @PreAuthorize phù hợp hơn @PostAuthorize để bảo vệ một thao tác ghi?
7. Advisor order làm thay đổi cách @Retryable và @Transactional tương tác ra sao?
8. Cache advice nằm ngoài method security có thể tạo lỗ hổng nào?
9. Vì sao @ControllerAdvice không tự xử lý mọi lỗi trong security filter chain?
10. Khi test một request bị từ chối, ngoài status code cần xác minh những side effect nào?

Các lớp chặn trong Spring tạo thành một chuỗi chính sách có phạm vi và thời điểm khác nhau. Hãy chọn đúng tầng theo dữ liệu mà policy cần, phân biệt việc chọn SecurityFilterChain với authorization bên trong chain, và cấu hình tường minh thứ tự giữa method security, transaction, retry và cache. Kiểm thử phải chứng minh request bị từ chối ở đúng ranh giới và không để lại side effect ngoài ý muốn.
