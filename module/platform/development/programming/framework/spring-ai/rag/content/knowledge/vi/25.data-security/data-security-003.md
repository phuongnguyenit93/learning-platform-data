# Kết hợp bộ lọc bắt buộc với bộ lọc động để tránh ghi đè phạm vi quyền

Trong ứng dụng Retrieval-Augmented Generation (RAG) nhiều người dùng hoặc nhiều tenant, mỗi truy vấn cần thỏa mãn hai nhóm điều kiện. **Bộ lọc bắt buộc** xác định tài liệu mà người dùng được phép đọc, chẳng hạn tenant, quyền sở hữu, nhóm được chia sẻ, cấp độ phân loại và trạng thái hiệu lực. **Bộ lọc động** thu hẹp kết quả theo yêu cầu nghiệp vụ hiện tại, chẳng hạn loại tài liệu, dự án hoặc khoảng thời gian.

Hai nhóm điều kiện phải được kết hợp theo nguyên tắc: bộ lọc động chỉ được thu hẹp tập tài liệu đã được cấp quyền. Nó không được thay thế, nới rộng hoặc bỏ qua phạm vi quyền do server xác định. Trong Spring AI, đây là điểm cần chú ý khi dùng `VectorStoreDocumentRetriever`: filter truyền qua `Query.context` bằng khóa `FILTER_EXPRESSION` có độ ưu tiên cao hơn filter cấu hình trên retriever. Nếu ứng dụng đưa filter động vào khóa này, filter tenant/ACL cấu hình trước đó có thể bị ghi đè.

Bài học trình bày cách xây dựng biểu thức `mandatory AND dynamic`, kiểm soát dữ liệu đầu vào, tích hợp `DocumentRetriever` với `VectorStore`, và kiểm thử để bảo đảm không có truy vấn nào vượt phạm vi truy cập.

## 1. Hai lớp bộ lọc có mục tiêu khác nhau

### Bộ lọc bắt buộc (mandatory filter)

Bộ lọc bắt buộc xuất phát từ danh tính và quyền đã được xác thực ở phía server. Nó thường bao gồm:

- `tenantId`: chỉ lấy tài liệu thuộc tenant hiện tại.
- `ownerId` hoặc `aclGroupId`: giới hạn tài liệu theo chủ sở hữu hoặc nhóm được cấp quyền.
- `visibility`: xác định tài liệu được chia sẻ trong phạm vi tenant hay riêng tư.
- `classificationRank`: chỉ lấy tài liệu không vượt cấp độ người dùng được phép xem.
- `documentStatus`: loại tài liệu đã thu hồi, bị khóa hoặc không còn hiệu lực.

Các giá trị này phải được lấy từ security context, policy service hoặc dữ liệu phân quyền có thẩm quyền. Không lấy `tenantId`, `ownerId`, group membership hay clearance từ query string, prompt hoặc metadata do người dùng upload tự khai báo.

### Bộ lọc động (dynamic filter)

Bộ lọc động thay đổi theo yêu cầu tra cứu, ví dụ:

- Chỉ xem tài liệu loại `POLICY` hoặc `RUNBOOK`.
- Chỉ tìm trong một project mà người dùng được phép truy cập.
- Chỉ lấy tài liệu được tạo sau một mốc thời gian.
- Chỉ lấy tài liệu có trạng thái nghiệp vụ cụ thể.

Bộ lọc động có thể đến từ form tìm kiếm, bộ lọc trên giao diện hoặc logic của ứng dụng. Server cần xác thực và chuẩn hóa các tiêu chí đó trước khi tạo biểu thức. Người dùng có thể chọn loại tài liệu hoặc ngày, nhưng không được tự chỉ định tenant hay bỏ qua ACL.

## 2. Quy tắc kết hợp: mandatory AND dynamic

Giả sử quyền hiện tại cho phép người dùng đọc tài liệu trong tenant `tenant-a`, tài liệu công khai nội bộ tenant, tài liệu do chính họ sở hữu hoặc tài liệu chia sẻ với nhóm `security-team`. Người dùng yêu cầu chỉ xem `POLICY` và `RUNBOOK`.

Biểu thức logic mong muốn:

```text
tenantId == 'tenant-a'
AND documentStatus == 'ACTIVE'
AND classificationRank <= 2
AND (
    visibility == 'TENANT_PUBLIC'
    OR ownerId == 'user-42'
    OR aclGroupId IN ['security-team']
)
AND (
    documentType == 'POLICY'
    OR documentType == 'RUNBOOK'
)
```

Phần đầu xác định tập tài liệu người dùng được phép đọc. Phần cuối chỉ thu hẹp tập đó theo loại tài liệu. Kể cả khi người dùng yêu cầu một loại tài liệu khác, mọi kết quả vẫn phải thỏa mãn tenant, ACL, classification và trạng thái.

Không được tạo biểu thức theo cách sau:

```text
tenantId == 'tenant-a' AND ownerId == 'user-42'
OR documentType == 'POLICY'
```

