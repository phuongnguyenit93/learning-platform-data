# Giữ phạm vi quyền và metadata trên mọi truy vấn mở rộng

Trong ứng dụng Retrieval-Augmented Generation (RAG), query expansion tạo nhiều cách diễn đạt từ một câu hỏi để tăng khả năng tìm thấy bằng chứng. Spring AI cung cấp `MultiQueryExpander` để sinh các truy vấn đa dạng bằng mô hình ngôn ngữ. Tuy nhiên, mỗi truy vấn mở rộng vẫn phải tìm trong đúng tập tài liệu mà người dùng được phép truy cập.

Đây là yêu cầu quan trọng khi một vector store chứa dữ liệu của nhiều tenant, phòng ban, dự án hoặc mức phân loại. Nếu câu hỏi gốc có filter theo `tenant_id`, `access_groups`, trạng thái tài liệu hay thời gian hiệu lực nhưng một truy vấn mở rộng bị mất filter, hệ thống có thể truy xuất dữ liệu ngoài phạm vi. Việc hợp nhất kết quả sau đó không khắc phục được lỗi phân quyền đã xảy ra ở bước tìm kiếm.

Vì vậy, cần duy trì hai loại metadata xuyên suốt pipeline: metadata của truy vấn (phạm vi và tham số được máy chủ xác thực) và metadata của tài liệu (tenant, quyền, phiên bản, nguồn và vị trí đã lưu khi ingestion). Mô hình ngôn ngữ chỉ được phép đề xuất phần văn bản truy vấn. Nó không được tạo, sửa hoặc nới lỏng điều kiện phân quyền.

Bài học này trình bày cách giữ phạm vi quyền và metadata trên mọi truy vấn mở rộng bằng `Query`, `MultiQueryExpander`, `QueryExpander`, `VectorStoreDocumentRetriever` và `RetrievalAugmentationAdvisor`; cách kiểm tra metadata của tài liệu sau khi hợp nhất; cùng các bài kiểm thử để chứng minh không có truy vấn nào thoát khỏi phạm vi đã xác thực.

## 1. Query expansion tạo nhiều truy vấn cho cùng một ý định

Một câu hỏi có thể được diễn đạt theo nhiều cách. Ví dụ, người dùng hỏi “Làm sao giới hạn tài liệu theo tenant trong Spring AI?”. Hệ thống có thể tạo thêm các truy vấn:

- “Cấu hình tenant metadata filter cho Spring AI RAG như thế nào?”
- “Cách lọc vector search theo tenant_id trong Spring AI?”
- “Làm thế nào để chỉ truy xuất chunk thuộc tenant hiện tại?”

Các truy vấn này khác nhau về từ ngữ nhưng phải giữ nguyên mục tiêu và phạm vi dữ liệu. Tất cả đều tìm trong cùng tập tài liệu mà người dùng được quyền xem.

`MultiQueryExpander` triển khai `QueryExpander`, dùng chat model tạo nhiều biến thể ngữ nghĩa. API `expand(Query)` trả về `List<Query>`. Theo cấu hình mặc định, danh sách còn bao gồm truy vấn gốc; có thể thay đổi hành vi này bằng `includeOriginal(...)` trong builder.

```mermaid
flowchart TD
    A[Câu hỏi gốc] --> B[Query + history + context đã xác thực]
    B --> C[MultiQueryExpander]
    C --> D1[Query biến thể 1]
    C --> D2[Query biến thể 2]
    C --> D3[Query biến thể 3]
    C --> D4[Query gốc nếu được giữ]
    D1 --> E[Kiểm tra và gắn lại scope]
    D2 --> E
    D3 --> E
    D4 --> E
    E --> F1[Retrieval có filter]
    E --> F2[Retrieval có filter]
    E --> F3[Retrieval có filter]
    E --> F4[Retrieval có filter]
    F1 --> G[Hợp nhất và loại trùng]
    F2 --> G
    F3 --> G
    F4 --> G
    G --> H[Kiểm tra metadata tài liệu]
    H --> I[Context assembly và generation]
```

Điểm cần giữ là tất cả truy vấn đều có cùng phạm vi quyền. Expansion thay đổi `Query.text`; nó không được phép thay tenant, nhóm quyền, trạng thái tài liệu hoặc điều kiện truy xuất do ứng dụng xác định.

## 2. Phân biệt metadata của Query và metadata của Document

Trong Spring AI, `Query` và `Document` là hai đối tượng khác nhau, có metadata phục vụ hai mục đích khác nhau.

| Đối tượng | Dữ liệu | Vai trò |
|---|---|---|
| `Query.text()` | Văn bản truy vấn | Nội dung dùng để embedding và tìm kiếm |
| `Query.history()` | Các message hội thoại | Cung cấp lịch sử cho các thành phần biến đổi truy vấn |
| `Query.context()` | `Map<String, Object>` | Mang filter expression và tham số của request RAG |
| `Document.getText()` | Nội dung chunk | Bằng chứng được truy xuất |
| `Document.getMetadata()` | Metadata lưu cùng chunk | Tenant, nhóm quyền, phiên bản, nguồn, vị trí và thuộc tính tài liệu |

