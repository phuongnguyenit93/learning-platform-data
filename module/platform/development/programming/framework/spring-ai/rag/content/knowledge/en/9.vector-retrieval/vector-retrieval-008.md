# Truy xuất có điều kiện trước khi chọn topK và hỗ trợ của từng backend

Trong ứng dụng **SPRING_AI_RAG**, tìm các vector gần câu hỏi nhất chưa đủ để tạo ra tập bằng chứng hợp lệ. Một chunk có thể rất giống câu hỏi nhưng thuộc tenant khác, nhóm người dùng không có quyền truy cập, phiên bản đã hết hiệu lực hoặc loại tài liệu không được phép dùng. Truy xuất có điều kiện (filtered retrieval) kết hợp độ tương đồng ngữ nghĩa với các điều kiện metadata để chọn đúng tập tài liệu đủ điều kiện trước khi lấy `topK` kết quả.

Spring AI biểu diễn điều kiện truy xuất bằng `SearchRequest.filterExpression`. API chung giúp ứng dụng viết filter theo một DSL thống nhất, nhưng backend sẽ chuyển biểu thức đó sang cơ chế riêng. Vì vậy, cần hiểu cả hai lớp: **điều kiện logic mà ứng dụng yêu cầu** và **cách vector database thực thi điều kiện trong thuật toán tìm kiếm**. Khác biệt này quyết định số lượng kết quả, recall, độ trễ và khả năng cách ly dữ liệu.

## 1. Truy xuất có điều kiện là gì?

Truy xuất vector thông thường nhận câu hỏi, tạo embedding, tìm các vector gần nhất và trả về tối đa `topK` Document. Nếu kho tri thức chứa nhiều tenant, loại tài liệu hoặc phiên bản, kết quả gần nhất về ngữ nghĩa có thể không phải kết quả được phép sử dụng.

Ví dụ, người dùng hỏi “Quy trình cấp quyền truy cập production là gì?”. Vector store có các chunk tương tự trong:

- Chính sách nội bộ của tenant hiện tại.
- Tài liệu công khai của một dự án khác.
- Bản nháp chưa được phê duyệt.
- Phiên bản chính sách đã hết hiệu lực.
- Hướng dẫn chỉ dành cho nhóm vận hành bảo mật.

Truy xuất có điều kiện yêu cầu tập ứng viên thỏa các điều kiện metadata trước khi xếp hạng và chọn số lượng kết quả mong muốn. Điều kiện thường gồm tenant, ACL, trạng thái phát hành, phiên bản, ngôn ngữ, thời điểm hiệu lực, loại tài liệu hoặc phạm vi sản phẩm.

```mermaid
flowchart TD
    A[Câu hỏi và danh tính đã xác thực] --> B[Tạo điều kiện metadata]
    B --> C[SearchRequest: query + filter + topK]
    C --> D[Backend áp dụng filter trong truy vấn]
    D --> E[Tìm vector gần nhất trong tập đủ điều kiện]
    E --> F[Chọn topK và áp dụng ngưỡng tương đồng]
    F --> G[Document được phép dùng làm context]
    G --> H[Prompt và mô hình sinh câu trả lời]
```

Filter metadata trả lời câu hỏi **“tài liệu nào đủ điều kiện được tìm?”**. Embedding similarity trả lời câu hỏi **“trong số tài liệu đủ điều kiện, tài liệu nào gần ý nghĩa câu hỏi nhất?”**. Hai bước này bổ sung cho nhau.

## 2. Phân biệt điều kiện cứng và điều kiện mềm

Không phải mọi điều kiện đều có cùng mức độ bắt buộc. Nên phân loại trước khi xây dựng filter:

| Loại điều kiện | Ví dụ | Cách xử lý |
| --- | --- | --- |
| Cứng về bảo mật | `tenant_id`, ACL, access group, data classification | Bắt buộc áp dụng ở tầng truy xuất hoặc partition/namespace tương ứng; không được tự động nới lỏng |
| Cứng về tính hợp lệ | `status = PUBLISHED`, thời gian hiệu lực, revision active | Phải thỏa trước khi nội dung được đưa vào prompt |
| Cứng về nghiệp vụ | `product_id`, `region`, `document_type` được yêu cầu rõ ràng | Lọc theo phạm vi câu hỏi và quy tắc nghiệp vụ |
| Mềm về mức ưu tiên | Ngôn ngữ ưu tiên, loại nội dung ưu tiên, thời gian cập nhật gần đây | Có thể dùng filter, query fallback hoặc reranking nếu chính sách cho phép |

Ví dụ, `tenant_id` và nhóm quyền không bao giờ được bỏ chỉ vì truy vấn trả về quá ít kết quả. Nếu người dùng ưu tiên tiếng Việt nhưng kho tri thức chỉ có tài liệu tiếng Anh, ứng dụng có thể tìm thêm tài liệu tiếng Anh rồi yêu cầu mô hình trả lời bằng tiếng Việt, nếu nghiệp vụ cho phép. Đây là fallback của điều kiện mềm.