Nếu `OR` không được nhóm đúng, nhánh `documentType == 'POLICY'` có thể làm một tài liệu ngoài phạm vi tenant hoặc owner lọt vào kết quả. Khi kết hợp nhiều điều kiện, luôn đặt ngoặc cho các nhóm `OR`, rồi kết hợp nhóm đó với mandatory filter bằng `AND`.

## 3. Nguy cơ ghi đè filter trong Spring AI

`VectorStoreDocumentRetriever` hỗ trợ filter tĩnh hoặc filter được cung cấp qua `Supplier<Filter.Expression>`. Cách này hữu ích khi mỗi request cần lấy mandatory filter từ security context hiện tại:

```java
DocumentRetriever retriever = VectorStoreDocumentRetriever.builder()
    .vectorStore(vectorStore)
    .topK(8)
    .filterExpression(() -> mandatoryFilter(accessScopeProvider.current()))
    .build();
```

Tuy nhiên, Spring AI cũng cho phép truyền filter riêng cho một `Query` qua context key:

```java
VectorStoreDocumentRetriever.FILTER_EXPRESSION
```

Theo tài liệu Modular RAG của Spring AI, nếu cả retriever-specific filter và request-specific filter cùng được cung cấp, filter trong `Query` có độ ưu tiên cao hơn. Điều này có nghĩa là đoạn code dưới đây có thể ghi đè mandatory filter:

```java
// Retriever có mandatory filter.
DocumentRetriever retriever = VectorStoreDocumentRetriever.builder()
    .vectorStore(vectorStore)
    .filterExpression(() -> mandatoryFilter(accessScopeProvider.current()))
    .build();

// Không an toàn nếu filter này đến từ yêu cầu người dùng.
Query query = Query.builder()
    .text(question)
    .context(Map.of(
        VectorStoreDocumentRetriever.FILTER_EXPRESSION,
        "documentType == 'POLICY'"
    ))
    .build();
```

Filter `documentType == 'POLICY'` ở cấp query có thể thay thế biểu thức mandatory thay vì được tự động AND với nó. Không nên giả định framework tự hợp nhất hai biểu thức. Đây là hành vi precedence cần tính đến khi thiết kế ranh giới bảo mật.

## 4. Chọn cách triển khai phù hợp

Có hai trường hợp:

| Nhu cầu | Cách triển khai |
|---|---|
| Chỉ có mandatory filter, không có filter riêng theo query | Có thể dùng `VectorStoreDocumentRetriever` với filter tĩnh hoặc `Supplier`; bảo đảm không đưa `FILTER_EXPRESSION` vào `Query.context` |
| Có cả mandatory filter và dynamic filter cho từng request | Dùng `DocumentRetriever` do ứng dụng kiểm soát, ghép hai biểu thức bằng `AND`, rồi gửi một `SearchRequest` đã hoàn chỉnh tới `VectorStore` |

Ví dụ tiếp theo dùng cách thứ hai. Retriever tự lấy phạm vi quyền từ server, nhận một object tiêu chí động đã được xác thực, ghép hai nhóm điều kiện và chỉ gửi một filter cuối cùng xuống vector store.

## 5. Dùng FilterExpressionBuilder để tạo biểu thức an toàn

Spring AI cung cấp `FilterExpressionBuilder` trong package:

```java
org.springframework.ai.vectorstore.filter
```

Builder hỗ trợ các phép so sánh như `eq`, `ne`, `gt`, `gte`, `lt`, `lte`, phép thành viên `in`/`nin`, và phép kết hợp `and`, `or`, `not`, `group`.

Ví dụ:

```java
FilterExpressionBuilder b = new FilterExpressionBuilder();

Filter.Expression expression = b.and(
    b.eq("tenantId", "tenant-a"),
    b.and(
        b.eq("documentStatus", "ACTIVE"),
        b.gte("createdAtEpochMillis", 1761955200000L)
    )
).build();
```

Giá trị được truyền như object có kiểu thay vì nối chuỗi filter thủ công. Cách này tránh nhiều lỗi escape và giảm nguy cơ injection qua chuỗi biểu thức. Tuy nhiên, builder không thay thế việc kiểm tra quyền: ứng dụng vẫn phải quyết định key nào được phép dùng và giá trị nào có thẩm quyền.

## 6. Mô hình phạm vi truy cập và tiêu chí động

Tách dữ liệu bảo mật khỏi tiêu chí tìm kiếm bằng các kiểu riêng do ứng dụng định nghĩa:

```java
import java.util.Set;

public record AccessScope(
    String tenantId,
    String userId,
    Set<String> groupIds,
    int clearanceRank
) {
    public AccessScope {
        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("tenantId is required");
        }
        if (userId == null || userId.isBlank()) {
            throw new IllegalArgumentException("userId is required");
        }
        groupIds = Set.copyOf(groupIds);
        if (clearanceRank < 0) {
            throw new IllegalArgumentException("clearanceRank must be non-negative");
        }
    }
}

public interface AccessScopeProvider {
    AccessScope current();
}

public record DynamicFilterCriteria(
    String documentType,
    String projectId,
    Long createdAfterEpochMillis
) {}
```

`AccessScopeProvider` lấy tenant, user, group và clearance từ danh tính đã xác thực. `DynamicFilterCriteria` chỉ chứa những lựa chọn tìm kiếm mà ứng dụng cho phép. Không đưa trường `tenantId`, `ownerId`, `aclGroupId`, `classificationRank` hoặc `documentStatus` vào DTO động do client gửi.

