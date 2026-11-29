# Kiểm soát quyền truy cập và xác thực tại ranh giới ứng dụng

Trong module **SPRING_DATA_KEY_VALUE**, ứng dụng lưu entity theo keyspace và ID thông qua `KeyValueTemplate`, repository và adapter. Spring Data KeyValue cung cấp abstraction truy cập dữ liệu; nó không tự xác thực người dùng hoặc quyết định người dùng nào được đọc, sửa hay xóa một entity. Những quyết định đó thuộc ranh giới bảo mật của ứng dụng và cần được thực hiện trước khi dữ liệu được trả về hoặc thay đổi.

Một thiết kế an toàn cần xác minh danh tính người gọi (authentication), kiểm tra quyền thực hiện hành động (authorization) và kiểm tra quyền sở hữu/tenant của từng tài nguyên. Chỉ bảo vệ URL hoặc dùng ID khó đoán là chưa đủ: người dùng đã đăng nhập vẫn có thể truy cập dữ liệu của người khác nếu service chỉ gọi `findById(id)` rồi trả kết quả mà không kiểm tra quyền.

## 1. Authentication và Authorization là hai việc khác nhau

Hai khái niệm này thường đi cùng nhau nhưng có mục đích riêng:

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| Authentication (xác thực) | Người gọi là ai? | Token hợp lệ đại diện cho user `u-100` |
| Authorization (phân quyền) | Người gọi được phép làm gì? | User có authority `customer:read` |
| Ownership/tenant check | Người gọi được truy cập bản ghi cụ thể nào? | User thuộc tenant `t-01` chỉ đọc customer của `t-01` |

Authentication thành công không có nghĩa mọi thao tác đều được phép. Một người dùng có thể đăng nhập hợp lệ nhưng không có quyền xóa dữ liệu, hoặc chỉ được đọc các entity thuộc tenant của mình.

Luồng xử lý nên có các bước:

```mermaid
flowchart TD
    A[HTTP request] --> B[Authentication filter]
    B -->|Không hợp lệ| X[401 Unauthorized]
    B -->|Đã xác thực| C[Authorization rule]
    C -->|Thiếu quyền| Y[403 Forbidden]
    C -->|Có quyền hành động| D[Controller / Service]
    D --> E[Kiểm tra tenant và ownership]
    E -->|Không được truy cập| Z[404 hoặc 403 theo chính sách]
    E -->|Được phép| F[Repository / KeyValueTemplate]
    F --> G[Response]
```

Với REST API, thường dùng `401` khi chưa xác thực hoặc thông tin xác thực không hợp lệ, `403` khi đã xác thực nhưng thiếu quyền. Trường hợp tài nguyên thuộc tenant khác có thể trả `404` để không tiết lộ sự tồn tại của ID; hãy chọn một chính sách nhất quán.

## 2. Keyspace và repository không phải ranh giới phân quyền

`@KeySpace("customers")` xác định namespace logic cho entity. Nó giúp Spring Data tổ chức dữ liệu, nhưng không tự giới hạn người dùng nào được truy cập keyspace đó.

Ví dụ:

```java
@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String tenantId;
    private String name;
    private String email;
}
```

`CustomerRepository.findById(id)` chỉ diễn đạt việc tìm entity theo ID. Nó không biết user hiện tại thuộc tenant nào. Nếu controller trả trực tiếp kết quả từ repository, một người dùng có thể thử ID của tenant khác và gặp lỗi truy cập kiểu IDOR/BOLA (Insecure Direct Object Reference / Broken Object Level Authorization).

Không coi các biện pháp sau là phân quyền:

- ID là UUID khó đoán.
- Tên keyspace không xuất hiện trong URL.
- Repository interface chỉ được inject trong một số service.
- Frontend ẩn nút sửa/xóa.
- Client gửi `tenantId` và tự cam kết giá trị đó là đúng.

Quyền phải được kiểm tra ở server dựa trên danh tính đã xác thực và chính sách nghiệp vụ.

## 3. Đặt ranh giới bảo mật ở HTTP và Service

