# Khoảng cách, độ tương đồng và khác biệt điểm số giữa backend

Khi truy xuất vector, một câu hỏi được chuyển thành vector rồi so sánh với vector của các đoạn tài liệu trong kho. Kết quả thường được xếp hạng theo một metric như cosine similarity, dot product hoặc Euclidean distance. Tuy nhiên, các vector database và backend có thể trả về những kiểu điểm khác nhau: nơi trả similarity càng cao càng tốt, nơi trả distance càng thấp càng tốt, nơi biến đổi điểm về một thang riêng.

Vì vậy, không thể lấy một ngưỡng điểm từ backend này rồi áp dụng nguyên xi cho backend khác. Một kết quả có điểm 0.82 ở một hệ thống không nhất thiết liên quan hơn kết quả 0.74 ở hệ thống khác. Muốn cấu hình Spring AI RAG đáng tin cậy, cần hiểu metric, quy ước điểm, chuẩn hóa vector, cách backend thực hiện tìm kiếm và cách hiệu chỉnh threshold bằng dữ liệu đánh giá.

Bài học này trình bày hình học vector, các metric thường gặp, cách diễn giải score, lý do điểm số khác nhau giữa backend và quy trình so sánh công bằng. Mục tiêu là giúp ứng dụng SPRING_AI_RAG chọn được cấu hình truy xuất phù hợp, tránh hiểu sai điểm số và đo chất lượng bằng bằng chứng thực tế.

## 1. Vector retrieval đang đo điều gì?

Embedding model biến câu hỏi và đoạn tài liệu thành các vector số. Ví dụ một vector có thể có hàng trăm hoặc hàng nghìn chiều. Mỗi chiều không tương ứng trực tiếp với một từ; toàn bộ vector biểu diễn đặc trưng ngữ nghĩa mà model đã học.

Giả sử câu hỏi có vector q và tài liệu có vector d. Vector store tính một metric giữa q và d rồi xếp hạng các ứng viên. Có hai cách nhìn phổ biến:

- **Similarity:** số càng cao thường biểu thị hai vector càng giống nhau.
- **Distance:** số càng thấp thường biểu thị hai vector càng gần nhau.

Cùng một cặp vector có thể được diễn giải bằng một similarity hoặc distance tương ứng, nhưng thang điểm và phép biến đổi phụ thuộc metric.

~~~mermaid
flowchart LR
    A["Câu hỏi"] --> B["Query embedding"]
    C["Chunk tài liệu"] --> D["Document embedding"]
    B --> E["Metric / vector index"]
    D --> E
    E --> F["Score hoặc distance"]
    F --> G["Xếp hạng top-k"]
    G --> H["Lọc và tạo context"]
~~~

Điểm số chỉ mô tả quan hệ hình học trong không gian embedding. Nó không trực tiếp cho biết:

- Đoạn văn có trả lời đúng câu hỏi hay không.
- Nội dung có còn hiệu lực hay không.
- Tài liệu có phải nguồn có thẩm quyền hay không.
- Người dùng có quyền truy cập tài liệu hay không.
- Câu trả lời cuối cùng có được bằng chứng hỗ trợ hay không.

Một chunk có điểm rất cao vẫn có thể chứa thông tin sai, lỗi thời hoặc nằm ngoài phạm vi quyền. Vì vậy, retrieval score là tín hiệu xếp hạng, không phải chứng nhận tính đúng đắn.

## 2. Cosine similarity và cosine distance

Cosine similarity đo cosin của góc giữa hai vector:

\[
\operatorname{cosSim}(q,d)=
\frac{q \cdot d}{\|q\|\|d\|}
\]

Trong đó:

- q · d là tích vô hướng (dot product).
- ||q|| và ||d|| là độ dài (norm) của hai vector.
- Góc càng nhỏ thì cosine similarity càng gần 1.

Với vector khác vector không, cosine similarity có miền toán học từ -1 đến 1. Trong một số hệ embedding văn bản, các điểm thường tập trung trong một vùng hẹp hơn, nhưng không được giả định mọi model đều chỉ trả điểm từ 0 đến 1.