Trước khi tạo `DynamicFilterCriteria`, lớp service cần kiểm tra:

- `documentType` thuộc danh sách enum được hỗ trợ.
- `projectId` có định dạng hợp lệ và người dùng được phép yêu cầu phạm vi project đó.
- Thời gian nằm trong giới hạn nghiệp vụ, có timezone/đơn vị rõ ràng.
- Không có key tùy ý hoặc toán tử do client tự chọn.
- Giá trị chuỗi có độ dài tối đa và được chuẩn hóa theo schema.

Nếu client gửi một raw filter string hoặc cố truyền `tenantId`, hãy từ chối request hoặc bỏ trường đó theo policy đã công bố. Không dùng giá trị client gửi làm nguồn của mandatory filter.

## 7. Xây dựng mandatory filter từ security context

Ví dụ dưới đây mô hình hóa quyền truy cập trong một shared index. Mỗi document có metadata:

| Metadata | Ý nghĩa |
|---|---|
| `tenantId` | Tenant sở hữu tài liệu |
| `visibility` | `TENANT_PUBLIC` hoặc `PRIVATE` |
| `ownerId` | User sở hữu tài liệu riêng tư |
| `aclGroupId` | Một group được cấp quyền đọc tài liệu |
| `classificationRank` | Cấp độ phân loại số; số lớn hơn là nhạy cảm hơn |
| `documentStatus` | `ACTIVE`, `REVOKED` hoặc trạng thái khác |

Mandatory filter cần tenant và các điều kiện quyền. Ví dụ dùng `aclGroupId` là một giá trị scalar trên mỗi document; nếu mô hình lưu nhiều group trong một metadata array, cần xác minh semantics của operator `in` trên vector store đang dùng.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;

private FilterExpressionBuilder.Op mandatoryFilter(
        FilterExpressionBuilder b,
        AccessScope scope) {

    List<FilterExpressionBuilder.Op> aclBranches = new ArrayList<>();
    aclBranches.add(b.eq("visibility", "TENANT_PUBLIC"));
    aclBranches.add(b.eq("ownerId", scope.userId()));

    if (!scope.groupIds().isEmpty()) {
        aclBranches.add(b.in("aclGroupId", scope.groupIds().toArray()));
    }

    FilterExpressionBuilder.Op acl = orAll(b, aclBranches);

    return b.and(
        b.and(
            b.eq("tenantId", scope.tenantId()),
            b.group(acl)
        ),
        b.and(
            b.lte("classificationRank", scope.clearanceRank()),
            b.eq("documentStatus", "ACTIVE")
        )
    );
}