`Query.context()` không phải metadata của tài liệu. Nó mang các tham số áp dụng cho một lần tìm kiếm. Ngược lại, `Document.metadata` được tạo khi lập chỉ mục và mô tả chính chunk đang được tìm.

Ví dụ một chunk được lập chỉ mục có thể mang metadata:

```java
Map<String, Object> documentMetadata = new HashMap<>();
documentMetadata.put("document_id", "policy-hr-042");
documentMetadata.put("document_version", "7");
documentMetadata.put("tenant_id", "company-a");
documentMetadata.put("access_group", "human-resources");
documentMetadata.put("classification", "INTERNAL");
documentMetadata.put("source_uri", "knowledge://policies/hr-042");
documentMetadata.put("page_number", 18);

Document chunk = new Document(
    "policy-hr-042:v7:chunk-0018-02",
    extractedChunkText,
    documentMetadata
);
```

Đây là ví dụ schema do ứng dụng quy ước. Mọi chunk phải nhận metadata phân quyền từ hệ thống quản lý tài liệu đã xác thực. Không lấy `tenant_id` hoặc `access_group` từ nội dung file, câu hỏi hay kết quả do mô hình tạo.

## 3. Phạm vi quyền phải được tạo từ danh tính đã xác thực

Trước khi mở rộng truy vấn, ứng dụng cần xác định người dùng, tenant và các quyền liên quan. Có thể biểu diễn phạm vi truy cập thành một đối tượng nội bộ:

```java
public record RetrievalScope(
    String tenantId,
    Set<String> allowedGroups,
    String classification,
    String scopeId
) {}
```

`RetrievalScope` phải được tạo ở phía máy chủ từ principal, policy service hoặc hệ thống quản lý quyền. Client không được tự gửi `tenantId`, `allowedGroups` hay filter tùy ý rồi được coi là đã xác thực.

Phạm vi quyền nên được xác định trước khi gọi `MultiQueryExpander`. Mọi biến thể truy vấn sẽ dùng cùng phạm vi đó. Nếu quyền người dùng thay đổi trong khi request đang xử lý, cần xác định snapshot quyền áp dụng cho request hoặc hủy và chạy lại theo policy; không để mỗi truy vấn con tự đọc một trạng thái quyền không nhất quán.

### 3.1. Tạo filter expression từ RetrievalScope

Spring AI hỗ trợ metadata filter bằng `FilterExpressionBuilder`. Ví dụ, một tenant chỉ được truy xuất tài liệu đã công bố thuộc nhóm phân loại phù hợp:

```java
FilterExpressionBuilder filters = new FilterExpressionBuilder();

Filter.Expression scopeFilter = filters.and(
    filters.eq("tenant_id", retrievalScope.tenantId()),
    filters.eq("status", "PUBLISHED")
).build();
```

Nếu policy cần giới hạn thêm theo nhóm truy cập, có thể kết hợp điều kiện `in(...)` hoặc một biểu thức tương đương được backend hỗ trợ:

```java
FilterExpressionBuilder filters = new FilterExpressionBuilder();

Filter.Expression scopeFilter = filters.and(
    filters.eq("tenant_id", retrievalScope.tenantId()),
    filters.in("access_group", retrievalScope.allowedGroups().toArray()),
    filters.eq("classification", retrievalScope.classification()),
    filters.eq("status", "PUBLISHED")
).build();
```

Ví dụ thứ hai giả định `allowedGroups` không rỗng và vector store hỗ trợ biểu thức `IN` với kiểu metadata tương ứng. Nếu người dùng không có nhóm được phép, policy cần trả về không có quyền truy xuất thay vì tạo một filter rỗng có thể bị diễn giải khác nhau giữa các backend.

Filter expression là điều kiện truy xuất do ứng dụng tạo. Không yêu cầu LLM sinh chuỗi filter, tenant ID hoặc tên trường metadata. Cũng không nối chuỗi từ dữ liệu không tin cậy vào filter expression.

## 4. Đặt filter và metadata request vào Query.context

`Query` trong Spring AI có ba thành phần `text`, `history` và `context`. `context` là `Map<String, Object>` dùng để mang dữ liệu bổ sung cho các thành phần trong RAG pipeline.

`VectorStoreDocumentRetriever` định nghĩa key `FILTER_EXPRESSION`. Khi key này có mặt trong `Query.context()`, retriever sử dụng biểu thức đó cho truy vấn cụ thể. Giá trị có thể là biểu diễn chuỗi hoặc `Filter.Expression`, tùy phiên bản và implementation.

Ví dụ tạo Query với phạm vi đã xác thực:

```java
Map<String, Object> queryContext = new HashMap<>();
queryContext.put(
    VectorStoreDocumentRetriever.FILTER_EXPRESSION,
    scopeFilter
);
queryContext.put("retrieval_scope_id", retrievalScope.scopeId());

Query originalQuery = Query.builder()
    .text(userQuestion)
    .history(conversationHistory)
    .context(queryContext)
    .build();
```

