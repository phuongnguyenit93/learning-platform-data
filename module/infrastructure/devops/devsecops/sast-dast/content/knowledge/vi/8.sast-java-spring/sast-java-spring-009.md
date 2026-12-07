# Phân tích kiểm soát quyền tại endpoint, phương thức và đối tượng dữ liệu

Trong ứng dụng Java/Spring, kiểm soát quyền không chỉ là kiểm tra người dùng đã đăng nhập. Một request đi qua **Spring Security filter chain**, được chuyển tới **controller**, gọi **service method** và cuối cùng truy vấn hoặc sửa **bản ghi dữ liệu**. Mỗi tầng trả lời một câu hỏi khác nhau:

- **Endpoint:** Ai được gọi URL và HTTP method này?
- **Phương thức:** Ai được thực hiện chức năng nghiệp vụ cụ thể này?
- **Đối tượng dữ liệu:** Người gọi có được đọc, sửa hoặc xóa **đúng bản ghi, tenant và trường dữ liệu** đang được yêu cầu hay không?

Một endpoint yêu cầu đăng nhập vẫn có thể lộ đơn hàng của người khác. Một service gắn `@PreAuthorize("hasRole('USER')")` vẫn có thể đọc bản ghi theo ID do client gửi mà không kiểm tra chủ sở hữu. Ngược lại, một repository đã lọc theo owner không làm thay cho việc giới hạn các chức năng quản trị.

Bài học thuộc chương **SAST Java và Spring** của module **DEVSECOPS_SAST_DAST**. Trọng tâm là cách đọc code, lần dấu hiệu kiểm soát quyền với Semgrep/CodeQL, xác minh cảnh báo sai và xây regression test. DAST bằng OWASP ZAP hoặc kiểm thử API bổ sung chứng cứ hành vi của ứng dụng thực sự chạy.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Vẽ đường đi của request từ filter chain đến controller, service, repository và dữ liệu trả về.
2. Phân biệt authentication, authorization tại endpoint, method security và object-level authorization.
3. Đọc cấu hình `SecurityFilterChain`, `authorizeHttpRequests`, `@EnableMethodSecurity`, `@PreAuthorize`, `@PostAuthorize` và hiểu giới hạn của chúng.
4. Phát hiện mẫu BOLA/IDOR, thiếu kiểm tra tenant, ghi/xóa đối tượng không đúng quyền và các đường bypass proxy.
5. Đối chiếu findings SAST với vị trí kiểm tra quyền thật, tránh kết luận chỉ từ một annotation.
6. Viết kiểm thử negative/positive với user A, user B, admin, tenant khác và HTTP method khác nhau.
7. Gắn kết việc phân tích với CI/CD và quy trình triage lỗ hổng theo CWE.

## 1. Ba tầng kiểm soát quyền và ranh giới tin cậy

### 1.1. Luồng một request đọc đơn hàng

Ví dụ: Alice gửi `GET /api/orders/42` đến ứng dụng Spring Boot. `42` là ID đơn hàng, không phải bằng chứng Alice sở hữu đơn đó.

```mermaid
flowchart TD
    U["Client: GET /api/orders/42"] --> F["Spring Security filter chain"]
    F --> R{"Endpoint/method được phép?"}
    R -- "Không" --> X["401 / 403 theo cơ chế xác thực"]
    R -- "Có" --> C["OrderController.get(42)"]
    C --> M["OrderService.readOwned(42)"]
    M --> P{"Method security và ngữ cảnh người gọi"}
    P -- "Không đạt" --> X
    P -- "Đạt" --> D["Repository: id + owner/tenant"]
    D --> DB[("Database")]
    DB --> O{"Tìm thấy bản ghi trong phạm vi quyền?"}
    O -- "Không" --> N["404 hoặc kết quả từ chối theo chính sách"]
    O -- "Có" --> DTO["Response DTO được phép công bố"]
    DTO --> U
```

Sơ đồ minh họa một thiết kế kết hợp cả ba lớp. Spring không tự tạo đầy đủ các kiểm tra này chỉ vì đã thêm dependency Spring Security; ứng dụng phải cấu hình đúng.

| Tầng | Đối tượng được kiểm tra | Ví dụ kiểm soát | Nếu chỉ có tầng này |
| --- | --- | --- | --- |
| **Endpoint authorization** | URL, HTTP method, nhóm tài nguyên, loại principal | `GET /api/orders/**` cần authority `ORDER_READ` | Người có quyền gọi route vẫn có thể yêu cầu ID của người khác |
| **Method authorization** | Phương thức nghiệp vụ, tham số, principal, kết quả | `@PreAuthorize` trước khi gọi `readOwned` | Một role hợp lệ vẫn có thể truy cập object ngoài quyền nếu điều kiện thiếu owner/tenant |
| **Object/data authorization** | Từng hàng, object, tenant, trường, quan hệ sở hữu | `findByIdAndOwnerUsername(id, auth.name)` | Nếu thiếu endpoint/method policy, các chức năng khác hoặc route admin có thể bị lộ |

**Defense in depth** hữu ích nhưng không nên nhân bản chính sách mâu thuẫn ở nhiều nơi. Một chính sách có thể được triển khai ở service hoặc repository với cấu trúc tập trung; điều cốt lõi là mọi đường truy cập tới tài nguyên đều thực thi chính sách đó.

### 1.2. Authentication không phải authorization

- **Authentication (xác thực):** principal nào đang gọi? Ví dụ phiên/JWT hợp lệ đại diện Alice.
- **Authorization (phân quyền):** Alice được phép thực hiện hành động `read` trên đơn `42` hay không?
- **Ownership/tenant membership:** đơn `42` thuộc ai; Alice có thuộc tenant được phép và có quyền theo chính sách không?

`isAuthenticated()` và `hasRole('USER')` không tự trả lời được câu hỏi người dùng có quyền với **đối tượng cụ thể**.

## 2. Xây ma trận quyền trước khi xem code

Không có ma trận nghiệp vụ, scanner rất khó quyết định một endpoint “thiếu” điều gì. Ví dụ giả định của hệ thống đơn hàng:

| Tài nguyên / thao tác | Anonymous | Buyer Alice (tenant A) | Buyer Bob (tenant B) | Support (tenant A) | Global admin |
| --- | --- | --- | --- | --- | --- |
| `GET /api/catalog` | Cho phép | Cho phép | Cho phép | Cho phép | Cho phép |
| `GET /api/orders/{id}` đơn của Alice | Từ chối | Cho phép | Từ chối | Chỉ nếu được phân quyền hỗ trợ | Theo policy quản trị |
| `GET /api/orders/{id}` đơn của Bob | Từ chối | Từ chối | Cho phép | Từ chối | Theo policy quản trị |
| `PATCH /api/orders/{id}` | Từ chối | Chỉ trạng thái/trường cho phép | Tương tự với đơn của Bob | Theo use case hỗ trợ | Theo policy |
| `DELETE /api/orders/{id}` | Từ chối | Thường không cho phép hoặc theo trạng thái | Tương tự | Theo policy | Theo policy |
| `GET /api/admin/orders` | Từ chối | Từ chối | Từ chối | Tùy phạm vi được cấp | Theo policy |

Các vai trò và quyền này chỉ là ví dụ. Trong hệ thống thật, cần xác định **quyền thao tác, tenant, loại dữ liệu và trạng thái nghiệp vụ**, không suy ngược từ tên lớp/controller.

### 2.1. Bề mặt không chỉ là GET

Cùng một tài nguyên có thể có:

- `GET /api/orders/{id}` — đọc.
- `PATCH /api/orders/{id}` — sửa một số trường.
- `POST /api/orders/{id}/cancel` — hủy theo workflow.
- `DELETE /api/orders/{id}` — xóa.
- `GET /api/orders/export` — xuất hàng loạt.
- Message handler / scheduled job — truy cập dữ liệu không qua HTTP.

Một rule kiểm tra riêng `@GetMapping` không đủ bao phủ hệ thống. Scanner cần xem `@RequestMapping`, composed annotations, router functions nếu có, gateway mappings, service calls và những entrypoint không phải HTTP.

## 3. Phân tích phân quyền tại endpoint với Spring Security

Trong Spring Security hiện đại, cấu hình `SecurityFilterChain` thường dùng DSL `authorizeHttpRequests` để áp dụng điều kiện trên request.

### 3.1. Ví dụ cấu hình giới hạn rõ method và URL

Ví dụ minh họa cú pháp Java/Spring Security 6, giả định hệ thống đã cấu hình cơ chế authentication riêng:

```java
@Configuration
@EnableWebSecurity
@EnableMethodSecurity
class SecurityConfig {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/catalog/**")
                .permitAll()
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("ORDER_READ")
            .requestMatchers(HttpMethod.PATCH, "/api/orders/**")
                .hasAuthority("ORDER_WRITE")
            .requestMatchers("/api/admin/**")
                .hasRole("ADMIN")
            .anyRequest()
                .denyAll()
        );

        // Thiết lập authentication/session/JWT phù hợp với ứng dụng ở nơi khác.
        // Không tự vô hiệu hóa CSRF cho ứng dụng dùng cookie phiên.
        return http.build();
    }
}
```

Đoạn code cố ý tập trung vào authorization; nó **chưa phải SecurityConfig sẵn sàng production**. Cần cấu hình authentication provider, session hoặc resource server, xử lý lỗi, CSRF và các filter chain khác theo mô hình thực tế.

Một số điểm cần đọc khi phân tích:

1. **Rule order:** các matcher cụ thể nên được đặt trước matcher rộng hơn vì điều kiện được xét theo thứ tự. Một rule `/api/**` quá rộng đặt trước `/api/admin/**` có thể làm rule admin không được chọn.
2. **HTTP method:** quyền đọc và quyền sửa cần khác nhau. Chỉ bảo vệ `GET` không nói gì về `PATCH`, `POST` hoặc route khác.
3. **Fallback:** `anyRequest().denyAll()` nêu rõ các request chưa khai báo sẽ bị từ chối. `anyRequest().authenticated()` chỉ đòi đăng nhập, không tự hạn chế chức năng nhạy cảm.
4. **Role/authority:** `hasRole("ADMIN")` thông thường kiểm tra authority có tiền tố `ROLE_ADMIN`; `hasAuthority("ORDER_READ")` so khớp chính xác chuỗi authority. Claim/scope trong JWT cần được ánh xạ đúng chính sách.
5. **Đường dẫn:** so khớp phải được kiểm trên đường request mà Spring Security thực sự nhìn thấy, xét servlet path/context path, gateway rewrite và loại matcher được cấu hình.
6. **Nhiều `SecurityFilterChain`:** mỗi chain có thể chọn bằng `securityMatcher` và thứ tự ưu tiên; cần xác định chain nào nhận request thật. Đừng chỉ đọc một bean rồi kết luận mọi route đều được bảo vệ giống nhau.

### 3.2. `permitAll` khác với bỏ qua Spring Security

- `permitAll` nghĩa là request được cho đi qua điều kiện authorization tương ứng mà **không bắt buộc xác thực**, nhưng các filter bảo mật trong chain vẫn có thể tham gia theo cấu hình.
- Bỏ qua toàn bộ filter chain cho một đường dẫn (ví dụ cấu hình ignore) có hậu quả khác. Nó không nên được dùng tùy tiện với API cần các chức năng bảo mật liên quan.
- Resource tĩnh công khai không phải lý do để cấu hình `/api/**` thành public.

**Sai lầm dễ gặp:** `/api/orders/**` chỉ có `authenticated()`, nhóm phát triển tưởng endpoint đã “được bảo vệ đầy đủ”. Nó mới có điều kiện **danh tính**, chưa kiểm ownership của từng `orderId`.

### 3.3. 401, 403, 404 không phải toàn bộ bằng chứng

| HTTP status | Diễn giải thường gặp | Chưa thể khẳng định |
| --- | --- | --- |
| `401 Unauthorized` | Thiếu/sai thông tin xác thực ở API dùng semantics này | Logic trong service đã được thử hay chưa |
| `403 Forbidden` | Người gọi không được phép theo kiểm soát hiện tại; đôi khi liên quan CSRF | Mọi bản ghi đều được phân quyền đúng |
| `404 Not Found` | Không tìm thấy route/object hoặc cố ý ẩn object ngoài quyền | Bản ghi không tồn tại trong DB |
| `200 OK` | Request đã trả response thành công | Người gọi có quyền xem **đúng nội dung** trả về |

Hành vi thực tế còn tùy security entry point, form login, exception handler và API contract. Kiểm thử phải xét nội dung response, danh tính và quyền với object chứ không chỉ HTTP status.

## 4. Phương thức Java là ranh giới nghiệp vụ

Endpoint policy có thể chặn request qua web, nhưng một service còn có thể được gọi bởi job, event listener, controller khác hoặc RPC. Bảo vệ ở method layer giúp chính sách bám sát chức năng nghiệp vụ.

### 4.1. Bật method security và dùng annotation

Trong mô hình Spring Security dùng `@PreAuthorize`/`@PostAuthorize`, cần cấu hình `@EnableMethodSecurity` hoặc cơ chế tương ứng để interceptor thực thi annotation.

```java
@Service
class ReportService {

    @PreAuthorize("hasAuthority('REPORT_EXPORT')")
    public byte[] exportForCaller(long reportId) {
        // Kiểm tra quyền với báo cáo cụ thể cũng cần thực hiện ở đây.
        throw new UnsupportedOperationException("Ví dụ mô tả");
    }
}
```

Ý nghĩa:

- `@PreAuthorize` đánh giá biểu thức trước khi phương thức được gọi **nếu interceptor method security thực sự áp dụng**.
- `hasAuthority('REPORT_EXPORT')` chỉ chứng minh caller có authority tương ứng. Nó **không tự kiểm tra báo cáo `reportId` thuộc phạm vi người gọi**.
- Method security phụ thuộc cách bean được quản lý/được gọi. Đừng giả định annotation trên mọi helper/private method đều được áp dụng.
- Nếu một hệ thống dùng custom authorization service hoặc policy engine, SAST cần đọc cả logic đó; thiếu annotation không tự chứng minh thiếu quyền.

### 4.2. Các annotation phổ biến

| Cơ chế | Mục đích | Cần lưu ý |
| --- | --- | --- |
| `@PreAuthorize` | Kiểm tra trước lời gọi, có thể dùng principal/arguments | Phải bật method security và kiểm tra lời gọi có đi qua interceptor không |
| `@PostAuthorize` | Kiểm tra sau khi phương thức trả về, có thể tham chiếu `returnObject` | Có thể đã đọc/đụng dữ liệu trước khi từ chối; không thay kiểm soát ở truy vấn với tập dữ liệu lớn |
| `@PreFilter` / `@PostFilter` | Lọc tham số tập hợp hoặc giá trị trả về theo biểu thức | Có giới hạn kiểu dữ liệu, chi phí xử lý và hiệu năng; không nên coi là cách chính để phân trang/giới hạn tenant |
| `@Secured` | Cơ chế kiểm tra authority theo annotation, khi được bật | Cấu hình và biểu thức khác `@PreAuthorize` |
| `@RolesAllowed` | Annotation theo chuẩn JSR-250, khi được bật | Cần kiểm tra annotation support và semantics role |
| Programmatic authorization | Gọi `AuthorizationManager`/permission service/custom policy | SAST phải truy vết code, không chỉ tìm annotation |