Cosine distance thường được định nghĩa đơn giản là:

\[
\operatorname{cosDist}(q,d)=1-\operatorname{cosSim}(q,d)
\]

Theo định nghĩa này, distance càng thấp càng gần. Khi cosine similarity nằm trong [-1,1], cosine distance nằm trong [0,2]. Một số hệ thống có thể dùng biến thể khoảng cách góc hoặc cách chuyển đổi khác, vì vậy cần đọc đúng định nghĩa của backend.

### Khi cosine phù hợp?

Cosine tập trung vào hướng vector, không quan tâm trực tiếp đến độ lớn vector. Nó thường phù hợp khi hướng biểu diễn ngữ nghĩa quan trọng hơn độ lớn, và khi embedding model được thiết kế để dùng cosine.

Nếu nhân một vector với một hệ số dương, hướng không đổi nên cosine similarity không đổi. Điều này giúp cosine ít nhạy với độ lớn vector hơn dot product.

Không nên chọn cosine chỉ vì đây là metric phổ biến. Hãy kiểm tra khuyến nghị của embedding model và cách vector được lưu trong backend. Nếu model được tối ưu cho dot product hoặc có quy trình chuẩn hóa cụ thể, metric khác có thể phù hợp hơn.

## 3. Dot product và inner product

Dot product được tính bằng tổng tích các thành phần tương ứng:

\[
q \cdot d = \sum_{i=1}^{n} q_i d_i
\]

Nếu vector có cùng hướng và độ lớn tăng, dot product có thể tăng. Vì vậy, dot product phụ thuộc cả hướng lẫn độ lớn vector.

Khi cả query vector và document vector đã được chuẩn hóa về norm bằng 1:

\[
\|q\|=\|d\|=1
\]

thì:

\[
q \cdot d = \operatorname{cosSim}(q,d)
\]

Trong trường hợp này, dot product và cosine similarity tạo cùng thứ hạng. Nếu vector chưa chuẩn hóa, hai metric có thể cho thứ hạng khác nhau.

Một số backend gọi metric này là inner product hoặc maximum inner product search (MIPS). Cần kiểm tra quy ước tối ưu hóa: có backend coi inner product lớn hơn là tốt hơn; có backend chuyển nó thành một distance cần tối thiểu hóa hoặc biến đổi thành score.

### Ví dụ ảnh hưởng của độ lớn

Xét query vector q=(1,0) và ba vector tài liệu:

- A=(0.8,0.6), norm bằng 1.
- B=(0.6,0.8), norm bằng 1.
- C=(2,0), norm bằng 2.

Dot product lần lượt là 0.8, 0.6 và 2. Nếu dùng dot product, C đứng đầu. Cosine similarity lần lượt là 0.8, 0.6 và 1; C cũng đứng đầu vì cùng hướng. Tuy nhiên, nếu C chỉ là vector A được nhân độ lớn mà không đổi nội dung, dot product sẽ tăng theo norm trong khi cosine giữ nguyên.

Điều này cho thấy dot product có thể phản ánh cả độ lớn do model tạo ra. Nếu độ lớn không mang ý nghĩa cho bài toán, cần chuẩn hóa vector hoặc chọn metric khác theo khuyến nghị của model.

## 4. Euclidean distance và squared L2

Euclidean distance (L2 distance) đo khoảng cách thẳng giữa hai điểm trong không gian vector:

\[
d_{L2}(q,d)=
\sqrt{\sum_{i=1}^{n}(q_i-d_i)^2}
\]

Giá trị bằng 0 khi hai vector giống hệt nhau; càng lớn thì hai vector càng xa nhau. Khi xếp hạng theo L2 distance, chọn các kết quả có distance thấp nhất.

Một số backend dùng squared L2:

\[
d_{L2^2}(q,d)=
\sum_{i=1}^{n}(q_i-d_i)^2
\]

