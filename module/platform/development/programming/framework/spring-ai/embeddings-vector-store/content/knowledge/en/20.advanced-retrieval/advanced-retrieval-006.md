# Truy xuất đoạn nhỏ rồi mở rộng ngữ cảnh về tài liệu cha

Trong RAG, một tài liệu dài thường cần được chia thành các đoạn nhỏ để embedding phản ánh đúng chủ đề cục bộ. Nhưng nếu chỉ đưa đoạn nhỏ nhất vào mô hình ngôn ngữ, hệ thống có thể làm mất định nghĩa ở phần trước, điều kiện ở phần sau, quan hệ giữa các mục hoặc ngoại lệ nằm ở một đoạn khác. Truy xuất đoạn nhỏ rồi mở rộng ngữ cảnh về tài liệu cha giải quyết hai yêu cầu này: tìm đúng bằng chứng bằng child chunk, sau đó lấy thêm phần nội dung có liên quan từ parent document.

Trong kiến trúc này, vector store lưu các đoạn nhỏ cùng metadata nhận diện tài liệu cha. Nội dung đầy đủ của tài liệu cha được lưu trong một repository, relational database hoặc object storage. Sau khi similarity search trả về child chunks, tầng ứng dụng nhóm các kết quả theo parent ID, kiểm tra quyền truy cập và tải phần ngữ cảnh cần thiết. Với tài liệu dài, ứng dụng thường mở rộng tới section hoặc cửa sổ lân cận thay vì gửi toàn bộ tài liệu vào prompt.

Spring AI cung cấp `VectorStore`, `VectorStoreRetriever`, `SearchRequest` và metadata trên `Document` để xây dựng phần tìm kiếm child chunk. Từ Spring AI 2.1.0, `DocumentMetadata.CONTENT_REF` cung cấp metadata key chuẩn để lưu pointer tới nội dung bên ngoài. Vector store coi pointer này là metadata thông thường; ứng dụng phải tự resolve và tải nội dung. Bài viết trình bày mô hình dữ liệu, ingestion, retrieval, mở rộng ngữ cảnh, code orchestration, bảo mật, versioning và cách đánh giá chất lượng.

## 1. Vì sao tìm đoạn nhỏ nhưng cần ngữ cảnh lớn hơn?

Hai mục tiêu của retrieval thường có độ dài khác nhau:

- **Matching:** đoạn đủ ngắn để embedding tập trung vào một ý hoặc một bằng chứng cụ thể.
- **Understanding:** ngữ cảnh đủ rộng để mô hình hiểu điều kiện, định nghĩa, ngoại lệ và quan hệ xung quanh bằng chứng đó.

Ví dụ, một quy định có đoạn:

> Nhân viên được phép truy cập dữ liệu khách hàng khi có yêu cầu nghiệp vụ hợp lệ.

Nếu chỉ truy xuất đoạn này, mô hình có thể bỏ qua phần ngay sau đó:

> Quyền truy cập phải được phê duyệt bởi quản lý dữ liệu, giới hạn theo thời hạn của yêu cầu và ghi lại trong audit log.

Child chunk đầu có thể rất phù hợp với câu hỏi “Khi nào nhân viên được phép truy cập dữ liệu khách hàng?”, nhưng câu trả lời đầy đủ cần cả điều kiện phê duyệt, thời hạn và audit. Parent context giúp lấy phần liên quan nằm ngoài ranh giới của child chunk.

Một số tình huống khác:

| Loại tài liệu | Child chunk giúp tìm | Parent context giúp hiểu |
|---|---|---|
| Chính sách | Một điều khoản cụ thể | Phạm vi, định nghĩa, ngoại lệ và trách nhiệm |
| Hướng dẫn kỹ thuật | Một bước hoặc một cấu hình | Điều kiện tiên quyết, bước trước/sau và kết quả mong đợi |
| Hợp đồng | Một điều khoản | Định nghĩa, phụ lục và điều khoản tham chiếu |
| Báo cáo | Một số liệu hoặc nhận định | Phương pháp, kỳ báo cáo và phần giải thích |
| Tài liệu API | Một endpoint hoặc tham số | Authentication, request/response và lỗi liên quan |

Chỉ lấy parent document nguyên vẹn cũng không phải lúc nào tốt. Nếu parent là một cuốn sách hoặc tài liệu hàng trăm trang, việc đưa toàn bộ vào prompt tốn token, làm loãng bằng chứng và có thể vượt context window. Mục tiêu là mở rộng vừa đủ để giữ ý nghĩa của child chunk.

## 2. Mô hình Parent–Child Retrieval

Mô hình có hai thực thể:

- **Parent document:** tài liệu nguồn hoặc một đơn vị nội dung lớn hơn như chương, section hay policy.
- **Child chunk:** đoạn nhỏ được tách từ parent và được embedding để tìm kiếm.

Quan hệ:

~~~text
Parent document
  ID: policy-042
  Version: 7
  |
  +-- Section 1
  |     +-- Child chunk 1.1
  |     +-- Child chunk 1.2
  |
  +-- Section 2
  |     +-- Child chunk 2.1
  |     +-- Child chunk 2.2
  |     +-- Child chunk 2.3
  |
  +-- Section 3
        +-- Child chunk 3.1

Child chunks + embeddings + metadata
              |
              v
          VectorStore
              |
              v
        Similarity search
              |
              v
      Matching child chunks
              |
              v
     Group by parent document
              |
              v
    Fetch parent / expand section
              |
              v
       Deduplicate and rank
              |
              v
       Context for the LLM
~~~

Parent không nhất thiết là toàn bộ file gốc. Nó có thể là một section hoặc một đoạn lớn hơn child chunk. Cấu trúc phân cấp nhiều tầng thường hữu ích:

~~~text
Tài liệu
  |
  +-- Chương
        |
        +-- Section
              |
              +-- Child chunks
~~~

Nếu child chunk trỏ tới section làm parent, ứng dụng có thể mở rộng thêm lên chương khi câu hỏi cần nhiều ngữ cảnh hơn. Cách phân tầng này hạn chế việc tải một tài liệu quá lớn.

## 3. So sánh các chiến lược retrieval

| Chiến lược | Cách hoạt động | Điểm mạnh | Giới hạn |
|---|---|---|---|
| Retrieve child only | Trả trực tiếp các chunk gần query | Context ngắn, tập trung | Có thể thiếu điều kiện xung quanh |
| Retrieve full parent | Tìm child rồi tải toàn bộ parent | Giữ đầy đủ cấu trúc tài liệu | Tốn token với parent lớn |
| Retrieve parent section | Tìm child rồi tải section chứa nó | Cân bằng độ rộng và chi phí | Section có thể vẫn quá dài |
| Retrieve neighboring window | Tải child và các đoạn liền kề | Giữ ngữ cảnh cục bộ | Cần vị trí chunk ổn định |
| Hierarchical expansion | Mở rộng child → section → chapter theo nhu cầu | Linh hoạt với tài liệu lớn | Cần quản lý nhiều cấp ID |
| Multi-vector per parent | Tạo nhiều child embedding cho cùng parent | Tăng cơ hội tìm đúng ý | Cần deduplicate và nhóm parent |

Một lựa chọn thực tế là bắt đầu bằng child retrieval, sau đó mở rộng tới section. Chỉ tải toàn bộ parent khi tài liệu đủ ngắn hoặc câu hỏi thực sự cần toàn bộ nội dung.

## 4. Phân tách VectorStore và Parent Document Store

Không bắt buộc phải lưu parent content trong cùng vector database. Hai kho có trách nhiệm khác nhau:

| Thành phần | Dữ liệu | Truy cập chính |
|---|---|---|
| VectorStore | Child text, embedding, parent ID, version, offsets và metadata filter | Similarity search |
| ParentDocumentStore | Parent text hoặc section content, title, version, source và ACL | Fetch theo ID |
| Object storage | File gốc hoặc nội dung lớn | Fetch theo object key |
| Document catalog | Quan hệ parent–child, version, trạng thái và provenance | Quản lý vòng đời |

ParentDocumentStore có thể là:

- Spring Data JPA/JDBC repository.
- Document database.
- Object storage như S3-compatible storage.
- Content service nội bộ.
- Một hệ thống quản lý tài liệu có API đọc theo document ID và version.

VectorStore chỉ cần lưu một pointer ổn định để ứng dụng tìm parent. Tách parent content ra khỏi vector index giúp thay đổi cách lưu file mà không cần tạo lại embeddings nếu nội dung và chunk không thay đổi.

## 5. Metadata cần lưu trên child chunk

Mỗi child chunk nên có đủ metadata để xác định parent và vị trí của nó.

| Metadata key | Ví dụ | Mục đích |
|---|---|---|
| parentDocumentId | policy-042 | ID tài liệu cha |
| parentVersion | 7 | Phiên bản parent |
| tenantId | tenant-a | Phạm vi tenant |
| sourceId | policy-source-042 | Nguồn gốc tài liệu |
| sectionId | section-2 | Section chứa child |
| chunkIndex | 12 | Vị trí chunk trong section hoặc parent |
| startChar | 1840 | Offset bắt đầu trong nội dung chuẩn hóa |
| endChar | 2260 | Offset kết thúc |
| content_ref | docs/policy-042/v7 | Pointer tới nội dung parent |
| sourceType | policy | Phân loại nguồn |
| language | vi | Ngôn ngữ |
| aclGroup | compliance | Nhóm quyền nếu dùng policy filter |

Các key quan trọng nhất là parent ID, version và tenant/ACL scope. Section ID và offsets hỗ trợ mở rộng ngữ cảnh chính xác hơn.

### 5.1. Offset phải theo cùng một biểu diễn nội dung

Nếu lưu startChar/endChar, cần xác định offset được tính trên chuỗi nào:

- Nội dung raw hay nội dung đã chuẩn hóa?
- Sau khi bỏ header/footer hay trước khi bỏ?
- Sau khi chuẩn hóa newline hay trước?
- Theo UTF-16 code unit, Unicode code point hay byte offset?

Java `String.substring` dùng chỉ số UTF-16 code unit. Nếu offset được tính bằng byte UTF-8 hoặc code point, không thể dùng trực tiếp với `substring`. Hãy lưu offset theo đúng representation và quy ước của hệ thống tạo chunk.

Nếu nội dung có cấu trúc, sectionId và chunkIndex thường bền vững hơn offsets thuần túy. Có thể lưu cả hai để vừa định vị chính xác vừa hỗ trợ fallback.

### 5.2. ID ổn định

Child ID nên được tạo từ các thành phần ổn định, ví dụ:

~~~text
tenant / parentDocumentId / version / sectionId / chunkIndex
~~~

Không dùng vị trí ngẫu nhiên hoặc UUID mới mỗi lần ingest nếu muốn upsert idempotent. Khi nội dung hoặc chunking strategy thay đổi, version phải thay đổi để không ghi đè nhầm dữ liệu cũ.

## 6. Indexing pipeline

Quy trình ingest nên lưu parent trước, sau đó tạo child chunks và ghi vào vector store.

~~~text
Source file
    |
    v
Parse and normalize
    |
    v
Create canonical parent version
    |
    +----------------------+
    |                      |
    v                      v
