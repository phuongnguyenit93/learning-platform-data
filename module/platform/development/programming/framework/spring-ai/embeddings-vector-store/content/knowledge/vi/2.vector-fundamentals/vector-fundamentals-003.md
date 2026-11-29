# Chuẩn hóa vector và quan hệ giữa độ dài vector với phép đo

Trong hệ thống tìm kiếm ngữ nghĩa, mô hình embedding chuyển văn bản thành một vector số. `EmbeddingModel` của Spring AI tạo vector từ câu hỏi hoặc từng đoạn tài liệu; `VectorStore` lưu các vector đó cùng nội dung và metadata để tìm những đoạn gần với câu hỏi nhất. Kết quả tìm kiếm phụ thuộc vào cách so sánh vector. Vì vậy, cần hiểu độ dài vector ảnh hưởng thế nào đến từng phép đo và khi nào nên chuẩn hóa vector.

Chuẩn hóa thường có nghĩa là đưa vector về độ dài bằng 1 mà vẫn giữ nguyên hướng. Việc này giúp tích vô hướng và khoảng cách Euclidean biểu diễn cùng thứ tự tương đồng với cosine similarity. Tuy nhiên, chuẩn hóa chỉ phù hợp khi nó nhất quán với cách mô hình embedding được huấn luyện và metric mà kho vector sử dụng.

Sau bài học, bạn có thể:

- Tính độ dài L2 của một vector và chuẩn hóa vector về độ dài đơn vị.
- Phân biệt cosine similarity, dot product và Euclidean distance.
- Giải thích vì sao độ lớn ảnh hưởng đến dot product và Euclidean distance, nhưng không ảnh hưởng đến cosine similarity.
- Chọn cách chuẩn hóa và metric phù hợp khi tích hợp `EmbeddingModel` với `VectorStore`, bao gồm kho dùng PostgreSQL và pgvector.

## 1. Vector có cả hướng và độ lớn

Một vector embedding có thể hình dung như một mũi tên trong không gian nhiều chiều. Hai đặc tính cơ bản của nó là:

- **Hướng** mô tả vị trí tương đối của vector trong không gian. Với embedding, hướng thường là thành phần quan trọng để biểu diễn quan hệ ngữ nghĩa.
- **Độ lớn** (magnitude hay norm) cho biết vector dài bao nhiêu. Độ lớn có thể thay đổi giữa các đầu vào và giữa các mô hình.

Ví dụ, hai vector `a = [3, 4]` và `b = [30, 40]` cùng hướng vì `b = 10 × a`. Độ dài của `a` là 5, còn độ dài của `b` là 50. Nếu phép đo quan tâm đến hướng, hai vector này phải được xem là giống nhau. Nếu phép đo tính cả độ lớn, chúng sẽ cho kết quả khác nhau.

Trong thực tế, embedding thường có hàng trăm hoặc hàng nghìn chiều. Ta không thể vẽ trực tiếp các chiều đó, nhưng các phép tính về độ dài, góc và khoảng cách vẫn áp dụng như trong ví dụ hai chiều.

## 2. Tính độ dài vector

Độ dài Euclidean, còn gọi là chuẩn L2, của vector `x` có `n` thành phần được tính bằng:

`||x||₂ = sqrt(x₁² + x₂² + ... + xₙ²)`

Với `x = [3, 4]`:

`||x||₂ = sqrt(3² + 4²) = sqrt(25) = 5`

Độ dài luôn không âm. Vector có tất cả thành phần bằng 0 là **vector không**, có độ dài bằng 0. Vector không không có hướng xác định và không thể chuẩn hóa bằng cách chia cho độ dài của nó.

Chuẩn L2 là cách chuẩn hóa phổ biến khi làm việc với cosine similarity và các metric vector thông dụng. Ngoài L2 còn có chuẩn L1, được tính bằng tổng trị tuyệt đối các thành phần (`||x||₁ = |x₁| + ... + |xₙ|`). Chuẩn L1 và L2 tạo ra những vector đã chuẩn hóa khác nhau; không nên gọi chung chúng là một phép biến đổi.