Squared L2 bỏ phép căn bậc hai. Vì căn bậc hai là hàm tăng đơn điệu trên miền không âm, L2 và squared L2 tạo cùng thứ hạng nếu dùng đúng cùng vector và không có bước biến đổi khác. Nhưng giá trị số khác nhau, do đó threshold không thể dùng chung.

### Quan hệ với cosine khi vector đã chuẩn hóa

Với hai vector có norm bằng 1:

\[
\|q-d\|^2
= \|q\|^2+\|d\|^2-2(q\cdot d)
= 2-2\operatorname{cosSim}(q,d)
\]

Do đó, với vector đã chuẩn hóa, L2 distance và cosine similarity tạo thứ hạng tương đương: cosine cao thì L2 thấp. Nếu vector không được chuẩn hóa, quan hệ này không còn đúng.

### Khi L2 phù hợp?

L2 phù hợp khi embedding model hoặc backend được thiết kế và đánh giá với khoảng cách Euclidean. Nó cũng là metric hình học phổ biến cho vector không gian liên tục. Tuy nhiên, không nên tự suy ra model nào cũng tối ưu cho L2.

Một điểm số L2 là distance, không phải xác suất. Giá trị 0.2 không có nghĩa là “20% khác biệt”, và 2.0 không có nghĩa là “gấp đôi mức không liên quan” theo cách có thể áp dụng cho mọi embedding.

## 5. So sánh nhanh các metric

| Metric | Đại lượng | Hướng xếp hạng thường gặp | Nhạy với norm? |
|---|---|---|---|
| Cosine similarity | Cosin góc giữa hai vector | Cao hơn tốt hơn | Không phụ thuộc độ lớn dương |
| Cosine distance | 1 trừ cosine similarity theo định nghĩa phổ biến | Thấp hơn tốt hơn | Không phụ thuộc độ lớn dương |
| Dot product / inner product | Tổng tích thành phần | Cao hơn tốt hơn nếu backend trả raw similarity | Có |
| Euclidean / L2 distance | Khoảng cách hình học | Thấp hơn tốt hơn | Có |
| Squared L2 | Bình phương khoảng cách L2 | Thấp hơn tốt hơn | Có |

Không phải backend nào cũng trả trực tiếp đại lượng ở cột đầu. Một adapter có thể đổi distance thành similarity, chuẩn hóa score hoặc trả score theo quy ước riêng. Cần xác định ba điều trước khi sử dụng: metric được tính là gì, chiều tốt/xấu của score và phép biến đổi nào được áp dụng trước khi ứng dụng nhận kết quả.

## 6. Vì sao cùng một truy vấn có điểm khác nhau giữa backend?

Cùng một câu hỏi và một tập tài liệu vẫn có thể cho điểm số khác nhau khi chuyển từ backend này sang backend khác. Các nguyên nhân thường gặp gồm:

### Metric khác nhau

Một backend có thể dùng cosine, backend khác dùng inner product hoặc L2. Các metric có thể tạo cùng thứ hạng trong điều kiện chuẩn hóa nhất định, nhưng thang điểm khác nhau. Nếu vector không chuẩn hóa, ngay cả thứ hạng cũng có thể khác.

### Quy ước score khác nhau

Một backend có thể trả raw distance, backend khác trả similarity. Một adapter có thể chuyển distance thành score để giao diện thuận tiện hơn. Cách chuyển đổi không có chuẩn chung.

Ví dụ minh họa các dạng score có thể gặp:

| Backend trả về | Diễn giải | Hướng tốt hơn |
|---|---|---|
| Cosine similarity | Giá trị tương đồng cosine | Cao hơn |
| Cosine distance | Khoảng cách theo cosine | Thấp hơn |
| Raw L2 distance | Khoảng cách Euclidean | Thấp hơn |
| Squared L2 | Bình phương khoảng cách | Thấp hơn |
| Raw inner product | Tích vô hướng | Cao hơn |
| Score đã biến đổi | Một hàm của similarity hoặc distance | Phải đọc tài liệu backend |

