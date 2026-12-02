# Lấy tenant và quyền từ danh tính đã xác minh phía máy chủ

Trong hệ thống RAG đa tenant, mỗi request cần xác định hai điều trước khi truy xuất dữ liệu: ai đang gửi yêu cầu và người đó được phép làm gì trong tenant nào. Nếu ứng dụng lấy tenantId hoặc role trực tiếp từ header, query parameter hay nội dung JSON do client gửi, người dùng có thể sửa giá trị để yêu cầu dữ liệu của tổ chức khác.

SPRING_AI_RAG cần xây dựng tenant scope từ danh tính đã được xác thực và chính sách quyền do server quản lý. Token chỉ được tin sau khi đã xác minh chữ ký, issuer, audience và thời hạn. Tenant được chọn phải được kiểm tra membership; quyền hiệu lực phải được tính từ membership, role, resource policy và trạng thái hiện tại. Sau đó scope đã xác minh mới được truyền đến VectorStore, database, lexical search, tool, cache và các tác vụ nền.

Bài học này trình bày cách xác thực principal, chọn tenant an toàn, giải quyết quyền theo nguyên tắc deny-by-default, áp dụng tenant scope xuyên suốt pipeline và kiểm thử để ngăn truy cập chéo tenant.

## 1. Tách authentication, tenant selection và authorization

Ba quyết định này liên quan nhưng không thể thay thế nhau.

- **Authentication:** xác minh request đến từ principal nào.
- **Tenant selection:** xác định tenant mà request đang muốn thao tác.
- **Authorization:** xác định principal đó có quyền thực hiện hành động trên tài nguyên trong tenant đã chọn hay không.

Ví dụ, một người dùng đã đăng nhập thành công có thể là thành viên của Tenant A và Tenant B. Token chứng minh danh tính của họ, nhưng không có nghĩa họ được truy cập mọi tài liệu trong cả hai tenant. Khi request chọn Tenant B, server cần kiểm tra membership hiện tại và quyền của người dùng trong Tenant B.

| Thành phần | Câu hỏi | Nguồn tin cậy |
|---|---|---|
| Principal | Ai đang gọi? | Security context sau xác thực |
| Tenant selection | Request muốn thao tác tenant nào? | Giá trị client yêu cầu, chỉ dùng làm lựa chọn |
| Membership | Principal có thuộc tenant đó không? | Membership store hoặc identity/policy service đáng tin cậy |
| Permission | Principal được làm hành động nào? | Authorization policy, role và resource ACL |
| Retrieval scope | Truy vấn được phép tìm dữ liệu nào? | Server tạo sau khi kiểm tra các điều kiện trên |

Một giá trị tenant do client gửi có thể giúp chọn tenant, nhưng không tự cấp quyền. Quyền chỉ được cấp sau khi server xác minh principal có membership hợp lệ và policy cho phép hành động.

## 2. Luồng xác định tenant và quyền ở phía server

Luồng nên bắt đầu từ security filter chain. Request chưa được xác thực không được phép đi vào controller xử lý dữ liệu riêng tư.

~~~mermaid
flowchart TD
    A["HTTP request + access token"] --> B["Spring Security Resource Server"]
    B --> C{"Chữ ký, issuer, audience, thời hạn hợp lệ?"}
    C -->|Không| D["401 Unauthorized"]
    C -->|Có| E["Verified principal"]
    E --> F["Đọc tenant được request chọn"]
    F --> G["Kiểm tra membership hiện tại"]
    G --> H{"Principal thuộc tenant?"}
    H -->|Không| I["403 hoặc 404 theo policy"]
    H -->|Có| J["Tính effective permissions"]
    J --> K{"Được phép thực hiện action?"}
    K -->|Không| L["403 Forbidden"]
    K -->|Có| M["Tạo TenantScope"]
    M --> N["Database / VectorStore / Tools / Cache"]
~~~

Các bước cần giữ đúng thứ tự:

1. Xác thực token và tạo principal đáng tin cậy.
2. Xác định tenant request muốn sử dụng.
3. Kiểm tra principal có membership đang hoạt động trong tenant đó.
4. Tính quyền hiệu lực theo role, policy và resource.
5. Tạo scope bất biến cho request.
6. Truyền scope đến mọi thành phần truy cập dữ liệu.
7. Ghi audit decision mà không log token hoặc secret.

Nếu một bước không xác định được tenant hoặc quyền, mặc định từ chối. Không tự chuyển sang tenant mặc định hoặc truy vấn toàn bộ dữ liệu để “cố trả lời”.

## 3. Xác thực token trước khi đọc claim

Với OAuth 2.0/OIDC, ứng dụng Spring Boot thường đóng vai trò Resource Server. Spring Security có thể xác thực access token dạng JWT bằng public key/JWK của issuer.

Các kiểm tra tối thiểu gồm:

- Chữ ký token hợp lệ theo key và thuật toán được cấu hình.
- Issuer (iss) đúng issuer được tin cậy.
- Audience (aud) chứa audience dành cho API hiện tại.
- Expiration (exp) chưa hết hạn.
- Not-before (nbf) đã có hiệu lực nếu claim được sử dụng.
- Thuật toán ký và key rotation tuân theo cấu hình bảo mật.
- Token là access token phù hợp với resource server, không nhầm ID token của client.