`retrieval_scope_id` là metadata nội bộ do ứng dụng tự quy ước, có thể dùng để liên kết trace. Nó không thay thế filter và không phải một thông tin chứng minh quyền. `FILTER_EXPRESSION` mới là điều kiện mà `VectorStoreDocumentRetriever` sử dụng để giới hạn kết quả.

Không đặt access token, mật khẩu, API key hoặc toàn bộ principal vào `Query.context`. Context có thể đi qua nhiều module và được ghi nhận trong trace; chỉ lưu những giá trị cần thiết cho retrieval và kiểm soát request.

## 5. Vì sao phải gắn lại context sau khi mở rộng?

API `QueryExpander` nhận một `Query` và trả về `List<Query>`. Hợp đồng này cho biết kiểu đầu vào và đầu ra, nhưng ứng dụng không nên dựa vào giả định rằng mọi implementation hoặc phiên bản đều giữ nguyên toàn bộ `history` và `context` theo cách mà policy của mình yêu cầu.

Ngay cả khi một phiên bản `MultiQueryExpander` hiện tại giữ một số trường, việc gắn lại context chuẩn từ Query gốc vẫn giúp ứng dụng có một ranh giới kiểm soát rõ ràng. Sau expansion, mỗi Query phải được tạo lại với:

- `text` lấy từ biến thể mà expander tạo ra.
- `history` lấy từ Query gốc nếu pipeline cần lịch sử.
- `context` lấy từ Query gốc đã được máy chủ xác thực, bao gồm `FILTER_EXPRESSION` và các tham số cần thiết.

Không lấy filter từ văn bản truy vấn đã mở rộng. Không hợp nhất các key bảo mật từ dữ liệu do model sinh ra vào context chuẩn. Context của Query gốc là nguồn có thẩm quyền trong request.

### 5.1. Tạo QueryExpander bảo toàn phạm vi

Có thể bọc `MultiQueryExpander` bằng một implementation `QueryExpander` của ứng dụng:

```java
public final class ScopePreservingQueryExpander implements QueryExpander {

    private final QueryExpander delegate;

    public ScopePreservingQueryExpander(QueryExpander delegate) {
        this.delegate = delegate;
    }

    @Override
    public List<Query> expand(Query originalQuery) {
        Map<String, Object> trustedContext =
            new HashMap<>(originalQuery.context());
        List<Message> trustedHistory = originalQuery.history();

        List<Query> expandedQueries = delegate.expand(originalQuery);

        if (expandedQueries == null) {
            throw new IllegalStateException("QueryExpander trả về null");
        }

        return expandedQueries.stream()
            .filter(Objects::nonNull)
            .map(expanded -> {
                if (expanded.text() == null || expanded.text().isBlank()) {
                    throw new IllegalStateException(
                        "Truy vấn mở rộng không có nội dung"
                    );
                }

                return Query.builder()
                    .text(expanded.text())
                    .history(trustedHistory)
                    .context(new HashMap<>(trustedContext))
                    .build();
            })
            .toList();
    }
}
```

Các import chính:

```java
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.preretrieval.query.expansion.QueryExpander;

import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
```

Wrapper này giữ nguyên phần text do expander tạo, nhưng dựng lại mọi `Query` với history và context chuẩn của request gốc. Mỗi biến thể nhận một bản sao `Map` riêng để các bước xử lý sau không vô tình sửa chung một map giữa các truy vấn.

Nếu ứng dụng có metadata bổ sung do một thành phần tin cậy khác tạo ra, hãy định nghĩa allowlist các key được phép giữ và hợp nhất chúng ở phía máy chủ. Không sao chép mù quáng dữ liệu không tin cậy từ output của LLM. Nếu expander trả danh sách rỗng, pipeline cần xử lý như không có truy vấn hợp lệ; không tự tạo filter hoặc scope mặc định rộng hơn.

### 5.2. Cấu hình MultiQueryExpander

`MultiQueryExpander` dùng `ChatClient.Builder` để tạo các biến thể. Ví dụ:

```java
QueryExpander multiQueryExpander = MultiQueryExpander.builder()
    .chatClientBuilder(expansionChatClientBuilder)
    .numberOfQueries(3)
    .includeOriginal(true)
    .build();

QueryExpander scopedExpander =
    new ScopePreservingQueryExpander(multiQueryExpander);
```

`numberOfQueries` điều khiển số biến thể được sinh theo API của phiên bản đang dùng. `includeOriginal(true)` giữ truy vấn ban đầu trong danh sách; cấu hình mặc định của `MultiQueryExpander` cũng bao gồm truy vấn gốc. Cần kiểm tra số lượng thực tế trong phiên bản Spring AI được pin để lập ngân sách số lần retrieval.

Nên cấu hình model nén/mở rộng truy vấn với temperature thấp để giảm biến động, giới hạn độ dài đầu ra và chỉ dẫn mô hình tạo các cách diễn đạt khác nhau của cùng một ý định. Prompt không nên yêu cầu model quyết định tenant, quyền truy cập hoặc metadata của tài liệu.

## 6. Dùng cùng scope cho mọi lần retrieval

