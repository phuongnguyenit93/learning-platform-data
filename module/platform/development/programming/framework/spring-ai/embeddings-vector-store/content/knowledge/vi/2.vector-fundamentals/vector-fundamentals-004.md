# Phân biệt khoảng cách, điểm tương đồng và xác suất đúng

Khi dùng embedding để tìm tài liệu trong Spring AI, kết quả thường được sắp xếp theo một con số gọi là *similarity score* hoặc *distance*. Con số này hữu ích để xếp hạng các vector gần với câu truy vấn, nhưng nó không tự cho biết tài liệu có chắc chắn đúng hay không.

Ba khái niệm cần tách biệt là:

- **Khoảng cách (distance):** đo mức độ tách biệt giữa hai vector. Theo quy ước phổ biến, khoảng cách càng nhỏ thì hai vector càng gần.
- **Điểm tương đồng (similarity):** đo mức độ giống nhau giữa hai vector. Với các thước đo thường gặp, điểm càng lớn thì hai vector càng tương đồng.
- **Xác suất đúng (probability):** biểu thị khả năng một sự kiện xảy ra, chẳng hạn tài liệu thực sự liên quan hoặc câu trả lời thực sự đúng. Muốn diễn giải một con số thành xác suất, cần có dữ liệu đánh giá và bước hiệu chỉnh phù hợp.

Phân biệt đúng ba khái niệm này giúp chọn metric phù hợp, đặt ngưỡng truy xuất có căn cứ và tránh hiểu nhầm rằng kết quả có điểm cao đồng nghĩa với câu trả lời chắc chắn chính xác.

## 1. Vector embedding biểu diễn nội dung như thế nào?

Embedding model chuyển văn bản thành một vector số có số chiều cố định. Có thể ký hiệu vector của câu truy vấn là \(q\), vector của một đoạn tài liệu là \(d\), và cả hai thuộc không gian \(\mathbb{R}^n\).

```text
Văn bản truy vấn ── EmbeddingModel ──> vector q
                                           │
                                           │ so sánh theo metric
                                           ▼
Văn bản tài liệu ── EmbeddingModel ──> vector d ──> distance / similarity
```

Mô hình học cách đặt những nội dung có quan hệ ngữ nghĩa gần nhau vào các vùng có quan hệ hình học nhất định. Vector của hai đoạn nói về cùng một chủ đề có thể gần nhau dù cách dùng từ khác nhau. Ngược lại, hai đoạn có từ ngữ giống nhau vẫn có thể khác ý nghĩa trong ngữ cảnh.

Khoảng cách hay điểm tương đồng chỉ đo quan hệ hình học giữa các vector theo một công thức đã chọn. Chúng không đọc hiểu nội dung theo cách con người, cũng không tự kiểm chứng một phát biểu trong tài liệu.

Trong một luồng Spring AI, `EmbeddingModel` tạo embedding cho văn bản và `VectorStore` lưu trữ, lập chỉ mục, rồi tìm các vector phù hợp với truy vấn. Việc tìm kiếm phụ thuộc đồng thời vào embedding model, cách chia đoạn, metric và cấu hình của vector store.

## 2. Khoảng cách và điểm tương đồng khác nhau ở đâu?

Hai nhóm thước đo trả lời câu hỏi gần giống nhau nhưng có chiều diễn giải ngược nhau:

- Distance thường được **tối thiểu hóa**: giá trị thấp hơn nghĩa là gần hơn.
- Similarity thường được **tối đa hóa**: giá trị cao hơn nghĩa là giống nhau hơn.

Không nên nhìn một con số rồi kết luận nó tốt hay xấu trước khi biết công thức và chiều xếp hạng của metric.

### 2.1. Cosine similarity và cosine distance

Cosine similarity đo góc giữa hai vector, không trực tiếp đo độ dài của chúng:

\[
\operatorname{cosine}(q,d)=
\frac{q\cdot d}{\lVert q\rVert\,\lVert d\rVert}
\]

Trong đó \(q\cdot d\) là tích vô hướng và \(\lVert q\rVert\) là độ dài vector. Với vector khác vector không, cosine similarity nằm trong khoảng \([-1,1]\):

