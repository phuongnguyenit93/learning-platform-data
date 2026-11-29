# Tách dữ liệu nghiệp vụ chuẩn khỏi bản sao phục vụ tìm kiếm

Trong một ứng dụng có tìm kiếm ngữ nghĩa, dữ liệu nghiệp vụ và dữ liệu trong vector store phục vụ hai mục đích khác nhau. Dữ liệu nghiệp vụ là nguồn chuẩn (*source of truth*): nơi quản lý trạng thái hiện tại, quyền sở hữu, giao dịch và quy tắc nghiệp vụ. Dữ liệu trong vector store là bản sao được tạo ra để tìm kiếm: nội dung đã chọn lọc, chia thành chunk, gắn metadata và chuyển thành embedding.

Với module `SPRING_AI_EMBEDDINGS_VECTOR_STORE`, cần thiết kế rõ ranh giới này trước khi tích hợp `Document` và `VectorStore`. Vector store giúp tìm các đoạn nội dung liên quan nhanh hơn; nó không nên trở thành nơi quyết định trạng thái đơn hàng, quyền truy cập, giá sản phẩm hay trạng thái phê duyệt của hồ sơ. Khi có kết quả tìm kiếm, ứng dụng dùng định danh nguồn để đọc dữ liệu chuẩn và áp dụng quy tắc nghiệp vụ hiện tại.

## 1. Vì sao cần tách dữ liệu chuẩn và bản sao tìm kiếm?

Hãy xét một hệ thống quản lý tài liệu nội bộ. Một tài liệu có thể có tiêu đề, nội dung, người sở hữu, trạng thái phê duyệt, phạm vi chia sẻ, phiên bản và thời điểm cập nhật. Những trường này có ý nghĩa nghiệp vụ và được quản lý trong cơ sở dữ liệu chính hoặc hệ thống quản lý tài liệu.

Để tìm kiếm ngữ nghĩa, ứng dụng trích xuất một phần nội dung, chia thành nhiều chunk, tạo embedding rồi lưu vào vector store. Mỗi chunk mang `sourceId`, `revision`, `chunkIndex`, `tenantId` hoặc các thuộc tính cần thiết khác để tìm kiếm và truy ngược nguồn.

Hai mô hình dữ liệu khác nhau về mục tiêu:

| Khía cạnh | Dữ liệu nghiệp vụ chuẩn | Bản sao phục vụ tìm kiếm |
|---|---|---|
| Mục đích | Quản lý trạng thái và quy tắc nghiệp vụ. | Tìm ứng viên liên quan theo ngữ nghĩa. |
| Nơi lưu | CSDL nghiệp vụ, hệ thống quản lý tài liệu hoặc dịch vụ sở hữu dữ liệu. | Vector store như PGvector thông qua Spring AI `VectorStore`. |
| Dữ liệu chính | Bản ghi đầy đủ, quan hệ, trạng thái, lịch sử và quyền sở hữu. | Văn bản được chọn, chunk, embedding và metadata truy xuất. |
| Cập nhật | Theo giao dịch và quy tắc nghiệp vụ. | Theo sự kiện hoặc quy trình đồng bộ từ nguồn chuẩn. |
| Độ nhất quán | Thường được kiểm soát trong giao dịch của hệ thống sở hữu dữ liệu. | Có thể trễ so với nguồn chuẩn; thường là eventual consistency. |
| Quyết định nghiệp vụ | Có thẩm quyền quyết định. | Chỉ cung cấp ứng viên và thông tin tham chiếu. |
| Có thể tạo lại? | Không thể tùy ý tái tạo nếu đây là dữ liệu gốc. | Có thể xây dựng lại từ nguồn chuẩn và cấu hình indexing. |

Nếu lưu toàn bộ trạng thái nghiệp vụ trực tiếp trong vector store, ứng dụng sẽ khó bảo đảm cập nhật nhất quán, khó áp dụng transaction và dễ trả về dữ liệu cũ. Ngược lại, nếu chỉ có dữ liệu chuẩn mà không có bản sao tìm kiếm, việc tìm kiếm theo ngữ nghĩa trên tập văn bản lớn có thể tốn nhiều thời gian và tài nguyên.