Không biến điều kiện mềm thành ràng buộc cứng ngoài ý muốn. Chẳng hạn, lọc `language = 'vi-VN'` tuyệt đối có thể loại bỏ tài liệu `vi` hoặc `en` chứa bằng chứng cần thiết. Hãy định nghĩa chính sách fallback ngôn ngữ rõ ràng và đánh giá trên tập câu hỏi thực tế.

## 3. Vì sao phải lọc trước khi chọn topK?

Giả sử vector store có 10.000 chunk, trong đó chỉ 800 chunk thuộc tenant hiện tại. Nếu tìm top 5 trên toàn bộ index rồi mới loại chunk sai tenant, kết quả có thể chỉ còn 1 hoặc 2 chunk dù trong 800 chunk hợp lệ vẫn có nhiều bằng chứng liên quan hơn.

```text
Ví dụ topK = 5 trên toàn index:

Xếp hạng vector toàn cục:  A  B  C  D  E  F  G  H
Tenant hợp lệ:             x     x        x  x
Sau post-filter:           A     C        F  G

Kết quả chỉ còn 4, dù các chunk hợp lệ khác có thể xếp hạng cao hơn
nếu chỉ so sánh trong tập tài liệu của tenant.
```

Khi backend thực hiện filter trong quá trình tìm kiếm, thuật toán có thể tìm đủ `topK` kết quả gần nhất trong tập thỏa điều kiện. Nếu ứng dụng post-filter sau khi backend đã chọn `topK`, các vị trí bị loại không được tự động thay bằng ứng viên kế tiếp. Hệ thống có thể trả ít kết quả hơn, làm giảm context và chất lượng câu trả lời.

Với dữ liệu nhiều tenant, filter sau khi lấy topK còn tạo nguy cơ nghiêm trọng nếu ứng dụng quên loại kết quả trước khi dựng prompt. Không bao giờ gửi chunk chưa được xác thực quyền truy cập đến mô hình. Lọc tenant và ACL phải được áp dụng ở server-side retrieval, hoặc dùng partition/namespace/index riêng để tách dữ liệu.

## 4. Spring AI biểu diễn filter trong SearchRequest

Spring AI cung cấp hai cách tạo metadata filter:

1. Chuỗi biểu thức qua `SearchRequest.Builder.filterExpression(String)`.
2. Cây biểu thức có kiểu qua `FilterExpressionBuilder` và `Filter.Expression`.

Ví dụ chuỗi filter:

```java
SearchRequest request = SearchRequest.builder()
        .query("Quy trình cấp quyền truy cập production")
        .topK(8)
        .similarityThreshold(0.72)
        .filterExpression(
                "tenant_id == 'tenant-42' && status == 'PUBLISHED'")
        .build();

List<Document> results = vectorStore.similaritySearch(request);
```

Ví dụ dùng DSL có kiểu:

```java
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

FilterExpressionBuilder b = new FilterExpressionBuilder();
Filter.Expression filter = b.and(
        b.eq("tenant_id", "tenant-42"),
        b.eq("status", "PUBLISHED")
).build();

SearchRequest request = SearchRequest.builder()
        .query("Quy trình cấp quyền truy cập production")
        .topK(8)
        .filterExpression(filter)
        .build();

List<Document> results = vectorStore.similaritySearch(request);
```

