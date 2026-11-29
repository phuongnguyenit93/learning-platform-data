# Phân biệt điểm tương đồng giữa các mô hình, phép đo và kho vector

Khi tìm kiếm ngữ nghĩa, VectorStore trả về các tài liệu được xếp hạng theo mức độ gần với vector truy vấn. Kết quả thường có một điểm số hoặc một khoảng cách để ứng dụng quyết định tài liệu nào được giữ lại.

Điểm số này không có cùng ý nghĩa trong mọi trường hợp. Nó phụ thuộc vào mô hình embedding, cách chuẩn hóa vector, phép đo được chọn và cách adapter của vector store chuyển kết quả từ backend. Vì vậy, không nên lấy một ngưỡng như 0.8 rồi dùng chung cho mọi model hoặc mọi kho vector.

## 1. Điểm tương đồng biểu thị điều gì?

EmbeddingModel biến văn bản thành vector số. Vector truy vấn được tạo từ câu hỏi; vector tài liệu được tạo từ nội dung đã chia chunk và lưu trong VectorStore. Phép đo so sánh hai vector để xếp hạng các tài liệu ứng viên.

Một kết quả tìm kiếm có thể chứa:

- Document: nội dung và metadata của đoạn tài liệu.
- Score: điểm liên quan hoặc tương đồng; thông thường điểm cao hơn biểu thị kết quả phù hợp hơn.
- Distance: khoảng cách giữa vector truy vấn và vector tài liệu; thông thường khoảng cách thấp hơn biểu thị hai vector gần nhau hơn.

Trong Spring AI, Document có phương thức getScore() để đọc relevance score nếu adapter cung cấp. Một số adapter còn lưu khoảng cách thô vào metadata. Không nên mặc định mọi VectorStore đều trả cùng loại đại lượng hoặc cùng thang điểm.

~~~mermaid
flowchart TD
    A["Câu hỏi"] --> B["EmbeddingModel"]
    B --> C["Query vector"]
    D["Các chunk tài liệu"] --> E["EmbeddingModel"]
    E --> F["Document vectors"]
    C --> G["VectorStore + metric"]
    F --> G
    G --> H["Xếp hạng kết quả"]
    H --> I["Document + score/distance"]
~~~

Điểm số phục vụ xếp hạng và lọc kết quả. Nó không phải xác suất tài liệu chứa câu trả lời, cũng không tự chứng minh rằng nội dung thực sự giải quyết được câu hỏi.

## 2. Ba phép đo thường gặp

### Cosine similarity

Cosine similarity đo góc giữa hai vector:

\[
\operatorname{cosine}(q,d)=
\frac{q\cdot d}{\|q\|\|d\|}
\]

Trong đó q là vector truy vấn, d là vector tài liệu, dấu chấm biểu thị tích vô hướng và norm là độ dài vector.

Về mặt toán học, cosine similarity nằm trong khoảng từ -1 đến 1:

- Gần 1: hai vector gần cùng hướng.
- Gần 0: hai vector gần vuông góc.
- Gần -1: hai vector gần ngược hướng.

Trong một số hệ thống embedding, điểm thực tế thường tập trung trong một khoảng hẹp hơn. Vì vậy, không thể suy ra một ngưỡng phổ quát chỉ từ miền toán học.

### Cosine distance

Một backend có thể lưu hoặc truy vấn theo cosine distance:

\[
\operatorname{cosineDistance}(q,d)
=1-\operatorname{cosine}(q,d)
\]

Cosine similarity càng cao thì cosine distance càng thấp. Với hai vector cùng hướng, cosine distance bằng 0. Khi đọc kết quả, phải biết backend trả similarity hay distance để không đảo ngược thứ tự.

### Euclidean distance (L2)

Euclidean distance đo khoảng cách đường thẳng giữa hai vector:

\[
d_{L2}(q,d)=
\sqrt{\sum_{i=1}^{n}(q_i-d_i)^2}
\]

Khoảng cách càng nhỏ thì hai vector càng gần. Đại lượng này chịu ảnh hưởng của cả hướng và độ lớn vector.

### Dot product (inner product)

Tích vô hướng được tính bằng:

\[
q\cdot d=\sum_{i=1}^{n}q_i d_i
\]

