# Gộp thứ hạng bằng Reciprocal Rank Fusion và kiểm soát khác biệt điểm số

Trong hệ thống tìm kiếm ngữ nghĩa, một truy vấn có thể được xử lý bởi nhiều bộ truy xuất: dense vector search hiểu ý nghĩa, BM25 tìm từ khóa chính xác, sparse vector search bắt thuật ngữ hiếm, hoặc một bộ truy xuất chuyên biệt theo tiêu đề và metadata. Mỗi bộ truy xuất trả về danh sách tài liệu đã xếp hạng cùng một loại điểm số riêng.

Không thể mặc định cộng trực tiếp các điểm đó. Cosine similarity có thể nằm trong một miền hẹp, BM25 có thể lớn hơn nhiều và thay đổi theo corpus, còn khoảng cách vector có thể càng nhỏ càng tốt. Reciprocal Rank Fusion (RRF) giải quyết khác biệt này bằng cách kết hợp **vị trí xếp hạng** của tài liệu trong từng danh sách thay vì cộng raw score.

Trong Spring AI, có thể lấy kết quả từ nhiều retriever rồi hợp nhất ở tầng ứng dụng. Một số backend như Qdrant còn cung cấp fusion native. Cần hiểu công thức, cách đánh số rank, candidate window, trọng số và giới hạn của từng cách triển khai để tránh làm giảm chất lượng retrieval.

## 1. Vì sao cần hợp nhất nhiều danh sách kết quả?

Một retriever chỉ nhìn dữ liệu qua một tín hiệu. Dense retrieval có thể tìm được đoạn diễn đạt lại câu hỏi dù không có từ khóa trùng khớp. Lexical retrieval như BM25 lại rất hữu ích khi truy vấn chứa mã lỗi, tên class, tên sản phẩm, số hiệu chính sách hoặc thuật ngữ hiếm.

Ví dụ người dùng hỏi:

> Cách xử lý lỗi VECTOR_DIMENSION_MISMATCH trong lúc nạp dữ liệu?

Dense retrieval có thể xếp tài liệu giải thích lỗi vector dimension ở vị trí cao dù tài liệu không chứa đúng mã lỗi. BM25 có thể tìm chính xác trang có chuỗi VECTOR_DIMENSION_MISMATCH. Kết hợp hai danh sách giúp hệ thống tận dụng cả ý nghĩa và từ khóa.

Một pipeline hybrid thường có dạng:

~~~mermaid
flowchart TD
    Q["User query"] --> D["Dense vector retriever"]
    Q --> L["BM25 / lexical retriever"]
    Q --> S["Sparse vector retriever"]
    D --> RD["Ranked list D"]
    L --> RL["Ranked list L"]
    S --> RS["Ranked list S"]
    RD --> F["RRF fusion"]
    RL --> F
    RS --> F
    F --> U["Deduplicate and sort"]
    U --> R["Optional reranker"]
    R --> K["Top-K context for RAG"]
~~~

Mỗi retriever có thể dùng một embedding model, index hoặc công cụ tìm kiếm khác nhau. RRF tạo một danh sách chung từ các kết quả đó.

## 2. Vì sao raw score không thể cộng trực tiếp?

Điểm số chỉ có ý nghĩa trong phạm vi thuật toán tạo ra nó.

| Nguồn | Tín hiệu | Đặc điểm điểm số |
|---|---|---|
| Dense cosine similarity | Góc giữa query vector và document vector | Thường nằm trong miền giới hạn; cao hơn thường tốt hơn |
| Cosine distance | Khoảng cách góc | Thấp hơn thường tốt hơn |
| BM25 | Mức độ khớp từ khóa và tần suất từ | Không có miền cố định chung; phụ thuộc corpus và query |
| Sparse vector similarity | Tích vô hướng hoặc metric của vector thưa | Phụ thuộc cách tạo sparse vector và metric |
| Search score từ engine khác | Điểm nội bộ của engine | Có thể dùng công thức và thang điểm riêng |

Giả sử dense retriever trả về tài liệu A với cosine similarity 0,82, còn BM25 trả về tài liệu B với score 12,4. Không thể kết luận B liên quan hơn chỉ vì 12,4 lớn hơn 0,82. Ngược lại, cũng không thể nhân một hệ số tùy ý rồi cộng hai điểm mà không hiệu chỉnh.

Có ba cách tiếp cận phổ biến:

- **Rank fusion:** chuyển mỗi kết quả thành thứ hạng rồi hợp nhất. RRF thuộc nhóm này.
- **Score normalization:** chuẩn hóa điểm từng danh sách về một thang chung rồi kết hợp.
- **Learned fusion:** dùng dữ liệu relevance đã gán nhãn để học cách kết hợp các tín hiệu.

RRF thường là điểm bắt đầu tốt khi các retriever dùng score không tương thích.

## 3. Công thức Reciprocal Rank Fusion

Với tài liệu d và nhiều danh sách kết quả, RRF tính:

\[
RRF(d) = \sum_{i=1}^{m} \frac{1}{k + rank_i(d)}
\]

Trong đó:

- m là số retriever/danh sách được hợp nhất.
- rank_i(d) là vị trí của tài liệu d trong danh sách i.
- k là rank constant, giúp điều chỉnh mức chênh lệch đóng góp giữa các vị trí.
- Nếu tài liệu không xuất hiện trong danh sách i, danh sách đó đóng góp 0.

Công thức trên dùng **rank bắt đầu từ 1**: kết quả đầu tiên có rank 1, kết quả thứ hai có rank 2. Đây là quy ước thường dùng trong mô tả RRF gốc và ví dụ code ứng dụng.

Một biến thể có trọng số là:

\[
WeightedRRF(d) = \sum_{i=1}^{m} \frac{w_i}{k + rank_i(d)}
\]

Trong đó w_i là trọng số của retriever i. Trọng số lớn hơn làm thứ hạng từ retriever đó đóng góp nhiều hơn vào điểm cuối.

Không có một rank constant duy nhất đúng cho mọi backend. Elasticsearch thường dùng rank_constant mặc định 60 và rank bắt đầu từ 1. Qdrant dùng rank zero-based trong fusion native và tài liệu hiện hành mô tả k mặc định là 2. Khi chuyển công thức giữa các hệ thống, phải kiểm tra cách đánh số rank và định nghĩa k trước khi so sánh kết quả.

## 4. Ví dụ tính RRF bằng tay

Giả sử hai retriever trả về:

| Rank | Dense retrieval | BM25 retrieval |
|---:|---|---|
| 1 | A | B |
| 2 | B | D |
| 3 | C | A |
| 4 | D | E |

Chọn k = 60 và dùng rank bắt đầu từ 1.

| Document | Dense rank | BM25 rank | Điểm RRF |
|---|---:|---:|---:|
| A | 1 | 3 | 1/61 + 1/63 = 0,03227 |
| B | 2 | 1 | 1/62 + 1/61 = 0,03252 |
| C | 3 | Không có | 1/63 = 0,01587 |
| D | 4 | 2 | 1/64 + 1/62 = 0,03175 |
| E | Không có | 4 | 1/64 = 0,01563 |

Thứ hạng sau hợp nhất:

1. B
2. A
3. D
4. C
5. E

B đứng đầu vì có mặt ở vị trí rất cao trong cả hai danh sách. A cũng có mặt trong hai danh sách nhưng xếp thấp hơn ở BM25. C và E chỉ được một retriever tìm thấy nên điểm thấp hơn các tài liệu được cả hai retriever cùng đề xuất.

Điểm RRF không phải xác suất tài liệu đúng và cũng không phải cosine similarity. Nó chỉ là điểm tổng hợp phục vụ xếp hạng trong tập kết quả hiện tại.

## 5. Ý nghĩa của rank constant k

k điều chỉnh độ ảnh hưởng tương đối giữa các vị trí.

- k nhỏ làm chênh lệch giữa rank đầu và các rank sau rõ hơn; retriever ưu tiên mạnh kết quả đứng đầu.
- k lớn làm đóng góp giữa các vị trí gần nhau hơn; tài liệu ở sâu trong danh sách vẫn có ảnh hưởng đáng kể.
- k không sửa được một retriever có kết quả kém hoặc một candidate window quá ngắn.
- k phải được chọn bằng validation query set, không chọn chỉ vì một backend dùng mặc định đó.

Ví dụ với rank one-based:

| Rank | k = 10 | k = 60 |
|---:|---:|---:|
| 1 | 1/11 = 0,09091 | 1/61 = 0,01639 |
| 2 | 1/12 = 0,08333 | 1/62 = 0,01613 |
| 5 | 1/15 = 0,06667 | 1/65 = 0,01538 |
| 10 | 1/20 = 0,05000 | 1/70 = 0,01429 |
| 50 | 1/60 = 0,01667 | 1/110 = 0,00909 |