Persist parent content   Build sections
                           |
                           v
                     Split into children
                           |
                           v
                  Add parent metadata/ref
                           |
                           v
                    EmbeddingModel
                           |
                           v
                      VectorStore
~~~

Các bước:

1. Đọc nguồn và tạo một representation chuẩn.
2. Xác định parent ID và version.
3. Lưu parent content hoặc section content vào ParentDocumentStore.
4. Chia parent thành sections nếu tài liệu có cấu trúc.
5. Chia section thành child chunks theo token/character budget.
6. Ghi parent ID, version, tenant, section, index và offsets vào metadata.
7. Gọi `VectorStore.add()` để tạo embedding cho child text.
8. Xác minh số lượng child đã ghi và trạng thái version.
9. Chỉ đánh dấu parent version là searchable khi parent và child index đã nhất quán.

Lưu parent trước khi ghi child giúp tránh trường hợp search trả về child nhưng parent chưa tồn tại. Với pipeline bất đồng bộ, cần trạng thái ingestion và cơ chế retry để xử lý trường hợp một phần child ghi thành công.

## 7. Ví dụ tạo child Document trong Spring AI

Spring AI dùng `Document` để chứa text và metadata. Ví dụ sau tạo một child chunk có pointer tới parent:

~~~java
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.document.DocumentMetadata;

public class ChildChunkFactory {

    public Document create(
            String childId,
            String text,
            String parentId,
            String parentVersion,
            String tenantId,
            String sectionId,
            int chunkIndex,
            int startChar,
            int endChar,
            String parentContentRef) {

        Map<String, Object> metadata = Map.of(
            "parentDocumentId", parentId,
            "parentVersion", parentVersion,
            "tenantId", tenantId,
            "sectionId", sectionId,
            "chunkIndex", chunkIndex,
            "startChar", startChar,
            "endChar", endChar,
            DocumentMetadata.CONTENT_REF.value(), parentContentRef
        );

        return new Document(childId, text, metadata);
    }
}
~~~

Đây là ví dụ dùng Spring AI 2.1.0, nơi `DocumentMetadata.CONTENT_REF` là metadata key chuẩn cho pointer tới nội dung ngoài vector store. Nếu dự án dùng phiên bản cũ hơn chưa có enum này, có thể dùng một key ứng dụng ổn định như `parentContentRef`.

Vì child có text thực, có thể ghi bằng:

~~~java
vectorStore.add(List.of(childDocument));
~~~

`add()` dùng EmbeddingModel của store để tạo embedding từ child text. Pointer không được Spring AI tự resolve khi search; ứng dụng đọc metadata rồi gọi ParentDocumentStore hoặc ContentStore.

Không dùng `upsert()` chỉ vì child có `CONTENT_REF`. Theo API hiện hành, `upsert()` dành cho trường hợp ứng dụng cung cấp sẵn embedding; một row không có text nhưng chỉ có pointer cũng cần upsert vì không có nội dung để `add()` embed.

## 8. Lưu parent content và version

Một abstraction nhỏ giúp ứng dụng không phụ thuộc trực tiếp vào loại storage:

~~~java
import java.util.Optional;

public interface ParentDocumentStore {

    Optional<ParentDocument> find(
        String tenantId,
        String parentDocumentId,
        String version
    );
}

public record ParentDocument(
    String id,
    String tenantId,
    String version,
    String title,
    String content,
    String sourceUri
) {}
~~~

Implementation có thể dùng JPA, JDBC hoặc object storage. Với nội dung lớn, record có thể chỉ chứa object key; khi fetch, repository tải file và trả về representation đã chuẩn hóa.

Việc fetch phải kiểm tra đồng thời tenant, parent ID và version. Không chỉ tìm theo parent ID vì có thể tồn tại nhiều version hoặc cùng ID ở các tenant khác nhau.

## 9. Truy xuất child chunks bằng VectorStoreRetriever

Tầng retrieval chỉ cần quyền đọc. Spring AI cung cấp `VectorStoreRetriever` để expose similarity search mà không cho service gọi add/delete.

Ví dụ:

~~~java
SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(20)
    .similarityThreshold(0.0)
    .build();

List<Document> childHits = vectorStoreRetriever.similaritySearch(request);
~~~

TopK ở đây là số child candidate. Nó thường lớn hơn số parent cuối cùng vì nhiều child có thể thuộc cùng một parent. Giá trị 20 chỉ là ví dụ; cần hiệu chỉnh theo corpus, chunk size và latency.

Nếu hệ thống multi-tenant, thêm metadata filter lấy từ security context:

~~~java
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

var tenantFilter = new FilterExpressionBuilder()
    .eq("tenantId", authenticatedTenantId)
    .build();

SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(20)
    .filterExpression(tenantFilter)
    .build();
~~~

Không lấy tenant ID hoặc ACL scope trực tiếp từ query text. Filter của child search phải dùng đúng phạm vi quyền mà parent store sẽ áp dụng khi fetch nội dung.

## 10. Nhóm child hits theo parent

Một query có thể trả về nhiều child thuộc cùng parent. Trước khi fetch parent, cần nhóm theo khóa gồm tenant, parent ID và version.

Ví dụ:

~~~java
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;

public class ParentHitGrouper {

    public Map<ParentKey, List<Document>> group(
            List<Document> childHits) {

        Map<ParentKey, List<Document>> grouped = new LinkedHashMap<>();

        for (Document child : childHits) {
            Map<String, Object> metadata = child.getMetadata();

            String tenantId = (String) metadata.get("tenantId");
            String parentId =
                (String) metadata.get("parentDocumentId");
            String version = (String) metadata.get("parentVersion");

            if (tenantId == null || parentId == null || version == null) {
                continue;
            }

            ParentKey key = new ParentKey(
                tenantId, parentId, version
            );

            grouped.computeIfAbsent(
                key, ignored -> new ArrayList<>()
            ).add(child);
        }

        return grouped;
    }

