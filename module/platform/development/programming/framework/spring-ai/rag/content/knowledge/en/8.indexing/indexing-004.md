# Ngữ nghĩa thêm, cập nhật và upsert theo backend được chọn

Trong ứng dụng **SPRING_AI_RAG**, ghi một `Document` vào vector store không chỉ là thao tác lưu văn bản. Hệ thống còn phải tạo hoặc nhận embedding, gắn metadata, xác định ID, xử lý trường hợp tài liệu đã tồn tại và bảo đảm các chunk cũ không còn được truy xuất sau khi nội dung thay đổi. Cách backend xử lý ID trùng, ghi đè metadata, xóa và lập chỉ mục lại có thể ảnh hưởng trực tiếp đến tính đúng đắn của câu trả lời RAG.

Spring AI cung cấp API chung `VectorStore` để ghi, xóa và tìm kiếm. Tuy nhiên, cần phân biệt ba ý nghĩa: `add` thêm `Document` và để vector store tạo embedding; `upsert` ghi `Document` cùng vector đã được ứng dụng tính trước và thay thế bản ghi theo ID; còn `update` không phải một phương thức độc lập trong hợp đồng `VectorStore`. Cách cập nhật văn bản thông thường phải được thiết kế dựa trên khả năng của backend được chọn.

## 1. Phân biệt add, update và upsert

Ba thuật ngữ thường được dùng gần nhau nhưng có ý nghĩa vận hành khác nhau:

| Thao tác | Ý nghĩa | Hành vi khi ID đã tồn tại |
| --- | --- | --- |
| Add / insert | Ghi một Document mới, thường yêu cầu vector store tạo embedding | Phụ thuộc backend; có thể báo lỗi trùng ID hoặc xử lý theo cơ chế riêng |
| Update | Thay đổi nội dung hoặc metadata của một bản ghi hiện có | Không có method `update` portable trong `VectorStore`; phải dùng upsert, delete rồi add hoặc API native |
| Upsert | Insert nếu ID chưa có, replace nếu ID đã có | Thay thế bản ghi theo ID trên các adapter Spring AI hỗ trợ upsert |

Điểm quan trọng là **không thể suy ra `add` là upsert**. Hợp đồng `VectorStore.add(List<Document>)` chỉ yêu cầu thêm danh sách Document; tài liệu API nói thao tác có thể ném lỗi nếu provider kiểm tra ID trùng. Hành vi của ID đã tồn tại do backend quyết định. <https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/VectorStore.html>

Trong Spring AI 2.1.x, `VectorStore` có `upsert(List<EmbeddedDocument>)`. Mỗi `EmbeddedDocument` ghép một `Document` với vector do ứng dụng cung cấp. `upsert` thay thế bản ghi cùng ID hoặc thêm bản ghi mới nếu ID chưa tồn tại; nó không gọi embedding model của vector store. Đây là API được bổ sung từ Spring AI 2.1.0, vì vậy dự án dùng nhánh cũ cần kiểm tra phiên bản trước khi áp dụng. <https://docs.spring.io/spring-ai/reference/api/vectordbs.html>

## 2. Hợp đồng ghi của Spring AI VectorStore

Các phương thức ghi quan trọng trong API hiện hành:

```java
public interface VectorStore extends DocumentWriter, VectorStoreRetriever {

    void add(List<Document> documents);

    default void upsert(List<EmbeddedDocument> entries) {
        throw new UnsupportedOperationException("Upsert is not supported");
    }

    void delete(List<String> idList);

    void delete(Filter.Expression filterExpression);
}
```

Đoạn trên minh họa phần hợp đồng liên quan đến ghi/xóa; chữ ký và phần triển khai cụ thể cần đối chiếu Javadoc của phiên bản Spring AI trong dự án.

### add(List<Document>)

Với `add`, ứng dụng truyền văn bản và metadata. Vector store dùng `EmbeddingModel` đã cấu hình để tạo vector rồi lưu Document cùng vector vào backend.

