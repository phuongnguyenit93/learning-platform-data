# Xây truy vấn lọc theo chuyên mục, ngôn ngữ và quyền truy cập

Trong một kho tri thức dùng chung, tìm được đoạn văn có vector gần câu hỏi chưa đủ để trả lời đúng người dùng. Hệ thống còn phải giới hạn kết quả theo chuyên mục, ngôn ngữ và quyền xem tài liệu. Nếu truy vấn chỉ dựa trên similarity, một đoạn hướng dẫn nội bộ của tenant khác hoặc tài liệu riêng của người dùng khác vẫn có thể lọt vào tập kết quả.

Bài thực hành này xây dựng một truy vấn tìm kiếm có ba điều kiện bắt buộc: chuyên mục, ngôn ngữ và quyền truy cập. Ta sử dụng metadata gắn với từng Document/chunk, tạo biểu thức bằng FilterExpressionBuilder rồi truyền biểu thức vào SearchRequest của Spring AI. Ví dụ dùng VectorStore và PGvector để minh họa, nhưng cấu trúc Filter.Expression có thể dùng với những vector store hỗ trợ metadata filtering.

Bài học thuộc module **SPRING_AI_EMBEDDINGS_VECTOR_STORE**. Module tập trung vào việc tạo embedding, lưu vector và tìm kiếm theo mức tương đồng ngữ nghĩa bằng EmbeddingModel và VectorStore; đồng thời xử lý tài liệu, chunking, metadata/filter, tích hợp PGvector, đánh giá chất lượng truy xuất và tối ưu chi phí tìm kiếm. Trong bài này, metadata là phần dữ liệu giúp giới hạn tập ứng viên trước khi kết quả được đưa vào bước xử lý tiếp theo.

## Mục tiêu thực hành

Sau khi hoàn thành, bạn có thể:

- Thiết kế metadata nhất quán cho tài liệu và các chunk được tạo từ tài liệu.
- Kết hợp điều kiện category và language bằng phép AND.
- Biểu diễn quyền truy cập theo visibility, tenant và owner bằng các nhánh AND/OR.
- Tạo Filter.Expression an toàn bằng FilterExpressionBuilder.
- Gắn bộ lọc vào SearchRequest trước khi gọi VectorStore.similaritySearch.
- Viết kiểm thử chứng minh người dùng chỉ nhận được các chunk mà họ được phép xem.
- Nhận biết giới hạn của metadata filtering và những lớp bảo vệ cần có ở tầng ứng dụng hoặc cơ sở dữ liệu.

## 1. Bối cảnh và quy tắc truy cập

Giả sử ứng dụng cung cấp một kho tri thức nội bộ cho nhiều tổ chức. Mỗi tài liệu được phân loại theo chuyên mục, có một ngôn ngữ và một phạm vi truy cập.

Trong bài thực hành, ta sử dụng ba mức visibility:

| visibility | Quy tắc |
|---|---|
| PUBLIC | Người dùng đã đăng nhập có thể tìm thấy tài liệu |
| TENANT | Chỉ người dùng thuộc tenant sở hữu tài liệu có thể tìm thấy |
| PRIVATE | Chỉ chủ sở hữu tài liệu có thể tìm thấy |

Người dùng hiện tại có hai thuộc tính đáng tin cậy do tầng xác thực cung cấp:

- userId: định danh người dùng đã đăng nhập.
- tenantId: tenant mà người dùng đang hoạt động.

Người dùng có thể chọn category và language trong giao diện tìm kiếm. Họ không được tự chọn userId hoặc tenantId để mở rộng quyền truy cập. Hai giá trị này phải được lấy từ principal/session đã xác thực ở phía máy chủ.

Ví dụ người dùng đang đăng nhập có:

- userId = user-42
- tenantId = tenant-17

Yêu cầu tìm kiếm là câu hỏi về chính sách bảo mật, chỉ lấy tài liệu tiếng Việt. Một tài liệu được phép xuất hiện khi thỏa mãn cả hai điều kiện category/language và ít nhất một nhánh quyền truy cập:

