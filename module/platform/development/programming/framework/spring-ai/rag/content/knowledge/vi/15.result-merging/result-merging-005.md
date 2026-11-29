# Hợp nhất theo thứ hạng với chiến lược tùy chỉnh

Trong ứng dụng Retrieval-Augmented Generation (RAG), một câu hỏi có thể được tìm kiếm bằng nhiều truy vấn mở rộng hoặc qua nhiều nguồn dữ liệu. Mỗi lần tìm kiếm trả về một danh sách tài liệu đã được xếp hạng riêng. Nếu chỉ nối các danh sách, tài liệu xuất hiện nhiều lần có thể chiếm chỗ, còn tài liệu đứng đầu ở một nguồn nhưng đứng thấp ở nguồn khác khó được so sánh công bằng.

Hợp nhất theo thứ hạng (rank fusion) giải quyết vấn đề bằng cách kết hợp vị trí của một tài liệu trong từng danh sách. Một chiến lược phổ biến là Reciprocal Rank Fusion (RRF): tài liệu được thưởng điểm mỗi khi xuất hiện ở thứ hạng cao trong một danh sách, sau đó các điểm được cộng lại để tạo thứ tự chung. Cách này không cần so sánh trực tiếp các điểm similarity hoặc distance vốn có thể dùng thang đo khác nhau giữa vector store, keyword search và các truy vấn.

Spring AI định nghĩa `DocumentJoiner` để kết hợp các kết quả retrieval thành một danh sách `Document`. Có thể dùng `ConcatenationDocumentJoiner` mặc định hoặc triển khai `DocumentJoiner` riêng để áp dụng RRF, trọng số theo truy vấn, ưu tiên nguồn hoặc quy tắc loại trùng của ứng dụng. Bài học này tập trung vào cách xây dựng một joiner RRF có thể kiểm thử, giữ metadata nguồn và tích hợp vào `RetrievalAugmentationAdvisor` của SPRING_AI_RAG.

## 1. Vì sao cần hợp nhất theo thứ hạng?

Giả sử một câu hỏi được mở rộng thành hai truy vấn. Truy vấn thứ nhất tìm tài liệu theo cách diễn đạt chính, truy vấn thứ hai dùng thuật ngữ gần nghĩa. Mỗi truy vấn trả về một thứ tự khác nhau:

| Thứ hạng | Truy vấn A | Truy vấn B |
|---:|---|---|
| 1 | Chunk A | Chunk B |
| 2 | Chunk B | Chunk D |
| 3 | Chunk C | Chunk A |

Chunk A đứng đầu trong truy vấn A và thứ ba trong truy vấn B. Chunk B đứng thứ hai ở truy vấn A và đứng đầu ở truy vấn B. Chunk C chỉ xuất hiện trong một danh sách. Nếu nối hai danh sách theo thứ tự nhận được, cùng một chunk có thể lặp lại và vị trí của nó phụ thuộc vào thứ tự xử lý truy vấn. Nếu chỉ giữ lần xuất hiện đầu tiên, hệ thống có thể bỏ qua việc chunk B cũng được một truy vấn khác đánh giá cao.

Hợp nhất theo thứ hạng xem xét tất cả vị trí của cùng một tài liệu. Một chunk được nhiều truy vấn xếp hạng cao thường có cơ hội đứng cao trong danh sách hợp nhất. Cách làm này hữu ích khi:

- `MultiQueryExpander` tạo nhiều biến thể truy vấn.
- Hệ thống tìm đồng thời bằng vector search và keyword search.
- Nhiều vector store hoặc nguồn tri thức độc lập cùng trả kết quả.
- Một câu hỏi được chia thành các truy vấn con và cần hợp nhất bằng chứng.
- Điểm của các retriever không cùng thang đo hoặc không có semantics tương đương.

Rank fusion chỉ cải thiện cách kết hợp các ứng viên đã tìm thấy. Nó không thể phục hồi một tài liệu không xuất hiện trong bất kỳ danh sách đầu vào nào. Chất lượng truy xuất ở từng nguồn và giới hạn `topK` của từng lần tìm kiếm vẫn rất quan trọng.

## 2. DocumentJoiner trong Spring AI

`DocumentJoiner` nằm trong package `org.springframework.ai.rag.retrieval.join`. Đây là interface kết hợp các tài liệu truy xuất từ nhiều truy vấn và nhiều nguồn dữ liệu thành một danh sách duy nhất.

Hợp đồng chính:

```java
public interface DocumentJoiner extends Function<
    Map<Query, List<List<Document>>>,
    List<Document>> {

    List<Document> join(
        Map<Query, List<List<Document>>> documentsForQuery
    );
}
```

Điểm cần hiểu trong kiểu dữ liệu đầu vào:

- Key `Query` là một truy vấn đã được gửi đến retriever.
- Giá trị `List<List<Document>>` là các danh sách kết quả tương ứng với truy vấn đó.
- Mỗi `List<Document>` là một danh sách đã được xếp hạng từ một lần retrieval hoặc một nguồn dữ liệu.
- Kết quả `List<Document>` là danh sách đã hợp nhất để các bước sau dùng tiếp.

