# Độ tương đồng cosine, tích vô hướng và khoảng cách Euclidean

Trong hệ thống tìm kiếm ngữ nghĩa, mỗi câu hỏi và mỗi đoạn tài liệu được biểu diễn thành một vector embedding. VectorStore dùng một phép đo để xếp hạng các vector tài liệu theo mức độ gần với vector truy vấn. Vì vậy, chọn cosine similarity, dot product hay Euclidean distance có thể làm thay đổi thứ tự kết quả, ngay cả khi dữ liệu embedding không đổi.

Bài học này giải thích ba phép đo, cách chúng liên hệ với nhau và cách đọc kết quả khi sử dụng Spring AI cùng một vector store như PostgreSQL với pgvector.

## 1. Vector embedding và bài toán so sánh

Giả sử mô hình embedding biến câu hỏi thành vector truy vấn \(q\), đồng thời biến mỗi đoạn tài liệu thành vector \(d\). Hai vector phải thuộc cùng không gian embedding, có cùng số chiều và được tạo bởi mô hình cùng cấu hình tương thích.

Ví dụ minh họa trong không gian hai chiều:

- \(q = [1, 1]\): vector của câu hỏi.
- \(d_1 = [2, 2]\): vector của tài liệu thứ nhất.
- \(d_2 = [10, 0]\): vector của tài liệu thứ hai.

Ta cần xác định tài liệu nào gần với truy vấn hơn. Cụm từ “gần hơn” có thể được định nghĩa theo hướng của vector, độ lớn của vector hoặc khoảng cách hình học. Ba phép đo dưới đây thể hiện những cách nhìn khác nhau đó.

## 2. Tích vô hướng (dot product)

Tích vô hướng của hai vector là tổng tích các phần tử tương ứng:

\[
q \cdot d = \sum_{i=1}^{n} q_i d_i
\]

Với hai vector hai chiều:

\[
q \cdot d = q_1d_1 + q_2d_2
\]

Áp dụng vào ví dụ:

\[
q \cdot d_1 = 1 \times 2 + 1 \times 2 = 4
\]

\[
q \cdot d_2 = 1 \times 10 + 1 \times 0 = 10
\]

Theo dot product, \(d_2\) có điểm cao hơn \(d_1\).

### Ý nghĩa hình học

Tích vô hướng liên hệ với góc giữa hai vector và độ lớn của chúng:

\[
q \cdot d = \|q\| \|d\| \cos(\theta)
\]

Trong đó:

- \(\|q\|\) và \(\|d\|\) là độ dài (norm) của hai vector.
- \(\theta\) là góc giữa hai vector.
- \(\cos(\theta)\) biểu thị mức độ cùng hướng.

Khi hai vector cùng hướng, tích vô hướng có xu hướng lớn nếu độ dài của chúng lớn. Khi hai vector vuông góc, tích vô hướng bằng 0. Khi chúng ngược hướng, tích vô hướng âm.

### Điểm mạnh và giới hạn

Dot product tính toán đơn giản và phù hợp khi mô hình embedding được huấn luyện để dùng inner product làm tiêu chí so sánh. Nó cũng giữ lại thông tin về độ lớn vector.

Độ lớn có thể là tín hiệu có ích nếu mô hình được thiết kế để mã hóa mức độ liên quan vào norm. Tuy nhiên, nếu độ lớn chỉ thay đổi do đặc tính của dữ liệu hoặc mô hình, dot product có thể ưu tiên một vector dài hơn dù hướng của nó kém phù hợp hơn.

Vì vậy, không nên chọn dot product chỉ vì điểm số của nó lớn hơn. Giá trị dot product không có một thang điểm cố định chung cho mọi mô hình.

## 3. Độ tương đồng cosine (cosine similarity)

Cosine similarity đo mức độ cùng hướng của hai vector bằng cách chia tích vô hướng cho tích độ dài của chúng:

\[
\operatorname{cosine}(q,d)
=
\frac{q \cdot d}{\|q\|\|d\|}
=
\frac{\sum_{i=1}^{n}q_id_i}
{\sqrt{\sum_{i=1}^{n}q_i^2}\sqrt{\sum_{i=1}^{n}d_i^2}}
\]

