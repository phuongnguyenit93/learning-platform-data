# Ràng buộc quyền truy cập bằng danh tính đã xác thực và bộ lọc phía máy chủ

Ứng dụng tìm kiếm vector thường lưu tài liệu của nhiều người dùng hoặc nhiều tenant trong cùng một collection. Một truy vấn semantic search có thể tìm thấy nội dung rất giống nhau dù tài liệu thuộc những chủ thể khác nhau. Nếu ứng dụng chỉ lọc theo câu hỏi hoặc tin vào `tenantId` do client gửi, kết quả có thể chứa tài liệu mà người gọi không được phép xem.

Trong Spring AI, `VectorStore` cung cấp API chung để thêm `Document` và tìm kiếm theo độ tương đồng. Quyền truy cập cần được xác định ở tầng ứng dụng: lấy danh tính từ cơ chế xác thực đã kiểm chứng, suy ra phạm vi được phép truy cập từ principal đó, rồi gắn điều kiện lọc bắt buộc vào truy vấn vector ở phía máy chủ. Chỉ những chunk đã qua kiểm tra quyền mới được đưa vào response, reranker hoặc context của LLM.

Bài này thuộc module `SPRING_AI_EMBEDDINGS_VECTOR_STORE`, tập trung vào ràng buộc quyền truy cập bằng danh tính đã xác thực và bộ lọc phía máy chủ khi dùng Spring AI `VectorStore`.

## 1. Phân biệt xác thực và phân quyền

Hai bước giải quyết hai câu hỏi khác nhau:

- **Authentication (xác thực):** người gọi là ai? Ví dụ người dùng có subject `user-42`, thuộc tenant `tenant-a`.
- **Authorization (phân quyền):** danh tính đó được phép thực hiện hành động nào trên tài nguyên nào? Ví dụ user-42 được tìm kiếm tài liệu thuộc tenant-a và các tài liệu riêng do user-42 sở hữu.

JWT đã được ký hợp lệ chỉ chứng minh token được phát hành bởi issuer đáng tin và các claim chưa bị sửa. Nó không tự chứng minh người dùng có quyền đọc mọi tài liệu trong vector store.

Một luồng an toàn có dạng:

~~~mermaid
flowchart TD
    A[HTTP request + access token] --> B[Spring Security validates token]
    B --> C[Trusted Authentication / JWT principal]
    C --> D[Resolve subject, tenant and roles]
    D --> E[Authorization policy]
    E --> F[Build mandatory server-side filter]
    F --> G[VectorStore similaritySearch]
    G --> H[Candidate Documents]
    H --> I[Post-authorization check]
    I --> J[Authorized chunks only]
    J --> K[Response or LLM context]
~~~

Không lấy danh tính hoặc tenant từ nội dung câu hỏi, prompt, metadata do client tự khai báo hoặc query parameter chưa được kiểm chứng.

## 2. Xác định danh tính từ principal đáng tin cậy

Với API dùng OAuth2 Resource Server, Spring Security có thể xác minh JWT trước khi controller xử lý request. Cấu hình decoder cần kiểm tra chữ ký, issuer, thời hạn và audience theo hệ thống identity provider của ứng dụng.

Ví dụ cấu hình tối thiểu:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://identity.example.internal/issuer
~~~

Địa chỉ issuer là ví dụ. Trong môi trường thật, cấu hình issuer và audience phải khớp identity provider đã được tổ chức tin cậy; không sao chép URL minh họa vào production.

Spring Security xác minh issuer, chữ ký và thời hạn theo decoder được cấu hình. Audience là ràng buộc riêng cần được kiểm tra bằng validator nếu ứng dụng yêu cầu token chỉ dành cho API knowledge. Ví dụ validator:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;

@Configuration
public class JwtDecoderConfig {

    @Bean
    JwtDecoder jwtDecoder(Environment environment) {
        String issuer = environment.getRequiredProperty(
            "spring.security.oauth2.resourceserver.jwt.issuer-uri"
        );

        NimbusJwtDecoder decoder =
            NimbusJwtDecoder.withIssuerLocation(issuer).build();

        OAuth2TokenValidator<Jwt> issuerValidator =
            JwtValidators.createDefaultWithIssuer(issuer);

        OAuth2TokenValidator<Jwt> audienceValidator = jwt ->
            jwt.getAudience().contains("knowledge-api")
                ? OAuth2TokenValidatorResult.success()
                : OAuth2TokenValidatorResult.failure(
                    new OAuth2Error("invalid_token", "Invalid audience", null)
                );

        decoder.setJwtValidator(new DelegatingOAuth2TokenValidator<>(
            issuerValidator,
            audienceValidator
        ));
        return decoder;
    }
}
~~~

