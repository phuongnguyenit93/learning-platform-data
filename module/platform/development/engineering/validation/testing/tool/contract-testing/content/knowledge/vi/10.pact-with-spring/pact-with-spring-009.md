# Xử lý xác thực thử nghiệm và bộ lọc Spring Security

## 1. Vấn đề: HTTP contract đúng nhưng request bị Spring Security chặn

Một Pact consumer test có thể đã tạo được hợp đồng cho request:

~~~http
GET /v1/inventory/SKU-42 HTTP/1.1
Accept: application/json
Authorization: Bearer pact-token-with-read-scope

HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-42",
  "available": true,
  "quantity": 5
}
~~~

Nhưng khi `inventory-service` chạy provider verification bằng Pact JVM và Spring Boot, verifier có thể chỉ nhận `401 Unauthorized`, `403 Forbidden` hoặc một response redirect. Lúc này hợp đồng JSON chưa hẳn sai: request có thể đã bị **bộ lọc bảo mật** xử lý trước khi tới controller.

Một phép xác minh hợp đồng đáng tin cậy phải làm rõ **ranh giới nào đang được kiểm tra**:

- Nếu consumer gọi endpoint cần bearer token, bài contract test cần mô tả cách truyền credential thử nghiệm phù hợp.
- Nếu Spring Boot provider thực sự chịu trách nhiệm xác thực/phân quyền, provider verification nên đi qua filter chain liên quan và kiểm tra ít nhất các nhánh bảo mật mà consumer phụ thuộc.
- Nếu xác thực chỉ diễn ra tại API gateway bên ngoài provider, cần xác định đó là một ranh giới khác; không được suy rằng kiểm thử thẳng controller đã bảo vệ chính sách gateway.
- Token, user, role và scope trong test phải được cô lập khỏi tài khoản production và hệ thống nhận dạng thật.