Điểm càng lớn thường được xếp hạng càng cao. Tuy nhiên, dot product phụ thuộc vào norm của vector. Một vector có độ lớn lớn có thể nhận điểm cao dù hướng của nó không phù hợp bằng vector khác.

| Phép đo | Đại lượng | Chiều xếp hạng tốt hơn | Ảnh hưởng của norm |
|---|---|---|---|
| Cosine similarity | Mức độ cùng hướng | Cao hơn | Được chuẩn hóa |
| Cosine distance | Khoảng cách theo góc | Thấp hơn | Được chuẩn hóa |
| Euclidean distance | Khoảng cách hình học | Thấp hơn | Có |
| Dot product | Tích vô hướng | Cao hơn | Có |

## 3. Khi nào các phép đo cho cùng thứ tự?

Nếu cả vector truy vấn và vector tài liệu đều được chuẩn hóa L2 về độ dài 1:

\[
\|\hat q\|=\|\hat d\|=1
\]

Khi đó:

\[
\hat q\cdot\hat d
=\operatorname{cosine}(q,d)
\]

Và:

\[
\|\hat q-\hat d\|^2
=2-2\operatorname{cosine}(q,d)
\]

Do đó, với các vector đã chuẩn hóa:

- Dot product tăng thì cosine similarity cũng tăng.
- Cosine similarity tăng thì Euclidean distance giảm.
- Ba phép đo tạo ra cùng thứ tự xếp hạng nếu dùng đúng quy ước.

Quan hệ này không bảo đảm khi vector chưa được chuẩn hóa. Khi đổi metric, cần xác nhận model có chuẩn hóa embedding hay không và backend có tự chuẩn hóa vector khi ghi hoặc tìm kiếm hay không.

Chuẩn hóa không phải thao tác có thể thêm tùy ý ở riêng một phía. Nếu tài liệu đã lưu chưa chuẩn hóa nhưng ứng dụng chuẩn hóa query, hình học dùng để so sánh sẽ thay đổi.

## 4. Vì sao hai mô hình embedding có thể cho điểm khác nhau?

Hai EmbeddingModel có thể cùng tạo vector 768 chiều nhưng vẫn biểu diễn nội dung trong hai không gian khác nhau. Số chiều chỉ cho biết kích thước vector, không chứng minh các tọa độ có cùng ý nghĩa.

Điểm số và thứ hạng phụ thuộc vào các yếu tố sau:

**Dữ liệu và mục tiêu huấn luyện.** Mô hình được huấn luyện trên tập dữ liệu, ngôn ngữ và nhiệm vụ khác nhau sẽ học cách đặt các nội dung gần nhau theo những tiêu chí khác nhau.

**Phiên bản và cấu hình model.** Thay model, revision, prompt hoặc task type có thể thay đổi phân bố embedding và điểm tương đồng.

**Đặc tính norm và chuẩn hóa.** Nếu norm thay đổi đáng kể giữa các văn bản, dot product có thể phản ánh cả độ lớn vector. Cosine loại bỏ ảnh hưởng trực tiếp của norm.

**Ngôn ngữ và miền nội dung.** Model đa ngôn ngữ, model chuyên mã nguồn hoặc model chuyên một lĩnh vực có thể cho kết quả khác nhau trên cùng một tập câu hỏi.

**Chế độ query/document.** Một số model hỗ trợ task riêng cho truy vấn và tài liệu. Nếu có, cần dùng đúng chế độ ở cả lúc nạp dữ liệu và lúc tìm kiếm.

Không so sánh trực tiếp vector từ hai model khác nhau chỉ vì chúng có cùng số chiều. Khi đánh giá model mới, phải tạo lại vector tài liệu và vector truy vấn bằng cùng một model profile tương thích.

## 5. Cùng một metric nhưng điểm vẫn khác giữa các vector store

VectorStore có thể sử dụng cùng một phép đo nhưng chuyển khoảng cách thô thành score theo cách khác nhau. Adapter cũng có thể lưu thêm distance trong metadata hoặc chuẩn hóa điểm để ứng dụng dễ đọc.

Một số ví dụ trong hệ sinh thái Spring AI 2.1.0:

| Vector store | Cấu hình/phép đo | Cách đọc kết quả cần lưu ý |
|---|---|---|
| PostgreSQL với pgvector | COSINE_DISTANCE, EUCLIDEAN_DISTANCE hoặc NEGATIVE_INNER_PRODUCT | PgVectorStore trả Document score theo quy ước 1 - distance; distance thô có thể nằm trong metadata dưới khóa distance |
| Redis | COSINE, L2 hoặc IP | Redis VectorStore chuẩn hóa kết quả thành score từ 0 đến 1, trong đó 1 là giống nhất |
| MariaDB Vector | COSINE hoặc EUCLIDEAN | Tài liệu adapter mô tả score = 1 - distance, trong khoảng 0 đến 1 |

Các quy ước này thuộc adapter và phiên bản cụ thể. Khi nâng cấp Spring AI hoặc thay backend, hãy kiểm tra lại cách adapter tạo Document score và cách SearchRequest áp dụng threshold.

### Ví dụ cấu hình metric của pgvector

Spring AI PgVectorStore mặc định dùng COSINE_DISTANCE. Có thể cấu hình metric trong application.yml:

~~~yaml
spring:
  ai:
    vectorstore:
      pgvector:
        distance-type: COSINE_DISTANCE
        index-type: HNSW
        dimensions: 1536
~~~

Pgvector cũng hỗ trợ EUCLIDEAN_DISTANCE và NEGATIVE_INNER_PRODUCT. Nếu embedding được chuẩn hóa L2, Euclidean distance và inner product có thể tạo cùng thứ tự xếp hạng với cosine, theo quan hệ ở phần trước.

Khi thay distance-type, cần kiểm tra operator class của index và cấu hình chỉ mục. Metric truy vấn, operator class và cách model tạo vector cần thống nhất.

### Khác biệt do chỉ mục gần đúng

Một vector store có thể dùng exact nearest-neighbor search hoặc approximate nearest-neighbor (ANN) như HNSW và IVFFlat. ANN đánh đổi một phần độ chính xác truy xuất để lấy tốc độ và khả năng mở rộng.

Vì vậy, ngay cả khi model và metric giống nhau, kết quả top-k có thể thay đổi do cấu hình index, số lượng vector, tham số tìm kiếm hoặc cập nhật dữ liệu. Khi so sánh chất lượng metric, nên có một baseline exact search; sau đó đánh giá riêng ảnh hưởng của ANN.

## 6. Đọc score và distance trong Spring AI

SearchRequest cho phép đặt query, topK và similarityThreshold. Kết quả là danh sách Document:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

public class SearchScoreInspector {

    private final VectorStore vectorStore;