Spring Security thường bảo vệ HTTP request tại `SecurityFilterChain`. Đây là lớp phù hợp để yêu cầu người gọi đăng nhập và giới hạn endpoint theo scope/role.

Tuy nhiên, service có thể được gọi từ controller khác, scheduler, message consumer hoặc một bean nội bộ. Vì vậy, các quy tắc phân quyền quan trọng nên được bảo vệ thêm tại service method hoặc trong một authorization component dùng chung.

Một cách phân chia trách nhiệm:

- **Security filter:** xác thực credential và áp dụng quy tắc truy cập endpoint.
- **Controller:** nhận request, lấy principal đã xác thực và chuyển dữ liệu cần thiết vào service.
- **Service:** kiểm tra quyền theo hành động, tenant và ownership; điều phối nghiệp vụ.
- **Repository/Template:** truy cập dữ liệu sau khi service đã quyết định phạm vi hợp lệ.
- **Adapter:** thực hiện lưu trữ; không nên được coi là nơi duy nhất thực thi quyền người dùng.

Nếu ứng dụng cho phép nhiều module gọi thẳng repository, cần quy ước kiến trúc để các đường truy cập không bỏ qua service có kiểm tra quyền. Có thể giới hạn visibility của repository package, expose application port hoặc kiểm soát method ở tầng service.

## 4. Cấu hình Spring Security cho API dùng bearer token

Ví dụ sau giả định ứng dụng đóng vai trò OAuth2 Resource Server, nhận JWT do một identity provider đáng tin cậy phát hành. Spring Security xác minh chữ ký, issuer và các điều kiện token theo cấu hình trước khi tạo `Authentication`.

```java
@Configuration
@EnableWebSecurity
public class SecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
                .authorizeHttpRequests(authorize -> authorize
                        .requestMatchers("/actuator/health").permitAll()
                        .requestMatchers(HttpMethod.GET, "/api/customers/**")
                            .hasAuthority("SCOPE_customer.read")
                        .requestMatchers(HttpMethod.POST, "/api/customers/**")
                            .hasAuthority("SCOPE_customer.write")
                        .requestMatchers(HttpMethod.PUT, "/api/customers/**")
                            .hasAuthority("SCOPE_customer.write")
                        .requestMatchers(HttpMethod.DELETE, "/api/customers/**")
                            .hasAuthority("SCOPE_customer.delete")
                        .anyRequest().authenticated()
                )
                .oauth2ResourceServer(oauth2 -> oauth2.jwt(Customizer.withDefaults()))
                .build();
    }
}
```

Với cấu hình mặc định của resource server, scope trong JWT thường được ánh xạ thành authority có tiền tố `SCOPE_`, ví dụ `customer.read` thành `SCOPE_customer.read`. Nếu identity provider dùng claim hoặc quy ước khác, cần cấu hình `JwtAuthenticationConverter` phù hợp.

Đây là ví dụ phân quyền theo HTTP method và endpoint. Trong ứng dụng thực tế, cần xác định endpoint nào công khai, endpoint nào cần đăng nhập và scope nào được phép thực hiện từng thao tác. Không dùng `permitAll()` cho endpoint chứa dữ liệu nghiệp vụ chỉ để frontend dễ gọi.

## 5. CSRF, CORS và session cần được cấu hình theo kiểu client

Không tắt CSRF một cách máy móc chỉ vì ứng dụng có REST API:

- Nếu API dùng bearer token trong `Authorization` header và không dựa vào cookie trình duyệt để tự gửi credential, có thể thiết kế stateless và cấu hình CSRF phù hợp với mô hình đó.
- Nếu authentication dựa trên session cookie hoặc cookie tự động được trình duyệt gửi, CSRF vẫn là vấn đề cần xử lý.
- CORS chỉ quy định browser origin nào được phép gọi API; CORS không xác thực người dùng và không thay thế authorization.

Với API stateless dùng bearer token, cấu hình có thể bổ sung `SessionCreationPolicy.STATELESS`. Chỉ tắt CSRF sau khi xác nhận credential không được browser gửi tự động qua cookie và đã hiểu rõ các luồng xác thực của ứng dụng.