1. Tài liệu là PUBLIC; hoặc
2. Tài liệu là TENANT và tenant_id bằng tenantId hiện tại; hoặc
3. Tài liệu là PRIVATE và owner_id bằng userId hiện tại.

Có thể biểu diễn logic như sau:

~~~text
category = category được chọn
AND language = ngôn ngữ được chọn
AND
(
    visibility = PUBLIC
    OR (visibility = TENANT AND tenant_id = tenant hiện tại)
    OR (visibility = PRIVATE AND owner_id = người dùng hiện tại)
)
~~~

Phần trong ngoặc là một nhóm điều kiện OR. Nhóm này phải được kết hợp với category và language bằng AND. Nếu bỏ ngoặc hoặc kết hợp sai thứ tự, một nhánh quyền truy cập có thể làm vô hiệu điều kiện category/language và trả về tài liệu ngoài phạm vi người dùng chọn.

## 2. Thiết kế metadata cho từng chunk

VectorStore tìm kiếm trên các bản ghi đã được embedding. Khi một tài liệu nguồn được chia thành nhiều chunk, mỗi chunk cần mang metadata đủ để áp dụng cùng một chính sách truy cập.

Bộ metadata dùng trong bài thực hành:

| Khóa | Kiểu | Ý nghĩa | Ví dụ |
|---|---|---|---|
| category | String | Chuyên mục tài liệu | security |
| language | String | Ngôn ngữ nội dung | vi |
| visibility | String | Phạm vi truy cập | TENANT |
| tenant_id | String | Tenant sở hữu tài liệu | tenant-17 |
| owner_id | String | Chủ sở hữu tài liệu | user-42 |
| document_id | String | Định danh tài liệu nguồn | policy-2026-01 |
| chunk_index | Number | Vị trí chunk trong tài liệu | 3 |

Quy ước dữ liệu:

- Tên metadata dùng thống nhất giữa bước ingest và bước search.
- Giá trị category và language được chuẩn hóa trước khi ghi, ví dụ dùng mã security và vi thay vì nhiều cách viết tự do.
- visibility chỉ nhận các giá trị PUBLIC, TENANT hoặc PRIVATE.
- Mỗi chunk kế thừa category, language, visibility, tenant_id và owner_id từ tài liệu nguồn.
- Các khóa cần lọc nên có mặt nhất quán trên mọi chunk. Với tài liệu PUBLIC hoặc tài liệu hệ thống, có thể dùng giá trị sentinel đã quy định cho tenant_id và owner_id để tránh metadata thiếu khóa.
- Không dùng nội dung tự do như tên phòng ban hoặc nhãn hiển thị làm khóa phân quyền.

Một bản ghi metadata mẫu:

~~~json
{
  "category": "security",
  "language": "vi",
  "visibility": "TENANT",
  "tenant_id": "tenant-17",
  "owner_id": "user-08",
  "document_id": "policy-2026-01",
  "chunk_index": 3
}
~~~

Tài liệu TENANT ở ví dụ này thuộc tenant-17. owner_id có thể là người tạo tài liệu, nhưng quyền truy cập TENANT được cấp cho thành viên tenant theo chính sách đã định nghĩa. Đối với tài liệu PRIVATE, owner_id là người duy nhất được phép xem theo quy tắc của bài thực hành.

### Gắn metadata trong bước ingest

Ví dụ dưới đây minh họa việc tạo Document cho một chunk sau khi nội dung đã được chia nhỏ. Các giá trị quyền truy cập phải đến từ bản ghi tài liệu đã được kiểm tra quyền ghi, không lấy trực tiếp từ metadata do người tải file gửi lên.

~~~java
import java.util.HashMap;
import java.util.Map;

import org.springframework.ai.document.Document;