    public record ParentKey(
        String tenantId,
        String parentId,
        String version
    ) {}
}
~~~

Dùng `LinkedHashMap` giữ thứ tự parent xuất hiện lần đầu trong danh sách child hits. Nếu VectorStore trả về theo relevance order, parent có child hit xếp hạng cao sẽ được xét trước.

Trong production, không nên âm thầm bỏ qua metadata thiếu. Hãy ghi metric hoặc structured log cho child thiếu parent ID/version vì đây là lỗi dữ liệu ingestion. Ví dụ trên bỏ qua để minh họa; hệ thống có thể chọn reject request hoặc đưa record vào dead-letter workflow.

## 11. Mở rộng context từ parent

Có nhiều cách mở rộng sau khi đã xác định parent:

### 11.1. Lấy toàn bộ parent

Phù hợp khi parent là FAQ, policy ngắn hoặc một trang hướng dẫn có độ dài giới hạn.

Ưu điểm là đơn giản và giữ đủ nội dung. Nhược điểm là tốn token nếu parent dài, đồng thời có thể đưa vào prompt nhiều phần không liên quan.

### 11.2. Lấy section chứa child

Nếu parent có cấu trúc chương/section, child metadata nên có sectionId. Sau khi group theo parent, lấy section chứa child hit.

Cách này thường phù hợp với tài liệu kỹ thuật, quy trình, hợp đồng và chính sách. Nó giữ được tiêu đề và các đoạn cùng chủ đề mà không cần tải toàn bộ tài liệu.

### 11.3. Lấy cửa sổ lân cận

Nếu tài liệu được đánh số chunk tuần tự, lấy child hit cùng một số chunk trước và sau:

~~~text
Chunk 08  ─┐
Chunk 09   │
Chunk 10  ─┼─> Context window
Chunk 11  ─┤
Chunk 12  ─┘
           ^
      Matched child
~~~

Ví dụ lấy hai chunk trước và hai chunk sau. Số lượng lân cận là tham số cần đánh giá; ranh giới section có thể làm cửa sổ dừng sớm hơn để tránh trộn hai chủ đề.

### 11.4. Hợp nhất nhiều cửa sổ

Nếu một parent có nhiều child hits ở các vị trí khác nhau, tạo cửa sổ cho từng hit rồi hợp nhất các cửa sổ chồng lấn.

Ví dụ:

~~~text
Parent document
|------------------------------------------------------|
      [Window A]       [Window B]
       ^ hit 1          ^ hit 2

Nếu hai cửa sổ chồng lấn:
      [--------- merged window ---------]
~~~

Không nên lấy min(start) đến max(end) một cách mù quáng. Nếu hai hit ở rất xa nhau, thao tác đó có thể đưa gần như toàn bộ parent vào context. Hãy giữ nhiều cửa sổ riêng hoặc chọn section liên quan trong giới hạn token budget.

### 11.5. Mở rộng theo nhiều tầng

Với tài liệu rất dài:

1. Retrieve child chunk.
2. Fetch section cha.
3. Nếu section vẫn thiếu định nghĩa hoặc điều kiện, fetch chapter hoặc appendix được tham chiếu.
4. Dừng khi đủ bằng chứng hoặc đạt token budget.

Không cần mở rộng mọi kết quả lên toàn bộ parent. Có thể chọn mức mở rộng dựa trên độ dài parent, loại tài liệu và câu hỏi.

## 12. Tách ContextExpander thành một thành phần riêng

Cách mở rộng phụ thuộc định dạng tài liệu. Nên đặt logic này trong một abstraction riêng:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;

public interface ParentContextExpander {

    String expand(
        ParentDocument parent,
        List<Document> matchedChildren,
        int tokenBudget
    );
}
~~~

Implementation có thể:

- Tải section theo sectionId.
- Dùng startChar/endChar để tạo cửa sổ.
- Lấy các sibling chunk theo chunkIndex.
- Hợp nhất cửa sổ chồng lấn.
- Giới hạn số token và giữ tiêu đề/heading.
- Trả về các source spans để tạo citation.

Không cần dùng một thuật toán duy nhất cho mọi corpus. Tài liệu pháp lý nên ưu tiên điều khoản và heading; tài liệu API nên ưu tiên endpoint cùng request/response; log hoặc transcript có thể mở rộng theo khoảng thời gian.

## 13. Ví dụ ParentContextRetriever ở tầng ứng dụng

Ví dụ dưới đây ghép các thành phần: tìm child, nhóm theo parent, fetch đúng version và gọi expander.

~~~java
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStoreRetriever;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;
import org.springframework.stereotype.Service;

@Service
public class ParentContextRetriever {

    private final VectorStoreRetriever childRetriever;
    private final ParentDocumentStore parentStore;
    private final ParentContextExpander contextExpander;

    public ParentContextRetriever(
            VectorStoreRetriever childRetriever,
            ParentDocumentStore parentStore,
            ParentContextExpander contextExpander) {
        this.childRetriever = childRetriever;
        this.parentStore = parentStore;
        this.contextExpander = contextExpander;
    }