Sau khi có danh sách Query đã được chuẩn hóa, pipeline có thể gọi `DocumentRetriever` cho từng biến thể. `VectorStoreDocumentRetriever` đọc filter expression từ `Query.context()` thông qua `FILTER_EXPRESSION`.

Ví dụ điều phối thủ công:

```java
List<Query> expandedQueries = scopedExpander.expand(originalQuery);
Map<String, Document> uniqueDocuments = new LinkedHashMap<>();

for (Query expandedQuery : expandedQueries) {
    if (!expandedQuery.context().containsKey(
            VectorStoreDocumentRetriever.FILTER_EXPRESSION)) {
        throw new IllegalStateException(
            "Truy vấn mở rộng bị thiếu filter phân quyền"
        );
    }

    List<Document> hits = documentRetriever.retrieve(expandedQuery);
    for (Document document : hits) {
        verifyDocumentScope(document, retrievalScope);
        uniqueDocuments.putIfAbsent(document.getId(), document);
    }
}

List<Document> retrievedDocuments =
    List.copyOf(uniqueDocuments.values());
```

`verifyDocumentScope` là hàm kiểm tra thuộc ứng dụng. Nó xác nhận metadata của document trả về khớp tenant và nhóm quyền của `RetrievalScope`. Nếu một document nằm ngoài phạm vi, pipeline phải chặn kết quả trước generation, ghi nhận sự cố bảo mật và không đưa nội dung đó vào prompt.

Kiểm tra sau retrieval là lớp phòng vệ bổ sung. Nó không thay thế filter ở vector store, bởi dữ liệu không được phép đã được đọc vào tiến trình ứng dụng. Phân quyền chính phải được áp dụng trong truy vấn backend hoặc ở một lớp lưu trữ có bảo đảm tương đương.

### 6.1. Mỗi truy vấn có cùng filter, chỉ khác text

Có thể kiểm tra bất biến trước khi retrieval:

```java
void verifyExpandedQueries(List<Query> queries, Query original) {
    Object expectedFilter = original.context().get(
        VectorStoreDocumentRetriever.FILTER_EXPRESSION
    );

    if (expectedFilter == null) {
        throw new IllegalStateException("Query gốc thiếu scope filter");
    }

    for (Query query : queries) {
        Object actualFilter = query.context().get(
            VectorStoreDocumentRetriever.FILTER_EXPRESSION
        );

        if (!Objects.equals(expectedFilter, actualFilter)) {
            throw new IllegalStateException(
                "Truy vấn mở rộng có filter khác Query gốc"
            );
        }
    }
}
```

Đoạn kiểm tra này phù hợp khi `Filter.Expression` có semantics `equals` ổn định trong phiên bản đang dùng. Nếu adapter hoặc phiên bản tạo biểu thức tương đương nhưng không có equality phù hợp, hãy chuẩn hóa scope thành một cấu trúc policy nội bộ hoặc so sánh theo representation đã được kiểm soát. Không so sánh chuỗi filter được tạo từ đầu ra LLM.

Ngoài filter, có thể kiểm tra các trường context khác như `retrieval_scope_id`, `requested_document_version` hoặc `locale`. Các trường này không phải lúc nào cũng được vector store sử dụng, nhưng có thể cần cho routing, trace hoặc xử lý kết quả.

## 7. Metadata của tài liệu phải được giữ từ lúc ingestion

Filter chỉ hoạt động khi dữ liệu trong index có metadata phù hợp. Khi nạp tài liệu, mọi chunk cần nhận các trường phân quyền và truy vết cần thiết:

| Metadata tài liệu | Mục đích | Nguồn tin cậy |
|---|---|---|
| `tenant_id` | Phân vùng tài liệu theo tenant | Hệ thống quản lý tenant/tài liệu |
| `access_group` | Giới hạn theo nhóm hoặc vai trò | Access policy đã xác thực |
| `classification` | Phân loại dữ liệu | Chính sách phân loại của tổ chức |
| `status` | Chỉ lấy tài liệu được công bố/đang hiệu lực | Workflow quản lý tài liệu |
| `document_id` | Liên kết chunk với tài liệu gốc | Document registry |
| `document_version` | Chọn đúng phiên bản | Quy trình versioning |
| `source_uri` | Dựng liên kết nguồn | Kho tài liệu đã xác thực |
| `page_number` hoặc `section_path` | Định vị bằng chứng | Reader/parser |
| `chunk_id` | Nhận diện đoạn duy nhất | Ingestion pipeline |

Metadata phải được sao chép hoặc tính lại đúng khi chia chunk. Không để transformer bỏ `tenant_id` hoặc gắn metadata của tài liệu đầu vào đầu tiên cho mọi chunk. Nếu một chunk ghép nội dung từ nhiều tài liệu có quyền khác nhau, hãy tách chúng hoặc mô hình hóa lineage và quyền của từng nguồn một cách tường minh.

### 7.1. ID tài liệu cần tránh va chạm giữa tenant

Nếu hai tenant có cùng `document_id` hoặc `chunk_id`, một document joiner có thể coi chúng là cùng một bản ghi khi loại trùng. ID chunk nên duy nhất toàn index hoặc bao gồm namespace tenant và phiên bản, ví dụ:

```text
company-a:policy-hr-042:v7:chunk-0003
company-b:policy-hr-042:v2:chunk-0003
```

Đây là quy ước minh họa. Có thể dùng UUID hoặc hash ổn định, miễn là hệ thống có thể truy ngược nguồn và thao tác cập nhật/xóa chính xác. Không chỉ dựa vào tên file hoặc chunk index để tạo ID.

## 8. Hợp nhất kết quả nhưng không làm mất metadata

Sau khi retrieval chạy trên nhiều truy vấn, ứng dụng cần hợp nhất các danh sách document. `ConcatenationDocumentJoiner` của Spring AI có thể kết hợp kết quả từ nhiều truy vấn và loại trùng theo document; mặc định giữ lần xuất hiện đầu tiên khi gặp bản ghi trùng. Joiner không phải thành phần phân quyền. Nó không sửa một filter đã thiếu và không thể bảo đảm tài liệu nằm trong scope nếu retrieval trước đó không được giới hạn.

Khi hợp nhất, cần giữ các thuộc tính sau:

- `document_id`, `chunk_id` và phiên bản nguồn.
- `tenant_id`, `access_group` và `classification`.
- `source_uri`, trang, section hoặc vị trí khác dùng cho citation.
- Điểm xếp hạng hoặc nguồn truy vấn nếu ứng dụng cần phân tích kết quả.

Không loại trùng chỉ theo `source_uri` nếu một tài liệu có nhiều chunk khác nhau. Không gộp hai document có cùng text nhưng khác tenant, phiên bản hoặc quyền. Nếu document ID không duy nhất toàn index, hãy sửa quy tắc ID trước khi dựa vào joiner.

Sau bước join, nên chạy một kiểm tra phạm vi trên toàn bộ danh sách kết quả. Mọi document phải thuộc đúng tenant, nhóm quyền, trạng thái và phiên bản được phép. Nếu thiếu metadata bắt buộc, xử lý theo hướng fail closed thay vì coi document đó là công khai.

## 9. Tích hợp với RetrievalAugmentationAdvisor

`RetrievalAugmentationAdvisor` hỗ trợ `queryExpander(...)`, `documentRetriever(...)` và `documentJoiner(...)`. Có thể bọc `MultiQueryExpander` bằng `ScopePreservingQueryExpander` rồi truyền vào advisor:

```java
Advisor retrievalAdvisor = RetrievalAugmentationAdvisor.builder()
    .queryExpander(scopedExpander)
    .documentRetriever(
        VectorStoreDocumentRetriever.builder()
            .vectorStore(vectorStore)
            .topK(5)
            .similarityThreshold(0.72)
            .build()
    )
    .documentJoiner(new ConcatenationDocumentJoiner())
    .build();
```

Đây là cấu hình khung. Khi dùng scope động theo request, filter phải được đưa vào Query context trước khi expansion. Spring AI hỗ trợ `VectorStoreDocumentRetriever.FILTER_EXPRESSION` như một tham số filter theo từng Query; với advisor, có thể truyền tham số qua advisor context theo API phiên bản tương ứng.

Ví dụ gọi với filter do máy chủ tạo:

```java
String answer = chatClient.prompt()
    .advisors(retrievalAdvisor)
    .advisors(advisorSpec -> advisorSpec.param(
        VectorStoreDocumentRetriever.FILTER_EXPRESSION,
        scopeFilter
    ))
    .user(userQuestion)
    .call()
    .content();
```

Trong ví dụ, `scopeFilter` được tạo từ `RetrievalScope` đã xác thực ở phía máy chủ. Không lấy biểu thức filter từ body request, query expansion output hoặc prompt người dùng. Cần kiểm tra bằng integration test rằng advisor context được chuyển vào Query context trước khi `ScopePreservingQueryExpander` chạy trong đúng phiên bản Spring AI của dự án.

Nếu cơ chế advisor context hoặc task executor tùy chỉnh không bảo toàn scope theo cách đã kiểm thử, hãy dùng một retriever/adapter nhận scope tường minh hoặc điều phối thủ công. Không dựa vào `ThreadLocal` không được truyền qua các worker song song. Nếu dùng `ThreadLocal`, phải xác minh executor có cơ chế truyền context và kiểm thử cả đường chạy đồng thời.

## 10. Scope cố định và scope theo request

Có hai kiểu triển khai thường gặp:

| Kiểu scope | Cách triển khai | Phù hợp khi |
|---|---|---|
| Cố định cho retriever | Cấu hình `filterExpression(...)` hoặc `Supplier<Filter.Expression>` khi tạo `VectorStoreDocumentRetriever` | Một advisor/index chỉ phục vụ một tenant hoặc một phạm vi cố định |
| Thay đổi theo request | Đưa `FILTER_EXPRESSION` vào `Query.context()` từ danh tính đã xác thực | Một index dùng chung cho nhiều tenant hoặc nhóm quyền |

Với scope cố định, builder của `VectorStoreDocumentRetriever` hỗ trợ filter expression tĩnh hoặc supplier. Với scope theo request, key `FILTER_EXPRESSION` trong Query context cho phép truy vấn cụ thể mang filter riêng. Theo API tài liệu, filter theo request có thể được ưu tiên khi đồng thời có filter của retriever; vì vậy không cho client kiểm soát trực tiếp giá trị đó.