Phép chia này loại bỏ ảnh hưởng trực tiếp của độ lớn vector. Hai vector cùng hướng sẽ có cosine similarity bằng 1 dù độ dài khác nhau.

Công thức không xác định nếu một trong hai vector có norm bằng 0 vì mẫu số bằng 0. Pipeline embedding cần phát hiện vector rỗng hoặc vector zero trước khi tính cosine similarity hay ghi chúng vào chỉ mục tìm kiếm.

Với ví dụ trên:

\[
\|q\| = \sqrt{1^2 + 1^2} = \sqrt{2}
\]

\[
\|d_1\| = \sqrt{2^2 + 2^2} = \sqrt{8}
\]

\[
\operatorname{cosine}(q,d_1)
= \frac{4}{\sqrt{2}\sqrt{8}} = 1
\]

Với vector thứ hai:

\[
\|d_2\| = \sqrt{10^2 + 0^2} = 10
\]

\[
\operatorname{cosine}(q,d_2)
= \frac{10}{\sqrt{2}\times 10}
= \frac{1}{\sqrt{2}}
\approx 0.7071
\]

Theo cosine similarity, \(d_1\) phù hợp hơn vì nó cùng hướng với truy vấn. Kết quả khác với dot product: dot product xếp \(d_2\) trước do vector này có độ lớn lớn hơn.

### Diễn giải giá trị cosine

Về mặt toán học, cosine similarity nằm trong khoảng \([-1, 1]\):

| Giá trị | Ý nghĩa hình học |
|---:|---|
| Gần 1 | Hai vector gần cùng hướng |
| Gần 0 | Hai vector gần vuông góc |
| Gần -1 | Hai vector gần ngược hướng |

Trong thực tế, phân bố điểm của embedding phụ thuộc vào mô hình, dữ liệu và cách huấn luyện. Không nên mặc định rằng một ngưỡng cố định, chẳng hạn 0.8, luôn mang cùng ý nghĩa giữa các mô hình hoặc các bộ dữ liệu.

### Cosine distance

Một số hệ thống lưu trữ sử dụng cosine distance thay vì cosine similarity:

\[
\operatorname{cosineDistance}(q,d)
= 1 - \operatorname{cosine}(q,d)
\]

Cosine similarity càng cao thì cosine distance càng thấp. Với hai vector cùng hướng, cosine distance bằng 0. Khi đọc kết quả từ vector store, cần xác định API đang trả về similarity hay distance để tránh đảo ngược thứ tự hoặc áp dụng sai ngưỡng.

## 4. Khoảng cách Euclidean (L2 distance)

Euclidean distance đo khoảng cách đường thẳng giữa hai điểm trong không gian vector:

\[
d_{L2}(q,d)
= \sqrt{\sum_{i=1}^{n}(q_i-d_i)^2}
\]

Với ví dụ:

\[
d_{L2}(q,d_1)
= \sqrt{(1-2)^2+(1-2)^2}
= \sqrt{2}
\approx 1.4142
\]

\[
d_{L2}(q,d_2)
= \sqrt{(1-10)^2+(1-0)^2}
= \sqrt{82}
\approx 9.0554
\]

Theo Euclidean distance, \(d_1\) gần truy vấn hơn vì khoảng cách nhỏ hơn.

### Đặc điểm

Euclidean distance phản ánh cả hướng và độ lớn của vector. Nếu hai vector cùng hướng nhưng có độ dài khác nhau, khoảng cách giữa chúng vẫn có thể lớn.

Ví dụ \(q=[1,1]\) và \(d_1=[2,2]\) cùng hướng, nhưng khoảng cách Euclidean vẫn là \(\sqrt{2}\), không phải 0. Điều này khác với cosine distance, vốn bằng 0 cho hai vector cùng hướng.

Euclidean distance phù hợp khi hình học khoảng cách trong không gian embedding có ý nghĩa đối với mục tiêu của mô hình. Cần kiểm tra cách mô hình được huấn luyện và metric mà vector store hỗ trợ trước khi dùng nó làm tiêu chí truy xuất.

## 5. So sánh ba phép đo