## 6. Lấy danh tính từ principal đã xác thực

Khi dùng JWT resource server, controller có thể nhận `Jwt` đã được Spring Security xác thực:

```java
@RestController
@RequestMapping("/api/customers")
public class CustomerController {

    private final CustomerService customerService;

    public CustomerController(CustomerService customerService) {
        this.customerService = customerService;
    }

    @GetMapping("/{id}")
    public CustomerResponse get(
            @PathVariable String id,
            @AuthenticationPrincipal Jwt jwt) {

        String tenantId = jwt.getClaimAsString("tenant_id");
        Customer customer = customerService.getForTenant(id, tenantId);
        return CustomerResponse.from(customer);
    }
}
```

`tenant_id` ở đây là claim ví dụ do identity provider phát hành và ký trong JWT. Ứng dụng phải xác minh issuer, audience, chữ ký và thời hạn token; không tự tin claim chỉ vì nó có mặt trong request.

Không lấy tenant đáng tin cậy từ query parameter, request body hoặc header tùy ý do client gửi. Nếu API nhận tenant ID để admin thao tác thay mặt tenant khác, cần một quyền quản trị rõ ràng và audit đầy đủ.

## 7. Kiểm tra ownership trong Service

Service cần đối chiếu tenant từ principal với tenant được lưu trên entity trước khi trả dữ liệu hoặc cập nhật:

```java
@Service
public class CustomerService {

    private final CustomerRepository repository;

    public CustomerService(CustomerRepository repository) {
        this.repository = repository;
    }

    public Customer getForTenant(String id, String tenantId) {
        if (tenantId == null || tenantId.isBlank()) {
            throw new AccessDeniedException("Missing tenant context");
        }

        Customer customer = repository.findById(id)
                .orElseThrow(() -> new CustomerNotFoundException(id));

        if (!tenantId.equals(customer.getTenantId())) {
            // Có thể dùng cùng phản hồi not-found để tránh lộ ID tenant khác.
            throw new CustomerNotFoundException(id);
        }

        return customer;
    }
}
```

Ví dụ này kiểm tra ownership sau khi tìm entity. Với backend lớn, nên ưu tiên truy vấn có điều kiện tenant ngay tại query nếu adapter hỗ trợ, để không đọc dữ liệu ngoài phạm vi cần thiết. Dù chọn cách nào, server phải tự xác định tenant từ principal đã xác thực.

Nếu cần kiểm tra quyền cập nhật, hãy thực hiện ownership check trước khi thay đổi entity và trước khi gọi `save`. Không dựa vào việc ID có thể đoán được hay không.

## 8. Giới hạn truy vấn danh sách theo tenant

Kiểm tra ownership một bản ghi là chưa đủ. Các thao tác liệt kê, đếm, tìm kiếm, export và phân trang cũng phải giới hạn theo tenant.

Repository có thể khai báo method theo thuộc tính tenant:

```java
public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {

    Iterable<Customer> findByTenantId(String tenantId);

    Iterable<Customer> findByTenantIdAndStatus(
            String tenantId, String status);
}
```

Service chỉ nhận tenant từ principal:

```java
public Iterable<Customer> listForTenant(String tenantId) {
    return repository.findByTenantId(tenantId);
}
```

Controller lấy tenant từ JWT như ví dụ trước, rồi gọi service. Với KeyValue Map adapter, truy vấn theo thuộc tính có thể cần duyệt keyspace; điều đó ảnh hưởng hiệu năng nhưng không phải lý do để bỏ điều kiện tenant.

Áp dụng cùng nguyên tắc cho:

- `count` và thống kê theo tenant.
- `findBy...` và mọi derived query.
- `Sort`, `Pageable` và truy vấn export.
- `existsById`, cập nhật và xóa.
- Bulk update hoặc `deleteAll`.

Không lấy một trang toàn cục rồi lọc tenant ở phía client hoặc sau khi phân trang. Cách đó có thể làm rò rỉ dữ liệu, tạo tổng số phần tử sai và làm trang bị thiếu bản ghi.

## 9. Bảo vệ service method bằng @PreAuthorize