## 3. Chuẩn hóa L2 đưa vector về độ dài đơn vị

Chuẩn hóa L2 chia từng thành phần của vector cho độ dài L2 của chính vector đó:

`x̂ = x / ||x||₂`

Ký hiệu `x̂` là vector sau chuẩn hóa. Nếu `x` khác vector không thì `||x̂||₂ = 1`. Phép chia cùng một hệ số dương cho mọi thành phần giữ nguyên hướng, nhưng thay đổi độ lớn.

Ví dụ với `x = [3, 4]`, độ dài bằng 5 nên vector sau chuẩn hóa là:

`x̂ = [3/5, 4/5] = [0.6, 0.8]`

Độ dài mới là `sqrt(0.6² + 0.8²) = 1`. Vector `[30, 40]` cũng được chuẩn hóa thành `[0.6, 0.8]`. Như vậy, hai vector chỉ khác nhau về hệ số tỷ lệ sẽ trở thành cùng một vector sau chuẩn hóa L2.

Một hàm Java đơn giản có thể dùng để tính phép biến đổi này:

```java
public final class VectorMath {

    private VectorMath() {
    }

    public static float[] l2Normalize(float[] vector) {
        if (vector == null || vector.length == 0) {
            throw new IllegalArgumentException("Vector must not be null or empty");
        }

        double sumSquares = 0.0;
        for (float value : vector) {
            if (!Float.isFinite(value)) {
                throw new IllegalArgumentException("Vector contains a non-finite value");
            }
            sumSquares += (double) value * value;
        }

        double norm = Math.sqrt(sumSquares);
        if (norm == 0.0) {
            throw new IllegalArgumentException("Zero vector cannot be normalized");
        }

        float[] normalized = new float[vector.length];
        for (int i = 0; i < vector.length; i++) {
            normalized[i] = (float) (vector[i] / norm);
        }
        return normalized;
    }
}
```

Hàm dùng `double` để cộng bình phương nhằm giảm sai số và nguy cơ tràn số trong bước tính norm, sau đó trả về mảng `float` phù hợp với kiểu vector thường dùng trong pipeline embedding. Hàm kiểm tra vector rỗng, giá trị `NaN`, vô cực và vector không trước khi chia.

Không cần chuẩn hóa lặp lại một vector đã có độ dài đơn vị, dù một lần chuẩn hóa bổ sung thường chỉ tạo ra sai khác rất nhỏ do độ chính xác số thực. Nếu mô hình đã cam kết trả về embedding chuẩn hóa, hãy xác minh hành vi đó từ tài liệu hoặc bằng phép đo trên dữ liệu thực tế.

## 4. Độ lớn ảnh hưởng đến từng phép đo như thế nào?

Ba phép đo thường gặp là cosine similarity, dot product và Euclidean distance. Chúng đều dùng các thành phần của vector, nhưng nhấn mạnh những đặc tính khác nhau.

### Cosine similarity: so sánh góc giữa hai vector

Với hai vector khác vector không `a` và `b`:

`cos(a, b) = (a · b) / (||a||₂ × ||b||₂)`

Trong đó `a · b` là dot product. Cosine similarity đo cosine của góc giữa hai vector. Nó không đổi nếu nhân một trong hai vector với một hệ số dương, vì hệ số đó xuất hiện cả ở tử số và mẫu số rồi triệt tiêu.

Giá trị cosine nằm trong khoảng `[-1, 1]` về mặt toán học:

- Gần `1`: hai vector gần cùng hướng.
- Gần `0`: hai vector gần vuông góc.
- Gần `-1`: hai vector gần ngược hướng.

Với nhiều mô hình embedding văn bản, cosine similarity là lựa chọn phổ biến vì nó tập trung vào hướng của vector. Tuy vậy, cần kiểm tra khuyến nghị của mô hình đang sử dụng; không phải embedding nào cũng được huấn luyện với cùng mục tiêu.