    public List<ParentContext> retrieve(
            String question,
            String authenticatedTenantId,
            int childTopK,
            int contextTokenBudget) {

        var tenantFilter = new FilterExpressionBuilder()
            .eq("tenantId", authenticatedTenantId)
            .build();

        SearchRequest request = SearchRequest.builder()
            .query(question)
            .topK(childTopK)
            .filterExpression(tenantFilter)
            .build();

        List<Document> childHits =
            childRetriever.similaritySearch(request);

        Map<ParentKey, List<Document>> grouped =
            groupByParent(childHits, authenticatedTenantId);

        List<ParentContext> contexts = new ArrayList<>();

        for (Map.Entry<ParentKey, List<Document>> entry
                : grouped.entrySet()) {

            ParentKey key = entry.getKey();

            ParentDocument parent = parentStore.find(
                key.tenantId(),
                key.parentId(),
                key.version()
            ).orElseThrow(() ->
                new IllegalStateException(
                    "Parent document version is missing"
                )
            );

            String expanded = contextExpander.expand(
                parent,
                List.copyOf(entry.getValue()),
                contextTokenBudget
            );

            contexts.add(new ParentContext(
                parent.id(),
                parent.version(),
                parent.title(),
                expanded,
                List.copyOf(entry.getValue())
            ));
        }

        return List.copyOf(contexts);
    }

    private Map<ParentKey, List<Document>> groupByParent(
            List<Document> childHits,
            String authenticatedTenantId) {

        Map<ParentKey, List<Document>> grouped =
            new LinkedHashMap<>();

        for (Document child : childHits) {
            Map<String, Object> metadata = child.getMetadata();

            String tenantId = (String) metadata.get("tenantId");
            String parentId =
                (String) metadata.get("parentDocumentId");
            String version = (String) metadata.get("parentVersion");

            if (!authenticatedTenantId.equals(tenantId)
                    || parentId == null
                    || version == null) {
                continue;
            }

            ParentKey key = new ParentKey(
                tenantId, parentId, version
            );

            grouped.computeIfAbsent(
                key, ignored -> new ArrayList<>()
            ).add(child);
        }

        return grouped;
    }

    public record ParentKey(
        String tenantId,
        String parentId,
        String version
    ) {}

    public record ParentContext(
        String parentId,
        String version,
        String title,
        String expandedContent,
        List<Document> matchedChildren
    ) {}
}
~~~

Đây là orchestration do ứng dụng định nghĩa. `ParentDocumentStore`, `ParentContextExpander`, `ParentKey` và `ParentContext` là kiểu của ứng dụng, không phải class có sẵn của Spring AI.

Trong production, cần bổ sung giới hạn số parent, timeout cho parent fetch, xử lý parent version đã bị xóa, metric cho expansion và chính sách partial failure. Nếu một parent không tải được, không được âm thầm thay bằng nội dung của version mới hơn vì điều đó có thể làm lệch bằng chứng mà child hit đại diện.

## 14. Dùng DocumentMetadata.CONTENT_REF

Spring AI 2.1.0 bổ sung `DocumentMetadata.CONTENT_REF`, một metadata key chuẩn để lưu pointer tới nội dung được giữ bên ngoài vector store.

Một child chunk vẫn có text nên có thể được ghi bằng `VectorStore.add()`:

~~~java
Document child = Document.builder()
    .id(childId)
    .text(chunkText)
    .metadata("parentDocumentId", parentId)
    .metadata("parentVersion", parentVersion)
    .metadata(
        DocumentMetadata.CONTENT_REF.value(),
        parentContentReference
    )
    .build();

vectorStore.add(List.of(child));
~~~

Sau similarity search, ứng dụng đọc pointer:

~~~java
List<Document> childHits =
    vectorStore.similaritySearch(request);

for (Document hit : childHits) {
    String contentRef = (String) hit.getMetadata().get(
        DocumentMetadata.CONTENT_REF.value()
    );

    ParentDocument parent = parentContentStore.fetch(
        authenticatedTenantId,
        contentRef
    );
}
~~~

Điểm cần nhớ:

- `CONTENT_REF` chỉ là metadata pointer.
- Spring AI không tự fetch hoặc validate nội dung được trỏ tới.
- Ứng dụng chịu trách nhiệm resolve pointer.
- Parent content có thể nằm trong database, S3-compatible storage hoặc content service.
- Nếu child vẫn có text, dùng `add()` để Spring AI tạo embedding.
- Nếu vector row không có text và chỉ trỏ tới media/content bên ngoài, cần cung cấp embedding bằng `upsert()` theo API và capability của store.

Với backend chỉ trả về các metadata field được khai báo trong index, phải bảo đảm pointer field được cấu hình để đọc lại. Tài liệu Spring AI nêu Redis là ví dụ cần khai báo `content_ref` trong metadata fields của store. Các provider khác cũng có thể có quy tắc metadata riêng.

Nếu dùng Spring AI trước 2.1.0, có thể định nghĩa custom metadata key như `parentContentRef`; không cần tự tạo enum framework.

## 15. Xây dựng cửa sổ ngữ cảnh bằng offsets

Nếu ingestion lưu startChar/endChar trên child, expander có thể tìm vùng nội dung cần lấy trong parent.

Nguyên tắc:

1. Lấy offset của tất cả child hits cùng parent.
2. Mở rộng mỗi khoảng bằng một margin phù hợp.
3. Giới hạn khoảng theo ranh giới section.
4. Sắp xếp các khoảng theo vị trí trong parent.
5. Hợp nhất các khoảng chồng lấn hoặc gần nhau.
6. Chọn các khoảng theo relevance và token budget.
7. Giữ title, heading và citation location.

Ví dụ:

~~~java
public record TextWindow(int start, int end) {}