DSL hỗ trợ các phép so sánh như `eq`, `ne`, `gt`, `gte`, `lt`, `lte`, các phép kết hợp `and`, `or`, `not` và các phép tập hợp như `in`, `nin`. Hỗ trợ thực tế của từng phép toán phụ thuộc adapter; `IS NULL` và `IS NOT NULL` chưa được triển khai ở tất cả vector store. Xem [Spring AI Metadata Filters](https://docs.spring.io/spring-ai/reference/api/vectordbs.html).

Nên ưu tiên DSL có kiểu khi xây dựng filter động từ dữ liệu ứng dụng. Tránh nối trực tiếp chuỗi người dùng nhập vào filter expression. Nếu dùng dạng chuỗi, chỉ cho phép field từ allowlist và phải mã hóa/kiểm tra giá trị theo cú pháp của DSL.

## 5. Ví dụ lọc theo tenant, quyền, trạng thái và thời điểm hiệu lực

Một truy vấn RAG thực tế thường phải kết hợp nhiều điều kiện. Ví dụ sau chỉ lấy tài liệu thuộc tenant đã xác thực, nhóm người dùng được phép truy cập, phiên bản đã phát hành, ngôn ngữ tiếng Việt và đang có hiệu lực tại thời điểm truy vấn:

```java
import java.time.Instant;
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

public class ConditionalRetriever {

    private final VectorStore vectorStore;

    public ConditionalRetriever(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> retrieve(
            String question,
            String authenticatedTenantId,
            String authorizedAccessGroup,
            Instant asOf) {

        long timestamp = asOf.toEpochMilli();
        FilterExpressionBuilder b = new FilterExpressionBuilder();

        Filter.Expression filter = b.and(
                b.eq("tenant_id", authenticatedTenantId),
                b.and(
                        b.eq("access_group", authorizedAccessGroup),
                        b.and(
                                b.eq("status", "PUBLISHED"),
                                b.and(
                                        b.eq("language", "vi-VN"),
                                        b.and(
                                                b.lte("valid_from_epoch_ms", timestamp),
                                                b.gt("valid_until_epoch_ms", timestamp)
                                        )
                                )
                        )
                )
        ).build();

        SearchRequest request = SearchRequest.builder()
                .query(question)
                .topK(12)
                .similarityThreshold(0.70)
                .filterExpression(filter)
                .build();

        return this.vectorStore.similaritySearch(request);
    }
}
```

Các tham số `authenticatedTenantId` và `authorizedAccessGroup` phải được tầng ứng dụng backend xác định từ principal, security context hoặc dịch vụ phân quyền đã xác thực. Không lấy chúng từ câu hỏi, query parameter hoặc metadata trong file người dùng tải lên. `asOf` cũng nên được tạo ở server hoặc từ yêu cầu lịch sử đã được kiểm tra quyền.

Ví dụ dùng khoảng hiệu lực nửa mở `[valid_from, valid_until)`: tại đúng thời điểm `valid_from`, tài liệu đã có hiệu lực; tại đúng `valid_until`, tài liệu không còn hiệu lực. Nếu hệ thống không có thời điểm kết thúc, hãy dùng quy ước giá trị kết thúc nhất quán trong metadata thay vì đưa `null` vào filter.

`similarityThreshold(0.70)` chỉ là giá trị minh họa. Cần hiệu chỉnh theo embedding model, distance metric, cách adapter chuyển score và bộ câu hỏi đánh giá. Điểm tương đồng không phải xác suất câu trả lời đúng. Nếu ngưỡng quá cao, truy vấn có thể trả ít hơn `topK` dù filter đúng.

## 6. TopK, similarity threshold và số ứng viên

Ba tham số có vai trò khác nhau:

| Tham số | Ý nghĩa | Cách chọn |
| --- | --- | --- |
| Filter expression | Xác định tập tài liệu đủ điều kiện | Áp dụng tenant, ACL, trạng thái, phiên bản và các điều kiện nghiệp vụ trước khi mô hình thấy nội dung |
| `topK` | Số lượng kết quả gần nhất tối đa cần trả | Chọn theo độ bao phủ bằng chứng và ngân sách context; không đặt quá lớn theo cảm tính |
| `similarityThreshold` | Loại kết quả có điểm tương đồng dưới ngưỡng | Đánh giá riêng theo model, metric và backend; có thể làm kết quả ít hơn topK |

`SearchRequest` hiện có `DEFAULT_TOP_K = 4` và `SIMILARITY_THRESHOLD_ACCEPT_ALL = 0.0`. Nếu không đặt rõ, ứng dụng sẽ dùng mặc định. Trong production nên cấu hình tường minh để có thể kiểm soát chất lượng và chi phí. <https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/SearchRequest.html>

Một số backend dùng tham số nội bộ như `numCandidates`, `efSearch`, `nprobe`, `num_candidates` hoặc `fetch_k` để điều khiển lượng ứng viên mà thuật toán ANN duyệt trước khi trả topK. Các tham số này không đồng nghĩa với `topK` của Spring AI. Ví dụ MongoDB Atlas có `numCandidates`; Elasticsearch có `num_candidates`; pgvector có `hnsw.ef_search` hoặc `ivfflat.probes`. Tăng số ứng viên thường cải thiện recall nhưng có thể tăng latency và CPU.

Với RAG, thường cần phân biệt `retrievalTopK` và `contextTopK`: truy xuất nhiều chunk đủ điều kiện để đánh giá/rerank, sau đó chỉ chọn số chunk phù hợp với ngân sách prompt. Nếu dùng `VectorStore` đơn giản, `topK` là giới hạn kết quả ở bước retrieval; reranker và bước chọn context có thể chạy sau đó.

## 7. Phân biệt pre-filter, in-search filter và post-filter

Các backend có thể áp dụng điều kiện ở những vị trí khác nhau:

| Cách thực thi | Mô tả | Ảnh hưởng |
| --- | --- | --- |
| Pre-filter | Lọc tập bản ghi trước khi tính nearest neighbors | Bảo đảm topK được chọn trong tập hợp lệ; có thể tốn kém nếu filter khớp phần lớn dữ liệu và cần quét nhiều bản ghi |
| Filter trong thuật toán tìm kiếm | Thuật toán ANN kết hợp filter khi duyệt graph/index | Cân bằng recall và latency; cần index hoặc chiến lược riêng cho filter |
| Post-filter | Tìm topK vector trước, sau đó loại kết quả không thỏa điều kiện | Có thể trả ít hơn topK và bỏ lỡ các chunk hợp lệ xếp hạng thấp hơn trong tìm kiếm toàn cục |

Không nên kết luận backend hỗ trợ pre-filter chỉ vì adapter nhận `filterExpression`. Spring AI cung cấp một biểu thức logic chung, còn adapter dịch nó sang truy vấn native. Vị trí filter trong truy vấn native và cách thuật toán ANN thực thi có thể khác nhau theo backend, phiên bản engine và loại index.

### Tình huống post-filter

Giả sử `topK = 10`, trong đó 10 ứng viên đầu tiên có 7 chunk sai tenant và 3 chunk đúng tenant. Nếu backend lấy 10 ứng viên toàn cục rồi mới lọc, kết quả còn 3. Trong khi đó, tìm kiếm trong tập tenant hợp lệ có thể tìm đủ 10 chunk khác có điểm tương đồng cao.

Post-filter có thể chấp nhận được cho điều kiện mềm, ít chọn lọc hoặc khi mục đích là lọc hiển thị sau truy vấn. Với điều kiện tenant, ACL và phân loại dữ liệu, phải bảo đảm kết quả không đủ quyền bị loại trước khi tạo prompt; tốt hơn là đẩy filter vào backend hoặc tách index/namespace.

## 8. Hỗ trợ metadata filter theo backend

Tài liệu Spring AI 2.1.0 có ví dụ chuyển `Filter.Expression` hoặc filter string sang ngôn ngữ riêng của nhiều adapter. Bảng sau tóm tắt các adapter thường gặp và những điểm cần cấu hình/kiểm chứng:

| Backend | Hỗ trợ filter trong Spring AI | Đặc điểm cần chú ý |
| --- | --- | --- |
| PostgreSQL + PGVector | Có; chuyển thành PostgreSQL JSON path expression | Với HNSW/IVFFlat approximate index, pgvector có thể lọc sau khi quét index và trả ít kết quả; cân nhắc iterative index scans, partial index hoặc partition |
| Qdrant | Có; chuyển thành payload filter | Filter được phối hợp trong quá trình tìm kiếm; tạo payload index cho field hay lọc để hỗ trợ filterable HNSW và ước lượng độ chọn lọc |
| Redis | Có; chuyển thành RediSearch query | Khai báo metadata fields và kiểu TAG/TEXT/NUMERIC trong schema; Redis chọn chiến lược filter trong KNN như BATCHES hoặc ADHOC_BF |
| Elasticsearch | Có; chuyển thành Query String Query | Với native kNN, filter đặt trong `knn.filter` là pre-filter; filter ở ngoài kNN có thể là post-filter. Kiểm tra truy vấn native của adapter/phiên bản |
| OpenSearch | Có; chuyển thành Query String Query | Cách filter phụ thuộc engine và vị trí trong truy vấn k-NN; `post_filter` luôn chạy sau search. Kiểm tra loại engine/index và truy vấn thực tế |
| MongoDB Atlas | Có; chuyển thành filter của `$vectorSearch` | Khai báo `metadata-fields-to-filter`; filter native của `$vectorSearch` là pre-filter; `numCandidates` ảnh hưởng chất lượng/chi phí ANN |
| Chroma | Có; chuyển thành `where` expression | Dùng metadata scalar và các toán tử mà Chroma hỗ trợ; kiểm thử kiểu dữ liệu và toán tử trên phiên bản Chroma triển khai |
| Pinecone | Có; chuyển thành metadata filter | Namespace có thể dùng làm ranh giới dữ liệu; kiểm tra metadata filter theo kiểu field và giới hạn của index |
| Typesense | Có; chuyển thành Typesense Search Filters | Field phải phù hợp schema và khả năng `filter_by`; kiểm tra kiểu field và cú pháp lọc của collection |
| Milvus | Có; chuyển thành Milvus filter expression | Chú ý kiểu metadata khi đọc lại: số nguyên có thể được deserialize thành `Long`, số thập phân thành `Double` |
| Apache Cassandra | Có; chuyển thành CQL | Metadata column phải là primary key hoặc được SAI index thì mới searchable |
| MariaDB Vector | Có; chuyển thành JSON path expression | Kiểm tra kiểu metadata và khả năng index/query JSON của schema đang dùng |
| Neo4j | Có; chuyển thành biểu thức `WHERE` | Field metadata được ánh xạ vào node property; kiểm tra index và kiểu dữ liệu cho các điều kiện thường dùng |
| Couchbase | Có; chuyển thành SQL++ filter | Xác minh field path, kiểu dữ liệu và index phù hợp với truy vấn |

Các liên kết adapter chính thức: [PGVector](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html), [Qdrant](https://docs.spring.io/spring-ai/reference/api/vectordbs/qdrant.html), [Redis](https://docs.spring.io/spring-ai/reference/api/vectordbs/redis.html), [Elasticsearch](https://docs.spring.io/spring-ai/reference/api/vectordbs/elasticsearch.html), [OpenSearch](https://docs.spring.io/spring-ai/reference/api/vectordbs/opensearch.html), [MongoDB Atlas](https://docs.spring.io/spring-ai/reference/api/vectordbs/mongodb.html), [Chroma](https://docs.spring.io/spring-ai/reference/api/vectordbs/chroma.html), [Pinecone](https://docs.spring.io/spring-ai/reference/api/vectordbs/pinecone.html), [Typesense](https://docs.spring.io/spring-ai/reference/api/vectordbs/typesense.html), [Milvus](https://docs.spring.io/spring-ai/reference/api/vectordbs/milvus.html), [Cassandra](https://docs.spring.io/spring-ai/reference/api/vectordbs/apache-cassandra.html), [MariaDB](https://docs.spring.io/spring-ai/reference/api/vectordbs/mariadb.html), [Neo4j](https://docs.spring.io/spring-ai/reference/api/vectordbs/neo4j.html) và [Couchbase](https://docs.spring.io/spring-ai/reference/api/vectordbs/couchbase.html).

Danh sách này mô tả hỗ trợ được tài liệu hóa ở Spring AI 2.1.0. Một adapter tùy chỉnh, phiên bản cũ hoặc backend được triển khai với schema khác có thể có khả năng khác. Hãy kiểm tra đúng release train và integration test trên hệ thống thực tế.

## 9. Khác biệt quan trọng khi dùng PGVector

PGVector cho phép viết metadata filter thành JSON path expression trong câu truy vấn SQL. Với tìm kiếm exact nearest neighbor, điều kiện SQL có thể thu hẹp tập dữ liệu trước khi sắp xếp. Tuy nhiên, khi dùng approximate HNSW hoặc IVFFlat, pgvector có thể quét một lượng ứng viên từ vector index trước rồi mới áp dụng `WHERE` filter.

Ví dụ, nếu filter chỉ khớp 5% dữ liệu, một lần quét ANN có thể không tìm đủ `topK` dù còn nhiều bản ghi hợp lệ. Đây là đặc tính của quá trình tìm kiếm approximate có filter, không nhất thiết là lỗi `SearchRequest`.

Các hướng xử lý:

- Bật iterative index scans trong pgvector khi phiên bản và cấu hình hỗ trợ, để tiếp tục quét cho đến khi có đủ kết quả hoặc đạt giới hạn scan.
- Tạo partial HNSW index khi truy vấn thường xuyên lọc theo một giá trị cố định hoặc một nhóm nhỏ giá trị.
- Partition bảng theo tenant hoặc phạm vi dữ liệu nếu mô hình truy cập phù hợp.
- So sánh recall của ANN có filter với exact search trên tập test để biết số kết quả thiếu đến từ filter hay do ANN.

Tài liệu pgvector giải thích rõ việc filter sau khi quét approximate index và iterative scans tại [pgvector Filtering](https://github.com/pgvector/pgvector#filtering). Spring AI dùng JSON path filter cho PGVector; hãy đánh giá cả truy vấn SQL thực tế lẫn cấu hình HNSW/IVFFlat.

## 10. Filter-aware search ở Qdrant và Redis

### Qdrant

Qdrant phối hợp payload filter trong quá trình tìm kiếm. Payload index giúp xác định tập điểm thỏa điều kiện, ước lượng số lượng điểm khớp và tạo các liên kết filterable cho HNSW. Nên tạo payload index trước khi ingest trên các field hay lọc như `tenant_id`, `status`, `language` hoặc `access_group`.

Khi kết hợp nhiều điều kiện rất chọn lọc, recall của HNSW có thể giảm nếu các điểm cùng thỏa mọi điều kiện không được kết nối tốt trong graph. Qdrant có ACORN để cải thiện trường hợp filter kết hợp nghiêm ngặt, nhưng chi phí tìm kiếm tăng. Hãy so sánh với exact search trên bộ truy vấn đại diện trước khi bật. Xem [Qdrant Filtering](https://qdrant.tech/documentation/search-design/vector-search-filtering/).

### Redis

Redis Search biểu diễn truy vấn hybrid bằng cú pháp filter trước rồi đến KNN, dạng `{filter query}=>[KNN ...]`. Redis có thể chọn chiến lược BATCHES hoặc ADHOC_BF dựa trên độ chọn lọc và cấu trúc index. Điều này cho phép filter tham gia vào truy vấn KNN thay vì chỉ loại kết quả ở ứng dụng.

Trong Spring AI, cần khai báo metadata field để Redis tạo schema phù hợp. Field chuỗi thường dùng TAG, nội dung tìm kiếm toàn văn dùng TEXT và số dùng NUMERIC. Field đã lưu nhưng không được khai báo trong schema có thể không xuất hiện trong kết quả search hoặc không dùng được theo cách mong đợi. Xem [Redis Vector Search](https://redis.io/docs/latest/develop/ai/search-and-query/advanced-concepts/query_syntax/) và [Spring AI Redis](https://docs.spring.io/spring-ai/reference/api/vectordbs/redis.html).

## 11. Elasticsearch, OpenSearch và MongoDB Atlas

### Elasticsearch

Elasticsearch hỗ trợ metadata filter qua Spring AI và chuyển filter portable sang Query String Query. Ở native kNN query, vị trí filter rất quan trọng: `filter` đặt bên trong mệnh đề `knn` được áp dụng trong quá trình approximate kNN search; filter ở các vị trí Query DSL khác có thể là post-filter và làm số hit cuối cùng ít hơn `k`.

Nếu cần bảo đảm pre-filter, hãy kiểm tra request native mà adapter phát ra trong phiên bản đang dùng hoặc dùng native client để đặt điều kiện vào đúng `knn.filter`. Xem [Elasticsearch kNN pre-filter and post-filter](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-knn-query).

### OpenSearch

OpenSearch có nhiều engine và cách triển khai k-NN khác nhau. Filter trong truy vấn k-NN có thể được xử lý hiệu quả tùy engine/index; `post_filter` được định nghĩa rõ là chạy sau khi kết quả search đã được lấy. Đừng đặt filter bảo mật ở `post_filter` rồi cho rằng nó đã giới hạn tập ứng viên trước topK.

Khi cần native pre-filter, hãy xác minh filter nằm trong cấu trúc k-NN mà engine hỗ trợ và kiểm tra tài liệu cho loại index (Lucene, Faiss hoặc engine đang dùng). Xem [OpenSearch k-NN filtering](https://docs.opensearch.org/latest/vector-search/filter-search-knn/post-filtering/) và [OpenSearch Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/opensearch.html).

### MongoDB Atlas

MongoDB Atlas Vector Search có trường `filter` trong `$vectorSearch` để pre-filter theo metadata trước khi trả nearest neighbors. Trong Spring AI, khai báo các metadata field được phép lọc qua `metadata-fields-to-filter`. Nếu field không có trong cấu hình/index, truy vấn filter có thể thất bại hoặc không hoạt động như mong đợi.

`numCandidates` điều khiển số ứng viên ANN cần xem xét để chọn kết quả; giá trị quá thấp có thể làm giảm recall, còn giá trị cao tăng chi phí. Đây là tham số của Atlas vector index, khác với `topK` của `SearchRequest`. Xem [MongoDB Vector Search pre-filter](https://www.mongodb.com/docs/atlas/atlas-search/operators-collectors/vectorsearch/) và [Spring AI MongoDB Atlas](https://docs.spring.io/spring-ai/reference/api/vectordbs/mongodb.html).

## 12. Thiết kế metadata và index field cho filter

Filter chỉ hoạt động tốt khi metadata được lưu nhất quán và backend có schema phù hợp. Nên thiết kế field theo mục đích truy xuất:

| Field | Kiểu gợi ý | Dùng cho |
| --- | --- | --- |
| `tenant_id` | String | Phân vùng tenant |
| `access_group` | String | ACL theo nhóm hoặc vai trò |
| `status` | String enum | `PUBLISHED`, `DRAFT`, `WITHDRAWN` |
| `document_version` | String hoặc Integer | Chọn revision |
| `language` | String | Locale như `vi-VN`, `en-US` |
| `valid_from_epoch_ms` | Long | Điều kiện thời gian bắt đầu |
| `valid_until_epoch_ms` | Long | Điều kiện thời gian kết thúc |
| `document_type` | String | Policy, manual, FAQ, runbook |
| `product_id` | String | Phạm vi sản phẩm |

Các field dùng trong filter nên là scalar và có kiểu nhất quán trên mọi chunk. Tránh lúc lưu `version_seq` dưới dạng số, lúc khác lại lưu chuỗi; tránh lúc lưu thời gian epoch, lúc khác lưu ISO string. Không dùng `null` làm trạng thái “không giới hạn” nếu backend xử lý null khác nhau; hãy chọn quy ước rõ ràng.

Một số backend cần khai báo hoặc tạo index cho metadata field:

- Redis: khai báo `MetadataField` với kiểu phù hợp trong schema.
- MongoDB Atlas: khai báo `metadata-fields-to-filter` và cấu hình vector search index.
- Cassandra: metadata column cần là primary key hoặc có SAI index.
- Qdrant: tạo payload index cho field hay lọc.
- Elasticsearch/OpenSearch: dùng mapping đúng kiểu, ví dụ keyword cho exact match và numeric/date cho range.
- Typesense: field phải có schema phù hợp với filter query.

Hãy lập danh sách field được phép lọc và kiểm tra schema trong CI/deployment. Không cho client tự gửi tên metadata field tùy ý vào truy vấn.

## 13. Xử lý truy vấn không đủ kết quả

Sau khi áp dụng filter, có thể không có kết quả hoặc ít hơn `topK`. Cần xác định nguyên nhân trước khi nới điều kiện:

1. **Không có tài liệu thỏa filter**: kiểm tra metadata khi ingest, tenant, status, version, language và khoảng hiệu lực.
2. **Filter quá chặt**: kiểm tra điều kiện mềm như ngôn ngữ hoặc loại tài liệu; áp dụng fallback đã được nghiệp vụ phê duyệt.
3. **ANN chưa tìm đủ ứng viên**: kiểm tra số ứng viên, `efSearch`, `nprobe`, `numCandidates`, iterative scan hoặc filter-aware index.
4. **Similarity threshold quá cao**: kiểm tra phân phối score và giảm ngưỡng nếu đánh giá chứng minh cần thiết.
5. **Embedding không phù hợp**: kiểm tra model, ngôn ngữ, preprocessing và nội dung chunk.

Một fallback có thể thực hiện truy vấn tiếng Việt trước, sau đó tìm thêm `vi` hoặc tài liệu đa ngôn ngữ nếu thiếu bằng chứng. Khi hợp nhất kết quả từ nhiều truy vấn, cần loại trùng theo chunk ID và giữ thông tin nguồn.

Không được tự động bỏ `tenant_id`, ACL, data classification hoặc trạng thái hợp lệ để đạt đủ `topK`. Nếu không có bằng chứng đủ điều kiện, ứng dụng nên trả lời rằng chưa tìm thấy tài liệu phù hợp thay vì mở rộng sang dữ liệu không được phép.

## 14. Đánh giá và kiểm thử filtered retrieval

Tạo bộ truy vấn kiểm thử bao gồm cả trường hợp có và không có tài liệu thỏa điều kiện. Mỗi test nên xác định tenant, người dùng/nhóm quyền, thời điểm truy vấn, ngôn ngữ và các nguồn được phép xuất hiện.

| Ca kiểm thử | Thiết lập | Kết quả mong đợi |
| --- | --- | --- |
| Đúng tenant | Hai tenant có nội dung tương tự | Chỉ trả chunk thuộc tenant hiện tại |
| ACL | Hai nhóm có quyền khác nhau | Không trả chunk ngoài nhóm được phép |
| Trạng thái | Có `PUBLISHED`, `DRAFT`, `WITHDRAWN` | Chỉ trả trạng thái được policy cho phép |
| Hiệu lực | Có phiên bản trước, hiện tại và tương lai | Chỉ trả phiên bản hiệu lực tại `asOf` |
| Ngôn ngữ | Có `vi-VN`, `vi`, `en-US` | Kết quả tuân thủ locale và fallback đã định nghĩa |
| Filter chọn lọc cao | Chỉ một phần nhỏ index thỏa điều kiện | Đo số kết quả, recall và latency |
| TopK | Có nhiều chunk đủ điều kiện | Trả tối đa K chunk gần nhất trong tập hợp lệ |
| Threshold | Tất cả kết quả dưới ngưỡng | Trả danh sách rỗng, không tự nới điều kiện |
| Field thiếu | Chunk không có metadata bắt buộc | Ingestion bị chặn hoặc chunk không được đưa vào truy xuất |
| Post-filter | So sánh native prefilter với lọc sau topK | Phát hiện underfill và chênh lệch recall |
| Backend migration | Cùng query set chạy trên hai adapter | So sánh semantics, kết quả và hiệu năng |

Các chỉ số cần theo dõi:

- `Recall@K` và `Precision@K` trên tập tài liệu đã lọc.
- Tỷ lệ truy vấn trả đủ K, trả ít hơn K và không có kết quả.
- Recall của filtered ANN so với exact search trên cùng tập điều kiện.
- Độ trễ p50/p95, số ứng viên nội bộ và chi phí truy vấn.
- Tỷ lệ kết quả bị loại ở bước hậu xử lý và lý do loại.
- Số trường hợp vi phạm tenant/ACL; mục tiêu phải bằng 0.

Khi đổi vector store hoặc nâng cấp adapter, chạy lại test filter. Một biểu thức portable không đảm bảo mọi backend có cùng hiệu năng, cách xử lý null, kiểu dữ liệu hoặc thứ tự thực thi.

## 15. Quan sát pipeline và bảo mật

Để điều tra một truy vấn thiếu kết quả hoặc trả nhầm tài liệu, log có cấu trúc nên ghi:

- Request ID, backend/adapter và tên index/collection/namespace.
- `topK`, threshold, filter version hoặc tên policy đã áp dụng.
- Số tài liệu thỏa filter, số ứng viên tìm được và số kết quả cuối.
- Thời gian embedding truy vấn, thời gian vector search và thời gian hậu xử lý.
- Loại filter (tenant, ACL, status, language, date) và trạng thái thực thi, không nhất thiết ghi giá trị nhạy cảm.
- ID chunk và source reference ở mức được phép để kiểm tra citation.

Không log raw access token, thông tin cá nhân hoặc toàn bộ nội dung chunk. Không đưa giá trị tenant/ACL có cardinality cao vào metric label; dùng trace/log có kiểm soát. Bảo đảm filter được tạo ở server sau khi xác thực và không cho mô hình tự quyết định tenant hoặc quyền truy cập.

Nếu hệ thống dùng một vector index chung cho nhiều tenant, phải áp dụng filter tenant trên mọi truy vấn, kể cả truy vấn fallback, rerank hoặc MMR. Với yêu cầu cách ly cao, cân nhắc namespace, partition, collection hoặc index riêng cho từng tenant. Filter metadata là một lớp kiểm soát truy xuất; nó không thay thế authorization ở API tải tài liệu nguồn.

## 16. Quy trình triển khai trong Spring AI RAG

1. Xác định các điều kiện cứng và mềm cho từng loại câu hỏi.
2. Chuẩn hóa metadata trên mọi chunk trước khi ghi vector store.
3. Thiết kế schema/index cho field cần lọc theo backend.
4. Lấy tenant và quyền từ security context, không nhận từ nội dung người dùng.
5. Tạo `Filter.Expression` bằng DSL và ghép vào `SearchRequest` cùng `topK` và threshold.
6. Kiểm tra backend có thực thi filter trong search hay post-filter; dùng native query/partition khi cần bảo đảm prefilter.
7. Đo filtered recall, số kết quả, latency và chi phí trên tập câu hỏi đại diện.
8. Thiết kế fallback chỉ cho điều kiện mềm; không nới điều kiện bảo mật.
9. Kiểm tra lại citation và quyền truy cập khi mở tài liệu nguồn.
10. Chạy integration test sau mỗi lần đổi adapter, schema, index hoặc phiên bản Spring AI.

Truy xuất có điều kiện giúp hệ thống chọn bằng chứng trong đúng phạm vi dữ liệu và quyền truy cập. Khi filter được áp dụng đúng trước bước chọn topK theo semantics của backend, Spring AI RAG có thể giảm nhiễu, tránh underfill do post-filter, giữ ranh giới tenant và đưa ngữ cảnh phù hợp hơn vào mô hình.

## Tài liệu tham khảo

- [Spring AI 2.1.0 — Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): `SearchRequest`, `topK`, similarity threshold và metadata filter DSL.
- [Spring AI 2.1.x — SearchRequest API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/SearchRequest.html): default topK, threshold và filter expression.
- [Spring AI 2.1.x — FilterExpressionBuilder API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/filter/FilterExpressionBuilder.html): các phép so sánh và kết hợp biểu thức filter.
- [Spring AI — PGVector](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html): metadata JSON path filter.
- [pgvector — Filtering](https://github.com/pgvector/pgvector#filtering): filter với approximate index và iterative index scans.
- [Spring AI — Qdrant](https://docs.spring.io/spring-ai/reference/api/vectordbs/qdrant.html) và [Qdrant — Vector Search Filtering](https://qdrant.tech/documentation/search-design/vector-search-filtering/): payload filter, payload index và filter-aware HNSW.
- [Spring AI — Redis](https://docs.spring.io/spring-ai/reference/api/vectordbs/redis.html) và [Redis — Query Syntax](https://redis.io/docs/latest/develop/ai/search-and-query/advanced-concepts/query_syntax/): filter kết hợp KNN.
- [Spring AI — Elasticsearch](https://docs.spring.io/spring-ai/reference/api/vectordbs/elasticsearch.html) và [Elasticsearch — kNN Filter](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-knn-query): pre-filter và post-filter.
- [Spring AI — OpenSearch](https://docs.spring.io/spring-ai/reference/api/vectordbs/opensearch.html) và [OpenSearch — k-NN Filtering](https://docs.opensearch.org/latest/vector-search/filter-search-knn/post-filtering/): filter trong truy vấn k-NN và post-filter.
- [Spring AI — MongoDB Atlas](https://docs.spring.io/spring-ai/reference/api/vectordbs/mongodb.html) và [MongoDB — Vector Search Filter](https://www.mongodb.com/docs/atlas/atlas-search/operators-collectors/vectorsearch/): metadata fields và pre-filter.
- [Spring AI — Chroma](https://docs.spring.io/spring-ai/reference/api/vectordbs/chroma.html), [Pinecone](https://docs.spring.io/spring-ai/reference/api/vectordbs/pinecone.html), [Typesense](https://docs.spring.io/spring-ai/reference/api/vectordbs/typesense.html), [Milvus](https://docs.spring.io/spring-ai/reference/api/vectordbs/milvus.html), [Cassandra](https://docs.spring.io/spring-ai/reference/api/vectordbs/apache-cassandra.html), [MariaDB](https://docs.spring.io/spring-ai/reference/api/vectordbs/mariadb.html), [Neo4j](https://docs.spring.io/spring-ai/reference/api/vectordbs/neo4j.html) và [Couchbase](https://docs.spring.io/spring-ai/reference/api/vectordbs/couchbase.html): cú pháp metadata filter theo adapter.