## 2. Kiến trúc hai lớp dữ liệu

Một kiến trúc phổ biến có một hệ thống sở hữu dữ liệu và một pipeline tạo search projection. Pipeline đọc bản ghi chuẩn, chọn trường được phép tìm kiếm, chuẩn hóa nội dung, chunking, tạo embedding và cập nhật vector store.

```mermaid
flowchart TD
    A["API / nghiệp vụ"] --> B["CSDL nghiệp vụ: nguồn chuẩn"]
    B --> C["Outbox / sự kiện thay đổi"]
    C --> D["Indexing worker"]
    D --> E["Đọc snapshot dữ liệu chuẩn"]
    E --> F["Chọn trường và chuẩn hóa nội dung"]
    F --> G["Chunking + metadata"]
    G --> H["EmbeddingModel"]
    H --> I["VectorStore: search projection"]
    Q["Câu hỏi người dùng"] --> R["VectorStore similarity search"]
    I --> R
    R --> S["sourceId + chunk + score"]
    S --> T["Đọc lại nguồn chuẩn"]
    T --> U["Kiểm tra trạng thái và quyền hiện tại"]
    U --> V["Kết quả cho ứng dụng"]
```

Trong kiến trúc này:

- CSDL nghiệp vụ giữ bản ghi đầy đủ và chịu trách nhiệm về trạng thái hiện tại.
- Outbox hoặc cơ chế phát sự kiện thông báo bản ghi đã được tạo, cập nhật, xóa hoặc đổi quyền.
- Indexing worker chuyển thay đổi thành các chunk và embedding.
- Vector store giữ bản sao tối ưu cho truy xuất.
- Ứng dụng dùng `sourceId` từ kết quả tìm kiếm để lấy lại bản ghi chuẩn và xác minh quyền trước khi hiển thị hoặc đưa nội dung vào bước xử lý tiếp theo.

Đây là mô hình *read projection*: bản sao được tối ưu cho một kiểu truy vấn cụ thể. Nếu cách chunking hoặc embedding thay đổi, bạn có thể xây dựng lại projection từ nguồn chuẩn mà không phải sửa dữ liệu nghiệp vụ.

## 3. Thiết kế dữ liệu chuẩn và search projection

### 3.1. Ví dụ bản ghi nghiệp vụ chuẩn

Giả sử hệ thống quản lý tài liệu có entity sau:

```java
import java.time.Instant;

public record KnowledgeArticle(
    String id,
    String title,
    String body,
    String tenantId,
    String ownerId,
    String status,
    long revision,
    boolean searchable,
    Instant updatedAt
) {}
```

`KnowledgeArticle` đại diện cho dữ liệu do nghiệp vụ sở hữu. Các trường như `status`, `ownerId`, `searchable` và `revision` phải được cập nhật qua quy tắc nghiệp vụ. Ví dụ, tài liệu ở trạng thái `DRAFT` có thể không được phép xuất hiện trong tìm kiếm chung; tài liệu bị thu hồi quyền phải biến mất khỏi kết quả có thể truy cập.

### 3.2. Ví dụ search projection

Khi lập chỉ mục, ứng dụng chỉ chọn những thông tin cần cho retrieval:

```text
SearchChunk
  id: article-42:v7:chunk-003
  text: "PGvector hỗ trợ lưu vector và truy vấn tương đồng..."
  metadata:
    sourceId: article-42
    sourceRevision: 7
    chunkIndex: 3
    tenantId: tenant-a
    category: engineering
    visibility: internal
    contentHash: 8d1...
    chunkerVersion: chunker-v2
    embeddingModel: model-name-and-revision
```

Đây là bản chiếu có thể thay đổi theo chiến lược tìm kiếm. Nó không cần chứa toàn bộ entity, lịch sử giao dịch, quan hệ kế toán hoặc các trường không dùng để tìm kiếm.

### 3.3. Vai trò của Spring AI Document

`Document` trong Spring AI là đối tượng mang nội dung văn bản và metadata để đưa vào `VectorStore`. Nó là representation phục vụ luồng AI/search, không đồng nghĩa với entity nghiệp vụ của ứng dụng.