```java
List<Document> documents = List.of(
        new Document(
                "policy-access-v3-c001",
                "API quản trị yêu cầu xác thực trước khi truy cập.",
                Map.of(
                        "source_document_id", "POLICY-ACCESS",
                        "version", "3",
                        "tenant_id", "tenant-42"
                )
        )
);

vectorStore.add(documents);
```

Ưu điểm là code đơn giản và embedding được quản lý bởi Spring AI. Nhược điểm là mỗi lần gọi `add`, vector store sẽ thực hiện embedding cho các Document được gửi. Nếu job chạy lại sau timeout hoặc retry, cùng một ID có thể tạo lỗi hoặc hành vi phụ thuộc backend. Không nên giả định một lần `add` lặp lại luôn an toàn.

### upsert(List<EmbeddedDocument>)

Với `upsert`, ứng dụng chịu trách nhiệm tạo embedding và truyền cặp Document/vector:

```java
import org.springframework.ai.document.Document;
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.EmbeddedDocument;
import org.springframework.ai.vectorstore.VectorStore;

Document document = new Document(
        "policy-access-v3-c001",
        "API quản trị yêu cầu xác thực trước khi truy cập.",
        Map.of("source_document_id", "POLICY-ACCESS", "version", "3")
);

float[] vector = embeddingModel.embed(document);
vectorStore.upsert(List.of(new EmbeddedDocument(document, vector)));
```

Khi ghi lại cùng ID, `upsert` thay thế nội dung, metadata và vector của bản ghi đó theo hợp đồng của Spring AI. Cách này phù hợp với pipeline đã tính embedding trước, dùng batch embedding, dùng một model embedding bên ngoài hoặc cần retry idempotent bằng ID ổn định. <https://spring.io/blog/2026/10/28/spring-ai-upsert-own-embeddings/>

`upsert` không phải là lệnh “tự cập nhật mọi thứ”. Nó không tự tính embedding mới, không tự phát hiện chunk cũ đã biến mất khỏi tài liệu, không xóa các ID không có trong batch mới và không tự đổi dimension hoặc embedding space của index.

## 3. Update không phải API portable riêng

Trong hợp đồng `VectorStore` không có phương thức `update(Document)` hoặc `updateMetadata(...)` dùng chung cho mọi backend. Khi nội dung tài liệu thay đổi, ứng dụng cần chọn một chiến lược:

| Chiến lược | Cách làm | Khi phù hợp |
| --- | --- | --- |
| Delete rồi add | Xóa ID cũ, sau đó gọi `add` với Document mới | Muốn Spring AI tự embedding lại và backend chưa hỗ trợ upsert |
| Embed rồi upsert | Tạo vector mới, gọi `upsert` với cùng ID | Adapter hỗ trợ upsert và ứng dụng kiểm soát embedding |
| Revision mới | Tạo ID mới theo version, nạp và kiểm tra xong rồi chuyển version active | Muốn giữ lịch sử, giảm nguy cơ mất dữ liệu khi thay thế |
| Native update | Dùng client gốc của backend để cập nhật field hoặc payload | Cần thao tác đặc thù như chỉ cập nhật metadata; chấp nhận phụ thuộc backend |

Delete rồi add có khoảng thời gian bản ghi không tồn tại và hai thao tác không tạo thành transaction chung trong API Spring AI. Nếu thêm thất bại sau khi xóa, tài liệu có thể tạm thời biến mất khỏi retrieval. Nếu thêm trước rồi xóa sau, cần có version/filter để tránh cả hai bản cùng được truy xuất trong lúc chuyển đổi.

Với tài liệu quan trọng, cách an toàn hơn thường là nạp revision mới bằng ID riêng, kiểm tra số chunk và truy xuất thử, sau đó chuyển catalog hoặc metadata active sang revision mới. Chỉ xóa revision cũ sau khi xác nhận bản mới sẵn sàng. Cơ chế chuyển active phải được thực thi ở nơi có tính nhất quán phù hợp; vector store không tự cung cấp một giao dịch publish xuyên qua nhiều chunk.

## 4. ID quyết định tính idempotent

Một job ingest có thể chạy lại vì timeout, lỗi mạng, restart hoặc retry của message queue. Nếu mỗi lần chạy tạo ID ngẫu nhiên mới, backend sẽ xem các chunk là bản ghi mới và index có thể nhân đôi dữ liệu.

