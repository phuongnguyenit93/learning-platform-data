# Kết hợp tìm kiếm từ khóa với tìm kiếm vector theo khả năng của kho

Tìm kiếm từ khóa và tìm kiếm vector giải quyết hai kiểu nhu cầu khác nhau. Lexical search tìm các từ, cụm từ và định danh xuất hiện trong tài liệu; vector search tìm nội dung có ý nghĩa gần với câu hỏi ngay cả khi cách diễn đạt khác nhau. Kết hợp hai nhánh giúp hệ thống vừa giữ được độ chính xác của từ khóa vừa mở rộng khả năng tìm tài liệu theo ngữ nghĩa.

Trong ứng dụng Spring AI, cách triển khai phụ thuộc vào khả năng của VectorStore đang sử dụng. Một số backend có native hybrid search, cho phép chạy truy vấn từ khóa và truy vấn vector trong cùng một request rồi hợp nhất ranking ở phía server. Với backend chỉ cung cấp similarity search qua interface VectorStore, ứng dụng có thể gọi một search adapter cho lexical search, gọi VectorStore cho dense retrieval và hợp nhất hai danh sách kết quả.

Không nên giả định mọi VectorStore đều có cùng API hybrid hoặc cùng cách tính điểm. Bài viết trình bày nguyên lý lexical và dense retrieval, hai cách triển khai hybrid, kỹ thuật Reciprocal Rank Fusion (RRF), cách giữ filter và quyền truy cập nhất quán, tích hợp với Spring AI, và quy trình benchmark để chọn cách kết hợp phù hợp.

## 1. Hai cách tìm kiếm bổ sung cho nhau

### 1.1. Tìm kiếm từ khóa (lexical search)

Lexical search so khớp từ và cụm từ trong truy vấn với nội dung được lập chỉ mục. Các search engine thường dùng inverted index và thuật toán xếp hạng như BM25.

Ví dụ truy vấn:

~~~text
Spring AI PgVectorStore max-document-batch-size
~~~

Lexical search có thể ưu tiên tài liệu chứa chính xác tên PgVectorStore và max-document-batch-size. Đây là ưu điểm khi truy vấn có:

- Tên class, method, package hoặc API.
- Mã lỗi, mã sản phẩm, số hợp đồng hoặc ID.
- Phiên bản, tên trường metadata và giá trị cấu hình.
- Cụm từ hoặc câu trích dẫn cần tìm chính xác.
- Từ khóa hiếm có giá trị phân biệt cao.

Lexical search có thể bỏ sót tài liệu diễn đạt cùng ý bằng từ khác. Nếu người dùng hỏi "làm sao giới hạn số đoạn ghi vào kho vector" thì tài liệu chứa cụm "batch size" có thể không được xếp cao nếu không có từ khóa chung.

### 1.2. Tìm kiếm vector (dense semantic search)

Vector search chuyển câu hỏi và nội dung tài liệu thành embedding. Hệ thống tìm các vector gần nhau theo metric đã cấu hình, chẳng hạn cosine similarity, dot product hoặc Euclidean distance.

Ví dụ truy vấn:

~~~text
Làm sao kiểm soát số tài liệu được ghi trong một lần vào kho vector?
~~~

Vector search có thể tìm được tài liệu nói về max-document-batch-size dù câu hỏi không chứa chính xác tên property. Nó hữu ích khi:

- Người dùng diễn đạt tự nhiên hoặc không biết thuật ngữ kỹ thuật.
- Câu hỏi dùng từ đồng nghĩa hoặc cách nói khác tài liệu.
- Cần tìm nội dung liên quan theo ngữ cảnh.
- Cần truy xuất nhiều đoạn bổ sung để trả lời câu hỏi tổng hợp.

Vector search có thể xếp hạng thấp tài liệu chứa mã hoặc chuỗi chính xác nếu embedding không xem định danh đó là tín hiệu nổi bật. Nó cũng có thể trả về tài liệu cùng chủ đề nhưng không chứa chi tiết mà người dùng yêu cầu.

### 1.3. So sánh nhanh

| Khía cạnh | Lexical search | Dense vector search |
|---|---|---|
| Tín hiệu chính | Từ, cụm từ và thống kê term | Khoảng cách giữa embedding |
| Mạnh ở | Exact term, ID, tên API, mã lỗi | Ngữ nghĩa, paraphrase, ý định |
| Điểm số | Ví dụ BM25 | Similarity/distance theo metric |
| Phụ thuộc model embedding | Không bắt buộc | Có |
| Nhạy với từ đồng nghĩa | Phụ thuộc analyzer/synonym | Thường xử lý tốt hơn |
| Tìm mã định danh | Thường chính xác hơn | Có thể không ổn định |
| Ngôn ngữ | Phụ thuộc analyzer, tokenizer | Phụ thuộc model embedding |
| Chi phí | Index và query lexical | Embedding, vector index và query |

Hai loại search không cạnh tranh để thay thế nhau. Với nhiều ứng dụng, chúng là hai nguồn candidate có tín hiệu khác nhau.

## 2. Khi nào nên dùng hybrid search?

Hybrid search đặc biệt hữu ích khi một truy vấn vừa có ý nghĩa tổng quát vừa chứa chi tiết cần khớp chính xác.

Ví dụ:

| Truy vấn | Lexical search đóng góp | Vector search đóng góp |
|---|---|---|
| PGVEC-042 dimension 1536 | Bắt đúng mã lỗi và dimension | Tìm hướng dẫn giải thích lỗi tương tự |
| EmbeddingModel timeout khi ingest PDF | Bắt tên API và thuật ngữ | Tìm bài mô tả cùng tình huống dù khác từ |
| cách lọc tài liệu theo tenant | Tìm các đoạn có tenant, filter | Tìm cách triển khai phân quyền theo ngữ nghĩa |
| max-document-batch-size | Tìm đúng property | Tìm tài liệu giải thích giới hạn batch |
| không truy xuất được bản mới nhất | Bắt version, latest, active | Tìm quy trình versioning và cập nhật index |

Hybrid search không phải lúc nào cũng cần thiết. Nếu ứng dụng chỉ tìm mã lỗi hoặc ID, lexical search có thể đủ. Nếu người dùng đặt câu hỏi ngôn ngữ tự nhiên và corpus không phụ thuộc định danh chính xác, vector search có thể đủ. Hãy dùng hybrid khi benchmark cho thấy hai nhánh bổ sung giá trị cho nhau.

## 3. Kiến trúc hybrid retrieval

Một pipeline tổng quát:

~~~text
                       User Query
                           |
                   Query normalization
                           |
                Build tenant / ACL filters
                           |
              +------------+-------------+
              |                          |
              v                          v
       Lexical Search              Dense Vector Search
       BM25 / exact terms           EmbeddingModel
              |                          |
              v                          v
       Keyword candidates          Vector candidates
              |                          |
              +------------+-------------+
                           |
                    Candidate merge
                           |
                    Dedup by stable ID
                           |
                  Rank fusion (RRF / score)
                           |
                     Optional reranker
                           |
                      Final top-k
                           |
                      RAG context
~~~

Mỗi nhánh có thể chạy độc lập hoặc backend có thể thực hiện cả hai trong một request. Dù dùng cách nào, cần giữ nhất quán:

- Cùng phạm vi tenant và quyền truy cập.
- Cùng quy tắc trạng thái tài liệu và version.
- ID ổn định để nhận diện cùng một chunk ở hai nhánh.
- Candidate depth đủ rộng trước khi fusion.
- Một quy tắc ranking rõ ràng và có thể benchmark.

Nếu filter chỉ được áp dụng sau khi hợp nhất, candidate từ một nhánh có thể chứa tài liệu ngoài phạm vi được phép. Với dữ liệu phân quyền, mỗi nhánh phải áp dụng filter server-side trước khi kết quả được đưa vào fusion.

## 4. Hai cách triển khai: native hybrid và hợp nhất ở ứng dụng

### 4.1. Native hybrid search của backend

Một số search engine hỗ trợ truy vấn lexical và vector trong cùng một request. Backend chịu trách nhiệm:

1. Chạy query lexical.
2. Chạy query vector.
3. Áp dụng filter chung hoặc filter riêng theo khả năng API.
4. Hợp nhất candidate và ranking.
5. Trả về một danh sách đã xếp hạng.

Ưu điểm:

- Ít round-trip từ ứng dụng tới search backend.
- Backend có thể tối ưu candidate generation và fusion.
- Có thể giữ filter, shard và index context trong cùng request.
- Có thể cung cấp explain/profile cho từng nhánh.
- Có thể hỗ trợ pagination và score fusion theo semantics riêng.

Cần kiểm tra native hybrid có hỗ trợ các tính năng ứng dụng cần hay không: filter ACL, weighting, RRF, score normalization, candidate window, pagination, reranking và giải thích ranking.

Ví dụ truy vấn minh họa theo kiểu hybrid query của search engine:

~~~json
{
  "size": 10,
  "query": {
    "hybrid": {
      "queries": [
        {
          "multi_match": {
            "query": "PGvector batch size",
            "fields": ["title^2", "content"]
          }
        },
        {
          "knn": {
            "content_vector": {
              "vector": [0.12, 0.08, 0.31],
              "k": 100
            }
          }
        }
      ]
    }
  }
}
~~~

Đây là cấu trúc minh họa; tên field, vector và cách cấu hình fusion phải theo backend. Ví dụ OpenSearch dùng hybrid query kết hợp các query clause và search pipeline hoặc fusion mode. Elasticsearch có các retriever và cơ chế RRF tương ứng. Không sao chép nguyên request này sang mọi sản phẩm.

### 4.2. Hợp nhất hai nhánh ở tầng ứng dụng

Nếu backend không có native hybrid hoặc Spring AI integration chưa bộc lộ chức năng đó qua abstraction chung, ứng dụng có thể:

1. Gọi lexical search qua KeywordSearchPort.
2. Gọi VectorStore.similaritySearch() cho dense retrieval.
3. Chuẩn hóa ID và metadata.
4. Hợp nhất danh sách bằng RRF hoặc score fusion.
5. Rerank candidate nếu cần.

Ưu điểm:

- Có thể kết hợp nhiều backend hoặc nguồn dữ liệu.
- Không phụ thuộc một API hybrid cụ thể.
- Dễ kiểm soát logic fallback và feature flag.
- Có thể thay lexical engine hoặc VectorStore độc lập.

Giới hạn:

- Thường cần hai request và có thể tăng latency.
- Ứng dụng phải quản lý timeout, lỗi từng nhánh và concurrency.
- Filter, pagination và candidate window cần đồng bộ.
- Phải tự hợp nhất ranking và deduplicate.
- Không tận dụng được một số tối ưu native của backend.

### 4.3. Chọn cách nào?