Bảng cho thấy k nhỏ tạo khác biệt tương đối lớn giữa vị trí đầu và vị trí sâu. k lớn làm các vị trí gần nhau hơn về đóng góp.

Không so sánh trực tiếp k=60 của một triển khai one-based với k=60 của backend zero-based nếu chưa quy đổi. Ví dụ, rank one-based 1 tương ứng rank zero-based 0; muốn cùng mẫu số thì hằng số trong hai công thức phải lệch một đơn vị.

## 6. Weighted RRF

RRF không trọng số giả định mọi retriever có đóng góp ngang nhau. Giả định này có thể không đúng với dữ liệu thực tế.

Ví dụ:

- Dense search tốt với câu hỏi diễn đạt tự nhiên.
- BM25 tốt với mã lỗi, tên class và số hiệu tài liệu.
- Sparse retrieval tốt với thuật ngữ hiếm hoặc từ khóa chuyên ngành.
- Một retriever theo tiêu đề có thể tốt với truy vấn tên tài liệu.

Weighted RRF cho phép điều chỉnh tầm ảnh hưởng:

\[
Score(d) = \frac{w_{dense}}{k + rank_{dense}(d)}
+ \frac{w_{bm25}}{k + rank_{bm25}(d)}
\]

Ví dụ đặt dense weight = 1,0 và BM25 weight = 1,5 khi validation set cho thấy BM25 đáng tin cậy hơn đối với workload có nhiều mã định danh. Trọng số chỉ là tham số thực nghiệm; không có giá trị chung cho mọi corpus.

Khi tune weight:

1. Chạy từng retriever riêng và lưu ranked results.
2. Xác định nhóm query mà từng retriever hoạt động tốt.
3. Bắt đầu với weight bằng nhau.
4. Thay đổi một weight tại một thời điểm trên development set.
5. Đánh giá nDCG@k, Recall@k và MRR.
6. Kiểm tra các nhóm query khác để tránh cải thiện một nhóm nhưng làm giảm mạnh nhóm còn lại.
7. Khóa cấu hình trước khi chạy test set.

Một số backend định nghĩa weighted RRF bằng cách thay đổi mẫu số theo weight thay vì nhân trực tiếp đóng góp. Vì vậy, nếu cần tái tạo kết quả giữa ứng dụng và database, hãy dùng đúng công thức của backend hoặc triển khai cùng một công thức ở cả hai nơi.

## 7. Candidate window và topK

RRF chỉ hợp nhất các tài liệu mà ít nhất một retriever đã trả về. Nếu một tài liệu liên quan không xuất hiện trong bất kỳ danh sách đầu vào nào, RRF không thể tự tìm ra tài liệu đó.

Cần phân biệt:

- **Candidate window:** số kết quả lấy từ mỗi retriever trước khi fusion.
- **Final topK:** số kết quả giữ lại sau fusion.
- **Reranker window:** số kết quả đưa vào bước reranking sau fusion.

Một cấu hình minh họa:

| Tham số | Giá trị |
|---|---:|
| Dense candidate window | 50 |
| BM25 candidate window | 50 |
| Sparse candidate window | 30 |
| Candidate union tối đa | 130 |
| Final RRF topK | 20 |
| Reranker output | 8 |

Candidate window quá nhỏ có thể loại mất tài liệu liên quan trước khi fusion. Candidate window quá lớn tăng latency, bộ nhớ, chi phí truy xuất và số lượng tài liệu phải xử lý.

Một nguyên tắc thực hành là lấy candidate window lớn hơn final topK, sau đó đo hiệu quả theo nhiều mức. Không tăng window vô hạn; nếu retriever gốc không tìm được tài liệu, cần cải thiện query, index, chunking hoặc filter.

## 8. Chuẩn hóa identity và loại bỏ duplicate

Hai retriever có thể trả cùng một chunk nhưng ID lưu trữ khác nhau. Nếu không chuẩn hóa identity, RRF sẽ coi đó là hai tài liệu khác nhau và không cộng đóng góp của chúng.

Nên dùng một định danh ổn định:

- chunk_id nếu đơn vị retrieval là chunk.
- source_id nếu kết quả được hợp nhất ở mức tài liệu nguồn.
- canonical_id nếu nhiều hệ thống có ID nội bộ khác nhau.