| Tiêu chí | Dot product | Cosine similarity | Euclidean distance |
|---|---|---|---|
| Đại lượng chính | Tích vô hướng | Cosine của góc giữa hai vector | Khoảng cách đường thẳng |
| Ảnh hưởng của norm | Có | Được chuẩn hóa | Có |
| Hướng vector | Có ảnh hưởng | Là trọng tâm | Có ảnh hưởng |
| Chiều xếp hạng tốt hơn | Điểm lớn hơn | Điểm lớn hơn | Khoảng cách nhỏ hơn |
| Thang giá trị | Không bị chặn chung | Từ -1 đến 1 | Từ 0 trở lên |
| Phù hợp khi | Mô hình tối ưu cho inner product hoặc norm có ý nghĩa | Quan tâm chủ yếu đến hướng/ngữ nghĩa | Khoảng cách hình học và norm có ý nghĩa |

### Quan hệ khi vector đã chuẩn hóa

Một vector chuẩn hóa L2 có độ dài bằng 1:

\[
\hat{q} = \frac{q}{\|q\|}, \qquad
\hat{d} = \frac{d}{\|d\|}
\]

Khi cả hai vector đều đã chuẩn hóa:

\[
\hat{q}\cdot\hat{d}
= \operatorname{cosine}(q,d)
\]

Đồng thời:

\[
\|\hat{q}-\hat{d}\|^2
= \|\hat{q}\|^2+\|\hat{d}\|^2-2(\hat{q}\cdot\hat{d})
= 2-2\operatorname{cosine}(q,d)
\]

Do đó:

\[
\|\hat{q}-\hat{d}\|
= \sqrt{2-2\operatorname{cosine}(q,d)}
\]

Với các vector đều được chuẩn hóa, xếp hạng theo dot product giảm dần, cosine similarity giảm dần và Euclidean distance tăng dần sẽ cho cùng thứ tự. Quan hệ này không còn bảo đảm nếu vector chưa được chuẩn hóa.

Chuẩn hóa vector là một quyết định trong pipeline embedding. Không nên tự chuẩn hóa truy vấn trong khi vector tài liệu đã lưu được tạo theo cách khác.

## 6. Chọn metric cho tìm kiếm ngữ nghĩa

Không có metric tốt nhất cho mọi bài toán. Hãy bắt đầu từ đặc tính của mô hình embedding và yêu cầu truy xuất.

- **Chọn cosine similarity** khi muốn so sánh hướng của embedding và không muốn độ lớn vector chi phối kết quả. Đây là lựa chọn phổ biến cho tìm kiếm ngữ nghĩa, nhưng vẫn cần kiểm chứng với mô hình đang sử dụng.
- **Chọn dot product** khi tài liệu của mô hình cho biết inner product là metric phù hợp, hoặc khi norm mang thông tin mà mô hình chủ đích mã hóa.
- **Chọn Euclidean distance** khi khoảng cách hình học trong không gian embedding là tiêu chí được mô hình hoặc bài toán hỗ trợ.
- **Nếu embedding được chuẩn hóa L2**, ba phép đo có thể tạo ra cùng thứ tự xếp hạng như đã chứng minh ở trên. Tuy nhiên, cách lưu điểm, ngưỡng lọc và cách triển khai chỉ mục vẫn có thể khác nhau.

Khi đánh giá, hãy dùng một tập truy vấn đại diện và các tài liệu đã gán mức độ liên quan. So sánh kết quả top-k bằng các chỉ số như Recall@k, MRR hoặc nDCG, đồng thời kiểm tra những trường hợp truy xuất sai. Điểm similarity cao tự nó không chứng minh rằng tài liệu thực sự trả lời được câu hỏi.

## 7. Áp dụng trong Spring AI và VectorStore

Spring AI cung cấp EmbeddingModel để chuyển văn bản thành embedding và VectorStore để thêm, lưu trữ, tìm kiếm các tài liệu theo vector. Luồng xử lý thường có dạng:

~~~mermaid
flowchart TD
    A["Tài liệu nguồn"] --> B["Chia tài liệu thành chunk"]
    B --> C["EmbeddingModel tạo vector"]
    C --> D["VectorStore lưu vector và metadata"]
    E["Câu hỏi người dùng"] --> F["EmbeddingModel tạo vector truy vấn"]
    F --> G["VectorStore so sánh theo metric đã cấu hình"]
    D --> G
    G --> H["Xếp hạng và lấy top-k"]
    H --> I["Các đoạn liên quan cho RAG"]
~~~