| Điều kiện | Hướng triển khai nên đánh giá |
|---|---|
| Backend có native hybrid đầy đủ và filter phù hợp | Ưu tiên native hybrid |
| Backend chỉ cung cấp vector similarity qua Spring AI | Dùng lexical adapter và VectorStore rồi fusion |
| Lexical và vector nằm ở hai hệ thống khác nhau | Fusion ở ứng dụng hoặc retrieval gateway |
| Cần kết hợp nhiều nguồn candidate | Fusion ở ứng dụng |
| Cần ranking native, explain và pagination của search engine | Dùng native API qua adapter |
| Cần portability giữa nhiều VectorStore | Giữ orchestration ở application layer, nhưng tách capability-specific code |

Không có quy tắc bắt buộc rằng native luôn tốt hơn. Hãy so sánh latency, relevance, filter correctness, vận hành và khả năng quan sát trên dữ liệu thật.

## 5. Spring AI cung cấp gì cho từng nhánh?

Spring AI cung cấp abstraction VectorStore và SearchRequest cho dense similarity search. Một request có thể đặt query, topK, similarity threshold và metadata filter.

Ví dụ:

~~~java
SearchRequest request = SearchRequest.builder()
    .query(query)
    .topK(50)
    .similarityThreshold(0.0)
    .filterExpression("tenantId == 'tenant-01' && status == 'active'")
    .build();

List<Document> vectorCandidates =
    vectorStore.similaritySearch(request);
~~~

Đoạn code trên thực hiện vector search. VectorStore không định nghĩa một hợp đồng lexical search hoặc một API hybrid fusion thống nhất cho mọi backend. Lexical search cần được thực hiện qua search engine API, repository hoặc một adapter ứng dụng.

Một số provider Spring AI có thể cung cấp native client để truy cập tính năng riêng của backend. Nếu cần hybrid query, ứng dụng có thể tạo adapter dùng native client đó. Ví dụ tài liệu Spring AI cho Elasticsearch và OpenSearch mô tả cách truy cập client native; tính năng cụ thể cần đối chiếu đúng phiên bản provider.

Một cách tách interface ở tầng ứng dụng:

~~~java
public interface KeywordSearchPort {
    List<Document> search(
        String query,
        int limit,
        SearchScope scope
    );
}

public interface HybridSearchPort {
    List<HybridHit> search(
        String query,
        SearchScope scope,
        int finalTopK
    );
}
~~~

KeywordSearchPort che giấu cú pháp truy vấn của search engine. HybridSearchPort điều phối hai nhánh và fusion. Tầng nghiệp vụ không cần phụ thuộc trực tiếp vào DSL riêng của Elasticsearch, OpenSearch hoặc một nhà cung cấp khác.

## 6. Chuẩn hóa query trước khi chạy hai nhánh

Hai nhánh cần nhận một truy vấn nhất quán, nhưng có thể cần cách chuẩn bị khác nhau.

### 6.1. Giữ nguyên chuỗi định danh

Không nên xóa hoặc biến đổi các token quan trọng:

- Tên class, method và package.
- Mã lỗi và mã sản phẩm.
- Version, dimension và số liệu.
- Chuỗi trong dấu nháy hoặc code.
- Tên property và cấu hình.

Lexical branch cần giữ các token này để exact matching. Dense branch có thể dùng query đầy đủ, hoặc một query rewrite nhẹ nếu có đánh giá chứng minh lợi ích.

### 6.2. Tách filter khỏi query text

Các điều kiện như tenant, language, version và status nên được truyền thành filter, không chỉ thêm vào câu văn rồi kỳ vọng embedding hiểu đúng.

Ví dụ:

~~~java
public record SearchScope(
    String tenantId,
    String language,
    String documentStatus
) {}
~~~

Từ SearchScope, ứng dụng tạo filter expression hoặc filter object phù hợp với từng backend. Không nhận raw filter expression từ client mà không validate.

### 6.3. Query expansion và synonym

Lexical search có thể dùng synonym, stemming hoặc analyzer để mở rộng từ. Dense search có thể hiểu paraphrase mà không cần mở rộng thủ công.

Nếu thực hiện query expansion, nên:

- Giữ query gốc để exact match.
- Giới hạn số biến thể.
- Không thay thế mã định danh bằng synonym.
- Đánh giá xem expansion có tạo false positives không.
- Ghi nhận biến thể nào đóng góp kết quả.

Không nên mở rộng quá nhiều query khiến số candidate và latency tăng mà relevance không cải thiện.

## 7. Hợp nhất ranking bằng Reciprocal Rank Fusion

Lexical score và vector similarity thường không cùng thang đo. BM25 có thể trả điểm 12.4, trong khi cosine similarity nằm quanh 0.8. Cộng trực tiếp hai giá trị có thể làm một nhánh chi phối chỉ vì scale số học lớn hơn.

Reciprocal Rank Fusion (RRF) dùng thứ hạng của tài liệu trong từng danh sách, thay vì dùng trực tiếp score.

Công thức:

\[
RRF(d) =
\sum_{r \in R}
\frac{1}{k + rank_r(d)}
\]

Trong đó:

- d là Document hoặc chunk.
- R là các danh sách kết quả, ví dụ lexical và vector.
- rank_r(d) là vị trí của d trong danh sách r, bắt đầu từ 1.
- k là rank constant giúp điều chỉnh mức giảm đóng góp theo thứ hạng.

Nếu một tài liệu đứng cao ở cả hai danh sách, nó nhận đóng góp từ cả hai nhánh. Tài liệu chỉ xuất hiện ở một nhánh vẫn có thể được giữ lại.