Nên tạo ID ổn định từ các thành phần xác định chunk:

```text
tenant_id : source_document_id : document_version : chunking_version : chunk_index
```

Ví dụ:

```java
String logicalKey = tenantId + ":" + documentId + ":v" + version
        + ":" + chunkingVersion + ":" + chunkIndex;

String documentIdForVectorStore = UUID.nameUUIDFromBytes(
        logicalKey.getBytes(StandardCharsets.UTF_8)
).toString();
```

ID dạng UUID có ích với backend yêu cầu UUID. Tài liệu Spring AI nêu Qdrant yêu cầu UUID và PgVector mặc định lưu ID trong cột UUID trừ khi cấu hình `idType` khác. Vì vậy, một chuỗi như `tenant-42:policy:v3:chunk-1` có thể cần được chuyển thành UUID xác định trước khi ghi. <https://docs.spring.io/spring-ai/reference/api/vectordbs.html>

ID ổn định tạo ra hai đặc tính:

- Cùng đầu vào, cùng revision và cùng quy tắc chunking sẽ tạo cùng ID; job có thể retry mà không tạo thêm bản ghi khi dùng upsert.
- Khi nội dung, version hoặc chunking strategy thay đổi, khóa có thể thay đổi để phân biệt revision mới.

Không dùng `chunk_index` một mình làm ID. Chunk số 3 của hai tài liệu khác nhau không phải cùng một bản ghi. Cũng không nên chỉ dùng `source_document_id` nếu một tài liệu tạo ra nhiều chunk.

## 5. Upsert không tự xóa chunk cũ đã biến mất

Giả sử revision trước có 12 chunk, từ `c0000` đến `c0011`. Sau khi tài liệu ngắn lại, revision mới chỉ còn 9 chunk. Nếu ID không chứa version và job chỉ upsert `c0000` đến `c0008`, ba ID `c0009` đến `c0011` vẫn còn trong vector store. Chúng có thể tiếp tục xuất hiện trong kết quả truy xuất dù không còn trong tài liệu mới.

Có hai cách phổ biến để xử lý:

1. **ID theo revision**: version mới tạo một tập ID mới. Khi revision mới đã sẵn sàng, truy xuất chỉ lọc revision active; sau đó xóa các chunk thuộc revision cũ.
2. **ID ổn định theo vị trí**: dùng lại ID của chunk tương ứng, upsert các chunk còn tồn tại, rồi xóa các ID dư dựa trên danh sách chunk ID mới hoặc filter theo source/version.

Với cách thứ hai, phải đảm bảo không xóa nhầm chunk thuộc tenant hoặc tài liệu khác. Với cách thứ nhất, phải có metadata `document_version` và cơ chế xác định revision active để retrieval không trộn các bản.

Ví dụ xóa revision cũ theo metadata filter:

```java
FilterExpressionBuilder b = new FilterExpressionBuilder();
Filter.Expression oldRevision = b.and(
        b.eq("tenant_id", tenantId),
        b.and(
                b.eq("source_document_id", sourceDocumentId),
                b.eq("document_version", oldVersion)
        )
).build();

vectorStore.delete(oldRevision);
```

Nếu đã có danh sách ID chính xác, `delete(List<String>)` thường dễ kiểm soát hơn. Xóa theo filter thuận tiện khi xóa toàn bộ chunk của một revision nhưng cần kiểm tra adapter hỗ trợ biểu thức filter đó và luôn đưa tenant vào điều kiện.

## 6. Ma trận khác biệt theo backend

`VectorStore` giúp thống nhất cách gọi, nhưng backend vẫn có các ràng buộc riêng. Ma trận dưới đây tập trung vào những khác biệt có thể làm thay đổi chiến lược cập nhật trong Spring AI 2.1.x:

| Backend | Upsert trong Spring AI 2.1.x | Điểm cần kiểm tra khi cập nhật |
| --- | --- | --- |
| PostgreSQL + PGVector | Có | ID mặc định là UUID nếu không cấu hình `idType`; dimension và schema cột phải khớp; upsert thay bản ghi theo ID |
| Qdrant | Có | Point ID cần UUID; collection phải có vector size phù hợp; ghi cùng ID thay point hiện tại |
| Redis | Có | Khai báo metadata fields và kiểu TAG/TEXT/NUMERIC; kết quả tìm kiếm chỉ trả các field đã đăng ký; thay đổi schema index có thể cần tạo lại index |
| Elasticsearch | Có | Mapping và vector dimension phải khớp; kiểm tra ID được quản lý nhất quán giữa các lần ghi |
| OpenSearch | Có | `manageDocumentIds` phải bật để dùng ID do ứng dụng cấp và thay thế theo ID; tắt tính năng này khiến OpenSearch tự sinh ID và không phù hợp với upsert theo ID |
| Chroma | Có | Upsert thay text/vector theo ID; metadata có xử lý riêng khi thay field, và hai writer đồng thời cùng ID có thể để sót key metadata từ writer còn lại |
| MariaDB, MongoDB Atlas, Typesense, Neo4j, Couchbase | Có | Kiểm tra schema/collection, kiểu ID, vector dimension, metadata filter và tính nhất quán theo adapter cụ thể |

Danh sách adapter hỗ trợ `upsert` trong Spring AI 2.1.0 GA gồm PGVector, Redis, Elasticsearch, Qdrant, OpenSearch, Chroma, MariaDB, MongoDB Atlas, Typesense, Neo4j và Couchbase. Đây là khả năng của phiên bản Spring AI được nêu; adapter tùy chỉnh hoặc phiên bản cũ có thể chưa hỗ trợ. <https://spring.io/blog/2026/11/20/spring-ai-2-1-0-GA-available-now/>

### PostgreSQL + PGVector

PGVector lưu ID, nội dung, metadata và vector trong bảng. Theo mặc định ID được lưu ở kiểu UUID; nếu hệ thống cần ID dạng chuỗi khác, cần cấu hình `idType` và schema tương ứng trước khi nạp dữ liệu. `upsert` thay bản ghi có cùng ID. Khi thay đổi vector dimension hoặc cấu trúc bảng, cần lập kế hoạch migration/index riêng; `upsert` không tự đổi schema hiện có.

### Qdrant

Qdrant dùng point ID và payload. Spring AI yêu cầu ID tương thích UUID; có thể tạo UUID xác định từ khóa tài liệu/version/chunk. Upsert cùng ID thay point hiện có. Collection phải được tạo với vector size và distance configuration phù hợp. Nếu đổi embedding model tạo vector có dimension khác, cần collection/index mới hoặc migration phù hợp, không thể chỉ gửi vector mới vào collection cũ.

### Redis

Redis Vector Store lưu dữ liệu qua hash hoặc JSON và dùng RediSearch index. Cần khai báo rõ metadata field cùng kiểu `TAG`, `TEXT` hoặc `NUMERIC` nếu field đó cần lọc. Redis có thể lưu metadata key đã ghi, nhưng kết quả search chỉ trả những field được khai báo trong `metadataFields`. Khi thêm metadata field mới vào index đã tồn tại, cần xem xét tạo lại index để schema tìm kiếm nhận field đó. Đặc biệt, vector sai dimension có thể được lưu nhưng không được lập chỉ mục; theo dõi `hash_indexing_failures` và cấu hình dimension đúng. <https://docs.spring.io/spring-ai/reference/api/vectordbs/redis.html>

### OpenSearch

OpenSearch cần quản lý document ID để ghi đè cùng ID. `manageDocumentIds` mặc định là `true`; khi tắt, OpenSearch tự sinh ID nên không thể dùng cùng cơ chế replace-by-ID của upsert. Một số cấu hình OpenSearch Serverless yêu cầu không quản lý ID; trong trường hợp đó, cần chọn chiến lược versioned insert/delete hoặc cơ chế native phù hợp thay vì giả định upsert sẽ hoạt động như khi ID được quản lý. <https://docs.spring.io/spring-ai/reference/api/vectordbs/opensearch.html>

### Chroma