Không được đoán chiều điểm từ tên trường như score, distance hoặc relevance. Hãy kiểm tra tài liệu của vector store, adapter Spring AI và phiên bản đang dùng.

### Chuẩn hóa vector khác nhau

Một pipeline có thể chuẩn hóa vector trước khi lưu, trong khi pipeline khác giữ nguyên norm. Cùng một embedding model nhưng cách chuẩn hóa khác nhau có thể làm dot product và L2 thay đổi đáng kể.

Cần xác định:

- Embedding model có tự chuẩn hóa output không?
- Ứng dụng có chuẩn hóa vector trước khi ghi không?
- Backend có tự chuẩn hóa vector khi insert hoặc search không?
- Query vector có cùng chính sách chuẩn hóa với document vector không?

Nếu chỉ chuẩn hóa một phía hoặc thay đổi chính sách giữa hai lần nạp, kết quả so sánh có thể không còn nhất quán.

### Embedding model và revision khác nhau

Vector từ hai model khác nhau thường nằm trong không gian biểu diễn khác nhau. Cùng số chiều không có nghĩa là cùng hệ tọa độ. Không thể lấy vector được tạo bởi model A và query bằng vector model B rồi coi điểm số là có ý nghĩa.

Ngay cả khi tên model không đổi, provider có thể cập nhật revision hoặc cấu hình phía sau. Nên lưu model/provider/revision và embedding fingerprint trong index manifest.

### Thuật toán approximate nearest neighbor

Các backend thường dùng chỉ mục gần đúng như HNSW hoặc IVF để giảm thời gian tìm kiếm. Tham số như số candidate, search breadth hoặc số probe có thể ảnh hưởng tập kết quả được khám phá. Kết quả top-k có thể khác exact search, nhất là khi cấu hình tìm kiếm ưu tiên tốc độ.

Approximate search không nhất thiết thay đổi công thức distance của từng cặp vector, nhưng có thể bỏ sót ứng viên gần nhất hoặc thay đổi thứ tự trong tập kết quả được trả về. Vì vậy, cần đánh giá Recall@k so với tìm kiếm exact trên tập kiểm thử khi có thể.

### Filter và chiến lược hybrid search

Metadata filter làm thay đổi tập ứng viên được phép xét. Một truy vấn lọc theo tenant hoặc version có thể trả về tập kết quả khác truy vấn không lọc. Hybrid search kết hợp vector với từ khóa có thể dùng weighted score, reciprocal rank fusion hoặc thuật toán khác; điểm cuối không còn là cosine similarity thuần.

Không so sánh trực tiếp điểm của vector-only search với điểm hybrid search. Hãy đánh giá chất lượng của toàn chiến lược truy xuất bằng cùng tập truy vấn.

## 7. Điểm số không phải xác suất liên quan

Một lỗi thường gặp là diễn giải score 0.9 thành 90% khả năng tài liệu trả lời đúng. Vector similarity không tự động được hiệu chỉnh như xác suất.

Điểm 0.9 có thể chỉ là cosine similarity; nó không chứng minh:

- Tài liệu chứa câu trả lời.
- Câu trả lời được hỗ trợ đầy đủ.
- Tài liệu có hiệu lực.
- Nguồn đáng tin cậy.
- Người dùng có quyền truy cập.

Một threshold có thể giúp loại bỏ kết quả quá xa trong một cấu hình cụ thể. Nhưng threshold không thay thế bộ câu hỏi đánh giá hoặc kiểm tra bằng chứng.

### Vì sao threshold cần hiệu chỉnh?

Giả sử một cấu hình cosine có nhiều câu trả lời đúng với điểm trong vùng 0.72–0.84. Một backend khác trả cosine distance, với các kết quả tương ứng trong vùng 0.16–0.28. Nếu giữ nguyên threshold 0.75, backend thứ hai có thể loại gần hết kết quả tốt vì nó trả distance càng thấp càng gần.