Metric được sử dụng phụ thuộc vào vector store và cấu hình của nó. Spring AI cung cấp lớp trừu tượng tìm kiếm, nhưng không làm cho mọi backend có cùng cách tính điểm hoặc cùng quy ước khoảng cách. Khi đổi backend, cần kiểm tra lại metric, cách xếp hạng và ý nghĩa của điểm trả về.

### Ví dụ truy vấn qua VectorStore

Đoạn mã sau minh họa cách yêu cầu Spring AI lấy tối đa năm tài liệu tương tự câu hỏi:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

public class SemanticSearchService {

    private final VectorStore vectorStore;

    public SemanticSearchService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> search(String question) {
        SearchRequest request = SearchRequest.builder()
                .query(question)
                .topK(5)
                .similarityThreshold(0.70)
                .build();

        return vectorStore.similaritySearch(request);
    }
}
~~~

Trong ví dụ, `topK(5)` giới hạn số tài liệu được lấy. `similarityThreshold(0.70)` minh họa việc đặt ngưỡng lọc theo quy ước similarity của adapter đang dùng. Cần xác nhận cách backend chuyển metric thành điểm similarity, miền giá trị và cách áp dụng ngưỡng trước khi chọn con số cho môi trường thật. Không lấy một ngưỡng từ backend này rồi áp dụng nguyên trạng cho backend khác.

Kết quả tìm kiếm chỉ là các ứng viên gần vector truy vấn. Ứng dụng RAG vẫn cần kiểm tra nội dung, metadata, quyền truy cập và khả năng trả lời câu hỏi của từng đoạn tài liệu.

### Ví dụ với PostgreSQL và pgvector

pgvector cung cấp các toán tử khoảng cách phổ biến sau:

| Toán tử | Phép đo | Cách sắp xếp để lấy kết quả gần nhất |
|---|---|---|
| `<->` | Euclidean distance (L2) | Tăng dần |
| `<#>` | Negative inner product | Tăng dần |
| `<=>` | Cosine distance | Tăng dần |

`<#>` trả về giá trị âm của inner product để có thể sắp xếp tăng dần. Nếu cần hiển thị dot product thông thường, có thể đổi dấu kết quả.

Ví dụ truy xuất theo cosine distance:

~~~sql
SELECT
    id,
    content,
    1 - (embedding <=> CAST(:query_embedding AS vector)) AS cosine_similarity
FROM document_chunks
ORDER BY embedding <=> CAST(:query_embedding AS vector)
LIMIT 5;
~~~

Ví dụ truy xuất theo Euclidean distance:

~~~sql
SELECT
    id,
    content,
    embedding <-> CAST(:query_embedding AS vector) AS l2_distance
FROM document_chunks
ORDER BY embedding <-> CAST(:query_embedding AS vector)
LIMIT 5;
~~~

Ví dụ truy xuất theo dot product:

~~~sql
SELECT
    id,
    content,
    -(embedding <#> CAST(:query_embedding AS vector)) AS dot_product
FROM document_chunks
ORDER BY embedding <#> CAST(:query_embedding AS vector)
LIMIT 5;
~~~

Các ví dụ giả định `:query_embedding` được bind theo định dạng vector mà pgvector chấp nhận và có cùng số chiều với cột `embedding`. Khi dùng chỉ mục ANN như HNSW hoặc IVFFlat, operator class của chỉ mục phải phù hợp với toán tử truy vấn. Nếu metric truy vấn và operator class không khớp, PostgreSQL có thể không sử dụng chỉ mục dự kiến hoặc kế hoạch truy vấn không đạt hiệu năng mong muốn.

Trong ứng dụng Spring AI, cấu hình metric thường nằm ở cấu hình cụ thể của vector store. Hãy kiểm tra cấu hình của phiên bản Spring AI và adapter đang triển khai thay vì giả định rằng tên phương thức `similaritySearch` đồng nghĩa mọi backend đều dùng cosine similarity.

## 8. Những lỗi thường gặp

**So sánh nhầm similarity với distance.** Similarity thường được xếp hạng giảm dần, còn distance được xếp hạng tăng dần. Với cosine, cosine distance thường được tính bằng \(1-\text{cosine similarity}\). Đọc nhầm chiều xếp hạng có thể khiến ứng dụng lấy các kết quả kém liên quan nhất.

**Cho rằng điểm số giữa các mô hình có thể so sánh trực tiếp.** Hai mô hình embedding có thể tạo ra phân bố điểm rất khác nhau. Điểm 0.8 ở mô hình này không nhất thiết tương đương 0.8 ở mô hình khác.

**Dùng dot product khi norm không có ý nghĩa.** Vector có norm lớn có thể đạt dot product cao dù hướng không phù hợp bằng vector khác. Hãy kiểm tra cách mô hình huấn luyện embedding và quy ước chuẩn hóa.

**Chuẩn hóa không nhất quán.** Nếu vector tài liệu được chuẩn hóa nhưng vector truy vấn không được chuẩn hóa, các quan hệ giữa cosine, dot product và Euclidean distance ở phần trên không còn áp dụng như mong đợi.

**So sánh vector không cùng không gian.** Vector khác số chiều hoặc được sinh bởi các mô hình embedding không tương thích không thể đem ra so sánh trực tiếp một cách có ý nghĩa. Khi thay mô hình, cần có kế hoạch tạo lại embedding và cập nhật dữ liệu đã lưu.

**Đặt similarity threshold theo cảm tính.** Ngưỡng quá thấp có thể đưa nhiều đoạn nhiễu vào context; ngưỡng quá cao có thể loại bỏ tài liệu hữu ích. Hãy hiệu chỉnh trên tập truy vấn thực tế và kiểm tra cả chất lượng lẫn tỷ lệ truy xuất thất bại.

**Bỏ qua metadata và quyền truy cập.** Độ gần vector không thay thế bộ lọc tenant, trạng thái tài liệu, phân quyền hoặc phạm vi dữ liệu. Bộ lọc metadata cần được áp dụng đúng trước khi đưa nội dung vào bước tạo câu trả lời.

## 9. Quy trình kiểm chứng metric

Khi xây dựng một tính năng tìm kiếm với Spring AI, có thể kiểm chứng theo quy trình sau:

1. Chọn một tập câu hỏi đại diện cho nhu cầu tìm kiếm thực tế.
2. Chuẩn bị các chunk tài liệu và đánh dấu chunk nào liên quan đến từng câu hỏi.
3. Tạo embedding bằng cùng một EmbeddingModel và cùng cấu hình cho cả tài liệu lẫn truy vấn.
4. Chạy truy xuất với cosine, dot product hoặc Euclidean distance nếu backend hỗ trợ.
5. Ghi lại top-k, điểm số, thứ tự kết quả và thời gian truy vấn.
6. Đo Recall@k, MRR hoặc nDCG; kiểm tra thủ công các truy vấn có kết quả sai.
7. Chọn metric và ngưỡng phù hợp, sau đó kiểm tra lại hiệu năng chỉ mục trên dữ liệu có quy mô gần với môi trường vận hành.

Nên lưu cùng kết quả thử nghiệm các thông tin về tên và phiên bản mô hình embedding, số chiều, cách chuẩn hóa, metric, cấu hình chỉ mục và ngưỡng lọc. Những thông tin này giúp giải thích vì sao kết quả thay đổi khi nâng cấp mô hình hoặc chuyển vector store.

## 10. Tự kiểm tra

Với truy vấn \(q=[1,1]\), xét hai vector tài liệu \(d_1=[2,2]\) và \(d_2=[10,0]\):

- Dot product lần lượt là 4 và 10, vì vậy dot product xếp \(d_2\) cao hơn.
- Cosine similarity lần lượt là 1 và xấp xỉ 0.7071, vì vậy cosine xếp \(d_1\) cao hơn.
- Euclidean distance lần lượt xấp xỉ 1.4142 và 9.0554, vì vậy Euclidean xếp \(d_1\) gần hơn.

Sự khác biệt xuất hiện vì dot product tính cả độ lớn vector, trong khi cosine tập trung vào hướng. Euclidean đo khoảng cách hình học nên cũng chịu ảnh hưởng của độ lớn.

Khi dùng Spring AI, hãy xác định metric của vector store, hiểu chiều xếp hạng và quy ước điểm trả về, rồi đánh giá bằng dữ liệu truy vấn thực tế. Đây là cơ sở để cấu hình truy xuất ổn định trước khi đưa các chunk tìm được vào pipeline RAG.