### 7.1. Ví dụ tính RRF

Giả sử hai nhánh trả về:

| Document | Lexical rank | Vector rank |
|---|---:|---:|
| A | 1 | 4 |
| B | 2 | 1 |
| C | 3 | Không có |
| D | Không có | 2 |
| E | 5 | 3 |

Với rank constant k=60, điểm RRF của A:

\[
RRF(A) = \frac{1}{60+1} + \frac{1}{60+4}
\]

Điểm RRF của B:

\[
RRF(B) = \frac{1}{60+2} + \frac{1}{60+1}
\]

B nhận điểm cao hơn vì xếp hạng tốt ở cả hai nhánh. Điểm RRF không phải xác suất liên quan và không nên so sánh trực tiếp giữa các query khác nhau.

### 7.2. Weighted RRF

Nếu lexical và vector có mức quan trọng khác nhau, có thể dùng trọng số:

\[
WRRF(d) =
w_l \frac{1}{k + rank_l(d)}
+
w_v \frac{1}{k + rank_v(d)}
\]

Trong đó w_l và w_v là trọng số của lexical và vector; có thể chuẩn hóa tổng bằng 1.

Ví dụ, truy vấn có mã API hoặc error code có thể tăng trọng số lexical. Câu hỏi diễn đạt tự nhiên, ít định danh, có thể tăng trọng số vector. Trọng số phải được hiệu chỉnh bằng tập query có relevance labels.

### 7.3. RRF không giữ khoảng cách score

RRF chỉ sử dụng rank. Nó không phân biệt việc tài liệu đứng thứ nhất vượt xa thứ hai hay chỉ hơn một chút về score.

Ưu điểm là không cần chuẩn hóa BM25 score với cosine similarity. Nhược điểm là có thể bỏ qua thông tin về khoảng cách giữa các score. Nếu score margin có ý nghĩa và backend cung cấp normalization ổn định, có thể thử score-based fusion.

## 8. Score-based fusion và chuẩn hóa

Một phương án khác là chuẩn hóa score của mỗi nhánh về cùng một miền rồi kết hợp.

Ví dụ min-max normalization:

\[
s' = \frac{s - s_{\min}}{s_{\max} - s_{\min}}
\]

Sau đó kết hợp:

\[
S(d) = \alpha \cdot s'_{\text{lexical}}(d)
+ (1-\alpha) \cdot s'_{\text{vector}}(d)
\]

Cần xử lý trường hợp s_max bằng s_min, tài liệu không xuất hiện trong một nhánh và score có chiều càng cao càng tốt hay càng thấp càng tốt.

Các kỹ thuật chuẩn hóa khác có thể gồm L2 hoặc z-score. Mỗi kỹ thuật có giả định riêng và có thể nhạy với phân phối candidate hiện tại.

Rủi ro của score-based fusion:

- BM25 score thay đổi theo corpus, analyzer và query.
- Vector score phụ thuộc model, metric và backend.
- Min-max phụ thuộc các candidate trong cửa sổ hiện tại.
- Query khác nhau có phân phối score khác nhau.
- Một outlier có thể làm co hẹp khoảng score của phần còn lại.

Vì vậy, RRF thường là điểm bắt đầu dễ kiểm soát khi chưa có dữ liệu hiệu chỉnh. Score-based fusion đáng thử khi có relevance judgments đủ tốt và muốn giữ thông tin về score margin.

## 9. Ví dụ hợp nhất hai danh sách bằng RRF trong Java

Ví dụ sau minh họa fusion ở tầng ứng dụng. KeywordSearchPort là adapter do ứng dụng triển khai; VectorStore là abstraction Spring AI. Cả hai nhánh phải trả cùng định danh chunk ổn định.

~~~java
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class HybridRetrievalService {

    private static final int CANDIDATE_K = 50;
    private static final int RRF_K = 60;

    private final VectorStore vectorStore;
    private final KeywordSearchPort keywordSearchPort;

    public HybridRetrievalService(
            VectorStore vectorStore,
            KeywordSearchPort keywordSearchPort) {
        this.vectorStore = vectorStore;
        this.keywordSearchPort = keywordSearchPort;
    }

    public List<HybridHit> search(
            String query,
            SearchScope scope,
            int finalTopK) {

        List<Document> lexical = keywordSearchPort.search(
            query, CANDIDATE_K, scope
        );

        SearchRequest vectorRequest = SearchRequest.builder()
            .query(query)
            .topK(CANDIDATE_K)
            .similarityThreshold(0.0)
            .filterExpression(scope.toVectorFilter())
            .build();

        List<Document> semantic =
            vectorStore.similaritySearch(vectorRequest);

        Map<String, FusionEntry> fused = new HashMap<>();

        addRanks(fused, lexical, "lexical", 1.0);
        addRanks(fused, semantic, "vector", 1.0);

        return fused.values().stream()
            .sorted(Comparator.comparingDouble(
                FusionEntry::score
            ).reversed())
            .limit(finalTopK)
            .map(FusionEntry::toHit)
            .toList();
    }

    private static void addRanks(
            Map<String, FusionEntry> fused,
            List<Document> documents,
            String channel,
            double weight) {

        for (int i = 0; i < documents.size(); i++) {
            Document document = documents.get(i);
            String key = stableChunkId(document);

            FusionEntry entry = fused.computeIfAbsent(
                key, ignored -> new FusionEntry(document)
            );

            entry.add(
                channel,
                weight / (RRF_K + i + 1)
            );
        }
    }

    private static String stableChunkId(Document document) {
        Object canonicalId =
            document.getMetadata().get("canonicalChunkId");

        if (canonicalId != null) {
            return canonicalId.toString();
        }

        if (document.getId() == null || document.getId().isBlank()) {
            throw new IllegalArgumentException(
                "Search result must have a stable chunk ID"
            );
        }

        return document.getId();
    }

    private static final class FusionEntry {
        private final Document document;
        private double score;
        private final Set<String> matchedBy = new HashSet<>();

        private FusionEntry(Document document) {
            this.document = document;
        }

        private void add(
                String channel,
                double contribution) {
            this.score += contribution;
            this.matchedBy.add(channel);
        }

        private double score() {
            return score;
        }

        private HybridHit toHit() {
            return new HybridHit(
                document, score, Set.copyOf(matchedBy)
            );
        }
    }

    public record HybridHit(
        Document document,
        double score,
        Set<String> matchedBy
    ) {}
}
~~~