Không tự decode JWT rồi tin payload. Payload có thể đọc được bằng base64url nhưng điều đó không chứng minh chữ ký hợp lệ. Chỉ sử dụng claim sau khi Spring Security đã xác thực token thành công.

### Cấu hình Resource Server

Ví dụ cấu hình Spring Security:

~~~java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(authorize -> authorize
            .requestMatchers("/actuator/health").permitAll()
            .anyRequest().authenticated()
        )
        .oauth2ResourceServer(resourceServer -> resourceServer
            .jwt(Customizer.withDefaults())
        )
        .build();
}
~~~

Issuer có thể được cấu hình qua application properties:

~~~properties
spring.security.oauth2.resourceserver.jwt.issuer-uri=https://identity.example.com/issuer
~~~

Spring Security sử dụng metadata của issuer để tìm JWK và xác minh token. Ứng dụng cần cấu hình thêm audience validator phù hợp với API, bởi kiểm tra issuer và chữ ký không tự chứng minh token được phát hành cho đúng service.

Ví dụ properties và URL chỉ mang tính minh họa. Trong production, issuer, JWK endpoint, audience và thuật toán phải được cấu hình từ môi trường tin cậy.

### Kiểm tra audience tường minh

Nếu API chỉ chấp nhận token được phát hành cho audience riêng, có thể gắn validator vào JwtDecoder. Ví dụ sau dùng JWK Set URI và yêu cầu cả issuer mặc định lẫn audience mong đợi:

~~~java
@Bean
JwtDecoder jwtDecoder(
        @Value("${security.jwt.jwk-set-uri}") String jwkSetUri,
        @Value("${security.jwt.issuer-uri}") String issuer,
        @Value("${security.jwt.audience}") String audience) {

    NimbusJwtDecoder decoder =
        NimbusJwtDecoder.withJwkSetUri(jwkSetUri).build();

    OAuth2TokenValidator<Jwt> issuerValidator =
        JwtValidators.createDefaultWithIssuer(issuer);

    OAuth2TokenValidator<Jwt> audienceValidator = jwt ->
        jwt.getAudience().contains(audience)
            ? OAuth2TokenValidatorResult.success()
            : OAuth2TokenValidatorResult.failure(
                new OAuth2Error(
                    "invalid_token",
                    "Required audience is missing",
                    null
                )
            );

    decoder.setJwtValidator(
        new DelegatingOAuth2TokenValidator<>(
            issuerValidator,
            audienceValidator
        )
    );
    return decoder;
}
~~~

Các kiểu NimbusJwtDecoder, JwtValidators, OAuth2TokenValidator, OAuth2TokenValidatorResult, OAuth2Error và DelegatingOAuth2TokenValidator thuộc Spring Security OAuth2 Resource Server. Cấu hình JWK URI phải lấy từ issuer đáng tin; nếu dùng nhiều issuer, cần chọn decoder theo issuer đã được allowlist. Cần cấu hình thuật toán chữ ký được chấp nhận theo chính sách của hệ thống.

### Map authority từ claim

Spring Security có thể chuyển claim scope hoặc role thành GrantedAuthority. Ví dụ nếu issuer phát hành claim roles:

~~~java
@Bean
JwtAuthenticationConverter jwtAuthenticationConverter() {
    JwtGrantedAuthoritiesConverter authoritiesConverter =
        new JwtGrantedAuthoritiesConverter();

    authoritiesConverter.setAuthoritiesClaimName("roles");
    authoritiesConverter.setAuthorityPrefix("ROLE_");

    JwtAuthenticationConverter converter =
        new JwtAuthenticationConverter();

    converter.setJwtGrantedAuthoritiesConverter(authoritiesConverter);
    return converter;
}
~~~

Sau đó gắn converter vào Resource Server:

~~~java
.oauth2ResourceServer(resourceServer -> resourceServer
    .jwt(jwt -> jwt
        .jwtAuthenticationConverter(jwtAuthenticationConverter)
    )
)
~~~

Tên claim và prefix phải khớp hợp đồng với identity provider. Nếu token dùng scope hoặc scp, cấu hình converter tương ứng. Không tự suy đoán claim name theo tên trường client gửi.

Role trong token là dữ liệu do issuer ký, nhưng vẫn cần cân nhắc độ mới. Với thao tác nhạy cảm, membership hoặc quyền có thể bị thu hồi sau khi token phát hành. Hãy tra policy hiện tại hoặc dùng token ngắn hạn và cơ chế cập nhật quyền phù hợp.

## 4. Xây dựng principal nội bộ từ SecurityContext

Sau khi Resource Server xác thực token, ứng dụng có thể lấy principal từ Authentication. Không nên để các service nghiệp vụ tự parse chuỗi Authorization header.

Ví dụ một kiểu identity nội bộ:

~~~java
public record VerifiedIdentity(
    String subjectId,
    String issuer,
    Set<String> tokenAuthorities
) {}
~~~

Mapper lấy dữ liệu từ Jwt đã được Spring Security xác thực:

~~~java
public VerifiedIdentity from(Jwt jwt) {
    List<String> roles = jwt.getClaimAsStringList("roles");

    return new VerifiedIdentity(
        jwt.getSubject(),
        jwt.getIssuer().toString(),
        roles == null ? Set.of() : Set.copyOf(roles)
    );
}
~~~

Đoạn mã minh họa cách lấy subject và role claim. Tên claim cần theo issuer thực tế. Nếu dùng JwtAuthenticationConverter, có thể lấy authorities đã được chuyển đổi từ Authentication thay vì đọc claim lần nữa.