public Document createChunk(
        String chunkText,
        String category,
        String language,
        String visibility,
        String tenantId,
        String ownerId,
        String documentId,
        int chunkIndex) {

    if (chunkText == null || chunkText.isBlank()
            || category == null || category.isBlank()
            || language == null || language.isBlank()
            || visibility == null || visibility.isBlank()
            || tenantId == null || tenantId.isBlank()
            || ownerId == null || ownerId.isBlank()
            || documentId == null || documentId.isBlank()
            || chunkIndex < 0) {
        throw new IllegalArgumentException("chunk content and metadata must be complete");
    }

    Map<String, Object> metadata = new HashMap<>();
    metadata.put("category", category);
    metadata.put("language", language);
    metadata.put("visibility", visibility);
    metadata.put("tenant_id", tenantId);
    metadata.put("owner_id", ownerId);
    metadata.put("document_id", documentId);
    metadata.put("chunk_index", chunkIndex);

    return new Document(chunkText, metadata);
}
~~~

Sau khi tạo các chunk, ghi chúng vào VectorStore:

~~~java
List<Document> chunks = splitDocument(sourceDocument).stream()
    .map(part -> createChunk(
        part.text(),
        sourceDocument.category(),
        sourceDocument.language(),
        sourceDocument.visibility().name(),
        sourceDocument.tenantId(),
        sourceDocument.ownerId(),
        sourceDocument.id(),
        part.index()))
    .toList();

vectorStore.add(chunks);
~~~

Đoạn splitDocument là phần chunking của ứng dụng. Điểm quan trọng ở đây là metadata phân quyền được gắn vào từng chunk trước khi gọi add. Nếu chỉ gắn metadata lên tài liệu cha nhưng không truyền xuống chunk, VectorStore có thể không có đủ dữ liệu để lọc từng kết quả.

Không cho phép client tự đặt visibility thành PUBLIC hoặc thay tenant_id trong metadata. Tầng ingest cần kiểm tra người dùng có quyền tạo tài liệu trong category và phạm vi tương ứng hay không, sau đó tự tạo metadata chuẩn hóa.

## 3. Tạo biểu thức Filter.Expression

Spring AI cung cấp FilterExpressionBuilder để tạo biểu thức metadata có cấu trúc. DSL này hỗ trợ các phép so sánh và toán tử kết hợp như AND, OR, IN. Với dữ liệu đầu vào động, cách tạo biểu thức có cấu trúc giúp tránh việc ghép chuỗi filter bằng dữ liệu người dùng.

Trước hết, tạo điều kiện truy cập:

~~~java
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

var b = new FilterExpressionBuilder();

var publicAccess = b.eq("visibility", "PUBLIC");

var tenantAccess = b.and(
    b.eq("visibility", "TENANT"),
    b.eq("tenant_id", tenantId)
);

var ownerAccess = b.and(
    b.eq("visibility", "PRIVATE"),
    b.eq("owner_id", userId)
);

var accessFilter = b.or(
    publicAccess,
    b.or(tenantAccess, ownerAccess)
);
~~~

Biểu thức trên tương đương:

~~~text
visibility == PUBLIC
OR
(visibility == TENANT AND tenant_id == tenantId)
OR
(visibility == PRIVATE AND owner_id == userId)
~~~

Tiếp theo, kết hợp quyền truy cập với category và language:

~~~java
var completeFilter = b.and(
    b.and(
        b.eq("category", category),
        b.eq("language", language)
    ),
    accessFilter
).build();
~~~

Phép build() chuyển biểu thức DSL thành Filter.Expression. Cấu trúc lồng nhau giữ rõ nhóm điều kiện và tránh phụ thuộc vào thứ tự ưu tiên toán tử trong một chuỗi dài.

Có thể kiểm tra logic bằng cách viết biểu thức filter tương đương dưới dạng văn bản để đọc:

~~~text
category == 'security'
AND language == 'vi'
AND
(
    visibility == 'PUBLIC'
    OR (visibility == 'TENANT' AND tenant_id == 'tenant-17')
    OR (visibility == 'PRIVATE' AND owner_id == 'user-42')
)
~~~