public List<TextWindow> mergeWindows(
        List<Document> hits,
        int parentLength,
        int margin) {

    List<TextWindow> windows = new ArrayList<>();

    for (Document hit : hits) {
        Map<String, Object> metadata = hit.getMetadata();

        int start = ((Number) metadata.get("startChar")).intValue();
        int end = ((Number) metadata.get("endChar")).intValue();

        int expandedStart = Math.max(0, start - margin);
        int expandedEnd = Math.min(parentLength, end + margin);

        windows.add(new TextWindow(expandedStart, expandedEnd));
    }

    windows.sort(Comparator.comparingInt(TextWindow::start));

    List<TextWindow> merged = new ArrayList<>();

    for (TextWindow current : windows) {
        if (merged.isEmpty()) {
            merged.add(current);
            continue;
        }

        TextWindow previous = merged.get(merged.size() - 1);

        if (current.start() <= previous.end()) {
            merged.set(
                merged.size() - 1,
                new TextWindow(
                    previous.start(),
                    Math.max(previous.end(), current.end())
                )
            );
        }
        else {
            merged.add(current);
        }
    }

    return merged;
}
~~~

Đây là thuật toán minh họa; production code cần validate offset, xử lý metadata thiếu và cắt theo section boundary. Nếu các window xa nhau, giữ chúng tách biệt để không kéo cả đoạn nội dung không liên quan vào context.

Margin không nên là một con số cố định cho mọi loại tài liệu. Có thể tính theo token budget, số câu, paragraph boundary hoặc cấu trúc heading.

## 16. Chọn parent và xếp hạng kết quả

Một parent có thể có nhiều child hits. Có một số cách xếp hạng parent:

- **Best child rank:** dùng vị trí của child tốt nhất trong parent.
- **Best similarity:** dùng similarity tốt nhất nếu score được provider cung cấp và semantics rõ ràng.
- **Aggregate score:** kết hợp một vài child score hoặc rank.
- **Section coverage:** ưu tiên parent có nhiều section liên quan khi câu hỏi cần tổng hợp.

Không nên cộng điểm của mọi child một cách máy móc. Parent có nhiều chunk hơn sẽ có nhiều cơ hội nhận điểm, kể cả khi chỉ có một phần nhỏ liên quan.

Một quy tắc dễ kiểm soát là giữ thứ tự parent theo child hit tốt nhất, sau đó giới hạn số parent và số context window cho mỗi parent. Nếu dùng aggregate score, cần benchmark để tránh ưu tiên tài liệu dài chỉ vì nó tạo ra nhiều chunk.

Nếu vector store trả metadata distance, cần biết distance càng thấp hay similarity càng cao theo provider. Không so sánh score thô giữa các store hoặc metric khác nhau nếu chưa chuẩn hóa.

## 17. Deduplicate và tránh lặp nội dung

Một parent có thể được truy xuất nhiều lần qua các child chunks khác nhau. Trước khi gửi context cho LLM:

- Nhóm theo tenant + parent ID + version.
- Loại child trùng ID.
- Hợp nhất các window chồng lấn.
- Tránh thêm lại section đã được parent khác bao phủ.
- Giữ nhiều vùng riêng nếu chúng chứa bằng chứng khác nhau.
- Ghi nguồn và vị trí của từng vùng để citation.

Không loại toàn bộ các child hits khác nhau chỉ vì chúng cùng parent. Hai đoạn trong một policy có thể trả lời hai phần khác nhau của câu hỏi.

## 18. Bảo mật và authorization khi fetch parent

Vector search filter là bước đầu, không phải ranh giới bảo mật duy nhất. Sau khi có child hits, ứng dụng phải kiểm tra quyền trước khi tải parent content.

Các nguyên tắc:

1. Lấy tenant và principal từ security context đã xác thực.
2. Áp dụng tenant/ACL filter trong child search.
3. Fetch parent bằng tenant + parent ID + version.
4. ParentDocumentStore phải kiểm tra ACL độc lập.
5. Nếu dùng content_ref là URL hoặc object key, chỉ cho phép bucket/prefix hoặc host đã được cấu hình.
6. Không fetch arbitrary URL do metadata không tin cậy cung cấp.
7. Không log nội dung parent hoặc pointer nhạy cảm.
8. Citation endpoint cũng phải kiểm tra quyền trước khi trả nguồn.

Nếu child có quyền truy cập nhưng parent đã đổi ACL, parent fetch phải từ chối. Không dùng metadata từ vector store như nguồn xác thực cuối cùng vì ACL có thể thay đổi sau lần ingest.

## 19. Versioning và nhất quán giữa parent với child

Parent và child phải thuộc cùng một version. Nếu parent content thay đổi nhưng vector index vẫn giữ child cũ, hệ thống có thể trả đoạn cũ rồi mở rộng sang parent mới, tạo context mâu thuẫn.

Một quy trình cập nhật an toàn:

1. Tạo parent version mới.
2. Lưu parent content bất biến theo version.
3. Tạo child chunks từ đúng representation đó.
4. Ghi child metadata chứa parentVersion.
5. Ghi vector cho version mới.
6. Xác minh số child và truy vấn mẫu.
7. Đổi active version trong document catalog.
8. Khi reader đã chuyển sang version mới, retire child và parent version cũ theo retention policy.

Có thể dùng outbox hoặc job state để đảm bảo parent persistence và vector indexing được retry. Không đánh dấu version active trước khi parent và child đã sẵn sàng.

Nếu cần rollback, giữ version cũ trong thời gian được quy định. Không cập nhật nội dung tại cùng parent ID mà không có version nếu child index có thể vẫn tham chiếu dữ liệu cũ.

## 20. Xử lý parent lớn và token budget

Context expansion có thể làm tăng đáng kể lượng token đưa vào LLM. Cần đặt giới hạn ở nhiều cấp:

- Số child candidate.
- Số parent tối đa.
- Số section hoặc window trên mỗi parent.
- Token budget cho một parent.
- Tổng token budget cho toàn bộ context.
- Số citation tối đa.

Ví dụ một request có budget 8.000 token cho retrieved context. Có thể phân bổ:

| Thành phần | Budget minh họa |
|---|---:|
| Parent/section quan trọng nhất | 3.000 |
| Parent thứ hai | 2.000 |
| Các window bổ sung | 2.000 |
| Tiêu đề, citation và metadata hiển thị | 1.000 |

Đây chỉ là cách phân bổ minh họa. Budget thực tế phụ thuộc context window của chat model, độ dài câu hỏi, system prompt và phần token dành cho câu trả lời.

Nếu parent quá lớn, chia thành section trước khi fetch hoặc dùng một bước retrieval thứ hai để tìm section liên quan trong parent. Không cắt chuỗi tùy ý làm mất heading hoặc câu điều kiện.

## 21. Kết hợp parent expansion với RAG

Sau khi tạo ParentContext, tầng RAG nên giữ nguồn và vị trí của bằng chứng:

~~~text
User question
      |
      v
Child vector search
      |
      v
Group by parent/version
      |
      v
Fetch parent sections/windows
      |
      v
Deduplicate and token budget
      |
      v
Build context with source markers
      |
      v
ChatModel
      |
      v
Answer + citations
~~~

Ví dụ format context:

~~~text
[Source: policy-042, version 7, Section 2.1]
...nội dung section mở rộng...

[Matched child: chunk 12, chars 1840-2260]
...đoạn trực tiếp khớp câu hỏi...

[Source: runbook-018, version 3, Section 4]
...nội dung section mở rộng...
~~~

Nên giữ matched child và expanded context riêng trong DTO. Khi câu trả lời cần trích dẫn, ứng dụng có thể chỉ ra đoạn trực tiếp khớp và phần ngữ cảnh được mở rộng. Không gắn toàn bộ parent vào citation của một child nếu không thể xác định chính xác nguồn bằng chứng.

## 22. Khi nào cần truy xuất lại trong parent?

Có thể có parent chứa nhiều section nhưng child search chỉ tìm được một đoạn. Nếu câu hỏi có nhiều phần, một lượt parent expansion có thể chưa đủ.

Một chiến lược hai bước:

1. Child retrieval tìm parent và section ban đầu.
2. Dùng câu hỏi hoặc sub-question tìm kiếm trong nội dung parent đã xác định để lấy thêm section liên quan.

Cần giới hạn truy vấn bước hai trong tập parent đã được xác thực. Không mở rộng thành một vector search toàn corpus lần nữa nếu không có lý do, vì điều đó có thể đưa vào context nhiều parent không liên quan.

Với câu hỏi tổng hợp, có thể tách thành các sub-question rồi retrieve child riêng cho từng phần. Sau đó hợp nhất parent sections và deduplicate.

## 23. Hiệu năng và caching

Parent fetch có thể là một round trip riêng sau vector search. Một số biện pháp:

- Batch fetch nhiều parent IDs thay vì gọi repository tuần tự từng ID.
- Cache parent theo tenant + ID + version.
- Cache section theo section ID và version.
- Chỉ tải content khi parent có ít nhất một child hit hợp lệ.
- Dùng object storage range read nếu định dạng và layout cho phép.
- Giới hạn concurrency khi fetch nhiều parent.
- Đo riêng child search latency và parent expansion latency.

Cache key phải chứa tenant và version. Cache chỉ theo parent ID có thể trả nội dung của tenant hoặc version khác nếu ID không global unique.

Không cache parent content vô thời hạn khi ACL có thể thay đổi. Có thể dùng TTL ngắn, invalidation theo version hoặc policy version.

## 24. Đánh giá chất lượng parent expansion

Đánh giá cả hai tầng:

### 24.1. Child retrieval

- Recall@k: có tìm được chunk chứa bằng chứng không?
- MRR: chunk liên quan đầu tiên xuất hiện ở vị trí nào?
- nDCG@k: ranking child có ưu tiên bằng chứng quan trọng không?

### 24.2. Parent expansion

- Parent recall: parent chứa bằng chứng có được tải không?
- Context precision: bao nhiêu phần context mở rộng thực sự liên quan?
- Context coverage: điều kiện/ngoại lệ cần thiết có nằm trong context không?
- Duplicate ratio: có nhiều vùng lặp không?
- Token expansion ratio: context cuối dài gấp bao nhiêu lần child hits?
- Parent fetch latency: thời gian tải parent/section.
- Missing-parent rate: child trỏ tới parent không còn tồn tại.

### 24.3. End-to-end RAG

- Answer groundedness.
- Citation correctness.
- Completeness của câu trả lời.
- Tỷ lệ hallucination do thiếu ngữ cảnh.
- Latency tổng.
- Token cost.

Một cấu hình có thể cải thiện context coverage nhưng làm token cost tăng mạnh. Cần so sánh child-only, full-parent và section/window expansion trên cùng bộ câu hỏi có nhãn.

## 25. Những lỗi thường gặp

### 25.1. Child chunk không có parent ID

Search trả về child nhưng ứng dụng không biết tải tài liệu cha nào. Bắt buộc ghi parent ID/version vào metadata khi ingest.

### 25.2. Parent ID có nhưng parent store không có nội dung

Có thể parent chưa được lưu, bị xóa sớm hoặc ingestion thất bại một phần. Kiểm tra trạng thái version và retry job.

### 25.3. Parent content đã đổi version

Child thuộc version cũ nhưng parent fetch lấy bản mới. Lưu parentVersion và fetch đúng version bất biến.

### 25.4. Lấy toàn bộ parent quá lớn

Context vượt budget và làm loãng bằng chứng. Mở rộng theo section, window hoặc hierarchical retrieval.

### 25.5. Gộp hai hit xa nhau thành một window khổng lồ

Dùng nhiều window riêng và hợp nhất khi chồng lấn; đặt giới hạn token cho mỗi parent.

### 25.6. Chỉ deduplicate theo parent ID