Không nên deduplicate chỉ dựa trên nội dung text vì hai đoạn giống nhau có thể thuộc hai nguồn, tenant hoặc phiên bản khác nhau.

Nếu cùng một document xuất hiện nhiều lần trong một danh sách do lỗi paging hoặc join, chỉ tính đóng góp một lần cho retriever đó. Vị trí rank của lần xuất hiện đầu tiên nên được giữ lại.

Nếu hợp nhất theo source document trong khi retriever trả nhiều chunk của cùng source, cần quy định rõ cách gộp rank của các chunk, ví dụ dùng rank tốt nhất của source. Không cộng mọi chunk vào source score vì một tài liệu có nhiều chunk có thể được thưởng quá mức.

## 9. Triển khai RRF ở tầng ứng dụng với Spring AI

Spring AI cung cấp VectorStoreRetriever để thực hiện retrieval chỉ đọc. API chung nhận SearchRequest và trả danh sách Document. API portable này không định nghĩa một phương thức RRF chung cho mọi vector store.

Vì vậy, một cách triển khai là gọi các retriever riêng, chuẩn hóa kết quả về cùng Document identity rồi chạy RRF trong service. BM25 có thể đến từ search engine hoặc một lexical retriever adapter riêng; không giả định mọi VectorStore đều cung cấp BM25.

### 9.1. Khai báo các retriever

Ví dụ service có một dense retriever và một lexical retriever:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStoreRetriever;
import org.springframework.ai.vectorstore.filter.Filter;

public interface LexicalRetriever {
    List<Document> search(String query, int topK, Filter.Expression filter);
}

public class HybridCandidateService {

    private final VectorStoreRetriever denseRetriever;
    private final LexicalRetriever lexicalRetriever;

    public HybridCandidateService(
            VectorStoreRetriever denseRetriever,
            LexicalRetriever lexicalRetriever) {
        this.denseRetriever = denseRetriever;
        this.lexicalRetriever = lexicalRetriever;
    }

    public List<Document> retrieve(
            String query,
            Filter.Expression filter,
            int candidateWindow) {

        SearchRequest denseRequest = SearchRequest.builder()
            .query(query)
            .topK(candidateWindow)
            .filterExpression(filter)
            .build();

        List<Document> denseResults =
            denseRetriever.similaritySearch(denseRequest);

        List<Document> lexicalResults =
            lexicalRetriever.search(query, candidateWindow, filter);

        return ReciprocalRankFusion.fuse(
            List.of(
                new ReciprocalRankFusion.RankedList(
                    "dense", 1.0, denseResults),
                new ReciprocalRankFusion.RankedList(
                    "bm25", 1.0, lexicalResults)
            ),
            60,
            10
        ).stream()
         .map(ReciprocalRankFusion.FusedHit::document)
         .toList();
    }
}
~~~

Đây là cấu trúc minh họa; cần triển khai LexicalRetriever theo backend được chọn. Dense và lexical retriever phải dùng cùng query scope, tenant/ACL filter, đơn vị document và quy tắc ID. Nếu một retriever bỏ filter bảo mật, fusion không thể sửa được lỗi đó.

### 9.2. Cài đặt thuật toán RRF

Ví dụ sau dùng rank bắt đầu từ 1 và trọng số nhân ở tử số:

~~~java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

import org.springframework.ai.document.Document;

public final class ReciprocalRankFusion {

    private ReciprocalRankFusion() {
    }

    public record RankedList(
            String name,
            double weight,
            List<Document> documents) {
    }

    public record FusedHit(
            String id,
            Document document,
            double score,
            Map<String, Integer> ranks) {
    }

    private static final class Accumulator {
        private final Document document;
        private final String id;
        private final Map<String, Integer> ranks = new LinkedHashMap<>();
        private double score;

        private Accumulator(Document document, String id) {
            this.document = document;
            this.id = id;
        }
    }