**Chú ý:** Có tồn tại annotation trong source chưa chứng minh check đang **hoạt động**. Với Spring AOP proxy, cách gọi nội bộ và cấu hình proxy/interceptor có thể làm check không chạy. Điều này là trọng tâm khi triage finding.

## 5. Nguy cơ proxy bypass và lời gọi nội bộ

Trong những cấu hình Spring AOP dựa trên proxy, method security được thực thi khi lời gọi **đi qua proxy**. Một lời gọi `this.protectedMethod()` ngay trong cùng đối tượng thường không đi qua proxy, vì vậy có thể **bỏ qua interceptor**.

### 5.1. Ví dụ không an toàn khi chỉ bảo vệ method bên trong

```java
@Service
class DocumentService {

    public byte[] exportDocument(long id) {
        // Lời gọi nội bộ trên this có thể không đi qua security proxy.
        return this.loadProtectedDocument(id);
    }

    @PreAuthorize("hasAuthority('DOCUMENT_EXPORT')")
    public byte[] loadProtectedDocument(long id) {
        return loadDocumentBytes(id); // Hàm nội bộ minh họa.
    }

    private byte[] loadDocumentBytes(long id) {
        throw new UnsupportedOperationException("Ví dụ minh họa");
    }
}
```

Nếu endpoint cho bất kỳ người đã đăng nhập gọi `exportDocument` mà không có check tương đương, người đọc code dễ nhìn annotation trên `loadProtectedDocument` và kết luận sai rằng luồng đã được bảo vệ.

### 5.2. Cách sửa theo ranh giới nghiệp vụ

Đưa check vào **entrypoint nghiệp vụ bên ngoài** hoặc dùng bean riêng để lời gọi đi qua interceptor; đồng thời kiểm tra quyền trên object:

```java
@Service
class DocumentService {

    @PreAuthorize("hasAuthority('DOCUMENT_EXPORT')")
    public byte[] exportDocument(long id) {
        // Cần kiểm tra thêm chủ sở hữu/tenant của id trước khi đọc nội dung.
        return loadOwnedDocument(id);
    }

    private byte[] loadOwnedDocument(long id) {
        throw new UnsupportedOperationException("Ví dụ minh họa");
    }
}
```

Dù vậy, nếu service còn entrypoint công khai khác có thể đọc dữ liệu mà không kiểm tra quyền, vẫn có lỗ hổng. Khi phân tích, hãy tìm **mọi đường vào** chứ không chỉ xem method được ghi chú.

**Các dấu hiệu cần kiểm tra:** `this.method()`, lời gọi từ constructor, method private/final, bean tạo bằng `new` thay vì Spring quản lý, interface/proxy mode, annotation ở lớp/override và cấu hình method security. Mức ảnh hưởng cụ thể phụ thuộc Spring version và phương thức interceptor đang dùng; không kết luận bypass chỉ từ một từ khóa mà không kiểm tra cấu hình.

## 6. Phân quyền tới đối tượng: BOLA/IDOR trong Spring REST

**Broken Object Level Authorization (BOLA)** xảy ra khi người gọi vượt quyền với một đối tượng do họ kiểm soát key/ID. Ở mẫu IDOR, người dùng thay `orderId` trong URL để xem/sửa đơn của người khác.

### 6.1. Code có xác thực nhưng thiếu ownership

```java
@RestController
@RequestMapping("/api/orders")
class OrderController {
    private final OrderRepository orders;

    OrderController(OrderRepository orders) {
        this.orders = orders;
    }

    @GetMapping("/{id}")
    Order get(@PathVariable Long id) {
        // Chỉ tìm theo ID, không kiểm tra owner/tenant.
        return orders.findById(id).orElseThrow();
    }
}
```

Giả sử filter chain chỉ yêu cầu `authenticated()`. Alice đang đăng nhập có thể gọi `GET /api/orders/42` trong khi đơn 42 thuộc Bob. **Không có SQL injection** chỉ vì dùng JPA `findById`, nhưng có thể có **BOLA/IDOR** nếu không có chính sách phân quyền khác.

Một bộ quy tắc SAST có thể flag `findById(id)` trong controller làm điểm cần xem, nhưng **không thể xác nhận lỗ hổng chỉ từ tên method**: có thể đã có custom filter, service authorization, entity authorization hoặc Row-Level Security. Người review phải lần cả đường gọi và các kiểm soát thực.

### 6.2. Sửa bằng query gắn identity được xác minh

Với use case “người mua chỉ đọc đơn của chính mình”, một thiết kế minh họa:

```java
interface OrderRepository extends JpaRepository<Order, Long> {
    Optional<Order> findByIdAndOwnerUsername(
        Long id, String ownerUsername
    );
}
```

```java
@Service
class OrderService {
    private final OrderRepository orders;

    OrderService(OrderRepository orders) {
        this.orders = orders;
    }

    @PreAuthorize("hasAuthority('ORDER_READ')")
    public OrderDto readOwned(Long id) {
        Authentication auth =
            SecurityContextHolder.getContext().getAuthentication();

        // auth được thiết lập bởi cơ chế xác thực server.
        String caller = auth.getName();

        Order order = orders.findByIdAndOwnerUsername(id, caller)
            .orElseThrow(() -> new ResponseStatusException(
                HttpStatus.NOT_FOUND, "Order not found"
            ));

        return new OrderDto(order.getId(), order.getStatus());
    }
}
```

```java
@RestController
@RequestMapping("/api/orders")
class OrderController {
    private final OrderService service;

    OrderController(OrderService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    OrderDto get(@PathVariable Long id) {
        return service.readOwned(id);
    }
}
```

Các snippet trên giả định đã có entity `Order` với các trường/getter, DTO `OrderDto`, repository JPA, import Java/Spring cần thiết và cấu hình security. Chúng **minh họa đường bảo vệ**, không phải ứng dụng đầy đủ để sao chép chạy ngay.

Điểm đáng chú ý:

1. `id` do client gửi chỉ là **định danh yêu cầu**, không phải quyền truy cập.
2. `caller` đến từ `Authentication` do server xác thực, không lấy từ `?username=...` hoặc body tự khai báo.
3. `findByIdAndOwnerUsername` giới hạn **đọc dữ liệu** ngay trong truy vấn theo owner.
4. `@PreAuthorize` kiểm tra authority thao tác `ORDER_READ` khi được method security bảo vệ.
5. DTO chỉ trả những trường được phép công bố, không serialize tự động toàn entity.
6. Trong sản phẩm thật, nên dùng **ID người dùng ổn định** hoặc claim định danh chuẩn hóa thay vì username nếu username có thể đổi; đảm bảo ánh xạ danh tính được xác minh và đúng tenant.

**Không dựa vào username do client gửi vào service**. Nếu tầng bên ngoài truyền một `ownerUsername` tùy ý mà service không kiểm tra nó bằng principal hiện tại, điều kiện ở repository không đảm bảo an toàn.

### 6.3. Khi nào dùng 404 thay cho 403?

Với yêu cầu đọc một object riêng tư, trả `404` cho object không tồn tại **và** ngoài quyền có thể giúp tránh tiết lộ sự tồn tại của ID. Tuy nhiên, lựa chọn status phụ thuộc API contract và chính sách bảo mật.

Quan trọng hơn status là:

- Không trả body chứa dữ liệu của object ngoài quyền.
- Không rò rỉ thông tin nhạy cảm qua message, error detail, log hoặc header.
- Không để thao tác ghi diễn ra trước khi quyết định từ chối.
- Kiểm thử nhất quán cho nhiều vai trò/tenant.