Có thể làm mất hai đoạn bằng chứng khác nhau trong cùng tài liệu. Deduplicate theo child ID/window và chỉ group parent để fetch.

### 25.7. Tin content_ref mà không kiểm tra quyền

Pointer có thể trỏ tới dữ liệu ngoài tenant hoặc URL không an toàn. Resolve qua repository/service có authorization và allowlist.

### 25.8. Dùng filter của child search nhưng bỏ qua khi fetch parent

Có thể trả nội dung mà user không được phép xem. Parent store phải kiểm tra quyền độc lập.

### 25.9. Coi CONTENT_REF là tính năng tự fetch của Spring AI

Spring AI lưu pointer dưới dạng metadata nhưng không tự đọc nội dung đích. Ứng dụng phải tự triển khai resolver.

### 25.10. Không có chiến lược khi parent fetch lỗi

Không nên thay parent version hoặc bỏ qua lỗi mà không ghi nhận. Có thể bỏ parent đó khỏi context và ghi metric, hoặc trả lỗi retrieval tùy yêu cầu nghiệp vụ.

## 26. Runbook triển khai

1. Xác định parent unit: whole document, chapter hay section.
2. Chọn child chunking strategy theo cấu trúc và embedding model.
3. Thiết kế stable parent ID, version và child ID.
4. Lưu parent content trong ParentDocumentStore.
5. Ghi parent ID/version, tenant, section, chunk index và offsets vào child metadata.
6. Ghi child bằng VectorStore.add().
7. Chạy similarity search và xác minh child metadata được trả về.
8. Nhóm hits theo tenant + parent ID + version.
9. Fetch parent/section đúng version và kiểm tra ACL.
10. Mở rộng bằng section hoặc context windows.
11. Hợp nhất window chồng lấn và giữ các vùng độc lập.
12. Áp dụng token budget và citation markers.
13. Benchmark child-only, full-parent và window expansion.
14. Kiểm thử version update, delete, partial failure và parent missing.
15. Theo dõi parent fetch latency, missing-parent rate, token expansion và citation quality.

## 27. Checklist production

- [ ] Đã xác định parent là whole document, chapter hay section.
- [ ] Mỗi child có parentDocumentId và parentVersion ổn định.
- [ ] Có tenant/ACL metadata trên child.
- [ ] Có sectionId, chunkIndex hoặc offsets để mở rộng chính xác.
- [ ] Offset được tính trên representation chuẩn hóa và có quy ước rõ.
- [ ] Parent content được lưu trước khi child trở thành searchable.
- [ ] Child chunks được ghi với ID ổn định để retry idempotent.
- [ ] VectorStore trả lại đủ metadata cần thiết để resolve parent.
- [ ] Nếu dùng CONTENT_REF, ứng dụng có resolver riêng.
- [ ] Parent fetch kiểm tra tenant, ACL, ID và version.
- [ ] Pointer tới object storage được giới hạn theo allowlist.
- [ ] Child search dùng topK phù hợp và filter từ security context.
- [ ] Nhiều child cùng parent được group trước khi fetch.
- [ ] Các child evidence khác nhau không bị loại chỉ vì chung parent.
- [ ] Parent lớn được mở rộng theo section/window thay vì luôn tải toàn bộ.
- [ ] Window chồng lấn được merge và window xa nhau giữ riêng.
- [ ] Context có token budget và citation/source markers.
- [ ] Có xử lý parent missing, version mismatch và partial failure.
- [ ] Update parent có quy trình versioning và switch active version.
- [ ] Có cache key chứa tenant và version nếu caching parent.
- [ ] Đã đo parent recall, context precision, token expansion và latency.
- [ ] Đã kiểm thử quyền truy cập ở cả vector search và parent fetch.

## 28. Ghi nhớ

- Child chunk nhỏ giúp embedding tập trung vào một ý; parent context bổ sung điều kiện, định nghĩa và quan hệ xung quanh.
- Spring AI cung cấp VectorStoreRetriever/SearchRequest cho child similarity search; parent lookup và expansion là orchestration ở tầng ứng dụng.
- Lưu parent ID, version, tenant và section/chunk position trong metadata của child.
- Spring AI 2.1.0 có DocumentMetadata.CONTENT_REF để lưu pointer tới nội dung bên ngoài; framework không tự resolve pointer.
- Child có text thực có thể dùng VectorStore.add(); chỉ dùng upsert khi ứng dụng cung cấp embedding hoặc row không có text để embed.
- Nhóm child hits theo tenant + parent ID + version trước khi fetch.
- Chọn full parent, section hoặc neighboring window theo độ dài và cấu trúc tài liệu.
- Hợp nhất window chồng lấn nhưng không gộp các hit xa nhau thành một context quá lớn.
- Parent fetch phải kiểm tra ACL và version độc lập với filter của vector search.
- Giữ matched child, expanded context và citation location để câu trả lời có thể truy vết.
- Đánh giá cả child recall, parent/context coverage, token cost và end-to-end answer quality.

## Tài liệu tham khảo

- [Spring AI Reference – Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI Reference – Vector Store API](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/rag/vector-store/index.html)
- [Spring AI API – DocumentMetadata](https://docs.spring.io/spring-ai/docs/current-SNAPSHOT/api/org/springframework/ai/document/DocumentMetadata.html)
- [Spring AI Reference – Metadata Filters](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/rag/vector-store/filters.html)
- [Spring AI Reference – Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)

Các API, metadata field và filter capabilities có thể khác theo phiên bản Spring AI và provider VectorStore. Hãy kiểm tra BOM cùng backend implementation của dự án, đặc biệt khả năng lưu/trả metadata và hỗ trợ filter, trước khi triển khai parent expansion trên dữ liệu production.