### Dot product: tính cả hướng lẫn độ lớn

Dot product được tính bằng:

`a · b = a₁b₁ + a₂b₂ + ... + aₙbₙ`

Nó cũng có thể viết thành:

`a · b = ||a||₂ × ||b||₂ × cos(a, b)`

Công thức cho thấy dot product chịu ảnh hưởng đồng thời của góc và độ dài hai vector. Khi giữ nguyên hướng, tăng độ dài một vector sẽ làm dot product tăng theo tỷ lệ. Vì vậy, nếu độ lớn embedding không mang ý nghĩa mà ta muốn dùng để xếp hạng, dot product trên vector chưa chuẩn hóa có thể ưu tiên vector chỉ vì nó dài hơn.

Khi cả hai vector đã được chuẩn hóa L2:

`||a||₂ = ||b||₂ = 1  ⇒  a · b = cos(a, b)`

Trong trường hợp này, dot product và cosine similarity cho cùng giá trị. Đây là lý do chuẩn hóa L2 hữu ích khi hệ thống muốn dùng phép tính tích vô hướng hiệu quả nhưng vẫn xếp hạng theo góc.

### Euclidean distance: đo khoảng cách giữa hai điểm

Khoảng cách Euclidean giữa hai vector là:

`d₂(a, b) = sqrt(Σᵢ (aᵢ - bᵢ)²)`

Khoảng cách càng nhỏ thì hai điểm càng gần nhau. Khác cosine similarity, Euclidean distance thay đổi theo độ lớn của vector. Hai vector cùng hướng nhưng nằm ở vị trí khác nhau trên cùng một tia vẫn có thể cách xa nhau.

Khai triển bình phương khoảng cách cho ta:

`d₂(a, b)² = ||a||₂² + ||b||₂² - 2(a · b)`

Nếu cả hai vector có độ dài bằng 1:

`d₂(a, b)² = 2 - 2(a · b) = 2(1 - cos(a, b))`

Do đó, với các vector đã chuẩn hóa L2, xếp hạng theo Euclidean distance tăng dần tương đương với xếp hạng theo cosine similarity giảm dần. Cụ thể, cosine càng lớn thì Euclidean distance càng nhỏ. Quan hệ này chỉ áp dụng khi cả hai vector được chuẩn hóa theo cùng cách.

### Bảng đối chiếu

| Phép đo | Đại lượng chính | Độ lớn có ảnh hưởng? | Cách đọc kết quả |
|---|---|---|---|
| Cosine similarity | Góc giữa hai vector | Không | Càng lớn càng tương đồng |
| Dot product | Tích độ dài và cosine góc | Có | Càng lớn càng gần theo metric này |
| Euclidean distance | Khoảng cách giữa hai điểm | Có | Càng nhỏ càng gần |

Khi cả hai vector đã chuẩn hóa L2, dot product bằng cosine similarity và Euclidean distance tạo ra cùng thứ tự xếp hạng với chúng, theo chiều ngược lại vì đây là đại lượng khoảng cách.

## 5. Ví dụ số: cùng hướng nhưng khác độ dài

Xét ba vector:

- `a = [3, 4]`, có độ dài 5.
- `b = [4, 3]`, có độ dài 5.
- `c = [30, 40]`, có độ dài 50 và cùng hướng với `a`.

Với `a` và `b`:

- Dot product: `a · b = 3×4 + 4×3 = 24`.
- Cosine similarity: `24 / (5×5) = 0.96`.
- Euclidean distance: `sqrt((3-4)² + (4-3)²) = sqrt(2) ≈ 1.414`.

Với `a` và `c`:

- Dot product: `a · c = 3×30 + 4×40 = 250`.
- Cosine similarity: `250 / (5×50) = 1`.
- Euclidean distance: `sqrt((3-30)² + (4-40)²) = 45`.