Chroma hỗ trợ upsert, nhưng cập nhật metadata có một chi tiết cần lưu ý: adapter đọc các key metadata đã tồn tại rồi xử lý việc bỏ những key không còn có trong metadata mới. Khi hai writer upsert đồng thời cùng một ID, writer cuối cùng quyết định text và vector, nhưng một key metadata được writer còn lại thêm vào có thể vẫn còn. Vì vậy, tránh cho hai job cùng sở hữu một ID; dùng khóa phân vùng hoặc cơ chế single-writer cho cùng tài liệu/revision. <https://docs.spring.io/spring-ai/reference/api/vectordbs/chroma.html>

## 7. Upsert yêu cầu embedding tương thích

`upsert` nhận vector đã tính sẵn, do đó ứng dụng chịu trách nhiệm bảo đảm vector đúng với index đích:

- Số chiều (dimension) phải bằng dimension của index, collection hoặc bảng.
- Vector phải có giá trị hữu hạn; `EmbeddedDocument` từ chối vector rỗng, `NaN` và vô cực.
- Vector của tài liệu và vector của câu truy vấn phải thuộc cùng embedding space tương thích.
- Cùng dimension không chứng minh hai model tạo cùng embedding space. Thay model có thể khiến truy vấn trả kết quả trông hợp lý nhưng sai ngữ nghĩa.
- Lưu tên và phiên bản embedding model, preprocessing version và dimension trong metadata hoặc catalog để xác định nhóm cần re-embed.

Spring AI kiểm tra dimension khi store biết dimension của index. Một số backend có thể tự xử lý khác nhau nếu dimension chưa đọc được hoặc schema không khai báo rõ. Redis có cảnh báo riêng: vector sai width có thể được lưu nhưng không xuất hiện trong kết quả tìm kiếm, nên cần cấu hình dimension hoặc bảo đảm index có sẵn và đọc được. <https://spring.io/blog/2026/10/28/spring-ai-upsert-own-embeddings/>

Nếu thay embedding model, không chỉ upsert lại một vài chunk ngẫu nhiên vào cùng index. Hãy tạo lại vector cho toàn bộ phạm vi dữ liệu cần dùng cùng embedding space, hoặc tạo index mới, kiểm thử truy xuất và chuyển ứng dụng sang index mới sau khi hoàn tất.

## 8. Xử lý lỗi và retry khi ghi batch

Một lệnh ghi batch có thể thất bại sau khi backend đã ghi một phần. Hợp đồng upsert báo exception khi có entry lỗi, nhưng không bảo đảm toàn batch là một transaction nguyên tử. Vì vậy, sau lỗi, trạng thái thực tế có thể là một phần bản ghi đã được cập nhật.

Quy trình retry an toàn nên có:

1. ID ổn định cho từng chunk.
2. Payload và embedding có thể tái tạo hoặc lấy lại theo ingestion run.
3. Ghi nhận số chunk dự kiến, số chunk đã xác nhận và lỗi theo ID.
4. Retry toàn batch bằng cùng ID nếu backend hỗ trợ upsert replace-by-ID.
5. Kiểm tra lại số lượng, metadata version và truy xuất thử trước khi đánh dấu revision hoàn tất.

Với `add`, retry không luôn idempotent vì hành vi ID trùng phụ thuộc backend. Nếu adapter báo duplicate key, không nên bỏ qua exception rồi đánh dấu ingest thành công. Cần truy vấn hoặc kiểm tra ID/metadata để xác nhận bản ghi hiện có thực sự tương ứng với payload mong muốn.

Nếu backend không hỗ trợ transaction trên nhiều chunk, catalog ingestion nên quản lý trạng thái như `PREPARING`, `INDEXED`, `ACTIVE`, `FAILED` hoặc `RETIRED`. Chỉ revision đã kiểm tra đầy đủ mới được chọn làm nguồn truy xuất mặc định.

## 9. Cập nhật nội dung và metadata theo từng tình huống