private FilterExpressionBuilder.Op orAll(
        FilterExpressionBuilder b,
        List<FilterExpressionBuilder.Op> expressions) {

    if (expressions.isEmpty()) {
        throw new IllegalStateException("ACL must contain at least one branch");
    }

    FilterExpressionBuilder.Op combined = expressions.get(0);
    for (int i = 1; i < expressions.size(); i++) {
        combined = b.or(combined, expressions.get(i));
    }
    return combined;
}
```

Trong ví dụ, nhánh `TENANT_PUBLIC` chỉ có nghĩa là công khai trong tenant hiện tại vì toàn bộ ACL group vẫn nằm dưới điều kiện `tenantId == scope.tenantId()`. Tài liệu không có tenant metadata sẽ không thỏa mãn điều kiện và không được truy xuất. Nếu metadata thiếu do lỗi ingestion, cần cách ly hoặc sửa tài liệu; không bỏ tenant clause để “tìm cho ra” kết quả.

Nếu người dùng không thuộc group nào, biểu thức không tạo `in` với danh sách rỗng. Khi đó họ chỉ thấy tài liệu tenant-public hoặc tài liệu do chính họ sở hữu, vẫn nằm trong tenant và classification được phép.

## 8. Xây dựng dynamic filter từ tiêu chí đã xác thực

Dynamic filter chỉ dùng các trường allowlist. Ví dụ cho phép lọc theo document type, project và thời điểm tạo:

```java
private Optional<FilterExpressionBuilder.Op> dynamicFilter(
        FilterExpressionBuilder b,
        DynamicFilterCriteria criteria) {

    if (criteria == null) {
        return Optional.empty();
    }

    List<FilterExpressionBuilder.Op> conditions = new ArrayList<>();

    if (criteria.documentType() != null) {
        conditions.add(b.eq("documentType", criteria.documentType()));
    }

    if (criteria.projectId() != null) {
        conditions.add(b.eq("projectId", criteria.projectId()));
    }

    if (criteria.createdAfterEpochMillis() != null) {
        conditions.add(b.gte(
            "createdAtEpochMillis",
            criteria.createdAfterEpochMillis()
        ));
    }

    if (conditions.isEmpty()) {
        return Optional.empty();
    }

    FilterExpressionBuilder.Op combined = conditions.get(0);
    for (int i = 1; i < conditions.size(); i++) {
        combined = b.and(combined, conditions.get(i));
    }
    return Optional.of(combined);
}
```

Ví dụ này coi các tiêu chí được chọn là điều kiện đồng thời. Nếu giao diện cho phép nhiều loại tài liệu theo lựa chọn OR, hãy tạo một nhóm OR riêng cho `documentType`, rồi AND nhóm đó với `projectId` và thời gian. Không cho client gửi tên metadata key tùy ý.

Dynamic filter có thể rỗng. Khi không có tiêu chí động, ứng dụng dùng nguyên mandatory filter. Không tạo biểu thức rỗng, không đổi thành `true` và không bỏ filter bắt buộc.

## 9. Ghép hai nhóm bằng AND tại một điểm kiểm soát

Hàm sau tạo duy nhất một filter cuối cùng:

```java
private Filter.Expression combinedFilter(
        AccessScope scope,
        DynamicFilterCriteria criteria) {

    FilterExpressionBuilder b = new FilterExpressionBuilder();
    FilterExpressionBuilder.Op mandatory = mandatoryFilter(b, scope);
    Optional<FilterExpressionBuilder.Op> dynamic = dynamicFilter(b, criteria);

    if (dynamic.isEmpty()) {
        return mandatory.build();
    }

    return b.and(
        b.group(mandatory),
        b.group(dynamic.get())
    ).build();
}
```

Kết quả có dạng:

```text
(MANDATORY_FILTER) AND (DYNAMIC_FILTER)
```

Kể cả khi dynamic filter có các nhánh OR, toàn bộ nhóm vẫn được đặt trong ngoặc và AND với mandatory. Đây là điểm duy nhất mà ứng dụng hợp nhất hai lớp điều kiện; không giao việc này cho client hoặc model.

## 10. Tạo DocumentRetriever kiểm soát toàn bộ filter

Để tránh precedence override của `VectorStoreDocumentRetriever`, có thể triển khai `DocumentRetriever` riêng và tạo `SearchRequest` trực tiếp. Ví dụ:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Optional;

import org.springframework.ai.document.Document;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.retrieval.search.DocumentRetriever;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder.Op;

public final class ScopedDocumentRetriever implements DocumentRetriever {

    public static final String DYNAMIC_FILTER_CRITERIA =
        "app.dynamicFilterCriteria";

    private final VectorStore vectorStore;
    private final AccessScopeProvider accessScopeProvider;
    private final int topK;
    private final double similarityThreshold;

    public ScopedDocumentRetriever(
        VectorStore vectorStore,
        AccessScopeProvider accessScopeProvider,
        int topK,
        double similarityThreshold
    ) {
        this.vectorStore = vectorStore;
        this.accessScopeProvider = accessScopeProvider;
        this.topK = topK;
        this.similarityThreshold = similarityThreshold;
    }

    @Override
    public List<Document> retrieve(Query query) {
        Map<String, Object> context = query.context() == null
            ? Map.of()
            : query.context();

        // Không chấp nhận raw filter key có thể ghi đè security scope.
        if (context.containsKey(VectorStoreDocumentRetriever.FILTER_EXPRESSION)) {
            throw new SecurityException("Raw vector-store filter is not accepted");
        }

        Object value = context.get(DYNAMIC_FILTER_CRITERIA);
        if (value != null && !(value instanceof DynamicFilterCriteria)) {
            throw new IllegalArgumentException("Invalid dynamic filter criteria");
        }

        DynamicFilterCriteria criteria = (DynamicFilterCriteria) value;
        AccessScope scope = accessScopeProvider.current();
        if (scope == null) {
            throw new SecurityException("Authenticated access scope is required");
        }

        Filter.Expression filter = combinedFilter(scope, criteria);

        SearchRequest request = SearchRequest.builder()
            .query(query.text())
            .topK(topK)
            .similarityThreshold(similarityThreshold)
            .filterExpression(filter)
            .build();

        return vectorStore.similaritySearch(request);
    }

    // mandatoryFilter, dynamicFilter và combinedFilter dùng các hàm ở trên.
}
```

Đoạn code là skeleton của một adapter ứng dụng; các hàm `mandatoryFilter`, `dynamicFilter`, `combinedFilter` được đặt trong cùng class hoặc một component chuyên biệt. Các import không dùng trong skeleton có thể bỏ khi triển khai. Điều quan trọng là `SearchRequest` chỉ nhận một biểu thức cuối cùng do server tạo ra.

`AccessScopeProvider.current()` phải lấy principal hiện tại ở mỗi lần gọi `retrieve`, không giữ tenant/user của request trước trong một singleton field. Nếu pipeline chạy bất đồng bộ hoặc qua thread khác, hãy truyền scope qua một request context an toàn hoặc một kiểu context bất biến do server tạo; không phụ thuộc `ThreadLocal` nếu execution model không bảo đảm context propagation.

## 11. Đưa tiêu chí động vào Query mà không đưa raw filter

Controller nhận DTO tìm kiếm và chuyển thành `DynamicFilterCriteria` sau khi xác thực:

```java
DynamicFilterCriteria criteria = filterPolicy.validate(
    request.documentType(),
    request.projectId(),
    request.createdAfter()
);

Query query = Query.builder()
    .text(request.question())
    .context(Map.of(
        ScopedDocumentRetriever.DYNAMIC_FILTER_CRITERIA,
        criteria
    ))
    .build();
```