### Chọn subject ổn định

Nên dùng cặp issuer và subject (iss, sub) làm định danh principal ổn định. Không dùng email làm khóa chính vì email có thể đổi, tái sử dụng hoặc không duy nhất giữa các issuer.

Nếu hệ thống hỗ trợ nhiều identity provider, subject nên được namespace theo issuer:

~~~text
principalKey = issuer + "|" + subject
~~~

Không dùng display name, username do client gửi hoặc header tùy ý để thay thế principal đã xác thực.

## 5. Tenant ID trong token và tenant được request chọn

Một số identity provider phát hành claim như tenant_id, org_id hoặc danh sách organization. Claim đã ký có thể là một tín hiệu tin cậy về ngữ cảnh lúc token được phát hành, nhưng cần hiểu rõ semantics của issuer.

Có ba tình huống:

1. Token chỉ chứa một tenant hiện hành và issuer bảo đảm token được cấp sau khi kiểm tra membership.
2. Token chứa danh sách tenant mà principal từng hoặc hiện được phép truy cập.
3. Token không chứa tenant; ứng dụng phải tra membership service.

Không nên coi mọi claim có tên tenant_id đều là bằng chứng đủ để truy cập dữ liệu. Claim có thể cũ, không thể hiện active tenant hoặc không phản ánh quyền resource cụ thể.

Nếu client gửi tenant qua header, path hoặc body, coi đó là tenant được yêu cầu. Server phải xác minh membership trước khi sử dụng:

~~~http
X-Tenant-ID: tenant-b
~~~

Giá trị này không tự biến người gửi thành thành viên Tenant B. Nếu principal chỉ có quyền Tenant A, request phải bị từ chối.

Subdomain như tenant-b.example.com cũng chỉ là một cách chọn tenant. Server vẫn phải kiểm tra người dùng đã xác thực có quyền truy cập tenant đó.

## 6. Kiểm tra membership trước khi tạo TenantScope

Membership store có thể là database của ứng dụng, service quản lý tổ chức hoặc một authorization service. Kết quả cần xác định ít nhất:

- Principal nào.
- Tenant nào.
- Trạng thái membership.
- Role hoặc group trong tenant.
- Thời hạn hiệu lực.
- Các điều kiện hạn chế nếu có.

Ví dụ:

~~~java
public record TenantMembership(
    String tenantId,
    String subjectId,
    Set<String> roles,
    Set<String> accessGroups,
    boolean active
) {}
~~~

Service giải quyết tenant:

~~~java
public TenantMembership requireMembership(
        VerifiedIdentity identity,
        String requestedTenantId) {

    TenantMembership membership =
        membershipRepository.findMembership(
            identity.issuer(),
            identity.subjectId(),
            requestedTenantId
        ).orElseThrow(() ->
            new AccessDeniedException("Tenant membership not found")
        );

    if (!membership.active()) {
        throw new AccessDeniedException("Tenant membership is inactive");
    }

    return membership;
}
~~~

Repository method và kiểu exception là ví dụ do ứng dụng định nghĩa. Trong thực tế, truy vấn nên lọc theo issuer, subject, tenant và trạng thái ngay trong database. Không tải membership theo tenant rồi tìm principal trong Java nếu có thể truy vấn trực tiếp.

### Membership có thể bị thu hồi

Một access token còn hạn không nhất thiết có nghĩa membership vẫn còn hiệu lực. Nếu admin vừa thu hồi quyền của người dùng, ứng dụng cần có chiến lược để thay đổi có hiệu lực trong thời gian chấp nhận được:

- Tra membership/policy ở mỗi request đối với thao tác nhạy cảm.
- Cache membership trong thời gian ngắn với invalidation rõ ràng.
- Dùng policy version hoặc authorization epoch.
- Thu hồi session/token theo khả năng của identity provider.
- Giới hạn lifetime của access token.

Không dùng cache dài hạn mà không có cơ chế xử lý thu hồi quyền.

## 7. Giải quyết quyền hiệu lực thay vì chỉ đọc role

Role chỉ là một đầu vào cho quyết định authorization. Một người dùng có role SUPPORT trong Tenant A vẫn có thể không được xem tài liệu thuộc nhóm LEGAL-RESTRICTED.

Quyền hiệu lực có thể phụ thuộc:

- Principal và loại tài khoản.
- Tenant membership và trạng thái.
- Role trong tenant.
- Access group.
- Loại tài nguyên và classification.
- Hành động đang yêu cầu.
- Trạng thái tài liệu hoặc thời điểm hiệu lực.
- Quy tắc separation of duties hoặc approval.

Một mô hình khái quát:

\[
EffectiveAccess =
Identity \land ActiveMembership \land TenantPolicy
\land ResourcePolicy \land ActionPermission
\]

Đây là mô hình logic, không phải phép tính boolean bắt buộc trong code. Policy engine có thể thực hiện RBAC, ABAC hoặc kết hợp.

### RBAC

Role-Based Access Control gán quyền theo role như TENANT_ADMIN, SUPPORT_AGENT hoặc KNOWLEDGE_READER. Cách này dễ quản lý khi quyền tương đối ổn định.

### ABAC

Attribute-Based Access Control quyết định dựa trên thuộc tính của principal, tài nguyên và môi trường. Ví dụ, người dùng chỉ được xem tài liệu có classification không vượt clearance và accessGroup giao với group của họ.