Các thành phần KeywordSearchPort, SearchScope và filter builder thuộc ứng dụng. Đoạn code thể hiện nguyên lý; khi triển khai cần điều chỉnh API theo phiên bản Spring AI và backend.

Ví dụ gọi hai nhánh tuần tự để dễ đọc. Trong production, có thể chạy lexical và vector search song song bằng executor có giới hạn, đặt timeout riêng cho từng nhánh và chờ kết quả trong một deadline chung. Không dùng common pool hoặc queue không giới hạn cho workload lớn.

Lưu ý quan trọng:

- canonicalChunkId phải xác định cùng một chunk trong cả hai index.
- Không dùng parent document ID làm khóa fusion nếu nhiều chunk khác nhau của cùng tài liệu là bằng chứng riêng.
- Nếu ID lexical và vector khác nhau, cần mapping về một ID chuẩn.
- Cả hai adapter phải áp dụng cùng tenant, ACL, version và status filters.
- Candidate limit 50 và rank constant 60 chỉ là giá trị minh họa.
- Nếu một nhánh lỗi, chính sách fallback cần được xác định rõ; không nên âm thầm coi lỗi backend là danh sách rỗng.

## 10. Dùng native hybrid API qua adapter Spring AI

Nếu backend hỗ trợ hybrid native, có thể xây dựng adapter để dùng client riêng của backend và trả về HybridHit hoặc DTO ứng dụng.

~~~java
public interface NativeHybridSearchAdapter {

    List<HybridResult> search(
        String query,
        SearchScope scope,
        int candidateWindow,
        int finalTopK
    );
}
~~~

Adapter có trách nhiệm:

1. Chuyển query thành lexical clause.
2. Tạo embedding query hoặc yêu cầu backend inference nếu cấu hình hỗ trợ.
3. Đặt filter server-side cho cả hai nhánh.
4. Cấu hình candidate window.
5. Chọn RRF hoặc score normalization.
6. Trả kết quả cùng ID, metadata, rank/score và nguồn đóng góp.

Một cấu hình native hybrid thường có các phần:

~~~text
hybrid request
  ├── keyword clause
  │     └── BM25 / match / multi_match
  ├── vector clause
  │     └── kNN / neural query
  ├── shared filter
  └── fusion
        ├── RRF
        └── hoặc normalized score combination
~~~

Không nên gọi native client trực tiếp rải rác trong controller và service nghiệp vụ. Đặt phần đặc thù backend trong adapter giúp dễ benchmark, thay backend và kiểm soát phiên bản API.

## 11. Candidate depth và cửa sổ fusion

Nếu chỉ lấy top-5 từ mỗi nhánh rồi fusion, tài liệu đứng thứ 6 trong lexical nhưng đứng thứ nhất trong vector sẽ không được biết đến từ lexical branch. Candidate depth quá thấp có thể làm mất các kết quả tốt trước khi fusion.

Cần phân biệt:

- finalTopK: số kết quả trả cho người dùng hoặc RAG.
- candidateK: số kết quả lấy từ mỗi nhánh trước fusion.
- windowSize: số candidate backend dùng trong bước native fusion.
- rerankK: số kết quả chuyển sang reranker.

Ví dụ:

~~~text
Lexical top-50 --------+
                       |
                       +--> RRF --> Top-20 --> Reranker --> Final top-8
                       |
Vector top-50 --------+
~~~

CandidateK lớn hơn finalTopK giúp có thêm cơ hội tìm kết quả tốt. Nhưng candidate quá lớn làm tăng latency, memory và chi phí reranking.

Đối với native hybrid, cần đọc rõ semantics candidate window của backend. Một số hệ thống giới hạn số candidate theo shard hoặc segment; số kết quả thực tế có thể tăng theo số shard. Không nên giả định size, k và fusion window là cùng một tham số.

## 12. Filter và authorization phải nhất quán giữa hai nhánh

Đây là yêu cầu quan trọng trong hệ thống multi-tenant hoặc dữ liệu có phân loại.

Giả sử người dùng thuộc tenant A. Nếu vector branch lọc tenantId=A nhưng lexical branch không áp dụng filter, kết quả của tenant B có thể đi vào candidate list và sau đó được fusion hoặc đưa vào reranker.

Cần áp dụng cùng phạm vi ở cả hai nhánh:

~~~text
Authenticated identity
        |
        v
Server-side authorization
        |
        v
Build SearchScope
   |                 |
   v                 v