Ví dụ cấu trúc dữ liệu:

```java
Map<Query, List<List<Document>>> documentsForQuery = new LinkedHashMap<>();

documentsForQuery.put(
    queryA,
    List.of(
        vectorResultsForA,
        keywordResultsForA
    )
);

documentsForQuery.put(
    queryB,
    List.of(
        vectorResultsForB,
        keywordResultsForB
    )
);
```

Trong ví dụ, có hai truy vấn; mỗi truy vấn có kết quả từ vector search và keyword search. Nếu chỉ có một retriever cho mỗi truy vấn, danh sách bên trong thường chỉ có một phần tử.

### 2.1. ConcatenationDocumentJoiner mặc định

Spring AI cung cấp `ConcatenationDocumentJoiner`. Theo tài liệu API hiện hành, joiner này:

- Kết hợp các danh sách document thành một danh sách.
- Xem các document có cùng ID là trùng lặp và giữ lần xuất hiện đầu tiên.
- Giữ score của document.
- Sắp xếp kết quả theo score giảm dần; document không có score được xem là `0.0`.

Ví dụ:

```java
DocumentJoiner joiner = new ConcatenationDocumentJoiner();
List<Document> documents = joiner.join(documentsForQuery);
```

Đây là lựa chọn đơn giản khi các score có thể so sánh được hoặc khi hành vi nối và loại trùng theo ID đã đáp ứng yêu cầu. Khi nhiều retriever dùng metric khác nhau, score có thể không cùng ý nghĩa. Ví dụ một nguồn trả cosine similarity, nguồn khác trả distance đã chuẩn hóa, còn nguồn thứ ba không trả score. Sắp xếp chung theo các giá trị đó có thể tạo thứ tự không hợp lý.

### 2.2. Khi nào nên triển khai DocumentJoiner riêng?

Hãy cân nhắc joiner tùy chỉnh khi cần:

- Hợp nhất thứ hạng từ nhiều truy vấn mà không so sánh raw score.
- Dùng RRF hoặc weighted RRF.
- Quy định cách loại trùng theo chunk ID hoặc canonical document ID.
- Giữ thông tin số danh sách đã tìm thấy một document và thứ hạng tốt nhất của nó.
- Giới hạn số document sau hợp nhất.
- Áp dụng tie-breaker ổn định để kết quả có thể tái lập.
- Kiểm tra metadata nguồn, phiên bản và phân quyền trước khi chuyển sang generation.

Trong API được đối chiếu, `ConcatenationDocumentJoiner` là implementation dựng sẵn được liệt kê; chiến lược RRF dưới đây là implementation do ứng dụng tự viết dựa trên interface `DocumentJoiner`.

## 3. Reciprocal Rank Fusion hoạt động như thế nào?

RRF tính điểm tổng hợp dựa trên vị trí của document trong từng danh sách xếp hạng. Công thức cơ bản:

\[
RRF(d) = \sum_{L \in \mathcal{L}} \frac{1}{k + rank_L(d)}
\]

Trong đó:

- `d` là document cần tính điểm.
- `𝓛` là tập các danh sách xếp hạng đầu vào.
- `rank_L(d)` là vị trí của document trong danh sách `L`, bắt đầu từ 1.
- `k` là hằng số làm giảm ảnh hưởng của chênh lệch giữa các vị trí đầu bảng.
- Nếu document không xuất hiện trong một danh sách, danh sách đó đóng góp 0 điểm.

Giá trị `k = 60` thường được dùng làm điểm bắt đầu trong RRF, nhưng cần đánh giá trên dữ liệu thực tế. `k` lớn làm giảm chênh lệch giữa thứ hạng gần nhau; `k` nhỏ làm các vị trí đầu danh sách có ảnh hưởng mạnh hơn.

### 3.1. Ví dụ tính điểm

Với hai danh sách:

| Document | Truy vấn A | Truy vấn B |
|---|---:|---:|
| A | 1 | 3 |
| B | 2 | 1 |
| C | 3 | Không xuất hiện |
| D | Không xuất hiện | 2 |

Chọn `k = 60`:

\[
RRF(A) = \frac{1}{61} + \frac{1}{63} \approx 0.03227
\]

\[
RRF(B) = \frac{1}{62} + \frac{1}{61} \approx 0.03252
\]

\[
RRF(C) = \frac{1}{63} \approx 0.01587
\]

\[
RRF(D) = \frac{1}{62} \approx 0.01613
\]

Thứ tự hợp nhất là B, A, D, C. B đứng đầu vì nó xuất hiện ở vị trí rất cao trong cả hai danh sách. A cũng được nhiều truy vấn tìm thấy nhưng tổng điểm thấp hơn một chút. C và D chỉ xuất hiện trong một danh sách nên đứng sau.

### 3.2. Vì sao không cộng trực tiếp similarity score?

Điểm similarity chỉ có ý nghĩa trong metric và retriever tạo ra nó. Các hệ thống có thể khác nhau ở:

- Cosine similarity, dot product hoặc Euclidean distance.
- Cách chuyển distance thành similarity.
- Phạm vi điểm và chiều tốt hơn (cao hơn hay thấp hơn).
- Model embedding và cách chuẩn hóa vector.
- Cơ chế tính điểm của keyword search hoặc hybrid search.

RRF chỉ dùng thứ hạng nên không cần chuẩn hóa các thang điểm này. `Document.getScore()` vẫn hữu ích để quan sát hoặc giữ điểm cuối cùng, nhưng điểm RRF được tính từ rank chứ không phải từ raw score đầu vào.

### 3.3. Weighted RRF

Có thể mở rộng công thức bằng trọng số cho từng danh sách:

\[
WRRF(d) = \sum_{L \in \mathcal{L}} \frac{w_L}{k + rank_L(d)}
\]

`w_L` phản ánh mức tin cậy hoặc tầm quan trọng của một nguồn/truy vấn. Ví dụ, nguồn tài liệu chính thức có thể được ưu tiên hơn nguồn thảo luận cộng đồng. Trọng số cần được xác định từ đánh giá dữ liệu và policy sản phẩm.

Hợp đồng `DocumentJoiner` đưa vào các danh sách kết quả nhưng không cung cấp một đối tượng source ID riêng cho từng danh sách. Nếu muốn áp trọng số theo nguồn, ứng dụng phải có quy ước thứ tự danh sách ổn định hoặc đưa source identity vào một cấu trúc kết quả nội bộ trước khi join. Không suy ra danh tính nguồn từ thứ tự iteration của một `HashMap` hay từ metadata do LLM tạo.

## 4. Quy tắc định danh và loại trùng

RRF cộng điểm của cùng một document khi nó xuất hiện trong nhiều danh sách. Để nhận ra các lần xuất hiện đó, joiner cần một khóa định danh ổn định.

### 4.1. Dùng Document ID làm khóa

Theo contract của Spring AI, `Document` có ID duy nhất. `ConcatenationDocumentJoiner` cũng dùng ID để nhận diện bản ghi trùng. Một joiner RRF thường dùng `document.getId()` làm khóa tổng hợp:

```java
Map<String, RankedDocument> documentsById = new HashMap<>();
```

Điều này chỉ đúng khi các nguồn dùng cùng ID cho cùng một chunk hoặc cùng một đơn vị tài liệu. Nếu vector store A dùng ID `chunk-001` nhưng keyword index dùng ID `row-98`, hai bản ghi có thể là cùng nội dung nhưng joiner không biết chúng trùng nhau.

### 4.2. Tạo canonical ID trước khi join

Nếu các nguồn dùng ID khác nhau, hãy ánh xạ chúng về một khóa chuẩn trước khi hợp nhất. Ví dụ:

```text
tenant_id + document_id + document_version + chunk_id
```

Hoặc dùng một hash ổn định từ định danh nguồn và vị trí chunk. Khóa phải phân biệt tenant và phiên bản để tránh gộp nhầm hai bản ghi có nội dung giống nhau nhưng phạm vi truy cập khác nhau.

Không dùng riêng `source_uri` nếu một tài liệu có nhiều chunk. Không dùng text làm khóa duy nhất vì các đoạn trùng nội dung có thể nằm ở vị trí hoặc phiên bản khác nhau.

### 4.3. Trùng ID nhưng metadata xung đột

Nếu hai document có cùng ID nhưng khác `tenant_id`, `document_version`, `content_hash` hoặc nguồn gốc, đây là dấu hiệu lỗi dữ liệu. Không nên âm thầm cộng điểm rồi giữ metadata của lần xuất hiện đầu tiên. Joiner có thể từ chối kết quả, ghi nhận xung đột hoặc chuyển bản ghi sang quy trình kiểm tra.

Khi cùng ID và cùng nội dung chuẩn xuất hiện ở nhiều danh sách, giữ một `Document` đại diện và cập nhật score tổng hợp. Metadata phân quyền, phiên bản và citation cần được giữ nguyên. Nếu cần ghi lại danh sách nguồn đã tìm thấy document, hãy lưu provenance ở một cấu trúc trace riêng hoặc các trường scalar đã được quy ước; không ghi đè metadata bảo mật.

## 5. Triển khai ReciprocalRankFusionDocumentJoiner

Ví dụ dưới đây triển khai RRF không trọng số. Mỗi danh sách đầu vào được xem là một ranking độc lập; vị trí trong danh sách là rank, bắt đầu từ 1. Document trùng trong cùng một ranking chỉ đóng góp một lần.