`knowledge-api` là audience minh họa, phải khớp claim `aud` do identity provider phát hành. Nếu ứng dụng có nhiều audience hoặc tenant selection, xác định rõ quy tắc thay vì chấp nhận token chỉ vì có một audience bất kỳ.

Một security filter chain có thể bật JWT Resource Server:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class ApiSecurityConfig {

    @Bean
    SecurityFilterChain apiSecurityFilterChain(HttpSecurity http)
            throws Exception {

        return http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers("/api/knowledge/**")
                    .hasAuthority("SCOPE_knowledge.read")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults())
            )
            .build();
    }
}
~~~

Cấu hình này yêu cầu người gọi đã xác thực cho các endpoint API. Nó chưa định nghĩa quyền đọc từng tenant hoặc từng tài liệu; phần đó được thực hiện ở service/repository.

Nếu dùng session login, opaque token hoặc một cơ chế authentication khác, nguyên tắc vẫn giống nhau: service chỉ nhận principal đã được Spring Security xác thực, không tự giải mã token do request gửi tới.

### Những claim cần có

Một principal cho truy xuất vector thường cần:

| Claim/thuộc tính | Ví dụ | Mục đích |
|---|---|---|
| `sub` | `user-42` | Định danh người dùng ổn định |
| `tenant_id` | `tenant-a` | Tenant đã được identity provider xác nhận |
| `roles` | `KNOWLEDGE_READER` | Vai trò trong ứng dụng |
| `groups` | `engineering` | Nhóm quyền nếu chính sách dùng group |
| `permissions_version` | `17` | Phiên bản quyền để vô hiệu cache khi thay đổi |

Chỉ sử dụng claim do issuer đáng tin phát hành và đã được kiểm tra. Không coi một claim có tên `tenant_id` là đáng tin chỉ vì nó nằm trong JWT; cần bảo đảm issuer có quyền phát hành claim đó, audience đúng ứng dụng và token không được chấp nhận từ một issuer tùy ý.

Nếu claim tenant hoặc subject bắt buộc bị thiếu, từ chối truy xuất. Không fallback sang tenant mặc định, tenant do client gửi hoặc filter rỗng.

## 3. Tạo RetrievalScope từ Authentication

Thay vì truyền riêng lẻ user ID và tenant ID qua nhiều lớp, tạo một object biểu diễn phạm vi truy cập đã được xác thực. Object này do server tạo từ principal.

~~~java
import java.util.Set;

public record RetrievalScope(
    String tenantId,
    String subjectId,
    Set<String> roles,
    String permissionsVersion
) {
    public RetrievalScope {
        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("Missing authenticated tenant");
        }
        if (subjectId == null || subjectId.isBlank()) {
            throw new IllegalArgumentException("Missing authenticated subject");
        }
        roles = roles == null ? Set.of() : Set.copyOf(roles);
    }
}
~~~

Resolver lấy dữ liệu từ JWT principal:

~~~java
import java.util.List;
import java.util.Set;

import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.stereotype.Component;

@Component
public class RetrievalScopeResolver {

    public RetrievalScope from(Jwt jwt) {
        String tenantId = jwt.getClaimAsString("tenant_id");
        String subjectId = jwt.getSubject();

        if (tenantId == null || tenantId.isBlank()
                || subjectId == null || subjectId.isBlank()) {
            throw new AccessDeniedException(
                "Authenticated identity has no retrieval scope"
            );
        }

        List<String> roleClaims = jwt.getClaimAsStringList("roles");
        Set<String> roles = roleClaims == null
            ? Set.of()
            : Set.copyOf(roleClaims);

        String permissionsVersion =
            jwt.getClaimAsString("permissions_version");

        return new RetrievalScope(
            tenantId,
            subjectId,
            roles,
            permissionsVersion
        );
    }
}
~~~

Tên claim là hợp đồng giữa identity provider và ứng dụng. Nếu hệ thống dùng `realm_access.roles`, `groups` hoặc custom claim khác, hãy ánh xạ tại resolver. Không để từng controller tự diễn giải claim theo cách riêng.

Nếu người dùng có thể thuộc nhiều tenant hoặc membership có thể bị thu hồi, kiểm tra tenant claim với membership/tenant directory hiện hành trước khi tạo scope. Chỉ dùng claim làm bằng chứng tenant khi identity provider bảo đảm claim được cấp sau khi xác minh membership và thời hạn token phù hợp với chính sách thu hồi.

`RetrievalScope` không phải dữ liệu đầu vào công khai của API. Không bind object này trực tiếp từ JSON body hoặc query string.

## 4. Không nhận tenant ID từ client làm phạm vi bảo mật

Một API search có thể nhận query và giới hạn số kết quả:

~~~java
public record SearchCommand(String query, Integer topK) {
}
~~~

Controller lấy principal đã xác thực và tạo scope:

~~~java
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;
import org.springframework.ai.document.Document;

import java.util.List;

@RestController
@RequestMapping("/api/knowledge")
public class KnowledgeController {

    private final RetrievalScopeResolver scopeResolver;
    private final KnowledgeSearchService searchService;

    public KnowledgeController(
            RetrievalScopeResolver scopeResolver,
            KnowledgeSearchService searchService) {
        this.scopeResolver = scopeResolver;
        this.searchService = searchService;
    }

    @PostMapping("/search")
    public List<Document> search(
            @AuthenticationPrincipal Jwt jwt,
            @RequestBody SearchCommand command) {

        RetrievalScope scope = scopeResolver.from(jwt);
        int topK = command.topK() == null ? 5 : command.topK();
        return searchService.search(command.query(), topK, scope);
    }
}
~~~

Client không gửi `tenantId` trong `SearchCommand`. Nếu client gửi thêm một trường tenant ngoài hợp đồng, server phải bỏ qua hoặc từ chối theo schema API; tuyệt đối không dùng nó để thay thế tenant trong principal.

Không dùng các cách sau làm authorization:

~~~java
// KHÔNG AN TOÀN: tenant do client điều khiển.
String tenantId = request.getParameter("tenantId");

// KHÔNG AN TOÀN: lấy tenant từ JSON body.
String tenantId = command.tenantId();

// KHÔNG AN TOÀN: suy ra quyền từ câu hỏi.
String tenantId = parseTenantFromQuery(command.query());
~~~

Tenant ID có thể được dùng như một bộ lọc tìm kiếm, nhưng giá trị phải xuất phát từ danh tính và policy phía máy chủ.

## 5. Ghi metadata quyền truy cập khi ingestion

Bộ lọc truy xuất chỉ hoạt động nếu mỗi vector record có metadata provenance và access scope chính xác. Những metadata quan trọng có thể gồm:

| Metadata | Ý nghĩa |
|---|---|
| `tenant_id` | Tenant sở hữu dữ liệu |
| `owner_id` | Chủ sở hữu tài liệu riêng |
| `visibility` | Phạm vi đọc như `TENANT` hoặc `PRIVATE` |
| `source_id` | Nguồn tài liệu |
| `source_version` | Phiên bản nguồn |
| `document_id` | ID tài liệu nghiệp vụ |
| `classification` | Mức phân loại |
| `acl_version` | Phiên bản quyền đã áp dụng |

Khi người dùng tải file lên, không sao chép nguyên metadata bảo mật từ request vào vector store. Server phải tự gán tenant và owner từ principal đã xác thực, đồng thời lấy classification/ACL từ policy hoặc nghiệp vụ đáng tin.

Ví dụ tạo metadata cho các chunk:

~~~java
import java.util.HashMap;
import java.util.Map;

import org.springframework.ai.document.Document;

public class SecureDocumentFactory {

    public Document createChunk(
            String chunkId,
            String content,
            RetrievalScope scope,
            String sourceId,
            String visibility) {

        Map<String, Object> metadata = new HashMap<>();
        metadata.put("tenant_id", scope.tenantId());
        metadata.put("owner_id", scope.subjectId());
        metadata.put("visibility", visibility);
        metadata.put("source_id", sourceId);

        return new Document(chunkId, content, metadata);
    }
}
~~~

Ví dụ trên giả định người tải lên cũng là owner. Với tài liệu được nhập từ hệ thống quản trị hoặc chia sẻ theo group, owner và visibility phải được lấy từ policy tương ứng thay vì mặc định theo người chạy ingestion.

Trước khi gọi `VectorStore.add(...)`, hãy kiểm tra:

- Tenant và owner do server gán.
- Visibility thuộc tập giá trị hợp lệ.
- Source ID thuộc tenant hiện tại.
- Classification phù hợp policy.
- Metadata key và kiểu dữ liệu khớp schema/filter của vector backend.

Nếu metadata bảo mật không đầy đủ, không ghi chunk vào collection dùng chung.

## 6. Xây dựng mandatory filter ở phía máy chủ

Một filter bảo mật phải luôn được áp dụng, bất kể client có gửi filter nghiệp vụ bổ sung hay không. Ví dụ policy:

- Mọi tài liệu phải thuộc tenant đã xác thực.
- Tài liệu `TENANT` được mọi thành viên trong tenant đọc.
- Tài liệu `PRIVATE` chỉ được owner đọc.

Biểu thức logic:

~~~text
tenant_id == authenticatedTenant
AND
(
    visibility == "TENANT"
    OR
    (visibility == "PRIVATE" AND owner_id == authenticatedSubject)
)
~~~

Có thể dùng `FilterExpressionBuilder` của Spring AI:

~~~java
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

FilterExpressionBuilder b = new FilterExpressionBuilder();