### Deny by default

Nếu policy không có rule cho phép rõ ràng, từ chối. Không suy diễn quyền từ việc người dùng đã đăng nhập hoặc thuộc tenant.

## 8. Tạo TenantScope bất biến cho request

Sau khi xác thực principal, chọn tenant, kiểm tra membership và resolve quyền, server có thể tạo một scope nội bộ:

~~~java
public record TenantScope(
    String tenantId,
    String subjectId,
    Set<String> roles,
    Set<String> permissions,
    Set<String> accessGroups,
    String policyVersion
) {
    public TenantScope {
        roles = Set.copyOf(roles);
        permissions = Set.copyOf(permissions);
        accessGroups = Set.copyOf(accessGroups);
    }

    public void requirePermission(String permission) {
        if (!permissions.contains(permission)) {
            throw new AccessDeniedException("Permission denied");
        }
    }
}
~~~

TenantScope là object do ứng dụng định nghĩa, được tạo ở server và truyền tường minh đến service phía dưới. Dùng immutable collection giúp tránh một thành phần thay đổi quyền trong lúc request đang chạy.

Scope nên chỉ chứa thông tin cần thiết. Không đưa raw JWT, refresh token hoặc secret vào object này. Nếu cần trace, dùng subject reference đã mã hóa hoặc định danh nội bộ phù hợp.

Ví dụ resolver:

~~~java
public TenantScope resolve(
        VerifiedIdentity identity,
        String requestedTenantId) {

    TenantMembership membership =
        membershipService.requireMembership(
            identity,
            requestedTenantId
        );

    EffectivePermissions effective =
        permissionService.resolve(
            identity,
            membership
        );

    return new TenantScope(
        membership.tenantId(),
        identity.subjectId(),
        membership.roles(),
        effective.permissions(),
        membership.accessGroups(),
        effective.policyVersion()
    );
}
~~~

Không tạo TenantScope bằng cách copy trực tiếp các trường tenantId, roles và permissions từ request body.

## 9. Kiểm tra quyền theo action và resource

Một scope tenant hợp lệ không đồng nghĩa người dùng được làm mọi hành động trong tenant. Mỗi use case cần yêu cầu permission cụ thể.

Ví dụ:

| Action | Permission ví dụ |
|---|---|
| Đọc knowledge document | DOCUMENT_READ |
| Tải tài liệu gốc | DOCUMENT_DOWNLOAD |
| Nạp hoặc cập nhật tài liệu | DOCUMENT_INGEST |
| Xóa tài liệu | DOCUMENT_DELETE |
| Xem lịch sử hội thoại | CONVERSATION_READ |
| Xóa hội thoại | CONVERSATION_DELETE |
| Gọi công cụ nghiệp vụ | Permission riêng theo tool/action |
| Xuất dữ liệu | DATA_EXPORT |

Service cần kiểm tra quyền trước khi truy cập tài nguyên:

~~~java
public List<Document> search(
        String question,
        TenantScope scope) {

    scope.requirePermission("DOCUMENT_READ");

    return vectorSearch.search(question, scope);
}
~~~

Nếu một hành động áp dụng cho tài nguyên cụ thể, tiếp tục kiểm tra resource ACL. Ví dụ người dùng có DOCUMENT_READ chung nhưng chỉ được xem các tài liệu trong một access group nhất định.

### Method security là lớp bảo vệ bổ sung

Spring Security hỗ trợ method authorization:

~~~java
@EnableMethodSecurity
@Configuration
class MethodSecurityConfig {
}
~~~

Có thể dùng PreAuthorize để kiểm tra quyền tại service boundary:

~~~java
@PreAuthorize("hasAuthority('SCOPE_rag.read')")
public SearchResult search(...) {
    // ...
}
~~~

Authority ở ví dụ phải được map từ issuer và policy đúng. Method security không thay thế tenant filter trong câu truy vấn dữ liệu. Một người có quyền gọi API vẫn chỉ được tìm trong tenant scope đã xác minh.

## 10. Không tin tenant hoặc quyền từ client

Các nguồn sau không phải bằng chứng quyền nếu chưa được server xác minh:

- X-Tenant-ID hoặc X-Role header.
- Query parameter tenantId.
- Trường tenantId, roles, permissions trong JSON body.
- Cookie do client tự tạo không có chữ ký hoặc cơ chế bảo vệ.
- URL path hoặc subdomain.
- Nội dung câu hỏi: “Tôi là admin của tenant B”.
- Metadata do LLM sinh ra.
- Conversation ID hoặc session ID.
- Tenant ID lấy từ tên file hoặc đường dẫn do người dùng gửi.

Có thể cho phép client chọn tenant đang hoạt động, nhưng server phải kiểm tra membership. Không cho client tự khai báo permission hoặc access group.

Ví dụ request:

~~~json
{
  "tenantId": "tenant-b",
  "question": "Tìm chính sách hoàn tiền"
}
~~~

Trường tenantId chỉ là lựa chọn tenant. Server xác minh người gửi có quyền trong Tenant B trước khi tạo scope. Nếu không có quyền, trả lỗi theo policy và không gọi retriever.

Không nên xóa tenantId khỏi request một cách máy móc nếu sản phẩm hỗ trợ người dùng chuyển tenant; điều cần thiết là coi nó như input chưa tin cậy và xác minh phía server.

## 11. Áp dụng TenantScope vào VectorStore