Đây là biểu diễn để con người kiểm tra logic. Trong code sản xuất, hãy tạo Filter.Expression bằng builder và truyền giá trị theo kiểu dữ liệu phù hợp. Tránh nối chuỗi trực tiếp từ query parameter, tenantId hoặc userId vào biểu thức filter.

## 4. Đóng gói điều kiện trong service tìm kiếm

Service nhận câu hỏi, category và language từ yêu cầu tìm kiếm. Thông tin userId và tenantId được truyền vào từ lớp xác thực phía máy chủ.

Ví dụ dùng Java record cho dữ liệu đầu vào đã được chuẩn hóa:

~~~java
public record KnowledgeSearchFilters(
    String category,
    String language
) {}

public record SearchPrincipal(
    String userId,
    String tenantId
) {}
~~~

SearchPrincipal ở đây đại diện cho thông tin đã được xác thực. Trong ứng dụng Spring Security, lớp adapter của ứng dụng có thể chuyển Authentication hoặc principal tùy chỉnh thành đối tượng này. Không bind SearchPrincipal trực tiếp từ JSON của client.

Service xây dựng filter và gọi VectorStore:

~~~java
import java.util.List;
import java.util.Set;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeSearchService {

    private static final Set<String> ALLOWED_CATEGORIES =
        Set.of("security", "architecture", "operations", "development");

    private static final Set<String> ALLOWED_LANGUAGES =
        Set.of("vi", "en");

    private final VectorStore vectorStore;

    public KnowledgeSearchService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> search(
            String query,
            KnowledgeSearchFilters filters,
            SearchPrincipal principal) {

        validate(query, filters, principal);

        var b = new FilterExpressionBuilder();

        var publicAccess = b.eq("visibility", "PUBLIC");

        var tenantAccess = b.and(
            b.eq("visibility", "TENANT"),
            b.eq("tenant_id", principal.tenantId())
        );

        var ownerAccess = b.and(
            b.eq("visibility", "PRIVATE"),
            b.eq("owner_id", principal.userId())
        );

        var accessFilter = b.or(
            publicAccess,
            b.or(tenantAccess, ownerAccess)
        );

        var metadataFilter = b.and(
            b.and(
                b.eq("category", filters.category()),
                b.eq("language", filters.language())
            ),
            accessFilter
        ).build();

        SearchRequest request = SearchRequest.builder()
            .query(query)
            .topK(8)
            .similarityThreshold(0.72)
            .filterExpression(metadataFilter)
            .build();

        return vectorStore.similaritySearch(request);
    }

    private void validate(
            String query,
            KnowledgeSearchFilters filters,
            SearchPrincipal principal) {

        if (query == null || query.isBlank()) {
            throw new IllegalArgumentException("query must not be blank");
        }

        if (filters == null
                || filters.category() == null || filters.category().isBlank()
                || !ALLOWED_CATEGORIES.contains(filters.category())
                || filters.language() == null || filters.language().isBlank()
                || !ALLOWED_LANGUAGES.contains(filters.language())) {
            throw new IllegalArgumentException("unsupported search filters");
        }

        if (principal == null
                || principal.userId() == null
                || principal.userId().isBlank()
                || principal.tenantId() == null
                || principal.tenantId().isBlank()) {
            throw new IllegalArgumentException("authenticated principal is required");
        }
    }
}
~~~

Trong ví dụ:

- category và language được kiểm tra theo danh sách mã được hỗ trợ.
- userId và tenantId đến từ principal đã xác thực.
- accessFilter luôn được thêm vào metadataFilter.
- SearchRequest mang filter vào truy vấn similarity search.
- topK giới hạn số kết quả, còn similarityThreshold lọc theo mức tương đồng. Hai tham số này không thay thế điều kiện phân quyền.

Giá trị threshold 0.72 chỉ là cấu hình minh họa. Khi triển khai, cần chọn threshold dựa trên đánh giá retrieval của dữ liệu và model thực tế. Thay đổi threshold có thể làm số lượng kết quả thay đổi, nhưng không được làm thay đổi phạm vi quyền truy cập.