Ngay cả khi cả hai backend đều trả similarity, việc chuẩn hóa vector, model hoặc adapter có thể làm phân bố điểm khác nhau. Threshold cần được hiệu chỉnh lại theo dữ liệu validation và backend cụ thể.

## 8. Cách diễn giải SearchRequest trong Spring AI

Spring AI cung cấp abstraction VectorStore để ứng dụng gọi truy xuất qua một API tương đối thống nhất. Một truy vấn thường xác định câu hỏi, số lượng kết quả và ngưỡng similarity:

~~~java
SearchRequest request = SearchRequest.builder()
    .query("Thời hạn yêu cầu hoàn tiền là bao lâu?")
    .topK(5)
    .similarityThreshold(0.72)
    .build();

List<Document> matches = vectorStore.similaritySearch(request);
~~~

Đoạn mã minh họa cách xây dựng truy vấn; ý nghĩa và cách adapter áp dụng threshold cần được kiểm tra theo phiên bản Spring AI cùng vector store được chọn. Không giả định giá trị threshold có cùng thang đo hoặc cùng hành vi ở mọi backend.

Khi tích hợp backend mới, hãy xác minh:

1. Metric được cấu hình ở index là cosine, dot product hay L2.
2. Backend trả raw distance, raw similarity hay score đã biến đổi.
3. Adapter áp dụng threshold trước hay sau khi chuyển đổi điểm.
4. Kết quả có score trong Document hoặc metadata hay không, và tên/ý nghĩa trường đó.
5. topK được áp dụng trước hay sau metadata filter theo implementation.
6. Backend có hỗ trợ exact search để làm baseline hay không.
7. Cấu hình approximate search nào đang ảnh hưởng đến recall.

Nếu ứng dụng cần một score thống nhất cho giao diện, hãy xây dựng một lớp adapter riêng có tên trường rõ nghĩa, ví dụ normalizedRelevance, và ghi lại công thức chuyển đổi. Không ghi đè raw score; giữ cả raw value, metric và backend để phục vụ điều tra.

## 9. Chuẩn hóa score để hiển thị có được không?

Có thể tạo một thang điểm nội bộ cho mục đích hiển thị hoặc báo cáo, nhưng phải hiểu rằng phép biến đổi không tạo ra xác suất đúng nếu chưa được hiệu chỉnh trên dữ liệu gán nhãn.

Một số phép biến đổi minh họa:

- Cosine distance d có thể chuyển thành cosine similarity bằng 1-d nếu backend dùng đúng định nghĩa cosine distance đó.
- Squared L2 có thể chuyển thành L2 bằng căn bậc hai.
- Inner product có thể được giữ nguyên như similarity nếu backend định nghĩa giá trị lớn hơn là tốt hơn.
- Một hàm như 1/(1+d) có thể biến distance không âm thành số trong (0,1], nhưng không làm score trở thành xác suất.

Chỉ chuyển đổi khi biết chính xác định nghĩa raw value. Không dùng chung một công thức cho mọi backend hoặc metric.

Nếu muốn diễn giải score thành xác suất một tài liệu có liên quan, cần tập dữ liệu có nhãn và một bước calibration riêng, ví dụ isotonic regression hoặc logistic calibration. Việc calibration phải được kiểm tra trên dữ liệu giữ lại, và có thể cần làm riêng theo loại truy vấn hoặc nhóm tài liệu.

## 10. Quy trình so sánh hai backend công bằng

Để biết backend nào truy xuất tốt hơn, phải giữ các yếu tố khác càng giống nhau càng tốt. Nếu đồng thời đổi embedding model, chunking, metric và vector store, không thể xác định nguyên nhân cải thiện hoặc suy giảm.

Một quy trình thực nghiệm:

1. Chọn corpus cố định và ghi corpus version.
2. Dùng cùng parser, normalizer và splitter để tạo cùng nội dung chunk.
3. Ghi source ID, chunk ID và metadata giống nhau.
4. Dùng cùng embedding model/revision và cùng chính sách chuẩn hóa vector nếu backend hỗ trợ.
5. Tạo index với metric được chỉ định rõ.
6. Dùng cùng tập câu hỏi validation và cùng phạm vi quyền/filter.
7. Chạy top-k đủ lớn để so sánh tập ứng viên.
8. Ghi raw score, score direction, metric, backend và tham số search.
9. Đánh giá retrieval theo nhãn bằng chứng, không xếp hạng backend theo raw score trung bình.
10. Hiệu chỉnh threshold riêng cho từng backend trên tập validation.
11. Chạy lại trên tập test chưa dùng để chọn threshold.
12. Đo thêm latency, throughput, chi phí và độ ổn định khi dữ liệu tăng.

### Bảng ghi nhận kết quả

| Trường | Ví dụ |
|---|---|
| backend | Backend A |
| indexVersion | policies-v4 |
| embeddingModel | model-name@revision |
| dimensions | 1024 |
| metric | cosine |
| vectorNormalization | unit-norm |
| rawScoreType | cosine similarity |
| scoreDirection | higher-is-better |
| topK | 10 |
| searchParameters | tham số ANN cụ thể |
| metadataFilter | tenant và version |
| latencyMs | thời gian truy xuất |
| recallAtK | tỷ lệ tìm được bằng chứng |
| precisionAtK | tỷ lệ kết quả liên quan |
| threshold | ngưỡng đã hiệu chỉnh |

Đối với backend B, giữ cùng corpus, model, chunking và câu hỏi nhưng ghi metric, score type và tham số của B. Chỉ so sánh raw score khi hai hệ thống đã được chứng minh dùng cùng định nghĩa, cùng vector và cùng cách chuẩn hóa.

## 11. Đánh giá bằng Recall@k, Precision@k và thứ hạng

Một metric hình học không cho biết kết quả có liên quan với câu hỏi thực tế hay không. Cần bộ truy vấn có nhãn tài liệu hoặc chunk hỗ trợ.

**Recall@k** đo tỷ lệ bằng chứng liên quan được tìm thấy trong k kết quả đầu. Nếu một câu hỏi cần hai tài liệu và chỉ một tài liệu xuất hiện trong top-k, recall ở cấp tài liệu là 1/2.

**Precision@k** đo tỷ lệ kết quả trong top-k được gán nhãn liên quan. Nếu top-5 có ba kết quả liên quan, precision@5 là 3/5.

**MRR** đánh giá vị trí của kết quả liên quan đầu tiên. Nếu kết quả liên quan đầu tiên đứng ở vị trí thứ hai, reciprocal rank là 1/2.

**nDCG** đánh giá chất lượng thứ hạng khi có mức độ liên quan khác nhau, ví dụ rất liên quan, liên quan một phần và không liên quan.

Ngoài các metric này, nên theo dõi:

- Tỷ lệ câu hỏi không tìm thấy bằng chứng dù corpus có đáp án.
- Tỷ lệ truy vấn không có đáp án nhưng vẫn nhận được các đoạn có vẻ liên quan.
- Citation accuracy sau khi LLM tạo câu trả lời.
- Tỷ lệ kết quả trùng nguồn hoặc trùng chunk.
- Độ trễ p50/p95 và chi phí theo truy vấn.

Một backend có raw score cao hơn không nhất thiết có Recall@k hoặc Precision@k tốt hơn. Nếu backend có score lớn nhưng thứ hạng kém hoặc thường trả đoạn không liên quan, chất lượng retrieval vẫn thấp.

## 12. Threshold, top-k và chính sách abstention

top-k xác định số ứng viên tối đa muốn lấy. Threshold giới hạn mức điểm được chấp nhận theo quy ước của backend. Hai tham số này phối hợp với nhau:

- top-k quá thấp có thể bỏ sót bằng chứng cần thiết.
- top-k quá cao có thể đưa nhiều đoạn nhiễu vào context.
- threshold quá nghiêm có thể loại cả bằng chứng đúng.
- threshold quá lỏng có thể giữ nhiều kết quả không liên quan.