```java
import java.util.Map;

import org.springframework.ai.document.Document;

public Document toSearchDocument(
        KnowledgeArticle article,
        int chunkIndex,
        String chunkText) {

    String chunkId = article.id()
        + ":v" + article.revision()
        + ":chunk-" + chunkIndex;

    Map<String, Object> metadata = Map.of(
        "sourceId", article.id(),
        "sourceRevision", article.revision(),
        "chunkIndex", chunkIndex,
        "tenantId", article.tenantId(),
        "category", "engineering"
    );

    return new Document(chunkId, chunkText, metadata);
}
```

Trong ví dụ, ID của chunk có thể tái tạo từ ID nguồn, revision và vị trí chunk. ID ổn định giúp worker nhận diện bản ghi cần thay thế hoặc xóa. Nếu chiến lược chunking có thể làm thay đổi thứ tự hoặc ranh giới đoạn, hãy thêm version của chunker hoặc content hash vào định danh để tránh nhầm chunk cũ với chunk mới.

Chỉ đưa metadata cần cho truy xuất vào `Document`. Ví dụ, `sourceId` dùng để lấy lại bản ghi chuẩn; `tenantId` và `visibility` có thể dùng làm filter; `sourceRevision` giúp phát hiện kết quả cũ. Không đưa mật khẩu, token, secret hoặc dữ liệu cá nhân không cần thiết vào nội dung embedding hay metadata.

## 4. Không dùng vector store làm nguồn chuẩn

Vector store có thể lưu văn bản, metadata và embedding, nhưng những dữ liệu đó là bản sao. Có một số lý do kỹ thuật và nghiệp vụ để không dùng nó thay thế CSDL chuẩn:

1. **Giao dịch nghiệp vụ:** cập nhật trạng thái, số dư, giá, quyền sở hữu hoặc quan hệ giữa các entity cần transaction và ràng buộc phù hợp.
2. **Độ trễ đồng bộ:** search projection có thể chưa nhận sự kiện mới nhất, nên nội dung và metadata có thể cũ.
3. **Mất thông tin:** projection thường chỉ giữ một phần nội dung hoặc chunk, không phải toàn bộ dữ liệu nguồn.
4. **Khả năng tái tạo:** index có thể được xóa và xây dựng lại từ nguồn chuẩn khi thay model hoặc chunker.
5. **Quyền và trạng thái:** kết quả vector không tự chứng minh người dùng hiện tại còn quyền đọc bản ghi đó.

Ví dụ, người dùng tìm thấy một tài liệu có vẻ liên quan. Vector store trả `sourceId=article-42`, nhưng tài liệu vừa bị chuyển sang `ARCHIVED` hoặc quyền truy cập vừa bị thu hồi. Ứng dụng cần đọc lại bản ghi chuẩn, kiểm tra trạng thái và quyền hiện tại, rồi mới quyết định có hiển thị nội dung hay không.

Vì vậy, hãy xem kết quả vector search là danh sách ứng viên. Đối với thông tin có tính quyết định như giá hiện hành, trạng thái thanh toán, tồn kho, trạng thái phê duyệt hoặc quyền truy cập, luôn đọc nguồn có thẩm quyền tại thời điểm xử lý.

## 5. Đồng bộ nguồn chuẩn sang vector store

Khi dữ liệu nguồn thay đổi, search projection phải được cập nhật. Có ba cách phổ biến, với mức độ phức tạp và bảo đảm khác nhau.

### 5.1. Ghi đồng thời hai nơi (dual write)

Một service cập nhật CSDL nghiệp vụ rồi gọi `VectorStore.add` trong cùng luồng request. Cách này dễ triển khai cho demo hoặc dữ liệu ít quan trọng, nhưng hai hệ thống không nằm trong cùng một transaction phân tán. Nếu CSDL commit thành công nhưng vector store lỗi, hai nơi sẽ lệch nhau. Nếu vector store cập nhật thành công nhưng transaction nghiệp vụ rollback, search projection lại chứa dữ liệu chưa được chấp nhận.

Không nên xem hai lệnh gọi liên tiếp là một giao dịch nguyên tử. Nếu dùng dual write, cần có trạng thái đồng bộ, retry và cơ chế đối soát; khi độ tin cậy quan trọng, nên chuyển sang outbox hoặc CDC.