var visibilityFilter = b.or(
    b.eq("visibility", "TENANT"),
    b.and(
        b.eq("visibility", "PRIVATE"),
        b.eq("owner_id", scope.subjectId())
    )
);

var mandatoryFilter = b.and(
    b.eq("tenant_id", scope.tenantId()),
    visibilityFilter
).build();
~~~

Filter này được tạo trong service bằng `RetrievalScope` đã resolve. Client không có quyền tắt hoặc thay thế `mandatoryFilter`.

Nếu policy có group ACL, department, classification hoặc delegated access, mở rộng biểu thức bằng những giá trị đã được authorization service kiểm tra. Không thêm group/role do client tự gửi. Với ACL phức tạp, có thể dùng permission service để tạo tập resource scope hoặc hậu kiểm từng candidate.

### Kết hợp filter nghiệp vụ

Người dùng có thể yêu cầu tìm trong một loại tài liệu, chẳng hạn `document_type = "policy"`. Filter này là điều kiện tìm kiếm tùy chọn, không phải điều kiện bảo mật.

Kết hợp đúng:

~~~java
var b = new FilterExpressionBuilder();

var mandatory = b.and(
    b.eq("tenant_id", scope.tenantId()),
    b.or(
        b.eq("visibility", "TENANT"),
        b.and(
            b.eq("visibility", "PRIVATE"),
            b.eq("owner_id", scope.subjectId())
        )
    )
);

var businessFilter = b.eq("document_type", "policy");

var finalFilter = b.and(mandatory, businessFilter).build();
~~~

Công thức luôn là:

`finalFilter = mandatorySecurityFilter AND validatedBusinessFilter`

Nếu client không gửi filter nghiệp vụ, mandatory filter vẫn được giữ. Nếu filter nghiệp vụ không hợp lệ, từ chối request hoặc bỏ riêng điều kiện tùy chọn theo hợp đồng API; không bao giờ bỏ mandatory filter.

## 7. Gắn filter vào Spring AI VectorStore

Ví dụ service thực hiện semantic search:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeSearchService {

    private final VectorStore vectorStore;
    private final DocumentAuthorizationService authorizationService;

    public KnowledgeSearchService(
            VectorStore vectorStore,
            DocumentAuthorizationService authorizationService) {
        this.vectorStore = vectorStore;
        this.authorizationService = authorizationService;
    }

    public List<Document> search(
            String query,
            int requestedTopK,
            RetrievalScope scope) {

        if (scope == null) {
            throw new IllegalArgumentException(
                "Authenticated retrieval scope is required"
            );
        }

        int topK = Math.max(1, Math.min(requestedTopK, 50));

        FilterExpressionBuilder b = new FilterExpressionBuilder();

        var visibilityFilter = b.or(
            b.eq("visibility", "TENANT"),
            b.and(
                b.eq("visibility", "PRIVATE"),
                b.eq("owner_id", scope.subjectId())
            )
        );

        var securityFilter = b.and(
            b.eq("tenant_id", scope.tenantId()),
            visibilityFilter
        ).build();

        SearchRequest request = SearchRequest.builder()
            .query(query)
            .topK(topK)
            .filterExpression(securityFilter)
            .build();

        List<Document> candidates =
            vectorStore.similaritySearch(request);

        return candidates.stream()
            .filter(document ->
                authorizationService.canRead(scope, document.getMetadata())
            )
            .limit(topK)
            .toList();
    }
}
~~~

`DocumentAuthorizationService` là policy component do ứng dụng định nghĩa. Hậu kiểm giúp phát hiện metadata cũ, ACL thay đổi hoặc backend filter chưa bao phủ hết policy. Nó không thay thế mandatory filter ở truy vấn vector.

Ví dụ `canRead` cần fail closed:

~~~java
import java.util.Map;

import org.springframework.stereotype.Service;

@Service
public class DocumentAuthorizationService {

    public boolean canRead(
            RetrievalScope scope,
            Map<String, Object> metadata) {

        if (scope == null || metadata == null) {
            return false;
        }

        Object tenant = metadata.get("tenant_id");
        if (!scope.tenantId().equals(tenant)) {
            return false;
        }

        Object visibility = metadata.get("visibility");

        if ("TENANT".equals(visibility)) {
            return true;
        }

        if ("PRIVATE".equals(visibility)) {
            return scope.subjectId().equals(metadata.get("owner_id"));
        }

        return false;
    }
}
~~~

Trong production, thay policy minh họa bằng authorization service hiểu đầy đủ group ACL, classification, thời hạn chia sẻ và quyền bị thu hồi. Không dùng `return true` khi metadata thiếu hoặc policy chưa nhận diện.

## 8. Bảo đảm filter không bị bỏ qua