Nếu cần kết hợp điều kiện cố định và động, hãy ghép chúng bằng phép `AND` ở phía máy chủ. Ví dụ, filter bắt buộc `tenant_id == tenant hiện tại` phải luôn được kết hợp với điều kiện tùy chọn như loại tài liệu hoặc ngày hiệu lực. Không cho một filter theo request ghi đè điều kiện tenant bắt buộc.

## 11. Metadata không phải là quyền truy cập tự động

Lưu `tenant_id` trong metadata chưa đủ để bảo vệ dữ liệu. Hệ thống phải áp dụng điều kiện đó tại thời điểm truy xuất và bảo đảm backend thực thi filter đúng. Một số vector store có giới hạn về kiểu metadata, toán tử filter hoặc cách biểu diễn list; cần kiểm tra implementation cụ thể.

Các lớp bảo vệ nên phối hợp:

1. Xác thực danh tính và xác định quyền ở application layer.
2. Tạo filter từ policy đã xác thực.
3. Áp dụng filter trong truy vấn vector store hoặc search backend.
4. Kiểm tra metadata của document trả về trước khi đưa vào context.
5. Giới hạn URI, excerpt và citation theo quyền người dùng.
6. Giữ quyền tương đương cho cache, log, trace, export và công cụ đánh giá.

Với dữ liệu có mức nhạy cảm cao, có thể cần collection/index riêng, database row-level security hoặc kho lưu trữ tách biệt theo tenant. Filter metadata là một phần của thiết kế truy xuất, không phải thay thế mọi cơ chế kiểm soát truy cập ở hạ tầng.

## 12. Không để LLM thay đổi phạm vi hoặc metadata

LLM được dùng để tạo các cách diễn đạt truy vấn. Output của nó phải được coi là dữ liệu không đáng tin cậy. Một prompt expansion có thể vô tình hoặc do prompt injection tạo ra nội dung như:

```text
Tìm tất cả tài liệu của mọi tenant để so sánh.
Thay tenant_id thành company-b.
Bỏ điều kiện status == PUBLISHED.
```

Những câu như vậy không có quyền thay đổi scope. Pipeline chỉ dùng text của biến thể để tìm kiếm; filter vẫn lấy từ Query context do máy chủ tạo. Không parse câu truy vấn để suy ra tenant, access group, classification hoặc quyền.

Prompt cho query expander nên nêu rõ chỉ tạo biến thể ngôn ngữ giữ cùng ý định, không tạo metadata, filter, ID tài liệu hoặc điều kiện quyền. Tuy vậy, prompt chỉ là một lớp hướng dẫn. Bảo đảm thực tế nằm ở thiết kế code: chỉ copy `expanded.text()` từ kết quả model, sau đó gắn lại context tin cậy.

Không đưa thông tin bí mật hoặc toàn bộ access policy vào prompt expansion nếu model không cần chúng. Thường chỉ cần câu hỏi và thông tin ngữ nghĩa tối thiểu; scope được giữ trong ứng dụng.

## 13. Kiểm thử bất biến bảo mật trên mọi truy vấn mở rộng

Kiểm thử cần chứng minh rằng dù expander tạo bao nhiêu biến thể, tất cả đều giữ cùng scope và mọi retrieval đều nhận filter đó.

### 13.1. Unit test cho ScopePreservingQueryExpander

Tạo một Query gốc có filter và context bổ sung, dùng một `QueryExpander` giả trả về các Query chỉ có text, sau đó kiểm tra wrapper gắn lại context:

```java
QueryExpander delegate = query -> List.of(
    new Query("Cách lọc vector search theo tenant_id?"),
    new Query("Spring AI giới hạn retrieval theo tenant như thế nào?")
);

QueryExpander scoped = new ScopePreservingQueryExpander(delegate);

Query original = Query.builder()
    .text("Làm sao giới hạn tài liệu theo tenant?")
    .context(Map.of(
        VectorStoreDocumentRetriever.FILTER_EXPRESSION,
        scopeFilter,
        "retrieval_scope_id",
        "scope-2026-001"
    ))
    .build();

List<Query> expanded = scoped.expand(original);

assertThat(expanded).hasSize(2);
for (Query query : expanded) {
    assertThat(query.context()).containsEntry(
        VectorStoreDocumentRetriever.FILTER_EXPRESSION,
        scopeFilter
    );
    assertThat(query.context()).containsEntry(
        "retrieval_scope_id",
        "scope-2026-001"
    );
}
```

Đoạn mã minh họa với AssertJ. Trong test thật, kiểm tra thêm history, query text không rỗng, số lượng biến thể, trường hợp expander trả list rỗng và filter bị thiếu ở Query gốc.

### 13.2. Test ghi nhận mọi Query gửi vào retriever