- Gần \(1\): hai vector cùng hướng.
- Gần \(0\): hai vector gần vuông góc.
- Gần \(-1\): hai vector ngược hướng.

Embedding thực tế có thể tập trung trong một phần của không gian nên không nhất thiết xuất hiện đầy đủ mọi giá trị trong khoảng này. Phân bố điểm phụ thuộc mô hình và dữ liệu.

Cosine distance thường được định nghĩa là:

\[
\operatorname{cosineDistance}(q,d)=1-\operatorname{cosine}(q,d)
\]

Theo định nghĩa này, cosine distance nằm trong khoảng \([0,2]\), và giá trị thấp hơn biểu thị hai vector gần hơn. Một số thư viện hoặc hệ thống có thể biến đổi distance thành score theo quy ước riêng; cần kiểm tra tài liệu của hệ thống đang dùng.

Cosine thường hữu ích khi muốn so sánh hướng của vector và giảm ảnh hưởng của độ lớn vector. Đây là lý do nó xuất hiện phổ biến trong semantic search. Tuy nhiên, không có metric nào mặc nhiên tốt nhất cho mọi embedding model và mọi tập dữ liệu.

### 2.2. Dot product (tích vô hướng)

Tích vô hướng được tính bằng:

\[
q\cdot d=\sum_{i=1}^{n}q_i d_i
\]

Giá trị dot product càng lớn thường được xếp hạng càng cao khi hệ thống dùng inner product làm tiêu chí. Khác cosine similarity, dot product chịu ảnh hưởng của cả hướng lẫn độ lớn vector. Hai vector cùng hướng nhưng có độ dài khác nhau có thể cho dot product khác nhau.

Nếu cả hai vector đã được chuẩn hóa L2 về độ dài 1, ta có:

\[
q\cdot d=\operatorname{cosine}(q,d)
\]

Khi đó, xếp hạng theo dot product và cosine similarity cho cùng thứ tự. Nếu vector không được chuẩn hóa, không được tự giả định hai cách đo này tương đương.

### 2.3. Euclidean distance (khoảng cách Euclid, L2)

Khoảng cách Euclid đo độ dài đoạn thẳng nối hai điểm trong không gian vector:

\[
\operatorname{L2}(q,d)=
\sqrt{\sum_{i=1}^{n}(q_i-d_i)^2}
\]

Giá trị luôn không âm; bằng 0 khi hai vector giống hệt nhau. Giá trị càng nhỏ thì hai vector càng gần theo hình học Euclid. Metric này nhạy với độ lớn vector và thang đo của từng chiều.

### 2.4. So sánh nhanh

| Thước đo | Đại lượng được tính | Chiều xếp hạng tốt hơn | Điểm cần chú ý |
|---|---|---|---|
| Cosine similarity | Góc giữa hai vector | Cao hơn | Ít phụ thuộc độ lớn vector |
| Cosine distance | Một trừ cosine similarity theo định nghĩa phổ biến | Thấp hơn | Phải kiểm tra hệ thống có dùng đúng phép biến đổi này không |
| Dot product / inner product | Tổng tích các thành phần tương ứng | Cao hơn | Bị ảnh hưởng bởi độ lớn vector |
| Euclidean / L2 distance | Độ dài đoạn thẳng giữa hai vector | Thấp hơn | Nhạy với độ lớn và thang đo |

Một số vector store biểu diễn inner product dưới dạng **negative inner product** để có thể sắp xếp tăng dần như các distance khác. Vì vậy, tên trường `score`, `distance` hoặc toán tử trong truy vấn chưa đủ để xác định chiều tốt hơn; phải đọc định nghĩa của metric.

## 3. Ví dụ số: cùng một cặp vector, nhiều thước đo

Giả sử vector truy vấn và hai vector tài liệu là:

\[
q=(1,0),\quad d_1=(0.8,0.6),\quad d_2=(0,1)
\]

Các vector này chỉ dùng để minh họa phép tính, không đại diện cho embedding của một câu cụ thể.