    public static List<FusedHit> fuse(
            List<RankedList> rankedLists,
            int rankConstant,
            int topK) {

        if (rankConstant < 1 || topK < 1) {
            throw new IllegalArgumentException(
                "rankConstant and topK must be positive");
        }

        Map<String, Accumulator> candidates = new LinkedHashMap<>();

        for (RankedList source : rankedLists) {
            if (source.name() == null || source.name().isBlank()) {
                throw new IllegalArgumentException(
                    "Retriever name must not be blank");
            }
            if (!Double.isFinite(source.weight()) || source.weight() <= 0) {
                throw new IllegalArgumentException(
                    "Retriever weight must be positive and finite");
            }

            Set<String> seenInSource = new HashSet<>();
            int rank = 0;

            for (Document document : source.documents()) {
                rank++;

                if (document == null) {
                    continue;
                }

                Object fusionId = document.getMetadata().get("fusion_id");
                String id = fusionId instanceof String value
                    && !value.isBlank()
                    ? value
                    : document.getId();

                if (id == null || id.isBlank()) {
                    throw new IllegalArgumentException(
                        "Every candidate needs a stable fusion ID");
                }

                // Một candidate chỉ đóng góp một lần cho mỗi retriever.
                if (!seenInSource.add(id)) {
                    continue;
                }

                Accumulator accumulator = candidates.computeIfAbsent(
                    id,
                    key -> new Accumulator(document, key)
                );

                accumulator.score +=
                    source.weight() / (rankConstant + (double) rank);

                accumulator.ranks.put(source.name(), rank);
            }
        }

        List<FusedHit> result = new ArrayList<>();

        for (Accumulator accumulator : candidates.values()) {
            result.add(new FusedHit(
                accumulator.id,
                accumulator.document,
                accumulator.score,
                Map.copyOf(accumulator.ranks)
            ));
        }

        return result.stream()
            .sorted(
                Comparator.comparingDouble(FusedHit::score).reversed()
                    .thenComparingInt(hit ->
                        hit.ranks().values().stream()
                            .mapToInt(Integer::intValue)
                            .min()
                            .orElse(Integer.MAX_VALUE))
                    .thenComparing(FusedHit::id)
            )
            .limit(topK)
            .toList();
    }
}
~~~

Điểm cần lưu ý:

- Hàm không đọc raw score của retriever; nó chỉ dùng vị trí trong danh sách.
- Mỗi document cần ID ổn định. Nếu các index dùng ID khác nhau, đặt metadata fusion_id bằng canonical ID trước khi gọi hàm.
- Một document chỉ đóng góp một lần trong mỗi danh sách.
- Document không xuất hiện ở retriever nào sẽ không có trong candidate union.
- Tie được xử lý ổn định bằng rank tốt nhất rồi đến canonical ID.
- Ví dụ giữ Document từ lần xuất hiện đầu tiên. Nếu metadata/content giữa các backend khác nhau, nên chuẩn hóa Document trước khi fusion.

### 9.3. Lưu thông tin giải thích thứ hạng

Trong production, có thể lưu RRF score và rank từng nguồn trong một DTO nội bộ:

~~~java
public record RetrievalExplanation(
    String documentId,
    double rrfScore,
    Map<String, Integer> sourceRanks,
    Map<String, Double> sourceRawScores
) {}
~~~

RRF không cần raw score để tính toán, nhưng giữ raw score riêng hữu ích cho debug, dashboard và so sánh với score normalization. Không trả các trường nội bộ hoặc dữ liệu nhạy cảm cho client nếu không cần thiết.

## 10. RRF native trong Qdrant

Qdrant hỗ trợ hybrid query với nhiều prefetch, sau đó hợp nhất bằng RRF hoặc DBSF. Cách này thực hiện fusion ngay trong query engine và tránh phải gửi nhiều danh sách kết quả về ứng dụng chỉ để hợp nhất.

Ví dụ query gồm dense vector và sparse vector:

~~~json
{
  "prefetch": [
    {
      "query": [0.12, 0.34, 0.56, 0.78],
      "using": "dense",
      "limit": 50
    },
    {
      "query": {
        "indices": [12, 45, 89],
        "values": [0.8, 0.4, 0.7]
      },
      "using": "sparse",
      "limit": 50
    }
  ],
  "query": {
    "rrf": {}
  },
  "limit": 10,
  "with_payload": true
}
~~~

Qdrant dùng rank zero-based cho fusion native: kết quả đầu tiên có rank 0. Tài liệu Qdrant hiện hành mô tả RRF constant mặc định là 2; có thể chỉ định k trong query RRF khi phiên bản server hỗ trợ. Weighted RRF được hỗ trợ từ Qdrant 1.17.0. Kiểm tra phiên bản server trước khi sử dụng các tính năng mới.

Qdrant native fusion phù hợp khi dense và sparse vectors nằm trong cùng collection và đã được cấu hình đúng vector name. Nếu một nhánh retrieval đến từ hệ thống ngoài Qdrant, ứng dụng có thể cần lấy ranked list về rồi hợp nhất ở service.