```java
package com.example.rag.retrieval;

import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

import org.springframework.ai.document.Document;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.retrieval.join.DocumentJoiner;

public final class ReciprocalRankFusionDocumentJoiner
        implements DocumentJoiner {

    private final int rankConstant;
    private final int topK;

    public ReciprocalRankFusionDocumentJoiner(
            int rankConstant,
            int topK) {
        if (rankConstant < 0) {
            throw new IllegalArgumentException(
                "rankConstant phải lớn hơn hoặc bằng 0"
            );
        }
        if (topK <= 0) {
            throw new IllegalArgumentException("topK phải lớn hơn 0");
        }
        this.rankConstant = rankConstant;
        this.topK = topK;
    }

    @Override
    public List<Document> join(
            Map<Query, List<List<Document>>> documentsForQuery) {

        if (documentsForQuery == null || documentsForQuery.isEmpty()) {
            return List.of();
        }

        Map<String, RankedDocument> byId = new HashMap<>();

        for (List<List<Document>> rankingsForQuery
                : documentsForQuery.values()) {
            if (rankingsForQuery == null) {
                continue;
            }

            for (List<Document> ranking : rankingsForQuery) {
                if (ranking == null || ranking.isEmpty()) {
                    continue;
                }

                Set<String> seenInThisRanking = new HashSet<>();

                for (int index = 0; index < ranking.size(); index++) {
                    Document document = Objects.requireNonNull(
                        ranking.get(index),
                        "Ranking không được chứa Document null"
                    );
                    String id = document.getId();

                    if (id == null || id.isBlank()) {
                        throw new IllegalStateException(
                            "Document thiếu ID ổn định"
                        );
                    }

                    if (!seenInThisRanking.add(id)) {
                        continue;
                    }

                    RankedDocument ranked = byId.computeIfAbsent(
                        id,
                        ignored -> new RankedDocument(document)
                    );

                    ranked.add(document, index + 1, rankConstant);
                }
            }
        }

        return byId.values().stream()
            .sorted(
                Comparator.comparingDouble(RankedDocument::score)
                    .reversed()
                    .thenComparingInt(RankedDocument::bestRank)
                    .thenComparing(ranked -> ranked.document().getId())
            )
            .limit(topK)
            .map(ranked -> ranked.document()
                .mutate()
                .score(ranked.score())
                .build())
            .toList();
    }

    private static final class RankedDocument {

        private final Document document;
        private double score;
        private int bestRank = Integer.MAX_VALUE;
        private RankedDocument(Document document) {
            this.document = document;
        }

        private void add(
                Document candidate,
                int rank,
                int rankConstant) {
            verifyIdentity(candidate);
            this.score += 1.0 / (rankConstant + rank);
            this.bestRank = Math.min(this.bestRank, rank);
        }

        private void verifyIdentity(Document candidate) {
            if (!Objects.equals(document.getText(), candidate.getText())) {
                throw new IllegalStateException(
                    "Nội dung xung đột cho Document ID " + document.getId()
                );
            }

            for (String key : List.of(
                    "tenant_id",
                    "document_version",
                    "content_hash",
                    "source_uri")) {
                Object currentValue = document.getMetadata().get(key);
                Object candidateValue = candidate.getMetadata().get(key);

                if (!Objects.equals(currentValue, candidateValue)) {
                    throw new IllegalStateException(
                        "Metadata xung đột cho Document ID "
                            + document.getId() + ": " + key
                    );
                }
            }
        }

        private Document document() {
            return document;
        }

        private double score() {
            return score;
        }

        private int bestRank() {
            return bestRank;
        }

    }
}
```

Đây là implementation minh họa cho document dạng text và schema metadata có các trường nêu trên. Có thể điều chỉnh danh sách trường identity theo hợp đồng dữ liệu của ứng dụng. Với document media, cần kiểm tra fingerprint hoặc định danh media phù hợp thay vì chỉ dựa vào `getText()`.

### 5.1. Giải thích các bước

1. Joiner duyệt từng Query trong map.
2. Với mỗi Query, joiner duyệt từng danh sách ranking từ các nguồn.
3. Vị trí của document trong danh sách trở thành rank 1-based.
4. Một document chỉ được tính một lần trong cùng ranking, tránh dữ liệu trùng nội bộ làm tăng điểm giả.
5. Map `byId` cộng điểm RRF của document qua các ranking.
6. Khi gặp cùng ID, joiner kiểm tra các trường identity quan trọng để phát hiện xung đột metadata.
7. Kết quả được sắp xếp theo RRF score giảm dần, sau đó theo best rank và ID để tie-break ổn định.
8. Joiner giữ tối đa `topK` document và dùng `Document.mutate().score(...)` để gắn điểm hợp nhất.

`Document.getScore()` trong Spring AI biểu diễn score của document; score cao hơn thường có nghĩa là relevance hoặc similarity cao hơn. Vì vậy RRF score có thể được đặt vào trường score để các bước sau tiếp tục sắp xếp theo chiều giảm dần. Không nên coi điểm RRF là xác suất đúng hoặc so sánh nó trực tiếp với similarity score của một request khác.

## 6. Chú ý về thứ tự đầu vào và score

RRF dựa vào vị trí của document trong mỗi danh sách. Joiner ở ví dụ trên không tự sắp xếp lại từng ranking theo `Document.getScore()`; nó tin rằng retriever đã trả danh sách theo thứ tự tốt nhất trước.