Trong module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`, mục tiêu thực hành là kiểm thử hợp đồng bằng Pact JVM/Pact Broker cùng Java/Spring, cô lập dữ liệu, theo dõi version và tự động hóa CI/CD. Bài này thuộc chương **Pact với Spring** và tập trung vào **cách giữ provider verification nhất quán với Spring Security mà không vô hiệu hóa bảo mật một cách tùy tiện**.

Sau bài học, người học cần:

1. Giải thích đường đi của request Pact qua Spring Security filter chain trước controller.
2. Phân biệt mã `401`, `403` và lỗi nghiệp vụ `404` trong báo cáo Pact.
3. Chọn cơ chế credential thử nghiệm: token giả được giải mã bởi decoder test, identity giả qua MockMvc hoặc issuer/key test cô lập.
4. Cấu hình provider verification với `@SpringBootTest`, `HttpTestTarget`, `@State` và `verifyInteraction()`.
5. Biết vì sao `@WithMockUser`, `permitAll` hoặc `addFilters=false` có thể cho tín hiệu sai khi kiểm thử HTTP thật.
6. Tách rõ trách nhiệm của consumer Pact test, provider verification, security tests và kiểm thử end-to-end.

## 2. Một request đi qua những lớp nào?

Trong ứng dụng Spring Boot có Spring Security, request không đi thẳng từ HTTP server vào controller. Nó thường đi qua một chuỗi các filter, trong đó có filter xử lý bearer token, context bảo mật, exception handling và authorization. Cấu hình cụ thể quyết định filter nào thực sự hoạt động.

~~~mermaid
flowchart TD
    A["Pact JVM verifier"] --> B["HttpTestTarget: Spring Boot HTTP server"]
    B --> C["Servlet FilterChain / Spring Security"]
    C --> D{"Có credential phù hợp?"}
    D -->|Không / không hợp lệ| E["Authentication entry point: thường 401"]
    D -->|Có| F["SecurityContext và authorities"]
    F --> G{"Đủ quyền truy cập endpoint?"}
    G -->|Không| H["Access denied: thường 403"]
    G -->|Có| I["DispatcherServlet / Controller"]
    I --> J["Service + test database / fixture"]
    J --> K["HTTP response"]
    E --> L["Pact so response theo interaction"]
    H --> L
    K --> L
~~~

Đây là sơ đồ khái niệm; chi tiết filter, entry point và response thực tế phụ thuộc Spring Security version, loại authentication, cấu hình request matcher và custom exception handling.

**Tại sao cần phân biệt?** Khi Pact báo kỳ vọng `200` nhưng thực nhận `401`, thay vì vội sửa JSON contract hoặc provider state, hãy kiểm tra request có gửi `Authorization`, token có được decoder chấp nhận và filter chain nào đang bảo vệ endpoint.

## 3. Authentication, authorization và mã HTTP

**Authentication** xác định người gọi là ai hoặc credential có được chấp nhận không. **Authorization** xác định danh tính đã xác thực có được phép thực hiện một hành động không.

| Tình huống | Điều kiện minh họa | Response thường mong đợi với bearer-protected API |
|---|---|---|
| Thiếu token | Không có `Authorization`, endpoint bắt buộc xác thực | `401 Unauthorized` |
| Token sai/hết hạn | Token không vượt bước decoder/validation | `401 Unauthorized` |
| Token hợp lệ, thiếu scope | Đã xác thực nhưng không có `inventory.read` | `403 Forbidden` |
| Token có scope đọc, SKU có hàng | Được phép truy cập, controller xử lý | `200 OK` |
| Token có scope đọc, SKU không có | Được phép truy cập nhưng dữ liệu không tồn tại | `404 Not Found` |

Các status trên là **hành vi tham chiếu cho cấu hình resource server phổ biến**, không phải quy tắc bất biến của mọi ứng dụng. Một số hệ thống dùng custom `AuthenticationEntryPoint`, `AccessDeniedHandler`, gateway hoặc quy tắc che giấu tồn tại tài nguyên dẫn đến status/body khác. Trước khi viết pact, hãy thống nhất behavior thật của API.

Phân biệt `401` và `403` rất quan trọng nếu consumer có logic riêng:

- `401`: xóa session, yêu cầu đăng nhập lại hoặc refresh credential theo chính sách.
- `403`: thông báo không đủ quyền, không lặp refresh token vô hạn.
- `404`: xử lý mã hàng không tồn tại, không nhầm với lỗi quyền truy cập.

Nếu consumer **không** phân biệt các lỗi này trong API đang dùng, không cần thêm interaction chỉ để tăng số test. Nhưng nếu code có những nhánh khác nhau, các response tương ứng là **phần hợp đồng có ý nghĩa**.

## 4. Xác định ranh giới kiểm thử trước khi chỉnh Spring Security

Cùng một request `GET /v1/inventory/SKU-42` có thể đi qua nhiều lớp:

~~~text
order-service
    |
    | HTTPS + bearer token
    v
API gateway / reverse proxy (có thể xác thực ngoài)
    |
    | HTTP/mTLS/service credential
    v
inventory-service (Spring Security)
    |
    v
InventoryController
~~~

Đặt câu hỏi:

1. Pact mô tả giao diện **consumer nhìn thấy** hay endpoint HTTP nội bộ của provider?
2. Consumer có phải gửi `Authorization` không? Hay gateway mới bổ sung header danh tính?
3. Controller có cần chính sách scope/role riêng không, hay chỉ dựa vào gateway?
4. Provider verification đang trỏ thẳng tới Spring Boot bằng `localhost:randomPort` hay qua gateway test?
5. Có nhiều `SecurityFilterChain` với request matcher khác nhau không?

Nếu hợp đồng consumer nói `/api/inventory/...` nhưng provider verifier gọi trực tiếp `/v1/inventory/...`, đường dẫn có thể không khớp do rewrite tại gateway. Đừng bỏ prefix tùy tiện để làm test xanh; xác định đúng bề mặt API được hứa với consumer và thử những phần trách nhiệm còn lại bằng kiểm thử bổ sung.

## 5. Một cấu hình Spring Security minh họa

Giả sử `inventory-service` là Spring Boot resource server sử dụng JWT. Endpoint tra tồn kho yêu cầu authority `SCOPE_inventory.read`.

~~~java
@Configuration
class ApiSecurityConfig {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/v1/inventory/**")
                .hasAuthority("SCOPE_inventory.read")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults())
            );

        return http.build();
    }
}
~~~

Đây là cấu hình **minh họa** theo Spring Security hiện đại; cần dependency `spring-boot-starter-security`, OAuth2 Resource Server/Jose khi dùng JWT, một `JwtDecoder` và import tương ứng. Các ứng dụng có nhiều filter chain, custom authentication converter hoặc quy tắc riêng cần bổ sung cấu hình của mình.

Hãy chú ý:

- `hasAuthority("SCOPE_inventory.read")` kiểm tra **authority**, không chỉ chuỗi raw có trong `Authorization`.
- Với cấu hình JWT resource server thường gặp, scope claim được chuyển thành authority có prefix `SCOPE_`. Nếu ứng dụng dùng converter khác, ánh xạ có thể thay đổi.
- `hasRole("ADMIN")` thường kỳ vọng authority `ROLE_ADMIN`; `role` và `scope` không tự tương đương.
- `anyRequest().authenticated()` chỉ yêu cầu đã xác thực đối với những endpoint chưa có rule riêng; yêu cầu nghiệp vụ cụ thể phải được khai báo rõ.

**Không đưa `permitAll()` cho toàn bộ API chỉ để Pact verification vượt filter.** Làm vậy có thể khiến bài test `200` xanh trong khi một thay đổi bảo mật nghiêm trọng đã bị che giấu.

## 6. Token trong Pact consumer interaction

Consumer Pact test cần gọi **HTTP client thực tế** qua Pact Mock Server. Với API có bearer authentication, client được cấu hình gửi credential phù hợp để mock quan sát request.

Ví dụ interaction:

~~~java
@Pact(consumer = "order-service", provider = "inventory-service")
RequestResponsePact authenticatedInventory(PactDslWithProvider builder) {
    return builder
        .given("SKU-42 exists with five units")
        .uponReceiving("an authorized inventory lookup")
        .method("GET")
        .path("/v1/inventory/SKU-42")
        .headers(Map.of(
            "Accept", "application/json",
            "Authorization", "Bearer pact-token-with-read-scope"
        ))
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("sku", "SKU-42")
            .booleanValue("available", true)
            .integerType("quantity", 5))
        .toPact();
}
~~~

Đây là **phần khai báo Pact DSL**, không phải lớp JUnit đầy đủ. Cần chọn API và import đúng phiên bản Pact JVM/JUnit đang sử dụng. Consumer test cần gọi client thật, ví dụ `client.getInventory("SKU-42")`, và khẳng định nó giải mã được SKU, quantity và trạng thái còn hàng.

`pact-token-with-read-scope` trong ví dụ là **chuỗi thử nghiệm vô hại**, không phải JWT thật. Nếu provider bảo vệ API bằng decoder JWT thực, chuỗi này sẽ bị từ chối. Muốn provider verification thành công mà vẫn đi qua security chain, phải có **cơ chế xác thực thử nghiệm được giới hạn trong môi trường test**.

### Có nên ghi token vào Pact file?

Hãy chỉ lưu credential **giả, không có quyền truy cập hệ thống thật**. Pact file có thể:

- Được commit trong source hoặc publish lên Pact Broker.
- Xuất hiện trong build artifact, log, report hoặc diff của CI.
- Được nhiều nhóm cùng truy xuất.

Vì thế tuyệt đối không đưa bearer token production, refresh token, password hoặc private key thực vào example. Nếu hợp đồng chỉ yêu cầu định dạng header và không phụ thuộc token cụ thể, cân nhắc matcher header phù hợp nhưng vẫn bảo vệ request mà consumer gửi. Việc đổi sang regex không làm một token thật trở nên an toàn để công bố.

## 7. Ba chiến lược kiểm thử bảo mật với Pact và Spring

Không có một lựa chọn đúng cho mọi project.

| Chiến lược | Cách hoạt động | Kiểm tra được | Không kiểm tra được / hạn chế |
|---|---|---|---|
| **A. JWT decoder test** | Giữ security chain, thay decoder bằng implementation test chấp nhận một vài token giả | Authentication/authorization filter, scope mapping, HTTP status và controller | Không kiểm tra chữ ký JWT hoặc OIDC issuer thật |
| **B. MockMvc security test** | Dùng MockMvc và `spring-security-test` để đưa principal/authorities giả vào request | MVC filters, route, authorization rules trong test context phù hợp | Không giống hoàn toàn HTTP socket; có thể bypass token decoding |
| **C. Issuer/JWK test cô lập** | Chạy identity provider/JWK endpoint giả hoặc phát JWT ký bởi khóa test | Kiểm tra gần thực tế hơn: chữ ký, issuer, audience, expiration tùy cấu hình | Thiết lập phức tạp và chậm hơn, có rủi ro flakiness từ thời gian/hạ tầng |

**Khuyến nghị theo mục tiêu:** nếu bài Pact đang bảo vệ contract HTTP và các nhánh `200/401/403`, chiến lược A thường dễ kiểm soát. Nếu cần chứng minh Spring Security policy độc lập, bổ sung MockMvc tests. Nếu ranh giới quan trọng là xác minh chữ ký/issuer, cần chiến lược C hoặc integration tests thích hợp.

Không được kết luận test JWT decoder giả đã chứng minh hệ thống xác minh cryptographic signature đúng. Nó chỉ chứng minh những lớp mà test thực sự thực thi.

## 8. Chiến lược A: giữ filter chain, thay JwtDecoder chỉ trong test

Giả sử production Spring Security vẫn có cấu hình `SecurityFilterChain` như mục 5. Thay vì chuyển endpoint thành `permitAll`, bài Pact provider verification có thể nạp một `JwtDecoder` **chỉ có trong test context**.

### Test decoder nhận một vài token vô hại

~~~java
@TestConfiguration
class ContractJwtDecoderConfig {

    @Bean
    @Primary
    JwtDecoder contractJwtDecoder() {
        return token -> {
            final String scope;
            if ("pact-token-with-read-scope".equals(token)) {
                scope = "inventory.read";
            } else if ("pact-token-without-read-scope".equals(token)) {
                scope = "profile.read";
            } else {
                throw new BadJwtException("Rejected test token");
            }

            return Jwt.withTokenValue(token)
                .header("alg", "RS256")
                .subject("contract-consumer")
                .claim("scope", scope)
                .issuedAt(Instant.parse("2026-01-01T00:00:00Z"))
                .expiresAt(Instant.parse("2030-01-01T00:00:00Z"))
                .build();
        };
    }
}
~~~

Ví dụ sử dụng các class Spring Security OAuth2 Resource Server/Jose và `@TestConfiguration` của Spring Boot; cần import, dependency và phiên bản Spring tương thích. Chuỗi token được trả về bởi decoder test **không phải JWT đã được ký**, dù header mẫu có `alg=RS256`. Chính decoder test chọn bỏ qua bước xác minh chữ ký, chỉ trong JVM test. Không triển khai decoder này vào production.

Giải thích cơ chế:

1. HTTP request vẫn đi qua `BearerTokenAuthenticationFilter` của resource server (nếu chain đang bật kiểu bearer đó).
2. Filter tách phần token trong `Authorization` và yêu cầu `JwtDecoder.decode(...)`.
3. Decoder test chấp nhận `pact-token-with-read-scope` và tạo một `Jwt` có scope `inventory.read`.
4. Bộ chuyển đổi authorities của ứng dụng chuyển scope thành authority (trong cấu hình mặc định thường là `SCOPE_inventory.read`).
5. Authorization filter cho phép request GET theo chính sách ở mục 5.
6. Controller và dữ liệu nghiệp vụ được thực thi thật; Pact so sánh HTTP response với interaction.

Nếu token là `pact-token-without-read-scope`, người gọi đã xác thực nhưng không có quyền đọc tồn kho; response thường là `403`. Nếu token không thuộc hai giá trị được định nghĩa, decoder ném lỗi JWT khiến authentication thất bại, thường là `401`.

### Giới hạn phạm vi test configuration

Trong test class, có thể nạp cấu hình này bằng:

~~~java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Import(ContractJwtDecoderConfig.class)
class InventoryProviderPactTest {
    // Pact verification ở mục tiếp theo.
}
~~~

Lớp `ContractJwtDecoderConfig` phải sống trong test source set hoặc một cấu hình chỉ test có thể kiểm soát. `@Primary` ưu tiên decoder test nếu có nhiều bean tương ứng, nhưng vẫn cần xác nhận ứng dụng thực sự sử dụng đúng bean và không có custom filter/decoder riêng bỏ qua nó. Nếu ứng dụng cấu hình `JwtDecoder` bằng cơ chế khác, phải điều chỉnh **test wiring**, không phải thay production security policy.

Không đưa test decoder vào package auto-scan của production nếu thiếu kiểm soát. Trong dự án thật, phải giữ ranh giới test/prod rõ ràng (test source set, `@Import` hoặc cấu hình test profile được quản lý chặt).

## 9. Kết hợp với `@SpringBootTest` và Pact provider verification

Một provider test Spring Boot/JUnit 5 minh họa:

~~~java
@Provider("inventory-service")
@PactFolder("pacts")
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Import(ContractJwtDecoderConfig.class)
class InventoryProviderPactTest {

    @LocalServerPort
    int port;

    @Autowired
    InventoryTestFixture fixture;

    @BeforeEach
    void setTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("SKU-42 exists with five units")
    void availableSku() {
        fixture.replaceSku("SKU-42", 5);
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPactInteraction(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
~~~

Đây là **khung tích hợp**, chưa phải project hoàn chỉnh. `InventoryTestFixture` là helper do dự án viết, `@PactFolder("pacts")` là nguồn pact local minh họa; để dùng Pact Broker cần cấu hình nguồn, selector/version và credentials phù hợp phiên bản Pact JVM. Cần import và dependency Spring/Pact/JUnit đúng version khi triển khai.

Những gì diễn ra khi test chạy:

1. JUnit/Pact tạo một invocation cho interaction được chọn.
2. `@BeforeEach` gắn HTTP target với ứng dụng Spring đang nghe ở cổng ngẫu nhiên.
3. `@State` chuẩn bị SKU trong test database.
4. `verifyInteraction()` phát request có `Authorization: Bearer pact-token-with-read-scope` như pact đã mô tả.
5. Request đi qua Spring Security filter chain và decoder test.
6. Được cấp scope đọc, request đi đến controller thật.
7. Provider trả status/header/JSON thực tế; Pact áp dụng matching rules.

**Không tự thêm token vào response body hoặc provider state chỉ để né authentication.** State tạo dữ liệu nghiệp vụ; credential của request là một phần khác của interaction và security configuration.

## 10. Ba Pact interaction bảo vệ `200`, `401` và `403`

Giả sử `order-service` thực sự phân biệt ba tình huống trên. Các interaction nên diễn đạt những request khác nhau:

### Trường hợp 1: có quyền đọc → `200`

~~~java
@Pact(consumer = "order-service", provider = "inventory-service")
RequestResponsePact authorizedLookup(PactDslWithProvider builder) {
    return builder
        .given("SKU-42 exists with five units")
        .uponReceiving("inventory lookup with read permission")
        .method("GET")
        .path("/v1/inventory/SKU-42")
        .headers(Map.of(
            "Authorization", "Bearer pact-token-with-read-scope",
            "Accept", "application/json"
        ))
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("sku", "SKU-42")
            .booleanValue("available", true)
            .integerType("quantity", 5))
        .toPact();
}
~~~

### Trường hợp 2: không gửi token → `401`

~~~java
@Pact(consumer = "order-service", provider = "inventory-service")
RequestResponsePact missingAuthorization(PactDslWithProvider builder) {
    return builder
        .uponReceiving("inventory lookup without credentials")
        .method("GET")
        .path("/v1/inventory/SKU-42")
        .headers(Map.of("Accept", "application/json"))
        .willRespondWith()
        .status(401)
        .toPact();
}
~~~

### Trường hợp 3: token hợp lệ nhưng thiếu scope → `403`

~~~java
@Pact(consumer = "order-service", provider = "inventory-service")
RequestResponsePact forbiddenLookup(PactDslWithProvider builder) {
    return builder
        .uponReceiving("inventory lookup with insufficient permission")
        .method("GET")
        .path("/v1/inventory/SKU-42")
        .headers(Map.of(
            "Authorization", "Bearer pact-token-without-read-scope",
            "Accept", "application/json"
        ))
        .willRespondWith()
        .status(403)
        .toPact();
}
~~~

Cả ba đoạn là ví dụ tương tác riêng; khi lắp vào class test thật cần JUnit Pact extension, method test gọi HTTP client hoặc client configuration tương ứng. Với test 401/403, request thường bị filter chặn **trước controller**; provider state tồn kho không nhất thiết cần thiết nếu response không phụ thuộc dữ liệu. Trong trường hợp app cố gắng truy cập DB trước authorization, đó có thể là dấu hiệu thiết kế cần xem xét.

Nếu API quy định JSON error body hoặc `WWW-Authenticate` header cụ thể mà consumer sử dụng, cần mô tả và kiểm tra đúng các trường đó. Không khóa cứng toàn bộ error body do framework sinh nếu consumer thực sự không phụ thuộc: thông điệp framework, khoảng trắng và header phụ có thể thay đổi khi nâng Spring version mà không tạo breaking change với consumer.

### Một test 401 “xanh” không chứng minh mọi token giả đều bị từ chối

Interaction chỉ kiểm tra một trường hợp cụ thể (ví dụ thiếu `Authorization`). Nó không kiểm tra mọi token bị sửa chữ ký, issuer lạ, audience sai hoặc session hijacking. Những thuộc tính đó cần security/integration test chuyên biệt. Hãy để Pact bảo vệ **các nhánh giao diện tiêu biểu mà consumer thực sự dựa vào**.

## 11. Vì sao `@WithMockUser` không giải quyết được HTTP provider verification?

`spring-security-test` cung cấp `@WithMockUser` và các request post-processor cho MockMvc. Chúng hữu ích khi test chạy trong Spring test context mà security state được áp dụng vào đúng request.

Ví dụ với MockMvc:

~~~java
@Test
@WithMockUser(authorities = "SCOPE_inventory.read")
void permitsAuthorizedRead() throws Exception {
    mockMvc.perform(get("/v1/inventory/SKU-42"))
        .andExpect(status().isOk());
}
~~~

Đây là **ví dụ MVC security test**, cần `MockMvc`, `spring-security-test`, ứng dụng/fixture phù hợp và filter chain được đưa vào MockMvc. `@WithMockUser` hỗ trợ đặt `SecurityContext` cho test theo cơ chế của Spring Security Test.

Nhưng khi dùng:

~~~java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
~~~

và Pact `HttpTestTarget` gửi HTTP request qua socket đến server, request được xử lý trên **server thread** riêng. `@WithMockUser` trên JUnit test thread không tự biến thành `Authorization` header của request từ Pact. Vì vậy, chỉ thêm `@WithMockUser` lên provider test có thể vẫn nhận `401`.

Một số integration phù hợp cho MockMvc-based Pact provider verification có thể dùng target kiểu MockMvc. Khi đó cần chắc chắn MockMvc thực sự đăng ký Spring Security filters và các request được cấu hình identity như mong muốn. Đừng mặc định ví dụ `@WithMockUser` cho MVC test có thể sao chép trực tiếp sang HTTP verifier.

## 12. `@AutoConfigureMockMvc(addFilters = false)`: vì sao cần cẩn trọng?

Trong một số test Spring, người viết sử dụng:

~~~java
@AutoConfigureMockMvc(addFilters = false)
~~~

Cấu hình này thường làm MockMvc không áp dụng các servlet filters được đăng ký trong test MockMvc đó, bao gồm security filters. Nó có thể hợp lý đối với **unit/slice test của controller** khi security policy được kiểm tra ở nơi khác.

Nhưng nếu mục tiêu là hợp đồng bao gồm `401` và `403`, tắt filters khiến test không còn đi qua authentication và authorization:

| Cấu hình kiểm thử | Kết quả dễ xuất hiện | Điều còn thiếu |
|---|---|---|
| MockMvc có security filters | 401/403/200 theo policy | Phù hợp để kiểm tra filter/route nếu setup đúng |
| MockMvc `addFilters=false` | Request có thể vào controller dù không có auth | Không chứng minh access control |
| HTTP target thật với Spring Security bật | Request qua filter chain server | Cần token/decoder/issuer test thích hợp |
| Production chain bị đổi thành `permitAll` | Test 200 dễ xanh | Có thể che giấu breaking security change |

Chọn tắt filters **có chủ đích** khi scope bài test chỉ là mapping/serialization, ghi rõ phần bảo mật sẽ được bảo vệ bằng test khác. Không được gọi một bài test đã tắt filters là bằng chứng endpoint bảo mật đúng.

## 13. CSRF: lỗi `403` không phải lúc nào cũng vì thiếu scope

Spring Security có khả năng bảo vệ **Cross-Site Request Forgery (CSRF)**, đặc biệt quan trọng với ứng dụng dùng browser session/cookie authentication. Các request thay đổi trạng thái như `POST`, `PUT` hoặc `DELETE` có thể bị từ chối nếu thiếu CSRF token, tùy security configuration.

Ví dụ Pact provider verification cho:

~~~http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Authorization: Bearer pact-token-with-write-scope

{"sku":"SKU-42","quantity":1}
~~~

Nếu nhận `403`, có ít nhất hai nhóm nguyên nhân:

1. Caller đã xác thực nhưng **thiếu authority** viết đơn hàng.
2. Request đã bị **CSRF filter** chặn trước khi đến controller do thiếu token CSRF theo chính sách ứng dụng.

### Có nên disable CSRF?

Với một API stateless thực sự chỉ sử dụng bearer token trong `Authorization` và không dựa vào cookie/session có thể bị browser tự gửi, vô hiệu hóa CSRF cho phần API phù hợp là một thiết kế thường được cân nhắc:

~~~java
http.csrf(csrf -> csrf.disable());
~~~

Tuy nhiên, **không áp dụng toàn cục chỉ để làm Pact test qua `POST`**. Nếu ứng dụng còn có UI dùng cookie hoặc nhiều security chains, tắt CSRF sai phạm vi có thể gây lỗ hổng. Một cách thiết kế tốt hơn có thể là chia các `SecurityFilterChain` hoặc cấu hình bỏ qua CSRF cho endpoint phù hợp dựa trên phân tích kiến trúc.

Nếu API yêu cầu CSRF token thật, Pact interaction và test target cần xử lý token theo cơ chế đó. Với MockMvc, `spring-security-test` hỗ trợ `.with(csrf())`; với HTTP target qua socket, cần gửi token/cookie thực theo flow. Không giả định một mock principal đã thay thế được bước CSRF.

### Những bước phân loại lỗi `403`

- Xem filter/handler nào sinh ra response.
- Kiểm tra method HTTP, loại authentication và có cookie/session không.
- Xem scope/role thực của authentication.
- Kiểm tra yêu cầu CSRF token của chain tương ứng.
- Đối chiếu Pact request headers và token đã gửi.

Một status `403` **không đủ thông tin** để kết luận ngay “người dùng thiếu quyền”.

## 14. FilterChain order và nhiều bộ quy tắc bảo mật

Ứng dụng Spring lớn có thể có nhiều `SecurityFilterChain`, ví dụ:

- API stateless `/v1/**` dùng bearer JWT.
- UI `/admin/**` dùng session/form login.
- Endpoint health `/actuator/health` được cho phép truy cập theo policy.

Spring Security chọn chain theo request matcher và thứ tự. Nếu filter chain API không được chọn hoặc một rule rộng bắt request trước, provider verification có thể nhận redirect `302`, login page HTML, `401` hoặc `403` thay cho JSON.

Các điểm cần kiểm tra khi thấy response “không giống API”:

1. Request path/case/HTTP method có khớp security matcher không?
2. Chain dành cho API có thứ tự phù hợp không?
3. Một custom filter có đang chặn trước bearer authentication không?
4. Có exception handler chuyển lỗi bảo mật thành HTML không?
5. Có gateway thêm/bớt prefix làm request rơi vào chain khác không?

Không sửa response body matcher từ JSON thành HTML chỉ vì test đang nhận trang đăng nhập. Cần sửa đường đi security/target để gọi đúng API contract.

## 15. Dữ liệu provider state và danh tính thử nghiệm là hai trách nhiệm khác nhau

Pact provider state có thể chuẩn bị:

~~~java
@State("SKU-42 exists with five units")
void setupInventory() {
    inventoryFixture.replaceSku("SKU-42", 5);
}
~~~

State này **chỉ tạo điều kiện nghiệp vụ**. Nó không tự tạo bearer token, không đưa principal vào `SecurityContext` và không bỏ qua filter. Authentication cần được cung cấp qua request và test security configuration.

Tuy nhiên, nếu authorization phụ thuộc dữ liệu trong database (ví dụ tenant, người dùng sở hữu đơn hàng, subscription), provider state cũng phải dựng **quan hệ dữ liệu** đúng:

~~~text
Test identity:
  subject = contract-consumer
  tenant  = TENANT-A

Provider state:
  order ORD-42 thuộc TENANT-A

Request:
  GET /v1/orders/ORD-42
  Authorization: Bearer <test credential mapped to TENANT-A>

Expected:
  200, order ORD-42
~~~

Nếu `order ORD-42` thuộc `TENANT-B` nhưng token là `TENANT-A`, response có thể bị từ chối vì policy tenant, hoàn toàn khác với lỗi JSON schema. Khi test authorization theo ownership, cần mô tả rõ principal claims và dữ liệu fixture tương ứng.

### Không dùng dữ liệu “ngầm” từ hệ thống đang chạy

Các cạm bẫy:

- Dựa vào user test đã được seed thủ công từ một lần chạy trước.
- Dùng token thật còn sống rồi vô tình phụ thuộc hạn sử dụng.
- Cấp quyền admin cho tất cả principal để mọi interaction pass.
- Dùng cơ sở dữ liệu staging chung, bị thay đổi bởi các test/nhóm khác.
- Chạy `@Transactional` ở JUnit thread nhưng dữ liệu chưa commit nên HTTP server thread không nhìn thấy.

Chọn test database riêng, fixture tái lập và token vô hại. Với dữ liệu authorization theo tenant, mỗi interaction cần tự tạo điều kiện đầy đủ và không rò rỉ sang interaction khác.

## 16. Test token không nên thay đổi theo thời gian một cách ngẫu nhiên

Một JWT thực có trường `exp` (expiration), `nbf` (not before) và có thể có issuer/audience. Nếu test dùng token được copy thủ công từ hôm trước, bài Pact có thể chạy hôm nay rồi thất bại sau khi token hết hạn.

Các cách xử lý phù hợp với mục tiêu:

| Mục tiêu test | Cách gợi ý | Giới hạn |
|---|---|---|
| Chỉ cần chứng minh filter và quyền dựa trên scope | Test decoder với token định danh cố định, chỉ chạy trong test context | Không kiểm tra signature |
| Muốn kiểm tra xác minh signature và issuer | Tạo JWT ký bằng khóa test/issuer test cô lập | Cần cấu hình JWK/clock/validation |
| Muốn kiểm tra token hết hạn | Test độc lập với thời gian cố định/clock có kiểm soát hoặc token hết hạn có chủ đích | Không dùng token vô tình hết hạn |
| Muốn kiểm tra OAuth/OIDC login đầy đủ | Integration/end-to-end với identity provider test | Tốn hạ tầng; vượt phạm vi Pact response matcher |

Nếu provider được bảo vệ bằng mTLS hoặc API key thay JWT, nguyên tắc tương tự: tạo identity test kiểm soát được, không dùng secrets production và xác định chính xác filter/handshake được thực thi. Đừng thay toàn bộ cơ chế authentication chỉ để một mẫu Pact dễ chạy.

## 17. Header, token động và giới hạn matching rules

Pact có matching rules cho request header và response. Ví dụ:

~~~text
Authorization: Bearer pact-token-with-read-scope
~~~

Khi consumer test gửi header này qua Pact Mock Server, pact file có thể lưu giá trị ví dụ. Nếu muốn token động, có thể cần matcher header phù hợp, generator, hoặc cơ chế request filter trong provider test tùy phiên bản Pact JVM.

**Điểm dễ hiểu sai:** một regex như `^Bearer .+$` chỉ bảo vệ **hình thức** của header; nó không xác minh token có chữ ký đúng, chưa hết hạn hoặc có authority `inventory.read`. Phần authentication phải do Spring Security hoặc component chuyên trách thực thi trong môi trường kiểm thử.

### Khi cần thêm header phía provider verifier

Một số cấu hình Pact JVM hỗ trợ **request filter hook** dành cho provider verification để thêm/sửa header trước khi gửi request. Đây có thể là cách cung cấp token test động nếu không muốn lưu token cụ thể trong pact.

Nhưng cần đặc biệt cẩn thận:

- Nếu tất cả request đều bị hook **tự động gắn token hợp lệ**, interaction mong đợi `401` vì thiếu token sẽ **không còn kiểm tra đúng điều kiện**.
- Nếu hook thay token ít quyền bằng token admin, interaction `403` có thể trở thành `200`, khiến hợp đồng sai hoặc test thất bại không rõ nguyên nhân.
- Nếu token được thêm sau khi matcher request phía consumer đã kiểm tra, hai phía có thể đang dùng **hai request khác nhau** mà không có mô tả rõ trong quy trình.
- Request filter và annotation cụ thể thay đổi theo phiên bản Pact JVM/JUnit; chỉ dùng API có trong dependency thực của dự án.

Đối với ví dụ của bài này, ba token/điều kiện được khai báo trực tiếp trong interaction giúp minh họa hành vi rõ hơn. Khi yêu cầu token có chữ ký động, hãy tách chính sách injection theo loại interaction và quản lý test credential qua CI secrets hoặc test issuer.

## 18. Spring Cloud Contract và vấn đề bảo mật tương tự

Spring Cloud Contract sử dụng contract DSL, sinh provider tests và stubs cho consumer. Mặc dù không sử dụng chính `PactVerificationContext.verifyInteraction()`, các câu hỏi bảo mật vẫn tương tự:

- Provider-generated test chạy trên MockMvc hay HTTP thật?
- Spring Security filters có tham gia vào đường request không?
- Contract request có header xác thực và response status liên quan không?
- Stub của consumer có giúp kiểm tra client xử lý `401/403` hay chỉ đường đi `200`?
- Cơ chế identity giả có giữ chính sách authorization quan trọng không?

Một stub trả `200` không chứng minh provider thật đã vượt authentication. Tương tự, một provider test có filter bị tắt không chứng minh endpoint được bảo vệ. Dù dùng Pact JVM hay Spring Cloud Contract, **tính thực tế của đường request** quyết định phạm vi bằng chứng.

Nếu tổ chức dùng cả hai công cụ, hãy xác định nguồn hợp đồng có thẩm quyền ở từng ranh giới và tránh hai hệ thống contract có kỳ vọng auth mâu thuẫn.

## 19. Chẩn đoán các lỗi Spring Security trong Pact verification

| Triệu chứng | Nguyên nhân có thể | Hướng điều tra |
|---|---|---|
| `Expected 200, got 401` | Thiếu header, token invalid, decoder sai, endpoint đang cần auth | Xem request Pact, `Authorization`, decoder và security chain |
| `Expected 200, got 403` | Thiếu scope/role hoặc CSRF | Kiểm tra authorities, chain, method, CSRF |
| `Expected JSON, got HTML` | Form login/redirect, filter chain sai hoặc default error page | Kiểm tra status/Location/Content-Type và matcher |
| `Expected 401, got 200` | Endpoint bị `permitAll`, token được inject không mong muốn, filter bị tắt | Kiểm tra test security config và hook |
| `Expected 403, got 200` | Test principal bị cấp quá nhiều quyền hoặc rule sai | Kiểm tra `SCOPE_`/`ROLE_` và authorization matcher |
| `401` dù có `@WithMockUser` | Pact đang dùng HTTP target qua socket, không dùng MockMvc request context | Cung cấp credential qua HTTP hoặc đổi chiến lược test |
| `403` chỉ với POST | CSRF hoặc thiếu write permission | Phân biệt CSRF filter và authorization filter |
| `401` xuất hiện ngẫu nhiên | JWT hết hạn, test issuer không sẵn sàng, đồng hồ lệch | Cố định credential/clock hoặc dùng decoder test |
| `404` sau khi auth hợp lệ | Route hoặc provider state không đúng | Xác minh target URL, controller mapping, fixture/tenant |
| `500` sau khi có principal | Business logic, DB, principal cast hoặc mapper claim lỗi | Xem log ứng dụng; không quy hết cho Pact |
| Pact file bị lộ credential | Dùng token thật làm example | Thu hồi credential thật nếu lộ và chuyển sang token vô hại |
| CI pass nhưng production auth hỏng | Chỉ mock decoder hoặc bỏ qua gateway/issuer thực | Bổ sung integration/security test cho ranh giới chưa kiểm tra |

Đừng sửa matcher response từ `200` thành `401` chỉ vì test hiện đang thiếu credential. Thao tác đó biến một lỗi thiết lập kiểm thử thành “định nghĩa mới” sai về giao diện mà consumer thật cần.

### Cách phân tích một failure cụ thể

Giả sử log cho thấy:

~~~text
Pact interaction: an authorized inventory lookup
Expected status: 200
Actual status:   403
Request: GET /v1/inventory/SKU-42
Authorization: Bearer <redacted>
~~~

Một trình tự điều tra:

1. Xác minh ứng dụng test thực sự sử dụng `ApiSecurityConfig` với rule `SCOPE_inventory.read`.
2. Kiểm tra request example và decoder test có đưa `scope=inventory.read` vào `Jwt` không.
3. Kiểm tra authority converter thực sự sinh `SCOPE_inventory.read` hay prefix khác.
4. Với GET thông thường, xác minh không có filter custom hoặc rule tenant chặn.
5. Kiểm tra path có rơi đúng security chain và đúng Spring controller mapping không.
6. Chỉ sau khi xác nhận request qua authentication/authorization mới kiểm tra fixture và JSON.

Trong log hoặc báo cáo CI, **che bearer token**, kể cả token test nếu tổ chức có chính sách bảo vệ thông tin nhạy cảm; không cần in credential để chẩn đoán status.

## 20. Tích hợp Pact Broker và CI/CD an toàn

Khi consumer và provider có pipeline riêng, một luồng hợp lý:

~~~mermaid
flowchart TD
    A["Consumer Pact test với credential giả"] --> B["Sinh pact chứa tương tác 200/401/403 có ý nghĩa"]
    B --> C["Publish pact với consumer version/branch"]
    C --> D["Provider CI lấy pact liên quan"]
    D --> E["Chạy Spring Boot test + SecurityFilterChain"]
    E --> F["Nạp test JwtDecoder / identity test cô lập"]
    F --> G["Chuẩn bị provider state khi cần"]
    G --> H["verifyInteraction() qua HTTP target"]
    H --> I{"Status, headers, body khớp?"}
    I -->|Không| J["Điều tra auth/permission/CSRF/fixture/matcher"]
    I -->|Có| K["Publish verification gắn provider version"]
    K --> L["Đánh giá can-i-deploy và ghi nhận deploy"]
~~~

Những yêu cầu dành cho pipeline:

- Test credential chỉ có quyền trong môi trường test; không gọi hệ thống nhận dạng production.
- Cấu hình test decoder/issuer được đóng trong test source set hoặc test profile và không thể vô tình bật ở production.
- Không commit bí mật thật, private key, refresh token hay JWT production vào Pact file/Broker.
- Kết quả verification phải gắn với **đúng phiên bản provider** đang được kiểm tra.
- Broker phải có pact của các consumer/version liên quan nếu pipeline định dùng compatibility gate.
- Có security/integration tests khác cho chữ ký, issuer, audience, expiration, mTLS, gateway hoặc những ranh giới ngoài scope của Pact.
- Khi thay đổi Spring Security policy ảnh hưởng status hoặc header mà consumer dùng, chạy lại cả provider verification và các test bảo mật phù hợp.

Một verification pass với decoder giả **không chứng minh** production resource server kết nối đúng identity provider. Đây là lý do contract test là một tầng trong chiến lược kiểm thử, không phải chiếc ô thay thế mọi integration/security test.

## 21. Bài tập: bảo vệ ba nhánh bảo mật của inventory API

Giả sử `order-service` đọc tồn kho từ `inventory-service`. Spring Security yêu cầu `SCOPE_inventory.read` cho GET `/v1/inventory/{sku}`.

Thiết kế ba tình huống:

| Tình huống | Credential | Provider state | Expected response |
|---|---|---|---|
| Đọc tồn kho thành công | `pact-token-with-read-scope` | SKU-42 tồn tại và có quantity 5 | `200`, JSON tồn kho |
| Không đăng nhập/thiếu credential | Không có `Authorization` | Không cần phụ thuộc SKU nếu filter chặn trước controller | `401` |
| Có identity nhưng thiếu quyền | `pact-token-without-read-scope` | Không cần phụ thuộc SKU nếu filter chặn trước controller | `403` |

**Yêu cầu thực hành:**

1. Viết ba Pact consumer interactions và test gọi HTTP client thật, assert nhánh success/error mà consumer thực sự sử dụng.
2. Viết `SecurityFilterChain` yêu cầu authority `SCOPE_inventory.read` cho GET endpoint.
3. Tạo `@TestConfiguration` có `JwtDecoder` test chỉ chấp nhận hai chuỗi token giả và gán scope khác nhau.
4. Dùng `@SpringBootTest(RANDOM_PORT)`, `HttpTestTarget`, `@TestTemplate`, `PactVerificationInvocationContextProvider`, `@State` và `verifyInteraction()` để xác minh ba interaction.
5. Cố tình thay rule `hasAuthority("SCOPE_inventory.read")` thành `permitAll()` trong một nhánh thử nghiệm. Interaction nào đáng lẽ sẽ báo lỗi? Vì sao?
6. Thử `@WithMockUser` trên test dùng HTTP target nhưng bỏ `Authorization`. Vì sao không nên mong request server tự nhận principal đó?
7. Đổi interaction sang `POST` có session/cookie authentication và bật CSRF. Giải thích vì sao một `403` không nhất thiết do thiếu scope.
8. Chọn một phép kiểm thử bổ sung để xác nhận chữ ký JWT/issuer thật với khóa thử nghiệm cô lập, không sử dụng token production.
9. Trình bày pipeline publish pact/verification và lý do thông tin version/deployment cần đúng để dùng `can-i-deploy`.

### Một phương thức provider verification mẫu

~~~java
@TestTemplate
@ExtendWith(PactVerificationInvocationContextProvider.class)
void verifyPactInteraction(PactVerificationContext context) {
    context.verifyInteraction();
}
~~~

Để bài tập thành công, cần chứng minh **request Pact thật sự đi qua filter chain**, không chỉ chứng minh rằng JSON deserializer hoạt động hoặc Mock Server có thể trả `200`.

## 22. Checklist áp dụng vào dự án

- [ ] Đã xác định Pact mô tả API tại gateway hay HTTP endpoint trực tiếp của Spring provider.
- [ ] Consumer thật có gửi `Authorization` hoặc credential theo giao ước.
- [ ] Pact file không chứa token, password hoặc secret production.
- [ ] Provider verifier trỏ đến đúng Spring Boot test instance.
- [ ] Spring Security filter chain cần kiểm tra thực sự được kích hoạt trong test.
- [ ] Với HTTP target, không trông đợi `@WithMockUser` tự tạo header hay principal cho server thread.
- [ ] Nếu dùng decoder giả, nó chỉ được nạp trong test và không có đường vào production.
- [ ] Các token thử nghiệm đại diện được cho đủ quyền, thiếu quyền và không hợp lệ.
- [ ] Interaction `401`/`403` không bị request filter tự động gắn token đặc quyền làm sai ý định.
- [ ] Provider state chuẩn bị dữ liệu nghiệp vụ/tenant độc lập; không lẫn với việc cấp credential.
- [ ] `403` được phân loại theo authorization, CSRF hoặc filter tùy cấu hình.
- [ ] Không tắt toàn bộ security filters hoặc chuyển endpoint thành `permitAll` chỉ để test xanh.
- [ ] Matching rules bảo vệ status/header/body mà consumer thực sự phụ thuộc.
- [ ] Test bổ sung bảo vệ cryptographic JWT validation, gateway hoặc những ranh giới nằm ngoài Pact.
- [ ] CI chạy provider verification và publish kết quả gắn với provider version đúng.

## 23. Tổng kết

**Xác thực thử nghiệm trong Pact với Spring phải đủ thực tế để đi qua lớp bảo mật cần kiểm tra, nhưng đủ cô lập để không phụ thuộc identity provider và secrets production.** Với provider verification qua HTTP, request đi qua `SecurityFilterChain` trước controller; token thiếu hoặc sai thường dẫn đến `401`, token hợp lệ nhưng thiếu quyền thường dẫn đến `403`, còn request được cấp quyền mới đi vào logic nghiệp vụ.

Giữ nguyên chính sách authorization quan trọng, cung cấp identity test bằng một `JwtDecoder` chỉ có ở test hoặc hạ tầng xác thực thử nghiệm tương đương, và mô tả những trường hợp response mà consumer thật dùng. Pact JVM kiểm tra hợp đồng HTTP; Spring Security xử lý authentication/authorization; provider state chuẩn bị dữ liệu nghiệp vụ; Pact Broker cùng CI/CD theo dõi kết quả theo phiên bản. **Đừng đánh đổi bảo mật để lấy một bài contract test xanh**, và cũng đừng lầm tưởng một bộ lọc được mock trong test đã chứng minh toàn bộ cơ chế bảo mật production.