Spring AI QdrantVectorStore cung cấp API VectorStore chung cho add và similarity search, đồng thời có thể truy cập native QdrantClient. API VectorStore portable không định nghĩa tham số fusion RRF chung. Khi cần prefetch nhiều nhánh và fusion native, dùng Qdrant Query API qua native client hoặc adapter riêng; đừng giả định gọi một lần similaritySearch sẽ tự kết hợp dense và BM25.

## 11. RRF và các phương pháp score fusion khác

RRF không phải phương pháp fusion duy nhất. Cần chọn dựa trên đặc điểm score và chất lượng từng retriever.

| Phương pháp | Cách hoạt động | Ưu điểm | Hạn chế |
|---|---|---|---|
| RRF | Cộng reciprocal rank | Không cần score cùng thang; dễ triển khai | Bỏ qua độ lớn chênh lệch score |
| Weighted RRF | Gắn trọng số cho từng ranked list | Thể hiện retriever đáng tin cậy hơn | Cần tune weight trên dữ liệu |
| Min-max score fusion | Chuẩn hóa từng list về khoảng 0–1 rồi cộng | Giữ thông tin score tương đối | Nhạy với outlier và phân phối score |
| Z-score fusion | Chuẩn hóa theo mean và standard deviation | Có thể xử lý score có phân phối khác nhau | Phụ thuộc giả định phân phối và độ ổn định |
| DBSF | Chuẩn hóa score theo phân phối từng prefetch rồi hợp nhất | Giữ được một phần chênh lệch score | Phụ thuộc phân phối của từng truy vấn |
| Learned fusion | Học trọng số hoặc mô hình xếp hạng từ relevance labels | Có thể tối ưu theo domain | Cần dữ liệu gán nhãn và vận hành mô hình |

### 11.1. RRF bỏ qua độ lớn chênh lệch score

Giả sử BM25 có:

- Document A score 25,0, rank 1.
- Document B score 24,9, rank 2.

Ở danh sách này, RRF chỉ thấy A đứng trước B một bậc. Nó không biết khoảng cách score giữa hai tài liệu rất nhỏ.

Ở một truy vấn khác:

- Document C score 25,0, rank 1.
- Document D score 2,0, rank 2.

RRF vẫn chỉ thấy C đứng trước D một bậc. Đây là chủ đích của rank fusion: tránh so sánh score không tương thích, đổi lại mất thông tin về khoảng cách relevance trong từng retriever.

### 11.2. Min-max normalization

Một công thức phổ biến:

\[
s' = \frac{s - s_{min}}{s_{max} - s_{min}}
\]

Nếu danh sách chỉ có một score hoặc tất cả score bằng nhau, mẫu số bằng 0; cần quy định fallback. Với distance mà giá trị thấp hơn tốt hơn, cần đảo chiều hoặc chuyển thành relevance trước khi chuẩn hóa.

Min-max có thể bị một outlier kéo giãn thang điểm, khiến các tài liệu còn lại có score gần nhau. Việc chuẩn hóa theo từng query cũng làm score thay đổi khi candidate window thay đổi.

### 11.3. DBSF

Distribution-Based Score Fusion chuẩn hóa score theo phân phối của từng danh sách, thường dựa trên mean và độ phân tán, rồi cộng các score đã chuẩn hóa. Phương pháp này giữ lại thông tin về khoảng cách score nhiều hơn RRF.

DBSF có thể hoạt động tốt nếu phân phối score của các retriever ổn định và có ý nghĩa. Tuy nhiên, không mặc định DBSF luôn tốt hơn RRF; cần đánh giá trên cùng query set có nhãn.

### 11.4. Khi nào chọn phương pháp nào?

- Chọn RRF khi score từ các retriever không cùng thang hoặc khó hiệu chỉnh.
- Chọn weighted RRF khi có bằng chứng một retriever đáng tin cậy hơn trên workload cụ thể.
- Thử DBSF hoặc score normalization khi khoảng cách score mang thông tin relevance hữu ích và phân phối ổn định.
- Chọn learned fusion khi có đủ query, relevance labels và quy trình đánh giá để huấn luyện, kiểm soát overfit.

Không cộng trực tiếp cosine similarity với BM25 score khi chưa có bước calibration hoặc normalization được kiểm chứng.

## 12. Kết hợp RRF với reranking