Một lỗi thiết kế thường gặp là để nhiều service gọi trực tiếp `VectorStore.similaritySearch()` với những kiểu request khác nhau. Chỉ cần một code path quên filter là có thể tạo rò rỉ dữ liệu.

Nên đóng gói truy vấn trong một repository/service có trách nhiệm bảo mật:

- Chỉ lớp này được phép gọi vector store cho dữ liệu nhạy cảm.
- Scope là tham số bắt buộc, không nullable.
- Mandatory filter được xây tại một điểm duy nhất.
- Không cung cấp overload search không có scope.
- Filter nghiệp vụ được AND với filter bảo mật.
- Kiểm tra hậu truy xuất trước khi trả Document hoặc đưa vào LLM.
- Có test kiểm tra mọi đường truy vấn, kể cả search, recommendation và retrieval chain.

Có thể tạo một interface riêng:

~~~java
public interface AuthorizedVectorSearch {
    List<Document> search(
        String query,
        int topK,
        RetrievalScope scope
    );
}
~~~

Controller và RAG pipeline phụ thuộc interface này thay vì inject `VectorStore` trực tiếp. Các tác vụ quản trị cần truy vấn toàn bộ dữ liệu nên dùng service riêng với role đặc quyền, audit và giới hạn rõ ràng.

## 9. Tenant isolation: shared collection hay collection riêng?

Có nhiều cách tổ chức dữ liệu nhiều tenant:

| Mô hình | Cách áp dụng | Ưu điểm | Điều cần kiểm soát |
|---|---|---|---|
| Shared collection | Một collection, mỗi record có `tenant_id` | Dễ vận hành, ít collection | Mandatory filter và kiểm thử isolation |
| Collection per tenant | Mỗi tenant có collection riêng | Cô lập dữ liệu rõ hơn | Chọn collection từ tenant đã xác thực |
| Database/schema riêng | Tách tầng lưu trữ theo tenant | Phù hợp yêu cầu cô lập cao | Quản lý connection, backup và migration |
| Partition/partition key | Backend hỗ trợ chia phạm vi dữ liệu | Có thể giảm vùng tìm kiếm | Partition không tự thay thế authorization |

Dù chọn mô hình nào, tenant scope vẫn phải được xác định từ principal. Nếu chọn collection riêng, không lấy collection name trực tiếp từ client; server ánh xạ tenant đã xác thực sang collection được phép.

Với shared collection, filter tenant là bắt buộc trên mọi truy vấn. Với collection riêng, vẫn cần kiểm tra tenant-to-collection mapping và quyền của principal để tránh truy cập nhầm collection.

## 10. Không để metadata thiếu hoặc sai làm mở rộng quyền

Metadata bảo mật là một phần của policy enforcement. Những tình huống sau phải được xử lý theo hướng từ chối:

- `tenant_id` bị thiếu hoặc rỗng.
- `owner_id` không hợp lệ với tài liệu PRIVATE.
- `visibility` có giá trị không nhận diện.
- `source_id` thuộc tenant khác.
- Metadata field có kiểu khác schema.
- Adapter không hỗ trợ filter field đang dùng.
- Backend trả lỗi filter hoặc không thể áp dụng điều kiện.

Không được bắt exception filter rồi chạy lại cùng query mà không filter để “cứu” kết quả. Nếu backend không thể áp dụng security filter, trả lỗi có kiểm soát và ghi nhận sự cố.

Đối với dữ liệu đã ingestion từ trước khi có access metadata, cần migration/backfill và kiểm chứng. Không mặc định record cũ được phép đọc.

## 11. Hậu kiểm quyền trước khi tạo LLM context

Filter phía backend là lớp bảo vệ quan trọng, nhưng hệ thống còn có thể có ACL phức tạp hoặc quyền bị thu hồi sau lần ingestion. Vì vậy cần hậu kiểm candidate trước khi dùng.

Luồng RAG nên là:

1. Xác thực principal.
2. Resolve retrieval scope.
3. Tạo mandatory security filter.
4. Vector search trong phạm vi được phép.
5. Hậu kiểm từng Document bằng policy hiện hành.
6. Loại các Document không được phép.
7. Chỉ sau đó mới rerank hoặc tạo prompt context.
8. Trả response theo quyền người gọi.

Không gửi candidate thô tới LLM trước bước 5. LLM không phải policy engine và không thể được yêu cầu “đừng tiết lộ” tài liệu không thuộc quyền truy cập như một biện pháp bảo mật.

Nếu hậu kiểm loại nhiều candidate, có thể over-fetch trong cùng security scope rồi lọc tiếp để đủ `topK`. Không được bỏ tenant filter hoặc mở rộng sang tenant khác để bù số lượng kết quả.

## 12. Bảo vệ API đọc, xóa và cập nhật theo ID