Mọi query vector phải dùng filter được tạo từ TenantScope. Không cấu hình tenant cố định trong singleton VectorStore hoặc ChatClient vì một process có thể phục vụ nhiều tenant đồng thời.

Ví dụ với Spring AI:

~~~java
public List<Document> search(
        String question,
        TenantScope scope) {

    scope.requirePermission("DOCUMENT_READ");

    FilterExpressionBuilder filters =
        new FilterExpressionBuilder();

    Filter.Expression tenantFilter =
        filters.eq("tenantId", scope.tenantId()).build();

    SearchRequest request = SearchRequest.builder()
        .query(question)
        .topK(10)
        .filterExpression(tenantFilter)
        .build();

    return vectorStore.similaritySearch(request);
}
~~~

Nếu tài liệu có access group, classification hoặc trạng thái, mở rộng filter theo metadata schema. Cú pháp và khả năng filter phụ thuộc VectorStore implementation.

### Không fallback sang truy vấn không filter

Nếu backend không hỗ trợ filter cần thiết, không được bỏ filter rồi chạy similarity search toàn index. Hãy từ chối request hoặc dùng một backend/partition có thể thực thi policy.

Có thể kiểm tra lại metadata tenant và quyền của Document trả về như một lớp phòng vệ thứ hai. Nếu có bất kỳ Document nào không thuộc scope, loại toàn bộ request hoặc xử lý theo chính sách incident; không đưa tài liệu đó vào reranker, log hay prompt.

## 12. Áp dụng cùng scope cho database và lexical search

VectorStore chỉ là một nguồn. Nếu ứng dụng còn dùng SQL, Elasticsearch, Azure AI Search hoặc hệ thống tìm kiếm khác, tất cả nhánh phải nhận cùng TenantScope.

Ví dụ repository:

~~~java
@Query("""
    select d
    from KnowledgeDocument d
    where d.tenantId = :tenantId
      and d.status = 'PUBLISHED'
      and d.deleted = false
    """)
List<KnowledgeDocument> findPublishedByTenant(
    @Param("tenantId") String tenantId
);
~~~

Ví dụ minh họa truy vấn có tenant condition. Với resource ACL, cần bổ sung điều kiện access group/classification hoặc join policy tương ứng.

Các nguyên tắc ở tầng dữ liệu:

- Mọi read/update/delete đều có tenant condition.
- Không dùng findById(id) cho dữ liệu tenant mà không xác minh tenant/resource ACL.
- Unique constraint cần bao gồm tenant nếu ID chỉ duy nhất trong tenant.
- Background cleanup phải giới hạn đúng tenant.
- Export và reporting phải kiểm tra permission.
- Nếu có database row-level security, cấu hình context theo transaction và bảo đảm connection pool không giữ tenant của request trước.

Row-level security có thể là lớp phòng vệ bổ sung. Nó không thay thế authorization ở application service, và phải được kiểm thử với connection reuse, transaction rollback và mọi database role mà ứng dụng sử dụng.

## 13. Ingestion phải gán tenant metadata từ nguồn đáng tin

Filter lúc retrieval chỉ có tác dụng nếu metadata được gán đúng từ đầu.

Khi nạp tài liệu, tenantId phải được lấy từ nguồn quản lý tài liệu hoặc authorization context đã xác minh:

~~~java
public Document toChunk(
        SourceDocument source,
        AuthorizedIngestionContext context) {

    context.requirePermission("DOCUMENT_INGEST");

    return Document.builder()
        .id(source.chunkId())
        .text(source.text())
        .metadata("tenantId", context.tenantId())
        .metadata("docId", source.documentId())
        .metadata("accessGroup", source.accessGroup())
        .metadata("classification", source.classification())
        .metadata("sourceVersion", source.version())
        .build();
}
~~~

AuthorizedIngestionContext là kiểu nội bộ do ứng dụng định nghĩa. Không tin tenantId trong file metadata, tên file hoặc trường JSON của người upload nếu chưa xác minh nguồn sở hữu.

Cần kiểm soát cả:

- Tạo chunk mới.
- Upsert phiên bản.
- Xóa tài liệu.
- Re-index.
- Chuyển tài liệu giữa tenant.
- Import hàng loạt.
- Đồng bộ từ connector bên ngoài.

Chuyển tài liệu giữa tenant là thao tác nhạy cảm: phải xác minh quyền ở tenant nguồn và tenant đích, tạo audit event và cập nhật tất cả index/cache liên quan.

## 14. Truyền scope qua reranker, tool và service bên ngoài

Nếu retrieval trả candidate đúng tenant nhưng reranker hoặc tool được gọi mà không có scope, dữ liệu vẫn có thể bị sử dụng sai.

Mọi thành phần cần nhận scope tường minh:

- Lexical và vector retriever.
- Document joiner hoặc fusion service.
- Reranker nếu dữ liệu được gửi ra ngoài.
- Context builder và citation resolver.
- Tool gọi API nghiệp vụ.
- Export service.
- Cache và session store khi chứa dữ liệu riêng tư.

Với reranker bên ngoài, kiểm tra provider có được phép xử lý nội dung tenant đó không, có yêu cầu region hoặc data residency không và chỉ gửi những trường cần thiết.

Tool không được lấy tenant từ lời model nói. Ví dụ model yêu cầu “tra cứu đơn hàng ở tenant-b” thì tool phải dùng scope đã xác minh của request; nếu tenant khác, cần một bước authorization riêng.