### 5.2. Transactional outbox

Transactional outbox ghi thay đổi nghiệp vụ và sự kiện cần phát trong cùng transaction của CSDL nguồn. Một worker đọc outbox rồi cập nhật vector store sau khi transaction đã commit.

Ví dụ schema đơn giản:

```sql
CREATE TABLE outbox_event (
    event_id uuid PRIMARY KEY,
    aggregate_type text NOT NULL,
    aggregate_id text NOT NULL,
    aggregate_revision bigint NOT NULL,
    event_type text NOT NULL,
    payload jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    processed_at timestamptz
);
```

Khi cập nhật một bài viết, transaction nguồn vừa cập nhật entity vừa ghi event:

```java
@Transactional
public void updateArticle(UpdateArticleCommand command) {
    KnowledgeArticle article = articleRepository
        .findById(command.articleId())
        .orElseThrow();

    KnowledgeArticle updated = articleService.apply(article, command);
    articleRepository.save(updated);

    outboxRepository.save(OutboxEvent.articleUpdated(
        updated.id(),
        updated.revision()
    ));
}
```

Nếu transaction rollback, cả entity update và event outbox đều rollback. Worker chỉ nhìn thấy event đã commit. Việc gọi vector store diễn ra bên ngoài transaction nghiệp vụ, nên lỗi có thể retry mà không làm mất thay đổi nguồn.

Luồng worker có thể mô tả:

1. Đọc một nhóm event chưa xử lý.
2. Với mỗi event, đọc snapshot mới nhất từ repository nguồn chuẩn.
3. Nếu bản ghi không còn được phép tìm kiếm hoặc đã bị xóa, xóa projection tương ứng.
4. Nếu bản ghi còn hiệu lực, tạo nội dung search, chia chunk và gắn metadata.
5. Gọi `VectorStore` để thay thế hoặc cập nhật các chunk.
6. Chỉ đánh dấu event đã xử lý sau khi cập nhật thành công; nếu lỗi, ghi nhận và retry theo chính sách.

Outbox thường cung cấp giao nhận ít nhất một lần (*at-least-once*), vì worker có thể xử lý lại event sau timeout hoặc crash. Do đó, thao tác indexing phải idempotent: chạy lại cùng event không tạo thêm chunk trùng lặp hoặc làm hỏng trạng thái mới hơn.

### 5.3. Change Data Capture (CDC)

CDC đọc các thay đổi đã commit từ transaction log hoặc cơ chế capture của CSDL rồi chuyển thành event cho pipeline indexing. Cách này hữu ích khi nhiều ứng dụng cùng ghi dữ liệu vào nguồn chuẩn hoặc khi không thể sửa mọi service để thêm outbox.

CDC cần xử lý thứ tự sự kiện, snapshot ban đầu, schema evolution, tombstone khi xóa và khả năng phát lại. Event từ CDC cũng không nên được áp dụng mù quáng: indexing worker cần biết revision nào mới nhất và có thể đọc lại snapshot hiện hành trước khi lập chỉ mục.

### 5.4. Chọn cơ chế đồng bộ

| Cơ chế | Ưu điểm | Hạn chế | Khi phù hợp |
|---|---|---|---|
| Dual write | Dễ làm, ít thành phần. | Có thể lệch dữ liệu khi một trong hai lần ghi thất bại. | Prototype hoặc workload nhỏ có cơ chế đối soát rõ ràng. |
| Transactional outbox | Entity và event được commit cùng transaction; hỗ trợ retry. | Cần worker, quản lý outbox và idempotency. | Ứng dụng sở hữu CSDL và có thể thêm outbox. |
| CDC | Thu nhận thay đổi từ log, ít phụ thuộc vào từng service phát event. | Cần vận hành connector, xử lý thứ tự và schema. | Nhiều nguồn ghi hoặc nền tảng dữ liệu đã có CDC. |
| Batch rebuild/reconciliation | Đơn giản để sửa lệch và tái tạo projection. | Không cập nhật tức thời, có thể tốn tài nguyên. | Đồng bộ định kỳ, phục hồi hoặc tái lập chỉ mục. |