Lexical filter   Vector metadata filter
   |                 |
   +--------+--------+
            |
        Candidate merge
            |
        Final results
~~~

Nguyên tắc:

- Tenant và ACL lấy từ security context hoặc policy engine.
- Không tin tenant ID hoặc raw filter do client tự gửi.
- Mọi nhánh retrieval phải áp dụng cùng quyền truy cập.
- Citation lookup và document fetch sau retrieval cũng phải kiểm tra quyền.
- Cache key cần bao gồm tenant, user scope hoặc policy version phù hợp.
- Khi fusion nhiều nguồn, loại bỏ kết quả ngoài phạm vi trước khi chúng được log hoặc hiển thị.

Không dùng post-filter ở cuối như biện pháp duy nhất nếu dữ liệu nhạy cảm đã được trả về từ backend hoặc chuyển sang một dịch vụ khác.

## 13. Deduplicate và xử lý nhiều chunk cùng tài liệu

Một tài liệu có thể xuất hiện ở cả lexical và vector branch. Đây là trường hợp cần hợp nhất cùng một chunk để cộng rank contribution, không phải trả hai bản sao.

Hãy dùng:

- canonicalChunkId để nhận diện cùng chunk.
- parentDocumentId để nhóm các chunk thuộc cùng tài liệu.
- sourceId và sourceVersion để truy vết nguồn.
- chunkIndex hoặc offset để biết vị trí trong tài liệu.

Không nên gộp mọi chunk có cùng parent document thành một kết quả duy nhất. Một câu hỏi có thể cần hai đoạn khác nhau trong cùng tài liệu. Có thể giới hạn số chunk trên mỗi parent ở bước chọn final top-k, nhưng cần benchmark để tránh làm mất bằng chứng bổ sung.

Nếu lexical và vector index lưu hai bản sao của cùng nội dung, cần một mapping ID chuẩn hoặc canonical ID để fusion nhận diện chúng. Nếu không, RRF sẽ xem chúng là hai tài liệu khác nhau và kết quả có thể lặp.

## 14. Reranking sau khi fusion

Hybrid fusion tạo danh sách candidate tốt hơn từ nhiều tín hiệu. Với những truy vấn quan trọng, có thể đưa top-N đã hợp nhất qua reranker để xếp hạng lại theo mức phù hợp sâu hơn.

~~~text
Lexical candidates
        |
Vector candidates
        |
      Fusion
        |
    Deduplication
        |
   Rerank top-N
        |
   Final top-k
~~~

Reranker thường nhận query và từng candidate text, sau đó đánh giá cặp query-document. Nó có thể cải thiện ranking nhưng tốn compute và latency hơn retrieval ban đầu.

Cần chọn rerankK vừa đủ. Rerank 20–100 candidate có thể hợp lý trong một số workload; rerank hàng nghìn candidate có thể tốn kém. Các giá trị phải được benchmark.

Reranker không thay thế filter và authorization. Chỉ chuyển candidate đã được kiểm tra phạm vi quyền sang reranker.

## 15. Query routing: không phải query nào cũng cần hai nhánh

Có thể chọn nhánh dựa trên loại truy vấn:

| Kiểu query | Chiến lược có thể thử |
|---|---|
| Mã lỗi, UUID, tên property chính xác | Lexical ưu tiên hoặc lexical-only |
| Câu hỏi ngôn ngữ tự nhiên | Vector ưu tiên |
| Câu hỏi có mã API và ý nghĩa mô tả | Hybrid |
| Query có exact phrase trong dấu nháy | Exact/phrase lexical cộng vector |
| Query quá ngắn hoặc thiếu ngữ cảnh | Hỏi làm rõ hoặc dùng lexical suggestions |
| Query cần filter nghiêm ngặt | Chọn backend đảm bảo filter server-side |

Query classifier có thể dùng rule đơn giản trước, ví dụ phát hiện chuỗi có pattern mã lỗi, package, version hoặc ID. Không nên xây dựng một mô hình routing phức tạp trước khi có số liệu chứng minh cần thiết.

Một chiến lược thực tế là chạy hybrid mặc định cho nhóm query đã chứng minh có lợi, sau đó tối ưu bằng routing cho các trường hợp đặc biệt.

## 16. Xử lý lỗi và fallback

Hybrid search có hai nhánh nên cần chính sách lỗi rõ ràng.

| Tình huống | Cách xử lý |
|---|---|
| Lexical branch timeout, vector branch thành công | Có thể trả vector-only nếu chính sách cho phép |
| Vector branch timeout, lexical branch thành công | Có thể trả lexical-only |
| Cả hai lỗi | Trả lỗi retrieval có thể retry hoặc thông báo không thể tìm kiếm |
| Một nhánh trả rỗng hợp lệ | Fusion dùng kết quả nhánh còn lại |
| Một nhánh trả dữ liệu ngoài filter | Loại bỏ và ghi nhận lỗi cấu hình/security |
| Embedding provider rate limit | Retry có giới hạn hoặc dùng fallback đã được đánh giá |

Phân biệt lỗi với kết quả rỗng. Nếu lexical adapter lỗi nhưng code chuyển exception thành List.of(), metric có thể ghi nhận như một query bình thường và che giấu sự cố.

Nên ghi log có cấu trúc:

- queryId.
- tenantScope đã được làm mờ hoặc mã hóa phù hợp.
- lexicalLatencyMs.
- vectorLatencyMs.
- lexicalCandidateCount.
- vectorCandidateCount.
- fusionMethod.
- rerankLatencyMs.
- fallbackReason.
- finalResultCount.