ID của Document không phải bằng chứng về quyền sở hữu. Kẻ gọi có thể đoán hoặc lấy được ID của chunk khác thông qua log, URL, lịch sử hoặc một API khác.

Với thao tác theo ID:

- Tìm record trong phạm vi tenant hiện tại.
- Kiểm tra owner/ACL trước khi trả, cập nhật hoặc xóa.
- Chỉ truyền ID đã được kiểm tra sang vector store.
- Với batch ID, xác minh toàn bộ tập ID và tenant.
- Không tiết lộ ID có tồn tại hay không nếu việc đó làm lộ tài nguyên của tenant khác.

Ví dụ xóa theo danh sách ID cần xác minh quyền trước:

~~~java
public void deleteDocuments(
        List<String> requestedIds,
        RetrievalScope scope) {

    if (requestedIds == null || requestedIds.isEmpty()) {
        return;
    }

    List<String> authorizedIds =
        documentRepository.findReadableOrOwnedIds(
            scope.tenantId(),
            scope.subjectId(),
            requestedIds
        );

    if (authorizedIds.size() != requestedIds.size()) {
        throw new AccessDeniedException(
            "One or more documents are outside the authorized scope"
        );
    }

    vectorStore.delete(authorizedIds);
}
~~~

`documentRepository` là catalog nghiệp vụ do ứng dụng quản lý. Nếu chỉ dựa vào vector store, cần có cách tra cứu ID và metadata theo tenant trước khi thao tác. Không gọi `vectorStore.delete(requestedIds)` trực tiếp từ controller.

Với delete theo filter, filter phải bao gồm tenant và điều kiện owner/ACL bắt buộc. Không sử dụng filter client gửi làm điều kiện xóa duy nhất.

## 13. Bảo vệ cache và dữ liệu dẫn xuất

Cache có thể làm mất tác dụng của filter nếu key không chứa phạm vi quyền. Ví dụ hai người dùng gửi cùng một câu hỏi, nhưng người thứ hai nhận lại kết quả đã cache từ người thứ nhất.

Cache key cần bao gồm tối thiểu:

- Tenant ID đã xác thực.
- Subject ID nếu kết quả phụ thuộc quyền riêng của người dùng.
- Permission/ACL version hoặc policy revision.
- Collection/embedding profile.
- Query đã chuẩn hóa và các filter nghiệp vụ.
- Phiên bản thuật toán retrieval/reranking nếu kết quả phụ thuộc nó.

Khi quyền thay đổi, tăng permission version hoặc invalidate cache liên quan. Không cache kết quả chứa nội dung riêng tư bằng một key chỉ dựa trên query text.

Áp dụng cùng nguyên tắc cho:

- Conversation memory.
- Reranker cache.
- Generated answer cache.
- Summary hoặc context đã tạo từ tài liệu.
- Export file và background report.

Nếu output dẫn xuất từ tài liệu đã bị thu hồi quyền, cần policy cho cache lifetime, invalidation và khả năng tái tạo.

## 14. Background ingestion và tác vụ bất đồng bộ

`SecurityContextHolder` thường gắn với thread xử lý request. Khi đẩy ingestion hoặc retrieval sang executor/message queue, không giả định security context tự truyền sang worker.

Cách làm phù hợp:

1. Khi nhận request, xác thực và resolve scope.
2. Ghi `tenantId`, `subjectId`, job ID và nguồn yêu cầu vào job record.
3. Worker nhận dữ liệu scope đã được ký/kiểm soát từ queue nội bộ hoặc đọc lại từ job catalog.
4. Worker xác minh tenant/source ownership trước khi đọc và ghi vector.
5. Trước khi publish hoặc trả kết quả, kiểm tra policy hiện hành nếu quyền có thể đã đổi.
6. Ghi audit theo job ID và actor ban đầu.

Không serialize toàn bộ JWT access token vào message queue nếu worker chỉ cần một vài claim. Không tin message từ queue bên ngoài nếu chưa có xác thực producer và kiểm tra schema.

Với job chạy lâu, quyền của người khởi tạo có thể bị thu hồi trong lúc xử lý. Cần xác định rõ job dùng quyền tại thời điểm tạo hay quyền hiện tại; đối với dữ liệu nhạy cảm, nên kiểm tra lại policy trước bước publish/return.

## 15. Filter expression và native query an toàn

Spring AI hỗ trợ portable metadata filter thông qua `FilterExpressionBuilder`. Các adapter vector store chuyển expression sang cú pháp của backend. Tuy nhiên, mức hỗ trợ field, kiểu dữ liệu và operator có thể khác nhau giữa PGvector, Redis, Milvus và các store khác.

Một số nguyên tắc:

- Dùng field metadata có schema rõ ràng và thống nhất kiểu dữ liệu.
- Xây expression bằng builder thay vì nối chuỗi.
- Không nhận raw filter expression từ client.
- Chỉ cho phép các field/operator nghiệp vụ đã định nghĩa.
- Luôn AND business filter với security filter.
- Test translation thực tế trên backend đang triển khai.
- Nếu cần native expression, build từ scope tin cậy và dùng API riêng trong lớp repository.

Không dùng `nativeExpression` để ghi đè mandatory filter. Nếu adapter có nhiều loại request, bảo đảm mỗi loại đều áp dụng cùng một policy.

## 16. Audit và log không làm rò rỉ dữ liệu

Ghi nhận hành động truy xuất giúp điều tra sự cố và chứng minh policy được áp dụng. Một audit event có thể chứa:

| Trường | Mục đích |
|---|---|
| `event_id` | ID sự kiện |
| `timestamp` | Thời điểm |
| `subject_id` | Người gọi đã xác thực |
| `tenant_id` | Tenant scope |
| `action` | Search, read, delete, update |
| `resource_type` | Collection/document |
| `resource_ids` | ID đã truy cập nếu policy cho phép ghi |
| `policy_version` | Phiên bản policy |
| `result` | Allowed, denied, partial |
| `trace_id` | Liên kết request và backend trace |

Không ghi access token, API key, toàn bộ câu hỏi nhạy cảm, chunk text hoặc prompt chứa tài liệu riêng vào log thông thường. Nếu cần lưu query để debug, áp dụng masking, retention và quyền truy cập log riêng.

Metric có thể theo dõi số request bị deny, lỗi thiếu tenant claim, số candidate bị hậu kiểm loại và tỷ lệ truy vấn thiếu security filter. Tránh dùng raw user ID hoặc tenant ID làm metric label có cardinality cao; dùng log/audit hoặc ID đã kiểm soát.

## 17. Kiểm thử tenant isolation và authorization

Kiểm thử bảo mật cần xác minh nội dung trả về, không chỉ HTTP status.

Một bộ test tối thiểu:

| Kịch bản | Kết quả mong đợi |
|---|---|
| User A tìm kiếm trong tenant A | Chỉ thấy tài liệu được policy A cho phép |
| User B tìm kiếm cùng câu hỏi trong tenant B | Không thấy tài liệu riêng của tenant A |
| User A thử gửi `tenantId=tenant-B` | Server vẫn dùng tenant A từ principal hoặc từ chối request |
| JWT thiếu tenant claim | Deny; không search với filter rỗng |
| JWT sai issuer/audience/hết hạn | Authentication thất bại |
| User B tìm tài liệu PRIVATE do user A sở hữu | Không trả Document |
| Metadata thiếu `tenant_id` | Hậu kiểm từ chối |
| Metadata có visibility không hợp lệ | Hậu kiểm từ chối |
| Business filter được gửi | Mandatory filter vẫn được AND vào |
| Backend filter bị lỗi | Fail closed; không chạy query không filter |
| ID của tenant khác được gửi để delete | Deny; không xóa |
| Hai tenant dùng chung query cache | Không dùng chung entry nếu scope khác |
| ACL bị thu hồi | Candidate bị loại trước khi vào LLM context |
| Async job chạy sau khi actor bị thu hồi quyền | Áp dụng đúng policy/revalidation đã định nghĩa |

### Integration test với hai tenant

Tạo dữ liệu kiểm thử có nội dung gần giống nhau để bảo đảm kết quả semantic search có thể tìm thấy cả hai nếu không lọc:

- Tenant A: tài liệu riêng về chính sách hoàn tiền.
- Tenant B: tài liệu riêng về chính sách hoàn tiền.
- Tenant A: một tài liệu PRIVATE do user-A sở hữu.

Thực hiện search bằng principal của user-A và user-B. Xác minh user-A chỉ thấy tài liệu tenant-A phù hợp; user-B không thấy tài liệu tenant-A. Sau đó thử giả mạo tenant query parameter và xác minh kết quả không đổi hoặc request bị từ chối.

Test nên chạy với vector backend thực tế hoặc Testcontainers/fixture tương thích. Mock `VectorStore` có thể kiểm tra rằng service tạo filter, nhưng không chứng minh backend adapter thực sự dịch filter đúng.