## 6. Cập nhật chunk theo revision và bảo đảm idempotency

Một bản ghi nguồn có thể được chỉnh sửa nhiều lần. Nếu worker chỉ thêm chunk mới mà không loại bỏ chunk cũ, vector store sẽ chứa nhiều phiên bản của cùng nội dung. Kết quả tìm kiếm có thể trả đoạn cũ, lặp nội dung hoặc trộn các phần từ nhiều revision.

Hãy lưu revision của nguồn trong metadata và định danh chunk. Ví dụ:

```text
article-42:v7:chunk-001
article-42:v7:chunk-002
article-42:v7:chunk-003
```

Khi bài viết lên revision 8, pipeline tạo nhóm chunk mới:

```text
article-42:v8:chunk-001
article-42:v8:chunk-002
```

Có thể quản lý vòng đời theo một trong các cách:

- **Thay thế trực tiếp:** xóa ID chunk cũ rồi thêm chunk mới. Cách này đơn giản nhưng có thể có khoảng thời gian không tìm thấy tài liệu trong lúc thay thế.
- **Index theo revision:** ghi nhóm chunk mới trước, xác minh thành công, sau đó đánh dấu revision mới là active hoặc xóa nhóm cũ. Cách này giảm khoảng trống nhưng cần cơ chế lọc revision đang hoạt động.
- **Index version/alias:** xây dựng index mới riêng, kiểm thử rồi chuyển ứng dụng sang index mới. Phù hợp khi thay model, dimension hoặc chiến lược chunking trên quy mô lớn.

Ví dụ minh họa cách thay thế trực tiếp bằng `VectorStore`:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;

public class SearchProjectionWriter {

    private final VectorStore vectorStore;