Theo cosine, `c` cùng hướng hoàn toàn với `a`. Theo dot product, giá trị của cặp `(a, c)` lớn hơn nhiều do `c` dài hơn. Theo Euclidean distance, hai vector cách nhau 45 đơn vị dù chúng cùng hướng. Ba kết quả không mâu thuẫn: mỗi phép đo đang trả lời một câu hỏi khác nhau.

Sau khi chuẩn hóa L2:

- `â = [0.6, 0.8]`.
- `b̂ = [0.8, 0.6]`.
- `ĉ = [0.6, 0.8]`.

Lúc này, `â · b̂ = 0.96`, cosine similarity cũng bằng `0.96`, và Euclidean distance bằng `sqrt(0.08) ≈ 0.283`. Hai vector `â` và `ĉ` trùng nhau nên dot product bằng `1`, cosine similarity bằng `1`, còn Euclidean distance bằng `0`.

Ví dụ này minh họa mục tiêu của chuẩn hóa: loại bỏ ảnh hưởng của tỷ lệ độ lớn để phép so sánh tập trung vào hướng. Nếu độ lớn chứa tín hiệu mà mô hình chủ ý mã hóa, loại bỏ nó có thể làm mất thông tin hữu ích.

## 6. Áp dụng trong pipeline Spring AI

Trong ứng dụng Spring AI, `EmbeddingModel` tạo embedding cho nội dung tài liệu và câu truy vấn. `VectorStore` thường quản lý việc tạo embedding khi thêm tài liệu và khi tìm kiếm bằng câu truy vấn. Một luồng cơ bản có dạng:

```java
// Tạo embedding để kiểm tra hoặc xử lý trong một pipeline tùy chỉnh.
float[] rawEmbedding = embeddingModel.embed(text);
float[] unitEmbedding = VectorMath.l2Normalize(rawEmbedding);

// Luồng VectorStore thông thường: tài liệu và câu truy vấn được
// embedding thông qua cấu hình của chính VectorStore.
vectorStore.add(documents);

List<Document> matches = vectorStore.similaritySearch(
    SearchRequest.builder()
        .query(question)
        .topK(5)
        .build()
);
```

Hai đoạn xử lý trên phục vụ hai mục đích khác nhau. Lệnh `embeddingModel.embed(text)` cho phép ứng dụng nhận và xử lý trực tiếp vector. Trong khi đó, `vectorStore.add(documents)` và `similaritySearch(...)` là luồng trừu tượng của Spring AI: VectorStore có thể tự gọi mô hình để embedding tài liệu và câu truy vấn. Việc tính `unitEmbedding` ở một biến riêng không tự động khiến VectorStore lưu vector đó.

Nếu cần chuẩn hóa tường minh trong hệ thống dùng `VectorStore`, hãy đặt phép biến đổi tại điểm mà cả embedding tài liệu lẫn embedding truy vấn đều đi qua, chẳng hạn trong adapter/decorator của mô hình embedding hoặc tầng tích hợp với kho vector. Cả hai phía phải dùng cùng mô hình, cùng số chiều và cùng phép biến đổi. Nếu chỉ chuẩn hóa vector tài liệu hoặc chỉ chuẩn hóa vector truy vấn, dot product và Euclidean distance có thể xếp hạng sai lệch.

Khi thiết kế luồng, hãy kiểm tra các điểm sau:

1. **Mô hình embedding:** xác định mô hình có tự chuẩn hóa đầu ra hay không và metric nào được khuyến nghị. Không mặc định rằng mọi mô hình đều cần chuẩn hóa.
2. **Tính nhất quán:** cùng một cách xử lý phải áp dụng cho dữ liệu lúc ghi vào kho và câu truy vấn lúc tìm kiếm. Khi đổi mô hình hoặc cách chuẩn hóa, cần tạo lại embedding cũ trước khi so sánh với embedding mới.
3. **Metric của VectorStore:** chọn cosine, inner product hoặc Euclidean theo mục tiêu và cách mô hình tạo embedding. Tên metric và chiều tối ưu (điểm cao hay khoảng cách thấp) phụ thuộc API của kho dữ liệu.
4. **Kích thước vector:** số chiều lưu trong schema phải khớp với số chiều mà `EmbeddingModel` trả về. Chuẩn hóa không thay đổi số chiều.
5. **Chunk và metadata:** mỗi đoạn tài liệu được embedding cần giữ metadata giúp lọc theo nguồn, loại tài liệu, quyền truy cập hoặc phiên bản. Chuẩn hóa không thay thế việc chia đoạn và thiết kế metadata.