Không cho client gửi trực tiếp:

```java
VectorStoreDocumentRetriever.FILTER_EXPRESSION
```

hoặc một chuỗi như:

```text
tenantId != 'tenant-a' OR documentType == 'POLICY'
```

`Query.context` là context nội bộ của pipeline, không phải nơi để chuyển nguyên filter expression do người dùng cung cấp. Hãy chỉ đưa vào đó object tiêu chí đã được server parse, kiểm tra và allowlist. Nếu không có tiêu chí động, có thể bỏ key này khỏi context; retriever vẫn áp dụng mandatory filter.

## 12. Tích hợp ScopedDocumentRetriever vào RetrievalAugmentationAdvisor

`RetrievalAugmentationAdvisor` nhận một `DocumentRetriever` thông qua builder. Khi dùng custom retriever, các bước post-processing và query augmentation vẫn có thể giữ nguyên:

```java
DocumentRetriever scopedRetriever = new ScopedDocumentRetriever(
    vectorStore,
    accessScopeProvider,
    8,
    0.62
);

Advisor ragAdvisor = RetrievalAugmentationAdvisor.builder()
    .documentRetriever(scopedRetriever)
    .queryAugmenter(ContextualQueryAugmenter.builder()
        .allowEmptyContext(false)
        .build())
    .build();

String answer = chatClient.prompt()
    .advisors(ragAdvisor)
    .user(question)
    .call()
    .content();
```

`topK` và similarity threshold trong ví dụ chỉ là giá trị minh họa. Filter quyền được áp dụng ở vector store trước khi tài liệu đi vào post-processor hoặc prompt. `ContextualQueryAugmenter` không chịu trách nhiệm phân quyền; nó chỉ nhận danh sách tài liệu mà retriever đã trả về.

## 13. Metadata phải được gán từ nguồn có thẩm quyền

Filter chỉ đáng tin khi metadata trên từng document được gán đúng. Nếu client upload JSON có trường `tenantId`, `ownerId` hoặc `classificationRank`, không được sao chép các trường đó vào index mà không xác minh.

Khi ingestion:

1. Xác thực người upload và tenant hiện tại.
2. Tra cứu owner, ACL group và classification từ policy/database có thẩm quyền.
3. Loại hoặc ghi đè metadata bảo mật do file tự khai báo.
4. Gán metadata bảo mật vào từng `Document`/chunk trước khi ghi vector store.
5. Kiểm tra mọi chunk của một nguồn có cùng tenant/version và policy dự kiến.
6. Nếu không thể xác định tenant hoặc ACL, từ chối hoặc cách ly ingestion.

Ví dụ metadata được server bổ sung:

```java
Map<String, Object> metadata = new HashMap<>(parsedDocument.getMetadata());

// Loại giá trị bảo mật tự khai báo trong nội dung upload.
metadata.remove("tenantId");
metadata.remove("ownerId");
metadata.remove("aclGroupId");
metadata.remove("classificationRank");

// Gán từ danh tính và policy đã xác thực.
metadata.put("tenantId", authenticatedTenant.id());
metadata.put("ownerId", documentPolicy.ownerId());
metadata.put("aclGroupId", documentPolicy.primaryGroupId());
metadata.put("classificationRank", documentPolicy.classificationRank());
metadata.put("documentStatus", "ACTIVE");
```

Ví dụ chỉ minh họa thứ tự ưu tiên. Nếu tài liệu có nhiều ACL group, cần mô hình metadata/backend hỗ trợ membership rõ ràng; không ghi đè một group bằng group khác. Nếu metadata schema không hỗ trợ biểu diễn ACL đúng, hãy dùng bảng ACL riêng, namespace/collection riêng hoặc backend policy phù hợp.

## 14. Thiết kế ACL và biểu thức OR có kiểm soát

Một mẫu ACL phổ biến là:

```text
tenantId == currentTenant
AND (
    visibility == TENANT_PUBLIC
    OR ownerId == currentUser
    OR aclGroupId IN currentUserGroups
)
AND classificationRank <= currentClearance
AND documentStatus == ACTIVE
```

Chỉ nhóm điều kiện ACL được dùng `OR`. Các ràng buộc tenant, classification và trạng thái luôn nằm ngoài nhóm đó và kết hợp bằng `AND`.

Không viết:

```text
(tenantId == currentTenant AND visibility == TENANT_PUBLIC)
OR ownerId == currentUser
```

Vì nhánh `ownerId == currentUser` có thể lấy tài liệu thuộc tenant khác nếu dữ liệu owner ID không được đảm bảo duy nhất toàn hệ thống. Giữ tenant constraint ở root của biểu thức giúp giảm rủi ro từ lỗi metadata hoặc mô hình định danh.

Nếu group ID chỉ duy nhất trong tenant, điều kiện tenant root càng quan trọng. Nếu một user thuộc nhiều group, danh sách group phải được lấy từ identity provider/ACL service ở server. Không cho request body gửi danh sách group tùy ý.

## 15. Chỉ cho dynamic filter thu hẹp tập dữ liệu