    public SearchProjectionWriter(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void replaceChunks(List<String> oldChunkIds,
                              List<Document> newChunks) {
        if (!oldChunkIds.isEmpty()) {
            vectorStore.delete(oldChunkIds);
        }
        if (!newChunks.isEmpty()) {
            vectorStore.add(newChunks);
        }
    }
}
```

Đây là ví dụ tối giản, không tạo transaction chung giữa thao tác xóa và thêm. Trong production, cần quyết định rõ trạng thái khi bước thêm thất bại sau khi đã xóa chunk cũ. Có thể ghi revision mới trước, xác minh rồi chuyển active revision, hoặc giữ trạng thái job để retry và đối soát.

Để worker idempotent và chống event cũ ghi đè dữ liệu mới:

1. Ghi `aggregateRevision` vào event và projection.
2. So sánh revision hiện tại trước khi áp dụng event; bỏ qua event có revision thấp hơn projection đã xử lý.
3. Dùng ID chunk ổn định theo source ID, revision và vị trí hoặc content hash.
4. Lưu trạng thái xử lý theo event ID để nhận biết event đã hoàn tất.
5. Cho phép chạy lại indexing cùng revision mà không tạo bản sao ngoài ý muốn.

Không dựa riêng vào thứ tự event đến. Hàng đợi, retry hoặc nhiều worker có thể khiến event revision cũ đến sau revision mới.

## 7. Xóa dữ liệu và thu hồi quyền truy cập

Xóa là một phần của đồng bộ dữ liệu, không chỉ là thao tác trên bảng nguồn. Khi tài liệu bị xóa, chuyển sang trạng thái không thể tìm kiếm hoặc bị thu hồi quyền, pipeline phải xóa hoặc vô hiệu hóa tất cả chunk và embedding tương ứng.

Các bước cần xem xét:

- Phát event `ArticleDeleted`, `SearchDisabled` hoặc `AccessChanged` trong transaction nguồn.
- Xác định tất cả chunk ID của `sourceId` cần xóa. Có thể lưu mapping chunk ID ở CSDL nghiệp vụ/indexing hoặc tạo ID có quy tắc xác định.
- Gọi API xóa của vector store và retry khi thất bại.
- Xử lý cache, bản sao trong hệ thống downstream và các index version cũ.
- Ghi nhận tombstone hoặc trạng thái xóa để event đến trễ không tái tạo dữ liệu đã bị xóa.
- Đối soát định kỳ để tìm chunk mồ côi không còn nguồn tương ứng.

Nếu API xóa chỉ nhận danh sách ID, ứng dụng phải có cách truy ra toàn bộ ID chunk. Không nên giả định mọi vector store đều hỗ trợ xóa theo metadata filter giống nhau.

Thu hồi quyền truy cập cần được xử lý nhanh. Trong khoảng thời gian chờ xóa projection, bước đọc lại nguồn chuẩn và kiểm tra quyền hiện tại phải chặn kết quả không còn được phép truy cập. Metadata filter trong vector store là lớp giảm phạm vi ứng viên; nó không thay thế authorization ở ứng dụng.

## 8. Truy xuất và đọc lại dữ liệu chuẩn

Khi tìm kiếm, ứng dụng nhận một số `Document` ứng viên. Metadata của mỗi document chứa `sourceId`, `sourceRevision` và có thể có `chunkIndex`. Ứng dụng dùng `sourceId` để đọc bản ghi hiện hành, sau đó kiểm tra trạng thái, tenant và quyền người dùng.

Ví dụ service khái quát:

```java
import java.util.List;
import java.util.Objects;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class ArticleSearchService {

    private final VectorStore vectorStore;
    private final ArticleRepository articleRepository;
    private final ArticleAccessPolicy accessPolicy;

    public ArticleSearchService(
            VectorStore vectorStore,
            ArticleRepository articleRepository,
            ArticleAccessPolicy accessPolicy) {
        this.vectorStore = vectorStore;
        this.articleRepository = articleRepository;
        this.accessPolicy = accessPolicy;
    }

    public List<KnowledgeArticle> search(String query, UserContext user) {
        SearchRequest request = SearchRequest.builder()
            .query(query)
            .topK(10)
            .build();

        return vectorStore.similaritySearch(request).stream()
            .map(document -> (String) document.getMetadata().get("sourceId"))
            .filter(Objects::nonNull)
            .distinct()
            .map(articleRepository::findById)
            .flatMap(java.util.Optional::stream)
            .filter(article -> article.status().equals("PUBLISHED"))
            .filter(article -> accessPolicy.canRead(user, article))
            .toList();
    }
}
```

Các kiểu `ArticleRepository`, `UserContext` và `ArticleAccessPolicy` trong ví dụ là thành phần nghiệp vụ minh họa. Trong ứng dụng thực tế, hãy dùng tenant filter ở phía server để giảm ứng viên ngay trong truy vấn, sau đó vẫn kiểm tra quyền trên bản ghi chuẩn. Nếu cần giữ thứ tự relevance sau khi loại các bản ghi không còn hợp lệ, hãy giữ score hoặc thứ tự kết quả cùng `sourceId` trong một cấu trúc kết quả riêng thay vì chỉ chuyển thành danh sách entity.

Lưu ý thêm: khi nhiều chunk của cùng một tài liệu cùng xuất hiện trong Top K, bước `distinct` có thể làm số tài liệu ít hơn K. Nếu mục tiêu là trả chunk cho RAG, hãy giữ từng chunk và chỉ đọc lại các trường nguồn cần thiết. Nếu mục tiêu là danh sách tài liệu, có thể nhóm theo `sourceId` và chọn đoạn đại diện.

## 9. Xử lý dữ liệu cũ và độ trễ đồng bộ

Search projection thường nhất quán cuối cùng (*eventual consistency*). Sau khi người dùng cập nhật tài liệu, có thể mất một khoảng thời gian để event được xử lý và embedding mới xuất hiện trong vector store.

Hãy xác định rõ kỳ vọng sản phẩm:

- Nếu nội dung mới cần xuất hiện ngay, có thể trả trạng thái `INDEXING` và thông báo khi hoàn tất.
- Nếu dữ liệu được sửa nhưng projection chưa cập nhật, ứng dụng có thể đọc lại nguồn chuẩn để hiển thị nội dung hiện tại hoặc tạm loại kết quả có revision cũ.
- Nếu quyền bị thu hồi hoặc tài liệu bị xóa, kiểm tra nguồn chuẩn tại thời điểm truy xuất để chặn ngay cả khi index chưa kịp xóa.
- Nếu indexing thất bại lâu, hiển thị trạng thái đồng bộ và cho phép worker retry hoặc quản trị viên chạy lại.

Metadata `sourceRevision` cho phép so sánh revision của kết quả với revision hiện tại. Nếu hai giá trị khác nhau, kết quả tìm kiếm đang dựa trên một bản chiếu cũ. Tùy nghiệp vụ, có thể bỏ kết quả, đọc nội dung mới, hoặc chờ indexing hoàn tất.

## 10. Tái tạo search projection khi thay đổi model hoặc chunking

Projection phụ thuộc vào nhiều quyết định kỹ thuật:

- Model embedding và phiên bản model.
- Số chiều vector và metric.
- Quy tắc chuẩn hóa văn bản.
- Chunker, kích thước chunk và overlap.
- Schema metadata và cách tạo chunk ID.
- Chính sách chọn trường và loại tài liệu được phép lập chỉ mục.

Khi thay đổi một trong các yếu tố này, kết quả cũ và mới có thể không còn tương thích. Ví dụ, đổi embedding model có thể thay số chiều và không gian vector; đổi chunker có thể tạo số lượng và ranh giới chunk khác.

Quy trình reindex an toàn:

1. Chọn snapshot hoặc revision dữ liệu nguồn cần lập chỉ mục.
2. Tạo index/projection mới với version riêng cho model, chunker và metadata schema.
3. Đọc dữ liệu chuẩn theo batch, tạo chunk và embedding vào projection mới.
4. Đối soát số nguồn, số chunk, revision, lỗi và dữ liệu bị loại theo chính sách.
5. Chạy bộ truy vấn đánh giá để so sánh chất lượng, latency và chi phí.
6. Chuyển truy vấn sang projection mới khi đạt tiêu chí.
7. Giữ projection cũ trong khoảng rollback đã định, rồi mới xóa.

Với PGvector, việc tách bảng hoặc index theo version có thể giúp triển khai blue-green. Cần tính dung lượng tăng thêm trong thời gian hai projection cùng tồn tại.

## 11. Bảo mật và dữ liệu nhạy cảm

Search projection thường dễ bị quên trong chính sách dữ liệu vì nó chỉ được xem như một bản sao kỹ thuật. Tuy nhiên, chunk văn bản và metadata vẫn có thể chứa nội dung nhạy cảm. Hãy áp dụng chính sách dữ liệu cho cả nguồn chuẩn lẫn projection.

- Chỉ lập chỉ mục các trường được phép sử dụng cho tìm kiếm.
- Loại bỏ hoặc che dữ liệu nhạy cảm không cần thiết trước khi embedding.
- Không lưu secret, access token, mật khẩu hoặc thông tin xác thực trong metadata.
- Kiểm soát tenant, visibility và quyền đọc bằng dữ liệu do server xác định.
- Mã hóa kết nối và lưu trữ theo yêu cầu của hạ tầng.
- Giới hạn quyền truy cập database/vector store cho indexing worker và ứng dụng truy vấn.
- Xóa hoặc vô hiệu hóa projection khi nguồn bị xóa hoặc dữ liệu không còn được phép xử lý.
- Kiểm tra log, tracing và nội dung prompt để tránh làm lộ chunk ngoài phạm vi người dùng.

Nếu ứng dụng đưa chunk vào LLM, bước kiểm tra quyền phải diễn ra trước khi gửi nội dung sang mô hình. Việc vector store trả về một đoạn có score cao không phải là căn cứ cấp quyền đọc.

## 12. Quan sát và đối soát đồng bộ

Một pipeline đáng tin cậy cần đo được độ trễ và phát hiện sai lệch. Các chỉ số nên theo dõi:

| Chỉ số | Ý nghĩa | Cảnh báo khi |
|---|---|---|
| Outbox/queue lag | Thời gian từ lúc nguồn commit đến lúc worker xử lý. | Vượt mục tiêu freshness của sản phẩm. |
| Indexing success/failure | Tỷ lệ event hoặc batch được lập chỉ mục thành công. | Lỗi tăng, retry kéo dài hoặc có dead-letter event. |
| Source-to-index lag | Chênh lệch thời gian cập nhật nguồn và projection. | Search thường xuyên trả revision cũ. |
| Revision mismatch | Số kết quả có `sourceRevision` khác nguồn hiện tại. | Tăng kéo dài hoặc tập trung ở một loại tài liệu. |
| Orphan chunk count | Chunk không còn source tương ứng. | Tăng sau khi xóa hoặc thay thế dữ liệu. |
| Missing projection count | Nguồn được phép tìm kiếm nhưng chưa có chunk. | Tăng sau ingestion hoặc rebuild. |
| Reindex duration | Thời gian xây dựng lại projection. | Không đáp ứng cửa sổ bảo trì hoặc kế hoạch rollback. |

Đối soát định kỳ có thể lấy danh sách ID và revision từ nguồn chuẩn, so sánh với trạng thái indexing đã ghi nhận, rồi lập danh sách cần tạo lại hoặc xóa. Không nhất thiết phải quét và tải toàn bộ embedding nếu có mapping metadata phù hợp.

## 13. Các lỗi thường gặp

- **Coi vector store là nguồn dữ liệu chuẩn:** trạng thái và quyền có thể cũ. Dùng `sourceId` để đọc lại nguồn chuẩn trước khi quyết định nghiệp vụ.
- **Ghi hai nơi mà không có cơ chế phục hồi:** một lần ghi thành công, lần còn lại thất bại. Dùng outbox/CDC hoặc có retry và reconciliation rõ ràng.
- **Chỉ thêm chunk mới mà không dọn chunk cũ:** search trả nội dung trùng hoặc lỗi thời. Quản lý revision và ID chunk để thay thế có kiểm soát.
- **Event cũ ghi đè projection mới:** worker chạy song song hoặc retry làm sai thứ tự. So sánh aggregate revision và bỏ qua event cũ.
- **Xóa entity nhưng để lại embedding:** dữ liệu đã xóa vẫn có thể xuất hiện trong tìm kiếm. Phát tombstone, xóa tất cả chunk và đối soát orphan.
- **Chỉ lọc quyền trong metadata:** metadata có thể trễ hoặc sai. Dùng filter phía server và kiểm tra quyền trên nguồn chuẩn ở thời điểm truy xuất.
- **Lưu quá nhiều dữ liệu vào Document:** projection phình to và tăng rủi ro lộ dữ liệu. Chỉ chọn nội dung và metadata cần cho retrieval.
- **Đổi model mà không reindex:** vector cũ và mới không cùng không gian biểu diễn. Tạo projection mới và chuyển đổi có kiểm soát.
- **Không theo dõi độ trễ indexing:** người dùng không biết vì sao nội dung vừa cập nhật chưa xuất hiện. Theo dõi queue lag, revision mismatch và trạng thái đồng bộ.

## 14. Checklist thiết kế

- [ ] Xác định hệ thống nào sở hữu dữ liệu chuẩn và chịu trách nhiệm cập nhật nó.
- [ ] Xác định các trường được phép đưa vào search projection.
- [ ] Thiết kế `sourceId`, `sourceRevision`, `chunkId` và metadata cần lọc.
- [ ] Giữ `Document` như representation phục vụ indexing, tách khỏi entity nghiệp vụ.
- [ ] Chọn cơ chế đồng bộ phù hợp: outbox, CDC hoặc batch reconciliation.
- [ ] Thiết kế worker idempotent và có xử lý event đến sai thứ tự.
- [ ] Có quy trình cập nhật, xóa và thu hồi quyền cho toàn bộ chunk.
- [ ] Đọc lại nguồn chuẩn và kiểm tra quyền trước khi trả kết quả hoặc gửi chunk vào LLM.
- [ ] Theo dõi queue lag, revision mismatch, indexing failure và orphan chunks.
- [ ] Có quy trình rebuild/blue-green khi đổi model, chunker hoặc metadata schema.

Khi tách rõ nguồn chuẩn và bản sao tìm kiếm, hệ thống có thể tận dụng khả năng truy xuất ngữ nghĩa của Spring AI và PGvector mà vẫn giữ quyền kiểm soát trạng thái, giao dịch và chính sách dữ liệu trong hệ thống nghiệp vụ sở hữu chúng.