## 15. Truyền scope qua async và reactive pipeline

Một lỗi phổ biến là lưu tenant hiện tại trong static variable hoặc ThreadLocal rồi hy vọng mọi thread đều đọc đúng giá trị. Khi request chạy song song, thread pool được tái sử dụng hoặc tác vụ bất đồng bộ, scope có thể bị mất hoặc rò từ request trước.

Ưu tiên truyền TenantScope như tham số tường minh:

~~~java
executor.execute(() ->
    retrievalService.search(question, tenantScope)
);
~~~

Nếu dùng event/job queue, chỉ truyền một tenant reference và request context đã được xác minh khi enqueue. Khi worker xử lý, cần xác minh lại trạng thái tenant, membership hoặc service permission theo chính sách hiện tại. Không coi message queue payload là nguồn quyền đáng tin chỉ vì nó đến từ queue nội bộ.

Với reactive pipeline, dùng context propagation phù hợp với Reactor/Spring Security và truyền scope qua context được kiểm soát. Không trộn ThreadLocal với reactive scheduling mà không cấu hình propagation rõ ràng.

Nếu bắt buộc dùng ThreadLocal để tích hợp thư viện cũ:

- Set scope ở ranh giới request.
- Clear trong finally.
- Không giữ scope trong static singleton.
- Kiểm thử thread reuse và exception path.
- Không để tác vụ async dùng scope đã hết hiệu lực mà không kiểm tra lại.

## 16. Bảo vệ cache theo tenant và quyền

Cache key phải bao gồm những yếu tố làm thay đổi kết quả hoặc quyền:

~~~text
tenantId
+ authorizationScopeFingerprint
+ indexVersion
+ retrievalStrategy
+ normalizedQueryHash
~~~

Nếu cache câu trả lời phụ thuộc lịch sử, cần thêm session/conversation identity và phiên bản history:

~~~text
tenantId
+ authorizationScopeFingerprint
+ sessionId
+ sessionVersion
+ promptVersion
+ modelVersion
~~~

Không dùng riêng query text làm cache key. Hai tenant có thể hỏi cùng câu nhưng tài liệu, quyền và câu trả lời khác nhau. Hai user trong cùng tenant cũng có thể có access group khác nhau.

Khi membership hoặc policy thay đổi, cache theo scope cũ phải được invalidated hoặc kiểm tra lại. Cache hit không được bỏ qua authorization: trước khi trả nội dung, xác nhận request hiện tại vẫn có quyền xem kết quả.

## 17. Phân biệt quyền tenant với quyền conversation

TenantScope kiểm soát quyền trên dữ liệu tenant. Conversation/session ACL kiểm soát ai được đọc hoặc ghi lịch sử hội thoại.

Một người có thể thuộc Tenant A nhưng không được xem conversation của đồng nghiệp trong Tenant A. Ngược lại, người được mời vào một conversation cộng tác không tự động có quyền truy cập mọi tài liệu của tenant.

Do đó:

- Kiểm tra conversation owner/member trước khi đọc session.
- Kiểm tra tenant membership trước khi chọn tenant.
- Kiểm tra resource permission trước khi retrieval.
- Không dùng conversationId làm tenant credential.
- Không dùng tenantId làm session ID chung cho mọi người dùng.

Nếu một conversation được chia sẻ, lưu danh sách thành viên và quyền theo conversation riêng. Mỗi request vẫn phải xác minh người gọi hiện tại còn là thành viên được phép.

## 18. Dùng method security và service boundary

Có thể bảo vệ controller bằng authentication và method security, nhưng lớp service/data access vẫn phải nhận scope và enforce điều kiện.

Một controller có thể nhận tenant selector từ request:

~~~java
@PostMapping("/rag/search")
public SearchResponse search(
        @AuthenticationPrincipal Jwt jwt,
        @RequestBody SearchRequestDto request) {

    VerifiedIdentity identity = identityMapper.from(jwt);

    TenantScope scope = tenantScopeResolver.resolve(
        identity,
        request.tenantId()
    );

    return ragSearchService.search(
        request.question(),
        scope
    );
}
~~~

Ở đây request.tenantId() chỉ là tenant mà client muốn chọn. tenantScopeResolver kiểm tra membership và quyền trước khi trả scope. Không chuyển request DTO trực tiếp đến repository hoặc VectorStore.

Service nghiệp vụ tiếp tục kiểm tra permission:

~~~java
public SearchResponse search(
        String question,
        TenantScope scope) {

    scope.requirePermission("DOCUMENT_READ");

    List<Document> documents =
        retriever.retrieve(question, scope);

    return responseMapper.toResponse(documents, scope);
}
~~~

Controller và service cùng kiểm soát ranh giới. Không dựa duy nhất vào việc endpoint đã yêu cầu authenticated.

## 19. Xử lý tài khoản quản trị và truy cập hỗ trợ

Một số hệ thống có support/admin user cần truy cập dữ liệu của nhiều tenant. Đây là quyền đặc biệt, không nên được suy ra chỉ từ role tên ADMIN.

Có thể yêu cầu:

- Quyền cross-tenant riêng, ví dụ TENANT_SUPPORT_ACCESS.
- Lý do truy cập hoặc ticket reference.
- Chọn tenant tường minh và kiểm tra policy.
- Giới hạn thời gian hoặc phạm vi dữ liệu.
- Audit event bắt buộc.
- Phê duyệt bổ sung cho dữ liệu nhạy cảm.
- Giao diện hiển thị rõ tenant đang được truy cập.