## 7. Tenant isolation: owner không thay thế tenant

Ứng dụng SaaS thường có ít nhất hai khái niệm:

- **Owner:** người tạo/sở hữu bản ghi.
- **Tenant:** tổ chức hoặc vùng dữ liệu mà người gọi được phép tham gia.

Trong một use case, support agent có quyền đọc đơn thuộc tenant của mình nhưng không phải tenant khác; một owner có thể có nhiều tư cách thành viên; admin hệ thống có chính sách riêng.

### 7.1. Bộ lọc dữ liệu nhiều tenant

Ví dụ repository (giản lược):

```java
interface OrderRepository extends JpaRepository<Order, Long> {
    Optional<Order> findByIdAndTenantIdAndOwnerId(
        Long id, Long tenantId, Long ownerId
    );

    Page<Order> findAllByTenantIdAndOwnerId(
        Long tenantId, Long ownerId, Pageable pageable
    );
}
```

Nếu tài khoản được phép đọc mọi đơn trong tenant, phải có use case và policy riêng, không ép mọi người theo owner. Nếu được đọc đơn của bản thân, query theo **cả tenant và owner** có thể là cách rõ ràng.

**Nguồn tenant tin cậy:** không lấy `tenantId` trực tiếp từ header/query của client rồi coi là quyền. Nếu API nhận tenant được chọn trong path hoặc header, server phải xác minh **principal có membership và quyền thao tác tương ứng** trước khi sử dụng tenant ấy để giới hạn dữ liệu.

### 7.2. Những chỗ thường quên tenant

| Đường xử lý | Rủi ro khi thiếu scope | Biện pháp |
| --- | --- | --- |
| `GET /orders/{id}` | Xem đơn tenant khác | Query theo ID + tenant/owner/policy |
| `GET /orders?page=...` | Danh sách trộn dữ liệu tenant | Áp filter tại truy vấn trước phân trang |
| `GET /orders/export` | Lộ hàng loạt dữ liệu | Policy riêng cho export, query tenant-scope |
| `PATCH /orders/{id}` | Sửa trạng thái đơn tenant khác | Kiểm tra quyền trước ghi; update có điều kiện |
| `DELETE /orders/{id}` | Xóa dữ liệu tenant khác | Kiểm tra quyền, policy xóa và điều kiện trên thao tác DB |
| File download theo `attachmentId` | File gắn với đơn khác bị tải | Truy ngược attachment → order → tenant/owner |
| Message handler chạy nền | Xử lý object ngoài tenant hoặc sai actor | Mang security/tenant context có thể tin cậy trong payload và xác minh tại consumer |

### 7.3. Row-level security (RLS) là lớp bổ sung, không phải suy đoán

Một số database hỗ trợ chính sách bảo mật theo hàng, nhưng chỉ có ý nghĩa khi:

- Chính sách thực sự được bật và áp dụng cho tài khoản/kết nối sử dụng.
- Identity/tenant context gắn với session DB đúng và được làm sạch khi connection được tái sử dụng.
- Những quyền bypass/superuser và đường batch được kiểm soát.
- Ứng dụng vẫn áp policy nghiệp vụ cần thiết.

SAST chỉ nhìn repository `findById` có thể báo false positive nếu DB thực thi RLS phù hợp, nhưng người review phải có **bằng chứng về cấu hình và quyền runtime** trước khi loại finding.

## 8. Không chỉ đọc: sửa, xóa và cập nhật hàng loạt

Một API có thể bảo vệ GET đúng nhưng quên check trong PATCH/DELETE.

### 8.1. Ví dụ update theo ID không scope

```java
@Modifying
@Query("update Order o set o.status = :status where o.id = :id")
int updateStatus(@Param("id") Long id,
                 @Param("status") OrderStatus status);
```

Query tham số hóa nhưng vẫn **cập nhật theo ID không kiểm tra owner/tenant**. Nếu caller có thể chọn một ID ngoài quyền, đây là lỗi phân quyền, không phải SQL injection.

Một truy vấn có điều kiện hơn:

```java
@Modifying
@Query("""
    update Order o
       set o.status = :status
     where o.id = :id
       and o.tenantId = :tenantId
       and o.ownerId = :ownerId
    """)
int updateOwnedStatus(@Param("id") Long id,
                      @Param("tenantId") Long tenantId,
                      @Param("ownerId") Long ownerId,
                      @Param("status") OrderStatus status);
```

Đây là mẫu cho use case owner tự sửa theo điều kiện. **Không chỉ tin giá trị tenantId/ownerId truyền từ client**; chúng phải được lấy/xác minh bằng principal và membership. Với thao tác thay đổi trạng thái, cần bổ sung constraint nghiệp vụ (trạng thái được chuyển từ đâu sang đâu, transaction, optimistic locking và quyền theo trạng thái). Truy vấn bulk update trong JPA có thêm ảnh hưởng tới persistence context; ứng dụng thực cần xử lý nhất quán.

### 8.2. Mass assignment và quyền sửa từng trường

Giả sử client gửi:

```json
{
  "deliveryAddress": "Địa chỉ mới",
  "status": "PAID",
  "ownerId": 999,
  "tenantId": 77
}
```

Nếu controller bind trực tiếp body vào entity `Order` rồi `save`, người dùng có thể thay các trường không được phép. Phải dùng **request DTO chỉ chứa các trường được sửa** và service kiểm tra quyền, trạng thái, constraint.

Ví dụ ý tưởng:

```java
record UpdateAddressRequest(String deliveryAddress) {}

@PatchMapping("/{id}/address")
OrderDto updateAddress(@PathVariable Long id,
                       @Valid @RequestBody UpdateAddressRequest body) {
    return orderService.updateOwnAddress(id, body.deliveryAddress());
}
```

`@Valid` hỗ trợ validation khi có constraint và cơ chế Bean Validation phù hợp; nó không thay kiểm tra quyền object. Cần xác định trường nào caller được sửa; tránh trả entity DB có PII hoặc metadata nhạy cảm ngoài DTO công khai.

## 9. Danh sách, phân trang và lọc kết quả

Một điểm yếu phổ biến: service lấy mọi đơn rồi chỉ lọc theo owner ở Java hoặc trong layer sau, trong khi báo cáo/log/cache đã chạm dữ liệu vượt quyền.

```java
// Không tốt cho dữ liệu nhiều tenant hoặc danh sách lớn.
List<Order> all = orders.findAll();
return all.stream()
    .filter(order -> order.getOwnerUsername().equals(currentUsername))
    .toList();
```

Với dữ liệu lớn, cách này gây tải và có nguy cơ lộ thông tin qua xử lý trung gian. Ưu tiên **lọc ở truy vấn**:

```java
Page<Order> page = orders.findAllByOwnerUsername(
    currentUsername, pageable
);
```

Nếu kết quả được giới hạn theo tenant, thêm điều kiện tương ứng. Tương tự, `@PostFilter` hoặc `@PostAuthorize` không tự giải quyết được hiệu năng và an toàn dữ liệu trong mọi workflow: phương thức có thể đã truy xuất dữ liệu hoặc tạo side effect trước khi bước sau thực thi.

Khi review SAST, kiểm tra cả **count query**, xuất CSV/PDF, tìm kiếm, export nền, cache key và truy vấn thống kê. Một dashboard không hiển thị bản ghi ngoài quyền nhưng tổng số bản ghi có thể vẫn làm lộ thông tin.

## 10. Những mẫu lỗi Spring Security dễ bị đánh giá sai

### 10.1. Gắn role nhưng thiếu object authorization