Không log nội dung nhạy cảm của truy vấn hoặc tài liệu nếu không có chính sách cho phép.

## 17. Đánh giá chất lượng hybrid retrieval

Không thể kết luận hybrid tốt hơn chỉ vì số kết quả trả về nhiều hơn. Cần đánh giá bằng tập query và relevance labels.

### 17.1. Các chỉ số chính

| Metric | Mục đích |
|---|---|
| Recall@k | Đo tỷ lệ tài liệu liên quan được tìm thấy |
| Precision@k | Đo tỷ lệ kết quả top-k thực sự liên quan |
| MRR | Đánh giá vị trí kết quả liên quan đầu tiên |
| nDCG@k | Đánh giá thứ hạng có xét mức độ liên quan |
| Hit Rate@k | Query có ít nhất một kết quả đúng trong top-k |
| Duplicate rate | Tỷ lệ kết quả trùng nội dung hoặc cùng chunk |
| Filter violation rate | Tỷ lệ kết quả vi phạm phạm vi filter/ACL |
| p95/p99 latency | Độ trễ ở nhóm request chậm |
| Cost per query | Chi phí trung bình cho một lần retrieval |

### 17.2. So sánh các cấu hình

Chạy cùng tập query với:

1. Lexical-only.
2. Vector-only.
3. Hybrid RRF với trọng số bằng nhau.
4. Weighted RRF.
5. Score-based fusion.
6. Hybrid cộng reranker.

Giữ cố định corpus, chunking, embedding model và filter policy khi so sánh. Nếu thay nhiều biến cùng lúc, khó biết cải thiện đến từ đâu.

### 17.3. Chia query theo nhóm

Tập đánh giá nên có:

- Query chứa mã lỗi, ID và tên API.
- Query diễn đạt lại bằng từ đồng nghĩa.
- Query dài có nhiều điều kiện.
- Query tiếng Việt và tiếng Anh.
- Query có metadata filter.
- Query cần nhiều đoạn bằng chứng.
- Query không có tài liệu phù hợp.
- Query có exact phrase hoặc số liệu quan trọng.

Phân tích metric theo từng nhóm thay vì chỉ nhìn điểm trung bình. Hybrid có thể cải thiện exact identifier nhưng làm giảm chất lượng ở một nhóm query khác nếu weighting không phù hợp.

## 18. Điều chỉnh trọng số và rank constant

### 18.1. Rank constant

Trong RRF, rank constant điều khiển mức đóng góp giảm khi thứ hạng thấp dần.

- Giá trị nhỏ làm các vị trí đầu có ảnh hưởng lớn hơn.
- Giá trị lớn làm các vị trí sâu hơn có đóng góp gần với top đầu hơn.

Không có giá trị tối ưu chung. Hãy thử một số giá trị trên tập đánh giá và quan sát nDCG@k, MRR cùng latency.

### 18.2. Trọng số lexical và vector

Bắt đầu bằng trọng số bằng nhau là một baseline dễ hiểu. Sau đó thử:

- Lexical cao hơn cho truy vấn có ID, mã lỗi hoặc tên API.
- Vector cao hơn cho câu hỏi diễn đạt tự nhiên.
- Trọng số theo query type nếu routing có độ chính xác đủ tốt.

Không nên đặt trọng số theo cảm tính rồi coi đó là cấu hình cuối. Lưu kết quả thử nghiệm và chọn theo mục tiêu retrieval.

### 18.3. Candidate window

Nếu candidate window quá nhỏ, RRF không thể thưởng cho một tài liệu tốt ở nhánh khác vì tài liệu đó chưa lọt vào danh sách. Nếu quá lớn, chi phí search và fusion tăng.

Thử nhiều candidateK trong cùng điều kiện tải, đo cả chất lượng lẫn latency.

## 19. Những sai lầm thường gặp

### 19.1. Cộng trực tiếp BM25 score và cosine similarity

Hai score có thang đo khác nhau. Dùng RRF hoặc normalization được benchmark thay vì cộng thô.

### 19.2. Cho rằng Spring AI VectorStore luôn hỗ trợ native hybrid

VectorStore cung cấp abstraction dense similarity search và metadata filter. Hybrid lexical+dense cần native API riêng hoặc orchestration của ứng dụng.

### 19.3. Chỉ chạy vector search rồi gọi đó là hybrid

Hybrid cần có tín hiệu lexical thực sự, chẳng hạn BM25, exact term hoặc sparse retrieval, và một bước kết hợp ranking.

### 19.4. Lấy quá ít candidate

Nếu mỗi nhánh chỉ trả final top-k, tài liệu tốt ở nhánh kia có thể không có cơ hội vào kết quả cuối. Hãy over-fetch có giới hạn rồi fusion.

### 19.5. Dùng ID khác nhau giữa hai index

Cùng một chunk có thể bị xem như hai kết quả khác nhau. Hãy dùng canonical chunk ID hoặc mapping ổn định.

### 19.6. Áp dụng filter không nhất quán

Một nhánh bỏ sót tenant/ACL filter có thể đưa dữ liệu ngoài quyền vào kết quả. Mỗi nhánh phải kiểm soát quyền trước fusion.

### 19.7. Không đo query latency tổng thể

Hai request song song có thể tăng latency tổng nếu một nhánh chậm. Đo thời gian từng nhánh và tổng pipeline.

### 19.8. Không xử lý partial failure

Một nhánh timeout không giống một nhánh trả rỗng. Ghi nhận fallback để quan sát chất lượng và độ ổn định.