Một bộ lọc động hợp lệ cần thỏa mãn:

- Chỉ dùng các metadata key trong allowlist.
- Chỉ dùng operator được phép cho từng key.
- Chỉ nhận giá trị đúng kiểu dữ liệu.
- Không được thay đổi tenant, owner, ACL, classification hoặc trạng thái bảo mật.
- Không được tạo root-level `OR` với mandatory filter.
- Không được xóa mandatory filter khi tiêu chí động rỗng.
- Không được chuyển sang truy vấn không filter khi parse hoặc backend filter thất bại.

Ví dụ allowlist:

| Key động | Operator cho phép | Kiểu giá trị |
|---|---|---|
| `documentType` | `==`, `in` | Enum/string đã kiểm tra |
| `projectId` | `==` | ID project đã xác thực |
| `createdAtEpochMillis` | `>=`, `<=` | Long timestamp |
| `language` | `==`, `in` | Mã ngôn ngữ chuẩn hóa |

Các key như `tenantId`, `ownerId`, `aclGroupId`, `classificationRank`, `documentStatus` và `visibility` thuộc security policy. Không cho phép người dùng tự lọc theo chúng để thay thế hoặc suy diễn phạm vi quyền. Nếu giao diện có tùy chọn như “chỉ xem tài liệu của tôi”, ứng dụng vẫn phải chuyển nó thành tiêu chí đã xác thực và kết hợp với mandatory filter; nó không thể bỏ tenant hoặc clearance.

## 16. Filter parser không phải bộ phân quyền

Spring AI có `FilterExpressionTextParser` để chuyển cú pháp filter dạng text thành `Filter.Expression`. Parser kiểm tra cú pháp và tạo biểu thức có cấu trúc; nó không biết user hiện tại là ai, tenant nào được phép hay key nào là trường bảo mật.

Do đó:

- Không coi một biểu thức parse thành công là biểu thức được phép.
- Không parse raw filter client rồi dùng trực tiếp làm filter cuối.
- Nếu sản phẩm cần ngôn ngữ filter nâng cao, parse trước rồi kiểm tra AST: key, operator, giá trị, độ sâu và cấu trúc OR.
- Sau validation, kết hợp AST dynamic với mandatory expression bằng AND ở server.
- Giới hạn độ dài và độ phức tạp để tránh truy vấn tốn tài nguyên.

Với các form filter thông thường, DTO có kiểu và `FilterExpressionBuilder` dễ kiểm soát hơn một ngôn ngữ filter tổng quát.

## 17. Kiểm tra khả năng hỗ trợ filter của vector store

Spring AI định nghĩa biểu thức filter portable, nhưng backend vector store có thể khác nhau về operator, kiểu metadata và cách thực thi. Cần xác minh adapter đang sử dụng hỗ trợ các biểu thức thực tế của ứng dụng.

Các điểm cần kiểm tra:

- Hỗ trợ `AND`, `OR`, grouping và `IN`.
- Kiểu số nguyên, long, decimal, boolean và string được lưu/so sánh đúng.
- Field metadata có được index để filter hiệu quả không.
- Null/missing field được xử lý thế nào.
- Filter được áp dụng tại backend trước khi trả kết quả hay chỉ được xử lý sau retrieval.
- Giới hạn số lượng giá trị trong `IN` và độ sâu biểu thức.
- Hành vi khi filter không được backend hỗ trợ: exception, reject hay bỏ qua.

Không được chấp nhận backend âm thầm bỏ filter bảo mật. Nếu adapter không hỗ trợ biểu thức cần thiết, hãy chọn mô hình namespace/collection tách biệt hoặc triển khai policy ở backend có bảo đảm tương đương. Không retrieve toàn bộ corpus vào ứng dụng rồi mới lọc theo tenant như một cách thay thế mặc định: tài liệu ngoài quyền đã đi vào bộ nhớ, log, reranker hoặc các bước xử lý khác.

## 18. Fail closed khi scope hoặc filter có vấn đề

Nếu không lấy được `AccessScope`, không xác định được tenant, biểu thức không hợp lệ hoặc vector store không thể thực thi filter, truy vấn phải thất bại theo cách an toàn.

Các trường hợp cần fail closed:

- Không có authenticated principal hoặc tenant context.
- AccessScope thiếu tenant/user ID bắt buộc.
- Dynamic criteria có key hoặc kiểu không được phép.
- `Query.context` chứa raw `FILTER_EXPRESSION` ngoài hợp đồng.
- Filter builder/parser phát sinh lỗi.
- Backend không hỗ trợ operator bắt buộc hoặc trả lỗi chuyển đổi.
- Metadata bảo mật bắt buộc bị thiếu trên tài liệu.

Không bắt exception rồi gọi `similaritySearch(query)` không filter để giữ trải nghiệm tìm kiếm. Cách đó biến lỗi policy thành khả năng rò rỉ dữ liệu. Hãy trả lỗi phù hợp, ghi nhận mã lỗi và cảnh báo vận hành mà không log nội dung nhạy cảm.

## 19. Áp dụng nguyên tắc tương tự cho delete và update