Không nên đặt threshold dựa trên một vài câu hỏi demo. Hãy dùng validation set gồm câu trả lời trực tiếp, câu hỏi cần nhiều tài liệu, cách diễn đạt khác, câu hỏi mơ hồ và câu hỏi ngoài phạm vi corpus.

Có thể chọn threshold theo mục tiêu nghiệp vụ. Nếu bỏ sót bằng chứng có chi phí cao, ưu tiên recall và để bước sau đánh giá bằng chứng. Nếu context có giới hạn chặt, có thể ưu tiên precision hơn. Trong cả hai trường hợp, cần có quy tắc abstention: nếu không có bằng chứng đủ mạnh, ứng dụng nói rõ chưa tìm thấy thông tin phù hợp thay vì buộc LLM trả lời.

Threshold không nên là lớp kiểm soát quyền. Quyền truy cập phải được áp dụng bằng filter/authorization phía máy chủ trước khi nội dung được đưa vào context. Một kết quả có score thấp hoặc cao đều phải tuân thủ cùng chính sách truy cập.

## 13. Ảnh hưởng của approximate search và metadata filter

Vector database thường dùng thuật toán approximate nearest neighbor để giảm thời gian truy vấn. HNSW, IVF và các cấu hình tương tự có các tham số ảnh hưởng đến tốc độ, bộ nhớ và khả năng tìm đúng láng giềng gần nhất.

Khi so sánh:

- Dùng exact search nếu backend hỗ trợ để có baseline.
- Nếu dùng ANN, ghi tham số tìm kiếm và index build.
- Tăng search breadth hoặc probe để kiểm tra recall/latency trade-off.
- Chạy lại cùng tập truy vấn nhiều lần nếu backend có tính ngẫu nhiên hoặc index cập nhật động.
- Đo kết quả trong điều kiện filter giống nhau.

Metadata filter rất quan trọng với dữ liệu phân vùng theo tenant, quyền, version hoặc loại tài liệu. Cần kiểm tra backend áp dụng filter trước hay sau bước candidate generation, vì cách thực hiện có thể ảnh hưởng số lượng kết quả đủ điều kiện và recall. Dù filter có làm thay đổi tập kết quả, nó không được phép làm suy yếu điều kiện authorization.

Hybrid retrieval kết hợp vector search và từ khóa có thể cải thiện truy vấn chứa mã sản phẩm, số điều khoản, tên API hoặc chuỗi chính xác. Tuy nhiên, điểm hybrid có thể là tổng trọng số, điểm đã chuẩn hóa hoặc thứ hạng hợp nhất. Không diễn giải nó như cosine score thuần.

## 14. Lỗi thường gặp và cách điều tra

| Biểu hiện | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Threshold cũ loại gần hết kết quả sau đổi backend | Score direction hoặc thang điểm khác | Xác minh metric và raw score |
| Điểm cao nhưng nội dung không liên quan | Hiểu score như xác suất hoặc model embedding không phù hợp | Mở nội dung chunk và đánh giá bằng nhãn |
| Cùng model nhưng thứ hạng khác khi đổi metric | Vector chưa chuẩn hóa hoặc metric khác | Kiểm tra norm và công thức |
| Backend trả score lớn hơn 1 | Dot product hoặc score riêng không bị giới hạn | Đọc định nghĩa score, không ép về phần trăm |
| L2 score lớn hơn lại bị coi là tốt hơn | Nhầm distance với similarity | Kiểm tra chiều xếp hạng |
| Kết quả thay đổi sau rebuild index | ANN parameters, thứ tự insert hoặc index version đổi | Ghi manifest và search parameters |
| Hybrid score không so sánh được với vector score | Cơ chế hợp nhất khác nhau | Đánh giá toàn pipeline trên cùng query set |
| Kết quả thiếu tài liệu thuộc tenant | Filter hoặc candidate search không đúng | Kiểm tra filter và authorization |
| Raw score ổn định nhưng answer quality giảm | Chunking, prompt hoặc context assembly đổi | So sánh retrieved chunks và context thực tế |