Có thể bật method security để kiểm tra authority ngay trên service:

```java
@Configuration
@EnableMethodSecurity
public class MethodSecurityConfiguration {
}
```

Sau đó dùng annotation trên method:

```java
@Service
public class CustomerService {

    @PreAuthorize("hasAuthority('SCOPE_customer.read')")
    public Customer getForTenant(String id, String tenantId) {
        // Tìm entity và kiểm tra tenant ownership
    }

    @PreAuthorize("hasAuthority('SCOPE_customer.write')")
    public Customer updateForTenant(
            String id, String tenantId, UpdateCustomerCommand command) {
        // Kiểm tra ownership, validation và cập nhật
    }

    @PreAuthorize("hasAuthority('SCOPE_customer.delete')")
    public void deleteForTenant(String id, String tenantId) {
        // Kiểm tra ownership trước khi xóa
    }
}
```

`@PreAuthorize` kiểm tra quyền hành động; nó không tự kiểm tra entity thuộc tenant nào. Ownership vẫn phải được kiểm tra trong method hoặc một authorization component được gọi từ method.

Method security hoạt động qua Spring AOP proxy. Lời gọi nội bộ trong cùng object (self-invocation) có thể bỏ qua proxy và do đó không kích hoạt interceptor như mong đợi. Hãy tổ chức các method bảo mật thành bean được gọi qua proxy, hoặc thực hiện kiểm tra quyền tường minh trong luồng nghiệp vụ.

## 10. Phân biệt role và authority/scope

Role thường nhóm người dùng theo vai trò tổng quát; authority hoặc scope biểu diễn quyền cụ thể hơn.

| Ví dụ | Ý nghĩa |
|---|---|
| `ROLE_ADMIN` | Vai trò quản trị |
| `ROLE_SUPPORT` | Vai trò hỗ trợ |
| `SCOPE_customer.read` | Được đọc customer |
| `SCOPE_customer.write` | Được tạo/cập nhật customer |
| `SCOPE_customer.delete` | Được xóa customer |

Không nên cấp quyền quản trị chỉ để một service method chạy được. Áp dụng least privilege: mỗi principal chỉ nhận quyền cần thiết cho công việc. Với thao tác nhạy cảm, có thể yêu cầu thêm quyền tenant-specific hoặc policy theo thuộc tính tài nguyên.

## 11. Kiểm tra quyền trước khi ghi và xóa

Mọi thao tác thay đổi dữ liệu cần kiểm tra cả quyền hành động và quyền trên entity cụ thể.

Ví dụ cập nhật:

```java
@PreAuthorize("hasAuthority('SCOPE_customer.write')")
public Customer updateForTenant(
        String id, String tenantId, UpdateCustomerCommand command) {

    Customer customer = repository.findById(id)
            .orElseThrow(() -> new CustomerNotFoundException(id));

    if (!tenantId.equals(customer.getTenantId())) {
        throw new CustomerNotFoundException(id);
    }

    customer.rename(command.name());
    return repository.save(customer);
}
```

Ví dụ xóa:

```java
@PreAuthorize("hasAuthority('SCOPE_customer.delete')")
public void deleteForTenant(String id, String tenantId) {
    Customer customer = repository.findById(id)
            .orElseThrow(() -> new CustomerNotFoundException(id));

    if (!tenantId.equals(customer.getTenantId())) {
        throw new CustomerNotFoundException(id);
    }

    repository.delete(customer);
}
```

Không nhận `tenantId` từ body của lệnh cập nhật để quyết định ownership. Nếu command cho phép thay đổi tenant, đó phải là một thao tác quản trị riêng, được kiểm soát và audit chặt chẽ.

## 12. Tránh mass assignment và cập nhật field nhạy cảm

Không bind trực tiếp request body vào entity rồi lưu:

```java
// Không nên: client có thể gửi cả tenantId, role hoặc field nội bộ
Customer customer = objectMapper.readValue(body, Customer.class);
repository.save(customer);
```

Hãy dùng DTO/command chỉ chứa các field mà người gọi được phép thay đổi:

```java
public record UpdateCustomerCommand(String name, String email) {
}
```

Service tải entity hiện tại, kiểm tra ownership, sau đó chỉ cập nhật các field được cho phép. Các field như `id`, `tenantId`, `createdBy`, quyền, trạng thái kiểm duyệt hoặc audit metadata phải được quản lý ở server theo quy tắc nghiệp vụ.

## 13. Bảo vệ dữ liệu khi dùng KeyValueTemplate trực tiếp

`KeyValueTemplate` cho phép thao tác trực tiếp với entity/keyspace. Việc dùng template không tự áp dụng các quy tắc phân quyền mà service đã viết ở nơi khác.

Nếu một service gọi trực tiếp:

```java
Customer customer = keyValueTemplate.findById(
        id, Customer.class);
```

thì caller phải bảo đảm đã xác thực và kiểm tra tenant/ownership trước khi trả hoặc thay đổi kết quả. Không để controller hoặc component nghiệp vụ tùy ý inject `KeyValueTemplate` rồi truy cập mọi keyspace nếu có thể tránh.

Một cấu trúc tốt là giữ template/repository trong persistence adapter hoặc package hạ tầng, expose application service/port có kiểm soát cho các use case. Tuy nhiên, package visibility chỉ là biện pháp tổ chức mã; nó không thay thế kiểm tra bảo mật runtime.

## 14. Keyspace, tenant và chiến lược phân vùng

Một keyspace thường đại diện cho loại entity, ví dụ `customers` hoặc `orders`. Trong ứng dụng multi-tenant, có thể lưu `tenantId` như thuộc tính của entity và buộc mọi query nghiệp vụ áp dụng điều kiện tenant.

Không mặc định rằng `@KeySpace` có thể thay đổi động theo tenant hoặc rằng mỗi tenant tự động có một Map riêng. Cách ánh xạ keyspace phụ thuộc metadata và adapter. Nếu thiết kế namespace vật lý theo tenant, cần bảo đảm adapter có hỗ trợ, khóa vật lý không va chạm và mọi thao tác đều dùng namespace đã được server xác định.

Với Map adapter, dữ liệu nằm trong cùng tiến trình và keyspace không phải ranh giới bảo mật. Người dùng không nên có quyền chọn tên keyspace để đọc dữ liệu tùy ý. Keyspace phải được xác định từ entity type và mapping do ứng dụng kiểm soát.

## 15. Bảo vệ thao tác quản trị và actuator

Các endpoint quản trị có thể tác động rộng đến dữ liệu:

- Xóa toàn bộ keyspace.
- Import hoặc seed dữ liệu.
- Export dữ liệu tenant.
- Thay đổi cấu hình adapter.
- Xem health, metrics hoặc thông tin hệ thống.

Không công khai các endpoint này chỉ vì chúng không nằm trong API chính. Hãy giới hạn bằng role/authority riêng, network policy và quyền vận hành phù hợp. Chỉ expose các actuator endpoint thực sự cần thiết; health check công khai nên tiết lộ ít thông tin, còn `env`, `beans`, `configprops`, `heapdump` và các endpoint nhạy cảm cần được bảo vệ nghiêm ngặt hoặc không expose.

Seeder chạy tự động khi khởi động cũng cần được giới hạn theo profile/property; không biến endpoint quản trị thành cách gọi seeder không kiểm soát. Các thao tác import/delete hàng loạt nên có audit và xác nhận nghiệp vụ phù hợp.

## 16. Quản lý credential, password và secret

Nếu ứng dụng tự quản lý mật khẩu, không lưu plaintext trong entity KeyValue. Dùng `PasswordEncoder` phù hợp để lưu hash một chiều:

```java
@Bean
PasswordEncoder passwordEncoder() {
    return new BCryptPasswordEncoder();
}
```

Ví dụ khi tạo credential:

```java
String passwordHash = passwordEncoder.encode(rawPassword);
userRepository.save(new UserAccount(userId, passwordHash));
```

Không log mật khẩu, access token, refresh token hoặc secret. Nếu ứng dụng dùng identity provider ngoài, ưu tiên lưu định danh và metadata cần thiết thay vì sao chép password của người dùng vào KeyValue store.