| Cặp vector | Cosine similarity | Cosine distance | Euclidean distance |
|---|---:|---:|---:|
| \(q,d_1\) | 0.8 | 0.2 | khoảng 0.632 |
| \(q,d_2\) | 0 | 1.0 | khoảng 1.414 |

Với cả ba cách nhìn trong ví dụ, \(d_1\) gần \(q\) hơn \(d_2\). Nhưng giá trị 0.8, 0.2 và 0.632 không thể so sánh trực tiếp với nhau: chúng thuộc các thước đo và thang giá trị khác nhau.

Một ví dụ khác cho thấy vì sao dot product và cosine không đồng nghĩa. Xét \(q=(1,0)\), \(a=(1,0)\) và \(b=(2,0)\):

- Cosine similarity của cả hai cặp \((q,a)\) và \((q,b)\) đều bằng 1 vì chúng cùng hướng.
- Dot product lần lượt là 1 và 2.
- Euclidean distance lần lượt là 0 và 1.

Cosine xem hai vector cùng hướng là tương đồng tối đa, còn dot product và Euclidean vẫn phản ánh sự khác biệt về độ lớn. Do đó, kết quả xếp hạng có thể thay đổi khi đổi metric hoặc cách chuẩn hóa vector.

Với vector đã chuẩn hóa L2, cosine và Euclidean có quan hệ đơn điệu:

\[
\lVert q-d\rVert^2=2-2\operatorname{cosine}(q,d)
\]

Điều này giải thích vì sao hai metric có thể cho cùng thứ tự trong trường hợp vector đơn vị. Quan hệ đó không còn được bảo đảm khi vector chưa chuẩn hóa.

## 4. Vì sao similarity score không phải xác suất đúng?

Một similarity score là kết quả của công thức hình học. Một xác suất là đại lượng có ý nghĩa thống kê: trong những trường hợp tương tự, sự kiện được dự đoán phải xảy ra với tần suất tương ứng nếu mô hình xác suất được hiệu chỉnh tốt.

Ví dụ, hệ thống trả về một đoạn tài liệu có cosine similarity bằng `0.84`. Ta chỉ có thể nói rằng đoạn này đạt điểm tương đồng 0.84 theo metric và cách triển khai đang dùng. Không thể tự suy ra:

- Tài liệu có 84% khả năng đúng.
- Có 84% khả năng tài liệu trả lời đầy đủ câu hỏi.
- Câu trả lời được sinh từ tài liệu có 84% khả năng chính xác.

Điểm similarity không được tạo ra với cam kết xác suất. Các điểm có thể không được hiệu chỉnh, phân bố có thể thay đổi giữa các truy vấn, và điểm còn phụ thuộc mô hình embedding, dữ liệu, cách chia chunk, metric, bộ lọc metadata và vector store.

Cũng cần tách hai câu hỏi khác nhau:

1. **Tài liệu có liên quan đến truy vấn không?** Đây là vấn đề relevance trong bước retrieval.
2. **Nội dung tài liệu có đúng và câu trả lời cuối cùng có chính xác không?** Đây là vấn đề chất lượng nguồn, suy luận và sinh câu trả lời.

Một tài liệu có thể rất gần về mặt ngữ nghĩa nhưng đã lỗi thời, thiếu điều kiện áp dụng hoặc chứa thông tin sai. Một tài liệu có liên quan cũng có thể chỉ trả lời một phần câu hỏi. Retrieval score không thay thế việc kiểm tra nội dung và đánh giá câu trả lời.

## 5. Đọc kết quả truy xuất trong Spring AI

Spring AI cung cấp abstraction `VectorStore` để thực hiện tìm kiếm tương đồng. Ứng dụng có thể gửi truy vấn và giới hạn số kết quả trả về bằng `SearchRequest`:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

public class KnowledgeRetriever {

    private final VectorStore vectorStore;