### 19.9. Rerank quá nhiều candidate

Reranker tốn tài nguyên hơn retrieval cơ bản. Chỉ chuyển một cửa sổ candidate đã được fusion và lọc quyền.

## 20. Quy trình triển khai hybrid retrieval

1. **Phân tích query:** xác định nhóm truy vấn cần exact term và nhóm cần semantic recall.
2. **Xác định capability backend:** native hybrid, lexical API, vector API, filter và RRF/score fusion.
3. **Chuẩn hóa định danh:** bảo đảm lexical và vector index có canonical chunk ID.
4. **Chuẩn hóa filter:** tạo SearchScope từ security context và áp dụng cho cả hai nhánh.
5. **Tạo baseline:** đo lexical-only và vector-only trên cùng tập query.
6. **Triển khai fusion:** ưu tiên native hybrid nếu đáp ứng yêu cầu; nếu không, dùng RRF ở application layer.
7. **Chọn candidate depth:** over-fetch vừa đủ để không mất kết quả liên quan.
8. **Thêm reranker nếu cần:** benchmark lợi ích relevance so với latency và chi phí.
9. **Thiết kế fallback:** xử lý partial failure, timeout và rate limit.
10. **Benchmark:** so sánh Recall@k, Precision@k, MRR, nDCG, p95/p99 và cost.
11. **Theo dõi production:** log đóng góp của từng nhánh, fallback, filter và số candidate.
12. **Hiệu chỉnh định kỳ:** cập nhật trọng số khi corpus, embedding model hoặc query distribution thay đổi.

## 21. Checklist triển khai

- [ ] Đã xác định query nào cần lexical, vector hoặc hybrid.
- [ ] Lexical branch có analyzer, synonym và exact matching phù hợp.
- [ ] Vector branch dùng EmbeddingModel tương thích với index.
- [ ] Đã xác minh backend có native hybrid API hay chỉ dense VectorStore API.
- [ ] Nếu dùng native API, đã kiểm tra filter, candidate window, fusion và pagination.
- [ ] Nếu fusion ở ứng dụng, đã có adapter lexical và VectorStore retrieval.
- [ ] Hai nhánh dùng canonical chunk ID ổn định.
- [ ] Đã phân biệt chunk ID với parent document ID.
- [ ] Filter tenant, ACL, version và status được áp dụng cho cả hai nhánh.
- [ ] Không tin raw filter hoặc tenant ID từ client.
- [ ] Đã chọn RRF hoặc score fusion dựa trên benchmark.
- [ ] Đã điều chỉnh candidateK và rank constant bằng relevance labels.
- [ ] Đã xử lý duplicate giữa hai danh sách.
- [ ] Đã quyết định có cần reranker không.
- [ ] Có fallback rõ ràng khi một nhánh timeout hoặc lỗi.
- [ ] Đã phân biệt lỗi backend với kết quả rỗng hợp lệ.
- [ ] Đã đo Recall@k, Precision@k, MRR, nDCG và duplicate rate.
- [ ] Đã đo p95/p99 latency và cost per query.
- [ ] Đã chạy benchmark với query tiếng Việt, tiếng Anh, mã lỗi và exact phrase.
- [ ] Có log để biết mỗi kết quả đến từ lexical, vector hay cả hai.

## 22. Ghi nhớ

- Lexical search mạnh ở exact term, mã lỗi, tên API và định danh; dense vector search mạnh ở ngữ nghĩa và cách diễn đạt khác nhau.
- Hybrid search kết hợp hai tín hiệu để tăng khả năng tìm đúng tài liệu cho query vừa có từ khóa chính xác vừa có ý nghĩa tổng quát.
- Spring AI VectorStore và SearchRequest cung cấp dense similarity search, top-k, threshold và metadata filter; không có một API hybrid lexical+dense chung cho mọi provider.
- Dùng native hybrid API khi backend hỗ trợ đầy đủ; nếu không, gọi lexical adapter và VectorStore rồi fusion ở application layer.
- RRF kết hợp thứ hạng nên không cần BM25 score và vector similarity nằm trên cùng thang đo.
- Score-based fusion cần normalization và benchmark vì phân phối score có thể khác nhau giữa query và backend.
- Candidate depth phải lớn hơn final top-k ở mức hợp lý để fusion có đủ tài liệu.
- Hai nhánh cần canonical chunk ID và filter/ACL nhất quán.
- Reranker có thể cải thiện ranking sau fusion nhưng làm tăng latency và chi phí.
- Đánh giá hybrid bằng relevance labels, Recall@k, Precision@k, MRR, nDCG, p95/p99 và cost per query.

## Tài liệu tham khảo

- [Spring AI Reference – Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI – Elasticsearch Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/elasticsearch.html)
- [Spring AI – OpenSearch Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/opensearch.html)
- [OpenSearch – Hybrid Search](https://docs.opensearch.org/latest/vector-search/ai-search/hybrid-search/)
- [OpenSearch – Reciprocal Rank Fusion](https://docs.opensearch.org/latest/vector-search/ai-search/hybrid-search/rrf/)
- [Elasticsearch – Hybrid Search](https://www.elastic.co/docs/solutions/search/hybrid-search)
- [Elasticsearch – Reciprocal Rank Fusion](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/reciprocal-rank-fusion)

Tính năng native hybrid, API fusion và cách áp dụng filter thay đổi theo backend và phiên bản. Hãy đối chiếu tài liệu của đúng release đang dùng trước khi triển khai.