RRF thường là bước hợp nhất candidate, không nhất thiết là bước xếp hạng cuối cùng. Có thể đưa top-N sau RRF qua cross-encoder hoặc reranker để đánh giá mức liên quan sâu hơn giữa query và từng document.

~~~mermaid
flowchart LR
    A["Dense top 50"] --> R["RRF"]
    B["BM25 top 50"] --> R
    C["Sparse top 50"] --> R
    R --> N["Top 30 candidates"]
    N --> X["Cross-encoder reranker"]
    X --> F["Final top 5-10"]
    F --> G["RAG context"]
~~~

RRF có chi phí thấp vì chỉ thao tác trên rank và ID. Reranker thường tốn thêm model inference, nhưng có thể cải thiện precision khi candidate set đã đủ recall.

Không đưa hàng nghìn candidate vào reranker nếu không cần thiết. Hãy đo số candidate phù hợp, latency p95 và chất lượng cuối của RAG.

## 13. Xử lý filter, tenant và quyền truy cập

Mọi retriever phải dùng cùng phạm vi dữ liệu:

- Tenant ID và ACL filter.
- Trạng thái phát hành, phiên bản tài liệu và thời gian hiệu lực.
- Collection hoặc namespace tương ứng.
- Quy tắc loại tài liệu bị xóa hoặc thu hồi quyền.

Nếu dense retrieval đã lọc tenant A nhưng BM25 retrieval tìm trên toàn bộ corpus, RRF có thể đưa document của tenant B vào kết quả. Fusion không phải lớp authorization.

Nên áp dụng filter trước khi tạo ranked list. Sau fusion vẫn có thể kiểm tra lại quyền trên candidate, nhưng kiểm tra sau không thay thế filter tại nguồn vì dữ liệu sai phạm vi có thể đã đi qua log, cache hoặc reranker.

## 14. Đánh giá chất lượng fusion

Không đánh giá RRF chỉ bằng một vài ví dụ đẹp. Tạo query set có relevance labels và so sánh các cấu hình trên cùng corpus.

Các baseline nên có:

1. Dense-only.
2. BM25-only.
3. Sparse-only nếu có.
4. RRF không trọng số.
5. Weighted RRF.
6. DBSF hoặc score normalization nếu backend hỗ trợ.
7. RRF kết hợp reranker.

Metric gợi ý:

| Metric | Mục đích |
|---|---|
| Recall@k | Candidate set có tìm được các tài liệu liên quan không |
| Precision@k | Bao nhiêu kết quả đầu là liên quan |
| MRR | Kết quả liên quan đầu tiên xuất hiện sớm đến đâu |
| nDCG@k | Chất lượng thứ hạng khi có graded relevance |
| Hit Rate@k | Query có ít nhất một kết quả đúng trong top-k không |
| p50/p95 latency | Chi phí thời gian của pipeline |
| Candidate union size | Số document duy nhất trước và sau fusion |
| Duplicate rate | Tỷ lệ ID trùng giữa các retriever |
| Empty result rate | Tỷ lệ query không có candidate |

Phân tích theo loại query:

- Câu hỏi diễn đạt tự nhiên.
- Tên class, API, mã lỗi và identifier.
- Tên tài liệu hoặc heading.
- Query ngắn và query dài.
- Tiếng Việt, tiếng Anh và truy vấn pha ngôn ngữ.
- Query có metadata filter.
- Query ngoài phạm vi corpus.

Nếu RRF cải thiện Recall@50 nhưng giảm nDCG@10, có thể candidate set rộng hơn nhưng thứ hạng đầu chưa tốt. Khi đó có thể thử reranking hoặc điều chỉnh weight, thay vì chỉ tăng candidate window.

## 15. Quy trình tune tham số

Một quy trình thực nghiệm dễ tái lập:

1. Chạy dense-only và lexical-only trên cùng tập query.
2. Kiểm tra chất lượng từng retriever trước khi fusion.
3. Cố định candidate window ban đầu, ví dụ 50 cho mỗi nhánh.
4. Chạy RRF với weight bằng nhau.
5. Thử một vài rank constant phù hợp với quy ước rank của implementation.
6. Thay đổi weight dựa trên nhóm query và validation metric.
7. Thử candidate window lớn hơn nếu Recall@k thấp do candidate cutoff.
8. So sánh RRF với DBSF hoặc normalization nếu raw score có ý nghĩa và phân phối ổn định.
9. Đánh giá thêm reranker nếu precision ở top-k chưa đạt yêu cầu.
10. Khóa cấu hình rồi chạy test set độc lập.