    public KnowledgeRetriever(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> search(String question) {
        SearchRequest request = SearchRequest.builder()
                .query(question)
                .topK(8)
                .build();

        return vectorStore.similaritySearch(request);
    }
}
```

Trong ví dụ, `topK(8)` yêu cầu lấy tối đa tám kết quả phù hợp nhất theo cách xếp hạng của vector store. Nó không có nghĩa cả tám tài liệu đều liên quan hoặc đúng. Ứng dụng vẫn cần xem nội dung, metadata và chất lượng của các đoạn được truy xuất.

Spring AI và từng triển khai `VectorStore` có thể cung cấp thông tin distance/score theo cách khác nhau. Khi cần hiển thị hoặc ghi log điểm, hãy kiểm tra hợp đồng của phiên bản Spring AI và adapter đang dùng, cũng như tên và ý nghĩa của trường metadata được trả về. Không nên đổi tên một giá trị distance thành `confidence` nếu chưa có bước hiệu chỉnh xác suất.

### 5.1. Phân biệt topK và similarity threshold

`topK` giới hạn số lượng kết quả tối đa. `similarityThreshold` đặt mức sàn để loại những kết quả không đạt điều kiện tương đồng mà abstraction hoặc adapter hỗ trợ. Có thể kết hợp hai tham số sau khi đã hiểu cách adapter tính và chuyển đổi điểm:

```java
SearchRequest request = SearchRequest.builder()
        .query(question)
        .topK(8)
        .similarityThreshold(0.72)
        .build();

List<Document> documents = vectorStore.similaritySearch(request);
```

Giá trị `0.72` ở đây chỉ là ví dụ cú pháp, không phải ngưỡng khuyến nghị cho mọi dự án. Trước khi cấu hình, cần xác nhận adapter diễn giải threshold theo similarity score nào và metric nào. Không áp dụng nguyên một con số cho các vector store hoặc embedding model khác nhau.

Nếu threshold quá thấp, kết quả yếu có thể lọt vào context và làm tăng nhiễu. Nếu threshold quá cao, hệ thống có thể bỏ sót tài liệu hữu ích hoặc không trả về kết quả nào. Cách chọn ngưỡng cần dựa trên tập truy vấn đã gắn nhãn, không dựa trên cảm giác rằng một con số trông có vẻ cao.

## 6. Lưu ý khi dùng PGvector

PGvector cung cấp các toán tử khác nhau cho những phép đo vector phổ biến. Với một cột embedding kiểu `vector`, các toán tử thường gặp gồm:

| Toán tử | Ý nghĩa | Sắp xếp tăng dần có nghĩa là |
|---|---|---|
| `<=>` | Cosine distance | Vector gần hơn theo cosine |
| `<->` | Euclidean / L2 distance | Vector gần hơn theo L2 |
| `<#>` | Negative inner product | Inner product lớn hơn |

Ví dụ truy vấn minh họa với cosine distance:

```sql
SELECT
    id,
    content,
    embedding <=> :query_vector AS cosine_distance
FROM document_chunks
ORDER BY embedding <=> :query_vector ASC
LIMIT 8;
```

Tên bảng, tên cột và cú pháp bind vector cần điều chỉnh theo schema và driver của ứng dụng. Điểm quan trọng là `<=>` trả về **distance**: giá trị nhỏ hơn được xếp trước. Nếu ứng dụng hiển thị `1 - cosine_distance` như một cosine similarity theo định nghĩa tương ứng, cần đặt tên trường rõ ràng để tránh nhầm chiều.

Với truy vấn dùng `<#>`, kết quả là negative inner product. Sắp xếp tăng dần sẽ ưu tiên inner product lớn hơn vì số âm có độ lớn lớn hơn sẽ nhỏ hơn về mặt số học. Đừng diễn giải trực tiếp giá trị âm đó như cosine similarity.

Khi tạo index HNSW hoặc IVFFlat, operator class của index phải khớp với phép đo dùng trong truy vấn. Ví dụ, cosine dùng `vector_cosine_ops`, L2 dùng `vector_l2_ops`, và inner product dùng `vector_ip_ops`. Chọn metric trong truy vấn nhưng tạo index cho metric khác có thể khiến hệ thống không dùng index như mong đợi hoặc có hành vi tìm kiếm không phù hợp với mục tiêu thiết kế.

## 7. Chọn metric và threshold bằng dữ liệu đánh giá

Không có một threshold cố định dùng tốt cho mọi dự án. Một quy trình thực tế nên bắt đầu bằng tập truy vấn đại diện cho cách người dùng thật sự tìm kiếm.

### Bước 1: Cố định điều kiện thử nghiệm

Ghi lại embedding model và phiên bản, kích thước vector, cách chuẩn hóa, chiến lược chunking, metric, cấu hình vector store và bộ lọc metadata. Đảm bảo vector của truy vấn và vector tài liệu được tạo theo cấu hình tương thích. Nếu thay model hoặc cách tiền xử lý, cần đánh giá lại.

### Bước 2: Tạo tập truy vấn có nhãn

Với mỗi truy vấn, xác định tài liệu nào liên quan, liên quan một phần hoặc không liên quan. Nhãn cần dựa trên tiêu chí nghiệp vụ rõ ràng. Nên có truy vấn ngắn, truy vấn dài, từ đồng nghĩa, cách diễn đạt khác nhau, truy vấn nhiều ý và trường hợp không có tài liệu phù hợp.

### Bước 3: Đo chất lượng xếp hạng

Một số chỉ số hữu ích:

- **Precision@K:** tỷ lệ tài liệu liên quan trong K kết quả đầu tiên.
- **Recall@K:** tỷ lệ tài liệu liên quan được tìm thấy trong K kết quả đầu tiên so với toàn bộ tài liệu liên quan đã biết.
- **MRR (Mean Reciprocal Rank):** đánh giá vị trí xuất hiện của kết quả liên quan đầu tiên.
- **nDCG@K:** đánh giá chất lượng thứ tự xếp hạng, có thể tính đến nhiều mức độ liên quan.

Các chỉ số này đánh giá retrieval và ranking. Chúng không tự chứng minh câu trả lời do mô hình sinh ra là đúng. Nếu mục tiêu là chất lượng RAG đầu cuối, cần thêm đánh giá tính đầy đủ, tính đúng đắn, khả năng dẫn chứng và mức độ bám sát nguồn.

### Bước 4: Chọn threshold theo chi phí sai sót

Thử nhiều threshold trên tập validation và quan sát precision, recall cùng tỷ lệ truy vấn không có kết quả. Nếu hệ thống ưu tiên tránh đưa tài liệu không liên quan vào context, có thể chấp nhận recall thấp hơn để tăng precision. Nếu bỏ sót tài liệu gây hậu quả lớn, cần chú trọng recall và thiết kế bước reranking hoặc xác minh tiếp theo.

Giữ riêng một tập test chưa dùng để chọn threshold nhằm kiểm tra khả năng tổng quát hóa. Không chọn ngưỡng trên chính các truy vấn dùng để báo cáo kết quả cuối cùng.

### Bước 5: Chỉ hiệu chỉnh xác suất khi thực sự cần

Nếu sản phẩm cần hiển thị xác suất tài liệu liên quan, cần thu thập ví dụ có nhãn và học một mô hình hiệu chỉnh từ score cùng các đặc trưng phù hợp. Có thể khảo sát logistic/Platt scaling hoặc isotonic regression, sau đó đánh giá trên dữ liệu độc lập bằng reliability diagram và Brier score.

Ngay cả khi đã hiệu chỉnh xác suất tài liệu liên quan, đó vẫn là xác suất cho sự kiện đã định nghĩa và tập dữ liệu đã đánh giá. Nó không tự trở thành xác suất câu trả lời cuối cùng đúng. Khi phân bố truy vấn, kho tài liệu, embedding model hoặc pipeline thay đổi đáng kể, cần kiểm tra lại calibration.

## 8. Những lỗi diễn giải thường gặp

| Cách hiểu sai | Cách hiểu chính xác |
|---|---|
| Score `0.9` nghĩa là đúng 90%. | Đây là điểm theo metric; muốn diễn giải thành xác suất phải hiệu chỉnh bằng dữ liệu có nhãn. |
| Distance càng lớn càng tốt. | Với distance thông dụng như cosine distance hoặc L2, giá trị thấp hơn biểu thị gần hơn. |
| Cosine, dot product và L2 luôn cho cùng thứ tự. | Chỉ trong một số điều kiện, chẳng hạn vector đã chuẩn hóa, thứ tự mới có thể tương đương. |
| `topK(5)` nghĩa là có năm kết quả tốt. | Nó chỉ giới hạn tối đa năm kết quả được trả về. |
| Tăng threshold luôn làm kết quả tốt hơn. | Threshold cao có thể tăng precision nhưng cũng làm giảm recall và khiến truy vấn không có kết quả. |
| Tài liệu gần truy vấn nhất chắc chắn trả lời được câu hỏi. | Gần về embedding không bảo đảm tài liệu đầy đủ, mới nhất hoặc đúng sự thật. |

Khi truy xuất kém, nên kiểm tra lần lượt tính tương thích của embedding model, chất lượng chunk, metadata filter, metric, operator/index class, `topK` và threshold. Thay đổi threshold không thể sửa được một embedding không biểu diễn tốt nội dung hoặc một kho tài liệu thiếu nguồn cần thiết.

## 9. Gợi ý áp dụng trong một hệ thống Spring AI

Giả sử người dùng hỏi: “Làm thế nào thu hồi quyền truy cập khi nhân viên nghỉ việc?”. Vector store trả về ba đoạn với điểm tương đồng lần lượt là `0.86`, `0.79` và `0.74` theo cách hiển thị của adapter. Có thể dùng điểm để xếp hạng và chọn ứng viên cho bước xử lý tiếp theo, nhưng cần đọc nội dung:

1. Đoạn thứ nhất có thể mô tả quy trình vô hiệu hóa tài khoản và thu hồi session.
2. Đoạn thứ hai có thể là checklist offboarding, có thông tin liên quan nhưng không nêu chi tiết kỹ thuật.
3. Đoạn thứ ba có thể chỉ nói về chính sách mật khẩu, có từ ngữ liên quan nhưng không trả lời trực tiếp câu hỏi.

Không thể kết luận đoạn đầu có “86% độ chính xác” hoặc cả ba đoạn đều đủ điều kiện đưa vào prompt. Ứng dụng cần xem nội dung, nguồn, thời điểm cập nhật và metadata như bộ phận, hệ thống hay phạm vi hiệu lực. Nếu cần, có thể dùng reranker hoặc bước đánh giá mức độ liên quan chi tiết hơn trước khi tạo câu trả lời.

Trong vận hành, nên ghi log đủ thông tin để tái hiện một lần truy xuất: model embedding và phiên bản, metric, threshold, topK, filter, định danh chunk và score/distance gốc. Tránh chỉ lưu một trường chung tên `confidence`; tên trường nên thể hiện đúng đại lượng, chẳng hạn `cosineDistance` hoặc `similarityScore`.

## 10. Ghi nhớ

- **Distance** đo độ tách biệt; với các distance thông dụng, thấp hơn nghĩa là gần hơn.
- **Similarity** đo mức tương đồng; với các similarity thông dụng, cao hơn nghĩa là giống nhau hơn.
- **Probability** mô tả khả năng của một sự kiện và cần được xây dựng, kiểm chứng, hiệu chỉnh bằng dữ liệu phù hợp.
- Cosine, dot product và Euclidean phản ánh các khía cạnh hình học khác nhau; metric phải phù hợp với embedding model và cấu hình vector store.
- Trong Spring AI, `topK` và `similarityThreshold` điều khiển việc chọn ứng viên. Chúng không chứng minh tài liệu hoặc câu trả lời là đúng.
- Đánh giá retrieval bằng tập truy vấn có nhãn và các chỉ số ranking; đánh giá độ đúng của câu trả lời ở một bước riêng.

Khi hiểu rõ ý nghĩa của từng con số, ta có thể dùng embedding và `VectorStore` để xếp hạng tài liệu một cách có kiểm soát, đồng thời thiết kế các bước xác minh phù hợp trước khi đưa nội dung vào câu trả lời của ứng dụng.