### Chọn metric với PostgreSQL và pgvector

Với pgvector, ba kiểu so sánh thường được dùng là cosine distance, L2 distance và inner product. Ở mức SQL, pgvector cung cấp các toán tử tương ứng như `<=>` cho cosine distance, `<->` cho L2 distance và `<#>` cho negative inner product. Toán tử inner product trả về giá trị âm của tích vô hướng để hỗ trợ thứ tự khoảng cách tăng dần trong truy vấn.

Nếu dùng embedding đã chuẩn hóa L2, inner product có thể thay thế cosine similarity khi xếp hạng vì hai đại lượng có cùng thứ tự. L2 distance cũng cho cùng thứ tự với cosine distance trên các vector đơn vị. Nếu dùng vector chưa chuẩn hóa, ba metric có thể cho kết quả khác nhau; hãy chọn theo mục tiêu tìm kiếm và khuyến nghị của mô hình.

Trong Spring AI, cấu hình metric thuộc phần tích hợp `VectorStore` cụ thể. Hãy kiểm tra cấu hình distance type và loại index của phiên bản đang dùng, bảo đảm index được tạo cho đúng toán tử/metric. Thay đổi metric có thể đòi hỏi xây dựng lại index để truy vấn dùng đúng đường thực thi.

## 7. Khi nào nên chuẩn hóa và khi nào cần giữ nguyên độ lớn?

Chuẩn hóa L2 thường phù hợp khi:

- Mô hình khuyến nghị cosine similarity hoặc cung cấp embedding có độ lớn không mang ý nghĩa xếp hạng.
- Hệ thống muốn dùng dot product nhưng cần kết quả tương đương cosine similarity.
- Hệ thống muốn dùng Euclidean distance mà vẫn giữ thứ tự xếp hạng theo cosine, với điều kiện mọi vector đều được chuẩn hóa.

Hãy cân nhắc giữ vector gốc khi:

- Tài liệu mô hình cho biết độ lớn vector chứa thông tin có ích hoặc mô hình được huấn luyện để dùng dot product trên embedding chưa chuẩn hóa.
- Ứng dụng cần tái tạo chính xác metric mà mô hình hoặc dịch vụ embedding khuyến nghị.
- Pipeline hiện tại đã được đánh giá và hiệu chỉnh trên vector gốc; thay đổi chuẩn hóa có thể làm thay đổi kết quả truy xuất.

Không có quy tắc rằng vector chuẩn hóa luôn tốt hơn. Cần đánh giá bằng tập câu hỏi và tài liệu đại diện cho ứng dụng. Có thể so sánh các cấu hình metric/chuẩn hóa bằng Precision@k, Recall@k, MRR hoặc nDCG, đồng thời kiểm tra độ trễ và chi phí truy vấn. Chỉ số phù hợp phụ thuộc việc hệ thống cần tìm đủ tài liệu liên quan, đưa kết quả tốt lên đầu hay cân bằng cả hai.