```java
@PreAuthorize("hasRole('USER')")
public Order getOrder(Long id) {
    return orders.findById(id).orElseThrow();
}
```

Tài khoản USER nào cũng vượt qua role check. Nếu không có kiểm tra khác, user A có thể xem object của B. Cần kiểm tra ownership/tenant hoặc policy phù hợp, không chỉ thêm role.

### 10.2. Annotation ở method không qua interceptor

```java
public OrderDto read(Long id) {
    return this.readSecured(id);
}

@PreAuthorize("hasAuthority('ORDER_READ')")
public OrderDto readSecured(Long id) {
    // ...
}
```

Trong cấu hình Spring method security dựa trên proxy, lời gọi nội bộ có thể bypass. Review lời gọi thực và quyền của method entrypoint.

### 10.3. Sai authority prefix

```java
@PreAuthorize("hasRole('ADMIN')")
public void approve() { /* ... */ }
```

Nếu principal chỉ có authority `ADMIN` mà cấu hình `hasRole` kỳ vọng `ROLE_ADMIN`, người dùng hợp lệ có thể bị từ chối. Ngược lại, thay `hasRole` bằng `hasAuthority` mà không kiểm tra mapping có thể làm rule thay đổi ngoài ý muốn. Với JWT, scope mặc định trong một số cấu hình resource server được ánh xạ thành authority kiểu `SCOPE_x`; **đừng giả định mọi ứng dụng đều có mapping giống nhau**.

### 10.4. Security filter chain không áp dụng cho route

Nhiều chain có thể dùng `securityMatcher` để chọn phạm vi. Nếu một chain chỉ áp `/api/internal/**` còn route public mới là `/api/reports/**`, phải kiểm tra chain nào thực sự xử lý report. Khi không có filter chain phù hợp hoặc matcher không như dự kiến, kết luận từ một DSL snippet có thể sai.

### 10.5. Trust nhầm request parameter làm danh tính

```java
@GetMapping("/{id}")
OrderDto get(@PathVariable Long id,
             @RequestParam String username) {
    return service.getForOwner(id, username);
}
```

Nếu service truy vấn theo username nhận từ query mà **không so với principal đã xác thực**, attacker có thể chọn username khác. “Có filter owner” chưa đủ khi nguồn owner không đáng tin.

### 10.6. Hủy hay export bằng entrypoint khác

Một controller đã kiểm `GET /orders/{id}` có thể không áp dụng cho `POST /orders/{id}/cancel`, batch import, scheduled job hoặc GraphQL resolver. SAST cần lập danh sách mọi entrypoint và security policy thay vì xem một controller duy nhất.

### 10.7. `@Async` và SecurityContext

Khi công việc chuyển sang thread khác, không giả định `SecurityContextHolder` luôn giữ principal của HTTP request. Security context propagation phụ thuộc cơ chế thực thi và wrapper/concurrency support. Tránh tự lấy username từ một context rỗng rồi fallback sang “admin” hoặc “system”; đối với tác vụ nền, phải thiết kế danh tính, quyền service và tenant context rõ ràng.

## 11. Cách SAST kiểm tra kiểm soát quyền ở Spring

Một bộ phân tích tốt thường xem **cả đường đi qua nhiều tầng**, không chỉ tìm `@PreAuthorize` trong một file.

### 11.1. Lập danh sách entrypoint

Tìm các nơi nhận yêu cầu:

- `@RestController`, `@Controller`, `@RequestMapping` và các biến thể `@GetMapping`, `@PostMapping`, `@PatchMapping`, `@DeleteMapping`.
- Router functions, GraphQL resolvers, WebSocket handlers, message listeners hoặc jobs nếu thuộc scope.
- Cấu hình Spring Security: filter chains, matchers, method-security configuration và custom authorization managers.
- Các phương thức service/public API mà controller hoặc component khác có thể gọi.

### 11.2. Lần dữ liệu và quyền

```mermaid
flowchart LR
    A["Client-controlled orderId"] --> B["Controller"]
    B --> C["Service"]
    C --> D{"Kiểm tra authority/permission?"}
    D --> E{"Kiểm tra owner/tenant object?"}
    E --> F["Repository findById / updateById"]
    F --> G["Response DTO hoặc side effect"]
    H["Principal đã xác thực"] -. "Nguồn identity đáng tin" .-> D
    H -. "Owner/tenant scope" .-> E
```

Một quy trình review finding:

1. **Entrypoint:** ai gọi route này, phương thức HTTP nào, filter chain nào có hiệu lực?
2. **Principal:** lấy từ `SecurityContext`/authentication đã xác minh hay từ request parameter?
3. **Method check:** có authorization phù hợp với thao tác, được bật và đi qua interceptor không?
4. **Object check:** ID, tenant, owner và trạng thái nghiệp vụ có được kiểm tại một nơi được thực thi trước việc đọc/ghi không?
5. **Sink:** `findById`, `findAll`, bulk update/delete, đọc attachment, export, serialize entity hay outbound call?
6. **Đường bypass:** lời gọi nội bộ, service khác, repository được gọi trực tiếp, async/background path, security matcher sai.
7. **Bằng chứng:** finding có đường source-to-sink/permission check hợp lệ hay chỉ là heuristic?

### 11.3. CWE liên quan

| CWE | Ý nghĩa trong review Spring | Ví dụ |
| --- | --- | --- |
| **CWE-862 – Missing Authorization** | Thiếu kiểm soát quyền cần thiết | API nhạy cảm chỉ có authenticated |
| **CWE-863 – Incorrect Authorization** | Có check nhưng logic/policy không đúng | Điều kiện role sai hoặc thiếu tenant |
| **CWE-639 – Authorization Bypass Through User-Controlled Key** | Đổi key/ID để vượt quyền truy cập đối tượng | Alice thay orderId sang đơn của Bob |
| **CWE-284 – Improper Access Control** | Nhóm lỗi kiểm soát truy cập rộng | Dùng khi chưa có bằng chứng đủ cụ thể |
| **CWE-200 – Exposure of Sensitive Information** | Dữ liệu nhạy cảm bị công bố ngoài quyền | Trả toàn entity chứa dữ liệu riêng tư |
| **CWE-915 – Improperly Controlled Modification of Dynamically-Determined Object Attributes** | Thay đổi thuộc tính đối tượng ngoài phạm vi cho phép | Bind body trực tiếp vào entity làm sửa owner/status |

Chọn CWE theo cơ chế thực, không dựa duy nhất vào tên finding “broken access control”. Một alert từ scanner có thể cần xác minh trước khi phân loại là lỗ hổng.

## 12. Ví dụ rule Semgrep để hỗ trợ review

Có thể dùng Semgrep để tìm **điểm truy cập dữ liệu theo ID cần kiểm tra**, không tự kết luận mọi `findById` đều nguy hiểm.

Ví dụ rule heuristic minh họa:

```yaml
rules:
  - id: training.spring.review-id-only-lookup
    languages: [java]
    severity: WARNING
    message: >-
      Review lookup theo ID: xác minh authorization theo owner/tenant
      trước khi trả hoặc sửa đối tượng.
    metadata:
      category: security
      cwe:
        - "CWE-862"
        - "CWE-639"
      confidence: LOW
    pattern: $REPO.findById($ID)
```

Quét trong repository thử nghiệm đã cài Semgrep:

```bash
semgrep scan --config security/spring-authz-rules.yml \
  --json --output semgrep-authz.json .
```

Tệp rule và đường dẫn ở đây là ví dụ; phải tạo theo quy trình quản lý rule của dự án trước khi chạy. **Không gọi rule này là bộ phát hiện BOLA chính xác**. Nó có thể:

- Báo false positive nếu owner/tenant được kiểm tra tại service, repository, policy engine hoặc DB RLS.
- Bỏ sót `findByOrderNumber`, `@Query`, bulk update, native query hoặc ORM khác.
- Không biết `findById` đang được gọi cho dữ liệu public hay private.
- Không chứng minh route có thể được gọi bởi người dùng trái quyền.
- Không kiểm được liệu `@PreAuthorize` có được proxy thực thi không.

Muốn đánh giá đáng tin hơn cần rule theo framework, type/dataflow/call graph và **ngữ nghĩa quyền của ứng dụng**. Một rule linter/heuristic có ích cho review nhưng nên được triage trước khi gate.

### 12.1. Semgrep khác CodeQL ở điểm nào?

- **Semgrep:** hữu ích cho rule cấu trúc, pattern hoặc taint tùy chế độ; phù hợp việc tìm các mẫu controller/repository, nhưng kết quả phụ thuộc rule và khả năng mô hình hóa framework.
- **CodeQL:** trích xuất chương trình thành database, hỗ trợ truy vấn quan hệ, type và dataflow. Với Java, việc extraction/build cần đúng source, dependency, module và toolchain theo chế độ sử dụng.
- **Cả hai:** có thể tìm dấu hiệu và đường nguy hiểm nhưng **không tự biết toàn bộ policy quyền nghiệp vụ** nếu không có mô hình/kiểm thử phù hợp.

Không nên coi “scanner không báo thiếu authorization” là kết luận ứng dụng có đủ quyền.

## 13. Đọc kết quả CodeQL trong dự án Java

Ví dụ CLI minh họa khi có CodeQL CLI, JDK/build tool và query pack thích hợp:

```bash
codeql database create ./codeql-java-db \
  --language=java-kotlin --source-root=. \
  --command="./mvnw -B -DskipTests compile"

codeql database analyze ./codeql-java-db codeql/java-queries \
  --format=sarif-latest --output=codeql-java.sarif
```

Đây là ví dụ tạo database theo hướng build-integrated; lựa chọn chế độ build của Java/Kotlin và lệnh CLI thực tế cần xác minh với phiên bản CodeQL, môi trường shell và build profile của dự án. Lệnh `./mvnw` chỉ dùng khi repository có Maven Wrapper; trên Windows có thể dùng `mvnw.cmd`. Việc database và SARIF tồn tại chưa chứng minh mọi controller/service đã được trích xuất.

Nếu có finding về authorization hoặc xử lý đối tượng, khi triage cần ghi:

| Trường thông tin | Câu hỏi |
| --- | --- |
| Source location | Controller/method nào nhận ID hoặc role đầu vào? |
| Dataflow / call path | ID đi qua service nào tới repository? |
| Method annotations | `@PreAuthorize` có ở method nào, có hiệu lực khi gọi không? |
| Security config | Request matcher và filter chain nào áp dụng? |
| Principal & tenant | Ai quyết định identity/tenant được truyền vào query? |
| Sink / side effect | Đọc, serialize, update, delete hay export cái gì? |
| Result / policy | Người gọi có được phép thao tác với object đó không? |
| Confidence | Rule có thực sự hiểu custom permission service/RLS không? |

Một rule phát hiện đường dữ liệu không nhất thiết chứng minh thiếu permission check; phải kết hợp code review và test trên bề mặt thực tế.

## 14. Kiểm thử phân quyền với Spring MockMvc và Spring Security Test

SAST giúp chọn vị trí cần điều tra; kiểm thử tích hợp giúp chứng minh hành vi quan trọng.

### 14.1. Đừng chỉ test “người dùng hợp lệ được truy cập”

Một test duy nhất như “Alice xem đơn Alice thành công” là chưa đủ. Cần ít nhất **negative tests** cho truy cập chéo, quyền thấp và phương thức khác.

Ma trận tối thiểu:

| Test | Principal | Dữ liệu/route | Kỳ vọng |
| --- | --- | --- | --- |
| T1 | Anonymous | `GET /orders/A1` | Bị chặn theo cấu hình auth |
| T2 | Alice, `ORDER_READ` | Đơn A1 | 200, đúng DTO |
| T3 | Alice, `ORDER_READ` | Đơn B1 | 403 hoặc 404 theo policy; không rò dữ liệu B |
| T4 | Bob, `ORDER_READ` | Đơn A1 | Bị từ chối |
| T5 | Alice, không có `ORDER_READ` | Đơn A1 | 403 theo API contract |
| T6 | Alice, `ORDER_READ` | `PATCH /orders/A1` | Bị chặn nếu không có `ORDER_WRITE` |
| T7 | Buyer Alice | `/api/admin/**` | Bị chặn |
| T8 | Support tenant A | Đơn tenant B | Bị từ chối |
| T9 | Admin test | Thao tác được phép theo role admin | Thành công đúng phạm vi, không vượt policy |
| T10 | Alice | Export/bulk/list | Chỉ dữ liệu trong quyền của Alice |

### 14.2. Ví dụ test khi dùng session/test principal

```java
@SpringBootTest
@AutoConfigureMockMvc
class OrderAuthorizationIT {

    @Autowired
    private MockMvc mvc;

    @Autowired
    private OrderFixture fixtures; // Test utility của dự án.

    @Test
    @WithMockUser(username = "alice", authorities = {"ORDER_READ"})
    void aliceCannotReadBobsOrder() throws Exception {
        long bobOrderId = fixtures.createOrderFor("bob");

        mvc.perform(get("/api/orders/{id}", bobOrderId))
            .andExpect(status().isNotFound());
    }

    @Test
    @WithMockUser(username = "alice", authorities = {"ORDER_READ"})
    void aliceCanReadOwnOrder() throws Exception {
        long aliceOrderId = fixtures.createOrderFor("alice");

        mvc.perform(get("/api/orders/{id}", aliceOrderId))
            .andExpect(status().isOk());
    }

    @Test
    @WithMockUser(username = "alice", authorities = {"ORDER_READ"})
    void buyerCannotCallAdminEndpoint() throws Exception {
        mvc.perform(get("/api/admin/orders"))
            .andExpect(status().isForbidden());
    }
}
```

Ví dụ giả định đã có các import, `OrderFixture`, database test và endpoint admin với policy như mô tả. `@WithMockUser` thiết lập security context giả cho test; nó **không** chứng minh cơ chế nhận và xác minh JWT/SSO thực tế hoạt động. Test tích hợp authentication cần dùng cơ chế token/HTTP security đúng dự án. `@AutoConfigureMockMvc` với filter phù hợp giúp kiểm tra chuỗi web/security ở mức tích hợp; cũng phải bảo đảm `@EnableMethodSecurity` đang được bật và service là Spring bean.

Nếu API quy định trả `403` thay vì `404` cho object ngoài quyền, thay expectation nhưng vẫn xác minh **không trả dữ liệu ngoài quyền**.

### 14.3. Kiểm tra annotation thật sự có hiệu lực

Một unit test gọi `new OrderService(...)` trực tiếp **không đi qua Spring method security proxy** và có thể bỏ qua `@PreAuthorize`. Dùng integration test trong application context khi muốn xác minh annotation hoạt động, đồng thời unit test riêng logic permission checker hoặc repository query.

Ví dụ test cần phát hiện:
- Thiếu `@EnableMethodSecurity`.
- Lời gọi nội bộ `this.securedMethod()` bỏ qua interceptor.
- Principal thiếu/nhầm authority mapping.
- Controller chỉ kiểm tra GET nhưng PATCH vẫn cho sửa.
- Tenant từ client bị chấp nhận mà không kiểm membership.
- Query list/export bỏ filter owner trong khi query detail có filter.