## 5. Vì sao phải lọc ngay trong truy vấn VectorStore?

Một cách làm dễ mắc lỗi là lấy topK kết quả similarity trên toàn bộ kho rồi mới lọc quyền truy cập trong Java:

~~~java
// Không dùng cách này làm ranh giới bảo vệ dữ liệu.
List<Document> candidates = vectorStore.similaritySearch(
    SearchRequest.builder()
        .query(query)
        .topK(8)
        .build()
);

return candidates.stream()
    .filter(document -> canRead(document, principal))
    .toList();
~~~

Cách làm này có ba vấn đề:

1. Các tài liệu không được phép có thể chiếm hết topK, khiến kết quả hợp lệ không xuất hiện dù chúng có similarity cao.
2. Nội dung không được phép đã được lấy khỏi VectorStore và đi qua tầng ứng dụng trước khi bị loại bỏ. Điều này làm tăng phạm vi dữ liệu nhạy cảm được xử lý.
3. Một thay đổi ở nơi khác có thể vô tình trả candidates ra log, trace hoặc API trước khi bộ lọc Java được áp dụng.

Hãy truyền metadata filter vào SearchRequest để vector store giới hạn tập ứng viên ngay trong thao tác tìm kiếm. Tầng ứng dụng vẫn có thể kiểm tra quyền lần nữa trước khi mở tài liệu nguồn hoặc thực hiện hành động nhạy cảm. Metadata filter là một phần của kiểm soát truy cập ở tầng retrieval; nó không thay thế xác thực, authorization của API, hoặc chính sách truy cập ở kho dữ liệu nguồn.

Nếu một vector store hoặc adapter không hỗ trợ đầy đủ phép lọc cần thiết, không được âm thầm chạy truy vấn không có ACL rồi tiếp tục trả kết quả. Hãy từ chối yêu cầu, chọn cách lưu trữ có khả năng lọc phù hợp hoặc tách index/collection theo tenant khi kiến trúc yêu cầu ranh giới mạnh hơn.

## 6. Nạp dữ liệu mẫu và chạy truy vấn

Tạo một tập dữ liệu nhỏ để quan sát tác dụng của từng điều kiện. Nội dung có thể tương tự nhau để similarity không phải yếu tố duy nhất quyết định kết quả.

Giả sử user-42 thuộc tenant-17 và tìm category security, language vi:

| ID tài liệu | category | language | visibility | tenant_id | owner_id | Kết quả mong đợi |
|---|---|---|---|---|---|---|
| doc-01 | security | vi | PUBLIC | __GLOBAL__ | __SYSTEM__ | Cho phép |
| doc-02 | security | vi | TENANT | tenant-17 | user-08 | Cho phép |
| doc-03 | security | vi | TENANT | tenant-99 | user-12 | Từ chối |
| doc-04 | security | vi | PRIVATE | tenant-17 | user-42 | Cho phép |
| doc-05 | security | vi | PRIVATE | tenant-17 | user-77 | Từ chối |
| doc-06 | security | en | PUBLIC | __GLOBAL__ | __SYSTEM__ | Từ chối do language |
| doc-07 | operations | vi | PUBLIC | __GLOBAL__ | __SYSTEM__ | Từ chối do category |

Bảng trên thể hiện điều kiện metadata. Trong một lần tìm kiếm thật, kết quả còn phải đáp ứng similarity threshold và topK. Vì vậy, khi kiểm thử bộ lọc, hãy dùng nội dung/vector fixture và ngưỡng phù hợp để tránh nhầm kết quả bị loại do similarity với kết quả bị loại do quyền truy cập.

Một ví dụ truy vấn:

~~~java
SearchPrincipal principal =
    new SearchPrincipal("user-42", "tenant-17");

KnowledgeSearchFilters filters =
    new KnowledgeSearchFilters("security", "vi");

List<Document> results = knowledgeSearchService.search(
    "Quy định kiểm soát truy cập dữ liệu",
    filters,
    principal
);
~~~