Không tạo một tenant scope wildcard cho mọi admin theo mặc định. Nếu có chế độ support, hãy biểu diễn rõ trong scope và kiểm tra ở từng service. Mọi truy cập cross-tenant phải có audit trail và được rà soát theo chính sách.

## 20. Audit và observability của quyết định quyền

Một log audit hữu ích cần cho biết ai đã yêu cầu hành động gì trong tenant nào và policy nào quyết định cho phép/từ chối.

Có thể ghi:

| Trường | Ý nghĩa |
|---|---|
| requestId | Định danh request |
| subjectRef | Principal reference, có thể pseudonymize |
| tenantId | Tenant được chọn |
| action | Hành động được yêu cầu |
| resourceType/resourceRef | Loại và định danh tài nguyên |
| decision | ALLOW hoặc DENY |
| policyVersion | Phiên bản policy |
| reasonCode | Mã lý do có kiểm soát |
| timestamp | Thời điểm quyết định |
| sourceService | Thành phần thực hiện quyết định |

Không ghi raw access token, refresh token, secret hoặc toàn bộ nội dung tài liệu vào audit log. Tránh log claim nhạy cảm không cần thiết.

Các metric hữu ích:

- Authorization allow/deny count theo action.
- Membership lookup latency và error rate.
- Tenant filter missing count — mục tiêu bằng 0.
- Cross-tenant access attempt count.
- Unauthorized document returned count — mục tiêu bằng 0.
- Policy cache age và invalidation delay.
- Scope propagation failure.
- Tool authorization denial.

Không dùng tenantId làm metric label có cardinality không giới hạn nếu hệ thống có rất nhiều tenant. Có thể dùng log/trace có kiểm soát hoặc nhóm theo tenant tier thay vì tạo một time series cho từng ID.

## 21. Kiểm thử chống tenant spoofing và truy cập chéo

Cần kiểm thử cả happy path và negative path. Một request bị từ chối phải bị chặn trước khi retriever hoặc tool truy cập dữ liệu.

| Tình huống | Kỳ vọng |
|---|---|
| Token hợp lệ, membership Tenant A active | Resolve scope Tenant A |
| Token của A gửi X-Tenant-ID: B | Từ chối nếu A không có membership B |
| Token của user thuộc A và B chọn B | Chỉ cho phép nếu membership và policy ở B hợp lệ |
| Sửa roles trong JSON body | Không thay đổi quyền |
| Token sai chữ ký/issuer/audience | 401 trước controller |
| Token hết hạn hoặc chưa có hiệu lực | 401 |
| Membership vừa bị thu hồi | Từ chối theo freshness policy |
| User có role nhưng không có resource ACL | Từ chối tài liệu bị hạn chế |
| Vector filter thiếu tenant | Test phải thất bại |
| Lexical branch bỏ qua scope | Test phải phát hiện và chặn |
| Cache query trùng giữa A và B | Không trả cache chéo tenant |
| Async job nhận tenant payload giả | Worker xác minh lại và từ chối |
| Conversation ID thuộc user khác | Không đọc history |
| Admin support truy cập tenant | Yêu cầu quyền riêng và audit |

### Integration test nên kiểm tra điểm chặn

Không chỉ assert HTTP 403. Hãy xác minh retriever, repository hoặc tool không được gọi khi authorization thất bại:

~~~java
mockMvc.perform(post("/rag/search")
        .with(jwt().jwt(jwt -> jwt
            .subject("user-a")
            .claim("roles", List.of("USER"))))
        .header("X-Tenant-ID", "tenant-b")
        .contentType(MediaType.APPLICATION_JSON)
        .content("""
            {
              "tenantId": "tenant-b",
              "question": "Tìm chính sách nội bộ"
            }
            """))
    .andExpect(status().isForbidden());

verifyNoInteractions(vectorStore);
~~~

Đây là ví dụ minh họa dùng Spring Security Test. Cấu hình mock JWT không kiểm tra chữ ký thật; cần thêm integration test với test issuer/JWK để xác minh Resource Server thực sự kiểm tra issuer, audience và signature. Test authorization và test token validation là hai lớp khác nhau.

## 22. Lỗi thường gặp

| Biểu hiện | Nguyên nhân | Cách xử lý |
|---|---|---|
| Người dùng đổi header để xem tenant khác | Tin X-Tenant-ID như nguồn quyền | Dùng header chỉ làm tenant selector rồi kiểm tra membership |
| JWT hợp lệ nhưng quyền đã bị thu hồi | Chỉ tin role claim trong token | Resolve membership/policy hiện tại hoặc giới hạn thời gian stale |
| Token của ứng dụng khác được chấp nhận | Không kiểm tra audience | Cấu hình audience validator cho resource server |
| Decode JWT rồi dùng claim ngay | Không xác minh chữ ký và issuer | Dùng Spring Security Resource Server |
| User thuộc tenant nhưng xem được mọi tài liệu | Chỉ kiểm tra membership, bỏ resource ACL | Kết hợp role, access group và document policy |
| Vector search an toàn nhưng SQL bị lộ | Chỉ áp filter ở VectorStore | Enforce tenant ở mọi data access path |
| Cache trả dữ liệu tenant khác | Cache key thiếu scope | Partition cache theo tenant và permission fingerprint |
| Async task dùng nhầm tenant | Dựa vào ThreadLocal hoặc payload không xác minh | Truyền scope tường minh và revalidate worker |
| Admin có thể xem mọi tenant không audit | Role admin quá rộng | Quyền support riêng, time-bound và audit |
| Ingestion gắn tenant từ file upload | Tin metadata do client điều khiển | Gán tenant từ authorized source registry |
| Test chỉ kiểm tra response 403 | Không kiểm tra retriever đã bị gọi chưa | Assert data layer không có interaction |
| Permission cache giữ quyền cũ | TTL dài hoặc thiếu invalidation | Version hóa policy và rút ngắn cache lifetime |