| Thay đổi | Chiến lược đề xuất | Lưu ý |
| --- | --- | --- |
| Nội dung chunk thay đổi | Tạo embedding mới rồi upsert cùng ID, hoặc delete + add | Cần thay vector tương ứng với nội dung mới |
| Metadata mô tả thay đổi, nội dung giữ nguyên | Upsert với vector hiện có nếu adapter hỗ trợ và vector vẫn hợp lệ; hoặc native update | API chung không có metadata-only update; tránh embedding lại không cần thiết |
| Tenant hoặc ACL thay đổi | Cập nhật metadata có kiểm soát và kiểm tra lại filter; có thể reindex | Phải chặn quyền cũ ngay theo policy, không chỉ chờ job nền |
| Document version mới | Tạo ID theo version, nạp revision mới rồi chuyển active | Xóa hoặc ẩn revision cũ sau khi xác nhận |
| Chunk count giảm | Xóa ID dư hoặc xóa toàn revision cũ | Upsert các chunk mới không xóa các ID không còn được gửi |
| Embedding model thay đổi | Re-embed toàn bộ phạm vi vào index mới hoặc revision embedding mới | Dimension bằng nhau vẫn có thể khác embedding space |
| Chỉ đổi tên nguồn hoặc đường dẫn citation | Cập nhật metadata hoặc catalog lineage | Không nhất thiết phải tạo embedding mới nếu nội dung vector không đổi |

Với metadata-only update, `VectorStore` không có phương thức portable để cập nhật metadata mà không chạm đến vector. Nếu dùng `upsert`, phải có vector hợp lệ đi kèm; có thể tái sử dụng vector cũ nếu nội dung và embedding model không đổi và ứng dụng có lưu vector ở nơi khác. Nếu không có vector, dùng native client hoặc delete + add, nhưng phải cân nhắc chi phí embedding và tính nguyên tử.

## 10. Ví dụ dịch vụ indexing có upsert và fallback

Ví dụ sau minh họa cách tách bước tạo embedding khỏi bước ghi. Ứng dụng cần xác nhận adapter hiện tại hỗ trợ upsert; nếu không, có thể dùng chiến lược delete + add với ID đã xác định và xử lý khoảng trống/partial failure.

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.EmbeddedDocument;
import org.springframework.ai.vectorstore.VectorStore;

public class DocumentIndexingService {

    private final EmbeddingModel embeddingModel;
    private final VectorStore vectorStore;

    public DocumentIndexingService(
            EmbeddingModel embeddingModel,
            VectorStore vectorStore) {
        this.embeddingModel = embeddingModel;
        this.vectorStore = vectorStore;
    }

    public void addTextDocuments(List<Document> documents) {
        // VectorStore tự dùng EmbeddingModel đã cấu hình.
        this.vectorStore.add(documents);
    }

    public void upsertWithComputedEmbeddings(List<Document> documents) {
        List<EmbeddedDocument> entries = documents.stream()
                .map(document -> new EmbeddedDocument(
                        document,
                        this.embeddingModel.embed(document)))
                .toList();

        // Chỉ gọi khi adapter được chọn hỗ trợ upsert.
        this.vectorStore.upsert(entries);
    }

    public void replaceByDeleteAndAdd(
            List<String> oldIds,
            List<Document> replacementDocuments) {
        this.vectorStore.delete(oldIds);
        this.vectorStore.add(replacementDocuments);
    }
}
```

Phương thức `replaceByDeleteAndAdd` minh họa hợp đồng cơ bản, không phải giao dịch nguyên tử. Trong production, cần bọc nó bằng workflow versioning, kiểm tra số chunk, retry và cơ chế phục hồi. Nếu xóa thành công nhưng add thất bại, catalog phải giữ trạng thái lỗi để hệ thống có thể khôi phục hoặc chuyển về revision trước.

Không nên dùng `catch (UnsupportedOperationException)` để âm thầm đổi sang add cho mọi trường hợp. `UnsupportedOperationException` cho biết adapter không hỗ trợ upsert; còn lỗi dimension, network, authentication hoặc dữ liệu sai cần được xử lý theo nguyên nhân. Hãy xác định capability khi cấu hình ứng dụng hoặc kiểm tra rõ trong integration test.

## 11. Quy trình phát hành revision an toàn

Với tài liệu có nhiều chunk, quy trình cập nhật nên được quản lý ở cấp revision:

```mermaid
flowchart TD
    A[Nhận revision mới] --> B[Tạo ID và chunk ổn định]
    B --> C[Embedding và ghi vào vùng staging]
    C --> D[Kiểm tra số lượng, dimension, metadata]
    D --> E[Truy xuất thử theo revision mới]
    E --> F{Đạt kiểm tra?}
    F -->|Không| G[Đánh dấu FAILED, giữ revision active cũ]
    F -->|Có| H[Đổi revision active trong catalog]
    H --> I[Theo dõi retrieval và citation]
    I --> J[Xóa revision cũ theo retention policy]