`VectorStore` hỗ trợ xóa theo ID hoặc filter expression. Một thao tác delete có tác động lớn hơn search; không dùng dynamic filter của người dùng làm điều kiện xóa độc lập.

Khi xóa tài liệu theo tenant:

1. Lấy tenant và quyền quản trị từ server.
2. Xác định tập ID hoặc điều kiện nghiệp vụ đã được xác thực.
3. Ghép điều kiện đó với tenant/ACL scope bắt buộc.
4. Hiển thị hoặc ghi nhận số lượng đối tượng dự kiến bị ảnh hưởng theo policy.
5. Thực thi thao tác và audit actor, tenant, filter version cùng kết quả.

Không cho phép một filter `documentStatus == 'EXPIRED'` từ client trở thành điều kiện delete toàn index. Điều kiện nghiệp vụ chỉ được thu hẹp trong tenant/collection được cấp quyền. Với thao tác quản trị toàn hệ thống, dùng một service principal và quy trình riêng có kiểm soát.

## 20. Kiểm thử bảo đảm filter không bị ghi đè

Kiểm thử cần xác minh cả cấu trúc biểu thức và hành vi thực tế trên vector store. Một số test quan trọng:

| Test case | Kết quả mong đợi |
|---|---|
| User tenant A yêu cầu `documentType=POLICY` | Chỉ trả tài liệu POLICY trong tenant A mà user được phép đọc |
| User tenant A gửi project ID của tenant B | Không trả tài liệu tenant B; filter tenant vẫn có hiệu lực |
| Query context chứa `FILTER_EXPRESSION` raw | Bị từ chối hoặc bị loại theo hợp đồng; không thể override mandatory filter |
| Dynamic criteria rỗng | Chỉ mandatory filter được áp dụng |
| User không có group | Không tạo `IN []`; chỉ lấy nhánh public/owner trong tenant |
| Dynamic filter chứa `OR` | Nhóm OR nằm trong ngoặc và được AND với mandatory |
| Metadata thiếu tenant ID | Tài liệu không được trả về |
| AccessScope không có tenant | Request bị từ chối trước retrieval |
| Vector store không hỗ trợ operator | Request thất bại an toàn, không fallback unfiltered |
| Hai request đồng thời thuộc hai tenant | Mỗi request dùng scope của principal tương ứng |
| Tài liệu bị revoke | Không xuất hiện dù query động vẫn khớp |
| Delete theo filter nghiệp vụ | Chỉ tác động trong tenant và scope được phép |

### Integration test chống rò rỉ tenant

Tạo dữ liệu kiểm thử trong cùng một index:

```text
Document A1: tenant-a, POLICY, TENANT_PUBLIC
Document A2: tenant-a, RUNBOOK, aclGroupId=security-team
Document A3: tenant-a, POLICY, ownerId=user-99
Document B1: tenant-b, POLICY, TENANT_PUBLIC
Document B2: tenant-b, RUNBOOK, ownerId=user-42
```

Với scope của `user-42` thuộc `tenant-a` và nhóm `security-team`, truy vấn dynamic `documentType=POLICY` chỉ được phép trả `A1` (và các tài liệu POLICY khác nếu chúng thỏa ACL). Không được trả `B1` dù nó là tenant-public trong tenant B; cũng không được trả `A3` nếu user-42 không phải owner và không có ACL group phù hợp.

Test phải assert trên metadata của mọi kết quả, không chỉ kiểm tra số lượng:

```java
assertThat(results)
    .allSatisfy(document -> {
        assertThat(document.getMetadata().get("tenantId"))
            .isEqualTo("tenant-a");
        assertThat(document.getMetadata().get("documentStatus"))
            .isEqualTo("ACTIVE");
    });
```

Đây là assertion bổ sung cho integration test. Nó không thay thế filter tại backend, nhưng giúp phát hiện lỗi mapping, adapter hoặc cấu hình metadata.

### Kiểm thử biểu thức cuối cùng

Có thể kiểm tra `SearchRequest` mà custom retriever gửi tới vector store bằng Mockito `ArgumentCaptor<SearchRequest>`. Test xác nhận filter expression cuối cùng chứa mandatory clause và dynamic clause, đồng thời kiểm tra raw request filter bị từ chối trước khi gọi vector store.

Nên có thêm test property-based hoặc parameterized test cho nhiều tổ hợp group, visibility, clearance, document type và project. Mỗi kết quả trả về phải thỏa tất cả mandatory predicate, bất kể dynamic criteria có bao nhiêu nhánh.

## 21. Quan sát và kiểm toán filter

Theo dõi hoạt động filter giúp phát hiện cả lỗi cấu hình và nỗ lực truy cập bất thường:

| Metric / event | Ý nghĩa |
|---|---|
| `rag_filter_request_total` | Tổng số truy vấn có filter |
| `rag_filter_rejected_total` | Số request bị từ chối do criteria không hợp lệ |
| `rag_filter_backend_error_total` | Lỗi parse/chuyển đổi/thực thi filter ở backend |
| `rag_filter_empty_result_total` | Số truy vấn hợp lệ nhưng không có kết quả |
| `rag_filter_scope_missing_total` | Số request thiếu access scope |
| `rag_filter_override_attempt_total` | Số lần phát hiện raw request filter hoặc key cấm |
| `rag_filter_latency` | Độ trễ do filter và truy vấn vector store |
| `rag_cross_tenant_result_detected` | Số kết quả có tenant không khớp scope; mục tiêu vận hành là 0 |