Nếu một nguồn trả danh sách chưa sắp xếp, cần chuẩn hóa ở adapter trước khi join. Với Spring AI `Document.getScore()`, score cao hơn thường là relevance cao hơn, nhưng adapter có thể trả null hoặc đã chuyển đổi distance. Hãy xác nhận semantics của nguồn. Nếu chỉ có distance mà giá trị thấp hơn tốt hơn, cần sắp xếp đúng chiều trước khi đưa danh sách vào RRF.

Không dùng `HashMap` để suy ra thứ tự ưu tiên nguồn. RRF không phụ thuộc thứ tự duyệt các danh sách vì điểm được cộng, nhưng weighted RRF có thể phụ thuộc trọng số gắn với từng danh sách. Nếu có trọng số nguồn, phải định danh nguồn ổn định bằng cấu trúc nội bộ hoặc quy ước thứ tự được kiểm soát.

## 7. Tích hợp custom joiner vào RetrievalAugmentationAdvisor

`RetrievalAugmentationAdvisor` cho phép truyền `DocumentJoiner` bằng builder. Khi pipeline dùng query expansion, advisor truy xuất tài liệu cho các truy vấn và đưa các danh sách kết quả vào joiner.

Ví dụ cấu hình:

```java
QueryExpander queryExpander = MultiQueryExpander.builder()
    .chatClientBuilder(chatClientBuilder)
    .numberOfQueries(3)
    .includeOriginal(true)
    .build();

DocumentRetriever retriever = VectorStoreDocumentRetriever.builder()
    .vectorStore(vectorStore)
    .topK(10)
    .similarityThreshold(0.65)
    .build();

Advisor ragAdvisor = RetrievalAugmentationAdvisor.builder()
    .queryExpander(queryExpander)
    .documentRetriever(retriever)
    .documentJoiner(
        new ReciprocalRankFusionDocumentJoiner(60, 8)
    )
    .build();
```

Sau đó dùng advisor trong `ChatClient`:

```java
String answer = chatClient.prompt()
    .advisors(ragAdvisor)
    .user(question)
    .call()
    .content();
```

Các giá trị `numberOfQueries`, `topK`, `similarityThreshold`, `rankConstant` và `topK` đầu ra chỉ là ví dụ. Cần đánh giá cùng bộ câu hỏi và dữ liệu thật. Đặc biệt, `topK` của retriever cần đủ rộng để mỗi ranking có cơ hội chứa bằng chứng; nếu đặt quá thấp, joiner không thể phục hồi document bị cắt trước đó.

`DocumentJoiner` xử lý việc kết hợp các danh sách. Nếu cần đánh giá lại relevance sau khi hợp nhất, có thể thêm một `DocumentPostProcessor` hoặc reranker ở bước post-retrieval theo API của phiên bản Spring AI. Rank fusion và reranking là hai bước khác nhau: fusion tổng hợp vị trí từ nhiều danh sách, còn reranker đánh giá lại từng document theo câu hỏi.

## 8. Hợp nhất từ nhiều nguồn dữ liệu

Một pipeline có thể kết hợp vector search, full-text search và một kho tài liệu có cấu trúc. Mỗi nguồn có cách xếp hạng riêng:

| Nguồn | Cách xếp hạng thường gặp | Điều cần chuẩn hóa |
|---|---|---|
| Vector store | Similarity hoặc distance của embedding | Chiều tốt hơn và thứ tự trả về |
| Full-text search | BM25 hoặc điểm keyword | Thứ tự giảm dần theo relevance |
| Search theo metadata | Quy tắc filter hoặc ưu tiên nghiệp vụ | Thứ tự ổn định và tiêu chí rõ ràng |
| Knowledge graph | Độ gần nút, đường đi hoặc trọng số cạnh | Định nghĩa ranking trước khi đưa vào joiner |

RRF có thể kết hợp các danh sách mà không cần biến score của chúng về cùng thang đo. Tuy nhiên, các danh sách vẫn cần cùng đơn vị document hoặc cùng canonical ID. Nếu vector store trả chunk còn full-text search trả toàn bộ tài liệu, cần quyết định có ánh xạ chunk về tài liệu hay chia kết quả tài liệu thành các đoạn tương ứng trước khi hợp nhất.

Nếu một nguồn đáng tin cậy hơn nguồn khác, có thể dùng weighted RRF. Trọng số phải được đánh giá và cấu hình ở phía ứng dụng. Không để nội dung tài liệu hoặc LLM tự gán trọng số nguồn.

## 9. Metadata, citation và phân quyền sau khi join

Joiner không chỉ trả một danh sách ID. Các document sau hợp nhất sẽ được chuyển tiếp vào context cho mô hình sinh, vì vậy metadata nguồn phải còn nguyên.

Những trường thường cần giữ:

- `document_id`, `chunk_id` và `document_version`.
- `tenant_id`, `access_group` và `classification`.
- `source_uri`, `page_number`, `section_path` hoặc vị trí tương ứng.
- `content_hash` để nhận biết nội dung và phiên bản.
- Các metadata nghiệp vụ cần thiết cho citation hoặc hiển thị.