Kết quả được phép chứa chunk thuộc doc-01, doc-02 và doc-04 nếu chúng đạt ngưỡng similarity. Các tài liệu doc-03, doc-05, doc-06 và doc-07 phải bị loại bởi điều kiện metadata, kể cả khi nội dung của chúng rất gần với câu truy vấn.

## 7. Mở rộng chính sách với nhóm vai trò

Một số kho tri thức cần cấp quyền theo vai trò như ADMIN, SECURITY_AUDITOR hoặc KNOWLEDGE_EDITOR. Có thể bổ sung một metadata scalar required_role cho tài liệu có visibility là ROLE.

Ví dụ:

~~~json
{
  "category": "security",
  "language": "vi",
  "visibility": "ROLE",
  "tenant_id": "tenant-17",
  "owner_id": "__SYSTEM__",
  "required_role": "SECURITY_AUDITOR",
  "document_id": "audit-guide-02",
  "chunk_index": 0
}
~~~

Khi principal có danh sách role đã được xác thực, thêm nhánh role vào accessFilter:

~~~java
String[] roleNames = principalRoles.toArray(String[]::new);

var accessFilter = b.or(
    publicAccess,
    b.or(tenantAccess, ownerAccess)
);

if (roleNames.length > 0) {
    var roleAccess = b.and(
        b.and(
            b.eq("visibility", "ROLE"),
            b.eq("tenant_id", principal.tenantId())
        ),
        b.in("required_role", (Object[]) roleNames)
    );

    accessFilter = b.or(accessFilter, roleAccess);
}
~~~

Trong đoạn mở rộng, principalRoles phải đến từ hệ thống xác thực/ủy quyền phía máy chủ. Không dùng danh sách role do request body gửi lên. Nếu người dùng không có role nào, không thêm nhánh role vào biểu thức. Việc này tránh tạo một điều kiện IN rỗng có hành vi khác nhau giữa các adapter.

Cần kiểm tra vector store đang dùng hỗ trợ IN và kiểu metadata tương ứng. Một số adapter có giới hạn khác nhau về toán tử, kiểu dữ liệu hoặc cách biểu diễn mảng. Nếu metadata role phức tạp, cân nhắc chuẩn hóa thành một bản ghi/chunk cho mỗi nhóm được cấp quyền hoặc dùng ACL store chuyên trách để tính tập quyền hiệu lực trước khi tạo filter.

## 8. Kiểm thử để chứng minh filter hoạt động

Một unit test chỉ xác minh service gọi similaritySearch chưa đủ để chứng minh adapter thực thi đúng metadata filter. Nên kết hợp hai mức kiểm thử.

### Unit test cho service

Dùng mock VectorStore để kiểm tra service tạo SearchRequest có query, topK, threshold và Filter.Expression. Test này kiểm tra wiring ở tầng ứng dụng, không kiểm tra khả năng thực thi filter của backend.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

class KnowledgeSearchServiceTest {

    @Test
    void sendsQueryWithMetadataFilter() {
        VectorStore vectorStore = org.mockito.Mockito.mock(VectorStore.class);
        when(vectorStore.similaritySearch(any(SearchRequest.class)))
            .thenReturn(List.of());

        KnowledgeSearchService service =
            new KnowledgeSearchService(vectorStore);

        service.search(
            "quy định bảo mật",
            new KnowledgeSearchFilters("security", "vi"),
            new SearchPrincipal("user-42", "tenant-17")
        );

        ArgumentCaptor<SearchRequest> captor =
            ArgumentCaptor.forClass(SearchRequest.class);

        verify(vectorStore).similaritySearch(captor.capture());

        SearchRequest request = captor.getValue();
        assertEquals("quy định bảo mật", request.getQuery());
        assertEquals(8, request.getTopK());
        assertNotNull(request.getFilterExpression());
    }
}
~~~

Nếu phiên bản Spring AI đang dùng có khác biệt ở getter hoặc chữ ký API, điều chỉnh test theo API của dependency đã khóa trong dự án. Mục tiêu của test này là bảo đảm service luôn gắn Filter.Expression vào SearchRequest.