Khi một truy vấn trả lời sai, hãy ghi lại query, embedding model/revision, metric, raw score, score direction, top-k, threshold, filter và nội dung kết quả. Sau đó kiểm tra từng chunk có thực sự chứa bằng chứng hay không. Không chỉ nhìn một con số tổng hợp.

## 15. Bài thực hành: so sánh cosine và L2 trên cùng corpus

Dùng một corpus nhỏ có các đoạn tài liệu về hoàn tiền, giao hàng và bảo hành. Tạo một tập câu hỏi có đáp án và gán nhãn docId/chunkId liên quan.

1. Cố định phiên bản corpus, parser, chunking và embedding model.
2. Tạo embedding cho toàn bộ chunk và lưu norm của vector để kiểm tra.
3. Tạo index thử nghiệm với cosine similarity.
4. Ghi top-k, raw score, score direction và latency cho từng câu hỏi.
5. Tạo index khác với L2 distance, giữ cùng vector nếu backend cho phép.
6. So sánh thứ hạng và Recall@k, Precision@k.
7. Chuẩn hóa vector về norm 1 và lặp lại thử nghiệm để kiểm tra quan hệ giữa cosine và L2.
8. Nếu backend dùng ANN, chạy thêm exact search hoặc cấu hình ANN có search breadth cao hơn làm đối chiếu.
9. Chọn threshold riêng cho từng metric dựa trên validation set.
10. Chạy test set chưa dùng khi hiệu chỉnh threshold.
11. Kiểm tra câu hỏi ngoài phạm vi để xác định quy tắc abstention.
12. Ghi kết quả, cấu hình index và fingerprint vào manifest.

Kết quả mong đợi không phải là mọi score phải bằng nhau. Người học cần giải thích được vì sao điểm số và thứ hạng thay đổi, xác định được metric nào phù hợp với embedding model, và chứng minh lựa chọn bằng chất lượng retrieval trên tập câu hỏi có nhãn.

## 16. Checklist trước khi phát hành cấu hình retrieval

- [ ] Đã xác định metric chính xác mà vector index sử dụng.
- [ ] Đã xác định backend trả distance, similarity hay score đã biến đổi.
- [ ] Đã ghi rõ score direction: higher-is-better hoặc lower-is-better.
- [ ] Đã kiểm tra vector normalization ở cả query và document.
- [ ] Embedding model, revision và dimensions tương thích với index.
- [ ] Không trộn vector từ các không gian embedding khác nhau.
- [ ] Threshold được hiệu chỉnh riêng cho backend và metric.
- [ ] top-k và threshold được đánh giá trên validation set.
- [ ] Có test set riêng để kiểm tra sau khi chọn cấu hình.
- [ ] Đã so sánh Recall@k, Precision@k, MRR/nDCG và citation accuracy.
- [ ] Đã ghi tham số ANN, filter và hybrid retrieval nếu có.
- [ ] Authorization và tenant filter được áp dụng độc lập với score.
- [ ] Có chính sách abstention khi không tìm thấy bằng chứng đủ mạnh.
- [ ] Manifest lưu backend, metric, model, normalization và search parameters.
- [ ] Log có raw score và metadata cần thiết nhưng không làm lộ dữ liệu nhạy cảm.

Điểm số giữa các backend chỉ có thể được hiểu đúng khi biết metric, chuẩn hóa vector và quy ước trả kết quả. Với SPRING_AI_RAG, hãy dùng raw score để chẩn đoán, dùng bộ truy vấn có nhãn để đánh giá chất lượng và hiệu chỉnh threshold riêng cho từng cấu hình. Cách làm đó giúp chọn backend dựa trên bằng chứng truy xuất, đồng thời giữ được khả năng giải thích và tái hiện kết quả.