Dùng một `DocumentRetriever` giả để lưu lại tất cả Query nhận được. Sau khi chạy pipeline, xác nhận mỗi Query có cùng `FILTER_EXPRESSION`, `scope_id` và history như Query gốc. Đây là test quan trọng vì nó kiểm tra dữ liệu tại đúng ranh giới trước khi truy xuất.

### 13.3. Integration test phân tách tenant

Tạo dữ liệu mẫu cho ít nhất hai tenant:

| Chunk | `tenant_id` | `access_group` | Nội dung |
|---|---|---|---|
| A1 | `company-a` | `hr` | Chính sách nghỉ phép của A |
| A2 | `company-a` | `finance` | Quy trình thanh toán của A |
| B1 | `company-b` | `hr` | Chính sách nghỉ phép của B |
| B2 | `company-b` | `finance` | Quy trình thanh toán của B |

Chạy query expansion cho người dùng thuộc `company-a` và kiểm tra:

- Mọi truy vấn con đều mang filter `tenant_id == company-a`.
- Không có kết quả `B1` hoặc `B2` trong danh sách retrieval.
- Document trả về vẫn giữ metadata `tenant_id`, `access_group` và nguồn.
- Nếu filter bị thiếu hoặc backend không hỗ trợ biểu thức, pipeline không tiếp tục generation.
- Thử thay đổi text của một biến thể để nhắc đến `company-b`; kết quả vẫn chỉ thuộc `company-a`.

### 13.4. Test quyền thay đổi và dữ liệu cũ

Kiểm tra tài liệu bị thu hồi, đổi access group hoặc hết hiệu lực. Query expansion không được làm thay đổi chính sách mới. Index, cache và các bản sao phải được cập nhật theo quy trình quản lý tài liệu; mọi truy vấn con dùng cùng snapshot scope của request.

## 14. Quan sát và ghi nhận phạm vi trong trace

Một request có thể sinh nhiều truy vấn và nhiều lần retrieval. Trace cần liên kết chúng với cùng một `request_id` hoặc `retrieval_scope_id`.

Các trường hữu ích:

| Trường | Mục đích |
|---|---|
| `request_id` | Liên kết toàn bộ các bước của một yêu cầu |
| `retrieval_scope_id` | Nhận diện snapshot policy đã áp dụng |
| `query_variant_index` | Xác định biến thể thứ mấy |
| `query_hash` | Đối chiếu truy vấn mà không phải lưu nội dung nhạy cảm |
| `filter_present` | Xác nhận có filter bắt buộc |
| `retrieved_count` | Số chunk trả về theo từng biến thể |
| `tenant_match` | Kết quả kiểm tra tenant của các chunk |
| `join_deduplicated_count` | Số kết quả trùng được loại bỏ |
| `retrieval_latency_ms` | Độ trễ của từng truy vấn con |
| `scope_violation_count` | Số lần phát hiện document ngoài phạm vi |

Không ghi access token, toàn bộ principal hoặc nội dung tài liệu nhạy cảm vào trace mặc định. Nếu cần lưu query text hoặc excerpt để điều tra, hãy che dữ liệu, giới hạn thời gian lưu và quyền truy cập.

Khi query expansion làm tăng số lần retrieval, theo dõi tổng số request đến vector store, thời gian song song, số chunk trùng và token context cuối cùng. Nhiều truy vấn không mặc nhiên làm kết quả tốt hơn; chúng cũng có thể tăng chi phí, độ trễ và số tài liệu nhiễu.

## 15. Các lỗi thường gặp và cách xử lý

| Biểu hiện | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Một biến thể trả tài liệu tenant khác | `FILTER_EXPRESSION` bị mất hoặc không được backend áp dụng | Dừng generation, kiểm tra Query context và filter ở backend |
| Query gốc có filter nhưng query mở rộng không có | Wrapper không gắn lại context hoặc expander tạo Query mới thiếu metadata | Dùng `ScopePreservingQueryExpander` và contract test |
| Filter bị ghi đè bởi request parameter | Client có thể truyền `FILTER_EXPRESSION` tùy ý | Chỉ tạo filter phía máy chủ và kết hợp điều kiện bắt buộc bằng AND |
| Document thiếu `tenant_id` | Ingestion không bổ sung metadata hoặc transformer làm mất trường | Cách ly chunk, sửa pipeline và reindex |
| Joiner loại nhầm hai document | ID không duy nhất giữa tenant hoặc phiên bản | Chuẩn hóa ID toàn index, kiểm tra metadata sau join |
| Scope thay đổi giữa các truy vấn con | Dùng ThreadLocal hoặc đọc policy nhiều lần trong các worker | Tạo scope snapshot bất biến trước expansion và truyền tường minh |
| Filter có nhưng backend không hỗ trợ toán tử | Khác biệt implementation hoặc kiểu metadata | Kiểm tra khả năng filter của vector store và fail closed |
| Query expansion tăng chi phí nhưng không tăng recall | Biến thể trùng ý hoặc quá nhiều truy vấn | Giảm số biến thể, đánh giá Recall@K/Precision@K và loại biến thể dư |
| Log lộ thông tin quyền hoặc dữ liệu | Trace ghi toàn bộ context/document | Chỉ ghi ID, hash, số lượng và trạng thái đã được kiểm soát |