### Integration test với PGvector

Để chứng minh điều kiện category, language và ACL được thực thi trong backend, hãy chạy integration test với PostgreSQL có extension PGvector. Dùng Testcontainers hoặc môi trường PostgreSQL kiểm thử riêng đã bật extension.

Các bước kiểm thử:

1. Khởi tạo schema vector store và index với số chiều khớp EmbeddingModel.
2. Tạo dữ liệu mẫu cho các trường hợp trong bảng doc-01 đến doc-07.
3. Gắn đầy đủ metadata vào từng Document/chunk trước khi gọi vectorStore.add.
4. Chạy truy vấn với user-42, tenant-17, category security và language vi.
5. Kiểm tra kết quả không chứa tài liệu thuộc tenant-99 hoặc tài liệu PRIVATE của user-77.
6. Thay principal sang người dùng tenant-99 và xác minh tập kết quả TENANT thay đổi theo tenant mới.
7. Thử đổi category hoặc language và xác minh kết quả tương ứng bị loại.
8. Chạy lại với các vector có mức tương đồng khác nhau để kiểm tra threshold không làm thay đổi logic ACL.

Với PGvector, metadata filter tổng quát của Spring AI được chuyển thành biểu thức truy vấn JSON path trên metadata. Cần bảo đảm schema, kiểu dữ liệu metadata và cấu hình adapter phù hợp. Nếu thay đổi tên schema/table hoặc metadata field, hãy kiểm tra lại cấu hình PGvector và kế hoạch index.

## 9. Ma trận kiểm thử quyền truy cập

Dùng ma trận sau làm tiêu chí chấp nhận cho bài thực hành:

| Người dùng | Tenant | Tài liệu | Kết quả |
|---|---|---|---|
| user-42 | tenant-17 | PUBLIC của tenant bất kỳ | Cho phép |
| user-42 | tenant-17 | TENANT thuộc tenant-17 | Cho phép |
| user-42 | tenant-17 | TENANT thuộc tenant-99 | Từ chối |
| user-42 | tenant-17 | PRIVATE của user-42 | Cho phép |
| user-42 | tenant-17 | PRIVATE của user-77 | Từ chối |
| user-77 | tenant-17 | PRIVATE của user-77 | Cho phép |
| user-77 | tenant-17 | PRIVATE của user-42 | Từ chối |
| user-99 | tenant-99 | TENANT thuộc tenant-99 | Cho phép |

Ngoài ma trận chính, cần có các ca kiểm thử lỗi:

- category không nằm trong danh sách hỗ trợ.
- language không được hỗ trợ.
- principal thiếu userId hoặc tenantId.
- metadata thiếu visibility hoặc có giá trị visibility không hợp lệ.
- chunk mới được tạo nhưng không kế thừa tenant_id/owner_id.
- vector store không hỗ trợ một toán tử filter bắt buộc.
- backend lỗi khi thực thi filter.
- client gửi tenantId của tổ chức khác trong request body.

Với trường hợp cuối, service phải bỏ qua tenantId từ client và sử dụng tenantId trong principal. Nếu không thể xác định principal hợp lệ, truy vấn phải thất bại.

## 10. Những lỗi thiết kế thường gặp

**Chỉ lọc theo category và language.** Hai điều kiện này giới hạn chủ đề và ngôn ngữ, nhưng không xác định người dùng có quyền xem tài liệu hay không. ACL phải luôn có mặt trong truy vấn.

**Dùng tenantId từ request.** Người dùng có thể thay tenantId để dò dữ liệu tổ chức khác. Tenant hiện tại phải đến từ danh tính đã xác thực và membership đã được kiểm tra.

**Chỉ gắn ACL vào tài liệu cha.** VectorStore trả về chunk. Nếu metadata của chunk không có thông tin phân quyền, filter có thể không hoạt động đúng.

**Lọc quyền sau topK.** Tài liệu không hợp lệ có thể chiếm vị trí trong topK và đã được đọc vào tầng ứng dụng. Áp dụng filter ngay tại truy vấn VectorStore.