### 14.4. Test với JWT, CSRF và role mapping

- Với **JWT resource server**, nên có test chứng minh token được validate và claims thực tế ánh xạ thành đúng authority/tenant. `@WithMockUser` chỉ kiểm logic trên principal giả.
- Với **session/cookie**, request thay đổi trạng thái có thể chịu kiểm soát CSRF; test phải bao gồm token CSRF theo cấu hình. `403` do thiếu CSRF không chứng minh object authorization đúng.
- Với **method security**, kiểm tra annotation được thực thi trong context thực. Test với authority `ORDER_READ` và không có authority là hai trường hợp khác nhau.
- Với **admin**, chỉ dùng tài khoản/dữ liệu test được cấp phép; đừng sử dụng tài khoản production để “kiểm thử cho nhanh”.

## 15. Đối chiếu SAST với DAST trên cùng endpoint

SAST thấy đường code; DAST quan sát hành vi sau khi Spring Security, gateway, session và database được ghép lại.

```mermaid
sequenceDiagram
    autonumber
    participant A as Buyer Alice
    participant W as API / Security chain
    participant S as OrderService
    participant D as Database
    A->>W: GET /api/orders/42 (phiên Alice)
    W->>W: Kiểm auth/authority endpoint
    W->>S: readOwned(42)
    S->>S: @PreAuthorize + lấy caller
    S->>D: findByIdAndOwner(42, Alice)
    D-->>S: Không thấy hàng trong quyền Alice
    S-->>W: 404 hoặc từ chối theo policy
    W-->>A: Không trả dữ liệu Bob
```

Với một scanner DAST như ZAP, muốn xác minh BOLA cần:
1. Mục tiêu staging được phê duyệt, app đang chạy đúng revision.
2. Tài khoản test Alice và Bob, hoặc hai tenant có dữ liệu phân biệt.
3. Session được duy trì đúng; scanner không được âm thầm chuyển về anonymous.
4. Danh sách route, method và ID mẫu trong phạm vi.
5. Kịch bản so sánh quyền thực tế và response body, không chỉ scan passive.
6. Giới hạn request/tác dụng phụ; không quét tài khoản thật hoặc production nếu chưa được cho phép.

**ZAP baseline/passive scan** không tự chứng minh tính đúng đắn của object authorization. Nhiều lỗi BOLA cần test nghiệp vụ nhiều user và dữ liệu thích hợp, có thể thông qua API integration test hoặc kịch bản tự động riêng.

## 16. Cách xác minh và xử lý false positive

Giả sử Semgrep flag:

```text
Rule: training.spring.review-id-only-lookup
File: OrderService.java
Code: repository.findById(orderId)
CWE dự kiến: CWE-639 / CWE-862
Severity: WARNING
```

Đừng vội chấp nhận hoặc loại cảnh báo. Kiểm tra:

1. **Đây là object riêng tư hay công khai?** Một product trong catalog công khai có policy khác đơn hàng.
2. **Ai gọi method?** Controller đã lọc theo role? Có job nội bộ cũng gọi?
3. **Permission check nằm ở đâu?** Service, repository specification, permission evaluator, custom method interceptor hay RLS?
4. **Check được thực thi trước khi trả/sửa dữ liệu không?** Có nhánh bypass, self-invocation hay exception path không?
5. **Identity và tenant lấy từ đâu?** Principal xác thực hay user-supplied header/body?
6. **Sink có side effect hay serialize dữ liệu nhạy cảm không?**
7. **Test nhiều tài khoản có xác nhận vấn đề không?** Môi trường và test data có đúng không?

Nếu chứng minh được chính sách permission đã áp dụng và không có đường bypass, ghi **false positive có bằng chứng cụ thể**: chính sách, vị trí code, test và thời hạn/điều kiện xem lại. Không tắt tất cả rule về `findById` chỉ vì một trường hợp an toàn.

Nếu cảnh báo **đúng nhưng rủi ro thấp**, phân loại severity theo tác động và quyền thực tế; đừng gọi đó là false positive chỉ vì endpoint không public. Một user nội bộ có quyền đọc dữ liệu của tenant khác vẫn có thể là lỗ hổng nghiêm trọng.

## 17. Sửa đúng ranh giới: mẫu remediation

| Lỗi | Không nên chỉ làm | Khắc phục phù hợp |
| --- | --- | --- |
| Endpoint chỉ có `authenticated()` | Đổi status 403 trong handler | Xác định role/authority và object policy, cấu hình matcher + service |
| Method có `hasRole('USER')` nhưng đọc mọi ID | Thêm role “cao hơn” | Ràng buộc ownership/tenant hoặc permission check theo object |
| `this.securedMethod()` bypass proxy | Thêm annotation ở private helper | Đưa check vào entrypoint được interceptor gọi hoặc tách bean |
| Query list `findAll()` | Lọc ở UI | Áp permission filter ở query, trước phân trang/export |
| Tenant ID từ header không được xác minh | Chỉ kiểm tenant là số dương | Đối chiếu membership và scope theo principal đã xác thực |
| Update/delete chỉ theo ID | Chỉ bảo vệ GET | Kiểm tra quyền cho mọi method và cập nhật có điều kiện phù hợp |
| Bind trực tiếp request vào entity | Ẩn field trong frontend | Dùng update DTO giới hạn field và business authorization |
| `@PostAuthorize` trên thao tác có side effect | Chỉ kiểm sau khi ghi | Kiểm tra quyền trước khi thực thi thao tác |
| Admin route không vào chain dự kiến | Thêm một annotation bất kỳ | Sửa matcher/chain ordering và test integration |
| Principal trong background task không rõ | Fallback sang admin | Thiết kế service identity/tenant context đã được tin cậy, quyền tối thiểu |

**Sửa tại một điểm dùng chung** có thể tốt hơn vá từng controller, nhưng phải xác minh tất cả đường sử dụng thực sự đi qua điểm kiểm soát đó.

## 18. CI/CD cho kiểm soát quyền Java/Spring

```mermaid
flowchart LR
    A["PR / commit"] --> B["SAST: rule Spring + Java dataflow"]
    B --> C["Review route/method/object policy"]
    C --> D["Unit/integration tests: A, B, admin, tenant"]
    D --> E["Build và triển khai staging"]
    E --> F["DAST/API scenarios có xác thực"]
    F --> G["Triage + sửa + regression tests"]
    G --> H["Release gate theo rủi ro"]
```

Một workflow an toàn nên:

- Chạy SAST trên **đúng commit, source root, Java/Kotlin module** và rule/query pack được chọn.
- Kiểm tra scanner có parse/extract được code Java, dependency và Spring annotations; nếu lỗi, báo **analysis incomplete** thay vì `0 findings`.
- Lưu findings với rule ID, CWE, source/sink và location, nhưng không đưa session/token vào report.
- Chạy regression tests với dữ liệu riêng cho nhiều user/tenant, cả trường hợp thành công và bị từ chối.
- Đảm bảo method-security annotations được kiểm bằng test trong Spring context khi dựa vào proxy.
- Triển khai staging cô lập để kiểm tra API thật, tài khoản/credential ngắn hạn, đúng role và giới hạn route/method.
- Chặn những finding mới có rủi ro cao theo policy; quản lý các lỗi đã tồn tại và false positive có căn cứ.
- Lưu commit SHA, build/artifact digest và phạm vi test để đối chiếu mã quét với bản đang chạy.

Ví dụ command SAST tham khảo:

```bash
semgrep scan --config auto --json \
  --output semgrep-spring.json services/orders

codeql database create ./codeql-java-db \
  --language=java-kotlin --source-root=. \
  --command="./mvnw -B -DskipTests compile"

codeql database analyze ./codeql-java-db codeql/java-queries \
  --format=sarif-latest --output codeql-java.sarif
```