Audit event nên ghi correlation ID, principal ID nội bộ, tenant ID, policy version, tên các field filter đã dùng, số kết quả và trạng thái. Không log raw document text, access token hoặc toàn bộ dữ liệu nhạy cảm. Với filter động, có thể log loại tiêu chí và giá trị đã chuẩn hóa nếu policy cho phép; cần tránh lưu thông tin cá nhân không cần thiết.

## 22. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| User thấy tài liệu tenant khác | Request-specific filter ghi đè retriever filter | Không đưa raw `FILTER_EXPRESSION` vào Query; ghép mandatory và dynamic trước SearchRequest |
| Dynamic filter làm mất kết quả được phép | Ghép sai `AND`/`OR` hoặc metadata type không khớp | Group biểu thức, kiểm tra schema và kiểu metadata |
| Tài liệu public tenant khác lọt vào | `visibility` được OR với tenant clause ở sai cấp | Đặt tenant predicate ở root và AND với toàn bộ ACL group |
| Filter string lỗi khi có dấu nháy | Nối chuỗi input người dùng vào expression | Dùng DTO có kiểu và `FilterExpressionBuilder` |
| Group list rỗng gây filter lỗi | Tạo `IN []` | Chỉ thêm nhánh group khi danh sách không rỗng |
| User đổi tenant qua query context | Dùng tenant do client truyền | Lấy tenant từ authenticated principal/server policy |
| Backend bỏ qua filter không hỗ trợ | Adapter/operator mismatch hoặc cấu hình fallback | Kiểm thử backend cụ thể; fail closed khi filter không được thực thi |
| Kết quả thay đổi giữa request đồng thời | Giữ scope request trong field singleton hoặc ThreadLocal không propagate | Lấy scope theo từng request và truyền context bất biến |
| Tài liệu thiếu ACL vẫn được tìm thấy | Metadata ingestion không đầy đủ hoặc filter quá lỏng | Quarantine tài liệu, sửa ingestion và kiểm tra metadata coverage |

## 23. Quy trình triển khai đề xuất

1. Xác định metadata bảo mật bắt buộc: tenant, owner/group, classification và trạng thái.
2. Đảm bảo metadata đó được gán từ server/nguồn có thẩm quyền khi ingestion.
3. Tạo `AccessScope` từ authenticated principal và policy service.
4. Xây mandatory filter riêng, luôn bao gồm tenant predicate ở root.
5. Định nghĩa DTO `DynamicFilterCriteria` với allowlist field, operator và kiểu dữ liệu.
6. Xác thực tiêu chí động trước khi đưa vào `Query.context`.
7. Không sử dụng raw `VectorStoreDocumentRetriever.FILTER_EXPRESSION` từ client/request.
8. Ghép mandatory và dynamic bằng `AND`, nhóm mọi nhánh `OR` rõ ràng.
9. Tạo một `SearchRequest` với filter cuối cùng và gửi xuống vector store.
10. Kiểm tra backend thực thi filter đúng; fail closed khi không hỗ trợ.
11. Viết integration test với dữ liệu nhiều tenant và nhiều ACL group.
12. Kiểm thử concurrency, missing metadata, empty group, revoked document và delete scope.
13. Theo dõi filter rejection, backend errors, override attempts và cross-tenant result.

Khi kết hợp bộ lọc bắt buộc với bộ lọc động, điểm cốt lõi là giữ phạm vi quyền ở một lớp server kiểm soát và chỉ cho filter động thu hẹp phạm vi đó. Spring AI cung cấp `FilterExpressionBuilder`, `SearchRequest` và `VectorStoreDocumentRetriever` để tạo filter; ứng dụng cần chú ý rằng filter riêng trong `Query.context` có thể ghi đè filter cấu hình trên retriever. Với truy vấn có nhiều loại filter, một `DocumentRetriever` tùy chỉnh có thể ghép biểu thức `mandatory AND dynamic` thành một `SearchRequest` duy nhất, đồng thời từ chối raw filter, kiểm tra quyền và fail closed khi có lỗi.

## Tài liệu tham khảo

- [Spring AI 2.1.0 — Modular RAG: VectorStoreDocumentRetriever](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI 2.1.x API — VectorStoreDocumentRetriever](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/rag/retrieval/search/VectorStoreDocumentRetriever.html)
- [Spring AI 2.1.x API — VectorStoreDocumentRetriever.Builder](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/rag/retrieval/search/VectorStoreDocumentRetriever.Builder.html)
- [Spring AI 2.1.x API — FilterExpressionBuilder](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/vectorstore/filter/FilterExpressionBuilder.html)
- [Spring AI 2.1.0 API — SearchRequest.Builder](https://docs.spring.io/spring-ai/docs/2.1.0-M1/api/org/springframework/ai/vectorstore/SearchRequest.Builder.html)
- [Spring AI Reference — Vector Database Metadata Filters](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