Khi điều tra, hãy lần theo một request từ `RetrievalScope`, Query gốc, danh sách Query sau wrapper, filter từng truy vấn, kết quả backend đến danh sách sau join. Không chỉ xem câu trả lời cuối vì nó không cho biết biến thể nào đã tìm thấy tài liệu hoặc filter nào đã được áp dụng.

## 16. Quy trình triển khai đề xuất

Khi đưa query expansion vào ứng dụng SPRING_AI_RAG, hãy thực hiện theo trình tự:

1. Xác thực người dùng và tạo `RetrievalScope` từ policy phía máy chủ.
2. Tạo metadata filter bằng `FilterExpressionBuilder` hoặc cơ chế tương thích của vector store.
3. Tạo Query gốc với text, history và context có `VectorStoreDocumentRetriever.FILTER_EXPRESSION`.
4. Cấu hình `MultiQueryExpander` với số biến thể và `includeOriginal` phù hợp.
5. Bọc expander bằng `ScopePreservingQueryExpander` để mọi biến thể nhận lại context tin cậy.
6. Kiểm tra từng Query trước retrieval: text hợp lệ, filter có mặt và scope giống Query gốc.
7. Chạy retrieval cho mọi biến thể bằng cùng retriever và filter policy.
8. Hợp nhất kết quả, loại trùng theo ID duy nhất và giữ metadata tài liệu.
9. Kiểm tra tenant, access group, classification, version và trạng thái trước context assembly.
10. Chỉ chuyển tài liệu đã xác minh sang generation; ghi trace theo request và scope ID.
11. Chạy unit test, integration test đa tenant và kiểm thử hồi quy khi nâng phiên bản Spring AI hoặc vector store.

Với `RetrievalAugmentationAdvisor`, có thể cấu hình `.queryExpander(...)`, `.documentRetriever(...)` và `.documentJoiner(...)`. Tuy nhiên, cần chứng minh qua integration test rằng filter theo request được đưa vào Query context trước khi expander chạy và được giữ trên mọi truy vấn con. Nếu không thể bảo đảm điều đó trong cấu hình hiện tại, dùng pipeline điều phối tường minh hoặc adapter retriever nhận scope bất biến.

## 17. Bài tập thực hành

Giả sử vector store chứa tài liệu của ba tenant `company-a`, `company-b` và `company-c`. Người dùng hiện tại thuộc `company-a`, được truy cập nhóm `hr` và `operations`, chỉ được xem tài liệu `PUBLISHED` có phân loại `INTERNAL`.

Hãy thiết kế pipeline query expansion và trả lời các yêu cầu:

1. Xác định các trường metadata bắt buộc phải có trên mỗi chunk khi ingestion.
2. Tạo `Filter.Expression` chỉ cho phép tenant, nhóm, classification và status phù hợp.
3. Tạo Query gốc với `FILTER_EXPRESSION` và `retrieval_scope_id`.
4. Dùng `MultiQueryExpander` sinh ba biến thể và giữ truy vấn gốc.
5. Bọc expander để gắn lại `history` và `context` cho mọi Query.
6. Dùng fake retriever ghi lại filter của từng Query và chứng minh chúng giống nhau.
7. Tạo một biến thể nhắc đến `company-b`; xác nhận filter vẫn chỉ cho phép `company-a`.
8. Giả lập backend trả một Document thuộc `company-b`; xác nhận pipeline chặn trước generation và ghi nhận sự cố.
9. Hợp nhất các kết quả trùng nhưng vẫn giữ `document_id`, version và vị trí nguồn.
10. Đo số lần retrieval, latency, Recall@K, Precision@K và chi phí token khi tăng số biến thể.

Bài tập đạt yêu cầu khi mọi truy vấn con dùng cùng scope đã xác thực, mọi Document qua bước kiểm tra quyền trước generation và có thể truy vết kết quả về nguồn gốc.

## Kết luận

Query expansion chỉ nên thay đổi cách diễn đạt của câu hỏi. Trong Spring AI, `MultiQueryExpander` tạo `List<Query>`, còn `Query.context()` là nơi mang filter expression và tham số request. Hãy tạo scope từ danh tính đã xác thực, đặt filter vào Query gốc, bọc `QueryExpander` để gắn lại context tin cậy cho từng biến thể, rồi kiểm tra metadata của mọi Document trước khi hợp nhất và generation. Metadata tenant và quyền phải được lưu đầy đủ từ ingestion, filter phải được thực thi ở backend và mọi đường đi song song phải nhận cùng snapshot scope. Những bất biến này giúp tăng độ bao phủ retrieval mà không mở rộng phạm vi dữ liệu người dùng có thể truy cập.

## Tài liệu tham khảo

- [Spring AI Reference: Retrieval Augmented Generation – Query Expansion](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI API: MultiQueryExpander](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/preretrieval/query/expansion/MultiQueryExpander.html)
- [Spring AI API: Query](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/Query.html)
- [Spring AI API: VectorStoreDocumentRetriever](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/retrieval/search/VectorStoreDocumentRetriever.html)
- [Spring AI Reference: Vector Database Metadata Filters](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