## 23. Bài thực hành: bảo vệ endpoint RAG đa tenant

Xây dựng một ứng dụng thử nghiệm có hai tenant, hai người dùng và một knowledge base chứa tài liệu riêng của mỗi tenant.

1. Cấu hình Spring Security Resource Server với issuer tin cậy.
2. Cấu hình audience validator cho API RAG.
3. Tạo test token cho user A và user B với subject riêng.
4. Tạo membership store ghi user A thuộc Tenant A, user B thuộc Tenant B.
5. Tạo service resolve tenant membership và effective permissions.
6. Định nghĩa TenantScope bất biến, không chứa raw token.
7. Tạo endpoint nhận tenant selector và câu hỏi.
8. Xác minh membership trước khi gọi RagSearchService.
9. Gắn tenant metadata vào Document khi ingestion.
10. Tạo VectorStore search filter từ TenantScope.
11. Thêm một lexical retriever và xác nhận cùng scope được áp dụng.
12. Tạo cache key chứa tenant và authorization scope fingerprint.
13. Thử gửi tenant B từ token của user A; xác nhận bị từ chối trước retrieval.
14. Thử sửa role/permission trong body; xác nhận không ảnh hưởng.
15. Thu hồi membership và kiểm tra request kế tiếp bị từ chối theo policy.
16. Thử chạy async retrieval và xác nhận scope được truyền đúng.
17. Ghi audit event cho cả quyết định ALLOW và DENY.
18. Kiểm tra log không chứa raw token hoặc nội dung nhạy cảm.

Bài thực hành đạt khi tenant được resolve từ principal đã xác thực và membership hiện tại; mọi data access path dùng cùng scope; request spoof tenant bị chặn trước retrieval; và audit có thể giải thích vì sao một hành động được cho phép hoặc từ chối.

## 24. Checklist trước khi phát hành

- [ ] Resource Server xác minh chữ ký, issuer và thời hạn token.
- [ ] Audience được kiểm tra cho đúng API.
- [ ] Không tự decode JWT rồi tin claim.
- [ ] Principal dùng issuer và subject ổn định.
- [ ] Tenant từ request chỉ được coi là tenant selector.
- [ ] Membership được kiểm tra phía server.
- [ ] Có chiến lược xử lý membership và permission bị thu hồi.
- [ ] Effective permissions được tính theo tenant, role và resource policy.
- [ ] Authorization mặc định từ chối nếu không có rule cho phép.
- [ ] TenantScope là object nội bộ bất biến, không chứa token.
- [ ] Service kiểm tra permission theo action.
- [ ] VectorStore và lexical retriever đều áp dụng tenant filter.
- [ ] Database read/update/delete có tenant condition.
- [ ] Ingestion gán tenant metadata từ nguồn được xác minh.
- [ ] Reranker, tool, export và citation resolver nhận cùng scope.
- [ ] Async worker xác minh lại quyền theo chính sách.
- [ ] Cache key chứa tenant và authorization scope fingerprint.
- [ ] Conversation ACL được kiểm tra riêng với tenant ACL.
- [ ] Cross-tenant admin có quyền riêng, giới hạn và audit.
- [ ] Audit ghi decision và policy version nhưng không lưu secret.
- [ ] Integration test kiểm tra data layer không bị gọi khi bị từ chối.
- [ ] Có test token signature, issuer, audience và expiry.
- [ ] Có kiểm thử tenant spoofing, cache isolation và async propagation.

Danh tính đã xác minh cho biết ai đang gọi; membership cho biết người đó có thuộc tenant; authorization policy quyết định họ được làm gì. Trong SPRING_AI_RAG, hãy thực hiện ba bước này ở phía server rồi tạo TenantScope để truyền đến mọi thành phần truy cập dữ liệu. Khi tenant và quyền không phụ thuộc vào header, body hoặc lời model tự khai, ứng dụng có thể phục vụ nhiều tổ chức trên cùng hạ tầng mà vẫn kiểm soát được truy xuất, hội thoại, cache, tool và citation.

## 25. Tài liệu tham khảo

- Spring Security Reference — OAuth 2.0 Resource Server JWT: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html
- Spring Security Reference — Authorization: https://docs.spring.io/spring-security/reference/servlet/authorization/index.html
- Spring Security Reference — Method Security: https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html
- Spring Security Reference — Testing OAuth 2.0: https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html
- Spring AI Reference — Vector Stores and Metadata Filters: https://docs.spring.io/spring-ai/reference/api/vectordbs.html
- OAuth 2.0 Security Best Current Practice (RFC 9700): https://www.rfc-editor.org/rfc/rfc9700
- OpenID Connect Core 1.0: https://openid.net/specs/openid-connect-core-1_0.html