    public SearchScoreInspector(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> search(String question) {
        SearchRequest request = SearchRequest.builder()
                .query(question)
                .topK(10)
                .similarityThreshold(0.65)
                .build();

        List<Document> results = vectorStore.similaritySearch(request);

        for (Document document : results) {
            Double score = document.getScore();
            Object rawDistance = document.getMetadata().get("distance");

            System.out.printf(
                    "id=%s, score=%s, distance=%s%n",
                    document.getId(),
                    score,
                    rawDistance
            );
        }

        return results;
    }
}
~~~

Các điểm cần nhớ:

- Document.getScore() trả về relevance score nếu adapter cung cấp; kiểu trả về có thể null.
- Trong Spring AI 2.1.0, PgVectorStore cung cấp score theo quy ước 1 - distance. Nếu ứng dụng cần distance thô, có thể đọc metadata distance theo tài liệu adapter.
- Khóa metadata distance có ý nghĩa đặc thù trong PgVectorStore. Tránh dùng cùng tên cho một thuộc tính nghiệp vụ của tài liệu.
- Không giả định metadata distance luôn tồn tại hoặc có cùng kiểu dữ liệu trong mọi VectorStore.

## 7. Hiểu đúng similarityThreshold và topK

topK là số kết quả tối đa mà ứng dụng muốn lấy. similarityThreshold là ngưỡng điểm tương đồng thấp nhất để giữ lại kết quả theo quy ước của Spring AI.

Ví dụ:

~~~java
SearchRequest request = SearchRequest.builder()
        .query("Cách cấu hình kết nối PostgreSQL")
        .topK(8)
        .similarityThreshold(0.72)
        .build();
~~~

Nếu có nhiều hơn tám tài liệu phù hợp, topK giới hạn số lượng trả về. Nếu không tài liệu nào đạt threshold, kết quả có thể rỗng dù vector store vẫn tìm thấy các ứng viên gần nhất.

Spring AI kiểm tra similarityThreshold trong khoảng 0 đến 1. Tuy nhiên, một giá trị hợp lệ về mặt API không có nghĩa là ngưỡng đó đã được hiệu chỉnh phù hợp với model và backend. Đừng mặc định 0.8 ở model A có cùng độ tin cậy với 0.8 ở model B.

Nên hiệu chỉnh threshold trên tập truy vấn đại diện. Hãy xem xét cả trường hợp trả về tài liệu không liên quan và trường hợp bỏ sót tài liệu thực sự cần thiết.

## 8. Đánh giá model, metric và backend bằng cùng một quy trình

Để so sánh công bằng, cần kiểm soát các yếu tố không thuộc biến đang thử nghiệm.

### Khi so sánh embedding model

1. Chuẩn bị tập tài liệu và tập truy vấn có nhãn liên quan.
2. Tạo một collection riêng cho mỗi model.
3. Dùng chính model đó tạo embedding cho cả tài liệu và truy vấn.
4. Giữ nguyên cách trích xuất, chunking, metadata filter và topK.
5. Chạy cùng bộ truy vấn và ghi lại thứ hạng, score, latency.
6. Đo Recall@k, MRR hoặc nDCG.
7. So sánh chất lượng, chi phí embedding, dung lượng vector và thời gian xử lý.

### Khi so sánh metric

Giữ nguyên model, vector tài liệu, query vector và tập dữ liệu. Chỉ thay metric hoặc cấu hình distance type. Nếu model yêu cầu vector chuẩn hóa, bảo đảm cùng quy trình chuẩn hóa ở mọi lần chạy.

### Khi so sánh vector store

Giữ nguyên model, vector, metric, metadata và truy vấn. Xác minh từng backend thực sự sử dụng cùng phép đo và cùng quy tắc score. Đánh giá riêng exact search và ANN để nhận biết sai khác do thuật toán chỉ mục.

Bảng ghi nhận thử nghiệm nên có:

| Nhóm | Thông tin cần lưu |
|---|---|
| Model | Provider, model name, revision, dimensions, query/document task |
| Dữ liệu | Corpus version, chunking config, preprocessing version |
| Metric | Cosine, L2, inner product, chuẩn hóa vector |
| Backend | Vector store, phiên bản, index type, ANN parameters |
| Truy vấn | Bộ query, filter, topK, threshold |
| Kết quả | Recall@k, MRR, nDCG, latency, số kết quả |
| Chi phí | Token embedding, chi phí API, dung lượng lưu trữ |

## 9. Các chỉ số đánh giá retrieval

Không nên chỉ nhìn vào score trung bình. Hãy đánh giá thứ hạng tài liệu có liên quan theo nhiều góc độ.

| Chỉ số | Ý nghĩa |
|---|---|
| Precision@k | Tỷ lệ kết quả trong top-k thực sự liên quan |
| Recall@k | Tỷ lệ tài liệu liên quan được tìm thấy trong top-k |
| HitRate@k | Tỷ lệ truy vấn có ít nhất một kết quả liên quan trong top-k |
| MRR | Đánh giá vị trí của kết quả liên quan đầu tiên |
| nDCG@k | Đánh giá thứ hạng khi có nhiều mức độ liên quan |

Ví dụ, nếu câu hỏi có bốn tài liệu được gán nhãn liên quan nhưng top-5 chỉ tìm được một tài liệu, Recall@5 thấp dù score của tài liệu đứng đầu rất cao. Ngược lại, top-5 có thể chứa đủ tài liệu liên quan nhưng xếp chúng ở cuối; MRR hoặc nDCG sẽ phản ánh vấn đề thứ hạng.

Trong RAG, nên đánh giá thêm khả năng câu trả lời sử dụng đúng context. Retrieval tốt là bước đầu; nội dung chunk vẫn cần đầy đủ và có khả năng trả lời câu hỏi.

## 10. Hiệu chỉnh threshold theo dữ liệu thực tế

Một quy trình hiệu chỉnh threshold có thể thực hiện như sau:

1. Chạy truy vấn trên tập validation có nhãn liên quan.
2. Thu thập score và nhãn liên quan của từng kết quả.
3. Thử một dải threshold trên chính tập validation.
4. Tính Precision, Recall và tỷ lệ truy vấn không có kết quả ở mỗi ngưỡng.
5. Chọn ngưỡng theo chi phí của false positive và false negative trong nghiệp vụ.
6. Kiểm tra lại trên tập test độc lập trước khi triển khai.

Nếu hệ thống có nhiều nhóm dữ liệu khác nhau, score distribution có thể thay đổi theo ngôn ngữ, loại tài liệu hoặc độ dài query. Có thể cần hiệu chỉnh theo nhóm hoặc bổ sung reranker thay vì dùng một threshold cứng cho mọi trường hợp.

Không tối ưu threshold trên tập test rồi báo cáo chính tập đó như kết quả độc lập. Tách validation để lựa chọn cấu hình và test để ước lượng hiệu quả sau cùng.

## 11. Những lỗi thường gặp

**Coi score là xác suất.** Score 0.9 không có nghĩa 90% chắc chắn đúng. Đây là đại lượng phục vụ xếp hạng theo quy ước của model và adapter.

**So sánh score giữa hai model khác nhau.** Phân bố embedding khác nhau khiến score không cùng thang đo. So sánh chất lượng bằng nhãn liên quan và retrieval metrics.

**So sánh raw distance với similarity score.** Distance thấp hơn là tốt hơn; similarity score cao hơn là tốt hơn. Xác định loại đại lượng trước khi đặt threshold.

**Dùng vector từ model khác nhau trong cùng không gian.** Cùng số chiều không bảo đảm tương thích. Tạo lại embedding tài liệu và truy vấn bằng cùng model profile.

**Đổi metric nhưng quên chuẩn hóa.** Dot product, cosine và L2 có quan hệ tương đương về thứ hạng trong một số điều kiện chuẩn hóa. Không mặc định quan hệ đó đúng cho vector chưa chuẩn hóa.

**Chỉ so sánh topK mà bỏ qua ANN.** HNSW và IVFFlat có thể làm thay đổi recall và latency. Đo chất lượng index độc lập với metric.

**Dùng một threshold cho mọi backend.** Adapter có thể chuyển score khác nhau. Hiệu chỉnh lại threshold sau khi thay backend hoặc phiên bản.

**Chỉ đánh giá điểm số mà không đánh giá nội dung.** Chunk có score cao vẫn có thể thiếu điều kiện hoặc ngữ cảnh cần thiết. Kiểm tra thủ công các truy vấn khó và đánh giá chất lượng câu trả lời RAG.

## 12. Checklist khi thay model, metric hoặc vector store

- [ ] Đã xác định model embedding, revision, dimensions và chế độ query/document.
- [ ] Tài liệu và truy vấn dùng cùng model profile tương thích.
- [ ] Đã xác định vector có được chuẩn hóa hay không.
- [ ] Đã xác định metric là cosine, cosine distance, L2 hay inner product.
- [ ] Đã xác định backend trả score hay distance và cách chuyển đổi.
- [ ] Đã kiểm tra Document.getScore() và metadata distance theo adapter.
- [ ] Đã kiểm tra topK, similarityThreshold và quy tắc lọc kết quả.
- [ ] Đã đánh giá exact search và ANN riêng biệt.
- [ ] Đã dùng tập query có nhãn để đo Precision@k, Recall@k, MRR hoặc nDCG.
- [ ] Đã hiệu chỉnh threshold trên validation set.
- [ ] Đã đo latency, chi phí embedding và dung lượng index.
- [ ] Đã tạo lại embedding khi model hoặc embedding profile thay đổi.

Điểm tương đồng chỉ có ý nghĩa khi biết nó được tạo bởi model nào, metric nào và adapter nào. Spring AI cung cấp API thống nhất để truy vấn VectorStore, nhưng việc diễn giải score vẫn cần căn cứ vào model, cấu hình metric và quy ước của backend. Hãy so sánh bằng tập dữ liệu có nhãn, dùng score để xếp hạng trong cùng cấu hình và hiệu chỉnh threshold trước khi đưa thay đổi vào production.

## Tài liệu tham khảo

- [Spring AI 2.1.0 — Vector Databases và SearchRequest](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI 2.1.0 — Understanding Vectors](https://docs.spring.io/spring-ai/reference/api/vectordbs/understand-vectordbs.html)
- [Spring AI 2.1.0 — PGvector](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html)
- [Spring AI 2.1.0 — Redis Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/redis.html)
- [Spring AI 2.1.0 — MariaDB Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/mariadb.html)
- [Spring AI 2.1.0 — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)