Các command minh họa, không có nghĩa mọi dự án đã có `services/orders`, `mvnw` hay cần cùng một chế độ CodeQL. Chọn theo module thực, phiên bản CLI và cấu hình build. Tránh dùng full DAST active scan trên môi trường không được cho phép.

## 19. Bài tập tình huống

### Tình huống A — Endpoint yêu cầu đăng nhập nhưng Alice xem được đơn Bob

```java
@GetMapping("/{id}")
@PreAuthorize("isAuthenticated()")
OrderDto get(@PathVariable Long id) {
    return mapper.toDto(orders.findById(id).orElseThrow());
}
```

**Phân tích:** Authentication không kiểm tra quyền theo object. Nếu không có policy khác, Alice có thể đổi ID. Cần giới hạn theo principal/tenant trước khi truy xuất/trả dữ liệu, rồi test Alice→Alice, Alice→Bob, Bob→Alice.

### Tình huống B — Method có annotation nhưng lời gọi nội bộ

```java
public OrderDto start(Long id) {
    return this.securedRead(id);
}

@PreAuthorize("hasAuthority('ORDER_READ')")
public OrderDto securedRead(Long id) {
    // ...
}
```

**Phân tích:** Trong mode proxy thông thường, self-invocation bypass method interceptor. Đưa check vào entrypoint hoặc tách luồng qua bean được quản lý, xác minh bằng integration test.

### Tình huống C — Query có tham số nhưng update nhầm tenant

```java
@Query("update Order o set o.status = :state where o.id = :id")
@Modifying
int updateAnyOrder(Long id, OrderStatus state);
```

**Phân tích:** Truy vấn có tham số không bị SQL injection theo mẫu này, nhưng nếu caller có quyền cập nhật ID ngoài tenant thì xảy ra lỗi authorization. Cần policy tenant/owner trước khi ghi, conditional update và test negative.

### Tình huống D — Lỗi khi đổi `hasRole` sang `hasAuthority`

Developer thay `hasRole("ADMIN")` bằng `hasAuthority("ADMIN")` để sửa 403 cho một user; ứng dụng dùng `ROLE_ADMIN` trong security context.

**Phân tích:** Hai biểu thức không nhất thiết tương đương. Kiểm tra mapping authority thực tế, role prefix policy và test integration. Đừng thay điều kiện theo một request mà bỏ qua mục tiêu phân quyền.

### Tình huống E — List được bảo vệ nhưng export thì không

`GET /orders` lọc tenant và trả đúng danh sách. `GET /orders/export` gọi `findAll()` để xuất CSV toàn hệ thống.

**Phân tích:** Review mọi entrypoint và repository sink, không chỉ list UI. Export phải có policy và query filter tương ứng; test tenant A không nhận dữ liệu tenant B.

### Tình huống F — Support có quyền nhưng thiếu kiểm tra membership

`GET /support/tenants/{tenantId}/orders` chỉ yêu cầu `SUPPORT`. User có role SUPPORT trong tenant A có thể đổi path tenantId sang B.

**Phân tích:** Role là quyền chức năng, **không** tự cấp quyền trên mọi tenant. Cần kiểm tra support agent có membership/được ủy quyền cho tenant trong path, đồng thời scope truy vấn dữ liệu.

### Tình huống G — SAST cảnh báo `findById` nhưng DB dùng RLS

Service gọi `findById(id)`; đội vận hành cho biết database có RLS theo tenant.

**Phân tích:** Không tự loại alert. Xem policy DB, user DB, cách gắn tenant context, connection pooling và quyền bypass. Viết test truy cập chéo trên đúng môi trường DB khi được phép. Nếu bảo vệ có hiệu lực, lưu lý do false positive có bằng chứng.

### Tình huống H — Test dùng `@WithMockUser` xanh, JWT production lỗi

MockMvc test giả tạo authority `ORDER_READ`, nhưng JWT thực có claim `scope=orders.read` và application chưa map nó sang authority tương ứng.

**Phân tích:** Mock user test logic method policy, chưa test token mapping. Cần thêm test resource server/authorization conversion trên token thử nghiệm, kiểm tra principal/tenant và 401/403 theo contract.

## 20. Checklist review SAST cho Spring authorization

### Endpoint / filter chain

- [ ] Liệt kê đủ URL, HTTP method và entrypoint của module, gồm export/bulk/admin.
- [ ] Đối chiếu `SecurityFilterChain`, `securityMatcher`, matcher order và `anyRequest`.
- [ ] Xác định `permitAll`, `authenticated`, `hasRole`, `hasAuthority` và security policy thực.
- [ ] Kiểm tra role/authority mapping cho session/JWT/OAuth2, không suy từ tên role.
- [ ] Phân biệt 401/403 do auth, CSRF hay object permission.

### Method / service

- [ ] Bật `@EnableMethodSecurity` nếu dựa vào `@PreAuthorize`.
- [ ] Kiểm tra annotation được interceptor áp dụng trong lời gọi thật.
- [ ] Kiểm tra `this.method()`, private/final method, bean được tạo bằng `new` và đường gọi khác.
- [ ] Bảo vệ các method có thao tác đọc, ghi, xóa, export và batch.
- [ ] Không dựa chỉ vào `hasRole('USER')` để quyết định quyền với object.
- [ ] Cơ chế permission service/custom policy có test cả allowed và denied.

### Object / data

- [ ] ID/tenant/owner từ request không được coi là danh tính được xác minh.
- [ ] Truy vấn theo owner/tenant hoặc áp permission check thật trước khi trả/ghi dữ liệu.
- [ ] List/count/export/attachment cũng giới hạn dữ liệu theo quyền.
- [ ] Update/delete và bulk operations có điều kiện quyền, transaction và business state.
- [ ] DTO không để client sửa owner, tenant, role, status hoặc trường ngoài phạm vi.
- [ ] Có test cross-user, cross-tenant, admin và trạng thái nghiệp vụ đặc biệt.

### Công cụ và kiểm chứng

- [ ] Findings Semgrep/CodeQL được hiểu là **tín hiệu cần xác minh**, không tự là lỗ hổng xác nhận.
- [ ] Scan đúng commit/module và không bỏ parser/extractor errors.
- [ ] Ánh xạ CWE đúng với thiếu/sai quyền hoặc BOLA/IDOR theo bằng chứng.
- [ ] Integration tests chạy qua Spring security chain và method interceptors khi cần.
- [ ] Nếu kiểm thử động, dùng staging được phép và nhiều tài khoản/dữ liệu test.
- [ ] Lưu bằng chứng triage, thay đổi sửa lỗi và regression tests trên revision mới.

### Ghi nhớ

- **Endpoint authorization** quyết định ai được vào route; **method security** quyết định ai được gọi chức năng; **object-level authorization** quyết định ai được thao tác trên **bản ghi cụ thể**.
- `authenticated()` và `hasRole('USER')` **không tự ngăn** người dùng đổi object ID để xem dữ liệu của người khác.
- Trong Spring, phải đánh giá **cấu hình filter chain và hiệu lực thực của annotation**, đặc biệt với self-invocation qua `this` và proxy.
- Phân quyền dữ liệu nên dùng **identity/tenant đã được xác minh** và lọc tại truy vấn hoặc policy chắc chắn được thực thi.
- **SAST** tìm dấu hiệu và đường nguy hiểm; **test nhiều vai trò và DAST/API testing** xác minh hành vi trên bản triển khai được phép.
- Một finding chỉ nên được đóng sau khi **khắc phục đúng cơ chế, kiểm thử hồi quy và đối chiếu code với bản build đang chạy**.