Không thay đồng thời rank constant, weight, candidate window và reranker nếu muốn biết yếu tố nào làm kết quả thay đổi.

## 16. Các lỗi thường gặp

| Hiện tượng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Kết quả BM25 lấn át dense | Cộng raw score không cùng thang | Dùng RRF hoặc score normalization có đánh giá |
| Một tài liệu xuất hiện hai lần | ID khác nhau giữa retriever | Chuẩn hóa canonical ID trước fusion |
| Tài liệu liên quan không xuất hiện | Candidate window quá nhỏ hoặc retriever bỏ sót | Kiểm tra từng nhánh, tăng candidate depth có kiểm soát |
| RRF giảm chất lượng | Một retriever có kết quả nhiễu | Cải thiện retriever hoặc tune weight |
| Kết quả thay đổi khi đổi backend | Khác zero-based/one-based rank hoặc rank constant | Chuẩn hóa quy ước rank và công thức |
| Một source document chiếm nhiều vị trí | Nhiều chunk của cùng nguồn | Xác định fusion ở chunk-level hay source-level |
| Query của tenant này thấy tài liệu tenant khác | Một nhánh retrieval thiếu filter | Áp dụng tenant/ACL filter ở mọi retriever |
| RRF score bị hiểu nhầm là xác suất | Diễn giải sai ý nghĩa score | Ghi rõ đây là điểm tổng hợp thứ hạng |
| Tie thay đổi giữa các lần chạy | Không có tie-break ổn định | Dùng rank tốt nhất rồi ID ổn định |
| Latency tăng mạnh | Candidate window quá lớn hoặc gọi retriever tuần tự | Đo từng nhánh, chạy song song có giới hạn và tối ưu backend |

## 17. Checklist triển khai production

1. Xác định các retrieval signals cần kết hợp và mục tiêu của từng nhánh.
2. Đảm bảo từng retriever trả về danh sách đã sắp xếp đúng chiều relevance.
3. Chuẩn hóa chunk/document identity trước fusion.
4. Dùng cùng tenant, ACL, version và metadata filter ở mọi nhánh.
5. Chọn rank convention và rank constant rõ ràng.
6. Xác định candidate window cho từng retriever và final topK.
7. Chọn RRF hoặc weighted RRF trước khi thử score fusion phức tạp.
8. Lưu rank từng nguồn để giải thích và debug.
9. Đánh giá Recall@k, MRR, nDCG@k, latency và duplicate rate.
10. So sánh với dense-only và lexical-only baseline.
11. Nếu dùng Qdrant native fusion, kiểm tra phiên bản server và semantics zero-based/weighted RRF.
12. Nếu dùng Spring AI portable API, triển khai fusion trong service hoặc dùng native backend adapter; không giả định VectorStore tự cung cấp RRF.
13. Theo dõi chất lượng theo query type sau khi phát hành.
14. Giữ cấu hình có version để rollback khi chất lượng retrieval suy giảm.

RRF là cách hợp nhất hữu ích khi các retriever có thang điểm khác nhau. Phương pháp này tận dụng sự đồng thuận về thứ hạng, dễ giải thích và không cần hiệu chỉnh raw score giữa dense với BM25. Chất lượng cuối cùng vẫn phụ thuộc candidate set, identity, filter, rank convention và dữ liệu đánh giá. Trong Spring AI, hãy coi fusion là một bước retrieval riêng có cấu hình và metric rõ ràng; dùng native fusion khi backend hỗ trợ đầy đủ, hoặc hợp nhất ở tầng ứng dụng khi cần phối hợp nhiều hệ thống.

## Tài liệu tham khảo

- [Spring AI – Vector Databases and VectorStoreRetriever](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI – Qdrant Vector Store and Native Client](https://docs.spring.io/spring-ai/reference/api/vectordbs/qdrant.html)
- [Qdrant – Hybrid Queries and Reciprocal Rank Fusion](https://qdrant.tech/documentation/search/hybrid-queries/)
- [Qdrant – How to Tune Hybrid Search](https://qdrant.tech/documentation/search-tuning/how-to-tune-hybrid-search/)
- [Elasticsearch – Reciprocal Rank Fusion](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/reciprocal-rank-fusion)
- [Cormack, Clarke and Buettcher – Reciprocal Rank Fusion (2009)](https://doi.org/10.1145/1571941.1572114)