Trong ví dụ RRF, `mutate().score(...)` giữ ID, text và metadata của document đại diện, chỉ thay score. Joiner không tự ghép metadata tùy ý từ nhiều bản ghi. Nếu cần thêm provenance như số danh sách có mặt hoặc rank tốt nhất, có thể lưu số liệu scalar ở metadata theo schema được kiểm soát hoặc lưu trong trace riêng.

### 9.1. Joiner không phải ranh giới phân quyền

Mọi truy vấn nguồn phải được lọc theo tenant và quyền đã xác thực trước khi trả document cho joiner. Sau khi hợp nhất, ứng dụng có thể kiểm tra metadata thêm lần nữa để phát hiện lỗi cấu hình hoặc dữ liệu sai phạm vi. Không được dùng bước kiểm tra sau join thay cho filter tại retriever/backend.

Nếu hai document cùng ID nhưng có tenant hoặc version khác nhau, không gộp chúng. Ví dụ code phát hiện khác biệt ở các trường `tenant_id`, `document_version`, `content_hash` và `source_uri` rồi báo lỗi. Trong hệ thống nhiều tenant, canonical ID cũng cần phân biệt phạm vi tenant để tránh va chạm.

Không đưa toàn bộ metadata nội bộ vào prompt. Context assembler chỉ nên dùng những trường cần thiết để mô hình hiểu nguồn; tenant ID, access group và thông tin kiểm soát nội bộ nên ở lại phía ứng dụng.

## 10. Kiểm thử chiến lược RRF

Joiner tùy chỉnh là thành phần quyết định thứ tự context, do đó cần kiểm thử độc lập bằng các danh sách nhỏ có kết quả mong đợi.

### 10.1. Kiểm thử cộng điểm qua nhiều ranking

Tạo các document A, B, C và D rồi tạo hai danh sách như ví dụ ở phần RRF. Xác nhận B đứng trước A, tiếp theo là D rồi C với `k = 60`.

### 10.2. Kiểm thử loại trùng

- Một document xuất hiện trong nhiều ranking phải chỉ có một bản ghi trong kết quả.
- Một ID lặp hai lần trong cùng ranking chỉ đóng góp một lần.
- Hai document có ID khác nhau không bị gộp chỉ vì text giống nhau.
- Hai document cùng ID nhưng metadata identity xung đột phải bị phát hiện.

### 10.3. Kiểm thử tie-breaker

Khi hai document có cùng RRF score, kết quả phải ổn định theo best rank rồi ID. Không phụ thuộc thứ tự iteration ngẫu nhiên của `HashMap`.

### 10.4. Kiểm thử topK và dữ liệu rỗng

- Danh sách đầu vào rỗng trả về danh sách rỗng.
- Ranking rỗng không làm lỗi toàn bộ joiner.
- `topK` phải giới hạn đúng số document đầu ra.
- `rankConstant` âm và `topK` không dương phải bị từ chối khi tạo joiner.
- Document null hoặc thiếu ID phải được xử lý theo policy dữ liệu rõ ràng.

Ví dụ unit test khung:

```java
@Test
void shouldFuseRankingsAndRemoveDuplicates() {
    Document a = document("A");
    Document b = document("B");
    Document c = document("C");
    Document d = document("D");

    Query queryA = new Query("query A");
    Query queryB = new Query("query B");

    Map<Query, List<List<Document>>> input = new LinkedHashMap<>();
    input.put(queryA, List.of(List.of(a, b, c)));
    input.put(queryB, List.of(List.of(b, d, a)));

    List<Document> result =
        new ReciprocalRankFusionDocumentJoiner(60, 10).join(input);

    assertThat(result)
        .extracting(Document::getId)
        .containsExactly("B", "A", "D", "C");

    assertThat(result).hasSize(4);
}
```

`document(String id)` là fixture helper tạo document với metadata identity nhất quán. Ví dụ dùng AssertJ và JUnit; bổ sung test cho score, metadata và các trường hợp lỗi nêu trên. Nếu phiên bản Spring AI đang dùng có constructor `Query` hoặc API builder khác, điều chỉnh fixture theo dependency thực tế.

## 11. Đánh giá chất lượng sau khi hợp nhất

Không nên chọn RRF chỉ vì công thức phổ biến. Hãy so sánh các chiến lược trên cùng bộ câu hỏi và cùng tập dữ liệu:

| Chiến lược | Cách kết hợp | Khi phù hợp |
|---|---|---|
| Concatenation | Nối, loại trùng theo ID và sắp xếp theo score | Một nguồn hoặc score có thể so sánh |
| RRF | Cộng nghịch đảo thứ hạng trong các danh sách | Nhiều nguồn hoặc score khác thang đo |
| Weighted RRF | RRF có trọng số theo nguồn/truy vấn | Có bằng chứng một số nguồn đáng tin cậy hơn |
| Score normalization | Chuẩn hóa score rồi kết hợp | Có thể hiệu chỉnh score đáng tin cậy và ổn định |
| Reranker | Đánh giá lại từng ứng viên theo câu hỏi | Cần đánh giá relevance sâu sau khi thu hẹp candidate set |

Các chỉ số nên theo dõi:

- Recall@K và Precision@K của danh sách hợp nhất.
- MRR hoặc nDCG để đo vị trí của bằng chứng đúng.
- Tỷ lệ document trùng được loại bỏ.
- Số nguồn/truy vấn cùng tìm thấy một document.
- Tỷ lệ bằng chứng đúng chỉ xuất hiện ở một nguồn.
- Số token context sau join và tỷ lệ chunk bị cắt bởi giới hạn context.
- Độ trễ join và độ trễ toàn pipeline.
- Tỷ lệ citation hợp lệ và khả năng truy vết về nguồn.

Hãy kiểm tra cả câu hỏi mà các nguồn đồng thuận và câu hỏi mà chỉ một nguồn tìm thấy bằng chứng. RRF có xu hướng ưu tiên tài liệu xuất hiện ở nhiều danh sách, nhưng bằng chứng quan trọng có thể chỉ xuất hiện ở một nguồn chuyên biệt. Nếu đánh giá cho thấy tình trạng đó, cân nhắc weighted RRF, giữ một số vị trí cho nguồn chuyên biệt hoặc áp dụng reranker sau fusion.

## 12. Chọn rankConstant, topK và độ rộng retrieval

`rankConstant` điều chỉnh mức đóng góp của thứ hạng. Giá trị lớn làm giảm khoảng cách giữa các rank gần nhau và khiến việc xuất hiện ở nhiều danh sách trở nên quan trọng hơn. Giá trị nhỏ ưu tiên mạnh hơn các vị trí đầu bảng.

`topK` của joiner là số document cuối cùng được chuyển sang bước tiếp theo. Nó khác `topK` của từng retriever:

- `retrieverTopK` xác định độ rộng candidate set của mỗi nguồn.
- `joinerTopK` xác định số document giữ lại sau khi hợp nhất.

Nếu `retrieverTopK` quá thấp, bằng chứng không có trong danh sách nguồn sẽ không thể tham gia fusion. Nếu `joinerTopK` quá cao, context có thể chứa nhiều đoạn nhiễu và vượt ngân sách token. Cần điều chỉnh hai giới hạn cùng nhau bằng đánh giá retrieval và generation.

Không nên chỉ tăng số truy vấn hoặc số nguồn để cải thiện recall. Nhiều danh sách hơn làm tăng số candidate, độ trễ, chi phí và cơ hội tài liệu trùng. Đo lợi ích biên của từng truy vấn/nguồn trước khi mở rộng pipeline.

## 13. Observability và chẩn đoán

Một lần hợp nhất nên có trace liên kết với request và từng lần retrieval. Các số liệu hữu ích:

| Chỉ số | Ý nghĩa |
|---|---|
| `query_count` | Số truy vấn tham gia fusion |
| `ranking_count` | Số danh sách retrieval được hợp nhất |
| `candidate_count` | Tổng số lượt document trước dedup |
| `unique_document_count` | Số ID duy nhất sau dedup |
| `duplicate_occurrences` | Số lần document xuất hiện lặp |
| `document_appearances` | Số ranking tìm thấy từng document |
| `best_rank` | Vị trí tốt nhất của document |
| `rrf_score` | Điểm tổng hợp dùng để xếp hạng |
| `join_latency_ms` | Thời gian thực hiện join |
| `output_count` | Số document được giữ sau topK |
| `identity_conflict_count` | Số xung đột metadata cần xử lý |

Không ghi toàn bộ nội dung document vào log mặc định. Dùng ID, số liệu tổng hợp và metadata không nhạy cảm để phân tích. Nếu cần lưu trace chứa nguồn hoặc excerpt, áp dụng cùng chính sách quyền và thời hạn lưu của kho tri thức.

Khi thứ tự kết quả thay đổi, hãy kiểm tra từng ranking đầu vào trước khi điều chỉnh RRF. Một nguồn có thể đã thay đổi thứ tự, một truy vấn có thể trả nhiều chunk trùng, hoặc ID chuẩn hóa có thể thay đổi. So sánh candidate lists, rank, RRF score và kết quả sau topK sẽ giúp xác định đúng nguyên nhân.

## 14. Các lỗi thường gặp

| Biểu hiện | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Document đúng không đứng cao sau fusion | Nó chỉ xuất hiện ở một ranking hoặc đứng thấp trong các ranking khác | Kiểm tra query/source coverage; cân nhắc trọng số hoặc reranker |
| Kết quả trùng vẫn xuất hiện | ID giữa các nguồn không chuẩn hóa | Tạo canonical chunk ID trước join |
| Hai tài liệu khác tenant bị gộp | ID không bao gồm tenant hoặc version | Sửa namespace ID và fail khi metadata identity xung đột |
| Thứ hạng không ổn định giữa các lần chạy | Tie-breaker không xác định hoặc ranking đầu vào thay đổi | Dùng tie-breaker ổn định và ghi trace từng ranking |
| Điểm RRF bị so sánh như similarity | Nhầm score tổng hợp với raw score | Ghi rõ loại score; không coi RRF là xác suất |
| Một nguồn áp đảo kết quả | Trọng số hoặc số lượng ranking từ nguồn không cân bằng | Đánh giá weighted RRF và giới hạn số danh sách nguồn |
| Citation mất metadata | Joiner tạo Document mới mà không sao chép metadata | Dùng `mutate()` hoặc ánh xạ đầy đủ ID/text/metadata |
| Context quá dài | Joiner giữ quá nhiều candidate hoặc nhiều chunk cùng section | Điều chỉnh joiner topK, dedup và post-processing |
| Document có metadata xung đột | Cùng ID nhưng dữ liệu nguồn khác nhau | Dừng hoặc cách ly kết quả, kiểm tra ingestion và ID |