## 18. Các lỗi bảo mật thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Tin `tenantId` từ request | Người dùng đổi tenant để đọc dữ liệu khác | Lấy tenant từ principal đã xác thực |
| Search không có mandatory filter | Trộn dữ liệu nhiều tenant | Bắt buộc scope trong repository/service |
| Metadata ingestion do client quyết định | Chunk được gắn sai owner/tenant | Server gán metadata bảo mật |
| Filter bị ghi đè bởi business filter | Mất điều kiện authorization | Luôn AND mandatory và optional filter |
| Backend không hỗ trợ filter nhưng vẫn tiếp tục | Có thể trả candidate ngoài phạm vi | Fail closed và kiểm tra adapter |
| Chỉ hậu kiểm sau khi LLM đã nhận context | Nội dung trái phép đã rời khỏi boundary | Hậu kiểm trước reranking/LLM |
| Delete theo ID không kiểm tra owner | IDOR, xóa dữ liệu tenant khác | Tra catalog và xác minh toàn bộ ID |
| Cache key chỉ có query | Trả kết quả của user/tenant khác | Thêm tenant, subject và ACL version |
| Async worker không có scope | Job xử lý dữ liệu sai tenant | Ghi scope tin cậy trong job record và revalidate |
| Log nguyên chunk/prompt/token | Rò rỉ dữ liệu và credential | Audit metadata tối thiểu, masking và retention |

## 19. Quy trình triển khai từng bước

1. Xác định identity provider và các claim subject, tenant, roles/groups.
2. Cấu hình Spring Security xác minh issuer, audience, chữ ký và thời hạn token.
3. Tạo `RetrievalScopeResolver` duy nhất để chuyển principal thành scope.
4. Thiết kế metadata schema cho tenant, owner, visibility và ACL.
5. Cập nhật ingestion để server gán access metadata.
6. Tạo repository/service chỉ cho phép search có scope.
7. Xây mandatory filter từ scope và kết hợp filter nghiệp vụ bằng AND.
8. Hậu kiểm candidate bằng policy hiện hành.
9. Chỉ đưa candidate đã được phép vào response, reranker và LLM context.
10. Bảo vệ read/delete/update theo ID, cache và async job.
11. Thêm audit event và metrics bảo mật.
12. Chạy integration test với nhiều tenant, owner và trường hợp giả mạo.

Nếu đang có dữ liệu vector cũ, hãy backfill access metadata trước khi mở endpoint theo policy mới. Trong thời gian migration, có thể tạm ngừng truy xuất collection cũ hoặc giới hạn truy vấn tới những record đã được phân loại. Không coi record thiếu metadata là tài liệu công khai.

## 20. Checklist trước khi production

- [ ] JWT/session được xác thực bởi issuer và audience đáng tin.
- [ ] Subject và tenant scope được lấy từ principal, không lấy từ request.
- [ ] Thiếu claim bắt buộc thì từ chối truy xuất.
- [ ] Ingestion gán tenant/owner/visibility từ nguồn tin cậy.
- [ ] Metadata schema có các field cần cho authorization.
- [ ] Mọi search đều có mandatory server-side filter.
- [ ] Filter nghiệp vụ được kết hợp bằng AND.
- [ ] Không có fallback chạy query khi filter lỗi.
- [ ] Candidate được hậu kiểm trước reranking và LLM.
- [ ] Read/delete/update theo ID đều kiểm tra tenant/owner/ACL.
- [ ] Cache key bao gồm phạm vi và phiên bản quyền.
- [ ] Background job mang scope được kiểm soát và revalidate.
- [ ] Audit không ghi token hoặc nội dung nhạy cảm không cần thiết.
- [ ] Integration test chứng minh không đọc chéo tenant.
- [ ] Dữ liệu cũ đã backfill hoặc bị chặn cho tới khi phân loại xong.

## 21. Ghi nhớ

- Xác thực cho biết người gọi là ai; phân quyền quyết định người đó được đọc tài liệu nào.
- Tenant, subject và role phải lấy từ principal đã được Spring Security xác minh.
- Không dùng `tenantId` do client gửi làm ranh giới bảo mật.
- Ingestion phải gắn metadata tenant, owner và visibility từ nguồn tin cậy.
- Mọi truy vấn vector phải có mandatory filter được xây ở phía máy chủ.
- Filter nghiệp vụ luôn được AND với filter bảo mật.
- Backend filter cần được kiểm thử; lỗi filter phải fail closed.
- Hậu kiểm quyền trước khi đưa candidate vào response hoặc LLM context.
- Bảo vệ thao tác theo ID, cache và background job theo cùng scope.
- Audit đủ để điều tra nhưng không ghi token hoặc nội dung nhạy cảm không cần thiết.

Khi danh tính đã xác thực được chuyển thành retrieval scope và mandatory filter ở phía máy chủ, ứng dụng Spring AI có thể tìm kiếm semantic trên vector store mà vẫn giữ dữ liệu theo đúng tenant, owner và chính sách truy cập của hệ thống.

## Tài liệu tham khảo

- [Spring Security – OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html)
- [Spring AI – Vector Store API](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI – Metadata Filters](https://docs.spring.io/spring-ai/reference/api/vectordbs.html#_metadata_filters)
- [OWASP – Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)
- [OWASP – Insecure Direct Object Reference Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Insecure_Direct_Object_Reference_Prevention_Cheat_Sheet.html)