Credential backend, JWT signing key và connection secret phải được cung cấp qua secret manager hoặc cấu hình môi trường được bảo vệ. Không hardcode secret vào source code, file seed hoặc log.

## 17. Bảo vệ dữ liệu nhạy cảm và log

Authorization quyết định ai được truy cập; nó không thay thế bảo vệ dữ liệu khi lưu trữ hoặc truyền tải.

- Dùng TLS cho kết nối client và backend khi phù hợp.
- Đánh giá encryption at rest của backend; Map trong heap không tự mã hóa entity.
- Chỉ trả field cần thiết qua response DTO, tránh serialize toàn bộ entity.
- Không log payload chứa email, số điện thoại, token hoặc thông tin bí mật nếu không có lý do và biện pháp bảo vệ.
- Hạn chế quyền đọc dump heap, log file và backup vì chúng có thể chứa dữ liệu trong bộ nhớ.
- Có chính sách retention và xóa dữ liệu theo yêu cầu nghiệp vụ.

Nếu dùng Map adapter, dữ liệu nằm trong heap nên có thể xuất hiện trong heap dump hoặc crash dump. Hãy giới hạn quyền truy cập các artifact vận hành này.

## 18. Xử lý truy cập bất đồng bộ

Spring Security thường lưu `SecurityContext` gắn với luồng thực thi. Khi chuyển công việc sang executor hoặc `@Async`, không giả định context sẽ tự được truyền theo mọi cách cấu hình.

Với tác vụ nền, hãy cân nhắc:

1. Truyền rõ actor ID, tenant ID và correlation ID như dữ liệu đầu vào của tác vụ.
2. Xác định tác vụ chạy với quyền của người dùng ban đầu hay service account.
3. Nếu cần truyền `SecurityContext`, dùng cơ chế executor/context propagation phù hợp của Spring Security.
4. Không lưu token thô vào hàng đợi hoặc log.
5. Kiểm tra lại quyền nếu tác vụ được trì hoãn và quyền có thể đã thay đổi.

Một tác vụ hệ thống không nên giả làm người dùng có quyền cao. Hãy dùng service identity có quyền tối thiểu và audit nguồn khởi tạo tác vụ.

## 19. Kiểm thử authentication và authorization

Kiểm thử bảo mật cần xác minh cả người dùng hợp lệ lẫn các trường hợp truy cập trái phép:

| Trường hợp | Kết quả cần xác nhận |
|---|---|
| Không có credential | API yêu cầu xác thực trả 401 |
| Token không hợp lệ/hết hạn | Không gọi service nghiệp vụ |
| Đã xác thực nhưng thiếu scope | Trả 403 |
| Có scope đọc, đúng tenant | Đọc được entity thuộc tenant |
| Có scope đọc, khác tenant | Không nhận được dữ liệu tenant khác |
| Có scope ghi nhưng khác tenant | Không cập nhật entity ngoài phạm vi |
| Có scope xóa nhưng khác tenant | Không xóa entity ngoài phạm vi |
| Cố sửa `tenantId` trong request | Giá trị tenant không bị thay đổi ngoài ý muốn |
| Truy vấn list/count/page | Chỉ chứa dữ liệu của tenant hiện tại |
| Gọi service từ đường nội bộ | Method security và ownership vẫn được áp dụng |

Với service test, truyền tenant ID đã xác định và xác minh repository không bị gọi khi thiếu quyền/ownership không hợp lệ. Với web integration test, dùng `spring-security-test` để giả lập user hoặc JWT có authority và claim tenant phù hợp.

Ví dụ dùng MockMvc với JWT test support:

```java
mockMvc.perform(get("/api/customers/c-01")
        .with(jwt()
                .jwt(token -> token.claim("tenant_id", "tenant-a"))
                .authorities(new SimpleGrantedAuthority("SCOPE_customer.read"))))
    .andExpect(status().isOk());
```

Thêm test cùng ID nhưng claim `tenant_id` là `tenant-b` để xác nhận dữ liệu của `tenant-a` không được trả về. Test này đặc biệt quan trọng để phát hiện IDOR/BOLA.