## 8. Lỗi thường gặp và cách kiểm tra

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Chia vector cho norm bằng 0 | Sinh `NaN` hoặc vô cực | Từ chối vector không trước khi chuẩn hóa |
| Chuẩn hóa dữ liệu ghi nhưng không chuẩn hóa truy vấn | Dot product/Euclidean không còn cùng ý nghĩa giữa hai phía | Đưa phép biến đổi vào pipeline chung |
| Chọn metric không theo mục tiêu của mô hình | Thứ tự kết quả có thể kém hơn | Kiểm tra khuyến nghị mô hình và đo trên tập đánh giá |
| Trộn embedding từ các mô hình hoặc phiên bản khác nhau | Vector có thể cùng số chiều nhưng không cùng không gian ngữ nghĩa | Quản lý model/version và tái embedding khi thay đổi |
| Nghĩ rằng chuẩn hóa làm thay đổi số chiều | Cấu hình schema sai | Giữ nguyên số chiều; chỉ thay đổi giá trị từng thành phần |
| Đổi metric nhưng giữ index không phù hợp | Truy vấn có thể không tận dụng index đúng cách | Kiểm tra operator class và xây dựng lại index khi cần |

Một số kiểm tra kỹ thuật nên được thực hiện tự động trước khi ghi vector:

- Vector không rỗng và có đúng số chiều đã cấu hình.
- Mọi thành phần đều là số hữu hạn (`Float.isFinite`).
- Norm khác 0 nếu pipeline yêu cầu chuẩn hóa.
- Norm sau chuẩn hóa xấp xỉ 1 trong sai số số thực, ví dụ `|norm - 1| < 1e-5` với vector và cách tính phù hợp.
- Vector tài liệu và vector truy vấn đi qua cùng mô hình và cùng bước tiền xử lý.

## 9. Gắn kiến thức với chất lượng truy xuất

Chuẩn hóa và metric tác động trực tiếp đến thứ tự các đoạn được trả về. Khi đánh giá chất lượng truy xuất, nên cố định tập tài liệu, cách chunking, metadata filter và tập câu hỏi; sau đó thay đổi từng yếu tố như chuẩn hóa hoặc metric. Cách đánh giá này giúp xác định liệu cải thiện đến từ phép đo hay từ thay đổi khác trong pipeline.

Ví dụ, với cùng một tập embedding, có thể chạy ba cấu hình: cosine trên vector gốc, dot product trên vector đã chuẩn hóa và Euclidean distance trên vector đã chuẩn hóa. Về mặt thứ tự toán học, ba cấu hình này tương đương nếu dữ liệu không có vector không và phép tính được triển khai nhất quán. Nếu kết quả thực tế khác đáng kể, hãy kiểm tra cách VectorStore embedding lại dữ liệu, bước chuẩn hóa ở hai phía, metric/index thực sự được sử dụng và sai số xấp xỉ của tìm kiếm ANN.

Khi triển khai trên tập dữ liệu lớn, cần cân bằng chất lượng với chi phí. Index ANN như HNSW hoặc IVFFlat giúp giảm số vector phải so sánh, nhưng có thể tạo ra sai khác so với tìm kiếm chính xác. Vì vậy, nên đo cả chất lượng top-k và độ trễ trên dữ liệu có quy mô gần với môi trường vận hành. Chuẩn hóa giúp các metric có quan hệ toán học rõ ràng; nó không tự bảo đảm truy xuất chính xác nếu chunking, metadata, index hoặc dữ liệu embedding chưa phù hợp.

## Ghi nhớ

- Độ dài L2 là căn bậc hai của tổng bình phương các thành phần vector.
- Chuẩn hóa L2 chia từng thành phần cho norm, đưa vector khác không về độ dài 1 và giữ nguyên hướng.
- Cosine similarity bỏ qua độ lớn; dot product và Euclidean distance chịu ảnh hưởng của độ lớn.
- Với hai vector đã chuẩn hóa L2, dot product bằng cosine similarity; Euclidean distance cho cùng thứ tự xếp hạng với cosine.
- Trong Spring AI, phải bảo đảm embedding tài liệu và embedding truy vấn được xử lý nhất quán qua `EmbeddingModel` và `VectorStore`.
- Chọn chuẩn hóa và metric theo đặc tính mô hình, cấu hình kho vector và kết quả đánh giá trên dữ liệu thực tế.