```

Một số nguyên tắc:

- Dùng `source_document_id`, `document_version`, `tenant_id` và `ingestion_run_id` trong metadata của mọi chunk.
- Tạo ID xác định cho mỗi chunk, tránh ID ngẫu nhiên trong retry.
- Chỉ đánh dấu revision mới `ACTIVE` sau khi tất cả chunk đã được ghi và kiểm tra.
- Filter truy xuất phải lấy revision active từ catalog hoặc metadata được kiểm soát, không dựa vào thứ tự ghi gần nhất.
- Khi xóa revision cũ, giới hạn filter bằng tenant và source document ID.
- Lưu audit record cho người phát hành, thời gian, checksum và số chunk.

Nếu vector store hỗ trợ alias hoặc collection/index riêng, có thể dùng blue-green index: nạp toàn bộ vào index mới, chạy kiểm tra, rồi chuyển alias hoặc cấu hình ứng dụng. Nếu backend không có thao tác switch nguyên tử, dùng catalog làm nguồn xác định revision active và luôn lọc theo revision.

## 12. Kiểm thử ngữ nghĩa ghi của backend

Đừng chỉ kiểm tra method không ném exception. Hãy chạy integration test trên đúng loại vector store, đúng schema và phiên bản adapter triển khai.

| Ca kiểm thử | Cách thực hiện | Kết quả cần xác nhận |
| --- | --- | --- |
| Add ID mới | Add một Document với ID cố định | Search trả về nội dung và metadata mong đợi |
| Add lặp cùng ID | Gọi add lần hai với cùng ID | Xác nhận rõ backend báo lỗi, ghi đè hay tạo bản khác; không giả định |
| Upsert ID mới | Upsert Document + embedding với ID chưa tồn tại | Một bản ghi có nội dung và vector đúng |
| Upsert ID cũ | Upsert cùng ID với text, metadata và vector mới | Chỉ một ID còn tồn tại và nội dung/metadata mới được trả về |
| Retry sau lỗi batch | Cố ý tạo lỗi một phần rồi retry cùng IDs | Không sinh duplicate; xác minh mọi chunk cuối cùng đều đúng |
| Xóa theo ID | Xóa danh sách ID đã biết | Những ID đó không còn được truy xuất |
| Xóa theo filter | Xóa theo tenant + source + version | Chỉ revision được chỉ định bị xóa |
| Chunk count giảm | Upsert revision có ít chunk hơn | Chunk dư của revision cũ được xóa hoặc bị loại khỏi retrieval |
| Metadata thay đổi | Bỏ một key khỏi payload upsert | Xác minh backend có xóa key cũ hay vẫn giữ lại |
| Sai dimension | Gửi vector có width không khớp | Nhận lỗi rõ ràng hoặc phát hiện hành vi backend đặc thù |
| Hai writer cùng ID | Chạy hai job cập nhật đồng thời | Có khóa sở hữu hoặc quy tắc winner rõ ràng; metadata không bị trộn |

Đặc biệt, test duplicate-ID cho `add` là bắt buộc khi dùng chiến lược retry. Test metadata replacement quan trọng với backend có cách merge payload khác nhau. Test xóa chunk dư giúp phát hiện lỗi upsert phổ biến khi tài liệu mới ngắn hơn tài liệu cũ.

## 13. Quan sát và vận hành indexing

Mỗi lần ingest nên có `ingestion_run_id` và ghi lại:

- Backend/adapter, index hoặc collection đích và phiên bản Spring AI.
- Số Document đầu vào, số chunk tạo ra, số chunk embedding và số chunk ghi thành công.
- Phương thức ghi (`add`, `upsert`, delete + add), batch size và thời gian từng bước.
- Số ID mới, số ID được thay thế, số ID cũ bị xóa và số lỗi theo ID.
- Embedding model/version, dimension, checksum nguồn và chunking version.
- Kết quả truy xuất kiểm chứng sau khi ghi và trạng thái revision.

Không ghi API key, nội dung nhạy cảm hoặc toàn bộ tài liệu vào log để phục vụ điều tra. Dùng ID và checksum để liên kết log với catalog. Với dữ liệu nhiều tenant, bảo đảm log không làm lộ nội dung hoặc metadata mà người đọc log không có quyền xem.

Các metric hữu ích gồm:

- `indexing_documents_total` và `indexing_chunks_total` theo kết quả.
- `vector_store_write_duration` theo adapter và phương thức ghi.
- `vector_store_upsert_failures_total` và `vector_store_duplicate_id_total`.
- `indexing_retry_total`, `stale_chunks_deleted_total` và `revision_activation_failures_total`.
- Số chunk thiếu metadata hoặc sai dimension.
- Độ trễ từ lúc revision được phát hành đến khi truy xuất được.

Metric nên dùng nhãn có cardinality giới hạn như adapter, operation và result. Không dùng `document_id`, `tenant_id` hoặc request ID làm label metric nếu số lượng giá trị lớn; ghi chúng trong log/tracing thay thế.

## 14. Checklist chọn chiến lược theo backend

- [ ] Đã xác định phiên bản Spring AI và adapter thực tế đang dùng.
- [ ] Đã xác nhận backend hỗ trợ `upsert(List<EmbeddedDocument>)` trong phiên bản đó.
- [ ] Đã kiểm tra kiểu ID, giới hạn UUID và cấu hình quản lý ID.
- [ ] Đã kiểm tra duplicate-ID behavior của `add` bằng integration test.
- [ ] Đã quyết định dùng add, upsert, delete + add hay revision mới cho từng loại thay đổi.
- [ ] Đã tạo ID ổn định từ tenant, source, version, chunking version và chunk index.
- [ ] Đã xác nhận vector dimension và embedding space tương thích.
- [ ] Đã xử lý chunk cũ không còn xuất hiện trong revision mới.
- [ ] Đã kiểm tra metadata replacement, metadata fields và filter của backend.
- [ ] Đã có retry, partial-failure recovery, audit và quan sát indexing.
- [ ] Đã chạy kiểm thử add lặp, upsert lặp, delete và truy xuất sau cập nhật trên backend thật.

Chọn đúng ngữ nghĩa ghi giúp pipeline RAG có thể chạy lại an toàn, cập nhật nội dung mà không để sót chunk cũ và giữ metadata nhất quán. Hãy coi `VectorStore` là lớp API chung, còn tính idempotent, ID, schema, transaction và cách xử lý metadata là những đặc tính cần xác minh trên backend thực tế.

## Tài liệu tham khảo

- [Spring AI Reference — Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): `VectorStore.add`, `upsert`, `EmbeddedDocument`, delete và các adapter hỗ trợ.
- [Spring AI API — VectorStore 2.1.x](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/VectorStore.html): hợp đồng add/upsert/delete.
- [Spring AI 2.1.0 GA — Your own embeddings](https://spring.io/blog/2026/11/20/spring-ai-2-1-0-GA-available-now/): upsert với vector do ứng dụng cung cấp và danh sách adapter hỗ trợ.
- [Using Your Own Embeddings in Spring AI 2.1](https://spring.io/blog/2026/10/28/spring-ai-upsert-own-embeddings/): cập nhật theo ID, retry, dimension và giới hạn transaction.
- [Spring AI — Redis Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/redis.html): metadata fields, index schema và upsert.
- [Spring AI — OpenSearch Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/opensearch.html): `manageDocumentIds` và upsert.
- [Spring AI — Chroma Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/chroma.html): metadata replacement khi upsert.