Không chỉ test controller. Cần test service method security, query scope, thao tác bulk và các đường truy cập dùng `KeyValueTemplate` trực tiếp.

## 20. Lỗi thiết kế bảo mật thường gặp

| Lỗi | Rủi ro | Cách khắc phục |
|---|---|---|
| Chỉ kiểm tra đã đăng nhập | User có thể thực hiện hành động vượt quyền | Kiểm tra authority/scope theo hành động |
| Chỉ ẩn nút trên frontend | API vẫn có thể bị gọi trực tiếp | Enforce ở server |
| Tìm theo ID rồi trả ngay | IDOR/BOLA | Kiểm tra tenant/ownership trước khi trả |
| Tin `tenantId` từ request | Client giả mạo tenant | Lấy từ principal/claim đã xác thực |
| Chỉ lọc tenant ở trang hiện tại | Rò rỉ count hoặc dữ liệu trang khác | Scope query trước sort/pagination/count |
| Dùng keyspace làm ranh giới bảo mật | Keyspace không kiểm tra principal | Authorization ở service/API |
| Inject template ở mọi nơi | Có thể bỏ qua policy của service | Giữ persistence API trong adapter/hạ tầng |
| Bind request trực tiếp vào entity | Mass assignment field nhạy cảm | DTO allowlist và cập nhật có kiểm soát |
| Dùng role admin cho mọi service | Quyền quá rộng | Least privilege theo scope/authority |
| Tắt CSRF không phân tích | Request dùng cookie có thể bị giả mạo | Cấu hình theo mô hình credential |
| Cho phép actuator không giới hạn | Lộ cấu hình, bean hoặc dữ liệu vận hành | Giới hạn endpoint, network và authority |
| Không test tenant chéo | Lỗi phân quyền lọt vào production | Integration test IDOR/BOLA và list/count/page |

## 21. Checklist bảo vệ ứng dụng Spring Data KeyValue

| Câu hỏi | Điều cần xác nhận |
|---|---|
| Credential được xác thực ở đâu? | Security filter/resource server hoặc identity integration rõ ràng |
| Token có được kiểm tra đầy đủ? | Signature, issuer, audience, expiry và authority mapping |
| Endpoint có scope phù hợp? | GET/POST/PUT/DELETE được phân quyền riêng |
| Service có bảo vệ method nhạy cảm? | Method security hoặc authorization component |
| Tenant lấy từ đâu? | Principal/claim đáng tin cậy, không phải request tùy ý |
| Entity có ownership check? | Trước khi đọc/trả, cập nhật hoặc xóa |
| List/count/page có tenant scope? | Lọc tại query/service trước pagination |
| Có đường truy cập trực tiếp template? | Không bỏ qua service policy |
| DTO có allowlist field? | Không mass assignment `tenantId`, role hoặc audit field |
| Admin/actuator có được bảo vệ? | Least privilege và network restriction |
| Secret/password có an toàn? | Hash password, secret manager, không log token |
| Dữ liệu nhạy cảm có được bảo vệ? | TLS, encryption backend, response DTO và log policy |
| Async task giữ đúng actor? | Context propagation hoặc service identity tường minh |
| Có test IDOR/BOLA? | Cùng ID khác tenant bị từ chối |

Spring Data KeyValue cung cấp cách truy cập dữ liệu theo entity, keyspace và ID; nó không thay thế authentication hoặc authorization. Hãy xác thực người gọi ở security boundary, kiểm tra authority theo hành động và kiểm tra tenant/ownership ở service trước khi trả hoặc thay đổi entity. Keyspace, UUID và giao diện frontend không phải cơ chế phân quyền. Với Map adapter, cần nhớ rằng dữ liệu nằm trong heap của tiến trình và adapter không tự cô lập tenant; mọi truy vấn, count, pagination, update và delete phải được giới hạn theo principal đã xác thực. Kiểm thử các trường hợp truy cập chéo tenant là điều kiện quan trọng trước khi đưa ứng dụng vào vận hành.