**Dùng OR sai phạm vi.** Biểu thức category AND language AND public OR tenant có thể được hiểu thành (category AND language AND public) OR tenant. Khi đó nhánh tenant có thể bỏ qua category/language. Hãy nhóm rõ biểu thức access và kết hợp nhóm đó với các điều kiện nội dung bằng AND.

**Dùng chuỗi filter ghép từ input.** Nối trực tiếp giá trị client vào filter string dễ gây lỗi cú pháp và injection ở lớp biểu thức. Dùng FilterExpressionBuilder với giá trị đã được validate.

**Coi metadata filter là cơ chế authorization duy nhất.** Mọi đường truy cập tài liệu nguồn, file gốc, cache hoặc API khác vẫn phải kiểm tra quyền. Cần kiểm thử khả năng filter của adapter cụ thể và có phương án fail-closed khi backend không đáp ứng.

**Không đồng bộ metadata khi thay đổi ACL.** Khi tài liệu đổi tenant, owner hoặc visibility, metadata của mọi chunk liên quan phải được cập nhật hoặc re-index. Nếu chỉ sửa bản ghi nguồn, vector store có thể tiếp tục dùng ACL cũ.

**Dùng chung index mà không có ranh giới tenant phù hợp.** Metadata filtering là lựa chọn thuận tiện cho shared index, nhưng một số hệ thống cần collection/index riêng theo tenant, database row-level security hoặc kết hợp nhiều lớp bảo vệ. Hãy chọn theo yêu cầu cô lập và khả năng của backend.

## 11. Bài tập mở rộng

Sau khi hoàn thành ví dụ cơ bản, thực hiện thêm các yêu cầu sau:

1. Thêm category mới và cập nhật allowlist mà không sửa logic phân quyền.
2. Thêm role SECURITY_AUDITOR và chỉ cho phép người dùng có role này tìm tài liệu visibility ROLE.
3. Tạo test chứng minh người dùng tenant-17 không thể tìm tài liệu TENANT thuộc tenant-99.
4. Tạo test chứng minh đổi language từ vi sang en làm thay đổi kết quả nhưng không mở rộng ACL.
5. Mô phỏng chunk bị thiếu tenant_id và xác định bước ingest nào phải từ chối dữ liệu.
6. Thay PGvector bằng một vector store khác có hỗ trợ metadata filtering, sau đó chạy lại ma trận kiểm thử để tìm khác biệt về toán tử và kiểu dữ liệu.
7. Thiết kế quy trình cập nhật ACL: xác định document_id, tìm toàn bộ chunk liên quan, cập nhật metadata, rồi xác minh bằng truy vấn của người được phép và người không được phép.

Một bài thực hành được xem là hoàn thành khi truy vấn luôn kết hợp category, language và ACL; tenant/user được lấy từ principal phía máy chủ; metadata được gắn nhất quán cho từng chunk; và integration test chứng minh backend không trả các tài liệu ngoài quyền.

## Kết luận

Truy vấn vector cho kho tri thức nhiều tenant cần kết hợp mức tương đồng ngữ nghĩa với metadata filter. Category và language giới hạn nội dung phù hợp; visibility, tenant_id và owner_id giới hạn tài liệu mà người dùng được phép xem. Dùng FilterExpressionBuilder để tạo biểu thức có cấu trúc, gắn vào SearchRequest trước khi gọi VectorStore, và kiểm chứng hành vi bằng integration test trên backend thực tế. Khi ACL thay đổi, phải cập nhật metadata của mọi chunk để quyền truy cập trong chỉ mục luôn phản ánh chính sách hiện hành.

## Tài liệu tham khảo

- [Spring AI — Vector Databases và Metadata Filters](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI — PGvector Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html)
- [Spring AI API — FilterExpressionBuilder](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/vectorstore/filter/FilterExpressionBuilder.html)
- [Spring AI API — SearchRequest](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/vectorstore/SearchRequest.html)