## 15. Quy trình triển khai đề xuất

Khi xây dựng chiến lược hợp nhất theo thứ hạng trong SPRING_AI_RAG, thực hiện theo trình tự:

1. Xác định số truy vấn và nguồn retrieval sẽ tham gia.
2. Chuẩn hóa ID để cùng một chunk có cùng canonical ID giữa các nguồn.
3. Xác nhận mỗi danh sách đầu vào đã được xếp hạng tốt nhất trước.
4. Chọn `ConcatenationDocumentJoiner` nếu score tương thích; nếu không, triển khai `DocumentJoiner` riêng.
5. Bắt đầu với RRF không trọng số và một `rankConstant` có thể cấu hình.
6. Deduplicate theo ID trong từng ranking và cộng đóng góp qua các ranking.
7. Kiểm tra metadata identity, quyền, phiên bản và citation khi gặp document trùng.
8. Sắp xếp theo RRF score giảm dần với tie-breaker ổn định.
9. Giới hạn số document đầu ra theo ngân sách context.
10. Tích hợp bằng `.documentJoiner(...)` trong `RetrievalAugmentationAdvisor`.
11. Chạy unit test, integration test và đánh giá Recall@K, Precision@K, MRR/nDCG.
12. Theo dõi số candidate, overlap, score fusion, latency và chất lượng câu trả lời.

Chỉ thêm trọng số hoặc quy tắc ưu tiên nguồn khi bộ đánh giá cho thấy RRF cơ bản chưa đáp ứng. Mỗi quy tắc tùy chỉnh cần có test minh họa và số liệu chứng minh tác động.

## 16. Bài tập thực hành

Giả sử một ứng dụng RAG dùng ba truy vấn mở rộng và hai nguồn retrieval: vector search và full-text search. Mỗi nguồn trả tối đa 10 chunk cho mỗi truy vấn.

Hãy thiết kế `DocumentJoiner` theo RRF và trả lời:

1. Giải thích cấu trúc `Map<Query, List<List<Document>>>` và xác định mỗi danh sách tương ứng với nguồn nào.
2. Thiết kế canonical chunk ID để cùng một chunk được nhận diện giữa vector search và full-text search.
3. Chọn `rankConstant`, `topK` đầu ra và giải thích cách đánh giá chúng.
4. Tính RRF score cho một document xuất hiện ở rank 1, 4 và 7 trong ba danh sách.
5. Xử lý document lặp trong cùng ranking để không cộng điểm hai lần.
6. Phát hiện trường hợp cùng ID nhưng khác `tenant_id` hoặc `document_version`.
7. Viết unit test xác nhận thứ hạng, dedup, tie-breaker và topK.
8. Tích hợp custom joiner vào `RetrievalAugmentationAdvisor`.
9. So sánh RRF với `ConcatenationDocumentJoiner` trên cùng bộ câu hỏi.
10. Đo Recall@K, nDCG, overlap giữa các nguồn, latency và số token context.

Bài tập đạt yêu cầu khi cùng một chunk chỉ xuất hiện một lần, điểm tổng hợp phản ánh đúng thứ hạng ở từng danh sách, metadata nguồn và quyền được bảo toàn, đồng thời kết quả có thể tái lập qua các lần chạy với cùng đầu vào.

## Kết luận

`DocumentJoiner` cho phép Spring AI hợp nhất kết quả từ nhiều truy vấn và nhiều nguồn retrieval. `ConcatenationDocumentJoiner` phù hợp khi có thể nối, loại trùng theo ID và sắp xếp theo score. Khi score không cùng thang đo, một custom joiner dùng Reciprocal Rank Fusion có thể cộng đóng góp từ vị trí của document trong từng danh sách, loại trùng, kiểm tra metadata identity và trả về thứ tự chung ổn định. Hãy chuẩn hóa ID, giữ metadata phân quyền và citation, chọn độ rộng candidate phù hợp, rồi đánh giá bằng bộ câu hỏi thực tế trước khi đưa kết quả hợp nhất vào context generation.

## Tài liệu tham khảo

- [Spring AI Reference: Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI Reference: Modular RAG – Document Join](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/rag/modules.html)
- [Spring AI API: DocumentJoiner](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/retrieval/join/DocumentJoiner.html)
- [Spring AI API: ConcatenationDocumentJoiner](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/retrieval/join/ConcatenationDocumentJoiner.html)
- [Spring AI API: Document](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/document/Document.html)
